# Distinguishing Parameter-List Expansions in Bash

> **Chapter:** Parameters and Arguments
> **Module:** `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` — Mastering the command-line environment through the shell, paths, quoting, environment variables, I/O streams, pipelines, and exit codes. Practicing scripting, process control, `PATH` configuration, and distinguishing Bash from PowerShell to automate tasks safely and verifiably.

A script receives three parameters: a filename `bao cao.txt`, an empty string `""`, and a pattern `*.log`. With `"$@"`, Bash can forward all three parameters intact to another program. With `"$*"`, all parameters are merged into **one string**. Without quotes around `$@` or `$*`, *word splitting* and *pathname expansion* rules can drop the empty argument, split the space-containing name, or expand `*` against existing files.

Therefore, understanding how **parameter lists** expand is a prerequisite for writing reliable Bash wrapper scripts, loops, command-line processors, and automation. This article thoroughly distinguishes `$@`, `$*`, `"$@"`, and `"$*"`, as well as the corresponding **Bash array** forms `"${array[@]}"` and `"${array[*]}"`.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish positional parameters `$0`, `$1`, `$2`..., `$#`, `$@`, `$*`, and how to access the tenth parameter via `${10}`.
2. Explain why `"$@"` preserves parameter count, order, and boundaries, including empty parameters.
3. Understand the differences among `$@`, `$*`, `"$@"`, and `"$*"`; predict the impact of `IFS`, spaces, and glob characters.
4. Distinguish Bash arrays `"${array[@]}"` and `"${array[*]}"` from `"${array}"`, `${#array[@]}`, and array slicing.
5. Use `set --`, `shift`, `for arg in "$@"`, and forwarding parameters to another command.
6. Recognize differences between Bash parameter lists, manually concatenated strings, POSIX `sh`, and PowerShell.
7. Build scripts that handle arguments safely, especially with spaces, `*` characters, leading `-` in filenames, or omitted parameters.
8. Distinguish printed text output from the **actual number of arguments** a command received.

## 2. What Are Parameters and Arguments in Bash?

An **argument** is a value supplied when invoking a command or function. A **positional parameter** is how the shell accesses the arguments of a script, function, or specific parameter context.

For example, the user runs:

```bash
bash ./inspect.sh 'bao cao.txt' '' '*.log'
```

Inside `inspect.sh`:

| Syntax | Meaning | Value in Example |
| --- | --- | --- |
| `$0` | Name used to invoke the script or shell, depending on how it is run. | `./inspect.sh` |
| `$1` | First positional argument. | `bao cao.txt` |
| `$2` | Second argument. | Empty string `''` |
| `$3` | Third argument. | Literal string `*.log` |
| `$#` | **Number of positional arguments** currently present, excluding `$0`. | `3` |
| `$@` | All positional arguments; expansion depends on quoting. | Three arguments |
| `$*` | All positional arguments, with special joining rules when double-quoted. | Three arguments or one joined string |

When calling a Bash function, `$1`, `$2`... inside the function describe the **function's own arguments**. After the function finishes, the caller context's parameter set is restored. This differs from reading an environment variable like `$PATH`, which is not a positional parameter list.

### Tenth Parameter Onward

Curly braces are required to delimit multi-digit numbers:

```bash
# Example when the script has received at least 10 arguments:
printf 'First: <%s>\n' "$1"
printf 'Tenth: <%s>\n' "${10}"
```

Writing `$10` without curly braces is normally parsed as `$1` followed by the character `0`, **not** the tenth positional parameter. Check `$#` before reading required parameters to avoid missing-argument failures, especially when `set -u` is enabled.

## 3. The Most Important Comparison Table: `$@`, `$*`, `"$@"`, `"$*"`

Suppose Bash currently holds three arguments: `alpha beta`, an empty string, and `*.txt`. The four forms behave differently:

| Expansion | Words/Arguments Produced | Boundaries and Content Preserved? | When to Use? |
| --- | --- | --- | --- |
| `"$@"` | **Each positional parameter produces a separate word**; zero parameters produce zero words. | **Yes**, including empty strings, spaces, and globs. | Forwarding arguments intact, processing each parameter individually. |
| `"$*"` | **A single word** consisting of values joined together. | **Boundaries not preserved**; original split points cannot be reliably recovered. | When you genuinely want one combined string for display. |
| Unquoted `$@` | Values may undergo further field splitting and globbing. | **No**: arguments containing spaces may split, empty arguments may vanish. | Almost never suitable for forwarding data. |
| Unquoted `$*` | Subject to field splitting and globbing per shell rules. | **No**; list structure is usually lost. | Almost never suitable for forwarding data. |

