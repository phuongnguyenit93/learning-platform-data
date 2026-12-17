# Limitations When Debugging Optimized Code or Asynchronous Pipelines

## 1. Why Are These Two Scenarios Hard to Debug?

Debuggers usually help developers pause programs, inspect variables, read call stacks, and step through code. However, those operations assume running state maps cleanly to source code structure and function call order.

Two situations weaken that assumption:

- **Optimized code:** compilers or JITs can inline functions, eliminate variables, fold expressions, keep values in registers, reorder instructions, or emit machine code that no longer maps one-to-one to source lines.
- **Asynchronous execution:** work may start in one function, wait for I/O, resume in a callback or different worker thread, and complete across multiple tasks. A call stack at a single moment shows only one fragment of the pipeline.

This lesson belongs to the **Debugging** chapter of **RUNTIME_FUNDAMENTALS** — understanding language-agnostic runtime. Runtime in this module refers to the runtime of **programs and software in general**, independent of any specific programming language.

**Main idea:** when debugging optimized code, understand the gap between the source-level view and machine-level execution. When debugging async pipelines, reconstruct causal relationships across time, threads, queues, and systems. A single breakpoint or stack trace is rarely enough.

## 2. Source Code Does Not Always Map One-to-One to Machine Code

Compilers transform source code through multiple stages: parsing, optimization, intermediate representation, register allocation, instruction selection, and machine code emission. JITs can perform additional runtime passes guided by live execution profiles.

A source snippet:

~~~text
value = calculate(input)
if value > threshold:
    publish(value)
~~~

can become machine code that has:

- Inlined `calculate`.
- Kept `value` in a register instead of memory.
- Eliminated the branch if the compiler proved the condition always true or always false.
- Combined calculations or reordered independent operations.
- Used vector instructions or intrinsics.
- Emitted multiple code paths selected by CPU features.

Debuggers rely on debug metadata to map machine code locations back to source and variable locations. That mapping can be incomplete or ambiguous.

## 3. Debug Builds vs. Optimized Builds

Debug builds prioritize observability, symbols, and stepping experience. Optimized builds prioritize performance, binary size, or resource efficiency.

| Aspect | Debug-Oriented Build | Optimized Build |
| --- | --- | --- |
| Optimization | Typically reduced or limited | Heavy optimizations enabled |
| Variable visibility | Typically easier to inspect | May be register-allocated or eliminated |
| Source stepping | Closer to source order | May jump, repeat, or skip lines |
| Inlining | Often restricted | Widely applied |
| Code layout | Less transformed | Can be reordered, split, or merged |
| Performance | Can differ significantly from production | Closer to real runtime configuration |

Debug builds clarify logic but do not always reproduce bugs that appear only in optimized builds. Conversely, optimized builds are harder to inspect yet may be necessary to reproduce races, timing, or memory layouts.

## 4. Compiler Optimizations Can Alter Observability

Optimizations preserve behavior defined by the program's contract, not necessarily every intermediate step visible in source code.

Common transformations:

- Constant folding and constant propagation.
- Dead-code elimination.
- Common subexpression elimination.
- Loop unrolling and loop vectorization.
- Function inlining and devirtualization.
- Register allocation and spilling.
- Tail-call optimization.
- Code motion and instruction scheduling.

Consequently, source line order in a debugger does not always match actual instruction order. A variable can vanish because its value merged into another expression or became unnecessary.

## 5. Inlining and Altered Call Stacks

Inlining replaces a function call with the callee's body at the call site. It eliminates call/return overhead and unlocks cross-function optimizations.

Example:

~~~text
main()
  -> validate()
       -> normalize()
~~~

After inlining, machine code may have no distinct frames for `validate` or `normalize`. Debuggers may display synthetic **inline frames** reconstructed from debug info, though those are not independent physical stack frames.

### Debugging Consequences

- A breakpoint in an inlined function can bind to multiple call sites.
- Stack traces may display logical frames or omit frames depending on the tool.
- A function might be inlined in one place and not in another.
- Instruction addresses inside an inlined function can map to multiple source locations.

When reading stack traces, distinguish physical frames from inline/logical frames.

