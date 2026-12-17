# Breakpoints, Stepping, and State Inspection

When a program produces wrong results, hangs, or enters an unexpected branch, a debugger needs to halt execution at a meaningful point, inspect the current state, and trace how that state changes. **Breakpoints** let you pause the program when a condition occurs; **stepping** lets you control how the program proceeds; **state inspection** lets you examine call stacks, variables, memory, threads, and runtime resources.

Together, these three capabilities form an investigative loop: stop at the right place, understand where the program is and what data it holds, then advance step by step to pinpoint which operation leads to an abnormal result.

This lesson belongs to the **Debugging** chapter of **RUNTIME_FUNDAMENTALS**. Runtime in this scope refers to the runtime of **programs and software in general**, not tied to a single programming language. The examples apply to processes, threads, tasks, workers, services, modules, and systems running across multiple platforms. Debugger command names, breakpoint setup, and visibility depend on the tool, compiler, runtime, and operating system.

## 1. How Does a Debugger Observe a Program?

A **debugger** is a tool that controls and inspects program execution. Depending on the platform, a debugger can work with:
 
- A running process.
- Executables and loaded modules.
- Source code and source-to-machine-code mapping information.
- Threads and scheduler states.
- Registers, stacks, and memory.
- Exceptions, signals, or runtime events.
- Symbols and debug metadata.

A debugger typically coordinates with the operating system, runtime, or process debugging mechanisms to pause, resume, read state, and control execution flow.

### 1.1. A Breakpoint Is Not Necessarily a Source Line

A breakpoint shown on a source line is mapped by the debugger to one or more execution locations. Depending on the compiler and runtime, a single line may:
 
- Correspond to multiple instructions.
- Generate no instructions at all.
- Be merged with another line.
- Be inlined into another function.
- Have multiple execution locations due to optimization or code generation.

Therefore, the debugger may place the breakpoint near the chosen line, or report that the location has no suitable executable code.

### 1.2. Stop, Inspect, and Continue

A debugging session usually involves three operational states:
 
1. **Stop:** the program pauses at a breakpoint, exception, or pause request.
2. **Inspect:** the debugger reads state for the developer to examine.
3. **Continue/step:** resume the whole program or advance a small portion in stepping mode.

Pausing a program does not mean the process has terminated. The process generally retains its memory, handles, and resources until resumed or terminated.

## 2. What Is a Breakpoint?

A **breakpoint** is a condition or location where, upon being reached, the debugger pauses execution so the developer can inspect state.

Breakpoints can be set:
 
- At a source line.
- At an instruction or machine code address.
- When a function is called.
- When an exception is thrown or unhandled.
- When a variable or memory region is read/written.
- When a logical condition becomes true.
- After a specific number of hits.

A breakpoint can be toggled on or off without modifying business logic. It is a debugging session control tool, not a condition normal programs should rely on.

~~~mermaid
flowchart TD
    A["Program executes"] --> B{"Breakpoint reached?"}
    B -- "No" --> A
    B -- "Yes" --> C["Debugger pauses"]
    C --> D["Inspect state"]
    D --> E{"Choose action"}
    E -- "Continue" --> A
    E -- "Step" --> F["Execute next step"]
    F --> D
    E -- "Terminate" --> G["Terminate process"]
~~~

## 3. Common Types of Breakpoints

### 3.1. Line Breakpoint

A line breakpoint pauses when program execution reaches a selected source location. This is the easiest type to use when investigating logic.

Good places to set them:
 
- At the start of a conditional branch.
- Before or after an operation that mutates state.
- Before calling a dependency.
- Where objects are created or resources are allocated.
- Where an incorrect value is detected.
 
If a source line produces no instructions or has been optimized away, the debugger may not be able to place the breakpoint accurately.

### 3.2. Function Breakpoint

A function breakpoint pauses when a function or symbol is called. It is useful when:
 
- You do not yet know which call site leads to the function.
- You want to track every call to an API.
- You need to investigate constructors, destructors, or callbacks.
- Source code is unavailable, yet symbols still exist.

Function names can be overloaded, name-mangled, or present in multiple modules. Make sure to select the right symbol and module.

### 3.3. Conditional Breakpoint

A conditional breakpoint pauses only when a conditional expression evaluates to true.

Conceptual example:
 
~~~text
break at process_item when item.id == target_id
~~~

