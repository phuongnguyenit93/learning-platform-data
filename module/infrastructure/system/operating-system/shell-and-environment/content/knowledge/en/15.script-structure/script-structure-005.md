# File Extensions and Execution Mechanisms on Windows

On Windows, the same file might run when invoked directly, require opening through an interpreter, or merely open in an associated application. For example:

~~~powershell
.\deploy.cmd
.\deploy.ps1
& 'C:\Tools\report.exe' --help
~~~

All three commands can be typed from PowerShell, yet **the system processes them differently**. A `.cmd` file is processed by Command Prompt's batch language; `.ps1` is a PowerShell script; `.exe` is typically a native executable run by the Windows loader. A `.sh` file requires a compatible shell environment such as Bash in WSL or Git Bash—**changing a file extension does not convert the programming language**.

The question "why does it work on my machine but not on another?" usually involves multiple factors: **file extension, interpreter, invocation command, `PATH` and `PATHEXT`, working directory, file associations, execution permissions/policies, encoding, and exit codes**.

This lesson belongs to the **Script Structure** chapter of the `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` module, focusing on organizing and running scripts, distinguishing Bash from PowerShell, configuring paths and environment variables, controlling I/O streams, and checking exit codes when automating tasks on Windows.

> **Scope:** Examples primarily target Windows 10/11 and PowerShell 7 or Windows PowerShell 5.1. Capabilities may be restricted by organizational administrative policies, Windows editions, installed software, and terminal environments. Files and commands in this lesson are learning examples; do not assume `C:\Tools` or tools like Git/Python already exist on the machine.

## 1. Learning Objectives

Upon completing this lesson, you will be able to:

- Distinguish the roles of `.exe`, `.com`, `.bat`, `.cmd`, `.ps1`, `.psm1`, `.psd1`, `.sh`, `.py`, and related formats.
- Explain why a **file extension is a hint about file type**, not a guarantee that the contents are runnable or safe.
- Select the right **interpreter**: `cmd.exe` for batch, `powershell.exe`/`pwsh.exe` for PowerShell, Bash for shell scripts, and Python for `.py`.
- Understand how Windows uses `PATH`, `PATHEXT`, command names, current directory, and file associations when finding and launching programs.
- Know why PowerShell generally requires `.\script.ps1` instead of simply typing `script.ps1` in the current directory.
- Invoke programs and scripts whose paths contain spaces using proper quoting and the call operator.
- Distinguish **running a script**, **dot-sourcing**, and **spawning a new PowerShell process**.
- Check errors using `%ERRORLEVEL%`/`exit /b` in batch or `$LASTEXITCODE`/`exit` in PowerShell.
- Recognize the impact of encoding, BOM, CRLF/LF, and shebangs when exchanging scripts between Windows and Unix-like systems.
- Build small wrappers from CMD to PowerShell or from Windows to WSL, preserving paths, arguments, and exit codes.
- Diagnose "not recognized", "running scripts is disabled", "access denied", and "file opens in editor instead of running" errors.

## 2. Distinguishing Executables from Files Requiring an Interpreter

A **native executable** contains code in a format that the OS loader or corresponding execution environment can load and run. A **script**, by contrast, contains statements in a language; it requires an interpreter that understands that language.

Examples:

| Illustrative File | Typical Format / Role | Processing Tool |
| --- | --- | --- |
| `tool.exe` | Windows executable, commonly PE | Windows loader; plus required runtime when applicable |
| `legacy.com` | `.com` extension, historically tied to COM-style executables | Depends on actual contents and Windows subsystem support |
| `deploy.bat` | Batch script | `cmd.exe` |
| `deploy.cmd` | Command script | `cmd.exe` |
| `deploy.ps1` | PowerShell script | Windows PowerShell or PowerShell 7+ |
| `helpers.psm1` | PowerShell script module | PowerShell module system, typically via `Import-Module` |
| `helpers.psd1` | PowerShell data file / module manifest | Parsed by PowerShell per data/manifest rules |
| `build.sh` | Shell script, usually written for Bash/POSIX shell | Appropriate Bash/`sh` via WSL, Git Bash, MSYS2, etc. |
| `build.py` | Python script | Installed Python interpreter/launcher |
| `job.vbs` | VBScript | Windows Script Host if installed/enabled |
| `job.js` | JScript for Windows Script Host (not Node.js by default) | `cscript.exe`/`wscript.exe` where supported |

**Key point:** `.ps1` differs from `.psm1` and `.psd1`. A module or manifest file must not be treated simply as "a renamed `.ps1` script." Each has its own loading and usage contract.

Likewise, a `.js` file could contain JavaScript for Node.js, a browser, or Windows Script Host. **Looking solely at the file extension does not identify the right runtime.**

## 3. The File Extension Does Not Decide Everything About Execution

Windows has several paths that turn a file path into an action:

1. A shell such as `cmd.exe` parses the command and resolves the program or script to invoke.
2. PowerShell parses the statement and searches for commands using metadata and precedence rules.
3. OS APIs can create a **new process** for a compatible executable.
4. Another mechanism can use **file associations** to open the file in a linked application.
5. Security policies, access permissions, file format, and CPU architecture can block or fail execution.

Consequently:

- `.exe` does not mean every executable runs on every Windows version: DLLs/runtimes may be missing, architecture may mismatch, the file may be corrupt, or policy may block it.
- `.ps1` does not mean double-clicking executes the script. On many machines, opening it launches an editor.
- `.sh` is not natively interpreted by Windows as Bash merely because of the `.sh` extension.
- A file without an extension can sometimes still be a valid executable or handled by another runtime, yet how it is invoked depends on the system and shell.
- Renaming `report.txt` to `report.exe` **does not turn text into an executable program**.

### Command Resolution Diagram

~~~mermaid
flowchart TD
    A["User enters command name or path"] --> B{"Which shell is running?"}
    B -->|cmd.exe| C["Builtin? PATH / PATHEXT? .bat/.cmd?"]
    B -->|PowerShell| D["Alias / function / cmdlet / script / native command?"]
    C --> E["cmd.exe processes batch or invokes executable / handler"]
    D --> F["PowerShell runs script / native executable"]
    E --> G["Permissions, policy, runtime, paths, arguments"]
    F --> G
    G --> H["stdout / stderr / exit status"]
~~~

The diagram shows that the decision does not depend solely on the extension: **the shell and execution mechanism** are part of the contract.

## 4. `.exe` Files: Native Programs and Process Creation

On modern Windows, many `.exe` programs use the **Portable Executable (PE)** format. When a shell launches them, Windows uses appropriate process-creation and code-loading mechanisms; the program may require additional DLLs, runtimes, or privileges.

From PowerShell:

~~~powershell
& 'C:\Tools\report.exe' --help
~~~

From CMD:

~~~bat
"C:\Tools\report.exe" --help
~~~

The example path contains a directory that may not exist; substitute an actual program.

### Launching an Executable Is Not the Same as Opening via File Association

With native executables, the shell can usually launch the program directly. When you double-click a document file, however, Windows can use **file associations** to open the corresponding application. These are two different handling paths.

At the system level, APIs such as `CreateProcess` and `ShellExecuteEx` serve distinct purposes:

- `CreateProcess` focuses on creating a process for an appropriate executable.
- `ShellExecuteEx` can act on files/documents via registered associations or verbs, in addition to launching applications.

Do not deduce that because **double-clicking opens a file**, you can invoke that path as a native executable from PowerShell.

### `.com` Requires Historical Context

`.com` originated historically from DOS programs using the COM layout; on modern Windows, support for running legacy DOS-style executables depends on architecture and compatibility layers. `.com` still commonly appears in `PATHEXT`, yet **you should not assume an old 16-bit `.com` runs directly on modern 64-bit Windows**.

## 5. `.bat` and `.cmd`: Batch Scripts Interpreted by `cmd.exe`

The two common extensions for batch scripts are `.bat` and `.cmd`. In typical cases, both are processed using the **Command Prompt** language, not PowerShell:

~~~bat
@echo off
setlocal

echo Starting batch job...
echo Current directory: %CD%
echo First argument: %~1

endlocal
exit /b 0
~~~

Explanation:

- `@echo off` disables echoing each command to the console.
- `setlocal` begins a local environment scope for batch changes.
- `%CD%` represents the current working directory per `cmd.exe` rules.
- `%~1` reads the first positional parameter after stripping surrounding quotation marks per batch syntax.
- `exit /b 0` exits the current batch with code 0 without intentionally closing the calling `cmd.exe` session.

### Differences Between `.bat` and `.cmd`

For most modern batch automation, the two extensions behave similarly and share `cmd.exe` grammar. However, there are **historical and edge-case differences** in how Command Prompt handles them, particularly regarding `ERRORLEVEL` behavior for certain builtins and legacy compatibility cases.

Therefore:

- Do not claim `.bat` and `.cmd` are **always strictly identical**.
- If writing new scripts for Windows NT and modern Windows, `.cmd` is a common choice.
- If you must support a legacy tool or system requiring `.bat`, follow that contract.
- **Do not rename between the two extensions as an automatic fix**, especially when the script relies on builtin status or legacy batch behavior.

### Batch Does Not Use Bash Variable Syntax

~~~bat
set "MODE=staging"
echo %MODE%
~~~

is not equivalent to:

~~~bash
MODE='staging'
printf '%s\n' "$MODE"
~~~

Each interpreter has its own variable syntax, quoting, conditionals, and error handling.

## 6. `call` When One Batch Script Calls Another

A common problem: you write `main.cmd`, need to run `helper.cmd`, and then continue in `main.cmd`.

Clear pattern:

~~~bat
@echo off
setlocal

echo Before helper
call "%~dp0helper.cmd"
set "HELPER_RC=%ERRORLEVEL%"

echo Helper returned: %HELPER_RC%
if not "%HELPER_RC%"=="0" exit /b %HELPER_RC%

echo After helper
exit /b 0
~~~

Here:

- `call` instructs `cmd.exe` to **return control to the calling batch** after the helper finishes.
- `%~dp0` expands to **the drive and directory containing the running batch**, locating the helper in the same folder.
- Quotes around the path protect spaces in directory names.
- `%ERRORLEVEL%` is saved **immediately after the helper** so later commands do not overwrite the status.
- `exit /b` returns the code to the caller.

**Do not omit `call` when invoking another batch file from inside a batch file if subsequent steps still need to run.** Under `cmd.exe` control flow, calling another batch without `call` can transfer control to that batch instead of returning to the next line in the caller.

### Arguments in Batch

~~~bat
@echo off
echo Argument 1: %~1
echo Argument 2: %~2
echo All argument tokens: %*
~~~

`%*` represents the supplied arguments per batch syntax, yet **is not a structured argument array** like PowerShell or Bash. When reconstructing a command from `%*`, understand quoting and metacharacters accurately; never feed untrusted input into a new command string and invoke it as code.

## 7. `.ps1`: PowerShell Scripts Are Not Batch Scripts

A `.ps1` file contains PowerShell statements:

~~~powershell
param(
    [Parameter(Mandatory = $true)]
    [string]$Name,

    [ValidateRange(1, 10)]
    [int]$Attempts = 1
)

Write-Output "Hello $Name; attempts=$Attempts"
~~~

Save the example as `hello.ps1` and run it from a PowerShell session by path:

~~~powershell
.\hello.ps1 -Name 'Lan Nguyen' -Attempts 2
~~~

