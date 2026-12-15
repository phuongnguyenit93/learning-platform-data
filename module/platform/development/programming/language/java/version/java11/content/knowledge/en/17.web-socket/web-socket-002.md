# WebSocket.Builder, buildAsync, and Opening a Connection (Java 11+)

## 1. Goal: Properly Opening a WebSocket Connection

WebSocket is a protocol that enables **bidirectional message exchange** over a connection kept open longer than a typical HTTP request. Applications use WebSocket when they need real-time updates, continuous messaging, state monitoring, or to interact with an application protocol defined on top of WebSocket.

Since **Java 11**, the `java.net.http` module provides a **standard WebSocket client** through these APIs:

```java
HttpClient.newHttpClient()
HttpClient.newWebSocketBuilder()
WebSocket.Builder.buildAsync(URI, WebSocket.Listener)
```

Unlike `HttpClient.send(...)`, which returns an `HttpResponse<T>` for a single HTTP request, `WebSocket.Builder.buildAsync(...)` returns a **`CompletableFuture<WebSocket>`**. If the opening handshake succeeds, the result is a `WebSocket` object for sending/receiving messages; if it fails, the future completes exceptionally.

**This lesson focuses on three core tasks:**
1. Configuring **`WebSocket.Builder`**: target URI, timeout, additional headers, and subprotocols.
2. Calling **`buildAsync`** and distinguishing between "builder created", "connecting", and "connection open".
3. Understanding the **opening handshake**, `onOpen` listener, receiving data via `request(n)`, handling handshake errors, and closing connections safely.

The APIs in this lesson are still used in modern Java; complete examples compile with **`javac --release 11`** to avoid relying on features available only in newer JDKs.

## 2. How Does WebSocket Differ from HTTP Request-Response?

In HTTP request-response, the client sends a request and receives a response; finishing the response body usually ends a transaction. With WebSocket, the client **starts with an HTTP opening handshake**. Once the server accepts, the same connection transitions to exchanging **WebSocket frames**.

```text
Java WebSocket client                       WebSocket server
        |                                         |
        |  HTTP/1.1 GET + Upgrade: websocket     |
        |  Sec-WebSocket-Key, Version,...        |
        |---------------------------------------->|
        |                                         |
        | HTTP/1.1 101 Switching Protocols       |
        | Upgrade: websocket                     |
        | Sec-WebSocket-Accept: ...               |
        |<----------------------------------------|
        |                                         |
        |          WebSocket connection open      |
        |                                         |
        |---------- text/binary frame ---------->|
        |<--------- text/binary frame ------------|
        |<---------------- ping ------------------|
        |----------------- pong ----------------->|
        |---------- close (status 1000) --------->|
        |<---------------- close -----------------|
```

Key details to understand:

- A **`ws://`** URI uses WebSocket unprotected by TLS; a **`wss://`** URI uses WebSocket **over TLS**, suitable when transmitting data outside a local test environment.
- The WebSocket opening handshake per RFC 6455 uses **HTTP/1.1 Upgrade**, along with several headers dedicated to the WebSocket protocol.
- When the server accepts, the status code for the protocol switch is **`101 Switching Protocols`**, along with the corresponding headers.
- Once open, WebSocket **does not** send a new `HttpRequest`/`HttpResponse` for each message; data flows through WebSocket frames and the listener.
- If the server returns `403`, `404`, or a response that does not satisfy the handshake, that is **not a successfully opened WebSocket**. `buildAsync` can fail with `WebSocketHandshakeException`.

**Do not treat WebSocket as a REST API with a response body per message.** Receive/send ordering, connection closure, and messaging mechanics are managed separately.

## 3. Java 11 Objects and Each Object's Responsibilities

| API | Role | Notes |
| --- | --- | --- |
| `HttpClient` | Provides foundational configuration such as TLS, proxy, authenticator, executor; creates the WebSocket builder. | Share one client when appropriate; does not directly send WebSocket frames. |
| `HttpClient.newWebSocketBuilder()` | Creates a `WebSocket.Builder`. | Does not open a network connection yet. |
| `WebSocket.Builder` | Configures custom headers, connect timeout, and subprotocols before the handshake. | Builder is **not safe** for concurrent modification by multiple threads. |
| `buildAsync(uri, listener)` | Starts opening the connection and returns `CompletableFuture<WebSocket>`. | Does not block the calling thread waiting for the connection. |
| `WebSocket.Listener` | Receives `onOpen`, `onText`, `onBinary`, `onClose`, and `onError` events. | Must manage receive demand. |
| `WebSocket` | Represents an open connection; `sendText`, `sendBinary`, `sendClose`, `request`. | Has separate input/output sides with independent lifecycles. |
| `WebSocketHandshakeException` | Error during the HTTP opening handshake step. | Can inspect `getResponse().statusCode()` for diagnostics. |

**Do not confuse the two builders:**

```java
HttpClient.Builder httpClientBuilder = HttpClient.newBuilder();
HttpClient client = httpClientBuilder.build();
WebSocket.Builder webSocketBuilder = client.newWebSocketBuilder();
```

This is an **illustrative snippet inside a method** and requires importing `HttpClient`/`WebSocket`. `HttpClient.Builder` configures the underlying HTTP client; `WebSocket.Builder` configures **a single WebSocket connection attempt**. Both have a `connectTimeout(...)` method, but their scopes are not the same.

## 4. Creating WebSocket.Builder and Configuring the Opening Handshake

### 4.1. Concise Example

