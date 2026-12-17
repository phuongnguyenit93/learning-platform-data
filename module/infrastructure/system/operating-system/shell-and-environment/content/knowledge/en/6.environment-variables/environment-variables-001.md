# The Execution Environment of a Process

When running a command in a terminal, the operating system does not only need to know **which program** to run. The program also operates within an **execution environment** consisting of information such as the working directory, environment variables, arguments, data streams, and process privileges. Therefore, the same program can produce different results when run from a terminal, an IDE, a build tool, a container, or a background service.

In the **Environment Variables** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module, this lesson focuses on **the execution environment of a process**: how the environment is created and inherited, which variables reach a child process, why changes in one terminal do not automatically appear in another, and how to observe these differences in Bash and PowerShell. This is the foundation for using the shell, paths, quoting, `PATH`, pipelines, exit codes, and scripts safely and testably.

After this lesson, you will be able to:

- List the key components of an execution context and distinguish them from **environment variables**.
- Explain the parent–child process relationship and the environment-passing mechanism at launch time.
- Read, set, delete, and pass environment variables to child processes in Bash and PowerShell.
- Diagnose cases where the same tool behaves differently across terminals or between a terminal and an IDE's Run/Debug configuration.
- Practice inspecting the environment using commands and a small program while avoiding exposing sensitive data.

## 1. Processes and Execution Context

A **process** is a running instance of a program. When a shell invokes a tool such as `git`, `python`, or `node`, the operating system typically creates or launches a process to perform the work. Two runs of the same executable file can create two distinct processes, each with its own state and context.

Several pieces of information commonly affect how a process behaves:

| Component | Meaning | Example |
| --- | --- | --- |
| Executable program | The code or interpreter currently running | `/usr/bin/python3`, `C:\Python\python.exe` |
| Command-line arguments | Data or options passed when invoking the program | `--verbose`, `report.txt` |
| Working directory (CWD) | Starting point for resolving many relative paths | `/home/user/project`, `C:\Work\project` |
| **Environment variables** | Set of name–value pairs that the program can read | `APP_MODE=dev`, `PATH=...` |
| Input, output, and error streams | Where the program reads/writes data | stdin, stdout, stderr |
| Identity and privileges | Account, access rights, or security context managed by the OS | User account, file read permissions |
| Execution state | Exit code, running or stopped state | Exit code `0` or non-`0` |

**Not all of the components above are environment variables.** For instance, changing the CWD with `cd` or `Set-Location` is not equivalent to modifying the `PATH` variable. Similarly, passing the `--verbose` argument to a program is different from setting `APP_MODE=dev`. On some systems, the `PWD` variable may reflect the current path, but a variable's value is not the sole mechanism that determines a process's CWD.

## 2. What Is an Environment Variable?

An environment variable is typically a **name → value** pair residing in a process's environment. Programs can read these variables to obtain configuration and information about where they are running.

Example:

```text
APP_MODE=development
LOG_LEVEL=info
PORT=8080
PATH=/usr/local/bin:/usr/bin:/bin
```

Some common variables:

| Variable | Common role | Notes |
| --- | --- | --- |
| `PATH` | List of directories searched for executables by name | Separator differs between Windows and Unix |
| `HOME` | User home directory in many Unix environments | Not required by every program |
| `USERPROFILE` | Common user profile path on Windows | Does not necessarily mean the same as `HOME` in every shell |
| `LANG`, `LC_*` | Hints for locale, language, and display rules on many Unix systems | Effect depends on libraries and applications |
| `TEMP`, `TMP`, `TMPDIR` | Hints for temporary data storage location | Variable name used depends on OS and application |
| `APP_MODE`, `LOG_LEVEL` | Project-defined variables | Only have an effect when the program is written to read them |

Environment variables typically represent values as **strings**. If an application wants to use `PORT=8080` as an integer, the application itself must parse and validate it. Variable names also follow platform-specific rules; on Unix systems, names are typically case-sensitive, whereas Windows environments normally treat variable names as case-insensitive.

**Environment variables have no magical effect on their own.** Setting `APP_MODE=production` only changes behavior if the application or a library contains logic to read and interpret that variable.

## 3. Every Process Has Its Own Environment

Think of the running shell as the **parent** process. When the shell launches a program, the **child** process typically receives an environment provided by the parent process at launch time. The parent process or the process-creation tool can add, override, or remove variables when creating the child.

