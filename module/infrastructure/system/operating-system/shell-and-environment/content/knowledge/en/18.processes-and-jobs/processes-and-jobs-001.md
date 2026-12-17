# Parent Processes, Child Processes, and Process Trees

## 1. How Can a Single Command Create an Entire Process Tree?

In Bash, you invoke:

~~~bash
bash -c 'printf "Child started\n"; sleep 2; printf "Child finished\n"'
~~~

Conceptually, the interactive shell spawns a child Bash process to execute the code snippet, and that child Bash can launch the <code>sleep</code> program:

~~~text
terminal
└── bash (interactive shell)
    └── bash -c '...' (child shell)
        └── sleep 2 (running)
~~~

This diagram is only **one possible snapshot**, not a fixed tree. Short-lived processes may finish before they are observed; a shell may optimize the final command by replacing the currently running program; and an IDE, terminal multiplexer, container, or service manager may introduce additional parent layers outside.

This lesson belongs to the **Processes and Jobs** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module. The module's goal is to master the shell, paths, quoting, environment variables, I/O streams, pipelines, and exit codes; and to practice writing scripts, controlling processes, configuring PATH, and distinguishing Bash from PowerShell for safe, testable automation. Parent–child relationships are foundational for understanding who launches a task, who must wait for the result, why a process can remain alive after the shell exits, and how to stop only the intended scope.

**Learning objectives:** After this lesson, you can:

- Distinguish a program, a process, and a thread.
- Understand PID, PPID, and how a process tree is formed.
- Describe the roles of <code>fork</code>, <code>exec</code>, and <code>wait</code> at a practical Unix level.
- Inspect the tree using <code>ps</code>, <code>pstree</code>, or <code>/proc</code> where supported.
- Identify process relationships in shell scripts, subshells, pipelines, and background jobs.
- Explain zombies, orphans, reparenting, process groups, sessions, and job control.
- Check exit status, send signals, and clean up child processes within a safe scope.
- Compare Bash/Unix with Windows PowerShell, <code>Start-Process</code>, and CIM.
- Practice parent/child process scenarios independently without interfering with other users' processes.

## 2. Programs, Processes, Threads, and Jobs

A **program** is executable code; a **process** is an execution instance managed by the operating system with a PID and resources. A process can contain multiple **threads**; threads in the same process typically share memory while maintaining their own execution context.

| Term | Nature | Example |
| --- | --- | --- |
| Program | Code or executable file | <code>bash</code>, <code>sleep</code>, <code>pwsh</code> |
| Process | An entity managed by the OS, with a PID | One run of <code>bash -c ...</code> |
| Thread | Unit of execution inside a process | A server's request-handling thread |
| Parent process | Process that creates/launches a child via an OS mechanism | A shell launching an external command |
| Child process | Process created from a parent | A child Bash or CLI utility |
| Process tree | Parent–child relationships at a point in time | Shell → script → worker |

One executable file can be run multiple times and create multiple PIDs. Conversely, a process can replace its running program via <code>exec</code> on Unix **without changing its PID**.

Do not equate **one command line** with **one process**: <code>cd</code>, <code>read</code>, variable assignments, many forms of <code>printf</code>, and control structures can be shell builtins that do not create an external process. Conversely, a command invoking an external program may cause that program itself to spawn multiple processes or threads.

### 2.1. A Process Tree Is an Origin Tree, Not a Data-Flow Diagram

Diagram:

~~~mermaid
flowchart TD
    A["Parent shell"] -->|"spawns child"| B["Child script/interpreter"]
    B -->|"spawns child"| C["Worker A"]
    B -->|"spawns child"| D["Worker B"]
    C -.->|"exchanges data"| D
~~~

Solid arrows represent **parent–child** relationships; dashed arrows indicate **data flow/communication**. Two processes reading from and writing to the same pipe are not necessarily direct parent and child of each other. In a typical shell pipeline, the stages are **sibling** child processes organized by the shell.

### 2.2. A Shell Job Is Not Synonymous With a Process

In shells that support job control, a job may consist of **one or more processes** (such as an entire pipeline), tracked by the shell so it can be placed in the background, brought to the foreground, or waited on. A job ID such as <code>%1</code> is an identifier managed by the shell; it is not a global PID and is not synonymous with a process group ID.

In the Windows operating system, the term **Job Object** refers to a different kernel mechanism; it is not identical by default to a Bash job or a PowerShell background job.

## 3. PID and PPID: Identifiers and Parent–Child Relationships

- **PID** (*process identifier*) is the number identifying a process within the observed OS/PID namespace scope.
- **PPID** (*parent process identifier*) is the PID of the **current** parent.
- A process tree is constructed by linking PID–PPID relationships.

Hypothetical example on Linux:

| PID | PPID | Command | Role |
| ---: | ---: | --- | --- |
| 900 | 1 | <code>sshd</code> | Service |
| 1010 | 900 | <code>sshd: user</code> | Served session |
| 1020 | 1010 | <code>bash</code> | Interactive shell |
| 1030 | 1020 | <code>bash ./job.sh</code> | Child shell running script |
| 1040 | 1030 | <code>sleep 5</code> | Child of script while alive |

**The PIDs and relationships above are illustrative only.** Service managers, SSH environments, containers, GUI terminals, and PID namespaces can make the actual tree look quite different from this example.

### 3.1. PID and PPID Are Not Immutable

PIDs are **reused** after an old process terminates and the operating system reclaims it. Therefore, a PID file written yesterday is not enough to be sure a <code>kill</code> command today targets the intended process.

A PPID can **change** when the parent dies and the child is adopted by another process via OS reparenting. A <code>ps</code> table is only a **current snapshot**, not the full launch history.

Inside a Linux container, a process can even have different PID numbers when observed from different **PID namespaces**. Do not mix host-visible PIDs with container-visible PIDs when writing process-management scripts.

### 3.2. BASHPID, $$, and PPID in Bash

~~~bash
printf 'BASHPID=%s\n' "$BASHPID"
printf '$$=%s\n' "$$"
printf 'PPID=%s\n' "$PPID"
~~~

In a normal interactive Bash shell, <code>$$</code> and <code>BASHPID</code> are usually equal. However, in a **Bash subshell**, <code>$$</code> may still represent the root shell's PID, whereas <code>BASHPID</code> represents the PID of the Bash instance executing the current context:

~~~bash
printf 'Outer: $$=%s BASHPID=%s\n' "$$" "$BASHPID"

(
    printf 'Subshell: $$=%s BASHPID=%s\n' "$$" "$BASHPID"
)
~~~

<code>BASHPID</code> is a Bash-specific variable, not POSIX <code>sh</code> syntax. <code>PPID</code> in Bash reflects the parent according to Bash semantics; when you need to verify OS-level relationships, cross-check with <code>ps</code> or OS inspection facilities rather than relying solely on one variable across all subshell contexts.

## 4. Creating, Replacing Programs, and Reaping Children on Unix

Common Unix model:

1. **fork:** creates a child process with initial state following OS inheritance rules.
2. **exec:** replaces the program inside a process with another program; <code>exec</code> itself **does not create a new PID**.
3. **wait / waitpid:** the parent receives the child's completion status and reaps its exit information to prevent lingering zombies.

