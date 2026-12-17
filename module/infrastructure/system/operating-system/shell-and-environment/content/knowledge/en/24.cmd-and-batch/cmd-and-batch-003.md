# Percent-Syntax Variable References in CMD and Batch

## 1. Why Can the Same `%COUNT%` Print Two Different Values?

Consider this code **intended for a `.cmd` or `.bat` file**:

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion
set "COUNT=1"

echo Before block: %COUNT%
(
    set "COUNT=2"
    echo Inside block: %COUNT%
)
echo After block: %COUNT%

endlocal
```

In standard CMD, the output is:

```text
Before block: 1
Inside block: 1
After block: 2
```

The `set` command inside parentheses **did modify** the variable. However, `%COUNT%` inside the same parenthesized block can be expanded when `cmd.exe` **reads/parses the entire block**, before the commands inside execute. Consequently, the `echo` inside still sees the old value.

This is the core mechanism of **"Percent-syntax variable references"**, belonging to the **CMD and Batch** chapter of module `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT`. The module helps master the shell, quoting, paths, environment, I/O streams, pipelines, exit codes, and comparing Bash with PowerShell to write safe, testable Windows scripts.

After this lesson, you will be able to:

1. Use `%NAME%` to reference environment variables in CMD.
2. Distinguish `%NAME%` from batch parameters `%0`–`%9` and `%*`.
3. Use `%A` properly at the CMD prompt and `%%A` in batch file `FOR` loops.
4. Explain **block parse-time** variable expansion versus `!NAME!` when *delayed expansion* is enabled.
5. Apply string replacement, substring slicing, and special dynamic variables using proper CMD syntax.
6. Recognize risks when values contain `%`, `!`, `&`, spaces, quotes, and untrusted input.
7. Maintain proper environment scope, error codes, and value passing among CMD, PowerShell, and native programs.

## 2. Mind Map: Three Families of Percent Notation

```mermaid
flowchart TD
    A["Syntax with % in cmd.exe"] --> B["%NAME%: environment variable"]
    A --> C["%0..%9, %*: batch parameters"]
    A --> D["%A / %%A: FOR loop variable"]
    B --> E["Can slice or replace strings: %NAME:~0,3%"]
    C --> F["Has parameter modifiers: %~dp0, %~nx1"]
    D --> G["Has FOR modifiers: %%~fA, %%~nxA"]
    A --> H["Parsed per command/block"]
    H --> I["Want updated value inside block: delayed !NAME!"]
```

These groups are **syntactically related but not identical**. `%PATH%` is an environment variable; `%1` is the first batch parameter; `%%F` represents a loop variable in a batch file. Applying one group's rules to another can cause CMD to ignore what you intended or raise hard-to-read errors.

## 3. CMD Is an Interpreter, Not PowerShell

`cmd.exe` is the Windows command interpreter, executing internal commands such as `set`, `if`, `for`, `echo` and orchestrating external executables. It follows CMD and batch parsing rules; it does not directly use Bash or PowerShell syntax.

| Goal | CMD/batch | PowerShell | Bash |
|---|---|---|---|
| Read `PATH` environment | `%PATH%` | `$env:PATH` | `$PATH` |
| Set current process env variable | `set "X=value"` | `$env:X = 'value'` | `export X=value` |
| Use variable in string | `echo %X%` | `Write-Output "$env:X"` | `printf '%s\n' "$X"` |
| Loop variable | `%A` at prompt, `%%A` in batch | `foreach ($x in ...)` | `for x in ...` |
| Command status variable | `%ERRORLEVEL%` in matching conditions | `$LASTEXITCODE` for native | `$?` or `PIPESTATUS` |
| Common escape | Caret `^`, context-dependent | Backtick | Backslash |

**Do not copy `echo %PATH%` verbatim** into PowerShell expecting it to read the environment. PowerShell treats `%` as a character or operator depending on context, without performing CMD percent-expansion.

## 4. `set "NAME=value"`: Create a Value Before Referencing It

In CMD, the internal `set` command creates or modifies an environment variable in the current `cmd.exe` process.

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

set "COLOR=blue"
echo COLOR=%COLOR%

set "COLOR=green"
echo COLOR=%COLOR%

set "COLOR="
endlocal
```

`set "COLOR=value"` is a standard idiom because double quotes **enclose the assignment**, avoiding accidentally including trailing spaces in the value and ensuring many special characters within the assignment are handled more cleanly.

Compare:

```bat
REM Easy to include trailing spaces in the value if typed like this:
REM set NAME=value   

REM Clearer pattern:
set "NAME=value"
```

In CMD, `set "NAME="` **deletes the environment variable from the current process**, rather than setting a zero-length string as an independently existing variable under all checks. When needing to represent an empty value in data, use an explicit protocol or data object rather than relying solely on environment-variable existence.

## 5. Basic Reference `%NAME%`

`%NAME%` instructs CMD to expand to the corresponding environment variable's value while parsing the command.

```bat
@echo off
setlocal DisableDelayedExpansion

set "PROJECT=report-service"
set "MODE=testing"

echo Project: %PROJECT%
echo Mode: %MODE%
echo Both values: [%PROJECT%] [%MODE%]

endlocal
```

The `%` pair delimits the name of an **environment variable**. On Windows, environment variable names used via CMD are generally **case-insensitive**, so `%PROJECT%` and `%project%` typically refer to the same variable.

However, **do not assume every variable type in CMD is case-insensitive**: single-letter `FOR` variables have their own rules and are case-sensitive when referenced.

A `%NAME%` reference does not execute a command stored in `NAME` like a "function". It produces text in CMD's parse stream; whether that text affects command syntax is a separate matter, especially with `CALL`, special characters, or nested command interpreters.

## 6. Unset Variables and Why `echo %VAR%` Easily Misleads

An environment variable can be **undefined**. In batch files, a percent reference to a nonexistent variable normally expands to an empty string:

```bat
@echo off
setlocal DisableDelayedExpansion

set "MY_UNSET_EXAMPLE="
echo Before:[%MY_UNSET_EXAMPLE%]:After
if not defined MY_UNSET_EXAMPLE echo Variable is not defined

endlocal
```

The snippet prints `Before:[]:After` and the notice that the variable is undefined. You should not simply write `echo %MY_UNSET_EXAMPLE%` to inspect, because if the remainder is empty, `echo` can report `ECHO is on/off` status rather than an "empty value".

Some expansion behavior for **undefined variables at an interactive CMD prompt** can differ from batch files; do not build workflows relying on the prompt keeping or removing `%UNKNOWN%` literally. When checking is needed, use `if defined` in the appropriate context.

**Warning:** `if defined NAME` relies on CMD command extensions; this lesson uses `setlocal EnableExtensions` in examples that depend on this feature.

## 7. Process Environment and Inheritance

`set` normally modifies the environment of the **current CMD process**. A program or child `cmd.exe` spawned afterward can inherit a copy of the environment, while the parent CMD or already-running processes **do not automatically change**.

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

set "LESSON_SCOPE=child-can-see"
cmd /d /c set LESSON_SCOPE

endlocal
```

`cmd /d /c` creates a child CMD to run one command; `/d` disables the child CMD's AutoRun hooks, making the example more predictable. Here `set LESSON_SCOPE` is executed by **the child CMD** to read its own inherited environment, rather than letting the parent CMD expand `%LESSON_SCOPE%` before launching the child. Output typically takes the form `LESSON_SCOPE=child-can-see`.

Regardless of the layer, `set` is **not synonymous** with writing user/machine environment settings to the Registry, changing a running Windows service's environment, or editing an account's login configuration. This is an important distinction in automation.

## 8. Scope of `setlocal` and `endlocal`

Batch provides `setlocal` to create a local environment scope, which can simultaneously control command extensions and delayed expansion.

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion
set "LESSON_LEVEL=outer"

setlocal
set "LESSON_LEVEL=inner"
echo Inside: %LESSON_LEVEL%
endlocal

echo Outside: %LESSON_LEVEL%
endlocal
```

