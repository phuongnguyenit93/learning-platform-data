# Here-Documents and Content Expansion Rules

> **Chapter:** Streams and Redirection  
> **Goal:** Understand how to feed multiple lines of text into a command's **standard input (stdin)** using a *here-document*; know when the shell expands variables, runs command substitution, or evaluates arithmetic expressions in the body; and preserve literal data by quoting the delimiter. This lesson prioritizes **POSIX sh/Bash** syntax, clearly identifies Bash-specific features, and contrasts them with **PowerShell here-strings** to avoid mixing the two shells.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Read `command <<DELIMITER`, multiline bodies, and closing delimiter lines accurately.
2. Distinguish a **here-document** from command-line arguments, pipes, file input, **Bash here-strings**, and **PowerShell here-strings**.
3. Predict the output of `<<EOF` versus `<<'EOF'`, even when the content contains `$NAME`, `$(command)`, or `$((expression))`.
4. Explain **quote removal** applied to the delimiter word, while quotes inside the body follow different rules from quotes on ordinary command lines.
5. Use `<<-` to strip leading **tabs**, without confusing them with spaces or breaking the closing line.
6. Distinguish supplying stdin to a command from redirecting **stdout/stderr** to a file, keeping redirection operators in the right order.
7. Write `while IFS= read -r` examples reading multiple lines; handle config templates, JSON data, and scripts passed to another interpreter without unintended execution.
8. Build POSIX sh/Bash and PowerShell labs using synthetic data, verifying results without touching real files or exposing secrets.

**Prerequisites:** Familiarity with shell variables, quoting, standard input/output/error, and relative paths. Examples require no administrative privileges. Samples containing `exit` must be run inside a script or subshell as instructed, not pasted standalone into an interactive terminal if you do not want to close the session.

## 2. What Is a Here-Document and Where Does It Send Data?

A **here-document**, often called a *heredoc*, is a form of **input redirection**. It lets you write multiple lines of text directly inside shell code and pass that content to a command's stdin.

~~~sh
cat <<END
Hello
This is a here-document.
END
~~~

Output:

~~~text
Hello
This is a here-document.
~~~

The shell reads lines after `<<END` up to **before** a line containing only `END`, prepares the content according to expansion rules, and sends it into **file descriptor 0** (stdin) of `cat`. Because `cat` simply reads stdin and writes stdout, the content appears in the terminal.

~~~text
Shell source code

cat <<END
Hello                +---------------------+
This is a document.  | Here-doc body       |
END                  +---------------------+
                         |
                         v
               Shell processes delimiter
               and body expansions
                         |
                         v
                stdin (descriptor 0)
                         |
                         v
                        cat
                         |
                         v
                stdout (descriptor 1)
                         |
                         v
                      terminal
~~~

**Key point:** A heredoc does not automatically "write to a file". It supplies **input** to a command. If a file is written, that is done by **the command or another output redirection**.

### 2.1. One Syntax, Two Processing Contexts

| Component | Role |
|---|---|
| `cat` | Command receiving data via stdin. Can be replaced with any program reading stdin. |
| `<<` | Redirection operator starting the here-document. |
| `END` after `<<` | **Delimiter word**; the shell uses it to determine the endpoint. |
| Lines between the two delimiters | **Body**: data supplied to stdin, which may be expanded or kept literal. |
| Final `END` line | **Terminator**; marks end of body and is not sent to the program. |

Names like `END`, `EOF`, `DATA`, and `CONFIG` are just readable conventions, not special keywords. You can pick any other delimiter so long as it obeys syntax rules.

### 2.2. How Does It Differ from `echo` and `printf`?

~~~sh
printf '%s\n' 'Line one' 'Line two'
~~~

`printf` also produces multiple lines, yet via **arguments and format strings**. A heredoc fits when you have a long block of text to feed into another program's stdin without manually concatenating a long string. Conversely, if you need to print a few values or control formatting precisely, `printf` is usually simpler and clearer.

## 3. Syntax and Closing Line Must Match

Basic structure:

~~~text
COMMAND [ARGUMENTS...] <<WORD
body line 1
body line 2
WORD
~~~

**WORD** is the delimiter after the shell applies delimiter quote removal. The closing line must match that delimiter and contain only the delimiter, with no extra characters.

### 3.1. No Trailing Whitespace on the Closing Line

~~~sh
cat <<FINISH
One line of content.
FINISH
~~~

The block above ends properly. Yet if the final line is actually `FINISH` **plus a trailing space**, the shell does not recognize it as the terminator. It may keep reading further source code and report a warning/error upon reaching end-of-file.

In Markdown or editors, trailing spaces are often hard to see. When a heredoc seems "unterminated", enable visible whitespace or inspect the source text.

### 3.2. Pick a Delimiter Unlikely to Collide with the Body

If the body contains a line identical to the delimiter, the heredoc **ends at that line**:

~~~sh
cat <<TEXT_END
Line A
Line B
TEXT_END
~~~

For long config blocks or code in another language, choose a distinctive delimiter such as `__CONFIG_SAMPLE_END__` rather than a short word prone to appearing naturally. The delimiter must have a matching opening and closing line.

### 3.3. Quote Only on the Opening Declaration, Not the Closing Line

**Correct** example:

~~~sh
cat <<'END'
Hello, literal content.
END
~~~

On the first line, single quotes are **shell syntax**. After quote removal, the matched delimiter is `END`. The closing line must be written `END`, **not** `'END'`.

### 3.4. The Delimiter Is Not Interpolated from a Variable

Do not treat `<<$name` as a portable way to take a dynamic delimiter from a variable. In POSIX sh, the delimiter word undergoes **quote removal**, not ordinary parameter expansion to choose a marker at runtime. Pick an **explicit delimiter in source code**, independent of the data being sent.

## 4. Two Core Modes: `<<EOF` vs `<<'EOF'`

The decisive rule: **is any character in the delimiter word quoted?**

