# Interactive SSH and running a non-interactive command

## 1. Same server, why does typing a command after SSH differ from running a command directly?

A user logs into an authorized Linux machine using SSH:

~~~bash
# Illustrative. Replace example-host with an authorized host.
ssh student@example-host
~~~

After authenticating successfully, they get an interactive shell on the remote machine and can check <code>pwd</code>, <code>PATH</code>, run programs, and exit with <code>exit</code>. Yet when automating, they try:

~~~bash
# Illustrative way to invoke a non-interactive command.
ssh student@example-host 'command -v example-tool'
~~~

The command may fail to find <code>example-tool</code>, even though it just worked in the interactive session. Or a remote command may wait for input, mix color codes into output, return an unexpected exit code, or look for an environment variable the caller did not forward.

**This is not a contradiction:** the two ways of invoking SSH can initialize **different shells, terminals, stdin/stdout/stderr streams, startup files, environments, and process lifecycles**.

The lesson **"Interactive SSH and running a non-interactive command"** belongs to the **Remote Environments** chapter of module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. The module helps you master the command-line environment across shells, paths, quoting, environment variables, I/O streams, pipelines, exit codes, scripts, and processes, while distinguishing Bash from PowerShell to automate work safely and testably. This lesson connects those concepts to the **SSH client, remote shell, PTY, and networked command execution**.

**Learning objectives:**

1. Explain the difference between <code>ssh user@host</code> and <code>ssh user@host 'command'</code>.
2. Distinguish **SSH session**, **interactive shell**, **login shell**, and **pseudo-terminal (PTY)**.
3. Know when to use <code>-t</code>, <code>-T</code>, <code>-n</code>, <code>BatchMode</code>, and related options.
4. Clearly understand **two-layer parsing**: local shell first, remote shell second; avoid leaking secrets or introducing command injection.
5. Diagnose <code>PATH</code>, cwd, <code>HOME</code>, startup files, locale, and environment variables in remote execution.
6. Keep stdin, stdout, and stderr separate; understand how SSH exit codes differ from business outcomes.
7. Design remote jobs with explicit input, no human prompts, timeouts/cleanup, and safe retry behavior.
8. Use key authentication and **host-key verification** properly, without disabling host verification to "fix" automation.
9. Recognize differences when invoking SSH from Bash, PowerShell, CMD/Windows, and CI.

**Safety scope:** <code>ssh ...</code> examples are instructional templates only unless you have an authorized test server. Do not connect to real hosts, edit <code>sshd_config</code>, grant sudo privileges, enable forwarding, or alter host keys in practice exercises. Technical analysis does not imply granted access.

## 2. Architecture: the SSH client is not the remote shell

SSH is a protocol for establishing an authenticated and encrypted connection between a **client** and a **server**, which can then request channels to run a shell, run a command, transfer data, or perform other server-permitted SSH tasks.

~~~mermaid
flowchart LR
    U["User or CI job"] --> L["Local shell: Bash/PowerShell/CMD"]
    L --> C["SSH client on local machine"]
    C -->|"Authenticated SSH connection with verified host key"| S["SSH server (sshd)"]
    S --> P{"Request: shell or exec?"}
    P -->|"shell"| I["Remote shell, typically interactive"]
    P -->|"exec"| E["Command via remote shell/program"]
    I --> O["stdout/stderr, stdin, exit status"]
    E --> O
    O --> C
~~~

**Things not to conflate:**

- **Local shell** interprets what you type, expanding variables, quotes, and redirections **before invoking the ssh client**.
- **SSH client** communicates with the SSH server; it does not inherently understand every Bash syntax feature of the remote system.
- **SSH server** authenticates and authorizes the session and decides whether the shell/command/request is allowed.
- **Remote shell/program** performs variable expansions, executable lookup, config reads, and pipeline handling **in the remote context**.
- **SSH transport** carries data/exit status over channels; it does not guarantee a command is suitable for non-interactive execution.

### 2.1. One connection can open multiple channel types

In SSH, an interactive shell and an exec request are two ways of using a **session channel**. Features like SFTP, forwarding, and port tunnels use SSH differently; do not treat a port-forwarding channel as a shell session. Some servers restrict commands via <code>ForceCommand</code> or authorized-keys restrictions.

### 2.2. Remote identity is server-side identity

When using <code>ssh student@example-host</code>, the user account and permissions of the remote process are decided on the **server** and its authentication/authorization mechanisms, not by local <code>$USER</code> or <code>HOME</code>. Identical usernames on local and remote also do not guarantee identical UID/GID or filesystems.

## 3. ssh user@host: logging into a shell

An SSH call without specifying a command:

~~~bash
ssh student@example-host
~~~

in OpenSSH typically requests a **shell session** on the target host. If local stdin is a terminal and configuration permits, the client usually requests a **pseudo-terminal** for interactive use: typing commands, viewing prompts, using CLI editors, job control, and receiving keyboard signals.

~~~text
Local terminal
  user types: ssh student@example-host
      |
      v
SSH client <--- SSH connection ---> SSH server
                                      |
                                      v
                                Remote shell + PTY
                                      |
                                      v
                                prompt / commands
~~~

**Keep in mind:**

- The shell is selected based on remote account/server settings, not necessarily Bash.
- When a client requests a shell without a remote command, an OpenSSH server typically runs a login shell; startup behavior still depends on shell/sshd/PAM/config.
- There may be no PTY if local has no terminal, the server disallows it, or the client chooses otherwise.
- A fancy prompt does not prove the user has elevated privileges or the same environment variables as local.
- <code>exit</code> terminates the remote shell; the local shell remains and does not directly receive variables just <code>export</code>ed remotely.

### 3.1. A shell session has mutable state over time

If inside a remote shell you run:

~~~bash
export LESSON_MODE=manual
cd /tmp
~~~

those changes belong to that **remote shell process** and can be inherited by its remote child processes. On SSH exit, they do not return to the local shell. A subsequent SSH invocation typically starts a new session/process and does not automatically inherit every state change made in the prior shell.

**Practical exception:** commands in a session may modify config files or create services or background processes, and those external effects can persist. Logging out of SSH is not a filesystem transaction or rollback.

## 4. ssh user@host 'command': a non-interactive exec request

When a remote command is provided, for example:

~~~bash
ssh student@example-host 'id -un'
~~~

the SSH client asks the server to run a **command** rather than requesting an interactive shell prompt. In typical OpenSSH setups, the server usually invokes **the target account's registered shell with the <code>-c</code> option** to interpret the command string. By default, no PTY is allocated for a remote command unless options/config request one.

### 4.1. Core differences

| Attribute | <code>ssh student@host</code> | <code>ssh student@host 'command'</code> |
| --- | --- | --- |
| Intent | Session to enter further commands interactively | Execute a supplied command/request |
| Remote request | Shell | Exec |
| Typical remote shell mode | Login/interactive when a PTY is present | Noninteractive, often non-login |
| Default PTY | Usually requested when local has a TTY | Usually not requested |
| stdin | User typing at terminal or connected source | Local stdin/pipe/file if not redirected |
| stdout/stderr | Tailored for interaction/PTY; streams may merge characteristics | Usually separate SSH streams, suitable for logs/data |
| Startup/profile | Per shell/login/session | Per exec/noninteractive shell and configuration |
| Lifecycle | Until the shell exits | Until the remote command/session exits |
| CI usage | Not the default choice | Usually more appropriate if the command does not prompt |

**"Remote command" does not mean SSH skips authentication.** The SSH client may still need a passphrase, password, host-key confirmation, keyboard-interactive authentication, or an agent. These steps must be designed separately for unattended jobs.

### 4.2. There is no single "standard SSH environment"

The configured shell on the remote side could be <code>bash</code>, <code>zsh</code>, <code>dash</code>, <code>fish</code>, <code>PowerShell</code>, or another program. OpenSSH is common, yet a server can enforce command restrictions, chroot, PAM, ForceCommand, or a container entrypoint. Do not treat the table above as an absolute contract for every SSH implementation.

## 5. Four separate axes: login, interactive, PTY, and command

Consider four conceptually independent variables:

1. **Login shell:** shell started in login mode; may read login profiles.
2. **Interactive shell:** shell accepting user interaction per its own rules.
3. **PTY:** pseudo-terminal device allocated for the remote session; affects line discipline and TTY-aware programs.
4. **Remote exec command:** a request to run a command string instead of a shell session without a command.

A session can be **noninteractive yet still have a PTY** if you force one with <code>ssh -t host 'command'</code>. Conversely, a program can run inside an **interactive shell while stdout is not a TTY** if output is redirected.

### 5.1. Indicators in remote Bash

In Bash, if you want to **observe** the mode, you can use:

~~~bash
case $- in
    *i*) printf 'interactive Bash\n' ;;
    *)   printf 'noninteractive Bash\n' ;;
esac

if [[ -t 0 ]]; then
    printf 'stdin is a TTY\n'
else
    printf 'stdin is not a TTY\n'
fi
~~~

The <code>i</code> flag belongs to **Bash**, not every shell. <code>[[ -t 0 ]]</code> asks about the stdin file descriptor, not whether "a human is sitting ready to type".

### 5.2. Why does the same user see a different PATH?

An interactive login shell may read a profile and set up version managers/SDKs in `PATH`. A remote exec request may use a non-login/noninteractive shell with **different startup rules**. Additionally, `sshd`, PAM, the account shell, system configs, and command launchers can set `PATH`/`HOME`/locale.

Do not claim remote exec **always** skips <code>~/.bashrc</code>: Bash has special behavior when it detects being invoked noninteractively by a remote shell daemon, and some builds/configs also have their own mechanisms. The right practice is to **measure the target process itself and avoid depending on interactive profiles in automation**.

## 6. PTY: helpful for human use, potentially harmful for machine-readable data

When a PTY is requested, the remote side usually sees a **terminal device**, and the remote line discipline may transform certain characters/streams according to terminal settings. This suits interactive shells, terminal utilities, or full-screen UIs, but is not the ideal default for data transfer.

### 6.1. How does a PTY alter output?

Some applications emit:

- ANSI escape sequences/colors or progress bars.
- CR characters to overwrite lines.
- Output wrapped to terminal columns or pager mode.
- Input echo/signals from the terminal line discipline.
- Mixed stdout/stderr characteristics through the PTY instead of two distinct channels.

