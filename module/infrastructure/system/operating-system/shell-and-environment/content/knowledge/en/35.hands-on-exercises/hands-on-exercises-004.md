# Designing Argument Vectors Containing Whitespace or Empty Strings

## 1. The problem: a single space can change the argument count

Suppose a program accepts report details:

```text
--name     "Ada Lovelace"
--note     ""
--output   "reports/Quarter 1/final report.csv"
--label    "finance & operations"
```

The caller wants to pass:

- The report name as **one value containing a space**.
- The note as **an argument that is present with an empty value**.
- The output path as **a single argument**, despite containing multiple spaces.
- The label containing `&` as **data**, not command-chaining syntax.

If a script author concatenates everything into one command string, the shell or the target program's parser may split boundaries incorrectly. A common pitfall is:

```sh
# DO NOT DO THIS: collapses into a single command string.
# command="report-tool --name $name --note $note --output $output"
# sh -c "$command"
```

The core question is not “how many quotes are there,” but **how many arguments the target program actually receives and what each argument contains**.

This lesson belongs to the **Hands-On Exercises** chapter of module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. The module covers mastering shells, paths, quoting, environment variables, I/O streams, pipelines, exit codes, processes, `PATH`, and differences between Bash and PowerShell. Here, we practice designing, passing, and verifying **argument vectors** with whitespace, empty strings, and special characters.

### 1.1. Hands-on objectives

After this lesson, you can:

- Represent a program invocation as **executable + argument list**.
- Distinguish a **command string** from **argv elements**.
- Construct an argument containing spaces, tabs, newlines, or Unicode without increasing the element count.
- Pass an **empty string as a real argument**, without letting it vanish.
- Understand that shell quotes are stripped during parsing, while quote characters remain data if passed through a process API.
- Use Bash arrays and POSIX `"$@"` to preserve argument boundaries.
- Use PowerShell arrays/splatting and .NET `ProcessStartInfo.ArgumentList`, and recognize Windows native argument parsing differences.
- Use Python `subprocess`, Node.js `spawn`, Go `exec.Command`, and Java `ProcessBuilder`.
- Write a program that records `argv` to verify **count, order, length, and content** of each argument.
- Distinguish quoting bugs from option injection, CLI parser contracts, encoding, and OS limits.

### 1.2. Hands-on deliverables

By the end, you will have a small test suite:

```text
argv-lab/
  argv_dump.py       # program to observe argv
  test_cases.py      # test suite with whitespace/empty
  run-bash.sh        # invocation from Bash
  run-powershell.ps1 # invocation from PowerShell
```

Filenames only illustrate the layout. You may create these files inside a dedicated exercise directory; do not write into project folders or production data without intentionally choosing a location.

## 2. Understanding the argument vector accurately

### 2.1. A process receives an executable and multiple arguments

On Unix/POSIX systems, a process is typically launched with an argument array. The first element is usually the name/path used as `argv[0]`; subsequent elements are the data received by the program.

Example of the **desired vector**:

```text
argv[0] = "report-tool"
argv[1] = "--name"
argv[2] = "Ada Lovelace"
argv[3] = "--note"
argv[4] = ""
argv[5] = "--output"
argv[6] = "reports/Quarter 1/final report.csv"
argv[7] = "--label"
argv[8] = "finance & operations"
```

There are **9 elements** here. The empty string at `argv[4]` is still an element; it is not “no argument.”

### 2.2. A command string is not an argument vector

A string:

```text
report-tool --name Ada Lovelace --note  --output reports/Quarter 1/final report.csv
```

does not contain enough information to tell:

- Are `Ada` and `Lovelace` one or two arguments?
- Does `--note` have an empty argument or no argument?
- Do `Quarter`, `1/final`, and `report.csv` belong to one path or multiple tokens?

If you hand that string to a shell, the shell applies **its own language rules** to parse it. If you pass via a list-based process API, the caller already preserves each argument boundary.

### 2.3. Quotes are shell syntax, not characters in argv by default

In a POSIX shell:

```sh
tool "Ada Lovelace" ""
```

The shell strips the double quotes used to group tokens. The program receives:

```text
argv[1] = "Ada Lovelace"
argv[2] = ""
```

Conversely, if a process API is called with a string containing two `"` characters, those become **literal characters inside the argument**. Do not add shell-style quotes to values already passed via a list.

### 2.4. Where are the spaces?

These three values differ:

```text
"Ada Lovelace"   # one value, with an internal space
" Ada"           # one value, with a leading space
"Ada "           # one value, with a trailing space
```

Do not trim data before passing unless the **business contract** requires it. Trimming can alter filenames, user content, or meaningful strings.

### 2.5. An empty argument differs from an absent argument

Compare:

```text
argv = ["--note", ""]
argv = ["--note"]
```

The first vector has two elements: the option and **an empty value**. The second has only one element: the option with no accompanying value. A CLI parser can handle the two cases differently.

An empty argument may be required to:

- Express “clear the note.”
- Provide a field that is present with no content.
- Supply an empty value in parser tests.
- Pass a mandatory positional parameter that allows empty.

Do not turn empty into `null`, drop the element from the array, or omit the token from `argv` when the contract requires **an empty string**.

### 2.6. General constraints

- A **NUL byte** cannot appear inside a process argument in the Unix `argv` model; many APIs reject values containing NUL.
- Newlines and tabs can be valid data inside a Unix argument, yet easily break line-oriented logs.
- Windows passes a command line as a single UTF-16 string; the target program parses that string by its own rules. Not all native parsers interpret it identically.
- Operating systems limit total command-line/argument size; large payloads should use stdin, files, or dedicated protocols.
- Correct `argv` boundaries **do not automatically protect** against option injection, path traversal, or sub-parsers in the target program.

## 3. Preparing a deliberate test dataset

### 3.1. Table of test values

| Test label | Data value | What it tests |
| --- | --- | --- |
| SIMPLE | `report` | Ordinary argument |
| SPACE | `Ada Lovelace` | Internal whitespace |
| EMPTY | Empty string `""` | Preserving a zero-length element |
| LEADING | ` Ada` | Leading whitespace |
| TRAILING | `Ada ` | Trailing whitespace |
| MULTI_SPACE | `A  B` | Two consecutive spaces |
| TAB | `A<TAB>B` | Tab inside one argument |
| NEWLINE | `A<LF>B` | Newline inside one argument |
| QUOTE | `say "hello"` | Quote characters as data |
| APOSTROPHE | `owner's report` | Apostrophe |
| SHELL_META | `A & B; C` | Shell-significant characters |
| DOLLAR | `$(demo) $HOME` | Dollar signs and parentheses |
| BACKSLASH | `folder\name` | Backslash inside data |
| UNICODE | `Báo cáo quý I` | Unicode/Vietnamese |
| DASH | `-draft` | Value starting with a hyphen |

The notations `<TAB>` and `<LF>` in the table are **descriptive markers**, not literal strings containing angle brackets.

### 3.2. Target vector for the exercise

We use the following vector in the examples:

```text
[
  "--name", "Ada Lovelace",
  "--note", "",
  "--output", "reports/Quarter 1/final report.csv",
  "--label", "finance & operations",
  "--literal", "$(demo); $HOME",
  "--unicode", "Báo cáo quý I"
]
```

There are **12 arguments after the executable name**. A proper test recorder must verify exactly 12 elements, in the exact order, with the exact contents of each element, including the empty element at index 3 when zero-indexing the vector excluding `argv[0]`.

### 3.3. Do not build tests by blind copy/paste

When writing tests, determine:

1. Which shell is reading the statement?
2. Which quotes are shell syntax and which quotes are data?
3. Is there a second shell or `eval`/`sh -c`/`Invoke-Expression` downstream?
4. How many argument elements are actually passed?
5. What option parser or sub-parser does the target program have?

If you do not know the answers, use the **argument recorder** in the next section instead of guessing based on whether the command line “looks right.”

## 4. Building an argument recorder to see real boundaries

Never rely on “the command line looks right” as proof. We need a small program that prints the **structure of each argument**.

### 4.1. Creating `argv_dump.py`

```python
import json
import sys

arguments = sys.argv[1:]
report = {
    "argc": len(arguments),
    "arguments": [
        {
            "index": index,
            "repr": repr(value),
            "length": len(value),
            "value": value,
        }
        for index, value in enumerate(arguments)
    ],
}

print(json.dumps(report, ensure_ascii=False, indent=2))
```

The program drops `sys.argv[0]` because that is the recorder script's own name/path. Elements are re-indexed from 0 to make comparing against the **intended caller argument vector** straightforward.

Example:

```sh
python3 argv_dump.py --name "Ada Lovelace" --note ""
```

meaningful output section:

