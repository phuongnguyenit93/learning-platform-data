# Multi-Pass Parsing Risks When Nesting CMD with Other Shells

> **Chapter:** CMD and Batch
>
> **Module:** `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` — Master the command-line environment via shells, paths, quoting, environment variables, I/O streams, pipelines, and exit codes. Practice writing scripts, controlling processes, configuring PATH, and distinguishing Bash from PowerShell for safe, testable automation.

A PowerShell script accepts a user-selected path and concatenates it into `cmd.exe /c "some-tool ..."`; the command works fine when the path is `C:\Data\report.txt`, yet fails if it contains spaces, `%`, `!`, `&`, quotes, or parentheses. Sometimes it even executes **an extra command** the developer never intended to invoke. A Python script can hit the exact same failure if someone switches from `subprocess.run([exe, arg], shell=False)` to `shell=True` merely to "fix a command-not-found error".

The problem lies in **multiple parsing layers**. One shell parses the initial statement to produce arguments. If that argument becomes **command code** handed to `cmd.exe /c`, CMD parses it again: recognizing `&`, `|`, `>`, `<`, `&&`, `||`, parentheses, expanding `%VARIABLE%`, and processing `!VARIABLE!` when delayed expansion is enabled. Batch files add extra parsing contexts such as `call` and `for /f`. Proper quoting or escaping at the **outer layer** does not automatically keep data safe inside the **inner layer**.

This lesson shows how to identify each layer, prove which parts are **code** and which are **data**, understand why there is no "single quote-adding formula" for every combination of CMD nested with PowerShell/Bash/Python/Node.js/CI, and move to cleaner interfaces: **invoking executables directly, passing bounded arguments, or using APIs, files, and `stdin` by contract**.

Safe examples use only `echo`, `ver`, temporary variables, hypothetical files, and observation tools. There is no need to delete files, edit the Registry, change permissions, download scripts, or run untrusted code to understand the bug.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the difference between **single-pass parsing** and **re-parsing** when one shell calls another shell.
2. Trace the path from PowerShell/Bash/Python to `cmd.exe`, and then to `.bat`/`.cmd` or `.exe`.
3. Distinguish **data strings** from **command-code strings** at every layer.
4. Recognize characters significant to CMD: `&`, `|`, `<`, `>`, `^`, `"`, `(`, `)`, `%`, and `!` in context.
5. Understand why PowerShell quotes do not automatically protect contents once CMD parses again.
6. Distinguish **PowerShell argument passing** from **CMD command-text parsing**.
7. State the differences among `cmd.exe /c`, `/k`, `/d`, `/s`, and `/v:on`.
8. Understand percent expansion, delayed expansion, and `(...)` block rules in batch.
9. Recognize why `call` can trigger an extra pass of expansion.
10. Understand that `for /f ... in ('command')` can run a command through another CMD.
11. Analyze risks when passing data containing `%NAME%`, `!NAME!`, quotes, or `&`.
12. Distinguish invoking an `.exe` executable directly from invoking a `.cmd`/`.bat` wrapper.
13. Know the limitations of PowerShell `--%`, `Start-Process -ArgumentList`, and manual escaping.
14. Invoke native programs directly from PowerShell via `& $exe @args` when appropriate.
15. Invoke executables via Python `subprocess.run([...], shell=False)` and Node.js `spawn(file,args)` when CMD is unnecessary.
16. Choose filesystem APIs over `cmd /c dir`, `copy`, `del` when the goal is data handling.
17. Use contract-bound files/`stdin` instead of embedding untrusted data in command strings.
18. Capture exit codes accurately via `$LASTEXITCODE`, `ERRORLEVEL`, `returncode`, or process exit status.
19. Design labs to observe multi-layer parsing without causing side effects.
20. Write a checklist against command injection in Windows task automation.

## 2. When Does Multi-Layer Parsing Happen?

An example invoking a native executable directly from PowerShell:

```powershell
$exe = 'C:\TrustedTools\reader.exe'
$path = 'C:\Reports\annual report.csv'

& $exe '--input' $path
```

Here PowerShell parses its own syntax and passes the argument values to the executable. Then the **target application** interprets the `--input` option and the path. There does not need to be a CMD shell in between.

Another example:

```powershell
& $env:ComSpec '/d' '/c' 'echo Hello'
```

PowerShell invokes the **CMD executable**, and the value after `/c` becomes **command text** that CMD must parse again. If that text contains dynamic data, that data risks turning into **CMD command syntax**.

The core difference is not "whether PowerShell or CMD is better", but **whether the argument continues to be treated as data**, or has become source code for another parser to execute.

## 3. Parsing Layer Diagram

```mermaid
flowchart TD
    U["Initial value\npath / name / input"] --> O["Outer shell or application\nPowerShell / Bash / Python / CI"]
    O --> D{"Target invocation style?"}
    D -->|"Direct executable + args"| EX["Native executable\nown option parser"]
    D -->|"Command string for cmd /c"| CMD["CMD parses again\n%, !, ^, &, |, <, >, quotes"]
    CMD --> B{"Next target?"}
    B -->|".exe"| EX
    B -->|".bat / .cmd"| BAT["Batch parser\nblocks, for, call, expansion"]
    BAT --> EX
    EX --> R["Interpreted data\nand exit code"]
```

From the diagram, **the same `$inputPath` variable can pass through different rules** depending on how the application launches the process.

### Key Diagnostic Question

At **each arrow**, ask: "Is this value still an argument element, or has it been placed inside a **string containing code** for another parser to interpret?"

## 4. Which Special Characters Does the CMD Parser Have?

Inside command text processed by CMD, these characters can carry syntactic roles:

| Character/construct | Role in CMD context |
| --- | --- |
| `&` | Separates commands. |
| `&&` | Runs the following command if the preceding command succeeded per status. |
| `||` | Runs the following command if the preceding command failed per status. |
| `|` | Creates a pipeline between commands. |
| `>` and `>>` | Redirects stdout to a file, overwriting or appending. |
| `<` | Redirects stdin from a file. |
| `2>&1` | Redirects stderr to stdout's destination per evaluation order. |
| `(` and `)` | Groups commands, conditionals, and blocks. |
| `^` | CMD escape character in many contexts. |
| `"` | Participates in handling spaced strings and how CMD passes command text. |
| `%NAME%` | Expands environment variable per percent-expansion rules. |
| `!NAME!` | Expands variable when delayed expansion is enabled. |
| `%%F` | `for` loop variable inside batch files. |

**Note:** Exact rules depend on whether the token is inside **quotes**, parenthesized blocks, batch files, interactive command lines, delayed expansion, `call` layers, and parser pass count. There is no "escape every character once and be done" list applicable to everything.

## 5. Observing a `&` Interpreted by CMD as Syntax

In **CMD**:

```cmd
echo FIRST & echo SECOND
```

CMD receives two internal commands and normally prints:

```text
FIRST
SECOND
```

This example is harmless yet shows clearly: `&` is **control syntax**, no longer a data character.

Conversely, if a real executable receives `FIRST & SECOND` through a properly passed argument, the executable itself decides how to use that string. An app reading text does not necessarily interpret `&` as a command separator.

### Lesson

Data containing `&` is not "malicious" by itself. **Putting that data into CMD's source-code position** is what creates the risk.

## 6. Testing One `cmd /c` Call from PowerShell

In PowerShell on Windows:

```powershell
& $env:ComSpec '/d' '/c' 'echo FIRST & echo SECOND'
$rc = $LASTEXITCODE
Write-Output "CMD exit: $rc"
```

The PowerShell statement contains a string `'echo FIRST & echo SECOND'`; PowerShell does not treat `&` **inside that string literal** as a call operator. However, CMD receives **the string's contents** and interprets `&` as a command separator.

That is **multi-pass parsing**.

### Why Do Single Quotes Stop Protecting Once Reaching CMD?

Single quotes are **PowerShell syntax** to create a string. They are not automatically translated into an intact protection wrapper for CMD command text. Upon reaching CMD, the target sees **the value's content**, not a promise to "keep every character literal" from the prior shell.

## 7. Data and Code Must Have Clear Boundaries

A clean API looks like:

```text
executable + ["--input", <path value>]
```

where `<path value>` is **one argument**.

A risky API looks like:

```text
cmd.exe /c + "program --input " + <path value>
```

because data gets concatenated into **a complete command line**.

