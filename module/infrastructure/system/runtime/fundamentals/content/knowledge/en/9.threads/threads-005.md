# Creating, Starting, Waiting for Completion, and Terminating Threads

A process can handle multiple tasks simultaneously: receiving new requests, reading data, computing, and writing results. To organize those execution flows, the operating system or runtime may provide **execution threads**. A thread has its own CPU context and flow of control, yet typically shares the process's address space and many resources with other threads. Therefore, creating a thread is only the first step; the system must also start the thread, coordinate with it, detect when it finishes, and reclaim associated resources.

This lesson belongs to the **Execution Threads** chapter of the **RUNTIME_FUNDAMENTALS — Understanding Runtime Independent of Programming Languages** module. In this module, *runtime* refers to the mechanisms supporting programs and software in general during execution, without being tied to a specific programming language. Thread creation APIs can differ across operating systems and runtimes; this lesson uses general concepts to explain the lifecycle without assuming a specific syntax or library.

After this lesson, you will be able to:

- Distinguish a thread from a process and a runtime-managed task.
- Explain the phases of creating, starting, scheduling, waiting, completing, and terminating a thread.
- Distinguish **waiting for a thread to complete** from requesting a thread to stop.
- Design how to collect thread results, errors, and clean up resources.
- Identify race conditions, deadlocks, and bugs when a process exits before background threads.
- Choose between direct thread creation, using a thread pool, and an appropriate task model.

## 1. What Is an Execution Thread?

An **execution thread** is a flow of control that can be scheduled to execute instructions. In common OS thread models, each thread has its own execution context, including instruction position, preserved registers, and a private stack. Threads belonging to the same process typically share:

- The process's address space, including code, libraries, and heap.
- Many global variables, data structures, and shared objects.
- Process resources such as certain files, sockets, and handles per operating system rules.
- The process's identity and security context, within the scope of the platform model.

This lets multiple threads coordinate on the same data without passing everything through IPC. However, without proper synchronization, one thread may read data while another is updating it, leading to a **race condition** or inconsistent state.

### 1.1. Distinguishing Process, Thread, and Task

| Concept | Role | Memory and resources |
|---|---|---|
| **Process** | Execution and resource management domain managed by the OS | Typically has a separate address space and security context |
| **OS thread** | Execution flow scheduled by the kernel | Typically shares address space with threads in the same process, but has private stack/context |
| **Task/job** | Logical unit of work managed by the application or runtime | Can be executed on one thread, multiple threads, or moved between threads |
| **Fiber/coroutine** | Lighter execution unit, typically dispatched by the runtime or a library | Has private continuation state; does not necessarily map to a fixed OS thread |

For example, a service process may have four OS threads for CPU processing. At the same time, the runtime can create hundreds of small tasks and schedule them onto those four threads. Hence, **task count does not necessarily equal thread count**, and creating a task does not necessarily create another OS thread.

### 1.2. A Thread Does Not Automatically Get a Dedicated CPU

Creating a thread does not mean dedicating a CPU core to it. A thread is typically placed into a runnable queue; the scheduler picks the timing and appropriate logical CPU for execution. If there are more runnable threads than logical CPUs, they must share execution time.

A thread can exist without running on a CPU because it is waiting on I/O, a lock, an event, or has not yet been scheduled. A thread's state therefore changes throughout its lifecycle.

## 2. General Lifecycle of a Thread

A common conceptual model consists of the states:

- **Created/New:** the thread object or structure has been created, yet has not started executing.
- **Ready/Runnable:** eligible to run and waiting to be granted CPU time.
- **Running:** actively executed by a CPU at the time of observation.
- **Waiting/Blocked:** waiting for an event, I/O, lock, or other condition.
- **Terminated/Completed:** the execution function has finished or the thread has been terminated; it does not continue running as the old thread.

Some systems have additional states like suspended, parked, or timed-waiting. State names and boundaries depend on the API/OS; the diagram below is a learning model, not a mandatory universal standard.

