# Shell Families: POSIX sh, Bash, Zsh, Fish, PowerShell, and CMD

## 1. What Is a Shell and Why Distinguish Shell Families?

A **shell** is a program that receives command lines, interprets syntax, and orchestrates running other programs. A shell can accept commands directly from a user (**interactive**) or read a file to execute commands sequentially (**shell script**). It handles variables, quoting, expression expansion, I/O redirection, pipelines, conditionals, loops, and exit codes.

Distinguish between the **terminal** (input/display window such as Windows Terminal, GNOME Terminal), the **shell** (command language and interpreter such as Bash, Fish, PowerShell), and the **OS/external programs** (managing processes, files, and providing utilities like `git` or `grep`). One Windows Terminal window can run CMD, PowerShell, or Bash via WSL; one Linux terminal can likewise run Bash, Zsh, or Fish. Therefore, the terminal name does not determine the shell.

Distinguishing them properly prevents syntax mix-ups when setting environment variables, handling paths with spaces, writing portable scripts, checking errors, and automating safely.

## 2. Map of Six Shell Families

| Shell | Common environments | Key characteristics | Script style |
|---|---|---|---|
| **POSIX sh** | Unix, Linux, minimal containers | Standardized shell syntax subset; prioritizes portability | `#!/bin/sh`; a **standard**, not a single program |
| **Bash** (Bourne Again SHell) | Linux, servers, CI/CD, WSL | Close to sh; adds arrays, `[[ ]]`, and scripting extensions | Bash scripts require a Bash interpreter when using extended syntax |
| **Zsh** (Z shell) | macOS, workstations | Completion, history, globbing, and interactive customization | Syntax close to Bash, but with differences to watch |
| **Fish** (Friendly Interactive SHell) | Linux/macOS, interactive terminals | Autosuggestion, completion, simpler block syntax | Own language; does not directly run Bash/sh scripts |
| **PowerShell** | Windows, Linux, macOS | Cmdlets, object pipelines, system administration | `.ps1` scripts |
| **CMD** (`cmd.exe`) | Windows, legacy scripts | Traditional batch interpreter | `.bat` or `.cmd` files |

**POSIX sh is not synonymous with Bash.** POSIX defines a portable subset of shell syntax and behavior across Unix systems. `/bin/sh` on a specific machine may be `dash`, `ash`, or another implementation. Bash can run many `sh` scripts, but that does not mean a script using Bash arrays or `[[ ... ]]` will run under `sh`.

Example of common POSIX syntax:

```sh
name='Lan'
if [ -n "$name" ]; then
    printf 'Xin chào, %s\n' "$name"
fi
```

For interactive work, user priorities may be history, completion, and prompt (Zsh/Fish). For automation, prioritize a shell available on target machines, predictable syntax, exit codes, and explicit dependencies. You can use Fish daily while writing build scripts in Bash or POSIX sh.

## 3. POSIX sh: Foundation of Portable Unix Scripting

Common constructs: assignment `name=value`, reading `"$name"`, command substitution `$(command)`, conditionals `[ ... ]`, `if/then/fi` branches, `for/do/done` loops, and redirections `>`, `>>`, `2>`.

Example accepting a directory as its first argument and finding log files containing the string `ERROR`:

```sh
#!/bin/sh
set -eu

log_dir=${1:-.}
if [ ! -d "$log_dir" ]; then
    printf 'Không tìm thấy thư mục: %s\n' "$log_dir" >&2
    exit 2
fi

for file in "$log_dir"/*.log; do
    [ -f "$file" ] || continue
    if grep -q 'ERROR' "$file"; then
        printf 'Có ERROR trong: %s\n' "$file"
    fi
done
```

Here, `#!/bin/sh` declares the interpreter when executing the file directly; `sh script.sh` also selects the interpreter explicitly. `${1:-.}` takes the first argument or defaults to `.`. `"$log_dir"` protects paths with spaces, while `*.log` is allowed to undergo wildcard expansion. `[ -f "$file" ] || continue` skips unmatched patterns or non-regular files; `>&2` writes to stderr and `exit 2` returns an error.

`set -u` raises an error when referencing an unset variable. `set -e` causes the shell to exit in many command-failure cases, but has exceptions in conditionals and pipelines; check expected errors explicitly. **POSIX sh does not guarantee** Bash arrays, `[[ ... ]]`, `source`, or `pipefail`. To source a config file, use the POSIX command `. ./config.sh`.

