# Command Chaining, Redirection, and Pipelines in CMD

## 1. Why Must Command Chaining Be Distinguished from Pipelines?

In Windows Command Prompt (`cmd.exe`), a single line can contain multiple commands, conditional execution, stream redirection, and data pipelines:

```bat
echo First & echo Second
where cmd.exe >nul 2>&1 && echo Found CMD
echo alpha | findstr /C:"alpha"
```

These three lines look similar yet express **three different mechanisms**:

1. `&` chains two commands to run sequentially, **regardless** of whether the preceding command succeeded or failed.
2. `&&` runs the right side only if the left side reports success per CMD's status evaluation; `>nul 2>&1` suppresses the check command's output.
3. `|` connects **stdout** of the left command to **stdin** of the right command. It transfers data, not an `if` condition.

Misunderstanding them can cause a script to continue after a critical step fails, lose error logs, overwrite files, or run wrong commands when paths contain spaces or `&`, `|`, `>`.

This lesson belongs to the **CMD and Batch** chapter of module `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT`, focusing on command-line environments, quoting, environment variables, I/O streams, pipelines, exit codes, and safe scripting. Focus is on **Windows CMD**; Bash and PowerShell examples are only to contrast syntax, without equating behavior.

After this lesson, you will know how to:

- Distinguish `&`, `&&`, `||`, `|`, and `( ... )` grouping.
- Redirect stdin/stdout/stderr using `<`, `>`, `>>`, `2>`, `2>&1` and understand **redirection order**.
- Read `ERRORLEVEL` status accurately, including block-expansion pitfalls.
- Predict CMD pipeline behavior when a stage runs in a separate CMD context and does not propagate environment variables back.
- Design batches with separate logs, meaningful exit codes, safe paths, and without swallowing errors.
- Test success, failure, EOF, multi-line output, file output, spaced commands, and failing pipelines.

## 2. Model: CMD Parser, Processes, and Three Standard Streams

A CMD command is processed by the **CMD parser** before invoking a built-in or creating an external program. Control symbols are interpreted at the shell layer; not all of them are passed verbatim to programs.

```mermaid
flowchart TD
    U["Batch line or CMD input line"] --> P["CMD parser:<br/>quotes, expansion, metacharacters"]
    P --> A{"Construct?"}
    A -->|"&, &&, ||"| C["Coordinate execution order / conditions"]
    A -->|"redirection"| R["Bind fd 0, 1, 2 to file or handle"]
    A -->|"pipe"| L["Create stdout -> stdin channel"]
    C --> X["CMD built-in / executable"]
    R --> X
    L --> X
    X --> S["Exit status / ERRORLEVEL observed by CMD"]
```

### 2.1. Three Standard Streams

| Descriptor | Name | Common purpose | CMD notation |
|---:|---|---|---|
| **0** | stdin | Data read by program | `< file` |
| **1** | stdout | Normal output | `> file`, `1> file`, `>> file` |
| **2** | stderr | Errors, diagnostics | `2> file`, `2>&1` |

For commands run directly in a console, all three streams normally attach to the terminal, yet each can be wired separately to a file, pipe, or the `NUL` device. CMD sets up connections according to the redirection syntax of **that specific invocation**.

### 2.2. Reading a Command Combining All Three Mechanisms

```bat
dir "C:\Windows" > "listing.txt" 2> "errors.txt" && echo Listing complete
```

Reading left to right by intent:

1. `dir` receives the path argument `C:\Windows`.
2. `dir`'s stdout writes to `listing.txt`, **creating it or truncating existing contents**.
3. `dir`'s stderr writes to `errors.txt`.
4. If CMD evaluates the left command's status as success, run `echo Listing complete`.
5. Output of `echo` on the right **does not go into** `listing.txt`, because redirection attached only to `dir`.

Run only in a practice folder because both output files are created/overwritten. To redirect **an entire group**, use parentheses syntax covered in section 7.

## 3. Command-Chaining Operators: `&`, `&&`, and `||`

### 3.1. `&`: Continue Regardless of Result

```bat
echo First & echo Second
cmd /d /c exit /b 7 & echo This still runs
```

`cmd /d /c exit /b 7` launches a child CMD returning code 7. The second line still executes `echo` after `&`. This is a **sequential chaining** operator, not a background job like trailing `&` in Bash.

**When to use:** independent commands where running the second command remains valid even if the first fails. **When not to use:** chained steps where a later stage depends on data/config successfully created by the previous step.

### 3.2. `&&`: Run the Right Side Only If the Left Side Succeeded

```bat
cmd /d /c exit /b 0 && echo Success branch
cmd /d /c exit /b 7 && echo This branch is skipped
```

Normally CMD evaluates success via status `0` for that command; many utilities use `0` for success and nonzero for error, yet **some commands define nonzero codes with business meaning**, such as `findstr` finding no matching records. Do not assume all nonzero codes indicate the same kind of severe error.

### 3.3. `||`: Run the Right Side Only When the Left Side Failed

```bat
cmd /d /c exit /b 0 || echo This branch is skipped
cmd /d /c exit /b 7 || echo Recovery branch runs
```

`||` is useful for fallback branches or printing errors, yet **does not preserve the failing command's exit code on its own**. If another command executes between the failure and reading `ERRORLEVEL`, the result may already be altered.

### 3.4. `A && B || C` Is Not Exactly `if A then B else C`

```bat
cmd /d /c exit /b 0 && cmd /d /c exit /b 9 || echo Fallback runs
```

The first command succeeds, yet **command B fails**, so the branch after `||` still runs. Therefore, never use `A && B || C` as an absolute `if/else` construct if B can return nonzero.

If the logic is "only when A succeeds try B; if A fails handle separately", use `if`/`else` or blocks with explicit return-code handling instead of an ambiguous condition chain.

## 4. Command Status and `ERRORLEVEL`

To use `&&`/`||` properly, first understand how CMD evaluates the status of **the just-executed command**. Native programs normally return an integer exit code; many CMD built-ins also set status, yet **not every built-in resets it to 0 on success**.

### 4.1. Producing Predictable Test Results

```bat
@echo off
cmd /d /c exit /b 0
echo Code after success: %ERRORLEVEL%

cmd /d /c exit /b 7
echo Code after failure: %ERRORLEVEL%
```

In a simple batch, values are normally 0 then 7. Reading `%ERRORLEVEL%` on the next line observes the just-finished command's code; however, intervening commands can change status. Never design checks by running several diagnostic commands before inspecting an earlier command's status.

### 4.2. `if errorlevel N` Means **Greater Than or Equal To** N

```bat
@echo off
cmd /d /c exit /b 7

if errorlevel 7 echo Code is at least 7
if errorlevel 1 echo Code is at least 1
```

Both conditions are true for status 7. `if errorlevel 7` is **not** an equality check for 7. When classifying a tool's codes 0/1/2 with `if errorlevel`, check from highest code down to lowest and account for negative/special-code cases of that program.

### 4.3. Capture the Code Before Logging or Running Another Step

```bat
@echo off
cmd /d /c exit /b 7
set "rc=%ERRORLEVEL%"

echo Previous exit code: %rc%
exit /b %rc%
```

Here `set "rc=%ERRORLEVEL%"` sits **immediately after the command under test**, without `echo`, `setlocal`, `findstr`, or any other command in between that could alter status. `exit /b %rc%` returns the code to the caller.

**Note:** `%ERRORLEVEL%` is expanded by CMD via environment-variable / built-in dynamic variable rules. A user-defined environment variable named `ERRORLEVEL` can make `%ERRORLEVEL%` misleading. In production code, avoid naming any variable `ERRORLEVEL` and know which program owns the status.

