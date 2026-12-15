# Java 11 WebSocket: sendText, sendBinary, and Ordering Guarantees

## Goal

In real-time applications, WebSocket allows both sides to exchange **text** and **binary** over an established connection after the handshake. Java 11 provides the official WebSocket client in the `java.net.http` module. The two central methods in this lesson are:

~~~java
CompletableFuture<WebSocket> sendText(CharSequence data, boolean last);
CompletableFuture<WebSocket> sendBinary(ByteBuffer data, boolean last);
~~~

Both **initiate an asynchronous send operation** and return a `CompletableFuture<WebSocket>`. However, a WebSocket is **not a queue that automatically serializes all send calls made concurrently from multiple threads**: if a previous text/binary operation is still pending, a new text/binary operation can fail; if a text or binary message has started without finishing, you must not interleave a message of the opposite type.

Upon completion, you will be able to:

1. Create a `WebSocket` via `HttpClient.newWebSocketBuilder().buildAsync(...)` and understand its asynchronous result.
2. Send a **complete text message** or **complete binary message**, distinguishing `String`/`CharSequence` from `ByteBuffer`.
3. Use **`last=true/false`** to fragment **one logical message** into multiple sends while terminating the current message type before switching types.
4. Build an **ordered** send chain with `CompletableFuture.thenCompose`; handle multiple producers using a queue/single-owner mechanism on the same socket.
5. Understand data lifetimes: outbound text must not be mutated while send is pending; `ByteBuffer` uses bytes from `position` to `limit` and is consumed upon normal completion.
6. Distinguish **send future completed** from **server received/processed/ACKed at the business layer**, avoiding overstating delivery guarantees.
7. Handle `IllegalStateException` from pending sends or improper fragmentation, `IOException`/closed output, malformed UTF-16, cancellation, and connection closure.
8. Compile and run a self-contained Java 11 program with a **local HTTP Upgrade + RFC 6455 echo server**, testing Vietnamese UTF-8, binary data, message fragments, send ordering, mixed-type errors, and the close handshake.

`java.net.http.WebSocket` has **Since: 11** and still appears in current JDK Javadocs. Do not use old incubator HTTP/WebSocket APIs or third-party libraries when directly teaching the standard Java 11 API.

## 1. How Does WebSocket Work in Java 11?

### 1.1. Creating a Connection

The client is created via `HttpClient`, then invoking the WebSocket builder:

~~~java
HttpClient client = HttpClient.newHttpClient();

CompletableFuture<WebSocket> opening =
        client.newWebSocketBuilder()
              .connectTimeout(Duration.ofSeconds(5))
              .buildAsync(
                  URI.create("wss://example.com/events"),
                  listener);
~~~

This is an **illustrative snippet**, assuming `listener` is a `WebSocket.Listener` instance with the appropriate classes imported; the URL is purely illustrative. `buildAsync(...)` returns a `CompletableFuture<WebSocket>`, not an already-connected socket at the moment of the call.

Distinctions:

- `ws://`: WebSocket connection without TLS encryption, suitable for controlled **loopback tests**.
- `wss://`: WebSocket over TLS; use for untrusted networks and real data, verifying certificates/TLS per design.
- WebSocket **handshakes over HTTP**, then exchanges WebSocket frames; `HttpClient.sendAsync(HttpRequest, BodyHandler)` is the standard HTTP request-response API, **not** how WebSocket messages are sent after upgrade.
- `WebSocket` has independent **input side** and **output side** lifecycles; sending works while output is open, receiving works while input is open.

When `opening` succeeds, the result is a `WebSocket` bound to its listener. In an event-driven app, use composition/callbacks instead of calling `join()` directly on the UI/event-loop thread.

### 1.2. Messages vs. Frames, Callback Chunks vs. Messages

WebSocket distinguishes **Text messages** and **Binary messages**. A single message can be transmitted as multiple **frames** on the wire. The Java API describes outbound data via one or more `sendText`/`sendBinary` calls with `last`, yet application code **should not assume each send call maps to exactly one TCP packet or one receive callback**.

The listener may receive data across multiple callbacks:

~~~java
CompletionStage<?> onText(
        WebSocket webSocket, CharSequence data, boolean last);

CompletionStage<?> onBinary(
        WebSocket webSocket, ByteBuffer data, boolean last);
~~~

On the **receiving** side, `last` indicates whether this callback's data chunk ends the logical message. If `last == false`, accumulate chunks until `last == true` arrives. Receive callbacks are **not 1:1** with outbound send futures and may be split or coalesced differently from how the sender transmitted them.

## 2. sendText(CharSequence data, boolean last)

### 2.1. Sending a Complete Text Message

~~~java
CompletableFuture<WebSocket> sent =
        ws.sendText("Xin chào Java 11", true);
~~~

- `data` is a `CharSequence` (typically an immutable `String`).
- `last = true`: this call ends the **current text message**. If no text fragment is currently open, this sends a complete message.
- `sent` completes normally when WebSocket's send operation finishes. It returns the same `WebSocket` instance for chaining.
- Do not modify the source `CharSequence` while the operation is pending. `StringBuilder`/`StringBuffer` are mutable, so prefer capturing an immutable `String` if data is shared across threads.

Text is transmitted over WebSocket as **UTF-8** on the wire per the WebSocket protocol. Java encodes from the UTF-16 sequence of `String`/`CharSequence`; do not manually convert text into Latin-1 bytes and call `sendText` to "pick a charset". If the application protocol needs custom binary encoding, use `sendBinary`.

### 2.2. Vietnamese Strings and Supplementary Unicode

