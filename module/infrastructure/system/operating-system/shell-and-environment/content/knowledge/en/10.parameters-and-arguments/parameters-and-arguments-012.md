# Validating Inputs Before Invoking Another Program

A script receives a filename, retry count, operating mode, or hostname and then invokes another program. Without validating those inputs, the script can pass the **wrong argument count**, pick the wrong file, have a filename treated as a **command option**, launch the wrong executable, or inadvertently allow data to become **shell syntax**. In practice, **data validation** and **safe argument passing** must go hand in hand; regex checks do not replace quoting, and quoting does not prove data is valid.

This lesson belongs to the **Parameters and Arguments** chapter in the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module. Its goal is to establish a clear validation workflow before invoking external processes, particularly across Bash, PowerShell, and Windows CMD. This connects directly to shells, paths, quoting, environment variables, `PATH`, pipelines, exit codes, and writing testable automation scripts that limit unintended side effects.

## 1. Distinguishing Parameters, Arguments, and Inputs

A **parameter** is the name or position declared by a command/script to receive data; an **argument** is the actual value supplied at invocation time. For instance, in:

```bash
./check-log.sh 'ERROR: disk' './logs/app 01.log'
```

- `./check-log.sh` is the invoked program.
- `'ERROR: disk'` is the first argument, containing a space yet remaining **one argument** via quoting.
- `'./logs/app 01.log'` is the second argument, also a single value.
- Inside the Bash script, the two values correspond to `$1` and `$2`; `$#` equals `2`.

**Inputs** are not limited to positional arguments: a script can also receive **options** (`--mode`), environment variables, stdin, config files, or pipeline data. Each source must be governed by an explicit **input contract**.

| Property to Define | Contract Example |
| --- | --- |
| Count | Exactly two arguments: search pattern and filename. |
| Mandatory vs. optional | `--mode` defaults to `test`; file is mandatory. |
| Type/syntax | `count` is a positive integer; `mode` is in `dev`, `test`, `prod`. |
| Range | `count` from 1 to 10; string length within application limits. |
| Semantics | File must exist and be readable; the app has permission to process it. |
| Program invocation | Use a verified executable; each value is **one argument**, never concatenated into a command string. |
| Error handling | Print clear messages, exit non-zero; do not invoke the target program when inputs fail. |

### Recommended Processing Flow

```mermaid
flowchart TD
    A["Receive argv, options, and environment"] --> B{"Sufficient and exact count?"}
    B -->|"No"| X["Error message + non-zero exit code"]
    B -->|"Yes"| C{"Valid type, range, and allowed set?"}
    C -->|"No"| X
    C -->|"Yes"| D{"Path, permissions, and business rules valid?"}
    D -->|"No"| X
    D -->|"Yes"| E["Select trusted target program"]
    E --> F["Pass separate argv, quote properly, prevent option injection"]
    F --> G["Run program, capture stdout/stderr and exit code"]
    G --> H["Handle success or failure result"]
```

Not **every** script needs every single check above; which checks apply depends on risk and the specific contract. However, **invalid input must never reach the step invoking a program with side effects**.

## 2. Checking Argument Count and Presence in Bash

Bash provides special positional parameters:

| Syntax | Meaning |
| --- | --- |
| `$0` | Name/string used to invoke the shell or script; not guaranteed to be a trustworthy absolute path. |
| `$1`, `$2`, ... | Positional arguments; `${10}` accesses the tenth argument. |
| `$#` | Count of positional arguments. |
| `"$@"` | Keeps each original argument as **one separate argument**, preserving spaces and empty values. |
| `"$*"` | Merges all arguments into **one string** separated by the first character of `IFS`. |
| `shift` | Shifts positional parameters left, commonly used after consuming options. |

Bash example that only validates and prints without calling external programs:

```bash
#!/usr/bin/env bash

if (( $# != 2 )); then
  printf 'Cach dung: %s <pattern> <file>\n' "$0" >&2
  exit 2
fi

pattern=$1
input_file=$2

printf 'Pattern: [%s]\nFile: [%s]\n' "$pattern" "$input_file"
```

**Do not merely check whether `"$1"` is empty to infer sufficient argument count.** A caller can deliberately pass an empty argument `''`, and `$#` still counts it. Separating **count validation** from **non-empty content validation** is far more accurate.

