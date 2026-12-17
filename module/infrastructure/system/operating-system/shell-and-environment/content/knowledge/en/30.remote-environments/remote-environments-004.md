# Passing environment variables by client and server policy

A program running in a personal terminal displays Vietnamese text properly, yet when invoked over SSH reports that the locale does not exist. On the local machine, `APP_MODE` was exported, yet the command running on the remote machine cannot see it. A deployment pipeline updates `PATH` successfully on the CI runner, yet the SSH command on the server still picks the wrong Python version. These issues share the same root cause: **a remote process's environment is not an automatic copy of the client's environment**.

This lesson belongs to the **Remote Environments** chapter of module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**, where learners master the shell, paths, quoting, environment variables, stdin/stdout/stderr, pipelines, and exit codes, and practice safe, testable automation across Bash and PowerShell. The direct topic is **passing environment variables under client and server policy**, using SSH/OpenSSH as the primary case study while distinguishing remote command execution, container/CI environments, Windows OpenSSH, and post-login policy layers.

> **Principle:** SSH can carry *requests* to set certain environment variables on a remote session. The client decides **which names/values to offer**; the server decides **which names to accept**. The final value seen by the remote program can also be altered by PAM, startup files, the shell, `sudo`, service managers, and the application itself. Never treat locally `export`ing a variable as a guarantee that the remote process will receive it.

## 1. Three environments to distinguish

In an SSH connection, at least three places can hold variables with the same name:

1. **Client environment**: the environment of the terminal, CI runner, or `ssh` process on the local machine.
2. **Server-side SSH session environment**: the set of variables created by the server for the session after authentication, applying requests and policy.
3. **Remote application process environment**: the final environment inherited and modified by the shell, `sudo`, command wrappers, or the application.

```text
Local machine                                  Remote machine
+---------------------------+                  +-------------------------+
| Shell / CI runner         |                  | SSH server              |
| LANG=vi_VN.UTF-8          |                  | sshd policy             |
| APP_MODE=report           |                  | AcceptEnv ...           |
| PATH=/local/bin:...       |                  +-----------+-------------+
+--------------+------------+                              |
               |                                           v
               v                               +-------------------------+
+---------------------------+   SSH protocol  | Remote session env      |
| SSH client                |----------------->| Accepted names/values   |
| SendEnv / SetEnv policy   |  env requests   | + server-defined values |
+---------------------------+                  +-----------+-------------+
                                                          |
                                                          v
                                               +-------------------------+
                                               | Remote shell / wrapper  |
                                               | rc/profile, sudo, PAM...|
                                               +-----------+-------------+
                                                           |
                                                           v
                                               +-------------------------+
                                               | Application process     |
                                               | Effective environment   |
                                               +-------------------------+
```

Arrows in the diagram indicate a **controlled path**, not copying all variables. A name may exist locally yet never be requested, be requested yet rejected by the server, or be accepted and then modified by a downstream remote layer.

### 1.1. Distinguish variable values from executable lookup

`PATH` is an environment variable, yet its effect on command lookup happens **inside the remote process**. If local `PATH` contains `C:\Tools`, that value is meaningless on remote Linux. Even if the server accepts `PATH`, that does not guarantee the remote command runs the intended binary or has permission to access directories in `PATH`.

### 1.2. Not all connection details are environment

SSH also involves authentication, port forwarding, pseudo-terminals, stdin/stdout/stderr, agent forwarding, and other channels. A request to set an environment variable **does not equate** to transferring files, forwarding an agent credential, or opening a remote desktop.

## 2. Environment variables are process data

On POSIX systems, a new process typically inherits a set of `NAME=value` pairs from its parent/launcher at creation time. In Bash:

```bash
APP_MODE=report
export APP_MODE
printf 'local APP_MODE=%s\n' "$APP_MODE"
```

This makes the variable appear in the environment of **child processes spawned afterward**, depending on how the launcher behaves. It **does not** automatically send the variable over a network connection or modify the environment of a daemon running on another machine.

### 2.1. Local and remote commands evaluate variables in different places

```bash
# Read-only check locally:
printf 'local=%s\n' "${APP_MODE-<unset>}"

# SSH structural example (use authorized hosts only):
# ssh user@trusted-host 'printf "remote=%s\n" "${APP_MODE-<unset>}"'
```

In the SSH pattern, the outer single quotes belong to a **POSIX-like local shell**, so `$APP_MODE` inside is preserved for the remote shell to evaluate. If local uses PowerShell/CMD or the remote default shell is not POSIX, quoting may differ. Never copy multi-layer quoted commands without identifying both shells.

### 2.2. Environment state usually belongs to each session

Two calls to `ssh user@host command` can create two remote sessions with different environments if client config, user account, PAM, connection options, or server policy differ. Do not treat a change inside one interactive remote shell as persistent across all other connections.

### 2.3. Environment is not a secret channel

Environment data can be observed by certain debug tools/processes per OS permissions, logs, crash dumps, or service management mechanisms. Therefore, **do not pass passwords, bearer tokens, or private keys through environment variables by default** merely because the SSH connection is encrypted.

## 3. OpenSSH variable-forwarding flow

During an SSH session, the client can send **environment requests** for the session channel. The server handles requests per policy. In OpenSSH, both sides are commonly configured with these directives:

| Side | Directive | Purpose |
| --- | --- | --- |
| Client `ssh_config` | `SendEnv` | Selects variable names already in the client environment to send |
| Client `ssh_config` | `SetEnv` | Explicitly specifies name/value pairs sent from the client |
| Server `sshd_config` | `AcceptEnv` | Selects which variable names from the client are allowed by the server |
| Server `sshd_config` | `PermitUserEnvironment` | Mechanism to load certain environment from server/user sources; **differs** from `AcceptEnv` |
| Server/PAM/login shell | Separate settings | Can supply/modify environment afterward |

### 3.1. Two policies act as two gates

For a variable flowing through SSH env requests, you typically need:

1. The client has the **value** and chooses to request sending that name, or uses `SetEnv`.
2. The server has a policy **accepting that variable name**.
3. The session is created and the request is processed successfully.
4. Subsequent layers do not alter or clear the value before the program uses it.

Conditions 1 and 2 are **necessary but not sufficient** to guarantee the application receives the final value.

### 3.2. The server does not just "accept whatever the client sends"

A client may attempt to send `APP_MODE`, yet if the server does not have `AcceptEnv APP_MODE`, that variable will not enter the session environment. This is intentional so servers are not easily manipulated by arbitrary client process-environment overrides.

### 3.3. Do not conflate SSH implementations

The concepts `SendEnv`, `SetEnv`, and `AcceptEnv` below describe OpenSSH. Another SSH server or OS-specific build may support a different option set, include extra PAM/Windows policies, or treat special variables differently. Always verify the actual version/implementation in production.

## 4. Client `SendEnv`: picking existing variables to offer

In the OpenSSH client configuration file—typically `~/.ssh/config` on Unix-like systems and the corresponding OpenSSH user config path on Windows—you may see:

```sshconfig
# Client configuration example, not a recommendation for system-wide use:
Host report-host
    HostName report.internal.example
    User reporter
    SendEnv LANG LC_*
```

Meaning:

- `Host report-host` scopes the config block to matching host aliases.
- `SendEnv LANG LC_*` lets the client look for matching environment names.
- `LC_*` is a pattern matched per OpenSSH client syntax; **it does not mean every `LC_*` variable exists**.
- This is an **intent to send**, not a command creating `LANG`/`LC_*` and not forcing the server to accept.

### 4.1. Nonexistent variables are not created automatically

Suppose local lacks `LC_TIME`. `SendEnv LC_TIME` does not synthesize `LC_TIME=...` for remote; it requests sending the variable if present per client rules.

In Bash:

```bash
printf 'LANG=%s\n' "${LANG-<unset>}"
printf 'LC_TIME=%s\n' "${LC_TIME-<unset>}"
```

These commands are read-only. A variable set to an empty string must also be distinguished from an unset variable depending on the consumer; never rely on a single `echo` snippet to cover all cases.

### 4.2. Default configurations differ across machines

Some distributions ship a default `SendEnv LANG LC_*`, while others do not. User config files, system config files, and command-line options all contribute to effective options. Never claim "OpenSSH always forwards locale automatically" without checking both client configuration **and** server `AcceptEnv`.

### 4.3. Do not forward the entire environment for convenience

Overly broad patterns can include unintended names. Variables such as `PATH`, `PYTHONPATH`, `LD_*`, `BASH_ENV`, or variables controlling runtimes/linkers/parsers are especially sensitive in remote execution. Use a **minimal allowlisted set of names** approved for a specific purpose.

## 5. Server `AcceptEnv`: list of permitted names

In the OpenSSH server's `sshd_config`, an administrator can configure:

```sshdconfig
# Server policy illustration only; do not apply automatically:
AcceptEnv LANG LC_*
```

This allows the server to consider accepting environment requests whose **names match**, without guaranteeing:

- That the client sent the variable.
- That the value is a locale installed on the server.
- That the value passes business schema validation.
- That the remote program does not change the value after session start.
- That any other client-sent variable will be accepted.

### 5.1. The server retains decision authority

If a client offers `APP_MODE=report` while the server only accepts `LANG` and `LC_*`, `APP_MODE` will not pass through `AcceptEnv`. Administrators can extend the whitelist only after reviewing purpose, risk, and client/session identity.

### 5.2. `AcceptEnv *` is a risky choice

Accepting every client-proposed variable name can influence executable paths, dynamic loaders, language runtimes, shell initialization, and remote command behavior. Environment names **are not harmless data by default**. Never set `AcceptEnv *` just to work around a `LANG` or `APP_MODE` issue.

### 5.3. `AcceptEnv` is not value validation

Suppose the server allows `LC_TIME`. A client could send `LC_TIME=xx_YY.UTF-8` which is not installed on the server, or send an invalid string. `AcceptEnv` filters by **name**, not as a full validator for **value**, source, or encoding. Applications must validate values against their own contract.