~~~java
String text = "Tiếng Việt " + new String(
        Character.toChars(0x1F642));

CompletableFuture<WebSocket> result = ws.sendText(text, true);
~~~

This is an illustrative snippet within a scope containing `ws`. U+1F642 is a non-BMP Unicode character, taking **two UTF-16 code units** in a Java `String` yet **four UTF-8 bytes** on the wire. Java 11 handles valid strings properly; never use `String.length()` to infer the WebSocket wire byte count.

A `CharSequence` containing an unpaired surrogate (**malformed UTF-16**) can cause the send future to fail with `IOException` per the Javadoc's implementation note. Never split a surrogate pair in half when chunking text into fragments; valid `String` values can be constructed with `Character.toChars(codePoint)` or taken from validated text sources.

### 2.3. Sending Text in Multiple Parts

~~~java
CompletableFuture<WebSocket> completeText =
        ws.sendText("Xin ", false)
          .thenCompose(socket -> socket.sendText("chào", true));
~~~

**Meaning:**

1. `sendText("Xin ", false)` starts an **unfinished text message**.
2. Only **after the first send finishes** does `thenCompose` call `sendText("chào", true)`.
3. `last=true` completes the **same text message**; the receiver must assemble `"Xin chào"`.
4. Between these two calls, **do not** interleave a separate binary message between the text fragments.

**`false` does not mean "send a message and wait for another message"**; it states that the current logical message is **not finished yet**. Failing to send a final part with `last=true` leaves an unfinished message open and prevents validly switching to the opposite type. Do not leave an open fragment dangling indefinitely in real systems.

## 3. sendBinary(ByteBuffer data, boolean last)

### 3.1. Sending a Complete Binary Message

~~~java
ByteBuffer buffer = ByteBuffer.wrap(
        new byte[] {0, (byte) 0xFF, 65});

CompletableFuture<WebSocket> sent =
        ws.sendBinary(buffer, true);
~~~

`sendBinary` sends the **bytes currently between `buffer.position()` (inclusive) and `buffer.limit()` (exclusive)**. Negative signed Java `byte` values in the underlying array do not alter the payload: `(byte)0xFF` remains an octet with bit pattern FF.

Per the Javadoc:

- **Do not access or modify the `ByteBuffer` while the send future is incomplete.** This includes both `position`/`limit` and the underlying buffer data.
- Upon **normal** completion of the future, the `ByteBuffer` has **no remaining bytes** (`position == limit`). Do not reuse it without explicitly resetting its position.
- If the operation fails, do not assume the buffer remains at its initial position or was fully sent.
- `sendBinary` **does not automatically turn bytes into text/JSON**; the application must define the contents and framing of binary payloads.

### 3.2. Sending Only a Range of a ByteBuffer

~~~java
byte[] raw = {99, 0, (byte) 0xFF, 88};

ByteBuffer slice = ByteBuffer.wrap(raw);
slice.position(1);
slice.limit(3);

CompletableFuture<WebSocket> sent = ws.sendBinary(slice, true);

// Only AFTER sent completes normally:
// slice.hasRemaining() == false; the two bytes sent are 00 FF.
~~~

Only **`00 FF`** appears on the wire, without `63` at the start or `58` at the end. This uses a **`ByteBuffer` range**, unlike the HTTP `BodyPublishers.ofByteArray(buf, offset, length)` overload: there are no offset/length parameters here; you adjust the buffer's `position`/`limit`.

If you need to preserve the source buffer's cursor, create a `duplicate()` or `slice()` as needed. **Caution:** `duplicate`/`slice` share the underlying byte memory, so **do not** let another thread mutate the backing array/`ByteBuffer` while data is still being sent. If an independent snapshot is required, copy bytes into a fresh buffer before sending.

### 3.3. Sending Binary in Multiple Parts

~~~java
CompletableFuture<WebSocket> binaryMessage =
        ws.sendBinary(ByteBuffer.wrap(new byte[]{1, 2}), false)
          .thenCompose(socket -> socket.sendBinary(
                  ByteBuffer.wrap(new byte[]{3}), true));
~~~

This is **one logical binary message** consisting of bytes `01 02 03`, not two separate messages. While the first fragment is unfinished, do not interleave a text message; finish binary with `last=true` first before switching to `sendText(...)`.

Do not rely on a single `onBinary` callback on the receiver: the listener may receive multiple chunks with different `last` values and must assemble them when verifying the **whole message**.

## 4. Send Ordering: Why Does CompletableFuture.thenCompose Matter?

### 4.1. A Pending Send Operation

The `WebSocket` Javadoc defines a send operation that has been initiated but whose future has not yet completed as **pending**. For `sendText` and `sendBinary`, the future can complete exceptionally with **`IllegalStateException`** if another text/binary send operation is already pending.

Example to avoid when ordering is required:

~~~java
CompletableFuture<WebSocket> a = ws.sendText("first", true);
CompletableFuture<WebSocket> b = ws.sendBinary(
        ByteBuffer.wrap(new byte[]{1, 2}), true);
~~~

The two lines **initiate independently**; `b` does not wait for `a` to complete. Depending on timing, `b` can hit a pending send and fail. Even if a random test happens not to fail, the code fails to express a safe ordering contract.

**Do not** "fix" this with `CompletableFuture.allOf(a, b)`: `allOf` merely waits on two already-initiated futures; it **does not** serialize initiation order or resolve pending conflicts.

### 4.2. Chaining Dependencies with thenCompose

