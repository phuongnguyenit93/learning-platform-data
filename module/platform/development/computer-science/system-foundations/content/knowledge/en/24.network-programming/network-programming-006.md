# I/O Completion Notifications, Event Loops, and Avoiding Blocking the Event Loop

## 1. Why Does Network Programming Need an Event Loop?

A network server can serve thousands of connections concurrently. Each connection may be waiting for incoming data, waiting to send data, waiting for a timeout, or waiting for another service to respond. Spawning a separate thread for every operation and letting it sleep while waiting on I/O can consume substantial memory and scheduling overhead.

An **event loop** is a dispatching model in which a single execution thread receives notifications from the operating system, timers, and asynchronous tasks, and then invokes the corresponding handlers. When one connection is not yet ready, the event loop can move on to process another connection rather than blocking on a single read or write call.

An effective event loop requires two conditions:

- I/O waits must be expressed in a way that does not block the dispatching thread.
- Each callback or piece of code running on the event loop must finish quickly, yielding the opportunity to other events.

There are two common forms of I/O notification:

- **Readiness notification:** the operating system notifies that an operation such as reading or writing can proceed without blocking for long. The application must still execute the I/O call itself.
- **Completion notification:** the application has submitted an asynchronous I/O request; the operating system notifies when that operation has finished, along with the byte count or error status.

These two mechanisms form the foundation of the Reactor and Proactor patterns. Understanding the difference helps you pick the right API, handle partial data, avoid blocking the event loop, and control memory pressure.

In **Computer Science System Foundations**, this topic connects sockets, the operating system, interrupt/event notification, thread scheduling, buffers, synchronization, and network server performance.

## 2. Synchronous I/O vs. Asynchronous I/O

With blocking synchronous I/O, a read call can hold the current thread until data arrives, EOF is reached, or an error occurs.

~~~text
Application thread              Operating system
     |                                 |
     |---- recv(socket) -------------->|
     |                                 | waiting for data
     |          blocked                |
     |                                 | data arrives
     |<--- data / error ---------------|
     | resume                          |
~~~

If a single thread serves many connections, a single blocked recv call can force all other connections to wait.

With nonblocking I/O, the call returns immediately if it cannot complete yet. The application can receive a status like EAGAIN or EWOULDBLOCK to know it must wait for the next event. The event loop proceeds to other work.

With completion-based asynchronous I/O, the application submits a read or write request and receives notification after the operating system completes the operation. The dispatching thread does not wait at the request submission point.

| Model | When Calling the Operation | How You Know to Continue |
|---|---|---|
| Blocking I/O | May block the thread until completion or further conditions | The call returns |
| Nonblocking I/O | Returns immediately if not ready | Poll or receive a readiness event and retry |
| Asynchronous completion I/O | Submits request and continues other work | Receives completion event containing the result |

Do not use the term "async" as if every asynchronous API worked identically. Some APIs only report readiness; others actually accept I/O requests and report completion. A library may expose the same high-level interface while using different implementations depending on the operating system.

## 3. Readiness Notification vs. Completion Notification

This is the most important distinction in this lesson.

### 3.1. Readiness: The Operation Can Proceed

A socket reported readable means a suitable read call can return immediately with data, EOF, or a state that needs handling. It does not mean the application has received an entire complete message.

A socket reported writable means some amount of data can likely be written without blocking at the time of inspection. That does not guarantee the entire application buffer will be sent in one call.

For example, a TCP connection may have only 200 bytes arrived so far. A readiness event reports the socket is readable; recv may return just 200 bytes even if the application protocol is waiting for a 1 KiB message.

### 3.2. Completion: The Operation Has a Result

In the completion model, the application submits a request to read into a buffer. Upon completion, the operating system reports:

- Which request completed.
- How many bytes were read or written.
- Success status or error code.
- Application context attached to the request.

The application processes that result rather than issuing a new call merely because the socket became ready.

Completion can report success with fewer bytes than requested. "Completed" means the specific request ended per API rules; not necessarily that all protocol data has been processed.

### 3.3. Comparison Table

| Property | Readiness notification | Completion notification |
|---|---|---|
| What does the notification say? | I/O can be performed without blocking | An I/O request has finished |
| Who performs the read/write? | The application after receiving the event | The OS/runtime executes the submitted request |
| Result data | Application calls recv/send to fetch it | Completion typically carries byte count and status |
| Design pattern | Reactor | Proactor |
| Representative APIs | select, poll, epoll, kqueue | Windows IOCP; Linux io_uring with submission/completion queues |