## 6. Tail-Call Optimization

Tail-call optimization turns a call in tail position into a direct control transfer, reusing the current stack frame instead of allocating a new one.

Example:

~~~text
function process(item):
    return next_stage(item)
~~~

Since `next_stage` sits in tail position, the compiler can eliminate the `process` frame.

This benefits performance and stack depth, yet makes crash call stacks shorter than source call chains. Some debuggers or runtimes track logical stacks, though this is not always available.

## 7. Dead-Code Elimination and Variables Absent at Runtime

Compilers can eliminate computations or variables whose values do not affect observable contract behavior.

Example:

~~~text
temporary = expensive_calculation()
return final_result
~~~

If `temporary` is unused and the calculation has no protected side effects under language semantics, the compiler can remove both the computation and variable.

When a debugger attempts to read `temporary`, it may report:

- Optimized out.
- Variable unavailable.
- No location information.
- Value cannot be reconstructed.

This is not necessarily a debugger defect. The value may literally no longer exist in machine state.

## 8. Register Allocation and Variable Locations

A source variable may reside in:

- A CPU register.
- A stack slot.
- A memory location.
- A recomputable expression.
- Different locations across different code ranges.

Register allocators reassign storage over time. Debug information specifies location ranges: at which machine addresses a source variable lives in which register or stack slot.

If the debugger pauses at an instruction lacking location metadata or representable storage, it cannot display the variable's value.

Never conclude a variable was lost or corrupted solely because the Variables pane cannot display it.

## 9. Instruction Reordering and Source Stepping

Compilers and CPUs can reorder independent operations while preserving specified semantics.

Source stepping maps instructions or instruction groups to source lines. One source line may correspond to:

- Zero instructions.
- One instruction.
- Multiple instructions.
- Instructions interleaved with operations from adjacent lines.

Therefore, Step Over can jump across multiple lines; Step Into can enter an inlined function without spawning a frame; a source breakpoint can land on the nearest available address rather than the exact instruction a reader imagines.

## 10. Debug Symbols and Debug Information

Debug symbols/debug information supply data enabling debuggers to map binaries back to function names, source files, lines, types, and variable locations.

Details may include:

- Symbol tables.
- Source line mappings.
- Function/type metadata.
- Inline call-site information.
- Variable location ranges.
- Unwind information.
- Optimized code mappings.

Exact formats depend on toolchain and platform—for instance, DWARF, PDB, or other debug formats.

### Binaries and Symbols Must Match

Using symbols from another build misaligns addresses and line mappings. Ensure binaries, debug symbols, and build identifiers belong to the exact same artifact.

## 11. Stripped Binaries and Symbol Servers

Production binaries may be stripped to reduce size or limit public symbol exposure. Debug symbols can reside separately in a symbol server or artifact store.

When investigating:

- Preserve the exact deployed binary.
- Preserve matching debug symbols.
- Record build ID, UUID, or equivalent identifier.
- Record source revision and build configuration.
- Verify the symbol server returns the matching version.

Do not rebuild from current source and use fresh symbols to decode an old binary's crash unless artifact equivalence is proven.

## 12. JIT Code and Runtime-Generated Machine Code

JIT compilers emit machine code dynamically during execution. Code addresses can be allocated and shifted over time:

- Methods compile on first invocation.
- Hot code recompiles with optimizations based on profiles.
- Code caches may hold multiple versions.
- Deoptimization falls back to an interpreter or less optimized tier.
- Old code can be invalidated and reclaimed.

Debuggers require runtime integration to map JIT code addresses back to methods/source locations. Without metadata or runtime exposure, stack traces may show only raw addresses or internal names.

## 13. Deoptimization and Code Version Shifts

JITs optimize based on assumptions about types, branches, or call targets. When an assumption breaks, the runtime can deoptimize:

1. Pause at a safepoint or state-transition point.
2. Read metadata mapping machine state back to virtual/source state.
3. Reconstruct frames, variables, and execution position.
4. Transition to the interpreter or another code version.

Stack traces taken before and after deoptimization can differ even while processing the exact same logical operation.