This is useful when a bug occurs only for a specific input, tenant, index, or state.

Conditions should be:
 
- Simple and inexpensive.
- Free of side effects.
- Accessing only values valid at that location.
- Avoiding calls to functions that might mutate state or block.
 
Some debuggers evaluate the condition in the context of the paused thread. If the expression calls a function, it may execute application code during inspection and alter the behavior under investigation.

### 3.4. Hit-Count Breakpoint

A hit-count breakpoint pauses after being reached a specific number of times—for example, on the 100th hit or every 50th hit.

It is useful when:
 
- A bug appears only after many loop iterations.
- A function is called too frequently.
- You want to skip a warmup phase.
- You need to inspect state on the Nth call.

Know whether hit counts are tracked per breakpoint, thread, process, or another scope depending on the tool. Some debuggers allow conditions on hit counts; some support ignore counts.

### 3.5. Temporary Breakpoint

A temporary breakpoint automatically removes itself after being hit once. It is useful to:
 
- Stop at a target point after an operation.
- Run up to a function or address.
- Pause at an exit point without keeping a long-lived breakpoint.
 
This reduces accidental stops on subsequent runs.

### 3.6. Logpoint or Tracepoint

A logpoint/tracepoint records information when a location is reached without necessarily pausing the process. It is helpful when pausing alters timing or when observing a loop many times.

Example:
 
~~~text
at worker_loop:
    log("worker", worker_id, "queue_depth", queue.depth)
    continue without pausing
~~~

Some debuggers support logpoints at the source level; others require dedicated instrumentation or trace facilities. Check overhead and avoid logging sensitive payloads.

### 3.7. Exception Breakpoint

An exception breakpoint pauses when an exception or runtime error occurs. Tools may distinguish between:
 
- When an exception is thrown.
- When an exception is unhandled.
- When an exception passes through a specific handler type.
- When a runtime-specific error occurs.

Pausing right on throw helps find the origin; pausing on unhandled focuses on errors without handlers. An exception thrown and handled normally may not be a bug.

### 3.8. Data Breakpoint or Watchpoint

A data breakpoint pauses when a data region is read or written under conditions supported by the debugger/hardware.

For example, a variable starts correct but gets changed somewhere. A watchpoint can pause right when a write happens instead of placing breakpoints everywhere the variable might be modified.

Watchpoints are often limited in count, size, and access type; hardware may only support certain locations/alignments. The runtime or debugger may emulate them via slower mechanisms.

## 4. Placing Breakpoints at High-Value Locations

Too many or poorly placed breakpoints create noisy debugging sessions. Start at a point that distinguishes valid from invalid state.

A workflow:
 
1. Identify the failing output or violated invariant.
2. Locate where the bad value is consumed.
3. Set a breakpoint just before that operation.
4. Inspect relevant inputs and state.
5. Work backward to where the value was created or modified.
6. Use watchpoints or conditional breakpoints if there are too many call sites.

### 4.1. Breakpoints Before and After an Operation

Suppose a function updates a balance:
 
~~~text
validate(transaction)
update_balance(account, transaction.amount)
record_audit(transaction)
~~~

You can place a breakpoint before `update_balance` to inspect inputs and after it to verify state. If the value is right before and wrong after, the area to investigate lies inside that operation or the dependencies it calls.

### 4.2. Breakpoints by Invariant

An invariant is a condition that must always hold true at a point or during a phase of a program.

Examples:
 
~~~text
queue_size >= 0
active_workers <= worker_limit
resource_owner is not null while resource is in use
balance_after >= 0
~~~

Conditional breakpoints can pause when an invariant is violated. This helps when you do not know ahead of time which input causes the bug.

## 5. What Is Stepping?

**Stepping** controls the program to advance in small increments after it has paused. Basic modes:
 
- **Step Into:** enter the next function call if possible.
- **Step Over:** execute calls on the current line without stopping inside them.
- **Step Out:** continue until the current function returns.
- **Continue:** resume until the next breakpoint or stop event.
- **Instruction Step:** advance one machine instruction instead of one source statement.

Command names vary across debuggers. Understand the semantics of the tool in use.

