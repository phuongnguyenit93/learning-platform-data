# System Calls and the Boundary Between Application and Kernel

An application often needs to read files, write data, create processes, communicate over the network, retrieve the time, or ask the operating system to manage resources. These operations require access permissions and state that ordinary applications are not permitted to control directly. The operating system provides an interface for programs to request these services: the **system call**.

A system call is a critical boundary between **user space** and **kernel space**. The application sends a request through a defined interface; the CPU switches to privileged mode; the kernel validates the arguments and permissions; and then the kernel executes or rejects the request and returns the result to the application.

This lesson belongs to the **Input/Output** chapter of the **RUNTIME_FUNDAMENTALS** module. Runtime in this scope refers to the runtime of **programs and software in general**, not tied to a single programming language. The examples describe general-purpose operating system architectures; specific API names, parameter-passing conventions, error codes, mode-transition mechanisms, and I/O processing paths depend on the operating system, CPU, and device.

## 1. Why Does an Application Need System Calls?

An application process typically runs with restricted privileges. It can compute on the data it owns, but it cannot arbitrarily:

- Read from or write to storage devices at will.
- Directly control network controllers or peripheral devices.
- Modify page tables and system-wide memory management configurations.
- Create or terminate other processes outside operating system policy.
- Access private data belonging to another process.
- Alter scheduler configuration or kernel state.

These operations require centralized control to protect the system and share resources safely. The kernel provides services through system calls, such as requests to open a file, read/write data, create a process, or wait for an event.

Conceptual example:

~~~text
Application needs to read data from a file
    -> asks the operating system to read
    -> kernel validates handle, permissions, and buffer
    -> system performs or schedules I/O
    -> result is returned to the application
~~~

The application does not need to know how the storage controller operates or which cache currently holds the data. It relies on the operating system contract; the kernel and underlying layers handle the details.

## 2. User Space and Kernel Space

Many modern operating systems separate application code and kernel code using CPU privilege levels together with memory protection mechanisms.

| Concept | Meaning |
| --- | --- |
| **User space** | Execution space for ordinary applications and libraries, with restricted privileges. |
| **Kernel space** | Execution space for the operating system kernel and components running with high privileges. |
| **User mode** | CPU mode intended for code without elevated privileges. |
| **Kernel mode / privileged mode** | CPU mode that allows executing privileged operations defined by the architecture. |
| **System call interface** | The interface an application uses to request services from the kernel. |

User space and kernel space represent an architectural separation of privileges and address spaces. The exact mapping can differ across CPUs and operating systems. Some embedded systems or firmware do not have a user/kernel boundary like general-purpose computers.

### 2.1. Why Is Isolation Needed?

If every application had kernel privileges, a bug in an application could overwrite system data, miscontrol devices, or corrupt other processes. Isolation helps:

- Limit damage when an application encounters a fault.
- Check permissions before accessing resources.
- Keep data and state of different processes separated.
- Manage devices and resources through a single control point.
- Enforce consistent security policies.

This boundary does not make applications completely immune to bugs or attacks, but it reduces default privileges and establishes a point where the operating system can validate requests.

## 3. What Is a System Call?

A **system call** is a structured request from a program to the kernel to perform a service provided by the operating system. A call typically includes:

- An operation identifier or system call number.
- Required parameters.
- A way to specify input/output data regions.
- A convention for returning results or error codes.

Examples of service categories:

| Category | Common Requests |
| --- | --- |
| **File I/O** | Open, read, write, close, or modify file attributes. |
| **Process management** | Create a process, terminate, wait for another process. |
| **Memory management** | Map or unmap address regions, change memory region attributes. |
| **Networking** | Create sockets, send/receive data, establish connections. |
| **Synchronization** | Wait on events, futexes, or OS-supported synchronization primitives. |
| **Time and scheduling** | Read clocks, sleep until a point in time, configure certain scheduling attributes. |
| **Device access** | Send commands or exchange data through an authorized device interface. |

Not every library operation is a system call. A function may execute entirely in user space, or call into the kernel only when necessary.

## 4. How Do System Calls, APIs, and Library Functions Differ?

These concepts often appear together, yet they belong to different layers:

| Layer | Role | Conceptual Example |
| --- | --- | --- |
| **Application API** | Interface the application uses to request a capability. | Library data-reading function. |
| **Library/runtime wrapper** | Translates a high-level call into one or more lower-level operations. | Validates parameters, manages buffers, invokes system calls. |
| **System call ABI** | Binary convention between user-space code and the kernel. | Places the system call number and parameters in specified locations. |
| **Kernel service** | Component that processes the request inside the kernel. | Looks up the file object, checks permissions, performs I/O. |
| **Driver / device layer** | Communicates with the device or controller. | Sends a read request down to the storage device. |

A library API may avoid making a system call if the result is already in memory or can be handled in user space. Conversely, a single high-level API call may require multiple system calls to complete.

A system call may also be invoked through a very thin wrapper or runtime interface. Normal applications should use supported APIs rather than writing mode-switch instructions and encoding the ABI manually.

### 4.1. Example: A Read Function

A library-level read function might:

1. Check the stream state.
2. If the user-space buffer still has data, return data immediately without a system call.
3. If the buffer is empty, invoke a system call to read more data.
4. Store any unused portion of the data in the buffer.
5. Return the byte count or status to the application.

Therefore, one application-level read call does not necessarily correspond to one system call. The number of system calls depends on buffering, request size, and data availability.

## 5. How Does the CPU Switch from User Mode to Kernel Mode?

An application cannot simply jump to an arbitrary address inside the kernel and ask the CPU to run privileged code. The CPU provides a controlled privilege-transition mechanism, usually through an architecturally defined system-call or trap instruction.

General flow:

1. The application prepares the operation code and parameters according to the system call ABI.
2. The application executes the instruction that enters the kernel.
3. The CPU switches to the appropriate privilege level and jumps to the system-configured entry point.
4. The kernel saves or sets up the required execution state, switches to the kernel stack, and identifies the request.
5. The kernel validates parameters, permissions, and resource state.
6. The kernel executes the service or returns an error.
7. The kernel prepares the return value and return state.
8. The CPU switches back to user mode and resumes the application.

~~~mermaid
sequenceDiagram
    participant A as Application (User mode)
    participant C as CPU transition
    participant K as Kernel
    participant D as Driver / device
    A->>A: Prepare system call number and parameters
    A->>C: Execute system-call/trap instruction
    C->>K: Switch to kernel privilege
    K->>K: Save state, validate parameters and permissions
    K->>D: Execute request if needed
    D-->>K: Result or status
    K->>C: Prepare return result
    C-->>A: Return to user mode
    A->>A: Check result and continue
~~~

This diagram shows only the general path. A request may be handled immediately in the kernel, wait on I/O, wake up later, or terminate early. Exact state-saving and mode-switching instructions depend on the CPU.

### 5.1. A Mode Transition Is Not Necessarily a Context Switch

When a system call occurs, the CPU transitions from user mode to kernel mode. That **does not automatically mean the current process has been replaced by another process**.

If the kernel handles the request quickly without waiting on a resource, it can return directly to the calling thread. If the request must wait for I/O or an event, the thread may block and the scheduler may pick another thread; only then does a context switch occur.

Therefore, distinguish among:

- **Mode transition:** changing the CPU privilege level.
- **Context switch:** switching the CPU from the currently executing thread/process to another thread/process.
- **Blocking:** the current thread cannot continue until a condition is met.

A system call can cause a mode transition without causing a context switch; it can also lead to blocking and a context switch.

## 6. System Call ABI

An **ABI (Application Binary Interface)** specifies how compiled components interact at the binary level. The system call ABI is the convention between user-space code and the kernel for representing requests.

The ABI may specify:

- System call numbers or identifiers.
- Registers used to pass the operation number.
- Registers or stack regions used for parameters.
- How pointers to buffers are passed.
- How return values and error codes are returned.
- Rules for preserving registers and CPU state.
- How data types, sizes, and alignment are handled.

These conventions depend on CPU architecture, operating system, and ABI version. Two operating systems running on the same CPU can use different system call ABIs; the same operating system on two architectures can have different conventions.

### 6.1. Why Should Applications Use Wrappers?

System library or runtime wrappers are typically responsible for:

- Placing parameters in the right locations.
- Selecting the appropriate system call number.
- Executing the architecture-specific mode-transition instruction.
- Translating error representations into a clean API contract.
- Maintaining compatibility with the supported ABI.