You must understand the difference in the **argument list received by the command**, rather than merely comparing text printed by `echo`. A string containing spaces can look identical to multiple arguments on screen, while the invoked program sees them differently.

> **Practical rule:** Whenever you want to "forward all script arguments to another command or function without altering them," start with `"$@"`. Use `"$*"` only when the requirement is genuinely to **combine the list into a single string**.

## 4. Argument-Counting Experiment: A Reliable View

To observe the actual argument count, create a read-only function that prints what it receives:

```bash
#!/usr/bin/env bash

show_args() {
    local label=$1
    shift

    printf '%s — count=%s\n' "$label" "$#"

    local index=1
    local value
    for value in "$@"; do
        printf '  arg[%s]=<%s>\n' "$index" "$value"
        index=$((index + 1))
    done
}

set -- 'alpha beta' '' '*.txt'

show_args 'quoted @' "$@"
show_args 'quoted *' "$*"
```

Expected output with default `IFS`:

```text
quoted @ — count=3
  arg[1]=<alpha beta>
  arg[2]=<>
  arg[3]=<*.txt>
quoted * — count=1
  arg[1]=<alpha beta  *.txt>
```

The third line of the first call preserves the literal `*.txt` thanks to `"$@"`. In the `"$*"` call, the values are merged into one string; because the second parameter is empty, there are **two consecutive spaces** between the beginning and the end when `IFS`'s delimiter is a space.

`show_args` lets you observe **parameter boundaries**. When dealing with a complex command example, this is a much better check than merely running `echo $@`.

### Why Does the Function Call `shift`?

At the start of the function, `$1` is the label `quoted @` or `quoted *` passed by the caller to describe the test. `shift` removes the **first parameter in the function's parameter set**, after which `$#` counts the exact data parameters under inspection. It does not modify the parent script's positional parameters once the function returns.

## 5. `"$@"`: Preserving Every Argument Individually

`"$@"` has special expansion behavior inside double quotes: each positional parameter is protected as a **separate word**. This differs from most other expressions in double quotes, which normally produce a single combined word.

```bash
set -- 'a b' '' '*.log'

for arg in "$@"; do
    printf 'Value: <%s>\n' "$arg"
done
```

Output:

```text
Value: <a b>
Value: <>
Value: <*.log>
```

Properties preserved:

- **Order:** `a b` precedes the empty string, followed by `*.log`.
- **Count:** Exactly three loop iterations.
- **Spaces:** `a b` remains a single argument.
- **Empty arguments:** Does not vanish.
- **Glob characters:** `*.log` remains literal, not turned into existing filenames.
- **Special shell characters:** A string containing `;`, `|`, or `$(` is passed as data, not automatically re-parsed as shell commands.

### Zero Arguments Differs from One Empty Argument

```bash
show_count() {
    printf 'count=%s\n' "$#"
}

set --
show_count "$@"       # count=0

set -- ''
show_count "$@"       # count=1
```

An empty parameter set and a parameter set with one empty string are **two distinct states**. Using `"$@"` preserves that distinction. This is why CLI wrappers can cleanly distinguish "the user passed no path" from "the user passed an empty path."

## 6. `"$*"`: Merging Everything into One String

When enclosed in double quotes, `"$*"` concatenates positional parameters into **one word**, using the **first character of `IFS`** to join the values. If `IFS` is unset, a space is used as the separator; if `IFS` is the empty string, values are concatenated directly with no separator.

```bash
set -- 'north zone' '' 'south'

show_count() {
    printf 'count=%s\n' "$#"
    printf 'value=<%s>\n' "$1"
}

show_count "$*"
```

With default `IFS`, the output is:

```text
count=1
value=<north zone  south>
```

This is **one argument** with two consecutive spaces, not three arguments.

### Pitfall: Original Boundaries Cannot Be Reliably Recovered

Two different parameter sets:

```bash
set -- 'a b' 'c'
```

and:

```bash
set -- 'a' 'b c'
```

can produce the exact same string `a b c` when using `"$*"` with space as the joiner. Once joined, the data has lost boundary information. Therefore, `"$*"` should not be used to store a parameter list and later "re-split" it expecting intact recovery.

