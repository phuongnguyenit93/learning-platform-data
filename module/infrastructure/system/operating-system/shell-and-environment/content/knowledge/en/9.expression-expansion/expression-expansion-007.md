# Word Splitting and the Role of IFS

## 1. What Problem Does This Lesson Solve?

When you enter a command, the string visible on screen does not necessarily match the argument list the program actually receives. **Word splitting** (also known as *field splitting*) is the step where POSIX/Bash shells divide certain **unquoted** expansion results into multiple fields. The special variable **IFS** (*Internal Field Separator*) specifies which characters are used as delimiters.

This is foundational knowledge in the `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` module, **Expression Expansion** chapter. Understanding this mechanism helps you write correct scripts for paths containing spaces, quoting, environment variables, stdin/stdout, pipelines, `PATH`, and exit codes—especially when comparing Bash with PowerShell.

After this lesson, you will be able to explain when word splitting happens, distinguish default IFS from a custom IFS, use `IFS= read -r` to read lines verbatim, forward parameters with `"$@"`, and iterate safely over files with special characters in their names.

## 2. One Value Can Become Multiple Arguments

Run in POSIX `sh` or Bash:

```sh
title='bao cao.txt'

# Unquoted: defaults to creating two arguments
printf '<%s>\n' $title

# Quoted: creates only one argument
printf '<%s>\n' "$title"
```

Outputs, respectively:

```text
<bao>
<cao.txt>

<bao cao.txt>
```

In the first example, the shell expands `$title` to `bao cao.txt` and then splits it into two fields on whitespace. In the second example, double quotes preserve the content as **one argument**.

Distinguish **whitespace inherent to command syntax** from **word splitting after expansion**:

```sh
IFS=:
value='mot:hai'

printf '[%s]\n' mot:hai     # one literal argument
printf '[%s]\n' $value   # two arguments from variable expansion
printf '[%s]\n' "$value" # one quoted argument
```

Setting `IFS=:` does not cause the literal string `mot:hai` to split. The shell parsed the original command syntax before substituting variables. Run examples inside a **subshell** when working interactively if you do not want to alter IFS in your current session:

```sh
(
    IFS=:
    value='mot:hai'
    printf '[%s]\n' $value
)
```

## 3. Where Does Word Splitting Sit in the Expansion Pipeline?

For a typical Bash command, visualize it as:

```mermaid
flowchart TD
    A["Shell parses command syntax"] --> B["Variable, command, arithmetic expansion ..."]
    B --> C{"Quoted or in a split-exempt context?"}
    C -->|"No"| D["Word splitting using IFS"]
    C -->|"Yes"| E["Preserve argument boundaries"]
    D --> F["Pathname expansion (glob), if eligible"]
    F --> G["Remove syntactic quotes"]
    E --> G
    G --> H["Execute command or pass argv"]
```

In POSIX `sh`/Bash, word splitting normally applies to the **unquoted results** of:

- Variable/parameter expansion: `$name`, `${name}`.
- Command substitution: `$(command)` (and legacy backtick form).
- Arithmetic expansion: `$((expression))`, in applicable contexts.

Word splitting **does not** happen identically everywhere. Special cases to remember:

1. Using `"$value"` as a command argument: expands the variable without word splitting or globbing.
2. Using `value=$other` as a shell assignment: the right-hand side does not undergo word splitting/pathname expansion like an ordinary command argument.
3. Using `"$@"`: each positional parameter is preserved as **a separate argument**, unlike a scalar string variable.
4. Inside Bash's `[[ ... ]]` construct, variable expansions do not undergo ordinary word splitting as external command arguments do.
5. Direct patterns like `*.log` undergo pathname expansion, not IFS word splitting.

**Quoting does not stick to a variable.** Using single quotes during assignment (`value='a b'`) only protects the value at assignment time; if you later write `$value` unquoted, the shell can still split it.