~~~mermaid
flowchart TD
    A["Parent PID=P"] -->|"fork/spawn"| B["Child PID=C"]
    B -->|"exec program"| C["New program still PID=C"]
    C -->|"exit or signaled"| D["Child has exit status"]
    A -->|"wait / reap"| E["Parent receives status"]
    D --> E
~~~

Modern shells/runtimes may use other optimized spawn techniques, but this model is sufficient for reasoning about **parent–child relationships, lifecycles, and exit codes**.

### 4.1. What Can a Child Inherit?

When launching a child from a shell, commonly relevant items include:

- **Working directory** at the time of spawn.
- **Exported environment variables**, not automatically including all private shell variables.
- **stdin, stdout, stderr** and file descriptors/handles inherited according to configuration.
- Certain attributes related to **session, process group, privileges, and resource limits** depending on the OS and spawn mechanism.
- Command arguments set by the caller/launcher.

A child **has no automatic channel to modify** the parent's shell variables, cwd, or functions back in the parent. If the child needs to return results, use stdout/files/sockets/IPC or exit status according to an explicit protocol.

### 4.2. Practicing One Parent and One Child

~~~bash
printf 'Parent BASHPID=%s\n' "$BASHPID"

bash -c '
    printf "Child: BASHPID=%s PPID=%s\n" "$BASHPID" "$PPID"
    sleep 1
    printf "Child finished\n"
' &

child_pid=$!
printf 'Parent recorded PID=%s\n' "$child_pid"

wait "$child_pid"
rc=$?
printf 'Child exit status=%s\n' "$rc"
~~~

In this self-contained Bash example, <code>bash -c</code> creates a child; <code>&amp;</code> runs the job in the background, and <code>$!</code> stores the PID associated with the most recently started background job. For a simple invocation of a child Bash, <code>$!</code> is usually the child Bash's PID. <code>wait</code> waits for the job/child and collects the result.

**There is no fixed ordering between parent and child logs**: they can execute concurrently according to OS scheduling. If the child Bash finishes very quickly, a <code>ps</code> check in between may no longer see it.

## 5. Is One Line in a Script One Process?

No. Commands come from different sources:

~~~bash
#!/usr/bin/env bash

name='Lan'
printf 'Hello, %s\n' "$name"
cd /tmp || exit 1
sleep 2
~~~

- <code>name='Lan'</code> is an assignment executed by Bash.
- <code>printf</code> is typically a **Bash builtin**.
- <code>cd</code> is a builtin to change the working directory of the Bash instance running the script.
- <code>sleep</code> is typically an **external executable** that may run in a child process; shells also apply optimizations depending on command position.

You cannot count processes merely by counting lines in a script.

### 5.1. Running a New Script Differs From Sourcing a File

Suppose <code>settings.sh</code> contains:

~~~bash
MY_FLAG='enabled'
~~~

When run with:

~~~bash
bash ./settings.sh
printf 'MY_FLAG=<%s>\n' "${MY_FLAG-}"
~~~

the file runs in a **different Bash process**, so variable changes in the child do not automatically propagate back to the calling shell. To load configuration into the current shell itself:

~~~bash
source ./settings.sh
printf 'MY_FLAG=%s\n' "$MY_FLAG"
~~~

<code>source</code> does not create a process merely by reading the file; the code executes in the current shell. However, if the sourced file itself invokes external executables or launches background processes, those commands **still create additional processes**.

**Warning:** Sourcing an untrusted file can modify the caller's variables, cwd, PATH, traps, and shell settings; always verify the file's origin.

### 5.2. A Function Is Not a New Process by Default

~~~bash
show_pid() {
    printf 'Function BASHPID=%s\n' "$BASHPID"
}
printf 'Shell BASHPID=%s\n' "$BASHPID"
show_pid
~~~

A normally invoked Bash function typically runs in the current shell. No fork is needed just to call a function. If the function is placed in a pipeline or backgrounded, the execution context can change:

~~~bash
show_pid | cat
~~~

In a typical Bash pipeline, the function stage may execute in a subshell environment; consequently, its PID and whether variable changes persist after the pipeline can differ from a direct call.

### 5.3. Subshells and Command Grouping

~~~bash
printf 'Parent BASHPID=%s\n' "$BASHPID"

(
    printf 'Subshell BASHPID=%s\n' "$BASHPID"
    cd /tmp || exit 1
)

printf 'Parent PWD=%s\n' "$PWD"
~~~

Parentheses <code>( ... )</code> create a Bash subshell environment. On Unix in typical cases, the shell executes this group in a separate process, so a <code>cd</code> change does not affect the parent shell.

Compare with curly-brace grouping:

~~~bash
{
    printf 'Group in current shell: %s\n' "$BASHPID"
    local_value='set in current shell'
}
printf '%s\n' "$local_value"
~~~

Curly braces <code>{ ...; }</code> only group commands and **do not create a separate process by default**. However, a brace group placed in a pipeline, subshell, or background call will behave accordingly.

### 5.4. Command Substitution Is Also an Isolated Environment

~~~bash
value=$(printf 'result\n')
printf 'Value=%s\n' "$value"
~~~

<code>$(...)</code> captures stdout to substitute into an expression. In Bash, the inner commands run in a **subshell environment**; exact optimizations/process details may vary by case. Variable changes inside do not propagate back to the caller.

Command substitution also **strips trailing newlines** from stdout and is not suitable for preserving binary data with embedded NUL bytes. Do not use it to prove process boundaries merely by inspecting text contents.

## 6. exec: The Same PID Can Run a New Program

The Bash builtin <code>exec</code> requests **replacing the current shell** with an external executable:

~~~bash
bash -c '
    printf "Before exec: BASHPID=%s\n" "$BASHPID"
    exec sleep 2
'
~~~

In the invocation above, a child Bash process is used to avoid replacing the interactive shell you are using. When <code>exec sleep 2</code> succeeds, the child Bash's PID **becomes the PID of the process running sleep**; the child shell executes no statements after it.

Conceptually:

~~~text
Before exec:  parent shell → child bash (PID=C)
After exec:   parent shell → sleep      (PID=C)
~~~

This is why **a PID is not permanently bound to an executable name**. One snapshot early on may show Bash and a later snapshot may show sleep while still being the same PID.

### 6.1. exec in a Container Entrypoint

A Bash entrypoint often prepares configuration and ends with:

~~~bash
#!/usr/bin/env bash

# Set parameters and environment.
exec my_server --config './server.conf'
~~~

This lets the server **replace the entrypoint shell**, which is cleaner for PID tracking and signal delivery. However, the server can still spawn children; inside a PID namespace, zombie reaping and shutdown must still be addressed by the container architecture.

<code>my_server</code> is an illustrative executable only, **not a program guaranteed to be installed**.

### 6.2. Do Not Over-Infer From bash -c

~~~bash
bash -c 'sleep 2'
~~~

Bash may optimize the final external command using <code>exec</code>, so **you cannot assume two processes—Bash and sleep—always coexist**. When you want to demonstrate exec explicitly, use an explicit <code>exec</code> statement inside a child Bash as shown above.

## 7. Inspecting the Tree on Unix: ps, pstree, /proc

### 7.1. ps and Key Columns

On Linux with procps-ng:

~~~bash
ps -o pid,ppid,pgid,sid,stat,comm -p "$BASHPID"
~~~

