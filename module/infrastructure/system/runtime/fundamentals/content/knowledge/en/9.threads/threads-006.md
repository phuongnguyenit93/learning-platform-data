# Private Stacks, Thread-Local Data, and Related Limits

> **Chapter:** Execution Threads  
> **Scope:** Runtime of programs and software in general, independent of a specific programming language. This lesson explains why each execution thread typically needs a private context and stack, how thread-local data is stored, and how limits on memory, lifetime, data sharing, and task models must be considered.

## 1. Why Does a Thread Need Private State?

A process can contain multiple execution threads progressing together within a shared resource space. They typically share program code, shared data regions, the heap, and many process resources. However, each thread needs to know **where it is currently executing**, **which calls are active**, **what the temporary variables of the current call are**, and **from which position it must resume after being paused**.

Therefore, a thread typically has a private execution context, including:

- Current execution position (program counter or equivalent state).
- Registers and information needed to save/restore context.
- A private execution stack or private structure storing call frames.
- Thread-bound local data if supported by the runtime/system.
- Scheduling, wait, priority, and lifecycle state.

Imagine two threads calling the same handler function. They may run the same code segment, yet each thread must retain **its own call's arguments, local variables, and return point**. If these data were mixed together, one thread could overwrite the other thread's state and corrupt execution.

After this lesson, you should be able to:

1. Distinguish a thread's private stack from the process's heap and shared data regions.
2. Explain call frames, stack pointer, call depth, and how state is saved/restored.
3. Understand thread-local storage (TLS) and its lifetime limits.
4. Identify stack overflow, stack size limits, guard regions, and causes of excessive stack usage.
5. Distinguish OS-thread-local data from task/coroutine-local data in asynchronous runtimes.

## 2. Memory and State Map in a Multithreaded Process

In the common model of a process with multiple OS threads, threads share many resource regions, yet each thread has its own stack and CPU context.

~~~mermaid
flowchart TB
    P["Process"]
    P --> SH["Shared space"]
    SH --> CODE["Program code / libraries"]
    SH --> HEAP["Heap and shared objects"]
    SH --> DATA["Global data / shared data regions"]
    SH --> FILES["Handles, sockets, and process resources"]
    P --> T1["Thread T1"]
    P --> T2["Thread T2"]
    P --> T3["Thread T3"]
    T1 --> S1["Stack T1"]
    T1 --> C1["Registers / PC / state T1"]
    T1 --> L1["TLS T1"]
    T2 --> S2["Stack T2"]
    T2 --> C2["Registers / PC / state T2"]
    T2 --> L2["TLS T2"]
    T3 --> S3["Stack T3"]
    T3 --> C3["Registers / PC / state T3"]
    T3 --> L3["TLS T3"]
~~~

The diagram is a conceptual model. Physical layout, address regions, where TLS is stored, and how stacks are managed depend on the OS, architecture, runtime, and thread type. Some runtimes use user threads or coroutines with dynamically allocated private stacks; some tasks do not have private stacks in the traditional sense.

### Data Region Distinction Table

| Region/state | Typical ownership scope | Typical data | Can another thread access it? |
|---|---|---|---|
| **Thread stack** | One thread or one execution unit with a private stack | Call frames, automatic local variables, return addresses, temporary data | Generally should not; can be accessed indirectly if addresses are shared |
| **TLS** | One data copy per thread within a defined scope | Counters, auxiliary state, small caches, library context | Usually cannot directly access another thread's copy without explicit mechanisms |
| **Heap** | Usually belongs to the process/runtime address space | Objects with flexible lifetimes, buffers, data structures | Possible, given references and access permissions |
| **Global/shared data** | Process or module | Configuration, lookup tables, shared state | Can be read/written by multiple threads; needs synchronization rules if mutated |
| **Registers and CPU state** | Currently scheduled thread | PC, stack pointer, general-purpose registers, execution flags | Scheduler must save/restore during context switches |

Do not conclude that a stack always resides in a fully pre-allocated region of physical RAM. The operating system may reserve a virtual address range upfront and only fault in physical pages on access. Configured stack size and actual RAM consumed are two different concepts.

## 3. What Is a Thread's Private Stack?

A **thread stack** is a storage region used for function calls and associated execution state of that thread. When a function is called, the runtime or calling convention may create a **call frame (stack frame)** to hold data needed for that invocation.

A call frame may contain:

