# Observing Process Trees, Threads, Context Switches, and Termination Signals

When an application is running, the operating system must track which processes are created, which processes are waiting, which threads are using the CPU, and when a job terminates. These concepts are directly connected: a process can create child processes and multiple threads; the scheduler multiplexes the CPU among threads; and signals allow requesting a process to react or terminate.

This lab connects four perspectives: **process trees**, **threads**, **context switches**, and **termination signals**. Learners will use Linux command-line tools to observe real processes, run a multithreaded program, read context-switch counters, and send controlled signals.

This article belongs to the **Integrated Practice** chapter in the computer science system foundations track. The goal is to know how to ask the right questions, choose appropriate observation tools, interpret results, and safely clean up test processes.

## 1. Objectives and Lab Environment

After completing this lab, learners will be able to:

- Read PID and PPID relationships and construct a process tree.
- Distinguish processes from threads and observe TIDs within a process.
- Explain why the scheduler performs context switches and distinguish voluntary from involuntary context switches.
- Read process states, context-switch counters, and waiting indicators.
- Send SIGTERM, observe termination, and explain the roles of wait/waitpid, zombies, and SIGCHLD.

The examples use Linux or a POSIX-compatible environment, Bash, and procps. Some commands such as pstree, pidstat, and perf may need to be installed separately. On Windows, WSL or a test Linux machine can be used to perform these steps; tool names and output formatting may vary.

**Safety principle:** only send signals to PIDs that you created yourself in this lab. Always verify the PID before using kill. Never send signals to system PIDs, other users' processes, or a PID taken from an old example.

## 2. Distinguishing Programs, Processes, and Threads

A **program** is a file containing code and data that can be loaded for execution. A **process** is a running instance of a program, with an address space and resources managed by the operating system. A process may contain one or more **threads** of execution.

| Concept | Meaning | Example information to observe |
|---|---|---|
| Program | Code and data stored in a file | Executable path |
| Process | Running entity with its own resources and state | PID, PPID, state, address space |
| Thread | Unit of execution within a process | TID/LWP, state, stack, registers |
| Parent process | Process that creates another process | PPID of the child process |
| Child process | Process created from another process | Own PID and PPID pointing to parent |

On Linux, threads within the same process normally share the address space, code, data, file descriptors, and many process resources. Each thread still has its own stack, registers, program counter, and scheduling state. Each Linux thread is represented by the kernel as a task with a distinct TID; threads in the same group share a TGID, which usually corresponds to the PID seen by applications.

This explains why a process can have one PID yet multiple TIDs. When inspecting with ps or /proc, you must know whether a column displays PID/TGID or LWP/TID.

## 3. Observing the Process Tree

Linux assigns each process a PID (Process ID) and records the parent process's PID in PPID (Parent Process ID). Parent-child relationships form a process tree within the observed PID namespace.

### Step 1: view the process list

~~~bash
ps -eo pid,ppid,pgid,sid,stat,comm --sort=ppid
~~~

Column meanings:

- PID: process ID.
- PPID: parent process ID.
- PGID: process group ID.
- SID: session ID.
- STAT: state and additional flags.
- COMMAND: command name.

### Step 2: display as a tree

~~~bash
ps -eo pid,ppid,stat,comm --forest
pstree -ap
~~~

ps with the forest option indents according to process relationships; pstree renders parent-child relationships as an easy-to-read tree. If pstree is not installed, use ps --forest.

### Step 3: inspect a specific process

The following commands get the PID of the current shell:

~~~bash
echo "Shell PID: $$"
ps -p "$$" -o pid,ppid,pgid,sid,stat,etime,cmd
cat "/proc/$$/status"
~~~

In /proc/PID/status, pay attention to the Name, State, Tgid, Pid, PPid, and Threads fields. The Threads field indicates how many threads the process currently has. /proc is a kernel information interface; its contents and fields may vary across Linux versions.

### Observation exercise

1. Run ps --forest and locate the shell in use.
2. Record the shell's PID and PPID.
3. Use pstree -ap to view ancestor and child processes.
4. Compare the PPID of a child process with the PID of its parent process.
5. Re-run the command after a few seconds and observe short-lived processes appearing and disappearing.

