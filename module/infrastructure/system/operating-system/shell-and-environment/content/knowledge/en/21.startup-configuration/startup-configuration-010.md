# Starting with Minimal Configuration for Diagnostics

A command runs fine in CI yet fails in your personal terminal; a script breaks only when SSHing into a server; or PowerShell reports finding a function shadowing an external program. Such symptoms do not necessarily stem from the command's own logic. The cause may lie in **shell startup configuration**, inherited environment variables, aliases/functions, `PATH` order, autoloaded modules, profiles, or terminal characteristics.

A verifiable diagnostic method is opening **a new shell with minimal configuration**, re-running a small test, and comparing against the normal session. For Bash, `--noprofile` and `--norc` skip specific groups of startup files. For PowerShell, `-NoProfile` skips profile scripts. Yet **skipping startup files does not mean the environment is clean**: the new process can still inherit `PATH`, `HOME`, proxy variables, special options, or operating system state.

This lesson **"Starting with Minimal Configuration for Diagnostics"** belongs to the **Startup Configuration** chapter in the `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` module. The module's goal is mastering shells, paths, quoting, environment variables, I/O streams, pipelines, and exit codes; distinguishing Bash from PowerShell for **safe, testable** automation. This lesson focuses on **isolating the fault source** rather than deleting configs or making random edits.

> **Scope:** Bash examples prioritize Linux/Unix-like systems and also explain macOS, WSL, SSH, and CI. PowerShell examples distinguish `pwsh` and Windows PowerShell. No extra constraints are imposed. Never run commands deleting profiles, editing the Registry, changing system-wide `PATH`, or disabling protections to "clean" the environment. Tests use child processes, observational outputs, and safe backups.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish Bash's **login shell**, **interactive shell**, and **non-interactive shell**.
- Identify which Bash startup files can be read by run mode: `/etc/profile`, `~/.bash_profile`, `~/.bash_login`, `~/.profile`, `~/.bashrc`, and `BASH_ENV`.
- Use `bash --noprofile --norc`, `bash -i`, `bash -c`, and `--rcfile` for their intended purposes.
- Explain why `--noprofile --norc` does not guarantee eliminating **inherited environment**.
- Construct a test using `env -i` and an explicitly declared minimal variable set.
- Diagnose `PATH`, command lookup, aliases, functions, shell options, locale, and terminal capabilities.
- Determine when "works in a clean shell" isolates configuration yet **does not prove the program is completely bug-free**.
- Apply the **change one factor at a time** method, controlled comparison, and config bisection to locate the offending line.
- Distinguish `pwsh -NoProfile`, `-NonInteractive`, profile scopes, `Get-Command`, and PowerShell environments.
- Understand limitations of clean shells across SSH, WSL, containers, terminal emulators, zsh/fish, and CI.
- Design a diagnostic workflow that never leaks secrets, leaves original config files untouched, and retains a rollback path.
- Practice verifying exit codes, stdout/stderr, working directory, and script dependencies yourself.

## 2. "Startup Configuration" Has Multiple Layers

A command-line program normally runs under the influence of several layers:

| Layer | Example | Skipped by `bash --norc`? |
| --- | --- | --- |
| The program itself | `git`, `python`, `npm` | No |
| Shell startup files | `~/.bashrc`, `~/.bash_profile` | Only files within the option's scope |
| Inherited environment variables | `PATH`, `HOME`, `LANG`, `HTTP_PROXY` | **No** |
| Shell lookup state | Aliases/functions/hash table/options | Depends on new spawn and environment |
| Terminal/PTY | `TERM`, whether stdin has a TTY, terminal size | No |
| OS/user session | Privileges, UID, umask, locale, PAM, login policy | Not completely |
| Tool config | `~/.gitconfig`, `.npmrc`, project config | No |
| Filesystem/network | File permissions, DNS, proxy, certificates | No |

~~~mermaid
flowchart TB
    A["Terminal / SSH / CI / parent process"] --> B["Environment, cwd, UID, stdin/stdout/stderr"]
    B --> C["Shell executable + startup mode"]
    C --> D["Startup files / shell options"]
    D --> E["Aliases, functions, PATH command lookup"]
    E --> F["External application"]
    B --> F
    F --> G["Application's own config, OS, network"]
~~~

A command can fail across multiple layers simultaneously. To separate causes, you must know **which factors your test removed and which remain**.

## 3. Baseline, Clean Shell, and Controlled Environment

Separate three diagnostic levels:

| Level | Meaning | Example |
| --- | --- | --- |
| **Baseline** | Current session, with actual config and environment | Failing terminal |
| **Clean startup** | New shell process, skipping certain startup files | `bash --noprofile --norc -i` |
| **Controlled environment** | New shell with explicitly selected environment | `env -i ... /bin/bash --noprofile --norc -c '...'` |

**Clean startup** is not an "absolutely clean" system. **Controlled environment** is also not a security sandbox or container; it controls only passed environment variables while still sharing the same account, filesystem, executables, kernel, and non-shell config sources.

### Drawing the Right Conclusion from a Test

Suppose the exact same test:

- Fails in the normal session.
- Succeeds in a `--noprofile --norc` shell with the caller's environment intact.

This is **suggestive evidence** that the bug relates to startup files or state unique to the old session. It does not yet prove which exact line caused it. Next, verify environment, mode, cwd, command path, and reproduce the change in isolation.

## 4. Three Properties to Distinguish: Which Shell, Login, Interactive

In Bash, these two properties are conceptually independent:

- **Login shell:** started under login-shell rules, with its own group of startup files.
- **Interactive shell:** reads commands in an interactive session, with prompt/job control or matching interactive features.
- **Non-interactive shell:** executes a script or a command string, usually without a prompt.

A shell can be **interactive login**, **interactive non-login**, **non-interactive login**, or **non-interactive non-login**, depending on how it is launched.

### Inspecting the Current Bash

~~~bash
printf 'BASH_VERSION=%s\n' "${BASH_VERSION-unknown}"
printf 'Shell flags=%s\n' "$-"

case $- in
  *i*) printf 'interactive=yes\n' ;;
  *)   printf 'interactive=no\n' ;;
esac

if shopt -q login_shell; then
  printf 'login_shell=yes\n'
else
  printf 'login_shell=no\n'
fi
~~~

- `$-` holds shell option flags; `i` indicates interactive mode in Bash.
- `shopt -q login_shell` checks a Bash `shopt` state.
- `$0` sometimes shows a leading `-` for login shells, yet **you should not rely solely on `$0`** to identify all modes.
- `$SHELL` normally describes the account's configured login shell, **not necessarily the executable of the running process**.

These checks are written for **Bash**, not PowerShell syntax.

## 5. How Does Bash Select Startup Files?

Standard model when Bash is invoked under the name `bash`:

| Bash mode | Startup sources typically read |
| --- | --- |
| **Interactive login** | `/etc/profile`, then **the first existing and readable file** among `~/.bash_profile`, `~/.bash_login`, `~/.profile` |
| **Non-interactive login** | Login shell profile group per Bash rules; also affected by environment |
| **Interactive non-login** | `~/.bashrc`, and on some distros additional system-wide startup conventions |
| **Non-interactive non-login** | File pointed to by `BASH_ENV` if this variable is set and Bash applies corresponding rules |

This is the **default model**, not an exhaustive list of all behaviors: Bash starts differently when invoked as `sh`, in POSIX mode, via remote daemon connections, as a restricted shell, or in certain configurations. Profile files can also **explicitly source other files**.

### Common Source Chain

~~~text
Login Bash
 ├── /etc/profile
 └── first matching file:
     ├── ~/.bash_profile
     ├── ~/.bash_login
     └── ~/.profile

Interactive non-login Bash
 └── ~/.bashrc
~~~

The claim "login Bash always reads all three personal files" is **false** under default reading: Bash tests in order and uses **the first matching file**, rather than running all three sequentially.

### Profiles Commonly Source `.bashrc` Themselves

A `~/.bash_profile` may contain:

~~~bash
if [[ -r "$HOME/.bashrc" ]]; then
  source "$HOME/.bashrc"
fi
~~~

Hence, when a **login shell** shows `~/.bashrc` behavior, Bash did not necessarily read both automatically; the profile file itself **sourced `.bashrc`**. That is why inspecting the config-loading path matters instead of guessing.

## 6. `--noprofile`: Skipping the Login Profile Group

Example creating interactive login Bash while skipping profiles:

~~~bash
bash --noprofile -l -i
~~~

`--noprofile` instructs Bash not to read login-profile startup files such as `/etc/profile` and personal profiles per Bash rules.

**It does not necessarily skip all other configurations.** If Bash is started interactive non-login, `~/.bashrc` is a separate mechanism. Diagnostics is not about memorizing that "one flag cleans everything."

### Checking Mode After Startup

In the new shell:

~~~bash
shopt -q login_shell && printf 'login=yes\n'
case $- in *i*) printf 'interactive=yes\n' ;; esac
~~~

Exit the test shell:

~~~bash
exit
~~~

`exit` closes only the test shell when you spawned a **child shell process** normally. If inside SSH or tmux, know which shell layer you are in before exiting to avoid closing an important session.

## 7. `--norc`: Skipping `~/.bashrc` in Interactive Bash

When diagnosing an interactive shell:

~~~bash
bash --norc -i
~~~

`--norc` prevents Bash from automatically reading `~/.bashrc` along the usual interactive startup path. It **does not turn a login shell into non-login**, and does not necessarily skip profiles if the shell was launched in login mode.

To avoid both sources in a new Bash:

~~~bash
bash --noprofile --norc -i
~~~

This recipe is helpful when a prompt, alias, shell function, or interactive setting breaks.

### `-i` Requests Interactive Mode

`-i` makes Bash operate in interactive mode. If run in a terminal-less pipeline/CI, you may see messages about no job control access or inability to set process group.

**Do not use `-i` to test automated scripts in headless environments** just to skip config. For automated tests, normally use **non-interactive `-c`** and pass inputs explicitly.

## 8. `-c` and Non-Interactive Shells

Running a command string:

~~~bash
bash --noprofile --norc -c 'printf "hello\n"'
~~~

Bash runs the command and exits. This is convenient for repeatable tests and creates no prompt for user input.

Yet note a key point: **for non-interactive Bash, `BASH_ENV` can be used to read a startup file**. `--noprofile` and `--norc` do not promise to disable `BASH_ENV` in all such modes.

### Comparing Two Tests

~~~bash
bash --noprofile --norc -i
~~~

and:

~~~bash
bash --noprofile --norc -c 'printf "ready\n"'
~~~

They differ at least in **interactive state**, stdin/TTY handling, and how startup sources apply. Compare using **the exact mode you need to reproduce**; do not conclude an interactive prompt is healthy just because `-c` succeeded.

## 9. `BASH_ENV`: A Config-Loading Path That `--norc` Does Not Replace

In ordinary non-interactive Bash, if `BASH_ENV` is set, Bash expands its value to a startup file path and reads it per Bash rules. It **does not use `PATH` to locate the file** specified by `BASH_ENV`.

Example showing the inherited value:

~~~bash
printf 'BASH_ENV=%s\n' "${BASH_ENV-<unset>}"
~~~

If `BASH_ENV` points to a file containing function definitions, `bash -c`/script shells can see those changes even though `~/.bashrc` was never read.

### Controlled Test

~~~bash
env -u BASH_ENV bash --noprofile --norc -c \
  'printf "Non-interactive Bash without BASH_ENV\n"'
~~~

`env -u BASH_ENV` asks the `env` utility to strip that variable from the **child program's** environment. Other variables remain inherited; this is not yet a fully controlled environment.

### Never Source Arbitrary `BASH_ENV` Paths

`BASH_ENV` can point to a file containing **executable shell code**. If the environment originates from an untrusted source, spawning a new Bash without filtering variables can execute unintended commands with the current user's privileges.

This is one reason `env -i` matters when testing minimal shell behavior.

## 10. `--rcfile`: Swapping the RC File for a Chosen Test File

When testing *a specific interactive config file*, Bash supports `--rcfile` (or `--init-file`) in applicable contexts:

~~~bash
bash --noprofile --rcfile '/path/to/test-bashrc' -i
~~~

This instructs interactive Bash to read a specified rc file instead of the default `~/.bashrc`. `/path/to/test-bashrc` is a placeholder: replace it with a **test file you created and trust**.

### Why Use a Test RC File?

- No need to edit your active `~/.bashrc`.
- Easy to trim config lines to isolate the offending line.
- Same diagnostic case can be repeated.
- Does not directly affect the working terminal when spawned as a child shell.

If the goal is **reading no rc file at all**, use `--norc` rather than `--rcfile` with an arbitrary unverified path.

### Do Not Confuse `--rcfile` with Profiles

`--rcfile` mainly replaces the rc source for interactive Bash per option contract; it does not remove login profiles automatically. That is why the example combines `--noprofile` when excluding the login profile group.

## 11. `env -i`: Controlling Inherited Environment Variables

On systems where `env` supports `-i`, you can launch a new process with an **initially empty environment**, then supply only a chosen set of variables.

Typical **non-interactive** test on Linux/Unix-like systems:

~~~bash
env -i \
  HOME="$HOME" \
  PATH='/usr/bin:/bin' \
  LANG=C \
  /bin/bash --noprofile --norc -c '
    printf "HOME=%s\n" "$HOME"
    printf "PATH=%s\n" "$PATH"
    printf "LANG=%s\n" "$LANG"
    printf "BASH_ENV=%s\n" "${BASH_ENV-<unset>}"
  '
~~~

Because `env -i` strips the parent's environment, variables such as `BASH_ENV`, `CDPATH`, `GLOBIGNORE`, or others that influence shell behavior appear only if re-added elsewhere.

### Why Still Declare `HOME` and `PATH`?

- `HOME` may be used by tools to locate user configs/caches; leaving it empty can create **an unrelated new error**.
- `PATH` is required for command lookup of executables not invoked by absolute path.
- `LANG=C` gives a simple locale for many text tests, yet also **changes Unicode and sorting behavior** compared to baseline.

Choose an environment **small enough to isolate**, yet **complete enough for the test to be meaningful**. There is no single minimal variable set right for every program.

### Do Not Turn `env -i` into a Sandbox

The process still runs with the current machine's user privileges, filesystem, working directory, network, and kernel. It still reads **application** configs if the program looks up config files itself. Isolating resources/security requires mechanisms like containers, permission boundaries, or VMs per policy.

## 12. Interactive Clean Shell: Usable, Yet Requires a PTY

In a Unix-like terminal with a TTY, you can test:

~~~bash
env -i \
  HOME="$HOME" \
  PATH='/usr/bin:/bin' \
  TERM="${TERM:-dumb}" \
  LANG=C \
  /bin/bash --noprofile --norc -i
~~~

Then run a diagnostic command and `exit` back to the old shell.

**Why pass `TERM`?** Interactive tools can rely on terminal capabilities. If `TERM` is unset, some TUI apps or readline/formatting behave differently. Yet an inherited `TERM` might not match the host's terminfo, so observe results carefully.

### When Is `-i` Unsuitable?

- CI jobs without an allocated PTY.
- Scripts run from task schedulers.
- Default SSH remote commands without a terminal.
- Pipeline commands whose stdin/stdout are files or pipes.

In these cases, prefer **non-interactive** checks:

~~~bash
env -i HOME="$HOME" PATH='/usr/bin:/bin' \
  /bin/bash --noprofile --norc -c 'type -a printf'
~~~

### Do Not Hardcode `/bin/bash` Across All Environments

On some hosts Bash may reside at a different path. Testing must identify the exact executable; on Unix, inspect `command -v bash` first and use a **verified path**. `/bin/bash` here is a common example, not an absolute portable rule.

## 13. Which Isolation Level Answers Which Question?

| Test | Startup files | Environment | Question tested |
| --- | --- | --- | --- |
| Current terminal | May have read multiple files | Inherited and modified | Does the bug reproduce in the normal session? |
| `bash --noprofile --norc -i` | Skips login/interactive rc per mode | **Still inherited** | Is it related to startup files/old session state? |
| `env -u BASH_ENV bash ... -c` | Avoids `BASH_ENV` specifically | Other variables remain | Does `BASH_ENV` contribute to the non-interactive bug? |
| `env -i ... bash --noprofile --norc -c` | Controls startup and env | Only supplied variables | Is it related to parent environment? |
| `bash --noprofile --rcfile FILE -i` | One test rc file | Still inherited | Which group of config lines causes the difference? |
| Separate container/VM | Per image/config | Per config | Do filesystem/OS/tool versions also need isolation? |

**A clean test is valid only when other conditions match as closely as possible**: same working directory, same interpreter version, same inputs, user privileges, and binary when hunting startup config bugs.

## 14. Command Lookup: Same Command Name Running Something Else

An easily missed bug: in a normal session, you type `python` or `git`, yet the shell **does not necessarily run the executable** you think.

Bash has several command types:

- Aliases, typically in interactive sessions.
- Functions, defined in rc files or imported from environment.
- Shell builtins.
- Executables located via `PATH`.
- Commands whose pathnames were cached by the shell in its hash table.

Check a command name:

~~~bash
type -a git
command -v git
type -P git
~~~

| Command | Question it answers |
| --- | --- |
| `type -a NAME` | Which resolutions does Bash find? |
| `command -v NAME` | How is the name resolved by command lookup? |
| `type -P NAME` | Is there an executable file on `PATH` per Bash rules? |
| `alias NAME` | Is there an alias with this name? |
| `declare -F NAME` | Is there a defined Bash function? |
| `hash` | Which executable locations has the shell cached? |