Invoking system calls directly via machine instructions or assuming register layouts manually easily causes compatibility and security bugs. Only system components or specialized cases should operate directly at the ABI level.

## 7. How the Kernel Receives and Validates Requests

Upon receiving a system call, the kernel must never trust that application-supplied parameters are valid. An application might pass:

- A nonexistent handle or one not belonging to the process.
- A null pointer, invalid pointer, or unpermitted memory region.
- Out-of-bounds sizes or integer overflows in size calculations.
- Unsupported enum values or flags.
- Addresses belonging to kernel space or unmapped user regions.
- Requests exceeding resource access permissions.

The kernel must verify conditions according to the system call contract before acting.

### 7.1. Handle and Permission Validation

For example, when an application requests to write to a file handle, the kernel may check:

1. Does the handle exist in the process's handle table?
2. Does the handle point to a valid resource object?
3. Was the object opened with write permission?
4. Does the object's current state permit the operation?
5. Do the size and buffer satisfy limits?

A handle is usually an identifier looked up by the kernel, not a direct pointer to an internal kernel structure.

### 7.2. User-Space Pointer Validation

A system call may receive a pointer to a buffer in user space. The kernel must ensure the memory region can be read from or written to as required.

However, checking once and then dereferencing the pointer arbitrarily is not enough. Memory mappings or page permissions can change, and another thread in the same process can modify the buffer's contents. The kernel typically uses safe user-memory access routines that can handle page faults or access errors during copying.

### 7.3. TOCTOU

**TOCTOU (time-of-check to time-of-use)** is a bug where state is checked at one point in time but changes before it is used. For example, the kernel checks a value inside a buffer and later reads the buffer again; an application thread could alter the contents between the two reads.

To prevent this bug, the kernel can copy input data into kernel memory before validating and using it, or use appropriate synchronization/handle mechanisms. The exact mitigation depends on the data type and system call.

## 8. Data Transfer Across the User/Kernel Boundary

An I/O system call often exchanges data between a user-space buffer and the kernel or a device. There are two main directions:

- **Copy from user:** the kernel reads input data from a user-space buffer.
- **Copy to user:** the kernel writes result data into a user-space buffer.

For example, a file write request needs data from the application; the kernel may copy or pin/map the buffer according to platform mechanisms before passing the request down to the I/O layer. A file read request must deliver data from the kernel/cache/device back to user space.

~~~mermaid
flowchart TD
    A["Application in user space"] --> B["System call with pointer and size"]
    B --> C["Kernel validates user memory region"]
    C --> D{"Data transfer direction?"}
    D -- "Application -> Kernel" --> E["Copy from user / pin / map per API"]
    D -- "Kernel -> Application" --> F["Copy to user / map per API"]
    E --> G["Kernel processes request"]
    G --> F
    F --> H["Application receives data"]
~~~

This diagram is simplified. Some I/O paths use copying, while others use mapping or DMA; not every request creates a full copy in the same way.

### 8.1. Why Not Use User-Space Pointers Directly?

The kernel has higher privileges than applications. If the kernel dereferences an unsafe pointer, a fault could corrupt system state or create a privilege-escalation vulnerability.

In addition:

- Pages may not be resident or accessible.
- Memory regions may be unmapped during the operation.
- Data may change concurrently.
- Sizes may exceed valid boundaries.
- Pointers may not meet alignment requirements.

User-memory access routines are designed to handle faults and enforce appropriate privilege checks.

## 9. Path of a File Read/Write Request

A file read or write system call typically traverses multiple layers:

1. The user-space wrapper prepares the request.
2. The CPU switches into the kernel.
3. The kernel looks up the process's file handle.
4. The file management layer identifies the object and permissions.
5. The Virtual File System (VFS) or equivalent abstraction routes the operation to the appropriate filesystem/object.
6. The filesystem may use the page cache or issue an I/O request.
7. The driver sends commands to the device when needed.
8. The device completes or reports an error.
9. The kernel updates state, wakes the thread if it was waiting, and returns the result.

~~~mermaid
flowchart TD
    A["Application"] --> B["Library wrapper"]
    B --> C["System call entry"]
    C --> D["Kernel: handle, permissions, parameters"]
    D --> E["VFS / I/O subsystem"]
    E --> F["Filesystem / page cache"]
    F --> G["Block layer / driver"]
    G --> H["Storage device"]
    H --> G
    G --> F
    F --> E
    E --> D
    D --> C
    C --> B
    B --> A