- **Unquoted delimiter**, e.g., `<<EOF`: the shell performs certain expansions inside the body before passing content to the command.
- **Quoted delimiter**, e.g., `<<'EOF'`, `<<"EOF"`, or `<<\EOF`: the body is kept **literal** under heredoc rules, without performing those expansions.

### 4.1. Unquoted Delimiter: Variable Interpolation and Command Substitution

~~~sh
name='Lan'
cat <<END
Hello, $name!
The next number is $((2 + 3)).
Generated: $(printf 'from-command')
END
~~~

Output:

~~~text
Hello, Lan!
The next number is 5.
Generated: from-command
~~~

Inside the body of an **unquoted** heredoc:

1. `$name` is replaced by the value of variable `name`.
2. `$((2 + 3))` is computed via arithmetic expansion.
3. `$(printf 'from-command')` performs **command substitution**; the command's output is inserted into the body.

**Warning:** Command substitution **executes commands** while the shell prepares input, even if you think of this as "just a block of text". Only use expanding heredocs when you control the content and genuinely intend those expansions.

### 4.2. Quoted Delimiter: Preserving Literal Text

~~~sh
name='Lan'
cat <<'END'
Hello, $name!
The next number is $((2 + 3)).
Generated: $(printf 'from-command')
END
~~~

Output:

~~~text
Hello, $name!
The next number is $((2 + 3)).
Generated: $(printf 'from-command')
~~~

All three expressions that look like shell syntax remain **input text** passed to `cat`. No command substitution occurs in the current shell layer.

### 4.3. Quick Distinction Table

| Heredoc Opening | Matched Delimiter | Body Undergoes Parameter/Command/Arithmetic Expansion? |
|---|---|---|
| `<<EOF` | `EOF` | **Yes.** |
| `<<'EOF'` | `EOF` | **No.** |
| `<<"EOF"` | `EOF` | **No.** |
| `<<\EOF` | `EOF` | **No.** |
| `<<-EOF` | `EOF` after tab handling | **Yes**, while stripping leading tabs. |
| `<<-'EOF'` | `EOF` after tab handling | **No**, while stripping leading tabs. |

If **even part of the delimiter word is quoted**, the body enters non-expanding mode. Therefore, prefer the readable `<<'EOF'` form rather than mixed quoting styles.

### 4.4. Quote Removal Applies to the Delimiter Only in This Way

Do not infer that quotes **inside the body** act like quotes **in source code around an argument**. For a heredoc opened with `<<EOF`, the body follows heredoc expansion rules. Characters `'` and `"` appearing in the body **do not protect variables** the way they do when wrapping a word on a normal command line.

~~~sh
name='Lan'
cat <<END
Single quotes in body: '$name'
Double quotes in body: "$name"
END
~~~

Output:

~~~text
Single quotes in body: 'Lan'
Double quotes in body: "Lan"
~~~

The quotes appearing in the output are **body data**, while `$name` still expands. To print `$name` literally across the entire block, the clearest approach is **quoting the delimiter**.

## 5. Expansion Rules Inside an Unquoted Body

When the delimiter is unquoted, POSIX sh processes the body with **parameter expansion**, **command substitution**, and **arithmetic expansion**. Backslash follows rules close to double quotes in certain positions; these rules differ from how the shell parses an ordinary command line.

### 5.1. Parameter Expansion

~~~sh
project='shell-lab'
cat <<END
Project: $project
Fallback: ${missing_name:-not-provided}
END
~~~

Output (when `missing_name` is unset or empty):

~~~text
Project: shell-lab
Fallback: not-provided
~~~

`${missing_name:-not-provided}` specifies a fallback value; parameter expansion syntax works inside an unquoted heredoc just as in other allowed contexts. Never assume wrapping a variable in single quotes **inside the body** disables expansion.

### 5.2. Command Substitution

~~~sh
cat <<END
Date-like label: $(printf 'sample-date')
END
~~~

Output:

~~~text
Date-like label: sample-date
~~~

`$(...)` runs a command and inserts its stdout into the body. If the inner command fails, the exit code of the final overall command **does not necessarily reflect** that failure; in the `cat` example, you must design separate checks when dynamically generated values are mandatory.

**Rule:** If you do not need to run commands to generate content, use `<<'END'`. If you need to interpolate command output, run the data-generating command separately and check for errors before building the heredoc when accurate failure reporting matters.

### 5.3. Arithmetic Expansion

~~~sh
count=4
cat <<END
Current: $count
Next: $((count + 1))
END
~~~

Output:

~~~text
Current: 4
Next: 5
~~~

The arithmetic syntax here belongs to the shell, not the program reading stdin. With untrusted numeric inputs, validate value types and ranges before using them in expressions.

### 5.4. Backslash Can Suppress a Single Expansion

~~~sh
name='Lan'
cat <<END
Expanded: $name
Literal: \$name
Literal command-like text: \$(printf 'not-run')
END
~~~

Output:

~~~text
Expanded: Lan
Literal: $name
Literal command-like text: $(printf 'not-run')
~~~

A backslash before `$` prevents that `$...` construct from being expanded by the shell in an unquoted heredoc. Yet if you want an **entire long block** un-interpolated, do not escape variables one by one; `<<'END'` is cleaner and less error-prone.

### 5.5. No Field Splitting or Pathname Expansion Like Unquoted Arguments

~~~sh
pattern='*.txt'
phrase='two words'
cat <<END
Pattern: $pattern
Phrase: $phrase
END
~~~

Output:

~~~text
Pattern: *.txt
Phrase: two words
~~~

`*` characters from a variable are not expanded into a list of filenames inside a heredoc body, and spaces in `phrase` do not split into multiple arguments to `cat`. **A heredoc is a data stream**, not an argument list produced by field splitting.

This is not a license to skip validation on untrusted input: the application **receiving stdin** can still interpret `*`, spaces, `;`, or other structures under its own grammar.

## 6. `<<-`: Strips Leading Tabs, Not Spaces

