# Local shell and remote shell

You open a terminal on your laptop and run `ssh build-server`. After logging in, the command prompt looks almost the same as before; you type `pwd`, `echo "$HOME"`, and `command -v python`, yet the results are completely different. You exit the SSH session, run a command with quotes and a `$` character, and get a path **from your laptop** where a path **on the server** was supposed to be. Why?

Because a remote connection does not "extend" a single shell across two machines. It connects **two different execution environments**: the SSH client program runs on the local machine, while a shell or program is launched by the SSH server on the remote side. Each side has its own processes, environment variables, `PATH`, working directory, files, permissions, and quoting rules.

In the **Remote Environments** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module, this lesson helps you distinguish those boundaries, understand when the local shell or the remote shell processes a command, pass data through stdin/stdout, manage exit codes, and write safe operational scripts. The content focuses on the system shell/runtime and is not limited to a single programming language.

> **Practice principle:** Hostnames `build.example.org`, `remote.example.org`, `internal.example.org`, the `demo` account, and paths in this lesson are **fictional**. SSH, file transfer, or remoting commands can make real connections if executed. Only use them with hosts for which you **have authorization**, and do not disable host key/TLS verification or run commands that modify data on a remote machine just to test. Most diagnostic examples are read-only or marked as illustrative.

## 1. Learning objectives

After this lesson, you will be able to:

- Point out the **local shell, SSH client, SSH server, and remote shell/program** in a diagram.
- Understand which machine `localhost`, `pwd`, `HOME`, `PATH`, `USER`, environment variables, and filesystems belong to at each step.
- Distinguish an **SSH interactive shell** from a **remote command**, **login/non-login**, and **interactive/non-interactive**, as well as shell-specific startup behavior.
- Explain **two or more layers of parsing/quoting** when writing `ssh host command`, avoiding expanding `$VAR`, wildcards, or redirection on the wrong side.
- Know how `ssh` forwards stdin, stdout, stderr, exit status, and how a pseudo-terminal (PTY) changes behavior.
- Understand how `SendEnv`/`AcceptEnv` and SSH policy control the forwarding of certain variables; do not treat `export` locally as a command that modifies the remote environment.
- Distinguish **OpenSSH SSH config** from server shell/environment startup files and tool-selected variables.
- Know how to inspect identity, current directory, command lookup, and permissions on the right host, as well as how `sudo`, systemd, and containers/CI change context.
- Compare an SSH shell with **PowerShell remoting** over WS-Man/WinRM or SSH, `Invoke-Command`, and session scope.
- Distinguish local/remote redirection, pipelines, file transfer, `scp`/`sftp`, port forwarding, and security boundaries.
- Design safe verification workflows and identify misconfigurations, host key errors, mismatched shell types, encoding issues, and scripts run on the wrong host.
- Write reproducible remote invocations that explicitly specify the interpreter, arguments, environment, working directory, and error codes.

## 2. Basic diagram: one connection, two execution places

```text
 LOCAL MACHINE (client)                   REMOTE MACHINE (server)
┌─────────────────────────────┐           ┌─────────────────────────────┐
│ Terminal emulator           │           │ SSH server / sshd           │
│   └─ Local shell            │           │   └─ Session / launcher     │
│        └─ ssh client        │ ←--SSH--→ │        └─ Remote shell      │
│                             │  tunnel   │             └─ commands     │
│ HOME=/home/local            │           │ HOME=/home/remote           │
│ PATH=client tool paths      │           │ PATH=server tool paths      │
│ CWD=/work/project           │           │ CWD=/home/demo              │
│ Filesystem: local disk      │           │ Filesystem: remote disks    │
└─────────────────────────────┘           └─────────────────────────────┘
```

**Note:** Each machine can be Windows, Linux, macOS, a VM, or a container. An SSH server can be configured to only allow running a single command, a subsystem, or a shell other than Bash; **do not assume** every SSH machine uses `/bin/bash`.

### 2.1. Three components often grouped together as "terminal"

1. **Terminal emulator:** the application that renders text, receives keyboard input, and forwards signals/control sequences.
2. **Local shell:** Bash, Zsh, CMD, or PowerShell running on your laptop and parsing the command you type before entering an SSH session.
3. **Remote shell/command:** the process created by the SSH server, running on the **remote machine** after authentication and authorization.

The terminal emulator remains a **local application**, even when it is displaying a prompt from Bash on the server. Keystrokes do not "run commands directly on your computer" while the remote shell is receiving input; they are sent over the SSH channel to the remote program, except for actions/hotkeys handled by the local terminal/client.

### 2.2. Each side has its own process tree and security identity

```text
LOCAL:
Desktop session
    └─ Terminal
         └─ bash
              └─ ssh build.example.org

REMOTE:
sshd
    └─ Session under authenticated remote account
         └─ requested shell or program
              └─ other child processes
```

When invoking `ssh`, the local shell spawns **an SSH client process**; on the remote side, the SSH server creates a session/command in the appropriate remote identity context. Having the same username `demo` on two machines **does not mean the same UID, ACL permissions, home directory, or credential store**.

### 2.3. An SSH connection does not "mount" the entire local disk

After entering a remote shell:

```bash
pwd
ls -l
```

those commands typically read the **server's working directory and filesystem**, not the directory open on your laptop. If an application tries to access `/home/local/project.txt` on the server when that path only exists on the laptop, it will fail unless a mount/file transfer/remote filesystem mapping is configured separately.

## 3. Execution sequence when typing `ssh`

Suppose the local terminal is using Bash and you enter:

```bash
ssh demo@build.example.org
```

Simplified sequence of steps:

1. **Local Bash** parses the command line and locates the `ssh` executable via local `PATH` or command lookup.
2. **Local SSH client** reads the applicable SSH configuration, resolves the server address, verifies the host key, and selects an allowed authentication method.
3. **Remote SSH server** authenticates the user, applies session policies, and launches the shell/program on the remote side.
4. **Remote shell** reads the environment provided to its process and the startup files corresponding to how it was launched.
5. The local terminal sends input/receives output over the encrypted connection; the local terminal emulator renders the content.

No step automatically turns the laptop and the server into a single environment.

### 3.1. `ssh host` typically requests an interactive session

Illustrative example:

```bash
# Makes a real connection if executed; only run against authorized hosts.
ssh demo@build.example.org
```

If the server supports it and configuration allows, the user receives a **remote shell**. Subsequent lines typed are then typically parsed by the remote shell. However, remote login may be restricted by account shell, `ForceCommand`, chroot, subsystem, RBAC, or corresponding policy.

### 3.2. `ssh host command` requests running a command remotely

```bash
# Illustrative: run a read-only command on the remote machine.
ssh demo@build.example.org 'pwd'
```

Here **local Bash** parses the string `'pwd'` to construct an argument for the ssh client. The client sends a remote command request to the server; the server decides how to execute the remote command, typically through the account's shell. The `pwd` command runs **on the remote machine**.

Do not automatically call this form "remote Bash" without knowing whether the actual remote login shell is Bash, `sh`, Zsh, PowerShell, or a specialized shell.

### 3.3. Same hostname, potentially multiple endpoints and contexts

`build.example.org` may point to a bastion, load balancer, jump host, or a different physical machine depending on DNS/VPN/network. The remote user, `HOME`, `PATH`, and working directory also depend on the SSH server/account config. When implementing automation, verify the exact **remote host identity and security context**, rather than trusting a prompt or suggestive hostname.

## 4. Which side does `localhost` belong to?

`localhost`, `127.0.0.1`, and `::1` typically denote the **loopback network interface of the host on which the program is running**.

| Command/context | `localhost` usually refers to |
| --- | --- |
| Local browser sending `http://localhost:8080` | Local machine |
| Local shell running `curl localhost` | Local machine |
| SSH remote shell running `curl localhost` | **Remote server machine** |
| Process inside a container running `curl localhost` | **Container's network namespace**, depending on the networking model |
| SSH tunnel/port forward from local | May forward connections over SSH to another endpoint as configured |

If you run a web server on your laptop at `localhost:8000`, the remote shell **cannot automatically** connect to your laptop using `localhost:8000`. Conversely, a service opened on the server at `127.0.0.1:8000` does not automatically appear as local `127.0.0.1:8000`.

### 4.1. SSH port forwarding changes the network path, not the execution location

A local port forward can create a path:

```text
Local client connects to 127.0.0.1:9000
             |
             v
SSH tunnel to server
             |
             v
Remote side connects to 127.0.0.1:8000
```

Forwarding must be explicitly configured and permitted. It does not turn **local Bash** into a remote shell or synchronize the `PATH` variable; it only changes the **network path** of the application connection through the tunnel.

## 5. `pwd`, `HOME`, `PATH`, `USER`, and current directory do not transfer automatically over SSH

Even when local and remote both use Bash:

```text
Local Bash:
  USER=devuser
  HOME=/home/devuser
  PATH=/home/devuser/.local/bin:/usr/bin:/bin
  pwd=/home/devuser/work

Remote Bash:
  USER=builder
  HOME=/home/builder
  PATH=/usr/local/bin:/usr/bin:/bin
  pwd=/home/builder
```

