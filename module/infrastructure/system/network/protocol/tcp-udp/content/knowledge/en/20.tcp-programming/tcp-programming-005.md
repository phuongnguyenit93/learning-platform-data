# Reading Complete Frames, Handling Multiple Frames, and Incomplete Frames

TCP provides an ordered byte stream, not message boundaries. A single `send()` call on the sender does not necessarily correspond to a single `recv()` call on the receiver. Data from one message may be split across multiple reads; conversely, a single read may contain multiple consecutive messages. Applications must define framing and maintain parser state to know when a complete frame has been received.

For example, a client sends two consecutive messages: `HELLO` and `WORLD`. The server might receive all ten bytes in one `recv()`, receive two five-byte reads, or receive arbitrary fragments. If only two bytes of a four-byte header arrive, the server must retain those two bytes and wait for the remainder. If a full payload arrives and another frame follows behind it, the parser must continue processing the next frame from the same buffer.

This lesson focuses on designing frame formats, reading complete headers and payloads, handling multiple frames in one buffer, preserving incomplete frames, detecting EOF mid-frame, enforcing size limits, and implementing parsers for both blocking and non-blocking sockets.

## 1. Why Does TCP Need Framing?

TCP numbers bytes in the stream and guarantees bytes are delivered in order when the connection operates normally. TCP has no idea whether the application is sending a command, a JSON document, a record, or a file. It only transfers bytes.

Suppose an application sends:

~~~text
send("HELLO")
send("WORLD")
~~~

The receiver might observe one of the following:

~~~text
recv() #1: "HELLOWORLD"
~~~

~~~text
recv() #1: "HELLO"
recv() #2: "WORLD"
~~~

~~~text
recv() #1: "HE"
recv() #2: "LLOWOR"
recv() #3: "LD"
~~~

All of these outcomes are valid. Boundaries between `send()` calls are not preserved in the TCP stream. A TCP segment is also not an application message: segments may be split, coalesced, or retransmitted without the application seeing those boundaries.

If an application calls `recv(fd, buffer, 1024, 0)`, the call may return any positive number of currently available bytes, up to 1024. It does not wait for all 1024 bytes, nor does it know whether a message is complete.

**Framing** is the application-layer rule for determining the start and end of each message in the byte stream. The parser reads bytes, identifies complete frames, passes them to application logic, and preserves leftover bytes that are not yet sufficient to form the next frame.

## 2. Three Common Framing Types

There are three fundamental ways to delimit message boundaries:

| Framing type | How termination is determined | Suitable when |
|---|---|---|
| Fixed length | Each frame has a known byte count | Simple records, fixed structure |
| Delimiter | A byte sequence marks the end | Text lines, line-based protocols |
| Length-prefix | Header declares payload byte count | Binary or variable-size messages |

No single type is best for every application. Choose based on data kind, compatibility, size limits, and error handling.

### Fixed-Length Frames

If every record is always 16 bytes long, the parser can emit a frame every 16 bytes. This is simple and requires no length header.

~~~text
Frame 1: [ 16 bytes ]
Frame 2: [ 16 bytes ]
Frame 3: [ 16 bytes ]
~~~

The downside is inflexibility when payloads have variable lengths. Adding new fields or changing structure requires coordinating versions between both ends.

### Delimiter-Terminated Frames

In line-oriented protocols, a newline character can mark the end of a message:

~~~text
LOGIN alice\n
PING\n
QUIT\n
~~~

The parser accumulates bytes until it encounters the delimiter. If payloads can contain newlines, the protocol needs escaping, quoting, or encoding rules to distinguish data newlines from frame-terminating newlines.

### Length-Prefixed Frames

A fixed header declares the payload length:

~~~text
+----------------------+----------------------+
| Length (4 bytes)     | Payload (Length bytes)|
+----------------------+----------------------+
~~~

For example, Length = 5 means five bytes of payload follow the header. The parser must first receive all four header bytes, decode the length, verify limits, and only then wait for the full payload.

Length-prefix suits variable-size binary messages. The header must have clear rules regarding byte order, field width, whether length counts only the payload or the whole frame, and version handling.

## 3. Reading a Complete Frame Does Not Mean Calling `recv()` Once

With a blocking TCP socket, a helper can loop `recv()` until the requested number of bytes is obtained. Example:

~~~c
#include <errno.h>
#include <stddef.h>
#include <sys/types.h>
#include <sys/socket.h>

/*
 * Returns:
 *   1  if all length bytes were read
 *   0  if peer closed orderly before enough data arrived
 *  -1  if a system error occurred
 */
int recv_exact(int fd, void *buffer, size_t length) {
    unsigned char *p = buffer;
    size_t received = 0;

    while (received < length) {
        ssize_t n = recv(fd, p + received, length - received, 0);

        if (n > 0) {
            received += (size_t)n;
            continue;
        }

        if (n == 0) {
            return 0; /* EOF before receiving all length bytes */
        }

        if (errno == EINTR) {
            continue;
        }

        return -1;
    }

    return 1;
}
~~~

This helper demonstrates reading an exact byte count on a blocking socket. In a real program, timeouts, cancellation, and other errors must be handled specifically. On non-blocking sockets, `EAGAIN`/`EWOULDBLOCK` is not a connection error; the parser must save progress and wait for the next readable event.

Reading the complete header and payload is normally a two-step process:

1. Read the complete header.
2. Validate length in the header.
3. Read the complete payload according to the validated length.

Never allocate payload memory based on an unvalidated length. A header might be corrupted, a peer might send a huge length, or a malicious client might try to force the server to hold excessive memory.

## 4. Four-Byte Length-Prefix Example

Suppose a protocol uses an unsigned 32-bit header in network byte order. This field represents only the number of payload bytes, excluding the four header bytes themselves.

~~~text
Byte 0       Byte 1       Byte 2       Byte 3
+------------+------------+------------+------------+
|             Payload length (uint32)               |
+------------+------------+------------+------------+
|                 Payload bytes ...                 |
~~~

Example 5-byte payload:

~~~text
Length = 5
Payload = HELLO

Wire bytes:
00 00 00 05 48 45 4C 4C 4F
~~~

On receipt, convert the field from network byte order to host byte order:

~~~c
#include <stdint.h>
#include <arpa/inet.h>

uint32_t network_length;
uint32_t payload_length = ntohl(network_length);
~~~

Do not cast an arbitrary byte pointer to `uint32_t` and dereference it without ensuring proper alignment and representation. The safe approach is to `memcpy` the four bytes into a `uint32_t` variable and then call `ntohl()`.

~~~c
uint32_t network_length;
memcpy(&network_length, header, sizeof(network_length));
uint32_t payload_length = ntohl(network_length);
~~~

If the protocol uses signed integers, varints, or headers with version/type, the parser must follow that specification strictly. Never infer length from bytes that happen to appear in the payload.

## 5. Reading One Length-Prefixed Frame on a Blocking Socket

The example below assumes a four-byte header, payload-only length, and a maximum payload of 1 MiB. The `recv_exact()` helper was defined in the previous section.

~~~c
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <arpa/inet.h>

#define MAX_PAYLOAD (1024u * 1024u)

int receive_one_frame(int fd) {
    unsigned char header[4];
    int rc = recv_exact(fd, header, sizeof(header));

    if (rc == 0) {
        /* EOF before receiving header: normal closure if no frame was in progress. */
        return 0;
    }
    if (rc < 0) {
        return -1;
    }

    uint32_t network_length;
    memcpy(&network_length, header, sizeof(network_length));
    uint32_t length = ntohl(network_length);

    if (length > MAX_PAYLOAD) {
        /* Invalid header or peer exceeded protocol limit. */
        return -2;
    }

    unsigned char *payload = malloc(length == 0 ? 1 : length);
    if (payload == NULL) {
        return -1;
    }

    rc = recv_exact(fd, payload, length);
    if (rc <= 0) {
        free(payload);
        /* EOF here is mid-frame EOF: incomplete frame. */
        return rc == 0 ? -3 : -1;
    }

    process_payload(payload, length);
    free(payload);
    return 1;
}
~~~

This is an illustrative snippet; `process_payload()` is an application function and must be defined separately. For a 0-byte payload, there are no payload bytes to read; the program can still pass a valid empty frame to the application layer.

One important detail: EOF before the first byte of the header can represent connection closure after all previous frames completed. However, EOF after receiving part of a header or payload is **mid-frame EOF**, meaning the stream ended improperly relative to protocol structure. The two cases must be recorded differently.