### 4.4. The `%ERRORLEVEL%` Pitfall Inside `( ... )` Blocks

The snippet below illustrates the **early-expansion trap**:

```bat
@echo off
setlocal DisableDelayedExpansion
cmd /d /c exit /b 0

(
    cmd /d /c exit /b 9
    echo Inside block: %ERRORLEVEL%
)

endlocal
```

CMD can expand `%ERRORLEVEL%` when **parsing the entire parenthesized block**, before `cmd /d /c exit /b 9` runs. Hence the `echo` inside the block can print 0 (the pre-block value), even though the preceding command during execution returned 9.

This is a **CMD parser rule**, not the child process failing to return an exit code. If you need updated values *inside the same block*, you can enable delayed expansion for trusted data:

```bat
@echo off
setlocal EnableDelayedExpansion
cmd /d /c exit /b 0

(
    cmd /d /c exit /b 9
    echo Current status in block: !ERRORLEVEL!
)

endlocal
```

However, delayed expansion can alter data containing `!`. Do not enable it indiscriminately across code processing filenames or untrusted input. Whenever possible, **place status-checking lines outside blocks** or use `if errorlevel` cleanly in flow instead of relying on complex expansion.

### 4.5. `exit /b` and `cmd /c`

| Syntax | Primary meaning |
|---|---|
| `exit /b 0` | Exit current batch/return code 0 to caller per context |
| `exit /b 5` | Report failure with code 5 |
| `cmd /d /c some-command` | Run command in child CMD and exit |
| `cmd /d /k some-command` | Run command and keep child CMD open; unsuitable for automated steps that must finish |
| `call other.cmd` | Invoke another batch and resume current batch when it finishes |

Never use `exit` without `/b` inside a batch when the intent is merely exiting the batch without **closing the user's interactive CMD window**. When running under services/CI, confirm the actual process exit code received by the launcher.

## 5. Proper Conditional Chaining in Batch

### 5.1. Two Dependent Steps Pattern

Suppose tool A must succeed before B runs:

```bat
@echo off
cmd /d /c exit /b 0 && echo Step B may run
```

This short pattern makes sense when **branch B needs no separate error handling**. In real scripts, if step B can also fail, check the code after B rather than stopping at "B was launched".

### 5.2. When You Must Distinguish Error A from Error B

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

rem Step A is illustrative only; replace with a controlled real command.
cmd /d /c exit /b 0
if errorlevel 1 (
    1>&2 echo ERROR: Step A failed
    endlocal & exit /b 10
)

rem Step B is illustrative only.
cmd /d /c exit /b 7
if errorlevel 1 (
    1>&2 echo ERROR: Step B failed
    endlocal & exit /b 20
)

echo Both steps passed
endlocal & exit /b 0
```

For the illustrative **positive** codes, `if errorlevel 1` catches failures. If a tool can return negative codes or defines `1` as "no match" rather than an error, use a custom policy. The blocks here never read `%ERRORLEVEL%`, avoiding the early-expansion trap.

`endlocal & exit /b N` restores scope and returns a **constant** code chosen per branch, independent of variables lost upon `endlocal`.

### 5.3. Check-Step Nonzero Is Not Always a System Error

Some tools use status as a **search result**:

```bat
echo HELLO | findstr /C:"HELLO"
echo Match status: %ERRORLEVEL%
```

With `findstr`, typical codes are: 0 if a line matched, 1 if no match was found, 2 on error (per command context). When a script **probes** a condition, code 1 may mean "expected data absent", not a critical crash; classify according to contract.

Never write `something || echo failed` treating every nonzero identically if business logic must distinguish "no data", "file missing", and "tool could not run".

## 6. Redirecting Stdout: `>`, `>>`, and `1>`

CMD can route a command's stdout to a file instead of the console:

```bat
echo Line one > "output-demo.txt"
echo Line two >> "output-demo.txt"
type "output-demo.txt"
```

Explanation:

- `> "output-demo.txt"` opens the file to **overwrite/truncate old content** or create a new file.
- `>> "output-demo.txt"` opens the file to **append**.
- `1>` explicitly specifies the stdout descriptor, equivalent to `>` when unnumbered.
- `type` on the final line reads the file and writes its contents to stdout.

**Safety:** this test modifies `output-demo.txt`. Run only in a test directory, never with filenames containing important data. Do not assume that if a command fails, `>` did nothing: redirection can **create/truncate the target file before the program itself starts**.

### 6.1. Where Does the Descriptor Number Go?

```bat
echo Standard output 1> "out-demo.txt"
1> "out-demo2.txt" echo Another line
```

Both lines redirect stdout to a file. In CMD, redirection operators can appear before or after commands depending on syntax; placing them **after the command** is usually easier to read. **A space** between the descriptor digit and operator is not valid syntax for specifying a descriptor:

```bat
rem To specify stderr, write digit 2 and > together with no space.
dir "C:\DefinitelyMissingLessonDir" 2> "error-demo.txt"
```

Here `2>` parses as redirecting fd 2; writing `2 > file` treats `2` as a **command argument** rather than the intended descriptor number.

### 6.2. Redirection Does Not Automatically Apply to Every Command on a Line

```bat
echo A > "first.txt" & echo B
```

Only `echo A` has its stdout redirected to `first.txt`. `echo B` normally still prints to console unless CMD's own stdout was redirected by a launcher. To apply the same redirection to multiple commands, group with `( ... )` and place the redirect **after the closing parenthesis**.

### 6.3. `>` Inside Data Is Not Always Plain Text

```bat
echo One ^> Two
```

Caret `^` escapes control characters in appropriate CMD contexts. Never write `echo One > Two` if you want to print a greater-than sign: CMD can interpret it as **redirecting output** to a file named `Two`, hiding console output and accidentally creating/overwriting a file.

When data comes from variables or users and contains metacharacters, **casually adding `^` to strings is not enough for safety** because of further parsing and expansion passes. To print arbitrary data, use explicit text-writing APIs in PowerShell/.NET or dedicated programs rather than uncontrolled `echo` concatenation.

## 7. Redirecting Stderr Separately and Merging Streams

A program can write results to **stdout (1)** and errors to **stderr (2)**. CMD lets you route the two streams independently.

### 7.1. Writing Stdout and Stderr to Two Files

```bat
dir "C:\DefinitelyMissingLessonDir" > "listing-demo.txt" 2> "errors-demo.txt"
```

If the path does not exist, the error message goes to `errors-demo.txt` per CMD/program behavior; stdout may be empty or hold other info. **Do not assume a non-empty error file equals a specific exit code**: messages and status must still be checked independently.

### 7.2. Merging Stderr into Stdout's Destination: `2>&1`

```bat
dir "C:\DefinitelyMissingLessonDir" > "combined-demo.txt" 2>&1
```

Order matters:

1. `> "combined-demo.txt"`: stdout (fd 1) becomes the file handle.
2. `2>&1`: stderr (fd 2) is **duplicated** to wherever stdout **is currently pointing at that moment**.
3. Result: both stdout and stderr of **that command** go to the same file.

`2>&1` does not mean "send stderr to a variable named 1"; it is **descriptor handle duplication**.

### 7.3. Swapping the Order Changes the Result

```bat
dir "C:\DefinitelyMissingLessonDir" 2>&1 > "stdout-only-demo.txt"
```

Order in this case:

1. `2>&1`: stderr points to the **initial** stdout (usually console).
2. `> "stdout-only-demo.txt"`: only stdout switches to the file.
3. Stderr **stays** at the initial stdout destination, usually console, rather than "following" fd 1 after it moved.

This is why these two commands are **not equivalent**:

```bat
some_program > "all.log" 2>&1
some_program 2>&1 > "out.log"
```

`some_program` is an illustrative name; replace with a real tool when practicing. Outcomes also depend on initial stdout/stderr handles set up by the launcher.

### 7.4. Redirection Order Diagram

```mermaid
flowchart TD
    A["Initial stdout -> console"] --> B["1> result.log"]
    B --> C["fd1 -> result.log"]
    C --> D["2>&1"]
    D --> E["fd1 + fd2 -> result.log"]
    F["Initial stdout -> console"] --> G["2>&1"]
    G --> H["fd2 -> console"]
    H --> I["1> result.log"]
    I --> J["fd1 -> result.log<br/>fd2 -> console"]
