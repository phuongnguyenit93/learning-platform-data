# Process Creation: fork, exec, and Creation Models Across Operating Systems

A running program may need to start another program to perform a separate task: a shell running a command typed by the user, a server invoking an image conversion tool, a compiler launching a linker, or a parent service creating workers to handle requests. Operating systems provide mechanisms to create processes, set initial state, load program code, and manage the lifecycle of the new process.

On Unix-like operating systems, the classic model separates two operations: **`fork()` creates a child process from the current process**, while **`exec()` replaces the running program image with another program**. On Windows, applications typically use **`CreateProcess()`** to create a new process and load an executable image within the same API flow. Both models achieve similar goals, yet differ in how they inherit memory, handle handles/descriptors, pass arguments, and manage processes.

Understanding these mechanisms helps explain how shells execute commands, how servers spawn workers, how programs pass data to child processes, why `wait()`/`waitpid()` are needed, and issues such as zombies, handle leaks, `fork` in multithreaded programs, or excessive process creation.

## 1. Program, Process Image, and Process

A **program** is a collection of code and data stored on a storage device, such as an executable file. A **process** is an entity currently running a program, with its own address space, CPU state, resources, and threads of execution.

A single executable file can be run multiple times to create multiple processes. Those processes can use the same program code on disk while maintaining independent memory states and execution threads.

A process typically has:

- A virtual address space, comprising code, data, heap, stack, and mapped regions.
- Register and program counter state saved when the process is not running.
- One or more execution threads.
- Identifiers such as PID and parent–child relationship information.
- Resources such as file descriptors or handles, sockets, mapped memory regions, and timers.
- Security information such as user identity, access permissions, and tokens.

**Process image** is a general term for the code, data, and memory structures loaded for a process to execute. When a process successfully calls `exec()` on a Unix-like system, the old process image is replaced by the new image while the process identifier is preserved.

### PID and Parent–Child Relationships

Every existing process has a process identifier (PID) within the scope of the operating system or corresponding namespace. The process that creates another process is called the **parent process**; the newly created process is the **child process**.

Parent–child relationships help the operating system and applications manage lifecycles, collect termination status, and organize the process tree. On Unix-like systems, a process can query its own PID with `getpid()` and its parent's PID with `getppid()`.

### Creating a Process Is Not the Same as Creating a Thread

A process normally has a private address space, whereas threads within the same process share most of the process's address space and resources. Creating a new process usually carries higher overhead and isolation than creating a thread, though processes provide clearer memory and resource protection boundaries.

| Characteristic | Process | Thread within the same process |
|---|---|---|
| Address space | Usually separate. | Shares the process's address space. |
| Heap and global data | Private per process. | Shared among threads. |
| Stack | Each thread has its own stack within the process space. | Each thread has its own stack. |
| Memory fault isolation | Faults are generally better contained within the process. | Faults can affect the entire process. |
| Communication | IPC, pipes, sockets, shared memory, message queues. | Shared variables and synchronization mechanisms. |
| Creation | Via OS process creation APIs. | Via thread APIs and the scheduler. |

## 2. Process Creation Model on Unix-like Systems

In the traditional Unix model, the parent process calls `fork()` to create a child. Then the child process typically calls an `exec()` variant to load the program to run. The parent process may continue other work or wait for the child to finish using `wait()`/`waitpid()`.

~~~mermaid
flowchart TD
    A["Parent process running"] --> B["fork()"]
    B --> C["Parent process continues"]
    B --> D["Child process created"]
    D --> E["Set up environment / file descriptors"]
    E --> F["exec(): load new program image"]
    F --> G["New program runs in child process"]
    G --> H["Child process terminates"]
    C --> I["wait() / waitpid()"]
    H --> I
    I --> J["Parent collects termination status"]
~~~

A key point to remember is that `fork()` and `exec()` are two separate operations. `fork()` creates a new process based on the calling process. `exec()` does not create an additional process; it replaces the running program inside the current process.

