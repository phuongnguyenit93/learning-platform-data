# Message Framing Using Length Prefix, Delimiters, or Fixed Length

TCP provides an **ordered byte stream**; it does not provide message boundaries to the application. If a sender calls `send()` three times to send three messages, the receiver might receive them in one `recv()`, multiple `recv()` calls, or byte groupings that differ from the original sends. The application must define how to determine the start and end of each message. That mechanism is called **message framing**.

Three common approaches are:

- **Fixed-size:** every message has the exact same agreed-upon number of bytes.
- **Delimiter:** each message ends with a special byte sequence, such as a newline.
- **Length-prefix:** a header specifies the number of payload bytes that follow.

No single method is best for every protocol. Fixed-size is easy to parse but inflexible; delimiter-based is human-readable and easy to debug but requires handling delimiters appearing inside the payload; length-prefix supports binary payloads and variable sizes, but the parser must read the header first, validate the length, and enforce memory limits.

## 1. TCP Is a Byte Stream, Not a Message Queue

TCP guarantees bytes are delivered in order when the connection operates normally. TCP does not preserve the boundaries of `send()` or `write()` calls on the sender. One write may be split across multiple segments; multiple writes may be combined into the same segment or read together by the receiver in a single `recv()`.

For example, the sender executes:

```python
sock.sendall(b"HELLO")
sock.sendall(b"WORLD")
sock.sendall(b"BYE!!")
```

The receiver may observe one of the following patterns:

```text
recv #1: b"HELLOWORLDBYE!!"
```

or:

```text
recv #1: b"HEL"
recv #2: b"LOWORLD"
recv #3: b"BYE!!"
```

or any other split as long as the byte stream remains in order. Therefore, never write code assuming a single `recv(1024)` returns exactly one message or returns the full number of bytes requested.

```mermaid
flowchart LR
    A[Sender writes: M1] --> B[TCP byte stream]
    C[Sender writes: M2] --> B
    D[Sender writes: M3] --> B
    B --> E[Receiver read: partial chunks]
    E --> F[Application framing parser]
    F --> G[Message 1]
    F --> H[Message 2]
    F --> I[Message 3]
```

TCP sequence numbers, segment boundaries, packet boundaries, and message boundaries are distinct concepts. Segments can be split or coalesced in transit; packet captures show segments, which are not synonymous with application message boundaries.

TLS also does not restore application protocol message boundaries. TLS records have their own framing at the TLS layer, but an application using a TCP/TLS stream still needs to define framing for its own messages.

## 2. Requirements of a Framing Protocol

A framing scheme must answer:

1. How does the receiver know at which byte the current message starts?
2. What condition determines that a message is complete?
3. Can the payload contain arbitrary bytes or only text?
4. What is the maximum allowed size?
5. How does the parser handle headers/payloads arriving in pieces?
6. How does the parser handle multiple messages arriving back-to-back?
7. What happens if the connection closes mid-message?
8. How are malformed or invalid data detected?

A good protocol defines framing precisely in its specification rather than leaving both sides to guess. Both ends must agree on encoding, byte order, delimiters, escape rules, length semantics, size limits, and error handling.

## 3. Approach 1 — Fixed Length

With fixed-size framing, every message occupies exactly N bytes. The receiver simply reads N bytes to obtain one message; the next N bytes then start the following message.

For example, each record is 16 bytes long:

```text
|---- message 1 ----|---- message 2 ----|---- message 3 ----|
       16 bytes            16 bytes            16 bytes
```

If a message's content is shorter, the protocol can specify padding. If fields have fixed lengths, the parser knows the offset of each field without needing delimiters or length fields.

### Advantages

- Simple parser: reading N bytes yields a record.
- No per-message length header overhead.
- Field offsets can be precomputed, making processing straightforward in embedded systems or binary protocols.
- Easy to detect truncated records when a connection closes before N bytes arrive.

### Limitations

