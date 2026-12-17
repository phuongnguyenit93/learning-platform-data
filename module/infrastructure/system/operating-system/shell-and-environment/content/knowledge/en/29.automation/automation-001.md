# Differences Between Manual and Non-Interactive Execution

## 1. Why Does "It Works on My Machine" Still Fail in Automation?

An engineer opens a terminal, navigates to the project directory, activates the required tools, and runs:

~~~bash
cd ~/projects/example
source .venv/bin/activate
./scripts/check.sh
~~~

When the program asks <code>Continue? [y/N]</code>, the engineer types <code>y</code>. Everything finishes and the terminal prints "Success". However, when moving **the same business logic** to CI, cron, or a service, the job may fail or hang indefinitely:

- There is no human to enter an answer for the prompt.
- <code>PATH</code> does not contain the program added by the shell profile.
- The working directory is not the project root, so relative paths are wrong.
- The job runs under a different account without the corresponding file permissions or credentials.
- Output is written to a log instead of a terminal, causing colors, buffering, and formatting to change.
- A program prints an error but returns exit code 0; the scheduler assumes the job succeeded.
- A task waits for a program to read from the terminal, or tries to open an editor/browser.
- Two overlapping job runs cause file and data conflicts.

These symptoms are not necessarily caused by Bash, PowerShell, or cron "running the wrong command". They usually stem from an **implicit execution contract**: during manual execution, the human and the terminal session inadvertently supply information that a non-interactive job does not have.

The lesson **"Differences Between Manual and Non-Interactive Execution"** belongs to the **Automation** chapter in the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module. According to the module objectives, learners must master the shell, paths, quoting, environment variables, stdin/stdout/stderr, pipelines, exit codes, processes, and PATH configuration; and distinguish Bash from PowerShell to write **safe, testable, reproducible** scripts. Therefore, the focus of this lesson is not merely "adding a no-prompt flag", but understanding the entire **execution context and contract of an automated job**.

**Learning objectives:**

1. Distinguish between an interactive shell, a non-interactive shell, a terminal/TTY, and a task running in a scheduler.
2. Understand why **having no terminal** is not completely synonymous with a **non-interactive shell**.
3. Separate input data/arguments/configuration from human-facing prompts.
4. Identify hidden values: user identity, <code>PATH</code>, cwd, profile, locale, timezone, encoding, and file permissions.
5. Return accurate exit codes, separate stdout and stderr, and preserve error status in pipelines.
6. Use timeouts, retries, locks, cleanup, and idempotency intentionally instead of letting jobs hang or repeat destructively.
7. Write Bash, PowerShell, and CMD batch scripts suitable for non-interactive mode.
8. Test jobs in a minimal environment using test data and deliberate failure scenarios.

**Scope:** exercises use temporary files/directories or read-only commands. Configuration examples for cron, systemd, Windows Task Scheduler, and CI illustrate the mental model and **do not require** creating real jobs, modifying services, sending secrets, or changing system configurations without authorization.

## 2. Three Commonly Confused Concepts: Interactive Shell, TTY, and Automation

### 2.1. Interactive Shell Is a Shell Mode

An **interactive shell** typically receives commands directly from a user and supports many terminal-oriented features: prompts, history, command completion, job control, and shell startup for interactive mode. A **noninteractive shell** typically reads commands from a script/file or command string.

In Bash:

~~~bash
case $- in
    *i*) printf 'This Bash shell is interactive\n' ;;
    *)   printf 'This Bash shell is noninteractive\n' ;;
esac
~~~

The character <code>i</code> in <code>$-</code> indicates **Bash's interactive flag** in that context. However, this is a **shell state**, not a general test of whether a user is looking at the screen.

### 2.2. Terminal/TTY Is a Property of Streams and Devices

A process can check whether stdin/stdout/stderr are attached to a terminal. In Bash on Unix:

~~~bash
if [[ -t 0 ]]; then
    printf 'stdin is a terminal\n'
else
    printf 'stdin is not a terminal\n'
fi

if [[ -t 1 ]]; then
    printf 'stdout is a terminal\n'
fi
~~~

<code>-t 0</code> checks the **stdin** file descriptor; <code>-t 1</code> checks **stdout**; <code>-t 2</code> checks **stderr**. Results can differ within the same process.

For example, <code>command | cat</code> can make the command's stdout a **pipe** while its stdin remains a terminal. On Linux, a non-interactive process can still be allocated a **pseudo-terminal** (PTY) by SSH, container exec, or a test harness. Therefore:

- **Interactive Bash** does not mean **every stream is a TTY**.
- **Non-interactive** does not mean **there is no TTY**.
- **Having a TTY** does not mean someone is always ready to answer questions.

### 2.3. Automation Is an Operational Mode, Not Just One Type of Shell

An automated job can be triggered by a schedule, commit, webhook, event, API, or another program. It may use Bash, PowerShell, CMD, Python, or a native executable, with or without a TTY.

For real-world jobs, key requirements typically include **not depending on synchronous human responses**, having explicit input/config, having time limits, and returning a deterministic success/failure status.

| Attribute | Manual terminal execution | Non-interactive execution |
| --- | --- | --- |
| Command source | User typing or invoking a script | Scheduler, CI, service, launcher, API |
| Prompt responder | May be present | Usually absent |
| TTY | Usually present, though not mandatory | Usually absent, with exceptions |
| Shell startup/profile | May load interactive profile | Often different or minimal |
| Cwd | Often `cd`ed by the user beforehand | Determined by the launcher |
| PATH/environment | Follows terminal/profile | Follows runner/service/job |
| Credentials | Login session and tool cache | Service identity/secret store |
| Output | For direct human reading | Logs, artifacts, structured output |
| Success | User additionally evaluates visually | Exit code, signal, status, and checks |
| Failure | Can ask the user and retry | Must fail clearly or retry per policy |

**Do not treat this table as an absolute promise:** every column has exceptions. The right approach is to verify the actual conditions of **the exact launcher and tool version**.

## 3. Execution Map of a Job

~~~mermaid
flowchart TD
    A["Trigger: user, schedule, CI, service"] --> B["Launcher selects identity and working directory"]
    B --> C["Environment: PATH, HOME, locale, credentials"]
    C --> D["Shell/parser and startup mode"]
    D --> E["Executable receives args + stdin"]
    E --> F{"Needs human response?"}
    F -->|Yes| G["Hangs / EOF / errors if no input"]
    F -->|No| H["Executes per data contract"]
    H --> I["stdout + stderr + exit status"]
    I --> J["Orchestrator: retry, report, cleanup, continue or stop"]
~~~

For a task to run non-interactively, you must control **each critical layer**, not just copy a command line from the terminal into a scheduler configuration field.

### 3.1. A Job Should Receive Three Distinct Input Groups

- **Arguments**: invocation-specific parameters, such as <code>--input</code>, <code>--output</code>, <code>--mode</code>.
- **Configuration**: values for the execution environment, such as endpoint, timeout, tool version, locale; these may come from managed config files/CI variables.
- **Data stream**: stdin or data files that the program actually needs to read; do not confuse this with prompt answers.

The more a task relies on values typed manually or discovered implicitly from a terminal without declaration, the harder it is to reproduce.

### 3.2. Difference Between "Running a Command" and "Completing the Work"

A command may return exit code 0 without producing the expected output, or print a "working" message and exit incomplete because it launched a background job. Conversely, a script might process all data and fail when writing the final artifact.

The **definition of success** must include: process status, artifact/output verification, valid data, and side effects verified according to the contract.

## 4. stdin, stdout, stderr: When Nobody Is at the Keyboard

A typical program has three standard streams:

| Stream | Unix Descriptor | Information Carried |
| --- | --- | --- |
| stdin | 0 | Input data or prompt responses |
| stdout | 1 | Normal results, potentially machine-readable |
| stderr | 2 | Diagnostics, warnings, progress, or errors |

An interactive shell typically attaches these streams to a terminal. However, a non-interactive launcher may connect stdin to a file, a pipe, **close stdin**, or feed it from an empty source. stdout/stderr may go to a log, file, or job collector.

### 4.1. Waiting for Input Is Not a Harmless Event

~~~bash
printf 'Enter a name: '
IFS= read -r name
printf 'Hello %s\n' "$name"
~~~

In a terminal, a human can type a name. When stdin is closed, <code>read</code> hits EOF and returns a nonzero status. When stdin is a pipe whose producer has not finished yet but emits no data, the command can **wait indefinitely** if there is no timeout at the appropriate layer.

Therefore, **having no TTY does not guarantee that read fails immediately**. How stdin is connected determines the behavior.

### 4.2. Do Not Turn Every Prompt Into Automatic Consent

Some tools have options like <code>--yes</code>, <code>--assume-yes</code>, <code>-y</code>, <code>--force</code>, <code>--non-interactive</code>, or similar. **There is no universal option across all tools**, and those names can carry very different meanings.

- <code>--yes</code> may confirm certain prompts, but does not solve authentication or other mandatory questions.
- <code>--force</code> may bypass safety checks or overwrite data, rather than being a neutral "disable prompts".
- <code>--non-interactive</code> may cause the command to **return an error** if a value is missing, rather than supplying an answer automatically.

For destructive operations, permission changes, or production deployments, never enable confirmation flags blindly. Determine the exact action, target, authorization, rollback, and preconditions beforehand.

### 4.3. stdin May Be Needed for Data Instead of Prompts

If a program processes a file via a pipe:

~~~bash
cat input.txt | some-filter
~~~

then the stdin of <code>some-filter</code> is **the data to be processed**. If the program also reads a prompt from stdin, it may accidentally **consume stream data** and produce wrong results.

A command that wants to prompt the user via the terminal sometimes tries to read <code>/dev/tty</code> instead of stdin; this can also fail when the job has no controlling terminal. Do not fake a terminal just to work around an undefined input requirement.

## 5. Environment: Personal Shell Sessions Have Many Hidden Configurations

When running manually, the following values are often already prepared by login, shell profiles, version managers, or previous commands run by the user:

- <code>PATH</code>, <code>HOME</code>, <code>SHELL</code>, <code>USER</code>, <code>LOGNAME</code>.
- <code>LANG</code>, <code>LC_*</code>, timezone, and encoding.
- <code>VIRTUAL_ENV</code>, <code>CONDA_PREFIX</code>, Java/Node/SDK-specific variables.
- Cloud contexts, proxy configuration, certificate paths.
- Shell aliases/functions, <code>umask</code>, <code>ulimit</code>, and startup hooks.

A cron job or CI runner does not automatically have the same state.

### 5.1. Shell Profiles May Not Be Read

In Bash, interactive login, interactive non-login, and non-interactive shells have **different rules for reading startup files**. A command placed in <code>~/.bashrc</code> is not necessarily applied when cron invokes:

~~~bash
/bin/bash /path/to/job.sh
~~~

Adding <code>source ~/.bashrc</code> to every script is not a good default solution: the profile file may contain interactive commands, <code>exit</code>, prompts, extra output, or TTY-dependent commands.

In automation, it is better to **explicitly declare the required variables and tool versions** in the launcher/script or a managed configuration file.

### 5.2. PATH Is a Program-Selection Contract

~~~bash
command -v python
command -v git
~~~

These two commands help observe how the current shell locates executables, but **do not prove** that another scheduler uses the same PATH. Furthermore, a name like <code>python</code> may point to a different executable due to a version manager or symlink.

For critical jobs, pin tool versions, verify executable path/provenance, and avoid placing untrusted writable directories at high priority in PATH. When a shell needs to invoke an external command, use a deterministic path or a minimally scoped PATH configuration.

### 5.3. Do Not Print the Entire Environment to Debug

<code>env</code> or <code>printenv</code> can expose API keys, access tokens, and secrets. In job logs, prefer checking **whether a variable exists**, non-sensitive versions/cwd/identity, and authorized metadata.

**Do not** write full PATH, endpoints, or HOME containing internal information to public logs unless truly necessary.

## 6. Cwd and Relative Paths Differ Between Terminal and Scheduler

When running manually, you may manually <code>cd</code> to the project first:

~~~bash
cd "$HOME/projects/example"
./scripts/check.sh
~~~

Cron, CI runners, and services can launch the same script from a **different working directory**. A path like <code>config/settings.json</code> is interpreted **relative to the current cwd**, not by default relative to the script's directory.

### 6.1. A Bash Pattern to Locate the Script Directory

~~~bash
#!/usr/bin/env bash
script_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P) || exit 2
config_file="$script_dir/../config/settings.json"

if [[ ! -r $config_file ]]; then
    printf 'Cannot read application configuration\n' >&2
    exit 2
fi
~~~

This pattern works for a Bash script invoked via a normal file path. If the script is invoked via complex symbolic links, <code>BASH_SOURCE[0]</code> may be the symlink path rather than the target; the project must have its own rules if symlinks need to be resolved.

### 6.2. Cwd and Script Directory Are Two Different Properties

- Cwd belongs to the **process** and is used when resolving relative paths.
- The script directory is the location of the script file; the shell does not automatically change cwd there when running the script.
- Assigning <code>PWD=...</code> does not replace the <code>cd</code> command.
- If a script uses <code>cd</code> in the same shell via <code>source</code>, the caller's cwd may be changed; use a subshell when isolation is needed.

In Bash, quote paths containing spaces:

~~~bash
report_path="/tmp/example workspace/report.txt"
printf 'Output path: %s\n' "$report_path"
~~~

Do not build a command line from an untrusted path and pass it to <code>eval</code>; quoting keeps a single argument intact but does not replace input validation.

## 7. Identity, Permissions, and Home Directory

A user's cron, a systemd service account, a CI runner, and an interactive user can have different **UID/GID, groups, HOME, and filesystem permissions**.

On Unix/Linux:

~~~bash
id -u
id -un
id -g
pwd -P
~~~

When a script fails with <code>Permission denied</code>, do not rush to add <code>sudo</code>. Inspect file ownership, ACLs, directory permissions, user identity, and the paths the real process is actually using. Environment variables like <code>USER=root</code> or <code>HOME=/root</code> are not proof that the process has root privileges.

A command run via <code>sudo</code> can also be subject to a filtered environment and <code>secure_path</code> replacing PATH; <code>sudo -E</code> does not automatically guarantee preserving all variables. For automation, prefer the **least-privileged** account sufficient to execute the task.

### 7.1. Temporary Files and Outputs Also Need Proper Permissions

A job may run from a non-writable directory or have a different <code>TMPDIR</code> than a developer's terminal. Do not hardcode a shared temporary filename across all runs. Use the runtime's API to create a private temporary directory/file, control ownership, and clean up according to lifecycle.

<code>umask</code> and parent directory permissions also affect newly created files. If an earlier job run left root-owned files behind, the next run under a regular user may fail even though the code has not changed.

## 8. Inputs Must Be Explicit, Not Prompt-Based

A tool suitable for automation needs a clear **non-interactive interface**. For example, instead of asking sequentially "what is the source file?" and "what is the destination file?":

~~~text
report-tool --input ./input.csv --output ./report.json --format json
~~~

Arguments, configuration, and stdin data are three distinct input groups:

| Input Type | Example | What Needs Control |
| --- | --- | --- |
| Arguments | <code>--input</code>, <code>--timeout</code> | Required status, data type, validation |
| Configuration | Endpoint, tool version, locale | Trusted source, deterministic defaults |
| stdin | CSV, JSONL, raw text | Format and EOF, not misread as prompt |
| Secret | Token, key, credential | Secret store, access permissions, and masking |

Having no TTY **does not mean** the program has permission to automatically accept every dangerous change. If an operation requires intentional confirmation and config is missing, it should **fail closed** or require a policy-approved flag.

### 8.1. There Is No Single "No-Prompt" Flag Across All Tools

Names like <code>--yes</code>, <code>-y</code>, <code>--force</code>, <code>--non-interactive</code> mean different things depending on the application. <code>--force</code> may bypass overwrite protections rather than merely "disabling prompts". For operations that can delete data, validate the target, authorization, and rollback capability before enabling flags.

### 8.2. Handle EOF Instead of Failing Silently

~~~bash
if ! IFS= read -r value; then
    printf 'Missing required stdin data\n' >&2
    exit 2
fi
if [[ -z $value ]]; then
    printf 'Input must not be empty\n' >&2
    exit 2
fi
~~~

This pattern illustrates a required input that is a **terminated text line**. If the end of the file lacks a newline, <code>read</code> may return nonzero even though it received partial text; use a parser suited to the real format. Do not apply this pattern to binary data or multiline CSV.

## 9. Sources of Hangs and How to Handle Them

| Manual Execution | What Can Happen Non-Interactively | Design Direction |
| --- | --- | --- |
| <code>read</code> waiting for input | EOF or hangs forever if stdin pipe stays open | Arguments/config, timeout |
| Tool asks to overwrite | No human to decide | Explicit overwrite policy or return error |
| Password via TTY | No terminal/credential provider | Secret store or official identity mechanism |
| Editor opens for text input | No UI available | Non-interactive file/flag input |
| Browser-based login | Headless runner cannot log in | Supported non-interactive auth flow |
| Bash <code>select</code> | No menu interaction | Select option via arguments |
| SSH asks host key confirmation | No human to answer | Pre-manage trusted known_hosts |
| Tool prints CR progress bar | Control chars appear in logs | Plain/JSON log mode if supported |
| Tool asks "Retry?" | No human to decide | Bounded, conditional retry |
| Tool invokes pager | Pager waits for TTY interaction | Tool's no-pager mode if available |

Do not pipe passwords or dangerous confirmations via <code>echo password | command</code> and treat it as a stable interface. This easily leaks secrets and breaks when prompt order changes.

### 9.1. Why Can a Process Without a TTY Still Hang?

A process whose stdin is an open pipe where the producer has not sent data yet can block on read, even without a controlling terminal. Therefore, checking <code>isatty</code> or <code>[[ -t 0 ]]</code> only helps identify the stream; it does not replace **timeouts and input contracts**.

## 10. Exit Status Is the Interface for the Scheduler

An automation runner usually needs to know **success or failure via exit status**, not via text colors or prompts.

On POSIX-like systems, status 0 typically indicates success; nonzero indicates a special status or failure per the program's contract. Some commands use nonzero for "no results found"—classify according to the tool's documentation.

### 10.1. Logging Must Not Mask Error Codes

~~~bash
some-command
rc=$?
printf 'Command exited with status %s\n' "$rc"
exit "$rc"
~~~

<code>$?</code> must be captured **immediately after the command to inspect**. If you call <code>printf</code> before capturing, the status may be that of <code>printf</code> instead of <code>some-command</code>.

### 10.2. Pretty Output Does Not Mean the Job Succeeded

~~~bash
printf 'Success\n'
exit 1
~~~

This process prints "Success" yet returns an error. Conversely, a script may return 0 while the output file is missing or invalid. Thus, success criteria must include **exit status and defined post-conditions**.

### 10.3. AND/OR Lists Can Alter the Final Status

~~~bash
do_first && do_second
do_first || log_failure
~~~

If <code>log_failure</code> simply prints a line and returns 0, the entire OR list can exit with status 0. To preserve failure, capture the code and return/exit explicitly; do not let the final logging command decide the business outcome.

## 11. Bash: set -euo pipefail Is a Helper, Not a Complete Contract

A Bash script may use:

~~~bash
set -euo pipefail
~~~

- <code>-e</code> (<code>errexit</code>) tells the shell to exit on certain errors, **but has syntax and context exceptions**.
- <code>-u</code> (<code>nounset</code>) catches certain references to unset variables.
- <code>pipefail</code> changes how the exit status of a pipeline is computed.

Do not interpret <code>set -e</code> as "every command returning nonzero will immediately stop", because exceptions exist in <code>if</code>, <code>while</code>, AND/OR lists, pipelines, functions, and command substitutions depending on version/settings.

### 11.1. Pipelines Can Mask Upstream Errors

~~~bash
false | cat
~~~