Therefore, when transferring JSON/CSV, binary data, or byte-compared output, **do not allocate a PTY unless needed**.

### 6.2. A TTY is not proof of authorization

Having a PTY does not make a user root, change sudoers, or grant file permissions. A program asking for a terminal to read a password can still fail if credentials/policy disallow it. Forcing a PTY just to bypass a login/prompt failure in CI hides a design issue rather than solving it.

## 7. -t, -tt, and -T: requesting or disabling a pseudo-terminal

The OpenSSH client offers common options:

~~~bash
# Default with a remote command: usually does not request a PTY.
ssh student@example-host 'id -un'

# Request a PTY for the remote session/command.
ssh -t student@example-host 'tty'

# Force requesting a PTY even more strongly, depending on client/server.
ssh -tt student@example-host 'tty'

# Disable PTY allocation even if other config requests it.
ssh -T student@example-host 'id -un'
~~~

These commands are illustrative and require an authorized host.

| Flag | Meaning in OpenSSH | When to use |
| --- | --- | --- |
| No flag | Automatic PTY usually based on shell/command and local terminal | Basic default |
| <code>-t</code> | Request pseudo-terminal allocation | Remote command genuinely needs a terminal UI |
| <code>-tt</code> | Force TTY allocation more strictly | Exact terminal requirement and consequences understood |
| <code>-T</code> | Do not request a pseudo-terminal | Remote automation/logs/data streams |

### 7.1. Why does -t sometimes still warn that a PTY could not be allocated?

Some SSH invocations come from jobs with no local stdin TTY, so <code>ssh -t</code> may warn that pseudo-terminal allocation is not automatic in that context. <code>-tt</code> forces the request where the client permits, yet **does not guarantee the server agrees** or the target app behaves properly.

The server may set <code>PermitTTY no</code>, authorized-key restrictions, or ForceCommand. Never attempt to bypass your organization's PTY restrictions.

### 7.2. Do not force a PTY just to solve a sudo prompt

A familiar error:

~~~text
sudo: a terminal is required to read the password
~~~

Depending on sudo policy, a program may require a TTY/authentication input. <code>ssh -t host 'sudo ...'</code> may change the symptom, but it does not make the command **truly noninteractive**. CI with no human to type a password can still hang.

Proper design identifies the needed privilege, uses authorized credentials/policies, and uses an interface requiring no prompt. We will examine <code>sudo -n</code> later.

### 7.3. Disable PTY to preserve structured output

~~~bash
# Illustrative read-only remote script/command with text output.
ssh -T student@example-host '/usr/bin/id -un'
~~~

If the target command returns JSON, keep stdout clean JSON, send diagnostics to stderr, and avoid shell startup output. For binary streams, inspect both client/server paths and ensure the command actually emits raw bytes without a PTY or line-oriented text filters.

## 8. -n, StdinNull, and the story of the ssh client's stdin

By default, <code>ssh</code> can read **stdin from the local process** and forward it over the remote session/channel. This is useful when sending files or scripts, yet dangerous if the remote command does not expect input.

~~~bash
# -n makes ssh receive EOF instead of reading the caller's stdin.
ssh -n student@example-host '/usr/bin/id -un'

# An alternative in Unix shells:
ssh -T student@example-host '/usr/bin/id -un' </dev/null
~~~

In OpenSSH, <code>-n</code> usually redirects stdin to <code>/dev/null</code>. Some configs use the <code>StdinNull yes</code> option with related semantics.

### 8.1. Why can ssh inside a while read loop "swallow" later lines?

This is a classic Bash bug:

~~~bash
while IFS= read -r host; do
    # Not recommended: ssh can read from the same stdin.
    ssh "$host" 'hostname'
done < hosts.txt
~~~

<code>read</code> and <code>ssh</code> are **sharing the stdin file descriptor**. When <code>ssh</code> reads from it, it can consume lines intended for the loop, causing later hosts to be skipped.

If the remote command **needs no stdin**:

~~~bash
while IFS= read -r host || [[ -n $host ]]; do
    [[ -n $host ]] || continue

    # Only run against validated/allowlisted hostnames.
    ssh -n -T "$host" '/usr/bin/hostname'
done < hosts.txt
~~~

The <code>-n</code> flag stops SSH from reading the loop's input data. However, this example is not automatically safe with an untrusted host list: you must validate hostnames/SSH config, avoid argument injection, set timeouts, and confirm authorization to connect to those hosts. In real workflows, capture the exit status of **each** host; otherwise failures from earlier iterations can be masked by the last iteration.

### 8.2. Do not use -n when you intend to pass data via stdin

~~~bash
# Pattern for piping text into remote stdin; do not use -n.
printf 'sample\n' | ssh -T student@example-host 'wc -l'
~~~

Local <code>printf</code> emits text; SSH forwards stdin to remote <code>wc</code>. If you add <code>-n</code>, remote input may be cut off with EOF and yield the wrong count.

**Rule:** pick one contract clearly: if the *remote command needs no stdin*, detach stdin; if the *remote command processes a stream*, explicitly connect the producer and preserve bytes/EOF.

### 8.3. -N is completely different from -n

OpenSSH is **case-sensitive**:

- <code>-n</code>: redirects stdin so the client does not read local input.
- <code>-N</code>: do not execute a remote command; typically used when setting up forwarding/tunnels.

Do not use <code>-N</code> to "run a non-interactive command": it is designed for a different SSH purpose.

## 9. SSH forwarding data: what happens to stdout and stderr?

When a remote command does not use a PTY, OpenSSH can forward remote stdout and stderr to **the corresponding streams** of the ssh client. This is the foundation for using SSH in pipelines or capturing results to files.

~~~bash
# Command name is illustrative, authorized command.
ssh -T student@example-host 'some-command' > result.txt 2> diagnostics.log
~~~

Here:

- Redirections <code>></code> and <code>2></code> are performed by the **local shell**.
- Files <code>result.txt</code> and <code>diagnostics.log</code> are created on the **local machine**.
- The remote command gets the remote environment/cwd, without automatically inheriting local cwd.
- The command can fail before running remotely (e.g., auth/transport error), in which case local stderr can still hold SSH diagnostics.

**Caution:** <code>></code> usually overwrites files. Do not run the sample above over files with important data; use a test workspace, controlled paths, and proper log retention policies.

### 9.1. If a PTY is allocated, stderr may not stay separate as expected

With a PTY, many remote programs write to the terminal device; remote line discipline and stream attachment can cause stdout/stderr **no longer to behave as two independent application streams**. In particular, do not treat <code>ssh -tt ... >data 2>errors</code> as guaranteeing completely clean data.

### 9.2. Local redirection differs from remote redirection

Compare two cases:

~~~bash
# Redirection in LOCAL shell:
ssh -T student@example-host 'printf "ok\n"' > local-result.txt

# Redirection inside the remote command string:
ssh -T student@example-host 'printf "ok\n" > remote-result.txt'
~~~

In the first command, the local shell creates <code>local-result.txt</code>. In the second, the **remote shell** handles <code>></code> and creates <code>remote-result.txt</code> relative to the remote cwd.

This is a critical distinction when a job "succeeds" yet you cannot find the artifact anywhere in the CI workspace.

### 9.3. A stderr line does not replace exit status

SSH can print host key warnings, timeouts, or diagnostics on stderr. A remote command can also write warnings to stderr while still returning 0. Therefore:

- Check exit status.
- Distinguish SSH transport/authentication errors from remote application errors.
- If structured data is needed, enforce schemas and validation on stdout.
- Do not parse a human-readable SSH message as the sole API.

## 10. Exit code: which layer's result does ssh return?

When a remote command runs successfully at the protocol level, the OpenSSH client usually returns the **exit status of the remote command/session**.

~~~bash
# Assuming authorized host and remote shell understands exit syntax:
ssh -T student@example-host 'exit 7'
rc=$?
printf 'ssh command exit: %s\n' "$rc"
~~~

If the remote command exits with status 7 and the transport/channel functions normally, local <code>ssh</code> typically returns 7.

### 10.1. Code 255 can be ambiguous

The OpenSSH client typically returns <code>255</code> when an error occurs in the **client, connection, authentication, protocol, or SSH session**. However, a remote program can also exit with 255. Looking at exit status 255 alone is **insufficient** to conclude it was a transport failure rather than a remote application exit 255.

Diagnosis should combine:

1. SSH client exit status.
2. SSH-layer logs/diagnostics (limiting sensitive info).
3. Remote output and error schema.
4. Confirmation of whether the command actually started when the distinction matters.

### 10.2. Do not let logging overwrite status

~~~bash
if ssh -n -T student@example-host '/usr/bin/true'; then
    printf 'Remote command succeeded\n'
else
    rc=$?
    printf 'Remote command or SSH failed: %s\n' "$rc" >&2
fi
~~~

This captures status in the <code>else</code> branch when the command fails, without placing a <code>printf</code> between SSH and reading <code>$?</code>. Still, the snippet only logs the status and does not classify the root cause in detail.

### 10.3. With a local pipe, there is another status layer

~~~bash
ssh -n -T student@example-host 'some-command' | grep 'READY'
~~~

In Bash, the default pipeline exit status comes from the **last stage** (<code>grep</code>) and can mask an <code>ssh</code> failure. <code>set -o pipefail</code> changes those semantics; if you need each stage's code, capture <code>PIPESTATUS</code> immediately after the pipeline.

**Do not enable <code>pipefail</code> and treat every nonzero code as the same error:** <code>grep</code> can return 1 on no match, whereas SSH has auth/transport errors or remote exit codes. The job must understand those contracts.

### 10.4. SSH does not prove background tasks finished

~~~bash
# Illustrative design bug: remote shell may only start a child and exit.
# ssh host 'start-background-task &'
~~~

An SSH client returning 0 when the remote shell exited is **not proof** that a managed remote background job ran to completion. The child might still be running, terminate on session close, or lose stdout/stderr depending on how it was launched.

For remote automation that must wait for completion, use a job manager/service and an explicit status-checking interface rather than relying on <code>&</code> or a "Started" message.

## 11. Local shell and remote shell: two different parsing passes

Look at this command from local Bash:

~~~bash
ssh student@example-host 'printf "%s\n" "$HOME"'
~~~

**Layer 1 — local Bash:** single quotes protect the entire remote command string, so local <code>$HOME</code> is not expanded. The local shell passes the command string to <code>ssh</code>.

