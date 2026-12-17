# The Role of Signals in Unix Process Control

## 1. Why Does Unix Need Signals?

Suppose a Bash script is running a long task. The operator presses **Ctrl+C**, the system requests a service to **stop to deploy a new version**, or a process reads from a pipe that closes early. Although the causes differ, many Unix systems use a **signal** to notify a process that an event needs to be handled.

Example in Bash:

~~~bash
sleep 30 &
child_pid=$!

printf 'Da tao sleep, PID=%s\n' "$child_pid"
kill -TERM "$child_pid"

if wait "$child_pid"; then
    printf 'Child hoan thanh binh thuong\n'
else
    rc=$?
    printf 'Child ket thuc voi status=%s\n' "$rc"
fi
~~~

In the example, <code>sleep</code> is a **child process created by the shell itself**; <code>kill -TERM</code> sends **SIGTERM**, a termination request. Without a special handler, <code>sleep</code> normally terminates due to this signal. Bash <code>wait</code> collects the child's exit status and allows the caller to distinguish status 0 from abnormal termination.

Important point: **a signal is not data written to stderr** and is not a direct "delete process" command. A signal is an asynchronous control mechanism provided by the operating system; **the action after a signal arrives** depends on the signal type, default policy, state, and the process's handler.

This lesson belongs to the **Signals and Cleanup** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module: mastering the shell, paths, quoting, environment variables, I/O streams, pipelines, and exit codes; practicing scripting, process control, PATH management, and distinguishing Bash from PowerShell for safe, testable automation.

**After this lesson, you will be able to:**

1. Explain signal, signal disposition, handler, and signal mask in Unix.
2. Distinguish common control signals such as SIGINT, SIGTERM, SIGKILL, SIGHUP, SIGCHLD, SIGPIPE, SIGTSTP, SIGSTOP, and SIGCONT.
3. Understand **who sends**, **who receives**, and **when** a signal takes effect.
4. Distinguish sending to a **PID**, a **process group**, and controlling via a terminal.
5. Use <code>trap</code> to clean up resources and avoid losing the exit status in Bash.
6. Manage child processes with <code>$!</code>, <code>wait</code>, and the zombie reaping mechanism.
7. Diagnose pipelines terminated by SIGPIPE, Ctrl+C not stopping the right process, or skipped cleanup.
8. Design an orderly shutdown and apply this knowledge to safe scripts/CI.

## 2. What Is a Signal, and What Is It Not?

A **Unix signal** is an event notification that the kernel sends or delivers to a process or thread according to operating system rules. A signal can originate from:

- **Terminal:** the user presses Ctrl+C or Ctrl+Z in a session with job control.
- **Another process:** using APIs such as <code>kill(2)</code>, <code>sigqueue</code>, or the command-line tool <code>kill</code>.
- **Kernel:** detecting situations such as writing to a pipe with no remaining readers, memory access faults, or child termination.
- **Timer/runtime mechanism:** for example, an alarm timer or timeout policy set by an application or orchestrator.

A signal differs from:

| Concept | Function | Equivalent to a signal? |
| --- | --- | --- |
| stdin | Input data channel | No |
| stdout | Standard output data channel | No |
| stderr | Log/diagnostic channel | No |
| Exit status | Result collected by the caller after the process terminates | No; may reflect that the process was terminated by a signal |
| Signal | Control/event notification for a process/thread | The mechanism being studied |
| IPC via socket/pipe | Data transfer with its own protocol | Different; can be combined with signals |

A signal is not guaranteed to carry **a parseable message string** like JSON, CSV, or a log line. Most POSIX signals transmit a signal type identifier and limited metadata; if structured data needs to be passed, use a **pipe/socket/queue** or an appropriate IPC mechanism.

### 2.1. "kill" Is an API/Command Name; Not Every Signal Kills a Process

~~~bash
kill -TERM "$child_pid"
kill -CONT "$child_pid"
kill -0 "$child_pid"
~~~

The three invocations have different meanings:

- <code>TERM</code> normally requests the process to terminate.
- <code>CONT</code> resumes a stopped process.
- Signal number <code>0</code> **does not send a signal that alters behavior**, but performs a partial check for the existence/permission to send a signal to the PID according to OS rules.

The command name <code>kill</code> is no reason to conclude that every call terminates a process. In particular, never pass an unverified PID to this command.

### 2.2. Signals Are Usually Handled Asynchronously

A process may be computing, waiting on I/O, executing a handler, or temporarily blocking certain signals when a signal appears. You cannot assume that once the signal-sending command returns, all cleanup in the target process is complete.

**Successful send ≠ process has terminated.** If the caller needs to know when a process finishes, use <code>wait</code> when it is a child of the shell, or an appropriate process management API/tool.

## 3. From Generation to Handling: Signal Lifecycle

~~~mermaid
flowchart TD
    A["Event: terminal, kill, kernel, timer"] --> B["Signal is generated for process/thread"]
    B --> C{"Is the signal blocked?"}
    C -->|Yes| D["Waits in pending state per OS rules"]
    D --> E["Unblocked or handling condition met"]
    C -->|No| E
    E --> F{"Signal disposition / handler?"}
    F -->|Ignore| G["Default action does not run"]
    F -->|Default| H["Terminate, stop, continue, or ignore"]
    F -->|Has handler| I["Run handler per runtime/OS rules"]
    I --> J["Continue or terminate per application logic"]
~~~

Three terms to understand:

- **Signal disposition:** how a process configures handling for a signal type — default, ignore, or invoke a handler if permitted.
- **Signal mask:** the set of signals temporarily blocked on a thread, with corresponding OS rules.
- **Pending signal:** a signal that has been generated but not yet delivered/accepted for handling under current conditions.

**Not every signal can be blocked or caught.** <code>SIGKILL</code> and <code>SIGSTOP</code> cannot be caught, ignored, or blocked by a process like ordinary signals.

### 3.1. Standard Signals Are Not a Reliable Event Queue

On POSIX, multiple pending **standard signals** of the same type may be **coalesced**: sending the same signal multiple times does not guarantee the handler runs that exact number of times.

Therefore, do not use "each SIGUSR1 is one record to process" to count a million events. For data or events where every item must be preserved, choose IPC with an appropriate queueing contract. **Realtime signals** have a different queueing/delivery mechanism on supported platforms, but they are not a universal replacement for all data problems.

### 3.2. A Handler Cannot Arbitrarily Do Everything in Every Context

In C/POSIX programs, a signal handler runs in an asynchronous context with strict safety rules; only a set of **async-signal-safe** functions are permitted directly. A program often chooses to have the handler set a flag and let the main loop perform cleanup in order.

In Bash, <code>trap</code> provides convenient syntax for shell scripts, but Bash's trap execution mechanism **is not equivalent to a C handler running immediately at any instruction**. Bash may defer trap execution while waiting for a foreground command; avoid designs overly dependent on exact timing.

## 4. Common Unix Signals

Signal names are familiar across POSIX systems, but **signal numbers and some default details may vary by OS/architecture**. Prefer using **names**, and do not hardcode numbers unnecessarily.