In default Bash, pipeline status is typically that of the last command, i.e., <code>cat</code>, so the failure of <code>false</code> can be masked.

~~~bash
set -o pipefail
false | cat
rc=$?
printf 'Pipeline exit: %s\n' "$rc"
~~~

With <code>pipefail</code>, a pipeline can return an error status from an earlier stage; if multiple stages fail, Bash selects the error status of the rightmost failing stage. When you need the status **of each individual stage**, inspect <code>PIPESTATUS</code> immediately after the pipeline and process it before running another command.

### 11.2. A "Not Found" Command Is Not Always a System Error

Some programs like <code>grep</code> use code 0 on match, 1 on no match, and greater than 1 on error (in common implementations). If "no match" is a normal business outcome, do not let <code>set -e</code> treat it as an unintended fatal error.

~~~bash
grep -q 'READY' input.txt
rc=$?

case $rc in
    0) printf 'READY found\n' ;;
    1) printf 'READY not present\n' ;;
    *) printf 'grep failed: %s\n' "$rc" >&2; exit "$rc" ;;
esac
~~~

If <code>set -e</code> is enabled, a command expected to return nonzero must be placed in **an intentional conditional context**, such as <code>if grep ...; then ... else ... fi</code>, and then its status distinguished per contract. Do not conflate I/O errors with "no record found".

## 12. Non-Interactive Bash Pattern with a Required Argument

The example below accepts **exactly one path**, counts LF bytes in the file, and prints the result as key-value. The script only reads the file, does not prompt the user, does not require elevated privileges, and does not alter PATH:

~~~bash
#!/usr/bin/env bash
set -u
set -o pipefail

usage() {
    printf 'Usage: %s INPUT_FILE\n' "${0##*/}" >&2
}

