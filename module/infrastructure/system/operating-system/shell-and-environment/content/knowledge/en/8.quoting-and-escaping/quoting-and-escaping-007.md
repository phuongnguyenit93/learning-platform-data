# Preserving Dollar Signs, Quotes, and Wildcard Characters Literally

On the command line, the `$` character typically starts variable expansion, `'` and `"` serve for quoting, and `*`, `?`, and `[ ... ]` can act as *wildcards*. Sometimes, however, the task requires **preserving those exact characters literally** in text, arguments, filenames, or configuration, instead of letting the shell process them as syntax.

This lesson belongs to the **Quoting and Characters** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module. When writing Bash or PowerShell scripts, proper quoting and escaping help pass paths, environment variables, program parameters, pipeline data, and `PATH` configuration intact, while minimizing argument corruption and unintended execution risks.

Learning objectives after this lesson:

- Print strings such as `$HOME`, `"*.log"`, and `It's $5` accurately.
- Distinguish Bash single quotes, double quotes, and backslashes.
- Understand why quoting a `*.log` pattern for `find` still lets `find` itself use the wildcard.
- Know how to write literal strings in PowerShell and use `-LiteralPath`.
- Avoid re-parsing untrusted data as commands through `eval` or `Invoke-Expression`.

## 1. Data Characters vs. Syntax Characters

Suppose a program needs to print:

~~~text
$HOME
"report*.csv"
It's ready
~~~

The following Bash snippet looks close but fails to meet the requirement:

~~~bash
echo "$HOME"          # Expands $HOME to a path.
echo "report*.csv"    # Outermost " characters are removed by the shell.
# echo 'It's ready'  # Cannot place ' directly inside single quotes.
~~~

A more testable approach:

~~~bash
printf '%s\n' '$HOME'
printf '%s\n' '"report*.csv"'
printf '%s\n' "It's ready"
~~~

Output:

~~~text
$HOME
"report*.csv"
It's ready
~~~

Three layers must be distinguished:

1. **Shell parser:** receives the typed command string and decides which parts are quoting syntax, variable expansions, and flow control.
2. **Argument list:** the invoked program receives one or more strings after shell parsing. Quotes used as syntax have normally been removed.
3. **Program parser:** a command such as `grep`, `find`, a PowerShell cmdlet, or a custom program can further interpret regexes, globs, JSON, or options.

Proper quoting at the shell layer **does not automatically disable** all rules of the receiving program.

## 2. Bash Processes Quotes Before Invoking a Command

Bash performs steps such as syntax parsing, parameter/command/arithmetic expansion, word splitting, pathname expansion, and quote removal depending on context. Crucially, **the final data can differ from the text visible in the command line**.

~~~bash
name='Mai'
printf '<%s>\n' "Xin chào $name"
~~~

`printf` receives the data argument `Xin chào Mai`. The outer double quotes are Bash syntax and do not appear in the string passed to the program.

With paths:

~~~bash
report='./reports/annual summary.csv'
printf '<%s>\n' "$report"
~~~

Using `"$report"` keeps the path as **one argument**, even with spaces. Using unquoted `$report` lets Bash perform word splitting or expand wildcards inside the variable's value.

The rules above apply to Bash/POSIX shells in standard cases; certain constructs such as `case` and `[[ ... ]]` have their own pattern handling.

## 3. Comparing Single Quotes, Double Quotes, and Backslashes in Bash

| Syntax | Expands `$name`? | Command substitution `$(...)`? | Globbing inside quoted region? | Usage |
| --- | --- | --- | --- | --- |
| `'text'` | No | No | No | Preserves a literal segment |
| `"text"` | Yes | Yes | No | Keeps one argument while still interpolating |
| `\x` outside quotes | Prevents special meaning of character `x` | Depends on remaining text | Escaped character is not a glob | Escapes a single character |
| Unquoted | Yes | Yes | Possible | Use only when you want shell expansion semantics |