~~~java
CompletableFuture<WebSocket> ordered =
        CompletableFuture.completedFuture(ws)
            .thenCompose(socket -> socket.sendText("first", true))
            .thenCompose(socket -> socket.sendBinary(
                    ByteBuffer.wrap(new byte[]{1, 2}), true))
            .thenCompose(socket -> socket.sendText("third", true));
~~~

- The second stage **begins** only after the first text send succeeds.
- The third stage **begins** only after the binary send finishes.
- All use the **same socket** returned by the previous future.
- If any stage fails, subsequent `thenCompose` stages **do not run**; the `ordered` future completes exceptionally.
- `ordered` completes when the final send operation finishes on the client; it **does not** prove the server finished processing the message.

This expresses **intentional ordering in code**, not a claim that all WebSocket servers process business logic synchronously, or that every future completion always runs in parallel or on no specific thread.

### 4.3. Why Is thenApply Easy to Misuse?

~~~java
// Wrong result type when trying to flatten:
CompletableFuture<CompletableFuture<WebSocket>> nested =
        CompletableFuture.completedFuture(ws)
                .thenApply(socket -> socket.sendText("hello", true));
~~~

`thenApply` here returns a **future nested inside a future**. `thenCompose` is the right flattening operation when the lambda returns another `CompletionStage`. For sequential send chains, use `thenCompose` instead of manually unwrapping nested futures.

### 4.4. Sending from Multiple Producers/Threads

A local `thenCompose` chain orders only the steps **within that chain**. If producer A and producer B can both call `ws.sendText` directly, both can still create overlapping pending operations.

Recommended model:

1. **A single outbound owner** per `WebSocket`: an event loop, actor, or sender dispatcher responsible for serialization.
2. Other producers enqueue **complete messages** onto the sender's bounded queue; they never call send APIs concurrently directly.
3. The sender pops messages in business order, calls `sendText`/`sendBinary`, and **waits for the future to complete** before starting the next send, or maintains a future chain updated **thread-safely**.
4. If a message is fragmented, the sender must **retain ownership of the entire message** through the `last=true` fragment, preventing another producer's message from interleaving.
5. When a send fails, enforce an explicit policy: stop, retry per protocol/idempotency, drop with error, or close the socket; **never swallow errors and keep sending as if nothing happened**.
6. Bound the queue by **message count and total bytes**, distinguishing backpressure from allocating unbounded `CompletableFuture`/`ByteBuffer` objects on the heap.

An illustration of a shared chain:

~~~java
// Structural illustration: only the sender thread updates tail.
CompletableFuture<WebSocket> tail =
        CompletableFuture.completedFuture(ws);

tail = tail.thenCompose(s -> s.sendText("A", true));
tail = tail.thenCompose(s -> s.sendBinary(
        ByteBuffer.wrap(new byte[]{1}), true));
~~~

If `tail` is **read/written by multiple threads without synchronization**, race conditions and lost updates immediately occur in the application. `CompletableFuture` being thread-safe for completion **does not** make an arbitrary `tail` variable or queue data structure into a thread-safe transaction. You can use `AtomicReference` with proper CAS or, better yet, a **single-owner queue** for clear control over ordering, limits, and lifecycle.

## 5. Two Distinct Rules Must Both Hold

Pending errors and fragmentation errors are **two different conditions**.

### 5.1. Pending Send: Previous Operation Not Finished

~~~text
sendText("A", true)  ---- future pending ----> completed
       |
       +--- calling sendBinary right here: may fail (pending)
~~~

Even when `last=true`, the send future can stay pending while bytes are written out to the network. Chain or wait on the future rather than assuming the operation finished merely because the method returned a future object.

### 5.2. Unfinished Message: Fragment Without `last=true`

~~~text
sendText("A", false) ---- completed
sendBinary(bytes, true)   -> IllegalStateException (unfinished text message)
sendText("B", true)       -> finishes text message "AB"
~~~

**Waiting for `sendText("A", false)`'s future to complete is still not enough** to switch to binary: the text message remains open because `last=false`. You must continue with **text** and `last=true` first.

The reverse is identical:

~~~text
sendBinary(part1, false) -> unfinished binary message
sendText("X", true)      -> IllegalStateException
sendBinary(part2, true)  -> finishes binary message
~~~

Per the Java 11 Javadoc, these invalid cases are reported via a **send future completing exceptionally**; when calling `join()`, you will typically observe `CompletionException` wrapping `IllegalStateException`. Do not write tests expecting the method to always throw synchronously at the call site, as asynchronous errors can surface on the future.

### 5.3. Control Events and Ordering

`WebSocket.sendPing`, `sendPong`, and `sendClose` are separate methods from text/binary sends. The WebSocket protocol has distinct rules for **control frames**, allowing Ping/Pong to be interleaved between fragments at the protocol layer. Therefore, do not equate "cannot interleave text/binary messages" with "no control frame is allowed to appear".

In Java 11, `sendPing`/`sendPong` limit payloads to **125 bytes** and have their own pending restrictions. `sendClose(WebSocket.NORMAL_CLOSURE, "")` initiates closing **output**, which does not mean waiting for the peer to close input. When strict ordering is needed at the application level, still coordinate outbound data/control/close through a unified policy.

## 6. Does Future Completion Mean the Server Has Processed It?

No. The `sendText`/`sendBinary` contract states the future completes when the **send** operation finishes at the WebSocket client. It is **not a business ACK** from the server and does not guarantee the server parsed, persisted to a database, emitted an event, or durably stored the message.

Diagram:

~~~text
Client                                 Server
sendText(...)
  |
  +-- send future completed
  |   (client send operation succeeded)
  |
  +-------------------------------> onMessage(...)
                                      |
                                      +-- business processing
                                      |
        <-----------------------------+-- application ACK (if defined)
  |
  +-- receive listener ACK
      => application knows server acknowledged according to protocol
~~~

If the application needs **at-least-once**, **at-most-once**, ACK timeouts, retries, or business ordering across reconnects, define **message IDs**, ACKs, deduplication, and session sequencing. TCP/WebSocket provides an ordered stream **within one live connection**, not business durability, post-disconnect recovery, or ordering across connections/reconnects.

Do not treat `send...().join()` as a guarantee of server-side transaction success. Never blindly retry side-effecting messages after a send timeout/error if the server might have already received them.

## 7. Runnable Java 11 Example: Real RFC 6455 WebSocket Echo on Loopback

To test **real `sendText`/`sendBinary`** without Internet services, we start a minimal server based on `ServerSocket`, execute the HTTP Upgrade/WebSocket handshake, and read client WebSocket frames. This server:

- Listens only on `127.0.0.1`, on an OS-chosen port.
- Reads `Sec-WebSocket-Key` and computes `Sec-WebSocket-Accept` from SHA-1 + GUID per the WebSocket handshake.
- Reads **masked client frames**, unmasks them, and assembles text/binary fragments.
- Echoes each **logical message** back as an unmasked server frame.
- Replies to Close frames so the client can verify graceful closure.
- Supports only **small, well-formed** payloads for testing; never use it directly as a production WebSocket server.

**Why the server code is relatively long:** Java 11 provides a **WebSocket client**, not an equivalent full WebSocket server in `java.net.http`. This loopback fixture ensures learners can run tests from a single Java 11 file with zero external dependencies or network access.

### 7.1. Test Cases

| Case | Send Call | Expectation |
| --- | --- | --- |
| Unicode | `sendText(TEXT, true)` | Accurately echoes Vietnamese and U+1F642 |
| Binary range | `sendBinary(slice,true)` with position 1, limit 3 | Receives only bytes `00 FF`; buffer has no remaining bytes once send completes |
| Text fragments | `sendText("hello ",false)` then `sendText("world",true)` | Single text message `"hello world"` |
| Binary fragments | `sendBinary([01,02],false)` then `sendBinary([03],true)` | Single binary message `01 02 03` |
| Wrong type order | Text `"open-"` with `last=false` then attempt binary | Binary send future fails with `IllegalStateException` |
| Valid recovery | `sendText("end",true)` after the error, then text `"after"` | Receives two separate text messages `"open-end"`, `"after"` |
| Overall order | Server echoes over the same connection | Received list matches exact order of six messages |
| Close | `sendClose(1000,"")`, receive `onClose` | Close handshake completes in the test |

**File: WebSocketSendOrderDemo.java**

~~~java
import java.io.ByteArrayOutputStream;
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
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Base64;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;

public class WebSocketSendOrderDemo {
    private static final String TEXT =
            "Ti\u1EBFng Vi\u1EC7t " + new String(Character.toChars(0x1F642));
    private static final String GUID =
            "258EAFA5-E914-47DA-95CA-C5AB0DC85B11";

    private static void check(boolean ok, String label) {
        if (!ok) throw new AssertionError(label);
    }

    private static String hex(byte[] data) {
        StringBuilder out = new StringBuilder();
        for (byte value : data) {
            if (out.length() > 0) out.append(' ');
            int b = value & 255;
            out.append(Character.forDigit(b >>> 4, 16));
            out.append(Character.forDigit(b & 15, 16));
        }
        return out.toString().toUpperCase(java.util.Locale.ROOT);
    }

    private static byte[] readExactly(InputStream in, int size)
            throws IOException {
        byte[] data = in.readNBytes(size);
        if (data.length != size) throw new IOException("Truncated frame");
        return data;
    }

    private static long readLength(InputStream in, int marker)
            throws IOException {
        if (marker < 126) return marker;
        int n = marker == 126 ? 2 : 8;
        byte[] bytes = readExactly(in, n);
        long length = 0;
        for (byte b : bytes) length = (length << 8) | (b & 255);
        return length;
    }

    private static final class Frame {
        final int opcode;
        final boolean last;
        final byte[] data;
        Frame(int opcode, boolean last, byte[] data) {
            this.opcode = opcode;
            this.last = last;
            this.data = data;
        }
    }

    private static Frame readFrame(InputStream in) throws IOException {
        int first = in.read();
        if (first < 0) return null;
        int second = in.read();
        if (second < 0) throw new IOException("Truncated frame header");
        boolean last = (first & 128) != 0;
        int opcode = first & 15;
        boolean masked = (second & 128) != 0;
        long length = readLength(in, second & 127);
        if (!masked || length > 1_000_000)
            throw new IOException("Expected small masked client frame");
        byte[] mask = readExactly(in, 4);
        byte[] payload = readExactly(in, (int) length);
        for (int i = 0; i < payload.length; i++)
            payload[i] ^= mask[i & 3];
        return new Frame(opcode, last, payload);
    }

    private static void sendFrame(OutputStream out, int opcode, byte[] data)
            throws IOException {
        if (data.length > 125) throw new IOException("Test echo too large");
        out.write(128 | opcode);
        out.write(data.length);
        out.write(data);
        out.flush();
    }