if (( $# != 1 )); then
    usage
    exit 2
fi

input_file=$1

if [[ ! -f $input_file || ! -r $input_file ]]; then
    printf 'Input must be a readable regular file\n' >&2
    exit 2
fi

if ! line_count=$(wc -l < "$input_file"); then
    printf 'Cannot read input file\n' >&2
    exit 1
fi

printf 'lf_count=%s\n' "$line_count"
exit 0
~~~

**Design points:**

- Missing/extra arguments **return an error** rather than calling <code>read</code>.
- Uses <code>"$input_file"</code> to pass a path containing spaces.
- Read-only file access, no editor opened, no temporary artifacts created.
- stdout carries machine-readable output; stderr is reserved for diagnostics.
- Success and failure outcomes have deterministic exit statuses.
- Does not assume cwd is project root if the caller passes an absolute path.
- Does not turn input values into shell code via <code>eval</code>.

**Limitation of <code>wc -l</code>:** it typically counts LF bytes, not an editor's logical line count. A file ending with text without a trailing LF will yield a different count than .NET/Python line readers. Do not use this pattern for binary files or formats without an LF contract.

### 12.1. Test the Failure Path Before Using in CI

If the script is saved as <code>count-lf.sh</code>, a test with no arguments:

~~~bash
# Run from the test directory:
# ./count-lf.sh </dev/null
# printf 'Exit status: %s\n' "$?"
~~~

It must print usage and return a nonzero status **immediately**, without waiting for keyboard input. With a nonexistent input path, the script must also fail clearly; with a valid file, stdout must match the schema.

### 12.2. Implicit Defaults Can Produce Different Errors Depending on Cwd

~~~bash
input_file=${1:-input.txt}
~~~

This default pattern is reasonable only when the job contract permits <code>input.txt</code> and cwd is managed. If the scheduler runs in a different directory, the script may read the wrong same-named file or report not found. For critical tasks, requiring an explicit path is usually easier to verify.

## 13. Adjusting Terminal Behavior Without Changing Business Logic

### 13.1. TTY Should Only Control Presentation

~~~bash
if [[ -t 1 ]]; then
    output_style=human
else
    output_style=plain
fi
~~~

Having a stdout TTY can help decide whether to display colors/progress bars. However, a TTY is not proof that a human is ready to confirm a delete command, nor is it an authorization mechanism.

### 13.2. If stdin Is Not Needed, Supply Explicit EOF

~~~bash
# Only for tools that do not need stdin data:
# some-tool --input-file input.dat </dev/null
~~~

Then a read on stdin hits EOF instead of waiting on a sender. Still, a program might try to read <code>/dev/tty</code>, open a GUI, or use a separate protocol. This does not replace an official non-interactive interface or timeout.

### 13.3. Colors, Progress, and Buffering Change

A native tool may enable ANSI colors when stdout is a TTY, write progress using CR to stderr, and buffer data more aggressively when writing to a pipe/file. Moving from a terminal to a log collector, output ordering/timing may change, or a job may work for a long time with no new log lines appearing.

Use <code>--no-color</code>, <code>--no-progress</code>, <code>--format json</code>, or plain logging options **if the tool itself supports them**. Do not assume every tool understands the same flag names. If you need liveness monitoring, use health checks/timeouts instead of relying on a progress bar.

### 13.4. A Shell Is Not Always Needed to Invoke a Tool

Some CI runners/process APIs accept an **executable path and an argv list** directly. When piping, globbing, or shell language features are unnecessary, direct invocation reduces argument reparsing and shell profile dependencies. If a launcher accepts a command string, you must know **which shell will parse it** before quoting according to Bash/PowerShell/CMD syntax.

## 14. PowerShell: -NonInteractive and -NoProfile Solve Two Different Problems

In environments with PowerShell 7+, a typical invocation is:

~~~powershell
pwsh -NoProfile -NonInteractive -File ./job.ps1 -InputPath ./input.txt
~~~

On Windows PowerShell 5.1, the executable is typically <code>powershell.exe</code>. Pin the runtime and test the invocation in the real target environment.

| Option | What It Primarily Controls | What It Does Not Solve by Itself |
| --- | --- | --- |
| <code>-NoProfile</code> | Skips PowerShell profile scripts per startup rules | OS environment is still inherited |
| <code>-NonInteractive</code> | Disallows user-facing host prompts | Native programs can still read stdin/TTY directly |
| <code>-File</code> | Runs the script from the specified file | Does not validate parameters on its own |
| <code>-Command</code> | Runs command text through the parser | Does not guarantee quoting across launchers |
| <code>-EncodedCommand</code> | Passes command text in encoded form | Not a sanitizer or security boundary |

### 14.1. Read-Host Is Unsuitable Without Input

~~~powershell
# Do not use if the job requires non-interactive operation:
$name = Read-Host 'Enter name'
~~~

With <code>-NonInteractive</code>, many host interactions will fail instead of prompting. This is a signal to switch to <code>param()</code>, file input, or config, not a reason to disable the flag in the runner and hope someone answers.

### 14.2. -WhatIf and -Confirm Are Not Flags for Every Program

Cmdlets that support <code>ShouldProcess</code> can accept <code>-WhatIf</code> and <code>-Confirm</code>, but these flags **do not** apply to every native tool. Also, do not set confirmation preferences to blindly bypass safety checks. Choose the action and scope explicitly before putting it into CI.

## 15. PowerShell: Error Records, Exceptions, and Native Exit Codes

PowerShell does not have only text stdout/stderr; pipelines between cmdlets also pass objects and streams such as error, warning, verbose, debug, and information. A cmdlet can emit a **non-terminating error** and the script will keep running.

### 15.1. Turn Critical Errors Into Terminating Errors

~~~powershell
Get-Item -LiteralPath './input.txt' -ErrorAction Stop
~~~

<code>-ErrorAction Stop</code> generally allows <code>try/catch</code> to catch eligible cmdlet errors. <code>$ErrorActionPreference = 'Stop'</code> can be set **within the script/job that needs it**, provided its effect on other cmdlets is understood. Do not set a global preference in a user's terminal just to serve one command.

### 15.2. Native Commands Must Check the Native Exit Code

~~~powershell
# Illustration if native-tool.exe is present and authorized to run:
# & 'C:\Tools\native-tool.exe' '--check'
# $rc = $LASTEXITCODE
# if ($rc -ne 0) { exit $rc }
~~~

<code>$LASTEXITCODE</code> typically holds the exit code of the last native executable run, whereas <code>$?</code> is a Boolean flag reflecting the success of the PowerShell statement/pipeline, **not the numeric native error code**.

Different PowerShell versions have different native command error handling mechanisms, such as special options related to <code>$PSNativeCommandUseErrorActionPreference</code>. Do not copy version-dependent error-handling patterns without testing on the actual runtime; when needed, capture <code>$LASTEXITCODE</code> immediately after the native command and check it explicitly.

### 15.3. Objects Are Not Formatted Terminal Text

~~~powershell
[pscustomobject]@{
    Status = 'ok'
    Processed = 4
} | ConvertTo-Json -Compress
~~~

For machine-readable output, use JSON/CSV or a defined schema. <code>Format-Table</code> is for presentation, not a stable data protocol; parsing text table spacing in CI easily breaks when terminal width and host change.

### 15.4. Encoding and Line Endings Must Be Specified

Windows PowerShell 5.1 often uses different default encodings than PowerShell 7+, such as with <code>Out-File</code>. If JSON/reports are digitally signed, hashed, or read by Unix tools, specify encoding at the write point and verify raw bytes, BOM, and CRLF/LF. Do not assume two files that look identical in the console are byte-identical.

## 16. PowerShell: Sample Script with Explicit Input and Output

A script that checks a text file without prompting the user:

~~~powershell
param(
    [Parameter(Mandatory = $true)]
    [string] $InputPath
)

$ErrorActionPreference = 'Stop'

try {
    $resolved = Resolve-Path -LiteralPath $InputPath -ErrorAction Stop
    $fullPath = $resolved.ProviderPath

    if (-not [IO.File]::Exists($fullPath)) {
        throw 'Input must be a regular file'
    }

    $lineCount = 0
    foreach ($line in [IO.File]::ReadLines($fullPath)) {
        $lineCount++
    }

    [pscustomobject]@{
        Status = 'ok'
        LineCount = $lineCount
    } | ConvertTo-Json -Compress

    exit 0
}
catch {
    [Console]::Error.WriteLine('Job failed to read the input')
    exit 1
}
~~~

**Strengths:** <code>param()</code> provides explicit input; <code>Resolve-Path -LiteralPath</code> avoids globs; <code>ReadLines</code> reads via iterator instead of loading the entire file; JSON goes to stdout; errors go to stderr; success/failure statuses are explicitly declared.

**Limitations to remember:**

- <code>[Parameter(Mandatory=$true)]</code> can trigger a prompt when a value is missing in an interactive host; the launcher must pass full arguments or run non-interactively so missing input **fails** instead of prompting.
- Parameter binding can fail **before the script body runs**; mapping that error to an exit code depends on how the launcher invokes PowerShell and must be tested.
- The <code>ReadLines</code> reader counts **logical lines**; this differs from <code>wc -l</code> counting LF bytes if the file lacks a trailing newline.
- Reading huge files, special encodings, or concurrently modified files may require custom logic/limits; this is a demo, not a general parser for arbitrary data.
- JSON output may need a schema version when integrating multiple producers/consumers.

## 17. CMD Batch: Avoid pause, choice, and set /p in Automated Jobs

A batch file may run normally when opened in a console yet fail under Windows Task Scheduler if it waits for input from <code>pause</code>, <code>choice</code>, or <code>set /p</code>. If it is a file-processing command, use arguments:

~~~bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

if "%~1"=="" (
    echo Usage: job.cmd INPUT_FILE 1>&2
    endlocal
    exit /b 2
)

if not exist "%~1" (
    echo Input does not exist 1>&2
    endlocal
    exit /b 2
)

type "%~1"
set "task_rc=%ERRORLEVEL%"
endlocal & exit /b %task_rc%
~~~

This is a <code>.cmd</code> file run in CMD, not commands to copy line-by-line into PowerShell. <code>%~1</code> retrieves the first batch parameter with surrounding quotes stripped; <code>type</code> reads/displays the file according to CMD and code page behavior. Do not use this pattern as a processor for binary files or untrusted input paths containing arbitrary metacharacters; the CMD parser has complex multi-phase expansion and quoting.

### 17.1. setlocal/endlocal Temporarily Restores Environment Scope

~~~bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion
set "LESSON_MODE=check"

rem Do only the intended task.

endlocal
~~~

<code>setlocal/endlocal</code> scopes environment variable changes within the batch file, but **does not automatically restore cwd** after <code>cd</code>; use <code>pushd/popd</code> if needed. It does not roll back files, registry keys, or services created/modified by commands.

### 17.2. Preserve ERRORLEVEL Before Cleanup

In CMD, commands such as <code>setlocal</code>, <code>popd</code>, or logging can change status. Capture <code>%ERRORLEVEL%</code> at the right moment outside a compound block, then return the saved code intentionally.

If reading status inside a <code>( ... )</code> block, <code>%ERRORLEVEL%</code> may have been expanded **before** the command ran; delayed expansion <code>!ERRORLEVEL!</code> when enabled can reflect newer status. Do not create a real environment variable named ERRORLEVEL, and remember that <code>IF ERRORLEVEL N</code> checks **>=N**, not equal to N.

## 18. Running Over SSH and Remote Shells: An Additional Context Layer

A command run manually after SSHing into a server can behave quite differently from one executed via automation:

~~~bash
# Illustration, do not connect to external systems automatically:
# ssh server 'some-command --check'
~~~

In an interactive SSH session, you may receive a login shell, PTY, terminal width, agent forwarding, or profiles. In a non-interactive remote command, the shell may **not be an interactive login shell**, HOME/PATH may differ, and there may be no terminal.

### 18.1. Do Not Force PTY Allocation Just to Make a Command Run

SSH has options to allocate or not allocate a pseudo-terminal as needed. Allocating a PTY can change buffering, line endings, signal/job control, and how a program formats output. It **does not automatically fix** commands requiring input or unprepared credentials.

If a tool requires a TTY to log in, check whether it has a supported non-interactive authentication method; do not build automation around simulating keystrokes with secrets.

### 18.2. Do Not Bypass SSH Agent or known_hosts Verification

An unattended workflow must know the **server identity** and how to obtain credentials. Do not disable host-key checking or put private keys in logs. Manage host keys from trusted sources, use least-privileged accounts, and limit credential lifetimes.

### 18.3. Remote Command Exit Status May Differ From Target System Outcome

If the SSH connection fails, the remote shell command may **not have run at all**. The SSH command's exit code then belongs to the connection/launcher layer, not the business error of <code>some-command</code>.

If the remote command launches a background task and SSH exits, SSH status 0 does not prove the background task completed. You need a wait protocol, process/job check, or deterministic artifact.

## 19. Cron: Minimal Environment and No Developer Terminal Session

On Unix/Linux, cron runs a command on a schedule from crontab with an **environment set by cron**, not a copy of the current interactive terminal.

Example cron line for reading/understanding:

~~~crontab
# ILLUSTRATION; do not add to a real machine's crontab.
# Every day at 02:30 according to cron's timezone:
30 2 * * * /usr/bin/env bash /opt/example/jobs/check.sh
~~~

The five common time fields are **minute, hour, day of month, month, day of week**. Cron dialects/implementations vary; notably, <code>%</code> in the command field of some cron implementations has special meaning (translated to newline/stdin), so you cannot arbitrarily copy every shell command into crontab.

### 19.1. Differences to Check

| Factor | Personal Terminal | Cron Job |
| --- | --- | --- |
| PATH | May be extended by Bash profile/version manager | Often minimal per cron/config |
| Cwd | User already ran <code>cd</code> | Depends on crontab/implementation, often not project root |
| TTY/stdin | May have keyboard | Usually no TTY |
| Shell | Per current login shell | Crontab may use <code>SHELL</code> or a separate default shell |
| HOME/identity | Per session | Per account/job configuration |
| Output | Terminal display | Mail/log or collector per setup |
| Timezone | Per session/machine | Cron daemon and TZ/CRON_TZ variables depending on implementation |

**Do not assume** cron always runs Bash or loads <code>~/.bashrc</code>. If a script needs Bash, provide an appropriate shebang and explicit interpreter invocation; test in the real scheduler environment.

### 19.2. Absolute Paths and Lean Environment

In a job, explicitly define input/output locations and toolchain. If an app needs a working directory, change cwd inside the script with error handling or use a managed wrapper; do not rely on cron starting from project root.

If credentials are needed, use a secret provider suited to the account and job policy. Do not embed tokens or passwords directly in crontab when the file and output may be copied/backed up by other processes.

### 19.3. "Running the Same Command Manually" May Not Reproduce Cron

Typing <code>/opt/example/jobs/check.sh</code> in a terminal uses a different PATH, locale, HOME, network session, and permissions than cron. A good test step is to create a **process with a selective environment** under the exact identity, in a test workspace, and compare results with the real job.

Do not use <code>env -i</code> to wipe all variables and treat that as identical to cron: cron may provide its own variables, shell, and security context.

## 20. systemd Service/Timer: Process Identity and Lifecycle Managed by Service Manager

On many Linux systems, systemd can run services on a schedule via timers. A service is configured by a unit, which may include:

- <code>ExecStart=</code> with executable/arguments.
- <code>WorkingDirectory=</code> if cwd is needed.
- <code>User=</code>/<code>Group=</code> for identity.
- <code>Environment=</code> or an environment file mechanism and appropriate credential support.
- <code>Restart=</code>, timeouts, sandboxing, and dependencies per service.

### 20.1. Conceptual Structure Example, Not a Service Installation Guide

~~~ini
# ILLUSTRATION of service configuration, read/evaluate only:
[Service]
Type=oneshot
User=app-worker
WorkingDirectory=/opt/example
ExecStart=/opt/example/bin/checker --config /opt/example/config/check.json
~~~

This structure specifies **explicit paths and identity**. In systemd, <code>ExecStart</code> is normally **not a command line automatically interpreted by a shell**. Constructs like <code>|</code>, <code>&&</code>, redirection, globbing, or Bash variable expansion do not work automatically as they do when typed in Bash; use systemd's API/argument syntax, or a controlled script when a shell is truly needed.

### 20.2. A Timer Does Not Guarantee a Previous Job Has Finished

If a task takes longer than the interval or has additional triggers, you must understand the systemd service lifecycle and concurrency-avoidance mechanisms. Do not simply assume that having a timer makes every task sequential/non-overlapping in every topology.

When using a service manager, define how timeouts, cancellations, retries/restarts, logs, and exit statuses are recorded. Do not blindly add <code>Restart=always</code> to a non-idempotent task without controlling repetition.

### 20.3. Do Not Edit Production Units Just to Test a Script

This lesson does not require <code>systemctl enable</code>, <code>daemon-reload</code>, or restarting services. Those operations can alter system behavior and require authorization/approval workflows. Test script behavior first in an unprivileged process using test data and a simulated environment.

## 21. CI/CD Runner: Each Step Has Its Own Lifecycle

A YAML workflow may look like a few consecutive commands, but the launcher determines whether they run in the same shell, a new process, a new container, or a different machine. Therefore, read **the provider's contract** instead of assuming steps share state like a terminal:

~~~yaml
# PSEUDOCODE: not the syntax of a specific CI provider.
jobs:
  verify:
    steps:
      - run: ./scripts/check.sh --input fixtures/sample.txt
      - run: ./scripts/report.sh --source results/check.json
~~~

### 21.1. Common False Assumptions

- "The previous step exported PATH so the next step can definitely use it." There is no guarantee if each step spawns a separate process/environment.
- "A file I created in step 1 will definitely exist in step 2." It depends on workspace, container, artifact passing, and isolation.
- "The CI runner is logged into the cloud because the developer's machine is logged in." Credentials/sessions do not transfer automatically.
- "When a step prints an error, the workflow automatically fails." Depends on shell/error policy and exit codes.
- "The command line is parsed by Bash." The provider may use <code>sh</code>, Bash, PowerShell, or CMD depending on OS/config.
- "Using a secret in an env var is safe because the runner is CI." Secrets can still leak through output, command tracing, process arguments, or artifacts.

### 21.2. A Good Step Interface

Each step should specify:

1. **Inputs**: paths, arguments, config, secrets via the appropriate provider mechanism.
2. **Toolchain**: executable version and trusted package source.
3. **Working directory**: explicit or derived from an official workspace variable.
4. **Output**: artifact/schema and managed location.
5. **Success criteria**: exit status along with critical post-condition checks.
6. **Cleanup**: temporary resources, processes, locks.
7. **Timeout and retry policy**: bounded, never infinite.
8. **Permissions**: service account and least-privileged repo/cloud permissions.

### 21.3. Builds Running in the Same Shell vs. Each Step in a Separate Process

A single shell step may contain:

~~~bash
export LESSON_MODE=build
./build.sh
./test.sh
~~~

Here <code>test.sh</code> runs from the shell holding <code>LESSON_MODE=build</code>, unless the launcher or script actively isolates it. If the provider creates a new process for each <code>run</code> step, a variable exported in the previous step normally **does not transfer automatically** to the next step.

To genuinely pass data between steps, use the CI provider's official environment/output/artifact mechanisms instead of relying on process state surviving.

## 22. Windows Task Scheduler: "Run whether user is logged on" Is Not Like a Terminal

On Windows, Task Scheduler can run an application under a user account, logon type, and trigger different from opening PowerShell/CMD interactively.

### 22.1. Items to Specify

- **Program/script:** the actual executable, e.g., full path to <code>powershell.exe</code>, <code>pwsh.exe</code>, or a binary.
- **Arguments:** script path and parameters quoted appropriately for the launcher.
- **Start in (working directory):** where the app resolves relative paths when supported by configuration.
- **User/security options:** account, privileges, profile/desktop interaction.
- **Timeout/overlap policy:** handling long-running jobs or additional triggers.
- **Logging:** file or Event Log/collector, not relying on a console window.
- **Credentials:** mechanisms supported by Windows and the organization, not literal passwords in scripts.

Conceptual example of arguments:

~~~text
-NoProfile -NonInteractive -File "C:\Jobs\Check.ps1" -InputPath "C:\Jobs\input.txt"
~~~

This is the **arguments string for the PowerShell executable**, not a command to paste directly into the Program/script field. A common mistake is putting both the executable and arguments into the wrong field, causing the executable not to be found.

### 22.2. No Console Window Does Not Mean the Job Is Not Running

When a job runs without an interactive desktop, a <code>Read-Host</code>, MessageBox, or GUI app has no user to interact with. The task may still be running/hanging, denied, or completing with an error code without any window appearing.

Read job history/results from Task Scheduler, event logs, and purposefully designed outputs. Do not treat "Last Run Result = 0" as proof that the business artifact was created correctly; verify output per contract.

### 22.3. Drive Mappings and Network Shares May Differ

Mapped drive letters like <code>Z:</code> in an interactive user session may not exist in a task running with a different logon/session token. Use policy-approved paths/network access mechanisms, and verify share permissions and credentials used by the actual task. Do not elevate the task to administrator just to fix a drive-mapping error.

## 23. Logging: stdout, stderr, and Machine-Readable Data

A human running manually can rely on terminal colors, single-line progress, cursor movement, or aligned tables. A scheduler usually sees only **byte streams captured into logs**.

### 23.1. Do Not Mix Structured Results with Debug Lines

A command outputs JSON for the next step to read:

~~~bash
printf '{"status":"ok","count":3}\n'
~~~

If earlier the script prints:

~~~bash
printf 'Starting...\n'
~~~

on the same stdout, a consumer expecting a JSON document may fail to parse it.

Practical rules:

- **stdout:** published result per contract; if JSONL, each line must be a valid JSON value matching the schema.
- **stderr:** diagnostics, warnings, and progress intended for logs.
- **exit status:** success/failure condition read by orchestration.
- **artifacts:** durable data with explicit path, encoding, ownership, and schema.

Do not apply a rule that "stderr is always a fatal error": a tool can write progress to stderr and still return 0. Rely on status and the tool's specific contract.

### 23.2. Redirection Can Change Semantics

In Bash:

~~~bash
some-command > job.stdout.log 2> job.stderr.log
~~~

the two streams are saved separately. Another approach:

~~~bash
some-command > combined.log 2>&1
~~~

merges stderr into stdout's destination. Ordering due to buffering and write patterns can cause lines **not to match the order seen on a terminal**. If a program writes binary data to stdout, do not merge stderr into the same stream and feed it to a data parser.

**Only run these commands in a workspace with write permissions and controlled log filenames.** If the file exists, <code>></code> typically overwrites it; production logs require rotation, append policy, permissions, and concurrency handling.

### 23.3. Log Timestamps and Timezones Must Have a Convention

A time like <code>2026-01-01 08:00</code> is ambiguous without knowing the timezone. In automation, log ISO 8601 with offset or UTC, and include a correlation/job ID to correlate events.

Do not change the entire machine's locale/timezone to fix one script; configure output formatting at the job/app level and verify the target system supports it. When using <code>date</code>, note that GNU/BSD flags are not completely identical.

### 23.4. Do Not Log Secrets via Debug Tracing

~~~bash
# Do not enable global tracing if commands have secrets in args/env:
# set -x
# some-tool --token "$API_TOKEN"
~~~

<code>set -x</code> can print commands after expansion; secrets may leak into logs. Practices like printing all of <code>env</code>, <code>$PSBoundParameters</code>, or argument lists also risk exposing data.

When debugging, log **variable names**, set/unset state, sanitized paths, versions, and error codes; use provider secret masking, but do not treat masking as absolute protection for every representation of a credential.

## 24. Timeouts: Cannot Rely on the User Pressing Ctrl+C

When running manually, an operator sees a command waiting too long and can press Ctrl+C. A non-interactive job must have an **execution deadline or hung-job handling policy**.

### 24.1. There Are Multiple Types of Timeouts

| Timeout | What It Protects | Example |
| --- | --- | --- |
| Connect timeout | Connecting to a service/host | Avoiding infinite DNS/socket waits |
| Read/request timeout | Receiving a response | Backend stops returning data |
| Operation timeout | A business step | Abnormally slow compiler/test stage |
| Job deadline | Entire workflow | Scheduler/CI stops overrun jobs |
| Lock acquisition timeout | Waiting for an in-use resource | Two jobs contending for output |
| Graceful shutdown period | Time to clean up after a signal | Sending TERM before KILL if supported |

A command-layer timeout **does not automatically configure all network/library calls**, and an HTTP timeout **does not automatically guarantee the overall job stops**. Choose timeouts based on workload, data characteristics, and system SLOs.

### 24.2. GNU timeout Example on Linux

~~~bash
# Illustration for a read-only command, no system changes needed:
timeout 10s /usr/bin/true
rc=$?
printf 'Exit status: %s\n' "$rc"
~~~

With GNU coreutils <code>timeout</code>, code 124 typically indicates timeout by default; other codes depend on the command, signals, and options. macOS/BSD or Windows do not necessarily have the same <code>timeout</code> CLI/semantics. Do not assume <code>timeout 10s</code> is universally POSIX.

If the work spawns **background descendants**, check the launcher's process group/job object policy; killing the parent does not always stop all children. External resources still require reconciliation.

### 24.3. Timeouts Also Need Cleanup and Clear Status

If a job is stopped, determine:

- Were partial files written or transactions left uncommitted?
- Are child processes/servers still alive?
- Do temp/lock files need removal or does the job need to be marked interrupted?
- Will the orchestrator retry or alert an operator?
- Is timeout an expected outcome or an incident?

Do not assume <code>trap</code>/<code>finally</code> always runs during hard OS kills or power loss. Critical workflows may require **leases, TTLs, or independent backlog cleanup**.

## 25. Retries: Completely Different From Pressing Enter to Run Again

When running manually, a user can observe an error and decide to retry. Automation must define **which errors are retryable**, **how many times**, **how long to wait**, and **whether side effects could be duplicated**.

### 25.1. Classify Errors Before Retrying

| Situation Type | Automatic Retry? | Reason |
| --- | --- | --- |
| Transient network timeout | Possible, bounded | A subsequent attempt may succeed |
| HTTP 429 with Retry-After | Per contract/rate limit | Avoid amplifying load |
| Missing input file | Usually no | Retrying will not create the input |
| Missing argument | No | Configuration error |
| Policy access denied | Not by default | Retrying does not grant permissions |
| Invalid data/schema | Usually no | Input must be fixed |
| Money transfer / transaction creation | Only when idempotency is designed | Prevent duplicate transactions |
| Command committed successfully but response lost | Do not retry blindly | True state is unknown |

### 25.2. Bounded Backoff

A retry policy may include:

- Fixed **maximum attempts**.
- **Exponential backoff** or an appropriate delay.
- **Jitter** to prevent multiple workers from retrying simultaneously.
- **Overall deadline** encompassing all attempts.
- **Retryable-status classification** based on the tool/protocol contract.
- **Idempotency key** or state check when side effects exist.

Do not use an infinite <code>while true; do ...; done</code> loop without stop conditions and monitoring.

### 25.3. Bash Example Illustrating Command Status Only

~~~bash
#!/usr/bin/env bash

max_attempts=3
attempt=1

while (( attempt <= max_attempts )); do
    if /usr/bin/true; then
        printf 'Attempt %s succeeded\n' "$attempt"
        exit 0
    fi

    printf 'Attempt %s failed\n' "$attempt" >&2
    (( attempt++ ))

    if (( attempt <= max_attempts )); then
        sleep 1
    fi
done

printf 'All attempts failed\n' >&2
exit 1
~~~

This example uses <code>/usr/bin/true</code> to avoid dangerous operations; it **does not model real retry classification**. In real jobs, do not retry every nonzero exit code. Specifically, if <code>set -e</code> is enabled, a command expected to fail should run in a conditional context like <code>if ...; then ... fi</code> instead of letting the script exit prematurely.

### 25.4. Retrying an Error Does Not Mean Cleanup Failure

If an attempt creates a temporary file and fails, before retrying you must know whether that file can be reused/deleted. Do not delete another worker's files just because the name matches. Avoid retrying until you know whether the previous attempt committed/wrote output.

## 26. Idempotency: Is Re-Running the Same Job Safe?

**Idempotent** means applying the same operation repeatedly under defined conditions causes no additional changes beyond the desired state. In automation, safe repeatability is often more important than a user-friendly prompt experience.

Examples:

- Creating a directory via an operation that ensures it exists is usually easier to make idempotent than "create a new directory every time".
- Writing the same content to a managed file via controlled replacement is usually easier to make idempotent than appending a new record every time.
- Creating a cloud resource without checking if it already exists can create multiple copies.
- Sending emails/triggering deployments repeatedly requires deduplication or an idempotency key if supported by the system.

### 26.1. At-Least-Once Triggers and Uncertain State

A scheduler/queue may re-trigger a job after a connection loss, even though the previous attempt **already performed part of the side effects**. If the runner only knows "timeout", it does not necessarily know whether the command completed on the external system.

Therefore, a production job should consider:

1. Does each invocation have a stable **job ID or idempotency key**?
2. Is state checked before creating resources?
3. Can it commit via transaction/atomic rename?
4. If it crashes mid-way, can partial be distinguished from completed?
5. Is there a reconciliation mechanism when remote state is uncertain?

### 26.2. Do Not Rely on --force as Idempotency

A command that "overwrites everything without asking" may be mechanically repeatable yet still destroy someone else's changes. Idempotency must be tied to **ownership, expected version/state, and write conditions**, not simply treating <code>--force</code> as safe.

### 26.3. Manual Runs Can Be Watched by Eye; Machines Need Invariants

For example, an operation writing a report should ensure:

- The report file has a valid schema.
- The output name belongs to a job-owned directory.
- It does not overwrite artifacts outside the job scope.
- If the output already exists, there is a versioning/compare/checksum policy.
- Error codes reflect both file writing and post-write validation.

**"No prompts" is only a necessary condition, not sufficient** for automation that can be safely re-run.

## 27. Concurrency: Two Jobs Can Contend for the Same Data

In a terminal, a user typically runs once and inspects the result before running again. However, a scheduler, webhook, or CI can trigger **multiple concurrent instances**. When two jobs write to the same output path or modify the same resource, results can be unpredictable even if each job works correctly in isolation.

### 27.1. Common Race Conditions

- Both jobs check "file does not exist", then both create it; check and create are **not atomic**.
- Job A writes an artifact while Job B is reading it.
- Job B deletes Job A's temp directory because they share the same name.
- Two workers append to a log simultaneously without proper formatting/locking.
- The same cloud resource is created twice after a retry.
- Task A begins cleanup while Task B is still using A's process or files.
- One PowerShell runspace changes <code>$env:MODE</code> and another changes it back before A reads it.

### 27.2. Strategies to Avoid Conflicts

| Strategy | Suitable For | Limitations |
| --- | --- | --- |
| Scheduler-managed serial execution | Allowing only one instance at a time | Must define behavior when new triggers arrive |
| File lock | Multiple processes on the same host/compatible shared filesystem | Lock semantics differ by OS/filesystem |
| Database transaction / row lock | State updates in a database | Must design isolation level and timeouts |
| Object/version precondition | Writing versioned cloud/resources | Requires conflict handling |
| Unique temp directory | Per-run temporary data | Does not prevent overwriting shared final output |
| Idempotency key | Tasks receiving duplicate events | Needs persistent storage for keys/state |
| Queue with managed consumers | Coordinating load and retries | Delivery can repeat; idempotency still needed |

Do not choose "add a few seconds of sleep" as a primary synchronization mechanism. Sleep only changes race probability; it does not create mutual exclusion.

### 27.3. The flock Idea on Linux

On Linux with the <code>flock</code> tool, a common pattern is opening a lock file in a **managed, trusted directory** and holding the lock throughout the work:

~~~bash
# STRUCTURAL ILLUSTRATION, DO NOT RUN ON PATHS YOU DO NOT OWN:
# lock_path=/path/owned-by-job/job.lock
# exec 9>"$lock_path" || exit 2
# flock -n 9 || { printf 'Job already running\n' >&2; exit 75; }
# ... run work while fd 9 is open ...
~~~

You must verify file permissions, prevent symlink/path substitution, handle cleanup, and understand filesystem behavior. <code>flock</code> is not available on every platform; an existing lock file does not mean a lock is currently held. Exit code 75 is just a **job-chosen convention**, not a mandatory system code.

### 27.4. Do Not Use an Environment Variable as a Global Lock

Normal environment belongs to a process and is inherited when children launch; it is **not shared atomic state between independent jobs**. Setting <code>JOB_RUNNING=1</code> in a shell does not prevent a cron job in another process from starting.

## 28. Cleanup, Cancellation, and Signals When Unattended

Non-interactive does not mean never interrupted. An orchestrator may cancel a job on timeout, deploy/restart a service, or the machine may lose connectivity.

### 28.1. The Trap of "Cleanup at the End of the Script Is Enough"

~~~bash
#!/usr/bin/env bash

tmp_dir=$(mktemp -d) || exit 2
printf 'work\n' > "$tmp_dir/result.txt"

# Suppose a command in the middle fails and the script exits early:
# cleanup at the end may never run.
~~~

If cleanup is only written on the final lines, early <code>exit</code> or error paths can skip it. In Bash, an **EXIT trap** at the proper process/script scope typically runs cleanup when the shell exits along paths where the trap is executed.

### 28.2. Cleanup Pattern with Clear Ownership

~~~bash
#!/usr/bin/env bash

tmp_dir=$(mktemp -d) || exit 2

cleanup() {
    # Only delete known files created by this script.
    if [[ -f $tmp_dir/result.txt ]]; then
        rm -f -- "$tmp_dir/result.txt" ||
            printf 'Warning: failed to remove temp result\n' >&2
    fi

    rmdir -- "$tmp_dir" 2>/dev/null ||
        printf 'Warning: temp directory still exists\n' >&2
}

trap cleanup EXIT

printf 'ok\n' > "$tmp_dir/result.txt"

# ... work ...
~~~

Do not use <code>rm -rf "$tmp_dir"</code> unconditionally when the path could be empty, wrong, or contain another process's resources. If cleanup fails, preserve warning info for investigation rather than claiming the job "cleaned up properly" just because the main task returned status 0.

### 28.3. Trap/Finally Does Not Run in Every Situation

- POSIX signals like <code>SIGKILL</code> cannot be trapped to run cleanup.
- Power loss/host crashes prevent the process from running handlers.
- Some jobs may be hard-killed along with their process group/container.
- Detached children may outlive a parent that has exited.
- Cleanup itself may fail due to I/O or permission errors.

For critical resources, use **leases, TTLs, job ownership, reconciliation**, or a service manager with reclamation policies. That is a different state-management mechanism than simply using <code>trap EXIT</code>.

### 28.4. Do Not Detach a Background Job and Report "Completed"

~~~bash
some-long-task &
printf 'Started task\n'
~~~

The last line normally does not wait for the background task to finish. For automation that needs the task's result, manage PIDs/handles, use <code>wait</code> or an appropriate orchestrator API, and distinguish between **started** and **completed** states.

~~~bash
# CONCEPTUAL ILLUSTRATION:
# some-long-task &
# child_pid=$!
# wait "$child_pid"
# rc=$?
# exit "$rc"
~~~

In a script with <code>set -e</code>, a <code>wait</code> returning nonzero may cause the shell to exit depending on context; place it in proper conditional/error-handling logic so cleanup and status reporting remain controlled.

## 29. Diagnostic Table: Symptoms That Only Occur Non-Interactively

| Symptom | Common Cause | Investigation Step |
| --- | --- | --- |
| Job hangs when running in CI | Tool waiting on stdin, TTY, or network | Check stdin/timeouts, not just logs |
| Cron cannot find command | Different PATH/shell startup | Check executable path in job context |
| Config file "disappears" | Cwd/HOME differs from terminal | Check cwd and path resolution |
| Script works manually but fails permissions in scheduler | Different account/ACL/umask | Check identity and file permissions |
| Job opens editor/browser | Tool uses interactive workflow | Use official non-interactive interface |
| Remote SSH runs differently after login | Login/non-login shell and PTY | Check shell mode/env of remote command |
| Task Scheduler has no window | Job has no interactive desktop | Check scheduler status/logs |
| Script waits for password input | Auth flow requires user | Secret provider or service identity |
| Command works with sudo in terminal but not in CI | Different auth cache/TTY/policy | Check granted privileges, don't force prompts |
| Command generates report but CI falsely reports success | Exit code masked by logging/cleanup | Capture status at the exact point |
| Pipeline produces output though upstream failed | Default status takes last stage | Check pipefail/individual stage codes |
| PowerShell prints error but returns status 0 | Non-terminating error | Use intentional error handling |
| Native tool fails but PowerShell script continues | LASTEXITCODE not checked | Capture immediately after native call |
| CMD batch prints 0 though tool failed | ERRORLEVEL was overwritten | Capture early, don't read stale values in block |
| Output file has ANSI/CR | Tool chose human progress/color | Select plain/JSON mode |
| JSON parser fails due to "Starting" log | Debug mixed into stdout | Data on stdout, diagnostics on stderr |
| Output delayed, logs appear in chunks | Different buffering without TTY | Know producer flush/stream behavior |
| File hash differs between Windows/Linux | Default encoding, BOM, newline | Inspect raw bytes and writer version |
| Running same job twice creates duplicates | No idempotency | Job ID/key, state checks/transactions |
| Two runs overwrite artifacts | Same output path, missing coordination | Job-specific paths/locks |
| Job does not exit after timeout | Unmanaged detached child/process group | Inspect process tree and orchestrator shutdown |
| Retries never stop | Infinite loop, no deadline | Max attempts and overall timeout |
| Task only fails during DST clock change | Scheduler timezone/DST | Use timezone contract and test schedule |
| Service runs stale config | Long-running process not reloaded | Official lifecycle/restart policy |
| Cron email contains secrets | Env dump or command tracing | Remove secrets from logs and handle incident |
| Job only works when user has terminal open | Relies on profile, mapped drive, or GUI | Separate explicit config/identity |
| Temp files remain after crash | Cleanup handler never ran | Lease/TTL/reconcile |
| Worker A alters Worker B's env | Shared process env across threads/runspaces | Process isolation/immutable args |
| "Last Run Result" is 0 but artifact is wrong | Only checked process status | Post-check output/schema and target |

### 29.1. Layered Diagnostic Procedure

1. **Launcher:** who launches it, when, and under what account?
2. **Shell/runtime:** Bash, POSIX sh, PowerShell 5.1/7+, CMD, or direct native?
3. **TTY/stdin:** is there a terminal, is stdin closed, or is a pipe open?
4. **Cwd/PATH:** which paths are actually resolved?
5. **Environment/locale:** are all truly required variables present?
6. **Secrets/identity:** is the credential provider available in this job context?
7. **Arguments:** are any flags missing, or are there hidden prompts/confirmations?
8. **Streams:** did stdout, stderr, or log buffering/formatting change?
9. **Exit/status:** did the main command actually run, or was its status masked?
10. **Side effects:** outputs, locks, temporary data, background children?
11. **Orchestration:** timeouts, retries, overlap policy, cancellation?
12. **Reproduction:** run a controlled test with equivalent user/env/cwd/input, changing one factor at a time.

Do not conclude from a single "No such file or directory" message that a file is always missing; it could be the executable interpreter, cwd, PATH, or an argument containing unusual characters. When in doubt, trace the command's path **and** data in the exact target process.

## 30. Safe Hands-On Experiments: Creating a "No Human Input" Environment

The experiments below prefer temporary shells/processes, require no root, do not modify cron/systemd/Task Scheduler, do not alter User/Machine PATH, and do not read sensitive data. Run them in a **test workspace** and adjust paths by OS. They primarily help observe *differences*, rather than claiming to fully simulate the permissions or policies of a production runner.

### 30.1. Experiment A — Bash Interactive Flag and TTY Are Two Separate Questions

~~~bash
printf 'Shell flags: %s\n' "$-"

case $- in
    *i*) printf 'Interactive Bash\n' ;;
    *)   printf 'Noninteractive Bash\n' ;;
