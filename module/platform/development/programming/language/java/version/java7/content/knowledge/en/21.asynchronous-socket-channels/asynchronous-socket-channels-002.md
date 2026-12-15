# AsynchronousSocketChannel and Connection Lifecycle in Java NIO.2

**Topic:** Java 7 — Asynchronous Network Channels  
**Lesson:** AsynchronousSocketChannel and Connection Lifecycle  
**Scope:** Java 17+ with `java.nio.channels.AsynchronousSocketChannel`, `AsynchronousServerSocketChannel`, `AsynchronousChannelGroup`, `Future`, `CompletionHandler`, and `ByteBuffer`. Introduced in Java 7, these APIs remain maintained in modern Java. Examples use **loopback and OS-selected ports**, requiring no Internet servers or external libraries.

## 1. Role of AsynchronousSocketChannel

`AsynchronousSocketChannel` is the NIO.2 API for **stream-oriented TCP sockets** whose connect, read, and write operations produce **asynchronous results**. Instead of a `connect` or `read` call always waiting until completion to return, the application can:

- Call `connect(remote)` and obtain a `Future<Void>`; or pass a `CompletionHandler<Void,A>` to be notified later.
- Call `read(ByteBuffer)` / `write(ByteBuffer)` and obtain a `Future<Integer>`; or use a callback to receive the byte count and errors.
- Handle other requests, monitor deadlines, or schedule work while I/O has not yet completed.
- Maintain multiple concurrent connections without forcing every statement on the initiating thread to wait until I/O finishes.

**Key takeaway:** "Asynchronous" here describes **how the application is notified when I/O completes**. It does not promise zero waiting worker threads underneath, does not guarantee higher speed under every workload, and **does not automatically provide framing, retries, TLS, or exactly-once delivery**.

An `AsynchronousSocketChannel` instance corresponds to **a socket endpoint**, not a message. A TCP socket sends and receives **contiguous bytes**; one `write` call by the application **does not strictly correspond** to one `read` call on the peer.

### 1.1. Roles When Using the API

| Component | Role |
| --- | --- |
| `AsynchronousServerSocketChannel` | Bind/listen and **accept** incoming connections asynchronously |
| `AsynchronousSocketChannel` | Client-side `open/connect` or server-side channel returned by `accept`; reads/writes and manages the connection |
| `AsynchronousChannelGroup` | Group of channels sharing completion-dispatch/thread infrastructure, with its own lifecycle and shutdown |
| `Future<T>` | Tracks/awaits the result of a specific operation |
| `CompletionHandler<V,A>` | Callback receiving `completed` or `failed`, along with an application-provided attachment |
| `ByteBuffer` | Application-owned byte region where read/written data is placed/retrieved |

Do not confuse `AsynchronousSocketChannel` with `AsynchronousFileChannel`: a socket is a **network stream** with no "file position" and accepts no offset parameter per read. Asynchronous file channels operate on **byte positions within a file**, whereas socket channels operate on **ordered TCP byte streams**.

## 2. Lifecycle Diagram

A new client channel starts in an **open but not connected** state. After `connect` succeeds, it can read and write; at the end of a session, it can half-close one direction and then `close` completely.

```text
             AsynchronousSocketChannel.open()
                              |
                              v
                  OPEN, NOT CONNECTED
                              |
                      connect(remote)
                              |
                +-------------+------------+
                |                          |
          connect success              connect failure
                |                          |
                v                          v
           CONNECTED                 CLOSED / failed
                |
       +--------+---------+
       |                  |
    read(...)           write(...)
       |                  |
       +--------+---------+
                |
         per application protocol:
         shutdownOutput() or shutdownInput()
                |
              close()
                |
                v
              CLOSED
```

The diagram is a conceptual model, not a Java enum class. `AsynchronousSocketChannel` does not provide built-in `CONNECTING`/`HALF_CLOSED` enum constants. The application must manage its own state if it uses a business state machine.

**Important points:**

1. `open()` creates an **open but unconnected** channel; `getRemoteAddress()` returns `null` before connection.
2. `connect(remote)` initiates the connection; only after **successful completion** should the TCP session be considered established.
3. Per the Javadoc, if a connect attempt **fails**, the channel is closed; to try another address, **open a new channel** rather than retrying on the broken one.
4. A connected channel remains considered connected until `close()`; `shutdownInput/Output` are **half-close** operations and are not equivalent to `close`.
5. When `close` occurs, pending I/O may fail with `AsynchronousCloseException`. Do not check `isOpen` beforehand and assume subsequent operations will always succeed: another thread can close the channel in between.

### 2.1. On the Server, Who Creates the Connected Channel?

`AsynchronousServerSocketChannel` is opened and `bind`-ed to wait for clients. A successful `accept()` returns **a new connected `AsynchronousSocketChannel`**. The listener remains a separate object serving subsequent connections.

```text
Server listener (bind port 0 -> OS assigns port)
      |
      +-- accept Future/handler waiting
                   |
         client.connect(server address)
                   |
                   v
          serverSide SocketChannel   <==== TCP ====>   client SocketChannel
                   |                                      |
                read/write                              read/write
                   |                                      |
                 close                                    close
      |
   listener can still accept new connections
```

**Do not use `AsynchronousServerSocketChannel` to call `read/write` on application data.** The listener is for accepting; the returned channels perform byte exchange.

## 3. Opening and Connecting with Future

Client API:

```java
AsynchronousSocketChannel client =
        AsynchronousSocketChannel.open();

Future<Void> pendingConnect = client.connect(remote);

pendingConnect.get(5, TimeUnit.SECONDS); // returns null on success
```

This is a snippet, where `remote` is an accessible `SocketAddress`. `get(timeout)` may **block the calling thread**; the success value of `Future<Void>` is `null`, not `true`.

Listener side:

```java
AsynchronousServerSocketChannel listener =
        AsynchronousServerSocketChannel.open().bind(address);

Future<AsynchronousSocketChannel> pendingAccept =
        listener.accept();

AsynchronousSocketChannel peer =
        pendingAccept.get(5, TimeUnit.SECONDS);
```

This is also a snippet; closing `listener` and `peer` must be managed. `address` is the bind address, not necessarily an IP reachable by external network clients. Use loopback for safe practice, and an address matching your network topology when deploying.

### 3.1. Runnable Program: One Cycle of connect → exchange → close

Create the file `AsyncConnectFutureDemo.java`:

```java
import java.io.IOException;
import java.net.*;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.nio.channels.*;
import java.util.concurrent.*;
public class AsyncConnectFutureDemo {
    static void writeAll(AsynchronousSocketChannel ch, String data) throws Exception {
        ByteBuffer src = ByteBuffer.wrap(data.getBytes(StandardCharsets.UTF_8));
        while (src.hasRemaining()) {
            int n = ch.write(src).get(5, TimeUnit.SECONDS);
            if (n <= 0) throw new IOException("No write progress");
        }
    }
    static String readExact(AsynchronousSocketChannel ch, int length) throws Exception {
        ByteBuffer dst = ByteBuffer.allocate(length);
        while (dst.hasRemaining()) {
            int n = ch.read(dst).get(5, TimeUnit.SECONDS);
            if (n < 0) throw new IOException("Unexpected EOF");
        }
        dst.flip();
        return StandardCharsets.UTF_8.decode(dst).toString();
    }
    public static void main(String[] args) throws Exception {
        AsynchronousSocketChannel retained;
        try (AsynchronousServerSocketChannel server =
                     AsynchronousServerSocketChannel.open().bind(
                             new InetSocketAddress(InetAddress.getLoopbackAddress(), 0));
             AsynchronousSocketChannel client = AsynchronousSocketChannel.open()) {
            retained = client;
            InetSocketAddress address = (InetSocketAddress) server.getLocalAddress();
            Future<AsynchronousSocketChannel> accepted = server.accept();
            Future<Void> connected = client.connect(address);
            System.out.println("connect-result=" + connected.get(5, TimeUnit.SECONDS));
            try (AsynchronousSocketChannel peer = accepted.get(5, TimeUnit.SECONDS)) {
                System.out.println("connected=" + (client.getRemoteAddress() != null));
                writeAll(client, "PING");
                System.out.println("server-read=" + readExact(peer, 4));
                writeAll(peer, "PONG");
                System.out.println("client-read=" + readExact(client, 4));
            }
        }
        System.out.println("client-open-after-close=" + retained.isOpen());
    }
}
```

