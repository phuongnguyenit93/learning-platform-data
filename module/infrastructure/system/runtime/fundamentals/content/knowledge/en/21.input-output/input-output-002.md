# File Descriptors, Handles, and I/O Resource Identifiers

When a program reads a file, sends data over a socket, receives signals from a pipe, or controls a device, it needs a way to reference the open I/O resource. Many systems use a value such as a **file descriptor** or an opaque token called a **handle**. Higher-level APIs may wrap them inside a stream, channel, connection, or resource object.

Several concepts are commonly confused:

- **Resource name:** a way to request finding a resource, such as a path, URI, or device name.
- **Identifier:** a value identifying an entity within a scope, such as a file ID or connection ID.
- **Handle:** an active token for operating on an opened or authorized resource.
- **File descriptor (FD):** a form of integer handle, typically an index into a process's descriptor table on POSIX systems.
- **I/O object:** the actual object managed by the operating system, runtime, or subsystem, such as a file, socket, pipe, device, or event.

A handle usually has meaning only within the scope of the process or runtime that issued it and only for a bounded lifetime. It is not a persistent identifier meant to be saved to a database and reused after a restart.

This lesson belongs to **RUNTIME_FUNDAMENTALS — Understanding Runtime Independent of Programming Language**. Runtime here means the runtime of programs and software in general, not specific to a single language. Concepts are presented at the system level: POSIX file descriptors, Windows handles, runtime wrappers, I/O operations, and resource lifecycles.

## 1. Why Does a Program Need Handles for I/O Resources?

A program generally does not manipulate internal kernel or device structures directly. Instead, it asks the system to open or create a resource and receives a representative value to use in subsequent operations.

A typical file-reading workflow:

1. Select the resource by path or identifier.
2. Ask the operating system to open the file with the needed permissions.
3. Receive a file descriptor or handle.
4. Use the handle to read data, query status, or perform other operations.
5. Close the handle when the resource is no longer needed.

~~~mermaid
flowchart LR
    A["Resource name<br/>path / URI"] --> B["Open / create request"]
    B --> C["OS or runtime<br/>issues handle"]
    C --> D["Read / write / control"]
    D --> E["Close / release"]
~~~

Handles allow APIs to reference an already opened resource without repeatedly passing the filename or all internal metadata on every operation.

One process can open the same file multiple times and receive different handles. Conversely, multiple handles can reference the same open object or shared resource. Therefore, identity or ownership cannot be deduced merely by inspecting a handle's numeric value.

## 2. Distinguishing Names, Identifiers, and Handles

These three concepts answer different questions.

| Concept | Question Answered | Examples | Lifecycle |
| --- | --- | --- | --- |
| **Resource name** | Which resource do we want to find or open? | /var/log/app.log, URI, device name | May persist long-term, though name resolution can change |
| **Resource identifier** | Which entity within the data domain? | File ID, database record ID, connection ID | Follows the system's identifier domain |
| **Handle / descriptor** | Which open instance or access grant are we operating through? | FD 7, OS handle, runtime token | Usually tied to process/runtime and invalidated on close |
| **Memory address** | Where is the data currently located in the address space? | Pointer to a buffer | Meaningful within a specific address space and lifetime |

For example, the path `/data/report.bin` is a name used to request opening a file. The filesystem resolves that name to a file object. The process receives FD 7 to operate on that open instance. Meanwhile, the buffer holding data read into RAM has its own memory address.

~~~mermaid
flowchart TD
    N["Resource name<br/>/data/report.bin"]
    I["Lookup / resolution"]
    O["File object / open instance"]
    H["Process descriptor table<br/>FD 7"]
    B["Buffer in RAM<br/>separate address"]
    N --> I --> O
    O --> H
    H -->|"read"| B
~~~

FD 7 is not the filename, inode, buffer address, or an ID usable directly by another process.

## 3. File Descriptors on POSIX Systems