- Return address or continuation point after the function returns.
- Parameters and local variables needing memory storage.
- Saved register info or data for restoration.
- Reference to the previous call frame or unwind metadata.
- Scratch area for expressions and intermediate results.

Not every local variable is placed on the stack. A compiler or runtime may keep a value in a register, eliminate no-longer-needed values, or place data on the heap if lifetime and usage require it. A stack frame is a useful organizational model, not a record with an identical layout across all architectures.

### 3.1. Example of a Call Chain

Suppose a thread executes:

~~~text
main
  -> process_request
       -> read_info
            -> parse_record
~~~

As functions call nested functions, the stack may hold frames in order:

~~~text
Top of stack
  Frame: parse_record
  Frame: read_info
  Frame: process_request
  Frame: main
Bottom of stack
~~~

When `parse_record` returns, its corresponding frame is popped off the stack and the thread resumes inside `read_info`. Subsequently, remaining frames continue to be reclaimed in return order.

### 3.2. Why Does Each Thread Need a Private Stack?

Suppose T1 and T2 both run `process_request`:

| State | Thread T1 | Thread T2 |
|---|---|---|
| Parameter | request A | request B |
| Temp local variable | result A | result B |
| Return point | call site from handler A | call site from handler B |
| Call depth | 4 frames | 6 frames |

Two threads use the same code yet need different call states. If they shared a single stack without separate partitioning, nested function calls and pausing/resuming would cause the two threads' frames to overwrite each other.

### 3.3. Stack Pointer and Context Switching

A running thread has a stack pointer (SP) or equivalent state identifying the current stack position. When the scheduler switches the CPU from T1 to T2, the system must save sufficient state of T1 and restore T2's state, which may include:

- Next instruction position.
- Stack pointer.
- Registers required to be preserved per calling convention.
- Control state and necessary management metadata.

When T1 runs again, it resumes with the stack pointer and state matching its prior execution. Context switching does not mean copying T1's entire stack over T2's stack; typically each thread already has its own stack region and the system saves/restores the pointer along with related state.

## 4. Call Frames, Local Variables, and Data Lifetime

### 4.1. Local Variable Does Not Mean Thread-Exclusive Data

A variable declared inside a function body typically has local access scope per language rules, yet that does not automatically guarantee the data always resides on the stack or cannot be shared.

Example:

~~~text
function process():
    temp_var = create_data()
    return reference_to(temp_var)
~~~

If a reference to data outlives the function call, the system needs a mechanism ensuring valid lifetime. The data may be placed on the heap, managed via ownership/references, or rejected if the model disallows outliving references.

Keep in mind:

- **Name scope:** where the variable name can be used.
- **Lifetime:** the duration over which the data remains validly alive.
- **Storage location:** stack, register, heap, TLS, or another region.
- **Access rights:** which execution units can read/write the data.

These four factors are related but not identical.

### 4.2. Call-Local Variables vs. Thread-Local Variables

| Data type | Created when? | Ends when? | Scope |
|---|---|---|---|
| Function-local variable | On each call invocation, depending on implementation | When call lifetime ends or per storage rules | One invocation |
| Static/module variable | Per module or process load/init rules | When module/process/runtime exits or per policy | Can be shared by multiple threads |
| Thread-local | When a thread creates or accesses the TLS copy per runtime mechanism | When thread exits or when module/runtime reclaims per rules | One copy bound to each thread |
| Heap object | When allocated or created | When freed/collected or out of owners | Can be shared |

A function-local variable can be created many times on the same thread across different calls. TLS typically outlives a single function call and can be used by many functions on the same thread.

### 4.3. Recursion and Call Depth

Each recursive call can create an additional call frame. If the base condition is never reached or depth is too great, the stack can exceed its limit.

~~~text
call f(5)
  f(5) calls f(4)
    f(4) calls f(3)
      f(3) calls f(2)
        f(2) calls f(1)
          f(1) returns
~~~

Call depth is not the sole factor determining stack usage. A function with a large frame, many temporary buffers, or nested call paths can consume much more stack. Tail-call optimization, inlining, and how a compiler lays out frames can also alter consumption.

## 5. Thread-Local Storage (TLS)

**Thread-local storage (TLS)** is a mechanism allowing a variable or data region to have a private copy per thread, within the scope defined by the process/module/runtime. Multiple threads can use the same TLS variable name while each thread reads/writes its own copy.

