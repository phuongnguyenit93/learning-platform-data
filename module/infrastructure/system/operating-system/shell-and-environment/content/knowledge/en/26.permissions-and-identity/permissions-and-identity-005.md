# Switching Users and Its Impact on the Environment

## 1. Opening Scenario: The Username Changed, Yet the Command Still Cannot Be Found

Suppose a program runs fine in a personal account's terminal, yet fails when executed under a service account's identity. An operator tries:

```bash
# Diagnostic command models; run only after having the target account
# and official authorization:
# sudo -u service_user id
# sudo -u service_user env
# sudo -iu service_user
```

Why can a command run with a different UID yet still lack the expected `PATH`, `HOME`, modules, credentials, or working directory? Because **switching identity** and **initializing a working environment** are two related yet non-identical actions.

The lesson **"Switching Users and Its Impact on the Environment"** belongs to the **Permissions and Identity** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module. The module teaches mastering the command-line environment, paths, quoting, environment variables, stdin/stdout, pipelines, exit codes, scripts, and contrasting Bash vs. PowerShell for safe, verifiable automation.

**Objectives after this lesson:**

1. Distinguish real/effective user ID, groups, and privileges from `USER`/`LOGNAME`/`HOME`.
2. Explain where environments are **inherited**, **filtered**, **reinitialized**, and **profile-loaded**.
3. Distinguish execution modes `sudo -u`, `sudo -i`, `sudo -s`, `su`, `su -`, and `runuser` on supporting systems.
4. Analyze impacts on `PATH`, `HOME`, `SHELL`, `PWD`, `TMPDIR`, `XDG_RUNTIME_DIR`, and file permissions.
5. Understand corresponding boundaries on Windows with tokens, `runas`, UAC, PowerShell, services, and scheduled tasks.
6. Inspect identity/environment with **read-only** commands instead of self-elevating or editing system configs.
7. Design least-privilege scripts/services/CI with deterministic dependencies and safe logging.

## 2. Three State Layers: Identity, Environment, and Shell Session

A process holds multiple independent types of state:

| Layer | Examples | What does it govern? |
|---|---|---|
| **OS identity/credentials** | UID/EUID, GID, supplementary groups; Windows access token | Which resources are allowed to be read, written, executed |
| **Process environment** | `HOME`, `USER`, `LOGNAME`, `PATH`, `TZ` | Input data for programs; how they locate tools/configs |
| **Shell session/application state** | Current directory, aliases, functions, options, profiles, open handles | How commands are resolved, parsed, and executed |

A `USER=admin` variable in the environment **does not grant admin privileges**. Conversely, a process running with another account's effective UID **is not guaranteed** to have the exact environment of that account's login session.

Therefore, you must check **two kinds of evidence**: actual identity per kernel/token and actual environment inside the **exact failing process**.

## 3. Flow Diagram: How Launchers Intervene Before a Program Runs

```mermaid
flowchart TD
    A["Terminal / SSH / CI / systemd / scheduler"] --> B["Launcher selects user/token"]
    B --> C["Applies permission and group policies"]
    C --> D["Builds or filters environment"]
    D --> E["Selects working directory"]
    E --> F{"Opens a shell?"}
    F -->|"Yes"| G["Login/interactive shell type and startup files"]
    F -->|"No"| H["Executable invoked directly"]
    G --> I["Program receives identity + env + cwd"]
    H --> I
    I --> J["OS checks permissions; app locates configs and dependencies"]
```

This is an **inspection model**, not a guarantee of the exact step ordering across all OSes/launchers. In practice, credentials, groups, PAM sessions, and environment setup can be orchestrated in more complex sequences.

For instance, `sudo` has `sudoers` policy, `su` may use PAM, a service manager sets its own policy, and a container runtime may pick a UID without any login shell at all.

## 4. Switching Identity Is Not Equivalent to Creating a Login Session

When an interactive user opens a terminal, the launcher may set up:

- Home directory, working directory, locale, `PATH`, `SHELL`, and session variables.
- Shell startup files, aliases, and functions.
- Session-related services, user bus, keyring/credential agent, or runtime directories.
- Authentication/authorization state for certain applications.

A command to "run as another user" might **only switch credentials and then exec the program**. It does not mean the full login session, desktop session, DBus, agents, network mounts, or personal settings of the target user have been initialized.

**Do not try to fix missing profiles by blindly sourcing `~/.bashrc`**, especially when running high-privilege commands. Profiles are executable code.

## 5. Linux/Unix: Commands to Inspect Current Identity

Common commands on Unix-like systems:

```bash
id
id -u
id -un
id -g
id -gn
id -G
whoami
```

Typical meanings:

| Command | Observation |
|---|---|
| `id` | User/group IDs of the process, potentially including real/effective and groups |
| `id -u` | Effective UID per GNU coreutils and compatible systems |
| `id -un` | Username corresponding to effective UID |
| `id -g` | Effective GID |
| `id -gn` | Group name corresponding to effective GID |
| `id -G` | List of relevant group IDs |
| `whoami` | Name corresponding to effective user ID in common implementations |

Names are resolved via the **user database/NSS** or equivalent mechanism, not simply by reading `USER`. If a name fails to resolve, the UID can still exist and hold kernel-level permissions even though name output fails.

`id` and `whoami` are observational; they do not require privilege elevation.

## 6. Real UID, Effective UID, and Saved Credentials

Unix systems have fields such as:

- **Real UID (RUID):** source user identity of the process in the Unix model.
- **Effective UID (EUID):** commonly used in file access checks and many operations.
- **Saved set-user-ID:** supports certain EUID transitions per kernel mechanisms.
- **FSUID/FSGID:** on Linux, internal credentials used for filesystem permission checks.

Normally, real and effective UIDs match. With setuid programs or authorization mechanisms, however, they can differ.

```bash
# Read normal UID:
id -u

# On id implementations supporting -r, read real UID:
id -ru
```

`id -u` and `id -ru` do not always differ; in personal shells they are usually identical. **Do not treat `USER` or `$HOME` as proof of which UID is in effect.**

## 7. UID, GID, and Supplementary Groups All Affect Permissions

A process also carries primary/effective group IDs and a list of supplementary groups. A file may allow access via **group membership**, even when the user is not the owner.

```bash
id -g
id -G
id -nG
```

For example, a user switches to a service account yet the program still cannot read a group-protected file because the process's supplementary groups are wrong. Conversely, an accidentally retained supplementary group can grant unwanted extra access.

Depending on the launcher, groups may be initialized from the account database, from the login session, or specified explicitly. **Do not guess a process's group IDs solely from the account named on the command line**; inspect them inside the actual process.

## 8. `id`, `whoami`, and `logname` Do Not Answer the Same Question

`whoami` typically reports the effective user name, whereas `logname` on Unix attempts to retrieve the **original logged-in user** from the login/terminal context when available.

```bash
id -un
whoami

# May not work in CI/containers without a login terminal:
# logname
```

If invoking a command under `sudo`, the effective user may be the target account while the login identity remains associated with the original terminal user. In headless services, `logname` may lack valid data.

Do not use `logname` to make access control decisions; it is an observation tied to the login environment, not a replacement for checking process identity/tokens.

## 9. Environment Is a Snapshot Passed from Parent to Child

On POSIX-like OSes, environment variables are passed to a child upon process creation via exec/launcher mechanisms. The child can alter the environment of **itself and its future children**, but cannot modify the environment of an already-running parent.

```bash
(
  export LESSON_IDENTITY_CONTEXT=from_subshell
  printf 'Subshell variable: %s\n' "$LESSON_IDENTITY_CONTEXT"
)

printf 'Parent variable: <%s>\n' "${LESSON_IDENTITY_CONTEXT-}"
```

This example runs in a subshell to avoid polluting the parent. Which variables `sudo`/`su`/service managers **keep or strip** also depends on policy; they do not simply pass the entire environment intact in all cases.

## 10. `HOME`: Config Lookup Data, Not User Proof

`HOME` is commonly used by applications to find personal files like `~/.config`, cache directories, or shell profiles. Yet **`HOME` is a modifiable environment variable**, not an identity certificate.

```bash
printf 'Effective user: %s\n' "$(id -un)"
printf 'HOME env: <%s>\n' "${HOME-}"
printf 'PWD env: <%s>\n' "${PWD-}"
```

