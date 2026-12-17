# Here-Strings and Shell Support Scope

You want to send a piece of text to a program that reads from **standard input (stdin)** without creating a temporary file. In Bash, `grep 'error' <<< "$message"` accomplishes this. Yet if you copy that syntax into a script run under `/bin/sh` or into PowerShell, you may hit a syntax error: sharing the name **here-string** does not guarantee shells use the same mechanism.

In the **Streams and Redirection** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module, this lesson distinguishes **Bash's `<<<` operator for passing a string to stdin** from **PowerShell's multiline here-string syntax**, while comparing them against here-documents, pipelines, POSIX `sh`, and other shells. This knowledge helps you write commands using quoting, environment variables, paths, `PATH`, exit codes, and safe, verifiable automation across environments.

Learning objectives:

- Understand that stdin, stdout, stderr, command-line arguments, and environment variables are distinct channels.
- Use Bash `<<<` to supply stdin data and understand **why a trailing LF is appended**.
- Distinguish `<<<` here-strings from `<<` here-documents, including variable interpolation rules.
- Know support scope across Bash, POSIX `sh`/Dash, zsh, ksh, PowerShell, and Command Prompt.
- Create literal/expandable here-strings in PowerShell and pass them to receiving programs.
- Choose alternatives using `printf`/pipes, here-documents, files, or byte APIs when appropriate.
- Diagnose errors related to newlines, quoting, encoding, pipelines, and exit codes.

## 1. Three Standard Streams and Where Here-Strings Fit

Every external process typically has three streams:

| Stream | Common Unix File Descriptor | Meaning |
| --- | --- | --- |
| **stdin** | `0` | Program reads input |
| **stdout** | `1` | Program writes normal results |
| **stderr** | `2` | Program writes error/diagnostic info |

Example in Bash:

```bash
printf '%s\n' 'alpha' 'error: failed' 'omega' | grep 'error'
```

`grep` receives `'error'` as its **pattern argument**, while the text printed by `printf` travels through a pipe into **stdin**. When the input is already a short string, Bash offers this syntax:

```bash
grep 'error' <<< 'alpha error omega'
```

The `<<<` operator is a form of **input redirection**. It does not create another text argument for `grep`; it supplies the data `grep` reads via stdin.

## 2. Bash `command <<< word` Syntax

In Bash, a here-string takes the form:

```bash
some_command <<< "input content"
```

The shell expands `word` to the right of `<<<` and supplies the result to the command's stdin, **with one trailing LF newline appended**.

Example:

```bash
message='Hello from Bash'
cat <<< "$message"
```

Displayed output:

```text
Hello from Bash
```

`cat` reads from stdin and writes back to stdout. This statement is convenient for quickly testing a line-oriented text program, yet it is not strictly byte-preserving when the original data lacks a trailing LF or already contains one.

Diagram:

```mermaid
flowchart TD
    A["Bash reads: grep error <<< word"] --> B["Bash expands word"]
    B --> C["Appends trailing LF"]
    C --> D["Sends data to grep's stdin"]
    A --> E["Creates pattern argument: error"]
    D --> F["grep process"]
    E --> F
    F --> G["stdout and exit code"]
```

Do not confuse "sending data into stdin" with "using a string as a program to execute". The external program decides how to interpret the data it reads.

## 3. Inspecting Bytes: Bash `<<<` Actually Adds an LF

Terminals often look identical whether a string ends in LF or not. You can inspect with `od`:

```bash
printf '%s' 'Hi' | od -An -tx1
cat <<< 'Hi' | od -An -tx1
```

Expected output:

```text
 48 69
 48 69 0a
```

`48` is `H`, `69` is `i`, and `0a` is the LF byte. The first line using `printf '%s'` does not append LF; the here-string on the second line adds one LF.

If the string **already ends with** LF, Bash still adds another LF:

```bash
value=$'A\n'

printf '%s' "$value" | od -An -tx1
cat <<< "$value" | od -An -tx1
```

Output:

```text
 41 0a
 41 0a 0a
```

Consequence: `<<<` is convenient for **line-oriented input data**, yet is not a **byte-exact** transport method. When you must avoid appending an LF, you can use:

```bash
printf '%s' "$value" | some_command
```

Note that Bash variables cannot store NUL bytes, so using `printf` with a variable does not make it a general-purpose binary data transport either.

