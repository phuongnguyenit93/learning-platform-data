# Interacting with the Operating System or Native Libraries via an Interface Layer

## 1. Why Does a Virtual Machine Need a Native Interface Layer?

A program running in a virtual machine (VM) or managed runtime typically works with objects, data types, and memory management mechanisms provided by the runtime. Yet many capabilities of the computer still reside outside the VM: reading files, opening sockets, accessing devices, invoking OS APIs, using cryptographic libraries, decoding media, or leveraging an existing native library.

The VM needs a mechanism to cross that boundary. This mechanism is commonly called a **native interface**, **foreign function interface (FFI)**, **interop layer**, **bridge**, or **binding layer**. It translates calls, data, ownership, and results between the VM-managed world and native code running in the same process or through a system component.

A bridge does more than rename functions. It must handle differences in ABI, data layout, calling conventions, memory lifetimes, garbage collectors, threads, exceptions, callbacks, and security. A native call violating its contract can corrupt the heap, deadlock, or crash the entire process hosting the VM.

This lesson belongs to the **Virtual Machines** chapter of **RUNTIME_FUNDAMENTALS — Understanding Runtimes Independent of Programming Languages**. Runtime in this module means the runtime of programs and software in general, not belonging to any single programming language. Here, VM is understood as an execution environment with its own management layer; the lesson is not restricted to one language or one specific VM. Examples like JNI, P/Invoke, Python C API, Node-API, or WebAssembly imports simply illustrate different implementation approaches.

After this lesson, learners will be able to:

- Explain the role of a bridge between a VM and OS/native code.
- Distinguish native interfaces from system calls and IPC protocols.
- Understand call paths through stubs, marshalling, and ABIs.
- Identify risks when passing strings, arrays, structs, pointers, and handles.
- Manage ownership, lifetimes, pinning, and garbage collection across the boundary.
- Handle callbacks, thread attachment, exceptions, and asynchronous completions.
- Understand the impact of blocking, reentrancy, and deadlocks.
- Evaluate security, portability, performance, and crash risks.

## 2. VM, Native Code, and Execution Boundaries

A VM usually provides its own execution environment: object model, runtime services, memory manager, scheduler, or execution engine. Native code is code executed directly according to the platform's ABI, typically through the CPU instruction set and system libraries.

When a VM invokes a native function, both sides may differ on:

- Representations of objects, strings, arrays, and booleans.
- Parameter-passing and return rules.
- Memory and lifetime management.
- Exception/error mechanisms.
- Thread models and synchronization.
- Module loading and symbol resolution rules.

~~~mermaid
flowchart LR
    A["VM application"]
    B["VM runtime"]
    C["Bridge / native interface"]
    D["Native library"]
    E["OS API"]
    F["Kernel / device"]
    A --> B --> C --> D
    C --> E --> F
~~~

The diagram illustrates a conceptual path. Depending on the API, the bridge may call a native library directly, call an OS API, or pass through multiple wrapper layers. Some OS calls ultimately still invoke system calls into the kernel.

## 3. Native Interfaces Are Not Synonymous with System Calls

Three boundaries are frequently confused:

| Mechanism | Boundary | Examples |
|---|---|---|
| **VM/native bridge** | From the VM runtime to native functions inside the process or provided bindings. | JNI, P/Invoke, FFI, Python extension API. |
| **System call** | From user mode into the kernel to request operating system services. | Opening files, spawning processes, sending socket data at OS level. |
| **IPC/RPC** | From one process or machine to another via a communication channel. | Pipes, socket protocols, RPC, message queues. |

A bridge can call a native library; that library might then invoke system calls. However, not every native call is a system call. A compression library can run entirely in user mode without calling the kernel.

Similarly, if the VM communicates with another process over a socket, that is IPC/RPC; it is not an in-process native function call, even though a VM wrapper might make the API look like a normal call.

## 4. What Does a Bridge Handle?

An interface layer can take on multiple responsibilities:

- **Symbol binding:** locating native functions or variables by name/symbol.
- **Calling convention:** setting up arguments, registers, stack, and return values per ABI.
- **Marshalling:** converting data from VM representation to native representation and vice versa.
- **Type conversion:** converting numbers, enums, strings, arrays, structs, and handles.
- **Lifetime management:** determining who holds and frees data.
- **Exception/error translation:** translating errors between the two models.
- **Thread integration:** ensuring native threads are permitted to interact with the VM.
- **Callback trampolines:** allowing native code to call back into the VM.
- **Security mediation:** checking permissions and restricting exposed capabilities.

