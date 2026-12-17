# Distinguishing Synchronous, Asynchronous, Blocking, and Non-Blocking

## 1. Why Separate the Four Concepts?

A program can read files, send network requests, query a database, or process a computational task. When invoking an operation, there are two different questions:

- **Control flow and how the result is received:** must the caller finish the operation before continuing, or can it initiate the work and receive a notification/result later?
- **Wait behavior of the current call:** does the call hold the thread or execution flow in place until the condition completes, or return control immediately?

These two questions correspond to two pairs of concepts:

- **Synchronous / asynchronous:** describes how the operation and work completion are organized with respect to the caller.
- **Blocking / non-blocking:** describes whether the current call must wait in place or can return control immediately.

This lesson belongs to the **Asynchronous Execution** chapter of **RUNTIME_FUNDAMENTALS** — exploring runtime concepts independent of programming language. "Runtime" in this lesson refers to the runtime of **programs and software in general**, not belonging to any specific programming language. The concepts apply to OS APIs, I/O, native runtimes, virtual machines, event loops, worker pools, services, and task-processing systems.

**Key takeaway:** synchronous/asynchronous and blocking/non-blocking are two axes that must be distinguished. An asynchronous operation can be awaited using a blocking call; a non-blocking API may require the caller to retry on its own or check status. Asynchronous is not synonymous with parallel, and non-blocking does not mean the operation has completed.

## 2. What Is Synchronous?

A **synchronous** operation has a direct completion relationship with the caller's control flow: the caller performs the operation and receives the result/completion status in a sequential manner for that call before proceeding past the point where the result is used.

Conceptual example:

    result = read_file(path)
    process(result)

Under the synchronous contract, the file-read call returns the result of the read operation to the caller; the program uses the result after the call returns.

Synchronous does not necessarily mean the entire application only does one thing. A program with multiple threads can execute many synchronous calls at the same time on different threads. This term describes the relationship between **a specific call and the caller**, not the entire system.

### Characteristics

- Control flow is usually easy to read in call-then-receive-result order.
- Errors from the operation are usually returned directly or raised within the call itself.
- The caller usually knows the result at the point where the call completes.
- If the operation must wait for a resource, the call may block the thread until completion.

The last point is a common possibility, not the definition of synchronous. A synchronous operation can also be non-blocking if it immediately returns a "not ready" status instead of waiting.

## 3. What Is Asynchronous?

An **asynchronous** operation allows the caller to initiate work and continue its control flow before that work completes. The result or completion status is provided later via a callback, event, future, promise, task, completion queue, or an equivalent mechanism.

Conceptual example:

    operation = start_read_file_async(path)
    do_other_work()
    result = await_completion(operation)
    process(result)

The initiation call returns a representation of the ongoing work. The program can do other work and then wait for or receive the result when the work completes.

### Characteristics

- Separates initiation time from completion time.
- Can manage many pending operations without keeping a blocked thread per operation.
- Results/errors are delivered through a separate completion channel.
- Requires managing state, cancellation, timeouts, and data lifetime while the operation is running.

Asynchronous describes **how to coordinate with unfinished work**, not that the work must run on another thread or across multiple cores.

## 4. What Is Blocking?

A **blocking** call does not return control to the caller until a specific condition is met. That condition can be operation completion, data readiness, lock acquisition, or an event occurring.

Example:

    data = blocking_read(socket)
    process(data)

If data is not available yet, the calling thread may be put into a waiting state. It does not continue executing the statement after the call until the call returns.

Blocking is usually discussed at the level of the **calling thread or execution flow**. If one thread is blocked, other threads in the process can still continue running.

### Blocking Does Not Necessarily Consume CPU Continuously

A thread waiting for I/O or a condition is usually placed by the operating system into a sleep/wait state and does not occupy a core running a continuous loop. However, it still holds resources such as its stack, thread state, and potentially locks or associated objects.

## 5. What Is Non-Blocking?

A **non-blocking** call returns control immediately if the completion condition is not yet ready, instead of waiting in place. The outcome can be:

- Partial data that is already ready.
- A "cannot perform right now" status.
- A code indicating a retry is needed.
- A handle or status for continued tracking.

Conceptual example:

    result = try_read_nonblocking(socket)
    if result == WOULD_BLOCK:
        do_other_work()
    else:
        process(result.data)

Non-blocking does not mean the operation always succeeds immediately, has zero latency, or consumes no resources. It only states that the call does not hold the caller waiting until an unready condition is satisfied.

### Avoiding Busy Waiting

A program can make non-blocking calls continuously in a loop:

    while not ready:
        result = try_read_nonblocking(socket)

Without an appropriate pause, event notification, or wait mechanism, the loop can consume CPU to check status continuously. This is **busy waiting**. Non-blocking should be combined with controlled polling, readiness notification, an event loop, or appropriate backoff.

## 6. Two Independent Axes: Synchronous/Asynchronous and Blocking/Non-Blocking

The two pairs of concepts are not two names for the same thing. They can be analyzed using two questions:

| Axis | Question |
| --- | --- |
| **Synchronous / asynchronous** | Is the result tied to the current call, or completed/observed through a separate mechanism after initiation? |
| **Blocking / non-blocking** | Does the current call wait in place or return control immediately when it cannot complete yet? |

### Concept Matrix

| Combination | Behavior | Example |
| --- | --- | --- |
| **Synchronous + blocking** | The call waits for the operation to complete and returns the result directly | Reading a file using a standard synchronous API |
| **Synchronous + non-blocking** | The call immediately returns available data or a not-ready status; the caller decides to retry | Reading a socket in non-blocking mode and receiving WOULD_BLOCK |
| **Asynchronous + non-blocking** | Initiates the operation, returns a handle/future; receives notification/result later | Submitting async I/O and continuing to process other work |
| **Asynchronous + blocking wait** | The operation was initiated asynchronously, but the caller uses wait/get/join to wait for completion | Submitting a task and then calling wait or getting the result in a blocking way |

The last cell must be read at the right level: **the work is initiated asynchronously**, but the call waiting for the result blocks the current thread. An API can provide an async operation while also providing a blocking wait function on that operation's future.

Not every library names or categorizes APIs the same way. Identify the behavior of the specific call, the work object, and the waiting thread.

## 7. Control-Flow Comparison Diagrams

### Synchronous Blocking

    Caller:  start ───── wait for operation ───── result ── continue
    Worker:             perform operation

The caller does not proceed past the point where the result is used until the operation returns.

### Asynchronous Non-Blocking

    Caller:  start ── receive handle ── other work ── completion handler
    I/O:             ───────── perform operation ───── complete

The caller can do other work while the operation is being processed.

### Async with Blocking Wait

    Caller:  submit async ── wait/get ─────────────── result ── continue
    Task:                 queued ── execute ── complete

The task may run elsewhere, but the thread calling wait/get remains blocked until a result is available.

## 8. Example: Reading a File in Four Ways

Suppose an application needs to read a file:

| Approach | Behavior |
| --- | --- |
| Synchronous blocking | Calls read; thread waits for data/completion; receives byte count or error when the call returns |
| Synchronous non-blocking | Calls read; if no data yet, receives a not-ready status and retries later |
| Asynchronous non-blocking | Registers a read request; receives a handle/future; runtime/OS notifies upon completion |
| Async then blocking wait | Registers a read request; calls wait/get and blocks the current thread until the result is available |

Note: an asynchronous file API may be implemented using native I/O, completion ports, a thread pool, or another mechanism. The name "async" describes the contract seen by the caller; it does not necessarily reveal the underlying implementation.

## 9. Blocking Is a Property of a Call, Not the Entire Application

Suppose a server has 20 worker threads. One worker calls the database in a blocking manner and waits 100 ms. During that interval:

- The waiting worker does not process other requests.
- The remaining 19 workers can still run.
- An event loop or other dispatcher thread can still receive events.
- If all workers are blocked at once, the queue can grow and the server runs out of workers to accept work.

