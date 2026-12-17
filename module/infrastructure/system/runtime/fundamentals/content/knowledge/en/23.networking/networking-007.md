# Blocking, Non-Blocking Network I/O, and Scheduler Integration

A network program often has to wait for a socket to have data, wait for a send buffer to have space, wait for a connection to be established, or wait for an I/O operation to complete. With **blocking I/O**, the execution unit invoking the operation may be suspended while waiting. With **non-blocking I/O**, the call returns when progress cannot currently be made; the runtime can register interest in events and resume when the socket is ready. How this is organized affects how many connections can be served, worker utilization, latency, and how the scheduler dispatches work.

Non-blocking I/O does not automatically make a program faster. The runtime still has to manage connection state, buffers, partial reads/writes, timeouts, errors, and processing order. An event loop blocked by another synchronous call can still slow down every connection on that loop; a worker pool that is too small can also be exhausted if workers are held inside blocking calls.

This lesson belongs to the **Networking** chapter of **RUNTIME_FUNDAMENTALS**. Runtime here refers to the runtime of programs and software in general, not tied to any single programming language. These principles apply to sockets, servers, clients, event loops, worker pools, OS tasks, and user-level tasks; exact APIs depend on the platform.

## 1. Why Must Network I/O Coordinate with the Scheduler?

A network request may have to wait for:

- A socket to have readable data.
- A send buffer to accept more bytes.
- A TCP connection to finish establishing.
- DNS to resolve a hostname.
- TLS handshaking or authentication.
- A remote service to respond.

While waiting, the CPU usually has no useful work to do for that specific operation. The runtime can let an OS thread block, suspend a user-level task, register the socket with an OS event-monitoring mechanism, or submit an operation to receive a completion later.

The scheduler needs to know which tasks are runnable, which tasks are waiting on I/O, and which conditions will make those tasks ready again.

## 2. Blocking I/O

With **blocking I/O**, a call such as read/recv/accept/connect or write/send may wait until progress occurs, the operation completes, or an error/timeout happens per configuration.

```text
connection = accept(server_socket)  // may wait for client
data = recv(connection, buffer)     // may wait for data
send(connection, response)          // may wait for send buffer
```

In the traditional OS thread model, the calling thread may be blocked. The OS scheduler does not resume running that thread's code until it is woken up.

### 2.1. Advantages

- Sequential control flow that is easy to read and trace.
- Suitable for small tools, small clients, low-connection workloads, or dedicated workers.
- Easy integration with libraries offering only blocking APIs.
- Can simplify per-request state machine management.

### 2.2. Trade-offs

- Each waiting connection or operation can occupy an OS thread.
- Thread stacks, scheduler bookkeeping, and context switches incur overhead.
- Many idle connections can tie up many threads despite doing no work.
- Worker pools can run out of slots if many workers block simultaneously.
- Holding locks during blocking I/O can stall unrelated work.

Blocking I/O is not inherently the wrong choice. For moderate connection counts or few background tasks, it can be simple and efficient. Problems arise when the number of waiting units exceeds what threads can sustain, or when one blocked thread stalls other work.

## 3. Non-Blocking I/O

With **non-blocking I/O**, an operation does not wait indefinitely when it cannot make progress right now. If the socket has no data, read can return would-block/try-again. If the send buffer has no room, write can return a similar status.

```text
result = recv_nonblocking(socket, buffer)

if result.bytes_read > 0:
    process_received_bytes(buffer, result.bytes_read)
else if result.would_block:
    register_read_interest(socket)
else if result.eof:
    close_or_finish_connection()
else:
    handle_network_error(result.error)
```

The caller should not loop continuously when receiving would-block. It needs to register for readiness or use an appropriate waiting mechanism, then resume when progress becomes possible.

### 3.1. Non-Blocking Does Not Mean Operations Always Succeed Immediately

Outcomes can still be partial read/write, would-block, EOF, connection errors, interrupted operations, or timeout/cancellation statuses. The caller must manage untransferred data and operation state.

### 3.2. Continuous Polling Is Not Event-Driven I/O

