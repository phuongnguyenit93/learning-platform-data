# PATHEXT and Program Extensions on Windows

In Windows Command Prompt, typing `git` is usually enough to run `git.exe`; typing `npm` can run an `npm.cmd` file even though the user did not type the file extension. This mechanism involves the **`PATHEXT`** environment variable. However, finding a file with a matching extension and executing that file are **two separate steps**. When using PowerShell, you must also account for PowerShell aliases, functions, cmdlets, and scripts.

This lesson belongs to the **PATH and Command Lookup** chapter in the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module. The goal is to understand how `PATHEXT` works alongside `PATH`, distinguish common program extensions on Windows, independently verify selection order when names collide, use proper quoting, and write verifiable Bash/PowerShell/cmd scripts in terminals, IDEs, or CI.

## 1. Two environment variables answer two different questions

`PATH` and `PATHEXT` often participate together in locating programs by a **name without an explicit path or extension**.

| Variable | What does it contain? | Question it helps answer |
| --- | --- | --- |
| **`PATH`** | List of **directories** to search for programs, typically separated by `;` on Windows. | “In which directories should I look for the program name?” |
| **`PATHEXT`** | List of **file extensions** considered command candidates when invoking a name without an extension; entries are typically separated by `;`. | “If `tool` is entered, should files like `tool.exe`, `tool.cmd`, `tool.bat`… be tried?” |

A common `PATHEXT` value on Windows may look like:

```text
.COM;.EXE;.BAT;.CMD;.VBS;.VBE;.JS;.JSE;.WSF;.WSH;.MSC
```

This is only **an example**, not a mandatory list for every Windows version or every machine. Installed software, administrative policies, and process environments can add or change entries. Always **read the actual value on the machine** instead of claiming `PATHEXT` always matches the example table.

Suppose `C:\Tools` is in `PATH` and contains `C:\Tools\build.cmd`. When a user enters `build` in `cmd.exe`, the shell may try extensions from `PATHEXT` and find `build.cmd`. Typing the short name is convenient, though it can obscure **exactly which program gets chosen** if multiple same-named files exist.

### Conceptual command recognition diagram

```mermaid
flowchart TD
    A["User enters: build"] --> B{"Which shell?"}
    B -->|"cmd.exe"| C{"Internal cmd command?"}
    C -->|"Yes"| D["Execute internally"]
    C -->|"No"| E["Search candidates in current directory / PATH, per extension rules"]
    B -->|"PowerShell"| F["Check aliases, functions, cmdlets, and external commands"]
    F --> G["Evaluate matching PowerShell and OS candidates"]
    E --> H["Program selected"]
    G --> H
    H --> I["Run program, return output and exit code"]
```

The diagram shows only **the components involved**, not a single universal search order for every shell or version. `PATHEXT` affects program lookup in a Windows context, but it does not replace PowerShell's own command resolution rules.

## 2. How `cmd.exe` processes command names

In Command Prompt (i.e., `cmd.exe`), distinguish three cases:

1. **Internal commands**: `cd`, `dir`, `set`, `echo`… are handled by `cmd.exe` itself; no `dir.exe` or `cd.cmd` file is needed.
2. **Commands with an explicit path/extension**: `C:\Tools\build.cmd` or `.\build.cmd` points to a specific candidate. Extensionless lookup via `PATHEXT` is no longer needed for that name.
3. **External commands by short name**: `build`, `git`, `npm`… may be probed by name across the current directory, `PATH` list, and permitted extensions in `PATHEXT`.

In a typical Windows environment, `cmd.exe` may search for executables in the **current directory** before directories on `PATH` when a name without a path is entered. This differs from PowerShell and certain Unix-like shells, which explicitly require `.\tool.exe` or `./tool` to run a file in the current directory if that directory is not on `PATH`.

Verification example in **Command Prompt**:

```bat
echo PATH=%PATH%
echo PATHEXT=%PATHEXT%
where.exe git
where.exe git.exe
```

`where.exe git` searches for file paths that may match the name `git`, whereas `where.exe git.exe` searches more specifically for the file with an explicit name/extension. If Git is not installed on the machine or Git's directory is not in the search locations, the `where.exe` commands may report not found; this is normal diagnostic information.