Therefore, when evaluating blocking, ask **which thread is blocked, for how long, and how many execution units remain available**.

## 10. Async Does Not Mean Running in Parallel

A single event loop can manage thousands of pending I/O operations. Their callbacks execute sequentially on the same thread as events complete. This is asynchronous concurrency, but it does not mean CPU callbacks run in parallel.

Conversely, two threads can call synchronous APIs on two cores and execute at the same time. That is parallelism even though each individual call remains synchronous.

| Concept | Question Answered |
| --- | --- |
| **Synchronous / asynchronous** | How the caller coordinates with completion time |
| **Blocking / non-blocking** | Whether the current call must wait in place |
| **Concurrency** | How multiple tasks can make progress together |
| **Parallelism** | Whether multiple pieces of work actually execute at the same time |

Do not infer parallelism from the presence of callbacks, futures, the async keyword, or many existing tasks.

## 11. Event Loop and Asynchronous Execution

An **event loop** is a loop that receives events, determines which work is ready, and executes the corresponding callback or resumes the corresponding task.

Conceptual model:

    while event_loop_is_running:
        events = wait_for_events()
        for event in events:
            dispatch_callback_or_resume_task(event)

The event loop can wait for the OS to report that sockets, timers, or I/O are ready. When an event arrives, it runs the callback or resumes the waiting task.

### An Event Loop Can Be Blocked

If a callback performs long CPU computation or calls a blocking API, the event loop cannot handle other events on the same thread during that time. A single blocking operation can slow down many connections or timers.

Mitigation approaches:

- Offload blocking/CPU-bound work to a worker pool.
- Break work into small batches and yield appropriately.
- Use truly async APIs for I/O if the runtime supports them.
- Limit how long callbacks run on the event loop.

## 12. Callback, Future, Promise, and Task

These are ways to represent unfinished work and notify results:

| Mechanism | Role |
| --- | --- |
| **Callback** | A function invoked when an operation completes or an event occurs |
| **Future** | An object representing a result that may become available in the future; the caller can register a continuation or wait |
| **Promise** | The component with the authority to complete a future with a result or error |
| **Task** | A unit of work that can be scheduled and tracked by a scheduler/runtime |
| **Completion event/queue** | Notification that one or more operations have completed |

Some systems combine promise and future; others distinguish the authority to complete from the authority to observe the result.

### Completion Can Happen Early

An operation exposed via an async API can still complete immediately—for example, when data is already in cache or the result is precomputed. The caller must follow the API contract and not assume the callback always runs after the initiation function returns or always runs on a different thread.

## 13. Await: Waiting for a Task Without Necessarily Blocking a Thread

An expression like `await` typically indicates that the current task needs the result before continuing. However, this wait does not necessarily hold an OS thread in a blocking state.

In a typical async runtime:

1. The task runs up to the await point.
2. If the result is not yet ready, the runtime saves the continuation state.
3. The task yields control to the scheduler/event loop.
4. The thread can run other tasks.
5. When the operation completes, the runtime places the continuation back into the queue.
6. The task resumes from the point after await.

This is **task/coroutine suspension**, which differs from a thread being blocked at a synchronous wait call.

### However, Await Does Not Always Guarantee Non-Blocking

If an underlying API performs blocking work on the running thread itself, or the runtime uses a synchronous bridge, the thread can still be blocked. Verify whether the awaited API truly yields to the scheduler or merely wraps a blocking call.

## 14. Asynchronous I/O and Readiness/Completion

There are two common I/O models:

- **Readiness-based:** the system notifies that a socket/resource is likely able to perform an operation without blocking; the application then performs non-blocking read/write.
- **Completion-based:** the application submits an I/O request; the system notifies when the operation has completed and provides the result.

| Model | What Does the Notification Mean? | What Does the Caller Do Next? |
| --- | --- | --- |
| **Readiness** | The resource may be ready for an operation | Perform non-blocking read/write; may need to retry if only partial data is ready |
| **Completion** | The I/O request has completed or failed | Read the result/byte count/error from the completion notification |

