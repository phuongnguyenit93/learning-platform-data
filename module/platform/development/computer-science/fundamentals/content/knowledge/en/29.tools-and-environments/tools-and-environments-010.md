# Automating Repetitive Tasks and Checking Results via Exit Codes

In the **Tools and Environments** chapter, learners need to turn a sequence of manual steps into a repeatable workflow that detects failures and reports clear outcomes. For example, before generating a report, a team often must validate data, run tests, generate an output file, and pass the result to the next stage. Done by hand, it is easy to skip a step or continue using bad data after an earlier command failed.

**Automation** is organizing tasks into a program or executable script with defined inputs, preconditions, outputs, and error handling. An **exit code (exit status)** is a simple signal a process returns to its caller indicating how it finished according to convention. Reading this signal lets us build task chains that stop at the right point, record failures, and avoid publishing invalid results.

This skill connects core computer science concepts: **control flow** decides the next step, **logic** expresses success conditions, the **operating system** manages processes and termination codes, **I/O** produces side effects on files or networks, and **testing** confirms the workflow handles both success and failure paths properly.

## 1. From repetitive tasks to a workflow with a contract

Consider an illustrative workflow:

1. Receive an inventory CSV file.
2. Validate the structure and item quantities.
3. Run the processing program's test suite.
4. Generate a report.
5. Hand off the report only if mandatory steps succeeded.

If step 2 is skipped due to manual execution, the report generator might read negative quantities or malformed data. If step 3 fails yet step 4 still runs, outputs may be generated from an untrusted software version.

```mermaid
flowchart TD
    A[Receive input file] --> B[Validate data]
    B --> C{Exit code equals 0?}
    C -- No --> X[Report error and stop]
    C -- Yes --> D[Run tests]
    D --> E{Tests pass?}
    E -- No --> X
    E -- Yes --> F[Generate report]
    F --> G{Report generation succeeded?}
    G -- No --> X
    G -- Yes --> H[Verify output and hand off]
```

Each step should have an **execution contract**: what inputs it takes, what outputs it creates, what success means, which exit codes indicate failure, and whether re-running is safe. When a workflow spans multiple steps, each step's contract forms the foundation for automating the whole process.

| Step component | Question to answer | Example |
| --- | --- | --- |
| Input | Where do data or parameters come from? | Path `inventory.csv` |
| Precondition | What must hold before running? | File exists and is readable |
| Behavior | What work does the step perform? | Validate columns and quantity values |
| Output | What results are produced? | Logs, reports, verification files |
| Success | What condition counts as passing? | No invalid data rows |
| Failure | How are errors signaled and handled? | Non-zero exit code and message on stderr |
| Re-running | Does repeating cause duplicate data or bad overwrites? | Write final output only after all data passes validation |

## 2. What is a process exit code?

When a process finishes, the operating system and runtime provide a mechanism to record its termination status. On common shells, the main convention is:

- **`0` normally means success** per the program's contract.
- **A non-zero value normally means the command did not finish as expected**, or reports a special conditional outcome that the caller must interpret using the command's documentation.

Do not assign every non-zero code the same meaning. For example, a syntax-checking tool might use `2` for invalid flags; a search tool might use `1` for "no matches found"; another application might define custom codes.

| Feedback channel | What is it used for? | Sufficient alone to judge success? |
| --- | --- | --- |
| **stdout** | Normal result data; can be piped to another command | No, data can be printed before a command fails |
| **stderr** | Diagnostics, warnings, error notices | No, some programs print warnings while returning 0 |
| **exit code** | Concise conclusion on termination status by convention | Primary control signal, though contract must be understood |
| **Output files or state** | Work products and side effects | Must inspect when correctness depends on content |

For instance, a program prints "Processed 100 rows" before discovering row 101 is invalid. If it returns a non-zero code, the caller **must treat the entire step as failed**, even though stdout looked promising. Conversely, a command returning 0 does not prove by itself that a report satisfies business rules, isn't stale, or has proper access controls.

