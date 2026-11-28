#!/usr/bin/env python3
"""Offline PGN review. See --help. Requires python-chess, rich, plotext 5.x."""
import argparse
import csv
import math
import os
import re
import shutil
import statistics
import sys
from collections import Counter
from contextlib import ExitStack
from pathlib import Path

import chess
import chess.engine
import chess.pgn
import chess.polyglot
from rich.console import Console
from rich.progress import Progress
from rich.table import Table
from rich.text import Text

console = Console()
colors = {'Book':'cyan', 'Forced':'dim', 'Best':'bright_green', 'Great!':'bright_cyan',
          'Excellent':'green', 'Good':'green', 'Inaccuracy':'yellow',
          'Mistake':'bright_yellow', 'Blunder':'bright_red'}


def engine_path(requested):
    if requested:
        return shutil.which(requested) or requested
    return shutil.which('stockfish') or next((p for p in
        ('/usr/games/stockfish', '/usr/local/bin/stockfish') if os.access(p, os.X_OK)), None)


def eval_text(score):
    if score.is_mate():
        m = score.mate()
        if m == 0:
            return '+M0' if score == chess.engine.MateGiven else '-M0'
        return f'{"+" if m > 0 else "-"}M{abs(m)}'
    return f'{score.score()/100:+.2f}'


def points(score, ply):
    # Fixed model for reproducibility. Not calibrated to a human player's Elo.
    return score.wdl(model='sf16', ply=ply).expectation()


def classify(book, forced, is_best, loss, second_gap):
    if book: return 'Book'
    if forced: return 'Forced'
    if is_best and second_gap is not None and second_gap >= .20 and loss < .02:
        return 'Great!'
    if loss >= .20: return 'Blunder'
    if loss >= .10: return 'Mistake'
    if loss >= .05: return 'Inaccuracy'
    if loss >= .02: return 'Good'
    if is_best or loss <= .000001: return 'Best'
    return 'Excellent'


def move_accuracy(loss):
    return max(0., min(100., 103.1668 * math.exp(-.04354 * 100 * loss) - 3.1669))


def clock_text(seconds):
    if seconds is None: return '—'
    m, s = divmod(int(seconds), 60)
    h, m = divmod(m, 60)
    return f'{h}:{m:02d}:{s:02d}' if h else f'{m:02d}:{s:02d}'


def base_clock(game):
    match = re.fullmatch(r'(\d+)(?:\+(\d+))?', game.headers.get('TimeControl', ''))
    return (float(match[1]), float(match[2] or 0)) if match else (None, None)


def position(engine, board, limit, alternatives):
    if board.is_game_over():
        outcome = board.outcome()
        if outcome.winner is None:
            score = chess.engine.Cp(0)
        else:
            score = chess.engine.MateGiven if outcome.winner else chess.engine.Mate(0)
        return [{'score': chess.engine.PovScore(score, chess.WHITE), 'pv': []}]
    return engine.analyse(board, limit, multipv=min(alternatives, board.legal_moves.count()))


def review(game, engine, args, book):
    board = game.board()
    nodes = list(game.mainline())
    limit = chess.engine.Limit(depth=args.depth, time=args.seconds)
    alternatives = 2 if args.great else 1
    initial_clock, increment = base_clock(game)
    last_clock = {chess.WHITE: initial_clock, chess.BLACK: initial_clock}
    rows = []
    with Progress(console=console, transient=True, disable=not console.is_terminal) as progress:
        task = progress.add_task('Analysing positions with Stockfish', total=len(nodes)+1)
        before = position(engine, board, limit, alternatives)
        initial = before[0]['score'].white()
        progress.advance(task)
        for index, node in enumerate(nodes, 1):
            move, side = node.move, board.turn
            ply = board.ply()
            san = board.san(move)
            label = f'{board.fullmove_number}{"." if side else "..."}{san}'
            best_pv = before[0].get('pv', [])
            best = best_pv[0] if best_pv else None
            best_san = board.san(best) if best else '—'
            line = board.variation_san(best_pv[:8]) if best_pv else ''
            prev = before[0]['score'].pov(side)
            forced = board.legal_moves.count() == 1
            is_book = bool(book and any(e.move == move for e in book.find_all(board)))
            second_gap = None
            if len(before) > 1:
                second_gap = max(0., points(prev, ply) - points(before[1]['score'].pov(side), ply))
            board.push(move)
            after = position(engine, board, limit, alternatives)
            current = after[0]['score'].pov(side)
            white = after[0]['score'].white()
            loss = max(0., points(prev, ply) - points(current, ply))
            # Mate scores are not genuine centipawns; leave CPL blank for these.
            cpl = None if prev.is_mate() or current.is_mate() else max(0, prev.score()-current.score())
            kind = classify(is_book, forced, move == best, loss, second_gap)
            clock = node.clock()
            timestamp = re.search(r'\[%timestamp\s+(\d+)\]', node.comment)
            elapsed = node.emt()
            if elapsed is not None:
                source = 'emt'
            elif timestamp:
                elapsed = int(timestamp[1])/10
                source = 'chess.com timestamp'
            elif clock is not None and last_clock[side] is not None and increment is not None:
                elapsed = max(0., last_clock[side] + increment - clock)
                source = 'clock difference (estimate)'
            else:
                source = ''
            last_clock[side] = clock
            rows.append(dict(ply=index, move=label, side='White' if side else 'Black', san=san,
                eval_before=eval_text(before[0]['score'].white()), eval_after=eval_text(white),
                centipawns_white=white.score(), mate_white=white.mate() if white.is_mate() else None,
                graph_eval=white.score(mate_score=100000)/100,
                expected_white=points(white, ply), classification=kind, best_move=best_san,
                centipawn_loss=cpl, expected_points_loss=loss*100, move_accuracy=move_accuracy(loss),
                think_seconds=elapsed, clock_seconds=clock, time_source=source,
                best_line=line, depth=after[0].get('depth')))
            before = after
            progress.advance(task)
    return rows, initial