### 5.4. Permission requirements and config changes

`sshd_config` is system configuration, usually requiring admin privileges to edit/reload. Never edit, reload, or restart an SSH server remotely just to test a lesson: mistakes can sever administrative access or alter security policy for all users. The server examples above are solely for understanding policy.

## 6. Combined result of `SendEnv` and `AcceptEnv`: check both sides

A useful reasoning table:

| Client | Server | Local value | Result via SSH env request |
| --- | --- | --- | --- |
| Has `SendEnv APP_MODE` | Has `AcceptEnv APP_MODE` | `APP_MODE=report` exported | Can enter the remote session |
| Has `SendEnv APP_MODE` | Does not accept that name | Value set | Not forwarded by this mechanism |
| Does not request sending `APP_MODE` | Has `AcceptEnv APP_MODE` | Value set | No corresponding request from client |
| Has `SendEnv APP_MODE` | Has `AcceptEnv APP_MODE` | Variable absent in client environment | Typically nothing to send |
| Has `SetEnv APP_MODE=report` | Has `AcceptEnv APP_MODE` | Local variable unnecessary | Client can send declared value directly |
| Has `SetEnv APP_MODE=report` | No `AcceptEnv APP_MODE` | Irrelevant | Server may reject the request |
| Has `SendEnv LANG` | Has `AcceptEnv LANG` | Local locale absent remotely | Request may be accepted, yet application reports locale unavailable |

The table covers **the SSH client-to-server forwarding path**. If a remote shell/PAM/app sets `APP_MODE` itself, the application can still see the variable even if no SSH request was accepted.

### 6.1. Do not infer policy from a single variable observation

Seeing `LANG=en_US.UTF-8` inside a remote shell **does not prove** the client just forwarded `LANG`. The server might set it via PAM, account config, default locale, or startup scripts. To tell them apart, run a controlled test with a non-secret value and inspect config on both sides.

### 6.2. A server whitelist is only one layer of control

Once a user has logged in and can run a shell, they can assign variables to commands per shell rules. `AcceptEnv` controls **values arriving via SSH env requests at session creation**; it is not designed to stop an authenticated user from running commands with custom environments.

## 7. Client `SetEnv`: sending explicitly specified values

Unlike `SendEnv`, which selects variables from the local environment, `SetEnv` in the OpenSSH client specifies name/value pairs sent with the SSH session.

```sshconfig
# Client config example, containing no secrets:
Host report-host
    HostName report.internal.example
    User reporter
    SetEnv APP_MODE=readonly
```

When the server has `AcceptEnv APP_MODE` and no downstream layer overrides it, the remote program can receive `APP_MODE=readonly`.

### 7.1. `SetEnv` does not bypass `AcceptEnv`

Setting a value directly on the client does not make the server accept that variable name by default. It is still an SSH env request and must comply with server policy.

### 7.2. Using command-line options to test a single connection

In environments with a supporting OpenSSH client:

```sh
# Illustrative only; never connect to unauthorized hosts:
# ssh -o SetEnv=APP_MODE=readonly reporter@trusted-host 'printenv APP_MODE'
```

This expresses a **proposed** value. The outcome still depends on server config, login startup, and the remote shell/OS. Never use `SetEnv=TOKEN=...` to pass secrets: values can leak via process command lines, configs/logs, or debug output.

### 7.3. Direct values are not shell commands

`SetEnv APP_MODE=readonly` specifies a name/value pair to the SSH client; it is not equivalent to running `APP_MODE=readonly some-command` inside the remote shell. The two paths differ in timing, control, quoting, and trust boundaries.

### 7.4. When both `SendEnv` and `SetEnv` are present

Do not design workflows that rely on "which directive wins" if the same variable name is configured multiple times or overridden remotely. Choose **one clear value source** per name and verify the behavior of your exact OpenSSH version instead of declaring conflicting rules.

## 8. `TERM` and pseudo-terminals are a special case

In OpenSSH, `TERM` is normally sent/set when an **SSH session requests a pseudo-terminal (PTY)**. Under common OpenSSH behavior, `TERM` for a PTY is handled specially and does not require an `AcceptEnv` whitelist entry like arbitrary variables.

### 8.1. Interactive session vs. remote command

```sh
# Syntax illustration; host/user must be authorized:
# ssh reporter@trusted-host
# ssh -t reporter@trusted-host 'printf "%s\n" "$TERM"'
# ssh -T reporter@trusted-host 'printf "%s\n" "${TERM-<unset>}"'
```

- `-t` requests a pseudo-terminal; suitable for commands genuinely needing a TTY.
- `-T` disables requesting a PTY; usually suitable for automation needing clean streams.
- Do not assume `TERM` has an expected value without a PTY.
- A client/server/remote shell may set `TERM` from another source, so `-T` does not prove the name is **always** absent either.

### 8.2. `TERM` is neither a permission nor a password

`TERM` typically describes terminal type for curses/terminal-aware applications, such as `xterm-256color`. An unsuitable value can break colors, keys, or screen control. It **does not grant a TTY** when no pseudo-terminal exists, nor guarantee the remote host has the matching terminfo entry.

### 8.3. Do not enable `-t` just to make `TERM` appear

A PTY can change newline handling, signals, job control, stdout/stderr, and buffering. For tools parsing output programmatically, a PTY can make data streams harder to parse. Request a PTY only when a command genuinely needs a terminal (and is permitted), not as a blanket fix for SSH environment.

### 8.4. `TERM` does not have to come from `SendEnv TERM`

Distinguish a **PTY request** from an **env request**: they are two different messages/processing paths. A server accepting `TERM` during PTY allocation does not imply the server also accepts `PYTHONPATH` or `APP_MODE`.

## 9. Other layers that can create/override remote environment

After the OpenSSH env policy step, an application can receive values from many sources:

| Source | Example | Impact |
| --- | --- | --- |
| Account/sshd defaults | `HOME`, `USER`, `LOGNAME`, `SHELL` per platform | Baseline session values |
| PAM and system config | Locale or policy environment | Adds/modifies variables before shell |
| `sshd_config SetEnv` (if supported) | Server-defined name/value pairs | Distinct from client `SetEnv` |
| User environment per policy | `~/.ssh/environment` / key options | Requires mechanisms like `PermitUserEnvironment` |
| Shell startup files | `.profile`, `.bashrc`, PowerShell profile | Depends on mode and interpreter |
| Command prefix | `LANG=C command` in POSIX shell | Affects only that command per shell semantics |
| `sudo`, `su`, service manager | Filters/replaces environment on identity change | Creates a new boundary |
| Container runtime | `ENV`, Kubernetes env, entrypoint | Processes inside container have separate env |
| Application | App config/defaults/CLI options | Decides final business value |

### 9.1. `PermitUserEnvironment` is not `AcceptEnv`

OpenSSH server has mechanisms allowing environment to be loaded from **server-side** sources such as per-user files or authorized-keys options in permitted configs. This is completely different from local `SendEnv` requests.

Allowing users to control account environment in forced-command/restricted workflows can introduce risks and bypass restrictions, so servers must follow administrative policy. Never enable `PermitUserEnvironment yes` as a generic "fix for SendEnv".

### 9.2. `sshd_config SetEnv` is a separate server setting

Some OpenSSH versions support `SetEnv` in **server configuration** to define environment. Do not confuse it with `SetEnv` in **ssh client config**: the names match, yet their roles differ. Available directives and evaluation order must be checked against the server's build/sshd manual.

### 9.3. PAM and locale

A Linux machine using PAM can apply `pam_env` or default locale settings before launching the shell. Depending on the system and ordering, SSH-forwarded environment can be overwritten. Do not alter PAM/global locale files in production without first identifying the actual source of the value.

### 9.4. Switching users/accounts can change the environment completely

If a remote command switches to another user via `sudo`, `su`, or a service manager, the environment may be filtered per policy. A variable that passed SSH `AcceptEnv` **is not guaranteed** to survive across that privilege boundary.

## 10. Remote interactive shells and remote commands have different startup

These two calls are not fully equivalent:

```sh
# Illustrative with authorized host only:
# ssh reporter@trusted-host
# ssh reporter@trusted-host 'command -v python3'
```

In the first call, SSH may allocate a PTY and launch an interactive shell session; in the second, the server typically runs the remote command using the account's shell non-interactively. Startup files, `PATH`, prompts, functions, and aliases may differ.

### 10.1. Bash login/non-login, interactive/non-interactive

Bash follows startup-file rules depending on invocation mode; relying solely on `.bashrc` is not enough:

- **Interactive login shell:** uses login startup files per Bash conventions.
- **Interactive non-login shell:** commonly reads `~/.bashrc`.
- **Non-interactive Bash:** does not automatically read all interactive startup files; may check mechanisms like `BASH_ENV` in supported cases.
- **Remote non-interactive Bash:** has special details when launched by sshd/rshd under certain conditions, so do not assume one single rule for all Bash builds.

To verify, inspect the actual command, interpreter, and process mode. Never build production systems assuming "every `ssh host command` reads `~/.bashrc`".

### 10.2. The remote shell might not be Bash

The remote login shell could be `sh`, `zsh`, `fish`, a restricted shell, or on Windows OpenSSH, PowerShell/CMD as configured. Therefore, a remote command string `export NAME=value; ...` is not portable across all hosts.

### 10.3. Shell functions and aliases differ from exported environment

An alias `alias python=python3.12` on the client is not sent via `SendEnv` as an environment variable. Nor does the remote shell inherit client functions, history, prompts, or shell options. Specify explicit executable paths and toolchains in remote jobs.

### 10.4. Startup output can break protocols

If `.bashrc` or a remote profile prints a banner, debug `echo`, or terminal colors to stdout during a non-interactive SSH command, a client parsing JSON/CSV or running `scp`/`sftp` can be disrupted. Machine-readable protocols need an explicit output contract, avoiding arbitrary startup output without an interactive TTY.

