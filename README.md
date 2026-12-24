# Java Bytecode Subset Simulator

A Python 3 implementation of a simplified Java Bytecode simulator developed as part of the **DSA Lab Exam 1 project**.

## Project Overview

This project simulates a subset of Java Bytecode instructions using Python. It supports arithmetic operations, local variables, conditional branching, and input/output operations.

## Supported Instructions

```text
ldc, iload, istore, iadd, isub, imul, idiv,
ifeq, iflt, ifgt, read, print
```

## Project Structure

```text
DSA-Lab-Project/
├── simulator.py
├── DESIGN_EXPLANATION.txt
├── README.md
├── test_a_min_max.txt
├── test_b_sort_5.txt
└── test_c_matrix_sum.txt
```

## Test Programs

| Test file | Description |
|---|---|
| `test_a_min_max.txt` | Finds minimum and maximum of 3 integers |
| `test_b_sort_5.txt` | Sorts 5 integers |
| `test_c_matrix_sum.txt` | Calculates the sum of two 2×2 matrices |

## Simulator Limits

- Operand stack maximum size: 10
- Local variables: 10 (indices 0–9)
- Maximum instructions: 1000

## How to Run

**Requirements:** Python 3

Run the simulator from the project directory:

```bash
python simulator.py test_a_min_max.txt
```

Run the other test programs:

```bash
python simulator.py test_b_sort_5.txt
python simulator.py test_c_matrix_sum.txt
```

**Note:** The simulator may wait silently for keyboard input when executing programs containing the `read` instruction. Enter the required integers one by one and press Enter.

## Execution Rules

- Branch targets use zero-based instruction numbers.
- Blank lines are ignored.
- Lines beginning with `#` are treated as comments.

## Technologies Used

- Python 3
- Data Structures and Algorithms
- Stack-based instruction simulation

## Author

Tanu  
B.Tech Computer Science and Engineering
