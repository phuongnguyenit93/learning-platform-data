# Parent Processes, Child Processes, Exit Codes, and Status Reaping

In the **Computer Science System Foundations** module, a process is an execution unit managed by the operating system. When one process creates another process, the operating system establishes a **parent–child** relationship. This relationship allows programs to organize work, launch external commands, and collect results from child processes.

When a child process terminates, the kernel retains a portion of its termination information so the parent process can collect the exit code and status. If the parent has not yet collected this status, the terminated child process can exist as a **zombie**. If the parent terminates before the child, the still-running child process becomes an **orphan** and is assigned to an adopting process. Understanding this lifecycle helps prevent process leaks, handle errors properly, and design reliable process-spawning programs.

## Learning Objectives

After this lesson, learners can:

- Explain the parent–child relationship and how the operating system represents the process tree.
- Describe the behavior of `fork()` and its return values in the parent and child.
- Distinguish `fork()` from `exec()` and explain how they are commonly combined.
- Explain how a process terminates via `exit()`, `_exit()`, or a signal.
- Distinguish a program's exit code from the wait status returned by `wait()`.
- Use `wait()`, `waitpid()`, and the `WIF*` macros to collect child process results.
- Distinguish zombies from orphans and describe how the kernel reclaims status.
- Explain the role of PID 1 and subreaper processes in adopting orphaned processes.
- Identify race conditions and common bugs when managing multiple child processes.

## 1. Parent–Child Relationships in Operating Systems

A process can create a new process to split work, run another program, or perform an independent task. The process that creates a new process is called the **parent process**; the newly created process is the **child process**.

On Unix-like systems, each process typically has:

- **PID (Process ID):** process identifier within the system or PID namespace scope.
- **PPID (Parent Process ID):** PID of the current parent process.
- Execution state, address space, scheduling information, and allocated resources.
- Relationships with its parent process and child processes.

Processes can form a tree:

```mermaid
flowchart TD
    INIT[PID 1 / init] --> A[Process A]
    INIT --> B[Process B]
    A --> A1[Process A1]
    A --> A2[Process A2]
    A1 --> A11[Process A1.1]
```

The diagram illustrates process creation relationships. The tree can change as processes spawn more children, terminate, or get adopted by another process.

### Parent and Child Have Independent Lifecycles

After creating a child, the parent and child are two separate processes scheduled independently by the scheduler. They can run interleaved or on different CPU cores. The operating system does not guarantee that the parent always runs before the child or vice versa.

The parent can:

- Continue its own work while the child runs.
- Wait for the child to finish using `wait()` or `waitpid()`.
- Monitor termination events via the `SIGCHLD` signal and then collect status.
- Terminate before the child; in that case, the child can be adopted.

The child can terminate before or after the parent. This timing determines when waiting is necessary and when zombies or orphans appear.

## 2. Creating a Child Process with `fork()`

On Unix-like systems, `fork()` creates a new process by duplicating the calling process's context. After `fork()` succeeds, both parent and child continue executing from the point immediately after the `fork()` call, but receive different return values.

```c
pid_t pid = fork();

if (pid < 0) {
    // fork failed
} else if (pid == 0) {
    // running in child process
} else {
    // running in parent process; pid is child's PID
}
```

Return values:

| Value | Meaning |
|---|---|
| `-1` | Process creation failed; no new child process was created by that call |
| `0` | Branch running in the child process |
| Positive integer | Branch running in the parent process; value is the child process's PID |

### Which Copy of State Do Parent and Child Receive?

Immediately after `fork()`, the child process has an initial address space matching the parent process at the time of creation. However, the two processes have separate logical address spaces: modifying a private variable in the child does not automatically change the corresponding variable in the parent.

Operating systems commonly use **copy-on-write (COW)** to avoid immediately copying all memory pages. Parent and child can initially reference the same physical pages marked read-only; when either side writes to a page, the kernel creates a private copy for that side. COW makes `fork()` more efficient for processes with large address spaces, though process creation still requires kernel resources and can fail if the system runs low on resources or hits limits.