A process with account B's EUID whose `HOME` is still A's home might:

- Attempt to write configs/caches into A's directory and be denied.
- Accidentally read inappropriate data if permissions allow.
- Execute plugins/commands controlled by A if the app loads executables/configs from that path.
- Misinterpret relative/tilde paths.

**Do not "fix" this with `chmod 777` or by copying personal credentials to the target account.** Configure an appropriate environment/working directory via the launcher mechanism.

## 11. `USER` and `LOGNAME` Are Not Authentication Data

`USER` and `LOGNAME` typically describe the account per shell/session conventions, yet they can be:

- Inherited from the original session.
- Updated by the launcher per policy.
- Set to a string different from the actual UID.
- Completely absent in minimal containers/jobs.

An example changing only a **child's environment**, without changing identity:

```bash
USER=someone_else LOGNAME=someone_else sh -c '
  printf "env USER=%s LOGNAME=%s\n" "${USER-}" "${LOGNAME-}"
  id -un
'
```

The final `id -un` line still reflects the child's effective UID. **Do not use `$USER == root` as an authorization or authentication check in scripts.**

## 12. `PATH`: Can Differ When Switching Accounts or Using `sudo`

`PATH` specifies the directories a shell or launcher searches for executables given a **name without a slash**. After an identity switch, `PATH` may:

- Be partially preserved from the caller.
- Be replaced by policy with `secure_path` or a default `PATH`.
- Be reinitialized by a login shell.
- Be further modified by shell startup files.
- Omit `~/.local/bin` or `/usr/local/bin` present in a personal terminal.

```bash
printf 'PATH=<%s>\n' "${PATH-}"
command -v python3 || :
command -v git || :
```

These commands only inspect the current session. When handling privileged programs, **never trust a `PATH` containing directories writable by untrusted users**; use a verified executable path or a minimal policy-defined `PATH`.

## 13. `SHELL` Is Not Necessarily the Shell Actually Parsing Commands

`SHELL` is typically set at login or by a launcher to indicate the account's login shell. This value **does not guarantee the currently executing binary is that shell**.

```bash
printf 'SHELL env: <%s>\n' "${SHELL-}"
printf 'BASH_VERSION (if running in Bash): <%s>\n' "${BASH_VERSION-}"
```

For example, a script running under `/bin/sh` may inherit the parent's `SHELL=/bin/bash`. A process running directly without a shell may still carry `SHELL`.

To determine a script's interpreter, check the **shebang**, launcher command, and actual process executable. Never use `$SHELL` as the sole check deciding script syntax.

## 14. Working Directory and `PWD`: Two Related Yet Distinct States

A process's actual working directory is maintained separately by the kernel. `PWD` is an environment/shell variable describing the working directory, which can be stale or overridden.

```bash
pwd
pwd -P
printf 'PWD env=<%s>\n' "${PWD-}"
```

A command run under another account may **retain the caller's current directory** rather than automatically changing to the target account's home. If that directory is inaccessible under the new credentials, `pwd`, relative paths, or file opens can fail.

**Do not assume "switched to user B" means "currently in `/home/B`".** If a task requires a specific working directory, configure it explicitly in the launcher/service and confirm appropriate path permissions.

## 15. `TMPDIR`, `XDG_RUNTIME_DIR`, and Session-Specific Data

Applications may use per-user temporary/configuration paths:

| Variable/path | Common purpose | Risk on identity switch |
|---|---|---|
| `TMPDIR` | Specifies where to create temp files on Unix for certain libraries/tools | Nonexistent, un-writable, or pointing to an untrusted directory |
| `XDG_RUNTIME_DIR` | Private runtime directory per user/session on XDG-compliant systems | Owner/mode mismatch with new UID; user bus/agent sockets unusable |
| `XDG_CONFIG_HOME` | User config root per XDG | May accidentally read caller's config |
| `XDG_CACHE_HOME` | User cache | Permission error or files written with wrong owner |
| `DBUS_SESSION_BUS_ADDRESS` | User-session bus address when set | Target user may lack a matching session bus |
| `SSH_AUTH_SOCK` | Path to SSH agent socket | Inheriting the socket does not mean target user can use it |

Under the XDG Base Directory Specification, `XDG_RUNTIME_DIR` has strict requirements on ownership, permissions, and session lifecycle; **do not manually set it to `/tmp` or `/run/user/<UID>` by guesswork** just to silence errors.

Switching UID does not automatically initialize the target user's desktop login session, DBus user bus, or SSH agent. Determine whether those session services are needed and use an appropriate session manager/launcher.

## 16. `TZ`, Locale, `umask`, and Other Settings Can Also Change

Besides `HOME` and `PATH`, switching users can change:

- `LANG`, `LC_ALL`, `LC_TIME`, and other locale settings.
- `TZ` and how runtimes select time zones when `TZ` is unset.
- Process `umask` (not an environment variable).
- Resource limits, capabilities, session IDs, and security context.
- Certificate store paths, config locations, and proxy variables.

A service account not inheriting every customization of a personal session is **normal**, not inherently a bug.

**Example:** two processes with the same EUID but different `umask` create new files with different default modes; two processes with the same `PATH` but different `HOME` look up different configs. Always measure the **actual state of the process being debugged**.

## 17. Environment Can Be a Security Boundary

When a launcher executes a command with different privileges, arbitrarily retaining the caller's environment can be dangerous:

- `PATH` can point to a substituted executable (command hijacking).
- `HOME` or application config variables can point to caller-controlled scripts/plugins.
- `PYTHONPATH`, `RUBYLIB`, `NODE_OPTIONS`, and runtime options can alter code/dependency loading.
- `LD_PRELOAD`, `LD_LIBRARY_PATH`, and similar loader variables affect library loading in some cases.
- `SSH_AUTH_SOCK`, proxy settings, or cloud credentials can delegate authority unintentionally.

**This does not mean all those variables are always honored.** Dynamic loaders, `sudo`, and secure-execution mechanisms may ignore or strip certain variables. The point is that **filtering policies exist for security reasons**; do not try to bypass them just to "carry my entire terminal over to the other account".

Principle: a privileged environment should be **minimal, clearly sourced, properly permissioned, and verifiable**.

## 18. `sudo -u USER command`: Running One Command Under Target Identity

On systems with `sudo` and permitting policy, typical syntax is:

```bash
# Reference structure only; DO NOT run without authorization:
# sudo -u target_user id
# sudo -u target_user /usr/bin/id -u
```

`-u` selects the user to run the command as (if `sudoers` allows). A `sudo -u target_user command` invocation **is not equivalent** to that user logging into a complete terminal.

Factors to check separately:

1. Target EUID, primary group, and supplementary groups.
2. Environment retained, stripped, or modified by `sudo`.
3. Whether the current working directory is kept or changed.
4. Which `PATH` is used to find the executable.
5. Whether a shell is involved in parsing and which startup files are loaded.

Never pass passwords on the command line or inside scripts to invoke `sudo`. If authentication is required, handle it via an organization-approved authentication mechanism.

## 19. `sudo -i`: Simulating the Target User's Login Environment

`sudo -i` (*login*) is used to run a shell or command with an environment simulating an **initial login** of the target user per `sudoers`/OS.

```bash
# Illustrative only; do not open privileged shells in the lab:
# sudo -i
# sudo -iu target_user
# sudo -iu target_user id
```

Typical changes include:

- `HOME` and working directory oriented toward the target user's home.
- `USER`, `LOGNAME`, `SHELL`, and `PATH` set per login/sudo policy.
- Many caller environment variables stripped.
- Login-shell startup files may be read.

**"Login-like" does not mean "an exact replica of a desktop/SSH session".** Some session resources, mounts, or secrets of the target user still are not automatically prepared. Startup files also vary by shell and profile.

## 20. `sudo -s`: A Shell with Different Privileges, Not Login by Default

`sudo -s` (*shell*) requests running a shell with the target user's privileges per configuration. The chosen shell may come from `SHELL`, the passwd database, or implementation policy.

```bash
# Illustrative structure:
# sudo -s
# sudo -u target_user -s
```

Compared to `sudo -i`, `sudo -s` **does not simulate a full login environment by default**. Current working directory and environment may be partially kept or altered by policy; shell startup likewise depends on how the shell is actually invoked.

