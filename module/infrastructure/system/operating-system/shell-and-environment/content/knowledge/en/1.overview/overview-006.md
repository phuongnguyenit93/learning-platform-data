# Interactive Shells vs. Shells for Automation

## 1. Why Distinguish Between These Two Ways of Using a Shell?

A **shell** is a program that accepts commands, parses syntax, and asks the operating system to run commands. When you open a Terminal window to try out commands, you are typically working with an **interactive shell**. When a job is run by a scheduler, a CI/CD pipeline, or a prepared script, the shell typically operates in **non-interactive** mode.

When learning the command-line environment, making this distinction helps explain why the exact same command can work fine when typed manually yet fail inside a script: different environment variables, different working directory, startup configurations not loaded, a program waiting for keyboard input, or errors not reported via the expected exit code.

After this lesson, you will be able to:

- Distinguish a shell, a terminal, an interactive session, and a script-running process.
- Explain two independent Bash attributes: **interactive/non-interactive** and **login/non-login**.
- Identify the configuration sources, working directory, environment variables, and `PATH` that a script actually receives.
- Write and invoke Bash or PowerShell scripts with explicit inputs, outputs, exit codes, and error handling.
- Recognize common bugs when turning a manual operation into an automated job.

## 2. What Is an Interactive Shell?

An interactive shell session is designed to communicate directly with a human user. It typically displays a command *prompt*, supports command history, auto-completion, line editing, and session-specific conveniences.

Example in Bash:

~~~bash
pwd
cd ~/projects
ls -la
history
~~~

Example in PowerShell:

~~~powershell
Get-Location
Set-Location ~/projects
Get-ChildItem -Force
Get-History
~~~

The user observes the output, adjusts the command, and runs it again. This model is suited for exploring a system, checking paths, diagnosing issues, and quickly testing an operation.

**The terminal is not the shell.** A terminal or terminal emulator provides the input/output interface and may allocate a terminal device (*TTY*). Bash, Zsh, or PowerShell are command-interpreter programs running inside it or invoked from another environment. A terminal can run a non-shell program; a shell can also run without a terminal.

### 2.1. Non-Interactive Shells

A non-interactive shell reads commands from a script file, command-line arguments, or an input stream, executes them, and returns control to the calling process:

~~~bash
bash ./report.sh ./data/input.txt ./out/report.txt
bash -c 'printf "Hello from script\n"'
~~~

~~~powershell
pwsh -NoProfile -NonInteractive -File ./report.ps1 -InputPath ./data/input.txt -OutputPath ./out/report.txt
pwsh -NoProfile -NonInteractive -Command 'Write-Output "Hello from script"'
~~~

A script can be invoked from an open terminal window and still run as a **non-interactive program**. Conversely, depending on how it is launched, a shell can be forced into interactive mode even without a TTY. Therefore, **having a terminal window**, **having a TTY**, and **the shell running in interactive mode** are three separate conditions to check independently.

| Aspect | Interactive shell | Shell for automation |
| --- | --- | --- |
| Controller | User types, reads output, and adjusts | Script, scheduler, CI runner, or calling program |
| Input | Manually typed commands, sometimes Q&A prompts | Explicit parameters, files, stdin, environment variables |
| Common dependencies | Prompt, history, aliases, personal profile | Explicitly declared programs and configuration |
| Desired outcome | Easy to operate, easy to inspect | Repeatable, verifiable, runs unattended |
| Error handling | User reads messages and decides | Script reports errors via stderr and exit codes; caller handles them |
| Example | Opening Bash and typing commands to inspect logs | Nightly scheduled script, CI job checking a project |

Non-interactive **does not mean** safe or fully automated. A script can still invoke a command that prompts for a password, waits on keyboard input, or opens an editor. Such dependencies must be removed or configured before running unattended.

## 3. Interactive and Login Are Two Distinct Attributes

For Bash, separate:

1. **Interactive vs. non-interactive:** whether the shell is conducting an interactive session with a user or executing a list of commands/script.
2. **Login vs. non-login:** whether the shell was initialized as a login session, which determines the corresponding set of startup files.

