# Runtime Responsibilities for Code, Memory, Resources, and Errors

A program can be syntactically valid and compile cleanly, yet still fail to run, produce wrong results, run out of memory, leave files open, or crash midway due to an error. The reason is that **program code describes only part of behavior**; when a program actually runs, mechanisms are also needed to begin execution, maintain state, use system resources, and handle failures. Those supporting mechanisms, to varying degrees, form the program's **runtime**.

This lesson belongs to the **Runtime Scope** chapter in the **RUNTIME_FUNDAMENTALS — Understanding Runtime Independent of Programming Language** module. Here, *runtime* is understood as the components and mechanisms serving **software execution in general**, not tied to one language or technology stack. A system may have a very thin runtime, or an extensive execution environment with a virtual machine, memory manager, and dedicated scheduler.

After this lesson, you will be able to:

- Explain how the runtime participates in the code execution lifecycle.
- Distinguish responsibilities for **memory** from responsibilities for **resources** such as files, sockets, and threads.
- Describe how the runtime participates in detecting, propagating, and cleaning up when errors occur.
- Identify responsibility boundaries among **application code**, **runtime**, and **operating system** when analyzing an incident.

## 1. Understanding the Word "Responsibility" Correctly

**Runtime** is the collection of mechanisms supporting a program while it runs. Depending on the architecture, this collection may include runtime support libraries, memory allocators, function-call managers, error handlers, interpreters, virtual machines, just-in-time compilers, task schedulers, or other components. Not every program has all of the above components.

"The runtime is responsible" does not mean "the runtime does everything on its own" or "the runtime guarantees the program will never fail." Three levels should be separated:

1. **Providing mechanisms:** for example, providing an operation to request memory allocation or a way to represent errors.
2. **Enforcing mechanisms per contract:** for example, allocating a memory region if conditions allow, or managing an object's lifetime if the execution model includes that mechanism.
3. **Ensuring business outcomes:** for example, that processed data is accurate, files are saved intact, and users receive sensible responses. This level belongs largely to application logic, even with runtime support.

| Aspect | Runtime typically participates in | Application still must decide |
|---|---|---|
| **Code** | Setting up the run environment; supporting function calls, loading/executing, or dispatching code per execution model | Algorithms, processing flow, business correctness |
| **Memory** | Allocating or assisting allocation; managing execution structures; possibly automatic reclamation | How much data to keep, how long to keep it, avoiding unnecessary references or allocations |
| **Resources** | Providing ways to open, use, and release resources; coordinating with the OS | When to open, share, close; limits; policies when operations fail |
| **Errors** | Representing and detecting certain error classes, signaling errors, supporting cleanup and diagnostics | Which errors are recoverable, whether to retry, whether to roll back, what to tell the user |

The boundaries above shift with the type of runtime. For example, program loading may be handled by the OS loader; a managed runtime may verify and execute code inside a virtual machine; whereas a native program may directly perform many operations through coordination between machine code and the OS.

### Where Does Runtime Sit in the System?

```mermaid
flowchart TD
    A["Application code and logic"] --> B["Execution support mechanisms (runtime)"]
    B --> C["Operating system services"]
    C --> D["Hardware"]
    A -. "May call directly depending on architecture" .-> C
    B -. "Some mechanisms live inside compiled code or libraries" .-> A
```

This is a **conceptual model**, not a mandatory diagram for every program. In practice, runtime, standard libraries, compiled code, and OS services can interleave. For instance, a file read operation typically goes through an API or library on the program side before reaching a system call so the OS accesses the file.

## 2. Responsibilities for Code: Bringing a Program into an Executable State

### 2.1. Preparation and Startup

Before main logic begins, the execution system may have to:

1. **Load required code parts:** locate the executable or module, bring required parts into the execution space, and link dependent components.
2. **Create the run context:** prepare the process or container holding the program; set up certain memory regions, stacks, initial state, and configuration data.
3. **Initialize runtime services:** such as memory allocator structures, type tables or metadata, task schedulers, error-handling mechanisms, or shared objects, if the architecture requires them.
4. **Transfer control to the entry point:** run initialization logic and then reach the designated application code.

Not all steps are performed by a single runtime component. The operating system, dynamic linker, startup libraries, interpreter, and virtual machine may divide this work. For a program compiled to machine code, the CPU can directly execute most instructions; in other models, an engine is needed to read, translate, or coordinate code at runtime.

### 2.2. Supporting Execution Throughout the Program Lifecycle

Once the program has started, a runtime may participate in:

- **Implementing calling conventions:** passing arguments, managing call frames, saving temporary state, and returning results. Part of this responsibility may be handled by the compiler and machine code.
- **Linking and accessing components:** locating libraries, symbols, modules, or methods as needed; some systems do this before running, others during execution.
- **Providing common services:** string operations, collections, time, buffers, I/O, or similar services if supported by the runtime.
- **Coordinating concurrent execution:** organizing threads, tasks, coroutines, or event loops if the runtime implements such mechanisms. Granting CPU time to OS threads still belongs to the OS scheduler.
- **Monitoring or optimizing execution:** profiling, interpreting, runtime type checking, or just-in-time compilation in architectures with those features.

Two programs can perform the same feature while taking different execution paths:

| Model | Typical path from code to execution | Key point to remember |
|---|---|---|
| Native machine code | Compiled code → loader/startup → CPU execution | May still require runtime libraries, allocators, and OS services |
| Virtual machine or managed runtime | Intermediate code or modules → execution environment → interpret/compile/execute | Runtime often handles extra verification, object management, or scheduling |
| Interpreter | Input code → interpreter → corresponding execution operations | The interpreter is a central part of the execution path |
| Embedded or specialized environment | Code and supporting services packaged per device capabilities | May lack the full services of a general-purpose OS |

A model's name does not predetermine every feature. **Having a runtime does not imply having a virtual machine, garbage collector, JIT compiler, or asynchronous execution mechanism.**

### 2.3. Ending Execution

When a program finishes or is requested to stop, the runtime environment may assist by invoking shutdown code, passing an exit status code outward, freeing certain structures, and handing the process back to the OS to reclaim OS-managed resources.

However, sudden crashes, power loss, forced termination, or hardware faults can prevent normal cleanup code from running. Therefore, **proper startup and proper shutdown** are shared responsibilities across the runtime, application, and system.

## 3. Responsibilities for Memory: Where State Lives and Data Lifetimes

Memory is where code, data, variables, objects, and temporary state reside during execution. Runtime responsibilities for memory are understood through two questions: **where to obtain memory regions** and **when those regions can be reused or reclaimed**.

### 3.1. Different Memory Regions Have Different Roles

| Memory region type, in common models | Role | Who participates in management? |
|---|---|---|
| Code and static data | Holds instructions, constants, long-lived data | Build tools, loader, OS, and runtime depending on model |
| Execution stack | Stores call info and local data tied to execution frames, in stack-based architectures | Compiled code, calling convention, runtime, and OS |
| Dynamic allocation area (*heap*) | Holds data created at runtime with flexible lifetimes | Allocator; may include a garbage collector or other reclamation mechanism |
| Off-heap or mapped regions | Native buffers, shared memory, memory-mapped files, etc. | Runtime APIs, libraries, application, and OS |

These concepts are useful for analysis, yet they are not a fixed physical layout for every machine, language, or environment. Operating systems usually manage **virtual address spaces**, mapping and protecting memory pages; allocators and runtimes manage memory usage requests at the program layer.

### 3.2. Allocation, Usage, and Reclamation

A typical allocation lifecycle consists of:

```mermaid
flowchart LR
    A["Request memory"] --> B{"Can allocate?"}
    B -- "Yes" --> C["Receive memory region"]
    C --> D["Use data"]
    D --> E["No longer needed"]
    E --> F["Reclaim / allow reuse"]
    B -- "No" --> G["Report failure or trigger handling policy"]
```

There are two major families of mechanisms, along with many intermediate variants:

- **Explicit or scope-based reclamation:** the program, library, or lifetime rules determine when memory is freed. Timing is critical: freeing too early can leave invalid references; freeing too late can hold memory unnecessarily.
- **Automatic reclamation:** the system determines which data is no longer needed and can reclaim its region, often via a garbage collector. This approach does not guarantee memory is reclaimed immediately when the application loses interest, nor does it prevent the application from accidentally **retaining references** to unneeded data.

Some environments combine multiple mechanisms: regular objects are managed automatically, while specialized buffers or memory allocated by system libraries must be freed according to different rules.

### 3.3. What Can and Cannot the Runtime Do?

The runtime can provide ways to request memory, manage object layouts, check certain accesses, detect out-of-memory conditions, or organize reclamation depending on architecture. However, the runtime **cannot decide on its own which business data is valuable to retain**. If an application inserts millions of records into a cache without bounds, that data may still be considered in use.

Common situations:

- **Memory leaks:** memory regions are no longer useful yet are not reclaimed, or data remains unintentionally referenced.
- **Memory spikes:** the program allocates too many objects or buffers simultaneously, even if they are eventually reclaimed.
- **Invalid accesses:** in models permitting direct memory manipulation, code can read/write out of bounds or use freed regions.
- **Management overhead:** continuous allocation, fragmentation, or garbage collection can affect latency and throughput.

**Crucial distinction:** "No longer using in-memory data" and "having released off-memory resources" are two different matters. An object representing a file can become unreferenced while the underlying file still needs to be closed properly.

## 4. Responsibilities for Resources: Acquiring, Using, and Returning

**Resources** are things a program needs to operate that are bounded or have their own lifecycles: files, network sockets, database connections, synchronization locks, threads, timers, devices, OS descriptors, and specialized memory regions. Some resources live outside the program's memory.

### 4.1. What Role Does the Runtime Usually Play?

The runtime or support libraries may provide APIs to create, open, read, write, wait on, close, or destroy resources; forward requests to the OS; manage *handle* tables or buffers; and assist cleanup when an execution block ends.

Meanwhile, the **operating system** usually owns underlying mechanisms such as file, process, socket, and device management. The application decides which resources to hold, for how long, and how to react when a resource cannot be acquired.

A healthy lifecycle looks like this:

```text
Unowned
    │ request open / create / allocate
    ▼
Owned ──────► In use ──────────► Completed or errored
    ▲                                   │
    └─────────── still needed ──────────┤
                                        ▼
                                 Close / return
                                        │
                                        ▼
                                    Released
```

| Resource | When acquired | When to return | Symptoms if held too long |
|---|---|---|---|
| File | Opened for read/write | When operations finish or cannot continue | Exhausted open-file limit; buffered data not flushed |
| Network connection | Created or accepted | When session ends, errors, or is canceled | Connection exhaustion; lingering sockets; slow service |
| Database connection | Borrowed from pool or opened fresh | Returned to pool/closed when transaction ends | Other requests wait for a connection |
| Synchronization lock | Acquired access to shared data region | When exiting the protected critical section | Other threads blocked or hung |
| Thread/task | Work launched | When finished, canceled, or reclaimed per support mechanism | Accumulation of work, memory, and scheduling overhead |

The word "return" means different things: **closing** a physical connection, **returning to a pool** a reusable connection, and **releasing** a lock are distinct actions. The goal is ending ownership in accordance with the resource's contract.

### 4.2. Cleanup on Error Must Be Designed Upfront

Consider language-syntax-independent pseudocode:

```text
source = open_resource("source_file")    // This operation may fail
target = NOT_OPENED
buffer = NOT_ALLOCATED

try:
    target = open_resource("target_file")
    buffer = allocate_buffer(64_KiB)

    while has_data(source):
        read_into(source, buffer)
        write_into(target, process(buffer))

    finish_write(target)
finally:
    cleanup_each_resource_independently(
        buffer_if_needs_reclaim,
        target_if_opened,
        source
    )
```

This is **pseudocode**: `try`/`finally` represents having a cleanup branch executed when work exits scope normally or via failure. Depending on the environment, the actual mechanism might be scope-based management, explicit closing, cleanup callbacks, or another construct. A correct implementation must also handle the case where **cleanup itself fails**, so failing to close one resource does not accidentally block closing the remaining resources.

Three principles apply across many types of runtimes:

1. **Define ownership:** whoever opens is responsible for closing, or there is an explicit handoff rule.
2. **Attach release to every exit path:** normal completion, error reporting, task cancellation, timeout, and graceful shutdown.
3. **Bound resources:** connection counts, concurrent tasks, buffer sizes, and timeouts must have sensible limits.

One should not rely on a garbage collector or object finalizers to close all types of resources promptly. Those mechanisms, if present, may run late or not run at all when a process terminates abruptly.

## 5. Responsibilities for Errors: Detecting, Signaling, and Maintaining Consistent State

A **runtime error** is a condition that prevents an operation from succeeding under expected terms, or causes a program to violate a safety or correctness rule while executing.

A runtime can help detect errors, package error details, propagate errors to callers, halt an execution branch, run cleanup logic, or terminate the program. However, the runtime cannot autonomously decide the appropriate business policy for every failure.

### 5.1. Classifying to Determine Who Handles It

