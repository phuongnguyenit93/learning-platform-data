# WebSocket Client in java.net.http (Java 11+)

## 1. Concept and Role of WebSocket in Java 11

**WebSocket** is a protocol that maintains a bidirectional connection between a client and a server. After performing an **opening handshake** over HTTP, both sides exchange **WebSocket frames/messages** without needing to create a new HTTP request/response for each message. It is well suited for chat, real-time status, continuously updating dashboards, or applications that need to receive server-initiated data.

Starting in **Java 11**, the standard `java.net.http` module includes a built-in **WebSocket client** API:

- `java.net.http.HttpClient`: creates an HTTP client and shared configuration.
- `java.net.http.WebSocket.Builder`: configures and establishes a WebSocket connection.
- `java.net.http.WebSocket`: sends messages, controls receiving, and closes the connection.
- `java.net.http.WebSocket.Listener`: receives notifications for connection open, text, binary, ping/pong, close, and errors.

This API remains supported on modern JDKs. **The JDK provides a WebSocket client, not a full WebSocket server in `java.net.http`.** The loopback server in the test program in Section 7 is a minimal model for verifying the protocol, not a library for deploying a production server.

**Distinction:** `HttpClient.send(HttpRequest, BodyHandler)` handles a single HTTP request/response; WebSocket uses `HttpClient.newWebSocketBuilder().buildAsync(uri, listener)` to create a persistent connection, then communicates via `sendText`, `sendBinary`, and callbacks. After the handshake, messages are not represented as repeated `HttpResponse<String>` objects.

## 2. URI, Handshake, and Connection Flow

### 2.1. Using the Right URI

WebSocket addresses typically start with:

- `ws://host/path`: WebSocket connection **without TLS**, suitable for loopback or private test environments.
- `wss://host/path`: WebSocket **over TLS**; should be used when transmitting data over untrusted networks or when sensitive information is involved.

`wss` differs from `https` in terms of API usage: `buildAsync` takes a WebSocket URI rather than using `HttpRequest` like regular HTTP. In production, validate host, scheme, certificates, and relevant proxy/SSL rules.

### 2.2. How Does the Opening Handshake Work?

With traditional WebSocket over HTTP/1.1, the client sends an Upgrade request, for example (abbreviated):

```http
GET /echo HTTP/1.1
Host: example.com
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Key: <client-generated value>
Sec-WebSocket-Version: 13
```

The server accepts with `101 Switching Protocols` and a valid `Sec-WebSocket-Accept`:

```http
HTTP/1.1 101 Switching Protocols
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Accept: <handshake verification value>
```

**Do not manually assemble or set required WebSocket handshake headers** when using `WebSocket.Builder`: the Java client handles this. `Builder.header(name,value)` is only for **allowed additional headers**, and headers mandated by the WebSocket Protocol are invalid if added manually.

On an actual WebSocket connection, data consists of **frames**, not simply newline-terminated lines of text. Client→server frames are masked per the protocol; the Java WebSocket client handles framing and masking automatically.

Basic flow:

```text
HttpClient.newHttpClient()
          │
          ▼
newWebSocketBuilder()
    ├─ connectTimeout(...)
    ├─ header(...)         (if needed)
    └─ subprotocols(...)   (if supported by the server)
          │
          ▼
buildAsync(wsUri, listener)
          │
          ├─ failure: CompletableFuture completes exceptionally
          └─ success: WebSocket + onOpen
                          │
                          ├─ sendText/sendBinary/sendPing
                          ├─ onText/onBinary/onPing/onPong
                          │   + request(n) to receive more
                          └─ sendClose / onClose or abort on error
```

## 3. Creating a WebSocket Client with HttpClient.newWebSocketBuilder()

Common snippet on Java 11:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.WebSocket;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;

HttpClient httpClient = HttpClient.newHttpClient();
WebSocket.Listener listener = new WebSocket.Listener() { };

CompletableFuture<WebSocket> future = httpClient.newWebSocketBuilder()
        .connectTimeout(Duration.ofSeconds(5))
        .buildAsync(URI.create("wss://example.com/socket"), listener);
