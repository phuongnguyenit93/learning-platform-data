# WebSocket Fragmentation, Backpressure, and Closing Connections (Java 11+)

**Parent topic: Testing and Optimization.** Java 11's WebSocket client (`java.net.http.WebSocket`) enables bidirectional, long-lived, asynchronous communication. Hard-to-reproduce bugs typically appear when messages are **fragmented**, when the application receives too fast or forgets to grant **demand**, and when connections are not **closed properly**. A program that works against a small echo server can still lose data, balloon heap usage, or hang when encountering large messages, Pings interleaved between fragments, slow consumers, or sudden peer disconnects.

This lesson focuses on three techniques **still applicable on modern JDKs**: assembling fragmented text/binary messages using `last`; inbound backpressure via `request(n)` and bounded outbound queues; and performing the close handshake with `sendClose/onClose`, timeouts, and `abort`. The code uses **Java 11+**, requiring no legacy WebSocket libraries. It includes a localhost integration example built with JDK 11 that tests fragmentation, Unicode, Ping, binary, and close, along with a production test suite.

## 1. Three Concepts: TCP Bytes, WebSocket Frames, and Messages

| Layer | Meaning | 1-to-1 with Java Callbacks? |
| --- | --- | --- |
| TCP | Byte stream on a socket | No |
| WebSocket frame | RFC 6455 frame with opcode, FIN, payload | Not guaranteed |
| WebSocket message | Logical text/binary message; may span multiple frames | May be delivered across multiple callbacks |

A **text message** can span multiple wire frames:

```text
Logical text message: "Xin chào"
    |
    +-- Text frame       opcode=0x1  FIN=0, payload="Xin ch" + byte 0xC3
    +-- Ping control     opcode=0x9  FIN=1
    +-- Continuation     opcode=0x0  FIN=1, payload=byte 0xA0 + "o"
    |
    v
WebSocket.Listener
    onText(ws, ..., last=false)
    onPing(ws, ...)
    onText(ws, ..., last=true)
    |
    v
Application processes ONE text message: "Xin chào"
```

**This diagram illustrates semantics**, without guaranteeing that callback count equals wire frame count. The JDK may split or coalesce differently; the application must treat **`last=true` as the end of the logical message**, rather than inferring frame boundaries from callbacks. Per **RFC 6455 §5.4**, control frames (Ping, Pong, Close) **may be injected between** data fragments; control frames are **never fragmented** and have at most 125 payload bytes.

A long text message is **one** message even if delivered across five `onText` calls. A Ping in the middle does **not** terminate a text message. When parsing JSON, never feed an incomplete fragment to a JSON parser as a complete message unless the parser explicitly supports incremental parsing.

## 2. Java 11 APIs

The APIs live in module `java.net.http`:

| API | Role |
| --- | --- |
| `HttpClient.newWebSocketBuilder()` | Creates a WebSocket client builder |
| `WebSocket.Builder.buildAsync(URI, Listener)` | Asynchronous handshake and connection |
| `WebSocket.sendText(data, last)` | Sends text data and marks whether the message is complete |
| `WebSocket.sendBinary(buffer, last)` | Sends binary data via `ByteBuffer` |
| `WebSocket.sendPing/sendPong` | Sends control frames, up to 125 bytes |
| `WebSocket.request(n)` | Grants credit for `n` receive callback invocations |
| `WebSocket.sendClose(status, reason)` | Initiates graceful closing of the outbound direction |
| `WebSocket.abort()` | Immediately closes both send and receive directions |
| `WebSocket.isInputClosed/isOutputClosed` | Reads bidirectional closure state |
| `WebSocket.Listener.onOpen` | Notifies connection open; should grant initial demand |
| `Listener.onText/onBinary` | Receives text/binary, possibly fragmented |
| `Listener.onPing/onPong` | Receives control frames |
| `Listener.onClose/onError` | Terminal receive callbacks |

**Java 11 provides a WebSocket client, not a full WebSocket server in this package.** The test server in Section 11 is merely a minimal raw-socket server for emitting controlled wire frames.

### Sending a Fragmented Message

Assuming `WebSocket ws` is connected:

```java
ws.sendText("Xin ", false)
  .thenCompose(socket -> socket.sendText("chào", true));
```

- `false`: text message is **not yet complete**.
- `true`: completes the message.
- `thenCompose` waits for the first send future to finish **before** sending the next part.

Sending binary:

```java
ByteBuffer a = ByteBuffer.wrap(new byte[] {1, 2});
ByteBuffer b = ByteBuffer.wrap(new byte[] {3, 4});

ws.sendBinary(a, false)
  .thenCompose(socket -> socket.sendBinary(b, true));
```

These are two **illustrative snippets**, requiring `WebSocket`/`ByteBuffer` declarations/imports and failed-future handling in real code.

**Do not interleave a binary message while a previous text message still has `last=false`.** The `WebSocket` Javadoc notes that a pending data send or sending a different data type before the previous message finishes can complete the `CompletableFuture` exceptionally with `IllegalStateException`.

### Send Future Is Not Remote Confirmation

`sendText`/`sendBinary` return `CompletableFuture<WebSocket>`. Normal completion means the send operation completed at the API level; **it does not prove** the peer has read it, executed business logic, or committed a transaction. If delivery/processing guarantees are needed, design an **application-level ACK** with sequence IDs, timeouts, retries, and idempotency.