```java
HttpClient client = HttpClient.newHttpClient();

WebSocket.Listener listener = new WebSocket.Listener() {
    @Override
    public void onOpen(WebSocket ws) {
        ws.request(1);
    }
};

CompletableFuture<WebSocket> opening = client.newWebSocketBuilder()
        .connectTimeout(Duration.ofSeconds(5))
        .header("X-Client", "lesson-java11")
        .subprotocols("chat.v1", "chat.v0")
        .buildAsync(URI.create("wss://socket.example.com/chat"), listener);
```

This is **illustrative code**; it requires importing `java.net.URI`, `java.time.Duration`, `java.net.http.HttpClient`, `WebSocket`, and `java.util.concurrent.CompletableFuture`. The URI `socket.example.com` is only a syntax example; there is no guarantee an active endpoint exists there. A standalone program with a localhost server and verified output is in Section 9.

Meaning:
- `newWebSocketBuilder()`: begins configuring a connection.
- `connectTimeout(...)`: limits the time for **establishing the WebSocket**.
- `header(...)`: adds **extra HTTP headers** to the opening handshake.
- `subprotocols(...)`: declares desired application protocols in **order of preference**.
- `buildAsync(uri, listener)`: initiates connection setup and returns a future that may not be completed immediately.

### 4.2. Builder Is a Configuration Object, Not a WebSocket

`newWebSocketBuilder()` does not send a handshake packet and does not create an open connection. Methods like `header`, `subprotocols`, and `connectTimeout` only modify the builder's configuration and return the builder itself.

After calling `buildAsync(...)`, you must wait for the **connection future** to complete normally or handle its failure. Do not use a non-existent `WebSocket` reference to send messages.

`WebSocket.Builder` is documented in Java 11 as **not thread-safe**. Therefore, do not allow multiple threads to call setter methods concurrently on the **same builder** without synchronization; typically, create each builder on one coordinating thread and finish configuring it before calling `buildAsync`.

### 4.3. header(String name, String value)

`header(...)` adds a name/value pair to the additional HTTP headers **when opening the connection**, for example:

```java
WebSocket.Builder builder = client.newWebSocketBuilder()
        .header("X-Client-Version", "1")
        .header("X-Trace-Id", "demo-001");
```

This snippet assumes `HttpClient client` already exists. WebSocket protocol header names **must not be set manually through this API**. Headers such as `Sec-WebSocket-Key`, `Sec-WebSocket-Version`, `Sec-WebSocket-Accept`, `Upgrade`, or `Connection` are controlled by the WebSocket handshake process. Trying to override protocol headers violates the builder contract and may be rejected.

Do not generate `Sec-WebSocket-Key` manually and attach it; let the Java implementation follow RFC 6455.

If the server API uses headers for authentication, do not hardcode tokens in source code, do not log secret headers, and send tokens only to trusted servers/URIs over `wss://`. Avoid placing credentials in URL query strings when safer alternatives exist.

### 4.4. connectTimeout(Duration)

```java
WebSocket.Builder builder = client.newWebSocketBuilder()
        .connectTimeout(Duration.ofSeconds(5));
```

`WebSocket.Builder.connectTimeout` limits **establishing the WebSocket connection**, including the opening step per the API contract. If exceeded, `buildAsync` can complete exceptionally with **`HttpTimeoutException`**.

- `Duration` must be **positive**; `Duration.ZERO` or negative values are invalid.
- If this setter is not called, the API defaults to no finite builder-level timeout limit.
- This is **not** a timeout guaranteeing "every WebSocket message arrives within 5 seconds". Once open, the application needs its own heartbeat policy, business deadlines, or close/abort logic.
- `HttpClient.Builder.connectTimeout` configures connection timeout at the HTTP client level. When you need a **specific limit for opening the WebSocket**, use `WebSocket.Builder.connectTimeout` directly per the API.

In real applications, set reasonable deadlines for both the opening process and error handling to avoid leaving pending tasks waiting indefinitely.

### 4.5. subprotocols(String mostPreferred, String... lesserPreferred)

```java
WebSocket.Builder builder = client.newWebSocketBuilder()
        .subprotocols("chat.v2", "chat.v1");
```

The first parameter is the highest-priority subprotocol. The client sends the list during the handshake, and the server **may select one protocol supported by both sides**. After the connection opens:

```java
String selected = webSocket.getSubprotocol();
```

This snippet assumes a connected `WebSocket webSocket`. If no subprotocol was negotiated, `getSubprotocol()` returns an **empty string**, not `null`. If the application **requires** `chat.v2`, inspect the result and close the connection if the server does not select an acceptable protocol.

A subprotocol is an **application-level message convention**, not HTTP/1.1 or HTTP/2. Do not use `HttpClient.Version.HTTP_2` to request a `Sec-WebSocket-Protocol`. Subprotocol names must follow valid protocol syntax; the builder can reject invalid values.

## 5. buildAsync: From Future to an Open WebSocket

Signature:

```java
CompletableFuture<WebSocket> buildAsync(
        URI uri, WebSocket.Listener listener)
```

Controlled usage example:

```java
CompletableFuture<WebSocket> connection =
        client.newWebSocketBuilder()
                .connectTimeout(Duration.ofSeconds(5))
                .buildAsync(uri, listener);

connection.thenAccept(ws -> {
    System.out.println("Connected, subprotocol=" + ws.getSubprotocol());
}).exceptionally(error -> {
    System.err.println("Failed to open: " + error);
    return null;
});
```

