# Positional Parameters and Argument Count in Scripts

## 1. From the Command Line to Script Input Data

A script often needs to receive data at **invocation time** rather than hardcoding filenames, directories, or run modes in the source code. For example, a user wants to run the same script on two different files:

```bash
bash ./report.sh 'bao cao thang 1.csv' preview
bash ./report.sh 'bao cao thang 2.csv' verify
```

In each invocation, the script name and the values after it play different roles:

- `bash` is the program invoked by the shell to execute the script.
- `./report.sh` is the script file path passed to Bash.
- The two following strings are **arguments** passed into the script.
- In Bash, the script accesses input values through **positional parameters** such as `$1`, `$2`; the number of arguments is accessed via `$#`.

An **argument** is a value supplied by the caller; a **parameter** is the position or name used by the receiver to access that value. Another program may define parameters differently: PowerShell prefers a `param(...)` block with parameter names, types, and binding rules.

This lesson belongs to the **Parameters and Arguments** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module. Understanding how to receive, count, validate, and forward arguments accurately helps you write safe Bash/PowerShell scripts, manage paths with spaces, avoid quoting errors, control processes, and return testable exit codes.

### 1.1. Argument-Passing Model

```mermaid
flowchart TD
    A["User invokes script with arguments"] --> B["Calling shell parses quoting and expansions"]
    B --> C["Passes each argument with its own boundary"]
    C --> D["Script receives values"]
    D --> E["Checks count and contents"]
    E --> F["Processes or forwards safely"]
```

Key point: quoting is processed **on the caller's side** before the script receives parameters. The script does not verbatim receive the quote characters that merely served to group words in the original command; it receives the **argument values** and their corresponding boundaries.

## 2. Positional Parameters in Bash

Bash provides several special parameters:

| Syntax | Role |
| --- | --- |
| `$0` | The name used to invoke the script or shell; not part of the ordinary positional argument list. |
| `$1` to `$9` | The first through ninth arguments of the script or function in the respective context. |
| `${10}`, `${11}`, ... | The tenth argument onward; curly braces are required to delimit the parameter name. |
| `$#` | Current count of positional parameters, excluding `$0`. |
| `"$@"` | Expands all positional parameters into separate argument words, preserving boundaries. |
| `"$*"` | Joins positional parameters into a single word when double-quoted, using the first character of `IFS` as the delimiter if set. |
| `shift` | Drops the first parameter (or a specified number of leading parameters) and shifts remaining positions forward. |

In Bash, **a script's positional parameters start at `$1`**, while `$0` carries information about how the script/shell was invoked. Unlike arrays in many programming languages, do not treat `$0` as "the first element of the input list."

### 2.1. Reading Individual Parameters and Counting

Suppose you create `show-args.sh` with the following contents:

```bash
#!/usr/bin/env bash

printf 'Ten duoc dung de goi script: <%s>\n' "$0"
printf 'So doi so: %s\n' "$#"
printf 'Doi so 1: <%s>\n' "${1-}"
printf 'Doi so 2: <%s>\n' "${2-}"
```

Run from a Bash terminal:

```bash
bash ./show-args.sh 'bao cao.csv' verify
```

Sample output (`$0` depends on how it was invoked):

```text
Ten duoc dung de goi script: <./show-args.sh>
So doi so: 2
Doi so 1: <bao cao.csv>
Doi so 2: <verify>
```

The expression `"${1-}"` returns the value of the first argument if set, or an empty string if unset. This is helpful when merely inspecting parameters without triggering an error if the script enables `set -u`. In production scripts, you should **check the argument count** instead of silently accepting missing input.

### 2.2. The Tenth Parameter Requires Curly Braces

For ten or more arguments, write:

```bash
printf 'Doi so thu 10: <%s>\n' "${10-}"
printf 'Doi so thu 11: <%s>\n' "${11-}"
```

Do not write `$10` intending to read the tenth argument. In Bash, `$10` is interpreted as **`$1` concatenated with the character `0`**. Similarly, `$11` is not equivalent to `${11}`.