The example uses **two nested `setlocal` scopes**: the inner scope has `inner`, then `endlocal` restores `outer`, and finally the outer scope is restored as well. Thus it does not permanently overwrite `LESSON_LEVEL` in the CMD that called the batch. Safe practice is to open `setlocal` right at the start of a batch and explicitly manage the scope of each variable group.

Inside a batch file, `setlocal` blocks without explicit `endlocal` are normally restored when the batch exits. However, do not expect a batch file to "export" variables to a parent CMD if it uses `setlocal` without an explicit value-passing contract.

## 9. Inspecting Variables Without Accidentally Exposing Sensitive Data

`set NAME` in CMD lists environment variables whose names begin with `NAME`; it is not necessarily an exact-match query. Be careful because it can print passwords/tokens stored in the environment.

```cmd
REM Example only for a known lab variable prefix:
set LESSON_
```

To check the **existence** of a variable in batch:

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion
set "LESSON_FLAG=enabled"

if defined LESSON_FLAG (
    echo LESSON_FLAG is defined
) else (
    echo LESSON_FLAG is not defined
)

endlocal
```

`if defined` relies on command extensions; it does not require printing the value. To debug values containing `!`, `%`, tabs, CR/LF, or control characters, choose escaped data representations and restrict log access rather than dumping the entire environment.

## 10. When Is `%VAR%` Expanded?

In CMD, percent-expansion generally occurs when the command/interpreter **parses a command unit** before execution. For **a multi-command block in parentheses** `(...)`, CMD can read and expand variables for **the entire block** before running any line inside.

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

set "STATE=old"
(
    echo A: %STATE%
    set "STATE=new"
    echo B: %STATE%
)
echo C: %STATE%

endlocal
```

Expected:

```text
A: old
B: old
C: new
```

Key points:

- `set "STATE=new"` **actually executes**.
- `%STATE%` in `A` and `B` was already replaced with `old` when the block was parsed.
- Upon exiting the block, `echo C` belongs to the next parse unit and therefore sees the new value.

Do not conclude "CMD does not update variables inside parentheses": the issue is **when the reference is expanded**, not when the assignment runs.

## 11. Why Do Multiple `&` Operators on One Line Also Surprise Users?

CMD has `&`, `&&`, and `||` operators for chaining commands. Percent-expansion can be performed across **the entire chained command line** before its components execute.

```bat
@echo off
setlocal DisableDelayedExpansion

set "X=before"
set "X=after" & echo Same line: %X%
echo Next line: %X%

endlocal
```

If placed exactly like this in a batch file, the chained line can print `before` while the next line prints `after`. Contrast this with two commands on **two separate physical lines**.

Do not mechanically fix the issue by adding `CALL`. `CALL` can trigger **another round of variable expansion**, altering behavior with special characters and increasing injection risk. For values that must update inside a block, usually choose controlled *delayed expansion* or restructure so each step is parsed separately.

## 12. Delayed Expansion `!NAME!`: Solution When Values Change Inside a Block

CMD supports **delayed variable expansion** when enabled via `setlocal EnableDelayedExpansion` (in batch) or matching `cmd.exe` configuration:

```bat
@echo off
setlocal EnableExtensions EnableDelayedExpansion

set "STATE=old"
(
    echo Before: !STATE!
    set "STATE=new"
    echo After: !STATE!
)

endlocal
```

Expected: `Before: old`, `After: new`. With delayed expansion enabled, `!STATE!` is processed closer to **individual command execution time** compared to early `%STATE%` expansion across the whole block.

Comparison table:

| Syntax | Condition | Key behavior to remember |
|---|---|---|
| `%VAR%` | Standard CMD rule | Usually expanded when parsing the command/block |
| `!VAR!` | Delayed expansion enabled | Expanded when the command executes inside the parsed unit |
| `!VAR!` | Delayed expansion disabled | Usually kept as literal text with `!` characters |
| `%%F` | `FOR` loop variable in batch | Updated per iteration, unlike `%ENVVAR%` snapshots |

**Do not enable delayed expansion by default for every batch**: data containing literal exclamation marks `!` can be altered in certain processing paths; this is analyzed clearly below.

## 13. Distinguishing `%VAR%` and `!VAR!` in the Same Block

This snippet uses **both ways of referencing the same variable**:

```bat
@echo off
setlocal EnableExtensions EnableDelayedExpansion
set "STEP=first"

(
    echo Percent at parse: %STEP%
    echo Delayed before: !STEP!
    set "STEP=second"
    echo Percent again: %STEP%
    echo Delayed after: !STEP!
)

endlocal
```

The percent value in both parenthesized statements is `first`, while the final delayed statement sees `second`. This is useful in `IF`, `FOR`, and multi-line conditional blocks.

However, **do not replace every `%...%` with `!...!` thinking it solves everything**. Batch parameters like `%1`, `FOR` variables like `%%A`, string slicing/replacement syntax, and literal characters each have their own rules. Delayed expansion must be designed around **data sources** and when values are needed.

## 14. Enabling/Disabling Delayed Expansion Must Be Explicitly Scoped

In batch, use:

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion
REM Section processing text that must preserve literal !:
set "MESSAGE=Hello! World!"
echo %MESSAGE%

setlocal EnableDelayedExpansion
set "COUNT=0"
(
    set /a COUNT+=1 >nul
    echo COUNT=!COUNT!
)
endlocal

endlocal
```

`setlocal` can be **nested**. `endlocal` in the inner block restores the environment and delayed-expansion state that existed before opening that block. Thus a script can confine delayed expansion to the section that truly needs to read updated variables inside parentheses.

Keep in mind:

- `cmd /v:on` can enable delayed expansion for a matching `cmd.exe`; this is a **process launch option**, not PowerShell syntax.
- `setlocal EnableDelayedExpansion` only works in an appropriate batch context.
- When data carries literal `!`, nested parsing or replacements can lose/alter that character.
- For uncontrolled input with special characters, **do not try to "quote it until it works"**; use appropriate tools to read, store, and pass data byte-preservingly.

## 15. `FOR` Loops at the CMD Prompt: One Percent Sign

In **interactive** CMD, a single-letter `FOR` variable takes the form `%A`:

```cmd
for %A in (red blue green) do @echo %A
```

Under common settings, output is `red`, `blue`, and `green` in sequence. This is **not** environment variable `%A%`, nor batch parameter `%1`.

Two characteristics:

1. `FOR` assigns the loop variable's value per iteration.
2. At the **CMD prompt**, use a single `%` before the loop variable letter.

Do not paste that line verbatim into a `.bat`/`.cmd` file: inside a batch file, **the leading percent sign on a `FOR` variable must be doubled**.

## 16. `FOR` Loops in Batch Files: Two Percent Signs

Valid batch syntax:

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

for %%A in (red blue green) do echo %%A

endlocal
```

| Where code is entered | Loop variable | Example |
|---|---|---|
| Directly at CMD prompt | `%A` | `for %A in (x y) do @echo %A` |
| `.bat` or `.cmd` file | `%%A` | `for %%A in (x y) do echo %%A` |
| Environment variable | `%NAME%` | `echo %NAME%` |
| Delayed environment variable | `!NAME!` | `echo !NAME!` when delayed is on |

**Doubling applies only in the right context:** `%%A` is for `FOR` variables inside **batches**, not a rule to turn every `%PATH%` into `%%PATH%%`.

An uppercase loop variable `%%A` and a lowercase loop variable `%%a` should not be treated as interchangeable in scripts. Keep the declared loop-variable letter case consistent.

