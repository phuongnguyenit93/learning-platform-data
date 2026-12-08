# Content Length Delimiting, Chunked Transfer, and Continuous Data Streaming

An application sending data over TCP cannot assume each socket read corresponds to one message. TCP provides an ordered byte stream; it does not preserve application message boundaries. A single `recv` call may return part of a message, an entire message, or data belonging to multiple consecutive messages. Therefore, the application protocol must specify how the receiver knows where one unit of data ends and the next unit begins.

Three approaches are commonly used. **Length-delimited framing** states in advance how many bytes to read, such as through a Content-Length field or a length prefix. **Chunked transfer** splits content into multiple chunks with individually declared sizes, suitable when data is generated incrementally and the total length is not yet known. **Streaming** allows an application to process data piece by piece as it arrives, potentially over a long duration or without a known total size.

These three concepts are related but not synonymous. Chunked is a specific content-framing mechanism in HTTP/1.1; streaming is a way of organizing the production, transmission, and consumption of data over time; and framing is the rule for determining message boundaries. A stream may use chunked transfer for transport, yet chunk boundaries do not necessarily align with the event or record boundaries the application cares about.

This lesson focuses on designing framing over TCP, fixed-size/length-prefixed/delimiter forms, HTTP Content-Length and chunked transfer coding, how parsers handle incremental data arrival, backpressure, and security flaws when two endpoints interpret boundaries differently.

## Learning objectives

After this lesson, you will be able to:

1. Explain why a TCP byte stream does not preserve application message boundaries.
2. Distinguish fixed-size, length-prefixed, delimiter-based, and connection-close framing.
3. Describe Content-Length and byte-based length counting rules.
4. Explain the structure of HTTP/1.1 chunked transfer coding, including chunk size, data, zero-sized chunk, and trailers.
5. Distinguish chunked transfer coding from HTTP/2/HTTP/3 framing, WebSocket framing, and application-layer streaming.
6. Design an incremental parser capable of handling fragmented or coalesced reads.
7. Explain backpressure, bounded buffers, timeouts, and message size limits.
8. Identify truncation, length overflow, delimiter ambiguity, and HTTP request smuggling bugs.
9. Write an example that safely reads a length-prefixed message from a TCP socket.
10. Choose a framing approach suited to the protocol, workload, and reliability requirements.

## 1. Why is application-layer framing needed?

### 1.1. TCP is a byte stream, not a message protocol

TCP provides a reliable, ordered, full-duplex connection between two endpoints. An application writes bytes into a socket; TCP is responsible for delivering them in order to the receiving side. However, TCP does not record the boundary of each `send` call or each application data object.

Suppose an application sends three messages:

~~~text
send("HELLO")
send("WORLD")
send("BYE")
~~~

The receiving side may read them in any of the following segmentations:

~~~text
recv #1: "HEL"
recv #2: "LOWORLD"
recv #3: "BY"
recv #4: "E"
~~~

Or:

~~~text
recv #1: "HELLOWORLDBYE"
~~~

Both are valid. TCP preserves byte order, but does not guarantee a one-to-one mapping between writes and reads. TCP segment sizes, IP packets, kernel buffers, runtime buffers, and scheduling can all affect how data is delivered to the application.

### 1.2. TCP does not inherently know what constitutes a message

If an application sends the string:

~~~text
PINGPONG
~~~

The receiver cannot tell whether this is one message `PINGPONG` or two messages `PING` and `PONG` unless the protocol defines framing. Both sides must agree on a rule, for example:

- Each message is exactly 8 bytes long.
- Each message has a length field at the beginning.
- Each message ends with a newline character.
- Each message ends when the connection closes.

If the two sides use different rules, the parser will misread data or wait forever.

### 1.3. Framing and message semantics

**Framing** answers: "Which bytes make up this message?"

**Message semantics** answers: "What do those bytes mean?"

For example, a protocol may define a frame consisting of:

~~~text
┌───────────────┬──────────────────────┐
│ Length: 4 B   │ Payload: Length bytes│
└───────────────┴──────────────────────┘
~~~

The Length field specifies the frame boundary; the payload can be JSON, protobuf, binary data, or another format. The parser must complete framing before or concurrently with decoding the payload.

## 2. Ways to determine message boundaries

### 2.1. Fixed-size framing

Every message has the exact same number of bytes. For example, a sensor protocol specifies every message is 32 bytes long.

Advantages:

- Simple parser.
- No length field or terminator needed.
- Easy to compute the offset of the next message.

Limitations:

- Wastes bytes if actual data is shorter.
- Hard to represent variable-length content.
- Requires padding rules and validation of unused bytes.

Example:

~~~text
Frame 1: [ 32 byte ]
Frame 2: [ 32 byte ]
Frame 3: [ 32 byte ]
~~~

Fixed-size framing suits device messages or data structures with stable sizes.

### 2.2. Length-prefixed framing

Each message begins with a length field, followed by the exact number of payload bytes declared.

Example of a 4-byte big-endian length field:

~~~text
┌──────────────────────────────┬───────────────────────┐
│ Length: 4 byte, unsigned BE  │ Payload: Length byte  │
└──────────────────────────────┴───────────────────────┘
~~~

If the length field has value 5, the receiver reads the next 5 payload bytes. Once enough bytes are read, the frame is complete; the following byte starts the next frame.

Advantages:

- Supports variable-sized payloads.
- Requires no special terminating character.
- Payloads can contain any byte, including zero bytes or newlines.
- The parser knows the exact number of bytes to wait for.

Limitations:

- Must read the entire length field before knowing the payload size.
- Must bound length to prevent excessive memory allocation.
- Both sides must agree on field size, signedness, and byte order.
- If the length field is corrupted, the parser can lose synchronization with the rest of the stream.

### 2.3. Delimiter-based framing

Messages end with a special byte sequence, such as a newline:

~~~text
PING\r\n
PONG\r\n
STATUS\r\n
~~~

Advantages:

- Easy to read and debug with text data.
- No need to know the message size upfront.
- Can process line by line as soon as the delimiter appears.

Limitations:

- The payload cannot contain the raw delimiter unless an escaping mechanism exists.
- The parser must handle a delimiter split across multiple `recv` calls.
- Arbitrary binary data is difficult to frame with a simple delimiter.
- Must specify exact CRLF vs. LF rules and escape handling.

SMTP, many line-oriented protocols, and several log formats use line or delimiter framing.

### 2.4. Connection-close delimiting

Some protocols use EOF or closing the connection to signal the end of content. The receiver reads until the peer closes its sending direction.

Advantages:

- Simple when there is only a single piece of content on the connection.
- No length field or delimiter required.

Limitations:

- Cannot easily send multiple independent messages on the same connection.
- Unsuitable for persistent connections that need reuse.
- If the connection drops unexpectedly, it is hard to distinguish normal completion from truncated data without other metadata.
- Closing the send direction can affect the ability to send data back depending on the protocol.

HTTP/1.1 can use close-delimited responses in certain cases, though this is not suitable framing for every kind of content.

### 2.5. Comparison of framing methods

| Framing method | End marker | Advantages | Limitations |
| --- | --- | --- | --- |
| Fixed-size | After N bytes | Simple, low overhead | Fixed size |
| Length-prefixed | Read N bytes per length field | Arbitrary payload, clear parser | Must bound length and handle prefix |
| Delimiter-based | Encounter delimiter | Human-readable, suits text | Requires escaping or forbidding delimiter in payload |
| Connection-close | EOF/FIN | Simple for one-off content | Inconvenient for persistent connections |
| Chunked | Read chunks per individual size until final chunk | No need to know total length upfront | More complex parser, per-chunk overhead |

## 3. Content length is counted in bytes

### 3.1. Bytes are not the same as characters

In network protocols, payload length is normally counted in **bytes (octets)**, not user-perceived characters.

With UTF-8, a character can take from 1 to 4 bytes. For instance, a Vietnamese string with diacritics can have more bytes than Unicode characters.

If sending the string:

~~~text
Xin chào
~~~

Character count and UTF-8 byte count can differ. If the header declares the character count while the receiver reads that many bytes, frame boundaries will be wrong.

Rule: **serialize the payload into bytes first, then calculate the byte length**.

### 3.2. Counting length after encoding

A Python example:

~~~python
message = "Xin chào"
payload = message.encode("utf-8")

print(len(message))
print(len(payload))
~~~

`len(message)` counts string elements in Python's Unicode model; `len(payload)` counts bytes. The protocol's length field must use `len(payload)` if the payload transmitted over the network is UTF-8 bytes.

### 3.3. Byte order

If the length field spans multiple bytes, both endpoints must agree on byte order. Big-endian is commonly referred to as network byte order.

Example of the number 258 in a 16-bit field:

~~~text
Big-endian:     00 02
Little-endian:  02 01
~~~

If the sender encodes little-endian while the receiver decodes big-endian, the receiver will read the wrong size.

### 3.4. Signed and unsigned length

Length fields should generally be defined as unsigned integers with a clear value range. If a signed integer is used, negative values can appear when data is corrupted or misparsed.

Never cast an unvalidated length to a signed integer and use it as an allocation size. Validate that length lies within the allowed range and that total size calculations do not overflow.