These are only **illustrative values**. On other systems, variable names and paths may differ; `USER` is environment information and does not replace checking the **actual UID/security token**.

### 5.1. Inspecting the right machine

Before sending work:

```bash
# In local Bash:
printf 'LOCAL shell pid=%s\n' "$$"
pwd
command -v python || :

# On remote (requires SSH permission; read-only):
ssh demo@build.example.org 'pwd; command -v python || :'
```

`pwd` and `command -v python` in the remote command portion run **on the server** under the shell provided by the server. That explains why `python` is present on the laptop yet the remote command reports it not found, or vice versa.

### 5.2. The local SSH client's working directory does not become the remote cwd

If local is currently in `/home/devuser/project` and invokes:

```bash
ssh demo@build.example.org 'pwd'
```

then the remote session **does not by default** start in `/home/devuser/project`. It usually starts according to the remote account's session environment (for example, the home directory), or a separate cwd chosen by the server/launcher. To run in a specific remote directory, you must change the cwd **on the remote side** in an allowed way:

```bash
# Read-only; /srv/project is an example remote directory.
ssh demo@build.example.org 'cd /srv/project && pwd'
```

`cd` in the remote shell does not change the cwd of local Bash. If the directory does not exist or lacks permissions, `cd` fails; `&&` prevents `pwd` from running when `cd` is unsuccessful in POSIX shells.

### 5.3. Local `PATH` is not carried over automatically to remote

When local Bash looks up `ssh`, it uses the **local** `PATH`. Then the remote shell looks up `python`/`git` using the **remote** `PATH`. If the remote `PATH` is missing a tool, extending the local `PATH` will not solve it.

You can use an absolute executable path (after verifying on the server) or configure the **remote launcher/session** appropriately for the workload. Do not blindly copy the entire local `PATH` to the server: paths may not exist, belong to the wrong OS, or include untrusted directories.

## 6. Two layers of quoting: local shell parses first, remote shell parses second

This is the most common mistake when writing an SSH invocation with a command:

```bash
ssh demo@build.example.org echo "$HOME"
```

If that line is entered in **local Bash**, `"$HOME"` is **expanded by local Bash before launching ssh**. Thus the remote command may receive `/home/localuser`, even though you thought it would take `HOME` on the server.

### 6.1. Two-pass interpretation model

```text
Invocation typed in local Bash
          |
          v
[Local parse/quote/expand]
  - variables $HOME, $VAR
  - command substitution $(...)
  - glob *.txt when unquoted
  - redirection >, <, |
          |
          v
argv passed to ssh program
          |
          v
SSH client sends remote command string
          |
          v
[Remote launcher/shell parse]
  - remote shell variables and syntax
  - expansion/redirection/pipeline on remote side
          |
          v
Program executes on server
```

**Quoting locally only controls the local shell.** The command string structure received by the remote shell may need to be escaped/quoted **a second time**. If you concatenate untrusted input into a command string over SSH, injection risks can arise at **both layers**.

### 6.2. Ensuring `$HOME` is expanded remotely

In local Bash:

```bash
# $HOME is not expanded by local Bash inside single quotes:
ssh demo@build.example.org 'printf "%s\n" "$HOME"'
```

Local Bash passes an argument containing literal `$HOME` to `ssh`. If the server runs a shell compatible with this POSIX syntax, the **remote shell** will expand `$HOME` according to **its own** environment.

Do not transfer this example verbatim into PowerShell/CMD on Windows and assume Bash-like quoting. In PowerShell, single quotes also prevent PowerShell variable expansion, but how quotes are passed to native `ssh.exe` and the PowerShell version can affect the remote command string; CMD has its own `%VAR%`, quoting, and metacharacter rules.

### 6.3. Demonstrating how local and remote expansion differ

```bash
# When run from local Bash:
ssh demo@build.example.org 'printf "Remote HOME=%s\n" "$HOME"'

# This is local Bash expansion before ssh receives the argument:
ssh demo@build.example.org "printf 'Local HOME=%s\n' '$HOME'"
```

In the second command, local Bash substitutes `$HOME` before sending; the remote command can still execute `printf`, but the value was embedded from local. **Never pass paths, credentials, or input concatenated from untrusted sources** this way.

### 6.4. Redirection on which machine?

Compare:

```bash
# Redirects stdout OF the ssh client into a local file:
ssh demo@build.example.org 'printf "report\n"' > report-local.txt

# Redirects stdout of the remote command into a file ON THE SERVER:
ssh demo@build.example.org 'printf "report\n" > report-remote.txt'
```

The first line creates/truncates `report-local.txt` **on the laptop** via the local shell. The second line creates/truncates `report-remote.txt` **on the server** via the remote shell (when the server uses a suitable shell). Both commands **write files**, so only test on authorized paths.

This is why placing `>` **outside or inside** the quoted remote command changes which machine owns the file.

### 6.5. Pipe locally or remotely?

```bash
# Remote data is piped to a LOCAL command:
ssh demo@build.example.org 'printf "alpha\nbeta\n"' | grep alpha

# Both producer and consumer run on the SERVER:
ssh demo@build.example.org 'printf "alpha\nbeta\n" | grep alpha'
```

In the first line, `grep` runs locally; in the second, `grep` runs on the server when the remote shell has POSIX syntax. The two `grep` tools may differ in version, locale, regex behavior, and encoding.

### 6.6. Wildcard `*` and command substitution

```bash
# Match files by glob on REMOTE (if remote shell supports it):
ssh demo@build.example.org 'printf "%s\n" *.log'

# Globs LOCALLY before invoking ssh when unquoted:
ssh demo@build.example.org printf '%s\n' *.log
```

The second example **should not be used as a way to print remote files**: `*.log` can be expanded by the local shell into a list of **local** files; then the SSH client concatenates arguments into a command string according to its rules. Multiple parsing layers make the outcome unpredictable and unsuitable for passing untrusted path lists.

Similarly, `$(command)` outside single quotes is **executed by local Bash before** SSH sends the command. If you want evaluation on the remote side, keep that expression away from local expansion and verify remote shell syntax.

### 6.7. A remote SSH command is usually a string, not an arbitrary argv array

In a call like:

```bash
ssh host some-command arg1 arg2
```

The OpenSSH client typically joins the command/arguments into a single **remote command string** that the server processes through a shell/launcher. Do not assume this is an `execve` call with **argument boundaries preserved** on the remote side. Especially with spaces, quotes, `;`, `$`, newlines, and user-provided input, string joining can corrupt arguments or open injection vulnerabilities.

Production solutions can use a **structured protocol**, a fixed script already deployed on the server with input over stdin, or a remote execution API that explicitly supports argv. If a remote shell string is unavoidable, quote for **both the exact local shell and remote shell**, restrict input, and test separately.

## 7. Interactive, login, non-interactive, and startup files

"Having SSH'd into the server" does not mean every kind of SSH session reads the same startup files. You must distinguish:

| Axis | Question | Example |
| --- | --- | --- |
| Interactive | Is there interaction with a user/prompt? | `ssh host` is usually interactive |
| Non-interactive | Does the shell just run a script/command? | `ssh host 'command'` |
| Login | Is the shell started in **login mode**? | Determined by SSH server and shell |
| Non-login | Shell is not in login mode | Many command invocations |
| PTY | Is there a pseudo-terminal on the remote side? | `ssh -t host ...` |
| No PTY | I/O channel without an attached terminal | `ssh -T host ...` |

**Interactive, login, and PTY are distinct axes.** A session with a PTY does not necessarily read all Bash login shell startup files; a shell can be non-interactive even if a terminal descriptor is allocated depending on how it is invoked.

### 7.1. Bash: startup files differ by mode

For Bash, some common cases:

- **Interactive login Bash:** may read `/etc/profile` and one of `~/.bash_profile`, `~/.bash_login`, `~/.profile` according to Bash rules.
- **Interactive non-login Bash:** usually reads `~/.bashrc` (and system Bash rc depending on configuration/distribution).
- **Non-interactive Bash:** usually does not read the same files as an interactive shell; it may use `BASH_ENV`, and Bash has special handling for environments detected as launched by a remote shell daemon.
- **Bash invoked as `sh` or other shells:** have different startup rules and must not be inferred from Bash.

Therefore the `PATH` you see after `ssh host` may differ from the `PATH` when running `ssh host 'command -v tool'`. Do not rush to edit `~/.bashrc` assuming every SSH command will automatically pick it up.

### 7.2. Checking some session indicators

With Bash **on the side where you are currently running**, read-only commands:

```bash
printf 'SHELL=%s\n' "${SHELL-UNSET}"
printf 'FLAGS=%s\n' "$-"
printf 'BASH_VERSION=%s\n' "${BASH_VERSION-UNSET}"
test -t 0 && printf 'stdin is TTY\n' || printf 'stdin is not TTY\n'
```

In Bash, `$-` contains the shell flags; the character `i` usually denotes an interactive shell. `test -t 0` checks whether **stdin** is a terminal, which is not sufficient to prove the shell is a login shell or that all startup files were loaded.