```mermaid
stateDiagram-v2
    [*] --> Created
    Created --> Ready: Start / publish
    Ready --> Running: Scheduler assigns CPU
    Running --> Ready: Preempted / yields turn
    Running --> Waiting: Waiting on I/O, lock, or event
    Waiting --> Ready: Condition satisfied
    Running --> Terminated: Execution function finishes
    Waiting --> Terminated: Terminated per supported mechanism
    Ready --> Terminated: Cancelled before running
    Terminated --> [*]
```

Specific state transition paths depend on the system. For example, one API might forbid cancelling a thread in the Created state; another system might represent a cancellation request as a flag for the thread to check upon starting.

## 3. Creating a Thread: Preparing a New Execution Flow

**Thread creation** is requesting the system or runtime to prepare a new execution unit. Depending on the platform, creation may simultaneously start the thread, or create a thread object in a non-running state for the application to start later.

When preparing an OS thread, the system typically needs to:

1. Allocate management structures and a thread identifier.
2. Prepare a stack and initial execution context.
3. Attach the thread to the corresponding process or execution domain.
4. Set the entry function/address along with parameters to pass.
5. Set attributes such as priority, stack size, or scheduling policy if supported by the API.
6. Put the thread into a ready state once the start operation completes.

This is a conceptual description. Some systems use different internal structures, and many details are decided automatically by the runtime or kernel.

### 3.1. Execution Function and Input Parameters

A thread typically needs to know **the first piece of work** it will perform. Conceptually, one can imagine:

```text
Create new thread(
    start_function = process_one_document,
    argument = document_identifier
)
```

When the thread starts, the system transfers control to the registered function or entry point. This function can call additional functions, wait for resources, spawn subtasks, and eventually return or terminate per platform mechanisms.

**Passed parameters must have a valid lifetime.** If a thread receives a reference to temporary data that the creating thread has already freed or mutated before the new thread uses it, the program may read invalid data. Who owns the data, who can modify it, and when it can be freed must be clearly defined.

### 3.2. Thread Creation Has Overhead

Creating an OS thread typically requires memory for the stack, management structures, OS registration, and scheduling overhead. Creating too many threads can lead to:

- Memory consumption for stacks and metadata.
- CPU consumption for scheduling and context switching.
- Contention on locks, CPU caches, and shared resources.
- Exceeding system thread or resource limits.
- Increased latency as too many jobs compete simultaneously.

Therefore, one should not default to needing a new OS thread for every small request. For short jobs or high loads, a thread pool or runtime task scheduler may fit better.

## 4. Starting a Thread: From Created to Executable

**Starting** is the operation that allows a thread to enter execution according to the API contract. In a split-step model, after creating a thread, the application calls start; the system moves the thread to a ready state, and the scheduler decides when it actually runs.

```mermaid
sequenceDiagram
    participant M as Creating / coordinating thread
    participant R as Runtime / operating system
    participant W as New thread
    M->>R: Create thread with function and parameters
    R-->>M: Return thread object / identifier
    M->>R: Start
    R->>R: Prepare and put into runnable queue
    R->>W: Grant CPU when scheduled
    W->>W: Execute start function
    W-->>R: Complete or raise error
```

Some APIs combine creation and start into a single operation; others allow setting attributes before starting. What matters is reading the contract accurately: **a thread object existing does not mean its function has already run**.

### 4.1. Start Does Not Guarantee Immediate Execution

After starting, a thread may:

- Be scheduled almost immediately.
- Sit in the runnable queue because the CPU is busy.
- Wait on a lock or condition before doing useful work.
- Be delayed due to priorities, resource limits, or system policies.

Therefore, do not infer that a created thread has executed a particular line just because the start operation returned. If synchronization is needed, use an event, latch, semaphore, condition variable, or corresponding protocol.

### 4.2. Execution Order Is Not Guaranteed Without Synchronization

Example:

```text
Main thread:     create W → start W → write "A"
Thread W:                           write "B"
```