```mermaid
flowchart TD
    A[Operating system or launcher] --> B[Terminal / IDE / service]
    B --> C[Shell session: APP_MODE=dev]
    C --> D[Program A: receives APP_MODE=dev]
    C --> E[Program B: may receive a different value]
    B --> F[Run / Debug: has its own environment]
```

The diagram illustrates common launch relationships; not every IDE is required to organize processes identically. The key point is: **a child process's environment is determined when the child process starts**.

Several direct consequences follow:

1. If the shell sets `APP_MODE=dev` and then runs a program, the program can receive the value `dev`.
2. If the shell later changes `APP_MODE=test`, a program **already running beforehand** does not automatically receive the new value.
3. If a child process modifies its own environment variables, that modification normally **does not propagate back** up to the parent shell.
4. If you open another terminal, the new session may receive a different environment from its launcher process, shell configuration, or IDE settings.

On Unix-like systems, the program execution call can accept an array of environment strings; on Windows, the process-creation mechanism uses an appropriate environment block. In both cases, think of the environment as data **handed over at launch**, rather than a shared variable store that automatically synchronizes across all processes.

## 4. Reading the Environment in Bash

In Bash on Linux or a compatible Unix environment, common commands include:

```bash
# View specific variables
printf 'HOME=%s\n' "$HOME"
printf 'PATH=%s\n' "$PATH"

# View a value that has been exported to the environment
printenv PATH

# List the environment seen by the env command
env
```

`printenv` and `env` are typically external programs; they observe the environment passed to themselves. The `printf` command in the example above relies on Bash performing variable expansion before printing.

You should not publicly post the full output of `env` or `printenv`: the environment may contain tokens, access keys, connection strings, and private organizational data. When debugging, inspect only **the specific variable names needed** and avoid printing sensitive values.

## 5. In Bash, Shell Variables and Exported Variables Are Not the Same

A variable set in Bash does not necessarily appear in the environment of a child program. Consider this example:

```bash
DEMO_MODE=local
printf 'Shell sees: %s\n' "$DEMO_MODE"
printenv DEMO_MODE
```

In a session where `DEMO_MODE` was not previously exported, `printf` displays `local`, while `printenv DEMO_MODE` typically prints nothing and may return a non-`0` exit code.

To make a child program receive the variable:

```bash
export DEMO_MODE
printenv DEMO_MODE
```

Now `printenv` typically prints `local`. You can combine assignment and export:

```bash
export DEMO_MODE=development
```

To remove the variable from the current shell environment and subsequently launched processes:

```bash
unset DEMO_MODE
```

Unlike `unset`, assigning `DEMO_MODE=''` to an exported variable usually causes child processes to receive **a variable whose value is an empty string**. Many applications distinguish between "variable does not exist" and "variable exists but is empty."

## 6. Passing an Environment Variable for Only One Command in Bash

You can supply a temporary value for a single program invocation without altering the value retained in the shell:

```bash
export DEMO_MODE=development
DEMO_MODE=testing printenv DEMO_MODE
printf 'After command: %s\n' "$DEMO_MODE"
```

Expected output:

```text
testing
After command: development
```

For an **external program** such as `printenv`, the syntax `NAME=value command` creates the appropriate environment for that invocation. However, when using the same syntax with a shell **builtin, function, or special builtin**, scoping details and whether the assignment persists can be more subtle. When verifying process mechanics, prefer an explicit external program.

Another approach is to use the `env` tool:

```bash
env DEMO_MODE=testing printenv DEMO_MODE
```

`env` can construct a separate environment for the invoked program. When using this syntax in scripts, pay attention to the program path, value quoting, and the exit code of the execution step.

## 7. Reading and Modifying the Environment in PowerShell

In PowerShell, the `Env:` syntax is used to work with the environment variables of the current process:

```powershell
# View one value
$env:PATH

# View environment variables
Get-ChildItem Env:

# Create or change an environment variable for the current session
$env:DEMO_MODE = 'development'
Write-Output $env:DEMO_MODE

# Remove a variable from the current environment
Remove-Item Env:DEMO_MODE
```

In PowerShell, `$DEMO_MODE` and `$env:DEMO_MODE` are not the same:

```powershell
$DEMO_MODE = 'shell-variable'
$env:DEMO_MODE = 'environment-variable'

Write-Output $DEMO_MODE
Write-Output $env:DEMO_MODE
```

The first value is an ordinary PowerShell variable; the second belongs to the process environment and can normally be inherited by child programs.

You can also use the .NET API to read a variable from the current process:

```powershell
[System.Environment]::GetEnvironmentVariable('DEMO_MODE', 'Process')
```

Note: PowerShell 7.5 and later and older versions have certain differences when assigning an empty string to an environment variable. When your explicit goal is to **delete a variable**, use `Remove-Item Env:DEMO_MODE` to avoid confusion with setting an empty string.

## 8. Observing the Environment from Inside the Program Itself

Reading variables in the shell tells you what the shell sees, but to confirm which value a program receives, observe it from **inside the child process**.

If Python is available, in Bash you can run:

```bash
export DEMO_MODE=development
python3 -c 'import os; print(os.environ.get("DEMO_MODE"))'
```

In PowerShell:

```powershell
$env:DEMO_MODE = 'development'
python -c 'import os; print(os.environ.get("DEMO_MODE"))'
```

The expected output in both cases is `development`, provided Python can be found in the current session.

In Python, `os.environ` represents the environment variables of the Python process. The `get` method returns `None` when the variable does not exist, whereas for an existing empty variable it can return an empty string. Applications should define their own default rules and validate values before using them.

Do not treat `echo` or `Write-Output` printing the expected value in a shell as conclusive proof that a **Run/Debug** task received the same value; that task may have been launched from a different process than the terminal you are inspecting.

## 9. Parent and Child Process Experiment in Python

The following example clearly demonstrates that a parent process can pass a **customized** environment to a child process.

Create a file named `process_environment_demo.py`:

```python
import os
import subprocess
import sys

os.environ["DEMO_MODE"] = "parent"

child_env = os.environ.copy()
child_env["DEMO_MODE"] = "child"

subprocess.run(
    [
        sys.executable,
        "-c",
        "import os; print('child:', os.environ.get('DEMO_MODE'))",
    ],
    env=child_env,
    check=True,
)

print("parent:", os.environ["DEMO_MODE"])
```

In a terminal with Python:

```bash
python3 process_environment_demo.py
```

Or in PowerShell when the Python command is `python`:

```powershell
python .\process_environment_demo.py
```

Expected output:

```text
child: child
parent: parent
```

Explanation:

1. The parent Python process sets `DEMO_MODE=parent` in its own environment.
2. It copies the environment data into `child_env` and replaces `DEMO_MODE` in the copy.
3. `subprocess.run` launches a child Python process with `env=child_env`.
4. The child process receives `child`; the parent process keeps `parent`.

This directly demonstrates that the environment is not a shared variable area automatically synchronized across processes.

## 10. A Child Process's Environment Does Not Propagate Back to the Parent

Suppose you run a Bash script as follows:

```bash
# Contents of child.sh
export DEMO_MODE=child
printf 'In script: %s\n' "$DEMO_MODE"
```

Then run the script with a separate Bash process:

```bash
export DEMO_MODE=parent
bash ./child.sh
printf 'In parent shell: %s\n' "$DEMO_MODE"
```

Expected output:

```text
In script: child
In parent shell: parent
```

Because `bash ./child.sh` runs a child Bash process, changes inside the script do not update the parent shell's environment.

Conversely, when you **source** a script:

```bash
source ./child.sh
```

the commands in the script are executed in the current shell context; therefore, assignments can directly affect that shell session. Only source scripts that you understand and trust, because they can change variables, the working directory, and shell state.

PowerShell also has its own mechanisms, such as running scripts in the appropriate scope or dot-sourcing. You should distinguish between **PowerShell variable scope**, **process environment**, and **child processes**; they are not the same concept.

## 11. Temporary Changes vs. Persistent Configuration

You should distinguish three common scopes:

| Scope | Meaning | Typical behavior |
| --- | --- | --- |
| **Current process** | Value belongs to the running shell or application's environment | Child programs launched later can inherit it |
| **User** | Configuration saved for future application/session launches of the account | Already running processes may not pick up the change immediately |
| **Machine/system** | System-wide configuration that may apply to accounts or services | May require appropriate privileges; effect depends on how processes are launched |

In Bash, `export DEMO_MODE=dev` sets the variable only for **the currently running shell session and its children**. Closing the shell normally discards that temporary value. To set it whenever a new shell opens, configure it in an appropriate startup file, such as `~/.bashrc` for many interactive non-login Bash sessions or the corresponding login configuration. Which files are read depends on the session type and operating system.

In PowerShell, setting `$env:DEMO_MODE = 'dev'` changes the environment of the PowerShell process. It does not automatically become persistent configuration for all new terminals. A PowerShell profile can set variables when an appropriate session starts; some IDEs or invocations with `-NoProfile` may skip the profile.