**Layer 2 — SSH/remote shell:** the server receives the string and runs it per shell/command policy. If the remote shell is POSIX-compatible with the example syntax, <code>$HOME</code> is expanded from the **remote environment**.

If you use double quotes locally:

~~~bash
# Local Bash expands $HOME before sending SSH:
ssh student@example-host "printf '%s\n' \"$HOME\""
~~~

then the remote command string may contain the **local machine's HOME path**, not remote HOME. This is a latent logic bug, and sometimes a security issue if untrusted input text is inserted into the command.

### 11.1. Table distinguishing where interpretation occurs

| Element | Where handled if written outside remote quotes? | If inside the remote command string? |
| --- | --- | --- |
| <code>$HOME</code> in local Bash | Local Bash may expand | Remote shell may expand |
| <code>$(pwd)</code> | Local Bash if unquoted | Remote shell if text arrives intact |
| <code>*</code> glob | Local shell per context | Remote shell or tool if glob remains |
| <code>></code> redirection | Local shell if outside command argument | Remote shell if inside string |
| <code>|</code> pipeline | Local shell if outside quotes | Remote shell if inside string |
| <code>PATH</code> lookup | Locates local <code>ssh</code> | Locates remote executable |
| <code>~</code> | Local tilde expansion when valid | Remote shell may expand if syntax fits |

**Guidance:** where the text is parsed decides **which machine reads files, which machine runs commands, and whose process permissions apply**.

### 11.2. SSH takes a command string, not a normalized remote argv

A dangerous misconception is that:

~~~bash
ssh student@example-host some-tool "$argument"
~~~

guarantees <code>$argument</code> arrives as **one intact argument at the remote tool**. In OpenSSH, arguments after the hostname can be **joined into a single remote command string** to be re-parsed by the server/remote shell. Local quoting shields the argument from the local shell, not from **remote parsing**.

If <code>$argument</code> contains whitespace, quotes, semicolons, dollar signs, backticks, command substitution syntax, or newlines, remote behavior can change unexpectedly.

**Do not pass untrusted data by concatenating it into a remote command string.** Use a safer interface: a fixed remote script, data via stdin/SFTP/schema-checked file, or an API that truly separates code from data.
## 12. Quoting over SSH: separating code from data

Even on one machine, quoting requires distinguishing single quotes, double quotes, escaping, expansion, word splitting, and globbing. Over SSH there may be **at least two shell parsers** and differing rules across Bash, PowerShell, CMD, remote POSIX shells, or custom login shells.

### 12.1. Local-vs-remote expansion example

~~~bash
# Keep literal $HOME so the remote shell expands it:
ssh student@example-host 'printf "Remote home: %s\n" "$HOME"'

# Use double quotes locally, causing $HOME to expand locally:
ssh student@example-host "printf 'Sent home: %s\n' \"$HOME\""
~~~

The two outputs can differ on a host distinct from the caller machine. There is no universal rule that "single quotes everywhere is safe": local single quotes protect only one layer; the remote command string is still interpreted.

### 12.2. Untrusted input must not be concatenated into shell code

The following pattern **must not be used**:

~~~bash
# DO NOT DO THIS: data becomes remote shell code.
# ssh student@example-host "grep $untrusted_pattern /path/to/file"
~~~

If <code>untrusted_pattern</code> contains shell-significant characters, the remote shell can treat it as command syntax, redirection, or substitution. Quoting the local variable is not enough to stop remote parsing.

Some systems use shell-specific quoting functions (such as <code>printf '%q'</code> in Bash) to represent data; this is only suitable for the **exact remote shell dialect and controlled encoding**. Do not treat it as a general method for turning arbitrary data into shell arguments over SSH.

### 12.3. Better approach: invoke a trusted remote script with an input protocol

Suppose the server has a managed program:

~~~text
/opt/approved/bin/process-records
~~~

Design that program to read data from stdin with an explicit schema:

~~~bash
# Illustrative, only when the remote tool and account are authorized.
# cat ./records.jsonl | ssh -T student@example-host \
#     '/opt/approved/bin/process-records --format jsonl'
~~~

When the target program parses JSONL/CSV/binary using a proper parser, **data never becomes shell source code**. You still must enforce schema validation, size limits, credentials, EOF, and exit status. Do not assume a program is automatically safe just because it reads stdin.

### 12.4. SFTP/SCP to transfer files, SSH exec to process

For data that needs to become a file remotely, use a file transfer protocol such as SFTP or SCP per organizational policy. Then run a remote command with a **defined path and interface**.

Do not mix data into a remote command string or assume SCP always parses paths identically across all OpenSSH versions. Newer OpenSSH versions can use SFTP as the default backend for <code>scp</code>, and path expansion/remote shell quoting and escaping differ by mode/version.

**Safety contract:** verify host key and user, validate the authorized destination file path, avoid unintended overwrites, verify bytes/hashes when critical, and never treat untrusted paths as code.

## 13. Sending a script to remote over stdin with sh -s

When a few fixed commands are needed without pre-placing a script file remotely, SSH can stream **script text** over stdin to the remote shell.

~~~bash
# Syntax illustration; only run against authorized hosts.
ssh -T student@example-host '/bin/sh -s' <<'REMOTE_SCRIPT'
printf 'Remote shell started\n'
printf 'Remote user: '
id -un
printf 'Remote cwd: '
pwd -P
REMOTE_SCRIPT
~~~

With a **quoted here-document delimiter** <code>&lt;&lt; 'REMOTE_SCRIPT'</code> in local Bash, the script body is not variable-expanded by the local shell per quoted here-doc rules. Remote <code>/bin/sh</code> reads stdin and executes according to the shell syntax it supports.

### 13.1. Two easy-to-confuse situations

- **The script is read from stdin.** If the script itself also tries to read data from stdin, the two roles—**script transport** and **data input**—can conflict. Use a separate file, an explicitly designed descriptor/protocol, or a deployed remote executable.
- **Shell dialect matters.** <code>/bin/sh</code> is not synonymous with Bash on every Linux/Unix system; features like <code>[[ ... ]]</code>, arrays, or process substitution may fail in POSIX sh. If Bash is required, use <code>bash -s</code> only after verifying Bash exists and its version fits.

### 13.2. Do not use a here-doc to insert arbitrary untrusted data

~~~bash
# Never build a script from unverified text and send it to run.
# Lines inside the here-doc are treated by the remote shell as CODE.
~~~

A quoted delimiter only prevents **local expansion of the body**; it does not make the transmitted script harmless data. That script still executes code with the remote account's privileges.

### 13.3. A trusted local script file

~~~bash
# Structure when you have a reviewed POSIX sh script:
# ssh -T student@example-host '/bin/sh -s' < ./trusted-check.sh
~~~

Do not attach <code>-n</code> to this example: <code>-n</code> blocks stdin so the remote shell receives no script. Know what resources the script modifies; remote account permissions and policy must authorize it before running.

### 13.4. Passing script arguments requires separate design

Do not assume:

~~~bash
# DO NOT ASSUME parameters preserve remote argv:
# ssh host '/bin/sh -s' "$untrusted_argument" < ./script.sh
~~~

is safe for arguments with whitespace/metacharacters. Remote commands still go through a parsing layer. For arbitrary input, pass data via a **schema-checked file/stream**, or use a remote API/tool whose interface truly preserves argument boundaries rather than guessing at string concatenation.

## 14. Remote command stdin: files, pipes, and interaction are not the same

A remote command can receive stdin in several ways:

| Local invocation | Typical remote stdin | What to check |
| --- | --- | --- |
| <code>ssh host 'tool'</code> | Local stdin if client did not block it | May wait for user or consume a loop's input |
| <code>ssh -n host 'tool'</code> | EOF/null input | Suitable only if tool needs no input |
| <code>data | ssh -T host 'tool'</code> | Data stream from local producer | Tool must know schema/EOF |
| <code>ssh -T host 'tool' &lt; input.txt</code> | Bytes from local file | File is local; tool reads remote stdin |
| <code>ssh host 'tool &lt; remote.txt'</code> | Input file opened by remote shell | File is remote, path relative to remote cwd |
| <code>ssh -t host 'tool'</code> | PTY/terminal behavior | Not suitable by default for raw bytes |

### 14.1. When byte-for-byte data transfer is needed

Conceptual example:

~~~bash
# Only when remote has wc and authorization is granted:
# ssh -T student@example-host 'wc -c' < ./input.dat
~~~

The local shell opens the file on the **local machine**, SSH streams bytes over the channel, and the remote program counts received bytes. Without a PTY and without intermediate text transforms, this is a suitable path for sending binary bytes. However, verifying **exact content** requires hashes/checksums on both ends, since byte counts do not catch same-length alterations.

### 14.2. Data without a trailing newline

SSH does not automatically append a newline to stdin data. Yet if you pass through line-oriented commands like <code>read</code>/<code>echo</code>/text filters, they can change newlines, BOMs, encoding, or record boundaries.

For a format with a byte-level contract, avoid a PTY and unnecessary text conversions. Do not assume text files that look identical on screen are byte-identical.

### 14.3. EOF is a stream event, not the Enter key

A remote command reads until EOF to know data has ended. If the local producer fails to close the pipe or another process still holds the write descriptor open, the remote reader can wait indefinitely even though no prompt was issued.

When debugging a "hung SSH command", distinguish: SSH waiting for authentication, the remote tool waiting for stdin, a background descendant holding streams open, or an unclosed network connection.

## 15. Remote environment: PATH, HOME, cwd, and startup files

A common failure:

~~~text
Interactive SSH terminal: example-tool runs
SSH exec command: example-tool: command not found
~~~

Possible causes include **different PATH**, different executable, an application requiring a terminal, or the remote shell performing different startup.

### 15.1. Measuring the real context in the remote process

On a test host allowing read-only commands:

~~~bash
ssh -n -T student@example-host '
    printf "User: "
    id -un
    printf "Cwd: "
    pwd -P
    printf "Shell PATH has /usr/bin: "
    case ":$PATH:" in
        *:/usr/bin:*) printf "yes\n" ;;
        *) printf "no\n" ;;
    esac
    printf "Tool found: "
    command -v example-tool || printf "not found\n"
'
~~~

The example assumes the remote shell understands POSIX syntax. It avoids dumping the full environment or secret values. If `id`, `pwd`, or shell syntax differs remotely, use the platform-equivalent method.

### 15.2. Do not depend on .bashrc/.profile for remote jobs