### 2.1. Missing Arguments Differ from Empty Arguments

These invocations:

```bash
./script.sh
./script.sh ''
./script.sh ' '
```

pass respectively: **0 arguments**, **1 empty argument**, and **1 argument containing one space**. For data types that forbid blank values, validate according to application constraints.

```bash
if [[ -z $pattern ]]; then
  printf 'Pattern khong duoc rong\n' >&2
  exit 2
fi
```

`[[ -z $pattern ]]` checks only for an **empty string**, not one or more spaces. Requiring "not whitespace-only" needs an explicit rule, such as a regex over allowed characters or whitespace handling per spec. Never blindly trim every string, since spaces may be valid in filenames or search patterns.

### 2.2. Preserving the Argument List

A common mistake is putting all arguments into one string:

```bash
args="$*"
some_program $args
```

This can trigger **word splitting** and pathname expansion all over again. To forward arguments from one script to another without altering individual boundaries:

```bash
some_program "$@"
```

For dynamically constructed lists, use a **Bash array**:

```bash
options=(--quiet --color never)
options+=(--output "$output_path")

some_program "${options[@]}"
```

`some_program` commands are syntax examples only; replace them with a real program supporting the corresponding options. Arrays ensure `"$output_path"` remains one argument even when it contains spaces.

**Note:** `"$@"`, arrays, and `[[ ... ]]` are Bash constructs discussed here; POSIX `sh` has `"$@"` but **lacks Bash arrays**.

## 3. Distinguishing Data from Options: Preventing Option Injection

Even with proper quoting, a string starting with `-` can be interpreted as an option by the **target program**. For example, a file named `-n` can be mistaken for a flag if passed directly to a program accepting `-n`.

For tools that support it, place **`--`** to mark the end of options:

```bash
grep -Fn -- "$needle" "$input_file"
```

In this command:

- `-F`: searches for a **literal** pattern rather than a regex.
- `-n`: prints line numbers.
- `--`: terminates the option list if that `grep` version supports this syntax.
- `"$needle"`: one search-pattern argument, even if starting with `-`.
- `"$input_file"`: one filename argument, even if containing spaces or starting with `-`.

**Not every program supports `--`.** Read the application's CLI interface. Some tools use custom parameter rules or allow a `./` prefix on relative filenames so they no longer begin with `-`. Never blindly attach `--` to every tool assuming it always works.

### 3.1. Quoting Is Not Data Validation

These two commands differ in how they deliver data to the parser:

```bash
grep -Fn -- "$needle" "$input_file"
grep -Fn -- $needle $input_file
```

The first line keeps each variable as **one argument**. The second line can split on spaces or expand `*` into filenames, passing the wrong argument count.

Even in the first line, however, `$input_file` could still point outside allowed locations, or `$needle` could exceed application length limits. Hence **explicit validation rules** are needed prior to execution.

### 3.2. One Argument Does Not Automatically Become Shell Code

When invoking programs via clear `argv` structures, characters like `;`, `&`, `|`, `$(...)` **inside a quoted argument** do not automatically turn into Bash commands. However, placing them into a string passed to `eval`, `bash -c`, `sh -c`, or `cmd /c` allows **another parser to re-evaluate them**.

Do not use:

```bash
command_line="some_program $user_input"
eval "$command_line"
```

The lines above are an **unsafe** example and must not be run with untrusted input. A better approach is choosing a fixed executable, building an argument array from validated data, and executing directly without assembling a command string.

## 4. Validating Types, Ranges, and Allowed Sets

Command-line inputs fundamentally arrive as **strings**. When a script needs numbers, modes, or identifiers, parse and validate them in a controlled manner.

### 4.1. Accepting Only Defined Modes

```bash
case $mode in
  dev|test|prod)
    ;;
  *)
    printf 'Mode phai la dev, test hoac prod\n' >&2
    exit 2
    ;;
esac
```

This is an **allowlist**: instead of trying to list every bad value, define the exact valid values.

Unless users explicitly need to pick an arbitrary executable, never pass their string directly as a program name. Mapping an allowed value to a **fixed program/execution branch** is safer and easier to verify.

### 4.2. Validating a Positive Integer in Bash

Suppose `$retry_text` must be digits representing 1 through 10:

```bash
if [[ ! $retry_text =~ ^[0-9]+$ ]]; then
  printf 'Retry phai la so nguyen khong am\n' >&2
  exit 2
fi

retry=$((10#$retry_text))
if (( retry < 1 || retry > 10 )); then
  printf 'Retry phai trong [1, 10]\n' >&2
  exit 2
fi
```

Why write `10#$retry_text` in Bash arithmetic? The `10#` prefix forces Bash to interpret the digits in **base 10**, avoiding numbers like `08` failing under Bash's octal rules for leading `0`. Still, this alone is not complete validation for arbitrary numeric strings: allowing **extremely long strings** can hit integer overflow or shell integer limits.

For tighter certainty when values are restricted to 1 through 10, validate with a **string allowlist**:

```bash
case $retry_text in
  1|2|3|4|5|6|7|8|9|10)
    ;;
  *)
    printf 'Retry chi duoc la so tu 1 den 10\n' >&2
    exit 2
    ;;
esac
```

This allowlist intentionally **rejects** `01`, `08`, `+2`, or `2.0`. Pick the check matching your input contract. Converting strings to integers is unnecessary when accepting only a small fixed set of numbers.

### 4.3. Length, Format, Encoding, and Business Constraints

A value can pass regex validation and still be unsuitable:

- Syntactically valid string that is millions of characters long.
- Hostname matching a simple pattern that cannot resolve via DNS.
- File ending in `.json` whose contents are not valid JSON.
- Existing real file that the caller is unauthorized to process under business policy.
- Identifiers with meaningful leading `0`s; avoid converting them to numbers and stripping digits.

If only ASCII component names of letters, digits, underscores, and hyphens are supported, you can enforce:

```bash
if [[ ! $identifier =~ ^[A-Za-z0-9_-]{1,32}$ ]]; then
  printf 'Identifier phai co 1-32 ky tu ASCII cho phep\n' >&2
  exit 2
fi
```

This is a **contract example**, not a universal rule for filenames or usernames. Do not forbid Unicode or spaces arbitrarily if your real problem allows them.

## 5. Validating Paths Before Passing Them to Another Program

Paths are an error-prone input category: users can pass missing filenames, directories instead of files, space-containing paths, symlinks, or paths escaping allowed directories.

### 5.1. Checking the Exact Resource Type

In Bash:

```bash
if [[ ! -f $input_file ]]; then
  printf 'Input khong phai regular file: %s\n' "$input_file" >&2
  exit 2
fi

if [[ ! -r $input_file ]]; then
  printf 'Input khong the doc: %s\n' "$input_file" >&2
  exit 2
fi
```

`-f` checks for a regular file and normally returns true for symlinks pointing to regular files; `-r` checks readability as evaluated by the shell. **This is not a guarantee that the target application can open the file later**: permissions and file state can change.

When a directory is required:

```bash
if [[ ! -d $work_dir ]]; then
  printf 'Khong ton tai thu muc: %s\n' "$work_dir" >&2
  exit 2
fi
```

`"*.csv"` or `.json` extensions are **insufficient** to prove a file holds valid format content. When programs consume structured data, validate with an appropriate format parser.

### 5.2. Beware Paths Starting with a Hyphen

Suppose a file is named `-report.txt`. For tools accepting `--`, you can pass:

```bash
some_program -- "$input_file"
```

Use this only when `some_program` supports `--`. When referencing a file in CWD, you can construct `./-report.txt` so the name does not start with `-`, after verifying the location. **Double quotes do not disable an external program's option parser.**

### 5.3. Symlinks, Path Traversal, and TOCTOU

If a script may read only files beneath a project directory, **checking `-f` or checking whether the string starts with the project path is insufficient**:

- `../` can traverse outside the expected location.
- Symlinks can point to external files even when the initial path resides inside the directory.
- A path may look valid during validation yet change before the application opens it. This is the **time-of-check to time-of-use (TOCTOU)** problem.
- Windows has drive letters, UNC paths, separators, and normalization rules differing from Unix-like systems.

For sensitive operations, use controlled file-opening APIs at **time of use**, run with least privilege, canonicalize/verify paths with trusted APIs, and account for symlinks and races. **Quoting and name checks** do not constitute a security sandbox.

## 6. Complete Bash Example: Validating Before Invoking `grep`