Try:

~~~bash
user='An'
printf '%s\n' '$user'
printf '%s\n' "$user"
printf '%s\n' \$user
~~~

Output:

~~~text
$user
An
$user
~~~

**Single quotes** are usually best when an entire segment must stay literal. **Double quotes** are suitable for passing variables safely as one argument, yet do not block parameter expansion inside that double-quoted code segment itself.

## 4. Preserving Dollar Signs in Bash

### 4.1. Single quotes preserve the entire expression literally

~~~bash
printf '%s\n' '$HOME'
printf '%s\n' '$PATH'
printf '%s\n' '$(date)'
printf '%s\n' 'Cost: $10'
~~~

These lines **do not** expand HOME/PATH and do not execute `date`. This is useful when generating configuration templates or documents containing placeholders for a later processing step.

~~~bash
template='User home: $HOME'
printf '%s\n' "$template"
~~~

The output remains `User home: $HOME`. **Bash does not re-expand** a `$` inside a variable's value after substituting `"$template"`. Re-parsing normally happens only when the author actively uses a mechanism such as `eval`, a `bash -c` call with a constructed command string, or another parser.

### 4.2. Backslash escaping the dollar sign

~~~bash
printf '%s\n' \$HOME
printf '%s\n' "Literal: \$HOME"
printf '%s\n' "Price: \$10"
~~~

Output:

~~~text
$HOME
Literal: $HOME
Price: $10
~~~

Inside Bash double quotes, `\$` produces a literal dollar sign. Outside quotes, `\$` likewise prevents `$` from triggering variable expansion.

### 4.3. Interpolating one variable while preserving another literally

~~~bash
person='Lan'
printf '%s\n' "User: $person; placeholder: \$API_KEY"
~~~

Output:

~~~text
User: Lan; placeholder: $API_KEY
~~~

This is a common case when generating deployment scripts: one variable is used at **generation time**, while another is preserved literally for **runtime** use later.

## 5. Preserving Double Quotes in Bash

Single quotes can contain double quotes:

~~~bash
printf '%s\n' '"Hello"'
printf '%s\n' 'He said "Hello, world"'
~~~

When you want variable interpolation alongside literal double quotes:

~~~bash
person='Lan'
printf '%s\n' "He said \"Hello, $person\""
~~~

Output:

~~~text
He said "Hello, Lan"
~~~

The outermost quotes are syntax, while `\"` inside produces literal `"` characters. You can also concatenate adjacent quoted segments into one argument:

~~~bash
person='Lan'
printf '%s\n' 'He said "'"$person"'"'
~~~

The `person` variable stays inside double quotes so it can contain spaces without splitting into multiple arguments. Avoid concatenation styles that leave variable data unquoted.

## 6. Preserving Single Quotes in Bash

A single quote **cannot be escaped directly with a backslash while still inside a single-quoted string**. Writing `'It\'s ready'` following other languages' conventions is invalid Bash syntax.

There are two appropriate ways:

~~~bash
printf '%s\n' "It's ready"
printf '%s\n' 'It'\''s ready'
~~~

Output:

~~~text
It's ready
It's ready
~~~

The second method has three adjacent segments:

~~~text
'It'      -> It
\'        -> '
's ready' -> s ready
---------------------
Result    -> It's ready
~~~

When a string contains dollar signs, quotes, and wildcards at the same time, concatenating quoted segments deliberately is easier to verify than repeatedly adding backslashes without tracking the parser.

## 7. Preserving Wildcard Characters `*`, `?`, and `[ ... ]`

In Bash, when these characters appear **unquoted** in a shell word eligible for pathname expansion, the shell can search for files matching the glob.

Suppose the current directory contains `a.log` and `b.log`:

~~~bash
printf '<%s>\n' *.log
printf '<%s>\n' '*.log'
printf '<%s>\n' "*.log"
printf '<%s>\n' \*.log
~~~