## 4. Bash: Extended Features for Automation

Bash is useful when target machines are guaranteed to have Bash, common in builds and CI/CD. Bash supports arrays, `[[ ... ]]` tests, C-style loops, and many string expansions:

```bash
#!/usr/bin/env bash
set -euo pipefail

files=('bao cao.txt' 'du lieu.csv')
for file in "${files[@]}"; do
    if [[ -f $file ]]; then
        printf 'Tệp tồn tại: %s\n' "$file"
    else
        printf 'Thiếu tệp: %s\n' "$file" >&2
    fi
done
```

`files=(...)` creates an **array**; `"${files[@]}"` expands into individual elements while preserving spaces. `[[ -f $file ]]` is extended syntax, **not part of POSIX sh**. `set -o pipefail` returns the status of the rightmost failing command in a pipeline when an error occurs, instead of considering only the last command. `set -e` still has exceptions, so it does not replace `if` and explicit status checks.

`#!/usr/bin/env bash` locates Bash via `PATH` (requires the `env` utility). If a script uses Bash features, do not run it with `sh script.sh`; invoke `bash script.sh` or execute it directly with an appropriate shebang.

## 5. Zsh: Strong Interactive Features, Watch the Differences

Zsh offers completion, history, customizable prompts, and advanced globbing. It is the default login shell on many modern macOS versions:

```zsh
# (N): an unmatched pattern expands to an empty list
print -l -- *.md(N)

if [[ -d "$HOME/Documents" ]]; then
    print 'Có thư mục Documents'
fi
```

Zsh looks like Bash yet is not 100% compatible: Zsh array indices start at **1** by default, whereas Bash starts at **0**; word splitting and unmatched-glob handling also differ. `*.md(N)` is Zsh-specific syntax and does not mean the same thing in sh/Bash. When intentionally using Zsh features, declare `#!/usr/bin/env zsh` and test on Zsh.

## 6. Fish: Dedicated Language for Interactive Work

Fish provides autosuggestion, completion, and low-punctuation block syntax:

```fish
#!/usr/bin/env fish

set -l files "bao cao.txt" "du lieu.csv"
for file in $files
    if test -f "$file"
        echo "Tệp tồn tại: $file"
    else
        echo "Thiếu tệp: $file" >&2
    end
end
```

Fish uses `set` to assign variables, `end` to close blocks, and lists with distinct elements. In the loop above, unquoted `$files` yields each element in turn, even when names contain spaces. Command substitution uses `(command)`, for example `set today (date +%F)`. Global environment variables in a Fish session use `set -gx APP_MODE dev`, and `fish_add_path` helps add directories to `PATH`.

Do not paste `export VAR=value`, `if ...; then ...; fi`, or `$(command)` directly from sh/Bash into Fish. While in Fish, Bash scripts must still be run via `bash script.sh`.

## 7. PowerShell: Automation via Object Pipelines

PowerShell is both a shell and a scripting language. Distinguish between:

- **Windows PowerShell 5.1**, tied to Windows and typically invoked via `powershell.exe`.
- **Modern PowerShell (7+)**, invoked via `pwsh` and available on Windows, Linux, and macOS.

The key distinction is that **pipelines between cmdlets pass objects with properties** rather than defaulting to plain lines of text:

```powershell
# Filter .log files, then select Name and Length
Get-ChildItem -LiteralPath . -File |
    Where-Object { $_.Extension -eq '.log' } |
    Select-Object Name, Length

# Set an environment variable for the running process and child processes
$env:APP_MODE = 'dev'

# Catch a file-reading error that needs handling
try {
    Get-Content -LiteralPath './config.txt' -ErrorAction Stop
} catch {
    Write-Error "Không đọc được config.txt: $_"
    exit 1
}
```

`Get-ChildItem` returns file objects. `Where-Object` uses `$_.Extension` to inspect the current object's property; `Select-Object` picks properties without slicing output text. On the other hand, when calling external programs such as `git` or `python`, processes still communicate primarily over byte/text streams; not every pipeline carries .NET objects end to end.

PowerShell variables begin with `$`, and environment variables are written `$env:NAME`. Single quotes `'...'` denote literal strings; double quotes `"..."` support variable expansion. To execute a path stored in a string, use the call operator `&`, such as `& './my tool.exe'`.