```

The snippet above is a **syntax illustration**; `example.com` is not asserted to host a WebSocket endpoint and it is **not a standalone runnable example**. The complete program in Section 7 connects to a **self-hosted loopback server** and requires no Internet access.

### 3.1. Why Does buildAsync Return a CompletableFuture?

`buildAsync(uri, listener)` initiates the connection process and returns:

```java
CompletableFuture<WebSocket>
```

When you first receive the future, **the handshake may not have succeeded yet**. Only when the future completes normally do you have a connected `WebSocket`. For synchronous caller-layer code, you can wait with a time limit:

```java
WebSocket socket = future.get(5, TimeUnit.SECONDS);
```

This snippet requires importing `TimeUnit` and handling `InterruptedException`, `ExecutionException`, and `TimeoutException`. For asynchronous applications, prefer `thenCompose`/`whenComplete` instead of blocking a thread with `get()`.

`WebSocket.Builder.connectTimeout(Duration)` limits the time for **establishing the connection/handshake**. It is **not an idle timeout for the entire WebSocket connection after opening**. In production, design a dedicated heartbeat/receive timeout or watchdog if you need to detect silent connections.

### 3.2. Headers and Subprotocols

```java
WebSocket.Builder builder = httpClient.newWebSocketBuilder()
        .connectTimeout(Duration.ofSeconds(5))
        .header("X-Request-Id", "req-42")
        .subprotocols("chat.v2", "chat.v1");
```

`header(...)` adds headers to the HTTP opening handshake, but **you must not manually specify `Sec-WebSocket-Key`, `Sec-WebSocket-Version`, `Upgrade`, etc.** as arbitrary headers. Do not log tokens or secrets. With `wss` and authentication, consider token policies, TLS, and where the server expects credentials.

`subprotocols(...)` sends application protocol identifiers in order of preference. Use this only when the server supports one or more of those subprotocols. After connecting:

```java
String selectedProtocol = socket.getSubprotocol();
```

If no subprotocol was selected, the result is the empty string `""`. Selecting a subprotocol is meaningful only if both sides agree on message structure; it does not automatically compress, encrypt business data, or authenticate users.

**Builder is not safe for concurrent modification by multiple threads without synchronization.** You can reuse a single `HttpClient`, but you should create a new builder for each connection attempt and keep configuration appropriately scoped.

## 4. Receiving Events with WebSocket.Listener

`WebSocket.Listener` defines the following callbacks:

| Callback | When It Occurs | Key Points to Remember |
| --- | --- | --- |
| `onOpen(WebSocket)` | Connection is opened | Call `webSocket.request(1)` or a positive number to allow receiving |
| `onText(WebSocket, CharSequence, boolean last)` | A text fragment is received | Accumulate fragments until `last == true`; request more |
| `onBinary(WebSocket, ByteBuffer, boolean last)` | A binary fragment is received | Read the `position..limit` region; accumulate until `last`; request more |
| `onPing(WebSocket, ByteBuffer)` | Ping is received | Client sends Pong automatically; usually no need to send another Pong |
| `onPong(WebSocket, ByteBuffer)` | Pong is received | Can be combined with a heartbeat to monitor responses |
| `onClose(WebSocket, int code, String reason)` | Close frame is received | Terminal event; the input side is closed |
| `onError(WebSocket, Throwable)` | Connection or callback error | Terminal event; record the error and stop using the connection |

### 4.1. request(n) Grants Callback Invocations, Not Message Count

**The most common mistake:** a new WebSocket connection starts with a receive demand counter of **0**. Java invokes data-receiving callbacks only when demand exists. `webSocket.request(n)` grants permission for up to **n receive callback invocations** (`onText`, `onBinary`, `onPing`, `onPong`, `onClose`), **not n complete messages**.

`onOpen` and `onError` do not consume demand. For text/binary, a single message may be split across **multiple callbacks**. If you call `request(1)` only on open and forget to replenish demand, receiving can stall after the first fragment.

Simple pattern:

```java
@Override
public void onOpen(WebSocket ws) {
    ws.request(1);
}

@Override
public CompletionStage<?> onText(WebSocket ws,
                                 CharSequence data, boolean last) {
    // Process data and last here.
    ws.request(1);
    return CompletableFuture.completedFuture(null);
}
```

This is a **snippet inside a class implementing `WebSocket.Listener`**; you must import `CompletionStage` and `CompletableFuture`. Calling `request(0)` or a negative number throws `IllegalArgumentException`. Avoid calling `request(Long.MAX_VALUE)` just to bypass backpressure design if your application cannot handle unbounded incoming volume.

### 4.2. Assembling Fragments Properly

`last == false` means **the message has not ended yet**; `last == true` means this is the **final fragment of the message**.

Example (snippet inside a listener):

```java
private final StringBuilder partialText = new StringBuilder();