Suppose `check-log.sh` must receive **exact two arguments**: a non-empty literal pattern with no newlines, and a readable regular filename. It invokes `grep` to print matching line numbers without modifying files.

```bash
#!/usr/bin/env bash

usage() {
  printf 'Cach dung: %s <literal-pattern> <input-file>\n' "$0" >&2
}

if (( $# != 2 )); then
  usage
  exit 2
fi

needle=$1
input_file=$2

if [[ -z $needle || $needle == *$'\n'* || $needle == *$'\r'* ]]; then
  printf 'Pattern phai khac rong va nam tren mot dong\n' >&2
  exit 2
fi

if (( ${#needle} > 256 )); then
  printf 'Pattern qua dai (toi da 256 ky tu)\n' >&2
  exit 2
fi

if [[ ! -f $input_file || ! -r $input_file ]]; then
  printf 'Input phai la regular file doc duoc: %s\n' "$input_file" >&2
  exit 2
fi

if grep -Fn -- "$needle" "$input_file"; then
  exit 0
else
  grep_status=$?
  case $grep_status in
    1) printf 'Khong tim thay mau\n' >&2 ;;
    *) printf 'Grep loi, ma: %s\n' "$grep_status" >&2 ;;
  esac
  exit "$grep_status"
fi
```

Key points to understand:

1. **`$# != 2`** checks argument count before accessing `$1` and `$2`.
2. **`-z`**, length limit, and rejecting `\n`/`\r` enforce the contract for *a single-line literal pattern*. Do not treat this as a universal validator for all data rules.
3. **`-f` and `-r`** verify initial file conditions; the file could still change afterward.
4. **`grep -F`** searches literally so user patterns never act as regexes; **`-n`** prints line numbers.
5. **`--`** prevents data starting with `-` from being treated as options in supporting `grep` versions.
6. **`"$needle"` and `"$input_file"`** preserve argument boundaries.
7. **`if grep ...`** handles exit codes cleanly even if the script runs in an abort-on-error environment.
8. **Exit codes**: `0` when matched; `1` when no match; other codes reflect `grep` errors per implementation; `2` is used by the script for input errors.

Sample invocations (run only when the file exists):

```bash
bash ./check-log.sh 'ERROR:' './logs/app 01.log'
bash ./check-log.sh '-warning' './logs/app 01.log'
```

In pipelines, do not infer command success merely because stdout exists. If adding `cat` or `tee`, examine pipeline exit-code rules separately (`pipefail` in Bash when needed).

### 6.1. Why Not Use `eval` or `bash -c`?

Approach to avoid:

```bash
cmd="grep -Fn $needle $input_file"
eval "$cmd"
```

That is **buggy illustrative code**; never run it with user inputs. Building a command string and re-evaluating it turns data into syntax: spaces, quotes, `;`, `$()`, or redirections can be reinterpreted at another shell layer. **A quoted argument list** is the proper choice for a known external command.

### 6.2. Verifying Which Program Will Be Invoked

When an application relies on an executable in `PATH`, inspect:

```bash
type -a grep
command -v grep
```

These commands **diagnose** name-resolution order; they do not prove the discovered executable is trustworthy. In environments exposed to `PATH` spoofing, control `PATH`, directory permissions, and select trusted executable paths rather than letting users choose commands.

## 7. Option Parsing: `getopts` in Bash

Many scripts take options, for example:

```text
run-check.sh -m test -n 3 input.txt
```

In Bash, `getopts` parses **short options**. The following snippet only validates and prints results:

```bash
#!/usr/bin/env bash

mode=test
count=1

while getopts ':m:n:' opt; do
  case $opt in
    m) mode=$OPTARG ;;
    n) count=$OPTARG ;;
    :)
      printf 'Option -%s can gia tri\n' "$OPTARG" >&2
      exit 2
      ;;
    \?)
      printf 'Option khong ho tro: -%s\n' "$OPTARG" >&2
      exit 2
      ;;
  esac
done

shift "$((OPTIND - 1))"

if (( $# != 1 )); then
  printf 'Can dung mot input-file\n' >&2
  exit 2
fi

case $mode in
  dev|test|prod) ;;
  *) printf 'Mode khong hop le\n' >&2; exit 2 ;;
esac

case $count in
  1|2|3|4|5) ;;
  *) printf 'Count phai tu 1 toi 5\n' >&2; exit 2 ;;
esac

input_file=$1
if [[ ! -f $input_file || ! -r $input_file ]]; then
  printf 'Input file khong doc duoc\n' >&2
  exit 2
fi

printf 'mode=%s count=%s file=%s\n' "$mode" "$count" "$input_file"
```

