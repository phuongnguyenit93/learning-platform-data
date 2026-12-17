# `for`, `if`, `call`, and Basic Control Flow

A `.cmd` file can verify input existence, iterate over hundreds of files, call another batch file, and return the result to CI. However, if you bring habits from Bash or PowerShell into **Command Prompt (CMD)**, a seemingly simple script breaks easily: `%COUNT%` does not change inside a `for` loop, `if errorlevel 1` does not mean "equals 1", or calling another `.bat` without `call` causes the rest of the script never to run.

This lesson belongs to the **CMD and Batch** chapter of module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. We focus on three core constructs—**`for`**, **`if`**, and **`call`**—alongside control-flow tools such as `goto`, `exit /b`, `setlocal`, `endlocal`, `&`, `&&`, and `||`. Through these, learners can write Windows scripts with explicit inputs, handle `ERRORLEVEL`, paths, and quoting properly, and recognize when to switch to PowerShell instead of forcing CMD to parse complex data.

> **Scope:** examples are written for **`cmd.exe` on Windows**, primarily `.cmd`/`.bat` files. They are not Bash or PowerShell syntax. Several sections assume **command extensions** are enabled; dependencies are pointed out where relevant. By default, examples only print data, inspect info, or modify the current process environment, avoiding deleting or overwriting real files.

## 1. How Does CMD Execute a Batch File?

**CMD** is the Windows command interpreter. It reads user commands or `.cmd`/`.bat` contents, parses control characters, and executes internal commands or external programs.

Common components:

| Component | Role | Examples |
| --- | --- | --- |
| CMD internal commands | Executed by `cmd.exe`. | `for`, `if`, `call`, `set`, `goto`, `echo`, `exit`. |
| Batch file | List of CMD commands executed sequentially or conditionally. | `build.cmd`, `deploy.bat`. |
| Native programs | Windows executables launched by CMD. | `where.exe`, `findstr.exe`, `robocopy.exe`. |
| Environment variables | Name/value strings in the CMD process environment. | `%PATH%`, `%TEMP%`, `%ERRORLEVEL%`. |
| Command extensions | CMD's extended feature set, normally enabled by default. | `if defined`, `for /f`, `goto :eof`, parameter modifiers. |
| Delayed expansion | Variable expansion via `!NAME!` at execution time. | `setlocal EnableDelayedExpansion`. |

In a `.cmd` file:

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

echo Starting
echo Finished

exit /b 0
```

- `@echo off` suppresses echoing subsequent command lines themselves; **it does not hide output produced by `echo`**.
- `setlocal` scopes environment changes and enables/disables CMD modes within the batch.
- `exit /b 0` exits the current batch or subroutine with code `0`, **without closing the entire calling CMD** in normal batch contexts.

Never write `exit 0` instead of `exit /b 0` when you only want to finish a batch invoked from a terminal: `exit` without `/b` can terminate the entire CMD process.

### 1.1. How Does `.bat` Differ from `.cmd`?

Both are CMD scripts on modern Windows. Depending on version and execution path, there are historical differences in error handling and legacy compatibility; however, the core constructs `for`, `if`, `call`, `goto`, and CMD parsing rules generally apply to both.

When writing new scripts for modern CMD, `.cmd` is a common choice. **Do not treat the `.cmd` extension as a guarantee that code is portable, safe, or executed by PowerShell**; the program determining the interpreter must still be CMD.

### 1.2. Running Scripts Explicitly

From an open CMD:

```bat
call ".\scripts\demo.cmd"
```

Or spawning a child CMD process:

```bat
cmd /d /c ""C:\Work Files\scripts\demo.cmd""
```

The path above is illustrative only. `/d` disables the child CMD's AutoRun per CMD rules; `/c` executes the command and exits. When nesting multiple layers of quotes for `cmd /c`, verify CMD parsing rules rather than copying mechanically from Bash or PowerShell.

From PowerShell, you can invoke via the explicit CMD executable when needed:

```powershell
& $env:ComSpec /d /c 'echo CMD is running'
```

However, **CMD's `for`, `if`, `call` syntax does not become PowerShell syntax** merely because it is typed in a PowerShell terminal.

## 2. Batch Control-Flow Map

The three main tools answer three distinct questions:

- **`for`**: repeat the same command or block of commands for each item or count.
- **`if`**: execute a branch only when a condition holds.
- **`call`**: invoke another batch or a `:label` subroutine and **return to the call site** per CMD semantics.

```mermaid
flowchart TD
    A["Batch entry point"] --> B{"IF: valid input?"}
    B -->|"No"| E["Report error, EXIT /B 2"]
    B -->|"Yes"| C["FOR: iterate items"]
    C --> D["CALL :HandleOne"]
    D --> F{"ERRORLEVEL succeeded?"}
    F -->|"No"| G["Log error / decide whether to stop"]
    F -->|"Yes"| H["Next item"]
    H --> C
    C -->|"Done"| I["EXIT /B 0"]
```

In practice, CMD **reads and expands variables** at very important points. The same line of logic can yield wrong results inside parentheses `(...)` if you only use `%VAR%`.

### 2.1. Thinking Order When Designing a Batch

1. Define **inputs** and valid values.
2. Decide whether to loop over **a set of names**, **a numeric range**, **directories**, or **lines of text**.
3. Place `if` conditions at the exact check points.
4. Extract repeated logic into `:subroutine` if needed, called via `call`.
5. Define `0`/nonzero exit codes for each step.
6. Identify which variables must be read **inside the same parenthesized block** to choose `%VAR%` vs. `!VAR!`.
7. Protect paths and validate data before calling external programs.

## 3. Basic `for` Syntax

A `for` loop has the structure:

```bat
for %%I in (one two three) do echo Item=%%I
```

**This is syntax for `.bat`/`.cmd` files.** If typing directly in **interactive CMD**, use a single `%`:

```bat
for %I in (one two three) do @echo Item=%I
```

| Context | Loop variable | Example |
| --- | --- | --- |
| Inside batch file | `%%I` | `for %%I in (A B) do echo %%I` |
| Typed directly in CMD | `%I` | `for %I in (A B) do @echo %I` |
| In PowerShell | Do not use CMD's `%I`/`%%I`. | `foreach ($i in 'A','B') { $i }` |
| In Bash | Do not use CMD's `%%I`. | `for i in A B; do printf '%s\n' "$i"; done` |

**Very common error:** copying `for %I ...` from interactive CMD into a `.cmd` file and forgetting to change it to `%%I`; or pasting `%%I` into interactive CMD and hitting a syntax error.

### 3.1. A Loop with Multiple Commands

In a batch file:

```bat
@echo off
setlocal

for %%I in (alpha beta gamma) do (
    echo Beginning %%I
    echo Finished %%I
)