**Note:** `where.exe` is a utility that finds **files along search paths**. It does not reflect whether a command name is shadowed by a shell alias, function, or builtin. Thus, “`where.exe` found a file” is not enough to conclude that is what will run when typing the bare name in every shell.

### Does `PATHEXT` determine which programs *can run*?

Not completely. `PATHEXT` primarily helps shells and lookup tools **identify extension candidates**, especially when the user omits the extension. Whether a file can actually run also depends on file type, interpreter, operating system, and execution policy.

- `.exe` or `.com` files compatible with the Windows program loader can be launched directly.
- `.bat` or `.cmd` files are **batch scripts for cmd.exe** and must be processed by the corresponding command interpreter.
- `.ps1` files are **PowerShell scripts**; they do not automatically become native executables just because `.PS1` is placed in `PATHEXT`. They execute under PowerShell's mechanism and are subject to PowerShell rules/policies.
- `.py`, `.js`, or other document types require a matching runtime, launcher, or file association. Adding an extension to `PATHEXT` **does not install a runtime, create an association, or guarantee successful execution**.

Distinguish “which file will the shell **try to find**?” from “by what mechanism will the system **execute** the file?”. These are two related but non-identical questions.

## 3. Windows extensions to recognize

| Extension | Common type | How to invoke and points to note |
| --- | --- | --- |
| **`.exe`** | Windows executable program. | Can run `tool.exe`; short name `tool` can be found via `PATHEXT`. |
| **`.com`** | Historical executable format, also used by some Windows utilities. | May appear before `.exe` in `PATHEXT` depending on the actual value. Do not confuse this extension with an internet domain name. |
| **`.bat`** | Batch file for `cmd.exe`. | Runs through the cmd command processor; inside another batch file, use `call` if control must return after invoking a child batch file. |
| **`.cmd`** | Batch file for `cmd.exe`. | Similar in purpose to `.bat`, though historical differences exist in certain cases and exit codes; do not treat both types as completely identical in all contexts. |
| **`.ps1`** | PowerShell script. | PowerShell has its own script recognition/launch mechanism; may be affected by execution policy and command resolution rules. |
| **`.vbs`, `.js`, `.wsf`** | Scripts typically associated with Windows Script Host when available/permitted. | Presence in `PATHEXT` does not guarantee Windows Script Host is enabled or permitted to run. |
| **`.py`** | Python script, when installed/associated appropriately. | Requires a suitable interpreter or launcher; can explicitly invoke `py script.py` or `python script.py` when the corresponding program is present. |
| **`.sh`** | Unix-style shell script. | Not a batch file or native executable understood directly by cmd; requires Bash, WSL, or a suitable shell environment. |

Never use a file extension as the sole proof that a file is trustworthy. Renaming `bad.exe` to `bad.com`, or naming it after a system tool, does not make the program safe. When deciding to execute a file, check the **full path, publisher/origin, directory permissions, and signatures/policies if available**.

### For batch files, `call` differs from direct invocation

Inside a file `driver.cmd`:

```bat
@echo off
echo Before calling another batch
call helper.cmd
echo Returned to driver.cmd
```

The final line can continue because `call` allows returning to the calling batch after `helper.cmd` finishes. Calling another batch directly from the current batch without `call` can transfer execution flow to the called batch without returning as expected. This example only illustrates syntax; `helper.cmd` must actually exist in the command search path.

## 4. How does `PATHEXT` affect selection order for duplicate names?

Suppose a directory contains both `build.cmd` and `build.bat`. When a user invokes `build`, **which one gets found first** can depend on extension order in `PATHEXT` together with the calling program's path search rules.

For instance, if the environment considers only two extensions:

```text
PATHEXT=.CMD;.BAT
```

then when evaluating candidates with the same base name in the same location, `.cmd` may take priority. Reversing the list to `.BAT;.CMD` can change the outcome accordingly. To draw conclusions on a real machine, run an isolated experiment with test files and verification commands. Avoid relying on a default order remembered from another machine.

**There are two search axes:** directory location and file extension. Crucially, you cannot look at `PATHEXT` alone to determine the winning file in all cases: the current directory, `PATH` order, explicit extensions typed by the user, and the shell type all matter.

Example:

```text
C:\ToolsA\deploy.exe
C:\ToolsB\deploy.cmd
```

