# Partial Reads and Writes and Designing Message Framing

When two programs communicate over TCP, a single `send()` call does not necessarily transmit all of the data, and a single `recv()` call does not necessarily receive all the data the application wants. TCP provides an **ordered byte stream**; it does not provide application-level message boundaries. Therefore, programs must handle partial reads/writes and determine the start and end of each message themselves.

Ignoring these two issues can cause an application to process incomplete data, accidentally merge two messages, or wait indefinitely even though part of the data has already arrived. This lesson explains the causes, how to write read/write loops, message framing strategies, and how to build a safe parser.

## 1. TCP Transmits a Byte Stream, Not Individual Messages

TCP is a connection-oriented protocol. Once a connection is established, both endpoints exchange an ordered byte stream. TCP guarantees that data is delivered to the receiving application in the byte order sent while the connection is operating normally; TCP does not preserve boundaries between application send calls.

Suppose an application sends three messages:

```text
send("HELLO")
send("WORLD")
send("BYE")
```

The receiving application may observe the data in any of the following segmentations, as long as byte order is preserved:

```text
recv call 1: "HEL"
recv call 2: "LOWOR"
recv call 3: "LDBYE"
```

Or:

```text
recv call 1: "HELLOWORLDBYE"
```

Both cases are valid. One `send()` may be received across multiple `recv()` calls, and data from multiple `send()` calls may appear in a single `recv()`.

```mermaid
flowchart LR
    subgraph Sender[Sending application]
        A[send HELLO]
        B[send WORLD]
        C[send BYE]
    end
    A --> S[TCP byte stream<br/>HELLOWORLDBYE]
    B --> S
    C --> S
    S --> R1[recv: HEL]
    S --> R2[recv: LOWOR]
    S --> R3[recv: LDBYE]
```

TCP divides data into segments for transmission over the network, but segment boundaries are also not application message boundaries. Applications should not rely on packet sizes, buffer sizes, or the number of `send()` calls to infer that a message is complete.

## 2. Why Can a Read Return Only Partial Data?

The call `recv(socket, buffer, length, flags)` requests up to `length` bytes. It can return as soon as a positive amount of data is available, even if that amount is smaller than `length`.

Common causes:

- Only part of the data has arrived at the receiving socket; the rest is still in transit over the network.
- The kernel already has some bytes in the receive buffer and returns that amount to the application.
- The application's buffer is larger than the number of bytes currently available.
- The socket is in non-blocking mode and no further data is currently available to read.
- The connection is closed after only part of a message was received.

For TCP sockets, the return value of `recv()` is typically interpreted as follows:

| Value | Meaning | Typical Handling |
| --- | --- | --- |
| `n > 0` | Received `n` bytes | Process only the actual bytes received; keep accumulating if more are needed. |
| `n == 0` | Peer has closed its sending direction in an orderly way (EOF) | End the read stream; check whether any message is incomplete. |
| `n < 0`, `errno == EINTR` | Call interrupted by a signal | Retry if the operation is still needed. |
| `n < 0`, `errno == EAGAIN` or `EWOULDBLOCK` | Non-blocking socket currently has no data | Wait for a read event and retry; do not treat as EOF. |
| Other error | Socket or connection error | Record the error and handle according to connection state. |

`recv()` returning `0` on TCP signals EOF for the receive direction. In a bidirectional connection, the peer may have stopped sending while still able to receive data from the local application; this is a half-close state. The application must decide whether to continue sending responses or close the connection completely.

## 3. Why Can a Write Send Only Partial Data?

The call `send(socket, buffer, length, flags)` attempts to transfer up to `length` bytes into the socket's send path. A positive return value indicates how many bytes were accepted, which may be fewer than requested.

This can happen when:

- The kernel's send buffer does not have enough free space for all the data.
- A non-blocking socket can accept only part of the data before needing to wait.
- System resources or connection state limit how much data is admitted to the send queue.
- An error or signal occurs after part of the data has already been accepted.

If a program calls `send()` once and ignores the remaining bytes, the message can be truncated. The fix is to maintain the sent offset and continue from the next byte until finished or an unrecoverable error occurs.

```text
Data to send:    [ A B C D E F G H ]
1st send call:   [ A B C ]           -> returns 3
2nd send call:         [ D E F ]     -> returns 3
3rd send call:               [ G H ] -> returns 2

Total bytes sent: 3 + 3 + 2 = 8
```