```

### 7.5. Sending Batch Messages to Stderr

```bat
@echo off
1>&2 echo ERROR: Input is missing
exit /b 3
```

`1>&2` connects the **`echo` command's** stdout to current stderr; the message does not pollute the script's data stdout. If the caller runs:

```bat
call "error-demo.cmd" > "results.txt" 2> "diagnostics.txt"
```

that prompt/error normally lands in `diagnostics.txt`. Exit code must still be preserved via `exit /b 3`. `error-demo.cmd` is an example filename that must be created from the batch above before running.

### 7.6. Redirecting Both Streams to the `NUL` Device

```bat
where cmd.exe >nul 2>&1
```

`NUL` is Windows' special bit-bucket device: writes to it are discarded. Use `>nul 2>&1` when **you intentionally want the command silent**, such as a probe that need not print errors. Do not put it by default on critical steps:

```bat
rem Hard to diagnose if the tool needs to report errors:
important_tool >nul 2>&1
```

`important_tool` is only a placeholder, not a real command. If you discard both stdout/stderr and skip checking `ERRORLEVEL`, the script can silently report success despite failure.

## 8. Input Redirection: `<` and Tools Reading Stdin

CMD lets a command read stdin from a file instead of the keyboard:

```bat
findstr /N /C:"READY" < "input-demo.txt"
```

Suppose `input-demo.txt` contains:

```text
WAIT
READY
DONE
```

`findstr` reads lines via **fd 0**, without waiting for keyboard input. `/N` normally prints line numbers beside matching lines.

### 8.1. File Redirection vs. Pipe with an Intermediate Producer

```bat
type "input-demo.txt" | findstr /N /C:"READY"
```

Here `type` reads the file and writes stdout; CMD connects that stdout to `findstr`'s stdin. Text output may look identical to `< file`, yet a pipeline has **two stages** whose statuses behave separately, whereas input redirection has only one command consuming the file.

### 8.2. `set /p` Can Read from a File

In `first-line-demo.cmd`:

```bat
@echo off
setlocal DisableDelayedExpansion
set "FIRST="
set /p "FIRST=" < "input-demo.txt"

if not defined FIRST (
    1>&2 echo ERROR: No nonempty first line was read
    endlocal & exit /b 3
)

echo A nonempty first line was read
endlocal & exit /b 0
```

`set /p` tries to read one line from stdin, which here is redirected away from the keyboard. Setting `set "FIRST="` beforehand prevents reusing an old value if nothing is read. This snippet only **confirms content exists**, without printing raw input so strings containing metacharacters are not re-parsed by CMD. For JSON, complex Unicode, very long lines, or binary data, use a proper parser instead of `set /p`.

### 8.3. Missing Input File

```bat
findstr /C:"READY" < "missing-demo.txt"
```

If the file cannot be opened, redirection can prevent the command from running as intended. Check **exit code and stderr messages**, never treating silence as success: stderr may have been redirected or suppressed. Automated scripts must verify received data is complete and well-formed.

## 9. Grouping Commands with Parentheses `( ... )`

CMD can group multiple commands:

```bat
(
    echo Line A
    echo Line B
    echo Line C
)
```

This is a syntactic grouping. **Parentheses do not automatically spawn a child process** like a Bash subshell; a `set` inside an ordinary group still alters the current CMD's environment, unless another context like a pipeline applies (section 11).

### 9.1. Redirecting an Entire Group

```bat
(
    echo Line A
    echo Line B
    echo Line C
) > "group-output.txt"
```

The `>` operator after the closing parenthesis applies to **the entire group**, not just `echo Line C`. `group-output.txt` is created/overwritten, so test only in a demo folder. To append instead of truncating, use `>>` per log policy.

### 9.2. Merging Both Stdout and Stderr of a Group

```bat
(
    echo START
    dir "C:\DefinitelyMissingLessonDir"
    echo END
) > "group-combined.txt" 2>&1
```

Normally stdout and stderr from every command inside the group enter `group-combined.txt`. However, the final status of the group **may not reflect a mid-group failure**: if `dir` fails yet the batch runs `echo END`, do not assume status observed after the group ends is still `dir`'s error code.

To report errors accurately, inspect status immediately after critical commands, save the code, and exit per contract rather than relying solely on log files.

### 9.3. Trap: `%VAR%` Expands Before the Group Executes

```bat
@echo off
setlocal DisableDelayedExpansion
set "MODE=old"
(
    set "MODE=new"
    echo Percent expansion inside block: %MODE%
)
echo After block: %MODE%
endlocal
```

Inside a parenthesized block, `%MODE%` is normally expanded by CMD **when the parser reads the whole group**; hence `echo` inside the group may print `old` even though `set` updates the variable to `new` at runtime. `echo` outside the group prints `new`.

To read execution-time values, CMD has delayed expansion:

```bat
@echo off
setlocal EnableDelayedExpansion
set "MODE=old"
(
    set "MODE=new"
    echo Delayed expansion: !MODE!
)
endlocal
```

This example normally prints `new`. However, data containing `!` can be altered when delayed expansion is on; therefore do not enable it indiscriminately in batches handling untrusted text or filenames.

### 9.4. Grouping, `setlocal`, and Child Processes Differ

```bat
@echo off
setlocal
set "LESSON_FLAG=before"
(
    set "LESSON_FLAG=after"
)
echo After group: %LESSON_FLAG%
endlocal
```

After the group, the value is normally `after`. Restoration to the pre-scope environment happens via **`endlocal`**, not the closing parenthesis.

| Mechanism | Meaning |
|---|---|
| `( ... )` | Groups commands for ordering, conditionals, and redirection |
| `setlocal/endlocal` | Saves/restores batch environment and CMD options |
| `cmd /c` | Spawns a separate CMD process; environment passed at launch |
| `A \| B` | Creates a pipeline; internal stages may run in separate CMD contexts/processes |

Inside a block where a variable contains `(`, `)`, `&`, `|`, `<`, `>`, `%`, or `!`, the CMD parser may interpret those characters by context. Never concatenate arbitrary data into batch structures assuming all of it stays ordinary text.

## 10. CMD Pipelines: `|` Connects Stdout to Stdin

`|` creates a channel passing stdout of the left command into stdin of the right command:

```bat
echo READY | findstr /C:"READY"
```

```mermaid
flowchart LR
    A["Producer: echo READY"] -->|"stdout -> pipe"| B["Consumer: findstr"]
    A -.->|"stderr"| E["Console / error log"]
    B -->|"stdout"| O["Console / output file"]
    B -.->|"stderr"| E