## 11. Two different paths: SSH environment requests vs. remote commands

This is the most important distinction to avoid configuring the wrong side.

### 11.1. Path A — Client proposes forwarding a variable over the SSH protocol

Local Bash example:

```bash
APP_MODE=readonly
export APP_MODE

# Do not run unless the host is authorized:
# ssh -o SendEnv=APP_MODE reporter@trusted-host 'printf "%s\n" "${APP_MODE-<unset>}"'
```

Here `APP_MODE` exists in the `ssh` client's environment; `SendEnv` asks to send it, while the server must accept `APP_MODE`. The remote result can still be affected by startup/policy.

### 11.2. Path B — Remote shell sets a variable for a single command

```sh
# Structural example; use authorized hosts only:
# ssh reporter@trusted-host 'APP_MODE=readonly /usr/bin/printenv APP_MODE'
```

In pattern B, `APP_MODE=readonly` is parsed by the **remote shell** as an assignment prefix before the executable. This is not a `SendEnv` request; it happens **after** the command reaches the remote machine. The user must have permission to run the command, and the server may enforce forced commands/restricted shells.

### 11.3. Comparing the two approaches

| Criterion | SSH env request | Setting variable in remote command |
| --- | --- | --- |
| Where the value is chosen | Client `SendEnv`/`SetEnv` | Remote command string |
| Needs server `AcceptEnv`? | Yes, per OpenSSH policy for that name | Not for the shell assignment itself |
| Parsed by remote shell? | Normally not as command string syntax | Yes, when using shell assignment syntax |
| Usable with fixed remote commands? | Yes, if policy permits | Must design an appropriate wrapper/command |
| Exposure to quoting bugs | Low on request value; still needs validation | High if data is concatenated into command string |
| Suitable for secrets? | Not by default | Not by default; command line leaks easily |
| Can be overridden on server? | Yes | Yes, by wrappers/children/app afterward |

### 11.4. `APP_MODE=value ssh ...` does not mean remote gets the variable

```bash
APP_MODE=readonly ssh reporter@trusted-host 'printenv APP_MODE'
```

An assignment before `ssh` only provides `APP_MODE` to the **local SSH client process**. If the client does not request `SendEnv APP_MODE`, or the server rejects `APP_MODE`, this **does not give** the remote process the variable. To check propagation, inspect both client options and server policy.

### 11.5. User-assigned variables do not mean policy is pointless

If a user has a valid remote shell, they can set `APP_MODE` in their own command. That does not make `AcceptEnv` meaningless: it controls *environment inputs at SSH session creation*, which matters especially for restricted commands, wrappers, and environments disallowing arbitrary shells.

## 12. Quoting: local and remote shells parse at different times

An SSH command typically traverses at least two parsing layers:

```text
User types command
    |
    v
Local shell parser (Bash / PowerShell / CMD)
    |
    v
SSH client builds remote command string
    |
    v
SSH server passes command to remote shell/command handler
    |
    v
Remote interpreter parser + application arguments
```

A command valid in local Bash is **not guaranteed** valid when the remote shell is PowerShell or CMD.

### 12.1. Letting the variable expand remotely in local Bash

```bash
# Syntax illustration; only run on authorized hosts:
# ssh reporter@trusted-host 'printf "remote LANG=%s\n" "${LANG-<unset>}"'
```

Outer single quotes stop local Bash from expanding `$LANG`. SSH transmits a command string containing `$`, and the remote POSIX shell evaluates it.

### 12.2. Local double quotes can expand too early

```bash
# Illustrative only; not recommended for passing dynamic data:
# ssh reporter@trusted-host "printf '%s\n' '$LANG'"
```

Here local Bash substitutes `$LANG` before starting SSH. If the value contains quotes or control characters, the remote command may parse unintended code. **Never build remote code by embedding untrusted values into shell command strings.**

### 12.3. Quotes may need to survive multiple layers

In `ssh host 'printf "%s\n" "$VAR"'`, the **local shell's** single quotes are stripped locally, whereas double quotes around `"$VAR"` remain in the command string to be interpreted by the **remote shell**. When the remote shell is not POSIX-compatible, those symbols can mean something else.

### 12.4. Do not confuse environment forwarding with argument passing

An application may accept a value via a flag `--mode=report` or stdin. That is **passing data to the application**, not issuing an environment request. For data requiring strict type/encoding checks rather than process-wide config, CLI args or structured stdin may be preferable.

### 12.5. Dynamic data should travel over data channels, not become code

Example from local Bash sending **non-secret data** over stdin to a fixed remote command:

```bash
# Illustrative; assumes POSIX-compatible remote shell and authorized host:
# printf '%s\n' 'data text' | ssh -T reporter@trusted-host 'cat'
```

Here `data text` travels over stdin and never becomes commands for the remote shell to parse. However, the remote process can still log/write data; **do not treat this as a default secret channel**.

### 12.6. Shell injection does not vanish over encrypted SSH

SSH protects the transport, not bugs like `sh -c "$untrusted"`, `eval`, `Invoke-Expression`, or command strings built from user input. Forwarding a variable via SSH env requests also does not guarantee an application uses the value safely; you must still validate paths, modes, URLs, or parser inputs in the application.

## 13. Locale is the most common environment forwarding case

Many OpenSSH setups use `SendEnv LANG LC_*` on the client and `AcceptEnv LANG LC_*` on the server. This helps interactive programs display messages, dates, and character handling according to local preferences **when the server has the corresponding locale installed**.

### 13.1. Locale variables follow specific precedence

On corresponding POSIX systems, choosing a locale for a category typically checks:

```text
LC_ALL (if non-empty)
  > LC_<category> (if non-empty)
  > LANG (if non-empty)
  > C/POSIX
```

For instance, `LC_ALL=C` remotely can override `LANG=vi_VN.UTF-8` sent by the SSH client, even when the server accepts `LANG`.

### 13.2. The locale name must exist on the **server**

```sh
# Read-only commands run inside a remote Unix process:
locale -a
locale charmap
```

`locale -a` lists locales recognized by the system; `locale charmap` displays the effective charmap of the process calling the utility. A client sending `en_US.UTF-8` does not install that locale on a container/remote host.

### 13.3. `C` and `C.UTF-8` differ

`C`/`POSIX` is the baseline portable locale per POSIX; `C.UTF-8` is common on many systems yet **not guaranteed present on every Unix**. If an application requires UTF-8, verify via `locale -a` or runtime encoding rather than assuming `C.UTF-8` always exists.

### 13.4. Locale can affect fragile parsers

Tools like `sort`, `date`, `grep`, number formatters, or message translations can vary output by `LC_COLLATE`, `LC_TIME`, `LC_CTYPE`, `LC_NUMERIC`, and `LC_MESSAGES` where implemented.

For scripts generating machine-readable data, never parse localized human-readable messages. Use structured output, exit codes, or fix the locale **only for the specific step needing it**.

### 13.5. Locale is not file encoding conversion

`LANG=vi_VN.UTF-8` does not transcode CSV/JSON bytes from another encoding to UTF-8. Stream encoding, file encoding, and terminal encoding are separate layers. If Vietnamese text renders incorrectly, inspect writers, readers, and raw bytes before changing `LANG` alone.

## 14. `TERM`, `LANG`, timezone, and PATH have different effects

| Variable | General role | Risk when forwarded carelessly |
| --- | --- | --- |
| `LANG` | Fallback locale for categories | Missing server locale, altered messages |
| `LC_CTYPE` | Charmap/character classification | Altered regex/multibyte behavior |
| `LC_COLLATE` | Sorting/matching rules | Unstable sort output |
| `LC_TIME` | Date/time formatting | Scripts misparsing day/month names |
| `LC_NUMERIC` | Number formatting | Different decimal separators |
| `TERM` | Terminal type when PTY is present | Different terminfo/display/control codes |
| `TZ` | Process timezone in supporting apps | Wrong timestamps/date logic |
| `PATH` | Command lookup | Running wrong binary, incompatible path format |
| `PYTHONPATH` | Python import search path | Loading unintended modules |
| `LD_LIBRARY_PATH` | Dynamic loader on some Unixes | Loading untrusted libraries or crashing |
| `BASH_ENV` | Non-interactive Bash startup file in matching cases | Running unapproved startup code |
| `NODE_OPTIONS` | Node runtime options | Altering process startup/behavior |

### 14.1. "Forward everything to match" is the wrong goal

Local may run Windows/PowerShell while remote runs Linux/Bash; path and runtime conventions differ. Sending a local `PATH` or loader path to the server can make command lookup **less reliable**.

### 14.2. Keep machine output stable in the application

For timestamps, prefer standard formats with explicit timezone/offset; for byte-order sorting in POSIX, use `LC_COLLATE=C` solely for the sort command (when `LC_ALL` does not override); for JSON, use a standard encoder. Do not force locale `C` for the **entire session** if the app needs Unicode.

## 15. Whitelist policy: minimal names, validated values, no secrets

A secure policy typically spans multiple layers:

1. **Client picks minimal names** to send.
2. **Server whitelists exact names** serving the use case.
3. **Application validates values** against schema/ranges.
4. **Process runs with least privilege**.
5. **Logs never expose sensitive values**.
6. **Monitoring checks real outcomes**, not merely variable presence.

### 15.1. Choose explicit names rather than broad wildcards

Instead of `SendEnv *` / `AcceptEnv *`, if locale is genuinely needed, consider only approved `LANG LC_*`. If an app needs `APP_MODE`, accept only `APP_MODE` and validate permitted values (e.g., `readonly`, `report`), never turning it into arbitrary command or secret path selection.

### 15.2. Watch out for variables affecting code loading

