# Interaction Limits in Automated Scripts

> **Chapter:** Terminal Interaction
>
> **Module:** `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` — Mastering the command-line environment via the shell, paths, quoting, environment variables, I/O streams, pipelines, and exit codes. Practicing script authoring, process control, PATH configuration, and distinguishing Bash from PowerShell for safe, testable automation.

A script runs fine when you type commands in your terminal, yet hangs inside CI/CD, cron, systemd, or Windows Task Scheduler. The culprit might simply be a `read`, `Read-Host`, an overwrite confirmation prompt, a `sudo` password prompt, an initial SSH host-key prompt, or a tool opening an editor. With nobody sitting at a keyboard, an interactive prompt can **wait forever**, receive EOF immediately, fail outright, or corrupt data streams depending on the program and environment.

For reliable automation, we must distinguish **non-interactive scripts** from **TTY-less scripts**, separate data-bearing `stdin` from a human-driven terminal, and turn every operational decision into **parameters, configuration, or inputs with an explicit contract**. Good automation never "pretends a human pressed Yes" to every question; it validates inputs, **fails safely** when data is missing, and exits with an appropriate code.

This lesson focuses on POSIX `sh`, Bash, and headless pipeline/CI execution while comparing PowerShell, CMD, SSH, and tools requiring privileges or credentials. Practice examples by default print or read simulated data only, without installing software, sending passwords, overwriting critical files, or killing out-of-scope processes.

## 1. Learning objectives

After this lesson, you will be able to:

1. Distinguish **interactive shells**, **non-interactive shells**, **TTYs/controlling terminals**, and standard channels `stdin`, `stdout`, `stderr`.
2. Explain why a script can still hang even after redirecting stdin or running in CI.
3. Use `[ -t 0 ]`, `[ -t 1 ]`, and `[ -t 2 ]` to test whether descriptors are attached to terminals.
4. Use `$-` in Bash to detect an interactive shell without misinterpreting `TERM` or `CI` variables.
5. Build CLIs that accept **required arguments** and fail clearly when missing instead of prompting in automation.
6. Design a `--from-stdin` mode that reads stream data only when the caller explicitly requests it.
7. Handle EOF, blank lines, missing final newlines, timeouts, and prompting commands without hanging forever.
8. Understand the limits of `read -t`, `timeout`, `yes`, here-documents, and pseudo-terminals.
9. Use `sudo -n`, SSH `BatchMode=yes`, and proper credential policies.
10. Distinguish errors caused by missing TTYs, missing permissions, missing secrets, missing files, and business logic failures.
11. Write POSIX `sh` scripts that behave predictably across cron, CI, and terminals.
12. Use `pwsh -NoProfile -NonInteractive -File ...`, `param(...)`, `Read-Host`, and `try/catch` appropriately.
13. Understand why CMD's `set /p` and `choice` are unsuitable defaults for scheduled batch jobs.
14. Test across interactive TTYs, data pipelines, empty stdin, TTY-less runs, and invalid inputs.
15. Apply the principles of **failing fast, never bypassing security, and never auto-confirming dangerous actions**.

## 2. "Non-interactive" has multiple meanings

Consider four scenarios:

| Scenario | Human typing at keyboard? | Can `stdin` carry data? | Is there a TTY? |
| --- | --- | --- | --- |
| Typing commands in a normal terminal | Usually yes. | Yes, from terminal or redirection. | Usually yes. |
| `printf 'abc\n' \| ./tool` | No human typing needed. | **Yes**, via pipe. | `stdin` is usually **not** a TTY. |
| Headless cron / CI | Usually no human watching prompts. | May be a file, pipe, or EOF. | Usually no controlling TTY. |
| SSH running a command with a pseudo-TTY | Possibly no human interacting. | Depends on invocation. | Can have a TTY despite running automatically. |

The table makes two facts clear: **no TTY does not mean no input**, and **having a TTY does not prove a human is ready to answer**.

### Questions every CLI design must answer

- Is this command **ever** allowed to prompt a human?
- If allowed, under what exact conditions and over which channel?
- If input is missing, should it use a default or return an error?
- Who supplies credentials: a human, a secret store, or an authenticated agent?
- What is the maximum wait timeout?
- Are any actions risky enough that **a single generic flag must never auto-approve them**?

Never collapse all scenarios into "if no terminal is attached, assume Yes".

## 3. The three-stream model

A process normally has three standard file descriptors:

- **FD 0 — stdin:** input data, arriving from a terminal, pipe, file, or `/dev/null`.
- **FD 1 — stdout:** output results, going to a terminal, pipe, or artifact file.
- **FD 2 — stderr:** diagnostics and error messages, going to a terminal or CI log.

```mermaid
flowchart LR
    A["Input source\nTTY / pipe / file / EOF"] -->|"FD 0"| P["Script / program"]
    P -->|"FD 1"| O["stdout data\nCLI / pipe / artifact"]
    P -->|"FD 2"| E["stderr diagnostics\nLogs / CI"]
    T["Controlling terminal\nmay not exist"] -.-> P
```

**Remember:** redirecting stdin alters only one channel; it does not necessarily remove the **controlling terminal**. A program can still attempt to open `/dev/tty` to prompt a human even when FD 0 points to a file.

Thus, "I redirected stdin" and "the program is guaranteed to run non-interactively" are two separate claims.

## 4. Detecting terminals with `[ -t FD ]`

In POSIX `sh`:

```sh
if [ -t 0 ]; then
    printf 'stdin is a terminal\n'
else
    printf 'stdin is not a terminal\n'
fi

if [ -t 1 ]; then
    printf 'stdout is a terminal\n'
else
    printf 'stdout is not a terminal\n'
fi

if [ -t 2 ]; then
    printf 'stderr is a terminal\n' >&2
else
    printf 'stderr is not a terminal\n' >&2
fi
```

The `-t` operator checks whether a file descriptor is attached to a terminal at runtime.

### Why inspect each descriptor separately?

When running:

```sh
./tool.sh > report.txt
```

stdin may still be a terminal while stdout is not. When running:

```sh
printf 'data\n' | ./tool.sh
```

stdin is a pipe while stdout may still be a terminal. When CI captures both stdout and stderr, **all three** may be non-terminals.

One `[ -t 0 ]` check cannot replace checking all three. Nor should you emit ANSI spinners just because stdin is a terminal; check the **target stdout/stderr** and actual terminal capabilities.

## 5. Interactive shell and TTY are two distinct properties

In Bash, the character `i` inside `$-` indicates **an interactive Bash session**:

```bash
case $- in
    *i*)
        printf 'Interactive Bash\n'
        ;;
    *)
        printf 'Non-interactive Bash\n'
        ;;
esac
```

Inside a script executed via:

```sh
bash ./task.sh
```

the Bash instance running the script is normally **non-interactive**, even when launched from a TTY terminal. Hence, `[ -t 0 ]` can be true while `$-` **does not contain `i`**.

### Three commonly confused checks

| Check | What it actually tells you | What it does not prove |
| --- | --- | --- |
| `[ -t 0 ]` | FD 0 is a terminal. | A human is present and willing to answer. |
| `case $- in *i*) ...` (Bash) | The Bash shell is interactive. | Child programs have suitable input. |
| `[ -n "${CI:-}" ]` | A non-empty `CI` variable exists in env. | All CI systems set it, or the shell lacks a TTY. |

**Never use `CI=true` as a security boundary.** It is merely a convention across many platforms that can be absent, formatted differently, or set arbitrarily by callers.

## 6. The controlling terminal is not stdin