For example, a request handler needs to keep the current request ID so deeply nested functions can write logs without passing parameters through every call:

~~~text
thread-local current_request_id

function handle(request):
    current_request_id = request.id
    perform_processing_steps()
    current_request_id = NONE

function write_log(message):
    write(current_request_id, message)
~~~

If two threads handle two different requests, each thread can see its own request ID. However, this example is only safe if the related work genuinely stays on the same thread throughout the period TLS needs to be read.

### 5.1. TLS vs. Shared Global Variables

~~~mermaid
flowchart TB
    P["One process"]
    P --> G["Shared global variable"]
    P --> T1["Thread T1"]
    P --> T2["Thread T2"]
    T1 --> A["TLS copy of T1"]
    T2 --> B["TLS copy of T2"]
    T1 --> G
    T2 --> G
~~~

With a shared global variable, multiple threads can access the same data location. If concurrent writes occur, a synchronization mechanism or read-only-safe design is required.

With TLS, each thread has its own copy. Operations on a private copy usually do not need a lock just to guard against other threads accessing the same TLS variable. However, if a thread takes the address of its TLS copy and shares that pointer with another thread, the data becomes cross-accessible and requires appropriate lifetime/synchronization rules.

### 5.2. How Is TLS Implemented?

Details depend on the platform. Conceptually, the runtime or operating system needs to:

1. Identify variables/data regions marked thread-local.
2. Create or allocate a data copy for each thread.
3. Associate that copy with the thread's identifier/context.
4. When code accesses a TLS variable, locate the current thread's copy.
5. When a thread exits or a module is unloaded, handle data and destructors per policy.

Some platforms reserve TLS space on thread creation; others use indirect lookup or lazy allocation. One should not assume TLS access cost always equals ordinary local variable access.

### 5.3. When Should TLS Be Used?

TLS is useful when data:

- Belongs to a single thread's context and does not need frequent sharing.
- Is used by many functions on the same thread without wanting to thread parameters through many layers.
- Has a lifetime tied to the thread, such as scratch buffers, library state, or per-thread counters.
- Reduces contention on a shared variable, when data can genuinely be separated independently.

Example: per-thread statistics counters can be updated privately and aggregated periodically. This reduces lock contention, though it requires an aggregation mechanism and handling when threads exit.

### 5.4. Limits of TLS

- **Does not automatically follow tasks:** a task moving to another thread may see different TLS.
- **Does not automatically synchronize data:** TLS only separates variable copies; it does not synchronize other resources they reference.
- **Not persistent forever:** when a thread exits, its TLS copy may be reclaimed.
- **Memory cost:** each thread may need its own copy; large thread counts increase cost.
- **Initialization and destruction rules:** init/destroy ordering across modules and TLS can be complex.
- **Hard to propagate context across boundaries:** callbacks, worker pools, coroutines, and async operations can switch threads.

## 6. Stack and TLS Are Not the Same Thing

The stack holds call state and data tied to the current execution progress. TLS holds data with a thread-scoped lifetime, accessible across many different invocations.

| Criterion | Thread stack | TLS |
|---|---|---|
| Goal | Store call frames, temporary variables, and call state | Store data bound to a thread |
| Allocation | Usually tied to the thread's stack or task's stack | Per runtime/OS TLS mechanism |
| Lifetime | Typically varies with calls and stack depth | Typically tied to thread or module lifetime |
| Access | Via call frame/stack pointer or equivalent | Via current thread's TLS identifier |
| Capacity | Bounded by stack limit; grows with calls and frame data | Scales with number of TLS variables and thread count |
| Sharing | Should not share frame/stack addresses arbitrarily | Each thread has a private copy, yet pointers can be shared |

Do not place large, long-lived data on the stack merely because it is used by one thread. Nor should every piece of local state be put into TLS; TLS can hide dependencies, make functions hard to test, and obscure context tracking.

## 7. Stack Size Limits

Stacks typically have limits to control memory usage and detect out-of-bounds access. Limits can be set by the OS, runtime, thread configuration, or embedded platform.

Factors that grow the stack:

- High function call depth.
- Recursion lacking a proper base condition.
- Call frames containing many local variables or large scratch buffers.
- Deeply nested call chains through many library layers.
- Certain error-handling or callback patterns adding extra call frames.
- Runtimes using private stacks per task/coroutine when task counts are high.

