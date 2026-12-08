# Synchronous, Asynchronous, Blocking, and Nonblocking I/O

A program may need to wait for data from a keyboard, a file, a network socket, or a storage device. While waiting, the CPU can run other threads or process independent work. How the program requests I/O and how the I/O call responds directly affect latency, throughput, scalability, and code complexity.

Four terms often mentioned together are **synchronous I/O**, **asynchronous I/O**, **blocking I/O**, and **nonblocking I/O**. They are related, yet describe two different dimensions:

- **Synchronous vs. asynchronous** describes how the program receives the completion result of an I/O operation.
- **Blocking vs. nonblocking** describes whether the current call waits for the I/O condition before returning control.

Therefore, do not assume synchronous is always blocking and asynchronous is always nonblocking. A socket can be configured as nonblocking while the program still uses a synchronous model by attempting a read and processing the result right away. Conversely, an asynchronous library might use a thread pool to run blocking I/O calls on background threads and then notify the event loop of results.

This lesson separates these two conceptual axes, describes API behaviors, compares readiness notification with completion notification, and guides choosing an appropriate I/O model.

## 1. What Is I/O and Why Is There Wait Time?

I/O (Input/Output) is the exchange of data between a program and the external environment or another system component. Examples:

- Reading data from a file on an SSD or HDD.
- Writing data to a storage device.
- Receiving packets from a network socket.
- Sending data to another server.
- Reading input from a terminal, keyboard, or sensor device.
- Exchanging data with an audio device, camera, or controller.

I/O completion time can be orders of magnitude larger than a simple CPU computation. A read operation may wait on a device, network, buffer, queue, or data arriving from another process.

If a thread calls a read operation and must wait for data, that thread cannot proceed to the code after the call yet. The OS can put the thread to sleep so the scheduler runs another thread. When data becomes ready, the kernel wakes the thread and the call resumes.

A program can choose to have the call wait in place, attempt the operation and return immediately if it cannot proceed right now, register a request and receive notification after completion, or monitor multiple I/O sources and process whichever becomes ready first.

## 2. Two Conceptual Axes to Distinguish

### 2.1. Synchronous vs. Asynchronous: When Is the Result Received?

In the **synchronous I/O** model, the calling thread performs the operation directly and receives its result via the call itself. Under common synchronous API semantics, the call returns once the operation has completed to the extent specified by the API, or when an error occurs.

In the **asynchronous I/O** model, the program initiates the operation and moves on to other work. The completion result is delivered later via a callback, future/promise, completion queue, event, or equivalent notification mechanism.

For example: calling a synchronous read returns the number of bytes read through the call; with an asynchronous read request, the submit call returns first, while the result is reported after the operation finishes.

The distinguishing criterion is **when the operation's result becomes available to the program**, not whether the program uses multiple threads.

### 2.2. Blocking vs. Nonblocking: Does the Call Wait?

In the **blocking I/O** model, the call may suspend the current thread until the required condition is met, the operation partially completes, or an error occurs, depending on the API.

In the **nonblocking I/O** model, the call returns control immediately when it cannot proceed right away without waiting for the I/O condition. It may return the number of bytes handled so far, a result indicating no data is currently available, or a transient error such as EAGAIN or EWOULDBLOCK on POSIX.

Nonblocking does not mean the operation always completes immediately. It means the call does not hold the thread waiting for data or writability.

## 3. Two-Axis Comparison Table

| Concept | Question answered | Typical behavior |
|---|---|---|
| Synchronous | When is the operation's result returned via the current call? | The call supplies bytes transferred, outcome, or error |
| Asynchronous | How is the operation's result supplied after initiation? | Completion arrives later via callback, future, or completion queue |
| Blocking | Must the calling thread wait inside the call? | The thread may sleep until the I/O condition is satisfied |
| Nonblocking | Does the call return immediately when unable to proceed right now? | Returns partial, temporary, or EAGAIN/EWOULDBLOCK result |

These two axes can combine depending on implementation:

| Usage pattern | Example | Interpretation |
|---|---|---|
| Synchronous + blocking | read on a blocking file descriptor | Calling thread waits and receives result directly from read |
| Synchronous + nonblocking | recv on a socket with O_NONBLOCK | Attempts immediate receive; if no data, returns EAGAIN/EWOULDBLOCK |
| Asynchronous + early return on submit | Submit read request to a completion API | Initiation call returns; result is reported upon completion |
| Async API backed by background threads | Library dispatches blocking read to a worker thread | Application thread does not wait, though worker still performs blocking I/O |

This table describes the application-level view. Specific APIs can have distinct semantics; consult OS or library documentation to know exact return timing and when buffers are accessed.