On Unix-like systems, `/dev/tty` refers to the process's **controlling terminal**, if one exists.

A tool might do:

```sh
printf 'Continue? ' > /dev/tty
IFS= read -r answer < /dev/tty
```

This is a conceptual illustration and **must not be used as an automatic fallback in cron/CI**.

Without a controlling TTY, opening `/dev/tty` fails. With one, a program can still prompt even when stdin is redirected from a pipe—explaining why feeding `stdin` does not stop every command from demanding interaction.

### Safe design

- Protocol data: read from **FD 0** or explicitly specified files.
- Human questions: prompt only when the caller **explicitly enabled interactive mode** and terminal conditions hold.
- Headless: never silently open `/dev/tty` to evade a non-interactive contract.
- If a TTY is strictly required, fail with a clear error message and exit code; never hang.

## 7. `TERM` and colors do not create a terminal

`TERM` describes terminal type and display capabilities:

```sh
printf 'TERM=%s\n' "${TERM:-<unset>}"
```

Having `TERM=xterm-256color` **does not** mean FD 0/1/2 are attached to a TTY. Environment variables can be inherited or preconfigured inside containers.

Likewise, `COLUMNS`, `LINES`, locale, or ANSI color support do not prove keyboard interactivity. Decide whether to prompt using an **explicit CLI contract** and descriptor checks.

When generating machine-readable output, disable progress animations and escape codes. You can honor `NO_COLOR` or `--no-color` **when supported by the specific tool**, without assuming every program observes those conventions.

## 8. Why do prompts hang automation?

Suppose a script contains:

```sh
printf 'Enter project name: ' >&2
IFS= read -r project
```

In an interactive terminal, the user types a name. In cron or CI:

1. FD 0 may be `/dev/null`, causing `read` to hit EOF immediately.
2. FD 0 may be an open pipe with no incoming data, causing `read` to **block**.
3. A subprocess may try opening `/dev/tty` without a suitable terminal.
4. A tool may launch a browser, editor, or GUI dialog.
5. The script ignores `read`'s nonzero exit code, leaving the variable empty and executing wrong logic.

**Not every prompt hangs**; some fail immediately on EOF or missing TTY. Reliable automation must handle **both hangs and immediate failures**.

## 9. Principle: explicit inputs, explicit errors when missing

An automated tool should expose clear interfaces like:

```text
tool --project PROJECT_PATH --mode verify
tool --config CONFIG_FILE
tool --from-stdin
```

Input precedence and policies should be documented clearly:

1. **CLI arguments** passed explicitly by the caller.
2. **Configuration files** from controlled paths.
3. **Environment variables** for non-secret settings, or policy-injected secrets.
4. **stdin** only when the tool is designed for streams or explicitly told to read it.
5. **Prompts** only when interactive mode is explicitly enabled on a suitable terminal.

If a **required** parameter is missing, exit with an error code such as `2` and print guidance to stderr:

```sh
printf 'Missing required --project argument\n' >&2
exit 2
```

Never silently fall back to "using the current directory as the project" if that risks mutating the wrong folder.

## 10. `read` in POSIX shells: checking EOF and empty data

Pattern for reading a text line:

```sh
if IFS= read -r value; then
    printf 'Got a line: <%s>\n' "$value"
else
    printf 'No complete line was read\n' >&2
fi
```

- `IFS=` avoids trimming leading/trailing whitespace.
- `-r` keeps backslashes literal.
- `read` succeeds when reading a complete delimited line; at EOF before the delimiter, it can return nonzero.
- Never assume `read` always succeeds when running under CI.

### Final line missing a newline

If the caller sends data without a trailing newline:

```sh
printf 'Mai' | some_reader
```

a naive reader might drop the final chunk. Pattern for **one text line**:

```sh
value=

if IFS= read -r value || [ -n "$value" ]; then
    printf 'Value=<%s>\n' "$value"
else
    printf 'No input\n' >&2
    exit 2
fi
```

This only preserves **trailing data missing a newline**; it does not distinguish all I/O errors, does not handle binary data, and does not validate content.

## 11. `while read` and terminating naturally at EOF

For text files:

```sh
while IFS= read -r line || [ -n "$line" ]; do
    printf 'Line=<%s>\n' "$line"
done < 'input.txt'
```

Upon reaching normal EOF, the loop finishes. Well-behaved scripts do not treat **expected EOF** as an error when the contract is to read until end-of-file.

### Avoid infinite blocking on open-ended inputs

If the source is a socket, FIFO, or a producer keeping the write end open indefinitely, `read` can wait indefinitely. Scripts with deadlines need proper timeout/cancellation logic rather than hoping EOF arrives on its own.

### Prevent inner commands from stealing the loop's stdin

```sh
while IFS= read -r line; do
    some_command
done < 'input.txt'
```

If `some_command` also reads stdin, it can consume lines meant for the loop. Use a dedicated file descriptor for `read`, or explicitly redirect the child command's stdin. Never assume inner commands won't touch stdin.

## 12. Bash `read -p`, `read -s`, `read -t` are not POSIX sh

Bash adds extended flags:

```bash
read -r -p 'Name: ' name
```

```bash
read -r -s -p 'Secret: ' secret
```

```bash
read -r -t 5 name
```

- `-p` prints a prompt **when reading from a terminal** per Bash rules.
- `-s` disables character echo when input comes from a terminal.
- `-t 5` bounds read wait time on **terminals, pipes, and special files** supported by Bash; per Bash docs, it **has no timeout effect on regular files**.

**Never put these options into a `#!/bin/sh` script** assuming portability. Nor does `read -s` make holding passwords in shell variables secure across all memory/process boundaries.

In headless jobs, **prompt timeouts are only a safety net**, never a substitute for explicit required parameters.

## 13. Timeouts do not solve every kind of wait

Different "clocks" govern different layers:

| Limit | What does it guard? | Example |
| --- | --- | --- |
| **Input timeout** | Waiting for a user/stream line. | Bash `read -t` where supported. |
| **Per-command timeout** | One external command running too long. | GNU `timeout` when installed. |
| **Network timeout** | Connect or request hanging too long. | Official client/network library options. |
| **Overall job deadline** | Total task duration including retries and cleanup. | Runner/scheduler or custom coordinator. |
| **Retry limit** | Exceeding max attempts. | Loop counter. |

GNU `timeout` is common on Linux yet **not a mandatory POSIX command**, and its syntax/semantics differ completely from Windows CMD `timeout` (which normally pauses execution for a duration).

A command can ignore termination signals, spawn children, or sit mid-write when timed out. Specify **cancellation and cleanup** explicitly; never treat a timeout wrapper as a cure-all for hangs.

## 14. Never use `yes |` as a universal answer to prompts

Dangerous anti-pattern:

```sh
# Never use as a generic pattern:
# yes | program-that-may-change-data
```

`yes` floods stdin with repeated answers. It can:

- Confirm every prompt, including unexpected deletions or overwrites.
- Fail to help programs reading from `/dev/tty`.
- Fail to satisfy protected sudo/SSH authentication checks.
- Create an infinite pipe or stall tools if input protocols change.
- Blur the line between human-approved actions and unapproved side effects.

### When a tool genuinely offers a non-interactive flag

Read the tool's **official interface**. A flag like `--yes` or `--assume-yes` belongs only to **specific, reviewed, and authorized action sets**. Never equate "automated" with "disable all safety confirmations".

For destructive or external state changes, separate **plan/dry-run** from **apply**, restrict scope, and validate preconditions before executing.