| Signal | Common Role | Default Behavior / Notes |
| --- | --- | --- |
| <code>SIGINT</code> | Interrupt from terminal, usually Ctrl+C | Default terminates; process can catch/ignore |
| <code>SIGTERM</code> | Request process to stop in an orderly way | Default terminates; can be caught for cleanup |
| <code>SIGKILL</code> | Force kernel to terminate process | **Cannot be caught, ignored, or blocked** |
| <code>SIGHUP</code> | Terminal/session hangup; many daemons use it to reload | Default usually terminates; application may define reload |
| <code>SIGCHLD</code> | Notify child status change | Parent should reap status when appropriate |
| <code>SIGPIPE</code> | Write to pipe/socket with no remaining reader per rules | Default usually terminates process |
| <code>SIGTSTP</code> | Stop request from terminal, usually Ctrl+Z | Can be caught/ignored, unlike SIGSTOP |
| <code>SIGSTOP</code> | Force pause/stop | Cannot be caught, ignored, or blocked |
| <code>SIGCONT</code> | Allow stopped process to resume | Can combine with handling depending on OS |
| <code>SIGQUIT</code> | Quit request, usually Ctrl+\ | Default usually terminates and may produce core dump |
| <code>SIGUSR1</code>/<code>SIGUSR2</code> | Signals reserved for application-defined conventions | No universal reload/log-dump semantics |
| <code>SIGALRM</code> | Alarm timer notification | Default usually terminates if no handler |
| <code>SIGWINCH</code> | Terminal size changed | Terminal UI applications may handle this |

**There is no rule** that SIGUSR1 always means reload or that SIGTERM always gives unlimited cleanup time. The application, service manager, and runtime must clearly define the contract.

### 4.1. Viewing Signals Actually Supported on the Machine

In Bash:

~~~bash
kill -l
~~~

Or on systems with manual pages:

~~~bash
man 7 signal
~~~

<code>man 7 signal</code> usually exists on Linux but does not necessarily have the same content or section number on macOS/BSD. Output of <code>kill -l</code> also varies by shell and platform. When numbers are needed, check the **target system** first.

### 4.2. A Signal Number Is Not an Application Error Code

An application can explicitly call <code>exit 15</code>, even though on one system SIGTERM is number 15. **Exit code 15** does not automatically mean the process was terminated by SIGTERM.

Bash often represents a process terminated by a signal as a code greater than 128, commonly interpreted as <code>128 + signal number</code>; however, this is a **shell status convention**, not an error-code system for all programs. See section 15 on <code>wait</code> and exit status.

## 5. Who Has Permission to Send Signals to Whom?

A process does not have permission to send signals to every PID on the machine. The kernel enforces permissions based on user identity, credentials/capabilities rules, and special policies depending on the OS, container, namespace, or security mechanism.

For example, a normal user is typically allowed to send signals to processes **they own** per OS rules, but cannot by default control another user's processes or system processes.

### 5.1. Proper Management: Save the PID When Creating a Child

~~~bash
sleep 10 &
child_pid=$!

printf 'Child PID=%s\n' "$child_pid"
kill -TERM "$child_pid"
wait "$child_pid"
~~~

The signal-sending command here uses the PID **just created by the shell itself**. Its scope is much narrower than searching for all processes named <code>sleep</code> and signaling all of them.

**Do not experiment** with <code>killall</code>, <code>pkill</code> by common process name, or signaling an unknown PID in an environment running real work. A process name is not proof that you own it.

### 5.2. PIDs Can Be Reused

A PID saved in a file from yesterday may now belong to a completely different process. Checking <code>ps</code> and then sending a signal has a window between the two operations (*time-of-check vs time-of-use race*). Even if <code>kill -0</code> succeeds, the PID can still be reused before the next operation.

In long-lived process management systems, use process handles/pidfd where supported by the platform, or a supervisor/service manager with reliable identification. In small Bash scripts, limit operations to **children directly tracked by the shell** and avoid saving PIDs for reuse much later.

### 5.3. What Does kill -0 Check?

~~~bash
if kill -0 "$child_pid" 2>/dev/null; then
    printf 'PID ton tai va/hoac co quyen gui signal theo kiem tra\n'
else
    printf 'Khong the xac nhan PID qua kill -0\n'
fi
~~~

This is a test for **existence/permission** per the OS; it does not prove the process is doing useful work, does not prove it is the target application, does not fully distinguish zombies, and does not guarantee the next operation will be race-free.

## 6. Ctrl+C and Ctrl+Z: Who Does the Terminal Send Signals To?

In a Unix terminal with job control, Ctrl+C is not simply "send SIGINT to the shell"; rather, the **terminal driver typically sends SIGINT to the entire foreground process group**. Ctrl+Z typically corresponds to **SIGTSTP** for the foreground group.

For example, when running:

~~~bash
grep -F 'ERROR' './app.log' | sort | less
~~~

and pressing Ctrl+C, multiple foreground pipeline stages may receive SIGINT together. Bash can wait for each stage and update job status, but the stages are not **direct children of one another** merely because they are connected by a pipe.

### 6.1. Distinguishing PID, PPID, PGID, and SID

| Symbol | Meaning | Used When |
| --- | --- | --- |
| PID | ID of a single process | Waiting on or sending a signal to one process |
| PPID | Current parent ID | Building a parent–child tree |
| PGID | Process group ID | Job control, signaling a group |
| SID | Session ID | Managing sessions and terminals |
| Job ID <code>%1</code> | ID managed by the current shell | <code>jobs</code>, <code>fg</code>, <code>bg</code> when supported |

Diagram:

~~~mermaid
flowchart TD
    T["Controlling terminal"] --> S["Session SID=S"]
    S --> F["Foreground process group PGID=F"]
    S --> B["Background process group PGID=B"]
    F --> P1["Process: grep"]
    F --> P2["Process: sort"]
    F --> P3["Process: less"]
    B --> P4["Background task"]
~~~

**A process group is not synonymous with a process tree.** Pipeline stages usually share the same parent shell and the same PGID, but another child may create a new session. Mechanisms that send signals to a group must rely on a **clearly identified group**, not guess a group from an arbitrary PID.

### 6.2. Do Not Use Group Signals Without Verifying Scope

On Unix there is syntax for signaling a process group via a negative PID or corresponding API. This operation **can affect multiple processes at once**, and is especially dangerous if the PGID is wrong or matches the current session. This lesson does not require practicing signaling a user's group; all control examples will use the **PID of a newly created child**.

### 6.3. Signaling a Job Is Not a "Delete Tree" Operation

If a script creates grandchild processes and exits, stopping the parent PID does not automatically ensure the grandchildren also stop. Conversely, a foreground process group may contain multiple processes that we want to control together. When canceling an entire job, choose a **process group/supervisor or OS mechanism** that is explicitly created and owned, rather than looping <code>kill</code> based on <code>ppid</code> without considering races.

## 7. Bash trap: Defining Actions When Receiving a Signal

Bash has the <code>trap</code> builtin to run a snippet of shell code when Bash receives certain signals or when special shell events occur.

Common syntax:

~~~bash
trap 'commands' TERM INT
~~~

Example of a **test Bash script** file:

~~~bash
#!/usr/bin/env bash