### How Does `fork()` Work?

When `fork()` is called, the operating system creates a child process whose initial state is nearly a logical copy of the parent process. Once the call succeeds, both parent and child resume execution from the point immediately following the `fork()` call.

The return value allows the two branches to distinguish themselves:

- In the parent process, `fork()` returns the PID of the child process.
- In the child process, `fork()` returns `0`.
- If child creation fails, the parent receives `-1` and `errno` indicates the cause.

Example:

~~~c
#include <stdio.h>
#include <sys/types.h>
#include <unistd.h>

int main(void) {
    pid_t pid = fork();

    if (pid < 0) {
        perror("fork");
        return 1;
    }

    if (pid == 0) {
        printf("Child: pid=%ld, ppid=%ld\n",
               (long)getpid(), (long)getppid());
    } else {
        printf("Parent: pid=%ld, child=%ld\n",
               (long)getpid(), (long)pid);
    }

    return 0;
}
~~~

The order of the two output lines is not guaranteed. After `fork()`, the parent and child may be scheduled in different orders by the scheduler. If a specific order is required, the program must use synchronization or inter-process communication.

### Two Execution Flows After `fork()`

After creating the child, the parent and child have independent execution flows. If both reach the end of `main`, both terminate their respective processes. If the child calls `exec()` successfully, the execution flow in the child switches to the new program; old code after the `exec()` call is not executed.

The fact that both parent and child continue after `fork()` explains a common bug: if a program does not branch on the return value, subsequent code can end up running twice.

## 3. Copy-on-Write: Why `fork()` Does Not Copy All of RAM Immediately

Conceptually, the child process starts with memory contents identical to the parent process. If the operating system copied all RAM pages as soon as `fork()` was called, the operation could be very expensive, especially when the process has a large address space and the child will soon call `exec()`.

Modern Unix-like operating systems typically use **copy-on-write (COW)**:

1. Parent and child initially map to the same physical pages containing identical contents.
2. Mappings are configured so that writes trigger special handling when either process attempts to modify a shared page.
3. When the parent or child writes to a COW page, the operating system allocates a private physical page and copies the necessary contents.
4. The writing process continues on its private copy; the other process still sees its original contents.

~~~mermaid
flowchart TD
    A["After fork: parent and child share mapping to page P"] --> B{"Does either process write to P?"}
    B -->|No| C["Continue sharing page P"]
    B -->|Yes| D["COW page fault"]
    D --> E["Allocate page P' and copy contents"]
    E --> F["Writing process uses P'"]
    E --> G["Other process continues using P"]
~~~

Copy-on-write reduces overhead if the child only reads data or quickly calls `exec()`. However, `fork()` still incurs the cost of creating memory management structures, copying page tables or metadata, setting up process state, and handling inherited resources. COW should not be misunderstood as making process creation completely free.

### Memory Example After `fork()`

~~~c
#include <stdio.h>
#include <sys/types.h>
#include <sys/wait.h>
#include <unistd.h>

int main(void) {
    int value = 10;
    pid_t pid = fork();

    if (pid < 0) {
        perror("fork");
        return 1;
    }

    if (pid == 0) {
        value = 99;
        printf("Child value = %d\n", value);
        fflush(stdout);
        _exit(0);
    }

    waitpid(pid, NULL, 0);
    printf("Parent value = %d\n", value);
    return 0;
}
~~~

The child outputs `99`, while the parent still sees `10`. The two processes have private memory state after the modification. In the example, `waitpid()` makes the parent wait for the child before printing; waiting is not what isolates memory.

## 4. What the Child Process Inherits After `fork()`

The child inherits many attributes from the parent so it can continue work or prepare the environment for a new program. However, not every attribute is copied verbatim; some are reset or follow specific rules under POSIX and the operating system.

### Address Space

