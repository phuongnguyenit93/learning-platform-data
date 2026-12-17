# Short Options, Long Options, and the End-of-Options Marker

Imagine the working directory has a file named `-report.txt`. You run `tool -report.txt` to process the file, yet the program reports *unknown option*. The error lies neither in the filename nor in quoting: a string starting with `-` is commonly interpreted by the **program's argument parser** as an option. Many command-line tools resolve this case with **`--`**, the end-of-options marker: `tool -- -report.txt`.

Within the **Parameters and Arguments** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module, this lesson explains three important conventions: **short options** such as `-v`, **long options** such as `--verbose`, and the **end-of-options marker** `--`. You will see how these conventions interact with Bash, PowerShell, CMD, paths, quoting, variables, scripts, and exit codes. The key point: **the shell builds the argument list; the target program decides how to interpret those arguments**.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish **commands**, **options/flags**, **option values**, and **positional arguments**.
- Recognize `-v`, `-o FILE`, `-oFILE`, `--verbose`, `--output FILE`, and `--output=FILE`, along with per-program support limits.
- Explain why `--` normally signals that **subsequent** arguments must be treated as positional arguments, even when they start with `-`.
- Distinguish `--` from quotes, a single `-`, `--help`, and PowerShell/CMD-specific syntax.
- Use `"$@"`, arrays, `getopts`, or `case` loops in Bash to read parameters without losing spaces or empty strings.
- Handle filenames starting with a hyphen, negative numbers, space-containing names, and user-supplied inputs in a controlled way.
- Verify whether a program supports specific options and the `--` convention, rather than guessing from command appearance.

## 2. The Shell Passes Arguments; the Program Interprets Them

Consider the command:

```bash
tool -v --output=result.txt -- input.txt
```

In Unix-style shells, after appropriate parsing and expansion steps, the program is typically invoked with argument strings:

```text
argv[0] = "tool"                  (invoked name/program)
argv[1] = "-v"
argv[2] = "--output=result.txt"
argv[3] = "--"
argv[4] = "input.txt"
```

`argv` here is simply the common description for native programs: `argv[0]` normally represents the program name, while positions from `argv[1]` onward are the arguments supplied by the caller. A shell function, cmdlet, or other runtime has its own binding mechanism, yet you still must distinguish **data passed** from **meaning assigned by the receiver**.

```text
User input
   │
   ▼
Shell (Bash, PowerShell, CMD...)
 - parses quotes and special characters
 - expands variables, filename patterns, etc. depending on shell
 - identifies target program and arguments
   │
   ▼
Program / argument parser
 - recognizes -v or --verbose?
 - does --output require a value?
 - accepts --?
 - are remaining items filenames or keywords?
   │
   ▼
Executes logic, prints errors, returns exit code
```

**`-` and `--` do not inherently trigger a universal OS-level feature.** They are conventions followed by many tools, while final interpretation is decided by the program or its argument-parsing framework.

## 3. Common Argument Categories

| Component | Example | Common Role |
| --- | --- | --- |
| **Command name** | `tool` | Program, function, or command to run |
| **Short option** | `-v` | Enables or changes a mode, usually a single character |
| **Long option** | `--verbose` | More readable name for a mode |
| **Option with value** | `-o output.txt` | `-o` requires a value in the next argument |
| **Option with attached value** | `--output=output.txt` | Long option and value in one argument |
| **Positional argument** | `input.txt` | Positional data, such as a filename or path |
| **End-of-options marker** | `--` | In many parsers: subsequent items are not read as options |
| **Single hyphen** | `-` | Used by some utilities to denote stdin/stdout; **not a universal rule** |

A familiar example:

```bash
grep -n -- 'ERROR' app.log
```

According to `grep`'s syntax, `-n` requests line numbers; `--` marks the end of options; `ERROR` is the search pattern, and `app.log` is the file to read. The `--` separator is most helpful when the search pattern or filename **starts with `-`**.

In this article's examples, `tool` is a hypothetical name used to discuss conventions; do not assume a program with that name exists on your machine.

## 4. Short Options: `-` and a Single Letter