esac

if [[ -t 0 ]]; then
    printf 'stdin: terminal\n'
else
    printf 'stdin: not terminal\n'
fi

if [[ -t 1 ]]; then
    printf 'stdout: terminal\n'
else
    printf 'stdout: not terminal\n'
fi
~~~

**Question:** in a terminal, <code>$-</code> contains <code>i</code> and stdin/stdout have a TTY. If you pipe stdout, where might the result change?

**Hint:** stdout may no longer be a terminal, while the shell interactive flag and stdin retain their other properties. Do not assume all factors always go together.

### 30.2. Experiment B — stdin EOF vs. stdin With Data

~~~bash
printf 'Alice\n' | (
    if IFS= read -r name; then
        printf 'Received: %s\n' "$name"
    else
        printf 'EOF before input\n' >&2
    fi
)
~~~

And:

~~~bash
(
    if IFS= read -r name; then
        printf 'Received: %s\n' "$name"
    else
        printf 'EOF before input\n' >&2
    fi
) </dev/null
~~~

**Expected:** the first example reads <code>Alice</code>; the second hits EOF. Neither experiment requires pressing a key. However, a pipe with a producer that has not closed and has not sent data yet can block the reader—a timeout is required in real operations.

### 30.3. Experiment C — Minimal Environment Without Changing the Parent