Illustrative output:

~~~text
<a.log>
<b.log>
<*.log>
<*.log>
<*.log>
~~~

If the pattern matches nothing, Bash by default normally keeps the string unchanged; options like `nullglob` or `failglob` alter this behavior. zsh also has different defaults. Therefore, do not treat one machine's behavior as a rule for every shell.

Square brackets can also participate in globbing:

~~~bash
# May match report1.csv or report2.csv.
printf '%s\n' report[12].csv

# Prints the literal square brackets.
printf '%s\n' 'report[12].csv'
~~~

To preserve an actual filename containing wildcard characters:

~~~bash
filename='report*final?.txt'

printf 'Filename: <%s>\n' "$filename"

if [[ -e "$filename" ]]; then
    ls -ld -- "$filename"
fi
~~~

`"$filename"` preserves **one literal argument** for the program. `--` is supported by many tools such as `ls` to stop filenames starting with `-` from being parsed as options; check the specific tool's syntax when portability is required.

## 8. Quoting Wildcards for the Shell While Letting the Program Receive the Pattern

A crucial point: when passing a pattern to a tool **that has its own pattern parser**, you normally **must quote it so the shell does not expand it early**, letting the tool interpret the pattern itself.

Example with `find`:

~~~bash
# Correct: Bash sends the intact string *.log to find.
find ./logs -type f -name '*.log' -print

# Can fail if Bash expands *.log in cwd:
# find ./logs -type f -name *.log -print
~~~

Similarly with `grep`:

~~~bash
# Regex pattern: $ means "end of line".
grep -E 'error$' app.log

# Search for the exact characters $HOME.
grep -F '$HOME' app.log

# Extended regex wanting a literal $ character:
grep -E '\$HOME' app.log
~~~

In the last two examples, Bash passes the pattern intact thanks to single quotes. `grep` then decides whether it is a **fixed string** (`-F`) or a **regex** (`-E`).

| Case | Who handles `*` or `$`? | Syntax |
| --- | --- | --- |
| Print literal `*.log` | No globbing needed | `printf '%s\n' '*.log'` |
| List files matching `*.log` | Bash | `printf '%s\n' *.log` |
| Find files named `*.log` by pattern | `find -name` | `find . -name '*.log'` |
| Search for literal text `a.*b` | `grep -F` | `grep -F 'a.*b' file` |
| Search for regex `a.*b` | `grep -E` | `grep -E 'a.*b' file` |

**Shell quoting**, **globbing**, **regex**, and **PowerShell cmdlet wildcard rules** are distinct layers and must not be conflated.

## 9. Double Quotes Still Allow Command Substitution

In Bash:

~~~bash
# Print literally: does not run date.
printf '%s\n' '$(date)'

# Run date and capture output:
printf 'Today: %s\n' "$(date +%F)"
~~~

With double quotes, `$(...)` is still executed by Bash. Single quotes preserve the expression verbatim.

Inside Bash double quotes, backslash primarily has special meaning before `$`, `"`, backslash, backtick, and newline:

~~~bash
printf '%s\n' "Dollar: \$HOME"
printf '%s\n' "Quote: \"hello\""
printf '%s\n' "Backslash: \\"
~~~

Output:

~~~text
Dollar: $HOME
Quote: "hello"
Backslash: \
~~~

Do not mistake `\n` in arbitrary double-quoted strings for a newline: in Bash, ordinary `"a\nb"` still contains a backslash and the letter `n`. When control characters are needed, use `printf` or specialized syntax.

## 10. ANSI-C Quoting `$'...'` Is Not a Way to Keep Everything Literal

Bash supports `$'...'` syntax to convert certain escape sequences:

~~~bash
printf '%s\n' $'first\nsecond'
~~~

Output:

~~~text
first
second
~~~