| Column | Meaning | What Not to Confuse |
| --- | --- | --- |
| <code>PID</code> | Process ID | Not permanent; can be reused |
| <code>PPID</code> | Current parent ID | Not the full lifecycle history |
| <code>PGID</code> | Process group ID | Not the same meaning as PPID |
| <code>SID</code> | Session ID | Not identical to terminal or shell |
| <code>STAT</code> | State and auxiliary flags | Names/codes may vary by platform |
| <code>COMM</code> | Command/task name | Not the full argv string |

<code>ps</code> options and columns **are not fully portable** across Linux, macOS, and BSD. The example above targets Linux; check the target machine's manual if different.

View the full tree in procps-ng style (output may be long):

~~~bash
ps -ef --forest
~~~

The printed tree is a **snapshot**, not an exact record of the entire spawn history. While <code>ps</code> reads process data, processes can still be created or exit.

### 7.2. pstree on Systems Where Installed

~~~bash
pstree -ap "$BASHPID"
~~~

The <code>pstree</code> utility is not installed on all Unix systems. On Linux with a supporting version, <code>-p</code> shows PIDs and <code>-a</code> shows argv; the output helps inspect live child processes at sampling time.

**Do not treat the displayed command line as an absolute source of truth**: names or argv can be truncated or altered, and some processes may have exited before you saw them.

### 7.3. Observing a Child While It Is Still Running

~~~bash
bash -c '
    printf "Child BASHPID=%s\n" "$BASHPID"
    sleep 8
    printf "Child done\n"
' &

child_pid=$!
ps -o pid,ppid,stat,comm -p "$child_pid"

wait "$child_pid"
printf 'Exit status=%s\n' "$?"
~~~

The <code>sleep 8</code> duration provides enough time to observe. It is not guaranteed that <code>ps</code> will always return exactly one child line if the process is stopped/canceled or the runtime behaves unusually.

### 7.4. /proc Is a Conditional Interface on Linux

On Linux with <code>/proc</code> mounted and appropriate read permissions:

~~~bash
grep -E '^(Name|State|Pid|PPid|NSpid):' "/proc/$BASHPID/status"
~~~

<code>/proc/<PID>/status</code> can contain name, state, PID, PPID, and namespace PIDs when supported by the kernel. **Do not apply this path verbatim to macOS or Windows.**

In containers, <code>NSpid</code> (when present) helps clarify why a PID appears with different numbers across namespaces.

## 8. Pipelines Typically Have Multiple Sibling Processes

Example:

~~~bash
printf 'alpha\nbeta\ngamma\n' | grep 'a' | wc -l
~~~

Bash connects the previous stage's stdout to the next stage's stdin. For external commands, the shell typically launches each stage as a process, and the stages can **run concurrently/overlap**.

~~~mermaid
flowchart TD
    S["Bash shell"] -->|"parent–child"| A["Stage 1: producer"]
    S -->|"parent–child"| B["Stage 2: grep"]
    S -->|"parent–child"| C["Stage 3: wc"]
    A -.->|"data pipe"| B
    B -.->|"data pipe"| C
~~~

In a typical shell pipeline, <code>grep</code> and <code>wc</code> are **sibling** children (same parent shell), not the downstream stage being a child of the upstream stage. Byte transport in a pipe and PID–PPID relationships are **two independent layers**.

Stages using Bash builtins may also run in a subshell environment, with special exceptions like <code>lastpipe</code> under suitable conditions. Thus, the diagram depicts the common process model and does not guarantee every builtin always gets its own PID.

### 8.1. Shell Variables Inside Pipeline Stages

~~~bash
count=0

printf 'a\nb\n' | while IFS= read -r line; do
    count=$((count + 1))
done

printf 'Count in parent=%s\n' "$count"
~~~

In typical Bash execution, the <code>while</code> loop is a pipeline stage running in a subshell, so the outer shell's <code>count</code> variable may remain 0.

If you are reading from a file and want to preserve variable changes:

~~~bash
count=0
while IFS= read -r line || [[ -n $line ]]; do
    count=$((count + 1))
done < './records.txt'
printf 'Count=%s\n' "$count"
~~~

This example assumes <code>records.txt</code> exists. Using redirection instead of <code>cat file | while ...</code> avoids creating a pipeline solely to read a file and avoids the common scoping pitfall.

### 8.2. Pipelines and Exit Status

~~~bash
false | true
codes=("${PIPESTATUS[@]}")

printf 'Stage 1=%s Stage 2=%s\n' "${codes[0]}" "${codes[1]}"
~~~

By default, Bash typically uses the **last stage's** exit status as the overall pipeline status, so an earlier stage failure can be masked. The <code>PIPESTATUS</code> array holds the exit codes of each stage in the most recently completed pipeline; you must **copy it immediately after the pipeline** before running any other command.

~~~bash
(
    set -o pipefail
    false | true
    rc=$?
    printf 'With pipefail=%s\n' "$rc"
)
~~~

<code>pipefail</code> makes the pipeline return the non-zero status of the rightmost failing stage, or 0 if all stages return 0. This is critical when a process tree generates data in multiple steps and a producer may fail even though the final consumer succeeded.

## 9. Background Jobs: & and $! Do Not Replace wait

~~~bash
sleep 2 &
job_pid=$!

printf 'Started background job PID=%s\n' "$job_pid"
wait "$job_pid"
rc=$?
printf 'Completed with status=%s\n' "$rc"
~~~

The <code>&amp;</code> operator tells Bash not to wait for the job to finish before continuing to the next command. <code>$!</code> provides the PID associated with the most recent background job; for a simple external program call, it is usually that program's PID.

**However, <code>&amp;</code> does NOT mean:**

- That the child is guaranteed to outlive the parent shell.
- That the child will not receive signals from the terminal.
- That the child is completely detached from the current session or process group.
- That the child automatically logs output, retries, or gets cleaned up when the script exits.
- That the parent shell automatically knows whether it succeeded without calling <code>wait</code> or another synchronization mechanism.

### 9.1. Multiple Background Jobs: Keep Each Job's PID

~~~bash
sleep 1 &
pid_a=$!

sleep 2 &
pid_b=$!

wait "$pid_a"
rc_a=$?

wait "$pid_b"
rc_b=$?

printf 'A=%s B=%s\n' "$rc_a" "$rc_b"
~~~

This pattern records and waits for two children created by the script **without automatically sending signals to out-of-scope processes**. The output can be 0/0 when both complete normally.

In Bash, <code>wait</code> without a PID can wait for known child jobs according to shell semantics; however, to associate outcomes with individual tasks, store each PID or use a job-tracking mechanism with clear labels.

### 9.2. A Background Pipeline Can Have Multiple PIDs

~~~bash
printf 'hello\n' | cat &
job_pid=$!
wait "$job_pid"
~~~

This is **one background job** but may consist of multiple processes. For a background pipeline, <code>$!</code> typically relates to the PID of the **last stage** (or job under Bash semantics), **not a list of every PID in the pipeline**. Do not treat a single PID as proof that you manage every child/grandchild.

To control an entire group of processes, you need to understand process groups/sessions, or design an appropriate wrapper/process manager rather than inferring an entire tree from <code>$!</code> alone.

### 9.3. jobs, fg, and bg Apply in Job-Control Contexts

In an interactive Bash session with job control:

~~~bash
sleep 30 &
jobs -l
~~~

Bash typically lists jobs, their states, and associated PIDs. You can use <code>fg %1</code> or <code>bg %1</code> to transition a job when **job %1 belongs to the current shell and exists**. These are interactive operations; do not hardcode <code>%1</code> into CI scripts because job IDs are session-dependent and may refer to a different job.