Run on JDK 17+:

```bash
javac -encoding UTF-8 -Xlint:all AsyncConnectFutureDemo.java
java AsyncConnectFutureDemo
```

**Verified stdout over TCP loopback:**

```text
connect-result=null
connected=true
server-read=PING
client-read=PONG
client-open-after-close=false
```

**Step-by-step explanation:**

- `new InetSocketAddress(InetAddress.getLoopbackAddress(),0)` asks the OS to pick an available loopback port. Not hardcoding 8080 avoids conflicts.
- `server.accept()` initiates waiting for a connection.
- `client.connect(address)` initiates the connection; `Future<Void>.get` confirms it is connected.
- `accepted.get` returns **a different server-side channel**; this server channel is not the listener.
- `writeAll` keeps writing if a single `write` transfers fewer bytes than remain.
- `readExact` keeps reading until **4 bytes** arrive; because the demo protocol knows the exact length, it does not infer one read equals one write.
- `try-with-resources` closes the channels in turn; `isOpen()` returns false afterward.

**Demo limitations:** The `readExact` helper is suitable for known-size frames. If the source closes early, `read` returns `-1` and the helper throws an error. If the network stalls or blocks, the Future times out. In a real application, handle timeouts/cancellations and clean up channels per policy instead of simply propagating exceptions to `main`.

## 4. Connecting with CompletionHandler

An alternative is registering a handler:

```java
client.connect(remote, attachment,
        new CompletionHandler<Void, MyAttachment>() {
            public void completed(Void ignored, MyAttachment info) {
                // Connected; do not use the Void value as data.
            }
            public void failed(Throwable error, MyAttachment info) {
                // Do not arbitrarily retry on a failed connection channel.
            }
        });
```

This is a snippet; `MyAttachment` is an application-defined type. `completed` receives the `Void` result (typically null) and the initial attachment. `failed` receives an error, unlike an application-level response from the server.

**When to choose a handler?** When a component such as a gateway or event-driven server does not want a thread waiting on `Future.get` per connection. The callback can push an event to a queue, complete a `CompletableFuture`, start a handshake step, or register the next read.

**Important:** A callback is still Java code and may execute on a thread in `AsynchronousChannelGroup`; do not perform long blocking operations inside the callback. The `CompletionHandler` Javadoc requires handlers to complete promptly so threads can dispatch other completions.

### 4.1. Runnable Program: Callback with Attachment

Create the file `AsyncConnectCallbackDemo.java`:

```java
import java.net.*;
import java.nio.ByteBuffer;
import java.nio.channels.*;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.*;
public class AsyncConnectCallbackDemo {
    public static void main(String[] args) throws Exception {
        try (AsynchronousServerSocketChannel listener =
                     AsynchronousServerSocketChannel.open().bind(
                             new InetSocketAddress(InetAddress.getLoopbackAddress(), 0));
             AsynchronousSocketChannel client = AsynchronousSocketChannel.open()) {
            Future<AsynchronousSocketChannel> accepting = listener.accept();
            CompletableFuture<String> connected = new CompletableFuture<>();
            client.connect(listener.getLocalAddress(), "dial-1",
                    new CompletionHandler<Void, String>() {
                        public void completed(Void ignored, String tag) {
                            connected.complete(tag + ":CONNECTED");
                        }
                        public void failed(Throwable failure, String tag) {
                            connected.completeExceptionally(failure);
                        }
                    });
            System.out.println("callback=" + connected.get(5, TimeUnit.SECONDS));
            try (AsynchronousSocketChannel serverSide = accepting.get(5, TimeUnit.SECONDS)) {
                ByteBuffer src = ByteBuffer.wrap(new byte[]{'Q'});
                while (src.hasRemaining()) {
                    if (client.write(src).get(5, TimeUnit.SECONDS) <= 0)
                        throw new IllegalStateException("No write progress");
                }
                ByteBuffer dst = ByteBuffer.allocate(1);
                while (dst.hasRemaining()) {
                    if (serverSide.read(dst).get(5, TimeUnit.SECONDS) < 0)
                        throw new IllegalStateException("EOF");
                }
                dst.flip();
                System.out.println("received=" + StandardCharsets.US_ASCII.decode(dst));
            }
        }
    }
}
```

```bash
javac -encoding UTF-8 -Xlint:all AsyncConnectCallbackDemo.java
java AsyncConnectCallbackDemo
```

**Verified stdout:**

```text
callback=dial-1:CONNECTED
received=Q
```

The `CompletableFuture<String>` here is **created by the application** to bridge the callback to the test logic; `AsynchronousSocketChannel` does not provide a `connect` overload that directly returns a `CompletableFuture`. `CompletionHandler.completed` may be invoked before or after the initiating method returns; code must not depend on that ordering.

**Regarding failed handlers:** `connected.completeExceptionally(failure)` propagates the error to the waiting thread instead of "hiding" the exception in a background thread. In a service, you must also close the failed connection channel and release metadata/session state.

## 5. TCP Is a Byte Stream: You Must Design a Message Protocol

TCP preserves the byte order of a successfully transmitted stream but **does not preserve `write` call boundaries**. For example, if a producer calls:

```text
write("HEL") + write("LO")
```

The receiver may observe a single read returning `HELLO`, two reads returning `HEL` and `LO`, or even smaller reads. The number of bytes a single `read` returns depends on available data, buffers, and the OS. Do not call `decode` on incomplete bytes and conclude the parser has an unexpected bug.

**Common framing patterns:**

1. **Length-prefix:** send the payload byte count first, then send the exact payload; enforce a length limit to prevent unbounded allocation.
2. **Delimiter:** e.g., newline between messages; requires an escaping/encoding policy and a line length limit.
3. **Fixed-length record:** when the protocol defines a fixed size.
4. **Protocol-specific parser:** HTTP/WebSocket/TLS or a stateful custom frame; never assume one read equals one message.

For UTF-8 payloads, **length is measured in encoded bytes**, not `String.length()` (UTF-16 code units). If splitting across multiple chunks, use a stateful `CharsetDecoder` to handle multi-byte characters spanning boundaries.

### 5.1. Runnable Program: Length-Prefixed UTF-8 Over Socket

Create the file `AsyncTcpFramingDemo.java`:

```java
import java.io.IOException;
import java.net.*;
import java.nio.*;
import java.nio.channels.*;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import java.util.concurrent.TimeUnit;
public class AsyncTcpFramingDemo {
    static void send(AsynchronousSocketChannel ch, ByteBuffer src) throws Exception {
        while (src.hasRemaining()) {
            int n = ch.write(src).get(5, TimeUnit.SECONDS);
            if (n <= 0) throw new IOException("No write progress");
        }
    }
    static void receive(AsynchronousSocketChannel ch, ByteBuffer dst) throws Exception {
        while (dst.hasRemaining()) {
            int n = ch.read(dst).get(5, TimeUnit.SECONDS);
            if (n < 0) throw new IOException("Truncated frame");
        }
        dst.flip();
    }
    public static void main(String[] args) throws Exception {
        String text = "Xin chào 🌍";
        byte[] content = text.getBytes(StandardCharsets.UTF_8);
        try (AsynchronousServerSocketChannel server =
                     AsynchronousServerSocketChannel.open().bind(
                             new InetSocketAddress(InetAddress.getLoopbackAddress(), 0));
             AsynchronousSocketChannel client = AsynchronousSocketChannel.open()) {
            var accepting = server.accept();
            client.connect(server.getLocalAddress()).get(5, TimeUnit.SECONDS);
            try (AsynchronousSocketChannel peer = accepting.get(5, TimeUnit.SECONDS)) {
                ByteBuffer frame = ByteBuffer.allocate(4 + content.length);
                frame.putInt(content.length).put(content).flip();
                send(client, frame);
                ByteBuffer header = ByteBuffer.allocate(4);
                receive(peer, header);
                int length = header.getInt();
                if (length < 0 || length > 4096) throw new IOException("Invalid length");
                ByteBuffer payload = ByteBuffer.allocate(length);
                receive(peer, payload);
                byte[] decoded = new byte[length];
                payload.get(decoded);
                System.out.println("length-validated=" + (length == content.length));
                System.out.println("bytes-preserved=" + Arrays.equals(content, decoded));
                System.out.println("text-preserved="
                        + text.equals(new String(decoded, StandardCharsets.UTF_8)));
            }
        }
    }
}
```