Here:

- `':m:n:'` declares that `-m` and `-n` require values and enables script-handled silent error reporting.
- `OPTARG` holds the option's value or offending option character.
- `OPTIND` tracks the next argument index; after the loop, `shift` removes parsed option arguments.
- `case` enforces allowlists; never use arbitrary values to name an executable to run.
- `getopts` **is not a standard long-option `--mode` parser**. If long options are needed, design an explicit parser or use an appropriate tool/library.

**Note:** if calling `getopts` multiple times in the same Bash process/function, manage `OPTIND` state carefully; do not assume it resets automatically on every call.

## 8. PowerShell: Declaring Input Contracts with `param`

PowerShell offers **parameter binding** and validation attributes such as `[Parameter()]`, `[ValidateSet()]`, `[ValidateRange()]`, `[ValidatePattern()]`, `[ValidateScript()]`, and `[ValidateNotNullOrEmpty()]`.

Example file `invoke-check.ps1`:

```powershell
param(
    [Parameter(Mandatory = $true, Position = 0)]
    [ValidateSet('dev', 'test', 'prod')]
    [string]$Mode,

    [Parameter(Mandatory = $true, Position = 1)]
    [ValidateRange(1, 5)]
    [int]$Count,

    [Parameter(Mandatory = $true, Position = 2)]
    [ValidateNotNullOrEmpty()]
    [string]$TargetName
)

"Mode=$Mode"
"Count=$Count"
"Target=$TargetName"
```

When PowerShell binds parameters, it may **coerce types** and then apply validators. For example, `[int]$Count` accepts arguments convertible by PowerShell's rules; do not equate it with strict string-format checking: if exact ASCII digits without signs or extra characters are required, validate the raw input representation per contract first or write a custom validator.

`[ValidateSet]` fits fixed choices; `[ValidateRange]` fits numeric bounds; `[ValidatePattern]` checks regexes. Do not use regexes for everything when enums or ranges express the rule more clearly.

### 8.1. Path Validation and the Meaning of `-LiteralPath`

In PowerShell, paths can contain wildcard characters like `[` or `]` inside filenames. Use `-LiteralPath` when **checking the exact name supplied by the caller**:

```powershell
param(
    [Parameter(Mandatory = $true)]
    [ValidateNotNullOrEmpty()]
    [string]$InputFile
)

if (-not (Test-Path -LiteralPath $InputFile -PathType Leaf)) {
    throw "Khong tim thay file: $InputFile"
}

$file = Get-Item -LiteralPath $InputFile -ErrorAction Stop
"File: $($file.FullName)"
```

`-PathType Leaf` verifies a file object per the provider, without equating every path to a POSIX regular file. Symlinks/reparse points and varying access permissions may occur. For strict security requirements, check permissions and the real target object at time of use.

PowerShell also supports validating directly on the parameter:

```powershell
param(
    [Parameter(Mandatory = $true)]
    [ValidateScript({
        if (-not (Test-Path -LiteralPath $_ -PathType Leaf)) {
            throw 'Duong dan phai tro toi tep ton tai'
        }
        $true
    })]
    [string]$InputFile
)
```

`$_` is the value being validated; a final `$true` confirms success. Note that `ValidateScript` runs PowerShell code, so use only **trusted validation code with no unintended side effects**.

### 8.2. Validating Before Calling a Native Program in PowerShell

Suppose on **Windows** you need to run `ping.exe` with 1 to 4 packets and a simplified ASCII hostname. This name intentionally **rejects** IPv6 or Unicode hostnames; that is an **intentional limitation of this example**, not a general DNS rule.

```powershell
param(
    [Parameter(Mandatory = $true)]
    [ValidatePattern('^[A-Za-z0-9][A-Za-z0-9.-]{0,252}$')]
    [string]$TargetName,

    [ValidateRange(1, 4)]
    [int]$Count = 1
)

$ping = Get-Command -Name 'ping.exe' -CommandType Application -ErrorAction Stop

& $ping.Source '-n' "$Count" $TargetName
$nativeCode = $LASTEXITCODE

if ($nativeCode -ne 0) {
    Write-Error "ping.exe tra ma loi: $nativeCode"
}

exit $nativeCode
```