exit /b 0
```

Parentheses `(...)` group **multiple commands** into one block; `do` accepts this block as the loop body. PowerShell/Bash-style `{}` braces are not used.

Notes:

- `(` and `)` inside inputs or `echo` lines can affect the parser.
- CMD has caret `^` escape rules, though escaping/quoting differs from Bash.
- `%%I` is a **`FOR` replaceable parameter**, not an environment variable named `I`.
- Output inside a loop body can span multiple lines; that is not an exit code.

### 3.2. Looping Over Filenames and Wildcards

In an appropriate working directory:

```bat
for %%F in (*.txt) do (
    echo Found: "%%~fF"
)
```

Here `*` is handled by CMD's **wildcard enumeration** rules for `for`. Results depend on the filesystem and working directory.

**Do not assume every non-matching wildcard guarantees a verified empty list**; when acting on real files, check path existence/type and handle the zero-file case explicitly. Do not treat `for` as an unconditionally safe pathname parser when filenames contain `!`, `%`, `&`, parentheses, or Unicode.

### 3.3. Never Use `for` for Bulk Deletion Before Testing

The syntax can be combined with destructive commands:

```bat
rem RISK ILLUSTRATION ONLY, DO NOT RUN
rem for %%F in (*.log) do del "%%F"
```

A wrong wildcard or working directory can delete all logs by mistake. When learning, replace the action with `echo` to inspect the target list, then verify absolute paths, permissions, and retention policies.

## 4. `for /L`: Looping Over a Numeric Range

In batch files, `for /L` uses the form:

```bat
for /L %%I in (start,step,end) do command
```

Example:

```bat
@echo off
setlocal

for /L %%I in (1,1,5) do (
    echo Number %%I
)

exit /b 0
```

Output produces numbers 1 through 5. The triple `(1,1,5)` means **start at 1**, **step +1 each iteration**, and **end at 5 per boundary condition**.

### 4.1. Negative Step

```bat
for /L %%I in (5,-1,1) do echo Countdown %%I
```

Normally outputs 5, 4, 3, 2, 1. Negative steps fit descending ranges; positive steps fit ascending ranges.

**Never use a step of 0.** Do not construct ranges whose bounds/step prevent reaching the termination condition; validate inputs before passing them into `for /L`.

### 4.2. `for /L` Differs from Counting Array Elements

CMD does not have strong arrays like PowerShell. `for /L` iterates by numeric counter, without providing a collection object. When working with structured collections of objects, PowerShell with `foreach`/pipelines is usually clearer and safer.

### 4.3. Counting Inside a Loop: Avoid Stale `%COUNT%`

Error-prone snippet:

```bat
@echo off
setlocal

set "COUNT=0"

for /L %%I in (1,1,3) do (
    set /a COUNT+=1 >nul
    echo COUNT=%COUNT%
)
```

Inside a parenthesized block, CMD can expand `%COUNT%` **once when reading the entire block**, so every `echo` may print `COUNT=0` even though the assignment updated the value.

Use delayed expansion:

```bat
@echo off
setlocal EnableExtensions EnableDelayedExpansion

set "COUNT=0"

for /L %%I in (1,1,3) do (
    set /a COUNT+=1 >nul
    echo COUNT=!COUNT!
)

exit /b 0
```

`!COUNT!` expands at the appropriate time **on each execution iteration**, reflecting the updated value. In exchange, delayed expansion can corrupt **data containing `!`**—analyzed separately in section 11.

## 5. `for /D`: Iterating Directories

`for /D` is used when the target is **directories** matching a wildcard rather than regular files:

```bat
@echo off
setlocal DisableDelayedExpansion

for /D %%D in (*) do (
    echo Directory: "%%~fD"
)

exit /b 0
```

No delete or move commands appear in the example. `%%~fD` is the `FOR` variable expansion extracting **full path** per CMD rules.

### 5.1. Why Distinguish `/D`?

If you want to iterate over **folders**, do not use `for %%F in (*)` assuming every entry is a folder. Wildcard matching, entry types, and visibility rules differ. `for /D` makes the intent explicit.

Remember that a directory can disappear between listing and action. Before writing/deleting contents, re-verify entry type and path.

### 5.2. Directory Names Containing Spaces

```bat
for /D %%D in (*) do (
    echo "%%~fD"
)
```

Place the expanded path in quotes **when passing it as an argument** to another command. Still, CMD quoting is not a complete shield against all special-character inputs, especially when passing through `call` or multiple parser layers.

## 6. `for /R`: Recursively Traversing a Directory Tree

When files across a directory tree need to be examined, CMD offers `for /R`:

```bat
@echo off
setlocal DisableDelayedExpansion

for /R "." %%F in (*.txt) do (
    echo File: "%%~fF"
)

exit /b 0
```

This examines files matching the pattern in the tree rooted at `"."` per CMD rules. Keep in mind:

- Do not assume traversal **only** sees what existed when the loop began; the filesystem can change during execution.
- Large directories or deep trees can make jobs take a long time.
- Permissions, symlinks/reparse points, network drives, and enumeration behavior affect results.
- Do not automatically use `for /R` as a **replacement** for specialized large-scale file tools.

### 6.1. Bound the Scope Before Running

Instead of scanning an entire drive, specify **the authorized root directory**. When debugging a script, use read-only output or cap the list rather than putting `del`/`move`/`ren` directly into the loop body.

A recursive loop is not an access-control boundary: the program runs with the current account's privileges and can touch unintended files if the root is wrong.

## 7. `for /F`: Reading Text Lines or Command Output

`for /F` serves a different role from plain `for`. It processes **text** coming from files, strings, or command output using dedicated syntax and options.

Typical batch form:

```bat
for /F "options" %%A in (source) do command
```

Common options:

| Option | Basic meaning |
| --- | --- |
| `tokens=N` | Select the Nth token by delimiter. |
| `tokens=1,2` | Assign corresponding tokens to consecutive `FOR` variables. |
| `tokens=1,*` | Take the first token and the remainder per `for /F` parser rules. |
| `delims=,` | Use comma as delimiter. |
| `delims=` | Disable normal delimiter splitting, commonly used to keep whole lines intact. |
| `skip=N` | Skip the first N lines per `for /F` handling. |
| `eol=C` | Skip lines starting with the selected character; default is usually `;`. |
| `usebackq` | Change how quotes denote files, strings, and commands. |

**Never use `for /F` as a general-purpose CSV parser.** CSV has quoted fields, commas inside values, embedded newlines, and escaping rules; splitting with `delims=,` does not implement CSV rules.

### 7.1. Reading Filenames with Spaces Using `usebackq`

Example file `list of names.txt` **assumed to exist**:

```bat
@echo off
setlocal DisableDelayedExpansion

for /F "usebackq delims=" %%L in ("list of names.txt") do (
    echo Line: %%L
)