### 7.1. Stack Overflow

**Stack overflow** occurs when stack usage exceeds the allocated region or protected boundary. Consequences can be memory access faults, exceptions/traps, process termination, or runtime-specific errors.

~~~mermaid
flowchart TD
    A["Call function / create frame"] --> B["Stack usage increases"]
    B --> C{"Valid stack space left?"}
    C -->|Yes| D["Continue execution"]
    D --> A
    C -->|No| E["Hit guard region / exceed limit"]
    E --> F["Stack overflow or fault"]
    F --> G["Runtime / OS handles error"]
~~~

### 7.2. Guard Page / Guard Region

Some systems place a guard region near the stack boundary. When access crosses into that region, the system can detect it and raise an error rather than allowing silent overwriting of adjacent memory.

A guard page does not make the stack infinite and does not guarantee all stack errors are detected identically. Exact mechanisms depend on the platform, stack growth pattern, and access pattern.

### 7.3. Stack Size and Actual Memory

A stack size configuration may specify a maximum address range or allocation limit. That does not necessarily mean the entire range occupies physical RAM upfront. Pages may be committed on demand, depending on the OS and implementation.

With thousands of threads carrying large stack reservations, address space and management metadata can still become a limit even if each thread touches only a small fraction of its stack.

### 7.4. Ways to Reduce Stack Overflow Risk

- Reduce recursion depth or convert to loops when appropriate.
- Avoid very large arrays/buffers on the stack; consider the heap or dedicated managed regions.
- Limit nesting depth when processing input.
- Inspect callback chains and error handlers that could recurse.
- Configure stack sizes based on measured demand rather than increasing arbitrarily.
- Use guards and appropriate observability tools.
- For runtimes with tasks/green threads, check whether stacks are private or shared, and whether stacks can grow dynamically.

Increasing stack size can help a valid workload needing deep calls, yet it increases potential resource usage per thread. If the cause is infinite recursion or abnormally huge data, raising the limit only delays the failure.

## 8. Private Stacks and Different Thread Models

Not every thread is an OS thread with a fixed-size stack.

| Model | Scheduled unit | Private stack/state | Points to note |
|---|---|---|---|
| **OS thread** | Thread managed by the operating system | Typically has a private stack | Stack size and state are bound to the thread |
| **User-level thread/green thread** | Runtime manages many logical threads on fewer OS threads | May have a private stack or private state structure | May switch across OS threads depending on runtime |
| **Coroutine** | Runtime or program dispatches suspend/resume points | May store state in heap frames/objects, or stackful private stack | Does not necessarily have a dedicated OS thread |
| **Task in worker pool** | Executor/worker pool | Usually stores task state in a dedicated struct; stack depends on model | Task can run on a different worker between resumptions |

### 8.1. Stackful and Stackless Coroutines

A **stackful** coroutine typically keeps a stack or equivalent structure for call state, allowing suspension inside nested call chains per runtime mechanisms.

A **stackless** coroutine typically represents continuation state as a frame/object holding variables that must survive across suspend points. It does not need a full dedicated stack like an OS thread.

This is a broad classification; runtimes may use hybrid implementations or different terminology.

### 8.2. Why Is TLS Not Always Suitable for Tasks?

Suppose Task A starts on worker T1:

1. Task writes request ID into T1's TLS.
2. Task waits on network and suspends.
3. Worker T1 is used to run another task.
4. When data arrives, Task A resumes on worker T2.
5. Task reads TLS and gets T2's request ID, not the data written on T1.

Therefore, TLS binds to the **physical/OS thread**, whereas request context should bind to the **logical task**. In runtimes capable of migrating tasks across workers, use task-local/context propagation or pass context explicitly per what the runtime model supports.

~~~mermaid
sequenceDiagram
    participant T1 as Worker T1
    participant A as Task A
    participant T2 as Worker T2
    A->>T1: Start and write TLS
    A->>A: Suspend waiting for I/O
    T1->>T2: Worker T1 runs another task
    A->>T2: Resume on worker T2
    A->>T2: Read current TLS
    Note over A,T2: TLS belongs to T2, does not automatically carry A's state
~~~

This is why you must distinguish **thread-local**, **task-local**, **request context**, and **explicitly passed data**. Choosing the wrong scope can mix data between requests, lose trace info, or cause security bugs.

## 9. Local Data Does Not Eliminate All Concurrency Issues