This is an **illustrative snippet inside a method**, not a standalone program. `thenAccept` runs only if `buildAsync` completes **normally**. `exceptionally` in the example illustrates one handling branch and must be designed according to business requirements: if the connection must succeed, do not swallow errors with a meaningless fallback.

**Lifecycle distinctions:**

1. **Before calling `buildAsync`:** only builder configuration exists; no WebSocket yet.
2. **`buildAsync` called, future pending:** connection/handshake may still be in progress.
3. **Future completes normally:** an established `WebSocket` object is available; you can call `sendText`, `sendBinary`, `sendPing`, `sendClose`.
4. **Future completes exceptionally:** no successful WebSocket connection resulted from that attempt; diagnose the cause.
5. **Connection opened, then fails later:** the listener may receive `onError` or `send...` futures may fail. These are **errors within an active WebSocket session**, not initial opening handshake errors.

### 5.1. buildAsync Does Not Mean Blocking the Calling Thread

`buildAsync` returns `CompletableFuture<WebSocket>` promptly so the caller can attach callbacks. A CLI/test program can use `join()` or `get(timeout, unit)` to **explicitly wait** for the result:

```java
WebSocket ws = connection.join();
```

However, `join()` **blocks the calling thread** and can throw `CompletionException` if the future fails. In a UI or server event loop, avoid calling `join()` unconditionally; coordinate with `CompletableFuture` and an appropriate executor instead.

`get(5, TimeUnit.SECONDS)` only limits **how long the caller waits for the future**; if it times out, that alone does not prove the request was canceled or that the server never saw the handshake. `connectTimeout` on the builder defines the **connection establishment limit**; the two deadlines are distinct.

### 5.2. ws:// and wss:// URIs

Syntax examples:

```text
ws://127.0.0.1:9000/chat
wss://stream.example.com/events
```

- `ws://` is appropriate for the **localhost** fixture in this lesson. Do not use it to send tokens or sensitive messages over untrusted networks.
- `wss://` uses TLS and is the right choice for most exchanges over the Internet.
- `URI` must be valid and point to an actual WebSocket endpoint. Do not use `https://...` or `file://...` instead of a WebSocket URI and assume they will always work.
- URIs containing queries must be encoded properly. Do not concatenate untrusted input into a URL and send it to arbitrary hosts.

In a server-side application accepting user-supplied URIs, control scheme, host, port, DNS/IP, proxy, and paths that could lead to **SSRF**. WebSocket is not exempt from the risks of making network connections to untrusted destinations.

## 6. Opening Handshake: What Does the Server Accept Based On?

RFC 6455 defines WebSocket opening via an HTTP/1.1 Upgrade handshake. The client sends a request like:

```http
GET /chat HTTP/1.1
Host: example.com
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Key: <base64 nonce>
Sec-WebSocket-Version: 13
Sec-WebSocket-Protocol: chat.v1
```

This is a **protocol structure illustration**, not headers the programmer should manually attach via `WebSocket.Builder.header`. `<base64 nonce>` is a placeholder describing a generated handshake value, not a literal string to send.

The server accepts with a response like:

```http
HTTP/1.1 101 Switching Protocols
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Accept: <computed accept>
Sec-WebSocket-Protocol: chat.v1
```

The server computes `Sec-WebSocket-Accept` from the client's key concatenated with a fixed GUID, then hashed with SHA-1 and Base64-encoded, as specified in RFC 6455. **This value verifies a valid Upgrade procedure; it is not a method for authenticating users or server certificates.** If authentication is needed, enforce it via TLS, session/credential validation, and appropriate server policies.

**Logical steps on the Java client side:**

1. Create `HttpClient`; if needed, configure TLS/proxy/authenticator/executor.
2. Create `WebSocket.Builder` from `client.newWebSocketBuilder()`.
3. Set timeout, extra headers, and subprotocols (if any).
4. Pass the `ws/wss` `URI` and `WebSocket.Listener` to `buildAsync`.
5. Java opens the connection, performs TLS for `wss`, sends the handshake, and validates the response.
6. The server accepts with `101` and valid headers → `buildAsync` completes normally, and the listener receives `onOpen`.
7. Afterward, the application uses `WebSocket` and the listener to exchange WebSocket messages.

If the server returns a status other than `101` or the handshake lacks/has invalid required headers, the client does not treat it as a successful WebSocket connection. That is an **opening handshake error**, unlike the server sending a WebSocket text message with the content "error".

### 6.1. Do Not Treat REST HttpResponse as the Result of buildAsync

`HttpClient.send(request, BodyHandlers.ofString())` returns `HttpResponse<String>`. However:

```java
CompletableFuture<WebSocket> connected =
        client.newWebSocketBuilder().buildAsync(uri, listener);
```

does not return `HttpResponse<String>` on success. You inspect **`WebSocket.getSubprotocol()`**, input/output states, and listener events to track the session. Only when the handshake **fails** and produces a `WebSocketHandshakeException` can you inspect HTTP response metadata via `getResponse()`.

## 7. WebSocket.Listener: onOpen, request(1), and Receiving Messages

A minimal listener:

```java
WebSocket.Listener listener = new WebSocket.Listener() {
    @Override
    public void onOpen(WebSocket ws) {
        System.out.println("WebSocket opened");
        ws.request(1);
    }

    @Override
    public CompletionStage<?> onText(
            WebSocket ws, CharSequence part, boolean last) {
        System.out.println(part);
        ws.request(1);
        return CompletableFuture.completedFuture(null);
    }

    @Override
    public void onError(WebSocket ws, Throwable error) {
        System.err.println("WebSocket error: " + error);
    }
};
```