Names like `PYTHONPATH`, `LD_PRELOAD`, `LD_LIBRARY_PATH`, `BASH_ENV`, `ENV`, or `NODE_OPTIONS` can dictate which modules, libraries, or startup code a runtime loads. Accepting these from a client can undermine forced-command/restricted workflows.

### 15.3. Locale variables should also be treated as untrusted input

Even `LANG` or `LC_ALL` can influence parsers, regexes, and libraries. Never skip validation on machine-readable data just because a variable is named "locale", especially in tools handling files, record separators, or date strings from client inputs.

### 15.4. Even a trusted SSH connection does not mean trusted app config

A user permitted to SSH is not necessarily permitted to pick any application or modify every runtime variable. Apply **least privilege** per user/host/command and never confuse authentication with authorization for each variable/config.

## 16. Inspecting client policy without connecting remotely

With an OpenSSH client supporting `-G`, you can print the configuration **after client-side matching rules are evaluated**:

```sh
# Read-only local SSH configuration; opens no SSH session:
ssh -G report-host
```

Output can be long and contain usernames, proxy commands, identity file paths, or host aliases; do not paste it verbatim into public logs/tickets.

### 16.1. Lines to look for in the output

```text
sendenv ...
setenv ...
user ...
hostname ...
port ...
proxyjump ...
requesttty ...
```

Exact field names/formats depend on OpenSSH version. `ssh -G` tells you **what the client intends to configure**, not whether the server accepts `APP_MODE` or what variable the app ultimately sees.

### 16.2. Looking at `SendEnv` alone is insufficient

If local config matches multiple `Host`/`Match` blocks, order and option-selection semantics affect the effective configuration. OpenSSH applies option-specific rules; do not assume a line at the bottom of `~/.ssh/config` automatically overrides every earlier declaration.

### 16.3. A host alias is not the real hostname

An alias `report-host` may point to `report.internal.example` via `HostName`, `ProxyJump`, or a bastion. When debugging, identify the real selected host/config entry while keeping private DNS, account names, and key paths out of public reports.

### 16.4. `ssh -G` does not replace access verification

The command verifies neither network connectivity, host key, authentication, server policy, nor ability to run a remote command. It solely provides evidence of the SSH client's **local configuration** for the target host.

## 17. Inspecting server policy: what you can inspect vs. what needs admin rights

Common OpenSSH servers read `sshd_config`, which may also be shaped by `Include` or `Match` blocks.

### 17.1. Never edit the server just to test one variable

Before altering `AcceptEnv`, understand organizational policy, user/host matches, included files, and impact on all SSH sessions. A bad edit can sever remote access or widen environment injection for restricted accounts.

### 17.2. `sshd -T` prints effective configuration when permitted

On many OpenSSH servers, an administrator can run:

```sh
# Illustrative; run only with administrative/inspection authorization on the server:
# sshd -T
```

This prints effective configuration per server syntax and implementation; configs with `Match` may also require `-C` specifying user/host/address context.

**Caution:** `sshd -T` does not run the remote app or prove a session received any variable; on some hosts it requires specific executable paths/privileges. Clean output is not permission to change `AcceptEnv`.

### 17.3. Match blocks make policy vary by connection

A server can set policy per account, source address, group, or other supported conditions. Thus user A might receive `APP_MODE` while user B does not on the very same host. When diagnosing, record the **remote account and connection context** instead of broadly claiming "the server accepts the variable".

### 17.4. Windows OpenSSH server has a different configuration location

On Windows, the Windows-provided OpenSSH Server normally uses a server configuration file like `C:\ProgramData\ssh\sshd_config`, not `/etc/ssh/sshd_config`. Although the file uses OpenSSH syntax, default shell, profiles, service identity, and Windows environment semantics differ from Linux. Administrative edits still require proper privileges.

## 18. Checking a variable in a remote process with minimal data exposure

When authorized to run remote commands on the target machine, use **non-sensitive values** and check only the specific variable rather than dumping the entire environment.

### 18.1. With a remote POSIX shell

```sh
# Template only; replace host/user with authorized targets:
# ssh -T reporter@trusted-host 'printf "APP_MODE=%s\n" "${APP_MODE-<unset>}"'
```

Output `<unset>` shows that **the process running that command** does not see the variable, though it does not yet show which stage dropped it.

### 18.2. Check locally before comparing remotely

```bash
printf 'local APP_MODE=%s\n' "${APP_MODE-<unset>}"
printenv APP_MODE
```

`printenv` is present on many Unix-like OSes, though not every shell/platform; it usually returns nonzero if the name is absent. In CI, **do not print secret values**; inspect only approved test names/values.

### 18.3. A sentinel value helps distinguish sources

In a test environment, pick a **non-secret**, easily recognizable value:

```bash
APP_MODE=env-probe-42
export APP_MODE

# Client still needs SendEnv/SetEnv and server AcceptEnv for the exact name:
# ssh -o SendEnv=APP_MODE -T reporter@trusted-host \
#   'printf "remote APP_MODE=%s\n" "${APP_MODE-<unset>}"'
```

Seeing `env-probe-42` remotely is stronger evidence than seeing a default like `production`. Still, a shell/app on the server might deliberately set that exact test value in setup; final conclusions rest on checking actual policy and flow.

### 18.4. Comparing an SSH session without forwarding vs. requesting forwarding

A clean A/B test uses the same account/host/command while toggling a `SendEnv` or `SetEnv` option for that connection. Keep in mind `SendEnv` might already be set in a system config file; "omitting the option" does not necessarily mean **all forwarding is off**. Verify using `ssh -G` and your OpenSSH version's client options.

### 18.5. Do not print raw `env` as evidence

`env` or `printenv` without arguments can expose secrets or proxy/password variables. Log **variable names and dummy values**, or a Boolean "received/not received" in tests; avoid writing real values into CI logs or tickets.

## 19. When the remote application sees a different value than the initial SSH session

Suppose `APP_MODE=env-probe-42` was accepted by the server, yet the app reads `APP_MODE=readonly`. Possible causes:

- A shell startup file re-exports `APP_MODE`.
- A wrapper script explicitly sets a default.
- `sudo` filters variables and the app falls back to its own default.
- A service manager invoked from the shell launches the process with a different environment.
- Container entrypoint or runtime override.
- The app loads a config file with higher precedence than environment.
- Variable name collides with a framework-specific variable.

### 19.1. Measurement location matters more than measurement count

`ssh host 'printenv APP_MODE'` inspects the environment of **that remote command's shell/process**. If the real application runs via `sudo -u appuser systemctl start ...`, the value the app receives may differ. Diagnose inside **the actual business-execution process**, not just a similar SSH command.

### 19.2. Child processes can alter the environment for grandchildren

A wrapper might do:

```sh
APP_MODE=readonly
export APP_MODE
exec /opt/example/bin/report
```

Here the value comes from the wrapper, even if the initial SSH env request carried something else. Do not expand `AcceptEnv` to fix behavior caused by the application's own wrapper.

### 19.3. Configuration applies by order and timing

A shell/profile might read a variable before a startup hook updates it; an already-running service might not pick up config changes either. Environment is **process-lifecycle** state, not a globally synchronized live map.

## 20. `sudo` and remote environment: two independent policy layers

After the SSH server accepts environment variables, a command may switch identity via `sudo`. Many `sudoers` setups apply policies like `env_reset` or keep/drop variable lists.

```sh
# Diagnostic illustration; do not run sudo on unauthorized hosts:
# ssh reporter@trusted-host 'id -u; sudo -n -u appuser id -u'
```

`sudo -n` specifies non-interactive mode: if a password/prompt is needed, it normally **fails instead of waiting for input**. The command still performs privileged actions, so run only when authorized.

### 20.1. Why is `sudo -E` not the default answer?

`sudo -E` attempts to preserve the current environment when policy allows, yet risks passing `PATH`/loader/runtime variables across a privilege boundary. Sudo policy may deny it. Never use it to bypass security controls or inject the entire local environment into a root process.

### 20.2. Separate SSH access from application privileges

A user allowed to SSH onto a host is not automatically allowed to run apps as root or read secrets. Server `AcceptEnv` grants no filesystem permissions. When an app gets `Permission denied`, check UID/GID/ACL/mount/service policy rather than opening `AcceptEnv *`.

### 20.3. Going from SSH to a systemd service is another step

`ssh host 'systemctl start job.service'` only asks the service manager to start the unit; that service usually gets its environment from the **unit/manager**, not all of the SSH shell's environment. To configure the service, use `Environment=`, `EnvironmentFile=`, credentials, or managed deployment mechanisms rather than expecting `SendEnv` to pass through every layer.

### 20.4. Going from SSH to a container also has no automatic forwarding

`ssh host 'docker exec ...'` or a container orchestration call runs in an environment determined by the container runtime/launcher. Variables received by the host SSH shell do not enter the container unless explicitly passed via runtime APIs/options and allowed by permissions.

## 21. Local PowerShell or CMD: variables and quoting differ from Bash

The OpenSSH client `ssh.exe` can be invoked from Windows Terminal, PowerShell, or CMD. However, **the command is parsed by the local shell first** before reaching the SSH client.

### 21.1. PowerShell sets environment for child processes

```powershell
$env:APP_MODE = 'readonly'

# Check local process:
$env:APP_MODE

# Illustrative; do not connect if host is unauthorized:
# ssh.exe -o SendEnv=APP_MODE reporter@trusted-host 'printenv APP_MODE'
```

`$env:APP_MODE` is an environment variable in the PowerShell process; a newly spawned `ssh.exe` child can inherit it. Still, the server must permit `APP_MODE` via `AcceptEnv`, and remote `printenv` only works when the remote is a Unix-like host with that utility.

### 21.2. CMD has its own syntax

```bat
set "APP_MODE=readonly"
echo %APP_MODE%

rem Illustrative only; server needs AcceptEnv:
rem ssh.exe -o SendEnv=APP_MODE reporter@trusted-host "printenv APP_MODE"
```