When investigating, record runtime version, JIT mode, optimization tier, and deoptimization events if available.

## 14. CPU Feature Dispatch and Multiple Code Paths

One binary can bundle multiple implementations for the same operation:

- Baseline path.
- SIMD/vector path.
- Crypto-accelerated path.
- Fallback path.

The runtime or loader selects paths based on CPU features and configuration. A bug can surface only on a specific CPU model or feature combination.

When debugging, record CPU architecture and feature flags, selected code paths, runtime dispatch decisions, compiler flags, and binary builds.

Passing tests on a developer machine does not prove all paths were exercised.

## 15. Undefined Behavior and Optimization Assumptions

In certain languages/ABIs, undefined behavior lets compilers assume those invalid cases never occur. When a program breaks those assumptions, optimized builds can behave unexpectedly.

Common examples depending on contract:

- Accessing memory outside its lifetime.
- Data races disallowed by the memory model.
- Signed integer overflow when semantics leave it undefined.
- Dereferencing invalid pointers/references.
- Violating aliasing/alignment rules.

Debug builds may accidentally mask these bugs through different layouts, timings, or optimizations. Disabling optimizations may hide the symptom without fixing the root cause.

## 16. Heisenbugs and the Debugger Effect

A **Heisenbug** is a bug that shifts or vanishes when observed, often because debuggers alter timing, scheduling, memory layouts, or execution paths.

Examples:

- Breakpoints give other threads extra time to run.
- Extra logging makes a race condition disappear.
- Debug builds change allocation patterns.
- Instrumentation shifts latency or lock contention.
- Attaching a debugger changes JIT tiers or runtime behavior.

If a bug appears only without a debugger attached, switch to lower-overhead observability like metrics, sampled tracing, ring buffers, or core dumps.

## 17. Breakpoints in Optimized Code

Source-level breakpoints can:

- Fail to bind because a source line produced no instructions.
- Land on the nearest available instruction.
- Bind to multiple addresses due to inlining or code duplication.
- Become invalidated when JIT swaps code versions.
- Pause at a logical location differing from the expected source line.

When breakpoints misbehave, check symbols/build IDs, source mappings, inlining status, code versions, and disassembly.

You can set breakpoints by function/address or runtime events when source breakpoints lack precision. Keep in mind JIT addresses can move after recompilation.

## 18. Watchpoints and Variable Visibility Limits

Watchpoints monitor accesses to a memory address or data location. However, optimized variables may reside solely in registers, move locations across instructions, be eliminated, or exist as temporary values.

Consequently, watchpoints cannot always attach directly to a source variable. You may need to track a resolved address or use appropriate hardware/runtime instrumentation.

## 19. Disassembly and Machine-Level Debugging

When source mappings fall short, disassembly reveals actual instructions:

- Instruction addresses.
- Opcodes and operands.
- Registers read/written.
- Branch targets.
- Calls/returns.
- Memory accesses.
- Inlined or optimized code sequences.

Machine-level debugging helps investigate illegal instructions, memory corruption, ABI mismatches, native crashes, or optimization-only bugs.

It requires knowledge of ISA, calling conventions, register states, and binary formats. Always match disassembly against exact binaries and symbols.

## 20. Async Execution Lacks One Continuous Call Stack

In synchronous execution, calls build a continuous stack from caller to callee. In asynchronous execution, work suspends and resumes after an event:

~~~text
request handler
    |
    v
start async operation
    |
    +----> return to event loop
                 |
                 v
             wait for I/O
                 |
                 v
             completion event
                 |
                 v
             continuation/task
                 |
                 v
             response handler
~~~

While waiting for I/O, the thread's stack no longer contains the original request handler. The continuation sits on the heap, in a task object, callback queue, or runtime scheduler.

Thus, a stack trace captured at completion shows only the event loop and current callback.

## 21. Tasks, Futures, Promises, and Continuations

Runtimes represent async work via tasks or coroutines, futures or promises, callbacks/completion handlers, continuations, event/message handlers, workflows, or job states.

While APIs differ, all preserve work state across time.

A future represents an eventual result; a continuation describes what runs once that result arrives. Neither necessarily holds a dedicated thread while waiting.

