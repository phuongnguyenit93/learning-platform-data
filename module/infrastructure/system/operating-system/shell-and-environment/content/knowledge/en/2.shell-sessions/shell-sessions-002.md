# Identifying the Actual Shell and Version in Use

When you open Terminal, Windows Terminal, an integrated IDE terminal, or an SSH connection, you usually see a command prompt and start typing commands. However, the name of the application opening the window **is not necessarily the name of the shell** interpreting commands. To choose the right syntax, scripting approach, and troubleshooting method, you must first determine **which shell is actually running in the current session** and **the version of that exact shell**.

In the **Shell Sessions** chapter, this lesson builds an inspection workflow applicable when working with Bash, Zsh, PowerShell, and Command Prompt (CMD). It provides the foundation for accurately using paths, quoting, environment variables, I/O redirection, pipelines, and exit codes in later lessons.

## 1. Learning Outcomes

After this lesson, you will be able to:

- Distinguish **terminal**, **shell**, **operating system**, and **programs running inside the shell**.
- Identify the current session's shell using in-process evidence rather than relying on UI labels or misleading environment variables.
- Check versions of Bash, Zsh, and PowerShell; understand the limitations when asking for the "CMD version".
- Distinguish **the currently running shell** from **an installed shell or one configured as default**.
- Re-verify when working with nested shells, scripts, SSH, WSL, or containers.

## 2. What Layers Make Up a Terminal Session?

A session typically follows this chain of relationships:

```text
Terminal app / IDE integrated terminal
              │
              ▼
     Current shell process
       (bash / zsh / pwsh / cmd)
              │
              ▼
       Command or program
      (git, python, ssh, ...)
```

| Component | Role | Examples |
| --- | --- | --- |
| **Terminal** | Receives keystrokes, renders text and output | Windows Terminal, Terminal.app, VS Code terminal |
| **Shell** | Reads, parses, and executes commands and scripts | Bash, Zsh, PowerShell, CMD |
| **OS / environment** | Provides processes, files, permissions, and APIs | Linux, macOS, Windows, WSL |
| **Child program** | Work invoked by the shell | `git`, `node`, `python`, `curl` |

For example, a Windows Terminal window might run `pwsh.exe`, after which the user enters WSL to run Bash. In that case, "Windows Terminal" is still the display application, but subsequent commands are interpreted by Bash. Tab titles, icons, or prompts are only hints, not definitive proof.

**Why does accurate identification matter?** Syntax for accessing environment variables differs markedly:

```bash
# Bash or Zsh
printf '%s\n' "$PATH"
```

```powershell
# PowerShell
$env:PATH
```

```bat
REM Command Prompt (CMD)
echo %PATH%
```

Copying the wrong syntax can prevent variables from expanding, misparse paths, or break scripts.

## 3. Identifying a Running Bash Session

In **a Bash session**, run the following in order:

```bash
# Version of the Bash instance actually interpreting this command
printf 'Current Bash: %s\n' "$BASH_VERSION"

# Name the shell received when invoked
printf 'Invocation name: %s\n' "$0"

# Process name for this shell's PID (Linux/macOS with ps)
ps -p "$$" -o pid= -o comm=
```

What these three checks tell you:

1. **`$BASH_VERSION`** is a special variable provided by Bash in the running session. If it prints a version string, that is direct evidence that commands are currently being interpreted by Bash. You can use `${BASH_VERSINFO[0]}` and `${BASH_VERSINFO[1]}` when a script needs to compare major and minor versions.
2. **`$0`** indicates how the shell or script was invoked. In an interactive shell it may be `bash`, `/bin/bash`, or `-bash`; a leading `-` usually indicates a login shell. Inside a **script**, `$0` is usually the script's name or path, so it cannot always be used to identify the shell.
3. **`$$`** is the PID Bash assigns to the shell; `ps` looks up the process by PID. This is a useful cross-check when you want to see the process name. The process name does not always reflect the real binary path and may differ from how the program was invoked.