## 17. `FOR /L` and Environment Variables Updated Inside a Block

`FOR /L` iterates through a numeric sequence using `(start,step,end)` syntax with command extensions:

```bat
@echo off
setlocal EnableExtensions EnableDelayedExpansion
set "SEEN=none"

for /L %%N in (1,1,3) do (
    set "SEEN=%%N"
    echo FOR variable: %%N
    echo Updated env: !SEEN!
)

echo Final state: !SEEN!
endlocal
```

This prints 1, 2, 3 per iteration. `%%N` receives a fresh value from the `FOR` mechanism; `!SEEN!` reads the environment value just assigned on each pass.

If you replace `!SEEN!` with `%SEEN%` inside the block, you may only see `none` expanded before the entire block ran. This is why **distinguishing `FOR` variables from environment variables** is essential when debugging.

## 18. `FOR /F`: Percent Variables with Token/Line Data

`FOR /F` is commonly used to process text content, splitting lines/tokens via `tokens`, `delims`, `eol`, and `usebackq` options.

Example **without reading an external file**, using a literal string:

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

for /F "tokens=1,2 delims=," %%A in ("alpha,beta") do (
    echo First=%%A
    echo Second=%%B
)

endlocal
```

With `tokens=1,2`, CMD uses two consecutive `FOR` variables: `%%A` and `%%B`. Do not confuse them with `%A%`/`%B%`. Data containing commas inside quoted fields or full CSV with escaping **is not parsed accurately by `FOR /F` with `delims=,` alone**; it is not a standard CSV parser.

Points to remember:

- `FOR /F` skips blank lines and handles comment/`eol` characters per configuration; do not treat it as **lossless byte-by-byte** reading.
- Its token-splitting rules differ from UTF-8/CSV/JSON parsers.
- When the source is a single-quoted command in `FOR /F`, CMD can spawn a command subprocess; control the command source, quoting, and input.
- Do not feed secrets or strings containing `!` into a delayed-expansion block without checking for possible alteration.

## 19. `%%~F`: Stripping Outer Quotes from a `FOR` Variable

A `~` after `%%` and before the `FOR` variable letter can **strip outer quotes** from the `FOR` variable's value per modifier syntax.

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

for %%F in ("sample report.txt") do (
    echo Original FOR token: %%F
    echo Without enclosing quotes: %%~F
)

endlocal
```

`%%F` may carry quotes depending on how the element was written in the list, while `%%~F` removes outer quotes. That is **not** an escape or security sanitizer: a path value can still contain characters requiring quotes when passed to other commands.

For instance, when used as a file path, you should typically write `"%%~fF"` when passing it to a path parameter expecting a literal string. However, **never automatically execute read/delete/write commands** on paths generated from an uncontrolled `FOR` list.

## 20. `%%~fF`, `%%~dpF`, `%%~nxF` in `FOR`

When appropriate command extensions are enabled, `FOR` modifiers can produce path components:

| Batch syntax | Typical meaning |
|---|---|
| `%%~F` | Strip outer quotes from `FOR` variable value |
| `%%~fF` | Expand to full path |
| `%%~dF` | Drive letter of path |
| `%%~pF` | Path portion using Windows separators |
| `%%~nF` | Filename without extension |
| `%%~xF` | File extension |
| `%%~dpF` | Drive and path |
| `%%~nxF` | Name and extension |
| `%%~zF` | File size, depending on file existence |
| `%%~tF` | Modification time, depending on file and locale settings |

Illustration with a **hypothetical filename**, without reading or deleting any file:

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

for %%F in ("example.txt") do (
    echo Full=%%~fF
    echo NameExt=%%~nxF
    echo Parent=%%~dpF
)

endlocal
```

Do not use `%%~fF` as proof that the file exists or that the path is accessible; it is **syntactic path interpretation**. Separate checks are required when a task actually accesses the file.

## 21. Batch Parameter Variables `%0` Through `%9`

When CMD runs a `.bat`/`.cmd` file, the following tokens have specific meanings:

| Syntax | Meaning |
|---|---|
| `%0` | How the batch file is being invoked, may contain path/quotes |
| `%1` | First positional argument |
| `%2` | Second positional argument |
| `%3` ... `%9` | Subsequent arguments |
| `%*` | List of passed arguments, per batch syntax |
| `SHIFT` | Shifts positional parameters to access further ones, per CMD limits |

Example hypothetical file `inspect-args.cmd`:

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

echo Batch name: %0
echo First argument: [%1]
echo Second argument: [%2]

endlocal
```

With the call:

```cmd
inspect-args.cmd alpha "beta gamma"
```

`%1` is normally `alpha` and `%2` may retain the **outer quote pair**. When using them as paths/labels, know when to strip quotes, when to keep them, and never paste raw arguments directly into a command line with metacharacters.

`%0`–`%9` are parameters of a **batch invocation**; they do not have the same meaning at an ordinary command prompt not running a batch file.

## 22. `%*`: All Arguments, Not a Typed `argv` Array

`%*` represents the argument list received by the batch, often used when writing wrappers.

```bat
@echo off
REM Illustrative only; do not blindly invoke an external program:
REM trusted-tool.exe %*
```

Do not treat `%*` as an **array of individual arguments with preserved boundaries and escaping** like a PowerShell array or an API `argv` vector. With inputs containing quotes, spaces, CMD control characters, and nested `cmd /c`, forwarding `%*` can break boundaries or create re-parsing risks.

**Specifically:** `SHIFT` does not automatically update `%*` into "all remaining arguments" across all contexts. For wrappers handling untrusted inputs, switch to APIs supporting explicit argument vectors or strictly define the target tool's argument contract.

## 23. `SHIFT`: Accessing Arguments Beyond `%9`

Batches can use `SHIFT` to shift the positional-argument mapping. **Illustrative** pattern processing bounded arguments without calling external tools:

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

:next
if "%~1"=="" goto done
echo Argument: [%~1]
shift
goto next

:done
endlocal
```

This snippet suits **controlled lab arguments**. If an argument is an empty string `""`, testing `"%~1"==""` can treat it as the end, losing the empty argument; this is **not a general-purpose argv parser**. With data containing quotes/metacharacters, comparison and echo statements also need a different design.

When needing exact `argv` shapes or handling large argument counts, prefer APIs/programming languages with structured argument arrays instead of simple `SHIFT` loops.

## 24. Modifier `%~1` Strips Outer Quotes from an Argument

`%1` is the first argument as stored by CMD, while `%~1` removes **outer quotes** (if present):

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

echo Raw first argument: [%1]
echo Unquoted first: [%~1]

endlocal
```

If the batch is called with a quoted argument containing spaces, `%1` may include those `"` marks; `%~1` retrieves the inner text. However, **do not pass unquoted `%~1`** directly as a file path parameter:

```bat
REM NOT recommended when path contains spaces:
REM type %~1

REM Clearer pattern for valid/controlled paths:
REM type "%~1"
```

Even the quoted pattern is **not an unconditionally safe mechanism** against untrusted raw arguments containing quotes, command separators, or special characters. CMD has multiple parsing passes and can undergo an extra pass if `CALL` is used.

## 25. `%~dp0`: Directory Path Containing the Batch File

A very common modifier:

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

echo Script directory: %~dp0
echo Script full path: %~f0
echo Script file name: %~nx0

