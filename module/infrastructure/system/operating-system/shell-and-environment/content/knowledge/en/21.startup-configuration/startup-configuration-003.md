# Roles of profile, bash_profile, bash_login, and bashrc

You add a directory to `PATH`, open a terminal, and run a tool successfully. Yet when running the same command in CI, over SSH, in a `#!/usr/bin/env bash` script, or via `bash -c`, the shell reports **`command not found`**. Another scenario: aliases and prompt colors work in a new terminal but are missing in a login shell; or configuration runs **twice**, making `PATH` longer each time a session opens.

The cause usually does not lie in the executable, but in **the rules Bash uses to read startup files**. The names `~/.profile`, `~/.bash_profile`, `~/.bash_login`, and `~/.bashrc` look very similar, yet **they do not share the same conditions for being read**. Bash is also influenced by `/etc/profile`, the `BASH_ENV` variable, how the shell is launched, whether the shell is invoked as `sh`, and special rules in remote environments.

This lesson belongs to the **Startup Configuration** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module. Learners will identify the right configuration file by session type, understand the **precedence order** of profiles, place environment variables, aliases, functions, and interactive settings in the proper places, avoid `PATH` conflicts and accidental sourcing of code, and safely diagnose differences among Bash, PowerShell, and CMD.

## 1. First Questions: Which Shell, Login or Not, Interactive or Not?

Bash selects startup files according to **shell invocation mode**, not simply by whether you are "using a terminal" or "logged into a machine."

There are three foundational questions:

1. **Is the running program actually Bash?** The `bash` command differs from `sh`, PowerShell, `zsh`, and CMD. A script's shebang also matters greatly.
2. **Is that Bash instance a login shell?** *Login* is a shell state, usually tied to how login occurs or options like `--login`/`-l`; it **does not mean** you are logged into the operating system.
3. **Is that Bash instance interactive?** *Interactive* normally has a prompt, command-line editing, and job control; it differs from a shell running a script or `-c` without `-i`.

The two properties—login and interactive—are **conceptually independent**:

| Bash Type | Typical Example | What users usually expect |
| --- | --- | --- |
| Interactive login | A terminal session configured to open a login shell; `bash -l` with a TTY. | Login session setup and working environment. |
| Interactive non-login | `bash` invoked from an active Bash terminal; many Linux terminals are configured this way. | Aliases, prompt, completion, interactive functions. |
| Non-interactive non-login | `bash ./build.sh`, `bash -c '...'`. | Controlled script execution, no prompt needed. |
| Non-interactive login | `bash -lc '...'` or `bash --login -c '...'`. | Even without a prompt, Bash still processes **login** files per rules. |

**Do not guess the shell type solely from the UI.** VS Code, WSL, SSH, Docker, CI runners, macOS/Linux terminals, and user configs can launch shells in different modes.

### 1.1. Inspecting the Current Bash Yourself

In **Bash**:

```bash
printf 'Bash version: %s\n' "$BASH_VERSION"
printf 'Shell flags: %s\n' "$-"

case $- in
  *i*) printf 'Interactive: yes\n' ;;
  *)   printf 'Interactive: no\n' ;;
esac

if shopt -q login_shell; then
  printf 'Login shell: yes\n'
else
  printf 'Login shell: no\n'
fi
```

- `$BASH_VERSION`: confirms the Bash version in the current environment.
- `$-`: contains shell mode flags; the letter `i` indicates interactive Bash.
- `shopt -q login_shell`: checks login shell status **without** parsing the prompt.
- The exit status of `shopt -q` is handled by `if`; non-zero when the option is off is a normal result.

`$SHELL` typically reflects the **configured login shell for the account** and may be inherited from the environment; it **is not guaranteed** to reflect the currently running executable. `$0` also has its own rules when scripts, sourcing, or `bash -c` are invoked; use the status checks above when targeting the current Bash.

## 2. Decision Table: Which File Does Bash Read?

This is the lesson's most important table. It describes **Bash invoked under the name `bash`** on Unix-like systems, excluding distribution customizations and special rules covered later.

| Case | Files Bash usually searches for and executes | Common point of confusion |
| --- | --- | --- |
| **Login shell**, interactive or with `--login` | `/etc/profile` (if readable), then **the first readable file** among `~/.bash_profile` → `~/.bash_login` → `~/.profile`. | The three files in home **are not all run sequentially by Bash**. |
| **Interactive non-login** | `~/.bashrc` if readable; may have additional system configuration integrated by the platform. | Does not automatically read `~/.bash_profile` just because the shell has a prompt. |
| **Ordinary non-interactive non-login** | If `BASH_ENV` has a value, Bash can open the pointed-to file after variable expansion per Bash rules. | Does not automatically read `~/.bashrc` or `~/.profile` for every script. |
| **Bash invoked as `sh`** | Uses `sh`/POSIX compatibility rules, with differences for login and `ENV`. | Do not assume Bash started under the name `sh` still uses `.bashrc` like ordinary Bash. |

For a login shell, **`~/.bashrc` is not in the chain of three home files Bash selects automatically**. If a user wants it applied to login Bash as well, the chosen login file must **explicitly source** it, or another distribution mechanism must be configured separately.

```mermaid
flowchart TD
    A["Launch Bash as bash"] --> B{"Login shell?"}
    B -->|"Yes"| C["Read /etc/profile if applicable"]
    C --> D["Select first readable home file"]
    D --> E["~/.bash_profile"]
    E -->|"Missing/unreadable"| F["~/.bash_login"]
    F -->|"Missing/unreadable"| G["~/.profile"]
    B -->|"No"| H{"Interactive?"}
    H -->|"Yes"| I["~/.bashrc"]
    H -->|"No"| J["BASH_ENV if set"]
    E --> K["Other files only when explicitly sourced"]
    F --> K
    G --> K
```

This diagram is a **foundational decision model**; the login branch picks *one first home file* (not running all three), and does not depict all remote exceptions, POSIX mode, or operating system policies.

### 2.1. Meaning of "First Readable File"

If home has all three files:

```text
~/.bash_profile
~/.bash_login
~/.profile
```

Login Bash chooses **`~/.bash_profile`** if it exists and is readable. In that case, by automatic rules, Bash **stops looking** for `~/.bash_login` and `~/.profile`. This holds even if `.bash_profile` contains only comments or is empty.

If `.bash_profile` does not exist/is unreadable, Bash checks `.bash_login` next; only if that file is also unavailable does it proceed to `.profile`.

**The order is precedence, not an execution chain of all three.** If `.bash_profile` explicitly loads `.profile`, `.profile` runs because of user-written code, **not** because Bash automatically continues after picking `.bash_profile`.

### 2.2. System Configuration and User Configuration