Stacks and TLS help isolate some state, yet do not make the entire program thread-safe.

### 9.1. Pointers Escaping Local Scope

A thread can take the address of a variable on the stack or in TLS and give it to another thread. If the data is accessed after its lifetime ends, use-after-return or accessing reclaimed memory can occur.

Design bug example:

~~~text
function create_job():
    temp_var = create_buffer()
    send_address_of(temp_var) to another thread
    return
~~~

If `temp_var` lives on the function's stack, once the function returns that address is no longer valid for another thread to use. Ownership must be transferred to memory with a suitable lifetime or the data copied.

### 9.2. TLS Can Hold References to Shared Data

TLS separates reference copies, not necessarily the referenced objects. Two threads can have two separate TLS variables pointing to the same heap object. If both mutate that object, synchronization is still required.

### 9.3. Global and Static Data Remain Shared

A global variable or module state is usually visible to many threads. Using stack/TLS for temporary data does not automatically solve race conditions in shared data regions.

### 9.4. Safety Rules

- Never share pointers to a stack frame after the frame's lifetime ends.
- Define who owns an object and who is allowed to mutate it.
- Use synchronization, immutable data, or message passing for shared data.
- Do not assume TLS makes every operation inside a TLS-referenced object safe.
- Check lifetimes when threads exit, modules unload, or tasks switch workers.

## 10. Lifecycle of TLS and Data When a Thread Exits

When a thread exits, its stack is no longer used for further execution. The runtime/OS can reclaim the stack region and state structures. TLS copies and thread-bound resources may also need to be destroyed or freed.

### 10.1. Destructors and Cleanup

Some platforms let you attach destructors or cleanup handlers to TLS data. When a thread exits normally, the runtime can invoke these functions per specific rules.

However, do not assume:

- Cleanup always runs when a thread is forcibly terminated.
- Destruction order across TLS variables or modules is identical across all platforms.
- Destructors can safely call any other service, as those services may have already exited or be shutting down.
- A TLS destructor cannot loop infinitely or recreate data without bounds.

### 10.2. Thread Pools and Leftover Data

In a worker pool, an OS thread can outlive a single task. A worker's TLS can persist across many tasks. If Task A writes a request ID into TLS without clearing it, Task B running later on the same worker may mistakenly read A's ID.

Therefore:

- Distinguish **per-thread** data from **per-request** data.
- Clear/reset TLS after completing a unit of work if data is not allowed to persist across tasks.
- Prefer context/task-local for request-scoped state.
- Add tests for worker reuse and error/cancellation paths to catch context leaks.

### 10.3. Module Unload and TLS

If a module defines TLS or destructors, unloading the module while threads still hold related TLS copies can create lifetime issues. The environment must ensure destructor code and data remain valid until all related copies are reclaimed, or refuse module unload under unsafe conditions.

This is an implementation detail depending on the runtime and loader, yet the general principle is **code used to destroy data must still exist when destruction is invoked**.

## 11. Costs and Limits When Having Many Threads

Each thread may require a stack, TLS, control structures, kernel/runtime metadata, and other resources. Therefore, increasing thread count increases costs even when threads are not running concurrently.

| Resource | Scales with | Consequence |
|---|---|---|
| Stack reservation/commit | Thread count and stack config | Address space and memory can grow |
| TLS | Thread count × TLS size | Data duplicated many times |
| Thread metadata | Thread count | Memory usage and management overhead |
| Scheduler/context switch | Contention level and runnable thread count | Context-switching overhead |
| Lock contention | Threads accessing shared state concurrently | Increases wait times and lowers throughput |
| Worker/resource handles | Thread count and attached services | Increases handles, connections, or background resources |

### 11.1. Calculating Stack Budget

A simple estimate:

~~~text
Nominal stack budget
  ≈ thread count × configured stack size per thread
~~~

This estimates the configured/reserved stack region, not meaning all physical memory is already consumed. You also need to measure commit/resident levels, guard regions, and how the platform manages pages.

Hypothetical example: 500 threads, each with a 1 MiB stack reservation, gives a total nominal stack address space of roughly 500 MiB. Actual RAM used can be much lower if most of the stack is untouched; still, address space, metadata, and system limits must be accounted for.

### 11.2. TLS Can Multiply Memory Usage

If each thread has 64 KiB of TLS data across 500 threads, nominal TLS data can reach about 31.25 MiB, excluding metadata and alignment. If TLS holds large caches or buffers, duplication costs can be significant.