CMD expansion like `%APP_MODE%` is not Bash syntax; PowerShell uses `$env:APP_MODE`. If the remote command string is parsed by a different shell, re-construct quoting for **both local and remote parsers**.

### 21.3. User/Machine environment on Windows

Windows stores persistent environment entries per user and machine for future processes per OS rules. They **do not auto-sync** into already-running terminals/processes and never turn local variables into remote ones. A Windows SSH server service may also have a different startup environment from a user's PowerShell terminal.

### 21.4. Local PowerShell sending commands to remote Windows PowerShell

If an SSH server on Windows is configured with PowerShell as its default shell, the command:

```powershell
# Conceptual template; quoting depends on actual default shell:
# ssh.exe account@windows-host '$env:APP_MODE'
```

is evaluated by remote PowerShell syntax when that default-shell config actually applies. POSIX `printenv APP_MODE` or `printf "%s\n" "$APP_MODE"` is **not equivalent** in PowerShell. Do not assume a Windows server's default shell is always PowerShell: it may be CMD or another executable depending on configuration.

### 21.5. In PowerShell, `&` differs from CMD

```powershell
& 'C:\Tools\report.exe' '--mode' 'readonly'
```

`&` in PowerShell is the call operator; CMD uses `&` to chain commands. When crafting multi-layer remote command strings, never translate syntax purely by character appearance.

## 22. Windows OpenSSH server: both SSH policy and Windows environment apply

On a Windows host running OpenSSH Server:

- Server configuration is typically managed under `C:\ProgramData\ssh\sshd_config`.
- The SSH service has the lifecycle and access token of a Windows service.
- The remote user may have a Windows user profile and account/logon environment variables.
- The SSH default shell can be configured and need not match the shell opened in Windows Terminal.
- NTFS ACLs and Windows filesystem paths govern actual permissions and paths.
- Locale/culture and code pages do not share POSIX `LANG`/`LC_*` semantics.

### 22.1. `LANG` does not force .NET culture to change

Passing `LANG=vi_VN.UTF-8` over SSH to a Windows process does not automatically change PowerShell's `Get-Culture` or switch file I/O to UTF-8. A POSIX-like native tool might honor `LANG`, whereas a .NET application uses its own culture settings.

### 22.2. PowerShell uses `Get-Culture` to inspect culture

```powershell
Get-Culture
Get-UICulture
$env:LANG
$env:LC_ALL
```

These read-only checks do not modify environment, yet avoid dumping the whole environment when secrets exist. `Get-Culture` reflects the PowerShell runtime's culture mechanism, not proof that `AcceptEnv LANG` worked.

### 22.3. Environment paths on Windows still need file permissions

A job under a Windows SSH account might read `C:\Users\Account\...` yet be denied `C:\ProgramData\App\Secrets` by NTFS ACLs. `AcceptEnv` cannot grant file read access. Check the account/token, parent directories, DACLs, share permissions, and service policy.

### 22.4. Do not apply Linux commands verbatim on Windows

`locale -a`, `printenv`, `id -u`, `/bin/sh`, or `sudo -u` are not present by default on a Windows OpenSSH server. Pick tools matching the target OS/runtime and verify in an actual process.

## 23. Agent forwarding, X11 forwarding, and port forwarding are not `SendEnv`

Several SSH features share the word "forwarding"; keep their trust boundaries clear:

| Feature | Purpose | Is it `SendEnv`/`AcceptEnv`? |
| --- | --- | --- |
| Environment forwarding | Propose names/values for the remote session | **Yes** |
| SSH agent forwarding (`-A`) | Let remote access agent capabilities over a dedicated channel | No |
| X11 forwarding (`-X`/`-Y`) | Forward X11 traffic and related display settings | No |
| Local/remote port forwarding (`-L`/`-R`) | Forward TCP/Unix-socket connections | No |
| ProxyJump (`-J`) | Reach target via a jump host | Not an environment-copy mechanism |
| `scp` / `sftp` | Transfer files via corresponding protocol | Not environment variables by default |
| `ssh` stdin/stdout | Data streams for remote command | Do not automatically become environment |

### 23.1. `SSH_AUTH_SOCK` is not just a name needing `AcceptEnv`

When SSH agent forwarding is enabled and supported by the server, the remote session can receive the `SSH_AUTH_SOCK` socket path variable to use the agent channel. That is part of the agent-forwarding mechanism, not proof that the server accepts arbitrary variables via `AcceptEnv`.

**Safety:** Only enable agent forwarding when genuinely needed and the remote host is trusted, because a compromised remote side can use the agent channel within session bounds. Never turn on `-A` just to make `APP_MODE` appear.

### 23.2. `DISPLAY` from X11 does not prove `SendEnv`

`DISPLAY` may be set by X11 forwarding/remote display setup. It does not imply `LANG` or `APP_MODE` are allowed to be forwarded. Never lump every "visible remote variable" into the same SSH env request source.

### 23.3. A jump host does not automatically copy variables like a shell

With `ssh -J jump target`, the jump host may act strictly as a transport/proxy to the target, not a shell session whose environment you read. Client `SendEnv` and **target server** `AcceptEnv` policies still govern the actual session.

### 23.4. File transfer is not environment configuration

`scp` and `sftp` move file contents via their own mechanism; do not treat them as "exporting variables from local to remote". Conversely, uploading an untrusted `.env` file and running `source` on the server is a code-execution risk, not safe configuration.

## 24. I/O streams and exit codes when running remote commands

An SSH remote command involves both environment and **stream semantics**.

### 24.1. Remote output can arrive on local stdout/stderr

```sh
# Syntax illustration only:
# ssh -T reporter@trusted-host 'printf "status=ok\n"'
```

When the remote command runs, output is forwarded back locally over SSH channels. If a startup script prints a banner, extra lines can cause local parsers to misread machine-readable data.

### 24.2. `-T` and `-n` handle two different concerns

- `ssh -T`: do not request a pseudo-terminal.
- `ssh -n`: redirect stdin from `/dev/null` per OpenSSH client behavior, useful to stop SSH from reading a loop's stdin.
- `ssh -t`: request a pseudo-terminal.

`-n` does not "block environment variables" and `-T` does not "silence stdout". Pick options according to actual input/terminal requirements.

### 24.3. SSH can consume loop input

In local Bash:

```bash
# Illustrative; never run from an unverified host list:
# while IFS= read -r host; do
#   ssh -n -T "$host" 'printf "reachable\n"'
# done < hosts.txt
```

Without detaching stdin, an `ssh` child can read data from `hosts.txt` that the parent loop still needs. `-n` prevents that. In real automation, validate the host list/known-host trust and handle status/timeouts rather than iterating over arbitrary user-entered hosts.

### 24.4. SSH exit status is not always the application's status

OpenSSH `ssh` usually returns the remote command's exit status if execution occurred, or **255** on connection/SSH errors. Remote applications can also deliberately exit 255, so **you cannot distinguish all cases from the number 255 alone**.

Transport error causes include network timeout, host key verification failure, authentication failure, channel request failure, or server disconnect. Do not blame everything on "remote script exited 255".

### 24.5. Capturing status immediately in Bash

```bash
# Check template only; do not connect to hosts autonomously:
# ssh -T reporter@trusted-host 'exit 7'
# status=$?
# printf 'ssh status=%s\n' "$status"
```

`$?` holds the exit status of the immediately preceding command in the shell. Inserting `echo`, `grep`, or a pipeline before saving status can overwrite it.

### 24.6. Capturing status in PowerShell

```powershell
# Pattern with authorized host:
# ssh.exe -T reporter@trusted-host 'exit 7'
# $code = $LASTEXITCODE
# Write-Output "ssh status=$code"
```

PowerShell's `$LASTEXITCODE` reflects the most recent native executable; do not confuse it with Boolean `$?`. In CMD, applications can read `%ERRORLEVEL%` with its own expansion caveats. All automation must propagate status properly per shell.

### 24.7. Pipelines can mask SSH errors

```bash
# Do not inspect only grep's status and infer SSH succeeded:
# ssh reporter@trusted-host 'some-command' | grep 'ok'
```

In many shells, pipeline status defaults to the last command. In Bash, `pipefail` helps catch failing stages, yet you still must separate network, authentication, and application exits. Do not rely on `grep` over human text as a machine-readable API.

## 25. Reliability: timeouts, retries, and idempotency

Successfully forwarding environment does not guarantee the command succeeds; networks can drop, apps can fail midway, or remote hosts can restart.

### 25.1. Timeouts are needed at multiple layers

- SSH connect timeout when connections cannot be established.
- Client/system network/session keepalive timeouts where suitable.
- Application timeouts for remote APIs/databases.
- Job deadline/kill policy in CI/scheduler.
- Cleanup budget and recording partial outputs.

SSH's `ConnectTimeout` option applies to connection establishment, not as a bound on total remote command execution time.

### 25.2. Retries can execute tasks twice

If the SSH channel drops before the client receives a response, the remote app may already have committed data. Blind retries can cause duplicate processing. For operations with side effects, use **idempotency keys**, transactions/checkpoints, and business state checks.

### 25.3. Do not trust SSH success just because output appeared

A remote script can print `success` and then fail and exit nonzero; or a wrapper might swallow a child's exit code. Combine exit status, structured output, and target-side postconditions.

### 25.4. Logging should separate transport errors from application errors

Record three layers concisely: connection/authentication, remote command launch, and remote application outcome. Never log private keys, secret environments, authentication tokens, or full verbose traces of unauthorized hosts.

## 26. Playbook for diagnosing a variable missing on remote

When `APP_MODE` exists locally yet is absent remotely, follow the chain of evidence:

### Step 1 — Identify where the command runs

Note local OS/shell, OpenSSH client version, remote OS/default shell, and actual command. A remote Bash snippet will fail if the remote default shell is PowerShell.

### Step 2 — Does the variable exist in the local SSH client environment?

