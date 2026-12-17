# Blocking, Non-Blocking, and Asynchronous Completion I/O

When a program reads data from a file, receives network traffic, or writes to a device, the I/O operation can take time because the data is not yet ready or the device has not finished its work. The crucial question is **where the calling thread waits and how it is notified of the result**. With blocking I/O, the call may hold the thread until the completion condition is satisfied. With non-blocking I/O, the call returns early if it cannot make progress right now. With asynchronous completion I/O, the program submits a request and receives a notification or result when the operation completes.

This lesson belongs to the **Input/Output** chapter of **RUNTIME_FUNDAMENTALS — Understanding Runtime Independent of Programming Language**. Within this module, runtime refers to the mechanisms supporting **programs and software in general** during execution, independent of any single programming language. This lesson explains I/O models at the operating system and runtime levels: blocking, non-blocking, readiness notification, asynchronous completion, buffer ownership, and coordination with workers/event loops. Specific APIs and semantics vary across operating systems, devices, I/O types, and libraries.

After this lesson, you will be able to:

- Distinguish blocking, non-blocking, synchronous, and asynchronous I/O.
- Understand why blocking/non-blocking and synchronous/asynchronous are two distinct axes.
- Differentiate readiness notifications from completion notifications.
- Handle partial reads/writes, not-ready states, and transient errors.
- Explain the roles of kernel buffers, user buffers, page cache, and buffer ownership.
- Understand how event loops, worker pools, and runtimes coordinate I/O operations.
- Recognize timeouts, cancellation, backpressure, and resource limits.
- Read I/O latency, queue depth, throughput, and error metrics for diagnostics.

## 1. What Is I/O and Why Might It Wait?

**Input/Output (I/O)** is the exchange of data between a program and a source or destination outside pure CPU computation. Examples:

- Reading or writing files on storage devices.
- Sending or receiving data over a network.
- Reading input from keyboards, cameras, sensors, or specialized devices.
- Communicating with pipes, sockets, terminals, or another process.
- Sending requests to drivers or hardware devices.

The CPU can perform computations in very short times, whereas storage devices, networks, or peripherals typically have much higher latencies. While waiting, the program must decide whether to leave the current thread waiting or move on to other work.

### 1.1. A Read Operation

Suppose a program needs to read 4 KiB from a socket:

1. The program requests a read.
2. The kernel checks the socket's receive buffer.
3. If data is present, the kernel can copy part or all of it into the program's buffer.
4. If no data is present and the operation is blocking, the thread may have to wait.
5. If the operation is non-blocking, the call can return a not-ready status.
6. If using an async completion model, the request can be submitted and the result reported later.

This is a conceptual model. The actual path depends on device type, driver, caches, protocol, and API.

### 1.2. Waiting for I/O Is Not the Same as Waiting for CPU

A thread waiting for network data generally does not need to keep occupying the CPU. The kernel can transition it to a waiting state and let another thread run. By contrast, a runnable thread that has not been assigned a CPU is waiting on the scheduler.

Distinguish two situations:

- **I/O wait:** work waiting on a device, data, or external event.
- **CPU/run-queue wait:** work ready to run but waiting for a CPU core.

These two types of waiting require different diagnostics and optimizations.

## 2. Two Independent Axes: Blocking and Synchronous/Asynchronous

A common mistake is treating "non-blocking" and "asynchronous" as the same concept. They describe two different dimensions.

- **Blocking/non-blocking** describes the behavior of the call at invocation time: whether the caller is held waiting when the operation cannot proceed immediately.
- **Synchronous/asynchronous** describes how the program receives the result: whether the result is returned directly by the call or delivered/notified later.

### 2.1. Comparison Table

| Model | Call Behavior | How Result Is Received |
|---|---|---|
| **Blocking synchronous I/O** | Call waits per contract until a result or return condition is met | Result/status is returned directly from the call |
| **Non-blocking synchronous I/O** | Call returns quickly if unable to proceed; may return partial result or would-block status | Caller inspects result immediately and retries/waits for readiness itself |
| **Asynchronous I/O** | Caller submits request and proceeds with other work | Result is provided later via completion, callback, future, or queue |

