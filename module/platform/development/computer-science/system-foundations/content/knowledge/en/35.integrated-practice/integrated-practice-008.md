# Building Socket Communication with Partial Reads, Partial Writes, and Backpressure

Sockets provide endpoints for two processes to exchange data over a network or on the same machine. When using TCP, an application works with an ordered byte stream. TCP does not preserve boundaries between the sender's `send()` calls and the receiver's `recv()` calls. One send may be received across multiple reads; multiple sends may also be returned in a single read.

Therefore, network programs must define their own message framing, handle partial reads/writes, and manage buffers. When data production outpaces the receiver's processing speed, queued data can accumulate in memory. **Backpressure** is the mechanism that slows or pauses the data producer so queues do not grow without bound.

This lesson builds a length-prefixed TCP protocol, implements accurate read/write loops, and then extends to non-blocking sockets and an event loop. Learners combine knowledge of buffers, byte order, processes, threads, synchronization, timeouts, TCP flow control, and resource limits to build a service resilient to slow or misbehaving clients.

## 1. A Socket Is a Communication Endpoint

A socket is an abstraction provided by the operating system. Applications use a file descriptor or socket handle to send and receive data; the kernel manages connection state, buffers, transport protocols, and network interface interaction.

A TCP connection is typically identified by a 4-tuple of addresses:

    (source IP, source port, destination IP, destination port)

The connection is also associated with the TCP protocol. A server can listen on one address/port and accept many client connections; each accepted connection gets its own socket.

### 1.1. TCP server lifecycle

    socket()
       |
       v
    setsockopt()       configure options
       |
       v
    bind()             bind local address
       |
       v
    listen()           enter listening state
       |
       v
    accept()           accept new connection
       |
       v
    recv() / send()    exchange bytes
       |
       v
    shutdown() / close()

Clients typically perform:

    socket() -> connect() -> send()/recv() -> close()

`listen()` creates a listening socket; `accept()` returns a new socket representing a specific connection. Never use the listening socket to exchange application data with individual clients.

### 1.2. TCP is a byte stream

TCP guarantees an ordered byte stream and detects loss/corruption via protocol mechanisms. TCP does not provide message boundaries to the application.

Suppose the sender calls:

~~~c
send(fd, "HELLO", 5, 0);
send(fd, "WORLD", 5, 0);
~~~

The receiver might observe:

~~~text
recv() call 1: "HE"
recv() call 2: "LLOWORLD"
~~~

Or:

~~~text
recv() call 1: "HELLOWORLD"
~~~

Or another fragmentation pattern. The application must implement a framing protocol to know where messages begin and end.

### 1.3. TCP does not guarantee the application processed the data

When `send()` returns a positive byte count, that only indicates the kernel accepted those bytes from the application for sending under socket semantics. It does not prove the peer received, parsed, persisted, or executed business logic on them.

To know an application operation completed, the protocol requires an application-level response/acknowledgment. For side-effectful operations, also include a request ID or idempotency key to handle retries safely.

## 2. Why Must Partial Reads and Partial Writes Be Handled?

Socket APIs typically return the number of bytes transferred; they do not promise to transfer the entire buffer in a single call.

### 2.1. Partial read

If an application needs 100 bytes and `recv()` returns 24, those 24 bytes are valid data already read. The application must preserve state and keep reading the remaining 76 bytes.

Causes can include:

- Only part of the data has arrived in the socket receive buffer.
- The kernel returns currently available data instead of waiting for the full buffer.
- A non-blocking socket only has partial data ready at call time.
- A signal or socket state terminates the call early.

### 2.2. Partial write

If an application wants to send 100 bytes and `send()` returns 40, the first 40 bytes have been accepted. The remaining 60 bytes remain the application's responsibility.

Causes can include:

- The socket send buffer only has room for part of the data.
- A non-blocking socket cannot accept more bytes at that instant.
- Buffer limits or resource conditions.
- The call was interrupted or hit a special state.

### 2.3. Never resend from the beginning

If 40 out of 100 bytes were sent successfully, the next call must send from offset 40. Resending all 100 bytes causes the peer to receive duplicate data and corrupts framing.

A useful invariant:

    bytes_sent + bytes_remaining = total_bytes

The offset advances only by the exact number of bytes `send()` actually accepted.

## 3. Building a Framing Protocol

Because TCP is purely a byte stream, both sides must agree on how messages are encoded. Common approaches:

- Fixed-size messages: every message has a fixed length.
- Delimiter-based: terminated by a delimiter character, such as newline.
- Length-prefixed: a header specifies the payload byte length.
- Self-describing formats: formats with their own structural parsing rules.

This lesson uses length-prefixed framing because it clearly illustrates partial reads and size limits.

### 3.1. Message format

Each message consists of:

| Field | Size | Meaning |
|---|---:|---|
| Length | 4 bytes | Payload length, excluding header |
| Payload | 0 to MAX_FRAME_SIZE bytes | UTF-8 text or binary payload per protocol |

The header is an unsigned 32-bit integer in network byte order (big-endian).

Example payload `PING`:

~~~text
00 00 00 04 50 49 4E 47
|-----------| |-------|
 length = 4    "PING"
~~~

Both sides must agree on:

- Byte order of the length field.
- Whether the header includes itself or only the payload.
- Whether empty payloads are allowed.
- Payload encoding.
- Maximum payload limit.
- How errors and connection closure are represented.

### 3.2. Why limit frame size?

If a client sends a huge length value, the server could allocate gigabytes for a single connection. Many clients doing this can exhaust RAM.

The server must validate `length` before allocating or reading payload:

    if length > MAX_FRAME_SIZE:
        reject connection