### 2.3. An Empty String Is Still an Argument

```bash
bash ./show-args.sh '' 'bao cao.csv'
```

Here `$#` equals **2**. The first argument is an empty string yet **was supplied**; the second argument is `bao cao.csv`.

This leads to a distinction between two questions:

1. "Did the caller pass an argument at this position?"
2. "Is the value of the argument at this position non-empty?"

For example, `[[ $# -ge 1 ]]` answers the first question, whereas `[[ -n $1 ]]` answers the second once `$1` has a value. Do not completely replace argument count checks with `-n`.

## 3. The Caller Determines Argument Boundaries via Quoting

Example:

```bash
bash ./show-args.sh bao cao.csv
bash ./show-args.sh 'bao cao.csv'
```

In the first call, the calling Bash parses `bao` and `cao.csv` into **two arguments**. In the second call, single quotes keep the entire string as **one argument**. Inside the script, the quotes used for word grouping are no longer part of the data.

Example passing a literal glob character:

```bash
bash ./show-args.sh '*.txt'
```

The script receives the string `*.txt`. Without quotes, the calling shell could expand the pattern into multiple filenames present in the working directory; the script's `$#` count could then increase and depend on directory state.

### 3.1. Quoting When *Reusing* Parameters Inside the Script

Even when the caller passes exactly one argument, the script still needs to quote it when using it:

```bash
path=$1
printf 'Mot doi so: <%s>\n' "$path"
```

If you omit quotes in `printf ... $path`, Bash may perform word splitting and filename expansion on the expanded value. Thus, **data that arrived with proper boundaries can be split again** inside the script.

Safe examples:

```bash
input_path=$1

if [[ -f $input_path ]]; then
    printf 'Tep ton tai: %s\n' "$input_path"
fi
```

Inside Bash's `[[ ... ]]` conditional, word splitting and pathname expansion do not occur as they do with ordinary command arguments, yet quoting values when passing them to external programs remains an essential habit.

## 4. Difference Between `"$@"` and `"$*"`

This is one of the most error-prone areas when writing scripts that accept multiple arguments.

Suppose a script is invoked with three arguments:

```bash
bash ./show-args.sh 'alpha beta' '' '*.csv'
```

All three are separate arguments, where the second is empty and the third contains a literal `*`.

### 4.1. `"$@"` Preserves Each Argument Independently

```bash
index=1
for arg in "$@"; do
    printf 'Doi so %s: <%s>\n' "$index" "$arg"
    index=$((index + 1))
done
```

With the three values above, the loop runs **three times**, including the iteration for the empty string:

```text
Doi so 1: <alpha beta>
Doi so 2: <>
Doi so 3: <*.csv>
```

When there are no arguments, `"$@"` expands to **no words**, so this `for` loop does not run. This is the right behavior for accurately forwarding an argument list.

### 4.2. `"$*"` Typically Merges Multiple Arguments into One String

```bash
for value in "$*"; do
    printf 'Chuoi gop: <%s>\n' "$value"
done
```

When there are three arguments, the loop typically runs only **once**, because `"$*"` joins the values into a single string. With the default `IFS`, spaces are used as the joiner, losing the distinction between a space inside an argument and a boundary between arguments.

Therefore, **do not use `"$*"` when you want to forward a parameter list while preserving individual elements**.

### 4.3. Unquoted `$@` Can Also Break Boundaries

```bash
# Should use:
some_function "$@"

# Avoid when wanting to preserve the list:
# some_function $@
```

In the unquoted form, data is subject to word splitting and filename expansion, losing the original boundaries. Although `"$@"` has special expansion behavior when placed inside double quotes, it is the proper syntax for passing multiple distinct arguments.

### 4.4. When You Need to Save the List for Later Use

Bash has arrays:

```bash
saved_args=( "$@" )
printf 'So phan tu da luu: %s\n' "${#saved_args[@]}"

for item in "${saved_args[@]}"; do
    printf 'Du lieu: <%s>\n' "$item"
done
```