The `$SHELL` variable typically describes the user's configured login shell, **not definitive proof** of which interpreter is executing the current command. The Bash version is only meaningful if Bash is actually running.

### 7.3. Do not depend on prompts and aliases in automation

`alias ll`, custom functions, prompt colors, completions, and user profiles may only exist in an **interactive shell**. Scripts over SSH should not depend on aliases declared by `.bashrc` or user convenience functions unless the launcher is explicitly designed to load them.

Instead of:

```bash
# Error-prone in a remote non-interactive shell:
ssh demo@build.example.org 'll /srv/project'
```

use a verified real command/tool:

```bash
ssh demo@build.example.org 'ls -ld /srv/project'
```

### 7.4. Do not blindly source a user's profile when a remote command fails on PATH

A seemingly convenient workaround:

```bash
# Illustrative only; do not apply blindly to production:
ssh demo@build.example.org 'source ~/.bashrc; tool --version'
```

However, `.bashrc` may contain commands meant for an interactive terminal, print output, change cwd/PATH, invoke external processes, or `return` early when non-interactive; and `source` does not exist in every remote shell. The proper approach is to **specify the interpreter, PATH, and config/launcher required for the job**, rather than relying on a profile not designed for automation.

### 7.5. Zsh, Fish, and PowerShell do not read Bash startup files

If the remote login shell is Zsh, Fish, PowerShell, or cmd.exe, files such as `.bash_profile` or `.bashrc` **are not necessarily used**. Syntax like `$VAR`, `export`, `source`, `&&`, and `test -t` may also differ or be invalid. Identify the **actual shell and version**, then write the appropriate command.

## 8. Pseudo-terminal (PTY) changes how programs interact

SSH can allocate a **pseudo-terminal** on the server side. A PTY affects programs that check `isatty`, newline handling, character echo, line editing, colors, progress indicators, signals, and interactive password prompts.

```text
Local terminal
    |
    +--> SSH client
             |
             +-- No PTY: remote stdin/stdout/stderr channels
             |
             +-- With PTY: remote program talks to a terminal device
```

### 8.1. `ssh -t` and `ssh -T`

```bash
# Illustrative: request PTY allocation for a remote command.
ssh -t demo@build.example.org 'tty'

# Illustrative: do not request a PTY.
ssh -T demo@build.example.org 'tty'
```

`-t` **requests** a PTY; `-tt` can force requesting one even when local stdin is not a TTY. `-T` **disables requesting** a PTY. Whether the remote server grants PTY allocation depends on configuration and permissions; `tty` may print a not-a-tty message or return a corresponding exit code.

When running SSH without a command and local stdin is a terminal, the client usually requests a PTY by default. With `ssh host 'command'`, many default configurations **do not request a PTY**, which is convenient for pipelines.

### 8.2. A PTY is neither a login shell nor a privilege grant

`ssh -t host command` may make a program receive input like a terminal, but it **does not guarantee** the remote shell is invoked in login mode, aliases are loaded, or the user has `sudo` permissions. A TTY is an I/O device/channel, not an authentication credential or administrative privilege.

### 8.3. Why does automation usually avoid a PTY when not needed?

A PTY can:

- Translate newlines/echo according to terminal modes.
- Merge or alter how stdout/stderr are represented on the terminal channel.
- Inject ANSI colors/terminal control sequences into output.
- Change buffering and processing behavior when a program sees a terminal.

If you need **easily parseable bytes, separate stderr, and machine-readable output**, consider `ssh -T` and commands that do not require a terminal. If a program genuinely needs a TTY, allocate a PTY **intentionally** and do not assume output is byte-exact.

### 8.4. `sudo` and commands requiring a terminal

On some servers, `sudo`/authentication policy may require a TTY. Allocating a PTY sometimes satisfies the **interaction requirement**, but never grants additional permissions. Do not scatter `ssh -tt` workarounds into CI, and never pass passwords on the command line or stdin over an inadequately controlled/logged channel.

## 9. stdin, stdout, stderr, and exit codes over SSH

An SSH remote command connects the data streams of the remote process to the client:

```text
LOCAL stdin  ---> SSH client === encrypted channel ===> REMOTE stdin
LOCAL stdout <--- SSH client <== remote stdout ========= REMOTE stdout
LOCAL stderr <--- SSH client <== remote stderr ========= REMOTE stderr
                                      (when without PTY)
```

Without a PTY and when supported by the program/SSH server, stdout and stderr are **two separate logical streams**. With a PTY, the terminal can make this separation **no longer match** a non-PTY session.

### 9.1. Local file feeding data to remote stdin

```bash
# Illustrative only: reads a local file and sends over SSH to a read-only command.
ssh -T demo@build.example.org 'wc -c' < sample-local.txt
```

`<` is **outside** the remote command string, so **local Bash** opens `sample-local.txt`. Bytes are fed into the SSH client's stdin and forwarded to `wc -c`'s stdin on the server. The remote side does not need a file of the same name.

`wc -c` counts **bytes**, without automatically decoding UTF-8. If the local shell fails to open the file, the remote command might not be executed.

### 9.1a. Sending script content over stdin without assuming a file already exists on the server

If you need to run **a vetted script** in a remote environment that has Bash, one intentional pattern is:

```bash
# ILLUSTRATIVE — CAN EXECUTE CODE REMOTELY if run:
ssh -T demo@build.example.org 'bash -s' < ./approved-remote-script.sh
```

In this example, `./approved-remote-script.sh` is a **local** file opened by the local shell; SSH forwards bytes from stdin; the server runs **Bash** reading the script from stdin. The pattern does not require that script file to exist on the server filesystem, but **you must know Bash actually exists on the server, the script content is trusted, and execution permissions are appropriate**.

Do not use `ssh -n` with this pattern: `-n` prevents SSH from **reading stdin from the local file**. And do not assume running via stdin has the same `$0`, script path, `BASH_SOURCE`, working directory, or file-relative imports as running a script **already saved on the server**.

### 9.2. Local stdout redirection receiving data from remote

```bash
# If run, overwrites the file LOCALLY.
ssh -T demo@build.example.org 'uname -a' > host-info-local.txt
```

`uname` and its output format depend on the remote OS; a Windows host may not have `uname`. The path `host-info-local.txt` belongs to the **local current directory**, not remote `HOME`.

### 9.3. Combining pipes and error handling

```bash
# Remote command runs first; filtering happens locally:
ssh -T demo@build.example.org 'printf "one\ntwo\n"' |
    grep two
```

In Bash, the exit status of a pipeline **by default** is usually the status of the last command (`grep`). Therefore the remote command can fail while `grep` still returns `0` if it processed some output.

When both need to be checked, in **Bash** you can use `set -o pipefail` in a controlled script, or capture stage exit codes with `PIPESTATUS` **immediately after the pipeline**, before another command overwrites it:

```bash
# ILLUSTRATIVE, makes no real connection unless executed.
ssh -T demo@build.example.org 'printf "ok\n"' | grep ok
rc=( "${PIPESTATUS[@]}" )
printf 'ssh status=%s, grep status=%s\n' "${rc[0]}" "${rc[1]}"
```

`PIPESTATUS` is a **Bash-specific variable**, not applicable to `/bin/sh`, CMD, or PowerShell. If used in a script, specify the interpreter explicitly and do not run another command before saving the array.

### 9.4. How are remote exit codes returned by ssh?

When a session command succeeds at the connection level, the OpenSSH client usually returns the **exit status of the remote command**. If an SSH/network/authentication/host key error occurs, the client typically returns `255` according to OpenSSH documentation.

```bash
# Illustrative POSIX remote command failure:
ssh demo@build.example.org 'exit 7'
rc=$?
printf 'ssh/remote exit=%s\n' "$rc"
```

With a remote POSIX shell allowed to run `exit 7` and a successful connection, the expected result is `7`. However, **`255` alone does not prove** a network error: a remote program can also return a value represented as `255` by the client; diagnosis requires reading stderr and context.

### 9.5. Distinguishing local and remote errors

| Symptom | Where might the error be? |
| --- | --- |
| Local shell reports `ssh: command not found` | Local PATH/command lookup |
| `Could not resolve hostname` | Local resolver/DNS for SSH endpoint |
| `Host key verification failed` | Local host trust/known_hosts |
| `Permission denied (publickey,...)` | SSH authentication/policy |
| `Connection refused` / timeout | Network, firewall, sshd/listener |
| `remote-tool: command not found` | Remote PATH/shell/runtime |
| `remote-tool: Permission denied` | Remote filesystem/account/ACL |
| `remote-tool` runs but local pipeline fails | Local consumer/locale or exit handling |
| Output has garbled characters only when PTY is on | Terminal modes/encoding/control chars |

Errors from `ssh` or a remote program can appear on **local** stderr, but that does not mean the root cause is local. The message source may be the SSH client or the remote program's stderr.

### 9.6. `-n` when you do not want a child reading local stdin

