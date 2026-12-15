# Java 7 — Asynchronous Network Channels: Partial Reads/Writes, End of Stream, and Connection Errors

## 1. Objectives, Context, and Core Conclusions

`AsynchronousSocketChannel` and `AsynchronousServerSocketChannel` belong to Java NIO.2, introduced in **Java 7** and still current APIs in Java 17+. They allow initiating asynchronous connect, accept, read, or write operations over sockets using `Future` or `CompletionHandler`.

In a TCP connection:

- **One `write` does not mean the entire buffer was written.**
- **One `read` does not mean a complete message was received.**
- TCP transmits an **ordered byte stream** without automatically preserving boundaries between application `write` calls.
- `read` returns **`-1` when reaching end-of-stream (EOF)**, not for all connection error cases.
- `shutdownOutput()` closes only the **write direction** and typically causes the peer to eventually read `-1` after consuming all pending data; the socket's read direction can still function.
- `close()` closes the channel; pending operations may fail.
- An asynchronous socket supports **at most one pending read and one pending write** at the same time. A second read while the first is unfinished causes `ReadPendingException`; similarly `WritePendingException` for writes.
- When an operation completes, retrieve the **actual byte count `n`** and update buffer/protocol state; never assume enough data arrived or that the peer processed the message.
- The timeout of an asynchronous socket operation itself has **different semantics** from `Future.get(...)` timeout. After a socket-operation timeout, the buffer may be in an undefined state; do not reuse it arbitrarily.

After this lesson, you will be able to build read/write loops safe against partial results, design a length-prefixed protocol, handle EOF/half-close, classify network errors, coordinate callbacks, and test via loopback without assuming packet boundaries.

**Scope:** This lesson focuses specifically on "Partial reads/writes, end of stream, and connection errors" within the parent topic "Asynchronous Network Channels." Currently applicable APIs are prioritized; programs compile with `javac --release 17`. Utilities introduced after Java 7 are noted explicitly without treating Java 7 as an obsolete architecture.

## 2. Distinguishing Network Channels from Asynchronous File Channels

| Aspect | `AsynchronousSocketChannel` | `AsynchronousFileChannel` |
| --- | --- | --- |
| Data | Bidirectional byte stream over a network connection | Bytes at positions in a file |
| `read` | `read(ByteBuffer)`, with callback/timeout overloads | `read(ByteBuffer,long filePosition)` |
| `write` | `write(ByteBuffer)`, with callback/timeout overloads | `write(ByteBuffer,long filePosition)` |
| File offset | **No `filePosition` parameter**; TCP delivers bytes sequentially as a stream | **Has a `long` offset** per operation |
| End of input | Clean remote output shutdown/closure can make `read` return `-1` | Reading at end-of-file returns `-1` |
| Byte position | Follows TCP byte stream order | Follows application-specified offsets |
| Single read | May receive fewer bytes than `buffer.remaining()` | May also read fewer |
| Single write | May write fewer bytes than `buffer.remaining()` | May also write fewer |
| Concurrent operations | One read + one write outstanding on the same socket | Multiple positional I/Os can be outstanding with separate buffers |
| Lifecycle | connect, read/write, half-close, close | open, read/write, close |

**Never apply the file channel `fileOffset += n` rule to a TCP socket.** With `AsynchronousSocketChannel`, the caller does not pass a file offset; what the application must track is progress within `ByteBuffer`, frame/protocol byte counts, and connection state.

TCP does not guarantee that two calls `write("ABC")` and `write("DEF")` will correspond to two separate `read` calls. The consumer may receive `ABCDEF` in one read, or `A`, `BC`, `D`, `EF` across multiple reads. **Network packet boundaries and I/O call boundaries are not application message boundaries.**

## 3. Core Objects and Connection Lifecycle

Main classes:

- `AsynchronousServerSocketChannel`: server socket that can `bind` and asynchronously `accept`.
- `AsynchronousSocketChannel`: client socket that is `open`-ed then `connect`-ed; the server-side socket returned by `accept` is also an `AsynchronousSocketChannel`.
- `ByteBuffer`: byte region used by each read/write operation.
- `Future<Integer>` or `CompletionHandler<Integer,A>`: ways to receive transferred byte counts in read/write.
- `Future<Void>` or `CompletionHandler<Void,A>`: connect result.
- `Future<AsynchronousSocketChannel>` or matching handler: accept result.
- `AsynchronousChannelGroup`: channel group sharing I/O completion resources, configurable with an executor in larger programs.

Typical flow:

```text
SERVER                                   CLIENT
open AsynchronousServerSocketChannel    open AsynchronousSocketChannel
    |                                        |
bind(loopback, ephemeral port)          connect(serverAddress)
    |                                        |
accept() → Future<SocketChannel>              |
    |                                 connect Future completes
acceptedSocket                                   |
    |<------------ TCP byte stream ------------->|
read(dst)  <------------------------- write(src)
write(src) -------------------------> read(dst)
    |                                        |
read() eventually -1   <------------- shutdownOutput()
write(response) ---------------------> read(response)
shutdownOutput() --------------------> read() eventually -1
    |                                        |
close()                                  close()
```

### 3.1. Server Must Bind Before Accept

A newly `open`-ed `AsynchronousServerSocketChannel` is not automatically bound. Calling `accept()` before `bind(...)` can throw `NotYetBoundException`.

### 3.2. Client Must Connect Before I/O

A newly `open()`-ed `AsynchronousSocketChannel` is **open but not connected**. Calling `read` or `write` before `connect` succeeds throws `NotYetConnectedException`. `getRemoteAddress()` may return null before connecting.

### 3.3. One Connection Is Not Multiple Connections

Once a socket is connected, never call `connect` again on that same channel. Doing so can cause `AlreadyConnectedException`. To reconnect, create a **new channel** and initialize new state/protocol; a channel that suffers a connect failure is typically already closed per the Java contract.

### 3.4. Asynchronous Operation ≠ No Thread Waiting

`read`, `write`, `connect`, and `accept` initiate an asynchronous operation and immediately return a Future or register a callback. If the same thread calls `future.get()`, that thread may block until completion. Using `CompletionHandler` for event-driven handling avoids sequential blocking, though it requires proper concurrency, backpressure, and lifecycle management.

## 4. ByteBuffer and Bytes Transferred

`ByteBuffer` has three core values:

```text
0 <= position <= limit <= capacity
remaining() = limit - position
```

For a `read(dst)`:

- `dst` must be a **writable** buffer.
- The operation can transfer at most `dst.remaining()` bytes.
- If `n>0` bytes are transferred, `dst.position()` increases accordingly.
- `dst.limit()` does not change automatically.
- After the read completes, call `dst.flip()` to switch to reading bytes from the buffer.
- If a full frame has not arrived yet, keep the buffer and issue the next read **without clearing** to fill the rest.

For a `write(src)`:

- `src` is a buffer **to read bytes from**.
- The operation can transfer at most `src.remaining()` bytes.
- If `n>0` bytes are written, `src.position()` increases accordingly.
- If `src.hasRemaining()` is still true, **initiate another write** when the protocol requires sending all bytes.
- Do not `clear` a buffer that still holds unsent bytes or is still in use by a pending operation.

### 4.1. `flip`, `clear`, `compact`

| Method | Purpose | Proper Use |
| --- | --- | --- |
| `flip()` | `limit=old position`, `position=0` | After loading data into buffer, preparing to consume |
| `clear()` | `position=0`, `limit=capacity` | Only after all prior data has been consumed |
| `compact()` | Shifts unconsumed bytes to start, prepares for more input | When decoder/parser still needs leftover bytes |
| `hasRemaining()` | Checks if buffer still has unconsumed/unwritten bytes | Loop condition for `writeFully/readFully` |
| `remaining()` | Number of bytes in current active range | Upper bound for one operation |

`clear()` **does not physically erase bytes**. `ByteBuffer.wrap(byte[])` is already ready for reading the array's bytes; **do not blindly call `flip` on a freshly wrapped buffer without putting data**.

### 4.2. Buffers With Pending I/O Must Not Be Modified

`ByteBuffer`s are not safe for concurrent access by multiple threads/operations. From the moment `read/write` is called until I/O **actually completes**, never adjust `position/limit`, write more bytes, clear, or return the buffer to a pool.

A `Future.get(timeout)` timeout only means **the waiter did not see a result within that duration**, not that I/O was cancelled. With timeouts passed **directly to `AsynchronousSocketChannel.read/write`**, Java further warns that **buffer state may be undefined** on timeout; stop using it or close the connection per your recovery policy.

## 5. Read/Write Results: `n>0`, `n==0`, and `n==-1`

### 5.1. Read

| Read result | Meaning | Action |
| --- | --- | --- |
| `n>0` | Received `n` bytes from TCP stream | Process bytes, continue reading if frame is incomplete |
| `n==0` | Zero bytes of progress, e.g. `dst.remaining()==0` | Do not treat as EOF; inspect buffer/progress |
| `n==-1` | End of input stream (EOF) | End EOF-delimited protocol, or report truncated if frame is incomplete |
| Exception | I/O/connect/timeout/close/OS failure | Classify error, do not fake EOF |

`-1` is read **EOF**, not automatically a "network error." If the peer sent all data and then half-closed its write side, EOF is a valid protocol termination signal.

### 5.2. Write

| Write result | Meaning | Action |
| --- | --- | --- |
| `n>0` | `n` bytes were accepted/written by the operation | Continue with remaining bytes if needed |
| `n==0` | No bytes transferred | Handle zero-progress; avoid hot loop |
| `n<0` | Not a normal EOF value for writes | Treat as abnormal failure |
| Exception | Connection error/closed/timed out | Report failure; verify whether partial data may have been sent |

**Write completion ≠ remote application read/parsed/committed the data.** It only indicates the operation completed at the socket layer. If business logic requires confirmation of remote processing, define an explicit response/ACK at the protocol/application layer.

### 5.3. Buffer With Zero Remaining

If `remaining()==0`, `read`/`write` completes immediately with `0` without performing I/O per `AsynchronousByteChannel`. Never use `0` as a signal that the connection closed.

### 5.4. Do Not Arbitrarily Convert Bytes to Strings

TCP is a byte stream. A UTF-8 character can be split across multiple reads. Do not decode each chunk independently with `new String(chunk,UTF_8)` if a chunk may end mid-character. Use a stateful `CharsetDecoder` or collect bytes for the whole frame and decode once when payloads are small/bounded.