Calling non-blocking `recv` repeatedly until data arrives is busy polling. It avoids blocking the thread, yet can consume CPU nearly full time.

Event-driven I/O registers interest with the OS/runtime and waits or performs other work until a notification arrives. This is usually much better suited when many connections are idle most of the time.

## 4. Blocking, Non-Blocking, and Asynchronous

These terms are related but not synonymous:

| Concept | Caller Behavior | How Progress Is Observed |
| --- | --- | --- |
| Blocking I/O | Call may hold the thread until a result/progress occurs | Call returns when status is ready |
| Non-blocking I/O | Call returns immediately if unable to progress now | Caller gets would-block and waits for readiness |
| Asynchronous I/O | Caller submits operation and receives result later | Completion callback, queue, event, or future |
| Event-driven I/O | Runtime receives notifications when conditions change | Handler is placed onto a runnable queue |

Non-blocking sockets are often paired with readiness notifications. Some asynchronous APIs use completion notifications, where the OS executes the submitted operation and reports the result afterward.

A single-threaded event loop can manage many asynchronous operations; callbacks run one after another rather than necessarily in parallel. Asynchronous refers to decoupling submission from completion, concurrency refers to overlapping lifetimes of tasks, and parallelism refers to simultaneous execution across multiple processing units.

## 5. Readiness and Completion: Two Notification Models

### 5.1. Readiness Notification

Readiness reports that an operation on a socket can make progress without blocking at the moment of inspection:

- Socket readable: bytes may be available to read, EOF, or an error state to handle.
- Socket writable: more bytes may be sent, or connection state changed.
- Listening socket readable: a connection may be waiting for accept.

Readiness does not mean an entire message has arrived or an entire payload can be sent in one call.

### 5.2. Completion Notification

Completion reports that a previously submitted operation has finished or produced a result. A completion record can contain byte counts, status, and error codes.

```text
submit_receive(socket, buffer, operation_id)
... runtime does other work ...
completion:
    operation_id
    bytes_received
    status
```

With completion I/O, the caller processes the result of the submitted operation and decides whether to submit the next operation.

### 5.3. Comparison

| Property | Readiness | Completion |
| --- | --- | --- |
| What does notification say? | You can attempt the operation | The operation already has a result |
| Who performs read/write? | Usually the handler after notification | OS/runtime performs the submitted operation |
| What must caller do? | Attempt I/O, handle partial/would-block | Consume completion result and process bytes/errors |
| Mechanism examples | `select`, `poll`, `epoll`, `kqueue` | Completion port/queue or async I/O API |

Do not mix the two models. If the API reports readiness, you still must perform I/O. If the API reports completion, you must consume the completion record properly and respect buffer lifetimes.

## 6. Event Loop and Ready Queue

An **event loop** manages multiple handles and waits for events from the OS. When an event arrives, it identifies the corresponding connection/handler and enqueues work for processing.

```mermaid
flowchart TD
    A["Event loop waits for socket events"] --> B["OS reports readable/writable/error"]
    B --> C["Identify connection and state"]
    C --> D["Enqueue handler/task into ready queue"]
    D --> E["Scheduler picks work"]
    E --> F["Handler performs non-blocking I/O"]
    F --> G{"Can continue making progress?"}
    G -->|Yes| F
    G -->|Would-block| H["Register interest and wait"]
    H --> A
    G -->|Complete/error/EOF| I["Update state and clean up"]
```

An event loop can run on a single thread or be partitioned across multiple loops. Within a single-threaded loop, handlers must yield control quickly so the loop can continue receiving events and dispatching other work.

### 6.1. Long Handlers Block the Event Loop

If a handler performs long CPU computation or calls a blocking API, the event loop cannot process other events meanwhile:

- Other sockets are already readable, yet their handlers do not run.
- Timers and timeouts are handled late.
- Completion queues back up.
- Tail latency rises even though the underlying network already delivered the data.

Work can be split into chunks, yielded back to the loop, or offloaded for CPU/blocking parts to an appropriate executor.

## 7. OS Socket Monitoring Mechanisms