- Short messages still occupy N bytes, wasting bandwidth.
- Messages longer than N bytes require application-layer fragmentation or a different record design.
- Schema changes can alter sizes and cause compatibility issues.
- If the parser loses synchronization by even one byte, subsequent boundaries will be wrong unless a resynchronization mechanism exists.

### Python Example: Reading Fixed-Size Records

The `recv_exactly` function below keeps reading until the requested number of bytes is obtained. If the peer closes the connection before enough bytes arrive, it reports EOF mid-record.

```python
def recv_exactly(sock, size):
    if size < 0:
        raise ValueError("size must not be negative")

    chunks = []
    remaining = size

    while remaining:
        chunk = sock.recv(remaining)
        if chunk == b"":
            if remaining == size:
                return None  # Clean EOF at boundary, zero bytes read
            raise EOFError("connection closed in the middle of a frame")
        chunks.append(chunk)
        remaining -= len(chunk)

    return b"".join(chunks)

FRAME_SIZE = 16

while True:
    frame = recv_exactly(sock, FRAME_SIZE)
    if frame is None:
        break

    process_fixed_frame(frame)
```

The function returns `None` if EOF occurs right at the start of a record—that is, the connection closed cleanly at a message boundary. If EOF occurs after reading part of a record, it raises `EOFError` because the message was truncated. The caller should treat the second case as a protocol error.

## 4. Approach 2 — Delimiter

Delimiter framing ends each message with an agreed-upon byte sequence, such as newline `\n`, CRLF `\r\n`, `|`, or a binary marker. The receiver reads until it finds the delimiter; the bytes before the delimiter form the payload.

Example line-based protocol:

```text
PING\n
SET name=Lan\n
QUIT\n
```

Here, newline marks the end of a message. The sender might write all three lines in one write or multiple writes; the parser still separates messages based on the delimiter.

### Advantages

- Easy to read, debug, and test from a terminal if the payload is text.
- No need to know the message size upfront.
- Each message can be processed as soon as the delimiter appears.
- Well-suited for line-based protocols, log streams, or simple command protocols.

### Limitations

- Payloads cannot ambiguously contain the delimiter unless the protocol defines escaping or encoding.
- The parser must buffer data until a delimiter arrives; a client sending endlessly without terminating can cause unbounded buffer growth.
- Scanning for delimiters in binary payloads can be more complex.
- Text encoding must be handled carefully, especially when multi-byte characters are split across multiple reads.

### Escaping the Delimiter

If a payload needs to contain a newline, the protocol must define how to escape it. For example:

```text
HELLO\n
TEXT=first\\nsecond\n
```

In this example, `\\n` inside the value is interpreted as a literal newline after unescaping, whereas the trailing newline terminates the message. Escape rules must be unambiguous: escaping the escape character itself, handling invalid escape sequences, and specifying decode order. Another option is using Base64 or another encoding for the payload, though that increases size.

### Example: Reading Newline-Terminated Messages

`socket.makefile()` creates a buffered file-like object over the socket. `readline(size)` can read across multiple internal receives; the `size` limit prevents buffering an unbounded line.

```python
MAX_LINE_BYTES = 8192

reader = sock.makefile("rb")

while True:
    line = reader.readline(MAX_LINE_BYTES + 1)

    if line == b"":
        # EOF at message boundary
        break

    if not line.endswith(b"\n"):
        # Hit limit or EOF before delimiter
        raise ValueError("line too long or delimiter missing")

    payload = line[:-1]
    if payload.endswith(b"\r"):
        payload = payload[:-1]  # accept CRLF

    process_line(payload)
```

The example above illustrates a protocol where each message ends with LF or CRLF. In a real application, distinguish an overly long line from EOF before the delimiter by checking EOF state and byte counts. Also manage the file wrapper's lifecycle properly; never call `recv()` directly on the socket concurrently while a buffered reader manages the same byte stream.

## 5. Approach 3 — Length Prefix