Open file descriptors are typically inherited by the child. At the POSIX level, corresponding descriptors usually reference the same **open file description**, and thus can share the file offset and certain open-object status flags. Closing a descriptor in one process does not automatically close the corresponding descriptor in the other process.

### Execution Order Is Not Guaranteed

After `fork()`, the scheduler decides which process runs first. For example:

```c
#include <stdio.h>
#include <unistd.h>

int main(void) {
    pid_t pid = fork();
    if (pid == 0) {
        printf("child\n");
    } else if (pid > 0) {
        printf("parent\n");
    }
    return 0;
}
```

You cannot rely on the order `parent` then `child` or vice versa. If a program requires an order, it must use a synchronization mechanism such as `waitpid()`, a pipe, a socket, a semaphore, or another IPC protocol.

When using buffered stdio, note that buffers reside in process memory and are duplicated along with user-space state during `fork()`. If unflushed data exists in a buffer before `fork()`, both parent and child may flush their copy of that data, leading to duplicated output. A program using stdio can call `fflush(NULL)` before `fork()` when needed to prevent this situation.

## 3. `exec()` Replaces the Running Program

`fork()` creates a new process; the `exec()` family of functions loads a different program into the current process. Functions such as `execl()`, `execv()`, `execlp()`, and `execvp()` are variants of the exec interface.

When `exec()` succeeds:

- The current process's program code, data, heap, and stack are replaced with the new program image.
- The process retains its PID; `exec()` does not create a new process.
- The process's parent–child relationship does not change.
- File descriptors generally remain open, except those marked close-on-exec (`FD_CLOEXEC`).
- `exec()` does not return to the call site on success; it only returns when an error occurs.

The common pattern is for the parent to call `fork()`, the child to call `exec()` to run the new program, and the parent to call `waitpid()` to collect the result:

```mermaid
sequenceDiagram
    participant P as Parent process
    participant K as Kernel
    participant C as Child process
    P->>K: fork()
    K-->>P: returns child PID
    K-->>C: creates child, returns 0
    C->>K: exec(program)
    K-->>C: replaces program image, keeps PID
    C->>K: exit(status)
    K-->>P: SIGCHLD / pending status
    P->>K: waitpid(child_pid, ...)
    K-->>P: child PID and termination status
```

`fork()` and `exec()` solve two different problems: creating a new process and replacing a program image. Combining them lets a shell create child processes to run commands while keeping the shell process alive.

## 4. Example: Creating a Child to Run Another Program

The following example creates a child process to run `ls -l`; the parent process waits and inspects the result:

```c
#include <errno.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/types.h>
#include <sys/wait.h>
#include <unistd.h>

int main(void) {
    pid_t pid = fork();

    if (pid < 0) {
        perror("fork");
        return 1;
    }

    if (pid == 0) {
        char *const args[] = {"ls", "-l", NULL};
        execvp(args[0], args);
        _exit(127); // only runs if execvp fails
    }

    int status;
    pid_t result;
    do {
        result = waitpid(pid, &status, 0);
    } while (result < 0 && errno == EINTR);

    if (result < 0) {
        perror("waitpid");
        return 1;
    }

    if (WIFEXITED(status)) {
        printf("child exit code = %d\n", WEXITSTATUS(status));
    } else if (WIFSIGNALED(status)) {
        printf("child terminated by signal = %d\n", WTERMSIG(status));
    }

    return 0;
}
```

If `execvp()` succeeds, the child process becomes the `ls` program and never reaches `_exit(127)`. If `execvp()` fails, `_exit(127)` terminates the child process with a conventional code often used to report program launch failure. The parent process collects the status via `waitpid()`.

In a multithreaded program, after `fork()` only the calling thread exists in the child process. Before `exec()` succeeds, the child should call only async-signal-safe functions per POSIX rules; library locks may be in an inconsistent state because other threads vanished. The example above illustrates the simple model and uses `_exit()` to terminate quickly if `exec` fails.

## 5. Process Termination and Exit Codes

A process can terminate in several ways:

- `main()` returns.
- The program calls `exit(status)`.
- The program calls `_exit(status)` or `_Exit(status)`.
- The process is terminated by a signal such as `SIGTERM` or `SIGKILL`.
- The kernel terminates the process due to a system condition such as the OOM killer.

When a process terminates, the kernel frees most resources belonging to the process, such as its address space, many runtime structures, and its file descriptors. However, the kernel retains a minimal termination record containing the PID, exit code/status, and necessary accounting information so the parent can collect it.

### `exit()` and `_exit()` Differ

| Function | Primary behavior |
|---|---|
| `exit(status)` | Runs functions registered with `atexit()`, flushes and closes stdio streams per library rules, then requests the system to terminate the process |
| `_exit(status)` | Terminates the process immediately at the system level; does not run `atexit()` handlers and does not flush the process's stdio buffers |

After `fork()`, a child process normally uses `_exit()` if it cannot `exec()`. Calling `exit()` in the child branch may re-flush stdio buffers inherited from the parent or run unwanted library handlers.

### Exit Codes

An **exit status/code** is the numeric result provided by a process upon normal termination. Common conventions:

- `0`: success.
- Non-zero: an error or a special result defined by the program.

On Unix/POSIX, the normal exit code portion provided by `wait()`/`waitpid()` through `WEXITSTATUS` is the low 8 bits. Therefore, you should not rely on passing an arbitrary integer intact through the exit code. Nor is the exit code the entire wait status: a process may terminate due to a signal rather than calling `exit()`.

In a shell, the variable `$?` typically holds the exit code of the most recent command. Many shells use the convention `128 + signal_number` to represent a command terminated by a signal, though this is a shell convention rather than a normal exit code returned by the program.

## 6. `wait()` and `waitpid()`: Collecting Child Status

After a child process terminates, the parent process must **reap** (collect its status) so the kernel can delete the termination record and free the PID for future reuse. Common APIs are `wait()` and `waitpid()`.

### `wait()`

`wait(&status)` waits for any child process to terminate and returns the PID of the reaped child process. If the parent has multiple children, `wait()` reaps one of the children whose termination status is ready; the parent does not choose a specific PID. To also receive stopped or continued status notifications, use `waitpid()` with the corresponding options.

### `waitpid()`

`waitpid(pid, &status, options)` lets you select which child process to wait for and how to wait:

- `pid > 0`: wait for the child process with a specific PID.
- `pid == -1`: wait for any child process.
- `pid == 0`: wait for any child process in the calling process's process group.
- `pid < -1`: wait for any child process in the process group whose ID equals the absolute value of `pid`.
- `options = 0`: normally blocks until a matching status is available.
- `WNOHANG`: return immediately if no matching child has terminated yet; a return value of `0` indicates no new status is available.
- `WUNTRACED`: allow reporting when a child process is stopped by a signal and the stopped status has not yet been reported.
- `WCONTINUED`: allow reporting when a stopped child process resumes running, if supported by the system.

`waitpid()` can be interrupted by a signal and return `-1` with `errno == EINTR`; the program may need to retry. If no matching child process remains, it can return `-1` with `errno == ECHILD`.

### Decoding the Returned Status

The `status` parameter is an encoded status value, not the exit code directly. Use the macros in `<sys/wait.h>` to inspect it:

| Macro | Meaning |
|---|---|
| `WIFEXITED(status)` | Child terminated normally via `exit()` or returning from `main()` |
| `WEXITSTATUS(status)` | Exit code; use only when `WIFEXITED(status)` is true |
| `WIFSIGNALED(status)` | Child was terminated by a signal |
| `WTERMSIG(status)` | Terminating signal number; use only when `WIFSIGNALED(status)` is true |
| `WIFSTOPPED(status)` | Child is currently stopped by a signal and the stopped status is reported |
| `WSTOPSIG(status)` | Signal that stopped the child; use only when `WIFSTOPPED(status)` is true |
| `WIFCONTINUED(status)` | Child has resumed running after being stopped, if wait options support this status |

