# select, poll, epoll, kqueue, and Conceptual I/O Readiness

A server may need to serve thousands of network connections concurrently. Spawning a separate thread per socket can rapidly increase memory, scheduling, and synchronization costs. Another way to organize a server is **I/O multiplexing**: a single thread monitors multiple file descriptors, waiting until one or more sockets are ready for reading, writing, or event handling.

On Unix-like systems, common interfaces are `select()`, `poll()`, `epoll` on Linux, and `kqueue` on BSD/macOS. They all let a program detect **readiness** across many descriptors, though they differ in how descriptors are registered, how the kernel tracks events, cost at high connection counts, and extensibility to other event types.

The most important point is that readiness is not completion. When a socket reports readable, the program knows a read operation can make progress without blocking in the usual way; it does not mean a complete application message has arrived. When a socket reports writable, some data can be written without blocking; it does not guarantee the entire buffer will be sent in a single call.

## Learning Objectives

After this lesson, learners can:

- Explain I/O multiplexing and why servers need to monitor many sockets simultaneously.
- Distinguish readiness notification from asynchronous I/O completion.
- Describe how `select()`, `poll()`, `epoll`, and `kqueue` report events.
- Compare descriptor registration, event sets, timeouts, and scalability.
- Distinguish level-triggered and edge-triggered notifications.
- Explain why non-blocking sockets pair naturally with an event loop.
- Handle partial reads/writes, `EAGAIN`, EOF, errors, and hangups.
- Design a simple event loop for a multi-connection server.
- Recognize common bugs such as missed events, busy loops, and closing descriptors at the wrong time.

## 1. The Problem: Waiting on Multiple Sockets Simultaneously

Suppose a server has 10,000 connected clients. Each socket may be in one of several states:

- Waiting for the client to send data.
- Having arrived data available to read.
- Having outgoing data queued while the socket buffer lacks space.
- Peer closed one direction of the connection or encountered an error.
- A new connection waiting to be accepted via `accept()` on the listening socket.

If a program simply calls blocking `recv()` on the first socket, the thread can block for a long time even while the second and third sockets already have data. You could spawn a thread per connection, but that incurs stack, scheduler, context-switch, and synchronization costs. At high connection counts, those costs can become significant.

I/O multiplexing allows one thread to wait on many descriptors at once. The kernel notifies which descriptors are in a suitable state for the program to perform I/O. The program then handles each event and goes back to waiting.

```mermaid
flowchart TD
    APP[Server event loop] --> WAIT[select / poll / epoll_wait / kevent]
    WAIT --> K[Kernel monitors multiple descriptors]
    K --> S1[Socket A: readable]
    K --> S2[Socket B: writable]
    K --> S3[Socket C: hangup/error]
    S1 --> EVENTS[List of ready events]
    S2 --> EVENTS
    S3 --> EVENTS
    EVENTS --> HANDLE[Event loop processes each event]
    HANDLE --> WAIT
```

These APIs do not read data on behalf of the application. They only indicate when the application should attempt the corresponding I/O operation.

## 2. What Is Readiness?

A descriptor is considered **readable** when a read operation can progress without blocking for new data in the usual way. For a TCP socket, this can happen when:

- At least some received data is in the receive buffer.
- The peer has closed its sending direction; `recv()` may return `0` after any remaining data is read.
- An error condition needs to be observed by the application.
- A listening socket has a new connection waiting to be accepted via `accept()`.

A descriptor is considered **writable** when a write operation can progress without blocking. For a TCP socket, available space in the send buffer usually makes the socket writable. However, only part of the data may be accepted; there is no guarantee the entire application buffer will be sent in a single `send()` call.

Readiness is the state at the moment the kernel checks or reports the event. That state can change before the application calls `recv()` or `send()`. For example, another thread might drain the data first, or the send buffer might fill from another operation. Consequently, event loops usually combine readiness multiplexing with **non-blocking sockets** and always check the actual return value of system calls.

### Readable Does Not Mean a Complete Message Is Ready

TCP provides a byte stream, without preserving boundaries between `send()` calls. If a client sends headers in one call and body in the next, the server may receive headers first, part of the body later, or both together. Readiness only indicates some bytes can be read; the application protocol must decide whether a message is complete.

### Writable Does Not Mean Sending Is Finished