Do not store all parameters in a single string variable and expect to split them back accurately on spaces. The list `'alpha beta'`, `''`, `'*.csv'` cannot be reliably reconstructed from a space-joined string.

## 5. Checking Counts: `$#`, Conditionals, and Exit Codes

A script should state clearly how many arguments it requires and how it handles missing or extra ones.

### 5.1. Requiring Exactly Two Arguments

```bash
#!/usr/bin/env bash

if (( $# != 2 )); then
    printf 'Cach dung: %s INPUT OUTPUT\n' "${0##*/}" >&2
    exit 2
fi

input_path=$1
output_path=$2
printf 'Input: <%s>; Output: <%s>\n' "$input_path" "$output_path"
```

In Bash, `(( ... ))` is an arithmetic context; `$#` is an integer counting the arguments. The script in this example **only prints information**; it does not copy or write files itself.

Conventions:

- If `$#` is not 2, print usage instructions to **stderr** using `>&2`.
- `exit 2` signals a command usage error under a common convention; programs may define their own error codes.
- `${0##*/}` extracts the final segment of the script name string for a cleaner message. `$0` is not counted in `$#`.
- Checking the count **before** using `$1` or `$2` is clearer, especially when the script enables `set -u`.

Do not confuse `$#` (argument count) with `$?` (exit code of the most recent command/pipeline). These two special parameters serve completely different purposes.

### 5.2. Minimum, Maximum, and Valid Ranges

```bash
# At least one argument:
if (( $# < 1 )); then
    printf 'Can it nhat 1 doi so\n' >&2
    exit 2
fi

# At most three arguments:
if (( $# > 3 )); then
    printf 'Chi cho phep toi da 3 doi so\n' >&2
    exit 2
fi
```

In real scripts, combine conditions into `(( $# < 1 || $# > 3 ))` when the valid range is 1–3. The `||` operator here is inside Bash's **arithmetic expression**; do not confuse it with `||` used to chain two commands outside arithmetic context.

### 5.3. Absent Arguments vs. Empty Arguments

In Bash, the following parameter expansions have different meanings:

| Syntax | When argument is unset | When argument was passed as an empty string |
| --- | --- | --- |
| `"${2-default}"` | Evaluates to `default` | Preserves empty string |
| `"${2:-default}"` | Evaluates to `default` | Evaluates to `default` |
| `"$2"` | May fail when `set -u` is enabled | Evaluates to empty string |

Example:

```bash
mode="${3:-preview}"
printf 'Che do: %s\n' "$mode"
```

If `$3` is unset or empty, `mode` receives `preview`. Choose `:-` only when **an empty string is also treated as no value provided**; if an empty string has its own meaning, use `-` and check the argument count first.

### 5.4. Counting Arguments Does Not Replace Content Validation

A script receiving exactly two parameters can still receive `''` and `''`. If non-empty paths are required, check explicitly:

```bash
if [[ -z $input_path || -z $output_path ]]; then
    printf 'Duong dan khong duoc rong\n' >&2
    exit 2
fi
```

Depending on the task, you also need to verify file existence, permissions, input format, option names, and relative/absolute paths. Quoting protects argument boundaries but **does not automatically validate data**.

## 6. `shift`: Processing Positional Parameters Sequentially

In Bash, `shift` removes the first positional parameter: the value at `$2` becomes `$1`, `$3` becomes `$2`, and `$#` decreases by one if enough parameters were present.

Example script invoked with three arguments `one`, `two`, `three`:

```bash
printf 'Truoc: so=%s, dau=%s\n' "$#" "${1-}"
shift
printf 'Sau mot shift: so=%s, dau=%s\n' "$#" "${1-}"
```

After `shift`, the argument count drops from 3 to 2, and the current first argument is `two`.

You can use `shift 2` to drop the first two parameters, but you must ensure enough parameters remain to be dropped. Do not run `shift` unconditionally on an empty list, especially when the script requires accurate error code handling.