This is the right choice when you **want** a real newline. If you need to keep the two characters `\` and `n` literally:

~~~bash
printf '%s\n' '\n'
~~~

Output:

~~~text
\n
~~~

POSIX `sh` does not guarantee support for all Bash-specific extensions; when writing portable multi-shell scripts, use syntax belonging to the target standard. Bash shell variables are also unsuitable for holding binary data containing NUL.

## 11. Use printf When Exact Data Output Is Required

`echo` behaves inconsistently across shells/implementations regarding `-n` and backslashes. When you want to print literal data, the most verifiable form is usually:

~~~bash
printf '%s\n' '$HOME' '"hello"' '*.csv' 'a\b'
~~~

Output:

~~~text
$HOME
"hello"
*.csv
a\b
~~~

The format `'%s\n'` is **fixed**, with data passed in subsequent arguments. Avoid putting untrusted data into the format position:

~~~bash
# Not recommended:
# printf "$user_input"

# Recommended:
printf '%s\n' "$user_input"
~~~

To inspect how many arguments a program receives, define a Bash function:

~~~bash
show_args() {
    printf 'argc=%s\n' "$#"
    n=1
    for arg do
        printf 'arg[%s]=<%s>\n' "$n" "$arg"
        n=$((n + 1))
    done
}

show_args 'one two' '*.log' '$HOME' '"quoted"'
~~~

This example receives **four** arguments, not more due to spaces or wildcards. If data contains newlines or control characters, displaying with `<...>` does not preserve record boundaries; use a byte viewer or escaped representation when needed.

## 12. Here-Documents for Preserving Multi-Line Content Literally

In Bash, a **here-document with a quoted delimiter** prevents expansions inside the body:

~~~bash
cat <<'END_LITERAL'
$HOME
$(date)
"quoted"
It's ready
*.log
END_LITERAL
~~~

Output:

~~~text
$HOME
$(date)
"quoted"
It's ready
*.log
~~~

If the delimiter is **unquoted**, Bash performs the appropriate expansions:

~~~bash
cat <<END_EXPANDED
Home is $HOME
Today is $(date +%F)
END_EXPANDED
~~~

Here-document bodies are not treated identically to ordinary unquoted arguments; do not assume a glob inside a heredoc will expand into a list of files.

Quoted here-documents are very helpful when generating **script templates, config templates, or multi-line content** containing dollar signs and quotes. When redirecting output to a file, still verify the target path, permissions, and overwrite behavior.

## 13. Preserving Data Containing Many Special Characters

Suppose you want to store exactly:

~~~text
"$HOME"/report*.csv
~~~

A simple way in Bash:

~~~bash
pattern='"$HOME"/report*.csv'
printf '%s\n' "$pattern"
~~~

Output:

~~~text
"$HOME"/report*.csv
~~~

If a single quote is also needed in the middle:

~~~bash
pattern='It'\''s "$HOME"/*.txt'
printf '%s\n' "$pattern"
~~~

Output:

~~~text
It's "$HOME"/*.txt
~~~

Once a variable's value already holds `$HOME` as data, Bash **does not expand it a second time** merely because you wrote `"$pattern"`. The rule is to store strings and pass them as data without asking the shell to re-parse them.

## 14. Context Exceptions: case and [[ ]] in Bash

There are places where Bash interprets patterns differently from argument pathname expansion.

### 14.1. Patterns in case

~~~bash
filename='server.log'

case "$filename" in
    *.log) printf 'Log file\n' ;;
    *)     printf 'Other file\n' ;;
esac
~~~

`*.log` is a **case pattern**, not a list of files from the current directory.

### 14.2. Comparisons in [[ ]]

~~~bash
filename='server.log'
pattern='*.log'

# Unquoted right-hand side: shell pattern matching.
if [[ $filename == $pattern ]]; then
    printf 'Pattern match\n'
fi

# Quoted right-hand side: matches literal string "*.log".
if [[ $filename == "$pattern" ]]; then
    printf 'Exact literal match\n'
fi
~~~

In the example, the first branch prints; the second does not. Thus, "always quote wildcards" is advice for when **passing literals as arguments**; in constructs intentionally matching patterns, quoting changes the semantics.

With `[[ $text =~ regex ]]`, the right-hand side uses regex and has specific rules regarding quoted sections. When literal matching is needed, use literal comparison or escape according to regex rules instead of guessing from glob rules.

## 15. PowerShell: Escaping Rules Differ from Bash

PowerShell uses the **backtick (character U+0060)** as its escape character in many contexts, while backslash (`\`) is normally a data/path character, **not a general escape** like in Bash.

### 15.1. Single quotes preserve dollar signs literally

~~~powershell
$name = 'Lan'

'$HOME'
'Price: $5'
'Hello, $name'
~~~

These strings are literal, with no interpolation. Inside double quotes:

~~~powershell
$name = 'Lan'
"Hello, $name"
"Home: $HOME"
~~~

PowerShell interpolates the variables.

### 15.2. Escaping dollar signs inside double quotes with a backtick

~~~powershell
$name = 'Lan'

"Price: `$5; user: $name"
"Literal variable: `$HOME"
~~~