If an application wants to send 64 KiB while the socket only has room for 8 KiB, `send()` may accept only 8 KiB. The rest must stay in the application's output buffer and be sent later when the socket becomes writable. Continuously registering writable interest when no data is waiting to be sent causes the socket to repeatedly report ready and wastes CPU in the event loop.

## 3. Readiness Multiplexing vs. Asynchronous Completion

These two models are easily confused:

| Model | What Does the Kernel Notify? | Next Step for Application |
|---|---|---|
| Readiness notification | Descriptor can read/write or has an event to handle | Call `read()`, `recv()`, `write()`, `send()`, or `accept()` |
| Completion notification | A previously submitted I/O operation finished or failed | Collect completion result and handle byte count/error |

`select()`, `poll()`, `epoll`, and `kqueue` are typically used in the readiness model. Other APIs, such as IOCP on Windows or completion-based operations of `io_uring` on Linux, can use the completion model. Specific APIs may support multiple modes of operation, so you must distinguish the exact meaning of the events received.

For example:

- Readiness: "This socket has data to read; call `recv()`."
- Completion: "The 4096-byte read request you submitted earlier has completed; result is 2048 bytes."

With readiness, the application invokes the I/O operation and handles partial results. With completion, the application receives the outcome of a previously registered I/O request.

## 4. `select()`: Monitoring Descriptor Sets

`select()` is a long-standing POSIX interface for waiting on multiple descriptors for read, write, or exceptional conditions.

Conceptual signature:

```c
int select(int nfds,
           fd_set *readfds,
           fd_set *writefds,
           fd_set *exceptfds,
           struct timeval *timeout);
```

- `readfds`: descriptors to monitor for readability.
- `writefds`: descriptors to monitor for writability.
- `exceptfds`: API-defined exceptional conditions, typically related to out-of-band data on sockets.
- `nfds`: the highest monitored descriptor value plus one.
- `timeout`: maximum wait duration; `NULL` typically means wait indefinitely.

### Usage

```c
fd_set readfds;
FD_ZERO(&readfds);
FD_SET(listener_fd, &readfds);

struct timeval timeout;
timeout.tv_sec = 5;
timeout.tv_usec = 0;

int ready = select(listener_fd + 1,
                   &readfds, NULL, NULL, &timeout);
```

If `ready > 0`, the program uses `FD_ISSET()` to check which descriptors are ready. If `ready == 0`, the timeout expired. If `ready == -1`, inspect `errno`, typically handling `EINTR` if a signal interrupted the system call.

### Key Points to Remember

- `fd_set` is a bitset bounded in size by `FD_SETSIZE` in common implementations; a common glibc limit is 1024 descriptors, though that figure should not be treated as a universal POSIX standard across all platforms.
- `nfds` is the highest descriptor plus one, not the total number of descriptors.
- The `fd_set` sets are modified in place to contain only ready descriptors; the program must rebuild the sets before each call.
- On Linux, `timeval` may be modified; for portable code, reinitialize the timeout before every call.
- Each call typically rescans the descriptors in the sets, so overhead grows with the number of monitored descriptors.

`select()` suits small examples, programs needing broad compatibility, or descriptors whose values stay below the `fd_set` limit. Its bitset limit and scanning cost make it inconvenient for servers with very large connection counts.

## 5. `poll()`: A More Flexible `pollfd` Array

`poll()` shares the same goal as `select()` but uses an array of structs instead of `fd_set`.

```c
struct pollfd {
    int   fd;
    short events;
    short revents;
};

int poll(struct pollfd *fds, nfds_t nfds, int timeout_ms);
```

- `fd`: descriptor to monitor.
- `events`: events the application cares about, such as `POLLIN` or `POLLOUT`.
- `revents`: events reported back by the kernel.
- `timeout_ms`: timeout in milliseconds; a negative value usually means wait indefinitely.

Example:

```c
struct pollfd fds[2];

fds[0].fd = listener_fd;
fds[0].events = POLLIN;
fds[0].revents = 0;

fds[1].fd = client_fd;
fds[1].events = POLLIN;
fds[1].revents = 0;

int ready = poll(fds, 2, 5000);
if (ready > 0) {
    if (fds[0].revents & POLLIN) {
        // New connection waiting for accept().
    }
    if (fds[1].revents & POLLIN) {
        // Can attempt recv() on client_fd.
    }
}
```