## 4. Default IFS, Custom IFS, and Empty IFS

### 4.1. Unset IFS: Space, Tab, Newline

POSIX `sh` and Bash default to three separator characters when IFS is **unset**: **space**, **horizontal tab**, and **newline**. Consecutive characters from this *IFS whitespace* set normally act as a single delimiter, and leading/trailing IFS whitespace in the expansion result is stripped.

```sh
(
    unset IFS
    text='   mot    hai   ba   '
    set -- $text
    printf 'Số trường: %s\n' "$#"
    printf '<%s>\n' "$@"
)
```

Output:

```text
Số trường: 3
<mot>
<hai>
<ba>
```

`set --` resets the shell's positional parameters; `$#` is the parameter count. Because the example runs inside `( ... )`, changes do not affect the outer shell.

### 4.2. IFS with Non-Whitespace Characters

Example setting IFS to a colon:

```sh
(
    IFS=:
    record='lan:editor:/home/lan'
    set -- $record
    printf 'Số trường: %s\n' "$#"
    printf '<%s>\n' "$@"
)
```

The output consists of three fields: `lan`, `editor`, and `/home/lan`. Spaces are no longer delimiters when IFS contains only `:`.

When IFS contains **non-IFS-whitespace** characters, consecutive delimiters can produce **empty fields**. In Bash:

```bash
(
    IFS=:
    record='an::quantri'
    set -- $record
    printf 'Số trường: %s\n' "$#"
    printf '<%s>\n' "$@"
)
```

This example yields three fields: `an`, an **empty field** in the middle, and `quantri`. Rules for empty fields at the **start or end** of a string—or when IFS mixes whitespace and non-whitespace characters—are more intricate. Do not rely on word splitting to parse structured formats when every empty field must be preserved reliably.

### 4.3. Empty IFS Differs from Unset IFS

```sh
(
    unset IFS
    text='mot hai'
    set -- $text
    printf 'IFS chưa đặt: %s trường\n' "$#"
)

(
    IFS=
    text='mot hai'
    set -- $text
    printf 'IFS rỗng: %s trường\n' "$#"
)
```

The outputs are **2 fields** and **1 field**, respectively. `unset IFS` restores default splitting rules, while `IFS=` disables IFS field splitting here. However, an empty IFS **does not disable subsequent pathname expansion (globbing)**. To protect data reliably, still quote it.

| IFS | Typical Behavior on Unquoted Variable |
|---|---|
| Unset (`unset IFS`) | Splits on default space, tab, newline |
| Only IFS whitespace | Splits on specified whitespace; typically trims leading/trailing whitespace |
| Contains `:`, `,`, or other non-whitespace | Splits on those characters; adjacent delimiters can yield empty fields |
| Empty (`IFS=`) | Does not split on IFS, though globbing can still occur |

### 4.4. Change IFS Within an Explicit Scope

IFS affects subsequent expansions and `read` calls, so avoid uncontrolled global mutations:

```sh
(
    IFS=:
    value='a:b:c'
    set -- $value
    printf '<%s>\n' "$@"
)
# IFS outside the subshell keeps its original state
```

If you must save and restore IFS in the current shell, you must distinguish **previously unset IFS** from **set-empty IFS**. A naive `old=$IFS` does not preserve that distinction. A subshell is usually much easier to reason about.

## 5. Double Quotes Protect Argument Boundaries

```sh
file='./bao cao thang 12.log'

# Correct: filename with spaces is passed as one argument
grep 'ERROR' "$file"

# Wrong: split on default whitespace
grep 'ERROR' $file
```

Inside single quotes, the shell does not expand variables:

```sh
name='Lan'
printf '<%s>\n' '$name'   # prints literal $name
printf '<%s>\n' "$name"   # prints Lan
printf '<%s>\n' $name     # expands and may split
```

**Quote characters inside a variable's value are not re-interpreted as shell syntax:**