In non-interactive shells, job control is typically disabled by default. Therefore, <code>jobs</code>, <code>fg</code>, and <code>bg</code> do not have the same applicability as in an interactive terminal.

## 10. Process Lifecycle: Running, Waiting, Stopped, and Terminated

A process does not have just two states ("exists/does not exist"). On Linux, <code>ps</code> typically reports state via characters in the <code>STAT</code> column.

| Common Linux State | General Meaning | Notes |
| --- | --- | --- |
| <code>R</code> | Running or runnable | Does not mean 100% CPU usage |
| <code>S</code> | Interruptible sleep/wait | Usually waiting for I/O, timer, or condition |
| <code>D</code> | Uninterruptible sleep | Usually kernel I/O; not automatically an error |
| <code>T</code> | Stopped by signal/job control or tracing | Cause must be determined |
| <code>Z</code> | Zombie: exited, but exit status not yet reaped | No longer executing business code |
| Additional flags | E.g. <code>+</code>, <code>s</code>, <code>l</code> | Platform- and <code>ps</code>-tool-dependent |

These symbols are common **Linux procps** conventions, not a universal table across all OSes.

### 10.1. Waiting Does Not Mean Hung

A child calling <code>sleep</code> spends most of its time in a waiting state. A server waiting on a socket or a producer waiting on a pipe may also consume no CPU while waiting. Combine **elapsed time, state, resources, and work objective** before concluding a process is hung.

~~~bash
sleep 5 &
child=$!

ps -o pid,ppid,stat,comm -p "$child"
wait "$child"
~~~

This is a small, safe check requiring no administrative privileges. After <code>wait</code>, <code>sleep</code> has normally finished, so a subsequent <code>ps</code> call will typically no longer see it.

## 11. Zombie: Child Exited, Parent Has Not Reaped It

On Unix, when a child exits, the kernel must retain certain metadata such as **exit status** so the parent can retrieve it via <code>wait</code>/<code>waitpid</code>. Until the parent reaps it, the child may appear in a **zombie** (<code>Z</code>) state.

~~~mermaid
flowchart TD
    A["Parent spawns child"] --> B["Child running"]
    B -->|"exit"| C["Child exited, status retained"]
    C -->|"Parent has not waited"| D["Zombie may be observed"]
    D -->|"Parent waits/reaps"| E["Entry reclaimed"]
    C -->|"Parent reaps promptly"| E
~~~

Key points:

- A zombie is **not** a child still executing code.
- A zombie generally **no longer holds execution memory like an active process**, though it still occupies a process table entry/slot that needs to be reaped.
- Sending <code>SIGTERM</code> or <code>SIGKILL</code> directly to a zombie **does not make it resume or clean itself up**.
- The proper fix is for the parent to **reap the exit status**; if the parent exits, OS reparenting/reaping handles it according to OS rules.
- Systems may have auto-reap rules via signal/OS configuration, so not every terminated child is observable as a zombie.

### 11.1. Using wait to Reap Your Own Child

~~~bash
bash -c 'exit 12' &
pid=$!

wait "$pid"
rc=$?

printf 'Child finished with exit=%s\n' "$rc"
~~~

In Bash, <code>wait</code> not only blocks until the child finishes, it also retrieves the **exit status** of the shell-tracked child/job.

When using <code>set -e</code>, a <code>wait</code> returning non-zero can cause the script to exit in certain contexts. To handle errors explicitly:

~~~bash
if wait "$pid"; then
    printf 'Child succeeded\n'
else
    rc=$?
    printf 'Child returned %s\n' "$rc" >&2
fi
~~~

This snippet assumes <code>pid</code> still refers to a job/child known to the calling shell and not yet reaped otherwise. **Do not call wait multiple times and assume subsequent calls still return the original status**, as status caching and behavior for invalid PIDs depend on shell/context.

### 11.2. Orphans Are Different From Zombies

An **orphan** is a child that remains alive after its original parent has exited. It may continue running depending on signals, session, terminal, process manager policy, or OS rules.

A **zombie** is a process that has terminated but whose status has not yet been reaped. The two concepts describe **two different states/problems**:

| Term | Is the Child Still Executing Code? | Management Issue |
| --- | --- | --- |
| Running/sleeping child | May still have work to do | Parent should track and wait if appropriate |
| Zombie | No | Parent must reap exit status |
| Living orphan | Possibly | Reparented; requires lifecycle management via proper mechanism |

Do not write test scripts that deliberately spawn large numbers of real zombies just to observe the <code>Z</code> column in production; the conceptual model and <code>wait</code> examples are sufficient for core skills.

## 12. When a Parent Exits: Orphans and Reparenting

On Linux/Unix, if a parent exits while its child is still alive, the kernel changes the living child's parent (*reparenting*). The child is typically assigned to an appropriate **init/reaper** or **subreaper** process in the system/namespace.

~~~text
Before:
init/reaper
  └── parent (PID=P)
      └── child (PID=C)

After parent exits:
init/reaper or subreaper
  └── child (PID=C, new PPID)
~~~

**Not every child is reparented directly to host PID 1.** Linux also has subreapers and PID namespaces, especially in containers. PPID is an observed relationship after reparenting, not proof of who **originally** created the child.

### 12.1. Does a Parent's Death Automatically Kill Its Children?

**There is no universal Unix rule that when a parent dies, all children are killed.** However, children can still be affected by:

- <code>SIGHUP</code> when a session/terminal closes in certain scenarios.
- Signals sent by the terminal to the **foreground process group**.
- Shell job-control mechanisms.
- A service manager, container runtime, cgroup, or process supervisor actively stopping the entire group.
- Closed pipes/FDs when the parent dies, causing the child to read EOF or encounter <code>SIGPIPE</code> on write.
- OS-specific or launcher-specific policies.

Likewise, claiming "a child always survives after its parent dies" is also false. Behavior must be determined from the **session, process group, resources, and process manager** in use.

### 12.2. nohup and & Are Not the Same

~~~bash
my_long_task &
~~~

The syntax above runs a background job in the shell, without guaranteeing survival after logout.

~~~bash
nohup my_long_task > './task.log' 2>&1 &
~~~

<code>nohup</code> typically causes the invoked program to **ignore SIGHUP**, while stdout/stderr are explicitly redirected. Still, it does not turn the child into a supervised service, does not automatically restart it on crash, and **does not guarantee survival across every session-close or shutdown policy**.

For long-running, critical, supervised work, use an appropriate job scheduler, service manager, or process supervision mechanism. <code>my_long_task</code> is an illustrative placeholder only; do not run it without knowing its effects and environment.

## 13. Process Groups, Sessions, and Controlling Terminals

Beyond PID/PPID, Unix systems have important group relationships:

- **Process group (PGID):** a group of processes for signal management and job control; multiple processes in the same pipeline can belong to one group.
- **Session (SID):** a collection of process groups associated with a session.
- **Controlling terminal:** a terminal attached to a session according to specific rules.
- **Foreground process group:** the group to which the terminal currently delivers signals from control keys such as Ctrl+C.

~~~mermaid
flowchart TD
    T["Controlling terminal"] --> S["Session SID=S"]
    S --> FG["Foreground process group PGID=A"]
    S --> BG["Background process group PGID=B"]
    FG --> P1["Process 1"]
    FG --> P2["Process 2"]
    BG --> P3["Process 3"]
