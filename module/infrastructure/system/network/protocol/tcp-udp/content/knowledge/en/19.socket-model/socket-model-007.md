# Select, poll, epoll, and kqueue Conceptually

A network server may need to manage hundreds or thousands of sockets simultaneously. If a dedicated thread is created for each socket, memory, scheduling, and synchronization costs can grow rapidly. Another approach is an event loop: the program monitors many sockets and processes a socket only when its corresponding I/O operation can proceed without blocking.

`select`, `poll`, `epoll`, and `kqueue` are common interfaces for receiving **readiness** notifications on file descriptors or sockets. Readiness means a read/write/accept operation can likely proceed without blocking at the time of check. These interfaces do not read data themselves, do not create message boundaries, and do not guarantee an entire application request is complete.

The APIs organize monitoring differently:

- `select` takes descriptor sets to monitor and modifies those sets to indicate ready descriptors.
- `poll` takes an array of descriptors along with events of interest.
- `epoll` on Linux maintains a monitoring set in the kernel and returns ready events.
- `kqueue` on BSD and macOS uses an event queue with filters for sockets and many other event sources.

In the NETWORK_PROTOCOL_TCP_UDP module, this lesson explains how a TCP/UDP server monitors many sockets without blocking sequentially on each socket. After this lesson, you will be able to distinguish readiness from completion, pick an API suited to your platform and scale, explain level-triggered vs. edge-triggered modes, and identify common mistakes when building event loops.

## 1. Why Is I/O Multiplexing Needed?

Suppose a server holds 5,000 open TCP client connections. Most sockets have no new data at the exact same instant. If the program calls blocking `recv()` sequentially on each socket, one socket with no data can stall the processing thread and prevent checking all other sockets.

I/O multiplexing allows one thread to wait across multiple sockets:

~~~text
             +------------------+
             | Event loop       |
             +------------------+
                |    |    |
         monitor|    |    |monitor
                v    v    v
             Socket A  B  C ... N
                |    |    |
                +----+----+
                     |
             API reports ready sockets
                     |
                     v
             Handle corresponding I/O
~~~

A typical event loop:

1. Create sockets and configure nonblocking mode if required by the model.
2. Register sockets with the event types to observe.
3. Wait for the API to return one or more events.
4. Determine which sockets are ready and why.
5. Perform `accept`, `recv`, `send`, or the appropriate action.
6. Update state and register subsequent events.
7. Repeat.

This model is commonly called readiness-based I/O. It lets a single thread manage many sockets, though the application must still handle connection state, buffers, timeouts, and errors.

## 2. How Does Readiness Differ from Completion?

This is the most critical distinction when learning `select`, `poll`, `epoll`, and `kqueue`.

**Readiness notification** reports that an I/O operation can proceed without blocking at the time of notification. For example:

- Readable socket: data is present, EOF can be read, or an error needs handling.
- Writable socket: the kernel can currently accept additional outgoing data; this does not guarantee the entire application buffer will be sent immediately.
- Readable listening socket: a new connection is waiting to be `accept()`ed.

**Completion notification** reports that an asynchronous I/O operation has finished. The program receives the outcome of a previously submitted operation, such as the number of bytes read or written.

| Property | Readiness API | Completion API |
|---|---|---|
| Event meaning | An I/O operation can be attempted | An I/O operation has finished |
| Examples | `select`, `poll`, `epoll`, `kqueue` | I/O completion ports (IOCP), many async APIs |
| After event | Application still calls `recv()`/`send()` | Application retrieves completion result |
| Processable data | May be partial; must check syscall result | Per reported completion result |

Do not treat `epoll` as a completion API. When `epoll_wait()` returns `EPOLLIN`, the program still has to call `recv()` to fetch bytes. If it handles the notification without reading from the socket, data remains in the kernel buffer and the event may keep firing.

## 3. Event Types Typically Monitored

For a TCP socket, an event loop typically monitors:

- **Readable:** data is available to read, the peer closed its sending side, or an error state needs handling.
- **Writable:** the socket can accept additional outgoing data into the kernel without blocking.
- **Hangup/peer shutdown:** the connection closed or the peer closed one direction.
- **Error:** a socket error needs querying and handling.
- **Accept readiness:** a listening socket has a pending connection.