endlocal
```

`%~dp0` typically produces **drive + path** to the invoked batch file's location, usually ending in `\`. It **differs from `%CD%`**, which is the process's current working directory. If a user runs the batch from another directory, `%CD%` and `%~dp0` can differ.

Pattern for referencing a resource next to the batch file, illustrative only, without changing the working directory:

```bat
REM Config file if located beside the script:
REM set "CONFIG=%~dp0config.ini"
REM if exist "%CONFIG%" echo Config file exists.
```

When needing to change the working directory to the script's directory, you can use `pushd "%~dp0"` and `popd` in a workflow that **restores even on error**, rather than running `cd` and leaving the caller in a different directory without notice.

## 26. Batch Parameter Modifiers `%~f1`, `%~nx1`

The `~` modifier also applies to batch parameters:

| Reference | Common meaning |
|---|---|
| `%~1` | Strip outer quotes from `%1` |
| `%~f1` | Interpret as full path |
| `%~d1` | Drive component |
| `%~p1` | Path component |
| `%~n1` | Filename without extension |
| `%~x1` | Extension |
| `%~dp1` | Drive and path |
| `%~nx1` | Filename and extension |
| `%~z1` | File size if metadata is available |
| `%~t1` | Modification time, depending on file/locale |

**Print-only** batch example, without opening/deleting files:

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

echo Original: [%1]
echo Unquoted: [%~1]
echo FullPath: [%~f1]
echo NameExt: [%~nx1]

endlocal
```

`%~f1` does not prove the file exists, is accessible, or is authorized for deletion by the script. Modifiers depend on command extensions and how CMD interprets paths.

## 27. `%~$PATH:1` Searches for a File Along `PATH`

A less common modifier for positional arguments:

```bat
REM Illustrative; do not execute an unverified file:
REM echo Resolved file through PATH: %~$PATH:1
```

`%~$PATH:1` can search for the filename given in argument `%1` across directories in the `PATH` variable and expand to the full path of the matching file. If no match exists, the result can be empty.

This is **not a safe executable-selection mechanism**: if `PATH` contains an untrusted directory before standard directories, a file of the same name can be found first. For critical programs, use verified executable paths and control directory permissions.

## 28. String Slicing with `%VAR:~start,length%`

CMD supports expanding a **slice** of an environment variable:

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

set "WORD=abcdefghij"
echo First three: %WORD:~0,3%
echo From index 2 length 4: %WORD:~2,4%
echo Last three: %WORD:~-3%

endlocal
```

Output: `abc`, `cdef`, and `hij`. Offsets are 0-based; negative offsets normally count from the end of the string. CMD also has variants with negative lengths, though limits and behavior on shorter-than-expected values must be checked.

**This is text manipulation per CMD semantics**, without guaranteeing accurate splitting of Unicode grapheme clusters, composite emoji, or display cells. For internationalized text, use Unicode-aware tools when character-unit preservation is required.

## 29. Replacing Part of a Value with `%VAR:old=new%`

CMD supports literal substring replacement expansion:

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

set "TEXT=red-blue-red"
echo Original: %TEXT%
echo Replaced: %TEXT:red=green%
echo Removed dash: %TEXT:-=%

endlocal
```

This prints `red-blue-red`, `green-blue-green`, and `redbluered`. `old` is replaced with `new` per CMD rules, not regex or a CSV/JSON parser. To **delete a substring**, use `:old=`.

Inside a parenthesized block, `%TEXT:old=new%` is still subject to **early percent expansion** like `%TEXT%`. With delayed expansion enabled, you can use `!TEXT:old=new!` when needing to see the value assigned inside that block.

## 30. String Slicing/Replacement with Delayed Expansion Enabled

```bat
@echo off
setlocal EnableExtensions EnableDelayedExpansion

set "LABEL=alpha_beta"
(
    set "LABEL=gamma_delta"
    echo Current: !LABEL!
    echo Prefix: !LABEL:~0,5!
    echo No underscore: !LABEL:_=-!
)

endlocal
```

Expected: `gamma_delta`, `gamma`, and `gamma-delta`. The `!` delimiters around the delayed reference cause the value to be expanded closer to command execution inside the block.

Do not treat `!TEXT:...!` as an automatically safe solution for all inputs. Literal exclamation marks can be affected in other processing paths, especially with `FOR /F` and uncontrolled data.

## 31. Printing a Literal Percent Sign in Batch Files

In `.bat`/`.cmd` files, a `%` appearing **as a literal data character directly in source** is typically written as `%%`:

```bat
@echo off
setlocal DisableDelayedExpansion

echo Progress: 75%%
set "RATE=75%%"
echo RATE=%RATE%

endlocal
```

Expected:

```text
Progress: 75%
RATE=75%
```

At an interactive CMD prompt, literal percent syntax can differ; **do not copy `%%` doubling verbatim from batch to prompt**. Especially with `FOR`, one percent sign at the prompt and two in a batch file are distinct rules.

Doubled percent is a technique for **batch source code** when read by the parser, not a method to escape arbitrary data already stored in an environment variable. Across multiple layers of `CALL` or `cmd /c`, escaping requirements can change further.

## 32. Multiple Meanings of `%` When Invoking Executables

A single batch line can simultaneously contain:

- `%NAME%` — environment expansion.
- `%1`, `%2`, or `%*` — batch arguments.
- `%%F` — `FOR` variable in batch.
- `%%` — literal percent representation in certain batch positions.
- `%` signs that the **target executable** processes on its own inside data/URLs/format strings.

```bat
@echo off
setlocal DisableDelayedExpansion
echo URL-like text: https://example.invalid/percent%%20space
endlocal
```

This only illustrates a literal percent byte in batch-printed text, **not a URL encoder**.

If the command passes through `cmd /c` or another command processor, the text may be parsed **an extra time**. Do not build "command text" from untrusted data hoping `%%` or quoting at the initial layer will preserve boundaries.

## 33. Caret `^` Is CMD's Escape Character, Context-Dependently

CMD commonly uses the caret `^` to escape metacharacters or continue lines:

```bat
@echo off
setlocal DisableDelayedExpansion

echo One ^& Two
echo Word ^| Word
echo Literal greater-than: ^>

endlocal
```

Unquoted `&`, `|`, and `>` can act as command chaining, pipelines, or redirection. `^` in the examples above prints them as text in their respective contexts.

However:

- Carets behave differently inside double quotes or strings re-parsed via `CALL`.
- In batches with `(...)`, `(` and `)` have structural block roles.
- A command passing through `cmd /c` can undergo **a new parsing round**.
- There is no single rule of "add one caret" that applies across all nesting levels.

**Do not assemble ad-hoc escaping to handle untrusted data.** It is better to use APIs accepting structured paths/arguments or pass data via files/stdin instead of executing text through an interpreter.

## 34. Paths with Spaces: Consider Both Quoting and Expansion Timing

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

set "SAMPLE_DIR=C:\Program Files\Example"
echo Configured directory: "%SAMPLE_DIR%"

endlocal
```

This example **displays a hypothetical path only**; the directory does not need to exist. In real commands like `if exist`, `type`, `copy`, or executable invocations, quotes are usually needed to keep path segments with spaces as one argument.

**However, quotes do not replace validation:**

- A value containing an uncontrolled `"` can still break quote boundaries.
- Inside a block, `%SAMPLE_DIR%` may be the old value expanded earlier.
- `%~1` stripping outer quotes does **not** automatically make a path safe.
- If the value is concatenated into text for a child shell, special characters may be interpreted by the next parser.
- A syntactically valid path is not guaranteed to lie inside an allowed directory or have access permissions.

With untrusted input sources, verify allowlists/target scopes and avoid executing dynamic command text.

## 35. Dynamic Variables `%CD%`, `%DATE%`, `%TIME%`, and `%RANDOM%`

With command extensions, CMD exposes several "dynamic" values through names shaped like environment variables:

| Reference | Typical meaning | Limitations |
|---|---|---|
| `%CD%` | Current working directory | Not the batch directory `%~dp0` |
| `%DATE%` | Date in locale format | Not a fixed ISO-8601 format |
| `%TIME%` | Time in CMD format | Not for standard portable timestamps |
| `%RANDOM%` | Utility pseudo-random number | Not for secrets, tokens, or security nonces |
| `%CMDEXTVERSION%` | Command extensions version value | Not equivalent to Windows OS version |
| `%CMDCMDLINE%` | Command line that started the CMD process | May contain sensitive information |
| `%ERRORLEVEL%` | Most recent command status, when unshadowed | Can be stale inside blocks |

These values can be provided **dynamically** by CMD when no real environment variable of the same name exists. If someone runs `set "ERRORLEVEL=foo"` or `set "CD=..."`, that environment variable can **shadow** the corresponding pseudo-variable.

Do not use these special names for application variables. Avoid printing `%CMDCMDLINE%` or the entire environment into CI logs because contents may expose sensitive paths or credentials.

## 36. Windows Path Variables Are Process Data

Common environment variables:

- `%TEMP%` or `%TMP%`: location for temporary files per environment.
- `%USERPROFILE%`: Windows user profile directory.
- `%APPDATA%`: roaming configuration data.
- `%LOCALAPPDATA%`: local application data.
- `%PATH%`: directory list for command lookup.

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

echo User profile: [%USERPROFILE%]
echo Temp location: [%TEMP%]

endlocal
```

These can differ across Windows service accounts, CI runners, user sessions, and containers. Do not hardcode `C:\Users\Someone` or assume every process shares the same `%TEMP%`.

Use a path value for deletion only after verifying exact scope, owner, and target. **Never run recursive deletion** against `%TEMP%` or a path coming from an uncontrolled variable.

## 37. `ERRORLEVEL`: Command Status and Early Expansion

CMD maintains the most recent command status, checkable via `if errorlevel` or `%ERRORLEVEL%` when the pseudo-variable is unshadowed.

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

cmd /d /c exit /b 7
set "RC=%ERRORLEVEL%"
echo Exit code from child CMD: %RC%

endlocal
```

`cmd /d /c exit /b 7` simply launches a child CMD and exits with code 7; it edits no files. `RC` is captured **in the very next command**. Inside a parenthesized block, however, writing `%ERRORLEVEL%` repeatedly can expand references **before the failing command executes**.

Note that `%ERRORLEVEL%` is not a completely independent "real environment variable"; setting an actual variable named `ERRORLEVEL` can shadow the internal value. Do not try to reset exit codes with `set "ERRORLEVEL=0"`.

## 38. `IF ERRORLEVEL n` Checks a Threshold, Not Exact Equality

CMD has an internal check syntax:

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

cmd /d /c exit /b 7

if errorlevel 1 (
    echo Child command reported a nonzero status of at least 1.
)

endlocal
```

`if errorlevel 1` is normally true when error level is **greater than or equal to 1**, not "equal to exactly 1". Thus when writing branches checking multiple codes, you must understand ordering and threshold semantics.

A nonzero exit code can mean different things—"not found", "retry", "permission denied"—depending on the executable's contract. Do not treat every code as the same generic error; check the tool's error codes before deciding how to handle them.

These examples **run no external executable other than CMD**, making them safe for understanding status checks, though they still temporarily change the child session's error code.

## 39. `%ERRORLEVEL%` in Parentheses vs. `!ERRORLEVEL!` with Delayed Expansion

```bat
@echo off
setlocal EnableExtensions EnableDelayedExpansion

(
    cmd /d /c exit /b 7
    echo Parse-time status snapshot: %ERRORLEVEL%
    echo Delayed status: !ERRORLEVEL!
)

endlocal
```

Here `%ERRORLEVEL%` is expanded when CMD parses the block, **before** the child command runs. `!ERRORLEVEL!` can pick up the status after the child completes. The parse-time value depends on whatever ran before the block and the current environment state; **do not hardcode an expectation that it is always 0**.

Another option is using `if errorlevel N` at the exact check point, or moving execution/capture outside the block so the command parser does not pre-read the whole block.

Do not insert a logging command that can alter internal errorlevel before capturing the code you need. For many tools, use a dedicated result variable like `RC` and define nonzero conditions clearly.

## 40. `CALL` Can Trigger an Extra Round of Percent Expansion

`CALL` invokes a batch/subroutine or command per CMD semantics. Some older patterns used it to force **re-expanding** a value after initial parsing.

```bat
REM Analysis of legacy design only; DO NOT execute dynamic data:
REM call echo %%MY_VALUE%%
```

If done with untrusted data, the second parsing pass can cause `%` signs or metacharacters to change meaning, turning the syntax into command injection.

**Do not use `CALL` as the default fix for "percent did not update".** Use delayed expansion within controlled data sections, or split commands into separately parsed command units. Especially when wrapping external tools, strictly control argument boundaries and quoting.

## 41. Dynamically Composed Variable Names Do Not Auto-Dereference a Second Time

Suppose:

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

set "PREFIX=PROJECT"
set "PROJECT_MODE=testing"
set "KEY=%PREFIX%_MODE"
echo Key text: %KEY%

endlocal
```

`KEY` holds the string `PROJECT_MODE`. `echo %KEY%` only prints that name; it does not automatically become `testing`. CMD does not repeatedly perform infinite percent-expansion to dereference a variable with a **composed name**.

Legacy batches often used `CALL` for an extra expansion pass, which is error-prone/exploitable with untrusted inputs. If dynamic key-to-value mapping is needed, validate against an explicit allowlist of keys and branch, or move to a runtime with proper dictionaries/hashtables.

## 42. Literal Exclamation Marks and Delayed Expansion

Data containing `!` can be lost/altered when passing through the delayed-expansion phase if placed in a statement where the parser interprets `!name!` or standalone `!`.

A short pattern to **preserve literal `!` in a variable assigned while delayed expansion is off**, then read only via delayed expansion:

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