```bash
javac -encoding UTF-8 -Xlint:all AsyncTcpFramingDemo.java
java AsyncTcpFramingDemo
```

**Verified stdout:**

```text
length-validated=true
bytes-preserved=true
text-preserved=true
```

This is a **4-byte big-endian length-prefix**, which is the default of `ByteBuffer.putInt/getInt`. Endianness rules must be part of the protocol specification if two applications in different languages communicate.

**Why two while loops?** Because `send` must wait until the entire buffer is consumed; `receive` must accumulate enough bytes for both the **header** and the **payload**. Neither side assumes one `write` equals one `read`.

**Security constraint:** `length` comes from network input; it must be validated before `ByteBuffer.allocate(length)`. Real applications should enforce message quotas, use streaming parsers, and check authentication/authorization; never trust a header claiming 2 GiB and allocate 2 GiB of RAM.

**Encoding note:** The test uses text with Vietnamese diacritics and an emoji to demonstrate that `String.length()` is not the byte length. Output prints booleans to avoid depending on the terminal's Unicode display encoding.

## 6. Full-Duplex and Two Pending Operation Limits

`AsynchronousSocketChannel` supports **one pending read operation and one pending write operation simultaneously** on the same channel. However, at any given time there may be at most:

- **One pending read** → calling a second read before the first finishes throws `ReadPendingException`.
- **One pending write** → calling a second write before the first finishes throws `WritePendingException`.

This is a channel-level constraint, not a "one request per socket" limit. While reading, the program **can initiate a write**. That is TCP's full-duplex capability.

### 6.1. Why Do Pending Limits Matter?

If worker A is awaiting a read for a frame and worker B also calls read on the same channel, there is no clear rule for which worker receives which bytes. NIO.2 forces the application to **coordinate the next read** after completion of the previous read.

Common design:

```text
Per-connection state:
  read side:
    IDLE -> READING -> PARSING -> IDLE -> ...
  write side:
    queue -> one WRITE_PENDING -> on completion -> next queue item

READING and WRITE_PENDING can occur concurrently,
but never two READING or two WRITE_PENDING at the same time.
```

If multiple business threads want to send messages, push them into a **per-connection outbound queue**; only a single writer coordinator initiates the next `write` once the previous write has completed. The queue must be bounded to prevent a slow client from causing the server to retain unbounded data.

### 6.2. Runnable Program: Second Read Rejected

Create the file `AsyncPendingReadDemo.java`:

```java
import java.net.*;
import java.nio.ByteBuffer;
import java.nio.channels.*;
import java.util.concurrent.TimeUnit;
public class AsyncPendingReadDemo {
    public static void main(String[] args) throws Exception {
        try (AsynchronousServerSocketChannel server =
                     AsynchronousServerSocketChannel.open().bind(
                             new InetSocketAddress(InetAddress.getLoopbackAddress(), 0));
             AsynchronousSocketChannel client = AsynchronousSocketChannel.open()) {
            var accepted = server.accept();
            client.connect(server.getLocalAddress()).get(5, TimeUnit.SECONDS);
            try (AsynchronousSocketChannel peer = accepted.get(5, TimeUnit.SECONDS)) {
                ByteBuffer firstBuffer = ByteBuffer.allocate(1);
                var first = client.read(firstBuffer);
                boolean rejected = false;
                try {
                    client.read(ByteBuffer.allocate(1));
                } catch (ReadPendingException ex) {
                    rejected = true;
                }
                System.out.println("second-read-rejected=" + rejected);
                ByteBuffer send = ByteBuffer.wrap(new byte[]{65});
                while (send.hasRemaining())
                    if (peer.write(send).get(5, TimeUnit.SECONDS) <= 0)
                        throw new IllegalStateException("No write progress");
                System.out.println("first-read-count=" + first.get(5, TimeUnit.SECONDS));
                firstBuffer.flip();
                System.out.println("first-byte=" + firstBuffer.get());
            }
        }
    }
}
```

```bash
javac -encoding UTF-8 -Xlint:all AsyncPendingReadDemo.java
java AsyncPendingReadDemo
```

**Verified stdout:**

```text
second-read-rejected=true
first-read-count=1
first-byte=65
```

In the demo, `peer` **has not sent any bytes** when `client` invokes the second read. Thus the first read is still pending and the subsequent operation is rejected. Afterward, `peer` sends ASCII byte `A` (decimal 65), and the first Future completes with 1 byte.

Do not try to "fix" this by creating multiple buffers and issuing concurrent `read` calls: the issue lies in the **channel's pending state**, not the buffer's memory address.

**Note on pending writes:** If you need to prove `WritePendingException` in an integration test, you must actively coordinate a pending write (e.g., by simulating a provider or backpressure condition). A small chunk of data on loopback may finish writing before you call the next write; a test that just "calls 2 writes back-to-back expecting an exception" is **flaky**.

## 7. Unconnected State and Errors Before Connection

A newly `open`-ed channel **cannot** arbitrarily read/write TCP data:

- `getRemoteAddress()` typically returns `null` before being connected.
- `read/write` on an unconnected socket throws `NotYetConnectedException`.
- `connect` called when already connected throws `AlreadyConnectedException`.
- `connect` called while another connect is pending throws `ConnectionPendingException`.
- An unresolved or unsupported address may throw `UnresolvedAddressException`/`UnsupportedAddressTypeException`.
- If the connect operation fails asynchronously, the channel is closed per contract; do not retry on the same object.
- Binding a local address via `bind` is distinct from connecting; a socket can be **bound but not yet connected**.

### 7.1. Runnable Program: open Is Different from connected

Create the file `AsyncUnconnectedDemo.java`:

```java
import java.nio.ByteBuffer;
import java.nio.channels.*;
public class AsyncUnconnectedDemo {
    public static void main(String[] args) throws Exception {
        AsynchronousSocketChannel client = AsynchronousSocketChannel.open();
        try (client) {
            System.out.println("open=" + client.isOpen());
            System.out.println("remote-null=" + (client.getRemoteAddress() == null));
            boolean readRejected = false;
            try { client.read(ByteBuffer.allocate(1)); }
            catch (NotYetConnectedException ex) { readRejected = true; }
            boolean writeRejected = false;
            try { client.write(ByteBuffer.wrap(new byte[]{1})); }
            catch (NotYetConnectedException ex) { writeRejected = true; }
            System.out.println("read-rejected=" + readRejected);
            System.out.println("write-rejected=" + writeRejected);
        }
        System.out.println("open-after-close=" + client.isOpen());
    }
}
```

```bash
javac -encoding UTF-8 -Xlint:all AsyncUnconnectedDemo.java
java AsyncUnconnectedDemo
```

**Verified stdout:**

```text
open=true
remote-null=true
read-rejected=true
write-rejected=true
open-after-close=false
```

The program does not open any external network connection. It proves that **"channel is open" does not mean "TCP connection is established."**

Business-level states like "authenticated", "logged in", or "authorized" are **not** implicit properties of a connected socket. A successful TCP connection only proves connectivity to the endpoint at that address; the application layer still needs its own handshake and authentication.

## 8. ByteBuffer and Actual Byte Count Received

Each read/write has a completed byte count via `Future<Integer>` or `CompletionHandler<Integer,A>`:

- `read` returns the **actual number of bytes transferred**, which may be less than the remaining space in the buffer.
- `read` returns **-1** when the peer has closed its sending side and no bytes remain to receive, i.e., EOF (if the channel/operation is valid).
- `write` returns the number of bytes transferred from the buffer into the channel, which does not mean the peer has **processed the business content**.
- The `ByteBuffer`'s `position/limit` state changes according to the completed byte count.
- While I/O is pending, **do not use/modify the `ByteBuffer`** attached to that operation.
- `ByteBuffer` is not inherently thread-safe; a buffer should belong exclusively to **one outstanding operation** at a time.
- With multi-byte Unicode chunks, manage a decoder across reads.