`/etc/profile` is commonly used for system-wide login settings. It may source files such as `/etc/profile.d/*.sh`, yet **that is a decision of `/etc/profile`'s contents and the distribution**, not a universal rule that Bash always scans `profile.d`.

Similarly, some Linux systems have `/etc/bash.bashrc` or `/etc/bashrc`. Which files are loaded and when depends on the Bash build, distribution, installed packages, and whether other files explicitly source them.

Do not edit files under `/etc` without administrative need and permission to change system-wide configuration. For personal configuration, work with files in **your own account's home**.

## 3. `/etc/profile`: Initialization Point for Login Shells

When Bash launches in **login mode** under standard rules, it tries reading `/etc/profile` before login files in home.

Common roles of system configuration:

- Setting or augmenting shared environment variables such as `PATH` when appropriate.
- Setting locale or environment per system policy.
- Invoking other configuration snippets managed in `profile.d`.
- Preparing toolchains or user environments per organizational policy.

However, **the specific contents are not standardized by Bash**. A system might lack `/etc/profile`, or configurations may vary widely.

### 3.1. `profile.d` Is Not a Mandatory Automatic Bash Mechanism

On many distributions, `/etc/profile` may contain logic equivalent to:

```sh
# Illustrative example, not guaranteed default content on every system.
for script in /etc/profile.d/*.sh; do
  if [ -r "$script" ]; then
    . "$script"
  fi
done
```

This snippet executes **if and only if** a startup file actually contains equivalent logic in the appropriate context. Do not run or edit it blindly without verifying: if no files match, a POSIX shell may keep the literal pattern and need the `-r` branch to avoid errors.

A system may manage `PATH` from PAM, a display manager, service manager environments, or mechanisms outside Bash. Thus, a variable appearing in the terminal **does not prove** it was set in `/etc/profile`.

### 3.2. When Should Configuration Be Placed at System Scope?

Place settings in system configuration when policy applies to **multiple accounts**, with change management, compatibility testing, and rollback. Avoid modifying `/etc/profile` just to fix one tool for a single user: a syntax error can break login sessions across the board.

## 4. `~/.bash_profile`: Preferred Choice for Login Bash

`~/.bash_profile` is normally dedicated to an account's **login Bash** settings.

It is chosen by Bash **before** `~/.bash_login` and `~/.profile` if readable. A common design choice is using `.bash_profile` to connect portable environment setup and interactive Bash setup:

```bash
# Example ~/.bash_profile: apply only after inspecting existing configuration.

if [ -r "$HOME/.profile" ]; then
  . "$HOME/.profile"
fi

if [ -r "$HOME/.bashrc" ]; then
  . "$HOME/.bashrc"
fi
```

`source` or `.` **reads and executes** the file in the current Bash itself; it does not spawn a new process. Hence, variables, aliases, functions, or shell options set by the loaded file can affect the rest of the session.

**This is only an integration pattern, not a mandatory configuration to add.** Before using it, inspect the contents of existing files. On some machines, `.profile` already sources `.bashrc` itself; if `.bash_profile` sources it again, code in `.bashrc` could run **twice**.

### 4.1. Do Not Put Everything into `.bash_profile`

Some users add aliases or completions only to `.bash_profile`, then find them missing when opening non-login Bash. That is not an alias bug: **non-login Bash does not automatically read `.bash_profile`**.

Considerations:

- Environment setup for **login**: place in portable `.profile` or `.bash_profile`, based on actual needs.
- Setup meant only for **interactive Bash**: place in `.bashrc`.
- If interactive login also needs `.bashrc` settings, arrange to source it once from the chosen login file.
- If variables are needed in CI or services, **define them in the job/service environment** or load a dedicated config; do not rely indirectly on a terminal profile.

## 5. `~/.bash_login`: Fallback Option for Login Shells

`~/.bash_login` is the **second user login filename** in Bash's precedence order, after `.bash_profile` and before `.profile`.

If these two files both exist:

```text
~/.bash_profile
~/.bash_login
```

and `.bash_profile` is readable, login Bash **does not automatically read `.bash_login`**. Conversely, if `.bash_profile` is absent and `.bash_login` is readable, Bash selects `.bash_login` before `.profile`.

Key points:

- It is not a file run automatically on every OS login session.
- It is not a place for "logging into Bash a second time."
- Whether the file is read depends on **search order** and login mode.
- It is less common than `.bash_profile` in modern guides, but must be understood when encountering systems with legacy configurations.

### 5.1. Do Not Create Multiple Profiles Just to Be Sure Something Runs

An unclear organization is copying the same `export PATH=...` lines into `.bash_profile`, `.bash_login`, and `.profile`. Bash picks only one of the three, so copying does not solve the difference between **login** and **non-login**. It also creates duplicate content that is hard to maintain and prone to drift over time.

Better yet, establish **a single source of truth** and source intentionally when the environment requires it. If `.profile` must run in POSIX `sh`, keep its content `sh`-compatible instead of adding Bash-only constructs.

## 6. `~/.profile`: Broadly Compatible Login Configuration

`~/.profile` is the familiar startup filename for many POSIX-style shells upon login. Bash uses it as the **last resort** among the three home files for login Bash.

Some systems configure environment in `.profile` for sharing with `sh`, and then have `.bash_profile` source `.profile` to avoid duplication.

Example `PATH` configuration **in POSIX shell syntax**:

```sh
# Example in ~/.profile after verifying the path is trusted.

if [ -d "$HOME/.local/bin" ]; then
  case ":$PATH:" in
    *":$HOME/.local/bin:"*)
      ;;
    *)
      PATH="$HOME/.local/bin:$PATH"
      ;;
  esac
  export PATH
fi
```

This snippet:

1. Checks that the `$HOME/.local/bin` directory exists.
2. Treats `PATH` as a `:`-delimited list to avoid adding duplicates in normal cases.
3. Prepends the directory to `PATH` **only if not already present**.
4. Exports `PATH` so child programs receive the environment value.

**Limitation:** this check assumes the path does not contain `:` (invalid as a delimiter inside a single `PATH` entry on Unix in normal usage). Directory existence does not prove its contents are trustworthy. Add only directories you control while understanding executable precedence.

### 6.1. Do Not Add Bash Syntax to `.profile` If POSIX Is Required

The following constructs are Bash-specific or not standardized by POSIX `sh`:

```bash
[[ -f "$HOME/config" ]]
items=(one two)
shopt -s nullglob
source ./helpers.sh
```

If `.profile` may be processed by a POSIX shell like `dash`, these constructs can fail. When compatibility is desired, use:

```sh
[ -f "$HOME/config" ]
. ./helpers.sh
```

Note that `.` also **executes code in the current shell**. The sourced path must point to a trusted file and the file syntax must match the interpreter.

### 6.2. `.profile` Is Not Automatically Read by Interactive Non-Login Bash

