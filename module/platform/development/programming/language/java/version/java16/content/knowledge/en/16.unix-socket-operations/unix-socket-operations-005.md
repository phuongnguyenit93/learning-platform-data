# Buffer Limits, Message Sizes, and Validating Received Data

**Module:** `JAVA_VERSION_JAVA16`  
**Chapter:** Socket Operations  
**Applies to:** Java 16 and later; examples use Unix-domain `SocketChannel`, `ByteBuffer`, and `Selector`.

Unix-domain sockets in Java transfer data over `SocketChannel`. This channel provides a byte stream; it does not preserve application message boundaries. A single `write()` may be read across multiple calls, and a single `read()` may receive part of a frame or data from multiple frames. Therefore, the application must define its own framing, size limits, buffer management, and validation of received content.

If you trust a length sent by a client, allocate memory before checking, or let queues grow without bound, even a local client can exhaust the service's memory and resources. Unix-domain sockets restrict where connections can originate; they do not make the data trustworthy.

A safe design needs four layers:

1. **Framing:** precisely identify the start and end of each message.
2. **Resource limits:** cap bytes per frame, buffers per connection, queues, and concurrent connections.
3. **Validation:** check encoding, structure, types, value ranges, and business authorization before processing.
4. **Backpressure:** slow down or pause reading when the consumer cannot keep up, preventing unbounded data accumulation.

## 1. SocketChannel transfers bytes, not messages

Never assume one write corresponds to one read:

```java
// Client
channel.write(ByteBuffer.wrap("HELLO".getBytes(StandardCharsets.UTF_8)));

// Server: read() may only receive "HE", then receive "LLO".
int count = channel.read(buffer);
```

Common scenarios:

- A single frame is split across multiple `read()` calls.
- A single `read()` contains the tail of a previous frame and the head of the next frame.
- `write()` in non-blocking mode writes only part of the buffer.
- `read()` returns `0` when there are currently no bytes available to read in non-blocking mode.
- `read()` returns `-1` when the peer has closed its output and no bytes remain to be read.

Consequently, calling `read()` once and parsing the entire result is a protocol bug. The application must retain parser state across multiple reads.

## 2. Choose appropriate framing

A stream protocol needs rules to determine message boundaries. Common approaches:

| Framing approach | How it works | Suitable when |
| --- | --- | --- |
| Fixed length | Every message has a fixed length | Very small messages, fixed structure |
| Delimiter | Terminated by a delimiter character such as newline | Text protocols with clear escaping rules |
| Length-prefix | Header contains payload length, followed by payload | Binary protocols, variable-length payloads |
| TLV / structured framing | Header describes type, length, and value | Protocols needing many field types or extensibility |

For internal request/response traffic, length-prefix framing is usually easy to validate. For example, using a 4-byte big-endian header containing the payload byte count:

```text
+----------------------+--------------------------+
| Length: 4 bytes      | Payload: Length bytes    |
+----------------------+--------------------------+
```

The header is just peer-supplied data; never treat that length as trustworthy. Bounds must be checked before allocating or reading the payload.

## 3. Enforce frame limits before allocating memory

Suppose the protocol allows at most 256 KiB per message:

```java
import java.net.ProtocolException;
import java.nio.ByteBuffer;

final class FrameEncoder {
    static final int MAX_FRAME_BYTES = 256 * 1024;

    static ByteBuffer encode(byte[] payload) throws ProtocolException {
        if (payload.length > MAX_FRAME_BYTES) {
            throw new ProtocolException("Frame exceeds configured limit");
        }

        ByteBuffer frame = ByteBuffer.allocate(
            Integer.BYTES + payload.length
        );
        frame.putInt(payload.length);
        frame.put(payload);
        frame.flip();
        return frame;
    }
}
```

Correct sequence:

1. Read the full fixed header.
2. Parse the length.
3. Reject negative lengths or lengths exceeding the limit.
4. Only then accept/allocate storage for the payload.
5. Read the full payload according to the connection's current state.

Do not reverse this order, such as calling `ByteBuffer.allocate(peerLength)` and only then checking `peerLength`. A huge value can trigger `OutOfMemoryError`; a negative value can cause allocation failures; adding header size and length can also overflow if unchecked.

When computing total size, use a sufficiently wide type or check before adding:

```java
long totalBytes = (long) Integer.BYTES + payloadLength;
if (payloadLength < 0 || payloadLength > MAX_FRAME_BYTES
        || totalBytes > MAX_FRAME_BYTES + (long) Integer.BYTES) {
    throw new ProtocolException("Invalid frame length");
}
```

Limits must be defined in the protocol and enforced consistently on both client and server. Client-side limits catch errors early; the server must still validate independently because clients may be non-compliant.

## 4. Incremental decoder for length-prefix frames

The parser must retain bytes that do not yet form a complete frame to combine with the next read. The following example illustrates a decoder for a 4-byte header and a maximum payload of 256 KiB:

```java
import java.net.ProtocolException;
import java.nio.ByteBuffer;
import java.util.ArrayList;
import java.util.List;

final class LengthPrefixedFrameDecoder {
    private static final int HEADER_BYTES = Integer.BYTES;
    private static final int MAX_FRAME_BYTES = 256 * 1024;

    private final ByteBuffer pending =
        ByteBuffer.allocate(HEADER_BYTES + MAX_FRAME_BYTES);

    List<byte[]> feed(ByteBuffer incoming) throws ProtocolException {
        List<byte[]> frames = new ArrayList<>();

        while (incoming.hasRemaining()) {
            if (!pending.hasRemaining()) {
                throw new ProtocolException("Frame buffer limit exceeded");
            }

            int count = Math.min(incoming.remaining(), pending.remaining());
            int oldLimit = incoming.limit();
            incoming.limit(incoming.position() + count);
            pending.put(incoming);
            incoming.limit(oldLimit);

            pending.flip();
            while (true) {
                if (pending.remaining() < HEADER_BYTES) {
                    break;
                }

                pending.mark();
                int length = pending.getInt();
                if (length < 0 || length > MAX_FRAME_BYTES) {
                    throw new ProtocolException("Invalid frame length: " + length);
                }

                if (pending.remaining() < length) {
                    pending.reset();
                    break;
                }

                byte[] payload = new byte[length];
                pending.get(payload);
                frames.add(payload);
            }
            pending.compact();
        }

        return frames;
    }

    boolean hasIncompleteFrame() {
        return pending.position() != 0;
    }
}
```

Key buffer operations:

- `flip()` switches from writing bytes to reading received bytes.
- `mark()` saves the start position of the header so we can rewind if the payload is incomplete.
- `reset()` returns to the start of the header when more bytes are needed.
- `compact()` preserves unprocessed bytes and switches the buffer back to writing mode.

The decoder does not assume one `feed()` call contains exactly one frame. It may return zero frames, one frame, or multiple frames. In a real application, when the decoder throws `ProtocolException`, treat the connection as a protocol violation and close it; do not continue parsing from an error state.

The example uses a buffer of up to 256 KiB per connection. This is an easy-to-understand limit, though it has a fixed memory cost per decoder. If there are very many connections, choose a smaller limit or implement a growable buffer with a hard cap; never allow buffers to grow without bound.

## 5. Non-blocking reads and handling partial reads

With a non-blocking `SocketChannel`, a read cycle typically looks like this:

```java
ByteBuffer readBuffer = ByteBuffer.allocate(16 * 1024);
LengthPrefixedFrameDecoder decoder = new LengthPrefixedFrameDecoder();

int count = channel.read(readBuffer);
if (count == -1) {
    if (decoder.hasIncompleteFrame()) {
        // Peer closed mid-header/payload: truncated protocol frame.
    }
    // Close the connection after handling EOF state.
} else if (count > 0) {
    readBuffer.flip();
    List<byte[]> frames = decoder.feed(readBuffer);
    readBuffer.clear();

    for (byte[] frame : frames) {
        validateAndHandle(frame);
    }
}
```

In a selector loop, read only when the key reports `OP_READ`. When `read()` returns `0`, wait for the next event rather than spinning continuously. When it returns `-1`, close the connection and check whether the parser holds incomplete data; an EOF mid-frame must be treated as a truncated message.

Do not leave the buffer in read mode and keep calling `channel.read()` into it. After the decoder consumes the data, call `clear()` or `compact()` per the application's buffer strategy to prepare space for the next write.

## 6. Write complete messages and cap outbound queues

Non-blocking `write()` may write only part of a buffer. Retain the buffer until all bytes are written:

```java
ByteBuffer frame = FrameEncoder.encode(payload);

int written = channel.write(frame);
if (frame.hasRemaining()) {
    // Store the frame in the connection's outbound queue.
    // Enable OP_WRITE so the selector notifies when the channel is writable again.
    key.interestOps(key.interestOps() | SelectionKey.OP_WRITE);
}
```

When receiving `OP_WRITE`, continue writing the buffer at the head of the queue until:

- The buffer is completely written: remove the buffer from the queue.
- `write()` returns `0`: stop and wait for the next readiness event.
- Connection errors/closes: release the queue and close the channel.

Only register `OP_WRITE` when there is actually data waiting to be written. Sockets are almost always ready for writing; keeping `OP_WRITE` enabled continuously can cause the selector to wake up repeatedly in a busy loop.

Cap total pending outbound bytes per connection and across the whole service. When thresholds are exceeded, reject new messages, pause accepting additional requests, or close slow clients according to policy. Do not let a slow-reading client cause the response queue to grow without bound.

## 7. Distinguish application buffers from OS socket buffers

There are several distinct buffer layers:

| Buffer type | Where managed | Role |
| --- | --- | --- |
| Read/write `ByteBuffer` | Java application | Stores bytes the application is currently processing |
| Decoder/frame buffer | Java application | Assembles header and payload, holds incomplete frames |
| Outbound queue | Java application | Holds data not yet fully written |
| Kernel receive/send buffer | Operating system | Buffers bytes between process and socket endpoint |

`SO_RCVBUF` and `SO_SNDBUF`, when supported by the provider and operating system for the channel, tune buffers at the socket/kernel layer. They do not define message boundaries, do not replace frame limits, and do not validate data. Increasing socket buffers also will not fix an application that allows queues to grow without bound.

For Unix-domain sockets, the support and semantics of each socket option may depend on the provider/operating system. Only configure an option after checking support in the target environment; do not use it as a portable guarantee of message size.

## 8. Validate encoding before processing text

If the payload is UTF-8, do not assume every byte sequence is valid UTF-8. Use a decoder configured to report malformed/unmappable sequences:

```java
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

static String decodeUtf8(byte[] payload)
        throws CharacterCodingException {
    return StandardCharsets.UTF_8.newDecoder()
        .onMalformedInput(CodingErrorAction.REPORT)
        .onUnmappableCharacter(CodingErrorAction.REPORT)
        .decode(ByteBuffer.wrap(payload))
        .toString();
}
```

The default policy of replacing invalid bytes with a replacement character can make two different inputs become the same string after decoding. For protocols requiring exact data, reject invalid encodings.

For binary payloads, do not decode to a `String`. Use a parser matching the binary format and validate lengths/types before reading fields.

## 9. Validate structure and value ranges of data

After framing and decoding, data is still untrusted. Validate across multiple layers:

1. **Structure:** header, version, required fields, field count, and field order.
2. **Types:** whether integers parse properly, whether booleans/enums have valid representations.
3. **Value ranges:** whether counts, durations, name lengths, and states fall within allowed ranges.
4. **Semantics:** whether fields are consistent with each other and with business state.
5. **Identity/authorization:** whether the client is authenticated and authorized to perform this operation.

For example, a `TRANSFER` request might require:

| Field | Validation |
| --- | --- |
| `requestId` | Required, length and format bounded |
| `operation` | Accepts only enums on an allowlist |
| `amount` | Positive number, not exceeding business limits |
| `currency` | Accepts only supported currency codes |
| `accountId` | Valid format and caller has access permission |

Do not merely check that JSON/XML/binary parsing succeeded and then trust all values. Well-structured data can still violate business limits or attempt to access unauthorized resources.

## 10. Prevent excessive allocation and processing

Important protective rules:

- Set `MAX_FRAME_BYTES` and reject lengths exceeding the threshold before allocating.
- Limit the number of frames and total bytes allowed pending per connection.
- Limit concurrent connections and the total service-wide memory budget.
- Limit nesting depth, collection element counts, and string sizes.
- Limit the time allowed to receive a full frame; do not let a client trickle bytes endlessly.
- Close connections that violate the protocol instead of trying to recover a desynchronized parser.
- Avoid logging full untrusted payloads; log request IDs, error types, and byte counts as needed.