exit /b 0
```

With `usebackq`, a source inside **double quotes** is interpreted as a **filename**. `delims=` usually preserves the line content instead of taking only the first token by default.

Important limitations:

- `for /F` normally **skips blank lines**.
- Lines starting with the `eol` character can be skipped (default `;`).
- CMD imposes line-length and encoding limits.
- Data with special characters can be **interpreted by CMD** when passed to `echo`/commands.
- Binary data or arbitrary pathnames with control characters are unsuitable for `for /F`.

If the goal is **preserving every byte of a file** or parsing structured data, use a more appropriate API/language. `for /F` is convenient for simple text, not a safe parser for all inputs.

### 7.2. Reading Output of a Command

Without `usebackq`, a source inside **single quotes** normally requests running a child command:

```bat
for /F "delims=" %%L in ('ver') do (
    echo OS information: %%L
)
```

`ver` only reads Windows version information. CMD can launch a child command interpreter to capture output into the loop; this impacts environment and error reporting.

With `usebackq`, **backquote** syntax distinguishes a command:

```bat
for /F "usebackq delims=" %%L in (`ver`) do (
    echo OS information: %%L
)
```

Backquotes here are **not** Bash command substitution, nor PowerShell's escape character. They are part of `for /F` source syntax when `usebackq` is active.

### 7.3. `for /F` Quote Reference Table

| Without `usebackq` | With `usebackq` | Intent |
| --- | --- | --- |
| `in ('command')` | `in (\`command\`)` | Run command and process its output. |
| `in ("literal text")` | `in ('literal text')` | Process literal string per `for /F` rules. |
| `in (file.txt)` | `in ("file name.txt")` | Read file; with `usebackq`, double quotes support filenames with spaces. |

Each example illustrates source classification only, not that all special characters inside will automatically be quoted properly for every subcommand. When sources involve `&`, `|`, quotes, or user data, prefer APIs passing separate arguments instead of building command strings.

### 7.4. `for /F` Does Not Simply Report the Subcommand's Exit Status

When using `for /F` to parse a command's stdout, matching lines do not prove the subcommand **succeeded** or failed. A command may emit an error/partial line and exit nonzero while the loop still processes lines.

Never use a `for /F ('command')` loop as the sole mechanism to verify deployment/backup status. For critical tasks, use an approach that **explicitly captures exit status** and verifies output completeness.

## 8. Modifiers for `FOR` Variables and Batch Parameters

CMD offers expansion syntax such as `%%~fF` in batch files. Common forms:

| Form in batch | Basic meaning |
| --- | --- |
| `%%F` | Current value of `FOR` variable `F`. |
| `%%~F` | Strip outer quotes if present. |
| `%%~fF` | Full path per CMD semantics. |
| `%%~dF` | Drive component. |
| `%%~pF` | Directory path component. |
| `%%~nF` | Filename without extension. |
| `%%~xF` | Extension. |
| `%%~nxF` | Filename and extension. |
| `%%~dpF` | Drive and directory. |
| `%%~zF` | File size per CMD rules when determinable. |

Example:

```bat
@echo off
setlocal DisableDelayedExpansion

for %%F in ("C:\Example Folder\report.txt") do (
    echo Full: "%%~fF"
    echo Name: "%%~nxF"
    echo Folder: "%%~dpF"
)

exit /b 0
```

The path here is a **hypothetical sample**; if the file does not exist, path-text modifiers still transform the text, while metadata-dependent fields like size may lack useful values.

**Do not treat modifier `~f` as an existence or permission check.** It transforms path representation without guaranteeing the file is real or accessible.

## 9. `if`: Basic Branching

CMD supports conditional forms such as:

```bat
if condition command
if not condition command
```

A multi-statement block:

```bat
@echo off
setlocal

set "MODE=test"

if /I "%MODE%"=="test" (
    echo Running in test mode
) else (
    echo Another mode
)

exit /b 0
```

Key points:

- `/I` requests **case-insensitive** string comparison in supporting `if` forms.
- Quotes around strings help build safer comparisons with spaces, **yet are not a universal input sanitizer**.
- `else` in a CMD block structure must normally follow closing/opening parentheses as `) else (` rather than sitting on an arbitrary separate line as in other languages.
- CMD has special parser rules for `(`, `)`, `&`, `|`, `<`, `>`, and `^`.

### 9.1. Distinguishing Strings from Numbers

With command extensions, CMD offers comparison operators such as:

| Operator | Meaning |
| --- | --- |
| `EQU` | Equal. |
| `NEQ` | Not equal. |
| `LSS` | Less than. |
| `LEQ` | Less than or equal. |
| `GTR` | Greater than. |
| `GEQ` | Greater than or equal. |

Example:

```bat
@echo off
setlocal EnableExtensions

set "COUNT=3"

if %COUNT% GEQ 2 (
    echo Count is at least 2
)

exit /b 0
```

When both sides of the expression are valid numbers per CMD rules, comparison can be performed numerically; with strings or invalid data, results and parsing can diverge from expectations. **Validate numeric inputs** before substituting untrusted data into an `if` expression.

### 9.2. `if /I` Does Not Affect Other Commands

`/I` is an `if` option for comparisons that support it. It does not make `for /F` case-insensitive, turn wildcards into regex, or apply to PowerShell's `Where-Object`.

## 10. `if exist` and `if defined`

Two very useful special forms in batches with command extensions enabled.

### 10.1. Checking Path Existence

```bat
@echo off
setlocal

set "INPUT=C:\Example Folder\sample.txt"

if exist "%INPUT%" (
    echo Input path exists
) else (
    echo Input path does not exist
)

exit /b 0
```

The example only **checks** without reading or writing the file. `if exist` works with files or directories, yet does not thoroughly verify that the path is a **regular file**, properly formatted, not a symlink/reparse point, readable, or unchanged after the check.

When deep verification is needed, use PowerShell/.NET filesystem APIs or tools with explicit contracts.

### 10.2. `if defined` Checks Whether an Environment Variable Has a Value in CMD

```bat
@echo off
setlocal

set "OPTION=enabled"

if defined OPTION (
    echo OPTION is defined
)

exit /b 0
```

`if defined NAME` takes **the variable name without `%` signs**. It differs from:

```bat
if "%OPTION%"=="enabled" echo Correct value
```

The first asks about existence/definition of the variable; the second asks about **its value**.

**Empty values** have special rules in CMD: `set "NAME="` normally **removes** the variable from CMD's environment, so do not assume you can distinguish "defined but empty" the same way as in other programming languages.

### 10.3. Checking Input Parameters

In `.cmd` files, `%1` is the first argument; `%~1` is the variant with outer quotes stripped if present.

```bat
@echo off
setlocal

if "%~1"=="" (
    >&2 echo Usage: %~nx0 ^<input-path^>
    exit /b 2
)

if not exist "%~1" (
    >&2 echo Input not found
    exit /b 3
)

echo Input path was found
exit /b 0
```

Notes:

- Untrusted input can contain special characters, quotes, or syntax affecting the parser. **`%~1` is not an anti-command-injection filter**.
- `<`/`>` characters in the usage line must be escaped (`^<`, `^>`) to print literally.
- When high safety with arbitrary paths is required, never inject unverified data directly into `cmd /c` or `call` strings.
- Never use `if exist` as the sole validation step before deleting/overwriting.

## 11. `if errorlevel N`: A Threshold, Not Equality

This is one of CMD's most critical pitfalls.

```bat
if errorlevel 1 echo Status 1 or higher
```

In this form, `if errorlevel N` tests whether **current error code is greater than or equal to N** per CMD semantics, **not equal to N**. Therefore:

```bat
if errorlevel 2 echo Status is 2 or higher
if errorlevel 1 echo Status is 1 or higher
```

With status 3, **both conditions are true**. If you want to classify distinct codes using `if errorlevel`, typically check **higher thresholds before lower thresholds**.

### 11.1. Exit-Code Classification Example

```bat
@echo off
setlocal

cmd /d /c exit /b 2

if errorlevel 2 (
    echo Failure class 2 or higher
    exit /b 2
) else if errorlevel 1 (
    echo Failure class 1
    exit /b 1
) else (
    echo Success or status less than 1
    exit /b 0
)
```

The example uses a finite child CMD returning an exit code without modifying files. **However**, do not infer the final branch strictly means "status 0" in every situation: some programs have negative codes or other semantics. For exact status matching, save the value right after the command and compare with parser control:

```bat
cmd /d /c exit /b 2
set "STATUS=%ERRORLEVEL%"

if "%STATUS%"=="2" echo Exactly two
```

`%ERRORLEVEL%` is supported by CMD as a dynamic value under appropriate conditions when command extensions are on; if an environment variable named `ERRORLEVEL` is manually defined, behavior can be shadowed or misleading.

### 11.2. Do Not Use `if errorlevel 0` to Confirm Success

Because the semantics are **greater than or equal to 0**, for non-negative codes `if errorlevel 0` is also true when the exit code is 1, 2, 3...

To test for code `0`, invert the threshold-1 test when assuming non-negative codes, or capture the exact code for comparison:

```bat
cmd /d /c exit /b 0
set "STATUS=%ERRORLEVEL%"

if "%STATUS%"=="0" (
    echo Exact success code zero
) else (
    echo Other exit status
)
```

Do not let another command execute between **the command under test** and capturing its code, as it can alter `ERRORLEVEL`.

### 11.3. `ERRORLEVEL` Is Each Program's Contract

Some native CLIs use nonzero statuses that are not technical errors. For instance, a search tool may return `1` for "no match", or a copy utility may use bitmask statuses.

Therefore, scripts must follow **the target tool's documentation**, never assuming "every nonzero `ERRORLEVEL` is an error requiring retry". In particular, never use `if errorlevel 1` as the sole rule to classify `robocopy` and tools using bitmask statuses.

## 12. `%VAR%` Expansion Pitfall Inside Parentheses

Consider:

```bat
@echo off
setlocal

set "RESULT=before"

if "A"=="A" (
    set "RESULT=after"
    echo RESULT=%RESULT%
)

echo Now=%RESULT%
exit /b 0
```

In standard CMD, `%RESULT%` **inside the parenthesized block** is expanded when the entire block is read/parsed, before `set "RESULT=after"` runs. The `echo` inside the block may print `before`, while the line **outside** prints `after`.

### 12.1. Fix Pattern with Delayed Expansion

```bat
@echo off
setlocal EnableExtensions EnableDelayedExpansion

set "RESULT=before"

if "A"=="A" (
    set "RESULT=after"
    echo RESULT=!RESULT!
)

echo Now=!RESULT!
exit /b 0
```

Now `!RESULT!` reflects the updated value at execution time inside the block.

**Do not assume delayed expansion should always be enabled.** When data consists of **filenames, passwords, URLs, or arbitrary text containing `!`**, enabling delayed expansion can drop or alter `!`. This is an input-data concern, not merely printing variable values.

### 12.2. When Is `%VAR%` Still Appropriate?

- When you want the value **from before the block began**.
- When the value is assigned **outside the block** and never changes inside.
- In simple single commands without complex parsing.
- When `!` in input data must be preserved and you intentionally keep delayed expansion disabled.

The decision must rest on **expansion timing**, not simply "`!` is newer syntax".

### 12.3. Parser Phases Cannot Be Replaced by One Simple Rule

CMD also processes `^`, `%...%`, `!...!`, parentheses, quotes, redirection, and special commands. `call` can trigger **an extra expansion pass**, and `for /F` can run child commands. Thus an escape trick working on a standalone `echo` line is not guaranteed to work inside `call`, `for`, or nested `cmd /c`.

**The safest solution for complex inputs is usually avoiding multi-layer command string concatenation**, using PowerShell/.NET or APIs passing discrete arguments.

## 13. CMD Quoting and Special Characters

CMD uses its own control characters:

| Character | Common role in CMD |
| --- | --- |
| `&` | Runs the next command regardless of prior status. |
| `&&` | Runs the next command if the prior command succeeded per CMD rules. |
| `||` | Runs the next command if the prior command failed per CMD rules. |
| `|` | Creates a pipeline between commands, often involving child CMD processes. |
| `>` / `>>` | Writes or appends stdout to a file. |
| `<` | Reads stdin from a file. |
| `2>` | Redirects stderr to a file or device. |
| `(` / `)` | Groups commands/block delimiters. |
| `^` | Escapes in many CMD contexts, though behavior depends on parser/quote layers. |
| `%` | Expands environment/batch parameters and `FOR` variables. |
| `!` | Expands variables via delayed expansion if enabled. |

Print-only example:

```bat
echo One & echo Two
```

CMD runs two `echo` commands sequentially. If you meant to print a literal `&`:

```bat
echo One ^& Two
```

In a single simple CMD parse pass, `^&` prevents `&` from acting as a command separator. When processed through `call` or additional `cmd /c` calls, different rules apply; never multiply `^` carets by guessing.

### 13.1. Quotes Protect Arguments Yet Are Not a Sanitizer

When invoking an executable with spaces in its path:

```bat
type "C:\Example Folder\readme.txt"
```

The path is an example only. Quotes help CMD keep the path as one argument in many contexts. However, if a value **can contain user-controlled quotes**, concatenating:

```bat
rem UNSAFE if USER_INPUT is unvalidated
rem some.exe "%USER_INPUT%"
```

is insufficient to guarantee no command injection across all parsing layers. Never inject untrusted web/API/CI variables directly into `cmd /c` or `call` strings.

### 13.2. File Paths Containing `!`

Example real filename:

```text
Report!Final.txt
```

If delayed expansion is enabled, filename or parameter data substituted into a command can be processed by CMD as `!NAME!` expansion. With arbitrary filename loops, you generally need to **disable delayed expansion when passing pathnames into commands**, or separate the iteration phase from the calculation phase.

Never automatically put `setlocal EnableDelayedExpansion` across an entire batch working with user-supplied filenames.

## 14. Combining `&`, `&&`, `||`, and `|` for Control Flow

Chaining operators allow concise flows:

```bat
echo First & echo Second
```

The second command always executes regardless of the first command's status.

```bat
cmd /d /c exit /b 0 && echo Child succeeded
```

`echo` after `&&` runs when the previous step succeeds per status.

```bat
cmd /d /c exit /b 7 || echo Child failed
```

`echo` after `||` runs when the previous step fails per status.

### 14.1. `&&`/`||` Are Status Conditions, Not a Typed `if`

```bat
commandA && commandB || commandC
```

Many read this as "if A succeeds run B, else run C", yet if `commandB` fails, `commandC` can also run. Therefore, when branches have multiple steps and require clear error codes, **using `if (...) else (...)` or checked subroutines** is usually more maintainable.

### 14.2. Pipelines Do Not Preserve State Like Normal Functions

CMD can execute pipeline stages in **child CMD processes**. Thus:

```bat
echo hello | findstr hello
```

is a sensible example for text data, yet do not put `set "COUNT=1"` on one side of a pipe expecting `COUNT` in the **parent CMD** to change.

Furthermore, a pipeline's exit code may reflect a single stage rather than aggregating errors from every step; standard CMD has no direct equivalent to Bash's `pipefail`. In critical workflows, verify each command's status by running separate steps or using an appropriate orchestrating program.

### 14.3. Redirecting Output When Debugging

```bat
some-command 1> "output.log" 2> "error.log"
```

Syntax illustration only; **this command creates or overwrites target files if run**. `>` differs from `>>`: `>` truncates, `>>` appends. Never redirect to important files without backups or understanding write permissions.

`2>nul` hides error messages yet **does not turn failure into success**; never use it to "fix" a script whose failure cause is unknown.

## 15. `call`: Calling Another Batch and Returning

When a batch invokes **another batch** by name/path in standard CMD style, control can **transfer to that other batch** without returning to the remaining lines of the calling batch as expected.

Example in `main.cmd`:

```bat
@echo off
setlocal

echo Before child batch
call ".\child.cmd"
echo After child batch

exit /b 0
```

Assume `child.cmd` exists and is a **trusted** file. `call` allows `main.cmd` to resume after the child batch finishes per CMD rules.

### 15.1. `call` Is Unnecessary for Every Executable

When a batch invokes an executable such as `where.exe` or `cmd.exe` directly, the command normally waits for it to finish and proceeds to the next line; you **do not need** `call` just because it is an external process.

`call` is specifically important for **batch-to-batch** calls and **`:label` subroutines**. Do not prefix every command with `call`, as it changes how CMD expands and parses strings.

### 15.2. Always Check the Child Batch's Exit Code

```bat
@echo off
setlocal EnableExtensions

call ".\child.cmd"
set "CHILD_STATUS=%ERRORLEVEL%"

if not "%CHILD_STATUS%"=="0" (
    >&2 echo Child batch failed
    exit /b %CHILD_STATUS%
)

echo Child batch succeeded
exit /b 0
```

`child.cmd` is only an example; the complete snippet cannot run without that file.

The child batch's exit code must be **captured immediately** after `call`. If the child exits using `exit` without `/b`, it can terminate the entire CMD process, leaving the caller no chance to inspect status.

### 15.3. Do Not Use `call` to Re-Parse Arbitrary Input

CMD performs **an extra expansion/parsing pass** on certain `call` statements. This enables tricks like `call echo %%VAR%%`, yet creates hazards:

- Initial data containing `%` can undergo additional expansion.
- Control characters in variables can be interpreted unexpectedly.
- A user-provided argument string can become CMD code upon re-parsing.
- Debugging commands with multiple layers of `^`/`%`/`!` is difficult to verify.

**Never use `call` as an `eval` substitute** or quick quoting workaround. If execution based on structured data is needed, use an API/language with safe argument passing.

## 16. `call :label`: Subroutines Inside the Same Batch File

In batches with command extensions enabled, `call :Name` invokes a **subroutine** marked by a label in the same file, then returns to the statement following `call`.

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

echo Main begins
call :ShowMessage "hello"
echo Main resumes

exit /b 0

:ShowMessage
echo Subroutine received: %~1
exit /b 0
```

Explanation:

- `:ShowMessage` is a label.
- `call :ShowMessage "hello"` creates a **batch subroutine context**.
- `%~1` is the subroutine's first argument with outer quotes stripped per modifier rules.
- `exit /b 0` inside the subroutine returns control to the line after `call`, with status `0`.
- `exit /b 0` in main ends the batch so CMD does not "fall through" into label definitions.

### 16.1. Why Must You Exit Main Before the Label Section?

CMD does not treat labels as function bodies that are skipped automatically. If main runs to the end without an appropriate `goto :eof` or `exit /b`, the interpreter continues right past label lines and **executes statements after labels as sequential code**.

Therefore, a clean layout:

```text
MAIN
  ... processing ...
  EXIT /B <status>

:SUB_A
  ... processing ...
  EXIT /B <status>

:SUB_B
  ... processing ...
  EXIT /B <status>
```

### 16.2. Where Does `goto :eof` Return?

In CMD with command extensions, `goto :eof` is a virtual label denoting **the end of the current batch context**:

- In main: normally ends the batch file, returning control to the caller.
- Inside a subroutine called via `call :label`: normally **returns to the call site**.
- It does not require defining a real `:eof` label.

Example:

```bat
:SayHi
echo Hello
goto :eof
```

However, when needing to return an **intentional exit code**, `exit /b N` is usually clearer:

```bat
:ValidateInput
if "%~1"=="" exit /b 2
exit /b 0
```

`goto :eof` does not automatically reset status to `0`; avoid relying on an unexpected stale exit code.

### 16.3. `goto LABEL` Differs from `call :LABEL`

```bat
goto NextStep
```

moves execution to `:NextStep`; it is a **jump**, not a call/return. It does not save a return address like `call :NextStep`.

If you use `goto` as if calling a function, once the label section ends you may skip main steps or fall into unintended branches.

## 17. Parameters `%0`, `%1`, `%*`, and Modifiers

In batch:

| Expression | Meaning |
| --- | --- |
| `%0` | Name/invocation of the batch or subroutine per context. |
| `%1` | First argument. |
| `%2` ... `%9` | Subsequent arguments per batch rules. |
| `%*` | Argument set passed per CMD rules (use cautiously with re-parsing). |
| `%~1` | First argument without outer quotes. |
| `%~f1` | Full path of the first argument when interpreted as a path. |
| `%~nx1` | Name and extension portion of the path in argument 1. |
| `%~dp0` | Drive and directory of the running batch. |
| `%~nx0` | Filename and extension of the running batch. |

### 17.1. Using `%~dp0` to Get the Script's Directory

CMD has both a process **current working directory** and a directory **containing the script**. They are not necessarily identical.

```bat
@echo off
setlocal

echo Script directory: "%~dp0"
echo Current directory: "%CD%"

exit /b 0
```

`%~dp0` is very useful when a script ships with a config file or tool relative to the script directory. Still, it is not proof that the file exists or is trustworthy.

### 17.2. `shift` Shifts Parameter Positions

In batch, `shift` shifts parameters per CMD rules when processing more arguments. However:

- `%*` has its own rules and does not simply become the remaining list after every `shift`.
- Quoting of individual arguments can be affected if reassembled.
- Never parse CSV, JSON, or arbitrary command strings using only `%1`/`shift`.

For CLIs with many flags/subcommands and complex validation, PowerShell's `[CmdletBinding()]`, `param(...)`, and parameter binding are far stronger.

### 17.3. `call :label` with Arguments

```bat
@echo off
setlocal EnableExtensions

call :PrintTwo "first" "second"
exit /b %ERRORLEVEL%

:PrintTwo
echo A=%~1
echo B=%~2
exit /b 0
```

This example uses **fixed arguments with no special shell characters**. If `%~1` comes from user input, printing via `echo` alone **does not guarantee protection against parser injection** across all contexts; inspect sources and parse boundaries.

## 18. `setlocal` and `endlocal`: Managing Batch Environment

Each CMD process has its own environment. In batch, `setlocal` creates a **temporary environment-change scope**; `endlocal` restores the prior state.

```bat
@echo off

set "DEMO_STATE=before"

setlocal
set "DEMO_STATE=inside"
echo Inside=%DEMO_STATE%
endlocal

echo Outside=%DEMO_STATE%
exit /b 0
```

Result in a standard CMD: inside `setlocal`, value is `inside`; after `endlocal`, it returns to `before`. **Note:** this snippet modifies `DEMO_STATE` in the calling CMD if run directly in the same process; in production batch files, place `setlocal` at the top so variables never leak to the caller session.

### 18.1. Enabling/Disabling Command Extensions and Delayed Expansion

```bat
setlocal EnableExtensions DisableDelayedExpansion
```

or:

```bat
setlocal EnableExtensions EnableDelayedExpansion
```

These modes control how the parser handles corresponding commands. **Do not enable delayed expansion by default for an entire workflow** if pathnames containing `!` must be handled.

### 18.2. Passing Results Out Across `endlocal`

Sometimes a subroutine computes a value inside `setlocal` and must return one variable outward. A common trick is:

```bat
endlocal & set "RESULT=%RESULT%"
```

However, this trick relies on **when `%RESULT%` is expanded**; when nested inside `(...)` blocks, combined with `call`, or carrying special characters, it can break or create vulnerabilities. Never apply it mechanically to untrusted inputs.

For scripts returning rich data, designing a **file/structured-output protocol**, a PowerShell script, or a dedicated program is easier to verify.

### 18.3. `setlocal` Can Affect `ERRORLEVEL`

Some `setlocal` invocations can modify `ERRORLEVEL` depending on options and command extensions. Therefore:

```bat
external-command
setlocal
echo %ERRORLEVEL%
```

is **not** a reliable pattern to preserve `external-command`'s status. Capture status **immediately after the command under test**, before any `setlocal`/`echo`/`call`.

## 19. Complete Script Structure: `for`, `if`, `call`, and Exit Codes

The following example can be saved as `sum-demo.cmd` on a Windows machine for practice. It **only prints numbers**, writes no files, and needs no external modules or executables.

```bat
@echo off
setlocal EnableExtensions EnableDelayedExpansion

set "TOTAL=0"

for /L %%I in (1,1,5) do (
    if %%I GEQ 3 (
        echo Including value %%I in the sum
    ) else (
        echo Processing value %%I
    )

    set /a TOTAL+=%%I >nul
)

call :ShowTotal "!TOTAL!"
set "CODE=!ERRORLEVEL!"

if not "!CODE!"=="0" (
    >&2 echo Subroutine failed with code !CODE!
    exit /b !CODE!
)

echo All steps finished
exit /b 0

:ShowTotal
if "%~1"=="" (
    >&2 echo Missing total value
    exit /b 2
)

echo Sum = %~1
exit /b 0
```

### 19.1. Step-by-Step Explanation

1. `setlocal ...` isolates the environment and enables delayed expansion for values computed inside the block.
2. `for /L` runs five iterations with variable `%%I`.
3. `if %%I GEQ 3` branches the printed message.
4. `set /a TOTAL+=%%I >nul` accumulates the sum and hides calculation output.
5. `call :ShowTotal "!TOTAL!"` passes the computed value to the subroutine.
6. `:ShowTotal` checks for missing parameter and prints the result.
7. `exit /b 0` in the subroutine returns to main.
8. `CODE` captures `ERRORLEVEL` after `call`; `if` determines success/failure.
9. `exit /b 0` in main reports success to the caller.

The subroutine input in this example is **a number computed by the script itself**, not an untrusted string; thus passing `!TOTAL!` into `call` carries lower risk than arbitrary input.

### 19.2. Why Not Use `goto` Instead of `call`?

If `call :ShowTotal` were replaced with `goto ShowTotal`, CMD would jump to the label **without a return context** back to main. When `exit /b 0` ran inside the label, the batch would exit instead of returning to inspect `CODE`.

### 19.3. Why Not Use `%TOTAL%` Inside `for`?

Due to early block expansion, `%TOTAL%` would reflect the pre-loop value rather than each iteration's value. `!TOTAL!` retrieves the updated value when delayed expansion is on.

**However**, if the goal is iterating filenames containing `!`, separate filename handling from delayed-expansion sections rather than copying this arithmetic pattern verbatim into a file-path loop.

## 20. "Break" and "Continue" in CMD Differ from Other Languages

CMD does not have `break`/`continue` constructs for `for` with the same syntax and semantics as Bash, PowerShell, or JavaScript.

To **skip an iteration**, you can typically use `if` to perform work only when the condition holds:

```bat
@echo off
setlocal

for /L %%I in (1,1,5) do (
    if not %%I EQU 3 (
        echo Process %%I
    )
)

exit /b 0
```

This is **conditional filtering**, not a true `continue`.

### 20.1. Exiting a Loop Early

When needing to terminate a loop early, one approach is **placing the loop inside a subroutine** and using `exit /b` to exit the subroutine with a status, which the caller then handles.

```bat
@echo off
setlocal EnableExtensions

call :RunLimitedLoop
set "LOOP_STATUS=%ERRORLEVEL%"

echo Loop status = %LOOP_STATUS%
exit /b %LOOP_STATUS%

:RunLimitedLoop
for /L %%I in (1,1,5) do (
    if %%I GEQ 4 exit /b 0
    echo Loop value %%I
)

exit /b 0
```

Here `exit /b 0` inside the subroutine ends **the subroutine batch context**, skipping remaining iterations. Calling `exit /b` inside a `for` body depends on batch context; this pattern targets subroutines called within the file, not commands typed directly at CMD.

### 20.2. Avoid Arbitrarily `goto`-ing Out of Parentheses

Techniques using `goto :label` from inside `for (...)` exist, yet they depend on parser boundaries, jump flow, and block re-entry. For maintainable scripts, extracting the loop into a **subroutine** and returning explicit status is clearer and less fragile.

## 21. Step-by-Step Error Checking Pattern

A batch needing to stop when a required step fails:

```bat
@echo off
setlocal EnableExtensions

call :FirstStep
if errorlevel 1 (
    >&2 echo FirstStep failed
    exit /b 1
)

call :SecondStep
if errorlevel 1 (
    >&2 echo SecondStep failed
    exit /b 1
)

echo Workflow succeeded
exit /b 0

:FirstStep
echo First step ran
exit /b 0

:SecondStep
echo Second step ran
exit /b 0
```

The subroutines are print-only stubs. Real scripts should:

- Read status **right after** each step.
- Classify error codes per the target command's docs, rather than assuming one threshold fits every tool.
- Return useful specific codes to caller/CI.
- Never print `"Workflow succeeded"` if a required step failed.
- If side effects exist, halt per policy to avoid further writes on invalid inputs.

### 21.1. Preserving the Exact Error Code

In real scripts, if you want to return the child's exact status, save it and `exit /b` with that value at the proper point:

```bat
call ".\trusted-tool.cmd"
set "CODE=%ERRORLEVEL%"

if not "%CODE%"=="0" (
    >&2 echo A required step failed
    exit /b %CODE%
)

exit /b 0
```

This pattern assumes `trusted-tool.cmd` exists, has been verified, and does not reset `ERRORLEVEL` unpredictably before exiting. Never call a batch file freshly downloaded or from an untrusted directory simply because its name looks plausible.

### 21.2. Caution with `if errorlevel` on Tools Returning Negative or Bitmask Codes

`if errorlevel 1` only tests a **threshold**. In systems with native utilities returning complex codes, check **exact values** or interpret per documentation. A nonzero code may mean "not found", "warnings present", or "success with differences" rather than a fatal stop error.

## 22. Relationship Among `for /F`, Pipelines, and Environment Variables

Suppose you want to capture lines from a command's output and update a variable:

```bat
@echo off
setlocal EnableDelayedExpansion

set "COUNT=0"

for /F "delims=" %%L in ('ver') do (
    set /a COUNT+=1 >nul
)

echo Lines processed: !COUNT!
exit /b 0
```

`ver` is a read-only command. `for /F`'s processor runs the source command and feeds each matching line into the body of **the current batch**, so `COUNT` inside the body can be updated.

This differs from:

```bat
set "COUNT=0" | some-command
```

because one side of a pipeline can run in a child CMD and `set` **does not propagate** environment changes back to the parent process.

However, in `for /F`, the source command can run separately and its status **is not forwarded by `for /F` as a complete standard result** for all cases. Distinguish:

- Line data read by `for /F`.
- Status of the source command.
- Status of commands executed inside the body.
- Overall script status when main runs `exit /b`.

**Do not confuse "iterated over N lines" with "source command succeeded and data is complete".**

## 23. Safe Control Flow with Paths and Inputs

When scripts run in CI jobs or automation, inputs can arrive from:

- Command-line parameters.
- Environment variables.
- Filenames.
- `for /F` output.
- Config files or external APIs.

An input valid as **text** can still be dangerous if CMD interprets it as commands. Principles:

### 23.1. Restrict Input Scope

If a script only accepts modes `dev`, `test`, `prod`, **validate against a closed allowlist**:

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

set "MODE=%~1"

if /I "%MODE%"=="dev" goto ModeOk
if /I "%MODE%"=="test" goto ModeOk
if /I "%MODE%"=="prod" goto ModeOk

>&2 echo Invalid mode
exit /b 2

:ModeOk
echo Accepted a supported mode
exit /b 0
```

This pattern helps with **simple controlled string inputs**. `set "MODE=%~1"` can still be broken by caller-supplied quotes; **do not treat this as an anti-command-injection parser for arbitrary input**. For inputs from untrusted sources, use tools/APIs with stronger binding and validation.

### 23.2. Do Not Concatenate Inputs into Command Strings

Dangerous:

```bat
rem DO NOT USE WITH UNTRUSTED USER_INPUT:
rem cmd /c %USER_INPUT%
rem call %USER_INPUT%
```

Any control character or quote can make CMD execute unintended commands. Even if the user only meant to pass a path, a string re-parsed via `cmd /c` or `call` can carry different semantics.

### 23.3. Separate Path Handling from State Handling

With arbitrary filenames, variables containing `!` under delayed expansion can be altered, while `%VAR%` inside blocks gets snapshotted. No single short quoting trick handles **every character, command, and parser layer** in CMD.

If the real problem requires handling arbitrary filenames, Unicode, JSON/CSV, or untrusted input, prefer **PowerShell/.NET** with explicit file/argument APIs rather than maintaining complex CMD scripts with `call` re-expansion.

## 24. CMD vs. PowerShell/Bash: Same Idea, Different Semantics

| Goal | CMD batch | PowerShell | Bash |
| --- | --- | --- | --- |
| Loop over items | `for %%I in (...) do ...` | `foreach ($i in ...) { ... }` | `for i in ...; do ...; done` |
| Loop over numbers | `for /L %%I in (1,1,5) do ...` | `foreach ($i in 1..5) { ... }` | `for ((i=1;i<=5;i++)); do ...; done` |
| Loop over output lines | `for /F ... in ('cmd') do ...` | Object pipeline/`ForEach-Object`; native text when applicable. | `while IFS= read -r ...` or other text APIs. |
| Conditionals | `if ... (...) else (...)` | `if (...) { ... } else { ... }` | `if command; then ...; else ...; fi` |
| Error checking | `if errorlevel N`, `%ERRORLEVEL%` | `try/catch`, `$LASTEXITCODE` for native. | `$?`, `if command`, `set -o pipefail` when needed. |
| Call subroutine | `call :Label` then `exit /b`. | Function/scriptblock; `return`, `throw`. | Function; `return` status. |
| Call another script | `call other.cmd` to return. | `& '.\other.cmd'` via native/script mechanism. | `bash ./other.sh` or `./other.sh`. |
| Variables in blocks | `%VAR%` expands early; `!VAR!` delayed. | `$var` by scope and evaluation time. | `$var` at runtime, per shell expansion. |
| Environment scoping | `setlocal`/`endlocal`. | Variable scopes and process environment. | Function scope, subshell/environment/export. |
| The `&` sign | Unconditional command chaining. | Call operator `&` in command position. | Runs background job when placed at end of command. |
| Pipeline | `|` connects text/byte output, with CMD subprocesses. | Object pipeline for cmdlets; native text/streams for executables. | Byte streams across FDs. |

### 24.1. Comparing the Same Intent

**CMD inside a batch file:**

```bat
for /L %%I in (1,1,3) do echo CMD %%I
```

**PowerShell:**

```powershell
foreach ($i in 1..3) {
    "PowerShell $i"
}
```

**Bash:**

```bash
for i in 1 2 3; do
  printf 'Bash %s\n' "$i"
done
```

All three print three values, yet their parsers, environments, and error semantics differ completely. Never port syntax verbatim from one environment to another.

## 25. When Should You Leave Batch for PowerShell?

CMD batch remains useful when:

- You need a small Windows wrapper of a few commands.
- Using a Windows tool that already ships `.cmd`/`.bat` scripts.
- A legacy workflow is deeply integrated with CMD and well tested.
- You need a fallback in minimal Windows environments with `cmd.exe` where other tools are absent.

PowerShell is usually a better fit when:

- Inputs are JSON, quoted/comma-containing CSV, XML, or objects.
- Unicode, long paths, or complex filenames are required.
- `try/catch`, typed validation, and multi-branch automated tests are needed.
- Clear filesystem/registry/service APIs are required.
- Fine-grained error classification and native argument passing are needed.
- Reusable multi-module, versioned code is required.
- Cross-platform execution is required.

**Do not treat PowerShell as an excuse to skip permission checks or input validation.** PowerShell scripts can also execute dangerous code if using `Invoke-Expression` or passing untrusted strings to `cmd /c`.

## 26. Troubleshooting `for`, `if`, `call`, and Control Flow

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| `%%I was unexpected` in interactive CMD | Used `%%I` instead of `%I`. | Distinguish batch files from interactive CMD. |
| `%I` fails in `.cmd` | Missing second `%` on `FOR` variable. | Use `%%I` inside files. |
| `COUNT` fails to increment when printed in loop | `%COUNT%` expanded before block ran. | Use delayed expansion when data permits. |
| Filename with `!` gets altered | Delayed expansion is enabled. | Disable delayed expansion in pathname phase or use another API. |
| `for /F` drops lines starting with `;` | Default `eol` character. | Set appropriate `eol`, remembering other limits. |
| `for /F` skips blank lines | `for /F` parser rule. | Do not use it to preserve all lines verbatim. |
| `for /F` misparses CSV with quoted commas | `delims` is not a full CSV parser. | Use a real CSV parser in PowerShell/.NET. |
| `if errorlevel 1` triggers even for code 3 | Condition is `>= 1`, not `== 1`. | Check higher thresholds first or exact status. |
| `if errorlevel 0` reports success on failure | Positive codes are also `>= 0`. | Compare actual code `0`. |
| `else` raises syntax error | Misplaced parentheses; missing `) else (`. | Fix block structure and parser syntax. |
| Lines after another batch never run | Forgot `call` when calling batch from batch. | Use `call "child.cmd"` when return is needed. |
| `goto :label` doesn't return to main | `goto` jumps; not a subroutine call. | Use `call :label` and `exit /b`. |
| Script falls through into labels | Main lacks `exit /b` before subroutine area. | Separate entry and exit cleanly. |
| `exit` closes CMD window | Missing `/b`. | Use `exit /b N` in batch files. |
| `%ERRORLEVEL%` is odd or stale | Captured late, shadowed by variable, or block expansion. | Capture right after command; control scope/parse timing. |
| Variable modified in pipe missing in parent | Pipe can run commands in child CMD. | Use `for /F` when suitable or restructure. |
| Quoting works with `echo` yet breaks in `call` | `call` can re-parse. | Avoid multi-layer parsers; validate inputs. |
| Script behaves differently from IDE/CI | Different CWD/`PATH`/launcher/environment. | Log selectively; use `%~dp0` and trusted paths. |
| Path is valid yet file unreadable | Permissions, file changed, encoding/filename. | Do not rely solely on `if exist`; handle real operation errors. |

### 26.1. Quick Debug Checklist

1. Is the script running in **CMD** or PowerShell/Bash?
2. Is the snippet **interactive CMD `%I`** or **batch file `%%I`**?
3. Is `setlocal` setting command extensions/delayed expansion as intended?
4. Is the value updated **inside `(...)`**? If so, is `%VAR%` stale?
5. Do files/paths contain `!`, `&`, parentheses, quotes, or `%`?
6. Is `if errorlevel N` being read as a **threshold** rather than equality?
7. Is `ERRORLEVEL` captured **right after the required command**?
8. Is `call` genuinely needed—calling another batch or an executable?
9. Do `call :label` and `exit /b` properly bound subroutines?
10. Does any `goto` jump unexpectedly out of a block?
11. Is `for /F` skipping blank lines/`eol` or misparsing delimiters?
12. Does CI receive nonzero if a step fails?
13. Are logs sufficient without exposing environment variables/secrets?
14. Are you trying to parse data in batch where PowerShell would fit far better?

## 27. Practice Exercises

### Exercise A — Switching Between Interactive CMD and Batch File

Write two variants of a loop printing `one`, `two`, `three`: one entered directly in CMD, one saved in a `.cmd` file.

Explain why `%I` in the interactive session must become `%%I` in the batch file. Do not run that syntax in PowerShell and conclude CMD is broken.

### Exercise B — Ascending and Descending `for /L`

In a `.cmd` file, write loops to:

- Print numbers from `1` to `5`.
- Print numbers from `5` down to `1`.
- Print even numbers from `2` to `10`.

Explain the meaning of `(start,step,end)` and why step `0` must be avoided.

### Exercise C — `for` Loop with Multiple Statements

Write a `for` loop printing `start` and `done` messages for `alpha` and `beta`. Why are `(...)` needed for two statements in one iteration? If values contain spaces, how must quoting be handled?

### Exercise D — Stale Variable in a Block

Predict the output:

```bat
@echo off
setlocal
set "N=0"

for /L %%I in (1,1,3) do (
    set /a N+=1 >nul
    echo %N%
)
```

Fix it so each iteration prints `1`, `2`, `3`. Why shouldn't `!N!` be enabled unconditionally when the loop handles pathnames containing `!`?

### Exercise E — `for /D` and `for /R`

On a test directory you have permission to read:

1. Write `for /D` to list subfolders.
2. Write `for /R` to list `.txt` files across the tree.
3. Use modifiers `%%~fF` and `%%~nxF` to display full paths/filenames.

Why not add `del` to the loop while first verifying scope?

### Exercise F — `for /F` and Parser Limitations

A hypothetical text file contains:

```text
alpha
;comment
beta gamma

delta
```

With `for /F "usebackq delims="`, which lines may be skipped by default? Why is `for /F` unsuitable for copying every line verbatim or parsing CSV with quoted commas?

### Exercise G — Distinguishing `usebackq`

Explain the roles of the three sources in `for /F` when `usebackq` is enabled: filename with spaces in double quotes, literal string in single quotes, and command in backquotes.

Why are backquotes in CMD `for /F` unlike PowerShell backticks?

### Exercise H — `if exist` and `if defined`

Write a read-only batch:

1. Check whether the path passed via `%~1` exists.
2. Check whether variable `APP_MODE` is defined.
3. If input is missing, print usage and return `exit /b 2`.

Explain `if exist` limitations: can it prove the path is readable and a regular file?

### Exercise I — String and Numeric Conditions

Use `if /I` to compare `MODE` against `test` case-insensitively. Use `GEQ` to check if `COUNT` is greater than or equal to 3.

Why must numeric data from users be validated before inserting into CMD expressions?

### Exercise J — `if errorlevel` Is a Threshold

Suppose a child returns exit code `3`. Predict the output of:

```bat
if errorlevel 2 echo two-or-higher
if errorlevel 1 echo one-or-higher
if errorlevel 0 echo zero-or-higher
```

Rewrite to classify exact `3` after **saving status immediately**. Why is `if errorlevel 0` not a check for success?

### Exercise K — `call` and `goto`

A file `main.cmd` must run `child.cmd` and then print `Main done`. What is needed to ensure the subsequent line runs? If `call` is replaced with `goto :Child`, what changes regarding the return address?

### Exercise L — Subroutines and Exit Codes

Write a batch containing `main`, `:Check`, `:PrintResult`:

- `main` calls `:Check`.
- `:Check` returns `0` for valid input, `2` for missing input.
- `main` captures `ERRORLEVEL` and calls `:PrintResult` only when `:Check` succeeds.
- The script finishes with `exit /b` and an explicit status.

Why must main be prevented from "falling through" into the label section?

### Exercise M — `&&`, `||`, and `&`

Distinguish the outputs of:

```bat
echo A & echo B
cmd /d /c exit /b 0 && echo success
cmd /d /c exit /b 7 || echo failure
```

Explain `A && B || C`: if A succeeds yet B fails, can C still run? Why is `if (...) else (...)` sometimes clearer?

### Exercise N — `setlocal`, `endlocal`, Delayed Expansion

Explain why a variable set inside `setlocal` normally does not persist after `endlocal`. Write an example incrementing a variable in `for` and printing with `!VALUE!`. Note the risk when real data contains exclamation marks.

### Exercise O — Comparing CMD with PowerShell and Bash

Write a loop printing numbers 1–3 in all three environments. Compare subroutine/function calls, status checks, and `&`. Why can't you copy all syntax from PowerShell into CMD just because both run in Windows Terminal?

### Exercise P — CI Scenario with `for`, `if`, `call`

A Windows CI job has three steps `validate`, `build`, `test`, each a trusted batch, needing to:

1. Validate inputs before calling build.
2. Invoke each batch with `call` and capture status immediately.
3. Skip test if build fails.
4. Print logs distinguishing which step failed.
5. Return nonzero to CI on error.
6. Keep tokens or full environments out of logs.
7. Use explicit paths rather than relying on the runner's CWD.

Design a `main.cmd` using `if`, `call`, and `exit /b`. If iterating multiple cases, use `for` over a bounded set; explain how to prevent delayed expansion from corrupting paths containing `!`.

### Exercise Q — Reviewing an Unsafe Batch

A script contains:

```bat
setlocal EnableDelayedExpansion
set "TARGET=%~1"

for /F "delims=" %%L in ('echo %TARGET%') do (
    call echo %%L
)
```

Identify at least four risks or bugs: untrusted data injected into subcommand, `call` re-expansion, `!` characters altered, `for /F` dropping lines/`eol`, and missing error-code checks. Propose replacements: validate inputs via parameters, avoid `cmd /c`/`call` on data strings, or move to PowerShell with explicit input APIs.

**Expected outcome:** learners can write `.cmd` files using **`for` to iterate**, **`if` to branch**, **`call` to invoke batches or subroutines and return**, distinguish `for %I` from `for %%I`, understand `for /F` limits and `%VAR%`/`!VAR!` expansion timing, properly use `goto :eof`/`exit /b`/`ERRORLEVEL`, handle quoting and special characters cautiously, and distinguish CMD control flow from PowerShell and Bash for safe, testable automation.