    private static void handshake(InputStream in, OutputStream out)
            throws Exception {
        ByteArrayOutputStream received = new ByteArrayOutputStream();
        int state = 0;
        while (state < 4 && received.size() < 8192) {
            int next = in.read();
            if (next < 0) throw new IOException("Handshake closed");
            received.write(next);
            if ((state == 0 || state == 2) && next == 13) state++;
            else if ((state == 1 || state == 3) && next == 10) state++;
            else state = next == 13 ? 1 : 0;
        }
        if (state != 4) throw new IOException("Invalid handshake");
        String headers = received.toString(StandardCharsets.US_ASCII.name());
        String key = null;
        for (String line : headers.split("\r\n")) {
            if (line.toLowerCase(java.util.Locale.ROOT)
                    .startsWith("sec-websocket-key:")) {
                key = line.substring(line.indexOf(':') + 1).trim();
            }
        }
        if (key == null) throw new IOException("No WebSocket key");
        byte[] hash = MessageDigest.getInstance("SHA-1").digest(
                (key + GUID).getBytes(StandardCharsets.US_ASCII));
        String accept = Base64.getEncoder().encodeToString(hash);
        String response = "HTTP/1.1 101 Switching Protocols\r\n"
                + "Upgrade: websocket\r\n"
                + "Connection: Upgrade\r\n"
                + "Sec-WebSocket-Accept: " + accept + "\r\n\r\n";
        out.write(response.getBytes(StandardCharsets.US_ASCII));
        out.flush();
    }

    private static void serve(Socket socket) throws Exception {
        socket.setSoTimeout(10000);
        InputStream in = socket.getInputStream();
        OutputStream out = socket.getOutputStream();
        handshake(in, out);
        ByteArrayOutputStream message = new ByteArrayOutputStream();
        int messageType = 0;
        for (;;) {
            Frame frame = readFrame(in);
            if (frame == null) return;
            if (frame.opcode == 8) {
                sendFrame(out, 8, frame.data);
                return;
            }
            if (frame.opcode == 9) {
                sendFrame(out, 10, frame.data);
                continue;
            }
            if (frame.opcode == 10) continue;
            if (frame.opcode == 1 || frame.opcode == 2) {
                check(messageType == 0, "Interleaved messages on wire");
                messageType = frame.opcode;
            } else if (frame.opcode != 0 || messageType == 0) {
                throw new IOException("Unexpected continuation");
            }
            message.write(frame.data);
            if (frame.last) {
                sendFrame(out, messageType, message.toByteArray());
                message.reset();
                messageType = 0;
            }
        }
    }

    private static final class Events implements WebSocket.Listener {
        final CountDownLatch received = new CountDownLatch(6);
        final CountDownLatch closed = new CountDownLatch(1);
        final List<String> messages =
                java.util.Collections.synchronizedList(new ArrayList<>());
        final AtomicReference<Throwable> failure = new AtomicReference<>();
        final StringBuilder text = new StringBuilder();
        final ByteArrayOutputStream binary = new ByteArrayOutputStream();

        @Override
        public void onOpen(WebSocket ws) {
            ws.request(1);
        }

        @Override
        public CompletionStage<?> onText(WebSocket ws, CharSequence data,
                                         boolean last) {
            text.append(data);
            if (last) {
                messages.add("T:" + text.toString());
                text.setLength(0);
                received.countDown();
            }
            ws.request(1);
            return CompletableFuture.completedFuture(null);
        }

        @Override
        public CompletionStage<?> onBinary(WebSocket ws, ByteBuffer data,
                                           boolean last) {
            byte[] piece = new byte[data.remaining()];
            data.get(piece);
            binary.write(piece, 0, piece.length);
            if (last) {
                messages.add("B:" + hex(binary.toByteArray()));
                binary.reset();
                received.countDown();
            }
            ws.request(1);
            return CompletableFuture.completedFuture(null);
        }

        @Override
        public CompletionStage<?> onClose(WebSocket ws, int code,
                                          String reason) {
            closed.countDown();
            return CompletableFuture.completedFuture(null);
        }

        @Override
        public void onError(WebSocket ws, Throwable error) {
            failure.compareAndSet(null, error);
        }
    }