```bash
# Illustrative: ssh client does not read local stdin.
ssh -n demo@build.example.org 'printf "done\n"'
```

`ssh -n` makes ssh's stdin read from `/dev/null` per the OpenSSH model; useful in loops when you do not want the remote command consuming input belonging to the **local shell**. However, **do not use `-n`** for workflows that need to send files/JSON/scripts over stdin.

## 10. SSH environment forwarding is not full environment synchronization

The SSH protocol and OpenSSH have mechanisms to send **certain environment variables** from client to server, but whether a variable is accepted depends on **both client and server**.

### 10.1. `SendEnv` on client and `AcceptEnv` on server

Conceptual example:

```text
LOCAL environment:
   LANG=vi_VN.UTF-8

OpenSSH client:
   SendEnv LANG LC_*

OpenSSH server:
   AcceptEnv LANG LC_*

REMOTE session:
   LANG or LC_* may be received if both sides allow it
```

`SendEnv` belongs to **client** configuration; `AcceptEnv` belongs to **server** configuration. Setting `SendEnv` alone does not force the server to accept a variable, and the server may apply other policies or environment initialization.

Do not indiscriminately open `AcceptEnv *` or forward the entire environment just to "make remote look like local". Each forwarded variable can affect locale, loaders, programs, or **expose sensitive data**.

### 10.2. `SetEnv` and `PermitUserEnvironment` are different mechanisms

The OpenSSH client may support the **`SetEnv`** option in SSH config to send explicit values (depending on version). The server also has policies such as **`PermitUserEnvironment`** to control reading user-supplied environment sources under certain conditions.

These are not mechanisms to enable casually on production machines. `PermitUserEnvironment` carries security warnings because environment variables can change execution behavior; only authorized administrators should adjust them.

### 10.3. `export` before `ssh` does not guarantee the remote side receives the variable

```bash
export APP_MODE=development
ssh demo@build.example.org 'printf "%s\n" "${APP_MODE-UNSET}"'
```

The remote side will typically print `UNSET` if the server does not accept `APP_MODE` via an environment mechanism and does not set it itself. `export` makes the **local SSH client** see the variable; for the remote environment to have the corresponding variable, there must be an **allowed variable-forwarding policy or remote launcher/config**.

Even when a variable is forwarded, remote startup files, forced commands, or programs may modify/overwrite it.

### 10.4. `LC_*` may be forwarded, yet the remote locale might not exist

Suppose your laptop has locale `vi_VN.UTF-8` while the server only has locales `C` and `C.UTF-8` installed. If the client sends `LANG=vi_VN.UTF-8` and the server accepts it, programs on the server may report that the **locale is unavailable**.

Diagnose using `locale`/`locale -a` **remotely** when the tool is installed. Do not conclude that a locale warning is an SSH authentication failure. Do not forward all `LC_*` if the remote side lacks support and the workflow requires deterministic behavior.

### 10.5. Do not pass secrets via an `ssh` call as arbitrary variables

Dangerous example:

```bash
# ANTI-PATTERN: do not embed real passwords/tokens into a remote command:
ssh host "SECRET_TOKEN=$SECRET_TOKEN some-command"
```

The snippet above can cause the local shell to embed the secret into the **argument/remote command string** of the SSH process, appearing in logging, process inspection, audits, or diagnostics. Use an **official secret distribution/remoting mechanism** or provision separate credentials for the remote identity; do not treat SSH encryption as sufficient to prevent secrets from leaking at the endpoints.

## 11. SSH config, hostname, and remote shell configuration are different things

An `ssh build` invocation can be mapped by the local SSH client to a different hostname, user, port, key, and jump host based on **SSH client configuration**.

### 11.1. SSH client config only decides how to connect

Example OpenSSH client configuration syntax, **not a file you need to create**:

```sshconfig
Host build
    HostName build.example.org
    User demo
    Port 22
    IdentityFile ~/.ssh/id_build_example
```

If the user then runs:

```bash
# Makes a real connection if executed.
ssh build
```

The OpenSSH client can use the configured settings. However, this **does not change** `PATH`, `HOME`, shell startup files, or filesystem permissions of the `demo` account on the server.

A `Host` pattern in SSH config is a **client-side rule**, not a user account or OS environment variable. The server still authenticates and enforces its own policy.

### 11.2. `~/.ssh/config` and `~/.bashrc` belong to two separate mechanisms

| File/mechanism | Usually located at | Controls |
| --- | --- | --- |
| OpenSSH client config (`~/.ssh/config`) | Client user | Selects SSH host, port, user, key, forwarding, SendEnv |
| OpenSSH server config (`sshd_config`) | Server/admin | Authentication policy, session, AcceptEnv, PTY, forwarding |
| Bash `~/.bashrc` | Machine running that Bash | Interactive shell state per Bash rules |
| Bash `~/.bash_profile`/`~/.profile` | Machine running that shell | Login shell initialization per shell semantics |
| App/tool config | Per machine or user/service | PATH, runtime, locale, proxy, or tool options |

There may be **one `.ssh/config` file locally and a different one remotely**; when running `ssh` inside a remote shell to a third host, the SSH client **on the remote machine** uses its corresponding config.

### 11.3. `ssh -G` helps inspect merged client config

```bash
# Prints processed client configuration only; does not connect to the server.
ssh -G build.example.org
```

OpenSSH `ssh -G` typically prints the effective client configuration values and exits without **opening an SSH session to the server**. However, a client config may contain mechanisms such as `Match exec` that cause a **local program to execute when evaluating the config**; only use trusted configurations. Output may contain **paths, usernames, internal hostnames, proxy commands, or sensitive settings**; do not paste raw output onto public tickets.

`ssh -G` only tells you **how the client intends to connect**, not whether the server accepts the user, host key, or command. Check which options are available for your actual SSH client version.

### 11.4. SSH `-F` picks a different config file, not server settings

```bash
# Illustrative only; the chosen file must be a trusted configuration.
ssh -F ./approved-ssh-config build
```

The `-F` option selects the client config source per OpenSSH rules; a config file may contain `ProxyCommand`/`Match exec` or other mechanisms that trigger local programs, so **do not load configs from untrusted sources**.

Do not treat editing an SSH client config file as a way to "activate the remote environment"; it is primarily **connection configuration**.

### 11.5. Jump hosts and ProxyJump still have multiple machine boundaries

Model:

```text
Laptop --ssh--> Bastion/jump host --transport--> Target SSH server
                (network hop)                    (executes command)
```

With `ProxyJump` configured, the client can tunnel the SSH stream through a bastion to reach the target. The user's requested command typically runs **on the target**, not on the bastion (unless you explicitly connect/log in to the bastion). Local variables, bastion permissions, and target environment remain **separate scopes**.

## 12. Identity and permissions: SSH does not mean remote is root

An SSH session may authenticate with a key, password, certificate, or organization-supported mechanism, but a **remote command** runs with the privileges of the **granted remote identity**, unless an authorized privilege transition step occurs.

### 12.1. `whoami`, `id`, and `hostname` verify the right remote context

On a **Unix-like** remote system with the appropriate tools:

```bash
# Read-only; only run on authorized hosts.
ssh demo@build.example.org 'whoami; id; hostname; pwd'
```

- `whoami` reports the OS identity name.
- `id` can show UID, GID, and supplementary groups on Unix.
- `hostname` describes the system name per kernel/config; it does not replace verifying the SSH host key.
- `pwd` reports the remote command's working directory.

The output is **information from the host**, not cryptographic proof that you authenticated the right server. Properly managed host keys/certificates are a critical part of endpoint authentication.

### 12.2. Local user differs from remote user

```text
Local:
  account: devuser
  uid: 1000
  groups: developers

Remote:
  account: demo
  uid: 2003
  groups: builders
```

This is just an example. Two identical usernames on two hosts can still have different identities/permissions; conversely, enterprise identity federation mechanisms can map accounts in their own ways.

Do not infer **server file access permissions** from `id` on your laptop. Check directory permissions, ACLs, and identity **on the machine processing the files**.

### 12.3. `sudo`, `su`, `runuser` add another context layer

Example:

```bash
# Illustrative only; does not require executing with elevated privileges:
ssh demo@build.example.org 'sudo systemctl status example-service'
```

Even when `demo` logs in successfully, `sudo` may require a password, PTY, or matching sudoers rules, and may change `HOME`, `PATH`, and environment per policy. **Do not use SSH to assume privilege escalation** or pass passwords in command strings.

A service manager like systemd may also run a service with a different user/namespace/env than a **remote login shell**. When a service program cannot find an executable, fixing `PATH` in a user's shell does not automatically fix the service environment.

### 12.4. Containers running on remote still have a third environment

```text
Laptop shell
   |
   +--> SSH session to server
           |
           +--> docker/container tool
                   |
                   +--> Process inside container
```

`HOME`, `PATH`, `localhost`, filesystem, and UID mapping of a process inside a container can **differ from both local and the remote host**. For example, `ssh server 'docker exec app env'` neither reads the laptop's environment nor necessarily describes the remote login shell's environment.

### 12.5. Do not assume `SHELL=/bin/bash` means the current shell is Bash