~~~

**Process group membership does not match parent–child relationships.** One group can hold multiple sibling processes; a parent process may not belong to the same group as all of its descendants.

### 13.1. Ctrl+C Usually Sends a Signal to the Entire Foreground Process Group

In an interactive Unix terminal, Ctrl+C usually causes the terminal driver to send **SIGINT** to the **foreground process group**, not just the shell's PID or just the process currently printing to the screen.

When running a foreground pipeline such as:

~~~bash
cat './large.log' | grep 'ERROR' | less
~~~

pressing Ctrl+C can affect **multiple stages** belonging to the foreground process group. Actual behavior also depends on the shell, terminal settings, and whether processes handle/ignore SIGINT.

Do not send a signal to a single arbitrary PID and call it "canceling the pipeline": one PID may represent only one stage while other stages keep running.

### 13.2. Ctrl+Z, bg, and fg Have Usage Conditions

In an interactive shell with job control, Ctrl+Z usually sends **SIGTSTP** to the foreground group. The shell can keep the job in a stopped state so you can run:

~~~bash
jobs -l
~~~

The commands <code>fg %1</code> or <code>bg %1</code> are only meaningful if **job %1 belongs to the current shell** and exists. Do not run them carelessly in a session holding important jobs; select only jobs you are authorized to manage.

In CI or non-interactive scripts, job control is typically off, so do not design automation around bringing a task back to the foreground with <code>fg</code>.

### 13.3. setsid and Session-Detached Processes

A program or utility like <code>setsid</code> on supported systems can create a new session. However, detaching a session **does not automatically** provide logging, monitoring, restarts, or privilege changes. If a reliable daemon/service is required, use a service manager rather than manually chaining detach commands without lifecycle management.

## 14. Signals Are Control Messages, Not Process-Deletion Commands

On Unix, signals can be used to request or force a process to change state:

| Common Signal | Practical Meaning | Key Reminder |
| --- | --- | --- |
| <code>SIGTERM</code> | Default termination request | Application can catch it and clean up resources |
| <code>SIGINT</code> | Interrupt request, typically from Ctrl+C | May be sent to the whole foreground group |
| <code>SIGHUP</code> | Terminal/session hangup or reload request by convention | Exact semantics defined by application |
| <code>SIGCHLD</code> | Notification that a child's status changed | Parent still needs to reap status appropriately |
| <code>SIGSTOP</code> | Stop process; cannot be caught/ignored | Not equivalent to termination |
| <code>SIGCONT</code> | Resume a stopped process | Does not prove work completed |
| <code>SIGKILL</code> | Forces kernel termination; cannot be caught or cleaned up in process | Use only after considering consequences |

### 14.1. Sending SIGTERM to the Exact Child You Created

~~~bash
sleep 30 &
child_pid=$!

kill -TERM "$child_pid"
wait "$child_pid"
rc=$?

printf 'Child wait status=%s\n' "$rc"
~~~

This example **sends a signal only to the <code>sleep</code> process just launched by the script**, without guessing a PID from the system. The status may correspond to termination by SIGTERM, often <code>143 = 128 + 15</code> in Bash on Linux, though you should not treat that number as an absolute portable standard.

A process may complete or be stopped for another reason between obtaining its PID and sending the signal. In real systems, clear ownership/lifecycle tracking is required, and long-running processes should not be managed solely by an unverified stored PID.

### 14.2. kill -0 Checks Only Partially

~~~bash
kill -0 "$child_pid" 2>/dev/null
~~~

In Bash/Unix, signal number 0 does not request process termination; it is commonly used to check whether **the PID exists and the caller has permission to send a signal under OS rules**.

However, success **does not prove the process is making progress**, **does not cleanly distinguish zombies**, and **does not guarantee the PID still refers to the same process when a subsequent action occurs**. Thus, <code>kill -0</code> does not replace a process handle, wait, or supervision system.

### 14.3. Why Not Send kill to a Negative PID Without Understanding PGID?

On Unix, signal APIs and tools support **process-group targeting** with negative values. If you mistake a PGID or pass a value from an unverified PID, you can stop **many unrelated processes** in the same group.

In this lab, **use only the PID of the child you just created** and wait on it. Stopping an entire process group requires an ownership policy, explicit group creation, and specific PGID verification; do not assume <code>kill -TERM -$pid</code> is a safe way to clean up an entire tree.

## 15. Handling Exit Codes From Multiple Children

When a parent creates multiple children, each child has an independent exit status. Checking only the status of the last shell command is usually **insufficient**:

~~~bash
bash -c 'sleep 1; exit 0' &
pid_ok=$!

bash -c 'sleep 1; exit 7' &
pid_bad=$!

wait "$pid_ok"
rc_ok=$?

wait "$pid_bad"
rc_bad=$?

printf 'Success task=%s; failing task=%s\n' "$rc_ok" "$rc_bad"
~~~

Here you must **store both PIDs** and **read both results**. If you simply run <code>echo</code> after backgrounding and inspect <code>$?</code>, you may only see <code>echo</code>'s status, not the background tasks' statuses.

### 15.1. wait -n Is a Bash Feature, Not General POSIX sh

Modern Bash can use <code>wait -n</code> to wait for **the next child/job to complete** among those tracked by the shell. It is useful for worker pools, but support details and knowing **which PID** finished depend on the Bash version and options like <code>-p</code> where available.

For just two jobs as above, using individual <code>wait "$pid"</code> calls is clearer and compatible with more environments.

### 15.2. One Process Returning 0 Does Not Mean All Descendants Succeeded

A script can spawn a background child and return 0 immediately before waiting for that child. In that case, **the parent script's exit code** can be 0 even if another child later fails.

For CI jobs, define explicitly: when the run is considered complete, which children must be waited on, whether partial results are acceptable, and what status is returned to the scheduler.

## 16. Cleaning Up a Script's Own Children on Exit

A script that spawns background jobs must design who is responsible for **stopping and reaping** children if the script fails or is canceled.

Example managing only a child launched by the script itself:

~~~bash
#!/usr/bin/env bash

child_pid=''

cleanup() {
    if [[ -n $child_pid ]]; then
        kill -TERM "$child_pid" 2>/dev/null || true
        wait "$child_pid" 2>/dev/null || true
    fi
}
trap cleanup EXIT

sleep 3 &
child_pid=$!

if wait "$child_pid"; then
    child_pid=''
    printf 'Worker completed\n'
else
    rc=$?
    child_pid=''
    printf 'Worker failed: %s\n' "$rc" >&2
    exit "$rc"
fi
~~~

Explanation:

- <code>$!</code> stores the PID of the child just launched; the script does not use a PID of unknown origin.
- <code>trap cleanup EXIT</code> invokes cleanup when the shell exits through appropriate paths. There is **no** cleanup opportunity on <code>SIGKILL</code> or certain crashes.
- <code>kill -TERM</code> asks the child to stop first; <code>wait</code> attempts to reap its status.
- Once <code>wait</code> has finished handling the child, setting <code>child_pid=''</code> prevents cleanup from sending a signal to an already-completed PID.
- Cleanup errors are ignored **intentionally** here, which is not how errors should be handled for every command.