If you place `export TOOL_HOME=...` only in `.profile`, a new non-login Bash **does not automatically read `.profile`**. However, it can **inherit** `TOOL_HOME` from its parent if the parent already exported it. This is the difference between:

- **A startup file read by the shell itself**.
- **An environment variable inherited by the shell** from its launching process.

Thus, a variable being present in non-login Bash does not prove non-login Bash just read `.profile`.

## 7. `~/.bashrc`: Configuration for Interactive Non-Login Bash

In standard Bash, `~/.bashrc` is read when Bash is an **interactive non-login shell**.

Suitable contents usually include:

- Aliases used when typing commands manually.
- Convenient Bash functions for interactive terminals.
- Prompt settings such as `PS1`.
- Readline key bindings, `bind`.
- Completion (`complete`, `compopt`, bash-completion loaders).
- `shopt` or shell options dedicated to the interactive experience.

Example interactive-session section:

```bash
# Example ~/.bashrc: execute only when shell is interactive.

case $- in
  *i*) ;;
  *)   return ;;
esac

alias ll='ls -la'

cproj() {
  cd -- "$HOME/projects" || return 1
}
```

`return` is used here because **`.bashrc` is read by the shell as a configuration file**, not a standalone CLI script to execute directly. If a user runs `bash ~/.bashrc` as a top-level script, `return` outside a function can be invalid; that is not the right way to test an rc file.

The `ll` alias is illustrative only; it does not guarantee `ls` is installed in every environment, does not apply to every other shell, and does not automatically exist in child programs.

### 7.1. Do Not Put `echo`, `read`, or `stty` on Every Launch

A `.bashrc` file may be sourced by a **login profile**, or read by Bash in certain special remote cases. If it prints text or requests keyboard input unconditionally, scripts/SSH/CI can receive unexpected output or hang.

Examples not to place at top level for all modes:

```bash
# COMMANDS BELOW ONLY ILLUSTRATE PITFALLS.
printf 'Welcome to my shell!\n'
read -r -p 'Press Enter: ' answer
stty sane
```

Some statements require a real terminal; `stty` can fail when stdin is not a TTY, `read` can hit EOF or read from the wrong channel, and `printf` corrupts the data exchange protocol of remote tools.

Place **interactive-only** settings behind a guard checking `$-`, or inside a `case` branch:

```bash
case $- in
  *i*)
    # Aliases/prompt/completion in interactive session.
    ;;
  *)
    # Do not print, do not read keyboard, do not run heavy functions.
    ;;
esac
```

### 7.2. When Login Bash Also Needs `.bashrc`

Login Bash does not automatically read `.bashrc` merely because it is interactive login. A common configuration is `.bash_profile` containing:

```bash
if [ -r "$HOME/.bashrc" ]; then
  . "$HOME/.bashrc"
fi
```

When login Bash is interactive, the guard in `.bashrc` allows aliases and prompt to be set up. When running non-interactive login Bash (`bash -lc`), the guard skips the interactive-only section.

**Check existing configuration before adding:** some systems already source `.bashrc` through `.profile` or other logic; sourcing it again can register aliases/functions/traps multiple times or lengthen `PATH`.

### 7.3. `.bashrc` Is Not Automatically Read by Every New Shell

The following examples normally **do not** automatically read `.bashrc`:

```bash
bash ./build.sh
bash -c 'printf "script\n"'
```

Because these are **non-interactive** Bash invocations in standard situations. They can inherit **exported** variables from the parent and can use `BASH_ENV` if configured, but should not expect aliases/interactive functions in `.bashrc`.

**There is a remote exception** discussed separately: do not turn the statement above into an absolute rule that "non-interactive Bash never reads `.bashrc`."

## 8. Recognizing and Handling Login/Non-Login

A shell opened by a terminal usually reflects the terminal emulator or IDE's configuration:

| Launch method | Login? | Interactive? | What to verify |
| --- | --- | --- | --- |
| `bash` from a terminal with a TTY | Usually no. | Usually yes. | Reads `.bashrc`; may inherit variables from prior shell. |
| `bash -l` from a terminal with a TTY | Yes. | Usually yes. | Reads login profile; `.bashrc` depends on sourcing. |
| `bash -i` | Does not automatically enable login. | Yes. | Needs a suitable terminal for interaction. |
| `bash -c '...'` | Does not automatically enable login. | Usually no. | Usually falls under the `BASH_ENV` branch. |
| `bash -lc '...'` | Yes. | No unless `-i` is added. | Login files are processed even without a prompt. |
| `bash ./script.sh` | Does not automatically enable login. | No by default. | Does not read `.bashrc` by default. |
| `./script.sh` with Bash shebang | Depends on shebang/arguments passed. | Usually no. | Shell script differs from interactive shell. |

One terminal may configure a **default login shell**, while another opens a **non-login shell**. You cannot deduce it reliably from the terminal application's name.

### 8.1. `bash -lc` Is Not "Interactive Bash"

```bash
bash -lc 'printf "flags=%s\n" "$-"'
```

`-l`/`--login` requests login behavior; `-c` requests executing a command string. A `bash -lc` command **can read login profiles without having `i` in `$-`**.

This explains why a variable set in a login file can appear in an SSH/CI command **if the caller explicitly uses login Bash**, while aliases/prompts behind an interactive guard are not enabled.

The example line above **will actually start a child Bash and read the account's startup files** in login mode. Use only in trusted environments where reading profiles causes no unexpected side effects.

### 8.2. `bash --noprofile` and `bash --norc`

Bash supports important startup options:

| Option | Primary meaning |
| --- | --- |
| `--noprofile` | Skips normal **login startup** files such as `/etc/profile`/home profiles. |
| `--norc` | Skips reading `~/.bashrc` in applicable cases. |
| `--rcfile FILE` | Uses `FILE` instead of `~/.bashrc` in the appropriate **interactive non-login** branch. |
| `--login` or `-l` | Enables login shell mode. |
| `-i` | Requests interactive mode. |
| `-c STRING` | Executes commands from a string, usually non-interactive. |

**Note:** `--noprofile` and `--norc` are not mechanisms to disable every kind of startup code in every mode. For instance, non-interactive Bash can use `BASH_ENV`; for a predictable test environment, this variable must also be controlled.

### 8.3. Testing a Child Bash Without Personal Config Files

Compact non-interactive Bash to inspect shell info:

```bash
BASH_ENV= bash --noprofile --norc -c '
  printf "Bash version: %s\n" "$BASH_VERSION"
  printf "Flags: %s\n" "$-"
'
```

Here `BASH_ENV=` sets an empty value **only for the child Bash invocation**. `--noprofile --norc` disables the corresponding startup file paths. The example **does not modify personal files**; however, other variables already exported from the parent can still be inherited. This is not a completely clean environment or sandbox.

