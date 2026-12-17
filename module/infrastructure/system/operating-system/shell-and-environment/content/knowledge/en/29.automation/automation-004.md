# Do Not Depend on Prompts, Aliases, or Session History

## 1. Problem: Works Fine in the Terminal, Fails in Automation

An engineer opens a terminal, types `deploy staging`, and watches it run. Later, they put that exact line into CI or a Scheduled Task, and the system reports `command not found`. The reason may be that `deploy` is not an executable at all: it is merely an **alias or function** configured in the interactive terminal session. Another script reads command history to "re-run yesterday's action", yet CI has no session history. Yet another automation tool waits for `$` or `PS>` to appear before sending the next command, even though prompts are customized or absent.

These examples share a single mistake: **confusing a human's interactive environment with a stable machine execution interface**.

The lesson **"Do Not Depend on Prompts, Aliases, or Session History"** belongs to the **Automation** chapter of the `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` module. The module's overall goal is mastering the shell, paths, quoting, environment variables, I/O streams, pipelines, exit codes, scripting, and process control, while distinguishing Bash from PowerShell for **safe, testable** automation.

After this lesson, you will be able to:

1. Explain the differences between a **terminal**, an **interactive shell**, a **non-interactive shell**, and a **directly invoked process**.
2. Distinguish **prompt**, **alias**, **function**, **history**, **profile/startup script**, and a **real executable**.
3. Predict why a command works only inside a terminal session yet fails in cron, systemd, CI, Task Scheduler, or services.
4. Write automation with **explicit inputs**, self-checking dependencies, defined PATH/cwd/encoding, and zero reliance on history.
5. Collect **stdout, stderr, and exit status** instead of guessing state from prompt characters or terminal text.
6. Test Bash/POSIX sh, PowerShell, and CMD in clean/non-interactive environments to uncover hidden dependencies.

**General principle:** conveniences that help humans type faster (aliases, history, decorative prompts, completions, personal profiles) **are not API contracts**. Scripts must declare their environmental requirements and pass data via arguments, files/configs, or controlled stdin.

## 2. Layer Diagram: Terminal, Shell, Process, and Session Resources

```mermaid
flowchart TD
    H["User + terminal/console"] --> I["Interactive shell"]
    I --> F["Prompt, alias, history, completion, profile"]
    I --> X["Command parser and process creation"]
    A["CI/cron/service/app"] --> N["Non-interactive shell or process API"]
    N --> X
    X --> P["Executable, stdin/stdout/stderr, exit code"]
    F -. "Not present by default in automation" .-> N
```

A **terminal** is an interactive I/O interface, which may involve a pseudo-terminal (PTY), console buffer, terminal emulator, and display mechanisms. A **shell** is a command interpreter; it can run interactively with a prompt or execute scripts without a terminal. A **process** is an OS-executed entity with a PID, cwd, environment, handles/file descriptors, and exit status.

When a shell runs an external program, the program normally **cannot directly access** the parent shell's alias table or command history. It may inherit exported environment variables, file descriptors, and working directory, yet **cannot assume** things like `PS1`, shell functions, aliases, or command history exist inside the child.

### 2.1. Four Easily Confused Information Layers

| Layer | Example | Should a Script Depend on It? |
|---|---|---|
| **Interactive interface** | Prompts, colors, completions, status lines | **No** |
| **Session shell customizations** | Aliases, profile-loaded functions, key bindings | **No**, unless packaged as official code/dependencies |
| **Process state** | cwd, environment, umask, locale, privileges | **Possibly**, but must be explicitly set or verified |
| **Program interface** | Executable, argv, stdin, stdout/stderr, exit code | **Yes**, when the contract is documented and tested |

### 2.2. Automation Is a Reproducible Run

A well-designed run should be described by:

```text
Operation + versioned code + explicit input/config
  + declared executable dependencies
  + controlled identity/cwd/environment
  + stdin/stdout/stderr policy
  + timeout + exit status + observable artifacts
```

There is no need to know what the operator typed in a terminal hours ago, which aliases were set, or what colors their prompt displayed. Two runs with the same inputs/versions and matching dependencies can have their results **compared against the contract**; there is no guarantee output will be bit-for-bit identical if the workflow intentionally uses time, network, or external state.

## 3. A Prompt Is a UI Cue, Not a Completion Signal

In Bash, prompts are commonly built from `PS1` (and related variables like `PS2` where applicable). Users can put `$`, `#`, paths, timestamps, ANSI colors, or command output inside prompts. PowerShell has a `prompt` function generating text for interactive hosts; CMD has the `PROMPT` environment variable and its own symbol syntax.

**No prompt is a protocol confirming a command succeeded.**

### 3.1. The Same Machine Can Show Different Prompts

```text
user@host:~/app$                   # Custom interactive Bash
PS C:\Work>                       # Common default PowerShell prompt
C:\Work>                          # CMD prompt
λ                                  # Custom prompt
```

These strings are **illustrations** only. In non-interactive logs, prompts may **not appear at all**. If a script tries to match `"$ "`, `"> "`, or `"PS"` to detect when a command finishes, it can hang, misdetect, or mistake program output for a prompt.

### 3.2. Prompts Can Appear Even When a Command Fails

After a command returns a nonzero exit code, an interactive shell still displays the next prompt. Conversely, a succeeding program may print no output at all. Therefore:

- **Success/failure:** check exit status and post-conditions, not the prompt.
- **Data:** read stdout in the agreed format.
- **Diagnostics:** collect bounded stderr and logs.
- **Continued interaction:** if a program truly requires a terminal, use a clearly designed PTY/interactive protocol.

### 3.3. Detecting Prompts by Scanning Output Is Error-Prone

A tool may print `$` or `>` inside JSON, help text, or prose. ANSI color codes, control sequences, locale, and terminal size also alter output. In automation, **wait for process exit** or look for an **application-controlled marker** over a properly escaped and authenticated protocol; never regex-match user prompts.

## 4. Interactive and Non-Interactive Shells Are Not Equivalent

Bash can run:

```bash
# Example when Bash is available:
bash -c 'printf "noninteractive\\n"'
bash -i -c 'printf "interactive requested\\n"'
```

`-i` requests interactive Bash; `-c` reads commands from a string. Yet interactive does not guarantee a real terminal: forcing `-i` in CI can trigger job-control warnings, startup files, prompts, and other side effects. **Never force interactive mode just to make aliases work.**

### 4.1. Bash Checks Interactivity via Shell Flags

In Bash:

```bash
case $- in
  *i*) printf 'Interactive Bash\\n' ;;
  *)   printf 'Non-interactive Bash\\n' ;;
esac
```

The special variable `$-` contains the active shell's flags; the letter `i` indicates interactive Bash. This is a way to observe, not a way to "make automation work". A script should work in its **intended non-interactive mode**.

### 4.2. Having No TTY Differs From Being Non-Interactive

A command can receive stdin from a file or pipe even inside an interactive shell; conversely, a PTY can be allocated for a shell executing a script. Check separately:

```sh
if [ -t 0 ]; then
    printf 'stdin is a terminal\\n'
else
    printf 'stdin is not a terminal\\n'
fi
```

`test -t 0` checks whether fd 0 is a terminal. It **does not tell you** what interactive flags, aliases, or profiles the current process has. For batch scripts, avoid relying on either: do not prompt and handle non-terminal stdin cleanly.

### 4.3. Non-Interactive Scripts Should Reject Missing Input

A human-oriented CLI might ask "Enter filename?" when an argument is missing. In CI, that prompt can hang because nobody answers stdin. In automation, prefer:

```text
missing required --input
exit code: nonzero
usage emitted to stderr
```

You can support interactive prompts in a separate UI layer if needed, yet **core automation** must take explicit inputs and never unexpectedly question a human.

## 5. Aliases: Convenient for Typing, Unreliable as Script Dependencies

Aliases typically map a short keyword to a text string substituted by the shell per its parsing rules. For example, in interactive Bash:

```bash
alias ll='ls -lah'
alias gs='git status --short'
```

Names like `ll` and `gs` here are not necessarily executable files on PATH. They may exist only in the **current shell**, loaded from a user's `.bashrc`, or just typed manually.

### 5.1. Bash Does Not Expand Aliases by Default in Non-Interactive Shells

Bash normally performs alias expansion only in interactive shells. In non-interactive Bash, the `expand_aliases` option is off by default; even if explicitly enabled, **parsing and alias expansion timing** can yield surprises:

```bash
# Run in Bash for observation only (do not use in production jobs).
shopt -s expand_aliases
alias hello_alias='printf "%s\n" "hello"'
hello_alias
```

If Bash reads the alias definition and its invocation in **the same compound command or parse unit before execution**, the alias may not expand as expected. Therefore, "enabling `expand_aliases` to fix scripts" does not guarantee personal aliases load correctly, and adds parser fragility.

**Subtle point:** POSIX shell also defines aliases in the shell language, yet rules in other shells can differ from Bash. Do not claim *every non-interactive shell forbids aliases*; the lesson is that **automation must declare real logic instead of expecting session aliases**.

### 5.2. Aliases and Functions Differ

A shell function executes logic under a shell-managed name, whereas an alias is typically **text substitution at parse time**. Example:

```bash
# Inside a managed Bash script file:
show_status() {
    git status --short -- "$@"
}
show_status
```

A function inside **the script file itself** is a source-recorded dependency, unlike expecting a function preloaded from `~/.bashrc`. Still, the `git status --short -- "$@"` snippet depends on Git syntax/version and input semantics; in production, validate arguments per exact requirements.

In Bash, functions can be exported through the environment via a special mechanism, yet inherited functions should not be treated as a cross-shell/cross-platform contract, especially in privileged processes or untrusted environments.

### 5.3. Distinguishing Alias, Function, Builtin, and Executable

In Bash:

```bash
type -a ls
type -a ll
type -a git
command -v git
```

`type -a` shows all ways the current shell resolves a name, including aliases, functions, builtins, and executables. `command -v` reports how a name is **known to the shell**, which **does not necessarily prove it is an external executable** since it could be a builtin/function/alias.

To find an executable on PATH in Bash:

```bash
git_executable=$(type -P git) || {
    printf 'ERROR: git executable not found on PATH\n' >&2
    exit 69
}
printf 'Git executable: %s\n' "$git_executable"
```

`type -P` is **Bash-specific**. It separates executable lookup from aliases/functions, though it still depends on a trusted PATH; for privileged operations, executables must live at deployment-controlled, write-protected paths.

### 5.4. How to Avoid Alias Dependencies

A script should:

- Invoke **real executables** with verified names/paths, such as `git`, `grep`, `python3`, not `gs` or `ll` from a profile.
- For reusable logic, place **functions inside the script itself** or a version-controlled library sourced from a controlled path.
- Write **explicit arguments**, rather than letting a user alias silently inject `--force`, `--color`, or redirection.
- Avoid using `eval` to execute alias strings stored in variables.

Do not "just `source ~/.bashrc` before running CI" to import aliases. That file is **user customization code**, which can alter PATH, toggle options, print text to stdout, run interactive commands, or exit the shell.

## 6. PowerShell: Aliases, Functions, Cmdlets, and Applications Have Lookup Precedence

PowerShell performs command discovery across **Alias**, **Function**, **Cmdlet**, **ExternalScript**, and **Application**. Names like `ls`, `dir`, `cat`, `?`, or `where` inside PowerShell can be PowerShell aliases/syntax rather than identical equivalents to `ls.exe`, CMD's `dir`, or `/usr/bin/cat`.

### 6.1. Inspect Command Resolution Order

```powershell
Get-Command -Name ls -All
Get-Command -Name Get-ChildItem -All
Get-Command -Name where -All
Get-Alias -Name ls -ErrorAction SilentlyContinue
```

Each line only **inspects the current session**, creating no files and changing no aliases. Results can differ across Windows PowerShell 5.1, PowerShell 7, loaded modules, profiles, and OSes.

### 6.2. `where` in PowerShell May Not Be `where.exe`

```powershell
# List the real application:
Get-Command -Name where.exe -CommandType Application -All

# Invoke the executable once verified present:
where.exe pwsh.exe
```

`where.exe pwsh.exe` may return nonzero if PowerShell 7 is not installed; that does not mean an alias is broken. A bare `where` **without `.exe`** in PowerShell resolves to `Where-Object` via an alias. Thus, if you genuinely want the Windows utility, use `where.exe` or its full path.

### 6.3. Avoid Aliases in Formal PowerShell Scripts

Instead of:

```powershell
# Session-dependent and hard to read in code review:
ls | ? Name -like '*.log'
```

Use:

```powershell
Get-ChildItem -LiteralPath 'C:\Logs' -File -ErrorAction Stop |
    Where-Object { $_.Name -like '*.log' }
```

Cmdlets use full names, and paths use `-LiteralPath` to avoid interpreting wildcards in input paths. Even so, `Get-ChildItem` can still be shadowed by a same-named function/alias in a customized session; for sensitive work, use **module-qualified commands** or a clean shell environment, such as `Microsoft.PowerShell.Management\Get-ChildItem` in supporting environments, and verify trusted modules.

### 6.4. Aliases Can Differ Across Sessions or Modules

`Set-Alias` or `New-Alias` alters the **alias table in the current session/scope**; it does not persist to disk for future processes. If a profile reloads that alias, it depends on the profile running and profile access permissions. The same `.ps1` invoked from an editor, CI, and `pwsh -NoProfile` can encounter **different alias tables**.

A script's correctness must come from **its own code and explicit dependencies**, not the launcher's alias table.

## 7. CMD: DOSKEY Macros and Command History Are Not Batch Scripts

In Windows Command Prompt, the `doskey` utility defines **macros** to shorten typing in an interactive console:

```bat
doskey ll=dir /a
doskey /macros
doskey /history
```

These are **illustrative commands for interactive CMD**. The `ll` macro does not correspond to an `ll.exe` on PATH, and DOSKEY macros **do not expand directly inside batch files** the way they do at an interactive CMD prompt. History is managed by DOSKEY for the console/session environment, not as a stable configuration store for task automation.

### 7.1. What Batch Files Should Use Instead of Macros

Instead of expecting `ll`, call the real command directly:

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion
dir /a "%CD%"
set "rc=%ERRORLEVEL%"
endlocal & exit /b %rc%
```

This snippet simply lists the working directory. It requires no DOSKEY macros, history, or customized prompt. However, `%CD%` is still **the current cwd state**; in real tasks, specify validated input paths or explicitly configured directories rather than assuming cwd is always right.

### 7.2. CMD Prompt Is a Decorative Variable

In CMD:

```bat
prompt $P$G
```

is an example setting the prompt to display path and `>` in a CMD session, **without changing batch content or results**. Scripts do not need to call `prompt`; batch scripts must never scan stdout looking for a prompt. If you see `C:\Work>` in a transcript, that is **console UI**, not necessarily output from the command that just ran.

### 7.3. `cmd /d /c` Clarifies the Batch Execution Environment

```bat
cmd /d /c "echo Batch-style command"
```

`/c` executes the command and terminates the CMD process; `/d` disables registry AutoRun commands for that CMD invocation, eliminating one source of startup customization. **It does not clear PATH, environment, or side effects established by the parent process**, is not a sandbox, and does not replace protecting batch files and executables.

### 7.4. CMD `setlocal` Scopes Variable Changes Inside Batch Files

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion
set "RUN_MODE=batch"
echo RUN_MODE=%RUN_MODE%
endlocal
```

`setlocal` limits most environment changes to that batch scope; `endlocal` restores the prior environment. It **does not** isolate the filesystem, child processes, or network side effects. With untrusted input, CMD percent/delayed expansion remains a source of quoting bugs; prefer PowerShell/direct APIs when paths are complex.

## 8. Session History Is Only a Memory Aid, Not a Data Source

**Command history** helps operators recall previously typed commands. However, history is not a complete transaction log, not configuration, not a reliable source of "the last successful command", and not a guaranteed automation API.

### 8.1. Bash History Does Not Necessarily Contain Every Command

Interactive Bash has the `history` builtin, variables like `HISTFILE`, `HISTSIZE`, `HISTFILESIZE`, `HISTCONTROL`, and history read/write policies. The common `~/.bash_history` file may:

- Lack commands just typed because the session has not flushed yet.
- Omit commands due to ignore policies (leading space, duplicates, specific settings).
- Differ across multiple parallel terminals.
- Be disabled, cleared, line-capped, or redirected elsewhere.
- Be absent in non-interactive Bash since history is not enabled the same way.

```bash
# Observe in interactive Bash only:
history 5
printf 'HISTFILE=%s\n' "${HISTFILE-}"
```

`history 5` shows part of history and **does not** guarantee listed commands represent complete execution history or succeeded. `HISTFILE` can contain sensitive data; never extract/dump entire histories into support logs without a security review.

### 8.2. PowerShell `Get-History` and PSReadLine History Are Two Different Things

```powershell
Get-History | Select-Object -Last 5
```

`Get-History` operates on the PowerShell engine's session history, which does not mean a new PowerShell process can access all of it. The PSReadLine module may manage **command-line input history** separately and save it to a file per configuration, yet availability depends on host, version, permissions, policy, and environment.

Do not conflate `Get-History` with PSReadLine history or write automation that reads history for input. Each history mechanism has **different scope, write timing, and retention**.

### 8.3. CMD DOSKEY History Is Also Unstable Across Runs

`doskey /history` generally shows only the command history of that console/session; a batch file running in CI is not guaranteed to see commands typed in an interactive CMD window yesterday. A task running under another account, session, or Windows Service also does not inherit a user's typed history.

### 8.4. History Is Not a Secret Store or Audit Log

Command lines in history can contain tokens, passwords, or sensitive paths; trying to retrieve history from scripts can leak information. Conversely, an important command may be omitted from history. A system requiring auditability needs a **purpose-built event log**: requester, operation, input ID, version, timestamp, exit code, and post-conditions, with clear access controls/retention.

### 8.5. Do Not Use "The Previous Command" as Business State

Instead of:

```text
Read last command from history
  -> guess report name and deploy environment
  -> re-run with automation privileges
```

do:

```text
automation --environment staging --input manifest.json
  -> validate config and identity
  -> execute defined operation
  -> record run ID, exit code, and artifact ID
```

