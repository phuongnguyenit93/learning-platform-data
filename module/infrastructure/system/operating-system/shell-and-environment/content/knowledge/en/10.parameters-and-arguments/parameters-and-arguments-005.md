# Shifting Parameters with `shift` and Option Parsing

> **Chapter:** Parameters and Arguments  
> **Goal:** Read the argument list received by a shell/script, use `shift` to consume positional parameters sequentially, and build testable command-line option parsers. This article focuses on **POSIX sh** (applicable to many Bash scenarios) and contrasts it with **PowerShell**'s `param` / parameter binding system, enabling learners to automate tasks without losing space-containing data or mistaking options for filenames.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish script/function **parameters**, call-site **arguments**, **options**, **option values**, and **positional arguments**.
2. Explain `$0`, `$1`, `$2`, `$#`, `"$@"`, `"$*"`, `$?`, and `shift [n]` in POSIX shells.
3. Predict the effect of `shift` on positional parameters, know when not to call `shift 2`, and avoid infinite loops.
4. Write a `while` + `case` parser for `-v`, `--verbose`, `--mode VALUE`, `--mode=VALUE`, `--help`, and the `--` separator.
5. Use `getopts` in POSIX sh to handle **short options**, required arguments, invalid options, `OPTARG`, `OPTIND`, and shifting the remaining list afterward.
6. Distinguish `getopts` from the `getopt` utility and from PowerShell parameter binding.
7. Produce usage/error messages with clear exit codes, and test missing parameters, paths starting with `-`, empty values, and arguments containing spaces.
8. Self-test using a mock CLI that modifies no real files, then apply the design to scripts and CI.

**Prerequisites:** Ability to invoke shell scripts, write `if`, `case`, `while`, quote variables in Bash/POSIX, and tell whether you are running `sh` or PowerShell. The labs below do not require administrator privileges.

## 2. Reading CLI Invocation Structure Correctly

Suppose the program `inspect.sh` is invoked with:

~~~sh
sh ./inspect.sh --verbose --mode scan -- "my report.txt"
~~~

We can read it as follows:

~~~text
sh ./inspect.sh --verbose --mode scan -- "my report.txt"
|    |           |         |    |    |  |
|    |           |         |    |    |  +-- one positional argument (filename)
|    |           |         |    |    +----- end-of-options marker
|    |           |         |    +---------- value for --mode
|    |           |         +--------------- option requiring one value
|    |           +------------------------- Boolean flag
|    +------------------------------------- script file to execute
+------------------------------------------ invoked shell
~~~

A **parameter** is the name/position a script uses to receive input. An **argument** is the actual value provided by the caller. An **option** is usually an argument following a program-defined syntax convention, such as `--mode` or `-v`. The shell preserves argument boundaries; the program/script itself **decides** what `--mode` means.

| Concept | Example | Who Determines Meaning |
|---|---|---|
| Script name | `./inspect.sh` | Shell/OS resolves path and interpreter. |
| Valueless flag | `--verbose` | `inspect.sh`'s parser. |
| Option with value | `--mode scan` | Parser must read **two** consecutive arguments. |
| Joined-value form | `--mode=scan` | Parser must handle it explicitly or via a library. |
| Stop-parsing marker | `--` | CLI convention; script must handle it properly. |
| Positional argument | `"my report.txt"` | Script defines this position as the file/input. |

Not every program supports `--`, `--long-option`, or `--key=value`; these are common conventions, not rules automatically enforced by the shell on every CLI.

## 3. Positional Parameters in POSIX sh/Bash

In a shell script, **positional parameters** initially hold the arguments passed when invoking the script. For example:

~~~sh
sh ./inspect.sh alpha "two words" ""
~~~

If `inspect.sh` contains:

~~~sh
printf 'script=%s\n' "$0"
printf 'count=%s\n' "$#"
printf 'first=<%s>\n' "$1"
printf 'second=<%s>\n' "$2"
printf 'third=<%s>\n' "$3"
~~~

The output is essentially:

~~~text
script=./inspect.sh
count=3
first=<alpha>
second=<two words>
third=<>
~~~

The value of `$0` depends on how the script was invoked; it is not necessarily an absolute path. The empty string `""` is still **one argument**, so `$#` equals 3 rather than 2.

### 3.1. Parameter Reference Table

| Syntax | Meaning | Key Notes |
|---|---|---|
| `$0` | Script name/invocation string or shell name depending on context. | Not altered by `shift`. |
| `$1`, `$2`... | First, second... positional parameter. | Always quote when using as an argument: `"$1"`. |
| `$#` | Current count of positional parameters. | Changes after `shift` or `set --`. |
| `"$@"` | Each positional parameter as a **separate argument**, preserving empty values. | Typically used when forwarding the entire list. |
| `"$*"` | Joins positional parameters into **one string**, separated by the first character of `IFS`. | Do not substitute for `"$@"` when boundaries must be kept. |
| `$?` | Exit status of the most recent command/pipeline per shell rules. | Read immediately when needed; not the parameter count. |
| `set -- ...` | Resets the positional parameter list in the current scope. | Useful for creating labs without a script file. |

In POSIX shells, parameters from the 10th onward must use curly braces to avoid ambiguity:

~~~sh
(
    set -- a b c d e f g h i j
    printf 'tenth=%s\n' "${10}"
)
~~~

