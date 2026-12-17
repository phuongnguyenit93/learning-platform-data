# Minimizing Environments and Creating Minimal Reproducible Examples

## 1. Why "only fails on the CI machine" is not enough to fix a bug

A script runs properly when the author opens a terminal, yet fails in cron, systemd, PowerShell Task Scheduler, SSH, containers, or CI. The author tries tweaking <code>PATH</code>, adding <code>sudo</code>, or dumping the entire environment to logs; the result is both unpredictable and risks exposing sensitive information.

The exact same command can be affected by **the active shell, inherited environment, working directory, stdin/TTY, permissions, encoding, executable version, and job ordering**. When multiple factors change at once, "trying a quick trick" can mask the error without revealing its cause.

A more effective diagnostic approach is **environment minimization** and building a **minimal reproducible example** (MRE): keep only the conditions needed for the failure to occur, remove unrelated factors, and state expected versus actual results clearly.

The lesson **"Minimizing Environments and Creating Minimal Reproducible Examples"** belongs to the **Troubleshooting** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module. Under module goals, learners must master shells, paths, quoting, environment variables, stdin/stdout/stderr, pipelines, exit codes, scripts, processes, PATH, and Bash–PowerShell differences for safe, testable automation. This lesson applies those skills to **turn a vague incident into testable evidence**.

**Learning objectives:**

1. Write down the exact failure conditions and criteria for "reproduced".
2. Distinguish **reducing program components** from **reducing environment variables**.
3. Build a controlled inventory of shell/OS/version, PATH, cwd, HOME, locale, TTY, stdin, and permissions.
4. Reproduce interactive/noninteractive differences without altering system configuration.
5. Use <code>env -i</code>, child processes, <code>-NoProfile</code>, and <code>-NonInteractive</code> appropriately.
6. Preserve stdout, stderr, exit code, bytes, and timing conditions.
7. Change **one factor at a time**, bisect sets of factors where possible, and record refuted hypotheses.
8. Design small fixtures free of real data and unintended side effects.
9. Turn an MRE into a regression test or actionable bug report for maintainers.
10. Understand MRE limits regarding races, secrets, and production-specific dependencies.

**Safety scope:** practice only inside a workspace you own with synthetic data under ordinary user permissions. Do not reproduce incidents by deleting real data, printing secrets, modifying production ACLs/firewalls/schedulers, or running untrusted files with elevated privileges. A good MRE must be **repeatable without harming the system**.

## 2. MRE, environment minimization, and controlled experiments

Three closely related concepts that are not identical:

| Concept | Core question | Example |
| --- | --- | --- |
| **MRE** (*minimal reproducible example*) | What is the smallest code/input/condition set that still reproduces the bug? | An eight-line script and a two-row CSV |
| **Environment minimization** | Which environment factors can be stripped while the failure still occurs? | Keeping only required PATH/HOME in a child process |
| **Controlled experiment** | Does changing exactly one factor change the outcome? | Same script, changing cwd from project root to another folder |

"Minimal" does not require reaching the mathematically lowest line count. It must be **small enough for someone else to understand, re-run, and verify conclusions**, while keeping the triggering conditions intact.

### 2.1. Four properties of a good MRE

- **Minimal:** retains only relevant code, input, toolchain, and config.
- **Reproducible:** provides sufficient instructions, initial state, and versions to repeat.
- **Observable:** status, stdout, stderr, artifacts, and failure indicators are explicit.
- **Safe:** requires no secrets or sensitive side effects to demonstrate.

If trimming 200 lines down to 5 makes the bug vanish, the new sample is **not an MRE for the original bug**. If the failure still requires a production database to trigger, build a synthetic fixture or isolated model before testing and sharing.

### 2.2. Reproducible does not mean strictly deterministic

Race conditions, timeouts, network glitches, or scheduler issues may not happen on every run. Record the reproduction rate, such as 3/20 runs under identical conditions, concurrency, input size, timing, and process count. Never declare a bug "fixed" because one rerun happened to pass.

## 3. Define the success and failure contract before reducing

A description saying "Doesn't work" lacks data. Write a concrete statement:

> **When** run via noninteractive Bash in a runner whose cwd differs from the source directory without loading profiles, **I expect** the command to emit one JSON object to stdout and exit 0; **actually** the command exits 127 reporting the executable was not found.

A complete description requires:

1. **Launch conditions:** OS, runtime/shell, command, account, and input origin.
2. **Expected:** output/schema/side effects/status matching the contract.
3. **Actual:** exit status, error category, and redacted log excerpt.
4. **Reproduction steps:** minimal actions independent of private terminal state.

### 3.1. Containing the word "error" does not guarantee a failure exit status

A native tool may print warnings to stderr while exiting 0. A PowerShell cmdlet may emit a non-terminating error while the script continues. A Bash pipeline may return the last stage's exit code, masking an earlier stage failure. Therefore an MRE must preserve **status and separate streams**, not just terminal screenshots.

### 3.2. "File not found" must specify which host and which path

Causes can include a different cwd, redirection evaluated by the local shell when the user assumed remote, output inside a container, cleanup jobs removing the file, insufficient account permissions, or case differences in filename/path. Record the **expected absolute path and where you checked**, sanitizing before sharing.

## 4. Layer-by-layer triage before forming hypotheses

~~~mermaid
flowchart TD
    A["Launcher: terminal, cron, CI, service, SSH"] --> B["Identity, cwd, environment"]
    B --> C["Shell parser + startup files + options"]
    C --> D["Command resolution: function/alias/PATH"]
    D --> E["Native program/cmdlet/script"]
    E --> F["Filesystem/network/credentials/input"]
    F --> G["stdout/stderr/status/artifact"]
    G --> H["Consumer/scheduler evaluates outcome"]
~~~

| Layer | Symptom | First measurement to prioritize |
| --- | --- | --- |
| Launcher | Fails only under cron/CI/Task Scheduler | Program, arguments, account, cwd |
| Shell startup | Works only in an opened terminal | Interactive/login mode, profiles |
| Parser | Unexpected token, different syntax | Shell/version/quoting |
| Command lookup | Command not found / wrong version | PATH, alias/function, executable path |
| File/input | Not found, parse failure | cwd, resolved path, bytes, permissions |
| Streams | Broken JSON or hanging tool | TTY, stdin EOF, stdout/stderr |
| Process | Background process never exits | PID tree, signals, open handles |
| Scheduler | Logs show success yet job turns red | Exit-status propagation, artifact validation |

The goal is a **narrow measurement at the right layer**, not dumping all logs and environment variables onto a ticket.

## 5. Two reduction axes: simplifying code and isolating environment factors

View a failure as a function of a set of variables:

\[
\text{Outcome} = f(\text{code},\text{input},\text{runtime},\text{environment},\text{external state},\text{timing})
\]

For each hypothesis, vary **one meaningful factor at a time**, keep everything else matching the baseline, and compare status/output.

| Hypothesis | Controlled experiment | Diagnostic signal |
| --- | --- | --- |
| Tool missing from PATH | Keep shell/cwd/input; invoke tool via absolute path | Suspect command lookup / tool version |
| Wrong cwd | Keep everything else; pass input as absolute path | Suspect relative-path assumption |
| Profile defines alias | Compare `-NoProfile` / `--noprofile` against default | Suspect startup dependency |
| Missing TTY | Redirect stdin/stdout in child process | Suspect interactive assumption |
| Different locale | Compare against a fixed supported locale | Suspect collation/format/parser rules |
| Missing permission | Inspect metadata as the job identity | Suspect account/ACL, do not escalate privileges |
| Different encoding | Compare raw bytes and parser on the same file | Suspect BOM/EOL/code page |
| Race/timing | Keep fixture; compare sequential vs bounded concurrent runs | Suspect concurrency/shared state |

**Note:** a single change can affect multiple things. Calling an absolute path may bypass PATH, command hashing, and aliases simultaneously. Additional measurements are needed to isolate the real root cause.

### 5.1. Two interacting reduction loops

**Code reduction:** remove unrelated steps, replace live services with fixtures, shorten long pipelines to two stages, and keep the same input schema. If the bug persists, keep the simplification; if it disappears, restore the removed piece or examine interactions between pieces.

**Environment reduction:** run a child process with selected PATH/locale/home, without loading profiles, without an interactive terminal, and without network/credentials unless needed. If removing a factor makes the bug vanish, hypothesize around that factor.

Never change interpreter, path, config, and input simultaneously and claim one specific item caused the change.

## 6. Baseline: capture comparable facts without dumping secrets

Before reducing, record **two snapshots under the same schema**:

- **W (working):** where the script currently succeeds.
- **F (failing):** where the script exhibits the failure.

| Category | What to record | What not to collect indiscriminately |
| --- | --- | --- |
| Platform | OS family, CPU architecture, shell/version | Internal hostnames/IPs unless necessary |
| Launcher | Terminal, cron, CI, service, SSH; cwd | Tokens in command lines |
| Identity | Account class, permission category | Full credentials/secrets |
| Program | Executable path, version, and checksum if needed | PATH entries exposing sensitive paths when sharing |
| Input | Fixture schema, bytes, and hash if applicable | Real customer data |
| Streams | Exit status, redacted stdout/stderr | Passwords, raw environment dumps |
| Filesystem | Path existence, minimal mode/ACL, EOL/BOM | Entire personal directory trees |
| Timing | Timestamp, duration, retry count | Unnecessary sensitive identifiers |

### 6.1. Bash: read-only baseline

~~~bash
printf 'Shell flags: %s\n' "$-"
printf 'Working dir: %s\n' "$PWD"
printf 'Bash version: %s\n' "${BASH_VERSION:-not-bash}"

if [ -t 0 ]; then printf 'stdin is TTY\n'; else printf 'stdin is not TTY\n'; fi
if [ -t 1 ]; then printf 'stdout is TTY\n'; else printf 'stdout is not TTY\n'; fi

printf 'sh lookup: '
command -v sh || printf 'not found\n'
~~~

<code>$-</code> contains <code>i</code> when Bash is interactive. <code>[[ -t 0 ]]</code> and <code>[ -t 0 ]</code> test whether stdin is attached to a TTY, **not** whether a live human is present. Printed paths may constitute internal metadata; sanitize before sharing.

### 6.2. PowerShell: lightweight baseline

~~~powershell
[pscustomobject]@{
    Version     = $PSVersionTable.PSVersion.ToString()
    Edition     = $PSVersionTable.PSEdition
    WorkingDir  = (Get-Location).Path
    HostName    = $Host.Name
    ToolPresent = [bool](Get-Command git -ErrorAction SilentlyContinue)
}
~~~

<code>$Host.Name</code> is the PowerShell host name, **not a Boolean TTY check**. For stdin/terminal checks, use APIs and test cases matching the target host/version. Do not assume PowerShell 5.1, PowerShell 7, or PowerShell over SSH share identical host capabilities.

### 6.3. Record native program versions individually

Commands like <code>python</code>, <code>grep</code>, <code>sort</code>, or <code>curl</code> may resolve to different builds. If the tool provides a read-only version flag, capture sanitized output and the resolved path. Some native executables lack <code>--version</code>, so do not pass it blindly in sensitive environments.

## 7. Environment minimization: narrow variables without erasing every condition

Environment variables are normally **inherited by child processes** and can govern interpreters, executable lookup, locale, proxies, TLS certificate paths, HOME, temp directories, and module search paths.

In Bash on Linux/Unix, <code>env -i</code> launches a child with a nearly empty environment. Even with an empty environment, however, the child still retains:

- OS/kernel, filesystems, and mounts.
- User/group credentials and permissions.
- Executables/linked libraries, process limits, and current directory.
- Inherited or redirected stdin/stdout/stderr.
- Network topology, hostname, and system clock.
- Default behaviors of the invoked shell/tool.

Therefore, **env -i is not a container, sandbox, or an "environment-free" state**.

### 7.1. Testing Bash/POSIX sh with a curated environment

~~~bash
# Runs only a subprocess; does not alter the parent shell's environment.
env -i \
    PATH=/usr/bin:/bin \
    HOME=/tmp \
    LANG=C \
    /bin/sh -c '
        printf "PATH=%s\n" "$PATH"
        printf "HOME=%s\n" "$HOME"
        printf "PWD=%s\n" "$PWD"
        printf "LANG=%s\n" "$LANG"
    '
~~~

Assumes <code>/bin/sh</code> exists and <code>env</code> supports <code>-i</code>. Path layouts differ across distributions, containers, and macOS; adapt to your known runtime without modifying <code>/bin</code> or system directories.

**Expected result:** the child sees the specified variables; after the child exits, the parent shell environment remains unchanged. Never place passwords/secrets in this example because its output deliberately prints several variables.

### 7.2. Why not wipe PATH arbitrarily?

With <code>env -i</code>, omitting PATH can make a script calling <code>grep</code>, <code>sort</code>, or <code>python</code> fail **merely because the executable cannot be found**. That can be useful diagnostic data, yet it does not prove command logic is broken.

Start with a small PATH **verified to contain essential dependencies**. Separate the experiment "missing from PATH" from "present on PATH with a different tool version".

### 7.3. Never copy environment wholesale between W and F

Copying an entire developer environment into CI can inject tokens, proxy passwords, credential helpers, agent sockets, or unmanaged tool directories on PATH. That **hides dependencies** and introduces security risk. The objective is to **identify actually required variables** and declare them in the job contract.

## 8. Checking PATH and command resolution: one command name can point to many things

Bash, POSIX sh, PowerShell, and CMD follow distinct command-resolution rules. Bash may have aliases, functions, builtins, hashed paths, or external executables.

~~~bash
# Read-only lookup check within the current shell.
type -a python 2>/dev/null || :
command -v python || :
printf 'PATH entries: %s\n' "$PATH"
~~~

Inspect **actual resolved executable paths and directory precedence**, not just whether <code>python</code> runs. Printing the full PATH in sensitive environments may reveal internal structure; share only relevant sanitized entries.

### 8.1. A controlled resolution experiment

- Run A: script calls <code>python</code> via PATH.
- Run B: same script/inputs, replacing the command with the absolute path to the intended executable version.
- Run C: call via a minimal PATH containing that executable.
- Run D: check aliases/functions or the shell's command hash cache if needed.

If Run A fails while Run B succeeds, you have evidence implicating **command resolution**, though not yet proof whether PATH order, an alias, or version mismatch caused it.

### 8.2. Never edit machine-wide PATH to "test"

Do not modify System/User PATH or copy executables into <code>/usr/bin</code>, <code>System32</code>, or an earlier PATH folder to build an MRE. Test in a **subprocess** with a local PATH or full executable path. This avoids impacting other applications and destroying the original failure state.

### 8.3. PATH is not a guarantee of existing valid files

A PATH entry may not exist, lack execute/search permission, or hold a different tool version. Empty entries and relative directories can also interact with cwd in many shells. Hence debugging PATH requires inspecting file permissions and directory trust boundaries as well.

## 9. Cwd, script directory, and path resolution are independent variables

A shell located in <code>/home/user/project</code> can invoke a script stored in <code>/opt/tools/check.sh</code>. A relative path <code>./data.txt</code> resolves relative to the **process working directory**, not automatically relative to the script's directory.

### 9.1. Demonstrating with a subshell without changing caller cwd

~~~bash
printf 'Before: %s\n' "$PWD"

(
    cd /tmp || exit 2
    printf 'Inside: %s\n' "$PWD"
)

printf 'After: %s\n' "$PWD"
~~~

**Expected:** <code>cd</code> inside the subshell leaves the parent shell's working directory unchanged. Under schedulers, launchers often set cwd differently from interactive terminals; never assume it is always the project root.

### 9.2. Reproducing a path bug with two directories

Create a non-sensitive fixture in a dedicated directory, then invoke the **same script** from two different working directories. If relative paths succeed only from the project root, that demonstrates a cwd dependency.

Fixes include accepting an explicit absolute input path, setting working directory explicitly in job config, or resolving resources relative to script root. In Bash, deriving script directory from <code>BASH_SOURCE</code> has symlink/sourcing edge cases; never rely on naive path concatenation as a security boundary.

### 9.3. PowerShell `$PSScriptRoot` differs from `Get-Location`

Inside a <code>.ps1</code> file:

~~~powershell
Write-Output "Working directory: $((Get-Location).Path)"
Write-Output "Script directory: $PSScriptRoot"
~~~

<code>$PSScriptRoot</code> identifies the folder containing the script in script-execution context; <code>Get-Location</code> returns PowerShell's current location. At an interactive prompt, <code>$PSScriptRoot</code> may not have the same meaning as during file execution. Compare both rather than conflating them.

## 10. Startup files, login/interactive modes, and child shell differences

Commands can execute in several modes:

- Interactive login shell: may load login profiles and interactive settings.
- Interactive non-login shell: may read a different rc file.
- Noninteractive shell: has distinct startup behavior depending on shell type and flags.
- Child shells explicitly launched via <code>bash</code>, <code>sh</code>, <code>zsh</code>, PowerShell, or CMD.

Never assume **"the shell is Bash"** implies **every invocation reads the same startup files**.

### 10.1. Experiment isolating Bash profiles from a child process

~~~bash
# Requires Bash installed at /bin/bash:
env -i \
    PATH=/usr/bin:/bin \
    HOME=/tmp \
    LANG=C \
    /bin/bash --noprofile --norc -c '
        case $- in
            *i*) printf "Interactive\n" ;;
            *)   printf "Noninteractive\n" ;;
        esac
        printf "Shell=%s\n" "$BASH_VERSION"
        command -v printf
    '
~~~

The snippet above:

1. Runs in a **child process**, leaving the parent shell untouched.
2. Drops <code>BASH_ENV</code> from the outer environment because of <code>env -i</code>.
3. Invokes Bash with flags disabling profile/rc loading per its rules.
4. Uses <code>-c</code> to execute one command string and exit.

**Do not claim this is a sandbox:** the child retains the user's permissions, filesystem access, and ability to run executables. If the system lacks <code>/bin/bash</code>, substitute the verified path.

### 10.2. `BASH_ENV` is a separate variable to check

Noninteractive Bash can source a startup file via <code>BASH_ENV</code> under specific rules, with exceptions for privileged invocations/flags. When a job fails only in CI, check **whether BASH_ENV is passed to the process** without inadvertently executing untrusted file contents.

Never print the whole environment for debugging; for security-relevant variables, record presence/absence and provenance as needed.

### 10.3. Separate "profile installs the tool" from "tool requires profile"

If <code>example-tool</code> exists on PATH only interactively because a profile loads a version manager, an MRE can:

1. Run a no-profile child and confirm the tool is not found.
2. Invoke the verified executable via full path.
3. Supply PATH explicitly to the child.
4. Compare versions and exit codes.

The long-term automation fix is declaring the toolchain explicitly rather than forcing CI to mimic a developer login shell.

## 11. Quoting and expansion: the MRE must preserve the failing shell parser

Identical-looking commands copied between Bash, PowerShell, and CMD can mean different things. In Bash, single quotes, double quotes, command substitution, globbing, and word splitting determine **argument boundaries**.

### 11.1. Observing arguments containing spaces (without altering files)

~~~bash
show_args() {
    printf 'Argument count: %s\n' "$#"
    i=0
    for arg in "$@"; do
        i=$((i + 1))
        printf 'arg[%s]=<%s>\n' "$i" "$arg"
    done
}

file_name='two words.txt'

show_args "$file_name"
show_args $file_name
~~~

**Expected:** the first call passes one argument containing a space; the second typically word-splits into two arguments when unquoted. This is an instructional example under default Bash <code>IFS</code>; if IFS differs or the filename contains glob metacharacters, behavior can vary further.

### 11.2. The bug to preserve in an MRE is not always on one source line

If a production script constructs commands via:

~~~bash
# NOT recommended with untrusted input:
# eval "$command_text"
~~~

replacing it with a direct function call eliminates the **second parser layer**. A faithful MRE must preserve the exact boundary where data becomes code in order to demonstrate the cause—yet use harmless synthetic string fixtures with zero external side effects rather than dangerous payloads.

### 11.3. SSH MREs must account for two shells

~~~bash
# Illustration only for an authorized host.
# ssh host 'printf "%s\n" "$HOME"'
~~~

Single quotes protect against local Bash expansion; the remote shell expands <code>$HOME</code>. Using double quotes locally can cause local expansion first. An SSH quoting MRE must record **both local shell/version and remote shell/version**, not just the remote command text.

### 11.4. Distinguish quoting bugs from permission errors

If a path has spaces, parentheses, or semicolons, the failure may stem from the parser. Test using a fixture containing spaces without copying real data. If a properly quoted absolute path still fails with <code>Permission denied</code>, inspect identity/ACL instead of endlessly adding quote layers.

## 12. Interactive shells and TTYs: differing stdin/stdout changes behavior

**Interactive** describes a shell or application state/mode. **TTY** is a terminal interface attached to a file descriptor. A noninteractive shell can still have a PTY; an interactive shell can have stdout redirected to a pipe.

### 12.1. Testing TTY status per stream independently

~~~bash
if [ -t 0 ]; then printf 'stdin=tty\n'; else printf 'stdin=not-tty\n'; fi
if [ -t 1 ]; then printf 'stdout=tty\n'; else printf 'stdout=not-tty\n'; fi
if [ -t 2 ]; then printf 'stderr=tty\n'; else printf 'stderr=not-tty\n'; fi
~~~

Depending on whether you run in a terminal, CI, piped stdout, or redirected stdin, these three flags can differ. Never treat the label "headless" as technical proof that all three descriptors are non-TTY.

### 12.2. EOF differs from an open pipe with no data yet

~~~bash
# Has data:
printf 'alpha\n' | /bin/sh -c 'IFS= read -r line; printf "line=%s\n" "$line"'

# Immediate EOF:
 /bin/sh -c 'if IFS= read -r line; then printf "got data\n"; else printf "EOF\n"; fi' </dev/null
~~~

**Expected:** the first reads <code>alpha</code>; the second hits EOF. However, if stdin is a pipe whose writer has neither written nor closed, the reader **blocks**, rather than seeing EOF. When a command "hangs", determine whether an open descriptor or an interactive prompt is waiting.

### 12.3. Disabling a TTY can alter output

Many tools detect whether stdout is a TTY to toggle color codes, progress bars, pagers, terminal width wrapping, or line vs block buffering. When stdout goes to a pipe/file, output may be cleaner for parsers yet delayed due to buffering.

Your MRE should record whether <code>ssh -t</code>/<code>-T</code>, <code>docker -t</code>, a terminal emulator, or <code>2>&1</code> redirection is used. Do not force a PTY merely to silence CI errors when the true contract is noninteractive.

### 12.4. No TTY cannot replace a noninteractive input contract