A Bash login interactive shell may read different profile/rc files than a remote exec shell. Moreover, Bash has special rules when it detects a noninteractive shell launched by a remote shell daemon; user-written configs may also explicitly <code>return</code> when noninteractive.

Therefore, do not state "ssh remote commands never load .bashrc" or "remote commands always load .bashrc". Instead:

1. Identify the remote login shell and version.
2. Identify the exec request's shell if the SSH server uses <code>-c</code>.
3. Check variables/executables **in the exact command mode**.
4. Provide `PATH`/config explicitly for the job rather than expecting a profile to run opportunistically.

### 15.3. Forcing a login shell is a conditional choice

~~~bash
# Illustrative only when remote has Bash:
# ssh -T student@example-host 'bash -lc "command -v example-tool"'
~~~

Some use <code>bash -lc</code> to bring login startup logic into a remote command. That may replicate part of an interactive environment, yet also introduces side effects:

- Profiles may print text to stdout, corrupting JSON/data.
- Shell startup may depend on a terminal and fail without a TTY.
- `PATH` may pick the wrong version via profile rules.
- Extra quoting layers make bugs or command injection easier.

For CI, it is generally better to **pin toolchains, absolute paths, and environment contracts** than to turn every remote command into a login shell.

### 15.4. Remote cwd does not automatically equal the caller's cwd

~~~bash
# Prints remote cwd without changing local cwd:
ssh -n -T student@example-host 'pwd -P'
~~~

Even if you ran `cd` into a project locally, remote cwd is still decided by SSH server/session setup. To run a job in a remote project, set the working directory in a **controlled remote script**:

~~~bash
# Illustrative if the remote project is authorized and exists:
# ssh -n -T student@example-host \
#    'cd /opt/approved/project && /opt/approved/bin/check --mode verify'
~~~

Use <code>&&</code> so the main command does not run if changing cwd fails. Avoid constructing <code>cd "$untrusted_path"</code> by concatenating data into remote shell code.

## 16. Local environment variables do not transfer automatically to remote

A variable `export`ed on the local machine:

~~~bash
export LESSON_MARKER=local-only
~~~

does not mean the remote command sees <code>LESSON_MARKER</code>. SSH does not copy the entire environment between hosts.

In OpenSSH, variables sent over SSH may involve:

- Client configuration <code>SendEnv</code> or <code>SetEnv</code>.
- Server policy <code>AcceptEnv</code>.
- Session setup through the SSH daemon, PAM, or account shell.
- Environment variables set by the remote shell/program itself.

### 16.1. SendEnv requires matching AcceptEnv

Conceptually, **the client asks to send certain variables**, yet the server must **accept**. A name not in the server's AcceptEnv should not be expected in the remote process. Furthermore, the client might not have the variable set, or the remote shell/profile might overwrite it after the SSH request is processed.

Do not modify the SSH server's <code>AcceptEnv</code> just to make a script work without administrative authorization and risk assessment.

### 16.2. TERM has special handling when allocating a PTY

When allocating a PTY, client/server normally exchange terminal type for the remote terminal. That does not mean variables such as <code>EDITOR</code>, <code>LANG</code>, <code>VIRTUAL_ENV</code>, or <code>PATH</code> are also forwarded intact.

### 16.3. Secrets should not rely on SendEnv

If a job needs a token for a remote application, do not turn <code>SendEnv</code> into a general secret-distribution channel. Passing secrets via environment increases exposure surface: child processes, dumps, logs, and remote apps may see the value.

Prefer an organization-supported credential/secret provider on the target host, a remote service identity, and a controlled authorization flow. Never echo tokens in remote command strings, command-line arguments, or debug output.

### 16.4. Variables cannot be used to authenticate OS identity

<code>USER</code>, <code>LOGNAME</code>, <code>HOME</code>, or arbitrary user-supplied names are data. They do not replace kernel credentials, SSH authorization, or filesystem permissions. A remote service must never grant privileges just because it received a string <code>USER=admin</code>.
## 17. Two different authentications: server identity and user identity

When connecting via SSH, there are at least two distinct questions:

1. **Are you connecting to the intended server?** This is **SSH server host key** verification.
2. **Does the server accept your user identity?** This is **user authentication**: public key, certificate, password, keyboard-interactive, or another server-allowed mechanism.

The two mechanisms protect different boundaries. Having a valid private key to log in **does not replace host key verification**. Connecting to a spoofed server can expose data, alter the wrong resources, or incur other risks even though the session is encrypted.

### 17.1. known_hosts and host-key verification

In OpenSSH, trusted host keys are typically stored in client `known_hosts` per configuration. When a new or changed host key appears, the client has policies to prompt/reject/handle based on <code>StrictHostKeyChecking</code>.

For automation, it is generally best to:

- Explicitly define authorized hostnames/targets.
- **Verify the fingerprint or host certificate via a trusted source outside the channel being verified**.
- Provision `known_hosts`/CA trust onto CI runners or machines from a managed source.
- Enforce host key checking on connection; if the host is untrusted or the key changed unexpectedly, **fail closed**.
- Maintain a host-key rotation process rather than disabling checks just because a key changed after a server rebuild.

### 17.2. StrictHostKeyChecking=yes for jobs

~~~bash
# Illustrative only when the host is trusted and known_hosts is provisioned.
ssh -o StrictHostKeyChecking=yes \
    -o BatchMode=yes \
    -n -T student@example-host '/usr/bin/id -un'
~~~

With <code>StrictHostKeyChecking=yes</code>, the client will not automatically trust an unknown new host in cases needing confirmation. When a host key mismatches, the job should fail so operators can investigate why.

**Do not** use tricks like <code>StrictHostKeyChecking=no</code> or pointing to an empty `known_hosts` to "make CI pass". That undermines SSH's most important guarantee: knowing you are talking to the right server.

### 17.3. ssh-keyscan alone does not prove a host key is genuine

<code>ssh-keyscan</code> can collect host public keys advertised over the network, yet running <code>ssh-keyscan</code> against a hostname and trusting its output immediately **does not independently verify** that hostname is the machine you intend to reach.

Compare fingerprints against admin-verified records via an independent channel or use trusted SSH host certificate infrastructure. Do not pipe unverified keyscan output straight into `known_hosts` in a pipeline and call it secure.

## 18. User authentication: keys, agent, BatchMode, and prompts

Even when a remote command needs no stdin, the SSH client may still need to authenticate the user. For example:

- Password.
- Passphrase to unlock a private key.
- Keyboard-interactive challenge/MFA.
- An SSH agent already holding valid credentials.
- A certificate/token issued by an organizational mechanism.

A truly unattended job must use an **authorized authentication method suitable for automation**, rather than depending on a human entering credentials each time.

### 18.1. BatchMode=yes

OpenSSH supports <code>BatchMode=yes</code> to suppress/disable interactive SSH authentication prompts to the user. When credentials are missing or host-key policy fails, the job should **fail** instead of waiting for a password.

~~~bash
# Illustrative for an account/host with valid key/cert policy.
ssh -o BatchMode=yes \
    -o StrictHostKeyChecking=yes \
    -n -T student@example-host '/usr/bin/true'
~~~

<code>BatchMode</code> does not solve the **remote tool asking questions** after SSH authentication completes. If the remote command calls <code>read</code>, <code>sudo</code>, an editor, or an interactive app, it may still fail or hang on that command's stdin/PTY.

### 18.2. -i, IdentitiesOnly, and private keys

<code>ssh -i path/to/key</code> selects an identity file in OpenSSH invocations. <code>IdentitiesOnly=yes</code> can be used to restrict which identities the client offers as configured, especially when an agent holds many keys.

~~~bash
# Illustrative; only use keys you are authorized to manage.
# ssh -i /secure/path/id_key -o IdentitiesOnly=yes \
#     -o BatchMode=yes -T -n student@example-host 'id -un'
~~~

**Do not** commit private keys into repositories/CI artifacts, print keys to logs, or set overly broad permissions just so a job can read them. Key management can use an SSH agent, certificate issuance, hardware-backed keys, or provider-specific credential integration per organization standards.

### 18.3. BatchMode does not replace MFA policy

If a system requires MFA/interactive authentication every time and has no provisioned machine identity option, a job cannot legitimately "bypass MFA". Design a separate service account/credential flow with proper scope, expiration, audit, and approval.

### 18.4. Agent forwarding -A: convenience paired with a trust boundary

SSH agent forwarding lets the remote session use the local client's agent socket/protocol in certain setups. It **does not mean copying the private key**, yet a compromised remote machine can abuse the agent's capabilities while forwarding is active.

Do not enable <code>ssh -A</code> by default for every host or CI runner. Prefer no forwarding, or design workflows with dedicated jump/proxy/credentials and strict controls when genuinely needed.

## 19. ~/.ssh/config and connection policy for automation

With the OpenSSH client, configuration can come from command-line options, user config, system config, and <code>Host</code> / <code>Match</code> rules. This affects hostname aliases, ports, usernames, identities, proxy/jump hosts, timeouts, PTY requests, and environment.

Example solely for **reading/understanding** a configuration for an authorized host:

~~~sshconfig
# ILLUSTRATIVE. Do not write to ~/.ssh/config without a requirement.
Host course-remote
    HostName approved.example.org
    User student
    Port 22
    BatchMode yes
    StrictHostKeyChecking yes
    RequestTTY no
    ForwardAgent no
    ConnectTimeout 10
~~~

If this configuration exists and is properly managed, an invocation could be:

~~~bash
# Illustrative; alias must actually be provisioned.
ssh -n -T course-remote '/usr/bin/id -un'
~~~

However, a config file does not verify the host if `known_hosts`/CA trust is not provisioned and verified. The value <code>approved.example.org</code> is only an illustrative name, not an authorized host.

### 19.1. Inspecting effective client configuration without connecting

With a supporting OpenSSH client:

~~~bash
ssh -G course-remote
~~~

<code>-G</code> prints the computed configuration and exits, normally **without establishing an SSH connection**. Output may contain hostnames, users, key paths, proxies, and system topology details; do not post it in full to shared logs if it holds internal data.

### 19.2. Port, ProxyJump, and bastion

Some networks only allow SSH to internal machines through an authorized **bastion/jump host**. OpenSSH provides <code>ProxyJump</code> or <code>-J</code> to route connections through a jump host where supported.