Not every bridge automates all tasks. A low-level API may require callers to pin arrays, manage handles, and translate error codes manually; a high-level binding may generate wrappers and enforce type checks automatically.

## 5. Path of a Native Call

A call typically follows these steps:

1. Code in the VM invokes a wrapper or method declared as native.
2. The runtime locates the binding and native function address.
3. The bridge validates arguments and converts necessary data.
4. The runtime sets up the calling convention and transfers control to native code.
5. Native code performs the work and returns a value or error.
6. The bridge converts the result back to VM representation and updates exception state if needed.
7. The VM resumes execution.

~~~mermaid
sequenceDiagram
    participant V as VM code
    participant R as VM runtime
    participant B as Bridge
    participant N as Native function
    V->>R: Call binding
    R->>B: Resolve and prepare call
    B->>B: Validate / marshal arguments
    B->>N: Call per ABI
    N-->>B: Return value / error
    B->>B: Convert result / clean up temporaries
    B-->>R: Result or exception
    R-->>V: Resume VM execution
~~~

Some runtimes generate machine-code stubs or thunks to lower call overhead. Others use an interpreter or dispatcher. Regardless of implementation, ABI and lifetime contracts must be respected.

## 6. Common Types of Native Interfaces

| Interface | Common Environment | General Characteristics |
|---|---|---|
| **JNI** | JVM-based runtimes | Allows Java/native code exchange via handles and runtime APIs. |
| **P/Invoke** | .NET runtime | Maps managed declarations to native functions per ABI. |
| **Python C API / extensions** | Python runtime | Extensions use interpreter APIs to manipulate objects and call native code. |
| **Node-API** | Node.js runtime | More stable API for native addons, reducing direct coupling to engine internals. |
| **FFI libraries** | Multiple runtimes | Describe types and foreign function calls via metadata or wrappers. |
| **WebAssembly imports/host functions** | WebAssembly runtimes | Modules call host-provided functions across an import boundary. |

Interfaces do not share identical semantics. For example, WebAssembly can run inside a sandbox with its own memory model and host capabilities; JNI/P/Invoke typically invoke native code in the same process sharing an address space with the VM.

## 7. ABI Is the Binary Contract of a Call

An **Application Binary Interface (ABI)** specifies how compiled components interact at the binary level. An ABI can cover:

- Symbol names and export/import conventions.
- Calling conventions.
- Argument passing and result return mechanisms.
- Sizes and alignment of data types.
- Shared struct/class layouts.
- Stack, register, and callee/caller-saved state rules.
- Name mangling rules if applicable.
- Platform-level exception/unwinding rules.

Two sides can share a function name and understand the same business meaning while still being ABI-incompatible. For example, one side passes a 64-bit integer while the other declares a 32-bit one; or both use different calling conventions.

### 7.1. Calling Convention

A calling convention dictates how a call is executed: whether arguments go into registers or on the stack, who cleans up the stack, where return values reside, and which registers must be preserved. The bridge must follow the exact convention published by the native function.

Do not guess calling conventions from function names or the language used to write the library. Consult headers, binding metadata, and official ABI documentation.

### 7.2. Symbols and Versions

A native library can export multiple symbols with different versions. The existence of a symbol does not guarantee compatible semantics or data layouts. Applications must verify library versions, ABI versions, or capabilities before calling.

## 8. Why Is the C ABI Commonly Used as a Bridge?

The C ABI is commonly used because its rules are relatively simple and supported by many compilers/runtimes. A library can export functions with simple data types and then provide bindings for many languages.

A C-style API commonly uses:

- Fixed-width numeric types.
- Pointers paired with length/capacity.
- Opaque handles instead of exposing internal structs.
- Error codes instead of exceptions crossing runtime boundaries.
- Explicit create/destroy functions.

However, "using the C ABI" does not make an API automatically portable. Widths, alignment, encoding, ownership, calling conventions, thread safety, and versioning must still be defined. Types like `long`, `wchar_t`, or struct layouts can differ across platforms.