Under widespread Unix conventions, a short option has the form:

```text
-v
-q
-o
-h
```

Many tools are case-sensitive: `-v` is **not necessarily** the same as `-V`. One program might use `-v` for *verbose* and `-V` for *version*, while another defines them completely differently.

### 4.1. Flag Options vs. Options Requiring a Value

A **flag** normally toggles behavior and consumes no separate value:

```bash
# Example of a real utility supporting the -n flag
grep -n 'warning' app.log
```

In many tools, an **option requiring a value** can receive its value in the next argument:

```text
tool -o result.txt
```

Or receive the value attached immediately after the short option name:

```text
tool -oresult.txt
```

**There is no guarantee that every tool supports both forms.** If `-o` takes no value, `result.txt` may be interpreted as a positional argument. Read `--help`, the manual, or official documentation for the program.

### 4.2. Clustering Multiple Short Options

Some parsers allow bundling valueless short flags together:

```text
tool -a -b -c
tool -abc
```

If the tool supports *short-option clustering*, the two invocations can be equivalent. Do not assume this automatically:

- A program might treat `-abc` as **one distinct option**.
- If `-b` requires a value, everything after `b` may become `-b`'s value instead of option `-c`.
- Flag grouping rules can differ when programs use custom parsers, across different operating systems, or with legacy tools.

Example with Unix utilities having common short flags:

```bash
# Illustrating syntax difference only; exact behavior depends on ls
ls -l -a
ls -la
```

When writing wrappers, prefer **separately written options** if readability and avoiding ambiguity are the priority.

## 5. Long Options: `--name` and `--name=value`

Long options commonly look like `--verbose`, `--output`, `--color`, `--help`:

```text
tool --verbose --output result.txt
tool --verbose --output=result.txt
```

Some parsers, such as GNU-style tools, accept **both forms of passing a value**:

1. Option and value as two arguments: `--output result.txt`.
2. Option and value in one argument separated by `=`: `--output=result.txt`.

The second form is helpful when **the value starts with `-`**, provided the tool's documentation confirms support:

```text
tool --output=-report.txt
```

Here `-report.txt` is **`--output`'s value** under parsers supporting `=` syntax, not a new option. Conversely, `tool --output -report.txt` can be ambiguous if the parser does not require the argument after `--output` to be a value.

### 5.1. Negated Flags Are Not a Universal Standard

Some programs use:

```text
--color
--no-color
```

or:

```text
--cache
--no-cache
```

There is no universal rule that every `--feature` has a `--no-feature` counterpart, or that every program accepts `--feature=true`. **Option naming and value handling are part of each program's CLI API.**

### 5.2. `--help` and `--version` Are Simply Common Names

`--help` and `--version` are very common yet remain **program-implemented options**; not every tool supports them. On Windows, many commands use `/?` for help. In PowerShell, cmdlets have the `Get-Help` system, for example:

```powershell
Get-Help Get-ChildItem
```

Before assuming an option is available, query the target tool directly or consult its documentation.

## 6. End-of-Options Marker `--`: Boundary Between Options and Data

By a convention supported by many Unix/GNU tools, a **standalone argument equal to exactly two hyphens**:

```text
--
```

means: **from this point onward, do not interpret subsequent arguments as options**.

```text
tool -v -- -report.txt --help
             │
             └── End-of-options boundary

Option:  -v
Positional arguments after --: -report.txt, --help
```

A program supporting this convention typically **consumes `--`** while parsing, and treats the following strings as positional arguments. It does not necessarily pass `--` itself down to business logic.

### 6.1. Why Is This Not Quoting Syntax?

Consider two invocations:

```bash
# Quotes only preserve the string; they do not disable grep's option parser
grep '-error' app.log

# -- tells grep to treat -error as a pattern, not an option
grep -- '-error' app.log
```

In the first invocation, Bash strips the quotes and passes `-error` to `grep`; `grep` may treat it as an invalid option. In the second invocation, `grep` supports `--`, so it treats `-error` as the **search pattern**.

**Quoting** makes the shell preserve argument boundaries and characters. **`--`** controls how the **target program's parser** distinguishes options from positional arguments. The two roles complement rather than replace each other.