Redirecting stdin to <code>/dev/null</code> delivers EOF; yet some tools explicitly open <code>/dev/tty</code> or a GUI prompt. Real failures require **official noninteractive flags/configuration**, appropriate service identities, and proper permissions—not piping <code>echo yes | ...</code> into risky operations.

## 13. stdout, stderr, and exit code: three independent measurement channels

A program may:

- Exit 0 while writing warnings to stderr.
- Exit nonzero while still writing partial JSON to stdout.
- Exit 0 while leaving an artifact incomplete.
- Hang because a child process keeps stdout/stderr open.
- Be timed out by the launcher before returning any status.

Accordingly, an MRE should record **stdout, stderr, and exit status together**, keeping stdout and stderr separate unless merging is specifically part of the test.

### 13.1. Bash: capturing exit status immediately after a command

~~~bash
if some_command; then
    printf 'Command succeeded\n'
else
    rc=$?
    printf 'Command failed with code %s\n' "$rc" >&2
fi
~~~

This is a structural template; <code>some_command</code> is a placeholder for a reviewed/authorized executable, not a real system command. The status captured in the <code>else</code> branch reflects the failing condition command.

### 13.2. Saving streams separately in a test workspace

~~~bash
# Run only in a lab folder with harmless commands:
(
    printf 'result=ok\n'
    printf 'warning=demo\n' >&2
    exit 7
) > ./lab-out.txt 2> ./lab-err.txt

rc=$?
printf 'status=%s\n' "$rc"
~~~

**Expected:** stdout holds one line, stderr holds the warning, and status is 7. Never equate "stdout is non-empty" with command success.

### 13.3. Command substitution is unsuitable for every output shape

~~~bash
output=$(printf 'alpha\n\n')
printf 'Captured=<%s>\n' "$output"
~~~

Bash command substitution **strips trailing newlines** and cannot store NUL bytes safely as a binary string. Therefore MREs analyzing EOL or binary streams must not replace file/pipe bytes with command substitution and hash comparisons as if unchanged.

## 14. Pipelines and short-circuiting: upstream failures can be masked

In Bash, a pipeline's default exit status is that of the last command unless <code>pipefail</code> is enabled. POSIX sh does not require supporting <code>pipefail</code>.

### 14.1. Demonstrating the difference in isolated subshells

~~~bash
(
    set +e
    false | cat
    printf 'Default pipeline status: %s\n' "$?"
)

(
    set +e
    set -o pipefail
    false | cat
    printf 'With pipefail status: %s\n' "$?"
)
~~~

**Expected in Bash:** the first prints 0 because <code>cat</code> succeeds; the second prints nonzero because <code>false</code> failed. Subshells keep the learner's interactive terminal options untouched.

### 14.2. Per-stage status must be captured immediately

~~~bash
# Bash only, not POSIX sh; subshell isolates shell options:
(
    set +e
    set +o pipefail
    false | cat
    codes=( "${PIPESTATUS[@]}" )
    printf 'First=%s Second=%s\n' "${codes[0]}" "${codes[1]}"
)
~~~

Here Bash copies <code>PIPESTATUS</code> immediately into <code>codes</code> and prints from that snapshot. **Never run another command before capturing**, because subsequent commands overwrite <code>PIPESTATUS</code>.

### 14.3. `set -e` is not an all-catching error detector

<code>set -e</code> has documented exceptions and special contexts (conditionals, AND/OR lists, pipelines, functions, and command substitutions). An error vanishing when moving a command into an <code>if command</code> block may simply reflect **errexit exemption context**, not a fix.

An MRE involving <code>set -e</code> must preserve the command's exact control-flow position and shell options rather than flattening it into a one-liner.

## 15. Native tools, shell builtins, and aliases: "same command name" is not always the same executable

In Bash, <code>printf</code> may be a shell builtin while <code>/usr/bin/printf</code> is an external binary. In PowerShell, <code>where</code> may alias <code>Where-Object</code> rather than Windows <code>where.exe</code>; <code>curl</code> may be an alias/cmdlet in one version and a native executable in another.

### 15.1. Record the exact target executed in your MRE

~~~bash
type -a printf
type -a sort
command -v sort
~~~

~~~powershell
Get-Command where -All -ErrorAction SilentlyContinue
Get-Command curl -All -ErrorAction SilentlyContinue
Get-Command python -All -ErrorAction SilentlyContinue
~~~

Record not just expected output, but also **executable path, function/alias, version, and flags** whenever relevant to the bug.

### 15.2. Never "fix" by installing missing packages onto a production runner

If a command is missing, verify whether the workflow is intentionally supposed to require it. In an MRE, use an authorized test runner/container or substitute an already-provisioned binary. Ad-hoc installs in production mutate the baseline and introduce unpinned dependencies.

## 16. Encoding, BOM, CRLF, and bytes: preserve the exact failing data

Text files that look identical in an editor can hold completely different byte sequences:

- UTF-8 without BOM.
- UTF-8 with BOM.
- UTF-16LE with BOM.
- CRLF instead of LF.
- Missing trailing newline.
- Legacy encoding / code page bytes.

When creating an MRE for a parsing bug, keep a **small fixture with the exact failing byte sequence**, rather than retyping the text in an editor that might silently normalize encoding.

### 16.1. Compare byte-level content, not visual rendering

~~~bash
# Run on a lab file you created using available tools:
# od -An -tx1 ./fixture.txt
# wc -c < ./fixture.txt
~~~

To prove two fixtures match, compute hashes with known tools, keeping in mind **matching hashes do not replace provenance verification** in security contexts.

### 16.2. Generating CRLF fixtures in a lab workspace

~~~bash
# Only in a lab workspace without conflicting filenames:
printf 'a,b\r\n1,2\r\n' > ./crlf-fixture.csv
printf 'a,b\n1,2\n'   > ./lf-fixture.csv
~~~

Identical two-line logical text, different bytes. Bash <code>read</code> strips LF newlines; with CRLF, variables may retain a trailing CR character. Do not "fix" by stripping CR globally before verifying whether the real parser depends on it.

### 16.3. An MRE must preserve empty inputs and final newlines

~~~bash
# Inside a lab workspace:
printf '' > ./empty.txt
printf 'alpha' > ./no-final-lf.txt
printf 'alpha\n' > ./with-final-lf.txt
~~~

A <code>while read</code> loop can skip the last line when the file lacks a trailing newline and the script omits <code>|| [[ -n $line ]]</code>. Investigators often accidentally erase this bug when hand-authoring a new fixture.

### 16.4. PowerShell and BOM behavior differ by edition

Windows PowerShell 5.1 and PowerShell 7.x differ in default read/write encodings across <code>Out-File</code>, redirection, <code>Set-Content</code>, and <code>Export-Csv</code>. Never assume "both are UTF-8" without checking BOM behavior.

For a portable MRE, use explicit .NET encoding APIs:

~~~powershell
# Use a dedicated filename in your test workspace; never overwrite real files.
$encoding = New-Object System.Text.UTF8Encoding($false)
[IO.File]::WriteAllText($path, 'Tiếng Việt', $encoding)
~~~

This assumes <code>$path</code> points to a learner-owned test file. Note that a **<code>.ps1</code> source file containing Unicode literals** in Windows PowerShell 5.1 may itself need a BOM for the engine to decode the script accurately, even when data output must be BOM-less.

## 17. Locale, timezone, and sort order: same data, different outcome

Locale affects text collation, sorting, case folding, regex character classes, and number/date formatting. Timezone affects timestamps and scheduling. Never force <code>LANG=C</code> server-wide to "fix" an issue.

### 17.1. A Bash subcommand locale experiment

~~~bash
# Compare when the environment supports both locales.
printf 'a\nZ\nz\n' | LC_ALL=C sort
~~~

<code>LC_ALL=C</code> applies only to that single command here; it checks whether deterministic C-locale sorting differs from baseline. If another locale isn't installed, do not treat "locale not found" as proof of business-logic failure.

### 17.2. Never compare timestamps as localized text strings

~~~powershell
# Read-only; does not change timezone:
[pscustomobject]@{
    Culture = (Get-Culture).Name
    Zone    = [TimeZoneInfo]::Local.Id
    UtcNow  = [DateTimeOffset]::UtcNow.ToString('o')
}
~~~

When fixtures need timestamps, use UTC or explicit offset timestamps formatted per schema. Changing timezone and locale simultaneously hides which factor affected the parser.

### 17.3. Locale environment variables have precedence rules

On Unix, <code>LC_ALL</code>, individual <code>LC_*</code> variables, and <code>LANG</code> follow strict precedence. Record the effective locale resolved in the child process rather than just assuming an exported parent <code>LANG</code> took effect.

## 18. Identity, permissions, and filesystem semantics

Tasks running as root, a service account, an unprivileged user, a container UID, or a Windows scheduled-task token may have differing resource access. **The investigator's interactive account is not necessarily the failing job's account.**

### 18.1. Inspecting identity and permissions within authorized scope

~~~bash
id
pwd -P
# Only for paths you are permitted to inspect:
# ls -ld -- ./fixtures
# ls -l -- ./fixtures/input.txt
~~~

~~~powershell
[pscustomobject]@{
    WorkingDirectory = (Get-Location).Path
    IdentityName     = [Environment]::UserName
    InputExists      = Test-Path -LiteralPath './fixtures/input.txt'
}
~~~

Windows <code>[Environment]::UserName</code> gives an account name, which is insufficient on its own to capture full token privileges, UAC elevation, domain groups, or effective ACL access. On Linux, <code>id</code> inside a container may differ from host accounts.

### 18.2. Never "elevate privileges to test"

If running <code>sudo</code> or PowerShell as Administrator makes a failure vanish, permissions are likely involved—yet that **does not prove root/admin is the right fix**. Check permitted paths, owner/ACL, working directory, and minimal required permissions inside a sandbox/fixture using the intended identity.

### 18.3. Distinguish permission failures from file non-existence

<code>No such file or directory</code> can also result from a missing shebang interpreter, missing dynamic loader, inaccessible parent directory, or a trailing CR in a path. Do not create an empty dummy file with the same name and claim a fix.

### 18.4. Filesystem case sensitivity and symlinks

Windows, Linux, and macOS handle case sensitivity, symlinks/reparse points, permissions, and mounts differently. Code accessing <code>Data.JSON</code> on a case-insensitive filesystem fails on a Linux runner when the file is named <code>data.json</code>. An MRE must preserve actual filename casing.

Symlinks can change relative resolution or ownership. Do not inspect only the leaf file; when security matters, verify the entire path chain and trust boundaries.

## 19. Process trees, signals, exit status, and cleanup

When a script spawns child processes, keeping only the final command in an MRE can strip away the exact bug:

- Parent exits while a child holds stdout open.
- Job scheduler cancels parent while descendants stay alive.
- Foreground/background processes receive different signals depending on TTY attachment.
- A cleanup trap runs on one exit path yet not on SIGKILL or a crash.
- Logging or cleanup after the main command overwrites its exit code.
- A lingering process holds an open file handle, blocking rename/delete on Windows.

### 19.1. Observing processes within authorized scope

~~~bash
# Inspect current shell process metadata:
printf 'PID=%s PPID=%s\n' "$$" "$PPID"
# When ps is available:
# ps -o pid,ppid,pgid,sid,stat,command -p "$$"
~~~

~~~powershell
# Inspect current process only:
Get-Process -Id $PID |
    Select-Object Id, ProcessName, StartTime
~~~

PIDs are ephemeral and reused by the OS. Never kill processes outside your fixture by generic process name.