This example demonstrates:

1. **ValidatePattern** rejects spaces, quotes, and control characters per the allowed character set. It remains **preliminary syntax validation**, not proof that the DNS name exists or is an authorized destination.
2. **ValidateRange** bounds the retry/count; Windows `ping.exe` uses `-n`, unlike `-c` on many Unix-like systems.
3. **Get-Command -CommandType Application** locates the external application rather than picking a function/cmdlet of the same name.
4. **`& $ping.Source`** invokes the resolved program path, passing **separate arguments**, rather than concatenating a string for `Invoke-Expression`.
5. **`$LASTEXITCODE`** is captured immediately after the native command so another command cannot overwrite it; `exit` returns status to the caller.

Note: a syntactically valid hostname pointing to a disallowed host is still **invalid under business policy**. When pings are blocked by the network or names fail to resolve, the program returns an error normally. In real apps, enforce target allowlists instead of relying solely on regexes.

### 8.3. When to Use `-like`, `-match`, or Enums?

In PowerShell:

- Use **`[ValidateSet('dev','test','prod')]`** when choices are fixed.
- Use **`[ValidateRange(1,4)]`** when numeric values have clear bounds.
- Use **`[ValidatePattern('^...$')]`** for string shapes; this uses .NET regexes, not globs.
- Use **`-like '*.csv'`** when simple wildcard matching on names/strings is needed.
- Use **`Test-Path -LiteralPath`** when checking literal paths; never feed untrusted paths into accidental wildcard expansion.

PowerShell `-match` and `-like` are case-insensitive by default; `-cmatch` and `-clike` are their case-sensitive variants. Match application requirements, especially when identifiers are case-sensitive.

## 9. Passing Arguments to Native Programs in PowerShell

After validating inputs, invoke executables using syntax that **does not evaluate strings as script**:

```powershell
$tool = Get-Command -Name 'git.exe' -CommandType Application -ErrorAction Stop
$arguments = @('--version')

& $tool.Source @arguments
$exitCode = $LASTEXITCODE
```

On Windows, this runs only when `git.exe` is installed and found. `@arguments` uses *splatting* to pass array elements as arguments, avoiding manually joining the entire command line with spaces.

For a real program taking validated user data, the mental pattern is:

```powershell
# Assume $Executable has been selected and $InputFile has been validated
$arguments = @('--input', $InputFile, '--mode', $Mode)
& $Executable @arguments
$nativeCode = $LASTEXITCODE
```

`--input` and `--mode` are illustrative options only; **read the target program's documentation** before using them. When a value might start with `-`, if the CLI supports `--` or `--option=value`, follow the CLI's rules to avoid option injection.

**Version caveat:** how PowerShell translates arguments into a native Windows command line differs historically between Windows PowerShell 5.1 and PowerShell 7. When passing literal quotes, empty arguments, or special characters, test the **actual `argv` received by the application** on your target version. Avoid treating `Start-Process -ArgumentList` as an automatic fix for quoting, as its command-line assembly follows its own rules.

### Do Not Confuse `$?` with `$LASTEXITCODE`

- `$LASTEXITCODE`: exit code of the most recently executed native application (in applicable contexts).
- `$?`: success/failure status of the latest PowerShell command or pipeline; this is a Boolean, not a numeric exit code.

When returning an exact native error code to CI, capture `$LASTEXITCODE` **immediately after** the invocation and return `exit $nativeCode`, rather than arbitrarily returning a Boolean as an exit code.

## 10. CMD and Batch: Validation Is Possible, Yet the Parser Has Limits

In `.cmd` or `.bat` files, positional parameters are referenced with `%1`, `%2`, ...; `%~1` strips outer quotes per batch rules. `%*` represents the parameter list, yet is not fully equivalent to Bash's `"$@"`.

Example **strictly for controlled inputs** (batch file `lesson-args.cmd`):

```bat
@echo off
setlocal DisableDelayedExpansion

if "%~1"=="" goto usage
if not "%~2"=="" goto usage

set "INPUT_FILE=%~1"
if not exist "%INPUT_FILE%" (
    echo Khong tim thay input file 1>&2
    exit /b 2
)

echo Duong dan: "%INPUT_FILE%"
exit /b 0

:usage
echo Cach dung: lesson-args.cmd "input-file" 1>&2
exit /b 2
```