`<<-` is POSIX syntax allowing the shell to **strip leading tab characters** in the body and on the closing delimiter line. It is useful for indenting heredoc lines inside scripts while sending content without those leading tabs.

In the example below, lines marked `<TAB>` are illustrative notation only; when typing real shell code, you must use **actual tab characters**, not the literal text `<TAB>`.

~~~text
cat <<-FINISH
<TAB>first line
<TAB><TAB>second line
<TAB>FINISH
~~~

With `<TAB>` replaced by real tabs, the data sent to `cat` is:

~~~text
first line
second line
~~~

### 6.1. Example Using Real Tabs in Code

~~~sh
cat <<-END
	First line
	Second line
	END
~~~

Output:

~~~text
First line
Second line
~~~

The lines inside the `sh` block above **begin with a real TAB character**. If an editor automatically converts tabs to spaces, the result will differ and the closing line may not be recognized.

### 6.2. Spaces Are Not Stripped

~~~sh
cat <<-END
  Two leading spaces stay here
END
~~~

The output still begins with **two spaces** before `Two`. If the `END` line is indented with spaces instead of tabs, the shell fails to recognize the end of the heredoc, because `<<-` **does not** strip spaces on the delimiter line.

### 6.3. `<<-` and Quoted Delimiters Are Independent Mechanisms

~~~sh
name='Lan'
cat <<-'END'
	Literal: $name
	END
~~~

Output:

~~~text
Literal: $name
~~~

`<<-` changes only leading-tab handling; `'END'` decides **no variable interpolation**. These two rules combine cleanly.

## 7. Here-Documents, stdin, stdout, and stderr

### 7.1. Heredoc Supplies stdin, Not Directly Writes a File

~~~sh
cat <<'DATA'
example content
DATA
~~~

`<<` sends lines into `cat`'s stdin. Because `cat` writes its input to stdout, they appear in the terminal.

To save to a file (once the target is verified and you **accept** creating/overwriting it):

~~~sh
cat <<'DATA' > output.txt
example content
DATA
~~~

Here:

- `<<'DATA'` supplies **stdin** to `cat`.
- `> output.txt` redirects `cat`'s **stdout** to the file.
- `cat` is the program reading stdin and writing stdout.

**Safety note:** `> output.txt` normally creates or **truncates/overwrites an existing file**. File-writing examples in the lab section use a new directory to avoid overwriting existing data.

### 7.2. Appending with `>>` vs Overwriting with `>`

~~~sh
cat <<'DATA' >> output.txt
another line
DATA
~~~

`>>` opens output in **append** mode, unlike `>`. However, appending does not guarantee a valid file if the contents require strict structure such as JSON. Pick the right application operation, not just the right redirection syntax.

### 7.3. stderr Does Not Automatically Merge into stdout

~~~sh
cat <<'DATA' > output.txt
only standard output is redirected
DATA
~~~

`>` redirects stdout (file descriptor 1), **not stderr** (file descriptor 2). If the command fails and prints an error via stderr, the error may still appear on the terminal; this is normal behavior for two separate streams.

Do not add `2>&1` or `2>/dev/null` out of habit just to "clean up" the screen: merging or discarding stderr can make failures harder to diagnose, or expose sensitive info in unpermissioned log files.

### 7.4. Redirection Order Matters When One Command Has Multiple stdin Sources

A command has only one active stdin on descriptor 0. If multiple redirections alter stdin, shell rules apply them in order; a later redirection can replace the stdin source of an earlier one.

~~~sh
# Structural illustration only; writing overly complex code is discouraged:
# cat < input.txt <<'DATA'
# this here-document becomes the later stdin source
# DATA
~~~

In real scripts, give each command **one clear stdin source** or explicitly state why multiple redirections are needed. A here-document itself is just one type of data source; it does not create a "second stream" for the command to read in parallel.

## 8. Reading Here-Documents with `read` and Loops

You do not have to pass a heredoc to `cat`. Any program or shell builtin that reads stdin appropriately can consume the content.

### 8.1. Processing Line by Line, Including Blank Lines

~~~sh
(
    count=0

    while IFS= read -r line; do
        count=$((count + 1))
        printf 'line %s=<%s>\n' "$count" "$line"
    done <<'DATA'
first line

third line with \backslash and $dollar
DATA

    printf 'total=%s\n' "$count"
)
~~~

Output:

~~~text
line 1=<first line>
line 2=<>
line 3=<third line with \backslash and $dollar>
total=3
~~~

In this pattern:

- `IFS=` prevents `read` from stripping leading/trailing whitespace unexpectedly.
- `-r` tells `read` to keep backslashes in data literally instead of treating them as escapes.
- `<<'DATA'` ensures `$dollar` and `\backslash` are not expanded by the shell in the body.
- `while ... done <<'DATA'` supplies stdin directly to the loop, **without needing a pipeline via `cat`**.
- `count` is updated inside the lab shell; the outer `(...)` subshell protects the interactive terminal's variables.

### 8.2. Why Not Necessarily Use `cat ... | while read`?

Example:

~~~sh
cat <<'DATA' | while IFS= read -r line; do
    printf 'got=<%s>\n' "$line"
done
example
DATA
~~~

This command can print the right output, yet the `while` loop is **part of a pipeline**. In many shells, pipeline stages run in a subshell environment, so variable assignments inside the loop **do not persist** in the parent shell afterward. Bash has options and special configurations such as `lastpipe` that complicate the picture further.

When you need to preserve state after the loop and the data is already right in source code, `while ... done <<'DATA'` is usually clearer. When data genuinely comes from another program, consider transmission paths and shell scoping rather than defaulting to a pipeline and overlooking lost variable updates.

### 8.3. What Happens with Newlines?

A here-document is **line-oriented**: body lines are supplied via stdin, while the final delimiter line is **not** part of the body. In multi-line examples, each data line before the delimiter typically ends with a newline. If the target application requires byte-exact formatting (no trailing newline, NUL bytes, or binary protocol), a text here-document may be unsuitable; use appropriate APIs, files, or data generators.