This is why the advice "if `sudo -u` fails, add `-s`" **is not a general solution**. Opening a high-privilege shell also creates more opportunities to run commands beyond the required scope, violating least privilege.

## 21. `sudo -H`, `sudo -E`: Two Very Different Purposes

Commonly confused options:

| Option | Primary intent | Limitations |
|---|---|---|
| `-u USER` | Select user to run command | Does not create a full login session |
| `-i` | Simulate target's login environment | May launch a shell/profile |
| `-s` | Run a shell under target privileges | Not automatically equivalent to `-i` |
| `-H` | Request `HOME` be set to target user's home | Policy-dependent; does not set all other variables |
| `-E` | Request preserving caller's environment | **May be denied** or restricted by policy; increases risk |
| `--` | Mark end of options for the launcher itself where supported | Does not exempt target executable parsing rules |

`sudo -E` should not be used reflexively to "make the command run". Caller configuration variables can cause a privileged program to load untrusted code or expose credentials.

If only one non-sensitive data variable is needed, use a **policy-permitted variable-passing mechanism** or service-specific config; do not enable preserving the entire environment.

## 22. `sudoers` Can Reset or Replace `PATH`

`sudoers` settings and policy plugins can control:

- `env_reset`: environment is rebuilt per safe rules.
- `env_keep` and `env_check`: lists/rules of variables eligible to be preserved.
- `secure_path`: replacement `PATH` used when running commands via `sudo` per policy.
- `setenv` and rules governing environment modifications.
- User/host/runas/command policy and authentication requirements.

Thus a command can work with `sudo -u user` on machine A yet behave differently on machine B, even with identically named accounts.

**Do not edit `/etc/sudoers` or run `visudo` in the lab.** Sudoers changes are high-impact privilege modifications managed through organizational policy. If you need to check granted rights, `sudo -l` can be used **when permitted and understanding it may prompt for authentication**.

## 23. `su USER`: Switching Accounts Without Guaranteeing a Clean Environment

`su` generally switches users for a shell or command. On systems with util-linux and PAM, environment behavior depends on options, PAM modules, and distro configuration.

```bash
# Syntax example; DO NOT run without target account/permission:
# su target_user
# su target_user -c 'id -un'
```

A `su target_user` call **without the `-` login flag** can often retain the caller's current directory and part of the environment, though certain variables are reset and additional policies apply.

Do not claim `su` "keeps the entire environment untouched", because `HOME`, `SHELL`, `USER`/`LOGNAME`, and other variables can be handled specially; PAM can also add/override variables.

## 24. `su - USER` or `su --login USER`: Login-Shell Semantics

In many util-linux implementations:

```bash
# Syntax comparison only:
# su - target_user
# su --login target_user
# su -l target_user -c 'id'
```

The `-` indicates login mode, typically leading to:

1. Clearing most old environment variables (with implementation-defined exceptions).
2. Initializing `HOME`, `SHELL`, `USER`, `LOGNAME`, and `PATH` appropriately.
3. Changing directory to the target user's home.
4. Starting the shell as a login shell to apply startup rules.

**Do not use `su -` as an automated privilege-escalation method in scripts:** authentication/session behavior and profiles are host-dependent; non-interactive jobs need clear launchers and policies.

## 25. `su` and `sudo` Differ in Authentication/Authorization Model

Typically:

- `su` aims to switch to another account via appropriate authentication, often requiring the **target account's password** if the caller lacks privileges.
- `sudo` allows an identity to run commands as another identity **per `sudoers`/plugin policy**, usually authenticating the caller when policy requires.
- Both can alter groups, environment, and session; exact details vary across OSes.

An organization prohibiting `su` while granting `sudo -u service_user /path/tool` is not unusual: **narrow per-command authorization** can be safer than permitting arbitrary shells.

Never store target account passwords in source code, environment variables, or command-line arguments to force automation to run.

## 26. `runuser`: Specialized Option on Some Linux Systems

On Linux with util-linux, `runuser` is commonly used in contexts authorized to run commands under another user—especially when the caller already holds appropriate privileges—with its own semantics and PAM configuration.

```bash
# util-linux syntax reference; not used in the lab:
# runuser -u target_user -- /usr/bin/id
# runuser -l target_user -c 'id'
```

Do not mistake `runuser` for a portable API available on macOS/BSD or every container. Options like `-u` and `-l` have specific constraints; **do not combine them by guesswork**.

Choose `runuser`, `sudo`, `su`, or a service manager according to the **actual authorization model**. Never use any tool to bypass organizational authorization policy.

## 27. PAM and Session Modules Can Modify the Environment After Switching Users

On Linux systems using PAM, sessions via `su`/`sudo`/`login`/`sshd` can invoke corresponding PAM modules, affecting authentication, account policy, session setup, and environment.

For example:

- PAM configuration can set additional environment variables.
- Session setup can apply resource limits.
- A session manager can create runtime directories and user buses.
- Per-PAM-service configurations can make `su` and `sudo` differ.

**Do not infer from `sudo -i` that it constructs every PAM component of an SSH login**, or vice versa.

When an environment behaves unexpectedly, identify **which launcher and which PAM service** are involved. Only read relevant logs/configs within granted permissions; do not edit PAM modules on active machines.

## 28. `env -i`: An Empty Environment Is Not Another Identity

`env -i` on many Unix systems runs a child process with a heavily restricted or empty environment. It is useful to prove **environment differs from identity**:

```bash
# Minimal child environment; does not change UID:
env -i PATH=/usr/bin:/bin /usr/bin/id -u

# Run child shell with specific variables, without altering parent:
env -i HOME=/tmp PATH=/usr/bin:/bin /bin/sh -c '
  printf "HOME=<%s>\n" "${HOME-}"
  id -u
'
```

These examples **do not require `sudo`**. `/usr/bin/id` and `/bin/sh` are common paths on Linux, yet not portable to every system (verify before running).

`env -i` can strip required locale, config, `PATH`, or certificate/proxy variables; do not apply it to production applications without determining the full required environment.

## 29. Shell Startup Files Can Differ Even with the Same UID

Bash distinguishes **login shells** from **interactive shells**:

| Typical Bash invocation | User startup files considered per Bash rules |
|---|---|
| Interactive login | `~/.bash_profile`, `~/.bash_login`, or `~/.profile` (first found); corresponding files |
| Interactive non-login | `~/.bashrc` |
| Noninteractive Bash | Does not load `~/.bashrc` normally; `BASH_ENV` plays a role where applicable |
| `bash --noprofile --norc ...` | Skips corresponding startup paths; still check input environment |
| Shells other than Bash | Follow Zsh, POSIX `sh`, Fish, or PowerShell rules |

There are **special cases/exceptions**, such as certain noninteractive Bash invocations via remote shell daemons causing `~/.bashrc` to be read. Thus never design profiles with dangerous side effects assuming "CI will definitely never read bashrc".

`sudo -i`/`su -` may invoke a login shell, whereas `sudo -u user program` may **invoke no shell at all**. Executing a binary directly does not need aliases or `~/.bashrc`.

## 30. Aliases and Shell Functions Are Not Environment Variables

Suppose a terminal has:

```bash
alias ll='ls -l'
mytool() { printf 'local shell function\n'; }
```

Aliases and functions are shell state; they **are not like `PATH`, `HOME`, or ordinary environment variables**. When switching users and exec'ing a program, do not assume the caller's aliases/functions exist.

Bash has a specialized function-export feature, yet this **is not a portable or safe contract for crossing security boundaries**. `sudo`/shell policies may strip function-like environment entries.

If a script needs a tool or routine, invoke the executable by a trusted path or **source/import a deliberately deployed and reviewed library**, rather than relying on aliases in a personal profile.

## 31. File Permissions Rely on Credentials and ACLs, Not `HOME`

Illustrative Unix permission bits:

```text
-rw-r-----  owner: service_user  group: report_team  report.csv
drwxr-x---  owner: service_user  group: report_team  reports/
```

Permissions are determined by owning UID, group IDs, file mode, and ACL/other security mechanisms. A process running with the target UID but lacking the required group may still fail to read the file; traversing directories also requires **search/execute** permission on every path component.

Read-only inspection commands:

```bash
id
ls -ld .
ls -l .
```