To start an interactive Bash for testing **without rc files**:

```bash
bash --noprofile --norc -i
```

This command opens a nested interactive Bash session; use `exit` to return to the previous shell. Run only in a genuinely interactive terminal. It **does not write/delete** startup files, yet the new shell still retains the user's permissions and can inherit the environment.

## 9. `BASH_ENV`: Startup File of Non-Interactive Bash

When Bash is invoked **non-interactively** under standard rules and the `BASH_ENV` environment variable is appropriately set, Bash can open the file pointed to by the variable's value and **execute that file** before running the script/command string.

Conceptually:

```bash
BASH_ENV='/trusted/path/bash-env.sh' bash ./build.sh
```

Use only when the path actually exists, is reliably managed, and is needed for the job. **Do not run the example verbatim with an imaginary `/trusted/path/...`.**

### 9.1. Why Is `BASH_ENV` Dangerous If Taken from an Untrusted Environment?

`BASH_ENV` is not merely "a data config file." It is a mechanism telling Bash to **read and execute code**. A non-interactive process can be affected by `BASH_ENV` exported from a parent environment.

Risks include:

- Running unwanted code before the script.
- Altering `PATH` to select a different executable.
- Changing shell options, functions, or traps.
- Writing extra output to stdout, corrupting the script's protocol.
- Accessing files and network with current privileges.

In controlled automation, **use only trusted startup files**, restrict environment injection, and document dependencies clearly. For security-sensitive applications, do not assume `--norc` resolves `BASH_ENV` risk.

### 9.2. Isolated `BASH_ENV` Test in a Temporary Directory

This example is for Unix-like Bash with `mktemp`, `cat`, `rm`, and `rmdir`. All created files reside in a **temporary directory owned by the example itself** and are cleaned up upon normal exit:

```bash
(
  demo_dir=$(mktemp -d) || exit 1
  trap 'rm -f -- "$demo_dir/env.sh"; rmdir -- "$demo_dir"' EXIT

  cat > "$demo_dir/env.sh" <<'CONFIG'
export STARTUP_DEMO='loaded-from-BASH_ENV'
CONFIG

  BASH_ENV="$demo_dir/env.sh" \
    bash --noprofile --norc -c \
    'printf "Value in child: %s\n" "${STARTUP_DEMO-}"'

  printf 'Value in caller: [%s]\n' "${STARTUP_DEMO-}"
)
```

Expected:

1. Child Bash reads the file pointed to by `BASH_ENV`, even though `--noprofile --norc` is used in the example.
2. In child Bash, `STARTUP_DEMO` receives the value exported by the file.
3. In the caller, the variable does not appear automatically if absent previously, because the child does not modify the parent's environment.
4. When exiting the `( ... )` block, cleanup removes only the file created by the test and the temporary directory.

If the caller already had `STARTUP_DEMO`, the last line may show that value; the test does not unset or modify existing variables in the parent shell. `trap EXIT` is not guaranteed to run on `SIGKILL` or power loss; in real systems, manage temp files per policy.

### 9.3. Do Not Use `BASH_ENV` to Force Every Script to Be Interactive

A file loaded via `BASH_ENV` still runs in a **non-interactive** context. Aliases, prompts, readline, and job control do not turn into interactive tools just because you loaded `.bashrc`.

Do not blindly point `BASH_ENV` to `.bashrc` containing `stty`, `read`, `bind`, or stdout logging. If a non-interactive job needs environment setup, create a **job-specific file** or declare variables via CI/service config.

## 10. Special Case: SSH and Non-Interactive Bash

The basic rule is that **non-interactive Bash does not read `.bashrc` like interactive non-login**. However, Bash has a historical branch when it detects it is run non-interactively in certain cases by a **remote shell daemon** (e.g., connections corresponding to `sshd`/`rshd`), in which case it may read `~/.bashrc`.

Therefore, both of the following statements go too far:

- "Every SSH command reads `.bashrc`."
- "Non-interactive Bash never reads `.bashrc`."

Actual behavior also depends on:

- Which shell the remote program invokes, and under what name.
- Whether that shell is Bash, and whether it is invoked as `sh`.
- How the SSH server and client configure the command, stdin, and TTY.
- Bash options, config files, and system policies.

**Do not design SSH jobs assuming `.bashrc` is guaranteed to be read.** For important remote commands, declare `PATH`/environment or explicitly source an environment file that is **trusted and non-interactive-safe**.

### 10.1. Why Can Output from `.bashrc` Break Remote Tools?

Some file-transfer or remote-command protocols expect stdout to be **strictly formatted data**. If `.bashrc` automatically prints a banner or debug message, the receiving program may fail to parse it.

Safety rules:

1. Do not print text at top level for all shell modes.
2. Put aliases, prompts, completions, and greetings **only inside the interactive branch**.
3. Do not use `read -p` in non-interactive shells.
4. Do not make slow/blocking network requests on every Bash startup.
5. Use stderr and deliberate logging if diagnostics are truly needed, though even stderr can interfere with calling systems.

## 11. Distinguishing Bash from `sh`, POSIX Mode, and Other Shells

The shell path/name and POSIX mode can alter startup rules:

| Case | Notes |
| --- | --- |
| Bash invoked as `bash` | Applies the standard login/interactive/`BASH_ENV` branches described. |
| Bash invoked as `sh` | Attempts to behave closer to traditional `sh`; login reads `/etc/profile` and `~/.profile` per compatibility branch, without using the `.bash_profile` chain like ordinary login Bash. |
| `sh` is `dash` or another shell | Not Bash; does not use `.bashrc`/Bash builtins the Bash way. |
| Bash in POSIX mode | Certain interactive startup rules involve `ENV`, differing from all ordinary Bash cases. |
| `zsh`, `fish`, PowerShell | Have their own startup files/mechanisms; do not automatically read Bash's `.bash_profile`/`.bashrc`. |

In `sh` compatibility mode, using `ENV` for **interactive shells** follows different rules from `BASH_ENV`; non-interactive `sh` cases normally do not read interactive profiles. **Do not use `ENV`/`BASH_ENV` as synonyms** and do not extrapolate from one Bash test to every `/bin/sh`.

### 11.1. Shebang Selects the Interpreter, Not a Login Shell

If a script starts with:

```bash
#!/usr/bin/env bash
```

and is invoked as:

```bash
./run.sh
```

the OS and launch mechanism typically pick Bash to run the script **non-interactively and non-login**. It does not automatically read login profiles simply because the user logged into a terminal.

If invoked as:

```bash
sh ./run.sh
```

the file is processed by the specified `sh`, **not switched to Bash by the shebang**. A script using `[[ ... ]]`, Bash arrays, `shopt`, or `source` may fail under `sh`.

### 11.2. Sourcing a Script vs Running a Script

```bash
source ./trusted-env.sh
bash ./trusted-env.sh
```