The order in which A and B appear can vary depending on the schedule. W may run before, after, or interleaved with the main thread's operations. If ordering is meaningful, design an explicit synchronization relationship instead of relying on machine speed.

### 4.3. Start Is Usually a One-Time Operation

Many APIs specify that a thread object may only be started once. After it completes, the same object cannot be reused to run the function again from the beginning. To run new work, applications typically create another thread or submit the work to a pool. However, check the specific API's rules rather than inferring from method names.

## 5. How Is a Thread Scheduled and Executed?

When a thread is in the runnable state, the scheduler picks a thread to run on a logical CPU. While running, a thread may complete a portion of work, yield its turn, be preempted, or transition to waiting.

### 5.1. Context Switching

When the CPU switches from thread A to B, the system preserves sufficient context of A and restores the context of B. This allows A to resume later at the appropriate position.

Context switching does not mean the entire process heap is copied each time. Threads in the same process typically share an address space; the kernel mainly needs to manage CPU state and corresponding scheduling info.

### 5.2. Waiting and Being Woken Up

A thread may wait for:

- Completion of a read/write operation.
- Data to appear in a queue.
- A lock to be released.
- An event to be signaled.
- A timer to expire.
- Another thread to finish.

When the condition is satisfied, the thread can be moved back to the runnable state. **Being woken up does not mean the business condition definitely succeeded**; the thread must inspect the result, handle errors, or retry per contract.

### 5.3. Priority and Fairness

Some platforms allow setting thread priority or use specialized scheduling policies. High priority is not a guarantee the thread will run immediately; it is merely one factor in the policy. Setting priorities inappropriately can starve other threads of CPU (*starvation*) or make the system unpredictable.

For typical applications, stick to sensible platform defaults unless there is a measured and well-understood requirement. Do not use priorities as a substitute for synchronization or algorithm optimization.

## 6. Waiting for a Thread to Complete: What Is Join/Wait?

When another thread performs work whose result is needed for the next step, the coordinating thread can **wait for that thread to finish**. This common mechanism is called *join* or wait-for-completion.

```text
Coordinating thread:
    create W
    start W
    do some independent work
    join(W)        ← wait for W to finish
    read W's result
    continue dependent steps
```

When join finishes, the calling thread knows the target thread has terminated per the API contract. If results, exit codes, or exceptions were saved, the application can collect them afterward.

### 6.1. Join Is Not Stop

This is a very important distinction:

- **Join:** wait for another thread to finish.
- **Stop/Cancel request:** ask the thread to stop work via a supported mechanism.
- **Terminate:** forcibly end the thread or process if the platform permits.

Calling join does not automatically make the target thread stop. If the target thread runs indefinitely or waits forever for an event, a join without a timeout can wait indefinitely.

### 6.2. Join Can Block the Calling Thread

With a synchronous join API, the calling thread will not proceed until the target thread exits or the wait condition is met. If the calling thread holds a lock that the target thread needs to finish, a deadlock can occur.

Example:

```text
Thread A:
    acquire lock L
    start B
    join(B)           // A still holds L
    release lock L

Thread B:
    needs lock L to finish
```

A waits for B; B waits for the lock held by A. Neither makes progress. The fix is to redesign lock-holding scopes, avoiding joining while holding resources the target thread needs.

### 6.3. Join with Timeout

Some APIs allow waiting up to a maximum duration. If time expires before the thread finishes, the wait operation may return a timeout status; **the target thread may still be running**.

After a timeout, the application must decide: continue waiting, request cooperative cancellation, record an incomplete status, or move to a recovery plan. A join timeout must not be treated as proof the thread has stopped.

### 6.4. Do Not Self-Join

A thread calling join on itself cannot wait until it finishes while still executing the wait instruction. Many APIs will report an error or create an uncompletable wait situation. Avoid this dependency cycle.

## 7. Collecting Thread Results and Errors

A thread can complete normally or end due to an error. How errors are propagated depends on the API:

- The start function may return a value or status code.
- The runtime may store the result for another thread to collect after join.
- Unhandled exceptions/errors may be passed to callbacks, global error handlers, or terminate the process depending on the platform.
- Some APIs separate job outcomes into future/promise or task objects rather than returning results directly via the thread object.

One should not assume errors in a worker thread are always automatically thrown back to the main thread. You must identify **who owns the error and where it is observed**.

### 7.1. Result Model

A conceptual design pattern:

```text
worker():
    try:
        result = perform_work()
        publish_success(result)
    catch error:
        publish_failure(error)
    finally:
        release_worker_resources()

main():
    start(worker)
    join(worker)
    outcome = collect_outcome()
    if outcome is success:
        use(outcome.result)
    else:
        handle(outcome.error)
```

This is pseudocode. Mechanisms for storing results, catching errors, and cleanup must be implemented using the system's actual APIs. The key part is **not neglecting worker thread errors** and not using result data before a synchronization relationship guarantees the result is fully published.

### 7.2. Join and Data Visibility

When thread W writes a result and then finishes, the main thread typically needs a synchronization mechanism like join to know the data is ready under the platform's memory contract. If merely polling an ordinary variable without proper synchronization, the main thread might read stale values or encounter unguaranteed behavior under the system's memory model.

Locks, atomic variables, events, or joins can establish the required synchronization relationship. Details of *happens-before* and memory ordering depend on the language/API, but the general rule is: **data shared between threads must have clear publication and observation rules**.

## 8. Thread Termination: Completion, Exit, and Reclamation

A thread typically ends when its start function returns, executes an exit operation per API, or is terminated by a platform-supported mechanism. Upon ending:

- The thread is no longer scheduled to execute further code.
- The thread's execution context and private resources may be reclaimed per system rules.
- Results, exit codes, or error states may be retained for another thread to collect.
- Shared process resources remain alive if the process is still alive and other threads use them.

### 8.1. Thread Exit Does Not Mean Process Exit

If a secondary thread completes, other threads in the same process can continue. Conversely, if the process terminates, threads belonging to that process no longer execute.

Behavior when the **main thread** exits differs across platforms and runtimes. Some systems let the process continue while other threads remain; some application models or runtimes terminate the entire process when the main entry point finishes. You must understand the actual contract rather than assuming background threads always run to completion.

### 8.2. Joinable and Detached

Some systems distinguish joinable threads from detached threads:

| Type | Meaning | Application responsibility |
|---|---|---|
| **Joinable** | Result/exit status can be collected via a join operation | Must join or handle resources per API rules |
| **Detached** | Not waited on for exit status collection via standard join; system automatically reclaims thread state on exit per contract | Needs another channel to monitor errors/results if needed; ensure work does not depend on an exiting process lifecycle |

Not every API has an explicit detach concept. Some systems manage thread resources automatically; some require freeing objects or collecting status. Do not ignore API documentation.

### 8.3. Thread Resources and Process Resources

Some resources belong specifically to a thread, like its stack or thread-local data; others belong to the process, like the shared heap, files, and sockets. When a thread ends, private resources may be reclaimed, yet **shared resources must not be closed arbitrarily** if other threads still use them.

For example, Worker A exiting does not mean the process's shared socket should be closed if Worker B still needs it. Ownership and resource lifecycles must be clearly defined.

## 9. Requesting Cancellation and Stopping Threads

Applications often need to stop work when a user cancels a request, a deadline expires, the process is shutting down, or the work is no longer needed. However, stopping threads must be designed carefully.

### 9.1. Cooperative Cancellation

**Cooperative cancellation** is sending a request so the thread checks and stops itself at an appropriate point. Atomic flags, cancellation tokens, events, or equivalent mechanisms can be used.

```text
worker(cancel_signal):
    while more_work():
        if cancel_signal.is_requested():
            finish_or_rollback_current_unit()
            return cancelled

        process_next_unit()

main():
    start(worker)
    if shutdown_requested:
        cancel_signal.request()
    join(worker_with_timeout)
```

