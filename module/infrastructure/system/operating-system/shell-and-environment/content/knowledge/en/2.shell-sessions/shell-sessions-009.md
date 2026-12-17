# Integrated Terminals in IDEs and Inherited Environments

In the **Shell Sessions** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module, a common question is: *Why does the same command work in an external terminal yet fail in the IDE terminal, or vice versa?* The cause may lie in the shell, working directory, environment variables, `PATH`, or how the IDE launches processes.

An IDE's Integrated Terminal lets you write code and run commands right where you are working. However, the terminal pane is only one link in a chain of processes. To use shells, paths, quoting, I/O streams, pipelines, exit codes, and scripts in a verifiable way, you need to understand which process creates the environment and which processes inherit it.

After this lesson, you will be able to:

- Distinguish the IDE terminal from the shell actually processing your commands.
- Describe how environment variables are passed from parent process to child process.
- Inspect the shell, working directory, `PATH`, and session in Bash or PowerShell.
- Explain why an integrated terminal, an external terminal, and Run/Debug actions can yield different results.
- Isolate and fix common issues when a command or tool fails inside an IDE.

## 1. What Is an Integrated Terminal in an IDE Actually?

An IDE (Integrated Development Environment) typically provides an editor, project explorer, build tools, debugger, and a terminal area. For example, VS Code, IntelliJ IDEA, and many other IDEs let you open terminals directly inside the project window.

The **terminal** is the interface receiving keystrokes and rendering output; the **shell** is the program interpreting commands; the **child program** is the application performing the work. An integrated terminal does not turn every command into an IDE-specific command: how commands are parsed still depends on the active shell and environment.

For instance, when you type `git status` into a terminal running Bash, Bash locates and launches `git`. When you type a similar command in PowerShell, PowerShell uses its own command-resolution mechanism. For many external programs, the result may look the same; yet syntax such as variable assignment, pipelines, quoting, and error handling can differ.

An IDE may offer multiple terminal profiles, such as Bash, Zsh, PowerShell, or Command Prompt. **Choosing a terminal profile decides which shell opens**, while the environment that shell receives at startup depends on the IDE, operating system, and startup configuration.

## 2. Process Chain and Environment Inheritance

Every process is normally initialized with a set of environment variables. When a process spawns a child process, the child normally receives a copy of the environment passed by the parent at launch time. The parent process or launcher may alter, add, or remove variables before creating the child.

Simplified diagram when using an integrated terminal:

```mermaid
flowchart TD
    A[IDE launcher process] --> B[IDE process]
    B --> C[Integrated terminal: shell session]
    C --> D[Invoked program: git, node, python...]
    B --> E[Build task / Run / Debug]
    E --> F[Application runtime process]
```

The arrows show typical launch relationships, not a mandatory rule for every IDE. Some IDEs use intermediate processes, virtual machines, containers, or remote connections. The key point is that **a child process's environment is determined when it starts running**; different branches may receive different variables.

Illustrative example on a typical system:

1. You launch the IDE from the OS application menu.
2. The IDE receives the environment supplied by the launcher.
3. You open the integrated terminal; the IDE creates a shell session with an initial environment matching the terminal configuration.
4. You run `node app.js`; the Node.js process normally inherits the shell's current environment.

If you change an environment variable inside the shell, commands run **after** that change will see the new value. However, that operation does not automatically update the running IDE process, other terminal windows, or programs already started earlier.

> Remember: Environment variables are not a shared data store synchronized live across all processes. Each process has its own environment; values are passed at launch and can be modified within that process's scope.

## 3. Checking the Running Shell, Current Directory, and Environment Variables

When a command fails, gather the basic facts first inside **the exact terminal experiencing the failure**. Do not infer the shell from the IDE application name alone.