## 6. One `recv()` Can Contain Multiple Frames

The parser must not stop after extracting one frame if bytes still remain in the current buffer. For example, three frames concatenated in the stream:

~~~text
+---------+---------+---------+
| Frame A | Frame B | Frame C |
+---------+---------+---------+
~~~

A single `recv()` may return all three frames. The parser must:

1. Check whether the buffer has enough bytes for the current frame's header.
2. Read and validate the length.
3. Check whether the buffer holds the entire payload.
4. If complete, emit the frame to the application and advance the read position past that frame.
5. Loop to the next frame while bytes remain in the buffer.
6. If header or payload is incomplete, preserve the remaining bytes and wait for more data.

~~~mermaid
flowchart TD
    A["New bytes appended to buffer"] --> B{"Enough for header?"}
    B -->|No| H["Keep buffer, wait for next recv"]
    B -->|Yes| C["Read length and check limits"]
    C --> D{"Enough for header + payload?"}
    D -->|No| H
    D -->|Yes| E["Extract one complete frame"]
    E --> F["Pass frame to application"]
    F --> G{"Bytes left in buffer?"}
    G -->|Yes| B
    G -->|No| I["Wait for next data"]
~~~

If the parser processes only one frame and clears the entire buffer, frames B and C in the example will be lost. If the parser assumes the buffer always ends on a frame boundary, a frame split across two `recv()` calls will falsely trigger an error.

## 7. Accumulation Buffer and Read Offsets

A streaming parser typically needs a buffer region with two offsets:

- **read_offset:** position of the first unconsumed byte.
- **write_offset:** position immediately after the last received byte.

Available bytes equal `write_offset - read_offset`. Upon successfully parsing a frame, advance `read_offset` by the total length of header and payload. When the buffer is completely consumed, both offsets can be reset to 0. If unread bytes sit near the end of the memory region, you can compact the data to the front or use a ring buffer.

~~~text
Buffer before parsing:
0                   read_offset              write_offset
|-----------------------|------------------------|
| consumed bytes        | bytes awaiting parse   |
|-----------------------|------------------------|

After extracting one frame:
0                              read_offset       write_offset
|----------------------------------|----------------|
| consumed frame                   | remaining bytes|
|----------------------------------|----------------|
~~~

Payload bytes do not need to be copied repeatedly if the parser can transfer ownership of a memory region or pass safe slices. However, if the application holds references to the buffer after the parser compacts or writes new data, slice contents could be overwritten. Memory ownership must be defined clearly.

With a ring buffer, data for a header or payload may wrap around the end of the array back to the beginning. The parser must support reading across two segments or copying a small header into temporary storage before decoding.

## 8. Handling Incomplete Headers

Headers can also be split. With a four-byte header, the receiver might receive:

~~~text
recv #1: 00 00
recv #2: 00 05 48 45
recv #3: 4C 4C 4F
~~~

After the first read, the parser only has two header bytes and cannot yet know the length. After the second read, the parser has all four header bytes and two payload bytes. After the third read, all five payload bytes are present.

The parser must retain the header across reads and never reset state simply because a `recv()` returned. Lacking bytes right now is a normal state of a stream, not a protocol error.

A simple state machine:

| State | Condition | Action |
|---|---|---|
| NEED_HEADER | Fewer than 4 bytes | Wait for more bytes |
| NEED_HEADER | 4 bytes available | Decode length, check limits |
| NEED_PAYLOAD | Fewer than `length` bytes | Wait for more bytes |
| NEED_PAYLOAD | `length` bytes available | Emit frame, transition back to NEED_HEADER |
| ERROR | Invalid length or EOF mid-frame | Close/reset connection per policy |

## 9. Handling Multiple Frames and an Incomplete Frame in the Same Buffer

Suppose the buffer currently holds:

~~~text
[Complete Frame A][Complete Frame B][partial header of Frame C]
~~~

The parser must emit A and B, then retain the partial header of C. The next `recv()` can supply the remainder of C's header and C's payload. Ending the buffer mid-header must not be treated as an error while the connection remains open.

Similarly:

~~~text
[Complete Frame A][complete header of C][partial payload of C]
~~~