```json
{
  "argc": 4,
  "arguments": [
    {"index": 0, "repr": "'--name'", "length": 6, "value": "--name"},
    {"index": 1, "repr": "'Ada Lovelace'", "length": 12, "value": "Ada Lovelace"},
    {"index": 2, "repr": "'--note'", "length": 6, "value": "--note"},
    {"index": 3, "repr": "''", "length": 0, "value": ""}
  ]
}
```

Key checks: `argc` equals 4, and the final argument has `length = 0` and `repr = "''"`. That is **a genuine empty argument**.

### 4.2. Why include index, repr, and length?

- **Index** confirms order and position.
- **Repr** makes leading/trailing whitespace, newlines, and empty strings obvious.
- **Length** distinguishes an empty string from a string of spaces.
- **Value** enables comparing Unicode/path payloads in tests using dummy data.

Do not use this recorder to print credentials or sensitive user data in production. This is a **practice tool for demo data**.

### 4.3. Checking the expected vector in Python

```python
expected = [
    "--name",
    "Ada Lovelace",
    "--note",
    "",
    "--output",
    "reports/Quarter 1/final report.csv",
    "--label",
    "finance & operations",
    "--literal",
    "$(demo); $HOME",
    "--unicode",
    "Báo cáo quý I",
]

assert len(expected) == 12
assert expected[3] == ""
assert expected[1] == "Ada Lovelace"
assert expected[5] == "reports/Quarter 1/final report.csv"
```

This is the **reference dataset** for comparison. Do not add quotes inside strings like `"Ada Lovelace"`: the vector element holds `Ada Lovelace`, not the source-code delimiters.

### 4.4. A good test recorder does not alter inputs

The recorder simply observes `sys.argv`. It must not:

- Trim whitespace.
- Drop empty elements.
- Split an argument on spaces.
- Re-decode/re-encode unnecessarily.
- Normalize paths before recording.
- Parse options and store only the parsed result.

If the recorder normalizes inputs, you can no longer tell **what the caller actually passed**.

## 5. Practicing with POSIX shell

### 5.1. Quoting a value with spaces

```sh
name='Ada Lovelace'
python3 argv_dump.py --name "$name"
```

In shell source, double quotes protect the expansion from word splitting and pathname expansion. The recorder receives **one argument** `Ada Lovelace`.

### 5.2. Passing an empty argument

```sh
python3 argv_dump.py --note ""
```

`""` is a word that is present with zero-length value. The program receives two arguments: `--note` and an empty string.

Conversely:

```sh
python3 argv_dump.py --note
```

passes only one argument `--note`. Those are two distinct vectors.

### 5.3. Data containing quotes, apostrophes, or shell characters

```sh
python3 argv_dump.py \
    --quote 'say "hello"' \
    --apostrophe "owner's report" \
    --meta 'finance & operations; $(demo)'
```

- Outer single quotes preserve characters inside literally, subject to POSIX shell closing/opening quote rules.
- Outer double quotes allow certain expansions such as `$VAR` and `$(...)`.
- Quote marks used as syntax **do not appear** in the argument when serving solely as shell quoting.

Here `$(demo)` sits inside single-quoted text, so the host shell does not execute it. The recorder receives the literal string only.

### 5.4. Variables containing spaces must be quoted where used

```sh
output='reports/Quarter 1/final report.csv'

# GOOD:
python3 argv_dump.py --output "$output"

# DO NOT DO THIS:
# python3 argv_dump.py --output $output
```

Leaving a variable unquoted allows **word splitting** and pathname expansion. The outcome is typically multiple arguments instead of a single path.

### 5.5. Empty string in a variable stays an argument when quoted

```sh
note=''
python3 argv_dump.py --note "$note"
```

`"$note"` produces one empty argument. Writing unquoted `$note` expands to zero words when empty; the argument can vanish altogether.

This is one of the strongest reasons always to quote variables in the shell.

### 5.6. Building multiple arguments with positional parameters

POSIX shell lacks arrays like Bash, but can use **positional parameters**:

```sh
set --
set -- "$@" --name "Ada Lovelace"
set -- "$@" --note ""
set -- "$@" --output "reports/Quarter 1/final report.csv"

python3 argv_dump.py "$@"
```

`set --` replaces the current shell/subshell's positional parameter list. `"$@"` preserves **every positional parameter as a separate argument**, including empty elements and values with spaces.

Do not replace with `"$*"` or unquoted `$@`. Both can destroy argument boundaries.

### 5.7. Forwarding all arguments received from the caller

A POSIX wrapper:

```sh
#!/bin/sh
exec python3 /absolute/path/to/argv_dump.py "$@"
```

If the caller runs:

```sh
/bin/sh ./forward.sh --name "Ada Lovelace" --note ""
```

the wrapper forwards the exact elements received to the recorder. `exec` replaces the shell process with the Python process in typical usage; it does not construct a new shell command string.

### 5.8. Inspecting each element inside the shell itself

```sh
show_args() {
    index=0
    for arg do
        length=$(printf '%s' "$arg" | wc -c | tr -d '[:space:]')
        printf 'arg[%s]: bytes=%s value=<%s>\n' \
            "$index" "$length" "$arg"
        index=$((index + 1))
    done
}

show_args --name "Ada Lovelace" --note ""
```

This example uses `wc -c` to count **bytes**, not Unicode code points. With newlines inside an argument, line-based output becomes hard to read; the JSON recorder from section 4 is better suited.

Do not use this display helper on sensitive data. Testing argument boundaries does not require printing credentials.

### 5.9. Command substitution and newline pitfall

Command substitution:

```sh
value=$(printf 'A\n\n')
```

typically strips trailing newlines from output. When you need to pass an **exact** string with trailing newlines, command substitution alters the payload. Construct the value in a language with an explicit string API or read from a file/stream with a proper protocol.

Do not use `echo` to construct exact test fixtures: `-n`, backslash escapes, and newline handling vary. Use `printf` or byte fixtures.

### 5.10. POSIX shell has no arrays — do not fake arrays with strings

A common mistake:

```sh
# DO NOT DO THIS:
# args="--name Ada Lovelace --note "
# python3 argv_dump.py $args
```

A string `args` stores no metadata about each argument's boundary. When a list is needed, use positional parameters `"$@"` or write the launcher in Python/Node/PowerShell with real arrays.

## 6. Bash arrays: a convenient way to design argument vectors

Bash provides indexed arrays, well-suited for building an argument list before invoking an executable.

### 6.1. Building an array containing whitespace and empty strings

```bash
#!/usr/bin/env bash

name='Ada Lovelace'
note=''
output='reports/Quarter 1/final report.csv'
label='finance & operations'

args=(
    --name "$name"
    --note "$note"
    --output "$output"
    --label "$label"
)

python3 argv_dump.py "${args[@]}"
```

`"${args[@]}"` expands **each array element into a separate argument**. Empty elements are retained; elements containing spaces are not split.

### 6.2. Do not drop quotes around array expansion

Compare:

```bash
# CORRECT:
python3 argv_dump.py "${args[@]}"

# DO NOT DO THIS:
# python3 argv_dump.py ${args[@]}
```

Unquoted expansion subjects each element to word splitting and pathname expansion. That can increase argument counts, alter contents, or expand wildcards against files in the CWD.

### 6.3. `"${args[*]}"` differs from `"${args[@]}"`

```bash
args=(--name "Ada Lovelace" --note "")

python3 argv_dump.py "${args[@]}"
```

Inside double quotes:

- `"${args[@]}"` produces **one word per element**.
- `"${args[*]}"` joins all elements into **a single word**, separated by the first character of `IFS`.

When invoking an executable expecting multiple arguments, use `"${args[@]}"`.

### 6.4. Counting and verifying empty elements

```bash
args=(--name "Ada Lovelace" --note "")

printf 'argc=%s\n' "${#args[@]}"
printf 'note_length=%s\n' "${#args[3]}"
```

Expected result:

```text
argc=4
note_length=0
```

Count elements with `${#args[@]}`; check string length at an index with `${#args[3]}`. Never conclude an empty element is absent merely because printing it shows no visible characters.

### 6.5. Appending elements incrementally

```bash
args=()
args+=(--name)
args+=("Ada Lovelace")
args+=(--note)
args+=("")
args+=(--output)
args+=("reports/Quarter 1/final report.csv")

python3 argv_dump.py "${args[@]}"
```

`args+=(value)` appends one element to the array. When the value comes from an expansion, quote it to preserve boundaries:

```bash
args+=("$user_supplied_value")
```

### 6.6. Forwarding arguments through a Bash function

```bash
run_recorder() {
    python3 argv_dump.py "$@"
}

run_recorder --name "Ada Lovelace" --note ""
```

Inside a function, `"$@"` represents the function's positional parameters. This preserves empty strings and whitespace, provided the caller passed them properly.

### 6.7. Bash arrays are not POSIX `sh` syntax