| Situation | What can the runtime/OS report? | What must the application decide? |
|---|---|---|
| File not found | Failure result or error signal from open operation | Report missing input, pick default data, or stop |
| Out of allowed memory | Allocation failure, runtime error, or process termination depending on environment | Reduce data volume, throttle work, reject requests, or stop safely |
| Network connection lost | Read/write failure, closed connection, timeout | Controlled retry, cancel work, or return error to caller |
| Invalid memory access | Safety check, hardware/OS access fault, or corrupted state | Do not assume safe recovery; fix root cause |
| Invalid input | May simply be a validation result produced by app code | Explain error to user, ask to correct data |
| Write operation only partially completes | Partial result or I/O error | Continue, roll back, recreate, or mark data incomplete |

**Application errors** such as "invalid order" may not be runtime errors at all. Conversely, **system errors** such as running out of file descriptors are resource issues that the runtime may forward to the application. Distinguish **the source of the fault**, **where it is detected**, and **where the handling decision is made**.

### 5.2. Common Ways Errors Are Propagated

There is no single mandatory error-handling style across all runtimes. Environments may use one or combine several approaches:

- **Return/status values:** functions return success/failure along with data or error codes.
- **Exceptions or special control-flow transfers:** a failed operation transfers control to an error handler; some environments automatically unwind and clean intermediate scopes.
- **Signals, fatal faults, or process termination:** unrecoverable conditions are handed to the OS or terminate execution.
- **Asynchronous error notifications:** failed work is published via tasks, events, channels, or callbacks and is seen only if the caller observes the result.

What the application must ensure is that **error paths are never forgotten**. If a background task fails without anyone observing its outcome, the rest of the service may continue running while part of the work is silently lost.

### 5.3. Cleanup, Recovery, and Diagnostics Are Three Different Tasks

Suppose a program is writing a file when the disk runs out of space:

1. **Error detection/propagation:** the write operation signals that data was not written as requested.
2. **Cleanup:** the program tries to close the file, release buffers, and tear down related resources. Cleanup does not mean the file's contents are valid.
3. **State recovery:** the application decides whether to delete the temp file, retry later, roll back a transaction, or mark the output incomplete.
4. **Diagnostics:** record the cause, operation context, and failure location so operators can investigate.

The runtime can support steps 1, 2, and 4 depending on its capabilities. **Data consistency** in step 3 must be designed at the application and storage layers; catching an error alone cannot automatically undo all changes already made.

Diagnostic information may include error codes, error types, call stacks, timestamps, request identifiers, and related resource operations. Not every environment provides stack traces or the same level of observability. When logging, be careful to avoid placing sensitive data into error messages.

### 5.4. When Safe Recovery Cannot Be Promised

A runtime cannot guarantee a program can keep running safely in every situation. Cases such as memory corruption, severe resource exhaustion, hardware errors, or forced OS termination may prevent error-handling or cleanup code from executing as planned. Durable recovery mechanisms may need to live **outside the process**: supervisors, restarts, durable state persistence, backups, job reprocessing, or other recovery mechanisms.

## 6. Putting All Four Responsibilities Together in a Real Execution Flow

Consider a service that receives a request to process a data file, transforms its contents, and saves an output file. We need not assume which language the service is written in.

```mermaid
flowchart TD
    A["Receive file-processing request"] --> B["Runtime and app code begin processing"]
    B --> C["Open source and target, create buffer"]
    C --> D["Read → transform → write"]
    D --> E{"Outcome?"}
    E -- "Success" --> F["Finish writing and close resources"]
    E -- "Failure" --> G["Propagate error and decide recovery"]
    G --> H["Clean up acquired resources"]
    F --> I["Return result"]
    H --> I
```

Viewing one request from four angles:

| Moment | Code | Memory | Resources | Errors |
|---|---|---|---|---|
| Start | Runtime helps set up handler call context | Allocate temporary data and session info | May accept connection or request handle | Validate inputs and capacity to accept work |
| Read data | Execute read and transformation logic | Allocate buffers, hold data chunks | Open file, read from storage device | Permission denied, missing file, read error |
| Write output | Execute transformation and write logic | Reuse or allocate new buffers | Write, flush buffers, and close file | Out of space, partial write, or interruption |
| Finish | Return result and end context | Reclaim/allow reclaiming memory | Close or return all acquired resources | Report success/failure and output status |

For example: if 90% of the data is read and then writing fails, the program must distinguish three things:

- The in-memory buffer can be freed properly.
- The target file may still exist while containing only **partial** data.
- Whether to publish that file as a valid result is **an application decision**. A common strategy is writing to a temporary file and publishing only after confirming a complete write, within what the filesystem and durability requirements support.

Separating these four responsibilities prevents mistakenly concluding that "closed the file" means "processed successfully" or "no memory leak" means "no resource leak."

## 7. Responsibilities Vary by Runtime Architecture