**Exit codes:** `$?` is a Boolean reflecting whether the last operation succeeded according to PowerShell; `$LASTEXITCODE` is the numeric code of the **most recent native program** or a script that executed `exit`. Subsequent cmdlets do not necessarily update `$LASTEXITCODE`, so read each variable in the proper context. Many cmdlet errors are *non-terminating errors*; to route them into `try/catch`, add `-ErrorAction Stop`.

Scripts use the `.ps1` extension. On Windows, running scripts is also subject to **execution policy** and organizational policies; use `Get-ExecutionPolicy -List` to inspect and comply with environment rules.

## 8. CMD: Traditional Windows Batch Language

CMD is used in `.bat`/`.cmd` files, legacy tooling, and many existing Windows workflows:

```bat
@echo off
setlocal
set "TARGET=notes.txt"

if not exist "%TARGET%" (
    echo Khong tim thay %TARGET% 1>&2
    exit /b 1
)

type "%TARGET%" | findstr /i "shell"
if errorlevel 1 (
    echo Khong tim thay chuoi shell 1>&2
    exit /b 1
)

endlocal
```

In CMD, `set "NAME=value"` assigns a variable, `%NAME%` reads it, and `setlocal` scopes environment changes to the batch context. `if errorlevel 1` is true when the error code is **greater than or equal to 1**, not an exact equality check against 1. `exit /b N` exits the batch context with code N; plain `exit` can close the entire CMD process.

`for` loops use `%%F` inside batch files but `%F` when typed directly at the CMD prompt. Inside `( ... )` command blocks, CMD normally expands `%VAR%` when parsing the entire block, so a value assigned earlier inside the same block is not immediately visible. When needed, use `setlocal EnableDelayedExpansion` and `!VAR!` after understanding how delayed expansion affects data containing exclamation marks.

CMD does not natively support `$HOME`, `$(...)`, or `[[ ... ]]` from Unix shells, nor does it have object pipelines like PowerShell. A batch script does not become PowerShell just because it is invoked from Windows Terminal.

## 9. Quick Task-Based Syntax Reference

| Operation | POSIX sh / Bash / Zsh | Fish | PowerShell | CMD |
|---|---|---|---|---|
| Print current directory | `pwd` | `pwd` | `Get-Location` | `cd` |
| List files, including hidden files | `ls -la` (external command) | `ls -la` (external command) | `Get-ChildItem -Force` | `dir /a` |
| Read `PATH` | `printf '%s\n' "$PATH"` | `printf '%s\n' $PATH` | `$env:PATH` | `echo %PATH%` |
| Set environment variable | `export APP_MODE=dev` | `set -gx APP_MODE dev` | `$env:APP_MODE = 'dev'` | `set "APP_MODE=dev"` |
| Locate `git` program | `command -v git` | `type -p git` | `Get-Command git` | `where git` |
| View last status | `echo "$?"` | `echo $status` | `$?` / `$LASTEXITCODE` | `echo %ERRORLEVEL%` |
| Run program in current directory | `./tool` | `./tool` | `.\tool.exe` (Windows) | `.\tool.exe` |
| Redirect stderr to file | `tool 2>errors.log` | `tool 2>errors.log` | `tool 2>errors.log` | `tool 2>errors.log` |

**Note:** external commands such as `ls`, `grep`, and `git` only work when installed and discoverable. `where` in CMD is a Windows program; in PowerShell, `where` is usually an alias for `Where-Object`, so invoke `where.exe` to use the Windows utility. Unix-like names such as `ls` in PowerShell may be cmdlet aliases with different parameters and output types than Unix utilities.

### 9.1. Variables, Quoting, Command Substitution

| Concept | POSIX sh / Bash / Zsh | Fish | PowerShell | CMD |
|---|---|---|---|---|
| Assign regular variable | `name='A B'` | `set name 'A B'` | `$name = 'A B'` | `set "name=A B"` |
| Read variable | `"$name"` | `"$name"` | `$name` | `%name%` |
| Command substitution | `$(date)` | `(date)` | `$(Get-Date)` (subexpression) | No direct equivalent; batch commonly uses `for /f` |
| End `if` block | `fi` | `end` | `}` | `)` when using parenthesized blocks |
| File wildcards | Shell typically expands `*.txt` | Fish has its own glob rules | Typically via `-Path`/`-Filter` parameters | Wildcards are often expanded by the target program |