Pseudocode illustrates the idea and does not represent a specific language's API. In real implementations, the cancel signal must be safe when observed by multiple threads; operations waiting on I/O need a dedicated cancel/wake-up mechanism if they cannot poll the token themselves.

### 9.2. Forced Termination

Some platforms have mechanisms to forcibly terminate a thread or process. If a thread is stopped mid-operation, it might be:

- Holding a lock without any chance to release it.
- Partially updating a shared data structure.
- Writing a file or executing an incomplete transaction.
- Holding resources that require application-logic cleanup.

Therefore, forcibly terminating a thread can leave inconsistent state and stall other threads. For general applications, prefer cooperative cancellation requests, bounded wait times, and safe stopping points. If forced termination is unavoidable, you must understand its impact scope and recovery mechanisms.

### 9.3. Orderly Shutdown

When a process needs to exit, a shutdown procedure can:

1. Stop accepting new work.
2. Notify workers that the system is stopping.
3. Let workers finish in-progress work at a safe point or cancel per policy.
4. Wait for workers to finish within the allowed time.
5. Collect results/errors and release shared resources.
6. Terminate the process.

Do not exit the process immediately after sending a stop signal if business requirements need data written completely. Conversely, do not wait indefinitely on a hung worker; timeouts and fallback handling are needed.

## 10. Inter-Thread Synchronization: Conditions for Correctness

Multiple threads concurrently access shared data. If at least one thread writes data and operations are not properly coordinated, the program can exhibit race conditions.

### 10.1. Race Condition

Suppose two threads simultaneously increment a counter:

```text
counter = 10

Thread A: read 10 → add 1 → write 11
Thread B: read 10 → add 1 → write 11

Result could be 11 instead of 12
```

The reason is that incrementing comprises multiple read-modify-write steps and two threads can interleave. Using locks, atomic operations, or partitioning data ownership can solve this depending on requirements.

### 10.2. Common Synchronization Mechanisms

| Mechanism | Role | Common scenarios |
|---|---|---|
| **Mutex/lock** | Protects a data region allowing one party access per rules | Updating shared structures |
| **Semaphore** | Throttles how many parties are allowed through | Limiting workers accessing a resource |
| **Condition variable** | Allows waiting until a condition changes | Workers waiting for a queue to have data |
| **Event/latch** | Signals an event or waits for several steps to complete | Signaling config ready, waiting for worker group completion |
| **Atomic operation** | Updates/reads values under an atomic contract | Counters or status flags |
| **Barrier** | Synchronizes a group of threads at one point | Waiting for all workers to finish a phase |

No mechanism automatically makes an entire algorithm correct. Wait conditions, lock ownership, acquisition order, and error behavior must be clearly defined.

### 10.3. Deadlock and Starvation

**Deadlock** can occur when threads wait on resources held by each other. For example, A holds L1 waiting for L2, while B holds L2 waiting for L1.

**Starvation** occurs when a thread is repeatedly denied needed resources or CPU to progress even though the system remains active.

Some measures to reduce risk:

- Enforce consistent lock acquisition order.
- Hold locks for short durations.
- Avoid calling external code or joining while holding unnecessary locks.
- Use timeouts and monitor wait states.
- Design queues/fairness to match requirements.

## 11. Thread Pools and Tasks: Not Always Spawning a New Thread

If every request spawns an OS thread, the system can create too many threads as load increases. A **thread pool** maintains a group of worker threads and distributes work into a queue.

```mermaid
flowchart LR
    A["Requests / tasks"] --> Q["Work queue"]
    Q --> P["Thread pool"]
    P --> W1["Worker 1"]
    P --> W2["Worker 2"]
    P --> W3["Worker 3"]
    W1 --> R["Results / errors"]
    W2 --> R
    W3 --> R
```

Benefits:

- Reduces overhead of repeatedly creating/destroying threads.
- Caps the number of concurrent threads.
- Decouples receiving work from executing it.
- Centralizes management of queues, timeouts, and shutdown.

However, a thread pool also needs queue limits, rejection policies, or backpressure. If the queue grows unbounded, the system can still run out of memory and latency will rise even with a fixed worker count.