### Common Flags

| Flag | General Meaning |
|---|---|
| `POLLIN` | Readable or data available to receive |
| `POLLOUT` | Can write some data without blocking |
| `POLLERR` | Error condition on the descriptor |
| `POLLHUP` | Peer closed or hangup reported |
| `POLLNVAL` | Invalid descriptor |
| `POLLPRI` | Priority/out-of-band data available per API semantics |

Flags such as `POLLERR`, `POLLHUP`, and `POLLNVAL` can be returned in `revents` even if the application did not request them in `events`. When `POLLHUP` occurs, previously received data may still be in the buffer; the application should read remaining data before handling EOF.

### Advantages and Limitations

`poll()` avoids the `fd_set`-style `FD_SETSIZE` limit; the array can hold a larger number of descriptors if the system permits. However, on each wait the program still passes the array and the kernel typically inspects every entry. When there are many descriptors and only a few are ready, scanning the entire list can become a bottleneck.

## 6. `epoll`: Linux's Event Interface

`epoll` is Linux's I/O event notification mechanism. Instead of passing the full descriptor list on every wait, the program creates an epoll instance, adds or modifies interest using `epoll_ctl()`, and waits for events with `epoll_wait()`.

Key operations:

- `epoll_create1()`: creates an epoll instance.
- `epoll_ctl()`: adds, modifies, or removes a descriptor from the interest list.
- `epoll_wait()`: waits for and retrieves ready events.

The kernel maintains an **interest list** (registered descriptors) and returns a ready event list. This avoids rescanning the entire descriptor set from the application side on every wait. `epoll` is typically well suited for Linux servers with many connections and a low ratio of active-to-idle descriptors.

### Socket Registration Example

```c
int epfd = epoll_create1(EPOLL_CLOEXEC);

struct epoll_event ev;
ev.events = EPOLLIN;
ev.data.fd = client_fd;

if (epoll_ctl(epfd, EPOLL_CTL_ADD, client_fd, &ev) == -1) {
    // Handle errno.
}

struct epoll_event events[128];
int n = epoll_wait(epfd, events, 128, 5000);

for (int i = 0; i < n; i++) {
    int fd = events[i].data.fd;
    uint32_t flags = events[i].events;
    // Handle event for fd.
}
```

In production programs, check errors from `epoll_create1()`, `epoll_ctl()`, and `epoll_wait()`, and carefully manage descriptor lifecycles. You can store a pointer or token in `data.ptr`/`data.u64` instead of an fd integer, but you must ensure the referenced object remains valid when the event is processed.

### Interest List and Ready List

`epoll_ctl()` updates the interest list: which descriptors are monitored and which event types matter. When a descriptor's state satisfies the condition, the kernel marks the event ready. `epoll_wait()` returns a batch of ready events rather than forcing the application to scan every registered descriptor.

This explains why `epoll` generally outperforms `select()`/`poll()` when connection counts are very large and only a small fraction have events at any moment. However, do not interpret this as an unconditional O(1) guarantee for all workloads. Actual cost also depends on event counts, registration patterns, contention, descriptor types, and application behavior.

## 7. Level-Triggered and Edge-Triggered

`epoll` supports two important notification modes:

- **Level-triggered (LT):** events continue to be reported as long as the readiness condition remains true.
- **Edge-triggered (ET):** events are reported when state transitions from not-ready to ready; the application must proactively drain all available data.

### Level-Triggered

This is the default mode of `epoll` and is close to how `select()`/`poll()` are used. If a socket still has unread data, the next `epoll_wait()` can keep reporting it readable. This is simpler to write and less likely to miss data, though the event loop may receive the same event multiple times if it only processes part of the data before waiting again.

### Edge-Triggered

ET is enabled with `EPOLLET`. If the application reads only part of the data and returns to `epoll_wait()`, it may not receive another notification because the socket remains readable; no new state transition occurs. Therefore, with ET, applications must use non-blocking descriptors and loop `recv()` until `EAGAIN` or `EWOULDBLOCK` is returned.

If the event loop caps bytes or time spent per connection to preserve fairness, it cannot simply leave remaining data and wait for a new edge. It must track that the socket still has pending work and continue on the next iteration, or use an equivalent scheduling strategy.