Do not "fix" everything with `chmod -R 777` or `chown -R` in production directories: those changes can leak data, alter ownership out of scope, and break other services.

Identify the exact **process identity + path permissions + ACL + filesystem/mount/security policy** before changing anything.

## 32. `umask` and Newly Created Files: Switching Users Does Not Guarantee the Default Mode

`umask` is a **process file-creation mask**, not an environment variable. It affects the suggested mode when a program creates new files, alongside default ACLs/FS permissions of the environment.

```bash
# Read-only check of umask in the current shell:
umask
umask -S
```

If a job creates files with unexpected modes, comparing only `USER` and `HOME` is insufficient; check the process's `umask`, groups, and directory defaults.

**Do not use `umask 000` to "solve" a permission error** without analysis, as it can grant read/write access to unintended accounts.

When a service requires a specific mode, configure `umask` in the launcher/service or at file creation properly, ensuring least privilege.

## 33. Redirection Trap: `sudo command > file` Does Not Elevate `>`

The caller's shell typically sets up redirection **before** exec'ing the identity-switched command:

```bash
# Do not run this example; this is a commonly misunderstood case:
# sudo echo 'content' > /protected/path/file
```

The `> /protected/path/file` part is normally opened by the **current shell** under the caller's credentials, not `sudo echo`'s target user. Thus the command can report permission denied even if `echo` is permitted to run under another user.

If writing a system-owned file is needed, use an **authorized tool and procedure** that opens/writes inside the right security context. Do not use `sudo sh -c '...'` with paths/contents from untrusted input: it introduces an extra parser layer into the data path.

**Principle:** distinguish the permissions of the **shell handling redirection** from the permissions of the **executable run afterward**.

## 34. Pipelines: Permissions Do Not Automatically Propagate Across Stages

A pipeline involves multiple processes:

```bash
# Structural example only; DO NOT read sensitive files:
# sudo -u target_user cat /allowed/file | grep pattern
```

In this pattern:

- `cat` may run under the target user if policy permits.
- `grep`, invoked by the shell in the pipeline, **does not automatically share those privileges**.
- Data printed to stdout by the first stage flows into the next stage even if the latter has a different UID.
- Pipeline exit status depends on shell rules, `pipefail`, and stages, without implying every stage runs under the same user.

This has security implications: privileges used to read data in the first stage can **stream sensitive data** into a less-privileged process downstream. Control data flow and logging rather than claiming "the downstream stage lacks privileges so it is safe".

## 35. Do Not Arbitrarily Carry Caller Credentials Over to the Target User

Some variables/paths contain or reference credentials:

- `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, cloud tokens.
- `GITHUB_TOKEN`, CI secret variables.
- `SSH_AUTH_SOCK` and agent forwarding sockets.
- Proxy credentials or `HTTPS_PROXY` containing secrets.
- `KRB5CCNAME` or ticket cache locations in Kerberos environments.
- Credential/config files found via `HOME` or `XDG_CONFIG_HOME`.

If you run a program under another UID while keeping this environment, it may accidentally access credentials **not intended for it**. Conversely, if policy strips them, the tool may fail to find a token.

**Do not respond with "`sudo -E` for all variables" or copy secrets into another user's home.** Provision the dedicated **identity and secret scope** the service actually needs, through an approved credential management mechanism.

## 36. SSH: Remote Account and Remote Session Environment

`ssh user@host command` typically asks the remote server to authenticate an identity and execute the command under the corresponding remote account. This is **a process and environment space on another machine**, not a local command retaining the laptop's UID/FS.

```bash
# Structural example only; DO NOT open unauthorized connections:
# ssh target_user@example-host 'id -un; printf "HOME=%s\n" "$HOME"'
```

Which variables are forwarded from the client depends on `SendEnv`/`AcceptEnv`, server configuration, and shell startup behavior. Never assume local `PATH`, `TZ`, `HOME`, or aliases carry over to the remote host.

**SSH agent forwarding** is also a powerful capability: do not enable it unconditionally just because a remote command needs Git. When debugging permissions, measure the **remote process** rather than using local `whoami` as evidence.

## 37. Cron: A User's Cron Job Differs from an Interactive Terminal

Cron jobs generally run under the identity tied to the crontab/job, yet:

- They may use a minimal or specially configured environment.
- They may use a default shell different from interactive Bash.
- They do not automatically read all personal profiles.
- Working directory and `PATH` can differ from a terminal.
- Scheduler time zone and job process time zone are **two separate layers**.

```text
# Conceptual cron example; DO NOT add to crontab:
# SHELL=/bin/sh
# PATH=/usr/bin:/bin
# * * * * * /absolute/trusted/path/to/job.sh
```

A job running from user B's crontab is not guaranteed to have the same `HOME` or shell startup as when B opens a desktop terminal. Put dependencies into configs/job scripts and use absolute paths where appropriate; do not blindly add `sudo`/`su` inside cron to fix errors.

## 38. Systemd Service: `User=` Does Not Automatically Create a Login Shell

A unit on a systemd system can specify service credentials:

```ini
# Structural example; DO NOT deploy:
[Service]
User=example_service
Group=example_group
WorkingDirectory=/srv/example
ExecStart=/usr/local/bin/example-worker
```

This shows **independent settings**:

- `User=`/`Group=`: primary process identity.
- `WorkingDirectory=`: working directory at startup.
- `ExecStart=`: executable invoked.
- Environment: determined by the service manager, unit, and applicable policies; **not inferred from personal `.bashrc`**.

If a service uses `Environment=` or `EnvironmentFile=`, understand systemd's file format and parsing rules: they are **not Bash scripts that get sourced** by default.

## 39. `DynamicUser=` and System Accounts Do Not Necessarily Have Traditional Homes

Some service managers, notably systemd, offer `DynamicUser=` to allocate user IDs scoped to service lifecycle and isolation. A process can also run with a numeric UID **without a passwd entry** in containers or minimal environments.

Consequences:

- `id -u` still returns a UID.
- `id -un`/`whoami` may fail to resolve a name.
- `HOME` may not exist, not be writable, or be unrelated to the identity.
- Cache/config paths should follow launcher-provided directories rather than arbitrary `~/.config`.

With systemd, directives like `StateDirectory=`, `CacheDirectory=`, or `RuntimeDirectory=` can be used per supported scope and version. **Do not open permissions on all of `/home` just to let a service run.**

## 40. Containers: The `USER` Instruction and Numeric UID Do Not Equal a Login Session

Container images/runtimes can set a process UID/GID **without performing a login**, creating a home, or running shell startup.

```dockerfile
# Illustrative Dockerfile example; DO NOT build:
FROM example-image
USER 10001:10001
WORKDIR /app
CMD ["/app/worker"]
```

`USER 10001:10001` affects the credentials the container runtime uses within image scope per its mechanism. It **does not guarantee**:

- A passwd entry/account name exists for UID 10001.
- `HOME` is automatically set to a writable home.
- `PATH` includes the application executable.
- Mounted volumes have the right permissions for that UID.
- The process lacks any Linux capabilities or special security context (runtime-dependent).

Inspect user ID, group IDs, env, and volume permissions of the **actual running container**, not merely one Dockerfile line.

## 41. Kubernetes: `runAsUser`, `runAsGroup`, and `fsGroup` Differ

In supporting Kubernetes environments, pod/container security contexts have fields:

| Field | General meaning | What must not be assumed |
|---|---|---|
| `runAsUser` | UID used when running the process | Has a matching username/home |
| `runAsGroup` | Primary GID | Already holds all needed supplementary groups |
| `fsGroup` | Group governing access to certain volumes per policy/driver | Every volume automatically gets fixed permissions |
| `runAsNonRoot` | Requires/checks not running as root per runtime semantics | All capabilities/privilege risks vanish |
| `allowPrivilegeEscalation` | Governs privilege escalation capability per security context | All filesystem permissions are correct |

Even when a pod security context selects a non-root UID, the image may still set `HOME=/root` or an unwritable path. **Do not fix it by mounting secrets into root's home and arbitrarily loosening permissions.**

When a container fails with "permission denied", distinguish image filesystem, mounted volumes, UID/GID, and filesystem/security policies.

## 42. CI Runners: Account, Workspace, and Secrets Are Not a Developer's Terminal

A CI job may run under a service/runner account entirely different from the user logged into a laptop:

- Home and cache directories are set up by the runner.
- `PATH` contains runner-preinstalled tools, differing from local.
- `USER` may be unreliable or unset.
- Workspace checkouts have different owners/modes, sometimes mounted read-only.
- Environments contain CI secrets **scoped only to the job**.
- Default shell may be Bash, `sh`, PowerShell, or `cmd.exe` depending on the runner.

Do not use `sudo -E` in CI to globally "fix" access errors. Prefer an explicit **job identity/permission**, explicit dependency configuration, and proper file ownership provisioned through the authorized image/build/deployment process.

When diagnostics are needed, print UID/GID, working directory, and specific **variable names**; never dump the entire `env` into build logs.

## 43. Windows: Access Token Is the Security Basis, Not `%USERNAME%`

Windows uses a process/thread **security access token** to describe identity and authorization context: user SID, group SIDs, privileges, integrity level, and other token attributes.

In CMD on Windows, common inspection commands:

```cmd
whoami
whoami /user
whoami /groups
whoami /priv
```

These commands inspect identity/groups/privileges of the **current process**. Having an account name or a privilege listed in the token **does not prove that privilege is enabled or permits every operation**; ACLs, integrity level, and policies remain in force.

Changing `USERNAME` in the environment does not alter the access token. Likewise, an elevated process can still show the same username as a non-elevated process.

## 44. `USERNAME`, `USERPROFILE`, `HOMEDRIVE`, and `APPDATA` on Windows

Common variables:

```cmd
echo USERNAME=%USERNAME%
echo USERPROFILE=%USERPROFILE%
echo HOMEDRIVE=%HOMEDRIVE%
echo HOMEPATH=%HOMEPATH%
echo APPDATA=%APPDATA%
echo TEMP=%TEMP%
```

These are **paths and metadata provided by the launcher/environment**, not APIs proving the token. If a session uses another account/service, these variables may:

- Point to a different profile directory.
- Not be fully initialized like a desktop login.
- Hold inherited or application-overridden values.
- Point to an unwritable or nonexistent directory.

Do not try to fix errors by setting `USERPROFILE=C:\Users\Administrator`. That **does not grant Administrator privileges** and can make applications read/write the wrong configuration.

## 45. `runas.exe`: Running a Process Under Another Account on Windows

`runas` can ask Windows to create a process using another account's credentials, subject to system permissions and policies.

```cmd
REM Illustrative only; may prompt for password and open a new window:
REM runas /user:DOMAIN\other_user "cmd.exe /c whoami"
```

This **is not** Linux `su` syntax; token, profile, Windows logon session, and policy mechanisms differ. The new program may receive the target account's environment/profile, yet is not guaranteed to have all interactive desktop session resources ready.

Never put passwords in arguments, scripts, or logs. Avoid `/savecred` without security analysis and policy approval, as it allows credentials to be reused unexpectedly.

## 46. `runas /netonly` Is Not Equivalent to Changing Local Identity

Windows `runas /netonly` is a special case: credentials are used for **accessing network resources**, while the **local security context** can remain the calling user.

```cmd
REM Illustrative structure; DO NOT run in the lab:
REM runas /netonly /user:DOMAIN\account "cmd.exe /c whoami"
```

Therefore, a program run with `/netonly` may:

- Show local `whoami` still as the caller.
- Access network resources using the specified credentials when accepted.
- Lack local filesystem permissions corresponding to the network account.

**Do not use `/netonly` expecting local file ACLs or local services to grant access as the target user.** It is a specialized logon model; check the exact resource type.

## 47. UAC Elevation Differs from Switching to Another User

Windows User Account Control (UAC) can allow a process to run with an **elevated token** per policy. Distinguish at least two cases:

1. A user in the administrators group holds a non-elevated token and requests an elevated token.
2. A standard user enters credentials of another admin account via UAC, in which case the new process's identity may differ.

```powershell
# Windows syntax illustration only; DO NOT trigger UAC prompt in lab:
# Start-Process -FilePath 'powershell.exe' -Verb RunAs
```

`-Verb RunAs` requests elevation/shell-association handling on Windows, **not equivalent** to Unix `sudo -u user`. Elevated status must be verified via actual token/integrity/privileges, not by inspecting an environment variable.

Do not set "Run as administrator" on every script just to bypass permission denied; the root cause may be working directory, `PATH`, or profile.

## 48. PowerShell `Start-Process -Credential`: Identity and Environment Must Be Checked Separately

On Windows, `Start-Process` can support the `-Credential` parameter to launch a process with supplied credentials, depending on PowerShell version/OS/host and permissions.

```powershell
# Conceptual; may open a credential dialog; DO NOT run automatically:
# $credential = Get-Credential
# Start-Process -FilePath 'powershell.exe' -Credential $credential
```

**Never store `PSCredential` with plaintext passwords in source code.** `-Credential` does not mean the caller arbitrarily grants every right to the target account: Windows policy, user logon rights, and application permissions still apply.

`Start-Process -Verb RunAs` and `-Credential` serve different mechanisms and cannot be treated as interchangeable switches; they also have **parameter-set/host constraints**.

For scripts running under another identity, inspect the actual process with `whoami`/`WindowsIdentity` and user-specific paths inside that process.

## 49. PowerShell Reading Windows Identity and Environment Are Two Different Operations

On Windows, .NET APIs can read `WindowsIdentity`:

```powershell
# Run only on Windows with System.Security.Principal.WindowsIdentity:
$identity = [Security.Principal.WindowsIdentity]::GetCurrent()
Write-Output "Windows token identity: $($identity.Name)"

