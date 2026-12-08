# Naming Resources with Handles, File Descriptors, and Identifiers

Operating systems manage many kinds of resources: files, directories, network sockets, pipes, processes, threads, devices, and synchronization objects. Applications need a way to designate the resource they want to use, request operations on that resource, and tell the operating system when it is no longer needed.

Three common concepts are **name**, **identifier**, and **handle**. A name helps locate a resource within a namespace; an identifier distinguishes or looks up an object; a handle is a value held by a process to reference a resource already opened or authorized by the operating system. On Unix/Linux, a file descriptor is a type of handle; on Windows, applications commonly work with the `HANDLE` type.

These concepts are related but not synonymous. A path like `/var/log/app.log` is a name resolved through the file system. PID `4200` is a process identifier at a point in time. File descriptor `3` is an entry in the current process's descriptor table pointing to an open kernel object. Understanding the differences helps prevent using the wrong resource, handle leaks, synchronization bugs, and security vulnerabilities.

## 1. How Do Name, Identifier, and Handle Differ?

| Concept | Purpose | Examples | Characteristics |
| --- | --- | --- | --- |
| Name | Locate a resource through a namespace or resolution rules | `/home/mai/report.txt`, pipe name `\\.\pipe\orders` | Can be renamed, aliased, or dependent on the current namespace. |
| Identifier | Identify or look up an object | PID, UID, GID, inode number, socket port | Usually a number or string; does not necessarily keep the resource alive or grant operation rights. |
| Handle | Reference a resource opened/granted to a process | POSIX file descriptor `3`, Windows `HANDLE` | Managed by the OS; typically has a lifetime and access permissions attached to it. |

Example with a file:

1. The application calls `open("/data/report.txt", ...)` using a pathname.
2. The kernel resolves the name across directories and finds the file object.
3. The kernel checks permissions, creates or references open state, and returns a file descriptor.
4. The application uses that descriptor with `read()`, `write()`, or `fstat()` without re-resolving the path on each operation.
5. When finished, the application calls `close()` to release the descriptor.

```mermaid
flowchart LR
    N[Path name] --> R[Kernel name resolution]
    R --> O[Open file description / kernel object]
    O --> F[Process file descriptor table]
    F --> H[Integer handle, e.g. fd 3]
    H --> A[read / write / ioctl / close]
```

Names are typically used when opening a resource; handles are used throughout subsequent operations. Depending on OS semantics, a resource can continue to be referenced by its handle even if the original name changes or is deleted.

## 2. Namespaces and Name Resolution

A **namespace** is the scope within which a name is interpreted. A file path does not carry the full identity of an object on its own; the kernel must resolve each component relative to the process's namespace and current working directory or root directory.

For POSIX paths:

- Absolute paths start with `/` and are resolved from the process's root directory.
- Relative paths are resolved from the current working directory or a directory file descriptor when using APIs like `openat()`.
- Each directory component is looked up via a directory entry.
- Symbolic links can redirect resolution to another path.

Two different paths can lead to the same object, for instance through hard links or symbolic links. One path can also point to a different object after a file is replaced or renamed.

On Linux, mount namespaces can cause the same path to display different filesystem trees to different processes. Containers commonly use namespaces to isolate views of the filesystem, PIDs, network, and other resources. Therefore, a pathname only has meaning within the namespace a process is using.

## 3. Identifiers Are Not Handles

An identifier names an object, yet typically does not hold a live reference to that object and does not by itself grant permission to act on it.

Examples:

- **PID:** process identifier within a PID namespace. A PID can be reused after the process terminates.
- **UID/GID:** user and group identifiers used in permission checks; they are not handles to a login session or active user object.
- **Inode number:** inode identifier within a filesystem's scope; inode numbers can be reused after an old object is freed.
- **Port number:** a component of a network endpoint address; knowing a port does not grant permission to access a listening socket.
- **File descriptor:** unlike the identifiers above, it is a local handle in the process's descriptor table.

### Risk of Identifier Reuse

Suppose a program stores PID `4200` to send it a signal several minutes later. The process with PID 4200 may have exited; the operating system may have reassigned that PID to a different process. If the program relies solely on the old PID number, it could act on the wrong process.

This is an **identifier reuse** bug. The remedy is to use a reference mechanism with a more stable lifetime if the OS provides one, or verify identity and state at the moment of the operation.