The two models are not identical. A readiness notification does not necessarily mean the entire request is complete; a completion notification usually corresponds to a specific request that has finished.

## 15. Asynchronous APIs Can Use a Thread Pool Underneath

An async API is not necessarily built on native OS asynchronous I/O. A runtime can:

1. Receive an async request from the caller.
2. Enqueue a blocking job into a worker pool.
3. Have a worker execute the blocking call.
4. When the worker finishes, emit a completion to resume the task/callback.

The caller still observes an async API and is not blocked while waiting, but a worker thread is held for that blocking operation.

This can be a useful compatibility solution for legacy libraries, but if there are too many blocking operations, the worker pool can run out of threads and force other tasks to wait.

## 16. CPU-Bound and I/O-Bound: Choosing the Right Execution Model

| Workload | Characteristics | Typically Suitable Organization |
| --- | --- | --- |
| **I/O-bound** | Most time spent waiting on network, disk, database, or devices | Async I/O, event loop, non-blocking I/O, or bounded worker pool |
| **CPU-bound** | Most time spent using CPU for computation | Worker pool, task partitioning, and multi-core parallelism if divisible |
| **Mixed workload** | Both waiting on I/O and performing computation | Async for I/O, offloading CPU-bound parts to appropriate workers |

Async generally helps manage many pending I/O operations efficiently; it does not make CPU calculations finish faster by itself. If CPU callbacks run too long on an event loop, async can make the entire loop unresponsive.

## 17. Costs of Blocking and Non-Blocking

### Blocking

Advantages:

- Simple control flow, easy to read sequentially.
- Errors and results are typically handled right at the call site.
- Suitable for bounded workers and blocking work with predictable duration.

Trade-offs:

- The thread is held while waiting.
- Too many waiting operations may require many threads.
- Can hold locks or resources during the wait if not designed carefully.
- A blocking call on an event loop can slow down every task on the loop.

### Non-Blocking/Asynchronous

Advantages:

- The calling thread can do other work while the operation is not yet ready.
- Can manage many I/O activities with fewer threads.
- Separates initiation from completion, supporting pipelines and event coordination.

Trade-offs:

- Requires managing state and completion paths.
- Errors may appear at a different time than initiation.
- Cancellation, timeouts, and data lifetimes are more complex.
- May require queues, callbacks, continuations, and a scheduler.
- Without bounds, the number of pending operations can grow excessively.

## 18. Errors and Exceptions in Asynchronous Operations

With a synchronous call, errors are typically returned or thrown directly in the call. With an async operation, successful initiation does not mean the work will ultimately succeed.

An async operation can:

- Initiate successfully and later complete with a result.
- Initiate successfully but fail afterward.
- Hit a timeout or cancellation.
- Fail to initiate immediately due to lack of resources.
- Complete before the caller registers a callback, depending on the API.

Therefore, errors must be handled at the **completion/result reception point**, not only by checking the initiation result.

Example:

    operation = start_operation_async()
    try:
        result = await_completion(operation)
        process(result)
    catch error:
        handle_operation_failure(error)

Pseudocode illustrates where completion errors are handled. Exact syntax and exception propagation depend on the runtime.

## 19. Cancellation and Timeout

An asynchronous operation can outlive the caller's need. For example, a user closes a screen, a request is aborted, or a processing deadline expires.

### Cancellation

Cancellation is typically a request for an operation to stop or avoid continuing work that is no longer needed. It can:

- Stop before starting.
- Stop at a cancellation check point.
- Abort I/O if the API/OS supports it.
- Prevent the continuation from continuing to update state.
- Be unable to immediately stop a native or external operation that does not support cancellation.

Do not assume cancelling a task means all external side effects have been rolled back. For example, a payment request may have already been processed by the server even if the client cancels waiting for the result.

### Timeout

A timeout limits how long to wait or how long work is allowed to continue. Upon timeout, the system must determine:

- Only stop waiting, or actually request cancellation of the work?
- Can the result arrive late?
- Should completions arriving after timeout be ignored?
- Is it safe to retry?

