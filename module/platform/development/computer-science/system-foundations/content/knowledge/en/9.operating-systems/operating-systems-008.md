# Ownership, Resource Lifecycles, and Resource Leaks

A process does more than compute. It opens files, creates sockets, allocates memory, holds locks, spawns threads, launches child processes, and uses other kernel objects. Every resource has a lifecycle: it is created or granted, used, and then must be properly released or transferred.

If a program forgets to close file descriptors, sockets, or handles, held resources can climb steadily even after work finishes. If it forgets to free memory, the heap can grow over time. If it fails to reap child processes, the system can accumulate zombie processes. These bugs rarely cause immediate failure; they emerge gradually under sustained load until hitting limits on file descriptors, memory, PIDs, or other finite resources.

To manage them well, answer four questions:

1. Who owns the resource and bears responsibility for releasing it?
2. When is the resource created, borrowed, shared, or transferred?
3. What event ends its lifecycle: closing a handle, dropping the last reference, unmapping, waiting, or unlinking?
4. How do you observe and verify that the resource is reclaimed on success, error, and cancellation paths?

## 1. What Is a Resource?

A system resource is a finite object a program needs to do its work. They can be divided into two broad groups.

### Process-Managed Resources

- Dynamically allocated heap memory.
- Buffers, objects, data structures, and mapped memory regions.
- Application-created threads, tasks, and child processes.
- Library objects such as connection pools, transactions, or streams.

### Kernel- or OS-Managed Resources

- File descriptors on Unix-like systems and HANDLEs on Windows.
- Files, directories, pipes, sockets, and devices.
- Shared memory, semaphores, message queues, and IPC objects.
- Locks, timers, events, process handles, and thread handles.
- Memory mappings, pinned memory, and other kernel resources.

Some resources span multiple layers simultaneously. For instance, a socket may involve an application object, a file descriptor in the process table, a kernel socket object, and TCP state in the network stack. Closing one layer does not necessarily make the other layers vanish immediately.

## 2. Ownership and Lifetime

**Ownership** is the contract defining which component is responsible for managing a resource's lifecycle. **Lifetime** is the period during which the resource remains valid and permitted for use.

A sound ownership contract specifies:

- Who creates or acquires the resource?
- Which component may close, free, or destroy the resource?
- Can ownership be transferred to another component?
- How long may another component borrow the resource?
- When an operation fails or is cancelled, who performs cleanup?
- Can multiple references coexist, and when does the final reference end?

### An Example of Unclear Ownership

A function opens a file and returns the file descriptor to its caller. If documentation fails to state whether the caller must call `close()` or the function handles closing, both sides might assume the other is responsible. The result is a leaked descriptor.

Conversely, if both sides assume they own the file descriptor, one might close it while the other is still using it. That causes a use-after-close or double-close bug at the resource level.

### Four Common Ownership Patterns

| Pattern | Meaning | Example |
|---|---|---|
| Exclusive ownership | One component is responsible for releasing | An RAII object owning a file handle. |
| Borrowing | Another component uses it temporarily without releasing | A function taking a file descriptor solely to read from it. |
| Ownership transfer | Responsibility is handed off to a new component | A function returning a newly created socket to its caller. |
| Shared ownership | Multiple components hold references; freed when no owners remain | Reference counting or shared pointers. |

Shared ownership requires strict rules. If every component thinks it can close the resource at any moment, race conditions follow. If references form cycles, the resource may never be freed.

## 3. General Resource Lifecycle

A common lifecycle involves these stages:

~~~mermaid
stateDiagram-v2
    [*] --> Unallocated
    Unallocated --> Acquired: create / open / allocate
    Acquired --> InUse: initialize successfully
    InUse --> Transferred: ownership transfer
    Transferred --> InUse: new owner uses resource
    InUse --> Released: close / free / unmap
    Acquired --> Released: initialization fails
    InUse --> Released: error / cancellation / shutdown
    Released --> [*]
~~~

Not every resource type follows these exact states, yet the model pinpoints where cleanup is required.

### Acquire

Resources are created or obtained from the operating system:

- `open()` creates a file descriptor.
- `socket()` creates a socket descriptor.
- `malloc()` allocates a memory region.
- `pthread_create()` spawns a thread.
- `fork()` spawns a child process.
- `mmap()` maps a memory region.