### 6.2. Arguments Following `--` Are Still Used

`--` does not mean "ignore everything after":

```bash
grep -n -- '--help' app.log
```

In a utility supporting this syntax, `--help` after the separator is the **search pattern**, not a request to print help. The tool still uses `app.log` as the input file.

### 6.3. `--` Must Be a Separate Argument

Distinguish:

```text
tool -- file.txt          # standalone --: can terminate options
tool --file.txt           # a string starting with --, not the separator
tool --output=file.txt    # a long option with value, if parser supports it
tool ---                  # three hyphens, not the exact string --
```

The `--` separator normally applies **to the parser handling those arguments**. If a program has multiple subcommand levels, each level may have its own option scope; see the Git example in the next section.

### 6.4. What If a Program Does Not Support `--`?

Not every tool or internal command follows the `--` convention. If you pass `--` to a program that does not support it, it may treat `--` as a normal argument, report an error, or interpret it under its own rules.

Do not "fix" everything by blindly inserting `--` before all data in every context. Verify the target program's CLI contract, especially for legacy Windows tools, PowerShell cmdlets, and custom programs.

## 7. Filenames Starting with `-` and Safe Handling

Valid filenames on Unix can be:

```text
-report.txt
--help
-1
```

If passed directly to a tool with an option parser, the tool may mistake them for options.

Read-only/listing examples that do not modify data:

```bash
# With an ls version supporting --
ls -l -- '-report.txt'

# Or explicitly specify a relative path: ./-report.txt
ls -l './-report.txt'
```

`./-report.txt` **does not start with `-`**, so it is usually not mistaken for an option. This is a practical technique when a program takes a path but lacks `--` support.

**Key point:** `./` is only useful for **pathnames**, not for altering arbitrary strings like search pattern `-error`, mode name `-fast`, or a negative numeric parameter.

### 7.1. Using `--` in the Right Place in Git

Git has subcommands and many options. For commands supporting the pathspec separator:

```bash
# Example checking status of a file whose name starts with a hyphen
git status -- '-report.txt'

# Example adding a file starting with a hyphen if you intentionally want to stage it
git add -- '-report.txt'
```

In `git add -- '-report.txt'`, `--` is given to the **`add` subcommand's parser**, making `-report.txt` a pathspec. Not every parser level or Git subcommand shares identical options, so consult `git help <subcommand>` when needed.

Only run `git add` if you actually intend to modify the Git index; when learning syntax, inspect examples or use read-only commands like `git status`.

### 7.2. Negative Numeric Values Can Be Mistaken for Options

```text
tool -- -5
```

If the target tool supports `--` and expects a **numeric positional argument**, this pattern prevents `-5` from being seen as an option. Some parsers have special logic to recognize negative numbers **without `--`**; others do not. The right approach is to read the CLI contract and test edge cases.

### 7.3. Names with Spaces Need Both Quoting and the Separator

```bash
file='-báo cáo cuối.txt'

# If ls supports --: one path, not mistaken for an option
ls -l -- "$file"
```

Here:

- `--` tells the parser to treat `-báo cáo cuối.txt` as a filename.
- `"$file"` tells Bash to preserve **one argument** containing spaces.

Omitting either one can cause different failures. Do not concatenate a command string and pass it to `eval` to run a program.

## 8. When `--` Follows an Option Requiring a Value

This subtlety often causes confusion:

```text
tool --output -- file.txt
```

Many people assume `--` here is guaranteed to end options. However, the **program's parser** may be waiting for a value for `--output` and consume `--` as **that value**, or have custom rules reporting a missing value.

Therefore:

- Do not assert that `--` works in every position of a command.
- If you must pass a value **starting with `-`**, consider `--output=-report.txt` **when the program supports `=...`**.
- If `--output` requires a value and the command runs from a script, validate that the value exists, is valid, and matches the defined format.
- When in doubt, verify with `--help`, documentation, and a test program that merely prints the arguments it receives.