Some APIs and runtimes combine or abstract both models. Check the actual semantics of the API rather than relying solely on "async" in function names.

## 4. Reactor and Proactor

### 4.1. Reactor

Reactor waits for I/O objects to become ready. When an event arrives, the event loop invokes a handler; the handler performs nonblocking I/O and processes the received data.

~~~mermaid
flowchart TD
    APP["Application registers socket and interest"]
    OS["Operating system event multiplexer"]
    READY["Readiness event"]
    HANDLER["Handler runs on event loop"]
    IO["Application calls nonblocking recv / send"]
    APP --> OS --> READY --> HANDLER --> IO
    IO -->|"Need to wait further"| OS
~~~

For example: a server registers a socket with epoll to be notified when it can read. When epoll reports readable, the handler calls recv until no more ready data remains or the processing budget for that turn is reached.

### 4.2. Proactor

Proactor accepts submitted I/O requests and notifies when they complete. The handler processes the completion result.

~~~mermaid
flowchart TD
    APP["Application creates I/O request"]
    OS["Operating system executes I/O"]
    COMPLETE["Completion event: bytes / status"]
    HANDLER["Completion handler"]
    NEXT["Process data and submit next request"]
    APP --> OS --> COMPLETE --> HANDLER --> NEXT
    NEXT -->|"More I/O"| OS
~~~

For example: a Windows application submits WSARecv with OVERLAPPED; once the operation finishes, a completion packet is posted to an I/O Completion Port (IOCP). A worker dequeues the packet and processes byte count, error, and request context.

### 4.3. When Does Each Model Fit?

Reactor is widespread with nonblocking sockets on Unix-like systems. Proactor fits APIs offering explicit I/O completion. A cross-platform runtime may use readiness on one OS and completion on another while presenting the same abstraction to applications.

The key is that application code must obey the runtime's contract: know when to call recv/send, when buffers can be reused, and when an operation is considered finished.

## 5. Common I/O Notification APIs

| API | OS / Platform | Dominant Model | Characteristics |
|---|---|---|---|
| select | Many Unix-like systems and Windows | Readiness | Legacy API; descriptor sets are often bounded or incur scanning cost |
| poll | Many Unix-like systems | Readiness | Avoids fd_set bitmap; still may scan the list |
| epoll | Linux | Readiness | Monitors large descriptor sets; supports level-triggered and edge-triggered |
| kqueue | BSD, macOS, and related systems | Readiness / event notification | Event filters for sockets, files, and several other event sources |
| IOCP | Windows | Completion | Receives completion packets from overlapped operations |
| io_uring | Linux | Submission and completion | Application submits SQEs, receives CQEs; supports many I/O types |

select and poll are commonly used to wait for readiness across a set of descriptors. epoll and kqueue offer more efficient event tracking for high-connection workloads, depending on how they are used.

IOCP is Windows's completion mechanism. Applications submit overlapped I/O and dequeue completion packets when operations finish. IOCP can also coordinate worker threads.

io_uring on Linux provides a submission queue (SQ) for issuing requests and a completion queue (CQ) for receiving results. Actual capabilities and degree of asynchrony depend on operation type, kernel, drivers, and configuration. Not every operation is guaranteed to execute on a completely nonblocking path in every environment.

## 6. How Does an Event Loop Work?

A simple event loop typically performs the following tasks:

1. Check callbacks or tasks that are already ready.
2. Process expired timers.
3. Wait for OS readiness or completion notifications.
4. Translate events into callbacks/tasks to run.
5. Run handlers briefly.
6. Repeat.

~~~mermaid
flowchart TD
    START["Start loop"]
    READYQ["Dequeue ready callbacks/tasks"]
    TIMER["Process expired timers"]
    WAIT["Wait for OS events or completions"]
    DISPATCH["Dispatch events to handlers"]
    RUN["Run callbacks/tasks"]
    CHECK{"Event loop still active?"}
    START --> READYQ --> TIMER --> WAIT --> DISPATCH --> RUN --> CHECK
    CHECK -->|"Yes"| READYQ
    CHECK -->|"No"| STOP["Stop"]
~~~