In PowerShell, `.\` indicates a relative path in **the current directory**. This is Windows path syntax; in PowerShell running on Unix-like systems, you can use `./hello.ps1`.

### `param(...)` Is the Script's Parameter Contract

A PowerShell script can declare typed, validated parameters. When invoked:

~~~powershell
.\hello.ps1 -Name 'Lan Nguyen' -Attempts 2
~~~

PowerShell parameter binding accepts `-Name` and `-Attempts`, converts types where permitted, validates constraints, and only then runs the body.

This differs from batch's `%1`/`%2` and Bash's `$1`/`$2`. Do not use the same syntax snippet across the three languages.

### `.ps1` Is Not Automatically Recognized by `cmd.exe` as PowerShell Code

Typing in CMD:

~~~bat
.\hello.ps1
~~~

is not a **guaranteed** way to run the script with PowerShell. Depending on associations, policy, and environment, the command may not be found, may be denied, or may open in another app. The explicit way is to call the right interpreter:

~~~bat
powershell.exe -NoProfile -NonInteractive -File ".\hello.ps1" -Name "Lan Nguyen"
~~~

Or PowerShell 7 if `pwsh.exe` is installed:

~~~bat
pwsh.exe -NoProfile -NonInteractive -File ".\hello.ps1" -Name "Lan Nguyen"
~~~

Do not assume `pwsh.exe` is pre-installed on every Windows machine.

## 8. PowerShell 5.1 vs. PowerShell 7: Choosing the Right Executable

Two common command names:

| Program Name | Description |
| --- | --- |
| `powershell.exe` | Windows PowerShell, commonly version **5.1** built into modern Windows |
| `pwsh.exe` | PowerShell 7+ installed separately or deployed by the organization |

Check the version inside PowerShell:

~~~powershell
$PSVersionTable.PSVersion
$PSVersionTable.PSEdition
~~~

Check whether the executables can be located:

~~~powershell
Get-Command powershell.exe -CommandType Application -ErrorAction SilentlyContinue
Get-Command pwsh.exe -CommandType Application -ErrorAction SilentlyContinue
~~~

**Do not claim the two are 100% compatible.** PowerShell 7 brings runtime, native pipeline, argument-passing, and encoding improvements; Windows PowerShell 5.1 behaves differently in several areas, especially UTF-8 without BOM and native executable arguments.

### Running a Script in a New PowerShell Process

~~~powershell
& pwsh.exe -NoProfile -NonInteractive -File '.\hello.ps1' -Name 'Lan Nguyen'
$rc = $LASTEXITCODE
Write-Output "Child PowerShell exit code: $rc"
~~~

This snippet runs only when `pwsh.exe` is present. It spawns **a separate PowerShell process**, rather than running code in the current scope.

For Windows PowerShell:

~~~powershell
& powershell.exe -NoProfile -NonInteractive -File '.\hello.ps1' -Name 'Lan Nguyen'
$rc = $LASTEXITCODE
~~~

Depending on runtime, encoding, and parameters, results can vary. For reliable automation, identify the exact supported PowerShell edition and test on the real deployment environment.

## 9. Running `.ps1` in PowerShell: `&`, Paths, and Dot-Sourcing

PowerShell provides at least three ways to work with a script.

### Method A — Invoke the Script by Path

~~~powershell
.\hello.ps1 -Name 'Lan Nguyen'
~~~

This runs the script at a relative path. The script normally runs in the invocation's **script scope**, without automatically exporting its local variables and functions to the caller's scope.

### Method B — Call Operator `&`

When the path is stored in a variable or contains spaces:

~~~powershell
$scriptPath = 'C:\Work\My Scripts\hello.ps1'

& $scriptPath -Name 'Lan Nguyen'
~~~

`&` tells PowerShell to **invoke the command name or path** stored in the variable's value. The path stays **a single value**, with no need to concatenate it into a text command statement.

Compare:

~~~powershell
# Only outputs the string content:
$scriptPath

# Executes the script at the path stored in the variable:
& $scriptPath -Name 'Lan Nguyen'
~~~

**Never use `Invoke-Expression` to execute a path stored in a variable.** It re-parses data as PowerShell code, increasing command injection risk.

### Method C — Dot-Sourcing `.`

~~~powershell
. .\functions.ps1
~~~

Between the dot and the path is **a space**. Dot-sourcing runs the contents in the **current scope**, suitable when a file intentionally defines functions or variables meant to persist after loading.

Example `functions.ps1`:

~~~powershell
function Get-Greeting {
    param([string]$Name)
    "Hello $Name"
}
~~~

In a PowerShell session:

~~~powershell
. .\functions.ps1
Get-Greeting -Name 'Lan'
~~~

**Note:** Dot-sourcing brings scope changes into the current session. If the file assigns/removes variables, changes location, or calls commands with side effects, those changes can affect the caller. Only dot-source **code you trust and intend to load into the current scope**.

| Invocation | Process | Scope / State Sharing |
| --- | --- | --- |
| `.\hello.ps1` | Current PowerShell | Invocation's script scope |
| `& $scriptPath` | Current PowerShell | Executes script/command via call operator |
| `. .\functions.ps1` | Current PowerShell | Dot-sources into current scope |
| `pwsh -File .\hello.ps1` | New PowerShell process | Child process scope, environment, and exit status |

## 10. `.psm1` and `.psd1`: PowerShell Module Structure

A PowerShell script can evolve into a **module** to manage exported functions and cmdlets.

### Script Module `.psm1`

Example `Tools.psm1`:

~~~powershell
function Get-TaskName {
    param([string]$Name)
    "Task: $Name"
}

Export-ModuleMember -Function Get-TaskName
~~~

Load into PowerShell:

~~~powershell
Import-Module '.\Tools.psm1'
Get-TaskName -Name 'backup'
~~~

Exported functions become accessible under module rules. Modules have their own scope and import mechanism; do not treat one like a `.ps1` script executed directly to complete a task.

### Module Manifest `.psd1`

`.psd1` typically contains PowerShell data acting as a module manifest, describing metadata, root module, version, exports, and dependencies under PowerShell rules.

Never execute a manifest like arbitrary configuration via `Invoke-Expression`. PowerShell provides dedicated APIs/cmdlets for data and manifests; manifest files must still come from trusted sources because they participate in module loading.

**Lesson scope:** Recognizing how modules are loaded/run is enough here; building full modules, code signing, and module distribution are dedicated advanced topics.

## 11. `PATH`: Where Does Windows Search for Commands?

The `PATH` environment variable normally holds directories searched by shells or command lookup mechanisms. On Windows, `PATH` entries are typically separated by **semicolons `;`**.

In CMD:

~~~bat
echo %PATH%
~~~

In PowerShell:

~~~powershell
$env:PATH
$env:PATH -split ';'
~~~

Key differences from Unix-like systems:

| Component | Windows (CMD/PowerShell) | Bash/Unix-like |
| --- | --- | --- |
| PATH variable | `%PATH%` in CMD; `$env:PATH` in PowerShell | `$PATH` |
| Common delimiter | `;` | `:` |
| Example path | `C:\Tools\bin` | `/usr/local/bin` |
| Calling executable in current dir | CMD commonly searches per current-directory rules | Bash normally does not search current directory unless `.` is in PATH |
| PowerShell calling local file | Typically `.\tool.exe` or `.\task.ps1` | `./tool` or explicit path |

### PATH Does Not Contain Filenames

A common mistake:

~~~powershell
# Not the intended PATH structure:
# $env:PATH += ';C:\Tools\report.exe'
~~~

PATH lists **directories**, not individual executables. The right way if you intentionally add a directory for the current session:

~~~powershell
$env:PATH = 'C:\Tools;' + $env:PATH
~~~

This is illustrative only; do not run it if `C:\Tools` does not exist or is untrusted. Modifying `$env:PATH` in a PowerShell session only changes the environment for **the current process and subsequent child processes**, without permanently editing User/System PATH.

**Security:** Prepending an uncontrolled directory to PATH can cause commands to accidentally run a same-named executable there. Add only trusted directories and verify lookup precedence.

## 12. `PATHEXT`: Which File Extensions Are Tried When Typing a Command Name?

In Command Prompt, the `PATHEXT` variable lists the extensions considered executable when a user types a command name **without an extension**.

~~~bat
echo %PATHEXT%
~~~

A common list starts with:

~~~text
.COM;.EXE;.BAT;.CMD
~~~

The actual list may contain more extensions or a different order depending on installation and software. Do not assume a hardcoded list on every machine.

For example, if an eligible directory contains `report.cmd`, then in many CMD setups:

~~~bat
report
~~~

can locate and invoke `report.cmd` using search rules and `PATHEXT`.

### `PATHEXT` Order Matters

If the same location holds multiple files sharing the base name, such as:

~~~text
report.exe
report.cmd
~~~

which file the shell selects can depend on **extension order, paths, current directory, and active lookup rules**. Do not assume typing `report` will always run `report.cmd` simply because you just created it.

**How to eliminate ambiguity:** specify the full path and desired extension:

~~~bat
"C:\Tools\report.cmd"
~~~

or:

~~~powershell
& 'C:\Tools\report.exe'
~~~

### `PATHEXT` Does Not Install an Interpreter

Adding `.PY` or `.PS1` to `PATHEXT` **does not install Python or PowerShell**, does not bypass policies, and does not guarantee suitable file associations. For critical scripts, **explicitly invoking the interpreter** is far more reliable than relying on machine `PATHEXT` or associations.

## 13. How Do CMD and PowerShell Differ When Finding Commands?

A common surprise:

- In CMD, users can often run `task.cmd` in the current directory simply by typing its name.
- In PowerShell, when an executable or script resides only in the current directory and that directory is not on PATH, users generally must write an **explicit path** such as `.\task.cmd` or `.\task.ps1`.

### CMD

~~~bat
cd /d "C:\Work\Scripts"
task.cmd
~~~

CMD can locate `task.cmd` in the current directory under its command search rules.

### PowerShell

~~~powershell
Set-Location -LiteralPath 'C:\Work\Scripts'

.\task.cmd
.\task.ps1
~~~

If you type only:

~~~powershell
task.ps1
~~~

PowerShell can report the command name is not recognized even though `task.ps1` exists in the current directory, because command discovery **does not treat the current directory as part of PATH** the way CMD does.

### Why Did PowerShell Design It That Way?

Requiring `.\` makes **the intent to invoke a local file** explicit and reduces the risk of accidentally executing a same-named file in an untrusted directory. Yet this is **not an absolute sandbox**: PATH, aliases/functions, policies, permissions, and file origins still need control.

## 14. Checking Which Program Will Actually Run

When `python`, `git`, or `tool` runs the wrong version, do not guess from the name.

### In CMD

~~~bat
where.exe python
where.exe git
where.exe pwsh
~~~

`where.exe` finds matching files using Windows path and extension rules. It does not report PowerShell aliases or functions since those are not executables on PATH.

### In PowerShell

~~~powershell
Get-Command python -All
Get-Command git -All
Get-Command task -All
~~~

`Get-Command` inspects PowerShell command discovery, identifying **aliases, functions, cmdlets, scripts, and applications**.

To locate the native executable specifically:

~~~powershell
Get-Command git -CommandType Application -ErrorAction SilentlyContinue
~~~

If you type `where` in PowerShell, that name may be an **alias for `Where-Object`**, not `where.exe`. Explicitly type **`where.exe`** when you want the Windows tool.

### Which Command Takes Precedence?

PowerShell has **command precedence** rules: alias/function/cmdlet/script/application resolution does not always follow PATH file order alone. A function or alias can shadow the executable you intended to call. Therefore:

- Use `Get-Command -All` to inspect candidates.
- Use an **explicit path** when calling the exact program is mandatory.
- Do not assume `where.exe name` and `Get-Command name` always report identical results.

## 15. Quoting: Windows Paths Containing Spaces

The path:

~~~text
C:\Work\My Scripts\deploy.ps1
~~~

contains spaces. If split into multiple tokens, the shell can misinterpret the program name and arguments.

### PowerShell

~~~powershell
$path = 'C:\Work\My Scripts\deploy.ps1'

& $path -Target 'staging'
~~~

`$path` holds the entire path. The call operator `&` executes the specified file; **do not embed quotes inside the variable value** to "fix" parsing.

### CMD

~~~bat
"C:\Work\My Scripts\deploy.cmd" "staging"
~~~

CMD quoting belongs to `cmd.exe` syntax and differs from PowerShell and Bash, particularly when arguments contain quotes, `%`, `!`, `^`, `&`, `|`, `<`, or `>`.

### Do Not Build a Text Command Line and Re-Evaluate It

Avoid:

~~~powershell
# Not recommended with dynamic data:
# $command = 'C:\Tools\report.exe "' + $userInput + '"'
# Invoke-Expression $command
~~~

`Invoke-Expression` parses a string as **PowerShell code**, which can turn untrusted data into operators or statements. Use a **separate executable path** and **argument array**:

~~~powershell
$exe = 'C:\Tools\report.exe'
$argsForExe = @('--target', 'staging', '--output', 'C:\Reports\Daily Report.json')

& $exe @argsForExe
~~~

With native executables, PowerShell translates values into argv. Cases with **embedded quotes or empty arguments** also depend on the PowerShell version and native argument passing behavior; test with an argv-printing program if your data is complex.

## 16. Right Extension, Still Won't Run: Execution Policy

On Windows, PowerShell has an **Execution Policy** governing loading/running scripts in applicable situations. If policy blocks a `.ps1`, the message may state that running scripts is disabled or the script lacks a required signature.

Inspect the actual policy:

~~~powershell
Get-ExecutionPolicy
Get-ExecutionPolicy -List
~~~

Common scopes:

| Scope | Meaning |
| --- | --- |
| `MachinePolicy` | Policy from machine-level Group Policy if configured |
| `UserPolicy` | Policy from user-level Group Policy if configured |
| `Process` | Setting for the PowerShell session/process per policy rules |
| `CurrentUser` | Setting for the current user |
| `LocalMachine` | Machine-wide setting, may require elevated rights |

Precedence order and organizational policy determine the final effective setting; changing a lower-precedence scope **does not necessarily override** Group Policy.

### Common Policy Names

- `Restricted`: restricts script execution per Windows PowerShell rules.
- `RemoteSigned`: enforces differing requirements for remote-origin scripts versus local scripts.
- `AllSigned`: requires valid signatures for scripts per policy.
- `Unrestricted`: more permissive, though warnings/restrictions can still apply.
- `Bypass`: reduces checks at the Execution Policy layer; **must not be treated as the default way to silence errors**.

**Crucially:** Execution Policy **is not an absolute security boundary**. It does not replace NTFS permissions, AppLocker/WDAC, endpoint protection, digital signatures, code origin verification, or organizational approval workflows.

### Handling Policy Blocks Properly

1. Inspect `Get-ExecutionPolicy -List` to see which scope is in effect.
2. Determine where the script came from and whether it is **authorized to run** in this environment.
3. If the script is signed, inspect it with `Get-AuthenticodeSignature` and proper trust validation.
4. For files downloaded from the Internet, understand **Mark of the Web** and `RemoteSigned`; do not strip origin marks unless verified and permitted.
5. Consult administrative policy before altering Execution Policy. Do not disable policy just to run a script of unknown origin.

On PowerShell running outside Windows, Execution Policy behaves/enforces differently and should not be assumed identical to Windows.

## 17. Mark of the Web, Digital Signatures, and File Origin

Files downloaded from the Internet or received from certain sources may carry a security zone marker commonly called **Mark of the Web (MOTW)** on Windows. Under PowerShell policies like `RemoteSigned`, this origin status can determine whether a script may run or must be signed.

Inspect signatures when appropriate:

~~~powershell
Get-AuthenticodeSignature -LiteralPath '.\deploy.ps1'
~~~

The result reports the system signature status and file details. A valid signature proves properties about the signer and integrity along the trust chain, **not that the script logic is bug-free or benign**.

PowerShell provides `Unblock-File` to remove the zone marker under Windows rules. Use it only when **the origin is verified and policy permits**; do not blindly put it inside every wrapper as a mandatory step.

**Do not confuse:** PowerShell policy does not apply identically to `.cmd`, `.exe`, or scripts of other runtimes. Those files can still be inspected or blocked by Windows Defender, SmartScreen, WDAC, AppLocker, or other security controls via their own mechanisms.

## 18. File Associations and Double-Clicking Differ from Terminal Execution

In Windows Explorer, double-clicking a file triggers a registered **file association**:

- A text file opens in an editor.
- A document opens in its corresponding application.
- A `.ps1` file often opens for editing rather than executing.
- A `.py` file may run via an association or open in an editor depending on configuration.

Therefore, **"double-clicking works" is not an equivalent check to "the terminal executes the script successfully."**

### Tools for Inspecting Associations

In CMD, for extensions with traditional associations:

~~~bat
assoc .py
ftype
~~~

`assoc` and `ftype` are CMD commands related to file types and registered open commands. Modern Windows application defaults also involve per-user association layers and Windows APIs; hence their output **is not the full picture** for every double-click behavior.

### Running via Automation

In CI, Task Scheduler, or job runners, prefer invoking the interpreter/executable **explicitly**:

~~~text
Program: pwsh.exe
Arguments: -NoProfile -NonInteractive -File "C:\Jobs\deploy.ps1"
~~~

This example works only if `pwsh.exe` is available and organization policy permits running scripts. For high reliability, specify the **absolute path to an approved PowerShell executable**, rather than relying on PATH.

## 19. `.sh` on Windows: Requires a Compatible Bash Environment

A file containing:

~~~bash
#!/usr/bin/env bash
set -euo pipefail

printf 'Bash is running\n'
~~~

is commonly saved with `.sh`. On Linux/macOS, when run directly as an executable, the shebang helps the OS choose the interpreter via Unix mechanics. On native Windows, however:

- `cmd.exe` **does not understand** Bash's `set -euo pipefail` syntax.
- PowerShell **does not interpret** `#!/usr/bin/env bash` via Unix script execution mechanics.
- Renaming `build.sh` to `build.cmd` does not translate the language.
- To run it, you need an **appropriate Bash interpreter**.