In a parser you write yourself, **decide explicitly** whether `--` after an option awaiting a value is a valid value or an end-of-options error/marker. Both designs appear in practice; what matters is **consistency and documentation**.

## 9. Can Options Appear Before or After Positional Arguments?

There is no universal guarantee. Many GNU-style tools continue accepting options after positional arguments; other utilities or parsers stop at the first positional argument.

```text
tool -v file.txt          # Option before positional
tool file.txt -v          # Option after positional: may be accepted, or treated as data
```

In a custom argument-handling program, you can choose:

1. **Options only at the front:** parser stops at the first positional argument.
2. **Interleaved options:** parser scans the entire list until `--`.
3. **Multiple distinct option scopes:** e.g., program-level options and subcommand-level options.

Do not infer behavior from Bash, because Bash **simply passes the formed arguments**; ordering rules are normally enforced by the program's library or code.

For automation scripts, placing **options first and positional arguments after `--` when needed** is usually easier to read and less error-prone than arbitrary ordering.

## 10. Bash: Observing Exactly Which Arguments the Shell Passes

The following function only **prints arguments**; it does not interpret options itself:

```bash
show_argv() {
  printf 'Argument count: %d\n' "$#"

  local i=0
  local arg
  for arg in "$@"; do
    i=$((i + 1))
    printf '[%d] <%s>\n' "$i" "$arg"
  done
}

show_argv -v -- '-report.txt'
show_argv '--output=result.txt' 'a b'
show_argv ""
show_argv
```

Typical output:

```text
Argument count: 3
[1] <-v>
[2] <-->
[3] <-report.txt>
Argument count: 2
[1] <--output=result.txt>
[2] <a b>
Argument count: 1
[1] <>
Argument count: 0
```

This proves **Bash passes the `--` string itself to the function**. `show_argv` here has no logic turning `--` into "end of options"; if desired, the function author must implement that themselves.

### 10.1. Quotes Do Not Change the Nature of an Option

```bash
show_argv "--help"
show_argv '--help'
show_argv --help
```

All three invocations pass **one argument containing `--help`**. Quoting is not a way to "turn off" a parser's recognition of `--help` as an option.

### 10.2. Variables and Arrays Preserve Argument Boundaries

```bash
file='-báo cáo cuối.txt'
args=(-v -- "$file")

show_argv "${args[@]}"
```

The output has three arguments, with the last being **one string** containing spaces. Arrays and `"${args[@]}"` suit Bash when passing multiple known parameters. Do not build `args="-v -- $file"` and expand it unquoted, as Bash can split the filename into multiple arguments.

## 11. Bash `getopts`: Parsing Short Options in Scripts

Bash has the `getopts` builtin, suitable for scripts that want to parse **POSIX-style short options**. Example program accepting:

- `-v`: enable verbose mode.
- `-o FILE`: receive output path, required to be non-empty in this example.
- `-h`: print help.
- Remaining arguments: input filenames, which may start with `-` if placed after `--`.

```bash
#!/usr/bin/env bash
set -euo pipefail

usage() {
  printf 'Usage: %s [-v] [-o FILE] [-h] [--] [FILE ...]\n' "$0"
}

verbose=false
output=''

# Leading : enables silent/direct error handling mode.
# v, h take no value; o: requires one value.
while getopts ':vo:h' opt; do
  case "$opt" in
    v)
      verbose=true
      ;;
    o)
      output=$OPTARG
      if [[ -z $output ]]; then
        printf 'Error: -o requires a non-empty path\n' >&2
        exit 2
      fi
      ;;
    h)
      usage
      exit 0
      ;;
    :)
      printf 'Error: -%s missing value\n' "$OPTARG" >&2
      usage >&2
      exit 2
      ;;
    \?)
      printf 'Error: invalid option -%s\n' "$OPTARG" >&2
      usage >&2
      exit 2
      ;;
  esac
done

# Drop words processed by getopts, keeping remaining arguments intact.
shift "$((OPTIND - 1))"

printf 'verbose=%s; output=<%s>\n' "$verbose" "$output"
printf 'Input file count: %d\n' "$#"
for file in "$@"; do
  printf 'file=<%s>\n' "$file"
done
```