## 4. Synchronous Blocking I/O

This is the simplest and most intuitive model. The program calls a read or write function. If data is not ready, the calling thread waits.

POSIX example:

~~~c
char buffer[4096];
ssize_t n = read(fd, buffer, sizeof(buffer));

if (n > 0) {
    /* Process n bytes read */
} else if (n == 0) {
    /* EOF: no more data to read */
} else {
    /* Check errno for error */
}
~~~

With a blocking file descriptor, read may wait for data depending on the object type. On return, a positive value indicates bytes read; 0 typically indicates EOF for files or streams; -1 indicates an error, with errno providing details.

A read call does not guarantee returning all requested bytes. For instance, a program may request 4,096 bytes and receive only 1,024 bytes because less data is currently available, the stream ended, or object semantics allow early return.

The advantage of this model is readable control flow, immediate availability of the result after the call, and ease of debugging for small programs. The drawback is that a thread is tied up while waiting; using one thread per connection drives up stack memory, scheduling, and context-switch overhead at high connection counts.

Blocking I/O does not necessarily waste CPU while waiting: the kernel usually puts the thread to sleep so the scheduler can run other threads. The primary cost is that the blocked thread cannot make progress on its own work until awakened.

## 5. Synchronous Nonblocking I/O

With nonblocking I/O, the program tries the operation. If data is not ready, the call returns immediately instead of suspending the thread.

On POSIX, a file descriptor can be configured with the O_NONBLOCK flag. Socket example:

~~~c
int flags = fcntl(sock, F_GETFL, 0);
if (flags == -1) {
    /* Handle error */
}

if (fcntl(sock, F_SETFL, flags | O_NONBLOCK) == -1) {
    /* Handle error */
}

char buffer[4096];
ssize_t n = recv(sock, buffer, sizeof(buffer), 0);

if (n > 0) {
    /* n bytes available to process */
} else if (n == 0) {
    /* Peer closed connection per stream semantics */
} else if (errno == EAGAIN || errno == EWOULDBLOCK) {
    /* No data currently available; retry later */
} else if (errno == EINTR) {
    /* Interrupted by signal; consider retrying */
} else {
    /* Other error */
}
~~~

The recv call is still synchronous: it returns the result of the attempt within the call itself. However, because the socket is nonblocking, it does not wait for data to arrive if none is present yet.

### Why Avoid Busy-Waiting?

A loop that repeatedly calls recv upon getting EAGAIN or EWOULDBLOCK without doing useful work can burn CPU while there is still no data. This is **busy-waiting**.

Instead of retrying blindly, programs typically pair nonblocking sockets with an event-waiting mechanism such as select, poll, or epoll. When the kernel reports the socket is readable or writable, the application retries the operation.

With a nonblocking socket, send or write may transmit only part of the data. The application must retain the remainder and continue when the socket becomes writable. Never assume a single send always transmits the entire buffer.

## 6. Readiness Notification: select, poll, and epoll

An application can manage many sockets by asking the kernel to monitor their readiness states.

**Readiness notification** indicates that an I/O operation can likely proceed without waiting under current conditions. Examples:

- A socket has data to read.
- A socket can accept more outbound data into its send buffer.
- A new connection is pending for accept.
- A peer closed the connection or an error needs handling.

Common POSIX/Linux APIs:

- select: monitors sets of file descriptors for readiness states.
- poll: monitors a list of file descriptors and desired events.
- epoll: Linux event-monitoring mechanism suited for large numbers of file descriptors.

Readiness notification **is not completion notification**. The kernel signals that the operation can be attempted; the application itself still calls recv, send, read, or write to transfer data.

### 6.1. Flow with Readiness

1. Set sockets to nonblocking mode.
2. Register sockets with select, poll, or epoll.
3. Wait for one or more sockets to report events.
4. When a socket reports readable, call recv/read until existing data is drained or EAGAIN is returned.
5. When a socket reports writable, continue sending queued remaining data.
6. Handle EOF, errors, and connection close events.

    Application              Kernel                    Socket
       |                        |                         |
       |-- register events ---->|                         |
       |-- wait for readiness ->|                         |
       |                        |<---- data arrives ------|
       |<--- readable event ----|                         |
       |-- recv/read ---------->|---- fetch data -------->|
       |<--- byte count/result -|                         |

The application does not receive pre-read data in the readiness event. It receives the notification and then issues the I/O call to fetch data.

### 6.2. Level-Triggered and Edge-Triggered

Some mechanisms like epoll support two event-reporting modes:

- **Level-triggered (LT):** events continue to be reported while the readiness condition remains true. For example, as long as unread data sits on a socket, it continues reporting readable.
- **Edge-triggered (ET):** notifies when state transitions from not-ready to ready. The application usually must read or write in a loop until getting EAGAIN/EWOULDBLOCK so remaining buffered data is not missed.

ET can reduce notification count, but requires more careful state management and read/write loops. If you read only partially and wait for a new edge, the remaining data may not trigger a new edge.

### 6.3. Readiness Does Not Guarantee the Next Call Will Succeed

Between the moment the kernel reports readable and the moment the application calls recv, socket state may change. Another thread might drain the data, the connection might close, or an error might appear. Thus, the application must still handle EAGAIN, EOF, and errors after receiving an event.

This is why sockets used with readiness notifications are normally configured in nonblocking mode.

## 7. Asynchronous I/O: Receiving Results When Operations Complete

In completion-based asynchronous I/O, the program submits a request to the system and receives an identifier or object representing the in-flight operation. When the operation finishes, the system provides the result via a completion queue, callback, future, or equivalent mechanism.

General flow:

1. Prepare buffer and request description.
2. Submit I/O request.
3. Submit call returns before data transfer finishes.
4. Program continues other work.
5. Kernel or device completes the operation.
6. System delivers a completion containing status and byte count.
7. Program processes the result and reclaims the buffer.

    Application             Kernel/device
       |                           |
       |-- submit read ----------->|
       |<-- request accepted ------|
       |                           |
       | do other work             |
       |                           |
       |<-- completion: n bytes ---|
       |                           |
       | process data              |

Completion indicates the operation finished under the API contract. The application does not need to call read itself to retrieve that data after receiving the completion.

### 7.1. Examples of Completion APIs

Several systems provide OS-level asynchronous APIs:

- Windows Overlapped I/O combined with completion routines or I/O Completion Ports (IOCP).
- Linux io_uring allows submitting requests to a submission queue and receiving results in a completion queue.
- POSIX AIO provides an asynchronous interface for certain I/O types; actual support and efficiency vary by system and file type.

Not every API named "async" guarantees every operation is executed directly by hardware or the kernel in the same way. A library may implement asynchrony using worker threads. Check API documentation to understand where operations actually execute and how buffers are managed.

### 7.2. Buffer Lifetimes

With completion-based I/O, buffers must generally remain valid throughout the entire operation. The program must not:

- Free a buffer before receiving its completion.
- Overwrite data the device or kernel is still reading.
- Read destination data before a write-into-buffer operation finishes.
- Reuse a request object while the prior completion has not been processed.

This is a critical difference from simple synchronous calls, where a buffer can typically be reused as soon as the call returns per API contract.

## 8. Readiness Notification vs. Completion Notification

This is the most common source of confusion when learning modern I/O.

| Criterion | Readiness notification | Completion notification |
|---|---|---|
| What does it signal? | The resource can perform an I/O operation without waiting under current state | The I/O operation has finished |
| Must app call read/write after notification? | Yes | No need to call again to retrieve the finished request's result |
| Examples | select, poll, epoll | io_uring completion queue, Windows IOCP |
| Common management style | Nonblocking sockets and event loops | Submit requests and process completions |
| Key risks | State changes before operation; partial read/write | Expiring buffers, late completions, cancellation, and request lifetimes |

Readiness is a notification of **ability to proceed**. Completion is a notification of the **outcome of an already initiated operation**.

An event loop using epoll still normally calls recv/send on nonblocking sockets. A program using io_uring can submit a read operation and handle the completion afterward. Both models allow managing many concurrent I/Os, yet their contracts and data handling differ.

## 9. Event Loops and Asynchronous Programming

An **event loop** is a loop that receives events and dispatches work to corresponding handlers or coroutines. It typically uses one thread or a small pool of threads to manage many I/O connections.

A typical event loop:

1. Register sockets or operations to monitor.
2. Wait for events from the kernel.
3. Select the corresponding handler/coroutine.
4. Run the handler until it completes or needs to wait for further I/O.
5. Return to waiting for the next events.

With a readiness model, the event loop typically monitors nonblocking sockets. With a completion model, the event loop processes a completion queue.

### 9.1. What Does async/await Mean?

In many languages, async/await provides syntax to write asynchronous control flow more readably:

- async marks a function or task that can temporarily yield control.
- await waits for an asynchronous result; while waiting, the coroutine can be suspended so the event loop runs other work.

await does not necessarily block the event loop thread. However, calling a synchronous blocking function inside the event loop can stall the entire event loop thread and prevent other coroutines from running.

Python example:

~~~python
import asyncio

async def fetch_one(name):
    print("start", name)
    await asyncio.sleep(1)
    print("done", name)
    return name

