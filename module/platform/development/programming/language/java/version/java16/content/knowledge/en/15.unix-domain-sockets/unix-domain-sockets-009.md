# Reading/Writing Byte Streams and Designing Message Boundaries

## 1. Unix-Domain Sockets Provide a Byte Stream

Unix-domain sockets enable processes on the same machine to communicate via sockets bound to addresses in the filesystem. Since Java 16, Java NIO provides standard APIs to create addresses and open sockets under the UNIX protocol family via JEP 380.

Commonly used classes:

- `UnixDomainSocketAddress` represents a socket address from a `Path`.
- `ServerSocketChannel` listens for incoming connections.
- `SocketChannel` represents a bidirectional connection for reading and writing data.
- `StandardProtocolFamily.UNIX` selects the Unix-domain protocol family.

Example creating an address:

~~~java
import java.net.UnixDomainSocketAddress;
import java.nio.file.Path;

UnixDomainSocketAddress address =
    UnixDomainSocketAddress.of(Path.of("/tmp/orders.sock"));
~~~

Once the connection is established, `SocketChannel` provides a bidirectional byte stream. Applications can read and write bytes using `ByteBuffer` similarly to other stream sockets.

Key point: a byte stream does not preserve message boundaries. If the sender calls write once to send one message, the receiver may receive the data across multiple reads; conversely, a single read may receive data from multiple writes. Therefore, the application must define how to recognize the end of each message.

Lesson objectives:

- Open and use Unix-domain sockets with Java NIO.
- Understand the difference between a byte stream and a message.
- Recognize partial reads and partial writes.
- Design framing to separate messages.
- Use length-prefix, delimiter, or fixed-size messages in the right scenarios.
- Handle EOF, truncated messages, and invalid sizes.
- Build a read/write protocol with size limits and proper buffer state management.

## 2. Opening a Unix-Domain Socket Connection

The server creates a `ServerSocketChannel` with the UNIX protocol family, binds to an address, and waits for a client:

~~~java
import java.io.IOException;
import java.net.StandardProtocolFamily;
import java.net.UnixDomainSocketAddress;
import java.nio.channels.ServerSocketChannel;
import java.nio.channels.SocketChannel;
import java.nio.file.Path;

class UnixServer {
    public static void main(String[] args) throws IOException {
        UnixDomainSocketAddress address =
            UnixDomainSocketAddress.of(Path.of("/tmp/orders.sock"));

        try (ServerSocketChannel server =
                 ServerSocketChannel.open(StandardProtocolFamily.UNIX)) {
            server.bind(address);

            try (SocketChannel client = server.accept()) {
                // Read and write data with the client.
            }
        }
    }
}
~~~

The client opens a `SocketChannel` of the same protocol family and connects to the address:

~~~java
import java.io.IOException;
import java.net.StandardProtocolFamily;
import java.net.UnixDomainSocketAddress;
import java.nio.channels.SocketChannel;
import java.nio.file.Path;

class UnixClient {
    public static void main(String[] args) throws IOException {
        UnixDomainSocketAddress address =
            UnixDomainSocketAddress.of(Path.of("/tmp/orders.sock"));

        try (SocketChannel channel =
                 SocketChannel.open(StandardProtocolFamily.UNIX)) {
            channel.connect(address);

            // Send requests and read responses.
        }
    }
}
~~~

Implementation notes:

- The socket path must suit the operating system and the process's access permissions.
- The UNIX protocol family only works on platforms supporting Unix-domain sockets; if unsupported, opening or binding may fail.
- The socket path may remain after a server terminates abnormally. Only delete an old socket file after confirming no active server is using it.
- Unix-domain sockets communicate between processes on the same machine; they do not use IP addresses or TCP ports.
- The example defaults to channels in blocking mode. If switched to non-blocking, read/write logic must handle operations returning `0` and wait for readiness via `Selector`.

## 3. Why Do Byte Streams Lack Message Boundaries?

Suppose a client sends two consecutive messages:

~~~text
WRITE A: HELLO
WRITE B: WORLD
~~~

The server might receive the data in various ways:

~~~text
READ 1: HEL
READ 2: LOWO
READ 3: RLD
~~~

Or:

~~~text
READ 1: HELLOWORLD
~~~

Both are valid for a byte stream. A sender's `write()` call does not correspond one-to-one with a receiver's `read()` call.

Consequently, never write code assuming:

~~~java
ByteBuffer buffer = ByteBuffer.allocate(1024);
channel.read(buffer);

// Protocol error if treating a single read as a complete message.
processMessage(buffer);
~~~

A read may receive less than a message, exactly one message, or multiple concatenated messages. The application needs a framing rule to determine:

- Where a message begins.
- Where a message ends.
- How large the message is.
- Whether currently available data is complete enough to process or requires further reading.

Framing is part of the application protocol, not automatically provided by a Unix-domain stream socket.

## 4. Three Ways to Design Message Boundaries

There are three common ways to delimit messages in a byte stream:

| Framing method | How it works | Suitable when |
| --- | --- | --- |
| Fixed-size | Every message has a known fixed size. | Fixed-structure binary records. |
| Delimiter-based | Uses a byte or character sequence to mark the end. | Text lines, line-oriented protocols. |
| Length-prefixed | Sends a length field before the payload. | Binary or text messages of variable size. |

### Fixed-size messages

If every record is always exactly 32 bytes, the receiver simply accumulates 32 bytes and processes it. This approach is simple yet inflexible when data has variable length.

### Delimiter-based messages

A command-line protocol might end each message with a newline byte (`\n`). The receiver accumulates bytes until it finds the delimiter. If the payload can contain the delimiter, the protocol needs escaping or an encoding that ensures the delimiter does not appear as ordinary data.

### Length-prefixed messages

The sender sends the payload length first, then sends the exact declared number of bytes:

~~~text
+----------------------+----------------------+
| Payload length (N)   | Payload (N bytes)    |
+----------------------+----------------------+
~~~

The receiver reads the full header, decodes the length, checks limits, and then reads the full payload. This fits the examples in this lesson well because message boundaries are unambiguous and the payload can contain arbitrary bytes.

## 5. Designing a Safe Length-Prefix

A simple protocol can use a 4-byte header containing the payload byte count as a signed `int`, in `ByteBuffer`'s default big-endian byte order.

~~~text
Header: 4 bytes, integer N
Body:   N bytes
~~~

Example UTF-8 encoded text message `"Xin chao"`:

1. Convert the string to bytes using `StandardCharsets.UTF_8`.
2. Compute the length from `byte[].length`, never `String.length()`.
3. Send the header containing the byte length.
4. Send the payload.
5. The receiver reads the header and validates `0 <= N <= MAX_MESSAGE_BYTES`.
6. The receiver reads exactly N bytes before decoding or processing.

Size limits are mandatory when the length comes from a peer. Never allocate a buffer directly from an unvalidated value, as a peer could send a huge number to force the application to allocate excessive memory.

Example choosing a 1 MiB limit:

~~~java
private static final int MAX_MESSAGE_BYTES = 1024 * 1024;
~~~

This is a sample protocol policy, not a fixed limit of Java or Unix-domain sockets. Applications should choose a limit fitting their data and memory budget.

## 6. Reading All Bytes: Handling Partial Reads

`SocketChannel.read(ByteBuffer)` reads at most the number of bytes remaining in the buffer. A single call may read fewer bytes than requested.

With a channel in blocking mode, you can loop until the buffer is full:

~~~java
import java.io.EOFException;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.SocketChannel;

static void readFully(SocketChannel channel, ByteBuffer target)
        throws IOException {
    while (target.hasRemaining()) {
        int count = channel.read(target);

        if (count < 0) {
            throw new EOFException("Peer closed before frame was complete");
        }
    }
}
~~~

Meaning:

- `target.hasRemaining()` indicates whether bytes are still needed.
- Each `read()` advances the buffer's position.
- When position reaches limit, the buffer has received the full requested byte count.
- A return value of `-1` signals the peer closed its output; if the frame is incomplete, that constitutes truncated data.

This helper assumes the channel is in blocking mode. With a non-blocking channel, `read()` can return `0`; in that case do not busy-loop continuously—wait for a read event with `Selector` and continue.

### Reading header and payload as two separate phases

The header is always 4 bytes. After reading the full header, call `flip()` to switch the buffer to read mode:

~~~java
ByteBuffer header = ByteBuffer.allocate(Integer.BYTES);
readFully(channel, header);

header.flip();
int payloadLength = header.getInt();
~~~

After reading the length, validate it before allocating the payload:

~~~java
if (payloadLength < 0 || payloadLength > MAX_MESSAGE_BYTES) {
    throw new IOException("Invalid frame length: " + payloadLength);
}