Never trust a client-supplied length. Limits should align with business needs, RAM, concurrent connection counts, and overall request budgets.

### 3.3. Network byte order conversion

`htonl()` and `ntohl()` convert 32-bit integers between host byte order and network byte order in POSIX-style socket APIs.

~~~c
uint32_t wire_length = htonl(payload_length);
uint32_t host_length = ntohl(wire_length);
~~~

Do not send a raw `uint32_t` assuming every machine shares the same endianness. Protocols must define byte order independently of CPU architecture.

## 4. Reading Exactly N Bytes on a Blocking Socket

On a blocking socket, a `read_exact()` helper can loop until receiving the required bytes, peer disconnect, or an error.

~~~c
#include <errno.h>
#include <stddef.h>
#include <sys/socket.h>

/*
 * Return:
 *   1  received all length bytes
 *   0  EOF before receiving any byte (clean close between frames)
 *  -2  EOF after receiving partial data (truncated frame)
 *  -1  error
 */
int read_exact(int fd, void *buffer, size_t length) {
    unsigned char *p = buffer;
    size_t received = 0;

    while (received < length) {
        ssize_t n = recv(fd, p + received, length - received, 0);

        if (n > 0) {
            received += (size_t)n;
            continue;
        }

        if (n == 0) {
            return received == 0 ? 0 : -2;
        }

        if (errno == EINTR) {
            continue; /* retry after signal */
        }

        return -1;
    }

    return 1;
}
~~~

### 4.1. Why check EINTR?

A system call can be interrupted by a signal before completion. When `errno == EINTR`, applications typically retry if protocol and application state permit.

Do not treat every error as `EINTR`. `ECONNRESET`, `ETIMEDOUT`, `EBADF`, and other errors must be handled according to distinct policies.

### 4.2. EOF mid-header or mid-payload

If the peer closes the connection after the server has read 2 of 4 header bytes, the frame is incomplete. The server must treat this as protocol truncation and close or log an error.

If the peer closes after sending the full header yet only part of the payload, the frame is likewise incomplete.

Only after receiving both full header and full payload should the frame be passed to the business parser.

### 4.3. Reading a zero-length payload

If the protocol allows empty payloads, after reading a header with length 0, the frame is immediately complete. Do not call `read_exact()` with length 0 expecting more bytes; the helper will return success immediately.

## 5. Writing Exactly N Bytes on a Blocking Socket

A `write_all()` helper loops until the entire buffer is accepted or an error occurs.

~~~c
#include <errno.h>
#include <stddef.h>
#include <sys/socket.h>

/*
 * Return:
 *   0  all bytes accepted by kernel
 *  -1  error
 */
int write_all(int fd, const void *buffer, size_t length) {
    const unsigned char *p = buffer;
    size_t sent = 0;

    while (sent < length) {
        ssize_t n = send(fd, p + sent, length - sent, 0);

        if (n > 0) {
            sent += (size_t)n;
            continue;
        }

        if (n < 0 && errno == EINTR) {
            continue;
        }

        if (n == 0) {
            errno = EPIPE;
            return -1;
        }

        return -1;
    }

    return 0;
}
~~~

### 5.1. SIGPIPE and EPIPE

On some POSIX systems, writing to a socket already closed by the peer can raise `SIGPIPE`. If the signal retains its default action, the process may be terminated.

Applications must choose an explicit policy, such as:

- Ignoring `SIGPIPE` process-wide and handling `EPIPE` errors.
- On supporting platforms, passing the `MSG_NOSIGNAL` flag to `send()`.
- Using equivalent socket options if provided by the OS.

Do not assume `MSG_NOSIGNAL` exists on every platform. Portable programs need a compatibility layer.

### 5.2. `write_all()` is not always appropriate

The helper above suits blocking sockets. With non-blocking sockets, `send()` can return `EAGAIN` or `EWOULDBLOCK` when the send buffer is full. In that case, do not busy-spin; preserve the offset and wait until the socket becomes writable.

## 6. Sending and Receiving a Complete Frame

A frame-sending function encodes the header and then sends header and payload. Even if two parts are sent with two `write_all()` calls, TCP still produces a continuous byte stream; the peer must not assume the two parts will arrive in two separate `recv()` calls.

~~~c
#include <arpa/inet.h>
#include <stdint.h>
#include <stddef.h>

#define MAX_FRAME_SIZE (1024U * 1024U)

int send_frame(int fd, const void *payload, uint32_t length) {
    if (length > MAX_FRAME_SIZE) {
        return -1;
    }

    uint32_t wire_length = htonl(length);

    if (write_all(fd, &wire_length, sizeof(wire_length)) < 0) {
        return -1;
    }

    if (length > 0 && write_all(fd, payload, length) < 0) {
        return -1;
    }

    return 0;
}
~~~

Frame-receiving function:

~~~c
#include <arpa/inet.h>
#include <stdint.h>
#include <stdlib.h>

/*
 * Return:
 *   1  frame received; caller owns *payload_out
 *   0  clean EOF before next header
 *  -2  EOF mid-header or mid-payload
 *  -1  I/O error or invalid frame
 */
int recv_frame(int fd, unsigned char **payload_out, uint32_t *length_out) {
    uint32_t wire_length;
    int rc = read_exact(fd, &wire_length, sizeof(wire_length));
    if (rc <= 0) {
        return rc;
    }

    uint32_t length = ntohl(wire_length);
    if (length > MAX_FRAME_SIZE) {
        return -1;
    }

    unsigned char *payload = NULL;
    if (length > 0) {
        payload = malloc(length);
        if (payload == NULL) {
            return -1;
        }

        rc = read_exact(fd, payload, length);
        if (rc <= 0) {
            free(payload);
            return rc;
        }
    }

    *payload_out = payload;
    *length_out = length;
    return 1;
}
~~~