def fmt(value, spec='.1f'):
    return '—' if value is None else format(value, spec)


def print_report(game, rows, args):
    title = f"{game.headers.get('White')} ({game.headers.get('WhiteElo', '?')}) vs {game.headers.get('Black')} ({game.headers.get('BlackElo', '?')}) | {game.headers.get('Result', '*')}"
    console.print(Text(title, style='bold'))
    console.print(Text(f"{game.headers.get('Date', '')} | ECO {game.headers.get('ECO','?')} | {game.headers.get('Termination','')}"))
    if args.compact:
        table = Table('Move', 'White / eval / grade', 'Black / eval / grade')
        grouped = {}
        for r in rows:
            number = r['move'].split('.')[0]
            cell = Text(f"{r['san']}  {r['eval_after']}  ")
            cell.append(r['classification'], style=colors[r['classification']])
            grouped.setdefault(number, {})[r['side']] = cell
        for number, pair in grouped.items():
            table.add_row(number, pair.get('White','—'), pair.get('Black','—'))
    else:
        table = Table('Move', 'Eval (W)', 'Grade', 'Best', 'CPL', 'EP loss', 'Think(s)', 'Clock')
        for r in rows:
            table.add_row(r['move'], r['eval_after'], Text(r['classification'], style=colors[r['classification']]),
                r['best_move'], fmt(r['centipawn_loss'],'d'), fmt(r['expected_points_loss'])+'%',
                fmt(r['think_seconds']), clock_text(r['clock_seconds']))
    console.print(table)
    summary = Table('Metric', 'White', 'Black', title='Game summary (local estimates)')
    sides = [[r for r in rows if r['side']==s] for s in ('White','Black')]
    def mean(rs, key):
        vals = [r[key] for r in rs if r[key] is not None]
        return f'{statistics.mean(vals):.1f}' if vals else '—'
    summary.add_row('Moves', *(str(len(s)) for s in sides))
    summary.add_row('Mean move accuracy / 100', *(mean(s,'move_accuracy') for s in sides))
    summary.add_row('Mean CPL (non-mate)', *(mean(s,'centipawn_loss') for s in sides))
    summary.add_row('Mean think time (s)', *(mean(s,'think_seconds') for s in sides))
    counts = [Counter(r['classification'] for r in s) for s in sides]
    for kind in colors:
        if any(c[kind] for c in counts):
            summary.add_row(Text(kind, style=colors[kind]), *(str(c[kind]) for c in counts))
    console.print(summary)
    swings = sorted(rows, key=lambda r:r['expected_points_loss'], reverse=True)[:5]
    if swings:
        table = Table('Move', 'Eval before → after', 'EP lost', 'Better continuation', title='Biggest turning points')
        for r in swings:
            if r['expected_points_loss'] <= 0: continue
            table.add_row(r['move'], f"{r['eval_before']} → {r['eval_after']}", f"{r['expected_points_loss']:.1f}%", r['best_line'] or '—')
        console.print(table)
    console.print('[dim]Positive eval = White advantage; EP loss = estimated expected points lost by mover. Grades and accuracy are not Chess.com scores.[/dim]')