### Outbound Data Lifetime

- **Text:** do not mutate the `CharSequence` object while the send future is incomplete. If using a mutable `StringBuilder`, snapshot it into a `String` before sending.
- **Binary:** `ByteBuffer` sends bytes from `position` to `limit`. Upon normal completion, the buffer has typically been consumed; **never modify/access the buffer while the send is in flight**.
- Even across many fragments, never retain an unbounded collection of payloads/futures in the heap.

## 3. Receiving Fragments: Mind `last` and Buffer Lifetimes

Two key callbacks:

```java
CompletionStage<?> onText(WebSocket ws,
                          CharSequence data,
                          boolean last);

CompletionStage<?> onBinary(WebSocket ws,
                            ByteBuffer data,
                            boolean last);
```

**These are signatures**, not a `main` program.

Example:

```text
onText("ab", false)
onText("cd", true)
=> one message "abcd"

onBinary([1,2], false)
onBinary([3,4], true)
=> one message [1,2,3,4]
```

Keep assembly state **per WebSocket connection** and reset when `last=true`. If one listener instance serves multiple WebSockets, callbacks from **different WebSockets** can interleave or run concurrently; never share a single unsynchronized `StringBuilder` across connections.

### Text and Unicode

RFC 6455 allows a multi-byte UTF-8 character to be split across wire frames. The JDK client passes `onText` a `CharSequence` containing valid UTF-16 data. Never grab a fragment and manually decode it as if it were a standalone UTF-8 string. The application can copy fragments with `String part = data.toString();` and append until `last=true`.

**`String.length()` counts UTF-16 code units**, not UTF-8 bytes, code points, or graphemes. If the protocol specifies a 1 MiB byte limit, enforce a corresponding byte budget—ideally at the server/gateway layer before data is copied into the heap.

### Binary with Position/Limit

A `ByteBuffer` does not necessarily have a backing array. Here is a valid copy:

```java
byte[] bytes = new byte[data.remaining()];
data.get(bytes);
```

This assumes `ByteBuffer data` inside `onBinary`. Never call `data.array()` assuming the array starts at offset 0; direct or read-only buffers may lack an accessible array.

**Crucial lifetime rule:** once the `CompletionStage` returned by `onText`/`onBinary` completes, `WebSocket` is free to reclaim the callback data. Do not store the JDK-provided `CharSequence`/`ByteBuffer` to read after the stage completes; copy or finish processing **before** completing the stage.

## 4. `request(n)`: Demand Counts Callbacks, Not Messages

Per the Java 11 Javadoc:

- A newly opened `WebSocket` has a **receive counter = 0**.
- `request(n)` with `n > 0` adds credit.
- Each invocation of **one** of `onText`, `onBinary`, `onPing`, `onPong`, or `onClose` decrements the credit by one.
- When the counter hits 0, `WebSocket` **stops invoking receive callbacks**.
- `onOpen` and `onError` **do not** consume credit.
- `onClose` or `onError` is terminal: no further callbacks will be fired for that `WebSocket`.

Safe listener startup:

```java
@Override
public void onOpen(WebSocket ws) {
    ws.request(1);
}
```

**If you do not override `onOpen`**, the default implementation already calls `request(1)`. However, if you **override it and forget to call `request`**, you replace the default behavior and may never receive any payload.

**`request(1)` permits one callback, not one message.** A multi-fragment message needs multiple credits; interleaved Ping/Pong frames also consume credit. Calling `request(0)` or a negative value throws `IllegalArgumentException`.

| Configuration | Consequence |
| --- | --- |
| `request(1)` after processing fragment | Easily paces one callback at a time |
| `request(100)` | Up to 100 additional receive callbacks |
| `request(Long.MAX_VALUE)` | Virtually unbounded credit; provides no useful backpressure |
| Not requesting after `last=false` fragment | Can stall because credit is exhausted before the rest arrives |
| Not requesting after `onPing` | Can stop receiving subsequent fragments |
| Requesting even when queue is overloaded | Application builds its own backlog/memory pressure |

### Two Independent Mechanisms: `request` and `CompletionStage`

The `CompletionStage<?>` returned by a receive callback **does not increment the request counter**. The Javadoc explicitly notes that additional callbacks may arrive even while a prior stage is **not yet** completed, if positive credit remains. The stage signals **when callback buffers/data may be reclaimed**, not demand replenishment.

```text
request(1)          => permit for 1 receive callback
returned stage      => signals when callback data/buffer can be released

Implementing backpressure:
    Receive callback -> copy/process -> when processing finishes
                    -> request(1) for the next callback
```

If you want **one** callback processed at a time, do not grant excess credits upfront. With async processing, issue new demand upon task completion, not merely upon enqueueing into an unbounded queue.

## 5. Listener Bounding Bytes/Messages

The following example is a **standalone compilable class**, not a `main` application that connects on its own. It assembles text/binary with limits, performs small synchronous processing, and issues demand sequentially.

### File `BoundedListener.java`

