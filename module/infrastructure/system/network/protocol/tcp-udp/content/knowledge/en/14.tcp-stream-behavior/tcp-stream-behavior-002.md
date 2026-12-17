# Partial Reads, Partial Writes, and Looping Until Data Is Complete

TCP provides a **continuous byte stream**, without preserving the boundaries of individual `send()` or `recv()` calls. Therefore, a single read can return fewer bytes than the application needs; a single write can also accept only part of the data. This is normal TCP socket behavior, not necessarily a network error.

The application must track the number of bytes received or sent and continue reading/writing until the request is complete, EOF is reached, or an error occurs. Skipping this step can cause a program to process incomplete messages, truncate payloads, or assume all data has been sent when the kernel has only accepted a portion.

After this lesson, you will be able to:

- Explain why `recv()` can return fewer bytes than requested.
- Explain why `send()` can perform a partial write and how to resume from the remaining position.
- Write a read loop for an exact number of bytes and a send loop for an entire buffer.
- Distinguish insufficient data from EOF and socket errors.
- Combine I/O loops with length-based or delimiter-based framing.
- Handle timeouts, non-blocking sockets, and mid-stream connection closures.

## 1. TCP is a byte stream, not a message stream

### 1.1. API call boundaries are not preserved

Suppose a client performs three write calls:

```python
sock.sendall(b"HELLO")
sock.sendall(b"WORLD")
sock.sendall(b"12345")
```

TCP guarantees that the bytes are delivered to the peer in the correct order if the connection completes normally. However, the receiving side might read:

- A single `recv()` returning `b"HELLOWORLD12345"`.
- The first returning `b"HELLO"`, and the next returning `b"WORLD12345"`.
- Multiple smaller reads, such as `b"HE"`, `b"LLOW"`, `b"ORLD"`, `b"12345"`.

All of these splits are valid. TCP does not create a message boundary for each `send()` call, nor does it guarantee that each `recv()` returns exactly one message.

### 1.2. Why can a single read return insufficient data?

A `recv(buffer_size)` call requests up to `buffer_size` bytes. It can return as soon as a positive amount of data is ready, instead of waiting to fill the entire buffer. The returned size can be affected by:

- The number of bytes currently in the receive buffer when the call is serviced.
- How TCP segments the data and when segments arrive.
- Process scheduling and when the application calls `recv()`.
- The buffer size requested by the application.
- Timeouts, signals, or blocking/non-blocking mode.

For example, `recv(4096)` might return 300 bytes even though the application expects 4,096 bytes. That simply means 300 bytes were returned in this read; the application must decide to read further if the protocol requires more.

### 1.3. A single write can also write partially

With low-level socket APIs, `send(data)` returns the number of bytes accepted for transmission. That value can be smaller than the length of the buffer passed in. The remaining portion stays the application's responsibility.

Example:

```python
payload = b"A" * 10000
sent = sock.send(payload)
print(sent)  # May be less than 10000
```

If `send()` returns 4,000, the application must continue sending from byte 4,000. Resending the entire buffer will duplicate the initial bytes in the byte stream.

Python provides `sendall()` to loop sending until the entire buffer is accepted or an error occurs. However, in low-level APIs or other languages, the application often has to write the send loop itself.

## 2. Reading exactly N bytes

### 2.1. Idea behind the exact-read loop

When the application protocol already knows it needs to read exactly `N` bytes, the application must track how many bytes are still missing:

1. Initialize a counter `remaining = N`.
2. Call `recv(remaining)` to receive at most the remaining bytes needed.
3. If data is received, store it and subtract the received byte count from `remaining`.
4. Repeat until `remaining == 0`.
5. If `recv()` returns empty before reaching N bytes, the peer has closed its send direction; the current message is truncated.

### 2.2. Python example: `recv_exact()`

```python
def recv_exact(sock, size):
    """Read exactly size bytes; raise EOFError if the peer closes mid-stream."""
    if size < 0:
        raise ValueError("size must be non-negative")

    chunks = []
    remaining = size

    while remaining > 0:
        chunk = sock.recv(remaining)

        if chunk == b"":
            raise EOFError(
                f"connection closed with {remaining} bytes still needed"
            )

        chunks.append(chunk)
        remaining -= len(chunk)

    return b"".join(chunks)
```