The `$SHELL` variable may be carried over from the login account while the command actually executes under `/bin/sh`, dash, Zsh, or PowerShell. To confirm, combine **shell behavior, process/launcher inspection, and version**; do not rely on a variable name that can be set arbitrarily.

## 13. PowerShell remoting: a different remote session model

PowerShell has remoting mechanisms such as `Invoke-Command`, `Enter-PSSession`, and `New-PSSession`, which can use **WS-Man/WinRM** or **SSH transport** depending on version/platform and configuration.

Not every PowerShell remoting session is "running a line of text over SSH like Bash". PowerShell remoting has its own **remote runspace**, pipeline, and protocol serialization.

### 13.1. `Invoke-Command` on a remote computer

Structural example:

```powershell
# If run, requires a remoting connection to the remote host:
Invoke-Command -ComputerName 'server.example.org' -ScriptBlock {
    $env:COMPUTERNAME
    Get-Location
}
```

`-ComputerName` typically uses Windows/WS-Man remoting when configured. Remote code in the script block runs **in the remote runspace**, not in local PowerShell; it only has the permissions and variables of the **remote session identity**.

This snippet will not run automatically if WinRM/endpoint/firewall/authentication is not validly configured. Do not enable a remoting server or open firewalls against policy just to test examples.

### 13.2. PowerShell remoting over SSH

In PowerShell versions supporting remoting over SSH, you can use:

```powershell
# Illustrative; requires an SSH server configured with the PowerShell subsystem.
Invoke-Command -HostName 'server.example.org' -UserName 'demo' -ScriptBlock {
    $PSVersionTable.PSVersion
    $HOME
}
```

`-HostName` differs from `-ComputerName`: the SSH transport path requires an SSH server and corresponding PowerShell remoting endpoint/subsystem. Not every SSH host with a POSIX shell supports PowerShell remoting.

### 13.3. PowerShell object serialization differs from text SSH commands

Over PowerShell remoting, many objects are **serialized/deserialized** across the network. Results received on the client may be **deserialized objects**, not the same live objects with original methods and handles on the server.

For example, `Get-Process` from remote may carry **serialized properties** and will not let the client manipulate process handles as if they were local live objects. Keep operations that need live objects on the **remote** side instead of trying to invoke methods on returned objects.

### 13.4. `Enter-PSSession` feels interactive yet remains remote

```powershell
# Illustrative: can open a remote session if connection is authorized.
Enter-PSSession -HostName 'server.example.org' -UserName 'demo'
```

In an interactive PSSession, the prompt is shown in the local terminal, yet PowerShell commands typically run in the **remote runspace**. `$HOME`, `$PWD`, and `$env:PATH` inside the session belong to the **remote context**, per runspace configuration.

`Exit-PSSession` ends the interactive remote context and returns to local PowerShell. Command names/APIs and transports may differ by PowerShell version; verify on your runtime.

### 13.5. Session state and variables do not sync back to the caller

```text
LOCAL PowerShell
  $env:APP_MODE = "local"
          |
          | Invoke-Command
          v
REMOTE runspace
  $env:APP_MODE = "remote"
          |
          X Does not automatically write back to local variable
```

A remote `Invoke-Command` can modify `$env:*` inside the process/runspace **on the server**. That does not update the local PowerShell process. In a persistent `PSSession`, some state may persist across subsequent `Invoke-Command -Session` calls, but **do not assume every session/transport type has the same lifetime**.

### 13.6. `$using:` passes values, not variable ownership

PowerShell remoting allows passing certain local values into a remote script block using `$using:` syntax:

```powershell
# Illustrative; remote host and session must be authorized.
$targetPath = '/srv/app'

Invoke-Command -HostName 'server.example.org' -UserName 'demo' -ScriptBlock {
    "Remote received path: $using:targetPath"
}
```

`$using:targetPath` passes a **value/serialized representation** per PowerShell remoting rules; it does not mean the remote side can mutate the **local variable in the caller process** by assigning back to it. For complex objects, versions, and serialization rules, passing/reading/writing capabilities have limits that must be verified.

### 13.7. Do not confuse PowerShell remoting with `ssh.exe host command`

From local PowerShell, you can invoke native `ssh.exe`:

```powershell
# This is a native SSH command, not Invoke-Command remoting:
& ssh.exe demo@build.example.org 'whoami'
```

The remote command part is still determined by the SSH server and remote shell/launcher. Using PowerShell as the local caller does not automatically turn the remote script into PowerShell syntax. If you want remote PowerShell, the server must have a configured endpoint or you must explicitly invoke an appropriate remote PowerShell executable, accounting for quoting and permissions.

## 14. File transfer: `ssh`, `scp`, `sftp` are not the same operation

A remote shell can read/write the filesystem **on the server**, yet files **on your laptop** do not automatically appear on the server. To transfer files, use a supported channel and tool.

### 14.1. `scp` uses remote source/destination syntax

Example that **writes files if executed**:

```bash
# Copy local file to server:
scp ./report.txt demo@build.example.org:/srv/reports/report.txt

# Copy server file to local:
scp demo@build.example.org:/srv/reports/report.txt ./downloaded-report.txt
```

In those paths:

- `./report.txt` is a **local file** in the first call.
- `/srv/reports/report.txt` is a **file on the server**.
- `./downloaded-report.txt` is a **local file** when downloaded.

`scp` and `sftp` typically use SSH authentication/transport, but write permissions are still checked **on the destination filesystem**. Never overwrite production files or fetch secrets from a remote host without authorization.

### 14.2. Modern `scp` may use the SFTP protocol

Since OpenSSH **9.0**, `scp` uses the **SFTP protocol by default** in corresponding releases/builds; previously many flows used the **legacy SCP protocol**. This affects how remote wildcards, path expansion, and remote shell quoting are handled.

Do not assume every `scp remote:*.log ...` is expanded by a remote shell the same way as `ssh host 'ls *.log'`. Check the OpenSSH version, SFTP subsystem, and actual tool path/quoting rules.

### 14.3. SFTP is a file operation protocol, not a shell login

`sftp` provides file transfer and remote directory listing operations per its protocol. An SSH account can be configured **for SFTP only**, with no interactive login shell. `sftp` succeeding **does not prove** `ssh host 'bash -c ...'` is permitted.

Conversely, an account with an SSH shell but without an appropriate SFTP subsystem might not be able to use `sftp`.

### 14.4. `scp` can interpret `:` as a remote path

Some `scp` syntax distinguishes local/remote based on `host:path`. A local filename containing `:` or a Windows-style path may require specifying an explicit **local path** or proper escaping so it is not parsed as a remote spec.

In cross-platform scripts, **never build command strings by concatenating unchecked paths**. Use absolute paths, check the OS, and choose the parser/options of the target `scp` version.

### 14.5. Checksums and metadata after transfer

A successful file transfer does not automatically prove:

- The file reached the right **path and server identity**.
- Content is read by the consumer in the right encoding.
- Ownership/permissions/ACLs match requirements.
- The file was not replaced/overwritten by another process.
- Timestamps or executable bits were preserved or need to be preserved.

When transferring important artifacts, verify size/hashes and metadata on both sides using appropriate tools, protect secret/ticket logs, and avoid output paths controlled by untrusted parties.

## 15. Encoding, locale, terminal, and the SSH transport

An SSH channel carries **data bytes/requests**; it does not automatically "translate" Vietnamese file content to match the local terminal's encoding. Readers on each side still need an appropriate decoder and font.

### 15.1. Same command, two different locales

```text
Local:
  LANG=vi_VN.UTF-8
  terminal expects UTF-8

Remote:
  LANG=C
  program picks charset per locale or its own option
```

If a remote program outputs data in an encoding that the local terminal does not decode properly, the screen may display mojibake. Conversely, output that renders properly can still have its bytes altered if a shell/cmdlet **decodes and re-encodes** it mid-pipeline.

### 15.2. SSH does not automatically install missing locales on the server

Even when both `SendEnv LANG` and `AcceptEnv LANG` allow it, the remote host might not have the sent locale installed. When a script requires deterministic behavior, inspect with `locale` on the server and pick a **genuinely supported** locale:

```bash
# Read-only example on remote Unix when locale utility exists:
ssh demo@build.example.org 'locale; locale charmap'
```

Do not hardcode `C.UTF-8` as a locale guaranteed to exist on every Unix system. Locale can affect **collation, regex, messages, and charset**; an application can also choose its own encoding regardless of locale.

### 15.3. Sending bytes over SSH and preserving them with the right API

A pipeline:

```bash
# If run, writes a LOCAL file; only use authorized host/destination.
ssh -T demo@build.example.org 'cat /srv/data/report.txt' > report-local.txt
```

can transfer raw stdout bytes through the SSH client for local Bash to redirect into a file. However, **if the remote command transforms text**, uses a PTY, or the caller runs in a PowerShell version with different native stdout redirection, there is no longer a guarantee of byte-exact transfer.