The batch file verifies the first argument is non-empty, no second argument is supplied, and the path exists. The example is **not safe enough for arbitrary untrusted inputs**: when data contains double quotes, metacharacters, or CMD expansion syntax, embedding `%~1`/`%INPUT_FILE%` in command lines can alter how the parser interprets the statement. This is a fundamental architectural limitation of batch files, not a missing caret escape.

When you need to accept **arbitrary paths from untrusted sources**, or handle strings containing `!`, `%`, `&`, `^`, quotes, or parentheses, prefer a real program or PowerShell with explicit argument handling and API checks rather than crafting complex CMD expressions. `setlocal DisableDelayedExpansion` removes one bug class involving `!`, yet **does not eliminate command injection**.

### 10.1. Argument and Environment Rules in CMD

| Syntax | Meaning |
| --- | --- |
| `%1`, `%2` | First, second parameter in a batch file. |
| `%~1` | Value of the first parameter with outer quotes removed per CMD rules. |
| `%*` | Batch argument collection; use cautiously inside other command strings. |
| `%ERRORLEVEL%` | Common error level in batch, which can expand early inside parenthesized blocks. |
| `!VAR!` | Delayed expansion when enabled; can alter data containing `!`. |
| `setlocal` / `endlocal` | Scopes/restores environment changes inside a batch file, avoiding lasting changes to the caller's environment. |

If one batch file calls **another batch file**, `call` returns control after the child batch finishes. However, `call` can trigger **an extra parsing pass**, so never rely on it to protect untrusted data.

## 11. Verifying the Invoked Program and Execution Environment

Input validation must also verify the **target program**. Typing a bare name like `python`, `git`, or `tool` causes the shell to search `PATH`; on Windows, `PATHEXT`, PowerShell aliases/functions, and `.ps1` or `.cmd` wrappers also come into play.

To diagnose:

**Bash:**

```bash
type -a python
command -v python
```

**PowerShell:**

```powershell
Get-Command python -All
Get-Command python.exe -All
```

**CMD:**

```bat
where.exe python
echo %PATH%
echo %PATHEXT%
```

If a command does not exist, inspection tools may return an error—that is normal output. **Locating an executable does not prove it is safe**: writable directories on `PATH` or shadowed executables of the same name remain risks.

For high-impact commands, invoke executables from trusted locations with least privilege. Even an input "containing only letters and digits" can still designate a dangerous executable if users are allowed to choose arbitrary command names.

## 12. Validating Environment Variables, Paths, and Data in CI

Inputs do not come solely from `argv`. Scripts often read variables like `APP_MODE`, `INPUT_DIR`, or `RETRY_COUNT` and forward them to child programs. Before using them, verify:

- **Does the variable exist, and is it empty?** "Unset" can differ from "set to an empty string."
- **Where is the variable set?** In Bash, unexported shell variables do not reach child processes; in PowerShell, `$mode` differs from `$env:MODE`.
- **Could another shell expand it prematurely?** `sh -c`, `cmd /c`, SSH, and task runners can add parsing layers.
- **Which account/context owns the paths?** Home, CWD, filesystem, containers, WSL, or CI runners can differ from a local machine.
- **Are secrets involved?** Never print full environment dumps or token values just to debug.

A simple check in Bash without printing secret values:

```bash
if [[ -z ${SERVICE_ENDPOINT:-} ]]; then
  printf 'SERVICE_ENDPOINT thieu hoac rong\n' >&2
  exit 2
fi
```

This check does not validate the URL itself. If an application allows only specific hosts or protocols, add matching validation rules. Simple regexes do not guarantee a URL does not target internal hosts or unauthorized resources.

### Threat Model: Why Syntax Checks Alone Are Insufficient

Scenarios to consider:

| Scenario | Additional Validation |
| --- | --- |
| User picks output file | Constrain directory, handle symlinks and write permissions; prevent overwriting unintended files. |
| User picks hostname/URL | Allowlist exact destinations, protocols, ports; account for DNS and network access policy. |
| User supplies regex | Bound complexity and execution time per tool, or use literal search if regex is unnecessary. |
| User supplies executable name | Never use directly as a command; map against a fixed list of trusted programs. |
| CI supplies secret variables | Do not log values, do not embed secrets in command strings; use CI's secret mechanism. |
| Input contains spaces/special characters | Pass individual arguments with proper shell quoting; avoid `eval` and secondary shell parsers. |