Do not use here-documents to pass arbitrary binary data. When verifying real bytes, pick a platform-appropriate inspection tool; do not infer exact format just from how the terminal breaks lines.

## 9. Combining Heredocs with Pipelines and Text Filters

A heredoc can sit alongside a pipeline:

~~~sh
cat <<'DATA' | grep -F 'ready'
ready: A
waiting: B
ready: C
DATA
~~~

Output:

~~~text
ready: A
ready: C
~~~

The shell passes the heredoc to `cat`'s stdin; `cat` writes to stdout; the pipe `|` routes stdout to `grep`'s stdin. The `-F` option tells `grep` to search for a literal string, not a regex.

~~~text
HERE-DOC --stdin--> cat --stdout--> PIPE --stdin--> grep --stdout--> terminal
~~~

### 9.1. When Is `cat` Unnecessary?

A tool that reads stdin directly can accept the heredoc on the command itself:

~~~sh
grep -F 'ready' <<'DATA'
ready: A
waiting: B
ready: C
DATA
~~~

The output matches the previous example. This avoids an unnecessary `cat` process and is usually easier to read.

### 9.2. Distinguishing a Command's stdin from Arguments

~~~sh
grep -F 'ready' <<'DATA'
ready: A
DATA
~~~

In this example, `'ready'` is the **pattern argument** to `grep`, while the heredoc lines are **stdin data**. A heredoc does not turn body lines into extra command-line arguments. Therefore, spaces inside the body do not increase the number of parameters `grep` receives.

## 10. One Source File Can Contain Two Execution Layers

### 10.1. Quoting the Delimiter Only Blocks Expansion in the Shell Supplying the Heredoc

~~~sh
(
    name='parent-value'
    export name

    sh <<'CHILD_SCRIPT'
name='child-value'
printf 'child: %s\n' "$name"
CHILD_SCRIPT

    printf 'parent: %s\n' "$name"
)
~~~

Output:

~~~text
child: child-value
parent: parent-value
~~~

Here the **parent shell** sees `<<'CHILD_SCRIPT'` so it does not interpolate the body while feeding stdin. Yet the program receiving stdin is **`sh`**, another shell interpreter: it **executes the content** it receives as code, including the assignment and `printf`.

**Easy misconception:** "Literal heredoc" only describes **how the body is handled by the shell constructing the heredoc**. It **does not** guarantee the target program treats the whole content as harmless text. If you feed a heredoc into `sh`, `python`, a SQL client, or another interpreter, the target program still has its own grammar and side effects.

### 10.2. Parent and Child Shells Have Separate Variable State

In the example above, `sh` is a child process. `name` was initially exported so the child could inherit it from the environment, yet the child assigns `child-value`; when the child finishes, the parent's variable remains `parent-value`.

If you replace the target program with `cat`, the same body `name='child-value'` is merely printed, not evaluated as an assignment. That is why you must always ask: **"Which program is receiving this heredoc via stdin?"**

### 10.3. Sending Code to Another Shell Differs from Sending Text

In workflows such as piping a shell script into a child shell's stdin or sending commands to a remote host, at least **two parsers** may be involved: the local shell preparing the body, and the receiving interpreter parsing the body.

- Using an **unquoted** delimiter can cause variables or command substitutions to run **locally first**.
- Using a **quoted** delimiter prevents those local expansions, yet does not stop the target interpreter from executing code.
- Untrusted data should be passed via parameters, dedicated data stdin, or structured protocols—never spliced straight into code executed by the target interpreter.

Do not run remote command-sending examples on production systems before checking permissions, targets, sent code, and blast radius.

## 11. Here-Documents for Configs, JSON, and Multiline Text

### 11.1. Keeping Sample Config Text Literal

~~~sh
cat <<'CONFIG'
APP_MODE=development
APP_ENDPOINT=https://example.invalid/api
# "$APP_NAME" below is literal data, not interpolated:
APP_NAME=$APP_NAME
CONFIG
~~~

The output contains the literal text `$APP_NAME` because the delimiter is quoted. This fits when creating a **sample template** for readers or other tools without wanting the shell to insert the current session's values.

### 11.2. Intentionally Interpolating a Value

~~~sh
project='demo'
cat <<CONFIG
project_name=$project
generated_count=$((3 + 2))
CONFIG
~~~

Output:

~~~text
project_name=demo
generated_count=5
~~~

This form is convenient for simple config text you control. However, distinguish **shell expansion** from **target-format escaping**. If `project` contains newlines, quotes, or special config-format characters, simply expanding a variable can produce an invalid file.

### 11.3. JSON Requires a Serializer, Not Just Heredoc Quotes

~~~sh
cat <<'JSON'
{"name":"Lan Nguyen","enabled":true}
JSON
~~~

Double quotes in the body are **JSON syntax** preserved as data sent via stdin. Single quotes around `JSON` simply stop the shell from expanding the content.

If you need **dynamic** JSON, do not assemble it like this:

~~~sh
# Poor-design example when values are untrusted:
# cat <<JSON
# {"name":"$user_supplied_name"}
# JSON
~~~

`user_supplied_name` may contain `"`, backslashes, newlines, or control characters that must be escaped per JSON rules. Shell quoting **does not automatically produce valid JSON**. Use an application JSON serializer or a JSON-generating tool with data validation rather than concatenating raw strings.

### 11.4. SQL, YAML, and Other Languages Also Have Their Own Parsers

Even if you use `<<'SQL'`, the content is still processed by the SQL client under SQL grammar if stdin goes there. Similarly, YAML documents require proper YAML escaping, not just shell quoting.

**Two-layer rule:** A heredoc solves **how text is passed over stdin**. JSON/SQL/YAML syntax determines **whether the text content is valid and safe for the target program**. Do not conflate these two responsibilities.

## 12. Hazards from Expansion, Logs, and Secret Data

### 12.1. Command Substitution in Unquoted Heredocs Actually Executes