This illustrates the protocol mechanics. If a header has been sent yet the payload fails partway through, the stream now contains an incomplete frame; applications usually must close the connection rather than sending another frame on the same stream. Production programs should set timeouts, categorize errors, cap frames per connection, and free payloads after processing.

## 7. A Connection Can Carry Multiple Frames

After receiving one frame, the server can continue reading subsequent frames until EOF or error. TCP does not signal frame boundaries itself; the parser must retain state across reads.

    TCP byte stream:
    +---------+----------+---------+----------+
    | Header1 | Payload1 | Header2 | Payload2 |
    +---------+----------+---------+----------+

A single `recv()` might return:

- Part of the first header.
- A complete header plus part of the payload.
- The tail of payload 1 together with header 2.
- Multiple back-to-back frames.

Hence, code must not call `recv()` once and parse immediately as if the buffer held exactly one frame.

## 8. Receive Buffers and Parser State Machines

With non-blocking I/O or an event loop, instead of blocking for N bytes inside one function, each connection maintains a receive buffer and parser state.

A minimal state machine:

    NEED_HEADER
       |
       | 4 bytes available
       v
    VALIDATE_LENGTH
       |
       | valid length
       v
    NEED_PAYLOAD
       |
       | length bytes available
       v
    FRAME_READY
       |
       | dispatch / consume
       v
    NEED_HEADER

### 8.1. Connection state

Each connection can maintain:

- Receive buffer and current byte count.
- Parsed offset.
- Remaining header bytes needed.
- Current frame length.
- Remaining payload bytes needed.
- List of parsed frames awaiting processing.
- Send queue and offset of the currently sending frame.
- Read/write state, timeouts, and closing flags.

The parser must handle both a single read containing multiple frames and a single frame split across multiple reads.

### 8.2. Never allocate from a header before validating

The parser must:

1. Wait for all 4 header bytes.
2. Decode `length`.
3. Verify `length` does not exceed `MAX_FRAME_SIZE`.
4. Check the connection's total buffer limits.
5. Only then reserve space for the payload.

When using dynamically growing buffers, check for integer overflow when computing `header_size + payload_length` and when multiplying element sizes.

## 9. Non-Blocking Sockets and Readiness Notification

With a blocking socket, `recv()` can stall waiting for data; `send()` can stall waiting for send buffer space. This is easy to follow, yet a blocked thread cannot serve other connections.

With a non-blocking socket, calls do not block indefinitely:

- `recv()` returns currently available data, returns 0 when the peer closes its write side, or reports `EAGAIN`/`EWOULDBLOCK` if no data is ready.
- `send()` transfers a partial chunk or reports `EAGAIN`/`EWOULDBLOCK` if the send buffer cannot accept more.
- The application retains state and returns when the socket is ready.

### 9.1. Setting a socket non-blocking

On POSIX, `fcntl()` can be used:

~~~c
#include <fcntl.h>

int set_nonblocking(int fd) {
    int flags = fcntl(fd, F_GETFL, 0);
    if (flags < 0) {
        return -1;
    }
    return fcntl(fd, F_SETFL, flags | O_NONBLOCK);
}
~~~

On Linux, `accept4()` can create an accepted socket with `SOCK_NONBLOCK` and `SOCK_CLOEXEC`. On other operating systems, APIs and configuration differ.

### 9.2. Readiness is not completion

`poll()`, `select()`, and `epoll()` notify you that a socket can perform an operation without blocking at the moment of the check. They do not report that an entire message has arrived or that an entire buffer will be sent completely.

After a readiness event, `recv()`/`send()` may still process only a partial chunk. The application continues tracking offsets and state.

### 9.3. Level-triggered vs. edge-triggered

- **Level-triggered:** events continue firing as long as the readiness condition holds. The application can process a chunk and return to the event loop.
- **Edge-triggered:** events normally fire when state transitions from not-ready to ready. The application must read/write until hitting `EAGAIN`/`EWOULDBLOCK` to avoid leaving unread data stranded in buffers.

With edge-triggered `epoll`, reading once and stopping while data remains can prevent further events from arriving, stalling the connection.

## 10. Non-Blocking Read Loop

A read handler typically loops `recv()` until:

- `recv()` returns `EAGAIN`/`EWOULDBLOCK`: all currently ready data has been read.
- `recv()` returns 0: the peer closed its write direction.
- A real error occurs: close or handle the connection per policy.
- A per-turn work budget is reached: yield control back to the event loop so other connections are not starved.

Pseudocode:

~~~text
on_readable(connection):
    while connection.read_enabled:
        n = recv(fd, temporary_buffer)

        if n > 0:
            append_to_bounded_input_buffer(data[0:n])
            parse_complete_frames()
            if input_high_watermark_reached:
                pause_reading()
                break
            continue

        if n == 0:
            mark_peer_write_closed()
            handle_eof_and_partial_frame()
            break

        if error == EINTR:
            continue

        if error == EAGAIN or error == EWOULDBLOCK:
            break

        close_connection()
        break
~~~

This is pseudocode. Buffer appends must verify capacity before copying; the parser must reject frames exceeding limits.

## 11. Non-Blocking Write Loop and Send Queue

Applications often produce responses faster than the network or peer can accept them. Each connection needs a send queue holding pending data and the offset of the already-sent portion.

Pseudocode:

~~~text
on_writable(connection):
    while send_queue_not_empty:
        item = front(send_queue)
        n = send(fd, item.data + item.offset,
                 item.length - item.offset)

        if n > 0:
            item.offset += n
            if item.offset == item.length:
                pop_front(send_queue)
            continue

        if error == EINTR:
            continue

        if error == EAGAIN or error == EWOULDBLOCK:
            keep_write_interest()
            return

        close_connection()
        return

    disable_write_interest()
    maybe_resume_reading()
~~~

### 11.1. Register writable interest only when data is queued

A TCP socket is normally writable most of the time whenever its send buffer has room. If the event loop keeps writable interest enabled while the send queue is empty, it will wake up continuously and burn CPU.

Enable write interest only when the send queue is non-empty; disable it once the queue empties.

### 11.2. Do not discard the offset on EAGAIN

If `send()` transfers 120 bytes and returns `EAGAIN` on the next call, the send queue must retain offset 120. When the socket becomes writable again, resume at byte 120.

Never create a fresh copy of the message and resend from byte 0.

### 11.3. Cap bytes processed per turn

A single connection might always have data ready. If a handler reads/writes indefinitely until drained, one busy client can monopolize the event loop and starve other clients.

Set a per-turn budget by bytes, frames, or time, then return the connection to the event loop so other connections are served.

## 12. What Is Backpressure?

Backpressure is a signal or policy propagated backward from an overloaded stage to the upstream producer generating more work. Its goal is to keep queues bounded, protect memory, and maintain predictable latency.

For example, a server receives requests and produces large responses. If a client reads slowly, the send queue grows continuously. If the server keeps reading and processing new requests, it produces even more responses and RAM usage grows without bound.

A backpressure policy:

    Client sends request
          |
          v
      Server processes
          |
          v
       Send queue
          |
          +---- below high watermark ---> keep receiving
          |
          +---- hits high watermark ----> pause reading new requests
          |
          v
       Socket send buffer
          |
          v
       Slow client reads
          |
          v
      Queue drops to low watermark
          |
          v
       resume reading requests

### 12.1. High and low watermarks

A connection can use two thresholds:

- **High watermark:** when the queue meets or exceeds this threshold, pause accepting more work.
- **Low watermark:** when the queue drains below this lower threshold, resume accepting work.

For example, a 1 MiB high watermark and a 512 KiB low watermark. The gap between thresholds prevents rapid toggling of read interest when the queue hovers around one value.

Actual thresholds should be tuned based on response sizes, connection count, RAM, and SLOs. These numbers are illustrative, not a universal configuration.

### 12.2. Application-layer backpressure

An application can:

- Pause reading new requests from the client.
- Reduce the number of concurrent in-flight tasks.
- Cap pending responses.
- Block producers when a bounded queue is full.
- Reject new requests with an appropriate status or protocol error.
- Throttle upstream data production rates.

Backpressure must propagate all the way to the actual source generating work. Merely enlarging socket buffers usually delays when a queue fills without resolving overload.

## 13. Three Flow-Regulation Mechanisms to Distinguish

Both TCP and applications regulate data flow, yet they solve problems at different scopes.

| Mechanism | Scope | Purpose |
|---|---|---|
| TCP flow control | Between two TCP endpoints | Avoid overflowing the peer's receive buffer via the receive window |
| TCP congestion control | Network path | Adjust sending rate to avoid congesting the network |
| Application backpressure | Application pipeline | Throttle producers according to consumer processing speed, queues, and resources |

### 13.1. TCP flow control

The receiver advertises a receive window (`rwnd`) telling the sender how much additional data can be sent without overflowing the peer's TCP receive buffer. When the receiving app reads slowly, the receive buffer fills and the window shrinks.

This protects the TCP receive buffer, yet has no visibility into how much capacity remains in the application's business queues.

### 13.2. TCP congestion control

The sender adjusts in-flight data based on network congestion signals. Congestion control protects the network from a sender injecting too much traffic onto links.

It does not solve situations where the server already received the data while the worker pool, database, or application send queue is overloaded.

### 13.3. Application backpressure

The application has visibility into additional state such as:

- Number of in-flight requests.
- Send queue byte size.
- Tasks waiting for workers.
- Memory utilization.
- Rate at which consumers finish work.

Thus, application backpressure can halt request intake before TCP receive buffers even fill. This layer of regulation is essential for servers with multi-stage pipelines.

## 14. Per-Connection and Server-Wide Memory Limits

Bounding queues per connection is insufficient if the server allows tens of thousands of connections. Both per-connection and global resource budgets are required.

### 14.1. Memory budget

A connection can consume memory for:

- Receive buffer.
- Send queue.
- Partially parsed frames.
- In-flight requests.
- Pending responses.
- Metadata, timers, and management structures.

If each connection is allowed up to 2 MiB and there are 10,000 connections, the theoretical budget for buffers alone can reach:

\[
2\ \text{MiB} \times 10{,}000 = 20{,}000\ \text{MiB}
\]

That is nearly 19.5 GiB, excluding kernel socket buffers, thread stacks, allocator overhead, and business objects. Therefore, per-connection limits must pair with global limits.

### 14.2. Recommended limits

- Maximum frame size.
- Maximum receive buffer per connection.
- Maximum send queue per connection.
- Maximum queued bytes server-wide.
- Maximum in-flight requests per connection.
- Maximum connection count.
- Maximum concurrent worker tasks.
- Maximum request rate or per-client quota.
- Maximum idle connection duration.

Upon reaching a limit, the server needs deterministic behavior: pause reading, return an error, reject new frames, or close the connection. Never let the OS allocator or OOM killer become the final backpressure mechanism.

### 14.3. Byte-based vs. item-based queues

A 100-message cap does not bound memory if message sizes range from a few bytes to several megabytes.

Cap both:

- Item count, to control overhead and scheduling.
- Total bytes, to control RAM consumption.