~~~bash
export LESSON_MODE=caller

env -i \
    PATH=/usr/bin:/bin \
    HOME=/tmp \
    LESSON_MODE=job \
    /bin/sh -c '
        printf "Child mode=%s\n" "$LESSON_MODE"
        printf "Child HOME=%s\n" "$HOME"
    '

printf 'Caller mode=%s\n' "$LESSON_MODE"
unset LESSON_MODE
~~~

**Expected:** the child receives <code>LESSON_MODE=job</code>; the parent remains <code>caller</code> until the variable is cleaned up. This is an **environment-filtering** experiment, not a full simulation of sudo/cron/CI. If <code>LESSON_MODE</code> already existed earlier, restore the old value instead of simply unsetting it.

### 30.4. Experiment D — Cwd Is Decided by the Launcher

~~~bash
(
    cd /tmp || exit 2
    printf 'Inside cwd=%s\n' "$PWD"
)

printf 'Outside cwd=%s\n' "$PWD"
~~~

**Expected:** the subshell's cwd differs from the caller's; after exiting, the caller remains in its original location. Replacing <code>( ... )</code> with <code>{ ...; }</code> in Bash can alter the caller's cwd. The experiment creates or deletes no files.

### 30.5. Experiment E — Pipeline Failure Where stdout Still Prints