```sh
args='"bao cao.txt"'
printf '<%s>\n' $args
```

The `"` characters in `args` are data and cannot group the two words after the variable is expanded. Never use `eval` to "fix" this: `eval` can interpret untrusted data as executable commands. Keep each value in its own proper variable or use parameter lists/arrays.

## 6. Word Splitting Differs from Pathname Expansion

After word splitting, fields containing `*`, `?`, or `[...]` can undergo **pathname expansion (globbing)**.

```bash
pattern='*.log'

# If .log files exist, can print multiple filenames
printf '<%s>\n' $pattern

# Always prints literal *.log
printf '<%s>\n' "$pattern"
```

Even with an empty `IFS=`, an unquoted `$pattern` expansion can trigger globbing. That is why **changing IFS cannot replace quoting**.

| Syntax | Split by IFS? | Glob-Expanded? |
|---|---|---|
| `$value` used as command argument | Potentially | Potentially |
| `"$value"` | No | No |
| Literal `*.log` | Not via IFS | Yes |
| `value=$other` as shell assignment | Not per ordinary command-arg rules | Not per ordinary command-arg rules |
| `"$@"` | Keeps each parameter independent | No |

Quoting also does not stop a filename starting with `-` from being parsed by the **target program** as an option flag. When a tool supports it, use `--` to end options, or pass paths prefixed with `./`. Quoting and option-termination are two separate safety layers.

## 7. Positional Parameters: `"$@"` and `"$*"`

Consider three positional parameters:

```sh
set -- 'bao cao.txt' 'du lieu.csv' ''
printf '<%s>\n' "$@"
```

Output:

```text
<bao cao.txt>
<du lieu.csv>
<>
```

`"$@"` expands to **three separate arguments** (including the trailing empty one). By contrast, `"$*"` joins all parameters into **a single string** using the first character of IFS (usually a space).

```sh
(
    IFS=:
    set -- 'bao cao.txt' 'du lieu.csv' ''
    printf 'Ghép: <%s>\n' "$*"
    printf 'Từng mục: <%s>\n' "$@"
)
```

The first line prints `Ghép: <bao cao.txt:du lieu.csv:>` as a single content argument; the second line still prints three separate items. Unquoted `$@` and `$*` have special splitting rules and are unsuitable for safely forwarding arguments.

When writing a POSIX `sh` wrapper:

```sh
#!/bin/sh
# Forward each parameter intact to the real tool
exec some_tool "$@"
```

`exec` replaces the shell process with the target program on success. `some_tool` is an illustrative placeholder to replace; `"$@"` preserves the caller's exact argument count and boundaries.

## 8. IFS and the `read` Builtin

IFS also governs how `read` parses and assigns fields. To preserve a full line verbatim—including leading/trailing spaces and backslashes:

```sh
while IFS= read -r line || [ -n "$line" ]; do
    printf '<%s>\n' "$line"
done < input.txt
```

What each part means:

- `IFS=` scoped to `read` prevents trimming leading/trailing whitespace.
- `-r` makes `read` keep backslashes intact rather than treating them as escapes.
- `line` receives the line content without the terminating newline.
- `|| [ -n "$line" ]` handles a final line that has data without a trailing newline.
- `done < input.txt` reads input from the file via stdin rather than building a massive argument list from file contents.

Given a file:

```text
  Lan Nguyen
\server\share\file
```

the loop preserves the two leading spaces on line one and the backslashes on line two.

### 8.1. Splitting a Line on a Simple Delimiter

```sh
IFS=: read -r user role home <<'DATA'
lan:editor:/home/lan
DATA

printf 'user=<%s> role=<%s> home=<%s>\n' "$user" "$role" "$home"
```

`read` extracts fields separated by `:`. When the field count does not match the variable count, the last variable follows remainder-assignment rules and missing variables are set empty; do not assume this is a full parser for arbitrary formats.

**IFS is not a standard CSV parser:**