Output is `tenth=j`. Writing `$10` is normally parsed as `$1` followed by the character `0`, **not** the tenth parameter.

### 3.2. Preserving Argument Count with `"$@"`

~~~sh
(
    set -- "a b" "" "file [draft].txt"
    printf 'count=%s\n' "$#"
    printf '<%s>\n' "$@"
)
~~~

Output:

~~~text
count=3
<a b>
<>
<file [draft].txt>
~~~

If you replace `"$@"` with `$*` or unquoted `$@`, the shell may split/join values on `IFS` and perform pathname expansion; you could lose empty arguments or change the argument count. **An argument list is a structured collection**, not a string to join and arbitrarily re-split.

## 4. `shift`: Consuming Parameters from the Front of the List

### 4.1. Effect of `shift`

In POSIX shells, `shift` is a shell builtin. With no numeric argument, it shifts by one position: it drops the current `$1`, moves `$2` into `$1`, and decrements `$#` by one. `shift n` shifts `n` positions when valid.

~~~sh
(
    set -- alpha "two words" gamma

    printf 'before: count=%s first=<%s> second=<%s>\n' "$#" "$1" "$2"
    shift
    printf 'after 1: count=%s first=<%s> second=<%s>\n' "$#" "$1" "$2"
    shift 2
    printf 'after 2: count=%s\n' "$#"
)
~~~

Output:

~~~text
before: count=3 first=<alpha> second=<two words>
after 1: count=2 first=<two words> second=<gamma>
after 2: count=0
~~~

Diagram:

~~~text
Initially:  $1=alpha      $2="two words"  $3=gamma  $#=3
                  |
                shift
                  v
After 1:    $1="two words"  $2=gamma                 $#=2
                  |
                shift 2
                  v
After 2:    (no positional parameters left)          $#=0
~~~

`shift` **does not change `$0`**, does not delete files or objects referenced by parameter values, and does not automatically know which parameters are options. It only alters the positional parameter list in the running shell context.

### 4.2. Do Not Shift Past the Available Parameters

If only one parameter remains and you call `shift 2`, you exceed the list. Error/exit behavior varies across shells; never rely on a shell "staying silent" or "ignoring" it.

~~~sh
if [ "$#" -lt 2 ]; then
    printf '%s\n' 'ERROR: two arguments are required' >&2
    exit 2
fi

first=$1
second=$2
shift 2
~~~

The snippet above is for use inside a **script**: only run `shift 2` after confirming at least two arguments exist, and report errors with a non-zero exit code. In interactive labs, wrap code containing `exit` inside a subshell so you do not close your active shell session.

### 4.3. `shift` Inside Functions and Scripts

In POSIX sh, when calling a function with arguments, the function receives a **temporary positional parameter set**; when the function returns, the caller's positional parameters are restored:

~~~sh
(
    consume_one() {
        printf 'function before=<%s>\n' "$1"
        shift
        printf 'function after=<%s>\n' "$1"
    }

    set -- caller-first caller-second
    consume_one function-first function-second
    printf 'caller still=<%s>\n' "$1"
)
~~~

Output:

~~~text
function before=<function-first>
function after=<function-second>
caller still=<caller-first>
~~~

If a function is called **without arguments**, rules and compatibility of the target shell must be considered; for clarity, parser examples in this lesson explicitly pass `"$@"` from the caller when a function should process the current list.

A script invoked with `sh script.sh` runs in its own shell process, so modifying parameters inside the script does not alter the parent shell's parameter list.

## 5. Simple Pattern: Reading Each Argument with `while` + `shift`

A sequential loop:

~~~sh
(
    set -- alpha "two words" ""

    while [ "$#" -gt 0 ]; do
        printf 'next=<%s>\n' "$1"
        shift
    done
)
~~~

Output:

~~~text
next=<alpha>
next=<two words>
next=<>
~~~

Execution flow:

~~~text
Check $# > 0 ?
      |
      +-- No --> End
      |
      +-- Yes --> Process "$1"
                      |
                      v
                    shift
                      |
                      +--------> Loop back to check $#
~~~

### 5.1. Avoiding Infinite Loops

In a `while [ "$#" -gt 0 ]` parser, **every branch that continues the loop** must reduce the parameter count or break/exit. If a `case` branch forgets `shift`, it may re-process the exact same `$1` forever.

For valueless options like `-v`, typically use `shift`. For options requiring a following value like `--mode scan`, verify two parameters remain and then use `shift 2`.

### 5.2. Why Not Use `for arg in $@`?

Example:

~~~sh
for arg in "$@"; do
    printf '<%s>\n' "$arg"
done
~~~

`for` works very well when you **only need to iterate** without consuming extra arguments per option. However, when `--mode` must pull **its value from the next parameter**, a `while` + `shift` loop is usually much easier to express.

When using unquoted `for arg in $@`, values with spaces and globs can be mangled. Always use `"$@"` as shown.

## 6. Writing a `while` + `case` Parser Manually

Suppose a CLI permits:

~~~text
inspect.sh [-v|--verbose] [--mode check|scan] [--] FILE
~~~

Contract:

- `-v` / `--verbose`: Boolean flag, takes no value.
- `--mode check` or `--mode=scan`: selects one of two modes.
- `-h` / `--help`: prints usage and exits successfully.
- `--`: stops option recognition; all remaining values are treated as positional.
- `FILE`: exactly **one** positional argument, which may contain spaces or start with `-`.
- Syntax/input error: print message to stderr and return exit code `2`.
- Script only **prints simulated information**; it does not read/write user files.