~~~mermaid
flowchart TD
    A["Paused on a line"] --> B{"Choose stepping"}
    B -- "Step Into" --> C["Enter callee if available"]
    B -- "Step Over" --> D["Run entire current line / call"]
    B -- "Step Out" --> E["Run until current frame returns"]
    B -- "Continue" --> F["Run until next breakpoint"]
    C --> G["Inspect new state"]
    D --> G
    E --> G
    F --> G
~~~

## 6. Step Into

Step Into instructs the debugger to enter the function called at the current position if the debugger can trace into that code.

Use it when:
 
- You suspect the bug lies inside the called function.
- You want to inspect how a dependency processes input.
- You need to observe a callback or helper function.
- You want to trace a call chain.

If the function belongs to a library without symbols/source, the debugger may step into assembly, stop at a stub, or be unable to step in at the source level.

### 6.1. Step Into Can Enter Unintended Code

One line may invoke multiple implicit functions, operators, accessors, allocators, or runtime helpers. Step Into might take the debugger into library or runtime code instead of the logic of interest.

You can use Step Over to finish parts of a line, or Step Into only at the specific call you need to investigate.

## 7. Step Over

Step Over executes the current line, including any function calls on that line, and stops at the next source location in the current frame.

Use it when:
 
- You trust that the called dependency works properly.
- You want to follow the logic of the current function.
- You do not want to dive into unrelated libraries or helpers.
 
Step Over does not mean the function call executes instantaneously or cannot block. If the function takes 10 seconds, the debugger may wait until the call finishes or another stop event occurs.

## 8. Step Out

Step Out continues execution until the current function returns to its caller. It is helpful when you have stepped too deep into a function and want to return to the previous logic level.

Step Out may:
 
- Run through the remainder of the function.
- Execute cleanup or destructors.
- Throw an exception instead of returning normally.
- Fail to reach the expected caller if the stack unwinds due to an exception.
 
If the function blocks or waits on I/O, Step Out may wait for a long time. In that case, observe thread states or set another breakpoint.

## 9. Instruction Stepping vs. Source Stepping

**Source stepping** advances by source statement or line. **Instruction stepping** advances one machine instruction at a time.

Source stepping is easier to follow logically, but it may obscure:
 
- Multiple instructions generated from a single line.
- Inlined functions.
- Runtime helpers.
- Compiler-generated branches.
- Register/memory operations.
 
Instruction stepping reveals exact PC, registers, and instructions, though it is harder to map directly back to source semantics.

When source stepping seems to jump lines or skip functions, it may be due to compiler optimization, inlining, or incomplete source mappings.

### 9.1. Program Counter

The program counter (PC), sometimes called the instruction pointer, identifies the next instruction or the location the CPU/runtime is executing according to architecture rules.

When the debugger pauses, the PC pinpoints the machine code location. Symbols and debug metadata map it back to the corresponding function, source file, and line.

### 9.2. A Line Can Execute Multiple Times

A line inside a loop can correspond to the same instructions executed across many iterations. The debugger may stop on that same line repeatedly while stepping. Hit counts and local state help distinguish iterations.

## 10. Call Stack and Stack Frames

A **call stack** is a structure showing active function calls within a thread. Each call typically creates or corresponds to a **stack frame** holding information needed to execute and return to the caller.

A frame may involve:
 
- Active function/method.
- Return address.
- Arguments.
- Local variables.
- Saved registers.
- Exception/cleanup metadata.
- Runtime-specific frame information.

Example:
 
~~~text
main()
  -> handle_request()
       -> validate_input()
            -> parse_header()
~~~

If the debugger stops inside `parse_header`, the call stack shows the callers that led there.

### 10.1. Selecting a Frame to Inspect

When selecting a different frame in the call stack, the debugger displays local variables and arguments in that frame's context. Selecting a frame does not rewind the program back to that point in time; it only switches the inspected context.

Distinguish between:
 
- **Current frame:** the frame where the thread is currently paused.
- **Selected frame:** the frame the debugger uses to display variables.
- **Caller frame:** the frame that invoked the current function.
- **Callee frame:** the frame created by the next call.

### 10.2. Frames Do Not Always Map One-to-One to Source Functions

Inlining can merge multiple functions into one machine frame. Tail-call optimization can eliminate a caller's frame. Coroutines or async runtimes may store continuations on the heap instead of keeping all state on a native stack.

Debuggers can reconstruct logical frames from metadata, though sufficient information is not always available.

## 11. Inspecting Local Variables and Arguments

