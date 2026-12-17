# Porting a Task Between Bash and PowerShell by Behavior

An operations team has a Bash script that reads a list of tasks, counts how many are open and how many are completed, and prints a single summary line for CI. When migrating part of the pipeline to Windows and PowerShell, someone replaced `grep` with `Select-String`, `wc -l` with `.Count`, and `$?` with `$LASTEXITCODE`. The translation worked on a small sample file, but started failing when filenames contained spaces, the final line did not end with LF, the input was malformed, or PowerShell returned an object instead of a string. CI still reported success even though the program had encountered an error.

The issue is not just syntax. **Porting a task between two shells must preserve observable behavior**: the same set of valid inputs, the same classification of invalid inputs, the same business output, and the same stdout/stderr, exit code, and side-effect policies. The two scripts do not need to look identical in commands, function structure, or internal data types.

This **Hands-on Exercises** lesson belongs to the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module: applying shells, paths, quoting, environment variables, I/O streams, pipelines, exit codes, scripts, processes, PATH, and the differences between Bash and PowerShell to build a conversion that can be **tested and explained with evidence**. The main lab implements the same task in **Bash 3.2+** and **PowerShell 7+**, then runs a test matrix, investigates behavioral divergence bugs, and extends into a CI environment.

> **Safety scope:** examples only read an input file and print results; they do not delete, rename, deploy, or make network connections. Create mock data in a test workspace you own. Do not run scripts from untrusted repositories with elevated privileges, and do not modify PATH, execution policy, profiles, or machine-wide environment settings. Do not put real secrets into test files or logs. The sample outputs below are **expected results**, not a report of execution on the learner's machine.

## 1. Goal: Port "Behavior," Not Translate Keywords

You have completed this lesson when you can:

1. Write a **behavioral contract** before choosing an implementation.
2. Create two scripts for the same task in Bash and PowerShell 7+.
3. Handle paths containing spaces by passing exactly one argument.
4. Read files according to defined rules, including a final line without a newline.
5. Distinguish comments, blank lines, valid records, and malformed records.
6. Print the result as **a single data line on stdout**.
7. Print diagnostics **containing no sensitive data** to stderr.
8. Return exit codes `0`, `2`, `3`, `4` consistently according to the cause.
9. Prevent pipeline errors, exceptions, or process wrappers from masking exit codes.
10. Compare results after normalizing permitted differences, rather than eyeballing output.
11. Clearly state areas **not guaranteed by the contract**, such as arbitrary binary, unusual file encodings, or Windows/Unix permissions.
12. Run regression tests on the OS/shell versions the team actually supports.

**The most important output of this lesson is the test suite and PASS criteria**, not just two syntactically valid script files.

## 2. Map of a Task Moving Between Two Runtimes

```mermaid
flowchart TD
    I["Input: path and worklist file"] --> C["Behavioral contract"]
    C --> B["Bash implementation"]
    C --> P["PowerShell implementation"]
    B --> O1["stdout / stderr / exit code"]
    P --> O2["stdout / stderr / exit code"]
    O1 --> T["Comparator with normalization"]
    O2 --> T
    T --> D{"Equivalent per contract?"}
    D -->|"Yes"| G["PASS / promote to CI"]
    D -->|"No"| R["Identify divergence in parser, file, output, or launcher"]
```

The contract is a language-independent layer. Do not start with "Bash uses `for`, so PowerShell must also use `foreach`." The first question is: **what is the application permitted to do, and what does the caller observe?**

### 2.1. What Can Differ While Still Being Correct

- Bash uses `while IFS= read -r`; PowerShell uses `.NET StreamReader`.
- Bash uses `case` or `[[ ... =~ ... ]]`; PowerShell uses .NET regex.
- Bash counts with integer variables; PowerShell can also use integers.
- The command-line string to invoke the script from a parent shell differs.
- Windows typically uses `CRLF` in console output; Unix-like systems use `LF`.
- Relative path resolution and directory separators depend on the OS.

If the contract only requires a **logical line of text**, trailing newline differences do not necessarily mean FAIL. If the contract requires **identical bytes**, encoding and newlines must be brought into the policy.

### 2.2. What Must Not Differ

- The same valid file must produce the same counts.
- The same structural record errors must be rejected, not silently skipped.
- Must not report `TOTAL=...` on stdout when the input is invalid.
- Must not return exit 0 when an execution error occurs.
- Must not accidentally create files or execute binaries from input.
- Must not allow file content to be executed as shell code.

## 3. Sample Task: Summarizing a TODO/DONE List

Task name: **Worklist summary**.

A text file contains task status records:

```text
# sample worklist
TODO|alpha-1
DONE|beta_2
TODO|gamma.3
```

Business requirement: read the file, skip empty lines and comments, validate that records match the format, count `TOTAL`, `TODO`, and `DONE`, and print one summary line.

### 3.1. Input Data Contract

The baseline lab **deliberately narrows the format** to remain verifiable and avoid locale dependencies:

| Property | Rule |
| --- | --- |
| File | Regular text file owned by the learner, small size in a sandbox. |
| Encoding | UTF-8 **without BOM**; record and comment contents use ASCII only. |
| Line endings | Consistent `LF` or `CRLF` supported; final line without newline accepted. |
| Blank line | Lines of length 0 are skipped; lines containing spaces are **not** considered blank. |
| Comment | Lines with `#` at the very first character position are skipped. |
| Record | `STATUS|ID` with **a single** pipe character. |
| `STATUS` | Exactly `TODO` or `DONE`, case-sensitive. |
| `ID` | `[A-Za-z0-9][A-Za-z0-9_.-]*`; no whitespace. |
| Order | Does not affect counts; do not re-sort the file. |
| Duplicate IDs | Allowed and counted as separate records; no uniqueness policy yet. |
| Out of scope | Embedded NUL, binary, BOM, invalid UTF-8, CR-only, and inputs exceeding test resource limits. |

**Note:** the file path **may contain spaces or Unicode**, even though *record content* is restricted to ASCII. These are two separate things to test independently.

### 3.2. Valid Record Examples

```text
TODO|a
DONE|task_2
TODO|v1.2
DONE|abc-99
# comment ignored

```

### 3.3. Invalid Record Examples

```text
WAIT|alpha
todo|alpha
TODO|
DONE|two words
TODO|a|b
 TODO|alpha
```

Each line in the block above is a **separate** test case, not a single file to run intact. Instead of silently calling `trim` on every input, the validator reports an error when the format does not match.

## 4. Interface and Output Contract

The two runtimes use invocation syntax suited to their shells, but both accept the same **single logical parameter: the input file path**.

Bash:

```bash
bash ./summarize-work.sh "./tasks work.txt"
```

PowerShell 7+:

```powershell
pwsh -NoProfile -NonInteractive -File ./Summarize-Work.ps1 -InputFile './tasks work.txt'
```

### 4.1. Stdout on Success

With the example data:

```text
TOTAL=3 TODO=2 DONE=1
```

The requirement is **exactly one logical data line**, containing three counters in the order `TOTAL`, `TODO`, `DONE`. The trailing newline may follow OS conventions; verification compares **the stripped line**, not requiring Windows to emit exact byte `0A` like Linux.

### 4.2. Stderr and Exit Codes on Error

| Scenario | Exit | Stdout | Logical Stderr |
| --- | ---: | --- | --- |
| Success | 0 | One summary line. | Empty. |
| Missing path or empty path | 2 | Empty. | `ERROR[USAGE]: expected an input file` |
| File does not exist, is a directory, or is unreadable | 3 | Empty. | `ERROR[IO]: cannot read input` |
| Malformed record on line 5 | 4 | Empty. | `ERROR[FORMAT]: line 5` |

`2`, `3`, `4` are codes **per the lab contract**, not mandatory rules for Bash/PowerShell or the OS. Errors outside the contract boundary—such as a loader failing to start PowerShell, invalid script syntax, or the host being killed—may return different codes.

### 4.3. No Partial Results

If the first 10 records are valid but line 11 is invalid, neither program **may print a success summary**. The entire file must be validated before writing to stdout.

### 4.4. Diagnostic Security

Error messages state only the **error category and line number**, without echoing raw records or file paths containing sensitive information. In real scenarios, a different logging policy may be chosen, but redaction is required.

## 5. Preparing the Lab Environment

Choose a test workspace you own; store the following inside it:

```text
lab/
  tasks work.txt
  summarize-work.sh
  Summarize-Work.ps1
```

You can run both scripts on **the same OS** if both Bash and PowerShell 7+ are installed (e.g., Linux with `pwsh` or Windows with Git Bash/WSL). However, do not treat Windows Git Bash and WSL Linux as having the same filesystem/OS APIs.

### 5.1. Verifying Exact Versions

Inside the running Bash shell:

```bash
printf 'Bash version: %s\n' "$BASH_VERSION"
```

Inside the running PowerShell shell:

```powershell
$PSVersionTable.PSVersion.ToString()
$PSVersionTable.PSEdition
```

`bash --version` and `pwsh --version` often launch **a different process** via PATH. When a job has multiple installations, confirm the executable of the **actual process running the script**; do not infer from the terminal name.

### 5.2. No Admin Privileges Needed