For a UDP socket:

- Readable means at least one datagram is waiting to be received or a status needs handling.
- Writable means the socket can send additional datagrams at that moment.
- A datagram remains a discrete unit; the event loop does not turn UDP into a byte stream.

Writable readiness fires continuously whenever the socket has free space in its send buffer. Therefore, do not always monitor writable on every socket if the application has no data to send; the event loop may wake up excessively. A common pattern is registering writable only while data remains in the application's send queue.

## 4. Select: Descriptor Sets and Waiting for Readiness

`select()` is a long-standing interface for waiting on multiple descriptors. The application passes sets of descriptors to monitor for reading, writing, and errors, along with a timeout. When the function returns, the sets are modified to leave only ready descriptors.

Conceptual flow:

~~~text
Prepare read_set / write_set / error_set
                |
                v
          select(...)
                |
        +-------+--------+
        |                |
     timeout          events ready
        |                |
        v                v
      repeat       check each fd
                         |
                         v
                   recv/send/accept
~~~

Abbreviated C example:

~~~c
fd_set read_set;
FD_ZERO(&read_set);
FD_SET(listener_fd, &read_set);

struct timeval timeout;
timeout.tv_sec = 1;
timeout.tv_usec = 0;

int ready = select(listener_fd + 1,
                   &read_set, NULL, NULL, &timeout);
if (ready > 0 && FD_ISSET(listener_fd, &read_set)) {
    int client_fd = accept(listener_fd, NULL, NULL);
    /* Register client_fd in the next loop iteration. */
}
~~~

This is an illustrative POSIX snippet. Production code must handle `EINTR`, error returns, valid descriptor bounds, and reinitializing the sets before every call.

Key characteristics to remember:

- Descriptor sets must usually be recreated or copied before each `select()` call, since the function mutates them to reflect readiness.
- On many implementations, `fd_set` has a descriptor count limit (`FD_SETSIZE`) and the highest descriptor number may be bounded. Details vary by platform.
- `select()` typically scans the descriptor sets to locate ready sockets; cost grows with the number of monitored descriptors.
- The timeout may be modified by the call on some systems, so reinitialize it before the next call.

`select()` remains useful for small programs, small socket sets, or when a ubiquitous interface is needed. For large socket counts, limits and scanning costs can become problematic.

## 5. Poll: Descriptor Array and Events of Interest

`poll()` monitors descriptors via an array of `struct pollfd`. Each element holds the descriptor, events to monitor, and actual events returned.

Primary fields:

- `fd`: descriptor to monitor.
- `events`: events the application cares about, such as `POLLIN` or `POLLOUT`.
- `revents`: events that occurred, populated by `poll()`.

Example:

~~~c
struct pollfd fds[2];

fds[0].fd = listener_fd;
fds[0].events = POLLIN;
fds[0].revents = 0;

fds[1].fd = client_fd;
fds[1].events = POLLIN;
fds[1].revents = 0;

int ready = poll(fds, 2, 1000); /* timeout in ms */
if (ready > 0) {
    if (fds[0].revents & POLLIN) {
        /* Connection waiting to accept(). */
    }
    if (fds[1].revents & POLLIN) {
        /* Can attempt recv() on client_fd. */
    }
}
~~~

Compared with `select()`, `poll()` does not use three bitsets and does not share the same `FD_SETSIZE` limitation in that form. However, in typical usage, every call still passes the descriptor array and the kernel/application must scan the list to find events. When monitoring many descriptors where only a few are ready, scanning the list can be expensive.

Common flags:

| Flag | General meaning |
|---|---|
| `POLLIN` | Data can be read or a readable state needs handling |
| `POLLOUT` | Additional data can be written |
| `POLLERR` | Error condition on descriptor |
| `POLLHUP` | Hangup/remote end closed per reported state |
| `POLLNVAL` | Invalid descriptor |
| `POLLPRI` | Priority/out-of-band data depending on descriptor type |

`POLLERR`, `POLLHUP`, and `POLLNVAL` may be returned in `revents` even when not requested in `events`. Applications should inspect these flags rather than checking only `POLLIN`.

## 6. Epoll: Linux Kernel-Maintained Event Monitoring