## 4. Length-prefixed framing over TCP

### 4.1. Sending procedure

With a protocol using a 4-byte unsigned big-endian length field:

1. Convert application data into payload bytes.
2. Verify the payload does not exceed protocol limits.
3. Encode payload length as 4 big-endian bytes.
4. Send the length field.
5. Send the payload.
6. Optionally send further frames on the same connection.

~~~text
Sender:
Payload = serialize(message)
Length  = uint32_be(byte_length(Payload))

TCP stream:
[Length][Payload][Length][Payload][Length][Payload]...
~~~

Two separate `send` calls do not guarantee two corresponding `recv` calls; the receiver must use a parser to reassemble the data.

### 4.2. Receiving procedure

Receiver:

1. Read the full 4-byte header.
2. Decode the length.
3. Verify the length does not exceed the limit.
4. Read the exact `length` payload bytes.
5. Pass the payload to the application decoding layer.
6. Loop back to read the next frame header.

If the connection closes mid-header or mid-payload, that is an incomplete frame. The partial bytes received must not be treated as a valid message.

### 4.3. Never assume a single recv returns all requested data

Socket APIs may return fewer bytes than requested. An exact-read helper must loop until enough bytes arrive or EOF/error occurs:

~~~python
def recv_exact(sock, size):
    chunks = []
    remaining = size

    while remaining > 0:
        chunk = sock.recv(remaining)

        if not chunk:
            raise EOFError("connection closed before frame completed")

        chunks.append(chunk)
        remaining -= len(chunk)

    return b"".join(chunks)
~~~

This function handles data arriving in multiple pieces. It assumes a blocking socket; with non-blocking sockets or an event loop, the parser must retain partial state and resume as data arrives.

### 4.4. Python example with a 4-byte length frame

~~~python
import struct

HEADER_SIZE = 4
MAX_FRAME_SIZE = 1024 * 1024  # 1 MiB

def recv_exact(sock, size):
    parts = []
    remaining = size

    while remaining:
        part = sock.recv(remaining)
        if not part:
            raise EOFError("incomplete frame")
        parts.append(part)
        remaining -= len(part)

    return b"".join(parts)

def recv_frame(sock):
    header = recv_exact(sock, HEADER_SIZE)
    (length,) = struct.unpack("!I", header)

    if length > MAX_FRAME_SIZE:
        raise ValueError("frame exceeds configured limit")

    payload = recv_exact(sock, length)
    return payload

def send_frame(sock, payload):
    if len(payload) > MAX_FRAME_SIZE:
        raise ValueError("frame exceeds configured limit")

    header = struct.pack("!I", len(payload))
    sock.sendall(header + payload)
~~~

In Python's `struct`, `!` specifies network byte order (big-endian) with standard sizes. `!I` is an unsigned 32-bit integer. `sendall` loops to send the entire buffer or raises an error; plain `send` may send only part of it.

This example uses a 1 MiB limit for illustration. Real applications must choose limits based on protocol, resources, sender authentication, and valid payload sizes. Do not allocate gigabytes solely because a header declares a huge value.

### 4.5. Multiple frames on one connection

After reading one frame, the receiver returns to reading the next header. A receive buffer may contain:

- Less than a full header.
- A full header but an incomplete payload.
- One complete frame plus part of the next frame.
- Multiple complete frames.

The parser must consume the exact bytes of the current frame and retain the remainder for processing the next frame. Never discard leftover bytes just because a single `recv` returned more data than the current frame needed.

## 5. Delimiter-based framing and escaping

### 5.1. Line-based framing

Text line protocols often use CRLF or LF to terminate messages. Example:

~~~text
USER alice\r\n
PASS secret\r\n
QUIT\r\n
~~~

The parser can buffer until it finds the delimiter. When the delimiter is split across two reads—for example, the first ends with CR and the next begins with LF—the parser must combine the two parts properly.

### 5.2. Delimiters inside the payload

If the payload can contain the delimiter, the protocol needs escaping or encoding rules. Some approaches:

- Escape the delimiter using an escape character.
- Use a length prefix for binary payloads.
- Encode the payload as Base64 or an alphabet free of the delimiter.
- Use a structured format with explicit lengths and fields.

Escaping must be defined precisely: how the escape character itself is escaped, whether the delimiter can appear inside an escape sequence, and how to handle a string ending in an escape character.

### 5.3. Do not search for newlines in arbitrary binary data

If a payload can contain arbitrary bytes, searching for a newline byte to terminate a frame will prematurely split data. When sending files, images, or compressed data, use length prefixes, chunk framing, or a clearly structured container format.

## 6. HTTP Content-Length

### 6.1. What is Content-Length?