The child has an initial logical address space matching the parent's, yet the two processes have independent address spaces. Modifying an ordinary variable in the child does not change the corresponding variable in the parent. COW is an implementation optimization to defer physical page copying, not something that turns private memory into shared memory.

If changes need to be shared after `fork()`, the program must use shared memory, shared memory mappings, pipes, sockets, or appropriate IPC.

### File Descriptors and Open File Descriptions

Under POSIX, open file descriptors of the parent are inherited by the child. Corresponding descriptors in parent and child typically reference the same **open file description** in the kernel. Consequently, certain state such as the current read/write position (*file offset*) and file status flags are shared.

This means if the parent reads part of a file and then the child continues reading through the inherited descriptor, their read positions can affect each other. If independent positions are needed, each side can open the file separately or use positioning/reading operations accordingly.

A descriptor with the `FD_CLOEXEC` flag is closed when an `exec()` call succeeds. This flag is essential to avoid accidentally leaking files, sockets, or pipes to a new program.

### Commonly Inherited Attributes

Depending on the standard and operating system, attributes typically inherited or preserved correspondingly include:

- Current working directory.
- Process environment variables.
- Umask and resource limits.
- User/group identity and many security attributes.
- Process group and session.
- Open file descriptors, subject to exceptions or close-on-exec flags.
- Certain signal settings and scheduling state according to specific rules.

POSIX specifies several differences after `fork()`: the child's pending signal set is initially empty; child CPU usage counters start under new rules; per-process timers are not inherited as running duplicates. Consult the platform API documentation whenever a program depends on specifics.

## 5. `fork()` in Multithreaded Programs

`fork()` is particularly delicate in processes with multiple threads. Under the POSIX model, after `fork()` in a multithreaded process, **only the thread that called `fork()` exists in the child process**. Other threads are not duplicated into child threads.

The problem is that the vanished threads may have been holding library mutexes or internal state. The child process's memory copy still reflects those locks as held, yet the thread owning the lock no longer exists to unlock it. If the child calls an unsafe library function in this state, it can deadlock.

POSIX therefore restricts safe operations in the child after `fork()` of a multithreaded process: before calling a successful `exec()`, the child should only call **async-signal-safe** functions. If `exec()` fails, the child should terminate with `_exit()` rather than continuing to run complex application code.

### Practical Rules

- Avoid calling `fork()` arbitrarily after the program has initialized multiple multithreaded libraries.
- If a multithreaded application needs to create a process, consider `posix_spawn()`/`posix_spawnp()` or the platform's process creation API.
- If using `fork()`, prepare state before forking and keep the child code before `exec()` minimal.
- Do not call `exit()` in the child branch when exiting immediately after an `exec()` failure; `_exit()` avoids re-running `atexit` handlers and flushing copied stdio buffers.
- Follow library guidance on `pthread_atfork()` if libraries provide pre/post-fork handlers. Handlers do not eliminate all risks of `fork` in complex applications.

## 6. How `exec()` Replaces the Program Image

The `exec` family of functions replaces the current program image with the image of a new program. The process keeps its PID; it continues existing under the same identifier while running new code, data, and stack.

When `exec()` succeeds:

- Old program code, data, heap, stack, and mappings are replaced by the new program image.
- The operating system loader reads the executable format, maps the required regions, and prepares the entry point.
- Command-line arguments are supplied to the new program via `argv`.
- The environment is supplied via `envp` or inherited depending on the function variant.
- File descriptors without close-on-exec remain open according to platform rules.
- Installed signal handlers for caught signals are reset per `exec` rules; the signal mask is preserved, while ignored signals generally remain ignored.
- Old code after the `exec()` call does not continue executing.

If `exec()` fails, it returns `-1` and sets `errno`; the current program image remains intact. Therefore, calling code must handle errors.

### `exec` Variants

POSIX provides common variants:

| Function | Argument passing | Searches PATH? | Environment |
|---|---|---|---|
| `execl()` | Variable-length list of arguments. | No. | Inherits `environ`. |
| `execv()` | `argv` array. | No. | Inherits `environ`. |
| `execle()` | Argument list and `envp`. | No. | Uses specified environment. |
| `execve()` | `argv` and `envp` arrays. | No; takes a path. | Uses specified environment. |
| `execlp()` | Argument list. | Yes. | Inherits `environ`. |
| `execvp()` | `argv` array. | Yes. | Inherits `environ`. |

The letter `l` indicates an argument *list*, `v` indicates a *vector*/array, `p` indicates searching via `PATH`, and `e` indicates passing a custom *environment*. This is a helpful mnemonic for the common suffixes.

### `argv` and `envp`

The new program receives an argument array:

~~~c
int main(int argc, char *argv[])
~~~

`argc` is the number of arguments, and `argv` contains the argument strings. By convention, `argv[0]` is usually the program name or invocation name, though the exact content is supplied by the caller.

The environment is a set of strings of the form `NAME=value`, such as `PATH=/usr/bin:/bin`. Programs can read the environment through `getenv()` in C or equivalent APIs.

### Example Combining `fork()` and `exec()`

~~~c
#include <errno.h>
#include <stdio.h>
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
        char *const args[] = {
            "ls",
            "-l",
            "/tmp",
            NULL
        };

        execvp(args[0], args);

        /* Only runs if execvp fails. */
        perror("execvp");
        _exit(127);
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
        printf("Child exited with code %d\n", WEXITSTATUS(status));
    } else if (WIFSIGNALED(status)) {
        printf("Child terminated by signal %d\n", WTERMSIG(status));
    }

    return 0;
}
~~~

The example focuses on control flow. If the parent process is multithreaded, you must adhere to async-signal-safe restrictions in the child after `fork()` and consider using `posix_spawn()`.

This example assumes the parent process is single-threaded. `execvp()` performs a `PATH` search and `perror()` uses the stdio library; they should not be called arbitrarily in the child of a multithreaded process after `fork()`. In that case, prefer `posix_spawnp()`. If `fork`/`exec` must be used, prepare arguments and environment beforehand, use a safe `exec` call such as `execve()` with a resolved path, and use only async-signal-safe functions before `exec` succeeds; if `exec` fails, exit with `_exit()`.

## 7. Child Process Termination and `wait()`/`waitpid()`

When a child process terminates, the operating system reclaims most of its resources. However, on Unix-like systems, a minimal amount of termination status information is retained so the parent process can collect it. A process that has terminated but whose status has not yet been collected by the parent is called a **zombie**.

A zombie is no longer running and does not occupy an address space or CPU like an active process, yet it retains an entry in the process table to store its PID and termination status. When the parent calls `wait()` or `waitpid()` successfully, the status is collected and the zombie entry is freed.

### `wait()` and `waitpid()`

- `wait(&status)` waits for any child process to terminate and collects its status.
- `waitpid(pid, &status, options)` allows selecting a specific PID or process group and using options such as `WNOHANG` to avoid blocking if no child has finished yet.
- `WIFEXITED(status)` checks whether the child terminated normally.
- `WEXITSTATUS(status)` retrieves the exit code if terminated normally.
- `WIFSIGNALED(status)` checks whether the child was terminated by a signal.
- `WTERMSIG(status)` retrieves the signal that terminated the process.

If the parent no longer exists, the **orphan** child process is assigned by the system to an adopting process under OS rules. On many Unix-like systems, a system process such as `init` or a subreaper takes on this role.

### Zombies and Orphans Are Different

| Concept | Meaning |
|---|---|
| Zombie | Child has terminated, but its status has not yet been collected by the parent. |
| Orphan | Parent terminated before the child finished; child is still running and assigned to an adopting process. |