    public static void main(String[] args) throws Exception {
        try (ServerSocket server = new ServerSocket(
                0, 1, InetAddress.getByName("127.0.0.1"))) {
            AtomicReference<Throwable> serverError = new AtomicReference<>();
            Thread echoThread = new Thread(() -> {
                try (Socket socket = server.accept()) {
                    serve(socket);
                } catch (Throwable failure) {
                    serverError.set(failure);
                }
            }, "local-websocket-echo");
            echoThread.start();

            WebSocket ws = null;
            try {
                Events listener = new Events();
                HttpClient http = HttpClient.newHttpClient();
                ws = http.newWebSocketBuilder()
                        .connectTimeout(Duration.ofSeconds(4))
                        .buildAsync(URI.create("ws://127.0.0.1:"
                                        + server.getLocalPort() + "/echo"),
                                    listener)
                        .orTimeout(5, TimeUnit.SECONDS).join();

                ByteBuffer slice = ByteBuffer.wrap(
                        new byte[]{99, 0, (byte) 255, 88});
                slice.position(1);
                slice.limit(3);
                ByteBuffer part1 = ByteBuffer.wrap(new byte[]{1, 2});
                ByteBuffer part2 = ByteBuffer.wrap(new byte[]{3});

                CompletableFuture<WebSocket> ordered =
                        CompletableFuture.completedFuture(ws)
                        .thenCompose(s -> s.sendText(TEXT, true))
                        .thenCompose(s -> s.sendBinary(slice, true))
                        .thenCompose(s -> s.sendText("hello ", false))
                        .thenCompose(s -> s.sendText("world", true))
                        .thenCompose(s -> s.sendBinary(part1, false))
                        .thenCompose(s -> s.sendBinary(part2, true));
                ordered.orTimeout(5, TimeUnit.SECONDS).join();
                check(!slice.hasRemaining() && !part1.hasRemaining()
                        && !part2.hasRemaining(),
                        "sendBinary must consume ByteBuffer");
                System.out.println("PASS ordered text/binary futures");
                System.out.println("PASS sendBinary buffer range");
                System.out.println("PASS fragmented text and binary");

                ws.sendText("open-", false).join();
                boolean rejected = false;
                try {
                    ws.sendBinary(ByteBuffer.wrap(new byte[]{55}), true).join();
                } catch (CompletionException expected) {
                    rejected = expected.getCause()
                            instanceof IllegalStateException;
                }
                check(rejected, "binary cannot interrupt text fragments");
                ws.sendText("end", true).join();
                System.out.println("PASS illegal mixed fragments rejected");

                ws.sendText("after", true).join();
                check(listener.received.await(5, TimeUnit.SECONDS),
                        "all six echo messages received");
                check(listener.failure.get() == null, "listener failed");
                List<String> expected = Arrays.asList(
                        "T:" + TEXT, "B:00 FF", "T:hello world",
                        "B:01 02 03", "T:open-end", "T:after");
                check(expected.equals(new ArrayList<>(listener.messages)),
                        "message order and contents");
                System.out.println("PASS echo message ordering and UTF-8");

                ws.sendClose(WebSocket.NORMAL_CLOSURE, "")
                        .orTimeout(5, TimeUnit.SECONDS).join();
                check(listener.closed.await(5, TimeUnit.SECONDS),
                        "close response received");
                System.out.println("PASS graceful close handshake");

                echoThread.join(2000);
                check(serverError.get() == null,
                        "server failed: " + serverError.get());
                System.out.println("ALL WEBSOCKET SEND TESTS PASSED");
            } finally {
                if (ws != null && !ws.isOutputClosed()) ws.abort();
            }
        }
    }
}
~~~

### 7.2. Compiling and Running

Save as `WebSocketSendOrderDemo.java` in a writable directory using **JDK 11** (or a newer JDK compiling with Java 11 target):

~~~bash
javac --release 11 -encoding UTF-8 WebSocketSendOrderDemo.java
java WebSocketSendOrderDemo
~~~

**No dependencies outside the JDK required.** The program uses `ServerSocket`/`MessageDigest`/`Base64` to test the handshake on loopback and `java.net.http.WebSocket` as a real client.

Exact output when all assertions succeed:

~~~text
PASS ordered text/binary futures
PASS sendBinary buffer range
PASS fragmented text and binary
PASS illegal mixed fragments rejected
PASS echo message ordering and UTF-8
PASS graceful close handshake
ALL WEBSOCKET SEND TESTS PASSED
~~~

Analysis:

1. The client connects to the echo server via `buildAsync`.
2. A `thenCompose` chain sequentially sends **Unicode text**, **binary `00 FF`**, a **two-fragment text message**, and a **two-fragment binary message**.
3. Once the send futures finish, `slice`, `part1`, and `part2` all have no remaining bytes. The code **never** reads these buffers while the send futures are pending.
4. The test opens a text message `"open-"` with `last=false`. Calling `sendBinary(...)` at this point is invalid **even though the previous text send already completed**; the result future fails with `IllegalStateException`. It then continues with `sendText("end",true)` to close the text message.
5. The test sends `"after"` and awaits all six echoed messages. The listener assembles chunks via `onText`/`onBinary` and compares **both order and contents**, rather than checking only future completion.
6. `sendClose(NORMAL_CLOSURE, "")` initiates the close handshake; the client also waits for the `onClose` reply in the test, never treating send-close future completion as immediately closing both sides.

### 7.3. Security Limitations of the Test Server

This handwritten server is **strictly a learning fixture** for testing the WebSocket client:

- Limits server-sent frames to **125 bytes**, caps client-received frames at **1 MiB**, and omits full RFC 6455 validation, accumulated message limits across fragments, protocol extensions, or public server protections.
- Uses SHA-1 **solely to perform the WebSocket handshake's `Sec-WebSocket-Accept` step per RFC 6455**, **never** as an application security signature or cipher.
- No TLS, no authentication, no authorization, no origin/access checks, no rate limiting, and no multi-client support; listens on loopback only.
- Its purpose is verifying the **Java 11 client** sends masked frames and the server unmasks and echoes them. Never copy this server into production or expose its port on the Internet.
- For real projects, choose a maintained WebSocket server/framework with security and operational testing. Java's `java.net.http.WebSocket` client interoperates with standard compliant servers.

## 8. Receiving Side: Listener, Demand, and Fragment Reassembly

`WebSocket.Listener` processes data via `onText` and `onBinary`. Beyond the meaning of `last`, remember that `webSocket.request(n)` is **demand for receive method invocations**, **not** message count and not byte count. Each receive callback may deliver one chunk of a larger message.

A concise listener pattern:

~~~java
final class TextListener implements WebSocket.Listener {
    private final StringBuilder assembled = new StringBuilder();

    @Override
    public void onOpen(WebSocket socket) {
        socket.request(1);
    }

    @Override
    public CompletionStage<?> onText(WebSocket socket,
                                     CharSequence data, boolean last) {
        assembled.append(data);
        if (last) {
            String completeMessage = assembled.toString();
            assembled.setLength(0);
            // Hand completeMessage off to appropriate business logic.
        }
        socket.request(1);
        return CompletableFuture.completedFuture(null);
    }
}
~~~