### 6.1. Complete POSIX sh Script

~~~sh
#!/bin/sh
# inspect.sh: parse options for training; does not read the input file.

usage() {
    printf 'Usage: %s [-v|--verbose] [--mode check|scan] [--] FILE\n' "$0"
}

die() {
    printf 'ERROR: %s\n' "$1" >&2
    usage >&2
    exit 2
}

verbose=no
mode=check

while [ "$#" -gt 0 ]; do
    case $1 in
        -h|--help)
            usage
            exit 0
            ;;
        -v|--verbose)
            verbose=yes
            shift
            ;;
        --mode)
            [ "$#" -ge 2 ] || die 'missing value after --mode'
            mode=$2
            shift 2
            ;;
        --mode=*)
            mode=${1#--mode=}
            shift
            ;;
        --)
            shift
            break
            ;;
        -*)
            die 'unknown option (use -- before a filename starting with -)'
            ;;
        *)
            break
            ;;
    esac
done

case $mode in
    check|scan) ;;
    *) die 'mode must be check or scan' ;;
esac

[ "$#" -eq 1 ] || die 'exactly one FILE argument is required'
file=$1
[ -n "$file" ] || die 'FILE must not be empty'

printf 'mode=%s\n' "$mode"
printf 'verbose=%s\n' "$verbose"
printf 'file=<%s>\n' "$file"
exit 0
~~~

In this example, `case $1 in` inspects the **first remaining word**; each branch decides whether to consume one or two parameters, or exit the loop. `--mode=*` is a `case` pattern; `${1#--mode=}` uses **parameter expansion** to strip the `--mode=` prefix from the argument string itself without using `eval`.

### 6.2. Individual Invocations and Output

~~~sh
sh ./inspect.sh --verbose --mode scan -- "my report.txt"
sh ./inspect.sh -v --mode=check -- "-draft.txt"
sh ./inspect.sh --help
~~~

The first two calls produce respectively:

~~~text
mode=scan
verbose=yes
file=<my report.txt>
mode=check
verbose=yes
file=<-draft.txt>
~~~

The third command prints usage instructions and exits with code `0`.

The script above intentionally **stops parsing options at the first positional argument**. For example, `sh ./inspect.sh report.txt --verbose` is rejected because two positional arguments remain, rather than silently treating `--verbose` as a flag. If a CLI needs options in arbitrary positions, you must design explicit rules rather than inserting `shift` carelessly.

### 6.3. Why Is `--mode=` Still Rejected?

The `--mode=*` branch accepts `--mode=` as well and strips the portion after the equals sign into an **empty string**. After parsing, `case $mode in check|scan)` does not match, so the script reports an error. Validating each value is a **separate** step from consuming enough tokens.

## 7. The `--` Marker, Values Starting with `-`, and Common Errors

### 7.1. `--` Stops Option Parsing

In the example:

~~~sh
sh ./inspect.sh --mode scan -- "-report.txt"
~~~

After reading `--`, the parser runs `shift` and `break`. From there on, `-report.txt` is the **positional `FILE` argument**, not an unknown option.

The need for `--` arises from a practical reality: operating systems allow filenames starting with a hyphen on many systems, while many CLIs use a leading hyphen to introduce options.

### 7.2. Option Values Can Also Start with a Hyphen

For example, `--limit -3` might be an option `--limit` with value `-3`. In a hand-written parser, after recognizing `--limit` and confirming a second parameter exists, you can **read `"$2"` verbatim as the value**, without assuming every string starting with `-` is a new option.

However, you must **validate the value** using that option's own rules. If `--limit` only accepts non-negative integers, then `-3` must be rejected by `--limit`'s semantics, not because of token-boundary confusion.

### 7.3. Distinguishing Missing Value vs. Empty Value

~~~sh
sh ./inspect.sh --mode
sh ./inspect.sh --mode ""
sh ./inspect.sh --mode=
~~~

- The first command **is missing an argument** after `--mode`: the parser detects `$# < 2`.
- The latter two commands **supply a value that is empty**: the parser still reads an argument or the part after `=`; the `check|scan` validation rejects it.

Distinguishing these cases improves error messages, especially when an application has options where an empty value is valid.

### 7.4. The Parser's `--` vs. a Child Program's `--`

In a shell script, `--` is not magic handled globally by the shell. The **script's own parser** must consume it. If the script subsequently invokes another program, that child program has **its own** option rules; you cannot assume that because the script accepted `--`, downstream commands are automatically safe when a filename starts with `-`.

For example, when a tool supports `--` like `grep`, you can use `grep -F -- "$pattern" "$file"` to separate `grep`'s options from data. Yet not every tool supports this sentinel.

## 8. `getopts`: POSIX Short-Option Parser

When a CLI has **short** options like `-v`, `-o FILE`, and `-h`, POSIX shells provide the `getopts` builtin to avoid writing per-flag boilerplate.

### 8.1. Sample Program Using `getopts`

~~~sh
#!/bin/sh
# short-options.sh

usage() {
    printf 'Usage: %s [-v] [-o OUTPUT] [--] INPUT\n' "$0"
}

verbose=no
output=
OPTIND=1