on_term() {
    printf 'Da nhan SIGTERM, bat dau dong tai nguyen\n' >&2
    exit 0
}

trap on_term TERM

printf 'PID cua script la %s\n' "$BASHPID"
kill -TERM "$BASHPID"
printf 'Dong nay khong chay neu handler exit thanh cong\n'
~~~

Here the script **only sends SIGTERM to itself** using the current Bash PID; it does not affect other processes. Because a handler is registered, Bash invokes <code>on_term</code> via the trap mechanism and exits when the function explicitly calls <code>exit 0</code>.

**Operational note:** the example intentionally exits with code 0 to show that the handler can **determine the exit status**. In real programs, if receiving SIGTERM represents an incomplete cancellation, you should return a nonzero status or propagate the signal per contract, rather than always reporting success.

### 7.1. Listing, Ignoring, and Restoring Default Behavior

~~~bash
trap -p TERM INT
~~~

<code>trap -p</code> prints the trap definitions Bash currently stores for the specified signals.

To restore default handling:

~~~bash
trap - TERM
~~~

To **ignore** a signal in the shell where permitted:

~~~bash
trap '' HUP
~~~

**Do not arbitrarily use the ignore-signal pattern.** When a process deliberately ignores SIGTERM, the service manager may have to escalate to SIGKILL, losing the chance to clean up. Signals like SIGKILL/SIGSTOP cannot be trapped/ignored anyway.

### 7.2. Do Not Treat Every Trap as an Immediate Call

In Bash, if the shell is waiting for a foreground command, trap execution may be **deferred** until the awaited command finishes or the wait is interrupted according to shell rules.

Therefore, a script like:

~~~bash
trap 'printf "Nhan TERM\n" >&2' TERM
sleep 30
~~~

does not guarantee the trap prints **immediately** when you send SIGTERM solely to the Bash process waiting on <code>sleep</code>. Moreover, <code>sleep</code> may be a separate process and keep running if only the shell receives the signal.

For applications requiring fast response and cancellation of all workers, the design must account for child processes, waiting methods, and signal propagation paths, not just place a single trap line.

## 8. EXIT Trap Is Not a Unix Signal

Bash supports the pseudo-condition <code>EXIT</code> (or 0) to run a handler when the shell **terminates in cases supported by the shell**:

~~~bash
cleanup() {
    printf 'Cleanup khi ket thuc script\n' >&2
}
trap cleanup EXIT
~~~

<code>EXIT</code> **is not the name of a kernel-sent POSIX signal**. It is a shell mechanism. Similarly, <code>ERR</code>, <code>DEBUG</code>, or <code>RETURN</code> traps have shell-specific semantics; do not equate them with SIGTERM or SIGINT.

### 8.1. An EXIT Trap Is Not a Guarantee to Run in Every Situation

An EXIT trap may not execute if:

- The process receives **SIGKILL** or is terminated by the OS in a way that disallows running code.
- Power fails, the kernel crashes, or the process terminates too abruptly.
- The script/host scope does not pass through the EXIT trap execution path you assumed.
- An uncaught signal causes the shell to terminate according to version/context-specific behavior rather than your designed cleanup sequence.

**Resilient design:** combine signal traps for signals requiring shutdown, an EXIT trap for cleanup on normal shell exit paths, and resource recovery on the next run for crash/SIGKILL cases.

### 8.2. Preserving the Original Exit Status in an EXIT Trap

Small pattern:

~~~bash
cleanup() {
    local previous_rc=$?
    printf 'Script dang ket thuc voi status=%s\n' "$previous_rc" >&2

    # Neu chi logging/cleanup khong muon thay doi exit status,
    # return lai gia tri ban dau.
    return "$previous_rc"
}

trap cleanup EXIT

bash -c 'exit 7'
~~~

In Bash, when the EXIT trap begins, <code>$?</code> reflects the status before the trap ran. Save it **in the very first statement** of the handler before any other command changes it.

Do not turn every error into <code>exit 0</code> just because cleanup succeeded. When multiple errors occur (main command fails, cleanup also fails), policy must define whether to prioritize reporting the original code or the cleanup code, and log sufficient context.

### 8.3. Traps Can Be Overwritten by Another Library

If a script sources another file containing the same command:

~~~bash
trap 'another_cleanup' EXIT
~~~

the old trap can be replaced. When building shared shell libraries, agree on **who owns the signal handler/cleanup registry**, avoiding modules silently overwriting each other's traps.

This is a reason to keep lifecycle management logic at the entrypoint or in an explicit supervisor, rather than having multiple pieces of code register conflicting traps.

## 9. Exercise: Sending SIGUSR1 to Self in a Controlled Manner

<code>SIGUSR1</code> and <code>SIGUSR2</code> are signals applications can use by convention. **They do not have a fixed application meaning** such as "reload" across all programs.

A safe Bash script sending a signal **to the script's own process**:

~~~bash
#!/usr/bin/env bash

notice() {
    printf 'Nhan duoc USR1; tiep tuc xu ly\n'
}

trap notice USR1

printf 'My BASHPID=%s\n' "$BASHPID"
kill -s USR1 "$BASHPID"
printf 'Sau handler\n'
~~~

Expected output:

~~~text
My BASHPID=<actual-PID>
Nhan duoc USR1; tiep tuc xu ly
Sau handler
~~~

Ordering can be influenced by when traps execute, but in a simple Bash script without blocked signals, the handler usually runs right after the signal-sending statement per Bash mechanics.

**If you remove the line <code>trap notice USR1</code>**, this signal may terminate the process by default. Do not test sending USR1 to a real application PID without reading the application's contract, as it may perform something else or be terminated.

### 9.1. Why Not Use Signals to Deliver a Task List?

If a script sends USR1 repeatedly while the process is blocked or busy, standard signals of the same type may be coalesced. Thus "send 100 times, handler runs exactly 100 times" **is not guaranteed**. Use a queue, socket, pipe, or reliable messaging mechanism when every event must be preserved.

## 10. SIGTERM and Orderly Shutdown

A server application typically needs to perform steps such as:

1. Stop accepting new work.
2. Notify workers to stop according to rules.
3. Wait for in-flight requests to finish within the allowed deadline.
4. Flush verified logs/results.
5. Close owned files, sockets, locks, and resources.
6. Return an appropriate exit status to the service manager.

~~~mermaid
flowchart TD
    A["Receive SIGTERM"] --> B["Mark shutting down"]
    B --> C["Stop accepting new jobs"]
    C --> D["Tell existing workers to finish or cancel"]
    D --> E{"Shutdown deadline expired?"}
    E -->|No| F["Wait/collect worker status"]
    E -->|Yes| G["Record timeout and apply escalation policy"]
    F --> H["Flush data, close resources"]
    G --> H
    H --> I["Return exit status to caller"]
~~~

Not every application can clean up in every signal context. A C program may need the handler only to **set a flag** and delegate cleanup to the main loop; a Bash script can handle cleanup in a trap but is also limited by waiting on external commands.

### 10.1. SIGTERM Does Not Mean "Wait 30 Seconds"

Some orchestrators such as container runtimes, schedulers, or service managers may apply a **grace period** before using stronger measures. The timeout is **an orchestrator policy**, not a fixed property of SIGTERM.