Handling pattern:

```c
for (;;) {
    ssize_t n = recv(fd, buffer, sizeof buffer, 0);

    if (n > 0) {
        // Feed n bytes into protocol parser.
        continue;
    }

    if (n == 0) {
        // Peer closed sending direction; handle EOF.
        break;
    }

    if (errno == EINTR) {
        continue;
    }
    if (errno == EAGAIN || errno == EWOULDBLOCK) {
        // Drained all currently available data.
        break;
    }

    // Real error; handle and close connection per policy.
    break;
}
```

This snippet assumes `fd` is non-blocking and `buffer` is appropriately declared. On EOF or error, the program must also update connection state, unregister events, and release resources cleanly.

### Comparing LT and ET

| Characteristic | Level-triggered | Edge-triggered |
|---|---|---|
| When notified | While readiness condition holds | On state transition to ready |
| If only partial data is read | Can be notified again on next wait | May get no new edge; remaining data stays in buffer |
| Implementation complexity | Simpler to implement | Must drain to `EAGAIN` and track state carefully |
| Common usage | General-purpose, maintainable event loops | Workloads needing fewer notifications and willing to handle tighter logic |

`EPOLLONESHOT` is another mode: after an event is delivered, the descriptor is disabled from notifications until the application rearms it with `EPOLL_CTL_MOD`. This is often useful when multiple workers share an event loop and need to avoid processing the same descriptor concurrently.

## 8. `kqueue`: Event Notification on BSD and macOS

`kqueue` is the event notification mechanism on BSD systems and macOS. It creates a kernel event queue, allowing applications to register many event types via **filters**.

Common filters:

- `EVFILT_READ`: descriptor has readable data or read state to handle.
- `EVFILT_WRITE`: descriptor is writable.
- `EVFILT_VNODE`: changes related to files or vnodes per platform capabilities.
- `EVFILT_PROC`: process-related events on supported systems.
- `EVFILT_SIGNAL`: signal events.
- `EVFILT_TIMER`: timer events on supported platforms.

`kqueue()` creates the queue; `kevent()` can simultaneously submit a list of changes (*changelist*) and retrieve a list of triggered events (*eventlist*). Each entry uses a `struct kevent` with identifier, filter, flags, and auxiliary data.

### Read Event Registration Example

```c
int kq = kqueue();

struct kevent change;
EV_SET(&change,
       client_fd,
       EVFILT_READ,
       EV_ADD | EV_ENABLE,
       0,
       0,
       NULL);

struct kevent events[64];
struct timespec timeout = {5, 0};

int n = kevent(kq,
               &change, 1,
               events, 64,
               &timeout);
```

In practice, check errors from `kqueue()` and `kevent()`, handle `EINTR`, and inspect each event. `EV_ADD` registers the filter; `EV_DELETE` removes it; `EV_ENABLE` and `EV_DISABLE` toggle it; `EV_ONESHOT` removes registration after delivery; `EV_CLEAR` requests clear/edge-style semantics depending on the filter.

### Flags and States to Watch

- `EV_EOF` indicates EOF or close condition on the associated filter; remaining data may still be readable depending on descriptor type and buffer state.
- `EV_ERROR` indicates an error processing an event or change; the `data` field may hold an error code per API semantics.
- `EV_CLEAR` resets event state after delivery, so the application must handle remaining conditions before waiting again.
- `EV_ONESHOT` deletes the filter after the event is delivered.

`kqueue` is not merely `epoll` under another name. Both solve event notification, but they have distinct APIs, filter models, and semantic details. `kqueue` can also monitor file, process, signal, and timer events through the same mechanism.

## 9. Comparing select, poll, epoll, and kqueue

| Criterion | `select()` | `poll()` | `epoll` | `kqueue` |
|---|---|---|---|---|
| Platform | POSIX and many Unix systems | POSIX and many Unix systems | Linux | BSD, macOS, and compatible systems |
| Descriptor representation | `fd_set` bitsets | `pollfd` array | Interest registration via `epoll_ctl()` | Filter registration via `kevent()` |
| Pass list every wait | Yes | Yes | No need to resend full interest list | Changelist sends only changes; eventlist receives events |
| `FD_SETSIZE`-style limit | Yes in common implementations | No fixed fd_set limit | Governed by resource/kernel limits | Governed by resource/kernel limits |
| Cost with many fds | Usually scans set | Usually scans array | Kernel maintains interest/ready lists | Kernel maintains event filters/queue |
| Event types | Read/write/exception | Read/write and status flags | Read/write/error/hangup plus Linux flags | Many filters: read/write/file/process/signal/timer... |
| Trigger mode | State-based readiness | State-based readiness | LT and ET | Filter-dependent, includes `EV_CLEAR` and related flags |