```bash
args=(--name "Ada Lovelace")
```

does not run in every `/bin/sh`. On some systems, `/bin/sh` points to `dash` or a minimal shell lacking arrays. If a script must run under POSIX `sh`, use positional parameters `set -- ...` and `"$@"` as in section 5.

### 6.8. Do not flatten into a string and run `eval`

```bash
# DO NOT DO THIS:
# command="python3 argv_dump.py ${args[*]}"
# eval "$command"
```

The array already preserves argument boundaries; flattening it into a command string and calling `eval` both discards structural boundaries and introduces another parsing pass. Invoke directly:

```bash
python3 argv_dump.py "${args[@]}"
```

## 7. Designing the complete test vector in Bash

### 7.1. Producing exactly 12 arguments after the recorder

```bash
#!/usr/bin/env bash
set -euo pipefail

args=(
    --name "Ada Lovelace"
    --note ""
    --output "reports/Quarter 1/final report.csv"
    --label "finance & operations"
    --literal '$(demo); $HOME'
    --unicode "Báo cáo quý I"
)

python3 argv_dump.py "${args[@]}"
```

Each option/value is a separate element. Total **12 elements** in the array. `--note` is followed by an empty element.

### 7.2. Assertions in Bash

```bash
args=(
    --name "Ada Lovelace"
    --note ""
    --output "reports/Quarter 1/final report.csv"
)

[[ "${#args[@]}" -eq 6 ]]
[[ "${args[1]}" == "Ada Lovelace" ]]
[[ "${args[3]}" == "" ]]
[[ "${#args[3]}" -eq 0 ]]
```

Assertions check **count and position**, not just printed appearance. If an element is dropped, subsequent indices shift.

### 7.3. Do not confuse array indexing with option parsing

An array can be passed flawlessly and still be rejected by the target program:

```bash
args=(--note "")
python3 argv_dump.py "${args[@]}"
```

The recorder receives the exact vector, yet a real CLI might require `--note=value` or disallow empty values. **That is a CLI parser contract**, no longer a shell splitting error.

## 8. PowerShell: arrays, splatting, and native processes

PowerShell provides arrays and splatting, yet when calling **native executables**, pay attention to how the PowerShell version serializes arguments down to Windows/Linux processes.

### 8.1. Building an array preserving empty strings

```powershell
$cliArgs = @(
    '--name'
    'Ada Lovelace'
    '--note'
    ''
    '--output'
    'reports/Quarter 1/final report.csv'
    '--label'
    'finance & operations'
)
```

Each line is one element of the array. The fourth element is `''`, still present in the array.

### 8.2. Splatting into an executable

```powershell
$python = (Get-Command python -CommandType Application -ErrorAction Stop).Source
$recorder = (Join-Path $PSScriptRoot 'argv_dump.py')

& $python $recorder @cliArgs
$status = $LASTEXITCODE
Write-Output ("Recorder exit: {0}" -f $status)
```

`@cliArgs` is **splatting**: array elements are passed as individual arguments per PowerShell's invocation rules. Never join the array into a single command string.

**Version note:** native argument passing has changed across PowerShell versions. PowerShell 7.3 introduced a new native argument passing mode and the `$PSNativeCommandArgumentPassing` preference variable; Windows PowerShell 5.1 has older behavior. For empty arguments, quotes/backslashes, and native programs requiring high precision, test on the exact target version and executable.

### 8.3. Checking the empty element in the array before calling

```powershell
$cliArgs = @('--note', '')

if ($cliArgs.Count -ne 2) {
    throw 'Expected two arguments'
}
if ($cliArgs[1].Length -ne 0) {
    throw 'Expected an empty second argument'
}

Write-Output 'PowerShell array check: PASS'
```

This checks the **PowerShell array**, not yet proving the native executable received it intact. To verify at the process layer, invoke `argv_dump.py` and read the recorder output.

### 8.4. Using `ProcessStartInfo.ArgumentList` for explicit argument control

In modern PowerShell 7/.NET supporting `ProcessStartInfo.ArgumentList`:

```powershell
$python = (Get-Command python -CommandType Application -ErrorAction Stop).Source
$recorder = Join-Path $PSScriptRoot 'argv_dump.py'

$psi = [System.Diagnostics.ProcessStartInfo]::new()
$psi.FileName = $python
$psi.WorkingDirectory = $PSScriptRoot
$psi.UseShellExecute = $false

$psi.ArgumentList.Add($recorder)
$psi.ArgumentList.Add('--name')
$psi.ArgumentList.Add('Ada Lovelace')
$psi.ArgumentList.Add('--note')
$psi.ArgumentList.Add('')
$psi.ArgumentList.Add('--output')
$psi.ArgumentList.Add('reports/Quarter 1/final report.csv')

$child = [System.Diagnostics.Process]::Start($psi)
if ($null -eq $child) {
    throw 'Could not start the recorder'
}
try {
    $child.WaitForExit()
    $status = $child.ExitCode
}
finally {
    $child.Dispose()
}

Write-Output ("Recorder exit: {0}" -f $status)
```

Each `ArgumentList.Add` call adds **a distinct element**, including empty strings. .NET serializes the command line for Windows; the target program's runtime parses it per its rules. Tests should still verify the **argv observed by the recorder**.

### 8.5. Why does `Start-Process -ArgumentList` require caution?

`Start-Process` is useful for launching processes, yet `-ArgumentList` often concatenates elements into a command-line string; the caller must handle quoting for complex cases. For spaces, empty strings, quotes, or trailing backslashes, **do not assume a PowerShell array is preserved like POSIX `argv`**.

When boundaries must be preserved:

- Use `ProcessStartInfo.ArgumentList` where supported by the runtime.
- Or invoke native executables via a mechanism tested on the target PowerShell version.
- Use a recorder to verify reality, especially on Windows.

### 8.6. Windows command lines differ from Unix argv

Windows process creation passes a single command-line string to the new process. The target process's runtime decides how to split that string into arguments. Common quote and backslash rules follow Microsoft C runtime conventions, yet **not every Windows program uses the same parser**.

Therefore:

- List-based argument APIs clearly express caller intent.
- Serialization must still align with OS/runtime contracts.
- Custom program parsers may behave differently.
- A test on Linux does not prove the same vector parses identically on Windows.

### 8.7. Do not use PowerShell string interpolation to build command lines

```powershell
# DO NOT DO THIS:
# $command = "python argv_dump.py --name $name --note $note"
# Invoke-Expression $command
```

`Invoke-Expression` triggers a fresh PowerShell parse pass. Spaces, quotes, semicolons, or expressions in data can be interpreted as syntax. Keep the executable and argument array separate.

## 9. CMD/batch: limitations when representing argument lists

CMD has `%1`...`%9`, `%*`, and its own quoting/expansion mechanics. Batch lacks a strong structured array data type comparable to Bash/PowerShell.

### 9.1. Quotes help group tokens, but are not a structured argv API

Batch example:

```bat
@echo off
python argv_dump.py --name "Ada Lovelace" --note ""
```

On a compatible Windows setup, this can pass an empty value to Python. However, behavior depends on how CMD constructs the command line, Python's runtime, and the target parser. Test on **real Windows** instead of extrapolating from POSIX shell.

### 9.2. `%*` is raw command-line text for forwarding

In a batch wrapper:

```bat
@echo off
rem Illustrates forwarding only; do not splice extra input into a command string.
some-tool.exe %*
```

`%*` expands the arguments passed to the batch file per CMD rules. It is not a parsed/validated array whose elements you can manipulate independently. When forwarding into another process, CMD may re-process the string; cases with empty strings, quotes, and metacharacters require separate testing.

### 9.3. Do not rebuild arguments via string concatenation

```bat
@echo off
rem DO NOT DO THIS:
rem set "ARGS=--name %~1 --note %~2"
rem python argv_dump.py %ARGS%
```

This pattern easily loses boundaries, especially if `%~1` has spaces or `%~2` is empty. CMD also has delayed expansion `!VAR!`, metacharacters, and block-parsing rules.

### 9.4. Choose PowerShell/.NET when vectors are complex

If the task requires:

- Many argument elements.
- Meaningful empty strings.
- Data containing quotes/backslashes/newlines.
- Dynamic vector construction from input.

then PowerShell arrays plus `ProcessStartInfo.ArgumentList` (on supporting runtimes) or a .NET/Python/Node launcher are far clearer than batch. Do not try to invent a single “escape for CMD” function for arbitrary executables.

### 9.5. `--` and option injection

A value `-draft` can still be treated as an option by a CLI parser even when passed as a single distinct argument. If the tool supports the `--` separator, you can use:

```text
tool -- -draft
```

The separator works only per the **tool's contract**; some subcommands/parsers do not support it or require placing the marker elsewhere. This is an option-parsing concern, not shell splitting.