Therefore, application authors must not assume they have 30 seconds or any fixed interval after receiving TERM. Know the exact environment configuration and ensure critical cleanup steps can finish or recover if interrupted mid-way.

### 10.2. When Is SIGKILL Forced?

If a process does not respond to a stop request within a defined limit, the process manager may use SIGKILL as a last resort. SIGKILL **cannot run cleanup handlers** in the target process.

Possible consequences include: partial output, temporary files, application-level locks, incomplete transactions, or work needing retry. Certain locks/kernel resources are reclaimed by the OS when the process dies, but **that does not mean business data is safe**.

Do not use <code>kill -9</code> as a first choice just because SIGTERM does not show immediate results. First verify the target process, ownership, state, and designed shutdown mechanism.

## 11. SIGINT and Interaction with Ctrl+C in Bash

SIGINT usually comes from the terminal when the user presses Ctrl+C, though a process can also send SIGINT via API to an authorized process.

### 11.1. SIGINT Can Reach Both the Shell and the Child

In a terminal with job control, a foreground job usually resides in its own process group. When running:

~~~bash
sleep 30
~~~

and pressing Ctrl+C, the terminal typically sends SIGINT to the foreground group of <code>sleep</code>. The interactive shell waits and regains control of the terminal; the shell **is not necessarily terminated** like a child in that group.

For a non-interactive shell script running in the foreground, grouping and whether Bash is waiting on a child affect the handler and observed status. Do not use interactive shell Ctrl+C examples to conclude an INT trap always runs immediately in every script.

### 11.2. An INT Handler That Only Prints Logs Does Not Necessarily Terminate the Script

~~~bash
on_int() {
    printf 'Da nhan SIGINT\n' >&2
}
trap on_int INT
~~~

The handler above **does not call <code>exit</code>**. Once the signal is handled, the shell may continue to subsequent commands instead of stopping. That may be intentional in an interactive app, but for a cancelled CI job it can cause the job to mistakenly appear to keep running to completion.

If you need to stop upon receiving INT:

~~~bash
on_int() {
    printf 'Dang huy cong viec\n' >&2
    exit 130
}
trap on_int INT
~~~

The value 130 here is a **script exit status policy** matching the common Bash convention for SIGINT number 2, not a requirement that every application choose this exact code.

## 12. SIGCHLD: Why Must the Parent Manage Child Processes?

On Unix, when a child changes state (especially terminates), the kernel may notify the parent with **SIGCHLD**. However, this signal **does not carry a per-child status queue** for all cases.

If a parent has multiple children, one handler invocation does not guarantee that only **one child** has finished. In C/POSIX applications, the parent typically loops over <code>waitpid(..., WNOHANG)</code> when appropriate to reap all ready children and avoid zombies.

### 12.1. Zombie: A Dead Process Whose Status Has Not Been Reaped

A zombie is a child that **has finished executing** while the kernel retains minimal information so the parent can collect its exit status. It no longer performs business work; sending SIGKILL to a zombie does not fix the fact that the parent has not reaped it.

~~~mermaid
flowchart TD
    A["Child running"] -->|"exit or terminated"| B["Exit status info exists"]
    B -->|"Parent hasn't reaped"| C["Can become zombie"]
    C -->|"Parent waits/reaps"| D["Zombie entry cleaned up"]
    B -->|"Parent reaps in time"| D
~~~

If the parent dies, the OS has a **reparenting/reaping** mechanism via an appropriate reaper/init/subreaper. In Linux containers, not every child is reparented straight to host PID 1; PID namespaces and supervisors must be considered.

### 12.2. In Bash, Prefer wait Over Manual SIGCHLD Handling

~~~bash
bash -c 'sleep 1; exit 7' &
child_pid=$!

if wait "$child_pid"; then
    printf 'Child thanh cong\n'
else
    rc=$?
    printf 'Child returned %s\n' "$rc" >&2
fi
~~~

Bash already has a mechanism for tracking children/jobs. For simple scripts, **saving the PID and waiting with <code>wait</code>** is more reliable than registering a SIGCHLD trap and assuming each signal corresponds to one child.

A <code>SIGCHLD</code> trap in Bash can be tricky because the shell also manages waiting on processes and generates child events from many internal calls. Registering a general SIGCHLD trap just to count workers is not recommended without understanding the shell's reaping/job table mechanics.

### 12.3. wait Does Not Wait on Arbitrary Grandchildren

A shell can only <code>wait</code> on children/jobs that **the shell itself has permission/tracking for** per shell semantics; you cannot take an arbitrary grandchild PID from the system and assume parent Bash can <code>wait</code> on it like a direct child.

When a child spawns other workers, that child must manage its own descendants, or you need a supervisor with job-group tracking. PID/PPID is only an observational relationship; **it does not automatically make every descendant a child managed by the parent Bash shell**.

## 13. SIGPIPE: When the Reader Has Closed the Pipe

When a process writes to a pipe and no process holds an open read end, the kernel can deliver **SIGPIPE** to the writing process. Default behavior usually terminates the process; if the signal is ignored/handled, the write operation can fail with an error such as <code>EPIPE</code>.

Example on Unix with <code>yes</code> and <code>head</code>:

~~~bash
(
    set -o pipefail
    yes | head -n 3
    rc=$?
    printf 'Pipeline status=%s\n' "$rc"
)
~~~

<code>head</code> takes three lines and closes the read end. The producer <code>yes</code> may continue writing, hit SIGPIPE, and terminate. Bash on Linux typically represents SIGPIPE number 13 as status **141** (128 + 13). However, exact timing/diagnostics/codes may differ by system and program.

**Do not run <code>yes</code> standalone**, as it generates unbounded output. The pipeline above is only to understand early consumer termination, not as a benchmark.

### 13.1. Is SIGPIPE an Error or Expected Behavior?

- If your goal is **only to get the first three lines**, early consumer termination can be completely valid business behavior.
- If the producer needs to write an **entire report file**, a broken pipe indicates the output risks being truncated.
- If the consumer stopped due to a **parse error or I/O error**, the producer's SIGPIPE may be a **consequence**, not the root cause.

Do not add a rule to "ignore every 141 code" across all pipelines. Define the producer/consumer protocol, check each stage's status when needed, and distinguish intentional early stop from data corruption.

### 13.2. stderr and SIGPIPE Are Two Different Channels

SIGPIPE is not a message automatically written to stderr. Some processes exit on SIGPIPE **without printing any message**; some runtimes log "Broken pipe" when the write call returns an error.

If stdout is CSV/JSON/binary data, do not merge stderr into the pipe just to observe errors; doing so can corrupt the data. For diagnostics, record the **exit code** and stderr separately.

## 14. SIGSTOP, SIGTSTP, and SIGCONT: Pausing Differs from Terminating

| Signal | Behavior | Can Handler Be Changed? |
| --- | --- | --- |
| <code>SIGTSTP</code> | Stop request, usually via Ctrl+Z | Can be caught/ignored per OS rules |
| <code>SIGSTOP</code> | Forced stop | **Cannot** be caught, ignored, or blocked |
| <code>SIGCONT</code> | Allow stopped process to resume | Handler can be set in appropriate cases |

