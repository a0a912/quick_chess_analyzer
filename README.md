# Chess Terminal Review

A local, command-line chess game analyser that uses Stockfish to review PGN files. It provides colour-coded move classifications, position evaluations, player statistics, terminal graphs and CSV exports without requiring an online analysis service or a premium chess subscription.

Designed for Chess.com PGN exports, but compatible with standard PGN files from other sources. Once the dependencies and engine are installed, analysis runs offline.

## Features

- Move-by-move analysis, including algebraic notation, evaluation and Stockfish's recommended move.
- Approximate move classifications: Book, Forced, Best, Great!, Excellent, Good, Inaccuracy, Mistake and Blunder.
- Centipawn loss (CPL), expected points lost and estimated move accuracy.
- Player summaries and the five biggest turning points, with recommended continuations.
- Clock and thinking-time analysis when the PGN contains timing metadata.
- Four graphs rendered directly in the terminal: evaluation, expected points, remaining clock and thinking time (the last two require timing data).
- Compact, traditional move-pair display and detailed per-move CSV export.
- Configurable engine depth, time limit, CPU threads, hash memory and optional opening book.

## Requirements

- Linux (instructions below target Debian, Ubuntu and Linux Mint).
- Python 3 (a recent Python 3.10+ installation is recommended).
- [Stockfish](https://stockfishchess.org/), installed as a UCI-compatible executable.
- Python libraries: [python-chess](https://python-chess.readthedocs.io/), [Rich](https://github.com/Textualize/rich) and [Plotext](https://github.com/piccolomo/plotext) (version 5.3.2).

A terminal with ANSI colour and Unicode support is recommended for the best display. Plotext is optional when graphs are disabled.

## Installation

### 1. Install the system dependencies

```bash
sudo apt update
sudo apt install stockfish python3 python3-pip python3-venv
```

On other Linux distributions, use the equivalent package manager or install Stockfish from its official website.

### 2. Get the script

Clone or download this repository using GitHub's **Code** menu, then open a terminal in the directory containing `chess_review.py`.

### 3. Create a virtual environment

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 4. Install the Python dependencies

```bash
python -m pip install python-chess rich plotext==5.3.2
```

### 5. Check the installation

```bash
python chess_review.py --help
```

The script searches for Stockfish on your `PATH`, then in `/usr/games/stockfish` and `/usr/local/bin/stockfish`. You can override the executable with `--engine`.

When returning to the project in a new terminal session, activate the environment again with `source .venv/bin/activate`.

## Quick start

Export or copy a PGN from Chess.com (or another chess service) and save it as `game.pgn` in the project directory. Preserve the clock and timestamp annotations if you want timing statistics.

A minimal valid PGN looks like this:

```pgn
[Event "Example Game"]
[White "Player A"]
[Black "Player B"]
[Result "1-0"]

1. e4 e5 2. Bc4 Nc6 3. Qh5 Nf6 4. Qxf7# 1-0
```

Run the review:

```bash
python chess_review.py game.pgn
```

Or pass PGN data through standard input:

```bash
cat game.pgn | python chess_review.py -
```

The program analyses the first game in the PGN, following its main line. It does not recursively review annotated variations or process a multi-game collection in one invocation.

## Usage examples

| Task | Command |
| --- | --- |
| Standard review | `python chess_review.py game.pgn` |
| Compact move-pair table | `python chess_review.py game.pgn --compact` |
| Quick analysis | `python chess_review.py game.pgn --depth 10` |
| Deeper analysis | `python chess_review.py game.pgn --depth 20` |
| Limit search time | `python chess_review.py game.pgn --seconds 1` |
| Use more CPU and engine memory | `python chess_review.py game.pgn --threads 8 --hash 512` |
| Enable experimental Great! detection | `python chess_review.py game.pgn --great` |
| Use an opening book | `python chess_review.py game.pgn --book openings.bin` |
| Export results to CSV | `python chess_review.py game.pgn --csv analysis.csv` |
| Disable terminal graphs | `python chess_review.py game.pgn --no-graphs` |
| Expand evaluation graph range | `python chess_review.py game.pgn --eval-cap 15` |
| Specify the engine executable | `python chess_review.py game.pgn --engine /usr/games/stockfish` |

Options can be combined. For example, a deeper review with CSV export and experimental Great! classification:

```bash
python chess_review.py game.pgn \
    --depth 20 \
    --threads 8 \
    --hash 512 \
    --great \
    --csv analysis.csv
```

## Command-line reference

```text
python chess_review.py PGN [options]
```

| Argument | Default | Description |
| --- | --- | --- |
| `PGN` | Required | Path to a PGN file, or `-` for standard input. |
| `--depth N` | `16` | Engine search depth per position. |
| `--seconds N` | Unset | Additional search-time limit in seconds per position. The engine can stop when either the depth or time limit is reached. |
| `--threads N` | `2` | Number of engine search threads. |
| `--hash N` | `128` | Engine hash memory in MB. |
| `--engine PATH` | Auto-detect | Path or executable name of the chess engine. |
| `--book FILE` | Unset | Optional Polyglot `.bin` opening book. |
| `--great` | Off | Search two candidate moves (MultiPV 2) to enable the approximate Great! classification. |
| `--compact` | Off | Pair White and Black moves in a single row. |
| `--csv FILE` | Unset | Write detailed move data to the specified CSV file. An existing file at that path will be overwritten. |
| `--no-graphs` | Off | Skip terminal graphs. |
| `--eval-cap N` | `10` | Clip the evaluation graph to +/- N pawns. Does not change the table or CSV evaluations. |
| `-h`, `--help` | — | Show available arguments. |

Increasing depth or enabling `--great` generally increases analysis time. Engine results can vary with Stockfish version, depth, search limits and hardware.

## Understanding the output

### Move-by-move review

The default report contains one row per half-move (ply). Compact mode pairs White and Black moves by full-move number.

Example layout (illustrative values, not actual engine output):

```text
Move       Eval (W)   Grade       Best     CPL   EP loss  Think(s)  Clock
1.d4          +0.25   Best        d4         0      0.0%       1.5  29:58
1...d5        +0.28   Excellent   Nf6        3      0.4%       8.7  29:51
2.Nf3         +0.26   Best        Nf3        2      0.0%      10.0  29:48
```

| Column | Meaning |
| --- | --- |
| Move | Full-move number and standard algebraic notation (SAN). |
| Eval (W) | Evaluation after the move, always from White's perspective. Positive favours White; negative favours Black. |
| Grade | Locally calculated move classification. |
| Best | Stockfish's preferred move in the position before the played move. |
| CPL | Non-negative centipawn loss from the mover's perspective. Omitted when a mate score is involved. |
| EP loss | Estimated expected points lost by the player who made the move, expressed in percentage points. |
| Think(s) | Recorded or estimated thinking time in seconds. |
| Clock | Player's remaining clock after the move, displayed to whole seconds. |

An evaluation of `+1.50` means Stockfish favours White by 1.50 pawn-equivalent units; it is not necessarily a literal material advantage. `-M3` means Black has a predicted forced mate in three moves. `+M3` means White has one.

### Move classifications

Stockfish does not natively assign Chess.com-style move grades. This script estimates them using the change in expected points from the mover's perspective, based on python-chess's Stockfish 16 win/draw/loss (WDL) model.

| Grade | Local rule |
| --- | --- |
| Book | The played move appears in the supplied Polyglot opening book. |
| Forced | Only one legal move was available. |
| Great! | With `--great`, the best move is at least 20 percentage points better than the second candidate and loses less than 2 points. |
| Best | Engine's preferred move or effectively zero expected-points loss, provided no higher-priority rule applies. |
| Excellent | Positive loss below 2 percentage points, unless classified as Best or another higher-priority grade. |
| Good | Loss of 2 to less than 5 percentage points. |
| Inaccuracy | Loss of 5 to less than 10 percentage points. |
| Mistake | Loss of 10 to less than 20 percentage points. |
| Blunder | Loss of at least 20 percentage points. |

Book and Forced take precedence. The Great! rule is experimental. Loss-based Good, Inaccuracy, Mistake and Blunder thresholds take precedence over Best.

Expected points are calculated as `P(win) + 0.5 × P(draw)`. They are not a pure win probability, nor are they adjusted for either player's rating. Negative measured losses are clamped to zero to reduce the effect of search fluctuations.

**These are local estimates, not official Chess.com or Lichess grades.** Brilliant move detection is not implemented. Opening book classifications require a separately supplied Polyglot book; ECO headers alone do not provide book moves.

### Summary and turning points

The game summary includes the number of moves, mean move accuracy, average non-mate centipawn loss, mean thinking time and classification counts for both players. It also lists up to five of the largest expected-points losses, including Stockfish's preferred continuation from the position before the move.

The accuracy score adapts the exponential move-accuracy formula documented by [Lichess](https://lichess.org/page/accuracy), but uses Stockfish expected-points loss and an arithmetic mean. It should not be interpreted as the official accuracy score of either chess platform.

### Terminal graphs

The program uses Plotext to display these graphs directly in the terminal:

| Graph | Description |
| --- | --- |
| Evaluation | White-perspective evaluation throughout the game, with a zero reference line. Extreme scores and mate values are clipped at the chosen graph limit. |
| White expected points | Stockfish's expected White score on a 0–100% scale. |
| Clock remaining | Remaining clock for each player, in minutes, when recorded. |
| Thinking time | Seconds spent on individual moves, when available. |

The horizontal axis is the half-move index (ply): 1 is White's first move, 2 is Black's first move, and so on. The evaluation and expected-points plots include the initial position at ply 0.

### Timing data

The script extracts `[%clk ...]` clock annotations. Thinking time is determined in the following order:

1. `[%emt ...]`: explicit elapsed move time in the PGN.
2. `[%timestamp ...]`: Chess.com-style integer timestamps, interpreted as tenths of a second.
3. Clock difference: the previous clock plus the increment, minus the current clock, for simple `TimeControl` values such as `1800` or `300+5`.

Clock-derived times are estimates; lag compensation or other clock adjustments can affect them. Missing timing metadata does not prevent position analysis.

## CSV export

```bash
python chess_review.py game.pgn --csv analysis.csv
```

The CSV contains one row per half-move and the following fields:

| Field(s) | Description |
| --- | --- |
| `ply`, `move`, `side`, `san` | Sequential move index, labelled move, colour and SAN. |
| `eval_before`, `eval_after` | White-perspective evaluation strings. |
| `centipawns_white`, `mate_white` | Raw White-perspective centipawn or mate score (as applicable). |
| `expected_white` | White's expected points, from 0 to 1. |
| `classification`, `best_move` | Local move grade and recommended move. |
| `centipawn_loss` | Centipawn loss from the mover's perspective. |
| `expected_points_loss` | Expected points lost, in percentage points (0–100). |
| `move_accuracy` | Estimated move accuracy (0–100). |
| `think_seconds`, `clock_seconds`, `time_source` | Timing data and its source. |
| `best_line` | Recommended continuation from before the move, up to eight plies. |
| `depth` | Search depth reported by the engine for the resulting position, when available. |

Missing values are exported as empty fields. The CSV can be opened in Excel, LibreOffice Calc, pandas or another data-analysis tool. Possible projects include tracking average CPL over time, comparing move quality with thinking time, and identifying recurring tactical mistakes.

## Troubleshooting

| Issue | Suggested fix |
| --- | --- |
| `Stockfish not found` | Install Stockfish or specify `--engine /usr/games/stockfish` (adjust the path as needed). |
| `ModuleNotFoundError` | Activate `.venv` and reinstall the Python dependencies. |
| `externally-managed-environment` | Use the virtual environment rather than installing packages into the system Python. |
| Review takes too long | Reduce `--depth`, add `--seconds`, or disable `--great`. |
| Graphs do not display correctly | Use a wider Unicode-capable terminal, install `plotext==5.3.2`, or use `--no-graphs`. |
| No Book classifications | Supply a valid Polyglot opening book with `--book`. |
| Missing clock or thinking times | Check whether the PGN includes clock, elapsed-time or timestamp annotations. |
| Invalid or empty PGN | Check that the file contains a valid game with legal moves. |

## Project structure

```text
.
├── chess_review.py    # Main analysis script
└── README.md          # Installation and usage guide
```

## Limitations and development status

- The program reviews one game's main line per invocation.
- Grades and accuracy are heuristic, not official Chess.com or Lichess results.
- Brilliant move detection is not implemented, and an opening book is not bundled.
- Evaluations are search-dependent; shallow analysis can miss tactics or misclassify moves.
- Clock data and timing accuracy depend on the source PGN.
- The initial script was syntax-checked, but a complete end-to-end Stockfish test has not yet been confirmed.

Potential future additions include multi-game batch review, historical performance dashboards, opening statistics, phase-specific accuracy, annotated PGN export and interactive terminal navigation.

## Acknowledgements

- [Stockfish](https://stockfishchess.org/) — chess engine.
- [python-chess](https://python-chess.readthedocs.io/) — PGN parsing, board representation and UCI communication.
- [Rich](https://github.com/Textualize/rich) — terminal tables and formatting.
- [Plotext](https://github.com/piccolomo/plotext) — terminal plotting.
- [Lichess accuracy documentation](https://lichess.org/page/accuracy) — inspiration for the approximate accuracy calculation.

This project is independent of and not affiliated with Chess.com, Lichess or the Stockfish project. The dependencies are distributed under their respective licenses.