On modern Linux, `pidfd_open()` can open a file descriptor referencing a specific process. A PIDFD does not make a PID immutable forever; it provides a handle to the process object to avoid confusion from PID reuse in subsequent operations. You can use `poll()` to watch for process exit and matching APIs like `pidfd_send_signal()` to send signals via the handle.

## 4. File Descriptors on Unix/Linux

A **file descriptor (FD)** is a non-negative integer assigned by the kernel to a process when opening a file or creating certain I/O objects. The process passes that number in system calls like `read()`, `write()`, `fstat()`, `fcntl()`, and `close()`.

Three standard descriptors are normally present when a program starts:

| FD | Conventional name | Common purpose |
| ---: | --- | --- |
| `0` | Standard input (`stdin`) | Reads input data. |
| `1` | Standard output (`stdout`) | Writes standard output. |
| `2` | Standard error (`stderr`) | Writes error/diagnostic messages. |

New descriptors are typically allocated from the lowest unused number in the process's table. Consequently, FD `3` has no global meaning; FD `3` in process A and FD `3` in process B can refer to two completely different resources.

File descriptors also do not represent regular files alone. On Unix/Linux, an FD can refer to:

- A regular file or directory.
- A pipe or FIFO.
- A TCP/UDP socket.
- A terminal or device.
- An eventfd, timerfd, signalfd, epoll instance, or other kernel objects.

This is part of the Unix philosophy: many resource types can be operated on through a descriptor-based I/O interface, even though each type still has its own specific system calls or ioctls.

## 5. Three Object Layers Behind a File Descriptor

To understand FDs accurately, distinguish the descriptor in the process, the open file description in the kernel, and the underlying filesystem object.

```mermaid
flowchart TD
    subgraph P[Process A]
        FD3[fd 3]
        FD4[fd 4]
        FDT[File descriptor table]
        FD3 --> FDT
        FD4 --> FDT
    end
    FDT --> OFD[Open file description]
    OFD --> OBJ[Underlying kernel object / inode]
```

### File Descriptor Table

Each process logically has a descriptor table. The table maps FD numbers to corresponding kernel entries. Each entry carries descriptor flags, such as `FD_CLOEXEC`.

Threads within the same process normally share the FD table. On Linux, threads created under the shared-file-table model all observe each other's descriptor open and close operations. Therefore, a `close()` in one thread can affect another thread using the same FD number if the program is not synchronized.

### Open File Description

When `open()` succeeds, the kernel creates an **open file description** (tied to `struct file` on Linux) or references the corresponding open state. It holds shared state for that open instance, such as:

- Current file offset.
- File status flags such as `O_APPEND` or `O_NONBLOCK`.
- Reference to the specific file/socket/pipe object.

Multiple FDs can point to the same open file description, for instance after `dup()` or `fork()`.

### Underlying Object

For regular files, the open file description refers to a filesystem object, typically represented via an inode and related kernel structures. For sockets or pipes, the underlying object has different structures and state. Not every FD has a regular inode.

## 6. File Names, Directory Entries, and Inodes

In Unix-style filesystems, filenames live in directory entries. A directory entry links a name in a directory to an inode or equivalent object. The inode stores metadata such as file type, owner, mode, size, and pointers to data.

An inode can have multiple hard links—meaning multiple directory entry names referencing the same inode. Thus, a filename is not the unique identity of file contents.

```mermaid
flowchart LR
    D1[Directory entry: report.txt] --> I[Inode 81234]
    D2[Directory entry: report-backup.txt] --> I
    I --> DATA[File data blocks]
```

The two names in the example may be two hard links to the same inode. Editing contents through one name changes the data visible through the other name. Removing one name with `unlink()` only deletes that directory entry; the inode and its data are only freed when no hard links remain and no open references still hold the object.

### FDs Remain Usable After Rename or Unlink

On POSIX, if a process has opened a file and the filename is later renamed or unlinked, the open FD still references the opened object. The process can continue reading/writing through the FD according to its active permissions and open state, even though the original path can no longer be reopened.

This is very useful for log rotation: a daemon can continue writing to the old inode through its open FD until closing it, while the log path is recreated so subsequent opens receive a new inode. Administrative tools often need to signal the process to reopen its logs to switch to the new file.

## 7. Opening and Using a File Descriptor

Minimal C example:

```c
#include <fcntl.h>
#include <unistd.h>
#include <stdio.h>

int main(void)
{
    int fd = open("report.txt", O_RDONLY | O_CLOEXEC);
    if (fd == -1) {
        perror("open");
        return 1;
    }

    char buffer[4096];
    ssize_t n = read(fd, buffer, sizeof buffer);
    if (n == -1) {
        perror("read");
        close(fd);
        return 1;
    }

    /* Process the n bytes read. */
    (void)n;

    if (close(fd) == -1) {
        perror("close");
        return 1;
    }
    return 0;
}
```

Key system calls:

- `open()` or `openat()` resolves a name and creates an FD.
- `read()` reads data from the resource referenced by the FD.
- `write()` writes data.
- `lseek()` changes the file offset of the open file description if the resource supports seeking.
- `fstat()` retrieves metadata of the open object without re-resolving the pathname.
- `fcntl()` gets or sets certain descriptor/status flags and performs FD management operations.
- `close()` closes the descriptor in the process's table.

In real programs, `read()` and `write()` can transfer fewer bytes than requested, be interrupted by a signal (`EINTR`), or return an error. Applications need proper read/write loops rather than assuming a single call always completes all data.

## 8. Descriptor Flags and File Status Flags

POSIX distinguishes **file descriptor flags** from **file status flags**.

| Type | Examples | Attached to |
| --- | --- | --- |
| Descriptor flag | `FD_CLOEXEC` | A specific FD entry in the descriptor table. |
| File status flag | `O_APPEND`, `O_NONBLOCK` | The open file description that multiple FDs may share. |

`fcntl(fd, F_GETFD)` and `fcntl(fd, F_SETFD, ...)` operate on descriptor flags. `fcntl(fd, F_GETFL)` and `fcntl(fd, F_SETFL, ...)` operate on file status flags.

If two FDs are created with `dup()` and point to the same open file description, changing a shared status flag is visible through both FDs. However, `FD_CLOEXEC` is a per-descriptor property.

### Close-on-Exec

When a process calls `exec()`, the new program replaces the process image. By default, open FDs are preserved across exec, except those marked with `FD_CLOEXEC`.

If an application forgets to close unnecessary FDs before exec, the child process can inadvertently keep files, sockets, or pipes open. This leaks resources, prevents pipes from receiving EOF, or keeps sockets open longer than expected.

Close-on-exec can be set at open time:

```c
int fd = open("secret.txt", O_RDONLY | O_CLOEXEC);
```

Setting `O_CLOEXEC` directly in `open()` is generally safer than opening first and calling `fcntl()` afterward to set `FD_CLOEXEC`, especially in multithreaded programs that may spawn child processes concurrently. The flag is applied atomically with the open operation, narrowing the race window.

Other FD-creating APIs offer close-on-exec variants, such as `pipe2(O_CLOEXEC)`, `socket(..., SOCK_CLOEXEC)`, and `accept4(..., SOCK_CLOEXEC)` on Linux.

## 9. dup and Sharing Open State

`dup(oldfd)` creates a new descriptor referring to the same open file description as the old descriptor. The two FDs have different numbers yet share the file offset and file status flags.

```c
int fd1 = open("data.bin", O_RDONLY);
int fd2 = dup(fd1);
```

If `read(fd1, buffer, 10)` reads 10 bytes, a subsequent `read(fd2, ...)` typically starts at the new offset after those 10 bytes because both FDs share the open file description.

Conversely, two independent `open()` calls on the same pathname normally create two separate open file descriptions, each with its own file offset, even though they reference the same inode.

### dup2 and I/O Redirection

`dup2(oldfd, newfd)` makes `newfd` refer to the same open file description as `oldfd`. If `newfd` is currently open, it is closed as part of the replacement per `dup2()` semantics. The replacement is performed atomically with respect to `dup2`, avoiding a gap between close and dup in the presence of multiple threads or signal handlers.

Shells use this idea for output redirection:

```text
command > output.txt
```

Conceptually, the shell opens `output.txt`, arranges descriptors so FD 1 points to the new file, and executes the program. The program writes to standard output, yet the bytes go to the file.

Never emulate `dup2()` using `close(newfd); dup(oldfd);` in multithreaded programs because another FD could be allocated into that slot between the two calls.

## 10. fork, exec, and Descriptor Lifetimes

When `fork()` creates a child process, the child receives descriptors matching the parent's descriptors. Descriptors in both processes refer to the same open file descriptions; consequently, file offsets and certain open state are shared.