`epoll` is a Linux interface designed to manage large numbers of descriptors. The application creates an epoll instance, registers or updates descriptors via `epoll_ctl()`, and waits for events via `epoll_wait()`.

Three primary operations:

- `epoll_create1()`: creates an epoll instance.
- `epoll_ctl()`: adds (`EPOLL_CTL_ADD`), modifies (`EPOLL_CTL_MOD`), or deletes (`EPOLL_CTL_DEL`) monitored descriptors.
- `epoll_wait()`: waits for and retrieves a list of ready events.

~~~text
             epoll instance
             +-------------+
             | interest set| <--- epoll_ctl(ADD/MOD/DEL)
             +-------------+
                    |
                 kernel
                    |
             ready event list
                    |
                    v
              epoll_wait()
                    |
                    v
             app processes fds
~~~

The conceptual difference is that the application does not resend the entire descriptor list on every wait. The interest set is registered and maintained in the kernel; `epoll_wait()` returns only ready events. This generally suits Linux servers managing large numbers of connections, especially when only a small fraction of sockets are active at any instant.

Conceptual example:

~~~c
int epfd = epoll_create1(EPOLL_CLOEXEC);

struct epoll_event ev;
ev.events = EPOLLIN;
ev.data.fd = listener_fd;
epoll_ctl(epfd, EPOLL_CTL_ADD, listener_fd, &ev);

struct epoll_event ready[128];
int n = epoll_wait(epfd, ready, 128, 1000);
for (int i = 0; i < n; i++) {
    int fd = ready[i].data.fd;
    if (ready[i].events & EPOLLIN) {
        /* Handle read/accept appropriate for fd. */
    }
}
~~~

This is an illustrative skeleton, not a complete server. Real applications must handle syscall errors, close descriptors, update the interest set, and manage connection state.

`epoll` does not automatically make an application fast if per-event processing is heavy. A long-blocking callback can delay every other socket in the same event loop. Keep callbacks short, use nonblocking I/O, and offload CPU-heavy or blocking tasks to appropriate workers.

## 7. Level-Triggered and Edge-Triggered

`epoll` supports two readiness notification modes commonly known as level-triggered (LT) and edge-triggered (ET).

### Level-Triggered (LT)

In LT mode, as long as the readiness condition remains true, the API keeps reporting the event. For instance, if a socket still has unread data, `EPOLLIN` can continue appearing in subsequent `epoll_wait()` calls.

~~~text
Socket still has data
       |
       v
EPOLLIN reported
       |
App reads partially
       |
       v
Socket still has data
       |
       v
EPOLLIN keeps getting reported
~~~

LT is easier to use because the application can read partially and continue receiving notifications while data remains. However, if the application ignores an event, it may be woken repeatedly for the same readiness condition.

### Edge-Triggered (ET)

In ET mode, notifications focus on readiness state transitions. When a socket transitions from not ready to ready, the application receives one notification. If it reads only part of the data and stops, the socket may still hold data, yet no new edge occurs to notify it again as the application might expect.

Thus, with ET, the standard rule is:

1. Configure the socket in nonblocking mode.
2. Upon receiving `EPOLLIN`, read in a loop until `recv()` returns `EAGAIN` or `EWOULDBLOCK`.
3. Upon receiving `EPOLLOUT`, write pending data until finished or `send()` returns `EAGAIN`/`EWOULDBLOCK`.
4. If an operation is interrupted by `EINTR`, handle and continue appropriately.

~~~c
for (;;) {
    ssize_t n = recv(fd, buffer, sizeof(buffer), 0);
    if (n > 0) {
        process_bytes(buffer, (size_t)n);
        continue;
    }
    if (n == 0) {
        /* Peer closed sending side cleanly. */
        close_connection(fd);
        break;
    }
    if (errno == EINTR) {
        continue;
    }
    if (errno == EAGAIN || errno == EWOULDBLOCK) {
        /* Drained all currently available data. */
        break;
    }
    /* Handle other socket error. */
    close_connection(fd);
    break;
}
~~~

Using ET while reading only once and returning to wait can leave unread data in the socket until a new event arrives. This is a common bug leading to connections appearing stalled.