On POSIX systems, a **file descriptor** is typically a non-negative integer that a process uses to reference an entry in its own file descriptor table.

When opening a file succeeds, the system returns a descriptor. APIs for reading, writing, querying, or closing accept that descriptor to identify the resource.

~~~text
fd = open("/data/report.bin", READ_ONLY)

if fd is valid:
    bytes = read(fd, buffer, buffer_size)
    close(fd)
~~~

An FD does not contain all file state itself. It is an index in the process's table, mapping to an object that manages the open resource instance.

A descriptor can represent many kinds of resources:

- Regular files or directories.
- Sockets.
- Pipes or FIFOs.
- Devices.
- Certain kernel objects that support reading/writing or event waiting.

Thus, having "file" in the name "file descriptor" does not mean descriptors only represent files on disk.

## 4. Descriptor Tables and Open File Descriptions

An important POSIX model distinguishes the **descriptor entry** from the **open file description**.

- A descriptor entry belongs to a process's descriptor table. It holds descriptor-specific flags and references an open file description.
- An open file description represents the kernel-managed state of an open resource instance. It may hold the current file offset and file status flags.
- The open file description links to the underlying file, pipe, socket, or backing object.

~~~mermaid
flowchart TD
    subgraph P["Process A: descriptor table"]
        F3["FD 3"]
        F8["FD 8"]
    end
    F3 --> OF["Open file description"]
    F8 --> OF
    OF --> K["Kernel file / I/O object"]
~~~

Two descriptors can reference the same open file description. When they do, they can share the file offset and certain open state. Closing one descriptor does not necessarily destroy the open file description if other descriptors or references remain.

This model explains why duplicated descriptors can share the current read position, whereas reopening the same path typically creates a separate open file description.

## 5. Descriptor Numbers Can Be Reused

An FD is usually a small integer allocated from the descriptor table. Once a descriptor is closed, that numeric value can be reassigned to a different resource.

~~~text
fd = open("first.dat")       # might receive 5
close(fd)                    # FD 5 is freed

other = open("second.dat")   # might receive 5 again
~~~

If a program keeps an old copy of the number 5 and uses it after closing, it can accidentally operate on the new resource that just received FD 5. This is a **stale descriptor** bug.

Never validate an FD merely by comparing its integer value against a previously saved value. Ownership and lifetime must be managed so the descriptor remains valid during operations.

With higher-level APIs, a wrapper can mark a handle as closed and reject subsequent operations. However, if the raw integer is copied outside the wrapper, controlling stale descriptors becomes much harder.

## 6. Windows HANDLE: Opaque Token to a System Object

Windows uses the **HANDLE** concept for many kinds of resources. A handle is typically an opaque value issued by the operating system and used to look up an entry in a handle table or equivalent management mechanism.

Handles can refer to files or directories, processes or threads, events, mutexes, semaphores, registry keys, jobs, sections, and several other kernel objects.

Never treat a HANDLE as a pointer to a kernel structure. The handle value is an API-contract token; the actual structure is managed by the operating system and may change.

~~~mermaid
flowchart TD
    A["Process"]
    A --> T["Handle table"]
    T --> H1["Handle value A"]
    T --> H2["Handle value B"]
    H1 --> O1["Kernel object"]
    H2 --> O2["Kernel object"]
~~~

A single process can hold multiple handles to the same kernel object. Access rights and inheritance/duplication behavior depend on the object type and the API used to create the handle.

Some APIs use pseudo-handles or special sentinel values; not every handle is closed using the same generic function. Always use the designated cleanup API specified for the resource type.

## 7. Comparing POSIX File Descriptors and Windows Handles