| Bash mode | Example invocation | Startup files typically involved |
| --- | --- | --- |
| Interactive + login | <code>bash --login -i</code> | <code>/etc/profile</code>, then the first existing file among <code>~/.bash_profile</code>, <code>~/.bash_login</code>, <code>~/.profile</code> |
| Interactive + non-login | <code>bash -i</code> | <code>~/.bashrc</code> |
| Non-interactive + non-login | <code>bash ./task.sh</code>, <code>bash -c '...'</code> | Usually does not source the files above; may source the file specified by <code>BASH_ENV</code> |
| Non-interactive + login | <code>bash --login ./task.sh</code> | Corresponding login configuration files |

This is how Bash behaves under normal conditions. Other shells (Zsh, Dash, Fish), Bash invoked as <code>sh</code>, and some remote-launch scenarios have their own rules. Do not apply this table blindly to every shell.

In practice, <code>~/.bash_profile</code> sometimes explicitly sources <code>~/.bashrc</code>. That depends on **the contents of the user's configuration file**, not because every login shell loads <code>~/.bashrc</code> by default.

A common mistake is setting variables or aliases only in <code>~/.bashrc</code> and assuming a job run via <code>bash ./task.sh</code> will see them. If a script needs configuration, pass that configuration explicitly or load the application's dedicated config file.

### 3.1. Checking Mode Yourself in Bash

~~~bash
case $- in
  *i*) printf 'Bash dang o che do interactive\n' ;;
  *)   printf 'Bash dang o che do non-interactive\n' ;;
esac

if [[ -t 0 ]]; then
  printf 'stdin dang noi voi terminal\n'
else
  printf 'stdin khong noi voi terminal\n'
fi
~~~

In Bash, <code>$-</code> contains the active flags; the letter <code>i</code> indicates interactive mode. The condition <code>[[ -t 0 ]]</code> only checks whether **file descriptor 0 (stdin)** is connected to a terminal. The two checks answer **two different questions**.

Try running:

~~~bash
bash -c 'case $- in *i*) echo interactive ;; *) echo non-interactive ;; esac'
bash -i -c 'case $- in *i*) echo interactive ;; *) echo non-interactive ;; esac'
~~~

The first command usually prints <code>non-interactive</code>; the second prints <code>interactive</code>. Without a TTY, Bash may emit a job-control warning on the second invocation; that warning does not change the meaning of the interactive flag.

### 3.2. Profiles in PowerShell

PowerShell has a *profile* system to configure sessions, typically used for prompts, helper functions, modules, or personal aliases. The <code>$PROFILE</code> variable lets you inspect the profile path for the current session. Profile scope varies by machine, PowerShell version, and host.

For automated tasks, an explicit invocation is:

~~~powershell
pwsh -NoProfile -NonInteractive -File ./task.ps1
~~~

<code>-NoProfile</code> skips loading profiles on startup; <code>-NonInteractive</code> disables interactive prompting and prevents user-prompt operations from proceeding as in a normal interactive session. Depending on child programs invoked, separate configuration may still be needed to avoid child-program prompts.

<code>pwsh</code> is the modern PowerShell executable, available on Windows, Linux, and macOS. Windows also has <code>powershell.exe</code> for Windows PowerShell 5.1; do not assume all behaviors between the two versions are identical.

## 4. The Execution Environment Determines Script Stability

Each process typically receives a copy of the environment from its parent process. The shell also has a current working directory, the list of commands discoverable in `PATH`, the privileges of the running account, and how stdin/stdout/stderr are wired.

### 4.1. Working Directory and Paths

A relative path is resolved relative to the **current working directory**, not automatically relative to the directory containing the script.

~~~bash
pwd
bash ./scripts/report.sh ./data/log.txt ./out/report.txt
~~~

If a scheduler runs from a different directory, <code>./data/log.txt</code> may not exist. You can solve this with absolute paths, passing the root directory explicitly, or deliberately setting the working directory at runtime.

If a Bash script needs to access a file located next to itself, it can determine the script directory when the path does not traverse symbolic links:

~~~bash
script_dir=$(cd -- "$(dirname -- "$0")" && pwd)
config_path="$script_dir/config.txt"
~~~

In PowerShell, <code>$PSScriptRoot</code> is the directory path containing the running script file:

~~~powershell
$configPath = Join-Path $PSScriptRoot 'config.json'
~~~

Choose a consistent path convention; never let a job depend on whichever directory the runner happens to be in.

### 4.2. PATH and Invoked Programs

