# Stack Unwinding on Errors or Exiting Control Flow

When a program makes nested function calls, each call typically creates an **execution frame** (*stack frame*) to hold necessary information such as the return point, local data, and call state. When a function finishes normally, its frame is reclaimed and control returns to the caller. However, when an error propagates upward through multiple functions, the system may have to exit several consecutive frames while performing necessary cleanup steps. That process is commonly called **stack unwinding**.

Stack unwinding is a vital part of control flow and runtime behavior. It involves restoring function call state, releasing resources, running cleanup actions, and finding a location able to handle the error. Specific mechanisms depend on the environment: some runtimes support exceptions, some environments return status codes, and some systems use task cancellation or non-local control transfers.

In the **RUNTIME_FUNDAMENTALS** module, this content addresses the runtime of programs and software in general, **independent of any specific programming language**. Syntax and conventions differ, yet the core questions remain the same: which frames must be exited, what state needs restoration, which resources must be cleaned up, and where will the error be delivered?

## 1. The Call Stack and Execution Frames

### 1.1. Why Does a Program Need a Stack?

A program often calls other functions or procedures to break work into smaller pieces. When a function calls another, the system must remember **where to continue after the called function completes** and retain necessary state for each invocation.

The **call stack** typically stores execution frames on a last-in, first-out (LIFO) basis. The most recently created frame is generally processed and reclaimed first.

~~~text
main()
  └─ process_request()
       └─ read_data()
            └─ decode_message()

Call stack (top shown upward, illustrative)
┌──────────────────────────────┐
│ Frame decode_message()       │ ← active call
├──────────────────────────────┤
│ Frame read_data()            │
├──────────────────────────────┤
│ Frame process_request()      │
├──────────────────────────────┤
│ Frame main()                 │
└──────────────────────────────┘
~~~

A stack frame may contain:

- Return address or continuation position after the call.
- Parameters, local data, or references to that data.
- Registers to save and restore per calling convention.
- Information supporting exception handling, debugging, or stack unwinding.
- Temporary slots and other control info depending on architecture.

Not every value is required to sit on the stack. Compilers or executors can hold values in registers, omit frames, merge calls, or store part of state elsewhere. The stack frame is a useful model for understanding control flow, not an immutable physical diagram.

### 1.2. When a Call Completes Normally

When a function returns normally, the environment restores the caller's state and transfers control back to the continuation point:

~~~text
Before child_fn() returns:
┌────────────────────┐
│ Frame child_fn()   │ ← top
├────────────────────┤
│ Frame caller_fn()  │
└────────────────────┘

After child_fn() returns:
┌────────────────────┐
│ Frame caller_fn()  │ ← top
└────────────────────┘

Control continues immediately after the call site.
~~~

This is **frame reclamation on return**. In a narrow sense of the term, stack unwinding emphasizes exiting multiple frames due to exceptions or non-local control transfers. In a broader sense, it can also refer to gradually restoring the stack as calls complete.

### 1.3. Stack Frames and Resources Are Not the Same Thing

A stack frame can hold pointers to open files, held locks, or dynamically allocated memory. When the frame is reclaimed, the bytes of the frame no longer belong to that call; however, this **does not automatically guarantee every resource pointed to is released**.

For example:

- A local variable holding an integer usually needs no special cleanup action.
- A variable holding a file handle may require calling a close operation.
- A reference to heap memory may need to be returned to an allocator.
- A synchronization lock must be released before the thread leaves the protected region.

Therefore, proper stack unwinding typically must coordinate **frame restoration** with **resource cleanup** according to runtime and application rules.

## 2. What Is Stack Unwinding?

### 2.1. Defined Through a Propagating Error

Suppose `main` calls a processing function, which calls file reading, and file reading calls decoding. If decoding detects invalid data and raises an exception, yet lacks an appropriate handler in the current frame, the error may propagate backward up the call chain.

**Stack unwinding** is the process of exiting active frames in order from the frame closest to the point of origin toward callers, until finding a place that handles the error or running out of eligible frames. Along the way, the runtime may execute cleanup actions attached to each frame.

~~~text
main()
  └─ process()
       └─ read_file()
            └─ decode()  ──► raises error
                  │
                  ▼
             exit frame decode
                  │
                  ▼
             exit frame read_file
                  │
                  ▼
             exit frame process
                  │
                  ▼
          find handler in main
                  │
                  ▼
           resume at handler