To avoid attributing one capability to every runtime, always ask **what components this specific runtime includes and what it promises**.

| Question | Common in thin runtimes / native programs | Common in managed runtimes or rich execution environments |
|---|---|---|
| How is code executed? | Machine code runs directly, plus support libraries | Code may be interpreted, verified, further compiled, or managed by an execution engine |
| How is memory reclaimed? | May be explicit, scope-based, or via allocator libraries | May have a garbage collector and object manager; resources still require separate closing |
| Who coordinates concurrent work? | Primarily OS threads or OS mechanisms, possibly with libraries | May have a task scheduler, event loop, or custom concurrency model |
| How are errors represented? | Error codes, return values, signals, or other mechanisms per library/system | May have exceptions, error objects, task failures, or rich diagnostics |

These are **tendencies for comparison**, not absolute boundaries. Native code can use garbage collection or an application-level scheduler; managed runtimes can still call native code and must handle memory outside automatic management.

Additionally, **containers**, **system virtual machines**, and **program runtimes** can appear simultaneously while serving different layers. A container provides packaging and process isolation; inside the container, the program still needs appropriate execution, memory, resource, and error mechanisms. Do not equate the name of a deployment tool with the entirety of an application's runtime mechanisms.

## 8. Applying This When Reading Errors or Monitoring Programs

When a program shows abnormal symptoms, categorizing by **code – memory – resources – errors** helps narrow the area, though it is not yet enough to conclude root cause. A single metric can be influenced by multiple layers.

| Symptom | What to inspect | Why not jump to conclusions |
|---|---|---|
| Program fails to start | Paths, permissions, dependency libraries, runtime environment, input config | Failure can happen before main logic runs |
| Process memory grows steadily | Retained object counts, buffer sizes, native memory, caches, how runtime manages heap | Memory reported by the OS need not equal live object volume |
| Exceeded allowed file/connection limit | Open handle counts, resource-closing paths, system limits, hold durations | Memory garbage collection does not mean handles were released |
| Slow responses, high CPU | Algorithms, workload, allocations, lock contention, GC pauses, or task scheduling | Slowness can stem from app logic, runtime, or OS |
| Requests fail while process stays alive | Task results, logs, error propagation paths, retry mechanisms | A localized failure may be isolated without stopping the whole program |
| Process stops unexpectedly | Exit code, OS signals, fatal faults, resource exhaustion, supervisor policies | Cleanup code does not always get to run |

When investigating, you can follow this order:

1. **Locate the failure point:** at startup, during processing, during system interaction, or during shutdown?
2. **Identify the affected subject:** running code, memory region, handle, task, or data state?
3. **Check the contract at that layer:** what did the application request, what did the runtime guarantee, and what did the OS report?
4. **Trace recovery and cleanup paths:** are resources returned, errors logged, and data preserved?
5. **Measure and reproduce under control:** correlate logs, memory usage, connection/file counts, and observed outcomes.

## 9. Misconceptions to Avoid

| Misconception | More accurate understanding |
|---|---|
| "If compilation succeeds, the program will definitely run." | Compilation checks and transforms code under certain rules; loading, dependencies, permissions, resources, and runtime data can still fail. |
| "Every runtime has a garbage collector." | Memory management and reclamation take many forms; the specific mechanism depends on the architecture. |
| "With a garbage collector, there's no need to close files/connections." | Reclaiming memory regions differs from releasing off-memory resources; closing timing must be managed. |
| "If the runtime catches an error, it can recover automatically." | Detecting or propagating an error is not enough to decide how to restore data or guarantee safe continuation. |
| "If an error occurs in the runtime, the runtime must be buggy." | The runtime may simply be where the consequence of an application bug, bad input data, or OS error is detected or forwarded. |
| "Runtime and operating system are the same thing." | The two layers are closely related yet have distinct responsibilities; a program relies on multiple components collaborating to execute. |

## 10. Remember and Apply

The four responsibility groups can be remembered via four questions:

- **Code:** *Who brings the program's instructions into execution, and how?*
- **Memory:** *Where does data reside, who allocates it, and when is it reclaimed?*
- **Resources:** *What does the program hold, and when is it returned?*
- **Errors:** *How are failures detected, propagated, cleaned up, and resolved?*

The runtime provides vital execution mechanisms so a program can operate, yet its exact scope **depends on the execution environment**. Good design understands both what the runtime supports and the commitments the application must uphold itself, especially when failures strike mid-way: memory may be reclaimed and resources may be returned, yet **the correctness and consistency of results** must still be verified independently.