An exercise scoped to a child you created:

~~~bash
sleep 5 &
child_pid=$!

kill -STOP "$child_pid"
printf 'Da yeu cau stop PID=%s\n' "$child_pid"

ps -o pid,ppid,stat,comm -p "$child_pid"

kill -CONT "$child_pid"
wait "$child_pid"
printf 'Child status=%s\n' "$?"
~~~

On Linux, the <code>STAT</code> column may display <code>T</code> while the process is stopped. Because state changes with OS scheduling, <code>ps</code> is only a **snapshot**, not guaranteed to catch every transition.

**STOP is not shutdown**: a stopped process has not released files or run cleanup; when CONT is sent, it can resume its previous work. Sending TERM while a process is stopped also does not guarantee its user-space handler runs immediately.

### 14.1. SIGQUIT and Core Dumps

On many Unix terminals, Ctrl+\ can send **SIGQUIT** to the foreground process group. Default behavior usually terminates and may produce a **core dump** if permitted by the system.

Core dumps may contain sensitive data from memory. Do not test generating core dumps on real services just to learn signals; if debugging is needed, use a test environment with clear rules for storing/deleting data.

## 15. Exit Code of kill Differs from Exit Code of the Target Process

You must distinguish three statuses:

1. **Whether <code>kill</code> succeeded:** the signal request was sent/accepted based on permissions and identity.
2. **How the target process ended:** status collected by the parent via <code>wait</code>, or reported by the supervisor.
3. **How the orchestrating job/script ended:** the caller may return a code different from the child's status if not propagated properly.

~~~bash
sleep 30 &
child_pid=$!

kill -TERM "$child_pid"
send_rc=$?

if wait "$child_pid"; then
    child_rc=0
else
    child_rc=$?
fi

printf 'kill status=%s\n' "$send_rc"
printf 'child status=%s\n' "$child_rc"
~~~

<code>send_rc=0</code> does not prove the child finished cleanup. For <code>sleep</code> receiving default SIGTERM, <code>child_rc</code> is usually nonzero because the process was terminated by a signal.

### 15.1. $? Can Be Overwritten Immediately by a Log Command

~~~bash
bash -c 'exit 7'
printf 'Da chay xong\n'
printf 'Status doc muon=%s\n' "$?"
~~~

Here the last line reads the status of the preceding <code>printf</code>, not the child Bash status. You must **copy the code right as the process/command finishes**:

~~~bash
bash -c 'exit 7'
rc=$?
printf 'Status=%s\n' "$rc"
~~~

If using <code>set -e</code>, place potentially failing calls inside an appropriate conditional construct so the script does not exit before capturing the code.

### 15.2. Pipelines Can Mask Early-Stage Errors

~~~bash
false | true
codes=("${PIPESTATUS[@]}")

printf 'First=%s Last=%s\n' "${codes[0]}" "${codes[1]}"
~~~

By default, Bash usually takes the **last stage's** status as the overall pipeline status. <code>PIPESTATUS</code> holds the status of each stage of the most recently completed foreground pipeline; **copy it immediately** before calling any other command.

~~~bash
(
    set -o pipefail
    false | true
    rc=$?
    printf 'With pipefail=%s\n' "$rc"
)
~~~

In Bash, <code>pipefail</code> makes a pipeline reflect the nonzero code of the rightmost failing stage, or 0 if all succeeded. When a producer hits SIGPIPE, the overall result can change depending on whether <code>pipefail</code> is enabled or disabled.

### 15.3. Do Not Infer Cause Solely from Code 128+n

Bash on Unix typically returns a status greater than 128 when a child is terminated by a signal, often described as 128 + signal number. However:

- Signal numbers depend on the platform.
- A program can explicitly <code>exit</code> with that exact number.
- A process catching a signal can choose another exit code.
- A service manager may have a more detailed status report.

In operations, rely on **code + logs + signal type + application contract**; do not automatically classify every 143 code as "received TERM" in all cases.

## 16. Bash Cleanup Example: One Child, Explicit Exit Code, No Kill by Name

The script below demonstrates **managing one background child** created by the script itself, handling INT/TERM, and attempting to reap the child before exiting:

~~~bash
#!/usr/bin/env bash

set -u
child_pid=''

cleanup() {
    local original_rc=$?
    trap - EXIT

    if [[ -n $child_pid ]]; then
        # Chi yeu cau dung child do script tao.
        kill -TERM "$child_pid" 2>/dev/null || true
        wait "$child_pid" 2>/dev/null || true
    fi

    exit "$original_rc"
}

on_term() {
    printf 'Nhan TERM; bat dau shutdown\n' >&2
    exit 143
}

on_int() {
    printf 'Nhan INT; huy cong viec\n' >&2
    exit 130
}

trap cleanup EXIT
trap on_term TERM
trap on_int INT

sleep 5 &
child_pid=$!

if wait "$child_pid"; then
    child_pid=''
    printf 'Worker da hoan thanh\n'
    exit 0
else
    rc=$?
    child_pid=''
    printf 'Worker ket thuc voi status=%s\n' "$rc" >&2
    exit "$rc"
fi
~~~

**Key takeaways:**

1. <code>child_pid</code> is taken solely from <code>$!</code> of a child **just launched** by the script, not by searching PIDs across the system by name.
2. <code>trap cleanup EXIT</code> consolidates cleanup for termination paths where Bash permits traps to run.
3. The TERM/INT handlers explicitly choose **exit codes 143/130** per the Bash convention being applied; this is a script decision.
4. <code>original_rc=$?</code> saves the status before other cleanup commands can alter it.
5. <code>trap - EXIT</code> inside the handler prevents the handler from invoking itself again when <code>exit</code> is called inside.
6. After a <code>wait</code> has handled the child, the script sets <code>child_pid=''</code> so it does not signal an already-reaped PID.
7. <code>kill</code>/<code>wait</code> inside cleanup may return errors if the child has already exited; they are intentionally ignored because cleanup is best-effort, not because the main job succeeded.

**Important limitations:** while the shell is waiting on a process, signals and traps may experience latency per Bash semantics. If the child ignores TERM or hangs in an operation unresponsive to signals, <code>wait</code> may not finish as expected. This pattern **has no timeout/escalation**, and **does not stop any grandchild processes** the child might spawn.

Do not use this as a full production supervisor. To manage an entire process tree, design a process group/cgroup/service manager or launcher with an explicit contract and test on the target system.

### 16.1. Why Not Put kill -9 at the Start of Cleanup?

SIGKILL cannot be caught by the target process to flush output, close connections, finish transactions, or clean up state. Therefore, when an application has a TERM handler, **sending TERM first and waiting for a reasonable timeout** usually yields safer results.

If the timeout expires, escalation must be performed by a **mechanism that holds ownership and process state**. A PID saved long ago may have been reused; sending KILL to an unverified ID can affect another process.

### 16.2. Why Is an EXIT Trap Still Not Enough?

A signal may cause the shell to terminate through a path where the cleanup code you assumed **does not run**, especially SIGKILL. Catching TERM/INT separately lets the script define a cancellation policy, but it does not solve kernel crashes, power loss, or unresponsive children.