def graphs(rows, initial, args):
    import plotext as plt
    width = min(shutil.get_terminal_size((100, 25)).columns, 140)
    def start(title, ylabel):
        plt.clear_figure()
        plt.plotsize(width, 19)
        plt.title(title)
        plt.xlabel('Half-move (ply)')
        plt.ylabel(ylabel)
    def end(): plt.show()
    x = [0] + [r['ply'] for r in rows]
    cap = args.eval_cap
    clip = lambda n: max(-cap, min(cap, n))
    start(f'Evaluation (White POV; clipped to +/-{cap:g}, mate at edge)', 'Pawns')
    plt.plot(x, [clip(initial.score(mate_score=100000)/100)] + [clip(r['graph_eval']) for r in rows], color='cyan')
    plt.horizontal_line(0, color='gray')
    plt.ylim(-cap,cap)
    end()
    start('White expected points (Stockfish WDL model)', 'Percent')
    plt.plot(x, [100*points(initial, 0)] + [100*r['expected_white'] for r in rows], color='green')
    plt.horizontal_line(50, color='gray')
    plt.ylim(0,100)
    end()
    for field, title, unit, factor in [('clock_seconds','Clock remaining','Minutes',60), ('think_seconds','Time spent on each move','Seconds',1)]:
        if not any(r[field] is not None for r in rows): continue
        start(title, unit)
        for side, color in [('White','cyan'), ('Black','red')]:
            values = [(r['ply'],r[field]/factor) for r in rows if r['side']==side and r[field] is not None]
            if values:
                xx, yy = zip(*values)
                if field == 'think_seconds': plt.scatter(list(xx),list(yy),label=side,color=color)
                else: plt.plot(list(xx),list(yy),label=side,color=color)
        end()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('pgn', help='PGN filename, or - for stdin (first game only)')
    p.add_argument('--depth', type=int, default=16, help='Search depth (default 16)')
    p.add_argument('--seconds', type=float, help='Optional maximum seconds per position, in addition to depth')
    p.add_argument('--threads', type=int, default=2)
    p.add_argument('--hash', type=int, default=128, help='Engine hash memory in MB')
    p.add_argument('--engine', help='Path to Stockfish executable')
    p.add_argument('--book', help='Optional Polyglot opening book (.bin)')
    p.add_argument('--great', action='store_true', help='Search two alternatives; enable approximate Great! classification')
    p.add_argument('--compact', action='store_true', help='Pair White and Black moves in one row')
    p.add_argument('--csv', metavar='FILE', help='Save detailed per-move CSV')
    p.add_argument('--no-graphs', action='store_true')
    p.add_argument('--eval-cap', type=float, default=10, help='Evaluation graph limit in pawns')
    args = p.parse_args()
    if min(args.depth,args.threads,args.hash,args.eval_cap) <= 0 or (args.seconds is not None and args.seconds <= 0):
        p.error('Depth, threads, hash, eval-cap and seconds must be positive')
    executable = engine_path(args.engine)
    if not executable: p.error('Stockfish not found. Install it or use --engine /path/to/stockfish')
    with ExitStack() as stack:
        f = sys.stdin if args.pgn=='-' else stack.enter_context(open(args.pgn, encoding='utf-8-sig', errors='replace'))
        game = chess.pgn.read_game(f)
        if game is None or game.errors: p.error('Invalid or empty PGN: '+str(game.errors if game else 'no game'))
        if not game.variations: p.error('PGN has no moves')
        engine = stack.enter_context(chess.engine.SimpleEngine.popen_uci(executable))
        options = {key: value for key,value in [('Threads',args.threads),('Hash',args.hash)] if key in engine.options}
        engine.configure(options)
        book = stack.enter_context(chess.polyglot.open_reader(args.book)) if args.book else None
        console.print(Text(f"Engine: {engine.id.get('name','Stockfish')} | depth {args.depth} | {'MultiPV 2' if args.great else 'MultiPV 1'}"))
        rows, initial = review(game,engine,args,book)
    print_report(game,rows,args)
    if args.csv:
        with open(args.csv,'w',newline='',encoding='utf-8') as f:
            writer = csv.DictWriter(f,fieldnames=[k for k in rows[0] if k!='graph_eval'],extrasaction='ignore')
            writer.writeheader(); writer.writerows(rows)
        console.print(Text(f'CSV saved: {args.csv}'))
    if not args.no_graphs:
        try: graphs(rows,initial,args)
        except ImportError: console.print('[yellow]Install plotext==5.3.2 to display graphs.[/yellow]')


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, chess.engine.EngineError) as e:
        print(f'Error: {e}',file=sys.stderr)
        sys.exit(1)