Common environments:

| Environment | Approach |
| --- | --- |
| **WSL** | Bash running inside a Windows Subsystem for Linux environment |
| **Git Bash** | Bash and Unix-like utilities via compatibility layer bundled with Git for Windows |
| **MSYS2** | Unix-like shell/runtime supporting many Windows workflows |
| **Linux machine / Linux container** | Bash/`sh` running directly on the target Linux system |

Do not assume a `.sh` script runs identically across WSL, Git Bash, and MSYS2: filesystems, path mappings, symlinks, permissions, locales, and utilities can differ.

## 20. Running Bash Scripts in WSL

If a WSL distribution is installed and configured, Windows can invoke programs inside Linux via `wsl.exe`.

Example from PowerShell/CMD:

~~~text
wsl.exe --exec bash /mnt/c/Work/scripts/build.sh
~~~

This example applies when the Linux path `/mnt/c/Work/scripts/build.sh` actually exists inside WSL. Windows path:

~~~text
C:\Work\scripts\build.sh
~~~

commonly maps to `/mnt/c/...` in standard WSL setups, though mount paths can be customized. **Do not manually construct a Linux path from an arbitrary Windows path** without verifying the mount mapping.

### Shells and Paths Are Two Different Worlds

In PowerShell:

~~~powershell
$env:HOME
$env:USERPROFILE
~~~