No single API is best for every program. `select()` is portable and simple but constrained by `fd_set`; `poll()` is more flexible but still pays scanning costs; `epoll` fits high-connection Linux servers; `kqueue` provides a broad event model on BSD/macOS. Cross-platform event-loop libraries typically provide an abstraction layer that selects the right backend for each operating system.

## 10. Why Pair with Non-Blocking Sockets?

An event loop receives a readable notification and then calls `recv()`. Between the notification and the `recv()` call, state can change. If the socket is blocking, the event-loop thread could get stuck waiting for data, stalling all other sockets.

With non-blocking sockets:

- If data is present, `recv()` returns part or all of the available data.
- If no data is present, `recv()` returns `-1` with `EAGAIN` or `EWOULDBLOCK` instead of waiting.
- If the peer closed its sending direction and the buffer is empty, `recv()` returns `0`.
- If an error occurs, the system call returns the appropriate error.

Non-blocking I/O keeps the event loop responsive when state shifts. However, the application must manage output buffers, partial I/O, and connection states.

### Partial Reads and Framing

`recv()` may return fewer bytes than requested. The application must feed those bytes into a parser and determine whether a message is complete. Common framing approaches include fixed lengths, delimiters, or length-prefix fields. Never assume one `recv()` corresponds to one `send()` from the peer.

### Partial Writes and Backpressure

`send()` may accept only part of a buffer. The event loop must keep unsent bytes in an output queue. When the queue holds data and the socket is not yet writable, register write readiness; when the queue becomes empty, unregister write interest to avoid continuous wakeups.

This is one way to handle backpressure: if a client reads slowly, the server should not accumulate data endlessly in RAM. Output queue limits can be enforced, data generation slowed, or connections closed per policy.

## 11. A Typical Event Loop

A readiness-based server is usually structured as follows:

1. Create a listening socket, set it non-blocking, and register read readiness.
2. Call the event-wait API with an appropriate timeout.
3. When the listening socket is readable, loop `accept()` until `EAGAIN`; set each new client socket non-blocking and register it for monitoring.
4. When a client socket is readable, loop `recv()` until `EAGAIN`, handle EOF/errors, and feed bytes to the parser.
5. When data needs to be sent, append it to the output queue and register write readiness.
6. When a client socket is writable, send remaining data; if the queue empties, unregister write readiness.
7. Handle hangup/error events, unregister, and close sockets following proper lifecycle order.
8. Return to waiting for the next events.

```mermaid
flowchart TD
    START[Create nonblocking listener] --> REG[Register read readiness]
    REG --> WAIT[Wait for events]
    WAIT --> WHICH{Which descriptor?}
    WHICH -->|Listener readable| ACCEPT[Loop accept until EAGAIN]
    ACCEPT --> NEW[Set client nonblocking, register read]
    NEW --> WAIT
    WHICH -->|Client readable| READ[Loop recv, parse bytes]
    READ --> EOF{EOF or error?}
    EOF -->|No| WAIT
    EOF -->|Yes| CLOSE[Unregister and close socket]
    CLOSE --> WAIT
    WHICH -->|Client writable| WRITE[Flush output queue]
    WRITE --> EMPTY{Queue empty?}
    EMPTY -->|Yes| UNREG[Unregister write interest]
    EMPTY -->|No| WAIT
    UNREG --> WAIT
```

This is a simplified model. Real servers also need per-connection timeouts, queue limits, TLS handling, graceful shutdown, logging, fairness, and a mechanism to wake up the event loop when worker threads produce data to send.

## 12. Handling Accept, EOF, Errors, and Hangups

### Listening Socket

When the listening socket is readable, at least one connection is waiting to be accepted per backlog state. With a non-blocking listener, the event loop should loop `accept()` until `EAGAIN`/`EWOULDBLOCK`; accepting only one connection and returning to wait in edge-triggered mode can leave remaining backlog connections without triggering a new edge.