`PATH` is the list of directories the OS/shell searches for programs when you specify only a command name. A command may work in a terminal because a profile added a tool directory to `PATH`, yet fail in a scheduler that has a minimal `PATH`.

~~~bash
printf '%s\n' "$PATH"
command -v python3
~~~

~~~powershell
$env:PATH
Get-Command git
~~~

These examples only illustrate how to inspect; whether <code>python3</code> or <code>git</code> is present depends on the machine. For critical jobs, verify required tools at the start of the script, pick the appropriate version, and configure `PATH` where the job is invoked.

Do not confuse environment variables with variables that exist only inside the shell:

~~~bash
mode=local
export REPORT_MODE=ci
bash -c 'printf "REPORT_MODE=%s\n" "$REPORT_MODE"'
~~~

~~~powershell
$mode = 'local'
$env:REPORT_MODE = 'ci'
pwsh -NoProfile -NonInteractive -Command '$env:REPORT_MODE'
~~~

In Bash, <code>export</code> marks a variable to be passed to child processes. In PowerShell, the <code>$env:</code> namespace accesses environment variables inherited by child processes. Local variables like <code>mode</code> do not automatically become environment variables. Modifying `PATH` or environment variables inside a child process also does not update the parent process's environment upward.

### 4.3. Quoting and Passing Parameters

Job inputs may contain spaces, wildcard characters, or characters with special meaning to the shell.

~~~bash
input_file='./du lieu/nhat ky.txt'
wc -l < "$input_file"
~~~

~~~powershell
$inputFile = '.\du lieu\nhat ky.txt'
Get-Content -LiteralPath $inputFile
~~~

In Bash, double quotes around variable references keep a path as a single argument; where appropriate, use <code>--</code> to end options for utilities that support it. In PowerShell, <code>-LiteralPath</code> is generally appropriate when user-supplied paths may contain <code>[</code>, <code>]</code>, or wildcard characters.

Do not concatenate external data into a command line and execute it via <code>eval</code> (Bash) or <code>Invoke-Expression</code> (PowerShell). Pass **values via parameters**; that also makes the script easier to test and verify.

## 5. Designing Scripts for Automated Execution

An automated job should have a clear **execution contract**: what inputs it requires, where it writes outputs, what it emits to stdout/stderr, and which exit codes it returns on success or failure.

### 5.1. Bash Example: Line-Count Report

Create <code>report.sh</code>:

~~~bash
#!/usr/bin/env bash
set -euo pipefail