This does not remove the need to verify host identity. Trust must be managed for both the bastion and the target machine, along with keys, proxy policies, and network access. Do not bypass network segmentation via tunnels/forwarding without organizational approval.

### 19.3. Multiplexing and ControlMaster

OpenSSH can reuse connections via <code>ControlMaster</code>/<code>ControlPath</code>/<code>ControlPersist</code> to reduce overhead across multiple commands. This is a **connection lifecycle** optimization; it does not turn independent remote exec requests into a single interactive shell sharing all state.

A later remote command does not automatically receive variables `export`ed by a previous command whose shell has exited. When using multiplexing, protect permissions on the socket/control path and understand timeouts/cleanup; do not enable global multiplexing merely to work around environment errors.

## 20. Remote sudo: privilege policy differs from SSH authentication

Successfully logging in via SSH is **authentication to a remote user account**, not automatic permission to run root commands. A remote command may invoke <code>sudo</code>, yet sudo has its own policy and prompts.

~~~bash
# Read-only illustration when remote user ALREADY has sudo for the command.
# ssh -n -T student@example-host 'sudo -n /usr/bin/id -u'
~~~

### 20.1. sudo -n and non-interactive mode

In common sudo implementations, <code>-n</code> requests noninteractive mode: if the command requires a password or is disallowed, it fails instead of prompting. However, it **grants no new permissions** and does not make arbitrary commands valid.

Cases to distinguish:

- SSH authentication fails before the remote command runs.
- SSH authentication succeeds, yet sudoers **disallows** the command.
- Sudoers allows it, yet requires authentication that <code>-n</code> cannot prompt for.
- Sudo launches the command, yet the command's application itself fails.
- Sudo policy requires a terminal for the command, regardless of remote SSH mode.

Do not "fix" errors by enabling <code>NOPASSWD: ALL</code>, allowing every command, or forcing a PTY everywhere. Automation needs **officially granted least privilege** for specific executables/arguments and the right service identity.

### 20.2. sudo can alter the environment a second time

The SSH remote session has one environment; when running <code>sudo</code>, sudoers may apply `env_reset`, `secure_path`, or other rules that further change `PATH`, `HOME`, locale, and custom variables.

~~~text
Local shell environment
  -> SSH authentication/session setup
  -> Remote shell/program environment
  -> sudoers/PAM filtering
  -> Privileged command environment
~~~

Consequently, a remote command finding a tool by bare name does not prove the same name will be found **after sudo**. Specify trusted paths and check the granted rules.

### 20.3. Do not use SSH to circumvent privilege controls

SSH options only change **how the session is transported/launched**; they do not grant higher OS privileges. If a command is denied by policy, the proper path is requesting authorization or redesigning the workflow through administrative processes, not wrapping extra shells or environments to bypass controls.
## 21. Timeout and keepalive: a live connection does not mean the job finished

An SSH command can hang at several layers:

1. Hostname resolution or TCP connection.
2. SSH handshake, host-key verification, and authentication.
3. Remote session initialization.
4. Remote command running or waiting for stdin.
5. Remote command returning output very slowly or a descendant keeping streams open.
6. Network drop while the server may still be running the task.

**No single timeout covers every case.**

### 21.1. ConnectTimeout limits connection establishment

~~~bash
# Illustrative; do not connect to unauthorized hosts.
ssh -o BatchMode=yes \
    -o StrictHostKeyChecking=yes \
    -o ConnectTimeout=10 \
    -n -T student@example-host '/usr/bin/true'
~~~

<code>ConnectTimeout</code> affects connection setup phases per OpenSSH, yet does not set an **overall deadline** for an already-started active remote command.

### 21.2. ServerAliveInterval is not a command completion deadline

OpenSSH supports <code>ServerAliveInterval</code> and <code>ServerAliveCountMax</code> to detect an unresponsive connection/server at the SSH layer. If a remote task loops indefinitely while the server still answers keepalives, the connection can remain alive.

**Do not call keepalive a job timeout.** To bound a runaway business task, enforce an operation deadline or overall timeout in the job orchestrator; where needed, enforce remote-side resource limits/timeouts per policy.

### 21.3. Overall timeout on GNU/Linux

~~~bash
# Illustrative overall deadline, only when GNU timeout is available:
# timeout 60s ssh -o BatchMode=yes -T -n \
#   student@example-host '/usr/bin/id -un'
~~~

With GNU coreutils <code>timeout</code>, timing out produces an exit code per its contract (commonly 124 by default), **not necessarily the remote application's exit code**. macOS, BSD, and Windows do not inherently share the same utility/behavior.

If a local timeout kills the SSH client, the **remote process is not guaranteed to be canceled completely**, especially if it detached its session, spawned descendants, or handles signals differently across PTY/no-PTY. Critical workflows require remote-side cancellation, job IDs, and reconciliation when side effects exist.

### 21.4. Connection retries must account for uncertain remote outcomes

If SSH disconnects right after the remote command submits a transaction or updates a resource, the client might not know whether the command committed. Blind retries can execute the operation **twice**.

Proper design for tasks with side effects includes job IDs/idempotency keys, remote state verification, classification of retryable errors, bounded backoff, and an overall job deadline.

## 22. Multiple servers: SSH is a dependency, not a harmless loop

A script running a remote command across a host list can encounter:

- An unreachable host or one requiring new host key verification.
- A host missing the executable or authorized user account.
- A host running slowly or returning huge output.
- Two hosts concurrently updating shared storage/resources.
- A host that committed data before the client lost connection while fetching status.

### 22.1. Sequential Bash loop with per-host status

~~~bash
#!/usr/bin/env bash

# Input must be validated/allowlisted first; authorized hosts only.
failed=0

while IFS= read -r host || [[ -n $host ]]; do
    [[ -n $host ]] || continue

    if ssh -n -T \
        -o BatchMode=yes \
        -o StrictHostKeyChecking=yes \
        -o ConnectTimeout=10 \
        "$host" '/usr/bin/true'
    then
        printf 'Remote command succeeded\n'
    else
        rc=$?
        printf 'Remote command failed: %s\n' "$rc" >&2
        failed=1
    fi
done < hosts.txt

exit "$failed"
~~~

This is a **logic template**, not a complete fleet-management tool. It lacks hostname validation, error classification, an overall timeout, per-host correlation IDs, and CRLF input handling. Use only with trusted/authorized host lists.

### 22.2. Why does -n matter in this kind of loop?

Bash <code>read</code> pulls data from <code>hosts.txt</code> via stdin. If <code>ssh</code> also reads stdin, it can consume subsequent hosts. With remote commands needing no input, <code>-n</code> detaches SSH from the loop's stdin.

### 22.3. CRLF and hostnames with trailing CR

If <code>hosts.txt</code> was created on Windows with CRLF, <code>read</code> splits on LF while the variable may retain a **trailing CR**. Before calling SSH, check encoding/line format and normalize per contract. Never pass raw unvalidated host strings into network tools.

### 22.4. Parallel execution requires concurrency limits

Spawning hundreds of SSH sessions simultaneously can overload servers, SSH daemon limits, agents, networks, or log collectors. To parallelize, cap concurrency, enforce per-host timeouts, manage output, and define retry/idempotency policies.

Do not fire off <code>ssh "$host" ... &</code> and abandon the PIDs; track <code>wait</code>/job handles and accounting properly. For many machines, an orchestrator with auditing and inventory may be more suitable than a shell loop.

## 23. Remote process lifecycle: closing the terminal may not clean up resources

A remote process has a PID/PPID, process group/session, stdin/stdout/stderr, and resource ownership. When an SSH session ends, **some children may receive HUP/TERM while others may remain alive**, depending on PTY, shell, signal handling, daemonization, and server policy.

### 23.1. Interactive session with a foreground job

When a controlling PTY exists, the user can send Ctrl+C to the foreground process group per terminal semantics, use job control, and trigger HUP when the session closes. This is not the same as the SSH client killing all descendants via a universal rule.

### 23.2. Remote command without a PTY

With no-PTY exec, stdin/stdout/stderr are typically streams over SSH channels. If a remote child keeps stdout/stderr descriptors open after the parent shell exits, the SSH client may **still wait for EOF** or output. If the connection drops, the child may hit write errors or be handled per server/shell policy.

Avoid absolute claims like "a remote command without PTY always dies on SSH disconnect" or "<code>nohup</code> guarantees a job survives". <code>nohup</code>, <code>setsid</code>, and shell job control only address **part** of signals/lifecycle, without providing job management, idempotency, or auditing.

### 23.3. Long-running tasks should use a job manager

Options depending on infrastructure:

- Authorized systemd service/scope/timer.
- Cluster batch scheduler.
- Queue worker with job ID/state.
- Container orchestrator with deadlines/cancellation.
- Remote application providing a submit/status/cancel API.

Workflows should send an **explicit submit request**, receive a job ID, monitor status, and support cancellation/reconciliation. An SSH line returning success at "start" does not mean the job completed.

### 23.4. Do not clean up processes by name alone

Two users may both run <code>python</code> or <code>worker</code>. Using <code>pkill -f name</code> remotely can terminate someone else's process. For cleanup, use IDs/handles/ownership and authorization policy; never run broad kill commands to "clean up SSH".
## 24. Windows, PowerShell, and CMD: both local and remote shells matter

An OpenSSH client is available across many Windows environments, including Windows native <code>ssh.exe</code>, WSL, or Git Bash depending on installation. However, the **shell calling SSH** may be PowerShell or CMD; quoting and variable expansion syntax are not Bash.

### 24.1. PowerShell calling SSH as a native executable

~~~powershell
# Illustrative with an authorized host and available ssh.exe.
$sshArgs = @(
    '-T'
    '-n'
    '-o'
    'BatchMode=yes'
    '-o'
    'StrictHostKeyChecking=yes'
    'student@example-host'
    'id -un'
)

& ssh.exe @sshArgs
$rc = $LASTEXITCODE
Write-Output "SSH exit code: $rc"
~~~

Using an argument array/splatting helps local PowerShell pass intended items to the native executable and avoids line-continuation bugs. Still, the **remote command string** <code>'id -un'</code> is interpreted by the SSH server/remote shell.

<code>$LASTEXITCODE</code> is usually the **numeric exit code of the relevant most recent native executable**; capture it right after <code>ssh.exe</code>. <code>$?</code> is a PowerShell Boolean indicating statement/pipeline success, not the same data type.