@Override
public CompletionStage<?> onText(WebSocket ws,
                                 CharSequence piece, boolean last) {
    partialText.append(piece);
    if (last) {
        String complete = partialText.toString();
        partialText.setLength(0);
        processMessage(complete); // Application-defined business method.
    }
    ws.request(1);
    return CompletableFuture.completedFuture(null);
}
```

Do not assume every `onText` invocation corresponds to **one complete message**. Similarly for `onBinary`: accumulate bytes from `ByteBuffer` until `last == true` before decoding or handing off to a message-level protocol parser as needed.

The `CharSequence` and `ByteBuffer` passed to Listener are **only guaranteed valid until the returned `CompletionStage` completes**. If asynchronous processing is needed afterward, **copy the data** appropriately. Do not retain a reference to a mutable buffer and use it after the client is allowed to reclaim or reuse it.

### 4.3. Callback CompletionStage vs. request(n)

`onText`, `onBinary`, `onPing`, `onPong`, and `onClose` return a `CompletionStage<?>`. It signals **when the listener has finished using the delivered data** and the WebSocket implementation can reclaim it. `request(n)` controls **how many subsequent callbacks may be delivered**. The two mechanisms are **not synonymous**.

You may return `null` to indicate immediate completion per the Javadoc, though returning `CompletableFuture.completedFuture(null)` makes the intent explicit. In real callbacks, do not block indefinitely, because slow processing can stall the receiving pipeline.

The Javadoc guarantees that callbacks associated with the **same WebSocket** are invoked sequentially and non-reentrantly. However, if the same Listener instance is attached to **multiple connections**, callbacks from different connections can run concurrently: state must be isolated per connection or synchronized properly.

## 5. Sending Text, Binary, Ping/Pong, and Closing the Connection

### 5.1. sendText(data, last)

```java
webSocket.sendText("Hello, ", false)
        .thenCompose(ws -> ws.sendText("world!", true))
        .join();