Output:

~~~text
Price: $5; user: Lan
Literal variable: $HOME
~~~

Bash's `\$` syntax is not the equivalent dollar-sign escape in PowerShell.

### 15.3. Single quotes and double quotes

PowerShell represents a literal single quote inside a single-quoted string by using **two consecutive single quotes**:

~~~powershell
'It''s ready'
~~~

Output: `It's ready`. In Bash, the corresponding form is usually `'It'\''s ready'`.

For double quotes that need to appear inside a double-quoted PowerShell string:

~~~powershell
$name = 'Lan'
"He said `"Hello, $name`""
~~~

Output:

~~~text
He said "Hello, Lan"
~~~

If interpolation is unnecessary, single quotes are usually simpler:

~~~powershell
'He said "Hello"'
~~~

### 15.4. Literal here-string

~~~powershell
@'
$HOME
$(Get-Date)
"quoted"
It's ready
*.log
'@
~~~

This is a **single-quoted here-string**; PowerShell keeps variables, quotes, and wildcards literal. Double-quoted here-strings can interpolate expressions. Opening/closing markers must follow the PowerShell version's here-string syntax; the example above uses separate opening and closing lines.

## 16. PowerShell: Quoting Does Not Disable Cmdlet Wildcards

In PowerShell, a single-quoted string can still be interpreted as a wildcard by a cmdlet **if passed to the `-Path` parameter**.

For example, a file literally named `report[final].txt`:

~~~powershell
# Correct: literal parameter checks the actual name.
Get-Item -LiteralPath '.\report[final].txt'

# Can be interpreted as a pattern by the cmdlet:
# Get-Item -Path '.\report[final].txt'
~~~

Single quotes only control the **PowerShell string parser**. `-LiteralPath` controls **cmdlet wildcard semantics**. Not every cmdlet supports the same parameter set; check the specific cmdlet's documentation.

~~~powershell
$filename = '.\report[final].txt'

if (Test-Path -LiteralPath $filename) {
    Get-Item -LiteralPath $filename
}
~~~

Likewise, `Get-ChildItem -Filter '*.log'` applies patterns according to the provider/cmdlet's rules, even though the pattern value is in single quotes. On Windows, filenames normally forbid literal `*` and `?`; on Unix-like systems they can be valid characters, so special-filename examples depend on the platform.

## 17. Windows CMD Has Its Own Rules

In `cmd.exe`, variables typically expand via `%VAR%`, unlike Bash's `$VAR` or PowerShell's `$env:VAR`.

~~~bat
@echo off
echo %PATH%
echo "quoted text"
~~~

CMD has its own rules for `&`, `|`, `<`, `>`, the caret (`^`), percent signs, and exclamation marks when *delayed expansion* is enabled. Double quotes in CMD also behave depending on the command and context. Do not mechanically transfer Bash's `\$HOME` or PowerShell's `` `$HOME `` into CMD.