This function assumes the socket is in blocking mode and the caller has configured an appropriate timeout if needed. If the socket has a timeout, `recv()` can raise `socket.timeout`; the caller must decide whether to continue, retry, or cancel the operation according to application policy.

If `size` is 0, the function returns an empty byte string immediately. This is a valid case and does not mean the peer closed the connection.

### 2.3. Why is mid-stream EOF a framing error?

Suppose a header declares a 1,000-byte payload, but the peer sends only 700 bytes and then closes the connection. `recv_exact(sock, 1000)` will read 700 bytes, after which `recv()` returns `b""`. The application must treat the message as incomplete.

Do not automatically treat those 700 bytes as a valid message if the protocol requires exactly 1,000 bytes. Depending on the application, you can log it, discard the message, mark the session as failed, or perform application-level recovery.

### 2.4. Reading until EOF

Sometimes a protocol uses the peer closing its send direction to mark the end of data. In that case, the application loops reading until `recv()` returns `b""`:

```python
def recv_until_eof(sock):
    chunks = []

    while True:
        chunk = sock.recv(4096)
        if chunk == b"":
            break
        chunks.append(chunk)

    return b"".join(chunks)
```

EOF here only means the peer has finished its send direction. TCP is full-duplex, so the local application can still send data in the reverse direction if it has not shut down or closed its own send direction.

## 3. Sending the entire buffer

### 3.1. Tracking the sent offset

A send loop needs to track the index of the next unsent byte:

1. Set `offset = 0`.
2. Call `send()` with the slice of the buffer starting at `offset`.
3. Add the returned byte count to `offset`.
4. Repeat until `offset == len(data)`.
5. If the socket reports an error or cannot make progress, handle the error rather than resending from the beginning.

### 3.2. Python example: `send_all()`

```python
def send_all(sock, data):
    """Send all of data on a blocking socket or raise an exception."""
    view = memoryview(data)
    offset = 0

    while offset < len(view):
        sent = sock.send(view[offset:])

        if sent == 0:
            raise ConnectionError("socket closed while sending")

        offset += sent
```

`memoryview` allows slicing without copying the entire remaining data on every iteration. The loop advances `offset` only by the number of bytes `send()` actually reports having accepted.

With blocking sockets, `send()` can wait until the socket is writable or return a partial write. If the socket is non-blocking, the call can raise `BlockingIOError` when writing is not yet possible; in that case, wait until the socket becomes writable and resume from the current offset.

### 3.3. `sendall()` in Python

For typical blocking sockets, you can use:

```python
sock.sendall(payload)
```

`sendall()` continues calling the send operation until all data is sent or an exception occurs. On success, it returns `None`.

If `sendall()` raises an exception, the application must not assume that zero bytes were sent. Part of the data may have been accepted before the error occurred. For protocols requiring safe retries, the application must have framing, sequence/message IDs, or an application-layer confirmation mechanism to avoid duplicating business operations.

## 4. Combining I/O loops with framing

TCP does not provide message boundaries. The application needs a rule to know where the current message ends. Two common approaches are length headers and delimiters.

### 4.1. Length-prefix framing

In length-prefix framing, a message begins with a fixed-size length field, followed by a payload of the declared length. For example, using a 4-byte header containing the payload byte count in network byte order:

```text
+----------------------+-----------------------------+
| Payload length (4 B)  | Payload (length bytes)      |
+----------------------+-----------------------------+
```

Python example:

```python
import struct

def recv_message(sock):
    header = recv_exact(sock, 4)
    (length,) = struct.unpack("!I", header)

    if length > 1_000_000:
        raise ValueError("message too large")

    return recv_exact(sock, length)

def send_message(sock, payload):
    if len(payload) > 1_000_000:
        raise ValueError("message too large")

    header = struct.pack("!I", len(payload))
    send_all(sock, header + payload)
```

The format `!I` denotes a 32-bit unsigned integer in network byte order (big-endian). The size limit is an application decision to prevent excessive memory allocation from an untrusted header.

The exact-read loop is used twice: read all 4 header bytes, decode the length, and then read all payload bytes. If the peer closes mid-header or mid-payload, the application receives EOF/error instead of processing an incomplete message.

### 4.2. Delimiter framing

Another protocol terminates messages with a delimiter, such as newline (`\n`). The application must accumulate data across multiple `recv()` calls until it finds the delimiter.