For human-only log files, `"$*"` is sometimes adequate for compact display; however, if unambiguous logging is needed, represent each element separately, mask sensitive values, and choose a format with clear escaping rules.

## 7. How Does `IFS` Change `"$*"`?

`IFS` (*Internal Field Separator*) is a shell variable that affects certain field-splitting operations and the delimiter used by `"$*"`.

```bash
set -- 'red blue' '' 'green'

(
    IFS=:
    printf 'Joined with colon: <%s>\n' "$*"
)

(
    IFS=''
    printf 'Joined without separator: <%s>\n' "$*"
)
```

Expected output:

```text
Joined with colon: <red blue::green>
Joined without separator: <red bluegreen>
```

`:` is the first character of `IFS` in the first example, so it appears between parameters. The empty parameter still creates a join point, resulting in two adjacent `:` characters. In the second example, `IFS` is empty, so there is no separator character.

If `IFS` is a multi-character string such as `IFS=':,'`, `"$*"` uses the **first character**, namely `:`, as the separator; it does not insert the entire `:,` string between elements.

### Should You Modify `IFS` in Scripts?

Reassigning `IFS` in the shell can affect other operations in the same scope. The examples place it inside `(...)` grouping to confine its impact to a subshell. In real scripts, avoid changing `IFS` globally and forgetting to restore it, as that can alter the behavior of unquoted expansions or `read` operations.

**Important:** `"$@"` keeps every parameter separate **regardless of which character `IFS` uses**. This is a major advantage of `"$@"` over `"$*"`.

## 8. Why Do Unquoted `$@` and `$*` Usually Cause Bugs?

When parameters expand **unquoted**, the data remains subject to *word splitting* and *pathname expansion*:

```bash
set -- 'alpha beta' '' '*.txt'

# Do not use as a practical argument-forwarding pattern:
# some-command $@
# some-command $*
```

With default `IFS`:

- `alpha beta` can be split into `alpha` and `beta`.
- The empty parameter can be dropped.
- `*.txt` can expand into multiple `.txt` files in the current directory.
- The final argument count and content can **change whenever directory contents change**.

You can observe this without depending on directory globs by temporarily disabling globbing inside a subshell:

```bash
show_args() {
    printf 'count=%s\n' "$#"
    local x
    for x in "$@"; do
        printf '<%s>\n' "$x"
    done
}

(
    set -f
    set -- 'alpha beta' '' 'gamma'
    show_args "$@"
    show_args $@
)
```

With default `IFS`, the first call has three arguments (`alpha beta`, empty, `gamma`); the second call typically has three arguments **with different contents** (`alpha`, `beta`, `gamma`). Having the count coincidentally remain `3` does not prove the data was preserved.

`set -f` is used in this test to disable pathname expansion; it **does not prevent word splitting**. In practice, do not leave expansions unquoted and rely solely on `set -f` to handle parameter lists safely.

### Why Are Unquoted `$@` and Unquoted `$*` Still Distinct Syntaxes?

Bash defines two special parameters with distinct expansion rules; they should not be treated as strictly identical in every context. The shared takeaway for writing wrappers is that **neither unquoted form is reliable for preserving arbitrary lists**. The distinction most scripts need to leverage is the double-quoted pair: `"$@"` separates elements, while `"$*"` merges into one element.

## 9. Do Not Use `echo` as an Argument-Count Inspection Tool

The following commands can look identical on screen:

```bash
set -- 'a b' 'c'

echo "$@"
echo "$*"
```

Yet the first call passes **two** arguments to `echo`, whereas the second passes **one** argument. Both may print the same `a b c`, so looking at stdout is insufficient to draw conclusions.

Instead of relying only on `echo`, use an argument-counting function like `show_args` or `printf` with explicit delimiters:

```bash
for arg in "$@"; do
    printf 'argument=<%s>\n' "$arg"
done
```

When you need reproducible logging for operators, Bash offers the `%q` specifier in the `printf` builtin to display an argument in Bash-quoted form:

```bash
for arg in "$@"; do
    printf 'bash-quoted=%q\n' "$arg"
done
```

**Note:** `%q` is a **Bash** feature, not a universal POSIX `printf` specifier; its output uses shell syntax and is not a cross-language data interchange format. Do not write real passwords or tokens to logs even when quoted.

## 10. Bash Arrays: `"${array[@]}"` and `"${array[*]}"`

Bash supports **indexed arrays**: each array element is an independent value, analogous to a positional parameter.