In batch files, `%` used for parameters and variable expansion follows different rules from interactive command entry; preserving a literal `%` usually requires handling appropriate to batch context. When cross-platform execution is needed, write shell-specific syntax or use a program that receives an **argument array** directly.

## 18. Risks of Re-Parsing Data as Commands

Suppose external data contains:

~~~text
report; echo unexpected
~~~

Passed as a data argument in Bash:

~~~bash
filename='report; echo unexpected'
printf 'Selected: <%s>\n' "$filename"
~~~

Bash does not execute the part after `;` because the string is inside a quoted variable's data.

Conversely:

~~~bash
# UNSAFE with untrusted data:
# eval "printf '%s\n' $filename"
~~~

`eval` parses the string as shell code a second time, which can turn control characters and command substitutions in data into unintended actions.

PowerShell carries a similar risk when using `Invoke-Expression` on external data:

~~~powershell
# Avoid:
# Invoke-Expression $userInput

# Pass data as data:
Write-Output $userInput
~~~

In programming languages, use APIs that pass an argument list:

~~~python
import subprocess

filename = 'report; echo unexpected'

subprocess.run(
    ["python3", "process_file.py", filename],
    check=True
)
~~~

The example assumes the programs are available and `process_file.py` handles data properly. An argv list prevents the `filename` string itself from being re-parsed by a shell, yet **does not automatically validate** the path, options, or authorization of the program.

## 19. Practical Scenarios

### 19.1. Filename containing dollar sign, spaces, and brackets

On Unix-like systems, suppose a file is named `Invoice $2026 [final].txt`:

~~~bash
file='Invoice $2026 [final].txt'

if [[ -e "$file" ]]; then
    ls -ld -- "$file"
else
    printf 'No such file: %s\n' "$file"
fi
~~~

In the assignment, single quotes preserve `$2026` and `[final]` as data. At the point of use, double quotes preserve a single pathname; no globbing occurs.

### 19.2. Searching for a literal containing dollar sign and asterisk

~~~bash
grep -F '$HOME *.log' notes.txt
~~~

Single quotes preserve characters for Bash; `-F` preserves literal meaning inside `grep`. When using `grep -E` regex, you must escape according to regex rules instead of only quoting for the shell.

### 19.3. Generating a script template with unexpanded placeholders

~~~bash
cat <<'CONFIG'
home="$APP_HOME"
pattern="*.json"
message="It's ready"
CONFIG
~~~

Output preserves `$APP_HOME`, quotes, and `*`. If redirecting output to a file, check the target path and overwrite policy before adding `>`.

### 19.4. Checking an argument containing spaces

~~~bash
# Assumes script is invoked with exactly one file argument:
input_file=$1

if [[ ! -f "$input_file" ]]; then
    printf 'Input unavailable: <%s>\n' "$input_file" >&2
    exit 1
fi

python3 process_file.py "$input_file"
~~~

For a complete script, verify argument count and exit codes. Quoting only preserves argument boundaries; it does not verify that a file is safe, valid, or within allowed scope.

## 20. Diagnostic Workflow for Quoting Errors

When output does not match expectations:

1. **Identify the shell:** Bash, `sh`, zsh, PowerShell, or CMD? Each shell has different escape rules.
2. **Identify the goal:** do you want literal characters printed or intentional variable expansion?
3. **Distinguish syntactic quotes from data quotes:** if `"` must appear in the output, include it in the actual value.
4. **Check the pattern-handling layer:** shell glob, `find` pattern, `grep` regex, PowerShell cmdlet wildcard, or another program's parser?
5. **Observe argument boundaries:** use `printf`/`show_args`, ensuring paths with spaces stay as one argument.
6. **Look for re-parsing steps:** `eval`, `sh -c`, `bash -c`, `Invoke-Expression`, JSON/SQL/regex code, or hand-built command templates.
7. **Test in a sandbox using read-only commands** before adding `rm`, `mv`, `Remove-Item`, or overwriting redirections.
8. **Check errors and exit codes:** distinguish shell syntax errors from a program running and returning a failure status.