```mermaid
flowchart TD
    O[Open file description]
    P[Parent fd 3] --> O
    C[Child fd 3 after fork] --> O
    O --> F[Underlying file]
```

After `fork()`:

- Parent and child have separate per-process descriptor tables.
- Corresponding entries hold references to the same open file descriptions.
- A `read()` in the parent can advance the offset observed by the child through its corresponding FD, and vice versa.
- A `close()` in one process only closes that process's descriptor; the open file description stays alive while other references remain.

After `exec()`:

- The program image is replaced.
- FDs without `FD_CLOEXEC` remain open.
- FDs with close-on-exec are closed automatically.

This model powers shell pipelines and worker-spawning parents, but requires closing unused pipe ends in both parent and child. If one process keeps an extra write-end open, the reader may never receive EOF even after the real writer finishes.

## 11. File Descriptors vs. C stdio FILE*

In C, `FILE *` is a standard library stream object, usually with a user-space buffer. A file descriptor is an integer managed by the kernel.

| Concept | Example | Managing layer |
| --- | --- | --- |
| File descriptor | `int fd = open(...)` | Kernel interface via system calls. |
| C stream | `FILE *fp = fopen(...)` | C standard library, typically wrapping an FD on Unix. |

Related functions:

- `fopen()` opens a stream using the stdio interface.
- `fread()` and `fwrite()` read/write through the stream's buffer.
- `fclose()` closes the stream and usually closes the underlying FD.
- `fileno(fp)` retrieves the stream's FD on POSIX systems.
- `fdopen(fd, mode)` creates a stream wrapping an existing FD; the stream assumes ownership of that FD and `fclose()` will close it.

Do not mix stdio operations and raw `read()`/`write()` system calls on the same open file description without managing synchronization and buffering. Stdio buffering can make the observed read/write order differ from expectations.

## 12. Handles on Windows

Windows provides many APIs using the **`HANDLE`** type to reference kernel objects. Examples:

- `CreateFile()` opens a file, device, or certain I/O endpoints and returns a handle.
- `ReadFile()` and `WriteFile()` operate on compatible handles.
- `CreateProcess()` can return a process handle and a thread handle.
- `CreateEvent()` creates an event object and returns a handle.
- `CreateMutex()` creates a mutex object and returns a handle.
- `CloseHandle()` closes a valid handle belonging to the API family managed by this function.

Example opening and closing a file:

```c
#include <windows.h>
#include <stdio.h>

int main(void)
{
    HANDLE h = CreateFileW(
        L"report.txt",
        GENERIC_READ,
        FILE_SHARE_READ,
        NULL,
        OPEN_EXISTING,
        FILE_ATTRIBUTE_NORMAL,
        NULL
    );

    if (h == INVALID_HANDLE_VALUE) {
        printf("CreateFileW failed: %lu\n", GetLastError());
        return 1;
    }

    char buffer[4096];
    DWORD bytes_read = 0;
    if (!ReadFile(h, buffer, sizeof buffer, &bytes_read, NULL)) {
        printf("ReadFile failed: %lu\n", GetLastError());
        CloseHandle(h);
        return 1;
    }

    if (!CloseHandle(h)) {
        printf("CloseHandle failed: %lu\n", GetLastError());
        return 1;
    }
    return 0;
}
```

`CreateFileW()` returns `INVALID_HANDLE_VALUE` on failure, not `NULL`. Not every Windows API uses the same failure sentinel; always check the contract of the specific API.

## 13. Windows Handle Table, Kernel Objects, and Access Rights

A `HANDLE` value is opaque to applications. Windows interprets it through the process's handle table to locate the kernel object and the access rights associated with that handle.

When opening or creating an object, the application requests appropriate permissions. For example, a file handle may be opened with `GENERIC_READ`, `GENERIC_WRITE`, or more granular rights. A process handle carries rights such as querying info or terminating the process; merely knowing a PID does not grant these rights.

A kernel object can be referenced by multiple handles. When a handle is closed, its corresponding reference is released; the system reclaims the object once no references remain and other lifecycle conditions end.

`DuplicateHandle()` can create a new handle referencing the same kernel object, potentially adjusting access rights per API and security rules. A handle can also be inherited across `CreateProcess()` if configured to allow inheritance. Therefore, explicitly manage which handles are passed to child processes.