## 15. Here-documents: passing finite input explicitly

For programs **designed** to read text from stdin, a here-document works cleanly:

```sh
cat <<'DATA'
first line
second line
DATA
```

Quoting `'DATA'` prevents the shell from expanding variables and command substitutions inside the heredoc.

By contrast:

```sh
cat <<DATA
value=$HOME
DATA
```

expands `$HOME`—handy when **intentionally** templating environment values, yet surprising when literal text is expected.

### Never assume every program accepts menu keystrokes via stdin

Tools may read from `/dev/tty` or dedicated console APIs. A here-document supplies **stdin**, not a terminal or GUI. If a program lacks a stream input mode, use its official CLI or API instead of piping scripted keystrokes.

## 16. Piped input and command substitution

Passing one line:

```sh
printf 'Mai\n' | sh './name-tool.sh' --from-stdin
```

works cleanly when `name-tool.sh` defines an **explicit stdin line contract**. Without such a contract, piped data can accidentally answer an unexpected prompt.

For values captured via command substitution:

```sh
value=$(generate_value)
rc=$?
```

capture the generator's exit status right away; never equate "non-empty stdout" with "generator succeeded". Command substitution strips trailing newlines and cannot handle arbitrary binary bytes.

**Separate data from control:** on success, emit data on stdout; on failure, write diagnostics to stderr and exit nonzero. Never force callers to parse "please enter password" out of stdout to detect failures.

## 17. CLI pattern: prompt only when the user passes `--ask`

A script serving **both terminals and automation** should separate modes cleanly:

```text
name-tool.sh --name Mai
name-tool.sh --from-stdin
name-tool.sh --ask
```

The default is **never prompting automatically**. When `--ask` is passed, the script verifies stdin and stderr are terminals before prompting. Without a suitable TTY, it **errors out and exits** rather than waiting forever.

### Why `--ask` beats guessing

An automated pipeline might allocate a pseudo-TTY with no human watching, or CI might provide a TTY just to capture colors. Thus, **a TTY is a technical prerequisite, not consent to interact**. The caller must **explicitly opt into** prompting.

## 18. Complete POSIX script: three input modes, no silent hangs

Save as `name-tool.sh`. Prints only a greeting and **writes no files**:

```sh
#!/bin/sh

usage() {
    printf 'Usage:\n' >&2
    printf '  sh %s --name NAME\n' "$0" >&2
    printf '  sh %s --from-stdin\n' "$0" >&2
    printf '  sh %s --ask\n' "$0" >&2
}

if [ "$#" -eq 2 ] && [ "$1" = '--name' ]; then
    mode=argument
    name=$2
elif [ "$#" -eq 1 ] && [ "$1" = '--from-stdin' ]; then
    mode=stdin
    name=
elif [ "$#" -eq 1 ] && [ "$1" = '--ask' ]; then
    mode=ask
    name=
else
    usage
    exit 2
fi

case $mode in
    stdin)
        # Read stdin only when caller explicitly requests --from-stdin.
        if IFS= read -r name || [ -n "$name" ]; then
            :
        else
            printf 'No input provided on stdin\n' >&2
            exit 3
        fi
        ;;
    ask)
        # TTY is a technical requirement, not a substitute for --ask.
        if [ ! -t 0 ] || [ ! -t 2 ]; then
            printf 'Interactive mode requires terminal stdin/stderr\n' >&2
            exit 4
        fi

        printf 'Enter a public display name: ' >&2

        if IFS= read -r name || [ -n "$name" ]; then
            :
        else
            printf 'Input cancelled or EOF\n' >&2
            exit 3
        fi
        ;;
esac

if [ -z "$name" ]; then
    printf 'Name must not be empty\n' >&2
    exit 2
fi

printf 'Hello, %s\n' "$name"
exit 0
```

### Exit code contract

| Code | Meaning |
| ---: | --- |
| `0` | Valid name per example rules; printed successfully. |
| `2` | Invalid arguments or empty name. |
| `3` | Stdin lacked a valid line / EOF per contract. |
| `4` | Caller requested `--ask` without a suitable terminal. |

**Example scope:** This accepts a **public display name**, not passwords or secrets. Checking `-z` only rejects empty strings; production validation may enforce character sets, length caps, encoding, and output escaping for the target system.

## 19. Testing the script in a terminal and via pipes

After saving the demo file in a directory you control:

```sh
sh './name-tool.sh' --name 'Mai Nguyen'
```

Output:

```text
Hello, Mai Nguyen
```

Test via pipe:

```sh
printf 'Lan\n' | sh './name-tool.sh' --from-stdin
```

Output:

```text
Hello, Lan
```

Test a line **without a trailing newline**:

```sh
printf 'An' | sh './name-tool.sh' --from-stdin
```

Output:

```text
Hello, An
```

### Testing empty stdin

```sh
sh './name-tool.sh' --from-stdin < /dev/null
rc=$?
printf 'Exit=%s\n' "$rc"
```

Expect `rc=3`, no hang. Error prints to stderr.

### Testing prompt mode without a TTY

```sh
sh './name-tool.sh' --ask < /dev/null
rc=$?
printf 'Exit=%s\n' "$rc"
```

Expect `rc=4`. The script **does not** try opening `/dev/tty` or silently pick a default.

## 20. Testing `--ask` only in a human-attended session

In a real terminal, run:

```sh
sh './name-tool.sh' --ask
```

When both stdin and stderr are terminals, the script prints:

```text
Enter a public display name:
```

Type a name and press Enter. This is the **only case** where the example prompts interactively.

Running this same command in CI with a pseudo-TTY still risks nobody answering; automated runs must use `--name` or `--from-stdin`, **never `--ask`**. `[ -t ... ]` filters out most headless runs, yet **never proves a real person is present**.

### What about destructive confirmations?

Never just add `--ask` and `read y/n`. Deletions and overwrites need an explicit approval contract—validated target paths, dry-run support, and explicit authorization. In automation, having a TTY never makes an unauthorized action valid.

## 21. Using `/dev/null` stdin to catch hidden prompts

On Unix-like systems, you can test whether a program **expected to need no stdin** actually tries reading FD 0:

```sh
some-readonly-command < /dev/null
```

Replace the placeholder with a command **truly needing no input**, not a stream processor. If it accidentally calls `read` on FD 0, it hits EOF right away, exposing the hidden input dependency.

**This does not catch every prompt**, because a tool might still open `/dev/tty`, console APIs, GUIs, or external agents.

Never redirect stdin to `/dev/null` for a command **designed** to consume stdin data—doing so strips its actual input.

## 22. Separating confirmation authority from data input

A common design bug is reading data from stdin and then asking `y/n` on that exact same channel:

```text
file contents -> stdin
                    |
               program also reads "Continue? [y/N]"
```

If valid input data happens to contain a line `y`, the program treats data as **authorization**. That mixes the **data plane** with the **control plane**.

Better design:

- File/pipe data stays strictly data.
- Operational modes arrive via flags or config **controlled by the caller**.
- Sensitive approvals belong to dedicated workflows, never derived from untrusted data.
- Human confirmations happen in explicit interactive workflows with proper identity, scope, and auditing.
- Never evaluate strings from input files as shell commands; avoid `eval` and command injection.

## 23. `sudo -n`: fail on prompt instead of waiting for a password

`sudo` prompts for a password when elevating privileges. In headless scripts, pass the **non-interactive** flag:

```sh
sudo -n id -u
```

This read-only UID check modifies no files. `-n` instructs sudo **not to prompt the user**; if authentication or policy fails, it exits with an error instead of waiting.