Some asynchronous APIs use worker threads internally to execute blocking operations. Thus, an "async API" does not prove the kernel executed the I/O fully asynchronously.

### 2.2. Examples of the Three Approaches

~~~text
Blocking synchronous:
    result = read(socket, buffer)
    // Calling thread may wait inside read.
    process(result)

Non-blocking synchronous:
    result = read_nonblocking(socket, buffer)
    if result says "would block":
        wait_for_readiness_or_try_later()
    else:
        process(result)

Asynchronous completion:
    operation = submit_read(socket, buffer)
    do_other_work()
    completion = wait_or_receive_completion(operation)
    process(completion)
~~~

This is illustrative pseudocode. Status names, return values, and buffer rules depend on the API.

### 2.3. Why Separate the Two Axes?

A non-blocking call can return immediately and still be synchronous: the caller receives the byte count read or a not-ready status directly from the call. Conversely, a library with an async API may push the request to a thread pool; a worker executes a blocking call in the background and returns the result to the caller via a completion.

When evaluating an API, ask separately:

1. Does the call hold the calling thread when data is not ready?
2. Is the result returned directly or via a later notification?
3. Is the actual operation performed by the kernel, device, or a worker thread?
4. Who owns the buffer while the operation is in progress?

## 3. Blocking I/O

With **blocking I/O**, the call can place the thread into a waiting state when required conditions are not yet met. The thread wakes when data or I/O conditions are satisfied, the operation fails, or a timeout expires per the API contract.

### 3.1. Socket Read Example

~~~text
bytes_read = blocking_read(socket, buffer, capacity)

if bytes_read > 0:
    process(buffer, bytes_read)
else if bytes_read == 0:
    handle_end_of_stream()
else:
    handle_io_error()
~~~

The call may pause while the receive buffer has no data. However, "blocking" does not necessarily mean waiting until all `capacity` bytes arrive; many APIs return as soon as a valid chunk of data is available, depending on semantics.

### 3.2. Advantages

- Linear, easy-to-read control flow.
- Caller receives the result directly in the call.
- No need to manually manage readiness queues for simple operations.
- Well-suited for programs with few threads, dedicated background work, or low-frequency operations.

### 3.3. Limitations

- The thread is held while waiting and cannot perform other work.
- Many concurrent connections may require many threads if each uses blocking calls.
- Thread pools can become exhausted if all workers wait on I/O.
- Long or infinite timeouts can delay shutdown.
- A blocking operation inside an event loop can stall other callbacks on that loop.

### 3.4. Blocking Is Not Always Bad

If concurrency is low, code simplicity matters, and threads can wait independently, blocking I/O is a sensible choice. Problems arise when the number of waiting operations exceeds manageable thread counts, or when blocked threads belong to a shared pool needed for other work.

## 4. Non-Blocking I/O

With **non-blocking I/O**, the call does not hold the thread waiting until I/O conditions become ready. If reading/writing cannot proceed right now, the API usually returns immediately with a special status or the number of bytes processed so far.

### 4.1. The Would-Block Status

Example of a non-blocking socket without data yet:

~~~text
result = read_nonblocking(socket, buffer)

if result == WOULD_BLOCK:
    // No data available to read immediately.
    register_interest_in_readability(socket)
else if result > 0:
    process_received_bytes(buffer, result)
else if result == 0:
    handle_end_of_stream()
else:
    handle_io_error()
~~~

`WOULD_BLOCK` is a conceptual status name; real APIs may use specific error codes or return pairs. What matters is that the caller distinguishes "cannot proceed immediately" from a genuine I/O error.

### 4.2. Non-Blocking Calls Can Return Partial Results

A read may retrieve fewer bytes than requested. A write may send only part of the buffer. This is not necessarily an error.

Applications must:

- Save the processed byte offset.
- Continue reading/writing when conditions allow.
- Avoid dropping remaining data.
- Handle end-of-stream and genuine errors separately.

### 4.3. Busy Polling

A simple yet usually inefficient approach is repeatedly calling non-blocking read in a tight loop until data arrives:

~~~text
while true:
    result = read_nonblocking(socket, buffer)
    if result == WOULD_BLOCK:
        continue
    process(result)
    break
~~~

This can burn CPU cycles even when no new data arrives. In normal systems, combine non-blocking calls with readiness notifications, timers, or a proper waiting mechanism instead of spinning continuously.

### 4.4. Non-Blocking Does Not Guarantee the Entire Call Path Never Waits

An API labeled non-blocking may avoid waiting on I/O data per its contract, yet the program can still encounter internal synchronization overhead, locks, memory allocations, or CPU work. Understand the exact scope over which the API guarantees non-blocking behavior.

## 5. Readiness Notification: Signaling That You Can Try I/O

In the **readiness-based** model, the operating system or I/O subsystem notifies the program that a handle/socket can perform an operation without blocking under current conditions.

Examples:

- A socket has data to read.
- A socket has capacity to accept more write data.
- A handle has a state change.

A readiness notification does not mean the application's entire request is finished. It only indicates that attempting the corresponding operation is appropriate.

### 5.1. Readiness Lifecycle

~~~mermaid
flowchart TD
    A["Register interest in readable socket"] --> B["Event loop waits for notification"]
    B --> C["Kernel reports socket is readable"]
    C --> D["Runtime invokes non-blocking read"]
    D --> E{"Outcome"}
    E -- "Data available" --> F["Process read bytes"]
    E -- "Would block" --> B
    E -- "EOF/error" --> G["Handle close or error"]
    F --> H{"More data to read?"}
    H -- "Yes" --> D
    H -- "No" --> B
~~~

### 5.2. Readiness Can Become Stale

Between receiving a notification and invoking read, state can change. Another thread may have already read the data, or only partial data may exist. Hence, a non-blocking operation following a notification can still return `WOULD_BLOCK`.

This is why readiness notifications usually must be paired with non-blocking operations and safe retry handling.

### 5.3. Level-Triggered and Edge-Triggered

Some readiness APIs can operate in two common modes:

- **Level-triggered:** notifications continue firing as long as the readiness condition remains true.
- **Edge-triggered:** notifications focus on state transitions from not-ready to ready.

With edge-triggered mode, applications typically must read/write until they can make no further progress (e.g., receiving `WOULD_BLOCK`) before waiting for a new notification, per the API contract. Stopping too early can leave data in the buffer with no new edge to wake the application.

Not all operating systems or APIs use the same names or semantics. Always read the documentation for the specific readiness mechanism.

## 6. Asynchronous Completion I/O

With **asynchronous completion I/O**, a program submits an I/O request and receives a request identifier or status. When the operation finishes, the system delivers a completion notification or result via a mechanism such as a completion queue, callback, future/promise, or event.

### 6.1. Lifecycle of a Request

~~~mermaid
flowchart TD
    A["Application prepares buffer and request"] --> B["Submit I/O operation"]
    B --> C["Caller continues other work"]
    B --> D["Kernel / worker / device performs I/O"]
    D --> E["Operation completes or fails"]
    E --> F["Completion notification"]
    F --> G["Runtime retrieves result"]
    G --> H["Process data and release buffer"]
~~~

The key point is that the caller does not wait for the result during the submit call. However, the operation still consumes resources in the kernel, device, or worker layer.

### 6.2. Completion vs. Readiness

| Readiness | Completion |
|---|---|
| "You can try reading/writing" | "The read/write request has finished" |
| Application proceeds to invoke non-blocking operation | Application processes the result of the submitted operation |
| Attempt may yield partial results | Completion usually carries byte count/status of the submitted request |
| Typically requires managing interest and retries | Requires managing request ID, buffer, and completion lifecycle |

### 6.3. Async APIs Can Be Implemented Using Workers

A library may expose an asynchronous API by:

1. Accepting the request from the caller.
2. Enqueuing the request.
3. Having a worker OS thread perform blocking I/O.
4. Posting the completion back to the event loop once the worker finishes.

From the caller's perspective, the API is async because the result arrives later. Underneath, however, a worker thread still blocks. This is why both the API contract and underlying execution mechanism matter.

## 7. Comparison of I/O Models