~~~

This example assumes intermediate frames do not handle the error. If a frame has a matching handler, the search stops there and control transfers to the handler after required cleanup steps.

### 2.2. Two Separate Tasks: Finding a Handler and Exiting Frames

A helpful conceptual model separates exception handling into two questions:

1. **Locating the handler:** does any frame along the call chain have a handler matching this error type?
2. **Unwinding the stack:** once the target handler is known, which frames must be exited and which cleanup actions run before transferring there?

Some native runtimes use a two-phase handling mechanism: a search phase locates the handler, and an unwind phase performs cleanup and transfers control. Other runtimes organize steps differently or combine them. One should not assume all systems have two separate implementation phases.

### 2.3. Unwinding Does Not Necessarily Clear the Entire Stack

If an error is handled in a function midway up the call chain, only frames above the handling frame need to be exited. Frames underneath remain active and the program can continue after the handler finishes.

If no matching handler is found, the exception may become an unhandled error. The system may then terminate the thread, terminate the process, log the error, or apply a custom policy. This does not mean all application resources were cleaned up in the normal way.

## 3. A Frame-by-Frame Trace Example

Suppose a program has the call chain:

~~~text
main()
  └─ generate_report()
       └─ read_data()
            └─ parse()
~~~

Each function manages a resource:

- `main` owns a configuration object.
- `generate_report` opens an output file.
- `read_data` holds a lock protecting a buffer.
- `parse` detects bad data and raises an error.

If the error is handled in `main`, stack unwinding can be pictured as:

| Order | Frame exited | Cleanup required before exiting | State after step |
|---:|---|---|---|
| 1 | `parse()` | Release temporary data or local state needing cleanup | `read_data()` becomes top frame |
| 2 | `read_data()` | Release buffer lock | `generate_report()` becomes top frame |
| 3 | `generate_report()` | Close or handle output file per policy | `main` becomes top frame |
| 4 | Do not exit `main` | Handler logs or reports error | Program continues inside `main` |

This order goes from innermost frame outward. Specific cleanup order inside a frame typically obeys runtime conventions or resource-management mechanisms. If a function sets up multiple nested resources, many mechanisms clean them up in reverse order to ensure dependencies are dismantled properly.

### 3.1. Illustrative Pseudocode

~~~text
function main:
    config = create_config()

    try:
        generate_report()
    catch error:
        log_error()

function generate_report:
    file = open_output_file()
    read_data()
    write_report(file)

function read_data:
    lock = acquire_buffer_lock()
    data = read()
    parse(data)
    release_lock(lock)

function parse(data):
    if data_is_invalid:
        raise_error
~~~

The snippet only illustrates intent. In a real implementation, if an error occurs before `release_lock`, releasing the lock must be bound to a reliable cleanup mechanism; otherwise, other threads could block indefinitely. Likewise, the output file needs a policy to close or discard an incomplete file upon failure.

## 4. Resource Cleanup During Stack Unwinding

### 4.1. Why Is Cleanup Needed?

A function can hold resources that the system does not automatically reclaim simply by dropping the stack frame:

| Resource | Typical cleanup needed |
|---|---|
| File or socket | Close handle or connection |
| Mutex lock | Release lock |
| Heap memory | Return memory to allocator or explicitly transfer ownership |
| Data transaction | Commit or rollback depending on state |
| Device or session | Close, reset, or restore to safe state |
| Other system resources | Call corresponding release API |

If cleanup is skipped, the program can leak memory, leave locks held, leave incomplete files, or keep out-of-process resources occupied longer than intended.

### 4.2. Ways to Organize Cleanup

Different environments offer various mechanisms:

- **Cleanup/finally blocks:** cleanup actions declared to run when exiting a block, whether normally or via exception within supported scopes.
- **Scope-based resource management:** when an object or handle leaves its owning scope, the runtime invokes the corresponding release action.
- **Defer/cleanup registration:** registering an action to run when leaving the function or scope.
- **Explicit cleanup:** application code manually invokes close/release actions and must ensure every exit path handles them.
- **Resource manager:** a component managing a set of resources and running cleanup when a scope or session ends.

Syntax varies across languages and platforms. What matters is **when cleanup triggers, its execution order, and behavior if cleanup itself fails**.