~~~bash
(
    set +e
    false | cat
    rc=$?
    printf 'Default pipeline code=%s\n' "$rc"
)
~~~

Compared with:

~~~bash
(
    set +e
    set -o pipefail
    false | cat
    rc=$?
    printf 'With pipefail code=%s\n' "$rc"
)
~~~

**Expected in Bash:** the first command typically returns pipeline status 0 from <code>cat</code>; the second reflects the failure of <code>false</code>. Using a subshell avoids changing options in the current Bash study session.

### 30.6. Experiment F — Exit Status Differs From Log Content

~~~bash
(
    printf 'Success message\n'
    exit 7
)
rc=$?
printf 'Actual exit code=%s\n' "$rc"
~~~

**Expected:** the log shows "Success message" yet <code>rc=7</code>. This is why text content is never used in place of exit status.

### 30.7. Experiment G — A Script Without Keyboard Input

If you have a script designed to accept an exact file input, call it from Bash with empty stdin:

~~~bash
# Illustration for the script created in section 12:
# ./count-lf.sh /absolute/path/to/sample.txt </dev/null
~~~

**Expected:** with valid input, the script runs without prompting. With a missing argument, the script prints usage/status 2. If the script waits for input, it violates the non-interactive contract.

### 30.8. Experiment H — PowerShell -NonInteractive Detects Prompts

On a machine with PowerShell 7+:

~~~powershell
# Illustration only. Expected to fail when Read-Host is needed:
pwsh -NoProfile -NonInteractive -Command 'Read-Host "Enter name"'
~~~

**Expected:** a session without an interactive interface must report a host prompt error per PowerShell behavior rather than reading a name from the keyboard. Exact behavior/exit code depends on version and how the host invokes it; read sanitized messages when testing.

### 30.9. Experiment I — Native Exit Code in PowerShell on Windows

~~~powershell
cmd.exe /d /c exit /b 7
$rc = $LASTEXITCODE
Write-Output "Native exit code: $rc"
~~~

**Expected:** <code>$rc=7</code>. If you run another native tool before capturing, <code>$LASTEXITCODE</code> can change. On Linux/macOS there is no <code>cmd.exe</code>; use an equivalent native executable for that platform.

### 30.10. Experiment J — CMD Batch Without Using pause

In a test batch file:

~~~bat
@echo off
setlocal
if "%~1"=="" (
    echo Missing argument 1>&2
    endlocal
    exit /b 2
)
echo Received argument
endlocal
exit /b 0
~~~

**Expected:** invoking the file with no argument returns status 2 immediately; with an argument it returns 0 without waiting for a keypress. This is a very simple sample, not a CMD input processor for all special characters.

### 30.11. Experiment K — Timeout Has a Different Error Code Than the Task

On a system with GNU coreutils:

~~~bash
timeout 1s sleep 5
rc=$?
printf 'Timed command status: %s\n' "$rc"
~~~

**Expected:** with default GNU <code>timeout</code>, it typically returns 124 after timing out. Do not assume that code was emitted by <code>sleep</code> itself; timeout is a launcher layer. Do not generalize code 124 to every timeout tool on every OS.

### 30.12. Experiment L — Explicit Input Schema Helps Jobs Re-Run

Instead of a program asking "which file to use?", create a small fixture in a directory you own and invoke the script using an **absolute path**. Then:

1. Invoke the script twice with the same fixture.
2. Compare stdout, exit codes, and created files.
3. Check whether any prompt appears.
4. Invoke once with a nonexistent input to observe the error path.
5. Invoke from a different cwd to verify the script does not depend on the terminal directory.
6. Run with stdin <code>/dev/null</code> if the script does not need stdin.

**Guided answer:** a job with a well-defined input/output contract, independent of cwd, returning nonzero error on bad input, is far easier for a scheduler to orchestrate than a script that must ask a user. If there are side effects, idempotency and resource ownership must still be checked.

### 30.13. Experiment M — Separating stderr and stdout

~~~bash
(
    printf 'result=ok\n'
    printf 'warning: demo\n' >&2
) > /dev/null
~~~

**Expected:** stdout is discarded, while stderr may still appear on the terminal. If run under a scheduler, stderr may go into a separate log. Do not push errors to stdout just so users see them during manual runs.

### 30.14. Experiment N — One Clean Run Does Not Prove No Race Exists

**Question:** two jobs both check that an output does not exist, then both write the file. Why does running sequentially 100 times cleanly still not prove concurrent runs are safe?

**Answer:** checking "file does not exist" and writing the file are two steps that can interleave. You need an atomic operation, lock, or appropriate version precondition. Do not create production/cloud resources to reproduce this; simulate the logic with test data in a controlled environment.

## 31. Self-Check Exercises and Answers

### Exercise 1. Does having no terminal mean a shell is non-interactive?

**Answer:** not entirely. Interactive mode is a shell property, while TTY is a property of a file descriptor/terminal. A non-interactive Bash instance can be allocated a PTY; an interactive shell can have stdout redirected to a pipe.

### Exercise 2. Does an interactive shell guarantee stdin/stdout/stderr are all TTYs?