```

A pipeline transfers **data**; it does not mean "only run the right side if the left side succeeded". CMD can run stages concurrently; the consumer can wait, read incrementally, and close before the producer exits.

### 10.1. Three Consecutive Stages

```bat
type "input-demo.txt" | findstr /I /C:"ready" | findstr /N /C:"READY"
```

The first stage emits file contents to stdout, the second filters case-insensitively, and the last filters/numbers lines **of the stream it receives**. Never confuse post-filter line numbers with original line numbers in the file.

### 10.2. Only Stdout Enters the Pipe by Default

```bat
dir "C:\DefinitelyMissingLessonDir" | findstr /C:"File"
```

`dir` error messages written to stderr **do not enter `findstr` by default**. To send stderr into the consumer as well, merge explicitly:

```bat
dir "C:\DefinitelyMissingLessonDir" 2>&1 | findstr /I /C:"cannot"
```

Merging errors with data **changes the protocol**. If the consumer is a CSV/JSON parser, an error line can be misparsed as a data record; keep stderr separate and check exit codes when accuracy matters.

### 10.3. Redirecting Individual Stages

```bat
type "input-demo.txt" 2> "producer-errors.txt" | findstr /C:"READY" > "matched-demo.txt"
```

In this example: `type`'s stdout enters the pipe, its stderr goes to `producer-errors.txt`, `findstr`'s stdout goes to `matched-demo.txt`, and `findstr`'s stderr remains on the console. Both files are created/overwritten; run only in a demo folder.

## 11. CMD Pipelines and Per-Stage Status Limitations

### 11.1. CMD Lacks Bash's `PIPESTATUS` or `pipefail`

CMD does not provide an array of per-stage exit statuses like Bash's `PIPESTATUS`, nor `set -o pipefail`. Standard pipeline status reflects **the rightmost/last stage**, so a failing producer can be masked if the consumer finishes cleanly.

```bat
cmd /d /c exit /b 7 | more
echo Pipeline status: %ERRORLEVEL%
```

The producer returns 7 and writes nothing; `more` receives EOF and exits normally. Never use this pipeline status to conclude the producer succeeded or to recover code 7. With real producers/consumers, behavior and exit codes must be **tested in the target environment**.

### 11.2. When You Need the Producer's Code, Split into Two Steps

```bat
@echo off
setlocal DisableDelayedExpansion

rem Run producer and write to a test file.
cmd /d /c echo READY > "producer-data-demo.txt"
if errorlevel 1 (
    1>&2 echo ERROR: Producer failed
    endlocal & exit /b 10
)

rem Parse output only after producer has been verified.
findstr /C:"READY" < "producer-data-demo.txt" > "matched-data-demo.txt"
if errorlevel 1 (
    1>&2 echo ERROR: Consumer did not report success
    endlocal & exit /b 20
)

echo Both stages passed
endlocal & exit /b 0
```

This exercise **intentionally uses an intermediate file** to inspect each code. Two files are created/overwritten in the practice folder. In production, use a dedicated safe workspace, collision-free filenames, cleanup, and atomic write policies if needed; do not mechanically convert every pipeline into temp files.

### 11.3. Early Consumer Close and Broken Pipes

A consumer can **close the pipe before reading all data** because it already got what it needed or hit an error. A writing producer can receive a broken-pipe error on Windows. Thus a nonzero producer status is sometimes a **consequence** of the consumer stopping early, not necessarily the root failure. Conversely, never swallow all producer errors assuming "probably broken pipe".

Define the contract: is the consumer allowed to take only a prefix, or must it receive **all records**? When completeness matters, verify each stage's status and postconditions (record counts, checksums, or file structure).

### 11.4. Stages Can Run in Separate CMD Contexts/Processes

In CMD pipelines, internal commands or command groups can execute in **a separate CMD process for the stage**, not directly inside the parent batch's environment:

```bat
@echo off
setlocal DisableDelayedExpansion
set "LESSON_PIPE=parent"

echo data | (
    set "LESSON_PIPE=inside-pipe"
    more
)

echo Parent value: %LESSON_PIPE%
endlocal
```

Do not expect `set "LESSON_PIPE=inside-pipe"` in the right stage to propagate back into the parent batch's variable. Pipelines connect **stdout/stdin**, not a live shared environment map across processes. This is a major difference from a `( ... )` group **outside a pipe**.

Child CMD creation and character expansion can become intricate when stages contain parentheses, batches, or escapes. Never rely on stage variable side effects to drive subsequent commands.

### 11.5. Avoid Piping Critical Work Merely to Filter Logs

```bat
rem Illustrative anti-pattern; important_tool is not a real program.
important_tool | findstr /C:"progress"
```

If `important_tool` fails while the consumer still handles partial output, observed status may reflect only `findstr`. When you need both logs and **each process's exit code**, use a process manager with proper child-wait APIs, or separate steps and check each status before consuming results.

## 12. CMD Quoting and Escaping When Using Special Operators

In CMD, the following characters carry syntactic meaning by position/context:

| Character | Typical meaning in CMD | How to handle when wanting literal data |
|---|---|---|
| `&` | Chains commands | Quote/escape by context; avoid building command text |
| `&&` | Conditional chaining on success | Never treat as two data characters if parser expects commands |
| `\|`, `\|\|` | Pipe and chaining on failure | Quote/escape properly; avoid untrusted command syntax |
| `>`, `>>`, `<` | Redirection | `^>`, `^<` in single-pass escape situations |
| `(`, `)` | Command grouping | Quote/escape; watch variable expansion in parentheses |
| `^` | Escapes control characters | May need multi-pass escaping with nested CMD parsers |
| `%NAME%` | Percent expansion | Never substitute data into code and eval |
| `!NAME!` | Delayed expansion if enabled | Data containing `!` is easily altered |
| `"` | Quoting in some contexts | No single quoting rule covers every parser |

### 12.1. Displaying Escaped Metacharacters

```bat
@echo off
echo A ^& B
echo Input ^| Output
echo One ^> Two
echo Three ^< Four
```

In a normal single parse pass, a caret `^` before a control character lets `echo` print that character instead of treating it as an operator. Never assume "putting a caret once" holds when invoked via `cmd /c`, `call`, inside parenthesized groups, inside `for /f`, or across multiple interpreter layers.

### 12.2. Double Quotes Help with Paths Yet Do Not Protect Everything

```bat
dir "C:\Program Files"
type "my report.txt"
```

Quoting paths with spaces normally passes the path intact to the command. For `type "my report.txt"`, the file must exist. However, `%` and `!` still follow their own variable-expansion rules; even inside quotes, expansion steps still occur. Never treat quotes as protection against all injection.

### 12.3. Never Concatenate Untrusted Input into `cmd /c`

Anti-pattern:

```bat
rem RISK ILLUSTRATION ONLY; do not run with uncontrolled data:
rem cmd /d /c "%USER_INPUT%"
```

If `USER_INPUT` contains a command and chaining characters, the child CMD can execute unintended extra commands. Even when partially quoted, parsing/delayed-expansion rules can break quote boundaries at the next layer.

In automation accepting **arbitrary data values**, use PowerShell cmdlets with explicit parameters or native executables launched via APIs with separate arguments; avoid user-influenced command-line strings.

### 12.4. Percent Signs in Batch Differ from Interactive Prompts

In batch files, `%%F` is used for `for` loop variables, whereas typing `for` directly at the CMD prompt uses `%F`. Mixing them causes parse errors:

```bat
@echo off
for %%F in (*.txt) do echo Found: "%%F"
```

When handling filenames with special characters, never concatenate `%%F` into a fresh `cmd /c` line. `for` provides modifiers like `%%~fF` for full paths where appropriate, yet output and usage must still be quoted properly.