**Typical example:** If the app needs to receive a 100-byte frame, a read returning 23 bytes is not an error. Keep the partially filled `ByteBuffer`, initiate a new read **after completion**, until 100 bytes arrive or `-1`/error/deadline occurs.

### 8.1. Buffer Lifecycle

```text
READ into buffer:
  allocate -> read pending -> completed(n) -> ... -> flip -> parse
  (if more reads needed before flip: keep position and issue next read)

WRITE from buffer:
  put data -> flip -> write pending -> completed(n)
  -> if remaining: write again -> if empty: clear/recycle
```

**Do not call `flip()` before read completes**, and **do not `clear()` a source buffer before write completes**. Doing so can result in corrupted, duplicated, or lost data.

### 8.2. Multiple Buffers and Vectored Operations

`AsynchronousSocketChannel` also has overloads for reading/writing multiple `ByteBuffer[]` with `offset`, `length`, timeout, and a handler returning `Long`. They are useful for sending header + payload without merging into a single buffer in certain cases.

However, there can still only be **one pending read and one pending write** on the channel; using vectored I/O does not turn each buffer into an independent operation allowing overlapping reads. Treat the `Long result` as the total bytes actually transferred across the buffers per contract and check `remaining`.

## 9. Half-Close: shutdownOutput and shutdownInput

TCP supports closing each transmission direction independently while the channel itself may remain open.

- `client.shutdownOutput()`: closes **the client's write direction**; afterward the client cannot write further. On the peer side, once all preceding bytes have been read, `read` returns **-1 (EOF)**.
- `client.shutdownInput()`: closes **the client's read direction**; subsequent reads return **-1** per contract. Effects on a pending read or already-received unconsumed bytes may be OS-dependent.
- `close()`: closes the channel, releases resources, and causes pending I/O operations to fail per contract.

**Half-close is very useful for request-to-EOF protocols:** the client sends data, calls `shutdownOutput()` to signal the end of the request, yet **keeps the receiving direction open** for the server to reply. Not all application protocols use EOF to mark messages; HTTP/WebSocket typically use different framing/rules.

### 9.1. Runnable Program: Send Request, Half-Close, Then Receive Response

Create the file `AsyncHalfCloseDemo.java`:

```java
import java.io.IOException;
import java.net.*;
import java.nio.ByteBuffer;
import java.nio.channels.*;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.TimeUnit;
public class AsyncHalfCloseDemo {
    static void writeAll(AsynchronousSocketChannel ch, String value) throws Exception {
        ByteBuffer b = ByteBuffer.wrap(value.getBytes(StandardCharsets.UTF_8));
        while (b.hasRemaining()) {
            int n = ch.write(b).get(5, TimeUnit.SECONDS);
            if (n <= 0) throw new IOException("No progress");
        }
    }
    static String readToEof(AsynchronousSocketChannel ch) throws Exception {
        StringBuilder result = new StringBuilder();
        ByteBuffer b = ByteBuffer.allocate(32);
        while (true) {
            b.clear();
            int n = ch.read(b).get(5, TimeUnit.SECONDS);
            if (n == -1) return result.toString();
            if (n > 0) {
                b.flip();
                result.append(StandardCharsets.UTF_8.decode(b));
            }
        }
    }
    public static void main(String[] args) throws Exception {
        try (AsynchronousServerSocketChannel server =
                     AsynchronousServerSocketChannel.open().bind(
                             new InetSocketAddress(InetAddress.getLoopbackAddress(), 0));
             AsynchronousSocketChannel client = AsynchronousSocketChannel.open()) {
            var accepted = server.accept();
            client.connect(server.getLocalAddress()).get(5, TimeUnit.SECONDS);
            try (AsynchronousSocketChannel peer = accepted.get(5, TimeUnit.SECONDS)) {
                writeAll(client, "REQ");
                client.shutdownOutput();
                System.out.println("peer-received=" + readToEof(peer));
                writeAll(peer, "ACK");
                peer.shutdownOutput();
                System.out.println("client-received=" + readToEof(client));
                System.out.println("client-still-open=" + client.isOpen());
            }
        }
    }
}
```

```bash
javac -encoding UTF-8 -Xlint:all AsyncHalfCloseDemo.java
java AsyncHalfCloseDemo
```

**Verified stdout:**

```text
peer-received=REQ
client-received=ACK
client-still-open=true
```

**Explanation:**

1. The client sends all 3 request bytes and **waits for the write to complete** before half-closing its output direction.
2. The server reads until **-1** to know the request has ended per the demo protocol.
3. The server sends 3 response bytes and half-closes the server's output direction.
4. The client can still **read** the response after its own `shutdownOutput()`.
5. `client.isOpen()` remains true before TWR calls `close()`.

**Demo limitation:** `readToEof` decodes each chunk separately because the demo payload only contains ASCII. If sending multi-byte UTF-8 text, use a `CharsetDecoder` across chunks or accumulate bytes to decode once the full payload is received. Production protocols should enforce maximum byte limits and deadlines when awaiting EOF.

**Caution:** Do not call `shutdownOutput()` while indeterminate outstanding writes remain; the effect on pending writes is system-dependent. Finish the required sends before shutting down.

## 10. close() While I/O Is Pending

A socket may be closed due to:

- The application finishing a request or a user cancelling an operation.
- A policy timeout/deadline.
- Service/connection group shutdown.
- A critical connect/read/write error.
- Another thread calling `close()` while a callback is waiting.

According to `AsynchronousChannel`, when `close()` is called while I/O is outstanding, that operation may terminate with `AsynchronousCloseException`. Do not assume `Future.get()` will always return a successful byte count after the channel is closed.

### 10.1. Runnable Program: Pending Read Interrupted by close

Create the file `AsyncClosePendingDemo.java`:

```java
import java.net.*;
import java.nio.ByteBuffer;
import java.nio.channels.*;
import java.util.concurrent.*;
public class AsyncClosePendingDemo {
    public static void main(String[] args) throws Exception {
        try (AsynchronousServerSocketChannel server =
                     AsynchronousServerSocketChannel.open().bind(
                             new InetSocketAddress(InetAddress.getLoopbackAddress(), 0))) {
            AsynchronousSocketChannel client = AsynchronousSocketChannel.open();
            try {
                var accepting = server.accept();
                client.connect(server.getLocalAddress()).get(5, TimeUnit.SECONDS);
                try (AsynchronousSocketChannel peer = accepting.get(5, TimeUnit.SECONDS)) {
                    System.out.println("peer-accepted=" + (peer.getRemoteAddress() != null));
                    var pending = client.read(ByteBuffer.allocate(8));
                    client.close();
                    boolean interrupted = false;
                    try {
                        pending.get(5, TimeUnit.SECONDS);
                    } catch (ExecutionException ex) {
                        interrupted = ex.getCause() instanceof AsynchronousCloseException;
                    }
                    System.out.println("pending-asynchronous-close=" + interrupted);
                    System.out.println("client-open=" + client.isOpen());
                }
            } finally {
                client.close();
            }
        }
    }
}
```

```bash
javac -encoding UTF-8 -Xlint:all AsyncClosePendingDemo.java
java AsyncClosePendingDemo
```

**Verified stdout:**

```text
peer-accepted=true
pending-asynchronous-close=true
client-open=false
```

The client begins reading while the peer sends no bytes. When `client.close()` is called, the Future fails; `ExecutionException.getCause()` is `AsynchronousCloseException` in the test environment. `client.close()` in `finally` is an idempotent close that cleans up resources even on error.

**Do not use the snippet above as an arbitrary cancellation pattern for every request:** calling `close()` tears down both directions of the connection, preventing other operations on the same session from completing as expected. Services need an ownership policy and active-state tracking.

## 11. Managing the Accept Loop: Only One Pending Accept Per Listener

`AsynchronousServerSocketChannel` supports one pending `accept` at a time. Starting a second accept before the first completes throws `AcceptPendingException`.

A long-running server typically does:

1. Bind the listener and initiate an `accept`.
2. When accept completes, **register the next accept** to keep receiving connections.
3. Hand off the accepted channel to a dedicated connection handler/state machine.
4. Limit the number of active connections and buffer usage.
5. On shutdown, prevent new accepts, close the listener, and close connections per policy.

