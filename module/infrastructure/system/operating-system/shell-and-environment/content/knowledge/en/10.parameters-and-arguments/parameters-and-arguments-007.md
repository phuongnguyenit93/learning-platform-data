# Arguments Containing Spaces, Newlines, or Empty Strings

When you invoke a program from a terminal, the shell does not simply send the entire command line as a raw text string to the program. It parses syntax, expands expressions, and constructs an **argument list** (*argument vector*, commonly called `argv`). In this list, every argument has its own boundary. **Spaces, tabs, or newline characters can live right inside a single argument**, and an empty string can also be a valid argument.

Without distinguishing these cases, scripts can mishandle paths, drop empty values, pass unintended options, or fail to preserve data when forwarding to child processes.

This lesson belongs to the **Parameters and Arguments** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module, connecting directly to quoting/escaping, environment variables, paths, pipelines, and exit codes when writing safe, testable Bash and PowerShell scripts.

Lesson objectives:

- Distinguish **passing no argument**, **one empty argument**, **an argument with spaces**, and **an argument with newlines**.
- Use `"$1"`, `"$@"`, and Bash arrays to preserve value boundaries.
- Understand the effects of `IFS`, word splitting, globbing, and command substitution.
- Pass filename lists containing newlines via safe mechanisms such as NUL or filesystem APIs.
- Compare how PowerShell handles empty strings and arguments for scripts/cmdlets versus native executables.
- Inspect what a program **actually receives** before executing data-modifying commands.

## 1. Argument Boundaries Matter More Than Display Formatting

Consider a hypothetical program `tool`:

~~~bash
tool "annual summary.csv" "" "approved"
~~~

The shell passes three data arguments:

~~~text
argv[0] = tool
argv[1] = annual summary.csv
argv[2] =                 (empty string)
argv[3] = approved
~~~

The double quotes in the command above help the shell establish boundaries; they are **not included inside the argument contents themselves**.

Compare:

| Bash Invocation | Data Argument Count | Values |
| --- | ---: | --- |
| `tool` | 0 | No arguments |
| `tool ""` | 1 | Empty string, length 0 |
| `tool " "` | 1 | One space |
| `tool "a b"` | 1 | One string containing a space |
| `tool a b` | 2 | Two strings `a` and `b` |
| `tool "a" "b"` | 2 | Two strings |
| `tool "a""b"` | 1 | One string `ab` |
| `tool $'a\nb'` | 1 | One string containing a real newline (Bash) |

At the `execve` interface level on Unix-like systems, a process receives an array of argument strings. Space or newline bytes are **not `argv` delimiters**; splitting into multiple arguments normally comes from shell syntax and expansions before the process is created.

The number of arguments passed **does not necessarily equal the number of lines** printed on screen. A single string containing newlines can span multiple displayed lines.

## 2. A Read-Only Bash Function to Observe Arguments

Use the following function to inspect exact counts, lengths, and value representations:

~~~bash
show_args() {
    local index=0

    printf 'argc=%d\n' "$#"

    for value in "$@"; do
        printf 'argv[%d] length=%d shell_repr=%q\n' \
            "$index" "${#value}" "$value"
        index=$((index + 1))
    done
}
~~~

`$#` is the number of positional arguments inside the function; `"$@"` keeps each argument as a separate element. `%q` is a Bash-specific format specifier that prints the string in a shell-escaped representation. `${#value}` measures length according to how Bash/locale counts characters, not necessarily UTF-8 byte count.

Try:

~~~bash
show_args
show_args ''
show_args ' '
show_args 'annual summary.csv'
show_args 'first' 'second'
show_args $'line 1\nline 2'
~~~

Expected observations:

- `show_args` gives `argc=0`.
- `show_args ''` gives `argc=1`, value length `0`.
- `show_args ' '` gives `argc=1`, value length `1`.
- `show_args 'annual summary.csv'` gives exactly `1` argument.
- `show_args 'first' 'second'` gives `2` arguments.
- `show_args $'line 1\nline 2'` gives `1` argument yet contains a newline.