| Mechanism/API | General Model | Notes |
| --- | --- | --- |
| `select` | Read/write/exception sets | Has platform handle limits and set-scanning costs |
| `poll` | Array of handles and event interests | Does not use fixed bitsets like `select` |
| `epoll` | Watches handle sets on Linux | Supports level-triggered and edge-triggered modes |
| `kqueue` | Event notification on BSD/macOS and related systems | Monitors sockets and many other event types |
| IOCP | Completion notification on Windows | Workers dequeue completion packets from a port |
| Other async I/O APIs | Readiness or completion depending on API | Check semantics and buffer/lifetime requirements |

Runtimes typically hide differences behind a shared abstraction, yet abstractions do not eliminate all differences in semantics, handle limits, and cancellation.

### 7.1. Level-Triggered and Edge-Triggered

- **Level-triggered:** as long as the ready condition remains true, the event mechanism can keep reporting it. Handlers can process part of the data and wait for the next event, depending on the API.
- **Edge-triggered:** notifications focus on the transition into the ready state. Handlers typically must drain data until would-block to avoid missing remaining data.

With edge-triggered mode, if a handler reads only one chunk and returns to waiting without draining, it might not receive a new edge even though data remains in the socket.

## 8. How Does the Scheduler Integrate with I/O?

When a task waits on the network:

1. Task initiates an I/O operation or registers interest.
2. Runtime saves the necessary continuation/state.
3. Task transitions to Waiting/Suspended.
4. The worker is freed to run other tasks.
5. When an event/completion arrives, the runtime identifies the associated task.
6. The task is placed back into the runnable queue.
7. The scheduler dispatches the task when a suitable worker/CPU is free.

```mermaid
sequenceDiagram
    participant T as Network task
    participant R as Runtime
    participant OS as OS I/O subsystem
    participant S as Scheduler
    participant W as Worker
    T->>R: Register receive
    R->>OS: Register socket / submit I/O
    R->>S: Suspend task
    S->>W: Run another task
    OS-->>R: Readiness or completion
    R->>S: Enqueue task into runnable queue
    S->>W: Dispatch when worker is free
    W->>T: Resume processing
```

### 8.1. OS Threads and User-Level Tasks

If an OS thread calls blocking `recv`, that thread is blocked. If a user-level task calls an async API and suspends properly, the runtime can preserve task state while freeing the worker to execute other tasks.

Some runtimes provide APIs that look blocking while being implemented underneath with coroutines/fibers and non-blocking I/O. In those cases, a task can suspend without blocking an OS thread. Distinguish task-level semantics from actual thread-level behavior.

### 8.2. Do Not Block the Event Loop Thread

A blocking call inside an event loop can stall the entire loop. If a library only exposes a blocking API, offload it to a dedicated worker pool. That pool must also have bounded size and queues to prevent thread exhaustion or memory growth.

## 9. Thread-per-Connection and Event-Driven Servers

### 9.1. Thread-per-Connection

Each connection or group of connections is assigned to an OS thread. Code can use sequential blocking read/write.

Advantages are a simple model, natural call stacks and state, and easy integration with blocking libraries. Trade-offs are that many idle connections still hold many threads, increasing memory and scheduler overhead; the model scales poorly at very high connection counts.

### 9.2. Event-Driven Server

One or more event loops manage many connections via non-blocking I/O. Only connections with events are processed; idle tasks do not need to hold dedicated OS threads.

Advantages are serving many idle connections with fewer workers. Trade-offs are having to manage state machines and buffers explicitly, avoiding blocking the loop, and handling partial I/O and cancellation carefully.

### 9.3. Hybrid Models

A system can use event loops for network I/O, a worker pool for CPU-bound work, and a separate pool for blocking libraries. Hybrid models are often more practical than forcing all work onto a single executor type.

## 10. Accept, Connect, DNS, and TLS

### 10.1. Non-Blocking Accept

A listening socket can be registered as readable. When connections are waiting, the event loop receives a notification and calls non-blocking `accept` to retrieve new connections. One notification may correspond to multiple pending connections; the handler can accept repeatedly until the API reports would-block, depending on the event model and fairness policy.