```bash
files=('bao cao.txt' '' '*.log')

printf 'Element count=%s\n' "${#files[@]}"
```

The output is `Element count=3`.

| Bash Array Syntax | Meaning |
| --- | --- |
| `"${files[@]}"` | **Each element becomes a separate argument**, preserving empty strings. |
| `"${files[*]}"` | **All elements become one argument**, joined by the first character of `IFS`. |
| Unquoted `${files[@]}` | Subject to field splitting and pathname expansion. |
| Unquoted `${files[*]}` | Does not preserve boundaries; subject to field splitting and pathname expansion. |
| `${files[0]}` | Retrieves the element at index `0` of the indexed array. |
| `${#files[@]}` | Number of **existing elements** in the array. |
| `"${!files[@]}"` | List of **existing indices**, each index as a separate word. |

The two primary expansions correspond directly to `"$@"` and `"$*"`.

### Direct Experiment

```bash
#!/usr/bin/env bash

show_args() {
    printf 'count=%s\n' "$#"
    local item
    for item in "$@"; do
        printf '  <%s>\n' "$item"
    done
}

files=('bao cao.txt' '' '*.log')

show_args "${files[@]}"
show_args "${files[*]}"
```

Output with default `IFS`:

```text
count=3
  <bao cao.txt>
  <>
  <*.log>
count=1
  <bao cao.txt  *.log>
```

**Array principle:** When you want to pass every array element as a separate argument, write `"${array[@]}"`. When you genuinely want **one joined string**, choose `"${array[*]}"` and understand how `IFS` defines the separator.

### Common Confusion: `"$files"` Is Not the Whole Array

For a Bash indexed array, using `$files` without an index normally references **element index 0**, not the entire array:

```bash
files=('one' 'two' 'three')

printf 'First=<%s>\n' "$files"
printf 'All count=%s\n' "${#files[@]}"
```

The output is `First=<one>` and `All count=3`. Therefore, passing `"$files"` to another function does not preserve the list; you must use `"${files[@]}"`.

## 11. Empty Arrays, Empty Elements, and Sparse Indexed Arrays

An **array with no elements** differs from an **array with one empty-string element**:

```bash
empty=()
one_empty=('')

show_args() {
    printf 'count=%s\n' "$#"
}

show_args "${empty[@]}"      # count=0
show_args "${one_empty[@]}"  # count=1
```

In this straightforward indexed-array case, `"${array[@]}"` preserves the distinction accurately. Similarly, `"$@"` distinguishes zero parameters from one empty parameter.

### Indexed Arrays Need Not Have Contiguous Indices

```bash
values=()
values[2]='second'
values[5]='fifth'

printf 'Elements=%s\n' "${#values[@]}"
printf 'Indices: '
printf '<%s> ' "${!values[@]}"
printf '\n'
```

The element count is `2`, even though the highest index is `5`. Hence:

- `${#values[@]}` counts assigned elements, **not highest index plus 1**.
- `"${!values[@]}"` provides the existing indices.
- `"${values[@]}"` provides the values of existing elements without inserting empty strings for missing indices.

Iteration order over an indexed array normally follows existing indices. For associative arrays, key management differs and you should not rely on a fixed order unless explicitly defined by the application.

## 12. Parameter Lists and Arrays: Converting Back and Forth

In Bash, you can save positional parameters into an array for manipulation **without losing data boundaries**:

```bash
set -- 'first path' '' '*.json'

args=("$@")
printf 'Saved=%s\n' "${#args[@]}"

# After array processing:
set -- "${args[@]}"

printf 'Restored=%s\n' "$#"
```

Output:

```text
Saved=3
Restored=3
```

The operations `args=("$@")` and `set -- "${args[@]}"` are symmetric counterparts:

- Each positional parameter becomes **one array element**.
- Each array element becomes **one positional parameter**.

Names with spaces, asterisks, or empty strings are all preserved. Do not replace this with:

```bash
# Wrong example when boundaries must be preserved:
all="$*"
args=($all)
```

The string `all` no longer retains the original separation information; `args=($all)` also undergoes word splitting and globbing. No general inverse split can recover arbitrary argument lists from `"$*"`.

## 13. Slicing Parameter Lists with Bash Parameter Expansion

Bash supports slicing a parameter list without mutating it via `shift`, for example:

```bash
set -- 'program' 'first path' '' '*.txt'

show_args() {
    printf 'count=%s\n' "$#"
    local item
    for item in "$@"; do
        printf '<%s>\n' "$item"
    done
}

show_args "${@:2}"
show_args "${@:2:2}"
```

Meaning:

- `"${@:2}"` expands positional parameters from `$2` onward (skipping `$1`).
- `"${@:2:2}"` takes two parameters starting at `$2`.
- Double quotes preserve individual parameter boundaries, including empty elements.

Output of the two calls:

```text
count=3
<first path>
<>
<*.txt>
count=2
<first path>
<>
```

**Important difference:** This list slicing is a **Bash** feature, not universal POSIX `sh` syntax. When using offset `0`, Bash has special rules involving `$0`; learners should start with offset `1` for `$1` and offset `2` for `$2` to avoid confusion.

Arrays also support slicing:

```bash
items=('zero' 'one two' '' 'three')
show_args "${items[@]:1:2}"
```

The output is **two** arguments: `one two` and the empty string. This slicing requires no intermediate concatenation into a single string.

## 14. How Do `set --` and `shift` Modify Positional Parameters?

**`set --`** replaces the positional parameters of the current Bash context with the arguments following `--`. **`shift`** discards one or more leading parameters, moving remaining parameters down to `$1`, `$2`...

```bash
set -- 'first' 'second' 'third'

printf 'Before: count=%s first=<%s>\n' "$#" "$1"

shift
printf 'After one shift: count=%s first=<%s>\n' "$#" "$1"

shift 2
printf 'After two more shifts: count=%s\n' "$#"
```

Output:

```text
Before: count=3 first=<first>
After one shift: count=2 first=<second>
After two more shifts: count=0
```

`shift` should not be called with a count exceeding the current number of parameters without checking first; it can fail with an error. In option handlers, verify `$#` before reading `$2` or calling `shift 2`.

### `set --` in Functions and Scripts

At script level, `set -- ...` changes the script's positional parameter set from that point on. Inside a function, Bash uses a dedicated positional parameter set for the function; mutations via `shift` or `set --` inside the function do not alter the caller's positional parameters upon return.

`set --` is also a handy way to simulate arguments while learning without creating a separate script or modifying system variables. Examples in this article prefer `set --` with harmless data.

## 15. `for arg in "$@"` and the `for arg` Form

To iterate through all positional parameters, two patterns are useful:

```bash
for arg in "$@"; do
    printf 'Value=<%s>\n' "$arg"
done
```

In Bash and POSIX shells, `for arg; do ...; done` likewise iterates over positional parameters:

```bash
for arg; do
    printf 'Value=<%s>\n' "$arg"
done
```

Both forms iterate properly over an empty parameter or a name with spaces. The first form states the intent clearly even for readers new to shell scripting.

### When Do You Need `while` and `shift`?

When a parser needs to **consume** arguments in option–value pairs, Bash's `while (($# > 0)); do ... shift ...; done` can be appropriate. When you only need to inspect each argument without altering the list, `for item in "$@"` is usually shorter and safer.

Example illustrating the two distinct operations:

```bash
set -- 'a b' 'c'

# Iterate without modifying the parameter set:
for arg in "$@"; do
    printf 'Seen=<%s>\n' "$arg"
done

printf 'After for: %s\n' "$#"

# Consume each parameter:
while (($# > 0)); do
    printf 'Consume=<%s>\n' "$1"
    shift
done

printf 'After while: %s\n' "$#"
```

The `After for` line prints `2`, whereas `After while` prints `0`.

## 16. Safe Bash Wrapper Pattern for Forwarding Parameters

A wrapper often needs to invoke a real program while preserving all user-supplied arguments intact. Core pattern:

```bash
#!/usr/bin/env bash
set -euo pipefail

# some-command is an illustrative placeholder; replace with the actual tool.
exec some-command "$@"
```

Effect of `"$@"`:

- Filename `bao cao.txt` is not split.
- An empty parameter does not vanish.
- String `*.log` is not globbed into filenames.
- Data containing `;` or `|` does not create extra shell commands.

The pattern above uses Bash because of `pipefail`. In a minimal POSIX `sh` script, you can write `exec some-command "$@"` without `set -o pipefail` when POSIX compatibility is required.

**Target-tool note:** Preserving arguments accurately does not ensure values are valid to the tool. If a filename argument starts with `-`, the target program may still treat it as an option. When the tool supports the `--` end-of-options marker, apply it according to that tool's interface; do not blindly insert `--` for every program.