Do not call `WEXITSTATUS()` before checking `WIFEXITED()`. If the child was killed by `SIGKILL`, there is no normal exit code to interpret; you must check `WIFSIGNALED()` and `WTERMSIG()`.

## 7. Example: Retrieving the Exit Code from a Child Process

The following program creates a child, the child exits with code `42`, and the parent uses `waitpid()` to read that code:

```c
#include <stdio.h>
#include <stdlib.h>
#include <sys/types.h>
#include <sys/wait.h>
#include <unistd.h>

int main(void) {
    pid_t pid = fork();
    if (pid < 0) {
        perror("fork");
        return 1;
    }

    if (pid == 0) {
        _exit(42);
    }

    int status;
    if (waitpid(pid, &status, 0) < 0) {
        perror("waitpid");
        return 1;
    }

    if (WIFEXITED(status)) {
        printf("child exited with %d\n", WEXITSTATUS(status));
    } else if (WIFSIGNALED(status)) {
        printf("child killed by signal %d\n", WTERMSIG(status));
    }

    return 0;
}
```

Expected output:

```text
child exited with 42
```

The code `42` is not directly read by the parent from the child's memory. The kernel retains the termination status and delivers it through the wait API.

## 8. Zombie: Child Terminated but Not Yet Reaped

A **zombie process** is a process that has terminated, yet its termination status has not been collected by its parent process via `wait()`/`waitpid()` or an equivalent mechanism.

When a child process terminates:

1. The kernel frees most of the child's execution resources.
2. The kernel retains the PID, termination status, and certain accounting information.
3. The process is marked as a zombie and may appear with state `Z` in tools like `ps`.
4. When the parent calls `wait()`/`waitpid()` and collects the status, the kernel deletes the zombie record.

A zombie no longer runs, consumes no CPU like an active process, and does not retain its full address space as before. However, each zombie still occupies an entry in the process table and its PID cannot yet be reused. If a program creates very many children and fails to reap them, zombies can accumulate and exhaust process management resources.

### Why Does the Kernel Not Automatically Delete Zombies Immediately?

The parent needs to know whether the child succeeded or failed, and may need the exit code to decide the next step. If the kernel deleted all information as soon as the child terminated, the parent would lose the chance to collect the result. Thus, minimal status is kept until the parent performs a wait.

### How to Observe Zombies

```bash
ps -eo pid,ppid,stat,cmd | awk '$3 ~ /^Z/ {print}'
```

A `STAT` field starting with `Z` usually indicates a process in the zombie state. You can inspect the parent PID (`PPID`) to locate the process that needs fixing. Sending a signal to a zombie does not revive it or make it disappear on its own; the zombie has already terminated. You must have the parent collect its status or have the parent relationship resolved.

## 9. Orphan: Child Still Running After Parent Terminates

An **orphan process** is a process that is still running after its parent process has terminated. Unlike a zombie, an orphan is still executing and can continue processing work.

On Unix-like systems, when a parent terminates, the kernel transfers surviving child processes to an adopting process. Typically this is the system `init` process or an appropriate process within the PID namespace. The adopting process becomes responsible for collecting the status of its adopted children when they terminate.

```mermaid
flowchart TD
    P[Parent A] --> C[Child B running]
    P --> D[Child C terminated]
    P -.->|Parent A terminates| X[Old parent relationship removed]
    X --> R[PID 1 or subreaper adopts B]
    X --> R2[Adopting process reaps C's status if still zombie]
```

A running child process is not terminated simply because its parent terminates. It is assigned a new parent so the system still has an entity to manage status reaping when the child terminates.

### Zombies and Orphans Differ

| Characteristic | Zombie | Orphan |
|---|---|---|
| Is the process still executing? | No | Yes |
| Does the original parent still exist? | Usually yes, but hasn't waited; parent may have exited and the zombie was adopted | Terminated |
| Execution resources | Mostly freed | Still holds resources needed for execution |
| What needs to happen? | Parent or adopting process must collect status | Continues running; adopting process will reap it when it terminates |

