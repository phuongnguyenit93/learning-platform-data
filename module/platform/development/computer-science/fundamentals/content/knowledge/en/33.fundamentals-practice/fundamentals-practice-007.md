# Organizing Programs into Functions, Modules, and Clear Contracts

When first learning to program, one might place every statement in a single file executed top to bottom. That suffices for a small calculation, yet quickly becomes hard to maintain once a program must read data, validate errors, run algorithms, format output, and communicate with external systems. A change in file reading can inadvertently break a calculation; a function called in several places can fail because each caller interprets inputs differently.

To build a solid computer science foundation, you need to know how to **divide a problem into functions with clear responsibilities**, **group functions and data types into logically cohesive modules**, and define **contracts** between them. A contract specifies valid inputs, guaranteed outputs, possible errors, and caller responsibilities.

In this practice lesson, we develop a small Python program to analyze HTTP response logs. Through it, learners apply problem decomposition, data types, conditional logic, traversal algorithms, complexity, operating system file operations, and source organization for testability, adaptability, and reuse.

After this lesson, you will be able to:

- Turn a practical requirement into a list of responsibilities and input/output contracts.
- Distinguish functions, modules, packages, interfaces, and program entry points.
- Write and test functions with clear outputs, boundary validation, and intentional exception handling.
- Organize a processing pipeline extensible from CSV files to APIs or databases without rewriting statistical algorithms.

## 1. Starting from a Concrete Problem

A web service exports request statistics as CSV:

```csv
status_code,duration_ms
200,10
500,20
404,30
503,60
```

The program must:

1. Read a CSV file with two required columns: `status_code` and `duration_ms`.
2. Ensure HTTP status codes are integers between 100 and 599; duration is a finite non-negative number.
3. Count total requests and **5xx** responses (codes 500–599).
4. Compute average duration in milliseconds; if there are no records, display "N/A".
5. Print a human-readable summary to the terminal; if the data or file is invalid, report a meaningful error.

For the sample data, expected output is:

```text
Số yêu cầu: 4
Lỗi 5xx: 2 (50.0%)
Thời gian trung bình: 30.0 ms
```

An initial approach might put file opening, type parsing, summation, and printing inside one `run()` function. If the program later needs database input or JSON output, we would have to touch that same monolithic function. We can solve this cleanly by splitting into four questions:

| Question | Responsible Part | Outcome |
|---|---|---|
| What does a valid record look like? | Data model | `Request` and `Summary` with invariants |
| How is CSV converted into records? | Input parser | Stream of valid `Request`s or clear errors |
| How are metrics computed from records? | Statistics algorithm | A `Summary` |
| How are results delivered to the user? | Formatting and entry point | Report string, terminal output, and exit code |

Splitting is driven by **independent reasons to change**, not merely creating many files. If the data format later shifts from CSV to JSON, the average and 5xx counting algorithm can remain unchanged.

## 2. Functions as Behavioral Units with Contracts

A function accepts arguments, performs a defined behavior, and may return a result. Extracting functions names individual steps of problem-solving:

```python
def is_server_error(status_code: int) -> bool:
    """Return True if status_code is in the HTTP 5xx range."""
    return 500 <= status_code <= 599
```

This function has an **intention-revealing name**, **clear inputs**, **clear return type**, and testable behavior. However, the `int` type annotation in Python does not stop callers from passing a string or float at runtime. Thus a complete contract also states which values are valid and who enforces validation.

### 2.1. Preconditions, Postconditions, and Invariants

- **Precondition:** what must hold before calling. For instance, `status_code` must be a valid integer.
- **Postcondition:** what is guaranteed when the function returns normally. For instance, `is_server_error` returns `True` if and only if the code is in 500–599.
- **Invariant:** what must always hold for a valid object or state. For instance, a request record cannot have negative duration.

We can state the contract logically:

\[
\operatorname{isServerError}(c)=
\begin{cases}
\text{True}, & 500\le c\le599,\\
\text{False}, & \text{otherwise}.
\end{cases}
\]

Under the precondition that `c` is an integer from 100 to 599, the function always returns a Boolean. This is a **semantic** contract, not merely data shape.

### 2.2. How Much Should One Function Do?

A good function performs **one namable, clearly describable job**. There is no need to turn every statement into a separate function. Split when at least one practical reason exists: behavior needs independent testing, can be reused, has distinct error rules, or changes for an independent reason.

For example, `parse_duration` can convert a CSV cell to a number; `summarize` should only compute statistics from already-validated records. If `summarize` both reads files and computes statistics, testing the algorithm requires creating files on disk.