### Do Not Concatenate Arguments into a Command String and `eval`

Unsafe pattern:

```text
# Do not run — example of an error-prone design:
command_line="some-command $*"
eval "$command_line"
```

Here argument boundaries are lost in the string; `eval` then **re-parses** the data as Bash code. If external content contains shell constructs, unintended commands may execute. Pass the program name and arguments **separately** using `"${args[@]}"` or `"$@"`, not a manually concatenated command string.

## 17. Practical Example: CLI Parser Preserving Filenames

Suppose a script accepts the syntax:

```text
bash inspect-files.sh [--mode MODE] [--] FILE...
```

Where `--mode` accepts `check` or `preview`, and `--` ends the option section so filenames starting with `-` are not mistaken for options of **the script**.

```bash
#!/usr/bin/env bash
set -euo pipefail

usage() {
    printf 'Usage: %s [--mode check|preview] [--] FILE...\n' "$0" >&2
}

mode='check'

while (($# > 0)); do
    case "$1" in
        --mode)
            if (($# < 2)); then
                printf 'Missing value for --mode\n' >&2
                usage
                exit 2
            fi
            mode=$2
            shift 2
            ;;
        --)
            shift
            break
            ;;
        -*)
            printf 'Unknown option: %s\n' "$1" >&2
            usage
            exit 2
            ;;
        *)
            break
            ;;
    esac
done

case "$mode" in
    check|preview) ;;
    *)
        printf 'Unsupported mode: %s\n' "$mode" >&2
        exit 2
        ;;
esac

if (($# == 0)); then
    printf 'At least one FILE argument is required\n' >&2
    usage
    exit 2
fi

printf 'Mode: %s\n' "$mode"
printf 'Files: %s\n' "$#"

file_number=0
for file in "$@"; do
    file_number=$((file_number + 1))
    printf 'File %s: <%s>\n' "$file_number" "$file"
done
```

This script **only prints data**; it does not open, modify, or delete files. It exhibits good practices:

1. Checks that enough parameters remain for `--mode` before reading `$2`.
2. Uses `shift 2` after consuming an option with a value and `shift` once to discard `--`.
3. Stops parsing options when encountering the first file argument or `--`.
4. Uses `"$@"` for remaining filenames, preserving boundaries.
5. Prints values with `printf '%s'`, avoiding turning data into a format string.
6. Uses no `eval`, and does not rely on `ls` or space splitting.

Sample invocation:

```bash
bash inspect-files.sh --mode preview -- 'bao cao.txt' '' '*.log' '-draft.txt'
```

Output includes `Files: 4` and the four filenames exactly as passed. The `--` here protects how **the script parses its own parameters**, without automatically protecting every downstream program the script might invoke later.

## 18. Calling a Child Bash with `bash -c`

Another pitfall is the command:

```bash
bash -c 'printf "arg1=<%s>\n" "$1"' 'first'
```

With `bash -c COMMAND_STRING ARG0 ARG1 ...`, **the first argument after the command string** becomes `$0` of the child Bash, **not `$1`**. If you overlook this, it may look like the command "dropped" the first argument.

Pattern for deliberately passing all parameters:

```bash
set -- 'a b' '' '*.log'

bash -c '
    printf "Bash child argc=%s\n" "$#"
    for value in "$@"; do
        printf "<%s>\n" "$value"
    done
' bash "$@"
```

The `bash` argument after the command string becomes `$0` in the child Bash. Elements of `"$@"` in the parent Bash become `$1`, `$2`, `$3`... in the child; the child Bash receives all three arguments cleanly. This is how to use `bash -c` without interpolating user content into `COMMAND_STRING`.

When invoking other ordinary programs, there is no need for an extra `bash -c` layer; prefer invoking `some-command "$@"` directly to avoid another shell parsing pass.

## 19. Loops, Pipelines, and Building Arrays from Data

Parameter lists and arrays can be built from another program's output. Keep in mind that newline-delimited text output is **not** a safe format for arbitrary filenames: Unix filenames can contain newlines.

Do not write:

```text
# UNSAFE PATTERN — DO NOT RUN
files=($(find . -type f))
some-command ${files[@]}
```

This pattern undergoes field splitting and globbing, corrupting names with spaces or newlines.

### A Bash Pattern Preserving Filenames with NUL

When `find` supports `-print0`, you can use `read -r -d ''` and Bash process substitution:

```bash
#!/usr/bin/env bash

files=()

while IFS= read -r -d '' path; do
    files+=("$path")
done < <(find . -type f -print0)

printf 'Collected=%s\n' "${#files[@]}"

for file in "${files[@]}"; do
    printf 'File=<%s>\n' "$file"
done
```

In this example:

- `find ... -print0` terminates each path with a NUL byte rather than a newline.
- Bash's `read -r -d ''` reads each entry up to the NUL byte without interpreting backslashes as escapes.
- `files+=("$path")` appends **one intact element**.
- `"${files[@]}"` iterates while preserving each element.

This is a **Bash** pattern and requires `find` to support `-print0`; do not assume `read -d`, process substitution, or `-print0` are universal POSIX `sh` syntax.

### Why Shouldn't You Put the `while` Loop at the End of a Pipeline?

In standard Bash, `producer | while ...; do ...; done` can execute the loop body inside a subshell. An array modified inside that subshell does not automatically persist in the parent shell after the pipeline ends. The `done < <(producer)` form above runs the `while` loop in the current shell; understanding variable scoping is vital for automation.

## 20. `IFS`, Quoting, `PATH`, and Execution Safety

Several adjacent topics cannot be overlooked:

**`IFS` is not a parameter list.** It is the variable specifying delimiter characters for shell field splitting. Changing `IFS` does not turn a string joined via `"$*"` back into a perfectly recoverable array.

**`PATH` is not `$@`.** `PATH` is an environment variable holding directories used to locate executables (usually separated by `:` on Unix and `;` on Windows). Meanwhile `$@` holds Bash's current positional parameters. Never use `$PATH` to infer script argument lists.

**Quoting does not replace data validation.** `"$@"` and `"${array[@]}"` protect data from accidental shell splitting/globbing, yet do not prevent the target program from interpreting an argument as a dangerous option or disallowed path.

**Do not print secrets.** Many command-line arguments can contain tokens, usernames, or private paths. Functions that print all arguments should only be used in exercises with dummy data; in real systems, control logging and redact sensitive information.

**Do not infer the shell from the OS.** Bash on Linux, macOS, WSL, or Git Bash uses Bash parameter syntax. PowerShell running on Linux still uses PowerShell syntax and does not understand `"$@"` like Bash.

## 21. Brief Comparison with POSIX `sh` and PowerShell

| Need | Bash | POSIX `sh` | PowerShell |
| --- | --- | --- | --- |
| Read positional argument count | `"$#"` | `"$#"` | Depends on parameter mechanism, e.g., `$args.Count` for unbound arguments. |
| Pass all positional arguments | `"$@"` | `"$@"` | Use PowerShell lists/arrays and argument passing; do not use Bash syntax. |
| Merge into one string | `"$*"` | `"$*"` | E.g., `($items -join ' ')` if one string is truly desired. |
| Arrays | `"${array[@]}"` | No equivalent indexed array in standard POSIX. | `@(...)`, array variables, and splatting as appropriate. |
| Shift leading parameter | `shift` | `shift` | Adjust arrays or bind parameters the PowerShell way. |
| Slice parameters | `"${@:2}"` (Bash) | No guaranteed equivalent slicing syntax. | Access/slice arrays using PowerShell syntax. |

In PowerShell, `$args` is an automatic variable holding **arguments not bound to declared parameters** in contexts such as functions or scripts. It is not always a one-to-one equivalent of Bash's `"$@"`, especially when a script uses `param(...)`. Moreover, passing arguments to native programs also depends on PowerShell version and executable invocation rules.

Example of a function accepting remaining values and processing them element by element:

```powershell
function Show-Items {
    param(
        [Parameter(ValueFromRemainingArguments = $true)]
        [string[]] $Items
    )

    Write-Output "Count: $($Items.Count)"
    foreach ($item in $Items) {
        Write-Output "Item: [$item]"
    }
}

Show-Items 'one two' 'three'
```

PowerShell manages arguments as values and objects using its own mechanism; do not port Bash scripts containing `"$@"`, `IFS`, or `set --` verbatim into PowerShell expecting the same resolution rules.

## 22. Self-Check Exercises

### Exercise 1 — Two Quoted Expansions

```bash
set -- 'a b' '' '*.txt'
```

**Question:** How many arguments do `show_args "$@"` and `show_args "$*"` receive (assuming `show_args` accurately counts the arguments passed to it)?