### 11.1. Choosing Concurrency Levels

For CPU-bound work, worker count usually needs to consider logical CPU count and synchronization overhead. For I/O-bound work, there may need to be more waiting tasks than CPUs, yet each task does not necessarily correspond to one OS thread. An asynchronous runtime can manage many waiting tasks on fewer threads.

There is no universal optimal worker count. You need to measure CPU, wait time, throughput, latency, and resource limits under real workloads.

### 11.2. Task Results and Thread Lifecycle

A thread pool can reuse a thread for many tasks. When a task completes, **the worker thread does not necessarily terminate**; it returns to the queue to accept the next job. Therefore, distinguish:

- Completing one task.
- A worker being temporarily idle.
- A worker being removed from the pool.
- The entire pool being shut down.

Joining a thread pool worker thread is usually not the way to wait for an individual task. Use futures/promises, task handles, events, or result mechanisms provided by the runtime.

## 12. Common Mistakes When Creating and Managing Threads

| Mistake | Cause | Observable consequence |
|---|---|---|
| **Forgetting to start thread** | Created object yet forgot to start as required by API | Work never runs; join may error or wait per API rules |
| **Repeated start** | Calling start multiple times on the same object when disallowed by API | Exception/state error or invalid behavior |
| **Forgetting to join/collect result** | Failing to manage joinable thread lifecycle | Exit resources/status may not be reclaimed properly per API; errors go missed |
| **Infinite join** | Worker hangs or waits on a condition that never arrives | Coordinating thread gets stuck |
| **Unsynchronized shared data** | Multiple threads reading/writing concurrently | Race conditions, wrong results, or hard-to-reproduce bugs |
| **Holding lock during join** | Target thread needs a lock held by the caller | Deadlock |
| **Expired parameter lifetime** | Thread uses a reference to already-freed data | Invalid memory access |
| **Creating too many threads** | No concurrency cap | High RAM, scheduler overhead, hitting limits |
| **Ignoring worker errors** | Nowhere to receive results/errors | Process continues yet work silently fails |
| **Premature shutdown** | Process exits before required workers finish | Lost work or incomplete data writes |

## 13. Combined Example: Creating Workers, Waiting, and Shutdown

Suppose an application processes a set of documents using three workers. The coordinating thread creates workers, dispatches work, collects results, and waits for all to finish.

```text
main():
    workers = []
    shared_queue = create_bounded_queue()
    shutdown_signal = create_cancellation_signal()

    for i in 1..3:
        w = create_thread(
            function = worker,
            arguments = (shared_queue, shutdown_signal)
        )
        workers.append(w)

    for w in workers:
        start(w)

    for document in input_documents:
        shared_queue.put(document)

    shared_queue.close_for_new_items()

    for w in workers:
        join(w, timeout = configured_limit)
        if not w.is_finished():
            shutdown_signal.request()
            wake_blocked_worker_if_supported(w)
            join(w, timeout = grace_period)

    collect_worker_outcomes()
    close_shared_resources()
```

This is illustrative pseudocode, not a compilable API. A correct implementation must clarify:

- That the queue is bounded and how full conditions are handled.
- That workers exit when the queue is closed and empty.
- Whether cancellation wakes workers waiting on the queue.
- What status join timeout returns; how still-running workers are handled.
- Where each worker's errors are recorded.
- That shared resources are only closed after no workers are using them.

### 13.1. Safe Shutdown Sequence

A controllable sequence:

1. Stop accepting new requests.
2. Close the work source or emit a stop signal.
3. Let workers finish already-accepted work per policy.
4. Wake waiting workers if closing the queue does not automatically wake them.
5. Join workers within the allowed timeout.
6. Record unfinished workers and execute recovery plans.
7. Close shared resources after no workers access them anymore.

Do not close queues, sockets, or shared memory regions while workers can still access them, unless the API specifies that operation as a safe cancellation signal.

## 14. Observing and Diagnosing Threads