## 9. Marshalling and Unmarshalling

**Marshalling** converts arguments from VM representation into a form understood by the native function. **Unmarshalling** converts native results or data back into the VM.

For example:

- Managed string to a UTF-8 byte buffer.
- Managed array to a contiguous memory region or pinned array.
- Enum to an integer of a specific width.
- Object to an opaque handle or native structure.
- Native error code to an exception/result object in the VM.

Marshalling may require temporary memory allocations, data copies, encoding conversions, or range checks. For small functions, this cost can outweigh the native call itself.

### 9.1. Conversion Is Not Always Lossless

If the VM uses 64-bit integers while a native API only accepts 32-bit integers, the bridge must check for overflow. If a string contains characters unrepresentable in the target encoding, rules must define whether to reject, replace, or convert otherwise. Never silently truncate or alter data.

## 10. Passing Numbers, Booleans, and Enums

Types with identical names in two environments do not necessarily share identical binary representations:

- `int` may have an ABI-dependent width.
- `long` can be 32 or 64 bits depending on the data model.
- Booleans can be 1 byte, 4 bytes, or follow integer conventions.
- Enums can have compiler/option-dependent widths.
- Signedness and overflow semantics can differ.

At the ABI boundary, use fixed-width types when the contract requires stable sizes, such as 32-bit or 64-bit integers. For booleans/enums, explicitly define valid values and how unrecognized values are handled.

## 11. Strings and Encoding

A VM may store string objects as UTF-16, UTF-8, or a proprietary internal representation. A native API may accept `char*`, UTF-8, locale-dependent bytes, or wide-character strings.

The bridge must specify:

- Input and output encodings.
- Whether buffers include a null terminator.
- Whether length is measured in bytes, code units, or characters.
- Whether embedded nulls are allowed.
- Who owns converted buffers.
- How long buffers remain valid.

Do not assume `char*` is always UTF-8 or `wchar_t*` always has the same width across operating systems. If an API requires UTF-8, convert explicitly and pass byte length if specified by contract.

## 12. Arrays, Structs, and Data Layouts

Managed arrays may not be contiguous or may carry separate headers/metadata. Native code normally expects a pointer to contiguous data. The bridge may:

- Copy the array into a native buffer.
- Pin the array so its address does not move during use.
- Create a controlled view if permitted by the runtime.
- Use element-by-element access APIs instead of exposing raw pointers.

Directly shared structs require agreement on layout, padding, alignment, field widths, and version. Do not pass a complex managed object as though it were a C struct simply because its fields look similar.

### 12.1. Pointer Plus Length

A pointer alone does not state memory region size. Safer APIs typically pass a pointer alongside length or capacity:

~~~c
int process_bytes(
    const unsigned char *data,
    size_t length,
    unsigned char *output,
    size_t output_capacity,
    size_t *output_length
);
~~~

Caller and callee must agree on null/zero-length semantics, size limits, read/write permissions, and insufficient output buffer handling.

## 13. Managed Objects Are Not Ordinary Native Pointers

VM-managed objects may contain internal metadata, be relocated by a garbage collector, or be accessible only via runtime handles. Do not take an object's address and pass it straight to native code as a stable pointer.

A bridge can provide:

- **Managed handles:** identifiers enabling the runtime to locate the object again.
- **Global/persistent references:** keeping an object alive across multiple calls.
- **Local references:** valid only within a defined call or scope.
- **Pinning:** temporarily preventing object relocation.
- **Copying:** creating an independent native buffer.

Choose the mechanism according to required lifetime and performance. Raw pointers are safe only when the runtime and API guarantee address stability for the entire duration native code uses them.

## 14. Garbage Collection and Pinning

A garbage collector may move objects to compact the heap. If native code holds a raw pointer to an object when GC relocates it, the old pointer becomes an invalid address.

Pinning holds an object at a fixed address temporarily, yet prolonged pinning can hinder compaction or fragment the heap. Another option is copying data into a native-owned buffer.

~~~mermaid
flowchart TD
    A["Managed object"]
    B{"How does native need to access it?"}
    C["Runtime handle"]
    D["Short-scoped pin"]
    E["Copy to native buffer"]
    F["Native call"]
    G["Release handle / unpin / free copy"]
    A --> B
    B --> C
    B --> D
    B --> E
    C --> F --> G
    D --> F
    E --> F