In HTTP/1.1, the `Content-Length` header declares the number of octets in the message content according to HTTP rules. Its value is an unsigned decimal integer represented as text.

Example:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 25

{"status":"ok","count":3}
~~~

The receiver knows the body length (note: the example body shown is 25 bytes, matching `Content-Length: 25`) and stops reading the body after that exact byte count. Subsequent bytes on a persistent connection can belong to the next response per protocol rules.

The number in the header must match the actual byte length of the body. For UTF-8 content, count bytes after encoding.

### 6.2. When is Content-Length used?

`Content-Length` is suitable when the sender knows the total content size before sending, for example:

- A fully serialized JSON response.
- A file of known size.
- A body generated into a buffer or temporary file before transmission.
- An upload request whose size is known from metadata.

The advantage is that the receiver knows exactly where the body ends and can detect truncation if fewer bytes arrive than declared.

The limitation is that the sender must know the total length before starting transmission. If content is generated incrementally and size is unknown, buffering everything to compute `Content-Length` can consume RAM and increase latency.

### 6.3. Content-Length is not header length

`Content-Length` only describes the byte count of the message content, excluding the status line, headers, and the blank line separating headers from the body. Never add header length to the `Content-Length` value.

`Content-Encoding` such as `gzip` changes the byte representation of the content. When sending compressed content, `Content-Length` must match the byte count of the body transmitted on the wire after content coding, not the byte count of the uncompressed original data.

### 6.4. Content-Length and Transfer-Encoding

In HTTP/1.1, `Transfer-Encoding` describes a transfer coding applied to the message body. When using chunked transfer coding, the total body length does not need to be known beforehand.

A sender must not generate a message containing both `Transfer-Encoding` and `Content-Length`. If a message containing both is received, `Transfer-Encoding` takes precedence in determining framing under HTTP rules, yet this is a security-sensitive condition that must be handled strictly. Differing interpretations between proxies and backends can lead to HTTP request smuggling.

Do not write a custom HTTP parser that simply "picks whichever header it prefers." Use a maintained, standards-compliant HTTP stack, especially when reverse proxies or multiple hops are involved.

## 7. Chunked transfer coding in HTTP/1.1

### 7.1. Why is chunked needed?

A server may generate content incrementally, such as reading records from a database, building a report, or streaming logs. When transmission starts, the server does not yet know the final total size. Waiting to generate the entire body just to compute `Content-Length` increases latency and memory usage.

HTTP/1.1 provides **chunked transfer coding** to transmit a body in multiple chunks. Each chunk carries its own size, allowing the sender to emit parts without knowing the total length upfront.

### 7.2. Structure of a chunked body

General form:

~~~text
<chunk-size in hexadecimal>[; optional extensions]\r\n
<chunk-data bytes>\r\n
<chunk-size>\r\n
<chunk-data bytes>\r\n
...
0\r\n
[optional trailer fields]\r\n
~~~

Components:

1. Chunk size written in hexadecimal.
2. CRLF terminating the size line.
3. Chunk data containing the exact declared number of bytes.
4. CRLF terminating the chunk's data.
5. Chunk size of `0` indicating no more chunk data remains.
6. Optional trailer fields after the zero-sized chunk.
7. An empty CRLF line terminating the trailer section.

### 7.3. Chunked body example

~~~http
HTTP/1.1 200 OK
Content-Type: text/plain
Transfer-Encoding: chunked

5\r\n
Hello\r\n
6\r\n
 World\r\n
0\r\n
\r\n
~~~

The body after decoding the transfer coding is:

~~~text
Hello World
~~~

The first chunk has size 5 bytes; the second chunk has size 6 bytes. The zero-sized chunk ends the body. The visible line breaks in the example are illustrative; actual CRLF consists of carriage return and line feed bytes in the message.

### 7.4. Chunk size is in bytes, not characters

Chunk size is also measured in bytes. If a chunk holds UTF-8 text, the size must equal the encoded byte count. Never take a Unicode character count and write it directly as the chunk size.

A multi-byte character may be split across two chunks. That is not inherently an error: the transport handles bytes; the receiving text decoder must support reassembling bytes across parts before decoding or use an incremental decoder.

### 7.5. Zero-sized chunk and trailers

The zero-sized chunk signals the end of the chunked body. Afterward, the sender may send trailer fields, followed by a blank line terminating the trailers.

Trailers can carry metadata known only after the body is generated, though not every header is permitted or appropriate in trailers. Fields affecting framing, routing, authentication, or content processing must not be arbitrarily moved into trailers. Receivers must follow HTTP trailer field rules and not treat trailers identically to initial headers.

### 7.6. Chunk extensions