### Comparing Normal Shell vs Clean Shell

In a normal terminal:

~~~bash
type -a git
~~~

Then spawn a test Bash:

~~~bash
bash --noprofile --norc -i
type -a git
exit
~~~

If results differ, inspect **aliases/functions/`PATH`** in both environments before concluding the executable is broken.

### Bash's Hash Table

Right after altering `PATH` or swapping an executable during installation, Bash may still remember the old location. In a shell needing a refresh:

~~~bash
hash -r
~~~

`hash -r` clears cached command locations in the **current shell**, without touching the filesystem or configs. It is not a fix for every "command not found" error: still verify `PATH` and actual execute permissions.

## 15. Exported Functions and Special Shell Variables

A new Bash process can inherit **exported functions** from its parent when Bash accepts function imports through the environment:

~~~bash
sample_helper() {
  printf 'helper in caller\n'
}

export -f sample_helper

bash --noprofile --norc -c 'type sample_helper'
~~~

This demonstrates: **skipping rc files does not mean eliminating functions passed via the environment**. For controlled environments, `env -i` is often necessary.

### Variables Worth Checking

| Variable / group | Why it can affect tests |
| --- | --- |
| `PATH` | Determines which executable is found and search order |
| `HOME` | Location of many user configs, caches, and shell profiles |
| `BASH_ENV` | Loads code for non-interactive Bash |
| `ENV` | Can participate in startup for certain POSIX shells/modes |
| `BASHOPTS` / `SHELLOPTS` | Bash can inherit shell options per its rules |
| `CDPATH` | Affects `cd` with relative paths conditionally |
| `GLOBIGNORE` | Alters pathname expansion in applicable cases |
| `IFS` | Involved in word splitting/read per shell rules |
| `PROMPT_COMMAND` / `PS1` | Behavior/prompt of interactive shells |
| `INPUTRC` | Can point to GNU Readline config |
| `LANG` / `LC_*` | Locale, sorting/case/character formatting |
| `TERM` | Terminal capabilities |
| `HTTP_PROXY`/`HTTPS_PROXY`/`NO_PROXY` | Proxy configuration for programs |
| `TMPDIR` | Temp file location, permissions, and storage space |

**Not all variables are accepted/expanded identically across every Bash version or mode.** Some shells handle sensitive variables specially to reduce risk; rely on observed behavior and docs for the actual interpreter.

### Avoid Printing the Entire Environment to Logs

~~~bash
# Observe only the needed variables:
printf 'PATH=%s\n' "$PATH"
printf 'BASH_ENV=%s\n' "${BASH_ENV-<unset>}"
printf 'TERM=%s\n' "${TERM-<unset>}"
~~~

Unfiltered `env` or `printenv` can expose tokens, passwords, service addresses, and secrets in CI. Log only info needed for diagnostics; redact sensitive data before sharing.

## 16. A "Clean" `PATH` Can Still Invoke the Wrong Executable

Example:

~~~bash
env -i HOME="$HOME" PATH='/usr/bin:/bin' \
  /bin/bash --noprofile --norc -c 'command -v python3'
~~~

If Python is installed in `/usr/local/bin`, a virtualenv, or a user directory, the command may **fail to find `python3`**. That does not prove Python is broken; you **changed `PATH`** in the test.

### Comparing Two Strategies

**Keep caller's `PATH`, skip profiles:**

~~~bash
env -u BASH_ENV bash --noprofile --norc -c 'command -v python3'
~~~

**Enforce a fixed `PATH`:**

~~~bash
env -i HOME="$HOME" PATH='/usr/bin:/bin' \
  /bin/bash --noprofile --norc -c 'command -v python3'
~~~

These two tests ask **different questions**:

1. Keeping `PATH`, does the tool run without startup files?
2. With a strictly controlled `PATH`, which binary gets selected?

To test the **exact executable**, use a verified path:

~~~bash
type -a python3
~~~

And in the actual test invoke the matching **absolute executable path**. Never add an untrusted directory to the front of `PATH` just to make a test pass.

### Virtual Environments and Toolchain Managers

Python virtualenvs, Node version managers, language SDK managers, and CLI plugins often actively modify `PATH` in rc/profiles. Clean shells skip that activation logic, so the executable "disappearing" is expected.

**Proper conclusion:** the tool may depend on normal shell config/activation, not necessarily a broken install or binary.

## 17. Aliases/Functions: Inspect Before Disabling

Suppose `~/.bashrc` contains:

~~~bash
alias ll='ls -alF'
~~~

In an interactive shell, `ll` works; in non-interactive `bash -c 'll'`, that alias normally does not exist.

Check:

~~~bash
alias ll
type -a ll
~~~

Do not assume a script using `ll` is portable. Automated scripts should invoke commands with stable contracts, such as:

~~~bash
ls -al
~~~

Aliases are designed for **interactive convenience**, not as a dependency API for production scripts.

### Functions Shadowing Executables

~~~bash
git() {
  printf 'Calling user wrapper\n' >&2
  command git "$@"
}
~~~

If the caller has this function, `git status` behaves differently from a clean shell. Only after identifying the wrapper can you judge whether the real software or the wrapper is broken.

### Do Not Blindly Run Bulk `unset -f`

Some functions may be mandatory administrative mechanisms or provide useful workflows. During diagnostics, prefer a **separate child shell** for comparison instead of mutating your active terminal's state.

## 18. Locale, Terminal, and I/O Are Also Test Conditions

A program can behave differently depending on locale:

~~~bash
printf 'LANG=%s\n' "${LANG-}"
printf 'LC_ALL=%s\n' "${LC_ALL-}"
printf 'TERM=%s\n' "${TERM-}"
~~~

With `LANG=C`, sort order, case mapping, or byte handling can differ from the UTF-8 locale users rely on daily. Never conclude "the clean shell fixed the Unicode bug" when you accidentally **changed the locale**.

### Is There a TTY?

~~~bash
if [[ -t 0 ]]; then
  printf 'stdin is a terminal\n'
else
  printf 'stdin is not attached to a terminal\n'
fi

if [[ -t 1 ]]; then
  printf 'stdout is a terminal\n'
else
  printf 'stdout is not attached to a terminal\n'
fi
~~~

Some CLIs auto-enable colors, progress bars, password prompts, or line buffering when stdout/stdin is attached to a TTY.

### Fair Comparison

If a bug occurs in an interactive UTF-8 terminal, use a clean interactive Bash **in the same terminal** with matching locale for the first test. Only afterward change `LANG=C` or switch to non-interactive mode to identify which variable caused the difference.

## 19. Working Directory, `umask`, and Privileges

A new shell spawned by a process normally **inherits current working directory and certain process attributes**, regardless of whether startup files are skipped.

Check:

~~~bash
printf 'PWD=%s\n' "$PWD"
pwd -P
umask
id
~~~

- `pwd -P` returns the physical directory per shell mechanism.
- `PWD` is a shell variable that may hold a logical path.
- `umask` governs permission bits for newly created files, not solely a "bashrc setting."
- `id` displays user/group per OS where the utility exists.

Note: `umask` and UID/privileges can be inherited from the parent or set by login/session managers. `--noprofile --norc` **does not reset them to system defaults**.

### `cd` Can Be Affected by `CDPATH`

If an error appears only when running:

~~~bash
cd project
~~~

check:

~~~bash
printf 'CDPATH=%s\n' "${CDPATH-<unset>}"
~~~

A configured `CDPATH` can cause Bash to locate a directory elsewhere for eligible relative paths. In scripts, specify paths explicitly, quote them, and check `cd ... || exit`; never assume a clean shell has identical `PATH`/cwd.

## 20. Capturing Minimal State for Intentional Comparison

Instead of saving the entire environment containing secrets, create an observation set capturing **only relevant properties**:

~~~bash
printf 'Bash=%s\n' "${BASH_VERSION-<not Bash>}"
printf 'FLAGS=%s\n' "$-"
printf 'PWD=%s\n' "$PWD"
printf 'HOME=%s\n' "${HOME-}"
printf 'PATH=%s\n' "$PATH"
printf 'TERM=%s\n' "${TERM-}"
printf 'LANG=%s\n' "${LANG-}"
printf 'BASH_ENV=%s\n' "${BASH_ENV-<unset>}"

type -a git
~~~

Repeat the exact same commands in:

1. Normal terminal.
2. Child Bash skipping rc/profiles.
3. Controlled environment if needed.

### Why Not Diff Output Arbitrarily?

Two sessions can differ in prompts, terminal width, and unrelated command ordering. To find the fault source, prioritize data **that directly affects the failing command**.

If diffing outputs, store them in a test directory and **strip secrets** first. Data like absolute user home paths, environment tokens, or infrastructure addresses can still be sensitive.