if (( $# != 2 )); then
  printf 'Cach dung: %s <input-file> <output-file>\n' "$0" >&2
  exit 2
fi

input_file=$1
output_file=$2

if [[ ! -f "$input_file" || ! -r "$input_file" ]]; then
  printf 'Khong the doc file: %s\n' "$input_file" >&2
  exit 2
fi

mkdir -p -- "$(dirname -- "$output_file")"
line_count=$(awk 'END { print NR + 0 }' "$input_file")
printf 'So dong: %s\n' "$line_count" > "$output_file"

printf 'Da tao bao cao: %s\n' "$output_file"
~~~

Run with Bash:

~~~bash
bash ./report.sh './data/nhat ky.txt' './out/bao cao.txt'
printf 'Ma thoat: %s\n' "$?"
~~~

Rationale behind decisions in the script:

- <code>#!/usr/bin/env bash</code> declares Bash when the script is executed directly in an environment supporting shebangs. Invoking <code>bash ./report.sh</code> specifies the interpreter right in the command line.
- <code>set -euo pipefail</code> helps catch several bugs early: exiting when commands fail in Bash-defined contexts, reporting unset variables, and surfacing failures in pipelines. It is a helper, **not a substitute for explicit error handling**; <code>-e</code> behavior has exceptions in conditionals, pipelines, and other contexts.
- <code>$#</code> checks the argument count; <code>$1</code> and <code>$2</code> hold the first two arguments.
- Double quotes preserve paths with spaces as single arguments.
- <code>printf ... >&2</code> writes error messages to stderr; <code>exit 2</code> signals failure.
- <code>awk</code> counts line records, including a final line not ending in a newline; the report goes to a file, while stdout carries the status message.

This task requires no aliases, history, or user prompts. It still depends on utilities such as <code>dirname</code>, <code>mkdir</code>, and <code>awk</code>, so the target environment must provide compatible tools. The <code>--</code> syntax in the example fits common GNU utilities on Linux; verify compatibility if targeting a different utility suite.

### 5.2. PowerShell Example: Same Input/Output Contract

Create <code>report.ps1</code>:

~~~powershell
param(
    [Parameter(Mandatory = $true)]
    [string]$InputPath,

    [Parameter(Mandatory = $true)]
    [string]$OutputPath
)

$ErrorActionPreference = 'Stop'

try {
    if (-not (Test-Path -LiteralPath $InputPath -PathType Leaf)) {
        throw "Khong tim thay file: $InputPath"
    }

    $lineCount = 0
    Get-Content -LiteralPath $InputPath | ForEach-Object {
        $lineCount++
    }

    $parent = Split-Path -Path $OutputPath -Parent
    if ($parent) {
        New-Item -ItemType Directory -Path $parent -Force | Out-Null
    }

    "So dong: $lineCount" |
        Set-Content -LiteralPath $OutputPath -Encoding utf8

    Write-Output "Da tao bao cao: $OutputPath"
    exit 0
}
catch {
    [Console]::Error.WriteLine($_.Exception.Message)
    exit 1
}
~~~

Run with PowerShell:

~~~powershell
pwsh -NoProfile -NonInteractive -File ./report.ps1 -InputPath './data/nhat ky.txt' -OutputPath './out/bao cao.txt'
$LASTEXITCODE
~~~

<code>param</code> declares mandatory parameters; <code>-LiteralPath</code> handles the supplied paths accurately; <code>$ErrorActionPreference = 'Stop'</code> turns many cmdlet errors into terminating errors catchable by <code>catch</code>. The <code>catch</code> block prints the message to stderr and exits with code 1.

The Bash version uses <code>awk</code>, while the PowerShell version reads line by line through a pipeline. Both illustrate the input/output contract; performance, text encoding rules, and line definitions can vary across tools/versions. When strict cross-platform parity is required, define the data format explicitly and test with empty files, blank lines, UTF-8, and final lines without trailing newlines.

> **Note:** You do not have to turn every interactive command into a script immediately. A sound workflow is to try the commands in a terminal, define inputs and outputs, put them into a script, and test with a fresh run using explicit parameters.

## 6. stdin, stdout, stderr, and Exit Codes

A command-line process typically has three standard streams:

| Stream | Unix file descriptor | Role |
| --- | --- | --- |
| stdin | <code>0</code> | Input data, possibly from keyboard, file, or pipeline |
| stdout | <code>1</code> | Normal output, which can be fed to the next command |
| stderr | <code>2</code> | Error/diagnostic messages, which can be logged separately |

Bash example:

~~~bash
bash ./report.sh ./data/input.txt ./out/report.txt > ./run.log 2> ./error.log
result=$?
printf 'Exit code: %s\n' "$result"
~~~

<code>></code> redirects stdout, while <code>2></code> redirects stderr. An exit code is typically 0 for success; non-zero indicates failure according to the program's contract. In Bash, <code>$?</code> holds the exit code of the **most recently executed command**, so read or save it immediately after the command being checked.

In PowerShell:

~~~powershell
pwsh -NoProfile -NonInteractive -File ./report.ps1 -InputPath ./data/input.txt -OutputPath ./out/report.txt
$exitCode = $LASTEXITCODE
if ($exitCode -ne 0) {
    Write-Error "Job that bai voi ma thoat $exitCode"
}
~~~

<code>$LASTEXITCODE</code> is the exit code of a native program or script invoked via an appropriate mechanism; it may still hold the value from a previous native command if nothing has updated it yet. Therefore, read it immediately after the command being checked. For PowerShell cmdlets, errors also involve exceptions, <code>-ErrorAction</code>, and <code>$?</code>; do not use <code>$LASTEXITCODE</code> as a universal status indicator for all cmdlets.

### 6.1. Pipelines Can Mask Errors

In Bash, a pipeline's default exit code is the exit code of its last command:

~~~bash
false | cat
printf 'Khong co pipefail: %s\n' "$?"

set -o pipefail
false | cat
printf 'Co pipefail: %s\n' "$?"
~~~

Here <code>false</code> fails while <code>cat</code> succeeds; without <code>pipefail</code>, the pipeline typically reports 0. With <code>pipefail</code>, the failure from the left-hand element is reflected in the pipeline exit code.

In PowerShell, pipelines normally pass **objects** between cmdlets rather than just lines of text. Cmdlet errors and native program exit codes use different mechanisms. When calling a critical native program, check that program's own exit code; when calling cmdlets, use PowerShell error handling and <code>-ErrorAction Stop</code> when needed.

### 6.2. When a Command Finds No Matching Data

Not every non-zero code is a system error. For example, <code>grep</code> typically returns 0 when a match is found, 1 when no match is found, and greater than 1 on error. In conditional logic, handle those cases according to business semantics:

~~~bash
if grep -q 'ERROR' "$input_file"; then
  printf 'Co dong chua ERROR\n'
else
  code=$?
  if (( code == 1 )); then
    printf 'Khong co dong chua ERROR\n'
  else
    printf 'Loi khi tim kiem, ma %s\n' "$code" >&2
    exit "$code"
  fi
fi
~~~

Succeeding in automation means **the program adheres to its output and exit-code contract**, not merely that the terminal did not print the word "error".

## 7. Things Automated Scripts Should Not Depend On

### 7.1. Prompts, Password Entry, and Full-Screen Programs

In an interactive session, commands asking for confirmation, calling <code>read</code>/<code>Read-Host</code>, opening an editor, or running a pager like <code>less</code> can be helpful. In CI or a scheduler, they can hang indefinitely, fail for lack of a TTY, or hit EOF on stdin.

If an action requires a decision, pass that decision via parameters and validate it. If secrets are required, use the runtime environment's secrets mechanism and pass them to the process in a platform-supported way; never hardcode passwords in scripts or print them to logs.

### 7.2. Aliases, Helper Functions, and Machine-Specific Config

Aliases like <code>ll</code> or custom functions in <code>~/.bashrc</code>/<code>$PROFILE</code> may not exist in an automated job. Prefer calling the actual command, defining needed functions inside the script, or importing declared modules.

Likewise, tool versions, locale, timezone, and encoding can alter output. When output must be machine-processed, prefer stable formats (such as JSON/CSV with explicit encoding conventions) rather than parsing human-oriented display text.

### 7.3. Runtime, Child Processes, and Cleanup

When a job is canceled, times out, or receives a stop signal, temporary files or child processes may be left behind. In Bash, you can register cleanup for temporary resources using <code>trap</code>:

~~~bash
tmp_file=$(mktemp)
trap 'rm -f -- "$tmp_file"' EXIT

printf 'du lieu tam\n' > "$tmp_file"
# Su dung tmp_file o day; khi Bash thoat, trap se don dep.
~~~

In PowerShell, use <code>try</code>/<code>finally</code> to clean up resources when the block finishes normally or throws an exception. Neither mechanism completely replaces the system's process management, timeouts, and cleanup if a process is forcefully killed.

## 8. How Manual Execution, Schedulers, and CI Differ

~~~mermaid
flowchart TD
    A["A task needs to run"] --> B{"Human controlling step by step?"}
    B -->|Yes| C["Interactive shell: explore and diagnose"]
    B -->|No| D["Script with explicit parameters and error contract"]
    D --> E["Configure working directory, PATH, tools, environment variables"]
    E --> F["Run from scheduler / CI / calling process"]
    F --> G["Collect stdout, stderr, exit code, and outputs"]
~~~

Common environments:

| Execution environment | Differences to watch | How to prepare |
| --- | --- | --- |
| Developer's terminal | Has personal profile, history, custom `PATH`, and chosen working directory | Test commands, record actual dependencies |
| Cron or OS scheduler | Minimal environment; working directory and run-as account may differ | Declare paths, permissions, variables, and log destinations |
| CI/CD runner | May lack a TTY; tools and versions are determined by the runner | Select a specific shell, pin tools, check exit codes |
| Another program invoking the script | stdin/stdout/stderr may be pipes; may have timeouts | Clear parameter/output/error-code contract, avoid prompts |
| Container | Image may lack Bash or familiar utilities | Verify shell and dependencies present in the image |

For example, a pipeline invoking:

~~~bash
bash ./report.sh ./data/input.txt ./out/report.txt
~~~

differs from a user typing:

~~~bash
cd ~/projects/my-app
source ./local-env.sh
bash ./report.sh ./data/input.txt ./out/report.txt
~~~

The manual run changed directory and loaded variables beforehand. If the pipeline needs those steps, declare them in the job configuration or script interface rather than relying on prior interactive steps in a terminal.

## 9. Process for Turning an Interactive Task into Automation

1. **Define the specific goal:** from which inputs to produce which outputs, and what the success criteria are.
2. **List dependencies:** shell and version, external programs, `PATH`, working directory, permissions, and environment variables.
3. **Replace manual inputs with parameters:** avoid prompts, hardcoded personal machine paths, and obscure aliases.
4. **Separate data from diagnostics:** stdout for expected results or contract messages; stderr for errors; exit code for status.
5. **Handle abnormal cases:** missing files, invalid arguments, insufficient permissions, empty data, failed pipeline commands.
6. **Test in a target-like environment:** use the exact shell that invokes the job, start from another directory, test paths with spaces and missing inputs.
7. **Integrate into the automation tool:** scheduler, CI, or calling program, with timeouts and required log collection.

A small checklist before scheduling a job:

- The command runs without an open terminal session.
- All important parameters and paths are passed or configured explicitly.
- Failures produce a non-zero exit code and sufficient diagnostics on stderr/logs.
- The script does not require user input, confirmation, or interaction with an editor/pager.
- It can be re-run and its output verified; the impact of an incomplete prior run is understood.

## 10. Hands-On Practice

### Exercise 1: Observe Interactive Mode and TTY

In a terminal with Bash, run in order:

~~~bash
case $- in *i*) echo interactive ;; *) echo non-interactive ;; esac
bash -c 'case $- in *i*) echo interactive ;; *) echo non-interactive ;; esac'
test -t 0
printf 'stdin la terminal? ma thoat=%s\n' "$?"
~~~