set "MESSAGE=Hello! World!"
setlocal EnableDelayedExpansion
echo(!MESSAGE!
endlocal

endlocal
```

In this form, `!` resides inside **an existing variable's value** and is inserted by one delayed expansion; CMD does not re-parse the just-inserted text as fresh code in the same step. That **does not prove** all `FOR /F` operations on data containing `!` are safe.

Practical rule: **keep delayed expansion off when reading/preserving untrusted data**, enabling it only in scopes that update variables inside blocks, with awareness of when variables/`FOR` tokens expand. For arbitrary bytes, switch to tools with proper text/byte APIs.

## 43. `%` Is Also the Modulo Operator in `SET /A`

CMD's `set /a` performs arithmetic. The modulo operator in **arithmetic expressions** also uses `%`, colliding with variable-expansion syntax.

Example for **batch files**:

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

set /a "TOTAL=10+5" >nul
set /a "REM_VALUE=10 %% 3" >nul
echo TOTAL=%TOTAL%
echo REMAINDER=%REM_VALUE%

endlocal
```

In batch, `%%` represents one literal percent sign for the `set /a` expression. Expected: `TOTAL=15` and `REMAINDER=1`.

At the CMD prompt, someone typing an arithmetic expression may use a single `%` in interactive context; do not mechanically copy doubled `%%` from batch files. **Keep them distinct:** the modulo operator is evaluated by `set /a` **after** CMD processes command-line percent syntax.

## 44. `SET /P` Reads Input: Data Does Not Become Safe Code

`set /p` can read a line entered by the user from stdin into a CMD environment variable.

```bat
REM DO NOT run this demo automatically: it waits for user input.
REM set /p "USER_INPUT=Enter value: "
```

When a script later runs `echo %USER_INPUT%` or concatenates the variable into `cmd /c`/`CALL`, strings containing `&`, `|`, `>`, `"`, `%`, and special characters can produce unintended effects across parsing passes.

**Trust boundary:** storing input in a variable is **not** input validation and does not make interpolation into command source safe. When reading external data without strict character constraints, use tools processing data via explicit APIs (PowerShell/.NET or trusted native apps) instead of string concatenation in CMD.

Do not overuse `SET /P` in CI because it can hang jobs waiting on stdin. In automation, pass configuration through controlled environment variables/flags/schema-validated config files.

## 45. `ENDLOCAL & SET`: Exporting Values Depends on Parse Order

A traditional CMD pattern takes advantage of parse-time expansion on **one line**:

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

setlocal
set "RESULT=42"
endlocal & set "LESSON_RESULT=%RESULT%"

echo Visible in outer scope: %LESSON_RESULT%

endlocal
```

When CMD parses the `endlocal & set ...` line, `%RESULT%` is replaced with `42` **before** `endlocal` restores the environment, and then `set` assigns it in the outer scope. The example uses a fixed number so it is easy to follow and injects no special characters.

**Do not apply this pattern blindly to arbitrary strings**: quotes, percents, newlines, carets, or metacharacters can produce an unintended command. A function/script returning arbitrary data should pass it via structured stdout/files or a runtime managing objects/arguments, rather than forcing everything through one CMD line.

## 46. `PATH` in CMD and Avoiding Lookup Bugs

`%PATH%` holds Windows' executable search directory list per environment and Windows rules; the typical separator is `;`. `PATHEXT` can also determine which extensions are tried when calling an extensionless command.

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

REM Read-only inspection; do not edit machine PATH.
echo PATH is defined: 
if defined PATH echo yes
if not defined PATH echo no

REM Command location can be inspected separately:
where.exe cmd.exe

endlocal
```

`where.exe` searches executables/paths per that utility's rules; it does not reflect all resolution forms (batch builtins, PowerShell functions...). Do not infer from a single result that a command name is not shadowed by an earlier script or directory.

**Never place a directory writable by untrusted users at the front of `PATH` for a privileged process.** If modifying `PATH` for just one batch, use `setlocal` and verify that directory; do not modify User/Machine `PATH` to patch a job-specific issue.

## 47. CMD and PowerShell Read Environment Variables with Different Parsers

These are corresponding examples **for each interpreter**:

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion
set "LESSON_VALUE=hello"
echo CMD sees: %LESSON_VALUE%
endlocal
```

```powershell
$previousValue = [Environment]::GetEnvironmentVariable('LESSON_VALUE', 'Process')
try {
    $env:LESSON_VALUE = 'hello'
    Write-Output "PowerShell sees: $env:LESSON_VALUE"
}
finally {
    [Environment]::SetEnvironmentVariable('LESSON_VALUE', $previousValue, 'Process')
}
```

`%LESSON_VALUE%` is CMD expansion; `$env:LESSON_VALUE` is PowerShell environment-provider syntax. If PowerShell invokes `cmd.exe`, the child process can inherit the environment, while **the child CMD** is what parses `%NAME%` in the command source it receives.

If a PowerShell script runs a batch file, do not construct `cmd /c "..."` with raw user input. Specify explicit executable paths/arguments, inspect parse boundaries, and use structured-input tools when needed.

## 48. Two Layers of `cmd /c`: Another Percent Expansion Pass Can Occur

When a batch file spawns a child CMD via `cmd /c`, you can encounter:

1. Parent CMD parses the executing command line.
2. Parent CMD expands `%VAR%` or batch parameters in its scope.
3. Child CMD receives command text and parses it again using CMD syntax.
4. Native executable (if any) receives the command line and splits arguments itself.

```bat
REM Structural illustration; do not execute commands built from data:
REM cmd /d /c "echo some text"
```

A variable containing `%` or `^` may require different escaping policies when crossing multiple parsers. **Do not repeatedly wrap in `CALL`/`cmd /c` to fix initial expansion issues**; doing so masks the root cause and can turn data into commands.

If a job only needs to run a native executable, invoke that executable directly with validated arguments instead of building text for an extra child CMD.

## 49. Percent Syntax Is Not Universal Interpolation Across All Windows Apps

Places outside CMD (Windows shortcuts, environment management UIs, service configs, other tools) also represent variables with `%` signs. However:

- Their parser may only **expand environment values once**, without `FOR` or `SHIFT`.
- An XML/JSON configuration does not execute CMD's `%VAR:~0,3%` syntax.
- A path entered in an app's GUI may be interpreted by the app itself, not `cmd.exe`.
- PowerShell does not replace `%NAME%` in its source using CMD rules.

**To know whether a variable will expand, identify the exact program reading and parsing the string.** Surface-level syntax similarity does not create a shared semantic contract.

## 50. Encoding, Code Pages, and Environment Variable Length Limits

Traditional CMD is affected by code pages, console environments, encoding conversions between internal commands and native executables, and Unicode limitations of legacy tools. However, **changing code pages does not alter `%VAR%` parsing rules**.

Points to note:

- `chcp` adjusts the console code page under appropriate conditions; it is not a universal fix for preserving all Unicode characters.
- String slicing via `%VAR:~start,length%` is not equivalent to grapheme-aware Unicode substrings.
- Printing a value to the console may differ in bytes from what a downstream tool or file receives.
- Many CMD scripts face command-line/command-expansion length limits; do not treat environment variables as storage for binary data or unbounded text.
- Never store secrets in the environment and log `set` or `cmd /c set` for debugging.

JSON/CSV data or multilingual text should be processed by tools with well-defined encodings/schemas; avoid byte/character slicing in batch when precision is required.

## 51. Practice A — Create, Read, and Restore Environment Variables

Save the following in a `lab-vars.cmd` file in a directory you manage. This exercise does not edit the Registry, `PATH`, or OS configuration files:

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

set "LESSON_COLOR=blue"
echo Color first: [%LESSON_COLOR%]

set "LESSON_COLOR=green"
echo Color later: [%LESSON_COLOR%]

if defined LESSON_COLOR echo Variable exists

set "LESSON_COLOR="
if not defined LESSON_COLOR echo Variable removed

endlocal
```

**Expected:** `blue`, `green`, notice that the variable exists, then that it has been removed **within the lab scope**. When the batch finishes, the calling CMD's environment does not retain changes inside `setlocal`.

Question: if you remove `setlocal`/`endlocal` and run the file via `CALL` in a session, how will variable changes affect that session?

## 52. Practice B — Predicting Parse-Time Expansion

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

set "STAGE=A"
(
    echo First: %STAGE%
    set "STAGE=B"
    echo Second: %STAGE%
)
echo Outside: %STAGE%

endlocal
```

Write down your prediction **before running**.

| Line | Expected value |
|---|---|
| `First` | `A` |
| `Second` | `A` |
| `Outside` | `B` |

**Explanation:** both references inside the block expanded from the same value when CMD parsed the whole block. `Outside` sits in the next command unit. This is not caused by `set` failing.

## 53. Practice C — Fixing the Issue with Scoped Delayed Expansion

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion
set "STAGE=A"

setlocal EnableDelayedExpansion
(
    echo Before: !STAGE!
    set "STAGE=B"
    echo After: !STAGE!
)
endlocal

echo Outer state: %STAGE%
endlocal
```

**Expected:** `Before: A`, `After: B`, `Outer state: A`. `endlocal` of the delayed scope restored the outer scope's original variable.

Task: explain why `Outer state` is `A` rather than `B` after `endlocal`. `!STAGE!` works only when delayed expansion is enabled; avoid making a habit of enabling delayed expansion globally and losing literal `!` in inputs.

## 54. Practice D — `FOR` at the Prompt vs. in a Batch File

At the **direct CMD prompt**, try:

```cmd
for %F in (one two three) do @echo %F
```

In a **`.cmd` file**, use:

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

for %%F in (one two three) do (
    echo Item=%%F
)

endlocal
```

Both snippets iterate over three words. The difference is **one `%` at the prompt** and **two `%%` in batch source**. Intentionally change `%%F` to `%F` **in the lab file only** to observe the parser error, then restore the valid syntax.

## 55. Practice E — `FOR` Modifiers with a Hypothetical Filename

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

for %%F in ("annual report.txt") do (
    echo Raw=%%F
    echo Stripped=%%~F
    echo FullPath=%%~fF
    echo Name=%%~nF
    echo Extension=%%~xF
)

endlocal
```

The exercise neither creates nor reads `annual report.txt`. It simply shows CMD interpreting **a hypothetical filename** with modifiers. `%%~fF` can produce an absolute path even if the file does not actually exist.

Question: can you infer a file is authorized to delete just because the modifier returns a full path? **No**; existence, location, permissions, and ownership checks are separate steps.

## 56. Practice F — Substring, Replacement, and Percent Literal

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

set "VALUE=alpha-beta-alpha"
echo First five: %VALUE:~0,5%
echo Last five: %VALUE:~-5%
echo Upper word: %VALUE:alpha=ALPHA%
echo Without dash: %VALUE:-=%

echo Done: 100%%

endlocal
```

**Expected:** `alpha`, `alpha`, `ALPHA-beta-ALPHA`, `alphabetaalpha`, then `Done: 100%`.

Exercise: add `set "VALUE=other"` before an echo statement inside `(...)`; predict the difference between `%VALUE:~0,3%` and `!VALUE:~0,3!` when delayed expansion is enabled.

## 57. Practice G — Distinguishing `%ERRORLEVEL%` and `IF ERRORLEVEL`

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

cmd /d /c exit /b 7
set "RC=%ERRORLEVEL%"

echo Captured code: %RC%
cmd /d /c exit /b 7
if errorlevel 1 echo Current status is at least 1.

endlocal
```

Expected: `RC` receives 7 from the **first** child CMD command; the second child CMD also returns 7 to test `if errorlevel 1` **right after it**. Both checks are shown separately because **intermediate commands can alter internal errorlevel**. Use the captured `RC` when you need to preserve the code from the first invocation.

Try moving `cmd /d /c exit /b 7` inside a `(...)` block and comparing `%ERRORLEVEL%` with `!ERRORLEVEL!` after enabling delayed expansion. Do not use `set "ERRORLEVEL=..."` to simulate exit codes, because that only creates/shadows a variable.

## 58. Practice H — Testing a Variable Containing `!`

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

set "LESSON_TEXT=Hello! World!"
echo Literal without delayed: [%LESSON_TEXT%]

setlocal EnableDelayedExpansion
echo Via delayed lookup: [!LESSON_TEXT!]
endlocal

endlocal
```

Expected: `!` is preserved in the string assigned while delayed expansion is off. This helps distinguish **an existing value inside a variable** from **a literal token containing `!` processed by the parser during delayed expansion**.

**Limitation:** do not conclude from one successful example that every `FOR /F` input line containing `!` stays intact when delayed expansion is enabled.

## 59. Practice I — Observing the Child Environment

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

set "LESSON_CHILD_VAR=visible"
cmd /d /c set LESSON_CHILD_VAR

endlocal
```

Expected: the child CMD prints one line `LESSON_CHILD_VAR=visible` because the variable is inherited from the parent process. Importantly, `set LESSON_CHILD_VAR` executes **inside the child CMD**; it is not an `echo %LESSON_CHILD_VAR%` expanded in the parent CMD before launching the child.

Explanation: after `endlocal`, the batch variable is restored, and the child CMD has already terminated. The parent process **does not have its environment updated backward by the child**.

## 60. Troubleshooting Matrix for Variable References in CMD

| Symptom | Common cause | Resolution |
|---|---|---|
| `%NAME%` prints old value inside `(...)` | Percent expansion occurs before the block runs | Use delayed `!NAME!` appropriately or split command units |
| `!NAME!` prints literal exclamation marks | Delayed expansion is off | Check `setlocal EnableDelayedExpansion` in batch |
| `!` in text gets lost/corrupted | Delayed parsing encountered literal `!` on data path | Disable delayed when receiving data; avoid risky tokens |
| `%%A` fails at prompt | Batch `FOR` syntax used in interactive CMD | Use `%A` at prompt |
| `%A` fails inside `.cmd` file | Missing one `%` on `FOR` variable | Use `%%A` |
| `%A%` does not update with `FOR` | Confused environment variable with `FOR` variable | Use `%%A` in batch |
| `%1` is empty | Batch is missing positional argument | Check invocation and contract |
| `%~1` strips quotes | Modifier strips outer quotes by design | Use only when needed; re-quote controlled paths |
| `%*` passes arguments with broken boundaries | CMD does not keep a typed argv array in scripts | Avoid blind wrappers; test parser |
| `%~dp0` differs from `%CD%` | Script directory differs from working directory | Choose per actual intent |
| `%VAR:~0,3%` returns stale value | Early expansion in block | Use `!VAR:~0,3!` when appropriate |
| `%VAR:old=new%` doesn't act like regex | It is literal text replacement, not regex | Use an appropriate data parser |
| `echo %EMPTY%` prints ECHO status | Command has no text left | Use `if defined` or print prefix/suffix |
| `echo 75%` differs between prompt and batch | Literal percent in batch source | Use `75%%` in batch |
| `SET /A` fails with modulo | `%` is parsed by CMD at batch layer | Use `%%` to represent operator in batch files |
| `&`/`\|` alters command count | Metacharacter processed by parser | Do not build command text from untrusted input |
| String with spaces gets split | Path/argument not quoted properly | Quote valid paths, verify boundaries |
| `CALL` unexpectedly alters contents | Triggers an extra expansion/parse pass | Avoid double expansion on untrusted values |
| Child CMD doesn't see variable | Variable not in environment or child spawned before set | Set before creating child; inspect from child |
| Parent CMD doesn't see variable set by child | Environment is a per-process snapshot | Pass output/file instead of trying backward update |
| `%ERRORLEVEL%` mismatches last command | Early expansion, intervening command, or name shadow | Capture immediately or use `if errorlevel` at right point |
| `if errorlevel 1` matches code 7 | Condition checks `>= 1`, not `==1` | Read threshold semantics properly |
| `%DATE%` is not ISO formatted | Dynamic variable follows locale/OS config | Use datetime API with explicit formatting |
| `%RANDOM%` looks "random" | Utility PRNG, not cryptographic | Never use as a secret |
| `PATH` lookup finds wrong executable | `PATH` entry can shadow tool | Verify full path and permissions |
| Script works at prompt but fails in CI | Different CMD invocation, environment, working dir | Print allowed metadata; do not log secrets |
| Script with Vietnamese accents corrupts text | Code page, encoding, console/native conversion | Verify encoding; use Unicode-aware tools |
| `FOR /F` splits CSV incorrectly | Tokenizer is not a CSV parser | Use a standard CSV parser |
| `%` passing through `cmd /c` breaks | Extra CMD parser layer involved | Remove nested parser or standardize protocol |
| `%NAME%` doesn't work in PowerShell | Two shells use different env syntax | Use `$env:NAME` in PowerShell |

**Short workflow:** identify whether you are in **CMD prompt, batch, PowerShell, or a child shell** → identify whether the token is **environment, batch argument, or `FOR` variable** → determine **block/line parse timing** → check delayed expansion → inspect special data and nested parsers → then evaluate actual error codes and environment.

## 61. Checklist for Safe Percent References in Batches

1. **Open `setlocal` at the top of the batch** if you do not want to alter the caller process's environment.
2. **Explicitly declare command extensions/delayed expansion** for script sections depending on those features.
3. **Use `set "NAME=value"`** to avoid accidental trailing spaces in values.
4. **Do not use special names** like `CD`, `ERRORLEVEL`, `DATE`, or `RANDOM` for application data.
5. **Distinguish `%NAME%` from `%1` and `%%A`**, and do not swap syntax mechanically between prompt and batch.
6. **Know when expansion happens**: `(...)` blocks can expand `%NAME%` before `set` runs.
7. **Use `!NAME!` deliberately** when fresh values inside a block are needed; do not enable globally if data contains `!`.
8. **Do not write literal `%` in batch files with an arbitrary single `%`**; use the doubled-percent rule in the right context.
9. **Keep argument types separate**: CMD has `%*`, not a typed `argv` array like many other runtimes.
10. **When using `FOR /F`, remember it is a tokenizer**, not a full CSV/JSON/byte parser.
11. **Check `FOR` variable letter and case**, keeping `%%A` and `%%a` consistent.
12. **Use `%~dp0` for batch directory and `%CD%` for working directory**; do not equate them.
13. **Quote controlled paths**, especially those with spaces; do not treat quotes as a sanitizer.
14. **Do not treat `%~f1` as proof the file exists** or that you have permission to delete it.
15. **Do not use `CALL` just to force re-expansion of user data**.
16. **Do not build command text by concatenating strings with user input**, especially for `cmd /c` or nested shells.
17. **Do not print `set` of the entire environment to logs**, as it may contain secrets.
18. **Capture error codes immediately after the command to check**, distinguishing `%ERRORLEVEL%`, `!ERRORLEVEL!`, and `if errorlevel n`.
19. **Do not assign a variable named `ERRORLEVEL` to "reset the exit code"**; it only shadows the pseudo-variable.
20. **Do not assume a parent environment is modified backward by a child process**.
21. **Do not attempt to change User/Machine `PATH` via `set`**, since `set` only affects the current process.
22. **Do not rely on `%DATE%`/`%TIME%` for portable date/time formats**.
23. **Avoid using `%RANDOM%` to generate tokens or secure filenames**.
24. **Test prompt and batch as two separate contexts** for `FOR`/percent patterns.
25. **Test edge inputs**: spaces, quotes, `!`, `%`, `&`, `(`/`)`, Unicode, and empty arguments.
26. **Keep scripts small and clear**; when complex data handling is required, use PowerShell/.NET or appropriate tools.
27. **Diagnose without side effects**: echo lab values, observe statuses, test in temporary directories.
28. **Separate user/OS configuration from batch logic**: set job environments in the appropriate launcher/CI config.

## 62. Self-Check Questions

1. Which variable group does `%COLOR%` in CMD belong to?
2. How does `%1` differ from `%NAME%`?
3. Is `%*` an array of arguments preserving types and boundaries?
4. Why is `set "A=1"` more useful than `set A=1   `?
5. Does `set "A="` leave variable `A` existing with an empty string under all checks?
6. What does `if defined` check?
7. Why can `echo %VAR%` print `ECHO` status when `VAR` is empty?
8. Does `set` on a variable in CMD change the Windows User/Machine environment?
9. How can a child CMD see a variable just set in the parent?
10. Can a child CMD modify a variable in an already-running parent CMD?
11. What happens to `%X%` across two lines inside the same `(...)` when `X` is reassigned?
12. When does `!X!` work?
13. Why should delayed expansion not be unconditionally enabled when processing text containing `!`?
14. Does `FOR` at the CMD prompt use `%A` or `%%A`?
15. Which notation does `FOR` use inside a batch file?
16. Is a `FOR` variable the same as environment variable `%A%`?
17. What kinds of loops do `FOR /L` and `FOR /F` handle?
18. Does `FOR /F` parse CSV correctly with all quoted fields?
19. What does `%%~F` do?
20. Which parts of a file path does `%%~nxF` produce?
21. How does `%~1` differ from `%1`?
22. How does `%~dp0` differ from `%CD%`?
23. Does `%~f1` prove a file exists?
24. How does `SHIFT` affect positional arguments?
25. Why should unquoted `%~1` not be used directly as a path in a command?
26. What does `%WORD:~0,3%` do?
27. Is `%TEXT:old=new%` a regex?
28. How does `!TEXT:old=new!` differ from the percent form in expansion timing?
29. What must be written in batch to print a literal percent sign?
30. Why does `set /a` modulo also involve the `%` sign?
31. What does `^` help with regarding `&` and `|`, and does it work across all parsers?
32. Why can `CALL` pose risks when used to double-expand input?
33. How can `%ERRORLEVEL%` be shadowed?
34. Does `if errorlevel 1` mean "status == 1"?
35. Why can `%ERRORLEVEL%` inside a block hold a stale value?
36. Can `%RANDOM%` be used as a security token?
37. Does `%DATE%` have the same format across all Windows locales?
38. When CMD invokes PowerShell, which parser understands `$env:PATH`?
39. Why does `cmd /c` with command text received from a user carry extra risk?
40. How do you verify an executable resolved via `PATH` is genuinely trustworthy?
41. Why is `setlocal` useful in test batches?
42. What must you verify before passing a path value containing environment variables into a file-deletion command?

**Hints:** (1) environment variable; (2) batch positional argument; (3) no; (4) avoids trailing spaces; (5) no; (6) whether the variable is defined; (7) `echo` command with no text; (8) no; (9) inherits environment when spawned afterward; (10) not automatically; (11) early percent snapshot; (12) when delayed expansion is enabled; (13) can lose/corrupt `!`; (14) `%A`; (15) `%%A`; (16) no; (17) numeric range vs. text tokens; (18) no; (19) strips outer quotes; (20) name and extension; (21) strips outer quotes; (22) script directory vs. current directory; (23) no; (24) shifts parameter positions; (25) spaces and metacharacters; (26) first three characters per CMD string slicing; (27) no; (28) delayed at execution instead of block parse; (29) doubled percent `%%` per batch context; (30) modulo also uses percent; (31) context-dependent escape, no universal escape; (32) re-parses data; (33) creating an environment variable of the same name; (34) no, checks >= 1; (35) expanded before the command runs; (36) no; (37) no; (38) PowerShell; (39) child shell parses another layer; (40) full path, permissions, trusted directory/policy; (41) isolates and restores environment; (42) scope, permissions, ownership, special characters, exact target.

## 63. Summary: Map Explaining Every Percent Sign in CMD

| When you see | Ask yourself |
|---|---|
| `%NAME%` | Which environment variable, is it defined, and when is it expanded? |
| `%1`/`%2`/`%*` | How were batch arguments passed, and what boundaries remain? |
| `%~dp0`/`%~nx1` | Which batch argument's path modifier is this? |
| `%A`/`%%A` | Are we at a prompt or in a batch file? Which `FOR` variable? |
| `%%~fA` | This is a `FOR` variable with a path modifier; does the file actually exist? |
| `%TEXT:~0,3%` | At which parse pass was the substring computed? |
| `%TEXT:old=new%` | This is literal replacement, not regex |
| `%%` | Representing a literal percent sign in batch source or another context? |
| `!TEXT!` | Is delayed expansion on, and is literal `!` data safe? |
| `%ERRORLEVEL%` | Was it expanded early, shadowed, or altered by another command? |

**Core point:** CMD has multiple syntax families sharing `%`. Environment names are enclosed in two percent signs; batch parameters use `%0`–`%9`, `%*`; `FOR` variables have one `%` at the prompt and two `%%` inside batches. Inside `(...)` blocks, percent references are normally expanded **before** code in the block executes, so you need *delayed expansion* or restructured commands to avoid reading stale values.

In module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**, always separate three things: **who parses the command**, **when the value is expanded**, and **which process/command receives the value**. Separating data from command text, controlling environment scope, and knowing the boundaries among CMD, PowerShell, and native executables make batch scripts easier to understand, testable, and far less likely to cause unintended side effects.