while getopts ':vo:h' option; do
    case $option in
        v)
            verbose=yes
            ;;
        o)
            output=$OPTARG
            ;;
        h)
            usage
            exit 0
            ;;
        :)
            printf 'ERROR: option -%s requires a value\n' "$OPTARG" >&2
            exit 2
            ;;
        \?)
            printf 'ERROR: unknown option -%s\n' "$OPTARG" >&2
            exit 2
            ;;
    esac
done

shift "$((OPTIND - 1))"

if [ "$#" -ne 1 ]; then
    usage >&2
    exit 2
fi

input=$1
printf 'input=<%s>\n' "$input"
printf 'output=<%s>\n' "$output"
printf 'verbose=%s\n' "$verbose"
~~~

Example:

~~~sh
sh ./short-options.sh -v -o "results.txt" -- "my file.txt"
~~~

Output:

~~~text
input=<my file.txt>
output=<results.txt>
verbose=yes
~~~

### 8.2. Reading the Optstring `:vo:h`

| Part | Meaning |
|---|---|
| Leading `:` | Selects POSIX `getopts`'s **silent error reporting mode**, letting the script print its own error messages. |
| `v` | Option `-v` takes no argument. |
| `o:` | Option `-o` requires one argument; `getopts` places the value into `OPTARG`. |
| `h` | Option `-h` takes no argument. |

In silent mode, an **invalid** option normally places `?` into `option` and the offending option character into `OPTARG`. When an option requiring a value is missing its argument, `option` is `:` and `OPTARG` holds that option character.

### 8.3. `OPTIND` Removes Already-Parsed Arguments

`OPTIND` is a 1-based index maintained by `getopts`. After the loop, the statement:

~~~sh
shift "$((OPTIND - 1))"
~~~

removes the arguments already consumed by `getopts` from the front of the list; what remains are positional arguments, including any values after `--`. At this point `$1` in the example represents `INPUT`.

If a parser needs to run multiple times on different lists within a single session, understand your shell's `OPTIND` state rules; reset `OPTIND=1` before a new pass in appropriate POSIX situations. Details around resetting with other values or using `getopts` inside functions can vary by shell.

### 8.4. `getopts` Is Not `getopt`

`getopts` is the **POSIX-standard shell builtin** for reading short options. `getopt` can be an external utility with multiple implementation variants (such as versions supporting long options) that do not share an identical interface across all systems.

Do not rely on POSIX `getopts` to understand `--verbose` or `--output=file` out of the box. If a CLI needs **long options**, write an explicit `while`/`case` parser, or use a parser library suited to the environment and verified for compatibility.

### 8.5. Scope of `getopts`

`getopts` handles `-v`, `-o file`, and bundled short options such as `-vofile` according to the optstring rules. It does not automatically verify that a filename exists, that the output value is valid, that filenames do not leak secrets, or that business rules are satisfied. Those checks remain the script's responsibility.

## 9. Choosing a Hand-Written Parser vs. `getopts`

| Requirement | `while` + `case` | POSIX `getopts` |
|---|---|---|
| Short flags `-v`, `-h` | Handled manually. | Built-in support. |
| Short option taking value `-o FILE` | Requires checking `$2` and `shift 2`. | `getopts` places value in `OPTARG`. |
| Bundled short flags `-abc` | Must write custom rules to support. | Handled per optstring. |
| Long options `--verbose` | Easy to support with `case` branches. | No portable long-option support. |
| `--mode=value` form | Use `--mode=*` pattern and parameter expansion. | Not a standard POSIX `getopts` feature. |
| `--` marker | Requires `shift; break`. | Recognized to end option parsing. |
| Custom error messages | Fully controlled by the script. | Silent mode available with leading `:` in optstring. |
| Step-by-step auditability | Explicit per-`shift` and per-case logic. | Concise, though requires understanding `OPTIND`. |
| Portability | Can stay portable using POSIX syntax. | Builtin `getopts` itself is part of POSIX. |

**Selection rule:** Small CLIs with long options are often clearer with `while` + `case`. Portable CLIs using only short options should consider `getopts`. For large CLIs with many nested options or subcommands, use a documented, testable parser library instead of growing a manual parser indefinitely.

### 9.1. Do Not Mix POSIX `getopts` with Bash-Only Conveniences

Bash offers convenient syntax like arrays and `[[ ... ]]`, whereas the main examples here use `[ ... ]`, `case`, `shift`, and `getopts` suitable for POSIX-compliant shells. If a script has a `#!/bin/sh` shebang, do not slip in Bash-specific `args=(...)` arrays or operators.

Some environments ship an external `getopt` **utility** capable of handling long options, yet GNU, BSD, and other implementations differ. To use it, verify the specific tool and platform rather than assuming `getopt` equals builtin `getopts`.

### 9.2. CLI Conventions Must Be Consistent

Before writing a parser, decide:

1. Are options allowed after positional arguments?
2. Can flags be bundled such as `-vv`?
3. Is `--key=value` supported?
4. If an option appears multiple times, **keep the last value**, accumulate, or report an error?
5. Is `--` required when a filename starts with `-`?
6. Which options are mandatory, which values can be empty, and which data types are valid?
7. Does the command have subcommands like `tool scan` and `tool check`?

The example script in Section 6 chooses simplicity: it accepts flags before `FILE`, does not bundle `-vv`, permits `--mode=VALUE`, and keeps the last `--mode` if repeated. That is the **example's contract**, not a mandatory requirement for every CLI.