If accept fails with a transient error, classify the error and decide on retry/backoff. Do not let a hot repeating error monopolize the event loop.

### 10.2. Non-Blocking Connect

Non-blocking connect can return an in-progress status instead of waiting for the handshake to complete. The runtime registers writable/error interest or appropriate completion, then checks the final connect result using the platform-specified API.

A socket becoming writable after starting connect does not necessarily mean the connection succeeded; querying socket error/status may be required to determine the outcome.

### 10.3. DNS and TLS Can Also Block

A server using non-blocking sockets that calls a synchronous DNS resolver can still block its worker/event loop. TLS handshakes can also require multiple reads/writes and have waiting states.

To avoid blocking, use an asynchronous resolver or dedicated executor for DNS; use a TLS API supporting non-blocking/async; track handshake state and required readiness; and apply deadlines across connect, DNS, and TLS.

## 11. Partial Read/Write and Connection State Machines

Non-blocking I/O commonly transfers data piecemeal. A connection needs to retain state such as socket, read buffer, write queue, read/write offsets, protocol state, deadlines, and closing state.

### 11.1. Read Path

When readable:

1. Read until would-block, EOF, or error, depending on API/event mode.
2. Update the read buffer with actual bytes read.
3. Parse complete frames.
4. Retain any incomplete frame bytes.
5. Pass complete messages to the processing layer.

### 11.2. Write Path

When writable:

1. Take the payload at the head of the write queue.
2. Send starting from the untransferred offset.
3. Advance the offset by actual bytes sent.
4. Once a payload is fully sent, remove it from the queue.
5. If the queue is empty, disable writable interest to avoid receiving continuous events.
6. If would-block, keep the queue and wait for writable again.

**Writable interest:** many sockets can usually accept at least a small amount of data at any time. If the event loop keeps writable interest registered even when no outbound data is queued, it can receive continuous notifications and burn CPU. Only enable writable interest when the write queue has data to send.

## 12. Backpressure and Network Resource Limits

Non-blocking I/O allows many waiting connections, yet each connection still holds socket/kernel buffers, read/write buffers, parser state, request contexts, timers, and queues of unsent payloads.

If a producer generates data faster than the send rate, the write queue grows continuously. If clients send faster than the server processes, read buffers or request queues can grow. This is backpressure.

Measures:

- Bound the number of connections and pending requests.
- Set high-water/low-water marks for read/write buffers.
- Pause reading when downstream processing layers are overloaded.
- Throttle or reject producers when queues are full.
- Use semaphores to limit tasks using downstream dependencies.
- Set idle timeouts and request deadlines.
- Release buffers after data has been consumed or sent.

Backpressure prevents the system from shifting overload from one layer to another.

## 13. Timeouts, Cancellation, and Closing Sockets

A network operation can wait for a long time due to an unresponsive peer or hung connection. Runtimes typically need connect timeouts, read/write idle timeouts, request deadlines, cancellation when clients close connections, and server shutdown deadlines.

Caller timeouts do not automatically cancel OS-level operations. If a task submitted async I/O, cancellation must follow the API, and a final completion may still arrive.

### 13.1. Closing a Socket While Operations Are Running

Closing a socket can cause waiting operations to finish or return errors, though details depend on platform and API. Avoid reusing an operation context before the old completion is consumed, freeing a buffer while the kernel may still access it, or letting both close and completion callbacks clean up the same resource.

### 13.2. Graceful Shutdown

A server can stop accepting new connections, stop accepting new requests per policy, let in-flight requests finish within a grace period, drain write queues, cancel remaining operations when the deadline expires, collect final completions, and clean up handles/buffers.

## 14. Fairness and Preventing One Connection from Starving the Event Loop

One connection might be continuously readable or have a huge data queue. If a handler drains all data in a single turn, it can monopolize the event loop for too long and starve other connections.

Some runtimes enforce budgets:

- Maximum bytes read per turn.
- Maximum messages processed per dispatch.
- Maximum CPU time for a handler.
- After the budget, re-enqueue the task onto the ready queue so other work gets a chance to run.

With edge-triggered APIs, chunking work must be coordinated with re-arming or self-enqueuing the connection onto the runnable queue so available data is not missed. Fairness must not come at the cost of losing readiness state.

## 15. Network Errors and Retries

| Category | Examples | Handling Direction |
| --- | --- | --- |
| Transient/not ready | Would-block, resource temporarily unavailable | Wait for readiness or retry per API |
| Connection | Reset, refused, unreachable | Classify retry, reconnect, or fail |
| Orderly close | EOF/peer half-close | End read side; write side depends on protocol |
| Timeout | Connect/read/write deadline | Cancel or terminate request per policy |
| Protocol | Malformed frame, length exceeds limit | Reject, close, or report protocol error |
| Resource exhaustion | Too many sockets or buffers | Backpressure, load shedding, cleanup |

Retries are not always safe. If a request reached the server and side effects occurred yet the response was lost, resending can duplicate work. Use idempotency keys, sequence numbers, or status queries before retrying operations with side effects.

## 16. Example: Server Handling Many Connections

Suppose a server has tens of thousands of clients that spend most of their time waiting for data. Each request with data needs parsing, authentication, and calling a backend service.

### 16.1. Thread-per-Connection

Each client might hold a thread waiting on `recv`. This is simple, yet thread count and memory scale with connection count. If the backend call is also blocking, the thread remains held while waiting for the backend.

### 16.2. Event Loop and Worker Pool

One or more event loops monitor sockets using non-blocking I/O. When a frame is complete:

1. The event loop parses sufficient data.
2. Offloads CPU-heavy validation or blocking backend calls to an appropriate worker pool.
3. The worker completes and publishes the result.
4. The connection task is re-enqueued into the runnable queue.
5. The event loop sends the response from the write queue, handling partial writes.

```mermaid
flowchart TD
    A["Client sockets"] --> B["Non-blocking event loop"]
    B --> C["Readiness / parse frame"]
    C --> D["CPU worker pool"]
    C --> E["Blocking I/O pool if needed"]
    D --> F["Result / continuation"]
    E --> F
    F --> G["Runnable connection task"]
    G --> B
    B --> H["Non-blocking write queue"]
    H --> A
```

### 16.3. Why Separate Pools?

If CPU-processing workers are held by blocking database calls, other CPU tasks must wait. If the event loop performs CPU-heavy parsing, every connection on the loop can slow down. Separating executors by work type helps control bounds and observe bottlenecks.

## 17. Measurement and Diagnosis

| Metric | Meaning |
| --- | --- |
| Active connections | Number of open connections |
| Pending I/O operations | Number of registered operations not yet terminal |
| Read/write readiness events | Number of readable/writable notifications |
| Bytes read/written | Actual traffic volume |
| Partial I/O count | Number of calls transferring less than requested |
| Would-block count | Number of times the socket could not progress |
| Event-loop lag | Delay when the event loop cannot process events promptly |
| Handler duration | Time a handler occupies the loop/worker |
| Worker queue depth | Number of tasks waiting for workers |
| Worker utilization | Worker utilization level |
| I/O wait duration | Time spent waiting for data or completion |
| Wake-up-to-run latency | Time from event until task actually runs |
| Connection/handshake latency | Connect, DNS, and TLS durations |
| Timeout/reset/error rate | Rates of timeouts, resets, and network errors |
| Read/write buffer bytes | Memory held for inbound/outbound data |

### 17.1. Symptoms and Causes