To locate the executable file of the **current Bash process** on Linux systems with `/proc`, you can run:

```bash
readlink /proc/$$/exe
```

The `/proc/$$/exe` path is Linux-specific, **does not work directly on macOS**, and may not be available in minimal containers. It is a deeper check when needed, not a mandatory step.

### Pitfalls: `$SHELL` and `bash --version`

```bash
printf 'Declared default shell: %s\n' "$SHELL"
bash --version
```

- **`$SHELL`** is normally the account's default login shell, which can still be `/bin/zsh` even if you just launched `bash` nested inside that session. This variable **does not prove** what the current shell is.
- **`bash --version`** runs or queries the version of the `bash` executable found through command resolution (typically `PATH`). If the current session is Zsh on a machine that also has Bash installed, this command will still print Bash's version. It **does not prove** you are currently inside Bash.

Therefore, if the question is "what shell is interpreting commands right now?", prioritize `$BASH_VERSION` and process information; if the question is "which Bash version is installed on the machine?", `bash --version` is the appropriate check.

## 4. When the Current Session Is Zsh or Another Unix Shell

**Zsh** provides its own version variable:

```zsh
print -r -- "Current Zsh: $ZSH_VERSION"
print -r -- "Invocation name: $0"
ps -p $$ -o comm=
```

Like Bash, `$0` is only informational. `zsh --version` returns the version of the invoked Zsh binary rather than confirming that the current session is Zsh. On many macOS machines, the account's default shell is Zsh, yet you can still open Bash inside the same Terminal application.

For minimal shells such as `sh`/`dash`, a standard version variable equivalent to `$BASH_VERSION` or `$ZSH_VERSION` does not necessarily exist. The following POSIX-compatible commands generally help inspect the process on Unix:

```sh
printf 'Shell/script invocation: %s\n' "$0"
ps -p "$$" -o comm=
```

Note: `sh` may be a link to different programs depending on the operating system. Do not infer "running Bash" just because a script is invoked with `sh` or a `sh` executable exists. If you need the exact version, verify the target binary after determining which `sh` implementation is in use.

## 5. Identifying PowerShell and Engine Version

In **PowerShell**, the preferred checks are:

```powershell
# PowerShell engine version of the current session
$PSVersionTable.PSVersion

# Edition / compatibility family: Desktop or Core
$PSVersionTable.PSEdition

# Installation directory of the active PowerShell
$PSHOME

# Process hosting this session
Get-Process -Id $PID | Select-Object ProcessName, Path
```

`$PSVersionTable` is information provided by the **current PowerShell engine**. The `PSVersion` field is the proper source when a command or module asks "which PowerShell version?". You can use a shorter form to get a version string:

```powershell
$PSVersionTable.PSVersion.ToString()
```

Distinguish the two common cases on Windows:

| PowerShell Line | Common Executable | `PSEdition` | Notes |
| --- | --- | --- | --- |
| Windows PowerShell 5.1 | `powershell.exe` | `Desktop` | Built-in legacy Windows edition |
| Modern PowerShell (6 and later, typically 7+) | `pwsh.exe` | `Core` | Available on Windows, Linux, and macOS |

`$PID` is an automatic variable holding the PID of the process hosting PowerShell. In some embedded environments, the process name may be something other than `pwsh` or `powershell`; even then, `$PSVersionTable.PSVersion` remains a reliable source for **engine version**. The `Path` property may also be unavailable when the OS restricts process access.

The following commands answer **different questions**:

```powershell
# PowerShell executables discoverable via PATH
Get-Command pwsh, powershell -ErrorAction SilentlyContinue |
    Select-Object Name, Source

# Name of the host providing the interactive session
$Host.Name
```

`Get-Command` finds executables you could launch next; `$Host.Name` describes the host (for example, ConsoleHost) and does not replace `PSVersion`. `Get-Host` also reports host details and should not be treated as more authoritative for the engine version than `$PSVersionTable`.