When debugging, trace where the task was created, scheduled, awaited, resumed, and where its result is consumed.

## 22. Event Loops and Callback Queues

Event loops pull events from queues and dispatch handlers. Events originate from socket readiness or I/O completion, timers, user input, message brokers, internal task completions, signals, or OS notifications.

Callbacks can schedule further callbacks or tasks. Execution chains therefore do not reside on a single stack.

### What to Observe

- Event sources and event types.
- Queue depth and queue wait time.
- Callback start/end.
- Handler duration.
- Event enqueue/dequeue timestamps.
- Callback failures and retries.

Steadily rising queue depth signals slow handlers, blocked event loops, or producers outpacing consumers.

## 23. Thread Pools and Thread Hopping

An async task can resume on a different worker thread after waiting for I/O. This is commonly called thread hopping.

~~~text
Task T starts on worker-3
    |
    v
await network I/O
    |
    v
worker-3 runs another task
    |
    v
I/O completes
    |
    v
Task T resumes on worker-8
~~~

Changing thread IDs is not inherently a bug. However, code assuming thread-local state, thread affinity, or lock ownership can fail if it violates runtime contracts.

When reading logs, never use thread ID as a unique identifier for a request/task across time.

## 24. Logical Context and Thread-Local State

Thread-local storage binds data to an OS thread. Async contexts span multiple threads.

If correlation IDs, security principals, or transaction contexts reside solely in thread-local storage, they may be lost when thread hopping occurs.

Runtimes may provide async-local/context-propagation abstractions tying data to logical execution contexts. Understand when context is captured, copied or shared, whether callbacks inherit it, whether it can leak across requests sharing a worker, and how cleanup runs on task completion/cancellation.

Never assume every runtime automatically propagates every type of context.

## 25. Causal Order Differs from Timestamp Order

Events with close timestamps or sequential log lines do not prove causal order.

Example:

- Request A spawns task B.
- Task B sends a message to service C.
- C processes and replies.
- B resumes and completes A.

Clocks across machines can skew. Logs can flush asynchronously or interleave across threads. An event appearing earlier in a log file did not necessarily happen earlier in the causal chain.

### Use Causal Identifiers

- Parent-child traces/spans.
- Correlation IDs and request IDs.
- Message IDs and causation IDs.
- Sequence numbers within a stream.
- Explicit enqueue/dequeue events.
- Monotonic clocks within the same process where appropriate.

Distributed tracing shows cross-operation causality, provided instrumentation and context propagation are complete.

## 26. Correlation IDs, Trace IDs, and Spans

Identifiers connecting events:

- **Request/correlation ID:** links logs belonging to the same request or workflow.
- **Trace ID:** identifies a distributed trace.
- **Span ID:** identifies an operation within a trace.
- **Parent span ID:** expresses parent/child hierarchy.
- **Message/correlation metadata:** links producers to consumers across queues or brokers.

Never use a thread ID as a correlation ID. A single request can traverse multiple threads, processes, or hosts.

Avoid putting high-cardinality IDs into metric labels unnecessarily; keep specific identifiers in logs/traces and use metrics for aggregation.

## 27. Distributed Tracing and Its Limitations

Traces show which services a request traversed, which operations called which, duration per span, queue/remote call latency, retries and recorded errors, or where context propagation broke.

However, traces can drop spans due to sampling, incomplete instrumentation, stripped propagation headers, or crashes before export. Span duration does not equal CPU time; it can include I/O or queue waits.

Never conclude an operation did not run simply because a span is missing from a trace. Cross-check logs, metrics, and service-side telemetry.

## 28. Async Stack Traces and Logical Stacks

Some runtimes support async stack traces, stitching logical call chains across `await`/`yield`/callback boundaries.

Logical async stacks can display the scheduling function, `await` or continuation points, resuming callbacks, and parent/child tasks.

Still, this is synthesized from runtime metadata rather than a live physical stack.

Limitations:

- Context can drop across native callbacks or message brokers.
- Some continuations are optimized or coalesced.
- Stacks can be truncated to reduce overhead.
- Multiple tasks share workers, so physical stacks cannot capture full logical chains.