This is a **demonstration that only reads/prints parameters**; it does not create or write files. Assuming it is saved as `demo.sh`, invoke:

```bash
bash demo.sh -v -o 'kết quả.txt' -- '-report.txt' 'có dấu cách.txt'
```

Relevant output:

```text
verbose=true; output=<kết quả.txt>
Input file count: 2
file=<-report.txt>
file=<có dấu cách.txt>
```

### 11.1. Control Variables of `getopts`

| Component | Role |
| --- | --- |
| `getopts ':vo:h' opt` | Reads the declared short options |
| `OPTARG` | Value of an option taking an argument, or the offending option character depending on the error case |
| `OPTIND` | Index of the next argument `getopts` will process |
| `shift "$((OPTIND - 1))"` | Discards parsed items leaving positional arguments |
| `"$@"` | Remaining positional list after `shift`, preserving empty strings and spaces |
| `--` | Recognized by convention by `getopts` as ending the options section |

Bash's `getopts` **does not natively support long options like `--output`**. When both short and long options are needed, use a hand-written parser or a suitable library/tool; do not expect `getopts` to infer long names from `-o`.

`getopts` normally stops at the first non-option argument. If you want to mix options and positionals, another design is required. When invoking `getopts` multiple times on different parameter sets in the same shell/function, manage `OPTIND` deliberately; do not assume parser state resets automatically on every call.

### 11.2. Checking When `-o`'s Value Is Missing

```text
bash demo.sh -o
```

The parser reports a missing value. However, `-o --` may be handled differently depending on the parser: this example uses builtin `getopts`, and behavior when a parameter is awaiting a value follows `getopts`'s rules, not a universal rule for all programs.

Disallowing an empty string for `-o` via `[[ -z $output ]]` is a decision of **this script's API**, not a mandatory rule for every program.

## 12. Bash: A Parser Supporting Both Short and Long Options

If you need `-v`, `--verbose`, `-o FILE`, `--output FILE`, `--output=FILE`, and `--`, you can write a clear `case` loop.

The following example is a **parsing and printing function** that touches no files:

```bash
parse_demo() {
  local verbose=false
  local output=''
  local output_given=false

  while (($# > 0)); do
    case "$1" in
      -v|--verbose)
        verbose=true
        shift
        ;;
      -o|--output)
        if (($# < 2)); then
          printf 'Error: %s missing value\n' "$1" >&2
          return 2
        fi
        # Demo convention: -- in value position is an error.
        if [[ $2 == -- || -z $2 ]]; then
          printf 'Error: %s requires a non-empty path\n' "$1" >&2
          return 2
        fi
        output=$2
        output_given=true
        shift 2
        ;;
      --output=*)
        output=${1#--output=}
        if [[ -z $output ]]; then
          printf 'Error: --output= requires a non-empty path\n' >&2
          return 2
        fi
        output_given=true
        shift
        ;;
      --)
        shift
        break
        ;;
      -*)
        printf 'Error: unsupported option <%s>\n' "$1" >&2
        return 2
        ;;
      *)
        # Demo convention: stop reading options at the first positional argument.
        break
        ;;
    esac
  done

  printf 'verbose=%s; has output=%s; output=<%s>\n' \
    "$verbose" "$output_given" "$output"
  printf 'Positional argument count: %d\n' "$#"

  local file
  for file in "$@"; do
    printf 'file=<%s>\n' "$file"
  done
}

parse_demo -v --output='kết quả cuối.txt' -- '-report.txt' ''
```

Output:

```text
verbose=true; has output=true; output=<kết quả cuối.txt>
Positional argument count: 2
file=<-report.txt>
file=<>
```

**Intentional limitations chosen in the demo:**

- Does not accept `-vO` or `-oFILE` because clustering/attached short values are not implemented.
- Does not accept `--output=` with an empty value because output is defined as a **non-empty path**.
- Only allows options **before** the first positional argument.
- `--` ends option reading only when appearing in option position, not while awaiting a value for `-o`/`--output`.
- `--output=-abc` is accepted with value `-abc`; if you ever need to pass the exact string `--` as a value, the contract and syntax must be explicitly defined.
- Does not verify whether paths exist; that belongs to business logic and file handling.