**Suggested answer:** `"$@"` yields **3** arguments, while `"$*"` yields **1** merged argument.

### Exercise 2 — Zero Arguments vs. One Empty String

```bash
set --
printf 'Count=%s\n' "$#"

set -- ''
printf 'Count=%s\n' "$#"
```

**Question:** What are the two printed outputs and how do they relate to `"$@"`?

**Suggested answer:** `Count=0` and `Count=1` respectively. `"$@"` preserves this difference: an empty set produces zero arguments, whereas one empty parameter produces one empty argument.

### Exercise 3 — `IFS` Delimiter

```bash
set -- 'a b' '' 'c'
(
    IFS=:
    printf '<%s>\n' "$*"
)
```

**Suggested answer:** `<a b::c>`. `"$*"` joins values using `:`; the middle element is empty.

### Exercise 4 — Bash Array

```bash
items=('first file' '' '*.json')
```

**Question:** Write the command to pass all three elements of the array to function `inspect` without globbing and without dropping the empty string.

**Suggested answer:**

```bash
inspect "${items[@]}"
```

Do not use `inspect "$items"` because that does not pass the entire array.

### Exercise 5 — The Tenth Parameter

**Question:** Why must you write `"${10}"` instead of `"$10"` when reading the tenth parameter?

**Suggested answer:** `${10}` delimits the positional index `10`; `$10` is normally interpreted as `$1` followed by the character `0`.

### Exercise 6 — `shift` and the Current List

```bash
set -- 'A' 'B' 'C'
shift 2
```

**Question:** What are `$#` and `$1` afterward?

**Suggested answer:** `$#` equals `1`, `$1` equals `C`.

### Exercise 7 — `bash -c`

```bash
bash -c 'printf "<%s>\n" "$1"' 'hello'
```

**Question:** Why does the command above fail to print `hello` as the child shell's `$1`? How do you fix it?

**Suggested answer:** `hello` is assigned to `$0`. You must pass an explicit `$0` first and then the data:

```bash
bash -c 'printf "<%s>\n" "$1"' bash 'hello'
```

### Exercise 8 — Risk of the Unquoted Form

```bash
set -- 'bao cao.txt' '*.log'
some-command $@
```

**Question:** What changes can occur before `some-command` receives the arguments?

**Suggested answer:** `bao cao.txt` can be split on spaces; `*.log` can expand into existing `.log` files. You must use `some-command "$@"` if the goal is verbatim forwarding.

### Exercise 9 — Distinguishing Element Count and Indices

```bash
values=()
values[2]='two'
values[7]='seven'
```

**Question:** What is `${#values[@]}`? What can `"${!values[@]}"` be used to inspect?

**Suggested answer:** Element count is `2`, not `8`. `"${!values[@]}"` expands to the existing indices, here `2` and `7`.

### Exercise 10 — Choosing a Wrapper Design

A script must forward all user parameters to another tool and may encounter filenames containing `;`, `*`, spaces, and empty strings. Someone proposes joining them with `command_line="$*"` and then `eval "$command_line"`.

**Question:** Why is this design wrong and what should replace it?

**Suggested answer:** `"$*"` destroys list boundaries; `eval` can interpret data as shell code. Invoke the tool directly with a separate argument list, such as `exec some-command "$@"`, while validating options per the tool's interface.

## 23. Key Takeaways

- **`"$@"` is the default choice for forwarding positional parameter lists in Bash**: each value stays one argument, preserving empty strings, spaces, and glob characters.
- **`"$*"` merges parameters into one string**, joined by the first character of `IFS`; it cannot be relied upon to recover original boundaries.
- **Unquoted `$@` and `$*` easily corrupt data structures** via word splitting and pathname expansion.
- **`"${array[@]}"` corresponds to `"$@"` for Bash arrays**; `"${array[*]}"` corresponds to `"$*"` when a single joined string is desired.
- **`$#` counts positional parameters, `${#array[@]}` counts array elements**; `${10}` reads the tenth parameter.
- **`shift` and `set --` mutate the current parameter list**, while slicing such as `"${@:2}"` extracts part of the list without mutating it in Bash.
- **Never concatenate parameters into a command string and `eval` it.** Keep data separate from syntax, validate options against the target tool, and keep sensitive information out of logs.

Mastering these expansions lets you write Bash wrappers, command-line parsers, loops, and pipelines that preserve input data, exhibit testable behavior, and avoid subtle bugs when automating on Linux, macOS, or WSL.