## 6. Two Reusable Helpers: writeAll and readExactly

### 6.1. Writing All Bytes in a Source ByteBuffer

```java
static int writeAll(AsynchronousSocketChannel ch, ByteBuffer src)
        throws Exception {
    int total = 0;
    int zeros = 0;
    while (src.hasRemaining()) {
        int n = ch.write(src).get(5, TimeUnit.SECONDS);
        if (n < 0) throw new IOException("Unexpected negative write");
        if (n == 0) {
            if (++zeros > 16) throw new IOException("Write stalled");
            continue;
        }
        zeros = 0;
        total += n;
    }
    return total;
}
```

This is a helper **not a standalone class**; it requires importing `IOException`, `AsynchronousSocketChannel`, `ByteBuffer`, `TimeUnit` and having the caller manage connection/lifetime.

Each `write` returns the actual bytes transferred. The buffer's `position` advances automatically. The helper loops until `hasRemaining()==false`. The 16-iteration guard is a **demo policy to avoid spinning forever**, not a mandatory Java threshold.

**Do not mix this helper with file byte offsets**: network sockets advance sequentially along the TCP stream, so `write(ByteBuffer)` takes no `long filePosition`.

### 6.2. Reading Exactly N Protocol Bytes

```java
static void readExactly(AsynchronousSocketChannel ch, ByteBuffer dst)
        throws Exception {
    int zeros = 0;
    while (dst.hasRemaining()) {
        int n = ch.read(dst).get(5, TimeUnit.SECONDS);
        if (n == -1) throw new EOFException("Truncated frame");
        if (n == 0) {
            if (++zeros > 16) throw new IOException("Read stalled");
            continue;
        }
        zeros = 0;
    }
}
```

This is an illustrative helper. It only finishes when the buffer has filled the entire **remaining range at call time**. If EOF arrives earlier, it throws `EOFException` because the protocol requires `N` bytes.

**Do not `clear` `dst` between reads inside the same helper**: doing so discards already-received bytes and would wait for the wrong byte count.

### 6.3. An Important Limitation of the Helpers

`get(5,SECONDS)` waits up to 5 seconds **per operation**; on timeout, the operation may remain pending while the call stack unwinds. Production code must manage cancellation/close/buffer ownership and an overall deadline. Simple code is used here to clarify **byte counting**; it should not be mistaken for a complete production network stack.

## 7. Program A — Loopback Connection and PING/PONG Exchange

This program runs both listener and client in one JVM, connecting over loopback and an OS-chosen port. It needs no external server. Both directions use `writeAll` and `readExactly`, making it independent of how the provider splits packets.

Save **`LoopbackRoundTripDemo.java`**:

```java
import java.io.*;
import java.net.*;
import java.nio.*;
import java.nio.channels.*;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.*;

public final class LoopbackRoundTripDemo {
    static int writeAll(AsynchronousSocketChannel ch, ByteBuffer buf)
            throws Exception {
        int total = 0, zeros = 0;
        while (buf.hasRemaining()) {
            int n = ch.write(buf).get(5, TimeUnit.SECONDS);
            if (n < 0) throw new IOException("Unexpected negative write");
            if (n == 0) {
                if (++zeros > 16) throw new IOException("Write stalled");
                continue;
            }
            zeros = 0;
            total += n;
        }
        return total;
    }

    static String readExactly(AsynchronousSocketChannel ch, int bytes)
            throws Exception {
        ByteBuffer b = ByteBuffer.allocate(bytes);
        int zeros = 0;
        while (b.hasRemaining()) {
            int n = ch.read(b).get(5, TimeUnit.SECONDS);
            if (n == -1)
                throw new EOFException("Truncated: " + b.position());
            if (n == 0) {
                if (++zeros > 16) throw new IOException("Read stalled");
                continue;
            }
            zeros = 0;
        }
        b.flip();
        byte[] all = new byte[b.remaining()];
        b.get(all);
        return new String(all, StandardCharsets.US_ASCII);
    }

    public static void main(String[] args) throws Exception {
        try (AsynchronousServerSocketChannel listener =
                     AsynchronousServerSocketChannel.open();
             AsynchronousSocketChannel client =
                     AsynchronousSocketChannel.open()) {

            listener.bind(new InetSocketAddress(
                    InetAddress.getLoopbackAddress(), 0));

            Future<AsynchronousSocketChannel> incoming =
                    listener.accept();
            client.connect(
                    (InetSocketAddress) listener.getLocalAddress())
                    .get(5, TimeUnit.SECONDS);

            try (AsynchronousSocketChannel server =
                         incoming.get(5, TimeUnit.SECONDS)) {
                int count = writeAll(client, ByteBuffer.wrap(
                        "PING".getBytes(StandardCharsets.US_ASCII)));
                String req = readExactly(server, 4);

                writeAll(server, ByteBuffer.wrap(
                        "PONG".getBytes(StandardCharsets.US_ASCII)));
                String resp = readExactly(client, 4);

                System.out.println("clientConnected=" +
                        (client.getRemoteAddress() != null));
                System.out.println("bytesSent=" + count);
                System.out.println("serverReceived=" + req);
                System.out.println("clientReceived=" + resp);
            }
        }
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 LoopbackRoundTripDemo.java
java LoopbackRoundTripDemo
```

**Verified stdout on JDK/Windows loopback:**

```text
clientConnected=true
bytesSent=4
serverReceived=PING
clientReceived=PONG
```

Explanation:

1. `bind(loopback,0)` asks the OS to pick an available port.
2. `accept()` initiates a pending accept, returning `Future<AsynchronousSocketChannel>`.
3. The client calls `connect(...)` and awaits future completion.
4. `incoming.get()` returns **the server socket for that specific connection**, not the original listener.
5. The client sends all 4 bytes of `PING`; the server reads exactly 4 bytes.
6. The server sends all 4 bytes of `PONG`; the client reads exactly 4 bytes.
7. Listener, client, and accepted socket are closed via try-with-resources.

Because loopback is used, the program avoids DNS/Internet flakiness; however, restrictive sandboxes/firewalls may forbid bind/connect. Success on a test machine does not guarantee all network environments.

## 8. TCP Is a Byte Stream: There Are No Message Boundaries

Suppose the sender calls:

```java
writeAll(channel, ByteBuffer.wrap(new byte[] {65, 66, 67}));
writeAll(channel, ByteBuffer.wrap(new byte[] {68, 69, 70}));
```

This is an illustrative snippet. It sends bytes `ABC` then `DEF`. The receiver **must not assume** it will observe exactly two reads returning `ABC` and `DEF`. Several completely valid outcomes:

```text
read #1 -> ABCDEF
read #1 -> A
read #2 -> BCD
read #3 -> EF
read #1 -> ABC
read #2 -> DEF
```

Even though `writeAll` guarantees the sender handed all bytes to the socket layer, that **does not insert message boundary markers** into the TCP stream.

### 8.1. Three Common Framing Approaches

1. **Fixed-length frames:** records have fixed length `N` bytes; receiver reads exact `N`.
2. **Length-prefix:** send a header specifying payload length, then that exact byte count; receiver validates bounds before allocating.
3. **Delimiter:** e.g., newline for text line protocols; parser must track state when delimiters fall across chunk boundaries and handle escaping/encoding.

Another protocol may use EOF (half-close) to signal end of request, though then the connection typically cannot carry further requests in that direction. Choose framing based on requirements, not packet sizes.

### 8.2. Length-Prefix Requires Security Validation

An `int length` header from the remote side is **untrusted input**. Check:

- Length is non-negative.
- Length ≤ maximum message size permitted by the application.
- Total received bytes, CPU, memory, and time are bounded.
- EOF before receiving the full body must be reported as a truncated frame.
- Decode text only after collecting sufficient bytes, not arbitrarily chunk by chunk.

## 9. Program B — Length-Framed UTF-8 Through a 3-Byte Buffer

Save **`LengthFrameDemo.java`**. Sends a 4-byte big-endian header containing the payload length, followed by the 7-byte UTF-8 payload `hi🙂!`. The receiver reads the 4-byte header and then reads the body through a buffer of capacity 3, demonstrating no reliance on Unicode character boundaries or TCP packet boundaries.

```java
import java.io.*;
import java.net.*;
import java.nio.*;
import java.nio.channels.*;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.*;

public final class LengthFrameDemo {
    static int writeAll(AsynchronousSocketChannel ch, ByteBuffer b)
            throws Exception {
        int total = 0, zeros = 0;
        while (b.hasRemaining()) {
            int n = ch.write(b).get(5, TimeUnit.SECONDS);
            if (n < 0) throw new EOFException("Negative write");
            if (n == 0) {
                if (++zeros > 16) throw new IOException("Stalled write");
                continue;
            }
            total += n;
            zeros = 0;
        }
        return total;
    }

    static void readAll(AsynchronousSocketChannel ch, ByteBuffer b)
            throws Exception {
        int zeros = 0;
        while (b.hasRemaining()) {
            int n = ch.read(b).get(5, TimeUnit.SECONDS);
            if (n == -1) throw new EOFException("Truncated frame");
            if (n == 0) {
                if (++zeros > 16) throw new IOException("Stalled read");
                continue;
            }
            zeros = 0;
        }
    }

    public static void main(String[] args) throws Exception {
        String content = "hi\uD83D\uDE42!";
        byte[] payload = content.getBytes(StandardCharsets.UTF_8);

        try (AsynchronousServerSocketChannel listener =
                     AsynchronousServerSocketChannel.open();
             AsynchronousSocketChannel client =
                     AsynchronousSocketChannel.open()) {
            listener.bind(new InetSocketAddress(
                    InetAddress.getLoopbackAddress(), 0));
            Future<AsynchronousSocketChannel> accepted = listener.accept();
            client.connect((InetSocketAddress) listener.getLocalAddress())
                    .get(5, TimeUnit.SECONDS);

            try (AsynchronousSocketChannel server =
                         accepted.get(5, TimeUnit.SECONDS)) {
                ByteBuffer header = ByteBuffer.allocate(4);
                header.putInt(payload.length);
                header.flip();

                writeAll(client, header);
                writeAll(client, ByteBuffer.wrap(payload));

                ByteBuffer gotHeader = ByteBuffer.allocate(4);
                readAll(server, gotHeader);
                gotHeader.flip();
                int size = gotHeader.getInt();
                if (size < 0 || size > 1024)
                    throw new IOException("Invalid frame size");

                ByteArrayOutputStream body = new ByteArrayOutputStream();
                ByteBuffer chunk = ByteBuffer.allocate(3);
                int chunks = 0;
                while (body.size() < size) {
                    chunk.clear();
                    chunk.limit(Math.min(
                            chunk.capacity(), size - body.size()));
                    readAll(server, chunk);
                    chunk.flip();
                    chunks++;
                    byte[] part = new byte[chunk.remaining()];
                    chunk.get(part);
                    body.write(part);
                }

                System.out.println("frameLength=" + size);
                System.out.println("bodyBytes=" + body.size());
                System.out.println("chunksAtLeast3=" + (chunks >= 3));
                System.out.println("roundTrip=" + content.equals(
                    new String(body.toByteArray(),
                            StandardCharsets.UTF_8)));
            }
        }
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 LengthFrameDemo.java
java LengthFrameDemo
```