### 19.2. Timeouts may stop only the caller, not the remote task

If CI times out local <code>ssh</code>, the remote task may already have produced side effects or continue running depending on server/shell/PTY/lifecycle. A timeout MRE should record **remote state as well**, using job IDs and valid cancellation policies for privileged jobs.

### 19.3. Observe cleanup as its own step

Bash <code>trap EXIT</code> and PowerShell <code>finally</code> clean up on normal/handled exit paths, yet **do not execute under SIGKILL, host crashes, or forced termination**. Never test against real resources; use lab-created temporary files.

## 20. Timing, concurrency, and races: "shrinking" can sometimes erase the bug

A race condition may require:

- Two jobs writing the same output path simultaneously.
- A producer writing while a consumer reads.
- Multiple workers creating identically named temp files.
- Stale lock/state files left by an earlier run.
- Network latency or slow storage.
- OS scheduling interleaving operations.

Reducing to one process and one record can erase the **race condition**, without proving the underlying bug is absent.

### 20.1. Step concurrency down gradually

Instead of launching 100 jobs at once, test 1, 2, 4, and 8 (within safe limits) with consistent fixtures/schema. Record attempt counts, timeouts, failures, and run IDs.

A shifting failure rate as concurrency rises is a **signal**, not identification of the shared resource. Inspect ownership, atomicity, temp file naming, locking, transaction semantics, and retry behavior.

### 20.2. Never rely on `sleep` as primary synchronization

Adding <code>sleep 2</code> can make failures rarer without providing mutual exclusion. If a race occurs when multiple processes check-then-write a file, you need atomic operations, locks, version preconditions, or proper queueing/idempotency.

### 20.3. Maintain a repeatable initial state

Concurrency fixtures need isolated per-run workspaces, controlled resets between trials, and no shared system temp directories. If multiple processes touch one file, that file must live in a learner-owned lab directory with proper cleanup.

## 21. External services and networks: what to mock vs keep real

A production API call can fail due to DNS, proxies, TLS trust, auth, rate limits, response schemas, or timeouts. A good MRE aims to **separate application logic from remote environment failures**, though a mock cannot always replace a real endpoint.

### 21.1. Three levels of fidelity

| Level | Setup | Valid conclusions |
| --- | --- | --- |
| Pure local fixture | Sample JSON file/response, no network | Parser/logic independent of network |
| Local fake service | Sandbox fake server with fixed contract | Client protocol, timeouts, basic response handling |
| Approved staging endpoint | Near-production service with isolated data/credentials | Real interaction in a controlled environment |

If the failure occurs only behind an enterprise proxy or real certificate chain, a local fake HTTP server will not prove the cause. Preserve the **exact triggering attribute** in an authorized staging environment without harvesting production tokens.

### 21.2. Never bypass host identity checks to "remove the network"

If SSH/TLS verification fails, never disable certificate or host-key checking just to get an MRE passing. That strips a core security boundary and normalizes an unsafe workaround. Use valid test certificates/host keys provisioned for the lab.

### 21.3. Keep secrets out of MREs

Real API tokens are unnecessary for quoting, JSON parsing, or PATH issues. Substitute fake tokens matching required length/characters when testing parsers; if real authentication is required, use scoped test credentials and never log values.

## 22. PowerShell: reproducing in a child engine without profile interference

PowerShell 5.1 (<code>powershell.exe</code>) and PowerShell 7+ (<code>pwsh</code>/<code>pwsh.exe</code>) can run side-by-side on Windows yet differ in .NET runtime, profile paths, modules, default encodings, and native argument passing.

### 22.1. Verifying the real engine in a subprocess

~~~powershell
# Only when the corresponding engine is installed:
# powershell.exe -NoProfile -NonInteractive -Command '$PSVersionTable.PSVersion.ToString()'
# pwsh.exe       -NoProfile -NonInteractive -Command '$PSVersionTable.PSVersion.ToString()'
~~~

<code>-NoProfile</code> skips PowerShell startup profiles; <code>-NonInteractive</code> rejects certain interactive prompts. Neither **creates an empty environment**, alters process privileges, or ensures the script has no DLL, module, or cwd dependencies.

**MRE workflow:**

1. Record the failing PowerShell edition and version.
2. Launch the exact installed executable rather than just opening a Windows Terminal tab.
3. Run both W and F with <code>-NoProfile -NonInteractive</code> to isolate profile effects.
4. Record <code>PSModulePath</code> and actually loaded modules.
5. Rerun with identical input and cwd.
6. If behavior changes, reintroduce profile/module dependencies one by one in separate tests.

### 22.2. Collect only diagnostic environment facts

~~~powershell
[pscustomobject]@{
    Edition        = $PSVersionTable.PSEdition
    Version        = $PSVersionTable.PSVersion.ToString()
    WorkingDir     = (Get-Location).Path
    HomePresent    = -not [string]::IsNullOrEmpty($env:HOME)
    ProgramPresent = [bool](Get-Command git -ErrorAction SilentlyContinue)
}
~~~

On Windows, <code>USERPROFILE</code> and other variables fulfill roles similar to <code>HOME</code> depending on the tool; do not try to make systems uniform by mutating <code>HOME</code> across your live session.

### 22.3. Isolated child environment in PowerShell

Subprocesses inherit environment from their launcher. .NET's <code>System.Diagnostics.ProcessStartInfo</code> lets you configure a child environment when <code>UseShellExecute</code> is false depending on API/version.

**However**, wiping the entire environment before launching native Windows programs drops <code>SystemRoot</code>, <code>TEMP</code>, certificate/user paths, and runtime essentials. Understand those dependencies and minimize environments only inside a test sandbox, never on privileged production processes.

A simpler, lower-risk approach is **launching the exact script file in a child `pwsh`**, pinning input paths and version, and controlling environment at the CI/container/job-runner level. If variable-by-variable reduction is needed, use a runner/launcher with an explicit environment map and reviewed fixtures instead of mutating your interactive <code>$env:</code>.

### 22.4. Native executable failures in PowerShell

~~~powershell
# Windows-only demo: cmd.exe returns a fixed exit code.
# Inside a lab PowerShell session:
& cmd.exe /d /c exit /b 7
$rc = $LASTEXITCODE
Write-Output "Native exit code: $rc"
~~~

<code>$LASTEXITCODE</code> holds the numeric exit code of the last invoked native executable; <code>$?</code> is the Boolean execution status of the last statement/pipeline. For cmdlets, non-terminating errors follow <code>-ErrorAction</code>/<code>$ErrorActionPreference</code>.

An MRE capturing error text without the numeric exit code can miss why CI reported success or failure wrongly.

## 23. Windows CMD/batch: `/d`, `setlocal`, percent expansion, and `ERRORLEVEL`

CMD has a completely different interpreter model from PowerShell. A batch file may work interactively yet fail in Task Scheduler due to cwd, account, PATH, delayed expansion, file encoding, or AutoRun.

### 23.1. `/d` removes one startup source

~~~bat
rem Windows CMD illustration only:
cmd.exe /d /c "echo Child CMD started"
~~~

In CMD, <code>/d</code> skips AutoRun registry commands, yet **does not strip inherited environment, native search paths, or user permissions**.

### 23.2. `setlocal` is not `env -i`

~~~bat
@echo off
setlocal
set "LESSON_MODE=check"
echo Mode=%LESSON_MODE%
endlocal
~~~

<code>setlocal</code> scopes environment changes inside a batch file so they revert on <code>endlocal</code>. It **does not strip inherited variables** like launching a child with a minimal environment.

### 23.3. Early percent expansion inside parenthesized blocks

~~~bat
@echo off
setlocal
set "RESULT=old"
(
    set "RESULT=new"
    echo Inside block percent expansion: %RESULT%
)
endlocal
~~~

Because CMD expands <code>%RESULT%</code> when parsing the entire parenthesized block, it can appear as if "changing the variable had no effect". Delayed expansion <code>!RESULT!</code> evaluates later, though it interacts with exclamation marks in data.

A CMD MRE must preserve the **exact block structure and expansion mode** rather than flattening lines and erasing the parser trigger.

### 23.4. Capturing `ERRORLEVEL` at the exact right moment

~~~bat
@echo off
setlocal
cmd.exe /d /c exit /b 7
set "RC=%ERRORLEVEL%"
echo Native exit code: %RC%
endlocal & exit /b %RC%
~~~

This pattern applies to top-level standalone batch scripts; capture <code>RC</code> immediately after the command before another statement overwrites it. Inside parenthesized blocks, account for percent expansion. Avoid using <code>IF ERRORLEVEL 7</code> as an equality test **for exactly 7**: in CMD it tests threshold <code>≥7</code>.

## 24. SSH: MREs must specify local shell, remote shell, PTY, and environment

With SSH, failures can arise at several layers:

~~~text
Local Bash/PowerShell/CMD
    -> SSH client, host-key verification, user authentication
    -> SSH server, remote shell/exec mode
    -> remote PATH/cwd/permissions/stdin
    -> SSH channel/stdout/stderr/exit
~~~

### 24.1. Interactive shells and remote exec commands have different startup contracts

~~~bash
# Illustration only for an authorized host; do not run on unverified hosts.
# ssh student@example-host
# ssh -n -T student@example-host 'command -v example-tool'
~~~

The first opens an interactive shell; the second issues an exec request without a PTY and with different startup/PATH behavior. If a tool appears only in an interactive login shell, write an MRE comparing remote commands with explicit full paths and environments instead of adding <code>-t</code> as a "fix".

### 24.2. `-n` fits only when the remote command reads no stdin

In Bash:

~~~bash
# For remote commands needing no stdin, -n stops SSH from draining the loop's stdin:
# while IFS= read -r host; do
#     ssh -n -T "$host" '/usr/bin/true'
# done < hosts.txt
~~~

If the remote program expects streamed local data over stdin, <code>-n</code> blocks that input. Preserve the exact stdin contract in your MRE.

### 24.3. Never disable host-key verification for an MRE

If an SSH command fails because the host key is unverified, do not pass <code>StrictHostKeyChecking=no</code> or blindly edit `known_hosts`. Test against an authorized host with provisioned trust; report unexpected production host-key failures to owners.

### 24.4. Exit code 255 alone does not classify the error

OpenSSH commonly exits 255 for client/transport/authentication failures, yet a remote application can also return 255. An MRE must distinguish whether the remote command even started, where output originated, and what authorized logs show—never jump straight to "network failure" from exit code alone.

## 25. CI, cron, systemd, and Task Scheduler: preserve launcher context

An interactive terminal MRE can fail to reproduce CI errors if it omits:

- Service account or runner identity.
- Startup shell / noninteractive mode.
- Checkout workspace / cwd.
- PATH / module paths / tool versions.
- Secrets provider and permissions.
- stdin / TTY / headless behavior.
- Launcher- or workflow-injected environment variables.
- Timeout / cancellation / retry / overlap policies.

### 25.1. Two reproduction strategies

**Inside a test runner:** use the same container image/toolchain, workflow step, and account role with synthetic fixtures, test credentials, and minimal permissions. Pro: faithful to production; con: requires runner setup.

**Outside the runner:** emulate each attribute via child processes with explicit env/cwd/streams. Pro: fast and low-impact; con: cannot replicate every scheduler, sandbox, or credential-provider detail.

### 25.2. Never replace job logs with a terminal screenshot

Terminal colors, prompts, current directory, and personal aliases may not exist in CI. An MRE should supply the actual command line, sanitized environment facts, stdout/stderr/exit status, artifact/schema, runtime versions, and job launcher details so it works headlessly.