| Criterion | POSIX File Descriptor | Windows HANDLE |
| --- | --- | --- |
| Typical representation | Non-negative integer | Opaque value, usually architecture-sized |
| Scope | Process descriptor table | Handle table or API-managed scope |
| Resources | Files, sockets, pipes, devices, and many I/O objects | Files, processes, threads, events, mutexes, registry keys, and many kernel objects |
| Duplication | Operations exist to duplicate descriptors | APIs exist to duplicate handles with specified access rights |
| Inheritance | Rules via fork/exec and close-on-exec | Rules via handle inheritance and process creation |
| Cleanup | Usually closed with descriptor close | Uses the close API appropriate for the handle type; not all types share one API |
| Is the value persistent? | No; can be reused | No; can be reused and is process-dependent |

Some runtimes provide common abstractions such as stream or file objects to hide platform differences. However, abstractions do not eliminate differences in ownership, inheritance, async I/O, and cleanup.

## 8. Standard Input, Output, and Error

On POSIX, three descriptors are conventionally reserved for standard streams:

- FD 0: standard input.
- FD 1: standard output.
- FD 2: standard error.

Programs can read from input, write results to output, and write diagnostics to error. These descriptors can be redirected by the shell or parent process to files, pipes, or sockets.

~~~mermaid
flowchart LR
    I["Terminal / pipe / file"] -->|"FD 0"| P["Process"]
    P -->|"FD 1"| O["Terminal / pipe / file"]
    P -->|"FD 2"| E["Terminal / log / file"]
~~~

For instance, a shell can connect one program's output to another program's input. The process does not need to know whether data goes to a terminal or a pipe; it simply operates on the provided descriptors.

Windows provides corresponding standard handles for input, output, and error in console process environments, though the representation and APIs differ from POSIX FDs.

## 9. Duplicating Handles/Descriptors vs. Reopening Resources

Duplicating creates an additional access reference to an already open resource. Reopening asks the system to resolve the name and open the resource anew.

On POSIX, `dup` creates a new descriptor pointing to the same open file description. Consequently, duplicated descriptors typically share the file offset and file status flags belonging to that open file description.

~~~text
fd_a = open("log.txt")
fd_b = duplicate(fd_a)

read(fd_a, buffer_a, 10)
read(fd_b, buffer_b, 10)
~~~

In this model, a read through FD A advances the offset observed by a read through FD B, because both reference the same open file description.

Calling open a second time on the same path generally creates a new open file description with its own offset, even though both open calls point to the same underlying file object.

On Windows, `DuplicateHandle` creates a new handle referring to the same kernel object according to API semantics. For file objects, certain state such as the file pointer can be shared across duplicated handles; consult the specific API documentation.

## 10. Descriptor Flags and File Status Flags

On POSIX, distinguish flags belonging to the descriptor from flags belonging to the open file description.

- **Descriptor flags** are attached to a specific descriptor entry, such as close-on-exec.
- **File status flags** are attached to the open file description, such as nonblocking or append mode per API rules.

When duplicating a descriptor, some descriptor flags may not be copied as a user might expect, whereas file status flags are shared because they belong to the same open file description. Always check the contract of the duplication operation and flag-setting APIs.

On Windows, access rights and flags are specified when creating or duplicating handles according to Windows-specific rules. Do not project the POSIX flag model onto Windows HANDLEs.

## 11. Handle Inheritance Across Processes

A child process can receive certain resources from its parent process. This is useful for passing standard streams, pipe endpoints, or handles needed by the child process.

On POSIX, descriptors are typically inherited across `fork`; upon `exec`, descriptors may remain open or close automatically depending on close-on-exec. If one end of a pipe is accidentally left open in a child process, the reading process may never see end-of-file because a writer descriptor remains open.

On Windows, handle inheritance depends on inheritable attributes and process-creation options. Ensure the child receives only the handles it actually needs.

~~~mermaid
flowchart TD
    P["Parent process"]
    P -->|"inherit selected handles"| C["Child process"]
    P --> H1["Pipe read endpoint"]
    P --> H2["Pipe write endpoint"]
    C -->|"receives only selected handle"| H2
~~~

Accidental handle inheritance can cause pipes never to signal EOF, keep files/sockets open after the parent closes them, leak broader permissions than intended, or retain resources across generations of processes.