A line containing `$(some_command)` inside an unquoted `<<END` heredoc **is not just printed**: the shell attempts to execute `some_command` and insert its stdout. Therefore:

- If text comes from a document or template with shell-like syntax, use `<<'END'` when you want it kept verbatim.
- Never feed heredocs from untrusted sources directly to a shell or privileged program.
- Check which commands can run when expansion is intentional, and how failures of those commands are reported.

### 12.2. Variables Holding Secrets Can Leak to stdout/Files

~~~sh
# Do not use in logs if the variable holds a real secret:
# cat <<END
# token=$API_TOKEN
# END
~~~

In the **unquoted** example, the shell can inject the secret value into stdin, and the receiving program may print or save it. In CI, output can end up in centralized logs. Disabling expansion via a quoted delimiter avoids one kind of local shell leak, yet **does not replace** proper secret-passing design.

Instead of printing the value, you can check only presence:

~~~sh
if [ -n "${APP_API_TOKEN-}" ]; then
    printf '%s\n' 'credential=present'
else
    printf '%s\n' 'credential=missing'
fi
~~~

This is minimal observability, and should only be logged if revealing presence/absence is appropriate. Avoid `set -x` or dumping the entire environment near secret handling.

### 12.3. Quoting the Delimiter Does Not Replace Read/Write Permission Checks

~~~sh
cat <<'DATA' > output.txt
sample content
DATA
~~~

Quoting the delimiter protects content from shell expansions; it **does not** prevent `>` from overwriting a file, verify the path belongs to the right workspace, restrict file permissions, or make the content safe for other apps. Before writing real files, verify paths, existence, permissions, and intent.

### 12.4. Heredoc Markers Belong to Source Code, Never Arbitrary Data

If you must process a text block of unknown content—potentially containing a line like `EOF`—trying to dynamically construct a heredoc can cause the parser to misidentify the closing line. For large arbitrary data, use files, stdin, pipes, or proper data-transfer APIs instead of generating shell code with markers not guaranteed to be unique.

## 13. Bash Here-String `<<<` Is Not a Here-Document

Bash and some other shells support **here-strings** via `<<<`. This is **not** required POSIX `/bin/sh` syntax.

~~~bash
value='hello world'
cat <<< "$value"
~~~

Output:

~~~text
hello world
~~~

### 13.1. When to Use `<<<`?

`<<< WORD` feeds **one string** (after appropriate expansion) into stdin, normally with a trailing newline. It is handy when you already have a short value in a variable:

~~~bash
line='ready: done'
grep -F 'ready' <<< "$line"
~~~

By contrast, `<<END` uses a **multiline block embedded in source code** with its own closing line. Example:

~~~bash
grep -F 'ready' <<'END'
ready: A
waiting: B
ready: C
END
~~~

### 13.2. Comparison Table: `<<` vs `<<<`

| Feature | Here-document `<<WORD` | Bash here-string `<<< WORD` |
|---|---|---|
| Required by POSIX sh? | **Yes.** | **No.** |
| Source structure | A block terminated by a delimiter. | One expression/word after `<<<`. |
| Separate marker line? | Yes. | No. |
| Expansion rules | Depend on whether delimiter is quoted. | Depend on how word is written and shell here-string rules. |
| Best suited for | Multiline text, templates, sample configs. | Short strings already stored in a variable. |
| Result | Supplies stdin to target command. | Also supplies stdin to target command. |

**Do not write `cat <<< "$value"` in scripts with `#!/bin/sh` if portability is needed.** On some systems, `/bin/sh` is dash and will not understand `<<<`.

## 14. PowerShell Here-Strings Are String Values, Not `<<` Redirection

PowerShell uses the term **here-string** with two notation styles:

- `@' ... '@`: *literal here-string*, no variable interpolation.
- `@" ... "@`: *expandable here-string*, supports PowerShell variable/expression interpolation.

Do not mislabel these two syntaxes as POSIX shell `<<EOF`. **A PowerShell here-string produces a string value in code**, whereas a POSIX here-document is **redirection supplying stdin** to a command.

### 14.1. Literal Here-String in PowerShell

~~~powershell
$name = 'Lan'
$message = @'
Hello, $name
{"name":"Lan","active":true}
'@

Write-Output $message
~~~

Output:

~~~text
Hello, $name
{"name":"Lan","active":true}
~~~

`$name` stays literal because this is a literal here-string. Double quotes in JSON are string data, not the here-string terminator.

### 14.2. Expandable Here-String in PowerShell

~~~powershell
$name = 'Lan'
$message = @"
Hello, $name
Next number: $((2 + 3))
"@

Write-Output $message
~~~

Output:

~~~text
Hello, Lan
Next number: 5
~~~

In PowerShell, `$(...)` represents a subexpression inside an expandable string. The example evaluates `2 + 3`. Do not mistake it for **POSIX shell command substitution**: the notation looks similar, yet the language and execution scope differ.

### 14.3. Opening and Closing Here-String Syntax

For broad compatibility, the opening `@'` or `@"` sits at the **end of the opening line**; the closing `'@` or `"@` sits on **its own line**, starting at column 1. When scripts must work across PowerShell 5.1 and 7+, keep markers positioned as shown rather than relying on indented closing markers supported only in certain versions.

A here-string does not create a file by itself. To save to a file:

~~~powershell
$text = @'
first line
second line
'@

# Run only when you accept creating/overwriting the target file:
# Set-Content -LiteralPath './output.txt' -Value $text
~~~

`Set-Content` is the cmdlet that writes the file. Encoding rules in PowerShell 5.1 and PowerShell 7+ differ; if bytes/encoding matter for a protocol, choose an explicit encoding suited to the running version and inspect the output.

### 14.4. Passing a PowerShell Here-String to a Tool

~~~powershell
$text = @'
ready: A
waiting: B
ready: C
'@

$text | Select-String -SimpleMatch -Pattern 'ready'
~~~