In Bash, inspect a non-secret name:

```bash
printf 'APP_MODE=%s\n' "${APP_MODE-<unset>}"
```

In PowerShell:

```powershell
$env:APP_MODE
```

If unset, `SendEnv` will not invent a value. Check export/inheritance when SSH is launched from CI, an IDE, or another script.

### Step 3 — Is the client actually requesting to send that name?

Check effective `SendEnv` or `SetEnv` for the host alias. You can use `ssh -G host` if authorized, keeping sensitive output private. Do not read just one `Host` block in a file when multiple files/Match rules apply.

### Step 4 — Does the server accept that name?

Inspect the `AcceptEnv` policy of the **target sshd server**, including `Include`/`Match` rules per user/connection. This step may require an administrator; never edit or reload the server without authorization.

### Step 5 — Check the value inside a minimal remote process

Run a non-secret variable read command in a compatible shell, such as `printf`/`printenv` on POSIX or `$env:APP_MODE` in remote PowerShell. Distinguish *unset* from *empty value* if business logic cares.

### Step 6 — Verify shell/PAM/wrapper layers

If the server accepts yet the remote value differs, measure before/after startup or wrappers **when permitted**. Check login shells, non-interactive modes, `sudo`, and app config precedence.

### Step 7 — Inspect the real application process

A process launched via systemd, container, task scheduler, or `sudo` may receive a different environment than the SSH shell. Verify inside the business process itself, not just `ssh host 'printenv'`.

### Step 8 — Verify postconditions

After fixing, does the application use the right config, right executable path, return valid status, and produce valid output? Do not stop at "remote now sees APP_MODE".

## 27. Common failure matrix and root-cause layers

| Observation | Suspected layer | Next evidence to gather |
| --- | --- | --- |
| Local `APP_MODE` set, remote unset | SendEnv/AcceptEnv/inheritance | `ssh -G` and server policy |
| Client has `SendEnv`, server lacks `AcceptEnv` | Server policy | Ask admin to check whitelist |
| Client did not export variable in shell | Local process environment | Check export/child process |
| Remote `LANG` differs from local | PAM/server/default/override | Inspect remote source |
| Remote reports unsupported locale | Locale not installed on host | `locale -a` remotely |
| `LC_ALL=C` neutralizes `LANG` | Locale precedence | Inspect categories and overrides |
| `APP_MODE` in SSH shell, app misses it | `sudo`/systemd/container/app | Measure inside app process |
| SSH remote command differs from interactive login | Startup modes/shell | Check shell and startup |
| `python` differs from local machine | PATH/OS/runtime | Absolute interpreter path |
| Windows remote rejects `printenv` | Windows default shell | PowerShell `$env:NAME` or CMD syntax |
| SSH lacks `TERM` under `-T` | No PTY or different source | Check TTY/TERM request |
| `AcceptEnv` allows yet stdout breaks JSON | Startup banner/profile | Separate machine output from banners |
| `ssh -vvv` shows key/auth failure | SSH transport/auth | Do not blame environment |
| Client uses `ProxyJump`, remote value differs | Target session/policy | Check target host, not just bastion |
| SSH exits 255 | Transport or remote exit 255 | Check stderr/connection logs |
| SSH loop skips multiple hosts | Child SSH reads stdin | Use `-n` where appropriate |
| Remote script writes wrong file | CWD/config path/permissions | Inspect working dir and absolute paths |
| Job runs twice after retry | Side effects/idempotency | Business key, checkpoints |
| Credentials leaked in debug output | Verbose logs/env dump | Redact and rotate per policy |

### 27.1. Never fix one variable by opening the entire whitelist

Needing `LANG` does not justify `AcceptEnv *`; needing `APP_MODE` does not justify forwarding `PATH`, `LD_PRELOAD`, or `BASH_ENV`. Server policy changes have broad impact and require review and a rollback plan.

### 27.2. "Permission denied" is not automatically an `AcceptEnv` error

SSH authentication succeeded yet the remote process hits `Permission denied` opening a file? Most likely UID/GID/ACL/mount. `AcceptEnv` selects variable names; it does not grant filesystem rights.

### 27.3. A good remote test has explicit status

For value tests, use a non-secret sentinel, verify both stdout and exit status, and test only on authorized hosts/accounts. Never create dummy variables holding real credential names just to prove forwarding works.

## 28. CI/CD and automation: making configuration reproducible

A local pipeline may run:

```text
CI runner
  ├─ picks SSH client, host key, remote account
  ├─ reads non-secret config from job configuration
  ├─ requests env forwarding if policy allows
  └─ runs remote command or deploy action
                  |
                  v
        Remote sshd + policy
                  |
                  v
        Remote shell / service / container
                  |
                  v
          Application runtime
```

### 28.1. Choose the right **config target**

If the application runs directly inside the SSH session, forwarding a non-secret variable may make sense. If the application runs as a systemd service, Kubernetes workload, or Windows Service, supply configuration through **the target runtime's own mechanism**—do not expect the SSH session environment to be inherited.

### 28.2. Ensure the client has job-scoped config

A CI runner may lack a developer's `~/.ssh/config`, skip `~/.bashrc`, and lose variables exported in an earlier shell step if the pipeline isolates processes/sessions. Use explicit job config and verify the environment of the **actual ssh process**.

### 28.3. Use absolute executable paths for critical steps

Rather than letting remote `PATH` pick a binary that writes critical data, specify tool versions/paths per deployment contract. In POSIX shell:

```sh
# Non-executable example; remote path must belong to a managed environment:
# ssh -T reporter@trusted-host '/opt/example-app/.venv/bin/python -m app.report'
```

The path is illustrative; real apps may still need working directory, config, credentials, network, and permissions.

### 28.4. Machine-readable output formats must stay stable

For status or results returned to CI, prefer JSON/structured formats, status codes, and UTC/offset timestamps. Developer-forwarded locales/encodings can alter sort order, decimal separators, and messages; never build parsers around localized `Success` strings.

### 28.5. CI secrets should not pass via `SetEnv` on the command line

Command-line arguments, shell history, job logs, debug output, and process inspection can expose secrets. If secrets must be delivered, use an approved mechanism: secret manager, host credentials service, short-lived narrowly scoped tokens, or app/protocol channels designed to protect data under your threat model. SSH encryption does not stop secrets from appearing in logs/processes.

### 28.6. Do not disable host key verification for convenience

Before sending commands or data, the SSH client must verify **the genuine server** per host-key trust policy. Disabling host key checking with unsafe options can let the session talk to an unintended machine, leaking environment/data and executing commands on the wrong host.

## 29. Write variable-forwarding contracts as a table, not silent assumptions

A deployment contract can define:

| Name | Owner | Forwarded via SSH? | Validator | Consumer |
| --- | --- | --- | --- | --- |
| `LANG` | User/session preference | Possible when server permits | OS/app for locale name | Human-readable output |
| `LC_TIME` | User/session preference | Possible conditionally | Locale subsystem/app | Date presentation |
| `APP_MODE` | Deployment configuration | Explicit whitelist or remote config | App schema | App runtime |
| `APP_CONFIG` | Deployment/application | Prefer fixed server-side config | Path validator/permissions | App runtime |
| `PATH` | Remote runtime administrator | Never forward arbitrarily from local | Launcher/toolchain policy | Command lookup |
| `PYTHONPATH` | Runtime/application owner | Never accept from untrusted client | Runtime/module policy | Import lookup |
| `TOKEN` | Secret manager | Never forward via env debug samples | Secret delivery policy | Protected app |

### 29.1. Categorizing by ownership

- **User preference:** locale/display, safe to forward when desired.
- **Deployment config:** should be versioned and permission-controlled on the target.
- **Runtime internals:** PATH, loaders, and startup hooks belong to server/runtime management.
- **Secrets:** use dedicated credential delivery, never printed to environment logs.
- **Protocol data:** pass via structured requests/arguments/stdin/APIs rather than abusing environment for large payloads.

### 29.2. Easiest rule to verify: one variable, one owner

If `APP_MODE` can simultaneously be set by client `SetEnv`, server `SetEnv`, shell profiles, container `ENV`, and app config, debugging precedence becomes painful. Pick one owning source and **document permitted overrides**.

### 29.3. Never build protocols on SSH debug messages

`ssh -v`/`-vvv` output is for debugging and changes across versions. Never parse debug lines as a durable API to detect "variable accepted". Use a test app/sentinel, explicit SSH policy, and schema-defined application output.

## 30. Security and testability across every boundary

A quick review checklist for systems using remote SSH:

1. **Client trust:** are the `ssh` executable and client config from trusted sources?
2. **Host identity:** is the host key verified for the intended server?
3. **User authentication:** does the account/key have appropriate privileges without over-privileging?
4. **Forwarded names:** are `SendEnv`/`SetEnv` minimal?
5. **Server authorization:** is `AcceptEnv` a strict whitelist with proper `Match` blocks?
6. **Value validation:** does the app check formats/paths/ranges?
7. **Remote startup:** are shell/PAM/service/container overrides clear?
8. **Filesystem/OS rights:** do processes have exact permissions rather than open access?
9. **Output/status:** are remote stderr/exit codes recorded without exposing secrets?
10. **Replay/idempotency:** when a job loses network, is there state verification before retrying?

### 30.1. Separate transport security from process security

SSH authenticates and encrypts connections as configured. Yet if a user can run arbitrary commands and the app treats environment variables as code/source paths, even a forwarded variable can trigger unwanted behavior. Enforce permission boundaries and validation **on the server**.

### 30.2. Store non-secret values in sensible places

Session preferences like locale fit per-session forwarding. Persistent application configuration usually belongs in server-side config files or service managers. Short-lived secrets need policy-compliant delivery; never turn everything into a broad `AcceptEnv` just to "sync environments".

### 30.3. Observability does not require logging every value