Exact ordering, event batching, and timer execution timing depend on the runtime. For example, an event loop may run some ready callbacks before polling the kernel, or cap callbacks per tick to prevent one event source from monopolizing time.

### 6.1. One Event Loop Thread Serving Many Connections

Suppose a server has three connections:

- Connection A is waiting for the client to send data.
- Connection B has arrived data ready to read.
- Connection C has a buffer ready to send.

The event loop can receive notifications for B and C, process them, and go back to waiting. A consumes no CPU while no data has arrived.

This is why event loops suit I/O-bound workloads with many concurrent connections where each connection needs little CPU per step.

### 6.2. An Event Loop Does Not Mean Only One Thread System-Wide

A given event loop typically runs callbacks sequentially on its owning thread. However, an application can run multiple event loops across multiple threads or processes. Each loop owns its own set of tasks and state; communication between loops requires appropriate thread-safe or message-passing mechanisms.

## 7. Nonblocking Sockets and Handling Partial I/O

TCP is a byte-stream protocol. It does not preserve application message boundaries. A single recv can return fewer bytes than requested; a single send can transmit only part of a buffer.

With nonblocking sockets:

- recv may return available data, EOF, or EAGAIN/EWOULDBLOCK.
- send may write partial data or return EAGAIN/EWOULDBLOCK if the send buffer is full.
- recv returning 0 usually indicates the peer closed its sending direction cleanly (EOF).
- EINTR usually requires retrying the operation per API rules.
- Real connection errors must be handled as a distinct state.

The application must retain unsent bytes in an output buffer. Only register writable events when data is actually waiting to be sent; if writable is always monitored, the socket is usually ready to write and the event loop may spin needlessly.

### 7.1. Read Handling Pattern

Pseudocode for a readiness handler:

~~~text
on_readable(socket):
    while processing budget remains:
        result = recv(socket, buffer)

        if result has data:
            append bytes to input buffer
            parse complete messages
            continue if more data may be ready

        if result == 0:
            handle EOF and close read direction

        if error is EAGAIN or EWOULDBLOCK:
            finish read turn, wait for next readiness

        if error is EINTR:
            retry per OS rules

        if other error:
            close connection or handle error
~~~

Never assume one readable event corresponds to one complete request. The protocol parser must buffer incomplete data and determine message boundaries using a length prefix, delimiter, or specified framing.

### 7.2. Write Handling Pattern

~~~text
on_writable(socket):
    while output buffer has data and budget remains:
        n = send(socket, unsent portion)

        if n > 0:
            drop first n bytes from output buffer

        if error is EAGAIN or EWOULDBLOCK:
            keep remainder and wait for next writable event

        if error is EINTR:
            retry per OS rules

        if other error:
            handle connection error

    if output buffer is empty:
        unregister writable interest
~~~

If send returns 300 bytes when the buffer holds 1,000 bytes, the remaining 700 bytes must be preserved. Clearing the entire buffer after a single send will lose data.

## 8. Level-Triggered and Edge-Triggered

Some readiness APIs such as epoll support two notification modes.

### 8.1. Level-Triggered (LT)

In level-triggered mode, an event continues to be reported while the readiness condition remains true. If a socket still has unread data, the next wait can still receive a readable event.

LT is easier to use because a handler can read part of the data and return to the event loop. However, if the application keeps receiving events without draining data, it can waste dispatch cycles.

### 8.2. Edge-Triggered (ET)

In edge-triggered mode, an event is typically reported when state transitions from not-ready to ready. If a handler reads only part of the data and stops, remaining data may not generate another edge; the application risks waiting forever even though data sits in the socket.

Therefore, with EPOLLET, sockets usually must be nonblocking and handlers must read or write until encountering EAGAIN/EWOULDBLOCK, or apply a budget strategy and reschedule continuation explicitly.

~~~mermaid
flowchart TD
    A["Socket transitions to readable"]
    B["Kernel emits event"]
    C["Handler reads data"]
    D{"Reached EAGAIN?"}
    E["Register to wait for next edge"]
    F["Continue reading"]
    A --> B --> C --> D
    D -->|"No"| F --> C
    D -->|"Yes"| E
~~~

If a handler's runtime must be bounded to ensure fairness, you cannot simply stop mid-way and assume ET will notify again. You must record state and enqueue remaining work as runnable, or use an appropriate rearm/one-shot mechanism.

### 8.3. EPOLLONESHOT and Rearming