```sh
IFS=, read -r name city note <<'DATA'
"Nguyen, Lan",Ha Noi,"ghi chu"
DATA
```

Here, the comma **inside the CSV quotes** is still treated by `read` as a delimiter. `read` understands neither CSV quoting/escaping, embedded newlines, nor other CSV subtleties. Use a CSV library whenever data is structured.

### 8.2. Do Not Confuse IFS with Variable Scope in Pipelines

```sh
count=0
printf 'a\nb\n' | while IFS= read -r line; do
    count=$((count + 1))
done
printf 'count=%s\n' "$count"
```

In many shells, pipeline stages execute in **subshells**, so mutations to `count` inside the loop do not carry back to the parent shell. Certain Bash versions/configurations have exceptions (such as `lastpipe`). When you need the counter after the loop and the source is a file, use `done < file`. If the source is a command, Bash can use process substitution `done < <(command)`, though that syntax is not POSIX `sh`.

## 9. Command Substitution and Trailing-Newline Stripping

`$(command)` substitutes a command's stdout. POSIX `sh`/Bash **strips trailing newlines** from command substitution output, even when enclosed in double quotes.

```sh
value=$(printf 'a  b\n\n')
printf '[%s]\n' "$value"
```

Only **one argument** containing `a  b` remains. If changed to:

```sh
printf '[%s]\n' $value
```

word splitting under default IFS splits it further into `a` and `b`. **Trailing-newline stripping** and **word splitting** are two separate steps.

A serious bug when handling paths is capturing `find` output via command substitution:

```sh
# Unsafe if filenames contain spaces, tabs, or newlines
for file in $(find . -name '*.log'); do
    printf '<%s>\n' "$file"
done
```

Text output from `find` gets split on IFS and can then undergo pathname expansion. Quoting `"$file"` inside the loop **cannot repair filename boundaries already broken earlier**. You cannot store NUL bytes in a Bash shell variable and use command substitution to split filenames safely; read a **NUL-delimited stream directly** instead.

## 10. Safe Filename-Handling Patterns

### 10.1. When You Have a Glob Pattern: Iterate Directly

```sh
for file in ./*.log; do
    [ -f "$file" ] || continue
    printf 'Đang xử lý: <%s>\n' "$file"
done
```

The pattern `./*.log` undergoes **pathname expansion** directly in the shell, producing each filename independently, even those containing spaces. Inside the loop, `"$file"` preserves the name. `[ -f ... ] || continue` skips the literal pattern if no files match on shells that do not remove unmatched globs. This pattern is non-recursive by default and normally excludes hidden dotfiles.

### 10.2. Bash: Use NUL When Filenames Come from an External Command

```bash
#!/usr/bin/env bash

while IFS= read -r -d '' file; do
    printf 'Tên tệp: <%s>\n' "$file"
done < <(find ./logs -type f -name '*.log' -print0)
```

`-print0` separates each name with a NUL byte rather than a newline. On Unix, filenames can contain spaces, tabs, newlines, quotes, and backslashes, but **cannot contain NUL bytes**. `read -r -d ''` is **Bash** syntax reading up to NUL; `< <(...)` is Bash process substitution. Do not run this snippet under POSIX `sh`.

If you only need to pass filenames to a processing tool, let `find` batch them directly:

```sh
find ./logs -type f -name '*.log' -exec grep -l 'ERROR' {} +
```

Or on systems with `xargs -0`:

```sh
find ./logs -type f -name '*.log' -print0 |
    xargs -0 grep -l 'ERROR'
```

The `-print0` and `-0` pair preserves filename boundaries across a pipe. With `xargs`, check whether your version invokes the target command on empty input; GNU `xargs -r` avoids this, though `-r` is not universal. These tools also batch filenames to respect OS argument-list size limits.

### 10.3. When Processing Text Lines, Do Not Build an Argument List