Windows also provides mechanisms for configuring environment variables at the user and machine scopes. When changing these settings, **already open processes may retain the old environment**. In particular, opening a new terminal tab inside an already running IDE does not guarantee that the IDE has refreshed its environment from the operating system.

Do not add variables to multiple configuration files or change `PATH` system-wide before knowing which session reads which file. Verify the change at the exact point where the program is launched.

## 12. The Role of `PATH` in the Execution Environment

`PATH` is a particularly common environment variable: it provides a list of directories that the shell or program lookup mechanism searches when a user types a command name such as `git`, `node`, or `python`.

On Unix-like systems, entries in `PATH` are typically separated by colons (`:`). On Windows, they are typically separated by semicolons (`;`).

In Bash:

```bash
printf '%s\n' "$PATH"
type -a python3
```

In PowerShell:

```powershell
$env:PATH
Get-Command python -All
```

`type -a` in Bash and `Get-Command -All` in PowerShell may also display functions, aliases, builtins, or cmdlets; therefore, the output is not always just executable file paths.

Example of prepending a directory to `PATH` **in the current Bash session**:

```bash
export PATH="$HOME/my-tools:$PATH"
```

Similar example in PowerShell on Windows:

```powershell
$env:PATH = "C:\Tools;$env:PATH"
```

The paths above are illustrative and must actually exist. This operation only modifies `PATH` for the current session and corresponding child programs; it does not automatically update all running processes.

Placing an untrusted directory at the front of `PATH` can cause a command name matching a legitimate program to resolve to a different program. Therefore, add only trusted directories; when you need to verify which exact program runs, inspect the resolved path.

## 13. How Do Environment Variables Differ from Arguments and Configuration Files?

An application can receive configuration through multiple channels:

```bash
APP_MODE=development python3 app.py --port 8080
```

In this example:

- `APP_MODE=development` is an environment variable applied to the Python invocation in Bash.
- `app.py` is the script path passed to the interpreter.
- `--port 8080` are arguments that the script can parse.
- The application may also read its own configuration file, depending on the application itself.

There is no universal rule forcing applications to prioritize environment variables, arguments, or configuration files. **Precedence order is part of each application's contract** and must be checked in that application's documentation or source code.

A file named `.env` is also not an automatic feature of every shell or operating system. Many projects use libraries or tools to load the contents of this file into the environment before launching the program. If an application does not load `.env`, merely creating the file is not enough for its variables to appear in `os.environ` or `$env:...`.

## 14. Programs Run from IDEs, CI, Containers, and Services

The same program can have different environments depending on **which process launches it**:

| How it runs | Common environment source | What to check |
| --- | --- | --- |
| Terminal outside IDE | Terminal launcher and shell startup files | Shell, `PATH`, CWD |
| IDE integrated terminal | IDE, terminal settings, shell session | When the IDE was started, shell profile |
| Run/Debug in IDE | Run/Debug configuration and launcher process | Dedicated env, CWD, actual parameters |
| CI/CD | Job configuration, runner, prior steps, and declared variables | Whether variables are passed to the right step |
| Container | Container creation environment, image, entrypoint, and runtime config | Values inside the container rather than on the host machine |
| Background service | Service manager or startup configuration | Service account, `PATH`, CWD, service-level variables |

For example, when you run `export APP_MODE=dev` in an IDE's terminal, a program launched **from that same terminal** normally receives `APP_MODE`. However, an application launched via the IDE's Run/Debug button is not guaranteed to receive that variable, because Run/Debug may be a separate process branch.

In a container, the environment variables of a process inside the container are not automatically identical to the shell variables on the host machine. For a remote machine over SSH, tools running on the target host receive their environment according to the remote session mechanism, not the client machine's entire environment.

## 15. Environment and Security: What You Must Distinguish

Environment variables are convenient for configuration, but they are **not inherently a secure secret store**. Depending on the OS and privileges, variables or command-line strings may be readable by diagnostic tools, processes with appropriate privileges, or logging systems.

Practical guidelines:

1. Print only the variables needed when debugging; avoid dumping the entire environment into reports or logging systems.
2. Never include passwords, tokens, or API keys in publicly committed examples.
3. If secrets must be supplied to an application, use the secret-management mechanism provided by the deployment environment and restrict access permissions.
4. Do not treat the absence of a variable in a terminal as proof that the variable does not exist in another process.
5. When sharing the output of `printenv`, `Get-ChildItem Env:`, or task logs, inspect and redact sensitive values beforehand.