The scripts do not write to system directories, install modules, create network listeners, or change execution policies. If PowerShell is not available on your OS, you can still run the Bash lab and **review** the PowerShell script, though you cannot claim parity has been tested in practice.

### 5.3. Use ASCII Data in Content to Reduce Noise

The printed output is ASCII only, avoiding many console encoding differences. The lab will **test Unicode in paths**, without immediately expanding to Unicode normalization in IDs. Only extend the format after baseline parity PASSES.

## 6. Creating a Valid Fixture in Bash

In a test directory, the following command writes **a new file or overwrites a test file of the same name**:

```bash
printf '%s\n' \
  '# sample worklist' \
  'TODO|alpha-1' \
  'DONE|beta_2' \
  'TODO|gamma.3' \
  > './tasks work.txt'
```

The content is ASCII only, and `printf '%s\n'` produces LF on standard Bash.

### 6.1. Why Quote the Filename?

`'./tasks work.txt'` is **one path** containing a space. When using a variable, reference it as `"$input"` so word splitting or globbing does not occur.

### 6.2. Do Not Use Untrusted Data as a Format String

A safe example is `printf '%s\n' "$value"`, not `printf "$value"`. The latter allows `%` and escape characters to be interpreted as format specifiers.

### 6.3. Writing the Fixture from PowerShell 7+

In a test workspace you own:

```powershell
$content = @(
    '# sample worklist'
    'TODO|alpha-1'
    'DONE|beta_2'
    'TODO|gamma.3'
) -join "`n"

$content += "`n"
$path = Join-Path (Get-Location).Path 'tasks work.txt'

[IO.File]::WriteAllText(
    $path,
    $content,
    [Text.UTF8Encoding]::new($false)
)
```

`WriteAllText` overwrites the target file if it exists; apply only in the test directory. The encoding is explicitly **UTF-8 without BOM** to avoid default differences between Windows PowerShell 5.1 and PowerShell 7.

## 7. Complete Bash Implementation

Save as **`summarize-work.sh`**:

```bash
#!/usr/bin/env bash

# Contract: Bash 3.2+, ASCII UTF-8 input without BOM,
# LF/CRLF, and accepts a final line without LF.
set -u
export LC_ALL=C

fail() {
    local kind=$1
    local code=$2
    local detail=$3
    printf 'ERROR[%s]: %s\n' "$kind" "$detail" >&2
    exit "$code"
}