```sh
# Input file holds text lines, not a list of filenames
while IFS= read -r line || [ -n "$line" ]; do
    printf 'Xử lý: <%s>\n' "$line"
done < data.txt
```

Here the program reads sequentially from **stdin**. There is no reason to load an entire file into a variable and loop with `for part in $data`—doing so splits incorrectly on whitespace and risks hitting argument size limits or losing line structure.

## 11. IFS Does Not Control Every Kind of Splitting

The name *Internal Field Separator* can mislead learners into thinking changing IFS alters every separator in the shell. In reality:

- **Original command words:** spaces separating tokens in the command line are handled by the parser, not switched to `:` because `IFS=:` was set.
- **Quoting:** quotes determine what stays data and what expands; IFS never overrides quoting.
- **Globbing:** `*.txt` expands against filenames independently of IFS splitting.
- **PATH:** Unix systems use `:` to separate directories in `PATH` by convention regardless of IFS. Windows typically uses `;`.
- **Pipelines:** `|` connects stdout to stdin and does not turn data into arguments via shell IFS.
- **External programs:** `awk`, `cut`, `sort`, CSV/JSON parsers, and programming languages follow their own parsing rules rather than inheriting the calling shell's IFS.

For example, `IFS=:` does not cause `grep` to split `a:b:c` into fields; it affects only shell expansions subject to word splitting and specific builtins.

## 12. Comparison with Fish, PowerShell, and CMD

The rules above apply primarily to **POSIX `sh` and Bash**. Do not assume other shells share this behavior by default.

| Shell | Argument/String Approach | Illustrative Example |
|---|---|---|
| POSIX `sh`/Bash | Unquoted variable expansions can split by IFS and then glob | `IFS=:; set -- $record` |
| Fish | Uses element lists; does not perform POSIX IFS word splitting | `string split ':' -- "$record"` |
| PowerShell | Variables, arrays, cmdlets, and object pipelines; explicit string splitting | `$record.Split(':')` |
| CMD | Has `%VAR%` expansion, `for /f`, and batch-specific syntax | `for /f "tokens=1,2 delims=:" %%A in (data.txt) do ...` |

**Fish** example:

```fish
set record "lan:editor:/home/lan"
set parts (string split ':' -- "$record")
printf '<%s>\n' $parts
```

**PowerShell** example:

```powershell
$record = 'lan:editor:/home/lan'
$parts = $record.Split(':')
$parts | ForEach-Object { "<$_>" }
```

PowerShell does not automatically apply Bash's IFS splitting when passing a string variable to a cmdlet. When invoking `.exe` programs from PowerShell, consider the native argument-passing rules of your PowerShell version and Windows environment rather than applying Bash IFS logic.

In **CMD**, `for /f` can split tokens by configured delimiters, yet CMD's rules are not equivalent to `IFS= read`. Inside `.bat`/`.cmd` files, loop variables use `%%A`, whereas interactively in CMD they use `%A`.

## 13. Common Errors and Fixes

| Symptom | Cause | Fix |
|---|---|---|
| `cd: too many arguments` | Path with spaces from unquoted variable | Use `cd "$dir"` |
| `[: too many arguments` | Variable inside `[ ... ]` test was split | Use `[ -n "$value" ]` |
| `for f in $files` breaks filenames | Filenames stored space-delimited in a string | Glob directly, use a Bash array, or use a NUL stream |
| String `*.log` turns into multiple filenames | Pathname expansion after unquoted expansion | Use `"$pattern"` to keep it literal |
| `read` drops leading spaces | IFS trimming behavior | Use `IFS= read -r line` |
| `read` drops backslashes | Missing `-r` | Add `-r` |
| `for f in $(find ...)` corrupts filenames | Command substitution followed by word splitting/globbing | Use `find -exec` or `-print0` with a NUL reader |
| IFS mis-splits quoted CSV | IFS does not understand CSV quoting/escaping | Use a CSV library |
| `"$*"` loses parameter boundaries | Joins all parameters into one string | Use `"$@"` |
| Subsequent commands change unexpectedly | Modified IFS in global scope | Scope IFS to a subshell or tight block |