For large messages, you may also need to cap the number of large frames processed concurrently.

## 15. Producer-Consumer and Bounded Queues

In a multithreaded server, a network I/O thread can parse requests and push them onto a worker queue. Workers execute business logic and enqueue responses back to the send queue.

    Socket event loop
          |
          v
       Parser
          |
          v
    Bounded work queue
          |
       +--+--+
       v     v
    Worker  Worker
       |     |
       +--+--+
          |
          v
    Bounded completion queue
          |
          v
       Send queue
          |
          v
       Socket

### 15.1. Why bounded queues?

If producers generate requests faster than workers process them, an unbounded queue grows until RAM runs out. A bounded queue establishes an explicit stopping point.

When the queue is full:

- Producers wait for a slot (if blocking is safe).
- The event loop pauses reading from the connection producing work.
- The server can reject new requests if waiting is inappropriate.
- Workers finishing an item wake producers or signal resume.

### 15.2. Avoid blocking the event loop

If the event loop calls a blocking `push()` on a full worker queue, it stalls serving all other connections. Instead, the event loop should try a non-blocking enqueue; if the queue is full, record a paused state and temporarily disable read interest for that connection.

When a worker pops an item, the system notifies the event loop to re-enable read interest. Wakeup notifications can use `eventfd`, a pipe, a condition with dispatcher, or another runtime-appropriate mechanism.

### 15.3. Do not leave the completion queue unbounded

Workers can also generate responses faster than the network can send them. Completion queues and send queues must have matching bounds. Backpressure must propagate across the whole pipeline, not just a single queue.

## 16. Backpressure Across Multi-Stage Pipelines

A request may traverse several stages:

    Socket -> Parse -> Validate -> Worker -> Database -> Encode -> Send

If the database slows down:

1. Workers finish fewer requests.
2. The work queue grows.
3. The event loop slows down accepting new requests.
4. Clients observe backpressure or controlled errors.

Bounding only the send queue without bounding the worker queue lets overload pile up in front of the database. Bounding only the worker queue while leaving the response queue unbounded lets overload accumulate on the outbound side.

Each stage needs:

- Finite capacity.
- Metrics for queue length and queue wait time.
- Rules for full-queue behavior.
- Timeouts or deadlines.
- A way to signal backpressure to the preceding stage.

### 16.1. Queueing and Little's Law

Little's Law:

\[
L = \lambda W
\]

where \(L\) is the average number of items in the system, \(\lambda\) is the steady-state arrival/completion rate over the measurement window, and \(W\) is the average time an item spends in the system.

If a server processes 2,000 requests/second and a request stays in the pipeline for 50 ms on average:

\[
L \approx 2{,}000 \times 0.05 = 100
\]

Roughly 100 requests are in the pipeline on average. If throughput stops rising while queues grow, latency rises proportionally.

Little's Law does not choose optimal queue limits; it helps sanity-check the relationship between concurrency, throughput, and wait time.

## 17. Slow Clients, Slowloris, and Timeouts

A client can connect and send headers or payloads very slowly. If the server holds buffers and connections indefinitely, an attacker can exhaust sockets, file descriptors, memory, and workers.

### 17.1. Timeouts to distinguish

- **Connect timeout:** time limit to establish an outbound connection.
- **Header timeout:** time limit to receive complete header/frame prefix.
- **Body timeout:** time limit to receive the payload.
- **Idle timeout:** time limit with no valid activity.
- **Request deadline:** total end-to-end processing time limit for a request.
- **Write timeout:** time limit for a stalled send queue.
- **Graceful shutdown deadline:** maximum time waiting for in-flight requests to finish.

Never use a single timeout for all phases. A large upload may need a longer body timeout than a small API call, yet still requires a minimum progress rate or overall deadline.

### 17.2. Minimum progress rate

Beyond deadlines, the server can check whether a client is making sufficient progress. For example, if after an interval the payload has not grown by a minimum number of bytes, the server can close the connection.

Policies must account for mobile networks or low-bandwidth clients; overly strict thresholds can reject legitimate users.

### 17.3. Frame and request limits

- Reject frame lengths exceeding limits.
- Never allocate payload before validating length.
- Cap unconsumed frames per connection.
- Cap total pending requests.
- Set timeouts on incomplete frames.
- Limit nesting or parse depth for nested payload formats.

## 18. EOF, Half-Close, and Closing Connections

TCP supports closing each direction independently. One peer can stop sending while continuing to receive data.

### 18.1. `recv()` returns 0

On a TCP stream, `recv()` returns 0 when the peer has performed an orderly close of its write direction and no unread bytes remain. This is EOF, not an empty message.

With length-prefixed protocols, EOF is valid only between frames when the parser is awaiting a new header and has received zero header bytes. EOF mid-header or mid-payload is a truncated frame.

### 18.2. `shutdown(SHUT_WR)`

`shutdown(fd, SHUT_WR)` stops sending data in the local-to-peer direction while still allowing reads from the peer. This is a half-close.

For example, a client finishes sending its request, shuts down its write half, and keeps reading the response until EOF.

### 18.3. `close()`

`close()` releases the descriptor in the process. TCP teardown and transmission of buffered data depend on socket state, the kernel, and socket options. For graceful shutdown:

1. Stop accepting new work.
2. Finish or cancel in-flight requests per deadline.
3. Drain queued responses within a time budget.
4. Optionally shut down the write half once all data is sent.
5. Read remaining data if required by the protocol.
6. `close()` the socket.

### 18.4. Resets and timeouts

`ECONNRESET` typically indicates the peer reset the connection. `ETIMEDOUT` can occur when a connection or network operation exceeds OS/socket timeouts. Applications must release state and never assume the peer did not process the data.