Not every visible process is a direct child of the shell. Many system processes are spawned by service managers or other parent processes. When a parent process exits, orphaned child processes may be adopted by init or a subreaper depending on the system.

## 4. Creating a Controlled Test Process Tree

You can create a shell process as the parent and a sleep process as the child. Run the following snippet in a Bash terminal:

~~~bash
bash -c 'sleep 120 & wait' &
PARENT=$!
echo "Parent PID: $PARENT"
ps -o pid,ppid,pgid,stat,cmd -p "$PARENT" --ppid "$PARENT"
pstree -ap "$PARENT"
~~~

In this snippet:

- `&` runs the Bash command in the background.
- The special variable `$!` holds the PID of the most recently launched background job.
- Bash spawns a sleep process as a child and waits for it with wait.
- pstree displays the parent process and child branch while they are still running.

**Clean up immediately after observing:**

~~~bash
pkill -TERM -P "$PARENT" 2>/dev/null
kill -TERM "$PARENT" 2>/dev/null
wait "$PARENT" 2>/dev/null
~~~

pkill -P targets only direct child processes of the saved PID; kill sends SIGTERM to the parent process; wait reaps the exit status of the background job in the current shell. Verify again with ps -p "$PARENT" and make sure the test processes have terminated. If process creation fails, do not reuse an old PID value.

This example creates only a simple branch. A real application may spawn multiple generations of child processes, and processes may exit in varying orders.

## 5. Observing Threads Within a Process

A multithreaded process has one shared PID/TGID, while each thread has its own TID/LWP. To observe this, you can write a C program that creates multiple pthreads.

Create `threads.c`:

~~~c
#define _GNU_SOURCE
#include <pthread.h>
#include <stdio.h>
#include <stdint.h>
#include <sys/syscall.h>
#include <unistd.h>

static void *worker(void *arg) {
    long id = (long)(intptr_t)arg;
    long tid = syscall(SYS_gettid);
    printf("worker %ld: pid=%ld tid=%ld\n",
           id, (long)getpid(), tid);
    fflush(stdout);
    sleep(30);
    return NULL;
}

int main(void) {
    pthread_t threads[3];

    printf("main: pid=%ld tid=%ld\n",
           (long)getpid(), syscall(SYS_gettid));
    fflush(stdout);

    for (long i = 0; i < 3; ++i) {
        int rc = pthread_create(&threads[i], NULL, worker, (void *)(intptr_t)i);
        if (rc != 0) {
            fprintf(stderr, "pthread_create failed: %d\n", rc);
            return 1;
        }
    }

    for (int i = 0; i < 3; ++i)
        pthread_join(threads[i], NULL);

    return 0;
}
~~~

Compile and run:

~~~bash
gcc -Wall -Wextra -pthread threads.c -o threads
./threads &
PID=$!
sleep 1
~~~

The program creates three worker threads in addition to the main thread. The threads sleep for 30 seconds to allow time for observation; afterward, main waits for each thread with pthread_join and the process exits.

### Viewing TIDs

~~~bash
ps -L -p "$PID" -o pid,lwp,psr,stat,comm
ls "/proc/$PID/task"
~~~

The LWP column in the example shows the TID of each thread on Linux. The `/proc/PID/task` directory contains one subdirectory per TID in the process. These TIDs share the same TGID but have distinct execution states.

You can also observe directly with:

~~~bash
top -H -p "$PID"
~~~

The `-H` option displays individual threads rather than aggregating only by process. Press q to quit top.

When finished observing, terminate the test program:

~~~bash
kill -TERM "$PID"
wait "$PID"
~~~

In this example, SIGTERM's default action is to terminate the process; all threads belonging to the process terminate together. For a process terminated by SIGTERM via the default action, Bash typically reports a wait status of 143 (128 + signal number 15); this is a shell convention. If the program is running in an interactive terminal, Ctrl+C can be used to send SIGINT to the terminal's foreground process group.