This is a **PowerShell object pipeline**, different from POSIX file-descriptor redirection. `Select-String` receives PowerShell data under cmdlet rules, which may handle input differently from a native program reading bytes from stdin.

### 14.5. One-Page Comparison

| Scenario | POSIX sh/Bash | PowerShell |
|---|---|---|
| Multiline literal directly to stdin | `command <<'END' ... END`. | Build `@' ... '@` then pass to cmdlet/app per supported interface. |
| Interpolate variables across multiple lines | `command <<END ... $name ... END`. | `$text = @" ... $name ... "@`. |
| Keep `$name` literal | Quote delimiter `<<'END'`. | Use literal here-string `@' ... '@`. |
| Strip leading tabs via shell syntax | POSIX `<<-END`. | No direct equivalent; whitespace belongs to the string per here-string rules. |
| Short string into stdin | Bash: `command <<< "$text"` (not POSIX). | Use pipeline or app input method; do not copy Bash syntax. |

**Keep the distinction clear:** PowerShell `<<` is not a POSIX here-document operator. Pasting `cat <<EOF` into PowerShell will not parse like Bash. And even when a here-string holds JSON or script code, its content can still be parsed by the receiving tool under its own grammar.

## 15. Choosing a Multiline Approach by Goal

| When you need... | Appropriate Approach | Why |
|---|---|---|
| Send a literal text block to a POSIX command reading stdin | `command <<'END'` | Prevents parameter/command/arithmetic expansion in the input-supplying shell. |
| Build multiline text with shell variable interpolation | `command <<END` | Enables predetermined expansions. |
| Indent with tabs for readable POSIX code | `command <<-'END'` | Strips leading tabs while keeping body literal. |
| Pass a short variable string to Bash stdin | `command <<< "$value"` | Uses Bash's here-string without needing multiline delimiters. |
| Read line by line in the same shell | `while IFS= read -r line; do ...; done <<'END'` | Avoids unnecessary pipelines, keeping state in expected scope. |
| Forward another program's output | Pipes, file descriptors, or suitable APIs | Heredocs are not ideal for large dynamic output. |
| Generate dynamic JSON | JSON serializer with structured values | Shell quoting does not replace JSON escaping. |
| Create a multiline string in PowerShell | Literal `@' ... '@` or expandable `@" ... "@` | These are PowerShell expressions creating strings, not `<<` operators. |
| Write a file | Verify path then use intentional redirection/write cmdlet | Heredocs only prepare input, not check overwrites or permissions. |
| Data containing secrets | Platform-supported secret/file/pipe mechanisms | Avoid printing secrets via expansion, trace, logs, or target tools. |

### 15.1. Heredocs Are Not Always the Best Choice

Heredocs are very handy for **static or small controlled templates**. Yet for user data, binary content, dynamic JSON, long streaming payloads, or byte-exact protocols, choose more suitable tools and formats.

If writing portable shell scripts, test with the deployment environment's `/bin/sh` and avoid Bash-only syntax like `<<<`. When running in PowerShell, use PowerShell syntax instead of copying shell heredocs verbatim.

## 16. Common Errors and How to Diagnose Them

### 16.1. "Heredoc never ends; shell keeps waiting for more lines"

Check whether the terminator line **matches the delimiter exactly**. Common mistakes: casing mismatch, spaces before/after the marker, or indenting with **spaces** assuming `<<-` will strip them. Turn on visible whitespace in your editor; check line endings if copied from another system.

### 16.2. "I wrote `'EOF'` yet also wrote `'EOF'` on the closing line"

With `<<'EOF'`, quotes on the **opening delimiter word** only turn on literal mode; the closing line must be `EOF` without quotes. Closing with `'EOF'` makes the shell keep looking for an `EOF` line and never find it.

### 16.3. "I put single quotes around `$NAME` in the body, yet it still interpolated"

When opening with `<<EOF`, single quotes inside the body **do not** behave like source-level single quotes around an argument. To keep the entire block literal, use `<<'EOF'`. To keep a single dollar sign literal inside an unquoted heredoc, escape it as `\$NAME`.

### 16.4. "`$(...)` in a template document was executed"

Inside `<<EOF`, command substitution runs. Switch to a **quoted** delimiter if you only want literal text. If the stdin target is a shell or another interpreter, also inspect the **execution layer in the target program**.

### 16.5. "`<<-` did not strip spaces"

Correct: `<<-` strips leading **tabs**, not spaces. If your editor automatically converts tabs to spaces, remove indentation from the terminator or use an unindented marker. Do not blindly trim data that might need to preserve whitespace.

### 16.6. "Saved a file with heredoc, yet the file got overwritten"

The cause is usually `> file`, not quoted vs unquoted delimiters. `>` can truncate a file; `>>` appends. Use a fresh workspace, check file existence before running scripts, and use proper safe-write mechanisms for valuable data.

### 16.7. "Body contains `*`, yet heredoc did not expand into a list of files"

Field splitting and pathname expansion do not apply to heredoc bodies the way they apply to unquoted expansions in command-line arguments. When an application needs globbing, perform globbing intentionally at an appropriate layer.

### 16.8. "JSON built from a heredoc fails to parse"

Diagnose two layers: did the shell accidentally interpolate a variable, and is the resulting text valid JSON? For dynamic data, use a serializer; a quoted delimiter keeps text literal yet does not apply JSON escaping to user content.

### 16.9. "PowerShell errors on `<<EOF`"

PowerShell does not use POSIX `<<` syntax as a here-document. Use `@' ... '@` or `@" ... "@` here-strings to create a string value, then pass it in a way the target cmdlet/program supports.

### 16.10. "Lines read with `read` lost backslashes or spaces"

Check whether the loop uses `IFS= read -r line`. Without `-r`, backslashes can be treated as escapes; without `IFS=`, leading/trailing whitespace can be stripped. Also check that the heredoc body was quoted so shell expansion did not alter it before `read` received it.

### 16.11. "Child command executed code even though the delimiter was quoted"