are not guaranteed to match:

~~~bash
printf '%s\n' "$HOME"
~~~

inside WSL. WSL has its own Linux filesystem, shell environment, and PATH rules; environment variable sharing between Windows and WSL is conditional.

If a script depends on Linux tools such as `sed`, `awk`, `find`, or `bash`, verify they exist **inside the exact WSL distro**, not merely as native Windows ports on PATH.

### CRLF Can Break the Shebang

A Bash script with Windows CRLF can fail due to `\r` characters at the end of the shebang or commands. Save Unix-like scripts with **LF** when the runtime expects LF. This is a **file byte-content issue**, not merely a `.sh` extension issue.

## 21. Git Bash: Shell Compatibility, Not Full Linux

Git Bash on Windows provides Bash and common Unix-like tools. You can run:

~~~bash
bash ./build.sh
~~~

when Bash and the file are available in that environment.

However, keep in mind:

- Paths like `C:\Work\...` often need a different form in Bash/MSYS.
- A Unix-like utility may differ in flags and paths from its Linux counterpart.
- Native Windows programs invoked from Git Bash may undergo special path/argument translation rules.
- File permissions, symlinks, and signal behavior may differ from a Linux machine.

When authoring **cross-platform** scripts, decide explicitly whether the target is Bash on Linux/WSL, Git for Windows Bash, PowerShell, or CMD. "Having Bash" does not automatically mean full system equivalence.

## 22. `.py` Files: Python and the Python Launcher

A `.py` file contains Python source code and needs an appropriate interpreter:

~~~python
import sys

print("Python executable:", sys.executable)
print("Arguments:", sys.argv[1:])
~~~

Suppose it is saved as `show_args.py`. From CMD, when the Python launcher is installed and supports this invocation:

~~~bat
py -3 show_args.py "one argument"
~~~

If the `python` executable is on PATH:

~~~bat
python show_args.py "one argument"
~~~

From PowerShell:

~~~powershell
& python '.\show_args.py' 'one argument'
~~~

**Do not assume both `py` and `python` always work.** Python installations on Windows, the launcher/installer, and App Execution Aliases vary per machine. Check:

~~~powershell
Get-Command py -All -ErrorAction SilentlyContinue
Get-Command python -All -ErrorAction SilentlyContinue
~~~

If `python` opens Microsoft Store or points to an alias rather than your intended interpreter, fix which executable is resolved instead of immediately editing the script contents.

### File Associations for `.py` Should Not Be an Automation Contract

One machine may let you invoke `script.py` via association/`PATHEXT`; another may open an editor. For reliable CI, invoke the **explicit interpreter and supported version**, such as the Python path inside a virtual environment.

## 23. Encoding, BOM, and Line Endings on Windows

Identical visible text in an editor can behave differently if **byte encodings** differ.

### Windows PowerShell 5.1 vs. PowerShell 7+

- Windows PowerShell 5.1 has different defaults and file-reading behavior than PowerShell 7+, particularly with **UTF-8 without BOM containing non-ASCII characters**.
- PowerShell 7+ generally defaults to **UTF-8 without BOM** for many text operations.
- If a `.ps1` script contains Vietnamese text and must run under **Windows PowerShell 5.1**, using an appropriate encoding such as **UTF-8 with BOM** is a common compatibility choice.
- In multi-runtime systems, verify **the exact encoding required by the interpreter and reader**, rather than relying solely on the extension.

### CMD/Batch and Code Pages

Batch files go through `cmd.exe` and Windows console code page mechanics. Vietnamese characters in `.cmd`/`.bat` may display or parse incorrectly if the file encoding and active code page mismatch.

For broadly compatible batch files, keep syntax and control characters simple, and let **PowerShell or Python** handle complex Unicode data where appropriate. Do not expect `chcp 65001` to solve every encoding issue across all native tools.

### CRLF and LF

| System and Context | Common Convention | Warning |
| --- | --- | --- |
| Batch `.cmd`/`.bat` on Windows | CRLF common | How editors save BOM/encoding can affect parsing |
| PowerShell `.ps1` on Windows | CRLF or LF usually accepted | Encoding and policy matter more than just changing line endings |
| Bash `.sh` on Linux/WSL | LF | CRLF can inject unintended `\r` into shebang or commands |
| Python `.py` | Usually handles multiple newline styles | Source encoding and interpreter still need to match |

**Extension, encoding, and line endings are three distinct decisions.** Changing the extension fixes neither BOM/CRLF nor the interpreter.

## 24. A Unix `#!` Shebang Does Not Replace Windows Launchers

On Unix-like systems:

~~~bash
#!/usr/bin/env bash
~~~

at the top of a file can be used by the kernel or exec mechanism to pick an interpreter when executed directly in a shebang-supporting way.