```python
def recv_line(sock, buffer):
    """Read an LF-terminated line; keep bytes after LF in buffer."""
    while True:
        marker = buffer.find(b"\n")
        if marker >= 0:
            line = bytes(buffer[:marker])
            del buffer[:marker + 1]
            return line

        chunk = sock.recv(4096)
        if chunk == b"":
            if buffer:
                raise EOFError("peer closed before line delimiter")
            raise EOFError("peer closed before next line")

        buffer.extend(chunk)
```

`buffer` must be preserved across calls to `recv_line()`. A single `recv()` can contain one and a half lines or multiple lines; the bytes after the first delimiter must be kept to process the next message.

Delimiter framing is only safe when the delimiter is escaped or cannot appear as ordinary data in the payload. If the payload can contain the delimiter, you need escaping rules or length-prefix/binary framing.

### 4.3. Choosing appropriate framing

| Framing method | Pros | Considerations |
|---|---|---|
| Fixed length | Simple, easy to read exact N bytes | Can be wasteful for short messages; requires knowing the size in advance. |
| Length-prefix | Supports variable-size messages, reads exact length | Must validate length, memory limits, and byte order. |
| Delimiter | Human-readable text, supports streaming processing | Requires escaping delimiters or restricting content; must retain leftover bytes after the delimiter. |
| EOF-terminated | Simple when each connection carries a single content stream | Cannot reuse the same connection direction for more messages after EOF; requires half-close or closing the connection. |

## 5. Handling errors, timeouts, and closed connections

### 5.1. Distinguishing `recv()` outcomes

For a blocking TCP socket in Python:

| Outcome | Meaning | Handling |
|---|---|---|
| Returns > 0 bytes | Data is available; may be fewer than requested | Store it and continue if the message is not yet complete. |
| Returns `b""` | Peer closed its send direction (EOF) | End the stream or report a truncated message if incomplete. |
| `socket.timeout` | Read wait time expired | Decide whether to retry, continue under a deadline, or cancel the operation. |
| `ConnectionResetError` or other socket error | Connection reset or errored | Handle the failed session; do not treat partial data as complete. |
| `BlockingIOError` | Non-blocking socket currently has no data | Wait for readiness and retry; do not treat as EOF. |

A timeout does not necessarily mean the peer closed the connection. Similarly, `BlockingIOError` on a non-blocking socket only indicates that the operation cannot make immediate progress.

### 5.2. Overall timeout for a message

If each `recv()` iteration sets a fresh timeout, a peer could trickle one byte at a time very slowly and extend the total read time indefinitely. An application can use an **overall deadline** for the entire message: record the start time, compute the remaining time before each read, and abort when the deadline expires.

Illustrative example:

```python
import time

def recv_exact_with_deadline(sock, size, timeout):
    deadline = time.monotonic() + timeout
    original_timeout = sock.gettimeout()
    chunks = []
    remaining = size

    try:
        while remaining:
            left = deadline - time.monotonic()
            if left <= 0:
                raise TimeoutError("message read deadline exceeded")

            sock.settimeout(left)
            chunk = sock.recv(remaining)
            if not chunk:
                raise EOFError("peer closed before message was complete")

            chunks.append(chunk)
            remaining -= len(chunk)
    finally:
        sock.settimeout(original_timeout)

    return b"".join(chunks)
```

This example assumes a blocking socket used exclusively by one operation. If multiple threads operate on the same socket concurrently, mutating the shared timeout can cause race conditions; use a dedicated I/O manager or a centralized event loop instead.

### 5.3. `EINTR`, `EAGAIN`, and `EWOULDBLOCK` in low-level APIs

In C/POSIX, `recv()` or `send()` can return `-1` and set `errno`:

- `EINTR`: the call was interrupted by a signal before completing under the API's conditions; applications typically retry if the operation is still valid.
- `EAGAIN` or `EWOULDBLOCK`: a non-blocking socket cannot read/write right now; wait for readiness with `poll()`, `select()`, or `epoll()` and retry.
- Other errors such as `ECONNRESET`, `EPIPE`, or `ETIMEDOUT` must be handled according to context.

Do not spin in an immediate tight loop on `EAGAIN`; that creates a busy loop and burns CPU. Wait for socket readiness events or use an appropriate asynchronous mechanism.

## 6. Read/write loops with non-blocking sockets

### 6.1. Why readiness notification is needed