## 10. Validating Inputs After Parsing

A parser succeeding **syntactically** does not prove values are **semantically** valid.

### 10.1. Checking for the Exact Positional Argument Count

~~~sh
if [ "$#" -ne 1 ]; then
    printf '%s\n' 'ERROR: exactly one input path is required' >&2
    exit 2
fi

input=$1
~~~

In this example, only one positional argument remains after option processing. **Do not access `"$1"` before knowing `$#` meets the required count**, especially when the script enables unset-variable checking such as `set -u`.

### 10.2. Validating Value Format

If a `--retries` option allows only non-negative integers, validate it in POSIX shell with:

~~~sh
case $retries in
    ''|*[!0-9]*)
        printf '%s\n' 'ERROR: retries must be a non-negative integer' >&2
        exit 2
        ;;
esac
~~~

The pattern checks for **decimal digit characters**, without capping maximum value, overflow, or retry policy. If converting to arithmetic operations, validate the allowed range first; do not assume an all-digit string is safe for every arithmetic operation if it is excessively long.

### 10.3. Checking Allowed Set Membership

~~~sh
case $mode in
    check|scan|report) ;;
    *)
        printf '%s\n' 'ERROR: unsupported mode' >&2
        exit 2
        ;;
esac
~~~

For arbitrary user-supplied values, avoid printing raw untrusted input to public logs: it may contain newlines, control characters, or sensitive data. Print normalized messages or validated data only.

### 10.4. Filenames Starting with a Hyphen Need an Extra Layer of Protection

Your parser may have safely received `-report.txt` after `--`, yet when your script invokes another program, **that child program** can still interpret `-report.txt` as one of its options.

If the target tool supports it:

~~~sh
grep -F -- "$pattern" "$file"
~~~

Here `--` belongs to **`grep`'s interface**; it is not automatically inherited from the `--` your script's parser consumed. For tools lacking `--` support, you may need to normalize into a safe path—such as prepending `./` to relative names starting with a hyphen—or use a file-handling API instead of a CLI.

### 10.5. Sensitive Configuration Data Should Not Be in `argv`

When passing tokens/passwords, putting the value directly in `--password SECRET` can expose it via shell history, process argument listings, or launcher logs. Proper quoting only preserves argument boundaries; it **does not make arguments a secret channel**. Prefer a secret manager, credential store, stdin, or tool-supported method after reviewing permissions and security boundaries.

## 11. PowerShell: Using `param` and Parameter Binding Instead of `shift`

PowerShell does not follow the POSIX sh `shift` parser model. In PowerShell scripts/functions, you should normally **declare parameters** and let the PowerShell binder assign values, convert types, validate, and report errors.

### 11.1. PowerShell Script with Named and Positional Parameters

~~~powershell
# Inspect.ps1
param(
    [switch]$Help,
    [switch]$VerboseMode,

    [ValidateSet('check', 'scan')]
    [string]$Mode = 'check',

    [Parameter(Position = 0)]
    [string]$FilePath
)

if ($Help) {
    Write-Output 'Usage: ./Inspect.ps1 [-VerboseMode] [-Mode check|scan] -FilePath PATH'
    exit 0
}

if ([string]::IsNullOrWhiteSpace($FilePath)) {
    [Console]::Error.WriteLine('ERROR: FilePath is required')
    exit 2
}

Write-Output "mode=$Mode"
Write-Output "verbose=$([bool]$VerboseMode)"
Write-Output "file=<$FilePath>"
exit 0
~~~

Sample invocations:

~~~powershell
& './Inspect.ps1' -VerboseMode -Mode scan -FilePath 'my report.txt'
& './Inspect.ps1' -Mode check 'my report.txt'
& './Inspect.ps1' -Help
~~~

Output of the first invocation:

~~~text
mode=scan
verbose=True
file=<my report.txt>
~~~

**Explanation:**

- `[switch]$VerboseMode` is a Boolean flag type; normally no extra value follows the flag name.
- `[string]$Mode` is a string parameter defaulting to `check`; `[ValidateSet(...)]` enforces membership in the allowed set.
- `$FilePath` can be passed by parameter name or position `0`.
- `$Help` is a parameter **explicitly declared by the script**, not automatically identical on every PowerShell command.

Unlike the POSIX example, the PowerShell binder may reject an unknown parameter or an out-of-set `Mode` **before the script body runs**, so binding error codes/message formats can differ from your custom `exit 2` branch.

### 11.2. `$args` Is Not `"$@"` or `$#`

In PowerShell, `$args` is an automatic variable usually holding **unbound arguments** in permitted contexts. It is not directly equivalent to POSIX sh's positional parameter list. When using `param`, declared parameters have already been processed by the binder, and you should not try to re-parse all input assuming `$args` holds the raw call.

To know which parameters were explicitly supplied by the caller, PowerShell provides `$PSBoundParameters` in applicable contexts. Never dump the entire parameter table if it contains sensitive values.

### 11.3. Splatting Preserves Parameter Structure

~~~powershell
$options = @{
    Mode = 'scan'
    VerboseMode = $true
    FilePath = 'my report.txt'
}

& './Inspect.ps1' @options
~~~

