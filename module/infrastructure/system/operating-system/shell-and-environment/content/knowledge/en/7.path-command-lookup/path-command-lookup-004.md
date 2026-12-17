# Current Directory and Differences in Command Lookup Mechanisms

You are standing in a directory containing an executable file named `build-tool`. Typing `build-tool` in Bash gives `command not found`; adding `./` as `./build-tool` runs it. On Windows, Command Prompt can run a `build-tool.cmd` file in the current directory by its bare name, whereas PowerShell requires `.\build-tool.cmd`. This is not a contradiction: **each shell has its own command lookup and resolution mechanism**.

In the **PATH and Command Lookup** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module, this lesson helps you distinguish the **current working directory (CWD)**, the `PATH` environment variable, program names, and relative paths. Understanding the differences between Bash, PowerShell, and Command Prompt helps you use shells, quoting, environment variables, pipelines, exit codes, and scripts safely and verifiably—especially when working through IDEs, WSL, containers, or CI/CD systems.

After this lesson, you can:

- Explain why `tool`, `./tool`, `.\tool.exe`, and an absolute path are not equivalent.
- Compare how Bash, PowerShell, and `cmd.exe` look up programs in the current directory.
- Use `type -a`, `command -v`, `Get-Command -All`, and `where.exe` to trace the selected command.
- Distinguish “command not found” errors from execute permission errors, shell script errors, or working directory errors.
- Avoid accidentally executing the wrong program due to name collisions or unsafe `PATH` configuration.

## 1. Three concepts: CWD, PATH, and executable path

**Current working directory (CWD)** is the working directory of a process. Many relative paths are resolved starting from CWD. In Bash, check it with `pwd`; in PowerShell, use `Get-Location`; in `cmd.exe`, use `cd` or `echo %CD%`.

**`PATH`** is an environment variable typically containing a list of directories to search for programs when a user types a command name without a path. On Linux/macOS, entries are typically separated by a colon (`:`); on Windows, they are typically separated by a semicolon (`;`).

**Executable path** is a way of explicitly specifying where a program is located, which may be relative or absolute:

| Specification | Bash on Unix | PowerShell on Windows | Meaning |
| --- | --- | --- | --- |
| Bare name | `tool` | `tool.exe` | Let the shell resolve according to command lookup rules |
| Relative path from CWD | `./tool` | `.\tool.exe` | Points directly to the file in the current directory |
| Path in a subdirectory | `./bin/tool` | `.\bin\tool.exe` | Points to the file in a subdirectory |
| Absolute path | `/usr/local/bin/tool` | `C:\Tools\tool.exe` | Explicit location, no bare-name lookup needed |

**CWD does not automatically mean an entry in `PATH`.** This difference is the main reason a file can exist right inside the current directory yet fail to be found when invoked by name alone.

## 2. How do shells handle bare names vs. explicit paths?

```mermaid
flowchart TD
    A[User enters command] --> B{Explicit path given?}
    B -->|Yes: ./tool or absolute path| C[Interpret the specified path]
    B -->|No: tool| D[Shell resolves name per its own rules]
    D --> E[Alias, function, builtin, cmdlet, or external program]
    E --> F[Search PATH or platform-specific mechanism]
    C --> G[Attempt to execute selected target]
    F --> G
    G --> H[Succeed or return error]
```

This diagram is high-level: the actual order and command types depend on the shell. A builtin may be executed by the shell without spawning an external process, whereas invoking an application from `PATH` typically results in a separate process. Operating system program-launch APIs may also apply different mechanisms from the active shell.

We must distinguish three questions: **does the file exist**, **does the shell find the right program**, and **is that program allowed to run**. A “yes” to one does not guarantee the other two.

## 3. Bash: why is `./tool` needed?

In Bash on Linux and macOS, a command name **not containing `/`** can be recognized by the shell as an alias, function, builtin, or external program found via `PATH`. For a name containing `/` such as `./tool`, `../tools/tool`, or `/opt/tools/tool`, the shell already has an explicit path to attempt executing.