Parser designs must state clearly **which forms are supported**. Writing custom option-parsing code without testing edge cases easily introduces parameter bugs or allows data to be interpreted as options.

## 13. POSIX `sh`: Using `getopts` or `case` as Needed

POSIX `sh` supports standard shell rules and the `getopts` builtin for **short options**; do not rely on Bash array syntax `items=(...)` or `[[ ... ]]`.

A minimal parser can choose to support only `-v` and the `--` separator:

```sh
#!/bin/sh

verbose=no

while [ "$#" -gt 0 ]; do
  case "$1" in
    -v)
      verbose=yes
      shift
      ;;
    --)
      shift
      break
      ;;
    -*)
      printf 'Invalid option: %s\n' "$1" >&2
      exit 2
      ;;
    *)
      break
      ;;
  esac
done

printf 'verbose=%s\n' "$verbose"
for file in "$@"; do
  printf 'file=<%s>\n' "$file"
done
```

If saved as `demo-sh.sh`, example:

```sh
sh demo-sh.sh -v -- '-file.txt' 'file hai.txt'
```

The `case` block handles `-v`, encounters `--` to stop reading options, and then the `for` loop prints two positional arguments. Use `"$@"` when forwarding all values to preserve **empty arguments** and spaces.

For utilities and scripts that must remain POSIX-compliant, remember some traditional tools may **lack long options** or extra GNU conventions. Portable does not mean "every option parser behaves identically."

## 14. PowerShell: Parameter Names Have Different Syntax from GNU CLIs

In PowerShell, **cmdlets and functions have parameters bound by name**:

```powershell
Get-ChildItem -Path '.'
Get-ChildItem -LiteralPath './-report.txt'
```

`-Path` and `-LiteralPath` are **PowerShell parameter names**, not GNU short `-P` or long `--path` options. PowerShell parameter binding is typically **case-insensitive** on parameter names; unambiguous parameter-name abbreviations may be accepted, though scripts should avoid cryptic abbreviations.

### 14.1. Why Use `-LiteralPath` for an Exact Filename?

```powershell
$path = './[draft]-report.txt'

# If the cmdlet supports -LiteralPath, avoid interpreting wildcard characters like [ ]
Get-Item -LiteralPath $path
```

`-LiteralPath` controls how PowerShell **interprets path wildcard characters**, not GNU's end-of-options marker. When handling a name starting with `-`, passing it **as the value** of a parameter like `-LiteralPath` normally prevents confusion with a new parameter name.

Different cmdlets have different parameter sets; not every cmdlet has `-LiteralPath`. When unsure, run:

```powershell
Get-Help Get-Item -Full
```

### 14.2. `--` and `--%` Cannot Be Applied Mechanically

PowerShell has its own rules for the **end-of-parameters marker** `--` in supported contexts and a **stop-parsing token** `--%` for invoking native programs on Windows. They are not universal drop-in replacements for GNU's `--`:

- `--` in a native command may be an **argument the target program itself must interpret**, depending on how PowerShell and the executable handle arguments.
- `--%` is syntax to **stop further parsing by PowerShell** in supported scenarios on Windows; it **does not force the target program** to stop recognizing options.
- In PowerShell 7+, native argument passing also differs by version/mode, especially for empty arguments and quote characters.

For external programs supporting `--`, check the program's own documentation and observe the **arguments it actually receives**, rather than relying on syntax looking similar to Bash.

### 14.3. PowerShell Functions Have an Explicit Parameter API

```powershell
function Show-Demo {
    param(
        [switch]$VerboseMode,
        [AllowEmptyString()]
        [string]$Output = ''
    )

    "VerboseMode=$VerboseMode"
    "Output=<$Output>"
    "Output bound? $($PSBoundParameters.ContainsKey('Output'))"
}

Show-Demo -VerboseMode -Output 'kết quả cuối.txt'
```