A chunk may contain extensions after a semicolon on the size line. Extensions can carry transfer-coding metadata. A parser does not need to understand every extension to find boundaries; it must still parse a valid size and read the exact data byte count. Applications should not rely on optional extensions without clear conventions.

### 7.7. Chunked is a transfer coding, not an application format

Chunk boundaries are solely transfer unit boundaries. They do not necessarily align with:

- A JSON object.
- A line of text.
- A database record.
- A business event.
- A video or audio frame.

HTTP libraries typically strip chunk framing and hand the decoded body to the application. If the application needs event boundaries, it must use its own event format at the payload layer.

## 8. Continuous data streaming

### 8.1. Streaming is incremental processing

**Streaming** is producing, transmitting, and consuming data piece by piece as it becomes ready, rather than waiting for the entire content to be generated or received.

Examples:

- A server reading a large file and sending buffer by buffer.
- A client receiving logs or events over time.
- A service processing audio/video in segments.
- A pipeline reading, decoding, transforming, and writing data.
- An API returning partial results while a model or backend is still generating content.

Streaming can use HTTP `Content-Length` if the total size is known, chunked if using HTTP/1.1 with unknown total length, or another framing mechanism in a custom protocol. Streaming is not the name of a single framing mechanism.

### 8.2. Streaming responses and long-lived connections

A streaming response may keep a connection open to emit many data chunks. The receiver needs to know:

- How to distinguish individual events or records.
- How to detect normal completion.
- How to handle mid-stream errors.
- How to retry or resume if the connection drops.
- Idle timeouts and overall timeouts.
- Buffer limits when the producer outpaces the consumer.

If a body ends only when the connection closes, the receiver must know that EOF is a valid protocol termination for that response. If persistent connections need reuse, prefer explicit framing rather than relying on connection close.

### 8.3. Server-Sent Events (SSE)

SSE is a text streaming format over HTTP, typically using media type `text/event-stream`. Each event consists of field lines such as `data`, `event`, `id`, and terminates with a blank line.

Example:

~~~text
event: progress
id: 17
data: {"percent":40}

event: progress
id: 18
data: {"percent":80}

event: done
data: {"status":"complete"}

~~~

Blank lines separate events according to SSE rules. An SSE HTTP response may be transported using HTTP/1.1 chunked transfer coding when appropriate, yet chunk boundaries are not event boundaries. Clients must parse the SSE format after HTTP transfer framing has been stripped.

### 8.4. WebSocket

WebSocket provides a full-duplex channel over a single connection after its handshake. WebSocket has its own framing with frame headers, opcodes, payload lengths, and masking/control frame rules.

Do not equate WebSocket frames with HTTP chunks. HTTP/1.1 chunked transfer coding frames HTTP message bodies; WebSocket frames serve the WebSocket protocol after upgrading the connection. WebSocket also has a message concept that may span one or more frames.

### 8.5. HTTP/2 and HTTP/3

HTTP/2 uses binary frames, where `DATA` frames carry stream content. Stream completion is indicated by the `END_STREAM` flag per protocol rules. HTTP/2 does not use HTTP/1.1 chunked transfer coding to frame bodies.

HTTP/3 uses QUIC streams and HTTP/3 frames. Stream/frame boundaries are handled by their respective protocols; HTTP/1.1-style chunked transfer coding is not used.

Therefore, do not inject a `Transfer-Encoding: chunked` header in HTTP/2 or HTTP/3. Modern HTTP libraries automatically select framing according to the protocol version.

## 9. Incremental parsers

### 9.1. Parsers must preserve state across reads

Because data arrives incrementally, a parser must maintain state across multiple `recv` calls or callbacks. For a length-prefixed protocol, a simple state machine might have:

- **READ_HEADER:** accumulate all bytes of the length field.
- **VALIDATE_LENGTH:** decode and check bounds.
- **READ_PAYLOAD:** accumulate all payload bytes.
- **DELIVER_FRAME:** deliver the completed frame to the application layer.
- **ERROR/CLOSED:** handle malformed frames or connection close.

~~~mermaid
stateDiagram-v2
    [*] --> ReadHeader
    ReadHeader --> ValidateLength: full header
    ValidateLength --> ReadPayload: valid length
    ValidateLength --> Error: length exceeds limit
    ReadPayload --> Deliver: full payload
    ReadPayload --> Closed: EOF before complete
    Deliver --> ReadHeader: more data follows
    Error --> [*]
    Closed --> [*]
~~~

A parser must never assume a header or payload always arrives in one callback. It must handle every possible split point.

### 9.2. Buffering and leftover data

Suppose a parser expects a 10-byte payload, while the current buffer holds 14 bytes. It consumes exactly 10 bytes for the current frame, emits the frame, and retains the 4 leftover bytes to start the next frame.