### Protective Principles

- Never build command text from untrusted data when an `argv` API exists.
- Never use `Invoke-Expression` or `shell=True` merely to preserve spaces.
- Never assume an outer shell's quotes/escapes remain valid after an inner shell re-parses.
- If a shell must be used, keep command text a **program-controlled constant** and pass inputs through a separate data channel.
- If a tool only accepts command text, determine exact rules of **every layer**, validate inputs per contract, and treat it as high risk.

## 8. PowerShell Parses the String First, CMD Parses Its Contents Next

Example:

```powershell
$label = 'monthly report'
$commandText = "echo $label"

& $env:ComSpec '/d' '/c' $commandText
```

PowerShell:

1. Expands `$label` inside the double-quoted string.
2. Produces the string `echo monthly report`.
3. Invokes `cmd.exe` with `/d`, `/c`, and the command text.

CMD then:

1. Receives the command text.
2. Interprets it as a CMD command.
3. Executes built-in `echo`.

**When `$label` comes from an untrusted source**, string concatenation can turn text into CMD syntax. You do not need any dangerous payload to see the risk from the `&` example in the previous section.

## 9. At Which Layer Does Quoting Take Effect?

Compare three forms:

```powershell
# A. A PowerShell string, then handed to CMD to parse.
$line = 'echo A & echo B'
& $env:ComSpec '/d' '/c' $line
```

```powershell
# B. Two arguments to a native executable (if executable exists).
& $exe '--name' 'A & B'
```

```powershell
# C. A data value used via a PowerShell API.
$value = 'A & B'
Write-Output $value
```

In A, CMD treats `&` as syntax. In B, the intent is passing `A & B` directly to the executable; there is no CMD in the middle **if `$exe` is truly a direct binary**. In C, only a PowerShell string is handled.

**Never declare a quoted string safe without checking the next parser.**

## 10. Multiple Parse Modes Even Inside CMD Alone

CMD is not a pure single-pass parser. Distinguish:

- Parsing a simple **command line**.
- Parsing a **compound command** in `(...)`.
- Expanding **percent variables** `%NAME%`.
- Expanding **delayed variables** `!NAME!` when enabled.
- Processing `^` in different contexts.
- Using `call`, which can trigger extra expansion.
- Passing code through nested `cmd /c` layers.
- Executing a pipeline stage in another CMD.
- Executing backquoted commands in `for /f`.

Therefore, even when a command **never calls PowerShell/Bash**, a batch file can still fail due to **multiple interpretation passes**.

## 11. `%VARIABLE%`: A Source of Unexpected Changes

CMD example:

```cmd
echo %OS%
```

CMD expands `%OS%` to the matching environment value if set.

In PowerShell:

```powershell
& $env:ComSpec '/d' '/c' 'echo %OS%'
```

PowerShell keeps `%OS%` as text inside the single-quoted string; CMD **still expands it** when parsing.

### When Data Contains Percent Signs

If a user-supplied name or path contains a `%NAME%`-shaped sequence, CMD can treat it as a variable reference during an applicable parse pass. Outcomes can include:

- Losing part of the data.
- Substitution with an environment value.
- Altered argument boundaries after expansion.
- Behavior differing between laptops and CI due to different environments.

The danger is that **a value validated in the outer shell** is no longer intact by the time it reaches the target program.

## 12. `%%` in Batch Is Not a Universal Escape Across All Layers

In batch files, `%%F` is normally `for` loop variable syntax:

```bat
@echo off
for %%F in (*.txt) do echo %%F
```

In interactive CMD, `%F` is normally used:

```cmd
for %F in (*.txt) do @echo %F
```

Meanwhile, `%NAME%` is environment-variable expansion. These are **context-dependent rules**; you cannot simply replace every `%` with `%%` and expect safety as command text traverses PowerShell → CMD → batch → `call`.

### Proper Contract

If an application must pass a literal `%` to an executable, prefer **bypassing the CMD parser**. If it must pass through a batch file, explicitly document which argument/variable/file carries it and test `%` along the actual path.

## 13. `!VARIABLE!`: Delayed Expansion

In batch, you can enable:

```bat
@echo off
setlocal EnableDelayedExpansion
set "LAB_STATUS=before"

(
    set "LAB_STATUS=after"
    echo Delayed: !LAB_STATUS!
)

endlocal
```

`!` signs are used when delayed expansion is active.

### Risk to Real Data

A filename containing `!` or a data string shaped like `!NAME!` can be altered when passing through a batch with delayed expansion enabled. Data can **lose exclamation marks or be modified** in specific CMD contexts.

Do not enable `EnableDelayedExpansion` for every line handling arbitrary input assuming quotes will always keep data intact.

## 14. Percent Expansion Inside `(...)` Blocks

A pattern worth testing:

```bat
@echo off
setlocal DisableDelayedExpansion
set "LAB_STATE=old"

(
    set "LAB_STATE=new"
    echo Percent inside block: %LAB_STATE%
)

echo Percent after block: %LAB_STATE%
endlocal
```

Because CMD parses **the entire block** before executing individual commands, `%LAB_STATE%` inside the block may already have been replaced with `old`, even though the `set` line right before `echo` updated the value.

**CMD is not slow to update variables**; this is a consequence of **parsing/expansion timing**.

For batches needing updated state inside a block, delayed expansion can be considered, provided data containing `!` is handled per contract.

## 15. `^`: Escape Character Consumed Across Layers

In CMD, caret `^` is normally used to escape syntactically significant characters in certain contexts.

Example run **directly in CMD**:

```cmd
echo A ^& B
```

under normal conditions prints a single line with a literal `&` instead of running a second command.

However, if command text is passed to **a child CMD** to parse again, the required number and placement of carets can change: **one layer already consumed the caret during interpretation**, so the next layer no longer sees the same representation.

### Do Not Assume "Double Caret Is Enough"

Users sometimes test adding `^^`, `^^^^`, or more carets until a small example works. That approach becomes unmaintainable once quotes, blocks, pipelines, `call`, or dynamic data appear.

**Preferred solution:** Eliminate unnecessary CMD layers, pass data separately, or use APIs/files/stdin. Only write multi-layer escaping when unavoidable, input scope is tightly bounded, and integration tests cover the exact invocation path.

## 16. Double Quotes Are Not Like PowerShell Single Quotes

In PowerShell:

```powershell
'hello world'
"hello world"
```

are both string-literal syntaxes, though only double-quoted strings normally interpolate variables.

In CMD, single quotes do **not** act as string delimiters like PowerShell/Bash:

```cmd
echo 'hello world'
```

normally prints the single quotes as ordinary data characters.

### Consequences When Nesting Shells

If a PowerShell wrapper constructs a single-quoted string aiming to "quote for CMD", CMD does not respect those boundaries the way PowerShell did.

**Never copy quoting syntax from one shell to another.** Correctness must be evaluated against **the shell actually parsing that text**.

## 17. `cmd.exe /c` and `/k`: Command Text, Not Safe `argv`

In CMD/PowerShell:

```powershell
& $env:ComSpec '/d' '/c' 'echo hello'
```

`/c` tells CMD to **execute the command and exit**.

```powershell
& $env:ComSpec '/d' '/k' 'echo hello'
```

`/k` tells CMD to **keep the session open after the command**, unsuitable for unattended automation.

### Why Is `/d` Helpful?

`/d` disables executing CMD **AutoRun commands** in startup mechanisms where applicable. It reduces reliance on unwanted startup configuration in CI runs, yet **does not disable CMD parsing steps** or protect dynamic data from injection.

## 18. `cmd /s /c`: Quote Handling Has Another Mode

CMD also has option `/s`, which alters quote handling when using `/c` or `/k` per rules documented for `cmd`.

Illustrative structure:

```text
cmd.exe /d /s /c <command-text>
```

### Things to Remember

- `/s` does not "enable safe mode".
- It does not convert a command string into an argument array.
- Depending on how the command string is quoted, CMD may **strip or preserve** outer boundary quotes per matching rules.
- When both the executable path and arguments contain spaces/quotes, test explicitly on target Windows.
- Never apply "just wrap in another pair of outer quotes" to every nested invocation.

If CMD grammar is not needed, skip `/c`/`/s` altogether; invoking the executable directly is simpler.

## 19. `cmd /v:on`: Adding Another Expansion Mechanism