This is an **illustrative class snippet**, requiring imports and having no `main`. `onText` returns a `CompletionStage` telling WebSocket when it may reclaim the delivered `CharSequence`. **Do not keep a reference to `CharSequence`/`ByteBuffer` and read it after the stage completes**; copy the content immediately or keep the stage incomplete until processing finishes per contract.

- Listener callbacks for the **same WebSocket** are invoked sequentially; callbacks across **different WebSockets** may run concurrently.
- `request(1)` is a straightforward starting point, though calling it before real processing finishes can still queue excessive work downstream.
- `onClose` and `onError` are terminal situations; manage incomplete buffers/messages and ACK-waiting futures per policy.
- `sendText`/`sendBinary` belong to the **output side**, whereas `request(n)` governs the **input side**; the two mechanisms are separate, so do not treat `request(1)` as "permitting one send".

## 9. Error Handling and Lifecycle Control

### 9.1. Exceptions and Futures

| Scenario | Behavior to Handle |
| --- | --- |
| Calling `sendText`/`sendBinary` while another text/binary op is pending. | Future can complete exceptionally with `IllegalStateException`. |
| Calling `sendBinary` when prior text message lacks `last=true`, or vice versa. | Future can complete exceptionally with `IllegalStateException`. |
| Sending text with malformed UTF-16. | Future fails with `IOException` per implementation note. |
| I/O failure or output already closed. | Future can fail with `IOException`. |
| Passing `null` as data. | API specifies `NullPointerException`. |
| Cancellation/connection abort, reconnect. | Send/receive operations can fail; design cleanup and application-level retransmission. |
| Calling `sendClose` with invalid code/reason. | `IllegalArgumentException` per contract; normal closure uses `NORMAL_CLOSURE=1000`. |

Handle asynchronously:

~~~java
CompletableFuture<WebSocket> sent =
        ws.sendText("message", true);

sent.whenComplete((socket, error) -> {
    if (error != null) {
        // Log cause without secret data,
        // close/clean up, or notify business logic per policy.
    }
});
~~~

This snippet observes the outcome; `whenComplete` **does not** turn an error into success. When calling `sent.join()` in tests/CLI tools, asynchronous exceptions are usually wrapped in `CompletionException`; inspect `getCause()`.

Do not write `exceptionally(error -> ws)` just to mask a send failure and keep issuing subsequent sends as if delivery succeeded: a message may have been partially sent or have unknown delivery status at the server.

### 9.2. Closing Output and Input

~~~java
CompletableFuture<WebSocket> closing =
        ws.sendClose(WebSocket.NORMAL_CLOSURE, "");
~~~

`sendClose` closes the **output side** after the close operation per contract, yet the input side may stay open until a Close is received from the peer, `abort()` is called, or an error occurs. Therefore, for graceful closure, usually wait for the close response/`onClose` with a timeout. Upon timeout or fatal error, `ws.abort()` abruptly closes both input and output, potentially dropping unfinished messages.

An application typically needs to:

- Stop accepting new outbound messages once closing begins.
- Finish or fail remaining pending outbound messages per policy.
- Send a Close frame with the right code; give the peer time to reply; abort after a deadline if needed.
- Clean up queues, buffers, timeouts, listener state, and associated resources.

### 9.3. Do Not Create an Unbounded Queue When the Server Is Slow

Suppose a producer emits 100,000 messages/sec while WebSocket can flush only 1,000 messages/sec. An infinitely long future chain **still retains all messages and ByteBuffers in memory**, even though each send is serialized.

Set **caps on pending message count and total bytes**, choosing an overload policy: reject early, drop by event type, block producers where safe, or persist to a managed durable queue. On UI/event loops, avoid direct blocking. Monitor **queue depth, age, send latency, failed sends, reconnect count, and ACK latency** if business logic needs server confirmation.

A `CompletableFuture` chain is a **dependency/ordering mechanism**; it does not inherently provide **rate limiting, bounded queues, semantic retries, or end-to-end flow control**.

## 10. Common Mistakes and Fixes

| Mistake | Symptom | Correct Practice |
| --- | --- | --- |
| Calling `sendText` and `sendBinary` independently without waiting for the prior op. | Race / pending `IllegalStateException`. | Chain with `thenCompose` or an ordered sender dispatcher. |
| Using `allOf` to "guarantee ordering". | Sends are initiated concurrently and can conflict. | Use `thenCompose` to start each send after the previous finishes. |
| Thinking `last=false` ends the message. | Cannot send opposite type; message remains open. | Send final fragment of the **same type** with `last=true`. |
| Interleaving binary inside text fragments or vice versa. | `IllegalStateException`. | Hold ownership of the full message until finished. |
| Thinking one send = one TCP packet or receiver callback. | Parser gets incomplete data or processes a message multiple times. | Use `last` on the receiver to assemble messages. |
| Reading/mutating `ByteBuffer` while send is pending. | Unstable payload, race, or corrupted position. | Keep buffer immutable until future completes; copy if needed. |
| Assuming `sendBinary` leaves `position` unchanged. | Next send sends empty body because `remaining == 0`. | Per Javadoc, normal completion consumes buffer up to `limit`. |
| Using `String.length()` as UTF-8 byte count of text. | Inaccurate size/limit estimation. | Encode UTF-8 when byte counts are needed. |
| Splitting text mid-surrogate pair. | Malformed UTF-16, send future fails. | Split on valid character/code-point boundaries. |
| Sharing an unsynchronized `tail` variable across threads. | Lost updates, corrupted producer order. | Use a single-owner sender or proper atomic updates. |
| Treating send future success as server commit. | Business messages lost across reconnects. | Build ACKs/message IDs and retry/dedupe as required. |
| Blocking with `join()` on event-loop/UI threads. | App freezes on slow networks. | Chain non-blockingly; wait only at permitted boundaries. |
| Calling `sendClose` and assuming input is closed. | Resource/lifecycle mismatch. | Wait for `onClose`/timeout, abort if needed. |
| Using `ws://` for sensitive info over the Internet. | No TLS transport protection. | Use `wss://`, verify TLS and endpoint origin. |
| Using raw echo test server in production. | Lacks security/limits/validation. | Choose a standard, maintained server framework. |
| Unconditionally retrying after `IOException`/timeout. | May duplicate side-effecting messages. | Use ACKs, idempotency/message IDs, and error classification. |