~~~

Pinning is not an ownership transfer. The runtime still manages the object; pinning only restricts movement within the allowed timeframe.

## 15. Ownership and Lifetime Across the Bridge

The contract must determine:

- Does the VM or native module allocate the data?
- Which party frees it?
- Is data merely borrowed during the call or retained afterward?
- If native code stores a pointer, how long must the caller keep it alive?
- When an async operation is canceled, at what milestone is the buffer freed?
- If a function returns an error after partial allocation, who cleans up?

The safe rule is that the allocating module provides a matching release API, or both sides share an allocator under an explicit contract. Never free a native module's buffer using the VM's allocator or vice versa without guaranteed compatibility.

### 15.1. Borrowed vs. Transferred Data

If the VM lends a buffer to native code, native code must not retain the pointer past the stated lifetime. To keep it, the bridge must copy or use a retain/transfer protocol.

If ownership transfers to a native module, the VM must stop using the buffer at the exact transfer point. The API must clarify whether transfer happens on call entry, upon successful return, or when an async operation completes.

## 16. Opaque Handles and Native Resources

A native library may return handles representing sockets, decoders, database connections, or internal objects. A handle is not necessarily a dereferenceable address; it may be an integer ID or pointer to an opaque structure.

For example:

~~~text
handle = native_create(configuration)
native_execute(handle)
native_destroy(handle)
~~~

The module creating the handle should provide a matching destroy/release function. The VM must not free it directly or read internal layout. Specify rules for null handles, double-destroy, concurrent use, and post-destroy state.

## 17. Callbacks from Native Code Back into the VM

Interop is not solely VM → native. A native library may need to call back into the VM on work completion, event emission, or data requests.

Bridges commonly build a **callback trampoline**: native code invokes a function pointer supplied by the bridge; the trampoline locates the proper VM/runtime context, switches threads if necessary, converts arguments, and invokes the managed callback.

Contracts must specify:

- Which thread does the callback run on?
- Is that thread already attached to the VM?
- Can callbacks run concurrently or re-enter the API?
- Does the callback context live until unregistration or until completion?
- Who keeps the callback object alive against GC?
- Does unregister wait for in-flight callbacks to finish?

## 18. Native Threads and VM Thread Attachment

Threads created by the VM typically already have a runtime context. However, a native library may spawn its own OS threads and then invoke a callback into the VM. Such threads may need to **attach** to the VM before calling managed APIs.

In some runtimes, a native thread must:

1. Attach to the VM or interpreter.
2. Obtain a thread-local runtime context.
3. Create/retain handles to managed objects if needed.
4. Invoke callbacks or runtime operations via permitted APIs.
5. Release local references and detach upon completion if required by contract.

Not every runtime lets native threads attach freely. Some require callbacks to be dispatched onto a runtime-managed dispatcher or thread.

### 18.1. Thread Affinity

Some OS APIs or native libraries require calls from the thread that created an object or a dedicated thread. The bridge must preserve thread affinity or marshal work back to the proper dispatcher. Simply attaching to the VM does not satisfy a native library's thread-affinity constraints.

## 19. Blocking Native Calls and VM Schedulers

A native call can block for a long time waiting on disk, network, locks, or devices. If invoked on a critical VM thread, it can stall an event loop, tie up a worker pool, or prevent other tasks from running.

Runtimes may provide mechanisms to mark threads as entering native/blocking state, use dedicated thread pools, or expose async APIs so primary workers are not blocked. Still, the bridge needs to know whether a native call can block and whether it can be canceled.

### 19.1. Blocking Can Impact Garbage Collection

Some VMs require threads to pass safepoints or report suitable states so GC can pause/scan threads. If a native call holds a thread in a state unknown to the runtime or retains improperly pinned/handled managed pointers, GC can be delayed or fail to operate safely.

Use runtime-provided transition/critical-region APIs. Never assume a native thread can hold raw managed pointers while the VM performs GC.

## 20. Exceptions and Errors Across the Boundary

A VM may use exceptions; a native library may use error codes, `errno`, status objects, or its own exception mechanism. Exceptions or unwinding mechanisms should not cross an ABI boundary if both sides do not share the same runtime and exception ABI.