## 4. Quoting and Expansion of `word`

The right-hand side of `<<<` can contain variables and expressions:

```bash
name='Linh'

cat <<< 'Hello, $name'
cat <<< "Hello, $name"
cat <<< "Sum: $((2 + 3))"
```

Output:

```text
Hello, $name
Hello, Linh
Sum: 5
```

In Bash, `word` undergoes here-string expansions including parameter expansion, command substitution, and arithmetic expansion as applicable. **Normal word splitting and pathname expansion are not performed on the here-string result**, unlike an unquoted variable in a typical Bash argument position.

Example:

```bash
value='a b *.csv'
cat <<< $value
```

In Bash, the string `a b *.csv` goes to stdin without splitting into three arguments or expanding into a list of filenames. Still, **you should write `<<< "$value"`** to state intent clearly and avoid carrying unquoted habits into other contexts.

**Data does not automatically become executable code:** when a variable holds `;` or `|`, expanding the variable in a here-string does not ask the shell to re-parse those characters as new operators. Re-interpretation risks typically come from `eval`, `bash -c`, or a receiving program that actively executes its input.

## 5. stdin Is Completely Different from Program Arguments

Compare:

```bash
grep -n 'error' <<< 'error found'
grep -n 'error' 'error found'
```

In the first invocation, `grep` receives pattern `error` and reads `error found` from **stdin**. In the second invocation, `grep` typically treats `'error found'` as a **filename to search**, not text content to search inside.

The same applies to many other tools:

```bash
wc -c <<< 'abc'
wc -c 'abc'
```

The first command counts stdin bytes, including the trailing LF added by the here-string—typically **4 bytes** for ASCII `abc`. The second looks for a file named `abc` and counts its size if it exists.

For a CLI application, **arguments**, **stdin**, and **environment variables** are distinct channels. Never swap channels just because the text payload looks similar.

## 6. Here-Strings vs Pipelines from `printf`

For simple text, two commands can achieve the same goal:

```bash
grep 'error' <<< "$message"
printf '%s\n' "$message" | grep 'error'
```

However, they are not identical in every respect:

| Aspect | Bash `<<<` | `printf ... \| command` |
| --- | --- | --- |
| Input data | `word` expanded by shell | Stdout of left-hand command |
| Trailing LF | Appends **one** LF automatically | Controlled by `printf` format |
| POSIX `sh` | Not required to be supported | Pipes and `printf` are widely supported |
| Large/streaming data | Usually requires an already-held string | Can stream output from an emitting program |
| Status calculation | Target command status directly | Pipeline status follows specific rules; may need `pipefail` in Bash |

Example needing the **exact byte count** from a variable (within string limits):

```bash
printf '%s' "$message" | wc -c
```

This command does not add an LF; changing to `printf '%s\n'` adds one LF.

Do not pick a syntax merely because it is shorter. First define the **data contract**: does the program expect an LF-terminated line, a string without trailing LF, or an untouched stream?

## 7. Here-String `<<<` Differs from Here-Document `<<`

A **here-document** (*heredoc*) uses `<<MARKER` to feed a multiline block as stdin:

```sh
cat <<END_TEXT
First line
Second line
END_TEXT
```

This syntax differs from:

```bash
cat <<< "First line"
```

Comparison:

| Criterion | Here-string `<<<` | Here-document `<<` |
| --- | --- | --- |
| Form | One `word` after `<<<` | Multiline block ending with marker |
| Required by POSIX `sh`? | **No** | **Yes** |
| Convenient for | Short strings, variables holding strings | Fixed multiline text in source |
| Expansion mechanism | Follows `word` and shell quoting | Follows whether delimiter is quoted |
| Trailing LF | Bash appends one LF | Block contents provided per here-document lines |

Adding one `<` to turn `<<` into `<<<` is **not** merely a shorthand for a here-document: they are two redirection forms with different declarations and portability.

## 8. Quoting the Here-Document Delimiter to Control Interpolation

POSIX `sh`-compatible example:

```sh
name='Linh'

cat <<END_TEXT
Hello, $name
END_TEXT

cat <<'END_TEXT'
Hello, $name
END_TEXT
```

Output:

```text
Hello, Linh
Hello, $name
```

When the delimiter is **unquoted**, the here-document body can undergo expansions such as variables and command substitution. When the **delimiter is quoted**, the body is preserved verbatim against those expansions.

