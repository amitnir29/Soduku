import sys
import time
import tkinter as tk
from tkinter import ttk, messagebox
from typing import Dict, Optional, Set, Tuple

from sudoku.engine import Puzzle, generate_puzzle, copy_board


CellPos = Tuple[int, int]


class CellCanvas(tk.Canvas):
    def __init__(self, master, row: int, col: int, size=54, **kwargs):
        super().__init__(master, width=size, height=size, highlightthickness=0, **kwargs)
        self.size = size
        self.row = row
        self.col = col
        self.value = 0
        self.given = False
        self.notes: Set[int] = set()
        self.selected = False
        self.peer = False
        self.conflict = False
        self.bg_normal = "#ffffff"
        self.bg_selected = "#cfe8ff"
        self.bg_peer = "#e9f3ff"
        self.bg_conflict = "#ffd6d6"
        self.fg_given = "#1a1a1a"
        self.fg_user = "#16a34a"  # brighter green
        self.fg_pending = "#2563eb"  # blue for unchecked entries
        self.fg_conflict = "#dc2626"  # vivid red
        self.note_color = "#666666"
        self.grid_line = "#cbd5e1"
        self.font_main = ("Helvetica", int(size * 0.42), "bold")
        self.font_note = ("Helvetica", int(size * 0.16))
        self.bind("<Configure>", lambda e: self.redraw())

    def set_state(self, value: int, given: bool, notes: Optional[Set[int]] = None):
        self.value = value
        self.given = given
        self.notes = set(notes or set())
        self.redraw()

    def set_flags(self, selected: bool, peer: bool, conflict: bool, pending: bool = False):
        self.selected = selected
        self.peer = peer
        self.conflict = conflict
        self.pending_mode = pending
        self.redraw()

    def redraw(self):
        self.delete("all")
        size = self.size
        if self.conflict:
            bg = self.bg_conflict
        elif self.selected:
            bg = self.bg_selected
        elif self.peer:
            bg = self.bg_peer
        else:
            bg = self.bg_normal
        self.create_rectangle(0, 0, size, size, fill=bg, outline=bg)

        if self.value:
            if self.conflict:
                color = self.fg_conflict
            elif self.given:
                color = self.fg_given
            elif getattr(self, "pending_mode", False):
                color = self.fg_pending
            else:
                color = self.fg_user
            self.create_text(size // 2, size // 2, text=str(self.value), fill=color, font=self.font_main)
        elif self.notes:
            # Draw pencil marks in 3x3 grid
            cell = size / 3
            for n in range(1, 10):
                r = (n - 1) // 3
                c = (n - 1) % 3
                x = c * cell + cell / 2
                y = r * cell + cell / 2
                if n in self.notes:
                    self.create_text(x, y, text=str(n), fill=self.note_color, font=self.font_note)

        # Draw thin grid lines (top and left to avoid double thickness)
        # outer right/bottom edges are drawn only for last row/col
        gl = self.grid_line
        # top line
        self.create_line(0, 0, size, 0, fill=gl, width=1)
        # left line
        self.create_line(0, 0, 0, size, fill=gl, width=1)
        # bottom border for last row
        if self.row == 8:
            self.create_line(0, size - 1, size, size - 1, fill=gl, width=1)
        # right border for last column
        if self.col == 8:
            self.create_line(size - 1, 0, size - 1, size, fill=gl, width=1)


class SudokuApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Sudoku")
        self.configure(bg="#f5f7fb")
        self.resizable(False, False)

        self.puzzle: Optional[Puzzle] = None
        self.grid_values = [[0 for _ in range(9)] for _ in range(9)]
        self.given = [[False for _ in range(9)] for _ in range(9)]
        self.notes: Dict[CellPos, Set[int]] = {}
        self.selected: Optional[CellPos] = None
        self.notes_mode = tk.BooleanVar(value=False)
        self.auto_check = tk.BooleanVar(value=True)
        self.difficulty = tk.StringVar(value="Medium")
        self.start_time = time.time()
        self.timer_running = False
        self.undo_stack = []  # list of (pos, prev_value, prev_notes, new_value, new_notes)

        # Stats
        self.stats_moves = 0
        self.stats_hints = 0

        self._build_ui()
        self.new_game()

    # UI construction
    def _build_ui(self):
        wrapper = ttk.Frame(self, padding=10)
        wrapper.grid(row=0, column=0)

        # Top bar: difficulty, new game, timer
        top = ttk.Frame(wrapper)
        top.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        ttk.Label(top, text="Difficulty:").grid(row=0, column=0, padx=(0, 6))
        diff = ttk.Combobox(top, textvariable=self.difficulty, values=["Easy", "Medium", "Hard"], width=8, state="readonly")
        diff.grid(row=0, column=1)
        ttk.Button(top, text="New Game", command=self.new_game).grid(row=0, column=2, padx=(10, 0))
        self.timer_label = ttk.Label(top, text="00:00")
        self.timer_label.grid(row=0, column=3, padx=(12, 0))
        # Stats area (moves, hints)
        self.moves_label = ttk.Label(top, text="Moves: 0")
        self.moves_label.grid(row=0, column=4, padx=(12, 0))
        self.hints_label = ttk.Label(top, text="Hints: 0")
        self.hints_label.grid(row=0, column=5, padx=(8, 0))

        # Board
        board_frame = ttk.Frame(wrapper)
        board_frame.grid(row=1, column=0)
        self.cells: Dict[CellPos, CellCanvas] = {}

        # Build a grid with separator rows/cols for thick 3x3 borders
        sep_color = "#334155"  # dark slate
        sep_thick = 3

        # Horizontal separators (after row 2 and 5)
        for sep_row in (3, 7):
            f = tk.Frame(board_frame, bg=sep_color, height=sep_thick)
            f.grid(row=sep_row, column=0, columnspan=11, sticky="nsew")
            board_frame.grid_rowconfigure(sep_row, minsize=sep_thick)

        # Vertical separators (after col 2 and 5)
        for sep_col in (3, 7):
            f = tk.Frame(board_frame, bg=sep_color, width=sep_thick)
            f.grid(row=0, column=sep_col, rowspan=11, sticky="nsew")
            board_frame.grid_columnconfigure(sep_col, minsize=sep_thick)

        # Create 9x9 cells placed around separators
        for r in range(9):
            for c in range(9):
                rr = r + (1 if r >= 3 else 0) + (1 if r >= 6 else 0)
                cc = c + (1 if c >= 3 else 0) + (1 if c >= 6 else 0)
                cell = CellCanvas(board_frame, row=r, col=c, size=54)
                cell.grid(row=rr, column=cc)
                cell.bind("<Button-1>", lambda e, pos=(r, c): self.on_cell_click(pos))
                self.cells[(r, c)] = cell

        # Controls
        controls = ttk.Frame(wrapper)
        controls.grid(row=2, column=0, pady=(10, 0))

        # Number buttons
        num_frame = ttk.Frame(controls)
        num_frame.grid(row=0, column=0)
        for n in range(1, 10):
            ttk.Button(num_frame, text=str(n), width=3, command=lambda x=n: self.handle_number(x)).grid(row=0, column=n - 1, padx=1)

        # Ops
        ops_frame = ttk.Frame(controls)
        ops_frame.grid(row=1, column=0, pady=(6, 0))
        ttk.Button(ops_frame, text="Erase", width=6, command=self.erase_cell).grid(row=0, column=0, padx=3)
        ttk.Button(ops_frame, text="Hint", width=6, command=self.hint).grid(row=0, column=1, padx=3)
        ttk.Button(ops_frame, text="Undo", width=6, command=self.undo).grid(row=0, column=2, padx=3)
        ttk.Button(ops_frame, text="Check", width=6, command=self.check_mistakes).grid(row=0, column=3, padx=3)
        ttk.Checkbutton(ops_frame, text="Notes", variable=self.notes_mode).grid(row=0, column=4, padx=6)
        ttk.Checkbutton(ops_frame, text="Auto-Check", variable=self.auto_check, command=self.refresh_board).grid(row=0, column=5, padx=6)

        # Key bindings
        self.bind_all("<Key>", self.on_key)

    # Game logic
    def new_game(self):
        try:
            self.puzzle = generate_puzzle(self.difficulty.get())
        except Exception as e:
            messagebox.showerror("Error", f"Failed to generate puzzle: {e}")
            return
        self.grid_values = copy_board(self.puzzle.grid)
        self.given = [[self.puzzle.grid[r][c] != 0 for c in range(9)] for r in range(9)]
        self.notes.clear()
        self.selected = None
        self.undo_stack.clear()
        self.stats_moves = 0
        self.stats_hints = 0
        self.start_time = time.time()
        if not self.timer_running:
            self.timer_running = True
            self.after(1000, self.update_timer)
        self.update_stats_labels()
        self.refresh_board()

    def update_timer(self):
        if not self.timer_running:
            return
        elapsed = int(time.time() - self.start_time)
        mm = elapsed // 60
        ss = elapsed % 60
        self.timer_label.config(text=f"{mm:02d}:{ss:02d}")
        self.after(1000, self.update_timer)

    def on_cell_click(self, pos: CellPos):
        self.selected = pos
        self.refresh_board()

    def on_key(self, event):
        if not self.selected:
            return
        key = event.keysym
        if key in ["BackSpace", "Delete"]:
            self.erase_cell()
            return
        if key.isdigit():
            n = int(key)
            if 1 <= n <= 9:
                self.handle_number(n)

    def handle_number(self, n: int):
        if not self.selected:
            return
        r, c = self.selected
        if self.given[r][c]:
            return

        prev_value = self.grid_values[r][c]
        prev_notes = set(self.notes.get((r, c), set()))

        if self.notes_mode.get():
            notes = set(self.notes.get((r, c), set()))
            if n in notes:
                notes.remove(n)
            else:
                notes.add(n)
            self.notes[(r, c)] = notes
            new_value = prev_value
            new_notes = set(notes)
        else:
            self.grid_values[r][c] = n
            self.notes.pop((r, c), None)
            new_value = n
            new_notes = set()

        self.undo_stack.append(((r, c), prev_value, prev_notes, new_value, new_notes))
        # Update stats for value moves and mistakes
        if not self.notes_mode.get() and prev_value != new_value:
            self.stats_moves += 1
            self.update_stats_labels()
        self.refresh_board()
        self.check_complete()

    def erase_cell(self):
        if not self.selected:
            return
        r, c = self.selected
        if self.given[r][c]:
            return
        prev_value = self.grid_values[r][c]
        prev_notes = set(self.notes.get((r, c), set()))
        self.grid_values[r][c] = 0
        self.notes.pop((r, c), None)
        self.undo_stack.append(((r, c), prev_value, prev_notes, 0, set()))
        self.refresh_board()

    def undo(self):
        if not self.undo_stack:
            return
        (r, c), prev_val, prev_notes, _, _ = self.undo_stack.pop()
        self.grid_values[r][c] = prev_val
        if prev_notes:
            self.notes[(r, c)] = set(prev_notes)
        else:
            self.notes.pop((r, c), None)
        self.refresh_board()

    def hint(self):
        if not self.puzzle:
            return
        # Prefer the currently selected, editable cell
        if self.selected is not None:
            r, c = self.selected
            if not self.given[r][c]:
                val = self.grid_values[r][c]
                sol = self.puzzle.solution[r][c]
                if val != sol:
                    prev_value = val
                    prev_notes = set(self.notes.get((r, c), set()))
                    self.grid_values[r][c] = sol
                    self.notes.pop((r, c), None)
                    self.undo_stack.append(((r, c), prev_value, prev_notes, sol, set()))
                    self.stats_hints += 1
                    self.stats_moves += 1  # count hint as a move
                    self.update_stats_labels()
                    self.refresh_board()
                    self.check_complete()
                    return
        # Fallback: Find first empty or incorrect cell and fill from solution
        for r in range(9):
            for c in range(9):
                if self.given[r][c]:
                    continue
                val = self.grid_values[r][c]
                sol = self.puzzle.solution[r][c]
                if val != sol:
                    prev_value = val
                    prev_notes = set(self.notes.get((r, c), set()))
                    self.grid_values[r][c] = sol
                    self.notes.pop((r, c), None)
                    self.undo_stack.append(((r, c), prev_value, prev_notes, sol, set()))
                    self.stats_hints += 1
                    self.stats_moves += 1  # count hint as a move
                    self.update_stats_labels()
                    self.selected = (r, c)
                    self.refresh_board()
                    self.check_complete()
                    return

    def check_complete(self):
        if not self.puzzle:
            return
        # All filled and matches solution
        for r in range(9):
            for c in range(9):
                if self.grid_values[r][c] != self.puzzle.solution[r][c]:
                    return
        self.timer_running = False
        messagebox.showinfo("Congrats!", "You solved the puzzle!")

    def refresh_board(self):
        sel = self.selected
        # Compute conflicts and peers
        for r in range(9):
            for c in range(9):
                val = self.grid_values[r][c]
                conflict = False
                if self.auto_check.get() and self.puzzle and val != 0:
                    # Only flag conflicts if value contradicts the solution
                    conflict = (val != self.puzzle.solution[r][c])
                selected = sel == (r, c)
                peer = False
                if sel is not None and not selected:
                    sr, sc = sel
                    if r == sr or c == sc or (r // 3 == sr // 3 and c // 3 == sc // 3):
                        peer = True
                cell = self.cells[(r, c)]
                cell.set_state(value=val, given=self.given[r][c], notes=self.notes.get((r, c)))
                pending = (not self.auto_check.get()) and (not self.given[r][c]) and (val != 0)
                cell.set_flags(selected=selected, peer=peer, conflict=conflict, pending=pending)

    def count_mistakes(self) -> int:
        if not self.puzzle:
            return 0
        mistakes = 0
        for r in range(9):
            for c in range(9):
                val = self.grid_values[r][c]
                if val != 0 and not self.given[r][c] and val != self.puzzle.solution[r][c]:
                    mistakes += 1
        return mistakes

    def check_mistakes(self):
        m = self.count_mistakes()
        messagebox.showinfo("Check", f"Current mistakes: {m}")

    def update_stats_labels(self):
        self.moves_label.config(text=f"Moves: {self.stats_moves}")
        self.hints_label.config(text=f"Hints: {self.stats_hints}")


def main():
    app = SudokuApp()
    try:
        app.mainloop()
    except KeyboardInterrupt:
        sys.exit(0)


if __name__ == "__main__":
    main()