| Question | Bash | PowerShell |
| --- | --- | --- |
| Which directory am I in? | `pwd` | `Get-Location` |
| What is the `PATH` value? | `printf '%s\n' "$PATH"` | `$env:PATH` |
| What is `APP_MODE`? | `printf '%s\n' "$APP_MODE"` | `$env:APP_MODE` |
| Where does `git` point? | `type -a git` | `Get-Command git -All` |
| List of environment variables? | `printenv` | `Get-ChildItem Env:` |
| What is in the directory? | `ls -la` | `Get-ChildItem -Force` |

Example of a short check sequence in Bash:

```bash
pwd
printf 'PATH=%s\n' "$PATH"
type -a git
git --version
```

And in PowerShell:

```powershell
Get-Location
$env:PATH
Get-Command git -All
git --version
```

If `git --version` succeeds, you know at least that the shell can locate and invoke a Git executable in the current environment. That result does not yet prove the IDE uses the same Git executable when running build tasks or extensions. To confirm, inspect the configuration or environment of the process actually running that task.

**Security note:** `printenv` and `Get-ChildItem Env:` can display tokens, passwords, or sensitive data placed in the environment. Inspect locally only when needed and never copy full output into public logs or bug reports.

## 4. Working Directory vs. Program Directory

The **current working directory** (CWD) is the starting point for resolving relative paths. CWD is not synonymous with where the IDE is installed, where the shell binary lives, or always the directory containing the file open in the editor.

Example in Bash:

```bash
pwd
cat ./config/app.json
```

Or in PowerShell:

```powershell
Get-Location
Get-Content .\config\app.json
```

`./config/app.json` or `.\config\app.json` is interpreted relative to the current location. If the terminal opens at the workspace root while the real config file sits in a `server` subdirectory, the command will fail to find the file even though the file exists in the project.

Many IDEs can open terminals at the workspace directory, project directory, directory of the active file, or a user-configured path. Depending on the IDE and how you open it, defaults vary. **Always check with `pwd` or `Get-Location`** before making assumptions about relative paths.

Within a single shell session, changing CWD via `cd` or `Set-Location` normally affects only that shell session and programs launched from it afterward. Switching directories in one terminal does not automatically change the CWD of another terminal or a Debug run.

## 5. How Is `PATH` Inherited?

The `PATH` environment variable is a list of directories used to search for programs when you invoke a command name without specifying its full path. On many Unix systems, `PATH` entries are separated by colons (`:`); on Windows, they are normally separated by semicolons (`;`).

For example, when you type `node`, the shell must resolve that name to an executable. If the directory containing `node` is not in the appropriate search list or the shell config does not know about it, you may see errors such as `command not found` (Bash) or `The term 'node' is not recognized` (PowerShell).

A common scenario:

- An external terminal finds `node` because its shell session read configuration adding the install directory to `PATH`.
- The IDE was launched from a menu before that configuration took effect, so the IDE process still holds the old environment.
- A new terminal created **inside the running IDE** still cannot see the desired program path if shell startup configuration does not add it.

The reverse can also happen: the IDE or terminal settings add a custom directory to `PATH`, so the program runs inside the IDE yet fails in an external terminal.

**Do not modify `PATH` by replacing the entire string without knowing its old value.** Misconfiguration can prevent the shell from finding basic system utilities. When diagnosing, check the path to the executable, how the shell session was initialized, and where `PATH` configuration actually takes effect.

## 6. Bash, PowerShell, and Shell Session Configuration Files

The shell's initial environment is only part of the picture. During startup, a shell may read configuration files and add variables, aliases, functions, or program paths.

### Bash on Linux and Compatible Unix Environments

Bash distinguishes **login** vs. **non-login**, and **interactive** vs. **non-interactive** sessions. Different session types can read different startup files:

- Interactive non-login Bash normally reads `~/.bashrc`.
- Login Bash normally reads `/etc/profile` and the first matching login config file among `~/.bash_profile`, `~/.bash_login`, or `~/.profile`.
- Non-interactive Bash follows different rules; do not assume it reads the same configuration as an interactive terminal.