For operations with external side effects, idempotency or a transaction ID is required to avoid duplicate execution on retry.

## 20. Data Lifetime in Async Operations

Because an async operation can complete after the initiating function has returned, data used by the operation must remain valid for as long as needed.

Example:

    function send_async():
        buffer = create_temporary_buffer()
        start_network_send_async(buffer)
        destroy(buffer)

If the API only borrows the buffer until sending completes, destroying the buffer right after initiation can cause use-after-free or data corruption before sending finishes.

Check the API contract:

- Does the API copy the data before returning?
- Must the caller keep the buffer alive until completion?
- Is ownership transferred to the runtime?
- Upon cancellation, who frees the buffer?
- Which objects can the callback hold references to?

The lifetimes of requests, buffers, callbacks, and tasks must be coordinated explicitly.

## 21. Ordering: Initiating First Does Not Guarantee Completing First

Two async operations initiated in order A then B do not necessarily complete in that order:

    start_async(A)
    start_async(B)

If B has data available in cache while A must wait on the network, B can complete before A. If results must be applied in order, the program must establish dependencies or serialize processing.

Coordination approaches:

- Wait for A to complete before initiating B.
- Initiate both but collect results in request order.
- Attach a sequence number/version and reject stale results.
- Use a sequential queue for updates requiring order.
- Use transactions or optimistic concurrency control if persistent state is shared.

Do not rely on function call order to infer completion order.

## 22. Backpressure and Bounding Pending Operations

Async allows initiating many operations without blocking the calling thread, which can cause pending work to grow faster than completion capacity.

For example, a producer sends 10,000 network requests per second while the target service can only process 2,000 requests per second. Queues and request-representing objects accumulate, increasing memory footprint and latency.

Mitigations:

- Bound the number of in-flight operations.
- Use bounded queues.
- Apply backpressure so producers wait or slow down.
- Limit concurrency per target service or connection pool.
- Configure bounded timeouts and retry policies.
- Reject early or return an overloaded status when capacity is exhausted.

Non-blocking does not mean resources are infinite. The number of active tasks, buffers, sockets, connections, and callbacks must all be controlled.

## 23. Structured Concurrency and Child Task Management

When a job spawns multiple child tasks, it must be clear who is responsible for awaiting, cancelling, and handling their errors.

**Structured concurrency** organizes task lifetimes by parent-child scope:

- A parent task spawns child tasks within a scope.
- The scope defines when the parent task is considered complete.
- Child task errors are propagated according to explicit rules.
- When the scope ends or is cancelled, child tasks are awaited or requested to stop according to contract.

This model prevents "orphan" tasks from continuing to run after a request or component has finished. Not every runtime provides built-in structured concurrency; it may need to be built using task groups, cancellation tokens, or supervisors.

## 24. Common Design Mistakes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Calling blocking APIs on an event loop | Other tasks on the loop are delayed | Switch to async APIs or a worker pool |
| Continuous non-blocking polling | Busy waiting, high CPU usage | Use event notification, backoff, or controlled waiting |
| Unbounded async initiation | Queues and in-flight operations grow unbounded | Bounded queues, concurrency limits, backpressure |
| Not handling completion errors | Errors occurring after initiation are missed | Handle exceptions/results at await or in completion handlers |
| Cancelling a task without managing side effects | External results may still be committed | Design cancellation contracts, idempotency, and compensation |
| Freeing buffers too early | Use-after-free or invalid data | Keep buffers until completion or use copy/ownership transfer APIs |
| Assuming completion follows initiation order | Out-of-order state updates | Dependencies, sequence/version numbers, or serialization |
| Wrapping blocking calls with async without pool bounds | Worker pool exhaustion | Bound concurrency and monitor pool saturation |
| Failing to deregister callbacks/listeners | Retention and callbacks firing after component shutdown | Unsubscribe and manage lifecycle |

## 25. Choosing a Model for Each Kind of Work