async def main():
    results = await asyncio.gather(
        fetch_one("A"),
        fetch_one("B"),
        fetch_one("C"),
    )
    print(results)

asyncio.run(main())
~~~

asyncio.sleep here is an illustrative asynchronous wait: the coroutine yields to the event loop rather than putting the thread to sleep as time.sleep does. The example does not perform real network I/O, yet shows how multiple coroutines can progress interleaved within one event loop.

Do not invoke time.sleep, slow synchronous file reads, or blocking network calls directly inside a coroutine running on an event loop. If a blocking API must be used, offload it to a worker thread or process pool via mechanisms provided by the library.

## 10. Partial I/O, EOF, and Error Handling

Whether using blocking, nonblocking, or asynchronous I/O, applications must still handle actual operation results.

### 10.1. Partial Read

read/recv can return fewer bytes than requested. With stream sockets, data is a byte stream, so one receive does not correspond to one application message. Applications need a loop or framing protocol to read full headers/payloads.

### 10.2. Partial Write

write/send may accept only part of a buffer. Unsent bytes must be retained and retried when the resource becomes ready. Never treat a positive return from a single send as meaning the whole message was transmitted.

### 10.3. EOF and Connection Close

With stream sockets, recv returning 0 typically indicates the peer performed an orderly shutdown of its send side. With files, read returning 0 typically indicates end-of-file. EOF differs from EAGAIN: EOF means no more data exists in the stream due to closure, whereas EAGAIN means reading cannot currently proceed without waiting.

### 10.4. EINTR and EAGAIN

- EINTR: operation was interrupted by a signal before completion per API conditions; the program may need to retry or handle the signal.
- EAGAIN/EWOULDBLOCK: nonblocking operation cannot currently proceed; the application typically waits for readiness and retries.
- Other errors such as ECONNRESET, EPIPE, or EBADF must be handled according to connection and descriptor semantics.

With asynchronous completions, errors are usually encoded in the completion status field. Check both the error code and completed byte count.

## 11. Timeouts, Cancellation, and Backpressure

### Timeouts

A timeout limits how long an application waits for an operation or response. A timeout does not automatically cancel I/O in the kernel or device unless explicitly specified by the API. An operation can still finish after the application times out; in that case, the program must handle late completions and buffer lifetimes safely.

### Cancellation

Canceling an asynchronous request does not guarantee the operation definitely has not happened. Depending on the API, a request may be canceled before starting, be in progress and unable to stop immediately, finish before the cancel request is processed, or report completion with a canceled status or normal completion status.

Applications must handle races between cancellation and completion, and never free a buffer solely because a cancel request was issued.

### Backpressure

If a producer generates data faster than the receiver can process it, queues grow and can exhaust memory. **Backpressure** limits the amount of pending work, for example:

- Bounding the number of active I/O requests.
- Bounding send queue sizes.
- Pausing reads when application buffers are full.
- Throttling data generation or rejecting requests under overload.

Nonblocking and asynchronous I/O do not automatically solve backpressure. Applications still need resource-limiting policies and overload handling.

## 12. File I/O vs. Network I/O: Different Considerations

Not all file descriptor types behave identically.

### Sockets and Pipes

Sockets, pipes, and FIFOs typically support nonblocking mode. When no data is available, reads can return EAGAIN; when send buffers are full, writes can also return EAGAIN. Readiness APIs such as poll/epoll are commonly used to monitor them.

### Regular Files

On many Unix systems, regular files are typically reported as always ready by readiness APIs. Setting O_NONBLOCK on a regular file usually does not turn storage reads into truly asynchronous operations. If a cache miss forces a disk read, a normal read call can still block.

Thus, readiness APIs are ideal for sockets and pipes, but are not a general solution for making ordinary file operations nonblocking.

### Asynchronous File I/O

To read/write files without blocking application threads, use a suitable completion API, a library offloading operations to worker threads, or platform-native async mechanisms. Verify actual support: some AIO APIs have restrictions by file type or may be implemented internally with threads.

## 13. Comparing Implementation Models

| Model | Organization | Advantages | Limitations |
|---|---|---|---|
| One blocking thread per task | Each thread invokes synchronous I/O | Easy to write and debug | Resource-heavy at large task counts |
| Thread pool | Workers perform blocking I/O; caller gets result via future/callback | Reuses finite thread count, easy to integrate sync APIs | Blocking I/O still occupies workers; pool can saturate |
| Nonblocking + readiness event loop | One or a few threads monitor many sockets | Scales well to many I/O-waiting connections | Must manage partial I/O and connection state |
| Completion-based async I/O | Submit many requests, handle completions | Avoids follow-up I/O calls and fits large I/O queues | Complex buffer/request/cancellation management |