```java
import java.io.ByteArrayOutputStream;
import java.net.http.WebSocket;
import java.nio.ByteBuffer;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;

public final class BoundedListener
        implements WebSocket.Listener {
    private static final int MAX_TEXT_UNITS = 4096;
    private static final int MAX_BINARY_BYTES = 4096;

    private final StringBuilder text = new StringBuilder();
    private final ByteArrayOutputStream binary =
            new ByteArrayOutputStream();

    @Override
    public void onOpen(WebSocket ws) {
        ws.request(1);
    }

    @Override
    public CompletionStage<?> onText(
            WebSocket ws, CharSequence data, boolean last) {
        String part = data.toString();
        if (part.length() > MAX_TEXT_UNITS - text.length()) {
            ws.abort();
            return CompletableFuture.completedFuture(null);
        }

        text.append(part);
        if (last) {
            System.out.println("text units: " + text.length());
            text.setLength(0);
        }
        ws.request(1);
        return CompletableFuture.completedFuture(null);
    }

    @Override
    public CompletionStage<?> onBinary(
            WebSocket ws, ByteBuffer data, boolean last) {
        if (data.remaining() >
                MAX_BINARY_BYTES - binary.size()) {
            ws.abort();
            return CompletableFuture.completedFuture(null);
        }
        byte[] chunk = new byte[data.remaining()];
        data.get(chunk);
        binary.write(chunk, 0, chunk.length);

        if (last) {
            System.out.println(
                    "binary bytes: " + binary.size());
            binary.reset();
        }
        ws.request(1);
        return CompletableFuture.completedFuture(null);
    }

    @Override
    public CompletionStage<?> onPing(
            WebSocket ws, ByteBuffer ping) {
        // JDK replies with Pong automatically, yet callback still consumes credit.
        ws.request(1);
        return CompletableFuture.completedFuture(null);
    }

    @Override
    public CompletionStage<?> onPong(
            WebSocket ws, ByteBuffer pong) {
        ws.request(1);
        return CompletableFuture.completedFuture(null);
    }
}
```

Compile with:

```bash
javac --release 11 -encoding UTF-8 BoundedListener.java
```

**Limitation:** this example counts text in **UTF-16 units**, not UTF-8 bytes. Even a single first fragment delivered by the JDK can be large; the application must also enforce inbound size limits on the server/proxy and transport. If a peer streams endless fragments without ever setting `last=true`, the buffer will not exceed the cap, yet **timeouts and connection quotas** are still needed to avoid holding partial state indefinitely.

### When Asynchronous Processing Is Needed

An illustrative pattern (assuming `processChunkAsync(copy, last)` performs bounded work and returns `CompletionStage<Void>`):

```java
@Override
public CompletionStage<?> onBinary(
        WebSocket ws, ByteBuffer data, boolean last) {
    byte[] copy = new byte[data.remaining()];
    data.get(copy);

    CompletionStage<Void> processing =
            processChunkAsync(copy, last);

    processing.whenComplete((result, error) -> {
        if (error == null) {
            ws.request(1);
        } else {
            ws.abort();
        }
    });
    return processing;
}
```

This is an **illustrative snippet**, not a complete program. With only one credit, the JVM will not invoke the next receive callback until the work completes and `request(1)` is called. A **bounded executor/queue**, timeouts, and error cleanup are still required; completing the stage without issuing new credit stalls receiving.

## 6. Outbound Backpressure: Do Not Let Producers Bloat the Queue

Send methods like `sendText` and `sendBinary` return `CompletableFuture<WebSocket>`. Sending more data while a previous data send is still pending, or switching message types mid-fragment, can complete the future **exceptionally** with `IllegalStateException`. You must **serialize data send operations** per WebSocket.

```java
CompletableFuture<WebSocket> chain =
        CompletableFuture.completedFuture(ws);
chain = chain.thenCompose(
        socket -> socket.sendText("one", true));
chain = chain.thenCompose(
        socket -> socket.sendText("two", true));
```

This illustrates chaining for a connected `WebSocket ws`. **Never** keep chaining millions of future links indefinitely, because the queue, closures, and payloads can exhaust memory even though sends are serialized.

A production design includes:

1. **Bounded outbound queue** by message count **and byte count**.
2. **One sender consumer** per connection (or a scheduler guaranteeing serial sends), sending the next item only after the previous future completes.
3. **Deadlines** for send futures and business ACKs if required.
4. Policy when the queue is full: signal overload to the producer, drop replaceable data, drop with metrics, or close the connection per protocol.
5. Stop the sender, fail pending promises, and release buffers when the socket hits a terminal state.

Example bounding message count:

```java
ArrayBlockingQueue<String> queue =
        new ArrayBlockingQueue<>(64);

if (!queue.offer("event-42")) {
    throw new IllegalStateException(
            "Outbound backlog limit reached");
}
```

This is only a **queue snippet**, not a full sender loop; it requires importing `java.util.concurrent.ArrayBlockingQueue`. A dedicated sender thread can call `take()` and then `ws.sendText(item, true).join()` sequentially (with error/stop handling), **never blocking WebSocket callbacks** with `join()`.

## 7. Ping/Pong Between Fragments

Per RFC 6455, Ping (opcode 9), Pong (10), and Close (8) are **control frames** that can appear between data fragments. Ping/Pong payloads are at most **125 bytes**. The JDK WebSocket automatically replies with **Pong** upon receiving a Ping.

```java
ws.sendPing(ByteBuffer.wrap(new byte[] {1, 2, 3}));
```

This is an illustrative snippet requiring `WebSocket ws` and importing `ByteBuffer`.