**Verified stdout:**

```text
frameLength=7
bodyBytes=7
chunksAtLeast3=true
roundTrip=true
```

### 9.1. Analysis of Why No Bytes Are Lost

- `ByteBuffer.putInt` writes length as 4 bytes. `flip` the header before writing.
- `writeAll` writes the entire header before the payload in stream byte order.
- `readAll` reads all 4 header bytes even if one read returns fewer.
- `gotHeader.getInt()` reads length in `ByteBuffer`'s default big-endian order; the protocol must define byte order explicitly.
- `if(size<0||size>1024)` prevents arbitrary payload allocation from untrusted input.
- The body is read with a capacity-3 buffer; at least three **application chunks** are required for 7 bytes.
- UTF-8 decoding happens once only after collecting all seven bytes, avoiding splitting the emoji across decodes.

**Important:** `chunksAtLeast3=true` occurs because the code intentionally uses a 3-byte buffer, **not as proof that the OS split TCP into exactly three packets or three reads**. One program chunk might require one or multiple `read`s if the provider returns partial results.

### 9.2. Do Not Accumulate Huge Messages in RAM

`ByteArrayOutputStream` here fits a payload capped at 1024 bytes. For large messages, use a bounded streaming parser/storage and enforce quotas per user, connection, and system.

## 10. End of Stream: What Is EOF?

`AsynchronousSocketChannel.read` returns `-1` when **end-of-stream of the reading direction** is reached. In TCP, a valid case is when the peer called **shutdown output** or cleanly closed the connection and all preceding bytes have been consumed.

Because TCP is **bidirectional**, closing A's sending side does not automatically close A's response-receiving side:

```text
CLIENT                                     SERVER
write("cat")  --------------------------> read "cat"
shutdownOutput() ---- FIN (orderly) ----> read() eventually -1
read response <------------------------- write("ACK")
read() eventually -1 <-- shutdownOutput() 
```

### 10.1. EOF Does Not Mean Network Failure

- A protocol deliberately using EOF to mark end of request: timely EOF is **success**.
- A protocol expecting a 20-byte body where `read` returns `-1` after 11 bytes: **truncated message**, must report an error.
- An unconnected socket: normally throws `NotYetConnectedException`, does not return `-1`.
- An abrupt connection reset/drop: may report `IOException`; not all errors turn into EOF.

### 10.2. EOF Only Means the Peer Will Send No More Bytes in That Direction

`-1` does not confirm the peer processed/committed application data. If the protocol requires processing confirmation, include an ACK/response with clear semantics, typically before the peer's response direction closes.

## 11. Half-Close: shutdownOutput, shutdownInput, and close

Three distinct operations:

| Operation | Direction affected | Behavior |
| --- | --- | --- |
| `shutdownOutput()` | Writing to peer | Sends no more bytes; peer can read remaining data then see EOF; local socket's read side remains usable |
| `shutdownInput()` | Reading from peer | Subsequent reads return -1; effect on unread/pending reads has provider/OS-dependent aspects |
| `close()` | Channel in both directions | Closes resource; pending operations may fail, no promise remote received all bytes |
| Peer `shutdownOutput()` | Local read direction | After pending bytes, read typically returns -1 |
| Peer reset/error | Abnormal connection | Read/write may fail with `IOException`, no single guaranteed error subclass |

Per the Java 17 API, after `shutdownOutput()`, subsequent write calls fail with `ClosedChannelException`. With Future overloads, the error appears via `ExecutionException.getCause()`.

**Do not call `shutdownOutput` while the buffer still has unsent bytes.** First ensure `writeAll` completed or handle failure; a protocol ACK is needed to verify the remote side actually received/processed data.

### 11.1. When Does Half-Close Make Sense?

For example, a request stream of unknown length where the client writes until EOF and then awaits the server response. This is an agreed protocol:

1. Client sends the complete body.
2. Client calls `shutdownOutput` to signal end-of-request.
3. Server reads until `-1`, processes, and sends response.
4. Server calls `shutdownOutput` if the response is also EOF-delimited.
5. Client reads response until `-1` and both sides close.

If multiple requests are needed on the same connection, half-closing on the first request prevents the client from sending subsequent requests; use length-prefix or delimiter framing instead of EOF-delimited requests.

## 12. Program C — HalfCloseDemo.java

```java
import java.io.*;
import java.net.*;
import java.nio.*;
import java.nio.channels.*;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.*;

public final class HalfCloseDemo {
    static void send(AsynchronousSocketChannel ch, String s)
            throws Exception {
        ByteBuffer b = ByteBuffer.wrap(
                s.getBytes(StandardCharsets.US_ASCII));
        int zeros = 0;
        while (b.hasRemaining()) {
            int n = ch.write(b).get(5, TimeUnit.SECONDS);
            if (n <= 0) {
                if (++zeros > 16) throw new IOException("No progress");
                continue;
            }
            zeros = 0;
        }
    }

    static String drain(AsynchronousSocketChannel ch)
            throws Exception {
        ByteArrayOutputStream out = new ByteArrayOutputStream();
        ByteBuffer b = ByteBuffer.allocate(2);
        int zeros = 0;
        while (true) {
            b.clear();
            int n = ch.read(b).get(5, TimeUnit.SECONDS);
            if (n == -1) break;
            if (n == 0) {
                if (++zeros > 16) throw new IOException("No progress");
                continue;
            }
            zeros = 0;
            b.flip();
            byte[] x = new byte[b.remaining()];
            b.get(x);
            out.write(x);
        }
        return new String(
                out.toByteArray(), StandardCharsets.US_ASCII);
    }

    public static void main(String[] args) throws Exception {
        try (AsynchronousServerSocketChannel listener =
                     AsynchronousServerSocketChannel.open();
             AsynchronousSocketChannel client =
                     AsynchronousSocketChannel.open()) {
            listener.bind(new InetSocketAddress(
                    InetAddress.getLoopbackAddress(), 0));
            Future<AsynchronousSocketChannel> incoming = listener.accept();
            client.connect((InetSocketAddress) listener.getLocalAddress())
                    .get(5, TimeUnit.SECONDS);

            try (AsynchronousSocketChannel server =
                         incoming.get(5, TimeUnit.SECONDS)) {
                send(client, "cat");
                client.shutdownOutput();

                System.out.println("serverData=" + drain(server));
                send(server, "ACK");
                server.shutdownOutput();

                System.out.println("clientData=" + drain(client));
                System.out.println("clientOpenAfterHalfClose=" +
                        client.isOpen());
            }
        }
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 HalfCloseDemo.java
java HalfCloseDemo
```

**Verified stdout:**

```text
serverData=cat
clientData=ACK
clientOpenAfterHalfClose=true
```

Explanation:

- Client sends `cat`, then closes its **write direction**.
- Server reads using a 2-byte buffer until `-1`, assembling `cat`.
- Server can still send `ACK` in the opposite direction; client can still read it.
- Server also calls `shutdownOutput`; client drains until EOF.
- `client.isOpen()` remains true before the end of the try block, even though output was shut down.
- Try-with-resources closes the sockets and listener at the end.

**Warning:** This is a simple EOF-based request-response. If the peer fails to half-close per protocol, `drain` may wait; the `get` timeouts in the demo prevent infinite waits, though production requires explicit cancellation/lifecycle policies.

## 13. Catching Connection Errors: Classify by Stage

Network errors should be distinguished by stage:

| Stage | Situation | Notable API/Exception |
| --- | --- | --- |
| Before bind | Calling `accept` on unbound listener | `NotYetBoundException` |
| Accept pending | Calling `accept` a second time on same listener | `AcceptPendingException` |
| Before connect | Calling read/write on unconnected client socket | `NotYetConnectedException` |
| Unresolved remote connect | `SocketAddress` is unresolved | `UnresolvedAddressException` |
| Already connected | Calling `connect` again | `AlreadyConnectedException` |
| Connect pending | Calling `connect` again | `ConnectionPendingException` |
| Connection refused / no route | Connect operation fails | Usually `IOException` in callback or `ExecutionException.getCause()`, specifics OS/provider-dependent |
| Read pending | Second read without waiting for previous | `ReadPendingException` |
| Write pending | Second write without waiting for previous | `WritePendingException` |
| Read/write on closed channel | Operation rejected/fails | `ClosedChannelException`, `AsynchronousCloseException` |
| Read after remote orderly FIN | Remaining bytes read then EOF | `-1` (not necessarily an exception) |
| Write after local `shutdownOutput` | Local side lost write permission | `ClosedChannelException` |
| Timed socket I/O expires | Operation ends due to timeout | `InterruptedByTimeoutException` |
| `Future.get(timeout)` expires | Waiter did not receive result in time | `TimeoutException`; operation may still be pending |
| Read-only destination buffer | Invalid read argument | `IllegalArgumentException` |
| Executor/channel group shut down | Cannot dispatch I/O | `ShutdownChannelGroupException` or stage-specific error |

**Do not catch only `IOException` assuming you caught everything:** `ReadPendingException`, `NotYetConnectedException`, `AlreadyConnectedException`, and `UnresolvedAddressException` are unchecked. Conversely, asynchronous I/O errors may be wrapped in `ExecutionException` when using Future.

### 13.1. Failure at Initiation vs. Completion

For example, calling `channel.read(dst)` while unconnected may throw `NotYetConnectedException` **right at the call site**. Yet if connect starts validly and cannot complete, `Future<Void>.get` may throw `ExecutionException` with an `IOException` cause.