When a process is unresponsive, looking at process state alone is insufficient; you need to examine individual threads and wait relationships between them.

| Symptom | Possibility | What to check |
|---|---|---|
| One thread high CPU | Loop, heavy computation, large data processing | Per-thread CPU, stack, profiler |
| Many threads in waiting state | I/O, locks, events, or empty queue | Wait reason, I/O, lock owner, queue depth |
| Coordinator thread stuck in join | Worker hasn't finished or is deadlocked | Worker stack, state, and lock dependencies |
| Thread count rising steadily | Unbounded thread creation or worker leak | Thread count over time, creation site |
| Low CPU yet high latency | Tasks waiting on resources or locked | Wait state, pools, network, storage |
| Bugs appear only under high load | Race conditions, contention, pool exhaustion | Logs with correlation ID, race detector/profiler if available |
| Shutdown does not complete | Worker missed signal, infinite I/O wait, holding locks | Cancellation path, timeouts, thread dump |

### 14.1. Thread Dumps and Stacks

A **thread dump** or equivalent state snapshot can show:

- Which threads are running or waiting.
- Which function a thread is in based on available stack info.
- Which lock or event a thread is waiting on if supported by the tool.
- Whether multiple threads are waiting on the same resource.

A single snapshot at one point in time is insufficient to conclude deadlock. You should compare multiple snapshots, inspect lock owners, wait order, and work progress.

### 14.2. Identifiers and Logging

Logs from multiple threads can interleave. To reconstruct work flows, log:

- Process ID and thread ID if provided by the platform.
- Request/task ID to correlate logs across threads.
- Start, processing start, wait, completion, error, and shutdown events.
- Wait/join durations and timeouts.
- Outcome status along with failure causes.

Do not log sensitive data solely for diagnostics. Choose appropriate log levels and ensure logging itself does not become a bottleneck with many threads.

## 15. Common Misconceptions

| Misconception | Accurate understanding |
|---|---|
| "Creating a thread means it runs right away." | Creation and start can be two steps; after start, the scheduler decides execution timing. |
| "Each thread has its own CPU." | Threads share CPUs via the scheduler, unless the system has dedicated CPU pinning configured. |
| "Join makes the other thread stop." | Join only waits for completion per the API contract. |
| "Join timeout means the worker was cancelled." | Timeout only means waiting expired; the worker may keep running. |
| "Threads in the same process have completely separate memory." | Stacks/contexts are private, yet many data regions and resources are shared. |
| "An error in a secondary thread always exits the process." | Error propagation depends on the runtime and API; applications must observe errors explicitly. |
| "Detach means cancelling a thread." | Detach changes how exit status is collected; it does not stop work by itself. |
| "A thread can be stopped safely at any instruction." | Forced termination can leave locks/resources and data in inconsistent states. |
| "Thread pool means when a task ends, the thread ends too." | Workers are usually reused for subsequent tasks. |
| "More threads are always faster than one thread." | Contention, synchronization, and scheduling overhead can degrade performance. |

## 16. Remember and Apply

When designing a thread's lifecycle, answer five questions:

1. **Who creates the thread and who owns it?** Who manages parameters, results, and reclamation timing?
2. **What starts execution?** Does the creation API start automatically or is a separate operation needed?
3. **What conditions does the thread wait on?** Can it block, time out, or never be woken up?
4. **Who waits and collects results?** Join, future, event, or what mechanism receives completion/error status?
5. **On shutdown or cancel, how does it exit safely?** Are there stop points, timeouts, cleanup, and recovery plans?

A well-managed thread has a **clear lifecycle**: created with valid data, started once per API contract, executed under scheduler coordination, synchronized when sharing state, waited on/result-collected when needed, and terminated with resources properly handled.

In **RUNTIME_FUNDAMENTALS**, threads are a component of the execution environment for organizing concurrent work. Understanding the difference between create, start, wait/join, and terminate helps avoid common bugs such as threads never running, waiting forever, missed errors, data contention, or processes exiting before work finishes—regardless of the language the software is written in.