~~~

Not every read/write reaches the physical device. Data may already reside in the page cache; operations may be coalesced, deferred, or completed immediately. A file can also represent a pipe, socket, device, or virtual object rather than only an area on disk.

## 10. File Descriptors and Handles

An application typically receives a **file descriptor**, handle, or similar identifier after opening a resource. This value is used to reference the resource in subsequent system calls.

A handle can represent:

- A regular file.
- A directory.
- A network socket.
- A pipe or channel.
- A device.
- Various other kernel objects.

The kernel uses the handle to look up the corresponding object within the process or session context. A handle value must not be treated as a physical address or a pointer to a kernel structure.

### 10.1. Handle Lifecycle

A typical sequence of operations:

~~~text
handle = open_resource(path, access_mode)

if open_succeeded(handle):
    result = read_resource(handle, buffer, capacity)
    close_resource(handle)
~~~

After closing, a handle value can be reused for another resource. Therefore, keeping an old integer copy and using it after close can lead to accessing the wrong resource if the value has been reallocated.

### 10.2. Handles and Access Permissions

Permissions may be determined at open time based on the object, credentials, capabilities, or other policies. An existing handle does not necessarily allow every operation; the kernel can still enforce specific permission checks when executing a request.

## 11. Synchronous and Blocking I/O

With **synchronous/blocking I/O**, the calling thread usually waits until the operation completes, fails, or meets a return condition defined by the API contract.

Example:

~~~text
bytes_read = read(handle, buffer, requested_size)
process(buffer, bytes_read)
~~~

If data is not yet ready, the thread may block. The scheduler can run another thread while this thread waits. When I/O completes, the kernel wakes the thread so it can resume.

### 11.1. Blocking Does Not Mean the CPU Is Busy Waiting

A blocked thread typically does not continuously consume CPU cycles polling status. It transitions into a waiting state and becomes runnable again only when the appropriate condition occurs.

This differs from **busy waiting**, where a thread continuously checks a condition and consumes CPU cycles.

### 11.2. A System Call May Return Before All Physical Work Finishes

Semantics depend on the API. A write operation may return once data has been copied into a kernel buffer, before it is durably written to the device. A network send operation may return once data is accepted into the send buffer, not when the remote peer has processed it.

Distinguish among:

- Data supplied by the application.
- Data accepted by the kernel.
- Data transferred to the device or network.
- Data acknowledged by the destination.
- Data durably persisted as required.

## 12. Non-Blocking and Asynchronous I/O

### 12.1. Non-Blocking I/O

With non-blocking I/O, the operation does not wait indefinitely until data is ready. If it cannot proceed immediately, the API can return a status indicating that the caller should retry or wait for an event.

Applications can combine this with readiness notification mechanisms to learn when a resource is ready for reading/writing.

### 12.2. Asynchronous I/O

With asynchronous I/O, the application submits a request and continues doing other work. When the operation finishes, the system provides a completion event, callback, completion queue, or equivalent mechanism.

~~~mermaid
sequenceDiagram
    participant A as Application
    participant K as Kernel / I/O runtime
    participant D as Device / service
    A->>K: Submit I/O request
    K-->>A: Acknowledge request accepted
    A->>A: Continue other work
    K->>D: Perform I/O
    D-->>K: Completion / error
    K-->>A: Completion event
    A->>A: Collect result and process
~~~

Asynchronous I/O does not mean the operation is guaranteed to run on a separate thread. The kernel, driver, or runtime may use interrupts, queues, workers, or other mechanisms to carry it out.

### 12.3. Readiness and Completion Differ

- **Readiness notification:** signals that an operation can likely proceed without blocking; the application still performs the read/write itself.
- **Completion notification:** signals that a submitted I/O request has executed and produced a result.

These two models have different semantics. The application must track request state and buffer lifetimes accordingly.

## 13. Partial I/O and Result Handling

A request to read 4,096 bytes does not guarantee that all 4,096 bytes will be returned in a single call. The API may return fewer bytes because:

- Less data is currently available.
- A stream/socket delivers data incrementally.
- The operation was interrupted or had to terminate early.
- The resource has record-oriented or boundary-specific read semantics.
- An EOF condition or special state occurred.