A handler has two branches:

```java
new CompletionHandler<Integer, MyState>() {
    @Override
    public void completed(Integer n, MyState state) {
        // Operation completed successfully; still inspect n.
    }

    @Override
    public void failed(Throwable error, MyState state) {
        // Operation failed; do not simulate n=-1.
    }
}
```

This is an **illustrative snippet**; `MyState` must be app-defined and the operation initiated with this handler.

### 13.2. Specific Exceptions Can Depend on the OS

`ConnectionRefusedException` is not a standard Java exception type always returned in every TCP connect failure case. Java usually reports an `IOException` (which might have message `"Connection refused"` on one OS, or a different subclass/message in another environment).

Therefore, never string-match `IOException.getMessage()` to decide business correctness. Use exception types, operation state, retry policies, and metrics.

## 14. One Pending Read + One Pending Write Are Supported

`AsynchronousSocketChannel` allows **one pending read and one pending write simultaneously** on the same socket.

Example:

```java
Future<Integer> readFuture = socket.read(input);
// Before readFuture completes, you can still do:
Future<Integer> writeFuture = socket.write(output);
```

This is an illustrative snippet with two separate buffers `input` and `output`. Completions of both must be managed.

However, if you call:

```java
Future<Integer> first = socket.read(buffer1);
Future<Integer> second = socket.read(buffer2);
```

while `first` has not completed, the second read call throws `ReadPendingException`.

Similarly: initiating a second write while a write has not completed causes `WritePendingException`. Do not attempt to trigger `WritePendingException` in integration tests using two tiny writes: the first write may finish before the second runs, making the test flaky.

### 14.1. Why Do Pending Operations Need Separate Memory?

Beyond the one-read/one-write socket limit, `ByteBuffer`s used by asynchronous operations are unsafe under concurrent access. Never use the **same** buffer as both input and output for two concurrent operations.

With multiple requests on the same connection, use a **protocol state machine** to coordinate frame reading, parsing, writing responses, and scheduling the next message. Thread-safety of the channel does not automatically solve ordering of application messages.

## 15. Program D — PendingReadDemo.java

Starts a read before any data is sent, attempts a second read to catch `ReadPendingException`, and while that read is still pending, the server writes a byte to the client. Then the client sends a byte to complete the server's first read.

```java
import java.io.*;
import java.net.*;
import java.nio.*;
import java.nio.channels.*;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.*;

public final class PendingReadDemo {
    public static void main(String[] args) throws Exception {
        try (AsynchronousServerSocketChannel listener =
                     AsynchronousServerSocketChannel.open();
             AsynchronousSocketChannel client =
                     AsynchronousSocketChannel.open()) {
            listener.bind(new InetSocketAddress(
                    InetAddress.getLoopbackAddress(), 0));
            Future<AsynchronousSocketChannel> incoming = listener.accept();
            client.connect((InetSocketAddress) listener.getLocalAddress())
                    .get(5, TimeUnit.SECONDS);

            try (AsynchronousSocketChannel server =
                         incoming.get(5, TimeUnit.SECONDS)) {
                ByteBuffer target = ByteBuffer.allocate(1);
                Future<Integer> first = server.read(target);

                boolean rejected = false;
                try {
                    server.read(ByteBuffer.allocate(1));
                } catch (ReadPendingException expected) {
                    rejected = true;
                }

                int write = server.write(ByteBuffer.wrap(
                    "Q".getBytes(StandardCharsets.US_ASCII)))
                    .get(5, TimeUnit.SECONDS);

                ByteBuffer inbound = ByteBuffer.allocate(1);
                client.read(inbound).get(5, TimeUnit.SECONDS);
                client.write(ByteBuffer.wrap(
                    "R".getBytes(StandardCharsets.US_ASCII)))
                    .get(5, TimeUnit.SECONDS);

                int firstRead = first.get(5, TimeUnit.SECONDS);
                target.flip();

                System.out.println("secondReadRejected=" + rejected);
                System.out.println("writeWhileReadPending=" + (write == 1));
                System.out.println("clientReceived=" +
                        (char) inbound.get(0));
                System.out.println("firstRead=" + firstRead);
                System.out.println("firstByte=" + (char) target.get());
            }
        }
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 PendingReadDemo.java
java PendingReadDemo
```

**Verified stdout:**

```text
secondReadRejected=true
writeWhileReadPending=true
clientReceived=Q
firstRead=1
firstByte=R
```

### 15.1. Why Is This Test Reliable?

The server's first read is waiting for one byte and the client has sent nothing yet, so the second read is called while the first read is guaranteed pending. Then the server sends `Q` to the client **in the opposite direction**, proving read and write can both be outstanding. The client sends `R` to complete the first read.

In production, if the connection is closed/timed out while a read is pending, the operation may fail instead of receiving data. This test isolates the pending-read behavior on loopback.

## 16. Unconnected Channels: Errors Are Not EOF

A newly opened socket has no remote peer yet. On `read`/`write`, `NotYetConnectedException` indicates an **invalid lifecycle state**, rather than returning `-1`.

### 16.1. Program E — UnconnectedChannelDemo.java

```java
import java.nio.*;
import java.nio.channels.*;

public final class UnconnectedChannelDemo {
    public static void main(String[] args) throws Exception {
        try (AsynchronousSocketChannel client =
                     AsynchronousSocketChannel.open()) {
            boolean read = false, write = false;

            try {
                client.read(ByteBuffer.allocate(1));
            } catch (NotYetConnectedException expected) {
                read = true;
            }

            try {
                client.write(ByteBuffer.wrap(new byte[] {1}));
            } catch (NotYetConnectedException expected) {
                write = true;
            }

            System.out.println("readNotConnected=" + read);
            System.out.println("writeNotConnected=" + write);
            System.out.println("isOpen=" + client.isOpen());
        }
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 UnconnectedChannelDemo.java
java UnconnectedChannelDemo
```

**Verified stdout:**

```text
readNotConnected=true
writeNotConnected=true
isOpen=true
```

The program demonstrates that **open ≠ connected**. The channel stays open until the end of the try block, yet cannot read/write the stream before connecting successfully.

## 17. When ByteBuffer Is Empty: Result Is 0, Not EOF

If the destination buffer has `remaining()==0`, `read` can complete immediately with `0` without performing any network I/O operation.

This matters when an app reuses a fixed buffer and forgets to call `clear`, or fills the buffer and keeps calling `read`:

```java
ByteBuffer b = ByteBuffer.allocate(1);
b.put((byte) 42);
Future<Integer> f = channel.read(b); // remaining()==0.
```

This is an illustrative snippet. A result of `0` does not mean the peer sent EOF. In a frame reader, ensure destination **has free space** before calling `read`, or consume/compact data properly.

### 17.1. Program F — EmptyBufferDemo.java

```java
import java.net.*;
import java.nio.*;
import java.nio.channels.*;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.*;

public final class EmptyBufferDemo {
    public static void main(String[] args) throws Exception {
        try (AsynchronousServerSocketChannel listener =
                     AsynchronousServerSocketChannel.open();
             AsynchronousSocketChannel client =
                     AsynchronousSocketChannel.open()) {
            listener.bind(new InetSocketAddress(
                    InetAddress.getLoopbackAddress(), 0));
            Future<AsynchronousSocketChannel> incoming = listener.accept();
            client.connect((InetSocketAddress) listener.getLocalAddress())
                    .get(5, TimeUnit.SECONDS);

            try (AsynchronousSocketChannel server =
                         incoming.get(5, TimeUnit.SECONDS)) {
                int emptyRead = server.read(ByteBuffer.allocate(0))
                        .get(5, TimeUnit.SECONDS);

                client.write(ByteBuffer.wrap(
                    "Z".getBytes(StandardCharsets.US_ASCII)))
                    .get(5, TimeUnit.SECONDS);

                ByteBuffer target = ByteBuffer.allocate(1);
                int n = server.read(target).get(5, TimeUnit.SECONDS);
                target.flip();

                System.out.println("emptyRead=" + emptyRead);
                System.out.println("realRead=" + n);
                System.out.println("byte=" + (char) target.get());
            }
        }
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 EmptyBufferDemo.java
java EmptyBufferDemo
```

**Verified stdout:**

```text
emptyRead=0
realRead=1
byte=Z
```

`emptyRead=0` is not a close/error. Afterward the client sends `Z`, and the server reads one byte using a buffer with remaining space. Use `remaining()` when interpreting `0`.

## 18. Closing a Socket While a Read Is Pending

`AsynchronousSocketChannel.close()` is a resource-management action, not an automatic application EOF signal in all situations. If a socket is awaiting a read when another thread closes it, the pending read may complete **with failure** via a channel-closed exception instead of returning `-1`.

### 18.1. Why Does Close Differ from Remote Orderly FIN?

- Remote orderly `shutdownOutput`: read can receive any leftover bytes and then `-1`.
- Local close while read is pending: the local operation no longer has a resource to proceed and typically fails.
- Remote abrupt reset/disconnect: read/write can fail with `IOException`, not necessarily EOF.

Do not lump all three into one "finished reading data" state.

### 18.2. Program G — PendingCloseDemo.java

```java
import java.io.*;
import java.net.*;
import java.nio.*;
import java.nio.channels.*;
import java.util.concurrent.*;

public final class PendingCloseDemo {
    public static void main(String[] args) throws Exception {
        try (AsynchronousServerSocketChannel listener =
                     AsynchronousServerSocketChannel.open();
             AsynchronousSocketChannel client =
                     AsynchronousSocketChannel.open()) {
            listener.bind(new InetSocketAddress(
                    InetAddress.getLoopbackAddress(), 0));
            Future<AsynchronousSocketChannel> incoming = listener.accept();
            client.connect((InetSocketAddress) listener.getLocalAddress())
                    .get(5, TimeUnit.SECONDS);

            AsynchronousSocketChannel server =
                    incoming.get(5, TimeUnit.SECONDS);
            try {
                Future<Integer> pending =
                        server.read(ByteBuffer.allocate(2));
                server.close();

                boolean failed = false, io = false;
                try {
                    pending.get(5, TimeUnit.SECONDS);
                } catch (ExecutionException expected) {
                    failed = true;
                    io = expected.getCause() instanceof IOException;
                }

                System.out.println("readFailedAfterClose=" + failed);
                System.out.println("failureIsIOException=" + io);
                System.out.println("serverIsClosed=" +
                        (!server.isOpen()));
            } finally {
                server.close();
            }
        }
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 PendingCloseDemo.java
java PendingCloseDemo
```