Configure inheritance explicitly and close unneeded handles promptly in each process.

## 12. Transferring Descriptors or Handles Between Processes

A handle belonging to one process's table cannot be used directly in another process by default. Transferring access requires an explicitly supported mechanism.

Approaches include:

- **Inheritance:** passing handles when creating a child process per OS rules.
- **Duplicating into another process:** asking the OS to create a corresponding handle in the target process.
- **Descriptor passing:** on some POSIX systems, sending descriptors over a Unix domain socket via ancillary data.
- **Shared memory:** two processes map the same memory region and exchange handles/offsets via a protocol.
- **Resource identifier:** sending an ID or name; the receiving process opens the resource itself if authorized.

Sending the numeric FD string over a socket does not transfer the descriptor. Sending the text `"7"` sends only text data; the receiving process might have its own FD 7 pointing to a completely different resource.

## 13. Is a Handle a Capability to a Resource or Just an Identifier?

In some designs, a handle not only identifies a resource but also represents granted access rights. It can be viewed as a **capability** within the API scope: whoever holds a valid handle can perform a permitted set of operations.

However, not every identifier is a capability:

- A file ID may only identify a file; opening it still requires permission checks.
- A path is a name to resolve; knowing a path does not grant access.
- A handle opened with read-only access may not allow writing.
- A process-local FD works only through the owning process's descriptor table.
- An application token may act as an identifier, credential, or capability depending on the security design.

Do not treat a handle as a universal secret sufficient for user authentication across systems. A handle's privileges depend on OS/runtime mechanisms, process scope, and API policy.

## 14. Access Modes and the Principle of Least Privilege

When opening a resource, a program typically requests a set of rights: read, write, read/write, execute, or control. The system may enforce permissions based on user, group, ACL, capabilities, namespaces, or custom policies.

Least privilege principles:

- Request only the permissions required for the task.
- Do not open a file for writing if only reading is needed.
- Do not let child processes inherit sensitive handles unnecessarily.
- Do not hold handles longer than needed.
- Close or revoke access when work finishes.
- Validate names/IDs from untrusted inputs before opening.
- Avoid using one broad-privilege handle across all subsystems when permissions can be separated.

An already-open handle may continue allowing access according to the permissions granted at open time, depending on OS semantics. Thus, changing permissions on a resource name does not necessarily affect all existing handles in the same way.

## 15. Handle Lifetime and Ownership

A valid handle can be used only while it remains open and within permitted scope. There must be a clear owner responsible for closing or releasing it.

Common ownership models:

- **Single owner:** one component is responsible for closing.
- **Shared ownership:** multiple components hold references; the resource closes when the last reference is released per the mechanism.
- **Borrowed handle:** another component borrows it temporarily and must not close it.
- **Transferred ownership:** management responsibility moves to the receiving component.
- **Scoped ownership:** the handle closes when a scope or operation ends.

~~~mermaid
flowchart TD
    A["Open resource"]
    A --> B["Owner holds handle"]
    B --> C["Use in operation"]
    C --> D{"Still needed?"}
    D -->|"Yes"| C
    D -->|"No"| E["Close / release"]
    E --> F["Handle becomes invalid"]
~~~

A common bug occurs when two components both believe they own the handle. The first closes it while the second is still using it; or neither closes it because each assumes the other is responsible.

API contracts must clearly state which functions take ownership, which only borrow, and who must perform cleanup.

## 16. Close Does Not Necessarily Mean Data Is Durable

Closing a handle usually releases the process's reference to the resource. For files, however, data may still reside in runtime buffers, the page cache, or device caches.

Distinguish among:

- **Flush user-space buffer:** push data from library/runtime buffers down to the OS layer.
- **Close descriptor/handle:** end an access session or drop a reference.
- **Sync/durable flush:** ask the system to persist data to the durability level defined by the API and platform.
- **Commit transaction:** finalize changes according to database or storage engine semantics.