CMD has `/v:on` or `/v:off` options to control delayed expansion.

Display-only example:

```cmd
cmd.exe /d /v:on /c "echo Delayed expansion enabled"
```

With input containing `!`, enabling delayed expansion can change how CMD treats the data. Thus when an outer shell calls CMD with `/v:on`, you must also account for **`!VARIABLE!` rules** alongside `%VARIABLE%`.

### Avoid Using Options as a "Bug-Suppression Trick"

Disabling delayed expansion helps preserve `!` in some contexts, yet does not handle `&`, `|`, `%`, and quotes. Enabling delayed expansion fixes some parse-time block variable bugs yet introduces new data risks.

**Choose based on batch contents and test representative data**, rather than toggling blindly.

## 20. `call`: Can Trigger an Extra Expansion Pass

In batch, `call` invokes another batch or subroutine and returns to the caller. Yet in certain constructs, especially when `call` precedes command text, CMD can perform **an extra expansion pass**.

Explanatory example only:

```bat
@echo off
setlocal
set "LAB_WORD=hello"
call echo %%LAB_WORD%%
endlocal
```

In normal batch context, this idiom exploits the extra expansion pass to retrieve the variable's value.

### Why Worry When Data Is Dynamic?

If string parts come from untrusted input, the extra parse pass can turn characters preserved as data in the first pass into active syntax. This is one reason never to construct **dynamic command text** and pass it through `call`.

**Never use `call` as an `eval` function to "expand variables one more time".** Use `call :subroutine` for intentional control flow, passing data under contracts that prevent turning into commands.

## 21. `call :label` Differs from Calling `call` with a Dynamic Command String

A simple batch subroutine:

```bat
@echo off
setlocal DisableDelayedExpansion
call :ShowMessage
exit /b 0

:ShowMessage
echo Hello from batch subroutine.
exit /b 0
```

Here `call :ShowMessage` specifies a **static label** controlled by the author; no user-entered text is used to build a dynamic command.

### Design Policy

- **Branch and subroutine names** should come from trusted code.
- **Data values** are passed through parameters/variables per clear contracts.
- If data contains `%` or `!`, test exactly how parameter expansion behaves.
- Never place unvalidated data into label names, dynamic `call` targets, or command lines after `cmd /c`.

Note: Batch parameter handling still has its own expansion rules. Using static subroutines does not make all inputs safe if values are later concatenated into another command.

## 22. `for /f ... in ('command')`: CMD-Style Command Substitution

A common batch construct:

```bat
@echo off
for /f "delims=" %%L in ('ver') do echo %%L
```

In `for /f`, the command inside single quotes can execute via a command processor, with output read line by line. That introduces another **command-text execution path**, unlike reading a literal file.

### Risks

- If the inner command is assembled from dynamic input, the parser can interpret metacharacters.
- Output splits by lines/tokens per `for /f` options, potentially losing information if the contract mismatches.
- The producing command's exit code does not automatically become a reliable status for the loop.
- Code pages/encodings affect text.
- Filenames containing spaces, quotes, `&`, or `!` can break if injected back into commands.

**Never use `for /f` output as a transport for arbitrary bytes of data across shells.**

## 23. Pipelines Also Create Separate Execution Contexts

In CMD:

```cmd
echo Hello | findstr.exe /C:"Hello"
```

CMD parses `|` as a pipeline, routing left stdout to right stdin. Pipeline sides can execute under **child CMDs**, especially when built-ins or command groups appear.

If the left side runs:

```cmd
set "LAB_PIPE=changed" | findstr.exe /C:"changed"
```

you should not expect the parent CMD's variable to change after the pipeline.

### Lesson on State

Pipelines pass **data through streams**, not updates to parent environment/CWD. If a result must return to the caller, use APIs, contract-bound stdout, or data files, rather than child-shell side effects.

## 24. Nesting Too Many `cmd /c` Layers Complicates Quoting

You may encounter chains like:

```text
PowerShell
  -> cmd.exe /c
     -> cmd.exe /c
        -> wrapper.cmd
           -> executable.exe
```

At every layer, quotes/escapes can be processed, command text reassembled, `%VAR%` or `!VAR!` expanded at different times, and each process has its own environment/CWD.

**Warning sign:** Code has a string with dozens of quotes/carets, fixed only by trial-and-error, with no tests for empty input, spaces, `%`, `!`, `&`, newlines, and exit codes.

Prefer **eliminating at least one shell layer**, replacing batch wrappers with direct executables or APIs, and measuring what the target program actually receives.

## 25. PowerShell `&` and Direct Executable Invocation

If `$exe` is a trusted native `.exe` executable:

```powershell
$exe = 'C:\TrustedTools\reader.exe'
$argumentValues = @(
    '--input'
    'C:\Work Folder\data & notes.txt'
    '--format'
    'json'
)

& $exe @argumentValues
$rc = $LASTEXITCODE
```

The intent is passing **four arguments**. `&` inside the path is **data** inside one argument element, not CMD syntax, because no `cmd /c` sits in between.

### Practical Limitations

- The executable at the example path may not exist.
- PowerShell 7.3+ has improved native argument passing for empty strings/embedded quotes; Windows PowerShell 5.1 has historical differences.
- If `$exe` points to `.cmd`/`.bat`, argument-handling semantics can revert to CMD and must be re-tested.
- The target app still interprets its own options, including strings starting with `-`.

Even so, direct invocation **eliminates an unnecessary CMD parser** and is usually the right starting point.

## 26. Array Splatting Is Not Concatenating a Command String

Right direction for direct executables:

```powershell
$argsForTool = @('--name', 'Mai Nguyen', '--mode', 'check')
& $exe @argsForTool
```

Not equivalent to:

```powershell
$line = $argsForTool -join ' '
& $env:ComSpec '/d' '/c' "some-tool $line"
```

The second approach:

- Destroys array element boundaries.
- Hands CMD command text to re-parse.
- Makes values with spaces, quotes, `%`, `&`, or `!` hard to control.
- Adds dependencies on `PATH` and CMD's parser.
- Creates command injection risks if dynamic data is untrusted.

**Never use `-join ' '` as a "safe argv serializer".** An argument list and a shell command line are two distinct data structures.

## 27. PowerShell 7.3+: Native Argument Passing Modes

Starting in PowerShell **7.3**, the preference variable:

```powershell
$PSNativeCommandArgumentPassing
```

supports three modes:

| Mode | Meaning |
| --- | --- |
| `Legacy` | Historical behavior with caveats around empty args/embedded quotes. |
| `Standard` | New mechanism preserving argument boundaries better. |
| `Windows` | New mechanism, falling back to legacy for specific executables and extensions like `.cmd`/`.bat`. |

Modern defaults are typically `Windows` on Windows and `Standard` on Linux/macOS. **Windows PowerShell 5.1** does not have this preference variable.

### Why Does This Matter for Multi-Parsing?

Even when PowerShell passes arguments cleanly to `cmd.exe`, **CMD still has its own parser**. Setting `Standard` does not turn command text inside `/c` into literal data or eliminate `.cmd` rules.

For scripts targeting multiple versions, check `$PSVersionTable.PSVersion`, actual target executable type, and mode before relying on specific behavior.

## 28. PowerShell `--%`: Stops Some PowerShell Parsing, Does Not Stop CMD

The stop-parsing token:

```powershell
--%
```

is supported by PowerShell in **native invocation contexts on Windows**. It can help pass certain parentheses or special characters to Windows utilities without PowerShell evaluating them as expressions.

### Key Limitations

- It affects **PowerShell's parser**, not CMD rules downstream.
- `%ENVVAR%` has special environment-expansion exceptions inside stop-parsing regions.
- You cannot use `$PowerShellVariable` after `--%` with normal string interpolation.
- It does not make untrusted data safe for CMD `/c`.
- It does not behave identically across all PowerShell versions/OSes.

**Never treat `--%` as an "anti-injection switch".** When CMD receives a command string, CMD still parses it.

## 29. `Start-Process` Does Not Preserve All Argument Boundaries Automatically

Some scripts switch from:

```powershell
& $exe @argsForTool
```

to:

```powershell
Start-Process -FilePath $exe -ArgumentList $argsForTool -Wait
```

assuming `ArgumentList` is always an intact **`argv` array**.