When paused at a breakpoint, the debugger usually displays:
 
- Parameters/arguments.
- Local variables.
- Object fields or properties.
- Temporary values if debug metadata supports them.
- Values in the selected frame.

When inspecting a value, ask:
 
- Does the value have the expected type and representation?
- Is it within a valid lifetime?
- Could another thread have modified it?
- Is it a snapshot at pause time or a value re-read by the debugger?
- Did the compiler optimize it and store it elsewhere?

### 11.1. Optimized-Out Variables

The compiler may eliminate variables, merge them, keep values in registers, or recompute them on demand. The debugger may display "optimized out," "unavailable," or an unreliable value.

This is not necessarily a debugger bug. Debug builds with low optimization and full debug symbols make observing source variables easier, though behavior may differ from release builds.

### 11.2. Expression Evaluation

Debuggers often allow evaluating expressions in the current context. This is convenient, but proceed carefully:
 
- Expressions can call functions.
- Functions can write memory or send requests.
- Getters can have side effects.
- Evaluating an expression may block.
- Reading an invalid object can cause faults.
 
Prefer viewing values already present in the frame before invoking complex expressions.

## 12. Watch Windows and Tracking Values

A **Watch** window tracks a set of expressions or variables across stops. It helps compare state without searching for each variable again.

You can watch:
 
- Counters or indices.
- Object fields.
- Queue lengths.
- Resource states.
- Pointers/references.
- Return values.
- Invariant-checking expressions.

Watch expressions usually evaluate only when the debugger pauses; they do not necessarily track every change in real time.

### 12.1. Watch Expressions and Data Breakpoints Differ

- Watch expression: displays or computes a value whenever the debugger updates.
- Data breakpoint/watchpoint: pauses when a memory location is read/written under supported conditions.

Debugger UIs may reuse the word "Watch" for both features, so verify exact semantics.

## 13. Data Breakpoints and Tracking Where State Changes

When a variable is modified in an unknown place, a data breakpoint can stop at the exact instruction making the change.

Example:
 
1. Pause where `active_workers` is initialized.
2. Confirm its initial value is 0.
3. Set a write watchpoint on the memory holding the variable.
4. Continue.
5. When a write occurs, the debugger pauses at the code causing the mutation.

This is especially useful for:
 
- Counters growing unexpectedly.
- Overwritten pointers.
- Flags transitioning to the wrong state.
- Object fields modified unexpectedly.
- Buffers overwritten past bounds.

### 13.1. Watchpoint Limitations

Hardware watchpoints usually have a finite number of slots and size/alignment constraints. A variable may move due to stack frame changes, object relocation, or garbage collection; a watchpoint on the old address may no longer track the logical variable.

For reallocated or relocated data, reset the watchpoint to the current address or use runtime-aware tooling.

## 14. Inspecting Memory and Pointers

Debuggers can display memory at an address or object reference. This lets you inspect:
 
- Buffer contents.
- Struct/object layout.
- Pointer targets.
- Headers/metadata.
- Stack and heap regions.
- Memory corruption.
 
A memory address is meaningful only within a specific process and point in time. Do not assume the same address holds the same object across different runs.

### 14.1. Pointers and Lifetimes

Before dereferencing a pointer in a debugger, verify:
 
- Is the pointer null?
- Is the memory region still allocated?
- What is the valid region size?
- Could another thread free or replace it?
- Could the object have been moved by GC?
- Is the debugger reading the right process/address space?

Reading invalid memory can make the debugger error out or, in some situations, alter target state.

### 14.2. Memory View Is Not the Object Model

Raw memory shows physical bytes and layout. Object views interpret those bytes using type metadata. If type metadata is wrong or binary versions mismatch, the debugger can display wrong object fields even when raw memory is intact.

## 15. Registers and CPU State

Registers are small, high-speed storage inside the CPU. When a debugger pauses at the instruction level, you can inspect:
 
- General-purpose registers.
- Stack pointer.
- Frame/base pointer if used by the architecture.
- Program counter/instruction pointer.
- Flags/status register.
- Floating-point or vector registers.
 
Registers help inspect values used by machine code, especially when source variables have been optimized away.

### 15.1. Registers and Source Variables

A source variable may:
 
- Live in a register.
- Move from one register to another.
- Be spilled onto the stack.
- Be recomputed.
- Be eliminated entirely.
 