**Limitation:** This pattern manages only one direct child. If it spawns further descendants, stopping the direct child does not automatically stop the whole tree. You need a properly designed process group/supervisor or OS tracking mechanism, not just a single PID.

### 16.1. Do Not Lose the Error Code While Logging

~~~bash
# Error-prone pattern:
# some_tool
# printf 'Finished\n'
# exit $?
~~~

By the time <code>exit $?</code> runs, the code has been overwritten by <code>printf</code>'s status. Instead:

~~~bash
if some_tool; then
    printf 'Completed\n'
else
    rc=$?
    printf 'Failed: %s\n' "$rc" >&2
    exit "$rc"
fi
~~~

<code>some_tool</code> is an illustrative example. When combining <code>wait</code>, <code>trap</code>, <code>set -e</code>, and signals, test success, failure, and interruption branches thoroughly.

### 16.2. Signal-Related Error Codes Must Be Interpreted Correctly

On Unix, Bash typically represents a process terminated by a signal as **128 + signal number**, e.g., SIGINT often maps to 130 and SIGTERM often maps to 143. This is an observed shell convention and does not guarantee every program uses the same code mapping. A script can also explicitly exit with such a number. Use **both signal information and the application's contract** to draw conclusions.

## 17. Windows and PowerShell: PIDs and Parents Exist, With Different Mechanisms Than Unix

Windows also has process IDs and parent process information, but its process creation, object handles, console control events, Windows Job Objects, and lifecycle management **are not clones of POSIX fork/exec/wait/signals**.

| Topic | Common in Bash/Unix | Common in Windows/PowerShell |
| --- | --- | --- |
| Process creation | Fork/exec or equivalent spawn APIs | Windows process creation APIs, Start-Process |
| Identification | PID and PPID within a PID namespace | Windows process ID and ParentProcessId |
| Collecting result | <code>wait</code>, waitpid, <code>$?</code> | Process handle/ExitCode, <code>$LASTEXITCODE</code> |
| Waiting | Bash <code>wait</code> | <code>Wait-Process</code>, Process.WaitForExit |
| Stopping | POSIX signals, process groups | Stop-Process, console events, Job Objects |
| Jobs | Shell job control | PowerShell jobs / Windows Job Objects are different mechanisms |
| Replacing program keeping PID | Unix exec | Do not mechanically apply the POSIX exec model to Windows |

On Windows, a parent exiting **has no general rule** that all children automatically terminate. A service manager or Job Object can enforce its own policy, but only when processes actually reside within that management mechanism.

### 17.1. Inspecting the Current PowerShell Process

~~~powershell
Write-Output "Current PowerShell PID: $PID"

Get-Process -Id $PID |
    Select-Object ProcessName, Id, StartTime
~~~

<code>$PID</code> is an automatic variable identifying the current PowerShell process. <code>Get-Process</code> provides process details, though it does not provide a portable parent property across all platforms/versions by default.

### 17.2. ParentProcessId via CIM on Windows

On Windows with the appropriate CIM cmdlets and provider:

~~~powershell
$info = Get-CimInstance -ClassName Win32_Process -Filter "ProcessId = $PID"

$info | Select-Object ProcessId, ParentProcessId, Name, CreationDate
~~~

<code>Win32_Process.ParentProcessId</code> exposes the parent relationship as reported by Windows. This is a **Windows** interface and does not apply verbatim on Linux/macOS.

**Caution:** ParentProcessId may reference an already-dead process, and PIDs can be reused. When verifying the exact relationship of a long-running process, combine creation time, handles, or reliable monitoring rather than comparing ID numbers alone.

### 17.3. Start-Process Launches a New Process

If PowerShell 7 is available on PATH:

~~~powershell
$child = Start-Process -FilePath 'pwsh' -ArgumentList '-NoProfile -Command "Start-Sleep -Seconds 3"' -PassThru

Write-Output "Child process ID: $($child.Id)"
$child.WaitForExit()
Write-Output "Child exit code: $($child.ExitCode)"
~~~

- <code>Start-Process</code> launches <code>pwsh</code> as **another process**.
- <code>-PassThru</code> returns a Process object for the caller to track.
- <code>WaitForExit()</code> waits for that process to complete.
- <code>ExitCode</code> is read after the process has exited.
- On Windows, how Start-Process opens windows/consoles depends on configuration; on other platforms certain parameters may be restricted.

The example uses a <code>-Command</code> snippet with no complex data. With argument strings containing spaces/quotes from users, understand <code>Start-Process -ArgumentList</code> and how the target application parses command lines. **Do not assume an ArgumentList string array always preserves exact argv boundaries across all versions.**

Windows PowerShell 5.1 typically uses the executable <code>powershell.exe</code>; PowerShell 7 uses <code>pwsh</code>. Do not assume the two programs share the same runtime.

### 17.4. Wait-Process Can Wait, But Is Not an Exit-Code API

~~~powershell
Wait-Process -Id $child.Id
~~~

This command waits for the specified process where supported, but **does not directly return an exit code** as a numeric assignment. When you need the status of a process launched with <code>Start-Process -PassThru</code>, keep the Process object and read <code>ExitCode</code> after completion.

Do not use an old, unverified PID to wait for or stop a process, as PIDs can be reused.

## 18. PowerShell Scripts, Jobs, and Runspaces Are Not the Same as Processes

### 18.1. Invoking .ps1 in the Current Host

~~~powershell
& './job.ps1'
~~~

PowerShell can run a <code>.ps1</code> file in the **script scope** of the current PowerShell host. This does not mean it automatically creates a **new PowerShell process** just to run the file.

Compare:

~~~powershell
pwsh -NoProfile -File './job.ps1'
$exitCode = $LASTEXITCODE
~~~

The <code>pwsh -File</code> form actually launches another PowerShell process if <code>pwsh</code> is installed and found. The caller can read that process's native exit code via <code>$LASTEXITCODE</code> immediately after the call.

The line above assumes the script file exists. Results from a script in the same PowerShell host can be **.NET objects**, whereas across a process boundary data must travel via appropriate streams/serialization formats.

### 18.2. Start-Job and Job Objects

~~~powershell
$job = Start-Job -ScriptBlock {
    Start-Sleep -Seconds 1
    'Job completed'
}

Wait-Job -Job $job | Out-Null
Receive-Job -Job $job
Remove-Job -Job $job
~~~

This is a **PowerShell background job** tracked by the host. With standard <code>Start-Job</code> in many PowerShell versions, the work typically runs in a separate PowerShell process. However, <code>Job.Id</code> is the ID of the **PowerShell job object**, not a guaranteed OS PID.

<code>Wait-Job</code> only waits for the job to reach a terminal state; to ensure success, you must also check **job state, recorded errors, and the result contract**. <code>Receive-Job</code> retrieves stored job output and does not turn errors into success.

### 18.3. Thread Jobs and ForEach-Object -Parallel

In PowerShell 7:

~~~powershell
1..4 | ForEach-Object -Parallel {
    Start-Sleep -Milliseconds 200
    "Done $_"
} -ThrottleLimit 2
~~~

<code>ForEach-Object -Parallel</code> processes items using **runspaces**, without creating a separate OS process per item. Thread jobs (when the module/feature is installed) also typically use threads/runspaces within the same host process.

Therefore, **a PID tree does not reflect the threads** of a multithreaded application. An application can utilize multiple CPU cores even when <code>ps</code> shows only one main PID.