## 6. The Command Prompt (`cmd.exe`) Case

CMD has no shell version variable equivalent to `$PSVersionTable.PSVersion`. Once inside **Command Prompt**, you can inspect:

```bat
REM Command line used to start the current CMD process
echo %CMDCMDLINE%

REM Declared path to the default command interpreter
echo %ComSpec%

REM Windows OS version (not the CMD version)
ver
```

`%CMDCMDLINE%` is useful for inspecting a running `cmd.exe` session. `%ComSpec%` usually points to the system's default `cmd.exe`, though it is **not absolute proof** of the running process's binary. In particular, `ver` reports the **Windows version**, not an independent CMD version number.

If you need to check the version of the **`cmd.exe` file on disk**, you can open PowerShell and query its file properties, for example:

```powershell
(Get-Item $env:ComSpec).VersionInfo.FileVersion
```

That result belongs to the file declared by `ComSpec`; it does not automatically prove that it is the binary for every active CMD process.

## 7. Multiple Shell Sessions on the Same Machine

Consider this illustrative scenario:

```text
Terminal (UI)
└── zsh (initial shell)
    └── bash (ran bash command)
        └── pwsh (ran pwsh command, if installed)
```

Each time you open a nested shell, **the new shell interprets subsequent commands**. `$SHELL` and tab labels may still refer to the original session. After exiting a nested shell with `exit`, you return to the parent shell; calling `exit` in the outermost shell can close the terminal session.

To inspect the **Bash session type**, run inside Bash:

```bash
# Is it interacting directly with a user?
if [[ $- == *i* ]]; then
  printf 'Interactive session\n'
else
  printf 'Non-interactive session\n'
fi

# Was it started as a login shell?
if shopt -q login_shell; then
  printf 'Login shell\n'
else
  printf 'Non-login shell\n'
fi
```

**Interactive** and **login** are two separate properties: a shell can be interactive without being a login shell, or be a login shell when running automated commands. This distinction affects configuration loading (such as `.bashrc` and profile files), environment variables, and `PATH`; do not infer session attributes solely from the terminal window.

### Across SSH, WSL, Containers, and IDEs

- **SSH:** After logging into a remote machine, run inspection commands in the **remote session**. The Bash version on your laptop does not represent the Bash version on the server.
- **WSL:** Even though the window runs on Windows, commands inside WSL are handled by a Linux shell. `uname` can confirm the OS layer, but it does not tell you the shell version.
- **Containers:** A container may only have `sh`/`ash` installed and lack Bash or `ps`. Rely on shell-provided variables and available tools rather than assuming the container environment matches the host.
- **IDE integrated terminal:** Terminal profiles may launch PowerShell, Bash, Zsh, or CMD. If a task or script opens a subshell, re-verify inside that task.

In a script, specify the interpreter explicitly via invocation or the shebang line. For example, `#!/usr/bin/env bash` requests finding Bash via `PATH`; `#!/bin/sh` requests a `sh`-compatible shell. When a script is invoked via `sh file.sh`, the `sh` program is asked to interpret the file even if the file's shebang specifies Bash. Avoid Bash-only features when the actual executing shell is `sh`.

## 8. Quick Check Workflow Before Running Scripts

When handed an unfamiliar terminal, follow this sequence:

1. **Clarify the goal:** Do you want to know the *current* shell, the *default* shell, or an *installed* shell? Those three questions require different checks.
2. **Use variables/objects provided by the current shell:** In Bash check `$BASH_VERSION`; in Zsh check `$ZSH_VERSION`; in PowerShell check `$PSVersionTable.PSVersion`.
3. **Cross-check the process if needed:** On Unix use `ps -p "$$" -o comm=` (if `ps` is available); in PowerShell use `Get-Process -Id $PID`.
4. **Check versions in the actual execution environment:** When entering SSH, WSL, a container, or CI, repeat the check right there.
5. **Then choose syntax and run the script:** For example, `[[ ... ]]` is familiar Bash/Zsh syntax but not universal POSIX `sh` syntax; `$env:NAME` is how environment variables are accessed in PowerShell.