EPOLLONESHOT causes a descriptor to notify once and then become temporarily disabled until the application rearms it via epoll_ctl. This helps distribute processing across worker threads or prevent multiple handlers from processing the same descriptor simultaneously. Once its work is done, the application must rearm properly.

LT, ET, and one-shot are dispatch policies; they do not change the nature of TCP streams or guarantee complete messages.

## 9. Avoiding Blocking the Event Loop Thread

An event loop usually executes only one callback at a time on its thread. If a callback runs long or invokes a blocking API, all other tasks on that loop can be delayed.

Operations to avoid on the event-loop thread:

- Calling blocking sockets or synchronously waiting for a network response.
- Reading/writing files that may take significant time.
- Calling synchronous DNS resolvers.
- Waiting on synchronous database drivers.
- Using sleep to wait for timers.
- Performing compression, encryption, image processing, or heavy CPU computation inside a callback.
- Waiting on mutexes that may be held for long durations.
- Logging synchronously to a slow or congested destination.

Instead:

- Use nonblocking or async APIs for sockets.
- Use event-loop timers instead of sleep.
- Use async DNS/database clients when available.
- Offload blocking I/O to a thread pool.
- Move heavy CPU-bound work to a process pool or worker processes when appropriate.
- Break long work into short steps that yield back to the loop.

### 9.1. Why Does One Blocking Call Slow Down Every Connection?

~~~mermaid
sequenceDiagram
    participant L as Event loop
    participant A as Client A
    participant B as Client B
    participant C as Client C
    A->>L: Callback A starts
    L->>L: Calls blocking function for 2 seconds
    B->>L: Client B data ready
    C->>L: Client C timer due
    Note over L,C: B and C must wait for callback A to finish
    L->>B: Process B data late
    L->>C: Run C timer late
~~~

Even if one callback blocks briefly, latency across all connections on that loop increases. If callbacks block frequently, throughput and tail latency degrade noticeably.

## 10. Python asyncio Example

Python asyncio provides an event loop and asynchronous socket/stream APIs. The echo server below receives data and sends it back to the client:

~~~python
import asyncio

async def handle_client(reader, writer):
    peer = writer.get_extra_info("peername")
    print("connected:", peer)

    try:
        while True:
            data = await reader.read(4096)

            if not data:
                break

            writer.write(data)
            await writer.drain()
    finally:
        writer.close()
        try:
            await writer.wait_closed()
        except ConnectionError:
            pass

async def main():
    server = await asyncio.start_server(
        handle_client,
        host="127.0.0.1",
        port=8888,
    )

    addresses = ", ".join(
        str(sock.getsockname()) for sock in server.sockets
    )
    print("listening on", addresses)

    async with server:
        await server.serve_forever()

asyncio.run(main())
~~~

Key points to understand:

- start_server registers the server socket with the event loop.
- Each client is handled by its own coroutine.
- await reader.read(4096) suspends the current coroutine when no data is available; the event loop can run other coroutines.
- writer.write appends data to the send buffer; await writer.drain creates a wait point when the buffer needs to flush under flow control.
- reader.read returns a chunk of the byte stream, without guaranteeing a full application message.
- When the client closes the connection, read returns empty bytes and the loop exits.

The async/await keywords do not automatically spawn a new thread per coroutine. Coroutines yield control at await points when the awaited object is not yet finished. Calling a blocking function directly inside a coroutine still blocks the event loop.

## 11. Moving Blocking I/O Off the Event Loop

If a required library only offers a synchronous API, the call can be offloaded to a thread pool. In Python:

~~~python
import asyncio

def blocking_lookup(key):
    # Example: synchronous library that may block when calling a service.
    return slow_legacy_client.lookup(key)

async def handle_request(key):
    result = await asyncio.to_thread(blocking_lookup, key)
    return result
~~~

asyncio.to_thread runs the synchronous function in another thread and returns the result to the coroutine. The event loop can keep serving other tasks while the thread executes.

For heavy CPU-bound work, a thread pool may not improve parallelism in CPython if the task holds the GIL. Consider a process pool, native extensions that release the GIL, or a separate worker service. The choice depends on language, runtime, and workload type.

Thread pools also have limits. Submitting too much blocking work can cause queues to grow unboundedly or exhaust workers. Concurrency limits, timeouts, and rejection/backpressure policies are needed.

## 12. DNS, File I/O, and Databases