# Accept only one path argument, do not implicitly default from CWD.
if (( $# != 1 )); then
    fail USAGE 2 'expected an input file'
fi

input=$1
if [[ -z $input ]]; then
    fail USAGE 2 'expected an input file'
fi

if [[ ! -f $input || ! -r $input ]]; then
    fail IO 3 'cannot read input'
fi

total=0
todo=0
done_count=0
line_number=0

while IFS= read -r row || [[ -n $row ]]; do
    ((line_number += 1))

    # Strip one CR from a CRLF line ending.
    if [[ $row == *$'\r' ]]; then
        row=${row%$'\r'}
    fi

    # Only truly empty lines or lines starting with # are skipped.
    if [[ -z $row || $row == \#* ]]; then
        continue
    fi

    # One record: TODO|ID or DONE|ID.
    # ASCII regex and restricted ID character set.
    if [[ ! $row =~ ^(TODO|DONE)\|([A-Za-z0-9][A-Za-z0-9_.-]*)$ ]]; then
        fail FORMAT 4 "line $line_number"
    fi

    case "${BASH_REMATCH[1]}" in
        TODO) ((todo += 1)) ;;
        DONE) ((done_count += 1)) ;;
    esac
    ((total += 1))
done < "$input"

# Print to stdout only after traversing all input successfully.
printf 'TOTAL=%d TODO=%d DONE=%d\n' "$total" "$todo" "$done_count"
exit 0
```

### 7.1. Why Not Use `cat file | while read ...`?

In Bash, a pipeline can run the `while` body in a subshell context, preventing counter updates from reaching the outer shell. Use:

```bash
while ...; do
    ...
done < "$input"
```

so the loop updates variables in the script's appropriate execution context. Do not assume all shells/versions handle pipeline loops the same way.

### 7.2. Why Not Use `for line in $(cat file)`?

Command substitution can strip trailing newlines; then word splitting and pathname expansion break line boundaries, especially with spaces or wildcards. It is not a reliable line reader.

### 7.3. Why Use `IFS= read -r`?

- `IFS=` prevents `read` from trimming/splitting input by IFS in this context.
- `-r` keeps backslashes literal.
- The `|| [[ -n $row ]]` branch preserves a final line missing a newline.
- Stripping CR handles CRLF according to the lab format.

If the file contains arbitrary binary/NUL, shell line reading **does not guarantee byte preservation**; the lesson intentionally excludes that input.

### 7.4. Why Not Rely on `set -e` as the Sole Check?

An arithmetic command like `((n++))` can return status 1 when the pre-increment expression evaluates to 0, even though it incremented the variable. With `set -e`, this sometimes causes the script to exit unexpectedly. The sample uses `((n += 1))` and **explicit error handling** on critical branches.

`set -u` helps catch some unset variables, but does not replace input validation, error handling, or the exit code contract.

### 7.5. I/O Limitations of the Baseline Sample

`-f`/`-r` are observations before opening the file, **not eliminating races** if the file changes between check and read. Filesystem errors occurring mid-stream are not normalized as thoroughly as in a production-grade binary reader. In this lab, use only small, regular, stable files owned by the learner. Extensions will discuss tighter I/O design.

## 8. Reading the Bash Output

With the valid fixture:

```bash
bash ./summarize-work.sh './tasks work.txt'
```

Expected result:

```text
TOTAL=3 TODO=2 DONE=1
```

One way to observe the status in a test shell:

```bash
bash ./summarize-work.sh './tasks work.txt'
status=$?
printf 'exit=%s\n' "$status"
```

Expected status `0`.

**Note:** `printf 'exit=...'` is output from the **test launcher**, not business output from the script. When comparing the two programs, capture output only from the program under test.

## 9. Complete PowerShell 7+ Implementation

Save as **`Summarize-Work.ps1`**:

```powershell
#requires -Version 7.0
param(
    [string]$InputFile
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

function Fail-Work {
    param(
        [string]$Kind,
        [int]$Code,
        [string]$Detail
    )

    [Console]::Error.WriteLine(
        ('ERROR[{0}]: {1}' -f $Kind, $Detail)
    )
    exit $Code
}

# One logical parameter: path. PowerShell parameter uses -InputFile.
if ([string]::IsNullOrEmpty($InputFile) -or $args.Count -gt 0) {
    Fail-Work USAGE 2 'expected an input file'
}

if (-not [IO.File]::Exists($InputFile)) {
    Fail-Work IO 3 'cannot read input'
}

$total = 0
$todo = 0
$doneCount = 0
$lineNumber = 0
$reader = $null

try {
    # Strict UTF-8 so invalid bytes are not silently replaced.
    $utf8 = [Text.UTF8Encoding]::new($false, $true)

    # detectEncodingFromByteOrderMarks = false per contract.
    $reader = [IO.StreamReader]::new(
        $InputFile,
        $utf8,
        $false
    )

    $pattern = '\A(TODO|DONE)\|([A-Za-z0-9][A-Za-z0-9_.-]*)\z'
    $options = [Text.RegularExpressions.RegexOptions]::CultureInvariant

    while ($null -ne ($line = $reader.ReadLine())) {
        $lineNumber += 1

        # ReadLine strips LF/CRLF; do not auto-trim spaces in content.
        if ($line.Length -eq 0 -or $line.StartsWith('#')) {
            continue
        }

        $match = [regex]::Match($line, $pattern, $options)
        if (-not $match.Success) {
            Fail-Work FORMAT 4 "line $lineNumber"
        }

        if ($match.Groups[1].Value -ceq 'TODO') {
            $todo += 1
        }
        else {
            $doneCount += 1
        }
        $total += 1
    }
}
catch [Text.DecoderFallbackException] {
    Fail-Work FORMAT 4 'invalid UTF-8'
}
catch [IO.IOException] {
    Fail-Work IO 3 'cannot read input'
}
catch [UnauthorizedAccessException] {
    Fail-Work IO 3 'cannot read input'
}
finally {
    if ($null -ne $reader) {
        $reader.Dispose()
    }
}

# Do not print partial results; one stdout line after validation.
[Console]::Out.WriteLine(
    ('TOTAL={0} TODO={1} DONE={2}' -f $total, $todo, $doneCount)
)
exit 0
```

### 9.1. Why Use `.NET StreamReader` Instead of `Get-Content`?

`Get-Content` emits objects down the PowerShell pipeline, with behavior and options regarding encoding, newlines, `-Raw`, and output cardinality that differ from Bash `read`. `.NET StreamReader` provides an explicit line-reading loop, supports a strict UTF-8 decoder, and reads from a single stable source.

This **does not mean** `Get-Content` is wrong. It is entirely appropriate for other problems; here we choose an API that clearly expresses the **line-reader contract**.

### 9.2. Why Use .NET Regex Instead of `-split '\|'`?

Because `STATUS|ID` requires a fully valid record. Regex provides `\A`/`\z` anchors and an explicit ASCII character class. `-split '\|'` alone does not check element count, valid IDs, or a second pipe.

### 9.3. Why Not Rely Blindly on `$Matches`?

PowerShell regex operators can create or retain `$Matches` state under varying conditions; when porting logic from Bash `BASH_REMATCH`, using **a local `Regex.Match` object** avoids depending on an automatic variable from prior checks.

### 9.4. Why Use `-ceq`?

PowerShell string comparison operators without the `c` prefix are normally case-insensitive. The task requires uppercase `TODO` and `DONE`; `-ceq` expresses that contract when comparing match results.

### 9.5. Why Use `[Console]::Error.WriteLine`?

PowerShell has its own streams and error records; `Write-Error` can produce nonterminating or terminating errors depending on `$ErrorActionPreference`. The sample chooses an explicit **stderr text contract** for a CLI program; calling `[Console]::Error.WriteLine` followed by `exit n` avoids having the PowerShell host format error records differently across versions.

This is a choice for a **text-oriented CLI**. If a PowerShell API needs to return structured error records to callers in the same engine, you can design differently as long as tests know the contract.

### 9.6. Why Not Just Use `throw`?

`throw` fails the script, but exit status and message formatting can depend on the host and exception rendering. The contract here requires a stable error category and exit code, so `Fail-Work` handles **known input error domains**. Unexpected errors still need separate logging/inspection, never masked by success 0.

## 10. Running the PowerShell Version and Reading the Exit Code

In PowerShell 7+:

```powershell
pwsh -NoProfile -NonInteractive -File ./Summarize-Work.ps1 `
    -InputFile './tasks work.txt'

$exitCode = $LASTEXITCODE
"exit=$exitCode"
```

Expected: one business output line and status 0.

### 10.1. `-NoProfile` Reduces Variance, Does Not Sandbox

This flag skips loading PowerShell profiles per engine/host semantics. It **does not clear inherited environment variables, block filesystem/network access, verify the script**, or exclude modules imported by the script itself.

### 10.2. The Task's PowerShell Version Matters More Than the Terminal's

Windows PowerShell 5.1 is invoked with `powershell.exe`, while PowerShell 7+ uses `pwsh.exe` on Windows and `pwsh` on Unix-like systems. If Windows Task Scheduler calls `powershell.exe`, testing in a `pwsh` terminal **does not prove** the scheduled task uses PS7.

### 10.3. PowerShell Parameter Naming Is Intentional

PowerShell uses `-InputFile`, whereas Bash takes one positional argument. **Equivalent input behavior** does not require identical CLI syntax: what matters is that the adapter/launcher knows how to pass the same file path to the corresponding implementation.

If a product requires **identical CLI byte syntax**, design an added wrapper or parsing layer and test that wrapper separately.

## 11. Comparing Both Implementations Decision by Decision

| Decision | Bash | PowerShell 7+ |
| --- | --- | --- |
| Single file path | `$1` after `"$#"` check. | `param([string]$InputFile)`. |
| Preventing space splitting in path | `"$input"` in redirection. | `[IO.StreamReader]::new($InputFile,...)` takes a single string path. |
| Regular file check | `[[ -f $input && -r $input ]]`. | `[IO.File]::Exists($InputFile)` and open. |
| Line-by-line reading | `IFS= read -r row`. | `$reader.ReadLine()`. |
| Final line missing newline | `read ... || [[ -n $row ]]`. | `ReadLine()` returns the final line. |
| CRLF | Strip one trailing CR after `read`. | `StreamReader.ReadLine()` accepts CRLF. |
| Blank line | `[[ -z $row ]]`. | `$line.Length -eq 0`. |
| Comment | Pattern starting with `#`. | `.StartsWith('#')`. |
| ASCII record validation | Bash regex `[[ ... =~ ... ]]`. | .NET Regex.Match. |
| Case sensitivity | `LC_ALL=C` + exact regex. | Regex case-sensitive by default and `-ceq`. |
| Increment counters | `((todo += 1))`. | `$todo += 1`. |
| Expected errors | `fail` prints to stderr, `exit n`. | `Fail-Work` prints to stderr, `exit n`. |
| Success | `printf ...` then `exit 0`. | `Console.Out.WriteLine` then `exit 0`. |
| No partial output | Print after `while` loop. | Print after `try`/`finally`. |

This table is a **design-decision mapping**, not a dictionary where "command A = command B."

## 12. Self-Verification with the Sample Fixture

After creating `tasks work.txt`, run both versions **with the exact same file bytes**:

Bash:

```bash
bash ./summarize-work.sh './tasks work.txt'
```

PowerShell:

```powershell
pwsh -NoProfile -NonInteractive -File ./Summarize-Work.ps1 `
    -InputFile './tasks work.txt'
```

Expected:

```text
TOTAL=3 TODO=2 DONE=1
```

If one version lacks an executable or fails due to host configuration, classify that as a **setup/test environment failure** rather than rushing to alter business logic.

### 12.1. Do Not Require Terminals to Emit the Same Newline Byte

Windows Console/PowerShell may use the platform line terminator; Bash typically prints LF. Compare **line content**, counts, and exit codes when the contract specifies a logical line, while keeping stderr separate.

### 12.2. Do Not Use `Write-Host` for Machine-Readable Output

PowerShell `Write-Host` is aimed at display; stream semantics vary across versions. The sample uses `[Console]::Out.WriteLine` for clean CLI stdout text; a PowerShell-native function may choose to output objects, but must define an adapter when exporting to external tools.

## 13. Input Test Suite: From Valid to Invalid

Each case uses **a separate fixture**:

| ID | File content (logical lines) | Expected |
| --- | --- | --- |
| T01 | Empty file | `TOTAL=0 TODO=0 DONE=0`, exit 0. |
| T02 | Comments and blank lines only | All 0, exit 0. |
| T03 | `TODO|a` | `TOTAL=1 TODO=1 DONE=0`, exit 0. |
| T04 | `DONE|a` | `TOTAL=1 TODO=0 DONE=1`, exit 0. |
| T05 | `TODO|a`, `DONE|b`, `TODO|c` | `TOTAL=3 TODO=2 DONE=1`, exit 0. |
| T06 | Valid record, no trailing LF at EOF | Final line still counted, exit 0. |
| T07 | CRLF file | Same counts as LF version, exit 0. |
| T08 | Path containing spaces | Correct counts, exit 0. |
| T09 | Path containing Unicode, ASCII content | Correct counts if filesystem/launcher supports it, exit 0. |
| T10 | `WAIT|a` | `ERROR[FORMAT]: line 1`, exit 4. |
| T11 | `todo|a` | Format error, exit 4. |
| T12 | `TODO|` | Format error, exit 4. |
| T13 | `TODO|a|b` | Format error, exit 4. |
| T14 | `TODO|two words` | Format error, exit 4. |
| T15 | Line with spaces only | Format error, exit 4. |
| T16 | Line 1 comment, line 2 `DONE|x`, line 3 invalid | `ERROR[FORMAT]: line 3`, exit 4, empty stdout. |
| T17 | No file path | Usage error, exit 2. |
| T18 | Nonexistent file | IO error, exit 3. |
| T19 | Path pointing to directory | IO error, exit 3. |
| T20 | Unreadable file per account | IO error if OS actually denies access; do not assume across all accounts/OSes. |

Cases outside the baseline contract (UTF-8 BOM, NUL, invalid UTF-8, CR-only) should be **marked unsupported** rather than lumped into guaranteed parity PASSes.

## 14. Creating Error Fixtures Without Touching Production

In a test directory with Bash:

```bash
printf '%s\n' 'WAIT|a' > './case-bad-status.txt'
printf '%s\n' 'TODO|' > './case-empty-id.txt'
printf 'TODO|last-no-newline' > './case-no-final-lf.txt'
printf 'TODO|a\r\nDONE|b\r\n' > './case-crlf.txt'
printf '%s\n' 'TODO|a' 'bad-row' > './case-line-2.txt'
```

These operations **overwrite specific fixture filenames**. Run only in the lesson workspace.

### 14.1. Inspecting Bytes When Needed

On Unix-like systems with the `od` utility:

```sh
od -An -tx1 -N 64 ./case-crlf.txt
```

`0D 0A` pairs verify CRLF; `0A` is LF. Tool and option availability differ across GNU, BSD, and BusyBox.

### 14.2. Do Not Verify CRLF Using an Editor Alone

An editor may render CRLF the same as LF. When parity fails only in a Linux container, inspect the actual file bytes at **the point where the process reads them**, not just the file displayed on a developer machine.

## 15. A Bash Test Harness for the Bash Script

In the test workspace, you can create a smoke-test script with the following helper:

```bash
#!/usr/bin/env bash
set -u

program=./summarize-work.sh
failures=0

run_case() {
    local name=$1 expected_status=$2 expected_stdout=$3
    shift 3

    local stdout
    local status

    if stdout=$(bash "$program" "$@" 2>/dev/null); then
        status=0
    else
        status=$?
    fi

    if [[ $status -ne $expected_status ||
          $stdout != "$expected_stdout" ]]; then
        printf 'FAIL %s exit=%s\n' "$name" "$status" >&2
        failures=$((failures + 1))
    else
        printf 'PASS %s\n' "$name"
    fi
}

run_case good 0 'TOTAL=3 TODO=2 DONE=1' './tasks work.txt'
run_case bad 4 '' './case-bad-status.txt'
run_case missing-file 3 '' './not-a-real-worklist.txt'
run_case no-argument 2 ''

if (( failures != 0 )); then
    printf 'FAILURES=%d\n' "$failures" >&2
    exit 1
fi

printf '%s\n' 'PASS: selected Bash behavior tests'
```

### 15.1. This Is Only a Smoke Test, Not a Parity Test

The helper above **does not compare** against the PowerShell version; it only verifies selected Bash outcomes. It also discards stderr with `2>/dev/null`, so it does not assert the error message/category yet. When building an official test suite, capture **stdout and stderr separately** using temporary files in a sandbox workspace, then verify error lines as well.

### 15.2. Why Use `if stdout=$(...)`?

A negative test **expects** the child to return nonzero. Using `set -e` and calling the command directly can cause the runner to exit before checking status. This pattern records status across both success and error branches.

### 15.3. Command Substitution Can Strip Trailing Newlines

`$(...)` strips trailing newlines from output, so this comparison applies to **a single logical line**, not proving byte-for-byte equivalence. To test bytes, use binary file capture and appropriate utilities.

## 16. PowerShell Test Harness for the PowerShell Script

In PowerShell 7+ opened at the test workspace:

```powershell
$scriptPath = Join-Path (Get-Location).Path 'Summarize-Work.ps1'
$pwshPath = (Get-Command pwsh -CommandType Application -ErrorAction Stop).Source

$cases = @(
    @{ Name = 'good';     Path = './tasks work.txt';           Exit = 0 },
    @{ Name = 'bad';      Path = './case-bad-status.txt';      Exit = 4 },
    @{ Name = 'missing';  Path = './not-a-real-worklist.txt'; Exit = 3 }
)

foreach ($case in $cases) {
    $output = & $pwshPath -NoProfile -NonInteractive `
        -File $scriptPath -InputFile $case.Path

    $exitCode = $LASTEXITCODE

    if ($exitCode -ne $case.Exit) {
        throw ('FAIL {0}: expected {1}, got {2}' -f `
            $case.Name, $case.Exit, $exitCode)
    }

    if ($case.Exit -eq 0) {
        if (($output -join "`n") -cne 'TOTAL=3 TODO=2 DONE=1') {
            throw ('FAIL {0}: output mismatch' -f $case.Name)
        }
    }
    else {
        if (@($output).Count -gt 0) {
            throw ('FAIL {0}: unexpected stdout' -f $case.Name)
        }
    }

    'PASS {0} exit={1}' -f $case.Name, $exitCode
}
```

### 16.1. Limitations of the Sample Test Harness

- `$output` captures stdout text through the PowerShell pipeline; stderr is left separate and **not yet asserted**.
- When a PowerShell native command returns nonzero, error-handling behavior can also depend on `$PSNativeCommandUseErrorActionPreference` and version; real test frameworks should configure this explicitly.
- Each fixture runs in a child `pwsh -NoProfile` process, avoiding dependence on the test terminal's profile.
- If `Get-Command pwsh` resolves a different installation from the release target, pin the executable path in test configuration.
- Missing-file tests must not accidentally match a real file name; check the test workspace.

### 16.2. Missing-Argument Case Should Be Added

The PowerShell script uses `param([string]$InputFile)`. When `-File` is called without `-InputFile`, the validator explicitly returns usage 2. Add a case spawning without the named argument and assert code 2 in a full harness.

## 17. Designing a True Parity Test

A parity test must feed **the exact same byte-level input file** to both implementations, then compare results against the contract:

```text
fixture bytes
    |
    +--> bash summarize-work.sh "file" ------+
    |                                         |
    +--> pwsh -File Summarize-Work.ps1 ... ---+--> comparator
                                              |
                                              +-- same semantic stdout?
                                              +-- same stderr category?
                                              +-- same exit status?
                                              +-- no unexpected file writes?
```

### 17.1. Both Programs Exiting 0 Does Not Mean PASS

If Bash prints `TOTAL=3 TODO=2 DONE=1` while PowerShell prints `TOTAL=4 TODO=2 DONE=2`, both exiting 0 still means **divergent behavior**.

### 17.2. Do Not Compare Terminal-Displayed Text Alone

One side might print errors to stdout while the other prints to stderr; a human looking at the terminal sees nearly the same text, but automation parsing output will behave differently.

### 17.3. Choose Normalization Intentionally

Permitted:

- Trailing newline `LF` vs `CRLF` when the contract is one logical line.
- Different command invocation syntax between Bash and PowerShell.

Not permitted:

- Treating a nonzero status as 0.
- Changing `ERROR[FORMAT]` into `ERROR[IO]`.
- Skipping invalid records.
- Dropping a final line without a newline.
- Trimming IDs when not permitted by the contract.

## 18. Table of Pitfalls When Translating Commands by Shape

| Bash idiom | Common mistranslation | What must be preserved |
| --- | --- | --- |
| `grep pattern file` | `Select-String` and immediately count `.Count`. | Valid lines/records, regex semantics, and output cardinality. |
| `wc -l file` | `Get-Content file \| Measure-Object -Line`. | Does it count a final line missing LF? What do newlines inside fields mean? |
| `for x in ...` | `foreach` everywhere. | Are inputs filenames, strings, or objects? |
| `printf '%s\n'` | `Write-Host`. | Machine-readable stdout without added formatting. |
| `echo "$value"` | `Write-Output $value`. | Expansion, object enumeration, newline semantics. |
| `[ -z "$v" ]` | `if (!$v)`. | Null/empty/whitespace and truthiness differ. |
| `set -e` | `$ErrorActionPreference='Stop'`. | Nonzero native exits vs PowerShell exceptions are not equivalent. |
| `$?` | `$LASTEXITCODE`. | `$?` in Bash is last pipeline status; PowerShell has distinct semantics. |
| `2>&1` | `2>&1` without examining stream types. | Distinguishing stdout/stderr before merging. |
| `"${args[@]}"` | One concatenated argument string. | Argv boundaries, empty args, quotes, and Windows parsers. |
| `./tool` | `tool` in PowerShell. | PowerShell does not search CWD by bare name by default. |
| `$(...)` | `$()` in PowerShell. | Command substitution vs subexpression, object pipeline. |

The examples above do not forbid `Select-String`, `Measure-Object`, or `Write-Output`. They remind us that **similar code shape is not proof of identical behavior**.

## 19. Shell Pipelines Are Bytes/Text; PowerShell Pipelines Are Often Objects

In Bash/POSIX shells, pipelines normally pass **byte streams** between processes:

```bash
printf '%s\n' one two
```

PowerShell has an object-oriented pipeline for cmdlets and specific text/byte conversion rules when interacting with native programs.

### 19.1. Same Input, Different Element Counts

`Get-Content` normally emits line objects; `Get-Content -Raw` emits a single string that may contain newlines. `.Count` on scalars/arrays follows PowerShell enumeration semantics. Thus `($content).Count` is not a general translation of `wc -l`.

### 19.2. Specify the Conversion Layer

If you want a PowerShell tool to return objects to a PowerShell caller, that is a valid API. However, this lab requires a **CLI text contract** parsed by Bash or other tools, so the PowerShell script explicitly formats ASCII text before writing to stdout.

### 19.3. Native Stdout Redirection Changes Across PowerShell Versions

Windows PowerShell 5.1, PowerShell 7, and PowerShell 7.4+ have differences in native byte encoding/redirection. Do not use `>` and conclude that file output bytes match Bash across all engines.

## 20. Data Types and Comparisons: Shell Strings Differ from PowerShell Objects

In Bash:

```bash
value=10
if [[ $value == 10 ]]; then
    printf '%s\n' 'text equals 10'
fi
```

In PowerShell:

```powershell
$value = '10'
if ($value -ceq '10') {
    'text equals 10'
}
```

These examples compare strings. If switching to numeric comparisons, parse explicitly:

- Bash arithmetic has quirks such as leading-`0` numbers being parsed as base 8.
- PowerShell has numeric types and conversion rules.
- Locale, Unicode digits, and overflow can affect input.
- Bash and .NET regexes do not share the exact same default feature set.

In this lab, we only count up from 0 and use deterministic ASCII regex, minimizing parsing differences.

## 21. Quoting: Port the Intent to Preserve Arguments, Not the Quote Characters

Bash:

```bash
file='./tasks work.txt'
bash ./summarize-work.sh "$file"
```

PowerShell:

```powershell
$file = './tasks work.txt'
pwsh -NoProfile -NonInteractive -File ./Summarize-Work.ps1 -InputFile $file
```

Both use **one file-path string** at the boundary. However, quote grammar and expansion differ.

### 21.1. Single Quotes

- Bash single quotes keep most characters literal and cannot embed a literal apostrophe inside the same single-quoted pair.
- PowerShell single-quoted strings use two apostrophes `''` to represent one literal apostrophe.
- CMD does not treat single quotes as equivalent quoting syntax.

### 21.2. Double Quotes

- Bash double quotes still allow variable/command expansion while limiting word splitting/globbing by context.
- PowerShell double quotes allow `$var` and `$()` expansion and use backtick escaping.
- CMD uses `%VAR%`, `!VAR!`, `^`, double-quote rules, and its own parser.

Do not copy `\"` from JSON/Bash into PowerShell or CMD and assume it is safe.

### 21.3. Filenames Starting with `-`

To native tools, a string starting with `-` can be interpreted as an option even when quoted properly. If the CLI supports `--`, use the end-of-options marker per the tool's documentation; otherwise, use a relative/absolute path or an appropriate API. This is **option injection**, distinct from shell injection.

## 22. Paths and Working Directories: Behavior That Needs Separate Testing

A script reading `./tasks work.txt` resolves it against the process's **current working directory**, not necessarily the directory containing the script.

Bash:

```bash
pwd
printf 'script arg0=%s\n' "$0"
```

PowerShell:

```powershell
Get-Location
$PSScriptRoot
$PSCommandPath
```

`$PSScriptRoot` refers to the script directory; `Get-Location` is the current location. The two can differ.

### 22.1. Do Not Secretly `cd` in a Port

If the old Bash script resolved relative inputs from the caller's CWD while the new PowerShell script changes location to `$PSScriptRoot`, the two programs no longer share the same contract. You may want to change the contract to "relative to script directory," but that is an **intentional behavioral change** requiring updated tests.

### 22.2. Windows Paths vs Unix Paths

Windows has drive letters, UNC paths, backslashes, and reparse points; Unix has `/`, symlinks, and different case sensitivity. If both implementations run on the **same Linux host**, many identical paths can be compared; across different OSes, compare **identical fixture contents** at valid paths on each OS rather than requiring identical path bytes.

### 22.3. `Test-Path -Path` and Wildcard Expansion

In PowerShell, `-Path` on some cmdlets has wildcard semantics; when a literal path is needed, prefer `-LiteralPath` if supported by the API. `.NET File.Exists` and `StreamReader` take literal string paths rather than PowerShell wildcard globs.

## 23. Encoding and CRLF: Same Meaning Does Not Guarantee Same Bytes

In the Bash sample, `read` reads lines by LF and the script strips one trailing CR. In PowerShell, `StreamReader.ReadLine()` handles CR, LF, and CRLF according to .NET rules.

### 23.1. Official Lab Scope

Supports ASCII UTF-8 files without BOM using LF or CRLF. Does not claim parity on **CR-only**, BOM, arbitrary binary, or invalid UTF-8 files. The strict PS decoder can explicitly report invalid UTF-8, whereas the Bash line reader operates in a byte/string shell context; if you plan to expand the format, add a byte-validation layer to both sides.

### 23.2. Final Line Without a Newline

Bash needs the `|| [[ -n $row ]]` branch; .NET `ReadLine()` already returns the last line. Both programs must process T06 as a record.

### 23.3. BOM Can Cause Differences

If a file begins with `EF BB BF`, Bash may see those bytes at the start of the first record/comment; a PowerShell/.NET text reader may detect or process BOM depending on constructor/API arguments. Do not include a BOM in fixtures and accidentally claim divergence or parity when the format does not support it yet.

### 23.4. Unicode File Paths Differ from Unicode Content

A file named `Báo cáo việc.txt` can still contain ASCII records. Test paths across both OSes/launchers without immediately extending the text parser to normalization, code pages, or case-folding.

## 24. `exit`, `$?`, `$LASTEXITCODE`, and Pipeline Errors

Bash:

```bash
bash ./summarize-work.sh './tasks work.txt'
status=$?
printf 'status=%s\n' "$status"
```

PowerShell:

```powershell
& pwsh -NoProfile -NonInteractive -File ./Summarize-Work.ps1 `
    -InputFile './tasks work.txt'

$status = $LASTEXITCODE
"status=$status"
```

In Bash, `$?` is the exit status of the command/pipeline just run. In PowerShell, `$LASTEXITCODE` applies to native executables and corresponding invocations; `$?` indicates success of a **PowerShell command/pipeline** with different semantics.

### 24.1. Capture Status Immediately

Running another `printf` or `Write-Output` can overwrite the last-command status. Capture status **immediately after the process under check**, not after a formatting command.

### 24.2. Pipelines Can Mask Exit Codes

In a typical POSIX shell:

```sh
# DO NOT use to test script exit codes:
# bash ./summarize-work.sh missing.txt | cat
```

Default pipeline status is usually the last command's status. Bash `set -o pipefail` changes this behavior, but PowerShell pipeline and native error handling are not identical.

### 24.3. ErrorActionPreference Is Not pipefail

`$ErrorActionPreference='Stop'` governs PowerShell errors under its own rules. It does not automatically turn every nonzero native exit code into a terminating exception across all PowerShell versions. In this lab, scripts **exit explicitly** with specified codes; tests **check `$LASTEXITCODE`** when calling child `pwsh`.

## 25. Component Failures vs Business Failures

The two implementations can fail at different layers:

```text
Launcher: pwsh missing              -> setup failure
PowerShell parser rejects code      -> compile/parse failure
File missing                        -> ERROR[IO], code 3
Line "WAIT|a"                       -> ERROR[FORMAT], code 4
Valid summary                       -> exit 0
```

When a runtime fails to start, do not force that output to match the script's `ERROR[IO]`. Identify **which layer executed**.

### 25.1. Fail-Before-Output

A buggy port might print a partial summary before hitting a format error. The contract forbids this. Also test for **empty stdout on invalid cases**.

### 25.2. Diagnostics Must Not Become Data

If a PowerShell script prints `"processing..."` to stdout before its JSON/text report, CI can misparse it. Route progress diagnostics to stderr or a dedicated logger per policy; never mix them into machine-parsed stdout.

## 26. Additional Areas to Compare: Environment Variables

The main lab needs no secrets and uses no environment variables for business decisions; this keeps input sources clear in the experiment.

When porting a real job involving:

```text
APP_MODE
APP_TOKEN
DATA_DIR
PATH
```

determine:

- Do missing and present-empty differ?
- When do defaults apply?
- Are secrets kept out of logs?
- How do parent/CI pass variables to children?
- Do startup files/profiles alter env?
- Is the variable only in the Bash shell or `export`ed?
- Does PowerShell `$env:APP_MODE` differ from `$APP_MODE`?

### 26.1. POSIX Bash

```bash
if [[ ${APP_MODE+x} ]]; then
    printf '%s\n' 'APP_MODE is set (may be empty)'
fi
```

`export APP_MODE` affects the environment of new children. An unexported shell variable **does not automatically reach** a child `pwsh`.

### 26.2. PowerShell

```powershell
$env:APP_MODE
```

In PowerShell, `$APP_MODE` is a distinct PowerShell variable. `empty`/`null` rules in the environment provider also depend on engine/OS versions. Do not assume POSIX `${VAR+x}` equivalence across all runtimes.

### 26.3. Children Do Not Modify Parents

A PowerShell script launched as a child process can modify its own `$env:APP_MODE` without altering its Bash parent. Conversely, a Bash child script cannot directly modify its PowerShell parent's environment.

## 27. If the Task Calls Another Native Executable

Suppose a new requirement says: after counting, call a trusted tool to upload the report. New contracts are then needed:

1. Executable paths must be verified explicitly, avoiding `PATH` hijacking.
2. Pass arguments as elements, not concatenated into a command string.
3. Empty args and literal quotes must be tested on PowerShell/Windows.
4. CWD, environment, stderr, and timeout must be defined.
5. Nonzero native exit statuses must fail the job per policy.
6. Retries must consider idempotence to avoid duplicate uploads.
7. Never test against production endpoints with lab data.

### 27.1. Bash Array

```bash
args=(--input "$input" --mode test)
# "/trusted/path/tool" "${args[@]}"
```

### 27.2. PowerShell Argument Array

```powershell
$arguments = @('--input', $InputFile, '--mode', 'test')
# & $trustedTool @arguments
```

**Do not assume all `.exe`, `.cmd`, and `.bat` targets receive arguments identically** when PowerShell runs on Windows. PowerShell 7.3+ improved native argument passing; Windows PowerShell 5.1 and CMD parsers differ. Use an argv inspector in a test environment when passing quotes, backslashes, or empty strings.

## 28. Cases That Alter Behavior Even When Output Looks Right

Commonly overlooked divergences:

- Bash has `LC_ALL=C`, while PowerShell regex uses Unicode by default, causing `\d` or case-folding differences.
- Bash `grep -c` counts **matching lines**, whereas PowerShell `.Count` may count **match objects**.
- Bash drops a final line without LF when `read` omits the `||` branch.
- PowerShell `Get-Content`/`Out-File` changes encoding or BOM relative to the original version.
- Bash resolves relative paths from CWD, whereas PowerShell switched to `$PSScriptRoot`.
- PowerShell prints an object with formatted headers instead of a single CLI line.
- Bash tests use `set -e` and pipelines that mask error codes.
- PowerShell `$ErrorActionPreference='Stop'` does not catch native exit codes as assumed.
- Bash omits `-r`, causing backslashes in data to be interpreted.
- PowerShell uses case-insensitive `-match` by default when the spec requires uppercase.
- One version calls `Trim()` on spaces while the other rejects them as invalid.
- One version skips duplicate IDs while the other counts both.

**All such divergences must be adjudicated by the contract and tests**, not by which syntax the author prefers.

## 29. File Reads and I/O Errors: Upgrading for Production

The lab assumes small regular files that do not change while being read. In production, consider:

- Validating/sandboxing user-controlled paths.
- File permissions, symlinks, and reparse points.
- Race risks where files change between `Exists`/`-f` and open.
- Enforcing maximum file size limits.
- Handling mid-stream read errors.
- Encoding strictness.
- Timeouts/resource quotas.
- Avoiding opening special files/devices/pipes when only regular files are intended.
- Preserving inputs unchanged rather than modifying them in place.

### 29.1. Do Not Turn the Lab into a Full File Validator Immediately

The current goal is **observing differences between two languages**. With a clear test scope, you do not need to build a complex binary parser. When requirements change to arbitrary UTF-8/JSON/CSV or large files, update the contract and tests first before modifying implementations.

### 29.2. "Valid Path" Does Not Mean "Trusted Path"

An absolute path can still resolve via symlink to an untrusted target. For privileged tools, verify permissions on the file and every parent directory rather than just calling `Test-Path`.

## 30. When Should You Avoid Line-by-Line Translation?

Some Bash scripts are actually pipelines of Unix tools (`awk`, `sed`, `find`, `xargs`) and GNU coreutils assumptions. PowerShell has its own object pipeline, cmdlets, and APIs; rewriting by behavior can be **simpler and more accurate**.

There are also cases where keeping a single implementation is better:

- Both OSes already share a reliable common runtime.
- The test suite is too large to maintain two versions.
- Input/output contracts require byte processing awkward to express in shells.
- Transactional filesystem operations or strict JSON/CSV parsing are needed.
- Business logic belongs in a library/application rather than shell scripts.

**Porting is not an obligation to duplicate every statement at all costs.** Often the best path is extracting business logic into a standalone program and leaving Bash/PowerShell as thin launchers.

## 31. A Useful Mapping Table for Code Review

| Behavioral question | Bash checks | PowerShell checks |
| --- | --- | --- |
| Is there exactly one path? | `"$#"`, `"$1"`. | Parameter binding / `$args`. |
| Are spaces in paths preserved? | Quote all variable expansions at boundaries. | String argument, `-LiteralPath`, or literal path API. |
| Is the last line read properly? | `read` + EOF branch. | `ReadLine` / `Get-Content` semantics. |
| Is regex a full match? | `^...$` + locale. | `\A...\z`, RegexOptions / case rules. |
| Are blank and whitespace lines distinct? | `-z` vs character-class validation. | Length vs IsNullOrWhiteSpace. |
| Does it print exactly one line? | `printf`. | Console stdout or explicit serializer. |
| Is stderr separated? | `>&2`. | Console.Error / PowerShell error stream policy. |
| Does it exit nonzero? | `exit n`, `$?`. | `exit n`, `$LASTEXITCODE`. |
| Can pipelines mask errors? | Shell pipelines / pipefail. | Native exits / PowerShell preferences. |
| Are file bytes identical? | `od` / byte-aware utilities. | File.ReadAllBytes / Format-Hex by version. |
| Can startup files affect runs? | `.bashrc`, `BASH_ENV` per mode. | `$PROFILE`, `-NoProfile`. |
| Is CWD equivalent? | `pwd`. | `Get-Location`. |
| Could secrets enter logs? | `set -x`, `env`, argument traces. | Verbose/transcript, env/command logging. |

## 32. CI Matrix to Prove Parity on Real Systems

A practical matrix (depending on supported systems):

| Runner | Bash | PowerShell | Fixture bytes |
| --- | --- | --- | --- |
| Ubuntu/Linux | System Bash or pinned Bash | Installed/pinned PowerShell 7+ | Same files from repository. |
| Windows | Git Bash or WSL with explicit runtime | `pwsh.exe` 7+ | Checked-out files verified for encoding/newline. |
| macOS | Bash 3.2 or explicitly specified version | PowerShell 7+ if present | LF/CRLF fixtures per policy. |
| Linux container | `/bin/bash` if included in image | `pwsh` if included in image | Tested inside the exact image. |

### 32.1. Do Not Extrapolate Green Tests from One Machine

If Ubuntu PASSES while Windows has not run, the accurate status is **PASS on Ubuntu; Windows unverified**. Never report "cross-platform complete."

### 32.2. Check Checkout Line Endings

Git `core.autocrlf`, `.gitattributes`, and editor settings can give script or fixture files CRLF on Windows. Unix shebangs like `#!/usr/bin/env bash` require LF when executed directly on Linux.

Invoking `bash script.sh` can bypass shebang interpreter lookup, yet **CRLF inside the script can still break the Bash parser**. Use appropriate repo policies for serious porting.

### 32.3. Do Not Run Privileged Tests on Untrusted PR Code

When CI tests untrusted PRs, do not grant deploy tokens or privileged runners. PATH and tool resolution must be controlled so fake `bash`/`pwsh` binaries from the workspace are not executed.

## 33. Adding Assertions for Stderr and Status

The smoke tests in sections 15–16 are just a start. A full regression suite should verify:

- Exit code equals exact `0/2/3/4`.
- Stdout has exactly 1 line on success, 0 on error.
- Stderr is empty on success.
- Stderr contains the exact error identifier/line on error.
- No partial summary when a row is invalid.
- No files outside fixtures are created or modified.
- No tokens or secret paths appear in logs.
- No hangs or interactive input prompts.

### 33.1. Normalize Newlines, Do Not Strip All Whitespace

If the contract is an ASCII line, you may normalize one trailing `\r\n` or `\n`. **Do not `Trim()` the entire output**, as that hides extra spaces violating the contract.

### 33.2. Do Not Just Grep for "Contains TOTAL"

If output is:

```text
debug: read tasks
TOTAL=3 TODO=2 DONE=1
```

grepping `TOTAL=` does not prove the output contract PASSES. Assert **exact single-line validity**.

## 34. Non-Equivalent Invocation Methods

| Caller | Example | Key concern |
| --- | --- | --- |
| Bash shell | `bash ./summarize-work.sh "./tasks work.txt"` | Bash parser splits/expands arguments. |
| PowerShell shell | `pwsh -File ./Summarize-Work.ps1 -InputFile './tasks work.txt'` | PowerShell named parameter binding. |
| CMD | `pwsh.exe -NoProfile -File ".\Summarize-Work.ps1" -InputFile "tasks work.txt"` | CMD quoting and Windows paths. |
| Scheduler | Action executable + arguments + working directory. | CWD, profile, user, env. |
| SSH remote | Server-shell command string. | Local/remote parser layers. |
| CI step | Runner shell spec. | Shell version, `-e`, PATH, env. |
| Docker exec form | Direct argument array. | No extra shell parser added. |

### 34.1. Avoid Shell Strings When APIs Allow Argv Arrays

In Python/Node/.NET process APIs, passing executable + separate argument list generally reduces shell injection compared to `shell=True`/`sh -c`/`cmd /c` with concatenated strings. However, **if the executable is just a bare name**, PATH lookup risks remain; `shell=False` does not verify binary identity.

### 34.2. CLI Adapters Need Separate Tests

If CI wants to call both implementations through one shared interface, write a wrapper with a clear contract and test **wrapper → script**. Avoid accidentally altering results via two-layer quoting.

## 35. PowerShell Native Invocation Cases on Windows

PowerShell 7.3+ supports improved native argument passing and OS/version-dependent modes such as `$PSNativeCommandArgumentPassing`. Windows PowerShell 5.1 has legacy behavior.

In this lab, `pwsh -File ... -InputFile ...` takes a simple path. When extending to filenames with literal quotes, empty strings, `!`, `%`, trailing backslashes, or `.cmd` wrappers, use an **argv inspector** on the target OS to verify what the child actually receives.

### 35.1. `Start-Process -ArgumentList` Is Not Universal Proof

An argument list passed to the cmdlet can be flattened into a command-line string depending on versions and code paths. Do not assume it preserves every boundary identically to `.NET ProcessStartInfo.ArgumentList`.

### 35.2. PowerShell Does Not Search CWD by Bare Name Like CMD

In PowerShell, running an executable/script in the current directory usually requires `./tool` or `.\tool.exe`; CMD follows different rules. When changing launchers, verify that the **right executable** was selected, not just that a command succeeded.

## 36. Error and Exception Management When Porting

Bash scripts typically check command status:

```bash
if some_command; then
    printf '%s\n' success
else
    status=$?
    printf 'ERROR: command exit=%s\n' "$status" >&2
fi
```

PowerShell cmdlets can emit nonterminating errors, terminating exceptions, or native executables with `$LASTEXITCODE`:

```powershell
try {
    # Invoke a trusted cmdlet/API.
    # Check return values and expected outcomes.
}
catch {
    [Console]::Error.WriteLine('ERROR: operation failed')
    exit 1
}
```

### 36.1. Every Port Needs an Error Table

Create a table:

| Cause | Bash behavior | PowerShell behavior | Shared expectation |
| --- | --- | --- | --- |
| Invalid input | `fail FORMAT 4`. | `Fail-Work FORMAT 4`. | Identical. |
| Missing file | `-f` fails. | File.Exists false. | IO 3. |
| Read permission failure | `-r`/open fails. | .NET IOException/UnauthorizedAccess. | IO 3 within test scope. |
| Unexpected error | May emit shell/native diagnostics. | May throw. | Fail nonzero, investigate; never report success. |

### 36.2. Do Not Catch Everything and `exit 0`

Doing so turns real failures into green jobs. For errors outside the contract, fail with a distinct code and sanitized logs; never pretend every error is "input format."

## 37. When Input Data Is JSON or CSV

This lesson chose a simple `STATUS|ID` format to focus on portability. In production, if data is JSON/CSV:

- Use format-aware parsers rather than splitting lines arbitrarily.
- CSV can contain quoted fields with embedded newlines.
- JSON escaping differs from shell quoting.
- Input bytes and BOM/encoding must be defined.
- Output schema/types/ordering must be tested.
- PowerShell `Import-Csv`/`ConvertFrom-Json` have version-specific behaviors; Bash usually needs a trusted external tool.

When porting a JSON/CSV pipeline, **changing the format parser is an architectural change**, not just swapping `grep` for `Select-String`.

## 38. How to Know Whether a Port Truly Preserves Behavior

A good **behavioral equivalence report** can record:

| Item | Bash | PowerShell | Status |
| --- | --- | --- | --- |
| T05: 3 records | `TOTAL=3 TODO=2 DONE=1` | Same logical line | PASS if executed and compared. |
| T06: no final LF | Accurate counts | Accurate counts | PASS if executed and compared. |
| T07: CRLF | Accurate counts | Accurate counts | PASS if executed and compared. |
| T13: `TODO|a|b` | FORMAT 4 | FORMAT 4 | PASS if executed and compared. |
| T17: missing path | USAGE 2 | USAGE 2 | PASS if executed and compared. |
| Unicode path | Executed or N/A | Executed or N/A | Per actual environment. |
| Unsupported bytes | Out of contract | Out of contract | N/A, do not mark PASS. |

**Important:** the table above is a **report template**. Mark PASS only after obtaining logs/statuses from real test runs, never from reading code and predicting.

## 39. Review Workflow for a Porting Change

```mermaid
flowchart TD
    A["Read existing Bash behavior"] --> B["Write input/output/error contract"]
    B --> C["Select fixtures and edge cases"]
    C --> D["Bash baseline passes tests"]
    D --> E["Write PowerShell version per contract"]
    E --> F["Run both runtimes on same fixtures"]
    F --> G{"Status, output, side effects match?"}
    G -->|"No"| H["Classify: parser, argv, I/O, env, launcher"]
    H --> E
    G -->|"Yes"| I["CI matrix and regression"]
```

### 39.1. Do Not Treat "Old Bash Is Always Right" as Absolute

If the Bash version has a bug (dropping the final line, swallowing pipeline errors), the porting goal may be to **fix the contract** rather than preserve the bug. However, that decision needs an owner, clear documentation, and updated regression tests.

### 39.2. Use Golden Tests for Small Outputs

Store expected stdout/stderr/exit in fixtures or a test framework. Golden files ease change review, provided normalization/encoding are specified before byte comparisons.

## 40. Extension Lab: Changing the Contract with `WARN` or `SKIP`

Imagine business requirements add a `BLOCKED` status:

```text
BLOCKED|delta-4
```

Before editing code:

1. Decide whether `TOTAL` includes BLOCKED.
2. Should the output schema add `BLOCKED=n` or stay unchanged?
3. Will downstream consumers parsing `TOTAL TODO DONE` break?
4. Is `BLOCKED` case-sensitive?
5. Do old rows keep their prior results?
6. Should both versions be updated in the same PR with the test matrix?
7. Can a single shared implementation replace maintaining two?

This practices **contract-first change**, not just adding another `case`/`switch` branch.

## 41. Extension Lab: Machine-Readable JSON Output

If JSON output is requested:

```json
{"total":3,"todo":2,"done":1}
```

- PowerShell has `ConvertTo-Json`, though ordering/formatting/version differences need specifying.
- Bash lacks a built-in JSON serializer; safe output with arbitrary strings requires a dedicated library/tool rather than ad-hoc string concatenation.
- Keys, types (numbers vs strings), UTF-8 encoding, and newline policies must be decided.
- Compare JSON by **parsed data structure** when key order is not contractual, not just raw text.

For three non-negative numbers, the lab's text output is intentionally simpler; JSON is an **intentional protocol change**.

## 42. Extension Lab: Supporting UTF-8 Unicode IDs

If you want:

```text
TODO|Báo-cáo
```

you must further define:

1. Unicode normalization (NFC/NFD?).
2. Which characters are accepted in IDs.
3. Case sensitivity / case folding.
4. Whether Bash's regex engine supports this accurately across locales/OSes.
5. PowerShell/.NET regex `\w`, Unicode categories, and normalization.
6. Strict UTF-8 decoding on both sides.
7. Output/log encoding and terminal handling.
8. Whether filenames can contain CR/LF or hidden characters.

A better design is **extracting the Unicode parser into a shared library** or using a schema-backed data format rather than loosely relaxing regexes in both shells.

## 43. Extension Lab: Idempotence Requirements When Writing Reports

The current version writes no files, so duplicate-write issues do not arise. If adding `--output report.txt`, determine:

- Overwrite or append?
- Should directories be created?
- If a format error occurs mid-file, is partial output left behind?
- Write via temporary file followed by atomic replace?
- Symlinks/races/permissions?
- What are output encoding and newlines?
- Is the file hash stable across two runs?
- Do Windows and Unix file locking/rename semantics differ?

**Matching text output is insufficient for parity once side effects exist.** Filesystem state before and after must be tested.

## 44. Troubleshooting Scenario A: Bash Correct, PowerShell Overcounts

**Symptom:** input has three records; Bash reports TOTAL=3, PowerShell reports TOTAL=4.

Hypotheses:

- The PowerShell version counted comments.
- `Get-Content` returned a trailing empty element handled differently.
- PowerShell regex accepted different casing/whitespace.
- The actual file PowerShell read **does not match the bytes** Bash read.
- Different CWDs caused the two programs to open two different files with the same name.

Runbook: check exact paths and byte hashes, logical line counts, record filters, and parser output on mock data, then fix the exact layer.

## 45. Troubleshooting Scenario B: Windows Fails Only on Paths with Spaces

A job invokes:

```text
C:\Work Files\tasks work.txt
```

Bash runs inside WSL while PowerShell runs on Windows. The two environments have **different path namespaces**; you cannot simply quote a Windows path and expect WSL Bash to open it.

Check:

- Which shell is parsing?
- Does the path belong to the Windows or Linux filesystem?
- Is there conversion/mount mapping?
- Is it one argument or split?
- Are the actual file bytes at each location identical?
- Can fixtures be placed on an intentionally shared filesystem/mount accessible to both?

Quoting only preserves argument boundaries; **it does not translate paths between two OSes**.

## 46. Troubleshooting Scenario C: Green Job Despite Script Failure

A pipeline:

```sh
# Error-masking pattern:
# bash ./summarize-work.sh missing.txt | cat
```

Checking only the pipeline's final status in a shell without pipefail lets the succeeding last command mask the Bash script's exit 3.

In PowerShell, a native command exit 3 does not necessarily raise an exception the way a terminating cmdlet error does. Capture `$LASTEXITCODE` before another pipeline or formatter alters context.

Shift from "globally enabling a flag everywhere" to **placing assertions at exact process boundaries**.

## 47. Troubleshooting Scenario D: BOM/CRLF Breaks Bash

A Windows checkout saves a `.sh` script with CRLF or a UTF-8 BOM. When executed directly via shebang on Linux, it can fail with `bad interpreter` or complain about `bash\r`.

This is a **source file bytes / interpreter lookup** failure, not TODO counting logic. Inspect `#!` in the first two bytes, script CRLF, executable bits, and interpreter path; do not fix with `chmod -R 777`.

By contrast, CRLF worklist *fixtures* **are supported** by the lesson contract: distinguish **script line endings** from **data line endings**.

## 48. Troubleshooting Scenario E: PowerShell Logs Extra Object Formatting

An author changes output to:

```powershell
[pscustomobject]@{
    Total = $total
    Todo  = $todo
    Done  = $doneCount
}
```

Interactively, the screen may display a table; inside another PowerShell pipeline, the output is an object. That is a good API for PowerShell-native consumers, but **no longer meets the `TOTAL=...` stdout text contract** when called from a CLI wrapper expecting one parsed line.

Add an explicit serialization adapter, or change the contract so consumers understand JSON/objects. Never claim equivalence merely because the three numbers match.

## 49. Checklist Before Concluding a Port Is Complete

- [ ] Is there a **behavioral** specification rather than just a corresponding command list?
- [ ] Are input format, encoding, newlines, and support limits documented?
- [ ] Are actual shell/engine versions identified?
- [ ] Are path/argument boundaries preserved for filenames with spaces?
- [ ] Are relative paths tested under the same CWD policy?
- [ ] Are case/regex and whitespace handled per contract?
- [ ] Is a final line without LF processed?
- [ ] Are both CRLF and LF tested?
- [ ] Are malformed records rejected rather than silently skipped?
- [ ] Are duplicates tested under defined rules?
- [ ] Is stdout verified to be **exactly one line**?
- [ ] Is stderr verified empty on success?
- [ ] Is stdout verified empty on error?
- [ ] Are error identifiers and exit codes stable?
- [ ] Is the exit code captured immediately after the process?
- [ ] Do pipelines avoid masking errors?
- [ ] Are profiles/startup files and inherited environments checked?
- [ ] Are executable paths and PATH trust verified?
- [ ] Are target Bash 3.2+ and PowerShell 7+ tested?
- [ ] Is Windows PowerShell 5.1 distinguished from PowerShell 7?
- [ ] Tested on real OS/runners rather than just reading code?
- [ ] Avoided printing secrets or dumping environments?
- [ ] Clearly documented unsupported inputs rather than marking PASS?
- [ ] Prepared regression tests and a parity report template?
- [ ] If side effects exist, tested before/after state and idempotence?

## 50. Hands-on Exercises A–Z

### Exercise A — Write a Shell-Independent Contract

Without looking at source code, write the contract for Worklist summary: valid inputs, success output, 3 error categories, exit codes, and side effects. Explicitly separate what is **behavior** from what is merely an implementation detail.

### Exercise B — Read Sample Data

Given lines `TODO|a`, `DONE|b`, `TODO|c`, comments, and blank lines, predict the three counters. If you reorder valid lines, does the summary change?

### Exercise C — Final Line Missing Newline

Use a fixture containing only `TODO|last` with no trailing LF. Why might a simple Bash `while read` loop drop that record? Does `.NET ReadLine()` behave differently?

### Exercise D — CRLF Files

Create identical record contents in LF and CRLF. Identify the step where Bash removes `\r` and PowerShell `ReadLine` behavior. Use hex inspection to verify bytes instead of relying on an editor.

### Exercise E — File with Unicode in Its Name

Name a file `Báo cáo việc.txt` while keeping ASCII record content. Separate path-quoting risks, filesystem support, and content text encoding.

### Exercise F — Spaces in Paths

In Bash, remove quotes around `"$input"` at the file redirection site. What can happen? In PowerShell, why is passing `$InputFile` to a `.NET API` not equivalent to interpolating into `Invoke-Expression`?

### Exercise G — Case-Sensitive Regex

Why must `todo|a` fail? How do Bash regex under `LC_ALL=C` and .NET `Regex.Match` handle case? If PowerShell uses ordinary `-match`, what operator/flag must be considered?

### Exercise H — Record with a Second Pipe

Should `TODO|a|b` be split to take the first two fields and discard the third? Per contract, what is the expected outcome?

### Exercise I — Spaces-Only Line

How does `"   "` differ from a blank line? If an implementation calls `Trim()`, in which cases does behavior diverge?

### Exercise J — Duplicate IDs

`TODO|a` appears twice. Per contract, by how much must the summary increase? If business rules later require unique IDs, how must the spec and tests be updated?

### Exercise K — Error Message and Line Number

A file has 2 valid lines and line 3 is `WAIT|x`. State the exact stderr category, exit code, and why stdout must be empty.

### Exercise L — Missing vs Empty Path

One invocation passes no path; another passes an empty string. Does the contract differ between these two cases? How must Bash and PowerShell usage reporting remain consistent?

### Exercise M — Nonexistent File

Explain the difference between **the script launcher failing to find `pwsh`** and **the script running when the input file does not exist**. Which case belongs to this lesson's IO 3?

### Exercise N — Directory Instead of File

Run with a path pointing to a directory in the sandbox. Why are `[IO.File]::Exists` and `[[ -f ]]` used to catch the wrong input type? What are the permission/race limitations?

### Exercise O — Bash `set -e`

In a test copy, replace `((total += 1))` with `((total++))` and enable `set -e`. Why can the result change even though the arithmetic increment is logically correct?

### Exercise P — PowerShell Nonterminating vs Terminating Errors

Explain why `$ErrorActionPreference='Stop'` is not fully equivalent to `set -e` for native processes. When is the right moment to check `$LASTEXITCODE`?

### Exercise Q — Stdout vs Stderr

A port uses `Write-Host` for the summary and `Write-Error` for failures. What stream/output behaviors by version and consumer must be verified before claiming parity?

### Exercise R — File Encoding

A worklist file contains a UTF-8 BOM. Per the lesson contract, what is its support status? Why should you not assume both versions treat it identically when parsers/readers differ?

### Exercise S — Unicode Regex

If IDs change to Unicode, why must regexes, normalization, case-folding, decoders, and filesystems all be re-examined? Propose a minimal test matrix.

### Exercise T — PowerShell Output Cardinality

If replacing `.NET StreamReader` with `Get-Content` and calling `.Count`, what must be checked for an empty file, a one-line file, and a final line without a newline?

### Exercise U — CLI Argument Boundaries

Suppose `--mode test` needs to be added. Compare Bash arrays and PowerShell argument arrays, contrasting them with a concatenated command string containing raw input.

### Exercise V — Cross-OS Paths

Windows PowerShell receives `C:\Work\tasks.txt`; WSL Bash cannot open that path with the same syntax. Is this a quoting, encoding, or path-namespace issue? Outline a shared-fixture strategy.

### Exercise W — CI Matrix

Design a Linux/Windows/macOS matrix covering supported shells. When PowerShell is missing on a runner, may you report parity PASS for that runner?

### Exercise X — Partial Output

An implementation prints `TOTAL=...` before finishing parsing and then hits an invalid row. Why does this violate the contract even if the final exit code is 4?

### Exercise Y — Native Children and Secrets

If extending the task with an upload executable, design an argv/environment allowlist, PATH trust verification, exit code checks, timeouts, and keeping real secrets out of tests.

### Exercise Z — Capstone Project

Design a pull request porting a Bash job to PowerShell:

1. Read existing behavior and write a contract.
2. Specify input bytes/encoding/newlines, fields, and validator.
3. Save a valid fixture with spaces in its filename.
4. Add invalid fixtures for status, ID, blank lines, and second pipes.
5. Add LF/CRLF/no-final-LF cases.
6. Write the Bash baseline matching the exit/stderr contract.
7. Write the PowerShell 7+ implementation with an equivalent parser/reader.
8. Capture stdout, stderr, and exit codes independently.
9. Compare logical lines without unwarranted content trimming.
10. Verify fail-before-output and no side effects.
11. Run CI across the supported OS/shell matrix.
12. Document unsupported Unicode/binary cases explicitly.
13. Perform a security review: PATH, profiles, args, secrets.
14. Deliver an evidence-backed PASS/FAIL/N/A parity report.

**PASS criterion:** both implementations return identical **business results and error classifications** across all contracted fixtures; permitted variations (such as OS trailing newlines) are normalized **intentionally**; any case not run on a target platform must be marked **unverified**, never self-certified as successful.

## 51. Hands-on Results Report Template

| Item | Content to record |
| --- | --- |
| OS and shells | Linux/Bash version, PowerShell 7 version; or verified Windows runner. |
| Fixtures | List of filenames and hashes/encodings where needed. |
| Contract | `STATUS|ID` format, stdout line, error categories and codes. |
| Bash invocation | Exact executable + arguments. |
| PowerShell invocation | Exact executable + arguments, with `-NoProfile`. |
| Normalization | Permits CRLF/LF on **trailing output newline**, no data trimming. |
| Results | PASS/FAIL/N/A per test case. |
| Unsupported cases | BOM, binary, CR-only, or untested versions. |
| Side effects | No files created/modified outside fixtures; redacted logs. |
| Remaining risks | Permissions/races, module/loader paths, and production environments. |

### 51.1. Distinguishing Predictions from Measurements

Write: "Code inspection shows both versions **are designed** to return code 4 on malformed rows; T10–T16 must be run to verify each runtime."

Only after executing tests write: "T10–T16 **PASSED** on runner X, with inspected logs." Never report unexecuted test runs as observed results.

## 52. Summary: Thinking in "Contract Equivalence"

When porting work from Bash to PowerShell, the deadliest mistake is implicitly assuming "similar-looking syntax" means "equivalent behavior." Bash processes expansions and byte streams under shell rules; PowerShell has objects, .NET APIs, and its own handling of native processes/streams. Both have strengths, yet both can only be judged fairly when **measured against one shared contract**.

The sample task precisely defined inputs, format, outputs, errors, exit codes, and boundaries; implemented both runtimes; provided fixtures, negative tests, smoke tests, and parity assertions; and called out what still requires verification on real OSes, real versions, and real file encodings.

**Target outcome:** learners can write a Bash script and a PowerShell script performing **the exact same task by behavior**, independent of statement-by-statement translation; control paths with spaces, record parsing, LF/CRLF, stdout/stderr, exit codes, environments, and process boundaries; detect divergences caused by parsers, pipelines, versions, and launchers; and design transparent, low-side-effect regression suites safe for CI.