Use this inspection function in practice environments, and never log secret values. `%q` is helpful in Bash yet is not a universal data interchange format for PowerShell, JSON, or other CLIs.

### 2.1. Minimal POSIX `sh` Version

POSIX `sh` is not required to support `local`, `%q`, or `$'...'`. A more portable version:

~~~sh
show_args_posix() {
    printf 'argc=%s\n' "$#"
    index=0
    for value do
        printf 'argv[%s]=<%s>\n' "$index" "$value"
        index=$((index + 1))
    done
}

show_args_posix '' 'two words'
~~~

`for value do` iterates over each positional parameter; when there are zero arguments, the loop does not run. The `<%s>` format cannot visually disambiguate every string containing newlines or control characters, so use it only for simple learning cases.

## 3. Spaces: Quote Variables to Preserve a Single Argument

~~~bash
filename='./reports/annual summary.csv'

# One argument containing a space:
show_args "$filename"

# May be split into two arguments:
show_args $filename
~~~

In ordinary shell words, an **unquoted variable expansion** undergoes *word splitting* per `IFS` followed by *pathname expansion* (globbing). The same value can yield different results depending on filesystem contents.

Store a pathname in a variable as exact real data, and quote **at the point of use**:

~~~bash
filename='./reports/annual summary.csv'
program "$filename"
~~~

Do not store backslashes inside a variable hoping the shell will treat them as quoting when expanded later:

~~~bash
# Wrong unless the real name literally contains a backslash:
# filename='./reports/annual\ summary.csv'
# program $filename
~~~

Backslashes inside a variable's value do not become quoting syntax during an unquoted expansion. To pass a pathname safely, use `"$filename"`.

### 3.1. Asterisks in Variables Are Also a Risk

~~~bash
pattern='report*.csv'
show_args "$pattern"   # Literal: one argument.
show_args $pattern     # May glob into multiple pathnames.
~~~

Quoting preserves both argument count and content. When you genuinely want globbing, separate the quoted directory path from the unquoted pattern intentionally:

~~~bash
directory='./reports'
printf '<%s>\n' "$directory"/*.csv
~~~

Here `"$directory"` is quoted while `*.csv` remains unquoted so the shell can match files.

## 4. Real Newlines Can Still Live Inside One Argument

Bash provides ANSI-C quoting `$'...'`, where `\n` produces an actual LF character:

~~~bash
message=$'line one\nline two'
show_args "$message"
~~~

`show_args` reports **one** argument. Meanwhile:

~~~bash
printf '<%s>\n' "$message"
~~~

displays:

~~~text
<line one
line two>
~~~

Multi-line output does not prove multiple arguments. Conversely, if you run:

~~~bash
# Unsafe: newlines can be split according to IFS.
show_args $message
~~~

Bash can pass two or more arguments. The same rule applies to tabs and spaces per `IFS`.

### 4.1. Newlines in Filenames

On Unix-like systems, a filename component can normally contain newlines; it cannot contain NUL bytes or `/`. Consequently, filenames should not be parsed line by line from `ls` or `find -print` output when data preservation matters.

Do not use:

~~~bash
# Unsafe for names containing whitespace, newlines, or wildcards:
# for file in $(find ./data -type f); do
#     process "$file"
# done
~~~

Command substitution strips trailing newlines; unquoted expansion then applies word splitting and globbing. The proper way to handle file lists is shown in a later section.

## 5. An Empty Argument Is Not a Missing Argument

In Bash:

~~~bash
show_args
show_args ""
show_args ''
show_args " "
~~~

These pass `0`, `1`, `1`, and `1` arguments respectively. The last three have lengths `0`, `0`, and `1`.

Compare empty variables:

~~~bash
empty=''

show_args "$empty"    # Passes one empty argument.
show_args $empty      # Typically passes zero arguments.
~~~

This alters the meaning of CLIs taking multiple positional parameters:

~~~bash
subject=''
body='Deployment complete'

# Two separate arguments: empty subject and non-empty body.
show_args "$subject" "$body"

# May leave only one argument; easily shifts parameter positions.
show_args $subject "$body"
~~~

Quoting preserves empty strings **when empty strings are allowed**. If a source or destination path must be non-empty, add explicit **validation** rather than relying on quotes.

## 6. Distinguishing Unset, Empty, and Whitespace in Parameter Expansion

~~~bash
unset NOTE
printf 'Unset flag: <%s>\n' "${NOTE+x}"

NOTE=''
printf 'Empty flag: <%s>\n' "${NOTE+x}"
printf 'Empty length: %s\n' "${#NOTE}"
~~~

Expected output:

~~~text
Unset flag: <>
Empty flag: <x>
Empty length: 0
~~~

Bash/POSIX parameter expansions have distinct behaviors:

| Expression | When is the default or alternate value used? |
| --- | --- |
| `${var-default}` | Only when the variable is unset |
| `${var:-default}` | When unset **or empty** |
| `${var+alternate}` | When set, including empty |
| `${var:+alternate}` | When set and non-empty |
| `${var?message}` | Errors if unset |
| `${var:?message}` | Errors if unset or empty |

If an empty string is a valid value—for example, "clear the description field"—`${1:-default}` breaks intent by replacing empty values too. Use `${1-default}` or check parameter presence per contract.

Do not assume a whitespace-only value is empty. `[[ -z "$value" ]]` checks for length `0`; rejecting whitespace-only values requires explicit business rules tested under the target locale.

## 7. Checking `$#` Before Reading Positional Parameters

In a Bash script, `$1` is the first positional parameter, `$2` is the second, `$#` is the positional argument count, and `$0` is normally the shell/script name.

Example script that **only validates without copying or overwriting**:

~~~bash
#!/usr/bin/env bash
set -euo pipefail

if (( $# != 2 )); then
    printf 'Usage: %s SOURCE DESTINATION\n' "$0" >&2
    exit 2
fi

source_path=$1
destination_path=$2

if [[ -z "$source_path" || -z "$destination_path" ]]; then
    printf 'SOURCE and DESTINATION must be non-empty\n' >&2
    exit 2
fi

printf 'Source: <%s>\n' "$source_path"
printf 'Dest  : <%s>\n' "$destination_path"
printf 'Preflight only: no data changed\n'
~~~

`set -u` causes reading an unset variable or parameter to fail with an error; checking `$#` before accessing `$1`/`$2` yields clear diagnostics. In real scripts, also check path type, symlinks, permissions, and overwrite policy before acting.

**Warning:** right count does not mean valid content. An argument containing newlines or only spaces may still be unacceptable to business logic and requires separate validation.

## 8. `"$@"` Preserves All Arguments, Including Empty Ones

Bash and POSIX shells share an essential rule:

> `"$@"` expands into **separate** positional parameters, where each parameter remains one argument, preserving spaces, newlines, and empty values.

~~~bash
forward() {
    show_args "$@"
}

forward 'annual summary.csv' '' $'line A\nline B'
~~~

The result is **3 arguments**, not one merged string or four lines.

### 8.1. `"$@"` Differs from `"$*"`

~~~bash
set -- 'a b' '' 'c'

show_args "$@"  # Three arguments.
show_args "$*"  # One merged argument.
~~~

| Syntax | Behavior in Bash/POSIX Shells |
| --- | --- |
| `"$@"` | Independent arguments, preserving empty strings and newlines |
| `"$*"` | One single string, parameters joined by the first character of `IFS` |
| Unquoted `$@` | Subject to word splitting and globbing, losing boundaries |
| Unquoted `$*` | Subject to word splitting and globbing, losing boundaries |

**When there are zero arguments**, `"$@"` expands to **zero elements**; `"$*"` in a quoted context produces one empty string. When forwarding parameters, default to `"$@"`.

~~~bash
for arg in "$@"; do
    printf 'One argument: <%s>\n' "$arg"
done
~~~

The loop does not run when there are zero parameters, and runs once when there is one empty argument.

## 9. `bash -c`: Distinguishing the `$0` Element from Data

When passing arguments to `bash -c`, the first element after the command string becomes `$0` in the child Bash:

~~~bash
bash -c '
    printf "Script label: %s\n" "$0"
    printf "Argument count: %s\n" "$#"
    for value in "$@"; do
        printf "Child got: <%s>\n" "$value"
    done
' child-label 'two words' '' $'line 1\nline 2'
~~~

In the child: `$0` is `child-label`; `$#` equals `3`; the remaining arguments retain their boundaries.

This is safer than interpolating data into the command string:

~~~bash
# Avoid if data is user-supplied:
# bash -c "process $user_input"
~~~

With `bash -c`, keep the **command code fixed** and pass data via separate arguments.

## 10. Using Bash Arrays to Build Argument Lists

Bash arrays are ideal when a program needs dynamic options:

~~~bash
args=()
args+=('--output')
args+=('./reports/annual summary.csv')
args+=('--note')
args+=('')
args+=('--message')
args+=($'line 1\nline 2')

show_args "${args[@]}"
~~~

`"${args[@]}"` passes each array element as **a separate argument**, without dropping empty elements.

Adding options conditionally:

~~~bash
input='./data/file one.csv'
output='./out/report.csv'
verbose=false

args=(--input "$input" --output "$output")

if [[ "$verbose" == true ]]; then
    args+=(--verbose)
fi

# Preview the list without running the real program yet.
show_args "${args[@]}"
~~~

Difference between an **empty array** and an **array with one empty string**:

~~~bash
a=()
b=('')

show_args "${a[@]}"   # 0 arguments.
show_args "${b[@]}"   # 1 empty argument.
~~~

`${#a[@]}` counts array elements; `${#value}` counts string length. Bash arrays are not a POSIX `sh` feature, so use `"$@"` or another design when portability is required.

## 11. POSIX `sh`: `set --` and `shift`

POSIX shells can use positional parameters as a list of strings:

~~~sh
set -- '--input' 'file with spaces.csv' '--note' ''

printf 'Argument count: %s\n' "$#"

for value do
    printf 'Value: <%s>\n' "$value"
done
~~~

`--` after `set` prevents values starting with `-` from being treated as options to `set`.

Appending to the list while keeping boundaries:

~~~sh
set -- "$@" '--mode' 'review'
~~~

Popping the first element:

~~~sh
if [ "$#" -gt 0 ]; then
    first=$1
    shift
    printf 'First: <%s>\n' "$first"
fi
~~~

Calling `shift` without enough parameters can error; check `$#` first. For options like `--title ""`, distinguish **an argument present that is empty** from **no value following the option**.

## 12. `IFS` and Word Splitting

`IFS` (*Internal Field Separator*) governs shell word splitting in applicable contexts. Common defaults include space, tab, and newline.

~~~bash
text=$'red blue\ngreen'

show_args "$text"    # 1 argument.
show_args $text      # May become 3 arguments.
~~~

Testing an `IFS` change inside a subshell:

~~~bash
(
    IFS=:
    text='red:blue:green'

    show_args $text      # May split on :.
    show_args "$text"    # Still one argument.
)
~~~

Do not alter `IFS` globally just to "fix" a single pathname. Use quotes, `argv` arrays, and proper record parsers.

## 13. Reading Lines from stdin Is Not the Same as Receiving `argv`

A program receives data via **arguments** or **stdin streams**, yet the two mechanisms have different boundaries.

| Channel | Boundary | Best Fit |
| --- | --- | --- |
| `argv` | Each argument is a distinct string | Options, paths, short configuration |
| Line-based stdin | Newlines separate records | Single-line text records |
| NUL-delimited stdin | NUL bytes separate records | Unix-like pathname lists |
| File or IPC | Depends on format/protocol | Large, multi-line, or binary data |

Reading line by line in Bash:

~~~bash
while IFS= read -r line; do
    show_args "$line"
done < messages.txt
~~~

`IFS=` preserves leading/trailing whitespace per `read` rules; `-r` prevents backslashes from acting as escapes. `read` strips the terminating newline from `line`. If a file has a **non-empty** final line lacking a trailing LF:

~~~bash
while IFS= read -r line || [[ -n "$line" ]]; do
    show_args "$line"
done < messages.txt
~~~

An empty record without a delimiter or length cannot be reliably inferred from a "one record per line" file format. If records contain embedded newlines, use a format with explicit escaping or lengths.

**Do not confuse:** one argument containing a newline can travel across `argv` without splitting; however, writing that content to stdin and reading line by line causes a line-oriented text parser to see multiple lines.

## 14. Filename Lists Containing Newlines: Use NUL

On Unix-like systems, pathnames cannot contain a NUL byte; thus NUL is a safe delimiter for lists of names with spaces/newlines.

With Bash and `find` supporting `-print0`:

~~~bash
while IFS= read -r -d '' filename; do
    # Display escaped form only; do not modify files.
    printf 'File: %q\n' "$filename"
done < <(find ./data -type f -print0)
~~~

In this example:

- `find ... -print0` terminates every name with NUL.
- Bash's `read -r -d ''` reads up to NUL, without treating newlines as delimiters.
- `IFS=` preserves whitespace; `-r` preserves backslashes.
- `<(...)` is Bash process substitution.
- `%q` prints an escaped representation for diagnostics.

`-print0`, `read -d`, and process substitution are not minimal POSIX `sh` syntax; verify your runtime before using them.

You can also let `find` pass pathnames directly to a program:

~~~bash
# View metadata only; do not modify files.
find ./data -type f -exec ls -ld -- {} +
~~~

`-exec ... {} +` batches pathnames into argument groups, avoiding line-split text parsing. Use `--` only when the target CLI supports it. Before delete/edit operations, verify roots, symlinks, permissions, and scope.

### 14.1. Do Not Parse `ls` Output to Obtain Filenames

~~~bash
# Wrong for filenames containing whitespace/newlines:
# files=$(ls ./data)
# for file in $files; do
#     process "$file"
# done
~~~

`ls` output is formatted for display, not a reliably delimited pathname list. Even `ls -1` does not make newlines safe if filenames themselves contain newlines.

## 15. Command Substitution Does Not Produce an `argv` Array

~~~bash
paths=$(find ./data -type f -name '*.csv')
~~~

This line creates **one string** containing output, not a bounded pathname list. Command substitution in Bash/POSIX shells strips trailing newlines from output; if the variable is later expanded unquoted, the shell performs word splitting and globbing again.

~~~bash
show_args "$paths"    # One long argument, possibly containing newlines.
show_args $paths      # May become multiple words or new pathnames.
~~~

There is no reliable way to recover the original filename list automatically.

For finite globs, use a Bash array:

~~~bash
(
    shopt -s nullglob
    directory='./data'
    files=("$directory"/*.csv)

    printf 'Count: %s\n' "${#files[@]}"
    for filename in "${files[@]}"; do
        printf '%q\n' "$filename"
    done
)
~~~

`nullglob` makes the array empty when nothing matches. For huge numbers of files, process via streaming or filesystem APIs instead of storing all names in one variable or invoking a program with hundreds of thousands of arguments.

## 16. An Empty String Can Be a Valid CLI Value

Suppose an imaginary program has the contract:

~~~text
send-message RECIPIENT SUBJECT BODY
~~~

To pass an empty subject with a non-empty body:

~~~bash
send-message 'team@example.com' '' 'Deployment complete'
~~~

The three data arguments are recipient, **empty subject**, and body. If you omit the subject:

~~~bash
send-message 'team@example.com' 'Deployment complete'
~~~

the application could mistake the body for the subject or report a missing parameter. Not every CLI accepts empty strings; some tools distinguish `--name ''` from `--name=`. Always read the specific CLI contract.

~~~bash
recipient='team@example.com'
subject=''
body='Deployment complete'

if [[ -z "$recipient" ]]; then
    printf 'Recipient required\n' >&2
    exit 2
fi

# Print arguments only; do not send email.
show_args "$recipient" "$subject" "$body"
~~~

When an empty string is a meaningful choice, do not silently replace it with another value via `${subject:-default}`.

## 17. PowerShell: Arguments with Spaces, Newlines, and Empty Strings

PowerShell uses different quoting and escaping rules from Bash. Single-quoted strings are literal, double-quoted strings allow variable interpolation, and the **backtick** character serves as the escape character in several contexts.

~~~powershell
$path = '.\reports\annual summary.csv'
$message = "line one`nline two"
$empty = ''

$path
$message
$empty
~~~

In PowerShell, `` `n `` inside a double-quoted string represents a newline. In Bash, the analogous syntax is usually `$'line one\nline two'`.

### 17.1. Inspecting Inside a PowerShell Script

Suppose you create `Show-Args.ps1` (solely for argument diagnostics):

~~~powershell
# Show-Args.ps1
Write-Output "argc=$($args.Count)"

for ($i = 0; $i -lt $args.Count; $i++) {
    $value = [string] $args[$i]
    $display = ConvertTo-Json -InputObject $value -Compress
    Write-Output "argv[$i] length=$($value.Length) repr=$display"
}
~~~

Run in PowerShell:

~~~powershell
& ./Show-Args.ps1 'one two' '' "line 1`nline 2"
~~~

Here `$args` is the list of **unbound** arguments. If a script has `param(...)`, bound arguments no longer necessarily appear in `$args`. The parameter binder and validators may also convert types or reject empty values even if the caller passed an empty string.

### 17.2. Using Arrays and Array Splatting

~~~powershell
$items = @(
    'one two'
    ''
    "line A`nline B"
)

$items.Count

# Pass each array element as an argument.
& ./Show-Args.ps1 @items
~~~

`@items` is **array splatting**. Do not use `$items -join ' '` if the goal is to preserve elements: it turns multiple arguments into one string, losing the distinction between `'a b'`, `'a','b'`, and empty elements.

Note: passing an array as **one array-typed argument** to a cmdlet parameter differs from splatting multiple positional arguments. Check the target script/cmdlet contract.

## 18. PowerShell Calling Native Executables: Version Differences

Invoking a native program (such as Python) differs from calling a PowerShell function/cmdlet. Measure the exact data received by the target program:

~~~powershell
$first = 'one two'
$empty = ''
$multiline = "line 1`nline 2"

& python -c 'import sys; print(repr(sys.argv[1:]))' `
    $first $empty $multiline
~~~

This snippet requires `python` on `PATH`. Python prints `sys.argv[1:]` so you can see whether empty elements or newlines survive.

**Important notes:**

- **PowerShell 7.3+** features improved native argument passing, with `$PSNativeCommandArgumentPassing` and modes such as `Standard`, `Windows`, and `Legacy`.
- **Windows PowerShell 5.1** and `Legacy` mode have historical differences when building command lines for native processes; empty strings or literal quotes may not be forwarded as intended.
- `cmd.exe`, `.bat` files, and certain native executables have custom parsers, so identical input strings may be processed differently.
- Not all versions have the native argument passing preference variable; measuring **inside the native process** is more reliable than inferring from the caller.

~~~powershell
$PSVersionTable.PSVersion
Get-Variable PSNativeCommandArgumentPassing -ErrorAction SilentlyContinue
~~~

### 18.1. `Start-Process -ArgumentList` Is Not Always Equivalent to an `argv` Array

`Start-Process -ArgumentList` accepts multiple strings, yet some implementations **join them into one command-line string** rather than strictly preserving element boundaries. You should therefore test quoting on the exact target runtime/OS and executable.

If a .NET application runs on a supported runtime, `System.Diagnostics.ProcessStartInfo.ArgumentList` allows adding individual arguments separately and is generally better suited to preserving boundaries. Still verify how the target program receives arguments.

Never use `Invoke-Expression` to "fix quoting": it turns data into new PowerShell code and introduces injection risks.

## 19. Windows CMD Is a Different Context

In `cmd.exe`, batch scripts typically receive parameters via `%1`, `%2`, and `%*`, but quoting and escaping differ from both Bash and PowerShell:

~~~bat
@echo off
echo First argument: [%1]
echo Second argument: [%2]
~~~

Differences to remember:

- `%1` may retain surrounding quotes in batch representation; modifiers like `%~1` are typically used to strip outer quotes when appropriate.
- `%`, `!`, `^`, `&`, `|`, `<`, and `>` carry syntactic meaning; *delayed expansion* also alters when certain expansions occur.
- On Windows, standard process-creation APIs accept one command-line string; the target program's runtime may parse that string into `argv` using its own rules.
- Batch files and native executables can process identical data differently. `%*` is not a full equivalent of `"$@"` in Bash.

Do not copy Bash syntax directly into CMD. In cross-platform workflows, construct parameters according to each shell/API interface and verify on the receiving side.

## 20. NUL Limitations and `argv` Size Limits

In standard POSIX interfaces, arguments are **NUL** (`\0`)-terminated strings. Consequently, an argument **can contain newlines**, yet **cannot contain an intact NUL byte**. Bash variables cannot hold NUL either. On Windows, NUL likewise terminates standard command-line string interfaces.

`argv` has size limits: too many arguments or overly long data can prevent process creation, such as `Argument list too long` on Unix-like systems. Combined `argv + environment` limits and kernel/runtime-specific caps can all apply.

| Need | Channel to Consider | Reason |
| --- | --- | --- |
| Single pathname, short options | Properly quoted/splatted `argv` | Clear boundaries |
| Moderate pathname list | Bash array or `"$@"` | Each name is one element |
| Huge file count | Streaming, `find -exec ... {} +`, or filesystem APIs | Avoids an oversized command line |
| Structured multi-line data | File or stdin with explicit parser | Do not use arbitrary newlines as delimiters |
| Binary data containing NUL | File, pipe, socket | Cannot travel intact through text arguments |
| Secrets/tokens | System-appropriate secret channel | `argv` can appear in logs/process listings |

Never enable shell tracing or dump all arguments if secrets are present. Program exit codes and stderr help debug without exposing sensitive values.

## 21. Diagnostic Checklist for Dropped or Split Arguments

When a program reports missing parameters, uses the wrong file, or receives corrupted data:

1. **Identify shell/version:** Bash, POSIX `sh`, PowerShell 5.1, PowerShell 7.x, or CMD.
2. **Count arguments at the receiver:** `$#`, `sys.argv`, `$args.Count`, or program API.
3. **Distinguish empty/unset/missing:** is there a length-`0` element or no element?
4. **Inspect actual whitespace:** spaces, tabs, LF, CRLF, control characters.
5. **Verify quoting:** are `"$value"`, `"$@"`, and `"${array[@]}"` used in the right places?
6. **Check for accidental splitting/globbing:** are variables expanded unquoted or `ls` output parsed?
7. **Check for re-parsing:** are `eval`, concatenated `sh -c`, `Invoke-Expression`, or `cmd /c` used?
8. **Check pipeline boundaries:** are filename lists split by newline?
9. **Check exit code and stderr:** shell syntax error, failed process launch, or application rejecting data?

Bash example calling Python solely to observe:

~~~bash
if ! command -v python3 >/dev/null 2>&1; then
    printf 'python3 not found in PATH\n' >&2
    exit 127
fi

python3 -c 'import sys; print(repr(sys.argv[1:]))' \
    'one two' '' $'line 1\nline 2'
~~~

If `python3` is available and invoked normally, the output is a list of **three strings**: a space-containing string, an empty string, and a newline-containing string.

For real path handling, you must also check source/destination, symlinks, permissions, and data-modification policies. **Quoting preserves argument boundaries but does not automatically guarantee a safe pathname.**

## 22. Practice Exercises

### Exercise A — Verbatim Forwarding

Write a Bash function `wrapper` calling `show_args` with the exact arguments `wrapper` receives:

~~~bash
wrapper() {
    show_args "$@"
}

wrapper 'file one.txt' '' $'note A\nnote B'
~~~

**Expected:** `argc=3`. Why is `show_args "$*"` wrong? Because it joins all elements into a single string.

### Exercise B — Zero Arguments vs. Empty Strings

~~~bash
set --
printf '%s\n' "$#"

set -- ''
printf '%s\n' "$#"

set -- ' '
printf '%s\n' "$#"
~~~

**Answer:** `0`, `1`, `1`. In the last case, the argument contains one space and is therefore non-empty.

### Exercise C — Filename Containing Spaces

~~~bash
input='./data/quarterly report.csv'
# Unsafe if using: process_file $input
~~~

**Answer:** `process_file "$input"` when the program expects one pathname. Verify file existence and handling policy before modifying data.

### Exercise D — Meaningful Empty Value

An application uses `--note ""` to explicitly clear a description field. Why might `${note:-default}` be wrong?

**Guidance:** `:-` replaces both unset and empty with the default. You must distinguish passing an empty argument from omitting the option.

### Exercise E — Files Containing Newlines

Why does `for file in $(find . -type f)` fail to preserve arbitrary filename lists?

**Guidance:** command substitution strips trailing newlines, and word splitting plus globbing break boundaries; use NUL or `find -exec ... {} +`.

### Exercise F — Empty Bash Array

~~~bash
a=()
b=('')

show_args "${a[@]}"
show_args "${b[@]}"
~~~

**Answer:** `0` arguments and `1` empty argument.

### Exercise G — PowerShell and Native Processes

From PowerShell, pass `'a b'`, `''`, and a string with a newline to Python. Observe the actual `sys.argv` received. Try comparing PowerShell 7.3+ with Windows PowerShell 5.1.

**Guidance:** native argument passing and handling of empty strings/quotes can vary by version. Base conclusions on the receiving process, not caller variables.

### Exercise H — Oversized Data

A script plans to pass a multi-megabyte JSON file as an argument. Name two risks and propose alternatives.

**Guidance:** `argv`/command-line size limits, and data exposure in process listings/logs; prefer stdin or a file with an appropriate parser and permissions.

## 23. Checklist Before Running Commands with Arguments

- [ ] Distinguished **no argument passed** from **one empty argument**?
- [ ] Paths and strings with whitespace properly quoted?
- [ ] Wrappers using `"$@"` or `argv` arrays, not merging with `"$*"`?
- [ ] Scripts checking `$#` before reading `$1`, `$2` under `set -u`?
- [ ] Decided whether empty strings are valid or must be rejected by business rules?
- [ ] Filename lists with newlines handled via NUL or filesystem APIs?
- [ ] No `eval`/`sh -c`/`Invoke-Expression` turning data into command code?
- [ ] Checked differences between PowerShell scripts/cmdlets and native executables?
- [ ] Observed argument count, lengths, and contents on the **receiving** side?
- [ ] Handled exit codes, stderr, and secret-exposure risks in logs?

**Conclusion:** spaces and newlines **can reside inside a single argument**; an empty string is also an argument when passed intentionally. The main issue is that **shell parsing, word splitting, and globbing** can alter boundaries before the program receives the data. In Bash, `"$1"`, `"$@"`, and `"${array[@]}"` preserve structure; in PowerShell, use strings/arrays and version-appropriate passing. Inspect arguments from the receiving program's side and choose files, stdin, or structured APIs for large or complex data.