### 6.1. Iterating Through a List Sequentially

```bash
while (( $# > 0 )); do
    current=$1
    printf 'Dang xu ly: <%s>\n' "$current"
    shift
done
```

The loop above only reads and prints each argument. Even though boundaries are preserved properly, `shift` **mutates the current positional parameter list**: after the loop, `$#` is 0. If you still need the original list later, save it first with `original_args=( "$@" )`.

### 6.2. The `--` Marker and Option Parsing

Many utilities use the convention `--` to mark the end of options, yet **a Bash script does not strip `--` automatically**. If the caller passes `--`, it remains a positional parameter; the script itself or its option parser must recognize and handle it.

Simple example:

```bash
while (( $# > 0 )); do
    case $1 in
        --)
            shift
            break
            ;;
        --verbose)
            printf 'Bat che do hien thong tin\n'
            shift
            ;;
        -*)
            printf 'Tuy chon khong ho tro: %s\n' "$1" >&2
            exit 2
            ;;
        *)
            break
            ;;
    esac
done
```

This is just one example of option-parsing logic; real programs may use `getopts` or an appropriate library/utility to handle complex parameter sets. Do not conflate **raw argument count** with **remaining argument count after option processing**.

## 7. Function Positional Parameters and Modifying Them with `set --`

### 7.1. Bash Functions Have Their Own Parameters During Invocation

```bash
show_pair() {
    printf 'Ham: %s doi so\n' "$#"
    printf 'A=<%s>; B=<%s>\n' "${1-}" "${2-}"
}

show_pair 'alpha beta' 'gamma'
```

When a function runs, its `$1`, `$2`, `$#`, and `"$@"` represent the **arguments passed to the function**, not automatically the script's original arguments. After the function returns, the caller's positional parameters are restored according to Bash rules.

If you want to forward all of the script's arguments cleanly to a function:

```bash
show_pair "$@"
```

If the script was invoked with more than two arguments, the function receives the entire list; `show_pair` above only prints the first two values.

### 7.2. `set --` Replaces the Current Positional Parameter List

```bash
set -- 'file one.txt' '' 'file three.txt'
printf 'So doi so moi: %s\n' "$#"

for item in "$@"; do
    printf '<%s>\n' "$item"
done
```

In Bash, `set -- ...` resets the positional parameters of the **current context**. It is useful when you want to normalize an argument list, but it can discard the old list if you do not save it beforehand.

Example saving and restoring in a Bash script:

```bash
saved=( "$@" )
set -- 'temporary' 'args'
printf 'Tam thoi: %s\n' "$#"
set -- "${saved[@]}"
printf 'Da khoi phuc: %s\n' "$#"
```

When experimenting interactively, avoid running `set --` carelessly if you want to keep your current shell's parameters. In a standalone script, changes do not propagate back to the parent shell process.

### 7.3. Script Name and the `bash -c` Case

```bash
bash -c 'printf "zero=<%s>; one=<%s>; count=%s\n" "$0" "$1" "$#"' marker 'hello world'
```

In this `bash -c` invocation, the string `marker` becomes `$0` of the child Bash, while `hello world` is `$1`, and `$#` is 1. Do not use `$0` as a verified file path; it reflects **how the shell was invoked**, which may differ from the physical path of a script or vary depending on how it is run.

## 8. Complete Bash Script: Validating Input Without Modifying Data

The following example presents a small command-line interface: it accepts a **source path**, a **destination path**, and an optional `--dry-run` flag. The script only prints the received information without reading or writing files. This is a safe pattern for testing argument reception and counting.

Save the contents as `preview-job.sh`:

```bash
#!/usr/bin/env bash

usage() {
    printf 'Cach dung: %s SOURCE DEST [--dry-run]\n' "${0##*/}" >&2
}

if (( $# < 2 || $# > 3 )); then
    usage
    exit 2
fi

source_path=$1
destination_path=$2

if [[ -z $source_path || -z $destination_path ]]; then
    printf 'SOURCE va DEST khong duoc rong\n' >&2
    usage
    exit 2
fi

if (( $# == 3 )) && [[ $3 != '--dry-run' ]]; then
    printf 'Tuy chon khong ho tro: <%s>\n' "$3" >&2
    usage
    exit 2
fi

printf 'So doi so da nhan: %s\n' "$#"
printf 'Nguon: <%s>\n' "$source_path"
printf 'Dich: <%s>\n' "$destination_path"

if (( $# == 3 )); then
    printf 'Che do: dry-run\n'
else
    printf 'Che do: preview\n'
fi
```

Test runs:

```bash
bash ./preview-job.sh 'bao cao goc.csv' 'ket qua.csv'
bash ./preview-job.sh 'bao cao goc.csv' 'ket qua.csv' --dry-run
```

The first command receives 2 arguments; the second receives 3. Both preserve the source string containing spaces thanks to quoting at the call site and when referencing variables in the script.

Test error paths non-destructively:

```bash
bash ./preview-job.sh 'chi co mot doi so'
bash ./preview-job.sh '' 'dich.csv'
bash ./preview-job.sh 'nguon.csv' 'dich.csv' --unknown
```

All of these invocations produce a usage or value error message and terminate with a non-zero exit code. In the calling shell session, save `$?` immediately after the failing command if you want to inspect the exit status; do not run another successful command before capturing it.

**Intentional limitation:** this is an example of a **parameter-receiving interface**, not a file-processing tool. When adding real operations, you must check permissions, file existence, destination paths, overwrite behavior, and child program exit codes.

## 9. PowerShell: `param(...)`, `$args`, and Named Parameters

PowerShell also accepts positional arguments, yet directly supports **named parameters**, **data types**, **switches**, **default values**, and binding rules. Do not mechanically translate `$1` or `$#` from Bash to PowerShell.

### 9.1. The `param(...)` Block in a PowerShell Script

Save the contents as `show-params.ps1`:

```powershell
param(
    [Parameter(Position = 0)]
    [string]$SourcePath,

    [Parameter(Position = 1)]
    [string]$DestinationPath,

    [switch]$DryRun
)

Write-Output "Nguon: <$SourcePath>"
Write-Output "Dich: <$DestinationPath>"
Write-Output "DryRun: $($DryRun.IsPresent)"
Write-Output "So tham so duoc bind tu loi goi: $($PSBoundParameters.Count)"
Write-Output "So doi so chua duoc bind: $($args.Count)"
```

In PowerShell, you can call it with positional arguments:

```powershell
./show-params.ps1 'bao cao goc.csv' 'ket qua.csv'
```

Or call it by name:

```powershell
./show-params.ps1 -DestinationPath 'ket qua.csv' -SourcePath 'bao cao goc.csv' -DryRun
```

The same script can accept values by name or by declared position (via `Position = 0` and `Position = 1`). With named parameters, **the order of appearance on the command line no longer determines which parameter an argument binds to**.

A script-level `param(...)` block must precede ordinary executable statements in the script, except for constructs allowed before it by the language such as comments or `using` statements. On Windows, the execution policy can affect whether `.ps1` files run; do not alter security policies just to bypass an error without identifying the root cause.

### 9.2. `$args.Count` Is Not Directly Equivalent to Bash's `$#`

In PowerShell, `$args` typically holds **arguments not bound to declared parameters** in an applicable script/function context. Therefore:

- `$args[0]` is the first element of the **unbound arguments list** if that list has elements.
- `$args.Count` counts the remaining elements in that list, **not necessarily all values the user passed**.
- When parameters are declared via `param(...)`, values bound to declared parameters are accessed through their corresponding **variable names**, such as `$SourcePath`.

Simple PowerShell function example:

```powershell
function Show-Remaining {
    param([string]$First)
    Write-Output "First: <$First>"
    Write-Output "Remaining count: $($args.Count)"
}

Show-Remaining 'mot' 'hai' 'ba'
```