An acquire call can fail. On failure, the program must check the return value and never use a resource that was not created.

### Initialize and Use

After acquiring, a program may initialize state, validate permissions, configure timeouts, or set callbacks. If an intermediate step fails, all previously acquired resources must be released.

### Transfer or Borrow

A resource may have its ownership transferred or merely be lent to another component. These two cases must be clearly distinguished in APIs and documentation.

### Release

Resources are returned to the operating system or allocator:

- `close(fd)` closes a file descriptor.
- `free(ptr)` returns allocated memory to the allocator.
- `munmap()` removes a memory mapping.
- `pthread_join()` waits for a thread to finish and reclaims joinable thread resources.
- `wait()`/`waitpid()` collects child process exit status.
- `shm_unlink()` removes a POSIX shared memory object name.

Calling release does not always mean physical data disappears immediately. For instance, `free()` may return blocks to the allocator for reuse; `unlink()` may remove a filename while the inode persists as long as a descriptor stays open.

## 4. File Descriptors and File Lifecycles

On Unix-like systems, a file descriptor (FD) is a small integer a process uses to reference an I/O object. Three standard descriptors:

- `0`: standard input (`stdin`).
- `1`: standard output (`stdout`).
- `2`: standard error (`stderr`).

Calls such as `open()`, `socket()`, `pipe()`, and other APIs return an FD. The FD table belongs to the process, while the kernel manages the underlying open file description or object.

### Descriptors and Open File Descriptions

An FD is a reference in the process's descriptor table. Multiple descriptors can point to the same open file description, such as after `dup()` or when inherited across `fork()`.

The open file description maintains shared state such as file offset and file status flags. Thus, two duplicated descriptors can both affect the read/write position of a file.

~~~mermaid
flowchart TB
    P["Process FD table"] --> F0["fd 3"]
    P --> F1["fd 4"]
    F0 --> O["Open file description"]
    F1 --> O
    O --> I["Kernel file / inode"]
~~~

### What Does `close()` Do?

`close(fd)` removes one FD reference from the process's table. Once no relevant references remain, the kernel can free the associated object. If another FD still references the same open file description or object, the underlying resource can stay alive.

Closing an FD does not necessarily delete a file. It only ends one open reference.

### Deleting a Filename Differs from Closing a File

On POSIX, `unlink(path)` deletes a directory entry. If a process still has the file open, its data remains accessible through the FD until the final reference closes. Disk space is only reclaimed once no links and no open references remain.

That is why `df` can report a filesystem still full while `du` finds no corresponding large file: a file that was unlinked while still held open by a process is a common cause.

### FD Leaks

If a program opens files or sockets inside a loop without closing them, open FD counts grow steadily. Upon hitting limits, creating new FDs can fail with `EMFILE` (per-process limit exceeded) or `ENFILE` (system-wide file table exhausted).

Another bug is forgetting to close one end of a pipe. A reader may never receive EOF because a write-end descriptor remains open somewhere, even though the creating process thinks work is done.

### Close-on-Exec

After `fork()`, the child inherits open descriptors. After `execve()`, descriptors lacking the close-on-exec flag can remain open in the new program. This can leak access to files, sockets, or pipes to processes that should not have them.

Use `O_CLOEXEC` when creating FDs if inheritance across exec is unwanted, or set `FD_CLOEXEC` via `fcntl()`. Prefer setting close-on-exec atomically at creation time to prevent races between FD creation and flag setting in multithreaded programs.

~~~c
int fd = open(path, O_RDONLY | O_CLOEXEC);
if (fd == -1) {
    perror("open");
    return -1;
}
~~~

Not all APIs accept `O_CLOEXEC`; for other APIs, look for close-on-exec variants or set the appropriate flag.

### Note When `close()` Reports an Error

Certain deferred write errors may only surface when closing a file. Applications should check the result of `close()` when data durability matters. On Linux, do not blindly retry `close(fd)` when it returns `EINTR`, as the descriptor may have already been freed and its number reassigned to another resource. Handle errors according to platform and specific API semantics.

## 5. Sockets, TCP, and Post-Close State

Sockets have their own lifecycle:

1. `socket()` creates an endpoint.
2. `bind()` attaches a local address if needed.
3. `listen()` or `connect()` establishes server/client role.
4. `accept()`, `send()`, and `recv()` exchange data.
5. `shutdown()` can close one send/receive direction.
6. `close()` frees the descriptor.

Closing a socket descriptor does not make all TCP state disappear immediately. TCP can retain states such as `TIME_WAIT` to handle delayed packets and protect connection reuse per protocol rules.

`TIME_WAIT` is typically state inside the TCP stack, not an open application FD. Do not conclude an FD leak exists solely because `ss` shows many `TIME_WAIT` connections.

### Half-Close and Close

`shutdown(fd, SHUT_WR)` stops sending data in the write direction while still allowing reads. `close(fd)` removes the current descriptor. When multiple descriptors refer to the same socket, the socket can persist until all relevant references are closed.

### Socket Leaks and Connection Pools

A connection pool intentionally keeps sockets open for reuse. That is not a leak if connection counts are bounded, timeouts and health checks exist, and shutdown closes them cleanly. It becomes a problem if the pool is unbounded, fails to evict broken connections, or fails to close on application shutdown.

## 6. Memory and Allocation Lifecycles

Dynamic memory is typically managed in acquire-release pairs:

| Allocation | Release |
|---|---|
| `malloc()` | `free()` |
| `calloc()` | `free()` |
| `realloc()` returning a new region | Use the returned pointer; the old region is handled per `realloc()` semantics. |
| `mmap()` | `munmap()` |
| `new` in C++ | matching `delete` |
| `new[]` in C++ | matching `delete[]` |

### Memory Leaks

A memory leak occurs when an allocation remains live even though the program no longer needs it or has lost the reference path to free it. The region may still be reachable yet mistakenly retained, or its pointer may be lost so `free()` can never be called properly.

C example:

~~~c
void process_request(void) {
    char *buffer = malloc(4096);
    if (buffer == NULL) {
        return;
    }

    if (load_data(buffer) < 0) {
        return; /* Leak: missing free(buffer). */
    }

    handle_data(buffer);
    free(buffer);
}
~~~

If `load_data()` fails, the function returns without calling `free()`. The bug may only appear when error paths repeat often.

### Fixing with a Single Cleanup Path

~~~c
void process_request(void) {
    char *buffer = malloc(4096);
    if (buffer == NULL) {
        return;
    }

    if (load_data(buffer) < 0) {
        goto cleanup;
    }

    handle_data(buffer);

cleanup:
    free(buffer);
}
~~~

In C, a cleanup label or disciplined resource-management structure ensures all exit branches execute the proper release. With multiple resources, release them in reverse order of acquisition.

### Related Memory Bugs

- **Leak:** failing to free memory no longer needed.
- **Double free:** freeing the same memory region multiple times.
- **Use-after-free:** accessing memory after it has been freed.
- **Invalid free:** freeing a pointer not returned by the matching allocator.
- **Buffer overflow:** accessing beyond the bounds of an allocated region.
- **Fragmentation:** free memory exists yet is split into pieces unable to satisfy allocation requests.

These bugs can corrupt the heap, cause crashes, or create security vulnerabilities.

### `free()` Does Not Necessarily Drop RSS Immediately

An allocator may keep freed blocks inside internal arenas or caches to serve future allocations. Thus, a successful `free()` does not mean the operating system immediately reclaims the same amount of physical memory from the process.

Distinguish:

- Memory no longer belonging to application objects.
- Memory returned to the allocator.
- Memory pages returned to the kernel.
- RSS or memory usage observed externally.

High RSS alone is not enough to prove a memory leak. Inspect trends, heap profiles, allocation/free rates, and working set.

## 7. Ownership Across Programming Languages

Languages provide different ways to express ownership, yet the OS principle remains the same: resources must have a well-defined release point.

### C and C++

C relies on API contracts and manual discipline: which function creates a resource and which must free it. C++ uses RAII (Resource Acquisition Is Initialization): an object owns a resource and frees it in its destructor when its lifetime ends.

C++ example:

~~~cpp
#include <fstream>
#include <stdexcept>
#include <string>

void write_report(const std::string& path) {
    std::ofstream file(path);
    if (!file) {
        throw std::runtime_error("cannot open report");
    }

    file << "report data\n";
} // Destructor closes the file when file leaves scope.
~~~