For sensitive binaries/files requiring exact preservation, prefer **SFTP/SCP or an explicit byte-preserving channel** and compare hashes; do not read binary data with PowerShell text cmdlets and write it back as text.

### 15.4. CRLF/LF and ANSI escapes are not necessarily encoding errors

A remote command with a PTY may print colors, progress/spinners, and terminal control sequences; files from Windows often have CRLF. When opened in an editor, these bytes may look like strange characters, which is **different from choosing the wrong UTF-8/UTF-16 decoder**.

When building automation, prefer **non-PTY, machine-readable/no-color output modes** and verifiable parsers, instead of feeding copied interactive terminal output into production pipelines.

### 15.5. Local Windows PowerShell and native SSH output

PowerShell 5.1, 7.3, and 7.4+ do not always handle native stdout redirection identically. Starting with PowerShell 7.4, some stdout redirection paths **for native commands** preserve byte streams; older versions may decode to strings and re-encode.

Do not automatically assume:

```powershell
# SAMPLE, writes LOCAL file if run.
& ssh.exe demo@build.example.org 'cat /srv/data/report.bin' > report.bin
```

will **always** produce a byte-exact binary across all PowerShell versions. On Windows PowerShell 5.1 or through text-processing cmdlets, use a different byte-preserving transport and verify hashes.

## 16. Security: host verification, keys, forwarding, and privilege scope

SSH encrypts the transport, yet **encryption does not prove you are talking to the right machine**. Verifying host keys/certificates and configuration sources is a mandatory layer.

### 16.1. Host key is server identity, separate from user key

- **Server host key:** lets the client authenticate the SSH server endpoint; unexpected changes must be verified through a trusted channel.
- **Client private key/user credential:** lets the client prove account identity for server authentication.
- **Authorized keys/certificate policy:** on the server side, decides which key/identity is permitted and how privileges are restricted.

Do not use `StrictHostKeyChecking=no` or `UserKnownHostsFile=/dev/null` as a default automation workaround. It weakens server authentication and can mask misconfiguration or man-in-the-middle attacks.

### 16.2. Host key errors require investigation, not "wiping known_hosts"

When SSH reports host key changed/verification failed:

1. Identify the hostname/IP and SSH config being used.
2. Check whether the change is legitimate via an admin-approved out-of-band channel.
3. Only update the relevant entry once verified, following the runbook.
4. Never post private keys or sensitive `known_hosts` contents to public chats/tickets.

A changed host key may result from a legitimate rebuild/rotation, or it could signal a wrong endpoint or an attack. Do not guess and turn off checking.

### 16.3. SSH agent forwarding opens another trust boundary

When SSH agent forwarding is enabled, the agent socket/environment on the server can allow programs on the remote side to request signing operations from the agent within its limits. A compromised server or user with access to the socket poses a risk.

Do not default to `ForwardAgent yes` when connecting to untrusted hosts. If a jump host is needed, consider `ProxyJump`/routing mechanisms supported by your organization rather than exposing agent keys across unnecessary machines.

### 16.4. SSH command injection can happen locally and remotely

Contraindicated example:

```bash
# ANTI-PATTERN: unchecked input embedded into a remote shell command.
ssh demo@build.example.org "grep $user_text /srv/data/report.txt"
```

In local Bash, `$user_text` is expanded; the remote launcher receiving the command string may further interpret `;`, quotes, command substitution, or redirection within that text. **Quoting a variable locally does not guarantee safety after SSH joins the command remotely**.

Use **fixed remote commands**, data over stdin/schema-checked formats, and allowlist validation. Never design a remote execution API that accepts arbitrary text as a shell program.

### 16.5. Credentials and internal data should not appear in logs

Commands like `env`, `set`, `$env:*`, `ssh -v`, `ssh -G`, and debug tracing can expose hostnames, usernames, paths, proxy settings, tokens, or authentication details. Avoid leaving raw logging enabled on jobs with secrets or pasting full output into public systems.

When investigating, limit to **necessary variable names and fields**, redact properly, and follow machine/organization policies.

### 16.6. Least privilege on both sides

A remote job should:

- Use the exact remote account, group, and filesystem permissions needed.
- Avoid unnecessary root/sudo.
- Not use untrusted shell profiles/configs.
- Not allocate a PTY, agent forwarding, or port forwarding when unneeded.
- Validate source/destination paths and verify against writing to the wrong host.
- Not leave credentials lingering in child process environments.

## 17. Automation, cron, CI, and containers differ from interactive SSH login

For instance, a user logs in via SSH and sees `python`, yet CI runs:

```bash
# SAMPLE from a CI environment; do not run against real hosts while studying.
ssh demo@build.example.org 'python --version'
```

and gets `python: command not found`.

This can happen because the **non-interactive shell PATH** differs from the interactive login PATH, not because Python was removed from the server.

### 17.1. A CI step has its own environment

A local runner may spawn a shell with its own env (secrets, proxy, working directory). When it spawns `ssh`, the SSH client inherits the **runner shell's** env; however, the remote SSH server sets env **per remote policy**. Do not assume the local CI env is automatically copied to remote.

If multiple CI steps run in separate processes, `export` in an earlier step **does not automatically propagate** to a later step unless the CI system has a corresponding mechanism to pass variables.

### 17.2. Interactive startup may be absent in remote commands

Do not rely on:

```bash
# Counter-example assumption:
ssh host 'my-alias-built-only-in-interactive-rc'
```

If a CLI needs setup, pick a **verified remote executable path**, a fixed launcher, or an explicit environment set per server policy. There is no need to force a remote command into an interactive session with `-tt` just to get aliases.

### 17.3. Remote cron/services are a third context

You SSH into a server and test a command successfully, yet a daemon/cron job on the server still fails. Because a daemon is not necessarily a child of your open SSH shell: it has its own **user, cwd, PATH, umask, locale, env, and filesystem/mount namespace**.

Diagnose in the **service/runner context** (for instance, allowed systemd unit `Environment=` or service config), rather than editing `~/.bashrc` assuming every daemon will pick it up.

### 17.4. SSH launching container commands adds another layer

```text
Local shell
   → SSH client/server
       → Remote shell
           → Container launcher
               → Container process
```

If `docker exec`, Kubernetes `exec`, `kubectl`, or a container runtime is involved, each layer may have its own **argument parsing, user, PATH, cwd, locale, and filesystem**. In particular, `localhost` inside a container can refer to the **container network namespace**, not the laptop or the remote host.

### 17.5. Multi-host scripts should separate configuration

Define clearly:

| Property | Local host | SSH remote host | Container/child when present |
| --- | --- | --- | --- |
| Executable | Path to ssh client | Path to tool on server | Path to tool in image |
| Identity | Local user/runner | Remote SSH account | Container UID/service account |
| CWD | Local workspace | Remote cwd | Container working directory |
| Environment | Local runner env | Server session env | Separate runtime env |
| PATH/locale | Local settings | Remote settings | Container settings |
| File paths | Local disk | Remote filesystem | Mount/image volume |
| Permissions | Local ACL/mode | Remote ACL/mode | UID map/mount policy |

If a pipeline collapses all three contexts into a single `PATH` variable or one shell command string, it becomes hard to reproduce and easy to run on the wrong host.

## 18. Diagnostic workflow: which machine runs the command and with which shell?

When a remote command does not behave like an interactive SSH session, work by **boundaries** instead of immediately editing startup files or server-wide `PATH`:

```text
                A remote command fails
                           |
                   Confirm local shell
                   and actual SSH client
                           |
             Check host config/host key
                           |
              Verify SSH transport/auth
                           |
               Remote identity and shell?
                           |
             Remote interactive / login / PTY?
                           |
                PATH, HOME, cwd, locale
                           |
             Quoted/expanded locally or remotely?
                           |
             Correct I/O/exit code/error source?
                           |
              Fix the right place, test read-only
```

### 18.1. Symptoms and low-impact checks