In PowerShell, `Start-Process -ArgumentList` documentation notes that multiple elements in a string array can be **joined into a single string**, separated by spaces, when passed to process startup. Thus spaced paths, empty arguments, or embedded quotes still require explicit handling.

### Guidance

- When running an executable synchronously, prefer `& $exe @args` if appropriate.
- When `Start-Process` is needed, read the cmdlet's and app's quoting contracts and test actual received arguments.
- In modern .NET, `ProcessStartInfo.ArgumentList` has its own semantics; **do not confuse** it with PowerShell's `-ArgumentList`.
- If the target is `.cmd`, all CMD grammar issues still apply.

## 30. Calling `.cmd`/`.bat` from PowerShell Differs from Calling `.exe`

A script may call:

```powershell
& 'C:\Tools\build.cmd' 'C:\Work Folder'
```

PowerShell recognizes the target is a batch/command script and the Windows/CMD mechanism participates in execution. This no longer follows the same path as an `.exe` binary receiving arguments via C/Win32 runtimes.

Paths containing `&`, `%`, `!`, quotes, or spaces must be **tested against the batch itself**. Never take test results from:

```powershell
& 'C:\Tools\build.exe' @argsForTool
```

and assume:

```powershell
& 'C:\Tools\build.cmd' @argsForTool
```

receives identical data across every version/mode.

### When Possible, Call the Executable Directly

Many tools ship both a `.cmd` wrapper and an `.exe` binary. If the contract permits calling the binary directly, that **eliminates the CMD layer**. Still, check whether the wrapper sets vital environment variables or working directories; never bypass a wrapper while accidentally dropping required startup conditions.

## 31. Python `subprocess`: Argument Arrays and `shell=False`

When Python needs to invoke a native `.exe` directly:

```python
import subprocess

exe = r"C:\TrustedTools\reader.exe"
path = r"C:\Work Folder\data & notes.txt"

completed = subprocess.run(
    [exe, "--input", path],
    shell=False,
    check=False,
    capture_output=True,
    text=True,
)

print("exit_code:", completed.returncode)
```

This example cannot run if `reader.exe` does not exist; its purpose is illustrating the API.

### Why Is This Usually Better Than a Command String?

- Python accepts a separate **argument list**.
- Avoids requiring CMD to parse a dynamic command string when the target is truly a direct executable.
- Data containing `&` does not become a CMD command separator.
- Exit code is accessed via `returncode`.
- `timeout=` can bound wait duration per `subprocess.run`'s contract.

### Important Caveat on Windows

Python documentation warns that `.bat`/`.cmd` batch files can be processed by the OS via the system shell **even with `shell=False`** in certain situations. Therefore, **never treat `shell=False` as an absolute guarantee for batches**. To eliminate the CMD parser, call a **real native executable** or an alternative API.

## 32. Why Is `shell=True` in Python a Major Change?

A commonly seen pattern:

```python
# DO NOT use with untrusted dynamic strings.
command = "some-tool --input " + user_path
# subprocess.run(command, shell=True)
```

With `shell=True`, the string is handed to **the shell** to parse per OS rules. On Windows that is normally CMD, unlike Bash/Linux shells.

This changes the meaning of special characters and adds risks:

- Command injection if data turns into syntax.
- Quoting/escaping must match the new shell.
- Exit status may reflect the shell wrapper.
- Environment and working directory gain another inheritance layer.
- Behavior is hard to reproduce across Windows and Unix-like systems.

**Never add `shell=True` just to fix "file not found" or spaced paths.** Fix the executable path, argument passing, and `PATH`/`PATHEXT` first.

## 33. Python: Use Filesystem APIs Instead of `cmd /c dir`

If a Python application's goal is listing files:

```python
from pathlib import Path

root = Path(r"C:\Work Folder")

if not root.is_dir():
    raise RuntimeError("Directory does not exist")

for entry in root.iterdir():
    print(entry.name)
```

No need to run:

```text
cmd.exe /c dir <user-selected-directory>
```

Advantages:

- Independent of locale/language-specific `dir` output.
- No command-text concatenation needed.
- No CMD process spawned.
- Paths remain **filesystem data**, not shell source code.
- Explicitly handles permissions, encoding, symlinks, and exceptions.

This principle applies broadly: **when an API exists for a task, prefer the API over nesting shells**.

## 34. Node.js `spawn` and `exec` Serve Different Goals

In Node.js:

```javascript
const { spawn } = require("node:child_process");

const child = spawn(
  "C:\\TrustedTools\\reader.exe",
  ["--input", "C:\\Work Folder\\data & notes.txt"],
  { shell: false }
);

child.on("error", (error) => {
  console.error("Failed to start:", error.message);
});

child.on("close", (code) => {
  console.log("Exit code:", code);
});
```

This is an **illustrative pattern** with a hypothetical executable.

When `spawn(file,args,{shell:false})` executes a **real executable**, each element in `args` passes via process creation without a developer-built CMD `/c` string.

### Conversely, `exec(command)`

Node.js `exec()` accepts a **command string** and runs through a shell by default per its contract. If that command string is built from user data, CMD parsing risks arise on Windows.

**For `.bat`/`.cmd` on Windows**, handle separately per Node/runtime rules; do not assume all batch files execute like `.exe` under `shell:false`.

## 35. Bash, Git Bash, and WSL: Same Data, Different Parsers

A call in Bash:

```bash
printf '%s\n' 'A & B'
```

uses Bash syntax: single quotes protect `&` from the Bash parser.

Yet if Bash builds command text to send to CMD:

```text
Bash
  -> cmd.exe /c <dynamic command string>
```

CMD can still interpret `%VAR%`, `&`, `^`, `!`, and quotes per CMD rules.

### Path Issues

- Bash uses `/` and different escape rules than CMD.
- Windows paths use `\`, spaces, and drive colons `:`.
- Git Bash/MSYS2 can **convert paths/arguments** in certain cases when calling Windows programs.
- WSL has its own interoperability and path-translation rules.
- A string valid in Bash **is not guaranteed** to be a valid Windows path for CMD.

Never fix things by blindly swapping `\` to `/`. Specify target OS explicitly and let contract-defined path tools convert paths.

## 36. Bash `-c` and PowerShell `-Command` Also Re-Parse

The risk is not unique to CMD.

General patterns:

```text
application -> bash -c "<command text>"
application -> pwsh -Command "<PowerShell code>"
application -> cmd.exe /c "<CMD code>"
```

In all three, an outer app turns **a string into command code** for another parser. Yet special characters, quoting, and expansion **differ**:

| Shell receiving code | Signature syntax elements |
| --- | --- |
| Bash `-c` | `$VAR`, `$(...)`, `;`, `&`, `|`, quotes, globbing. |
| PowerShell `-Command` | `$variable`, `$(...)`, `;`, `&`, `|`, scriptblock, quotes. |
| CMD `/c` | `%VAR%`, `!VAR!`, `^`, `&`, `|`, `>`, quotes, `(...)`. |

**Choose the right shell and avoid dynamic command text.** Never rely on Bash escaping rules to protect a string that will be executed by CMD.

## 37. PowerShell `-File` Differs from `-Command`

When a scheduler or app wants to run a **controlled PowerShell script**, the pattern:

```text
pwsh.exe -NoProfile -NonInteractive -File C:\Jobs\Report.ps1 -InputPath ...
```

is usually better than concatenating:

```text
pwsh.exe -Command "<dynamic PowerShell code containing input>"
```

- `-File` points to a known script file and passes parameters per contract.
- `-Command` receives **code** for PowerShell to parse.
- Both still require proper quoting in the **outer shell** and validation of paths/scripts.
- If `-File` is passed by concatenating into **a CMD `/c` string**, multi-layer risks return.

Never treat `-EncodedCommand` as "injection protection": it is still **decoded and executed PowerShell code**, not data-only transport.

## 38. Why Don't Base64/Encoding Automatically Turn Code into Data?

Sometimes a system encodes command text to avoid quoting issues in transit. Once decoded, the inner parser still receives a **command-code string**.

Conceptual flow:

```text
user input
   -> concatenated into command
   -> encoded
   -> sent to shell
   -> decoded
   -> parsed and executed as code
