# Opening a Child Shell and Ending a Session

## 1. Lesson Objectives

While working in Terminal, you can open another Bash instance using the <code>bash</code> command or open another PowerShell instance using <code>pwsh</code>. The new session may appear inside the same window, yet it is **a different shell process**. When the new session ends, you normally return to the shell that invoked it.

Knowing how to open and terminate child shells helps you control process lifecycles, test temporary configurations, run scripts independently, and return results to the caller. This is an essential part of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module, where shells, paths, quoting, environment variables, I/O streams, pipelines, exit codes, and processes come together into a safe, verifiable automation workflow.

After this lesson, you will:

- Understand the **parent shell – child shell** relationship and how to observe PID and PPID.
- Open an interactive child shell or launch a child shell to execute a single command/script.
- Distinguish **a new shell process**, **a Bash subshell**, and **a PowerShell scope**.
- Predict the effects of <code>cd</code>, PATH, and environment variables across process boundaries.
- Choose properly among <code>exit</code>, <code>return</code>, and <code>exec</code> for your goal.
- Capture exit codes, handle results, and avoid common pitfalls in automation scripts.

## 2. Parent Shell and Child Shell

A **shell** is a command interpreter and execution program, such as Bash or PowerShell. A **child shell** is a shell process launched by another process. The preceding shell is called the parent process.

Some scenarios that create a child shell process:

- A user types <code>bash</code> inside an open Bash session.
- A user types <code>pwsh</code> inside a PowerShell session.
- A Bash script runs <code>bash ./task.sh</code>.
- A CI pipeline runs <code>pwsh -NoProfile -File ./task.ps1</code>.

~~~mermaid
flowchart TD
    A["Terminal / launching program"] --> B["Parent shell (PID A)"]
    B -->|bash or pwsh| C["Child shell (PID B)"]
    C --> D["Execute command or script"]
    D -->|exit and exit code| B
    B --> E["Continue following statements"]
~~~

The diagram illustrates a **synchronous call**: the parent shell waits for the child shell to complete. If the command is run in the background, the parent shell can continue immediately without waiting for the child to finish.

| Concept | Meaning | Example |
| --- | --- | --- |
| Terminal | Input/output interface that can host a shell or another program | A Windows Terminal tab, GNOME Terminal |
| Shell | Program that interprets command lines | Bash, Zsh, PowerShell |
| PID | Identifier of a running process | PID of the current Bash instance |
| PPID | Parent process identifier on Unix systems | PPID of a child Bash |
| Child shell | Shell process launched by another process | <code>bash -c 'echo hello'</code> |
| Subshell environment | Child execution context of Bash, often created by <code>( ... )</code> | <code>(cd /; pwd)</code> |
| PowerShell scope | Visibility boundary for variables/functions, not necessarily a new process | <code>& { $x = 1 }</code> |

Terminal and shell are not synonymous: **one terminal can run multiple shells sequentially**. Likewise, creating a separate scope in PowerShell does not necessarily create a new PID.

## 3. Opening a Child Shell in Bash

### 3.1. Opening a New Shell from the Prompt

Inside Bash running in Terminal:

~~~bash
printf 'Parent: BASHPID=%s, SHLVL=%s\n' "$BASHPID" "$SHLVL"
bash
~~~

After typing <code>bash</code>, you are in a new Bash instance. Run:

~~~bash
printf 'Child: BASHPID=%s, PPID=%s, SHLVL=%s\n' "$BASHPID" "$PPID" "$SHLVL"
exit
~~~

When <code>exit</code> terminates the child Bash, you return to the parent shell. Check:

~~~bash
printf 'Back in parent: BASHPID=%s, SHLVL=%s\n' "$BASHPID" "$SHLVL"
~~~

In Bash, <code>BASHPID</code> reports the PID of the executing Bash process, while <code>PPID</code> reflects the parent process's PID. <code>SHLVL</code> normally increments when nesting shells, yet it is just an environment variable and can be modified, so do not use it as the sole proof of the process tree.

When running <code>bash</code> from a terminal with an appropriate stdin, the new Bash is normally interactive and shows its own prompt. If you type <code>exit</code> while already in the tab's outermost shell, the terminal may close the tab depending on configuration. Practice inside a child shell to observe returning to the parent.

### 3.2. Running a Non-Interactive Child Shell

You do not need to open a new prompt to run another shell:

~~~bash
printf 'Parent shell: %s\n' "$BASHPID"
bash -c 'printf "Child shell: %s, PPID=%s\n" "$BASHPID" "$PPID"'
printf 'Returned to parent shell: %s\n' "$BASHPID"
~~~

<code>bash -c</code> spawns a new Bash, executes the command string, and exits. The parent shell resumes once the command completes.

| Bash Invocation | Meaning |
| --- | --- |
| <code>bash</code> | Starts a new Bash; normally interactive if opened from a terminal |
| <code>bash -i</code> | Requests Bash to run in interactive mode |
| <code>bash -c 'command'</code> | Executes a command string in a new Bash and exits |
| <code>bash ./task.sh</code> | Runs a script file with a new Bash process |
| <code>./task.sh</code> | Runs a file as a program; on Unix requires execute permission and an appropriate interpreter specification |
| <code>sh ./task.sh</code> | Runs a file with <code>sh</code>, which may not support Bash-specific syntax |

A Bash script typically begins with <code>#!/usr/bin/env bash</code>. When invoked via <code>bash ./task.sh</code>, the interpreter is chosen directly and execute permission on the script file itself is not required.

### 3.3. Using a Child Shell to Test Environment Variables

~~~bash
export DEMO_MODE=parent
printf 'Parent before: %s\n' "$DEMO_MODE"

bash -c '
  printf "Child inherited: %s\n" "$DEMO_MODE"
  DEMO_MODE=child
  printf "Child after change: %s\n" "$DEMO_MODE"
'

printf 'Parent after: %s\n' "$DEMO_MODE"
~~~

The expected sequence of values is <code>parent</code>, <code>parent</code>, <code>child</code>, <code>parent</code>. The child shell inherits a copy of exported environment variables from the parent, while changes inside the child do not alter the parent's value.

Similarly, changing directory with <code>cd</code> in the child shell does not change the parent shell's directory:

~~~bash
printf 'Parent before: %s\n' "$PWD"
bash -c 'cd /; printf "In child: %s\n" "$PWD"'
printf 'Parent after: %s\n' "$PWD"
~~~

This example uses Unix-style paths. The same working-directory isolation between parent and child processes applies in PowerShell.

## 4. Opening a Child Shell in PowerShell

### 4.1. Opening Another PowerShell Session

At a PowerShell prompt where <code>pwsh</code> is available:

~~~powershell
Write-Output "Parent: PID=$PID"
pwsh
~~~

At the new PowerShell prompt:

~~~powershell
Write-Output "Child: PID=$PID"
exit
~~~

Upon returning to the original session:

~~~powershell
Write-Output "Back in parent: PID=$PID"
~~~

<code>$PID</code> is an automatic variable holding the PID of the current PowerShell process. Two nested <code>pwsh</code> processes have distinct PIDs. <code>pwsh</code> is modern cross-platform PowerShell; Windows PowerShell 5.1 uses <code>powershell.exe</code>.

### 4.2. Running a Command and File in a New Process

~~~powershell
Write-Output "Parent PID: $PID"
pwsh -NoProfile -NonInteractive -Command 'Write-Output "Child PID: $PID"'
Write-Output "Back in parent: $PID"
~~~

To run a script file in a child PowerShell:

~~~powershell
pwsh -NoProfile -NonInteractive -File ./task.ps1
~~~

<code>-NoProfile</code> skips profiles when initializing PowerShell. <code>-NonInteractive</code> specifies that the session is not meant for direct interactive prompting; the child program must still be configured not to require manual user input.

### 4.3. Inspecting a Child PowerShell's Environment

~~~powershell
$env:DEMO_MODE = 'parent'
Write-Output "Parent before: $env:DEMO_MODE"

pwsh -NoProfile -NonInteractive -Command '$env:DEMO_MODE = "child"; Write-Output "In child: $env:DEMO_MODE"'

Write-Output "Parent after: $env:DEMO_MODE"
~~~

Expected output: <code>parent</code>, <code>child</code>, <code>parent</code>. Environment variable changes in the child process do not propagate back to the parent process.

The same holds for the current location:

~~~powershell
Write-Output "Parent before: $((Get-Location).Path)"
pwsh -NoProfile -NonInteractive -Command 'Set-Location $HOME; Write-Output "In child: $((Get-Location).Path)"'
Write-Output "Parent after: $((Get-Location).Path)"
~~~