### 25.3. Schedulers can alter cwd and account

- Cron provides a minimal environment and differs from interactive startup.
- systemd services define dedicated <code>WorkingDirectory</code>, <code>Environment</code>, <code>EnvironmentFile</code>, and user policies.
- Windows Task Scheduler sets <code>Program/script</code>, <code>Arguments</code>, <code>Start in</code>, and logon type/token.
- CI defines workflow-specific working directories, images/toolchains, secret injection, and job isolation.

For cwd-related MREs, **match the launcher or document clearly how it is simulated**. Never alter system service definitions just to "minimize the environment" without authorization.

## 26. Containers and sandboxes: small environments do not automatically mirror production

Containers pin images, tool versions, and filesystem layout, yet introduce differences of their own:

- User/UID/GID and bind-mount ownership.
- Default cwd, entrypoint, environment, and available shells.
- Network namespaces, proxies, and DNS.
- Volumes/bind mounts, read-only root filesystems, and tmpfs.
- Platform architecture, libc, CPU limits, and signal handling.
- TTY flags, stdin attachment, and resource limits.

### 26.1. Use pinned images, not floating `latest` tags

A container MRE referencing <code>latest</code> can break when the image updates. Record the **image digest/version, toolchain, and exact run flags**. Never pull untrusted images and run them with host mounts or `--privileged` to test.

### 26.2. Diagram of an isolated test setup

~~~mermaid
flowchart TD
    A["Small secret-free fixture"] --> B["Test runner/container"]
    B --> C["Pinned image + OS/runtime"]
    B --> D["Explicit working directory + mounts"]
    B --> E["Environment allowlist"]
    B --> F["stdin/stdout/stderr + no TTY if needed"]
    C --> G["Run same command"]
    D --> G
    E --> G
    F --> G
    G --> H["Status + sanitized artifacts + hash/schema"]
~~~

### 26.3. Containers still do not isolate every variable

A container can still depend on host kernel behavior, CPU architecture, mounts, Docker/Podman runtime details, external networks, and clock drift. If an issue occurs only on a production kernel or filesystem, a container MRE elsewhere may not trigger it. Document **model limitations** so maintainers do not over-generalize.

## 27. Systematic investigation: one variable at a time, bisection, and delta debugging

Consider a set of factors <code>E</code> covering code steps, environment variables, startup files, and tool flags. The goal is to find a small subset <code>E'</code> that still reproduces the bug.

### 27.1. Stepwise reduction procedure

1. Run baseline F and confirm the failure condition.
2. Remove exactly one component or change one variable to a control value.
3. Rerun with equivalent fixture and initial state.
4. If the failure persists, keep the reduction; if it vanishes, restore that piece and flag it as a candidate cause.
5. Record outcome, versions, exit status, and run count.
6. Repeat until remaining pieces are all required or further reduction costs more than it helps.
7. Verify the minimal repro on a second matching environment if feasible.

### 27.2. Bisecting when many factors exist

If a script has 32 independent steps, dropping them one by one is slow. You can drop half the set, see whether the bug remains, and keep bisecting—this is the core idea of **delta debugging**. Apply it only while preserving preconditions: dropping a step that creates a fixture so the reader fails with a brand-new missing-file error is **not** reproducing your bug.

### 27.3. Track failure signatures to avoid chasing new bugs

Suppose removing a step leaves the script exiting nonzero, yet now from <code>file not found</code> instead of <code>unexpected token</code>. Claiming "still reproduces" is wrong because the failure mode changed.

Every experiment must match the **failure signature**: error type, exit code, normalized message, timing, artifacts, and preconditions—never merely checking <code>exit != 0</code>.

### 27.4. Probabilistic bugs require repeated trials during bisection

If a failure triggers 10% of the time, one clean pass does not absolve a variable. Run a bounded, deliberate sample size and log the observed failure rate. If sampling is infeasible, report uncertainty rather than pretending an isolated pass proves innocence.

### 27.5. An MRE need not strip away every component

A minimal repro may still legitimately require two processes, one Unicode fixture, and one environment variable. Never sacrifice real interacting causes just to shrink line count. **Small enough to explain clearly** beats "tiny yet no longer valid".

## 28. Keeping experiment logs and writing a handoff-ready MRE report

An MRE is more than a code snippet—it is a **complete information package** letting someone else reproduce the bug without guessing hidden dependencies.

### 28.1. Concise structured experiment log

| Run | Single factor changed | Preserved baseline conditions | Result | Working conclusion |
| --- | --- | --- | --- | --- |
| B0 | Baseline | W: interactive terminal | PASS | Working baseline exists |
| F0 | Launcher | CI noninteractive | FAIL: 127 | Environment difference exists |
| F1 | Tool path | CI, absolute executable | PASS | Suspect command resolution |
| F2 | PATH entry | CI, targeted PATH directory added | PASS | Can pin toolchain explicitly |
| F3 | Profile disabled | Local child, same input | FAIL: 127 | Profile/PATH implicated |

These rows are **illustrative sample entries**, not measurements from a real machine. Record actual sanitized versions/tool paths alongside experiments that ruled out hypotheses.

### 28.2. Report template ready for handoff

~~~text
Title:
  Bash noninteractive fails to locate sample-tool when launched from CI.

Expected:
  Exit code 0; stdout is one JSON object.

Actual:
  Exit code 127; stderr says command not found.

Scope:
  Reproduced with harmless input fixture, no credentials/network.

Environment:
  OS: Linux (distribution/version, architecture if relevant)
  Shell: /bin/bash (version)
  Launcher: CI noninteractive job
  Working directory: /workspace/demo (sanitized)
  PATH fact: sample-tool directory absent
  stdin TTY: no; stdout TTY: no
  Toolchain: version pinned in working environment

Minimal steps:
  1. Prepare sample fixture in isolated workspace.
  2. Invoke child process with specified PATH/cwd.
  3. Run exactly the shown command.
  4. Capture status/stdout/stderr independently.

Evidence:
  Baseline vs reduced experiment table
  Expected/actual files, sizes and hashes when needed

Suspected cause:
  Tool path not provisioned for CI launcher.

Not yet established:
  Whether another tool version would behave identically.
~~~

Where an element is unknown, write **"unknown"** rather than guessing. Good reports clearly separate **observations**, **hypotheses**, and **verified conclusions**.

### 28.3. Never publish secrets inside an MRE

Never attach:

- Raw environment dumps containing tokens or passwords.
- SSH private keys, cloud credentials, cookies, or API keys.
- Full logs holding PII or customer file contents.
- Hostnames, IPs, repository URLs, or internal paths unnecessary to prove the bug.
- Unvetted crash dumps or core dumps.

When masking secrets with placeholders, preserve **reproduction-relevant traits** (such as length, escaping, spaces, or quotes). If a bug triggers exclusively on sensitive data that cannot be shared, document the redaction steps and note what cannot be disclosed.

### 28.4. Turning the MRE into a regression test

A regression test should:

1. Create fixtures/state in an isolated workspace.
2. Invoke the exact contracted interpreter/executable version.
3. Assert exit code, stdout/stderr, and artifact/schema.
4. Clean up test-created resources even on error paths.
5. Avoid depending on internet, timezone, terminal, or current user unless explicitly part of the contract.
6. Run after the fix locally and on the target CI runner.
7. Document the prior failure condition to guard against regressions.

Saving an MRE alone does not produce an automated test. You need **assertions** distinguishing the real regression from unrelated setup failures such as missing fixtures.

## 29. Case study A — Script finds a tool manually yet fails in cron/CI

### 29.1. Initial situation

A Bash script uses:

~~~bash
#!/usr/bin/env bash

report-tool --format json > ./output.json
~~~

In a developer's terminal it works. In CI, stderr prints <code>report-tool: command not found</code> and the exit code reflects command-lookup failure (in Bash, 127 is the standard code when a command is not found).

### 29.2. Form controlled hypotheses

- H1: CI's PATH omits the directory holding <code>report-tool</code>.
- H2: CI uses a different shell than Bash and misparses the script.
- H3: Cwd differs, causing an unexpected output path.
- H4: The binary exists in CI yet has wrong architecture/interpreter or lacks execute permissions.

Do not fix all four simultaneously. Start with read-only checks and fixtures.

### 29.3. First reduction: isolate command resolution only

~~~bash
#!/usr/bin/env bash

if command -v report-tool >/dev/null 2>&1; then
    printf 'Tool resolved\n'
else
    printf 'Tool not found in PATH\n' >&2
    exit 127
fi
~~~

If this MRE still reports not found in CI, the fault lies in lookup/config at the observed level. **It does not prove the tool can execute**, since <code>command -v</code> tests lookup only.

### 29.4. Second reduction: invoke via approved full path

Test the exact version/path from the managed toolchain:

~~~bash
# ILLUSTRATION: only if the executable is provisioned.
# /opt/approved/bin/report-tool --version
~~~

If the full path works while the bare name fails, you have strong evidence of a PATH/resolution issue. If the full path still fails with missing interpreter, shared library, permissions, or binary architecture errors, update hypotheses from the actual error message.

### 29.5. Verify cwd independently

Once the tool runs, <code>./output.json</code> can still land in a different cwd in CI versus a developer terminal. Write outputs inside the CI-designated workspace rather than system directories. When checking paths, validate file existence and JSON schema, not just exit 0.

### 29.6. Fix to match the contract

- Pin runtime and tool versions.
- Declare PATH explicitly in the job or use a trusted absolute executable path.
- Set working directory and output path explicitly.
- Never rely on interactive profiles or aliases.
- Test noninteractive execution and parser output.
- Never add <code>sudo</code> or make system PATH world-writable to "solve" command lookup.

**Lesson:** a 5–10 line MRE suffices to demonstrate **launcher PATH effects**, while the final regression test must run the real tool on a safe fixture to verify business output.

## 30. Case study B — Identical CSV file behaves differently on Linux vs Windows pipelines

### 30.1. Observation

A developer uses a Windows editor to create a two-line CSV. Under Bash on Linux, a CI parser reads an unexpected character in the last field or a string comparison fails:

~~~text
name,mode
alpha,check
~~~

Visually it looks normal, yet the actual file may use **CRLF**. Certain Windows PowerShell workflows also write a BOM or UTF-16LE depending on cmdlet/version.

### 30.2. Reduce along the input dimension

Replace a 20 MB file with two 2-line fixtures in a workspace:

~~~bash
printf 'name,mode\r\nalpha,check\r\n' > ./case-crlf.csv
printf 'name,mode\nalpha,check\n' > ./case-lf.csv
~~~

Hold parser, shell, cwd, and locale constant; vary only the input file. If the failure occurs with CRLF and vanishes with LF, you have a newline signal.

### 30.3. Prove the byte difference

~~~bash
# Run on the fixtures you created:
od -An -tx1 ./case-crlf.csv
od -An -tx1 ./case-lf.csv
~~~

Under CRLF, each record ends with hex bytes <code>0d 0a</code>; under LF, it ends with <code>0a</code>. When parsed with Bash <code>read</code>, a CR character remains attached to the variable.

### 30.4. Isolate encoding as a separate factor

Next, generate a UTF-8 fixture with a BOM using the appropriate API and compare against no-BOM. Do not convert CRLF to LF and UTF-16 to UTF-8 at the same time. For PowerShell 5.1/7, compare <code>Out-File</code>/<code>Set-Content</code> behavior on the target version rather than relying on Notepad.