Example:

```bash
# Explicitly specify a program in CWD:
./build-tool

# Explicitly specify a program in a subdirectory:
./tools/build-tool

# Explicitly specify a program in the parent directory:
../build-tool

# Explicitly specify a program by absolute path:
/opt/build-tools/build-tool
```

In normally configured Bash, **the current directory is not automatically in the command search path**. Therefore, `build-tool` can produce:

```text
bash: build-tool: command not found
```

even when `./build-tool` exists. Only when its containing directory is in `PATH` or the name is defined through another mechanism can the bare command name be resolved.

## 4. Bash lab: testing the difference with a sample file

Use an isolated temporary directory on Linux or macOS with `mktemp`, `chmod`, and Bash:

```bash
demo_dir=$(mktemp -d)
printf '%s\n' '#!/bin/sh' 'printf "LOCAL_DEMO_OK\n"' > "$demo_dir/lookup-demo-004"
chmod +x "$demo_dir/lookup-demo-004"

old_dir=$PWD
cd "$demo_dir"

# Usually not found via bare name:
lookup-demo-004

# Invoke exact file in CWD:
./lookup-demo-004

cd "$old_dir"
```

Typical output of the two invocations:

```text
bash: lookup-demo-004: command not found
LOCAL_DEMO_OK
```

If a program with the same name already exists in `PATH`, the bare-name invocation may run that other program instead of reporting an error. Therefore, check with `type -a lookup-demo-004` whenever the result is unexpected.

The sample file has the **shebang** line `#!/bin/sh` and was granted execute permission via `chmod +x`. Without permission, `./lookup-demo-004` may report `Permission denied`. Afterward, the temporary directory remains on disk for inspection; delete it only after verifying it is the exact directory created for this exercise.

## 5. Why should you not prepend `.` to PATH on Unix?

One way to force Bash to search CWD is adding `.` to `PATH`:

```bash
# Illustrates behavior; NOT recommended as default configuration
PATH=".:$PATH"
```

When you do that, a file named `git`, `python`, or `ls` in the open directory can be picked ahead of the system program with the same name. If you open an untrusted download folder and run a familiar command, the risk of **running the wrong program** rises significantly.

On many Unix systems, an **empty component** in the `PATH` string (such as from a leading `:` or trailing `:` or two consecutive `::`) can also be interpreted as CWD. When auditing, do not look only for a literal `.`; check for empty entries as well.

**The safer approach** is to put only trusted program directories in `PATH` and intentionally invoke `./tool` when you want to run a file in CWD. Still, `./` does not guarantee a file is trustworthy; check a script's origin and contents before running it.

## 6. PowerShell: does not automatically run files in CWD by bare name by default

PowerShell on Windows also generally requires an **explicit path** for files that only exist in the current directory. For example:

```powershell
Get-Location

# Run external program in CWD:
.\helper.exe

# Run script in CWD:
.\build.ps1
```