To prevent zombie accumulation, the parent process must collect its children's status. Even if individual child exit codes do not need processing, an appropriate reaping mechanism must be designed, such as a `waitpid(-1, ..., WNOHANG)` loop in an appropriate handler or management thread.

## 8. Pipes, Redirection, and the Role of File Descriptors

The `fork()`-then-`exec()` model lets the parent process set up communication before running the child program. Shells commonly use pipes and redirection to wire command inputs and outputs.

### Redirection Using `dup2()`

Suppose the parent wants the child's standard output written to a file:

1. The parent opens the output file to obtain a file descriptor.
2. The parent calls `fork()`.
3. In the child, call `dup2()` to attach the file descriptor to `STDOUT_FILENO`.
4. Close descriptors that are no longer needed.
5. Call `exec()` to run the new program.
6. The new program writes to stdout; data goes into the file.

### Connecting Two Processes with a Pipe

~~~mermaid
flowchart LR
    A["Command A"] -->|"stdout"| P["Pipe: kernel buffer"]
    P -->|"stdin"| B["Command B"]
~~~

The shell can create a pipe, fork two processes, use `dup2()` to connect process A's stdout to the write end and process B's stdin to the read end, and then call `exec()` for each process. Afterward, the shell closes the pipe ends it does not use and waits for the processes according to shell policy.

### Closing Unnecessary Descriptors

If the parent process keeps a write end of a pipe open, the reading process may never receive EOF even after the writing process has finished. Therefore, every process must close unused pipe ends. Similarly, descriptors not needed by the new program should be closed or marked close-on-exec to prevent resource leaks.

This is an important example showing that inherited file descriptors are not merely internal details; they form the mechanism for transferring resources and connecting processes.

## 9. `posix_spawn()`: Combining Creation and Program Execution

`posix_spawn()` and `posix_spawnp()` provide a way to create a new process and execute a program in a single API. They are useful when an application needs `fork`/`exec`-style behavior while avoiding several issues of `fork()` in multithreaded processes.

The spawn API supports process attributes and file actions, such as closing descriptors, opening files, or redirecting descriptors before the new program runs. `posix_spawnp()` searches for the program via `PATH`, similar to `exec` variants with the `p` suffix.

One difference in error handling: `posix_spawn()` functions normally return `0` on success or an error code directly on failure, rather than the `-1` and `errno` convention of many other system calls. Be sure to follow the exact API contract.

Operating systems and libraries may implement spawn differently. Some platforms optimize with dedicated process-creation primitives; others use mechanisms close to `fork`/`exec`. Applications should rely on the POSIX contract rather than assuming internal implementation details.

## 10. Process Creation Model on Windows

Windows does not provide `fork()` in the standard POSIX model. Windows applications typically call **`CreateProcess()`** to create a new process and load an executable image.

A common API function is `CreateProcessW()` (the Unicode version). The call can specify:

- Path or name of the application to run.
- Command line passed to the new program.
- Security attributes for the process and primary thread.
- Whether handle inheritance is permitted.
- Process creation flags, environment, and working directory.
- Thread and window startup information.

On success, `CreateProcessW()` returns information such as process handle, thread handle, process ID, and thread ID in a `PROCESS_INFORMATION` structure. The application can wait for the process with `WaitForSingleObject()` and retrieve the exit code with `GetExitCodeProcess()`. Handles must be closed with `CloseHandle()` when no longer needed.

### Process and Primary Thread

Windows creates a new process object along with an initial primary thread. The system loader maps the executable image, sets up the address space, and prepares the environment so the primary thread can begin running. Parent and child processes have separate address spaces; Windows does not duplicate the parent's entire memory state as in the logical `fork()` model.

### Handle and Environment Inheritance

Handles are not inherited automatically in all cases. Applications must enable the inheritance flag and ensure only appropriately marked handles are passed to the child. A safer approach typically uses an explicit list of inheritable handles, such as through `STARTUPINFOEX` and the handle list attribute.