A process can become an orphan when its parent exits, and later become a zombie under its adopting process if it terminates without being reaped. The two terms describe two different aspects of the lifecycle.

## 10. Role of PID 1 and Subreapers

On traditional Unix systems, the `init` process is the first user-space process and has PID 1. It is the root of the process tree and has the role of adopting orphaned processes as well as reaping the status of child processes it manages.

On Linux, each PID namespace has its own PID 1. Inside a container, the process visible as PID 1 inside the namespace may not be PID 1 on the host. The PID 1 process in the namespace must handle signals and reap orphaned child processes within that namespace.

Some process supervisors or container runtimes use the **child subreaper** mechanism on Linux. A process marked as a subreaper can adopt orphaned descendants instead of letting them go straight to the namespace's PID 1. This mechanism is useful when a supervising process wants to reap an entire tree of descendant processes.

Practical example: a container runs an application launcher shell, the shell spawns a worker, and then the shell exits before the worker. If the container lacks a proper init/subreaper, the worker may be adopted by PID 1 in the namespace. PID 1 must reap the worker after it terminates; otherwise, zombies can accumulate inside the container.

## 11. Avoiding Zombies by Reaping Child Processes Properly

The simplest way is for the parent to call `wait()` or `waitpid()` for each child. If the parent has a single child and wants to wait for it to complete, it can use:

```c
int status;
if (waitpid(child_pid, &status, 0) < 0) {
    // handle error
}
```

If the parent manages multiple children, it can loop with `waitpid(-1, &status, WNOHANG)` to reap all terminated children without blocking:

```c
#include <errno.h>
#include <sys/types.h>
#include <sys/wait.h>

void reap_finished_children(void) {
    int status;
    pid_t pid;

    for (;;) {
        pid = waitpid(-1, &status, WNOHANG);
        if (pid > 0) {
            // Reaped one child process; handle status here.
            continue;
        }
        if (pid == 0) {
            // Children exist, but none have terminated yet.
            break;
        }
        if (pid < 0 && errno == EINTR) {
            continue;
        }
        if (pid < 0 && errno == ECHILD) {
            // No more reapable child processes.
            break;
        }
        // Other error that must be logged and handled.
        break;
    }
}
```

The loop continues when `waitpid()` returns a positive PID because multiple children may have terminated. Do not assume each delivery of `SIGCHLD` corresponds to exactly one child: signals can coalesce, so the handler or event loop should reap in a loop until no more statuses are ready.

Some programs can explicitly configure `SIGCHLD` with `SIG_IGN` or `SA_NOCLDWAIT` so the system automatically reclaims termination status per platform rules. This approach can prevent the parent from reading exit codes via `wait()` normally. Use it only when the program does not need child results and understands the OS behavior.

## 12. Handling the `SIGCHLD` Signal

When a child process terminates or changes state, the kernel can send `SIGCHLD` to the parent. This signal notifies the parent that a child-related event occurred; it does not carry the full exit code to replace `wait()`.

A common design pattern:

1. Register a handler or integrate `SIGCHLD` events into an event loop.
2. When the signal arrives, mark that child status needs checking.
3. Repeatedly call `waitpid(-1, &status, WNOHANG)` to reap all terminated children.
4. Inspect the status and update application state.

Signal handlers must obey async-signal-safe rules. Do not call arbitrary library functions, allocate memory, or perform complex logging inside a handler. A safer pattern is for the handler to only set a `sig_atomic_t` flag or write one byte to a self-pipe/appropriate event mechanism; the main loop performs `waitpid()` and processes the results.

## 13. Race Conditions When Parent and Child Terminate

Because parent and child run asynchronously, several scenarios must be handled explicitly:

### Child Terminates Before Parent Calls `waitpid()`

The child terminates and becomes a zombie. When the parent calls `waitpid()`, the kernel returns the saved status and reaps the zombie. This causes no issue as long as the parent remains alive and eventually waits.

### Parent Calls `waitpid()` While Child Is Still Running