## 21. Saving Stdout, Stderr, and Exit Codes Separately

When testing a command, merely checking "did the screen show an error?" is often insufficient.

Example in a test directory:

~~~bash
bash --noprofile --norc -c 'printf "value\n"; printf "note\n" >&2' \
  > './clean.stdout' \
  2> './clean.stderr'
rc=$?

printf 'rc=%s\n' "$rc"
~~~

- `stdout` holds success data.
- `stderr` carries diagnostics.
- `rc` is the exit status of the **just-completed Bash process**.
- Redirection `>` overwrites same-named files; use only in a safe test location.

### Comparing Against a Matching Baseline Test

~~~bash
bash -c 'printf "value\n"; printf "note\n" >&2' \
  > './baseline.stdout' \
  2> './baseline.stderr'
baseline_rc=$?
~~~

Remember: both `bash -c` calls are **non-interactive**. If the real bug comes from `~/.bashrc` in an interactive terminal, these two commands may not reproduce it. To test rc files, use an **interactive child shell** or a test rcfile in the matching mode.

### Do Not Capture Exit Status Too Late

~~~bash
some-command
rc=$?
printf 'rc=%s\n' "$rc"
~~~

Assign `rc=$?` immediately after the command under test. Later commands update `$?`; notably in Bash pipelines, default status comes from the last command unless `pipefail` is enabled.

## 22. Isolation Method: Change One Variable at a Time

Suppose a CLI unexpectedly invokes the wrong executable. A safe diagnostic sequence:

1. Record shell name, login/interactive mode, and version.
2. Record `type -a cli`, `command -v cli`, and `PATH` in baseline.
3. Open a child Bash `--noprofile --norc` with **`PATH` preserved**.
4. Re-run with the exact same input, cwd, and interpreter.
5. If the bug disappears, inspect aliases/functions/options/rc files.
6. If it persists, test a controlled environment with `env -i`.
7. Only after spotting a suspect factor, change **one variable** to confirm.
8. Keep exit code/stdout/stderr records for comparison.

### Why Not Change Multiple Factors at Once?

If you simultaneously:

- Delete `~/.bashrc`.
- Change `PATH`.
- Switch interpreter from Bash to `sh`.
- Switch locale to `C`.
- Run with `sudo`.

and the bug disappears, **you do not know which factor changed behavior**. You may even introduce new security/permission issues. A good test tests **one clear hypothesis**.

## 23. Finding the Offending Line Using a Test RC File Instead of Editing the Original

Suppose you suspect settings in `~/.bashrc`. Never delete the original file or comment out blocks en masse in your working session.

Safer approach:

1. Create a copy **in a dedicated test directory with proper permissions**.
2. Use `bash --noprofile --rcfile FILE -i` to test the copy.
3. Trim config lines in the **copy** and re-test.
4. Keep bisecting groups until you find the minimal snippet reproducing the error.
5. Verify once more by placing just that snippet into a small test file.
6. Propose editing the original file only after understanding **why** that snippet failed and keeping a backup.

Example preparing an rc copy **only when `~/.bashrc` exists and is readable**:

~~~bash
test_dir=$(mktemp -d) || exit 1
printf 'Test directory: %s\n' "$test_dir"

# Copy only if ~/.bashrc exists and is readable.
if [[ -r "$HOME/.bashrc" ]]; then
  cp -- "$HOME/.bashrc" "$test_dir/bashrc.candidate"
fi
~~~

This is only the **test-file preparation step**; edits to the candidate file and directory cleanup must be done intentionally, never running `rm -rf` blindly on unverified paths.

### Warning: Loading a Test File Still Executes Code

A copy of `~/.bashrc` can:

- Source other files via absolute paths.
- Read or write files in `HOME`.
- Invoke network/unavailable tools.
- Alter permissions or environment in the child process.
- Contain secrets or untrusted code.

Hence, **a test rcfile is not a sandbox**. Inspect source files and expected effects before running; for untrusted code, run only inside a policy-restricted environment.

## 24. Bisecting Configuration to Find the Culprit

Suppose a test rc copy has 16 relatively independent command groups:

~~~text
Groups 1–4: aliases
Groups 5–8: PATH and version managers
Groups 9–12: prompt and completions
Groups 13–16: terminal/colors
~~~

Diagnostic strategy:

1. Create a candidate containing only groups 1–8; test whether the bug appears.
2. If yes, test groups 1–4; if no, test groups 9–16.
3. Repeat until you isolate the small snippet.
4. Reproduce the bug with **only that small snippet enabled**.
5. Check whether there is an **interaction between two snippets**.

**Limitation:** Naive bisection can miss order-dependent bugs or two-part interactions where one group defines a variable and another consumes it. Preserve dependencies and **required order** so tests stay meaningful.

### Never Edit the Original File While Bisecting

Every step should use a copy or differently named test config. Once the bug is identified, apply a reviewed/backed-up fix rather than mass-deleting unfamiliar config sections.

## 25. Startup Tracing: Useful Yet Easy to Leak Secrets

Bash provides xtrace to observe commands as they execute:

~~~bash
set -x
printf 'Diagnostic sample\n'
set +x
~~~

Using this in a test child shell helps pinpoint which statement alters `PATH` or calls a program. However, `set -x` can write **arguments, expanded variables, URLs with tokens, or secrets** to stderr.

### Do Not Enable Xtrace Across Entire Profiles on Shared Machines

Avoid saving traces of a profile containing credentials, SSH agents, token managers, or key material. If tracing is strictly needed:

- Use a **vetted test file** that prints no secrets.
- Scope it strictly to the suspected section.
- Run in an environment with restricted log access.
- Clean up traces per retention policy.
- Turn off `set -x` promptly.
- Never paste raw trace files into issues/chats without redaction.

### Non-Interactive Tracing Can Mislead

A command such as:

~~~bash
bash -x -c 'printf "ready\n"'
~~~

traces only the **non-interactive command** execution path; it does not prove rc files meant for interactive shells ran. Select the right mode first before enabling tracing.

## 26. Startup Scripts Polluting Automation Stdout

If a startup file read in a non-interactive context contains:

~~~bash
printf 'Welcome to my shell\n'
~~~

then a script expected to print strictly JSON:

~~~bash
bash -c 'printf "%s\n" "{\"ok\":true}"'
~~~

can have a **non-JSON line** at the start of output when `BASH_ENV` or another loading path runs startup code during that command.

This is why:

- Avoid printing messages to **stdout** from startup files that may be loaded in machine-read environments.
- Route needed diagnostic logs to stderr and enable only when explicitly requested.
- Run prompt/completion sections only in **interactive shells**.

Common guard pattern in `~/.bashrc`:

~~~bash
case $- in
  *i*) ;;
  *) return ;;
esac
~~~

This guard is typically used when the file **is sourced** to return early in non-interactive contexts. Yet top-level `return` is valid only when the file is being **sourced in a suitable context**; never copy it into a standalone executable script expecting the same behavior.

### Another Mistake: Invoking Interactive Programs from Profiles

A `read -p`, GUI launch, or blocking network check on shell startup can **hang** SSH remote commands, new terminals, or CI. Never wait for input or run slow tasks on startup paths without explicit conditions/timeouts.

## 27. External Application Config Is Not Disabled by Bash `--norc`

A clean Bash still invokes Git, npm, Python, or other programs that carry their own configs:

~~~bash
bash --noprofile --norc -c 'git --version'
~~~

This may work, yet:

~~~bash
bash --noprofile --norc -c 'git config --list'
~~~

still reads Git configs from **system/global/local config** per Git's rules, because `--norc` governs only **Bash startup files**, not Git configuration.

Similarly:

- Node/npm has `.npmrc` and its own environment variables.
- Python has virtualenvs, site packages, interpreter flags, and project config.
- Java has `JAVA_TOOL_OPTIONS`, versions/toolchains, and build tool config.
- Cloud CLIs have profiles/credential stores.
- SSH clients have config/`known_hosts`/agent state.
- Other tools have their own caches or configuration registries.

**Clean-shell testing isolates one layer of configuration**, not replacing full investigation of a program's startup/runtime path.

## 28. PowerShell Has Profiles and Startup Modes Different from Bash

PowerShell uses **profile scripts** to configure sessions per user and host. They do not use `~/.bashrc` and do not follow how Bash picks `~/.bash_profile`/`BASH_ENV`.

In PowerShell, inspect the current session:

~~~powershell
$PSVersionTable.PSVersion
$PSVersionTable.PSEdition
$Host.Name
$PROFILE
~~~

This info determines:

- Whether you are running **PowerShell 7+ (`pwsh`)** or Windows PowerShell 5.1.
- Whether the host is console or another host such as VS Code.
- Which PowerShell profile paths may be used.

### Different Shell Executables