## 13. CMD Parser When Invoked from Other Shells

### 13.1. PowerShell `&` Differs from CMD `&`

In PowerShell:

```powershell
& $env:ComSpec /d /c 'echo Hello'
```

The leading `&` is **PowerShell's call operator**, while `cmd.exe` runs as a native process and parses `'echo Hello'` itself. Passing commands containing `&`, `|`, quotes, or `%VAR%` into CMD requires analyzing **both parser layers**, never assuming PowerShell's rules keep data intact inside CMD.

### 13.2. Calling CMD from Bash/WSL Does Not Change CMD's Internal Syntax

If a Bash shell in WSL launches `cmd.exe` via supported interop, Bash parses the Bash command first, and then CMD parses what it receives. Bash's `&&` evaluates **before creating the command** if at the Bash layer, whereas `&&` inside a CMD command string is processed by CMD.

Never use Bash's `set -o pipefail` or `$?` as if they were CMD built-ins, and never write `2>&1` across shells without tracking **which parser sees the operator**.

### 13.3. Separating Responsibilities Reduces Bugs

A diagnosable design:

1. **Orchestrating shell** decides which work runs and which exit codes are acceptable.
2. **Data-processing application** accepts separate arguments, explicit stdin/files, and emits stdout/stderr per contract.
3. **Cross-shell adapter layer** appears only when necessary, with quoting/escaping tested against the exact interpreter.
4. **Never turn user input into command text** unless the system is designed as an interactive shell with proper sandboxing and access controls.

## 14. `for /f` and Line-by-Line Output Consumption

In CMD, `for /f` can read file contents or command output and iterate over text lines. It is **not** a binary stream API and does not preserve all lines/bytes by default.

### 14.1. Reading Lines from a File

In batch file `list-lines-demo.cmd`:

```bat
@echo off
setlocal DisableDelayedExpansion

for /f "usebackq delims=" %%L in ("input-demo.txt") do (
    echo A nonempty line was seen
)

endlocal
```

`usebackq` allows double-quoted filenames even with spaces. `delims=` clears default delimiters (space/tab) during token splitting.

**Important limitations:** `for /f` **skips blank lines**, treats a default leading character as a comment (typically `;`), and depends on encoding/code page. In this example, line content is not echoed directly to avoid special-character issues. If an application must preserve blank lines, control characters, or binary data, use a parser with an explicit contract.

### 14.2. Consuming Command Output

```bat
@echo off
setlocal DisableDelayedExpansion

for /f "delims=" %%L in ('ver') do (
    echo Received a version-output line
)

endlocal
```

Single quotes around `ver` tell `for /f` to execute the command and read stdout. For complex commands, CMD may spawn **a separate CMD process** to run it; its environment/scope and handling of `&`, `|`, `>` differ from a `set` line in the parent batch.

`for /f` provides no `PIPESTATUS` or reliable variable to capture every producer's exit code. If the source command can fail, add separate verification rather than assuming "the loop ran" means the source succeeded.

### 14.3. Never Use `for /f` as a General JSON/CSV Parser

A command:

```bat
for /f "tokens=1,2 delims=," %%A in ("alpha,beta") do echo Parsed
```

only demonstrates simple comma-based token splitting. It is **not** a compliant CSV parser: quoted fields containing commas, empty fields, embedded newlines, or encodings break its assumptions. For JSON, serious CSV, or diverse Unicode data, choose PowerShell/.NET or a proper parser tool.

### 14.4. Is Storing Data Always Better Than Piping?

Not necessarily. Intermediate files introduce risks: overwriting, leaving sensitive files behind, races, access permissions, and reading incomplete files. Use files when replay, postcondition checks, and separate exit codes are required; use pipes for streaming. Both require **explicit contracts** for exit codes, stdout/stderr, and output data.

## 15. Classifying Return Codes of a Filter Command

Do not lump every nonzero status of a text filter into a single error type:

```bat
@echo off
setlocal DisableDelayedExpansion

findstr /L /C:"READY" "input-demo.txt" > "matches-demo.txt" 2> "filter-errors-demo.txt"
set "rc=%ERRORLEVEL%"

if "%rc%"=="0" (
    echo Found matching lines
    endlocal & exit /b 0
)

if "%rc%"=="1" (
    1>&2 echo INFO: No matching lines found
    endlocal & exit /b 4
)

1>&2 echo ERROR: Filter failed or input unavailable
endlocal & exit /b 5
```

Conventions of this example:

- `0`: at least one matching line; output written to `matches-demo.txt`.
- `1`: `findstr` found no match per standard status; script maps this to exit code 4 so the caller knows this case separately.
- Other code: script maps to exit code 5 and writes a message to stderr.

Both output and log files **will be created/overwritten**; run only in a test folder. Another utility may define codes 0/1/2 differently from `findstr`, so never copy this code table blindly to other programs.

**Why save `rc` before `if`?** So the status being classified cannot be altered by another command before inspection. Here `rc` is assigned on a standalone line **outside any parenthesized block**, so `%rc%` inside the `if` branches expands when those checks run, after the value is saved.

## 16. Practical Batch Template: Check File, Filter, and Return Clear Exit Codes

The template below combines the lesson's ideas: check preconditions first, save the processing command's code, route stdout/stderr **separately**, end the batch with `exit /b`, and print only meaningful status.

**Preparation:** create a dedicated test directory, save `filter-lesson.cmd` and `events-demo.txt` in the same directory:

```text
WAIT
READY
DONE
READY
```

**Contents of `filter-lesson.cmd`:**

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

rem Illustrative paths only inside the batch directory.
set "src=%~dp0events-demo.txt"
set "out=%~dp0matches-demo.txt"
set "err=%~dp0filter-errors-demo.txt"

if not exist "%src%" (
    1>&2 echo ERROR: Input file does not exist
    endlocal & exit /b 3
)

rem Stage 1: producer / consumer logic of findstr.
rem Stdout holds filtered results, stderr holds errors.
findstr /L /C:"READY" "%src%" 1>"%out%" 2>"%err%"
set "rc=%ERRORLEVEL%"

if "%rc%"=="0" (
    echo MATCH_FOUND
    endlocal & exit /b 0
)

if "%rc%"=="1" (
    1>&2 echo INFO: Input had no matching line
    endlocal & exit /b 4
)