If the environment parameter is `NULL`, the child process normally receives the parent's environment. Applications can also pass a separate environment block. The current working directory can be specified; if omitted, the child typically inherits the parent's current working directory.

### Conceptual Example with `CreateProcessW()`

~~~c
#include <windows.h>
#include <stdio.h>

int main(void) {
    STARTUPINFOW si = {0};
    PROCESS_INFORMATION pi = {0};
    si.cb = sizeof(si);

    wchar_t commandLine[] = L"notepad.exe";

    BOOL ok = CreateProcessW(
        NULL,           /* Use program name from command line. */
        commandLine,    /* CreateProcessW may modify this string. */
        NULL,
        NULL,
        FALSE,          /* Do not inherit handles in this example. */
        0,
        NULL,           /* Inherit environment. */
        NULL,           /* Inherit current directory. */
        &si,
        &pi
    );

    if (!ok) {
        fprintf(stderr, "CreateProcessW failed: %lu\n",
                (unsigned long)GetLastError());
        return 1;
    }

    DWORD waitResult = WaitForSingleObject(pi.hProcess, INFINITE);
    if (waitResult == WAIT_OBJECT_0) {
        DWORD exitCode = 0;
        if (GetExitCodeProcess(pi.hProcess, &exitCode)) {
            printf("Child exit code: %lu\n", (unsigned long)exitCode);
        }
    } else {
        fprintf(stderr, "WaitForSingleObject failed: %lu\n",
                (unsigned long)GetLastError());
    }

    CloseHandle(pi.hThread);
    CloseHandle(pi.hProcess);
    return 0;
}
~~~

The example illustrates calling the API and managing handles. In real applications, specify an explicit application path when needed to avoid program search ambiguity; handle command-line quoting according to the target program's expectations; and control handle inheritance to prevent access leaks.

## 11. Comparing POSIX `fork`/`exec` and Windows `CreateProcess`

| Criterion | Unix-like: `fork()` + `exec()` | Windows: `CreateProcess()` |
|---|---|---|
| Process creation | `fork()` creates child based on parent state. | `CreateProcess()` creates a new process. |
| Loading new program | Child calls `exec()` to replace program image. | Loader maps executable image as part of process creation. |
| Initial memory | Child has logical memory state matching parent; systems usually use COW. | New address space, not a copy of parent memory as in the `fork` model. |
| Initial thread | After `fork` from a multithreaded process, only the calling thread exists in the child under POSIX. | New process starts with an initial primary thread. |
| Arguments | `argv` array according to `exec` rules. | Command line string; parsing into arguments depends on runtime/program. |
| Environment | Inherits `environ` or passes `envp`. | Inherits by default or passes a separate environment block. |
| Open resources | File descriptors are inherited; close-on-exec controls retention across `exec`. | Handles are inherited only when allowed and appropriately marked. |
| Waiting for exit | `wait()`/`waitpid()`. | `WaitForSingleObject()` and wait APIs. |
| Collecting exit code | Status inspection macros from `wait`/`waitpid`. | `GetExitCodeProcess()`. |

Do not assume one model is universally faster than the other. Actual cost depends on parent process size, number of mappings and descriptors, OS implementation, image type, dynamic libraries, and initialization work of the new program.

## 12. Linux, macOS, and Other Unix-like Systems

Linux, macOS, BSD, and many Unix-like systems provide the POSIX `fork()`/`exec()` model at the API level, yet differ in kernel internals, loaders, C libraries, security policies, and optimization details.

- **Linux:** the C library provides `fork()` per the POSIX interface; underneath, the kernel uses task/process creation mechanisms in the `clone` family with appropriate flags. Normal applications should use standard APIs rather than calling internal primitives directly.
- **macOS:** supports `fork()` and `exec()`, while also providing `posix_spawn()`. Multithreaded applications and applications using many frameworks may face stricter constraints after `fork`; follow platform guidelines and prefer spawn when appropriate.
- **BSD and other Unix-like systems:** provide core POSIX APIs, though they may add their own primitives or policies.
- **Windows:** process creation centers on `CreateProcess()` along with process/thread/handle management APIs.