## 10. Python: using lists in `subprocess`

Python is a clean way to build dynamic argument vectors. `subprocess.run` accepts a sequence when specifying an executable and individual arguments.

### 10.1. Building a vector with empty elements

```python
import subprocess
import sys

recorder = "/absolute/path/to/argv_dump.py"

args = [
    "--name",
    "Ada Lovelace",
    "--note",
    "",
    "--output",
    "reports/Quarter 1/final report.csv",
    "--label",
    "finance & operations",
]

completed = subprocess.run(
    [sys.executable, recorder, *args],
    shell=False,
    check=True,
    text=True,
    encoding="utf-8",
    capture_output=True,
    timeout=10,
)
```

In Python, each list element is one argument. `""` at `args[3]` is passed as an empty string; no quotes need to be embedded in the content.

### 10.2. Verifying the exact received vector

```python
import json

actual_report = json.loads(completed.stdout)
actual = [item["value"] for item in actual_report["arguments"]]

assert actual == args
assert actual_report["argc"] == len(args)
assert actual[3] == ""
print("Argument vector: PASS")
```

Checking only `completed.returncode == 0` tells you only that the recorder ran successfully. List equality verifies **exact elements, order, empty strings, and whitespace**.

### 10.3. Using custom CWD and environment

```python
from pathlib import Path
import os
import subprocess
import sys

lab_dir = Path("/absolute/path/to/argv-lab")
recorder = lab_dir / "argv_dump.py"

child_env = {
    "PYTHONIOENCODING": "utf-8",
    "PYTHONUTF8": "1",
}
if os.name == "nt":
    for key in ("SystemRoot", "WINDIR", "PATH"):
        if key in os.environ:
            child_env[key] = os.environ[key]

result = subprocess.run(
    [sys.executable, str(recorder), "--note", ""],
    cwd=lab_dir,
    env=child_env,
    shell=False,
    capture_output=True,
    text=True,
    encoding="utf-8",
    timeout=10,
    check=False,
)

assert result.returncode == 0
```

This example shows `cwd` and `env` as separate process-launcher parameters. The paths are placeholders and must be replaced with the **actual lab directory you created**. On Windows, base OS environment keys may need to be included for the runtime; never copy all parent secrets indiscriminately.

### 10.4. `shell=False` vs `shell=True`

With:

```python
subprocess.run([sys.executable, recorder, "--note", ""], shell=False)
```

Python invokes the executable with the argument list without asking a shell to parse a command string.

Conversely:

```python
# DO NOT DO THIS with untrusted data:
# command = "python argv_dump.py --note " + note
# subprocess.run(command, shell=True)
```

`shell=True` changes the execution model and sends a command string through a shell. When you just need to pass an argument list, do not enable the shell.

### 10.5. Do not pre-quote strings before placing them in a list

```python
note = ""

# CORRECT: argument value is an empty string.
args = ["--note", note]

# WRONG IF YOU WANT EMPTY: quotes become literal data.
wrong_args = ["--note", '""']
```

`wrong_args` passes **two double-quote characters**, not an empty string. Quotes are syntax when authoring a shell command, not needed in process API list values.

### 10.6. Avoid `shlex.split` to re-parse an existing vector

If arguments are already in a list, do not join them into a string and call `shlex.split` to recover them:

```python
# Unnecessary and can alter semantics:
# command_text = " ".join(args)
# reparsed = shlex.split(command_text)
```

A joined string loses information about empty strings, literal quotes, and original boundaries. Keep the list from input intake through process invocation.

### 10.7. When a CLI parser receives an empty option value

If a real program uses `argparse`:

```python
import argparse

parser = argparse.ArgumentParser()
parser.add_argument("--note", default=None)
parsed = parser.parse_args(["--note", ""])

assert parsed.note == ""
```

The parser receives an empty value because the list contains `""`. Passing only `["--note"]` causes the parser to report a missing argument. This is a difference **in the parser contract**, not a shell difference.

### 10.8. Filenames starting with a hyphen

```python
args = ["--", "-draft"]
```

This is a common representation when a CLI supports `--` to end option parsing. Place the marker in the right position and verify the target tool supports it; not every CLI uses the same convention.

## 11. Node.js: `spawn` takes an argument array

### 11.1. Using `spawnSync` for short experiments

```javascript
const { spawnSync } = require('node:child_process');
const path = require('node:path');

const labDir = __dirname;
const recorder = path.join(labDir, 'argv_dump.py');
const python = process.env.PYTHON ||
  (process.platform === 'win32' ? 'python' : 'python3');

const args = [
  '--name', 'Ada Lovelace',
  '--note', '',
  '--output', 'reports/Quarter 1/final report.csv',
  '--label', 'finance & operations'
];

const childEnv = {
  PATH: process.env.PATH || '',
  PYTHONIOENCODING: 'utf-8',
  PYTHONUTF8: '1'
};
if (process.platform === 'win32') {
  for (const key of ['SystemRoot', 'WINDIR']) {
    if (process.env[key]) childEnv[key] = process.env[key];
  }
}

const result = spawnSync(
  python,
  [recorder, ...args],
  {
    cwd: labDir,
    env: childEnv,
    shell: false,
    encoding: 'utf8',
    timeout: 10000,
    maxBuffer: 1024 * 1024
  }
);

if (result.error) throw result.error;
if (result.status !== 0) throw new Error('Recorder failed');

const report = JSON.parse(result.stdout);
const actual = report.arguments.map(item => item.value);
if (JSON.stringify(actual) !== JSON.stringify(args)) {
  throw new Error('Argument vector mismatch');
}
console.log('Node argument test: PASS');
```

This targets modern Node.js; `labDir` must point to the actual lab directory. On Windows, `python` may need a specific executable path and the environment must retain required system variables. Never place secrets into `env` or recorder stdout.

### 11.2. Using asynchronous `spawn` for longer jobs

```javascript
const { spawn } = require('node:child_process');
const python = process.env.PYTHON ||
  (process.platform === 'win32' ? 'python' : 'python3');

const childEnv = {
  PATH: process.env.PATH || '',
  PYTHONIOENCODING: 'utf-8'
};
if (process.platform === 'win32' && process.env.SystemRoot) {
  childEnv.SystemRoot = process.env.SystemRoot;
}

const child = spawn(
  python,
  [recorder, '--name', 'Ada Lovelace', '--note', ''],
  {
    cwd: labDir,
    env: childEnv,
    shell: false,
    stdio: ['ignore', 'pipe', 'pipe']
  }
);

let stdout = '';
let stderr = '';
child.stdout.setEncoding('utf8');
child.stderr.setEncoding('utf8');
child.stdout.on('data', chunk => { stdout += chunk; });
child.stderr.on('data', chunk => { stderr += chunk; });
child.on('error', error => {
  console.error('Could not spawn child:', error.message);
});
child.on('close', (code, signal) => {
  if (code !== 0) {
    console.error('Child failed:', code, signal);
    return;
  }
  const report = JSON.parse(stdout);
  console.log('argc:', report.argc);
});
```

This illustrates the lifecycle; real tests should **bound output size**, handle JSON parse errors, and avoid logging raw stderr if the program might emit sensitive data there. For large outputs, use streaming parsers or files in a test workspace.

### 11.3. Windows and Node native argument passing

`spawn`/`execFile` with `shell:false` does not invoke CMD/PowerShell to parse a command string. Nonetheless, Windows still uses a command-line string at process creation; Node serializes the arguments and the target executable parses them per its runtime/parser.

Tests on Windows should cover:

- Empty strings.
- Leading/trailing whitespace.
- Quotes and trailing backslashes.
- Paths containing spaces.
- Target programs with native parsers other than Python.

Never enable `shell:true` just to work around quoting issues.

## 12. Go, Java, and .NET: keeping elements separate through process APIs

### 12.1. Go: `exec.Command`

```go
package main

import (
    "fmt"
    "os"
    "os/exec"
)

func main() {
    python := "/usr/bin/python3"
    recorder := "/absolute/path/to/argv_dump.py"

    args := []string{
        "--name", "Ada Lovelace",
        "--note", "",
        "--output", "reports/Quarter 1/final report.csv",
    }

    commandArgs := append([]string{recorder}, args...)
    cmd := exec.Command(python, commandArgs...)
    cmd.Dir = "/absolute/path/to/argv-lab"
    cmd.Env = []string{
        "PATH=/usr/bin:/bin",
        "PYTHONIOENCODING=utf-8",
    }

    output, err := cmd.Output()
    if err != nil {
        fmt.Fprintln(os.Stderr, "recorder failed")
        os.Exit(1)
    }
    fmt.Print(string(output))
}
```

`exec.Command` takes the executable separately and variadic arguments. The `""` element stays in the slice. `cmd.Dir` sets CWD, and `cmd.Env` sets the child environment.