## 13. Diagnostic Workflow When a Child Program Receives Wrong Arguments

1. **Identify the running shell.** Bash, PowerShell, and CMD use different quoting and escaping rules.
2. **Check the actual argument count.** In Bash use `$#`, `"$@"`; in PowerShell inspect parameter binding or argument arrays; CMD uses `%1`, `%2` at batch scope.
3. **Check argument splitting.** Were paths with spaces quoted properly? Did any Bash variable split from one string into multiple parts?
4. **Check option injection.** Could a value starting with `-` be treated as an option by the target CLI? Does the program support `--`?
5. **Identify parser layers.** Are `eval`, `bash -c`, `cmd /c`, `Invoke-Expression`, or SSH causing data to be re-parsed?
6. **Verify the data contract.** Are values valid in type, allowed set, range, permissions, and business policy?
7. **Inspect the resolved executable.** The same name can point elsewhere via `PATH`, `PATHEXT`, functions, or aliases.
8. **Read stderr and exit codes.** Did failure occur in validation, the shell, or the target program? Capture status right after key calls.
9. **Use harmless test values.** Never log secrets, and never test parsers with destructive file-deletion commands.

## 14. Practice Exercises

### Exercise A — Bash Argument Count and Boundaries

Test with a script that only prints arguments:

```bash
#!/usr/bin/env bash
printf 'Count=%s\n' "$#"

index=0
for item in "$@"; do
  index=$((index + 1))
  printf 'Arg %s = [%s]\n' "$index" "$item"
done
```

Invoke with three cases:

```bash
bash ./show-args.sh 'hello world' ''
bash ./show-args.sh hello world
bash ./show-args.sh '-n' 'file name.txt'
```

Explain `$#`, why an empty argument is still counted, and why `"$@"` suits forwarding an argument list.

### Exercise B — Option Injection and `--`

Suppose a program supporting `--` takes a filename starting with `-`. In Bash, propose how to pass that file **as data**, not an option. Why does `"$file"` alone not stop the target CLI from parsing a leading `-`?

Test with a harmless pattern:

```bash
printf '%s\n' 'ERROR' | grep -Fn -- '-ERROR'
```

This command finds no match because the literal pattern is `-ERROR`; what to observe is that `grep` **does not treat `-ERROR` as an option** after `--`.

### Exercise C — Building Validators for Mode and Retry Count

Write a Bash snippet accepting only `mode` in `dev`, `test`, `prod` and `count` as one of `1`, `2`, `3`, `4`, `5`; otherwise print to stderr and exit `2` **before invoking any program**. Explain why a string allowlist can be easier to control than coercing arbitrary strings to numbers.

### Exercise D — PowerShell Parameter Validation

Using `invoke-check.ps1`, test these calls:

```powershell
.\invoke-check.ps1 -Mode test -Count 3 -TargetName server01
.\invoke-check.ps1 -Mode unknown -Count 3 -TargetName server01
.\invoke-check.ps1 -Mode test -Count 99 -TargetName server01
```

The first passes parameter validation; the latter two are rejected by `ValidateSet` or `ValidateRange`. Determine whether those errors occur **before or after** the script's processing body runs.

### Exercise E — Investigating a CI Script Bug

A Bash script runs:

```bash
target_file=$1
grep -E "$pattern" $target_file
```

In CI, the path is `./release logs/app.log`, and the search pattern may contain user-entered regexes.

List at least **five risks**: missing argument, split path, option injection, invalid or overly complex regex, missing or unreadable file, pathname expansion, secondary parser, or command name shadowed on `PATH`. Then rewrite the approach to check `$#`, use **literal** search if regex is unneeded, quote `"$target_file"`, use `--` when supported, validate the file, and handle `grep`'s exit code.

**Target outcome:** you establish an input contract, validate before invoking child programs, preserve individual argument boundaries, mitigate option/command injection, verify paths and selected executables, and handle stdout/stderr/exit codes cleanly across Bash, PowerShell, and CMD's limitations.