| Scenario | Typically Suitable Choice | Reason |
| --- | --- | --- |
| Small script reading a local file | Synchronous blocking | Simple, minimal concurrent waiting |
| Server maintaining many network connections | Async I/O or non-blocking I/O with an event loop | Manages many pending operations without a dedicated thread per connection |
| Legacy library offering only blocking APIs | Bounded worker pool | Isolates wait time from the event loop |
| Long CPU computation | Worker pool / parallel tasks | Uses multiple cores if work is divisible |
| Checking socket state by readiness | Non-blocking I/O with event notification | Avoids blocking threads when sockets are not ready |
| Calling an async operation from synchronous code | Wait on future/task only at an appropriate boundary | Easy integration, though the calling thread will block |
| Multi-step I/O pipeline | Async orchestration with explicit dependencies | Overlaps wait times and coordinates results |

There is no single best choice for every system. Consider concurrency count, wait duration, CPU load, worker limits, downstream resources, and lifecycle complexity.

## 26. Measurement and Diagnostics

To evaluate an execution model, monitor:

| Metric | What to Know |
| --- | --- |
| **In-flight operations** | How many operations are waiting or running? |
| **Completion latency** | How long does it take from initiation to completion? |
| **Thread blocked time** | How long are threads blocked, and on which APIs? |
| **Event-loop lag** | How late is the event loop compared to when events needed handling? |
| **Worker pool queue depth** | How many jobs are waiting for a worker? |
| **Worker utilization** | Are workers busy, idle, or blocked? |
| **Timeout/cancellation rate** | How many operations expire or get cancelled? |
| **Queue depth/age** | How large is the backlog, and how long has the oldest job waited? |
| **CPU utilization** | Is time spent on computation, polling, or GC? |
| **Memory footprint** | How much memory do tasks, buffers, and callbacks retain? |

### Common Symptom Patterns

- High event-loop lag while loop CPU is high: CPU-bound callbacks or blocking APIs may be running on the loop.
- Growing worker pool queue with all workers busy: capacity is lower than work creation rate.
- High thread blocked time: check I/O, locks, and synchronous waits.
- Rising in-flight count with flat completion rate: apply backpressure or investigate downstream.
- High CPU with many non-blocking retries: possible busy waiting or overly aggressive polling.

Correlate runtime metrics with database, network, and external service latencies; do not attribute every slowdown to the async framework.

## 27. Applied Example: Data-Aggregation API

An API needs to fetch a user profile, order history, and delivery status from three services:

1. Receive request.
2. Send three I/O requests.
3. Wait for all three results.
4. Combine data and return response.

### Sequential Synchronous Approach

    profile = read_profile(user_id)
    orders = read_orders(user_id)
    delivery = read_delivery_status(user_id)
    return combine(profile, orders, delivery)

If the three operations are independent and each takes 100 ms, total wait time can approach 300 ms (excluding overhead).

### Concurrent Async Initiation Approach

    profile_task = read_profile_async(user_id)
    orders_task = read_orders_async(user_id)
    delivery_task = read_delivery_status_async(user_id)

    profile = await profile_task
    orders = await orders_task
    delivery = await delivery_task

    return combine(profile, orders, delivery)

If the three operations truly overlap and downstream has capacity, ideal wait time can be close to the slowest operation rather than the sum of all three. This is I/O concurrency; the three CPU segments do not necessarily run in parallel.

### Issues That Still Need Handling

- If one request fails, does the API return an error or partial data?
- If the client cancels the request, are cancellation requests sent to the three child operations?
- If one service is slow, are timeouts applied individually or collectively?
- Is there a limit on concurrent in-flight aggregation requests?
- Do results from the services need to reflect the same data version?