Write-Output "USERNAME environment: $env:USERNAME"
Write-Output "USERPROFILE environment: $env:USERPROFILE"
```

If a process is not running under the account the operator expected, the first line is much more reliable **identity evidence** than `$env:USERNAME`. Even so, determining **permission for a specific operation** still requires checking token groups, privileges, ACLs, integrity level, and resource security.

On Linux/macOS PowerShell, do not assume the `WindowsIdentity` API behaves like Windows; use the OS identity tools (e.g., `id`) where appropriate.

## 50. Windows Profile/Hive and User Environment Are Not Loaded in Every Process

A Windows account can have:

- User profile directory, application configs, and caches.
- `HKCU` registry hive/settings belonging to the user context.
- Environment variables at User/Machine/process scope.
- Credential Manager or per-session/logon authentication state.
- Network drives mapped for a session.

A process using another account's credentials **is not guaranteed** to receive all resources visible in that account's desktop session. Loading profile/hive depends on logon mechanism and launcher; a service may have a very different environment from a desktop application.

Do not edit the `HKCU` registry or map drives just to make a test command succeed without knowing which token/profile the process uses. In automation, prefer explicit paths/configs, secrets managers, and properly permissioned service accounts.

## 51. Windows Service and Task Scheduler: Identity Does Not Imply a Shell Profile

A Windows Service can run under a dedicated account or built-in service identity such as `LocalSystem`, `LocalService`, `NetworkService`, with differing local rights and network identities.

Task Scheduler can run jobs under a configured account, and triggers/options like **"Run whether user is logged on or not"** create a context different from a user's desktop session.

Common consequences:

- No interactive console or mapped drives as in Explorer.
- Working directory may be a default directory other than the project directory.
- `PATH` and environment come from the launcher/service context.
- PowerShell profiles may not load, especially with `-NoProfile`.
- Credentials and file read permissions must be granted to the **actual service/task identity**.

Do not fix this by running the entire scheduler/service under `LocalSystem` when only access to a directory is missing. Grant minimum permissions or choose an appropriate account/working directory.

## 52. User Profile, `PATH`, Registry, and Environment Updates Do Not Propagate to Old Processes

On Windows, a process receives its environment block at creation time. Changing User `PATH` or Machine `PATH` in Settings/registry does not guarantee **already-running processes** immediately pick up the new value.

Similarly, on Unix, editing `/etc/profile` or `~/.bashrc` does not update already-running processes.

A process started under another user may take its environment from the launcher **before** the change, or rebuild it per policy. If you subsequently open a new terminal and see the updated `PATH`, that does not mean an existing Windows service/PID has changed.

**Verify inside the target process or restart through approved procedures** after configuration updates. Never diagnose solely from an administrator's fresh terminal.

## 53. `SUDO_USER`, `SUDO_UID`, and Caller Traces

When a command is run via `sudo` on supporting systems, variables like `SUDO_USER`, `SUDO_UID`, `SUDO_GID`, and `SUDO_COMMAND` can record caller/command metadata per sudo mechanisms.

```bash
# In a normal shell, only observe whether set:
printf 'SUDO_USER=<%s>\n' "${SUDO_USER-}"
printf 'SUDO_UID=<%s>\n' "${SUDO_UID-}"
```

**Do not use those variables in place of kernel identity to grant permissions.** A program invoked without `sudo` can receive strings of the same names from an ordinary environment; policy can also vary across machines.

`SUDO_COMMAND` and command-line logs may contain sensitive parameters/paths, so avoid printing the whole environment when debugging. For audit trails, rely on launcher logging and organizational policy rather than turning an environment variable into a security certificate.

## 54. "Root" Privileges Still Depend on Containers, Namespaces, and Policy

On Linux, UID 0 normally holds broad privileges, yet inside containers/user namespaces, security modules, or restricted capabilities, **a process's UID 0 does not implicitly grant full privileges on the host**.

A non-root process can also be granted specific capabilities per policy. Therefore:

- `id -u` returning `0` is not enough to conclude a container can edit host files.
- `id -u` non-zero is not enough to describe all capabilities.
- Mount namespaces, ACLs, SELinux/AppArmor, and security profiles can block access even when Unix mode bits look permissive.
- Filesystems can be read-only, NFS squash, or ID-mapped, complicating ownership.

Do not suggest running containers with `--privileged` to fix generic "permission denied" errors. Identify the **actual resource, required access, and blocking security boundary**, then apply least privilege.

## 55. Before Switching Users: Build an Input Table for the Target Process

A diagnostic checklist in table form:

| What to determine | Verification question | Appropriate measurement source |
|---|---|---|
| Caller and target user | Who requests it? Who does the process actually run as? | OS identity/token, `id`/`whoami` |
| Group memberships | Are groups/ACLs correct? | `id -G`, token groups, ACL |
| Launcher | Terminal, `sudo`, `su`, service, CI, container, task? | Unit/job/pod/process metadata |
| Login mode | Is a login shell initialized? | Actual invocation, shell profile rules |
| Environment | What are `HOME`, `PATH`, `SHELL`, `TZ`, locale? | Inside target process; log only needed variables |
| Working directory | Where are relative file paths resolved? | `pwd`/`Get-Location`, launcher config |
| Config/plugin path | Which user's config does the program read? | App config introspection, verified paths |
| Credentials | Which account/job owns the token/agent? | Secret manager/authorized context, do not log values |
| File permissions | Are the exact file/dir/volume writable? | Owner/group/mode/ACL/security policy |
| Shell parsing | Which identity runs redirections/pipeline stages? | Command topology analysis |
| Exit behavior | Was the command denied at launcher or inside app? | Exit code/error record/filtered logs |

**Do not change `PATH`, `HOME`, and file permissions all at once.** Changing multiple layers simultaneously destroys reproducibility when isolating root cause.

## 56. Practice A — Comparing Real UID with the `USER` String

For Bash/Unix with `sh` and `id`, **no `sudo` required**:

```bash
printf 'Current process: '
id -un