**Verified stdout on the test environment:**

```text
readFailedAfterClose=true
failureIsIOException=true
serverIsClosed=true
```

In the test, the server read is awaiting 2 bytes and the peer has sent nothing. The server channel is closed, and the Future fails with a cause that is an instance of `IOException`.

**Do not hardcode a specific subclass across all environments** for all network shutdown/reset paths. `AsynchronousCloseException` is an error you may encounter when a channel closes during I/O, yet business logic should simply treat this as an operation failure and manage lifecycle cleanly.

## 19. Timeouts: Two Semantics That Must Be Separated

Two kinds of timeouts are often confused:

### 19.1. Future Waiter Timeout

```java
Future<Integer> pending = channel.read(dst);
int n = pending.get(5, TimeUnit.SECONDS);
```

This is an illustrative snippet. If `get` throws `TimeoutException`, **the waiter** did not receive a result on time, yet **the read may still be pending**. Therefore:

- Do not unconditionally start a second read, which can trigger `ReadPendingException`.
- Do not clear/recycle the buffer while the old read is still using it.
- Do not treat `TimeoutException` as receiving EOF.
- Have an explicit cancellation/close policy, especially before retrying.

### 19.2. Timeout Set on the Asynchronous Socket Read Itself

```java
channel.read(
        dst,
        500, TimeUnit.MILLISECONDS,
        attachment, completionHandler);
```

This is an illustrative snippet. If the operation's timeout expires before completion, the handler's `failed` receives `InterruptedByTimeoutException`. Java 17 documentation warns:

- **The `ByteBuffer` state after a timeout is undefined.**
- The implementation may put the read/write direction into an error state if it cannot guarantee no bytes were transferred.
- Subsequent I/O in that direction may throw an unspecified unchecked runtime exception.
- Do not "retry as if nothing happened" on that buffer/connection if the protocol requires correctness.

A safe recovery path is usually to **close the timed-out connection, release buffers per procedure, and re-initiate the request on a new connection if business logic allows**. Retries require idempotency since the remote peer may have received part of the request before the timeout.

### 19.3. Timeout ≤ 0 Means No Operation Limit

Per Java 17 `AsynchronousSocketChannel`, timed overloads treat values **≤0** as **no timeout**. Never pass `0` thinking it triggers an immediate timeout.

## 20. Program H — TimedReadDemo.java

This is a dedicated test for a **socket operation** timeout, not `Future.get`. A loopback connection is established while the peer sends no bytes; the server starts a read with an 80ms timeout, the handler receives the error, and the program closes the socket.

```java
import java.net.*;
import java.nio.*;
import java.nio.channels.*;
import java.util.concurrent.*;

public final class TimedReadDemo {
    public static void main(String[] args) throws Exception {
        try (AsynchronousServerSocketChannel listener =
                     AsynchronousServerSocketChannel.open();
             AsynchronousSocketChannel client =
                     AsynchronousSocketChannel.open()) {
            listener.bind(new InetSocketAddress(
                    InetAddress.getLoopbackAddress(), 0));
            Future<AsynchronousSocketChannel> incoming = listener.accept();
            client.connect((InetSocketAddress) listener.getLocalAddress())
                    .get(5, TimeUnit.SECONDS);

            try (AsynchronousSocketChannel server =
                         incoming.get(5, TimeUnit.SECONDS)) {
                CompletableFuture<Throwable> result =
                        new CompletableFuture<>();

                server.read(
                    ByteBuffer.allocate(1),
                    80, TimeUnit.MILLISECONDS,
                    null,
                    new CompletionHandler<Integer, Void>() {
                        public void completed(Integer n, Void a) {
                            result.complete(
                                new IllegalStateException(
                                    "Unexpected " + n));
                        }
                        public void failed(Throwable t, Void a) {
                            result.complete(t);
                        }
                    });

                Throwable t = result.get(5, TimeUnit.SECONDS);
                System.out.println("timedOut=" +
                        (t instanceof InterruptedByTimeoutException));
                System.out.println("failureType=" +
                        t.getClass().getSimpleName());
            }
        }
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 TimedReadDemo.java
java TimedReadDemo
```

**Observed stdout on JDK/Windows:**

```text
timedOut=true
failureType=InterruptedByTimeoutException
```

Do not use this output to benchmark the scheduler's 80ms precision. It only checks that the timeout is delivered to the handler with the expected exception type. Afterward try-with-resources closes the connection; the code never reads the buffer used in the timed-out operation.

## 21. CompletionHandler: Continuing Partial Reads/Writes with State

With `CompletionHandler<Integer,A>`:

- `completed(n, attachment)` receives progress of **one** operation.
- `failed(error, attachment)` receives failures.
- If more bytes are needed, the handler must initiate the **next operation** after the previous one completes.
- The state/attachment must hold the `ByteBuffer`, progress, frame size, and workflow outcome.
- Never share a single static `ByteBuffer` across all connections.
- Bound pending operations, memory, threads/queues, and timeouts.

### 21.1. Handlers Must Terminate the Workflow with Success or Failure

A callback that only logs an exception without completing an application `CompletableFuture`/promise can leave callers waiting forever. Conversely, if `completed(n)` receives `n` smaller than expected yet reports success, that is silent truncation.

### 21.2. Avoid Heavy Business Processing Directly in Callbacks

Callbacks may run on the asynchronous channel group's executor. Blocking DB/HTTP calls or heavy parsing inside handlers slows down other I/O completions. Offload heavy work to a bounded worker queue while preserving per-connection ordering.

### 21.3. Caveats on Timeout/Cancellation

If a handler chain is pending and the caller's deadline expires, do not automatically wipe state/buffers just because an application-level `CompletableFuture.cancel` was called. That Future was created by the app and does not guarantee cancelling underlying socket I/O. Define an explicit ownership/cancellation policy.

## 22. Program I — HandlerEchoDemo.java

Server example using `CompletionHandler` to read all four bytes `PING` and write back `PONG`; both read and write callbacks loop if an operation transfers only part of the buffer.

```java
import java.io.*;
import java.net.*;
import java.nio.*;
import java.nio.channels.*;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.*;

public final class HandlerEchoDemo {
    static final class State {
        final AsynchronousSocketChannel ch;
        final ByteBuffer inbound = ByteBuffer.allocate(4);
        final CompletableFuture<String> done = new CompletableFuture<>();
        int zeros;

        State(AsynchronousSocketChannel ch) {
            this.ch = ch;
        }

        void start() {
            ch.read(inbound, this, new CompletionHandler<Integer, State>() {
                public void completed(Integer n, State s) {
                    try {
                        if (n == null || n < 0)
                            throw new EOFException("Early EOF");
                        if (n == 0 && ++s.zeros > 16)
                            throw new IOException("Stalled read");
                        if (n > 0) s.zeros = 0;

                        if (s.inbound.hasRemaining()) {
                            s.ch.read(s.inbound, s, this);
                            return;
                        }

                        s.inbound.flip();
                        byte[] a = new byte[s.inbound.remaining()];
                        s.inbound.get(a);
                        String request =
                                new String(a, StandardCharsets.US_ASCII);

                        ByteBuffer out = ByteBuffer.wrap(
                                "PONG".getBytes(StandardCharsets.US_ASCII));

                        s.ch.write(out, s,
                                new CompletionHandler<Integer, State>() {
                            public void completed(Integer w, State state) {
                                try {
                                    if (w == null || w < 0)
                                        throw new IOException("Invalid write");
                                    if (w == 0 && ++state.zeros > 16)
                                        throw new IOException("Stalled write");
                                    if (w > 0) state.zeros = 0;

                                    if (out.hasRemaining()) {
                                        state.ch.write(out, state, this);
                                        return;
                                    }
                                    state.done.complete(request);
                                } catch (Throwable err) {
                                    state.done.completeExceptionally(err);
                                }
                            }

                            public void failed(Throwable err, State state) {
                                state.done.completeExceptionally(err);
                            }
                        });
                    } catch (Throwable err) {
                        s.done.completeExceptionally(err);
                    }
                }

                public void failed(Throwable err, State s) {
                    s.done.completeExceptionally(err);
                }
            });
        }
    }

    static void writeAll(AsynchronousSocketChannel ch, ByteBuffer b)
            throws Exception {
        int zeros = 0;
        while (b.hasRemaining()) {
            int n = ch.write(b).get(5, TimeUnit.SECONDS);
            if (n == 0 && ++zeros > 16)
                throw new IOException("Stalled write");
            if (n < 0)
                throw new IOException("Invalid write");
            if (n > 0) zeros = 0;
        }
    }

    static String readExactly(AsynchronousSocketChannel ch, int len)
            throws Exception {
        ByteBuffer b = ByteBuffer.allocate(len);
        int zeros = 0;
        while (b.hasRemaining()) {
            int n = ch.read(b).get(5, TimeUnit.SECONDS);
            if (n < 0) throw new EOFException("Early EOF");
            if (n == 0 && ++zeros > 16)
                throw new IOException("Stalled read");
            if (n > 0) zeros = 0;
        }
        b.flip();
        byte[] bytes = new byte[b.remaining()];
        b.get(bytes);
        return new String(bytes, StandardCharsets.US_ASCII);
    }

    public static void main(String[] args) throws Exception {
        try (AsynchronousServerSocketChannel listener =
                     AsynchronousServerSocketChannel.open();
             AsynchronousSocketChannel client =
                     AsynchronousSocketChannel.open()) {
            listener.bind(new InetSocketAddress(
                    InetAddress.getLoopbackAddress(), 0));
            Future<AsynchronousSocketChannel> incoming = listener.accept();
            client.connect((InetSocketAddress) listener.getLocalAddress())
                    .get(5, TimeUnit.SECONDS);

            try (AsynchronousSocketChannel server =
                         incoming.get(5, TimeUnit.SECONDS)) {
                State state = new State(server);
                state.start();

                writeAll(client, ByteBuffer.wrap(
                        "PING".getBytes(StandardCharsets.US_ASCII)));

                String echo = readExactly(client, 4);
                String seen = state.done.get(5, TimeUnit.SECONDS);

                System.out.println("handlerReceived=" + seen);
                System.out.println("clientResponse=" + echo);
                System.out.println("handlerDone=" +
                        state.done.isDone());
            }
        }
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 HandlerEchoDemo.java
java HandlerEchoDemo
```