```

Encoding only alters **byte/text representation**; it does not revoke permission to interpret text as code.

If the initial value was untrusted and injected into source code before encoding, the flaw remains once decoded.

**Never confuse encoding with validation, quoting, or sandboxing.**

## 39. `.bat` and `.cmd` Files: Passing `%1`, `%*` Requires Checking Context

A batch receiving parameters may use:

```bat
@echo off
echo First argument: %1
echo All arguments: %*
```

Yet `%1` can include caller-supplied quotes, and `%~1` strips surrounding quotes per batch syntax. `%*` represents argument text per CMD rules; it is **not an object array** preserving boundaries like an API.

### Scenarios to Test

- A path with spaces.
- Empty arguments.
- Values containing `"`.
- Values containing `%` and `!`.
- Values with `&`, `|`, `(`, `)`.
- A `.cmd` target calling an `.exe` downstream.
- Batches using `call` and delayed expansion.

No formula of "just put `%~1` everywhere" guarantees arbitrary values pass intact through every layer.

## 40. `set "NAME=value"`: Quotes Around Assignments Are Not Universal Quoting

In batch, the pattern:

```bat
set "LAB_MODE=demo"
```

avoids trailing spaces on values and clarifies the assignment.

However:

```bat
set "LAB_MODE=%SOME_INPUT%"
```

still undergoes **percent expansion**, and the substituted value can contain characters/sequences causing issues in later parse contexts, especially with `call`, delayed expansion, dynamic commands, or blocks.

### Do Not Confuse Its Purpose

- `set "NAME=value"` **assigns a CMD variable** cleanly under suitable conditions.
- It **does not encode data** into a safe format.
- It does not provide an arbitrary binary argument channel.
- It does not remove risk when later running `cmd /c "some-command %NAME%"`.

Never treat a safe assignment at **the current step** as proof that every **later use** is also safe.

## 41. `PATH`, `PATHEXT`, and Executable Names Add Extra Risk

When a script nests CMD, it may use only a short name:

```cmd
some-tool.exe
```

CMD must locate the executable using the environment and lookup rules, including `PATH`, `PATHEXT`, and current location depending on context.

An outer shell may have modified `PATH`. The child CMD inherits that environment, so it may pick **a different file** than when you run manually in a terminal.

### Controls

- Use **trusted absolute executable paths** for critical tasks.
- Verify who has write access to directories containing executables.
- Never let user data dictate entire command names/paths arbitrarily.
- Verify versions/signatures/hashes per policy.
- If genuinely using CMD, consider `/d` to avoid unwanted AutoRun startup effects.
- Never rely on `where.exe` to verify built-in commands.

**Multiple parsing and command resolution** are two risk layers that can strike together.

## 42. `ComSpec` Is Not an Unconditional Trust Anchor

In PowerShell on Windows, you often see:

```powershell
$env:ComSpec
```

pointing to the Windows command interpreter, e.g., `C:\Windows\System32\cmd.exe`.

However, that is still **an environment variable** that can be reassigned in some environments. If a script runs with sensitive privileges and must be sure which executable is used, rely on trusted OS path selection and verify the target rather than letting untrusted environment variables decide.

Observation example:

```powershell
Write-Output $env:ComSpec
Get-Command -All cmd.exe
```

Read-only. Output alone does not prove the target file hasn't been tampered with or that the system is secure.

## 43. Outer and Inner Shells Can Have Different CWDs

A job running:

```text
PowerShell process at C:\Jobs
    -> cmd.exe /c ...
        -> wrapper.cmd
            -> tool.exe
```

Each process has an initial working directory set by its caller and runtime. A `cd` inside child CMD **does not alter the parent PowerShell's CWD**.

Risks:

- Relative paths resolve against an unexpected directory.
- `cmd /c` resolves a file in an untrusted current directory.
- A batch uses `%CD%` while the caller expects the script directory.
- Works in terminal, fails in Task Scheduler/CI with a different CWD.
- Spaced data paths get concatenated wrongly across layers.

**Solution:** Pass absolute paths for executables/inputs and set working directories intentionally. In batch, `%~dp0` retrieves the batch file's directory per context, though never assume all inputs live there.

## 44. Never Use Nested Shells to Return Environment Changes to the Parent Process

Example:

```powershell
& $env:ComSpec '/d' '/c' 'set LAB_VALUE=inside'
Write-Output $env:LAB_VALUE
```

`set` executes inside the child CMD, so it cannot directly modify **parent PowerShell's** environment.

Likewise:

```text
Python parent
  -> subprocess cmd /c "cd ... & set X=1"
```

does not change `os.environ` or CWD of the parent Python process.

### How Should the Parent App Receive Values?

- Emit results via stdout in a contract-defined format.
- Use securely managed config/data files.
- Return status and metadata via APIs or IPC.
- If only the child needs a variable, **configure the child's environment when spawning**.
- If only the child needs a specific directory, use the **`cwd`/`WorkingDirectory`** parameter of the process API.

Never use `cmd /c` as an API to "set environment variables backward into the parent".

## 45. Which Command Does `ERRORLEVEL` Belong To?

When CMD runs:

```cmd
cmd.exe /d /c "exit /b 7"
echo Status=%ERRORLEVEL%
```

without intervening commands, the parent CMD observes the child CMD's status `7`.

When PowerShell runs:

```powershell
& $env:ComSpec '/d' '/c' 'exit /b 7'
$rc = $LASTEXITCODE
Write-Output "CMD exit code: $rc"
```

`$LASTEXITCODE` is the numeric code of **the CMD process that just exited**.

### Masked Error Layers

If CMD runs a chain:

```cmd
some-tool.exe & echo Done
```

the final status may reflect a command **other than** `some-tool.exe`, depending on commands and `ERRORLEVEL` rules. If the first tool fails yet the wrapper prints "Done" and returns `0`, CI can report a false pass.

**When nesting shells, decide explicitly which error code crosses each process boundary.**

## 46. `&&`, `||` Do Not Replace Capturing Every Command's Status

Example:

```cmd
where.exe cmd.exe >nul 2>nul && echo Found
```

CMD runs `echo Found` only if `where.exe` reports success per status.

However, a string with multiple commands and `&` does not automatically deliver **all exit codes**. Meanwhile, external executables can return nonzero codes for non-error conditions per their own contracts.

### Reliable Design

- For **one** critical native executable, invoke it directly and capture its exit code.
- If forced through a batch, save `%ERRORLEVEL%` immediately after the command to measure.
- Return status via `exit /b N` in batches, or `exit N` from suitable CLI processes.
- Never let logging commands, resource cleanup, or secondary commands mask errors.
- For retries, distinguish transient errors from permanent errors; never loop infinitely.

## 47. PowerShell `$LASTEXITCODE` and `$?`

When invoking a native executable directly:

```powershell
& $exe '--check'
$rc = $LASTEXITCODE
```

`$LASTEXITCODE` is the numeric status of the native command per PowerShell rules. `$?` is the Boolean success status of **the most recent command** per PowerShell semantics.

When calling through CMD:

```powershell
& $env:ComSpec '/d' '/c' 'ver'
$rc = $LASTEXITCODE
```

PowerShell sees the status of **the CMD process**, without automatically knowing every command inside the command text succeeded.

**Inner-layer error codes must be forwarded deliberately through outer layers.** Never rely on output printing a "success" line.

## 48. `Start-Process -Wait -PassThru`: Getting Exit Code from Process Object

When lifecycle management is needed:

```powershell
$proc = Start-Process `
    -FilePath $exe `
    -ArgumentList '--version' `
    -Wait `
    -PassThru

$rc = $proc.ExitCode
Write-Output "Process exit code: $rc"
```

Here `$exe` is a hypothetical executable and will not run if the file does not exist.

Do not rely on `$LASTEXITCODE` for processes launched by `Start-Process` the way you would with direct `&` invocation.

Also, `-Wait` **sets no deadline**, and `-ArgumentList` has string-joining semantics as noted above. If the target is `cmd.exe /c`, the CMD parser still performs an extra pass.

## 49. `stdin` Can Replace Long or Dangerous Argument Strings

If the target application supports receiving data via `stdin` under a defined protocol, that is usually far better than stuffing arbitrary content onto the command line.

PowerShell example with a hypothetical native tool:

```powershell
$data = 'Report: A & B'
$data | & $exe '--read-stdin'
```

**Suitable only if the real executable supports that option**; not every tool reads stdin automatically.

### Watch Encoding