In sh/Bash, `"$file"` keeps a path with spaces as **one argument**; omitting quotes can trigger unintended word splitting and wildcard expansion. In Fish, list variables follow different element rules; PowerShell has its own quoting rules, especially when calling native programs; CMD expands `%VAR%` differently from Bash. Therefore, quoting must match the actual shell rather than being copied mechanically.

### 9.2. stdin, stdout, stderr, and Pipelines

A typical process has **stdin (0)** for reading input, **stdout (1)** for writing normal output, and **stderr (2)** for writing errors. In POSIX sh/Bash:

```sh
grep 'ERROR' app.log > matches.txt 2> errors.txt
cat app.log | grep 'ERROR'
```

The first command redirects output to `matches.txt` and error messages to `errors.txt`. The second uses `|` to connect stdout to stdin. By default, a pipeline's exit code in traditional shells is taken from the last command; an earlier command can fail while the whole pipeline still reports success. Bash provides `pipefail` to handle this; POSIX sh does not guarantee that option.

Between **cmdlets**, PowerShell pipelines pass objects with properties such as `Name` and `Length`; between native programs, communication still occurs primarily through text/byte streams. PowerShell also has separate warning, verbose, and debug streams, which must be distinguished when redirecting.

**Exit codes:** the common convention is `0` for success and non-zero for an unsuccessful result or special state. Specific meanings are defined by each program: `grep` returns `1` if no lines match, which may be an expected outcome. Read the exit code immediately after the relevant command, before another command alters the state.

## 10. PATH, Operating System, and Running Scripts

**PATH** is an environment variable listing directories searched when invoking a program by name. On Unix, entries are normally separated by a colon `:`; on Windows, by a semicolon `;`. Cross-platform PowerShell uses the separator of the host operating system.

Examples of adding a directory to `PATH` in the **current session**:

```sh
# POSIX sh / Bash / Zsh on Unix
PATH="$HOME/.local/bin:$PATH"
export PATH
```

```fish
# Fish: modifies PATH only in the current session
set -gx PATH "$HOME/.local/bin" $PATH
```

```powershell
# PowerShell: matches the OS PATH separator
$env:PATH = "$HOME/bin$([IO.Path]::PathSeparator)$env:PATH"
```

```bat
rem Windows CMD
set "PATH=%USERPROFILE%\bin;%PATH%"
```

A process's environment variables are **passed down to child processes**, not automatically propagated back to parent processes or to all subsequently opened windows. Persistent configuration requires shell startup files, user profiles, or OS/organization-managed settings. Do not carelessly prepend or add the current directory `.` to `PATH`, as it can accidentally execute an untrusted program.

Running scripts with an explicit interpreter:

```sh
sh ./portable.sh
bash ./build.bash
zsh ./helper.zsh
fish ./helper.fish

# Unix: if an appropriate shebang and execute permission are present
chmod +x ./portable.sh
./portable.sh
```

```powershell
pwsh -File ./report.ps1
./report.ps1
```

```bat
rem Windows CMD
cmd /c report.cmd
report.cmd
```

On Unix, the **shebang** selects the interpreter when directly executing a file with execute permission. If you run `sh foo.sh` or `bash foo.sh`, the invocation command itself selects the interpreter regardless of the shebang inside. Windows uses `.bat`/`.cmd` for CMD and `.ps1` for PowerShell. On Windows PowerShell, scripts are commonly invoked as `.\script.ps1`; CRLF/LF and encoding differences must also be considered when moving scripts across operating systems.

## 11. Startup Configuration Files

| Shell | Common files / mechanisms | Key points to know |
|---|---|---|
| POSIX sh | `ENV` for some interactive cases | No single standard `.shrc` across all systems |
| Bash | `~/.bashrc`, `~/.bash_profile`, `~/.profile` | Login shells and interactive non-login shells read different configs; `.bash_profile` does not automatically source `.bashrc` unless configured |
| Zsh | `~/.zshenv`, `~/.zprofile`, `~/.zshrc` | `.zshrc` for interactive, `.zprofile` for login |
| Fish | `~/.config/fish/config.fish` | Can use `status is-interactive` to guard interactive-only behavior |
| PowerShell | `$PROFILE` | Profile path varies by user, version, and host application |
| CMD | AutoRun or batch files as needed | No direct `rc` equivalent |