If you type `helper.exe` or `build.ps1` without `.\`, PowerShell may report command not found even though the file exists right in CWD. In some cases, PowerShell may suggest using `.\`.

One distinction to keep in mind: if `.\build.ps1` is found but PowerShell reports an **execution policy** or permission error, that is an **authorization to run** issue, no longer a **path resolution** issue. Do not disable machine-wide script execution policies just to fix a `command not found` message.

In PowerShell, paths containing spaces can be executed using the `&` operator:

```powershell
$tool = 'C:\My Tools\build-tool.exe'
$inputFile = 'C:\Project Files\source.txt'
& $tool $inputFile
```

If a program in CWD is named `My Tool.exe`, you can invoke it with:

```powershell
& '.\My Tool.exe' 'input file.txt'
```

Writing a quoted path string alone does not turn that string into a program invocation. `&` instructs PowerShell to **execute** the path or command represented by a value.

## 7. Command Prompt: typically searches CWD for files

**Command Prompt (`cmd.exe`) on Windows normally searches the current directory for external programs when invoked by bare name.** For instance, if CWD contains `build-tool.cmd`:

```bat
cd
build-tool
.\build-tool.cmd
```

In a typical `cmd.exe` session, both invocations after `cd` can execute the same file. The `build-tool` command relies on search rules and accepted extensions; `.\build-tool.cmd` explicitly specifies the relative file.

Comparison:

| Scenario | Bash on Linux/macOS | PowerShell on Windows | `cmd.exe` on Windows |
| --- | --- | --- | --- |
| Typing bare name in CWD | Usually does not search CWD unless in `PATH` | Usually does not run file located only in CWD | Usually can find external file in CWD |
| Running file in CWD via path | `./tool` | `.\tool.exe` or `.\build.ps1` | `.\tool.exe` or `.\build.cmd` |
| Running path with spaces | `"./My Tool"` | `& '.\My Tool.exe'` | `".\My Tool.exe"` |
| Checking CWD | `pwd` | `Get-Location` | `cd` |

This is common behavior of those **shells**, not a universal rule for every Windows process-creation API. In particular, never infer “because it is Windows, PowerShell automatically searches CWD” just because `cmd.exe` does.

## 8. PATHEXT: why can cmd.exe omit the file extension?

`cmd.exe` uses the `PATHEXT` environment variable along with its own rules to recognize certain program extensions when a user invokes a name without a file extension.

In Command Prompt:

```bat
echo %PATH%
echo %PATHEXT%
```

A typical value may contain:

```text
.COM;.EXE;.BAT;.CMD
```

The actual list depends on configuration and may contain additional extensions. If `.CMD` is in the supported list, calling `build-tool` can run `build-tool.cmd`. If multiple files share the same base name with different extensions, lookup order can affect the result.

PowerShell on Windows also has platform-appropriate external program recognition, along with its own aliases, functions, cmdlets, and precedence order. `PATHEXT` does not make PowerShell automatically execute every file in CWD by bare name.

Do not apply `PATHEXT` to Bash on Linux: a file with appropriate permissions and executable format can run without needing an `.exe` or `.sh` extension.

## 9. Aliases, functions, builtins, and cmdlets can shadow external programs

When typing `echo`, `cd`, `ls`, or `git`, never assume it is the name of an executable looked up via `PATH`.

Bash has **aliases**, **functions**, and **builtins**. Check:

```bash
type -a echo
type -a cd
type -a git
```

`echo` and `cd` typically have builtin versions. `git` is typically an external program, though an alias or function of the same name can alter how the command runs.

PowerShell has aliases, functions, cmdlets, scripts, and external programs:

```powershell
Get-Command echo -All
Get-Command cd -All
Get-Command git -All
```

`echo` is typically an alias for `Write-Output`, and `cd` is typically an alias for `Set-Location`. Those names do not require `echo.exe` or `cd.exe` in `PATH`.

Command Prompt has internal commands such as `cd` and `dir`. The same name can carry different meanings across shells, so diagnosis must start by identifying the shell and the **command type**.

## 10. Tracing commands in Bash: type, command -v, which

Commonly used tools:

```bash
# Shows all ways Bash recognizes the command name
type -a python3

# Meaningful resolution from the shell's perspective
command -v python3

# Find external program path in Bash
type -P python3
```

`command -v` may return a builtin name, alias, function, or path depending on the case. Therefore, **not every `command -v` output is an executable file path**.

The `which` tool typically searches only `PATH`:

```bash
which python3
```

If `which` is an external program, it may not know about aliases or functions in the current Bash session. Thus, `which` may report a file in `PATH` without reflecting the full mechanism Bash uses. When you need to conclude which command Bash will run, prefer `type -a`.

Bash can also remember previously looked-up program locations in a **command hash table**:

```bash
hash
```

When there is reason to suspect a remembered location is no longer valid, you can clear the command cache:

```bash
hash -r
```

Updating `PATH` normally also causes Bash to discard remembered entries according to its mechanism. `hash -r` cannot fix an error if the program is not installed or lacks execute permission.

## 11. Tracing commands in PowerShell: Get-Command and where.exe

In PowerShell:

```powershell
Get-Command git -All