Additionally, an environment controlled by a user or external source can affect how a program locates tools and libraries. Variables such as `PATH` must be set from trusted sources, especially for privileged scripts.

## 16. Diagnostic Workflow When a Program Does Not Receive a Variable

Suppose an application reports that `APP_MODE` is missing even though you set the variable in your terminal. Instead of making random edits in multiple places, check layer by layer:

1. **Identify how the program is running.** Directly from a terminal, via Run/Debug, a task, a service, or a container?
2. **Identify the target shell and environment.** Bash or PowerShell? Running locally, in WSL, in a container, or on a remote host?
3. **Verify the variable in the launching process.** Use `printenv APP_MODE` in Bash or `$env:APP_MODE` in PowerShell, only for non-sensitive variables.
4. **Distinguish shell variables from exported variables.** In Bash, an assignment without `export` may not be passed to child programs.
5. **Inspect from inside the program.** Use a small diagnostic program or debug mode to see the actual environment of that exact process.
6. **Check the launch branch configuration.** If only Run/Debug fails, inspect env and CWD in the Run/Debug configuration; if CI fails, inspect the env of that specific job/step.
7. **Verify a fresh session.** If you just changed user/machine-level settings, start a new session or restart the right launcher process as appropriate, then re-test.
8. **Check the exit code and error stream.** Distinguish between program-not-found errors, missing variables, insufficient permissions, and invalid configuration values.

In Bash, you can quickly test with a dummy variable:

```bash
export DEMO_MODE=testing
python3 -c 'import os; print("DEMO_MODE:", repr(os.environ.get("DEMO_MODE")))'
```

In PowerShell:

```powershell
$env:DEMO_MODE = 'testing'
python -c 'import os; print("DEMO_MODE:", repr(os.environ.get("DEMO_MODE")))'
```

This is a direct check from inside a child program. If Python is not in `PATH`, resolve program lookup or use another available runtime first.

## 17. Hands-On Exercises

**Exercise 1 — Distinguish process attributes.** Given a running command, identify which part is the program, which is the arguments, which is the CWD, and which is an environment variable. Explain why `--verbose` does not automatically become an environment variable.

**Exercise 2 — Export in Bash.** In a Bash session where `DEMO_MODE` is not exported, run `DEMO_MODE=local`, then `printenv DEMO_MODE`. Next, run `export DEMO_MODE` and run `printenv` again. Record the output and explain it.

**Exercise 3 — Process scope in PowerShell.** Set `$env:DEMO_MODE = 'development'` and use Python or another installed program to read the variable. Then delete it with `Remove-Item Env:DEMO_MODE` and observe again.

**Exercise 4 — Parent and child.** Run `process_environment_demo.py` from Section 9. Explain why the child program prints `child` while the parent program still prints `parent`. Try changing the value in `child_env` and predict the output before running.

**Exercise 5 — One session, two environments.** Set a test variable in the IDE's integrated terminal, then open an external terminal outside the IDE. Inspect both sessions. If they differ, explain why in terms of process relationships and shell startup configuration.

**Exercise 6 — Locating programs via PATH.** Use `type -a` in Bash or `Get-Command -All` in PowerShell to determine the path of the Python or Git program that actually executes. Explain why adding a directory to `PATH` can change the result.

**Exercise 7 — Analyzing a Run/Debug scenario.** An application succeeds from the terminal after setting `APP_MODE=dev`, but reports a missing variable when clicking Run. Propose at least three diagnostic steps, explain where the variable needs to be configured for that launch method, and describe how to verify the result without printing secrets.

## 18. Key Takeaways

- **The execution environment** includes many factors; environment variables are only one part of a process's context.
- **Every process has its own environment**; a child process receives the environment provided by its launcher at creation time and does not automatically synchronize with subsequent changes.
- In **Bash**, a shell variable is not necessarily passed to child processes unless `export`ed; in **PowerShell**, use `$env:NAME` to work with the current process's environment variables.
- **A terminal's environment is not guaranteed to match that of Run/Debug, CI, containers, or services.** Always verify in the actual running process.
- `PATH` is used for locating programs; CWD is used for resolving many relative paths. They are distinct concepts.
- When diagnosing issues, **observe the actual value from inside the child program**, trace the environment source, and avoid exposing sensitive data.

Understanding a process's execution environment helps you explain subtle differences between shell sessions, write reproducible scripts, and control program launches across Bash, PowerShell, and automation systems.