If the parent is already in HOME, the printed paths may match, yet <code>Set-Location</code> still alters only the child PowerShell's working location.

## 5. Distinguishing Shell Process, Subshell, and Scope

### 5.1. Bash: Two Different Grouping Constructs

In Bash, parentheses create a **subshell environment**, whereas curly braces group commands in the current shell in normal contexts:

~~~bash
color=blue
( color=red; printf 'In subshell: %s\n' "$color" )
printf 'After subshell: %s\n' "$color"

{ color=green; printf 'In group: %s\n' "$color"; }
printf 'After group: %s\n' "$color"
~~~

The output is <code>red</code>, <code>blue</code>, <code>green</code>, <code>green</code>. After the opening <code>{</code> you need whitespace, and before the closing <code>}</code> you need a semicolon or newline.

| Bash Construct | Where It Runs | Do Variable and <code>cd</code> Changes Persist in Caller? |
| --- | --- | --- |
| <code>bash ./task.sh</code> | New Bash process | No |
| <code>bash -c '...'</code> | New Bash process | No |
| <code>( ... )</code> | Subshell environment, usually a child process | No |
| <code>{ ...; }</code> | Current shell, if not placed in a subshell-creating context | Yes |
| <code>source ./task.sh</code> | Current shell | Yes |
| <code>. ./task.sh</code> | Equivalent syntax to <code>source</code> in Bash | Yes |

Do not carelessly <code>source</code> untrusted scripts, because their contents run directly in the current shell and can alter variables, functions, working directory, or terminate the shell via <code>exit</code>.

### 5.2. Bash: Why Can <code>$$</code> Be Misleading?

In Bash, <code>$$</code> can retain the original shell's PID even inside a <code>( ... )</code> subshell. <code>BASHPID</code> reflects the PID of the currently executing Bash:

~~~bash
printf 'Outside: $$=%s, BASHPID=%s\n' "$$" "$BASHPID"
(
  printf 'Inside: $$=%s, BASHPID=%s\n' "$$" "$BASHPID"
)
~~~

Typical observation: <code>$$</code> stays the same while <code>BASHPID</code> differs. Do not carry this Bash-specific rule over to every shell.

Command substitution such as <code>result=$(command)</code> also normally creates a subshell environment. Therefore, variable or working-directory changes inside command substitution do not propagate to the caller.

### 5.3. PowerShell: Child Scope Does Not Mean a New PID

In PowerShell, <code>&</code> can execute a script block in a **child scope** of the same process, while dot-sourcing <code>.</code> executes in the current scope:

~~~powershell
$color = 'blue'
& { $color = 'red'; Write-Output "In child scope: $color; PID=$PID" }
Write-Output "After child scope: $color; PID=$PID"

. { $color = 'green'; Write-Output "In current scope: $color; PID=$PID" }
Write-Output "After current scope: $color; PID=$PID"
~~~

The colors printed are <code>red</code>, <code>blue</code>, <code>green</code>, <code>green</code>. The PID does not change across either script block; only how scopes read and update variables differs.

For PowerShell script files:

~~~powershell
& ./task.ps1
. ./task.ps1
pwsh -NoProfile -File ./task.ps1
~~~

- <code>& ./task.ps1</code> runs the script in a script scope within the current PowerShell session.
- <code>. ./task.ps1</code> dot-sources the script into the current scope.
- <code>pwsh -File ./task.ps1</code> launches a **separate PowerShell process**.

The <code>&</code> operator in PowerShell is the call operator, not equivalent to Bash's background <code>&</code> operator.

## 6. Ending a Shell: exit, return, and exec

### 6.1. Using <code>exit</code> and Exit Codes

To practice ending a **child shell** without closing your active shell, run a command that starts a new process:

~~~bash
bash -c 'printf "Child running\n"; exit 7'
code=$?
printf 'Parent received exit code: %s\n' "$code"
~~~

In PowerShell:

~~~powershell
pwsh -NoProfile -NonInteractive -Command 'Write-Output "Child running"; exit 7'
$code = $LASTEXITCODE
Write-Output "Parent received exit code: $code"
~~~

In both examples, the child process exits with code 7 while the parent shell continues. By widespread convention, **0** denotes success; **non-zero** denotes failure or a special status defined by the program's author.

In Bash, <code>exit</code> with no argument normally returns the status of the last executed command. That can easily cause bugs:

~~~bash
bash -c 'false; exit'
printf 'After false: %s\n' "$?"