Inputs and state must come from managed **parameters, configs, state stores, or artifact manifests**—never from personal history simply because it was convenient manually.

## 9. Startup Files and Shell Profiles: An Often-Overlooked Hidden Dependency

A common workaround for "script can't find `ll`" is adding `source ~/.bashrc`. That may make the script work on the author's machine, yet turns it into a dependency on **a file of custom user code**. That profile file might be edited later, print text to stdout, run `stty` without a TTY, alter PATH, define functions, set traps, or exit the shell.

**Never start automation by sourcing an entire personal profile.** Declare only the truly needed dependencies, use reviewed config, and distinguish shell modes.

### 9.1. Bash: Login and Interactive Are Two Separate Axes

| How Bash Is Invoked | Common Startup Files | Risk to Automation |
|---|---|---|
| Interactive login shell | System profile and user login profile per Bash rules; may indirectly source `.bashrc` | User PATH/aliases/functions cause "works on my machine" |
| Interactive non-login shell | Often reads `~/.bashrc` when applicable | Aliases and PS1 exist; behavior does not represent cron |
| Non-interactive Bash script | Normally skips `~/.bashrc`; uses `BASH_ENV` if set | Script fails expecting aliases; `BASH_ENV` can inject startup code |
| `bash --noprofile --norc` | Reduces reading certain profile/rc files | Does not clear all environment, dependencies, or every startup hook |
| Bash invoked as `sh` | Uses different rules than standard Bash, depending on mode | Do not assume bashisms/profiles behave like `bash` |

Exact rules depend on **mode, invocation, environment, and version**. `BASH_ENV` is noteworthy: non-interactive Bash can read a file named by this variable, so **having no prompt does not mean startup is completely clean**.

### 9.2. A Read-Only Example to Inspect Startup Configuration

```bash
printf 'Bash version: %s\n' "$BASH_VERSION"
printf 'Shell flags: %s\n' "$-"
printf 'BASH_ENV configured? %s\n' "$([[ -n ${BASH_ENV-} ]] && printf yes || printf no)"
printf 'PATH=%s\n' "$PATH"
```

This example is Bash-specific. It checks only **current configuration values**, not whether the shell definitely loaded every startup file. When logging environment, avoid printing secrets/credential-related variables; even `PATH` can reveal system structure, so restrict where it is stored.

### 9.3. POSIX sh and Other Shells

Do not lump `sh`, Bash, Zsh, and Fish into one startup mechanism. POSIX sh defines `ENV` rules for interactive shells per standard, whereas specific shells have their own rc/configs. Zsh reads `.zshenv` in invocations broader than interactive shells, so calling `zsh -c` does not guarantee zero startup effects. Fish has its own config/interactive detection semantics rather than Bash aliases/PS1.

**Right learning approach:** read startup documentation for the **exact shell and version**, test in the real automation environment, and keep essential dependencies in **version-controlled scripts/configs**.

### 9.4. PowerShell Profiles

PowerShell has multiple profiles across **host/user scopes**. `$PROFILE` shows the profile paths for the current session; their contents are **PowerShell code** capable of setting aliases/functions, importing modules, and changing prompts.

```powershell
$PROFILE | Format-List *
Get-Command -Name Get-Date -All
```

This is a read-only inspection in the session. Do not assume `$PROFILE` exists on every machine or loads when automation runs. In headless runners, you can use:

```powershell
# Example launch command from a parent process where pwsh is installed:
# pwsh -NoLogo -NoProfile -NonInteractive -File ./job.ps1 -InputFile ./data.txt
```

- `-NoProfile`: skips loading PowerShell profiles per standard PowerShell rules.
- `-NonInteractive`: operations requiring user interaction can fail instead of waiting on a prompt.
- `-File`: executes the script from a file rather than building a PowerShell code string with user data.

These flags **do not replace** module loading policies, PATH, environment, permissions, or input validation. Windows PowerShell 5.1 is usually invoked as `powershell.exe`; PowerShell 7+ usually as `pwsh`.

### 9.5. CMD AutoRun and Process Initialization

CMD supports AutoRun via the registry; invoking `cmd /d /c ...` disables AutoRun for that CMD process. That helps automation needing a less customized environment, yet **does not stop** the invoked batch file itself from altering environment or performing unintended actions.

From Python/.NET/Node programs with process-creation APIs, if **a command interpreter is unnecessary**, invoke the executable directly; avoid spawning CMD just to set cwd or environment since process APIs already support those attributes.

## 10. PATH, Executables, and Versions: Turning Assumptions Into Explicit Dependencies

An alias can hide the fact that a command doesn't exist. Even without aliases, calling `git`, `grep`, `tar`, or `python` still depends on PATH, the installed executable, and its version.

### 10.1. Verify Dependencies Before Doing Work

In POSIX shell:

```sh
require_command() {
    if ! command -v "$1" >/dev/null 2>&1; then
        printf 'ERROR: required command missing: %s\n' "$1" >&2
        return 69
    fi
}

require_command git || exit $?
require_command grep || exit $?
```

This is a **preflight**, not an absolute trusted-executable check. `command -v` can return an alias/function/builtin in the running shell. If you must guarantee an external executable, use the shell/runtime's path resolution mechanism (`type -P` in Bash or `Get-Command -CommandType Application` in PowerShell), and **control PATH and executable write permissions**.

### 10.2. PATH Is Not a Trusted List by Default

```sh
printf 'PATH=%s\n' "$PATH"
```

In CI/cron, PATH may be shorter than in a terminal; in interactive shells, package managers or tool version managers may prepend `~/.local/bin` or a user-owned directory. If root/a service runs with a PATH starting with a user-writable directory, a same-named command can pick the **wrong executable**.

For critical automation:

1. Know the **version** and installation source of tools.
2. Use absolute paths or a deployment-configured allowlisted PATH.
3. Verify that the path and its parent directories **cannot be modified by unauthorized identities**.
4. Never accept arbitrary executables from untrusted input.
5. Record tool versions in metadata for reproducibility.

### 10.3. Do Not Take `which` Output as the Whole Truth

`which` varies across implementations, is typically an external command, and may not know about the current shell's aliases/functions. `type`, `command -v`, and `Get-Command` have different semantics. Never treat a single `which tool` command as a security certificate for an executable.

### 10.4. Version Managers and Personal Shell Environments

Many developers install Node/Python/Java via version managers loaded inside `.bashrc`, `.zshrc`, or PowerShell profiles. In headless/CI runs, if the profile does not load, `node` may be missing or resolve to a different version.

**Solution:** put version selection into a **version-controlled toolchain manifest, image/container, or environment setup step**, then verify the version with explicit output/exit status. Do not rely on "starting a user's login shell" as the sole way to select a runtime.

## 11. Working Directory and Relative Paths Are Session State

A command run in a terminal can use `./data.txt` because the user happens to be inside the project directory. Cron, Task Scheduler, systemd, or an IDE can spawn the process with a different cwd.

```text
Developer:
  cwd = /home/user/project
  command = ./job.sh ./data.txt

CI runner:
  cwd = /work/build-472
  command = ./job.sh ./data.txt

=> same relative path string, potentially two different entries or nonexistent.
```

### 11.1. In Bash, Distinguish cwd From the Script's Directory

```bash
printf 'Process cwd: %s\n' "$PWD"
printf 'Script argument 0: %s\n' "$0"
```

`$PWD` reflects the shell-managed value, which can be affected by prior environment/operations; when a physical path is needed on supporting systems, `pwd -P` helps. `$0` is not always an absolute script path, especially when invoked via PATH, symlinks, or `bash -c`. Never write a rule assuming "`dirname $0` is always the real script folder" without considering launch mode.

### 11.2. PowerShell: `$PSScriptRoot` and Process cwd

```powershell
Get-Location
$PSScriptRoot
```

`$PSScriptRoot` represents the directory containing the script/module in appropriate file contexts; at an interactive prompt it may be empty. To read a resource file packaged alongside the script, use `Join-Path -Path $PSScriptRoot -ChildPath 'config.json'` instead of relying on the launcher's cwd. That path still needs access permissions and source verification.

### 11.3. CMD Batch: `%~dp0` and `%CD%`

In batch files:

```bat
@echo off
echo CWD=%CD%
echo Batch directory=%~dp0
```

`%CD%` is the current directory; `%~dp0` expands the drive/path of the **running batch file** per batch parameter expansion rules. `%~dp0` has no equivalent meaning when typed directly at a CMD prompt. UNC paths, symlinks, quoting, and cwd changes still need separate handling.

### 11.4. Configure cwd Directly Instead of Running `cd` in a Shell String

Python `subprocess.run(..., cwd=...)`, Node `spawn(..., {cwd: ...})`, and .NET `ProcessStartInfo.WorkingDirectory` set the child's cwd directly. Do not construct `sh -c 'cd ... && ...'` or `cmd /c "cd ... & tool"` just to do what process APIs already support.

## 12. Environment Variables, Locale, and Configuration: What Is Inherited?

A new process's environment usually comes from its parent process or variables supplied by the launcher. **Never assume** cron/systemd/Task Scheduler inherits environment variables from an interactive terminal opened earlier.