- `onPing/onPong` consume demand when called. When overriding them, do not forget to request again.
- Receiving a Ping does **not** reset the message assembler.
- The `sendPing` future completes when the **send** operation finishes, **not** when the Pong returns.
- Ping/Pong help monitor link liveness but **do not replace application ACKs**.
- When measuring RTT, use a nonce or proper correlation, timeouts, and distribution metrics; avoid confusing unsolicited Pongs.

## 8. Closing Connections: Sending Close Does Not Close Both Directions

`WebSocket` has independent input and output halves:

```text
OPEN (input + output)
     |
     | sendClose(1000, "")
     v
OUTPUT CLOSED, INPUT MAY STILL BE OPEN
     |
     | receive Close from peer
     v
onClose(ws, status, reason)
     |
     v
INPUT CLOSED, connection shutdown completes

Whenever fail-fast is needed:
     abort() -> immediately closes input + output
```

`sendClose(code, reason)` initiates sending Close to close **output**. When the `sendClose` future completes, **do not assume input is closed**: the Javadoc states input remains open until Close arrives from the peer, `abort` is called, or an error occurs.

`onClose` fires when Close is received; it is the **final** callback on the receive side. The JDK WebSocket automatically handles sending the reciprocal Close per protocol. `onClose` returns a `CompletionStage<?>` controlling when an still-open output may close; **never return a stage that never completes**, as that stalls the close response.

`onError` is the terminal error callback; when it begins, both input and output are already closed. Do not treat a network error as a graceful 1000 close.

### Graceful Close with Timeout

Assuming `ws` is connected and the listener completes `peerClosed` inside `onClose`:

```java
try {
    ws.sendClose(WebSocket.NORMAL_CLOSURE, "")
      .get(3, TimeUnit.SECONDS);

    peerClosed.get(3, TimeUnit.SECONDS);
} catch (TimeoutException ex) {
    ws.abort();
}
```

This is an **illustrative snippet**, requiring `InterruptedException`/`ExecutionException` handling, `TimeUnit/TimeoutException` imports, and defining `peerClosed`. If the peer is uncooperative, the deadline must trigger cleanup rather than holding the socket forever. `abort()` is an **abrupt close**, not a close handshake.

### Close Codes and Java 11 Restrictions

| Code | Meaning | Note |
| --- | --- | --- |
| **1000** | Normal closure | `WebSocket.NORMAL_CLOSURE`, commonly used |
| **1001** | Going away | Usable depending on context |
| **1002** | Protocol error | Defined by RFC, but Java 11 `sendClose` **forbids sending it** |
| **1005** | No status received | Sentinel, **never** sent on the wire |
| **1006** | Abnormal closure | Sentinel, **never** sent on the wire |
| **1008** | Policy violation | Allowed in Java 11; use only with proper semantics |
| **1009** | Message too big | Defined by RFC, but Java 11 `sendClose` **forbids sending it** |
| **1015** | TLS failure | Sentinel, never sent |
| **4000–4999** | Private application codes | Available for custom protocols |

**Common pitfall:** the Java 11 Javadoc specifies that `sendClose` accepts codes 1000 to 4999 yet **forbids** **1002, 1003, 1006, 1007, 1009, 1010, 1012, 1013, and 1015**. Therefore do not pass 1009 from a Java 11 client even though RFC recommends 1009 for oversized messages. Choose `abort()` or an application close code **permitted by the API with accurate semantics**; never assign a misleading status just to dodge an exception.

**Close reason** is a string whose **UTF-8 representation is at most 123 bytes**, not 123 Java characters. Validate:

```java
if (reason.getBytes(StandardCharsets.UTF_8).length > 123) {
    throw new IllegalArgumentException("Close reason too long");
}
```

This snippet assumes `String reason` and `StandardCharsets`. If the code or reason is invalid, `sendClose` can return a future completed exceptionally with `IllegalArgumentException`.

## 9. Local Integration Test: Java 11 Client, Fragmented Server

To test **realistically** without relying on public WebSocket echo servers, use a test with a loopback TCP server solely for testing.

The test verifies:

- HTTP Upgrade handshake to WebSocket.
- Client calls `sendText("CLI", false)` and `sendText("ENT", true)` to send **one** logical message `CLIENT`.
- Server returns text message `Xin chào` across **two wire fragments**, split right between the two UTF-8 bytes of `à`.
- Server injects a **Ping** between the two fragments.
- Server sends a binary message across two fragments.
- Server sends Close 1000; client receives `onClose` and sends the reciprocal Close.
- Listener manages receive demand one callback at a time, independent of how many `onText`/`onBinary` calls the JDK dispatches.

**Warning:** this server implements only a small subset of RFC 6455, limits frame size, and has no auth/TLS/extensions/abuse protection. Bind only to **127.0.0.1** in this lesson; **never** use it as a production server.

### Complete File: `WebSocketFragmentLab.java`