A good log can state: "client requested `APP_MODE`, server whitelisted that name, app selected `readonly` mode, job exited 0" when those values are non-sensitive. You do not need to print raw environments, key material, tokens, or sensitive configs to achieve auditability.

## 31. Practice exercises with answers

The following exercises are primarily **scenario analyses**. Learners are not asked to log into unauthorized machines, modify `sshd_config`, reload SSH servers, or pass real credentials. Hostnames like `trusted-host` and `report-host` are placeholders; live commands should run only in admin-authorized sandboxes/hosts.

### Exercise A — Is local export enough for remote to see a variable?

```bash
APP_MODE=report
export APP_MODE
# ssh reporter@trusted-host 'printenv APP_MODE'
```

**Answer:** No. `export` only supplies the variable to local child processes like `ssh`. You need client forwarding (`SendEnv` or `SetEnv`), server `AcceptEnv` for that exact name, and no downstream overrides.

### Exercise B — Client `SendEnv` without server `AcceptEnv`

Client has `SendEnv APP_MODE`, server only has `AcceptEnv LANG LC_*`.

**Answer:** `APP_MODE` is normally ignored/rejected via SSH env requests because it is not in the server's whitelist. Do not open `AcceptEnv *` just to fix it; review whether `APP_MODE` should be permitted.

### Exercise C — Server permits it, client does not send

Server has `AcceptEnv APP_MODE`; local has `APP_MODE=report` yet client has neither `SendEnv APP_MODE` nor `SetEnv`.

**Answer:** No matching SSH request is sent by the client; a server whitelist never automatically copies local values. The remote app might still get `APP_MODE` from another server-side source, which must be distinguished.

### Exercise D — `SendEnv LC_TIME` when unset locally

```bash
unset LC_TIME
# Client config: SendEnv LC_TIME
```

**Answer:** The client does not fabricate a locale value because of `SendEnv`. If the variable is absent from the client environment, there is no value to offer.

### Exercise E — Does `SetEnv` bypass server policy?

```sshconfig
Host report-host
    SetEnv APP_MODE=readonly
```

**Answer:** No. `SetEnv` still issues an environment request; the server still decides whether to accept `APP_MODE` per `AcceptEnv`.

### Exercise F — Does seeing `LANG` remotely prove it came from local?

**Answer:** No. Locale can come from server defaults, PAM, account profiles, or startup files. Test with a sentinel and check actual policies rather than inferring from a default value.

### Exercise G — Does `AcceptEnv` validate values?

Server has `AcceptEnv LC_TIME`; client sends `LC_TIME=not-a-real-locale`.

**Answer:** The whitelist filters by **variable name**, without proving the value is a valid locale. Remote `locale -a` or application validation determines usability.

### Exercise H — `LC_ALL=C` and `LANG=vi_VN.UTF-8`

Remote shell has `LC_ALL=C` and receives `LANG=vi_VN.UTF-8`.

**Answer:** Under POSIX locale rules, a non-empty `LC_ALL` normally overrides `LANG` and category-specific variables. The app may keep using the `C` locale despite receiving `LANG`.

### Exercise I — Server lacks local's locale

Client has `LANG=en_US.UTF-8`; remote image only has `C`/`POSIX`.

**Answer:** `AcceptEnv` does not install locales. Apps may warn of unsupported locales or fall back. Configure a supported locale in the image or use a compatible value per requirements; never modify global locales blindly.

### Exercise J — `TERM` appears despite not being in `AcceptEnv`

SSH session has a PTY and remote sees `TERM=xterm-256color`.

**Answer:** OpenSSH handles `TERM` as part of PTY requests in standard cases. Do not infer `AcceptEnv *` or that any other variable will be accepted.

### Exercise K — Does `ssh -T` strip `TERM` in all cases?

**Answer:** No. `-T` disables requesting a PTY, so PTY-linked `TERM` propagation may not occur; however, a remote shell/profile can still set `TERM` from another source.

### Exercise L — Does `ssh -t` make machine-readable output more reliable?

**Answer:** No. A PTY can alter newlines, buffering, signals, and stream handling. For JSON/CSV stdout, normally avoid a TTY when the app supports non-interactive mode.

### Exercise M — Where does `APP_MODE=readonly ssh host command` set the variable?

**Answer:** In the **local ssh process's** environment. The variable is not guaranteed to reach the server; forwarding policy or separate remote configuration is needed.

### Exercise N — Remote command sets the variable itself

```sh
# ssh reporter@trusted-host 'APP_MODE=readonly /usr/bin/printenv APP_MODE'
```

**Answer:** This is an assignment parsed by the **remote POSIX shell**, distinct from an SSH `SendEnv` request. It does not prove `AcceptEnv APP_MODE` is enabled.

### Exercise O — Local double quotes and a variable containing quotes

An author interpolates local `"$APP_MODE"` into a remote shell command string.

**Answer:** The value expands locally and becomes code/quotes remotely, causing parsing errors or injection. Never concatenate untrusted input into shell command strings; use argv/data channels/schemas appropriately.

### Exercise P — Local SSH run from PowerShell, remote Linux

```powershell
$env:APP_MODE = 'readonly'
# ssh.exe -o SendEnv=APP_MODE reporter@trusted-host 'printenv APP_MODE'
```

**Answer:** PowerShell sets env for child `ssh.exe` per Windows mechanisms; the server still needs `AcceptEnv`. Remote `printenv` is a Unix-like utility, not a PowerShell cmdlet.

### Exercise Q — Remote Windows does not recognize `printenv`

**Answer:** The default shell may be Windows PowerShell or CMD. Use matching syntax such as `$env:APP_MODE` in PowerShell or `%APP_MODE%` in CMD; identify the server shell before writing commands.

### Exercise R — Does `ssh -G report-host` check server `AcceptEnv`?

**Answer:** No. It prints effective **client-side** configuration without opening a session; server policy/acceptance requires separate evidence.

### Exercise S — Does `sshd -T` show which variables the application received?

**Answer:** No. It inspects server configuration per implementation, not the final environment of an application process. Inspect connection context/`Match` rules and the real process.

### Exercise T — Is `AcceptEnv *` safe because SSH is encrypted?

**Answer:** No. Transport encryption does not make `PATH`/loader/startup-code variables safe input; the server still needs permission-scoped whitelists and application validation.

### Exercise U — Is `PermitUserEnvironment` the same as `AcceptEnv`?

**Answer:** No. One allows user-environment sources stored on the server per policy, while the other accepts specific names from SSH client requests. Both require separate threat-model evaluation.

### Exercise V — Remote script sees `APP_MODE`, yet `sudo` app misses it

**Answer:** `sudo` enforces variable-filtering policies such as `env_reset`. Variables accepted by SSH do not automatically cross privilege boundaries. Do not use `sudo -E` to bypass policy; deliver service config via managed mechanisms.

### Exercise W — SSH shell sees variable, systemd service does not

**Answer:** The service manager starts processes with unit/manager-defined environments. `ssh host 'systemctl start service'` does not forward all variables from the SSH shell into the service.

### Exercise X — SSH to container host, container app lacks `LANG`

**Answer:** Container processes get environments constructed by their launcher/runtime. Variables in the host's SSH session do not automatically appear in the container; configure the container per policy and verify locales inside the image.

### Exercise Y — Local `PATH` forwarded to remote Linux

Local Windows `PATH=C:\Tools;...`, remote POSIX parser expects `:`.

**Answer:** Never forward `PATH` arbitrarily. Two OSes use different conventions; local `PATH` can break remote command lookup or risk executable hijacking.

### Exercise Z — `PYTHONPATH` forwarded because server allowed a wildcard

**Answer:** Python could import modules from unintended paths. `AcceptEnv *` or overly broad wildcards create code-loading risks. Manage runtime/env server-side.

### Exercise AA — Does `SSH_AUTH_SOCK` appearing prove `AcceptEnv SSH_AUTH_SOCK`?

**Answer:** No. Agent forwarding uses its own channel/mechanism; the socket path is set during agent forwarding. It is not evidence that SSH env requests are accepted generally.

### Exercise AB — Does ProxyJump forward the bastion's environment?

**Answer:** Never assume that. A bastion may solely tunnel traffic to the target; the final SSH session's policy depends on the client and target SSH server. Do not treat a bastion shell as an auto-exporter.

### Exercise AC — What is `ssh -n` used for in loops?

**Answer:** It stops the SSH child from consuming stdin needed by the parent loop, per OpenSSH client behavior. It does not block SSH env requests and is not the same as `-T`.

### Exercise AD — What is SSH exit status 255?

**Answer:** Commonly an SSH/transport/authentication error per OpenSSH, though a remote program can also explicitly exit 255. Inspect stderr, logs, and connection state rather than relying on one number.

### Exercise AE — An SSH command prints `Success` yet exits nonzero

**Answer:** Text does not override exit contracts. The command may have printed success and failed in a later step; apps or wrappers must propagate status properly, and clients must verify business postconditions.

### Exercise AF — SSH command works interactively, CI job fails

**Answer:** The CI runner has a different local environment, config, `HOME`, `PATH`, SSH identity, host-key policy, and shell; measure in CI's actual SSH process rather than a developer terminal.

### Exercise AG — Local `.bashrc` has `export APP_MODE=readonly`, remote command misses it

**Answer:** Local `.bashrc` may not be loaded by CI shells; remote shells also do not automatically receive local variables. Check local export, client `SendEnv`, server `AcceptEnv`, and remote command startup.

### Exercise AH — Why not run full `env` remotely while debugging?

**Answer:** It can leak tokens, proxy passwords, account paths, and secret parameters into logs. Use non-secret sentinels or inspect only non-sensitive variables.

### Exercise AI — Can tokens be passed via `SetEnv TOKEN=...`?

**Answer:** Do not adopt this as a standard pattern. Arguments, configs, logs, and process inspection can expose the token, and SSH env policy is not a secret manager. Use an organization-approved credential delivery mechanism.