| Criterion | Blocking Sync | Non-Blocking Sync | Async Completion |
|---|---|---|---|
| Does caller wait inside the call? | Possibly yes | Does not wait for unready data per contract | Usually does not wait for I/O result |
| When does result arrive? | Directly when call returns | Directly on each attempt | Later via completion |
| Partial results | Possible | Usually must be handled explicitly | Possible per request/API |
| Coordination pattern | Thread waits | Readiness + retry | Submit + completion |
| Thread count under high concurrency | Can scale with operations/threads | Can use few threads with an event loop | Can use few workers or kernel completions |
| Complexity | Usually lower | Must manage readiness state | Must manage request lifecycle and buffers |
| Primary risks | Holding threads while waiting | Busy polling, wrong retries, readiness races | Buffer lifetime, completion/cancel races, queue overload |

No single model is automatically faster for every workload. Real cost depends on concurrency, wait durations, kernel support, and data complexity.

## 8. Partial Reads and Partial Writes

An I/O operation may process fewer bytes than requested. This is common with sockets, pipes, and certain devices; file semantics often differ, yet return counts should still be checked.

### 8.1. Partial Read

If a program requests 8 KiB but receives only 2 KiB, it must decide to:

- Process the available 2 KiB as part of the stream.
- Continue reading the remainder when data arrives.
- Stop if EOF is reached.
- Report an error if the operation fails.

Never assume one read always fills the buffer.

### 8.2. Partial Write

If a program wants to send 8 KiB but the API reports 3 KiB written, the remaining 5 KiB still need to be sent. The application must retain the offset and resume when the handle becomes writable.

~~~text
offset = 0

while offset < data_length:
    result = write_nonblocking(handle, data + offset, data_length - offset)

    if result > 0:
        offset = offset + result
    else if result == WOULD_BLOCK:
        wait_until_writable(handle)
    else:
        handle_write_error()
        break
~~~

This is pseudocode. Real APIs may return different statuses, and with stream sockets, message boundaries are not preserved like a message-oriented transport.

### 8.3. Streams and Message Boundaries

With stream I/O, data is treated as a continuous byte stream. A single read can receive part of a message or pieces sent across multiple writes. Applications need a framing protocol, such as length prefixes or delimiters.

With message-oriented I/O, each receive can preserve message boundaries per transport/API semantics, but oversized messages, truncation, and errors still must be handled.

## 9. Buffer Ownership and Lifetime

With synchronous I/O, the caller can typically use the buffer again once the call returns per the API contract. With asynchronous I/O, the kernel or worker may still be using the buffer after `submit` returns.

### 9.1. Ownership Rules

When submitting an async operation, know:

- Until when must the buffer remain alive?
- May the caller read/write the buffer while I/O is in flight?
- Does the runtime copy the data or retain a reference to the original buffer?
- Who is responsible for freeing the buffer after completion?
- What happens if cancellation is requested?

Some APIs require the buffer not to be moved or reused until completion. If the caller frees or overwrites the buffer prematurely, data can be corrupted or invalid memory accessed.

### 9.2. Buffer Pools

A runtime may use a buffer pool to reuse memory regions for I/O. Pools reduce allocation overhead but require:

- Bounding total buffers.
- Returning a buffer to the pool only after the operation stops using it.
- Preventing two operations from writing into the same region concurrently unless supported.
- Handling buffers held for a long time due to slow completions.
- Having a policy when the pool runs out of buffers.

### 9.3. Zero-Copy and Buffer Sharing

Some I/O paths reduce data copies by sharing buffers or transferring ownership across layers. This can improve throughput while complicating ownership and lifetimes. "Zero-copy" also does not necessarily mean no copy occurs anywhere along the entire path.

## 10. Kernel Buffers, User Buffers, and Page Cache

I/O often passes through multiple buffer layers. Distinguish application buffers from buffers managed by the kernel or storage system.

### 10.1. Buffered I/O

With buffered I/O, data may be cached or buffered in the kernel. For instance, reading a file can serve data from the page cache instead of hitting the storage device; writing can update the cache first and flush to the device later per policy.

Benefits:

- Fewer physical device accesses.
- Ability to coalesce or optimize I/O.
- Multiple processes can share cached data.

Trade-offs:

- Data may not be durably persisted immediately when write returns.
- Cache consumes RAM and can affect memory measurements.
- Flush/sync semantics must be understood when durability is required.

### 10.2. Direct I/O

Some platforms/APIs support I/O paths with less reliance on the page cache or requiring special buffer/offset alignment. Direct I/O can help specific workloads but is not automatically faster than buffered I/O.

It can increase complexity around alignment, I/O sizes, cache management, and coherence across read/write paths. Measure on the real device and workload.

### 10.3. Write Completion Does Not Mean Data Is Durable

A write can complete at the API level once data is copied into kernel buffers or the page cache. That does not necessarily mean data has been physically written to the storage device.

If the application needs durability guarantees, use flush/sync mechanisms appropriate for the OS, filesystem, device, and storage contract. Even then, understand the scope of guarantees, device caches, and hardware configuration.

## 11. How Runtimes, Event Loops, and Worker Pools Coordinate I/O

A runtime may organize I/O using one or a combination of:

- An event loop receiving readiness notifications and invoking non-blocking operations.
- An event loop receiving completion notifications from async operations.
- A worker pool executing blocking I/O and returning results to the runtime.
- A dedicated set of OS threads waiting on I/O sources.

### 11.1. Readiness with an Event Loop

~~~mermaid
flowchart TD
    A["Socket / handle"] --> B["Kernel readiness notification"]
    B --> C["Event loop"]
    C --> D["Non-blocking read/write"]
    D --> E["Handle partial result or would-block"]
    E --> C
~~~

### 11.2. Completion with an Event Loop

~~~mermaid
flowchart TD
    A["Runtime submits request"] --> B["I/O subsystem / worker"]
    B --> C["Operation completes"]
    C --> D["Completion queue"]
    D --> E["Event loop dispatch"]
    E --> F["Callback / continuation processes result"]
~~~

### 11.3. Blocking I/O in a Worker Pool

~~~mermaid
flowchart TD
    A["Task needing blocking I/O"] --> B["Worker queue"]
    B --> C["Worker thread"]
    C --> D["Blocking I/O call"]
    D --> E["Result / error"]
    E --> F["Return continuation to runtime"]
~~~

If all workers wait on slow I/O, the pool can suffer starvation. Therefore, runtimes must limit concurrency, separate pools by workload type, or use more suitable I/O APIs.

## 12. I/O Timeouts and Cancellation

An I/O operation can hang indefinitely if a peer stops responding or a device fails to complete. Timeouts and cancellation bound lifetimes, though exact semantics depend on the API.

### 12.1. Timeouts

Timeouts can be applied at multiple layers:

- Connection timeout.
- Read or write timeout.
- End-to-end request deadline.
- Timeout waiting for completion.
- Grace period when closing resources.

A wait timeout does not necessarily cancel an in-flight I/O operation. Verify whether the API cancels automatically, only stops waiting, or returns a timeout status while the operation keeps running.

### 12.2. Cancellation

When cancelling an async operation, the runtime/API may:

- Cancel cleanly if the operation has not started.
- Mark cancellation requested and wait for kernel/worker confirmation.
- Be unable to cancel an operation that progressed too far; only discard the result.
- Return a completion indicating the operation finished before cancellation took effect.

Thus, requesting cancellation does not mean the device immediately stopped.

### 12.3. Races Between Completion and Cancellation

Completion can arrive concurrently with a cancellation request. Applications must ensure:

- A terminal outcome is applied only once.
- Buffers are not freed while the operation might still use them.
- If completion wins, the result is either handled or intentionally discarded per policy.
- If cancellation wins, resources and request state are cleaned up properly.

Never assume a fixed winner order; follow the API contract.

## 13. Backpressure and Bounding Concurrent I/O

If a program submits I/O faster than devices or external services can complete it, the number of pending operations can grow unboundedly.

### 13.1. Consequences of Too Many In-Flight I/Os

- Buffers and request metadata consume memory.
- Completion queues grow.
- File descriptors/sockets/handles can run out.
- Downstream dependencies become overloaded.
- Latency and timeouts increase.
- Retries amplify load further.