### 4.3. Cleanup Order

If a function opens a file and then acquires a lock, upon leaving the function it typically needs to release the lock before closing the file if file operations require the protected region. In a reverse-order cleanup model, resources acquired later are cleaned up first.

~~~text
Setup:
  1. open file
  2. acquire lock
  3. allocate temporary buffer

Exit scope:
  1. free temporary buffer
  2. release lock
  3. close file
~~~

This exemplifies reverse ordering when resources are acquired nestedly. Actual order must respect resource dependency relationships; simply reversing a list is not always enough.

### 4.4. Cleanup Can Also Fail

Closing a file can report an error; rolling back a transaction can fail; releasing a resource from an external service can be interrupted. If cleanup raises an error while unwinding for another error, the system needs rules deciding which error is retained, which is recorded additionally, and whether unwinding continues safely.

Some runtimes restrict raising new exceptions inside cleanup; some mechanisms replace the original error with the cleanup error; others capture multiple errors to report later. Therefore, cleanup should be brief, predictable, avoid unnecessary dependencies, and have clear error-handling rules.

## 5. Error Propagation Across Call Frames

### 5.1. Nearest Matching Handler

In an exception model, an error propagates back through the call chain until encountering a handler able to accept that error type. The handler can:

- Log and handle the error on the spot.
- Translate the error into another form suited to the current layer.
- Attempt to recover state and continue.
- Propagate the error further up the call hierarchy.
- Choose to stop the task or terminate the program per policy.

A handler should only catch an error when it has sufficient context and recovery capability. Catching errors merely to ignore them lets the program continue in an inconsistent state.

### 5.2. Errors Handled in the Current Frame

If a function has a matching handler right inside its own frame, the runtime can transfer control to the handler without exiting outer calling frames. Frames nested inside the origin point may still need unwinding.

~~~text
main()
  └─ process()
       └─ read()
            └─ parse() ──► error
                  │
                  ▼
           handler in read()
                  │
                  ▼
           read() continues or returns error result
                  │
                  ▼
              process()
~~~

In this example, `parse` exits; `read` remains because the handler lives in its frame. Whether `read` continues normally or returns an error upward is decided by the handler's logic.

### 5.3. Translating and Wrapping Errors

One layer can convert a low-level error into one more meaningful to callers. For example, a device read error can be converted into a data-load failure; the original detailed error should be preserved as the cause for diagnostics.

Translating an error does not necessarily trigger an entirely new stack unwind. It can occur inside the current handler, with the new error then propagating further if unhandled.

Avoid losing critical information such as error codes, root causes, request identifiers, or resource state when translating errors across layers.

## 6. Stack Unwinding Under Different Control-Flow Exit Modes

Not every way of leaving a function has the same semantics. Distinguish:

| Control-flow exit mode | What happens to frames | Is cleanup guaranteed? |
|---|---|---|
| **Normal return** | Current frame is reclaimed, control returns to caller | Environment's return cleanup conventions can run |
| **Handled exception** | May exit multiple frames to matching handler | Cleanups registered with exception mechanism generally run within supported scopes |
| **Error returned via status code** | Functions return sequentially via normal logic | Cleanup only runs if every return path executes it properly |
| **Cooperative task cancellation** | Task exits wait/check points and terminates per rules | Cleanup can run if cancellation mechanism supports it and task cooperates |
| **Non-local control transfer** | Skips intermediate frames to return to a saved point | Mechanism-dependent; can bypass normal cleanup if unintegrated |
| **Crash or forced termination** | Process/thread may halt without traversing normal return paths | Application-level cleanup is not guaranteed |

### 6.1. Returning Error Codes

Some systems do not use exceptions to propagate errors. Functions return status codes or result/error pairs; each layer checks the result and decides whether to return upward, handle, or recover.

~~~text
result = read_data()
if result.error:
    close_open_resources()
    return_error(result.error)

process(result.value)
~~~

In this model, there is no automatic exception unwinding merely because an error code is returned. The function still exits via a normal return. Cleanup must be explicitly arranged on every path that can leave the scope.

### 6.2. Non-Local Control Transfers

Some platforms provide non-local jump mechanisms allowing control to transfer from the current point back to a previously saved point, skipping intermediate calls. If that mechanism does not coordinate with runtime cleanup, cleanup actions bound to skipped frames may never execute.