Not every terminal opened from an IDE is a login shell; terminal settings and launch flags determine that. Consequently, adding a `PATH` export to a login profile file might not give an interactive non-login session the desired value unless the config files explicitly source one another.

You can check a few attributes of a Bash session:

```bash
printf 'Configured shell: %s\n' "$SHELL"
printf 'Shell process name: %s\n' "$0"
case $- in *i*) echo 'interactive';; *) echo 'non-interactive';; esac
```

`$SHELL` normally reflects the default shell configured for the account and is **not necessarily** the running shell. `$0` along with process info helps inspect the current session, though you should not rely on a single variable to determine every characteristic of the shell.

### PowerShell on Windows and Other Operating Systems

PowerShell supports **profile scripts**, typically accessed via `$PROFILE`, to configure the shell at startup. Depending on the host, session, and launch arguments such as `-NoProfile`, profiles may be loaded or skipped.

```powershell
$PROFILE
Test-Path $PROFILE
$PSVersionTable.PSVersion
```

These commands show the profile path associated with the current session, whether that profile exists, and the PowerShell version. PowerShell also distinguishes profiles by user and host; `$PROFILE` is the path to one specific profile, not a representation of all possible profile files.

If a variable is set in a profile, whether it appears in the IDE terminal depends on whether that profile is loaded in that shell session. Additionally, PowerShell 5.1 (`powershell.exe`) and PowerShell 7+ (`pwsh`) are different versions with configurations and profile paths that are not completely identical.

## 7. Changing Environment Variables in a Terminal Session

Distinguish **shell variables**, **environment variables exported to child programs**, and **persistent OS-level environment settings**.

In Bash:

```bash
APP_MODE=dev
export APP_MODE
printf 'In Bash: %s\n' "$APP_MODE"
```

`APP_MODE=dev` creates or assigns a shell variable. `export` allows that value to appear in the environment of child processes launched afterward. The short syntax `APP_MODE=dev node app.js` passes the value to that `node` invocation without keeping the assignment in the current shell.

In PowerShell:

```powershell
$env:APP_MODE = 'dev'
Write-Output "In PowerShell: $env:APP_MODE"
```

The `$env:APP_MODE` syntax operates directly on the PowerShell process's environment variables, so programs launched from that session afterward normally inherit the value. Assigning `$APP_MODE = 'dev'` creates only a regular PowerShell variable, which does not automatically become a child process environment variable.

To observe inheritance in both shells, you can use an installed Node.js executable:

```bash
# Bash
export APP_MODE=dev
node -e 'console.log(process.env.APP_MODE)'
```

```powershell
# PowerShell
$env:APP_MODE = 'dev'
node -e 'console.log(process.env.APP_MODE)'
```

In both cases, the expected output is `dev`. If `node` is not found, that is an executable resolution issue to solve before testing the variable. You can substitute Node.js with any installed program capable of reading environment variables.

When the terminal session closes, values set temporarily inside that shell normally disappear. For persistent configuration, use mechanisms appropriate to the OS, shell, or project; then verify that a new session actually receives the value.

## 8. Why Can a New Terminal Still Use an Old Environment?

Suppose you install a program and update the OS-level `PATH` **after the IDE is already open**. A new terminal opened *inside that same IDE process* may still inherit the IDE's old environment snapshot. Some IDEs proactively refresh or merge environments from a login shell; exact behavior depends on the software, version, and settings.

Distinguish the following actions:

| Action | Typical Effect |
| --- | --- |
| Open another terminal tab in the IDE | Creates a new shell session; normally receives environment from the IDE and current terminal settings |
| Close and reopen a terminal tab | Re-initializes the shell session, so temporary changes in the old session are gone |
| Edit shell profile | Can affect new shell sessions if the matching session type reads that profile |
| Modify OS-level `PATH` | Does not guarantee updating the environment of already-running IDE processes |
| Completely quit and restart the IDE | Gives the IDE a chance to pick up the new environment from its launcher, depending on OS and launch method |
| Launch the IDE from a terminal | Can pass that terminal's environment to the new IDE process, if a new process is actually created |