A bridge may:

- Translate native error codes into VM exceptions.
- Convert managed exceptions into error objects/statuses before returning to native code.
- Store error info in thread-local error state.
- Return a result object containing status and payload.

### 20.1. Do Not Ignore Native API Error State

Some APIs report errors via return values; others use out parameters or thread-local error codes. The bridge must read error state immediately per contract before another call overwrites it. Ignoring it can leave the VM consuming invalid data or reporting misleading causes.

### 20.2. Exceptions Must Not Unwind Arbitrarily Through Native Frames

If a managed callback throws an exception while invoked by a native library, the bridge must catch and translate the error per protocol. Unwinding through unsupported native frames can corrupt stacks, skip cleanup, or cause undefined behavior.

## 21. Asynchronous Native Operations

A native API may submit work and return immediately. Completion occurs later on another thread or event source. The bridge must keep required references alive until completion:

- Input buffers.
- Callbacks and callback contexts.
- Native handles.
- VM global/persistent references.
- Cancellation state.

If the VM returns a future/promise/task, the bridge must convert completion into exactly one terminal outcome and handle races between completion and cancellation.

~~~mermaid
sequenceDiagram
    participant V as VM
    participant B as Bridge
    participant N as Native async API
    V->>B: submit request
    B->>B: retain/pin/copy resources
    B->>N: start operation
    N-->>B: return operation handle
    Note over N: Work continues asynchronously
    N-->>B: completion callback
    B->>B: attach thread / convert result
    B-->>V: complete future/task
    B->>B: release retained resources
~~~

If a completion callback can arrive after the caller has timed out, the bridge must still handle the late result and clean up exactly once. Do not free callback contexts immediately after issuing a cancel request unless the native API guarantees the operation has stopped.

## 22. Reentrancy and Deadlocks

A native function can call a callback into the VM; that callback may invoke another native function or re-enter the same API. This is **reentrancy**. If the bridge holds an internal lock across the native call, the callback might try to re-acquire the lock and deadlock.

Guidelines:

- Avoid holding bridge locks while calling native code or uncontrolled callbacks.
- Define which APIs are reentrant and which are not.
- Specify which threads are permitted to invoke callbacks.
- Avoid calling into the VM from unattached threads.
- Establish a lock ordering across the VM, bridge, and native library.
- Handle nested callbacks and exceptions per contract.

Do not assume a native call is a simple synchronous block; it may call back into the VM before returning.

## 23. Loading Native Libraries and Resolving Symbols

Before calling functions, the runtime or application typically must load a native module and resolve symbols. Errors that can arise:

- Library or one of its dependencies not found.
- Binary targets the wrong CPU architecture or format.
- Symbol not exported or name-mangled differently.
- Incompatible ABI version.
- Missing native runtime or system dependencies.
- Insufficient file/module access permissions.

Successful loading does not guarantee init logic succeeded. Similarly, resolving a symbol does not prove function signatures, struct layouts, or semantic versions match.

### 23.1. Library Search Paths and Dependency Resolution

Native loaders may search via search paths, system directories, application directories, or platform configuration. Ambiguous search paths can cause a program to load the wrong version or an untrusted module controlled by someone else.

For security-sensitive applications, use controlled paths and loading policies, verify binary provenance, and restrict untrusted search directories.

## 24. Security Boundaries and Capabilities

Native code typically runs in the same process as the VM and shares nearly all process privileges. If a native library is buggy or malicious, it can read/write VM memory, invoke OS APIs, open files, or make network connections with process permissions.

Therefore, an in-process bridge is normally a **compatibility boundary**, not a complete security sandbox.

When untrusted code must be isolated:

- Run native components in a separate process.
- Use IPC with a restricted protocol.
- Run inside an OS sandbox/container with least privilege.
- Expose only required capabilities.
- Validate data and enforce size limits at the boundary.
- Verify library signatures/provenance where appropriate.

### 24.1. Validate All Data Crossing the Boundary

Do not trust lengths, enums, pointers, handle IDs, or strings from a native module if they could be invalid or tampered with. Check ranges, nullability, overflow, encoding, and handle state before use inside the VM.

An arbitrary native pointer cannot be made safe merely by a non-null check; the bridge needs to know who owns the memory region, its size, and whether it remains valid.