New sockets should be configured non-blocking upon creation if the platform supports `accept4(..., SOCK_NONBLOCK | SOCK_CLOEXEC)`, or flagged immediately after `accept()`. Also handle `EINTR` and transient resource errors.

### EOF and Half-Close

TCP is full-duplex. A peer can close its sending direction with FIN while remaining able to receive data in the reverse direction. When the receive buffer empties, `recv()` returns `0`, reporting EOF for the receive direction. The application may still need to send a final response before completely closing the socket.

`EPOLLRDHUP` on Linux can signal that the peer closed or shut down its writing direction; `EPOLLHUP`/`POLLHUP` and `EV_EOF` have API-specific semantics. Never close immediately upon seeing hangup without draining data still in the receive buffer.

### Errors

With `poll()`, check `POLLERR`, `POLLHUP`, and `POLLNVAL`. With `epoll`, check `EPOLLERR`, `EPOLLHUP`, and possibly `EPOLLRDHUP`. On Linux, `SO_ERROR` can be read via `getsockopt()` to retrieve pending socket errors. With `kqueue`, check `EV_ERROR` and `EV_EOF` per filter.

Error event flags do not replace checking the return values of `recv()`, `send()`, or `accept()`. The actual system call remains where the application observes byte counts or specific error codes.

## 13. Timeouts and Signals

An event loop often needs a timeout to perform periodic tasks such as checking deadlines, closing idle connections, or sending heartbeats. APIs use different units and types:

- `select()` takes `struct timeval` with seconds and microseconds.
- `poll()` takes milliseconds.
- `epoll_wait()` takes milliseconds.
- `kevent()` takes `struct timespec` with seconds and nanoseconds.

Timeouts can be affected by timer resolution, the scheduler, and system load; do not assume actual elapsed time will always match the requested duration exactly.

Signals can cause waiting system calls to return `EINTR`. POSIX provides `pselect()` to atomically update the signal mask while waiting; Linux adds `ppoll()` for the same purpose. These APIs avoid races between checking signals and starting to wait. Programs must clearly decide which signals are handled in signal handlers and which are converted into events for the event loop.

## 14. Descriptor Lifecycle Management and Concurrency

An event loop must ensure a descriptor is still valid when an event is processed. If a socket is closed while an old event remains in the batch, the OS may reuse that fd number for a new socket. If the program relies solely on the fd number, it risks dispatching an event to the wrong connection.

Helpful rules:

- Define clearly which component owns registration and closure for each descriptor.
- Remove or disable registrations before freeing the associated object, per API rules.
- Store a token or generation counter in event-associated data to identify the connection instance.
- Never keep pointers to freed objects in `epoll_event.data.ptr` or `kevent.udata`.
- If multiple threads interact with one socket, design ownership and synchronization explicitly.
- With `EPOLLONESHOT`, rearm after a worker finishes processing according to the internal protocol.

`epoll` and `kqueue` can be shared across threads, but that alone does not make an application thread-safe. The kernel manages notifications; the application must still synchronize protocol state, buffers, and connection lifecycles.

## 15. Limitations and Edge Cases

**Regular files usually report always readable/writable.** Ordinary file data does not share socket readiness waiting behavior. `select()`/`poll()` may report regular files as always ready, while `epoll_ctl()` on a regular file typically fails with `EPERM` because epoll is not suited for monitoring regular files like sockets. Asynchronous file I/O requires different mechanisms to avoid blocking.

**Readiness does not guarantee operation success.** A socket reported writable can still fail on `send()`; a socket reported readable can return EOF or an error.

**One event is not one packet or message.** TCP readiness reflects the byte stream in the socket buffer, without preserving packet or application message boundaries.

**Edge-triggered easily misses work if not drained.** You must process up to `EAGAIN`/`EWOULDBLOCK`, including both the accept queue and receive buffer.

**Continuous writable monitoring can cause a busy loop.** Only register write readiness when data is actually waiting to be sent.

**Not every API is cross-platform.** `epoll` is Linux-specific; `kqueue` exists on BSD/macOS; `select()`/`poll()` are more broadly available on Unix-like systems.

## 16. Which API Should You Choose?