**Verified stdout:**

```text
handlerReceived=PING
clientResponse=PONG
handlerDone=true
```

### 22.1. Why Does State Own Its Own ByteBuffer and Future?

Each connection has independent state. The read handler never starts a second read on the same channel **before the previous one completes**; the write handler never starts the next write until the previous one finishes.

### 22.2. A Limitation of the Example

This is a fixed 4-byte frame focused on chaining partial operations. Production needs to parse multiple frames on the same connection, transition cleanly to shutdown, support backpressure, deadlines, validation, initiation errors, and avoid processing large payloads inside callbacks.

## 23. Accept Is Also a One-at-a-Time Asynchronous Operation

`AsynchronousServerSocketChannel` allows only **one outstanding `accept`** on the same listener.

Calling `accept()` while another accept is incomplete throws `AcceptPendingException`. This does not forbid serving **multiple clients at once**: once a connection is accepted, the listener can register the next accept while accepted sockets are handled independently.

### 23.1. Program J — AcceptPendingDemo.java

```java
import java.net.*;
import java.nio.channels.*;
import java.util.concurrent.*;

public final class AcceptPendingDemo {
    public static void main(String[] args) throws Exception {
        try (AsynchronousServerSocketChannel listener =
                     AsynchronousServerSocketChannel.open();
             AsynchronousSocketChannel client =
                     AsynchronousSocketChannel.open()) {
            listener.bind(new InetSocketAddress(
                    InetAddress.getLoopbackAddress(), 0));
            Future<AsynchronousSocketChannel> pending =
                    listener.accept();

            boolean duplicate = false;
            try {
                listener.accept();
            } catch (AcceptPendingException expected) {
                duplicate = true;
            }

            client.connect(
                    (InetSocketAddress) listener.getLocalAddress())
                    .get(5, TimeUnit.SECONDS);

            try (AsynchronousSocketChannel peer =
                         pending.get(5, TimeUnit.SECONDS)) {
                System.out.println("acceptPendingRejected=" + duplicate);
                System.out.println("acceptedConnected=" +
                        (peer.getRemoteAddress() != null));
            }
        }
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 AcceptPendingDemo.java
java AcceptPendingDemo
```

**Verified stdout:**

```text
acceptPendingRejected=true
acceptedConnected=true
```

Lesson: one pending accept does not mean the server "supports only one client for life." Whenever an accept completes, a new accept can be initiated; still, enforce caps on connections, read/write operations, memory, and cleanup.

## 24. shutdownInput and shutdownOutput per the Java API

Per the Java 17 documentation:

- `shutdownInput()`: stops reading; **subsequent reads** return `-1`. Effects on an already-pending read or bytes sitting in the receive buffer are **system-dependent**, so avoid using it as a way to "flush" data.
- `shutdownOutput()`: stops writing; **subsequent writes** fail with `ClosedChannelException`. Effects on a pending write are also system-dependent.
- Neither method **closes the channel**; `isOpen()` can remain true because the other half remains active.
- Calling `shutdownOutput()` while response bytes remain unsent by the application can cause truncation.

### 24.1. Program K — ShutdownDirectionDemo.java

```java
import java.net.*;
import java.nio.*;
import java.nio.channels.*;
import java.util.concurrent.*;

public final class ShutdownDirectionDemo {
    public static void main(String[] args) throws Exception {
        try (AsynchronousServerSocketChannel listener =
                     AsynchronousServerSocketChannel.open();
             AsynchronousSocketChannel client =
                     AsynchronousSocketChannel.open()) {
            listener.bind(new InetSocketAddress(
                    InetAddress.getLoopbackAddress(), 0));
            Future<AsynchronousSocketChannel> pending =
                    listener.accept();
            client.connect(
                    (InetSocketAddress) listener.getLocalAddress())
                    .get(5, TimeUnit.SECONDS);

            try (AsynchronousSocketChannel server =
                         pending.get(5, TimeUnit.SECONDS)) {
                client.shutdownOutput();

                int serverEof = server.read(ByteBuffer.allocate(1))
                        .get(5, TimeUnit.SECONDS);

                boolean blocked = false;
                try {
                    client.write(ByteBuffer.wrap(new byte[] {1}))
                            .get(5, TimeUnit.SECONDS);
                } catch (ExecutionException e) {
                    blocked = e.getCause()
                            instanceof ClosedChannelException;
                }

                server.shutdownInput();
                int localRead = server.read(ByteBuffer.allocate(1))
                        .get(5, TimeUnit.SECONDS);

                System.out.println("peerSawEof=" +
                        (serverEof == -1));
                System.out.println("writeAfterShutdownRejected=" + blocked);
                System.out.println("readAfterShutdownInputIsEof=" +
                        (localRead == -1));
                System.out.println("channelStillOpen=" +
                        client.isOpen());
            }
        }
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 ShutdownDirectionDemo.java
java ShutdownDirectionDemo
```

**Verified stdout:**

```text
peerSawEof=true
writeAfterShutdownRejected=true
readAfterShutdownInputIsEof=true
channelStillOpen=true
```

This tests on a socket with no pending writes during shutdown, avoiding assumptions about behaviors the Java docs call system-dependent. A write Future after `shutdownOutput` failed with `ExecutionException` caused by `ClosedChannelException` on the tested runtime.

## 25. Connecting to an Unresolved Address

`InetSocketAddress.createUnresolved(host,port)` creates an address object not resolved via DNS. Calling `AsynchronousSocketChannel.connect(unresolvedAddress)` throws `UnresolvedAddressException` at initiation time.

Do not confuse this error with general DNS lookup failures: if the application deliberately builds an unresolved address, the API has clear grounds to reject before connecting. When using real hostnames, define resolution rules, deadlines, IPv4/IPv6 preferences, and retries separately.

### 25.1. Program L — UnresolvedConnectDemo.java

```java
import java.net.*;
import java.nio.channels.*;

public final class UnresolvedConnectDemo {
    public static void main(String[] args) throws Exception {
        try (AsynchronousSocketChannel client =
                     AsynchronousSocketChannel.open()) {
            boolean rejected = false;
            try {
                client.connect(
                    InetSocketAddress.createUnresolved(
                            "invalid.example", 12345));
            } catch (UnresolvedAddressException expected) {
                rejected = true;
            }
            System.out.println("unresolvedRejected=" + rejected);
        }
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 UnresolvedConnectDemo.java
java UnresolvedConnectDemo
```

**Verified stdout:**

```text
unresolvedRejected=true
```

The program performs no DNS query for `invalid.example`; `createUnresolved` itself produces an unresolved object to illustrate the precondition.

## 26. Connection Refused and Connect Errors via Future

If the client tries to connect to an endpoint with no listener or blocked by a network/firewall, `connect` may fail. When using:

```java
Future<Void> connecting = client.connect(remote);
try {
    connecting.get(5, TimeUnit.SECONDS);
} catch (ExecutionException e) {
    Throwable cause = e.getCause();
    // IOException, depending on OS/provider/network conditions.
}
```

This is an **illustrative snippet**. The Java docs specify that if a connect operation fails, the channel is **closed**. Therefore, to retry, create a **new socket** and connect again; never reuse a failed channel.

### 26.1. Do Not Rely on a Fixed Error Message

The same endpoint may be refused, unreachable, reset, timed out, or blocked by a firewall. Specific `IOException` subclasses, causes, and messages vary by OS/network. Never write logic like:

```java
if (error.getMessage().contains("Connection refused")) {
    // Not portable enough to serve as the sole basis of retry policy.
}
```

Instead, classify I/O failures, known request outcomes, idempotency, and retry deadlines.

### 26.2. Program M — ConnectRefusalDemo.java

The program uses a short-lived `ServerSocket` to reserve a loopback port, closes it immediately, and then attempts to connect to that port. In the test environment, with no listener remaining, connect is refused. **This test has a race**: theoretically another process could grab the freed port. Hence the stdout below is an observed result, not an invariant guarantee across every environment.

```java
import java.net.*;
import java.nio.channels.*;
import java.util.concurrent.*;

public final class ConnectRefusalDemo {
    public static void main(String[] args) throws Exception {
        InetAddress loopback = InetAddress.getLoopbackAddress();
        int port;
        try (ServerSocket reserved = new ServerSocket(0, 1, loopback)) {
            port = reserved.getLocalPort();
        }

        try (AsynchronousSocketChannel client =
                     AsynchronousSocketChannel.open()) {
            boolean failed = false;
            String cause = "";
            try {
                client.connect(new InetSocketAddress(loopback, port))
                        .get(3, TimeUnit.SECONDS);
            } catch (ExecutionException e) {
                failed = true;
                cause = e.getCause().getClass().getSimpleName();
            }

            System.out.println("connectionFailed=" + failed);
            System.out.println("failureCause=" + cause);
            System.out.println("closedOnFailure=" +
                    (!client.isOpen()));
        }
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 ConnectRefusalDemo.java
java ConnectRefusalDemo
```

**Observed stdout on JDK/Windows:**

```text
connectionFailed=true
failureCause=IOException
closedOnFailure=true
```

`failureCause=IOException` is the actual class name in that run, **not a Java rule guaranteeing that exact class name** for all connect errors. The educational takeaway is that **the Future reports failure**, and the channel closes after a failed connection.

## 27. Handling Zero-Progress and Backpressure

A read/write operation may return `0`. If the buffer has remaining space/bytes yet the provider repeatedly transfers zero bytes, a loop like:

```java
while (buffer.hasRemaining()) {
    int n = channel.write(buffer).get();
    // Must handle n=0 and deadlines; avoid an infinite busy loop.
}
```

is an **incomplete illustrative snippet**.

Recommended practices:

- Never initiate a read into a full buffer or a write from an empty buffer.
- Maintain an overall deadline for the request, not only per-operation timeouts.
- Cap zero-progress retries; back off or schedule event-driven retries if appropriate.
- Cap outstanding buffers, queued bytes, connections, and completed-callback tasks.
- If a connection is slow, do not let queues grow unboundedly and exhaust memory.
- Never swallow `IOException` and keep sending on a broken channel.
- Return a clear error status to the caller if a request could not be fully sent/read.

**Backpressure** is the mechanism for throttling producers when consumers/networks fall behind. `AsynchronousSocketChannel` does not automatically turn application queues into bounded queues.