This is why non-local control transfers must obey strict boundaries. One cannot assume every exit from a function triggers destructors, `finally` blocks, or cleanup callbacks.

### 6.3. Crashes, Kills, and Power Loss

If a process is forcibly killed, the CPU encounters a fatal fault, power fails, or the system resets, the program may have no chance to execute cleanup code. The OS can reclaim process-owned resources like address space and handles, yet external effects such as remote transactions, partially written data, or devices left in unsafe states still require separate recovery mechanisms.

For critical work, design for:

- Writing data atomically or recoverably.
- Using transactions, journals, or checkpoints where appropriate.
- Having watchdogs or supervisors to detect unresponsive processes.
- Having restart and post-crash state reconciliation procedures.
- Not relying solely on in-memory cleanup to guarantee long-term consistency.

## 7. Task Cancellation and Stack Unwinding

### 7.1. Cooperative Cancellation

In runtimes with tasks or long-running threads, a component may request a task to stop. With **cooperative cancellation**, the task checks cancellation signals at safe points, stops accepting new work, finishes or rolls back in-progress work, and runs cleanup before exiting.

~~~text
Performing work
          │
          ▼
Check cancellation request
      │           │
   Not cancelled  Requested
      │           │
      ▼           ▼
  Continue    Stop taking new work
                  │
                  ▼
             Clean up resources
                  │
                  ▼
             Return cancelled status
~~~

A cancellation request does not necessarily take effect the instant it is sent. If a task is stuck inside an uninterruptible call or does not check signals, it may not stop yet.

### 7.2. Forced Cancellation

Forced cancellation can stop a thread or process without letting application code pass through normal cleanup points. If the thread is holding locks, updating shared structures, or performing transactions, state may be left half-finished.

Consequently, systems typically favor cooperative cancellation when cleanup must be guaranteed. Forced termination should only be viewed as a last resort with clear awareness of which resources may be left behind.

### 7.3. Asynchronous Tasks and Logical Stacks

An asynchronous task can suspend at a wait point and resume later. During the wait, task state may reside in an object or runtime structure rather than occupying an OS thread stack frame.

When an error occurs, the runtime can propagate the error through the logical call chain or saved continuations. This may be called **logical stack unwinding**, even though physical frames on the thread's call stack may have already ended earlier.

Therefore, distinguish:

- **Physical call stack:** frames currently occupying the thread's stack at the present moment.
- **Logical/async call chain:** call or wait relationships retained by the runtime for continuation, tracing, and error propagation.

The two chains may not match completely. This impacts stack traces, debugging, and cleanup order in asynchronous systems.

## 8. Runtime Mechanisms Supporting Stack Unwinding

### 8.1. Information to Restore Frames

To unwind a frame, the runtime or debugger needs to know how to restore the prior frame's state. This information can come from:

- Frame pointers or stack layout conventions.
- Unwind maps generated at build time.
- Metadata about saved registers, stack offsets, and restoration rules.
- Exception or handler info attached to code regions.
- Runtime metadata for coroutines, tasks, or continuations.

On some native platforms, unwind information is stored in separate tables so a simple frame pointer does not need to be maintained in every function. On other platforms, debuggers or runtimes rely on frame pointers, calling conventions, or other metadata.

Not all machine code has complete unwind info. When metadata is missing or wrong, exception handling, backtracing, or stack recovery may fail or provide limited information.

### 8.2. Scope-Bound Cleanup

A runtime may maintain info about cleanup operations that must run when exiting a scope. That info may be encoded directly in code, in metadata, or managed by runtime structures.

~~~text
Enter scope:
  register cleanup: release lock
  register cleanup: close file

On leaving scope:
  run cleanups per defined rules
  restore previous stack frame
~~~

Some mechanisms execute cleanup via code inserted at every exit path; others invoke handlers or callbacks during unwinding. Implementations differ, yet supported exit paths must behave consistently.

### 8.3. Stack Traces and Error Observation

When an error happens, the runtime or tools can produce a **stack trace**: a list of call frames from where the error originated back toward earlier callers. Stack traces help identify the path leading to an error.

A stack trace is not stack unwinding itself. It is observational data generated from the current stack, unwind metadata, or logical call chain. Optimizations like inlining, tail calls, or coroutines can make stack traces differ from source-code function structure.