If a request has side effects and the connection drops before the response, the client does not know whether the server executed it. Request IDs / idempotency keys allow retrying without duplicating actions.

## 19. Nagle's Algorithm, Delayed ACK, and `TCP_NODELAY`

TCP can coalesce small writes to cut packet overhead. Nagle's algorithm restricts sending multiple small segments while unacknowledged data remains in flight; delayed ACK can briefly delay an ACK to piggyback on a response.

In some small request/response protocols, interaction between Nagle and delayed ACK can raise latency. `TCP_NODELAY` disables Nagle on the socket, allowing small writes immediately without waiting for coalescing.

Do not enable `TCP_NODELAY` blindly for every workload:

- It can increase packet counts and overhead.
- It does not solve partial writes or framing.
- It does not replace application-level batching.
- It does not make the network or peer faster.

Measure actual latency before changing socket options.

## 20. Designing an Event Loop for Multiple Connections

An event loop manages many non-blocking sockets using `poll()`, `epoll()`, or equivalent mechanisms. Each connection keeps independent state.

### 20.1. Connection data structure

A conceptual structure:

~~~c
typedef struct {
    int fd;
    unsigned char *input;
    size_t input_length;
    size_t input_capacity;

    unsigned char *output;
    size_t output_length;
    size_t output_offset;

    int read_paused;
    int peer_write_closed;
    int closing;
} Connection;
~~~

This is an illustrative structure. Real implementations commonly use ring buffers or chunk lists instead of a single contiguous output buffer, managing multiple frames and payload lifetimes.

### 20.2. Handling an event

Pseudocode:

~~~text
for each event:
    connection = lookup(event.fd)

    if event.readable and not connection.read_paused:
        drain recv() until EAGAIN or fairness budget
        append bytes to bounded input buffer
        parse all complete frames within work budget
        dispatch only if downstream capacity exists

    if event.writable:
        drain send queue until EAGAIN or fairness budget
        preserve offset after partial send
        disable writable interest when queue becomes empty

    update read/write interests
    enforce deadlines and queue limits
    close only after protocol and pending output policy is satisfied
~~~

### 20.3. Fairness in the event loop

An always-readable connection could cause the loop to spend all its time on that single socket. Set a per-turn byte/frame budget so other connections are served too.

If data remains when the budget expires, level-triggered pollers will notify again; with edge-triggered pollers, an internal ready queue is needed to continue draining without waiting for a new edge.

## 21. Building an Echo Server with Framing and Backpressure

An integrated lab can use an echo protocol: the client sends a frame and the server echoes back the same payload. Despite simple business logic, the server still must solve framing, partial I/O, queues, and connection teardown.

### 21.1. Protocol rules

- 4-byte unsigned length header, big-endian.
- Maximum payload 1 MiB.
- Server echoes a frame only after receiving both complete header and payload.
- Empty payloads are allowed.
- Frames exceeding the limit are a protocol error.
- EOF between two frames is a clean close.
- EOF mid-header or mid-payload is a truncated frame.

### 21.2. Processing flow

    accept client
         |
         v
    set non-blocking
         |
         v
    receive bytes
         |
         v
    parse complete frame
         |
         v
    append response to bounded send queue
         |
         v
    socket writable?
       /       \
     no         yes
     |           |
  wait event     send from current offset
     |           |
     +----<------+
         |
         v
    queue below low watermark?
         |
         v
    resume reading

### 21.3. Pseudocode for connection state

~~~text
on_frame(connection, frame):
    if frame.length > MAX_FRAME_SIZE:
        protocol_error(connection)
        return

    if connection.send_bytes + frame.length + HEADER_SIZE
       > MAX_SEND_BYTES:
        pause_reading(connection)
        keep_frame_or_reject_by_policy()
        return

    encoded = encode_length_prefix(frame.length) + frame.payload
    enqueue(connection.send_queue, encoded)
    connection.send_bytes += encoded.length
    enable_write_interest(connection)

    if connection.send_bytes >= HIGH_WATERMARK:
        pause_reading(connection)

on_write_progress(connection, bytes_sent):
    advance_front_item_offset(bytes_sent)
    connection.send_bytes -= bytes_sent

    if connection.send_bytes == 0:
        disable_write_interest(connection)

    if connection.read_paused
       and connection.send_bytes <= LOW_WATERMARK
       and global_capacity_available:
        resume_reading(connection)
~~~

This pseudocode must be adapted when frames are referenced across multiple queues. Never subtract `send_bytes` twice or free payloads while the send queue still holds references.

### 21.4. Do not hold frames beyond limits

If the send queue is already full when the parser completes a frame, the server can:

- Hold the frame in a separate bounded pending queue if budget permits.
- Pause reading before the parser accepts the next frame.
- Return an overload error if allowed by the protocol.
- Close the connection if the client violates quotas or cannot proceed safely.

Never parse and allocate unbounded frames before checking the send queue.

## 22. Accept Loop and Connection Limits

A non-blocking server must handle the listening socket much like other sockets.

Pseudocode:

~~~text
on_listener_readable(listener):
    accepted_count = 0

    while accepted_count < ACCEPT_BUDGET:
        client_fd = accept_nonblocking(listener)

        if client_fd >= 0:
            if connection_limit_reached:
                close(client_fd)
            else:
                configure_socket(client_fd)
                register_connection(client_fd)
            accepted_count += 1
            continue

        if error == EINTR:
            continue

        if error == EAGAIN or error == EWOULDBLOCK:
            break

        record_accept_error()
        break
~~~

### 22.1. `backlog` is not a total connection limit

