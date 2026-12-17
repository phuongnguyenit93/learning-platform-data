# Readiness Is Different from Completion

In an event-driven I/O model, applications usually do not wait synchronously for each socket operation to finish. Instead, the application registers interest in events such as a socket becoming readable or writable, and processes them when the operating system notifies it of that state. This approach is called **readiness**.

Readiness is not synonymous with **completion**. A readable event indicates that a read operation is likely to make progress without waiting indefinitely; it does not say that the entire message has arrived. A writable event indicates that the socket can accept additional data from the application; it does not prove that the data has been transmitted to the remote machine. With TCP, the application must still handle partial reads/writes and track stream state. With UDP, each receive normally retrieves one separate datagram, yet readiness still does not confirm that the remote application processed the datagram.

This lesson explains the meaning of readiness and completion, how select, poll, epoll, and event loops work, and key differences to watch for when working with TCP and UDP sockets.

## Objectives

After this lesson, you will be able to:

- Distinguish socket readable/writable notifications from the completion of an I/O operation.
- Explain why readiness is only a signal that I/O can make progress.
- Handle partial reads, partial writes, EAGAIN/EWOULDBLOCK, and EOF on TCP.
- Understand UDP socket readiness and how to receive a complete datagram.
- Describe level-triggered and edge-triggered event notifications.
- Design a non-blocking event loop using selectors in Python.
- Distinguish local I/O completion from remote application processing acknowledgment.

## 1. What Is Readiness?

A socket in non-blocking mode allows I/O calls to return immediately even when the operation cannot currently finish. Rather than blocking inside recv() or send(), the application can register with the operating system to be notified when the socket becomes readable or writable.

Two common states:

- **Readable:** a read operation can return data, EOF, or an error without waiting indefinitely for new data.
- **Writable:** a write operation is capable of accepting at least some data without waiting for the send buffer to free up.

The term "ready" describes an I/O call's ability to make progress at the moment it is checked. It is not a promise that the operation will fulfill the entire request. State can change between the moment the operating system emits the event and the moment the application calls recv() or send().

For example, a TCP socket reports readable because 200 bytes are in the receive buffer. The application requests 4,096 bytes. recv() may return only 200 bytes; the application must continue waiting for another event to read the next part.

Similarly, a socket reports writable, yet the send buffer only has room for part of the data. send() may write only a fraction of the requested bytes. The application must retain the unsent portion and try again when the socket becomes ready next time.

## 2. How Does Readiness Differ from Completion?

Readiness and completion serve two distinct asynchronous models.

| Characteristic | Readiness notification | Completion notification |
|---|---|---|
| What the OS notifies | The socket is capable of performing a type of I/O. | A previously submitted I/O operation has completed per API semantics. |
| When the app performs I/O | Typically after receiving the event. | Typically beforehand; the app submits the operation and waits for the result. |
| Result to handle | recv()/send() may make partial progress, return EAGAIN, or report an error. | Result reports byte count, status, or error of the submitted operation. |
| Example APIs | select(), poll(), epoll, kqueue, selectors | Windows I/O Completion Ports (IOCP), overlapped I/O, io_uring completion queue |
| What the app must do | Perform non-blocking I/O and update registration state. | Harvest completions, inspect results, and submit the next operation if needed. |

In the readiness model, the operating system reports "the socket is readable"; the application calls recv() itself. In the completion model, the application submits an asynchronous read request; later, the operating system reports "this read request has completed" along with the result.

Completion of a socket operation still describes only I/O on the local machine per the API contract. For example, completion of a send operation is not a business-level acknowledgment from the remote server. If the application needs to know the server processed a request, it needs an application-layer response.

## 3. Readable and Writable on TCP

TCP is a byte stream. Boundaries between send() calls at the sender are not preserved at the receiver. A readiness event therefore does not correspond to a complete application message.

### TCP Readable

A TCP socket can report readable when:

- At least some data has arrived and can be read.
- The peer has closed its sending stream; recv() returns 0 bytes to signal EOF once remaining data has been read.
- There is a pending error causing the read operation to return an error.