## 9. Cases to Distinguish

### 9.1. Stack Unwinding Is Not Stack Overflow

**Stack unwinding** is the process of exiting stack frames and restoring control. **Stack overflow** is the condition where stack usage exceeds limits or lacks valid region to grow.

Stack overflow can cause the system to raise an error or signal, yet handling it safely depends on the platform. If the stack is exhausted, running more cleanup on that same stack may be infeasible; some systems have reserve stacks or special handling mechanisms.

### 9.2. Stack Unwinding Is Not Garbage Collection

**Garbage collection** reclaims heap objects that are no longer referenced per memory manager policies. **Stack unwinding** exits call frames and can trigger scope-bound cleanup.

A heap object may still be referenced after its creating function returns; conversely, a stack frame may be reclaimed while objects it referenced persist on the heap or elsewhere. The two mechanisms address different lifetimes.

### 9.3. Stack Unwinding Does Not Automatically Roll Back All Effects

Closing handles or freeing memory does not undo an operation already sent to an external system. If a program already sent a money transfer command, wrote remote data, or triggered a device, unwinding the stack cannot make that effect vanish by itself.

Rollback must be designed at the business or transaction layer. Cleanup can close connections or request transaction cancellation if supported, yet one cannot assume every operation is reversible.

### 9.4. Not Every Error Propagates via Exceptions

Errors can be represented by:

- Exceptions propagated across the stack by the runtime.
- Status codes or result values.
- Messages sent to another task.
- Error signals or events.
- Stopping the process or resetting the system.

Only mechanisms with corresponding control propagation and cleanup rules perform unwinding in the exception sense. When reading a runtime's documentation, determine which mechanism errors follow.

## 10. Designing Reliable Cleanup

Several principles reduce bugs during stack unwinding:

1. **Bind resources to clear ownership scopes.** The component opening a resource or taking ownership must define who is responsible for closing/releasing it.
2. **Use automatic cleanup mechanisms when possible.** Scope guards, `finally`, RAII, or `defer` cut down on manual exit paths.
3. **Keep cleanup short and predictable.** Avoid long operations, unbounded waits, or depending on components that may already be broken.
4. **Handle errors inside cleanup.** Do not let cleanup failures completely obscure original errors or leave state hard to diagnose.
5. **Do not assume every termination runs cleanup.** Crashes, kills, power loss, and some non-local transfers can bypass application cleanup.
6. **Design external effects to be recoverable.** Use transactions, journals, idempotency, or reconciliation if operations require consistency.
7. **Test multiple exit paths.** Include normal return, errors at each step, task cancellation, and errors raised inside cleanup itself.

### 10.1. Example of Resource Ownership

Suppose a function must open a file and lock a buffer:

~~~text
function handle:
    file = open_file()
    if open_failed:
        return error

    lock = acquire_lock()
    if lock_failed:
        close_file(file)
        return error

    try:
        read_and_process(file)
    finally:
        release_lock(lock)
        close_file(file)
~~~

The snippet illustrates intent, not syntax of a specific language. In real code, acquiring the lock also needs cleanup rules if errors can happen after the lock is taken. Scope-based resource management clarifies responsibility and reduces omission risks.

### 10.2. Do Not Let Cleanup Depend on Accidental Ordering

If two resources depend on one another, clean them up in an intentional order. For example, a stream object may depend on an underlying file handle; flush/close the stream before closing the handle. A lock protecting a data structure must be released after all operations on that structure finish.

Express ownership and dependency relationships explicitly rather than relying solely on statement placement in code. That keeps cleanup correct when adding error paths or refactoring functions.

## 11. Diagnosing Stack Unwinding Issues

| Symptom | Possible cause | What to check |
|---|---|---|
| Error reported in a caller far from origin | Exception propagated through multiple frames | Read stack trace bottom-up and locate first origin point |
| Lock still held after error handling | Cleanup did not run or was not registered properly | Inspect all exit paths and lock release mechanisms |
| File or socket leaked after error | Handle was not closed when frame exited | Check ownership and scope-based cleanup |
| Cleanup error hides original error | Cleanup raised a new error during unwinding | Check policies retaining original vs. cleanup errors |
| Stack trace missing or has wrong frames | Missing unwind metadata, optimizations, or corrupted stack | Inspect metadata, frame pointers, symbols, and matching build |
| Program halts suddenly without cleanup | Crash, kill, or control transfer bypassing cleanup | Distinguish handled exceptions from forced termination |
| Task cancelled yet still holds resources | Task did not check cancellation or cleanup did not finish | Inspect cooperative cancel points and timeouts |
| Error appears after exiting function | Reference to expired data or bad shared state | Check ownership, lifetimes, and lingering references |