```java
import java.io.ByteArrayOutputStream;
import java.io.EOFException;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.InetAddress;
import java.net.ServerSocket;
import java.net.Socket;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.WebSocket;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.time.Duration;
import java.util.Arrays;
import java.util.Base64;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

public final class WebSocketFragmentLab {
    static final String GUID =
            "258EAFA5-E914-47DA-95CA-C5AB0DC85B11";

    static final class ClientListener
            implements WebSocket.Listener {
        final StringBuilder textParts = new StringBuilder();
        final ByteArrayOutputStream binaryParts =
                new ByteArrayOutputStream();

        final CompletableFuture<String> text =
                new CompletableFuture<>();
        final CompletableFuture<byte[]> binary =
                new CompletableFuture<>();
        final CompletableFuture<Integer> closed =
                new CompletableFuture<>();
        int pingCount;

        @Override
        public void onOpen(WebSocket ws) {
            ws.request(1);
        }

        @Override
        public CompletionStage<?> onText(
                WebSocket ws, CharSequence data, boolean last) {
            String piece = data.toString();
            if (piece.length() > 1024 - textParts.length()) {
                text.completeExceptionally(
                        new IOException("Text limit"));
                ws.abort();
                return CompletableFuture.completedFuture(null);
            }
            textParts.append(piece);
            if (last) {
                text.complete(textParts.toString());
                textParts.setLength(0);
            }
            ws.request(1);
            return CompletableFuture.completedFuture(null);
        }

        @Override
        public CompletionStage<?> onBinary(
                WebSocket ws, ByteBuffer data, boolean last) {
            if (data.remaining() > 1024 - binaryParts.size()) {
                binary.completeExceptionally(
                        new IOException("Binary limit"));
                ws.abort();
                return CompletableFuture.completedFuture(null);
            }
            byte[] part = new byte[data.remaining()];
            data.get(part);
            binaryParts.write(part, 0, part.length);
            if (last) {
                binary.complete(binaryParts.toByteArray());
                binaryParts.reset();
            }
            ws.request(1);
            return CompletableFuture.completedFuture(null);
        }

        @Override
        public CompletionStage<?> onPing(
                WebSocket ws, ByteBuffer payload) {
            pingCount++;
            ws.request(1);
            return CompletableFuture.completedFuture(null);
        }

        @Override
        public CompletionStage<?> onPong(
                WebSocket ws, ByteBuffer payload) {
            ws.request(1);
            return CompletableFuture.completedFuture(null);
        }

        @Override
        public CompletionStage<?> onClose(
                WebSocket ws, int code, String reason) {
            closed.complete(code);
            return CompletableFuture.completedFuture(null);
        }

        @Override
        public void onError(WebSocket ws, Throwable error) {
            text.completeExceptionally(error);
            binary.completeExceptionally(error);
            closed.completeExceptionally(error);
        }
    }

    static final class Frame {
        final int opcode;
        final boolean fin;
        final byte[] data;

        Frame(int opcode, boolean fin, byte[] data) {
            this.opcode = opcode;
            this.fin = fin;
            this.data = data;
        }
    }

    static byte[] readExactly(InputStream in, int n)
            throws IOException {
        byte[] result = in.readNBytes(n);
        if (result.length != n) {
            throw new EOFException("Truncated frame");
        }
        return result;
    }

    static String readLine(InputStream in) throws IOException {
        ByteArrayOutputStream out = new ByteArrayOutputStream();
        int ch;
        while ((ch = in.read()) >= 0) {
            if (ch == '\n') {
                return new String(
                        out.toByteArray(),
                        StandardCharsets.US_ASCII);
            }
            if (ch != '\r') {
                if (out.size() >= 8192) {
                    throw new IOException("Header too long");
                }
                out.write(ch);
            }
        }
        throw new EOFException("Incomplete HTTP header");
    }

    static Frame readClientFrame(InputStream in)
            throws IOException {
        int a = in.read();
        int b = in.read();
        if ((a | b) < 0) {
            throw new EOFException("Frame missing");
        }

        boolean fin = (a & 0x80) != 0;
        int opcode = a & 0x0f;
        boolean masked = (b & 0x80) != 0;
        int length = b & 0x7f;

        if (length == 126) {
            int hi = in.read();
            int lo = in.read();
            if ((hi | lo) < 0) {
                throw new EOFException("Bad extended length");
            }
            length = (hi << 8) | lo;
        } else if (length == 127) {
            throw new IOException(
                    "Lab server supports small frames only");
        }

        if (!masked || length > 1024) {
            throw new IOException(
                    "Client mask or frame size invalid");
        }

        byte[] mask = readExactly(in, 4);
        byte[] payload = readExactly(in, length);
        for (int i = 0; i < payload.length; i++) {
            payload[i] ^= mask[i & 3];
        }
        return new Frame(opcode, fin, payload);
    }

    static void sendFrame(
            OutputStream out, int opcode,
            boolean fin, byte[] payload) throws IOException {
        if (payload.length > 125) {
            throw new IllegalArgumentException(
                    "This lab sends small frames only");
        }
        out.write((fin ? 0x80 : 0) | opcode);
        out.write(payload.length);
        out.write(payload);
    }

    static byte[] concat(byte[] x, byte[] y)
            throws IOException {
        ByteArrayOutputStream out = new ByteArrayOutputStream();
        out.write(x);
        out.write(y);
        return out.toByteArray();
    }

    static void serve(ServerSocket listener) {
        try (Socket peer = listener.accept()) {
            peer.setSoTimeout(5000);
            InputStream in = peer.getInputStream();
            OutputStream out = peer.getOutputStream();

            if (!readLine(in).startsWith("GET /echo HTTP/1.1")) {
                throw new IOException("Unexpected request line");
            }

            String key = null;
            for (int i = 0; i < 64; i++) {
                String header = readLine(in);
                if (header.isEmpty()) {
                    break;
                }
                if (header.regionMatches(true, 0,
                        "Sec-WebSocket-Key:", 0, 18)) {
                    key = header.substring(18).trim();
                }
            }
            if (key == null) {
                throw new IOException("Missing WebSocket key");
            }

            byte[] sha1 = MessageDigest.getInstance("SHA-1")
                    .digest((key + GUID)
                            .getBytes(StandardCharsets.US_ASCII));
            String accept = Base64.getEncoder().encodeToString(sha1);

            String headers =
                    "HTTP/1.1 101 Switching Protocols\r\n"
                    + "Upgrade: websocket\r\n"
                    + "Connection: Upgrade\r\n"
                    + "Sec-WebSocket-Accept: " + accept
                    + "\r\n\r\n";
            out.write(headers.getBytes(StandardCharsets.US_ASCII));
            out.flush();

            ByteArrayOutputStream message =
                    new ByteArrayOutputStream();
            boolean first = true;
            for (;;) {
                Frame frame = readClientFrame(in);
                if ((first && frame.opcode != 1)
                        || (!first && frame.opcode != 0)) {
                    throw new IOException(
                            "Expected text/continuation frame");
                }
                message.write(frame.data);
                first = false;
                if (frame.fin) {
                    break;
                }
            }
            if (!"CLIENT".equals(new String(
                    message.toByteArray(), StandardCharsets.UTF_8))) {
                throw new IOException("Client payload mismatch");
            }

            byte[] firstPart = concat(
                    "Xin ch".getBytes(StandardCharsets.UTF_8),
                    new byte[] {(byte) 0xC3});
            byte[] finalPart = concat(
                    new byte[] {(byte) 0xA0},
                    "o".getBytes(StandardCharsets.UTF_8));

            sendFrame(out, 1, false, firstPart);
            sendFrame(out, 9, true, new byte[] {7});
            sendFrame(out, 0, true, finalPart);

            sendFrame(out, 2, false,
                    new byte[] {1, 2});
            sendFrame(out, 0, true,
                    new byte[] {3, 4});

            // Close 1000 (0x03E8).
            sendFrame(out, 8, true,
                    new byte[] {3, (byte) 232});
            out.flush();

            boolean gotClose = false;
            for (int i = 0; i < 5; i++) {
                Frame frame = readClientFrame(in);
                if (frame.opcode == 8) {
                    gotClose = true;
                    break;
                }
            }
            if (!gotClose) {
                throw new IOException("Client Close not received");
            }
        } catch (Exception ex) {
            throw new RuntimeException(ex);
        }
    }

    public static void main(String[] args) throws Exception {
        try (ServerSocket server = new ServerSocket(
                0, 1, InetAddress.getByName("127.0.0.1"))) {
            server.setSoTimeout(5000);
            ExecutorService pool =
                    Executors.newSingleThreadExecutor();
            try {
                Future<?> task = pool.submit(() -> serve(server));

                ClientListener listener = new ClientListener();
                URI uri = URI.create("ws://127.0.0.1:"
                        + server.getLocalPort() + "/echo");

                WebSocket ws = HttpClient.newHttpClient()
                        .newWebSocketBuilder()
                        .connectTimeout(Duration.ofSeconds(5))
                        .buildAsync(uri, listener)
                        .get(5, TimeUnit.SECONDS);
                try {
                    ws.sendText("CLI", false)
                      .thenCompose(socket ->
                              socket.sendText("ENT", true))
                      .get(5, TimeUnit.SECONDS);

                    String value =
                            listener.text.get(5, TimeUnit.SECONDS);
                    byte[] binary =
                            listener.binary.get(5, TimeUnit.SECONDS);
                    int code =
                            listener.closed.get(5, TimeUnit.SECONDS);
                    task.get(5, TimeUnit.SECONDS);

                    if (!"Xin chào".equals(value)
                            || !Arrays.equals(binary,
                                    new byte[] {1, 2, 3, 4})
                            || code != 1000
                            || listener.pingCount != 1) {
                        throw new AssertionError("Test mismatch");
                    }

                    System.out.println("text: " + value);
                    System.out.println("binary: "
                            + Arrays.toString(binary));
                    System.out.println(
                            "ping callbacks: " + listener.pingCount);
                    System.out.println("close code: " + code);
                    System.out.println(
                            "PASS: fragmentation, demand, close");
                } finally {
                    if (!ws.isInputClosed()
                            || !ws.isOutputClosed()) {
                        ws.abort();
                    }
                }
            } finally {
                pool.shutdownNow();
            }
        }
    }
}
```