ByteBuffer payload = ByteBuffer.allocate(payloadLength);
readFully(channel, payload);
payload.flip();
~~~

`payload.flip()` sets limit to the number of bytes read and position to 0, allowing subsequent code to read the payload.

## 7. Writing All Bytes: Handling Partial Writes

Similarly to read, `SocketChannel.write(ByteBuffer)` may write fewer bytes than remain in the buffer. Never assume a single write sends the entire payload.

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.SocketChannel;

static void writeFully(SocketChannel channel, ByteBuffer source)
        throws IOException {
    while (source.hasRemaining()) {
        channel.write(source);
    }
}
~~~

Each successful write advances `source`'s position. The loop finishes when all bytes have been written.

This helper also assumes a blocking channel. With a non-blocking channel, when write returns `0`, retain the buffer with remaining data and wait for the channel to become writable before retrying.

## 8. Implementing Helpers to Send and Receive a Frame

Combine header and payload into a single buffer for sending:

~~~java
import java.io.EOFException;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.SocketChannel;

static final int MAX_MESSAGE_BYTES = 1024 * 1024;

static void writeFrame(SocketChannel channel, byte[] payload)
        throws IOException {
    if (payload.length > MAX_MESSAGE_BYTES) {
        throw new IllegalArgumentException("Message is too large");
    }

    ByteBuffer frame = ByteBuffer.allocate(
        Integer.BYTES + payload.length
    );

    frame.putInt(payload.length);
    frame.put(payload);
    frame.flip();

    writeFully(channel, frame);
}

static byte[] readFrame(SocketChannel channel) throws IOException {
    ByteBuffer header = ByteBuffer.allocate(Integer.BYTES);
    readFully(channel, header);

    header.flip();
    int length = header.getInt();

    if (length < 0 || length > MAX_MESSAGE_BYTES) {
        throw new IOException("Invalid frame length: " + length);
    }

    ByteBuffer payload = ByteBuffer.allocate(length);
    readFully(channel, payload);

    return payload.array();
}
~~~

Key points:

- `Integer.BYTES` is 4.
- `putInt()` and `getInt()` use `ByteBuffer`'s default big-endian byte order.
- `writeFully()` ensures the entire frame is sent in blocking mode.
- `readFully()` ensures the complete header and payload are read before returning.
- `readFrame()` rejects negative lengths or lengths exceeding the limit.
- A 0-length payload is still a valid frame if the protocol permits empty messages.

If the protocol is used by multiple languages or systems, document byte order, header length, payload limit, encoding, and the meaning of each message type.

## 9. Client/Server Example Exchanging UTF-8 Messages

Once `readFrame`, `writeFrame`, `readFully`, and `writeFully` are in place, text messages can be exchanged. Encode strings into bytes before framing:

~~~java
byte[] request = "Xin chao server".getBytes(StandardCharsets.UTF_8);
writeFrame(channel, request);

byte[] response = readFrame(channel);
String text = new String(response, StandardCharsets.UTF_8);
System.out.println(text);
~~~

Server example processing one request and returning a response:

~~~java
import java.io.IOException;
import java.net.StandardProtocolFamily;
import java.net.UnixDomainSocketAddress;
import java.nio.channels.ServerSocketChannel;
import java.nio.channels.SocketChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;

class EchoServer {
    public static void main(String[] args) throws IOException {
        UnixDomainSocketAddress address =
            UnixDomainSocketAddress.of(Path.of("/tmp/echo.sock"));

        try (ServerSocketChannel server =
                 ServerSocketChannel.open(StandardProtocolFamily.UNIX)) {
            server.bind(address);

            try (SocketChannel client = server.accept()) {
                byte[] request = readFrame(client);
                String message =
                    new String(request, StandardCharsets.UTF_8);

                byte[] response =
                    ("Echo: " + message).getBytes(StandardCharsets.UTF_8);

                writeFrame(client, response);
            }
        }
    }

    // Place the readFrame, writeFrame, readFully, and writeFully helpers
    // in this class or a shared utility class.
}
~~~

Client:

~~~java
import java.io.IOException;
import java.net.StandardProtocolFamily;
import java.net.UnixDomainSocketAddress;
import java.nio.channels.SocketChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;