In this simple function, the argument `mot` binds to `$First`, while `hai` and `ba` remain unbound, so `$args.Count` is 2. With **advanced functions** using `[CmdletBinding()]`, unmatched arguments may be rejected by binding rules rather than accepted as in a simple function.

If the goal is to ensure the interface receives exactly two required values, validate the **defined parameters** instead of relying on `$args.Count == 2`.

### 9.3. `$PSBoundParameters` Counts Parameters Bound from the Call

`$PSBoundParameters` is a dictionary showing which parameters were **explicitly bound** during the call to a script/function with a parameter block, whether passed positionally or by name.

If a script has a default parameter:

```powershell
param(
    [Parameter(Position = 0)]
    [string]$Mode = 'preview'
)

Write-Output "Mode = $Mode"
Write-Output "Nguoi goi co cung cap Mode? $($PSBoundParameters.ContainsKey('Mode'))"
```

When `Mode` is not passed, `$Mode` still holds the value `preview`, yet the dictionary **does not count that default parameter as supplied by the caller**. When you pass `-Mode verify` or supply a valid positional value, the dictionary records `Mode`.

Thus `$PSBoundParameters.Count` is not a clone of `$#` in Bash. It counts **bound parameter names**, and does not generally represent the raw command-line token or argument count.

### 9.4. Mandatory Parameters and Switches

PowerShell supports `[Parameter(Mandatory = $true)]` to mark a required parameter. In interactive sessions, PowerShell may **prompt the user to enter a value** rather than merely printing usage text, so in non-interactive automation you must design appropriate error reporting.

With a `[switch]$DryRun` flag, calling `-DryRun` enables the switch value. Checking `$DryRun.IsPresent` indicates the flag's presence in ordinary contexts; with an explicit assignment `-DryRun:$false`, the effective switch state is false. If you want logic to depend on whether it is on or off, you can check `if ($DryRun) { ... }` directly.

## 10. Complete PowerShell Script: Counting and Validating Inputs

The following example is equivalent **in interface goal** to the Bash example in Section 8, but uses PowerShell parameter binding. Save it as `preview-job.ps1`:

```powershell
param(
    [Parameter(Position = 0)]
    [string]$SourcePath,

    [Parameter(Position = 1)]
    [string]$DestinationPath,

    [switch]$DryRun
)

if ([string]::IsNullOrWhiteSpace($SourcePath) -or
    [string]::IsNullOrWhiteSpace($DestinationPath)) {
    [Console]::Error.WriteLine(
        'Cach dung: ./preview-job.ps1 SOURCE DEST [-DryRun]'
    )
    exit 2
}

if ($args.Count -gt 0) {
    [Console]::Error.WriteLine('Co doi so khong duoc nhan dien')
    exit 2
}

Write-Output "Nguon: <$SourcePath>"
Write-Output "Dich: <$DestinationPath>"
Write-Output "So tham so duoc bind: $($PSBoundParameters.Count)"
Write-Output "Che do DryRun: $([bool]$DryRun)"
```

Run from PowerShell:

```powershell
./preview-job.ps1 'bao cao goc.csv' 'ket qua.csv'
./preview-job.ps1 -SourcePath 'bao cao goc.csv' -DestinationPath 'ket qua.csv' -DryRun
```

The first command binds only two parameters; the second binds `DryRun` as well. Unlike Bash, **do not use `$args.Count` as the total parameter count** when a script has a `param(...)` block.

This example only prints information without modifying files. For advanced PowerShell scripts, you can use `ValidateNotNullOrEmpty`, `ValidateSet`, parameter sets, and structured error handling instead of writing all validation logic manually. If you need to support both Windows PowerShell 5.1 and PowerShell 7+, test the actual behavior across the versions your project commits to supporting.

## 11. Forwarding Arguments Between Scripts and Other Programs

### 11.1. In Bash: Use `"$@"`

If you need to forward **all original parameters** to a child Bash script:

```bash
# Parent script, illustrating when child.sh already exists:
bash ./child.sh "$@"
```