Debug metadata describes locations per instruction range. Thus, the same variable can occupy different locations at different execution points.

## 16. Inspecting Thread and Process States

A process may contain multiple threads, each with its own call stack and state. When the debugger pauses a process, determine:
 
- Which thread hit the breakpoint.
- Whether other threads are running or suspended.
- Which threads are waiting on locks.
- Which threads are waiting on I/O.
- Which workers are handling requests.
- Which thread holds the relevant resource or lock.

Common states:
 
- Running/runnable.
- Sleeping/waiting.
- Blocked on lock.
- Waiting for I/O.
- Suspended.
- Terminated.
 
Exact names and representations depend on the OS and runtime.

### 16.1. All-Stop vs. Non-Stop Debugging

In **all-stop mode**, when one thread hits a breakpoint, the debugger pauses all threads in the process. This provides a more consistent view of state, but it can distort timing and create artificial deadlocks.

In **non-stop mode**, some threads keep running while others pause. This helps when systems must stay responsive, though state can change during inspection.

Know which mode the debugger uses before drawing conclusions about concurrency.

### 16.2. Pausing Can Alter Behavior

Pausing a thread holding a lock can make other threads wait indefinitely during debugging. Pausing an entire process can trigger timeouts in external dependencies or clients. A race condition may vanish when pausing alters timing.

This is why logpoints, tracepoints, sampling profilers, or record/replay debuggers are sometimes more suitable than regular breakpoints.

## 17. Debugging Asynchronous Code and Coroutines

In async systems, an operation can start on one thread, suspend, and resume on another thread. A native call stack at a single moment may not display the entire logical call chain.

The runtime may save continuation or coroutine state containing:
 
- Next program position.
- Local values preserved across suspension.
- Awaited operation.
- Cancellation state.
- Parent task or request context.

Runtime-aware debuggers can display logical async stacks, task trees, or coroutine state. Debuggers that understand only native stacks may fail to reconstruct these relationships.

### 17.1. Stepping Over Await or Yield

When stepping over an `await`/`yield` point:
 
- The task may suspend.
- Another thread may execute other work.
- The completion callback may run later.
- The continuation may be scheduled onto a different worker.
- The next breakpoint might hit on a different thread.

Do not assume Step Over on an async call always pauses immediately on the next line in real time. It might execute only the initiation step and yield control before the continuation resumes.

### 17.2. Context Propagation

When a task moves across threads or queues, request IDs and trace context may need to travel with the task. Debuggers can show task context separately from thread-local state. When investigating, check both task identity and thread identity.

## 18. Exceptions, Signals, and Runtime Failures

Exception breakpoints help pinpoint where errors originate. Besides exceptions, debuggers can pause when:
 
- The process receives a signal.
- An access violation or memory fault occurs.
- An assertion fails.
- An unhandled runtime error happens.
- A thread terminates abnormally.
- The runtime emits a fatal event.

When paused, check:
 
- Exception/signal type.
- Faulting instruction or source position.
- Call stack.
- Inputs and local values.
- Relevant memory addresses.
- Faulting thread.
- Whether the exception has already been handled.
 
An exception can be normal control flow. Distinguish exceptions used for application flow from unhandled ones or those that break invariants.

## 19. Debug Symbols and Source Mapping

Debuggers require metadata to translate machine code addresses into function names, source files, lines, and variable locations.

Common components:
 
- Symbol names.
- Debug information.
- Source mappings.
- Build IDs or binary identities.
- Type metadata.
- Inline frame metadata.
- Line tables and variable location ranges.

If the binary and symbol file do not belong to the exact same build, the debugger may show wrong source lines or variables.

### 19.1. Source Must Match the Binary

Verify:
 
- Binary version.
- Build ID/hash.
- Compiler flags.
- Debug symbol version.
- Source revision.
- Module/dependency versions.

Simply opening a source file with the same name does not guarantee it generated the running binary.

### 19.2. Debug Builds vs. Release Builds

Debug builds usually keep more observability data and fewer optimizations. Release builds may inline, reorder, eliminate variables, or alter layout.

Debug builds help examine logic; release-like builds help reproduce issues close to real environments. Some bugs appear only with optimization enabled, so maintain matching debug symbols for release builds whenever possible.

## 20. JIT Code and Runtime-Generated Code