Length-prefix framing places a length field before the payload. The receiver reads the full header, decodes the length, validates limits, and then reads the exact number of announced payload bytes.

Example 4-byte unsigned integer header in network byte order (big-endian):

```text
+----------------------+--------------------------+
| Length: 4 bytes      | Payload: Length bytes    |
| unsigned, big-endian | arbitrary bytes          |
+----------------------+--------------------------+
```

If length equals 5, the frame looks like:

```text
00 00 00 05 48 45 4C 4C 4F
|---- header ----| |--HELLO--|
```

The first four bytes represent the number 5; the next five bytes are the payload `HELLO`. The header does not have to be 4 bytes. A protocol can use 1, 2, 4, or 8 bytes, varints, or a composite header; what matters is that both ends agree on format and limits.

### Advantages

- Supports arbitrary binary payloads without reserving a byte as a delimiter.
- Variable-size messages.
- Receiver knows upfront how many bytes to read once the header arrives.
- Easy to skip or route messages by length and type if the header includes extra fields.

### Limitations

- Requires reading the header before the payload.
- Parser must handle headers arriving in fragments.
- An invalid or spoofed length can trick the receiver into allocating excessive memory.
- If the length field is corrupted, the parser can lose synchronization with subsequent frames.
- Must specify clearly whether length counts only the payload or includes the header.

### Python Example: 4-Byte Header and Payload

```python
import struct

HEADER_SIZE = 4
MAX_FRAME_SIZE = 1 * 1024 * 1024  # 1 MiB

def recv_exactly(sock, size):
    if size < 0:
        raise ValueError("size must not be negative")

    chunks = []
    remaining = size

    while remaining > 0:
        chunk = sock.recv(remaining)
        if chunk == b"":
            if remaining == size:
                return None  # Clean EOF at boundary, zero bytes read
            raise EOFError("connection closed during frame")
        chunks.append(chunk)
        remaining -= len(chunk)

    return b"".join(chunks)

def recv_frame(sock):
    header = recv_exactly(sock, HEADER_SIZE)
    if header is None:
        return None  # Clean EOF at frame boundary

    (payload_length,) = struct.unpack("!I", header)

    if payload_length > MAX_FRAME_SIZE:
        raise ValueError("frame exceeds maximum allowed size")

    payload = recv_exactly(sock, payload_length)
    if payload is None:
        raise EOFError("connection closed before payload arrived")
    return payload

def send_frame(sock, payload):
    if len(payload) > MAX_FRAME_SIZE:
        raise ValueError("frame exceeds maximum allowed size")

    header = struct.pack("!I", len(payload))
    sock.sendall(header + payload)
```

`!I` in `struct` means an unsigned 32-bit integer in network byte order (big-endian). In this example, length counts only the payload bytes, excluding the 4-byte header. `sendall()` keeps sending until the entire buffer is accepted by the socket API or an error occurs; a single `send()` does not have this guarantee.

This example is an illustrative baseline. In production, treat EOF at the start of a frame as valid closure if the protocol permits, whereas EOF mid-header or mid-payload is a truncated frame. Enforce timeouts/deadlines for both header and payload, handle exceptions, and close the connection on invalid framing.

## 6. Why Must Partial Reads and Partial Writes Be Handled?

`recv(n)` returns at most `n` bytes; it does not promise to return all `n` bytes. It can return fewer because only part of the data is currently available. If the peer closes the connection gracefully and no bytes remain, `recv()` returns `b""`.

Similarly, `send(data)` may transmit only part of the buffer. For blocking sockets, `sendall(data)` is a convenient way to request sending all data; it may block and may raise an exception if the connection fails. For non-blocking sockets, the application must track bytes sent and continue when the socket becomes writable.

Never treat the byte count returned by a single `recv()` as the message length unless the framing protocol explicitly defines it that way—TCP does not.

## 7. Multiple Messages in One Read (Coalescing)