The example uses hypothetical Linux paths; adjust to the actual runner. On Windows, Go handles command-line serialization per its runtime/OS rules and should be tested against the target executable.

### 12.2. Java: `ProcessBuilder` with a list

```java
import java.io.File;
import java.util.ArrayList;
import java.util.List;

class ArgvLab {
    static void run(String python, String recorder, String labDir)
            throws Exception {
        List<String> command = new ArrayList<>();
        command.add(python);
        command.add(recorder);
        command.add("--name");
        command.add("Ada Lovelace");
        command.add("--note");
        command.add("");
        command.add("--output");
        command.add("reports/Quarter 1/final report.csv");

        ProcessBuilder builder = new ProcessBuilder(command);
        builder.directory(new File(labDir));
        builder.environment().put("PYTHONIOENCODING", "utf-8");
        builder.redirectErrorStream(false);

        Process child = builder.start();
        int status = child.waitFor();
        if (status != 0) {
            throw new IllegalStateException("Recorder failed");
        }
    }
}
```

`ProcessBuilder` takes a `List<String>`, preserving empty elements. This snippet illustrates the structure; production/complete test code must drain stdout/stderr concurrently before or while waiting for the process to avoid deadlocks when buffers fill.

### 12.3. .NET: `ProcessStartInfo.ArgumentList`

```csharp
using System;
using System.Diagnostics;

class ArgvLab
{
    static int Run(string python, string recorder, string labDir)
    {
        var info = new ProcessStartInfo
        {
            FileName = python,
            WorkingDirectory = labDir,
            UseShellExecute = false,
            RedirectStandardOutput = true,
            RedirectStandardError = true
        };

        info.ArgumentList.Add(recorder);
        info.ArgumentList.Add("--name");
        info.ArgumentList.Add("Ada Lovelace");
        info.ArgumentList.Add("--note");
        info.ArgumentList.Add("");
        info.ArgumentList.Add("--output");
        info.ArgumentList.Add("reports/Quarter 1/final report.csv");

        using var child = Process.Start(info)
            ?? throw new InvalidOperationException("Could not start");

        // Start reading both streams before waiting for the process.
        var stdoutTask = child.StandardOutput.ReadToEndAsync();
        var stderrTask = child.StandardError.ReadToEndAsync();
        child.WaitForExit();
        string stdout = stdoutTask.GetAwaiter().GetResult();
        string stderr = stderrTask.GetAwaiter().GetResult();
        if (child.ExitCode != 0)
            throw new InvalidOperationException("Recorder failed");
        if (stderr.Length != 0 || !stdout.Contains("\"argc\""))
            throw new InvalidOperationException("Unexpected recorder output");
        return child.ExitCode;
    }
}
```

This illustrates modern .NET supporting `ArgumentList`. In async applications, prefer `await`ing stream reads rather than blocking threads. Inspect stderr per policy without logging verbatim if sensitive data may appear.

### 12.4. General note on process APIs

| API | Argument representation | CWD |
| --- | --- | --- |
| Python `subprocess.run` | Sequence/list | `cwd=...` |
| Node `spawn` | Array | `cwd` in options |
| Go `exec.Command` | Variadic string slice | `cmd.Dir` |
| Java `ProcessBuilder` | List | `directory` |
| .NET `ProcessStartInfo` | `ArgumentList` | `WorkingDirectory` |

These APIs let the caller express argument boundaries cleanly. On Windows, still test the actual executable's parser; **having a list in the caller does not guarantee every binary interprets it identically**.

## 13. Building a test suite for whitespace, empty, and Unicode

### 13.1. Test case list in Python

```python
cases = [
    "",
    " ",
    "  ",
    " leading",
    "trailing ",
    "two  spaces",
    "A\tB",
    "A\nB",
    'say "hello"',
    "owner's report",
    "finance & operations; $(demo)",
    "Báo cáo quý I",
    "-draft",
    r"folder\name",
]
```

Each item is **one independent argument**. Strings containing tabs/newlines can be passed on supporting systems, and the JSON recorder makes them far clearer to inspect than line-based logs.

### 13.2. Running the recorder and comparing the full vector

```python
import json
import subprocess
import sys

recorder = "/absolute/path/to/argv_dump.py"

result = subprocess.run(
    [sys.executable, recorder, *cases],
    shell=False,
    check=True,
    capture_output=True,
    text=True,
    encoding="utf-8",
    timeout=10,
)

report = json.loads(result.stdout)
actual = [entry["value"] for entry in report["arguments"]]

assert report["argc"] == len(cases)
assert actual == cases
print("Whitespace/empty/Unicode suite: PASS")
```

The test compares leading/trailing spaces, empty strings, tabs, newlines, quotes, backslashes, and Unicode—not just a flattened command-line string.

### 13.3. Distinguishing byte length from character length

In Python:

```python
value = "Báo cáo"
print("code points:", len(value))
print("UTF-8 bytes:", len(value.encode("utf-8")))
```

The two counts can differ. In shell, `wc -c` counts stream bytes; in Python, `len(str)` counts Unicode code points. When testing `argv`, clarify whether you are checking **string content**, **code point count**, or **byte encoding**.

### 13.4. Testing that leading/trailing whitespace is not trimmed

```python
cases = [" Ada", "Ada ", " Ada "]
```

If the application contract requires preserving whitespace, assertions must check exact equality. If the application intentionally trims input per business rules, test that normalization **at the parser/application layer**, rather than silently trimming in the launcher.

### 13.5. Testing empty string and absent element separately

```python
with_empty = ["--note", ""]
without_value = ["--note"]

assert len(with_empty) == 2
assert len(without_value) == 1
assert with_empty != without_value
```

A parser test suite should test both cases separately when the CLI supports both. Never merely assert “the option is present” while ignoring its value.

### 13.6. NUL is not a valid argv test case

```python
value = "before\x00after"
try:
    subprocess.run([sys.executable, "-c", "pass", value], check=True)
except ValueError:
    print("NUL rejected before spawn: expected")
```

This is a constraint of process arguments, not a quoting bug to fix. To pass binary payloads containing NUL bytes, use **stdin, files, or an IPC protocol**, never `argv`.

### 13.7. Do not use newline-delimited text as ad-hoc serialization

If an argument contains a newline, the format:

```text
argument 1
argument 2
argument 3
```

cannot distinguish one argument containing a newline from multiple arguments. Use JSON, length-prefixing, or a clearly framed protocol. JSON escapes newlines as `\n`, making it well-suited for the exercise recorder.

## 14. Common errors and how to recognize them

| Symptom | Common cause | Fix |
| --- | --- | --- |
| A name with a space becomes two args | Shell word splitting | Quote the variable or use an array/list |
| Empty string vanishes | Unquoted expansion or list drops element | Pass `""`/empty string as a distinct element |
| Empty note treated as not passed | CLI parser contract differs from expectations | Check `--note ""` or `--note=` syntax if supported |
| Path split into multiple tokens | String concatenation or missing quotes | Keep the path as one `argv` element |
| Quotes appear inside the value | Added quotes before calling list API | Pass plain string without syntactic quotes |
| `&` runs another command | Data spliced into a shell command string | Invoke executable directly with `argv` |
| `$(...)` gets executed | Data re-parsed by shell | Single-quote in source or use list process API |
| Wildcard argument expands to files | Unquoted expansion in shell | Quote or use an array |
| Leading `-` triggers help | Option injection/parser ambiguity | Use `--` if CLI supports it; validate per contract |
| Bash array works, `sh` errors | Bash syntax in POSIX `sh` | Use `"$@"`/`set --` or run Bash explicitly |
| PowerShell 5.1 differs from PowerShell 7 | Native argument passing changed across versions | Test on supported versions |
| Windows binary differs from Python recorder | Executable uses its own command-line parser | Test the real target binary, not just Python |
| Batch forwarding drops empty | CMD parses/forwards strings by its own rules | Use PowerShell/.NET launcher for complex vectors |
| Output looks right, wrong arg count | Printed space-joined text | Use recorder index/repr/length |
| Newline breaks logs | Unframed line-based log | Use JSON/length-prefix |
| Test passes only on personal machine | Accidental `PATH`/CWD/config/launcher differences | Use controlled test vector and environment |
| Long command rejected | OS command-line/`argv` size limit | Pass large payloads via file/stdin |
| Test runs, yet tool misbehaves | CLI parser/option semantics differ | Test the target tool's contract |

### 14.1. A properly quoted string does not guarantee option safety

The call:

```python
subprocess.run([trusted_tool, "--input", "-draft"], shell=False)
```

has clean argument boundaries. Yet the CLI may interpret `-draft` as an option. That is **option injection**, not shell injection. If the tool supports `--`:

```python
subprocess.run([trusted_tool, "--input", "--", "-draft"], shell=False)
```