If a parser clears the entire buffer after emitting a frame, it will lose bytes belonging to the next frame. This is a common bug when writing stream parsers from scratch.

### 9.3. Backpressure

If a producer sends data faster than a consumer processes it, buffers grow. **Backpressure** is a flow-regulation mechanism ensuring production rate does not persistently exceed consumption capacity.

Common techniques:

- Use bounded buffers and pause reading when buffers are full.
- Throttle producer speed.
- Leverage transport or protocol flow control.
- Reduce batch sizes or concurrency.
- Drop or reject work when configured limits are exceeded.
- Use bounded queues with explicit overflow policies.

Without backpressure, a slow client can cause a server to accumulate data in RAM until resources are exhausted.

### 9.4. Streaming does not mean zero buffering

Applications still generally need buffers to assemble headers, decode characters, validate frames, handle compression, or pass data between layers. The goal is bounded buffering and incremental processing, not eliminating all buffering.

For UTF-8 data, do not decode fragments independently if a code point might be split across two chunks. Use an incremental decoder or accumulate enough valid bytes before decoding.

## 10. Conceptual HTTP/1.1 chunked parser

A chunked parser must proceed sequentially:

1. Read the chunk-size line up to CRLF.
2. Parse the hex number and any extensions syntactically.
3. Validate the chunk size against allowed limits.
4. If size > 0, read that exact number of chunk data bytes.
5. Read the trailing CRLF after the chunk data.
6. Repeat from step 1.
7. If size == 0, read trailer fields until an empty line.
8. Complete the body.

~~~text
READ_CHUNK_SIZE
       │
       ▼
Parse hex size + validate
       │
   ┌───┴───────────┐
   │ size > 0      │ size = 0
   ▼               ▼
READ_CHUNK_DATA   READ_TRAILERS
   │               │
Read size bytes    Read until empty line
   │               │
Read trailing CRLF │
   │               ▼
   └──> READ_CHUNK_SIZE
                   │
                   ▼
                COMPLETE
~~~

The parser must handle size lines split across reads, fragmented chunk data, incomplete trailers, and mid-stream connection closes. Never use a single `recv` to read an entire chunk.

In real applications, use a battle-tested HTTP parser/library. A full parser must also handle header syntax, transfer coding chains, trailer validation, header limits, connection state, and HTTP compatibility rules.

## 11. Framing and security

### 11.1. Oversized lengths and integer overflow

If a header declares a huge payload, a parser might attempt to allocate excessive memory. If adding header length + payload length overflows, the allocated buffer could be smaller than the actual data written.

Mitigations:

- Enforce `MAX_FRAME_SIZE` based on business requirements.
- Use sufficiently wide integer types and check before addition/multiplication.
- Validate length before allocation.
- Limit total unparsed bytes per connection.
- Apply timeouts for headers and payloads.
- Reject oversized frames instead of trying to drain them indefinitely.

### 11.2. Truncation and incomplete data

If the connection closes before a full header or payload arrives, the frame is truncated. Partial received data must never be passed to the application layer as a valid message.

Distinguish between:

- EOF mid-header: length cannot be determined.
- EOF mid-payload: frame is missing bytes.
- Timeout waiting for the remainder: connection may be slow or stalled.
- Checksum/authentication error at a higher layer: frame has full bytes, but content is invalid.

### 11.3. Delimiter injection

If a parser terminates messages with a newline but payloads are unescaped, an attacker can inject newlines to forge messages or alter command structure.

Specify escaping, encoding, and validation precisely. For binary payloads, length prefixes or structured framing are generally easier to control.

### 11.4. HTTP request smuggling

**HTTP request smuggling** can occur when a proxy and a backend interpret request boundaries differently, especially when handling `Content-Length` and `Transfer-Encoding` inconsistently or dealing with duplicate/ambiguous length headers.

Conceptual example:

- The proxy determines the request body via `Content-Length`.
- The backend prioritizes `Transfer-Encoding: chunked`.
- Both sides disagree on which byte ends the first request.
- Trailing bytes can be interpreted by the backend as the start of the next request.

Consequences can include bypassing access controls, cache poisoning, or corrupting request streams across clients.

Mitigations:

- Use up-to-date, consistently configured proxies and HTTP servers.
- Reject requests having both `Content-Length` and `Transfer-Encoding` per safe policy.
- Reject multiple conflicting `Content-Length` headers or ambiguous framing headers.
- Normalize parsing across hops and avoid writing naive HTTP parsers.
- Test traffic paths through the entire proxy/backend chain, not just individual components.

### 11.5. Chunked bodies and resource exhaustion