Windows also has named kernel objects such as named events or named mutexes. Names allow processes to look up the same object in the appropriate namespace; once opened, each process receives its own handle to operate on it.

## 14. Comparing POSIX File Descriptors and Windows HANDLEs

| Aspect | POSIX/Unix file descriptor | Windows HANDLE |
| --- | --- | --- |
| Value type | Non-negative integer | Opaque API-defined type |
| Scope | Process descriptor table | Process handle table |
| Resources | Files, sockets, pipes, devices, and many I/O objects | Files, processes, threads, events, mutexes, pipes, and other kernel objects |
| Creation/opening | `open()`, `socket()`, `pipe()`, etc. | `CreateFile()`, `CreateEvent()`, `CreateProcess()`, etc. |
| Closing | `close(fd)` | `CloseHandle(handle)` for matching handle types |
| Duplication/transfer | `dup()`, `fork()`, Unix domain socket `SCM_RIGHTS` | `DuplicateHandle()`, handle inheritance |
| Close-on-exec/inherit | `FD_CLOEXEC` | Inherit flag and inherited handle list at process creation |
| Shared state | Multiple FDs can share an open file description | Multiple handles can reference the same kernel object; semantics depend on object/API |

The two operating systems differ in APIs and internal models, yet share the core idea: a process holds a kernel-managed handle value to operate on an open resource.

## 15. Passing Handles Between Processes

One process may need to hand an already-open resource to another process. Passing a handle is often safer and more efficient than passing a name and asking the receiving process to reopen it, especially when the resource has no name or namespaces differ.

### POSIX: Passing FDs via Unix Domain Sockets

On Linux/Unix, Unix domain sockets support sending descriptors via ancillary data with `SCM_RIGHTS`. The receiver gets a new FD in its own descriptor table pointing to the same open file description or transferred object per system semantics.

Use cases:

- A supervisor process opens logs/config and passes FDs to workers.
- A server opens a listening socket and passes the socket to a worker process.
- A privileged process opens a file, then passes the open FD to a less-privileged process.

Passing an FD is not the same as sending an integer over TCP. A descriptor is a kernel reference that must be transferred through an OS-supported IPC mechanism; sending the string `"3"` to another process does not make the sender's FD 3 refer to the same resource as FD 3 in the receiver.

### Windows: DuplicateHandle and Inheritance

Windows supports `DuplicateHandle()` to create a handle referencing an object in a target process. When creating a process, an application can also configure handle inheritance for handles marked inheritable.

Before passing a handle, determine:

- Which rights on the object does the receiving process need?
- Should the handle be allowed to be inherited or duplicated?
- Who is responsible for closing the handle after use?
- Should rights be restricted to avoid over-privileging?

## 16. Handles as Authorized References

A handle often carries more meaning than a pure identifier. It references an already-open object and can be bound to access permissions checked by the kernel at open or creation time.

For example, if a service opens a file read-only and passes the FD to a worker, the worker can read via the FD without needing permission to resolve the original pathname. This is a form of **capability-like reference**: holding the handle permits operations within the scope of permissions bound to that handle.

However, not every handle should be equated with full capability-based security. Access checks may still involve credentials, namespaces, additional kernel checks, and security policies. Some handles are merely object references; some APIs allow requesting broader rights upon opening.

### Permissions Checked at Open Time

For POSIX files, the kernel checks permissions when resolving the pathname and creating the FD. Afterward, the FD represents an open state with the chosen access mode, such as `O_RDONLY` or `O_RDWR`. Even if the filename is renamed or deleted, the FD remains usable under that open state.

This has security implications: a process can pass an FD to another process to delegate already-opened access. Controlling IPC and handle-passing permissions is therefore just as important as controlling pathname permissions.

## 17. Race Conditions from Closing and Reusing Descriptors

FDs are integers that can be reused once closed. For example:

1. Thread A holds FD `7` for a socket.
2. Thread B calls `close(7)`.
3. Another `open()` call reallocates number `7` to a new file.
4. Thread A calls `write(7, ...)` and accidentally writes to the new file instead of the old socket.

This is a form of **stale descriptor race**. The cause is reusing an FD number after ownership/lifetime has changed.

Mitigations:

- Clearly define which thread or component owns an FD.
- Synchronize closing with all operations currently using the FD.
- Do not cache FDs beyond the resource's lifetime.
- Use resource-management structures with explicit ownership.
- Avoid closing an FD from another thread without a synchronization protocol.