### 27.1. Successful Write May Only Be Local Progress

The byte count returned by `write` reflects progress at the asynchronous channel layer, not proof that the peer received the full business message. If the application requires exactly-once/committed guarantees, use request IDs, responses/ACKs, persisted state, and idempotency. TCP ensures ordered stream delivery while a connection is healthy, yet the application must still handle failure **after sending but before receiving an ACK**.

### 27.2. One Close Does Not Guarantee the Remote Side Read Everything

Never call write once, immediately call `close`, and assume the peer processed the data. If an end-of-message/ACK is required, wait for `writeAll`, read the protocol response, and shut down orderly.

## 28. Recovery and Retries After Connection Errors

To design reconnection/retries:

1. Distinguish errors **before connect**, **during connect**, **while sending body**, and **while receiving response**.
2. If connect fails, **the channel is closed**; create a new channel when retrying.
3. If a write may have sent part of a request, never automatically retry the whole request on a new connection without an idempotency strategy.
4. If read hits EOF before the full frame arrives, report a truncated response rather than returning a partial payload as valid.
5. If read throws `IOException` after receiving part of a response, the caller must know the response is incomplete.
6. On a socket operation timeout, the buffer may be undefined; normally tear down the connection and rebuild state rather than unsafely reusing it.
7. Apply bounded exponential backoff/jitter where appropriate; never retry infinitely.
8. Never retry precondition errors like `NotYetConnectedException` in a spin loop; fix lifecycle state.
9. Log the proper exception category and state (connect/read/write, bytes transferred, request ID) while avoiding leaking secrets/payloads.
10. Limit connections, pool resources, executor threads, and deadlines.

### 28.1. Distinguishing Safe Retries from Duplicate-Producing Retries

- Idempotent requests (e.g., reading state by key) are easier to retry safely.
- State-mutating requests (e.g., "debit account") must carry a request ID and server-side deduplication to prevent double execution after network failures.
- A client receiving EOF while awaiting an ACK **does not prove the server never executed the request**.

That is a distributed application-layer problem, unsolvable by merely swapping `Future` for `CompletionHandler`.

## 29. Scattering/Gathering: Optimizing Multiple ByteBuffers

`AsynchronousSocketChannel` provides overloads to read/write multiple `ByteBuffer`s at once:

```java
channel.read(buffers, offset, length,
        timeout, TimeUnit.MILLISECONDS,
        attachment, handler);

channel.write(buffers, offset, length,
        timeout, TimeUnit.MILLISECONDS,
        attachment, handler);
```

This is an **illustrative snippet**, where `buffers` is a `ByteBuffer[]` array and `attachment/handler` must match the generic types. Scattering/gathering overloads use **`Long`** results in `CompletionHandler<Long,A>`, rather than `Integer` as in single-buffer reads/writes.

They still obey the **partial progress** rule: the total `remaining` across buffers is the maximum transfer size, with no guarantee all bytes transfer in one operation.

They are unnecessary for basic examples; when learning framing, you still must validate lengths, handle EOF, bound memory, and manage buffer ownership.

## 30. Connection Error Types in Real Programs

### 30.1. No Listener at Destination Address

Connect Future fails; caller inspects `ExecutionException.getCause()`. The channel closes if the connection could not be established. Check the endpoint, port, firewall, service discovery, and retry policy; do not rely on a single `IOException` subclass.

### 30.2. Peer Closes Write Direction While Local Side Expects More Body

`read` may return `-1`. If framing requires `N` bytes and only `M` arrived, report EOF/truncated. If the protocol legitimately uses EOF, treat it as end of message.

### 30.3. Peer Resets Connection Abruptly

`read/write` or Future completion may receive `IOException`. The exact exception type and detection timing depend on the OS. Never convert a reset into a successful response.

### 30.4. Closing Channel While Operations Are Pending

Pending operations may fail. Once a channel is closed, never treat a pending `ByteBuffer` as "guaranteed no bytes went out"; manage completion/lifecycle per contract.

### 30.5. Overlapping Read or Write on the Same Socket

`ReadPendingException` and `WritePendingException` indicate the state machine is not coordinating properly. Never submit operations in the same direction until the current operation completes.

### 30.6. Operation Timeout

`InterruptedByTimeoutException` differs from `Future` waiter `TimeoutException`. Operation timeouts can leave buffers/channel direction unusable; usually close and reconnect.

### 30.7. Race Between Read, Shutdown, and Close

The effect of shutdown on **outstanding I/O** is somewhat system-dependent. Never design a flow where a socket with a pending write is abruptly shut down by another thread while promising all bytes arrived. Enforce clear sequencing between `writeAll` completion, `shutdownOutput`, and reading the response.

## 31. Security and Production Readiness

### 31.1. Never Trust a Peer-Supplied Length-Prefix

Validate length before allocating; bound frame size, total bytes, concurrent requests, minimum transfer rate/timeouts, and connection quotas. A huge length header can cause resource exhaustion.

### 31.2. Untrusted Input Needs Safe Decoding/Parsing

UTF-8 may be malformed; `CharsetDecoder` supports `CodingErrorAction.REPORT` if needed. Never assume arbitrary wire bytes form a valid `String`, and never deserialize Java objects from the network without strict validation/schemas.

### 31.3. AsynchronousSocketChannel Does Not Automatically Provide TLS

The API is a stream TCP socket; it **does not encrypt data or authenticate peers with TLS**. When transmitting secrets over untrusted networks, use an appropriate TLS implementation/wrapper like `SSLEngine` with a carefully designed state machine, or a maintained networking/TLS library. Never equate using NIO.2 with secure communication.

### 31.4. Protecting the Application from Slow Clients

If every client holds a large buffer, many concurrent connections can create memory pressure even without blocking threads. Bound connection count, pending bytes, frame size, deadlines, retries, executors, queues, and logging.

### 31.5. Connection Lifecycles Need Clear Ownership

An accepted channel must be closed exactly once per policy when the request finishes or is cancelled. The listener has a separate lifecycle from accepted sockets. If using a self-managed `AsynchronousChannelGroup`, shut it down cleanly without aborting active tasks unexpectedly.

### 31.6. Never Extrapolate Internet Performance from Loopback

Loopback has minimal latency and does not represent the Internet. Real network testing involves packet loss/reordering at TCP/IP (TCP still presents an ordered stream), connection resets, latency, firewalls, TLS, backpressure, DNS, and server load. Algorithm correctness must never depend on packet-aligned read counts.

## 32. Testing Matrix

| Test | What to Verify | What Must Not Be Assumed |
| --- | --- | --- |
| Open client socket | `isOpen()==true`, unconnected | Open means connected |
| Bind server | Listener has local address | Bind is always permitted in every sandbox |
| Accept client | Returns separate server socket | Accept Future returns the listener |
| Read/write 4 bytes | `PING`/`PONG` intact | One read always returns all 4 immediately |
| Length-prefix + UTF-8 | 7-byte frame round-trips | One character always fits in one chunk |
| 3-byte buffer | 7-byte body needs ≥3 app chunks | OS emits exactly 3 TCP packets |
| Zero-byte read result | Zero progress | Zero equals EOF |
| Remote half-close | Consumes bytes then EOF | Local channel closed completely |
| Local `shutdownOutput` | Further writes rejected | Cannot read response |
| Local `shutdownInput` | Subsequent reads return -1 | Pending reads/buffered data behave identically everywhere |
| Close pending read | Future fails | Always returns EOF `-1` |
| ReadPending | Second read rejected | Two same-direction reads run in parallel |
| Write while read pending | Allowed to run | Can add a second read |
| AcceptPending | Second accept rejected while first pending | Listener only accepts one client ever |
| Read/write unconnected | `NotYetConnectedException` | Error means EOF |
| Timed operation | `InterruptedByTimeoutException` | Buffer remains intact after timeout |
| `Future.get(timeout)` | Caller wait expired | Operation was cancelled |
| Unresolved remote address | `UnresolvedAddressException` | API DNS-resolves an explicitly unresolved address |
| Connect to freed local port | May be refused | Always exact `IOException` subclass/message |
| Connect failure | Channel closed | Can retry on same channel |
| Server EOF before full frame | Reports truncated | Automatically pads missing bytes |
| Partial write | Loops until drained | One write sends everything |
| Multiple outstanding buffers | Separate buffer per op | Buffers are thread-safe because channel is |
| Security | Bounded frames, validation, TLS where needed | NIO.2 TCP encrypts by default |

### 32.1. Deterministic Unit Tests for Partial Results

Loopback networking often delivers small payloads in a single read, making random partial results hard to trigger reliably. Instead of hoping the OS fragments packets, test your logic with an adapter/fake completion source simulating partial outcomes:

```text
write of 6 bytes:
  callback n=2 → remaining4
  callback n=1 → remaining3
  callback n=3 → remaining0 → success

readExactly 6:
  callback n=2 → remaining4
  callback n=2 → remaining2
  callback n=-1 → truncated frame, not success
```

This is a logical test scenario, not OS stdout. Combine **synthetic unit tests** with **loopback/network integration tests**. On real networks, never assert exact `read`/`write` call counts or packet boundaries.

### 32.2. Test Results May Vary Across OSes

The demo programs ran successfully on JDK24 Windows with `--release 17`. This verifies API usage and stdout **in the test environment**, without guaranteeing permission to open loopback sockets in every sandbox; specific connect-refusal exceptions and timeout timings can vary.

## 33. Common Pitfalls to Avoid

