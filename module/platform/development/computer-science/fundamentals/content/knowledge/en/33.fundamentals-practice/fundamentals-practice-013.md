# Completing a Small Project with Version Control, Testing, Documentation, and Risk Assessment

Getting a program to run on your own machine is one milestone. **Completing a project** means others can understand, run, verify, modify, and extend it without guessing how it works. Even a small product lacking change history, tests, documented storage locations, and risk assessment quickly becomes hard to use and maintain right after it is written.

This lesson belongs to the **Fundamentals Practice** chapter of **COMPUTER_SCIENCE_FUNDAMENTALS**. We apply computational thinking, information representation, logic, algorithms, data structures, and complexity analysis while connecting how a program interacts with OS files, how an API or database might extend the project, and our engineering responsibility when handing software to others.

The running project is a **command-line tool for tracking study progress across computer science topics**. Each topic has a name and completion status. Users can add topics, mark them completed, list them, and view summary statistics. It is small enough to finish in a guided lab session yet encompasses the key practices of real software development.

After this lesson, learners will be able to:

1. Turn requirements into features, acceptance criteria, and a Definition of Done.
2. Design data structures, processing functions, and simple persistence accounting for error cases.
3. Use Git to track history, branch, inspect diffs, and tag releases.
4. Build unit tests, file persistence tests, and user-scenario checks.
5. Write a README, brief design notes, and a changelog enabling handoff.
6. Compile a risk register, prioritize risks, and tie mitigations to verifiable evidence.
7. Prepare a small release with explicit scope, limitations, and verification steps.

## 1. What Does "Done" Mean for a Project?

Three levels are often confused:

- **Code written:** the programmer implemented the planned features.
- **Ran a few times:** the program produced right outputs on a handful of test inputs.
- **Ready for handoff:** key requirements are verified, errors and risks assessed, repeatable tests exist, documentation suffices to use the tool, and version history is traceable.

This lesson targets the third level, scoped appropriately for a small project. "Ready for handoff" does not mean guaranteed bug-free; it means **completeness and remaining limitations are communicated honestly**.

### 1.1. Defining Scope Before Coding

The illustrative project supports four commands:

| Command | Purpose | Acceptance Criteria |
| --- | --- | --- |
| add | Add a new topic name | Trim leading/trailing whitespace; reject empty or duplicate names; default to incomplete. |
| done | Mark a topic completed | Accept only existing names; repeating keeps it completed. |
| list | List topics | Display name and status in clear order; empty list prints a notice. |
| summary | Summarize progress | Report exact completed and total counts; handle empty set. |

Non-functional requirements must also be stated:

- **No external dependencies:** use Python 3.10+ standard library so setup stays simple.
- **Local storage:** store in a JSON file chosen via CLI flag; never send data over a network.
- **Never silently overwrite corrupted data:** if the storage file fails schema checks, report an error instead of treating it as a blank list.
- **Automated tests:** cover at least normal operations, invalid inputs, and file read/write.
- **Documentation and versioning:** others can install, run, test, and follow changes.
- **Practical risk assessment:** explicitly state data-loss risks, multi-process write limits, and mitigation plans.

### 1.2. Choosing What Not to Build

To keep scope clear, version 1 does **not** support multi-device sync, user accounts, network sharing, role-based permissions, or concurrent collaboration. Those needs introduce networking, authentication, databases, update conflicts, and privacy concerns.

Excluding a feature from scope is a valid engineering decision when documented clearly and never misrepresented as supported.

### 1.3. Definition of Done

A release is marked complete only when:

1. All four commands work per acceptance criteria.
2. Automated tests run and pass following documented instructions.
3. A newcomer can set up the environment and run examples from the README.
4. Invalid inputs produce clear errors without silently losing data.
5. Changes live in descriptive Git commits; the release carries a specific tag.
6. Key risks are assessed with mitigations, and limitations are documented.
7. No real personal data, passwords, or user data files are committed to the repository.

This is a verifiable checklist, not a vague claim of "built carefully".

## 2. Decomposing the Problem into Components

Computational thinking separates the project into clear responsibilities: **parsing commands**, **applying rules**, **reading/writing data**, and **returning user output**.

~~~mermaid
flowchart LR
    U["User enters command"] --> CLI["CLI argument parser"]
    CLI --> CORE["Business functions"]
    CORE --> DATA["In-memory state: dict"]
    DATA --> STORE["JSON read / write"]
    STORE --> FS["Filesystem"]
    CORE --> RESULT["Output message"]
    RESULT --> U
~~~

Business functions should accept data and return new results with minimal dependence on terminal input, file paths, or filesystems. This separation enables fast testing without creating real disk files for every case.

### 2.1. Data Model and Invariants

We represent progress as a mapping **topic name → completed or not**:

~~~json
{
  "Data Structures": false,
  "Recursion": true,
  "Computer Networks": false
}
~~~

In Python, this is **dict[str, bool]**. Key **invariants** to preserve:

- Keys are topic strings trimmed of outer whitespace, at least 1 character, at most 80 characters.
- No two entries share the same key; here topic name serves as identifier.
- Values are strictly **true** or **false**, never numbers or strings.
- Completed topic count always lies between 0 and total topics.
- A failed command must never write new data to disk.

This choice is simple enough for the example, with known limits: two topics cannot share a name, renaming is unsupported, and multi-user progress is not separated. When scaling up, stable topic IDs can separate display names from IDs and move to database tables.

### 2.2. Rough Computational Cost

With n topics, keyed hash-map lookup runs in **expected average O(1)** time given reasonable hash distribution. Adding or updating via a shallow copy (`{**progress, ...}`) takes **O(n)** to copy n entries—an intentional choice so functions do not mutate caller inputs in place. Summarizing counts scans n values in **O(n)**. Listing sorted by name sorts in **O(n log n)**.

Reading/writing the entire JSON file also scales with data size. Thus this design fits small study datasets; for millions of records or concurrent writers, consider a database, per-record updates, and transactions.

## 3. Directory Layout for Smooth Handoff

A minimal project structure:

~~~text
cs-progress/
├── .gitignore
├── README.md
├── CHANGELOG.md
├── RISK_REGISTER.md
├── progress.py
└── tests/
    └── test_progress.py
~~~

These files are an **example layout for a learner-created project**. This lesson presents sample contents ready to implement; no external tools are required.

Role of each file:

| File | Role |
| --- | --- |
| **progress.py** | CLI app, business logic, and persistence for the small release. |
| **tests/test_progress.py** | Repeatable automated tests. |
| **README.md** | Setup, usage, testing, data location, and limitation guide. |
| **CHANGELOG.md** | Notable changes per version. |
| **RISK_REGISTER.md** | Risk table with priorities, mitigations, and owners. |
| **.gitignore** | Generated or personal data files excluded from commits. |

Illustrative `.gitignore`:

~~~gitignore
__pycache__/
*.py[cod]
.venv/
progress.json
*.tmp
.coverage
.pytest_cache/
~~~

Never commit **progress.json** to Git since it holds personal user data such as topic lists or study habits. **.gitignore does not untrack files already committed to Git**; if tracked accidentally, untrack it and assess history exposure risk.

## 4. Implementing a Testable Small Project

The example uses Python 3.10+ and the standard library. Business logic returns **new state copies**, keeping tests order-independent. Writes use a temporary file in the same directory and replace the target after writing succeeds, reducing the risk of truncated JSON on errors before replacement.

### 4.1. Program Code: progress.py

~~~python
import argparse
import json
import os
import tempfile
from pathlib import Path


def normalize_topic(raw: str) -> str:
    """Normalize and validate a topic name."""
    topic = raw.strip()
    if not topic or len(topic) > 80:
        raise ValueError("Topic name must be 1 to 80 characters.")
    return topic


def add_topic(progress: dict[str, bool], raw: str) -> dict[str, bool]:
    """Return a state copy with a new topic added."""
    topic = normalize_topic(raw)
    if topic in progress:
        raise ValueError(f"Topic already exists: {topic}")
    return {**progress, topic: False}


def mark_done(progress: dict[str, bool], raw: str) -> dict[str, bool]:
    """Return a state copy with the topic marked completed."""
    topic = normalize_topic(raw)
    if topic not in progress:
        raise ValueError(f"Topic not found: {topic}")
    return {**progress, topic: True}


def summarize(progress: dict[str, bool]) -> tuple[int, int]:
    """Return (completed topics, total topics)."""
    total = len(progress)
    completed = sum(1 for done in progress.values() if done)
    return completed, total


def load_progress(path: Path) -> dict[str, bool]:
    """Read JSON file; missing file means fresh empty state."""
    try:
        with path.open("r", encoding="utf-8") as stream:
            data = json.load(stream)
    except FileNotFoundError:
        return {}

    valid = isinstance(data, dict) and all(
        isinstance(key, str)
        and key == key.strip()
        and 1 <= len(key) <= 80
        and isinstance(value, bool)
        for key, value in data.items()
    )
    if not valid:
        raise ValueError("Data file has invalid structure.")
    return data