**Answer:** no. A user can redirect or pipe one stream while leaving the others attached to the terminal.

### Exercise 3. Does cron automatically read the user's ~/.bashrc?

**Answer:** this must not be assumed. Startup behavior depends on the launcher/shell mode. Jobs must declare their critical dependencies themselves.

### Exercise 4. Why does a relative path work manually but fail as file-not-found in CI?

**Answer:** cwd differs. Relative paths resolve against the process cwd, not automatically relative to the script file's location. Use explicit paths or change cwd inside the script with error checking.

### Exercise 5. When a job is missing a required input, what should it do?

**Answer:** fail fast with a nonzero exit code and a message describing how to supply the input; do not wait for a prompt. Do not silently pick an untrusted default file when there is a risk of operating on the wrong target.

### Exercise 6. A tool asks before overwriting; should --force be used for automation?

**Answer:** not by default. You must know what <code>--force</code> does, which targets may be overwritten, and whether rollback exists. Non-interactive execution is not a reason to bypass safety checks.

### Exercise 7. Does /dev/null guarantee no program can prompt a user?

**Answer:** no. It only makes stdin read EOF; a program can still open <code>/dev/tty</code>, a GUI, or another input mechanism.

### Exercise 8. Why can a pipeline return 0 even though the producer failed?

**Answer:** in default Bash, pipeline status usually comes from the last command. <code>pipefail</code> changes that rule; if you need the status of each stage, collect them separately.

### Exercise 9. Does set -e guarantee catching all Bash errors?

**Answer:** no. Contextual exceptions exist such as <code>if</code>, AND/OR lists, pipelines, function calls, and command substitutions. Critical error handling requires explicit logic.

### Exercise 10. Does PowerShell -NoProfile create a completely fresh environment?

**Answer:** no. It only skips profile startup per PowerShell rules. The process can still inherit environment from the launcher; pass/restrict required variables per job policy.

### Exercise 11. Does PowerShell -NonInteractive automatically supply answers to Read-Host?

**Answer:** no. Inappropriate host prompts can be rejected and cause errors because the job lacks input. Use parameters/configuration.

### Exercise 12. How does PowerShell $LASTEXITCODE differ from $? ?

**Answer:** <code>$LASTEXITCODE</code> is usually the numeric exit code of the most recent relevant native executable; <code>$?</code> is a Boolean flag for the success of a PowerShell statement/pipeline. Do not use them interchangeably.

### Exercise 13. Does CMD IF ERRORLEVEL 2 mean exactly equal to 2?

**Answer:** no. It checks whether ERRORLEVEL is **at least 2**. For exact equality, capture and compare explicitly.

### Exercise 14. Why can't Task Scheduler read a mapped drive that works in a terminal?

**Answer:** a mapped drive may belong to a different user/session; the task uses a different logon type/token. Use policy-approved network access for the target account.

### Exercise 15. If a job returns 0, is the artifact guaranteed to be correct?

**Answer:** no. You must post-check that the output exists in the right place, schema/content are valid, and defined business conditions hold. Status 0 is one signal, not complete proof of success.

### Exercise 16. Is a tool printing a progress bar to stderr always an error?

**Answer:** no. Stderr is a diagnostic channel, and a tool can use it for progress or warnings while still returning 0. Do not parse raw stderr text alone as an API status.

### Exercise 17. On timeout, is an immediate retry always safe?

**Answer:** no. The previous attempt may have completed its side effects while the response never arrived. You need an idempotency key/state check and a bounded retry policy.

### Exercise 18. Why can two runs generating a report fail when each isolated run works?

**Answer:** race conditions, shared paths, and lack of coordination. You need locking/serialization, version preconditions, or separate owned output paths.

### Exercise 19. When CI cancels a job, is a trap guaranteed to run?

**Answer:** no. SIGKILL, crashes, or forced termination can prevent cleanup from running; use lifecycle/TTL/reconciliation for critical resources.

### Exercise 20. When should a shell be omitted from a workflow?

**Answer:** when you only need to invoke an executable with well-defined arguments and the launcher API supports it, running directly reduces quoting, profile, command substitution, and shell injection issues. When shell orchestration is needed, control the parser and environment appropriately.

## 32. Checklist for Turning a Manual Command Into a Non-Interactive Job

### 32.1. Launcher and Identity

- **Identify the real launcher**: terminal, cron, systemd, CI, Task Scheduler, SSH, or API.
- **Identify the shell and version**: Bash, POSIX sh, PowerShell 5.1/7+, CMD, or direct executable.
- **Identify account and permissions**: UID/GID, service account, file ACLs, network permissions.
- **Do not assume a desktop or TTY exists**; check stdin/stdout/stderr per contract.
- **Do not rely on a developer's login session** for available credentials or command aliases.
- **Do not escalate privileges just to make a job run**; choose least privilege.
- **Have clear rules for timezone, DST schedules, and duplicate triggers**.

### 32.2. Inputs and Configuration

- **All required inputs must be explicit**: arguments, config, data files, or streams.
- **Missing input must fail fast**, without waiting for a prompt.
- **Do not auto-confirm destructive operations** simply because no human is present.
- **Know the exact semantics of flags** like <code>--yes</code>, <code>--force</code>, <code>--non-interactive</code> if used.
- **Separate stdin data from prompt answers**; do not consume the data stream by mistake.
- **Do not pass passwords/secrets via stdin, argv, or logs carelessly**.
- **Configure versions/toolchains per job**, avoiding reliance on personal profiles.
- **Do not allow untrusted input to become shell code** via <code>eval</code>, <code>sh -c</code>, or CMD reparsing.

### 32.3. Paths and Environment

- **Know the cwd when the job runs**; do not assume it is the script directory.
- **Quote paths containing whitespace** using the active shell's syntax.
- **Do not use relative paths outside the contract**; prefer deterministic paths for artifacts.
- **Verify executable paths and versions** instead of only knowing the command name.
- **Do not assume PATH, HOME, LANG, LC_* match the terminal**.
- **Treat cron, service, CI, container, and SSH environments as distinct**.
- **Do not print the entire environment into logs** just to debug.
- **Do not alter User/Machine/profile PATH** to fix a short-term job if process-level configuration works.

### 32.4. Output, Errors, and Streams

- **Use stdout for schema-defined data**, stderr for diagnostics when appropriate for the tool.
- **Do not print progress text onto stdout of a JSON/CSV consumer**.
- **Return clear exit statuses** for missing input, permission errors, data errors, and application failures.
- **Capture status immediately** before logging/cleanup can mask the error code.
- **For Bash pipelines, consider pipefail and per-stage statuses**.
- **For PowerShell, distinguish error records from native LASTEXITCODE**.
- **For CMD, save ERRORLEVEL at the right expansion phase** and return via <code>exit /b</code>.
- **Verify output artifacts beyond process exit**: schema, content, version, and write location.
- **Specify encoding/newlines** when output bytes matter to downstream consumers.

### 32.5. Bounds and Reliability

- **Have deadlines/timeouts** for commands and jobs without relying on a user's Ctrl+C.
- **Bounded retries**, only for appropriate errors and with backoff.
- **Have idempotency or deduplication** when events/triggers can repeat.
- **Do not let jobs overwrite shared resources** without locks/versions/serialization.
- **Do not use a process env variable as a concurrent lock between jobs**.
- **Use dedicated temp paths** and explicit resource ownership.
- **Clean up along all handleable exit paths**, without assuming SIGKILL/crashes will run traps.
- **Record residual state** if cleanup fails, with reconciliation/TTL when needed.
- **Manage background children properly across their lifecycle**, never printing "done" right after starting them.

### 32.6. Testing Before Putting Into a Scheduler

- **Test valid input** and verify machine-readable output.
- **Test missing/extra arguments** and confirm fast failure.
- **Test stdin at EOF**, no TTY, and stdout redirected to a file.
- **Test filenames with spaces**, different cwd, and minimal PATH where applicable.
- **Test with a lower-privileged account**; do not widen permissions when errors occur.
- **Test without network/credentials** to verify failure handling.
- **Test failing pipeline stages**, cmdlet errors, and native exit codes.
- **Test timeouts/cancellations under safe conditions**, checking cleanup and status.
- **Test double or concurrent triggers** using isolated fixtures.
- **Test output encoding, locale, and timezone** if consumers depend on them.
- **Test on the runner's real runtime/OS/version**, not only on a laptop.
- **Maintain secret masking and auditing** in all tests.
- **Have rollback and clear success/failure criteria** before enabling real scheduling.

### 32.7. Seven Questions for Self-Review

1. **If nobody is sitting at the machine**, could any prompt, window, browser, or undeclared input make the command wait?
2. **If launched from a different directory and under a different account**, are all paths and permissions still right?
3. **If PATH/profile/locale differ from the terminal**, will the required tools still be found and interpret data properly?
4. **If a command mid-pipeline fails**, will the scheduler receive nonzero or will the error be masked?
5. **If the job times out or runs twice**, does data remain consistent and do resources have clear owners?
6. **If logs are sent to a centralized system**, are there any secrets, ANSI controls, or unparseable output?
7. **Without looking at the terminal**, does the operator have sufficient status, event IDs, artifact validation, and diagnostics to know what the job did?

---

**Key takeaway:** **Manual execution** typically relies on a human-attended terminal session, shell profiles, cwd, PATH, credentials, and immediate feedback. **Non-interactive execution** is not merely removing prompts: it requires **explicit input and configuration, clear identity and paths, no TTY dependence, machine-readable status and output, bounded timeouts/retries, safe repeatability, concurrency control, and cleanup**. A Bash script that works after <code>cd</code> and <code>source</code> will not automatically run right in cron; a PowerShell script using <code>Read-Host</code> does not become unattended by adding <code>-NoProfile</code>; a batch file printing "Success" does not prove Task Scheduler received the right <code>ERRORLEVEL</code>. Treat **launcher + environment + arguments + streams + side effects + exit status** as a testable contract. Designing this contract properly keeps automation safe, reproducible, and easy to diagnose instead of merely "working once on my machine".