A runtime may generate machine code dynamically during execution. In that case, the debugger needs support for:
 
- Registering new code ranges.
- Creating symbols for generated functions.
- Mapping generated code back to source/bytecode.
- Tracking code versions.
- Displaying inline frames.
- Handling invalidated or reclaimed code.

If the debugger does not understand JIT metadata, source breakpoints may fail to bind or stacks may display unnamed addresses. Runtime integration and symbol registration improve visibility.

### 20.1. Optimization Affects Stepping

Optimized code can:
 
- Merge multiple source statements.
- Reorder instructions.
- Inline functions.
- Eliminate local variables.
- Transform control flow.
 
Consequently, stepping can jump across lines, bounce back to previously visited lines, or report variables as unavailable. When needed, compare debug and optimized builds while maintaining exact binary/symbol pairs.

## 21. Observing Resources and External State

A runtime bug can originate from resources outside the stack and local variables:
 
- File descriptors or handles.
- Socket/connection states.
- Database transactions.
- Locks or semaphores.
- Queue depth.
- Worker pools.
- Memory pools.
- Device contexts.
- Runtime configurations.
 
A debugger may not display every resource. You may need to combine process inspection, runtime diagnostics, OS tools, metrics, logs, and traces.

### 21.1. Do Not Read External State as a Consistent Snapshot

While a process is paused, databases or other services continue changing. Connections may time out, leases may expire, and queues may receive new messages. State in a debugger is not a snapshot of the entire distributed system.

Record timestamps and correlation IDs, and cross-check telemetry from dependencies.

## 22. Debugging Workflow with Breakpoints and Stepping

A practical workflow:

1. **Reproduce:** identify inputs, environment, and steps causing the bug.
2. **Set breakpoint:** pick a location where state can be observed before going wrong.
3. **Pause and confirm:** check process, thread, frame, and inputs.
4. **Inspect:** check arguments, local values, objects, resources, and invariants.
5. **Step:** use Into/Over/Out to trace changes.
6. **Compare:** check state before and after operations.
7. **Narrow down:** set conditional breakpoints or watchpoints where values change.
8. **Verify hypothesis:** reproduce with different inputs or on a clean run.
9. **Fix and test:** check for regressions and side effects.
10. **Remove temporary breakpoints:** avoid letting debug settings accidentally affect subsequent runs.

~~~mermaid
flowchart TD
    A["Reproduce bug"] --> B["Set breakpoint"]
    B --> C["Pause at meaningful location"]
    C --> D["Inspect stack and state"]
    D --> E["Step Into / Over / Out"]
    E --> F{"Found wrong state point?"}
    F -- "Not yet" --> D
    F -- "Yes" --> G["Identify root cause"]
    G --> H["Fix and regression test"]
~~~

## 23. Example: Finding Where a Variable Is Mutated Incorrectly

Suppose `active_workers` has a value of 4 but climbs to 9 while the limit is 8.

An investigation approach:
 
1. Set a breakpoint where it is initialized or where its value is still valid.
2. Confirm the variable's address/identity if using a data breakpoint.
3. Set a write watchpoint.
4. Continue to the next write.
5. Inspect the call stack and thread performing the write.
6. Verify admission and synchronization conditions.
7. Determine whether two threads increment the counter without atomics or locks.
8. Re-test under appropriate concurrency.

If the variable is a field inside an object relocated by GC, a watchpoint on the raw address can become invalid; use runtime-aware data breakpoints or instrument the setter.

## 24. Example: Investigating a Request Entering the Wrong Branch

Suppose a request carries `mode=read`, yet the program executes the write branch.

You can:
 
- Set a breakpoint before the mode-selection condition.
- Inspect the raw input and parsed representation.
- Step Over parsing.
- Compare `mode` before and after normalization.
- Step Into conversion functions if the value changes unexpectedly.
- Check applied configs or default values.
- Use a conditional breakpoint to stop only for the failing request ID.

This distinguishes bugs in parsing, defaulting, config merging, or branch conditions.

## 25. Debugging Remote Processes

Debuggers can attach to processes on other machines, containers, or devices. Remote debugging usually requires:
 
- A target process or debug agent.
- A secured connection.
- Exact version-matched binaries and symbols.
- Accurate source mapping.
- Appropriate attach permissions.
- Port control and authentication.
 