This is an **illustrative snippet inside a method**; you must import `WebSocket`, `CompletionStage`, and `CompletableFuture`. For a large fragmented message, `onText` can be called multiple times; not every invocation corresponds to one **complete message**.

### 7.1. Why Is request(1) Needed?

Java 11's `WebSocket` has a **demand counter** for message-receiving callbacks. When a WebSocket is created, the initial counter is **0**. Call `ws.request(n)` to allow `n` additional calls to the listener's receive methods.

- `onOpen` is **not** a receive event; it occurs when the connection opens.
- `onText`, `onBinary`, `onPing`, `onPong`, and `onClose` participate in the receive mechanism.
- If you override `onOpen` and **do not call `ws.request(1)`**, the application may not receive data callbacks as expected.
- Each time `onText` finishes handling a part, you can call `ws.request(1)` to allow the next receive callback.
- `request(n)` does not force the server to produce `n` messages; it is a client-side **receive flow-control** mechanism.

If you do not override `onOpen`, the default implementation of `WebSocket.Listener.onOpen` calls `webSocket.request(1)`. However, when you override it to log or initialize state, explicitly call `request(1)` or `WebSocket.Listener.super.onOpen(ws)`.

### 7.2. last and Message Fragmentation

`onText(WebSocket ws, CharSequence data, boolean last)` provides **a piece of text data** and the `last` flag.

- `last == false`: more data parts belonging to the same message follow.
- `last == true`: this part concludes the message.
- To capture **one complete message**, accumulate the parts until `last` is true, then process it.
- Do not retain or use `CharSequence data` after the `CompletionStage` returned from `onText` completes; if you need to keep it, **copy the content immediately** into your own structure.
- Enforce a message size limit when receiving data from untrusted sources; unbounded accumulation into a `StringBuilder` can exhaust memory.

### 7.3. onError Is Not the Callback for buildAsync Failure

`WebSocket.Listener.onError` describes **errors on an already created WebSocket connection**, such as I/O errors during exchange or exceptions thrown by the listener. If the **opening handshake fails right at the start**, you must handle the **future returned by `buildAsync`**; do not expect all connection-opening errors to arrive via `listener.onError`.

The listener can receive `onOpen` before a callback attached to `buildAsync` runs. Do not rely on `System.out.println` ordering across threads to infer the contract; if tests need to observe sequencing, use `CompletableFuture` or proper synchronization mechanisms.

## 8. Inspecting buildAsync Failures and Handshake Information

### 8.1. Failure When the Server Rejects the Handshake

`buildAsync` can complete exceptionally with `WebSocketHandshakeException` when the HTTP opening handshake fails. This exception **extends `IOException`** and provides:

```java
HttpResponse<?> response = handshakeError.getResponse();
int status = response.statusCode();
```

This is an **illustrative snippet** with variable `handshakeError` of type `WebSocketHandshakeException`. It is not a WebSocket message response; it is the **HTTP response for the failed handshake**. In normal cases, it contains status/headers metadata for diagnostics. The API also notes that `getResponse()` may be unavailable (`null`) if the exception has been serialized and deserialized.

Future-handling example:

```java
try {
    WebSocket ws = client.newWebSocketBuilder()
            .connectTimeout(Duration.ofSeconds(5))
            .buildAsync(uri, listener)
            .join();
} catch (CompletionException ex) {
    Throwable cause = ex.getCause();
    if (cause instanceof WebSocketHandshakeException) {
        WebSocketHandshakeException h =
                (WebSocketHandshakeException) cause;
        HttpResponse<?> rejected = h.getResponse();
        System.err.println("Handshake rejected: " +
                (rejected == null ? "unknown" : rejected.statusCode()));
    } else {
        System.err.println("Failed to open WebSocket: " + cause);
    }
}
```

This is **illustrative code** requiring `client`, `uri`, `listener`, and the necessary imports. Do not log raw response headers/bodies when they contain sensitive information.

### 8.2. Other Failure Cases

| Scenario | Possible Symptom | How to Handle |
| --- | --- | --- |
| Invalid URI, invalid header/subprotocol | `IllegalArgumentException` or builder validation error. | Fix parameters; do not auto-retry. |
| Unable to open socket/connection | `IOException` or subclass. | Check network, proxy, server/port; bounded retry may apply. |
| Handshake fails to finish before deadline | `HttpTimeoutException`. | Check `connectTimeout`, system load, retry limits. |
| Server returns 401/403/404 or invalid handshake | `WebSocketHandshakeException`. | Inspect `getResponse()` and endpoint contract; do not treat WS as open. |
| Invalid TLS certificate when using wss | `SSLException` or related TLS error. | Fix trust/hostname; never disable TLS verification. |
| Future canceled or caller stops waiting | `CancellationException`/`TimeoutException` at the future layer depending on usage. | Do not infer the server rolled back or fully closed the connection. |
| Connection opened, then drops later | `onError` or exceptional `sendText` future. | Manage reconnect, closure, and application state. |

`buildAsync` is asynchronous, so `join()`/`get()` can wrap exceptions. To classify accurately, inspect `getCause()` and wrapper layers like `CompletionException`/`ExecutionException`, rather than comparing error message text verbatim.

### 8.3. Connection-Open Timeout vs. Message Timeout

`WebSocket.Builder.connectTimeout` governs **establishing the connection**, not whether the connection stays alive forever or whether the server must reply with a message within 5 seconds. A session can open successfully and never receive another message. Detecting a "dead" connection requires a heartbeat/ping strategy, business deadlines, close/reconnect logic, and system load limits.

