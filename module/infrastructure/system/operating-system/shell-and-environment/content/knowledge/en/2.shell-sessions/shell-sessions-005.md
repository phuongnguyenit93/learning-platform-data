# Login Sessions and Non-Login Sessions

When you open a terminal window, run `bash -c '...'`, connect to a server over SSH, or execute a script in CI, you may be running the **same Bash program** yet observe different `PATH` values, aliases, environment variables, and startup messages. A frequent reason is that **login shells** and **non-login shells** read different configuration files.

This is foundational knowledge in the **Shell Sessions** section of module `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT`. It helps you configure the command-line environment, explain "works in my terminal but fails in script/CI" errors, control how shells start up, and write automation programs with consistent outcomes.

> **Scope:** The startup file rules in this lesson are described specifically for **Bash**. Zsh, POSIX `sh`, PowerShell, and other shells have their own mechanisms; do not apply Bash's configuration table verbatim to every shell.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain **login shell** and **non-login shell**, and distinguish them from **interactive** and **non-interactive**.
- Recognize how Bash selects `/etc/profile`, `~/.bash_profile`, `~/.bash_login`, `~/.profile`, `~/.bashrc`, and the `BASH_ENV` variable.
- Identify the type of shell you are using with `$-` and `shopt -q login_shell`.
- Explain why the environment of commands launched from a terminal, SSH, cron, CI, or a service can differ.
- Place `PATH` settings, aliases, and session setup tasks in the proper files; write scripts that do not blindly depend on user dotfiles.
- Distinguish Bash's login-shell mechanism from **profiles** and `-NoProfile` in PowerShell.

## 2. What Is a Login Shell?

A **login shell** is a shell session started in **login mode**. In this mode, Bash performs login-specific initialization, including reading the corresponding profile files (unless configured to skip them).

Common examples:

- Logging into a Unix/Linux machine on a command-line console can launch the user's login shell.
- `ssh user@server`, when opening a regular interactive session, normally places the user into the account's login shell on the server; actual behavior depends on SSH and shell configuration.
- `bash --login` or `bash -l` **requests** Bash to start in login mode.
- `su - user` or `sudo -i` normally sets up a login environment and launches a shell according to that tool's mechanism.

A **non-login shell** is a shell launched **not in login mode**. By default, it does not read the profile files reserved for Bash login shells.

Examples:

- Calling `bash` inside another Bash without `-l` or `--login` normally creates a **non-login shell**.
- Calling `bash -c 'printf "hello\n"'` creates a **non-login, non-interactive** Bash in the usual case.
- Running `bash task.sh` or a script with a `#!/usr/bin/env bash` shebang normally creates a **non-login, non-interactive** Bash.
- Many terminal emulators launch Bash as an interactive non-login shell, though they can be configured to start a login shell. Do not infer the shell type merely from opening a terminal window.

### "Login" Here Does Not Mean "User Already Authenticated"

A shell can be started with `bash -l` **inside an already-logged-in terminal session**: there is no password re-prompt, yet Bash still runs in login mode. Conversely, a command executed after a user authenticates via SSH may run in a **non-login shell**.

Distinguish the following:

| Concept | Refers To | Example |
| --- | --- | --- |
| **Authentication / OS login session** | Whether the user was granted access by the system | SSH login with key/password |
| **Login shell** | Startup mode of the shell process and profile-reading rules | `bash --login` |
| **Non-login shell** | Shell not requested to start in login mode | `bash -c 'echo ok'` |

Do not use "connected over SSH", "has a terminal", or "logged-in user" as the sole criterion to identify a Bash login shell.

## 3. Two Independent Axes: Login and Interactive

Besides login/non-login, a shell also has the **interactive** or **non-interactive** attribute.

- An **interactive shell** is designed for a user to enter commands one by one, see a prompt, and use command history and interactive features. Bash normally detects interactive status when running on a terminal, or when given the `-i` flag.
- A **non-interactive shell** normally runs a script or pre-supplied command string, such as `bash script.sh` or `bash -c '...'`.

These two attributes are **independent**:

| | Interactive | Non-Interactive |
| --- | --- | --- |
| **Login** | e.g., `bash -l` from a terminal | e.g., `bash -lc 'echo hi'` |
| **Non-login** | e.g., `bash -i` from a terminal | e.g., `bash -c 'echo hi'`; `bash script.sh` |

Therefore:

- "**Login**" does not mean "**interactive**".
- "**Non-login**" does not mean "**non-interactive**".
- "**Inside a terminal**" does not automatically mean a login shell.