Never expose debug endpoints publicly. Debuggers can read memory, mutate state, or control processes; debug permissions are equivalent to highly sensitive privileges.

### 25.1. Attaching to a Running Process

Attaching may briefly pause the process while the debugger connects and collects state. This can trigger timeouts or impact active requests. Weigh timing, scope, and operational impact before attaching in production.

### 25.2. Containers and Namespaces

In containers or sandboxes, debuggers may need permissions to access namespaces, process IDs, and the filesystem containing binaries/symbols. A process ID inside a container can differ from the PID seen from the host. Identify the exact target rather than assuming from a raw PID.

## 26. Postmortem Debugging: When the Process Has Terminated

If the process crashed before a debugger could attach, you can use:
 
- Core dumps.
- Crash dumps.
- Minidumps.
- Thread dumps if generated by the runtime.
- Logs and events prior to the crash.
- Exported traces.
- Matching binaries, symbols, and source revisions.

A dump preserves part of the state at failure time. It reveals call stacks, registers, and memory without requiring the process to still be running.

### 26.1. Dumps Do Not Contain Everything

A dump may omit:
 
- Full memory.
- Data in other processes.
- Database or network peer state.
- Unflushed logs.
- Deleted files.
- Scrubbed secrets or data.
 
Combine dumps with telemetry and deployment details.

### 26.2. Protect Dumps as Sensitive Data

Memory dumps can contain tokens, credentials, user content, and internal data. Restrict access, transit, storage, and retention; share only with authorized personnel.

## 27. Breakpoints Can Alter Behavior

Breakpoints usually slow down or pause threads/processes. This can:
 
- Cause request timeouts.
- Alter scheduling order.
- Make race conditions disappear.
- Cause leases to expire.
- Trigger watchdog process restarts.
- Keep locks held longer.
- Trigger client retries.
 
A bug that changes when observed is sometimes called a **Heisenbug**: behavior dependent on timing or observation method.

### 27.1. When Breakpoints Are Unsuitable

Consider:
 
- Logpoints/tracepoints.
- Runtime events or tracing.
- Sampling profilers.
- Record/replay debugging.
- Snapshots or dumps.
- Conditional instrumentation.
 
These tools reduce pause times, though they still carry their own overhead and limitations.

## 28. Evaluating State Without Mutating It

When inspecting, prefer read-only actions:
 
- View existing variables.
- View call stacks.
- View registers and memory.
- View thread states.
- View resource counts.
 
Avoid:
 
- Calling functions with side effects inside watch expressions.
- Mutating variables experimentally before recording initial state.
- Resuming a lock-holding thread without understanding the impact.
- Performing I/O or network calls via debugger evaluations.
- Editing memory in production solely for observation.

If mutating state is needed for experimentation, use a controlled reproduction environment and document any changes made by the debugger.

## 29. Breakpoints and Stepping in Multi-Process Systems

A request may span multiple processes or services. A breakpoint in one process pauses only that process or its threads depending on debugger mode; other services keep running.

This creates scenarios where:
 
- Callers time out while the callee is paused.
- Queues continue receiving messages.
- Distributed leases or locks expire.
- Other services retry.
- Another worker picks up the same job.
 
Link the debugger with trace/request IDs to understand cross-process operations. Sometimes tracing and distributed breakpoint coordination are better than pausing a single process.

## 30. Troubleshooting When the Debugger Behaves Unexpectedly

| Symptom | Possible Cause | Check Direction |
| --- | --- | --- |
| Breakpoint not hit | Wrong binary/source, code path not run, breakpoint unbound | Check build ID, modules, and breakpoint status |
| Breakpoint hits on wrong line | Source mapping or optimization | View disassembly and debug metadata |
| Variable shows unavailable | Optimized out or lifetime ended | Use build with debug info or inspect registers/memory |
| Step Into skips function | No symbols/source or function inlined | Check symbols and machine code |
| Step Over hangs | Call is blocking or waiting on dependency | Check thread state and call stack |
| Watchpoint not hit | Address moved, hardware limit, or unsupported access | Check object lifetime, address, and watchpoint scope |
| Variable changes via unknown thread | Data race or another thread writes | Inspect all thread stacks and synchronization |
| Bug vanishes under debugger | Timing-sensitive race/timeout | Use tracepoints, logging, or record/replay |
| Async stack missing frames | Runtime does not expose continuation metadata | Use task/coroutine-aware debugger and traces |
| Wrong symbols shown | Symbols do not match binary | Check build ID/version |
| Attach denied | Insufficient permissions or OS policy | Verify identity and debug permissions |
| Process hangs after breakpoint | Thread holds lock or external timeout | Check thread states, lock owners, and watchdogs |