At the cross-platform application level, runtime libraries often provide a unified interface such as `spawn` or `ProcessBuilder`. This abstraction layer translates requests to the corresponding OS API and hides part of the differences.

## 13. Common Errors and Risks

### Not Checking Return Values of `fork()` or `exec()`

If `fork()` fails and the program still assumes a child exists, parent–child logic breaks. If `exec()` fails and the child continues executing old code, the program may perform unintended work or spawn extra unexpected processes.

Always check for errors and define follow-up behavior. In the child after an `exec` failure, normally exit via `_exit()` with an appropriate error code.

### Using `exit()` Instead of `_exit()` in the Child

After `fork`, C library buffers may be duplicated along with memory state. If both parent and child call `exit()`, unflushed buffers can be written twice. `exit()` also runs `atexit` handlers and flushes stdio.

When a child needs to terminate immediately after an `exec` error, `_exit()` terminates the process without running C library handlers or flushing buffers. If detailed error reporting to the parent is needed, a separate pipe and safely designed error protocol can be used.

### Leaking File Descriptors or Handles

Unnecessary inherited descriptors/handles can keep files or pipes open longer than expected, prevent EOF from occurring, leak resources, or allow a new program to access sensitive resources. Use close-on-exec or an explicit inheritable handle list.

### Creating Too Many Processes

Each process requires management structures, an address space, resources, and scheduling time. Creating processes too frequently can increase overhead. For small tasks, consider a worker pool, thread pool, asynchronous tasks, or a long-lived service process.

### Zombies from Parent Not Reaping Children

The parent process must wait for or collect child status. A service that spawns many child processes without calling `wait()`/`waitpid()` can accumulate zombies.

### Forking After Using Multithreaded Libraries

The child retains only one thread yet may inherit internal mutexes held by vanished threads. Calling unsafe library functions before `exec` can deadlock. Prefer `posix_spawn()` when suitable or restrict child actions strictly to async-signal-safe rules.

### Passing Untrusted Data to a Command Line

Passing user data into a shell command via string concatenation can cause command injection. Whenever possible, invoke programs directly with a path and argument array (`execve`/`execvp`) rather than running a shell with a concatenated string. On Windows, also control command-line construction and the target program's argument parsing rules.

### Lack of Resource Limits

Applications can suffer attacks or operational failures if they allow creating an unlimited number of processes, passing oversized environments, or holding open handles/files indefinitely. Bound worker counts, timeouts, access permissions, and process lifetimes.

## 14. Real-World Example: Shell Executing a Command

When a user enters a simple command in a Unix-like shell, the shell generally performs these conceptual steps:

1. Parse the command line into program name, arguments, redirections, and operators.
2. If the command is a built-in, the shell may execute it within the current process.
3. If an external program must be run, the shell sets up pipes or file descriptors as needed.
4. The shell calls `fork()` or an appropriate spawn mechanism.
5. In the child, the shell applies redirections, closes unnecessary descriptors, and calls `exec()`.
6. The parent shell waits for the child if the command runs in the foreground; for background commands, the shell can return control to the user and collect child status later.
7. When the child terminates, the shell collects its status and updates the exit code or job status.

Example command:

~~~sh
grep "error" app.log | sort > errors.sorted.txt
~~~

The shell can create a pipe between `grep` and `sort`, redirect `grep`'s stdout into the pipe, redirect `sort`'s stdin from the pipe, and redirect `sort`'s stdout to the file. The two programs are two separate processes; the pipe provides the data stream between them.

## 15. When to Use Child Processes, Threads, or Spawn?

The choice depends on isolation, workload, communication, and creation cost.