Similarly, a write request may write only part of the data. The application must inspect the actual byte count processed and continue according to the API contract if needed.

Pseudocode example:

~~~text
offset = 0

while offset < total_size:
    n = write(handle, data + offset, total_size - offset)

    if n indicates temporary interruption:
        continue_or_wait_according_to_API()
    else if n indicates error:
        handle_error()
        break
    else if n == 0:
        handle_no_progress()
        break
    else:
        offset = offset + n
~~~

This is general pseudocode, not the error convention of any specific operating system. Error codes, retries, EOF, and cancellation must be handled according to the API documentation in use; avoid infinite retry loops when no progress is made.

## 14. Buffering and System Call Count

System calls incur overhead from mode transitions, parameter validation, object lookup, and kernel coordination. Therefore, libraries may buffer data in user space to reduce the number of kernel calls.

Example:

- The application writes byte by byte into a library buffer.
- When the buffer fills up or is flushed, the library sends a large chunk via a system call.
- The kernel may further buffer or coalesce requests before passing them down to the device.

Multiple buffering layers can exist:

1. Application buffer.
2. Library/runtime buffer.
3. Kernel page cache or buffers.
4. Driver and device queues/buffers.

### 14.1. Buffering Reduces Syscalls but Affects When Data Is Transferred

If data is still sitting in a user-space buffer, the kernel has not received it yet. If data is in the page cache but has not been flushed, the storage device may not have persisted it durably.

Therefore, the following concepts are not synonymous:

- Flushing a library buffer.
- Sending data via a system call.
- Pushing data from kernel cache down to the device.
- Guaranteeing data survives power loss.

The API and filesystem define the corresponding guarantees. When durability is required, appropriate synchronization mechanisms must be used while understanding device/storage limits.

## 15. Memory-Mapped I/O and Mapped Files

Instead of calling read/write for each chunk of data, an application can map a file or resource region into its address space. After mapping, the application accesses data via load/store operations; page faults and virtual memory mechanisms handle loading pages as needed.

Potential advantages include:

- Accessing data as memory structures.
- Potentially reducing copies through intermediate buffers.
- Allowing multiple processes to share a mapping under policy.
- Leveraging the page cache and demand paging.

Trade-offs:

- First access can trigger a page fault and I/O.
- Invalid or out-of-bounds accesses can cause exceptions.
- Synchronizing modifications and durability require careful understanding.
- Mapping size, alignment, and lifetime must be managed.
- Not every workload is faster than read/write.

Memory-mapped files do not mean the application bypasses the kernel. Mapping, access permissions, page faults, and synchronization are still managed by the operating system.

## 16. Zero-Copy and Reducing Data Movement

**Zero-copy** is a general term for techniques that reduce or avoid unnecessary data copying between buffers or system layers. It does not necessarily mean absolutely zero copies occur anywhere.

Examples of approaches:

- Passing references to pinned or registered buffers instead of copying entire payloads.
- Mapping data regions so multiple components can access them jointly.
- Allowing the kernel/driver to transfer buffers via DMA.
- Using APIs that send files or buffers directly across layers.

Zero-copy can reduce CPU time and memory bandwidth, but typically requires stricter management of lifetime, ownership, alignment, and access permissions. Buffers may need to remain alive until I/O finishes; reusing them too early can mutate data while a device is still reading it.

Not every API or device supports the same zero-copy mechanisms. Actual gains should be measured while accounting for registration/pinning, page mapping, and synchronization costs.

## 17. Interrupts, Exceptions, and System Calls

All three concepts can lead to kernel execution, but they originate differently:

| Concept | Origin | Example |
| --- | --- | --- |
| **System call** | Program code intentionally requests a kernel service via a defined interface. | Request to read a file. |
| **Interrupt** | Hardware event or interrupt source signaling that the CPU needs to handle something. | Device signaling I/O completion. |
| **Exception / fault** | CPU detects a special condition while executing an instruction. | Page fault, architectural divide-by-zero fault. |

System calls are typically invoked via a dedicated trap/system-call instruction, which an architecture may classify as a form of synchronous exception. System-wise, however, a system call is a deliberate service request from a program, whereas an interrupt is usually an asynchronous event external to the instruction stream.