### Run Commands

```bash
javac --release 11 -encoding UTF-8 WebSocketFragmentLab.java
java WebSocketFragmentLab
```

Expected stdout on JDK 11+ with loopback networking permitted:

```text
text: Xin chào
binary: [1, 2, 3, 4]
ping callbacks: 1
close code: 1000
PASS: fragmentation, demand, close
```

**Why this test is valuable:**

1. Server binds **127.0.0.1 and an ephemeral port**, avoiding Internet or fixed-port dependencies.
2. Handshake computes `Sec-WebSocket-Accept` per RFC 6455 and upgrades HTTP 101.
3. Server verifies **client frames are masked** per RFC, assembling `CLIENT` even though the client sent multiple parts.
4. Server deliberately splits the UTF-8 bytes of `à` and injects a Ping between fragments. The listener still assembles `Xin chào`.
5. Binary message is split across two parts and reassembled accurately.
6. Server sends Close 1000, verifying the client returns Close.
7. Every callback calls `request(1)` to avoid stalling from exhausted demand.
8. The test asserts **entire messages** rather than asserting a fixed count of `onText` or `onBinary` calls.

If a sandbox environment forbids opening loopback sockets or lacks module `java.net.http`, the test may fail to run due to runtime configuration; do not misinterpret that as the API not existing. This mock server is **not** a production WebSocket server; it intentionally supports only small frames and a single test flow.