Hashtable `splatting` supplies explicit **parameter–value pairs**; there is no need to build a string like `"-Mode scan -FilePath 'my report.txt'"` and call `Invoke-Expression`. Hashtables and `@options` syntax belong to PowerShell, not POSIX sh.

### 11.4. Native Arguments in PowerShell Are a Separate Topic

When PowerShell invokes an external program:

~~~powershell
$argv = @('--mode', 'scan', '--', 'my report.txt')
& './tool.exe' @argv
~~~

This is a **syntax example** and only runs if `./tool.exe` actually exists and fits the platform. PowerShell passes values to the native argument interface depending on version/platform; PowerShell 7.3+ includes major improvements over older versions for preserving quotes and empty arguments. Do not assume `--` or `--%` carries identical meaning across all cmdlets, scripts, and native executables. To verify, inspect what the target command actually receives.

### 11.5. Do Not Mix Mechanisms Across the Two Shells

| Task | POSIX sh/Bash | PowerShell |
|---|---|---|
| Count positional parameters | `$#`. | Declare `param`; if needed, check `$args.Count` in appropriate contexts. |
| Get first argument | `"$1"`. | Named or positional parameter via binder. |
| Drop leading list item | `shift` or `shift n`. | Usually unnecessary; binder maps values to right parameters. |
| Parse short flags | `getopts` or `case`. | `[switch]` and named parameters. |
| Validate allowed set | `case` or validation logic. | `[ValidateSet(...)]` or validation attributes. |
| Parameter with spaces | `"$value"`, `"$@"`. | Strings/arrays and splatting, watching native calls. |
| Print usage | Script-defined `usage` function. | Comment-based help or custom `-Help` parameter. |
| Report errors | stdout/stderr and exit status. | Error stream, exceptions, and exit codes when running scripts/processes. |

## 12. Common Parser Bugs and How to Spot Them

### 12.1. Forgetting `shift` in a Branch

~~~sh
# Wrong example: loop does not advance.
while [ "$#" -gt 0 ]; do
    case $1 in
        -v) verbose=yes ;;
    esac
done
~~~

If `$1` is `-v`, the loop can spin forever. Every flag-handling branch needs `shift`, `break`, or exit, and there must be a catch-all error branch for unexpected inputs.

### 12.2. Shifting Two Parameters When Only One Remains

~~~sh
# Unsafe without checking argument count:
# mode=$2
# shift 2
~~~

Check `[ "$#" -ge 2 ]` before reading `$2` as a required value. If empty values are invalid, check `[ -n "$2" ]` once you know the parameter exists.

### 12.3. Forgetting `--` When a Filename Starts with a Hyphen

~~~sh
sh ./inspect.sh -- "-draft.txt"
~~~

In our defined parser, this ensures the filename is not treated as an unknown option. A path like `./-draft.txt` can also express intent explicitly in suitable CLIs.

### 12.4. Using `$*` or Unquoted `$@` When Forwarding

~~~sh
# Usually right way to forward every positional parameter:
some_command "$@"
~~~

If replaced with `some_command $*` or `some_command $@`, the shell can split space-containing strings into multiple arguments and expand wildcards unintentionally. `"$*"` typically merges into **one** argument and does not substitute for `"$@"` either.

### 12.5. Confusing `--mode=scan` with Two Arguments

`--mode scan` is **two** arguments. `--mode=scan` is only **one** argument, so you cannot call `shift 2` on the joined form. The parser needs two branches and matching shift counts, as in Section 6.

### 12.6. Using `getopts` to Parse Long Options

POSIX `getopts` parses short options via an optstring. If a CLI accepts `--output`, `--verbose`, or `--mode=scan`, write your own parser, use a library, or check another suitable tool. Never assume `getopt` behaves identically across platforms.

### 12.7. Not Resetting `OPTIND` Before Re-Parsing

`OPTIND` holds the state of builtin `getopts`. If performing additional parsing passes in the same shell without checking/resetting state, the parser can start at the wrong index. Set `OPTIND=1` before a new pass per POSIX rules and be careful when moving logic into functions.

### 12.8. Failing to Distinguish Option-Value from Positional

`--mode scan` means `scan` is the **option's value**; only after `shift 2` should the parser inspect remaining parameters. Shifting only once leaves `scan` to be misread as the positional `FILE`.

### 12.9. Using `eval` to Reconstruct Arguments

~~~sh
# Unsafe with untrusted data:
# eval "set -- $raw_arguments"
~~~

Quotes inside a data string do not automatically protect boundaries during normal expansion. `eval` re-parses the string as code and risks executing unintended syntax. Replace with explicitly passed positional parameters, Bash arrays, or parser APIs.

### 12.10. Repeated Options Silently Picking One Value

For example `--mode check --mode scan`. Our current parser takes the last value, whereas another application may need to **report an error** when a parameter appears multiple times. Document this policy in usage or the CLI contract; do not leave it as an accidental artifact of command order.

## 13. Lab 1: Observing `shift` Without Creating Files

**Goal:** observe the parameter list shrinking while still preserving spaces and empty strings. The lab runs inside a subshell, leaving your terminal's positional arguments untouched.

~~~sh
(
    set -- alpha "two words" "" gamma
    printf 'begin count=%s\n' "$#"

    while [ "$#" -gt 0 ]; do
        printf 'take=<%s>; remaining-before=%s\n' "$1" "$#"
        shift
    done

    printf 'end count=%s\n' "$#"
)
~~~

Output:

~~~text
begin count=4
take=<alpha>; remaining-before=4
take=<two words>; remaining-before=3
take=<>; remaining-before=2
take=<gamma>; remaining-before=1
end count=0
~~~

**Self-explanation:** `shift` does not need to inspect a parameter's contents, even when empty or containing spaces. It simply discards the first element of the list. The iteration count equals the initial parameter count.

### 13.1. Testing `shift 2`

~~~sh
(
    set -- --mode scan "my file.txt"
    printf 'option=%s value=%s\n' "$1" "$2"
    [ "$#" -ge 2 ] || exit 2
    shift 2
    printf 'remaining=%s FILE=<%s>\n' "$#" "$1"
)
~~~

Output:

~~~text
option=--mode value=scan
remaining=1 FILE=<my file.txt>
~~~

## 14. Lab 2: Creating a POSIX `getopts` Script in a Dedicated Directory

**Goal:** handle short flag `-v`, option `-n NUMBER`, and a filename starting with a hyphen. **Preparation:** pick a writable workspace and ensure no `argument-lab` subdirectory exists yet. Run the entire block in POSIX shell/Bash; the subshell protects your parent terminal's CWD and variables.

~~~sh
(
    mkdir './argument-lab' || exit 1
    cd './argument-lab' || exit 1

    cat > './parse-lab.sh' <<'SH'
#!/bin/sh
verbose=no
limit=1
OPTIND=1

while getopts ':vn:' opt; do
    case $opt in
        v) verbose=yes ;;
        n) limit=$OPTARG ;;
        :) printf 'ERROR: missing argument for -%s\n' "$OPTARG" >&2; exit 2 ;;
        \?) printf 'ERROR: unknown option -%s\n' "$OPTARG" >&2; exit 2 ;;
    esac
done

shift "$((OPTIND - 1))"

case $limit in
    ''|*[!0-9]*) printf '%s\n' 'ERROR: limit must be digits' >&2; exit 2 ;;
esac

[ "$#" -eq 1 ] || {
    printf '%s\n' 'ERROR: exactly one FILE is required' >&2
    exit 2
}

printf 'verbose=%s\n' "$verbose"
printf 'limit=%s\n' "$limit"
printf 'file=<%s>\n' "$1"
SH

    printf '%s\n' '--- valid invocation ---'
    sh ./parse-lab.sh -v -n 3 -- "-report.txt"

    printf '%s\n' '--- missing FILE ---'
    sh ./parse-lab.sh -n 3
    code=$?
    printf 'exit=%s\n' "$code"

    printf '%s\n' '--- unknown option ---'
    sh ./parse-lab.sh -z -- sample.txt
    code=$?
    printf 'exit=%s\n' "$code"
)
~~~

### 14.1. Expected Output

~~~text
--- valid invocation ---
verbose=yes
limit=3
file=<-report.txt>
--- missing FILE ---
ERROR: exactly one FILE is required
exit=2
--- unknown option ---
ERROR: unknown option -z
exit=2
~~~

Both error messages are written to stderr; when redirecting the two streams to different targets, display order may vary. The lab neither reads nor deletes the mentioned filenames; `FILE` is just data for testing the parser. The `argument-lab` directory is left behind so you can inspect the script file.

### 14.2. Self-Modifications to Try

1. Change the valid command to `-n 0`. Does the current parser accept it? Yes, because it only checks for digits without requiring greater than 0.
2. Try `-n abc`. Does the parser report an error? Yes, via the `*[!0-9]*` pattern.
3. Try `-n 3 -v -- "file with spaces.txt"`. Does the final `$1` stay one filename? Yes, because the caller quoted properly and the parser did not re-split it.
4. Try `-n` with no number. `getopts` in silent mode triggers the missing-argument error branch with the option name in `OPTARG`.
5. Try `-v -v`. The current parser simply sets `verbose=yes` twice; if you need to count occurrences of `-v`, replace the Boolean state with a counter variable and validate accordingly.

## 15. Lab 3: PowerShell Binder vs. Manual Parser

**Goal:** distinguish a switch, a valued parameter, a positional argument, and how PowerShell reports binding errors. **Preparation:** open PowerShell in a writable workspace and verify no `parameter-lab` subdirectory exists; do not alter execution policy just to run the exercise. If policy blocks `.ps1` execution, read the code and predict the output instead of bypassing system controls.

~~~powershell
& {
    if (Test-Path -LiteralPath './parameter-lab') {
        throw 'parameter-lab already exists; choose another workspace'
    }

    New-Item -ItemType Directory -Path './parameter-lab' -ErrorAction Stop | Out-Null
    $scriptFile = Join-Path -Path (Resolve-Path -LiteralPath './parameter-lab').Path -ChildPath 'Inspect.ps1'

    $scriptBody = @'
param(
    [switch]$VerboseMode,
    [ValidateSet('check', 'scan')]
    [string]$Mode = 'check',
    [Parameter(Position = 0)]
    [string]$FilePath
)

if ([string]::IsNullOrWhiteSpace($FilePath)) {
    [Console]::Error.WriteLine('ERROR: FilePath is required')
    exit 2
}

Write-Output "mode=$Mode"
Write-Output "verbose=$([bool]$VerboseMode)"
Write-Output "file=<$FilePath>"
'@

    Set-Content -LiteralPath $scriptFile -Value $scriptBody -ErrorAction Stop
    & $scriptFile -VerboseMode -Mode scan -FilePath 'my report.txt'
}
~~~