### 24.2. Windows PowerShell 5.1 and PowerShell 7+ differ in native-argv behavior

Quoting/argument passing to native executables differs across PowerShell versions, especially Windows PowerShell 5.1 versus PowerShell 7+. Remote commands containing quotes, backslashes, spaces, or non-ASCII characters must be tested on the **exact local PowerShell version and remote shell**.

Avoid building commands from arbitrary input via string concatenation expecting every parser layer to preserve argument boundaries. In complex integrations, use a fixed remote script plus structured data/file transfer or an API client with code/data separation.

### 24.3. Remote Windows may use PowerShell or CMD

A Windows OpenSSH server can be configured with PowerShell, CMD, or another default shell. In that case, quotes, path separators, <code>$HOME</code>, <code>%USERPROFILE%</code>, and expansions **do not match POSIX sh**.

For example:

~~~bash
ssh student@example-host 'printf "%s\n" "$HOME"'
~~~

only behaves as described earlier if the remote shell **supports POSIX syntax**. If the remote shell is PowerShell, different syntax and escaping through the local shell are needed. Never guess the remote shell merely because SSH authentication succeeded.

### 24.4. PowerShell native pipelines are not Bash pipefail

In PowerShell, cmdlet errors, error records, and native tool exit statuses follow separate logic. If invoking SSH and parsing output, check <code>$LASTEXITCODE</code> and handle failures explicitly; do not copy Bash's <code>set -o pipefail</code> expecting a PowerShell equivalent.

### 24.5. CMD adds another parsing layer

In CMD, <code>%VAR%</code>, caret <code>^</code>, delayed expansion <code>!VAR!</code>, <code>&</code>, <code>|</code>, and <code>></code> have their own parser rules:

~~~text
CMD parse -> ssh.exe argv -> SSH exec -> remote shell parse
~~~

A command properly quoted in Bash **is not automatically valid in CMD**. If a remote tool needs complex input, choose a schema-defined file/stdin interface and a managed remote executable instead of assembling multi-layered command strings.

## 25. Diagnosing SSH: separating network, authentication, and remote application

A single line "SSH failed" is never enough to decide what to fix.

| Symptom | Layer to inspect | Diagnostic step |
| --- | --- | --- |
| Hostname fails to resolve | DNS/alias config | Verify target name from an authorized source |
| Connection refused | TCP/network/sshd | Check port, service, firewall per permissions |
| Connection timed out | Network/route | ConnectTimeout and network state |
| Host key mismatch | Server identity/trust | Verify fingerprint/rotation independently |
| Permission denied (publickey) | User authentication | Account, keys, certs, agent, authorization |
| Client prompts for password in CI | Non-unattended auth flow | BatchMode and valid machine identity |
| SSH logs in yet command fails | Remote shell/exec restrictions | ForceCommand, command policy, PATH |
| Command not found | Remote PATH/tool installation | Lookup in remote exec context |
| Startup prints unexpected text | Remote profile/hooks | Noninteractive startup/rc files |
| Remote command hangs | stdin, TTY, sudo, pager, child | -n/-T/-t and deadlines |
| SSH returns 255 | Transport or remote exit 255 | Combine logs and remote app status |
| JSON contains colors/CR | PTY/progress output | Disable PTY, structured format |
| File appears locally instead of remotely | `>` handled by local shell | Check redirection layer |
| File appears remotely instead of locally | `>` inside remote string | Check redirection layer |
| Path with spaces splits | Local/remote quoting | Code/data separation |
| HOME is local's | Local expansion before SSH | Distinguish single/double quotes |
| Semicolons/quotes break command | Remote reparsing | Never concatenate input into shell command |
| while read skips hosts | SSH reads loop's stdin | Use -n when remote needs no stdin |
| -n causes remote to receive EOF | SSH blocks stdin | Omit -n if sending data |
| PTY cannot be allocated | -T, server policy, no local TTY | Request PTY only when genuinely needed |
| PTY alters output bytes | Line discipline | -T for structured/binary |
| Session closes yet task remains | Process detach/job lifecycle | Job manager and resource ID |
| Session does not exit | Descendant holds streams open | Process tree/FDs and cleanup |
| Remote sudo fails | sudoers/PAM/prompt | Separate SSH auth from sudo auth |
| SendEnv missing remotely | Server AcceptEnv/startup | Inspect target process |
| Same host works intermittently | Server load/multiplex/limits | Timeouts, logs, and concurrency |
| Retry creates duplicates | Non-idempotent side effects | Job ID/check remote state |

### 25.1. Low-impact diagnostic sequence

1. **Host identity:** is the host key verified via a trusted source?
2. **Transport:** DNS, port, network, connection timeout?
3. **Authentication:** right user, key/certificate/agent?
4. **Request:** shell or exec, PTY or no-PTY?
5. **Remote shell:** version, startup, login/interactive mode?
6. **Remote context:** cwd, PATH, executable, permissions, locale?
7. **Parsing:** what did the local shell expand, what code does the remote shell see?
8. **stdin:** data, EOF, TTY, or waiting pipe?
9. **Streams:** are stdout/stderr being merged together?
10. **Exit status:** SSH connection failure, remote app code, pipeline status?
11. **Lifecycle:** background children, timeouts, cleanup?
12. **Job contract:** if retried/looped, are idempotency, locking, and output schema in place?

Never run privileged commands or read secrets merely to debug. In managed environments, use SSH debug logs at an appropriate level and protect them as internal data.

### 25.2. Read client config before blaming the server

~~~bash
# ssh -G reads effective config; does not execute a remote command.
ssh -G course-remote
~~~

If the config has an unexpected alias/port/proxy/identity, many failures happen before the remote shell starts. Output can reveal host structure/key paths; do not print it to public CI logs.

### 25.3. Debug output can reveal metadata

OpenSSH provides <code>-v</code>, <code>-vv</code>, and <code>-vvv</code> for extra diagnostics. They are helpful when permitted, yet can put hostnames, usernames, identity paths, network topology, and policy details into logs.

Avoid leaving full debug enabled continuously in public CI logs. When sharing incident reports, use sanitized excerpts appropriate for the audience's access level.

## 26. Synthesis scenario: CI needs to run a read-only check over SSH

A team wants a CI runner to perform a read-only check on a managed Linux machine. Their requirements:

- No human entering passwords/confirmations.
- No root usage or expanding sudoers.
- No disabling host-key verification.
- No reliance on interactive PATH/profiles.
- Accurate error codes if the command fails or SSH fails.
- SSH must not read input belonging to another job step.
- No secrets printed to logs.
- Overall deadline and no blind retries if later extended to tasks with side effects.

### 26.1. Architecture choice

~~~mermaid
flowchart TD
    A["CI runner identity and approved host alias"] --> B["SSH client: BatchMode + known_hosts + no PTY"]
    B --> C{"Valid host key and authentication?"}
    C -->|No| D["Fail closed; report SSH failure"]
    C -->|Yes| E["Remote exec: approved absolute command"]
    E --> F{"Remote command exit status?"}
    F -->|Zero| G["Validate output schema/expected content"]
    F -->|Nonzero| H["Record failure; do not escalate privileges"]
    G --> I["Artifact + job report"]
~~~

### 26.2. A Bash pattern separating SSH status and data

~~~bash
#!/usr/bin/env bash

# Execute only when host, SSH keys, and known_hosts are authorized.
remote_host='course-remote'

# Command below must be an administrator-verified executable.
remote_command='/usr/bin/id -un'

if output=$(ssh -n -T \
    -o BatchMode=yes \
    -o StrictHostKeyChecking=yes \
    -o ConnectTimeout=10 \
    "$remote_host" "$remote_command"
); then
    if [[ -z $output ]]; then
        printf 'Remote output unexpectedly empty\n' >&2
        exit 1
    fi

    printf 'Remote check returned one identity value\n'
    # Log only non-sensitive data per job policy.
else
    rc=$?
    printf 'Remote check failed (ssh exit=%s)\n' "$rc" >&2
    exit 1
fi
~~~

**Pattern limitations:** <code>output=$(...)</code> captures stdout as a Bash string (stripping trailing newlines), unsuitable for binary payloads or large data; remote command paths/usernames may differ by OS. In production, validate **output schema**, expected identity, and size limits rather than just checking nonempty. The pattern lacks an overall timeout, so the launcher/CI must enforce a separate job deadline.

### 26.3. Why is BatchMode alone still not enough?

<code>BatchMode=yes</code> handles **SSH client** interaction. If the remote command has prompts, sudo, a pager, or needs stdin, it can still fail/hang. <code>-n</code> feeds EOF to stdin, yet does not stop a remote program from opening a TTY/GUI; <code>-T</code> disables PTY allocation, exposing interactive dependencies instead of accidentally emulating a terminal.

### 26.4. If data transfer is needed later

Do not modify the remote command call by inserting <code>$untrusted_data</code> directly into the command string. Use a schema-defined protocol instead:

~~~text
Local CI: validate input, cap size, encode data
  -> SSH no-PTY channel / trusted file transfer
  -> Remote trusted program: parse input, validate schema
  -> Output/status: explicit machine-readable contract
~~~

When using stdin to send data, omit <code>-n</code> and ensure no other process consumes stdin. When using SFTP/files, verify paths/ownership and avoid overwriting outside job scope.

### 26.5. Acceptance criteria

1. Host-key trust is provisioned from a verified source; connection fails if host identity mismatches.
2. Client user authentication works without prompts per policy.
3. Remote command runs with least-privilege user/permissions; no indiscriminate sudo.
4. Remote executable/version/path are explicit, independent of interactive profiles.
5. SSH uses no-PTY for machine-readable data/output; stdin has an explicit contract.
6. Exit codes when the remote command fails are not masked by logging or pipelines.
7. All results are verified against schema/expected state.
8. Per-connect timeout, overall job deadline, and cancellation workflow are present.
9. Credentials, environment dumps, and sensitive host details are not printed.
10. When jobs retry or overlap, policies prevent duplicate side effects.

**Scenario conclusion:** CI does not need to "pretend to be a human's terminal". It needs **a trusted SSH connection, an authorized identity, a non-interactive remote command with a clear interface, and a complete error/output handling contract**.
## 27. Safe experiments: recognizing SSH behavior without a real server

The following experiments separate **offline local exercises** from **read-only exercises against an authorized test host**. Do not change SSH keys, `known_hosts`, sudoers, shell profiles, or SSH server configs in this lesson.