### 30.5. Conclusion and fix

If CRLF causes the bug, fix according to the input parser contract: normalize during ingestion under an approved rule, or make the parser support CRLF cleanly. If BOM/encoding is at fault, specify explicit decoders/writers. Keep the original malformed fixture in regression tests rather than testing only clean LF fixtures.

**Lesson:** "same visible text" does not mean "same bytes". A byte-preserving MRE prevents confusing encoding bugs with shell quoting errors.

## 31. Case study C — PowerShell catches config errors visually yet CI reports success

### 31.1. Situation

A PowerShell script calls a native tool to validate a file:

~~~powershell
# Structural illustration only:
# & some-native-validator.exe --input './fixture.json'
# Write-Output 'Completed'
~~~

In a Windows PowerShell terminal, a human sees an error line from the tool. Yet CI only sees <code>Completed</code> and marks the step green even though the native validator returned a nonzero exit code.

### 31.2. Reduce down to exit-status propagation

In PowerShell on Windows:

~~~powershell
& cmd.exe /d /c exit /b 7
$nativeCode = $LASTEXITCODE

[pscustomobject]@{
    NativeExitCode = $nativeCode
    IsSuccess      = ($nativeCode -eq 0)
}
~~~

**Expected:** the native exit code is 7. For CI to register failure, the script must **propagate the nonzero exit status at process exit** or throw a terminating error per launcher contract; printing "Completed" is not a completion status signal.

### 31.3. Check related pitfalls

- <code>$LASTEXITCODE</code> can be stale if a native tool was not just invoked.
- <code>$?</code> is only PowerShell's Boolean success indicator.
- Non-terminating cmdlet errors follow different rules from native exit codes.
- Native argument passing differs between Windows PowerShell 5.1 and PowerShell 7.3+.
- Output encoding and BOM can alter artifacts.
- CI runners may execute <code>pwsh</code> rather than <code>powershell.exe</code>.

### 31.4. Separate status propagation from business payload

A clean MRE demonstrates: (a) native process returns 7; (b) wrapper captures 7; (c) job process exits nonzero per contract. Only afterward reintroduce the real validator with a small fixture and pinned version.

**Lesson:** when a wrapper hides failures, minimizing down to a dummy native command returning a fixed exit code isolates the **exit-code propagation layer** without running the whole business workflow.

## 32. Case study D — Failure appears only when two jobs run near each other

### 32.1. Situation

A script creates <code>./tmp/result.txt</code> and moves it to <code>./report.txt</code>. When two scheduled jobs launch simultaneously sharing a working directory, each works alone, yet concurrent runs occasionally corrupt output or fail.

### 32.2. Reduce while preserving the race condition

Do not delete the second job when building the MRE, as concurrency is part of the trigger. Replace:

- Real input with two small fixtures.
- Shared production workspace with an explicitly owned lab directory.
- Heavy processing with harmless file writes.
- Real scheduler with two child processes in a sandbox.
- Output path with a dedicated lab filename.

### 32.3. Variable-by-variable tests

1. Run sequentially twice on the same fixture; record status/artifacts.
2. Run **two** instances concurrently inside the lab directory.
3. Keep concurrency, giving each run a private temp directory.
4. With separate temp dirs, verify whether the final output path is still shared.
5. Test application-supported serialization/locking rather than using <code>sleep</code> as a lock.
6. Run enough trials to observe failure rates and document conditions.

### 32.4. When only one shared resource triggers the fault

If separating temp paths removes the error while keeping a shared final output path still fails, analyze **both shared areas** separately. A test case may require both a writer and a reader to sustain the failure signature.

### 32.5. Principled remediation

Job-specific workspaces, atomic publication, locks/version preconditions, and idempotency apply depending on requirements. Never assume renaming temp files solves the race if both jobs still overwrite the same final destination without coordination.

**Lesson:** a concurrency MRE may be longer than a parser-bug MRE because it must retain at least **two actors and shared state**.

## 33. Quick triage table: symptom → first reduction

| Symptom | First reduction to try | Avoid doing prematurely |
| --- | --- | --- |
| Works interactively, fails in cron | Compare PATH, cwd, and shell mode | Sourcing personal startup profiles |
| Fails only in Linux CI | Pin interpreter/tool versions, shrink input fixture | Installing tools via `sudo` on shared runners |
| Works in PowerShell 5.1, fails in 7 | Compare edition, native args, modules, BOM | Rewriting all syntax at once |
| <code>command not found</code> | Test verified full executable path | Editing machine PATH haphazardly |
| File not found | Compare cwd, script root, and absolute path | Creating dummy files in system dirs |
| <code>Permission denied</code> | Check identity/ACL/mode/ownership | Running as admin/root to "fix" |
| <code>bad interpreter</code> | Inspect shebang bytes, CRLF, and interpreter path | Running `chmod 777` |
| Script prompts in CI | Test stdin EOF / no TTY in a child process | Piping <code>yes</code> into dangerous actions |
| Job hangs | Separate auth, stdin, network, child handles | Adding infinite sleeps |
| JSON parser fails | Keep stdout/stderr separate; inspect schema/bytes | Merging <code>2>&1</code> into JSON |
| Output changes when redirected | Check TTY, buffering, ANSI/progress output | Forcing a PTY to "look like a terminal" |
| Fails only in a pipeline | Test stages individually; capture `PIPESTATUS` | Reading only the final stage exit code |
| Garbled characters in output file | Inspect BOM/CRLF/encoding/locale | Overwriting via an editor copy |
| Text matches visually yet hash differs | Compare raw bytes/EOL | Claiming corruption without measuring |
| Fails only with spaces in names | Preserve exact argument boundaries | Using `eval`/`Invoke-Expression` |
| Command misbehaves on Windows | Check aliases, native binaries, CMD parsing | Copying Bash syntax straight into CMD |
| Job says success yet artifact missing | Check exit code and artifact schema | Trusting a printed "Completed" line |
| Fails only over SSH | Separate local/remote shell, PTY/stdin/PATH | Disabling host-key checks |
| Works in container, fails on host | Compare filesystem mounts/UID/runtime | Running `--privileged` containers to test |
| Passes alone, fails in suite | Check shared state, env leakage, execution order | Skipping "flaky" tests |
| Fails 1/20 runs | Run bounded trials; measure rate/concurrency | Declaring fixed after one pass |
| Works when profile is loaded | Identify exact variable/module from profile | Copying entire personal profile to prod |
| Native emits stderr text yet exits 0 | Check tool contract and exit code | Treating all stderr text as failure |
| Wrapper masks native nonzero code | Capture `$LASTEXITCODE` or `$?` immediately | Parsing English log strings only |
| Concurrent jobs overwrite each other | Compare sequential vs concurrent; isolate tmp paths | Using `sleep` as synchronization |
| Retries duplicate records | Build fixture with idempotency key/state | Blindly retrying in production |
| Changing PATH works around bug unreliably | Pin tool path/version and verify directory trust | Letting privileged jobs read user-writable PATHs |
| Bug vanishes after "simplification" | Restore the last removed precondition | Submitting a sample that no longer fails |

### 33.1. Catching new errors introduced during reduction

If the initial failure was <code>invalid UTF-8</code> and stripping a step makes it fail with <code>command not found</code>, that is **a new bug**, not proof the original bug still triggers. A valid MRE preserves the **failure signature**.

### 33.2. Safety is a reduction criterion

Experiments removing credentials or admin permissions can sometimes make reproduction impossible; the proper response is building a test environment with **functionally equivalent permissions**, never copying production secrets. When safe reproduction is impossible, document the gap and use authorized telemetry/logs.

## 34. Hands-on labs: controlled environment minimization

These exercises favor **read-only commands or self-created synthetic data** requiring no network, root, or system changes. Perform only exercises compatible with your available OS/shell. Each lab states goal, setup, and expected observation.

### 34.1. Lab A — Distinguish shell mode from TTY

~~~bash
printf 'flags=%s\n' "$-"
if [ -t 0 ]; then printf 'stdin=tty\n'; else printf 'stdin=not-tty\n'; fi
if [ -t 1 ]; then printf 'stdout=tty\n'; else printf 'stdout=not-tty\n'; fi
~~~

**Observe:** run interactively in a terminal, then put the exact snippet in a Bash script executed from a terminal, and again with stdout redirected. **Expected insight:** interactive flags and per-stream TTY status are independent; never treat them as identical.

### 34.2. Lab B — Clean child environment with targeted PATH

~~~bash
env -i PATH=/usr/bin:/bin HOME=/tmp LANG=C /bin/sh -c '
    printf "Child PATH=%s\n" "$PATH"
    printf "Child HOME=%s\n" "$HOME"
'
~~~

**Expected:** the child sees only supplied variables (plus runtime defaults); the parent shell stays unchanged. This is env minimization, not full process isolation.

### 34.3. Lab C — Compare command resolution

~~~bash
type -a printf
command -v printf
~~~

**Question:** is <code>printf</code> a builtin, alias/function, or external executable? **Answer:** depends on the shell and environment; verify actual resolution rather than guessing from the command name.

### 34.4. Lab D — Cwd inside a subshell

~~~bash
printf 'Before: %s\n' "$PWD"
(
    cd /tmp || exit 2
    printf 'Inside: %s\n' "$PWD"
)
printf 'After: %s\n' "$PWD"
~~~

**Expected:** caller cwd stays unchanged. If a script assumes <code>./config.json</code> sits alongside it, test from another cwd and compare against script-root resolution.

### 34.5. Lab E — `bash --noprofile --norc` and `-c`

~~~bash
# If /bin/bash exists:
env -i PATH=/usr/bin:/bin HOME=/tmp /bin/bash --noprofile --norc -c '
    case $- in *i*) echo interactive ;; *) echo noninteractive ;; esac
'
~~~

**Expected:** the noninteractive child skips interactive startup files yet retains caller OS filesystem access and user identity. Never call this a sandbox or assume every shell/version suppresses all startup hooks.

### 34.6. Lab F — One argument or two?

~~~bash
f() {
    printf 'count=%s\n' "$#"
    printf 'arg=<%s>\n' "$@"
}
value='two words'
f "$value"
f $value
~~~

**Expected under default Bash IFS:** first prints count 1, second prints count 2. With glob metacharacters or altered IFS, unquoted behavior gets even trickier.

### 34.7. Lab G — Stdin with data vs EOF

~~~bash
printf 'demo\n' | /bin/sh -c 'IFS= read -r x; printf "got=%s\n" "$x"'
/bin/sh -c 'if IFS= read -r x; then echo data; else echo EOF; fi' </dev/null
~~~

**Expected:** first reads data; second hits EOF. An open pipe without data yet blocks rather than returning EOF.

### 34.8. Lab H — Independent stdout/stderr/status

~~~bash
(
    printf 'DATA\n'
    printf 'DIAG\n' >&2
    exit 7
) > ./lab-result.txt 2> ./lab-diagnostics.txt
rc=$?
printf 'Status=%s\n' "$rc"
~~~

**Expected:** stdout and stderr go to separate files and exit status is 7. Run only inside a dedicated lab directory where those filenames do not already exist, as redirection overwrites.

### 34.9. Lab I — Bash pipelines and `pipefail`

~~~bash
(
    set +e
    set +o pipefail
    false | cat
    printf 'Default=%s\n' "$?"
    set -o pipefail
    false | cat
    printf 'Pipefail=%s\n' "$?"
)
~~~