bash -c 'false; printf "Logging done\n"; exit'
printf 'After logging: %s\n' "$?"
~~~

In the second case, a successful <code>printf</code> masks the failure of <code>false</code>. When you need to return an error, capture the code before running other commands:

~~~bash
bash -c 'false; code=$?; printf "Detected error code %s\n" "$code" >&2; exit "$code"'
printf 'Final exit code: %s\n' "$?"
~~~

### 6.2. <code>return</code> Differs from <code>exit</code>

In Bash, <code>return</code> exits a **function** or a file loaded with <code>source</code>, returning to the caller:

~~~bash
check_argument() {
  if [[ $# -eq 0 ]]; then
    printf 'Missing argument\n' >&2
    return 2
  fi
  return 0
}

if check_argument; then
  printf 'Valid\n'
else
  printf 'Function returned error, shell continues\n'
fi
~~~

Do not use <code>return</code> at the top level of a Bash file executed as a standalone program expecting it to act like <code>exit</code>.

In PowerShell, <code>return</code> returns to the caller of a function or script, whereas <code>exit</code> terminates the script/session depending on context. For scripts run via a <code>pwsh -File</code> process in automation, use <code>exit</code> with an explicit code when you want the caller to receive a deterministic status code.

### 6.3. <code>exec</code> Replaces the Current Bash Process

<code>exec</code> with a program **replaces** the currently running shell process with that program; if replacement succeeds, the shell never returns to run subsequent commands:

~~~bash
bash -c 'printf "Before exec\n"; exec bash -c "printf \"In replacement shell\n\""; printf "Will not run\n"'
~~~

We wrap the example in <code>bash -c</code> so only the **test shell** is replaced, keeping your active Terminal intact. <code>exec</code> is useful when a wrapper shell needs to hand execution over to the main program, such as in an application entrypoint script.

| Intent | Bash | PowerShell |
| --- | --- | --- |
| Open a new shell then return | <code>bash</code>, then <code>exit</code> | <code>pwsh</code>, then <code>exit</code> |
| Run a command in a new shell | <code>bash -c '...'</code> | <code>pwsh -Command '...'</code> |
| Exit with status code | <code>exit N</code> | <code>exit N</code> in script/process context |
| Return from function | <code>return N</code> | <code>return</code> |
| Replace current shell process | <code>exec program</code> | No direct PowerShell operator with Unix process-replacement semantics |

## 7. Control Keys and Terminal Lifecycle

In interactive Bash on a Unix-like terminal:

- **Ctrl+D** on an empty input line normally sends EOF, which the shell may treat as a request to exit the session. Options like <code>ignoreeof</code> can alter this behavior.
- **Ctrl+C** normally sends <code>SIGINT</code> to the foreground process group, interrupting the running command. It is **not equivalent** to exiting the interactive shell.
- **Ctrl+Z** normally sends <code>SIGTSTP</code> to the foreground process, suspending the job if job control is supported. This is **not** termination.
- <code>exit</code> is the explicit way to ask the current shell to terminate.

Keybindings in PowerShell can vary by OS, host, and command-line configuration. Do not automatically assume Ctrl+D or Ctrl+Z behaves identically in every Windows environment.

Closing a Terminal tab is also not completely equivalent to <code>exit</code>. The terminal or OS may send <code>SIGHUP</code> or another signal to related processes; handling varies by environment, application, and session management. For long-running tasks, use proper job management, timeouts, and logging.

## 8. Capturing Exit Codes to Control Automation

### 8.1. Bash: Read <code>$?</code> at the Right Moment

~~~bash
bash -c 'exit 3'
child_status=$?

if (( child_status == 0 )); then
  printf 'Success\n'
else
  printf 'Failure: exit=%s\n' "$child_status" >&2
fi
~~~

<code>$?</code> holds the status of the most recently finished command or pipeline. Subsequent commands overwrite it, so save it immediately.

If a script enables <code>set -e</code>, a failing command can abort the script before saving <code>$?</code>. Use a conditional construct when you intend to handle the failure actively:

~~~bash
if bash -c 'exit 3'; then
  printf 'Success\n'
else
  child_status=$?
  printf 'Failure: %s\n' "$child_status" >&2
fi
~~~

### 8.2. PowerShell: Read <code>$LASTEXITCODE</code>

~~~powershell
pwsh -NoProfile -NonInteractive -Command 'exit 3'
$childStatus = $LASTEXITCODE

if ($childStatus -eq 0) {
    Write-Output 'Success'
} else {
    [Console]::Error.WriteLine("Failure: exit=$childStatus")
}
~~~

<code>$LASTEXITCODE</code> captures the status of the most recently invoked external/native program, including <code>pwsh</code> invoked from PowerShell. It is not the universal error mechanism for all cmdlets: PowerShell also uses error records, exceptions, <code>-ErrorAction</code>, and <code>$?</code>.

### 8.3. Running a Child Shell in the Background in Bash

The <code>&</code> operator in Bash starts an asynchronous job:

~~~bash
bash -c 'sleep 1; exit 4' &
child_pid=$!

printf 'Started child PID=%s\n' "$child_pid"
wait "$child_pid"
child_status=$?
printf 'Child finished: exit=%s\n' "$child_status"
~~~

<code>$!</code> is the PID of the most recently launched asynchronous job; <code>wait</code> waits for that job and provides its exit status for inspection. The example assumes the environment has the <code>sleep</code> program.

In PowerShell, <code>&</code> is the command call operator, not a background operator like in Bash. Choose an explicit job or separate-process mechanism, such as <code>Start-Process</code>, and specify clearly how to wait for it and collect its exit code.

## 9. Common Failure Scenarios

### 9.1. Running <code>cd</code> in a Script While Terminal Stays in the Old Directory

~~~bash
bash -c 'cd /; pwd'
pwd
~~~

The script changes **the child shell's** state, not the parent's working directory. If you truly want to change directory in your working shell, invoke <code>cd</code> in that session itself or source a carefully reviewed script designed to update the caller's environment.

### 9.2. Exporting a Variable in a Child Shell, Yet Parent Does Not See It

~~~bash
bash -c 'export DEMO_FLAG=enabled'
printf 'DEMO_FLAG value in parent: %s\n' "$DEMO_FLAG"
~~~

<code>export</code> only makes the variable available to **child processes of the exporting shell**. It creates no reverse channel back to the parent. In PowerShell, setting <code>$env:DEMO_FLAG</code> in a child <code>pwsh</code> process has the same boundary.

### 9.3. Child Shell Lacks Familiar Commands

The parent shell may load aliases or functions from a profile, whereas non-interactive Bash or <code>pwsh -NoProfile</code> may skip them. Furthermore, PATH, permissions, working directory, and tool versions can differ from the interactive Terminal environment.

Inspect from inside the child context itself:

~~~bash
bash -c 'printf "PATH=%s\n" "$PATH"; command -v git || printf "git not found\n"'
~~~

~~~powershell
pwsh -NoProfile -NonInteractive -Command '$env:PATH; Get-Command git -ErrorAction SilentlyContinue'
~~~

Git is only an example; if the machine does not have Git installed, not finding it is expected.

### 9.4. Final Succeeding Command Masks an Earlier Failure

~~~bash
bash -c 'false; printf "Logged message\n"'
printf 'Exit code: %s\n' "$?"
~~~

The succeeding <code>printf</code> makes the child shell normally exit with code 0, even though <code>false</code> failed earlier. When designing automation, return explicit codes, check critical errors, and decide whether to use <code>set -e</code>, <code>pipefail</code>, or detailed conditional handling.

In PowerShell, cmdlet errors may not immediately terminate the script. When errors should be caught as exceptions, use <code>-ErrorAction Stop</code> or an appropriate <code>$ErrorActionPreference</code>, then exit the job process with a status code reflecting the outcome.

### 9.5. Typing <code>exit</code> and Closing the Terminal Unexpectedly

If the current shell is the last shell launched by the Terminal tab, there is no parent shell waiting underneath. When testing exit codes, launch short-lived child shells with <code>bash -c</code> or <code>pwsh -Command</code> to avoid closing your working session.

## 10. Self-Verifiable Practice

### Exercise 1. Observing the Bash Shell Tree

~~~bash
printf 'Parent PID=%s, SHLVL=%s\n' "$BASHPID" "$SHLVL"
bash
~~~

Inside the new shell:

~~~bash
printf 'Child PID=%s, PPID=%s, SHLVL=%s\n' "$BASHPID" "$PPID" "$SHLVL"
exit
~~~

After returning:

~~~bash
printf 'Returned PID=%s\n' "$BASHPID"
~~~

**What to observe:** child PID differs from parent PID; when the child exits, the parent continues running.

### Exercise 2. Testing Scope Differences in Bash

~~~bash
favorite=tea
( favorite=coffee; printf 'Subshell: %s\n' "$favorite" )
printf 'After subshell: %s\n' "$favorite"
{ favorite=water; }
printf 'After group: %s\n' "$favorite"
~~~

**Expected:** <code>coffee</code>, <code>tea</code>, <code>water</code>. Explain why only the curly-brace group changed the variable in the current shell.

### Exercise 3. Observing PowerShell Scope and PID

~~~powershell
$message = 'parent'
Write-Output "PID=$PID, message=$message"
& { $message = 'child-scope'; Write-Output "PID=$PID, message=$message" }
Write-Output "PID=$PID, message=$message"
pwsh -NoProfile -NonInteractive -Command 'Write-Output "Child PID=$PID"'
~~~

**Expected:** the script block after <code>&</code> keeps the same PID as the parent shell yet does not keep the <code>child-scope</code> change upon return; the process invoked with <code>pwsh</code> gets its own PID.

### Exercise 4. Returning a Failure Code Through a Child Bash

Create <code>check-child.sh</code>:

~~~bash
#!/usr/bin/env bash
set -u

printf 'Script PID: %s\n' "$BASHPID"

if bash -c 'printf "Child running\n"; exit 5'; then
  printf 'Child succeeded\n'
else
  status=$?
  printf 'Child failed: exit=%s\n' "$status" >&2
  exit "$status"
fi
~~~

Run:

~~~bash
bash ./check-child.sh
status=$?
printf 'Caller received exit=%s\n' "$status"
~~~

**Expected:** caller receives code 5. Change <code>exit 5</code> to <code>exit 0</code>, re-run, and compare which <code>if</code> branch runs.

### Exercise 5. Returning an Exit Code Through a Child PowerShell

~~~powershell
pwsh -NoProfile -NonInteractive -Command 'exit 5'
$status = $LASTEXITCODE
Write-Output "Child PowerShell exit code: $status"
~~~

**Expected:** displays 5 and the parent PowerShell keeps running. Change the code to 0 and use <code>if</code> to print a success or failure status.

## 11. Checklist for Running Child Shells in Practice

| Question to Answer | Execution Decision |
| --- | --- |
| Do we need a new process or just a new scope? | <code>bash</code>, Bash subshell, <code>pwsh</code>, or PowerShell script block |
| Must variable/<code>cd</code> changes persist in the caller? | If yes, run in the caller or choose an appropriate mechanism to load into current scope |
| Which shell is used? | Choose Bash, <code>sh</code>, or PowerShell and matching syntax |
| Where do tools and PATH come from? | Declare/verify inside the launched environment |
| Must parent wait for child? | Synchronous execution, <code>wait</code>, or appropriate job tools |
| How is success determined? | Clear stdout, stderr, and exit codes |
| Who manages stopping and cleanup? | <code>exit</code>, timeouts, cancellation, and proper cleanup |

## 12. Knowledge Self-Check

1. **Does typing <code>bash</code> inside Bash create a new Terminal tab?** No. Normally it creates a child shell in the same terminal.
2. **Why doesn't <code>cd</code> in <code>bash ./task.sh</code> change the caller's directory?** Because the command runs in a process with its own directory state.
3. **How do <code>( ... )</code> and <code>{ ...; }</code> differ in Bash?** The first creates a subshell environment; the second runs in the current shell in normal contexts.
4. **Does PowerShell's <code>&</code> operator automatically create a new process?** No. It can invoke a script block in a child scope of the same process.
5. **Why save <code>$?</code> or <code>$LASTEXITCODE</code> immediately after a call?** Because subsequent commands can update the observable status.
6. **Is Ctrl+C equivalent to <code>exit</code>?** No. Ctrl+C normally interrupts the foreground process group on Unix-like terminals; <code>exit</code> requests terminating the current shell.
7. **When should you use <code>exec</code>?** When you need to replace the current shell process with a new program rather than returning to execute later commands.

---

**Takeaway:** Opening a child shell creates a separate process execution context that normally inherits the initial environment without propagating variable or directory changes back. When ending a session, know whether you are in a parent shell, a child shell, or merely a scope/subshell; choose <code>exit</code>, <code>return</code>, or <code>exec</code> intentionally, and inspect the exit code of the invoked process in automation.