A receiver may receive multiple frames in the same chunk. The parser must keep extracting frames until the buffer no longer holds enough data for a complete frame.

Length-prefix example:

```text
Buffer: [len=3][ABC][len=4][WXYZ][len=2][OK]
         |------ frame 1 ------|
                              |------- frame 2 -------|
                                                     |---- frame 3 ----|
```

A single `recv()` may return this entire buffer. The parser must emit three separate messages rather than merging them into one.

Conversely, a single frame may arrive across multiple reads:

```text
Read #1: [len byte 1][len byte 2]
Read #2: [len byte 3][len byte 4][payload part]
Read #3: [remaining payload]
```

The parser must maintain state across reads and only deliver a message to the application once both the complete header and payload have arrived.

## 8. Streaming Parsers and State to Maintain

An incremental parser typically maintains:

- A buffer of bytes received but not yet consumed.
- Current state: waiting for header, waiting for payload, or at a message boundary.
- Current frame length once the header has been decoded.
- Maximum limits and deadlines.
- Error/connection closure state.

For length-prefix, the flow is:

```mermaid
flowchart TD
    A[Receive more bytes] --> B{Enough for header?}
    B -->|No| A
    B -->|Yes| C[Decode length]
    C --> D{Length valid and <= max?}
    D -->|No| E[Protocol error, close connection]
    D -->|Yes| F{Enough for payload?}
    F -->|No| A
    F -->|Yes| G[Emit message to application]
    G --> H{More bytes in buffer?}
    H -->|Yes| B
    H -->|No| A
```

The parser must handle split headers, split payloads, and back-to-back frames. After emitting a frame, it must continue parsing the remaining bytes in the buffer.

## 9. EOF Boundaries and Framing Errors

EOF means different things depending on parser state:

- EOF when the buffer is empty and the parser is awaiting a new frame: may be normal connection closure if permitted by the protocol.
- EOF mid-fixed-size frame: truncated record.
- EOF mid-length header: impossible to know the frame size.
- EOF after header but before full payload: truncated frame.
- EOF before delimiter: incomplete message, unless the protocol defines EOF itself as a delimiter.

Never silently process an incomplete payload as a complete message. Doing so can corrupt data or introduce parser vulnerabilities. Log the protocol error at an appropriate level, free the buffer, and close the connection if safe resynchronization is impossible.

## 10. Comparison of the Three Methods

| Criterion | Fixed-size | Delimiter | Length-prefix |
|---|---|---|---|
| Message size | Fixed | Variable | Variable |
| Arbitrary binary payload | Yes | Needs escaping/encoding | Yes |
| Framing overhead | No length/delimiter needed for pure fixed-size records | Delimiter and potential escaping | Length header |
| Parser | Read N bytes | Scan for delimiter | Read header then payload |
| Manual reading/debugging | Moderate | Easy if text | Harder with binary headers |
| Main risk | Desynchronization on missing bytes | Delimiter in payload, unbounded buffer | Invalid/oversized length, allocation DoS |
| Suitable use cases | Device records, fixed telemetry | Line protocols, text commands | RPC, binary protocols, variable messages |

## 11. Choosing the Width and Byte Order of the Length Field

If using length-prefix, the specification must determine:

- How many bytes long the header is.
- Signed or unsigned integer.
- Big-endian or little-endian byte order.
- Whether length counts only the payload or the entire frame.
- Unit is bytes, not characters.
- Minimum and maximum values.
- Whether empty payloads are allowed.
- How version or message type is handled if the header has extra fields.

Examples:

| Header | Max value if unsigned | Notes |
|---|---:|---|
| 1 byte | 255 bytes | Very small, suitable for short messages |
| 2 bytes | 65,535 bytes | Suitable for small/medium payloads |
| 4 bytes | 4,294,967,295 bytes | Large range; must enforce a lower max per policy |
| 8 bytes | Very large | Requires special care with allocation and overflow |