| Symptom | Common cause | Low-impact check |
| --- | --- | --- |
| `ssh` not found | Local shell/PATH missing SSH client | `command -v ssh` in local Bash, `Get-Command ssh.exe` in PowerShell |
| Remote hostname fails to resolve | Local DNS/VPN/proxy/jump host | Verify client config and DNS per policy |
| Host key changed | SSH endpoint identity or rotation | Verify fingerprint **via a trusted channel** |
| `Permission denied (publickey)` | Remote authentication/authorized keys | Check allowed user/key without printing private keys |
| Remote `pwd` differs from local | Independent remote cwd | Compare `pwd` on both sides |
| `echo "$HOME"` returns local HOME | Local shell expanded before sending | Quote so remote expands `$HOME` |
| `>` creates file on laptop instead of server | Redirection belongs to local shell | Check whether `>` is outside or inside remote command string |
| `grep` missing locally though present remotely | Pipe consumer runs locally | Put `| grep` inside remote command when appropriate |
| Remote `tool: command not found` | Remote PATH or different shell | `command -v tool`, identify remote shell/launcher |
| Interactive SSH works, `ssh host tool` fails | Startup files/interactive/non-login differ | Check `PATH`, shell, flags/cwd of remote command |
| `ssh -t` alters output formatting | PTY/terminal behavior | Try without PTY when parsing streams |
| Remote script hangs waiting for input | SSH stdin/TTY/authentication | Identify input protocol; do not pass raw passwords |
| Local loop loses input lines | SSH client reads stdin from loop | Use `ssh -n` if remote needs no stdin |
| Server `LANG` differs from local | SSH env forwarding rejected or unconfigured | Check `SendEnv`/`AcceptEnv` policy and server locales |
| Remote terminal shows mojibake | Locale/encoding/font/PTY | Compare raw bytes, `locale charmap`, terminal decoder |
| SSH succeeds yet CI fails | Runner env/identity and non-interactive shell differ | Test exact CI context, not personal profile |
| `scp` succeeds, SSH command fails | SFTP-only account/forced command/shell policy | Identify subsystem/policy; do not bypass |
| `ssh host exit 7` yet pipeline returns `0` | Local pipeline status masks ssh failure | Bash `PIPESTATUS` or `pipefail` in the right place |
| Command returns `255` | SSH client error **or** remote exit 255 | Read accompanying error; do not conclude from the number alone |
| PowerShell `Invoke-Command` returns different object | Remote runspace serialization | Distinguish deserialized object from live remote object |
| PowerShell `$using:` does not mutate local var | Passes **value** to remote, no env callback | Parent receives output/IPC and updates itself |
| Program in container missing file | Independent container filesystem/mount | Check where file exists, not only SSH host |
| Remote `localhost` points to wrong service | Remote/container loopback | Inspect network namespace and configured forwarding |
| `sudo` lacks remote shell's PATH | Sudoers env reset/secure_path/identity | Inspect privileged context via proper procedure |

### 18.2. Read-only diagnostic snippet for Unix servers

The following illustrates a **POSIX-compatible remote command string** and requires an authorized host. Do not treat it as portable to remote Windows PowerShell or specialized shells:

```bash
ssh -T demo@build.example.org '
    printf "Remote identity: "
    whoami
    printf "Remote cwd: "
    pwd
    printf "Remote HOME: %s\n" "$HOME"
    printf "Remote PATH: %s\n" "$PATH"
    printf "Remote shell setting: %s\n" "${SHELL-UNSET}"
    command -v sh || :
'
```

This does not write files, yet **printing PATH, HOME, identity, and host context** may be considered internal information. Do not paste the whole output publicly; when needed, check **variable presence** rather than printing values.

### 18.3. Do not trust `$SHELL`, `$0`, or `whoami` blindly

`$SHELL` may be the configured login shell, `$0` depends on how the shell was invoked, and `whoami` is the OS account name. Combine these indicators with **SSH server setup/launcher policy, process info, and actual behavior**, rather than inferring from a single mutable environment string.

### 18.4. Check local command resolution first

In local Bash:

```bash
command -v ssh || :
ssh -V
```

In local PowerShell:

```powershell
Get-Command -Name ssh.exe -ErrorAction SilentlyContinue |
    Select-Object CommandType, Name, Source
```

These commands ordinarily check only the executable/version without connecting to a host. OpenSSH `ssh -V` typically prints version info to **stderr**; scripts should not treat empty stdout alone as an error.

### 18.5. Pre-operation checklist

1. **Right endpoint:** are the hostname and host key verified from a trusted source?
2. **Right identity:** does the account/role have least privilege, without default sudo?
3. **Right launcher:** which local Bash/PowerShell/CMD, SSH client version, and remote shell/subsystem?
4. **Right expansion timing:** do `$VAR`, quotes, wildcards, `$(...)`, `>`, `<`, `|` belong to local or remote?
5. **Right environment:** remote `PATH`, `HOME`, locale, cwd, SSH env forwarding, tool config?
6. **Right I/O:** is stdin needed, is a PTY needed, is stderr kept separate?
7. **Right exit codes:** check remote exit code, SSH client errors, and pipeline status?
8. **Right data:** local/remote paths, encoding/bytes, ownership/ACLs, and checksums?
9. **Right security:** no credentials via command line, no disabled host key/TLS checks, no indiscriminate agent forwarding?
10. **Right change scope:** is config placed on local client, remote account, remote service, or container according to actual need?

### 18.6. Actions that do not fix the root cause

- **Disabling SSH host key checking** because a remote command has quoting errors.
- **Adding PATH on your laptop** when the executable is missing on the remote server.
- **Running `source ~/.bashrc` on the server** without knowing the shell, mode, and file behavior.
- **Using `ssh -tt` for every CI command** when the goal is processing raw text/binary.
- **Adding `sudo` to an entire remote script** to mask ownership/path errors.
- **Setting `NO_PROXY=*` or skipping TLS checks** when traffic fails over a jump/proxy.
- **Running `eval` on untrusted server/CLI output** to "sync environments".

Such approaches obscure issues and widen security exposure. Only modify the verified boundary.

## 19. Worked practice exercises

The exercises below use **fictional hosts and paths**. Unless you have authorized access to a remote machine, **analyze the commands on paper** rather than running real SSH, file writes, config changes, or data transfers.

### Exercise 1 — Which machine runs `pwd`?

In local Bash:

```bash
pwd
ssh demo@build.example.org 'pwd'
```

**Answer:** The first `pwd` runs **locally**. The `pwd` inside the remote command runs **on the server** when the server supports that command. The two outputs need not match, and being in a local project directory does not change the remote cwd.

### Exercise 2 — Where is `$HOME` expanded?

```bash
# Entered from local Bash:
ssh demo@build.example.org echo "$HOME"
```

**Answer:** Double quotes **do not stop** local Bash from expanding `$HOME`. SSH receives an argument already containing the **local HOME value**. To let the remote shell expand `$HOME`, wrap the command string in single quotes in local Bash syntax:

```bash
ssh demo@build.example.org 'printf "%s\n" "$HOME"'
```

This assumes the remote shell supports POSIX syntax.

### Exercise 3 — Which machine does `>` create the file on?

```bash
ssh demo@build.example.org 'printf "OK\n"' > local-output.txt
```

**Answer:** `>` is outside the remote command string, so the **local shell** opens/writes `local-output.txt` in the local cwd. This command **can create or overwrite a local file** if executed.

### Exercise 4 — How do you redirect on the server?

**Answer:** From local Bash, when the remote shell is POSIX-compatible:

```bash
# ILLUSTRATIVE: writes a file remotely.
ssh demo@build.example.org 'printf "OK\n" > remote-output.txt'
```

`>` is **inside** the remote command, so the remote shell handles it. Avoid writing to real files without knowing the remote cwd, permissions, and whether the file already exists.

### Exercise 5 — Where does `grep` run?

```bash
ssh demo@build.example.org 'printf "alpha\nbeta\n"' | grep beta
```

**Answer:** `printf` runs on the server, while `grep` runs **locally**. If the local machine lacks `grep` even though the server has it, the command can still fail. With:

```bash
ssh demo@build.example.org 'printf "alpha\nbeta\n" | grep beta'
```

both commands are expected to run **on the server**.

### Exercise 6 — Why does `ssh host 'python --version'` not find Python?

**Answer:** Python may only be on the **local PATH**, the remote PATH may lack the executable, or the remote command does not run the same startup files as an interactive session. Check remote `command -v python`/absolute path, remote shell, and launcher; do not just edit your laptop's PATH.

### Exercise 7 — Interactive SSH works, remote command fails

**Question:** A user opens `ssh host`, types `mytool`, and it works; yet `ssh host 'mytool'` reports `command not found`. Why?

**Answer:** The two sessions may differ in **interactive/non-interactive mode, login mode, shell startup files, and PATH**. `mytool` might be an alias/function defined only in an interactive profile. For automation, use a verified remote executable path/launcher instead of forcing an unvetted profile load.

### Exercise 8 — Does `ssh -t` grant root privileges?

**Answer:** No. `-t` only **requests a PTY**; it can change I/O behavior and help interact with programs needing a TTY, but it does not change UID, sudoers, ACLs, or administrative rights. The server can also deny the PTY.

### Exercise 9 — When should `ssh -T` be used?

**Answer:** When running a remote command for automation that **does not need a terminal**, to avoid terminal echo/formatting and keep stdout/stderr cleanly handleable. `-T` alone does not guarantee byte-exact output: the source program, encoding, and local handling still matter.

### Exercise 10 — Data from a local file into remote stdin

```bash
ssh -T demo@build.example.org 'wc -c' < data-local.txt
```

**Answer:** The local shell reads `data-local.txt` and feeds its bytes into the SSH client's stdin; remote `wc -c` counts bytes from stdin. There is **no need** for a file named `data-local.txt` on the server. Do not use `-n` if the goal is passing stdin.

### Exercise 11 — Why can `$?` in a pipeline mask an SSH error?

```bash
ssh demo@build.example.org 'some-command' | grep ok
echo "$?"
```

**Answer:** In Bash, `$?` immediately after a pipeline usually reflects the **exit status of the last command (`grep`)** unless `pipefail` is enabled, not the remote exit status. You need `PIPESTATUS` **immediately** or `pipefail` in an appropriate shell/script to handle multi-stage failures.