## 9. Complete Java 11+ Example: Opening WS, Echo, Closing, and Rejected Handshake

This example does not depend on external services. It creates a **minimal WebSocket server on localhost** using `ServerSocket` to deterministically test two outcomes:

1. Connecting to `ws://127.0.0.1:<port>/echo` opens successfully with `101 Switching Protocols`; the server responds with subprotocol `chat.v1`.
2. The server echoes a small text frame, then completes the close handshake.
3. Connecting to `/reject` is rejected with **HTTP 403**, allowing inspection of `WebSocketHandshakeException.getResponse()`.

**Important limitation:** the server part here is a **minimal RFC 6455 handshake fixture for small, simple cases**, not a full production WebSocket server. It reads only **masked frames with payload ≤125 bytes** and does not support extended payload lengths, fragmentation, all frame types, full protections, or concurrent connections as a real server requires. In real applications, use a WebSocket server/framework that implements the full protocol. **The client side uses Java 11's actual `java.net.http.WebSocket`.**

Save the code in **`WebSocketOpenDemo.java`**:

```java
import java.io.ByteArrayOutputStream;
import java.io.EOFException;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.ServerSocket;
import java.net.Socket;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.WebSocket;
import java.net.http.WebSocketHandshakeException;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.time.Duration;
import java.util.Base64;
import java.util.Locale;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;

public class WebSocketOpenDemo {
    private static final String MAGIC =
            "258EAFA5-E914-47DA-95CA-C5AB0DC85B11";

    static class Listener implements WebSocket.Listener {
        final CompletableFuture<Boolean> opened = new CompletableFuture<>();
        final CompletableFuture<String> message = new CompletableFuture<>();
        final CompletableFuture<Integer> closed = new CompletableFuture<>();
        private final StringBuilder text = new StringBuilder();

        @Override
        public void onOpen(WebSocket ws) {
            opened.complete(true);
            ws.request(1);
        }

        @Override
        public CompletionStage<?> onText(
                WebSocket ws, CharSequence part, boolean last) {
            text.append(part);
            if (last) {
                message.complete(text.toString());
            }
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
            opened.completeExceptionally(error);
            message.completeExceptionally(error);
            closed.completeExceptionally(error);
        }
    }

    static String line(InputStream input) throws IOException {
        ByteArrayOutputStream buffer = new ByteArrayOutputStream();
        int c;
        while ((c = input.read()) != -1 && c != '\n') {
            if (c != '\r') {
                buffer.write(c);
            }
            if (buffer.size() > 8192) {
                throw new IOException("Header too large");
            }
        }
        if (c == -1) {
            throw new EOFException("Header ended unexpectedly");
        }
        return new String(buffer.toByteArray(), StandardCharsets.US_ASCII);
    }

    static byte[] readClientFrame(InputStream input, int expectedOpcode)
            throws IOException {
        int first = input.read(), second = input.read();
        if (first < 0 || second < 0) {
            throw new EOFException("Frame header");
        }
        int opcode = first & 0x0F;
        int len = second & 0x7F;
        if (opcode != expectedOpcode || (second & 0x80) == 0 || len > 125) {
            throw new IOException("Unexpected demo frame");
        }
        byte[] mask = input.readNBytes(4);
        byte[] payload = input.readNBytes(len);
        if (mask.length != 4 || payload.length != len) {
            throw new EOFException("Frame data");
        }
        for (int i = 0; i < payload.length; i++) {
            payload[i] ^= mask[i % 4];
        }
        return payload;
    }

    static void writeServerFrame(
            OutputStream output, int opcode, byte[] payload)
            throws IOException {
        if (payload.length > 125) {
            throw new IOException("Demo payload too large");
        }
        output.write(0x80 | opcode);
        output.write(payload.length);
        output.write(payload);
        output.flush();
    }

    static void serveOne(
            Socket socket, AtomicReference<String> custom) throws Exception {
        socket.setSoTimeout(5000);
        try (Socket connection = socket) {
            InputStream input = connection.getInputStream();
            OutputStream output = connection.getOutputStream();
            String requestLine = line(input);
            String key = null, offered = "";
            String lesson = "";

            while (true) {
                String header = line(input);
                if (header.isEmpty()) {
                    break;
                }
                int colon = header.indexOf(':');
                if (colon <= 0) {
                    continue;
                }
                String name = header.substring(0, colon)
                        .trim().toLowerCase(Locale.ROOT);
                String value = header.substring(colon + 1).trim();
                if (name.equals("sec-websocket-key")) {
                    key = value;
                }
                if (name.equals("sec-websocket-protocol")) {
                    offered = value;
                }
                if (name.equals("x-lesson")) {
                    lesson = value;
                }
            }

            if (requestLine.startsWith("GET /reject ")) {
                output.write(("HTTP/1.1 403 Forbidden\r\n"
                        + "Content-Length: 0\r\n"
                        + "Connection: close\r\n\r\n")
                        .getBytes(StandardCharsets.US_ASCII));
                output.flush();
                return;
            }

            if (!requestLine.startsWith("GET /echo ")
                    || key == null || !offered.contains("chat.v1")) {
                throw new IOException("Unexpected opening request");
            }
            custom.set(lesson);
            byte[] digest = MessageDigest.getInstance("SHA-1").digest(
                    (key + MAGIC).getBytes(StandardCharsets.US_ASCII));
            String accept = Base64.getEncoder().encodeToString(digest);
            String response = "HTTP/1.1 101 Switching Protocols\r\n"
                    + "Upgrade: websocket\r\n"
                    + "Connection: Upgrade\r\n"
                    + "Sec-WebSocket-Accept: " + accept + "\r\n"
                    + "Sec-WebSocket-Protocol: chat.v1\r\n\r\n";
            output.write(response.getBytes(StandardCharsets.US_ASCII));
            output.flush();

            byte[] text = readClientFrame(input, 1);
            writeServerFrame(output, 1, text);
            byte[] close = readClientFrame(input, 8);
            writeServerFrame(output, 8, close);
        }
    }

    public static void main(String[] args) throws Exception {
        try (ServerSocket server = new ServerSocket(0, 10,
                java.net.InetAddress.getByName("127.0.0.1"))) {
            AtomicReference<String> custom = new AtomicReference<>();
            AtomicReference<Throwable> serverError = new AtomicReference<>();
            Thread serverThread = new Thread(() -> {
                try {
                    for (int i = 0; i < 2; i++) {
                        serveOne(server.accept(), custom);
                    }
                } catch (Throwable ex) {
                    serverError.set(ex);
                }
            });
            serverThread.setDaemon(true);
            serverThread.start();

            String root = "ws://127.0.0.1:" + server.getLocalPort();
            HttpClient client = HttpClient.newHttpClient();
            Listener listener = new Listener();
            WebSocket ws = client.newWebSocketBuilder()
                    .connectTimeout(Duration.ofSeconds(3))
                    .header("X-Lesson", "java11")
                    .subprotocols("chat.v1", "chat.v0")
                    .buildAsync(URI.create(root + "/echo"), listener)
                    .orTimeout(5, TimeUnit.SECONDS)
                    .join();

            System.out.println("connected=true");
            System.out.println("onOpen=" +
                    listener.opened.get(5, TimeUnit.SECONDS));
            System.out.println("subprotocol=" + ws.getSubprotocol());
            System.out.println("customHeader=" + custom.get());

            ws.sendText("Chào WebSocket", true).join();
            System.out.println("echo=" +
                    listener.message.get(5, TimeUnit.SECONDS));
            ws.sendClose(WebSocket.NORMAL_CLOSURE, "bye").join();
            System.out.println("closeCode=" +
                    listener.closed.get(5, TimeUnit.SECONDS));

            try {
                client.newWebSocketBuilder()
                        .connectTimeout(Duration.ofSeconds(3))
                        .buildAsync(
                                URI.create(root + "/reject"),
                                new WebSocket.Listener() {})
                        .orTimeout(5, TimeUnit.SECONDS)
                        .join();
                throw new AssertionError("Expected handshake rejection");
            } catch (CompletionException ex) {
                Throwable cause = ex.getCause();
                if (!(cause instanceof WebSocketHandshakeException)) {
                    throw ex;
                }
                int code = ((WebSocketHandshakeException) cause)
                        .getResponse().statusCode();
                System.out.println("handshakeRejected=" + code);
            }

            serverThread.join(3000);
            if (serverThread.isAlive()) {
                throw new AssertionError("Fixture not stopped");
            }
            if (serverError.get() != null) {
                throw new AssertionError(serverError.get());
            }
        }
    }
}
```