A successful `send()` return only indicates that the kernel has accepted those bytes into the send path. It does not prove that the remote application has read or processed the message. To know whether business logic has executed, the application protocol needs its own response or acknowledgment.

## 4. Loop to Send All Data

With a blocking socket, an application can write a loop to send until the buffer is exhausted. Python example:

```python
def send_all(sock, data):
    view = memoryview(data)
    sent = 0

    while sent < len(view):
        n = sock.send(view[sent:])
        if n == 0:
            raise ConnectionError("socket closed while sending")
        sent += n
```

`memoryview` allows sending the remaining slice without creating a new copy of all the data on every iteration. If `send()` raises an exception, the program must handle the error according to connection state; it must not assume the entire message was unsent, because part of it may have been accepted in earlier calls.

Python provides `socket.sendall(data)` to loop sending until all data is transferred to the socket or an error occurs. With low-level APIs like `send()` in C, the application must manage the offset itself. When using non-blocking sockets, the loop must also handle `EAGAIN`/`EWOULDBLOCK` by waiting for a writable event via `select`, `poll`, `epoll`, or an equivalent mechanism.

## 5. Loop to Receive an Exact Number of Bytes

If the protocol specifies that exactly `N` bytes are needed, the application can loop until that exact byte count is received. Python example:

```python
def recv_exact(sock, size):
    data = bytearray()

    while len(data) < size:
        chunk = sock.recv(size - len(data))
        if not chunk:
            if not data:
                return None  # EOF before the start of a data field
            raise ConnectionError("EOF in the middle of a field")
        data.extend(chunk)

    return bytes(data)
```

The function above illustrates a blocking socket. If EOF occurs before receiving any bytes of the next field, the function returns `None` to signal a clean connection close at a field boundary. If part of the field was already received before EOF, the data is truncated and a protocol or connection error must be raised.

This function does not handle non-blocking sockets on its own. In non-blocking mode, `recv()` can report `EAGAIN` before enough data arrives; the program must preserve the bytes already received and resume on the next read event, rather than discarding the buffer and starting over.

## 6. Message Framing: How Do We Know Where a Message Ends?

Because TCP only provides a byte stream, the application protocol must define **framing**: how to determine the boundaries and length of each message. A protocol typically chooses one of the following strategies.

### Fixed-Length Messages

Every message always has the exact same number of bytes, such as a 16-byte sensor record. The receiver simply reads 16 bytes for each record.

The advantage is a simple parser with no length field required. The disadvantage is wasted bandwidth when data varies in size, or having to design padding fields and usage rules for short records.

### Delimiter

Messages end with a special byte sequence, such as a newline character `\n` in a line-based text protocol. The receiver accumulates data until it finds the delimiter.

The advantage is readability and suitability for line-oriented protocols. The disadvantage is that if the content can contain the delimiter, the protocol must specify escaping, encoding, or forbid that character in the payload. The parser must also limit line length to prevent the buffer from growing unboundedly.

### Length Prefix

A message starts with a length field, followed by the exact number of payload bytes declared. For example, the first 4 bytes contain the payload length in big-endian, followed by the payload.

```text
+----------------------+------------------------------+
| Length: 4 bytes      | Payload: Length bytes        |
+----------------------+------------------------------+
```

The advantage is support for arbitrary binary payloads and the parser knows how many bytes to read. The disadvantage is having to handle a partially received header, validate the length, and enforce memory limits before allocating.

### Structured Header or TLV

Complex protocols can use a header containing version, message type, flags, length, and TLV (Type-Length-Value) fields. This approach is easier to extend, but requires clear rules on byte order, mandatory fields, optional fields, and version compatibility.

There is no single best framing strategy for every application. Choose based on payload type, extensibility, compatibility requirements, and the complexity the parser can safely manage.

## 7. Example of a 4-Byte Length-Prefix Protocol

Suppose each message has the structure:

```text
+---------------------------+-----------------------------+
| Payload length (uint32)   | Payload                     |
| 4 bytes, network byte order| length bytes               |
+---------------------------+-----------------------------+
```

A `uint32` can represent lengths from 0 to 4,294,967,295. However, an application should not allow all such values if there is no practical need. For instance, setting a maximum limit of 1 MiB helps control memory and reduce abuse risk.