- PowerShell converts text to bytes when piping to native stdin per runtime rules and `$OutputEncoding`.
- CMD/Windows code pages may differ from UTF-8.
- Binary data should not pass through text pipelines in ways that alter bytes.
- Never log secrets in output/logs.
- If a program explicitly opens `/dev/tty` or the console for prompts, providing stdin does not automatically make it headless.

Even so, the data stream **is no longer interpreted by CMD as command text** if you invoke the executable directly via a contract-compliant API.

## 50. Data Files Keep Boundaries Explicit

For inputs with multiple lines or special characters:

1. Use file-creation APIs inside an **authorized directory**.
2. Pick an explicit encoding.
3. Write the payload as **data**, never command source.
4. Call the executable directly with `--input-file` **if supported by the tool**.
5. Check read/parse errors via exit codes.
6. Clean up files per policy; never delete paths from untrusted sources.

Conceptual example:

```powershell
$inputFile = 'C:\JobData\request.json'
& $exe '--input-file' $inputFile
```

Here `$exe` is a trusted executable and `request.json` was created by a controlled workflow. This example **creates no files** and does not verify path existence.

### Never Turn an Input File into a Batch File

If you write data into a `.cmd` and call `cmd.exe /c`, you turn data back into **code**. Never treat "moved to a file" as sufficient if the next parser still executes that file as a program.

## 51. When `cmd /c` Is Unavoidable: Reduce Risk Layer by Layer

Sometimes CMD is genuinely needed: built-ins like `dir`/`set`, legacy batches, or tools requiring CMD syntax.

Risk-reduction steps:

1. **Pin the target shell:** exact trusted `cmd.exe`.
2. **Keep command text as static as possible:** never put untrusted data in syntactic positions.
3. **Restrict input types:** enums/IDs/strict formats; never let input dictate arbitrary commands.
4. **Move data out of command text** whenever feasible: caller-set files/stdin/process environment used by contract.
5. **Minimize parser layers:** never add a second `cmd /c` just because quoting got hard.
6. **Verify active CMD options:** `/d`, `/s`, `/v`, command extensions.
7. **Pin working directory and `PATH`:** never accidentally run same-named files from untrusted places.
8. **Check status and timeouts:** never hang indefinitely or mask failures.
9. **Test boundary inputs** with harmless data, never destructive payloads.
10. **Review before deployment:** especially if the job runs with elevated privileges or destructive operations.

If you cannot preserve the code/data boundary, **reject invalid input or redesign the architecture** rather than "adding quotes until it runs".

## 52. Lab 1 — Identifying the CMD Re-Parsing Layer

**Environment:** PowerShell on Windows with trusted `cmd.exe`. Print-only text.

```powershell
$commandText = 'echo ALPHA & echo BETA'
Write-Output "PowerShell string: $commandText"

& $env:ComSpec '/d' '/c' $commandText
$rc = $LASTEXITCODE

Write-Output "CMD exit: $rc"
```

### Observations

- PowerShell treats `&` inside `$commandText` as a string character.
- CMD receives the string and executes **two** `echo` built-ins.
- The call spawns a child CMD, leaving PowerShell's environment/CWD untouched.
- `$LASTEXITCODE` belongs to the CMD process.

**Conclusion:** PowerShell's quotes did their job; the issue is not PowerShell "forgetting quotes", but **your script actively asking CMD to parse the content again**.

## 53. Lab 2 — Distinguishing Direct APIs from Command Text

In PowerShell, use text-handling APIs:

```powershell
$value = 'ALPHA & BETA'
Write-Output $value
```

Expected to print one data line:

```text
ALPHA & BETA
```

Compare with:

```powershell
& $env:ComSpec '/d' '/c' 'echo ALPHA & echo BETA'
```

which normally prints two lines.

### Takeaways

- Text causes no issue when kept strictly as **data**.
- Adding a CMD command-parser layer changes the meaning of `&`.
- Direct executables receiving data via `argv` likewise need no CMD parsing.
- When printing strings, PowerShell `Write-Output` or logging APIs are clearer than `cmd /c echo`.

## 54. Lab 3 — Which Shell Expands `%VAR%`?

In PowerShell:

```powershell
Write-Output '%OS%'
& $env:ComSpec '/d' '/c' 'echo %OS%'
```

On the first line, `%OS%` is merely a PowerShell string literal. On the second line, CMD processes `%OS%` against its environment.

### Analysis

If `OS` exists in the Windows environment, output can be a string like `Windows_NT`; if absent, behavior differs. No system variables need to be modified for this lab.

**Never take one `%OS%` example as proof all `%...%` values are harmless**: other variables may hold sensitive data or different syntactic boundaries. The lab uses a familiar system variable solely to illustrate the mechanism.

## 55. Lab 4 — Separating CMD Status from a PowerShell Command's Status

In PowerShell:

```powershell
& $env:ComSpec '/d' '/c' 'exit /b 7'
$rc = $LASTEXITCODE

Write-Output "Observed CMD exit code: $rc"
```

Expected `$rc` is `7`.

### Why Is This Lab Safe?

`exit /b 7` only makes the **child** CMD terminate with status 7. It deletes no files and does not close the running PowerShell session.

If you run `exit 7` **directly** in the current PowerShell, you can terminate that session/script itself; therefore never swap the example for an exit in the parent shell.

## 56. Lab 5 — Isolating Environment Changes in a Child CMD

In PowerShell:

```powershell
$before = $env:LAB_NESTED_SCOPE

& $env:ComSpec '/d' '/c' 'set LAB_NESTED_SCOPE=child'

$after = $env:LAB_NESTED_SCOPE

[pscustomobject]@{
    Before = $before
    After  = $after
    Equal  = $before -ceq $after
}
```

Normally `Before` and `After` are equal, because setting the variable occurred only **inside the child CMD**.

**This is not a persistent-environment write example**: it calls no `setx` and edits no User/Machine Registry. If code inside the child CMD has out-of-process side effects, those still need separate control; in this lab it modifies only a process variable.

## 57. Lab 6 — Comparing `Get-ChildItem` with CMD `dir`

In PowerShell:

```powershell
$root = (Get-Location).Path

Get-ChildItem -LiteralPath $root |
    Select-Object -First 5 -ExpandProperty Name
```

Compare with:

```powershell
& $env:ComSpec '/d' '/c' 'dir /b'
```

Both mainly inspect files under normal conditions, yet:

- `Get-ChildItem` belongs to PowerShell and returns objects.
- `dir /b` belongs to CMD and returns text.
- Formatting, locale, filtering, and error handling differ.
- If the child CMD runs with a different CWD, the listing changes.
- There is no reason to concatenate `$root` into `cmd /c "dir ..."` just to handle files.

**When structured data is needed**, prefer PowerShell/.NET APIs.

## 58. Lab 7 — Test Table of Special Characters Without Breaking Data

To prepare integration tests, use these **sample values**, never executing them as commands:

| Sample value | What to verify |
| --- | --- |
| `hello world` | Preserved as one argument despite spaces. |
| `A&B` | `&` remains data, does not split two commands. |
| `A|B` | Does not turn into a pipeline. |
| `x>y` | Does not become file-writing redirection. |
| `%LAB_NAME%` | Does not expand unintentionally when literal is required. |
| `!LAB_NAME!` | Not altered by delayed expansion when literal is required. |
| `C:\Work Folder\` | Spaced path and trailing backslash preserved intact. |
| `quote"inside` | Embedded quote neither lost nor doubled. |
| `(draft)` | Parentheses do not alter block structure. |
| Empty string `''` | Empty argument differs from omitted argument. |
| `Tệp tiếng Việt` | Target Unicode/encoding handled properly. |
| `-name` | App parser does not mistake data for an option flag. |

**Proper test:** Invoke a direct executable **argv observer** that prints back its received argument array. Never build command text from those samples and run it on production systems.

## 59. Lab 8 — Observing `argv` with Python If Installed

In PowerShell, if a Python executable is validly installed:

```powershell
$python = (Get-Command python -CommandType Application -ErrorAction Stop).Source

$values = @(
    'two words'
    ''
    'A&B'
    '%LAB_NAME%'
    'quote"inside'
)

& $python '-c' 'import sys; print(repr(sys.argv[1:]))' @values
$rc = $LASTEXITCODE

Write-Output "Observer exit code: $rc"
```

### What to Check