| Name | Usually is |
| --- | --- |
| `pwsh` / `pwsh.exe` | Modern cross-platform PowerShell |
| `powershell.exe` | Windows PowerShell 5.1 on Windows |
| `bash` | GNU Bash |
| `sh` | System POSIX-compatible shell, not guaranteed to be Bash |

**Do not mix options** across shells: `--noprofile --norc` belongs to Bash; `-NoProfile` belongs to PowerShell. Sharing the word "profile" does not create identical semantics.

## 29. `pwsh -NoProfile`: Skipping PowerShell Profile Scripts

From a shell where PowerShell is installed:

~~~powershell
pwsh -NoProfile
~~~

This opens a new PowerShell process and **skips running profile scripts** per startup option contract. For an automated test:

~~~powershell
pwsh -NoProfile -NonInteractive -Command '$PSVersionTable.PSVersion.ToString()'
~~~

- `-NoProfile`: skips loading PowerShell profiles as usual.
- `-NonInteractive`: prevents operations requiring interactive input per PowerShell host contract; does not mean wiping the environment.
- `-Command`: executes the command and usually exits.
- `-NoLogo`, if used, controls only banner display, not configuration isolation.
- `-NoExit`, if used, keeps the session open where applicable, useful for debugging yet not a "cleaning" option.

### Windows PowerShell 5.1

On Windows, the matching executable is:

~~~powershell
powershell.exe -NoProfile -NonInteractive -Command '$PSVersionTable.PSVersion.ToString()'
~~~

Pick the interpreter matching the failing environment. If a project runs Windows PowerShell 5.1 in production, testing with `pwsh` 7+ can differ in cmdlets, modules, .NET runtime, native argument passing, or policy.

### `-NoProfile` Is Not a Completely Clean Environment

Even a new PowerShell with `-NoProfile` can still inherit:

- `$env:PATH`, `$env:HOME`, or system/user variables.
- Working directory/identity per process creation.
- Built-in cmdlets and available modules.
- External executable configs.
- Session/container policies, permissions, and network settings.

**Right conclusion:** `-NoProfile` tests the impact of **PowerShell profile scripts**, not a button erasing all environmental state.

## 30. Four Profile Locations in PowerShell

PowerShell has four standard profile scopes:

~~~powershell
$PROFILE.AllUsersAllHosts
$PROFILE.AllUsersCurrentHost
$PROFILE.CurrentUserAllHosts
$PROFILE.CurrentUserCurrentHost
~~~

| Scope | Target |
| --- | --- |
| AllUsersAllHosts | Applies per PowerShell rules to all users and hosts |
| AllUsersCurrentHost | All users, current host only |
| CurrentUserAllHosts | Current user, all hosts |
| CurrentUserCurrentHost | Current user and current host |

`$PROFILE` normally corresponds to `CurrentUserCurrentHost` and exposes the scope properties above. Actual paths differ across **Windows PowerShell, PowerShell 7, Windows/Linux/macOS, and hosts**.

### Observing Without Editing Files

~~~powershell
$paths = @(
    $PROFILE.AllUsersAllHosts
    $PROFILE.AllUsersCurrentHost
    $PROFILE.CurrentUserAllHosts
    $PROFILE.CurrentUserCurrentHost
)

$paths | ForEach-Object {
    [pscustomobject]@{
        Path = $_
        Exists = Test-Path -LiteralPath $_
    }
}
~~~

A file **not existing** is normal. Never create or delete it solely because the path appears in `$PROFILE`.

### `$PROFILE` Can Still Exist in a `-NoProfile` Session

Skipping profile execution does not remove the variable pointing to profile paths. Inspect `$PROFILE` to know **which files could be used**, not as proof those files **actually executed**.

## 31. How Should "Clean PowerShell Works" Be Interpreted?

For example, a user opens normal PowerShell and `git` behaves strangely. In a new process:

~~~powershell
pwsh -NoProfile -Command 'Get-Command git -All'
~~~

If behavior differs, the profile may have:

- Defined a function named `git`.
- Added an alias or wrapper.
- Altered `PATH`.
- Loaded a module with a colliding command name.
- Altered environment variables or session options.
- Changed working directory, preference variables, or formatting data.

To pinpoint the cause, inspect from the normal session:

~~~powershell
Get-Command git -All |
    Select-Object CommandType, Name, Source, Definition

$env:PATH
Get-Location
~~~

### Explicitly Finding Native Executables

~~~powershell
Get-Command git -CommandType Application -ErrorAction SilentlyContinue
~~~

`Get-Command` finds commands that may include aliases/functions/cmdlets/scripts/native executables. The first result is not always the `git.exe`/`git` binary you expect.

### Module Auto-Loading

PowerShell has module discovery/auto-loading under its own rules and preferences. **`-NoProfile` does not automatically disable all module auto-loading**.

Inspect currently loaded modules:

~~~powershell
Get-Module
~~~

And discoverable modules:

~~~powershell
Get-Module -ListAvailable
~~~

Do not conclude a module is already loaded merely because `-ListAvailable` lists it.

## 32. PowerShell Environment Is Not Erased by `-NoProfile`

In the current session:

~~~powershell
$env:PATH
$env:TEMP
$env:HOME
$env:LANG
~~~

Variables may be empty/absent depending on OS. Safely capture the parts needed for inspection:

~~~powershell
[pscustomobject]@{
    Version = $PSVersionTable.PSVersion.ToString()
    Host = $Host.Name
    Cwd = (Get-Location).Path
    PathEntryCount = @(
        $env:PATH -split [IO.Path]::PathSeparator
    ).Count
}
~~~

Using `[IO.Path]::PathSeparator` splits `PATH` according to OS rather than assuming Windows `;` or Unix `:`.

### Never Print All of `Env:` Indiscriminately

~~~powershell
# Do not send directly to public logs:
# Get-ChildItem Env:
~~~

The environment can contain tokens, passwords, connection strings, and internal identifiers. Fetch only allowlisted keys needed for diagnosis; mask sensitive values.

### An "Empty" Environment for PowerShell?

On Unix, `env -i` can launch `pwsh` with selected variables, yet the PowerShell/.NET runtime and child tools may need `HOME`, locale, certificate configs, or `PATH`. **There is no single portable `env -i ... pwsh` command** across all machines.

On Windows, constructing a process with a custom environment depends on APIs/PowerShell session/host. Never use `setx`, Registry edits, or `[Environment]::SetEnvironmentVariable(...,'Machine')` to "reset" system-wide variables just to diagnose one child process.

## 33. Minimal PowerShell Test with a Rollback Path

A low-side-effect method:

1. Open a new `pwsh -NoProfile` process.
2. Record version, host, cwd, and `PATH`.
3. Run a single small test.
4. Inspect `Get-Command` and modules if needed.
5. Exit the test process with `exit`.
6. Compare against the normal session without editing original `$PROFILE`.
7. If suspecting the profile, test a **trusted candidate file** in an isolated process or read the relevant logic, avoiding dot-sourcing arbitrary data.

~~~powershell
pwsh -NoProfile -Command 'Get-Command Get-Item; Get-Location'
~~~

With native commands:

~~~powershell
pwsh -NoProfile -Command '& git --version; $code = $LASTEXITCODE; Write-Output "exit=$code"'
~~~

**Note:** This syntax is shown for a PowerShell caller. When invoking from Bash, handle outer shell quoting and `$` differently; wrap PowerShell code in Bash single quotes where appropriate to stop Bash from expanding variables.

### Exit Status of Shell Commands

For `pwsh -Command`, the PowerShell process's exit code depends on results/`exit` and session rules. Do not infer from a `Write-Output` object that a native executable succeeded; when precision is needed, **explicitly run `exit $LASTEXITCODE`** inside the command string right after the native command.

~~~powershell
pwsh -NoProfile -Command '& git --version; exit $LASTEXITCODE'
~~~

In CI, callers inspect the exit status of the **`pwsh` process**, not just text output.

## 34. `-NoProfile` and `-NonInteractive` Solve Two Different Problems

Some programs prompt for input when run automatically:

~~~powershell
Read-Host 'Enter value'
~~~

`-NoProfile` does not prevent scripts from prompting. `-NonInteractive` is used when you want PowerShell not to request interactive input per host contract, usually failing instead of hanging waiting for a user.

### CI Scenario to Consider

~~~powershell
pwsh -NoProfile -NonInteractive -File './check.ps1'
~~~

- `-File` specifies the target script.
- `-NoProfile` skips running profile scripts.
- `-NonInteractive` prevents interactive prompts unsuitable for CI.
- The script can still call a native executable waiting on stdin/network, or enter an infinite loop.
- Using `-NonInteractive` alone does not replace deadlines, retries, logging, and structured exit codes.

With Windows PowerShell 5.1, the matching syntax via `powershell.exe` works on Windows; check the target version and do not assume every cmdlet/PowerShell 7 feature exists.

## 35. Zsh, POSIX `sh`, and Fish Have Different Startup from Bash