Sockets are the obvious example of asynchronous I/O, but not all I/O operations behave the same way.

### 12.1. DNS

A synchronous name resolution function can wait on resolvers, networks, caches, or timeouts. Calling it directly on the event-loop thread can stall the loop. Use the runtime's async resolver or move synchronous lookups to a thread pool.

### 12.2. File I/O

On many Unix-like systems, readiness APIs do not apply to regular files the same way as sockets; regular files often report always ready even when actual operations may block on storage or page faults. O_NONBLOCK does not turn every regular file read into true asynchronous I/O.

For potentially slow file I/O, use a thread pool or a platform-appropriate async API. On Linux, io_uring supports many file operations, though actual effectiveness depends on kernel, filesystem, drivers, and request type.

### 12.3. Databases and External Services

A synchronous database client can block while waiting on the network or server. Use an async driver if available, or run the synchronous client inside a worker pool. Set timeouts and bound connection pools; async does not make the database itself execute faster.

## 13. Backpressure and Queue Limits

A server can read data faster than it can process it, or generate output faster than it can send it. If it keeps receiving data and appending to unbounded queues, memory can grow until the process is terminated by the operating system.

**Backpressure** is the mechanism of slowing down or pausing the sender when the receiver cannot keep up.

Techniques include:

- Using bounded queues.
- Pausing socket reads when the input queue exceeds a high watermark.
- Resuming reads when the queue drops below a low watermark.
- Limiting request sizes and output buffers.
- Using await drain or runtime flow-control mechanisms.
- Rejecting or closing connections that send beyond limits.
- Limiting in-flight requests per client.

TCP provides byte-level flow control between two endpoints, yet that alone does not cap application-layer queues. An application can still drain bytes into RAM and build up oversized internal queues.

### 13.1. High and Low Watermarks

~~~mermaid
flowchart TD
    A["Input queue grows"]
    B{"Queue exceeds high watermark?"}
    C["Pause reading from socket"]
    D["Worker processes and queue drains"]
    E{"Queue below low watermark?"}
    F["Resume reading from socket"]
    A --> B
    B -->|"Yes"| C --> D --> E
    B -->|"No"| A
    E -->|"Yes"| F --> A
    E -->|"No"| D
~~~

Using two distinct thresholds avoids toggling reads on and off rapidly when the queue hovers near one value. Thresholds must match available memory, message sizes, and actual processing rates.

## 14. Fairness and Preventing One Connection from Monopolizing the Loop

If one socket always has data, its handler can keep reading and monopolize the event loop. Other ready connections are forced to wait.

Ways to improve fairness:

- Cap the number of bytes or messages processed per turn.
- Split CPU work into small increments.
- Re-enqueue remaining work onto the event loop's runnable queue.
- Use round-robin or bounded priority scheduling.
- Avoid callbacks that loop without yielding.
- Monitor timer lag and dispatch latency.

With edge-triggered readiness, be especially careful: stopping before EAGAIN requires manually rescheduling continuation or rearming by design. Simply returning and waiting for a new edge can stall progress.

Fairness must also balance against throughput. Too small a cap increases dispatches and state transitions; too large a cap raises tail latency for other connections.

## 15. Timeouts and Cancellation

A network request can wait forever if the peer never responds. Event loops should use timers and timeouts to bound wait durations.

Distinguish:

- **Timeout:** the application decides not to wait any longer for a result.
- **Cancellation:** a request to abort a task or I/O operation.
- **Late completion:** an operation may complete at nearly the same instant as a cancellation request.

Canceling a coroutine does not always mean the kernel operation or remote service stopped immediately. With completion APIs, a completion packet may still arrive after the application requests cancellation. The application must keep context and buffers alive long enough, handle the final outcome exactly once, and free resources safely.

An operation timing out also does not prove the server never executed the request. For instance, a client sends a payment command and times out waiting for the response; the server may have completed it while the response was delayed. Business protocols need request IDs or idempotency keys to handle retries safely.

## 16. Buffer Lifetimes and I/O Request State

With completion APIs, buffers and request-descriptor structures must remain valid until the final completion or cancellation status is received per the API contract.

For example, on Windows IOCP, an overlapped operation is typically paired with an OVERLAPPED struct and buffer. That memory must not be freed or reused for another request before knowing the old operation has ended.

A simple state machine for a request:

~~~mermaid
stateDiagram-v2
    [*] --> Prepared
    Prepared --> Submitted: submit I/O
    Submitted --> Completed: receive completion
    Submitted --> Cancelling: request cancel
    Cancelling --> Completed: receive final result
    Completed --> Processed: process result and release
    Processed --> [*]
~~~

In practice, there may be error states, timeouts, cancel races, and partial completions. Designs should ensure every request has clear buffer ownership, explicit state transitions, and never processes a completion twice.

## 17. Windows IOCP: A Completion-Based Example

I/O Completion Port (IOCP) lets multiple worker threads wait for completion packets from a shared queue.

Conceptual workflow:

1. Create an IOCP using CreateIoCompletionPort.
2. Associate a socket or suitable handle with the completion port.
3. Prepare an OVERLAPPED structure and buffer for the I/O request.
4. Call an overlapped API such as WSARecv or WSASend.
5. Whether the operation completes immediately or remains pending, handle it per the API contract and configured completion notification mode.
6. A worker calls GetQueuedCompletionStatus to dequeue a completion packet.
7. Using the completion key and OVERLAPPED pointer, locate the application context, inspect byte count/status, and continue.

~~~mermaid
flowchart TD
    APP["Application submits WSARecv / WSASend"]
    KERNEL["Kernel executes overlapped operation"]
    PORT["I/O Completion Port"]
    WORKER["Worker dequeues packet via GetQueuedCompletionStatus"]
    HANDLER["Process bytes, status, and context"]
    NEXT["Submit next request or close connection"]
    APP --> KERNEL --> PORT --> WORKER --> HANDLER --> NEXT
    NEXT -->|"New I/O"| KERNEL
~~~

IOCP coordinates large numbers of connections without dedicating a waiting thread per socket. Worker count, per-completion processing time, and connection-context distribution still require careful design.

Some APIs can return synchronous completion directly at the call site. Completion notification configuration determines when and how packets enter the IOCP. Applications must handle both synchronous and pending completions according to API rules to avoid double-processing results.

## 18. Linux epoll and io_uring: Two Approaches

### 18.1. epoll

epoll is a readiness notification API on Linux. The application registers descriptors with interests such as EPOLLIN or EPOLLOUT, then waits for events with epoll_wait.

Common pattern:

1. Create an epoll instance.
2. Set sockets nonblocking.
3. Register the socket with EPOLLIN.
4. When an event arrives, read data until EAGAIN or budget exhaustion.
5. If data needs sending, add EPOLLOUT.
6. When the output buffer empties, remove EPOLLOUT to prevent a busy loop.

epoll does not read data into application buffers by itself. It notifies when sockets are ready for the application to call recv/send.

### 18.2. io_uring

io_uring provides a submission queue and a completion queue:

- The application prepares a submission queue entry (SQE) describing the operation.
- The application places the SQE into the submission queue for the kernel to process.
- When the operation finishes, the kernel writes a completion queue entry (CQE).
- The application consumes the CQE, reads the result, and releases the associated context.

~~~mermaid
flowchart LR
    APP["Application"]
    SQ["Submission Queue"]
    K["Kernel / I/O subsystem"]
    CQ["Completion Queue"]
    APP -->|"Submit SQE"| SQ --> K
    K -->|"Result CQE"| CQ --> APP
~~~

io_uring can reduce system call overhead and support many I/O types. However, applications must manage request lifecycles, buffers, cancellation, queue overflow, and differences across kernel versions. Some operations or configurations may execute synchronously or fall back depending on the environment.

Never conclude io_uring is always faster than epoll. Benchmark with your specific workload, kernel, filesystem, drivers, and configuration.

## 19. Error Handling in Asynchronous Models

In blocking programs, errors typically surface immediately at the call site. In asynchronous programs, errors may be reported after the callback or coroutine that initiated the request has already returned.

Clear rules are needed for these situations:

- Connection reset or peer closure.
- Timeout while waiting for data.
- Partial I/O completion.
- Request cancellation and late completions.
- Full queues or exceeded memory limits.
- Protocol parsing errors.
- DNS, TLS, or database errors.
- Server shutdown while client requests are still pending.

Never swallow exceptions in callbacks. Swallowed errors can leave connections stalled with no progress, buffers leaked, or clients hanging indefinitely.

Handlers should have idempotent cleanup: calling cleanup multiple times must neither double-free resources nor leave connection state inconsistent.