place the marker in the position specified by the tool's contract. Do not assume every program supports it.

### 14.2. An empty value may be disallowed by the parser

The recorder proves the program received:

```text
argv = ["--note", ""]
```

yet the real tool might:

- Accept and store an empty note.
- Treat empty as “delete note.”
- Reject it because the value requires at least one character.
- Require attached syntax `--note=` instead of two elements.

That is **application behavior**, not something to work around by randomly altering the vector.

### 14.3. Do not debug by printing real arguments in production

A recorder showing every argument is valuable in the lab, whereas production arguments can contain passwords, tokens, personal data, or sensitive payloads. When debugging production:

- Log only argument counts or approved labels.
- Redact per an explicit policy if truly needed.
- Avoid recording raw command lines from process inspection.
- Do not rely on hashes/prefixes/lengths of secrets as default masking.
- Test using dummy data in an isolated environment.

## 15. Windows native command line: why test the exact executable?

### 15.1. Process creation does not accept POSIX argv directly

On Unix, process APIs typically pass a string array to the new process. On Windows, process creation takes a **single Unicode command-line string**; the target program is responsible for parsing that string into arguments per its runtime/parser.

This adds another layer:

```text
PowerShell/.NET argument list
        |
        v
Serialized to a Windows command-line string
        |
        v
Target executable parses the command line
        |
        v
Arguments seen by the application
```

Therefore, **even callers using list APIs must verify what the target executable sees**. A program using Microsoft C runtime rules can treat quotes/backslashes differently from a program with a custom parser.

### 15.2. Backslashes before quotes must be tested

Common Windows native rules give special meaning to backslashes immediately preceding double quotes. For example, data like:

```text
folder with space\
say "hello"
path\\with\\slashes
```

can serialize/parse differently if a caller builds command lines manually with naive string replacements. Never write a DIY Windows quoting function with a couple of `.replace` calls. Use standard APIs like `ProcessStartInfo.ArgumentList` where available, then verify with the executable recorder.

### 15.3. PowerShell native argument passing by version

PowerShell 7.3+ added improved native argument passing modes and `$PSNativeCommandArgumentPassing`. Default behavior depends on platform; Windows keeps compatibility behavior for certain legacy executables/extensions. Windows PowerShell 5.1 uses legacy argument passing.

When tests must support multiple versions:

1. Record the PowerShell version.
2. Identify the executable kind (native `.exe` vs `.bat`/`.cmd`).
3. Test empty strings, whitespace, quotes, backslashes, and newlines.
4. Compare `argv` inside the actual target executable.
5. Never treat a `pwsh` result as proof for `powershell.exe` 5.1.

### 15.4. Batch files are not native executables

A `.bat`/`.cmd` file is interpreted by the command processor. Even when the caller's process API takes an array, batch scripts can be invoked via CMD and subjected to CMD expansion/metacharacter rules.

When passing complex vectors to a tool:

- Prefer a native executable with a clear parser/contract.
- Or write a tested PowerShell/.NET wrapper.
- If batch is unavoidable, test on actual CMD and never splice untrusted input into command text.

### 15.5. Do not treat `Start-Process -ArgumentList` as a universal serializer

`Start-Process` suits simple launches, yet `-ArgumentList` can join elements into a command-line string. Empty arguments and complex quotes require explicit verification. `ProcessStartInfo.ArgumentList` generally expresses intent more faithfully on modern runtimes.

## 16. Shell quoting: which parser owns the quotes?

### 16.1. Bash/POSIX single quotes

```sh
python3 argv_dump.py 'Ada Lovelace' 'finance & operations' ''
```

Single quotes shield almost all enclosed characters from shell expansion. **A literal single quote cannot be placed directly inside a single-quoted string**; close the quote, insert an escaped/quoted quote, and reopen.

Example passing `owner's report`:

```sh
python3 argv_dump.py 'owner'"'"'s report'
```

The received argument is the single string `owner's report`; the outer quotes are purely shell syntax.

### 16.2. Bash/POSIX double quotes

```sh
name='Ada Lovelace'
python3 argv_dump.py "$name" "literal dollar: \$HOME"
```

Inside double quotes, parameter expansion and command substitution still run. A literal dollar sign must be escaped in source. Once stored in a quoted variable, the variable's contents **are not re-parsed** as shell source.

### 16.3. PowerShell single-quoted strings

```powershell
$value = 'owner''s report'
& $python $recorder $value
```

In a single-quoted PowerShell string, a literal single quote is written as **two consecutive single quotes**. The string is passed via the active version's native argument mechanism; verify with the recorder.

### 16.4. PowerShell double-quoted strings

```powershell
$name = 'Ada Lovelace'
$value = "Name: $name"
& $python $recorder $value
```

Double quotes allow interpolation. The interpolated result is a string argument; variable contents do not become PowerShell source unless another parse/evaluation step is invoked.

### 16.5. Never apply one shell's quoting rules to another shell

| Call source | First parser | Example grouping syntax |
| --- | --- | --- |
| Bash/POSIX | POSIX shell | `"Ada Lovelace"` or `'Ada Lovelace'` |
| PowerShell | PowerShell parser | `'Ada Lovelace'` or `"Ada Lovelace"` |
| CMD | CMD parser | Double quotes, caret/expansion rules |
| Python list | No implicit shell when `shell=False` | Plain strings in list |
| Node `spawn` | No implicit shell when `shell:false` | Plain strings in array |
| .NET `ArgumentList` | API serializes per OS | Plain string per element |

**There is no universal quoting function for everything.** When no shell is needed, use a list/array API. When a shell is unavoidable, quote for the exact shell parsing that source.

### 16.6. Quoting does not protect sub-parsers

One argument may be interpreted by a tool as a:

- Regex pattern.
- SQL fragment.
- Response-file path.
- Template expression.
- Tool script/program.
- Option or subcommand.

Preserving one argument protects only the **process boundary**, not validation for any sub-language used by the target program.

## 17. Capstone lab: passing the same vector from multiple callers

The goal is for every caller to pass the **exact same data vector** to the recorder, regardless of spaces or empty strings.

### 17.1. Standard vector

```python
expected = [
    "--name", "Ada Lovelace",
    "--note", "",
    "--output", "reports/Quarter 1/final report.csv",
    "--label", "finance & operations",
    "--literal", "$(demo); $HOME",
    "--unicode", "Báo cáo quý I",
]
```

Total: **12 arguments**. The empty argument sits at index 3 in this list. Characters `$`, `;`, and `&` are data because they are passed through a list or properly quoted in the shell.

### 17.2. Complete Python caller

```python
import json
import os
from pathlib import Path
import subprocess
import sys

lab_dir = Path(__file__).resolve().parent
recorder = lab_dir / "argv_dump.py"

expected = [
    "--name", "Ada Lovelace",
    "--note", "",
    "--output", "reports/Quarter 1/final report.csv",
    "--label", "finance & operations",
    "--literal", "$(demo); $HOME",
    "--unicode", "Báo cáo quý I",
]

child_env = {
    "PYTHONIOENCODING": "utf-8",
    "PYTHONUTF8": "1",
}
if os.name == "nt":
    for key in ("SystemRoot", "WINDIR", "PATH"):
        if key in os.environ:
            child_env[key] = os.environ[key]

result = subprocess.run(
    [sys.executable, str(recorder), *expected],
    cwd=lab_dir,
    env=child_env,
    shell=False,
    stdin=subprocess.DEVNULL,
    capture_output=True,
    text=True,
    encoding="utf-8",
    timeout=10,
    check=False,
)

assert result.returncode == 0
report = json.loads(result.stdout)
actual = [item["value"] for item in report["arguments"]]
assert report["argc"] == 12
assert actual == expected
assert actual[3] == ""
assert result.stderr == ""
print("Vector end-to-end: PASS")
```

This is **sample lab code**, not proof it was run on every OS. Place both files in the same lab directory, select an appropriate Python runtime, and run in a test environment. The test keeps stdout/stderr in memory for comparison; do not print raw output if test data contains secrets.

### 17.3. Bash caller

```bash
#!/usr/bin/env bash
set -euo pipefail

args=(
    --name "Ada Lovelace"
    --note ""
    --output "reports/Quarter 1/final report.csv"
    --label "finance & operations"
    --literal '$(demo); $HOME'
    --unicode "Báo cáo quý I"
)

python3 argv_dump.py "${args[@]}"
```

If Bash runs in a CWD other than the recorder's directory, supply the appropriate path to the recorder. Changing the recorder path must not alter the data elements of the vector.

### 17.4. POSIX `sh` caller

```sh
#!/bin/sh
set --
set -- "$@" --name "Ada Lovelace"
set -- "$@" --note ""
set -- "$@" --output "reports/Quarter 1/final report.csv"
set -- "$@" --label "finance & operations"
set -- "$@" --literal '$(demo); $HOME'
set -- "$@" --unicode "Báo cáo quý I"

python3 argv_dump.py "$@"
```