Compile and run with a JDK supporting Java 11 level:

```bash
javac -encoding UTF-8 --release 11 WebSocketOpenDemo.java
java WebSocketOpenDemo
```

**Verified output on JDK 24 when compiled with `--release 11`:**

```text
connected=true
onOpen=true
subprotocol=chat.v1
customHeader=java11
echo=Chào WebSocket
closeCode=1000
handshakeRejected=403
```

### 9.1. Explanation of Results and Mechanism

- `connected=true`: `buildAsync` completed normally and returned `WebSocket`. Printing this line does not create the connection itself.
- `onOpen=true`: the listener received the connection-open event; the example uses a separate `CompletableFuture<Boolean>` to wait for the event rather than relying on multi-threaded print order.
- `subprotocol=chat.v1`: the client offered `chat.v1` and `chat.v0`; the server returned `Sec-WebSocket-Protocol: chat.v1`, so `getSubprotocol()` reflects the negotiation outcome.
- `customHeader=java11`: the fixture server saw `X-Lesson` in the opening request. This extra header is **not** a WebSocket message.
- `echo=Chào WebSocket`: after opening, `sendText(..., true)` sent a complete text message; the server sent back a frame and the listener assembled the text to complete its own future.
- `closeCode=1000`: the client used `WebSocket.NORMAL_CLOSURE`, the server returned a matching close frame, and the listener received the normal close code.
- `handshakeRejected=403`: the `/reject` endpoint returned **HTTP 403** without opening a WebSocket; the `buildAsync` future completed exceptionally with `WebSocketHandshakeException` as its cause. The program reads the status from `getResponse()`.

The server uses a small socket loop and payload check sufficient only for the **known fixture**. It is not a production server. The program uses an OS-assigned port via `new ServerSocket(0, ...)` and binds to `127.0.0.1`, so it requires no external Internet service.

## 10. Sending Messages and Closing the Connection After buildAsync Succeeds

Once you have `WebSocket ws`:

```java
CompletableFuture<WebSocket> sent =
        ws.sendText("Hello", true);

CompletableFuture<WebSocket> closed =
        ws.sendClose(WebSocket.NORMAL_CLOSURE, "done");
```