If `ToolsA` precedes `ToolsB` on `PATH`, directory order can influence finding `deploy`. If another executable or PowerShell function/alias exists, the result can differ further. Prefer actual diagnostic tools (`where.exe`, `Get-Command -All`) before jumping to conclusions.

### Explicit names with extensions reduce ambiguity

In `cmd.exe`:

```bat
where.exe deploy
where.exe deploy.cmd
```

If the intended program is `deploy.cmd`, invoking `deploy.cmd` is clearer than `deploy`. To control both directory and extension, use a full path with filename, for example:

```bat
"C:\Tools\deploy.cmd"
```

This path is only an example: run it only when the file is real and trusted. In PowerShell, if the path contains spaces, the call operator `&` is required as shown in the next section.

## 5. PowerShell: `PATHEXT` is only one part of command resolution

In Windows PowerShell / PowerShell 7 on Windows, entering a command name can resolve to an **alias**, **function**, **cmdlet**, **PowerShell script**, or **native application**. PowerShell's recognition rules cannot be reduced to “try each extension in `PATHEXT` and run”.

When a bare name is entered, PowerShell broadly prioritizes:

1. **Aliases** recognized in the PowerShell session.
2. **Functions**.
3. **Cmdlets**.
4. **External commands** (executable applications and scripts recognized by PowerShell).

An alias or function named `build` can shadow an executable `build.exe`, even though `.EXE` appears in `PATHEXT`. In addition, PowerShell has its own handling for **`.ps1`**; how a `.ps1` script is listed or prioritized can differ from `where.exe`'s executable probing.

### Finding the exact target with `Get-Command`

Run in **PowerShell on Windows**:

```powershell
$env:PATHEXT
Get-Command git -All
Get-Command git.exe -All
Get-Command npm -All
Get-Command npm.cmd -All
Get-Command npm.ps1 -All
```

Results depend on which programs are installed on the machine. If Git/Node.js are absent, `Get-Command` may report not found; that is a valid result.

| Command | Purpose |
| --- | --- |
| `Get-Command tool` | Asks how PowerShell interprets the name `tool`. |
| `Get-Command tool -All` | Lists additional same-named candidates known to PowerShell. |
| `Get-Command tool.exe` | Queries by name with a specific extension. |
| `Get-Command tool -CommandType Application` | Restricts results to external applications; excludes aliases/functions/cmdlets. |
| `Get-Command tool \| Format-List *` | Shows command type, path, and diagnostic properties. |
| `Get-Command where -All` | Confirms `where` can be an alias for `Where-Object`. |
| `where.exe tool` | Uses the Windows utility to probe files across search directories. |

The `where.exe` program generally does not consider PowerShell functions/cmdlets/aliases. If a user says “`where git` does not work in PowerShell”, the reason may be that `where` resolved to the `Where-Object` alias. Use **`where.exe`** to explicitly invoke the Windows utility.

### Why does typing `npm` sometimes run `npm.ps1`?

When a toolchain installs both an `npm.cmd` wrapper and a PowerShell script `npm.ps1`, PowerShell may resolve the bare name `npm` to `npm.ps1` in an appropriate configuration. Some machines then report an **execution policy** error, while `npm.cmd` still runs when invoked with its explicit extension.

How to investigate:

```powershell
Get-Command npm -All | Select-Object Name, CommandType, Source, Definition
Get-Command npm.cmd -All
Get-Command npm.ps1 -All
```

Once you have verified `npm.cmd` is a valid wrapper for the tool you are using, running `npm.cmd --version` makes the choice explicit. **Do not change machine-wide execution policy over an error you have not thoroughly investigated**; policies have specific scopes, and you should verify the script's origin, permissions, and organizational standards.

Do not conclude that “PowerShell runs `.ps1` because `PATHEXT` contains `.PS1`”. PowerShell has its own script execution mechanism, whereas `PATHEXT` primarily concerns executable candidates during command lookup on Windows.

### PowerShell does not run applications from the current directory by bare name by default

If `tool.exe` is in the current directory, PowerShell normally requires writing `.\tool.exe` explicitly (unless that directory is in the search path). This makes it clear that you want the file in the current directory:

```powershell
Get-Location
Get-Command .\tool.exe
& '.\tool.exe'
```