### 2.3. Pure Functions and Side Effects

A **pure function** produces the same output for the same inputs and causes no observable side effects such as writing files, making network calls, or mutating global state. Pure computational functions are easy to test and compose:

```python
def average(total_ms: float, count: int) -> float | None:
    if count < 0:
        raise ValueError("count must not be negative")
    if count == 0:
        return None
    return total_ms / count
```

`average` shows how to represent "no average available" with `None` instead of returning a misleading `0`. To make it a full contract for non-negative data, `total_ms` must also be checked or guaranteed by passing data from a validated data class. This illustrates that **type annotations, boundary validation, and calling rules must align**.

Not every function can be pure: programs must read files, call APIs, and write reports. An effective structure keeps **pure computation at the core** and concentrates **side effects at the boundaries**.

## 3. Modules, Packages, and Dependency Direction

In Python, a **module** is typically a `.py` file containing functions, classes, and constants. A **package** groups related modules under a shared namespace; a directory with `__init__.py` is the classic beginner-friendly package form.

Suggested layout for the example:

```text
project/
├── request_monitor/
│   ├── __init__.py
│   ├── model.py       # Data types and invariants
│   ├── parser.py      # CSV reading and validation
│   ├── stats.py       # Statistics calculation
│   ├── report.py      # Output text formatting
│   └── main.py        # Command-line interface
└── tests/
    ├── test_stats.py
    └── test_parser.py
```

These files are an **illustrative in-lesson project layout**; learners can create them in a practice project to experiment. Running commands from `project/` lets Python locate the `request_monitor` package on the import path.

Desired dependency direction:

```mermaid
flowchart TD
    A["main.py: CLI / file handling"] --> B["parser.py: CSV → Request"]
    A --> C["stats.py: Request → Summary"]
    A --> D["report.py: Summary → text"]
    B --> E["model.py: Request, Summary"]
    C --> E
    D --> E
```

`stats.py` does not need to know whether records came from CSV, HTTP, or an SQL table. `report.py` does not need to open files. This separation is **low coupling**: components depend on as few details of one another as possible. Each module should also exhibit **high cohesion**: elements inside it serve closely related responsibilities.

### 3.1. Public Contracts Between Modules

| Component | Input | Success Output | Declared Errors |
|---|---|---|---|
| `Request(status_code, duration_ms)` | HTTP status code, duration in ms | Immutable object holding valid record | `ValueError` if out of range |
| `iter_requests(source)` | Text CSV stream with two required columns | Iterator of valid `Request`s | `ValueError` on invalid data; stream I/O errors may propagate |
| `summarize(requests)` | Iterable of valid `Request`s | `Summary` with counts and average | Violated input contract may raise errors instead of silently fixing |
| `render_summary(summary)` | Valid `Summary` | Multi-line display string | No file access, no printing |
| `main(argv)` | CLI arguments and filesystem | Exit code 0 on success, 2 on data/file error | Writes error details to stderr |

Errors are also part of a module's contract. Returning an empty sequence for a corrupted file misleads callers into thinking the data was valid with zero requests. For data errors, **structured explicit errors are usually better than silently fabricating metrics**.

## 4. Step 1 — Data Model with Invariants

In `request_monitor/model.py`, use `dataclass` to model records and `__post_init__` to enforce invariants:

```python
# request_monitor/model.py
from dataclasses import dataclass
from math import isfinite


@dataclass(frozen=True)
class Request:
    status_code: int
    duration_ms: float

    def __post_init__(self) -> None:
        if type(self.status_code) is not int or not (100 <= self.status_code <= 599):
            raise ValueError("status_code must be an integer from 100 to 599")

        duration = self.duration_ms
        if (
            isinstance(duration, bool)
            or not isinstance(duration, (int, float))
            or not isfinite(duration)
            or duration < 0
        ):
            raise ValueError("duration_ms must be a finite non-negative number")


@dataclass(frozen=True)
class Summary:
    total: int
    server_errors: int
    average_ms: float | None

    def __post_init__(self) -> None:
        if type(self.total) is not int or self.total < 0:
            raise ValueError("total must be a non-negative integer")
        if (
            type(self.server_errors) is not int
            or not (0 <= self.server_errors <= self.total)
        ):
            raise ValueError("invalid server_errors")

        if self.total == 0:
            if self.average_ms is not None:
                raise ValueError("Empty set must have average_ms=None")
        elif (
            isinstance(self.average_ms, bool)
            or not isinstance(self.average_ms, (int, float))
            or not isfinite(self.average_ms)
            or self.average_ms < 0
        ):
            raise ValueError("average_ms must be a finite non-negative number")
```