The `"$@"` syntax preserves both boundaries of arguments containing spaces and **empty arguments**. Avoid writing:

```bash
# Likely to lose boundaries, avoid using:
# bash ./child.sh $*
# bash ./child.sh "$*"
```

The first risks word splitting/globbing; the second typically merges the entire list into one argument instead of passing individual arguments.

When you need to prepend an argument to the list:

```bash
bash ./child.sh --preview "$@"
```

The child script receives `--preview` as its new first argument followed by the original values. Do not assume `--preview` is understood automatically by the shell; the child script's interface must support it.

### 11.2. PowerShell: Arrays and Splatting

In PowerShell, an array preserves individual values:

```powershell
$ForwardArgs = @('bao cao.csv', '', '*.txt')

# Target script must exist and accept the corresponding interface:
# & ./child.ps1 @ForwardArgs
```

When using `@ForwardArgs` in command-invocation position, PowerShell **splats** the array elements into separate arguments. You can use hashtable splatting to pass **named parameters**:

```powershell
$Options = @{
    SourcePath      = 'bao cao goc.csv'
    DestinationPath = 'ket qua.csv'
    DryRun          = $true
}

# & ./preview-job.ps1 @Options
```

Limitation to remember: how PowerShell passes arguments to **native executables** can vary by PowerShell version and how the Windows program parses its command line. Splatting and quoting help maintain structure within PowerShell, yet do not replace testing with the target program when handling quotes, empty arguments, or backslashes.

### 11.3. Untrusted Data Should Not Become Shell Code

Suppose a user-supplied filename contains spaces, `*`, `;`, or `$`. Do not build a string and ask the shell to re-parse it:

```bash
# Wrong approach when data may be untrusted:
# eval "some_tool $1"
```

Instead, invoke a verified program and pass **individual argument values**:

```bash
# Structural illustration; some_tool must be a verified program:
# some_tool -- "$1"
```

The `--` marker is supported by many utilities to mark the end of options; **not every program supports it**, so you must check the target interface. If sensitive information is passed via the command line, note that on many systems process arguments can be observed by administrative/monitoring mechanisms; use stdin or a dedicated secret-delivery channel when appropriate.

## 12. Comparison Table and Common Pitfalls

| Need | Bash | PowerShell |
| --- | --- | --- |
| Get first positional argument | `$1` | `$args[0]` **only if unbound**; prefer a declared parameter like `$SourcePath` |
| Get tenth positional argument | `${10}` | Use a declared parameter with `Position` or the appropriate array element in context |
| Count all current positional arguments | `$#` | No exact automatic variable equivalent when using parameter binding |
| Iterate preserving each argument's boundary | `for x in "$@"` | Arrays, `foreach`, and splatting as appropriate |
| Save argument list | `saved=( "$@" )` | `$saved = @($args)` when handling unbound arguments |
| Count bound parameters | Must parse manually if using named options | `$PSBoundParameters.Count` |
| Shift leading parameters | `shift` | No direct shift equivalent for `param(...)`; operate on arrays or design explicit binding |
| Reset positional parameters | `set -- ...` | Replace array contents or declared variables as needed |

Common mistakes and how to prevent them:

1. **Mistaking `$0` for the first argument:** in Bash, `$1` is the first argument passed by the caller to the script.
2. **Using `$10`:** Bash interprets it differently from `${10}`.
3. **Using `"$*"` for forwarding:** it can merge multiple arguments into one string; use `"$@"`.
4. **Omitting quotes when using arguments:** values passed accurately can still be split again inside the script.
5. **Checking `-n $1` instead of `$#`:** fails to distinguish an absent argument from an argument passed as an empty string.
6. **Calling `shift` beyond the current parameter count:** leads to errors and makes parameter handling unpredictable.
7. **Assuming PowerShell `$args.Count` counts all inputs:** declared parameters that have already been bound are not in this list.
8. **Using bound parameter count to measure raw arguments:** `$PSBoundParameters.Count` does not count default values not supplied by the caller.
9. **Concatenating strings to re-execute via the shell:** data can be interpreted as syntax, breaking boundaries or causing unintended execution.