This is an **illustrative snippet** inside a method. `sendText(CharSequence, boolean)` returns a future that completes when the **send operation** finishes. `last=true` indicates that this piece is the **final part of a text message**, not that the peer listener has successfully processed the message.

`sendClose(...)` initiates an **orderly closure** of the WebSocket's output side; it differs from `abort()`, which closes abruptly. A WebSocket has separate **input side** and **output side** lifecycles; one side closing does not necessarily mean both sides close immediately. `onClose` notifies when a close message is received from the peer. If you need to wait for full closure, coordinate both sending close and receiving `onClose`, with an appropriate timeout.

For unrecoverable errors, `WebSocket.abort()` can be used to abruptly close both sides. Do not assume `sendClose(...).join()` means the server has received it and finished closing in every environment.

### 10.1. Avoid Using an Unopened WebSocket

**Wrong:**

```java
CompletableFuture<WebSocket> opening =
        builder.buildAsync(uri, listener);

// No WebSocket variable is guaranteed to be ready here.
```

Do not send messages using a `WebSocket` reference that has not yet been obtained from the future. Use `thenCompose` to chain operations sequentially:

```java
CompletableFuture<WebSocket> openedAndSent =
        builder.buildAsync(uri, listener)
               .thenCompose(ws -> ws.sendText("Hi", true));
```

This snippet assumes the builder, URI, and listener were created validly. `thenCompose` executes only after the connection opens successfully; if the handshake fails, the send is not performed.

## 11. Security and Operational Limits When Opening a WebSocket

### 11.1. Use wss:// Outside Localhost

For real data, use `wss://` to protect the transport channel with TLS. Keep proper hostname and certificate verification intact. Do not accept all certificates or disable TLS verification to "fix" `SSLHandshakeException`.

**`Sec-WebSocket-Key`/`Sec-WebSocket-Accept` do not authenticate user identity**, nor do they replace TLS. They are part of the opening handshake to verify the protocol upgrade procedure. User authentication must rely on server-defined mechanisms and secret storage policies.

### 11.2. Validate Targets Before Connecting

If a backend service accepts a user-supplied URI, checking only `startsWith("wss://")` is insufficient. Control host, port, resolved IP addresses after DNS, proxy/egress rules, and internal paths to mitigate **SSRF**. Do not allow a WebSocket client to arbitrarily connect to internal resources or administrative endpoints.

With **browser** WebSockets, servers often also check `Origin` to block unwanted web origins; `Origin` is not a substitute for authentication. With Java HTTP Client, non-browser environments can send arbitrary headers unlike browsers, so servers must never rely solely on `Origin` for authentication.

### 11.3. Headers, Subprotocols, and State

- Do not manually set WebSocket protocol headers via `header(...)`. Those fields are generated and checked by the implementation.
- Send authentication headers only to trusted endpoints; do not log raw tokens, cookies, or secrets.
- Check `ws.getSubprotocol()` after opening, especially when the application protocol **requires** a specific format.
- Enforce **message size limits** and concurrent connection limits; for instance, unbounded accumulation in `StringBuilder` inside `onText` can exhaust RAM.
- Implement heartbeat/ping, close unused connections, and apply bounded backoff on reconnect; **`connectTimeout` applies only when opening**.
- When reconnecting, distinguish transient network errors from 401/403 auth failures or incompatible subprotocols. Do not retry infinitely against a rejecting endpoint.

### 11.4. Do Not Use Fixture Server Code as a Real WebSocket Server

RFC 6455 specifies many requirements: handling masked/unmasked frames, fragmentation, large payloads with extended lengths, control frames, close semantics, UTF-8 validation, resource limits, TLS, and multiple concurrent connections. The local server in Section 9 implements **just enough to perform a handshake and one known small echo**. When deploying to production, use a WebSocket library/server with full RFC support and proper security testing.

## 12. Common Mistakes and Fixes

| Mistake / Misconception | Why It Is Wrong | Correct Approach |
| --- | --- | --- |
| Calling `newWebSocketBuilder()` and thinking it is already connected. | It only creates the builder. | Call `buildAsync` and observe the future. |
| Thinking `buildAsync` returns `HttpResponse<String>`. | On success it returns `WebSocket`. | Correct type: `CompletableFuture<WebSocket>`. |
| Using `https://...` instead of `ws://`/`wss://` URI when opening WebSocket. | Different scheme and API contract. | Use a valid WebSocket URI for the endpoint. |
| Manually adding `Sec-WebSocket-Key`/`Upgrade` via `header`. | Those are protocol-reserved headers and must not be overridden. | Let the JDK perform the handshake. |
| Specifying `subprotocols(...)` without checking the result. | The server may pick another or none at all. | Check `ws.getSubprotocol()` after opening. |
| Thinking `connectTimeout` limits every message. | It only limits connection establishment. | Apply separate heartbeat and business deadlines. |
| Overriding `onOpen` without calling `request(1)`. | Initial receive demand is 0. | Request receive events via `request(n)`. |
| Thinking every `onText` is a complete message. | Text messages can be fragmented. | Use the `last` flag and accumulate parts with a size limit. |
| Using the callback's `CharSequence` long-term after the stage completes. | WebSocket may reclaim or overwrite the data afterward. | Copy needed content inside the callback. |
| Handshake returns HTTP 403 but waiting on `onText` for the error. | No WebSocket opened successfully. | Catch exceptional completion of `buildAsync`. |
| Catching all open errors as `WebSocketHandshakeException`. | Could be DNS, TLS, timeout, or invalid arguments. | Inspect cause; read status only when a handshake response exists. |
| Calling `join()` directly on UI/event-loop threads. | `join` blocks the calling thread. | Use callbacks/async composition or proper thread dispatching. |
| Treating `sendClose().join()` as both sides closed. | Input and output have separate lifecycles. | Track `onClose` as well when needed. |
| Using `ws://` for tokens over the Internet. | No TLS protection. | Use `wss://` and secure authentication policies. |
| Retrying handshake infinitely after a 403 error. | May indicate wrong permissions or endpoint. | Fix credentials/target and retry conditionally. |
| Treating `Sec-WebSocket-Accept` as a security signature. | It only verifies the handshake procedure. | Use TLS and authentication independently. |