The last two lines require `tool.exe` to actually exist in CWD. If the path contains spaces:

```powershell
& 'C:\Program Files\Example Tool\tool.exe' --version
```

The path is only an example. Quotes create a string; the `&` operator tells PowerShell to **execute that string as a command path**. This syntax cannot be copied verbatim into `cmd.exe`.

## 6. Inspecting `PATHEXT` and `PATH` on the current machine

### In Command Prompt

```bat
echo %PATHEXT%
echo %PATH%
where.exe cmd
where.exe cmd.exe
```

`where.exe cmd` can locate `cmd.exe` via extension resolution. If the variable has been customized or the file is outside the active search paths, different results are also informative. Do not use `where.exe` as a way to detect internal commands like `dir`, `cd`, or `set`.

### In PowerShell

```powershell
$env:PATHEXT
$env:PATH -split [IO.Path]::PathSeparator
Get-Command cmd -All
Get-Command cmd.exe -All
where.exe cmd
```

`[IO.Path]::PathSeparator` matches the path-list separator on the running platform: usually `;` on Windows and `:` on Unix-like systems. `PATHEXT` is a Windows command-lookup concept; do not apply this mechanism verbatim to Bash/Linux.

### In what order should you read the results?

Check the **current shell**, the bare command name, candidates with explicit extensions, and then `PATH` directories. PowerShell example:

```powershell
Get-Command python -All | Select-Object Name, CommandType, Source, Definition
Get-Command python.exe -All
$env:PATH -split [IO.Path]::PathSeparator
$env:PATHEXT
```

The same name can point to Python installed from multiple sources, a stub in WindowsApps, or a developer tool wrapper. If multiple candidates appear, inspect the **full path** and **command type** before modifying `PATH` or `PATHEXT`.

## 7. Isolated lab: two same-named batch files

The example below lets you observe the effect of `PATHEXT` order on two extensions, **`.BAT`** and **`.CMD`**. It creates an **isolated test directory inside `%TEMP%`**, changes `PATH` and `PATHEXT` inside `setlocal`, and cleans up the created files. Run it as a **batch file** `pathext-lab.cmd` in `cmd.exe` on Windows—do not paste `setlocal` lines into an interactive prompt.

```bat
@echo off
setlocal EnableExtensions

set "LAB_DIR=%TEMP%\pathext-lab-%RANDOM%%RANDOM%"
mkdir "%LAB_DIR%" || exit /b 1

> "%LAB_DIR%\lesson-tool.bat" echo @echo BAT version
> "%LAB_DIR%\lesson-tool.cmd" echo @echo CMD version

set "PATH=%LAB_DIR%;%PATH%"

echo === Test BAT before CMD ===
set "PATHEXT=.BAT;.CMD;.EXE;.COM"
where.exe lesson-tool
call lesson-tool

echo === Test CMD before BAT ===
set "PATHEXT=.CMD;.BAT;.EXE;.COM"
where.exe lesson-tool
call lesson-tool

del "%LAB_DIR%\lesson-tool.bat" "%LAB_DIR%\lesson-tool.cmd"
rmdir "%LAB_DIR%"
endlocal
```

When working as expected, the program executed after `call lesson-tool` switches in accordance with `.BAT` and `.CMD` order, because both files reside in the same directory. `where.exe lesson-tool` shows candidate files; rely on the **actual printed line** to confirm which wrapper was selected.

Notes when verifying on your own:

- `setlocal` ensures `PATH` and `PATHEXT` of the **running batch** revert to previous values after `endlocal`; the random directory name reduces the chance of overwriting other test files.
- `call lesson-tool` is used because we are invoking **one batch from another batch** and want control to return to the lab file for subsequent lines.
- Both files only print a message; neither contains commands altering data outside the test directory.
- If environment variables, system settings, or directory creation are restricted, inspect the error and run the read-only checks in Section 6 before re-running.
- Do not use this lab to alter `PATHEXT` system-wide. Custom extensions in a real environment can affect other tools.

### When does reordering fail to produce the expected result?

If another same-named file sits in the **current directory** or another mechanism intercepts command lookup, you may need to check the actual resolved location. Distinguish `where.exe` output from the command actually invoked. For complete control, invoke the name with an explicit extension and path, for example:

```bat
call "%LAB_DIR%\lesson-tool.cmd"
```