Python example using `struct`:

```python
import struct

MAX_FRAME = 1024 * 1024

def send_frame(sock, payload):
    if len(payload) > MAX_FRAME:
        raise ValueError("frame is too large")

    header = struct.pack("!I", len(payload))
    sock.sendall(header + payload)

def recv_frame(sock):
    header = recv_exact(sock, 4)
    if header is None:
        return None  # connection closed at message boundary

    (length,) = struct.unpack("!I", header)
    if length > MAX_FRAME:
        raise ValueError("frame length exceeds limit")

    payload = recv_exact(sock, length)
    if payload is None:
        raise ConnectionError("missing payload")
    return payload
```

In the example, `!I` specifies a 32-bit unsigned integer in network byte order (big-endian). Both sides must agree on how the length field is encoded. `recv_exact()` reads the full header and payload even if data arrives across multiple `recv()` calls.

The `MAX_FRAME` limit must be checked immediately after reading the header, before allocating memory based on the peer-supplied length. In a real program, you also need to handle timeouts, socket errors, total memory limits across concurrent connections, and policies for closing connections upon receiving invalid frames.

## 8. Incremental Parsers and Parser State

In a server handling many connections, sockets are usually in non-blocking mode and monitored by an event loop. A single readable event does not mean the entire header or payload has arrived. The parser must maintain state across multiple reads.

For a length-prefix protocol, the parser can be modeled with two states:

1. **Read header:** accumulate 4 bytes, decode the length, and validate against limits.
2. **Read payload:** accumulate the declared number of bytes, emit the complete message, and return to the header-reading state.

```mermaid
stateDiagram-v2
    [*] --> ReadHeader
    ReadHeader --> ReadHeader: Incomplete header
    ReadHeader --> ValidateLength: Full header received
    ValidateLength --> ReadPayload: Valid length
    ValidateLength --> Error: Length exceeds limit
    ReadPayload --> ReadPayload: Incomplete payload
    ReadPayload --> EmitFrame: Full payload received
    EmitFrame --> ReadHeader: More bytes may remain
    Error --> [*]
```

A single read may contain part of a header, multiple complete frames, or one complete frame plus part of the next frame's header. Therefore, the parser must not assume each receive corresponds to one frame. It must consume consecutive complete frames in the buffer and retain the trailing incomplete bytes for the next pass.

Commonly used structures include linear buffers, ring buffers, or per-connection buffers. Once a linear buffer consumes the front portion, the program can shift remaining bytes to the beginning; a ring buffer reduces copying operations but must handle the case where a header or payload wraps around the end of the buffer.

For large payloads, it is not necessary to hold the entire frame in RAM. The parser can read in chunks and pass them incrementally to a processor or write them to a file, provided it still accurately tracks frame length and state.

## 9. Non-Blocking Sockets and Backpressure

Blocking sockets can pause the calling thread when read or write conditions are not met. Non-blocking sockets return control immediately; if an operation cannot proceed right now, they report `EAGAIN` or `EWOULDBLOCK`.

In an event loop:

- When a socket is **readable**, read one or more chunks until currently available data is drained or `EAGAIN` is returned.
- When a socket is **writable**, send queued outgoing data until empty or `EAGAIN` is returned.
- If bytes remain unsent, keep the offset and register interest for the next writable event.
- Only stay registered for writable events when there is actually data waiting to be sent; otherwise, the event loop may spin handling writable events with no work to do.

**Backpressure** is the throttling mechanism used when the receiver or processor cannot keep pace with the sender. If the server keeps reading and queueing data without bounds, it can run out of RAM. Applications need to limit buffer sizes, pending frame counts, and in-flight requests, and may pause reading or reject requests when thresholds are exceeded.

Timeouts must also be designed into the protocol. Deadlines can be set for completing the header, completing the payload, or the entire request. A peer sending one byte very slowly can tie up a connection and server memory for a long time without proper deadlines.

## 10. EOF and Mid-Message Connection Close

Connection closure can occur at different points:

- **EOF at a frame boundary:** the sender finished all messages and closed its sending direction. This can be a normal termination.
- **EOF mid-header:** only part of the length field was received. The frame is incomplete and usually must be treated as a protocol error.
- **EOF mid-payload:** the header declared a length, but the connection closed before receiving the full payload. This is truncated data.