**Expected:** 0 and nonzero. Turning off `set -e` inside the subshell prevents an active outer errexit wrapper from hiding the status readout.

### 34.10. Lab J — CRLF vs LF, preserving bytes

~~~bash
# Run only in an isolated lab directory.
printf 'x\r\n' > ./lab-crlf.txt
printf 'x\n'   > ./lab-lf.txt
od -An -tx1 ./lab-crlf.txt
od -An -tx1 ./lab-lf.txt
~~~

**Expected:** <code>0d 0a</code> versus <code>0a</code>. Visually comparing files in an editor cannot prove byte equivalence.

### 34.11. Lab K — Missing trailing newline

~~~bash
printf 'alpha' > ./lab-no-lf.txt
printf 'alpha\n' > ./lab-with-lf.txt
wc -c < ./lab-no-lf.txt
wc -c < ./lab-with-lf.txt
~~~

**Expected for ASCII/UTF-8:** 5 and 6 bytes. With Bash <code>while read</code>, handle missing final newlines explicitly per contract.

### 34.12. Lab L — Locale affects sorting

~~~bash
printf 'a\nZ\nz\n' | LC_ALL=C sort
~~~

**Question:** is the order identical without <code>LC_ALL=C</code>? **Answer:** depends on default locale and tool build. Even if identical in one run, that does not rule out locale issues on other inputs.

### 34.13. Lab M — PowerShell JSON without table formatting

~~~powershell
[pscustomobject]@{
    Name = 'demo'
    Count = 2
} | ConvertTo-Json -Compress
~~~

**Expected:** one JSON object. Never prepend <code>Write-Output 'Starting'</code> when stdout's contract requires strict JSON.

### 34.14. Lab N — PowerShell process version

~~~powershell
[pscustomobject]@{
    PSVersion = $PSVersionTable.PSVersion.ToString()
    Edition   = $PSVersionTable.PSEdition
    PSHome    = $PSHOME
}
~~~

**Expected:** reveals the actual running engine rather than assuming from a Windows Terminal icon. CI or Task Scheduler paths may invoke a different engine.

### 34.15. Lab O — Windows PowerShell native exit status

~~~powershell
# Only on Windows with cmd.exe:
& cmd.exe /d /c exit /b 7
$rc = $LASTEXITCODE
Write-Output "Native exit code: $rc"
~~~

**Expected:** 7. On Linux/macOS, replace <code>cmd.exe</code> with an equivalent native process. The goal is observing numeric exit codes rather than parsing error text.

### 34.16. Lab P — Distinguishing script root from cwd in PowerShell

~~~powershell
# Place inside a test .ps1 file:
Write-Output "ScriptRoot=$PSScriptRoot"
Write-Output "WorkingDir=$((Get-Location).Path)"
~~~

**Expected:** they can differ. At an interactive PowerShell prompt, <code>$PSScriptRoot</code> does not carry the same script-folder value as during file execution.

### 34.17. Lab Q — PowerShell `-NoProfile` is not a clean env

~~~powershell
# Only when pwsh is installed; runs child without profile loading.
# pwsh -NoProfile -NonInteractive -Command '$PSVersionTable.PSVersion.ToString()'
~~~

**Question:** does the child still inherit environment variables? **Answer:** yes, it inherits from its launcher; no-profile does not wipe environment, and noninteractive does not block all file or module loading.

### 34.18. Lab R — Two-step controlled bug isolation

Simulate a script doing three tasks: finding a tool, reading CSV, and writing JSON. A CI job fails with "command not found".

**Task:** (1) reduce the script to just <code>command -v tool</code> and an explicit exit code, (2) test the full executable path, and (3) reintroduce CSV input only after lookup succeeds.

**Answer:** separating lookup from input parsing prevents conflating multiple causes. Record actual paths/versions without ad-hoc production installs.

### 34.19. Lab S — Preserving failure signature during delta debugging

A script initially fails with "invalid UTF-8". You remove the file-creation step and it now fails with "file not found".

**Answer:** these are two distinct errors. That reduction failed to maintain the failure signature; restore fixture creation or supply a standalone fixture carrying the exact offending bytes.

### 34.20. Lab T — Building an MRE without production secrets

An application fails only when a token contains <code>+</code>, <code>/</code>, or <code>=</code> and traverses several shell layers.

**Suggested answer:** replace the real token with a synthetic string retaining the necessary special characters and length; preserve quoting/argument transport to test the parser. If the failure involves real server authentication, use provisioned staging credentials rather than disabling TLS/SSH verification.

### 34.21. Lab U — Minimizing a race condition

A job fails only when two instances touch <code>output.tmp</code> simultaneously. Dropping down to one process hides the failure.

**Answer:** your reduction removed the race trigger. Keep two processes in an isolated lab workspace, shrink real payloads to tiny files, and test private temp paths and proper locking without touching production files.

### 34.22. Lab V — Writing an actionable bug report

Write up to one page covering expected, actual, launcher, shell/version, cwd, tool path, stdin/TTY, input fixture, status/streams, three controlled trials, and remaining unknowns.

**Suggested answer:** a reader must be able to reproduce the bug without requesting full codebase access, needing secrets, or asking "which cwd?" or "what was the exit code?".

## 35. Twenty self-check questions with answers

### Question 1. Is an MRE simply the shortest possible snippet of code?

**Answer:** no. An MRE must still reproduce the exact bug and supply inputs, environment details, steps, expected/actual results, and exit status so others can re-run it. One line stripped of the failure trigger is not an MRE.

### Question 2. Why record both W and F baselines?

**Answer:** you must compare working and failing environments under the same schema to spot what differs. With F alone, investigators struggle to tell what changed relative to the working state.

### Question 3. Does `env -i` create a sandbox?

**Answer:** no. It clears inherited variables for the child while keeping filesystem access, OS privileges, networking, cwd, and inherited descriptors. It can also drop minimal variables needed by native runtimes.

### Question 4. If clearing PATH triggers command not found, does that prove script logic is broken?

**Answer:** no. The binary simply failed resolution. Test a curated minimal PATH or full executable path, and inspect tool version and permissions before concluding.

### Question 5. Does a scheduler's cwd automatically match the script's directory?

**Answer:** no. Launchers/processes determine cwd independently of script location. Use explicit paths or configured working directories and test from a non-project cwd.

### Question 6. Does interactive Bash guarantee stdin, stdout, and stderr are all TTYs?

**Answer:** no. An interactive shell can redirect any stream, and a noninteractive command can still hold a PTY. Test each file descriptor explicitly rather than inferring from a prompt.

### Question 7. Is stdin EOF the same as an open pipe with no data yet?

**Answer:** no. EOF means no more data can arrive on the stream; an open pipe whose writer has not closed makes readers block waiting. In CI, those produce very different hangs.

### Question 8. Why isn't non-empty stderr enough to prove command failure?

**Answer:** tools often write warnings or progress updates to stderr and still exit 0. Conversely, a tool can exit nonzero even with output on stdout. Check exit status, tool contract, and output artifacts.

### Question 9. Why can a default Bash pipeline hide upstream errors?

**Answer:** by default in Bash, a pipeline's exit status comes from its final stage. <code>pipefail</code> changes that rule, and <code>PIPESTATUS</code> captures per-stage codes if read immediately. POSIX sh does not mandate <code>pipefail</code>.

### Question 10. Does `set -e` catch every failing command in a shell script?

**Answer:** no. Errexit has exemptions based on control-flow context such as conditionals, AND/OR lists, and pipelines. An MRE must preserve original control flow instead of rewriting into isolated lines that alter behavior.

### Question 11. Why preserve CRLF or BOM bytes in an MRE?

**Answer:** parsers and launchers can depend on exact byte sequences. If an editor silently normalizes a file to LF/UTF-8 without BOM while trimming it, the bug vanishes. Build small fixtures with exact bytes verified via <code>od</code> or byte APIs.

### Question 12. Is "fixing" a bug with `sudo` a safe conclusion?

**Answer:** no. It merely signals that identity/permissions are involved, while privilege escalation can mask wrong paths, ACLs, service accounts, or missing dependencies. Fix ownership, policy, or launcher permissions instead of granting broad root access.

### Question 13. Does PowerShell `-NoProfile` clear environment variables?

**Answer:** no. It skips PowerShell startup profiles. The process retains inherited environment variables, PATH, module paths, and OS privileges. Launch a child process with an explicit environment map if stricter isolation is needed.

### Question 14. Why distinguish `$LASTEXITCODE` from `$?` in PowerShell?

**Answer:** <code>$LASTEXITCODE</code> holds the numeric exit status of the last invoked native executable, whereas <code>$?</code> is a Boolean indicating statement/pipeline success. A CI wrapper printing "Completed" can mask native failures unless numeric exit codes are propagated.

### Question 15. Does running CMD with `/d` strip all environment differences?

**Answer:** no. It suppresses AutoRun registry commands while keeping inherited environment, cwd, PATH, and account permissions. <code>setlocal</code> restricts variable modifications within a batch file rather than erasing the outer environment.

### Question 16. Why isn't "still returns nonzero after dropping a step" proof the original bug persists?

**Answer:** the new nonzero exit may come from a missing fixture or command not found instead of the original cause. Track the full **failure signature** across error type, status, message/category, outputs, and preconditions.

### Question 17. Can a race condition always be reproduced in a single process?

**Answer:** asynchronous task races inside one process can sometimes be reproduced singly, yet if the bug stems from **two processes competing on a shared resource**, dropping one process erases the trigger. Keep minimum required actors and shared state.

### Question 18. Does one passing MRE run disprove a hypothesis?

**Answer:** not for nondeterministic bugs. Run bounded repeated trials under matching conditions and measure failure rates. Without enough samples, report uncertainty instead of assuming a single pass means the bug is gone.

### Question 19. Should you disable SSL/SSH host verification to reproduce a networking issue?

**Answer:** no. Doing so weakens a critical trust boundary and risks connecting to unintended endpoints. Reproduce against a staging target with valid certificates/host keys or inspect authorized diagnostics.

### Question 20. Once an MRE reproduces the bug, what next?

**Answer:** isolate the root cause via controlled experiments, fix the exact broken layer, convert the MRE into a regression test with assertions, verify failure paths on target environments, and document rollback/scope limits. An MRE proves the bug—it is not the fix itself.

## 36. Checklist: turning an incident into a safe, handoff-ready MRE

### 36.1. Define the problem before testing

- **State a concrete Expected vs Actual summary**, not just "script failed".
- **Define the failure signature**: error category, numeric exit status, stdout/stderr, and artifacts.
- **Record the actual invocation**: executable, arguments, shell, and launcher.
- **Capture W/F baselines using the same schema** whenever possible.
- **Explain which conditions must remain** for the bug to occur.
- **Avoid sensitive production data** merely because production saw the bug.
- **Separate observations from hypotheses** in reports.

### 36.2. Runtime, shell, and toolchain

- **Identify exact shell family**: POSIX sh, Bash, PowerShell 5.1/7, CMD.
- **Inspect shell mode**: interactive/login/noninteractive and startup files if relevant.
- **Never assume PowerShell inside Windows Terminal is version 7**.
- **Pin executable paths and versions** whenever command resolution is suspect.
- **Distinguish aliases, functions, builtins, and external binaries**.
- **Never port Bash quoting verbatim into PowerShell/CMD** assuming identical rules.
- **Never pass untrusted data through `eval`/`Invoke-Expression`** to shorten a repro.
- **Never install tools or mutate host configuration** just to force a test run.

### 36.3. Environment, cwd, and identity