### 13.2. Limiting Operation Counts

Applications can use semaphores, bounded queues, or admission control to limit:

- Concurrent reads/writes.
- Pending requests to a dependency.
- Total buffer bytes held in flight.
- Open files/sockets.
- Operations per tenant or connection.

### 13.3. Byte-Based Backpressure

Limiting message count alone may be insufficient when message sizes vary widely. For example, 100 messages of 1 KiB differ greatly from 100 messages of 10 MiB. An I/O queue may need limits on both item count and total queued bytes.

## 14. Common Errors and Statuses

When working with I/O, distinguish these statuses:

| Status | General Meaning | Handling |
|---|---|---|
| **Would block / not ready** | Cannot proceed right now | Wait for readiness or retry using an appropriate mechanism |
| **Partial result** | Processed part of the data | Update offset and continue |
| **EOF / end-of-stream** | Source has no more data per handle semantics | End read stream or handle connection closing |
| **Timeout** | Configured wait duration expired | Cancel, retry, or report timeout per policy |
| **Cancelled** | Operation ended following accepted cancellation | Clean up and do not process as normal success |
| **Transient error** | Temporary, potentially recoverable error | Retry with limits/backoff if allowed by contract |
| **Permanent error** | Cannot recover by ordinary retries | Report error, close, or reconfigure resource |

Different APIs use different return values or error codes for each state. Never rely solely on generic error names while ignoring API documentation.

## 15. Measuring and Diagnosing I/O Performance

Slow I/O can stem from devices, networks, queues, worker pools, locks, or slow application result processing. Measure each stage rather than looking only at total request time.

### 15.1. Metrics to Observe

| Metric | Question |
|---|---|
| **I/O latency** | How long does an operation take from submit to completion? |
| **Queue delay** | How long does an operation wait before being processed? |
| **Throughput** | How many bytes or operations complete per second? |
| **Queue depth** | How many operations are pending? |
| **Outstanding bytes** | What is the total buffer volume currently held? |
| **Partial I/O rate** | How often do reads/writes process only part of the request? |
| **Would-block rate** | How often can non-blocking operations not proceed immediately? |
| **Completion lag** | How late are completions processed after becoming available? |
| **Worker blocked count** | How many workers are blocked waiting on I/O? |
| **Timeout/cancellation count** | How many operations fail to finish within their deadline? |
| **Device/network utilization** | Is the I/O source saturated? |

### 15.2. Distinguishing Bottlenecks

| Symptom | Possibility | What to Check |
|---|---|---|
| Low CPU, high I/O latency | Slow device or downstream dependency | Device latency, network RTT, server-side metrics |
| Low CPU, full worker pool | Workers blocked waiting on I/O | Worker states, pool queue, blocking duration |
| High CPU, delayed completion processing | Heavy completion callbacks or busy loop | Callback duration, event-loop lag |
| Queue depth rising continuously | Submit rate exceeds completion rate | Admission control, throughput, and dependency capacity |
| Many would-blocks | Data not ready yet or overly frequent retries | Readiness notifications, polling interval |
| Low throughput, high latency | Queueing, locks, buffer copies, or device saturation | Trace each phase and profile |
| Timeouts rising after retries | Retry amplification | Backoff, retry budget, dependency health |

### 15.3. Measuring Stages Separately

For an async operation, record:

1. Time the application creates the request.
2. Time it is submitted.
3. Time the system starts or can process the operation, if observable.
4. Time the completion is produced.
5. Time the runtime dispatches the completion.
6. Time the application finishes processing the result.

These timestamps distinguish queue waiting, device execution time, and delays before the runtime handles the completion.

## 16. Example: Reading a Large File

Suppose a program needs to process a 1 GiB file. It may choose to read block by block.

### 16.1. Blocking Read

The program calls `read` for each block. If data is not ready, the calling thread may wait. This is simple if there are few files and dedicated threads.

### 16.2. Non-Blocking / Readiness

If the handle type and API support appropriate readiness, the program registers interest in readability and calls non-blocking read. It must handle partial results and not-ready states.