## 25. Portability Across Operating Systems and Architectures

Native interfaces are usually platform-dependent:

- Windows, Linux, macOS, and BSD differ in loaders, calling conventions, and system APIs.
- x86-64, ARM64, and other architectures have distinct ABIs, alignments, and register rules.
- 32-bit and 64-bit differ in pointer widths and data models.
- Encodings, paths, handles, and error codes can differ.
- Native libraries may only be built for a subset of platforms.

Cross-platform applications should place native interop behind a stable abstraction. Business logic calls a common interface; each platform provides its own binding/adapter. Avoid leaking native layouts or error codes throughout the entire application.

## 26. Performance of Bridge Calls

The cost of a native call can include:

- Dispatch through runtime and bridge.
- Type, permission, and state checks.
- Marshalling/unmarshalling.
- Copying or pinning buffers.
- Thread switching or attach/detach.
- GC/safepoint state transitions.
- Context transitions between managed and native code.

For a compute-heavy function, bridge cost may be negligible relative to work done. For millions of tiny calls, overhead can become a bottleneck.

### 26.1. Batching

Instead of calling native code per element:

~~~text
for item in items:
    native_process_one(item)
~~~

data can be grouped:

~~~text
native_process_batch(items, count)
~~~

Batching reduces boundary crossings, yet requires checking batch sizes, latency, memory footprint, and per-element error reporting. Do not batch if the API needs immediate interactive feedback or each element has side effects requiring individual acknowledgment.

### 26.2. Copy, Pin, and Zero-Copy

Copying simplifies lifetimes at the cost of CPU/memory bandwidth. Pinning avoids copies yet can impact GC. Zero-copy can reduce overhead yet demands stricter ownership, alignment, and lifetimes. No option is universally optimal; measure with realistic workloads.

## 27. Crashes and Native Failures

A managed exception inside a VM can normally be caught per runtime semantics. However, segmentation faults, access violations, heap corruption, or severe native errors can bring down the entire process hosting the VM.

A bridge does not automatically isolate native faults. Catching certain OS exceptions/faults does not mean process state can be safely recovered; continuing execution after heap corruption can corrupt data.

If a native component is untrusted or requires fault isolation, use a process boundary and IPC. Separate processes provide a far stronger fault boundary than function calls within the same address space.

## 28. Testing Native Bridges

A binding must be tested for data types, lifetimes, and abnormal scenarios:

- Boundary values, overflow, and invalid enums.
- Empty strings, Unicode, embedded nulls, and bad encodings.
- Null buffers, zero-length buffers, insufficient capacity, and alignment.
- Native errors, exceptions, and partial initialization.
- Synchronous, asynchronous, nested, and concurrent callbacks.
- Thread attach/detach and shutdown while callbacks are pending.
- GC occurring while native operations hold data.
- Cancel/complete races and late callbacks.
- Loading wrong library versions or missing symbols.
- Multi-threaded stress tests and repeated load/unload cycles.

Address sanitizers, memory checkers, leak detectors, runtime verifiers, and native debuggers can help. Test on every supported OS/architecture because ABI mismatches may manifest on only one platform.

## 29. Diagnosing Interop Failures

When a native call fails, inspect layer by layer:

| Layer | Question |
|---|---|
| Load | Right library, architecture, and dependencies? |
| Symbol | Does the symbol exist with the right version? |
| ABI | Do calling convention, widths, alignment, and layouts match? |
| Marshalling | Are encoding, length, nullability, and ranges right? |
| Ownership | Who allocates, who releases, is lifetime still valid? |
| GC | Are objects kept alive or pinned properly? |
| Thread | Is the thread attached and matching affinity? |
| Callback | Is context alive, is the callback reentrant? |
| Error | Are native errors read and translated properly? |
| Security | Are modules and inputs trusted, and permissions right? |

### 29.1. Symptoms and Investigation Directions

- **Immediate crash on call:** check signatures, calling convention, pointers, and ABI mismatches.
- **Crash after GC:** check raw pointers to managed objects, pinning, and handle lifetimes.
- **Corrupted Unicode:** check encoding, terminators, and length units.
- **Heap corruption during cleanup:** check allocator/deallocator mismatches or double-free.
- **Callback crash on background thread:** check attachment, thread affinity, and callback context.
- **Shutdown hang:** check running callbacks, lock ordering, and non-quiescent operations.
- **Fails only on 32-bit/ARM64:** check pointer widths, alignment, and architecture-specific ABI.
- **Wrong library loaded:** check search paths, dependencies, and version resolution.
- **VM hangs during native call:** check blocking calls on critical threads or reentrant deadlocks.