## 20. Measuring Latency and Event Loop Health

A server may still accept connections even when its event loop is blocked or overloaded. Monitor these metrics:

| Metric | Meaning |
|---|---|
| Event loop lag | Delay between when a timer was scheduled to fire and when it actually ran |
| Active connections | Number of currently managed connections |
| Pending tasks | Number of coroutines/tasks waiting or runnable |
| Completion queue depth | Number of completions awaiting processing |
| Input/output buffer size | Volume of data currently held in memory |
| Retry/EAGAIN count | How often operations had to retry or wait further |
| Request latency | Time to process requests; inspect high percentiles |
| Worker pool queue | Number of blocking tasks waiting for a worker |
| CPU utilization | CPU consumption of the event loop and workers |

Event loop lag can be measured with a periodic timer: record the expected timestamp and compare it against actual time when the callback runs. Rising lag points to blocking calls, CPU-bound tasks, overloaded queues, or CPU starvation.

Do not measure only average throughput. P95/P99 latency, timed-out requests, queue lengths, and retry counts reveal issues hidden by averages.

## 21. Common Design Mistakes

- **Confusing readiness with completion:** readiness only says I/O can be attempted; the application must still issue the call and handle partial I/O.
- **Assuming one event equals one message:** TCP is a byte stream; framing and buffering are required.
- **Calling blocking APIs on the event-loop thread:** one waiting call can stall every connection on that loop.
- **Discarding unsent data:** send may write fewer bytes than requested.
- **Keeping writable events permanently registered:** sockets are usually writable whenever buffer space exists, causing busy loops.
- **Using edge-triggered without draining to EAGAIN:** leftover data may not trigger a new edge.
- **Unbounded reading inside one callback:** a single connection can monopolize the event loop and harm fairness.
- **Lacking backpressure:** queues and buffers can grow without bound.
- **Freeing buffers before completion:** the kernel or runtime may still be using that memory.
- **Assuming cancel stops remote operations:** the server may have already executed the request before the client timed out.
- **Using an unbounded thread pool:** the queue of blocking tasks can become a new bottleneck.
- **Assuming async speeds up CPU-bound work:** async primarily helps wait on I/O without tying up dispatching threads.

## 22. Workflow for Designing an Event-Driven Server

When building a high-concurrency server, follow this sequence:

1. Determine whether the workload is primarily I/O-bound or CPU-bound.
2. Choose a readiness or completion model suited to the platform and runtime.
3. Use nonblocking sockets if operating on readiness.
4. Design a clear state machine per connection: connecting, open, reading, writing, closing, and closed.
5. Handle partial reads/writes and EOF.
6. Define protocol framing; do not rely on recv call boundaries.
7. Bound callback duration and bytes/messages per turn.
8. Enforce backpressure, bounded queues, and concurrent request limits.
9. Offload blocking I/O or CPU-bound tasks to appropriate workers.
10. Design timeouts, cancellation, and resource cleanup.
11. With completion APIs, keep buffers and operation contexts valid until final status arrives.
12. Measure event loop lag, queue depth, throughput, and tail latency under realistic load.

Every choice must be tested on the target operating system and runtime. Even an API-correct design can run slowly if callbacks are too long, queues are unbounded, or a cache line faces heavy contention.

## 23. Key Takeaways

- Readiness notifications signal an I/O operation can proceed; completion notifications signal a submitted I/O request has a result.
- Reactor handles readiness via handlers performing nonblocking I/O; Proactor handles results of submitted operations.
- select, poll, epoll, and kqueue typically provide readiness; IOCP provides completion; io_uring uses submission/completion queues.
- An event loop multiplexes many connections by running ready callbacks/tasks and waiting on OS events.
- A single blocking callback can delay every task on that event loop.
- TCP is a byte stream; reads/writes can complete partially and require buffering and framing.
- Edge-triggered mode generally requires draining to EAGAIN or explicitly rescheduling remaining work.
- Backpressure, bounded queues, and fairness protect both memory and latency.
- Timeouts and cancellation must handle races with late completions.
- Blocking file, DNS, database, and CPU-bound work must be handled via async APIs or appropriate workers.
- With completion APIs, buffers and operation contexts must stay valid until the operation ends per the API contract.
- Monitor event loop lag, queue depth, and tail latency to catch thread blocking and overload.