## 10. Negative Tests: Testing Faults and Errors

| Scenario | How to Trigger | Expected Result |
| --- | --- | --- |
| Multi-fragment message | Server sends `FIN=false,false,true` | Application processes exactly **one** logical message |
| Unicode split across frames | UTF-8 split as in lab | Reassembled and decoded accurately without losing characters |
| Ping interleaved in data | Ping before continuation | Assembler not reset; demand keeps progressing |
| Binary buffer with offset | Non-zero `position/limit` | Does not read out-of-range bytes |
| Listener overrides `onOpen` without `request` | Omit `request(1)` | Receive callbacks do not arrive as expected |
| Fragment received without requesting | Demand drops to 0 | Receiver stops receiving next part |
| `request(0)` | Direct call | `IllegalArgumentException` |
| Slow async handler | Delay processor | Does not issue more demand while overloaded |
| Infinite-fragment message | Peer never sends `last=true` | Byte/time limits enforced, safely terminated |
| Outbound queue full | Producer > network rate | Overload policy enforced, no OOM |
| Concurrent data sends | Send while data send is pending | Handle failed future / serialize |
| Interleave binary into incomplete text | Violates message framing | Send fails per API |
| Ping >125 bytes | Oversized payload | `IllegalArgumentException` |
| Reason >123 UTF-8 bytes | Long Unicode reason | `IllegalArgumentException` |
| Sending close code 1006 or 1009 | Disallowed in Java 11 | `IllegalArgumentException` |
| Server Close 1000 | Peer sends valid Close | `onClose(1000,...)`, cleanup |
| Peer drops TCP without Close | RST/EOF/network break | Error/abnormal close, never fake normal |
| Client `sendClose` while peer stays silent | No Close reply received | Timeout, `abort()` |
| One listener shared across sockets | Fragments from 2 connections | State isolated per WebSocket |
| Handshake fails | Server returns HTTP 403/no upgrade | `buildAsync` completes exceptionally |
| Long-idle connection | Proxy idle timeout | Controlled heartbeat/timeout |

These tests require both **unit tests** for the assembler/budgets and **integration tests** with a mock server controlling frames, plus staging tests with TLS/proxies/production servers.

## 11. Performance Measurement and Optimization

For chat, push notifications, or telemetry apps, useful metrics include:

- **Connections:** active, openings/s, close handshakes/s, abnormal closes, time to close.
- **Inbound/outbound:** messages/s, bytes/s, message-size p50/p95/p99/max, fragmentation count.
- **Flow control:** outstanding receive demand, credit-starvation counts, callback processing latency.
- **Queues:** queued messages/bytes, high-water mark, rejected/expired counts, pending send futures.
- **Health:** Ping/Pong correlation RTT, idle timeouts, reconnect rate, and backoff.
- **Runtime:** CPU usage, heap/direct memory, GC pauses, thread count, and open file descriptors.
- **Error budget:** handshake failures, protocol rejections, timeouts, close codes, TLS/network errors.

### Distinguishing GC Slowdowns from Backpressure Slowdowns

If responses/streams slow down:

```text
Receive callbacks stopped running?
    +-- counter = 0? forgot request?
    +-- async handler hung?
    +-- remote stopped sending or network issue?

Memory growing?
    +-- partial message never saw last?
    +-- unbounded outbound queue?
    +-- retaining ByteBuffer/CharSequence after stage?
    +-- unclosed sockets/pending promises?

Send future slow?
    +-- slow peer reading, TCP buffers full?
    +-- outbound queue too deep?
    +-- CPU quota/GC/scheduling?
```

**Never just bump `request(Long.MAX_VALUE)` to "fix" throughput.** That can shift backlog from TCP/library buffers into the application heap. Enforce byte budgets, reduce allocations, coalesce small application messages when the protocol allows, and balance throughput against p99 latency.

### Benchmarking Workflow

1. Warm up using representative workloads: multiple connections, small/large messages, binary and text.
2. Test slow consumers and producers, enforcing both byte caps and queue caps.
3. Inject Pings/Closes mid-frame, TCP resets, handshake failures, and timeouts.
4. Keep JDK/vendor, server, proxy, CPU quota, and memory limits identical across runs.
5. Measure throughput, p95/p99, heap, CPU, GC, FDs, and queue high-water marks.
6. Run soak tests to catch partial-message retention and socket leaks.
7. Never treat a single localhost echo loop as production throughput proof.
8. Roll out with canaries, metrics, and a rollback plan when tuning fragment sizing or concurrency.

## 12. Common Mistakes