RAII also applies to mutex locks, socket wrappers, memory mappings, and many other resources. Use the right ownership type; never create two independent wrappers thinking each owns the same raw handle unless shared ownership is explicit.

### Rust

Rust encodes ownership in its type system. A value has a single owner; when the owner leaves scope, `Drop` runs to release the resource. Borrowing allows references without transferring ownership; borrow checker rules prevent many use-after-free and data race bugs at compile time.

`Rc`/`Arc` provide shared ownership via reference counting. `Arc` suits cross-thread sharing; it does not eliminate deadlocks, logic races, or reference cycles. For cycles, redesign the reference graph or use `Weak`.

### Java, Go, and Garbage Collection

A garbage collector automatically reclaims heap objects once they become unreachable. However, file descriptors, sockets, database connections, locks, and off-heap handles still require deterministic closing.

Relying solely on GC risks:

- FDs staying open longer than expected.
- Connection pools running dry.
- Transactions holding locks.
- Files not flushing/closing on time.
- Native memory or off-heap handles not being managed like ordinary heap objects.

Use `try-with-resources` in Java, `defer` in Go, or context managers in Python to close resources deterministically.

### Python Context Managers

~~~python
with open("report.txt", "w", encoding="utf-8") as file:
    file.write("report data\n")
~~~

Upon leaving the `with` block, Python invokes the file object's cleanup protocol, even if an exception occurs inside the block. For multiple dynamically acquired resources, `contextlib.ExitStack` manages cleanup cleanly.

## 8. Shared Resources and Reference Counting

A single resource may be used by multiple components simultaneously. For example, a connection pool shares sockets across requests, or multiple objects hold references to the same buffer.

### Reference Counting

Reference counting maintains a count of references owning a resource. When the count drops to 0, the resource is freed.

Advantages:

- Release timing is usually more deterministic than tracing GC.
- Suits simple shared ownership models.

Disadvantages:

- Every reference change must update the counter.
- Synchronization overhead when shared across threads.
- Reference cycles can retain resources indefinitely.
- Mismanaged counts can leak or free prematurely.

### Ownership Transfer

One way to cut complexity is explicit ownership transfer. For instance, a function creates a socket and returns an owning wrapper; the caller receives the wrapper and becomes the sole party responsible for closing it. Other components only borrow references briefly.

### Shared Resources Need a Protocol

If multiple threads share a socket or file, define:

- Who is allowed to close the resource?
- How do we know no requests are still using it?
- Are reference counts, locks, or cancellation tokens needed?
- Does shutdown wait for in-flight operations?
- If one thread fails, does the shared resource remain valid?

Never close a descriptor from another thread merely to "cancel" a pending operation without understanding API semantics and descriptor-number reuse risks.

## 9. Locks, Mutexes, and Synchronization Lifecycles

Locks are resources too. If a thread acquires a mutex and returns early without unlocking, other threads can block forever.

C example:

~~~c
pthread_mutex_lock(&mutex);

if (operation_failed()) {
    pthread_mutex_unlock(&mutex);
    return -1;
}

update_shared_state();
pthread_mutex_unlock(&mutex);
~~~

Every exit path after acquiring a lock must release it exactly once, unless ownership is transferred under a clearly defined protocol.

### Deadlock Is Not a Resource Leak

- Resource leak: a resource stays held while no longer used or with no release path.
- Deadlock: threads hold and wait for resources in a cycle, unable to proceed.

Deadlock can prevent a lock from ever being released even while the program still holds valid references. Certain kernel locks are automatically released when a process exits; mutexes in shared memory or application-managed locks may require custom recovery.

### File Locks and Process Exit

File lock types have different semantics:

- Traditional POSIX record locks are associated with a process. On Linux, when a process closes any FD referencing that file, process-associated record locks held by the process on that file can be released, even if another FD remains open.
- Open-file-description locks are associated with an open file description and persist until the last reference to that description closes.
- On Linux, `flock()` attaches to an open file table entry; duplicated descriptors share the same lock and it is released when the final reference closes.

Do not assume all file locks release on the exact same event; verify the semantics of the specific OS and API.