Choose based on environment and workload:

- Use `select()` for small examples, few descriptors, or simple portability requirements; mind `FD_SETSIZE` and rebuilding sets.
- Use `poll()` when avoiding `fd_set` and wanting a simple descriptor-array interface; still consider scanning costs on large lists.
- Use `epoll` for Linux servers with many concurrent sockets, especially when only a small fraction are active at a time.
- Use `kqueue` on BSD/macOS when needing an event queue and multiple filter types beyond sockets.
- Use a cross-platform event-loop library if you want the same application model across operating systems; the library can pick the appropriate backend.

Final performance also depends on active connection count, event volume, data sizes, parser algorithms, TLS, scheduling, worker count, and buffer management. Picking a faster API cannot compensate for an event loop with a busy loop or unbounded output queues.

## 17. Observing and Inspecting the Program

On Linux, the following tools help examine event-loop behavior:

```bash
ss -tan
strace -f -e trace=select,poll,epoll_create1,epoll_ctl,epoll_wait ./server
```

- `ss -tan` shows TCP socket states.
- `strace` reveals which wait API the application calls, what timeouts it passes, and how many events system calls return.
- `perf` helps analyze CPU time and where the event loop spends cycles.
- Application logs should record active connections, bytes read/written, queue depths, `EAGAIN` counts, timeouts, and errors.

Avoid enabling heavy tracing in production without considering overhead. Reproduce load in a test environment, ramp up connection counts, and measure latency/throughput to compare backends.

## 18. Common Misconceptions

**Assuming readiness means data is completely read.** Readiness only tells you an I/O call can be attempted; the system call may return partial data.

**Assuming one `recv()` corresponds to one message.** TCP is a byte stream; applications need their own framing.

**Assuming `select()` and `poll()` remember registrations across calls.** Programs typically must re-pass the descriptor sets or array on each wait.

**Assuming `epoll` always has O(1) complexity.** It avoids scanning the entire interest list in many workloads, yet cost still depends on event count and kernel work.

**Assuming edge-triggered only needs one read per event.** You must drain until `EAGAIN`; otherwise remaining data may produce no new edge.

**Assuming a writable socket always sends the whole output buffer.** `send()` can be partial; the application must retain the remainder.

**Assuming `POLLHUP` or `EPOLLHUP` always means no data remains.** Previously received data may still sit in the buffer and must be read.

**Assuming `epoll`/`kqueue` manage connection lifecycles automatically.** They report events; the application must still manage parsers, buffers, timeouts, and socket closure.

## 19. Workflow for Building a Safe Event Loop

When implementing a readiness-based server, follow this sequence:

1. Create the listening socket and set it non-blocking.
2. Create the event backend appropriate for the platform.
3. Register read readiness on the listener.
4. On new connections, accept until `EAGAIN`, set sockets non-blocking, and register them.
5. On readable sockets, read until `EAGAIN`, parse bytes according to application framing, and handle EOF/errors.
6. When data is ready to send, enqueue it in the output queue and enable write readiness only while the queue is non-empty.
7. On writable sockets, send until the queue is empty or `EAGAIN`; unregister write interest once empty.
8. Manage timeouts, signals, cancellation, and backpressure.
9. Unregister and free objects in the proper order when connections terminate.
10. Measure latency, throughput, event counts, queue depth, and CPU usage under representative load.

A reliable event loop must handle both the happy path and boundary states: partial I/O, peer half-close, socket errors, signals, timeouts, reused descriptors, and slow senders.

## Key Takeaways

`select()`, `poll()`, `epoll`, and `kqueue` are I/O multiplexing interfaces that allow one thread to wait on readiness across many descriptors. `select()` uses bounded bitsets; `poll()` uses an array but still scans the list; `epoll` registers an interest list and returns ready events on Linux; `kqueue` uses filters and event queues on BSD and macOS. Readiness indicates an operation can make progress, not that an operation completed or a message is whole. Pairing non-blocking sockets with an event loop keeps one socket from stalling the whole thread. Level-triggered keeps firing while conditions hold; edge-triggered requires draining to `EAGAIN`. Applications must handle partial reads/writes, EOF, errors, hangups, timeouts, backpressure, and descriptor lifecycles. Choose an API for the platform and workload, then benchmark under realistic load.