- **List relevant environment variables**, never dump the entire environment.
- **Use `env -i` in child processes where helpful**, without treating it as a sandbox.
- **Supply only actually required PATH, HOME, LANG, TEMP, and platform vars**.
- **Compare cwd against script root**, using explicit paths and fixtures.
- **Inspect service identity, file modes, and ACLs** instead of elevating blindly.
- **Avoid interactive profile dependencies** for CI/service automation.
- **Preserve filename casing, symlinks, and mount attributes** when relevant.
- **Remember toolchains still depend on OS/filesystem** even with minimal env vars.

### 36.4. Streams and data

- **Check TTY separately for stdin, stdout, and stderr** when tools adapt to terminals.
- **Distinguish EOF from open silent pipes**.
- **Never mix diagnostic text into JSON/CSV stdout streams**.
- **Capture numeric exit codes immediately** before logging or cleanup runs.
- **In Bash pipelines, inspect `pipefail` and stage exit codes** where needed.
- **In PowerShell, distinguish cmdlet errors from native `$LASTEXITCODE`**.
- **Preserve raw fixture bytes**: UTF-8/BOM, CRLF/LF, trailing newlines, NUL bytes.
- **Pin locale/timezone/culture** whenever sorting, dates, or formats matter.
- **Validate output schemas and artifacts**, not just exit status 0.

### 36.5. Nondeterminism and external dependencies

- **Retain sufficient concurrency/processes** when debugging race conditions.
- **Use isolated per-run workspaces** and clean up self-created files.
- **Never substitute `sleep` for locking** or retry blindly with side effects.
- **Use local fakes or authorized staging services** before touching production.
- **Never disable TLS/SSH trust verification** to bypass errors.
- **Record sample size and failure rate** for intermittent bugs.
- **Preserve failure signatures when reducing**, rather than treating any nonzero exit as equivalent.
- **Set resource/timeout limits on tests** to avoid hanging runners.
- **Never run untrusted code as root/admin** just to reproduce permission errors.

### 36.6. Handoff and regression readiness

- **MRE runs cleanly from a fresh workspace** by following documented steps.
- **Small synthetic fixtures originate safely**, free of secrets.
- **Includes a table of one-variable-at-a-time trials** and their results.
- **Specifies minimum tested OS/versions**, without claiming universal support.
- **States clear expected/actual/status/schema assertions**, including negative cases.
- **Documents unverified variables** and model limitations.
- **Converts the MRE into a regression test after fixing** and runs it on target CI.
- **Avoids prematurely deleting diagnostic artifacts/fixtures** needed for review.
- **Identifies owners and rollback plan** when fixes affect schedulers, CI, or services.

### 36.7. Seven self-review questions

1. **What exactly is failing?** Do you have objective evidence and a failure signature rather than a hunch?
2. **Which conditions differ?** Launcher, shell, cwd, PATH, stdin/TTY, permissions, bytes, or timing?
3. **Did you change one factor at a time?** If multiple changed together, is your conclusion sound?
4. **Does the MRE still produce the same error?** Or is it failing due to a missing fixture after trimming?
5. **Is reproduction safe to repeat?** Does it avoid credentials, elevated rights, and production data?
6. **Can someone else run it?** Are versions, inputs, steps, outputs, and exit codes explicit?
7. **After fixing, what test prevents recurrence?** Is there a verified regression test on the target platform?

**The ultimate goal is not a command so short nobody understands it; the goal is a small, evidence-rich experiment isolating the root cause without guesswork.**

## 37. Complete MRE: proving a bug stems from cwd rather than PATH or permissions

This is a **self-contained example requiring no network, no root, and no host changes**. It creates an isolated temporary workspace, a tiny fixture, and two POSIX sh scripts. You can read and run it on any Unix-like environment providing standard <code>mktemp</code>, <code>cat</code>, <code>wc</code>, <code>mkdir</code>, <code>rm</code>, and <code>rmdir</code>.

### 37.1. Hypothesis

A script referencing <code>./input.txt</code> works only when cwd is the folder holding that file. When a launcher starts from another cwd, it exits with "MISSING_INPUT" even though both script and fixture exist intact.

### 37.2. Creating an isolated fixture and two invocations

~~~bash
(
    set -eu

    lab=$(mktemp -d) || exit 2

    cleanup() {
        # Remove only the exact files created by this lab run.
        rm -f -- "$lab/input.txt" "$lab/check.sh" "$lab/check-fixed.sh"
        rmdir -- "$lab/other" "$lab" 2>/dev/null || :
    }
    trap cleanup EXIT

    mkdir -- "$lab/other"
    printf 'alpha\n' > "$lab/input.txt"

    # Cwd-dependent version:
    cat > "$lab/check.sh" <<'SCRIPT'
#!/bin/sh
if [ ! -f './input.txt' ]; then
    printf 'MISSING_INPUT\n' >&2
    exit 2
fi
wc -c < './input.txt'
SCRIPT

    printf 'Case W: cwd contains fixture\n'
    ( cd "$lab" && /bin/sh './check.sh' )

    printf 'Case F: cwd is another directory\n'
    if ( cd "$lab/other" && /bin/sh "$lab/check.sh" ); then
        printf 'Unexpected success\n' >&2
        exit 1
    else
        code=$?
        printf 'Expected failure, code=%s\n' "$code"
    fi

    # Fixed version: input passed as an argument instead of ./input.txt.
    cat > "$lab/check-fixed.sh" <<'SCRIPT'
#!/bin/sh
if [ "$#" -ne 1 ]; then
    printf 'Usage: check-fixed.sh FILE\n' >&2
    exit 2
fi
if [ ! -f "$1" ]; then
    printf 'MISSING_INPUT\n' >&2
    exit 2
fi
wc -c < "$1"
SCRIPT

    printf 'Case FIX: explicit input path from another cwd\n'
    ( cd "$lab/other" && /bin/sh "$lab/check-fixed.sh" "$lab/input.txt" )
)
~~~

**Expected output:** Case W prints the byte count of <code>alpha</code> plus newline (6 bytes); Case F prints <code>MISSING_INPUT</code> and exit code 2; Case FIX prints 6 bytes even with cwd in <code>other</code>. No production files are read or written; the lab creates and removes only known filenames inside the directory created by <code>mktemp -d</code>.

### 37.3. Comparing held vs varied conditions

| Case | Code | Input bytes | Cwd | Result |
| --- | --- | --- | --- | --- |
| W | <code>check.sh</code> | <code>alpha</code> + LF | <code>lab</code> | PASS |
| F | Same <code>check.sh</code> | Unchanged | <code>lab/other</code> | FAIL: code 2 |
| FIX | <code>check-fixed.sh</code> | Unchanged | <code>lab/other</code> | PASS |

Cases W and F **vary only cwd**, cleanly demonstrating the relative-path dependency in the original script. Case FIX validates the fix from a non-fixture cwd.

**Limitations:** this model alone does not prove behavior for symlinks, permissions, or path encodings; it demonstrates one specific cwd bug using a benign fixture. In production scripts, untrusted input paths still require validation and filesystem access controls.

### 37.4. Next step: testing inside a minimal child environment

Where <code>env -i</code> is available, Case W can run inside a child holding minimal variables:

~~~bash
# Illustration using lab variables scoped to this exercise.
# ( cd "$lab" &&
#   env -i PATH=/usr/bin:/bin HOME="$lab" /bin/sh './check.sh' )
~~~

If the command succeeds under a minimal environment, that refutes **specific environment-variable hypotheses**, though it does not prove all variables irrelevant on every OS. Always keep cwd/input/toolchain identical when comparing.

### 37.5. Converting into a regression test

After fixing the script, tests should invoke it **from a separate cwd** passing an absolute input path, asserting 6-byte output and exit 0, plus a negative test confirming missing arguments exit 2.

The bug was isolated and fixed **without modifying system PATH, invoking sudo, or loading interactive profiles**. That is the value of an MRE: reducing noise, keeping essential preconditions, and isolating the right layer.

## 38. Background references and practical limits

The following sources are helpful for verifying syntax/behavior across specific shells and OSes:

1. [GNU Bash Reference Manual](https://www.gnu.org/software/bash/manual/) — shell invocation, startup files, quoting, expansion, variables, pipelines, <code>PIPESTATUS</code>, and shell options.
2. [GNU Coreutils: env invocation](https://www.gnu.org/software/coreutils/manual/html_node/env-invocation.html) — child process environments and setting/clearing variables.
3. [POSIX Shell Command Language](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/V3_chap02.html) — portable shell syntax, redirection, and exit semantics.
4. [Microsoft Learn: about_Pwsh](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_pwsh) — invoking <code>pwsh</code> and PowerShell process options.
5. [Microsoft Learn: about_Preference_Variables](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_preference_variables) — PowerShell preferences, error handling, and version differences.
6. [Microsoft Learn: about_Parsing](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_parsing) — PowerShell parser and native argument passing.
7. [Microsoft Learn: about_Character_Encoding](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_character_encoding) — encodings, BOMs, and PowerShell 5.1/7.x defaults.
8. [Microsoft Learn: Get-Command](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/get-command) — command resolution and metadata.
9. [Linux man-pages: environ(7)](https://man7.org/linux/man-pages/man7/environ.7.html) — process environments on Linux.
10. [Linux man-pages: execve(2)](https://man7.org/linux/man-pages/man2/execve.2.html) — program execution, arguments, environment, and interpreter behavior.

**When consulting documentation:** match the exact version to your active runtime. Specific behaviors of <code>env</code>, <code>stat</code>, <code>readlink</code>, GNU vs BSD utilities, PowerShell 5.1 vs 7, Windows CMD, and POSIX sh are not always interchangeable. Also distinguish **read-only metadata inspection** from file-creation/deletion examples: every test file created or deleted must stay inside a learner-owned lab workspace.

### 38.1. Conclusions never to over-extrapolate from an MRE

- An MRE passing in a container does not prove production kernels, mounts, and networking match.
- Failing to trigger a race in 3 MRE runs does not prove the race is gone.
- Fixing symptoms via an absolute path does not automatically diagnose all command-resolution bugs.
- <code>env -i</code> is not equivalent to a sandbox or least-privilege container.
- Disabling startup profiles does not verify script or module provenance.
- Exit 0 alone does not prove JSON/artifacts satisfy the business contract.
- A fix passing in Bash does not automatically hold in PowerShell or CMD.
- File hashes show bytes at measurement time; they do not establish provenance if the hash source is untrusted.
- Redacting secrets can strip triggering characters/lengths; substitute structurally equivalent safe fixtures.
- An MRE that isolates a bug still needs regression tests, code review, and policy-compliant rollout.

---

**Takeaway:** **environment minimization** does not mean wiping variables blindly and hoping the bug explains itself. Start with a **clear failure signature, W/F baselines, and a safe fixture**, then vary **one factor at a time**: shell/launcher, cwd, PATH, startup profiles, stdin/TTY, stdout/stderr, exit codes, locale, encoding, permissions, process lifecycle, and timing. A sound **MRE** retains every condition needed to trigger the failure—including two concurrent workers for races or exact CRLF/BOM bytes for parser bugs. Use child invocations like <code>env -i</code> or <code>pwsh -NoProfile</code> to strip noise without mistaking them for sandboxes or permission checks. Once the cause is confirmed, fix the **exact failing layer**, lock it down with **assertion-backed regression tests**, and state clearly what the MRE has not proven. A crisp reproducible example beats a thousand-line log dump nobody knows how to start investigating.