Not every file type on every operating system supports non-blocking readiness like sockets do. Check the semantics of the specific handle type.

### 16.3. Async Completion or Worker Pool

The program submits block reads and continues other work. When completions arrive, it processes the data. If the runtime implements this via a worker pool, workers may run blocking reads in the background.

### 16.4. Decisions Needed

- How many blocks are allowed to be outstanding?
- Are buffers allocated from a pool or per operation?
- Must block processing order be preserved?
- On cancellation, which operations can be cancelled?
- If one block fails, do other blocks continue?
- When are buffers returned to the pool?
- Does data need flush/sync to ensure durability?

## 17. Choosing an I/O Model by Scenario

| Scenario | Potentially Suitable Model | Key Considerations |
|---|---|---|
| CLI tool, low I/O concurrency | Blocking synchronous | Simple; set timeouts where needed |
| Server watching many sockets | Non-blocking + readiness event loop or async completion | Handle partial I/O, fairness, and queues |
| Library offering only blocking APIs | Bounded worker pool | Avoid exhausting all workers |
| I/O submitting many ops and collecting results later | Async completion | Manage buffer lifetime and completions |
| Large file, sequential access | Buffered I/O or block-based async | Measure page cache, throughput, and memory footprint |
| Durability required | Write paired with flush/sync per contract | Write completion does not mean data is durable |
| Variable-load workload | Bounded queues and backpressure | Cap outstanding operations/bytes |

Do not choose a model based solely on the labels "async" or "non-blocking." Measure latency, throughput, memory footprint, worker count, and API semantics on the actual deployment platform.

## 18. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| "Non-blocking and async are the same thing." | Non-blocking describes call behavior; async describes receiving results later. |
| "Async means the kernel always performs I/O without threads." | A runtime may use worker threads executing blocking I/O in the background. |
| "Readiness means the operation is finished." | Readiness means you can try the operation; completion means the request finished. |
| "One read always gets the exact byte count requested." | Read can return partial results or EOF per semantics. |
| "One write always sends the whole buffer." | Write can transfer only part; caller must track offset. |
| "Would-block is a fatal error." | It is normally a temporary state for non-blocking operations. |
| "After readiness, read is guaranteed to succeed." | State may change before the call; would-block still must be handled. |
| "Write returning means data is durable on the device." | Data may only be in kernel buffers/page cache; durability requires proper flush/sync. |
| "Waiting completion timeout always cancels the I/O." | Timeout may only stop waiting; the operation might keep running. |
| "Buffers can be reused right after async submit." | Buffers may still be used by kernel/workers until completion or cancel confirmation. |
| "More outstanding operations always means faster." | Too many operations can overload queues, buffers, handles, and dependencies. |
| "All file types support non-blocking readiness like sockets." | Support and semantics depend on handle type, OS, and API. |

## 19. Takeaways and Application

When selecting or diagnosing an I/O model, ask:

1. **Does the call block the thread?** If data is not ready, does the caller wait or get an immediate status?
2. **How is the result delivered?** Directly, via readiness plus retry, or via later completion?
3. **Can partial I/O happen?** How does the application manage offsets, EOF, and would-block?
4. **Who owns the buffer?** Until when must the buffer live and when may it be reused?
5. **Where does the operation execute?** Kernel/device, event loop, or worker pool?
6. **What are the load limits?** Are there timeouts, cancellation, queue bounds, and limits on outstanding bytes?
7. **Are timings measured properly?** Queue delay, I/O duration, completion lag, or result processing time?

**Blocking I/O** holds the calling thread according to the operation contract. **Non-blocking I/O** returns when it cannot proceed immediately so the caller can coordinate readiness and retry. **Asynchronous completion I/O** decouples request submission from result retrieval. These three styles can be combined within the same runtime; what matters is understanding call behavior, notification mechanisms, buffer ownership, and where the I/O actually executes.

In **RUNTIME_FUNDAMENTALS**, I/O is the boundary where programs exchange data with the operating system, devices, and external services. Choosing the right model enables efficient worker utilization, avoids blocking event loops, bounds pending operations, and ensures data follows a safe lifecycle—independent of programming language.