For example, the sender calls send() three times with bytes ABC, DEF, GHI. The receiver may read AB, then CDEFG, then HI, or some other split. The application needs protocol-level framing, such as a length field, delimiter, or headered frame, to identify message boundaries.

Do not assume one readable event corresponds to an entire request. After a partial read, the application must retain incomplete frame data and wait for subsequent bytes.

### TCP Writable

A TCP socket typically reports writable when the send buffer has enough room to accept at least some data. It does not mean the entire application buffer will be sent in one call.

For example, the application wants to send 10,000 bytes, but the socket only accepts 2,048 bytes. send() returns 2,048. The application must retain the remaining 7,952 bytes and register interest in writable to continue sending.

Register interest in writable only when there is actually data to send. A socket is frequently writable; if an event loop monitors writable continuously even when the send queue is empty, CPU cycles can be wasted handling useless events.

### Application-Layer Head-of-Line Example

Suppose an application protocol uses a 4-byte header containing payload length. TCP readable may fire when only 2 header bytes have arrived. The application does not know the full length yet, so it stores those 2 bytes in a buffer and waits. Once the full header arrives, the application reads the length, then continues waiting until enough payload arrives. Readiness only indicates more bytes can be read; the application's parser decides when a frame is complete.

## 4. Readable and Writable on UDP

UDP preserves datagram boundaries. When a UDP socket reports readable, the application can call recvfrom() or recvmsg() to retrieve a pending datagram. A typical receive fetches one datagram; it does not merge bytes from multiple datagrams into a stream like TCP.

Points to note:

- If the receive buffer is smaller than the datagram, excess data may be truncated. Use an appropriately sized buffer or an API capable of reporting the truncation flag when detection is needed.
- A UDP datagram with a 0-byte payload is valid. With UDP, recvfrom() returning an empty payload can mean an empty datagram was received, not EOF as in TCP.
- Multiple datagrams may be queued. An event loop can receive multiple datagrams in one processing pass to reduce context-switching overhead, but must bound the work so other sockets are not starved.
- Readable does not guarantee the datagram came from the expected peer; the application must verify the source address and authenticate messages per security requirements.

A UDP socket reports writable when the operating system can accept an outgoing datagram. This does not guarantee the datagram reaches its destination. A single sendto() may fail due to a full send buffer, a datagram exceeding size limits, or other local errors. With standard UDP, a datagram is the unit of transmission; do not handle a partial send result as if continuing the rest of a TCP byte stream.

## 5. Non-Blocking I/O and EAGAIN

Readiness APIs are commonly paired with non-blocking sockets. In this mode, I/O calls do not wait for data or buffer space to become available.

On Unix-like systems, if a socket cannot read or write without blocking, the call may return EAGAIN or EWOULDBLOCK. This is not necessarily a connection failure. It means no progress can be made right now; the application should return to the event loop and wait for the next readiness event.

An event handler needs to distinguish:

| Outcome | How to handle |
|---|---|
| recv() returns positive byte count | Store or process the newly read bytes. |
| recv() returns 0 on TCP stream | EOF: the peer closed its sending direction after remaining data was read. |
| recv() returns EAGAIN/EWOULDBLOCK | No more data currently available to read; wait for next event. |
| send() returns positive count less than requested | Record sent portion; keep remainder in queue. |
| send() returns EAGAIN/EWOULDBLOCK | Buffer cannot accept more right now; wait for writable. |
| Call returns another error | Handle by error type; may need to close socket or report error to app. |

A readiness event can become stale before the application handles it. For instance, another callback already read all the data, or another operation filled the send buffer. Therefore, even after receiving readiness, non-blocking calls must still handle EAGAIN.

Do not use blocking operations inside an event loop callback. A single blocking socket can stall the entire event loop waiting on one slow socket, starving all other connections.

## 6. Level-Triggered and Edge-Triggered

Some readiness APIs provide two primary notification modes.