The first command executes the file **inside the current Bash**, allowing it to change `PATH`/variables/functions of the active shell. The second executes in a **child Bash**, so shell variable changes do not flow back to the caller.

**Do not source an unverified file** just to "load variables." A file can contain commands to overwrite or delete data, call the network, `exit`, or alter traps. For untrusted config data, use a data parser instead of `source`.

## 12. Environment Variables and Shell Startup: What Is Inherited?

Here is the second reason startup diagnostics are tricky:

- A shell has its own **shell variables**.
- The `export` command makes a variable part of the **environment** passed to child processes.
- Child processes **do not** send environment assignments back to the parent process.
- Startup files can modify variables, yet inspecting only the final value does not tell you which file set it or whether it was inherited.

Bash example:

```bash
(
  local_only='inside-parent'
  export SHARED_VALUE='exported-from-parent'

  BASH_ENV= bash --noprofile --norc -c '
    printf "local_only=[%s]\n" "${local_only-}"
    printf "SHARED_VALUE=[%s]\n" "${SHARED_VALUE-}"
    SHARED_VALUE="changed-in-child"
  '

  printf 'Parent still has: %s\n' "$SHARED_VALUE"
)
```

Under the example's conditions, the child does not receive `local_only` because it was not exported, receives the initial `SHARED_VALUE`, and then modifies the **child's** value. The parent retains `exported-from-parent`.

### 12.1. Why Do Aliases and Functions Not Appear Automatically in Child Scripts?

Bash aliases are normally for interactive shells and are **shell state**, not string-based environment variables automatically recognized by external programs. A Bash function is also not automatically visible to child Bash commands merely because it was declared in the parent.

Bash has its own function-export mechanism, but it is not portable across shells, carries security implications, and is not a common API for CI. If a script needs functions, **source a trusted library with a clear contract**, or organize them into separate executables.

### 12.2. Service/CI Environment Configuration Should Not Depend on Personal Dotfiles

A CI job typically runs under a different account, container, shell, and `HOME` than a personal terminal. Even when CI invokes Bash, it is usually **non-interactive** and does not use login profiles like your terminal.

Better design:

- Declare allowed `PATH` and config variables in the job definition.
- Verify executables with `command -v`, `type -a`, or verified paths.
- Use a dedicated environment file explicitly loaded by the job.
- Pin toolchain versions clearly.
- Do not depend on aliases, prompts, key bindings, or a developer machine's `.bashrc`.

## 13. Designing Division of Responsibilities Across Startup Files

An organizational layout that is usually easy to maintain:

| Location | Responsibilities to consider | Avoid |
| --- | --- | --- |
| `/etc/profile` | Shared login setup controlled by administrators. | Arbitrary per-project code, unverified edits. |
| `~/.profile` | **Portable login** environment, such as `PATH` if policy permits. | Bash-only syntax when shared with POSIX `sh`. |
| `~/.bash_profile` | Login Bash coordinator, sourcing `.profile`/`.bashrc` **intentionally**. | Duplicating all configuration, circular sourcing. |
| `~/.bash_login` | Login Bash when `.bash_profile` is absent; legacy compatibility. | Thinking it runs additionally after `.bash_profile`. |
| `~/.bashrc` | Aliases, prompts, completions, functions for interactive Bash. | Unconditional banners, network calls, `stty`, `read` in non-interactive runs. |
| `BASH_ENV` file | Explicitly controlled setup for non-interactive Bash when genuinely needed. | Pointing to untrusted files or forcing interactive `.bashrc`. |
| CI/service environment | Variables and paths a job needs reproducibly. | Depending on personal files outside runner control. |

**This is one organizational approach, not "the one standard layout."** Many systems already have other conventions; read existing configuration before adjusting and stay compatible with organizational policy.

### 13.1. A Minimal Guarded Organization

Conceptual example:

```text
~/.profile
  -> set PATH/login environment in sh syntax

~/.bash_profile
  -> if appropriate, source ~/.profile
  -> if appropriate, source ~/.bashrc

~/.bashrc
  -> if non-interactive, return
  -> aliases, completion, prompt, interactive functions
```

**Do not copy the diagram into a file**; it is a description. If `.profile` already loads `.bashrc`, omit the duplicate branch in `.bash_profile`. If `.profile` sets variables needed by CI yet CI does not run a login shell, the CI config must provide those variables itself.

### 13.2. Avoiding Mutual Sourcing Loops

Logically dangerous example:

```text
~/.bash_profile sources ~/.bashrc
~/.bashrc sources ~/.bash_profile
```

Without guards, the two files can load each other endlessly or repeat side effects. A good structure is **unidirectional**, separating responsibilities so the interactive file never sources back into the login file.

## 14. Controlling `PATH`: Avoiding Duplicate Entries and Wrong Execution

`PATH` is the list of directories the shell searches for executables when a command name contains no `/`. Placing a directory at the front of `PATH` can **change which real program gets executed**.

### 14.1. Common Bug: Appending `PATH` Repeatedly

In `.bashrc`:

```bash
# Pattern prone to duplication, illustrative only.
export PATH="$HOME/.local/bin:$PATH"
```

If `.bashrc` is sourced multiple times, or a child Bash inherits the already-augmented `PATH` and runs `.bashrc` again, `$HOME/.local/bin` can appear repeatedly.

Consequences include a hard-to-read `PATH`, difficulty diagnosing executable precedence, and accumulation across nested sessions. In severe cases it can also impact lookup performance.

### 14.2. Pattern to Add `PATH` with Duplicate Checking

POSIX-shell-compatible syntax:

```sh
add_local_bin_once() {
  if [ ! -d "$HOME/.local/bin" ]; then
    return 0
  fi

  case ":$PATH:" in
    *":$HOME/.local/bin:"*)
      ;;
    *)
      PATH="$HOME/.local/bin:$PATH"
      ;;
  esac

  export PATH
}
```

Invocation:

```sh
add_local_bin_once
```

Place this logic in **one place with a clear owner**, rather than copying it into three different login files. If placing the function in `.profile`, ensure portable syntax; if only called once, you may unset or omit keeping the helper function after configuration finishes.

### 14.3. `PATH` Is Not a List of Trusted Sources

Command shadowing attacks can happen when a directory writable by others sits ahead of directories containing real executables. Before modifying `PATH`:

- Verify the directory, permissions, owner, and tool origin.
- Do not arbitrarily add `.`/CWD to the front of `PATH`.
- Check `type -a <command>` before invoking sensitive commands.
- Avoid expanding `PATH` from unverified user input.
- In critical automation, consider explicit executable paths, version pinning, and controlled environments.

Bash can cache command paths in a hash table in certain contexts; when changing lookup environments and seeing stale results, consult `hash`/`help hash` or explicitly clear the cache per Bash rules. Do not confuse a `PATH` issue with a missing executable.