For the last action, note that a command launching an IDE may **reuse an existing IDE process**, in which case you cannot assume the new window's environment fully matches the calling terminal's environment.

## 9. Integrated Terminal Differs from Run/Debug and Build Tasks

The **Run**, **Debug**, or **Build Task** actions in an IDE can launch programs through their own mechanisms. Usually they allow configuring working directories, environment variables, arguments, and runners; they do not necessarily use the interactive terminal you currently have open.

For example, suppose you set in the integrated terminal:

```bash
export APP_MODE=dev
```

and then click Run in the IDE. The application is **not guaranteed** to see `APP_MODE=dev`, because the Run/Debug process may be spawned directly by the IDE or a separate task runner rather than from the shell session where you exported the variable.

Therefore, if an application receives the wrong configuration during Run/Debug:

1. Check the Run/Debug configuration for the exact target being executed, especially environment variables and CWD.
2. Check the build task configuration if the application runs through a task.
3. Compare `PATH`, relevant variables, and tool versions directly inside **the failing process**, printing non-sensitive values if needed.
4. Do not treat manual runs in the integrated terminal as proof that every IDE execution mode behaves identically.

A terminal is called *integrated* merely because it sits inside the IDE window. That does not mean every extension, debugger, or build task shares the same shell, CWD, or environment.

## 10. Example Per-Project Terminal Environment Configuration

Some IDEs allow specifying environment variables when spawning new terminals. In VS Code, the configuration example below sets `APP_MODE` for integrated terminals on Windows and Linux:

```json
{
  "terminal.integrated.env.windows": {
    "APP_MODE": "dev"
  },
  "terminal.integrated.env.linux": {
    "APP_MODE": "dev"
  }
}
```

This is an example of **VS Code settings** (in `settings.json` at the appropriate scope), not shell syntax. On macOS, the corresponding setting is `terminal.integrated.env.osx`. After editing settings, open a new terminal session to verify.

Terminal settings do not automatically govern every Run/Debug configuration or build task. If an application depends on `APP_MODE`, configure it separately for how the app is actually launched or use a project-wide configuration mechanism.

Never place passwords, API keys, or tokens into project settings committed to version control. Use an appropriate secret-management mechanism; if environment variables are needed, avoid printing secrets to logs.

## 11. Local Terminals, WSL, Containers, and Remote Environments

A terminal inside an IDE window does not necessarily run on the same operating system as the IDE UI. For example:

- **Local terminal on Windows:** shell runs in the Windows environment, typically using paths like `C:\Projects\demo` and Windows `PATH`.
- **Terminal in WSL:** shell may run in WSL's Linux environment, using paths like `/home/user/demo` and that environment's variables and tools.
- **Terminal in a container:** programs run inside the container's filesystem, toolset, and environment.
- **Terminal over SSH:** commands run on the remote host with that host session's permissions, tools, and `PATH`.

An IDE may display all these contexts with a similar UI, yet commands run in the respective target environment. When seeing "file exists yet command not found" or "program works on my machine but not in terminal", determine **where the source code and terminal are running** before editing paths.

Do not blindly apply Bash syntax to PowerShell or Windows paths to a Linux shell. Differences in directory separators, path formats, environment variables, quoting, and command resolution can introduce subtle bugs.

## 12. Diagnostic Workflow: "Works Outside IDE, Fails Inside IDE"

Suppose `node --version` succeeds in a system terminal but reports command not found when typed into the IDE's integrated terminal. Check in order to pinpoint the cause:

**Step 1 — Confirm the same execution environment.** Check whether the external terminal and IDE terminal are running on Windows, Linux, WSL, a container, or a remote host. Two terminals in different environments may not share installed tools.

**Step 2 — Confirm the shell.** The external terminal may use Bash while the IDE uses PowerShell, or two Bash sessions may differ in login/non-login mode. Inspect terminal profiles and shell startup behavior.