`frozen=True` blocks normal attribute reassignment after instantiation, preventing accidental state mutation. It is **not absolute immutability against reflection tricks in Python**; for simple value models like these, it is an appropriate choice.

**Why check both `NaN` and infinity?** Python accepts `float("nan")` and `float("inf")`, yet neither represents a valid processing duration. Letting them slip into averaging yields confusing metrics. `isfinite` guarantees finite floating-point values.

**Why check `type(...) is int` on `status_code`?** In Python, `bool` is a subclass of `int`: `isinstance(True, int)` returns `True`. Here an HTTP status code must be a true integer, not a Boolean or float.

This exemplifies **making invalid states difficult to represent**. Validation that would otherwise be repeated everywhere `Request` is consumed is centralized at object creation.

## 5. Step 2 — Converting External Input into Domain Data

A CSV file is plain text; before validation, `"500"` and `"20"` are merely strings. `parser.py` handles reading, type conversion, and error detection:

```python
# request_monitor/parser.py
import csv
from collections.abc import Iterator
from typing import TextIO

from .model import Request


REQUIRED_COLUMNS = {"status_code", "duration_ms"}


def iter_requests(source: TextIO) -> Iterator[Request]:
    """Read CSV records; required columns must have exact names."""
    rows = csv.DictReader(source)

    if (
        rows.fieldnames is None
        or len(rows.fieldnames) != len(set(rows.fieldnames))
        or not REQUIRED_COLUMNS.issubset(rows.fieldnames)
    ):
        raise ValueError(
            "CSV must contain two unique columns: status_code, duration_ms"
        )

    for row in rows:
        line_no = rows.line_num
        try:
            if None in row:
                raise ValueError("More columns than header fields")

            status_code = int(row["status_code"])
            duration_ms = float(row["duration_ms"])
            yield Request(status_code=status_code, duration_ms=duration_ms)
        except (TypeError, ValueError, KeyError) as exc:
            raise ValueError(f"Line {line_no}: invalid data") from exc
```

Here, `iter_requests` is a **generator**: it yields each `Request` lazily as the caller iterates rather than forcing a full list in memory. This helps when logs contain millions of records.

Notable contract details of the parser:

- Column names must be exact and unique; column order may vary and extra columns are permitted.
- Missing cells, unparseable numbers, out-of-range HTTP codes, and `NaN`/infinite durations all raise `ValueError`.
- Errors include the CSV line number to pinpoint fixes. For multi-line quoted CSV fields, `rows.line_num` counts physical lines up to the end of the current record.
- The parser **does not close** `source` because it does not own the passed stream. The caller opens and closes the stream, and generator iteration must happen while the stream remains open.

Consequently, the statistics module never has to guess whether an empty string means zero, missing data, or an error.

## 6. Step 3 — Statistics Algorithm Operating Only on Valid Data

In `request_monitor/stats.py`:

```python
# request_monitor/stats.py
from collections.abc import Iterable

from .model import Request, Summary


def summarize(requests: Iterable[Request]) -> Summary:
    """Single-pass aggregation of HTTP response statistics."""
    total = 0
    server_errors = 0
    total_duration = 0.0

    for request in requests:
        total += 1
        if 500 <= request.status_code <= 599:
            server_errors += 1
        total_duration += request.duration_ms

    mean = total_duration / total if total > 0 else None
    return Summary(
        total=total,
        server_errors=server_errors,
        average_ms=mean,
    )
```

Why not open the file inside `summarize`? Because the calculation does not depend on CSV. It can be called directly like this:

```python
from request_monitor.model import Request
from request_monitor.stats import summarize

data = [
    Request(200, 10.0),
    Request(500, 20.0),
    Request(404, 30.0),
    Request(503, 60.0),
]

result = summarize(data)
print(result.total)          # 4
print(result.server_errors)  # 2
print(result.average_ms)     # 30.0
```

This is a pragmatic example of **dependency inversion**: instead of the algorithm locating its data source, the caller supplies an iterable. A file iterator, in-memory list, or database stream can all satisfy the same iteration interface.

### 6.1. Complexity Analysis

Given `n` valid records, `summarize` visits each record once and performs constant work per record:

\[
T(n)=O(n).
\]

It retains only three accumulators and one result object, so auxiliary memory added by the algorithm is:

\[
S(n)=O(1).
\]

If `requests` is a pre-built list, that list still occupies `O(n)` memory; `O(1)` describes **only the extra space of `summarize`**. When parser and statistics are chained as generators, the program streams records without holding the entire file in RAM.

### 6.2. Loop Invariant

After processing `k` records, variables satisfy:

- `total = k`.
- `server_errors` equals the count of records with codes in 500–599 among the first `k` records.
- `total_duration` equals the sum of durations of the first `k` records (within floating-point arithmetic precision).

This is a **loop invariant**: true initially at `k=0`, preserved at every step, and yielding the result upon termination. This shows how organizing functions also supports **logical reasoning about algorithms**, not just code readability.

## 7. Step 4 — Separating Result Formatting from Computation

`request_monitor/report.py` turns a `Summary` into a string:

```python
# request_monitor/report.py
from .model import Summary


def render_summary(summary: Summary) -> str:
    if summary.total == 0:
        return (
            "Số yêu cầu: 0\n"
            "Lỗi 5xx: 0 (N/A)\n"
            "Thời gian trung bình: N/A"
        )

    error_rate = 100.0 * summary.server_errors / summary.total
    return (
        f"Số yêu cầu: {summary.total}\n"
        f"Lỗi 5xx: {summary.server_errors} ({error_rate:.1f}%)\n"
        f"Thời gian trung bình: {summary.average_ms:.1f} ms"
    )
```

This function **neither calls `print` nor writes files**. Therefore, whether displaying on the web, saving a report, or writing tests, callers can reuse the exact string flexibly. Using `N/A` for empty inputs makes clear that average and error rate **have no sample to compute**, distinct from numeric 0.

Rounding to one decimal place is a presentation requirement. For further statistical analysis, the raw floating-point value remains in `Summary`; never feed rounded display strings back into subsequent calculations.

## 8. Step 5 — Entry Point Coordinating the Modules

`request_monitor/main.py` owns file handling and terminal output:

```python
# request_monitor/main.py
import argparse
import csv
import sys
from pathlib import Path

from .parser import iter_requests
from .report import render_summary
from .stats import summarize


def main(argv: list[str] | None = None) -> int:
    cli = argparse.ArgumentParser(
        description="Summarize response durations and 5xx error counts."
    )
    cli.add_argument("csv_path", type=Path, help="Path to CSV file")
    args = cli.parse_args(argv)

    try:
        with args.csv_path.open("r", encoding="utf-8", newline="") as source:
            summary = summarize(iter_requests(source))
    except (OSError, ValueError, csv.Error) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    print(render_summary(summary))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

Assuming the files are created under `project/` and sample data is saved as `requests.csv` there, run from `project/`:

```bash
python -m request_monitor.main requests.csv
```

`python -m` executes the module within package context, so relative imports like `from .parser import ...` resolve properly. Running `python request_monitor/main.py` directly can break relative imports because the module lacks package context.

Three layers of responsibility exist here:

1. **Operating system** provides file opening, character reading, standard output (`stdout`), error output (`stderr`), and process exit codes.
2. **Coordinator module** sequences read → parse → render and catches boundary errors defined by the contract.
3. **Computational core** requires only valid objects, independent of file paths, terminals, or file types.

An easy-to-miss detail is that the generator `iter_requests(source)` is consumed **inside** the `with` block. Returning the generator outside the block before iterating would iterate over a closed file. Resource ownership is part of the contract.

## 9. Testing Individual Contracts and Their Integration

Small functions let us test core behavior without launching the entire CLI program.

### 9.1. Testing the Algorithm Independently of Files

In `tests/test_stats.py`:

```python
import unittest

from request_monitor.model import Request
from request_monitor.stats import summarize


class SummaryTests(unittest.TestCase):
    def test_counts_and_average(self):
        requests = [
            Request(200, 10.0),
            Request(500, 20.0),
            Request(404, 30.0),
            Request(503, 60.0),
        ]
        result = summarize(requests)
        self.assertEqual(result.total, 4)
        self.assertEqual(result.server_errors, 2)
        self.assertEqual(result.average_ms, 30.0)

    def test_empty_input(self):
        result = summarize([])
        self.assertEqual(result.total, 0)
        self.assertEqual(result.server_errors, 0)
        self.assertIsNone(result.average_ms)

    def test_invalid_domain_value(self):
        with self.assertRaises(ValueError):
            Request(700, 10.0)
        with self.assertRaises(ValueError):
            Request(200, float("nan"))