POSIX shell has no arrays, yet positional parameters can store empty strings and whitespace. Each `set -- "$@" ...` appends separate elements.

### 17.5. PowerShell caller

```powershell
$python = (Get-Command python -CommandType Application -ErrorAction Stop).Source
$recorder = Join-Path $PSScriptRoot 'argv_dump.py'
$cliArgs = @(
    '--name', 'Ada Lovelace',
    '--note', '',
    '--output', 'reports/Quarter 1/final report.csv',
    '--label', 'finance & operations',
    '--literal', '$(demo); $HOME',
    '--unicode', 'Báo cáo quý I'
)

& $python $recorder @cliArgs
$status = $LASTEXITCODE
if ($status -ne 0) {
    throw 'Argument recorder failed'
}
```

Test on the exact PowerShell version and Python executable. When complex Windows serialization must be guaranteed, use `ProcessStartInfo.ArgumentList` as in section 8.4.

### 17.6. Comparing results across callers

| Caller | Structure preserving data | What to verify |
| --- | --- | --- |
| POSIX `sh` | Positional parameters `"$@"` | Empty/whitespace preserved |
| Bash | Array `"${args[@]}"` | Each element becomes one argument |
| PowerShell | Array/splatting or .NET `ArgumentList` | Version and native parser |
| Python | List + `shell=False` | `actual == expected` |
| Node.js | Array + `shell:false` | Exit/status and `argv` recorder |
| Go | Slice passed to `exec.Command` | Each string is one element |
| Java | List in `ProcessBuilder` | Empty strings not dropped |
| .NET | `ArgumentList` | Target executable's runtime/OS parser |

A caller is correct when the recorder receives the **exact same vector**, not when the caller's source text happens to look similar.

### 17.7. Note on lab CWD

Although the vector contains a relative path like `reports/Quarter 1/final report.csv`, the recorder only prints it without opening files. When switching to a real tool, paths resolve against the process's CWD. Therefore, an argument-passing lab **does not validate path existence**; add separate filesystem tests if the CLI opens files.

## 18. Limits, security, and passing large payloads

### 18.1. Arguments are not a secret channel

Many systems allow users with appropriate privileges to inspect a process's command line via process inspection, telemetry, crash reports, or audits. Therefore **never pass passwords/tokens/private keys via `argv`** simply because you quoted them properly.

If a program requires credentials, prefer a system credential/secret mechanism, file descriptor, or stdin with appropriate permissions. Environments can also be inspected in some contexts; do not treat them as absolute secret vaults.

### 18.2. Large payloads should not be stuffed into argv

Arguments have total size limits imposed by the OS/runtime. To pass large text, many records, or binary data:

- Use **stdin** with clear framing/protocol.
- Use a test-owned temporary file with proper permissions and cleanup.
- Use dedicated APIs/IPC.
- If the CLI supports a **response file**, follow the tool's exact response-file syntax.

### 18.3. Response files `@file` are not standardized

Some CLIs support:

```text
tool @arguments.txt
```

Yet file parsing rules vary: some tools use shell-like quoting, some take one argument per line, and some lack empty-argument or escaping support. **Never guess a response-file format**; read the executable's contract.

Response-file tests should include:

- A value with spaces.
- An empty value if the tool claims support.
- Literal quotes/backslashes.
- Unicode and newlines.
- Whether relative paths resolve against CWD or the response file's directory (verify separately).

### 18.4. One argument can be parsed by a tool as a sub-language

Example:

```text
search-tool --pattern "A|B"
```

There is no shell pipeline when invoked directly via `argv`. However, if `--pattern` is a regex, `|` carries meaning in the **regex parser**. If a value is SQL/template/script, the sub-parser still needs validation or parameterization.

### 18.5. File paths are not just strings to quote

A path with spaces kept intact in `argv` can still:

- Not exist.
- Point outside the permitted directory.
- Be a symlink to another file.
- Start with a dash and be parsed as an option.
- Point to a file with improper permissions.

Quoting solves **argument boundaries**, not path authorization or filesystem races.

### 18.6. Empty arguments and CLI parsers

CLIs can represent empty values in different ways:

```text
tool --note ""
tool --note=
tool --note ""
```

The first two often have different parser semantics: one is an option followed by an empty argument; the other is a single token carrying an attached value inside the option. The third repeats the example to emphasize that **shell syntax and CLI contracts must be checked separately**.

Do not alter a vector just to make a parser “stop complaining”; first verify how the program's API expects empty values to be passed.

### 18.7. Do not use recorder output as production logging

The recorder in this lesson intentionally prints every argument. It is a **lab** tool for dummy data. In production, a vector may hold:

- Personal data.
- Sensitive filenames.
- Queries with internal details.
- Tokens or passwords passed by a poorly designed caller.

Production telemetry should log operation IDs, executable IDs, argument counts, and vetted status—never raw vectors by default.

## 19. Twenty self-check exercises with answers

### Exercise A — Counting arguments

Given the vector:

```python
args = ["--name", "Ada Lovelace", "--note", ""]
```

**Question:** how many arguments are there and which element is empty?

**Answer:** there are **4 elements**. Index 3 is the empty string. `Ada Lovelace` is only one element despite having a space.

### Exercise B — Do shell quotes appear in argv?

```sh
tool "Ada Lovelace" ""
```

**Answer:** double quotes are shell syntax for grouping tokens and producing an empty word; they do not appear in the argument when serving solely as syntactic quotes. The program receives one value with a space and one empty value.

### Exercise C — Empty vs omitted

**Question:** what is the difference between `["--note", ""]` and `["--note"]`?

**Answer:** the first vector has an empty string value following the option; the second has only the option. A CLI parser can accept, reject, or interpret them differently.

### Exercise D — Why does unquoted `$note` lose an argument?

```sh
note=''
python3 argv_dump.py --note $note
```

**Answer:** unquoted empty expansion can produce **zero words**, so the recorder receives only `--note`. Use `"$note"` to preserve an empty argument.

### Exercise E — Which Bash array expansion preserves boundaries?

**Answer:** `"${args[@]}"` produces one separate argument per array element. `"${args[*]}"` inside double quotes joins elements into one word. Unquoted expansions allow splitting/globbing.

### Exercise F — Does POSIX `sh` have arrays?

**Answer:** no indexed arrays in the POSIX standard. Use positional parameters with `set -- ...` and forward with `"$@"`. Do not use Bash array syntax in a script with a `/bin/sh` shebang.

### Exercise G — `"$@"` vs `"$*"`

**Question:** when forwarding caller arguments, which should be used?

**Answer:** use `"$@"` to keep each positional parameter as one argument. `"$*"` in double quotes joins them into a single word using `IFS`.

### Exercise H — Value containing a semicolon

```sh
python3 argv_dump.py 'A; B'
```

**Answer:** single quotes keep the semicolon as data. The recorder receives one argument `A; B`; no second command is executed by the shell.

### Exercise I — Value containing an apostrophe in POSIX shell

**Question:** how do you pass `owner's report` using single quotes?

**Answer:**

```sh
python3 argv_dump.py 'owner'"'"'s report'
```

The shell closes the single quote, inserts an apostrophe wrapped in double quotes, and reopens the single quote. Result is a single argument.

### Exercise J — Bash variable containing `$(...)`

```bash
value='$(demo); $HOME'
python3 argv_dump.py "$value"
```

**Answer:** the quoted variable's contents are passed as data; the shell does not re-parse variable text into command substitution. Single quotes on assignment also preserve literal text.

### Exercise K — PowerShell array containing an empty element

```powershell
$items = @('--note', '')
```

**Answer:** the array has two elements; index 1 is an empty string. You must also verify how your PowerShell version serializes arguments when invoking a native executable.

### Exercise L — Why be careful with `Start-Process -ArgumentList`?

**Answer:** `ArgumentList` can be joined into a command-line string and require manual quoting in complex cases. Where supported by the runtime, `ProcessStartInfo.ArgumentList` expresses each argument more cleanly. Still test the target Windows executable's parser.

### Exercise M — Is CMD `%*` an array?

**Answer:** no. `%*` expands the batch file's command-line arguments per CMD rules, not a parsed/validated array whose elements can be manipulated independently. For complex vectors, consider a PowerShell/.NET launcher.

### Exercise N — Python list and `shell=False`

```python
subprocess.run([sys.executable, recorder, "--note", ""], shell=False)
```

**Answer:** the list preserves each argument, including empty. `shell=False` does not ask a shell to parse a command string. The target program's CLI parser still needs testing.

### Exercise O — Should you add quotes around strings in a list?

```python
args = ["--name", '"Ada Lovelace"']
```