```

The snippet above uses an already connected `webSocket` variable. The two calls send **one fragmented text message**: `false` indicates the message is not finished, and `true` indicates the final part. Use `thenCompose` to wait for the previous operation to complete before starting the next; do not race two pending text or binary sends.

Each send method returns a `CompletableFuture<WebSocket>`. **Normal completion of the future means the send operation has finished on the client side**; it **does not mean the server has processed the business logic or acknowledged the message**. If confirmation is required, implement an application-level ACK.

`sendText` accepts a `CharSequence`. Do not mutate a mutable character sequence while the send future is still pending. Java encodes text as UTF-8 according to the WebSocket protocol.

### 5.2. sendBinary(ByteBuffer, last)

```java
ByteBuffer payload = ByteBuffer.wrap(new byte[] {1, 2, 3});
webSocket.sendBinary(payload, true).join();
```

Only the bytes from `payload.position()` up to `payload.limit()` are sent. After the future completes normally, the input `ByteBuffer` has all of its remaining bytes consumed. **Do not read or modify the buffer while the send operation is incomplete.**

You can send multiple binary fragments with `last == false` and finish with `true`, but do not interleave invalid text/binary calls that violate the open message state.

### 5.3. Ping, Pong, and Heartbeat

```java
webSocket.sendPing(ByteBuffer.wrap(new byte[] {42})).join();
```

Ping/Pong payload is at most **125 bytes** per the WebSocket Protocol. Completion of the `sendPing` future means **the Ping has been sent**, not that a Pong has been received. To measure liveness, use `onPong` to track responses with a dedicated timeout.

The Java WebSocket client **automatically sends a corresponding Pong when it receives a Ping**, so you usually **do not need to call `sendPong` manually inside `onPing`**. The listener can still observe the Ping (and remember to call `request(1)` to keep receiving).

### 5.4. Graceful Close with sendClose and Abrupt Close with abort

```java
webSocket.sendClose(WebSocket.NORMAL_CLOSURE, "").join();
```

`WebSocket.NORMAL_CLOSURE == 1000`. `sendClose` sends a Close frame and **closes the output side** of the WebSocket; the input side **may remain open** until a Close response is received, an error occurs, or `abort()` is called.

In `Listener.onClose`, you receive the peer's status code and reason; this is the final callback on the input side. The Java client handles reciprocal Close frames per the protocol as appropriate. **Do not unconditionally call `sendClose` a second time from every `onClose`.**

`sendClose` is not suitable for immediately canceling all pending I/O. When a connection is stuck or broken, use `webSocket.abort()` to close both input and output abruptly. It is useful for error cleanup, **not for normal shutdown every time**.

Valid close codes are restricted; for example, `1006` is used to describe abnormal closure and **must not be sent** via `sendClose`. The reason string sent must have a UTF-8 representation of at most **123 bytes**. For normal closure, use the `NORMAL_CLOSURE` constant and an empty reason.

`isInputClosed()` and `isOutputClosed()` report the two directional states **separately**, not a single "fully closed" flag.

## 6. Error Rules and Connection States

### 6.1. Opening Handshake Errors

The future returned by `buildAsync(...)` can complete exceptionally because:

- The server rejects the upgrade or returns an invalid handshake response, which can cause a `WebSocketHandshakeException`.
- DNS, connection, TLS, proxy, or I/O failure (`IOException` or related cause).
- Connection exceeds `connectTimeout` (`HttpTimeoutException`).
- Invalid URI, header, subprotocol, or builder argument.

When using `future.get()`, connection errors usually appear via `ExecutionException.getCause()`; with `join()` they are typically wrapped in `CompletionException`. Example extracting the cause:

```java
try {
    WebSocket ws = httpClient.newWebSocketBuilder()
            .connectTimeout(Duration.ofSeconds(5))
            .buildAsync(uri, listener)
            .get(8, TimeUnit.SECONDS);
} catch (ExecutionException ex) {
    Throwable cause = ex.getCause();
    if (cause instanceof WebSocketHandshakeException) {
        HttpResponse<?> rejected =
                ((WebSocketHandshakeException) cause).getResponse();
        // Inspect status/headers if the response is available.
    }
    throw ex;
}
```

This is a **code snippet**, not a standalone program; you must import `ExecutionException`, `WebSocketHandshakeException`, `HttpResponse`, and declare the appropriate variables. Do not log raw headers containing tokens/credentials. `getResponse()` is mainly useful for diagnosing why the server rejected the handshake.

### 6.2. Post-Connection Errors

If the WebSocket encounters an error, `onError(WebSocket, Throwable)` is called. It is a lifecycle-terminating signal per the Java API; by the time the callback begins, both input and output are closed. You should report the error to application logic, fail pending tasks, and release state.

In addition to `onError`, each `sendText`/`sendBinary`/`sendClose` also has a future that **completes exceptionally**. Do not ignore failed futures or block indefinitely on `join()`. A failed send request does not always prove the server never saw any bytes; for critical operations, use application-level ACKs and deduplication.

### 6.3. No Automatic Reconnect

The WebSocket client API **does not automatically restore sessions, re-establish subscriptions, or resend lost messages** after a connection drops. If reconnection is needed:

- Create a new connection using `newWebSocketBuilder().buildAsync(...)`.
- Limit retry attempts, use backoff/jitter, deadlines, and cancellation support.
- Re-authenticate and re-establish subprotocols or business subscriptions.
- Implement your own sequence ID/ACK/replay mechanism to handle lost or duplicate messages.
- Guard state when multiple connections replace one another; prevent two sockets from processing the same task simultaneously.

Do not "retry forever" on a connection rejected during handshake or blocked by authentication without distinguishing the cause.

## 7. Runnable Java 11 Program: WebSocket Client and Experimental Loopback Server

To test thoroughly **without Internet access**, this example uses a `ServerSocket` on `127.0.0.1` as a **minimal experimental WebSocket server** supporting only the handshake and small frames needed for the exercise. The client still uses the **standard Java 11 `java.net.http.WebSocket` API**. The server sends the proper RFC 6455 `101 Switching Protocols` and `Sec-WebSocket-Accept`, reads masked frames from the client, and sends **unmasked** frames per server rules.

**What the test verifies:**

1. `HttpClient.newWebSocketBuilder().buildAsync` completes the handshake.
2. The client sends **a fragmented text message** using `sendText("hello ", false)` followed by `sendText("server", true)`.
3. The server receives the full `hello server` and sends back **text fragments** `Xin ` + `chào Java 11`.
4. The client assembles the text properly until `last == true`.
5. The server sends a Ping; the client receives the `onPing` callback and **automatically sends a Pong**.
6. The server sends binary `{1,2,3}`; the client receives `onBinary`.
7. The client calls `sendClose(1000, "")`; the server replies with Close, the client receives `onClose(1000, ...)`, and both directions are closed.

**Note:** the server is written only to test small frames with payload `≤125` bytes; it does not handle arbitrary sizes, frame types, extensions, or timeouts like a production server. **Do not use this server class as a real production WebSocket server.**

Create the file **`WebSocketClientDemo.java`**:

```java
import java.io.ByteArrayOutputStream;
import java.io.EOFException;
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
import java.util.concurrent.atomic.AtomicInteger;

public class WebSocketClientDemo {
    static class ClientListener implements WebSocket.Listener {
        final CompletableFuture<String> text = new CompletableFuture<>();
        final CompletableFuture<String> binary = new CompletableFuture<>();
        final CompletableFuture<Integer> closed = new CompletableFuture<>();
        final AtomicInteger pings = new AtomicInteger();
        final StringBuilder textParts = new StringBuilder();
        final ByteArrayOutputStream binaryParts = new ByteArrayOutputStream();