A 4-byte length field can represent payloads up to nearly 4 GiB, but that does not mean the server should accept payloads that large. Application limits are usually much smaller and must be checked before allocating or reading the payload.

Network byte order usually uses big-endian. `struct.pack("!I", n)` and `struct.unpack("!I", bytes)` in Python ensure both ends use the same representation. Do not rely on native CPU byte order because client and server may run on different architectures.

## 12. Delimiters and Text Encoding

For text protocols, delimiters are typically LF (`\n`) or CRLF (`\r\n`). You need to specify:

- Are both LF and CRLF accepted, or only one form?
- Is the delimiter part of the payload or stripped during parsing?
- Is the payload decoded as UTF-8 after splitting bytes or before?
- Can newline bytes appear inside the payload?
- Is there a maximum line length?

UTF-8 uses multi-byte characters. A character can be split across two `recv()` calls, so do not decode individual chunks independently if a chunk might be incomplete. Buffer bytes until the delimiter is found, then decode the full payload using the specified encoding. If the protocol allows multi-line text payloads, appropriate delimiters or escaping are required.

## 13. Pipelining and Processing Order

TCP preserves byte order, but the application must still specify message and response ordering:

- If a client sends multiple consecutive requests on one connection, the parser must emit them in byte-stream order.
- The server may process requests in parallel, but if the protocol requires responses in request order, responses must be reordered before writing.
- If responses include a request ID, the protocol may allow out-of-order responses; the client must correlate IDs properly.
- Do not allow multiple threads to write concurrently directly to the same TCP stream without serialization, as frame bytes can interleave.

For example, two threads calling `sendall()` on one socket do not automatically guarantee all of frame A is written before all of frame B. A writer queue or lock wrapping the write of a complete frame is needed. A single reader typically owns the parser to avoid two threads consuming bytes simultaneously and corrupting framing.

## 14. Size Limits and Preventing Parser Exhaustion

Framing is an input trust boundary. A client could send a huge length or never send the full payload. The server must protect memory and time:

- Validate length immediately after reading the full header.
- Reject lengths exceeding `MAX_FRAME_SIZE` before allocating a buffer.
- Set a read timeout and an absolute deadline for the entire frame.
- Cap total buffered bytes per connection and server-wide.
- Cap pending frames with bounded queues.
- Rate-limit messages per second if the workload requires rate control.
- Treat EOF mid-frame as a protocol error.
- Do not continue parsing after a framing error without a reliable resynchronization rule.

Never allocate `bytearray(payload_length)` before validating the length. A spoofed header could trigger a massive memory allocation and cause resource exhaustion.

## 15. Backpressure When Messages Arrive Faster Than Processing Speed

A parser can read frames faster than the application processes them. If it keeps parsing and pushing messages into an unbounded queue, memory will grow even when framing is correct.

Countermeasures:

- Bounded queues for parsed messages.
- Pause reading from the socket when the downstream queue is full so the TCP receive window creates backpressure.
- Cap the number of concurrently processed requests.
- Set deadlines and cancellation for processing tasks.
- Reject or close the connection when policy limits are exceeded.
- Do not hold parser locks while waiting on databases or long business processing.

Backpressure must be designed end-to-end: socket reader, parser, worker pool, and downstream. Bounding only the parser buffer without bounding downstream queues can still exhaust memory.

## 16. Choosing Delimiter, Length-Prefix, or Fixed-Size in Practice

Choose fixed-size when records always have a known fixed size, such as fixed telemetry frames or device records with a stable schema. Choose delimiter when messages are lines of text, easy debugging is needed, and payloads have clear escaping rules. Choose length-prefix when payloads are binary or variable-sized, especially for RPCs and protocols with message types.

A protocol can combine multiple techniques:

```text
+---------+----------+-------------------+
| Type    | Length   | Payload           |
| 1 byte  | 4 bytes  | Length bytes      |
+---------+----------+-------------------+
```