### 27.1. Experiment A — when does the local shell expand variables?

In local Bash, without SSH:

~~~bash
printf 'Local expansion now: %s\n' "$HOME"
printf 'Literal text to be expanded later: %s\n' '$HOME'
~~~

**Expected:** the first line prints the local shell's <code>HOME</code> value; the second prints the literal characters <code>$HOME</code>. This illustrates why single quotes around a remote command can defer expansion to the remote layer.

### 27.2. Experiment B — simulating one command-string parse pass

~~~bash
# Use only controlled constant code in lab, NEVER unfamiliar input.
command_text='printf "Value seen by this shell: %s\n" "$HOME"'
/bin/sh -c "$command_text"
~~~

**Expected:** a new shell process parses <code>command_text</code>. This simulates **one shell parser layer**, not host-key verification, authentication, networking, PTY, or remote environment. Never use <code>sh -c</code> with untrusted data.

### 27.3. Experiment C — local redirection and input/output files

~~~bash
# In a writable exercise directory:
printf 'sample\n' > local-demo.txt
wc -c < local-demo.txt
~~~

**Expected:** the local shell opens the file for redirection, and <code>wc</code> only receives a stream. Over SSH, whether <code>&lt;</code> or <code>></code> sits outside or inside the remote command quotes decides **which machine** opens the file.

Do not test on files with important data since <code>></code> can overwrite.

### 27.4. Experiment D — a stdin producer/consumer without a terminal

~~~bash
printf 'sample\n' | wc -c
~~~

**Expected:** usually counts 7 bytes in ASCII/UTF-8, comprising the 6 characters of <code>sample</code> plus one LF byte. With no-PTY remote SSH, the data path follows a similar model; if a PTY is allocated, terminal transformations can change the bytes.

### 27.5. Experiment E — shared loop stdin

In Bash, if you have a **dummy fixture file** with two lines of hostnames, stdin consumption can be tested without SSH:

~~~bash
# Use only non-sensitive fixtures you created.
# while IFS= read -r item; do
#     cat >/dev/null
# done < hosts-fixture.txt
~~~

**Question:** why might the loop fail to read all lines?

**Answer:** <code>cat</code> reads further from the loop's stdin, just like an SSH client without <code>-n</code>. When a remote command needs no input, use <code>-n</code>; when sending a stream, design the input source explicitly.

### 27.6. Experiment F — independent stdout/stderr

~~~bash
(
    printf 'DATA\n'
    printf 'DIAGNOSTIC\n' >&2
) > /dev/null
~~~

**Expected:** stdout is discarded, while stderr still prints on the terminal. When using non-PTY <code>ssh -T</code>, results and diagnostics stay similarly separate; with a PTY, stream behavior can change.

### 27.7. Experiment G — true exit code after a command

~~~bash
(
    exit 7
)
rc=$?
printf 'Status=%s\n' "$rc"
~~~

**Expected:** <code>rc=7</code>. Placing <code>printf</code> before reading <code>$?</code> yields <code>printf</code>'s status instead. When running SSH, this remains an essential rule to avoid hiding remote errors.

### 27.8. Experiment H — read-only SSH client version

If the machine has an OpenSSH client and you are allowed to inspect configuration info:

~~~bash
ssh -V
~~~

**Expected:** the client prints its version/implementation, possibly to stderr depending on version. This command **does not connect** to a server or modify files. Do not treat the client version as proof that the remote server supports every feature.

### 27.9. Experiment I — host alias config without connecting

With an organization-provided alias:

~~~bash
# Does not open a session; may print config metadata so avoid public logs.
ssh -G course-remote
~~~

**Question:** from the effective output, which username, port, proxy, and identity does the client plan to use? What does <code>-G</code> behavior mean if the alias points to an unauthorized host?

**Answer:** <code>-G</code> typically prints config and exits without connecting. However, being able to view config does not mean you are authorized to open an SSH session to that host.

### 27.10. Experiment J — distinguishing -t, -T, -n, and -N

Fill in the blanks:

| Goal | Appropriate flag |
| --- | --- |
| Run command returning JSON without needing a terminal | <code>___</code> |
| Remote command needing no stdin, avoiding consuming hosts file | <code>___</code> |
| Run command needing a terminal interface, permitted by policy | <code>___</code> |
| Establish a connection executing no remote command for authorized forwarding | <code>___</code> |

**Answer:** <code>-T</code>, <code>-n</code>, <code>-t</code>, <code>-N</code>. Do not confuse <code>-N</code> with <code>-n</code> because case completely changes the function.

### 27.11. Experiment K — remote command exit code (authorized test host only)

~~~bash
# Do not run without a valid test account/host.
# ssh -n -T -o BatchMode=yes student@example-host 'exit 7'
# rc=$?
# printf 'Remote status: %s\n' "$rc"
~~~

**Expected:** if SSH authentication/transport succeeds and the remote shell understands <code>exit</code>, the client usually returns 7. If SSH fails before running the command, the status may be a client error code (such as 255), not a remote app code.

### 27.12. Experiment L — remote command with supplied stdin (test host only)

~~~bash
# Do not use -n because the command needs local data.
# printf 'row\n' | ssh -T student@example-host 'wc -c'
~~~

**Expected:** with a suitable remote <code>wc</code>, counts the bytes received. For ASCII string <code>row\n</code>, typically 4 bytes. Do not allocate a PTY when bytes must be preserved.

### 27.13. Experiment M — command mode vs. shell mode (test host only)

Compare:

~~~bash
# Interactive shell pattern:
# ssh student@example-host

# Read-only exec pattern:
# ssh -n -T student@example-host 'pwd -P'
~~~

**Question:** where do you expect a prompt; which uses the remote cwd/path; which might read different profiles?

**Answer:** the interactive shell usually gives a prompt, command mode runs one command; both use remote cwd per server session setup, never local cwd. Startup/profiles depend on shell mode/account config; do not assume identical environments.

### 27.14. Experiment N — safety when a host key changes

**Scenario:** a runner receives <code>REMOTE HOST IDENTIFICATION HAS CHANGED</code> or an equivalent warning.

**Expected answer:** stop the job, do not delete `known_hosts` or disable checking, and verify via a trusted channel whether it is a planned host-key rotation or a network/security incident. Only after confirming the genuine host identity should the trust record be updated per procedure.

### 27.15. Experiment O — simulating uncertain retries

**Scenario:** a remote script creates a resource and then the connection drops before SSH receives the exit status. Is retrying immediately safe?

**Answer:** there is no guarantee. The remote side effect may already have completed; inspect the job ID/resource state or use an idempotency key rather than retrying blindly.

### 27.16. Experiment P — reading logs without exposing secrets

**Question:** how do you check whether a remote command receives an `APP_MODE` variable without printing the entire environment?

**Answer:** use a command checking the **specific name and set/unset status**, rather than dumping all env. If the value is needed, control viewing access and sanitize; tokens or secret values must not appear in logs. Exporting a variable locally does not prove the remote side receives it.

## 28. Twenty self-check questions with answers

### Question 1. Are ssh user@host and ssh user@host 'command' the same?

**Answer:** no. The first usually requests a shell session usable interactively, while the second requests executing a command and typically allocates no PTY by default. Both must obey authentication, authorization, and server policy.

### Question 2. Does a remote command without a PTY mean there is no remote shell parser?

**Answer:** no. In common OpenSSH setups, the remote command string is usually run through the user's shell via <code>-c</code>; expansion, quoting, and executable lookup still occur.

### Question 3. Does having a PTY guarantee the shell is interactive?

**Answer:** no. A PTY is a terminal device, whereas interactive is a shell mode. A command can run with a PTY while still being noninteractive.

### Question 4. When should ssh -T be used?

**Answer:** when no terminal is needed, especially for structured output, scripts/data streams, and jobs requiring stable logs. Still consider the remote program's needs and server policy.

### Question 5. How do ssh -n and ssh -N differ?

**Answer:** <code>-n</code> prevents reading local stdin (null input); <code>-N</code> executes no remote command, used for workflows such as authorized forwarding.

### Question 6. Why can ssh inside a while read loop skip hosts?

**Answer:** the SSH client can read the loop's stdin. Use <code>-n</code> when the remote command needs no stdin; if a data stream is needed, design a separate descriptor/input.

### Question 7. Does ssh -t fix every sudo prompt error in CI?

**Answer:** no. A PTY grants neither sudo permissions nor credentials. A non-interactive job can still hang waiting for authentication; you need authorized policy/service identity and appropriate <code>sudo -n</code> handling.

### Question 8. Why does remote exec PATH differ from an interactive session?

**Answer:** login/interactive startup, rc/profiles, PAM, account shells, server configs, and toolchain setup can differ. Do not rely on interactive profiles; inspect actual remote exec and specify executables/configs explicitly.

### Question 9. Does exporting a variable locally create it remotely?

**Answer:** no. OpenSSH can use `SendEnv`/`SetEnv` on the client and `AcceptEnv` on the server, yet both must be configured/permitted. The entire environment is not copied automatically.

### Question 10. Do local single quotes around a remote command prevent all shell injection?

**Answer:** no. They prevent local expansion of the quoted text, yet the remote command is still parsed by the remote shell. Never put untrusted data into a command string.

### Question 11. Does ssh host command "$arg" preserve a single intact argument remotely?

**Answer:** not by default. In OpenSSH, arguments can be concatenated into a remote command string; the remote shell splits again. Use remote programs/APIs with clear data interfaces and avoid concatenating untrusted input into command strings.

### Question 12. Where does a redirection outside remote quotes create its file?

**Answer:** in the local shell. A redirection inside the remote command string is executed by the remote shell and creates the file remotely (per remote cwd, permissions, and policy).

### Question 13. Why is a stream over SSH -T usually better for transferring binary data?

**Answer:** there is no terminal line discipline performing UI-oriented transformations. Even so, producers/consumers can still transform bytes; use checksums/hashes if byte identity matters.

### Question 14. Does SSH exit code 255 always mean a network failure?

**Answer:** no. OpenSSH uses 255 for many client/transport/authentication errors, yet a remote app can also return 255. Inspect logs and remote state to classify.

### Question 15. Does BatchMode=yes automatically handle an untrusted host key?

**Answer:** no. Host keys/certificates must be provisioned and verified. With `StrictHostKeyChecking=yes`, unknown/mismatched keys must fail rather than being auto-accepted.