## 29. Race Conditions and Timing-Dependent Bugs

Async execution readily exposes race conditions:

- Two callbacks mutate state concurrently.
- Timeouts and completions fire nearly simultaneously.
- Cancellation arrives mid-completion.
- Retries schedule before previous attempts finish cleanup.
- Shared objects accessed from multiple workers.
- Messages arrive out of order or duplicated.

Races may fail to reproduce when a debugger pauses a thread, because timing changes.

### Investigating Races

- Identify shared state and synchronization contracts.
- Log operation start/end and state transitions.
- Attach sequence/version numbers to state where helpful.
- Check locks, atomics, and memory ordering.
- Run stress tests across varied concurrency levels.
- Use deterministic schedulers/replay if supported by the runtime.

## 30. Nondeterminism and Hard-to-Reproduce Bugs

Async outcomes can depend on thread scheduling, I/O completion order, timer resolution and clocks, network latency, queue backlogs, retry timing, external service behavior, or randomness.

One passing run does not prove a race is gone. Collect sufficient events/state to recreate failure conditions.

Use stress tests, fault injection, controlled delays, fake clocks, or deterministic event schedulers. Test mocks should preserve semantics close to real environments.

## 31. Cancellation and Timeouts

Cancellation does not necessarily halt work immediately. It may only signal the task to stop at a safe point.

States to distinguish:

- Cancellation requested.
- Cancellation observed.
- Cleanup in progress.
- Task completed/cancelled.
- Underlying I/O actually cancelled vs. still running.

Timeouts can also trigger at multiple layers: request deadline, pool acquire timeout, socket timeout, server timeout, or caller timeout.

If a caller times out while underlying work keeps running, resources stay occupied and side effects still happen. Log both the timeout layer and post-timeout operation status clearly.

## 32. Retries and Duplicate Side Effects

Retries can launch multiple attempts for one logical operation. If an earlier attempt has not definitely stopped, two attempts can run concurrently.

Example:

1. Client sends an order-creation request.
2. Server processes it, yet the response is lost.
3. Client times out and retries.
4. Server receives the second request.

Without idempotency or deduplication keys, duplicate side effects occur.

When debugging, log logical operation ID, attempt number, idempotency key, parent span, and outcome per attempt.

## 33. Deadlock, Starvation, and Thread Pool Exhaustion

Async systems can suffer from:

- **Deadlock:** tasks wait on each other in a cycle.
- **Starvation:** certain tasks never get scheduled enough to progress.
- **Thread pool exhaustion:** workers are tied up by blocking or long-running work, starving other tasks.
- **Event loop blocking:** a handler runs lengthy blocking work directly on the event loop.

Symptoms include low CPU alongside high queue wait, rising pending tasks, delayed timers, or request timeouts.

### Essential Observations

- Busy/idle workers.
- Runnable queue depth.
- Blocked threads and wait reasons.
- Event loop lag.
- Task age and queue wait.
- Lock wait graphs or dependency chains if available.

## 34. Blocking Calls on Async Paths

A blocking operation on a worker or event loop ties up the thread while many other tasks wait.

Examples:

- Synchronous file/network I/O inside an async handler.
- Long lock waits.
- Sleeps/blocking waits.
- Calling native libraries that do not yield control.
- Synchronously waiting for another task to finish.

This triggers thread pool starvation or event loop stalls. When debugging, identify the blocked worker's call stack and block duration; do not look only at task counts.

## 35. Debugging Optimized and Async Code Together

Both challenges often overlap. An async callback can be JIT-inlined; task state can live in optimized objects; continuations hop workers; stack traces lose both logical parents and optimized-out variables.

In such cases:

- Source stepping may jump unpredictably.
- Thread IDs change across `await` points.
- Logical stacks rely on async metadata.
- Variables may vanish from machine state.
- JIT addresses shift after deoptimization.
- Logs missing correlation context fracture causal chains.

Combine exact binaries/symbols, runtime async diagnostics, trace contexts, and resource snapshots.

## 36. Low-Overhead Logging