Data recovery design, timeouts, and out-of-script process management must be added for critical workflows.

## 17. Graceful Shutdown, Deadlines, and Escalation

A reliable workflow should have multiple stages:

~~~mermaid
flowchart TD
    A["Receive shutdown request"] --> B["Mark stop accepting new work"]
    B --> C["Notify workers/children to stop"]
    C --> D{"Have workers finished?"}
    D -->|Yes| E["Collect status, flush, close resources"]
    D -->|No| F{"Deadline expired?"}
    F -->|No| D
    F -->|Yes| G["Apply controlled escalation policy"]
    G --> E
    E --> H["Set completion/cancellation status and exit"]
~~~

| Step | Goal | What to Observe |
| --- | --- | --- |
| Stop accepting work | Avoid creating more in-progress tasks | New queues/tasks rejected |
| Request stop | Give children a chance to finish | TERM handler or custom protocol |
| Wait | Do not abandon running children | Wait/status of each child |
| Limit wait | Prevent jobs from hanging indefinitely | Orchestrator deadline |
| Escalation | Stop unresponsive workers | Ownership, group scope, policy |
| Verify | Do not publish partial output | Result/schema/transaction |
| Clean/recover | Leave no orphaned resources | Temp files, locks, sockets, and retries |

**There is no fixed grace period built into SIGTERM.** Deadlines may come from the container runtime, systemd, CI runner, or scheduler, and differ across environments.

### 17.1. Idempotency and Recovery Matter More Than a Long Trap

Even well-written EXIT traps and TERM traps cannot run when a process receives SIGKILL, the OS crashes, or power is lost. A safe workflow needs:

- Write output files to a **private temporary area**; publish only after verification completes.
- Be **retryable** without creating duplicate records or corrupting data (*idempotency*).
- Locks/leases with expiration or reclamation when a process disappears.
- Critical transactions managed by the storage system, not solely by a signal handler.
- Sufficient state logging to know which step finished and which step needs re-running.

**A trap is an opportunity for cleanup, not a guarantee that everything will always be cleaned up.**

## 18. SIGHUP, Terminals, and Background Services

**SIGHUP** originates from the terminal/session *hangup* mechanism. Many Unix daemons adopt the convention **HUP = reload configuration**; however, that is a contract **of each application**, not universal POSIX semantics.

Descriptive example only:

~~~bash
# Only use when the application documentation confirms HUP=reload:
# kill -HUP "$service_pid"
~~~

A program without a HUP handler may be terminated by default disposition. Therefore **do not test HUP on real services** before understanding what it will do.

### 18.1. nohup Is Not a Service Manager

~~~bash
nohup some_long_task > './task.log' 2>&1 &
task_pid=$!
~~~

<code>nohup</code> typically helps the invoked program **ignore SIGHUP**. However:

- Running in the background does not guarantee survival across all terminal/session close policies.
- <code>nohup</code> provides no automatic restart, health check, or retry.
- SIGTERM/SIGKILL or system shutdown can still terminate the job.
- The program can fail on its own, run out of disk, or hit a race with nobody monitoring it.
- Log redirection only saves output; it does not turn a process into a service with a proper lifecycle.

This is illustrative syntax. <code>some_long_task</code> is not an existing default executable. For long-running work, use an appropriate **service manager/scheduler/supervisor**.

### 18.2. PID 1 in a Container Does Not Handle Signals Like Every Normal Process

In a Linux container, the entrypoint is critical for **receiving signals**, **forwarding signals to the service**, and **reaping terminated children**. PID 1 in a PID namespace has special default signal-handling behavior; a shell wrapper running as PID 1 that does not forward signals or reap children can cause an unclean shutdown.

A single-service entrypoint pattern:

~~~bash
#!/usr/bin/env bash

# Prepare arguments and environment, then:
exec my_server --config './server.conf'
~~~

When <code>exec</code> succeeds, the server process replaces the entrypoint shell and **keeps the same PID**. This can deliver signals from the runtime straight to the server without an intermediate shell.

**Not a solution for every container.** If the server has multiple workers or children, reaping and signal handling are still needed. For multi-process workflows, a tiny init or explicit supervisor may be required. Test TERM, timeout, and cleanup in the actual container/runtime.

## 19. Signal Control on Non-Unix Systems: PowerShell/Windows

**Unix signals** belong to the POSIX model and corresponding OS mechanisms. Windows has different process/console control events, termination APIs, and Job Objects; **do not treat Windows as Unix just because a shell has similarly named commands**.

| Goal | Bash on Unix | PowerShell on Windows |
| --- | --- | --- |
| Request a process to stop | Send signal such as SIGTERM if permitted | Appropriate process control/API; <code>Stop-Process</code> is not synonymous with POSIX SIGTERM |
| Terminal interrupt | Ctrl+C usually sends SIGINT to foreground group | Console control events and host-specific behavior |
| Stop/resume temporarily | SIGSTOP/SIGTSTP/SIGCONT | Different Windows control APIs and mechanisms |
| Collect child result | Bash <code>wait</code>, <code>$?</code> | Process handle/ExitCode, <code>$LASTEXITCODE</code> for native |
| Clean up process group | Process group/session/cgroup/supervisor | Windows Job Objects/service/process manager when configured |
| Script cleanup | Bash <code>trap</code> | <code>try/finally</code>, host events, and proper child management |

### 19.1. PowerShell on Unix Still Needs OS-Layer Distinction

When <code>pwsh</code> runs on Linux/macOS, it is a process on a Unix system and can receive signals per OS mechanics. However, PowerShell script code does not use Bash's <code>trap</code>; PowerShell has its **own interrupt/termination handling mechanism**, and converting SIGTERM into an executed <code>finally</code> block is not guaranteed in every kind of shutdown.

Do not port a Bash cleanup script by mechanically replacing <code>trap</code> with <code>finally</code> without testing termination, child processes, and host policies.

### 19.2. PowerShell try/finally Cannot Catch Every Process Kill

Example:

~~~powershell
try {
    Write-Output 'Bat dau cong viec'
}
finally {
    Write-Output 'Cleanup trong duong dieu khien PowerShell'
}
~~~

<code>finally</code> is useful when PowerShell control flow passes through cases that allow this block to run, but **is not guaranteed to execute if the process is forcefully terminated** (similar to the SIGKILL issue on Unix).

For external processes in PowerShell, retain the Process handle/ID from where it was spawned, and use the target system's stop, wait, and timeout mechanisms rather than finding processes by name and terminating them en masse.

## 20. Signal-Related Troubleshooting Table

When a job does not stop, stops too early, or reports strange codes, identify **the layer where the event originates** instead of immediately adding <code>kill -9</code>.