## 28. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "Synchronous is always blocking." | Synchronous non-blocking APIs exist and immediately return a not-ready status. |
| "Asynchronous is always non-blocking at every point." | Callers can call wait/get/join and block a thread waiting on an async operation. |
| "Non-blocking means the operation has completed." | The call can return a not-ready status or partial data. |
| "Async means running on another thread." | A runtime can resume tasks on the same event loop or use a thread pool; the API contract defines coordination. |
| "Async automatically makes CPU-bound work faster." | Async mainly helps manage waiting; CPU-bound work needs partitioning and parallelism if beneficial. |
| "If one thread is blocked, the whole process stops." | Other threads in the process can still continue. |
| "Await always blocks the thread." | Await can typically suspend a task and yield the thread to the scheduler, depending on the API/runtime. |
| "Every async API uses native I/O." | Some runtimes wrap blocking operations inside a worker pool. |
| "Initiating A before B means A completes first." | Completion order can differ from initiation order. |
| "Cancellation guarantees side effects are undone." | External operations may already have completed; contracts, idempotency, or compensation are needed. |
| "Continuous non-blocking polling is efficient." | It can cause busy waiting and consume CPU. |
| "You can spawn unlimited tasks because threads aren't blocked." | Tasks, queues, buffers, and connections still use finite resources. |

## 29. Self-Check

**Question 1.** What does synchronous describe about the relationship between a call and its result?

**Question 2.** What does blocking describe about the calling thread or execution flow?

**Question 3.** A non-blocking read returns WOULD_BLOCK. Does that mean the read completed with 0 bytes?

**Question 4.** An operation is submitted asynchronously, and then the caller calls wait. Can the work still be asynchronous while the caller thread is blocking?

**Question 5.** A single event loop manages many async sockets. Can you conclude that CPU callbacks run in parallel?

**Question 6.** Why can an async wrapper using a worker pool around blocking I/O still exhaust workers?

**Question 7.** Why must buffers passed to async I/O remain valid until completion in some APIs?

**Question 8.** Does initiating two async operations in order A then B guarantee A completes before B?

**Question 9.** When can non-blocking polling turn into busy waiting?

**Question 10.** An API aggregates three independent services using async. What conditions allow it to reduce wait time compared to sequential calls?

### Answer Hints

1. The caller receives the result/completion status through the direct relationship of the call before proceeding past the point where the result is used.
2. The call does not return control to the caller until the wait condition is satisfied.
3. **No.** WOULD_BLOCK usually means reading cannot proceed right now without waiting; the caller must wait for readiness or retry according to the API.
4. **Yes.** The operation was initiated asynchronously, but the wait call blocks the current thread until the work completes.
5. **No.** A single event loop typically executes CPU callbacks sequentially; multiple I/O operations may be pending concurrently.
6. Each blocking operation occupies a worker while waiting; if operations exceed pool capacity, new work must queue.
7. Because the operation may continue reading/writing the buffer after the initiating function returns; freeing or modifying the buffer too early can cause invalid memory access or send corrupted data.
8. **No.** B can complete before A if conditions and processing times differ.
9. When the program loops checking status continuously without waiting for an event, backing off, or yielding the CPU.
10. The operations must be independent, truly overlap I/O wait time, downstream services must have sufficient capacity, and result aggregation must not introduce a major bottleneck.

## 30. Summary

When analyzing a runtime API or operation, ask:

1. **How is the result returned?** Directly in the call or via future/callback/completion?
2. **Does the current call wait in place?** Is the thread blocked, or is a task suspended and yielding?
3. **What happens if it is not ready yet?** Returns WOULD_BLOCK, waits for an event, or registers a completion?
4. **Where does the work execute?** On the current thread, event loop, worker pool, or OS I/O mechanism?
5. **Who manages lifetime and errors?** How are buffers, cancellation, timeouts, callbacks, and late results handled?
6. **Are there resource limits?** Do in-flight operations, queues, workers, and connections have backpressure?

Synchronous/asynchronous describes how the caller coordinates with completion time; blocking/non-blocking describes whether the current call must wait in place. These two axes are independent: synchronous can be non-blocking, and an async operation can be awaited with a blocking call. Async helps organize many pending tasks, but it does not create parallelism on its own, does not speed up CPU-bound work, and does not eliminate the need to manage errors, cancellation, data lifetimes, and resource limits.

For **runtimes of programs and software in general**, distinguishing these four concepts properly helps choose the right APIs, avoid blocking event loops, manage I/O efficiently, control worker pools, and design systems with stable latency and resource usage.