Expected output:

~~~text
mode=scan
verbose=True
file=<my report.txt>
~~~

In this lab `FilePath` contains a space yet remains **one value**. The PowerShell binder maps values by parameter name with no `shift` needed. To test the binding-error branch, invoke the generated file with `-Mode unexpected`; PowerShell reports a value outside `ValidateSet` before the script prints anything.

**Limitation:** `exit` in a PowerShell script can affect the session/process depending on how it is invoked; the lab uses only the valid branch. When testing errors, avoid forcing execution by disabling policy. If you need to manage exit codes, run the script in a separate PowerShell process and inspect `$LASTEXITCODE` where appropriate.

## 16. Reference Table for Scripts and CI

| Question | Practical Approach |
|---|---|
| How many arguments did the script receive? | POSIX sh/Bash: check `$#`. |
| Want to preserve the argument list intact? | Use `"$@"`; do not convert to a string and re-split. |
| Want to drop the first argument? | Use `shift` after verifying `$# > 0`. |
| Option taking the next value? | Verify at least two parameters remain, read `"$2"`, then `shift 2`. |
| Option in `--key=value` form? | Use a `case` pattern and parameter expansion, then `shift` once. |
| Encountered `--`? | `shift` then `break` out of the option-reading loop. |
| CLI with standard short options? | Consider POSIX `getopts`, checking `OPTARG` and `OPTIND`. |
| CLI with long options? | Use a `while` + `case` parser or compatible library; do not treat POSIX `getopts` as a long-option parser. |
| Empty or space-containing arguments? | Quote at the caller; pass via `"$@"`, never bare `$*`. |
| Filenames starting with `-`? | Accept after `--` or explicit paths; also check downstream child program rules. |
| PowerShell scripts? | Use `param`, `[switch]`, data types, `[ValidateSet]`, and parameter binding. |
| Sensitive data? | Avoid putting secrets in `argv`/logs when safer supported methods exist; never use `eval` or `Invoke-Expression`. |
| Running in CI? | Validate missing/invalid inputs before writing files or deploying; print clear errors and exit non-zero. |

## 17. Self-Check Questions

1. Given `sh script.sh alpha "two words" ""`, what is `$#` and what does `$2` hold?
2. What does `shift` do to `$1`, `$2`, `$#`, and `$0`?
3. When is calling `shift 2` appropriate?
4. Why is `while [ "$#" -gt 0 ]` typically paired with `shift` or `break`?
5. How do `"$@"` and `"$*"` differ?
6. How many arguments is `--mode scan`? How many is `--mode=scan`?
7. What is `--` used for in a hand-written parser?
8. Why might `-report.txt` need to appear after `--`?
9. If `--mode` is the very last parameter, what should the parser do instead of immediately reading `$2`?
10. With `getopts ':vo:h'`, which option requires a value and which variable holds that value?
11. What operation does `OPTIND` help calculate after the `getopts` loop?
12. Does POSIX `getopts` understand `--verbose` automatically?
13. Why should `getopt` not be treated as `getopts`?
14. In PowerShell, how does `[switch]$VerboseMode` differ from `[string]$Mode`?
15. Why is `$args` not directly equivalent to POSIX sh's positional parameters?
16. Why is `eval "set -- $raw_arguments"` an unsafe solution?
17. Should you pass passwords via `--password actual-secret` for convenient parsing? Why or why not?

### 17.1. Short Answers

1. `$#=3`; `$2` is the string `two words`, and the third argument is the empty string.
2. Shifts the positional parameter list left by one element; old `$2` becomes new `$1`, `$#` decreases by one, and `$0` stays unchanged.
3. When you have verified at least two parameters remain, e.g., an option and its value.
4. Without consuming or breaking, the loop can spin infinitely on the same `$1`.
5. `"$@"` keeps each parameter as a separate argument; `"$*"` joins them into one string per `IFS`.
6. The space-separated form is two arguments; the equals-sign form is one argument.
7. Stops option reading and treats the rest as positional arguments.
8. Because the leading `-` in the filename can be mistaken by the parser for an option.
9. Check `$# >= 2`; if not, report a missing-value error and stop.
10. `-o` requires a value, which is placed in `OPTARG`.
11. Shifting off the already-parsed parameters via `shift "$((OPTIND - 1))"`.
12. No; long-option support is not part of POSIX `getopts`.
13. `getopts` is a POSIX builtin; `getopt` can be an external utility with system-dependent interface variations.
14. `[switch]` represents a Boolean flag; `[string]` takes a string value and can be validated with `ValidateSet`.
15. `$args` typically holds only unbound arguments in PowerShell contexts, while declared parameters are bound to separate variables by the binder.
16. Because `eval` re-parses text as shell code, potentially turning data into unintended executable syntax and losing argument boundaries.
17. No; command arguments can be recorded in history, process lists, and logs. Use an appropriate secret-delivery mechanism.

**Passing criteria:** the learner accurately explains how `$#` and `$1` change across each `shift`; analyzes how a parser consumes one or two arguments; handles `--`, empty strings, spaces, and missing-value errors; writes a POSIX `getopts` example; and contrasts it with PowerShell parameter binding. With that foundation, you can write clear, input-validated, and safer Bash/PowerShell CLIs for automation.