### 11.1. Error Tracing Procedure

1. Identify the **origin point** of the error and error type.
2. Read the call chain to find active frames.
3. Identify which handler was chosen or why none existed.
4. List resources owned in each frame.
5. Check which cleanups ran, and which were skipped or failed.
6. Verify state after the handler or task finished.
7. If the process crashed/was killed, inspect external recovery mechanisms rather than assuming application cleanup ran.

Stack traces show the call path yet do not always prove exactly which cleanups ran. Logs, resource traces, or appropriate diagnostics are needed to verify.

## 12. Comprehensive Example: Handling a Failing Request

A service handles requests through the chain:

~~~text
worker()
  └─ process_request()
       ├─ open_connection()
       ├─ read_message()
       └─ verify_message()
~~~

If verification fails:

1. `verify_message` reports an error.
2. Runtime searches for the nearest handler.
3. Without a handler in `verify_message`, this frame exits.
4. If `read_message` does not handle it, that frame exits; local resources must be cleaned up.
5. `process_request` can catch the error, log the request ID, and return a failure result.
6. `worker` finishes the work item and returns to the pool for other work.

~~~text
Error raised in verify_message
               │
               ▼
Unwind frame verify_message
               │
               ▼
Unwind frame read_message
  - free buffer
  - close or return connection per policy
               │
               ▼
Handler in process_request
  - log error
  - return failure status
               │
               ▼
worker completes work item
               │
               ▼
Worker returns to queue
~~~

This example connects stack unwinding with worker lifecycle: **failure of one work item does not necessarily terminate the worker thread**. If the error is handled properly and worker state is restored, the same thread can continue serving subsequent work.

## 13. Self-Check Questions

**Question 1.** In which direction does stack unwinding typically proceed?

**Answer:** From the frame closest to the error origin backward toward earlier calling frames, until finding a matching handler or exhausting handling scopes.

**Question 2.** When a stack frame is reclaimed, are all resources it used automatically freed?

**Answer:** No. The frame's stack space is reclaimed per execution mechanisms, yet file handles, sockets, locks, and heap allocations need cleanup according to resource-ownership rules.

**Question 3.** Does stack unwinding always exit the entire process stack?

**Answer:** No. If a matching handler exists in a middle frame of the call chain, only frames above the handler need to exit; frames below can continue.

**Question 4.** Does returning an error code automatically trigger exception unwinding?

**Answer:** No. Error codes are typically handled via normal returns. Cleanup must be organized on the corresponding return paths.

**Question 5.** Why do crashes or forced termination not guarantee application cleanup?

**Answer:** The CPU or operating system can halt the process without passing control through each frame's cleanup sections. The OS can reclaim process resources, yet cannot automatically undo all external effects.

**Question 6.** Is stack unwinding the same as garbage collection?

**Answer:** No. Unwinding exits call frames and can trigger cleanup; garbage collection reclaims unreferenced heap objects per memory manager policies.

**Question 7.** How does cooperative cancellation differ from forced cancellation?

**Answer:** Cooperative cancellation gives the task a chance to check stop requests and clean up at safe points. Forced cancellation can terminate the thread before cleanup finishes.

**Question 8.** Is a stack trace the stack unwinding process itself?

**Answer:** No. A stack trace is information about the call chain generated for observation or debugging; unwinding is the actual process of exiting frames and transferring control.

## 14. Summary Mindset

**Stack unwinding** is the process of exiting one or more execution frames in reverse call-chain order, typically when an exception or non-local control transfer propagates upward. The runtime must restore call state, locate a matching handler, and run registered cleanups for exited frames.

Do not equate stack frame reclamation with freeing all resources, nor assume all exits execute cleanup. Normal returns, exceptions, error codes, cooperative cancellation, non-local control transfers, and crashes can follow vastly different rules. Understanding those boundaries helps design reliable error handling and resource management in software runtimes in general.