### 18.4. Stop-Process Does Not Automatically Stop an Entire Tree

~~~powershell
# Execute only after verifying the exact process you own:
# Stop-Process -Id $child.Id
~~~

Stopping a PID on Windows does not guarantee all its descendants are stopped. If you need to manage an entire group, use a supervisor, launcher, or Windows Job Object designed for lifecycle management. Do not terminate all processes named <code>pwsh</code> or <code>powershell.exe</code> en masse: that can disrupt unrelated work.

## 19. Diagnosing a Process Tree When a Job Behaves Unexpectedly

A reliable procedure:

1. **Identify the host:** Interactive Bash, CI shell, PowerShell, container, service manager, or IDE?
2. **Identify the invocation method:** Direct executable, <code>bash -c</code>, script via interpreter, source, <code>pwsh -File</code>, or wrapper?
3. **Record child identity at spawn:** <code>$!</code> for a simple Bash job, or the Process object from Start-Process.
4. **Inspect the tree:** PID, PPID, command name, start time, state, and PGID/SID if available.
5. **Distinguish relationships:** A stdin/stdout pipe is not proof of a parent–child process relationship.
6. **Check lifecycle state:** Is the child running, waiting, stopped, zombie, reparented, or already exited?
7. **Check signals:** Which process group receives Ctrl+C, is HUP involved, or is a service manager intervening?
8. **Check wait/status:** Did the parent wait properly for every child? Was a worker's error masked?
9. **Verify before stopping:** PIDs can be reused, and PPIDs can change.
10. **Check cleanup:** Are descendants still running, holding file descriptors/pipes, or writing files after the main job exits?
11. **Test a minimal case:** Spawn a short <code>sleep</code> child in a test environment instead of touching real processes.
12. **Choose a management strategy:** Use an appropriate supervisor/process group/job object if you must guarantee the whole tree stops.

| Symptom | Hypothesis to Check | Action |
| --- | --- | --- |
| Child PID no longer visible | Process exited before sampling | Save and <code>wait</code> for status; use a longer-lived test case |
| Stopped parent PID but grandchild processes remain | Descendants are not killed automatically via PPID | Manage the group with an ownership-verified mechanism |
| Script returns 0 even though background worker failed | Parent did not wait/read child code | Save each PID, wait, and aggregate statuses |
| State <code>Z</code> appears | Zombie not reaped by parent | Fix parent or supervisor reaping logic |
| PPID changed after shell exited | Reparenting to reaper/subreaper | Observe lifecycle instead of inferring origin from final PPID |
| <code>jobs</code> empty in another terminal | Job table is local shell state | Use OS tools to inspect cross-shell processes |
| Ctrl+C affects multiple stages | SIGINT sent to foreground group | Check PGID and design signal handling |
| PowerShell -Parallel creates no child PIDs | Runspaces execute inside host process | Observe threads/runspaces and measure CPU |
| Windows ParentProcessId no longer exists | Parent died or PID reuse occurred | Cross-check CreationDate and handles if needed |
| Container has zombies or unclean shutdown | PID 1/reaper/entrypoint child & signal handling insufficient | Design entrypoint/init/supervisor and wait properly |

### 19.1. Do Not Treat Process Name as "Ownership"

Name-lookup commands like <code>pgrep</code> on Unix or <code>Get-Process</code> on Windows can return multiple processes belonging to **other users/jobs**. Matching names are not sufficient reason to send a signal.

When a script needs to clean up workers, store handles/PIDs from **its own spawn calls** and design clear group/lifecycle boundaries. This is much safer than finding all processes named <code>python</code> or <code>bash</code> and terminating them.

### 19.2. Low CPU Alone Does Not Imply Zombie

A process sleeping while waiting for I/O, timers, or network typically has low CPU usage even while functioning properly. A zombie executes no code, has a distinct state, and cannot be "woken up" by adding CPU. Read <code>STAT</code>, exit codes, timeouts, and wait conditions according to OS semantics.

## 20. Guided Hands-On Verification Exercises

### Exercise 1. Distinguish Shell PID and Subshell PID

In Bash:

~~~bash
printf 'Outer: $$=%s BASHPID=%s\n' "$$" "$BASHPID"

(
    printf 'Inner: $$=%s BASHPID=%s\n' "$$" "$BASHPID"
)
~~~

**Question:** Why can <code>$$</code> be identical while <code>BASHPID</code> differs?

**Guided answer:** In Bash, <code>$$</code> typically reflects the root shell per the special parameter's semantics; <code>BASHPID</code> reflects the PID of the Bash process executing the subshell. To verify OS-level relationships, cross-check with <code>ps</code> on a suitable platform.

### Exercise 2. Identify the Parent of a Child Bash

~~~bash
printf 'Parent PID=%s\n' "$BASHPID"

bash -c '
    printf "Child PID=%s PPID=%s\n" "$BASHPID" "$PPID"
    sleep 2
    printf "Done\n"
' &

pid=$!
wait "$pid"
~~~

**Question:** What is the typical PID/PPID relationship between parent and child? Why can output lines appear in different orders?

**Answer:** The child Bash typically sees a PPID matching the parent Bash that launched it in a direct launch; log order depends on scheduling. Do not infer relationships solely from output line ordering.

### Exercise 3. Do Builtins Always Create New Processes?

~~~bash
printf 'Before=%s\n' "$BASHPID"

do_work() {
    printf 'Function=%s\n' "$BASHPID"
}
do_work
printf 'After=%s\n' "$BASHPID"
~~~

**Question:** Why are all three numbers typically equal?

**Answer:** The <code>printf</code> builtin and normal function calls are executed by Bash within the current shell; spawning a child process for each command is not required.

### Exercise 4. Compare source With bash script.sh

Suppose <code>config.sh</code> contains:

~~~bash
PROJECT_MODE='test'
~~~

Try in Bash:

~~~bash
PROJECT_MODE='before'
bash ./config.sh
printf 'After bash=%s\n' "$PROJECT_MODE"

source ./config.sh
printf 'After source=%s\n' "$PROJECT_MODE"
~~~

**Expected:** After <code>bash ./config.sh</code>, the parent shell variable remains <code>before</code>; after <code>source</code>, the variable typically becomes <code>test</code>. Explain why this relates to **execution environment** rather than just command-name syntax.

### Exercise 5. Practicing wait and Exit Status

~~~bash
bash -c 'sleep 1; exit 5' &
pid=$!

if wait "$pid"; then
    printf 'Unexpected success\n'
else
    rc=$?
    printf 'Expected code=%s\n' "$rc"
fi
~~~

**Expected:** Code 5 is received by the caller via <code>wait</code> in this example. Explain why checking <code>$?</code> after a <code>printf</code> statement would no longer yield the worker's code.

### Exercise 6. Is a Pipeline a Data Relationship or a Parent–Child Relationship?

~~~bash
printf 'A\nB\n' | grep 'A' | wc -l
~~~

**Question:** Is <code>grep</code> always a child process of <code>printf</code>? Can the three stages overlap in execution?

**Answer:** No. In a typical Bash pipeline, the shell organizes the stages, usually as sibling child processes; the pipe only connects stdout/stdin. Stages can progress concurrently, though <code>wc</code> may wait for EOF before printing the final count.

### Exercise 7. Are Zombies and Orphans the Same?

Two scenarios:

- A: child has exited, parent has not reaped its status.
- B: child is still running, original parent has exited.