### 17.1. I/O Completion Usually Requires a Notification Mechanism

When a device finishes I/O, it can raise an interrupt or use polling/queue mechanisms. The kernel handles the event, updates the request state, and can wake a waiting thread or post a completion for the application.

Applications do not necessarily receive interrupts directly. The kernel and drivers normally process hardware events and expose results through APIs.

## 18. Access Permissions and Security at the System Call Boundary

The system call interface is part of the kernel's attack surface because it accepts inputs from lower-privileged processes. The kernel must treat parameters as untrusted data.

Verification layers may include:

- **Identity/credentials:** which process or user is making the request?
- **Object permissions:** which operations does the resource permit?
- **Handle ownership:** does the handle belong to the process context and remain valid?
- **Bounds checking:** are the buffer and size within valid limits?
- **Type/state validation:** are the object type and state appropriate?
- **Resource limits:** does the request exceed quotas or limits?
- **Isolation policy:** is the process allowed to access that resource?

A successful system call does not mean the application can do anything with the resource; the result reflects only that the specific operation was permitted under policy at that moment.

### 18.1. Least Privilege

**Least privilege** is the principle of granting a process only the permissions required to perform its job. For example, a service that only needs to read one directory should not have write access to the entire system.

Operating systems may support permissions by user/group, capabilities, sandboxes, namespaces, syscall filters, or other security policies. Exact names and scopes depend on the platform.

### 18.2. Parameter Validation Does Not Replace Permission Checks

A buffer that is valid in address and size does not mean the operation is authorized. The kernel must still check resource permissions, state, and policy. Conversely, having permission to read a file does not make an invalid buffer pointer valid.

## 19. What Costs Does a System Call Have?

A system call can spend time across multiple stages:

- Preparing parameters and wrapper logic.
- Switching from user mode to kernel mode.
- Saving/restoring required execution state.
- Looking up handles and checking permissions.
- Copying or mapping data.
- Executing kernel logic.
- Waiting on locks, I/O, or other resources.
- Switching back to user mode.

The fixed overhead of a small system call can become significant if an application invokes it millions of times. However, for slow device I/O, device wait time is usually much larger than mode-transition overhead.

### 19.1. Batching Multiple Operations

When supported by the API, combining many small operations into a larger request can reduce:

- Number of mode transitions.
- Number of handle/metadata lookups.
- Number of driver dispatches.
- Number of wakeups and completions.

The trade-off is that data may be processed slightly later, buffers become larger, and errors may need to be reported per item or partially.

### 19.2. Avoiding Unnecessary System Calls

Certain information can be cached by the runtime or libraries. Simple services may be exposed via shared memory regions or user-space mechanisms without requiring a system call every time. However, caching requires handling consistency and state changes.

For instance, some systems expose time data or process info through mapped memory regions so wrappers can read them quickly. The exact mechanism depends on the OS and architecture.

### 19.3. Do Not Optimize by Bypassing Contracts

Directly accessing devices, writing to kernel structures, or calling unsupported ABIs can cause compatibility and security failures. Optimization should rely on public APIs, batching, buffering, asynchronous I/O, and measurement.

## 20. Blocking, Cancellation, and Timeouts

An I/O request can take longer than expected. Applications need to understand whether the API supports:

- Timeouts.
- Cancelling a pending request.
- Closing a handle to interrupt an operation.
- Cancellation tokens or equivalent mechanisms.
- Error reporting when a device or connection drops.

Cancelling a request does not necessarily mean all side effects have been rolled back. Part of the data may already have been written or sent before cancellation took effect.

For asynchronous I/O, distinguish:

1. Request has been submitted.
2. Request is currently in flight.
3. Request has been cancelled or completed.
4. Whether the buffer and handle can now be reused.

If an application frees a buffer before the system confirms the operation has ended, the device or kernel might still access memory that is no longer valid under the contract.

## 21. Errors and Return Codes

A system call can succeed, fail, or complete partially. Return conventions may include:

- Direct return values.
- Number of bytes or objects processed.
- Dedicated error codes.
- Status flags.
- A result object or completion record.

Do not assume every API uses null to signal failure or that every error is retryable. Categorize outcomes:

| Outcome Type | General Handling |
| --- | --- |
| **Full success** | Use the result according to the contract. |
| **Partial success** | Update offset/state and continue if needed. |
| **Temporarily unavailable** | Wait for an event or retry in a controlled manner. |
| **Interrupted** | Handle per API rules; may resume if the operation is still appropriate. |
| **Insufficient permissions** | Report an error or adjust configuration/permissions per policy. |
| **Invalid handle** | Check handle lifecycle and origin. |
| **Resource exhausted** | Apply backpressure, throttle requests, or handle resource errors. |
| **Device/I/O error** | Report error, recover, or retry according to operation semantics. |

In particular, retrying an operation with side effects can execute it twice if you do not know how far the first attempt progressed. For writes or network sends, understand semantics and idempotency before retrying.

## 22. Example: Application Reading a File in Chunks

A program wants to read a large file using a fixed-size buffer:

~~~text
handle = open_file(path, READ_ONLY)
if open_failed(handle):
    return OPEN_ERROR

while true:
    result = read_file(handle, buffer, buffer_capacity)

    if result is error:
        handle_read_error()
        break

    if result.bytes_read == 0:
        // EOF per API contract
        break

    process(buffer, result.bytes_read)

close_file(handle)
~~~

The application uses the API to request reads; the kernel validates the handle, permissions, and buffer; the filesystem/page cache/driver processes the data. Each read may return fewer bytes than the buffer capacity. The application processes the actual byte count and exits upon receiving the EOF state defined by the contract.

In practice, open errors, read errors, cancellation, close, and early exit paths must all be handled properly so handles do not leak.

## 23. Example: Why an API Call Might Not Trigger a System Call

Suppose a library provides a stream with an 8 KB buffer:

~~~text
application asks for 100 bytes

if stream buffer has at least 100 bytes:
    copy 100 bytes from user-space buffer
else:
    request more data from kernel
    refill stream buffer
    return requested bytes
~~~

If the buffer still holds enough data, the read is satisfied completely in user space. Only when the buffer runs out does the library invoke a system call to fetch more data.

Therefore:

- The number of API calls can exceed the number of system calls.
- Buffer size affects mode-transition frequency.
- Larger buffers can reduce syscalls but increase memory usage and can delay sending/receiving data.
- Flush or close can trigger writes for data still sitting in the buffer.

## 24. Diagnosing Issues at the System Call Boundary

When an application experiences I/O errors or slowness, determine whether the issue lies in the wrapper, system call, kernel, driver, device, or how the application uses the API.

| Symptom | Possible Cause | What to Check |
| --- | --- | --- |
| Many consecutive tiny system calls | Buffer too small or API called in tiny units | Measure syscall count, batching, and buffering. |
| System call returns permission error | Mismatched credentials, permissions, or policy | Inspect resource, handle, and effective permissions. |
| Buffer/user pointer error | Invalid address, size, or lifetime | Check bounds, mapping, and buffer retention time. |
| Read/write returns fewer bytes than requested | Partial I/O or stream/device semantics | Handle actual byte count and EOF/error states. |
| Thread blocks for a long time | Device, network, kernel lock, or downstream resource | Trace wait duration and completion. |
| High CPU with many small I/Os | Syscall, copy, or dispatch overhead | Coalesce operations and re-measure. |
| Data not durable after write | Buffering or missing durability step | Distinguish flush, sync, and device confirmation. |
| Async I/O uses corrupted buffer | Buffer/handle reused before completion | Track request state and lifetime. |
| Failure occurs only with native code | Reference or buffer violates ABI/API rules | Check handle, pinning, alignment, and registered memory. |
| Behavior differs across platforms | Different ABIs or API semantics | Consult OS/CPU docs and the wrapper in use. |

### 24.1. Observing System Calls

Systems may provide tracing or profiling to record:

- System call name/number.
- Filtered or normalized parameters.
- Start and end timestamps.
- Return values and errors.
- Wait/blocking durations.
- Calling process and thread.

System call tracing can introduce overhead and capture sensitive data. When enabling observability, limit scope, avoid logging secret buffer contents, and compare performance with and without instrumentation.

## 25. Designing I/O Across System Calls

When a component needs to interact with the operating system, clarify:

1. **What is the high-level API?** Does it use user-space buffering or caching?
2. **Which system calls are actually executed?** One API may make multiple system calls or none on the fast path.
3. **Who owns the handle and how long does it live?** Avoid using handles after close or after reuse.
4. **Is the buffer valid throughout the operation?** Especially for asynchronous I/O.
5. **Can the operation be partial or blocking?** Handle statuses per the contract.
6. **What permissions are required?** Grant only least privilege.
7. **When is data considered complete?** Accepted into kernel, sent to device, acknowledged, or durable?
8. **What are cancellation and timeout semantics?** Do not assume side effects are rolled back.
9. **Can operations be batched or copies reduced?** Measure gains alongside memory and lifetime costs.
10. **Are there ABI/platform differences?** Use supported wrappers/APIs.

## 26. Common Misconceptions

**"Every library function call is a system call."** No. A function can run in user space, use buffers, or make system calls only when needed.

**"A system call always causes a context switch to another process."** No. It changes privilege level; the kernel can return to the same thread if it does not need to block or reschedule.

**"The kernel can trust pointers passed by an application."** No. Pointers and sizes are untrusted inputs; the kernel must validate them and use safe access routines.

**"Having permission to open a file makes any buffer valid."** No. Resource permissions and memory region validity are two separate validation layers.

**"read/write always transfers the exact requested byte count."** No. APIs can return partial results or statuses requiring continuation.

**"A successful write system call means data is durable on the device."** Not necessarily. Data may only have been accepted into a kernel buffer or cache.

**"Asynchronous I/O always runs on a separate thread."** No. Execution can rely on interrupts, driver queues, kernel workers, or other runtime mechanisms.

**"Zero-copy means zero copies anywhere."** No. It refers to a family of techniques to reduce data movement; copies may still happen at some layers.

**"When the CPU enters kernel mode, the application loses all its state."** No. The kernel saves/restores necessary state per the architecture; a system call can return to the same thread.

**"Using the system call ABI directly is always faster and better than wrappers."** No. Wrappers handle ABI details, compatibility, buffering, and error translation; bypassing them increases bugs and maintenance cost.

## 27. Self-Check Questions

**Scenario 1.** An application calls a data-reading function. Why can't you conclude with certainty that a system call occurred?

The function might return data from a user-space buffer without entering the kernel. Only when refilling or performing another system operation does the wrapper invoke a system call.

**Scenario 2.** The CPU switches to kernel mode during a system call. Is another process guaranteed to run?

No. A mode transition only changes privilege level. If the kernel handles the request immediately without blocking, it can return to the same thread.

**Scenario 3.** The kernel receives a buffer pointer that was valid at check time. Why are safe copy/access mechanisms still needed?

Mappings or permissions may change; another thread may modify the data; sizes or state may change between check and use. The kernel must handle access faults and prevent TOCTOU.

**Scenario 4.** A request to write 1,000 bytes returns only 400 bytes written. What should the application do?

Account for the 400 completed bytes and continue sending the remainder per the API contract, or handle errors/temporary states. Never assume all 1,000 bytes were written.

**Scenario 5.** A write operation returns success, yet data is not guaranteed to be durable. Why?

The kernel may only have placed the data in a buffer or page cache. Durability requires appropriate sync/flush mechanisms and depends on the filesystem, device, and API.

**Scenario 6.** An application submits asynchronous I/O and frees the buffer immediately. What is the risk?

The kernel or device may still be using the buffer. Buffers must remain valid until completion or cancellation is confirmed per the contract.

**Scenario 7.** Why is the system call boundary a critical security boundary?

The kernel accepts requests from lower-privileged processes and can operate on system-wide resources. It must verify handles, permissions, sizes, pointers, and policies before executing.

## Summary

A system call is the controlled interface through which applications request services from the kernel. The CPU transitions to the appropriate privilege level, the kernel validates parameters and permissions, executes or rejects the request, and returns the result. **A mode transition does not imply a context switch**; a system call may finish immediately or block the thread to wait for I/O.

Understanding the user/kernel boundary clarifies the roles of APIs, wrappers, ABIs, kernel services, and drivers; why the kernel must validate handles and user memory; and how data flows through buffering, filesystems, devices, and completions. To use I/O correctly, applications must handle partial results, errors, timeouts, cancellation, and buffer/handle lifetimes. **A system call is a contract covering permissions, parameters, state, and results**, not merely an instruction to enter the kernel.