if __name__ == "__main__":
    unittest.main()
```

These tests verify normal aggregation, empty inputs, and data model invariants.

### 9.2. Testing the Parser

In `tests/test_parser.py`:

```python
import unittest
from io import StringIO

from request_monitor.parser import iter_requests


class ParserTests(unittest.TestCase):
    def test_valid_csv(self):
        source = StringIO(
            "status_code,duration_ms\n"
            "200,12.5\n"
            "500,9.0\n"
        )
        records = list(iter_requests(source))
        self.assertEqual(len(records), 2)
        self.assertEqual(records[0].duration_ms, 12.5)
        self.assertEqual(records[1].status_code, 500)

    def test_missing_column(self):
        source = StringIO("status_code\n200\n")
        with self.assertRaises(ValueError):
            list(iter_requests(source))

    def test_non_finite_duration(self):
        source = StringIO("status_code,duration_ms\n200,nan\n")
        with self.assertRaises(ValueError):
            list(iter_requests(source))


if __name__ == "__main__":
    unittest.main()
```

The example uses `StringIO` as an in-memory input stream. This is simple **dependency substitution**: the parser only requires an object supporting a compatible text-stream interface, not a real file on disk.

After creating the example files, run from `project/`:

```bash
python -m unittest discover -s tests -v
```

Beyond unit tests, verify the end-to-end pipeline with a sample CSV file, checking exit code and printed output. Valuable extra scenarios include missing file, missing column, missing cell, boundary HTTP codes 499/500/599, and a header-only empty CSV.

**Avoid testing by merely mirroring implementation code inside the test.** Base tests on the contract and expected outputs. When internal implementation changes while preserving the contract, tests should continue passing.

## 10. Clear Contracts Also Cover Errors, State, and Ownership

### 10.1. Returning Result Values or Raising Exceptions?

Two common approaches represent failure:

- **Exceptions:** suited when inputs violate preconditions or file access fails. For instance, HTTP code `700` is invalid, so creating `Request` raises `ValueError`.
- **Status result objects:** useful when failure is a routine expected outcome, such as an API returning an object with `success`, `value`, and `error`. Some languages provide `Result<T, E>` or `Either`.

No single style fits every system. What matters is that **callers know how to handle failure**. Here, the parser raises errors; `main` translates them into messages and an exit code. Never catch all exceptions and return fake results as if no data existed.

### 10.2. Do Not Use `assert` to Validate Untrusted Data

`assert` helps check internal assumptions during development, but in Python `assert` statements are stripped under optimization mode (`python -O`). Therefore, mandatory checks on external data must use explicit conditionals and raise appropriate exceptions:

```python
def parse_port(raw: str) -> int:
    try:
        port = int(raw)
    except ValueError as exc:
        raise ValueError("Network port must be an integer") from exc

    if not (1 <= port <= 65535):
        raise ValueError("Network port must be in range 1..65535")
    return port