Bash provides `set -x` to trace how the shell processes commands, yet tracing can print variables containing tokens or passwords. Do not enable tracing on sensitive data without redaction safeguards.

## 21. Exercises and Guided Answers

### Exercise A — Printing characters literally

Print:

~~~text
$PATH
"*.txt"
It's $5
~~~

Bash answer:

~~~bash
printf '%s\n' '$PATH'
printf '%s\n' '"*.txt"'
printf '%s\n' "It's \$5"
~~~

### Exercise B — Partial interpolation

Set `name='Lan'`. Print exactly:

~~~text
Lan said: "$HOME"
~~~

Answer:

~~~bash
name='Lan'
printf '%s\n' "$name said: \"\$HOME\""
~~~

### Exercise C — Bash globbing vs. find

Why can `find ./logs -name *.log` fail when the current directory has multiple `.log` files, while `find ./logs -name '*.log'` passes the right pattern?

**Guidance:** in the first command, Bash can expand the glob before `find` receives its arguments; in the second, `find` interprets the pattern itself.

### Exercise D — LiteralPath in PowerShell

A file is literally named `report[approved].csv`. Does `Get-Item -Path 'report[approved].csv'` necessarily target that exact file?

**Guidance:** no. Quotes control the PowerShell string; `-Path` can still treat it as a wildcard. Use `-LiteralPath`.

### Exercise E — Single quotes in two shells

Print `It's $10` in two ways:

~~~bash
printf '%s\n' 'It'\''s $10'
~~~

~~~powershell
'It''s $10'
~~~

Explain why Bash and PowerShell have different rules for escaping single quotes.

### Exercise F — Literal here-document

Print:

~~~text
$(date)
$HOME/*.log
~~~

Answer:

~~~bash
cat <<'LITERAL'
$(date)
$HOME/*.log
LITERAL
~~~

### Exercise G — Regex or literal?

Does `grep -E 'a.*b'` search only for the literal string `a.*b`?

**Guidance:** no; `.*` has regex meaning. Use `grep -F 'a.*b' file.txt`.

### Exercise H — Avoiding injection

A script takes a pathname from the network and runs `eval "cat $filename"`. Why is manually adding a few quotes insufficient?

**Guidance:** `eval` re-parses the data as a command; data can contain control characters and expansions that the shell executes. Pass a quoted argument, validate the pathname scope, and remove re-parsing.

## 22. Summary Checklist

- [ ] Have I identified the right **Bash/POSIX shell, PowerShell, or CMD**?
- [ ] Should `$` be **expanded** or **kept literal**?
- [ ] Are the quotes **shell syntax** or **data characters that must appear**?
- [ ] Who will interpret `*`, `?`, `[ ... ]` as a pattern?
- [ ] Are paths/variables passed as **one argument**?
- [ ] Have I controlled secondary parsers such as `find`, `grep`, or `-LiteralPath`?
- [ ] Is data **re-parsed** anywhere via `eval` or `Invoke-Expression`?
- [ ] Have I checked output, argument lists, and exit codes before mutating data?

**Principle:** to preserve dollar signs, quotes, and wildcards literally, identify **which interpretation layer is active**. In Bash, single quotes keep a segment literal, double quotes preserve argument boundaries while allowing expansion, and backslashes escape specific characters. In PowerShell, single quotes keep literals, backticks escape inside double quotes, and `-LiteralPath` disables wildcard parsing in many cmdlets. For external data, pass it as structured arguments rather than concatenating it into commands for the shell to parse again.