### Never confuse `-n` with granting permissions

`sudo -n` **does not**:

- Bypass `sudoers` policy.
- Grant root to unauthorized users.
- Supply passwords automatically.
- Guarantee the command succeeds.
- Satisfy MFA or external application authorization policies.

Scripts can handle it cleanly:

```sh
if sudo -n id -u > /dev/null; then
    printf 'Allowed by current sudo policy\n'
else
    printf 'No non-interactive sudo authorization\n' >&2
    exit 3
fi
```

In production, grant privileges using **least privilege**. Never weaken `sudoers`, disable protections, or pipe passwords into stdin just to "fix a hanging CI step".

## 24. Why avoid `echo password | sudo -S` as a general pattern?

Some tools accept passwords on stdin, yet embedding passwords in scripts or command lines introduces severe risks:

- Secrets end up in repositories, shell history, logs, or command traces.
- Secrets can leak via process listings, environments, or crash dumps.
- Overly broad privileges get granted just to skip prompts.
- Mixing password stdin with business data breaks stream protocols.
- MFA and hardware-backed controls cannot legitimately be automated that way.

**Right approach:** Run jobs under properly scoped identities/service accounts, pull credentials from infrastructure secret stores/providers with least privilege, and let missing authorization produce **explicit failures** rather than endless password prompts.

## 25. Headless SSH: `BatchMode=yes` and host-key verification

Automated SSH sessions can trigger password prompts, passphrase prompts, or host-key confirmations. OpenSSH supports:

```sh
ssh -o BatchMode=yes -o ConnectTimeout=10 \
    user@example.invalid 'printf "remote ready\n"'
```

`example.invalid` is a reserved placeholder hostname, **not a real target**.

- `BatchMode=yes` disables interactive prompts like password queries and host-key questions, making automation **fail cleanly** when auth prerequisites aren't met.
- `ConnectTimeout=10` caps connection-establishment wait per OpenSSH rules.
- The remote command passes as a single properly quoted argument.
- Callers must still check **both SSH and remote command exit statuses**.

### Never disable host identity checks for convenience

Never use `StrictHostKeyChecking=no` as a default shortcut around first-time host prompts. Manage **known_hosts** or trusted host CAs/fingerprints from verified sources. `BatchMode=yes` establishes no new trust chain; it only prevents unintended interactive prompts.

### `ssh -T` differs from `BatchMode=yes`

`ssh -T` disables remote pseudo-terminal allocation. It **does not** disable authentication prompts. Use `-T` when no remote terminal is needed; add `BatchMode=yes`, proper credentials, and host verification for non-interactive runs.

## 26. Allocating a pseudo-terminal does not solve automation

You may see advice recommending:

```sh
ssh -tt host command
```

to "fix a missing TTY error". Forcing a pseudo-TTY can satisfy a terminal check, yet **does not put a human at the keyboard**. It also changes newlines, buffering, echo, signals, and stream mixing.

For automation:

1. Understand why the tool wants a TTY.
2. Look for an **official API or batch mode**.
3. Allocate a pseudo-TTY only when the protocol genuinely requires it and I/O is safely managed.
4. Never use a pseudo-TTY to bypass unapproved security confirmations.
5. Capture exit codes and enforce deadlines.

A tool relying on an interactive terminal as a human safeguard may simply be **unsuitable** for automation via a fake TTY flag.

## 27. Git, credential helpers, and unexpected editors

Git commands sometimes trigger interaction:

- Fetching/pushing over authenticated remotes.
- First-time SSH host-key prompts.
- Commits, merges, or rebases opening an editor.
- Credential helpers spawning GUI dialogs or agents.
- Interactive conflict prompts.

Git provides:

```sh
GIT_TERMINAL_PROMPT=0 git ls-remote "$remote"
```

to disable **Git's own terminal prompts** where supported. `$remote` must be a trusted remote supplied by the caller. This variable **does not stop** external credential helpers, SSH, or GUIs from prompting; each layer must be configured.

### Proper non-interactive setup

- Supply credentials via CI credential helpers or secret stores.
- Pre-populate trusted SSH `known_hosts`.
- Pass `git -c ...` or explicit flags to control editor/merge behavior where supported.
- Avoid workflows requiring manual conflict resolution in unattended jobs.
- Fail when repository state is dirty or conflicted instead of auto-merging blindly.

Never embed tokens into remote URLs printed in logs, and keep credential-bearing environment variables narrowly scoped.

## 28. Installers and package managers: non-interactive is not auto-approve

Package managers offer flags to curb prompts, yet behavior varies widely:

- Flags like `--yes`, `-y`, or `--assume-yes` cover only **specific prompts**.
- Package maintainer scripts may still prompt separately.
- License acceptance or repository trust may follow separate organizational policies.
- Even non-interactively, installs can fail on permissions, locks, network, or signatures.
- Destructive actions may refuse to run despite confirmation flags.

Example on Debian/Ubuntu systems:

```sh
# Environment variable illustration only, NOT an install command.
printf 'DEBIAN_FRONTEND can be scoped to a single command\n'
```

`DEBIAN_FRONTEND=noninteractive` applies to Debconf and cooperating tools, **not a universal switch silencing all software prompts**. Before running headless installers, verify permissions, repositories, licenses, flags, environment, and rollback strategy.

## 29. Non-interactive scripts need timeouts and clear failure paths

Clean automation has explicit termination paths:

```mermaid
flowchart TD
    START["Start job"] --> IN{"Valid inputs & permissions?"}
    IN -->|No| ERR["Log error to stderr, exit nonzero"]
    IN -->|Yes| CALL["Run bounded task"]
    CALL --> RES{"Outcome?"}
    RES -->|Success| OK["exit 0"]
    RES -->|Permanent failure| ERR
    RES -->|Transient failure| RE{"Retries / deadline left?"}
    RE -->|Yes| BACK["Backoff, retry"]
    BACK --> CALL
    RE -->|No| ERR
```

Principles:

- Never leave an "infinite wait for human" path in automated flows.
- Configuration or permission failures should **fail fast**.
- Transient failures may retry with bounded counts and backoff.
- A timeout alone does not guarantee clean shutdown of all child processes; build explicit cleanup.
- Every exit must carry an **exit code and diagnostic message sufficient for investigation**.

In CI, letting a job hang until the runner kills it is poor error handling; runner-level timeouts are only the final backstop.

## 30. Exit codes for input failure categories

A CLI might define:

| Example code | Outcome category |
| ---: | --- |
| `0` | Success. |
| `2` | Invalid syntax or CLI arguments. |
| `3` | Missing required file/config/input. |
| `4` | Caller requested interactive mode without a TTY. |
| `5` | Missing credentials or permissions. |
| `6` | Timeout / deadline exceeded. |
| `7` | Business/domain execution failure. |

This is an **illustrative application contract**, not a mandatory POSIX or PowerShell table.

### Avoid printing "Prompt failed" and exiting 0

```sh
if ! some_check; then
    printf 'Cannot proceed\n' >&2
fi
printf 'Done\n'
```

This snippet can exit `0` because `printf 'Done'` succeeds. When missing input or permissions prevent continuing, `exit` with an appropriate nonzero code or preserve the error status through cleanup.

## 31. `set -e` is not a hang guard

In POSIX shell/Bash, `set -e` exits in certain contexts when a command returns nonzero. It **does not**:

- Set timeouts on `read` or network I/O.
- Keep prompting commands from hanging.
- Catch failures inside `if`, `while`, `&&`, `||`, or pipelines consistently.
- Distinguish normal EOF from corrupted data.
- Automatically clean up or collect every background child status.