class EchoClient {
    public static void main(String[] args) throws IOException {
        UnixDomainSocketAddress address =
            UnixDomainSocketAddress.of(Path.of("/tmp/echo.sock"));

        try (SocketChannel channel =
                 SocketChannel.open(StandardProtocolFamily.UNIX)) {
            channel.connect(address);

            byte[] request =
                "Xin chao server".getBytes(StandardCharsets.UTF_8);

            writeFrame(channel, request);

            byte[] response = readFrame(channel);
            System.out.println(
                new String(response, StandardCharsets.UTF_8)
            );
        }
    }

    // Use the same framing helper definitions as the server.
}
~~~

These two snippets illustrate connection and protocol handling. To run as standalone programs, place the framing helpers in a shared class and import or declare them in each class.

Note: `String.length()` counts UTF-16 code units, not UTF-8 bytes. The header must write `payload.length` after encoding, not the character count of the string.

## 10. A Stream Can Contain Multiple Consecutive Frames

After reading one frame, the channel may still carry data for the next frame. Thus, the server can keep reading in a loop until the peer closes the connection:

~~~java
while (true) {
    byte[] request = readFrameOrNull(client);
    if (request == null) {
        break; // EOF right at frame boundary: peer closed connection cleanly.
    }

    byte[] response = handle(request);
    writeFrame(client, response);
}
~~~

In this example, `readFrameOrNull` returns `null` only when the peer closes the connection before sending the first byte of the next frame. If the peer closes after sending part of a header or payload, the helper throws `EOFException` to signal a truncated frame. The helper assumes a blocking channel, like the read/write helpers above.

Helper implementation distinguishing clean EOF from an incomplete frame:

~~~java
static byte[] readFrameOrNull(SocketChannel channel) throws IOException {
    ByteBuffer header = ByteBuffer.allocate(Integer.BYTES);

    // Read the first byte separately to distinguish clean EOF from a truncated header.
    int first;
    do {
        first = channel.read(header);
    } while (first == 0);

    if (first < 0) {
        return null; // No bytes received yet for a new frame.
    }

    // If the peer closes after the first byte, readFully throws EOFException.
    readFully(channel, header);
    header.flip();

    int length = header.getInt();
    if (length < 0 || length > MAX_MESSAGE_BYTES) {
        throw new IOException("Invalid frame length: " + length);
    }

    ByteBuffer payload = ByteBuffer.allocate(length);
    readFully(channel, payload);
    return payload.array();
}
~~~

Never skip the rest of a frame and try to parse subsequent bytes as the start of a new frame; doing so desynchronizes the protocol.

## 11. Protocol Design: Message Type, Version, and Limits

A length-prefix determines only the length, not the meaning of the payload. An application protocol typically needs additional structure, such as:

~~~text
+---------+---------+------------------+----------------+
| Version | Type    | Payload length   | Payload        |
+---------+---------+------------------+----------------+
| 1 byte  | 1 byte  | 4 bytes          | N bytes        |
+---------+---------+------------------+----------------+
~~~

These fields can carry the following meanings:

- `Version`: protocol version so both sides know how to interpret the frame.
- `Type`: message kind such as request, response, error, or event.
- `Payload length`: payload byte count.
- `Payload`: data following the message type's schema.

When designing, decide:

1. Byte order of numeric fields.
2. Maximum header and payload sizes.
3. Text encoding, typically UTF-8.
4. Behavior upon receiving an unsupported version or message type.
5. How to report errors and end the session on an invalid frame.
6. Timeouts or cancellation policies if a peer sends a header and stalls.
7. Whether concurrent requests are allowed on the same connection or must be sequential.
8. How to serialize writes if multiple threads send messages concurrently.

Payload limits protect memory. Timeouts and rate limits prevent holding connections indefinitely when a peer sends data too slowly. With multiple writers, a lock or write queue is required so headers and payloads of two frames do not interleave bytes.

## 12. Buffer State When Reading and Writing Streams

`ByteBuffer` uses three key properties:

| Property | Meaning |
| --- | --- |
| `capacity` | Allocated capacity, immutable after creation. |
| `limit` | Boundary past which current reads/writes may not proceed. |
| `position` | Index of the next operation. |

Common operations:

- `put(...)` writes bytes and advances position.
- `get(...)` reads bytes and advances position.
- `flip()` switches from writing to reading: limit takes old position, position becomes 0.
- `clear()` resets position to 0 and limit to capacity; does not erase old bytes.
- `compact()` preserves unread bytes, shifts them to the start of the buffer, and switches back to writing mode.