**Step 3 — Compare command resolution.** In Bash run `type -a node`; in PowerShell run `Get-Command node -All`. If one side misses the command, inspect `PATH`, install location, and config files that alter the environment.

**Step 4 — Compare CWD and relevant variables.** Some programs rely on relative paths, variables such as `JAVA_HOME` or `PYTHONPATH`, project env configs, or config files in the current directory. Compare only relevant variables, avoiding exposing sensitive data.

**Step 5 — Start a fresh appropriate session.** After fixing the right config, open a new integrated terminal. If the IDE still holds an old environment, quit completely and relaunch the IDE appropriately. Re-test with the original verification command.

**Step 6 — Check Run/Debug if that is where it fails.** If the command works in the integrated terminal yet fails when clicking Run, switch to comparing the Run/Debug config's environment and CWD rather than continuing to tweak the terminal.

For example, when you verify that the terminal session's `PATH` lacks the Node.js installation directory, the proper conclusion is that **the shell cannot resolve the program in the current environment**. Do not prematurely conclude that Node.js is uninstalled or that project source code is broken.

## 13. Relation to Scripts, Pipelines, I/O Streams, and Exit Codes

The integrated terminal is also used to develop and test scripts. Scripts run from a shell inside the IDE normally use the CWD and environment of the launching process, so always verify variables and paths before automating at scale.

Bash example:

```bash
node --version > tool-version.txt 2> tool-error.txt
echo "Exit code: $?"
```

`>` redirects standard output (stdout) to a file, while `2>` redirects standard error (stderr) to another file. `$?` in Bash immediately after the command reflects the exit code of the command just executed. If the IDE shell cannot find `node`, the shell may write an error message to `tool-error.txt` and return a non-zero exit code.

PowerShell example:

```powershell
node --version 1> tool-version.txt 2> tool-error.txt
Write-Output "Program exit code: $LASTEXITCODE"
```

PowerShell has its own stream model and differences in redirection, encoding, or formatting depending on version. For external programs like `node`, `$LASTEXITCODE` is where to read the program's most recent exit code; read it right after the command you want to inspect. PowerShell cmdlets have their own success/failure evaluation rules, so do not treat `$LASTEXITCODE` as an exit code applicable to every type of command.

In Bash, a normal pipeline returns the exit code of the last command unless options like `set -o pipefail` are enabled. PowerShell processes pipelines using an object model and handles errors differently from Bash. When automating inside an IDE, these differences affect whether a build task reports success or failure and how intermediate failures are detected.

## 14. Practice Exercises

**Exercise 1 — Record the terminal environment.** Open an integrated terminal and an external terminal. For each session, record the active shell, output of `pwd` or `Get-Location`, path to an installed tool (`git`, `node`, or `python`), and tool version. Explain what matches and what differs.

**Exercise 2 — Test variable inheritance.** In Bash, run `export APP_MODE=dev`; in PowerShell, run `$env:APP_MODE = 'dev'`. Use an installed program to read this variable from a child process. Open a new terminal and check whether the value still exists; explain the outcome based on variable scope.

**Exercise 3 — Change the working directory.** Create a test directory, open a terminal from a different location, and use a relative path to access a file inside that directory. Use `pwd`/`Get-Location` to explain why a path finds or fails to find the file.

**Exercise 4 — Compare Run/Debug.** If your IDE supports it, run a program that prints CWD and a non-sensitive variable in two ways: manually in the integrated terminal and via Run/Debug. Compare values; identify which process and configuration must change if results differ.

**Exercise 5 — Analyze a scenario.** A newly installed tool works in the system terminal but the IDE terminal does not recognize it. List at least three testable hypotheses and corresponding inspection commands. Outline the troubleshooting order before deciding to reinstall the tool.

When working in an IDE, always identify four facts: **which environment the terminal is connected to, which shell is running, what the current working directory is, and which environment variables are inherited**. From those four facts, you can explain most differences among manual command execution, scripting, and running applications through IDE integrations.