Useful logs record meaningful events instead of dumping every variable continuously:

- Operation/request ID.
- Task/attempt ID.
- Trace/span ID.
- Event type and state transitions.
- Timestamps and monotonic elapsed time where useful.
- Thread/worker ID as diagnostic metadata, not primary identity.
- Resource owners and durations.
- Error categories and cancellation/timeout states.

Avoid logging secrets, sensitive payloads, or unnecessary personal data. Excessive logging alters timing and adds load.

## 37. Metrics for Async Pipelines

Metrics reveal trends and bottlenecks:

- Queue depth and queue wait durations.
- Active/pending/completed/failed tasks.
- Worker utilization and event loop lag.
- In-flight requests.
- Retry/cancellation/timeout counts.
- I/O latency and completion rates.
- Resource pool active/idle/pending.
- End-to-end latency and error rates.

Aggregated metrics do not explain a single request, yet they pinpoint which time window, instance, and subsystem require deep investigation.

## 38. Snapshots, Dumps, and Crash Artifacts

When failures happen, you can capture:

- Core dumps or process dumps.
- Thread dumps.
- Heap snapshots.
- Runtime task/async dumps.
- JIT code/symbol metadata.
- Resource/handle snapshots.
- Event loop/queue snapshots.
- Trace and log windows around the incident.

Each artifact answers a different question. Thread dumps show where threads are; task dumps show pending logical work; heap snapshots uncover state retention; core dumps aid crash analysis.

Dumps can contain secrets and sensitive data. Control access, storage, and retention.

## 39. Deterministic Replay and Record/Replay

Deterministic replay tries to recreate execution by recording inputs and events governing execution order:

- Inputs and messages.
- Scheduling decisions.
- I/O results.
- Timer events.
- Random values or seeds.
- External responses.
- Certain synchronization events.

Saving only request payloads or memory snapshots is usually insufficient. Without recording nondeterministic events, replays can diverge onto different paths.

Record/replay introduces overhead and requires runtime/OS support. When unavailable, approximate with traffic capture, fake clocks, controlled scheduling, and fault injection.

## 40. Workflow for Debugging Optimized Code

1. Identify the exact failing binary and build identifier.
2. Collect compiler/runtime versions, optimization flags, and target CPU features.
3. Fetch matching debug symbols/source revision.
4. Determine whether failure lies in source logic, native boundaries, or generated code.
5. Account for inline frames, optimized-out variables, and location mappings.
6. Use disassembly/register states when source views fall short.
7. Check JIT tiers, code versions, and deoptimization events if applicable.
8. Compare optimized vs. debug builds without treating debug-only passes as fixes.
9. Build a small reproducer and test on the exact target CPU/OS.
10. Audit undefined behavior, data races, lifetimes, and ABI contracts.

## 41. Workflow for Debugging Asynchronous Pipelines

1. Identify logical operation/request ID and trace ID.
2. Locate where the task/message was created and enqueued.
3. Trace dequeue, handler start/end, and continuations.
4. Record thread/worker IDs at each step as secondary metadata.
5. Measure queue wait, I/O wait, and dependency latency.
6. Verify context propagation across threads, callbacks, processes, and brokers.
7. Correlate parent/child spans and causation/message IDs.
8. Inspect timeouts, cancellations, and retry attempts.
9. Identify shared state, locks, and race windows.
10. Capture task/thread/resource snapshots when backlogs or failures occur.
11. Use replay/stress/fault injection to reproduce.
12. Verify cleanup and side effects after operation completion or cancellation.