When reading a stream in batches into a reused buffer, `compact()` is helpful if an incomplete header or payload remains at the end of the buffer. Unprocessed bytes are retained to combine with data received in the next read.

Accumulation model example:

~~~java
ByteBuffer input = ByteBuffer.allocate(8192);

while (channel.read(input) >= 0) {
    input.flip();

    // parseAvailable(input) consumes only complete frames.
    parseAvailable(input);

    // Keep bytes that do not yet form a complete frame.
    input.compact();
}
~~~

`parseAvailable()` must advance position by the exact number of bytes consumed. If a header or payload is not yet complete, it must stop without discarding the partial bytes. This snippet shows the pattern for an incremental parser; EOF and the case where the buffer is full yet the parser cannot make progress (e.g., a frame larger than buffer capacity) must be handled separately.

For protocols with payloads larger than the working buffer, read the header first, validate length, and either process the payload in chunks or allocate a bounded buffer. Never let an arbitrary frame grow buffers without bound.

## 13. Common Mistakes and Fixes

1. **Treating one `read()` as one message:** streams do not preserve message boundaries; framing must be used.
2. **Assuming one `write()` sends all bytes:** write may send a partial buffer; loop while bytes remain.
3. **Not handling EOF:** a peer may close mid-header or mid-payload; treat that as a truncated frame.
4. **Allocating from an unvalidated length:** check negative length and maximum limit before allocating.
5. **Using `String.length()` as the byte count:** encode UTF-8 first and take `byte[].length`.
6. **Forgetting `flip()` before reading header or payload:** after writing into a buffer, switch it to read mode.
7. **Confusing `clear()` with erasing contents:** clear only resets position and limit, without zeroing bytes.
8. **Not synchronizing multiple writers:** frames may interleave; serialize the entire header and payload of each frame.
9. **Using blocking helpers on non-blocking channels:** you must handle `read()`/`write()` returning 0 and integrate Selector.
10. **Discarding incomplete frame bytes:** parsers must retain unconsumed bytes to continue when new data arrives.
11. **Not managing socket files:** stale paths can make bind fail; only clean up files verified to be stale.
12. **Assuming Unix-domain sockets are TCP on localhost:** this is a distinct address family and IPC mechanism without IP/ports.

## 14. Hands-On Exercises

1. Create a Unix-domain server and client using `ServerSocketChannel` and `SocketChannel` with `StandardProtocolFamily.UNIX`.
2. Send a UTF-8 string over the socket. Compute the header using the encoded byte count and explain why `String.length()` is not used.
3. Write `readFully()` to read the full 4-byte header even when data arrives across multiple reads.
4. Write `writeFully()` to handle cases where write does not consume the entire buffer.
5. Implement a 4-byte big-endian length prefix and a 1 MiB maximum payload limit.
6. Send two consecutive frames over the same connection. Demonstrate the receiver does not depend on boundaries between reads.
7. Try closing the client mid-header or mid-payload and handle the truncated frame.
8. Build a buffer parser using `compact()` to retain bytes not yet forming a complete frame.
9. Run two writers on the same connection and design frame serialization to prevent interleaved bytes.
10. Compare fixed-size, delimiter-based, and length-prefixed framing for an internal protocol.

## Key Takeaways

Unix-domain sockets in Java NIO provide a byte-stream connection between processes on the same machine. Streams do not preserve write boundaries, so receivers must never assume one read equals one message. Protocols must define framing, such as fixed-size, delimiter, or length-prefix. With length-prefix, read the full header, validate length and payload limits before allocating, and then read the full body. Both read and write can process fewer bytes than requested; use loops for blocking channels and Selector/state machines for non-blocking channels. Manage `position`, `limit`, `flip()`, and `compact()` properly to avoid losing unprocessed bytes. These principles apply to Unix-domain sockets and other byte streams in modern Java.

**Official references:**

- [JEP 380 – Unix-Domain Socket Channels](https://openjdk.org/jeps/380)
- [Java 16 API – UnixDomainSocketAddress](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/net/UnixDomainSocketAddress.html)
- [Java 16 API – SocketChannel](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/nio/channels/SocketChannel.html)
- [Java 16 API – ServerSocketChannel](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/nio/channels/ServerSocketChannel.html)
- [Java 16 API – ByteBuffer](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/nio/ByteBuffer.html)
- [Java 16 API – StandardProtocolFamily](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/net/StandardProtocolFamily.html)