        @Override public void onOpen(WebSocket ws) {
            ws.request(1);
        }
        @Override public CompletionStage<?> onText(WebSocket ws,
                CharSequence fragment, boolean last) {
            textParts.append(fragment);
            if (last) {
                text.complete(textParts.toString());
                textParts.setLength(0);
            }
            ws.request(1);
            return CompletableFuture.completedFuture(null);
        }
        @Override public CompletionStage<?> onBinary(WebSocket ws,
                ByteBuffer part, boolean last) {
            byte[] bytes = new byte[part.remaining()];
            part.get(bytes);
            binaryParts.write(bytes, 0, bytes.length);
            if (last) {
                binary.complete(Arrays.toString(binaryParts.toByteArray()));
                binaryParts.reset();
            }
            ws.request(1);
            return CompletableFuture.completedFuture(null);
        }
        @Override public CompletionStage<?> onPing(
                WebSocket ws, ByteBuffer message) {
            pings.incrementAndGet();
            ws.request(1);
            return CompletableFuture.completedFuture(null);
        }
        @Override public CompletionStage<?> onClose(WebSocket ws,
                int statusCode, String reason) {
            closed.complete(statusCode);
            return CompletableFuture.completedFuture(null);
        }
        @Override public void onError(WebSocket ws, Throwable error) {
            text.completeExceptionally(error);
            binary.completeExceptionally(error);
            closed.completeExceptionally(error);
        }
    }

    static class Frame {
        final int opcode;
        final boolean fin;
        final byte[] data;
        Frame(int opcode, boolean fin, byte[] data) {
            this.opcode = opcode;
            this.fin = fin;
            this.data = data;
        }
    }
    static class ServerResult {
        final String received;
        final boolean gotPong;
        final int closeCode;
        ServerResult(String r, boolean p, int c) {
            received = r;
            gotPong = p;
            closeCode = c;
        }
    }

    private static byte[] exact(InputStream in, int count) throws Exception {
        byte[] bytes = in.readNBytes(count);
        if (bytes.length != count) {
            throw new EOFException("Incomplete WebSocket frame");
        }
        return bytes;
    }

    private static Frame readMasked(InputStream in) throws Exception {
        int b1 = in.read(), b2 = in.read();
        if (b1 < 0 || b2 < 0) throw new EOFException("No frame");
        int size = b2 & 0x7f;
        if ((b2 & 0x80) == 0 || size > 125) {
            throw new IllegalStateException(
                    "This demo expects masked small frames");
        }
        byte[] mask = exact(in, 4);
        byte[] data = exact(in, size);
        for (int i = 0; i < data.length; i++) {
            data[i] ^= mask[i & 3];
        }
        return new Frame(b1 & 15, (b1 & 0x80) != 0, data);
    }

    private static void send(OutputStream out, int opcode,
            boolean fin, byte[] data) throws Exception {
        if (data.length > 125) {
            throw new IllegalArgumentException("small demo frame");
        }
        out.write((fin ? 0x80 : 0) | opcode);
        out.write(data.length);
        out.write(data);
        out.flush();
    }

    private static ServerResult runServer(
            ServerSocket server) throws Exception {
        try (Socket socket = server.accept()) {
            socket.setSoTimeout(5000);
            InputStream in = socket.getInputStream();
            OutputStream out = socket.getOutputStream();

            ByteArrayOutputStream headers = new ByteArrayOutputStream();
            int end = 0;
            while (end != 0x0D0A0D0A) {
                int next = in.read();
                if (next == -1 || headers.size() >= 8192) {
                    throw new EOFException("Handshake incomplete");
                }
                headers.write(next);
                end = (end << 8) | next;
            }
            String opening = new String(
                    headers.toByteArray(), StandardCharsets.US_ASCII);
            String key = null;
            for (String line : opening.split("\r\n")) {
                if (line.toLowerCase(java.util.Locale.ROOT)
                        .startsWith("sec-websocket-key:")) {
                    key = line.substring(line.indexOf(':') + 1).trim();
                }
            }
            if (key == null || !opening.startsWith("GET /echo ")) {
                throw new IllegalStateException("Invalid opening handshake");
            }

            byte[] digest = MessageDigest.getInstance("SHA-1")
                    .digest((key + "258EAFA5-E914-47DA-95CA-C5AB0DC85B11")
                            .getBytes(StandardCharsets.US_ASCII));
            String accept = Base64.getEncoder().encodeToString(digest);
            String response = "HTTP/1.1 101 Switching Protocols\r\n"
                    + "Upgrade: websocket\r\nConnection: Upgrade\r\n"
                    + "Sec-WebSocket-Accept: " + accept + "\r\n\r\n";
            out.write(response.getBytes(StandardCharsets.US_ASCII));
            out.flush();

            Frame first = readMasked(in);
            Frame second = readMasked(in);
            if (first.opcode != 1 || first.fin || second.opcode != 0
                    || !second.fin) {
                throw new IllegalStateException("Expected fragmented text");
            }
            ByteArrayOutputStream received = new ByteArrayOutputStream();
            received.write(first.data);
            received.write(second.data);
            String clientText = received.toString(
                    StandardCharsets.UTF_8.name());
            if (!clientText.equals("hello server")) {
                throw new IllegalStateException("Unexpected client message");
            }

            send(out, 1, false, "Xin ".getBytes(StandardCharsets.UTF_8));
            send(out, 0, true, "chào Java 11"
                    .getBytes(StandardCharsets.UTF_8));
            send(out, 9, true, new byte[] {42});
            Frame pong = readMasked(in);
            if (pong.opcode != 10
                    || !Arrays.equals(pong.data, new byte[] {42})) {
                throw new IllegalStateException("Automatic Pong not received");
            }
            send(out, 2, true, new byte[] {1, 2, 3});

            Frame close = readMasked(in);
            if (close.opcode != 8 || close.data.length < 2) {
                throw new IllegalStateException("Close frame missing");
            }
            int code = ((close.data[0] & 0xff) << 8)
                    | (close.data[1] & 0xff);
            send(out, 8, true, new byte[] {(byte) 3, (byte) 232});
            return new ServerResult(clientText, true, code);
        }
    }