~~~mermaid
flowchart LR
    A["Application buffer"] -->|"flush"| B["OS / kernel cache"]
    B -->|"writeback"| C["Storage device"]
    A -->|"close handle"| D["Release process reference"]
    D -.->|"does not prove durability"| C
~~~

A successful close is not universal proof that data is durably stored on the device. If durability is required, use appropriate flush/sync/transaction mechanisms and understand platform guarantees.

## 17. File Descriptors and Stream Wrappers

Runtimes or libraries often provide higher-level abstractions such as streams, readers, writers, or file objects. A wrapper can add buffering, text encoding, format parsing, line-based reading, error conversion, async APIs, and automatic cleanup.

A stream wrapper may own the underlying FD/handle, or only borrow it. When closing the wrapper, the underlying handle may also be closed per contract; some wrappers offer a leave-open option to keep the underlying resource open.

~~~text
raw_handle = open_resource()
stream = create_buffered_stream(raw_handle, owns_handle = true)

read_lines(stream)
close(stream)  # may also close raw_handle
~~~

If two wrappers both believe they own the same handle, a double-close can happen. If neither believes it owns the handle, the handle can leak. Wrapper ownership must be explicitly documented in the API.

## 18. Blocking and Non-Blocking I/O

Handles can be configured or used in blocking or non-blocking modes depending on the resource type and API.

- **Blocking I/O:** operations can wait until data is ready, buffer space is available, or completion conditions are met.
- **Non-blocking I/O:** operations return early if they cannot proceed immediately, usually reporting a retry or wait-for-event status.
- **Timeout-based I/O:** operations wait up to a specified duration.
- **Asynchronous I/O:** the application initiates an operation and receives completion later via a callback, future, event, or completion queue.

Non-blocking does not mean asynchronous. Non-blocking usually describes the behavior of an I/O call when not ready; asynchronous describes how an operation is initiated and reports completion without the caller waiting synchronously within the call.

## 19. Readiness Notification and Completion Notification

Some APIs report **readiness**: the resource can be read from or written to without blocking at the moment of check. The application then issues the I/O call itself.

Some APIs report **completion**: the application submits an operation, and the system reports when that operation has succeeded or failed.

| Model | System Notification | What the Application Does Next |
| --- | --- | --- |
| Readiness | Socket/file descriptor is ready for an operation | Call read/write and process the result |
| Completion | Operation has completed or failed | Collect byte count, status, and process the result |
| Blocking call | Call returns once a result or error is ready | Continue immediately on the calling thread |
| Async future/callback | Completion is delivered through another mechanism | Await, run callback, or dequeue result |

On POSIX, mechanisms such as poll/epoll/kqueue are commonly used in the readiness model for many I/O types. Windows I/O completion ports are an example of the completion model. These are platform examples, not two directly interchangeable concepts in all scenarios.

### 19.1. Buffer Lifetime in Async I/O

When submitting an asynchronous operation, the buffer and context associated with the operation may need to remain alive until completion is reported. Do not free or reuse the buffer prematurely.

An async operation typically needs to manage the resource handle, buffer or data region, operation ID/context, cancellation token or cancellation state, completion callback/queue, and cleanup rules upon completion or error.

Closing a handle does not necessarily cancel all pending operations safely. Semantics depend on the API; determine how to cancel, drain completions, and clean up buffers.

## 20. Closing a Handle While I/O Is In Flight

This is a classic source of lifetime bugs. One thread might be using an FD/handle while another thread closes it. If the descriptor value is reused, subsequent operations can accidentally target a different resource.

Strategies:

- Use unidirectional ownership so only one component is allowed to close.
- Use reference counts/leases for each in-flight operation.
- Stop accepting new operations before closing.
- Cancel or wait for pending operations per the API contract.
- Drain completions and callbacks before freeing context.
- Use a state machine for the lifecycle: open → closing → closed.
- Do not retain raw descriptors after a wrapper has closed.