### 12.1. Separate Exported Variables From Shell-Only Variables

In a POSIX-like shell:

```sh
LOCAL_FLAG=example
export EXPORTED_FLAG=example
sh -c 'printf "Exported: %s\n" "$EXPORTED_FLAG"'
```

`LOCAL_FLAG` is unexported, so a new child normally **does not receive** it in the environment; `EXPORTED_FLAG` is received. Shell functions, aliases, history, and job tables do not automatically convert into environment variables. Some shells have function-exporting extensions, yet those are **not portable contracts**.

When a script needs configuration, specify **parameters** or a config file instead of expecting the user to have run `export` beforehand. When using environment variables, treat them as **validated inputs**.

### 12.2. Construct Environments Deliberately

Conceptual example for a non-interactive worker:

```text
APP_ENV=staging
LANG=C.UTF-8        (only when this locale actually exists on the host)
PATH=/usr/bin:/bin   (when valid for the target image/OS)
HOME=/var/lib/worker (only when account and directory permissions match)
```

These are **illustrative values**, not a universal config to copy across every OS. `C.UTF-8` is not guaranteed present on every Unix; `PATH` and `HOME` must match the target runtime. Making PATH too short can break external tool dependencies; making PATH too broad introduces command-hijack risk.

### 12.3. `LANG`, `LC_ALL`, and `TZ` Can Alter Output

A script parsing localized dates, sorting text, or reading decimals can behave differently by locale. Unix `sort` is affected by locale collation; date formatters change month names; timestamps vary by timezone.

For **machine-readable** outputs, specify stable formats such as ISO 8601 with timezone, JSON with a clear schema, or standardized byte formats. When byte-order sorting is required, `LC_ALL=C` can be used for a single command, though never apply it blindly to user Unicode text processing; that can change tool semantics.

### 12.4. `umask`, Permissions, and New Files

Automation creating files must define new file modes/ACLs and who can read them. On Unix, `umask` can differ between a personal shell and a service; on Windows, ACLs may be inherited from parent directories. Never set `umask 000` or grant access to every user just to "make the job run". Provision output directories for the proper service identity.

### 12.5. Environment Is Not an Absolutely Secure Secret Store

Secrets in environment variables can be inherited by children, visible in debug/process inspection/crash dumps where permitted, or printed by `env`/`Get-ChildItem Env:`. Never dump the entire environment to logs; use a scoped secret manager/identity, inject only into the step needing it, and avoid putting credentials on command lines or in history.

## 13. Automation Inputs Must Be Explicit, Not Prompted or Guessed From Session

Instead of a task reading the last command from history and guessing filenames, define an interface:

```text
report-job --input /work/data.txt --pattern READY
report-job --config /etc/report-job/config.json
```

Paths and options are illustrative. In production systems, inputs can come from manifest files, queue messages, or authenticated/authorized API requests, provided **inputs are explicitly passed and validated**, never fetched from prompts.

### 13.1. Command-Line Arguments Have Clear Boundaries

In POSIX shell:

```sh
# Pass two separate arguments, preserving whitespace:
./report-job.sh "my data.txt" "READY TO SEND"
```

The shell strips quotes and passes **two arguments** to the process. Inside the script, quote parameters `"$1"`, `"$2"` when using them, and never pass them to `eval`. From host programs like Python/Node/.NET, pass arguments via **array/list APIs** instead of assembling shell-parsed command strings.

### 13.2. Do Not Use Prompts as Hidden Fallbacks in Batch Mode

Avoid:

```sh
# Anti-pattern in automation:
# [ -z "$INPUT" ] && read -r -p "Input file: " INPUT
```

`read -p` is Bash-specific and may expect a terminal; when stdin is redirected from a pipe, it can read stream data *mistaking it for the prompt answer*. If input is missing, print usage/diagnostics to stderr and return **nonzero**.

### 13.3. Secrets Do Not Belong in Command History

Never ask operators to type passwords into a command string for a script to fish out of history. History can be written to disk or synced improperly, is not guaranteed complete, and does not work in CI. Use managed secret mechanisms; if a tool strictly forces interactive entry, design an intentional operator workflow rather than scraping terminals.

### 13.4. Configuration Must Be Version-Controlled or Policy-Managed

A config file might contain:

```yaml
environment: staging
input_directory: /work/inputs
report_format: json
max_seconds: 30
```

Content is illustrative. Avoid putting all configuration into personal shell profiles. If a config contains command templates or executable paths, it can be **code-equivalent** and require tight write permissions, review, and validation. Secrets should normally be referenced via IDs/secret stores rather than committed directly.

### 13.5. Design Retries and Idempotence Without Relying on "Already Ran Yesterday"

Command history cannot tell you whether a deployment step finished, partially failed, or never ran. If a job may be re-run:

- Use a **run ID** and input version/manifest.
- Write outputs atomically or use business no-overwrite/deduplication keys.
- Distinguish already-existing results from permission errors.
- Use checkpoints or transactions/rollback for multi-step operations.
- Never delete old data assuming an operator "usually runs this command first".

A script with durable state must store it in a **contract-backed state store/artifact/log**, not in a terminal session or history file.

## 14. Status, stdout, stderr: The Real Monitoring Protocol

In automation, orchestrators need to distinguish:

```text
START_FAILED        (child could not be started)
EXITED(0)           (succeeded per tool convention)
EXITED(nonzero)     (other outcome or failure; classify per tool)
TIMED_OUT/CANCELED  (stopped or exceeded deadline)
```

Never replace these with guesses like "a new prompt line appeared" or "this command showed up in history".

### 14.1. Reserve stdout for Machine-Readable Data

```sh
printf '%s\n' '42'               # stdout: data
printf '%s\n' 'INFO: done' >&2   # stderr: diagnostics/logs
```

When the caller parses stdout as a number/JSON, prompts, hints, or debug messages must not intrude. Logging needs a defined format and storage location; stderr must also avoid leaking secrets.

### 14.2. POSIX Shell: Check Exit Status at the Exact Moment

```sh
if grep -F -- 'READY' 'input.txt' >/dev/null; then
    printf 'Found\n'
else
    rc=$?
    case "$rc" in
      1) printf 'Not found\n' ;;
      *) printf 'Search failed: %s\n' "$rc" >&2; exit "$rc" ;;
    esac
fi
```

This assumes `grep` follows the contract exit 0 match, 1 no match, >1 error, and supports `--`. Save the status **immediately after** the command under inspection. Notably, a pipeline may report only the last stage's status, hiding a producer error; Bash has `pipefail`, whereas POSIX sh/CMD lack a universal equivalent.

### 14.3. PowerShell: `$LASTEXITCODE` and `$?` Are Not Interchangeable

```powershell
# Illustrates handling native executables on Windows:
& $env:ComSpec /d /c "exit /b 7"
$nativeCode = $LASTEXITCODE
if ($nativeCode -ne 0) {
    [Console]::Error.WriteLine("Native command failed: $nativeCode")
    exit $nativeCode
}
```

`$LASTEXITCODE` is the numeric exit code from the latest native command in relevant contexts, while `$?` is a Boolean for the success of the latest pipeline/command. For cmdlets, `-ErrorAction Stop` and `try/catch` handle PowerShell errors; nonzero native programs require version-aware policies and explicit code checks.

### 14.4. CMD: `ERRORLEVEL` Must Be Saved Before Any Other Command

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion
cmd /d /c exit /b 7
set "rc=%ERRORLEVEL%"
if not "%rc%"=="0" (
  1>&2 echo ERROR: child exited with nonzero status
  endlocal & exit /b 7
)
endlocal & exit /b 0
```

`cmd /d /c exit /b 7` intentionally simulates an error without changing permissions or deleting data. In batch files, `%ERRORLEVEL%` is expanded at parse time; if you place both the command and the status read inside the same parenthesized block, you may read a stale value. Saving the code on a **separate line outside the block** avoids this common trap.

### 14.5. Wait for Process Termination Instead of Prompt Detection

If an app spawns a child via Python `subprocess.run`, Node `spawn`, or .NET `ProcessStartInfo`, wait for exit/cancellation, drain stdout/stderr, bound output, enforce timeouts, and handle descendant processes if any. Successfully starting a process **does not mean the work finished**.

## 15. Complete Bash Example: No Aliases, No History, No Prompts

**Task:** accept a text file and a literal search string, and print the **count of matching lines** to stdout. Inputs are **two arguments**, errors go to stderr; the script never prompts the user, never reads history, does not need `~/.bashrc`, and invokes no user aliases.

Example file `count-lines.sh`:

```bash
#!/usr/bin/env bash
set -Eeuo pipefail

usage() {
    printf 'Usage: %s INPUT_FILE LITERAL_PATTERN\n' "$0" >&2
}