**Expected explanation:** the first command in interactive Bash usually prints <code>interactive</code>; Bash launched with <code>-c</code> usually prints <code>non-interactive</code>. <code>test -t 0</code> depends on how stdin is connected, so it can vary when run through a pipe or CI.

### Exercise 2: Verify Paths and Quoting

Create an input file inside a directory with spaces, such as <code>./data thu/nhat ky.txt</code>, then run the script from Section 5:

~~~bash
bash ./report.sh './data thu/nhat ky.txt' './ket qua/bao cao.txt'
cat './ket qua/bao cao.txt'
~~~

Then try removing the quotes around the argument when calling the command to observe how Bash splits one path into multiple arguments. Restore the correct command afterward.

### Exercise 3: Produce a Verifiable Error

Invoke the script with a nonexistent file, redirect streams, and capture the exit code:

~~~bash
bash ./report.sh './khong-ton-tai.txt' './out/report.txt' > ./stdout.log 2> ./stderr.log
code=$?
printf 'exit=%s\n' "$code"
cat ./stderr.log
~~~

**Expected result:** non-zero exit code, stderr explaining the file cannot be read, and stdout not reporting successful report creation. Try similarly with the PowerShell script, using <code>$LASTEXITCODE</code> right after invocation.

## 11. Self-Check Questions

1. Is a script invoked from a terminal always an interactive shell? **No.** Bash running a script file is usually non-interactive, even though stdin may be connected to a TTY.
2. Why are variables set in <code>~/.bashrc</code> sometimes unavailable in cron? **Because cron jobs have a different startup mechanism and environment; non-interactive Bash normally does not source this file.**
3. Do <code>bash -i</code> and <code>bash --login</code> mean the same thing? **No.** The first requests an interactive shell; the second requests a login shell.
4. Why check exit codes after pipelines or native commands? **Because on-screen messages are not enough to determine whether a task succeeded; pipelines and different command types have their own status-reporting rules.**
5. How can you reduce dependence on a personal machine? **Declare parameters, paths, tool versions, environment, and error-reporting mechanisms explicitly; test in an environment matching the actual job.**

---

**Takeaway:** An interactive shell is suited for exploration and immediate ad-hoc troubleshooting. A shell used for automation requires deterministic inputs, a controlled environment, zero reliance on manual intervention, clear output streams, and exit codes verifiable by calling processes. When moving between Bash and PowerShell, preserve the task's contract while applying each shell's proper syntax, error model, and data-passing rules.