USER=not_my_real_login LOGNAME=not_my_real_login sh -c '
  printf "Env USER=<%s>\n" "${USER-}"
  printf "Env LOGNAME=<%s>\n" "${LOGNAME-}"
  printf "Effective user by OS: "
  id -un
'
```

**Expected:** The child's two environment values reflect the demo strings; the child's `id -un` still reports the real identity name per the OS. No UID change, file edit, or system config change occurs.

Question: if a script uses `if [ "$USER" = "root" ]` to check permissions, what could happen? It can be fooled by environment text, so always check kernel identity and authorization policy on the real operation.

## 57. Practice B — `HOME` Is Not Identity

```bash
printf 'Parent HOME=<%s>\n' "${HOME-}"

HOME=/nonexistent/lesson-home sh -c '
  printf "Child HOME=<%s>\n" "${HOME-}"
  id -u
'

printf 'Parent HOME after=<%s>\n' "${HOME-}"
```

The child command only prints data without creating directories or reading configurations. It shows `HOME` can be a nonexistent string while UID is independently determined by the OS.

**Do not use `/nonexistent/lesson-home` as a real configuration** for an app needing to write caches/configs. This is only a test breaking the assumption "`HOME` is always the UID's real directory".

## 58. Practice C — Minimal Environment with `env -i`

On typical Linux systems with `/usr/bin/env`, `/usr/bin/id`, and `/bin/sh`:

```bash
env -i PATH=/usr/bin:/bin HOME=/tmp /bin/sh -c '
  printf "HOME=<%s>\n" "${HOME-}"
  printf "PATH=<%s>\n" "${PATH-}"
  printf "USER=<%s>\n" "${USER-}"
  id -u
'
```

`env -i` gives the child **only the listed variables**, while the OS user ID stays unchanged. On macOS/BSD/minimal images, binary paths may differ; do not run verbatim without verifying they exist.

**Do not use `env -i` as a way to "hide" identity or secrets from the OS**: it only controls the child's environment, not credentials or the system's ability to inspect processes.

## 59. Practice D — Observing `PATH` and Command Resolution

```bash
printf 'PATH=<%s>\n' "${PATH-}"
command -v sh || :
command -v git || :
command -v python3 || :
```

The goal is observing **which executables** the shell finds via the current process's `PATH`, without installing extra software. If `git` is missing in service/CI yet works in a terminal, inspect the `PATH` and executable paths of the **service/CI itself**, not just the developer machine.

Advanced step: run `type -a git` in Bash to compare resolutions when multiple versions exist; output depends on aliases/functions/executables actually present in your active shell.

## 60. Practice E — Distinguishing Working Directory from `HOME`

```bash
printf 'PWD from shell: <%s>\n' "${PWD-}"
printf 'Actual working directory: '
pwd -P

printf 'HOME=<%s>\n' "${HOME-}"
```

All three values can differ. If a process runs as another account while keeping the caller's working directory, it may fail to read relative files even with a valid `HOME`.

**No need to run `cd`, `su`, or `sudo` in this exercise.** This is a read-only observation; to inspect a service's path, run diagnostics in the exact process/service context.

## 61. Practice F — Viewing Groups and `umask` Without Changing Permissions

```bash
id
id -G
id -nG
umask
umask -S
ls -ld .
```

**Task:** classify which output belongs to OS identity (UID/GID/groups), which belongs to shell/process creation policy (`umask`), and which describes filesystem metadata of the working directory.

No need to call `chmod`, `chown`, `sudo`, or create files. If a desired group is missing, do not run `usermod -aG`/`newgrp` yourself on shared machines; follow system authorization procedures.

## 62. Practice G — Windows: Token and Environment

Run in CMD on Windows, no Admin required:

```cmd
whoami
whoami /user
whoami /groups

echo Environment username: %USERNAME%
echo Environment userprofile: %USERPROFILE%
echo Environment path: %PATH%
```

These commands are read-only, though `PATH` can be long and contain private paths. **Do not paste the entire output into public logs.** Use `whoami /user` to understand token identity compared to environment data received by the process.

**Task:** distinguish the token's user SID from the `%USERNAME%` string; why does changing `USERNAME` not give a process admin rights?

## 63. Practice H — PowerShell Inspecting Windows Identity

```powershell
# Windows only:
$identity = [Security.Principal.WindowsIdentity]::GetCurrent()
Write-Output "Identity: $($identity.Name)"