No single model is best for all programs. Tasks with few connections prioritizing simplicity can use blocking I/O. Servers handling many concurrent connections typically use event loops, thread pools, or completion APIs depending on I/O type, platform, and latency targets.

## 14. TCP Server Design Example

Suppose a server needs to handle tens of thousands of TCP connections, each only occasionally sending a small request.

### Option A: Blocking Thread-Per-Connection

- Accept a connection.
- Spawn a worker thread for that connection.
- The worker calls blocking recv and processes requests.
- When the client sends no data, the worker can sleep waiting.

The advantage is simple code. The limitation is that thread count scales with connection count, dragging up stack memory, scheduler load, and management overhead.

### Option B: Nonblocking + epoll

- Configure listener and client sockets as nonblocking.
- Register sockets with epoll.
- The event loop waits for events.
- On readable, loop reads until EAGAIN.
- On writable with pending outbound data, send remaining bytes.
- Maintain separate parser state and output queue per connection.

This model uses few threads to manage many connections, though handlers must run quickly. A long CPU-bound computation inside the event loop stalls all connections sharing that event thread.

### Option C: Async Completion

- Submit read/write requests using the platform's completion API.
- Attach connection IDs and request states in metadata.
- Receive completions and handle byte counts or errors.
- Submit subsequent requests as needed.
- Keep buffers valid until their corresponding completion is processed.

Completion APIs fit high I/O volumes, though they require understanding platform execution details, queue limits, and buffer lifetimes.

## 15. Which Model Should You Choose?

You can use these questions:

1. Is the number of concurrent I/O operations large?
2. Is the workload primarily waiting on network, waiting on devices, or CPU computation?
3. Does the device/file API support true nonblocking or completion operations?
4. Do many connections need to be handled in a few threads?
5. Can the team manage complex state, cancellation, buffer lifetimes, and partial I/O?
6. Is the main goal lower latency, higher throughput, or implementation simplicity?

Guidelines:

- Small programs, CLI tools, or sequential tasks: synchronous blocking is usually easy to understand and sufficient.
- Moderate to large socket counts with readiness APIs available: nonblocking + event loop is a common choice.
- Integrating synchronous libraries into an asynchronous application: a thread pool can be a useful bridge.
- Managing large I/O queues with strong platform support: consider completion-based APIs.
- Regular files can block on cache miss: do not assume O_NONBLOCK makes all file reads/writes nonblocking.

## 16. Common Misconceptions

- **Synchronous does not equal blocking.** A synchronous call on a nonblocking socket can return EAGAIN immediately.
- **Asynchronous does not equal parallel execution.** A single-threaded event loop can coordinate many pending I/O operations without running them concurrently on multiple CPUs.
- **Nonblocking does not mean immediate completion.** A call can return partial results or indicate it is not yet ready.
- **Readiness is not completion.** epoll reports a socket can be read; the application still has to call recv to fetch the data.
- **One read/recv does not guarantee receiving all requested bytes.** You must handle partial reads, EOF, and framing.
- **One write/send does not guarantee sending the entire buffer.** Remaining data must be kept and sent later.
- **async/await does not make blocking calls asynchronous.** Calling a blocking function in an event loop can stall the entire event loop thread.
- **Timeouts do not necessarily cancel operations.** Completions may arrive after a timeout or after a cancellation request.
- **O_NONBLOCK on regular files does not guarantee disk reads always return immediately.** Distinguish files, sockets, pipes, and completion APIs.

## 17. Self-Check

1. What two dimensions do synchronous/asynchronous and blocking/nonblocking describe?
2. Why is read on a nonblocking socket still a synchronous call?
3. When recv returns EAGAIN or EWOULDBLOCK, what should the application do?
4. Why can busy-waiting waste CPU?
5. How does readiness notification differ from completion notification?
6. Why do applications using epoll typically read in a loop until EAGAIN, especially in edge-triggered mode?
7. How does async/await suspend a coroutine without necessarily blocking the event loop thread?
8. Why must a buffer remain valid until asynchronous I/O completes?
9. How should partial reads, partial writes, and EOF be handled?
10. Why does O_NONBLOCK not guarantee regular file I/O is always nonblocking?
11. How can timeouts and cancellation create races with completions?
12. When are thread pools, readiness event loops, or completion APIs the right choice?

By answering these questions, learners can accurately distinguish the synchronous/asynchronous and blocking/nonblocking axes, explain readiness versus completion, handle partial I/O and common errors, and choose an I/O model matching the device type and system load.