With callbacks, you can re-arm `accept` in `completed`, but avoid doing heavy business work directly on the callback thread. Handle `failed`; if the listener is already closed, do not loop infinitely retrying accept.

### 11.1. Runnable Program: AcceptPendingException

Create the file `AsyncAcceptPendingDemo.java`:

```java
import java.net.*;
import java.nio.channels.*;
import java.util.concurrent.TimeUnit;
public class AsyncAcceptPendingDemo {
    public static void main(String[] args) throws Exception {
        try (AsynchronousServerSocketChannel server =
                     AsynchronousServerSocketChannel.open().bind(
                             new InetSocketAddress(InetAddress.getLoopbackAddress(), 0));
             AsynchronousSocketChannel client = AsynchronousSocketChannel.open()) {
            var first = server.accept();
            boolean rejected = false;
            try { server.accept(); }
            catch (AcceptPendingException ex) { rejected = true; }
            System.out.println("second-accept-rejected=" + rejected);
            client.connect(server.getLocalAddress()).get(5, TimeUnit.SECONDS);
            try (AsynchronousSocketChannel peer = first.get(5, TimeUnit.SECONDS)) {
                System.out.println("first-accepted=" + (peer.getRemoteAddress() != null));
            }
        }
    }
}
```

```bash
javac -encoding UTF-8 -Xlint:all AsyncAcceptPendingDemo.java
java AsyncAcceptPendingDemo
```

**Verified stdout:**

```text
second-accept-rejected=true
first-accepted=true
```

Because the client only connects **after** trying two `accept` calls, the first accept is guaranteed to be waiting. The second attempt is rejected per the API; afterward, the first request completes with a real connection. This is a deterministic demo, independent of random network timing.

**Distinction:** `AcceptPendingException` pertains to the **listener**, whereas `ReadPendingException`/`WritePendingException` pertain to a **connected socket channel**.

## 12. AsynchronousChannelGroup: Managing Threads and Shutdown

`AsynchronousSocketChannel.open()` uses the **default asynchronous channel group**. If you need explicit lifecycle/thread boundaries for a subsystem, you can create a dedicated `AsynchronousChannelGroup`:

```java
AsynchronousChannelGroup group =
        AsynchronousChannelGroup.withFixedThreadPool(
            4, threadFactory);

AsynchronousServerSocketChannel server =
        AsynchronousServerSocketChannel.open(group);

AsynchronousSocketChannel client =
        AsynchronousSocketChannel.open(group);
```

This is a snippet; you must manage the group, channels, and `ThreadFactory`. For an application-created group, **close the channels** and then call `group.shutdown()` or `shutdownNow()` as needed. Do not "shutdown" the group right after each connect while channels are still in use.

**Group lifecycle events:**

- `shutdown()`: stops accepting new channels belonging to the group; the group only terminates once channels are closed and running completion handlers finish.
- `shutdownNow()`: in addition to shutting down, requests closing all open channels in the group; running callbacks must still be accounted for.
- `awaitTermination(timeout,unit)`: waits for the group to terminate within a deadline.
- `isShutdown()` differs from `isTerminated()`: ordering shutdown does not mean all resources have already been reclaimed.
- Opening a channel on a shut-down group throws `ShutdownChannelGroupException`.

**Do not equate the group thread pool with an arbitrary executor for business logic.** Completion handlers should be small, while CPU-heavy parsing/DB calls should be offloaded to a worker pool with backpressure. A group may be managed by the provider differently from a DIY thread pool, so make assumptions based only on the public API.

### 12.1. Runnable Program: Custom Group, Close Then Shutdown

Create the file `AsyncChannelGroupDemo.java`:

```java
import java.net.*;
import java.nio.ByteBuffer;
import java.nio.channels.*;
import java.util.concurrent.*;
public class AsyncChannelGroupDemo {
    public static void main(String[] args) throws Exception {
        ThreadFactory factory = task -> {
            Thread thread = new Thread(task, "net-group-demo");
            thread.setDaemon(true);
            return thread;
        };
        AsynchronousChannelGroup group =
                AsynchronousChannelGroup.withFixedThreadPool(2, factory);
        try {
            try (AsynchronousServerSocketChannel server =
                         AsynchronousServerSocketChannel.open(group).bind(
                                 new InetSocketAddress(InetAddress.getLoopbackAddress(), 0));
                 AsynchronousSocketChannel client = AsynchronousSocketChannel.open(group)) {
                var accepted = server.accept();
                client.connect(server.getLocalAddress()).get(5, TimeUnit.SECONDS);
                try (AsynchronousSocketChannel peer = accepted.get(5, TimeUnit.SECONDS)) {
                    ByteBuffer byteToSend = ByteBuffer.wrap(new byte[]{77});
                    while (byteToSend.hasRemaining()) {
                        if (client.write(byteToSend).get(5, TimeUnit.SECONDS) <= 0)
                            throw new IllegalStateException("No progress");
                    }
                    ByteBuffer incoming = ByteBuffer.allocate(1);
                    while (incoming.hasRemaining()) {
                        if (peer.read(incoming).get(5, TimeUnit.SECONDS) < 0)
                            throw new IllegalStateException("EOF");
                    }
                    incoming.flip();
                    System.out.println("received-byte=" + incoming.get());
                }
            }
            group.shutdown();
            System.out.println("group-shutdown=" + group.isShutdown());
            System.out.println("group-terminated=" + group.awaitTermination(5, TimeUnit.SECONDS));
            boolean refused = false;
            try {
                AsynchronousSocketChannel.open(group).close();
            } catch (ShutdownChannelGroupException ex) {
                refused = true;
            }
            System.out.println("new-channel-rejected=" + refused);
        } finally {
            group.shutdownNow();
        }
    }
}
```

```bash
javac -encoding UTF-8 -Xlint:all AsyncChannelGroupDemo.java
java AsyncChannelGroupDemo
```

**Verified stdout:**

```text
received-byte=77
group-shutdown=true
group-terminated=true
new-channel-rejected=true
```

The transmitted data is decimal byte **77**. Once all channels in the group are closed, `shutdown` and `awaitTermination` succeed. Opening a new channel after shutdown is rejected.

**Why `finally {group.shutdownNow();}`?** Ensures group cleanup is requested if an earlier operation throws an exception. In a real service, use a shutdown coordinator to wait for active requests, release buffers, and complete auditing/metrics per policy.

## 13. Configuring Socket Options and Binding Addresses

`AsynchronousSocketChannel` provides `supportedOptions()`, `setOption(...)`, and `getOption(...)`. Standard supported options include:

| Option | Purpose |
| --- | --- |
| `StandardSocketOptions.TCP_NODELAY` | Enables/disables Nagle's algorithm; does not turn TCP into a message transport |
| `SO_KEEPALIVE` | Requests OS TCP keepalive; parameters/timing depend on the OS |
| `SO_SNDBUF` | Requests send buffer size |
| `SO_RCVBUF` | Requests receive buffer size |
| `SO_REUSEADDR` | Controls address reuse depending on OS/provider |

**Do not treat `TCP_NODELAY=true` as a guaranteed latency reduction for every workload.** It can increase the number of small packets and overhead. `SO_KEEPALIVE` **does not replace application-level heartbeats/deadlines**: default OS keepalive intervals can be long and do not reflect business session liveness.

**Addresses:**

- `InetAddress.getLoopbackAddress()`: selects the loopback address for self-contained demos/tests.
- Port **0** on bind: asks the OS to assign an available port at bind time.
- `getLocalAddress()`: the local address to which the socket is bound.
- `getRemoteAddress()`: the peer address once connected; typically null beforehand.
- Binding a client socket does not automatically make it connected.

### 13.1. Runnable Program: Socket Options Before Connecting

Create the file `AsyncSocketOptionsDemo.java`:

```java
import java.net.*;
import java.nio.channels.AsynchronousSocketChannel;
public class AsyncSocketOptionsDemo {
    public static void main(String[] args) throws Exception {
        try (AsynchronousSocketChannel client = AsynchronousSocketChannel.open()) {
            System.out.println("supports-tcp-nodelay="
                    + client.supportedOptions().contains(StandardSocketOptions.TCP_NODELAY));
            client.setOption(StandardSocketOptions.TCP_NODELAY, true);
            System.out.println("tcp-nodelay=" + client.getOption(StandardSocketOptions.TCP_NODELAY));
            System.out.println("remote-null=" + (client.getRemoteAddress() == null));
            client.bind(new InetSocketAddress(InetAddress.getLoopbackAddress(), 0));
            System.out.println("bound-local=" + (client.getLocalAddress() != null));
        }
    }
}
```

```bash
javac -encoding UTF-8 -Xlint:all AsyncSocketOptionsDemo.java
java AsyncSocketOptionsDemo
```

**Verified stdout:**

```text
supports-tcp-nodelay=true
tcp-nodelay=true
remote-null=true
bound-local=true
```

The program binds a local socket without connecting externally. It demonstrates that **binding a local address** is different from **connecting to a remote address**, while also checking `TCP_NODELAY` per the API.

On other providers/socket implementations, additional options may exist; do not hardcode advanced lists without checking `supportedOptions()`. If `setOption` is rejected due to OS/provider/permissions, handle the exception and do not report that the configuration was applied.

## 14. Timeouts: Distinguishing Two Types

There are two mechanisms beginners often confuse:

**(A) Timeout waiting for a Future result:**

```java
Future<Void> pending = client.connect(remote);
pending.get(5, TimeUnit.SECONDS);
```

When `get(timeout)` expires, it throws `TimeoutException` to the waiting thread; **it does not guarantee the underlying connect is cancelled**. The caller must decide whether to continue tracking the Future, cancel/close, or tear down the session.

**(B) Timeout of the read/write operation via the timed overload:**

```java
client.read(buffer, 5, TimeUnit.SECONDS,
        attachment, handler);
```

This is a snippet; `buffer`, `attachment`, and `handler` are already declared. If the read times out per the API, the handler may receive `InterruptedByTimeoutException`. The Javadoc specifically notes that **the channel/connection may be left in an inconsistent state**, and when it is unknown whether bytes were read/written, the implementation may disallow subsequent operations in a provider-dependent manner.

**Consequence:** Do not immediately retry on the same buffer/channel after a timeout as if no bytes were transferred. For a protocol requiring integrity, it is usually best to **close the session, establish a new connection, and use request IDs/idempotency** to avoid duplicate effects.

### 14.1. When No Data Arrives

A waiting `read` does not treat "no data seen yet" as EOF. Only when the peer half-closes/closes its sending direction (and received data is consumed) can `read` return `-1`. While no bytes arrive, the Future may remain pending.

**Do not wait indefinitely on the server:** you need application idle timeouts, handshake timeouts, frame deadlines, write deadlines, and shutdown policies. These can be managed by an application-layer scheduler, not necessarily just by a hardcoded timeout on every read.

### 14.2. Cancellation Differs from Close

`Future.cancel(...)` changes Future state and requests cancellation per contract; it does not guarantee anything about bytes already in flight on the network. Per the `AsynchronousChannel` API, cancelling an operation can affect the channel, and callers should not prematurely reuse buffers before completion/cancellation is properly resolved.

`close()` closes the channel, affecting all outstanding operations on that connection. Do not use it to cancel a single business job when other jobs still need that same channel, unless the transaction/protocol is designed that way.

## 15. Testing Errors with Futures and Callbacks

| Situation | Symptom / API | Handling Approach |
| --- | --- | --- |
| `open` succeeds, not yet connected | `getRemoteAddress() == null` | Wait for successful connect before I/O |
| Calling read/write before connect | `NotYetConnectedException` | Fix state machine |
| Calling connect when already connected | `AlreadyConnectedException` | Do not reconnect the same channel |
| Another connect is pending | `ConnectionPendingException` | One connect attempt per connection |
| Cannot reach endpoint | `ExecutionException` or `handler.failed` | Close/do not reuse channel; retry with new instance if policy allows |
| Two pending reads | `ReadPendingException` | One read coordinator per channel |
| Two pending writes | `WritePendingException` | Per-connection write queue |
| Two pending accepts | `AcceptPendingException` | Only one outstanding accept per listener |
| Peer closes output, buffer has space | `read` returns `-1` at EOF | Finish frame/stream per protocol |
| Client calls `shutdownOutput` then writes | `ClosedChannelException` per API | Do not send after half-close |
| Close while I/O is waiting | `AsynchronousCloseException` may be reported | Teardown/complete pending promises |
| Channel group already shut down | `ShutdownChannelGroupException` | Do not open new channels in that group |
| Future wait expires | `TimeoutException` from `Future.get` | Do not assume underlying I/O was cancelled |
| Read/write operation times out | `InterruptedByTimeoutException` via handler | Treat channel/buffer state as indeterminate; usually teardown |
| Peer refuses connection | `ConnectException`/`IOException` in cause | Retry with backoff per policy; avoid tight loops |
| OS forbids bind/listen | `BindException`/`IOException` | Check permissions, port, and configuration |
| Peer closes/resets connection | `IOException`/`ClosedChannelException` | Record and release session |

**How to read Future errors:**

```java
try {
    int n = pendingRead.get(5, TimeUnit.SECONDS);
    // Process n >= 0 or n == -1 per protocol.
} catch (ExecutionException ex) {
    Throwable rootCause = ex.getCause();
    // Classify real I/O cause; do not just log "ExecutionException".
}
```

This is a snippet and requires imports and an appropriate `pendingRead` variable. `get()` can throw `InterruptedException`, `TimeoutException`, or `CancellationException` in addition to `ExecutionException`; each needs its own policy.

**Callback:** `failed(Throwable,attachment)` is an error path on equal footing with `completed`. A callback that only logs the exception without terminating request state will cause leaks: clients wait forever, buffers aren't released, and requests never reach a terminal state.

## 16. Close, Half-Close, Cancellation, and Complete Lifecycle

A service connection state machine might look like:

```text
NEW
  |
CONNECTING ---------> FAILED/CLOSED
  |
CONNECTED
  |
AUTHENTICATING ------> FAILED/CLOSED
  |
ACTIVE (one read pending + one write pending max)
  |
DRAINING (stop accepting new jobs; flush output queue)
  |
HALF_CLOSED_OUTPUT (if protocol uses EOF)
  |
WAITING_RESPONSE_OR_EOF
  |
CLOSING
  |
CLOSED
```

These are **application states**, not a built-in JDK enum. `AUTHENTICATING` does not appear automatically from TCP connect; it is the responsibility of the application protocol/TLS.

**Suggested release order:**

1. Block creation of new jobs/requests for the connection.
2. Mark shutdown state so late callbacks do not initiate new reads/writes.
3. Allow outstanding writes to complete if performing graceful shutdown and deadline permits.
4. If the protocol uses half-close, call `shutdownOutput` **after** the write queue is empty.
5. Wait for peer response/EOF within deadline, or close immediately on forceful shutdown.
6. Call `close()` on each `AsynchronousSocketChannel`, ensuring server-side accepted channels, client channels, and the listener are closed.
7. Complete/reject pending Futures/business promises and log errors selectively.
8. Finally, shut down any custom group owned by the component; wait for termination.
9. Release buffers, per-connection state, and metrics once no callbacks still need them.

**Do not close the listener and assume all accepted connections also close.** The listener and accepted channels are separate objects; the service must manage an active sessions collection or another ownership mechanism.

## 17. Problems Not Automatically Solved by Async TCP

### 17.1. No Automatic Framing or Backpressure

`AsynchronousSocketChannel` does not know how long a JSON or protobuf message is. A stateful parser is required. When a peer sends faster than the consumer processes, buffers/queues accumulate: you must enforce per-connection and global limits, apply backpressure, or close slow connections.

**Do not allocate a new `ByteBuffer` per byte unboundedly.** With thousands of concurrent connections, buffer and request metadata memory can exceed the wire data itself.

### 17.2. No Automatic TLS

Raw `AsynchronousSocketChannel` is a TCP transport and **does not encrypt data automatically**. If building a service handling passwords, tokens, personal info, or sensitive data, use TLS through a tested stack. Java provides `SSLEngine` for integrating non-blocking TLS, though combining it with async channels requires properly managing handshakes, wrap/unwrap, buffer sizing, timeouts, and hostname verification.