```

This example also illustrates the link between **text representation** and **numeric value**: type conversion must precede range validation.

### 10.3. Clarifying Side Effects and Resource Ownership

A contract should answer:

- Does the function mutate input objects?
- Does it access files, databases, the network, or the system clock?
- If called twice, are results identical?
- Who opens and closes files or connections? Does it return an iterator valid only while a source stays open?
- Which exceptions can it raise, and where are they handled?

For example, a function querying the network must also document timeouts, connection errors, and retry safety. Here **operating systems, networks, databases, and API contracts** tie directly into module boundaries.

## 11. Avoiding Common Design Mistakes

| Smell | Why It Causes Problems | How to Improve |
|---|---|---|
| One function reads files, computes, prints reports, and sends HTTP | Hard to test in isolation; I/O changes affect algorithms | Push I/O to boundaries, pass validated data to computation |
| Functions named `process_data` or `handle` doing many jobs | Readers cannot tell the specific contract | Name by outcome, e.g., `iter_requests`, `summarize`, `render_summary` |
| Returning `0` on empty data when 0 is valid | Cannot tell "no data" apart from "average is 0" | Use `None` or a result type expressing absence |
| Positional parameters with unclear units | Easy to confuse seconds with ms, or percent with 0–1 ratio | Include units in names, meaningful types, and contract docs |
| Circular module imports | Hard to determine initialization order; tangled architecture | Move shared data types/contracts down to a lower module |
| Global variables mutated by multiple functions | Hard to trace causes and reproduce bugs | Pass state explicitly or encapsulate in an object with a contract |
| Catching `Exception` and ignoring it | Data errors and coding bugs get swallowed | Catch expected exceptions at a boundary able to handle them |
| Putting one line of code into its own module | Many files without useful responsibility boundaries | Split along independent reasons for change; avoid over-fragmentation |

### 11.1. Using Data Types to Prevent Confusion

Consider `duration_ms = 300` and `duration_seconds = 300`. Both are numbers, yet carry different meanings. In larger systems, dedicated types, value objects, or tagged units reduce unit mismatches. This small practice uses clear naming `duration_ms` and non-negative validation as a starting point.

### 11.2. Contracts Must Remain Stable When Implementations Change

A module may switch from lists to generators, change accumulation algorithms, or adopt a new CSV library. As long as inputs, outputs, error rules, and observable public behavior stay intact, the rest of the program rarely needs edits.

This is why **contract tests** matter: they protect what users and peer modules rely on without locking down internal details.

## 12. Extended Practice

### Exercise 1 — Adding 4xx Error Rate While Preserving Separation of Concerns

Requirement: also count requests with codes 400–499. Identify which parts truly need changes. One approach adds `client_errors` to `Summary`, updates `summarize` to count them, and updates `render_summary` to display them. The CSV parser and file-opening entry point need no edits. Remember to add the invariant `0 <= client_errors <= total` and test codes 399, 400, 499, and 500.

**Takeaway:** changing one business rule should not force edits to unrelated file-reading layers.

### Exercise 2 — Replacing CSV with Database Input

Suppose an SQL query returns rows containing `status_code` and `duration_ms`. Write an adapter converting each row into a valid `Request` and feeding it into `summarize`. Handle query errors, connection lifecycle, and SQL `NULL` values. The statistics algorithm must not depend on table names or database engines.

**Takeaway:** separating **data provision** from **data processing** makes programs easy to extend.

### Exercise 3 — Checking Complexity on Large Logs

Generate datasets of `n` and `2n` records, measure runtime under identical conditions, and compare with the `O(n)` expectation. Actual measurements reflect disk reads, caching, process scheduling, and runtime overhead, so execution time will not necessarily double identically.

**Takeaway:** complexity analysis is a theoretical model; empirical measurement clarifies OS and I/O effects.

### Exercise 4 — Designing Contracts Before Coding

Pick the problem: "read a list of scores and find the average score per class". Write contracts for four responsibilities: reading data, validating scores, grouping by class, and formatting the report. Clearly answer what happens when a class has zero students, a score falls outside 0–10, or the file does not exist. Only then write the code.

**Takeaway:** contracts expose decisions commonly missed, especially edge cases and error paths.

## 13. Checklist When Structuring a New Program

Before considering a program complete, verify:

1. **Responsibility:** Can each function and module's purpose be described in one sentence?
2. **Inputs:** Are types, value domains, measurement units, and parameter order clear?
3. **Outputs:** Do outputs have well-defined meaning, including for empty sets?
4. **Invariants:** Is invalid data rejected at appropriate boundaries?
5. **Errors:** Do callers know which exceptions or error states can occur?
6. **Side effects:** Which functions are allowed to read/write files, use the network, or mutate state?
7. **Dependencies:** Does the core algorithm avoid direct dependence on I/O details?
8. **Testing:** Are normal outputs, edge cases, and invalid inputs tested?
9. **Performance:** Do you understand time complexity and memory growth with data size?
10. **Reuse:** Would changing the data source or display format require rewriting the algorithm?

Not every five-line exercise warrants a multi-layer architecture. The goal is choosing **a level of structure clear enough for others to understand and test**, matching program scale, change frequency, and risk.

## 14. Summary

**Functions** encapsulate behaviors with defined inputs, outputs, and rules. **Modules** group closely related components and expose interfaces for others to use. **Contracts** state preconditions, postconditions, invariants, errors, and side effects. Combined well, these concepts make programs easier to read, test, and modify locally without unintended ripple effects.

The HTTP log analyzer illustrates a complete pipeline: validating data in `Request`, parsing CSV into valid records in `parser.py`, computing statistics in `stats.py`, formatting output in `report.py`, and interfacing with the OS in `main.py`. The computation takes a single `O(n)` pass and `O(1)` auxiliary memory, demonstrating problem decomposition and software organization tied directly to logic, data structures, and complexity.

When designing your next problem, start with the question: **"What does this component promise its callers, and does it need to know the internal details of other components?"** Answering those two questions clearly lays the foundation for structured, reliable software.