Attackers can send millions of tiny chunks, malformed chunk-size lines, huge trailers, or unending bodies. Even if total payload size is modest, parser overhead and processing iterations can cause DoS.

Limit:

- Total body size.
- Individual chunk size.
- Number of chunks.
- Length of chunk-size lines and trailers.
- Total body receive duration and idle time between parts.
- Number of concurrent streaming connections.
- Buffer memory and downstream queues.

## 12. Choosing framing by scenario

| Scenario | Suitable approach to consider | Notes |
| --- | --- | --- |
| Small variable-length binary records | Length prefix | Easy to parse, enforce size limits |
| Fixed-structure sensor messages | Fixed-size | Validate version and padding |
| Text line protocol | CRLF/LF delimiter | Specify escaping and line limits |
| HTTP body of known size | Content-Length | Count bytes after encoding/content coding |
| Incrementally generated HTTP/1.1 response, unknown total size | Chunked transfer coding | Do not also send Content-Length |
| Event stream over HTTP | SSE or suitable event format | Event delimiter is independent of chunk boundaries |
| Interactive bidirectional channel | WebSocket or full-duplex protocol | Use the protocol's framing |
| HTTP/2 or HTTP/3 | Framing handled by HTTP version | Do not use HTTP/1.1 chunked transfer coding |
| Large files or media | Buffered/chunked streaming | Backpressure, resume, and integrity verification |

No single framing approach fits every case. Choose based on upfront length knowledge, persistent connection needs, payload type, latency, memory budget, and compatibility across path components.

## 13. Illustrative pipeline of a response path

Suppose a server generates a report record by record without knowing the total byte count. A pipeline can be organized as:

~~~text
Database cursor
      │ read each record
      ▼
Serializer
      │ produce byte chunk
      ▼
HTTP response writer
      │ HTTP/1.1 chunked if needed
      ▼
TCP socket
      │ byte stream
      ▼
Client HTTP parser
      │ decode transfer framing
      ▼
Application stream reader
      │ parse record/event
      ▼
UI or file writer
~~~

Each layer has a clear responsibility:

- The database cursor avoids loading the entire result set into RAM.
- The serializer converts each record into bytes.
- The HTTP writer chooses framing suited to the HTTP version.
- TCP delivers bytes in order.
- The HTTP parser strips HTTP framing.
- The application parser determines record/event boundaries from the payload format.
- The consumer processes or writes incrementally.

If the client processes slowly, backpressure can propagate backward through queues and writers so the server slows down or pauses reading source data.

## 14. Testing parsers and protocols

A solid parser should be tested against varied byte segmentations, not merely the case where all data arrives in one read.

Cases to test:

1. Header arriving one byte at a time.
2. Full header arriving, but payload arriving in multiple parts.
3. A single read containing multiple frames.
4. A single read ending across a boundary between two frames.
5. Empty payload if permitted by protocol.
6. Payload at exact maximum allowed size.
7. Length exceeding the limit.
8. EOF mid-header or mid-payload.
9. Delimiter split across two reads.
10. Escaped delimiter appearing inside payload.
11. Valid chunk sizes, empty chunks, and zero-sized chunk.
12. Chunk data missing trailing CRLF.
13. Trailers missing terminating line or exceeding limits.
14. Timeouts while waiting for headers/body.
15. Content-Length mismatching actual body byte count.
16. Requests with ambiguous or conflicting framing headers.

You can fuzz parsers with random byte streams and run sanitizers to catch memory access bugs. With HTTP, test requests/responses passing through actual proxies, gateways, and backends.

## 15. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Assuming one recv returns one complete message | Parser drops or mismerges data | Read exact byte counts or use an incremental parser |
| Assuming one send maps to one recv | Lost message boundaries | Use application-layer framing |
| Counting characters instead of bytes | Receiver slices payload wrong, especially UTF-8 | Encode first, then measure byte length |
| No length bounds | Excessive allocation or DoS | Enforce `MAX_FRAME_SIZE` and check overflow |
| Clearing buffer after one frame | Loses bytes of the next frame | Retain leftover data |
| Searching for newlines in binary payloads | Premature frame truncation | Use length prefixes or escaping |
| Wrong Content-Length after compression | Body truncated or parser desynced | Count actual transmitted body bytes |
| Treating chunk boundaries as event boundaries | Misparsed streaming records | Use separate framing at the payload layer |
| Failing to read zero-sized chunk/trailers | HTTP body not properly terminated | Follow full chunked parser rules |
| No backpressure | Unbounded buffer growth | Bounded queues and flow control |
| Proxy/backend parsing mismatch | HTTP request smuggling | Normalize and use safe parsers |
| Treating EOF as always valid completion | Accepting truncated bodies | Rely on framing and protocol state |