The `backlog` parameter to `listen()` relates to the queue of connections awaiting `accept()` per OS semantics. It does not cap active established connections and does not replace application connection limits.

### 22.2. File descriptor limits

Each socket normally consumes a file descriptor. The server must handle:

- Per-process descriptor limits.
- `EMFILE`/`ENFILE` errors when descriptors run out.
- Per-client or per-tenant connection limits.
- Resources for TLS, buffers, and workers.
- Overload policies when unable to accept more connections.

### 22.3. `CLOEXEC` and socket options

Use close-on-exec for descriptors that do not need to be inherited across child processes. This prevents accidentally keeping sockets open across `exec` and stopping connections from closing as expected.

`SO_REUSEADDR`, `SO_KEEPALIVE`, `TCP_NODELAY`, and other socket options have OS-dependent semantics. Enable them only when their purpose is understood; they do not replace timeouts or backpressure.

## 23. Socket Protocol Security

A socket server receives untrusted input. Framing and backpressure are also security controls.

### 23.1. Length validation

- Verify full header bytes arrived before decoding.
- Check `length <= MAX_FRAME_SIZE`.
- Guard size arithmetic against integer overflow.
- Cap total buffers and outstanding frames.
- Never parse payloads before the frame is complete.

### 23.2. Slow senders and slow readers

Slow senders drip bytes slowly to hold connections and parser state open. Slow readers fail to drain responses, inflating send queues. Enforce header/body timeouts, idle timeouts, write timeouts, minimum progress rates, and queue limits.

### 23.3. TLS

When traversing untrusted networks, TLS is needed for confidentiality, integrity, and server authentication. For service-to-service traffic, mutual TLS can authenticate both sides.

TLS does not fix bad framing, unbounded buffers, or non-idempotent retries. TLS records do not create application message boundaries either; protocol framing remains required.

### 23.4. Authentication and authorization

A successful TCP connection does not mean a client is authorized for every operation. Protocols must authenticate identity and authorize each operation or resource.

Never log tokens or passwords. Use proper secret management, certificate validation, and rotation.

### 23.5. Resource exhaustion

Attackers can open many connections, send huge frames, keep connections idle, or trigger large responses. Combine:

- Connection limits.
- Rate limits.
- Frame size limits.
- Per-connection/global queue limits.
- Timeouts and minimum progress checks.
- Worker concurrency limits.
- Admission control and load shedding.

## 24. Common Errors and Handling

| Condition | Meaning | Typically appropriate action |
|---|---|---|
| `recv()` returns positive count smaller than requested | Normal partial read | Retain state and continue reading |
| `send()` returns positive count smaller than buffer | Normal partial write | Advance offset, send remainder |
| `recv()` returns 0 mid-frame | Peer closed, frame truncated | Report protocol truncation and close |
| `recv()` returns 0 between frames | Clean peer write-side close | Drain remaining responses per policy |
| `EINTR` | System call interrupted by signal | Retry if safe |
| `EAGAIN`/`EWOULDBLOCK` | Non-blocking socket not currently ready | Wait for readiness event |
| `EPIPE`/`SIGPIPE` | Wrote to closed peer | Clean up connection, handle error |
| `ECONNRESET` | Peer reset connection | Free state; do not assume business logic never ran |
| `ETIMEDOUT` | Connection/operation timed out | Cancel or terminate request per deadline |
| Oversized frame length | Protocol violation or attack | Reject prior to allocation |
| Send queue hits high watermark | Slow-consuming peer | Pause reads or shed load |
| Worker queue full | Downstream processing capacity exhausted | Propagate backpressure to work-producing connection |

Do not dump full payloads into logs on error. Log request ID, connection ID, error class, byte counts, and needed state; avoid storing sensitive data.

## 25. Testing Partial Reads, Partial Writes, and Backpressure

Good tests deliberately trigger realistic TCP edge cases rather than relying on a run happening to fragment packets by chance.

### 25.1. Testing framing

1. Send the 4-byte header in four separate 1-byte writes.
2. Send header and payload in one write.
3. Send two consecutive frames in one write.
4. Send a single frame split into randomly sized chunks.
5. Send a zero-length payload.
6. Send a length exactly equal to the limit.
7. Send a length exceeding the limit.
8. Close the connection mid-header or mid-payload.

### 25.2. Testing the send queue

1. Client connects without reading responses.
2. Server produces large responses in a controlled manner.
3. Observe the send queue grow to the high watermark.
4. Confirm the server pauses reading new requests or rejects per policy.
5. Let the client resume reading.
6. Confirm the queue drains to the low watermark and the server resumes.
7. Confirm memory stays within global limits.

### 25.3. Testing concurrency

- Many clients sending small frames continuously.
- One client slowly sending a large frame.
- One client reading responses very slowly.
- One client disconnecting abruptly.
- Worker pool deliberately slowed down.
- Server shutting down while requests and responses are pending.

### 25.4. Invariant checks

- Byte stream parses accurately despite fragmentation or coalescing.
- Each valid frame is dispatched exactly once.
- Send offset advances strictly by bytes actually sent.
- Queue byte count is non-negative and never exceeds limits.
- Incomplete frames are never processed.
- When a connection closes, all associated buffers/tasks are freed or cancelled cleanly.

## 26. Measuring Performance and Load Capacity

Metrics to monitor:

- Active, accepted, rejected, and closed connections.
- Request rate and response rate.
- Bytes received/sent.
- Partial read/write counts.
- Receive/send queue bytes.
- Work queue length and completion queue length.
- Queue wait time per stage.
- Request processing latency p50/p95/p99.
- Timeouts, resets, protocol errors, and overload rejections.
- RSS, heap usage, file descriptors, and worker utilization.