### 2.1. Exit codes are a contract between processes

A command-line program's documentation might specify:

| Program-defined exit code | Illustrative meaning | How the orchestrator reacts |
| ---: | --- | --- |
| 0 | Task succeeded | Allow dependent steps to continue |
| 2 | Invalid usage or arguments | Stop; fix invocation |
| 3 | Input data failed validation | Stop; require fixing data |
| 4 | Cannot read file or access resource | Stop; check file/permissions/environment |
| 5 | Could not produce output | Stop; check write errors and partial outputs |

This is a **sample code table for this lesson**, not a universal standard required for all programs. When calling external commands, consult each command's own exit code convention. An operating system may also distinguish normal exits from termination by signals or other failures.

### 2.2. Exit codes differ from exceptions and log messages

- **Exception:** an internal error-reporting mechanism within a language or program. An unhandled exception normally causes the program to fail, though mapping to an exit code depends on the runtime and wrapper layer.
- **Log:** evidence of what happened; does not automatically determine the next step.
- **Exit code:** control data that a shell, CI system, or parent process reads after the program finishes.

A script might catch an exception, log it, and accidentally exit with `0`. That is a bug in the **automation contract**: the caller thinks the step succeeded and proceeds. Ensure critical failures genuinely produce non-zero exit codes.

## 3. Checking exit codes in Bash

In Bash, `$?` stores the exit status of the most recently completed command or pipeline. Read it **immediately after the command of interest**, because subsequent commands overwrite that value.

```bash
python3 check_inventory.py inventory.csv
code=$?

if [ "$code" -ne 0 ]; then
    printf 'Data validation failed (code=%s)\n' "$code" >&2
    exit "$code"
fi

printf 'Data passed validation.\n'
```

A more direct approach checks the command condition directly:

```bash
if python3 check_inventory.py inventory.csv; then
    printf 'Data is valid.\n'
else
    code=$?
    printf 'Cannot proceed: code=%s\n' "$code" >&2
    exit "$code"
fi
```

The second approach reduces the risk of another command slipping in between and overwriting the exit code you meant to check. When earlier success is mandatory, you can use `&&` to run the second command only if the first succeeds:

```bash
python3 check_inventory.py inventory.csv &&
python3 build_report.py inventory.csv report.json
```

However, a multi-step automation pipeline usually needs clearer error reporting than a bare operator chain.

### 3.1. Example Bash orchestration script

Suppose `check_inventory.py`, tests inside `tests/`, and `build_report.py` exist in an illustrative project. You can write a Bash script such as:

```bash
#!/usr/bin/env bash
set -euo pipefail

if [ "$#" -ne 2 ]; then
    printf 'Usage: %s <input.csv> <output.json>\n' "$0" >&2
    exit 2
fi

input=$1
output=$2

printf '1. Validating input...\n'
if python3 check_inventory.py "$input"; then
    printf 'Validation passed.\n'
else
    code=$?
    printf 'Validation failed: code=%s\n' "$code" >&2
    exit "$code"
fi

printf '2. Running tests...\n'
if python3 -m unittest discover -s tests; then
    printf 'Tests passed.\n'
else
    code=$?
    printf 'Tests failed: code=%s\n' "$code" >&2
    exit "$code"
fi

printf '3. Building report...\n'
python3 build_report.py "$input" "$output"

printf 'Pipeline completed.\n'
```

This script is a **structural example**, not a prebuilt workflow inside the module. It assumes the two Python programs honor their input/output contracts. `set -euo pipefail` is a helpful mode in Bash yet **does not replace explicit error handling**:

- `-e` instructs Bash to exit when certain commands fail, though there are exceptions inside `if`, `while`, `&&`, `||`, negations, and other contexts; do not treat it as catching every error.
- `-u` helps catch referencing unset variables, yet does not verify whether a variable's value is valid.
- `-o pipefail` makes a pipeline report failure when an intermediate component fails rather than only looking at the last command; you must still understand how each command classifies exit codes.
- Wrapping paths in double quotes handles file names containing spaces and reduces word-splitting errors; never construct shell command strings from untrusted data.

If the final step `build_report.py` fails and propagates its exit code properly, `set -e` stops before "Pipeline completed." For production workflows with multiple actions and cleanup needs, catch final failures explicitly or use `trap` so output state is handled cleanly.

### 3.2. Be careful with pipelines

By default in many Bash configurations, a pipeline's exit status is the status of **the last command**:

```bash
# Without pipefail, a successful tee can mask a failure
# from the report-building program.
python3 build_report.py data.csv output.json | tee build.log
```

To avoid missing failures in the report generator in Bash:

```bash
set -o pipefail

if python3 build_report.py data.csv output.json | tee build.log; then
    printf 'Build step succeeded.\n'
else
    code=$?
    printf 'Build pipeline failed: %s\n' "$code" >&2
    exit "$code"
fi
```

`tee` in this example writes **stdout** to a file and the screen; stderr still travels through its separate error channel unless redirected. With `pipefail`, Bash returns the non-zero status of the rightmost failing command in the pipeline, or 0 if all succeed. If you need to know **exactly which command** failed, capture each component's status (such as `PIPESTATUS` immediately after the pipeline) or separate the steps.

Some commands use non-zero codes for normal conditional outcomes. For example, `grep` typically returns 1 when **no matching line is found**. In a task checking "are there any ERROR lines?", that result can be good news. Do not assume every code 1 in a pipeline means corrupted data; consult command documentation and business semantics.

## 4. Checking exit codes in PowerShell on Windows

PowerShell has two mechanisms to distinguish:

- `$LASTEXITCODE`: exit code of the most recently run **native program**, such as `python.exe` or an external CLI tool. Do not read it after a cmdlet and mistake it for the cmdlet's status.
- `$?`: success status of the **most recent PowerShell operation** according to that PowerShell version's rules. This variable is not a general mirror of `$LASTEXITCODE` and changes after subsequent commands.

Example invoking Python as a child process:

```powershell
python .\check_inventory.py .\inventory.csv
$code = $LASTEXITCODE

if ($code -ne 0) {
    Write-Error "Validation failed (code=$code)"
    exit $code
}

Write-Output "Validation passed."
```

**Remember:** save `$LASTEXITCODE` immediately after the native command you want to monitor. If another tool runs before you check it, the value may be overwritten or no longer reflect the command of interest. If a program runs through another wrapper layer, verify how that wrapper propagates exit codes.

For **PowerShell cmdlets**, the standard approach is turning relevant errors into terminating exceptions and catching them with `try/catch`:

```powershell
try {
    Copy-Item -LiteralPath ".\inventory.csv" `
        -Destination ".\inventory-copy.csv" -ErrorAction Stop
    Write-Output "Copy succeeded."
}
catch {
    Write-Error "Copy failed: $($_.Exception.Message)"
    exit 4
}
```

In PowerShell, many cmdlet errors are **non-terminating errors**: they write an error message without necessarily halting control flow like an exception. `-ErrorAction Stop` promotes relevant errors to terminating errors so `catch` handles them. This mechanism differs from checking native program exit codes.

Do not use Bash-style `&&` and `||` in **Windows PowerShell 5.1**; use `if`, `try/catch`, and explicit exit code checks. Newer PowerShell versions add pipeline chain syntax, so document the target shell when sharing scripts.

### 4.1. Three-step PowerShell orchestration script

```powershell
param(
    [Parameter(Mandatory = $true)][string]$InputCsv,
    [Parameter(Mandatory = $true)][string]$OutputJson
)

python .\check_inventory.py $InputCsv
$code = $LASTEXITCODE
if ($code -ne 0) { exit $code }