## 16. Self-check exercises

### Exercise 1: TCP and message boundaries

A sender calls `send` twice, sending `HELLO` and `WORLD` respectively. The receiver calls `recv` once and receives `HELLOWORLD`. Does this violate TCP?

**Hint:** No. TCP preserves byte order, not individual `send` call boundaries.

### Exercise 2: byte-based length

A Unicode string has 8 characters, while UTF-8 encoding produces 12 bytes. What value must be written into a byte-oriented protocol's length field?

**Hint:** Write 12, because the receiver needs to read the exact number of payload bytes.

### Exercise 3: length prefix

A protocol uses a 2-byte unsigned big-endian header. The payload is 258 bytes long. What are the two header bytes?

**Hint:** 258 decimal = `0x0102`, so the header is `01 02`.

### Exercise 4: partial recv

A frame has a 100-byte payload. The first `recv` returns only 40 payload bytes. What should the parser do?

**Hint:** Keep the 40 bytes and keep reading the remaining 60 bytes; do not emit the frame to the application layer yet.

### Exercise 5: Content-Length

A server sends UTF-8 JSON and declares `Content-Length` equal to the character count. Why can this fail?

**Hint:** Some UTF-8 characters occupy multiple bytes. `Content-Length` requires the actual body octet count.

### Exercise 6: chunked transfer

A chunk has hex size `10`. How many bytes of chunk data are there?

**Hint:** `0x10` = 16 bytes. Chunk sizes use hexadecimal.

### Exercise 7: zero-sized chunk

In an HTTP/1.1 chunked body, what does the `0` CRLF line signify?

**Hint:** No more chunk data remains; the parser proceeds to read trailer fields if present, then finishes the body at the blank line.

### Exercise 8: chunk boundary vs. event boundary

An SSE event is transmitted across two HTTP chunks. May the client treat each chunk as a separate event?

**Hint:** No. HTTP transfer framing and SSE event framing are two separate layers. The client parses events per the SSE format after stripping HTTP body framing.

### Exercise 9: backpressure

A server produces 50 MB of data per second while a client processes only 5 MB per second. What happens if the server buffers infinitely?

**Hint:** The buffer grows continuously and can exhaust RAM. Backpressure, bounded queues, rate limiting, or drop/reject policies are needed.

### Exercise 10: request smuggling

A proxy uses `Content-Length` while the backend uses `Transfer-Encoding` to determine the body. Why is this dangerous?

**Hint:** The two components may disagree on request boundaries, allowing leftover bytes to be interpreted as another request. Consistent parsing and rejecting ambiguous framing are required.

## 17. Key terminology

| Term | Meaning |
| --- | --- |
| **TCP byte stream** | Ordered stream of bytes without preserving application message boundaries |
| **Framing** | Rules determining where a frame/message starts and ends |
| **Fixed-size framing** | Every frame has a fixed byte size |
| **Length-prefixed framing** | Leading field declares the number of payload bytes |
| **Delimiter-based framing** | Uses a special byte sequence to end a message |
| **Content-Length** | HTTP header declaring the number of octets in message content |
| **Transfer-Encoding** | HTTP mechanism applying transfer coding to the message body |
| **Chunked transfer coding** | Splits an HTTP/1.1 body into individually sized chunks |
| **Chunk extension** | Optional metadata on the chunk-size line |
| **Trailer fields** | Metadata fields following the zero-sized chunk |
| **Streaming** | Producing, transmitting, and processing data incrementally |
| **Incremental parser** | A parser maintaining state across multiple data chunks |
| **Backpressure** | Regulating producers according to downstream consumption capacity |
| **Bounded buffer** | A buffer with a capped capacity |
| **SSE** | Server-Sent Events, an event streaming format over HTTP |
| **WebSocket** | Full-duplex protocol with its own framing |
| **HTTP/2 DATA frame** | Frame carrying stream content in HTTP/2 |
| **Truncation** | Data cut short before the frame/body completes |
| **Request smuggling** | Exploiting framing parser discrepancies between proxies and backends |
| **Length overflow** | Integer overflow when handling size fields |

When designing an application protocol, clearly specify **byte units, how length is known, frame boundaries, termination conditions, and resource limits**. TCP only delivers ordered bytes; the application must handle framing itself. `Content-Length` fits when size is known upfront; chunked transfer coding fits HTTP/1.1 bodies generated incrementally; streaming enables processing data as it arrives, though parsers, buffers, and backpressure remain essential. A reliable protocol must properly handle fragmented data, coalesced data, mid-stream EOF, and all invalid size cases.