For example, a header contains a fixed 1-byte message type and a 4-byte length, followed by the payload. The parser always reads 5 header bytes, validates type/length, then reads the payload. This supports multiple message types but requires versioning and compatibility rules.

## 17. Framing in HTTP and Other Protocols

Real-world application protocols must also define framing:

- HTTP/1.1 uses start-line/header rules and determines body boundaries via semantics such as `Content-Length` or chunked transfer coding; never guess a body ended just because one `recv()` returned fewer bytes.
- HTTP/2 uses frame headers with length and stream identifiers to multiplex multiple streams over one connection.
- Redis RESP uses type markers and lengths to represent data types, bulk strings, and arrays.
- Line-oriented protocols such as SMTP/IMAP use delimiters and dot-stuffing or corresponding framing rules.
- Binary RPCs typically use length-prefix or frame headers with type/flags.

When using HTTP/RPC libraries, let the library's standard parser handle framing. Do not manually parse by searching for `\r\n\r\n` and assuming the remainder of a single read is the entire body.

## 18. Testing a Framing Parser

A parser should be tested against both normal and boundary cases:

1. One message arriving in a single read.
2. Header split byte-by-byte across multiple reads.
3. Payload split across multiple chunks.
4. Multiple messages arriving in the same read.
5. Empty message, if permitted by the protocol.
6. Message of size equal to the maximum.
7. Length greater than the maximum.
8. EOF before header, mid-header, and mid-payload.
9. Delimiter appearing inside payload or malformed escape sequences.
10. Client sending slowly or stalling mid-frame.
11. Multiple concurrent writers on the same connection.
12. Full processing queue triggering backpressure.

Property-based or fuzz testing can generate random chunk splits for the same byte stream. The parser output must be identical regardless of how many reads TCP splits the data into. This is an effective way to catch false assumptions about packet or read boundaries.

## 19. Common Implementation Mistakes

**"One `recv(4096)` is one message."** False. It only returns up to 4096 available bytes; a message can be smaller, larger, or multiple messages at once.

**"One `send()` sends the entire buffer."** False. `send()` may send partially; use `sendall()` for blocking sockets or manage write offsets for non-blocking sockets.

**"The delimiter will never appear in the payload."** You cannot assume this unless the protocol enforces escaping or encoding.

**"If the length field is large, just allocate according to length."** False. You must validate max frame size, integer range, and memory budget first.

**"EOF means the last message is complete."** False unless the protocol defines EOF as a delimiter; EOF mid-frame is truncation.

**"TCP preserves message order, so responses are always in order."** TCP preserves byte order; an application processing concurrently may finish requests out of order and needs a correlation/reordering policy.

**"TLS records are application framing."** False. TLS records protect data at the TLS layer; the application still needs its own message framing.

## 20. Design and Implementation Checklist

Before releasing a TCP protocol:

1. Choose fixed-size, delimiter, or length-prefix based on payload characteristics.
2. Precisely define message boundaries and header format.
3. Specify byte order, encoding, delimiter/escaping, and length semantics.
4. Set maximum frame size and buffer limits.
5. Handle partial reads/writes and multiple frames in one chunk.
6. Distinguish EOF at frame boundaries from EOF mid-frame.
7. Set timeouts/deadlines for headers and full frames.
8. Enforce a single reader/parser owner per byte stream.
9. Serialize frames when multiple tasks send over one connection.
10. Bound queues and apply backpressure when application processing lags.
11. Test random chunking, malformed frames, EOF, and slow clients.
12. Version the protocol and preserve compatibility when evolving schemas.

TCP merely transports an ordered sequence of bytes. Framing is the application protocol's responsibility: fixed-size defines boundaries by byte count, delimiter uses markers, and length-prefix uses a length header. A correct parser must tolerate arbitrary splitting or coalescing of data, validate sizes before allocating, handle EOF/errors explicitly, and apply backpressure when downstream falls behind.