Do not confuse "asynchronous" with "secure"; binding only loopback in practice exercises does not mean a production protocol is safe when exposed to a public network.

### 17.3. No Business-Level Acknowledgement

When `write` completes, bytes have been transferred out of the `ByteBuffer` by the I/O operation. That does not prove the peer parsed, persisted to a database, or committed a transaction. To know a request succeeded, define a **response frame/acknowledgement**, request ID, and retry/idempotency policy.

### 17.4. No Exactly-Once Delivery or Auto-Reconnect

TCP guarantees ordered byte-stream delivery while a connection is active, yet if the connection drops between request and response, the client may **not know** whether the server executed the business action. Retrying a funds transfer or order creation can create duplicates without an idempotency key/transaction.

A failed `connect` closes the channel; reconnecting must create a **new channel** and follow backoff, jitter, max attempts, and circuit-breaker policies depending on the system. Never retry infinitely without bounds.

### 17.5. No Guarantee of Native Non-Blocking Across Every Provider

The completion-based API lets you **initiate** I/O and receive results later. How the OS/JDK implements this may use kernel facilities, thread pools, or a combination. Do not guess throughput from the API name. If your problem is a standard HTTP service, a proven networking/TLS framework may be more suitable than writing a raw NIO.2 server from scratch.

## 18. Security and Operations

A listening TCP server is a real attack surface. For production:

- **Bind only necessary addresses**; do not open wildcard/public listeners when only loopback/internal is needed.
- Authenticate peers and enforce domain authorization; a successful TCP connect does not prove the peer is trustworthy.
- Apply TLS and verify certificates/hostnames where required.
- Enforce limits on connection count, frame size, pending requests, queue bytes, idle timeout, and total memory.
- Do not echo back unbounded input (reflection/amplification).
- Validate length headers/encodings/schemas before allocating or parsing.
- Prevent SQL/command injection in downstream data received from the socket.
- Do not log tokens, raw sensitive payloads, or detailed IPs outside policy.
- Restrict process permissions, container/network policies, and filesystem access.
- Test for denial-of-service from connections that connect without sending data, partial headers, and slow receivers.
- Set up monitoring for active connections, connect failures, pending reads/writes, timeouts, callback errors, P99 latency, and group shutdown.
- During graceful shutdown, settle/reclaim business promises; do not let post-shutdown callbacks write into cleaned-up objects.

**Specifically regarding read timeouts:** The Javadoc warns that channel/buffer state may be indeterminate when a timeout occurs. Never use an unclear buffer's contents to parse authenticated data.

## 19. Testing: What Must Be Deterministic vs. OS-Dependent?

The demos in this lesson use **loopback** and server port 0 so they do not depend on DNS or the public Internet. However, an OS/container/firewall may disallow opening sockets even on loopback. When encountering `BindException` or `IOException`, distinguish environment blockers from Java bugs.

**Tests should assert:**

1. Connect's `Future<Void>` completes successfully before the channel is used.
2. `accepted.get` returns a connected server-side channel.
3. Server and client can read/write a payload using defined framing.
4. Partial reads/writes are handled using actual byte counts.
5. `ReadPendingException` occurs when the first read is genuinely waiting.
6. `AcceptPendingException` occurs when the first accept is genuinely waiting.
7. `shutdownOutput` signals EOF to the peer while the local channel can still receive a response.
8. `close` terminates pending reads with an appropriate failure.
9. Group shutdown prevents opening new channels and cleans up after all channels close.
10. `ByteBuffer` and callback state are only used after valid completion.

**Tests should NOT force assumptions that:**

- One `write` creates exactly one `read`.
- Reading 4 bytes always returns all 4 bytes at once.
- Callbacks always run on a thread with a fixed name.
- Connection A always finishes before B.
- Every assigned local port has the exact same number.
- Network latency falls within a few ms on every CI runner.
- A `Future.get(timeout)` timeout definitely cancels the I/O.
- A read returning 0 bytes means the peer closed.
- `TCP_NODELAY` makes every message arrive faster.
- Closing the listener automatically closes accepted sockets.
- A socket with `isOpen` true means the remote peer is actually alive.

### 19.1. Code and QA Commands

All **10 classes in this lesson** can be saved to files matching each class name and compiled with JDK 17+:

```bash
javac -encoding UTF-8 -Xlint:all AsyncConnectFutureDemo.java
javac -encoding UTF-8 -Xlint:all AsyncConnectCallbackDemo.java
javac -encoding UTF-8 -Xlint:all AsyncTcpFramingDemo.java
javac -encoding UTF-8 -Xlint:all AsyncHalfCloseDemo.java
javac -encoding UTF-8 -Xlint:all AsyncPendingReadDemo.java
javac -encoding UTF-8 -Xlint:all AsyncUnconnectedDemo.java
javac -encoding UTF-8 -Xlint:all AsyncChannelGroupDemo.java
javac -encoding UTF-8 -Xlint:all AsyncSocketOptionsDemo.java
javac -encoding UTF-8 -Xlint:all AsyncClosePendingDemo.java
javac -encoding UTF-8 -Xlint:all AsyncAcceptPendingDemo.java
```

Then run `java AsyncConnectFutureDemo` or the corresponding class. Examples with specific output were tested over loopback networking on JDK; no third-party modules/dependencies are required.

**When integrating into CI:** set generous deadlines depending on load, prefer testing protocol semantics over event timing, and clean up channels and groups even on exceptions. Tests reflect the permissions and network stack of the current environment, not identical behavior across every proxy, load balancer, or production network.

## 20. Typical Mistakes

| Mistake | Why It Is Wrong | Correct Approach |
| --- | --- | --- |
| `open()` then immediately read/write | Channel is still unconnected | Wait for connect successful completion |
| Calling `client.connect` again when connected | `AlreadyConnectedException` | Use open connection or create a new channel when needed |
| Retrying failed connect on the same channel | Connect failure closes the channel | Create a new channel per backoff policy |
| Closing channel while connect Future is pending expecting success | Close interrupts I/O | Lifecycle ownership and cancellation handling |
| Forgetting to close server-side accepted channel | Socket/file descriptor leak | Every accepted channel has an owner and finally/TWR |
| Using listener to read application bytes | Listener only accepts | Read/write on the channel returned by accept |
| Calling two accepts simultaneously | `AcceptPendingException` | Wait/re-arm one accept per listener |
| Having two pending reads | `ReadPendingException` | One read coordinator per connection |
| Having two pending writes | `WritePendingException` | Write queue, serialize pending writes |
| Treating each TCP read as a message | TCP does not preserve message boundaries | Length/delimiter/protocol framing |
| Using `String.length()` as payload byte length | UTF-8 uses multiple bytes per char | Encode first, count bytes |
| Allocating based on peer-supplied length without limits | Memory exhaustion | Enforce quotas/max frame size |
| Calling `read` once then parsing frame | Short reads are valid | Loop until full frame or EOF |
| Calling `write` once assuming all sent | Short writes can occur | Loop on `ByteBuffer.hasRemaining` |
| Reusing `ByteBuffer` while read/write pending | Races/data corruption | Reuse only after completion |
| Treating `read` returning `0` as EOF | EOF is `-1` | Distinguish 0 and -1 |
| Calling `shutdownOutput` before writes finish | Pending write behavior is OS-dependent | Wait for writes then half-close |
| Calling `close` only to signal end of request expecting response | Closes both directions | Use `shutdownOutput` if protocol requires half-close |
| Treating `isOpen` true as remote peer alive | Local state does not verify remote | Heartbeat/protocol/deadline |
| Using `get(timeout)` as actual socket I/O deadline | Only limits Future wait time | Define cancel/close/session deadline |
| Retrying after timed read on same buffer/channel | State may be indeterminate after timeout | Teardown and re-establish connection per policy |
| Blocking long inside callbacks | Can starve completion threads | Offload business work |
| Shutting down group before closing channels | Group not terminated, new requests fail | Orderly drain/close/shutdown/await |
| Assuming `TCP_NODELAY` is always better | Depends on workload/latency | Benchmark |
| Treating OS keepalive as application heartbeat | Does not fully reflect business health | App-level ping/idle policy |
| Sending sensitive data over raw TCP thinking async is secure | No automatic TLS | Use a tested TLS stack |
| Retrying business requests without an ID | Can cause duplicate actions | Idempotency keys and transactions |
| Hardcoding used ports in unit tests | Conflicts on CI | Bind port 0 and use `getLocalAddress` |