When using locks to coordinate multiple processes, read the exact API semantics and test `fork()`, `dup()`, `close()`, and process crashes.

### Robust Mutexes

Robust mutexes on some POSIX systems let a thread detect that the previous mutex owner died. A thread receiving `EOWNERDEAD` can inspect and repair shared state and then mark the mutex consistent. Robust mutexes do not automatically recover data; applications still have to implement recovery logic.

## 10. Processes, Threads, and Child Resources

A process spawns child processes via `fork()` or equivalent APIs. The parent is responsible for collecting the child's exit status with `wait()`, `waitpid()`, or equivalent management mechanisms.

### Zombie Processes

When a child terminates, the kernel retains minimal information such as PID and exit status for the parent to collect. The child stays in zombie state until reaped by `wait()`. A zombie no longer runs and typically does not hold full memory or file descriptors like an active process, yet it still occupies a PID/process-table entry.

If the parent fails to wait for children, zombies can accumulate and contribute to PID exhaustion.

~~~c
pid_t pid = fork();
if (pid == 0) {
    _exit(0);
} else if (pid > 0) {
    int status;
    if (waitpid(pid, &status, 0) == -1) {
        perror("waitpid");
    }
} else {
    perror("fork");
}
~~~

In servers spawning many children, a `SIGCHLD` handler or loop calling `waitpid(-1, ..., WNOHANG)` can reap all exited children. Avoid complex non-async-signal-safe work inside signal handlers; an event loop or self-pipe/signalfd is often safer.

### Thread Lifetimes

Threads can be joinable or detached:

- Joinable threads must be joined via `pthread_join()` to retrieve results and reclaim user/kernel thread resources.
- Detached threads automatically free certain resources upon exit, though callers cannot join them for results.

Repeatedly spawning threads without joining or detaching leaks thread management resources.

### Does Process Exit Automatically Free Everything?

When a process terminates, the kernel reclaims most per-process resources such as FDs, address spaces, and many kernel objects. However:

- IPC objects can outlive the process's lifetime.
- Unlinked files still held open by another process remain.
- Child processes may continue running or get reparented.
- External resources like leases, transactions, or remote sessions may require protocol cleanup.
- Unflushed or uncommitted data may be lost.

Therefore, never rely on process exit as the sole cleanup strategy for long-running services.

## 11. IPC and Resources Outliving Processes

Certain IPC objects have lifetimes independent of any single process.

### POSIX Shared Memory

`shm_open()` creates or opens a named shared memory object. `mmap()` maps it into an address space. `shm_unlink()` removes the name; the memory is reclaimed once no relevant mappings or references remain.

If you only call `munmap()` and forget `shm_unlink()`, the shared memory name persists and consumes system resources. If you unlink too early, other processes cannot open the name even though existing mappings keep working.

### System V IPC

System V shared memory, semaphores, and message queues can persist after the creating process exits until removed via `IPC_RMID` or administrative tools. Applications need clear rules for creation, attachment, detachment, and removal.

### Named Semaphores

POSIX named semaphores are opened with `sem_open()` and unlinked with `sem_unlink()`. `sem_close()` closes the process's reference. The two operations serve distinct goals: closing the current handle vs. deleting the name so new opens fail.

### Pipes and EOF

A pipe only delivers EOF to readers when every file descriptor referring to the write end has closed. If a child process accidentally inherits the write end and keeps it open, the parent can hang forever waiting for EOF even after the main writer exits.

This is a classic case where an unclosed FD causes a synchronization hang rather than just incrementing descriptor counts.

## 12. Error Paths, Cancellation, and Shutdown

Leaks often hide in error branches because code only exercises cleanup on the happy path.

Commonly missed spots:

- Errors after opening a file but before finishing parsing.
- Exceptions between two resource acquisitions.
- Timeouts while waiting on network or locks.
- Cancelling a coroutine/task currently holding a socket, lock, or transaction.
- A thread cancelled while holding a mutex.
- Shutdown while requests are still in flight.
- Partial failures when creating a chain of resources.

### Cleanup Rules

1. Register resources immediately after successful acquisition.
2. If a subsequent initialization step fails, release all previously created resources.
3. Release dependent resources in reverse order of acquisition.
4. Make cleanup safe if invoked multiple times when APIs require idempotency.
5. Never use an ambiguous state variable to represent multiple ownership responsibilities.
6. Shutdown should stop accepting new work, wait for or cancel in-flight work per policy, and only then close shared resources.