    public static void main(String[] args) throws Exception {
        try (ServerSocket server = new ServerSocket(0, 1,
                InetAddress.getByName("127.0.0.1"))) {
            server.setSoTimeout(5000);
            ExecutorService pool = Executors.newSingleThreadExecutor();
            WebSocket ws = null;
            try {
                Future<ServerResult> serverRun =
                        pool.submit(() -> runServer(server));
                ClientListener listener = new ClientListener();
                URI uri = URI.create("ws://127.0.0.1:"
                        + server.getLocalPort() + "/echo");
                ws = HttpClient.newHttpClient()
                        .newWebSocketBuilder()
                        .connectTimeout(Duration.ofSeconds(5))
                        .buildAsync(uri, listener)
                        .get(5, TimeUnit.SECONDS);

                ws.sendText("hello ", false).get(5, TimeUnit.SECONDS);
                ws.sendText("server", true).get(5, TimeUnit.SECONDS);
                String received =
                        listener.text.get(5, TimeUnit.SECONDS);
                String receivedBinary =
                        listener.binary.get(5, TimeUnit.SECONDS);
                ws.sendClose(WebSocket.NORMAL_CLOSURE, "")
                        .get(5, TimeUnit.SECONDS);
                int code = listener.closed.get(5, TimeUnit.SECONDS);
                ServerResult sr = serverRun.get(5, TimeUnit.SECONDS);

                if (!received.equals("Xin chào Java 11")
                        || !receivedBinary.equals("[1, 2, 3]")
                        || !sr.received.equals("hello server")
                        || !sr.gotPong || listener.pings.get() != 1
                        || code != 1000 || sr.closeCode != 1000
                        || !ws.isInputClosed() || !ws.isOutputClosed()) {
                    throw new AssertionError("WebSocket test failed");
                }
                System.out.println("client connected = true");
                System.out.println("server received = " + sr.received);
                System.out.println("client text = " + received);
                System.out.println("client binary = " + receivedBinary);
                System.out.println("ping callbacks = " + listener.pings.get());
                System.out.println("automatic pong = " + sr.gotPong);
                System.out.println("close code = " + code);
                System.out.println("input/output closed = "
                        + ws.isInputClosed() + "/" + ws.isOutputClosed());
                System.out.println("ALL CHECKS PASSED");
            } finally {
                if (ws != null
                        && (!ws.isInputClosed() || !ws.isOutputClosed())) {
                    ws.abort();
                }
                server.close();
                pool.shutdownNow();
                pool.awaitTermination(5, TimeUnit.SECONDS);
            }
        }
    }
}
```

**Compile and run:** save the file in any directory with JDK 11 or later; no external libraries, proxy, or Internet server required.

```bash
javac --release 11 WebSocketClientDemo.java
java WebSocketClientDemo
```

**Output verified by actual compilation and execution:**

```text
client connected = true
server received = hello server
client text = Xin chào Java 11
client binary = [1, 2, 3]
ping callbacks = 1
automatic pong = true
close code = 1000
input/output closed = true/true
ALL CHECKS PASSED
```

### Test Explanation

- `client connected = true`: the future from `buildAsync` completed normally, meaning the handshake was accepted by the client.
- `server received = hello server`: two `sendText` calls with `last=false/true` produced a single text message. The server checks the text opcode on the first frame and the continuation opcode on the next frame.
- `client text = Xin chào Java 11`: the server sent two text frames, and the Listener assembled fragments and completed when `last == true`. The number of `onText` calls may vary depending on how the implementation reads/assembles data; the test only checks the final message.
- `client binary = [1, 2, 3]`: `onBinary` reads only the remaining portion of the `ByteBuffer` and completes the message when `last == true`.
- `ping callbacks = 1` and `automatic pong = true`: the server sent a one-byte Ping, the client received the callback, and the Java client returned the corresponding Pong **without needing a manual `sendPong` call**.
- `close code = 1000` and `input/output closed = true/true`: the client sent Close 1000, the server replied with Close 1000, the Listener received the close event, and both sides of the client closed.
- `ALL CHECKS PASSED`: all assertions and timed futures succeeded.

**Test server limitations:** the frame reader only supports small payloads, masked client frames, and the exact operation flow of this exercise. Real WebSocket traffic involves extended length fields, various extensions, multiple concurrent clients, and other RFC 6455 constraints. Use a maintained server framework when building production systems; do not use this test server directly.

## 8. Real-World Data Handling and Performance Considerations

### 8.1. Limit Size, Do Not Accumulate Unboundedly

The example uses `StringBuilder` and `ByteArrayOutputStream` to illustrate fragments. In a real application, a server might send huge or unbounded messages. Before appending, check total byte/character count against a policy; if the limit is exceeded, report an error and close/abort the connection appropriately.

`request(n)` helps control the number of callbacks delivered, but **does not replace message size limits**, processing queue limits, and timeouts.

### 8.2. Do Not Block in the Listener

If `onText` performs slow database queries, synchronous network calls, or heavy CPU work, receiving throughput will suffer. You can copy the payload and hand it off to a bounded executor/queue while controlling demand appropriately. Do not call `webSocket.request(1)` unboundedly while the queue is overloaded, as that defeats the purpose of backpressure.

Keep `StringBuilder` state per WebSocket. If an application shares a single Listener across multiple connections, manage a separate state map or create a new listener per connection.

### 8.3. Authentication, TLS, and Sensitive Data

- Prefer `wss://` when tokens, personal data, or untrusted networks are involved.
- Do not disable certificate checks just to make a connection succeed.
- Do not manually add forbidden WebSocket protocol headers via `Builder.header`.
- Validate URIs obtained from configuration/users against an allowlist, host, and scheme to prevent connecting to unauthorized targets.
- Send tokens only to trusted endpoints; do not print tokens or secret contents in logs/exceptions.
- Evaluate proxies, certificates, and authentication mechanisms from `HttpClient` along with server requirements.
- Select a subprotocol solely based on the mutual contract; a successful handshake does not prove the user is authenticated or the data is valid.