1>&2 echo ERROR: Filter operation failed
endlocal & exit /b 5
```

### 16.1. Contract of the Sample Batch

| Case | Batch stdout | Batch stderr | Exit code |
|---|---|---|---:|
| File exists and contains `READY` | One line `MATCH_FOUND` | Usually empty | 0 |
| File exists without `READY` | Empty | INFO message | 4 |
| Input file missing | Empty | ERROR message | 3 |
| Filter tool failed to complete normally | Empty | ERROR message | 5 |

`matches-demo.txt` holds filtered data; `filter-errors-demo.txt` holds `findstr`'s stderr. **Both files can be truncated/overwritten on every run.** If an external pipeline needs **the filtered data itself** on stdout, change the contract: stream data to stdout and send status notices to stderr, rather than mixing `MATCH_FOUND` into the data stream.

### 16.2. Why Not Pipe `findstr` Through `more` in the Sample?

Example:

```bat
rem Do not replace the sample with this snippet without fixing status checks:
findstr /C:"READY" "events-demo.txt" | more
```

Doing so makes the pipeline's `ERRORLEVEL` reflect `more` instead of `findstr`'s "matched/unmatched/error" result. The sample intentionally keeps `findstr` directly checked.

### 16.3. When Consolidated Logging Is Needed

One option is redirecting **the entire batch** from the caller:

```bat
call "filter-lesson.cmd" > "batch-out-demo.log" 2> "batch-error-demo.log"
echo Batch exit: %ERRORLEVEL%
```

`call` lets one batch invoke another and then **resume** subsequent commands after it finishes. Calling another `.cmd` inside a batch without `call` follows a different control-transfer mechanism and may not return to the next line as expected.

Redirection on the caller applies only to the `call` invocation; `echo Batch exit` on the next line goes to the caller's current stdout. To preserve the read code, put `set "rc=%ERRORLEVEL%"` right after `call` and use `rc` in later steps.

### 16.4. Safety Limitations of the Sample

- Input/output filenames are constructed from `%~dp0` (batch directory), not arbitrary user paths; directory write permissions must still be protected if shared.
- The input file can change between `if exist` and `findstr` opening it; that is a **TOCTOU race**. Status of the actual operation matters most.
- **Insufficient write permissions for output** can fail before the filter tool even runs; always inspect stderr and postconditions rather than trusting file existence alone.
- CMD batches are not transactional/atomic file-replacement APIs. For critical output, use separate temp files, validate, and replace using tools with proper guarantees.
- `findstr` is a text-string search tool, not a full binary/JSON/CSV parser.
- In real deployments, selectively log input source, timestamp, and exit status, **never secrets or the entire environment**.

## 17. Test Matrix for CMD Chaining, Redirection, and Pipes

Do not test only the happy path. A reliable batch must be tested with nonzero commands, empty input, missing files, redirected output, and data containing special characters.

| Scenario | How to reproduce in test folder | What to verify |
|---|---|---|
| Sequential chaining | `cmd /d /c exit /b 7 & echo NEXT` | `NEXT` still runs |
| Success condition | `cmd /d /c exit /b 0 && echo OK` | `OK` runs |
| Failure condition | `cmd /d /c exit /b 7 && echo NEVER` | `NEVER` is skipped |
| Failure branch | `cmd /d /c exit /b 7 \|\| echo FAIL` | `FAIL` runs |
| `A && B \|\| C` | A returns 0, B returns 7 | C still runs because B failed |
| Overwrite redirect | `echo A > out.txt` | Creates/overwrites file |
| Append redirect | `echo B >> out.txt` | Appends sequentially |
| Separate stderr | `dir "C:\DefinitelyMissingLessonDir" 2> error.txt` | Error enters file |
| Merge stdout/stderr | `... > all.txt 2>&1` | Both streams enter file |
| Swapped redirect order | `... 2>&1 > out.txt` | Stderr does not follow moved stdout |
| Group redirect | `(echo A & echo B) > group.txt` | Both A and B in file |
| Data pipeline | `echo READY \| findstr /C:"READY"` | Consumer receives producer stdout |
| Producer fails | `cmd /d /c exit /b 7 \| more` | Do not treat pipe status as producer status |
| Empty input file | `findstr /C:"READY" < empty.txt` | No-match/EOF handled |
| Path with spaces | File `my sample.txt` | Path quoted properly |
| Input line with metacharacters | Text containing `&` or `\|` | Not concatenated into executable command |

### 17.1. Creating Demo Data Without Modifying Real Work Files

In a **new directory dedicated to testing**, you can run:

```bat
echo WAIT > "input-demo.txt"
echo READY >> "input-demo.txt"
echo DONE >> "input-demo.txt"
type "input-demo.txt"
```

These commands write `input-demo.txt` in the current directory, **overwriting if it already exists**. Never run them in folders holding real documents. If using `cd /d` to switch to the demo folder, verify the path first; `cd /d "C:\Some Folder"` uses `/d` to change both drive and directory when appropriate.

### 17.2. Testing Stdout, Stderr, and Exit Code Together

Invoke section 16's `filter-lesson.cmd` from CMD:

```bat
call "filter-lesson.cmd" > "stdout-test.txt" 2> "stderr-test.txt"
set "rc=%ERRORLEVEL%"

echo Exit code: %rc%
type "stdout-test.txt"
type "stderr-test.txt"
```

Confirm code 0 when input contains `READY`; stdout contains exact `MATCH_FOUND`; stderr is usually empty. Next, edit **the demo file** to remove `READY` and verify code 4. Finally, **rename the demo input file** or test in a folder without the file to verify code 3, then restore as needed. Never delete files outside the demo area.

Especially when stdout redirection creates machine-readable files, **do not print extra prompts or logs to stdout** after the command succeeds. Send progress notices to stderr or a dedicated log.

### 17.3. Verifying Redirection Order with a Group That Causes No Real Error

In CMD inside the demo folder:

```bat
(
    echo NORMAL_MESSAGE
    1>&2 echo ERROR_MESSAGE
) > "all-messages.txt" 2>&1