`[switch]` suits Boolean flags, while `[string]` suits text values. `$PSBoundParameters` indicates whether the caller explicitly bound a declared parameter. These custom parameter names belong to PowerShell's mechanism and do not automatically create GNU `--output=...` syntax.

When porting a CLI design from Bash to PowerShell, port both the **parameter contract and validation approach**, rather than merely swapping hyphens.

## 15. CMD and Windows Programs: No Single Unified Option Convention

In CMD, many built-in commands and traditional Windows utilities use a **forward slash `/`** for options:

```bat
dir /?
```

Meanwhile, cross-platform programs running on Windows (Git, Python, and many other utilities) may still use `-v`, `--help`, `--` **when they themselves support them**.

CMD does not automatically treat every `--` string as "end of options." An `.exe` program on Windows normally receives a command line via the OS API, after which its runtime or the program itself splits and interprets arguments. This causes quoting and option parsing to differ among:

```text
CMD          → native application
PowerShell   → native application
Git Bash     → native application
```

When a batch file uses `%1`, `%2`, `%*`, those are **batch parameters**. A batch file can implement its own logic for `--`, yet there is no guarantee every command called by the batch file understands `--` the same way.

When working with paths containing spaces or `-` on Windows, do not rely on a single universal quoting trick across all tools. Check the **published syntax**, use full paths when needed, and test with harmless sample data.

## 16. Common Pitfalls and Diagnostics

| Symptom | Possible Cause | Fix |
| --- | --- | --- |
| `unknown option -report.txt` | Filename starting with `-` treated as an option | Use `--` if the tool supports it, or `./-report.txt` when suitable |
| `grep '-error' ...` fails | Quotes only protect the shell, not the option parser | Use `grep -- '-error' ...` if version supports it |
| `--output result.txt` does not work | Tool only supports another form or lacks that option | Check CLI docs; try `--output=result.txt` if supported |
| `-abc` causes an error | Parser disallows clustering or one flag needs a value | Write `-a -b -c` separately and verify each flag |
| `--no-color` unrecognized | Parser does not implement negated form | Use the exact option the tool provides |
| `--` appears in data | Parser lacks support or `--` appeared in value position | Check parser rules; do not assume `--` works everywhere |
| Argument with spaces splits | Unquoted variable expansion in Bash | Use `"$path"`, arrays, and `"${args[@]}"` |
| Positional starting with `-` rejected despite quotes | CLI parser still matches it as an option | Use end-of-options or `=` value form per docs |
| `getopts` fails to recognize `--verbose` | `getopts` serves short options only | Write custom parser or pick framework supporting long options |
| Bash script treats `-v` after positional as filename | Parser stopped reading options at first positional | Document ordering rule or change parser |
| PowerShell `-Path` works but `--path` fails | Cmdlet uses named-parameter mechanism | Use actual PowerShell syntax |
| `--%` fails to disable `.exe` options | `--%` only affects PowerShell's parsing | Check which end-of-options marker the `.exe` supports |

### 16.1. Checklist for Inspecting a Suspicious Command

1. **Identify the shell and real program.** In Bash use `type -a`, `command -v`; in PowerShell use `Get-Command -All`.
2. **Read CLI documentation:** option names, whether values are required, whether short options cluster, whether `--` is supported.
3. **Observe argument boundaries** using `show_argv` or a safe target-side probe tool.
4. **Verify quoting**, especially for variables with spaces, `*`, empty strings, and paths starting with `-`.
5. **Check `--` placement**, paying attention to whether a preceding option is awaiting a value.
6. **Test with harmless data** before running commands that modify files or the Git index.
7. **Read stderr and exit codes**; do not assume every parser uses the same error code for invalid options.

Identical syntax can behave differently when switching shells, program versions, or parser libraries. Testing should always occur **in the target environment**.

## 17. Practice Exercises with Solutions

### Exercise 1 — Classify Components

Given the hypothetical command:

```text
tool -v --output=report.json -- -draft.txt
```

**Question:** What are the command name, options, values, and positional argument if `tool` supports the conventions discussed in this article?

**Answer:** `tool` is the program; `-v` is a short flag; `--output=report.json` is a long option with value `report.json`; `--` marks the end of options; `-draft.txt` is a positional argument despite starting with a hyphen.