### 8.4. Connection Loss, Reconnect, and Message Idempotency

Sending messages over WebSocket is asynchronous. If a send future completes and then the connection drops before receiving a server ACK, you cannot conclude whether the business operation was processed or not. For payments, writes, or operations requiring exactly-once semantics, the application protocol needs message IDs, ACKs, deduplication, or status-query mechanisms.

Do not blindly resend all pending messages after reconnecting; if the server already received them, doing so can cause duplicate side effects.

## 9. Common Errors Reference Table

| Issue | Common Cause | Resolution |
| --- | --- | --- |
| `buildAsync` fails when given URL | Wrongly using `http://`/`https://`, non-WebSocket server, TLS/handshake error | Use `ws://` or `wss://` URI; check endpoint and exception cause |
| Server returns 404/400 on handshake | Incorrect path, headers, or authentication | Inspect `WebSocketHandshakeException.getResponse()` when available |
| Connection opens but text callback never runs | Forgot `request(1)` after `onOpen` or after the first callback | Supply proper demand for each receive step |
| Received text is incomplete/split | Treating every `onText` as a complete message | Accumulate fragments until `last == true` |
| `sendText` future fails with `IllegalStateException` | Another text/binary send is pending or unfinished fragments were mixed | Wait for the previous future; chain with `thenCompose` |
| Expected Pong is not received | Only waited for `sendPing` future without monitoring `onPong` | Record Pong and apply a separate timeout |
| Ping replies with duplicate Pong | Manually calling `sendPong` in `onPing` when client already auto-replies | Usually no manual `sendPong` is needed |
| `sendClose` finished but input stays open | `sendClose` only closes the output side | Wait for `onClose` or `abort` on timeout |
| Attempting `sendClose(1006, ...)` | Code 1006 must not be sent on the wire per the protocol | Use `NORMAL_CLOSURE` or a valid close code |
| App keeps waiting after exception | Failing to complete business futures inside `onError` | Record error, close connection, notify waiters |
| Stream fails to resume after drop | No automatic reconnect or session resume | Build reconnect policy and application state sync |
| Received buffer used after callback | WebSocket may reclaim backing memory after `CompletionStage` | Copy bytes if processing asynchronously |
| OOM when receiving large messages | Appending payloads unboundedly | Limit size, flow demand, queue, and timeouts |
| Sharing the same builder across threads | `WebSocket.Builder` is not thread-safe | Create separate builders or synchronize externally |
| Confusing WebSocket client with WebSocket server | `java.net.http` does not provide a general-purpose WebSocket server | Use a suitable server framework |