Get-Command git -All |
    Select-Object Name, CommandType, Source, Definition

Get-Command git -CommandType Application -All
```

`Get-Command` helps distinguish aliases, functions, cmdlets, and external programs, while showing multiple candidates with the same name when `-All` is passed.

Windows also provides the `where.exe` utility:

```powershell
where.exe git
where.exe build-tool
```

**Do not treat `where.exe` output as completely equivalent to `Get-Command`.** `where.exe` generally searches CWD and search directories according to the Windows utility's rules. A file found by `where.exe` in CWD is **not necessarily** executed by PowerShell when you type only the bare name.

In PowerShell, the word `where` is usually an alias for `Where-Object`. When you want to invoke the Windows utility, write `where.exe` explicitly. This is a clear example of two similar-looking names pointing to **two different kinds of commands**.

## 12. CWD is not necessarily the directory containing the script

Suppose in Bash you are in `/home/user` and run a script via:

```bash
./projects/demo/build.sh
```

If the script does not change CWD itself, many relative paths inside it still resolve from `/home/user`, **not** `/home/user/projects/demo`. As a result, a command in the script like `cat ./config.json` may accidentally read `/home/user/config.json` or report file not found.

A common pattern in Bash for scripts run directly is determining the directory containing the script file:

```bash
script_dir=$(cd -- "$(dirname -- "$0")" && pwd)
printf 'Script directory: %s\n' "$script_dir"
```

This minimal example has limitations if the script is `source`d, invoked through a symlink, or run via special mechanisms. For programs needing to handle those cases, design an explicit way to obtain the script's real location rather than assuming `$0` is always an absolute path.

In PowerShell, inside a `.ps1` file, the `$PSScriptRoot` variable normally holds the script's directory:

```powershell
Write-Output "CWD: $PWD"
Write-Output "Script directory: $PSScriptRoot"

$config = Join-Path -Path $PSScriptRoot -ChildPath 'config.json'
```

**`$PSScriptRoot` differs from `$PWD`.** By distinguishing these two values, a script can read a configuration file placed beside it regardless of which directory the user opened the terminal from.

## 13. Terminals, IDEs, and Run/Debug can have different CWDs

Execution modes in an IDE may use different process branches:

```mermaid
flowchart TD
    A[IDE] --> B[Integrated terminal]
    A --> C[Run / Debug]
    A --> D[Build task]
    B --> E[Shell and manual commands]
    C --> F[Application process]
    D --> G[Build process]