| Symptom | Common Hypothesis | Safe Check |
| --- | --- | --- |
| Ctrl+C stops entire pipeline | SIGINT sent to foreground process group | Check PGID/job control and how the shell creates pipelines |
| Ctrl+C stops child but shell stays running | Interactive shell is not in the child's foreground group | Inspect PID/PGID; this may be expected behavior |
| SIGTERM sent successfully but process still alive | Process has handler, ignores signal, is stopped, or cleanup is slow | Inspect state, logs, shutdown contract, and deadline |
| Process prints no diagnostics but status is nonzero | Killed by signal or program returned an error itself | Collect status with wait, compare logs and contract |
| Bash TERM trap runs late | Shell waiting on foreground command or handling trap at safe point | Test with background child using wait; do not just trap and wait on foreground command |
| Stopped parent PID but grandchildren remain | Parent–child relationship does not automatically force descendants to terminate | Design supervisor/process group under owned management |
| <code>kill -0</code> succeeds but job makes no progress | Process may be sleeping/stopped/zombie or not the old job | Check state, start time, handle, and health check |
| <code>kill -0</code> fails | PID disappeared or permission denied | Read stderr, user/namespace permissions; do not assume a single cause |
| <code>yes &#124; head</code> returns 141 with pipefail | Producer hit SIGPIPE because consumer closed early | Check whether business logic intended early stop or hit an error |
| Job has many zombies | Parent not reaping children properly | Check wait/reaping and PID 1/subreaper |
| EXIT trap did not run | Process hit SIGKILL, crashed, or exited via unexpected path | Design out-of-process recovery, do not rely on a single trap |
| Shell returns 0 despite child receiving TERM | Parent did not propagate child status; log command overwrote <code>$?</code> | Save code right after wait and check script exit |
| Service does not reload on HUP | App does not define HUP as reload, or handler failed | Read app documentation; do not blindly test HUP |
| PowerShell job stopped with Stop-Process but children remain | Windows does not automatically kill all descendants by ParentProcessId | Use properly configured supervisor/Job Object |

### 20.1. Layer-by-Layer Investigation Procedure

1. **Identify the exact command and shell**: Bash, POSIX sh, PowerShell, or service manager?
2. **Gather process information**: PID, PPID, PGID, SID, start time, and state at observation time.
3. **Identify who generated the signal**: terminal, script, kernel, container runtime, or operator?
4. **Identify the recipient**: single PID, process group, script child, or another process?
5. **Check disposition/handler per application**: is the signal ignored, caught, or left at default?
6. **Check process state**: running, sleeping, stopped, zombie, exited, or reparented?
7. **Collect the right status**: <code>wait</code> on owned children; do not use the code from a subsequent <code>printf</code>.
8. **Inspect stdout/stderr separately**: warning logs do not alter exit status; signals do not automatically produce logs.
9. **Determine deadline and cleanup scope**: are there children/grandchildren that need to be stopped?
10. **Reproduce in a controlled environment** with short self-created children before applying actions to real services.

On Linux with procps-ng, example to inspect a **verified PID**:

~~~bash
ps -o pid,ppid,pgid,sid,stat,comm -p "$known_pid"
~~~

On systems with <code>pstree</code>:

~~~bash
pstree -ap "$known_pid"
~~~

These utilities/columns are not strictly portable across Linux, macOS, and BSD. **Do not use a <code>ps</code> snapshot as proof that the PID will still refer to the exact same process when sending a signal later.**

## 21. Practice Exercises with Guided Answers

The exercises below use **learner-created children**, or analyze pseudocode only. Do not send signals to service PIDs, other users' processes, or unverified process groups.

### Exercise 1. Distinguish SIGTERM and SIGKILL

**Question:** Why should an application that needs to flush data receive SIGTERM first, rather than always receiving SIGKILL? Can SIGKILL be caught to write a final log?

**Answer:** TERM can be caught so the application can clean up in an orderly way. SIGKILL cannot be caught, ignored, or blocked; you cannot rely on an in-process handler to write logs or commit transactions after receiving SIGKILL. Data preservation additionally requires recovery/idempotency.

### Exercise 2. Send a Signal to the Bash Script Itself

Create a test script with the content:

~~~bash
#!/usr/bin/env bash

on_usr1() {
    printf 'Received USR1\n'
}
trap on_usr1 USR1

kill -USR1 "$BASHPID"
printf 'Still running\n'
~~~

**Question:** With a handler, what does the script normally do after receiving USR1? What if the handler is removed?

**Answer:** With the handler, Bash runs the function and normally continues to the line <code>Still running</code>. If the handler is removed, default SIGUSR1 behavior normally terminates the process. Hence do not send USR1 to a process whose contract you do not know.

### Exercise 3. kill Success Differs from Child Success

~~~bash
sleep 20 &
pid=$!

kill -TERM "$pid"
send_rc=$?

wait "$pid"
child_rc=$?

printf 'send=%s child=%s\n' "$send_rc" "$child_rc"
~~~

**Question:** Why can <code>send</code> be 0 while <code>child</code> is nonzero?

**Answer:** <code>send</code> only reports the result of the signal-sending call; <code>child</code> is the target process status, typically reflecting that <code>sleep</code> was terminated by SIGTERM. Specific codes may vary by system.

### Exercise 4. Trap and Original Exit Code

~~~bash
cleanup() {
    local rc=$?
    printf 'Cleanup with previous status=%s\n' "$rc" >&2
    return "$rc"
}
trap cleanup EXIT

bash -c 'exit 9'
~~~

**Question:** Why must <code>$?</code> be saved before printing logs? What if the last statement is replaced with <code>printf</code> before exiting?

**Answer:** A log-printing command can overwrite the status read by the handler. You must save the error status immediately to avoid falsely concluding that the task succeeded.

### Exercise 5. SIGPIPE and Early Consumer Stop

~~~bash
(
    set -o pipefail
    yes | head -n 2
    printf 'Status=%s\n' "$?"
)
~~~

**Question:** Why can status be nonzero even though two lines were printed?

**Answer:** <code>head</code> stops after two lines; producer <code>yes</code> may keep writing and receive SIGPIPE. <code>pipefail</code> reflects the failing stage's code. Given the requirement "first two lines", this may be a valid early termination, though the status still needs to be understood.

### Exercise 6. Why Can Ctrl+C Affect Multiple Processes?

Suppose an interactive shell runs a foreground pipeline consisting of three executables. **Question:** Does Ctrl+C normally send SIGINT to a **single PID** or to the **foreground process group**?

**Answer:** Normally the terminal driver sends SIGINT to the foreground process group, which may include all three stages. A PID and a PGID serve different roles; pipe relationships also differ from parent–child relationships.

### Exercise 7. STOP Differs from TERM

~~~bash
sleep 5 &
pid=$!

kill -STOP "$pid"
kill -CONT "$pid"
wait "$pid"
~~~

**Question:** After STOP, has the child finished and had its resources reclaimed?

**Answer:** No. STOP pauses execution; CONT lets it resume. The script still needs <code>wait</code> to collect status when the child actually finishes.

### Exercise 8. Zombies and SIGCHLD

A C application creates three children; all three terminate nearly simultaneously, yet the parent only receives SIGCHLD once.

**Question:** Can we conclude only one child died?

**Answer:** No. Standard signals can be coalesced; the parent must use an appropriate waitpid/reaping mechanism to collect all finished children. In simple Bash scripts, use <code>wait</code> for tracked jobs/children instead of treating each SIGCHLD as one record.

### Exercise 9. Grandchildren Still Alive After Parent Stops