### Python Example with Multiple Resources

~~~python
from contextlib import ExitStack
import socket


def fetch_report(path: str, host: str, port: int) -> bytes:
    with ExitStack() as stack:
        report = stack.enter_context(open(path, "rb"))

        conn = socket.create_connection((host, port), timeout=3.0)
        stack.callback(conn.close)

        payload = report.read()
        conn.sendall(payload)
        return conn.recv(4096)
~~~

`ExitStack` registers cleanup callbacks as soon as each resource is acquired. Upon leaving scope, callbacks run in reverse order, even if an exception occurs. In real code, network protocols must handle framing and partial responses properly; the example solely illustrates lifetime management.

### Async Cancellation

In async systems, a task can be cancelled at an `await` point. If the task owns a socket, lock, or transaction, guarantee cleanup using `try/finally` or async context managers. Avoid swallowing cancellation indefinitely or holding locks across cleanup operations that might block for long periods.

## 13. Resource Leaks vs. Easily Confused States

Not every retained resource is a leak.

| Symptom | Is it a leak? | How to tell |
|---|---|---|
| Connection pool holding a bounded number of sockets | No, if owner and policy are clear | Counts stay bounded, idle timeouts and shutdown cleanup exist. |
| TCP `TIME_WAIT` growing after many connections | Not necessarily | Kernel TCP protocol state; does not prove application FDs remain open. |
| High RSS after `free()` | Not necessarily | Allocator may retain arenas/caches; check heap profiles and trends. |
| Unlinked file still consuming disk space | Could be an FD leak or valid open reference | Check `lsof +L1` and which process holds the file. |
| Zombie process | Unreaped exited process | Check PPID and `Z` state; not a running process. |
| Shared memory name remaining after shutdown | Likely an IPC leak | Inspect names/objects and unlink/remove logic. |
| Cache growing then plateauing | Usually not a leak | Size reaches a plateau and entries are reused/evicted. |

### Operational Definition

A resource leak can be identified by three signs:

1. The resource remains held or occupies capacity.
2. The work needing the resource has finished or no valid owner still needs it.
3. No release path or automatic reclamation will free it appropriately.

In practice, telling an intentional cache apart from a leak can be tricky. Define lifetime contracts, maximum caps, and expected behavior after load drops.

## 14. Resource Limits and Exhaustion Symptoms

Operating systems enforce limits to protect processes and the system as a whole.

On Linux, common limits include:

- `RLIMIT_NOFILE`: maximum open file descriptors for a process.
- `RLIMIT_NPROC`: process/thread count limit per user under applicable conditions.
- `RLIMIT_AS`: virtual address space limit.
- `RLIMIT_FSIZE`: maximum file size a process can create.
- `RLIMIT_CORE`: core dump size limit.
- cgroup `memory.max`: memory limit for a cgroup.
- cgroup `pids.max`: task count limit within a cgroup.

Upon hitting limits, programs may receive errors like `EMFILE`, `ENOMEM`, `EAGAIN`, or be terminated by the OOM killer depending on the resource and configuration.

### Per-Process Limits vs. Cgroup Limits

RLIMITs generally apply per process or user depending on the limit type; cgroups manage groups of processes. A container might stay well below `RLIMIT_NOFILE` yet hit its cgroup memory limit. Conversely, a process can run out of FDs even when the host has plenty of free descriptors globally.

### Why Pool Limits Matter Too

If every request opens a connection and pools are unbounded, FDs scale linearly with concurrency. Enforcing connection limits, queue limits, timeouts, and backpressure keeps resource consumption within predictable bounds.

Limits do not fix leaks, but they slow exhaustion and contain incident blast radius.

## 15. Diagnosing Resource Leaks on Linux

Diagnosis starts by identifying which resource is growing abnormally, which process owns it, and when growth begins.

### File Descriptors

~~~bash
ls /proc/<pid>/fd | wc -l
ls -l /proc/<pid>/fd
lsof -p <pid>
~~~