### Exercise 2 — Is Quoting Enough?

```bash
grep '-warning' app.log
```

**Question:** Why can this command fail even though the pattern is quoted?

**Answer:** Bash removes the quotes before `grep` processes the arguments. `grep` still receives a string starting with `-`. If `grep` supports `--`, use `grep -- '-warning' app.log`.

### Exercise 3 — Does the Separator Delete Data?

```text
tool -- --help -v
```

**Question:** If the parser supports `--`, which parts remain positional arguments?

**Answer:** `--help` and `-v` appear after the end-of-options marker, so they are treated as **two positional arguments**. `--` only affects option recognition; it does not tell the program to discard what follows.

### Exercise 4 — Option Awaiting a Value

```text
tool --output -- -report.txt
```

**Question:** Can you conclude with certainty that `--` is treated as the end-of-options marker?

**Answer:** No. A parser awaiting `--output`'s value may treat `--` as that value or report a missing value. Check the specific CLI rules. If the program allows it, `--output=-report.txt` expresses a value starting with `-` more clearly.

### Exercise 5 — Writing a Bash Call Preserving the Filename

You have a Bash variable:

```bash
file='-báo cáo cuối.txt'
```

**Task:** Use `ls` to list the file without letting the name split or be interpreted as an option.

**Suggested answer:**

```bash
ls -l -- "$file"
```

`--` tells `ls` to stop parsing options if supported; `"$file"` preserves one argument containing spaces.

### Exercise 6 — Can `getopts` Parse `--verbose`?

A Bash script uses:

```bash
while getopts ':vh' option; do
  :
done
```

**Question:** Will it automatically recognize `--verbose` as a long option?

**Answer:** No. Bash's `getopts` is designed for short options and does not automatically map `--verbose` to `-v`. You must add a parser supporting long options or ask users to pass `-v`.

### Exercise 7 — Does `--` Belong to the Shell or the Program?

```bash
show_argv -v -- '-file.txt'
```

**Question:** Does `show_argv` strip `--` automatically?

**Answer:** No. The function simply prints `"$@"`, so it receives three arguments: `-v`, `--`, and `-file.txt`. The shell passes the `--` string as an argument; the **target function or program** must implement the end-of-options rule itself.

### Exercise 8 — Choosing the Right PowerShell Syntax

You want to read the exact file named `[draft]-report.txt` with a cmdlet that supports `-LiteralPath`.

**Suggested answer:**

```powershell
Get-Item -LiteralPath './[draft]-report.txt'
```

`-LiteralPath` prevents the cmdlet from interpreting `[` and `]` as wildcards. It is not GNU's `--` syntax.

### Exercise 9 — Testing a Custom Parser

A Bash function supports `-v`, `--verbose`, `--output=FILE`, and `--`.

**Task:** Propose at least four test cases.

**Suggested answer:** Test `-v` and `--verbose` separately; `--output=result.txt`; missing value `--output=`; filename `-report.txt` after `--`; filename with spaces; an empty string after `--`; unknown option `--unknown`; and ordering `file.txt -v`. For each case, verify argument count, values, and exit code against the published contract.

## 18. Key Takeaways

- **Short options** typically look like `-v`, **long options** like `--verbose`; values may be passed separately or attached according to **each program's rules**.
- **`--` is commonly the end-of-options marker** in supporting parsers: arguments after it are positional/data, even if they start with `-`. It is **not** a mechanism implemented identically by every shell and every program.
- **Quoting does not disable option parsing.** `"-report.txt"` still starts with `-` when reaching the program; when needed, use supported `--` or a path like `./-report.txt`.
- **Bash `getopts` fits short options**; custom parsers must explicitly handle long options, values, ordering, and error handling. Use `"$@"` and `"${args[@]}"` to preserve boundaries, spaces, and empty strings.
- **PowerShell cmdlets, CMD, and Windows programs** have their own parameter mechanisms. Do not blindly apply GNU conventions or `--%` to every command.
- When automating, **verify tool documentation, test edge cases, and check exit codes** before running commands with side effects.