In CMD and PowerShell on Windows, however, **a shebang is not a general-purpose interpreter selector** for arbitrary file types. A `.sh` file with `#!/usr/bin/env bash` still requires invoking a compatible Bash environment.

### Avoid Confusing Shebangs with PowerShell Comments

PowerShell uses `#` for comments; a line starting with `#!` is syntactically a comment to PowerShell, yet **does not make Windows automatically launch Bash** when invoked from CMD or PowerShell.

### Invoking Bash Explicitly

~~~bash
bash ./build.sh
~~~

Here the user explicitly specifies the `bash` interpreter, removing reliance on Windows file associations.

## 25. Choosing the Working Directory and Script Path

Scripts frequently deal with two distinct concepts:

- **Working directory:** where the process is currently executing; relative paths are normally resolved from here.
- **Script directory:** the folder containing the script file.

These two locations **are not necessarily the same**. Running:

~~~powershell
& 'C:\Jobs\deploy.ps1'
~~~

from `C:\Users\Lan` does not mean PowerShell automatically changes directory to `C:\Jobs`.

### In PowerShell

The automatic variable `$PSScriptRoot` typically points to the directory containing the running script or module:

~~~powershell
$scriptConfig = Join-Path -Path $PSScriptRoot -ChildPath 'config.json'

if (-not (Test-Path -LiteralPath $scriptConfig -PathType Leaf)) {
    throw "Missing config: $scriptConfig"
}
~~~

Use `Join-Path` to build paths relative to the script directory instead of assuming the current directory is where the script lives.

### In Batch

`%~dp0` typically resolves to the directory containing the running batch file:

~~~bat
@echo off
setlocal

set "CONFIG=%~dp0config.ini"
if not exist "%CONFIG%" (
    >&2 echo Config file not found.
    exit /b 2
)

echo Config: %CONFIG%
exit /b 0
~~~

### With Bash

A Bash script can determine its own path via `BASH_SOURCE` to locate bundled resources, though symlinks, sourcing, working directory, and relative paths require care. Do not write a "get script dirname" snippet and assume it yields a canonical physical path in every context.

**Rule:** Caller-dependent paths should be parameters; resources bundled beside the script should be resolved via the script directory where appropriate.

## 26. Exit Codes in `.cmd` and `.bat`

In Command Prompt, `ERRORLEVEL` typically reflects the status of the most recent command or program per CMD mechanics.

~~~bat
@echo off
setlocal

where.exe git >NUL 2>&1
set "RC=%ERRORLEVEL%"

if not "%RC%"=="0" (
    >&2 echo Git not found in PATH.
    exit /b 127
)

echo Git is available.
exit /b 0
~~~

Notes:

- `set "RC=%ERRORLEVEL%"` captures the status right after `where.exe`.
- `exit /b 127` exits the current batch and returns code 127 per the example's contract; 127 is not a mandatory universal standard for every Windows program.
- CMD's `if errorlevel 1` checks **greater than or equal to 1**, not strict equality to 1.
- Inside a `(...)` block, `%VAR%` may be expanded when the entire block is parsed, yielding the old value if modified and read within the same block.

### Caution Inside Parenthesized Blocks

~~~bat
@echo off
setlocal

set "X=old"
(
    set "X=new"
    echo X=%X%
)
~~~

The `echo` inside the block can still display `old` due to **parse-time percent expansion**. Delayed expansion `!X!` solves some cases, though you must account for data containing literal `!` characters.

Do not copy Bash variable and exit-status patterns verbatim to `cmd.exe`.

## 27. Exit Codes of PowerShell Scripts and Native Executables

In PowerShell, two concepts are easily confused:

- `$?`: PowerShell's **Boolean** success/failure status.
- `$LASTEXITCODE`: numeric exit code of the last **native executable** or command updating this variable per PowerShell rules.

Example invoking Git:

~~~powershell
& git status --short
$rc = $LASTEXITCODE

if ($rc -ne 0) {
    throw "git status failed: $rc"
}
~~~

You must read `$LASTEXITCODE` **immediately after the relevant native command**, before another native command can overwrite it.

### Returning an Explicit Exit Code from a PowerShell Script

File `task.ps1`:

~~~powershell
param(
    [string]$InputPath
)

if ([string]::IsNullOrWhiteSpace($InputPath)) {
    [Console]::Error.WriteLine('InputPath is required')
    exit 2
}

Write-Output "Input: $InputPath"
exit 0
~~~

When invoked via a child process:

~~~powershell
& pwsh.exe -NoProfile -NonInteractive -File '.\task.ps1' -InputPath 'data.txt'
$rc = $LASTEXITCODE
Write-Output "PowerShell process exit code: $rc"
~~~

`exit 2` is used to **explicitly return code 2** to the process launched with `-File`. If a script raises an unhandled terminating error, how the PowerShell process sets its exit status depends on invocation mode and edition; check the contract and test empirically.

### Non-Equivalence When Invoking in the Same Session

~~~powershell
.\task.ps1 -InputPath 'data.txt'
~~~

differs from spawning a new `pwsh.exe` via `-File`. Scope rules, process state mutations, and how the caller observes errors must be chosen based on **invocation method**, not merely the `.ps1` extension.

## 28. CMD Wrapper Calling PowerShell: A Small Implementation Pattern

Some automation tools or double-click workflows expect a `.cmd` entry point while main logic is written in PowerShell.

Intended layout:

~~~text
C:\Jobs\
  run.cmd
  task.ps1
~~~

File `run.cmd`:

~~~bat
@echo off
setlocal

set "SCRIPT=%~dp0task.ps1"

where.exe pwsh.exe >NUL 2>&1
if not errorlevel 1 goto run_pwsh

>&2 echo PowerShell 7 was not found.
exit /b 127

:run_pwsh
pwsh.exe -NoProfile -NonInteractive -File "%SCRIPT%" -InputPath "%~1"
set "RC=%ERRORLEVEL%"

exit /b %RC%
~~~

File `task.ps1`:

~~~powershell
param(
    [Parameter(Mandatory = $true)]
    [string]$InputPath
)

if (-not (Test-Path -LiteralPath $InputPath -PathType Leaf)) {
    [Console]::Error.WriteLine("Input file not found: $InputPath")
    exit 2
}

Write-Output "Input file: $InputPath"
exit 0
~~~

Invocation from CMD:

~~~bat
"C:\Jobs\run.cmd" "C:\Work\my data.json"
~~~

**Architectural points:**

1. `run.cmd` acts as the entry point for environments requiring batch.
2. `%~dp0task.ps1` locates the PowerShell script in the wrapper's directory.
3. The wrapper checks whether `pwsh.exe` is in the command search path.
4. `-NoProfile` reduces dependence on user PowerShell profiles.
5. `-NonInteractive` fits unattended jobs, though it does not substitute for providing required arguments.
6. `-File` invokes the PowerShell script with a quoted path.
7. `%ERRORLEVEL%` captures the PowerShell process exit code; the wrapper returns it via `exit /b`.
8. `task.ps1` verifies the file and uses `-LiteralPath` to avoid wildcard interpretation in paths.