## 30. Common Misconceptions

**"A native interface is a system call."** No. A bridge can call user-mode libraries; those libraries may in turn call system calls.

**"Matching function names mean ABI compatibility."** No. Calling conventions, widths, alignment, layouts, and versions can differ.

**"Managed objects can pass raw pointers straight to native code."** Unsafe if GC can move or reclaim objects; use handles, pinning, or copies.

**"Pinning transfers ownership to native code."** No. The VM still manages the object; pinning only keeps its address fixed within scope.

**"Native calls always run on VM-safe threads."** No. Native threads may need to attach or marshal callbacks onto runtime threads.

**"Exceptions can cross any ABI."** No. Explicit error translation rules and unwind boundaries are required.

**"Canceling an async native operation means callbacks cannot arrive anymore."** No. Follow completion/cancellation contracts and wait for quiescence when needed.

**"An in-process native library is sandboxed."** No. Native code usually shares access to the same address space and process privileges.

**"Using FFI is always faster than IPC."** No. Marshalling, copying, thread transitions, and call frequency can create substantial overhead; IPC also provides isolation.

**"Loading a library successfully means every symbol is safe to call."** No. Symbols must be resolved and checked for ABI/version/signature compatibility.

## 31. Self-Check Scenarios

**Scenario A — Distinguishing boundaries.** A VM calls a function in a compression library running in the same process. Is this necessarily a system call? **No.** It is a native call across a bridge; the library may run entirely in user mode.

**Scenario B — ABI mismatch.** The VM passes a 64-bit integer while the native function declares 32-bit. What is the risk? **Truncation, wrong arguments, or ABI violation**, depending on calling convention and binding.

**Scenario C — GC.** Native code holds a raw pointer to a managed array while the VM runs compacting GC. Which mechanism is needed? **Handles, scoped pinning, or copying to a native buffer.**

**Scenario D — Ownership.** A native library allocates an output buffer. Should the VM free it using its own allocator? **No.** Use the release function or allocator specified by the library.

**Scenario E — Callbacks.** A native library spawns its own thread and invokes a VM callback. What must be verified? **Thread attachment, thread affinity, callback context lifetime, and synchronization rules.**

**Scenario F — Blocking.** A native call blocks on a device for 20 seconds on the event-loop thread. What is the likely consequence? **The event loop stalls and other tasks cannot run; an async API or appropriate thread is needed.**

**Scenario G — Exceptions.** A managed callback throws an exception while called by a native library. What should be done? **Catch at the bridge and translate to an error/result per ABI; never unwind arbitrarily through native frames.**

**Scenario H — Async cancellation.** The caller times out yet the native completion callback may still arrive. When can buffers/contexts be released? **After the native API confirms no further access or callbacks have reached quiescence per contract.**

**Scenario I — Security.** An untrusted native plugin is loaded into the VM process. Can a bridge alone turn it into a sandbox? **No.** Process isolation and OS sandboxes/capabilities are required for security boundaries.

**Scenario J — Portability.** A binding works on x86-64 yet fails on ARM64. What should be inspected? **ABI, alignment, pointer width, calling convention, layout, and build target.**

## 32. Takeaways

A VM/native bridge is the layer transferring calls and data between a runtime and native code. It differs from system calls and IPC: native functions can execute directly in user mode within the same process, whereas system calls enter the kernel and IPC crosses process/machine boundaries. The bridge must honor ABI, marshalling, encoding, calling conventions, ownership, and error contracts on both sides.

Pay close attention to managed objects, GC, and lifetimes: use handles, bounded pinning, or copies rather than holding unguaranteed raw pointers. Callbacks and native threads need thread attachment, context lifetimes, and reentrancy rules; async operations must keep resources alive until completion/quiescence. In-process native code can crash the VM and is not a sandbox. Place interop behind clean abstractions, verify versions/architectures, measure boundary overhead, and use process isolation when reliability or security boundaries are required.