On Linux, when `close()` returns an error, the descriptor has usually already been freed early in the call. Never blindly retry `close(fd)` after an error because the FD number may have already been reallocated to a different resource. Error handling for close must match OS and application semantics.

## 18. Resource Leaks and Lifecycle Management

Every open handle typically consumes kernel resources: a descriptor table entry, object reference, socket state, pipe buffer, or related kernel memory. If an application keeps opening without closing, it may encounter:

- `EMFILE`: process exceeds its file descriptor limit.
- `ENFILE`: system exceeds the global file table limit on some Unix systems.
- Exhausted sockets or connection pools.
- Pipes failing to deliver EOF because a write-end FD remains open.
- Unlinked files not releasing storage space because an open reference remains.
- Kernel objects or memory not being reclaimed on time.

### Management Principles

1. Close handles on every exit path, including error paths.
2. Use RAII in C++ or wrappers with destructors for automatic closing.
3. In C, consolidate cleanup paths or use helpers to avoid missing `close()`.
4. Set close-on-exec on FDs that should not cross exec.
5. Do not duplicate handles unnecessarily; when duplicating, define who closes which copy.
6. Monitor open FD/handle counts using OS tools.

Example FD inspection on Linux:

```bash
ls -l /proc/<pid>/fd
cat /proc/<pid>/limits
ulimit -n
```

`/proc/<pid>/fd` lists a process's descriptors and their targets, permissions permitting. `ulimit -n` shows the current shell's FD limit, not necessarily the limit of every process.

## 19. openat and Directory FDs: Operating Relative to an Open Directory

`openat(dirfd, path, flags, ...)` resolves relative paths from a directory FD rather than relying on the current working directory. This helps programs managing directory trees or handling user-supplied filenames.

Example:

```c
int dirfd = open("/srv/data", O_RDONLY | O_DIRECTORY | O_CLOEXEC);
if (dirfd == -1) {
    /* handle error */
}

int filefd = openat(dirfd, "report.txt", O_RDONLY | O_CLOEXEC);
if (filefd == -1) {
    /* handle error */
}

close(filefd);
close(dirfd);
```

A directory FD holds a reference to the opened directory. Even if the current working directory changes or the directory is renamed, the program can still operate relative to that directory FD.

### Reducing Path Traversal and TOCTOU Risks

If a program checks a pathname and then reopens that pathname later, the object at the path could be swapped between the two operations. This is a **time-of-check to time-of-use (TOCTOU)** vulnerability.

Directory-FD APIs like `openat()` anchor resolution to an already-open directory. On Linux, `openat2()` adds resolve flags such as restricting traversal outside the directory tree or disallowing symlinks under specific policies. Choose flags carefully for your security goal; using `openat()` alone does not automatically eliminate all path traversal.

## 20. Process Identifiers and pidfd

A PID is a convenient identifier for administrative commands such as `ps`, `kill`, or process monitoring. However, PIDs can be reused, and checking a PID before acting on it later can introduce races.

Linux provides pidfd to hold a reference to a specific process:

```c
int pfd = pidfd_open(pid, 0);
if (pfd == -1) {
    /* handle error */
}

/* Can poll pfd to detect when the process exits. */
close(pfd);
```

This example only illustrates the concept; check kernel support, permissions, and specific errors. A pidfd works with poll/epoll to monitor process lifetime and with corresponding APIs to send signals. Holding a pidfd gives the application a stable reference to the opened process, avoiding hitting a new process merely because an old PID number was reused.

PIDs remain useful for display and initial lookup; pidfds provide a handle with clearer lifetime guarantees for operations needing protection against PID reuse.

## 21. Common Mistakes When Using Handles and Descriptors

- **Using another process's FD:** an FD number only has meaning within the owning process's descriptor table; use proper IPC to pass descriptors.
- **Forgetting close:** causes resource leaks, keeps sockets/pipes open, or holds unlinked files alive.
- **Closing too early:** another thread may still be using the descriptor; synchronize lifetimes.
- **Reusing a stale FD:** the FD number may be reassigned to another resource after close.
- **Forgetting CLOEXEC:** child processes may unintentionally inherit sensitive sockets, pipes, or files.
- **Confusing `dup()` with independent opens:** two FDs from `dup()` share an open file description and file offset.
- **Confusing inode numbers with filenames:** multiple names can point to the same inode; inode numbers can also be reused.
- **Confusing PIDs with handles:** a PID is a reusable identifier; pidfds or process handles provide more stable references.
- **Confusing C `FILE *` with FDs:** streams have user-space buffers and separate lifecycles; `fclose()` usually closes the underlying FD.
- **Checking the wrong API error sentinel:** `open()` returns `-1`; `CreateFileW()` returns `INVALID_HANDLE_VALUE`; other Windows APIs may use `NULL` or distinct error codes.