**Limitations:** This illustrative wrapper accepts **a single path argument**. Passing multiple arguments or strings containing CMD special characters requires more careful quoting/binding; `%~1` is not a general-purpose argv encoder for arbitrary untrusted data. Deploy only where policy permits, and consider using an organization-approved absolute path to `pwsh.exe`.

## 29. PowerShell Wrapper Calling Batch or Native Executables

In the reverse direction, PowerShell can invoke a batch script:

~~~powershell
$batchPath = 'C:\Jobs\legacy-task.cmd'

& $batchPath 'staging'
$rc = $LASTEXITCODE

if ($rc -ne 0) {
    throw "Legacy batch failed with exit code $rc"
}
~~~

In many Windows scenarios, PowerShell recognizes `.cmd`/`.bat` and runs them via the appropriate command processor. If explicit CMD behavior is required, invoke `cmd.exe` directly:

~~~powershell
& cmd.exe /c 'C:\Jobs\legacy-task.cmd'
$rc = $LASTEXITCODE
~~~

**Warning:** Quoting and metacharacters in `cmd.exe /c` can cause errors if paths or dynamic arguments are complex. Never construct CMD strings from untrusted data; if new logic does not depend on batch, consider writing directly in PowerShell to preserve types and argument boundaries.

### Should You Use `Start-Process`?

PowerShell provides `Start-Process` to launch processes with options:

~~~powershell
$process = Start-Process -FilePath 'notepad.exe' -PassThru
~~~

This example may open a Notepad window. In headless automation, never use GUI programs like this. When you need to wait and read the exit code:

~~~powershell
$process = Start-Process -FilePath 'C:\Tools\report.exe' -Wait -PassThru
$process.ExitCode
~~~

`Start-Process` has its own `-ArgumentList` and quoting rules that vary by version and documentation; **do not assume it preserves argv identically to `& executable @array` in all cases**.

## 30. Security: PATH Hijacking, Hidden Extensions, and Spoofed Files

File extensions and command discovery are not just convenience matters; they affect security.

### PATH Hijacking

Suppose you intend to invoke trusted `git.exe`, yet an uncontrolled directory appears earlier than Git's install directory in PATH and holds a similarly named executable. Typing bare `git` can cause the shell to run the unintended tool per lookup rules.

Mitigate the risk by:

- Limiting which directories are placed on PATH.
- Never prepending downloads or public directories to PATH.
- Using `Get-Command -All` or `where.exe` to inspect candidates.
- Specifying a **verified executable path** for critical jobs.
- Not trusting bare command names or extensions when file origin is unknown.

### Hidden Extensions in Windows Explorer

A file may appear as "report.pdf" while its real name is `report.pdf.exe` if Explorer hides extensions for known file types. This can trick users into confusing documents with executables.

When checking untrusted files, enable **File name extensions** in Explorer or inspect actual names with PowerShell:

~~~powershell
Get-Item -LiteralPath '.\report.pdf.exe' |
    Select-Object Name, Extension, Length
~~~

This snippet works only if such a file actually exists; it is not an instruction to create or run one.

### Altered File Associations

An application can register or modify associations, causing double-clicking a file to launch a different program. **Never test an unknown file by double-clicking it** just to "see what opens it." Inspect metadata and origin first.

### Permissions and Policy

NTFS permissions, the executing account, UAC, Defender, WDAC/AppLocker, execution policy, and script signing can all decide what is allowed to run. When blocked, identify the exact blocking layer; **never disable protections wholesale** just to silence an error.

## 31. Common Errors and Diagnostic Guide

| Symptom | Common Causes | Diagnostic Steps |
| --- | --- | --- |
| CMD reports "not recognized" | Typo, missing from PATH/PATHEXT, file does not exist | `where.exe name`; verify working directory |
| PowerShell says script in current directory not found | Relative path prefix omitted | Try `.\script.ps1` after verifying the file |
| `.ps1` blocked by policy | Execution Policy, Mark of the Web, or org policy | `Get-ExecutionPolicy -List`; verify origin |
| Double-clicking `.ps1` opens editor | File association / open verb | Run inside PowerShell using proper path |
| `.cmd` mangles Vietnamese text | Mismatched code page / encoding | Check byte encoding, console, try ASCII output |
| `.sh` in WSL reports `^M` or missing interpreter | CRLF in shebang or environment mismatch | Check LF/CRLF and first `#!` line |
| `.py` opens Store or wrong interpreter | App Execution Alias, launcher/PATH | `Get-Command python -All`; verify runtime |
| Script from Task Scheduler cannot find files | Working directory differs from script directory | Use `$PSScriptRoot` or `%~dp0` |
| Paths with spaces get split | Bad quoting, concatenated text command | PowerShell `& $path @args`; CMD quote path |
| Calling batch from PowerShell hides errors | Exit code not captured after native call | Save `$LASTEXITCODE` right after calling |
| Calling batch from batch never returns | Missing `call` | Use `call helper.cmd` when continuing |
| Bare command runs wrong app | PATH/PATHEXT/alias/function collision | `Get-Command -All`; invoke explicit path |
| Wrapper returns 0 despite child failure | Child exit status not propagated | CMD `exit /b %RC%` or PowerShell `exit N` |
| `.exe` runs on machine A but fails on machine B | Architecture, runtime, permissions, files, or policy | Identify exact error; never just rename extension |

### Recommended Diagnostic Sequence

1. **Identify the shell:** is the terminal tab running `cmd.exe`, Windows PowerShell, or PowerShell 7?
2. **Identify the actual file:** path, extension, existence, origin, and permissions.
3. **Identify the launch mechanism:** native executable, interpreter, file association, or module loader?
4. **Identify the interpreter and version:** `powershell.exe`, `pwsh.exe`, Python, Bash/WSL?
5. **Inspect PATH/PATHEXT:** is the shell finding the intended program?
6. **Inspect quoting:** are paths and arguments being split or tokenized improperly?
7. **Inspect policy:** is the block from Execution Policy, permissions, Defender, or the program itself?
8. **Inspect working directory and resource paths:** where do configuration files reside?
9. **Inspect encoding/line endings:** especially for scripts transferred between Windows and Linux.
10. **Inspect stderr/exit code:** are errors being swallowed or masked by a fake `0`?

## 32. Exercises with Answers

### Exercise 1 — Choosing the Interpreter

**Question:** A file `task.cmd` uses `@echo off`, `set "X=1"`, and `exit /b`. Which interpreter understands these statements?

**Answer:** `cmd.exe`. It is a batch script, not a PowerShell or Bash script, even though you can invoke it from a PowerShell terminal.

### Exercise 2 — PowerShell Script in Current Directory

You ran `Set-Location C:\Work\Scripts` and `hello.ps1` resides there. Which command clearly expresses intent to run the local file?

~~~powershell
.\hello.ps1 -Name 'Lan'
~~~

**Answer:** `.\hello.ps1` specifies an explicit path. Typing `hello.ps1` does not make PowerShell search the current directory the way CMD does.

### Exercise 3 — Paths Containing Spaces

Given:

~~~powershell
$script = 'C:\Work\My Scripts\hello.ps1'
~~~

**Task:** Invoke the script with `Name = Lan Nguyen`.

**Answer:**