python -m unittest discover -s tests
$code = $LASTEXITCODE
if ($code -ne 0) { exit $code }

python .\build_report.py $InputCsv $OutputJson
$code = $LASTEXITCODE
if ($code -ne 0) { exit $code }

Write-Output "Pipeline completed."
exit 0
```

This example assumes `python` is available, the program and tests follow the exit code contract, and paths run from the proper project directory. Required parameters are declared at the top of the script to reduce ambiguous defaults.

## 5. Returning clear exit codes from Python programs

For scripts to coordinate reliably, each tool should define **success conditions** and **useful error categories**. Python provides `sys.exit(code)`; a clean structure is having `main()` return an integer code, then passing that code as the exit status.

Example tool `check_inventory.py` accepting only CSV files with two columns `sku,quantity`, where every `sku` is non-empty and `quantity` is a non-negative integer written in ASCII digits:

```python
import argparse
import csv
import re
import sys
from pathlib import Path


def validate_csv(path: Path) -> None:
    with path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle, strict=True)

        if reader.fieldnames != ["sku", "quantity"]:
            raise ValueError("Expected CSV columns: sku,quantity")

        for line_number, row in enumerate(reader, start=2):
            sku = row.get("sku")
            quantity_text = row.get("quantity")

            if not sku or not sku.strip():
                raise ValueError(f"Line {line_number}: empty sku")

            if quantity_text is None or not re.fullmatch(
                r"[0-9]+", quantity_text
            ):
                raise ValueError(
                    f"Line {line_number}: quantity must be non-negative integer"
                )


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("file", type=Path)
    args = parser.parse_args()

    try:
        validate_csv(args.file)
    except (OSError, UnicodeError) as exc:
        print(f"I/O error: {exc}", file=sys.stderr)
        return 4
    except (ValueError, csv.Error) as exc:
        print(f"Invalid data: {exc}", file=sys.stderr)
        return 3

    print("Validation passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
```

In this example:

- **0**: data is valid per the stated rules.
- **3**: CSV content fails structure or validation rules.
- **4**: file cannot be read/decoded or encounters related I/O errors.
- **2**: `argparse` typically uses this for invocation errors, such as missing required arguments.

This table is an illustrative contract for **this specific program**. In production, you might also need checks for duplicate `sku` codes, row limits, quantity bounds, and other data formats. Do not treat a small example as proving full inventory workflow correctness.

### 5.1. Why print errors to stderr?

Normal CLI output may be consumed by another program from stdout. Error messages should be sent to stderr so they do not pollute structured output data. On failure, the script must still return a non-zero exit code so automation systems do not have to guess from the word "ERROR" in text.

Example manual checks:

```bash
python3 check_inventory.py valid.csv
printf 'exit=%s\n' "$?"

python3 check_inventory.py invalid.csv
printf 'exit=%s\n' "$?"

python3 check_inventory.py missing.csv
printf 'exit=%s\n' "$?"
```

Expected outcomes if data/arguments match those illustrative file names: valid file returns 0, malformed CSV returns 3, and missing file returns 4. Those are **expectations to test against**, not executed project results.

### 5.2. Do not swallow errors and return code 0

A common anti-pattern:

```python
try:
    build_report()
except Exception as exc:
    print(f"Build failed: {exc}")
# Program can finish with status 0 even though the report is invalid.
```

When an error must halt the pipeline, return a failure code:

```python
try:
    build_report()
except Exception as exc:
    print(f"Build failed: {exc}", file=sys.stderr)
    sys.exit(5)
```

Broadly catching `Exception` should only happen at **program boundaries** when normalizing error messages and exit statuses; in inner layers, catch specific error groups to avoid masking programming bugs. Also avoid dumping stack traces or sensitive data into public logs when reporting errors.

## 6. Running and checking child processes in Python

Python's `subprocess` module launches external tools and retrieves termination status. A standard pattern uses `subprocess.run()`, passing an argument list instead of assembling a shell string:

```python
import subprocess
import sys

command = [
    sys.executable,
    "check_inventory.py",
    "inventory.csv",
]

result = subprocess.run(
    command,
    capture_output=True,
    text=True,
    timeout=30,
    check=False,
)

print("returncode:", result.returncode)

if result.returncode != 0:
    print(result.stderr, file=sys.stderr)
    sys.exit(result.returncode)

print(result.stdout)
```

`CompletedProcess.returncode` holds the termination status Python observed. When `check=True`, `subprocess.run` raises `CalledProcessError` if the program exits non-zero; use `check=False` as shown when you want to classify and handle statuses yourself.

Other situations to handle **beyond** reading the return code:

| Situation | Common Python mechanism | How to handle |
| --- | --- | --- |
| Command finishes and returns 0 | `returncode == 0` | Proceed if output content is valid |
| Command finishes and returns non-zero | `returncode != 0` or `CalledProcessError` with `check=True` | Log error, stop or classify for retry |
| Unable to start program | `OSError`, often `FileNotFoundError` | Check path, permissions, and environment |
| Exceeds allowed time limit | `subprocess.TimeoutExpired` | Report timeout and clean up related child processes |
| Orchestrator interrupted | Platform-specific exceptions/signals | Never announce unfinished work as successful |

Example guarding against inability to start or timeouts:

```python
try:
    result = subprocess.run(
        [sys.executable, "check_inventory.py", "inventory.csv"],
        timeout=30,
        check=True,
    )
except subprocess.TimeoutExpired:
    print("Validation timed out", file=sys.stderr)
    sys.exit(5)
except subprocess.CalledProcessError as exc:
    print(f"Validation returned {exc.returncode}", file=sys.stderr)
    sys.exit(exc.returncode)
except OSError as exc:
    print(f"Cannot start validator: {exc}", file=sys.stderr)
    sys.exit(4)
```

Here `5` and `4` are error codes **chosen by the orchestrator**. Reusing the same values as child programs should be clearly specified so error sources are not confused. On POSIX platforms, a negative `returncode` can indicate termination by a signal; how to expose that as the orchestrator's own exit code must be designed intentionally rather than passed through blindly in all cases.

**Safety and correctness note:** for user-supplied parameters, using an argument list and `shell=False` (default) avoids unnecessary shell interpretation pitfalls. If shell syntax is truly required, you must understand quoting, escaping, redirection, and pipelines of the target shell.

## 7. Properties an automated task needs

A workflow can only be re-run reliably many times when state and side effects are controlled.

### 7.1. Idempotency: does re-running create wrong results?

An **idempotent** operation means executing it multiple times under the same conditions produces the same final effect per its contract. For example, overwriting a report file with content computed deterministically from the same data can be idempotent if writes are safe and results are deterministic. Conversely, "increment counter by 1" or "create a new order" is not idempotent by default.

| Task | What could re-running cause? | How to design |
| --- | --- | --- |
| Validate CSV format | Does not alter data | Keep as a pure read-only step |
| Regenerate report from fixed input | May overwrite old result | Deterministic output, safe writes, version checks |
| Copy data | May create duplicate copies | Stable destination names/identifiers |
| Send email | May send duplicates | Persist send state and event IDs |
| Create transaction | May create duplicate charges | Idempotency keys or business-level deduplication |

**Do not automatically retry operations with side effects** merely because a command returned non-zero. For instance, an order-creation command may have persisted the order successfully before losing the response at the end; retrying could create a second order. Determine actual end state and use appropriate idempotency mechanisms.

### 7.2. Atomicity and half-written outputs

A script might be writing `report.json` when interrupted, leaving a truncated file. If the next step only checks "does the file exist?", it may consume a broken artifact.

One design pattern is:

1. Generate data into a **temporary file** in the same suitable directory/storage area.
2. Validate the temporary file, e.g., verify it parses as JSON and contains expected fields.
3. Replace the target file only after validation passes, using an appropriate operation to avoid exposing partially written files.
4. Clean up temporary files on failure; if power-loss durability is needed, also consider flush, fsync, and storage contracts.

Renaming a file within the same file system can provide visibility atomicity under certain conditions, yet does not by itself guarantee data durability across power failures or identical behavior across all file systems and platforms.

### 7.3. Preconditions and postconditions

**Precondition:** file exists, data lies in the allowed range, destination directory has write permission, tool versions match.

**Postcondition:** output exists, has valid structure, references the right input version, and on error no new output is published as valid.

An exit code 0 is far more meaningful when it represents a **verified postcondition**, rather than merely indicating execution reached the last line.

### 7.4. Do not depend vaguely on the current directory

Scripts that work in a terminal yet fail in cron or CI usually fail due to differing relative paths, environment variables, account permissions, or interpreters.

To make runs easy to reproduce, specify:

- Working directory.
- Runtime and dependency versions.
- Required environment variables, defaults, and config sources.
- Input/output access permissions.
- Files allowed to be created or replaced.
- Exit codes and error messages for each step.

Never store passwords, tokens, or access keys directly in scripts or logs.

## 8. Timeouts, retries, and classifying errors

Not every failure should be retried. Retrying only helps when the failure is likely transient and the action can repeat safely.

| Situation | Retry immediately? | Reason |
| --- | --- | --- |
| Syntax error, missing argument | No | Must fix configuration/command |
| CSV contains negative quantity | No | Must fix input data |
| File does not exist | Usually no, unless waiting for an upstream producer | Blind retries rarely help |
| API returns transient overload error | Possibly, if contract permits | Needs backoff, limits, and deadline |
| Brief network blip | Possibly, for safe repeatable actions | Must check side-effect state |
| Permission denied | Usually no | Must fix permissions or identity |
| Task exceeded deadline | Do not continue by default | Results may no longer be useful |

A retry policy usually needs a **maximum attempt count**, **time budget**, **backoff**, **jitter**, and **stop condition**. Distinguish caller-side errors (unlikely to succeed on retry) from transient dependency errors.

Pseudocode example:

```text
for attempt in 1..max_attempts:
    result = run()
    if result.success:
        return success
    if not retryable(result) or deadline_expired():
        return failure
    wait(backoff_with_jitter(attempt))
return failure
```

An error saying "timeout" does not prove the operation never happened. Before automatically retrying, check whether the child process or remote service already performed side effects.

## 9. Logging, reporting, and observing outcomes

Logs help humans see where a run failed; exit codes let machines decide the next step. Good workflows require **both**.

A minimal log record might contain:

```text
run_id=2026-11-29-001
step=validate_inventory
input=inventory.csv
status=FAILED
exit_code=3
duration_ms=82
reason="Line 15: quantity must be non-negative integer"
```

This is an illustrative log, not an actual execution trace. When processing sensitive data, never put row contents, auth tokens, or secrets into logs lacking access controls.

For reliable observability, you usually need:

- **Start/end timestamps** and duration of each step.
- **Exit code and step name** to identify the failing source.
- **Run ID** to correlate related log records.
- **Input/output counts** and invalid-record counts when relevant.
- **Output verification result**, not just a "ran" notice.
- **Retry counts, timeouts**, and task state after interruption.
- **Version metadata** for scripts/tools and impactful settings.

A common shell pattern uses `tee` to both display and write stdout to a log, while preserving the main program's failure status. In CI, log files and test reports can be saved as artifacts; however, that does not replace the rule of failing the build when a mandatory step fails.

### 9.1. Both success and failure paths must be verified

A script that merely prints "done" on success is not enough. Deliberately simulate scenarios:

- Missing arguments or non-existent paths.
- CSV missing columns or containing invalid data.
- Missing write permission on the destination directory.
- Child process exiting with a non-zero code.
- Task exceeding its time limit.
- Report-generation step writing a partial file and being interrupted.

For each case, verify the orchestrator stops at the right step, does not mark the pipeline successful, and leaves no falsely valid outputs behind.

## 10. CI, schedules, and execution environments

Automation can start as a terminal command and later move into **CI**, scheduled tasks, or background jobs.

| Execution environment | Example purpose | What to check |
| --- | --- | --- |
| Developer terminal | Check data before committing | Shell, working directory, libraries |
| CI pipeline | Automated test/lint/build on code changes | Exit codes, artifacts, isolated environment |
| Unix cron | Periodic report processing | `PATH`, schedule, time zone, account, logs |
| Windows Task Scheduler | Scheduled task execution | Interpreter, permissions, paths, "last run result" |
| Job runner/worker | Queued job processing | Retries, idempotency, timeouts, data durability |
| Container | Package tools in a consistent environment | Entrypoint, signal forwarding, main process exit code |

### 10.1. A conceptual CI example

```yaml
steps:
  - name: Validate inventory
    run: python check_inventory.py inventory.csv
  - name: Run tests
    run: python -m unittest discover -s tests
  - name: Build report
    run: python build_report.py inventory.csv report.json
```

This is an **illustrative YAML format**, not a ready-to-use configuration for every CI platform. Runners typically mark a step failed when a command exits non-zero according to platform rules. Check how your CI handles shell wrappers, pipelines, and "continue on error" options; accidentally enabling error-ignoring lets later steps run after earlier ones broke.

### 10.2. Cron and Task Scheduler do not understand business logic

A scheduler can report "executed" even when the generated report is wrong, if the script returns 0 on failure. To handle this:

1. Scripts must signal failure via exit codes.
2. Orchestrators must record status and logs.
3. For critical jobs, add postcondition checks, failure alerts, and safe re-run mechanisms.
4. Decide what happens if a prior run is still active when the next schedule triggers: reject, queue, or allow bounded concurrency.

Scheduled automation must account for time zones and clock changes, and should not calculate schedules by assuming every day is always 24 hours in every time zone. Use appropriate system schedulers or date-time libraries.

## 11. Common automation mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Not checking exit codes | Continues after bad data or broken build | Halt mandatory steps on non-zero status |
| Logging errors yet exiting with 0 | CI/cron reports false success | Return an appropriate failure code |
| Checking `$?` too late | Reads another command's status | Capture immediately after command or use `if command` |
| Checking only the last command of a pipeline | Earlier failures are masked | Use `pipefail` in Bash and inspect pipeline |
| Using `$LASTEXITCODE` for PowerShell cmdlets | Reads stale unrelated native status | Use `try/catch` and `-ErrorAction Stop` for cmdlets |
| Assuming every non-zero is retryable | Infinite retries on bad data/syntax | Classify errors by contract |
| Treating file existence as sufficient | Consumes half-written or wrong output | Check postconditions and publish outputs safely |
| Building commands by string concatenation from input | Quoting bugs, command injection risk | Pass argument lists and control shell usage |
| Re-running steps with side effects without checks | Duplicate transactions or emails | Idempotency keys, state tracking, and retry rules |
| Not specifying working directory | Works on machine A, fails in CI | Pin/verify working directory |
| Hiding stderr or deleting needed logs | Hard to investigate due to missing evidence | Structured logging while protecting sensitive data |
| Treating exit code 0 as sufficient proof of correctness | Accepts wrong business data | Combine tests with output verification |

## 12. Practice exercises

### Exercise A — Reading exit codes and finding stop points

Suppose a pipeline has four steps: validate data, run tests, generate report, upload report. In one run, exit codes are expected to be `0`, `1`, not run, not run.

1. Which step failed?
2. Which steps must not continue?
3. What happens if the script merely prints "test failed" yet exits with code 0?
4. Write a Bash or PowerShell conditional blocking report generation after tests fail.

### Exercise B — Distinguishing stdout, stderr, and exit codes

A command prints 50 lines of results, writes "connection interrupted" to stderr, and returns code 4. Explain why the 50 printed lines must not be treated as proof of completion. If recovery is needed, what else must be determined about completeness and side effects?

### Exercise C — Creating test data for `check_inventory.py`

Write three small CSV files:

```csv
sku,quantity
A,10
B,0
```

Create one version missing the `quantity` column and one version with `quantity` equal to `-1`. Predict the exit code and stderr for each case per the example contract. Explain why `-1` is rejected even though `int("-1")` succeeds.

### Exercise D — Preventing masked pipeline errors

A Bash script calls:

```bash
python3 build_report.py data.csv report.json | tee report.log
```

Suppose `python3` fails while `tee` succeeds. Explain why the pipeline can report success when `pipefail` is off, and write a proper check. If `tee` also fails, why inspect both logs and individual component statuses?

### Exercise E — Is retrying safe?

A script calls a "create invoice" API and times out. The user re-runs the script, resulting in two identical invoices.

1. Why does a timeout not prove the operation never completed?
2. Is a non-zero exit code sufficient to decide to retry?
3. Design a request identifier, status check, and appropriate retry mechanism.
4. Add a test ensuring the same business intent does not create two invoices.

### Exercise F — Designing a CLI contract

Design a hypothetical command `verify_scores` validating a student grade file. Specify inputs, outputs, code 0, usage syntax errors, invalid data errors, and file-read errors. Describe how an orchestration script halts the workflow if the grade file contains out-of-range values.

### Exercise G — Verifying a workflow terminates cleanly

Create a table of at least six scenarios: success, missing input, invalid data, child process fails to launch, timeout, and output write error. For each scenario, state:

- Triggering condition.
- Expected exit code per your custom contract.
- Required message or log.
- Which steps may continue.
- State of output files after stopping.

**Self-assessment criteria:** Can determine each step's exit code; never confuse log messages with outcomes; handle Bash, PowerShell, and Python appropriately; design steps safe for re-running; and write tests proving the pipeline never publishes outputs when a mandatory stage fails.

## 13. Checklist before moving a script into automation

1. **Goal:** What work needs repeating, when does it run, and what counts as success?
2. **Inputs:** Are arguments, paths, tool versions, and configuration clear?
3. **Dependencies:** Are step ordering and start conditions expressed?
4. **Exit codes:** Do mandatory failures return documented non-zero codes?
5. **Shell:** Are Bash/PowerShell and pipeline, quoting, and error handling specified?
6. **Data:** Are structure, value ranges, and required permissions validated?
7. **Outputs:** Are output contents checked, with temporary files and partial outputs handled?
8. **Retries:** Are transient errors, deadlines, and idempotency distinguished?
9. **Security:** No secrets in code, commands, or logs; no unsafe data interpolation into shells?
10. **Observability:** Do logs include step, status, exit code, duration, and run ID?
11. **Testing:** Have success, bad data, missing permissions, and failing child processes all been tested?
12. **Operations:** Are working directory, service account, schedule, and overlap handling verified?

## 14. Key takeaways

**Reliable automation** does more than reduce manual effort—it turns a sequence of commands into a verifiable workflow. Every stage needs an input–output contract, success criteria, error reporting, and re-run rules. **Exit codes** are the key signal connecting steps together: normally `0` means passing and non-zero means action is needed per the program's convention.

Check exit codes immediately after commands, understand differences between Bash and PowerShell, propagate child process errors clearly, and pair exit codes with output content verification. By adding logging, timeouts, idempotency, and failure-path testing, simple repetitive tasks become a solid foundation for test pipelines, software builds, data processing, and system operations.