The parser emits A, reads C's length, sees that the payload is incomplete, and retains C's header and available payload bytes. When new data arrives, it resumes from the exact offset.

A useful rule: **the parser consumes bytes only when a complete unit has been identified or when the specification permits discarding those bytes**. Bytes belonging to an incomplete frame must be preserved.

## 10. Incremental Parser for Non-Blocking Sockets

With non-blocking sockets, you cannot call `recv_exact()` and block in a loop. If insufficient data is available, `recv()` returns `EAGAIN`/`EWOULDBLOCK`. The event loop notifies when the socket becomes readable again as more data arrives.

An incremental parser maintains state between callbacks:

~~~text
state:
    buffer
    read_offset
    write_offset
    expected_payload_length (unknown if header is incomplete)

on_readable(socket):
    loop:
        n = recv(socket, free space in buffer)
        if n > 0:
            write_offset += n
            parse_available_frames()
            continue reading
        if n == 0:
            if unparsed bytes remain:
                report mid-frame EOF
            else:
                report peer closed send side
            finish
        if errno == EINTR:
            retry
        if errno == EAGAIN or EWOULDBLOCK:
            exit callback and wait for next event
        if other error:
            close or handle connection per policy

parse_available_frames():
    while bytes remain:
        if header incomplete:
            stop, keep bytes
        length = decode_header()
        if length exceeds limit:
            report protocol error
        if header + payload incomplete:
            stop, keep bytes
        emit one frame
        advance read_offset past frame
    compact or rotate ring buffer if needed
~~~

In edge-triggered `epoll`, reading until `EAGAIN` is usually necessary so available socket data is not missed. However, the application must cap CPU and memory per connection so a continuously sending client cannot starve the event loop. You can enforce a byte/frame budget per iteration and reschedule further processing if bytes remain in the application buffer.

## 11. Length Limits Are a Security Requirement

Length-prefix lets the parser know how many bytes to expect, but it also creates an attack surface if unbounded. A peer can send a header declaring a multi-gigabyte payload and never send the rest, forcing the server to hold the socket and memory for a long time.

Required safeguards:

- Set an explicit `MAX_FRAME_SIZE` per the protocol.
- Reject lengths exceeding the limit before allocating.
- Set a timeout for completing the header and payload.
- Cap total memory held per connection and globally across the server.
- Cap the number of unprocessed frames in the application queue.
- Apply backpressure when workers process slowly.
- Close the connection when frames are malformed or violate policy.

If the protocol has multiple frame types, each type can have its own limit. For example, control frames might be capped at 4 KiB while bulk data frames allow up to 1 MiB. Do not set an excessively high global limit just to accommodate a rare case.

## 12. EOF at Frame Boundaries vs. Mid-Frame EOF

A TCP FIN closes the send direction in an orderly fashion. Once all received bytes have been read, `recv()` returns 0. The parser must inspect its current position:

- **EOF at frame boundary:** no leftover partial bytes; the peer validly ended the send stream.
- **EOF mid-header:** part of a header was received, insufficient to determine the frame.
- **EOF mid-payload:** the header and part of the payload were read, short of `length`.

Example:

~~~text
Valid:
[Frame A][Frame B] FIN

Incomplete:
[Frame A][00 00] FIN

Incomplete:
[Length = 100][50 payload bytes] FIN
~~~

If the protocol requires peers to send full frames before closing, EOF mid-header or mid-payload is a framing error. The application must not pad zeroes or emit partial payloads as complete frames.

In some protocols, closing the send side can signal the end of the final message, though that rule must be explicitly specified. Do not rely on FIN as an implicit delimiter if the protocol needs to support multiple messages or connection reuse.

## 13. Delimiter Framing and Delimiters Split Across Reads

In line-based framing, the delimiter itself can also be split across `recv()` calls. For example, a CRLF delimiter:

~~~text
recv #1: "HELLO\r"
recv #2: "\nWORLD\r\n"
~~~

The parser must retain the trailing CR byte from the first read to recognize the CRLF delimiter once the LF byte arrives. Similarly, multi-byte delimiters such as `0x1E 0x1F` can span buffer boundaries.

If the payload may contain the delimiter, the protocol needs escaping or length-prefixing. Otherwise, the parser may terminate a frame prematurely and misinterpret the remainder as a new frame.