~~~mermaid
stateDiagram-v2
    [*] --> Open
    Open --> Closing: Stop accepting new I/O
    Closing --> Draining: Cancel or wait for in-flight I/O
    Draining --> Closed: No operations still holding resource
    Closed --> [*]
~~~

A close operation can fail or have different semantics depending on the resource. Do not blindly retry closing the same FD number if the descriptor might already have been freed and reused.

## 21. Pipes, Sockets, and Devices Also Use Handles

Handles are not solely for regular files.

- **Pipe:** one read end and one write end; endpoint lifetimes govern EOF and broken-pipe behavior.
- **Socket:** handle represents a communication endpoint; requires managing connect, read/write, shutdown, and close.
- **Device:** handle can grant device control permissions and issue device-specific commands.
- **Event/notification object:** handle allows waiting on or signaling synchronization events.
- **Process/thread:** some OSes provide handles to query status or perform management operations.
- **Directory:** handle can be used for enumeration or directory-relative operations.

Supported APIs and operations depend on the object type. Not every handle supports file-like read/write.

## 22. Resource IDs and Handles in Distributed Systems

In distributed systems, services usually exchange resource IDs, URIs, or tokens rather than OS handles. For example, a service sends an object ID so another service can query a database or object storage.

A resource ID can persist across restarts, but holding it does not automatically grant the recipient access rights. Services still require authorization, tenant scoping, expiry, and state validation.

A URL may locate a resource and embed a temporary credential, yet not every URI should be treated as a safe capability. Signed tokens or capability URLs must be protected like credentials.

You cannot send a Windows HANDLE or POSIX FD over the network as a number and use it directly on another machine. Sharing resources across boundaries requires a supported protocol, such as local IPC descriptor transfer, shared storage, or a service API.

## 23. Security: Do Not Trust Handles, IDs, or Paths from Untrusted Sources

Inputs such as paths, resource IDs, or tokens can be forged, expired, or point to resources outside the permitted scope.

Check:

- Is the caller authorized to open or operate on the resource?
- Can the path escape the intended root directory via parent-directory segments, symbolic links, or mounts?
- Does the resource ID belong to the correct tenant or namespace?
- Was the handle issued by a trusted API and is it still valid?
- Do the handle's permissions exceed what is needed?
- Can child processes inherit unnecessary permissions?
- Is there a TOCTOU race between name validation and opening?
- Can handle-relative operations be used to stay anchored to the opened object?

Checking a path and then opening it in a separate operation can suffer from a race condition if the named object changes between the two steps. For sensitive operations, use APIs and protocols that bind checks/permissions to the opened object, as supported by the platform.

## 24. Resource Leaks and How to Diagnose Them

A **resource leak** occurs when a program holds handles or resources longer than necessary without releasing them promptly. Not every leak noticeably increases RAM; it can exhaust file descriptors, sockets, process handles, kernel objects, or device limits.

Common symptoms:

- FD/handle count grows steadily per request.
- New files/sockets are opened without matching closes.
- A process never receives EOF because a pipe writer remains open.
- Creating new sockets/files fails due to hitting limits.
- Files remain locked or cannot be replaced/deleted under system semantics.
- Threads/tasks retain wrappers or callbacks referencing resources.
- Handle count climbs after each reconnect or retry.

Investigation steps:

1. Identify which resource type is growing: file, socket, pipe, event, process, or device.
2. Take snapshots of the handle/descriptor table over time.
3. Group by resource type, target path, or allocation stack trace if tools support it.
4. Inspect open/create and close/release code paths.
5. Review wrapper ownership, exception paths, cancellation, and early returns.
6. Check child process inheritance and duplicated handles.
7. Compare counts after a request or session finishes.
8. Add metrics for open count, close count, active handles, and handle age.

Observation example on Linux:

~~~bash
# List process descriptors
ls -l /proc/1234/fd