Write-Output "Environment username: $env:USERNAME"
Write-Output "Environment home: $env:USERPROFILE"
Write-Output "Working directory: $(Get-Location)"
```

Information is read **from three sources**: Windows token, environment, and current directory. They may align in a typical desktop session yet should not be treated as an invariant rule.

Do not call `Start-Process -Verb RunAs` or `Get-Credential` in this exercise; those can open prompts or spawn other processes, unnecessary for learning how to inspect identity.

## 64. Scenario 1 — Job Running Under Service Account Cannot Read a File

**Hypothetical context:** a program reports `Permission denied` when launched under a service account. The operator tried setting `HOME` to the folder containing the file, yet the error persists.

**Right hypotheses to test:**

- EUID/GID/supplementary groups lack permissions on the file or parent directories.
- The file has ACLs differing from normal Unix mode bits.
- Mount/read-only policy or SELinux/AppArmor enforces restrictions.
- Relative paths resolve from a different working directory.
- Changing `HOME` made the app read a **different file**, not solving the underlying permissions.
- The process needs a service-managed directory rather than writing into a personal account's home.

**Verification workflow:** identify process ID and actual identity, the exact path the app opens, metadata/ACLs of every path component, and compare against needed permissions. If running in a container, also inspect mounts and UID mapping.

**Do not:** run the whole service as root, open `chmod 777`, or copy secrets to an uncontrolled shared folder.

## 65. Scenario 2 — Same Executable Name, Yet `sudo` Finds a Different Version

**Hypothetical context:** in a terminal, `mytool` resolves from `~/.local/bin`. When run via `sudo -u target_user`, the program reports "command not found" or runs a different version.

Possible causes:

- `sudoers secure_path` sets a different `PATH` than the caller's.
- Target account lacks the executable in its home.
- Target account's login shell profile modifies `PATH`, whereas a direct command does not.
- Personal terminal aliases/functions do not exist in the command context.
- Binary requires different runtime libraries/configs/working directory.

**Fix by design:** specify a **deployed, verified executable path**, or configure a minimal `PATH` in the launcher per policy; confirm the version of the actual running process. Do not use `sudo -E` to carry the caller's `PATH` into a differently privileged execution context.

## 66. Scenario 3 — Windows Scheduled Task Differs from the Run Button in PowerShell

**Hypothetical context:** a script uses `$env:USERPROFILE` to read config and a mapped drive. Running from desktop PowerShell succeeds, yet Task Scheduler reports file not found.

Things to investigate:

1. Which account/token does the task use, and is it elevated?
2. Is the task running in an interactive or noninteractive logon session?
3. What are `$env:USERPROFILE`, `$env:PATH`, and the actual working directory?
4. Is the user profile/hive loaded per launcher config?
5. Do mapped drive letters exist inside the task's logon session?
6. Does the script depend on a PowerShell profile, aliases, or modules located only in the user's `Documents\PowerShell`?
7. Does the target file grant ACL rights to the task identity?

**Usually durable solution:** configure working directory explicitly, use real paths (UNC paths when permitted), deploy modules explicitly, and grant proper rights to the service/task account. Do not simply set `USERNAME` to the developer's name or enable "Run with highest privileges" unnecessarily.

## 67. Quick Diagnostic Table for User Switches and Environment Changes

| Symptom | Common cause | What to inspect |
|---|---|---|
| `USER` prints B, yet files access as A | Only environment changed, not UID | `id -u`/OS credentials, do not trust text env |
| `id -u` is right, yet `HOME` is wrong | Launcher kept/set `HOME` per policy | Read `HOME` inside target process, check login mode |
| `sudo -u` works, `sudo -i` gives different output | Login environment, cwd, startup files differ | Compare shell invocation and minimal variables |
| `sudo -s` lacks target's aliases | Not a full login; aliases are not env | Script imports dependencies explicitly |
| `su user` and `su - user` differ in cwd | Login flag resets environment/home | Check cwd and shell startup |
| `sudo -E` is denied | Policy restricts environment preservation | Do not bypass; use permitted mechanism |
| `PATH` changes under `sudo` | `secure_path`/`env_reset` | Inspect policy through approved channels |
| Command not found even though file exists | Different `PATH` or missing alias/function | Verify executable path/permissions |
| Process enters another user's home and errors | `HOME` mismatches identity, lacks permission | Choose right config path; do not `chmod` blindly |
| `id -un` errors in container | Numeric UID does not resolve via passwd/NSS | Check UID and image user database |
| UID is right, yet file access still denied | Group/ACL/mount/security context | Check supplementary groups and path chain |
| Service cannot write cache | Home unwritable / dynamic user | Use service-managed cache/state directory |
| Changing `umask` does not fix old file modes | `umask` affects newly created files | Check existing file mode/ACL separately |
| `sudo echo > file` reports permission denied | Caller shell performs redirection | Identify which process opens/writes the file |
| Downstream pipeline stage lacks new UID | `sudo` only applies to specified command | Analyze each process/stage |
| Lost SSH/cloud credentials | Launcher filters env or separate session | Provision secrets with exact scope/identity |
| Inherited unexpected credentials on user switch | Retained env/agent that should not persist | Strip/limit credentials at trust boundary |
| `logname` mismatches `whoami` | Original login vs. effective process user | Use OS identity for authorization |
| `getent`/`whoami` fails to resolve name | NSS/account data unavailable | Use numeric UID and inspect mapping |
| Cron job does not read `.bashrc` | Noninteractive/non-login shell | Use explicit configs/dependencies |
| systemd service differs from terminal | Separate unit identity/env/cwd | Check `User=`, `WorkingDirectory`, and env |
| Container `USER 10001` cannot write volume | Mount UID/GID mismatch or read-only | Check volume ownership/mapping |
| Kubernetes `fsGroup` does not fix permissions | Driver/policy and volume types differ | Inspect CSI volume and security context |
| Windows `%USERNAME%` right, yet not admin | Env var does not alter access token | `whoami /user`, token groups/privileges |
| `runas /netonly` does not change local `whoami` | Local token remains caller | Distinguish network logon from local identity |
| UAC elevation still lacks configs | Profile/cwd/path does not auto-match target | Check process token and paths |
| Windows task missing mapped drive | Noninteractive session lacks mapping | UNC/authentication per policy |
| User `PATH` updated, old service unchanged | Stale process environment snapshot | Update launcher/restart appropriately |
| Command picks wrong binary in root shell | Untrusted `PATH` or home config | Trusted absolute paths |
| Diagnostics leak secrets | Printing full `env` or command lines | Log only non-sensitive names/values |

**General strategy:** start from the **failing process** → inspect **identity/token** → inspect **groups and resource ACLs** → inspect **environment/cwd** → identify **launcher/policy/startup** → verify **command resolution** → fix the minimal root cause. Never reverse this by opening file permissions before knowing which process is accessing.

## 68. Reference Table of Identity and Environment Switching Mechanisms

| Mechanism | Deployment context | Identity scope | What must not be assumed |
|---|---|---|---|
| `sudo -u user command` | Unix with `sudo` and policy | User for authorized command | Full login shell/home/profile |
| `sudo -i`/`sudo -iu user` | Unix with `sudo` | Login-like target context per policy | Full desktop/user bus/agent |
| `sudo -s` | Unix with `sudo` | Shell under target privileges | Equivalent to login shell |
| `su user` | Unix with `su` | Account switch per auth/policy | All variables preserved |
| `su - user` | Unix with `su` login mode | Login-like target context | Every distro shares same PAM/startup |
| `runuser -u user -- cmd` | Linux util-linux in suitable contexts | User running cmd | Portable to BSD/macOS |
| `env -i ... command` | Unix with `env` | **Does not change UID** | A security sandbox |
| `ssh user@host command` | Remote SSH | User on remote host | Local environment/profile copied |
| `User=...` in systemd service | Linux with systemd | Service identity | Opens Bash login/profile |
| `USER uid:gid` in Dockerfile | Container runtime | Default container process credentials | Passwd account/home exists |
| `runAsUser` in Kubernetes | Kubernetes/runtime | Numeric UID per context | Volume permissions auto-fixed |
| `runas /user:...` | Windows | Token/logon for target account | Same local desktop session in all cases |
| `runas /netonly` | Windows | Network credentials in special mode | Local identity changed |
| UAC elevation | Windows | Elevated security token per policy | Another account necessarily used |
| `Start-Process -Credential` | PowerShell on supporting Windows | Credentials for child process | Terminal-like environment/profile |

General condition: every identity-switch request must **be permitted by the system**, not merely syntactically valid. This lesson does not teach bypassing authentication, `sudoers`, UAC, or security policies.

## 69. Checklist for Running Commands Under Another Identity

1. **Define the permission goal:** which resource truly needs access and what is the minimum permission?
2. **Choose an explicit target identity** instead of defaulting to root/Administrator.
3. **Verify authorization policy:** `sudoers`, PAM, service account, UAC, task rights, or container security context.
4. **Check UID/EUID/GID/groups or Windows token**, not just `USER`/`USERNAME` variables.
5. **Distinguish real UID and effective UID** when environments actually use privilege transitions.
6. **Never treat `HOME` and `USERPROFILE` as identity proof.**
7. **Define working directory explicitly** when scripts use relative paths.
8. **Decide whether a login shell is needed**; do not add `-i` just to fix an unclear error.
9. **Never rely on aliases, functions, or personal profiles** to execute production jobs.
10. **Set a minimal, trusted `PATH`**; verify executables when high privileges are involved.
11. **Do not use `sudo -E` merely for convenience** without evaluating environment trust.
12. **Do not try to carry loader/runtime injection variables** across security boundaries.
13. **Never pass passwords directly on the command line** or store them plaintext in scripts.
14. **Provision secrets via authorized mechanisms** scoped strictly to the user/service/job.
15. **Never dump the entire environment to logs**, especially in CI.
16. **Check supplementary groups/ACLs**, not only owner permission bits.
17. **Check search permission on ancestor directories** of the target file.
18. **Do not fix permissions with `chmod 777` or blind recursive `chown`.**
19. **Distinguish permissions of the shell handling redirection from the command called by `sudo`.**
20. **Distinguish identities of each pipeline stage**; do not assume `sudo` spreads across stages.
21. **Check `umask` when creating new files**, but do not treat `umask` as a way to fix old files.
22. **Do not set `XDG_RUNTIME_DIR=/tmp` to fake a user session.**
23. **Do not forward SSH agents or cloud tokens** if the target process does not need them.
24. **Understand how `su`/`su -`/`sudo -u`/`sudo -i`/`sudo -s` differ**, and test on the target implementation.
25. **Remember PAM/session managers can alter environment** without promising full login resources.
26. **With systemd, declare `User=`, `WorkingDirectory=`, executable, and environment explicitly.**
27. **With containers, inspect numeric UID, home, volumes, and capabilities.**
28. **With Kubernetes, distinguish `runAsUser`, `runAsGroup`, `fsGroup`.**
29. **With Windows, use token/SID to verify identity**, not `%USERNAME%`.
30. **Distinguish UAC elevation and `runas /netonly`**; the two mechanisms serve different goals.
31. **Never assume a Windows service/task has desktop mapped drives or PowerShell profiles.**
32. **Inspect environment in the actual process after the launcher creates it**, not from another terminal.
33. **Do not assume User/Machine `PATH` updates affect old running processes.**
34. **Ensure a rollback mechanism** for changes to policy, users/groups, ACLs, and service configs.
35. **Test with read-only commands first**; system permission changes require approval.
36. **Do not use a broadly privileged identity when a narrow permission suffices.**
37. **Never turn input data into command source** when constructing `sudo sh -c`, `cmd /c`, or nested interpreters.
38. **Record user/group, launcher, path, version, and exit code** concisely without exposing secrets.
39. **Test on the exact OS/runtime/scheduler** instead of only in a developer's shell.
40. **Separate which step is identity change, environment setup, shell parsing, or file access** in every incident.

## 70. Self-Check Questions and Hints

1. Does setting `USER=admin` make the kernel treat the process as admin?
2. Does the `HOME` variable prove the process holds that account's EUID?
3. How do real UID and effective UID differ in function?
4. Why can supplementary groups determine whether a process can read a file?
5. Do `id -un` and `logname` always match?
6. Can a child process modify the environment of an already-running parent?
7. What does `PATH` affect when you call a command without slashes?
8. Does `SHELL=/bin/bash` guarantee the script is being parsed by Bash?
9. Does the current directory automatically switch to the target user's home after every `sudo -u`?
10. Why can a process with another UID keeping the old `HOME` cause risks?
11. Should `XDG_RUNTIME_DIR` be guessed from UID and assigned manually?
12. Which capability can `SSH_AUTH_SOCK` relate to?
13. Why must loader variables like `LD_PRELOAD` be treated as security-sensitive?
14. Does `sudo -u USER command` automatically open `USER`'s login shell?
15. What does `sudo -i` do differently from ordinary `sudo -u`?
16. Is `sudo -s` always equivalent to `sudo -i`?
17. Is `sudo -E` permitted on every machine?
18. What problem does `secure_path` typically address?
19. How can `su user` and `su - user` differ in environment/cwd?
20. Why can PAM make `su` behave differently across two machines?
21. Is `runuser` available/portable across all Unix systems?
22. Does `env -i` create a new OS identity?
23. Do caller aliases/functions always appear in a user-switched process?
24. Why can `sudo echo text > protected-file` fail?
25. Does `sudo cmd1 | cmd2` automatically run `cmd2` under the target user?
26. Why must piping stdout from a high-privilege command to a low-privilege command still be security-evaluated?
27. Is `umask` an environment variable or a process creation policy?
28. Does a directory containing a file need execute/search permission when accessing the file?
29. Is `SUDO_USER` unforgeable authentication evidence?
30. Why does UID 0 in a container not necessarily grant full host privileges?
31. Does systemd `User=` mean automatically sourcing that user's `.bashrc`?
32. Must a service using `DynamicUser=` have a home directory?
33. Does `USER 10001:10001` in a Dockerfile automatically create a passwd entry?
34. Does Kubernetes `fsGroup` guarantee every volume is writable?
35. Is a CI job guaranteed to share `HOME`/`PATH` with a developer's terminal?
36. Does Windows check access using the `USERNAME` environment variable or the access token?
37. Does `runas /netonly` switch local `whoami` to the network account?
38. Does UAC elevation always mean switching to another account?
39. Why might Windows Task Scheduler not see mapped drives from Explorer?
40. Does `Start-Process -Credential` guarantee a profile and GUI session identical to a desktop user?
41. After updating Windows User `PATH`, does an old service PID update immediately?
42. Why not use `chmod 777` to solve every access error?
43. Which layers must be checked when a command has the right EUID yet lacks permission to read a file?
44. When needing to run a job as another user, which three state layers should be inspected separately?
45. Outline a safe procedure to debug "command not found" after `sudo -u`.

**Answer hints:** (1) no; (2) no; (3) effective is typically used for permission checks; (4) group permissions/ACLs; (5) no; (6) no; (7) command lookup; (8) no; (9) no; (10) reading/writing wrong config and hijacking; (11) no; (12) SSH agent/socket; (13) can alter loaded code at runtime; (14) no; (15) simulates login environment; (16) no; (17) depends on policy; (18) trusted `PATH` for `sudo` commands; (19) login mode usually resets variables/changes to home; (20) PAM service modules differ; (21) no; (22) no; (23) no; (24) redirection is opened by caller shell; (25) no; (26) sensitive data still flows through the pipe; (27) process file-creation mask; (28) yes; (29) no; (30) user namespaces/capabilities/security modules; (31) no; (32) no; (33) no; (34) no; (35) no; (36) token/SID/ACL; (37) not by default; (38) no; (39) different logon session; (40) no; (41) no; (42) loses permission control; (43) GID/groups, ACL, ancestor directories, mount, policy; (44) credentials, environment, shell/application state; (45) verify target identity → `PATH`/`secure_path` → executable path → launcher/startup → policy and dependencies.

## 71. Conclusion

**Switching users does not mean switching the entire environment.** On Unix, effective UID, groups, and access permissions are process/OS attributes, whereas `USER`, `LOGNAME`, `HOME`, `PATH`, `SHELL`, and `TZ` are data shaped by launchers, policies, and shell startup. On Windows, the access token determines the security context, not `%USERNAME%` or `$env:USERPROFILE` strings.

`sudo -u`, `sudo -i`, `sudo -s`, `su`, `su -`, and `runuser` can yield different outcomes for identity, environment, current directory, and startup behavior. SSH, cron, systemd, containers, Kubernetes, CI, Windows services, and Task Scheduler also have their own launch mechanisms. **No single "switch user" command guarantees creating a full interactive login session across every platform.**

When building automation in **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**, design **least-privilege identity, trusted executables/paths, required environment, and explicit file permissions**. When errors occur, measure the exact identity/token and environment **inside the actual process**, separate shell parsing from authorization, and never broaden permissions to hide an unclear cause. That enables scripts to operate safely, reproducibly, and verifiably whether running in a terminal, service, CI, or container.