| Need | Potentially suitable option | Reason |
|---|---|---|
| Running an independent program or external tool | Child process with `exec`/`spawn` | Has its own program image and address space. |
| Spawning short-lived workers in a single-threaded POSIX app | `fork()` + `exec()` or `posix_spawn()` | Clear model for configuring descriptors and running another program. |
| Creating processes from a multithreaded application | `posix_spawn()` or platform API | Avoids many child risks after `fork` before `exec`. |
| Frequent data sharing, small tasks | Threads within the same process | Direct memory sharing and lower communication cost, though synchronization is required. |
| Need fault or permission isolation | Separate process | Address and permission boundaries can be configured independently. |
| Very short tasks created continuously | Worker pool or task queue | Avoids per-task process creation and teardown overhead. |

Creating new processes can improve reliability and isolation, though IPC must be designed. Threads make data sharing more convenient, yet memory bugs and race conditions can affect the entire process.

## 16. Troubleshooting Checklist When a Child Program Fails to Run

When an application fails to launch a child program, check stage by stage:

1. **Process creation:** Did `fork()` or `CreateProcess()` succeed? Record `errno` or `GetLastError()` immediately upon error.
2. **Program path:** Does the file exist, match the architecture, and have execute permission? Is `PATH` configured properly?
3. **Arguments and environment:** Is `argv` terminated by a `NULL` pointer? Does the environment contain needed variables? Is the command line properly quoted?
4. **Inherited resources:** Are required descriptors/handles preserved? Is any descriptor accidentally holding a pipe end open?
5. **Access permissions:** Do the identity, tokens, file permissions, and working directory allow the program to run?
6. **Program loading:** Are the executable format, architecture, dynamic libraries, and loader valid?
7. **Termination and reaping:** Does the parent wait for the right process and read the exit code properly?

Distinguishing process creation failure from program loading failure is crucial. `fork()` can succeed while `exec()` fails; `CreateProcess()` can fail before returning a process handle; or the child program can launch successfully and then exit with an error code on its own.

## 17. Self-Check Your Understanding

Try explaining the following scenarios:

1. Why does `fork()` return two different values in the parent and child?
2. Why does modifying an ordinary variable in the child not alter the corresponding variable in the parent?
3. How does copy-on-write reduce the cost of `fork()`?
4. What state can parent and child file descriptors share after `fork`?
5. Why is `FD_CLOEXEC` useful when calling `exec()`?
6. Does a successful `exec()` create a new PID? Why or why not?
7. Why does a child of a multithreaded process have only one thread after `fork` and need restrictions on which functions it calls before `exec`?
8. How does a zombie differ from an orphan? What must the parent do to collect child status?
9. In what situations does `posix_spawn()` solve things better than calling `fork` and then performing many steps in the child?
10. Compare how Windows `CreateProcess()` creates a program image with the POSIX `fork`/`exec` model.
11. Why must a shell close unused pipe ends after creating processes?
12. When might a worker pool be more suitable than creating one process per request?

If you can accurately describe the process creation lifecycle, distinguish creating a child from replacing a program image, explain inherited state, and collect exit codes, you have grasped the foundation for understanding how operating systems launch and manage programs.

## Conclusion

On Unix-like systems, `fork()` creates a child process whose initial state is nearly a logical copy of the parent, commonly optimized with copy-on-write. `exec()` replaces the program image inside the current process; on success, the PID is preserved and old code stops executing. The parent typically uses `wait()` or `waitpid()` to collect the child's termination status.

`fork()` must be used carefully in multithreaded processes because the child retains only the calling thread and may inherit lock state from vanished threads. `posix_spawn()` provides process creation and program execution in one API, fitting many cases where safer process creation is required. On Windows, `CreateProcess()` creates a new process and loads the executable image while returning handles to wait on and manage the process.

Understanding differences across models, descriptor/handle inheritance rules, error handling, and status reaping helps applications create processes correctly and avoid zombies, resource leaks, and synchronization bugs.