`/proc/<pid>/fd` shows the descriptors held by the process. `lsof` lists files, sockets, pipes, and other objects. If you suspect unlinked files held open:

~~~bash
lsof +L1
~~~

### Memory

~~~bash
cat /proc/<pid>/status | grep -E '^(VmRSS|VmSize|VmData|VmSwap):'
cat /proc/<pid>/smaps_rollup
~~~

RSS, virtual size, and heap allocations measure different aspects. Use heap profilers, AddressSanitizer, or Valgrind to locate unfreed allocations; use `smaps` to inspect mappings and analyze native/shared memory.

### Processes and Threads

~~~bash
ps -o pid,ppid,stat,cmd -p <pid>
ps -eLf | grep <process-name>
cat /proc/<pid>/status | grep -E '^(Threads|State):'
~~~

Track thread and process counts over time. Spot zombies by `Z` state, inspect PPID, and check whether the parent calls wait.

### Sockets and Networking

~~~bash
ss -tanp
ss -uanp
lsof -i -a -p <pid>
~~~

Distinguish open socket FDs in processes from TCP state in the kernel. `ss` can show `TIME_WAIT` entries even when no process holds a corresponding FD.

### System Call Tracing

~~~bash
strace -f -e trace=openat,close,socket,accept,connect,dup,dup2,pipe,clone,execve -p <pid>
~~~

Tracing helps spot acquisition paths without matching releases. Do not leave heavy tracing running continuously in production without evaluating overhead and sensitive data exposure in traces.

### Trend Analysis

Measure FD counts, RSS, threads, child processes, sockets, queue lengths, and pool object counts periodically. Compare across identical workload cycles. A steady upward climb that fails to plateau after load subsides warrants investigation.

## 16. Diagnosing on Windows

Windows uses HANDLEs to reference kernel objects such as files, processes, threads, events, mutexes, and registry keys.

### Closing Handles

APIs that create handles return a `HANDLE`; applications must call `CloseHandle()` when finished. Certain APIs use dedicated release functions such as `FindClose()`, `RegCloseKey()`, or `closesocket()` for Winsock. Always call the release function matching the handle type; do not apply `CloseHandle()` indiscriminately to every resource.

### Handle Inheritance

Handles can be marked inheritable across process creation. If a child process does not need a handle, create it non-inheritable or specify the exact inherited handle list upon process creation. Unintended inheritance can keep files or pipes open after the parent thinks it closed them.

### Observation Tools

- Task Manager or Process Explorer: inspect handle counts, thread counts, and memory.
- Resource Monitor: observe file, disk, network, and process activity.
- Handle utility: find which process holds a given file or object.
- Windows Performance Recorder/Analyzer: collect and inspect traces.
- Application Verifier or debugger tools: detect handle and heap errors during development.

Job Objects can group processes and apply resource limits/lifecycle management across process groups. They do not replace properly closing handles and freeing application-owned objects.

## 17. Designing APIs for Explicit Ownership

Good APIs make ownership clear in function names, return types, documentation, and error behavior.

Example contracts:

| API | What the contract should state clearly |
|---|---|
| `open_connection()` | Returns a connection owned by the caller; caller must close it. |
| `borrow_connection()` | Returns a borrowed reference; caller must not close it. |
| `take_connection()` | Transfers ownership to the caller. |
| `register_callback()` | Who unregisters it, and can callbacks fire after shutdown? |
| `start_worker()` | Who stops the worker, joins threads, and handles exceptions? |
| `map_file()` | Who calls unmap, and must the file descriptor remain open? |

### Design Principles

1. Prefer owning resource types over passing raw handles without contracts.
2. Use names like `take`, `adopt`, `borrow`, or `clone` when they match exact semantics.
3. Never return raw pointers/FDs while hiding release responsibility.
4. With shared ownership, define precisely when the final owner finishes.
5. Make cleanup safe across exceptions, timeouts, and cancellations.
6. Make shutdown APIs safe to call repeatedly or clearly state preconditions if not idempotent.
7. Expose pool limits and timeouts as observable configuration.

## 18. Hands-On Lab: Finding an FD Leak

### Setup

On Linux, write a small program that repeatedly opens a file without closing it to observe FD growth:

~~~python
import time

handles = []
while True:
    handles.append(open("/dev/null", "rb"))
    print("open descriptors:", len(handles))
    time.sleep(0.2)