- `sys.argv[1:]` contains **all five elements** per expected version/invocation path.
- The empty string did not vanish when the mode supports it.
- `A&B` is **one value**, triggering no extra CMD command.
- `%LAB_NAME%` stays literal when invoking the Python executable directly without CMD.
- Embedded quotes stay intact per contract.
- If older PowerShell versions differ, document separately rather than mutating argument data to "fix" every target.

**Do not mistake a Python resolved to a batch launcher or shim wrapper.** Check command type/source, and do not install Python solely for this lab.

## 60. Lab 9 — CMD `call` and Percent Expansion Only in a Test Batch

To investigate further, create a batch file **inside a lab directory you own** with:

```bat
@echo off
setlocal DisableDelayedExpansion
set "LAB_WORD=hello"
echo Once: %LAB_WORD%
call echo %%LAB_WORD%%
endlocal
```

Run that file **directly with CMD** in a controlled environment and compare output. Never inject user-supplied input into the `call` line.

### Why Not Put Complex Payloads in the Lab?

The purpose is observing **one extra expansion pass**, not proving you can run a dangerous command. The risk is already clear: data passing through another parser pass can change meaning. Experiments with benign constants suffice for learning.

## 61. Invocation Selection Decision Matrix

| Need | Preferred method | When is CMD still needed? |
| --- | --- | --- |
| List files from PowerShell | `Get-ChildItem -LiteralPath`. | Only if CMD `dir` formatting/semantics are strictly needed. |
| List files from Python | `pathlib`/`os.scandir`. | Rarely needed. |
| Run native `.exe` from PowerShell | `& $exe @args`. | No CMD needed for direct executables. |
| Run native `.exe` from Python | `subprocess.run([exe,...], shell=False)`. | Not needed for real executables; batches differ. |
| Run native `.exe` from Node.js | `spawn(file,args,{shell:false})`. | Not needed for real executables. |
| Execute `dir`/`set` built-ins from another app | Equivalent APIs if available. | `cmd.exe /d /c` when the contract demands CMD. |
| Call legacy `.cmd`/`.bat` | Find underlying API/executable behind wrapper. | If batch logic is needed, accept and test CMD parser. |
| Pass large JSON or arbitrary inputs | Protocol-bound file/stdin. | No command-text concatenation needed. |
| Supply child environment | `env`/`Environment` of spawn API. | No `cmd /c set ...` needed if caller supports it. |
| Change child CWD | `cwd`/`WorkingDirectory`. | No `cmd /c cd ...` needed if caller supports it. |

Choose one clear method and **never switch to a shell-string approach** merely upon hitting a whitespace bug.

## 62. Real-World Scenario: Task Works in Terminal, Fails in CI

A batch is invoked indirectly from a pipeline:

```text
CI runner
  -> PowerShell
     -> cmd.exe /c
        -> build.cmd
           -> tool.exe
```

In a developer's terminal, the script may succeed. In CI:

- Different PowerShell version → different native argument passing.
- Different CMD AutoRun or delayed-expansion settings.
- Different `%VAR%` and `!VAR!` environment values.
- Different `PATH`/`PATHEXT` and current directory.
- Filenames containing spaces/Unicode differ.
- Build wrappers using `call` or `for /f` add extra parser layers.
- Runner captures stdout/stderr and exit statuses under different rules.

### Systematic Investigation Steps

1. Record **which shell actually executes** each step.
2. Record PowerShell and `cmd.exe` versions per logging policy.
3. Identify the final executable's path and type.
4. Count `-Command`, `/c`, batch, `call`, and `for /f` layers.
5. Use **non-sensitive dummy values** to test quotes/percents/exclamations.
6. Measure `argv` at the target executable if possible.
7. Verify `ERRORLEVEL`/`$LASTEXITCODE` propagation across every wrapper.
8. Switch to direct invocation/APIs if CMD is unnecessary.
9. Never print tokens/secrets into logs to debug.

## 63. Common Mistakes and How to Fix Them

| Symptom | Likely cause | Remediation |
| --- | --- | --- |
| PowerShell string with `&` makes CMD run two commands. | Data became `/c` command text. | Avoid CMD; call executable directly or use APIs. |
| Single quotes around text aren't preserved by CMD. | Single quotes only have PowerShell/Bash semantics. | Account for CMD parser; separate data from code. |
| `%NAME%` gets substituted unexpectedly. | CMD percent expansion on later pass. | Do not pass literals through CMD, or use separate data protocol. |
| `!` disappears inside batch. | Delayed expansion. | Control `/v`/`setlocal`, test inputs, fix data transport. |
| Adding more `^` makes it even more confusing. | Carets consumed across multiple parse passes. | Remove redundant shell layers; avoid trial-and-error escaping. |
| `call` alters values from before. | Extra expansion pass triggered. | Never use `call` on dynamic command text. |
| `for /f` drops spaces/blank lines. | Tokenization/line parsing of `for /f`. | Read files/streams using proper APIs. |
| Calling `cmd /s /c` doesn't fix quotes. | `/s` has specific quote rules, not a safe-argv mode. | Use direct executable/APIs and test. |
| `.exe` works, `.cmd` fails. | CMD parser of the batch wrapper. | Choose right target and test separately. |
| `shell=False` with `.bat` still hits parser. | Windows/Python runs batch through shell in cases. | Call real executable or alternative API. |
| `shell=True` used "just for paths with spaces". | Accidentally added shell parsing. | Pass argument list with `shell=False` for `.exe`. |
| PowerShell `Start-Process -ArgumentList` splits paths. | Elements may be concatenated into one string. | Use direct invocation or exact API quoting. |
| PowerShell `--%` fails to protect CMD. | Stops PowerShell parsing, not CMD parsing. | Never use as a general anti-injection control. |
| Wrapper reports pass when tool fails. | Status masked by final command. | Forward status across every layer. |
| `cmd /c set X=1` doesn't change parent PowerShell. | Child environment does not alter parent. | Set environment in caller/spawn options. |
| Wrong executable runs. | `PATH`/current directory/`PATHEXT`, or another wrapper. | Use trusted paths; verify source/version. |
| Long command fails on Windows. | Command-line length and quoting limits. | Pass large data via file/stdin. |
| Fails only when input has Unicode. | Encoding/code page or target runtime. | Distinguish `argv` vs. stdin/stdout encoding. |
| Too many quotes in command string. | Uncontrolled multi-layer parsing. | Redesign boundary; test with an `argv` observer. |
| Debugging by logging full command containing secrets. | Exposes credentials in logs/process lists. | Log metadata/redactions; use secret stores. |

## 64. Self-Check Exercises

### Exercise 1 — Define Multi-Pass Parsing

**Question:** Why can a PowerShell string sent to `cmd.exe /c` change meaning?

**Answer:** PowerShell builds the string, and then CMD **parses the string content as command text**, applying CMD rules for metacharacters, expansion, and quotes.

### Exercise 2 — The `&` Character

**Question:** Is `&` inside data always command injection?

**Answer:** No. It is ordinary data if passed via a proper API/argument; it becomes dangerous when placed into **CMD command syntax** context.

### Exercise 3 — PowerShell Quoting

**Question:** Can `'...'` in PowerShell guarantee CMD will also protect every character inside?

**Answer:** No. Single quotes belong to PowerShell's parser; CMD receives **the string value** and applies its own rules.

### Exercise 4 — `cmd /d`

**Question:** Does `/d` disable `&`, `%VAR%`, or `!VAR!`?

**Answer:** No. It primarily disables CMD AutoRun, without turning off CMD parsing.

### Exercise 5 — `cmd /s`

**Question:** Is `/s` a safe-argv passing mode?

**Answer:** No. It alters quote handling in `/c`/`/k` per CMD rules, without removing command parsing.

### Exercise 6 — Percent Variables

**Question:** Why can `'echo %OS%'` in PowerShell print the OS value when sent to CMD?

**Answer:** PowerShell keeps it literal, yet **the child CMD expands `%OS%`**.

### Exercise 7 — Delayed Expansion

**Question:** Which option relates to `!NAME!`?

**Answer:** Delayed expansion, enabled via `/v:on` or `setlocal EnableDelayedExpansion` in batch.

### Exercise 8 — Parenthesized Blocks

**Question:** Why can `%X%` inside `(...)` hold the old value after `set X=new`?

**Answer:** Percent expansion can occur when CMD parses **the entire block** before executing individual commands.

### Exercise 9 — Carets