## 22. Troubleshooting Process for Handle Issues

When a program reports I/O errors, exhausts descriptors, or fails to release resources, check in this order:

1. Identify the process/thread owning the resource and the active namespace.
2. Note which API issued the handle/FD and check error values per the API contract.
3. Inspect the underlying object via `fstat()`, `/proc/<pid>/fd`, OS tools, or matching APIs.
4. Check whether the handle was duplicated, inherited across fork/exec, or passed over IPC.
5. Check `FD_CLOEXEC`, handle inheritance settings, and granted access rights.
6. Audit every code path that can close the handle; verify no thread uses it after close.
7. Track open handle counts over time to spot leaks.
8. Check per-process and system-wide limits.
9. For PID reuse bugs, consider pidfd or process handles instead of storing raw PIDs long-term.
10. For path races, consider directory FDs and constrained path-resolution APIs.

Do not merely raise FD limits to mask a resource leak. Find where handles are not closed, duplicated needlessly, or retained longer than expected.

## 23. Self-Check Exercises

### Exercise 1: Name or Handle?

An application has the string `/data/report.txt` and the integer `5` returned from `open()`. Which value is a name, and which is a file descriptor?

**Solution:** `/data/report.txt` is a pathname; `5` is a file descriptor in the current process's table.

### Exercise 2: Two FDs After dup

An application calls `fd2 = dup(fd1)` and then reads 10 bytes via `fd1`. Where does the next read via `fd2` start?

**Solution:** It normally starts right after those 10 bytes because both FDs share the same open file description and file offset.

### Exercise 3: Two Open Calls

Do two independent `open()` calls on the same pathname necessarily share a file offset?

**Solution:** No. Each open typically creates its own open file description, so offsets are independent even when referencing the same inode.

### Exercise 4: fork and Pipe EOF

A parent creates a pipe and forks a child. The child closes the write end, but the parent forgets to close its own copy of the write end. Why might the reader not receive EOF?

**Solution:** EOF only occurs once every reference to the pipe's write end is closed. Because the parent still holds the write end open, the kernel does not signal EOF to the reader.

### Exercise 5: PID Reuse

A service stores a worker's PID and sends it a signal after a long interval. What is the risk?

**Solution:** The old worker may have terminated and its PID may have been reassigned to another process. Using a pidfd or appropriate process handle provides a more stable reference.

### Exercise 6: Close-on-Exec

A server opens a listening socket and spawns a worker using `exec()`. If the socket lacks `FD_CLOEXEC`, what can happen?

**Solution:** The worker can inherit the socket unintentionally, keeping the resource open and altering the socket's lifecycle. Use `SOCK_CLOEXEC` or set close-on-exec atomically upon creating the FD if the worker does not need it.

## Key Takeaways

- Names are resolved via namespaces; identifiers distinguish/look up objects; handles are OS-managed references to open resources.
- A POSIX file descriptor is an integer local to a process's table; the same number in two processes does not necessarily point to the same resource.
- File descriptor table entries, open file descriptions, and underlying objects are distinct layers.
- `dup()` and `fork()` can produce multiple FDs referring to the same open file description; file offsets and file status flags are shared.
- Two independent `open()` calls normally have separate open file descriptions and file offsets, even for the same pathname/inode.
- `FD_CLOEXEC` prevents descriptors from surviving `exec()`; use `O_CLOEXEC` or equivalent flags to avoid races when creating FDs.
- Windows uses opaque `HANDLE` values, handle tables, and access rights; close them with the matching API such as `CloseHandle()`.
- PIDs, inode numbers, and other identifiers can be reused; pidfd is an example handle providing a more stable process reference.
- Handles can be duplicated or passed between processes; passing a handle also transfers access capability, so restrict permissions appropriately.
- Manage ownership and lifetimes explicitly to avoid stale handles, double closes, descriptor reuse races, and resource leaks.