## 10. Questions and Exercises

**1.** Why does `HttpClient.newHttpClient().newWebSocketBuilder().buildAsync(...)` return `CompletableFuture<WebSocket>` instead of returning `WebSocket` immediately?  
**Answer:** Because connection establishment and the opening handshake happen asynchronously; the future can fail or succeed later.

**2.** What happens if `Listener.onOpen` does not call `request(1)`?  
**Answer:** Initial demand is `0`; without granting demand, the client will not invoke receive callbacks. Note that the *default implementation* of `onOpen` calls `request(1)` automatically; however, when **overriding** without calling `super`/`request`, you must request explicitly.

**3.** Does `request(1)` mean "receive exactly one text message"?  
**Answer:** No. It grants one receive callback invocation. A single message may be split across multiple callbacks with `last=false` followed by `last=true`.

**4.** How do you send a `"Hello world"` message in two fragments?  
**Answer:** `sendText("Hello ", false)` and then, once that future completes, `sendText("world", true)`. Do not start a new send while the previous send is still pending.

**5.** When the server sends a Ping, do you need to manually send a Pong in `onPing`?  
**Answer:** Usually no. Java WebSocket automatically sends the corresponding Pong; the callback can be used to observe the event and request more demand.

**6.** Does `sendClose(1000,"")` completion guarantee that the connection is closed on both input and output sides?  
**Answer:** No. It closes the output side; you still need to receive the peer's Close response or handle timeout/`abort`.

**7.** Should a WebSocket carrying tokens over the Internet use `ws://` or `wss://`?  
**Answer:** Use `wss://` to protect the channel with TLS; combine with authentication, server certificate verification, and endpoint policies.

**8.** When is `WebSocketHandshakeException` used, and how do you diagnose it?  
**Answer:** When the opening handshake fails. You can retrieve the corresponding HTTP response via `getResponse()` to inspect status/headers for diagnostics (masking sensitive information).

**9.** When a connection drops, does the Java 11 client automatically replay all sent messages?  
**Answer:** There is no such guarantee. The application must design reconnection, re-authentication, ACK/sequence protocols, and deduplication.

## 11. Key Takeaways

- Java 11's standard WebSocket client resides in **`java.net.http`**. Create connections with `HttpClient.newWebSocketBuilder().buildAsync(wsUri, listener)`.
- Use `ws://` for non-TLS connections; **prefer `wss://`** when transmitting data over a network or handling sensitive information.
- **`WebSocket.Listener` receives events**, while `webSocket.request(n)` grants receive permission by **callback count**. Assemble text/binary until `last=true` to obtain a complete message.
- Send with `sendText`/`sendBinary`; their `CompletableFuture`s report **client-side send** status, not business confirmation from the server.
- Ping/Pong helps monitor connections; Java **automatically replies with Pong when receiving Ping**.
- `sendClose` gracefully closes the output side, `onClose` reports peer Close; `abort()` closes immediately when needed. Manage timeouts and cleanup.
- Java does not guarantee automatic reconnect, message replay, or exactly-once business delivery. Implement application-level policies as needed.

### Supported Reference Documentation

- [Java SE 11 — WebSocket API, sendText/sendBinary/sendPing/sendClose/request](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/WebSocket.html)
- [Java SE 11 — WebSocket.Builder and buildAsync](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/WebSocket.Builder.html)
- [Java SE 11 — WebSocket.Listener, onOpen/onText/onBinary/onClose/onError](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/WebSocket.Listener.html)
- [Java SE 11 — HttpClient.newWebSocketBuilder](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.html)
- [Java SE 11 — WebSocketHandshakeException](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/WebSocketHandshakeException.html)
- [Java SE 25 — WebSocket API Still Applicable](https://docs.oracle.com/en/java/javase/25/docs/api/java.net.http/java/net/http/WebSocket.html)
- [RFC 6455 — The WebSocket Protocol](https://www.rfc-editor.org/rfc/rfc6455.html)