**Level-triggered (LT):** the operating system continues reporting an event as long as the readiness condition remains true. For instance, if a socket still has unread data, the next wait continues reporting readable. This is the common default behavior for select(), poll(), and epoll unless edge-triggered is enabled.

**Edge-triggered (ET):** the operating system notifies when the state transitions from not ready to ready. With epoll, this can be enabled with EPOLLET. The application must read or write until the operation returns EAGAIN/EWOULDBLOCK; if it reads only partially and goes back to waiting, remaining data may not produce a new edge and the application can stall.

Comparison:

| Characteristic | Level-triggered | Edge-triggered |
|---|---|---|
| When notified | While the readiness condition exists. | When a state transition into readiness occurs. |
| If only part of data is read | Subsequent waits typically continue reporting readable. | There may be no new edge; must read until EAGAIN. |
| Complexity | Easier to implement and verify. | Requires careful socket draining management. |
| Usage | Suitable for many typical event-driven applications. | Can reduce notification counts under heavy load when implemented correctly. |

With edge-triggered mode, the practical rule is:

~~~text
on_readable(socket):
    while true:
        data = recv_nonblocking(socket)

        if data:
            append_to_protocol_buffer(data)
            continue

        if result == EAGAIN:
            break

        if result == EOF:
            close_or_finish_read_side()
            break

        handle_error()
~~~

Do not treat an ET event as a single read. Keep reading until the kernel reports that no more readable data is currently available.

## 7. Common Readiness APIs

| API | Characteristics |
|---|---|
| select() | Waits on sets of read, write, and exception descriptors; has descriptor-set size limits on some platforms. |
| poll() | Takes a list of descriptors and events of interest; avoids select's fixed bitset. |
| epoll | Linux API for many descriptors, supporting LT and ET. |
| kqueue | Event notification mechanism on BSD and macOS, tracking sockets and many other event sources. |
| selectors | Python module providing a unified interface that chooses an appropriate platform backend. |

Applications should pick an API suited to their deployment environment. select() is easy to understand, though it may not suit large socket counts. epoll and kqueue are designed to manage many events more efficiently on their respective platforms. Python's selectors keeps application code from depending directly on a specific backend.

## 8. Non-Blocking TCP Event Loop Example in Python

The example below is a simple TCP echo server. It uses selectors to receive readable/writable notifications, maintains a queue of bytes to send, and registers writable only when outgoing data is pending.

~~~python
import selectors
import socket

selector = selectors.DefaultSelector()

listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
listener.bind(("127.0.0.1", 9000))
listener.listen()
listener.setblocking(False)

selector.register(listener, selectors.EVENT_READ, data=None)

def accept_clients(server_socket):
    while True:
        try:
            conn, address = server_socket.accept()
        except BlockingIOError:
            break

        conn.setblocking(False)
        state = {
            "address": address,
            "outgoing": bytearray()
        }
        selector.register(conn, selectors.EVENT_READ, data=state)

def close_client(conn):
    try:
        selector.unregister(conn)
    except Exception:
        pass
    conn.close()

def service_client(conn, state, mask):
    if mask & selectors.EVENT_READ:
        try:
            data = conn.recv(4096)
        except BlockingIOError:
            data = None
        except ConnectionResetError:
            close_client(conn)
            return

        if data == b"":
            close_client(conn)
            return

        if data:
            state["outgoing"].extend(data)

    if mask & selectors.EVENT_WRITE and state["outgoing"]:
        try:
            sent = conn.send(state["outgoing"])
        except BlockingIOError:
            sent = 0
        except ConnectionResetError:
            close_client(conn)
            return

        if sent:
            del state["outgoing"][:sent]

    events = selectors.EVENT_READ
    if state["outgoing"]:
        events |= selectors.EVENT_WRITE

    selector.modify(conn, events, data=state)

try:
    while True:
        for key, mask in selector.select(timeout=None):
            if key.data is None:
                accept_clients(key.fileobj)
            else:
                service_client(key.fileobj, key.data, mask)
finally:
    selector.close()
    listener.close()
~~~

In this example:

- The non-blocking listener reports readable when connections are waiting in the accept queue.
- accept() is called in a loop until no waiting connections remain and BlockingIOError is raised.
- Each client has an outgoing buffer holding unsent echo data.
- send() may transmit fewer bytes than in the buffer; sent bytes are deleted and the rest are kept.
- The socket tracks EVENT_WRITE only when the send buffer still has data.
- recv() returning b"" on the TCP stream signals EOF; the server closes the socket after handling end-of-read state.

This is a foundational example for a simple connection. Production applications need buffer size limits, selector registration error handling, timeouts, two-way shutdown, and backpressure policies. If a client sends data faster than the server can send it back, the outgoing buffer can grow unboundedly; it must be bounded and reading paused when thresholds are reached.

## 9. Non-Blocking connect() and Writable

When calling connect() on a non-blocking TCP socket, the connection usually does not complete immediately. On Unix-like systems, the call may return EINPROGRESS. The application waits for the socket to become writable or error-ready, then inspects the outcome with getsockopt(SOL_SOCKET, SO_ERROR).

Writable in this situation indicates that the connection process now has a result ready to inspect. It does not by itself confirm the connection succeeded. If SO_ERROR is 0, the connection succeeded; if non-zero, it is a connection error to handle.

Conceptual flow:

~~~text
non-blocking socket
       |
       | connect()
       v
EINPROGRESS
       |
       | wait for writable / error
       v
getsockopt(SO_ERROR)
       |
       +---- 0 ------> connection succeeded
       |
       +---- non-0 --> handle connection error
~~~

Errors must be checked according to the specific API and operating system. Do not immediately send data upon seeing writable while skipping the SO_ERROR check.

## 10. Completion APIs: Submit First, Receive Result Later

In the completion model, the application submits an asynchronous I/O operation, such as requesting to read into a buffer or send a memory region. Afterward, the application continues doing other work. When the operation finishes, the operating system places a completion event onto a completion queue or invokes a callback.

Examples of mechanisms:

- Windows overlapped I/O paired with I/O Completion Ports (IOCP).
- Linux io_uring, where the application submits submission queue entries and reads results from completion queue entries.
- High-level asynchronous APIs featuring callbacks or futures representing I/O outcomes.

Completion typically provides the number of bytes processed or an error code. With TCP, a read operation may complete with fewer bytes than the requested buffer; the application still must issue follow-up calls if a complete frame is needed. With a send operation, completion reports the local I/O outcome per the API, not whether the peer processed the message.

For UDP, completion of a send/receive operation corresponds to one datagram operation per the API. The application must still check size, peer address, and errors; completion is not a remote UDP ACK.

## 11. Common Misconceptions

- **Readable means an entire complete message is present.** False; TCP may have only part of a header or payload.
- **Writable means the entire send buffer will be accepted.** False; send() can write partially.
- **Writable means data has reached the receiving host.** False; it only describes local write capability.
- **A readiness event is a completion event.** False; readiness lets the app attempt I/O, while completion reports a submitted operation finished.
- **After a readable event, recv() only needs to be called once.** Not true in every model; edge-triggered requires draining until EAGAIN.
- **EAGAIN is a connection error.** False; on non-blocking sockets, it usually just signals no immediate progress is possible.
- **recv() returning 0 is always EOF.** False; on UDP, it can be an empty-payload datagram.
- **Non-blocking TCP connect reporting writable means the connection succeeded.** Insufficient; SO_ERROR must be checked.
- **Completion of a send proves the server processed the request.** False; application-layer acknowledgment is required.

## Conclusion

Readiness signals that a socket can make progress on a type of I/O; completion reports the outcome of a submitted I/O operation. With TCP, applications must handle partial reads/writes, framing, EOF, and EAGAIN. With UDP, readiness generally signals that a datagram is ready to receive or the socket can accept an outgoing datagram; datagram boundaries remain preserved and there is no automatic delivery confirmation. Understanding both models clearly helps build non-blocking event loops, avoid dropped data, and avoid mistaking local I/O readiness for remote message processing.