Do not stuff large buffers into TLS just to avoid locks. Consider a synchronized shared pool, on-demand allocation, capping worker count, or task-local scoped to actual required lifetime.

### 11.3. More Threads Does Not Mean More CPU

Increasing thread count can help hide I/O wait time or exploit multiple cores when parallel work exists. However, it can also increase:

- CPU competition and Ready queue time.
- Context switching.
- Lock and cache contention.
- Stack/TLS memory.
- Thread creation/destruction and management overhead.

Appropriate thread counts depend on workload characteristics, core count, wait times, resource limits, and how the runtime dispatches work.

## 12. Diagnosing Stack and TLS Issues

### 12.1. Stack Overflow

Symptoms may include:

- Errors occurring when descending through many calls.
- Crashes/faults near stack limits or guard regions.
- Stack traces showing repeating call chains.
- Deeply nested inputs triggering failures more frequently.

Investigate by checking call depth, frame sizes, recursion, large local buffers, and actual stack sizes per thread type. Do not simply raise stack size while ignoring potential unbounded recursion.

### 12.2. TLS Data Mixing Between Requests

A worker pool processes request A then request B. If B logs with A's request ID, check:

1. Is that data stored in TLS, task-local, or a shared variable?
2. Are workers reused?
3. Does the success path reset context?
4. Do error, timeout, or cancellation paths bypass cleanup?
5. Can tasks resume on a different worker?

### 12.3. Accessing Data After Thread Exit

If a callback holds a pointer to an exited thread's TLS, or holds the address of a stack variable from a returned function, the data's lifetime may have expired. Check ownership, callback execution timing, and cancellation/synchronization on thread stop.

### 12.4. Measurements to Collect

| Data | Purpose |
|---|---|
| Thread and worker counts | Determine parallelism level and baseline resources |
| Configured stack size and usage if measurable | Spot threads near limits |
| Stack depth/trace | Detect recursion or deep call chains |
| TLS size per module/thread | Estimate duplication overhead |
| Thread creation and exit durations | Evaluate lifecycle overhead |
| Ready/Waiting/Running time | Distinguish CPU contention from event waiting |
| Context/task ID and worker ID | Track whether tasks switch workers |
| Cleanup/cancellation traces | Spot unreset context data |

## 13. Real-World Scenario: Request Context in a Worker Pool

A server has four shared worker threads to process many requests. Each request has an ID and some logging metadata. Developers store the request ID in TLS so deep helper functions can write logs.

~~~mermaid
sequenceDiagram
    participant Q as Request queue
    participant W1 as Worker T1
    participant W2 as Worker T2
    participant L as Logger
    Q->>W1: Request A
    W1->>W1: TLS request_id = A
    W1->>L: Write log inside request A
    L-->>W1: Write done
    W1->>W1: Finish A but forget to reset TLS
    Q->>W1: Request B
    W1->>L: Write initial log of request B
    L-->>W1: Log carries request_id = A (wrong)
    Q->>W2: Request C
    W2->>W2: TLS request_id = C
~~~

The bug does not stem from TLS being shared between T1 and T2. The bug stems from **T1 being reused** and stale data not being cleared before processing request B.

### How to Fix

- Scope request context to task/request if the runtime has an appropriate mechanism.
- If using TLS, set the value at the start of each request and reset it in cleanup that always runs, including on error/cancel.
- Do not let late-firing callbacks read worker TLS after the request has ended.
- Log both request ID and task/worker ID in traces to detect improper context propagation.

If a task can suspend and resume on a different worker, raw TLS is insufficient to represent request context; context propagation or explicit context passing is required.

## 14. Common Misconceptions

| Misconception | Appropriate understanding |
|---|---|
| "Each thread has its own address space." | Threads in the same process typically share an address space; stacks and execution state are the private parts. |
| "Every local variable lives on the stack." | Variables may be in registers, heap, TLS, or optimized away. |
| "Local variables cannot be accessed by another thread." | A variable's address can be shared; lifetime and access permissions must be examined. |
| "TLS is just like a private stack." | Stacks serve call frames; TLS holds data with thread-scoped lifetime. |
| "TLS makes all data inside thread-safe." | Objects pointed to by TLS can still be shared and require synchronization. |
| "A task always stays on the same OS thread." | Runtimes can move tasks across workers; thread TLS does not automatically follow the task. |
| "Increasing stack size always fixes stack overflow." | Infinite recursion or oversized frames can still exceed the new limit. |
| "Configured stack size equals RAM already used." | It may only be reserved address space; resident/committed RAM depends on allocation behavior. |
| "When a thread exits, all related data is cleaned immediately in a predictable order." | TLS destructors, module unloading, and cleanup depend on the platform; forced termination can skip cleanup. |
| "More threads always make a program faster." | Stack/TLS overhead, context switching, contention, and CPU limits can degrade performance. |