Script A creates worker B; B creates C and exits. A holds B's PID and sends TERM to that PID.

**Question:** Is C guaranteed to stop as well?

**Answer:** No. PPID/tree relationships do not automatically propagate TERM to every descendant. C may be reparented or belong to another group/session; a properly designed supervisor/group management mechanism is needed from the start.

### Exercise 10. TERM in a Container

A container runs a Bash wrapper as PID 1. The wrapper starts a server without using <code>exec</code>, without forwarding TERM, and without reaping children.

**Question:** What problems can occur when the runtime requests the container to stop?

**Answer:** The server may not receive TERM in time, may not clean up, or dead children may be left waiting to be reaped; when the deadline expires, the runtime may force termination. Check PID 1, signal handling, entrypoint <code>exec</code>/forwarding, and init/supervisor mechanisms.

### Exercise 11. Does HUP Always Reload?

**Question:** Daemon A uses SIGHUP to reload configuration. Can you use <code>kill -HUP</code> on daemon B and assert it reloads just like A?

**Answer:** No. HUP has a default disposition and each application decides its own handler; an application that does not handle HUP may terminate.

### Exercise 12. Why Not Use kill -0 for Health Checks?

**Question:** Does a successful <code>kill -0 PID</code> prove the server is responding to requests?

**Answer:** No. The process may be waiting, stopped, a zombie, or no longer the old process due to PID reuse. Health checks should verify real business interfaces/metrics; kill -0 only gives an existence/permission indication at the time of the check.

## 22. Comprehensive Scenario: Cancelling a Report-Generation Job in CI

Suppose a CI system has three components:

~~~mermaid
flowchart TD
    C["CI runner / supervisor"] --> P["Bash report-generation script"]
    P --> W["Data transformation worker"]
    W --> F["Temp / output file"]
    C -.->|"Shutdown request"| P
    P -.->|"TERM / stop protocol"| W
    P --> R["Wait / verify status"]
    R --> V{"Output complete?"}
    V -->|Yes| O["Publish report"]
    V -->|No| X["Record cancelled state and rollback/retry"]
~~~

**Operational requirement:** when CI cancels a job, the old report must not be replaced by a partially written new file. The worker should get a chance to close data, yet the system must not hang forever if the worker is unresponsive.

Design plan:

1. The runner has an explicit stop-request contract and **deadline**, not relying on an assumption that SIGTERM has a fixed wait interval.
2. The Bash script saves the PID/handle of the worker it creates right at spawn time, rather than inferring PIDs from executable names.
3. The worker writes results to a **private temporary file**, not directly overwriting the live report.
4. Upon receiving TERM, the script stops accepting new work and signals the worker to stop per the worker's protocol; it does not send KILL immediately.
5. The parent waits for/collects exit status and inspects the temporary file. Publish the result only **if both status and contents are valid**.
6. If the deadline is exceeded, the runner/supervisor performs escalation **on the owned process group**.
7. When killed by SIGKILL/crash and cleanup does not run, the next job run must detect stale temp files, handle locks/leases, and retry safely.
8. Separate stdout/stderr logging; **do not treat a WARNING line on stderr as an error status**, and do not let diagnostics leak into the output format.

Example of a **simple worker skeleton**, clarifying only signals and status:

~~~bash
#!/usr/bin/env bash

worker_pid=''

cleanup() {
    local rc=$?
    trap - EXIT
    if [[ -n $worker_pid ]]; then
        kill -TERM "$worker_pid" 2>/dev/null || true
        wait "$worker_pid" 2>/dev/null || true
    fi
    exit "$rc"
}
trap cleanup EXIT
trap 'printf "Cancel requested\n" >&2; exit 143' TERM

bash -c 'sleep 2; printf "REPORT_READY\n"' &
worker_pid=$!

if wait "$worker_pid"; then
    worker_pid=''
    printf 'Worker completed; validate output before publish\n'
else
    rc=$?
    worker_pid=''
    printf 'Worker failed: %s\n' "$rc" >&2
    exit "$rc"
fi
~~~

**Note:** this example does not write a report file, lacks validation, timeouts, and full descendant management; it is only a **starting point for a single child's lifecycle**. Do not take this template straight to production while omitting those missing requirements.

## 23. Checklist for Designing Safe Process Control with Signals

1. **Identify OS/shell:** Linux, macOS, BSD, or Windows PowerShell? Do not apply POSIX semantics to every host.
2. **Choose the right signal type:** TERM to request stop, INT for interrupt, HUP only when the app has a reload contract, KILL as a last resort.
3. **Know who emits the signal:** terminal, kernel, runtime, supervisor, or another script?
4. **Know the exact target:** PID, PGID, session, or child tracked by the script? Do not guess from process names.
5. **Do not use stale PIDs:** PID reuse can cause kill to hit the wrong process.
6. **Verify permissions:** user rights, namespaces, policies, and whether the target process can actually receive the signal.
7. **Understand disposition/mask:** not every signal is handled immediately or catchable.
8. **Do not use standard signals as a zero-loss queue:** multiple emissions can coalesce while pending.
9. **Design an orderly TERM handler:** stop accepting work, ask workers to stop, wait, flush, and publish results properly.
10. **Understand Ctrl+C and process groups:** foreground groups can contain multiple processes, not just one PID.
11. **Do not treat STOP as exit:** a paused process has not cleaned up.
12. **Do not assume HUP=reload:** read the service's specific contract.
13. **Handle SIGPIPE per pipeline goal:** legitimate early termination differs from truncated output.
14. **Use wait to collect child status:** do not rely on SIGCHLD as a 1:1 record.
15. **Distinguish kill status from child status:** successful send does not prove the child stopped.
16. **Save <code>$?</code> immediately:** avoid letting <code>printf</code> or another command overwrite the status to report.
17. **Trap the right signals:** TERM/INT are signals; <code>EXIT</code> is a shell mechanism and does not run in all cases.
18. **Clean up only owned scope:** do not kill processes by common names or unverified PGIDs.
19. **Have an out-of-process deadline/escalation:** do not wait forever on a child ignoring TERM.
20. **Design recovery when traps do not run:** temp files, locks, retries, idempotency, transactions.
21. **Test edge cases:** child already exited, TERM arriving during wait, Ctrl+C, pipeline SIGPIPE, worker ignoring TERM, container PID 1.
22. **Observe with appropriate tools:** <code>ps</code>, <code>pstree</code>, supervisor logs, OS state, not just a single stderr line.

---

**Remember:** **Signals are a Unix mechanism for asynchronously notifying events and controlling processes**, not stderr data and not an automatic guarantee that a process has stopped. **SIGTERM** usually allows orderly shutdown, **SIGINT** is typically associated with Ctrl+C, **SIGPIPE** occurs when a pipe has no remaining reader, **SIGCHLD** informs the parent of child state changes; **SIGKILL/SIGSTOP** cannot be caught or ignored by a process. Signals can be sent to a **PID or process group** subject to permissions and scope, while parent–child is a distinct relationship. For reliable automation, **retain accurate child identity, handle traps and wait properly, preserve exit status, and implement deadlines and recovery**, then test on the actual Unix/shell/service manager where you deploy.