If the default shell is **Zsh**, reading Bash guides and editing `~/.bashrc` will not fix the bug. Zsh typically has startup files such as:

- `~/.zshenv`.
- `~/.zprofile`.
- `~/.zshrc`.
- `~/.zlogin`.
- System-wide files depending on platform/configuration.

`zsh -f` is fast-startup mode commonly used to skip reading user startup configs per Zsh rules, yet **does not skip every system-wide file by default**, particularly mandatory system files. `ZDOTDIR` can alter user startup file locations.

### POSIX `sh`

POSIX `sh` and implementations like `dash` are not required to have:

- `--noprofile` / `--norc`.
- `BASH_ENV`.
- `[[ ... ]]`.
- `BASH_SOURCE`.
- Bash arrays and Bash-specific startup behaviors.

The `ENV` variable participates in **interactive** startup of POSIX-like shells per environment rules; never treat `BASH_ENV` as a portable solution across all `sh`.

### Fish Shell

Fish has its own language and configuration, with different statements/conditionals from Bash. Fish versions support flags to reduce/skip config such as `--no-config`; check `fish --help` on the real version before using. Never copy `export PATH=...` or `[[ ... ]]` into Fish expecting it to run like Bash.

**Lesson:** "Clean shell" must be tailored to the **exact interpreter**. A script with `#!/usr/bin/env bash` does not become Bash if you invoke `sh script.sh`; invoking an interpreter directly overrides the shebang.

## 36. SSH, Remote Commands, and Login Shells

When typing:

~~~bash
ssh alice@server.example
~~~

the server-side shell may launch differently from when you invoke:

~~~bash
ssh alice@server.example 'some-command'
~~~

Both differ in **login/interactive/PTY/startup policy** and are also governed by server account configuration.

### Remote Non-Interactive Bash Has Special Branches

Bash has special startup rules when detecting certain remote shell daemon contexts; under specific conditions, non-interactive shells can read `~/.bashrc`. Never rely on "non-interactive reads only `BASH_ENV`" while ignoring **special remote-execution cases**.

### A Clean Child Bash Does Not Undo the Outer Shell

Suppose:

~~~bash
ssh alice@server.example 'bash --noprofile --norc -c "printf ready"'
~~~

Before the child Bash runs, **the shell chosen by the SSH server to execute the remote command** has already started and applied its own policy/startup. Thus, a clean child Bash **does not automatically erase side effects that occurred before it**.

When needing reproducible remote environments:

1. Identify the remote account and configured shell.
2. Check whether a PTY is allocated.
3. Identify the script's real interpreter.
4. Record environment/cwd/user within safe limits.
5. Use explicitly deployed scripts or CI runners per contract.
6. Never edit SSH server config just to test one shell startup bug.

## 37. macOS, WSL, and Terminal Emulators Can Alter Startup

### macOS

Terminal emulators on macOS may choose to open shells as **login shells** depending on app settings. Zsh is normally the default login shell on modern systems, not Bash. A new terminal reads `~/.zprofile`/`~/.zshrc` in applicable cases rather than following the Bash table.

If testing Bash:

~~~bash
bash --noprofile --norc -i
~~~

verify the actual Bash version/tool on the machine. macOS may ship an older system Bash alongside a newer Bash at another path from a package manager.

### WSL

PowerShell/Windows Terminal can launch:

~~~text
Windows Terminal → WSL distro → Linux shell → script
~~~

Environment inside WSL is affected by the distro, login/shell startup, WSL environment variables, and configured Windows/Linux path interoperability. An `env -i` inside WSL does not turn Bash into Windows PowerShell, nor isolate WSL process namespaces from the host in the sense of an independent test VM sandbox.

When a WSL distro shuts down, processes running inside may stop; a clean Bash does not keep jobs alive.

### Terminal Emulators and IDEs

GNOME Terminal, iTerm2, VS Code integrated terminal, Windows Terminal, or remote terminals can:

- Choose login vs non-login shells.
- Inject extra environment variables.
- Run shell integration scripts.
- Change initial working directory.
- Provide different PTYs/terminal dimensions.

Thus, an IDE terminal session and SSH/CI can differ even under the same user and shell executable.

## 38. CI/CD, Containers, and Non-Interactive Startup

In CI or containers, shells typically run **non-interactively**, and commands may be invoked directly by the runner:

~~~bash
bash --noprofile --norc -c 'printf "CI-like test\n"'
~~~

Yet CI runners can:

- Add environment variables and secrets.
- Supply a different cwd.
- Enable shell flags such as `-e`, `-u`, or `pipefail`.
- Select a different interpreter than a developer's terminal.
- Use an image with different tools/versions.
- Run with different UID, permissions, mounts, and network.

### Inspect Options Instead of Guessing

In Bash:

~~~bash
printf 'flags=%s\n' "$-"
set -o
shopt
~~~

`set -o` and `shopt` print extensive state; when comparing outputs, pay attention to interactive mode and version. Do not start with `set -euo pipefail` and assume it is "clean"; that **changes error policy**, potentially creating new behavior.

### `BASH_ENV` in Runners

A runner spawning non-interactive Bash with `BASH_ENV` in the environment can cause startup code to load into every child Bash. When diagnosing reproducibility, consider **filtering `BASH_ENV` in the test process** or launching an appropriate `env -i`. Do not delete this variable at user/system scope before understanding its impact on other workflows.

### A Container Is Not Automatically a Clean Shell

A container image has its own shell rc, environment, entrypoint, working directory, and app configs. If a different image produces different results, first separate **version/runtime/filesystem** from **startup files**. Do not call a new container a "clean shell" if you simultaneously changed the OS and dependencies.

## 39. Decision-Tree Investigation Process

~~~mermaid
flowchart TD
    A["Error in normal session"] --> B["Confirm shell/mode/cwd/input/executable"]
    B --> C["Open new shell, skipping startup files"]
    C --> D{"Does error remain?"}
    D -->|No| E["Compare aliases/functions/rc/profile and mode"]
    D -->|Yes| F["Try controlled environment"]
    F --> G{"Does error remain?"}
    G -->|No| H["Isolate inherited environment variables"]
    G -->|Yes| I["Inspect tool config, binary, OS, permissions, inputs"]
    E --> J["Change one factor, confirm reproduction"]
    H --> J
    I --> J
    J --> K["Fix the right layer, with backup and regression test"]
~~~

### Evidence-Logging Principles

Each test should record clearly:

- **Inputs:** command/argv and data.
- **Interpreter:** Bash version, PowerShell version, mode.
- **Config scope:** baseline, no-startup, or controlled env.
- **Cwd/identity:** directory and execution privileges (without leaking sensitive data).
- **Result:** exit status, stdout, stderr, success condition.
- **Hypothesis:** which factor was removed or added.
- **Finding:** matches or contradicts hypothesis.

Never save an entire secret-bearing environment as a default "diagnostic artifact."

## 40. Synthesis Example: Tracking Down an Alias/Function Bug

Suppose in a normal terminal, `grep` does not filter as expected. You need to distinguish the real executable from a function/alias.

### Step 1: Confirm Baseline

~~~bash
printf 'Shell=%s\n' "${BASH_VERSION-unknown}"
printf 'Mode=%s\n' "$-"
type -a grep
alias grep 2> /dev/null || :
declare -F grep || :
~~~

### Step 2: Spawn a Clean Interactive Test in the Same Terminal

~~~bash
bash --noprofile --norc -i
~~~

In the child:

~~~bash
type -a grep
grep --version
~~~

On some systems like BSD/macOS, `grep --version` may not be supported; on such target machines, use only `type -a grep` or flags actually supported by the tool.

Then:

~~~bash
exit
~~~

### Step 3: If the Difference Lies in the Environment

Create a non-interactive test with an intentional variable set:

~~~bash
env -i HOME="$HOME" PATH='/usr/bin:/bin' \
  /bin/bash --noprofile --norc -c '
    type -a grep
    printf "a\nb\n" | grep a
  '
~~~

Do not run `env -i` if the test requires an executable outside the controlled `PATH` without first identifying its location.

### Step 4: Check Hypothesis

If baseline shows `grep is a function` while clean shell shows `/usr/bin/grep`, suspect a **wrapper function in startup/session**. Locate which file defines it, test inside a candidate rcfile, and only then decide how to fix.

Do not conclude that adding `command grep` always solves every case: alias expansion occurs at parse time, and wrappers can alter inputs/flags. The sustainable fix is **explicit interfaces and command lookup**, not merely adding an "alias-bypass trick."

## 41. Troubleshooting: Symptoms and Diagnostic Plans

