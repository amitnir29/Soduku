import random
from dataclasses import dataclass
from typing import List, Optional, Tuple

Board = List[List[int]]


@dataclass
class Puzzle:
    grid: Board
    solution: Board
    difficulty: str


def make_empty_board() -> Board:
    return [[0 for _ in range(9)] for _ in range(9)]


def copy_board(board: Board) -> Board:
    return [row[:] for row in board]


def find_empty(board: Board) -> Optional[Tuple[int, int]]:
    for r in range(9):
        for c in range(9):
            if board[r][c] == 0:
                return r, c
    return None


def is_valid(board: Board, r: int, c: int, val: int) -> bool:
    # Row and column
    for i in range(9):
        if board[r][i] == val:
            return False
        if board[i][c] == val:
            return False
    # 3x3 box
    br = (r // 3) * 3
    bc = (c // 3) * 3
    for i in range(3):
        for j in range(3):
            if board[br + i][bc + j] == val:
                return False
    return True


def solve_board(board: Board) -> bool:
    empty = find_empty(board)
    if not empty:
        return True
    r, c = empty
    for num in range(1, 10):
        if is_valid(board, r, c, num):
            board[r][c] = num
            if solve_board(board):
                return True
            board[r][c] = 0
    return False


def count_solutions(board: Board, limit: int = 2) -> int:
    # Backtracking counting with early exit when exceeding limit
    count = 0

    def backtrack() -> bool:
        nonlocal count
        if count >= limit:
            return True  # early exit
        empty = find_empty(board)
        if not empty:
            count += 1
            return count >= limit
        r, c = empty
        for num in range(1, 10):
            if is_valid(board, r, c, num):
                board[r][c] = num
                if backtrack():
                    if count >= limit:
                        board[r][c] = 0
                        return True
                board[r][c] = 0
        return False

    backtrack()
    return count


def fill_board_random(board: Board) -> bool:
    # Fill the board completely using randomized backtracking
    empty = find_empty(board)
    if not empty:
        return True
    r, c = empty
    nums = list(range(1, 10))
    random.shuffle(nums)
    for num in nums:
        if is_valid(board, r, c, num):
            board[r][c] = num
            if fill_board_random(board):
                return True
            board[r][c] = 0
    return False


def generate_puzzle(difficulty: str = "Medium") -> Puzzle:
    # Step 1: generate full solved board
    board = make_empty_board()
    fill_board_random(board)
    solution = copy_board(board)

    # Step 2: carve cells while keeping uniqueness
    # Target removals based on difficulty
    difficulty = difficulty.capitalize()
    targets = {
        "Easy": 40,   # clues ~40
        "Medium": 32, # clues ~32
        "Hard": 26,   # clues ~26
    }
    target_clues = targets.get(difficulty, 32)
    to_remove = 81 - target_clues

    # Remove cells in symmetric pairs for aesthetics
    positions = [(r, c) for r in range(9) for c in range(9)]
    random.shuffle(positions)

    removed = 0
    puzzle = copy_board(board)

    def unique_after_remove(r1: int, c1: int, r2: int, c2: int) -> bool:
        saved1, saved2 = puzzle[r1][c1], puzzle[r2][c2]
        puzzle[r1][c1] = 0
        puzzle[r2][c2] = 0
        test = copy_board(puzzle)
        sols = count_solutions(test, limit=2)
        if sols == 1:
            return True
        # revert and report failure
        puzzle[r1][c1] = saved1
        puzzle[r2][c2] = saved2
        return False

    for r, c in positions:
        if removed >= to_remove:
            break
        if puzzle[r][c] == 0:
            continue
        r2, c2 = 8 - r, 8 - c  # symmetry
        if (r, c) == (r2, c2):
            # center cell; handle singly
            saved = puzzle[r][c]
            puzzle[r][c] = 0
            test = copy_board(puzzle)
            sols = count_solutions(test, limit=2)
            if sols == 1:
                removed += 1
            else:
                puzzle[r][c] = saved
            continue
        if puzzle[r2][c2] == 0:
            continue
        if unique_after_remove(r, c, r2, c2):
            removed += 2

    return Puzzle(grid=puzzle, solution=solution, difficulty=difficulty)


def is_conflict(board: Board, r: int, c: int, val: int) -> bool:
    if val == 0:
        return False
    # Check row
    for j in range(9):
        if j != c and board[r][j] == val:
            return True
    # Check col
    for i in range(9):
        if i != r and board[i][c] == val:
            return True
    # Check box
    br = (r // 3) * 3
    bc = (c // 3) * 3
    for i in range(br, br + 3):
        for j in range(bc, bc + 3):
            if (i, j) != (r, c) and board[i][j] == val:
                return True
    return False

