# Single Quotes and Double Quotes in POSIX-Style Shells

> **Chapter:** Quoting and Characters
>
> **Module:** `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` — Master the command-line environment through shells, paths, quoting, environment variables, I/O streams, pipelines, and exit codes. Practice writing scripts, controlling processes, configuring PATH, and distinguishing Bash from PowerShell to automate tasks safely and verifiably.

In POSIX-style shells, `'$HOME'` and `"$HOME"` carry two different meanings: the first expression is literal text containing a dollar sign and variable name, whereas the second **expands** the variable to its actual value. For paths containing spaces or `*` characters, placing quotes also determines whether data is passed intact as **one argument** or can be split into multiple arguments or filenames.

**Quoting** is not just string formatting: it defines the boundary between **shell syntax** and **data**. This lesson focuses on POSIX `sh` rules so you can apply them safely to paths, environment variables, pipelines, scripts, and commands invoked from the shell.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish single quotes (`'...'`), double quotes (`"..."`), backslash (`\`), and unquoted cases.
2. Predict when `$name`, `$(command)`, and `$((expression))` are expanded.
3. Recognize *field splitting* and *pathname expansion* (globbing) during unquoted expansions.
4. Pass a single argument containing spaces, semicolons, asterisks, quotes, or an empty string properly.
5. Forward a script's parameter list using `"$@"`.
6. Use quoting properly in variable assignments, paths, redirections, command substitution, and here-documents.
7. Distinguish POSIX `sh` syntax from Bash and PowerShell, while avoiding re-evaluating untrusted data as command code.

## 2. How Does the Shell Process Quoted Regions?

Conceptually, the shell identifies command structure and quoted regions first, then performs permitted expansions. Results may undergo field splitting and globbing in contexts where allowed. Finally, quote characters **serving as syntax** are removed before the program receives its arguments.

```mermaid
flowchart TD
    A["Shell reads command line"] --> B["Recognizes words, operators, quoted regions"]
    B --> C["Performs permitted expansions"]
    C --> D["Field splitting and globbing where context allows"]
    D --> E["Removes syntactic quotes; builds arguments"]
    E --> F["Runs builtin, function, or program"]
```

The diagram is only a learning model; the POSIX specification includes additional detailed rules for variable assignments, redirection, and different expansions.

| Syntax | Meaning | Typical Result |
| --- | --- | --- |
| `'$name'` | Keep literal. | One argument containing `$name`. |
| `"$name"` | Expand variable and keep result as one normal argument. | Value with spaces remains one argument. |
| `$name` | Unquoted variable expansion. | Subject to field splitting and globbing. |
| `'*.txt'` | Literal `*`. | String `*.txt`. |
| `"*.txt"` | Literal `*`. | String `*.txt`. |
| `*.txt` | Unquoted filename pattern. | May expand to multiple matching filenames. |
| `''` or `""` | Quoted empty string. | One empty argument. |

**Rule:** Quotes used as syntax normally do not become characters of the argument. To pass a *literal* quote inside data, you must represent it explicitly.

## 3. Single Quotes: `'...'` Keeps Content Literal

In POSIX `sh`, almost every character between two single quotes is preserved literally. `$` does not trigger variable expansion, `*` does not trigger globbing, and `;` does not separate statements.

```sh
name='Lan'

printf '<%s>\n' '$name'
printf '<%s>\n' '*.log'
printf '<%s>\n' 'a;b|c & d'
```

Output:

```text
<$name>
<*.log>
<a;b|c & d>
```

### 3.1. Backslash inside single quotes is an ordinary character

```sh
printf '%s\n' 'C:\Tools\bin'
printf '%s\n' 'a\nb'
```

Both strings print verbatim because `\` inside single quotes does not escape the next character. The `%s` format specifier also does not decode escapes inside **data**. If another program or `printf`'s `%b` format processes escapes, that is a rule of the **receiving program**, not of single quotes in the shell.

### 3.2. You cannot place `'` directly inside `'...'`

The following example does not produce the intended string:

```text
'It's ready'
```

The `'` in `It's` closes the single-quoted region. You can use double quotes or concatenate three adjacent quoted segments:

```sh
printf '%s\n' "It's ready"
printf '%s\n' 'It'"'"'s ready'
```

Both lines print `It's ready`. In the second approach, the segments `'It'`, `"'"`, and `'s ready'` concatenate into the **same word**, not three arguments.

**When to use:** Single quotes suit literal text that does not require variable expansion or running commands.

## 4. Double Quotes: `"..."` Still Allows Expansion

Double quotes do **not** mean completely literal. Expressions like `$var`, `${var}`, `$(command)`, and `$((expression))` still operate inside double quotes. The main difference is that a scalar variable's result is protected from automatic splitting on whitespace or globbing.

```sh
name='Lan Nguyen'
pattern='*.txt'

printf 'Name: <%s>\n' "$name"
printf 'Literal: <%s>\n' '$name'
printf 'Pattern: <%s>\n' "$pattern"
printf 'Command: <%s>\n' "$(printf hello)"
printf 'Arithmetic: <%s>\n' "$((2 + 3))"
```

Output:

```text
Name: <Lan Nguyen>
Literal: <$name>
Pattern: <*.txt>
Command: <hello>
Arithmetic: <5>
```

With `"$name"`, the program receives **one** argument `Lan Nguyen`. If you use unquoted `$name` in a normal argument context, the shell can split it into two arguments `Lan` and `Nguyen`.

### 4.1. Backslash has limited effect inside double quotes

Inside POSIX double quotes, a backslash has special meaning primarily before `$`, backtick, `"`, `\`, or newline. It does not escape arbitrary characters.

```sh
name='Lan'

printf '%s\n' "Value: $name"
printf '%s\n' "Literal variable: \$name"
printf '%s\n' "He said \"hello\""
printf '%s\n' "Backslash: \\"
printf '%s\n' "a\nb"
```

Output:

```text
Value: Lan
Literal variable: $name
He said "hello"
Backslash: \
a\nb
```

On the last line, `\n` does not automatically become a newline when the shell processes double quotes. In `printf '%s\n'`, the newline comes from the **format string** `'%s\n'`; the data `"a\nb"` retains the pair of characters `\` and `n`.

### 4.2. Double quotes still allow command substitution

```sh
printf '<%s>\n' 'Today: $(date)'
printf '<%s>\n' "Today: $(date)"
```

The first line prints the literal string `$(date)`. The second executes command substitution and prints the output from `date` on the running machine. Therefore, if you do not want the shell to execute an expression, using single quotes is clearer.

## 5. Unquoted: Field Splitting and Globbing

When a variable is expanded in an argument position without quotes, the result can typically undergo two steps:

1. **Field splitting:** splitting fields according to `IFS` (*Internal Field Separator*); the default value usually contains space, tab, and newline.
2. **Pathname expansion:** expanding fields that still contain pattern characters such as `*`, `?`, `[...]` into matching filenames when possible.

Try counting arguments using a POSIX-syntax function:

```sh
show_args() {
    printf 'Count=%s\n' "$#"
    for item do
        printf '<%s>\n' "$item"
    done
}

value='hello world'
show_args "$value"
show_args $value
```

With the default `IFS`, the output is:

```text
Count=1
<hello world>
Count=2
<hello>
<world>
```

The syntax `for item do ... done` iterates over the function's positional parameters and is valid in POSIX `sh`.

### Globbing depends on directory contents

```sh
pattern='*.md'
printf '<%s>\n' "$pattern"
printf '<%s>\n' $pattern
```

The first line prints `<*.md>` regardless of whether the current directory contains `.md` files. The second line can print multiple filenames if the pattern matches; if nothing matches, POSIX shells normally keep the pattern literal. The result of an unquoted expansion **can depend on filesystem data**, not just the variable string.

**Important distinction:** A variable value containing `;` or `|` does not automatically create new shell operators after expansion:

```sh
value='a;b|c'
printf '<%s>\n' "$value"
```

This is purely data. Code execution risk arises when a script actively feeds a string back into the parser using `eval` or `sh -c` with unsafely concatenated code.

## 6. Empty Values vs. No Arguments

Empty single quotes `''` and empty double quotes `""` produce **one intentional empty argument**.

```sh
show_count() {
    printf 'Count=%s\n' "$#"
}

show_count ''
show_count ""
show_count
```

The three results are `1`, `1`, and `0`, respectively. Argument count is important information: many programs clearly distinguish "the user supplied an empty string" from "the user supplied no argument."

When a variable is unset:

```sh
unset optional
show_count "$optional"
show_count $optional
```

In a POSIX shell in normal mode, the first line produces one empty argument; the second line can produce zero arguments. If `set -u` is enabled, reading an unset variable directly can cause an error. For optional variables, you can use `"${optional-}"` to provide an empty string fallback.

## 7. `"$@"`: The Crucial Exception to Double Quotes

`"$@"` expands into **each positional parameter individually**, preserving the content of every parameter, including empty ones. This is the most important tool when writing wrapper scripts.

```sh
set -- 'one two' '' '*.txt'

show_args() {
    printf 'Count=%s\n' "$#"
    for item do
        printf 'Arg=<%s>\n' "$item"
    done
}

show_args "$@"
```

Output:

```text
Count=3
Arg=<one two>
Arg=<>
Arg=<*.txt>
```

| Syntax | What Happens |
| --- | --- |
| `"$@"` | Preserves each argument intact, without merging or dropping empty arguments. |
| Unquoted `$@` | Subject to field splitting and globbing. |
| `"$*"` | Joins all into **one** string, using the first character of `IFS` as the separator when applicable. |
| Unquoted `$*` | Subject to field splitting and globbing; does not preserve argument boundaries. |
| `"$1"` | Only the first parameter, not the entire list. |

Wrapper pattern:

```sh
#!/bin/sh
exec some-command "$@"
```

`some-command` is an illustrative program name. When runnable, `exec` replaces the current shell process with the target program, and `"$@"` forwards the exact parameter list. When there are no parameters, `"$@"` expands to **zero arguments**, rather than one empty argument.

## 8. Concatenating Quoted Regions and Delimiting Variable Names

POSIX shells concatenate adjacent segments into the same word, even when quoted in different ways:

```sh
name='Mai'
ext='.txt'

printf '<%s>\n' 'user-'"$name""$ext"
printf '<%s>\n' "prefix-${name}-suffix"
printf '<%s>\n' 'literal $HOME; name='"$name"
```

Output:

```text
<user-Mai.txt>
<prefix-Mai-suffix>
<literal $HOME; name=Mai>
```

In the first example, `'user-'`, `"$name"`, and `"$ext"` are not split into three arguments because they are adjacent.

The syntax `"${name}_server"` lets the shell understand that the variable name is `name`, then append `_server`. If you write `"$name_server"`, the shell looks for a variable named `name_server` instead of `name`.

## 9. Backslash Outside Quoted Regions

Outside quotes, a backslash can protect the following character from special shell interpretation:

```sh
printf '<%s>\n' one\ word
printf '<%s>\n' a\;b
printf '<%s>\n' a\*b
```

Output:

```text
<one word>
<a;b>
<a*b>
```

- `one\ word` contains a literal space inside one argument.
- `a\;b` does not create two statements separated by `;`.
- `a\*b` does not glob; `*` becomes data.

A backslash immediately before a newline can continue a command line:

```sh
printf '%s\n' \
  'hello world'
```

There must be no spaces after the line-continuation `\`, because the backslash must sit directly before the newline. Using `"$variable"` is usually much more readable than trying to escape individual characters of a variable with complex contents.

## 10. Variable Assignments and Default Values

A simple variable assignment in a POSIX shell has different expansion rules from an ordinary command argument. For example:

```sh
name='Lan Nguyen'
copy=$name

printf 'Copy=<%s>\n' "$copy"
```

The output is `Copy=<Lan Nguyen>`. The assignment `copy=$name` does not trigger field splitting like `some-command $name` in an argument context. Even so, writing `copy="$name"` usually makes the intent clearer to readers.

Use parameter expansion to handle missing and empty values:

```sh
unset mode
printf '<%s>\n' "${mode-development}"
printf '<%s>\n' "${mode:-development}"

mode=''
printf '<%s>\n' "${mode-development}"
printf '<%s>\n' "${mode:-development}"
```

Output:

```text
<development>
<development>
<>
<development>
```

- `${mode-default}` uses the default only when the variable is **unset**.
- `${mode:-default}` uses the default when the variable is **unset or empty**.
- Double quotes around `${...}` protect the resulting value from field splitting and globbing.

The two expressions above do not assign back to the variable; if you want to store the default in the variable, use an explicit assignment or the `:=` operator with an assignable variable.

## 11. Quoting Paths and I/O Redirection

When a path contains spaces, expanding the variable inside double quotes ensures the program receives the intact filename:

```sh
file='./reports/ket qua thang 12.txt'
printf 'Target=<%s>\n' "$file"
```

A safe example inside a practice directory:

```sh
mkdir -p './quoting-lab'
output='./quoting-lab/ket qua.txt'

printf 'hello\n' > "$output"
cat "$output"
```

The `>` character **outside quotes** is the redirection operator, while `"$output"` is the filename data. This practice snippet can overwrite an existing file with the same name; run it only in a test directory and do not use important filenames.

A filename starting with `-` can be interpreted by the target program as an option even when quoted. For a file named `-report.txt`, you can pass a path with a directory prefix:

```sh
file='./-report.txt'
cat "$file"
```

Some tools support `--` to mark the end of options, but you should not assume every POSIX utility supports it identically.

## 12. When Should `*` Intentionally Be Left Unquoted?

If you need to **expand a list of files**, the glob character must stay outside quotes; the variable portion of the path still needs protection:

```sh
report_dir='./reports 2026'

for file in "$report_dir"/*.txt
do
    [ -f "$file" ] || continue
    printf 'Found=<%s>\n' "$file"
done
```

Here:

- `"$report_dir"` protects spaces in the directory name.
- The `*.txt` part is unquoted because we want the shell to find matching files.
- `"$file"` protects the intact filename when passed to `printf`.
- If no file matches, the pattern expression can remain unexpanded; the `[ -f "$file" ]` test skips that case.

Do not use `for file in $(ls "$report_dir")` to iterate over filenames: the text output of `ls` does not preserve boundaries for filenames containing whitespace or newlines.

## 13. Command Substitution Inside and Outside Double Quotes

`$(command)` runs a command and substitutes its stdout content, stripping trailing newlines according to shell rules.

```sh
show_args() {
    printf 'Count=%s\n' "$#"
    for item do
        printf '<%s>\n' "$item"
    done
}

show_args "$(printf 'one two')"
show_args $(printf 'one two')
```

With default `IFS`, the first call has **one** argument `one two`; the second typically has two arguments `one` and `two`.

In an assignment:

```sh
result="$(printf 'one two\n')"
printf 'Result=<%s>\n' "$result"
```

The output is `Result=<one two>`. Command substitution is not an appropriate mechanism for transporting binary data or content that must preserve every trailing newline accurately. POSIX also supports command substitution using backticks, but the `$(command)` form is easier to read, especially when nesting commands.

## 14. Here-Documents: Quote the Delimiter to Preserve Content

A here-document sends multiple lines to stdin. If the closing delimiter word is **unquoted**, certain expansions inside the body can occur:

```sh
name='Lan'

cat <<EOF
Hello $name
Home=$HOME
EOF
```

If you quote the delimiter word:

```sh
name='Lan'

cat <<'EOF'
Hello $name
Home=$HOME
$(date) is literal
EOF
```

Literal output:

```text
Hello $name
Home=$HOME
$(date) is literal
```

With `<<'EOF'`, the shell does not expand `$name` and does not execute `$(date)` inside the body. The closing `EOF` line must be placed strictly according to here-document rules, with no trailing whitespace. The `<<-` variant strips leading tabs according to its own rules.

## 15. Quoting and Untrusted Input

Quotes ensure data is passed as an argument, but **do not automatically validate** data across all programs.

```sh
user_text='a;b|c $(date) *.txt'
printf 'Input=<%s>\n' "$user_text"
```

`printf` receives the string above as data. The `;` or `|` inside a variable expansion's result does not automatically become a new shell operator; `$(date)` inside a **variable value** is likewise not interpreted as command substitution during that expansion.

The danger lies in feeding data back into a new parsing pass:

```text
# UNSAFE PATTERN — DO NOT RUN
eval "$user_text"
sh -c "some-command $user_text"
```

If you must use `sh -c`, separate **fixed, trusted command code** from data passed via positional parameters:

```sh
user_text='a;b|c $(date) *.txt'

sh -c 'printf "Value=<%s>\n" "$1"' sh "$user_text"
```

The `sh` argument after the command string sets `$0` of the child shell; `"$user_text"` is passed intact into `$1`. The fixed code string does not concatenate user content into shell syntax.

Quoting still does not protect against all bugs: a filename can point to an unauthorized location, a value can be a dangerous option to the target tool, or another application may have its own interpreted language. Data validation must follow **the contract of the invoked program**.

## 16. Where Do POSIX sh, Bash, and PowerShell Differ?

This lesson uses POSIX `sh`-compatible syntax. Bash has many extended features; PowerShell is a different shell language with its own argument-handling and escaping rules.

| Topic | POSIX `sh` | Bash | PowerShell |
| --- | --- | --- | --- |
| Single quotes | Literal; cannot directly contain `'` inside one pair. | Similar in standard syntax. | Literal string, with a way to represent `'` by doubling it. |
| Double quotes | Allows `$var`, `$(command)`, arithmetic; protects most cases from splitting/globbing. | Similar in common cases; has additional specific expansions. | Interpolated string, with different variable and parameter-passing syntax. |
| Escape | Backslash `\`. | Backslash, plus Bash-specific syntax. | Backtick is the common escape character; does not use backslash like POSIX. |
| ANSI-C `$'...'` | Not part of POSIX `sh`. | Supported by Bash. | Does not apply like Bash. |
| Conditional tests | `[ ... ]` and `test`. | Adds `[[ ... ]]`. | Operators such as `-eq`, `-like`, PowerShell conditions. |
| Argument lists | `"$@"`. | `"$@"`, plus Bash arrays. | Uses PowerShell parameter model and arrays. |

For scripts with `#!/bin/sh`, avoid using `[[ ... ]]`, Bash arrays, process substitution, or `$'...'` if they need to run on Dash and other POSIX shells. When switching to PowerShell, do not copy POSIX `sh` escaping and parameter handling verbatim and assume behavior will match.

## 17. Practical Scenario: Filtering Report Files Whose Paths Contain Spaces

A script needs to read `.txt` files in `./bao cao thang 12` and search for the literal string `error;warning`. The directory path contains spaces, and the search string contains `;` which must be passed as data.

```sh
#!/bin/sh

report_dir='./bao cao thang 12'
needle='error;warning'

if [ ! -d "$report_dir" ]; then
    printf 'Khong tim thay thu muc: %s\n' "$report_dir" >&2
    exit 1
fi

for file in "$report_dir"/*.txt
do
    [ -f "$file" ] || continue

    printf 'Dang kiem tra: %s\n' "$file"
    if grep -F -e "$needle" "$file"; then
        printf 'Co dong khop trong: %s\n' "$file"
    else
        printf 'Khong co dong khop hoac khong doc duoc: %s\n' "$file" >&2
    fi
done
```

Explanation:

- `"$report_dir"/*.txt` protects the directory path while **intentionally** letting globbing run.
- `"$file"` keeps the selected filename as one argument.
- `grep -F` searches for a fixed string instead of a regular expression.
- `-e "$needle"` passes the search pattern as data even if the value starts with `-`.
- `>&2` sends error/status messages to stderr; exit codes need separate handling if you want to distinguish no matches from read errors.

In practice, `grep` returns exit code `1` when no lines match and a value greater than `1` when an error occurs; the example above combines both situations into one simple message.

| Error-Prone Pattern | Problem | Fix |
| --- | --- | --- |
| `for file in $report_dir/*.txt` | Directory variable with spaces can be split. | `for file in "$report_dir"/*.txt` |
| `grep $needle $file` | Search string and filename can be split or globbed. | `grep -F -e "$needle" "$file"` |
| `printf $file` | Data can be treated as a format string and split. | `printf '%s\n' "$file"` |
| `for file in $(ls "$report_dir")` | Loses boundaries for filenames with whitespace/newlines. | Use globbing or an appropriate filename-iteration mechanism. |
| `eval "$user_text"` | Re-evaluates data as command code. | Invoke the tool directly with quoted arguments. |

## 18. Self-Check Exercises

### Exercise 1 — Single quotes and double quotes

```sh
x='hello world'
printf '<%s>\n' '$x'
printf '<%s>\n' "$x"
```

**Question:** What are the two outputs?

**Suggested answer:** `<$x>` then `<hello world>`. Single quotes preserve literals; double quotes allow variable expansion while keeping spaces inside one argument.

### Exercise 2 — Empty arguments

```sh
set -- 'one two' '' '*.txt'
printf '%s\n' "$#"
```

**Question:** How many arguments are there? Which syntax forwards them intact?

**Suggested answer:** There are three arguments; use `some_function "$@"` or `some-command "$@"`. Do not use `"$*"` because it joins the entire list into one string.

### Exercise 3 — Glob or literal?

```sh
pattern='*.md'
printf '<%s>\n' "$pattern"
printf '<%s>\n' $pattern
```

**Question:** Which statement always prints literal `<*.md>` under normal conditions?

**Suggested answer:** The one using `"$pattern"`. The unquoted statement can expand to existing `.md` filenames.

### Exercise 4 — Joining a variable with a suffix

**Question:** Given `name='api'`, how do you produce the single argument `app-api.conf`?

**Suggested answer:**

```sh
name='api'
printf '%s\n' "app-${name}.conf"
```

### Exercise 5 — Single quote inside data

**Question:** How do you print `It's ready` in POSIX `sh`?

**Suggested answer:**

```sh
printf '%s\n' "It's ready"
printf '%s\n' 'It'"'"'s ready'
```

### Exercise 6 — Literal here-document

**Question:** How do you pass literal `$HOME` and `$(date)` to `cat`?

**Suggested answer:**

```sh
cat <<'EOF'
$HOME
$(date)
EOF
```

### Exercise 7 — Data or command code?

**Question:** Why is `eval "$user_input"` not equivalent to `printf '%s\n' "$user_input"`, even though both use double quotes?

**Suggested answer:** `printf` receives data as an argument; `eval` re-parses the string content into executable shell syntax. Untrusted data must not be passed to `eval`.

## 19. Takeaways

- **`'...'`** preserves literal characters; **`"..."`** allows certain expansions while protecting the boundaries of normal arguments.
- **Unquoted** variable expansions can lead to field splitting and globbing; this is a common cause of bugs with filenames containing spaces or `*`.
- **`"$@"`** is the POSIX way to forward all arguments without losing boundaries; `"$*"` instead joins them into one string.
- **Quote data**, but leave globs **unquoted** when you genuinely want to match filenames; use `printf '%s\n' "$data"` to print data clearly.
- Do not use `eval` or concatenate untrusted input into `sh -c`. Distinguish POSIX `sh`, Bash-specific syntax, and PowerShell.

When writing scripts that use paths, environment variables, pipelines, redirection, and exit codes, always ask: **Which part of the command is syntax for the shell to execute, and which part is data to preserve?** Choosing quotes and escapes based on that answer makes commands more accurate and secure.