Do not put banner-printing commands or interactive-only commands where non-interactive scripts will load them, as doing so can break CI output or remote automation tools.

## 12. Choosing a Shell per Scenario

```mermaid
flowchart TD
    A["Need to run commands or script"] --> B{"Primary platform / goal?"}
    B -->|"Unix; must run across many systems"| C["POSIX sh"]
    B -->|"Unix; Bash is guaranteed"| D["Bash"]
    B -->|"Windows admin or structured data"| E["PowerShell"]
    B -->|"Maintain legacy Windows batch"| F["CMD"]
    A --> G{"Primarily interactive?"}
    G -->|"Customization, completion"| H["Zsh or Fish"]
```

- **Minimal container startup:** POSIX sh if the environment only promises `/bin/sh`.
- **Linux/CI builds with Bash:** Bash for arrays, extended conditionals, and `pipefail`; declare dependencies clearly.
- **Personal macOS terminal:** Zsh works well interactively, though CI scripts still need an explicit interpreter.
- **Interactive work with autosuggestion:** Fish, while Bash scripts continue to run via Bash.
- **Windows administration, services, JSON/CSV, and system objects:** PowerShell with cmdlets and object pipelines.
- **Maintaining legacy batch programs:** CMD to preserve `.cmd`/`.bat` syntax dependencies.
- **Windows with WSL:** Bash inside WSL runs in a Linux environment; `/home/...` paths and Linux executables differ from `C:\...` and Windows executables even though interop exists.

## 13. Common Errors and How to Spot Them

| Symptom | Cause | Resolution |
|---|---|---|
| `[[: not found` or syntax error near `(` | Fed Bash syntax to `sh` | Invoke Bash properly or rewrite using POSIX syntax |
| `export: command not found` in Fish | Copied sh/Bash command | Use `set -gx NAME value` |
| `$env:PATH` printed literally in CMD | Used PowerShell syntax | Use `%PATH%` |
| `%PATH%` printed literally in PowerShell | Used CMD syntax | Use `$env:PATH` |
| Path containing spaces gets split | Missing quotes or wrong expansion rules | Check quoting syntax for the active shell |
| `command not found` despite thinking it's installed | `PATH`, command name, or execution environment differs | Check `command -v`, `Get-Command`, or `where` |
| Pipeline reports success though earlier command failed | Default checks only the last pipeline command | Check each command; in Bash consider `pipefail` |
| Script works locally but fails in CI | Default shell, `PATH`, or external tools differ | Specify interpreter explicitly and test in a matching environment |

On Unix, `printf '%s\n' "$SHELL"` shows the configured login shell in many environments, **not guaranteed proof of the currently running shell** (a subshell may have been started). In PowerShell, use `$PSVersionTable.PSVersion` to check the version. Always inspect how the interpreter was invoked when tracing issues.

## 14. Guided Practice

**Practice A — Same POSIX script on sh and Bash.** Create `hello.sh`:

```sh
#!/bin/sh
name=${1:-"người học"}
printf 'Xin chào, %s\n' "$name"
```

Run `sh hello.sh "Nguyen Van A"` and observe `Xin chào, Nguyen Van A`. Omit the argument to get `Xin chào, người học`. Test with `bash hello.sh` to see that POSIX syntax still works in Bash; the reverse does not hold for all features.

**Practice B — Observe environment variable scope.** In your active shell, following the table in Section 9, set and read back `APP_MODE=dev`. Open a separate new terminal window and inspect the variable. Explain why an assignment in the old session does not persist permanently.

**Practice C — Filter exit codes on Unix.** Run sequentially:

```sh
printf 'OK\nERROR\n' | grep 'ERROR'
printf 'OK\nERROR\n' | grep 'MISSING'
printf 'Mã thoát grep: %s\n' "$?"
```

The first filter prints `ERROR`. The second finds no match and `grep` returns `1`; the last command prints that code. In PowerShell, try `Get-ChildItem -File | Select-Object Name, Length` and observe how object properties flow through the pipeline.

## 15. Core Principles to Remember

Whenever you encounter a shell command, identify **(1) the interpreter**, **(2) whether it is a built-in/alias or an external program**, **(3) how quoting, variable expansion, and `PATH` work**, **(4) what kind of data flows through the pipeline**, and **(5) how errors/exit codes are checked**. These five questions prevent most confusion when switching among POSIX sh, Bash, Zsh, Fish, PowerShell, and CMD.