For single-byte delimiters, linear scanning usually suffices. For long delimiters or large data, string-matching algorithms such as KMP can be used, or you can retain at most `delimiter_length - 1` trailing bytes to resume checking on the next read.

## 14. Why Silence Timeouts Should Not Be Used for Framing

Some legacy protocols treat a quiet gap between sends as a message boundary. That approach is error-prone over TCP:

- TCP can split a single message into multiple segments spaced apart due to congestion control or retransmissions.
- Network delays can introduce large gaps between bytes.
- Nagle's algorithm, delayed ACKs, and scheduling can alter packet arrival timing.
- Two messages may be sent back-to-back with no distinguishing quiet gap.

Timeouts remain useful for detecting a frame stalled too long or a silent peer. However, timeouts should act as an error/closure policy, not the sole rule for determining message boundaries unless the protocol was explicitly designed around that model.

## 15. Partial Sends Must Also Be Handled

Framing only works if the sender produces a properly formatted byte stream. `send()` on TCP may accept fewer bytes than requested. If the application discards the unsent remainder and moves on to the next frame, the stream becomes corrupted.

A helper to send all bytes on a blocking socket:

~~~c
int send_all(int fd, const void *buffer, size_t length) {
    const unsigned char *p = buffer;
    size_t sent = 0;

    while (sent < length) {
        ssize_t n = send(fd, p + sent, length - sent, 0);

        if (n > 0) {
            sent += (size_t)n;
            continue;
        }

        if (n == -1 && errno == EINTR) {
            continue;
        }

        return -1;
    }

    return 0;
}
~~~

On non-blocking sockets, when `send()` returns `EAGAIN`, the application must keep unsent bytes in an output queue and wait for a writable event. Do not send the next frame ahead of the rest of the current frame if both frames belong to the same stream and the protocol requires ordering.

If multiple threads call `send()` on one TCP socket simultaneously, bytes from different calls can interleave depending on synchronization and the OS. To preserve framing, maintain a single writer or use a lock/queue ensuring each frame enters the stream intact and in application-level order.

## 16. Queued Frames and Backpressure

A client can send frames faster than the server processes them. The parser can extract many complete frames, but pushing all of them into an unbounded queue causes memory to grow relentlessly.

The design should cap:

- Pending frames per connection.
- Total bytes in input buffers.
- Total bytes in application work queues.
- Concurrent running requests.
- Time a frame is allowed to remain queued.

When queues reach thresholds, the server can pause reading from the socket so the TCP receive window shrinks and pushes backpressure toward the sender. Continuously reading all bytes into an unbounded queue defeats TCP backpressure as a protector of application memory.

For protocols multiplexing multiple requests on a single connection, add request IDs and response correlation rules. TCP guarantees byte order, but the application may process requests in parallel and return responses out of order if the protocol permits. If the protocol requires responses in send order, maintain a corresponding outbound response queue.

## 17. Versioning and Frame Types

A practical header often includes version, type, or flags fields:

~~~text
+---------+---------+----------------------+------------------+
| Version | Type    | Payload length       | Payload          |
| 1 byte  | 1 byte  | 4 bytes              | N bytes          |
+---------+---------+----------------------+------------------+
~~~

For example:

- Version indicates the format version.
- Type identifies whether the payload is a request, response, ping, or control frame.
- Flags express options such as compression or application checksums.
- Length gives the payload size.

The parser must validate version and type before passing the payload to a handler. An invalid type may be a protocol error. Do not ignore an unknown type unless the specification explicitly defines forward/backward compatibility rules.

If compression is supported, limits must apply to both compressed size and decompressed size to prevent excessive data expansion. If an application-layer checksum exists, define clearly whether it covers the header, payload, or both.

## 18. Testing Parsers with Arbitrary Byte Chunking

The parser must be tested independently of how TCP happens to segment data. A test suite can feed the exact same byte sequence in many ways:

1. Entire stream in a single chunk.
2. One byte per chunk.
3. Header split in half.
4. Payload split across multiple chunks.
5. Two or more frames in the same chunk.
6. One complete frame plus part of the next frame's header.
7. One complete frame plus part of the next frame's payload.
8. EOF at frame boundary.
9. EOF mid-header.
10. EOF mid-payload.

Example stream:

~~~text
Frame A: 00 00 00 03 41 42 43
Frame B: 00 00 00 02 58 59

Combined:
00 00 00 03 41 42 43 00 00 00 02 58 59
~~~

Different segmentation patterns must produce the exact same logical outcome:

~~~text
Test 1: [all 13 bytes]
Test 2: [1 byte] [1 byte] ... [1 byte]
Test 3: [00 00] [00 03 41] [42 43 00 00 00 02] [58 59]
Test 4: [Frame A + first 2 bytes of Frame B] [rest of Frame B]
~~~

Every valid segmentation must emit exactly the two payloads `ABC` and `XY` in order. The parser must never emit frames early, drop bytes, or emit a frame twice.

## 19. Diagnosing Framing Bugs

When two TCP endpoints communicate but the application reports missing or malformed messages, check:

| Symptom | Possible cause | How to verify |
|---|---|---|
| Parser waits forever for payload | Declared length too large, sender did not send enough, or frame truncated | Log header, length, bytes received, and deadline |
| Two messages merged into one | Application assumes one `recv()` equals one message | Inspect parser and framing |
| One message split into parts | Application assumes `recv()` returns the full frame | Check partial-read handling |
| Subsequent frame lost | Parser clears entire buffer after handling one frame | Check `read_offset` and leftover bytes |
| Frames misaligned after one message | Length calculated wrongly, wrong byte order, or wrong byte count consumed | Dump header bytes and compare against wire format |
| Connection closes while parser waits | Peer closed mid-frame or application timed out | Check EOF, FIN, RST, and sender logs |
| Memory grows over time | Unbounded buffer/queue or peer declares huge lengths | Monitor occupancy and enforce limits |

Packet captures show the byte stream and TCP segments, while Wireshark can display the reassembled TCP stream more readably. When analyzing, distinguish segment boundaries from application frame boundaries. Do not conclude a parser is buggy solely because one frame spans multiple segments.

## 20. Common Misconceptions

- **One `send()` always produces one `recv()`:** false. TCP does not preserve call boundaries.
- **One TCP segment is one application frame:** false. Segments are TCP units; frames are defined by the application protocol.
- **`recv()` waits for the full requested byte count:** false. It can return available data smaller than the buffer size.
- **A buffer ending mid-frame is an immediate error:** false while the connection remains open. The parser must keep the bytes and wait.
- **If one `recv()` holds multiple frames, processing only the first suffices:** false. You must continue parsing leftover bytes in the buffer.
- **EOF always means normal closure:** false. EOF mid-header or mid-payload is an incomplete frame if the protocol expects full frames.
- **Length-prefix is safe because the peer sends the length:** false. Length must be validated and allocation bounded.
- **Timeouts can replace framing:** unreliable because network delays and send timing vary.
- **TCP ACK proves the application processed the frame:** false. ACK confirms bytes at the TCP layer; the application needs a business response if confirmation is required.
- **Non-blocking sockets do not need parser buffers:** false. The parser must keep state between callbacks and `recv()` calls.

## 21. Key Takeaways

- TCP is a byte stream; `send()`, `recv()`, and TCP segment boundaries are not message boundaries.
- Framing defines message start/end via fixed length, delimiters, or length-prefix.
- With length-prefix, read the full header first, decode length in the specified byte order, validate limits, and then read the payload.
- One `recv()` can hold multiple frames; the parser must loop until no complete frames remain in the buffer.
- One frame can span multiple `recv()` calls; retain incomplete header/payload bytes and resume on the next read.
- Incremental parsers require state, read/write offsets, and bounded buffers.
- EOF at a frame boundary can be normal closure; EOF mid-header/payload is an incomplete frame.
- Partial sends must also be handled; do not drop unsent bytes and do not allow multiple writers to interleave frames.
- Backpressure and queue limits protect memory when senders outpace processing.
- Test parsers with varied chunk splits to prove results do not depend on TCP segmentation.
- Packet captures show TCP segments; reassemble the stream to compare against application frames.

When implementing a protocol over TCP, define framing before writing message logic. The parser must read complete headers and payloads, emit all complete frames available, preserve partial frames for subsequent reads, and distinguish valid EOF from mid-frame EOF. These rules ensure applications operate correctly regardless of how TCP splits or coalesces bytes.