The `<<-END_TEXT` form in Bash/POSIX strips **leading tab characters** when processing the body and marker; it does not strip spaces.

If input text contains a line matching the delimiter exactly, the block can terminate early. When content is dynamic or user-supplied, consider passing it via a file or pipe instead of embedding it directly in code.

## 9. Support Across Different Shells

| Shell | Bash-style `<<<` | POSIX-style `<<` | Notes |
| --- | --- | --- | --- |
| **Bash** | Yes | Yes | `<<< "$value"` fits short strings |
| **zsh** | Yes | Yes | Do not assume every expansion/newline detail matches Bash identically |
| **ksh** (common variants like ksh93) | Yes in many implementations | Yes | Check actual variant and version |
| **POSIX `sh`** | Not part of standard | Yes | Prefer heredoc or `printf`/pipe |
| **dash** | Does not support standard Bash `<<<` syntax | Yes | Common when `/bin/sh` points to dash |
| **fish** | Not compatible with Bash `<<<` by default | Has its own syntax and mechanisms by version | Consult docs for the exact shell |
| **PowerShell** | No Bash-style `<<<` | No POSIX `<<MARKER` here-document | Uses `@' ... '@` / `@" ... "@` to construct multiline strings |
| **Command Prompt** | No | No | Use pipes, files, or tools generating stdin |

**Do not guess based on terminal window:** Bash, PowerShell, `sh`, or a shell inside WSL/containers can all appear in the same IDE. Syntax must match the **interpreter actually parsing the script**.

## 10. Replacing `<<<` When Running Under POSIX `sh`

If a script must run under `/bin/sh`, replace a Bash here-string:

```bash
grep -n beta <<< "$message"
```

with `printf`/pipe:

```sh
message='alpha beta'
printf '%s\n' "$message" | grep -n beta
```

Or with a fixed block inside the script:

```sh
grep -n beta <<'END_INPUT'
alpha
beta
gamma
END_INPUT
```

`printf '%s\n' "$message"` closely matches typical `<<<` intent because it also appends one LF. If you **do not want** an added LF, use `printf '%s' "$message"`.

One difference to remember when switching to a pipeline: in some shells, pipeline components run in subshells. Consequently, shell variables modified in a read loop that is part of a pipeline may not retain their values after the pipeline ends. A pipeline's exit code also does not necessarily reflect every failing command. When reliability matters, inspect both data and status.

## 11. PowerShell: A Here-String Is a Multiline String Value

In PowerShell, the term **here-string** refers to syntax for **constructing a multiline string**, not Bash-style `<<<` stdin redirection.

A **literal** here-string uses opening `@'` and closing `'@`:

```powershell
$payload = @'
alpha
beta
gamma
'@

Write-Output $payload
```

PowerShell creates a string value in `$payload`. Calling `Write-Output` is a **separate step to emit the string**, not a mandatory part of here-string syntax.

An important point: literal here-strings do not interpolate variables:

```powershell
$name = 'Linh'
$literal = @'
Hello, $name
Path: C:\Reports\report[1].txt
'@

Write-Output $literal
```

The output still contains the exact characters `$name` rather than substituting `Linh`. Backslashes in Windows paths are also not general PowerShell string escape characters.

Practical syntax rules:

1. The opening `@'` must be followed immediately by a **newline**.
2. Subsequent lines are **content**, with no need to escape single/double quotes like normal single-line strings.
3. Place `'@` on its own line at column 1 for strong compatibility across PowerShell versions.
4. Do not assume the newline immediately before the closing marker is always part of the string value; inspect the actual value when precision matters.

A here-string is a convenient source-code notation for multiline text, not "a feature that automatically feeds stdin to a program".

## 12. Expandable Here-Strings in PowerShell

PowerShell also has **expandable** here-strings using `@"` and `"@`. They interpolate variables and subexpressions:

```powershell
$name = 'Linh'
$count = 2

$message = @"
Hello, $name!
Next item number: $($count + 1)
"@

Write-Output $message
```

Displayed output:

```text
Hello, Linh!
Next item number: 3
```

| Form | Interpolates `$name`? | Common Use Cases |
| --- | --- | --- |
| `@' ... '@` | No | Verbatim text templates, JSON containing `$` keys, regexes |
| `@" ... "@` | Yes | Multiline reports or messages with dynamic data |