Applications must distinguish these three cases. Treating every EOF as normal termination can silently accept truncated messages. Treating every EOF as an error can trigger false alarms when a peer cleanly closes the connection after a valid session.

TCP allows half-closing a connection. For example, a client sends its entire request and calls `shutdown(SHUT_WR)` to signal no more bytes will be sent, while still waiting for the server's response. The server reads until EOF, processes the request, and can still send data back to the client before closing its own sending direction.

## 11. TCP and UDP Handle Data Boundaries Differently

TCP is a byte stream; UDP is a datagram protocol. With UDP, each send creates a separate datagram and datagram boundaries are preserved upon delivery to the receiving application. A single `recvfrom()` call receives one datagram, though too small a receive buffer can truncate the datagram; detection depends on the API and flags used.

| Aspect | TCP | UDP |
| --- | --- | --- |
| Data model | Continuous byte stream | Discrete datagrams |
| Application boundaries | Not preserved; application must frame | Datagram boundaries preserved |
| Ordering | Bytes delivered in stream order | Datagrams may arrive out of order |
| Data loss | TCP retransmits and manages reliable delivery in connection | Datagrams may be lost; application handles if needed |
| Partial read | `recv()` may return fewer bytes than requested | A datagram may be truncated if buffer is too small |
| Size | Stream can be arbitrarily long per protocol and resources | Limited by datagram size and path MTU |

UDP does not require framing to split a continuous TCP stream built from multiple `send()` calls, but datagram payloads still need a format so the application understands the fields. If an application splits a large message across multiple datagrams, it must design sequence numbers, reassembly, missing-fragment detection, and size limits itself.

## 12. Safety When Parsing Messages

Network parsers process peer-supplied data. Do not trust length fields, message types, or contents merely because data arrives over an established connection.

Key principles:

- **Length limits:** enforce limits on frames, headers, strings, and nested structures before allocating memory.
- **Arithmetic checks:** when adding header and payload lengths or multiplying element counts by element size, check for integer overflow before allocating or indexing buffers.
- **Required field validation:** reject invalid message types, unsupported versions, or out-of-range fields.
- **Deadlines and rate limits:** prevent a peer from sending data too slowly or too rapidly to hold resources indefinitely.
- **Consistent error handling:** when the parser detects a malformed frame, close the connection or recover per clear protocol rules; do not keep reading from an indeterminate position.
- **Authentication and encryption:** framing does not replace peer authentication, authorization checks, or TLS when confidentiality and integrity in transit are required.

Never allocate a buffer based on a received 32-bit length and check limits afterward. An attacker could send an enormous value to exhaust memory or overflow size calculations.

## 13. Testing Partial Reads and Writes

A program may work fine on a development machine yet fail when data arrives slowly or split into multiple chunks. Framing tests should actively create varied segmentation scenarios:

1. Send the header byte by byte, then send the payload in small chunks.
2. Send multiple consecutive frames in a single write to test that the parser handles multiple messages in one buffer.
3. Send one complete frame plus part of the next frame's header.
4. Close the connection after every possible byte position in the header and payload to verify truncated-frame detection.
5. Send an empty frame, an exact max-size frame, and an oversized frame.
6. Make the receiver read slowly to test queues and backpressure.
7. Test timeouts, network errors, and request retries when the prior outcome is ambiguous.

A good parser must produce the exact same result whether a byte stream is delivered in one large chunk or many tiny chunks. This is an essential property to test because `recv()` boundaries are not part of the application protocol.

## Key Takeaways

- TCP is a byte stream; boundaries between `send()` calls are not preserved on the receiving side.
- `send()` may transmit fewer bytes than requested and `recv()` may return fewer bytes than the buffer size; applications must track offsets and accumulate data.
- `recv() == 0` signals EOF on the receive direction; distinguish EOF at a frame boundary from EOF mid-header or mid-payload.
- Message framing defines message boundaries using fixed lengths, delimiters, length prefixes, or structured headers.
- Parsers must handle split headers/payloads, multiple frames coalesced in a single read, and limits on peer-supplied sizes.
- Non-blocking sockets require maintaining state across read/write events; backpressure and timeouts protect resources.
- UDP preserves datagram boundaries but does not provide TCP-like ordering or reliability; datagrams can still be lost or truncated if the receive buffer is too small.