```

The integrated terminal may open at the workspace root; a Run/Debug configuration may set CWD to a subdirectory; a build task may specify its own working path. In that case, `./tool` in the terminal and `./tool` in the task can be **two different files**.

To diagnose, check directly in the **failing session**:

1. CWD: `pwd` in Bash or `Get-Location` in PowerShell.
2. `PATH`: `printf '%s\n' "$PATH"` in Bash or `$env:PATH` in PowerShell.
3. Command name and type: `type -a tool` or `Get-Command tool -All`.
4. If only Run/Debug or a build task fails, inspect the CWD, environment variables, and program path configured specifically for that run target.

In WSL, containers, or SSH, the shell may run on a different OS from the IDE interface. A Windows path like `C:\Tools\...` is not automatically equivalent to a Linux path like `/usr/bin/...`.

## 14. Distinguishing command lookup errors from execution errors

| Symptom | Likely possibilities | How to check |
| --- | --- | --- |
| Bash reports `command not found` for bare name | Cannot resolve name via shell or `PATH` | `type -a tool` and `printf '%s\n' "$PATH"` |
| `./tool` reports not found | Wrong CWD or name/path | `pwd`, `ls -l -- ./tool` |
| `./tool` reports `Permission denied` | Missing execute permission, directory permission, or system restriction | `ls -l -- ./tool`, check permissions and environment |
| Script exists but `./script.sh` will not run | Missing execute permission or incompatible shebang/interpreter | Check shebang, execute bit, and how it is invoked |
| `.\tool.exe` runs but bare name fails in PowerShell | PowerShell does not auto-search files only in CWD | `Get-Command tool -All`, specify `.\` explicitly |
| `.\build.ps1` is found but reports policy error | Script was found; execution is restricted | Read the actual error, check policy |
| `cmd.exe` runs bare name while PowerShell does not | The two shells have different CWD lookup rules | Explicitly invoke `.\tool.cmd` in PowerShell |
| Tool runs an unwanted version | Multiple installations, alias/function, or `PATH` order | `type -a` / `Get-Command -All` |

On Unix, the `.sh` extension does not automatically grant execute permission. If you run:

```bash
bash ./script.sh
```

then the program being executed is **Bash**; `./script.sh` is a file Bash reads as an argument. The script file needs to be readable, not necessarily marked with the execute bit required when running `./script.sh`. The two ways of running differ in mechanism; do not treat the second form as a way to bypass security restrictions.

## 15. Safety risks: running the wrong same-named program

Suppose a downloaded project folder contains an unverified `python.exe` or `git.cmd`. In a shell that searches CWD by bare name, you could accidentally execute that file when typing a familiar command.

A similar risk arises if in Bash you add CWD or an untrusted directory to the **front of `PATH`**. When multiple programs share the same name, search order and prioritized command types affect which program actually runs.

To reduce risk:

- Do not add `.` or an empty CWD element to the front of `PATH` as a habit.
- Only use `./tool` or `.\tool.exe` after checking the file's origin and contents appropriately.
- For system tools, verify the actual path using shell tools before executing if name collision is a risk.
- When high reliability is required, invoke a **verified** absolute path rather than trusting just the name `git` or `python`.
- Never treat `where.exe`, `which`, or a file having the right name as proof that the file is safe.

Crucially: **an explicit path expresses intent to select a specific file; it does not prove that file is trustworthy**.

## 16. Windows lab: the same file in PowerShell and cmd.exe

On **PowerShell running directly on Windows**, you can create a test directory with a random name. The following commands create only a `.cmd` file in a temporary directory and do not modify project files:

```powershell
$oldLocation = (Get-Location).Path
$demoDir = Join-Path $env:TEMP ('lookup-demo-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $demoDir | Out-Null

$demoFile = Join-Path $demoDir 'lookup-demo-004.cmd'
Set-Content -LiteralPath $demoFile -Value @('@echo off', 'echo LOCAL_DEMO_OK') -Encoding Ascii

Set-Location -LiteralPath $demoDir

# PowerShell usually does not look up a program only in CWD by bare name:
lookup-demo-004

# Explicitly invoke the file in CWD:
.\lookup-demo-004.cmd

# cmd.exe usually looks up .cmd files from the current directory:
cmd.exe /c lookup-demo-004

Set-Location -LiteralPath $oldLocation
```

The last two calls usually both print `LOCAL_DEMO_OK`. The bare-name call in PowerShell usually reports not found; if not, check for an alias, function, or same-named file on `PATH`.

`cmd.exe` in the example receives the appropriate CWD when launched by PowerShell, yet **its command name lookup mechanism differs from PowerShell's**. The test directory is kept so you can inspect it; delete it only after confirming `$demoDir` is the directory just created.

## 17. Workflow for diagnosing a command that fails to run

Suppose `tool` runs in an external terminal but reports `command not found` or `The term 'tool' is not recognized` in the IDE terminal. Do not edit `PATH` immediately; inspect in order:

1. **Identify the target shell and environment:** Bash, PowerShell, Command Prompt, WSL, container, or SSH?
2. **Identify CWD:** use `pwd` or `Get-Location`; is the file in CWD or another directory?
3. **Identify invocation form:** bare name `tool` or path `./tool` / `.\tool.exe`?
4. **Check command type:** alias, function, builtin, cmdlet, or external program? Use `type -a` or `Get-Command -All`.
5. **Cross-check `PATH` and extensions:** inspect the directory list, and `PATHEXT` if relevant Windows lookup mechanisms apply.
6. **Check actual paths:** compare lookup results, noting `where.exe` differs from `Get-Command`.
7. **Read the specific error:** distinguish not found, lacking execute permission, blocked by policy, or program running and returning a non-zero exit code.
8. **Check the launch branch:** if the terminal works but Run/Debug fails, compare the environment and CWD of the Run/Debug configuration itself.

When saving diagnostic output, avoid printing all environment variables because `PATH` or other variables may contain internal data. Never put tokens, passwords, or secrets into public logs.

## 18. Hands-on exercises

**Exercise 1 — CWD differs from PATH.** In Bash, check `pwd` and `PATH`. Why can a file exist at `./tool` while calling `tool` fails? What changes if CWD is in `PATH`?

**Exercise 2 — Three ways to invoke.** Pick an available tool and practice distinguishing bare name, relative path (when appropriate), and absolute path. Which forms depend on the shell's command lookup mechanism?

**Exercise 3 — Bash vs. PowerShell.** State the differences between `./build-tool` and `.\build-tool.exe`, both in path separators and in how the shells locate programs.

**Exercise 4 — PowerShell vs. cmd.exe.** Run the example in Section 16. Explain why the same `lookup-demo-004.cmd` may need `.\` in PowerShell while the bare name works in `cmd.exe`.

**Exercise 5 — Internal commands vs. external programs.** Compare the output of `type -a echo` (Bash) or `Get-Command echo -All` (PowerShell). Why can you not determine every command using `PATH` alone?

**Exercise 6 — Tracing tools.** On Windows, compare `Get-Command` and `where.exe` when a same-named file sits in CWD. Which tool describes PowerShell's resolution mechanism?

**Exercise 7 — Two installations.** When two `PATH` directories contain duplicate-named executables, explain how to check which one runs and how to invoke the verified one accurately.

**Exercise 8 — Script CWD.** A script uses `./config.json` but is launched from a different directory. Explain the error and how to construct paths relative to the script's location instead of CWD.

**Exercise 9 — Avoiding wrong execution.** A downloads folder contains an unverified `python.exe`. What risks come from prepending CWD to `PATH` or using a shell that auto-searches CWD? Propose how to check a program's source before running it.

## 19. Takeaways

- **Bash on Unix usually does not search CWD by bare name**; to run a file there, use `./tool`.
- **PowerShell usually requires an explicit path** such as `.\tool.exe` or `.\script.ps1` for files located only in CWD.
- **Command Prompt usually can find applications in CWD** and uses `PATH` along with extensions in `PATHEXT`; this does not imply PowerShell shares the same mechanism.
- **A bare name can be an alias, function, builtin, or cmdlet**, not necessarily a file in `PATH`.
- **CWD, script directory, and `PATH` are three distinct concepts**; check the exact process and shell when errors occur.
- **An explicit path does not by itself prove safety**. Never put CWD or untrusted directories at the front of `PATH`.
- **To know which program gets selected, use the right tool for the shell**: Bash prefers `type -a`, PowerShell uses `Get-Command -All`, and recognize the limits of `where.exe`/`which`.

Mastering the relationship between the **current directory** and **command lookup mechanisms** helps you diagnose program-not-found errors, avoid running unintended files, and write repeatable scripts across Bash, PowerShell, Command Prompt, IDEs, and automation systems.