LT and ET do not change TCP or UDP semantics. They only change how the event API notifies the application of readiness.

## 8. Kqueue: Event Queue on BSD and macOS

`kqueue` is an event notification mechanism available on BSD systems and macOS. An application creates a queue with `kqueue()`, registers changes with `kevent()`, and waits for events from that queue.

Unlike models focused solely on descriptors, kqueue uses filters to monitor multiple kinds of event sources:

- `EVFILT_READ`: read readiness on sockets or supported descriptors.
- `EVFILT_WRITE`: write readiness.
- `EVFILT_TIMER`: timers.
- `EVFILT_SIGNAL`: signals.
- `EVFILT_VNODE`: certain file changes.
- `EVFILT_PROC`: process events on supported systems.

An event is represented by `struct kevent`, which can carry an identifier, filter, flags, fflags, data, and a user pointer. Exact usage details depend on the OS and filter type.

~~~text
Application
   |
   +-- kevent(change list): register EVFILT_READ/WRITE
   |
   v
kqueue in kernel
   |
   +-- socket readiness
   +-- timer
   +-- signal
   +-- vnode/process event
   |
   v
kevent(event list): retrieve occurred events
~~~

For sockets, `EVFILT_READ` indicates readable data or a readable state to handle. `EVFILT_WRITE` indicates writability. Kqueue provides flags such as `EV_ADD`, `EV_DELETE`, `EV_ENABLE`, `EV_DISABLE`, `EV_CLEAR`, and `EV_EOF`.

`EV_CLEAR` produces clear/edge-like notification behavior: once the event is returned, the state is cleared according to filter rules. The application must process readiness thoroughly, typically by using nonblocking I/O and reading/writing until no further progress is possible. Do not assume every detail of `EV_CLEAR` matches `EPOLLET` identically; consult the platform's filter documentation.

Kqueue is commonly used in network servers on BSD/macOS and cross-platform event loop libraries. It provides a unified model for monitoring sockets alongside other event sources.

## 9. Comparing select, poll, epoll, and kqueue

| API | Typical platform | Registration style | Conceptual characteristics | Notes |
|---|---|---|---|---|
| `select` | POSIX, Winsock has its own variant | Pass descriptor sets on every wait | Long-standing, simple interface | Set limits on many platforms; requires rebuilding sets |
| `poll` | POSIX | Pass `pollfd` array on every wait | Avoids `fd_set` bitsets | List scanning can be costly for large fd counts |
| `epoll` | Linux | Register interest set once, update on change | Returns readiness list from kernel | Supports LT/ET; requires proper nonblocking and draining |
| `kqueue` | BSD, macOS | Register filter/change list | Event queue for sockets and other sources | Filter/flag details vary across systems |

There is no rule that `epoll` or `kqueue` is always faster under every workload. Performance also depends on socket count, ready-socket ratio, number of events returned, application processing, syscalls, memory, and event loop structure.

With a few sockets, the difference may be negligible. With tens of thousands of sockets and sparse activity, APIs that retain an interest set and return only ready events avoid scanning the entire list on every iteration. Even so, benchmark with realistic workloads.

## 10. TCP Listening Sockets and Accept Readiness

A listening socket is registered to monitor readability. When a new connection sits in the accept queue, the event API reports the socket as readable. The application calls `accept()` to retrieve the new socket representing the established connection.

~~~text
Client sends SYN / completes handshake
               |
               v
      Listening socket has pending connection
               |
               v
         Read readiness
               |
               v
             accept()
               |
               v
        New connected socket
               |
               v
 Register new socket with event loop
~~~

Readiness on a listening socket does not mean application data has arrived. It means `accept()` can be called to retrieve a pending connection. With a nonblocking listener, loop `accept()` until no pending connections remain and the syscall returns `EAGAIN`/`EWOULDBLOCK`, especially when using edge-triggered notifications.

If an application accepts only one connection and waits for a new event under ET, other connections already sitting in the queue may not be dequeued promptly. This grows the backlog even though the event loop already received the notification.

## 11. Reading and Writing Sockets in an Event Loop

### Reading TCP

When a TCP socket reports readable, `recv()` may:

- Return a positive byte count: data is present; may be smaller than the requested buffer.
- Return 0: the peer closed its sending direction cleanly (EOF).
- Return `EAGAIN`/`EWOULDBLOCK`: no more data currently available on a nonblocking socket.
- Return another error: handle per error code.

Because TCP is a byte stream, one `recv()` does not equal one message. The application must feed bytes into a parser/framing buffer and process a message only once complete data per the format has arrived.

### Reading UDP

With UDP, one `recvfrom()`/`recvmsg()` retrieves one datagram. The event loop must preserve datagram boundaries and check for truncation if the buffer is too small. Do not append the end of one datagram to the next datagram as when accumulating a byte stream.

### Writing Sockets

Writable readiness only indicates additional data can be written. `send()` may write fewer bytes than requested or return `EAGAIN`. The application must keep unsent bytes in its own queue and resume when the socket becomes writable again.

A common handling pattern:

1. If the application's send queue has data, attempt `send()`.
2. If all data is written, unregister writable interest if nothing else needs sending.
3. If partially written, keep the remainder and continue on the next writable event.
4. If `EAGAIN`, keep the data and wait for the event.
5. If a fatal error occurs, close or recover the connection per policy.

Keeping writable registered continuously can keep the event loop busy because sockets are typically writable whenever the send buffer has room. Only monitor writable when outgoing data is actually queued.

## 12. Nonblocking I/O and the Event Loop

Readiness APIs are usually paired with nonblocking sockets. This protects the event loop from blocking if conditions change between receiving an event and invoking the syscall.

Example:

1. The event API reports a socket as readable.
2. Another thread reads all the data before the current callback calls `recv()`.
3. If the socket is blocking, `recv()` can hang indefinitely despite the event just firing.
4. If the socket is nonblocking, `recv()` returns `EAGAIN` and the event loop moves on to other sockets.

A readiness condition changing before the operation executes is a form of race between notification and syscall. Nonblocking I/O handles this safely by treating `EAGAIN` as a normal state.

Do not think of nonblocking as "zero latency." A nonblocking syscall can still perform kernel work and return errors; it simply does not wait for data or buffer space in a blocking manner.

## 13. Common Event Loop Design Mistakes

- **Using blocking sockets in callbacks:** one slow socket can stall the entire event loop.
- **Ignoring partial reads/writes:** TCP can return partial bytes; `send()` can also write partially.
- **Ignoring EOF:** `recv()` returning 0 on TCP must be handled as peer send-side closure, not empty data.
- **Failing to handle `EAGAIN`:** this is a normal nonblocking I/O outcome when no immediate progress is possible.
- **ET without draining:** reading or accepting partially and waiting for the next edge can stall socket processing.
- **Always registering writable:** the event loop may get woken continuously even with nothing to send.
- **Ignoring hangup/error:** checking only readable/writable can miss close or error conditions.
- **Closing an fd without updating the event set:** can cause stale events, descriptor reuse bugs, or state management errors.
- **A single callback doing too much work:** other sockets are delayed even when ready.
- **Unbounded application queues:** a slow peer can cause memory to grow without limit.

## 14. Portability: Choosing APIs by Operating System

`select` and `poll` are available on many Unix-like systems, though structure details and limits can differ. `epoll` is a Linux interface. `kqueue` is common on BSD and macOS.

Windows Winsock has `select()` with its own `fd_set` type. It is not a strict clone of POSIX `select`: descriptor sets and socket handling follow Winsock definitions. Windows also provides I/O Completion Ports (IOCP), a completion-based model suited to high-concurrency servers; IOCP is not simply `epoll` under a different name.

When writing a cross-platform library, you can:

- Use an event loop abstraction like libevent, libuv, or a suitable networking framework.
- Decouple application logic from the OS backend.
- Define event semantics clearly within the abstraction: readable, writable, closed, error.
- Separately test LT/ET, EOF, partial writes, socket close, and timeouts on each platform.
- Never assume every backend has identical flags or performance characteristics.

Abstractions reduce OS branching, but do not erase semantic differences. Understand the underlying backend to avoid misuse, especially when relying on edge-triggered behavior or high performance.

## 15. Diagnostic Workflow for Unprocessed Sockets

When a connection reaches the host yet the application responds slowly, inspect layer by layer:

1. **Does the socket exist?** Confirm the listener or connected socket is open and bound to the right address/port.
2. **Are events registered?** Check `select` sets, `pollfd.events`, epoll interest set, or kqueue filters.
3. **Is the API reporting readiness?** Log wait start/end timestamps and returned event lists.
4. **Is the callback executing syscalls?** Check how many bytes `accept`, `recv`, or `send` returns along with errno/WSA error.
5. **Is the socket nonblocking?** If using an event loop, check whether any operation is blocking.
6. **Is partial I/O handled?** Verify unread/unsent data is retained properly.
7. **Is draining done properly?** With ET, verify reading/accepting loops until `EAGAIN`.
8. **Are queues or callbacks backed up?** Measure send/receive queue lengths, callback duration, and CPU.
9. **Are there hangup/error conditions?** Handle EOF, resets, timeouts, and error flags.
10. **Correlate with packet captures:** distinguish packets never reaching the host, reaching the kernel but unread, and received by the app yet processed slowly.

Packet captures show activity on the network interface, but do not prove the event loop received a callback or the application called `recv()`. Combine network captures with syscall logs, metrics, and socket state.

## 16. When to Choose Each API?

| Scenario | API to consider | Reason |
|---|---|---|
| Small utility, few sockets, broad portability | `select` | Simple, widely available across platforms |
| Unix-like app with moderate socket list | `poll` | Clear descriptor array, avoids fd_set |
| Linux server with many concurrent connections | `epoll` | Interest set stored in kernel, returns ready event list |
| BSD/macOS server needing sockets and diverse events | `kqueue` | Filters for sockets, timers, signals, and other sources |
| Windows high-concurrency async I/O app | IOCP or suitable framework | Windows completion-based model |

These are starting guidelines. Measure on the target system rather than choosing an API purely by socket count. An event loop with blocking callbacks or an inefficient parser will still be slow regardless of backend.

## 17. Common Misconceptions

- **Readiness is not completion.** `EPOLLIN` signals readability; the application still has to call `recv()`.
- **Writable does not mean the whole buffer will be sent.** `send()` may write partially or return `EAGAIN`.
- **TCP readable is not equivalent to one complete message.** TCP is a byte stream; applications must handle framing.
- **UDP readable means a datagram is ready.** Each receive preserves datagram boundaries and must handle truncation.
- **LT and ET are event notification modes, not TCP/UDP reliability modes.**
- **ET requires draining to `EAGAIN` in the standard pattern.** Stopping early can leave remaining data without a new edge.
- **`epoll` and `kqueue` are not completion APIs.** They notify readiness per their respective models.
- **`select` and `poll` do not manage application state.** The program must still track buffers, timeouts, and socket lifecycles.
- **IOCP is not the same as `select`/`epoll`.** IOCP reports completion of asynchronous I/O.
- **Do not keep writable permanently registered.** Monitor it only when data is queued to send to avoid busy spinning the event loop.

## Self-Check

1. `epoll_wait()` returns `EPOLLIN` for a TCP socket. What does that prove, and what must the application still do?
2. Why can a single `recv()` on TCP return fewer bytes than the application wants?
3. In edge-triggered mode, why is it necessary to read in a loop until `EAGAIN`?
4. What is the main conceptual difference between readiness notification and completion notification?
5. Why should writable only be registered on a socket when there is data to send?
6. A listening socket reports readable. Which operation should the application perform?
7. Why won't `SO_RCVBUF` or a fast event API by itself fix a long-blocking callback?

**Suggested Answers:** (1) The socket has readable data or state processable without blocking at notification time; the application still must call `recv()` and handle the result. (2) TCP is a byte stream; data can arrive in pieces and one syscall only returns currently available bytes. (3) ET reports state transitions; if data remains and the app stops early, there may be no new edge to wake it. (4) Readiness indicates an operation can proceed; completion reports an asynchronous operation has finished. (5) A socket is normally writable whenever its send buffer has room; keeping it registered causes repeated wakeups even with no data to send. (6) Call `accept()` to retrieve the pending connection, then register the new socket with the event loop. (7) Event APIs only signal readiness; a slow callback still occupies the event loop thread and delays other sockets.