With `options` equal to `0`, the parent blocks until the child has a matching status. When the child terminates, the kernel wakes the parent and returns the status.

### Parent Terminates Before Child

The still-running child becomes an orphan and is adopted. The old parent can no longer wait for the child after terminating; the adopting process becomes responsible for reaping the child's status when it terminates.

### Parent Receives `SIGCHLD` While Waiting

A blocking wait system call can be interrupted and return `EINTR`, depending on signal flags and the API. The program must check the error and retry when appropriate rather than treating every `-1` as an unrecoverable error.

### Multiple Child Processes Terminate Close Together

A single `SIGCHLD` signal can represent multiple events that occurred. The parent must loop `waitpid(-1, ..., WNOHANG)` until no more children are ready to be reaped.

## 14. Common Mistakes in Process Management

**Not checking the return value of `fork()`.** If `fork()` fails, the returned PID is `-1` and no child exists. Continuing under the assumption that a child exists breaks logic.

**Assuming the parent always runs before the child.** The scheduler determines execution order. If ordering is required, use `wait` or IPC.

**Calling `exit()` in the child branch after `fork()` without `exec()`.** Stdio buffers and library handlers can execute twice. In error branches after `fork`, `_exit()` is normally more appropriate.

**Calling `WEXITSTATUS()` without checking `WIFEXITED()`.** The child may have been terminated by a signal; in that case, `WIFSIGNALED()` and `WTERMSIG()` must be used.

**Waiting on the wrong child process.** `wait()` reaps any child; if you need the result of a specific child, use `waitpid(child_pid, ...)`.

**Not handling `EINTR`.** A wait call can be interrupted by a signal. Retry or handle according to application policy.

**Calling `wait` only once when there are multiple children.** A single wait call collects only one status. Loop to handle other terminated children.

**Confusing zombies with orphans.** A zombie has terminated and is waiting to be reaped; an orphan is still running without its original parent.

**Thinking sending a signal to a zombie deletes it.** A zombie is no longer executing; the parent or adopting process must call `wait`.

**Leaving PID 1 in a container without child reaping.** A simple init process inside a container still needs to handle signals and reap orphaned child processes.

## 15. Design Process for Programs That Create Child Processes

When a program needs to create child processes to run tasks, clearly define:

1. **Who owns the child's lifecycle?** Which process is responsible for waiting and collecting results?
2. **What does the child do after `fork`?** Continue running current code or call `exec()` to replace the program?
3. **Which resources are inherited?** Which file descriptors should be kept, closed, or marked close-on-exec?
4. **What do exit codes mean?** Are success/failure code conventions and parent interpretation clearly defined?
5. **How will waiting work?** Blocking `waitpid()` or non-blocking/event-driven with `WNOHANG`?
6. **Are there multiple children?** If so, track PIDs and collect all statuses.
7. **Can the parent exit before the child?** If so, ensure an appropriate adopting process or subreaper exists.
8. **Are there signals or timeouts?** Specify how `SIGCHLD`, `EINTR`, timeouts, and child cancellation are handled.
9. **Are all error branches handled?** Check `fork()`, `exec()`, and `waitpid()`.

A well-designed process-spawning program ensures every child has a clear lifecycle policy: awaited, managed asynchronously, or adopted by a process responsible for reaping.

## Key Takeaways

A parent process creates a child process, commonly with `fork()` on Unix-like systems. Parent and child run independently; execution order is not guaranteed. `exec()` replaces the current process's program image while keeping the PID, making `fork()` combined with `exec()` the standard pattern for running subcommands. When a child terminates, the kernel retains its PID and minimal status until collected by the parent via `wait()` or `waitpid()`. Normal exit codes are read via `WEXITSTATUS()` after verifying `WIFEXITED()`; if the child was killed by a signal, use `WIFSIGNALED()` and `WTERMSIG()`. A child that has terminated but not been reaped is a zombie; a child still running after its parent exits is an orphan and is managed by an adopting process. Properly handling `SIGCHLD`, `EINTR`, multiple children, and PID 1 in containers prevents zombies and leaks of process-management resources.