Inside an expandable string, when you need **property access** or computation, use `$($object.Property)` or `$($value + 1)`. Do not assume `$object.Property` will be parsed as property access in simple interpolation.

Note: `$(...)` in PowerShell is a **subexpression**, which does not carry the same semantics as `$(command)` in Bash.

## 13. Feeding a PowerShell Here-String into a Program's stdin

Creating a string value and **sending it to stdin** are two distinct steps. Example calling a Python program from PowerShell:

```powershell
$payload = @'
alpha
error: failed
omega
'@

$payload | python -c 'import sys; print(repr(sys.stdin.read()))'
```

Python reads stdin and prints a representation of the string actually received. This is a good test because it makes `\r` and `\n` characters clearly visible.

However, **byte-for-byte equivalence** with Bash `<<<` is not guaranteed. PowerShell's pipeline passes **objects** between cmdlets, and when sending data to a **native program**, PowerShell converts strings/objects into text on stdin. Encoding and newline rules depend on version, platform, and execution mode.

If you only process content **inside PowerShell itself**, sometimes neither stdin nor an external program is needed:

```powershell
$payload = @'
alpha
error: failed
omega
'@

$payload -match 'error'
```

The `-match` operator returns `True`, because PowerShell inspects the string directly. Choosing cmdlets/string operators or piping to a native program depends on the API of the tool you need to invoke.

If a program expects intact data from a file, prefer reading/writing the file with appropriate APIs. Using `Set-Content` requires watching PowerShell version policies on encoding, BOM, and newlines; when exact bytes matter, verify using byte APIs at the receiving end.

## 14. There Is No 1–1 Syntax Translation from Bash to PowerShell

The Bash command:

```bash
grep error <<< "$payload"
```

**cannot** simply swap variable names and keep `<<<` verbatim in PowerShell:

```powershell
# Wrong if expecting Bash here-string syntax:
# grep error <<< $payload
```

Identify your intent instead:

- If you just need a multiline text block in PowerShell, use `@' ... '@` or `@" ... "@`.
- If you need to search/process a string in PowerShell, use string methods, `-match`, or `Select-String`.
- If an external program must read stdin, use a pipeline or a process API with `StandardInput`.
- If the data is a file or binary stream that must preserve exact bytes, avoid passing through string representations needlessly.

Example inspecting content in PowerShell:

```powershell
$payload = 'alpha error omega'
$payload | Select-String -Pattern 'error'
```

`Select-String` works according to PowerShell cmdlet rules and object pipelines; do not assume it shares **all** behaviors, arguments, or exit codes of Unix `grep`.

## 15. Comparing Newlines and Encoding Between Bash and PowerShell

For Bash `<<<`, the rule of **appending a trailing LF** is a defining trait of the syntax. In PowerShell, distinguish three layers:

1. The characters actually stored in the here-string's string value.
2. How `Write-Output` or another cmdlet renders strings on stdout/pipeline.
3. The bytes PowerShell writes to stdin when the receiver is a **native program**.

Example inspecting character codes in PowerShell:

```powershell
$text = @'
A
B
'@

Write-Output "Length: $($text.Length)"
$text.ToCharArray() |
    ForEach-Object { 'U+{0:X4}' -f [int][char]$_ }
```

**CR** has code `U+000D` and **LF** has code `U+000A`. Rely on measurement rather than assuming a here-string value always ends with one LF like Bash.

Meanwhile, when native Python reads data sent from a PowerShell pipeline:

```powershell
$text | python -c 'import sys; print(sys.stdin.buffer.read())'
```

Python shows the **stdin bytes** it received. Comparing Windows PowerShell 5.1 against modern PowerShell can reveal encoding and line-ending differences; never rely on terminal visual appearance to conclude two inputs are byte-identical.

## 16. Two Opposing Expansions in Bash: `$(...)` and `<<<`

In Bash:

- **Command substitution** `$(command)` strips **all consecutive trailing LFs** from captured stdout.
- **Here-string** `<<< word` appends **one new LF** after expanding `word`.

Example:

```bash
printf 'A\n\n' | od -An -tx1

# Two trailing LFs are stripped by command substitution;
# here-string appends back exactly one LF:
cat <<< "$(printf 'A\n\n')" | od -An -tx1
```

Output:

```text
 41 0a 0a
 41 0a
```

Consequently, `cat <<< "$(cat file)"` **does not** copy a file's data accurately: trailing LFs can be stripped by command substitution and replaced with one LF added by the here-string.

To pass file contents intact to a program reading stdin:

```bash
some_command < "./input.txt"
```

Or if input comes from another program:

```bash
producer | some_command
```

When byte-level precision is required, verify the transport path and avoid intermediate Bash variables, which cannot store NUL bytes.

## 17. Using Here-Strings to Test `read` in Bash

Here-strings are handy for testing how a script reads **one line**:

```bash
IFS= read -r line <<< 'name with spaces\c'
printf 'Read: <%s>\n' "$line"
```

Output:

```text
Read: <name with spaces\c>
```

`IFS=` tells `read` not to strip leading/trailing whitespace under IFS rules, while `-r` preserves backslashes as data rather than treating them as `read` escapes.

For multiple lines, use a loop:

```bash
payload=$'alpha\nbeta'

while IFS= read -r line; do
  printf 'LINE=<%s>\n' "$line"
done <<< "$payload"
```

In this example, two lines are processed. If `payload` already ended in an LF, `<<<` adds another LF and can produce an **extra blank line**. When counting lines or writing normalized data, distinguish meaningful blank lines from a blank line introduced by redirection.

## 18. Script Shell and Terminal Shell May Differ

A `<<<` command working in an interactive Bash session is not guaranteed to work inside **a script with shebang `#!/bin/sh`**:

```bash
#!/usr/bin/env bash
grep -n error <<< "$message"
```

The example above intentionally requires Bash. Conversely:

```sh
#!/bin/sh
```

does not promise the interpreter is Bash; `/bin/sh` may point to Dash or another shell that does not support `<<<`.

When running in Bash, you can check:

```bash
printf 'Bash version: %s\n' "${BASH_VERSION-<not-bash>}"
```

Yet the `$SHELL` variable normally describes only the default login shell, not absolute proof of **which interpreter is running the current task**. In PowerShell, check version with:

```powershell
$PSVersionTable.PSVersion
```

In IDEs, Run/Debug, CI/CD, WSL, containers, or SSH, each task may choose a shell different from your interactive terminal. If a script fails at `<<<`, verify the exact launch command—`bash script.sh` vs `sh script.sh`—and which OS that shell runs on.

## 19. Security and Appropriate Scope of Here-Strings

A here-string is merely a way to provide **data**, not a security boundary:

- **Secrets in scripts/logs:** Content placed directly on command lines or in source code may be recorded in shell history, repositories, or CI logs.
- **Does not execute code by itself:** A string containing `;` does not become a new command just because it is fed to `cat` via stdin. Yet if you pass it to `bash`, `eval`, or a program that actively interprets code, execution risks remain.
- **Binary data:** Shell variables and here-strings are unsuitable for transporting NUL bytes or arbitrary binary payloads.
- **Large data:** Do not load many megabytes into a variable just to use `<<<`; pipes or files are usually far better suited.
- **Right program:** Verify executable names and `PATH` if a command might be shadowed by an untrusted namesake.
- **Right newlines:** If an application requires exact protocol framing, inspect bytes at the receiving end.

Example distinguishing data from code:

```bash
user_text='echo example'

# Only send text to cat for printing:
cat <<< "$user_text"

# NEVER feed code from untrusted sources to a shell for execution:
# bash <<< "$user_text"
```

Untrusted content should be treated strictly as data, and the receiving program chosen per the application's security contract.

## 20. Diagnostic Workflow When `<<<` Fails

When a command reports a syntax error, loses newlines, or reads incorrect data:

1. **Identify the shell:** Bash, `sh`/Dash, zsh, ksh, PowerShell, or Command Prompt?
2. **Identify the syntax:** Bash `<<<` here-string, `<<` here-document, or PowerShell `@' ... '@` string?
3. **Identify the input channel:** does the app expect stdin, an argument, a file path, or an environment variable?
4. **Check quoting:** does `word` undergo variable/command-substitution expansion? Is a here-document delimiter quoted?
5. **Inspect data and newlines:** use `od -An -tx1` on Unix or inspect characters and bytes at the receiving end.
6. **Check pipeline alternatives:** does `printf ... | command` alter process context, exit codes, or data handling?
7. **Distinguish real errors from empty results:** a command like `grep` can return code `1` for no match without a syntax or redirection failure.
8. **Verify the runtime environment:** do terminal, IDE, CI runner, WSL, and container run the expected shell?
9. **Pick the right tool:** here-strings for short strings, here-documents for fixed blocks, pipes for streams, files/byte APIs for intact data.