## 31. Common Misconceptions

**"Breakpoints always stop on the exact selected line."** No. Source lines must map to instructions; compilers may merge, inline, or remove code.

**"Step Into always enters the next function."** No. Functions may be inlined, lack symbols, or be handled specially by the runtime.

**"Step Over means the function call is not executed."** No. The call still executes; the debugger just does not stop inside it under source stepping.

**"Step Out always returns normally to the caller."** No. Exceptions, long jumps, or process termination can unwind the stack along a different path.

**"Watch windows automatically pause when a variable changes."** No. Watch expressions generally only display values when the debugger updates; stopping on writes requires a data breakpoint/watchpoint.

**"Selecting another frame rewinds time back to that point."** No. It only switches the displayed context; the program remains paused at the thread's current location.

**"Every local variable can be inspected in a debugger."** No. Optimizations, lifetimes, and missing debug metadata can render variables unavailable.

**"Pausing one thread does not affect other threads."** Not necessarily. Debuggers may use all-stop mode, or pausing a thread holding a lock can block other threads.

**"Breakpoints never change the result."** No. Pausing alters timing, timeouts, and scheduling, especially with concurrency.

**"Raw memory always represents valid objects."** No. You must account for lifetime, layout, GC relocation, and process/address space.

**"Debug builds reproduce release builds accurately."** No. Different optimizations and layouts can make bugs appear or disappear.

**"Attaching to production is just a read-only operation."** No. Debuggers can pause, control, or modify processes; permissions and operational impact must be controlled.

## 32. Self-Check Questions

**Scenario 1.** A function fails only for a specific request ID. How do you avoid pausing on every request?

Use a conditional breakpoint matching that request ID or input condition, ensuring the expression has no side effects.

**Scenario 2.** You want to know what a dependency function returns without stepping through its internal code. Which mode should you use?

Step Over to run the call and pause at the next location in the current frame; then inspect the return value and state.

**Scenario 3.** A variable is valid at initialization but is overwritten incorrectly somewhere unknown. Which tool fits best?

A data breakpoint/watchpoint if the variable has a stable address and the platform supports it; otherwise, instrument setters or write sites to narrow it down.

**Scenario 4.** The debugger reports a local variable as optimized out. Does that prove the variable never existed?

No. The compiler may have eliminated dedicated storage, kept the value in a register, merged it, or recomputed it. Check debug metadata and machine code.

**Scenario 5.** Upon hitting a breakpoint, all other threads freeze and a lock is never released. Which mode might be active?

The debugger may be using all-stop mode; the lock-holding thread was suspended so other threads cannot progress. Check thread states and debug mode.

**Scenario 6.** Step Over an async call stops on the next line, yet the work has not finished. Why?

The call may only have initiated the task and suspended at `await`/`yield`. The continuation will execute after the dependency finishes, possibly on another thread.

**Scenario 7.** A breakpoint is not hit even though the source file has that line. What should you check?

Confirm the code path executed, binary and symbols match the build, the breakpoint is bound, and check whether source mapping or optimization removed instructions on that line.

**Scenario 8.** A bug appears only when the debugger is not attached. What should you do?

Suspect timing-dependent bugs such as races or timeouts. Use logpoints, tracing, sampling, or record/replay to observe with lower pause impact.

## Summary

Breakpoints pause a program at meaningful locations or conditions; stepping advances execution via Step Into, Step Over, Step Out, or instruction stepping; state inspection reveals call stacks, frames, variables, memory, registers, threads, and resources at the point of observation. Conditional breakpoints, hit counts, watchpoints, and exception breakpoints narrow the scope of investigation when bugs happen only in specific cases.

Observed results must be interpreted in light of compiler behavior, debug symbols, runtime details, and concurrency models. Optimizations can make source stepping and variable inspection unintuitive; async execution decouples logical tasks from native threads; breakpoints can alter timing and either create or hide race conditions. **Effective debugging means stopping at the right spot, reading state accurately, and advancing deliberately, while always accounting for the impact of observation itself.**