**Question:** Why might adding one `^` not suffice when nesting another `cmd /c`?

**Answer:** Because the outer layer can consume/interpret escapes while the inner layer parses again. Caret counts have no universal formula across contexts.

### Exercise 10 — `call`

**Question:** Why avoid `call` with dynamic command text?

**Answer:** `call` can add an expansion pass, causing data to be reinterpreted as syntax.

### Exercise 11 — `for /f`

**Question:** Which boundary can `for /f ... in ('command')` introduce?

**Answer:** Command text is executed and text output is parsed by `for /f` by line/token; it is not a lossless data transport.

### Exercise 12 — `.exe` vs. `.cmd`

**Question:** Should `argv` test results for `tool.exe` be assumed for `tool.cmd` of the same name?

**Answer:** No. Batch files go through the CMD parser, with their own rules and compatibility fallbacks depending on PowerShell version.

### Exercise 13 — PowerShell Mode

**Question:** Starting in which PowerShell version are `Legacy`, `Standard`, and `Windows` modes available for native argument passing?

**Answer:** PowerShell **7.3**.

### Exercise 14 — Stop-Parsing

**Question:** Does `--%` stop CMD `/c` from expanding `%NAME%` and parsing `&`?

**Answer:** No. It affects PowerShell's parser per its own rules; CMD downstream still parses command text.

### Exercise 15 — Python

**Question:** Why prefer `subprocess.run([exe, arg], shell=False)` when `exe` is a real native executable?

**Answer:** It preserves argument boundaries at the API and avoids a command string for CMD to re-parse. For `.bat`/`.cmd` on Windows, caveats still apply.

### Exercise 16 — `shell=True`

**Question:** Is using `shell=True` to fix spaced-path errors reasonable?

**Answer:** No. It adds a shell parser and injection risks; fix the path and pass an argument list instead.

### Exercise 17 — Node.js

**Question:** How does `spawn(file,args,{shell:false})` differ from `exec(command)`?

**Answer:** `spawn` with a direct executable separates file/args without a shell; `exec` passes a **command string** through a shell per contract, adding parsing.

### Exercise 18 — CWD

**Question:** Does `cd` inside a child CMD change the parent PowerShell's CWD?

**Answer:** No. A child process cannot directly alter its parent's working directory.

### Exercise 19 — Status

**Question:** What does `$LASTEXITCODE` after `cmd /c` indicate?

**Answer:** The exit code of **the CMD process**. It does not prove every command inside succeeded unless the wrapper propagated status properly.

### Exercise 20 — Long Data

**Question:** For multi-line JSON containing `%`, `!`, `&`, through which channel should it be passed when the tool supports it?

**Answer:** **Protocol-bound data files or stdin** to a direct executable, rather than concatenating JSON into CMD command text.

### Exercise 21 — Encoding

**Question:** Does Base64-encoding command text prevent injection by itself?

**Answer:** No. Once decoded, the shell still parses and executes **code**; encoding does not make data safe.

### Exercise 22 — APIs Instead of Shell

**Question:** A Python app only needs to list files in a directory. Does it need `cmd /c dir`?

**Answer:** Usually not. Using `pathlib` or filesystem APIs avoids CMD's parser and locale formatting.

### Exercise 23 — Secrets

**Question:** Should full `cmd /c` command text be logged for debugging if it contains tokens?

**Answer:** No. Logs can leak secrets; prefer metadata, exit codes, and testing with sanitized dummy data.

### Exercise 24 — Layered Checklist

**Question:** Before fixing a long quoted string, which three pieces of information should you write down?

**Answer:** **Which shell/parser receives each segment**, **which segments are code vs. data**, and **what `argv` the final executable receives**. Only then choose how to eliminate parse layers or test escaping per contract.

## 65. Checklist Against Bugs When Nesting CMD

- [ ] Do I know what the outer shell and inner shell are?
- [ ] Did I confirm whether the final target is `.exe` or `.cmd`/`.bat`?
- [ ] Did I count all `/c`, `-Command`, `bash -c`, `call`, and `for /f` layers?
- [ ] Did I distinguish **command text** from an **argument array**?
- [ ] Is untrusted data prevented from being concatenated directly into command text?
- [ ] Did I prefer direct invocation or APIs over CMD whenever possible?
- [ ] If a CMD built-in is needed, can an equivalent API replace it?
- [ ] Did I verify whether `&`, `|`, `<`, `>`, `&&`, `||` could be parsed as command syntax?
- [ ] Did I check for `%NAME%` expansion in CMD?
- [ ] Did I determine whether delayed expansion is enabled or disabled?
- [ ] Did I check data containing `!` in batch?
- [ ] Did I avoid trial-and-error carets/quotes without integration tests?
- [ ] Did I avoid using `call` to eval dynamic commands?
- [ ] Did I avoid using `for /f` to transport arbitrary bytes of data?
- [ ] Did I avoid treating `cmd /s` or `/d` as an "anti-injection switch"?
- [ ] Did I avoid treating PowerShell `--%` as disabling CMD parsing?
- [ ] If using Python, did I distinguish executables from `shell=False` batch caveats?
- [ ] If using Node.js, did I account for `exec` passing a command string through a shell?
- [ ] If using `Start-Process`, did I understand `-ArgumentList` can join argument strings?
- [ ] Did I pin executable paths, `PATH`/`PATHEXT`, and working directories?
- [ ] Did I test inputs with spaces, empty arguments, quotes, and Unicode?
- [ ] Do I have a file/stdin plan when inputs are long or structured?
- [ ] Did I keep secrets out of logs/command text whenever possible?
- [ ] Did I check timeouts, cancellation, and process exit codes?
- [ ] Are `ERRORLEVEL`/`$LASTEXITCODE`/`returncode` captured immediately?
- [ ] Are there no extra logging commands masking real status?
- [ ] Did I use an `argv` observer to test the final executable rather than guessing?
- [ ] Did I test in the headless/CI environment with the exact shell version and configuration?
- [ ] Did I avoid destructive payloads in labs or on production machines?

## 66. References

- [Microsoft Learn — `cmd`](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/cmd): `/c`, `/k`, `/d`, `/s`, `/v`, special characters.
- [Microsoft Learn — `call`](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/call): calling batches and subroutines.
- [Microsoft Learn — `for /f`](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/for): parsing command output/tokens.
- [Microsoft Learn — `setlocal`](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/setlocal): command extensions and delayed expansion.
- [Microsoft Learn — PowerShell `about_Parsing`](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_parsing): parser, native argument passing, and stop-parsing token.
- [Microsoft Learn — PowerShell `Start-Process`](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.management/start-process): `ArgumentList`, `-Wait`, `-PassThru`.
- [Python documentation — `subprocess`](https://docs.python.org/3/library/subprocess.html): `shell`, list of arguments, Windows batch caveats.
- [Node.js documentation — `child_process`](https://nodejs.org/api/child_process.html): `spawn`/`exec` and handling batch files on Windows.

This document describes **general mechanisms**; exact quoting, batch invocation, and native `argv` details can vary by Windows, PowerShell, and runtime versions. For production systems, verify against **the exact target version and executable**, especially when data contains special characters.

## 67. Summary

**The biggest risk when nesting CMD with other shells is turning data into command code for the next parser to interpret.** Quotes in PowerShell, Bash, or Python strings finish their job at the outer layer, yet once you feed the value into `cmd.exe /c`, CMD applies its own rules to `&`, `|`, redirection, `%NAME%`, `!NAME!`, `^`, blocks, and quotes. Batches can trigger additional parse passes via `call`, `for /f`, or other wrappers.

Therefore, never fix bugs by **building longer command strings and adding quotes/carets by trial and error**. When running native executables, keep the executable filename separate from **the argument array**: `& $exe @args` in PowerShell, `subprocess.run([exe,...], shell=False)` for direct executables in Python, or `spawn(file,args,{shell:false})` in Node.js. When only handling files, use filesystem APIs. For long or structured data, use **protocol-bound files or stdin**.

When CMD is genuinely needed for built-ins or legacy batches, **document every parse layer, CMD mode, target type, input source, status, and test method**. Test edge cases—spaces, `%`, `!`, `&`, quotes, Unicode, and empty inputs—using harmless samples, forward statuses cleanly across processes, and never log secrets. A clear code/data boundary is the foundation for safe, reproducible, maintainable automation.