Non-blocking sockets do not wait for data or send buffer space. If reading or writing is not currently possible, the call returns immediately with a "would block" status. The application must save its progress state and resume when the operating system notifies it that the socket is ready.

With an event loop, each connection typically maintains:

- Receive buffer and parser/framing state.
- Send buffer along with the offset of bytes already sent.
- Open/closed state for each direction.
- Deadlines, timeouts, and error state for the current message.

### 6.2. Pseudocode for non-blocking send

```text
queue(data):
    append data to output_buffer
    register socket for writable events

on_writable():
    while output_buffer is not empty:
        n = send(socket, output_buffer[offset:])

        if n > 0:
            advance offset by n
            if all queued bytes are sent:
                clear output_buffer
                unregister writable interest
            continue

        if error is EAGAIN/EWOULDBLOCK:
            return and wait for next writable event

        if error is EINTR:
            retry according to platform/API rules

        otherwise:
            fail connection
```

Only register writable interest when there is data left to send. Many systems report sockets as writable frequently; keeping writable interest registered with nothing to send causes unnecessary event loop wakeups.

### 6.3. Pseudocode for non-blocking read

```text
on_readable():
    repeat:
        n = recv(socket, temporary_buffer)

        if n > 0:
            append bytes to input_buffer
            parse every complete message available
            continue while more data can be read

        if n == 0:
            mark peer_send_direction_closed
            process remaining buffered bytes
            reject incomplete frame if protocol requires more bytes
            return

        if error is EAGAIN/EWOULDBLOCK:
            return and wait for next readable event

        if error is EINTR:
            retry according to platform/API rules

        otherwise:
            fail connection
```

In an event loop, reading repeatedly until `EAGAIN` drains all currently available data without blocking. The parser only processes messages once enough bytes are available according to framing; incomplete data remains in the input buffer until the next readable event.

## 7. C example: sending and receiving completely

The following code illustrates POSIX loops for a blocking socket. It handles EOF, `EINTR`, and other errors. In a real application, add deadlines/timeouts and appropriate cancellation policies.

```c
#include <errno.h>
#include <stddef.h>
#include <sys/socket.h>

/* Return 0 when completely read, 1 on EOF before completion, -1 on error. */
int recv_exact(int fd, void *buffer, size_t length) {
    unsigned char *p = (unsigned char *)buffer;
    size_t offset = 0;

    while (offset < length) {
        ssize_t n = recv(fd, p + offset, length - offset, 0);

        if (n > 0) {
            offset += (size_t)n;
            continue;
        }

        if (n == 0) {
            return 1; /* peer sent FIN; current data may be incomplete */
        }

        if (errno == EINTR) {
            continue;
        }

        return -1;
    }

    return 0;
}

/* Return 0 when completely sent, -1 on error or if the connection is no longer writable. */
int send_all(int fd, const void *buffer, size_t length) {
    const unsigned char *p = (const unsigned char *)buffer;
    size_t offset = 0;

    while (offset < length) {
        ssize_t n = send(fd, p + offset, length - offset, 0);

        if (n > 0) {
            offset += (size_t)n;
            continue;
        }

        if (n < 0 && errno == EINTR) {
            continue;
        }

        /* n == 0 or other error: caller must handle the connection. */
        return -1;
    }

    return 0;
}
```

`recv_exact()` returns a distinct code for EOF before completion so the caller can distinguish it from system errors. `send_all()` does not resend from the beginning after a partial write; it continues from the advanced offset. For non-blocking sockets, both functions need adaptation to handle `EAGAIN`/`EWOULDBLOCK` via readiness notifications instead of failing immediately.

## 8. Common programming mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Calling `recv(N)` once and assuming N bytes were received | Parser reads a truncated header/payload or processes incomplete data | Loop until N bytes arrive or use an accumulation buffer. |
| Calling `send(data)` once and ignoring the return value | The tail of the data is never sent | Continue from the offset or use `sendall()` on blocking sockets. |
| Resending the entire buffer after a partial `send()` | Leading bytes are duplicated in the stream | Send only the remaining slice starting at the offset. |
| Treating `recv() == b""` as temporarily no data | Loop may misbehave or wait forever | Treat it as EOF on the peer's send direction. |
| Treating `BlockingIOError` as peer closure | Unnecessary connection teardown | Wait for socket readiness and retry. |
| Not capping length-prefix values | Peer can force excessive memory allocation | Validate against a maximum length before allocating/reading the payload. |
| Discarding bytes after the delimiter | Subsequent messages are lost | Retain leftover bytes in the buffer and parse them next. |
| Retrying an entire message after a send error without IDs/idempotency | Server may execute an operation twice | Design application-layer confirmations and safe retries. |
| Using a fresh timeout per byte/chunk | A slow peer can hold the connection open indefinitely | Enforce an overall deadline for the operation/message. |