def save_progress(path: Path, progress: dict[str, bool]) -> None:
    """Write to a temp file then replace target."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = None

    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=path.parent,
            prefix=".progress-",
            suffix=".tmp",
            delete=False,
        ) as stream:
            json.dump(
                progress, stream,
                ensure_ascii=False, indent=2, sort_keys=True,
            )
            stream.write("\n")
            temporary_path = Path(stream.name)

        os.replace(temporary_path, path)
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Track computer science study progress."
    )
    parser.add_argument(
        "--file", type=Path, default=Path("progress.json"),
        help="Path to JSON file (default: progress.json).",
    )
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("list")
    sub.add_parser("summary")
    sub.add_parser("add").add_argument("topic")
    sub.add_parser("done").add_argument("topic")
    args = parser.parse_args(argv)

    try:
        progress = load_progress(args.file)

        if args.command == "add":
            progress = add_topic(progress, args.topic)
            save_progress(args.file, progress)
            print(f"Added: {normalize_topic(args.topic)}")

        elif args.command == "done":
            progress = mark_done(progress, args.topic)
            save_progress(args.file, progress)
            print(f"Completed: {normalize_topic(args.topic)}")

        elif args.command == "list":
            if not progress:
                print("No topics yet.")
            for topic, completed in sorted(progress.items()):
                status = "Done" if completed else "Pending"
                print(f"[{status}] {topic}")

        elif args.command == "summary":
            completed, total = summarize(progress)
            print(f"Completed {completed}/{total} topics.")

        return 0

    except (ValueError, OSError) as exc:
        parser.exit(2, f"Error: {exc}\n")


if __name__ == "__main__":
    raise SystemExit(main())
~~~

### 4.2. Trying the Main Workflow

In the directory containing `progress.py`:

~~~bash
python progress.py add "Arrays"
python progress.py add "Recursion"
python progress.py done "Arrays"
python progress.py list
python progress.py summary
~~~

Expected list output:

~~~text
[Done] Arrays
[Pending] Recursion
~~~

Expected summary output:

~~~text
Completed 1/2 topics.
~~~

To specify a custom file for practice, place **`--file` before the subcommand**:

~~~bash
python progress.py --file exercise-progress.json add "Graphs"
python progress.py --file exercise-progress.json summary
~~~

By default data is read from `progress.json` in the **current working directory**. If missing, the program starts empty. The file is created upon mutating commands; `list` and `summary` do not force file creation.

### 4.3. Why Is This Design Better Than an Ad-Hoc Script?

- **Logic separation:** `add_topic`, `mark_done`, and `summarize` can be tested without simulating a terminal.
- **Data validation:** blank names, overly long names, duplicate topics, and malformed JSON are never silently accepted.
- **No in-place input mutation:** functions return new dictionaries, simplifying reasoning about inputs and outputs.
- **Controlled file updates:** replacing after the temp file completes reduces half-written JSON risks on pre-replace errors.
- **Readable state and persistence:** learners can inspect JSON directly to see Booleans, keys, and values.

Explicitly state **limitations**: `os.replace` does not turn read–modify–write into a locked transaction. Two processes reading and writing concurrently can lose updates. This write pattern also does not guarantee durability across every power outage since it lacks disk syncs; file permissions, backups, and sensitive-data protections are not designed for multi-user environments. This is a local study utility.

## 5. Testing: Turning Requirements into Evidence

Tests should derive from pre-defined **acceptance criteria**, not merely prove existing lines run without crashing. Verify valid results, error states, edge cases, and persistence without data loss.

### 5.1. Requirements-Backed Test Table

| ID | Feature | Scenario | Expected Outcome |
| --- | --- | --- | --- |
| T01 | add | Add new topic | New key added with status `false`. |
| T02 | add | Whitespace-only name | Error reported, not saved. |
| T03 | add | Duplicate name | Error reported, existing data unchanged. |
| T04 | done | Existing name | Status becomes `true`. |
| T05 | done | Missing name | Error reported, nothing added. |
| T06 | summary | Empty list | Returns 0/0, no division by zero. |
| T07 | summary | Two topics, one completed | Returns 1/2. |
| T08 | persistence | Save and reload Unicode file | Exact contents restored. |
| T09 | persistence | Valid JSON violating schema | Error reported, not treated as empty. |
| T10 | persistence | Missing file | Starts with empty state. |
| T11 | CLI | add then done then list | Displays expected data and messages. |
| T12 | CLI | Invalid command flags | Exits with error code and usage message. |

This table doubles as a **requirements traceability matrix**: every requirement has one or more verification points. Edge cases are not merely "weird inputs"; they are where real bugs surface.

### 5.2. Automated Tests with unittest

Create `tests/test_progress.py`:

~~~python
import tempfile
import unittest
from pathlib import Path

from progress import (
    add_topic,
    load_progress,
    mark_done,
    save_progress,
    summarize,
)


class ProgressTests(unittest.TestCase):
    def test_add_topic_keeps_original(self):
        original = {"Arrays": False}
        updated = add_topic(original, " Recursion ")
        self.assertEqual(
            updated, {"Arrays": False, "Recursion": False}
        )
        self.assertEqual(original, {"Arrays": False})

    def test_reject_empty_or_duplicate(self):
        with self.assertRaises(ValueError):
            add_topic({}, "   ")
        with self.assertRaises(ValueError):
            add_topic({"Arrays": False}, "Arrays")

    def test_mark_done_and_missing_topic(self):
        original = {"Arrays": False}
        updated = mark_done(original, "Arrays")
        self.assertEqual(updated, {"Arrays": True})
        self.assertEqual(original, {"Arrays": False})
        with self.assertRaises(ValueError):
            mark_done(original, "Graphs")

    def test_summary(self):
        self.assertEqual(summarize({}), (0, 0))
        self.assertEqual(
            summarize({"Arrays": True, "Recursion": False}), (1, 2)
        )

    def test_round_trip_with_unicode(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "progress.json"
            self.assertEqual(load_progress(path), {})
            expected = {"Mạng máy tính": True, "Đệ quy": False}
            save_progress(path, expected)
            self.assertEqual(load_progress(path), expected)

    def test_reject_invalid_stored_data(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "progress.json"
            path.write_text(
                '{"Arrays": "yes"}', encoding="utf-8"
            )
            with self.assertRaises(ValueError):
                load_progress(path)

    def test_reject_broken_json(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "progress.json"
            path.write_text('{"Arrays":', encoding="utf-8")
            with self.assertRaises(ValueError):
                load_progress(path)


if __name__ == "__main__":
    unittest.main()
~~~

Run from the project root:

~~~bash
python -m unittest discover -s tests -v
~~~

These tests are **illustrative code to be run and verified inside the learner's project**, not a claim that they have been executed in this article's environment.

`test_round_trip_with_unicode` uses a temporary directory so real data stays untouched. Error tests verify the tool **never silently turns corrupted files into empty data**, which could overwrite and destroy progress.

### 5.3. Manual and Integration Testing

Correct business functions alone do not guarantee argument parsing, paths, and file operations connect properly. Manually test one complete flow:

1. Pick a fresh test path with no existing file.
2. Run `list` and check the empty-list message.
3. Add two topics with Vietnamese accents; run `summary`.
4. Mark one topic done; restart the program and run `list`.
5. Attempt adding a duplicate name and verify the file stays unchanged.
6. Create a malformed JSON file at the test path; run a command and confirm error reporting.
7. Check exit codes: 0 on success, non-zero on handled errors.

Never test invalid-data scenarios against your real progress file. Use dedicated test files or directories.

### 5.4. Coverage and Its Limits

**Code coverage** shows which lines executed during tests, yet **high coverage does not prove good tests**. For instance, calling `add_topic` with a valid name may cover most lines while missing duplicate-name bugs. Prioritize testing **invariants, boundary conditions, error branches, and observable behavior**.

If a project adopts coverage tools or CI later, document versions and commands. Do not add tooling to a small project solely for a pretty percentage.

## 6. Version Control with Git

Git tracks change history across **code and documentation**, aiding diffs, reviews, collaboration, and reverting to known states. Git does not replace user data backups or verify runtime correctness.

### 6.1. Workflow from Initial Setup to First Release

An illustrative workflow when building the project:

~~~bash
git init
git add README.md .gitignore
git commit -m "docs: define project scope and usage"
git branch -M main

git switch -c feature/progress-cli
git add progress.py tests/test_progress.py
git commit -m "feat: add progress tracking CLI and tests"

git diff --check
python -m unittest discover -s tests -v
git status
~~~

Commands assume the learner created the files and configured Git user name/email. **Run tests and review diffs before committing**; those verification commands also help confirm state after commits. `git diff --check` checks uncommitted edits; to check across commits or branches, specify the diff range.

When adding docs and reviewing:

~~~bash
git add README.md CHANGELOG.md RISK_REGISTER.md
git commit -m "docs: add release notes and risk assessment"
git log --oneline --decorate -5
git diff main...feature/progress-cli
~~~

Once all changes are reviewed and accepted, merge the branch in your study repo:

~~~bash
git switch main
git merge --ff-only feature/progress-cli
git tag -a v0.1.0 -m "First usable local CLI release"
git status
~~~

`--ff-only` succeeds only when history advances cleanly without a merge commit; if branches diverged, it aborts so the maintainer can choose an integration strategy. Never rewrite shared history or force-push shared branches without assessing impact.

### 6.2. Why Commits and Tags Matter

A commit should capture **one meaningful unit of change** with a concise message explaining intent. Examples:

- **feat: reject duplicate topics**
- **test: cover malformed progress file**
- **docs: clarify single-process limitation**
- **fix: preserve original data after invalid command**

Not every line needs its own commit, nor should unrelated edits be lumped into an unreadable commit. Before committing, inspect `git diff`, confirm only relevant files are staged, and ensure no secrets, real data, or build artifacts slip in.

A version tag like **v0.1.0** points to a **specific code snapshot**. Tags let testers and users state unambiguously which version they are evaluating.

Git restores **code**, while application rollback also depends on data formats, configuration, libraries, and migrations. If a new version changes the JSON schema, rolling back to old code may fail to read newer files. As projects grow, plan migrations and rollback paths explicitly.

## 7. Documentation Is Part of the Product

A README need not be long, yet a newcomer should immediately find answers to: *What does this project do? What is required to run it? How do I install and run it? How do I run tests? Where is data stored? What are the main limits and risks?*

### 7.1. Sample README.md

~~~markdown
# CS Progress CLI

Simple command-line utility for tracking studied computer science topics.
Data is stored locally in JSON; no network services are used.

## Requirements
- Python 3.10 or newer.
- No external libraries required.

## Usage
python progress.py add "Arrays"
python progress.py done "Arrays"
python progress.py list
python progress.py summary

Specify a custom file:
python progress.py --file demo.json add "Recursion"

## Testing
python -m unittest discover -s tests -v

## Data Storage
Stored by default at ./progress.json relative to the current directory.
Users are responsible for protecting and backing up files as needed.

## Limitations
- Supports only a single writer process at a time.
- No accounts, network sync, or multi-user permissions.
- Replacing via os.replace reduces partial-write risk but
  does not guarantee protection against all power outages.
~~~

README commands, flags, and behaviors must match the actual code **exactly**. Update documentation in the same change whenever CLI usage or storage paths change. A polished README with stale commands undermines handoff.

### 7.2. Changelog: CHANGELOG.md

~~~markdown
# Changelog

## [0.1.0] - YYYY-MM-DD
### Added
- Add topic, mark completed, list, and summarize commands.
- UTF-8 JSON file persistence and loading.
- Business logic and file persistence tests.

### Known limitations
- Concurrent multi-process writes are not supported.
- Automatic cloud sync or backup recovery is not supported.
~~~

Replace the placeholder date with the **actual** release date—never invent a date as proof of release. "Known limitations" matters greatly: known constraints inform users whether the tool fits their needs.

### 7.3. Brief Architecture Decision Note

For a small project, a short README section suffices to document **why JSON was chosen over a database**:

> *Decision:* version 0.1 uses JSON because data is small, single-user, and easily human-readable. *Trade-off:* the entire file is read/written on every update; concurrent updates risk lost data. *Revisit trigger:* when multiple processes, network sync, or multi-criteria queries are needed.

Explicit decisions clarify design **assumptions** so future maintainers do not remove intentional safeguards and accidentally introduce bugs.

### 7.4. User Documentation vs. Technical Documentation

**User documentation** explains how to operate the tool—CLI commands, data location, and troubleshooting. **Technical documentation** explains architecture, invariants, limits, data formats, error handling, and design rationale.

In small projects both can live inside `README.md` in clearly separated sections. As projects grow, design notes and contributor guides can split into dedicated files. The goal is maintainability; file count is not a measure of quality.

## 8. Risk Assessment Before Handoff

Risk is the possibility of an event hurting objectives: lost data, wrong outputs, user confusion, exposed info, or unmaintainable code. Small projects do not need heavyweight governance, yet benefit from a **consistent method** and concrete mitigations.

### 8.1. Defining Risk Scope

Assets and outcomes to protect here:

- Accurate and accessible progress data.
- Correct behavior across the four commands.
- Reproducible environment and repeatable tests.
- Privacy of local study records.
- Clear change history for debugging and fixes.

A simple rating rubric:

- **Likelihood (L):** 1 = rare under intended use; 2 = plausible; 3 = likely.
- **Impact (I):** 1 = minor, easy recovery; 2 = disruption or manual recovery effort; 3 = critical data loss or major impact.
- **Initial priority:** \(R=L\times I\), ranging from 1 to 9.

This scale is a **discussion prioritization aid**, not empirical probability or quantitative forecasting. Ground ratings in usage context and update them when new evidence emerges. High-impact risks warrant review even if likelihood is rated low.

### 8.2. Risk Table for Version 0.1

| ID | Risk Event and Cause | L | I | R | Mitigation and Required Evidence |
| --- | --- | ---: | ---: | ---: | --- |
| R01 | Corrupted JSON from interrupted write or bad manual edit. | 2 | 3 | 6 | Temp file write and replace; reject invalid schema; read/write and corrupt-data tests. |
| R02 | Two processes write concurrently, causing lost updates. | 2 | 3 | 6 | Document single-process limit; add locks/transactions and concurrency tests before multi-writer support. |
| R03 | User enters blank, duplicate, or invalid names. | 3 | 1 | 3 | Invariant checks; tests for blank, duplicate, long, and invalid inputs. |
| R04 | User accidentally commits personal data or secrets. | 2 | 2 | 4 | `.gitignore`, review staged files before commit, test-data guidelines. |
| R05 | README lists wrong flags or outdated commands. | 2 | 2 | 4 | Verify instructions from a clean directory with a supported Python version. |
| R06 | Unit tests pass while CLI integration fails. | 2 | 2 | 4 | Test full CLI flow, exit codes, and reload persistence. |
| R07 | File lost via accidental deletion, disk failure, or no backup. | 2 | 3 | 6 | Document storage path, backup guidance, evaluate backup mechanisms for real use. |
| R08 | New release changes format so older code fails to read it. | 2 | 2 | 4 | Add schema version on extension, test migration/rollback on data copies. |
| R09 | Overly broad file permissions on shared machines. | 2 | 2 | 4 | Scope to personal environments; review file permissions before storing sensitive data. |

L/I numbers in this table are **illustrative** for the practice project, not measured risk rates. Production systems must re-evaluate with owners, real data, and target environments.

### 8.3. Turning Risks into Verifiable Actions

A practical risk table also tracks **owner**, **status**, and **completion criteria** for priority items:

| Risk | Owner | Action for v0.1 | Acceptance Evidence | Residual Risk |
| --- | --- | --- | --- | --- |
| R01 | Persistence author | Validate JSON, write via temp file. | T08–T10 and write-failure checks where feasible. | Power loss or disk failure can still lose data. |
| R02 | Design reviewer | Document single-process limitation. | README states limit; do not advertise concurrent collaboration. | No locks or transactions yet. |
| R04 | Repo maintainer | Review staged files and `.gitignore`. | Committed file list contains no real user data. | Secrets in earlier commits need separate cleanup. |
| R05 | Tester | Follow README from scratch. | All README commands match and yield expected output. | Environment differences still require monitoring. |

Risks **do not all have to reach zero** before releasing v0.1, yet they must be stated candidly without claiming mitigations lack evidence. When severe unmitigated risks clash with intended use, narrow scope or delay release.

### 8.4. Development Risks vs. Operational Risks vs. User Impact

- **Development risks:** changes breaking old functions, broken formatting, unexpected Python version assumptions.
- **Operational risks:** missing write permissions, full disks, concurrent edits, lost or corrupted files.
- **User impact risks:** lost study progress, false belief data is backed up, exposing study data on shared machines.

All three interact. For example, omitting storage path docs is a documentation defect that can cause users to lose data when migrating machines.

## 9. Connecting to Computer Science Fundamentals

Even at a few hundred lines, the project illustrates multiple foundational layers.

| Fundamental Area | Where It Appears | Extension Question |
| --- | --- | --- |
| **Computational thinking** | Decomposed into CLI, business logic, and storage. | Can storage swap without altering logic? |
| **Information representation** | JSON represents strings and Booleans; UTF-8 preserves Vietnamese. | What schema and encoding are needed over a network? |
| **Logic and invariants** | Non-blank names, unique topics, Boolean status. | How to prove functions always preserve invariants? |
| **Algorithms & data structures** | Dictionary for lookup, sorted list for display. | What are update/sort costs at large n? |
| **Complexity** | `O(n)` dict copy, `O(n)` summary scan, `O(n log n)` sort. | When does rewriting full files stop scaling? |
| **Operating systems** | Paths, permissions, temp files, file replace, I/O errors. | What happens on permission denied or full disk? |
| **Databases** | JSON is simple persistence lacking locks and transactions. | What needs does switching to SQLite solve? |
| **Networks** | No sync yet; no network request conflicts. | If an API is added, how to handle auth, retries, and concurrency? |
| **Testing & engineering ethics** | Behavioral evidence, documented limits, residual risks. | What correctness claims stay strictly within evidence? |

### 9.1. Extending to a Database

With SQLite, each topic becomes a row with a unique key, status, and data constraints. Transactions solve consistency gaps that standalone JSON files miss here. Yet teams must still learn connection management, transactions, lock errors, migrations, and backups; never assume SQLite guarantees zero data loss on its own.

### 9.2. Extending Over a Network

Adding an API introduces authentication, authorization, transport security, request bounds, retries, concurrency, and log sanitization. For instance, retrying a `done` request after a timeout may need to be **idempotent**: repeating completion produces no invalid state. Conversely, adding a topic can trigger duplicate errors and requires explicit retry rules.

The current project embodies the principle: "build exactly what is needed, document limits honestly, and keep an upgrade path open."

## 10. Preparing Release and Handoff

A small release needs **concrete deliverables**, **verification evidence**, and **clear instructions for recipients**. The workflow looks like this:

~~~mermaid
flowchart TD
    A["Requirements and acceptance criteria"] --> B["Design and implementation"]
    B --> C["Unit tests"]
    C --> D["Integration and README tests"]
    D --> E{"Release-blocking bugs?"}
    E -- "Yes" --> B
    E -- "No" --> F["Review diffs and risks"]
    F --> G{"Limits and risks acceptable?"}
    G -- "No" --> B
    G -- "Yes" --> H["Tag release"]
    H --> I["Deliver README, changelog, and limits"]
~~~

This depicts task sequence, not organizational sign-off policy. On individual labs, learners self-review against the checklist; on team projects, define who verifies and who signs off on residual risks.

### 10.1. Version 0.1 Release Checklist

- [ ] All four commands work as required; errors print clear messages and non-zero exit codes.
- [ ] Tests cover logic, edge cases, valid/corrupt files, and CLI flow.
- [ ] Tests re-run per instructions from a clean working tree.
- [ ] Every README command verified, including Vietnamese names and `--file`.
- [ ] Single-process, local-storage, and no-auto-backup limits clearly documented.
- [ ] No user data files, passwords, tokens, or temp artifacts in commits.
- [ ] Priority risks reviewed with mitigations or explicit usage limits.
- [ ] Git history and tag point to the exact intended release code.
- [ ] Way to identify version and report issues exists for users.
- [ ] If storage format changed, old-data reading and rollback were checked.

### 10.2. Short Handoff Report Template

~~~text
Project: CS Progress CLI
Target version: v0.1.0
Scope: add / mark completed / list / summarize topics
Environment: Python 3.10+; local JSON storage
Tests: run via "python -m unittest discover -s tests -v"
Attached evidence: test output, Git diff review
Limitations: no concurrent writes, auto-backups, or network sync
Residual risks: data loss on disk failure or concurrent updates
Handoff docs: README, CHANGELOG, RISK_REGISTER
Release gate: all release-blocking items verified
~~~

This template is **not a passed test report**. After executing steps, fill in actual run dates, environment versions, observed pass/fail counts, and owners. Never mark "PASS" after merely writing test cases without running them.

## 11. Scenario: Fixing a Bug While Keeping History Clear

Suppose after release 1, users discover that entering a topic with outer whitespace and then the trimmed name created two distinct topics in an older version. This involves **input normalization** and data consistency.

Responsible fix workflow:

1. **Reproduce the bug** with test data, recording actual inputs and outputs.
2. **Write a failing test** expressing expected behavior: after normalization, duplicate names must be rejected.
3. **Find root cause:** do all add/update paths apply identical normalization before duplicate checks?
4. **Fix in a shared helper** handling topic names, avoiding duplicate normalization logic across call sites.
5. **Run old and new tests**, ensuring persisted data is never overwritten unexpectedly.
6. **Review diff**, write an informative commit message, update changelog if releasing a patch.
7. **Check legacy data:** if existing files already hold keys differing only by whitespace, define a merge policy or clear warning instead of silently dropping one.

In Section 4's sample code, `normalize_topic` is already used for both adding and completing. This scenario illustrates **a bug possible in an earlier version or inconsistent implementation**, not a claim that the current listing contains that bug.

Key takeaway: a tiny bug can touch **data representation conventions**, **test conditions**, and **legacy data compatibility**, not merely a single `if` line.

## 12. Evaluating Outcomes Honestly

Upon finishing, do not judge quality merely by "how many lines of code" or "how many tests". Cross-check **requirements – evidence – limits**.

| Dimension | Appropriate Evidence | Limitations to State Clearly |
| --- | --- | --- |
| Functionality | add/done/list/summary scenarios, invalid-input tests. | Out-of-scope features absent. |
| Correctness | Unit test and boundary results. | Tests cover only selected cases. |
| Persistence | Read/write tests, malformed JSON checks, temp-file writes. | Weak against multi-process writes, power loss, and hardware failure. |
| Usability | Someone else follows README commands smoothly. | No formal usability study with real users. |
| Maintainability | Cohesive functions, clean Git diffs, changelog, design notes. | No long-term maintenance record yet. |
| Risk management | Prioritized risk table with actions. | Risk scores are qualitative estimates; update as context shifts. |

Example honest summary statement **after actually running checks**:

> "The four CLI commands were tested with common inputs and selected boundary cases; outcomes are recorded in the test log. The tool fits local single-writer use on small datasets. No evidence exists for high load, concurrent updates, or power-loss recovery; those capabilities remain outside v0.1 scope."

Use that phrasing only when you **have the evidence**. If tests haven't run yet, write "scenarios written, awaiting execution" instead of "tested".

## 13. Consolidation Exercises and Answer Hints

**Exercise 1.** Add a `remove` command to delete a topic. What else is required beyond writing the deletion function?

**Hint:** Update acceptance criteria (existing vs. missing name, confirmation or not), logic and file tests, CLI help, README, accidental-deletion risk, and changelog. Decide explicitly whether undo or backup is supported.

**Exercise 2.** Two processes run concurrently: A reads a list containing "Arrays", and B reads the same list. A adds "Recursion" and saves; B adds "Graphs" to its stale copy and saves. What can happen?

**Answer:** The second write replaces the first, losing A's addition even though the final JSON remains valid. This is a **lost update** from an unsynchronized read–modify–write sequence. Temp-file replacement alone does not solve concurrent races; locks, optimistic versioning, transactional DBs, or enforcing single-process execution are needed.

**Exercise 3.** Why is a single test—adding a topic and checking it appears—insufficient?

**Answer:** It misses blank names, duplicates, corrupted files, app restarts, completion state, empty summaries, and I/O errors. One "happy path" test does not prove invariants or error handling.

**Exercise 4.** If all tests pass yet `README.md` documents outdated CLI flags, is the project ready for handoff?

**Answer:** No, it misses the Definition of Done. New users cannot run it from the guide; update the README and re-verify actual commands.

**Exercise 5.** A user requests syncing progress across two devices. Should we just add an HTTP upload function and call the project complete?

**Answer:** No. That requires user identity, authentication, secure transport, version sync, conflict resolution, server storage, privacy controls, retries, offline/missing data handling, and integration tests. It is a scope expansion with new risks.

**Exercise 6.** Does creating tag `v0.1.0` automatically prove the release passed all tests?

**Answer:** No. A tag only marks a commit in history. Verification evidence must be executed, recorded, or reported separately; tagging should follow checks and release approval.

**Exercise 7.** Why separate `add_topic` from file read/write operations?

**Answer:** Business logic stays clear and testable in memory; storage can migrate from JSON to a database without rewriting core logic, provided the data contract holds.

**Exercise 8.** If risk R02 is scored 6 and the README says "single process only", does residual risk drop to 0?

**Answer:** No. Documenting limits informs users of intended usage, yet does not technically block concurrent runs. Enforce technical controls if deployed where concurrent access is possible.

## 14. Final Practice: Self-Completion and Peer Review

Learners can complete this project in three short passes.

**Pass 1 – Functional:** implement `progress.py`, run all four commands, verify JSON structure and edge cases.

**Pass 2 – Evidenced:** write `tests/test_progress.py`, run tests, fix discovered bugs, document steps in `README.md`, and commit cleanly with descriptive messages.

**Pass 3 – Handoff-ready:** write `CHANGELOG.md`, compile `RISK_REGISTER.md`, walk through the release checklist, tag the version, and have a peer run everything solely from `README.md` without verbal coaching.

During peer review, ask: "Do I know which commands to run?", "How is data stored and protected?", "What happens on bad input or corrupted files?", "Which tests verify core requirements?", "What limits remain?", and "Do I know the exact version being tested?".

### Reference Rubric

| Criterion | Weight | Evidence to Inspect |
| --- | ---: | --- |
| Requirements & error handling | 30% | Running four commands, invariants, boundary inputs. |
| Meaningful tests | 25% | Automated tests for logic, persistence, and CLI; actual test run output. |
| Version control | 15% | Clear commits, clean diffs, tag matching handoff state. |
| Usage & design docs | 15% | Runnable README, explicit limits, substantive changelog. |
| Risk assessment | 15% | Concrete risk table, priorities, evidence, and residual risks. |

This rubric is a suggested guide adaptable to course goals. Never grade solely on commit count or test count while ignoring correctness and clarity of explanation.

## 15. Personal Pre-Submission Checklist

- [ ] I can explain the project's purpose, inputs, outputs, and limits.
- [ ] I can identify core data structures, invariants, and basic algorithmic costs.
- [ ] I can run normal workflows and error cases without damaging real data.
- [ ] I re-ran tests, recorded actual results, and fixed release-blocking bugs.
- [ ] I verified `README.md` setup steps, Python version, and exact commands.
- [ ] I reviewed `git diff` and kept user data and stray files out of commits.
- [ ] Significant changes are committed and the release carries a specific tag.
- [ ] `CHANGELOG.md` accurately reflects what the release supports.
- [ ] Residual risks are stated candidly with owners and appropriate actions.
- [ ] I can show others how to verify this release and report issues.
- [ ] I clearly distinguish verified features, known limits, and future plans.

**Remember:** Completing a computer science project does not stop when the program produces the right output. **Version control** tracks what changed; **testing** provides evidence for verified behavior; **documentation** enables others to use and maintain it; **risk assessment** keeps scope realistic and protects users responsibly. Together, these four turn a small exercise into a verifiable, handoff-ready software product.