~~~powershell
& $script -Name 'Lan Nguyen'
~~~

Do not use `Invoke-Expression` or string command concatenation.

### Exercise 4 — Inspecting PATH and PATHEXT in CMD

**Task:** Display command search directories and extensions that CMD tries when a command is typed without an extension.

**Answer:**

~~~bat
echo %PATH%
echo %PATHEXT%
~~~

PATH entries are usually separated by `;`, while PATHEXT commonly includes `.COM;.EXE;.BAT;.CMD` and others depending on the system.

### Exercise 5 — `where.exe` vs. `Get-Command`

**Question:** Why might these two commands return different lists?

~~~powershell
where.exe git
Get-Command git -All
~~~

**Answer:** `where.exe` searches files using Windows mechanics; `Get-Command` applies PowerShell command discovery and can include aliases, functions, cmdlets, scripts, and applications.

### Exercise 6 — Batch Calling Batch

**Question:** Why write `call helper.cmd` from `main.cmd` if you want to continue processing the helper's result?

**Answer:** `call` returns control to the caller batch. Omitting it can transfer control to the helper batch without returning to the rest of the main batch.

### Exercise 7 — PowerShell Script with Input Data

`task.ps1` declares:

~~~powershell
param([string]$InputPath)
Write-Output $InputPath
~~~

**Task:** Invoke it from CMD using PowerShell 7 if available.

**Answer:**

~~~bat
pwsh.exe -NoProfile -NonInteractive -File ".\task.ps1" -InputPath "C:\Work\my data.json"
~~~

Requires `pwsh.exe` to be installed and permitted by Execution Policy. From CMD, do not run `.\task.ps1` expecting it to run via PowerShell automatically.

### Exercise 8 — When Double-Click Opens the Editor

**Question:** Double-clicking `deploy.ps1` only opens an editor. Does this prove `.ps1` contents are wrong?

**Answer:** No. File associations govern Explorer open actions. To run it, use PowerShell with a valid path; policy and permissions may still apply.

### Exercise 9 — Why Doesn't `.sh` Run Directly in CMD?

**Answer:** `cmd.exe` is not a Bash interpreter. A `.sh` file requires Bash or a compatible shell in WSL, Git Bash, MSYS2, or an appropriate Unix-like environment. A shebang does not install Bash on Windows.

### Exercise 10 — Working Directory Differs from Script Directory

You invoke `C:\Jobs\task.ps1` while the current directory is `C:\Users\Lan`. The script needs to read `C:\Jobs\config.json`.

**Answer:**

~~~powershell
$config = Join-Path -Path $PSScriptRoot -ChildPath 'config.json'
~~~

`$PSScriptRoot` provides the script's directory regardless of the caller's current directory.

### Exercise 11 — Capturing Exit Code from a Native Executable

~~~powershell
& git status --short
$rc = $LASTEXITCODE
~~~

**Question:** Why save `$rc` immediately after `git`?

**Answer:** Because `$LASTEXITCODE` can be overwritten when another native command runs. To decide success or failure reliably, capture the status of the exact program just invoked.

### Exercise 12 — Batch Returning an Error Code

**Task:** A batch script detects a configuration error and returns code `2` to the caller without using `exit` to close the entire CMD session.

**Answer:**

~~~bat
@echo off
>&2 echo Invalid configuration.
exit /b 2
~~~

`exit /b` is the proper way to exit the current batch file and return the specified code.

### Exercise 13 — Hidden Extensions

A file looks like `invoice.pdf` in Explorer, yet its real name is `invoice.pdf.exe`.

**Question:** Why is this dangerous?

**Answer:** The final extension is `.exe`, so the file can be treated as an executable rather than a PDF. Show file extensions, verify file origin, and never test-run untrusted files.

### Exercise 14 — Cross-Platform Scripts

**Question:** You have a script using Bash `set -euo pipefail` and `grep`. Can you simply rename `.sh` to `.ps1` to run it in PowerShell?

**Answer:** No. Bash and PowerShell differ in language, syntax, pipelines, and error models. Either run it with Bash in a compatible environment, or **rewrite the logic** using PowerShell APIs and conventions.

### Exercise 15 — Policy Blocks the Script

PowerShell reports a script is blocked by Execution Policy. **What is the first thing to do?**

**Answer:** Inspect `Get-ExecutionPolicy -List`, verify the script's origin, and check organizational policy. Never disable protective layers just to run a file of unknown origin.

## 33. Pre-Automation Checklist for Windows Scripts

- [ ] I know whether the file is a **native executable, batch, PowerShell, Python, or Bash script**.
- [ ] I invoke the right **installed/approved interpreter and runtime version**.
- [ ] I do not depend on **file associations** or double-clicking for CI or Task Scheduler.
- [ ] I use explicit paths when invoking files in the current directory.
- [ ] I checked `PATH`, `PATHEXT`, and command precedence when multiple candidates exist.
- [ ] I do not prepend untrusted directories to PATH.
- [ ] I properly quote paths containing spaces and never concatenate dynamic data into executable command strings.
- [ ] I use `call` properly when one batch file calls another and must continue afterward.
- [ ] I use `$PSScriptRoot` or `%~dp0` when resources reside alongside the script.
- [ ] I distinguish PowerShell script scope, dot-sourcing, and spawning a new PowerShell process.
- [ ] I understand Execution Policy's limits and do not treat it as an absolute security guarantee.
- [ ] I checked file permissions, signatures/origins where needed, and never run untrusted files.
- [ ] I chose encoding/BOM/line endings matching the actual interpreter.
- [ ] I check for CRLF when running `.sh` in WSL/Linux.
- [ ] I know what the program writes to stdout and stderr and which exit codes it returns.
- [ ] I capture and propagate **accurate exit codes** from child processes to callers.
- [ ] I tested error cases: missing files, paths with spaces, missing interpreters, and blocked permissions.
- [ ] I do not enable tracing or logging that could expose tokens, passwords, or sensitive data.

## 34. Summary

**A file extension is a usage hint, not an automatic language converter or proof of safety.** `.exe` is usually a native Windows program; `.bat`/`.cmd` are interpreted by `cmd.exe`; `.ps1` requires PowerShell; `.psm1`/`.psd1` belong to the module system; `.sh` requires Bash or a compatible shell; `.py` requires an appropriate Python runtime.

**Invocation depends on the shell.** In CMD, `PATH` and `PATHEXT` guide lookup of executables and scripts; in PowerShell, local paths typically require `.\`, while `&` invokes paths held in variables. `Get-Command` and `where.exe` help inspect which program will actually run. Double-clicking and file associations are no substitute for explicit interpreter invocation in scripts and CI.

**Distinguish running, loading, and spawning a new process.** `.\script.ps1`, `. .\functions.ps1`, and `pwsh -File script.ps1` differ in scope and lifecycle impact. In batch, `call` and `exit /b` control flow and return codes. In PowerShell, inspect `$LASTEXITCODE` for native executables and use `exit N` when returning codes from `-File`.

Ultimately, a reliable Windows script requires **accurate paths and quoting, a supported interpreter, matching encoding, valid policies/permissions, separated stdout/stderr, and checked exit codes**. Those fundamentals matter far more than simply giving a file an extension that looks "runnable."