## 9. Diagnosing partial reads or partial writes

### 9.1. Application-side observation

Emit structured logs for each I/O operation:

- Number of bytes the application wanted to read/write.
- Actual byte count returned by `recv()` or `send()`.
- Current offset and remaining bytes.
- Start/end timestamps, deadlines, and timeouts.
- EOF, reset, timeout, or system error status.
- Message ID or frame length if the protocol uses framing.

Avoid logging sensitive payloads unnecessarily. Byte counts, offsets, and status codes are usually sufficient to spot loop bugs.

### 9.2. Observing with Wireshark

Wireshark can show TCP segments, sequence numbers, ACKs, payload lengths, retransmissions, and FIN/RST flags. Useful display filters:

```text
tcp.stream eq 0
tcp.len > 0
tcp.analysis.retransmission
tcp.flags.fin == 1
tcp.flags.reset == 1
```

A packet capture shows what data appeared at a particular observation point, but you cannot directly deduce how many bytes a single `recv()` call returned inside the process. Diagnosing partial reads requires correlating application logs with the capture.

### 9.3. Distinguishing normal partial reads from packet loss

A `recv()` call returning fewer bytes does not by itself prove packet loss. Data can arrive in multiple segments or be read by the application before the rest arrives. Only when there are signs of sequence gaps, retransmissions, timeouts, or protocol errors is loss investigation warranted.

Conversely, a packet capture might show segments arriving at the host while the application has not read them yet due to scheduling, buffering, or processing logic. That is an application or OS issue, not necessarily a network issue.

### 9.4. Investigation checklist

1. Identify whether the application protocol uses length-prefix, delimiter, fixed-length, or EOF framing.
2. Record expected bytes, bytes received/sent, and remaining offset.
3. Verify that the loop resumes at the exact right position after every partial read/write.
4. Distinguish EOF, timeout, `EAGAIN`/`EWOULDBLOCK`, `EINTR`, and connection errors.
5. Check message size limits and whether the parser retains leftover bytes.
6. Correlate application logs with sequence numbers, ACKs, and retransmissions in packet captures.
7. Test split data, coalesced messages, mid-stream peer closes, and timeouts.

## 10. Self-check

**Scenario 1:** An application calls `recv(4096)` and receives 700 bytes. Is this a TCP error?

**Hint:** No. `recv()` returns at most the requested number of bytes and may return fewer. If the protocol requires 4,096 bytes, the application must keep reading.

**Scenario 2:** `send()` is called with a 10,000-byte buffer and returns 6,000. Where must the next send begin?

**Hint:** Start at offset 6,000 and send only the remaining 4,000 bytes. Resending from the beginning would duplicate the 6,000 already-accepted bytes.

**Scenario 3:** A length-prefix header declares a 500-byte payload, but the peer closes after sending 350 bytes. How should the application handle this?

**Hint:** Treat this as a mid-frame EOF and report an incomplete message. Do not process the 350 bytes as a valid 500-byte payload.

**Scenario 4:** A non-blocking socket returns `EAGAIN` on `recv()`. Should the connection be closed?

**Hint:** No. This status means there is currently no data to read. Wait until the socket is readable and try again.

**Scenario 5:** A single `recv()` returns two complete delimiter-framed messages plus part of a third message. What should the parser do?

**Hint:** Process the two complete messages, keep the remaining bytes in the buffer, and continue reading until the third message is complete.

## Conclusion

TCP only guarantees an ordered byte stream; it does not guarantee that a single `recv()` obtains all the data an application wants or that a single `send()` accepts the entire buffer. For fixed-size data, loop reading until N bytes arrive and detect mid-stream EOF. When sending with low-level APIs, resume from the sent offset; on Python blocking sockets you can use `sendall()`. Combining I/O loops with explicit framing, size limits, deadlines, and proper handling of EOF/errors/non-blocking states prevents TCP applications from dropping or duplicating data.