if (( $# != 2 )); then
    usage
    exit 64
fi

input_file=$1
pattern=$2

if [[ ! -f $input_file ]]; then
    printf 'ERROR: input is not a regular file\n' >&2
    exit 66
fi

# Resolve executable only along deployment-controlled PATH.
# type -P is a Bash builtin, skipping aliases/functions when locating external commands.
grep_path=$(type -P grep) || {
    printf 'ERROR: grep executable missing\n' >&2
    exit 69
}

if [[ -z $grep_path || ! -x $grep_path ]]; then
    printf 'ERROR: grep executable unavailable\n' >&2
    exit 69
}

# LC_ALL=C: example byte-level literal matching on text input.
# Uses no shell alias or eval; pattern and path are arguments.
if count=$(LC_ALL=C "$grep_path" -F -c -- "$pattern" "$input_file"); then
    printf '%s\n' "$count"
else
    rc=$?
    case "$rc" in
      1) printf '0\n' ;; # grep found no matching lines
      *)
        printf 'ERROR: grep failed (status=%s)\n' "$rc" >&2
        exit "$rc"
        ;;
    esac
fi
```

### 15.1. Why Is This Pattern Session-Independent?

- **No aliases:** `grep_path` is resolved via **Bash** `type -P`, then invoked using the real executable path.
- **No prompts:** missing arguments emit usage on stderr + code 64, never calling `read`.
- **No history:** inputs come from `$1` and `$2` of the current run.
- **No borrowed config from author's session:** caller supplies the input path; for full determinism, use absolute paths or a configured cwd.
- **Log/data separation:** stdout outputs a single number on success/no-match; stderr carries diagnostics.
- **Business-accurate exit codes:** grep 1 means no match; other codes are reported as errors.
- **No eval on input:** `"$pattern"` and `"$input_file"` are always passed across argument boundaries.

### 15.2. Scope and Limitations

`grep -F -c` counts **matching lines**, not total occurrences. `LC_ALL=C` selects byte-wise matching without Unicode normalization or case folding. Common GNU/BSD `grep` implementations support `-F`, `-c`, `--`, though other platforms must be checked.

`type -P` still depends on the process PATH. If PATH is untrusted, a rogue executable could be picked; when running privileged, use deployment-provisioned, write-protected paths/versions. This code does not yet bound input size, enforce timeouts, or guard against file mutation between preflight and read.

### 15.3. Running in a Restricted Environment to Verify

```bash
# Run only after creating the script and demo data file in your own workspace:
env -i PATH="/usr/bin:/bin" LC_ALL=C \
    /usr/bin/env bash ./count-lines.sh "./demo data.txt" "READY"