### Question 16. Is ssh-keyscan enough to confirm the genuine host key?

**Answer:** no. It collects whatever key is advertised on the network; without verifying the fingerprint against an independent source, you risk trusting the wrong host.

### Question 17. Does ssh -i keyfile guarantee the remote side accepts the key?

**Answer:** no. The remote server has its own authorized-keys/cert policy, user account, key validity, permissions, and restrictions. Authentication succeeds only when all relevant conditions are met.

### Question 18. If a local timeout kills ssh, is the remote task guaranteed to be canceled?

**Answer:** no. Remote children may remain alive or have already committed side effects. Remote cancellation/job management and reconciliation are needed for critical work.

### Question 19. Do remote exec calls over the same ControlMaster share environment like an interactive shell?

**Answer:** no. Multiplexing reuses the SSH connection; it does not merge independent remote exec processes into one shell sharing variables/cwd from a prior command.

### Question 20. If a remote command prints "Started" and SSH returns 0, has the background job finished?

**Answer:** no. It may only confirm launch. A job ID, completion status, and output verification are required separately.
## 29. SSH execution choice matrix by goal

| Goal | Usually appropriate approach | Risks to avoid |
| --- | --- | --- |
| Enter a remote shell for manual work | <code>ssh user@host</code> when authorized | Mistaking an interactive shell for elevated privilege |
| Run a read-only command in automation | <code>ssh -n -T</code> with verified remote executable | Waiting on stdin or unnecessary PTY |
| Tool genuinely needs a terminal | <code>ssh -t</code> if server policy permits | Forcing a PTY on raw data/JSON |
| Structured stdout/CSV/JSON | No PTY, explicit output schema | Progress bars, ANSI, stderr mixed into data |
| Remote command needs file from local stdin | <code>ssh -T host 'tool'</code> with matching pipe/redirection | Using <code>-n</code> causing remote to see EOF |
| Remote command needs no stdin in a loop | <code>-n</code>/<code>StdinNull</code> | SSH consuming the hosts list |
| Send fixed shell script over stdin | <code>ssh -T host 'sh -s'</code> with reviewed code | Concatenating arbitrary input into script source |
| Transfer files with byte-level contract | SFTP/SCP or SSH no-PTY stream + hash verification | Using PTY or accidental text normalization |
| Remote command has complex paths/arguments | Remote script/API with explicit data format | Joining untrusted input into a command string |
| CI with no human to type passwords | Provisioned machine identity + <code>BatchMode=yes</code> | Bypassing MFA, storing raw keys in repo |
| CI must verify server identity | Trusted known_hosts/host cert + strict checking | Auto-accepting unverified host keys |
| Command needs different remote privilege | Minimal authorized sudo/service identity rule | Forcing PTY or granting blanket permissions |
| Slow remote command | Per-connect timeout + overall deadline | Confusing ServerAliveInterval with job timeout |
| Long-running remote background task | Job manager/submit-status-cancel API | Using <code>&</code> alone and assuming completion |
| Run sequentially across many hosts | Trusted inventory, <code>-n</code>, per-host status | Running with unvalidated host strings |
| Run in parallel across many hosts | Bounded concurrency and auditing | Unbounded spawning, losing per-host status |
| Connect via approved bastion | <code>ProxyJump</code> per policy | Enabling arbitrary forwarding |
| Need SSH agent | Policy-compliant, least-privilege agent | Enabling <code>-A</code> by default to untrusted hosts |
| Invoke from PowerShell/Windows | Explicit native argv, capture <code>$LASTEXITCODE</code> | Copying Bash quote rules straight to CMD |
| Host key mismatch | Stop and verify rotation/incident | Wiping known_hosts or disabling checks |
| SSH returns 255 | Investigate both SSH and remote app | Calling every 255 a network timeout |
| Connects yet tool not found | Inspect remote exec PATH/profile | Relying on an interactive session's login shell |
| Local output file does not appear | Check which side redirection belongs to | Confusing remote path with local path |
| Retry after disconnect | Verify remote state/idempotency | Creating duplicate side effects |

### 29.1. Quick decision tree

~~~mermaid
flowchart TD
    A["What is the SSH goal?"] --> B{"Need to type commands manually?"}
    B -->|Yes| C["Shell session, consider PTY and authorization"]
    B -->|No| D{"Need input from local?"}
    D -->|No| E["Exec + -n + -T, BatchMode, and host trust"]
    D -->|Yes| F["Exec + -T, attach stdin/file with schema"]
    E --> G{"Does remote task finish quickly?"}
    F --> G
    G -->|Yes| H["Capture exit status + validate stdout"]
    G -->|No| I["Deadline, job ID, cancel/status, and reconciliation"]
    C --> J["Manage interactive session lifecycle"]
    H --> K["Clean logs, no leaked secrets, and cleanup"]
    I --> K
~~~

The decision tree helps select an interface, not replace server authorization policies. Whenever host identity, user identity, or remote command is not authorized, **do not connect or run commands** just to test until those conditions are confirmed.

## 30. Pre-automation SSH checklist

### 30.1. Host and permissions

- **Target is an authorized host**, identified by a trusted hostname/alias.
- **Host public key/certificate is independently verified** and provisioned.
- **Never disable StrictHostKeyChecking** to silence unknown/mismatched host errors.
- **User account has exact least privilege** for the command.
- **Keys/certificates are protected**, with no private keys committed or credentials printed in logs.
- **BatchMode aligns** with the provisioned authentication flow.
- **Do not enable agent forwarding by default**; evaluate the remote trust boundary.
- **If going through a bastion**, verify policy and host trust at every required hop.

### 30.2. Remote request and shell

- **Know whether you need a shell session or an exec request.**
- **Know the remote default shell**, never assuming Bash on Windows or other Unix variants.
- **Distinguish PTY from interactive shell**; never equate the two.
- **Use -T when data streams are needed without a terminal.**
- **Use -t/-tt only if the tool genuinely requires a terminal and policy allows it.**
- **Do not treat PTY as a way around sudo/authentication prompts.**
- **Do not assume login/non-login shells share PATH/profiles.**
- **Never place untrusted data inside a remote command string.**
- **Remember SSH command arguments can be re-parsed by the remote shell.**

### 30.3. Stdin/stdout/stderr and paths

- **Determine whether the remote command needs stdin** before enabling <code>-n</code>.
- **In while read loops, stop SSH from consuming the loop's stdin** when remote needs no input.
- **Avoid a PTY for binary or structured output** if bytes must stay intact.
- **Keep stdout schema-compliant** and stderr for diagnostics when required by the interface.
- **Do not parse progress text or ANSI output** as a stable data protocol.
- **Distinguish local >, <, | from those inside remote quotes.**
- **Remember local and remote cwd/paths are separate contexts.**
- **For important artifacts, verify path, size, schema, and hash** in the right location.
- **Never rely on a config/variable that exists only on your laptop.**

### 30.4. Environment and privileges

- **Inspect PATH, HOME, and executable version in the remote exec context.**
- **Do not assume SendEnv/AcceptEnv forwards all variables.**
- **Do not pass secrets via unmanaged env/logs/argv.**
- **Do not treat USER/HOME strings as OS authorization.**
- **Separate SSH authentication from remote sudo policy.**
- **If sudo is used, rely on an authorized minimal rule**, never self-escalating or broadening scope.
- **Do not use bash -lc just to paper over PATH errors**, as login startup has side effects.

### 30.5. Reliability and lifecycle

- **Set ConnectTimeout** for the connection step.
- **Enforce an overall deadline** for the remote operation, not just keepalive.
- **Capture SSH exit status properly** and classify 255 carefully.
- **Do not let logging or local pipelines mask remote errors.**
- **Do not treat SSH returning 0 on background job launch as completion.**
- **Use job ID/cancel/status for long-running remote tasks.**
- **Make retries bounded and idempotent**, avoiding duplicates when status is uncertain.
- **Manage concurrency when targeting multiple hosts.**
- **Clean up resources by ownership**, never killing by generic process name.
- **Reconcile when a local timeout fires yet remote side effects may still exist.**

### 30.6. Verification before CI rollout

- **Test both shell session and command mode** on an authorized test host.
- **Test no-PTY, stdin EOF, and populated stdin** per contract.
- **Test differing PATH/cwd**, login/non-login shells, and tool-not-found cases.
- **Test unknown/mismatched host keys using a safe test model**, without disabling trust.
- **Test missing credentials in BatchMode**; the job must fail without prompting.
- **Test nonzero remote exit codes** and pipeline status masking.
- **Test clean JSON/data stdout**, separate stderr, and zero leaked secrets.
- **Test timeout/connection loss**, verifying job status and resource ownership.
- **Test arguments with whitespace/quasi-metacharacters** through the safely designed input protocol.
- **Test on the exact client shell/version and remote OS/version.**
- **Document success criteria and rollback** before running at scale.

### 30.7. Six final questions

1. **Who are you connecting to?** Are the host key and user identity verified/authorized?
2. **What are you requesting?** Interactive shell, remote exec, file transfer, or a long-running job?
3. **Which shell parses?** Are variables, quotes, paths, and redirections interpreted locally or remotely?
4. **Where does data go?** Is stdin blocked, are stdout/stderr clean, and which machine is the file written on?
5. **What happens on failure?** Are timeouts, exit codes, logs, retry policies, and SSH/remote app error separation in place?
6. **How do you know it finished?** Has the remote process completed, been verified via artifacts, and had resources cleaned up by the proper owner?

---

**Takeaway:** <code>ssh user@host</code> usually opens a **shell session** for interactive work; <code>ssh user@host 'command'</code> requests **executing a command** with potentially different shell/startup/environment behavior and usually **no PTY**. <code>-t</code> requests a terminal, <code>-T</code> disables terminal allocation, <code>-n</code> stops reading local stdin, and <code>-N</code> runs no remote command. Local and remote shells can **parse the same command across multiple layers**, so local quoting does not automatically make input safe remotely. SSH does not copy the whole environment by default, and remote sudo enforces its own policy. Automation needs **verified host-key trust, promptless authentication, explicit command paths and data, checked stdout/stderr/exit status, timeouts/cancellation, and idempotency for side effects**. Working inside an interactive SSH terminal does not prove the same logic works in non-interactive SSH exec; test the **exact request, exact user, exact shell, exact streams, and exact lifecycle**.