| Mistake | Harm | Right Way |
| --- | --- | --- |
| Treating each `onText` as a complete message | JSON/messages get truncated | Assemble until `last=true` |
| Assembling data without a byte cap | Long peer stream balloons heap | Cap per message and per connection |
| Forgetting `request` when overriding `onOpen` | Receiver stalls | Issue initial demand |
| Forgetting `request` after `onPing` | Stops receiving rest of message | Replenish credit after control frames |
| Assuming `CompletionStage` equals `request` | Receiver behaves unexpectedly | Separate lifetime from demand |
| Retaining `ByteBuffer` after stage completion | Buffer reused/unsafe | Copy before stage completes |
| Calling `buffer.array()` ignoring position | Corrupted payload | Copy `remaining()` |
| Sending text/binary concurrently | Pending send error | Single writer or future chain |
| Unbounded outbound queue | OOM / p99 spikes | Bounded queue |
| Treating send future as remote ACK | Lost/duplicated ops on retry | Application ACK + idempotency |
| Passing 1009 to Java 11 `sendClose` | Rejected by API | Respect Java 11's permitted code list |
| Measuring reason by Java char count | Exceeds 123 UTF-8 bytes | Check UTF-8 byte length |
| Assuming `sendClose` kills the socket | Input stays open | Wait for `onClose` + timeout |
| Returning a non-completing stage from `onClose` | Delays reciprocal close | Complete stage / enforce timeout |
| Using `abort` instead of graceful close | Skips close handshake | Pick per situation |
| Assuming `sendPing` completion means peer is healthy | Future only confirms send | Track Pong and timeout |
| One listener sharing state across connections | Interleaved fragments | Isolate state per `WebSocket` |
| Testing only against an echo endpoint | Misses fragmentation/overload bugs | Inject protocol fault cases |

## 13. Checklist and Practice Questions

**Checklist:**

- [ ] Use Java 11 `java.net.http.WebSocket`, not legacy APIs.
- [ ] Distinguish frames, messages, and callbacks; handle `last`.
- [ ] Assemble text/binary with caps; handle Unicode/UTF-8 accurately.
- [ ] Issue receive demand in `onOpen`; every receive callback has a replenishment policy.
- [ ] `CompletionStage` governs data lifetime only, not credit replenishment.
- [ ] Never block listeners with heavy I/O/CPU; use bounded workers.
- [ ] Serialize outbound sends with queue byte/message budgets.
- [ ] Send futures are not application ACKs.
- [ ] Handle Ping/Pong and Close between fragments; heartbeats have timeouts.
- [ ] `sendClose` closes output only—await `onClose`; use `abort` when fail-fast is required.
- [ ] Close reason <=123 **UTF-8 bytes**; never send forbidden status codes.
- [ ] Handle `onClose`/`onError` as terminal, cleaning up promises and connection state.
- [ ] Test Unicode splits, slow peers, overload, close timeouts, and network resets.
- [ ] Benchmark CPU, p99, heap/direct memory, queues, and FD counts.

**Questions:**

1. `onText("ab", false)` followed by `onText("cd", true)` is how many messages?
2. Does `request(1)` authorize one message or one callback?
3. When overriding `onPing`, do you need to issue further demand?
4. If a stage is not yet completed while receive credit remains, can `WebSocket` fire the next callback?
5. Does Java 11 allow `sendClose(1009, "")`?
6. Does `sendClose(1000, "")` immediately close input?
7. Does a successful Ping future prove the remote peer processed the Ping?
8. Should you retain a callback's `ByteBuffer` after its stage completes?
9. Why must message-size limits account for fragments that never send `last=true`?
10. Why do 10,000 chained sends not guarantee a safe outbound queue?

**Answers:** 1) One. 2) One callback. 3) Yes, if you want to keep receiving. 4) Yes, demand and stage lifetime are independent. 5) No, Java 11 forbids that code. 6) No, output closes first and input awaits the peer's Close. 7) No, it confirms only the send operation. 8) No. 9) Because a peer can keep partial state alive indefinitely and cause OOM. 10) Chaining guarantees only ordering, not backlog bounding.

## Summary

**Fragmentation** requires assembling until `last=true` without equating callbacks to wire frames. **Backpressure** in Java 11 uses `request(n)` counted in **callbacks**, paired with `CompletionStage` for buffer lifetimes and application-level queues/budgets. **Graceful close** uses `sendClose` and waits for `onClose`, yet requires a deadline and `abort()` when the peer does not cooperate. These rules still apply to modern WebSocket APIs; localhost and staging tests must cover Unicode splits, control frames, slow consumers, oversized messages, and network errors.

## Official, Currently Applicable References

- [Java SE 11 — WebSocket interface: `request`, `sendText`, `sendBinary`, `sendPing`, `sendClose`, `abort`](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/WebSocket.html).
- [Java SE 11 — `WebSocket.Listener`: `onOpen`/`onText`/`onBinary`/`onPing`/`onClose`/`onError`](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/WebSocket.Listener.html).
- [Java SE 11 — `WebSocket.Builder`: `buildAsync` and `connectTimeout`](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/WebSocket.Builder.html).
- [Java SE 11 — `HttpClient` API and `newWebSocketBuilder`](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.html).
- [Java SE 26 — Current `WebSocket.Listener`](https://docs.oracle.com/en/java/javase/26/docs/api/java.net.http/java/net/http/WebSocket.Listener.html).
- [IETF RFC 6455 — WebSocket Protocol, fragmentation, control, close handshake](https://www.rfc-editor.org/rfc/rfc6455).