### Exercise AJ — How to prove the root cause was actually fixed

**Answer:** Verify the client has the variable and request; the server whitelists that exact name; the remote session receives the test value; shell/`sudo`/service layers do not unexpectedly override it; and the app runs the intended executable, returns valid status, and achieves business postconditions. Never rely on a single line of `printenv`.

## 32. Self-check questions

1. **Does variable forwarding over SSH happen automatically on local `export`?** No; client request and server policy are also required.
2. **Which environment is the source for `SendEnv`?** The SSH client process's environment.
3. **What does `SendEnv` do?** Selects local variable names to offer to the SSH session.
4. **What does client `SetEnv` do?** Explicitly specifies name/value pairs to propose sending.
5. **Which side does `AcceptEnv` live on?** The SSH server/`sshd` side.
6. **Does `AcceptEnv` validate values against a schema?** No; it primarily filters by name.
7. **What happens if the client sets `SendEnv` without server `AcceptEnv`?** The request can be rejected.
8. **Does server `AcceptEnv APP_MODE` create a local variable?** No.
9. **Does `SendEnv LC_*` send nonexistent variables?** It does not invent missing variable names.
10. **Where else can a remote variable originate besides SSH?** PAM, server defaults, shells, service managers, wrappers, or apps.
11. **Why can remote `LANG` differ from the client?** It may not be forwarded or may be overridden by server/startup.
12. **What is `LC_ALL` precedence in POSIX locales?** Overrides category-specific variables and `LANG` when non-empty.
13. **Does `AcceptEnv LANG` install locales on the server?** No.
14. **What does `locale -a` check?** Locales recognized by the system/utility on that host.
15. **Does `LANG` convert file bytes to UTF-8?** No.
16. **Is `C.UTF-8` guaranteed present on every Unix?** Not guaranteed.
17. **What is special about `TERM` in OpenSSH?** Normally handled with PTY requests, distinct from ordinary env requests.
18. **What does `ssh -t` do?** Requests a pseudo-terminal.
19. **What does `ssh -T` do?** Disables requesting a pseudo-terminal.
20. **What does `ssh -n` do?** Prevents reading local stdin in the normal way, helpful in loops.
21. **Does `ssh -G` connect to the server to query `AcceptEnv`?** No; it inspects client configuration.
22. **Does `sshd -T` print an application's environment?** No; it inspects server configuration per implementation.
23. **What can `Match` blocks in sshd config do?** Select policy based on supported connection/user/group conditions.
24. **Is `PermitUserEnvironment` the same as `AcceptEnv`?** No; sources and policies differ.
25. **Do client `SetEnv` and server `SetEnv` have the same role?** No; different sides and configuration sources.
26. **Where does `APP_MODE=readonly ssh host` set the variable?** In the local SSH process's environment.
27. **Is `ssh host 'APP_MODE=readonly command'` using `SendEnv`?** No; it is a remote shell assignment.
28. **Can local quotes determine where `$VAR` expands?** Yes.
29. **Is the remote default shell always Bash?** No.
30. **Do remote commands always run an interactive login shell?** No.
31. **Is running `source .bashrc` on untrusted files safe?** No; it executes shell code.
32. **Does SSH encryption stop shell injection inside command strings?** No.
33. **Should local `PATH` be forwarded broadly to remote?** No; risks OS mismatch and executable hijacking.
34. **What is the risk of `LD_PRELOAD`/`PYTHONPATH`?** Can alter loaded code/libraries.
35. **Is `AcceptEnv *` a safe default choice?** No.
36. **Is `sudo -E` automatically allowed and safe?** No; depends on policy and security impact.
37. **Do systemd services automatically inherit SSH shell environment?** Not automatically.
38. **Do containers running on an SSH host automatically receive forwarded variables?** Not automatically.
39. **Does OpenSSH on Windows use the exact same default shell everywhere?** No.
40. **Which shell uses `$env:NAME`?** PowerShell.
41. **Which shell uses `%NAME%`?** CMD.
42. **Does `SSH_AUTH_SOCK` appearing prove `AcceptEnv`?** No; agent forwarding is a separate mechanism.
43. **Does `ProxyJump` turn the bastion into an environment-exporting shell?** No.
44. **What can SSH exit 255 mean?** Connection/SSH error or remote application exit 255.
45. **Why not parse SSH debug messages to decide business success?** Debug text is not a stable API.
46. **Why avoid printing full `env` into CI logs?** Risks exposing credentials and internal config.
47. **What do machine-readable scripts need?** No startup banners, stable format/encoding, and exit codes.
48. **How does host-key verification relate to env forwarding?** Authenticates the right server before sending data or commands.
49. **What bug can retrying an SSH command cause?** Duplicate side effects if remote already processed before disconnect.
50. **When is env forwarding considered verified?** When client request, server policy, final process value, and postconditions are all observed properly.

## 33. Remote environment configuration and verification checklist

### 33.1. SSH client side

- [ ] Confirmed actual SSH client implementation/version?
- [ ] Identified which process spawns the SSH client: Bash, PowerShell, CMD, CI, or IDE?
- [ ] Checked whether the local variable exists and is exported/inherited properly?
- [ ] Distinguished `SendEnv` (from local env) from `SetEnv` (explicit value)?
- [ ] Checked effective client config appropriately, e.g. with `ssh -G`?
- [ ] Checked whether `Host`/`Match`/system configs affect options?
- [ ] Avoided assuming identical defaults across all machines?
- [ ] Avoided forwarding unneeded names or overly broad wildcards?
- [ ] Kept secrets out of `SetEnv` command lines/debug logs?
- [ ] Remembered local `VAR=value ssh ...` only modifies the local SSH process first?
- [ ] Verified host key and hostname of the target server?
- [ ] Distinguished `ProxyJump`/bastion from the target's SSH session environment?

### 33.2. Server and policy side

- [ ] Identified SSH server implementation, OS, and target account?
- [ ] Understood `AcceptEnv` is a name whitelist, not schema validation?
- [ ] Confirmed the server accepts the exact name needed?
- [ ] Checked `Include`/`Match` rules for the connection context?
- [ ] Avoided `AcceptEnv *` just to fix one variable error?
- [ ] Distinguished `PermitUserEnvironment` from `AcceptEnv`?
- [ ] Distinguished server `SetEnv` from client `SetEnv` where supported?
- [ ] Checked whether PAM/account defaults modify environment?
- [ ] Checked whether the client's locale name is installed on the server?
- [ ] Avoided editing/reloading `sshd_config` without approval and rollback plan?
- [ ] Verified read permissions on configs, secrets, and binaries separately on the server?
- [ ] Understood PTY and `TERM` follow a different mechanism from arbitrary variables?

### 33.3. Remote shell and application

- [ ] Identified the remote default shell and whether it uses POSIX syntax?
- [ ] Distinguished interactive/login shells from remote command mode?
- [ ] Never assumed every SSH session loads `~/.bashrc` or personal profiles?
- [ ] Remembered shell aliases/functions are not sent as env variables?
- [ ] Inspected effective variables inside the final application process?
- [ ] Checked whether `sudo`/`su` filters the environment?
- [ ] Checked whether service/container runtimes maintain separate environments?
- [ ] Checked whether the app overrides config via files/CLI defaults?
- [ ] Selected remote interpreters/executables by proper path/version?
- [ ] Avoided uncontrolled forwarding of `PATH`/loader/code-loading variables?
- [ ] Kept timezone, locale, and file encoding separated as distinct concerns?
- [ ] Kept machine-readable command stdout free of startup banners?

### 33.4. Data, permissions, and safety

- [ ] Separated dynamic data from remote shell command strings?
- [ ] Accounted for both local and remote shell quote parsing?
- [ ] Avoided `eval` or interpolating untrusted input into `sh -c`/`-Command`?
- [ ] Understood SSH transport encryption does not make environment variables strictly confidential?
- [ ] Avoided enabling agent forwarding solely to pass environment?
- [ ] Avoided `-t` when jobs do not need a TTY?
- [ ] Protected private keys, tokens, and sensitive command-line arguments?
- [ ] Designed whitelists under least-privilege principles?
- [ ] Validated app config values against schemas and path permissions?
- [ ] Avoided pasting full environments or verbose logs into public tickets?
- [ ] Used dedicated credential/secret delivery policies instead of ad-hoc forwarding?
- [ ] Verified processes/jobs do not hold broader permissions than required?

### 33.5. Observability and reliability

- [ ] Used non-secret sentinels to test variable forwarding?
- [ ] Distinguished unset, empty, and server-sourced values?
- [ ] Observed client requests and server policies separately?
- [ ] Checked effective values in the remote application, not only the SSH shell?
- [ ] Separated SSH transport failures from remote command failures?
- [ ] Checked exit status immediately in Bash/PowerShell/CMD appropriately?
- [ ] Accounted for ambiguity in SSH exit `255` if the remote app can return `255`?
- [ ] Used `ssh -n` when SSH children must not consume loop stdin?
- [ ] Configured timeouts, bounded retries/backoff, and hang prevention?
- [ ] Enforced idempotency/checkpoints before retrying operations with side effects?
- [ ] Verified stdout/stderr neither leak secrets nor corrupt structured output?
- [ ] Verified business postconditions instead of trusting `printenv` alone?

**Takeaway:** In OpenSSH, `SendEnv` or `SetEnv` on the **client** determines which variables are **offered**, `AcceptEnv` on the **server** determines which names are **accepted**, while PAM, shells, `sudo`, service managers, containers, and applications can still alter the environment afterward. `TERM` during PTY allocation follows its own path. Never confuse variable assignments inside remote commands with SSH env requests; never forward `PATH`/loader variables or secrets carelessly; always verify the exact host, exact process, exact shell, exact permissions, and real outcomes. **A trustworthy remote environment is not a clone of the local environment—it is a small, explicit contract verified and enforced on both sides.**