Example checking exit codes in Bash:

```bash
message='alpha error omega'

if grep -q 'error' <<< "$message"; then
  printf 'Keyword found\n'
else
  status=$?
  if (( status == 1 )); then
    printf 'Keyword not found\n'
  else
    printf 'grep encountered an error, code %s\n' "$status" >&2
  fi
fi
```

With standard `grep`, `0` means found, `1` means not found, and other statuses generally indicate errors. Distinguish search outcomes from redirection-mechanism failures.

## 21. Practice Exercises

**Exercise 1 — Bytes and LF.** Predict the output of `cat <<< 'Hi' | od -An -tx1` and `printf '%s' 'Hi' | od -An -tx1`. Why does one case contain `0a`?

**Exercise 2 — String Already Having LF.** Given `value=$'A\n'`, compare `printf '%s' "$value"` and `cat <<< "$value"`. How many trailing LFs are in each result?

**Exercise 3 — Quoting.** Given `name='Linh'`, run `cat <<< 'Hello, $name'` and `cat <<< "Hello, $name"`. Explain the difference.

**Exercise 4 — Input Channels.** Compare `grep 'error' <<< 'error found'` and `grep 'error' 'error found'`. Which treats the string as stdin, and which treats it as a file path?

**Exercise 5 — POSIX `sh`.** Rewrite a command using `<<<` with `printf '%s\n' "$message" | grep ...`. Name at least one difference regarding pipelines or exit codes.

**Exercise 6 — Heredoc.** Write two blocks `<<END` and `<<'END'` containing `Hello $USER`. Predict output before running.

**Exercise 7 — PowerShell Literal.** Create `@' ... '@` containing `$name` and `C:\Reports\report[1].txt`, and explain why it does not interpolate.

**Exercise 8 — PowerShell Expandable.** Create `@" ... "@` containing `$name` and `$($count + 1)` and compare the output against a literal string.

**Exercise 9 — Inspecting Native stdin.** Pipe a PowerShell here-string into Python using `sys.stdin.buffer.read()`. Identify the bytes received and explain why it must not be assumed identical to Bash `<<<`.

**Exercise 10 — Two LF Operations.** Compare `printf 'A\n\n'` with `cat <<< "$(printf 'A\n\n')"` using `od`. Which step strips LFs and which step adds an LF?

**Exercise 11 — Right Interpreter.** A script works with `bash script.sh` yet fails with `sh script.sh` at `<<<`. Analyze the cause and two ways to fix it.

**Exercise 12 — Choosing a Data Channel.** Choose the appropriate tool to pass a short string, a multiline configuration block, a large data stream, and a binary file requiring intact bytes. Explain why here-strings do not fit every case.

## 22. Key Takeaways

- **Bash `command <<< word` feeds a string into stdin and appends one trailing LF**; it does not preserve bytes verbatim.
- **Here-document `<<DELIMITER` differs from here-string `<<<`**. POSIX `sh` supports heredocs yet does not require `<<<`.
- **Quoting of the heredoc delimiter** controls whether the body undergoes variable expansion.
- **PowerShell here-strings `@' ... '@` and `@" ... "@` construct multiline strings**, not stdin redirection operators like Bash.
- **To send a PowerShell string to native stdin**, another step such as a pipeline or `StandardInput` write API is required, alongside checking newlines/encoding.
- **Bash, zsh, ksh, Dash, PowerShell, and `cmd.exe` do not share a single standard here-string syntax**.
- **`$(command)` in Bash strips trailing LFs; `<<<` adds one LF**, so combining them can alter content.
- **stdin, argv, and environment variables are different channels**. Proper quoting does not replace choosing the right input channel.
- **Do not treat here-strings as a place for secrets or reliable binary streams**, and never pass untrusted data to an interpreter that executes code.

Understanding here-strings in the **right shell** helps you pick the proper redirection mechanism, avoid unintended newline additions or losses, and build Bash–PowerShell scripts that verify cleanly across local machines, IDEs, containers, and CI/CD pipelines.