## 21. Code Review Checklist for Asynchronous Connections

1. Why choose `AsynchronousSocketChannel` over `SocketChannel`/an existing network framework?
2. Do client `open` and server `accept` have separate owners and `close` responsibilities?
3. Does code wait for successful connect before reading/writing?
4. Are `getRemoteAddress()==null` and `NotYetConnectedException` handled?
5. Are connect failures handled with a new channel instead of reusing the old object?
6. Is `Future` or `CompletionHandler` used clearly for each operation?
7. Are both `completed` and `failed` callbacks handled when using handlers?
8. Are two pending reads and two pending writes prevented on each connection?
9. Does the listener have only one pending accept, re-armed only when appropriate?
10. Are framing and max frame size/bytes enforced?
11. Are partial reads/writes and EOF `-1` handled properly?
12. Is `ByteBuffer` ownership managed for each pending operation?
13. Are UTF-8 byte lengths distinguished from `String.length()`?
14. Is there a per-connection write queue when multiple threads need to send?
15. Are backpressure and limits on active connections/queues/buffers in place?
16. Are half-close and full close distinguished according to the protocol?
17. Does code wait for pending writes before `shutdownOutput`?
18. Is there a state machine handling requests on close/timeout/cancel?
19. Are bounded retries and idempotency in place for actions that might already have been processed by the peer?
20. Are appropriate timeouts set for connect/read/write/handshake/idle?
21. Is `Future.get(timeout)` distinguished from the timed I/O callback overload?
22. Does code avoid reusing channel/buffer when an operation timeout leaves indeterminate state?
23. Are `ExecutionException.getCause()` and `handler.failed` properly classified?
24. Are accepted channels closed individually rather than only the listener?
25. If using a custom `AsynchronousChannelGroup`, is it shut down in the right order?
26. Are CPU-heavy/DB blocking tasks kept out of completion handlers?
27. Are socket options selected based on profile and `supportedOptions()`?
28. Are TLS/authentication/authorization and size quotas implemented?
29. Are slow clients, malformed frames, and resource exhaustion mitigated?
30. Are metrics and tests verifying logic without depending on timing?
31. Are loopback/port 0 used for tests without opening unintended public ports?
32. Are OS/network policy errors handled instead of blindly blamed on Java bugs?

## 22. Exercises

**Exercise 1 — Basic Lifecycle.** Run `AsyncConnectFutureDemo`. List every step: creating the listener, starting accept, initiating connect, obtaining the Future, exchanging two messages, and closing all three channels.

**Exercise 2 — Callback.** Run `AsyncConnectCallbackDemo`. Replace the `String` attachment with a record containing `requestId` and `startNanos`; pass failures to a `CompletableFuture` and log the correlation ID.

**Exercise 3 — Framing.** Run `AsyncTcpFramingDemo` with content longer than 4 KiB by raising the maximum allowed frame size in the test environment. Explain why a single `read` does not represent a whole message.

**Exercise 4 — UTF-8.** Use a payload containing Vietnamese characters and emojis, distinguishing UTF-16 `String.length()` from `text.getBytes(UTF_8).length`. Design decoding across multiple chunks without corrupting characters.

**Exercise 5 — Full-Duplex.** Starting from `AsyncConnectFutureDemo`, initiate opposite-direction read and write during the same window while still ensuring each channel has at most one pending read and one pending write.

**Exercise 6 — Pending Read.** Run `AsyncPendingReadDemo`. Try adding an outbound write while the client read is pending; why doesn't the write trigger the same `ReadPendingException`?

**Exercise 7 — Accept Loop.** Run `AsyncAcceptPendingDemo`. Convert it to a callback that re-arms accept inside the completion handler; cap the maximum number of active connections.

**Exercise 8 — Open vs. Connected.** Run `AsyncUnconnectedDemo`. Add a `getLocalAddress` check after `bind` and explain why local binding still does not establish a remote connection.

**Exercise 9 — Half-Close.** Run `AsyncHalfCloseDemo`. Replace the request-to-EOF protocol with length-prefixed request/response, then compare when half-close is needed.

**Exercise 10 — Close Pending.** Run `AsyncClosePendingDemo`. Explain why `ExecutionException.getCause()` matters and why you must not read the `ByteBuffer` before the operation reaches a terminal state.

**Exercise 11 — Group Lifecycle.** Run `AsyncChannelGroupDemo`. Try having two concurrent accepted channels, shut down the listener, wait for active sessions to finish, and only then shut down the group; log the state transitions.

**Exercise 12 — Socket Options.** Run `AsyncSocketOptionsDemo`. Check `SO_KEEPALIVE` and `TCP_NODELAY` with `supportedOptions/getOption`, then explain why an application heartbeat is still necessary.

**Exercise 13 — Timeout Policy.** Simulate `Future.get(timeout)` expiration using a test double; distinguish it from `InterruptedByTimeoutException` from a timed operation. Design teardown without prematurely reusing buffers.

**Exercise 14 — Slow Receiver.** Design a per-connection write queue capped at 128 KiB, handling duplicate requests, backpressure, and closing the connection when the quota is exceeded.

**Exercise 15 — Security.** Design a public TCP session with TLS, authentication, max frame size, idle timeout, rate limiting, and monitoring. Explain why raw `AsynchronousSocketChannel` does not provide these layers automatically.

**Exercise 16 — Choosing an Abstraction.** Compare raw NIO.2 async sockets with `SocketChannel`/an event-loop networking framework for building an HTTP service. Analyze complexity, testability, TLS, resource ownership, and actual throughput rather than relying solely on the "async" label.

## 23. Conclusion

- **`AsynchronousSocketChannel` provides TCP connections with completion-based connect/read/write**, receiving results via `Future` or `CompletionHandler`; Java 17+ continues to support this API.
- **Open ≠ connected.** `open()` creates an unconnected channel; reading/writing is valid only after connect completes successfully. Connect failure closes the channel.
- **`AsynchronousServerSocketChannel` accept** creates a separate server-side socket channel. A listener has at most one pending accept; each connected channel has at most one pending read and one pending write, while allowing both directions to operate simultaneously.
- **TCP is a byte stream.** You must handle short reads/writes, EOF `-1`, length-prefix/delimiter framing, and `ByteBuffer` ownership; never assume one write = one read.
- **Half-close differs from close.** `shutdownOutput` lets the peer observe EOF while the local side can still read responses, whereas `close` tears down the connection and can cause pending I/O to fail.
- **`AsynchronousChannelGroup` has its own lifecycle**; manage ownership, callbacks, shutdown, and waiting properly.
- **Future timeout differs from I/O operation timeout.** A timeout can leave the channel/buffer in a state unsafe to continue using; never retry blindly.
- **The API does not automatically provide TLS, authentication, application framing, retries, or exactly-once delivery.** Those mechanisms belong to your protocol, business logic, and network infrastructure.
- **Measure performance, test on loopback/real OS, and bound resources** instead of assuming "asynchronous is always faster."

## Official Documentation

- [AsynchronousSocketChannel — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/channels/AsynchronousSocketChannel.html): open, connect, read/write, close, shutdownInput/Output, socket options, timeouts, and pending operations.
- [AsynchronousServerSocketChannel — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/channels/AsynchronousServerSocketChannel.html): bind, accept, AcceptPendingException, and listener lifecycle.
- [AsynchronousChannel — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/channels/AsynchronousChannel.html): Future/callback, cancellation, and AsynchronousCloseException.
- [AsynchronousChannelGroup — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/channels/AsynchronousChannelGroup.html): group-owned threads, shutdown, shutdownNow, and awaitTermination.
- [CompletionHandler — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/channels/CompletionHandler.html): completed/failed, attachment, and the requirement not to block callbacks for long.
- [ByteBuffer — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/ByteBuffer.html): position/limit, flip/clear, binary framing management.
- [Future — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Future.html): get, timeout, and cancellation.
- [StandardSocketOptions — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/StandardSocketOptions.html): TCP_NODELAY, SO_KEEPALIVE, and options.