For instance, if each decoder holds up to 256 KiB per connection, 2,000 connections could require about 500 MiB just for frame buffers, excluding read buffers, outbound queues, objects, and other heap usage. Per-connection limits must be multiplied by actual concurrency to determine the total budget.

If large frames must be supported, consider streaming payloads in chunks to a file or bounded consumer instead of holding the whole frame on the heap. You must still enforce total byte limits, storage quotas, and timeouts.

## 11. Backpressure when producers outpace consumers

Per-frame limits alone are insufficient if a client sends thousands of valid frames while the server processes slowly. Bound the amount of pending work:

- Cap the number of pending messages per connection.
- Cap total pending bytes in the processing queue.
- Pause registering `OP_READ` when the queue reaches a high-water mark.
- Re-register `OP_READ` when the consumer drains below a low-water mark.
- Cap the outbound queue and handle clients that do not read responses.
- Define a policy to reject, shed load, or close connections when hard limits are exceeded.

High-water/low-water marks help avoid rapidly toggling reads around a single threshold. In systems using an executor, the executor's queue must also be bounded; a fixed-size thread pool with an unbounded queue can still exhaust the heap.

## 12. Common misconceptions to avoid

| Statement | True or false? | Explanation |
| --- | --- | --- |
| One `write()` always corresponds to one `read()`. | **False** | `SocketChannel` transfers a byte stream and does not preserve message boundaries. |
| `read()` returning `0` means the peer closed the connection. | **False** | In non-blocking mode, no data is currently available to read. |
| You can allocate a buffer using the peer's length and validate afterward. | **False** | Validate the length before allocating. |
| `ByteBuffer` capacity is the protocol's message limit. | **False** | Capacity is just a specific buffer limit; the protocol must define its own limit. |
| `SO_RCVBUF` replaces max frame size. | **False** | Kernel socket buffers do not define message sizes or schemas. |
| A decoder may return multiple frames for a single feed call. | **True** | A single read can contain multiple messages. |
| Default UTF-8 decoding always rejects invalid bytes. | **False** | Configure `CodingErrorAction.REPORT` if you want to reject them. |
| Limiting each frame is enough to prevent memory exhaustion. | **False** | You must also cap connections, queues, and total pending bytes. |
| Backpressure can temporarily pause `OP_READ`. | **True** | This slows down receiving when the consumer cannot keep up. |

## 13. Buffer limit and input validation checklist

1. Does the protocol have explicit, versioned framing?
2. Is the length header checked for negative values, oversize values, and overflow before allocating?
3. Are frame size limits enforced on both client and server?
4. Does the parser preserve state across partial reads and handle multiple frames in one read?
5. Is EOF mid-header or mid-payload treated as an incomplete frame?
6. Does outbound code handle partial writes and retain buffers until fully written?
7. Is `OP_WRITE` enabled only while the queue holds data?
8. Are decoder buffers, read buffers, outbound queues, and executor queues bounded?
9. Is there a total memory budget based on concurrent connections?
10. Do text payloads validate encoding strictly?
11. Are fields validated for type, range, schema, and business authorization?
12. Are backpressure and timeouts in place for slow-sending/slow-reading clients?
13. Are kernel socket buffers distinguished from application frame limits?
14. Do logs avoid recording entire sensitive or untrusted payloads?

**Key takeaway:** `SocketChannel` provides a byte stream, so the application must define its own framing and handle partial I/O. Read the length header, validate limits before allocating, maintain parser state across reads, validate encoding/schema/domain, and bound both queues and total resources. Kernel socket buffers do not replace max frame limits; backpressure keeps memory usage within budget when clients send faster than the service can process.

## Official documentation

- [JEP 380 — Unix-Domain Socket Channels, Java 16](https://openjdk.org/jeps/380).
- [Java SE 26 API — `SocketChannel`, stream I/O and partial read/write](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/channels/SocketChannel.html).
- [Java SE 26 API — `ByteBuffer`, flip/compact/mark/reset](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/ByteBuffer.html).
- [Java SE 26 API — `Selector` and `SelectionKey`, readiness operations](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/channels/Selector.html).
- [Java SE 26 API — `CharsetDecoder` and `CodingErrorAction`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/charset/CharsetDecoder.html).
- [Java SE 26 API — `StandardSocketOptions`, SO_RCVBUF and SO_SNDBUF](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/StandardSocketOptions.html).