A common configuration mistake is thinking only in terms of "terminal = login" and "script = non-login", and placing aliases, output messages, or `PATH` edits in the wrong place.

## 4. Which Configuration Files Does Bash Actually Read?

To understand the differences, start with the default rules when Bash runs as `bash`, without options disabling startup files.

| Bash Mode | Primary Startup Files | Notes |
| --- | --- | --- |
| **Interactive login** | `/etc/profile`, then **the first existing and readable file** among `~/.bash_profile`, `~/.bash_login`, `~/.profile` | `~/.bashrc` is read only if a profile file explicitly sources it or another mechanism triggers it |
| **Interactive non-login** | `~/.bashrc` | Some distributions also have a system-wide Bash config; paths and mechanisms vary by system |
| **Non-interactive non-login** | Normally does not automatically read profiles or `~/.bashrc`; may read the file named by `BASH_ENV` | Bash has exceptions when started by a remote shell daemon; see the SSH section |
| **Non-interactive login** | `/etc/profile`, then the first valid user profile file | Can be created via `bash -lc 'command'`; does not automatically read `~/.bashrc` |

**Bash login user profile selection order**:

1. `~/.bash_profile`.
2. If the first is not readable, try `~/.bash_login`.
3. If the first two are not readable, try `~/.profile`.

Bash reads **the first** matching file, not all three concatenated by default. For example, if `~/.bash_profile` exists and is readable, Bash will **not automatically** read `~/.profile` as well. If you want `~/.profile` applied, have `~/.bash_profile` source it intentionally.

`/etc/profile` typically manages system-wide settings for login shells. On some distributions, `/etc/profile` sources scripts under `/etc/profile.d/`. That is a system convention, not a mandatory extra path in every Bash installation.

For interactive non-login Bash, `~/.bashrc` is usually where aliases, interactive helper functions, prompts, and interactive preferences are defined.

### Diagram of Bash Startup File Selection

~~~mermaid
flowchart TD
    A["Launch Bash"] --> B{"Login mode?"}
    B -->|Yes| C["Read /etc/profile and first matching user profile"]
    B -->|No| D{"Interactive?"}
    D -->|Yes| E["Read ~/.bashrc"]
    D -->|No| F{"BASH_ENV set?"}
    F -->|Yes| G["Open and read file named by BASH_ENV"]
    F -->|No| H["Normally reads no startup files"]
    C --> I["Execute command or accept interactive input"]
    E --> I
    G --> I
    H --> I
~~~

This diagram focuses on the common paths. It omits special cases such as Bash invoked as `sh`, POSIX mode, options disabling config files, or remote shell detection behavior.

### What Is `BASH_ENV`?

When Bash runs **non-interactively**, Bash can check the `BASH_ENV` environment variable, open, and execute the contents of the file it names. This mechanism is separate from automatically reading `~/.bashrc`.

Illustrative example:

~~~bash
BASH_ENV="/path/to/bash-env.sh" bash -c 'echo "hello"'
~~~

In normal contexts, if `BASH_ENV` is set, non-interactive Bash can read `/path/to/bash-env.sh` before running `echo`. The file must actually exist for its contents to take effect; Bash does not create it. When resolving the file named by `BASH_ENV`, Bash does not search `PATH` as it does for executables.

**Note:** `BASH_ENV` has a broad impact on automated scripts. If it points to uncontrolled configuration code, scripts can pick up unintended behavior. For CI and production, prefer explicit environment and dependency declarations.

## 5. Identifying the Bash Session You Are Running

Do not guess from the terminal name or OS type. Inside **the exact Bash session you want to inspect**, run:

~~~bash
# Check whether the shell is interactive.
printf 'Bash flags: %s\n' "$-"
case $- in
  *i*) printf 'interactive=yes\n' ;;
  *)   printf 'interactive=no\n' ;;
esac

# Check whether Bash is in login mode.
if shopt -q login_shell; then
  printf 'login=yes\n'
else
  printf 'login=no\n'
fi
~~~

Explanation:

- `$-` is Bash's current set of option flags; if it contains `i`, this is an **interactive shell**.
- `shopt -q login_shell` returns success if the current Bash is a **login shell**. Use it in `if` to interpret the exit status.
- `$0` sometimes begins with `-` in a login shell, but inspecting process naming is not as reliable a check as `shopt -q login_shell`.
- `tty` or `test -t 0` only tests whether a stream is attached to a terminal; they do not directly report whether Bash is a login shell.
- `SSH_CONNECTION`, if set, indicates an SSH connection context, **not** a substitute for checking login mode.

### Intentionally Creating Cases to Compare

Try from a terminal with Bash:

~~~bash
# Non-login, non-interactive Bash:
bash -c 'printf "flags=%s\n" "$-"; shopt -q login_shell && echo login || echo non-login'

# Login, non-interactive Bash:
bash -lc 'printf "flags=%s\n" "$-"; shopt -q login_shell && echo login || echo non-login'

# Start interactive non-login Bash from terminal:
bash -i

# Start interactive login Bash from terminal:
bash -l
~~~

The first two commands normally print **non-interactive** status (no `i` in `$-`). `bash -lc` prints `login`; `bash -c` prints `non-login`. For the last two commands, check `$-` and `shopt -q login_shell` **inside the new shell**, then type `exit` to return to the parent shell.

When forcing interactive mode with `-i` in an environment lacking a proper TTY, Bash may warn about job control. That is an issue of the interactive environment, not proof that Bash lacks interactive mode.

To observe **whether real config files print output**, do not blindly add `echo` statements to dotfiles on shared machines or servers. Run checks in a controlled test environment, because printing to stdout in startup files can break tools that rely on clean standard data streams.

## 6. Placing Configuration in the Right File

Where a setting goes depends on the target: **every login session**, only **interactive shells**, or **every automated task**.

| Configuration | Usually Appropriate Location | Reason |
| --- | --- | --- |
| Environment variables exported to child processes on Bash login | `~/.bash_profile` or profile read by login shell | Sets up the login session environment |
| Additional `PATH` directories for login sessions | An appropriate login profile | Child processes inherit the exported `PATH` |
| Aliases, prompts, history, completion customizations | `~/.bashrc` | Primarily serves interactive shells |
| Data required by CI/cron scripts | Job configuration, runner/service env vars, or explicit setup in script | Independent of interactive user dotfiles |
| Value for a single CLI invocation | Passed directly to the command or managed environment | Easy to scope and reproduce |

### Example `~/.bash_profile`

Below is a **sample configuration snippet**; put it into a real file only if appropriate for your system:

~~~bash
# ~/.bash_profile — read by login Bash.
# Add program directory to PATH if not already present.
case ":$PATH:" in
  *":$HOME/.local/bin:"*) ;;
  *) PATH="$HOME/.local/bin:$PATH" ;;
esac
export PATH

# Load interactive config only when this is an interactive login shell.
case $- in
  *i*)
    if [[ -r "$HOME/.bashrc" ]]; then
      . "$HOME/.bashrc"
    fi
    ;;
esac
~~~

The `case ":$PATH:"` pattern checks whether a **complete `PATH` entry** already exists, preventing duplicates every time a new shell opens. This is a Bash example; real setups may already configure `PATH` in `~/.profile` or elsewhere. Do not duplicate it if your existing profile already handles it.

If you want to share `~/.profile` contents, **explicitly** source it from `~/.bash_profile` and verify whether `~/.profile` already sources `~/.bashrc` to avoid running configuration twice.

### Example `~/.bashrc`

~~~bash
# ~/.bashrc — for interactive configuration.
case $- in
  *i*) ;;
  *) return ;;
esac

alias ll='ls -lah'
export HISTSIZE=3000

# Only set prompt for an interactive shell.
PS1='\u@\h:\w\$ '
~~~

`return` is only valid when this file is **sourced** from a configuration flow (such as `~/.bashrc`); do not copy it verbatim into a directly executed script without considering context. When non-interactive Bash happens to read `~/.bashrc` through a special mechanism, the `$-` guard skips aliases, prompts, and interactive setup.

Point to remember: **exported variables are normally inherited by child processes**. If a login shell sets `PATH` and then runs `bash -c '...'`, the child Bash can receive that `PATH` even though it is non-login. The fact that the child Bash does not read `~/.bash_profile` **does not mean** its `PATH` is erased. Conversely, a CI job started from a different parent environment can begin with a completely different `PATH`.

### Watch Out for Commands with Side Effects

Do not carelessly place the following in shared dotfiles:

- `cd` changing the working directory, which shifts relative paths for tools invoking the shell.
- Uncontrolled `echo`, `printf`, or banner output, which corrupts stdout for remote tools.
- Password prompts, `read`, or UI launchers when the session has no terminal.
- Package downloads, software installs, or background job launches on every shell startup.
- Overwriting `PATH` with a fixed value and dropping essential system directories.

These actions can turn ordinary shell startup into slow, non-reproducible behavior or break automation.

## 7. Real-World Scenario: Works in Terminal, Fails in Cron/CI

Suppose after installing a tool named `mytool` into `$HOME/.local/bin`, you run in your terminal:

~~~bash
mytool --version
~~~

and it succeeds. Yet a script run by CI or cron reports:

~~~text
mytool: command not found
~~~

**Do not jump to the conclusion that a non-login shell cannot find programs.** Check the environment inherited by the job:

1. Your current terminal may have loaded a profile file or `~/.bashrc` that added the directory containing `mytool` to `PATH`.
2. A cron/CI job may be started by the system with an independent environment, a different user, or a minimal `PATH`.
3. A script run by a non-interactive shell normally does not auto-load interactive dotfiles, so it does not extend `PATH` the way you might expect.
4. `mytool` might exist without execute permission, or run in a different working directory than assumed.

### How to Check

In **both environments being compared**, collect minimal details:

~~~bash
printf 'user=%s\n' "$(id -un)"
printf 'HOME=%s\n' "$HOME"
printf 'PWD=%s\n' "$PWD"
printf 'PATH=%s\n' "$PATH"
command -v mytool || true
~~~

Compare **user**, `HOME`, `PATH`, working directory, and program path. If a script needs a specific install directory, declare the environment explicitly:

~~~bash
#!/usr/bin/env bash
set -euo pipefail

export PATH="$HOME/.local/bin:$PATH"

if ! command -v mytool >/dev/null 2>&1; then
  printf 'mytool not found in PATH\n' >&2
  exit 127
fi

mytool --version
~~~

This example uses `$HOME` assuming the tool is truly installed under the home directory of the **account running the job**. If the application is deployed at a fixed path, invoke it by its absolute path to avoid `PATH` dependence.

Also check the interpreter: cron typically executes commands with its configured shell, which may be `/bin/sh` rather than Bash. Syntax like `[[ ... ]]`, `source`, or `set -o pipefail` does not necessarily work in `sh`. If you need Bash, specify Bash explicitly and verify the interpreter path on the target system.

## 8. Special Aspects of SSH and Remote Processes

SSH confuses many people because "SSH login" and "Bash login shell" are two different conceptual layers.

| Command / Situation | Typical Behavior | What to Verify |
| --- | --- | --- |
| `ssh user@host` | Opens an interactive remote session; usually starts a login shell | `sshd` config, account default shell, how the terminal client launches |
| `ssh user@host 'command'` | Executes a remote command non-interactively; usually non-login | Which shell parses the command string, config-reading exceptions |
| `ssh user@host 'bash -lc "command"'` | Explicitly starts a non-interactive login Bash for the inner command | Side effects in profiles unsuitable for automation |
| `scp`/`sftp` or remote automation tools | May use non-interactive channels/sessions | Do not print unexpected data from dotfiles |

Bash has **special behavior** in certain non-interactive invocations by a remote shell daemon: it may read `~/.bashrc` when detecting that connection pattern. That does not turn every SSH command into an interactive shell, nor does it guarantee every server, Bash version, or remote invocation loads `~/.bashrc` identically.

Inspect **the Bash process itself** rather than inferring from the client-side `ssh` command. If you need a consistent environment to run remote commands, declare dependencies explicitly or invoke a well-defined deployment script. `bash -lc` is useful only when you actually want login profiles; it is not a universal default fix for all `PATH` issues.

## 9. Comparing with PowerShell

PowerShell also has **profiles**, yet **it does not use Bash's `~/.bash_profile` / `~/.bashrc` rules**.

In PowerShell:

~~~powershell
# View the current user's profile path for the current host.
$PROFILE

# View the profile applying to this user across all hosts.
$PROFILE.CurrentUserAllHosts

# Check whether the current profile file exists.
Test-Path -LiteralPath $PROFILE

# Identify the running PowerShell version.
$PSVersionTable.PSVersion
~~~

PowerShell profiles have multiple scopes by **current user / all users** and **current host / all hosts**. A profile can define functions, aliases, prompts, and personal settings. Exact paths vary by OS, Windows PowerShell vs. PowerShell version, and host.

When you want to run PowerShell with minimal interference from profiles, use:

~~~powershell
pwsh -NoProfile -Command 'Get-Date'
~~~

`-NoProfile` asks **not to load PowerShell profiles** when starting that process. It does not mean "Bash non-login", nor does it strip environment variables passed down by the parent process. A non-interactive PowerShell process can still inherit `PATH` and other environment variables like any normal program.

On Unix-like operating systems, PowerShell has additional launch options (such as `-Login` on supported versions). Still, PowerShell's profile model is not identical to Bash's dotfile matrix. When switching between Bash and PowerShell, check the exact running shell and that version's documentation.

## 10. Step-by-Step Troubleshooting Workflow

When behavior differs between terminal, script, and scheduled/CI jobs, check in sequence:

1. **Identify the shell program.** `bash`, `sh`, `zsh`, or `pwsh`? If the script has a shebang, check which interpreter it names.
2. **Identify login vs. non-login.** In Bash, run `shopt -q login_shell` inside the exact process under investigation.
3. **Identify interactive vs. non-interactive.** Check for `i` in `$-`; do not infer merely from having a TTY.
4. **Identify which config files may have been read.** Follow the proper startup matrix, and check whether profiles `source` other files.
5. **Compare the environments of both processes.** Running user, `HOME`, `PATH`, working directory, and required variables.
6. **Verify executable and arguments.** `command -v` only solves finding the program; permission errors, quoting, or CLI flags can still fail.
7. **Fix at the right layer.** Put aliases/prompts in interactive config; declare CI/script dependencies in the job or script; put login session setup in the proper profile.

Do not use `source ~/.bashrc` as a "universal fix" for every script: that file often contains terminal-specific logic and may rely on commands or variables that exist only in interactive mode.

### Symptom Comparison Table

| Symptom | Possible Cause | Where to Check |
| --- | --- | --- |
| Alias works in terminal but missing in script | Alias lives in interactive `~/.bashrc` | Use explicit commands, functions, or scripts for automation |
| `PATH` differs in cron | Cron uses a different environment and shell than terminal | Print `PATH` inside the job itself; configure `PATH` in the job |
| `bash -lc` prints a banner and breaks a command parser | Login profile prints to stdout | Separate interactive output; avoid printing in profiles used by automation |
| SSH command fails while interactive login works | Remote shell and config loading differ | Check shell type on the remote host; declare environment explicitly |
| `pwsh -NoProfile` lacks familiar aliases | Aliases were defined in the PowerShell profile | Keep deployment commands independent of aliases |
| Opening repeated terminals keeps lengthening `PATH` | Dotfile unconditionally prepends the same directory to `PATH` | Guard against duplicates; check profile sourcing chain |

## 11. Practice Exercises

### Exercise 1 — Classify Four Bash Sessions

Suppose you execute the commands below from a terminal running Bash. Classify each as login/non-login and interactive/non-interactive:

~~~bash
bash -c 'echo hello'
bash -lc 'echo hello'
bash -i
bash -l
~~~

**Reference answers:**

- `bash -c`: **non-login, non-interactive** (assuming no overriding flags).
- `bash -lc`: **login, non-interactive**.
- `bash -i`: **non-login, interactive**.
- `bash -l` from an appropriate terminal: **login, interactive**.

### Exercise 2 — Which File Is Read?

A user has both `~/.bash_profile` and `~/.profile`, and `~/.bash_profile` does **not** source any other file. When running `bash -l`, does Bash automatically read both files? When running `bash -i`, does Bash automatically read `~/.bash_profile`?

**Answer:** Normal login Bash reads only **the first** valid file among the three user profiles, so it does not automatically read `~/.profile` once it has read `~/.bash_profile`. Interactive non-login Bash reads `~/.bashrc` by default, and does not automatically read `~/.bash_profile`.

### Exercise 3 — Why Can `PATH` Match Across Different Shell Modes?

You run `bash -c 'echo "$PATH"'` from a login Bash that already ran `export PATH`. Why can the child Bash's `PATH` match the parent shell even though the child Bash did not read `~/.bash_profile`?

**Answer:** **Environment variable inheritance** from the parent process. Reading startup config files and inheriting the environment are **two separate mechanisms**. Contrast this with an independently launched job, such as CI or cron, to see that a different parent environment can produce a different value.

### Exercise 4 — Choose Where to Put Configuration

Pick the appropriate place for each:

- Want an `ll` alias shortcut for interactive Bash terminals.
- Want to ensure the `mytool` binary can run in a CI job.
- Want to configure the environment for login Bash and its child processes.

**Answer:** Aliases typically go in `~/.bashrc`; CI environment setup is declared in the CI job or deployment script; environment setup for login Bash goes in an appropriate login profile with `export` for variables needed by child processes.

## 12. Key Takeaways

**Login/non-login** describes **the startup mode** and which **profiles** Bash reads. **Interactive/non-interactive** describes **how the shell receives and handles interaction**. They are two independent axes forming four session types. Which environment variables a program sees also depends on **the environment inherited from the parent process**, the user, `PATH`, and how the job is launched.

When writing automation scripts, specify the interpreter explicitly, define input environments, check exit codes, and avoid depending on aliases or interactive commands in dotfiles. When diagnosing differences between Bash and PowerShell, apply the configuration mechanisms of the **exact shell** running rather than mechanically transferring another shell's rules.