## 42. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "One source line always maps to one instruction." | Optimizations can merge, drop, reorder, or inline code. |
| "Variable hidden in debugger means uninitialized." | The variable may be optimized out or lack location mappings. |
| "Call stacks always show every called function." | Inlining and tail-call optimization alter physical frames. |
| "If debug builds pass, release builds will pass." | Different timings, memory layouts, and optimizations can mask bugs. |
| "Disabling optimizations fixes the bug." | It may merely hide undefined behavior, races, or lifetime bugs. |
| "Thread ID identifies a request." | Async tasks hop workers/threads; use request/trace IDs. |
| "Async operations always keep one continuous stack." | Continuations can be stored and resumed after events on other threads. |
| "Log timestamps define causal order." | Clock skew, buffering, and concurrency decouple log order from causality. |
| "Timeout means the operation stopped." | Callers can time out while underlying I/O or side effects continue. |
| "Retries simply repeat a harmless action." | Retries cause duplicate side effects unless idempotent/deduplicated. |
| "Low CPU means the system is not bottlenecked." | Queues, locks, I/O, or pools can stall tasks even at low CPU. |
| "A missing trace span proves the operation never ran." | Sampling or propagation gaps can leave traces incomplete. |

## 43. Self-Check

**Question 1.** Why can source stepping in optimized builds jump or skip lines?

**Question 2.** How does inlining affect physical call stacks?

**Question 3.** Why might a debugger report a variable as optimized out?

**Question 4.** By what details must debug symbols match a binary?

**Question 5.** Why can JIT deoptimization change stack traces?

**Question 6.** Why do async operations lack a single continuous call stack?

**Question 7.** How does thread hopping affect correlation and thread-local state?

**Question 8.** Why are log timestamps insufficient to reconstruct causal order?

**Question 9.** How do timeouts and cancellations differ?

**Question 10.** When investigating a bug appearing only in an optimized async path, which artifacts should you collect?

### Suggested Answers

1. Compilers may drop, merge, or reorder instructions, and multiple instructions can map to the same source line or none at all.
2. Inlined functions may not create physical frames; debuggers can reconstruct only inline/logical frames from metadata.
3. Variables may be eliminated, kept in registers, or exist only as expressions debuggers cannot reconstruct at that address.
4. Build ID/UUID or equivalent identifiers, compiler output, source revisions, and artifacts must come from the exact same build.
5. The runtime reconstructs virtual/source state and switches to an interpreter or another code tier; logical execution stays intact while physical frames change.
6. Tasks can suspend, store continuations, and resume after I/O/events on another worker; the old physical stack was reused for other work.
7. Thread IDs change; thread-local data does not automatically follow tasks. Use logical context propagation and correlation IDs.
8. Clocks skew, logs buffer, and multiple threads write concurrently; rely on parent-child spans, message IDs, sequence numbers, and monotonic timing.
9. Timeouts expire waiting at one layer; cancellations request stopping. Underlying operations may keep running or need cleanup.
10. Build-matched binaries and symbols, disassembly/core dumps, JIT/deopt metadata, thread/task dumps, traces/logs, queue/resource metrics, runtime/CPU configs, and input/event sequences.

## 44. Key Takeaways

When debugging optimized code or asynchronous pipelines, ask:

1. **Which binary is running?** Build ID, optimization flags, runtime/JIT versions, and CPU features?
2. **Is source mapping reliable?** Do symbols match, do variables have locations, are frames inlined/tail-called?
3. **Where does actual state live?** Registers, stack, heap, JIT code cache, or runtime continuations?
4. **How are logical operations identified?** Request IDs, trace IDs, task IDs, message/causation IDs?
5. **Which stages did work pass through?** Enqueue, wait, resume, retry, cancel, and completion?
6. **How is causality captured?** Are parent/child spans, sequences, and event metadata complete?
7. **Are timing or concurrency factors involved?** Locks, thread hopping, queue backlogs, timeouts, or races?
8. **Which artifacts should be collected?** Symbols, disassembly, dumps, task snapshots, traces, and resource metrics?

Optimized code breaks one-to-one source mappings: variables vanish, functions inline, frames drop, or values move into registers. Asynchronous execution decouples logical call chains from physical thread stacks: tasks wait, resume on other workers, retry, or cancel while I/O keeps running. Therefore, debugging requires exact binaries/symbols, understanding compiler/JIT mappings, and combining correlation IDs, causal traces, task/thread snapshots, queue metrics, and event timelines.

For **the runtime of programs and software in general**, recognizing these limits prevents misreading debuggers, reconstructs execution chains across threads/services, separates timeouts from cancellations, and uncovers the true causes of bugs surfacing only in optimized or async execution.