**Question:** Which scenario is a zombie, and which is an orphan?

**Answer:** A is a zombie while the OS retains its status awaiting reaping; B is a living orphan and may be reparented. A zombie is no longer running work, so sending a kill signal directly to it does not replace the parent's <code>wait</code>.

### Exercise 8. Why Not Kill All Processes With the Same Name?

A machine has three <code>python</code> processes belonging to three applications. Your script spawns one Python child and wants to cancel it.

**Question:** Should you find every PID named <code>python</code> and send SIGTERM?

**Answer:** No. Keep the identity of the process **created by the script itself**, verify it is still within your management scope, and stop it intentionally. If the child has descendants, design an appropriate group/launcher/supervisor; **process name does not prove ownership**.

### Exercise 9. PowerShell: PID and ParentProcessId

On Windows with CIM:

~~~powershell
Write-Output "Current PID=$PID"

Get-CimInstance -ClassName Win32_Process -Filter "ProcessId = $PID" |
    Select-Object ProcessId, ParentProcessId, Name, CreationDate
~~~

**Question:** If the parent PID is no longer in the process table, can you conclude the command failed?

**Answer:** No. The parent may simply have exited; ParentProcessId is an observed relationship value, subject to pointing to an exited process or PID reuse. Cross-check job lifecycle and status.

### Exercise 10. Distinguishing a PowerShell Job From a PID

~~~powershell
$job = Start-Job -ScriptBlock { Start-Sleep -Seconds 1; 42 }

Write-Output "Job ID=$($job.Id)"
Wait-Job -Job $job | Out-Null
Receive-Job -Job $job
Remove-Job -Job $job
~~~

**Question:** Why is <code>$job.Id</code> not a guaranteed OS PID?

**Answer:** It is an identifier of a PowerShell job object. How the job is implemented and which process is involved depend on the job type/host, so Job.Id cannot be used in place of a PID to call <code>Stop-Process</code> or construct an OS process tree.

## 21. Synthesis Scenario: CI Script Spawns a Worker and Waits for a Report

Suppose a CI job needs to invoke a child to generate a report. The script must:

1. Launch the worker with **explicit paths and arguments**.
2. Record the PID/process handle **immediately upon creation**.
3. Redirect stdout/stderr as needed so logs do not mix with report data.
4. Wait for the worker to finish and collect its **exit code**.
5. Publish output only if the worker returns an acceptable status and the file is valid.
6. On error/interruption, attempt to clean up owned children without signaling arbitrary PIDs.

A simple Bash skeleton with a child Bash returning results over stdout:

~~~bash
#!/usr/bin/env bash

report='./report.txt'
temp='./report.tmp'

# Example: worker writes one line and returns 0.
bash -c 'printf "READY\n"; exit 0' > "$temp" &
worker_pid=$!

if wait "$worker_pid"; then
    if [[ -s $temp ]]; then
        if mv -- "$temp" "$report"; then
            printf 'Published %s\n' "$report"
            exit 0
        fi
        printf 'Failed to publish report\n' >&2
        exit 3
    fi

    printf 'Worker succeeded but output is empty\n' >&2
    exit 4
else
    rc=$?
    printf 'Worker failed with status %s\n' "$rc" >&2
    exit "$rc"
fi
~~~

**This is an illustrative example that writes** <code>report.tmp</code> and may replace <code>report.txt</code> in the current directory. Run it only in a test directory you are permitted to modify. It does not yet cover cleaning up the temporary file on job failure, preventing concurrent writers, timeouts, preserving state under SIGKILL, or validating report contents against a real schema.

In production, use a **unique temporary file** created safely (e.g., <code>mktemp</code> in the same target directory), appropriate cleanup traps, timeouts, schema validation, and child/descendant supervision. The example above is intentionally simple to focus on **the parent waiting for the child and deciding based on exit status**.

### 21.1. Why Not Just Check Whether the File Exists?

A worker might write **part** of a file and then fail. The presence of a file does not prove the job is complete. Both worker status and content verification are required before exposing output where another system can read it.

### 21.2. What If the Worker Spawns Additional Sub-Workers?

When a child creates multiple descendants, the parent CI script does not automatically hold handles/statuses for **every grandchild**. You can design the child to <code>wait</code> on all its descendants and return 0 only when all work is done, or use a process supervisor/job manager that supports managing the whole group.

Do not solve this by killing all processes with the same name, as that operation is unscoped and can break other jobs.

### 21.3. Translating the Example to PowerShell

In PowerShell, you can use <code>Start-Process -PassThru</code> and wait on the process, or call an executable directly and read <code>$LASTEXITCODE</code>. If using <code>Start-Job</code>, inspect the job state and output/error records via PowerShell's job mechanism.

Distinguish clearly between:

- A PowerShell <code>Job</code> object.
- A <code>System.Diagnostics.Process</code> object.
- A Windows Process ID.
- Parallel threads/runspaces.
- The business-level success state of the report.

## 22. Checklist for Managing Process Trees

- **Identify the entity:** Program, process, thread, or shell job?
- **Record the exact PID/handle at spawn time:** Do not infer from file name or process name.
- **Distinguish PID and PPID:** Current PPID can change due to reparenting; PIDs can be reused.
- **Know how the shell executes it:** Builtin, function, source, subshell, exec, or external executable?
- **Know pipelines have multiple stages:** Pipe relationships are not parent–child relationships.
- **Preserve input/output boundaries:** Quote argv/paths properly; redirect stdout/stderr intentionally.
- **Wait for required children:** Use Bash <code>wait</code> or Process.WaitForExit, not just checking that the parent script returned.
- **Collect every task's status:** Do not treat one final 0 code as proof all workers succeeded.
- **Distinguish zombies and orphans:** Zombies have exited but await reaping; orphans may still be running after their old parent exited.
- **Understand PGID and SID:** Ctrl+C typically affects the entire foreground process group, not a single PID.
- **Send signals only to processes you are authorized to manage:** Do not kill by generic name or stale PIDs.
- **Design cleanup:** Traps, wait, supervisors, timeouts, and descendant management where applicable.
- **Watch platform differences:** Bash/Unix signals and Windows Processes/Job Objects differ.
- **Do not confuse PowerShell job IDs with PIDs:** Parallel runspaces/threads also do not necessarily spawn new processes.
- **Observe with the right tools:** ps/pstree/proc on appropriate Unix systems; Get-Process/CIM on appropriate Windows systems.
- **Test in the real environment:** CI, schedulers, containers, and interactive terminals differ in sessions and job control.
- **Ensure output completeness:** Verify exit status and data before publishing results.

---

**Key takeaway:** **Parent–child processes** are a relationship between OS-managed processes observed via PID and PPID at a given instant; a **process tree** is merely a snapshot of those relationships. On Unix, children are commonly created via fork/spawn, may swap programs via exec without changing PID, and must have their exit status reaped by the parent via wait. Pipelines can spawn multiple sibling processes exchanging bytes, while shell jobs and process groups are not synonymous with a single PID. When a parent exits, children do not automatically die; they may be reparented or affected by signals/process managers depending on context. In PowerShell/Windows, PID/parent concepts remain useful, though job/runspace APIs and mechanisms differ from Unix. For reliable automation, **save the exact child identity, wait for the exact result, control signals, and clean up within proper scope**, rather than guessing from process names or stale tree snapshots.