The command above only makes sense **within the scope of the lab batch while the directory still exists**. By writing `.cmd` explicitly, you do not ask the shell to choose between `.cmd` and `.bat`.

## 8. How far do `PATHEXT` changes take effect?

`PATHEXT` is a **process environment variable**. Changing it inside one `cmd.exe` window can affect subsequent commands in that session and child processes inheriting that environment. An already-running PowerShell window or IDE will not automatically receive that change.

Temporary edit in Command Prompt (only do this when you understand the session impact):

```bat
set "PATHEXT=.COM;.EXE;.BAT;.CMD"
echo %PATHEXT%
```

This line **replaces the entire** `PATHEXT` value in the current cmd session, so certain script types may no longer be found without extensions. When experimenting, use `setlocal`/`endlocal` in batch files; there is no need to alter Windows Environment Variables at User or System level.

In PowerShell, `$env:PATHEXT = '...'` likewise modifies the environment of the **current PowerShell process**. If you need to test a program with a custom environment, launch a process with a dedicated environment block or save/restore the value using `try/finally` per PowerShell version. Do not use persistent configuration tools like `setx` just to test extension ordering.

**Practical risk:** adding a script extension like `.JS`, `.VBS`, or `.PY` so it can be called by short name can cause a same-named file to be picked unexpectedly if a matching runtime/association exists. Adding an extension also does not make an untrusted script safe. Any global change must be evaluated for impact on other programs in the same environment.

## 9. Does `PATHEXT` apply to Linux, Bash, WSL, or Git Bash?

Do not apply the Windows `PATHEXT` mechanism verbatim to Unix-like shells.

- **Bash/Linux:** executable names are searched across `PATH` directories (typically separated by `:`), based on execute permissions and appropriate execution mechanisms. The `.sh` suffix is a naming convention, **not a requirement** to run a script that has a proper shebang and permissions. Bash does not use `PATHEXT` as its executable lookup rule.
- **WSL:** inside a Linux distribution, Bash uses Linux-style command lookup. WSL can support running Windows applications via OS interop if configured, but that does not turn Linux commands into `cmd.exe` commands driven by `PATHEXT`.
- **Git Bash/MSYS2/Cygwin:** run in a Unix-like environment on Windows; locating and executing Windows applications involves a compatibility layer and specific rules. Check the active shell and selected program using `type -a name` rather than assuming `cmd.exe` rules.
- **PowerShell on Linux/macOS:** still has aliases, functions, cmdlets, and external commands, but program lookup follows Unix-like environment rules; it does not apply a Windows-style `PATHEXT` list to look up `.exe`/`.cmd` files.

Verification example in Bash:

```bash
printf 'PATH=%s\n' "$PATH"
type -a python3
command -v python3
```

If a program does not exist, `type`/`command -v` may return an error; use that output to verify the actual environment.

## 10. Diagnosing command resolution issues at work

### Scenario A: `npm` works in cmd, but PowerShell reports an `npm.ps1` error

A common possibility is that PowerShell selects the `npm.ps1` script or another command name, while cmd selects the `npm.cmd` wrapper. Check:

```powershell
Get-Command npm -All
Get-Command npm.cmd
Get-Command npm.ps1
```

If you confirm `npm.cmd` is the right component and permitted to run, invoke `npm.cmd` explicitly. Never relax machine-wide execution policy before verifying which command type was actually selected.

### Scenario B: typing `python` runs the wrong version

On Windows, multiple `python.exe` files may exist in different directories; there may also be an app execution alias or wrapper created by an environment manager. Check per shell:

**Command Prompt:**

```bat
where.exe python
echo %PATH%
echo %PATHEXT%
```

**PowerShell:**

```powershell
Get-Command python -All
Get-Command python.exe -All
$env:PATH -split [IO.Path]::PathSeparator
```

If the first candidate is wrong, verify virtual environment configuration, `PATH` order, launcher programs, and directory permissions before editing the environment.

### Scenario C: script `build.bat` fails to run via the `build` command

Determine:

1. Is `build.bat` in the active directory or a directory searched by `PATH`?
2. Is `.BAT` in `PATHEXT` of the **exact process** making the call?
3. Is the shell `cmd.exe` or PowerShell? In PowerShell, check aliases/functions and how files in the current directory are invoked.
4. Is a same-named `build.exe`/`build.cmd` executable or `build.ps1` script shadowing it?
5. Is the file actually a valid batch file, and is it restricted by permissions or policies?