### Caution When Concatenating Command Strings

```sh
target='file one.txt; echo NOT_A_COMMAND'
printf '%s\n' "$target"
```

The `;` inside the **data value** `"$target"` does not turn into a command terminator. Use quoting to keep data as data. If you concatenate data into a string and pass it to `eval` or `sh -c`, the data can be **re-parsed as command code**. Never use `eval` to work around word splitting errors; pass arguments via `"$@"`, Bash arrays, stdin, or structured interfaces.

## 14. Practice Exercises with Answers

### Exercise A — How Many Arguments From One Variable?

```sh
(
    unset IFS
    message='  an   binh  '
    set -- $message
    printf 'A=%s\n' "$#"

    set -- "$message"
    printf 'B=%s\n' "$#"
    printf 'Nội dung B=<%s>\n' "$1"
)
```

**Answer:** `A=2` due to word splitting under default IFS; `B=1` because quoted expansion preserves both leading/trailing whitespace and the three spaces between the two words.

### Exercise B — Testing IFS as a Colon

```sh
(
    IFS=:
    value='red:green:blue'
    set -- $value
    printf 'Số trường=%s\n' "$#"
    printf '[%s]\n' "$@"
)
```

**Answer:** Three fields: `red`, `green`, `blue`. Changing `set -- $value` to `set -- "$value"` yields only **one** field containing the entire string.

### Exercise C — Preserving Line Whitespace and Backslashes

```sh
printf '  line one  \npath\\to\\file\n' > lines.txt

while IFS= read -r line || [ -n "$line" ]; do
    printf 'Đọc=<%s>\n' "$line"
done < lines.txt
```

**Answer:** The first line retains two spaces at start and end; the second line preserves all backslashes. Try removing `IFS=` or `-r` and compare outputs.

### Exercise D — Choosing How to Iterate Over a File List

A `logs` directory contains `a.log`, `b report.log`, and a filename containing a newline. Which approach avoids breaking name boundaries?

1. `for f in $(find logs -name '*.log')`.
2. `find logs -type f -name '*.log' -exec grep -l 'ERROR' {} +`.
3. `for f in $files` when `files` holds space-separated names.

**Answer:** **Option 2** passes each path as a separate argument. If you need to run multiple commands per file in Bash, use a `while IFS= read -r -d ''` loop reading `find -print0` output as shown in Section 10.2.

## 15. Self-Check Before Automating

Before expanding a variable in the shell, determine:

1. Does the variable represent **one string** or a **list of items**?
2. Do you want to preserve the string whole or **intentionally split** it into multiple arguments?
3. Could there be spaces, tabs, newlines, quotes, `*` globs, or filenames starting with `-`?
4. Is the delimiter format strictly controlled, or is it really CSV/JSON needing a proper parser?
5. Are you running POSIX `sh`, Bash, Fish, PowerShell, or CMD?

Practical rule: **quote expansions carrying data** (such as `"$file"`), **use `"$@"` to forward existing arguments**, and rely on unquoted word splitting only when you fully understand IFS, globbing, and the data format. For dynamic path lists, use boundary-preserving mechanisms like globs, Bash arrays, or NUL streams.

### Additional Technical References

- [GNU Bash Manual — Word Splitting](https://www.gnu.org/software/bash/manual/html_node/Word-Splitting.html).
- [GNU Bash Manual — Shell Expansions](https://www.gnu.org/software/bash/manual/html_node/Shell-Expansions.html).
- [GNU Bash Manual — Special Parameters](https://www.gnu.org/software/bash/manual/html_node/Special-Parameters.html).
- [POSIX Shell Command Language — Field Splitting](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/V3_chap02.html).