(
    echo NORMAL_MESSAGE
    1>&2 echo ERROR_MESSAGE
) 2>&1 > "only-normal.txt"
```

Expected:

- `all-messages.txt`: contains both `NORMAL_MESSAGE` and `ERROR_MESSAGE`.
- `only-normal.txt`: contains only `NORMAL_MESSAGE`; `ERROR_MESSAGE` goes to the caller's **initial** stdout (usually console).

If the caller had already redirected the entire CMD's stdout to a file/pipe beforehand, "initial stdout" may **not be the console**. Observe actual handles rather than assuming a terminal.

### 17.4. Never Test Pipelines Using Destructive Programs

Pipeline tests should only use `echo`, `type`, `findstr`, `more`, and demo files you created. Avoid `del`, `format`, permission edits, or stopping real processes just to "check error codes".

If the goal is testing failure branches, use `cmd /d /c exit /b N` instead of intentionally breaking critical tasks. To test missing files, use demo names guaranteed not to touch real data.

## 18. Essential Differences Among CMD, Bash, and PowerShell

Several symbols look identical across shells, yet parsers and passed objects differ. Never translate scripts character-for-character.

| Need | CMD | POSIX sh/Bash | PowerShell |
|---|---|---|---|
| Run two commands sequentially | `A & B` | `A; B` | `A; B` |
| Run B if A succeeds | `A && B` | `A && B` | PowerShell 7+: `A && B`; Windows PowerShell 5.1 lacks these pipeline chain operators |
| Run B if A fails | `A \|\| B` | `A \|\| B` | PowerShell 7+: `A \|\| B`; Windows PowerShell 5.1 does not support that syntax |
| Send A's output to B | `A \| B` | `A \| B` | `A \| B` |
| What does the pipe pass? | Lines/bytes over OS command stdin/stdout, with CMD handling | Bytes over standard FDs | Cmdlets pass objects; natives use adapters/streams |
| Read last command code | `%ERRORLEVEL%` or `if errorlevel N` | `$?` | Native: `$LASTEXITCODE`; last command status: Boolean `$?` |
| Get per-stage status | CMD has no built-in `PIPESTATUS` | POSIX sh has no standard; Bash has `PIPESTATUS`/`pipefail` | No Bash `PIPESTATUS`; distinguish cmdlets/natives |
| Redirect stdout to file | `> file` | `> file` | `> file` (PowerShell stream redirection, version-dependent encoding) |
| Append stdout | `>> file` | `>> file` | `>> file` |
| Route stderr with stdout | `2>&1` | `2>&1` | `2>&1` (Error stream has special object semantics) |
| Read stdin from file | `command < file` | `command < file` | No general `< file` like CMD/Bash; use cmdlets/APIs/pipelines |
| Group commands | `( A & B )` | `( A; B )` subshell; `{ A; B; }` current shell | `& { A; B }` invokes script block; has own scope |
| Background execution | `start` or process creation, not trailing `&` | `A &` | PowerShell 6+ supports background operator `&` in its context |
| Control escaping | Typically `^` and CMD quoting | Backslash/quoting per shell | Backtick/quoting/PowerShell expression syntax |

### 18.1. `&&`/`||` in PowerShell 7+ Are Not Identical to Every CMD Case

PowerShell 7+ has **pipeline chain operators** `&&` and `||`, yet a PowerShell command's status ties to success/error streams and `$?`; natives set `$LASTEXITCODE`. CMD runs via batch parser and command/built-in `ERRORLEVEL`. **Identical symbols do not guarantee identical error contracts.**

Never copy `Get-ChildItem ... && ...` from PowerShell 7 to Windows PowerShell 5.1 expecting valid syntax. On 5.1, use `if`, `try/catch`, and appropriate status checks.

### 18.2. PowerShell Output Redirection Differs from CMD Output

PowerShell separates streams such as **Success**, **Error**, **Warning**, **Verbose**, **Debug**, and **Information**. PowerShell's `2>&1` merges Error-stream objects into the Success stream; in CMD at the shell layer, `2>&1` primarily duplicates **the stderr handle to the stdout handle** of the process.

For native executables run in PowerShell, output streams and encoding also depend on version; do not assume PowerShell's `Get-Content`, `Out-File`, or `> file` shares identical byte encoding with CMD's `echo ... > file`.

### 18.3. What to Preserve When Porting Scripts

When porting a workflow to another shell, document clearly:

1. **Condition to run the next step**: based on exit code or search result?
2. **Stdin source and stdout/stderr destinations**: is exact byte preservation required?
3. **Input limits**: plain text, JSON, Unicode, binary data, or huge lines?
4. **Paths with spaces/special characters**: which parser handles them?
5. **Producer/consumer error codes**: could a pipeline mask them?
6. **Side effects**: truncated files, modified environment, spawned processes?

Define semantics first, then rewrite using the target shell's proper APIs/syntax rather than swapping lookalike operators assuming equivalence.

## 19. CMD Limitations with Text, Unicode, and Large Data

### 19.1. Pipes Are Byte Channels, Yet Built-Ins Mostly Treat Text

Windows pipes carry arbitrary bytes, yet `echo`, `type`, `for /f`, `findstr`, and console code pages normally **apply text rules** to data. Programs may use OEM/ANSI code pages, UTF-8, or Unicode depending on version and invocation.

Thus a CMD pipeline:

```bat
type "unicode-demo.txt" | findstr /C:"READY"
```

is not a promise to preserve **every byte** of a Unicode or binary file. For files with NULs, BOMs, long lines, Vietnamese diacritics, or special characters, verify the target program and encoding.

### 19.2. Never Use Text Pipelines to Copy Binary Files

For images, archives, executables, or checksum-sensitive byte streams, never use `type file | some_text_filter` to copy or recreate data. Text tools can truncate, substitute, or reinterpret bytes. Choose binary stream APIs or copy tools guaranteeing exact byte fidelity.

### 19.3. Command-Length Limits and Parsing Limits

CMD enforces command-line length limits in common contexts; adding `PATH`, numerous filenames, and thousands of concatenated arguments can exceed limits or break parsing. Pass large lists via **config/manifest files, stdin, or structured argument-list APIs** when supported, rather than stretching `cmd /c` endlessly.

### 19.4. Logs Should Have Clear Boundaries and Separate Streams

A batch's output may be consumed as data by another program:

```bat
call "filter-lesson.cmd" | findstr /C:"MATCH_FOUND"
```

In this setup, any prompts, progress, or debug text printed to the batch's stdout goes to the consumer, breaking the protocol. Send diagnostics to stderr; for persistent logs, use a separate log file and capture source status since CMD pipelines lack a standard way to inspect every stage code.

## 20. Practice Exercises with Answers

### Exercise A — What Does `&` Do in CMD?

```bat
cmd /d /c exit /b 7 & echo AFTER
```

**Question:** is `AFTER` printed?

**Answer:** Yes. `&` chains commands sequentially **regardless** of the left side returning 7. It does not mean "run the second part in the background" like Bash `command &`.

### Exercise B — When Does `&&` Run the Right Side?

```bat
cmd /d /c exit /b 0 && echo YES
cmd /d /c exit /b 7 && echo NO
```

**Answer:** Normally `YES` prints and `NO` is skipped. CMD uses the preceding command's success/failure status to choose the branch.

### Exercise C — Why Does Fallback Run Even When A Succeeded?

```bat
cmd /d /c exit /b 0 && cmd /d /c exit /b 9 || echo FALLBACK
```

**Answer:** A returns 0 so B runs. B returns 9 so `||` triggers the `FALLBACK` branch. `A && B || C` is **not equivalent** to a strict `if/else` based solely on A.

### Exercise D — Does `if errorlevel 3` Check Equality with 3?

```bat
cmd /d /c exit /b 7
if errorlevel 3 echo MATCHED
```

**Answer:** The condition is true because `if errorlevel 3` normally checks **greater than or equal to 3**, not equal to 3. To distinguish 0, 1, 2, save the code and compare per contract or check thresholds descending.

### Exercise E — Why Can a Code Inside a Block Be Stale?

```bat
@echo off
setlocal DisableDelayedExpansion
cmd /d /c exit /b 0
(
    cmd /d /c exit /b 5
    echo Code=%ERRORLEVEL%
)
endlocal
```

**Answer:** `%ERRORLEVEL%` inside the group is normally expanded when CMD **reads the entire group** before the command returning 5 runs, so `echo` can print 0. Use controlled delayed expansion or check status outside the block when structure permits.

### Exercise F — How Do `>` and `>>` Differ?

```bat
echo A > "data-demo.txt"
echo B >> "data-demo.txt"
echo C > "data-demo.txt"
```

**Answer:** the first line writes A to the file; the second appends B; the final line **truncates old content and writes C**, leaving only C in the file. This is a **file-overwriting** test—never use important filenames.

### Exercise G — Does Stderr Automatically Enter the Stdout File?

```bat
dir "C:\DefinitelyMissingLessonDir" > "out-demo.txt"
```

**Answer:** No. `>` redirects only stdout; stderr normally still goes to the caller's console/stderr. To separate stderr, use `2> "err-demo.txt"`; to merge both, use `> "all-demo.txt" 2>&1`.

### Exercise H — Are Both `2>&1` Orders Equivalent?

```bat
dir "C:\DefinitelyMissingLessonDir" > "all.txt" 2>&1
dir "C:\DefinitelyMissingLessonDir" 2>&1 > "out.txt"
```

**Answer:** No. The first command redirects stdout to `all.txt` and then points stderr to **stdout's new destination**. The second duplicates stderr to **stdout's initial destination**, and only then redirects stdout to `out.txt`. Stderr normally stays on the console if initial stdout was the console.

### Exercise I — Redirecting One Command vs. a Whole Group

```bat
echo A > "one.txt" & echo B
(echo A & echo B) > "both.txt"
```

**Answer:** `one.txt` receives only A's output, while B prints to console. `both.txt` receives both A and B because redirection applies to the parenthesized group. Both files can be created/overwritten.

### Exercise J — Does Producer Stderr Flow into a Pipe Automatically?

```bat
dir "C:\DefinitelyMissingLessonDir" | findstr /I /C:"cannot"
```

**Answer:** Producer stderr does **not by default** become consumer stdin; normal pipes connect only producer stdout. To intentionally feed errors to the consumer, put `2>&1` on the producer before `|`, noting data and errors are then mixed.

### Exercise K — Why Can a Pipe Hide Producer Failures?

```bat
cmd /d /c exit /b 7 | more
```

**Answer:** CMD normally reflects only the final stage's status in a pipeline. `more` can handle EOF and succeed even though the first stage returned 7. CMD has no Bash `PIPESTATUS` or `pipefail`; test the producer separately if business logic requires it.

### Exercise L — Do Variable Changes Inside a Pipe Stage Return to the Parent Batch?

```bat
@echo off
setlocal
set "VALUE=parent"
echo data | (set "VALUE=child" & more)
echo %VALUE%
endlocal
```

**Answer:** Parent normally still prints `parent`. Pipeline stages can run in separate CMD processes/contexts, and changing variables inside a stage does not modify the parent batch's environment. Never use stage side effects as an inter-process communication channel.

### Exercise M — Printing a Greater-Than Sign Without Redirecting

**Requirement:** Print exact text `A > B` from a simple CMD command.

**Answer:**

```bat
echo A ^> B
```

Caret `^` escapes `>` in a normal single parse pass. Across multiple CMD layers or complex data, do not assume single-pass escaping suffices.

### Exercise N — Does `for /f` Preserve Blank Lines?

```bat
for /f "usebackq delims=" %%L in ("input-demo.txt") do echo Line read
```

**Answer:** `for /f` normally skips blank lines and has rules for comment lines/encoding. Thus it is not a parser preserving every line and byte of a file. `%%L` is batch syntax; typing directly at the prompt normally uses `%L`.

### Exercise O — Distinguishing "No Match" from Error

```bat
findstr /L /C:"READY" "input-demo.txt"
set "rc=%ERRORLEVEL%"
```

**Answer:** For `findstr`, typically 0 means match found, 1 means no match, and 2 means error. Check documentation/tests for each target tool; a nonzero code can be a valid business result ("not found") rather than a system failure.

### Exercise P — Sending Diagnostics to Stderr

**Requirement:** Print an error message without polluting the batch's stdout.

**Answer:**

```bat
1>&2 echo ERROR: Missing input
exit /b 3
```

`1>&2` attaches `echo`'s stdout to current stderr. `exit /b 3` returns a specific error code to the caller.

### Exercise Q — Should Everything Be Redirected to `NUL`?

```bat
important_tool >nul 2>&1
```

**Answer:** Only when **you intentionally discard both output and diagnostics**, while still checking the exit code if the result matters. `important_tool` in the example is a placeholder, not a real command. Hiding all errors and letting the batch proceed can make automation report false success.

### Exercise R — Does `&&` Run on Windows PowerShell 5.1?

**Answer:** No. CMD and Bash support `&&`/`||`, whereas PowerShell 7+ added pipeline chain operators with this syntax; Windows PowerShell 5.1 does not understand them the same way. In PowerShell 5.1, use conditional structures and error checks suited to cmdlets/natives.

### Exercise S — How to Read a Multi-Stage Pipeline

```bat
type "input-demo.txt" | findstr /C:"READY" | more
```

**Answer:** `type` emits file contents, `findstr` filters matching lines, `more` receives results for display. If `type` or `findstr` fails, pipeline status may reflect only the final stage; inspecting `more`'s output does not prove earlier stages succeeded.

### Exercise T — Choosing the Right Structure for a Task

**Scenario:** Run A; only if A succeeds run B; if B fails return a dedicated error code; stdout contains **data only** while logs go to stderr.

**Answer:** Use `if errorlevel` or save status after **each command**, rather than simply writing `A && B || echo fallback`. Redirect stdout/stderr per contract, send logs via `1>&2 echo ...`, and use `exit /b N` on failure. A batch with explicit control steps like section 5 and section 16 distinguishes A/B failures and keeps data clean.

## 21. Operations Checklist and Summary

Before putting a `.cmd`/`.bat` file into CI, Task Scheduler, or a team workflow, review:

1. **Use the right operator:** `&` for independent commands, `&&`/`||` when truly status-dependent, `|` when transferring data.
2. **Do not treat `A && B || C` mechanically as if/else:** if B fails, C can still execute.
3. **Classify each critical command's status:** `if errorlevel N` is a threshold comparison; code 1 may mean "no match", not a fatal error.
4. **Save exit codes immediately:** place `set "rc=%ERRORLEVEL%"` on a standalone line right after the step to check, before logs or other tests.
5. **Do not read `%ERRORLEVEL%` inside a block expecting the just-changed value:** percent expansion can occur before the block runs; use delayed expansion carefully or restructure flow.
6. **Separate stdout from stderr:** data on stdout, diagnostics on stderr. Merge with `2>&1` only if the consumer/protocol explicitly permits it.
7. **Remember redirection order:** `> file 2>&1` differs from `2>&1 > file`.
8. **Know exactly which command a redirect applies to:** redirection after `(...)` covers the whole group; redirection attached to one command affects only that command.
9. **Avoid unintended file overwrites:** `>` can truncate files before the main command runs; `>>` appends yet still requires permission/capacity control.
10. **Never treat pipeline status as producer status:** CMD has no `PIPESTATUS`/`pipefail` like Bash.
11. **Never rely on variables set inside a pipeline stage:** internal stages may run in separate CMD processes without updating the parent batch.
12. **Quote paths and validate inputs:** never concatenate untrusted data into `cmd /c` commands; watch `%`, `!`, `&`, `|`, `<`, `>`, and parentheses.
13. **Choose the right data parser:** `for /f`, `set /p`, `type`, and `findstr` are text tools with limits on Unicode, blank lines, and binary data.
14. **Verify all three outcomes independently:** stdout content, stderr content, and batch or native process exit code.
15. **Test error branches with safe commands:** `cmd /d /c exit /b N` is far better than breaking real data.
16. **Exit batches deliberately:** use `exit /b N` per contract, never accidentally closing the user's terminal or reporting false success.

**Conclusion:** CMD has three collaborating yet non-interchangeable layers: **command chaining** governs execution order/conditions, **redirection** governs stream sources/destinations, and **pipelines** connect data between commands. A reliable batch must understand all three, check status at the right time, and keep data streams clean. This also forms the foundation for contrasting Bash and PowerShell when automating tasks on Windows.

### Technical References

- [Microsoft Learn — cmd](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/cmd).
- [Microsoft Learn — Using command redirection operators](https://learn.microsoft.com/en-us/troubleshoot/developer/visualstudio/cpp/language-compilers/redirecting-error-command-prompt).
- [Microsoft Learn — if](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/if).
- [Microsoft Learn — exit](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/exit).
- [Microsoft Learn — call](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/call).
- [Microsoft Learn — set](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/set_1).
- [Microsoft Learn — setlocal](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/setlocal).
- [Microsoft Learn — for](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/for).
- [Microsoft Learn — findstr](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/findstr).
- [Microsoft Learn — type](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/type).
- [Microsoft Learn — more](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/more).
- [Microsoft Learn — where](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/where).
- [Microsoft Learn — about_Pipelines (PowerShell)](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_pipelines).
- [Microsoft Learn — about_Pipeline_Chain_Operators](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_pipeline_chain_operators).
- [GNU Bash Manual — Pipelines](https://www.gnu.org/software/bash/manual/html_node/Pipelines.html).
- [GNU Bash Manual — Lists of Commands](https://www.gnu.org/software/bash/manual/html_node/Lists.html).