A quoted delimiter only stops the **shell supplying the heredoc** from expanding the body. If the target command is `sh` or another interpreter, it still **reads and runs** code from stdin. Clearly separate the text transport from the receiving program's semantics.

### 16.12. "Script logs exposed environment variables"

If an unquoted heredoc expands `$API_TOKEN`, its value can reach stdout, a file, or the receiving program's logs. Never print secrets to debug, and never rely on CI masking as your sole protection; use secret management and controlled transmission methods.

## 17. POSIX sh/Bash Lab: Expansion, Literal, File, and Line-by-Line Reading

**Goal:** compare `<<END`, `<<'END'`, and `<<-END`, then read a body with `while IFS= read -r`. **Setup:** run in POSIX sh/Bash inside a writable directory where subdirectory `heredoc-lab` **does not yet exist**. The lab creates a new directory/file; the entire block runs in a subshell so it does not alter the parent terminal's CWD or variables.

### 17.1. Run the Whole Block

~~~sh
(
    if [ -e './heredoc-lab' ]; then
        printf '%s\n' 'Lab directory already exists; choose another workspace' >&2
        exit 1
    fi

    mkdir './heredoc-lab' || exit 1
    cd './heredoc-lab' || exit 1

    name='Lan'
    printf '%s\n' '--- expanded ---'
    cat <<EXPANDED
Hello, $name
Sum: $((2 + 3))
Literal variable marker: \$name
EXPANDED

    printf '%s\n' '--- literal ---'
    cat <<'LITERAL'
Hello, $name
Sum: $((2 + 3))
LITERAL

    cat <<'JSON' > './sample.json'
{"name":"Lan","active":true}
JSON
    printf '%s\n' '--- file content ---'
    cat './sample.json'

    printf '%s\n' '--- read lines ---'
    count=0
    while IFS= read -r line; do
        count=$((count + 1))
        printf '%s:<%s>\n' "$count" "$line"
    done <<'LINES'
alpha

gamma
LINES
    printf 'count=%s\n' "$count"

    printf '%s\n' '--- strip leading tab ---'
    cat <<-TABEND
	left
	right
	TABEND
)
~~~

### 17.2. Expected Output

~~~text
--- expanded ---
Hello, Lan
Sum: 5
Literal variable marker: $name
--- literal ---
Hello, $name
Sum: $((2 + 3))
--- file content ---
{"name":"Lan","active":true}
--- read lines ---
1:<alpha>
2:<>
3:<gamma>
count=3
--- strip leading tab ---
left
right
~~~

In the `<<-TABEND` snippet, both body lines and the terminator line start with a **real tab**. If copying turns tabs into spaces in your editor, convert back to tabs or place the terminator flush left.

### 17.3. Explaining Each Result

1. `<<EXPANDED` lets the shell expand `$name` and compute `$((2 + 3))`.
2. `\$name` in an unquoted body becomes literal characters `$name`.
3. `<<'LITERAL'` preserves strings looking like variables and arithmetic expressions verbatim.
4. `> './sample.json'` writes `cat`'s stdout to the file in the lab directory; double quotes inside JSON remain intact.
5. `IFS= read -r` reads three lines, including one blank line; `count` increments in the loop's shell.
6. `<<-TABEND` strips leading tabs without altering remaining contents.

### 17.4. Self-Modification Exercises

1. Change `<<EXPANDED` to `<<'EXPANDED'`. Predict whether `$name` and `$((2 + 3))` still expand.
2. Add the line `Generated: $(printf 'sample')` inside an **unquoted** heredoc. Predict the output; then retry with a **quoted** delimiter.
3. Replace one leading tab before `TABEND` with **spaces**. Explain why the terminator may fail to be recognized.
4. Add a line `LITERAL` **in the middle** of a heredoc body with delimiter `LITERAL`. Predict where the shell ends the heredoc; test only after reading carefully, because subsequent lines may be treated as shell code.
5. Replace `> './sample.json'` with `>> './sample.json'` after verifying the lab file. Contents will be **appended**, and are two concatenated JSON objects still a single valid JSON document?

**Suggested answers:** (1) No; literal body. (2) `sample` with unquoted delimiter, verbatim `$(printf 'sample')` with quoted delimiter. (3) `<<-` only strips leading tabs, not spaces. (4) The heredoc ends at the **first line** matching the delimiter; lines after it are parsed as normal shell commands, so never run blindly. (5) Appending does not automatically keep JSON valid; use proper data formats and serializers.

## 18. PowerShell Lab: Literal and Expandable Here-Strings

**Goal:** identify which markers are PowerShell syntax, which are multiline data, and when `$name` interpolation happens. **Setup:** open PowerShell in a writable directory, ensuring `heredoc-pwsh-lab` does not exist yet. The lab installs no software, changes no policies, and reads no real data.

### 18.1. Practice Script Block

~~~powershell
& {
    $lab = Join-Path -Path (Get-Location).Path -ChildPath 'heredoc-pwsh-lab'
    if (Test-Path -LiteralPath $lab) {
        throw 'Lab directory already exists; choose another workspace'
    }
    New-Item -ItemType Directory -Path $lab -ErrorAction Stop | Out-Null

    $name = 'Lan'
    $literal = @'
Hello, $name
Sum: $((2 + 3))
'@
    $expanded = @"
Hello, $name
Sum: $((2 + 3))
"@

    Write-Output '--- literal here-string ---'
    Write-Output $literal
    Write-Output '--- expandable here-string ---'
    Write-Output $expanded

    $file = Join-Path -Path $lab -ChildPath 'message.txt'
    Set-Content -LiteralPath $file -Value $literal -ErrorAction Stop
    Write-Output '--- file content ---'
    Get-Content -LiteralPath $file -ErrorAction Stop
}
~~~

### 18.2. Expected Output

~~~text
--- literal here-string ---
Hello, $name
Sum: $((2 + 3))
--- expandable here-string ---
Hello, Lan
Sum: 5
--- file content ---
Hello, $name
Sum: $((2 + 3))
~~~