## 13. Practice Exercises and Answers

**Q1.** What is the difference between `HttpClient.newWebSocketBuilder()` and `buildAsync(...)`?

**Answer:** `newWebSocketBuilder()` only creates a configuration object. `buildAsync` actually initiates the connection and returns `CompletableFuture<WebSocket>`.

**Q2.** The server returns `HTTP 403` during the opening handshake. Can you call `ws.sendText(...)` yet?

**Answer:** No. The handshake failed, so no WebSocket opened successfully. Handle `WebSocketHandshakeException` and, if available, read `getResponse().statusCode()` for diagnostics.

**Q3.** How do `ws://` and `wss://` differ?

**Answer:** `wss://` uses TLS; `ws://` provides no TLS protection. For sensitive data over a network, use `wss://` and verify certificates.

**Q4.** Does `connectTimeout(Duration.ofSeconds(3))` guarantee the server will send each text message within 3 seconds?

**Answer:** No. It limits the **WebSocket establishment** step, not deadlines for messages after opening.

**Q5.** The client requests `subprotocols("chat.v2", "chat.v1")`, and the server picks `chat.v1`. How can you check this?

**Answer:** Call `webSocket.getSubprotocol()` after `buildAsync` completes normally; the result is `chat.v1`. If no subprotocol was negotiated, it returns an empty string.

**Q6.** Why must you not manually set `Sec-WebSocket-Key` with `WebSocket.Builder.header`?

**Answer:** It is a header **controlled by the WebSocket protocol**. The Java implementation generates and validates it; the builder permits only valid additional headers.

**Q7.** When overriding `onOpen` and forgetting `ws.request(1)`, what usually goes wrong?

**Answer:** The initial receive demand counter is 0, so `onText` may never be called even if the server sends data. Call `request(1)` in `onOpen`.

**Q8.** Does `onText(ws, part, false)` mean a complete message has been received?

**Answer:** No. `last=false` indicates more fragments follow; accumulate data until `last=true`, while enforcing a capacity limit.

**Q9.** Does `sendText("Hi", true).join()` prove the server has processed the business operation?

**Answer:** Not yet. The send future completes the **send operation**, not an application-level acknowledgement from the peer. If confirmation is needed, the application protocol must define an appropriate reply message.

**Q10.** On an opening handshake failure, besides `IOException`, what other error categories might occur?

**Answer:** `WebSocketHandshakeException`, `HttpTimeoutException`, TLS/connection errors, or argument validation errors. `WebSocketHandshakeException` is also an `IOException`; check subtypes first.

**Q11.** Can a `WebSocket.Builder` object be shared across multiple threads concurrently modifying headers or timeouts?

**Answer:** There is no thread-safety guarantee. Create/configure the builder on one thread or synchronize externally.

**Q12.** Does `Sec-WebSocket-Accept` replace user authentication and TLS?

**Answer:** No. It belongs to the Upgrade handshake procedure. Authentication and transport security must be enforced independently.

## 14. Conclusion and Official References

- `HttpClient.newWebSocketBuilder()`, `WebSocket.Builder`, and `buildAsync` are **Java 11+** client APIs that remain actively used.
- The builder configures the **opening handshake**; `buildAsync` initiates the connection and returns **`CompletableFuture<WebSocket>`**, not `HttpResponse`.
- `ws://`/`wss://` URIs identify WebSocket endpoints; `wss://` uses TLS. A successful handshake exchanges an HTTP/1.1 Upgrade and a `101 Switching Protocols` response.
- `header(...)` is only for **additional headers** and must not override mandatory WebSocket headers; `subprotocols(...)` requests negotiation, which you inspect after opening via `getSubprotocol()`.
- `connectTimeout(...)` limits **connection establishment time**; message deadlines, heartbeats, and reconnects are separate responsibilities.
- `Listener.onOpen` confirms the connection is open and typically must call `request(1)` to receive data. `onText` may deliver **fragments** of a message; pay attention to `last`.
- Handshake errors are reported via exceptional completion, where `WebSocketHandshakeException.getResponse()` helps read HTTP status/metadata if available. Errors during an open session are handled separately via the listener or send futures.
- When closing, monitor `sendClose` and `onClose`; do not treat `abort` or canceling a future as a normal close handshake.
- Use TLS, authentication, message size limits, and trusted-target validation. Do not use minimal fixture servers as production servers.

Official references:
- [Java SE 11 — WebSocket.Builder](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/WebSocket.Builder.html).
- [Java SE 11 — HttpClient.newWebSocketBuilder](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.html).
- [Java SE 11 — WebSocket](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/WebSocket.html).
- [Java SE 11 — WebSocket.Listener](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/WebSocket.Listener.html).
- [Java SE 11 — WebSocketHandshakeException](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/WebSocketHandshakeException.html).
- [RFC 6455 — The WebSocket Protocol](https://www.rfc-editor.org/rfc/rfc6455).