## 11. Self-Assessment Questions

**1.** What does `sendText("hello", true)` return?

**Answer:** `CompletableFuture<WebSocket>`. The future completes when the client-side send operation succeeds/fails, not when an ACK arrives from the server.

**2.** `sendText("A",false)`'s future has completed. Can you immediately call `sendBinary(...,true)`?

**Answer:** Not yet. The **logical text message** is still unfinished because `last=false`. You must continue with `sendText(...,true)` to finish it before switching types.

**3.** Should you use `thenCompose` or `allOf` to send text and then binary in order?

**Answer:** `thenCompose`. `allOf` does not enforce send initiation order.

**4.** Given `ByteBuffer.wrap(new byte[]{1,2,3,4})` with `position=1` and `limit=3`, which bytes will `sendBinary` send?

**Answer:** `02 03` (the two bytes at indices 1 and 2). After normal future completion, the buffer has no remaining bytes.

**5.** Why should you not modify a `ByteBuffer`'s backing array while a send is pending?

**Answer:** The buffer references memory still being read for transmission; mutations cause races and unintended payloads. Keep it stable or copy beforehand.

**6.** If text contains an unpaired surrogate, what happens when calling `sendText`?

**Answer:** That is malformed UTF-16. The Java WebSocket implementation notes in the Javadoc that the future may fail with `IOException`.

**7.** Listener `onText` receives `last=false`; is a complete text message ready yet?

**Answer:** Not yet. You must accumulate subsequent callbacks until `last=true` to obtain the full logical message.

**8.** Does `ws.request(1)` permit sending one message?

**Answer:** No. It is demand for **one receive callback invocation** (`onText`/`onBinary`/`onPing`/`onPong`/`onClose`) on input, not outbound send control.

**9.** Does `sendClose(1000,"")` completion mean the WebSocket is closed on both sides?

**Answer:** Not necessarily. `sendClose` initiates closing output; input can stay open until Close is received or `abort`/error occurs.

**10.** Two producers concurrently call `sendText` on one WebSocket without a sender coordinator; is ordering guaranteed by enqueue time?

**Answer:** No. You need an application-designed ownership/queue/thread-safe sequencing mechanism; concurrent calls can directly hit pending send failures.

**11.** Does `sendText` completion mean the message was written to the server's database?

**Answer:** No. If business logic requires that, the server must send an ACK and the client must track message IDs, timeouts, and retries/dedupe.

**12.** What is the true purpose of `last`?

**Answer:** Marking when a send or callback **completes a logical message**, not promising "one call per TCP packet" or acting as a timeout.

## 12. Completion Checklist

- [ ] Use the standard `java.net.http.WebSocket` API (Since 11), created via `HttpClient.newWebSocketBuilder()`.
- [ ] Distinguish `sendText(CharSequence, last)` and `sendBinary(ByteBuffer, last)`.
- [ ] Serialize send operations using `thenCompose` or a single-owner sender to avoid pending races.
- [ ] Keep text/binary type consistent until the final `last=true` fragment.
- [ ] Never access/modify a `ByteBuffer` before the send future completes; recognize the buffer has no remaining bytes on success.
- [ ] Use valid `String`s and split text at code-point boundaries; stay aware of UTF-16 vs. UTF-8.
- [ ] Use listener `onText`/`onBinary(...,last)` to assemble received messages.
- [ ] Know that `request(n)` belongs to **receiving**, not sending.
- [ ] Handle `IllegalStateException`, `IOException`, close, abort, and future errors.
- [ ] Bound outbound queues and separate send-completion from application ACKs.
- [ ] Use `wss://` + proper TLS for real data; restrict `ws://127.0.0.1` to loopback tests.
- [ ] Run `WebSocketSendOrderDemo.java` with `javac --release 11`, verifying all 6 PASS groups.

## Official Documentation

1. [Java SE 11 — WebSocket: sendText/sendBinary, future, pending, last, close, request](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/WebSocket.html)
2. [Java SE 11 — WebSocket.Listener: onText/onBinary and last, receive demand](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/WebSocket.Listener.html)
3. [Java SE 11 — WebSocket.Builder: buildAsync, connectTimeout](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/WebSocket.Builder.html)
4. [Java SE 11 — HttpClient: newWebSocketBuilder](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.html)
5. [Java SE 11 — CompletableFuture: thenCompose, completion, exceptionally](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/concurrent/CompletableFuture.html)
6. [Java SE 11 — ByteBuffer: position/limit/remaining/duplicate/slice](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/ByteBuffer.html)
7. [RFC 6455 — The WebSocket Protocol: message fragmentation, masking, control, handshake](https://www.rfc-editor.org/rfc/rfc6455.html)
8. [Java SE 26 — WebSocket: cross-checking API still supported](https://docs.oracle.com/en/java/javase/26/docs/api/java.net.http/java/net/http/WebSocket.html)