**Explanation:** The literal here-string preserves expressions resembling PowerShell code verbatim; the expandable here-string performs interpolation. `message.txt` is created by **`Set-Content`**, not by the here-string itself. `& { ... }` limits sample variables to the script block's scope; the lab file remains for inspection.

**Version note:** `Set-Content` encoding rules differ between Windows PowerShell 5.1 and PowerShell 7+. When passing files to applications requiring specific UTF-8/bytes, select an explicit encoding and verify it rather than inferring from terminal display.

## 19. Self-Check Questions

1. Does a here-document send data to a command's **stdin**, **stdout**, or **stderr**?
2. What is the biggest difference between `<<END` and `<<'END'`?
3. With `<<'END'`, should the terminator line be written `END` or `'END'`?
4. Why can single quotes around `${name}` **inside the body** of `<<END` still be interpolated?
5. Which primary expansion types apply to the body when the delimiter is unquoted?
6. Does a heredoc body undergo pathname expansion and field splitting like an unquoted variable in a normal argument?
7. Why can `$(printf 'hello')` execute a command inside an unquoted heredoc body?
8. To print `$name` literally on one line of an unquoted heredoc, what can you write?
9. What characters does `<<-` strip at the start of lines? Does it strip spaces?
10. If the terminator line has trailing spaces, what can happen?
11. In `cat <<'DATA' > file.txt`, which operator supplies stdin and which redirects stdout?
12. Why does `> file.txt` risk losing old content?
13. Why can `while ... done <<'END'` be more convenient than `cat ... | while read` when variables must remain updated after the loop?
14. Does `sh <<'SCRIPT'` guarantee the body will not be executed? Why?
15. How does Bash `<<<` differ from POSIX heredoc `<<`?
16. Which delimiter pair does a PowerShell literal here-string use?
17. Can a PowerShell expandable here-string interpolate `$($count + 1)`?
18. Is quoting the delimiter enough to turn dynamic JSON into valid JSON?
19. Why can a heredoc containing `$API_TOKEN` leak a secret into logs?
20. If the body contains a line matching the delimiter in the middle of the document, how does the shell treat it?

### 19.1. Short Answers

1. It is a form of **stdin** (descriptor 0) redirection.
2. Unquoted delimiters allow body expansion; quoted delimiters keep the body literal in the shell supplying the heredoc.
3. `END`, without quotes.
4. Because quotes **inside the body** do not disable heredoc expansion; only quoting the delimiter or appropriate escaping does.
5. Parameter expansion, command substitution, and arithmetic expansion; backslash has corresponding rules.
6. Not in the manner of word splitting/pathname expansion on unquoted arguments.
7. `$(...)` is command substitution processed by the heredoc-supplying shell before sending stdin.
8. For example `\$name` inside an unquoted body, or quoting the delimiter for the whole block.
9. Leading **tab** characters; it does not strip spaces.
10. The line may fail to match the terminator, causing the shell to keep reading and report an error/warning.
11. `<<'DATA'` supplies stdin; `> file.txt` redirects stdout to the file.
12. `>` typically creates/truncates existing files; verify targets before running.
13. It avoids a pipeline where the loop stage may run in a subshell, losing variables in the enclosing shell.
14. No; quoting the delimiter blocks expansion in the **parent shell**, while the shell receiving stdin still parses and runs the script.
15. Bash `<<<` takes a word/string with no closing delimiter and is non-POSIX; `<<` takes a multiline block.
16. Literal here-strings open with `@'` and close with `'@`.
17. Yes, inside an expandable here-string opened with `@"` and closed with `"@`.
18. No; JSON serialization/escaping and target-format validation are needed.
19. The shell can insert the secret value into stdin and the receiving program may print or log it; `xtrace` also poses a risk.
20. That line terminates the heredoc, and subsequent lines may be parsed by the shell as further commands.

## 20. Pre-Use Checklist for Here-Documents

| Check | How to Answer Yourself |
|---|---|
| **Which shell am I in?** | POSIX sh/Bash uses `<<`; PowerShell has literal/expandable here-strings with different syntax. |
| **Should the body be literal or interpolated?** | Literal: `<<'END'`. Interpolated: `<<END` when the body is controlled. |
| **Could the delimiter appear in the body?** | Pick a sufficiently unique marker and ensure the closing line contains only that marker. |
| **Are there leading tabs or spaces?** | `<<-` strips only leading tabs, never spaces. |
| **Could unintended command substitution run?** | Check for `$(...)`, backticks, `$NAME`; quote the delimiter when keeping text verbatim. |
| **What command receives stdin?** | `cat` prints text; `sh` executes code; JSON/SQL parsers apply their own grammars. |
| **Is stdout/stderr redirected to a file?** | Check `>`, `>>`, `2>`, and overwrite effects. |
| **Reading line by line?** | Prefer `IFS= read -r` when spaces/backslashes must be preserved. |
| **Dynamic data with special characters?** | Use serializers/APIs instead of manually splicing strings into JSON/SQL/YAML. |
| **Secrets or real data involved?** | Never print/xtrace/dump values; test with synthetic data and least privilege. |
| **Relying on Bash-only syntax?** | `<<<` is not POSIX `sh`; use syntax compatible with the target shell. |
| **Need byte-exact preservation?** | Check encoding/newlines or use a more suitable data channel than text heredocs. |

**Final takeaway:** `<<` is a **mechanism for feeding multiple lines into a command's stdin**. An **unquoted delimiter** lets the shell expand variables, command substitutions, and arithmetic in the body; a **quoted delimiter** keeps the body literal at that shell layer. `<<-` strips leading tabs only, not spaces. Always check **which program receives stdin**, because it may still parse or execute the content even when the delimiter is quoted. Clearly separating **source code → here-document expansion → stdin → target program handling** helps you write Bash/PowerShell scripts that are safe, verifiable, and free of unintended side effects.