**Answer:** if you want the value `Ada Lovelace`, this is wrong; it passes the quote characters as literal content. Use `["--name", "Ada Lovelace"]`. Syntactic quotes belong only in shell source code.

### Exercise P — Node.js `spawn`

**Question:** in what form do you pass arguments to avoid invoking a shell?

**Answer:** use `spawn(executable, args, {shell:false})` with an array. Do not build a command string and call `exec` when you just need to run a binary.

### Exercise Q — Do Windows and Unix share the same process argument model?

**Answer:** not entirely. Unix passes an `argv` vector through the process API; Windows process creation passes a command-line string, and the target executable parses it into arguments. Therefore test the real native parser on Windows, especially for empty strings, quotes, and backslashes.

### Exercise R — Argument starting with a hyphen

**Question:** once `-draft` is passed as its own argument, are all risks eliminated?

**Answer:** not yet. The CLI may still treat it as an option. Use `--` if the tool supports it in that position, or use validation/another API per contract.

### Exercise S — Can NUL be passed inside `argv`?

**Answer:** no in the Unix `argv` model; NUL terminates C strings and many APIs reject it. Use stdin, files, or IPC for binary payloads needing NUL bytes.

### Exercise T — Which test proves the vector is right?

**Question:** is inspecting a concatenated command line or seeing exit code 0 sufficient?

**Answer:** no. Use a recorder in the target process to verify **argc, index, repr, length, and value**, then compare the entire vector against expected. Check status and output per contract as well.

### 19.1. Self-assessment after 20 questions

You have mastered the lesson if you can explain without looking at the notes:

1. Why an empty string is a valid argument?
2. Why syntactic quotes do not appear in `argv`?
3. Why Bash uses `"${array[@]}"` while POSIX `sh` uses `"$@"`?
4. Why Windows requires testing the executable's parser?
5. Why a list API alone does not prevent option injection?

## 20. Twelve sequential hands-on challenges

Challenges use the recorder from section 4 and dummy data. Each challenge requires you to **predict the vector first**, then run the recorder to confirm.

### 20.1. Challenge 1 — One space, one argument

**Task:** invoke the recorder to pass one argument with value `Ada Lovelace`.

```sh
python3 argv_dump.py "Ada Lovelace"
```

**Expected:** `argc = 1`; element at index 0 has length 12.

### 20.2. Challenge 2 — Empty vs absent

**Task:** pass two arguments: `--note` and an empty string.

```sh
python3 argv_dump.py --note ""
```

**Expected:** `argc = 2`; element at index 1 has length 0. Omitting `""` drops `argc` to 1.

### 20.3. Challenge 3 — Preserving leading/trailing whitespace

**Task:** pass one argument containing both a leading and trailing space.

```sh
python3 argv_dump.py " Ada "
```

**Expected:** the recorder receives one argument; it is not trimmed to `Ada`.

### 20.4. Challenge 4 — Two consecutive spaces

**Task:** pass `A  B` with two spaces in the middle.

```sh
python3 argv_dump.py 'A  B'
```

**Expected:** one argument of length 4: `A`, two spaces, `B`.

### 20.5. Challenge 5 — Tab and newline

**Task:** in Python, construct `A<TAB>B` and `A<LF>B`, passing via list:

```python
values = ["A\tB", "A\nB"]
subprocess.run([sys.executable, recorder, *values], check=True)
```

**Expected:** recorder reports `argc = 2`. JSON output escapes control characters; do not rely on line-based logs to distinguish them.

### 20.6. Challenge 6 — Quotes as data

**Task:** pass the string `say "hello"`.

```sh
python3 argv_dump.py 'say "hello"'
```

**Expected:** one argument containing two literal double quotes. Outer single quotes do not appear in the value.

### 20.7. Challenge 7 — Apostrophe in POSIX shell

**Task:** pass `owner's report`.

```sh
python3 argv_dump.py 'owner'"'"'s report'
```

**Expected:** one argument; the apostrophe sits literally in the middle of the string.

### 20.8. Challenge 8 — Bash array with empty element

**Task:** create a four-element array whose last element is empty.

```bash
args=(--name "Ada Lovelace" --note "")
printf 'count=%s\n' "${#args[@]}"
python3 argv_dump.py "${args[@]}"
```

**Expected:** count is 4; recorder receives all 4 elements.

### 20.9. Challenge 9 — POSIX wrapper forwarding intact

**Task:** write a wrapper that simply forwards arguments:

```sh
#!/bin/sh
exec python3 /absolute/path/to/argv_dump.py "$@"
```

Invoke the wrapper with `--name "Ada Lovelace" --note ""`.

**Expected:** the wrapper neither drops empty strings nor splits the name into two arguments.

### 20.10. Challenge 10 — Python list, no shell

**Task:** call the recorder with:

```python
args = ["--name", "Ada Lovelace", "--note", ""]
subprocess.run(
    [sys.executable, recorder, *args],
    shell=False,
    check=True,
)
```

**Expected:** the child receives the exact vector matching the list. No quotes needed inside list strings.

### 20.11. Challenge 11 — PowerShell array and native recorder

**Task:** create:

```powershell
$items = @('--name', 'Ada Lovelace', '--note', '')
```

Pass via splatting to the recorder on the target PowerShell version.

**Expected:** PowerShell array has 4 elements; the native recorder must confirm the empty element arrived intact. If that version fails to preserve it, switch to `ProcessStartInfo.ArgumentList` and re-test.

### 20.12. Challenge 12 — Value starting with a hyphen

**Task:** pass `-draft` to a real CLI supporting `--`.

```text
tool -- -draft
```

**Expected:** the parser treats `-draft` as a positional value per the tool's contract. If the tool lacks `--` support, use another documented way; never assume the marker works automatically.

## 21. Checklist before concluding an argument vector is right

### 21.1. Data design

- **Count:** is expected `argc` specified?
- **Order:** is each element at the expected index?
- **Empty:** are empty strings distinguished from dropped elements?
- **Whitespace:** tested leading/trailing spaces, multiple spaces, tabs, and newlines when needed?
- **Quotes:** distinguished syntactic quotes from literal quotes?
- **Unicode:** specified encoding and compared strings/bytes appropriately?
- **Special characters:** tested shell characters like `&`, `;`, `$`, `()`?
- **Leading dash:** considered option injection and `--` per CLI contract?
- **NUL/size:** does any payload contain bytes unpassable via `argv` or exceed OS limits?
- **Secrets:** are you about to pass secret data on the command line?

### 21.2. Invocation method

- **POSIX `sh`:** quoted expansions and forwarded via `"$@"`?
- **Bash:** used arrays and `"${args[@]}"`?
- **PowerShell:** used arrays/splatting and verified version native argument passing?
- **CMD:** relying on `%*` or command strings that drop boundaries?
- **Python:** passing a list with `shell=False`?
- **Node.js:** using `spawn`/`execFile` with an array and `shell:false`?
- **Go/Java/.NET:** using process APIs taking an argument list?
- **Windows:** tested the target executable, not just the caller API?
- **Remote/container:** is there another shell or parser downstream?

### 21.3. Verification

- **Recorder:** does the target executable log `argc`/index/repr/length/value?
- **Expected:** does the test compare the actual vector against the expected vector?
- **Empty:** does the recorder prove empty elements remain present?
- **Output:** does JSON/output format have framing to represent newlines?
- **Exit:** checked exit status independently of argument equality?
- **CLI parser:** does the real program accept empty/value/options per contract?
- **Side effects:** do tests use a separate workspace and dummy data?
- **Version:** recorded the tested shell/runtime/OS?
- **Logs:** avoided logging raw sensitive arguments in production?

## 22. Summary: pass structured data, do not guess from strings

An argument containing spaces or an empty string is not a special case if you preserve **element boundaries** from design through process invocation. In POSIX shells, quote properly or use `"$@"`; in Bash, use arrays with `"${args[@]}"`; in PowerShell, use arrays/splatting or `ProcessStartInfo.ArgumentList`; in Python, Node.js, Go, Java, and .NET, use APIs accepting argument lists.

**Quotes in shell source are syntax; quotes in process API strings can be data.** An empty string is a real argument as long as it remains an element in the vector. Never flatten a list into a command string and re-parse with `eval`, `sh -c`, or `Invoke-Expression` merely to handle whitespace.

Windows has a different command-line serialization model and native parsers than Unix; verify with a recorder inside **the exact target executable**. Even a proper vector still requires checking option injection, sub-parsers, path authorization, and length limits. Secrets do not belong in `argv` simply because quoting is right.

**Rule of practice:** *Write the expected vector first, pass it using an API/syntax preserving each element, and verify `argc` and every value on the receiving process*. That is how you test arguments with whitespace, empty strings, and special characters **clearly, reproducibly, and with minimal shell fragility**.