## 15. Configuration Must Be Safe to Reload: Idempotence

A startup file may be loaded multiple times because:

- The login profile explicitly sources `.bashrc`.
- The user runs `source ~/.bashrc` after editing.
- Nested shells are opened.
- A terminal/IDE starts a new session.
- A script explicitly sources a shared config file.

**Idempotence** means running again causes no extra unwanted changes. Examples:

| Config item | Good reload behavior | Bug-prone behavior |
| --- | --- | --- |
| `PATH` | Does not add duplicate directories. | Prepends the same path every time. |
| Alias | Redefines intentionally, no logging. | Prints banners on every source. |
| Shell function | Stable definition, does not auto-execute risky work. | Deploys/downloads packages immediately upon sourcing. |
| `trap` | Does not overwrite caller traps outside contract. | Replaces EXIT/INT handlers on every source. |
| Prompt | Does not endlessly prepend escape sequences. | `PS1="prefix $PS1"` on every source. |
| Completion | Registers only the needed set; loads from trusted files. | Loads heavy or untrusted plugins repeatedly. |

### 15.1. Do Not Use Startup Files as a Deployment System

Tasks such as installing packages, calling deployment APIs, writing data files, starting servers, or updating databases usually **do not belong in `.bashrc` or `.profile`**. Startup files can run multiple times at unpredictable moments. Move workflows with side effects into **separate CLI scripts** with clear arguments, logs, exit codes, and confirmations.

## 16. Difference Between `source` and Opening a New Shell When Editing Config

After editing a config file, there are two ways to observe the result:

- **Open a new shell** of the appropriate type (login/non-login, interactive/non-interactive).
- **Re-source the trusted file in the current shell**, accepting the side effects of the commands inside.

Example:

```bash
source "$HOME/.bashrc"
```

This command loads **Bash code** inside the current shell; it does not create a login shell and does not cause Bash to re-evaluate the entire startup file order. It can change `PATH`, aliases, functions, options, CWD, and traps.

Opening a new terminal is generally **less risky** if the file has side effects; however, a new terminal might create a different Bash mode than the old session, so check the mode.

### 16.1. Do Not Use `exec bash -l` When You Have Jobs You Cannot Lose

```bash
exec bash -l
```

This command can **replace the current shell** with a new Bash in login mode, rather than simply "refreshing `PATH`." The job table, old shell state, and related processes can be affected. Do not run it in a session managing background jobs, incomplete transactions, or data you need to preserve.

To test changes, open a **separate terminal** or controlled child Bash and exit when finished.

### 16.2. Be Careful with `return` and `exit` in Startup Files

- `return` is a reasonable way to **stop the remainder of a sourced file** (like the `.bashrc` guard).
- `exit` in a sourced file can **terminate the very shell reading the file**, including the user's terminal.
- A standalone CLI script is where `exit` is normally decided per program policy.
- Do not run an rc file via `bash rcfile` and expect the exact same result as sourcing it.

If a terminal closes immediately after opening, inspect the modified startup file from a Bash session **that does not read personal config**, or an appropriate admin terminal/console, instead of repeatedly launching the broken profile.

## 17. Diagnostic Procedure: "Works in Terminal, Fails in Script"

Suppose in the terminal:

```bash
mytool --version
```

works, yet in `bash ./job.sh` it reports not found. **`mytool` is a hypothetical name**, not a built-in command.

Diagnose in order:

1. **Identify the real shell** in both environments. Does the script have a Bash shebang or is it invoked via `sh`?
2. **Check interactive/login mode** with `$-` and `shopt -q login_shell` when in Bash.
3. **Observe `PATH`** in both the terminal and the script, without sharing sensitive paths externally.
4. **Check command resolution** with `type -a mytool` or `command -v mytool`.
5. **Determine which startup files *have reason* to be read** per the table in Section 2.
6. **Distinguish inherited variables from executed files:** an existing `PATH` does not prove the child shell read `.profile`.
7. **Check the chosen login file:** `.bash_profile` may have caused `.profile` to be skipped.
8. **Check the `.bashrc` guard:** aliases/prompts after `return` will not run non-interactively.
9. **Check `BASH_ENV`** if the job is non-interactive and the environment permits; do not source untrusted files.
10. **Check `PATH` in the job definition itself** if in CI/service; do not force CI to read personal dotfiles.
11. **Check executable permissions/shebang** and directory permissions, not just `PATH`.
12. **Retry in a safe environment** and save the right state, without editing profiles en masse to "try things out."

### 17.1. A Non-File-Writing Bash Diagnostic Snippet

Run this inside a Bash shell or small script you control:

```bash
printf 'BASH_VERSION=%s\n' "${BASH_VERSION-}"
printf 'flags=%s\n' "$-"

if shopt -q login_shell; then
  printf 'login=yes\n'
else
  printf 'login=no\n'
fi

case $- in
  *i*) printf 'interactive=yes\n' ;;
  *)   printf 'interactive=no\n' ;;
esac

printf 'PATH=%s\n' "$PATH"
command -v bash || :
```

This snippet writes no files and makes no network calls. **Do not post raw `PATH` to public channels** if it contains private directories or internal details. The `|| :` lets the diagnostic continue if `command -v` finds nothing; in real workflows, classify errors deliberately.

## 18. Debugging a Broken Startup File Without Breaking Your Active Session

A broken startup file can cause every new terminal to close immediately or lose `PATH`. Do not edit critical files directly with an unverified replacement command.

### 18.1. Start from Bash Without Loading Profile/RC

In an already-working terminal:

```bash
bash --noprofile --norc -i
```

This is a **nested interactive Bash**, skipping the corresponding login/rc files. If `exit` returns you to the parent shell, you can use it to run basic checks before fixing configuration.

Depending on the environment, some variables are still inherited; this is **not a sandbox** and does not eliminate every execution source. It merely avoids common startup paths.

### 18.2. Check Syntax Before Reloading

Bash has a syntax-checking mode that **does not execute the file's contents**:

```bash
bash -n "$HOME/.bashrc"
bash -n "$HOME/.bash_profile"
```

`bash -n` checks whether the file parses under Bash syntax; it **does not guarantee safe runtime behavior**. A syntactically valid file can still `exit`, set `PATH` wrongly, overwrite files, call the network, or source untrusted code when run.

If the file does not exist, is unreadable, or is written for a different shell, the command may report an error. In sensitive environments, verify **the right trusted file and right permissions** first.

### 18.3. Do Not Carelessly Run `bash -x` on Profiles Containing Secrets

`bash -x` can print commands and expanded values to stderr, including tokens/credentials if the startup file handles them. Before debugging with tracing:

- Review the scope of data the script could print.
- Use a test environment, mock secrets, or remove/mask sensitive info.
- Store trace logs where access is restricted.
- Avoid pasting raw traces into public issues.

**Do not enable tracing globally in a personal startup file** without a plan to turn it off and protect logs.

### 18.4. Edit Incrementally and Keep Rollback Capability

A sound workflow when changing real config:

1. Identify the file being read using the startup table.
2. Read the current file and understand any lines sourcing other files.
3. Save a backup per environment policy and protect file permissions.
4. Edit only one small functional group at a time.
5. Check syntax if the file is Bash code.
6. Open a test shell of the proper type rather than replacing your working shell.
7. Verify `PATH`, aliases, completions, and key commands.
8. If errors occur, roll back using the verified backup instead of piling on workarounds.

## 19. Common Errors and Root Causes

| Symptom | Possible cause | What to inspect |
| --- | --- | --- |
| Login Bash lacks aliases | `.bashrc` was not sourced by the login file. | Check which of `.bash_profile`/`.bash_login`/`.profile` was selected. |
| `.profile` stops running after creating `.bash_profile` | Bash selects the **first file** in precedence order. | Explicitly source `.profile` if appropriate per contract. |
| Opening new terminal duplicates `PATH` | Multiple files add to `PATH` or sourcing repeats. | Assign one owner, use duplicate-checking additions. |
| `bash script.sh` lacks aliases | Non-interactive scripts do not automatically read `.bashrc`; aliases are not exported. | Use explicit executables/library functions. |
| `bash -lc` reads different `PATH` than `bash -c` | Login startup differs from non-login startup. | Check `$-`, `shopt login_shell`, and profile chain. |
| SSH command data gets corrupted | `.bashrc` may print a banner in the special remote branch. | Guard non-interactive runs and avoid non-protocol stdout. |
| `source ~/.bashrc` changes shell CWD | File contains `cd` or side-effect functions. | Move operations to a CLI or suitable subshell. |
| Terminal closes immediately | Startup file contains `exit` or broken config. | Enter Bash `--noprofile --norc`, check syntax safely. |
| `PATH` looks right yet wrong command runs | Alias/function/`PATH` shadowing. | `type -a` and verify executable source. |
| Script misbehaves under `sh` | File uses Bash-only syntax, or startup/`ENV` differs. | Check shebang and actual interpreter. |
| CI sees different values than terminal | Runner environment and startup mode differ. | Set variables in job/service config. |
| `bash --norc -c` still loads code | `BASH_ENV` may still be set. | Control non-interactive environment variables. |
| `.bashrc` makes shell startup slow | Runs network/toolchain scans on every startup. | Limit heavy work; use lazy setup/caching. |
| `PROMPT_COMMAND` runs unwanted actions | Prompt hook has side effects or untrusted source. | Review config; never evaluate untrusted data as code. |

## 20. PowerShell Comparison: `$PROFILE` Is Completely Different from Bash Profiles

PowerShell has its own **profile scripts** mechanism and does not automatically read `~/.bash_profile` or `~/.bashrc`.

In PowerShell:

```powershell
$PSVersionTable.PSVersion
$PROFILE
$PROFILE | Get-Member
```

`$PROFILE` is an automatic variable related to the profile paths for the current **user and host**. Related properties usually include:

- `$PROFILE.AllUsersAllHosts`
- `$PROFILE.AllUsersCurrentHost`
- `$PROFILE.CurrentUserAllHosts`
- `$PROFILE.CurrentUserCurrentHost`

There are multiple profile scopes; all-users/all-hosts and current-user/current-host profiles have **their own processing order**. Actual paths vary by **Windows PowerShell 5.1**, **PowerShell 7+**, the host in use, and the OS. Do not assume every machine uses the same `profile.ps1` file.

### 20.1. Inspecting Without Running the Profile

```powershell
Test-Path -LiteralPath $PROFILE
Get-Help about_Profiles
```

- `Test-Path` checks whether the corresponding profile file exists.
- `Get-Help about_Profiles` helps inspect PowerShell's profile rules when help topics are available.

To view contents:

```powershell
if (Test-Path -LiteralPath $PROFILE) {
    Get-Content -LiteralPath $PROFILE
}
```

**Note:** profile files can contain private paths, corporate environments, or misconfigured secrets; do not share raw contents publicly.

### 20.2. Starting PowerShell Without Reading Profiles

```powershell
pwsh -NoProfile
```

when PowerShell 7+ (`pwsh`) is installed, or use the corresponding executable on Windows PowerShell:

```powershell
powershell.exe -NoProfile
```

`-NoProfile` helps diagnose profile-caused startup errors. However, it **does not** create a completely isolated environment: the new process can still inherit environment, privileges, and other resources.

### 20.3. Environment Variables and Scopes in PowerShell

PowerShell uses `$env:PATH` for process environment variables, alongside scopes for variables/functions. Running a `.ps1` file with `&` **does not create a new process by default**; to run in a separate process, use `pwsh -File ...` as needed.

Do not equate:

- Bash `source ~/.bashrc` with PowerShell `. $PROFILE` in every detail.
- Bash `return` with PowerShell `return`.
- Bash `$?` with PowerShell `$LASTEXITCODE`.
- Bash aliases with PowerShell's alias/cmdlet mechanism.

Both systems allow startup configuration, yet have different loading rules and data semantics.

## 21. CMD Comparison: AutoRun and Windows Environment Variables

Windows CMD (`cmd.exe`) **does not automatically read** Bash's `.bash_profile`, `.bash_login`, `.profile`, or `.bashrc`.

Some Windows configurations can use Command Processor **AutoRun** in the registry to run commands when `cmd.exe` starts; this behavior is completely different from Bash's dotfiles mechanism.

### 21.1. `cmd /d` Skips AutoRun per CMD Mechanism

In CMD:

```bat
cmd /?
```

Consult the documentation of your version for the `/D` option. An example launching a child CMD skipping AutoRun:

```bat
cmd /d /c "echo CMD child started"
```

`/d` disables AutoRun execution in that child CMD invocation per its rules; `/c` runs the command and exits. **No registry edits are needed** for this lesson.

In CMD, `PATH`/`PATHEXT` and command lookup play major roles:

```bat
echo %PATH%
echo %PATHEXT%
where cmd
```

`where` locates executables across applicable paths. Its output does not prove an executable is trustworthy or that CMD is using the right version in every case.

### 21.2. Windows Terminal Is Not a CMD Profile

Windows Terminal or an IDE can store **terminal launch profiles**: choosing `cmd.exe`, `pwsh`, Bash in WSL, working directory, and arguments. This does not mean CMD has a `.bashrc` file.

If Windows Terminal opens WSL Bash with `-l`/`-i`, **Bash inside WSL** uses Bash rules per the launched mode. If Windows Terminal opens PowerShell, PowerShell profiles are evaluated per PowerShell rules. Always identify the **actual shell program** rather than just looking at the terminal app's name.