```

`env -i` creates a sparse environment for one invocation. Paths `/usr/bin/env`, Bash, and grep are common Unix examples and not guaranteed on every host. If a tool needs `HOME`, `TMPDIR`, certificate stores, or other configs, too few variables can break it; add **deliberately approved** variables as needed.

Never treat `env -i` as a security sandbox, and never run untrusted scripts just because the environment is empty. The script still runs with the process's identity.

## 16. PowerShell Pattern: Running Without Profile or History

**Similar task:** accept a path and literal pattern, read a UTF-8 file line by line, and print the count of matching lines. This is a PowerShell script requiring no profile aliases/functions.

File `Count-Lines.ps1`:

```powershell
param(
    [string]$InputFile,
    [string]$Pattern
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

# Do not use Mandatory for batch examples: an interactive host could prompt
# for missing values. Check explicitly and fail with an exit code.
if (-not $PSBoundParameters.ContainsKey('InputFile') -or
    [string]::IsNullOrEmpty($InputFile) -or
    -not $PSBoundParameters.ContainsKey('Pattern')) {
    [Console]::Error.WriteLine(
        'Usage: Count-Lines.ps1 -InputFile PATH -Pattern TEXT'
    )
    exit 64
}

try {
    if (-not (Test-Path -LiteralPath $InputFile -PathType Leaf)) {
        [Console]::Error.WriteLine('ERROR: input file is unavailable')
        exit 66
    }

    $count = 0
    Get-Content -LiteralPath $InputFile -Encoding UTF8 -ErrorAction Stop |
        ForEach-Object {
            if ($_.Contains($Pattern)) {
                $count++
            }
        }

    [Console]::Out.WriteLine($count)
    exit 0
}
catch {
    [Console]::Error.WriteLine('ERROR: unable to process the input')
    exit 70
}
```

### 16.1. Invoking From a Runner With Explicit Flags

```powershell
# Once the script and demo file exist, invoke with PowerShell 7+:
# pwsh -NoLogo -NoProfile -NonInteractive -File ./Count-Lines.ps1 `
#     -InputFile './demo data.txt' -Pattern 'READY'
```

If only Windows PowerShell 5.1 is installed, the executable is typically `powershell.exe` instead of `pwsh`. `-NoProfile` skips personal profiles; `-NonInteractive` prevents prompts; `-File` runs code from the managed file. Executable names must be configured per target runtime.

### 16.2. Limitations and Differences From the Bash Example

- `Get-Content -Encoding UTF8` reads text as UTF-8; files in other encodings can be misdecoded.
- `.Contains($Pattern)` on .NET strings is a case-sensitive substring search, not identical to `grep` across all locales/Unicode normalizations.
- The sample permits `-Pattern ''` if passed explicitly (empty string matches every line); if business logic forbids it, validate `Pattern.Length -gt 0`.
- For huge files, the pipeline adds overhead; production code needs stream readers and resource limits.
- `Test-Path` is only a preflight and does not prevent races; `Get-Content` can still fail.
- `[Console]::Out.WriteLine` and `[Console]::Error.WriteLine` keep the numeric result and diagnostics separate. If the script must emit PowerShell objects, design a different contract.
- Detailed errors should go to access-restricted logs; never emit sensitive exceptions to stdout.

### 16.3. Calling Native Executables From PowerShell

When replacing `Get-Content` with a native `.exe`, check `$LASTEXITCODE` immediately after the call and classify per tool contract. PowerShell's `$?` and `try/catch` follow different semantics from native process numeric exit codes, especially between Windows PowerShell 5.1 and PowerShell 7+.

## 17. CMD Pattern: Batch Independent of DOSKEY Macros and History

CMD batch differs from Bash and PowerShell: it uses `%NAME%` variable syntax, parse-time expansion rules, and DOSKEY macros are not used as aliases inside batch files.

Example `verify-git.cmd` simply checks for Git and prints its version when found on launcher-provisioned PATH:

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

where.exe git.exe >nul 2>&1
set "rc=%ERRORLEVEL%"

if not "%rc%"=="0" (
    1>&2 echo ERROR: git.exe is not available on PATH
    endlocal & exit /b 69
)

git.exe --version
set "rc=%ERRORLEVEL%"

if not "%rc%"=="0" (
    1>&2 echo ERROR: git.exe returned an error
)
endlocal & exit /b %rc%
```

**Why this pattern needs no prior console session:**

- `git.exe` is the actual executable to locate, not a `doskey git=...` macro.
- Reads no `doskey /history`, uses no `PROMPT`, asks no input.
- `where.exe` checks dependencies and fails cleanly if missing.
- `git.exe`'s exit code is saved on the very next line and returned to the caller.
- `setlocal` scopes variable changes inside the batch file; it **does not** isolate permissions or filesystem side effects.

**Limitations:** both `where.exe` and `git.exe` must exist/resolve properly in the environment. `where.exe` may be absent or off PATH in restricted images. An untrusted PATH can resolve to a spoofed executable, so in sensitive environments use provisioned, protected full paths; this example proves independence from DOSKEY, **not** that any discovered executable is safe.

### 17.1. Running Batch in a Fresh CMD Instance

```bat
cmd /d /c "C:\Jobs\verify-git.cmd"
```

Path is illustrative; the file runs only if actually created there. `/d` disables CMD AutoRun for the invocation, `/c` runs and exits. Launching a batch file from another CMD session does not guarantee the operator's DOSKEY macros exist.

### 17.2. CMD Escaping Remains a Separate Concern

Do not assemble commands from user-provided filenames and pass them to `cmd /c` just because the sample worked on simple names. Characters `&`, `|`, `>`, `<`, `%`, `!`, and quotes can alter parser behavior. Batch scripts accepting untrusted paths need strict policy/testing; when possible, invoke native executables directly or use APIs taking literal paths.

## 18. Running in cron, systemd, CI, and Task Scheduler

A script independent of interactive sessions **is not automatically portable across all schedulers**. Each scheduler has its own cwd, identity, environment, stdio wiring, and failure reporting. You must verify the **launcher** layer too.

### 18.1. Cron: Minimal Environment, No Waiting on History

```text
# Crontab example for a Unix host with matching paths/tools:
SHELL=/bin/sh
PATH=/usr/bin:/bin
15 2 * * * /usr/bin/env bash /srv/jobs/count-lines.sh /srv/data/events.txt READY
```

Meaning: in standard crontab syntax, the job runs at minute 15 of hour 2 daily per cron's timezone/config. This is **not** meant to be pasted directly if the host has different timezone, permissions, or paths; `cron` does not guarantee Bash, the script path, or input existence.

Do not expect the user's `~/.bashrc` to load; `SHELL=/bin/sh` selects the shell processing cron's command line, while `/usr/bin/env bash` **explicitly invokes Bash** for the script. If a fixed tool version is needed, specify the exact Bash path/installation rather than relying on `env` with an uncertain PATH.

**Observing errors:** configure cron mail/log collectors operationally; never rely on prompts or command history to tell whether the job ran. When redirecting logs to files, provision the log directory with proper permissions and rotation.

### 18.2. systemd Service: Declare Identity, cwd, Environment, and Executable

```ini
# Example unit configuration on a compatible Linux system.
[Unit]
Description=Count matching lines in a report

[Service]
Type=oneshot
User=report-worker
WorkingDirectory=/srv/app
Environment=PATH=/usr/bin:/bin
ExecStart=/usr/bin/bash /srv/app/jobs/count-lines.sh /srv/data/events.txt READY
StandardOutput=journal
StandardError=journal
```

This sample unit assumes the `report-worker` account, Bash path, script, and input were provisioned by administrators. `ExecStart` configures process invocation in systemd syntax, **not an interactive Bash command line**; do not assume shell operators `|`/`>` work as inside a script.

In real services, privileges can be further restricted via systemd sandbox settings as an admin-approved configuration step. Exit codes and service manager logs—not prompts—prove execution. A `Type=oneshot` unit does not run periodically without a matching timer/trigger.

### 18.3. CI: Specify Shell and Dependencies Explicitly

Example CI job structure supporting explicit shell selection:

```yaml
steps:
  - name: Count READY lines
    shell: bash
    run: |
      bash ./jobs/count-lines.sh ./data/events.txt READY
```

Syntax is workflow-style illustration and must be adapted to your CI provider. **Do not** assume the runner already has Bash, grep, or the input file. Pipelines should include checkout/toolchain setup, declared environment/working directory, secret controls, and return-code checks.

### 18.4. Windows Task Scheduler: No User PowerShell Profile

A Task Scheduler task may be configured as:

```text
Program/script:  pwsh.exe
Arguments:       -NoProfile -NonInteractive -File "C:\Jobs\Count-Lines.ps1" -InputFile "C:\Data\events.txt" -Pattern "READY"
Start in:        C:\Jobs
Principal:       provisioned service account
```

This notation represents **configuration fields**, not a terminal command. The task needs permissions to read the script/input and write logs; `pwsh.exe` must exist on the host or be replaced by a verified PowerShell executable. `Start in` is separate from the script path: if omitted, relative paths may resolve against a different cwd.

Task Scheduler tracks run state and result codes yet does not prove business success; scripts need clear exit codes and logging/post-checks. "Run with highest privileges" is not a safe default.

### 18.5. Comparison Table of Baseline Conditions

| Launcher | Default Shell | Personal Profile/History/Alias | Must Be Explicitly Configured |
|---|---|---|---|
| Interactive terminal Bash | User-selected shell | May exist | Do not use as baseline for automation |
| Cron | Shell per config/implementation | Not present by default | PATH, SHELL, cwd, env, logs, timezone |
| systemd service | Direct executable per `ExecStart` (unless shell invoked) | Not present by default | User, WorkingDirectory, Environment, exit policy |
| CI runner | Per job/provider configuration | Not guaranteed | Image/tool versions, shell, cwd, env/secrets |
| Windows Task Scheduler | Process specified by action | Not present by default | Program, Arguments, Start in, principal, logging |
| App via process API | No shell if direct invocation | No aliases/history inherited | Executable, argv, cwd/env, streams/timeout |

## 19. Security: Prompts, Profiles, and History Can Also Become Attack Surfaces

Depending on session state does not merely hurt reproducibility; it can also escalate privileges for unauthorized actors when automation runs under a service account or administrator.

### 19.1. Profiles Are Executable Code

Suppose a scheduled task runs a high-privilege script that starts with `source ~/.bashrc` from another user's home directory. If that user can edit `.bashrc`, they can alter code or PATH executed inside the privileged context.

**Right policy:** executables/scripts/modules run by elevated identities must live in protected locations, and personal profiles must never be dependencies of privileged workflows. In Bash, also review `BASH_ENV` and exported functions; in PowerShell, review profiles, module paths, and commands shadowed by functions/aliases.

### 19.2. Aliases Can Alter Command Meaning

Suppose an interactive session defines:

```bash
# Command-shadowing illustration only, do not run in jobs:
alias rm='rm -i'
```

A user typing `rm` is accustomed to confirmation prompts and relies on `-i` protection. In a non-interactive script, Bash does not expand aliases by default, so `rm` runs **without `-i`**. A script deleting files while expecting "my alias will ask first" will delete without prompting.

Automation must encode **required behavior** directly in code/flags and code review, never relying on accidental aliases. In cleanup tasks, enforce fixed target scopes, path validation, no-overwrite/delete policies, and dry-runs where appropriate.

### 19.3. Functions/Cmdlets Shadowed in PowerShell

A same-named function/alias can be picked by PowerShell according to command precedence. Therefore, administrative scripts must not load arbitrary profiles and call bare short names unchecked.

```powershell
Get-Command -Name Get-ChildItem -All |
    Select-Object Name, CommandType, Source
```

This read-only check identifies **command candidates**. Module-qualified cmdlets and `-NoProfile` reduce shadowing risk, though scripts must still control module load paths and dependency integrity.

### 19.4. History Leaks Secrets Yet Fails to Prove What a Task Did

Never automatically harvest `~/.bash_history`, PSReadLine history, or DOSKEY history for logging. That data can include PII, hostnames, paths, secrets, and still be incomplete. A real audit trail must be written by **the application or orchestrator** at execution time, not scraped from what someone may have typed.

### 19.5. Using `eval` or `Invoke-Expression` to Replay History Is Dangerous

```text
# Anti-pattern:
last_command = read_last_line_from_history()
execute_as_admin(last_command)
```

History can contain arbitrary code, truncated commands, quoting/escaping from a different shell, and secrets. Never replay that text under a privileged principal. If "replay" is needed, store **operation + typed parameters + versioned command implementation** in a managed job system.

### 19.6. User-Defined Aliases/Helpers Are Not Security Controls

Aliases like `safe-rm`, `deploy`, or `kubectl-prod` may only be personal wrappers; they are unreviewed, unpinned, and can target different environments across sessions. When an organization needs standardized behavior, package it as a **version-controlled executable, CLI, or script**, test with the automation identity, and enforce explicit permissions.

## 20. What If You Genuinely Must Interact With a Terminal?

Some legacy tools expose only an interactive CLI; they print prompts and wait for answers. Even then, **prompts do not become a stable API**. Prefer solutions in this order:

1. Look for official **APIs, batch modes, or non-interactive flags** on the tool.
2. If the tool reads stdin, use a documented input protocol/format and check exit status.
3. If terminal interaction is unavoidable, use dedicated **PTY/terminal automation**, pinning versions, enforcing timeouts, and classifying known states.
4. Never infer success from prompt symbols alone; verify outcomes or **operation-specific markers**.
5. Never automatically feed passwords into a prompt that could be spoofed by untrusted output.

### 20.1. SSH Does Not Always Need a Fake Terminal

In non-interactive SSH workflows, you can usually pass a remote command with non-interactive authentication, for example:

```sh
# Illustration only; hostname and access must be properly configured.
# ssh -o BatchMode=yes -T trusted-host.example 'hostname'
```

`-T` disables pseudo-terminal allocation; `BatchMode=yes` disables password/passphrase prompts in supporting SSH contexts. Remote shell settings, startup files, and target programs can still affect behavior; SSH host keys must be verified per policy. **Never** weaken host verification just to suppress prompts.

### 20.2. Containers: `-i` and `-t` Are Not Interchangeable

In container CLIs, one option typically keeps stdin open, while the other requests TTY allocation. Running a container with a PTY changes line buffering, ANSI colors, and stream formatting. In CI without a TTY, commands requiring an interactive TTY can fail.

Do not pass `-it` out of habit when a task only runs a batch command and collects stdout/stderr. Determine **stdin policy** and **TTY requirements** from the application contract.

### 20.3. An "Expected Prompt" Does Not Prove Readiness

For a daemon/web service, a shell prompt has nothing to do with being **ready to serve**. Use health checks, readiness endpoints, socket handshakes, or official contract log markers. For an interactive database CLI, a prompt reappearing may mean only that the CLI awaits the next command, not that the prior transaction committed.

### 20.4. If Using an Expect-Style Tool, Keep Scope Narrow

Terminal automation (such as PTY-driving tools) requires:

- Exact program version and prompt/state transitions.
- Per-state and overall run timeouts.
- Handling input echo, ANSI/colors, and locale.
- Detecting EOF, unexpected prompts, and authentication failures.
- Minimizing credential exposure and avoiding secret logging.
- Post-verification via APIs/state rather than trusting prompts.

It is a **last resort** for legacy interactive programs; most file-processing, build, deploy, and reporting scripts should run non-interactively.

## 21. Diagnostic Runbook: "Runs in Terminal, Fails in Job"

When automation fails while manual commands succeed, follow these steps:

### Step 1 — Confirm What the Command Actually Is

In Bash:

```bash
type -a toolname
command -v toolname
```

In PowerShell:

```powershell
Get-Command -Name toolname -All |
    Select-Object Name, CommandType, Source
```

In CMD:

```bat
where.exe toolname.exe
doskey /macros
```

`toolname` is a placeholder. Check whether the command is an alias/function/builtin or external executable; **do not run** a command just because it appears in history. In CMD, DOSKEY macros apply primarily in interactive consoles and do not replace binaries in batch files.

### Step 2 — Compare Target Session and Runner Contexts

Record (per security policy):

- Shell executable **and version**.
- Interactive/non-interactive mode; TTY present vs. stdin redirected.
- Process account, groups/token/permissions.
- PATH and command resolution.
- Working directory and script directory.
- Locale/encoding, timezone, umask, and file permissions.
- **Non-secret** configuration variables needed by the job.

Do not dump entire environments or profiles into logs. If command paths differ between environments, fix **dependency resolution** instead of making the runner imitate a personal terminal.

### Step 3 — Re-Run in Real Job Mode

Example:

```sh
# Unix host example with Bash; use only with reviewed demo scripts:
env -i PATH=/usr/bin:/bin /usr/bin/env bash ./count-lines.sh \
    ./data.txt READY
```

Or from PowerShell launcher: `pwsh -NoProfile -NonInteractive -File ...`. With CMD: `cmd /d /c ...`. The closer the test environment matches the real job (identity, cwd, mounts, paths, image), the more useful the evidence.

### Step 4 — Classify the Failure Precisely

| Symptom | Cause to Inspect | Action |
|---|---|---|
| `command not found` in CI | Personal alias/function or different PATH | Call real executable and declare toolchain setup |
| Behaves differently with `-NoProfile` | Profile defined hidden dependencies | Move dependencies into reviewed scripts/configs |
| Hangs forever with no output | Prompt/TTY, unclosed stdin, deadlock | Use non-interactive flags, timeouts, drain streams |
| Relative path not found | CWD differs from terminal | Set cwd or use absolute paths |
| Date/string formatting differs | Locale/timezone/encoding | Define explicit format and locale |
| Exit 0 yet no artifact | Wrong path, masked status, missing post-check | Check files/outputs/state, capture per-step exit status |
| Job has different permissions than user | Scheduled task/service principal | Provision scoped permissions properly |
| Output contains `PS>`/ANSI lines | Interactive mode/profile printing text | Do not scrape terminal; use clean stdout protocol |
| Command exists only in old shell | Version manager/profile | Install/pin dependency for the job |
| Script misreads one line of stdin | Prompt fallback inside batch | Require argument/config, fail if missing |

### Step 5 — Record a Verifiable Conclusion

```text
Operation:
Executable and version:
Runner identity:
Shell and interactive mode:
CWD / PATH policy:
Required input/config:
stdin/stdout/stderr policy:
Exit status / timeout:
Artifact or postcondition:
Confirmed hidden dependency removed:
```

Never write merely "added `source ~/.bashrc` and it worked". The report must show **session dependencies were eliminated** and provide a self-contained, reproducible invocation.

## 22. Test Matrix Against Session Dependence

To prove a script works without relying on prompts/aliases/history, **testing once in the author's terminal is insufficient**. Run positive and negative tests in environments resembling the real runner.

| Test Case | Setup | Expected Outcome |
|---|---|---|
| Interactive terminal | Shell with aliases and history | Outcome follows code, not aliases |
| Non-interactive Bash | `bash script.sh` | Needs no `PS1` or history |
| Clean Bash environment | `env -i` with required variables | Dependencies fully declared |
| Missing aliases | No `.bashrc` loaded | Script still resolves executables/paths cleanly |
| Conflicting alias name | Alias `grep` or `ls` in parent | Script behavior unaffected by parent alias |
| Shadowing function | Session with shadowing function | Real command resolved properly |
| PowerShell `-NoProfile` | No profile aliases/functions | Script runs or clearly reports missing dependency |
| CMD `/d` | CMD AutoRun disabled | Batch independent of AutoRun |
| No DOSKEY macros | Fresh CMD process | Batch uses no `ll`-style macro |
| Empty/absent history | Fresh job account | Does not read history for inputs |
| Arbitrary CWD | Run from another directory | Uses only designated cwd/config |
| Incomplete PATH | Missing executable | Fails fast reporting missing dependency |
| Different tool version on PATH | Unwanted tool version | Version check or path pinning catches mismatch |
| Different locale/encoding | UTF-8 vs. other code page | Clear input/output formatting |
| stdin at EOF | No TTY | Never prompts or hangs indefinitely |
| Custom prompt | Customized `PS1`/PowerShell prompt | Never parses prompt from output |
| Prompt-like text in stdout | Tool prints `"> "` inside data | Never mistakes data for command completion |
| Nonzero command exit | Real tool failure | Runner receives nonzero and logs accurately |
| No-match is valid result | grep status 1 | Script maps to "0 lines" per contract |
| Heavy stderr logging | Child prints lots of diagnostics | No deadlock; bounded logs |
| Timeout/cancel | Child hangs/waits for input | Runner cancels and cleans up per policy |
| Insufficient output permissions | Worker lacks write permission | Controlled failure; no `chmod 777`/auto-sudo |
| Missing secret | CI lacks secret per policy | Fails clearly; never checks history |
| Second execution | Same input/artifact | Idempotence/overwrite policy verified |
| Two parallel jobs | Shared workspace/config | No races, no fixed temporary filenames |

### 22.1. Define Pass/Fail Criteria per Case

A good test does not merely note "the script didn't crash"; it verifies at least:

1. **Exit code** matches contract.
2. **stdout** matches schema (number, JSON, or artifact ID) with zero prompts/debug mixed in.
3. **stderr** contains diagnostics on error and zero secrets.
4. **Right files/state** read/written, independent of arbitrary cwd.
5. **Zero reliance** on aliases, profiles, history, or prior manual steps.
6. **Never hangs** when stdin is closed, non-interactive, or tool fails.

### 22.2. Writing a Non-Interactive Test on Unix

With a reviewed demo script:

```bash
env -i PATH=/usr/bin:/bin LC_ALL=C \
    /usr/bin/env bash ./count-lines.sh ./input-demo.txt READY
rc=$?
printf 'script exit status: %s\n' "$rc"
```

This only reads a demo file and uses no aliases/history. `env -i` does not ensure all dependencies are sufficient; true production testing must configure matching identity, cwd, volumes/mounts, secrets, and OS/tool versions. When a job requires Bash, test real Bash rather than substituting `sh` and assuming identical syntax.

### 22.3. Writing a No-Profile Test on PowerShell

```powershell
# In a PowerShell environment with pwsh installed and demo files ready:
# pwsh -NoProfile -NonInteractive -File ./Count-Lines.ps1 -InputFile ./input-demo.txt -Pattern READY
# $code = $LASTEXITCODE
# if ($code -ne 0) { throw "Job failed: $code" }
```

In PowerShell, checking `$LASTEXITCODE` immediately after a native process is crucial; do not run extra commands first and read a stale status. Also test Windows PowerShell 5.1 if the system supports it, as native argument passing, text encoding, and module loading differ from PowerShell 7.

### 22.4. Dry-Run, Mock Runners, and Integration Tests

**Unit tests** can mock the command runner to verify argument lists, paths, exit-code mapping, and absence of prompts. **Integration tests** must run real executables/shells to catch alias shadowing, PATH behavior, encoding, and permissions. You need both: mocks do not prove the OS parses args right; one manual terminal run does not prove error handling works.

### 22.5. Testing a Passive Scenario Often Overlooked

An operator opens a terminal and runs prep commands: `cd project`, `export VAR=...`, `alias deploy=...`, `source .env`. Afterward the script succeeds. **The critical test** is opening a brand-new process with explicit cwd/environment, skipping all manual prep steps, and running again. Everything mandatory must reside in **the invocation, deployment setup, or application-managed config files**.

## 23. Practice Exercises With Answers

### Exercise A — Is an Alias an Executable?

**Scenario:** In interactive Bash, `alias gs='git status --short'` is set. `gs` works fine, yet CI reports `gs: command not found`.

**Answer:** `gs` is only a session alias, and non-interactive Bash does not expand aliases by default. Write `git status --short` (with proper executable/version) inside the script rather than sourcing `.bashrc` to mimic a user session.

### Exercise B — Should `expand_aliases` Be Enabled in Every Script?

**Answer:** No. In Bash, `shopt -s expand_aliases` enables alias expansion in non-interactive mode, yet remains subject to **parse-time** ordering and alias sources. It ties scripts to text substitution and session configs; it is not a default automation solution. Reusable logic should be version-controlled functions/code.

### Exercise C — Does the Prompt Returning Mean Deployment Succeeded?

**Answer:** No. Shells display prompts even when a command exits nonzero. Check **exit status, logs, and post-conditions**: artifact version, service health/readiness, or API-confirmed status. Prompts are interactive UI, not business outcomes.

### Exercise D — How Do `$-` and `test -t 0` Differ?

**Answer:** In Bash, `$-` includes `i` when the shell is in interactive mode. `test -t 0` checks whether stdin is attached to a terminal. They inspect **two different properties**; having a terminal does not prove an interactive shell, and lacking a terminal does not guarantee stdin is at EOF.

### Exercise E — Why Shouldn't a Script Wait for `"$ "`?

**Answer:** Prompt text can be customized, omitted in non-interactive mode, or appear inside **stdout data**. Regexing prompts easily mis-triggers or hangs. Wait for process exit or an explicitly designed protocol marker with timeouts.

### Exercise F — Is `source ~/.bashrc` a Reliable Fix for Missing PATH?

**Answer:** No. `.bashrc` is custom code that varies by user/host, may rely on a TTY, and carries side effects. Package toolchains/versions, configure PATH/env in reviewed launchers/configs, and verify the real executable.

### Exercise G — Can `BASH_ENV` Affect Non-Interactive Bash?

**Answer:** Yes. When Bash runs non-interactively in supporting contexts, it can read a startup file specified by `BASH_ENV`. Thus "no prompt" does not guarantee "no startup code loaded". Critical runners must control **environment and startup behavior**.

### Exercise H — Does `command -v` Confirm a Real Executable?

**Answer:** Not necessarily. Depending on the shell, it can match aliases, functions, or builtins. For external programs in Bash, `type -P` finds executable paths; in PowerShell use `Get-Command -CommandType Application`. In both cases, still control PATH/ownership and versions.

### Exercise I — Can CMD DOSKEY Macros Be Used in Batch Files?

**Scenario:** A user sets `doskey ll=dir /a`, then creates `job.cmd` containing `ll`.

**Answer:** Do not expect macros to expand in batch files; DOSKEY macros serve interactive CMD consoles. Batch files must call `dir /a` or real executables rather than treating macros as APIs.

### Exercise J — Does `cmd /d` Wipe the Entire Environment?

**Answer:** No. `/d` disables CMD AutoRun for that invocation, yet does not wipe PATH, inherited environment variables, config files, or process privileges. It removes **one source of customization**, not a sandbox.

### Exercise K — Does `Get-History` Return Yesterday's PowerShell Session History?

**Answer:** Not guaranteed. `Get-History` belongs to the current PowerShell engine session's history; PSReadLine can store a separate history per config. New processes/jobs have no contract accessing past interactive commands. Pass inputs directly and write business logs.

### Exercise L — Is `where` in PowerShell Always `where.exe`?

**Answer:** Not necessarily. `where` can resolve to the `Where-Object` alias, while `where.exe` is the Windows executable. Use `Get-Command -All` to inspect command discovery and call the exact name/path.

### Exercise M — Does Running `pwsh -NoProfile -NonInteractive` Mean All Dependencies Are Met?

**Answer:** No. It skips profiles and interactive prompts per PowerShell mechanics, yet does not install executables, set PATH/cwd, grant permissions, define config variables, or fix encoding. Scripts need **dependency preflight** and input validation.

### Exercise N — Does `./data.txt` Always Point to the Same File?

**Answer:** No. Relative paths resolve against the **process working directory**, which differs across terminals, CI, cron, and Task Scheduler. Configure cwd or convert paths to validated absolute paths; never infer working directory from history.

### Exercise O — Will an Unexported Variable Reach a Child `sh -c`?

**Answer:** Normally no. In POSIX-like shells, unexported shell variables do not appear in the environment of children launched via `exec`. Use `export` for approved variables or pass `env`/arguments per contract. Aliases and history are even less suited for sharing state.

### Exercise P — Why Shouldn't `Get-ChildItem Env:` Always Be Logged?

**Answer:** Environment variables may hold tokens, internal URLs, credentials, or sensitive metadata. Dumping the whole env just to debug PATH widens secret exposure. Log only **authorized** variables, redactions, and minimal metadata.

### Exercise Q — `important-tool | tee log` Reports Success?

**Scenario:** `important-tool` fails, `tee` succeeds, and the script returns 0.

**Answer:** Shell pipeline status normally reflects only the last stage; subsequent logging commands can also overwrite status. In Bash, `pipefail` and immediate status capture prevent several traps; in critical jobs, run stages separately to preserve both producer and consumer codes. CMD and POSIX sh lack a shared `PIPESTATUS` mechanism.

### Exercise R — Missing Input File: Ask the User or Return an Error?

**Answer:** For batch/automation, **return a clear error + nonzero**, never unexpectedly calling `read`, `Read-Host`, or `set /p`. Prompts can hang or consume piped stdin data. Interactive UI can be a separate wrapper sharing core logic.

### Exercise S — Using Command History for Rollback?

**Scenario:** A deploy fails, and a script attempts to fetch the "previous command" from `.bash_history` and invert it.

**Answer:** Unsafe. History is incomplete, omits exact inputs/outputs/state, and can hold arbitrary text. Rollback requires **deployment manifests, artifact versions, state/transaction journals, and authorized operations** per policy—never re-evaluating history text.

### Exercise T — Designing a Session-Independent CI Job

**Task:** Name at least six elements a job running in a clean environment must explicitly declare.

**Answer:** (1) Shell/runtime and version; (2) executables/toolchains and PATH; (3) identity/permissions; (4) cwd and input/output paths; (5) arguments/config/secret scopes; (6) appropriate locale/encoding/timezone; (7) stdin and non-interactive policy; (8) stdout/stderr/exit codes; (9) timeouts/cancellation; (10) state/idempotency and post-conditions. Never use prompts, aliases, or history as mandatory sources for any element.

## 24. Checklist and Conclusion

### 24.1. Code Review Checklist

- [ ] Script has an explicit **shebang/interpreter** or runtime invocation.
- [ ] All **required parameters** are validated; missing inputs fail fast with usage and nonzero exit.
- [ ] No personal `alias`, DOSKEY macros, or PowerShell aliases used as dependencies.
- [ ] Required functions/modules reside inside the script or version-controlled, protected dependencies.
- [ ] Does not `source ~/.bashrc` or load PowerShell profiles just to restore an interactive environment.
- [ ] Controls `BASH_ENV`, `ENV`, startup code, and module paths where the threat model demands.
- [ ] Installs/pins **executables/versions** and resolves PATH per policy.
- [ ] Explicitly sets cwd and manages relative paths.
- [ ] Environment, locale, timezone, encoding, and new-file permissions are declared/verified.
- [ ] stdout carries schema-compliant data; stderr carries diagnostics, with no prompts in machine output.
- [ ] Does not parse `$`, `#`, `PS>`, or ANSI colors to determine job success.
- [ ] Does not rely on interactive stdin/TTY; enforces timeouts and cancellation policies.
- [ ] Never draws inputs, secrets, or past state from command history.
- [ ] Returns clear **exit status** and checks post-conditions; does not mask errors across pipelines/logging.
- [ ] Includes idempotence/rollback or business-aligned retry policies.
- [ ] Never logs full environment/history or credentials.
- [ ] Tested under non-interactive Bash, PowerShell `-NoProfile -NonInteractive`, or CMD `/d` per target platform.
- [ ] Tested **without aliases/profiles/history**, with missing PATH, and from a different cwd.
- [ ] Tested under the exact **service account/runner identity**, not solely a developer terminal.

### 24.2. Practical Mindset: From Session Conveniences to Program Contracts

| Human Shortcut | Automation Design |
|---|---|
| Type alias `gs` | Invoke `git status --short` with verified version/tool path |
| Copy command from history | Store operation/inputs in manifest or job request |
| Wait for prompt `$` | Wait for exit code or readiness API |
| `source ~/.bashrc` | Official toolchain/env setup and no-profile testing |
| `cd project` manually | Set cwd via launcher or absolute paths |
| Enter config when prompted | Pass explicit arguments/config/secret manager |
| Seeing "Done" means finished | Verify exit status and post-conditions |
| Re-run yesterday's command to roll back | Use versioned artifacts/state and controlled rollback plans |

**Conclusion:** Prompts, aliases, and session history are **great tools for humans typing interactively**, yet **unreliable foundations for automation**. Resilient jobs call managed executables and scripts, accept structured inputs, establish explicit runtime environments, never prompt unexpectedly, verify exit statuses, and store state in contract-backed systems. That keeps the exact same workflow running across Bash, PowerShell, CMD, CI, cron, systemd, and Task Scheduler without depending on the habits of whoever opened the terminal.

### Technical References

- [GNU Bash Manual — Bash Startup Files](https://www.gnu.org/software/bash/manual/html_node/Bash-Startup-Files.html).
- [GNU Bash Manual — Aliases](https://www.gnu.org/software/bash/manual/html_node/Aliases.html).
- [GNU Bash Manual — Bash History Facilities](https://www.gnu.org/software/bash/manual/html_node/Bash-History-Facilities.html).
- [GNU Bash Manual — The Set Builtin](https://www.gnu.org/software/bash/manual/html_node/The-Set-Builtin.html).
- [POSIX Shell Command Language](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/V3_chap02.html).
- [Microsoft Learn — about_Profiles](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_profiles).
- [Microsoft Learn — about_Command_Precedence](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_command_precedence).
- [Microsoft Learn — about_History](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_history).
- [Microsoft Learn — about_Pwsh](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_pwsh).
- [Microsoft Learn — Get-Command](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/get-command).
- [Microsoft Learn — Doskey](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/doskey).
- [Microsoft Learn — Cmd](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/cmd).
- [Microsoft Learn — Task Scheduler](https://learn.microsoft.com/en-us/windows/win32/taskschd/task-scheduler-start-page).
- [Linux man-pages — crontab(5)](https://man7.org/linux/man-pages/man5/crontab.5.html).
- [systemd.exec](https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html).
- [systemd.service](https://www.freedesktop.org/software/systemd/man/latest/systemd.service.html).