## 6. Observing Process and Thread States

Linux displays common states via ps:

| Symbol | State | General meaning |
|---|---|---|
| R | Running/Runnable | Currently running or ready to be scheduled on CPU |
| S | Interruptible sleep | Sleeping, can be woken by an event or signal |
| D | Uninterruptible sleep | Waiting uninterruptibly in kernel state, often I/O-related |
| T | Stopped | Stopped by a signal or control mechanism |
| Z | Zombie | Terminated, but status not yet reaped by parent |
| I | Idle kernel thread | Idle state of certain kernel threads |

A process sleeping for 30 seconds typically appears in state S. State R does not mean the CPU is necessarily executing it at the exact sampling instant; it may be runnable and waiting for the scheduler. State D commonly occurs when a thread waits for I/O or a kernel event that cannot be interrupted normally.

Observe the process:

~~~bash
ps -p "$PID" -o pid,ppid,stat,etime,cmd
~~~

Observe individual threads:

~~~bash
ps -L -p "$PID" -o pid,lwp,stat,psr,comm
~~~

A state is a snapshot at the moment the command runs. A thread can transition through R, S, or other states very rapidly, so a single ps invocation cannot describe its entire execution history.

## 7. What Is a Context Switch?

A **context switch** is the process by which the kernel stops executing one thread and switches the CPU to another thread. So that the old thread can resume later, the kernel saves necessary state such as registers, program counter, stack, and scheduling metadata. When switching to the new thread, the kernel restores that thread's state.

A context switch can occur when:

- The current thread blocks waiting for I/O, a mutex, a semaphore, or an event.
- The thread calls sleep, yield, or waits on another process/thread.
- Its quantum expires or a higher-priority thread needs to run.
- The CPU handles an interrupt and the scheduler subsequently selects another thread to run.

~~~mermaid
sequenceDiagram
    participant CPU as CPU
    participant A as Thread A
    participant K as Kernel / Scheduler
    participant B as Thread B
    CPU->>A: Execute A
    A->>K: A blocks or is preempted
    K->>K: Save context A
    K->>K: Select B and restore context B
    K->>B: Transfer execution control
    CPU->>B: Execute B
~~~

A context switch does not always mean switching to a different process. Switching from one thread to another within the same process is also a context switch. However, switching between two processes may require changing the address space and memory management state, so the cost can differ.

Context switches have overhead: saving/restoring state, executing kernel code, cache and TLB effects, and other impacts on the CPU pipeline. Actual cost depends on the CPU, kernel, switch type, and how warm data remains in the cache.

## 8. Voluntary and Involuntary Context Switches

Linux exposes counters:

- **voluntary context switches:** the thread willingly yields the CPU or blocks waiting for a resource/event.
- **nonvoluntary context switches:** the thread has the CPU taken away by the scheduler, for example due to timeslice expiration or preemption by another thread.

You can inspect the process's counters:

~~~bash
grep -E 'voluntary_ctxt_switches|nonvoluntary_ctxt_switches' "/proc/$PID/status"
~~~

Or inspect per thread:

~~~bash
for f in /proc/"$PID"/task/*/status; do
    echo "$f"
    grep -E 'Name|Pid|Tgid|voluntary_ctxt_switches|nonvoluntary_ctxt_switches' "$f"
done
~~~

A thread waiting on sleep or I/O typically produces voluntary switches when it yields the CPU. A continuously computing thread can be preempted and increment nonvoluntary switches. However, counters are kernel statistics; you should not infer the exact root cause from a single number alone. Combine states, traces, CPU load, and I/O information.

### Measuring counter changes

Read the counters before and after a run interval to observe the delta:

~~~bash
grep -E 'voluntary_ctxt_switches|nonvoluntary_ctxt_switches' "/proc/$PID/status"
sleep 2
grep -E 'voluntary_ctxt_switches|nonvoluntary_ctxt_switches' "/proc/$PID/status"
~~~

Once the process has exited, `/proc/PID` will no longer exist. Therefore, samples must be taken while the PID is still alive.

If sysstat is installed, you can observe periodically:

~~~bash
pidstat -w -p "$PID" 1 5
~~~

pidstat -w reports the number of voluntary and involuntary context switches per sampling interval. The example above takes five samples, one second apart. Depending on the version, column names may be cswch/s and nvcswch/s.

## 9. Signals in Linux and Process Termination

A **signal** is an asynchronous notification mechanism used to request that a process or thread react to an event. Signals can be generated by the terminal, the kernel, another process, or the process itself.

Common signals:

| Signal | Common number on Linux | Default action / meaning |
|---|---:|---|
| SIGINT | 2 | Terminate process |
| SIGTERM | 15 | Terminate process |
| SIGKILL | 9 | Force termination; cannot be caught or ignored |
| SIGSTOP | 19 on many Linux architectures | Stop process; cannot be caught or ignored |
| SIGCONT | 18 on many Linux architectures | Continue a stopped process |
| SIGCHLD | 17 on many Linux architectures | Ignored by default; kernel notifies parent when child state changes |

Signal numbers can differ across Unix-like architectures; use signal names rather than hard-coding numbers in scripts. The default action for some signals is termination, while for others it is stopping, continuing, or ignoring.

### SIGTERM: termination request with cleanup opportunity

SIGTERM is the standard termination request. A process can install a handler to close files, flush data, release resources, or complete an in-progress operation before exiting. If no handler is installed, the default action is termination.

~~~bash
kill -TERM "$PID"
~~~

### SIGKILL: uncatchable termination

SIGKILL terminates a process without giving the program a chance to run handlers or clean up. SIGKILL cannot be caught, blocked, or ignored. It should only be used when a process does not respond to normal termination requests and the exact PID has been verified.

~~~bash
kill -KILL "$PID"
~~~

Do not use SIGKILL as a first resort. Abrupt termination can lose unflushed data, skip cleanup, and leave dependent services in a state requiring recovery.

### SIGINT and Ctrl+C

When pressing Ctrl+C in a terminal, the terminal usually sends SIGINT to the foreground process group. This is the common interactive mechanism to request that a program stop. Applications can catch SIGINT to perform an orderly shutdown.

## 10. Practicing Sending SIGTERM and Observing Termination

Create a Bash process with a trap to record SIGTERM:

~~~bash
bash -c 'trap "echo received SIGTERM; exit 0" TERM; echo "ready pid=$$"; while :; do sleep 1; done' &
PID=$!
echo "PID=$PID"
~~~

Send the termination request:

~~~bash
kill -TERM "$PID"
wait "$PID"
echo "exit status=$?"
~~~

The trap in Bash executes when the shell receives SIGTERM and calls exit. In practice, handlers should be brief and avoid calling operations that are unsafe in the signal context of the language or runtime in use. For C/POSIX programs, adhere to the async-signal-safe list when writing signal handlers.

If the process does not exit immediately, check its PID and state before deciding the next step:

~~~bash
ps -p "$PID" -o pid,ppid,stat,cmd
~~~

Stop sending signals if the PID has disappeared; the operating system may later reuse the PID for a different process.

## 11. Process Termination, wait, and Zombies

When a process terminates, the kernel retains some information such as its exit status so the parent process can retrieve it. On Unix-like systems, the parent uses wait or waitpid to reap the child's status. Once the status is reaped, the kernel can release the remaining process table entry.

If a child process has terminated but the parent has not called wait, it may enter the **zombie** state (STAT Z). A zombie is no longer executing and does not consume CPU like a running process, yet it still occupies an entry in the process table so the parent can read its exit status.

~~~mermaid
stateDiagram-v2
    [*] --> Running
    Running --> Exited: exit or signal
    Exited --> Zombie: parent has not waited
    Zombie --> Reaped: parent calls wait/waitpid
    Reaped --> [*]
~~~

If the parent exits first, the child process becomes an orphan and is adopted by init or a subreaper process. The adopting process becomes the new parent responsible for reaping its exit status when it finishes.

### C code demonstrating fork and waitpid

~~~c
#include <stdio.h>
#include <stdlib.h>
#include <sys/types.h>
#include <sys/wait.h>
#include <unistd.h>

int main(void) {
    pid_t child = fork();

    if (child < 0) {
        perror("fork");
        return 1;
    }

    if (child == 0) {
        printf("child: pid=%ld ppid=%ld\n",
               (long)getpid(), (long)getppid());
        fflush(stdout);
        _exit(7);
    }

    int status = 0;
    if (waitpid(child, &status, 0) < 0) {
        perror("waitpid");
        return 1;
    }

    if (WIFEXITED(status))
        printf("child exit code=%d\n", WEXITSTATUS(status));
    else if (WIFSIGNALED(status))
        printf("child killed by signal=%d\n", WTERMSIG(status));

    return 0;
}
~~~

fork creates a child process. The return value is 0 in the child process and the child's PID in the parent process. waitpid waits for the specific child process and retrieves its status. _exit terminates the child process without re-running C library handlers or flushing buffers as exit does.

## 12. SIGCHLD and Handling Multiple Child Processes

When a child process terminates or changes state, the kernel may send SIGCHLD to the parent process. The parent can handle this signal and call waitpid to reap one or more terminated children.

An important note: standard signals such as SIGCHLD can be coalesced; do not assume each terminating child corresponds to exactly one invocation of the handler. Inside the handler or event loop, programs commonly call waitpid with WNOHANG repeatedly until no more children have status to reap.

If the parent does not reap child statuses, zombies can persist. A server program that spawns many child processes and forgets to wait can accumulate zombies and exhaust process table resources.

On Linux/POSIX, if the parent explicitly sets the disposition of SIGCHLD to SIG_IGN or uses the SA_NOCLDWAIT flag, the system may automatically reap child statuses without retaining zombies in the usual way. This differs from SIGCHLD's default disposition of ignoring the signal: distinguish ignoring the notification from requesting automatic reaping of child processes.

## 13. Process-Directed and Thread-Directed Signals

In a multithreaded process, a signal can be sent to the whole process or to a specific thread:

- **Process-directed signal:** sent to the process, such as kill with the process's PID. The kernel selects an eligible thread to receive the signal based on signal masks and thread state.
- **Thread-directed signal:** targeted at a specific thread, for example via pthread_kill or the tgkill mechanism on Linux.
- **Synchronous signal:** typically generated by the thread itself executing a faulting operation, such as an invalid memory access; the signal is bound to the faulting thread.

Signal masks are maintained per thread. Therefore, in a multithreaded application, explicitly design which thread receives and handles signals. A common pattern is to block signals in worker threads and have one dedicated coordinator thread receive signals and issue controlled shutdown commands.

When sending SIGTERM to the PID of a multithreaded process, the default action terminates the entire process and all of its threads. Do not confuse sending a process-directed signal with terminating only a single worker thread.

## 14. Integrated Practice: Create, Observe, and Clean Up

Perform the lab steps in the order below. At each step, record PIDs/TIDs and states for comparison.

### Part A — Process tree

~~~bash
echo "shell=$$"
ps -eo pid,ppid,stat,comm --forest
pstree -ap "$$"
~~~

Record one child process of the shell and verify its PPID.

### Part B — Threads

Compile the pthread program from section 5, run it in the background, and capture its PID:

~~~bash
./threads &
PID=$!
sleep 1
ps -L -p "$PID" -o pid,lwp,stat,psr,comm
cat "/proc/$PID/status"
~~~

Count the subdirectories in `/proc/PID/task` and cross-check with the thread count in the Threads field. The sample program has one main thread and three workers, so while all are alive four TIDs are typically observed.

### Part C — Context switches

~~~bash
grep -E 'voluntary_ctxt_switches|nonvoluntary_ctxt_switches' "/proc/$PID/status"
pidstat -w -p "$PID" 1 5
~~~

Observe five sampling intervals. Since the sample program's threads sleep, voluntary context switches can be seen when they wait. If pidstat is unavailable, reading the counters in /proc is sufficient for basic observation.

### Part D — Termination signal

~~~bash
kill -TERM "$PID"
wait "$PID"
echo "exit status=$?"
~~~

Confirm that the process has disappeared:

~~~bash
ps -p "$PID" -o pid,ppid,stat,cmd
~~~

Once terminated, ps no longer displays the process. If the program already exited on its own after 30 seconds, that outcome is also valid. Do not use a stale PID to send additional signals.

## 15. Observation Table and Analysis Questions

Record actual results in the following table:

| Item | Result to record |
|---|---|
| Practice shell PID | Value from `$$` |
| Test process PID and PPID | Observed via ps |
| Number of TIDs in the pthread program | Count of `/proc/PID/task` |
| State of threads while sleeping | Observed STAT column |
| Voluntary context switches | Counter before and after |
| Nonvoluntary context switches | Counter before and after |
| Signal sent to terminate | SIGTERM |
| Status after wait | Exit status or termination state |

Answer the questions:

1. Why does a process have one PID yet multiple TIDs?
2. Which relationship does PPID indicate? What happens to a child process when its parent exits?
3. Why can a sleeping thread increase voluntary context switches?
4. A continuously computing thread preempted by the scheduler increases which counter?
5. Why can the TLB and caches be affected when switching between two different processes?
6. How does SIGTERM differ from SIGKILL in handling and cleanup capability?
7. Why does a zombie process no longer run yet still appear in ps?
8. Why must wait or waitpid be called after a child process exits?

## 16. Interpreting Results and Measurement Limits

A single run of ps is only a state snapshot. To understand how a process behaves over time, repeated sampling or tracing is needed. Context-switch counters accumulate from process/thread creation or from a kernel-managed baseline; to compare, take two samples and compute the delta.

Do not conclude that many context switches are always bad. An I/O-bound server may context switch frequently because threads actively wait on devices while the CPU is efficiently utilized to run other work. A compute-bound workload has fewer context switches yet may saturate the CPU continuously. Consider latency, throughput, CPU utilization, queueing, and workload type.

Switching between two threads of the same process can retain part of the address space and cached data. Switching between two processes may change the address space, impacting the TLB and caches, though exact costs depend on architecture and mechanisms such as PCID/ASID. There is no single fixed cost coefficient for every context switch.

Nor are signals an arbitrary data transfer mechanism. Signals are suitable for small event notifications and lifecycle control; inter-process data communication typically uses pipes, sockets, shared memory, or message queues.

## 17. Common Pitfalls During Practice

1. **Confusing PID with TID:** use PID to identify a process, and TID/LWP to distinguish threads on Linux.
2. **Assuming PPID always stays the same:** orphaned processes can be adopted when their parent exits.
3. **Treating R as definitely running on a CPU:** R can mean runnable and waiting to be scheduled.
4. **Thinking context switches only occur between processes:** switching between threads can also require a context switch.
5. **Equating voluntary switches with I/O wait:** a thread may voluntarily yield the CPU for many other kinds of events.
6. **Assuming SIGTERM always terminates immediately:** a program can catch the signal and delay or refuse termination.
7. **Using SIGKILL too early:** removes the opportunity to clean up resources.
8. **Forgetting to wait:** leaves behind zombies when child processes exit without the parent reaping their status.
9. **Reusing an old PID:** a PID may be reused by the operating system after the process terminates.
10. **Looking at only one sample:** states and counters change over time; observe repeatedly.

## 18. Summary

The process tree describes parent-child relationships via PID and PPID. A process can contain multiple threads; on Linux, threads share a TGID but have distinct TIDs. The scheduler performs context switches to switch the CPU among threads, saving and restoring state. Voluntary switches are typically associated with threads waiting or yielding the CPU; nonvoluntary switches are typically associated with preemption.

SIGTERM is a termination request that can be handled for cleanup; SIGKILL forces termination and cannot be caught. When a child process terminates, the parent needs wait/waitpid to reap its status; if not yet reaped, the child can enter the zombie state. Combining ps, pstree, /proc, pidstat, and signal observation connects process structure, CPU scheduling, and process lifecycles in a real operating system.