# Count current descriptors
find /proc/1234/fd -maxdepth 1 -type l | wc -l

# Inspect process descriptor limits
cat /proc/1234/limits
~~~

On Windows, Process Explorer or equivalent system tools can inspect handle types, object names, and counts. Appropriate permissions are required; snapshots can change while the process continues running.

## 25. Safe Lifetime Management Rules

A resource management workflow can follow these steps:

1. **Acquire:** open or obtain the handle.
2. **Validate:** check the outcome and operation permissions.
3. **Assign owner:** designate the responsible component.
4. **Use:** operate only while the handle remains valid.
5. **Stop new work:** block new operations when shutdown starts.
6. **Cancel/drain:** handle pending operations per semantics.
7. **Release:** close the handle using the appropriate API.
8. **Invalidate local references:** prevent code from continuing to use the old handle.
9. **Record outcome:** log cleanup errors if any and ensure they do not mask primary errors.

Some runtimes support scope-based cleanup, resource guards, or destructors to release automatically when leaving scope. Regardless of mechanism, ownership transfer must be clear and double-close avoided.

### 25.1. Sample Ownership Record

~~~text
Resource:
Resource name / ID:
Handle type:
Owner:
Borrowers:
Access rights:
Open time:
Async operations in flight:
Close condition:
Cancellation / drain policy:
Cleanup API:
Failure handling:
Metrics:
~~~

This record is useful when a resource is shared across multiple modules or lives across many requests.

## 26. Common Pitfalls to Avoid

**"An FD is a file."** No. An FD is an index referencing an open object; it can represent a socket, pipe, device, or other resource type.

**"A handle is the address of a kernel object."** No. Handles are typically opaque tokens looked up via OS/runtime management mechanisms.

**"Path and FD are the same thing."** No. A path is a name used to resolve a resource; an FD is a reference to a specific open instance.

**"Sending an FD number to another process transfers the resource."** No. Inheritance, duplication, descriptor passing, or supported IPC mechanisms are required.

**"Duplicating is always the same as reopening."** No. Duplicating can share the same open file description and offset/status flags; reopening usually creates separate open state.

**"Closing guarantees data is durable."** No. Flushing, closing, and durable sync/transaction commit are separate steps.

**"A non-zero handle number is guaranteed to still be valid."** No. The value may have been closed and reused for another resource.

**"Closing a channel or stream wrapper only closes the buffer."** Not necessarily. The wrapper may own the underlying handle and close it per contract.

**"Once an async operation is cancelled, the buffer can be freed immediately."** No. Wait for completion/cancellation acknowledgement per API semantics.

**"Process exit is the only cleanup needed."** No. Resources should be released during normal lifecycles; relying on process exit can exhaust limits and break long-running processes.

## 27. Key Takeaways

A **resource name** helps locate a resource. A **resource identifier** identifies an entity within a data domain. A **handle** is an active token for operating on an opened or authorized resource. A **file descriptor** is a common form of handle on POSIX; a **Windows HANDLE** is an opaque abstraction for many kinds of kernel objects.

When working with I/O, keep six points in mind:

1. **Scope:** handles are usually bound to a process/runtime and cannot be used directly in another process.
2. **Mapping:** descriptor tables or handle tables link tokens to managed objects.
3. **Duplication and inheritance:** can create extra references or pass access, but offset, flag, and ownership semantics must be understood clearly.
4. **Lifetime:** a single owner must be responsible for close/release; closed handles can be reused.
5. **Async I/O:** handles, buffers, and operation contexts must stay alive until operations finish per contract.
6. **Security and diagnostics:** apply least privilege, validate identifier sources, track handle counts, and handle cleanup on every error path.

File descriptors and handles form the reference layer enabling programs to work with system-managed I/O resources. Understanding them properly prevents confusing names with access rights, avoids stale handles and resource leaks, and establishes safe I/O lifecycles in the runtime of programs and software in general, independent of programming language.