### Exercise 12 — What does `ssh` returning code `255` prove?

**Answer:** OpenSSH typically uses `255` for client/SSH errors (host key, network, auth), but `255` alone **does not uniquely prove** the cause because a remote command can also exit with `255`. You must examine stderr/diagnostics and context.

### Exercise 13 — Does `SendEnv` guarantee a variable appears on the server?

**Answer:** No. The client must request **sending** (`SendEnv`/appropriate mechanism), the SSH server must **accept** (`AcceptEnv`), and the remote launcher/policy may still alter the environment. Local `export APP_MODE=dev` does not force the remote side to receive `APP_MODE`.

### Exercise 14 — Why does forwarding `LANG` from a laptop cause server warnings?

**Answer:** Local may have locale `vi_VN.UTF-8`, yet the server does not have that locale installed. When SSH forwarding sends that locale name to the server, server tools may warn or fall back. Check `locale -a`/**server runtime**; do not try to fix it by changing your entire laptop locale.

### Exercise 15 — Where is `localhost` in a remote shell?

**Answer:** Usually the **server's** loopback, not the laptop's. If the command runs inside a container on the server, it may be the **container network namespace's** loopback. Explicitly configured port forwarding can change the network path without syncing filesystems/environments.

### Exercise 16 — Why does `scp` succeed while interactive `ssh` is denied?

**Answer:** The account may be configured **for SFTP/subsystem only** or with a forced command, without shell login permission. Success with one protocol does not automatically grant permission to use another protocol.

### Exercise 17 — Where does PowerShell `Invoke-Command` modify variables?

```powershell
# Illustrative example; requires a configured remote session.
Invoke-Command -ComputerName 'server.example.org' -ScriptBlock {
    $env:APP_MODE = 'development'
}
```

**Answer:** The variable is modified in the corresponding **remote process/runspace context**, not written to local PowerShell's `$env:APP_MODE`. Even with a persistent PSSession, lifetime/scope still depend on the session and remote process.

### Exercise 18 — Does `$using:` grant write access to local variables?

**Answer:** No. `$using:variable` typically passes the **local value** into the remote script block via serialization/transport, rather than giving the remote side permission to write the caller's local variable. If the parent needs configuration computed remotely, the remote side **returns data**, and the parent validates and updates itself.

### Exercise 19 — Why not disable `StrictHostKeyChecking`?

**Answer:** SSH transport encryption still needs **endpoint identity** verification. Disabling host key checking makes it hard for the client to detect connecting to an imposter/different server, potentially masking MITM or wrong DNS/jump-host routing. If a host key changes, verify the fingerprint via a trusted channel and update the exact entry per runbook.

### Exercise 20 — Designing a read-only CI pre-check step before a real run

**Scenario:** CI on a Linux machine needs to check the `appctl` executable on a server before deployment. The pipeline requires no secret printing, no root usage, and no reliance on interactive `.bashrc`.

**Proposed solution:**

1. Verify SSH endpoint/host key; use a remote service account with **least privilege** and runner-provisioned key/credentials per policy.
2. Identify the actual remote interpreter or use a fixed launcher; do not assume Bash from a prompt.
3. Use a **read-only** remote command that does not rely on aliases:

   ```bash
   # Illustrative; host is an example, approval required before connecting.
   ssh -T -o BatchMode=yes demo@build.example.org \
       'command -v appctl && appctl --version'
   ```

   `BatchMode=yes` avoids common interactive SSH client authentication prompts, though it does not guarantee the server command itself will not wait for input.

4. Check SSH **exit status** immediately after the call, without letting a local pipeline mask it. Capture stderr on a safe channel and redact internal details.
5. If `appctl` is only in interactive `PATH`, configure the **proper remote launcher/path** instead of blindly using `source ~/.bashrc` or `ssh -tt`.
6. If environment variables are needed, supply them via **remote service/job policy**, never embedding tokens in remote command strings.
7. Verify user/host/cwd with read-only commands and confirm deploy permissions before any data-writing step is allowed.
8. When transferring artifacts, use an appropriate channel (`scp`/`sftp`) and verify checksum/path/permissions before activating the workload.

**Acceptance criteria:** CI knows precisely **which local client, which remote identity, and which remote shell** are used, where commands run, how output/exit status are handled, and how credentials are protected.

## 20. Takeaways

- **The local shell and the remote machine's shell are not a shared process/environment.** The SSH client runs locally; the SSH server launches the command/session on the server. Each side has its own filesystem, cwd, permissions, `HOME`, `PATH`, locale, and identity.
- **The local shell parses the command before SSH sends it.** Variables `$VAR`, wildcards, command substitution, quotes, and redirects/pipelines can be processed **locally**, then interpreted again by the remote shell/launcher. Make boundaries explicit to avoid running on the wrong host and injection.
- **`ssh host` differs from `ssh host 'command'`.** Interactive/login/non-interactive are distinct states; shell startup files and `PATH` can differ. Never assume the remote shell is always Bash.
- **`localhost` in a remote shell is the server's loopback.** Containers and port forwarding have their own network boundaries; local and remote services do not sync automatically.
- **A PTY is neither privileges nor a login shell.** `ssh -t` requests a terminal on the server; `ssh -T` disables PTY. A PTY can affect echo, encoding, control sequences, and stream separation, so automation must decide explicitly.
- **SSH forwards stdin/stdout/stderr and exit codes, not the entire environment.** `SendEnv` requires matching server `AcceptEnv`; local `export` does not make the server receive a variable. `255` is often an SSH client error, but logs must also be checked.
- **Local redirection differs from remote redirection.** `ssh host 'cmd' > output` writes a local file; `ssh host 'cmd > output'` writes a remote file if the shell supports it. Likewise, a pipe outside the remote command runs the consumer locally.
- **Do not assume every SSH session reads the same profile.** Non-interactive commands may lack aliases, interactive shell PATH, or required locales. Configure the launcher/job explicitly rather than sourcing unvetted profiles.
- **SFTP/SCP transfer files; SSH commands run code.** They may share transport/identity yet have different permissions; modern `scp` may default to SFTP. Verify file content, owner, ACLs, and destination.
- **PowerShell remoting uses remote runspaces/serialization.** `Invoke-Command`, `Enter-PSSession`, `$using:`, and native `ssh.exe` do not share the same process/scope rules. Remote code cannot directly mutate environment variables in the local PowerShell caller.
- **SSH host keys and account permissions are mandatory layers.** Never disable host key/TLS verification to hide errors, and avoid unnecessary root/sudo, agent forwarding, or PTY allocation.
- **In CI/service/container setups there may be three or more independent environments.** Check the exact launcher, identity, remote shell, stdout/stderr, and path at each layer instead of relying on personal terminal results.
- **Diagnose with read-only steps first.** Verify local executable, SSH config/host identity, remote identity/cwd/PATH/locale, expansion site, and exit status; only then fix the right scope.

## References

The following resources cover **tool semantics**; options may vary by actual OpenSSH, PowerShell, and shell versions:

- [OpenSSH ssh(1)](https://man.openbsd.org/ssh.1): remote commands, stdin, PTY (`-t`/`-T`), `-n`, `-G`, exit status.
- [OpenSSH ssh_config(5)](https://man.openbsd.org/ssh_config.5): `Host`, `HostName`, `SendEnv`, `SetEnv`, `ProxyJump`, identity/forwarding.
- [OpenSSH sshd_config(5)](https://man.openbsd.org/sshd_config.5): `AcceptEnv`, `ForceCommand`, PTY policy, `PermitUserEnvironment`.
- [OpenSSH scp(1)](https://man.openbsd.org/scp.1): file transfer, local/remote paths, and SFTP vs. legacy SCP differences.
- [OpenSSH sftp(1)](https://man.openbsd.org/sftp.1): SFTP subsystem and operations on remote filesystems.
- [GNU Bash Manual — Shell Command Language](https://www.gnu.org/software/bash/manual/bash.html): quoting, parameter expansion, pipelines, shell execution environment, and startup files.
- [Microsoft Learn — about_Remote](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_remote): PowerShell remoting and session mechanisms.
- [Microsoft Learn — about_Remote_Variables](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_remote_variables): `$using:` and variable handling in remote sessions.
- [Microsoft Learn — Invoke-Command](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/invoke-command): remote script block execution via supported parameter sets/transports.
- [Microsoft Learn — Enter-PSSession](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/enter-pssession): interactive remote PowerShell session.
- [Microsoft Learn — PowerShell remoting over SSH](https://learn.microsoft.com/en-us/powershell/scripting/security/remoting/ssh-remoting-in-powershell): SSH server/subsystem requirements and remoting mechanism.

**Conclusion:** Ask **"who parses the command line, which process runs, on which host, with what environment and identity?"** before writing an SSH command or PowerShell remoting call. Once those boundaries are clear, issues with `PATH`, quoting, redirection, locale, stdin/stdout, and exit codes become far easier to diagnose while reducing the risk of writing to the wrong file or leaking credentials.