## 15. Practice Exercises

### Exercise 1 — Classifying Storage Regions

A process has two threads T1 and T2. Both call a handler function. Inside the function there is a temporary variable, a TLS counter, and a read-only global lookup table.

Determine:

1. Does each call's temporary variable need to be kept separate?
2. Do T1 and T2 see the same TLS copy?
3. Can both threads read the lookup table concurrently?
4. If the lookup table is updated while being read, what must be considered?

**Reference answer:** Each invocation needs separate temporary state per its lifetime; T1/T2 have separate TLS copies; global data can be read concurrently if immutable or reads are properly protected; concurrent updates require synchronization or snapshot/immutable replacement mechanisms.

### Exercise 2 — Finding Causes of Stack Overflow

A tree-structured input processor suffers stack overflow only when input has very high depth. State:

- Two causes related to the algorithm.
- Two causes related to call frame size or stack limits.
- One way to replace recursion with an iterative structure/explicit stack.
- Why increasing stack size should only be part of the evaluation.

### Exercise 3 — TLS and Task Migration

Task A writes a request ID into TLS on worker T1, suspends waiting on the network, and resumes on T2. When reading TLS, the task gets different data.

Explain the cause, draw the event sequence, and propose two ways to preserve context: task-local/context propagation and explicit context passing.

### Exercise 4 — Estimating Memory Cost

A service has 300 OS threads. Each thread is configured with a 2 MiB stack reservation and 24 KiB of TLS. Calculate:

- Total nominal stack reservation.
- Total nominal TLS capacity.
- Why actual RAM cannot be assumed equal to the sum of those two numbers?

**Verification answer:** Nominal stack reservation is 600 MiB; nominal TLS is 7,200 KiB, equivalent to roughly 7.03 MiB in MiB units. Actual RAM also depends on touched stack pages, commit/resident status, metadata, alignment, guard regions, and how TLS is allocated.

### Exercise 5 — Worker Pool and Cleanup

A worker processes request A, then request B. TLS holds request ID, temporary access permissions, and a counter. Request A ends with an exception; cleanup does not run. What risks might request B encounter?

Propose how to guarantee context reset across success, error, timeout, and cancellation paths. State which data should be task-local instead of thread-local.

## 16. Stack and Local Data Design Checklist

When examining a runtime or designing multithreaded software, ask:

1. **Which execution unit has a private stack?** OS thread, user-level thread, coroutine, or task?
2. **What does the stack hold?** Call frames, parameters, temp variables, return state, and unwind data?
3. **What are the stack size and limits?** Are there guard regions, stack growth, or per-worker limits?
4. **Which data truly needs to be per-thread?** Could it be TLS, call-local variables, task-local, or shared data?
5. **How long is the data's lifetime?** Across a call, across a task, across a worker, or until thread exit?
6. **Do any addresses/pointers escape local scope?** Who owns them and when do they become invalid?
7. **Can tasks switch workers?** If so, by what mechanism is context propagated?
8. **Does TLS hold references to shared objects?** If so, what are the synchronization rules?
9. **How does the thread pool reuse workers?** Is stale context reset on every exit path?
10. **What is the per-thread cost?** Have stack reservation, TLS, metadata, and context switching been measured?
11. **Is cleanup reliable?** What happens when a thread is forcibly cancelled or a module is unloaded?
12. **Is diagnostic evidence available?** Are stack traces, call depth, worker ID, task ID, and TLS/context traces enough to distinguish bugs?

Private stacks let each thread maintain independent call chains and execution state; TLS helps retain data tied to a thread's lifecycle. Yet both mechanisms have distinct limits on size, lifetime, sharing, and cost. By accurately distinguishing **stack, TLS, heap, shared data, and task context**, you can design safer multithreaded runtimes and accurately diagnose related issues—independent of any specific programming language.
