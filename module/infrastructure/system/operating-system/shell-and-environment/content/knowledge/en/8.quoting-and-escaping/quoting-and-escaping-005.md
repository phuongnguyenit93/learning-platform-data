# PowerShell Backtick and CMD Caret

In **PowerShell**, the backtick (grave accent, character `` ` ``) serves as the **escape character** and can also be used for line continuation. In **Windows Command Prompt** (`cmd.exe`), the caret (`^`) is commonly used to escape operators and continue lines. These two characters are **not interchangeable**, even though both PowerShell and CMD run on Windows.

This lesson belongs to the **Quoting and Characters** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module. The goal is to understand how shells parse syntax, quote strings, escape characters, handle environment variables, and build pipelines—enabling you to write safe, verifiable Bash, PowerShell, and CMD scripts.

## 1. Why Are Quoting and Escaping Needed?

When a user enters a command, the shell parses the text into **command names, arguments, and control operators** before launching a program. An `&`, `|`, `<`, or `>` character may be data to print, or it may be syntax for command chaining, pipelines, or input/output redirection.

Three concepts must be distinguished:

- **Quoting:** enclosing content in appropriate quote characters to designate a literal string region or an expandable region allowing variable interpolation.
- **Escaping:** telling the shell that a specific character must be preserved literally or interpreted as a special character (such as a newline).
- **Line continuation:** joining multiple lines of source text into **one logical statement**. It is not the same as inserting a newline into a string value.

| Shell | Common Escape Character | Printing Text `A & B` |
| --- | --- | --- |
| **PowerShell** | Backtick `` ` `` | `Write-Output 'A & B'` |
| **CMD** (`cmd.exe`) | Caret `^` | `echo A ^& B` |
| **Bash/POSIX sh** | Backslash `\` outside single quotes, with specific rules inside double quotes. | `printf '%s\n' 'A & B'` |

For example, in CMD, `echo A & B` can be interpreted as two commands; in PowerShell, `Write-Output 'A & B'` passes the intact string `A & B` to the cmdlet. **The escape character depends on the shell actually parsing the command**, not merely on the operating system.

## 2. Backtick in PowerShell: Escape Character

The backtick has Unicode code point **U+0060**, typically sharing a key with the tilde `~`. It differs from the single quote `'` and double quote `"`.

In PowerShell, the backtick has three primary roles:

1. **Inside double-quoted strings:** begins an escape sequence or allows literal display of characters that otherwise have syntactic effect.
2. **Outside strings:** escapes a character according to PowerShell's parsing context.
3. **At the end of a physical line:** continues the same statement onto the next line.

Conversely, **inside single-quoted strings**, the backtick is ordinarily just literal data. This is an important difference when converting an example from double quotes to single quotes.

### 2.1. Escape sequences inside double-quoted strings

Run the following commands in **PowerShell**:

```powershell
Write-Output "Dong 1`nDong 2"
Write-Output "Cot A`tCot B"
Write-Output "Dau nhay kep: `"hello`""
Write-Output "Ten bien literal: `$HOME"
Write-Output "Mot dau backtick: ``"
```

| Syntax Inside Double Quotes | Result |
| --- | --- |
| `` `n `` | Newline (line feed), moves subsequent output to a new line. |
| `` `r `` | Carriage return, returns to start of line; not synonymous with newline in all contexts. |
| `` `t `` | Horizontal tab. |
| `` `" `` | Literal double quote, does not close the string. |
| `` `$ `` | Literal dollar sign, does not interpolate a variable immediately after it. |
| `` `` `` | One literal backtick when using two backticks in a row. |
| `` `0 `` | Null character; some programs/APIs may handle it specially. |

PowerShell does **not** use `\n` as a general newline escape inside double-quoted strings. Compare:

```powershell
Write-Output "A`nB"  # Prints on two lines
Write-Output "A\nB"  # Keeps backslash and letter n
```

This also explains why you should not copy string escaping rules from C, JavaScript, or Bash directly into PowerShell.

### 2.2. Single quotes, double quotes, and variable interpolation

```powershell
$name = 'PowerShell'

Write-Output "Hoc $name"
Write-Output 'Hoc $name'
Write-Output "Ten bien literal: `$name"
Write-Output 'Ky tu `n khong tao newline'
Write-Output 'It''s a literal string'
```

- `"Hoc $name"` interpolates the variable and prints `PowerShell`.
- `'Hoc $name'` keeps the characters `$name` literally.
- `"Ten bien literal: `$name"` uses a backtick to prevent dollar-sign interpolation.
- Inside single quotes, `` `n `` does **not** create a newline.
- Write **two consecutive single quotes** inside a single-quoted string to represent one single quote.

Therefore, when a long literal string is needed, **single quotes are usually clearer** than adding backticks before multiple characters inside double quotes.

### 2.3. Including double quotes in text

To print the text `File "notes.txt" da san sang`:

```powershell
Write-Output "File `"notes.txt`" da san sang"
Write-Output 'File "notes.txt" da san sang'
```

Both produce the exact same text content. The first line escapes the double quotes inside a double-quoted string; the second uses single quotes so they act as ordinary data.

When using paths with spaces or environment variables, prefer passing values via explicit variables:

```powershell
$path = Join-Path $HOME 'My Projects'
Write-Output $path
```

The snippet above only joins and prints the path; the `My Projects` directory does not have to exist.

### 2.4. Can a backtick outside strings replace quoting?

In some positions, PowerShell allows escaping a space or control character **outside** a string. However, this approach breaks easily on copy/paste and does not protect an entire path containing many special characters.

When invoking an executable whose path contains spaces, a more testable approach is to quote the entire path and use the **call operator** `&`:

```powershell
& 'C:\Program Files\Example App\tool.exe' --version
```

This is only an illustrative path: do not run it unless an authentic, trusted file exists there. Quotes create the **path string**; the `&` operator tells PowerShell to **invoke** that string as a command. Do not use a backtick to replace `&`.

## 3. Backtick for Line Continuation in PowerShell

When placed **at the very end of a physical line**, immediately before the newline, a backtick can continue the statement onto the next line:

```powershell
Get-ChildItem -Path $HOME `
    -File `
    -ErrorAction SilentlyContinue
```

This is **one call** to `Get-ChildItem`, not three commands. It lists files in home without creating or deleting data.

### 3.1. The trailing-whitespace trap

A backtick used for line continuation must be the **last character on the line**. If a space or tab follows it, it can escape the whitespace instead of the newline; the next line is then parsed as a new command or causes a syntax error.

```text
VALID:
Get-ChildItem -Path $HOME `
    -File

INVALID (spaces after backtick, hard to see):
Get-ChildItem -Path $HOME `␠␠␠
    -File
```

In the `INVALID` line, each `␠` symbol **represents an invisible space**, not a character to type. That line only illustrates the bug; do not copy it into a script. Similarly, a comment after a backtick also breaks line continuation.

### 3.2. Often no backtick is needed

PowerShell allows natural line breaks at positions where **syntax is incomplete**, such as after a pipeline operator `|` or inside a hashtable:

```powershell
Get-ChildItem -Path $HOME -File |
    Select-Object -First 5 Name, Length
```

For many parameters, you can use **splatting**:

```powershell
$options = @{
    Path = $HOME
    File = $true
    ErrorAction = 'SilentlyContinue'
}
Get-ChildItem @options
```

Parameters are then read from the `$options` hashtable. This reduces the risk of hidden trailing whitespace and makes it easier to add or remove parameters.

**Distinction:** PowerShell's line-continuation backtick differs from Bash's line-continuation `\` and CMD's line-continuation `^`. A backtick **inside** a string such as `` `n `` creates a newline in the **string value**, not a continuation between two source lines.

## 4. Windows CMD's Caret

In **Command Prompt** (`cmd.exe`), the caret `^` escapes many characters that have syntactic meaning, especially when those characters appear **outside double quotes**.

| Operator/Character | When Unescaped | Example Using Caret in CMD |
| --- | --- | --- |
| `&` | Can separate two commands. | `echo A ^& B` |
| `|` | Creates a pipeline. | `echo A ^| B` |
| `>` | Redirects stdout to a file. | `echo A ^> B` |
| `<` | Redirects stdin from a file. | `echo A ^< B` |
| `(` and `)` | Can act as command grouping syntax. | `echo ^(OK^)` |
| `^` | Is itself the escape character. | `echo ^^` |

Try **in CMD**, not PowerShell:

```bat
echo Red ^& Blue
echo Name ^| Value
echo 2 ^> 1
echo A ^< B
echo ^(ready^)
echo ^^
```

These commands only **print data**. Removing `^` in `echo A > B` can cause `> B` to create or overwrite a file named `B`; removing the caret before `|` can split the statement into a pipeline. Escaping can therefore alter **behavior**, not just output formatting.

### 4.1. Single quotes in CMD are not like PowerShell

In CMD, `'` is ordinarily just a normal character, **not** a protective quote delimiter like PowerShell's single quote.

```bat
echo 'A & B'
```

This is not a reliable way to protect `&` from being interpreted as an operator by CMD. Use a caret or double quotes depending on context:

```bat
echo A ^& B
echo "A & B"
set "LESSON_TEXT=Hello & Goodbye"
echo "%LESSON_TEXT%"
```

The `set "NAME=value"` pattern is very common in batch scripts to avoid accidentally capturing trailing spaces into the value. However, **CMD's double quotes do not share all the rules of PowerShell's**; if data contains double quotes or passes through multiple shells, quoting can get more complex.

### 4.2. The caret does not escape everything

`^` is not a universal escape mechanism for all data:

- `%NAME%` is used by CMD to **expand environment variables**; placing a caret before `%` is not a general recipe for blocking variable expansion.
- `!NAME!` is used for **delayed expansion** when enabled; `!` follows special rules requiring separate handling.
- `FOR`, `CALL`, `cmd /c`, and parenthesized blocks can introduce extra parsing passes, causing a caret to be consumed at a different stage than intended.

Therefore, you should not construct a CMD command string from untrusted input merely by automatically inserting `^` before a few characters.

## 5. Caret for Line Continuation in CMD

When a caret is the **last character on a physical line**, CMD can join the next line into the same statement. In a batch file `lesson-caret.cmd`:

```bat
@echo off
echo Day la mot cau lenh ^
duoc viet tren hai dong
```

With valid syntax, the two `echo` lines are processed as one logical command. Unlike PowerShell, the line-continuation character here is the **caret**, not the backtick.

A hard-to-spot mistake:

```text
VALID:
echo Dong thu nhat ^
dong thu hai

INVALID (spaces after ^):
echo Dong thu nhat ^␠␠␠
dong thu hai
```

In the `INVALID` line, each `␠` symbol **represents an invisible space**, not a character to type. If spaces follow the caret, it can escape a **space** instead of the newline. Like PowerShell's backtick, CMD's line-continuation character must sit flush at the end of the line. When batch code grows complex with parentheses, `IF`, and `FOR`, consider breaking it into simpler commands instead of overusing line continuation.

## 6. `%VAR%`, `!VAR!`, and Why the Caret Is Not Enough

Percent signs and exclamation marks belong to **variable expansion mechanisms**, distinct from the caret's escaping mechanism.

| CMD Syntax | Meaning |
| --- | --- |
| `%NAME%` | Expands variable under CMD's normal expansion mechanism. |
| `!NAME!` | Expands variable at execution time when delayed expansion is enabled. |
| `%%` in many batch-file positions | Represents literal `%`; also participates in batch `FOR` variable syntax. |
| `^` | Escapes a character during the corresponding parsing phase. |

### 6.1. Why can `%VAR%` inside a parenthesized block yield the old value?

Create a file `lesson-expand.cmd`:

```bat
@echo off
setlocal DisableDelayedExpansion
set "LESSON_VALUE=before"
(
    set "LESSON_VALUE=after"
    echo Trong block: %LESSON_VALUE%
)
echo Ngoai block: %LESSON_VALUE%
endlocal
```

Because CMD reads **the entire parenthesized block** before executing the lines inside it, `%LESSON_VALUE%` on the `echo` line can already be expanded to `before`. After exiting the block, the new value `after` is read in a separate statement.

This is a **characteristic of variable expansion timing**, not a missing caret before `%`.

### 6.2. Delayed expansion and the exclamation mark

Separate example in a batch file:

```bat
@echo off
setlocal EnableDelayedExpansion
set "LESSON_VALUE=before"
(
    set "LESSON_VALUE=after"
    echo Trong block: !LESSON_VALUE!
)
endlocal
```

With delayed expansion, the value inside the block is read at execution time and that line prints `after`.

**Warning:** delayed expansion can strip or alter `!` characters in data. If you need to handle filenames or user-supplied strings containing exclamation marks, do not enable delayed expansion unconditionally.

### 6.3. Printing a literal percent sign

In certain **batch file** contexts, `%%` represents a single `%` sign:

```bat
@echo off
echo 100%%
echo Viet ten bien literal: %%LESSON_VALUE%%
```

Do not copy this rule verbatim into an interactive CMD prompt or `FOR` variables without checking the corresponding syntax; how `%` is written inside a batch file and at an interactive Command Prompt differs.

## 7. Comparing PowerShell, CMD, and Bash

| Need | PowerShell | CMD | Bash |
| --- | --- | --- | --- |
| Common escape character | Backtick `` ` `` | `^` | `\` |
| Print `A & B` | `Write-Output 'A & B'` | `echo A ^& B` | `printf '%s\n' 'A & B'` |
| Newline inside string | `` "A`nB" `` | No general `^n` escape; use multi-line print commands or another tool. | `printf 'A\nB\n'` |
| Block `$HOME` interpolation | `'$HOME'` or escape `$` with backtick inside double quotes. | `$` is normally a data character. | `'$HOME'` |
| Literal `%` | `%` is generally not used for variable expansion like CMD. | `%%` in appropriate batch contexts. | `%` is normally a data character. |
| Line continuation | Backtick at end of line or incomplete syntax. | Caret at end of line. | Trailing backslash or incomplete syntax. |
| Read environment variable | `$env:NAME` | `%NAME%` | `$NAME` for present variable; `export` so children receive it. |

**Common point of confusion:** in Bash, backticks serve as **legacy command substitution**, not as an escape character as in PowerShell. Prefer the clearer `$()` form when writing Bash:

```bash
printf 'Ket qua: %s\n' "$(printf 'hello')"
```

In Bash, the caret `^` is also not an escape character for `&` as in CMD.

## 8. Multiple Parsing Layers: PowerShell Calling CMD, or CMD Calling Another Script

A command can pass through multiple parsers:

1. PowerShell processes its quoting and backticks.
2. PowerShell passes arguments to the external program.
3. If that program is `cmd.exe /c`, CMD then processes `^`, `&`, `|`, `%NAME%`, and quotes.
4. The actual program invoked afterward receives the final arguments.

In Bash, `sh -c '...'` likewise introduces another shell layer. **Correct escaping at the outer layer does not guarantee the escape survives re-parsing by the inner layer.**

### 8.1. Do not guess the number of carets

Example in a CMD session:

```bat
echo Alpha ^& Beta
```

The `^` protects `&` in this simple call. However, if you pass that entire line as an argument to `cmd /c`, `CALL`, or a task runner, **two or more parsing passes** can occur. One caret can be consumed early, turning `&` into an operator on a later pass.

There is no fixed number of carets that works for every shell-nesting depth. Test a minimal case, determine **which layer reads each character**, and avoid concatenating user data into command strings.

### 8.2. Keep printing data inside the current shell

If you are already in PowerShell, print verbatim using PowerShell:

```powershell
Write-Output 'Alpha & Beta'
Write-Output 'Gia tri literal: $HOME va `n'
```

There is no need to invoke CMD just to print a string. If you must invoke a batch file, prefer a fixed path to a verified file and an appropriate parameter-passing mechanism; do not pass arbitrary strings to `cmd /c` to be re-evaluated as syntax.

### 8.3. Arguments to native applications

PowerShell must translate strings/objects into external process arguments, and the target Windows application can parse its command line according to its own rules. If an application requires literal quote characters inside an argument, the way to pass them can depend on the PowerShell version and the application's runtime.

Therefore, for paths with spaces and complex values, inspect **the arguments actually received by the target**, rather than looking only at the source command. Avoid abusing string concatenation and `Invoke-Expression` to "fix" quoting.

## 9. Common Real-World Pitfalls

### Pitfall 1 — Using caret as PowerShell's escape

This is **not** valid syntax to print `A & B` in PowerShell:

```powershell
Write-Output A ^& B
```

Caret does not have CMD's escape role in PowerShell. Use:

```powershell
Write-Output 'A & B'
```

### Pitfall 2 — Using `\n` instead of backtick + `n` in PowerShell

```powershell
Write-Output "A\nB"
Write-Output "A`nB"
```

The first line preserves the backslash and letter `n`; the second creates a newline. The two syntaxes have different meanings.

### Pitfall 3 — Assuming caret escaping protects all data

A batch file using `%USER_INPUT%` inside a command string can still be affected by quotes, expanded variables, `CALL`, parenthesized groups, or control characters. **Do not treat manually inserting carets as a general anti-command-injection defense.**

If data is untrusted, minimize passing through a shell parser, use program-execution APIs that take **separate arguments**, validate/restrict inputs, and avoid mechanisms that evaluate strings as command code.

### Pitfall 4 — Using backtick line continuation when the editor adds trailing spaces

```powershell
Get-ChildItem -Path $HOME `
    -File
```

The snippet above is valid only when the backtick sits right at the end of the line. Use splatting or break lines at incomplete syntax positions whenever possible.

### Pitfall 5 — CI runs a different shell from your local terminal

A CI step can run via `pwsh`, `powershell`, `cmd`, or `bash`. The line `echo A ^& B` runs properly under CMD's parser, but that does not mean PowerShell will interpret it identically. Identify the exact shell executing the script and its version.

## 10. Quoting Does Not Replace Security and Exit Code Checks

Quoting and escaping only **control syntax parsing**. They do not themselves guarantee values are safe or the right program is invoked.

- **Do not concatenate untrusted data into** `Invoke-Expression`, `cmd /c`, `bash -c`, `sh -c`, or a dynamically assembled script. Those mechanisms can treat data as executable syntax.
- **Quote paths with spaces** according to the right shell. In PowerShell you can use `Join-Path` and `&`; in CMD use double quotes appropriately, checking batch rules and `%` signs separately.
- **Do not print passwords or tokens** to verify escaping; use harmless test strings like `A & B`.
- **Identify which command executes:** PowerShell uses `Get-Command name -All`; CMD has `where.exe name` to locate files, though that utility does not list internal commands.
- **Preserve exit codes:** Bash has `$?`, PowerShell has `$LASTEXITCODE` for native applications, and CMD has `%ERRORLEVEL%`. Codes can be overwritten or expanded early if you add intervening check statements.

The fact that a command **prints the right string** does not prove it invoked the right executable, passed the right argument count, or handled errors properly. Observe stdout/stderr and the actual program's exit code.

## 11. Troubleshooting Workflow for Quoting and Escaping Errors

If you hit "Unexpected token", "The syntax of the command is incorrect", missing parentheses/quotes, or a pipeline being parsed as two commands:

1. **Identify the actual shell** and version: PowerShell 5.1, PowerShell 7, CMD, or Bash.
2. **Locate characters with syntactic meaning:** `&`, `|`, `<`, `>`, `(`, `)`, `$`, `%`, `!`, or quotes.
3. **Check the quoted region:** is the text inside single or double quotes? In PowerShell, backticks do not trigger escape sequences inside single quotes; CMD does not use single quotes like PowerShell.
4. **Check line-continuation characters:** are there spaces/tabs after a backtick or caret?
5. **Check parser depth:** is there `cmd /c`, `CALL`, SSH, a task runner, or a child shell?
6. **Check variable expansion timing:** `%VAR%` inside a CMD block can expand before the inner commands run, unlike `!VAR!` if delayed expansion is enabled.
7. **Minimize and test safely:** replace write/delete operations with `Write-Output`, `echo`, or `printf` using dummy data.
8. **Verify the program and exit code** after confirming the final arguments.

## 12. Practice Exercises

### Exercise A — PowerShell: distinguishing literal and interpolated strings

Run in PowerShell:

```powershell
$name = 'Shell'
Write-Output "Xin chao $name"
Write-Output 'Xin chao $name'
Write-Output "Ten bien literal: `$name"
Write-Output "A`nB"
Write-Output 'A`nB'
Write-Output "Dau nhay kep: `"quoted`""
```

Identify which line interpolates the variable, which keeps characters literal, which inserts a newline, and why backticks inside single-quoted strings behave differently from double-quoted strings.

### Exercise B — PowerShell: three ways to format multi-line commands

```powershell
Get-ChildItem -Path $HOME `
    -File `
    -ErrorAction SilentlyContinue

Get-ChildItem -Path $HOME -File |
    Select-Object -First 3 Name

$opts = @{
    Path = $HOME
    File = $true
    ErrorAction = 'SilentlyContinue'
}
Get-ChildItem @opts | Select-Object -First 3 Name
```

Point out which approach depends on the **last character on the line** and which is easiest to maintain when a command takes many parameters.

### Exercise C — CMD: escaping metacharacters

Run in Command Prompt:

```bat
echo Red ^& Blue
echo Name ^| Value
echo Price ^> Limit
echo ^(OK^)
echo ^^
```

Explain why `^&` does not create two commands and why writing `'Red & Blue'` does not protect `&` in CMD the way PowerShell single quotes do.

### Exercise D — CMD: variable expansion inside a parenthesized block

Save as `lesson-block.cmd` and run with CMD:

```bat
@echo off
setlocal DisableDelayedExpansion
set "LESSON_VALUE=old"
(
    set "LESSON_VALUE=new"
    echo Inside: %LESSON_VALUE%
)
echo Outside: %LESSON_VALUE%
endlocal
```

Explain why `Inside` normally prints `old` while `Outside` prints `new`. In a separate test batch file, enable `EnableDelayedExpansion` and use `!LESSON_VALUE!` inside the block to compare.

### Exercise E — Multi-shell script diagnosis

A CI pipeline succeeds running `echo A ^& B` in CMD but fails when the configuration switches to PowerShell. Identify:

1. Which shell parses `^` and which shell parses the backtick?
2. What is the appropriate way to print literal `A & B` in PowerShell?
3. If you need to run an executable whose path contains spaces from PowerShell, which operator invokes the path string?
4. If a command goes through `cmd /c` from PowerShell, why must you account for an extra parsing layer?
5. How can you inspect the real program's exit code without exposing sensitive environment variables?

**Target outcome:** learners understand and apply **PowerShell's backtick** and **CMD's caret** in the right context, distinguish escaping from quoting and line continuation, spot bugs caused by nested shells or variable expansion timing, and write safe, testable automation scripts.