## 22. Checklist Before Modifying Startup Files

1. **Right shell?** `bash`, `sh`, zsh, PowerShell, or CMD?
2. **Right mode?** Interactive or non-interactive; login or non-login?
3. **Right file precedence?** Does `.bash_profile` shadow `.bash_login`/`.profile`?
4. **Is the file sourced elsewhere?** Avoid running `.bashrc` twice.
5. **Is code portable where needed?** `.profile` may be run by POSIX `sh`.
6. **Are terminal-only settings guarded?** Prompt, aliases, completion, `stty`, `read`.
7. **Is `BASH_ENV` controlled?** Never point to untrusted scripts.
8. **Is `PATH` added idempotently?** No duplicates or prioritizing dangerous directories.
9. **Does it write to stdout when non-interactive?** Do not break SSH/pipe protocols.
10. **Are there immediate side effects on source?** No unintended deploys, file deletions, or network calls.
11. **Are there global `exit`, `exec`, `trap`, or `set -e`?** Can unexpectedly close/alter shell state.
12. **Does it depend on one machine's setup?** CI/services may not read user dotfiles.
13. **Was syntax checked?** `bash -n` checks only parsing, not runtime behavior.
14. **Is there a rollback path?** Keep a working shell and properly permissioned backups.
15. **Do you have version-matched documentation?** Use `help`, `man bash`/built-in docs per environment.
16. **Do you actually need to edit a startup file?** Sometimes fixing job environment or a wrapper script is more appropriate.

## 23. Practice Exercises

### Exercise A — Identifying Which Profile Takes Precedence

Home contains all three files `.bash_profile`, `.bash_login`, and `.profile`, all readable. When opening a **login Bash**, which file does Bash automatically choose? Do `.bash_login` and `.profile` run automatically afterward?

If `.bash_profile` is removed in a **hypothetical environment**, which file is chosen next? Do not delete real files to do this exercise.

### Exercise B — Interactive Non-Login vs Login

Given:

```bash
bash
bash -l
bash -c 'printf "child\n"'
bash -lc 'printf "login child\n"'
```

Identify which startup branches may be read, and which cases are interactive in a normal terminal context. Why can `bash -lc` read a login profile even without a prompt?

### Exercise C — Why Is `.bashrc` Not Automatically Available in a Login Shell?

Suppose alias `ll` is in `.bashrc`. In interactive non-login Bash, the alias works; in login Bash, it is missing. Identify the **login file taking precedence**, then design a guarded `.bashrc` source call **without creating a sourcing loop**.

### Exercise D — POSIX Profile and Bash-Only Syntax

Someone puts into `.profile`:

```bash
shopt -s nullglob
items=(a b)
```

Why can this file fail if processed by POSIX `sh`? Write a portable snippet to add `$HOME/.local/bin` to `PATH` once when the directory exists.

### Exercise E — Marking Shell Modes

Use the `$-`/`shopt -q login_shell` snippet from Section 1.1 in two different Bash sessions. Write a table of `interactive`, `login`, and `BASH_VERSION`, then explain why two visually identical terminals still load different startup files.

### Exercise F — `BASH_ENV` in an Isolated Environment

Run the temporary-directory example from Section 9.2 when Bash/`mktemp` are available on a test system. Explain why child Bash sees `STARTUP_DEMO` while parent Bash does not automatically receive that value. Why does passing `--norc` **not** block `BASH_ENV` along the normal non-interactive path?

### Exercise G — Duplicate `PATH` Additions

Suppose `.profile` has:

```sh
PATH="$HOME/.local/bin:$PATH"
export PATH
```

and `.bash_profile` sources `.profile` twice. Write an addition using a `case ":$PATH:"` check to avoid duplicates. Why does a non-duplicate `PATH` still require checking **directory write permissions** and executable sources?

### Exercise H — SSH Returns Wrong Output

A remote command is expected to print one line of data, yet `.bashrc` always runs:

```bash
printf 'Welcome!\n'
```

Explain why client-side data can get corrupted on Bash/SSH paths that read the rc file. Where should the interactive guard be placed, and why should stdout not be used for non-interactive startup debugging?

### Exercise I — CI Cannot Find Command

A CI job reports `toolx: command not found`, yet an interactive terminal runs it fine. Propose a diagnostic workflow covering: shell, mode, `PATH`, `type -a`, which startup files have reason to be read, exported variables, and job `PATH` configuration.

Explain why forcing CI to run `source ~/.bashrc` is not the right default fix.

### Exercise J — `source` vs `bash file`

A controlled `env.sh` file contains:

```bash
export DEMO_MODE='test'
```

Compare `source ./env.sh` and `bash ./env.sh` regarding the **calling shell's** environment. If `env.sh` contains `exit 7`, which approach risks closing the active working terminal itself?

### Exercise K — PowerShell Profile

In PowerShell, use `$PROFILE`, `Test-Path`, and `Get-Help about_Profiles` to locate the active profile. Compare `pwsh -NoProfile` with Bash `bash --noprofile --norc -i`. Why can you not assume both tools block the exact same set of startup sources?

### Exercise L — CMD and Windows Terminal

In CMD, read `cmd /?` to determine the meanings of `/d`, `/c`, and AutoRun. If Windows Terminal is configured to open **WSL Bash** instead of CMD, which startup files are governed by **Bash mode**, and which files are irrelevant?

### Exercise M — Fixing Configuration Without Losing Your Session

Someone adds `exit 1` to `.bashrc`, and every new terminal closes immediately. Design a recovery plan: open Bash without reading rc/profiles inside a still-working terminal, check syntax with `bash -n`, check where files are sourced, make a minimal fix, test a new shell, and roll back if needed.

Why does `bash -n` not prove a file is safe to execute?

### Exercise N — Designing Configuration for a Development Team

A team has the following requirements:

- `PATH` to the toolchain must be added **only once**.
- Aliases and completions must apply only in interactive Bash.
- CI must use a stable tool version, independent of developer home directories.
- SSH must not have data corrupted by banners.
- Both login and non-login Bash must be openable with a deterministic environment.

Divide responsibilities across `.profile`, `.bash_profile`, `.bashrc`, and job environment; specify which file sources which, required guards, and how to test each mode without overwriting active configuration.

**Expected outcomes:** learners can explain **which files login and non-login Bash read**, remember the order `~/.bash_profile` → `~/.bash_login` → `~/.profile`, understand the distinct roles of `~/.bashrc` and `BASH_ENV`, distinguish inherited variables from executed startup code, organize `PATH`/aliases/completions in proper scope safely, diagnose terminal–SSH–CI discrepancies, and avoid confusing Bash startup files with PowerShell's `$PROFILE` or CMD's AutoRun.