| Symptom | Possible Cause | Investigation Direction |
| --- | --- | --- |
| Many connections, yet low throughput | Worker pool exhausted or event loop blocked | Event-loop lag, worker queues, blocking calls |
| High CPU when no data is arriving | Busy polling or writable interest always enabled | Would-block loops and event registration |
| Data arrived, yet processing is delayed | Long ready queue or another handler monopolizing loop | Wake-up-to-run latency, handler duration |
| One client slows down other clients | Handler drains too much or holds locks long | Per-handler budget, fairness, and lock contention |
| Memory grows with connections | Unbounded buffers/queues or missing cleanup | Per-connection memory, write backlog, pending operations |
| Request times out despite ready socket | Scheduler delay, worker starvation, or slow backend | Event-loop lag, worker utilization, downstream latency |
| Connect reports writable, yet fails | Missing final connect outcome check | Socket error/status per API |
| Server hangs on shutdown | I/O/tasks not cancelled or completions not drained | Pending operations and shutdown state |

### 17.2. Investigation Workflow

1. Determine whether the API uses blocking, non-blocking readiness, or completion I/O.
2. Identify which operations run on the event loop thread and which run on workers.
3. Measure event-loop lag, handler duration, and worker queue depth.
4. Inspect partial I/O, would-block, and how readiness is registered.
5. Check whether DNS, TLS, connect, or backend calls inadvertently block.
6. Measure buffers, pending operations, and connection counts.
7. Check timeouts, cancellation, and late completions.
8. Load test with many idle connections, data bursts, and slow peers.

## 18. Common Misconceptions

**“Non-blocking means not having to wait.”** Incorrect. The call does not block the thread; the task can still transition to a waiting state and wait for readiness.

**“Non-blocking is automatically faster than blocking.”** Not necessarily. Event loops, state management, and queues also carry overhead; blocking can fit smaller workloads.

**“Readiness means the entire message has arrived.”** Incorrect. It only indicates the operation can progress; partial reads and framing must still be handled.

**“Writable means connect succeeded.”** Not necessarily. Check the final connect outcome per the API.

**“An event loop can call a blocking library because there is only one thread.”** That can block the entire loop and slow down all connections.

**“Async I/O always uses a separate thread.”** Incorrect. An event loop can manage many operations on a single thread; completions can be dispatched on a pool.

**“A larger worker pool always fixes bottlenecks.”** Incorrect. Larger pools can increase memory, contention, and downstream load; identify which layer is blocking.

**“Sending all bytes means the server processed the request.”** Incorrect. Send completion does not replace business-level acknowledgment.

**“Timeouts automatically cancel operations.”** Not necessarily. The caller may time out while background I/O or tasks keep running.

## 19. Self-Check

**Question 1.** What does a blocking `recv` with no data available usually do to the calling OS thread?

**Answer:** The thread may be blocked until data, EOF, an error, or a timeout occurs.

**Question 2.** Non-blocking `recv` returns would-block. Should you immediately call it again in a tight loop?

**Answer:** You should not without an explicit polling rationale. Typically, register readable interest and let the runtime wait for events.

**Question 3.** Does a readiness notification mean the read operation has already completed?

**Answer:** No. It only signals the socket may make progress; the handler still must call read and process the result.

**Question 4.** Why is calling a blocking API inside an event loop dangerous?

**Answer:** It holds the event loop thread, preventing the loop from handling events and timers for other connections.

**Question 5.** If a socket becomes writable after a non-blocking connect, is the connection guaranteed to have succeeded?

**Answer:** No. You must check the final connect result per the API, because writable can also accompany a connection failure.

**Question 6.** Why must write queues be bounded?

**Answer:** If producers generate data faster than the send rate, queues and buffers will grow without bound, causing memory pressure and latency.

**Question 7.** When is a worker pool needed alongside an event loop?

**Answer:** When there is CPU-heavy work or blocking libraries unsuitable for running on the event loop; offload them so the loop continues handling I/O.

**Key takeaway:** Blocking I/O can hold OS threads while waiting; non-blocking I/O returns when progress cannot yet be made so the runtime can register interest and do other work. Readiness signals that I/O can be attempted, whereas completion signals that an operation has produced a result. The event loop places handlers/tasks back onto the runnable queue, while the scheduler decides when they run. To scale safely, avoid blocking event loops, manage partial reads/writes, bound queues/buffers, handle timeouts/cancellation, and offload CPU/blocking work to appropriate executors. These principles apply to program and software runtimes in general, independent of any programming language.