In non-interactive scripts, write explicit error handling:

```sh
if command_that_might_fail; then
    printf 'Operation succeeded\n'
else
    rc=$?
    printf 'Operation failed: %s\n' "$rc" >&2
    exit "$rc"
fi
```

`command_that_might_fail` is a placeholder. Real tasks must document error codes and ensure the command cannot unexpectedly wait for human input.

## 32. Do not let pipelines mask early-stage failures

In a pipeline:

```sh
producer | consumer
```

POSIX shells normally return the exit status of the **last** command. If `producer` fails due to missing credentials while `consumer` exits cleanly on empty EOF, the script reports success unless checked properly.

In Bash:

```bash
set -o pipefail
producer | consumer
rc=$?
```

`pipefail` makes the pipeline return nonzero if any stage fails per Bash rules. In pure POSIX `sh`, use dedicated status channels or split stages so each step is verified sequentially.

**Attribute errors to their real source:** a non-interactive CLI must not only "never prompt", it must also **never hide producer failures** or report success on truncated data.

## 33. Background jobs and stdin: manage input channels explicitly

When an automated script spawns a background worker:

```sh
some_noninteractive_worker < /dev/null &
pid=$!

if wait "$pid"; then
    printf 'Worker completed\n'
else
    rc=$?
    printf 'Worker failed: %s\n' "$rc" >&2
    exit "$rc"
fi
```

`some_noninteractive_worker` is a placeholder for a **tool needing no stdin**. Redirecting `/dev/null` stops the worker from accidentally reading an enclosing loop's stdin, though it does not stop programs from opening `/dev/tty` directly.

### Why `wait`?

A background command can fail **after** the parent prints output or starts other commands. Without capturing status via `wait "$pid"`, CI can falsely report green while the worker failed.

### What if the job genuinely reads a stdin stream?

Do not redirect `/dev/null`. Supply explicit files, pipes, or descriptors, and define EOF handling, timeouts, and error codes. An input stream is a **data API**, never an invitation to prompt a human.

## 34. Cron: missing profiles, PATH, and terminals

Cron jobs typically execute outside interactive terminal sessions. Their environment differs from login shells:

- `PATH` is minimal and may omit custom tool directories.
- Working directory may default to home rather than your project root.
- Locales, profile variables, and credential agents may be absent.
- `stdin` is not a keyboard terminal.
- Output may be emailed or logged by cron depending on host config.

Conceptual example:

```sh
#!/bin/sh

project_root='/srv/report-app'

cd "$project_root" || {
    printf 'Cannot enter project root\n' >&2
    exit 3
}

exec /bin/sh './scripts/report.sh' --config './config/report.conf'
```

**Preconditions:** paths are illustrative and not guaranteed to exist. Cron scripts should pass explicit config paths, avoid prompts, and validate permissions/paths. `exec` replaces the current shell process on success, meaning no cleanup lines run afterward; account for this before using `exec`.

## 35. systemd: configuring working directory and stdin

In a Linux systemd unit, directives define execution context:

```ini
[Service]
Type=oneshot
WorkingDirectory=/srv/report-app
ExecStart=/bin/sh /srv/report-app/scripts/report.sh --config /srv/report-app/config/report.conf
```

This is a minimal fragment; real units also define service user, permissions, environment, dependencies, and hardening policies.

### Key points

- Never depend on an admin's interactive terminal.
- Never prompt for passwords via `read` or `sudo` in a service.
- Never assume `HOME` or `PATH` match interactive logins.
- When credentials are missing, fail per contract and let the service manager handle restarts/alerts per policy.
- If stdin is intentionally provided, use the service manager's official directives rather than assuming a keyboard.
- Enforce service/task-level timeouts for commands that could hang.

**Never set `StandardInput=tty` just to make a prompt "work"** when no human operates the service. Services are meant to run non-interactively.

## 36. CI/CD: execute commands, never hold conversations

In CI pipelines, pass inputs via runner variables/secrets and controlled arguments:

```sh
#!/bin/sh

: "${REPORT_CONFIG:?REPORT_CONFIG is required}"

if [ ! -f "$REPORT_CONFIG" ]; then
    printf 'Missing config file: %s\n' "$REPORT_CONFIG" >&2
    exit 3
fi

sh './scripts/report.sh' --config "$REPORT_CONFIG"
rc=$?
exit "$rc"
```

`${VAR:?message}` aborts with an error if the variable is unset or empty. It enforces presence, yet **does not validate file contents or permissions**.

### Avoid three frequent mistakes

1. **Relying on personal environments:** your laptop profile holds a token the CI runner lacks.
2. **Masking errors:** printing "Done" after a failed worker and returning `0`.
3. **Blanket auto-approvals:** passing `--yes` across unreviewed destructive operations.

When human sign-off is required, use **CI platform approval gates** rather than piping `y` into a command's stdin.

## 37. Containers and headless processes

In Docker/containers, `-i` and `-t` control container stdin and pseudo-TTY allocation. You can run containers **without a TTY** to verify headless behavior, keeping in mind:

- Having a TTY does not mean a human is present.
- Containers can be terminated by runtime/cgroup lifecycles.
- Processes can hang waiting on input while using zero CPU.
- Closing STDIN does not prove every prompt fails immediately.
- Containerized services must handle signals, timeouts, and PID 1 responsibilities deliberately.

### Never treat `docker run -it` as a universal fix

Allocating stdin/TTY only alters terminal semantics and can cause a prompt **to hang longer** instead of failing fast. For batch containers, design entrypoints with explicit CLI/config inputs, zero interactive prompts, and proper health/status reporting.

## 38. Windows Task Scheduler: never assume a desktop session

Task Scheduler often runs tasks in non-interactive sessions without a user desktop. Under those conditions:

- `Read-Host` may fail or block depending on host implementation.
- Batch `set /p` may immediately hit EOF or return without human input.
- GUI dialogs pop up with nobody able to click them.
- Current working directory may differ from the script's folder.
- Mapped network drives, credentials, and user profiles may differ from interactive logins.

Instead of relying on default **Start in**, configure working directories or resolve the script's folder explicitly: `$PSScriptRoot` in PowerShell, or `%~dp0` in batch files.

**Never schedule a script expecting GUI clicks assuming it runs safely unattended.** Use non-interactive CLIs/APIs or human-gated approval workflows.

## 39. PowerShell: `Read-Host` is an interactive prompt

In PowerShell:

```powershell
$name = Read-Host 'Enter name'
```

requires a host input mechanism. In normal interactive consoles it works smoothly; in headless automation it may **fail** or lack input depending on host and flags.

### `pwsh -NonInteractive`

PowerShell 7 supports:

```powershell
pwsh -NoProfile -NonInteractive -File './Report.ps1'
```

Per PowerShell docs, `-NonInteractive` targets scripts expecting no human input; interactive operations like `Read-Host` or confirmation prompts raise errors instead of hanging for input. `-NoProfile` prevents loading personal user profiles.

On Windows PowerShell, use `powershell.exe -NoProfile -NonInteractive -File ...` where needed.

**Important:** `-NonInteractive` does not fill in missing parameters, supply credentials, approve destructive confirmations, or make external GUI apps headless. It is a **safety guard surfacing unwanted PowerShell host prompts**, not a complete automation framework.

## 40. PowerShell: use `param(...)` instead of prompting

A `Hello.ps1` script accepting a required parameter:

```powershell
param(
    [Parameter(Mandatory)]
    [ValidateNotNullOrEmpty()]
    [string] $Name
)

Write-Output "Hello, $Name"
```

Automated invocation:

```powershell
pwsh -NoProfile -NonInteractive -File './Hello.ps1' -Name 'Mai Nguyen'
```

### An easy-to-miss detail

`[Parameter(Mandatory)]` provides validation, yet in interactive hosts omitting a mandatory parameter causes PowerShell to **prompt the user to type it**. Under `-NonInteractive`, that prompt becomes an error—ideal for headless execution.

When you need custom error formatting and explicit exit codes, accept an optional parameter at binding time and **validate right at the top**:

```powershell
param([string] $Name)

if ([string]::IsNullOrWhiteSpace($Name)) {
    [Console]::Error.WriteLine('Missing -Name')
    exit 2
}

Write-Output "Hello, $Name"
```

This suits CLI scripts needing strict exit-code contracts, though attribute-based binding remains standard in modules and functions. Stay consistent with your application's design.

## 41. PowerShell: `$Host`, `[Console]`, and interactivity

Some scripts inspect:

```powershell
$Host.Name
[Console]::IsInputRedirected
[Console]::IsOutputRedirected
```

These report useful host/console redirection details in console-capable environments, yet **never guarantee** a human sits at the keyboard.

- GUI, IDE, and remoting hosts may lack a standard console.
- CI runners may allocate pseudo-consoles.
- Different hosts implement `Read-Host` differently.
- `[Console]` APIs may behave unexpectedly in custom hosts.
- `$Host.Name` is only an identifier, not an authorization check.

**More reliable approach:** define an **explicit CLI contract** for automation (`-Name`, `-Config`, `-NonInteractive`), prompt only when explicitly requested in a capable host, and handle failures via `try/catch` instead of hanging or guessing.

## 42. PowerShell: `-Confirm` and `-WhatIf`

**Advanced functions/cmdlets supporting ShouldProcess** expose common parameters:

```powershell
# Illustrative syntax; applies only to commands supporting ShouldProcess.
Some-ShouldProcessCommand -WhatIf
```

```powershell
# Suppress confirmation prompt for one specific pre-approved operation.
Some-ShouldProcessCommand -Confirm:$false
```

- `-WhatIf` simulates effects on commands implementing ShouldProcess.
- `-Confirm:$false` suppresses confirmation prompts where supported.
- Not **every** native executable or cmdlet supports `-WhatIf`/`-Confirm`.
- `-Confirm:$false` never replaces filesystem permissions, authentication, or organizational approval.
- Never slap `-Confirm:$false` indiscriminately onto unreviewed destructive operations.

### Explicit function design with `SupportsShouldProcess`

A function can be written as:

```powershell
function Invoke-LabPlan {
    [CmdletBinding(SupportsShouldProcess = $true)]
    param([string] $Target)

    if ($PSCmdlet.ShouldProcess($Target, 'Simulate action')) {
        Write-Output "Would operate on: $Target"
    }
}
```

This only prints a message without changing real resources. If extended later to perform side effects, validate permissions, scope, inputs, and action contracts beyond `ShouldProcess` alone.

## 43. PowerShell: `try/catch`, error codes, and stdout/stderr

Automated scripts should report failures explicitly:

```powershell
param([string] $Name)

try {
    if ([string]::IsNullOrWhiteSpace($Name)) {
        throw 'Missing -Name'
    }

    Write-Output "Hello, $Name"
    exit 0
}
catch {
    [Console]::Error.WriteLine($_.Exception.Message)
    exit 2
}
```

This demonstrates explicit `exit` in a **standalone application script**; never copy `exit` verbatim into interactive modules, where it can close the caller's session unexpectedly.

### `$?` vs. `$LASTEXITCODE`

When PowerShell invokes a native executable:

```powershell
& some-native-tool --check
$code = $LASTEXITCODE
```

`$LASTEXITCODE` holds the numeric exit code from the native executable; `$?` is a Boolean indicating whether the last command/statement succeeded per PowerShell rules. If a script runs multiple commands, capture `$LASTEXITCODE` **immediately after the native call** so later steps do not obscure it.

Inside `finally`/cleanup blocks, never let a succeeding log statement cause the script to exit `0` after the main task failed.

## 44. CMD/batch: `set /p` is unsuitable as an automation default

In CMD batch files:

```bat
@echo off
set /p "NAME=Enter a name: "
echo Name=%NAME%
```

`set /p` reads interactive or redirected stdin; in Task Scheduler or CI without interactive input, it can hit EOF or behave unpredictably depending on console/redirection. **Never make an entire scheduled job depend on someone typing at a prompt.**

Use parameters instead:

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

if "%~1"=="" (
    echo Missing NAME argument. 1>&2
    endlocal & exit /b 2
)

echo Name=%~1
endlocal & exit /b 0
```

This example targets **simple public names**; in CMD, arguments containing `%`, `!`, `&`, quotes, or special characters trigger tricky parsing and expansion rules. For arbitrary untrusted inputs, PowerShell or a tool with proper parameter APIs is far safer than CMD string interpolation.

## 45. CMD `choice` and timeouts do not make automation safe

CMD includes `choice` with option lists and timeouts:

```cmd
choice /C YN /N /T 5 /D N /M "Continue?"
```

This selects `N` automatically after 5 seconds **where supported**. However:

- It remains a **business decision** requiring an explicit contract.
- It provides no safety guarantee for destructive tasks.
- Behavior can vary when no console/input exists.
- Scripts must inspect **`ERRORLEVEL` immediately afterward**.
- A timeout on `choice` does not bound execution time of subsequent commands.

For non-interactive jobs, it is better **not to ask at all**: validate preconditions, require approved flags, or fail cleanly when a decision is missing.

### `ERRORLEVEL` in batch scripts

Native commands set `ERRORLEVEL`. Capture it right after the critical step:

```bat
cmd /d /c exit /b 7
set "WORK_RC=%ERRORLEVEL%"