| Symptom | Possible reason | Appropriate check |
| --- | --- | --- |
| New Bash terminal errors; clean child does not | `~/.bashrc` or profile/source chain | `--noprofile --norc -i`, candidate rc |
| `bash -c` still loads startup commands | `BASH_ENV` | Inspect `BASH_ENV`, `env -u BASH_ENV` |
| Clean shell cannot find CLI | `PATH` added by shell startup/manager | Compare `PATH`, `type -a`, executable path |
| `git` runs as a function | Wrapper in startup or environment | `type -a git`, `declare -F git` |
| Clean Bash still has strange function | Exported Bash function via environment | `env -i`, check forwarding source |
| Alias works in terminal yet missing in script | Interactive aliases do not apply non-interactively by default | Compare `$-`, `alias`, avoid relying on aliases |
| `ls`/`sort` returns different results | Different locale or implementation | Compare `LANG`/`LC_*`, versions |
| CLI shows no colors in CI | No TTY/different `TERM` | `[[ -t 1 ]]`, terminfo, CI mode |
| `cd` lands in wrong directory | `CDPATH`/`PWD`/relative path | Inspect `CDPATH`, `pwd -P` |
| RC file prints extra lines into JSON | Startup code writes stdout | Use interactive guard, log to stderr |
| RC file hangs SSH remote command | Startup prompts/network or remote-specific Bash | Inspect SSH/server shell, limit blocking startup |
| Clean PowerShell fixes error | PowerShell profile/function/module/path | `pwsh -NoProfile`, `$PROFILE` scopes |
| `-NoProfile` still sees module command | Module discovery/auto-loading | `Get-Command`/`Get-Module` |
| `pwsh` differs from `powershell.exe` | Different version, runtime, modules, compatibility | `$PSVersionTable`, host, tools |
| PowerShell automation gets prompted | Script/cmdlet requests interactive input | `-NonInteractive`, remove prompts per contract |
| IDE terminal differs from SSH | Shell mode/cwd/PTY/env injection differ | Inspect mode and selective environment |
| Clean WSL differs from Windows CLI | OS, paths/runtime/executable rules differ | Inspect execution host and interpreter |
| `bash --norc` still changes `PATH` | Inherited environment, tool self-edits, `BASH_ENV` per mode | Compare controlled env and tool configs |
| Clean shell succeeds yet CI fails | UID/mounts/network/image/tool versions | Inspect exact CI layer, not just startup |
| Test fails under `env -i` | Missing `HOME`/`PATH`/locale or tool runtime env | Add minimal variables one by one |
| Startup trace leaks tokens | `set -x` logs expanded arguments | Narrow trace, redact, secure logs |
| Edits to profile do not show up | Old session did not reload / mode does not read that file | Spawn a **new** shell in right mode; avoid blind sourcing |

## 42. Security and Safety When Investigating Configuration

### Never Modify System-Wide Settings Just to Test

Do not use these actions as initial steps:

- Deleting `~/.bashrc`, `~/.profile`, or application config directories.
- Running `sudo` to "see if the bug disappears" without understanding the privilege-boundary change.
- Writing a new `PATH` into the Registry/system settings to fix one process.
- Running commands disabling execution policy or security controls machine-wide.
- Granting broad permissions on rc files, logs, or test directories.
- Running code in untrusted `BASH_ENV`/rcfiles with elevated privileges.

### Do Not Treat a Minimal Shell as a Security Sandbox

`env -i` and `--noprofile --norc` **do not** reduce UID, file permissions, network capability, Linux capabilities, or system privileges. A malicious executable can still cause harm even when launched "clean."

### Safe Procedure

1. Prefer **child processes** and **test config files**.
2. Pass only necessary environment variables.
3. Never print secrets to stdout/stderr/xtrace.
4. Before altering original configs, save backups/review diffs per procedure.
5. Do not hardcode someone else's home path.
6. Never change default shell or profiles for all users.
7. If errors involve authentication, sensitive resources, or corporate policy, gather minimal evidence and follow proper support channels.
8. After testing, exit child shells/PowerShell; confirm the **original shell** remains intact.

**Diagnostic conclusions must state the exact tested scope**: "skipping bashrc makes the bug vanish" is useful; "all system configs are clean and the app is definitely bug-free" is an unsupported conclusion.

## 43. Practice Exercises with Answers

### Exercise 1 — Login Shell and Interactive Shell

**Question:** Is a Bash login shell guaranteed to be interactive?

**Answer:** No. The two properties are conceptually independent; depending on launch method it can be login non-interactive or login interactive. In Bash, use `shopt -q login_shell` to check login mode and check `i` in `$-` for interactive mode.

### Exercise 2 — Interactive Bash Without Loading Startup RC/Profiles

**Task:** Open an interactive child Bash skipping default profile/rc groups.

**Answer:**

~~~bash
bash --noprofile --norc -i
~~~

Use in a terminal with a suitable PTY. **Inherited environment** still exists; exit the child with `exit` after inspecting.

### Exercise 3 — Non-Interactive Bash

**Task:** Run a `printf` via non-interactive Bash to test a command without opening a prompt.

**Answer:**

~~~bash
bash --noprofile --norc -c 'printf "ready\n"'
~~~

Do not assume `--norc` removes `BASH_ENV` for non-interactive Bash; see Exercise 4.

### Exercise 4 — Avoiding `BASH_ENV` in a Test

**Task:** Strip only `BASH_ENV` from a child Bash's environment and print output.

**Answer:**

~~~bash
env -u BASH_ENV bash --noprofile --norc \
  -c 'printf "hello\n"'
~~~

The command can still inherit `PATH` and other variables. `env -u` depends on supported utilities; check implementations on other environments.

### Exercise 5 — Controlled Environment

**Task:** Create a non-interactive Bash test with caller-specified `HOME` and `PATH`, receiving no other environment variables.

**Answer:**

~~~bash
env -i HOME="$HOME" PATH='/usr/bin:/bin' \
  /bin/bash --noprofile --norc \
  -c 'printf "PATH=%s\n" "$PATH"'
~~~

The example assumes Bash lives at `/bin/bash`. `env -i` is not a sandbox; a controlled `PATH` may cause some executables to disappear.

### Exercise 6 — Why Does a Clean Shell Still Have a Function?

**Scenario:** Child `bash --noprofile --norc -c 'type helper'` still finds `helper` even though the new shell read no rc file.

**Answer:** The function may have been **exported** from the parent Bash and imported via the environment, or defined via another path. Check `export -f` in the parent within appropriate scope, and use `env -i` to determine whether inherited environment is involved.

### Exercise 7 — Clean `PATH` Loses Tools

**Scenario:** `python3` runs in a normal terminal yet is missing in `env -i PATH=/usr/bin:/bin ...`.

**Answer:** This can be expected behavior if Python sits in a virtualenv, `/usr/local/bin`, or an SDK manager path. Compare `type -a python3` and `PATH` rather than concluding the binary is broken.

### Exercise 8 — Command Name Colliding with a Function

**Task:** Check in Bash whether `git` is a function, alias, or executable file.

**Answer:**

~~~bash
type -a git
declare -F git || :
alias git 2> /dev/null || :
type -P git
~~~

`type -P` searches for executables via `PATH`; it does not authenticate the binary's origin.

### Exercise 9 — Bash Hash Table

**Question:** What does `hash -r` do, and does it erase `PATH`?

**Answer:** It clears cached command locations in the **current Bash shell**, without erasing or editing `PATH` or reinstalling binaries. Useful when suspecting a stale command-location cache.

### Exercise 10 — Startup Files in Login Mode

**Question:** Does a Bash login shell automatically read `~/.bash_profile`, `~/.bash_login`, and `~/.profile` all at once?

**Answer:** No. Under standard startup models, Bash locates **the first matching file** in the ordered list. A profile may source `~/.bashrc` or other files itself, so distinguish Bash's automatic file selection from scripts inside the profile invoking other files.

### Exercise 11 — Why Should Profiles Keep an Interactive Guard?

**Scenario:** An rc file is sourced in a non-interactive context and calls a password-prompting program, hanging CI.

**Answer:** Startup code executed an inappropriate interactive action. Restrict prompt/completion commands to the interactive branch, never letting non-interactive shells wait on users. Inside a **sourced** file you can guard using `$-`, yet never copy top-level `return` into standalone executable scripts.

### Exercise 12 — Using a Test RC File

**Task:** Launch interactive Bash with a test rc file instead of the default `~/.bashrc`, while skipping login profiles.

**Answer:**

~~~bash
bash --noprofile --rcfile '/path/to/trusted-test-rc' -i
~~~

The file must exist and be controlled. It contains **executable shell code**, not inert data.

### Exercise 13 — Bisecting Configuration

**Question:** A bug appears when two startup command groups are both enabled, yet disappears when either group runs alone. Why can naive binary search miss it?

**Answer:** Two groups can have order/interaction dependencies: group A sets a variable that group B uses. When testing, preserve dependencies and reproduce **the minimal failing set**, rather than assuming a single isolated line is the culprit.

### Exercise 14 — `BASH_ENV` and Security