Explicitly invoke `.\build.bat` in PowerShell or `build.bat`/an explicit path in cmd once you have verified the file is trusted and exists.

### Scenario D: command works on laptop, fails in CI

CI may run under a different user, not load personal terminal environment variables, or use PowerShell instead of cmd. The runner's `PATH`/`PATHEXT` values may differ. Also, a different shell version may choose `tool.ps1` over `tool.cmd`. Log the **shell name, command type, resolved executable path, and exit status**, avoiding dumping all environment variables if sensitive values may be present.

Read-only diagnostic collection example in PowerShell:

```powershell
$PSVersionTable.PSVersion.ToString()
Get-Command tool -All -ErrorAction SilentlyContinue |
    Select-Object Name, CommandType, Source, Definition
$env:PATHEXT
```

Replace `tool` with the failing command name. Only after confirming the problem stems from search paths or extensions should you adjust `PATH`/`PATHEXT` at an appropriate scope.

## 11. Safe practical guidelines

1. **Probe command names using the right shell.** In cmd, inspect `where.exe` and internal commands; in PowerShell, check `Get-Command -All` so aliases, functions, cmdlets, or scripts are not missed.
2. **Prefer names with extensions/paths when determinism is needed.** For example `npm.cmd` or `& 'C:\Tools\tool.exe'` after verifying the file and source.
3. **Keep `PATH` and `PATHEXT` at the smallest required scope.** A temporary environment for a batch/script is easier to verify than editing Windows-wide configuration.
4. **Never trust a file solely because of a familiar extension.** Check origin, permissions, and location. A directory writable by an untrusted source on the search path can cause wrong-program execution.
5. **Do not solve errors by adding a slew of extensions to `PATHEXT`.** If a runtime is needed, invoking the runtime directly with the script file can be clearer.
6. **Quoting differs across shells.** In cmd, use double quotes for paths with spaces; in PowerShell, use `&` when executing a string containing a path. In Bash, use `./tool` or an appropriate path.
7. **Preserve the exit code of the invoked program.** `%ERRORLEVEL%` in batch, `$LASTEXITCODE` for native programs in PowerShell, and `$?` in Bash are distinct mechanisms; read status at the right moment so failures are not lost.

## 12. Self-check exercises

### Exercise 1 — Read the real `PATHEXT` on the machine

Open Command Prompt and run:

```bat
echo %PATHEXT%
where.exe ping
where.exe ping.exe
```

Answer: Is `.EXE` in `PATHEXT`? Which candidates do `where.exe ping` and `where.exe ping.exe` find? If the output differs from examples in the guide, how do your machine's environment values and software differ?

### Exercise 2 — Selecting commands in PowerShell

```powershell
Get-Command where -All
Get-Command where.exe -All
Get-Command ping -All
Get-Command ping.exe -All
```

Why might `where` not be the `where.exe` program? What information does `Get-Command` provide that `where.exe` does not?

### Exercise 3 — Reordering inside a dedicated batch file

Run `pathext-lab.cmd` from Section 7. Identify which run selects `lesson-tool.bat` and which selects `lesson-tool.cmd`. Use `where.exe lesson-tool` to inspect candidates, then explain why `call lesson-tool.cmd` specifies the target more clearly than `call lesson-tool`.

### Exercise 4 — Investigating the same command across two shells

Suppose a project installs both `build.cmd` and `build.ps1`:

- In `cmd.exe`, how should you check the name `build` and `PATHEXT` to know which wrapper can be invoked?
- In PowerShell, which command reveals both script types and native commands? If the script hits an execution policy error, what should you investigate before changing configuration?
- When you want to run **specifically** `build.cmd` from PowerShell, what syntax will you write?
- If CI runs in Bash on Linux, should you expect `build.cmd` to run automatically via `PATHEXT`?

**Expected outcome:** understand that `PATH` determines **where to search**, while `PATHEXT` helps determine **candidate extensions** on Windows; know how to verify the selected command in cmd and PowerShell, distinguish executables from scripts, and control the risk of running the wrong program due to name collisions.