1. **One `write` is a complete message.** Wrong: check `hasRemaining` and loop.
2. **One `read` receives the exact message the sender wrote.** Wrong: TCP is a stream; use framing.
3. **Ignoring `n`.** Wrong: use actual `n` to track transferred bytes.
4. **Calling `read` into a buffer with no remaining space and thinking the peer hit EOF.** Wrong: `read` can return 0.
5. **Calling `clear` while the buffer still has unsent bytes.** Wrong: causes data loss.
6. **Calling `flip` on a freshly wrapped buffer before putting data.** Wrong: can set `limit=0`.
7. **Treating `n==0` and `n==-1` both as EOF.** Wrong: EOF is `-1`.
8. **Treating every `-1` read as a network error.** Wrong: orderly half-close can be valid protocol behavior.
9. **Treating every `IOException` as valid EOF.** Wrong: resets/closes/connect failures need separate handling.
10. **Not validating length-prefix.** Wrong: OOM/DoS risk.
11. **Decoding UTF-8 chunks individually.** Wrong: splits multi-byte characters mid-sequence.
12. **Issuing two outstanding reads on one socket.** Wrong: `ReadPendingException`.
13. **Issuing two outstanding writes on one socket.** Wrong: `WritePendingException`.
14. **Issuing two outstanding accepts on a listener.** Wrong: `AcceptPendingException`.
15. **Calling read/write before connect.** Wrong: `NotYetConnectedException`.
16. **Retrying connect on a failed channel.** Wrong: connect failure closes the channel.
17. **Assuming `Future.get(timeout)` cancels I/O.** Wrong: the operation may remain pending.
18. **Retrying after a timed socket read while reusing the buffer as if untouched.** Wrong: buffer state may be undefined.
19. **Closing the socket before `writeAll` completes.** Wrong: risks truncation/failure.
20. **Calling `shutdownOutput` while a write is pending.** Wrong: pending op behavior is system-dependent.
21. **Sharing one `ByteBuffer` for concurrent pending read and write.** Wrong: buffers are not thread-safe.
22. **Having no response/ACK when confirming business success.** Wrong: write completion does not prove remote commit.
23. **Forgetting to close accepted sockets.** Wrong: leaks network resources.
24. **Logging full payloads containing secrets on exception.** Wrong: enforce privacy/logging policies.
25. **Assuming asynchronous sockets provide TLS by default.** Wrong: a separate TLS layer is required.
26. **Relying on connection refused cause class/message.** Wrong: OS/providers differ.
27. **Concluding production readiness from loopback success.** Wrong: must test latency, firewalls, resets, and load.
28. **Retrying all network failures infinitely.** Wrong: apply bounds, backoff, idempotency, and deadlines.

## 34. Practice Exercises with Suggested Answers

**Exercise 1.** Client sends `ABC` and `DEF` in two writes. Can the receiver read `ABCDEF` in a single read? **Yes.** TCP does not preserve write boundaries.

**Exercise 2.** Why doesn't `AsynchronousSocketChannel.read` take a `long filePosition`? **Because a socket is a stream**, not a random-access file.

**Exercise 3.** Source `ByteBuffer` has `remaining=10`; write returns 3. What remains? **7 bytes** still need to be sent if the protocol requires it.

**Exercise 4.** A read into a capacity-4 buffer returns 2. Before parsing data, which method do you call? **`flip`** to set `limit=2`.

**Exercise 5.** You want to read an exact 8-byte frame. Reads return `3`, `2`, `-1`. Result? **Truncated frame**; do not return the 5-byte payload as success.

**Exercise 6.** Read returns 0 while `buffer.remaining=0`. Is that EOF? **No.**

**Exercise 7.** A socket already has a pending read; issuing a new read throws what? **`ReadPendingException`**.

**Exercise 8.** Can you write while a read is pending? **Yes**, at most one outstanding write in the opposite direction.

**Exercise 9.** Server listener has a pending accept; calling accept again throws? **`AcceptPendingException`**.

**Exercise 10.** Client is open but not connected; calling write throws? **`NotYetConnectedException`**.

**Exercise 11.** Client calls `shutdownOutput` and wants to read the response? **Still readable** if the socket stays open and the peer sends a response.

**Exercise 12.** Client calls `shutdownOutput` and then calls write again? **`ClosedChannelException`** per contract; via Future, wrapped in `ExecutionException`'s cause.

**Exercise 13.** Server finished reading the request and receives `-1`; is that an error? **Depends on the protocol**: valid for EOF-delimited requests, an error if a frame is incomplete.

**Exercise 14.** Peer resets abruptly: can a read `IOException` be treated as `-1`? **No.** Handle the error separately.

**Exercise 15.** If `Future.get(1,SECONDS)` times out, did the operation definitely stop? **No.**

**Exercise 16.** After a timeout directly inside `socket.read(dst,timeout,...)`, what state is the buffer in? **Undefined**, likely requiring discard and close.

**Exercise 17.** Read `length prefix = 2,000,000,000`; should you allocate immediately? **No**; validate max frame size and quotas.

**Exercise 18.** A payload containing a UTF-8 emoji is split across two chunks. Is decoding each chunk and concatenating safe? **No**; use a stateful decoder or accumulate the full frame bytes first.

**Exercise 19.** Connect fails; can you reuse the channel to call connect again? **No**, failure closes the channel; create a new channel.

**Exercise 20.** Why is a response ACK more important than write completion for transactions? **An ACK can confirm server processing** per contract; write only indicates local operation progress.

**Exercise 21.** Is a test hardcoding `readCount == 3` portable? **No.** Test the final payload/bytes and partial logic with a fake adapter.

**Exercise 22.** A service has 100,000 clients, each holding a 64KB buffer; what problems must be solved? **Memory quotas/backpressure, connection caps, deadlines, and resource ownership**.

**Exercise 23.** Do asynchronous TCP sockets provide TLS automatically? **No**, a TLS layer is required.

**Exercise 24.** Outline a server loop reading a frame and returning a response: **one pending accept, separate accepted socket, read full header, validate length, read full body, `writeAll` response, deadlines, cleanup**.

**Exercise 25.** Why can data sent over a socket be processed twice after a retry? **The client might miss the ACK even though the server processed it**; request IDs and idempotency are needed.

**Exercise 26.** Distinguish `AsynchronousCloseException`, `InterruptedByTimeoutException`, and EOF. **Close during pending I/O = failure**, timed operation = failure with unsafe buffer, EOF = normal stream termination when matching protocol.

**Exercise 27.** When the server reads `-1` before finishing the body of a length-prefixed frame, what should it do? **Report truncated**, log state, and never parse partial bytes as a complete message.

**Exercise 28.** A read buffer is partially filled and waiting for more bytes of the frame; should you clear the buffer? **No**, keep what was received and issue the next read to fill the rest.

**Exercise 29.** Does every request need a new connection or can connections be reused? **Depends on framing and lifecycle.** EOF-delimited requests via `shutdownOutput` cannot send further requests in that direction.

**Exercise 30.** Is a connection refused error always `ConnectException` across every OS? **No.** Handle `IOException`/cause per observed result and policy.

## 35. Pre-Production Checklist

- [ ] Understand that TCP is a byte stream with no message boundaries.
- [ ] Use protocol framing with explicit lengths/limits.
- [ ] Bind listener before accept; connect client before read/write.
- [ ] At most one outstanding accept per listener.
- [ ] At most one outstanding read and one outstanding write per socket.
- [ ] Dedicated buffer per operation; never mutate while pending.
- [ ] Check `n>0`, `n==0`, `n==-1` on reads.
- [ ] Loop writes until `!hasRemaining`.
- [ ] Loop reads until full frame or EOF; report truncated appropriately.
- [ ] Never merge `IOException`, timeout, and EOF into one state.
- [ ] Distinguish half-close from full close.
- [ ] Never call `shutdownOutput` before required outbound bytes have finished per protocol.
- [ ] Handle `NotYetConnectedException`/`AlreadyConnectedException`.
- [ ] Handle `ReadPendingException`/`WritePendingException`/`AcceptPendingException`.
- [ ] Handle failed connects and never reuse a failed channel.
- [ ] Socket operation timeouts can leave `ByteBuffer` undefined.
- [ ] `Future.get` timeout does not cancel the operation by default.
- [ ] Catch errors at initiation and in `failed` callbacks / Future causes.
- [ ] Bound frame length, memory, queues, connections, and CPU.
- [ ] Enforce overall deadlines, backoff, and bounded retries.
- [ ] Enforce idempotency when retrying state-mutating requests.
- [ ] Never treat write completion as a remote business ACK.
- [ ] Decode UTF-8 cleanly across boundaries.
- [ ] Never hardcode packet boundaries or read counts across OSes.
- [ ] Use try-with-resources/explicit ownership for accepted sockets and listeners.
- [ ] Never run heavy blocking business logic inside completion callbacks.
- [ ] Use TLS when needed, as NIO.2 TCP sockets do not encrypt automatically.
- [ ] Test with loopback, fake partial events, and real network environments.
- [ ] Use only current Java 17+ knowledge and document platform-dependent behaviors.

## 36. Official Documentation Used

- [Java SE 17 — `AsynchronousSocketChannel`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/channels/AsynchronousSocketChannel.html): lifecycle, connect, one pending read/write, shutdownInput/Output, read/write timeouts, and buffer state.
- [Java SE 17 — `AsynchronousServerSocketChannel`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/channels/AsynchronousServerSocketChannel.html): listener bind/accept, `NotYetBound`, and `AcceptPending`.
- [Java SE 17 — `AsynchronousByteChannel`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/channels/AsynchronousByteChannel.html): partial read/write, `0` with empty buffer, `-1` EOF, and buffer ownership.
- [Java SE 17 — `CompletionHandler`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/channels/CompletionHandler.html): `completed` and `failed` callbacks.
- [Java SE 17 — `ByteBuffer`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/ByteBuffer.html): buffer positions, limits, reading/writing data, UTF-8.
- [Java SE 17 — `Buffer`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/Buffer.html): flip, clear, compact, remaining.
- [Java SE 17 — `Future`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/Future.html): `get`, `get(timeout)`, cancellation.
- [Java SE 17 — `InterruptedByTimeoutException`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/channels/InterruptedByTimeoutException.html): timeout during asynchronous socket operation.
- [Java SE 17 — `ReadPendingException`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/channels/ReadPendingException.html) and [`WritePendingException`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/channels/WritePendingException.html): limits on outstanding operations.
- [Java SE 17 — `AsynchronousCloseException`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/channels/AsynchronousCloseException.html): close while operation is pending.
- [Java SE 17 — `AsynchronousChannelGroup`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/channels/AsynchronousChannelGroup.html): channel groups and executor resources.

**Conclusion:** `AsynchronousSocketChannel` transports a **TCP byte stream** without knowing message lengths. **Loop writes until the buffer is drained, loop reads until the full frame or EOF arrives**, interpret `0`/`-1` accurately, and maintain proper `ByteBuffer` state. `shutdownOutput` ends the sending direction while still allowing responses to be read; `close` or network errors are distinct conditions and must be reported accurately. When an asynchronous operation times out or is closed, never assume buffers and connections remain safe for reuse. Classifying connect/pending/timeout/close errors, closing resources, enforcing bounded backpressure, and ensuring idempotency produce data-correct asynchronous code on modern Java.