~~~

Run the program in a test environment. In another terminal, find its PID and watch:

~~~bash
ls /proc/<pid>/fd | wc -l
~~~

The descriptor count climbs over time. Stopping the program lets the kernel reclaim descriptors tied to the process, though that is no fix for long-running applications.

### Fix

~~~python
import time

while True:
    with open("/dev/null", "rb") as handle:
        handle.read(1)
    time.sleep(0.2)
~~~

With `with`, the descriptor closes after each loop iteration. Run again and watch FD counts: the count should stabilize rather than climbing linearly with iterations.

### Analysis Questions

- Why does keeping file objects in a list keep descriptors open?
- Why shouldn't GC be the sole mechanism for closing files?
- If a process is killed, why are descriptors reclaimed even though the design bug remains?
- If a file is unlinked while a process holds an open FD, is disk space freed immediately?
- Why is `TIME_WAIT` not synonymous with a socket FD leak?
- Which additional metrics help distinguish a leak from a bounded connection pool?

## 19. Lifecycle Management Checklist

Before shipping a component to production, verify:

- [ ] Every resource has a clear owner.
- [ ] APIs distinguish ownership transfer from borrowing.
- [ ] Every successful acquisition has a matching release.
- [ ] All error and cancellation paths perform cleanup.
- [ ] Dependent resources release in reverse order of acquisition.
- [ ] File descriptors are not unintentionally inherited across exec.
- [ ] Pipes, sockets, and files close at the right time.
- [ ] Threads are joined or detached per contract.
- [ ] Child processes are waited on to reap exit status.
- [ ] IPC objects have clear unlink/remove rules.
- [ ] Locks are always released; deadlocks and owner deaths have handling plans.
- [ ] Connection pools, queues, and caches are bounded.
- [ ] Timeouts and backpressure apply when waiting on resources.
- [ ] Metrics track FDs, memory, threads, PIDs, sockets, and pool sizes.
- [ ] Soak tests and repeated error-path tests are in place.

## 20. Self-Check Questions

1. How does ownership differ from lifetime?
2. Distinguish exclusive ownership, borrowing, ownership transfer, and shared ownership.
3. Why is a file descriptor a reference rather than the file itself?
4. How can `dup()` and `fork()` cause multiple descriptors to reference the same open file description?
5. Why does `unlink()` not necessarily reclaim file storage space immediately?
6. Which type of leak does `O_CLOEXEC` prevent?
7. Why should you not blindly retry `close()` after `EINTR` on Linux?
8. How does TCP `TIME_WAIT` differ from a socket FD leak?
9. How do memory leaks differ from fragmentation and allocator caching?
10. Why does garbage collection not replace closing sockets or files?
11. How does RAII ensure cleanup when exceptions occur?
12. How can reference cycles retain resources?
13. What is a zombie process, and why must the parent call `wait()`?
14. When does POSIX shared memory require `shm_unlink()`?
15. Why can forgetting to close the write end of a pipe prevent a reader from receiving EOF?
16. How does a lock leak differ from a deadlock?
17. Which two resource types do `RLIMIT_NOFILE` and cgroup memory limits control?
18. Which tools help locate abnormal FDs, memory, threads, child processes, and sockets?

If you can name the owner of every resource, identify acquire/release points, handle all error paths, and prove resource counts stabilize after repeated workloads, you have mastered OS-level resource lifecycle management.

## Conclusion

Resource leaks usually start from an unclear ownership contract or a code path that forgets cleanup. File descriptors, sockets, memory, locks, threads, processes, and IPC objects each have distinct lifecycles, and release operations carry distinct semantics. `close()`, `free()`, `unlink()`, `wait()`, and `shm_unlink()` are not interchangeable, and certain states validly persist after an application closes its reference.

Good design establishes explicit owners, separates borrowing from transfer, cleans up across both success and failure paths, bounds pools, and tracks resource trends. RAII, context managers, `defer`, ownership types, and reference counting automate parts of the contract, yet understanding underlying kernel resources and external protocols remains essential. Measuring FDs, memory, threads, processes, sockets, and IPC over time distinguishes true leaks from caches or normal system states, helping pinpoint root causes before resources run dry.