**Question:** Why must a `BASH_ENV` from an untrusted source be scrutinized before spawning non-interactive Bash?

**Answer:** Bash can read and execute code from the file pointed to by that variable per startup rules. `--norc` must not be treated as a universal shield; controlling the environment or using `env -i` per policy helps mitigate risk.

### Exercise 15 — Locale

**Scenario:** `sort` outputs a different order after setting `LANG=C` in a clean shell. Does that prove a startup file caused the bug?

**Answer:** No. The locale itself changed sorting/collation behavior. To isolate rc files, keep locale matching baseline in the first test; inspect locale effects separately afterward.

### Exercise 16 — TTY in CI

**Task:** Check whether Bash's stdout is a terminal.

**Answer:**

~~~bash
if [[ -t 1 ]]; then
  printf 'stdout is TTY\n'
else
  printf 'stdout is not TTY\n'
fi
~~~

Do not treat a CLI disabling progress/colors in a pipe as proof that logic changed; it may be TTY detection.

### Exercise 17 — PowerShell Without Loading Profiles

**Task:** Start a new PowerShell 7+ skipping profiles, run one statement, and do not wait interactively.

**Answer:**

~~~powershell
pwsh -NoProfile -NonInteractive -Command '$PSVersionTable.PSVersion'
~~~

This does not remove `$env:PATH` or external application configs.

### Exercise 18 — PowerShell Profile Scopes

**Task:** List the profile paths PowerShell provides for current user and all users.

**Answer:**

~~~powershell
$PROFILE.AllUsersAllHosts
$PROFILE.AllUsersCurrentHost
$PROFILE.CurrentUserAllHosts
$PROFILE.CurrentUserCurrentHost
~~~

Seeing a path does not mean the file exists or was loaded in a `-NoProfile` session.

### Exercise 19 — PowerShell Command Lookup

**Task:** Distinguish a function named `git` from the native executable in PowerShell.

**Answer:**

~~~powershell
Get-Command git -All
Get-Command git -CommandType Application -ErrorAction SilentlyContinue
~~~

`-NoProfile` can remove a profile-defined function, yet module auto-loading or environment can still affect command resolution.

### Exercise 20 — Native Exit Code from a PowerShell Child

**Task:** Run Git from a `pwsh` process skipping profiles and have the child process return Git's exit code.

**Answer:**

~~~powershell
pwsh -NoProfile -Command '& git --version; exit $LASTEXITCODE'
~~~

`$LASTEXITCODE` should be used immediately after the relevant native command. If Git is not found, the command-lookup error must be handled separately; production scripts must actively handle that case.

### Exercise 21 — SSH Remote Command

**Question:** Why does `ssh host 'bash --noprofile --norc -c ...'` not yet prove the entire server-side startup path ran no config files?

**Answer:** Before the child Bash ran, the shell used by the SSH server to execute the remote command may already have started and applied its own startup policy. Distinguish the outer remote shell from the child Bash.

### Exercise 22 — Zsh and Bash

**Question:** Should you use `bash --noprofile --norc` to directly diagnose bugs inside `~/.zshrc`?

**Answer:** Insufficient. Bash and Zsh differ in syntax/startup; use the proper Zsh interpreter and matching clean option such as `zsh -f` when appropriate, while checking system-wide startup files that can still run.

### Exercise 23 — Application's Own Config

**Scenario:** `bash --noprofile --norc` still causes Git to read global config.

**Answer:** Expected: Bash startup flags do not disable Git config. Diagnose **at the right layer**: shell startup, environment, or Git config, without confusing them.

### Exercise 24 — Choosing the Right Test

**Scenario:** An alias appears only in interactive Bash. Should you test with `bash -c` or `bash --noprofile --norc -i` to compare?

**Answer:** Use interactive clean Bash `-i` when comparing alias/prompt issues. `bash -c` is non-interactive by default, so not seeing the alias can simply be mode behavior rather than `--norc`.

### Exercise 25 — Leaking Data While Tracing

**Question:** Should you enable `set -x` for all of `~/.bashrc` and upload the log to a public issue?

**Answer:** No. Tracing can print expanded arguments, tokens, and sensitive variables. Trace only a vetted candidate file or minimal snippet, restrict storage, and redact before sharing.

### Exercise 26 — Trust Level of Clean Shells

**Question:** Does `env -i ... bash --noprofile --norc` lower UID or block the network?

**Answer:** No. It controls environment/startup per shell rules rather than creating a security sandbox. OS identity, filesystem, network, and executables remain separate components requiring control.

## 44. Minimal-Startup Diagnostic Checklist

- [ ] I know whether the actual interpreter is Bash, Zsh, POSIX `sh`, Fish, or PowerShell.
- [ ] I checked shell version and login/interactive/non-interactive mode.
- [ ] I confirmed **under what inputs the bug reproduces in the normal session**.
- [ ] I separated startup files from inherited environment and application configs.
- [ ] I know `--noprofile` and `--norc` target different startup sources.
- [ ] I know `bash -c` differs from `bash -i` in run mode.
- [ ] I did not overlook `BASH_ENV` when checking non-interactive Bash.
- [ ] I know `--rcfile` loads a trusted test file for interactive Bash.
- [ ] I use isolated child shells rather than deleting or editing original profiles arbitrarily.
- [ ] I know `env -i` is not a security sandbox.
- [ ] I identified the minimal `HOME`/`PATH`/`TERM`/`LANG` needed for the test.
- [ ] I did not change multiple factors at once and conclude a single cause.
- [ ] I checked `PATH`, `type -a`, `command -v`, and applicable functions/aliases.
- [ ] I know exported functions can be imported by Bash from the environment.
- [ ] I did not treat finding a command name as proof it is the desired executable version.
- [ ] I checked locale, stdout/stdin TTY, cwd, and permissions when needed.
- [ ] I saved stdout/stderr/exit code separately for evidence-based comparison.
- [ ] I did not enable broad xtrace when commands/profiles hold secrets.
- [ ] I used candidate rc files for bisection instead of mutating original files.
- [ ] I considered dependencies/ordering when bisecting config sections.
- [ ] I remember PowerShell `-NoProfile` does not erase `$env:PATH`.
- [ ] I distinguished `pwsh` from `powershell.exe` and checked `$PSVersionTable`.
- [ ] I know the four `$PROFILE` scopes and do not treat existing paths as loaded profiles.
- [ ] I used `Get-Command` and `Get-Module` to diagnose PowerShell commands/modules.
- [ ] I did not mistake `-NonInteractive` as stopping all blocking native processes automatically.
- [ ] I inspected SSH remote shell, IDE terminal, macOS, and WSL specifics where relevant.
- [ ] I did not alter CI/container policies simply because a bug appeared in the shell.
- [ ] I separated Bash startup from app configs (Git/npm/Python/SSH...).
- [ ] I did not paste full secret-bearing environments into chats or public logs.
- [ ] I did not use `sudo`/Registry/system `PATH` edits as default tests.
- [ ] I recorded conditions of every test and kept conclusions strictly within scope.
- [ ] After diagnosing, I exited child shells and left the original session unchanged.
- [ ] If editing real configs, backups/reviews and regression tests are in place.

## 45. Key Takeaways

**Startup-configuration diagnostics must separate layers properly.** Bash has **login**, **interactive**, and **non-interactive** modes with different startup files; `--noprofile` and `--norc` skip their respective sources, yet **do not automatically clean inherited environment**. For non-interactive Bash, `BASH_ENV` remains a point to inspect. Use `env -i` to construct a controlled environment when appropriate, keeping enough `HOME`, `PATH`, and locale/terminal variables for a meaningful test while remembering it is not a sandbox.

**PowerShell `-NoProfile` solves a similar problem at the profile layer, not a syntax or mechanics clone of Bash.** Profile scopes, module auto-loading, command lookup, and `$env:PATH` still need differentiation. `-NonInteractive` is a policy against interactive prompts, not a guarantee eliminating all blocking tasks or differing environments. When needing a native exit code from a child PowerShell, pass the command status out intentionally.

**The reliable method is hypothesis-driven comparison**: reproduce the bug at baseline → open a new shell skipping startup files → construct a controlled environment if needed → compare relevant variables/commands/state → isolate one factor → confirm with a repeatable test. Avoid immediately editing/deleting original profiles, changing machine-wide privileges or `PATH`, or leaking secrets into traces/logs. If a clean shell still fails, shift to inspecting **runtime, app-specific configs, versions, permissions, filesystem, and network** instead of forcing every cause into "a bashrc bug."

**A good diagnostic report does not just say "the bug vanished when running clean."** It states clearly: *which shell, which mode, which environment, which executable, which command/input, what exit status/stdout/stderr, and what minimal change reproduces the bug*. That turns shell configuration fixes into evidence-based, safe, reviewable changes fit for automation across terminals, SSH, WSL, or CI.