echo Cleanup log
exit /b %WORK_RC%
```

Never read `%ERRORLEVEL%` after running cleanup/logging commands expecting the worker's code. Inside parenthesized `(...)` blocks, also account for **parse-time `%VAR%` expansion** and delayed expansion rules.

## 46. Application interactive modes and authentication constraints

Some actions **genuinely require** human presence or interactive security factors:

- MFA logins lacking an automation flow.
- High-risk destructive transactions requiring live operator sign-off.
- Admin-console consent prompts.
- Hardware security keys requiring physical touch.
- Conflict resolution requiring domain expert judgment.

For these cases, **never fake interactivity** by allocating PTYs, piping `yes`, disabling checks, or hardcoding passwords. Valid solutions include:

1. Separating human sign-off into a workflow **approval gate**.
2. Using authorized, audited APIs, service principals, or managed identities for tasks permitted to run automatically.
3. Pausing until an operator completes the step and the system confirms it.
4. If no valid non-interactive path exists, **reporting a blocker and exiting** rather than trying to bypass controls.

Automation with crisp interaction boundaries **increases** control rather than weakening safeguards.

## 47. Logs and progress in TTY-less environments

Visual effects like spinners, progress bars, `\r` carriage returns, ANSI color codes, and inline line updates make CI logs unreadable.

CLIs should separate outputs clearly:

| Output type | Destination | Contract |
| --- | --- | --- |
| JSON/CSV or result values | stdout | Machine-readable; never polluted with prompts. |
| Errors, warnings, brief status | stderr | Diagnostic context for investigation. |
| Interactive progress | TTY when requested/attached | Never part of data APIs. |
| Structured logs | File or log collector | Tagged with task ID, timestamp, status per policy. |

Example:

```sh
printf '{"count":3}\n'
printf 'Processed 3 records\n' >&2
```

When the caller redirects stdout, JSON data stays completely free of status messages.

### Never infer success from log text

A printed `Done` line does not prove exit status `0`. CI runners check the main process exit code, so propagate accurate exit codes and never mask errors behind trailing log commands.

## 48. Buffering and "no visible progress" illusions

Connected to a terminal, programs often flush output line-by-line; when stdout becomes a pipe or file, block buffering may kick in. A headless job may be **running normally while log lines lag behind**.

Never conclude "the script hung because there is no output" without checking:

- Is the process still running or already dead?
- Is it waiting on network or disk I/O?
- Where were stdout and stderr redirected?
- Does the tool offer a batch-friendly progress or logging flag?
- Did buffering mode change because stdout is not a TTY?
- Is an application-level timeout configured?

Some tools offer line-buffered or unbuffered flags, though flag names vary. Utilities like `stdbuf` are platform-specific tools, **not portable across all runtimes**.

## 49. Environment, PATH, and working directory

Interactive scripts sometimes "just work" because a user's profile loads aliases, functions, custom `PATH`, and config variables. In automation:

- `PATH` can differ.
- Working directory may be HOME or a runner-assigned folder.
- Interactive aliases/functions are not loaded.
- Home directory and file permissions differ.
- SSH agents and keyrings are absent or locked.
- Locale and encoding affect data parsing.

### Reducing environment coupling

- Use verified absolute paths or caller-supplied root paths.
- Verify required tools via `command -v` in POSIX shells.
- Check config existence and permissions before running.
- Never silently depend on `~/.bashrc` or a PowerShell profile.
- In cron/services, configure required environment variables via official unit/job settings.
- In PowerShell, use `$PSScriptRoot` and `Join-Path` rather than guessing CWD.

These are **environmental interaction limits**: conveniences available in your personal terminal do not exist automatically in unattended runs.

## 50. Checklist for converting an interactive script into a headless script

A practical migration process:

1. **List every potential prompt point:** `read`, `select`, `Read-Host`, `set /p`, `choice`, `sudo`, SSH, Git, editors, installers, GUIs, MFA.
2. **Define explicit input sources:** CLI arguments, config files, contracted stdin, secret stores, or approval gates.
3. **Forbid silent fallback prompts** in batch paths.
4. **Distinguish missing input from invalid input** with distinct codes and diagnostics.
5. **Check TTYs** only in modes explicitly requested by a user.
6. **Add timeouts/deadlines**, bounded retries/backoff, and cancellation for blocking steps.
7. **Keep output stable:** data on stdout, diagnostics on stderr, no spinners in pipelines.
8. **Run under a minimal environment** without personal profiles or agents.
9. **Test without a TTY**, with EOF stdin, redirected streams, and failing child commands.
10. **Verify exit codes at the caller/runner**, not just log messages saying "Done".
11. **Review security:** never strip authentication or safety confirmations just to become "promptless".
12. **Document the contract** for operators: required flags, timeouts, exit codes, log paths, and approval workflows.

## 51. Non-interactive test matrix

| Scenario | Illustrative test command | Expected result |
| --- | --- | --- |
| Required argument supplied | `sh name-tool.sh --name Mai` | Exits `0`, prints data. |
| Contracted stream input | `printf 'Lan\n' \| sh name-tool.sh --from-stdin` | Reads one line, exits `0`. |
| Final line missing newline | `printf 'An' \| sh name-tool.sh --from-stdin` | Still captures `An`. |
| Stdin EOF | `sh name-tool.sh --from-stdin < /dev/null` | Returns `3`, never hangs. |
| Missing arguments | `sh name-tool.sh` | Returns `2`, usage on stderr. |
| Prompt requested without TTY | `sh name-tool.sh --ask < /dev/null` | Returns `4`, does not open TTY. |
| Empty name | `sh name-tool.sh --name ''` | Returns `2`. |
| Path with spaces | Proper CLI quoting `"path with spaces"` | Not split into multiple args. |
| Different CWD | Invoke script via explicit path | Does not rely on arbitrary root. |
| Tool needs sudo without credential | `sudo -n ...` under test permissions | Fails clearly without prompting. |
| SSH missing creds / host trust | `BatchMode=yes` in controlled test | Exits with error instead of prompting. |
| PowerShell calls Read-Host | `pwsh -NonInteractive ...` | Throws interactive error instead of hanging. |
| Child job returns nonzero | Run simulated failing worker | Wrapper preserves nonzero status. |
| Redirected output | `> result.txt 2> errors.txt` in lab workspace | Data and diagnostics stay separate. |
| Hanging command / timeout | Harness with safe deadline | Enforces cancel, cleanup, and status. |

**Never run real installers, deletions, permission edits, or live SSH just to "test missing prompts".** Use simulated harnesses and authorized test sandboxes.

## 52. Failure case study: Yes/No prompt answered by input data

Suppose a tool reads CSV data from stdin and then asks:

```text
Overwrite existing report? [y/N]
```

If the caller is piping data, the next CSV row gets consumed as the answer. That contract violation can cause **data loss or wrong decisions**.

### Fixing the design

- Never prompt for confirmation on the same stdin channel carrying machine data.
- If the target exists, **return an explicit error code** unless the caller passed an approved overwrite option.
- For critical data, separate dry-run/plan from controlled apply.
- For generated outputs, avoid unintended overwrites and manage paths explicitly via caller args.
- Input data containing the letter `y` **is never human approval**.

## 53. Self-check exercises

### Exercise 1 — Non-interactive vs. TTY

**Question:** A script is launched from a terminal via `sh ./task.sh`. Is it guaranteed to be an interactive shell?

**Answer:** No. Shells executing script files are normally non-interactive even when stdin points to a TTY. Distinguish shell mode from descriptor attachment.

### Exercise 2 — Checking stdin

**Question:** Which POSIX shell expression tests whether FD 0 is a terminal?

**Answer:**

```sh
[ -t 0 ]
```

It does not prove a human user is present.

### Exercise 3 — `TERM`

**Question:** Does `TERM=xterm` guarantee stdin is a terminal?

**Answer:** No. `TERM` is a terminal capability/config variable, not a descriptor check.

### Exercise 4 — Stream vs. prompt

**Question:** In `printf 'abc\n' | tool`, why can `tool` still receive input when stdin is not a TTY?

**Answer:** Because FD 0 is a **pipe** delivering bytes; a terminal is not needed to pass data.

### Exercise 5 — `/dev/tty`

**Question:** Does redirecting `</dev/null` prevent every possible prompt?

**Answer:** No. A program can still open `/dev/tty`, a GUI, or another API. `/dev/null` only changes redirected stdin.

### Exercise 6 — EOF

**Question:** When `read` hits EOF before a complete line, what should a script do?

**Answer:** Inspect exit status; treat EOF as normal completion if consuming a stream to end, or as a missing-input error if a required line was absent.

### Exercise 7 — Line missing newline

**Question:** Why is `IFS= read -r line || [ -n "$line" ]` used?

**Answer:** It preserves trailing data lacking a final newline when `read` returns nonzero at EOF; it is not a general binary reader.

### Exercise 8 — Bash `read -t`

**Question:** Does `read -t 5` work across all `/bin/sh` implementations, and does it always time out when reading regular files?

**Answer:** No. `-t` is a Bash extension, not POSIX; per Bash documentation, it has no timeout effect on regular files.

### Exercise 9 — `--ask`

**Question:** Why does the sample script require both `--ask` and a TTY check instead of auto-prompting whenever `[ -t 0 ]` is true?

**Answer:** Because having a TTY does not imply caller consent or human presence. `--ask` expresses an **explicit** interactive request.

### Exercise 10 — `yes |`

**Question:** Why isn't `yes | installer` a safe general solution?

**Answer:** It can approve unexpected dangerous actions, fails on programs reading `/dev/tty` or GUIs, and never grants missing permissions or valid auth.

### Exercise 11 — Sudo

**Question:** Does `sudo -n` grant root or bypass password policies?

**Answer:** No. It prevents interactive prompting; if authorization or credentials are lacking, the command fails.

### Exercise 12 — SSH

**Question:** Which OpenSSH option disables interactive prompts in automation?

**Answer:** `-o BatchMode=yes`. Pair it with trusted `known_hosts`, valid credentials, and exit-code checks; `-T` only disables pseudo-TTY allocation.

### Exercise 13 — Host keys

**Question:** Should you set `StrictHostKeyChecking=no` broadly so SSH jobs never ask on first connection?

**Answer:** No. Verify host keys/CAs through trusted channels and manage `known_hosts` properly.

### Exercise 14 — PowerShell

**Question:** Which PowerShell 7 option turns PowerShell prompts into errors instead of hanging?

**Answer:** `pwsh -NonInteractive`, typically paired with `-NoProfile -File ...`.

### Exercise 15 — Mandatory parameters

**Question:** Why must `[Parameter(Mandatory)]` still be tested in headless PowerShell?

**Answer:** Because omitting a mandatory parameter interactively triggers a prompt; under `-NonInteractive` it must fail cleanly, and scripts may want custom error codes/diagnostics.

### Exercise 16 — `-Confirm:$false`

**Question:** Should you add `-Confirm:$false` to every destructive command in CI?

**Answer:** No. Use it only on supporting commands for specific pre-approved actions; it never replaces authorization or safety review.

### Exercise 17 — CMD

**Question:** Why shouldn't `set /p` be the sole way to obtain a project name in a Task Scheduler batch script?

**Answer:** There may be no interactive console/input, leading to immediate EOF or hangs. Pass explicit parameters or configuration instead.

### Exercise 18 — Exit codes

**Question:** A tool logs an input error to stderr, then its wrapper prints `Done` and exits `0`. What will CI report?

**Answer:** CI may falsely report success. Wrappers must capture and return the main task's nonzero exit code.

### Exercise 19 — CI environment

**Question:** Does setting `CI=true` automatically guarantee no application will prompt?

**Answer:** No. It is merely a convention; each tool has its own prompt mechanisms that must be configured and tested.

### Exercise 20 — Pseudo-TTY

**Question:** Does `ssh -tt` guarantee a human will answer prompts?

**Answer:** No. It requests pseudo-TTY allocation; it does not conjure an operator or approval.

### Exercise 21 — Secrets

**Question:** When CI lacks a password/credential, should you hardcode it or pass it on the command line to avoid prompts?

**Answer:** No. Use authorized secret stores or managed identities; if valid credentials are absent, fail and stop.

### Exercise 22 — Timeouts

**Question:** Does timing out a command automatically clean up all child processes, locks, and temp files?

**Answer:** No. You need explicit cancellation, cleanup, status reaping, and deadlines across related resources.

## 54. Checklist before deploying automated scripts

- [ ] Listed every command that could request input, confirmation, or GUI interaction?
- [ ] Defined explicit input contracts across CLI, config, environment, and stdin?
- [ ] Guaranteed CI/cron/service paths **never prompt a human automatically**?
- [ ] Failed fast with a nonzero exit code when required inputs are absent?
- [ ] Distinguished interactive shells from TTY stdin?
- [ ] Avoided treating `TERM`, `CI=true`, or a TTY as proof of human approval?
- [ ] Prevented piped stdin data from being read by Yes/No prompts?
- [ ] Required explicit opt-in flags and capable channels whenever interaction is intended?
- [ ] Handled EOF, empty inputs, and missing final newlines per contract?
- [ ] Kept Bash-only flags like `read -t` out of POSIX `/bin/sh` scripts?
- [ ] Added timeouts/deadlines for sources that can block forever?
- [ ] Bounded retries/backoff and provided safe cancellation paths?
- [ ] Avoided blanket `yes |`, `-Confirm:$false`, or `--yes` safety bypasses?
- [ ] Configured sudo with appropriate policies/identities and `sudo -n` to prevent hangs?
- [ ] Configured SSH `BatchMode`, credentials, host keys, and timeouts?
- [ ] Checked Git/installer editors, credential helpers, licenses, and prompts?
- [ ] Tested under cron/systemd/CI/container with explicit PATH, CWD, and minimal env?
- [ ] Used `-NoProfile -NonInteractive` for PowerShell automation where appropriate?
- [ ] Avoided hidden `set /p` dependencies in CMD/Task Scheduler scripts?
- [ ] Kept stdout strictly to contract data and stderr to diagnostics?
- [ ] Captured and propagated child/pipeline statuses accurately to callers/runners?
- [ ] Tested with EOF stdin, piped stdin, redirected stdout, and missing TTYs?
- [ ] Placed human approvals into separate approval gates when genuinely required?
- [ ] Kept secrets out of source code, logs, and unsafe command lines?
- [ ] Prevented out-of-scope destructive actions when inputs are missing or malformed?

## 55. Official references

- [GNU Bash Reference Manual — Bash Builtins (`read`, including `-p`, `-s`, `-t`)](https://www.gnu.org/software/bash/manual/bash.html).
- [Microsoft Learn — `about_Pwsh`, `-NonInteractive` parameter](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_pwsh).
- [Microsoft Learn — `about_PowerShell_exe`, `-NonInteractive` for Windows PowerShell](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_powershell_exe).
- [OpenBSD Manual — `ssh_config(5)`, `BatchMode`](https://man.openbsd.org/ssh_config.5).
- [Linux man-pages — `sudo(8)`, `-n`/`--non-interactive`](https://man7.org/linux/man-pages/man8/sudo.8.html).

Documentation and options vary across shell and tool versions. Before deploying to production, verify `--help`/manuals for the **exact version running** and test under conditions matching your target runner.

## 56. Summary

**Automated scripts must never silently depend on a human answering prompts.** Non-TTY stdin can still hold data; a TTY session can still lack an operator. `read`, `Read-Host`, `set /p`, `sudo`, SSH, editors, and installers each fail or hang in distinct ways. Therefore, design CLIs and configs with **explicit input sources, error states, and timeouts**.

In POSIX `sh` and Bash, use `[ -t FD ]` to inspect terminal descriptors, `$-` in Bash to detect interactive shells, and `IFS= read -r` when **intentionally** reading text streams. Never use `yes |` to blindly approve operations. For `sudo`, **`-n` only suppresses prompts**, and for SSH, `BatchMode=yes` only disables interaction—permissions and host trust still must be configured properly.

In PowerShell, `-NoProfile -NonInteractive` catches unwanted prompts in CI and Task Scheduler; pair it with `param(...)`, `try/catch`, and explicit exit codes. In CMD, avoid making `set /p` or `choice` dependencies in scheduled batch jobs.

Well-built automation **never simulates a human at the keyboard**: it takes explicitly authorized configuration, fails testably on missing input, protects secrets, bounds execution time, and tells the caller accurately whether the job succeeded or failed.