## 13. Practice Exercises and Answers

### Exercise A — Counting Empty Arguments Accurately

Run:

```bash
bash ./show-args.sh 'bao cao.csv' '' '*.csv'
```

**Question:** What is `$#`, and what is the value of `$2`?

**Answer:** `$#` equals **3**; `$2` is an **empty string**. Two adjacent single quotes on the caller side create an argument of length 0; it is still counted.

### Exercise B — The Tenth Parameter

```bash
set -- a b c d e f g h i j
printf 'Ten=%s; Nhan=%s\n' "$10" "${10}"
```

**Answer:** `Ten=a0; Nhan=j`. `$10` concatenates `$1` with the character `0`, whereas `${10}` reads the actual tenth argument. Only practice `set --` inside a script or test shell because it alters the current positional parameters.

### Exercise C — Preserving List Boundaries

```bash
set -- 'mot hai' '' 'ba'
for arg in "$@"; do
    printf '<%s>\n' "$arg"
done
```

**Answer:** the loop prints three lines: `<mot hai>`, `<>`, `<ba>`. If you replace `"$@"` with `"$*"`, the loop with default `IFS` will no longer have three corresponding iterations.

### Exercise D — How Does `shift` Behave?

```bash
set -- red green blue
shift
printf 'Count=%s; First=%s\n' "$#" "$1"
```

**Answer:** `Count=2; First=green`. `shift` discards `red` and moves the remaining parameters forward by one position.

### Exercise E — Distinguishing PowerShell `$args` and Named Parameters

```powershell
function Show-Input {
    param([string]$Name = 'guest')
    Write-Output "Name=$Name"
    Write-Output "ArgsCount=$($args.Count)"
    Write-Output "BoundCount=$($PSBoundParameters.Count)"
}

Show-Input -Name Lan
```

**Answer:** typically prints `Name=Lan`, `ArgsCount=0`, `BoundCount=1`. The value `Lan` binds to the parameter named `Name`; it does not belong to the unbound `$args` list.

### Exercise F — Are Default Parameters Counted as Caller-Supplied?

```powershell
function Show-Mode {
    param([string]$Mode = 'preview')
    Write-Output "Mode=$Mode"
    Write-Output "Duoc cung cap? $($PSBoundParameters.ContainsKey('Mode'))"
}

Show-Mode
```

**Answer:** `Mode=preview` and `Duoc cung cap? False`. A parameter initialized with its default value does not automatically appear in `$PSBoundParameters` when the caller did not supply it.

## 14. Checklist for Designing Reliable Script Interfaces

Before considering an argument-handling script complete, check:

- **Input contract:** how many values does the script require, which are mandatory, which are optional, and are there named parameters?
- **Counting and validation:** is the argument count checked **before use**; are empty, missing, extra, or invalid arguments handled distinctly?
- **Quoting and forwarding:** do filenames containing spaces, wildcards, special characters, and empty strings preserve their boundaries?
- **Mutating parameters:** does `shift` or `set --` lose the original list? Do you need to save an array first?
- **Shell differences:** Bash uses `$#` and `"$@"`, while PowerShell has `param(...)`, `$args`, and `$PSBoundParameters`; does the code match the target shell's semantics?
- **Errors and observability:** are usage errors written to stderr with appropriate exit codes, and do logs avoid recording sensitive data?
- **Safety:** is data passed as arguments/objects rather than concatenated into a command string and re-parsed?

Conclusion: **positional parameters are not just a way to grab strings from the command line, but a data contract between caller and script**. In Bash, remember the first argument is `$1`, the current count is `$#`, and `"$@"` preserves each argument when iterating or forwarding. In PowerShell, prefer explicit `param(...)` declarations and distinguish `$args.Count` from `$PSBoundParameters.Count`. Combining count checks, quoting, variable scoping, and proper exit codes makes scripts easier to use, easier to test, and less error-prone during automation.