| Signal or Command | Most Reliable Answer For Which Question? | Do Not Infer |
| --- | --- | --- |
| `$BASH_VERSION` in Bash | Bash version currently interpreting commands | That only one Bash version is installed |
| `$ZSH_VERSION` in Zsh | Zsh version currently interpreting commands | User's default shell |
| `$PSVersionTable.PSVersion` in PowerShell | Current PowerShell engine version | Windows OS version |
| `ps -p "$$" -o comm=` on Unix | Process name associated with shell PID | Exact binary path in every environment |
| `$SHELL`, `%ComSpec%` | Declared default login shell or default command interpreter | That the current shell definitely matches it |
| `bash --version`, `zsh --version`, `pwsh --version` | Version of the executable just invoked | That the preceding session was running that shell |
| `ver`, `uname`, `$TERM` | Windows info, Unix/kernel info, or terminal type | Version of the interpreting shell |

## 9. Guided Practice

**Exercise 1 — Distinguish default vs. current.** On a Unix machine with Zsh, open Zsh and then launch Bash by running `bash`. Inside Bash, run:

```bash
printf 'default=%s\n' "$SHELL"
printf 'current=%s\n' "$BASH_VERSION"
printf 'called-as=%s\n' "$0"
```

**Question:** Why can `default` still be `/bin/zsh` while `current` reports a Bash version?

**Suggested answer:** `$SHELL` reflects the declared default shell; the child Bash session is executing commands and providing `$BASH_VERSION`. These are two different pieces of information with no contradiction.

**Exercise 2 — Choose the right version info on Windows.** Open PowerShell and run:

```powershell
$PSVersionTable.PSVersion
$PSVersionTable.PSEdition
Get-Process -Id $PID | Select-Object ProcessName
```

Then, if Windows has both `powershell.exe` and `pwsh.exe`, open **each executable in its own separate session** and compare outputs. **Suggested answer:** Windows PowerShell 5.1 normally reports `Desktop`; PowerShell 6+ normally reports `Core`. Base conclusions on the output from the session you opened, not another installed executable.

**Exercise 3 — Spot the false conclusion.** A colleague opens Terminal and runs `bash --version`, gets a version number, and concludes: "Every command I am typing is being handled by Bash." Is this conclusion valid?

**Suggested answer:** Insufficient basis. The current shell could be Zsh or PowerShell invoking a new Bash process solely to print its version. You need to check inside the session receiving commands or inspect the running process.

## 10. Common Pitfalls and Troubleshooting

| Symptom | Common Possibility | How to Check |
| --- | --- | --- |
| `$BASH_VERSION` is empty or printed literally | Not Bash, or using another shell's syntax | Identify the process; try syntax appropriate for PowerShell/Zsh/CMD |
| `$SHELL` is `/bin/zsh` yet Bash commands still run | Running a Bash shell nested inside Zsh | Inspect `$BASH_VERSION`, `$0`, and the process |
| `pwsh --version` shows a newer version while `$PSVersionTable` shows 5.1 | Current session is Windows PowerShell; `pwsh` is also installed separately | Open a `pwsh` session and inspect `$PSVersionTable` again |
| `ver` returns a version number without telling you CMD's version | `ver` is reporting Windows | Identify the CMD process; inspect the executable's properties if genuinely needed |
| `ps` or `/proc` is missing | The OS or minimal image does not support that inspection method | Use shell built-in information and available tools |

**Takeaway:** To identify the actual shell, gather evidence from **the session interpreting commands**. To check its version, use information provided by **that session's engine** whenever available. Re-check after switching sessions, connecting to another machine, or entering a new execution environment; this small habit prevents many quoting, environment variable, pipeline, and scripting errors.