### 26.1. Throughput alone is insufficient for evaluation

A server can achieve high throughput yet suffer terrible p99 latency due to deep queues. Conversely, latency can be low while throughput is low because concurrency is insufficient or the worker pool is capped.

Evaluate throughput, latency, memory, queue depth, and error rates together.

### 26.2. Load testing across varied client speeds

Test:

- Fast clients sending and reading steadily.
- Clients sending fast yet reading slowly.
- Slow-sending clients.
- Many concurrent clients.
- Backend workers slower than the network.

Effective backpressure must keep memory bounded and let the system recover after bursts without unduly degrading healthy connections.

## 27. Deployment Models: Thread-per-Connection vs. Event Loop

### 27.1. Thread-per-connection

Each connection is served by a blocking thread.

Pros:

- Straightforward control flow.
- Can use simple `read_exact`/`write_all`.
- One connection's fault less directly affects another connection's state.

Cons:

- Many connections create many thread stacks and context switches.
- One slow client ties up a thread for a long time.
- Requires thread and work-queue limits.

### 27.2. Event loop

One or a few threads manage many non-blocking sockets.

Pros:

- Fewer threads when handling many idle connections.
- Easy to apply readiness notifications and per-connection state.
- Centralized control over queues and backpressure.

Cons:

- More complex state machines.
- One blocking handler can stall many connections.
- Requires fairness budgets, ownership discipline, and synchronization between workers and the event loop.

### 27.3. Hybrid

A common model runs an event loop for socket I/O and a worker pool for business logic, communicating via bounded work and completion queues.

This balances I/O concurrency with CPU/blocking tasks. Ensure workers do not mutate connection state directly when the event loop owns the socket unless explicit synchronization is in place.

## 28. Protocol and Server Design Checklist

| Area | Questions to answer |
|---|---|
| Framing | What are the header, byte order, length rules, and encoding? |
| Validation | Where are `MAX_FRAME_SIZE` and overflow checks enforced? |
| Partial I/O | Where are offsets and parser state stored? |
| EOF | How are clean EOF and truncated frames distinguished? |
| Errors | How are `EINTR`, `EAGAIN`, resets, timeouts, and `SIGPIPE` handled? |
| Backpressure | What are the high/low watermarks and queue limits? |
| Capacity | What are the per-connection and global memory budgets? |
| Fairness | How many bytes/frames max are processed per event turn? |
| Timeouts | What are the header, body, idle, write, and request deadlines? |
| Durability | When does a response confirm an operation completed? |
| Security | Where are TLS, authentication, authorization, and rate limits? |
| Shutdown | How are draining, half-close, and close deadlines handled? |
| Observability | Which queue, latency, throughput, and error metrics are collected? |

## 29. Common Misconceptions

- **One `send()` does not correspond to one `recv()`.** TCP delivers a byte stream without preserving message boundaries.
- **`recv()` returning fewer bytes than requested is not necessarily an error.** Applications must accumulate bytes until a full frame arrives.
- **`send()` returning success does not prove the peer processed the data.** Application-layer acknowledgments are required when business logic demands them.
- **Partial writes must resume from the sent offset.** Resending from the start duplicates data.
- **`EAGAIN` is not a connection failure.** It indicates a non-blocking socket is not ready yet.
- **A readiness event does not mean an entire message is ready.** Partial reads/writes and state tracking remain required.
- **TCP flow control does not replace application backpressure.** TCP does not know whether worker queues or databases are overloaded.
- **Enlarging socket buffers does not fix overload.** It may only allow backlogs to linger longer.
- **Item-count queue limits alone are inadequate when payload sizes vary.** Bound total bytes too.
- **Backpressure at the send queue alone is insufficient.** Worker queues and every pipeline stage also need bounded capacity.
- **EOF mid-frame is protocol truncation.** Never forward incomplete payloads to business logic.
- **TLS neither provides framing nor prevents resource exhaustion.** Parser limits and timeouts are still needed.
- **`listen` backlog is not an active-connection limit.** Applications need their own connection caps.
- **An event loop must never run blocking handlers.** One blocked handler stalls all connections on that loop.
- **High throughput does not guarantee good tail latency.** Monitor p95/p99 and queue wait times.

## 30. Self-Check

1. What is a socket, and what steps comprise the TCP server lifecycle?
2. Why is TCP called a byte stream?
3. Under what conditions do partial reads and partial writes occur?
4. Why must the offset be saved after each `send()`?
5. How does length-prefixed framing work?
6. Why must the length header use network byte order and enforce `MAX_FRAME_SIZE`?
7. How must `read_exact()` distinguish clean EOF from EOF mid-frame?
8. How does `EAGAIN`/`EWOULDBLOCK` differ from `EINTR`?
9. How does readiness notification differ from completion notification?
10. How do level-triggered and edge-triggered modes differ?
11. Why must an edge-triggered handler drain until `EAGAIN`?
12. What must be bounded in send queues and receive buffers?
13. What condition do high and low watermarks prevent?
14. How do TCP flow control, congestion control, and application backpressure differ?
15. Why must bounded queues cap both item counts and total bytes?
16. How do you handle a full worker queue without blocking the event loop?
17. How can Slowloris and slow readers exhaust resources?
18. How do EOF, half-close, `shutdown()`, and `close()` differ?
19. Why does a client losing its connection after sending a request not know whether the server processed it?
20. Which test cases prove framing and backpressure work properly?

Upon completing this lesson and practice, learners can build protocols over TCP byte streams, handle partial reads/writes via state and offsets, implement safe length-prefixed parsers, manage non-blocking sockets and event loops, and propagate backpressure across pipelines using bounded queues, watermarks, timeouts, and resource limits.
