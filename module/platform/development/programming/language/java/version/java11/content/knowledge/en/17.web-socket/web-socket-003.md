# WebSocket.Listener.onOpen, onClose, and onError in Java 11

**Parent Topic:** WebSocket  
**Objective:** Build the WebSocket client lifecycle properly using the `java.net.http.WebSocket.Listener` API from Java 11: initialize the connection, grant receive callback permission, handle the Close handshake, distinguish normal closure from errors, complete pending work, and clean up resources. These concepts continue to apply to modern JDK releases.

Java 11 provides a WebSocket client in the standard `java.net.http` module alongside `HttpClient`. The client opens a connection via `HttpClient.newWebSocketBuilder().buildAsync(uri, listener)`, after which `WebSocket` invokes callbacks on `WebSocket.Listener`. The three core methods in this lesson are **`onOpen`** (connection established), **`onClose`** (Close message received), and **`onError`** (error on an already opened connection).

Using these three callbacks properly is not just for logging: the application needs to know when receiving can begin, when pending requests must be completed, when sending data is still permitted, and when to mark a connection as failed. **`onClose` and `onError` are two distinct termination paths**, whereas errors occurring during the opening handshake may be reported via the `buildAsync` future before an open `WebSocket` ever exists.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Connect to `ws://` (local practice) or `wss://` (real services) using Java 11 and handle the `CompletableFuture<WebSocket>` returned by `buildAsync`.
2. Understand accurately that `onOpen(WebSocket)` is the first callback, invoked at most once, and why you should call `webSocket.request(1)` to grant permission to receive messages.
3. Distinguish a **receive callback invocation** from a **WebSocket message**; understand `onText`'s `last` parameter and that `onClose` also consumes one receive invocation.
4. Understand that `onClose(WebSocket, int, String)` is the final callback after receiving a Close frame; at that point the **input** side is closed, while the **output** side follows separate closing rules.
5. Understand how the `CompletionStage<?>` returned by `onClose` coordinates when Java WebSocket responds with Close/closes output; know when to use `null`, a completed stage, or call `sendClose` explicitly.
6. Understand that `onError(WebSocket, Throwable)` is the final callback when an error occurs after opening; both **input/output are closed**, and it must not be treated as a normal Close frame.
7. Write callbacks that do not perform heavy work or block I/O threads, and do not let exceptions escape `onError`; manage pending operations and reconnect via a **new** WebSocket when needed.
8. Verify the entire contract with three Java 11 programs connecting to a **loopback** WebSocket server, without relying on the Internet or using `Thread.sleep()` to guess event ordering.

## 2. Components and How to Open a Connection

WebSocket is a bidirectional communication protocol following an HTTP opening handshake. A Java 11 client can start with:

```java
HttpClient httpClient = HttpClient.newHttpClient();

WebSocket.Listener listener = new WebSocket.Listener() {
    @Override
    public void onOpen(WebSocket socket) {
        System.out.println("WebSocket opened");
        socket.request(1);
    }
};

CompletableFuture<WebSocket> future = httpClient
        .newWebSocketBuilder()
        .connectTimeout(Duration.ofSeconds(10))
        .buildAsync(URI.create("wss://example.com/events"), listener);
```

This is an **illustrative code snippet that must be placed inside a method** and import `HttpClient`, `WebSocket`, `CompletableFuture`, `Duration`, `URI`; the endpoint `example.com` is not verified as a testable WebSocket server. For production systems, use a `wss://` URL with TLS, authentication/authorization, and subprotocol configuration matching the server contract. For local tests in this lesson, use `ws://127.0.0.1`, and never send sensitive information over unencrypted connections.

Milestones to distinguish:

| Milestone | Source of Information | Meaning |
|---|---|---|
| Start opening WebSocket | `buildAsync(uri, listener)` | Opening handshake initiated, **not guaranteed to succeed yet** |
| Handshake complete | `CompletableFuture<WebSocket>` succeeds | Connected `WebSocket` object is available |
| `onOpen` | WebSocket invokes listener | The **first** callback, invoked at most once |
| Start receiving inbound | `webSocket.request(n)` | Permitted up to `n` invocations of **receive methods** |
| `onClose` | Close message received from peer | Input closed, final listener event, output ends per Close rules |
| `onError` | WebSocket encounters error after opening | Final event, both input and output are closed |
| Handshake future failed | `buildAsync` completes exceptionally | There may be **no `onOpen` / `onError`** of an open connection |

`HttpClient.newWebSocketBuilder()` was introduced in Java 11; `WebSocket.Builder` has `connectTimeout`, `header`, and `subprotocols`. The future may fail with `WebSocketHandshakeException` if the server rejects the opening handshake, `HttpTimeoutException` if opening takes too long, or other connection errors. Attach error handling to the **connection-opening future**; do not rely solely on `onError` to catch all errors.

## 3. Contract of the Three Core Callbacks

| Callback | Java 11 Signature | When Is It Called? | State / Meaning |
|---|---|---|---|
| `onOpen` | `void onOpen(WebSocket ws)` | Connection established; first callback, at most once | Typically calls `ws.request(1)` to start receiving |
| `onClose` | `CompletionStage<?> onClose(WebSocket ws, int statusCode, String reason)` | Client **receives a Close message** | Final callback; **input is closed**; stage coordinates output closure if still open |
| `onError` | `void onError(WebSocket ws, Throwable error)` | Error after `onOpen` has been called | Final callback; **both input and output are closed**; never let `onError` throw |

Key details from Java SE 11 documentation to remember:

- Default `onOpen` executes `webSocket.request(1)`. If you **override** it, you must call `request(...)` yourself whenever you need to receive data.
- Default `onClose` **returns `null`**, meaning output may close immediately if still open. Returning `null` here is a supported contract option in Java WebSocket, not an error.
- Default `onError` does nothing. If you override it to log or update state, ensure the handler **does not throw an exception**; the Javadoc states behavior is undefined if this callback throws.
- For any **single WebSocket**, listener callbacks are invoked **sequentially and non-reentrantly**. You must not assume all callbacks run on the same thread; if one listener is shared across multiple WebSockets, callbacks from **different sockets** may run concurrently.
- `onError` can occur after `onOpen` without any remaining `request(n)` demand. Once `onClose` or `onError` has been called, Java WebSocket will not invoke any further listener callbacks for that instance.

**Scope note:** The rules above are the contract of `java.net.http.WebSocket` in Java 11, not an abstract "lifecycle" that applies identically to every third-party WebSocket library. When switching libraries, check that library's API documentation.

## 4. onOpen: First, Once, Yet Without Unlimited Receive Permission

`onOpen(WebSocket ws)` is invoked by WebSocket once connected and is the first callback; the API does not promise it runs on the thread that called `buildAsync`. This is the right place to record connection identity, initialize state, and grant initial **receive demand**:

```java
@Override
public void onOpen(WebSocket socket) {
    state.set(State.OPEN);
    socket.request(1);
}
```

This is an illustrative snippet; `state` and enum `State` must be defined by the application. `request(1)` is neither a data-sending command nor a server call: it **increments an internal counter** allowing WebSocket to invoke **one more receive method** on the listener. Receive methods include `onText`, `onBinary`, `onPing`, `onPong`, and **`onClose`**. `onOpen` and `onError` do not consume the demand counter.

### 4.1 Why Is request(1) Not "One Message"?

A single text message can be split across multiple `onText(ws, data, last)` callbacks. `last=false` indicates more parts of the **same** message follow, while `last=true` marks the final fragment. Each `onText` call is one receive invocation and decrements the counter by one; if you do not call `request(1)` again, subsequent fragments may not be delivered to the listener.

Similarly, ping/pong/close each consume their own demand. A client that finishes receiving a text message without requesting more demand may never receive a pending `onClose` callback even though the server already sent a Close frame.

**`request(n)` requires `n > 0`.** Calling `request(0)` or `request(-1)` throws `IllegalArgumentException`. Do not request an unlimited number when the application needs memory control; demand should match actual processing capacity.

### 4.2 Suitable onText Handling Pattern

```java
private final StringBuilder message = new StringBuilder();

@Override
public CompletionStage<?> onText(
        WebSocket socket, CharSequence fragment, boolean last) {
    message.append(fragment);
    if (last) {
        String completeMessage = message.toString();
        message.setLength(0);
        processMessage(completeMessage);  // must be short or dispatched async
    }
    socket.request(1);
    return CompletableFuture.completedFuture(null);
}
```

This is an **excerpt inside a Listener class**; `processMessage` and the corresponding imports must be declared. Shown to illustrate `last`/demand; for long messages, enforce a **maximum character/byte limit** to avoid unbounded accumulation. If processing is time-consuming, hand a copy of the message off to a bounded queue/executor and decide when to grant subsequent demand.

The `CompletionStage<?>` returned by `onText` serves a distinct purpose: signaling when the `CharSequence` data may be **reclaimed/reused** by WebSocket. If you return a completed stage, do not retain a reference to `CharSequence` and access it later arbitrarily; copy what you need before completing the stage. Completing the stage **does not automatically increment the request counter**. These are two independent mechanisms.

## 5. onClose: Close Received, Input Closed, Output Possibly Still Open

Signature:

```java
@Override
public CompletionStage<?> onClose(
        WebSocket socket, int statusCode, String reason) {
    // Log, update state, and wake waiting tasks.
    return CompletableFuture.completedFuture(null);
}
```

`onClose` occurs when a **WebSocket Close message** is received, carrying a status code and reason. It is the final listener callback for that WebSocket. At the **moment the callback begins**, `socket.isInputClosed()` is already `true`. However, WebSocket input and output have **independent** lifecycles: upon receiving Close, output **may still be open**.

`WebSocket.NORMAL_CLOSURE` has the value `1000`, indicating normal termination. Codes `1001`, `1002`, `1008`, `1011`, etc. have specific protocol meanings; applications should classify codes based on the standard and the server contract. Do not assume a `1000` code guarantees every business transaction/process has committed successfully.

### 5.1 What Does the CompletionStage from onClose Control?

If output is not yet closed, Java WebSocket uses the stage returned by `onClose` to determine **when it may close the output side**. It closes output at the earliest of: stage completion, the application calling `sendClose`, or calling `abort`.

| Return Value from `onClose` | What Is Signaled to WebSocket |
|---|---|
| `return null;` | Output may close immediately; this is the listener's default behavior |
| `return CompletableFuture.completedFuture(null);` | Stage already completed, allowing output to close immediately |
| `return pendingStage;` | Do not close output via the stage path until `pendingStage` completes; `sendClose` or `abort` can still end it earlier |
| Stage **never** completes | Effectively disables reciprocal close via the stage path; risks leaking state/resources if no other cleanup path exists |

**Do not equate** the stage returned by `onClose` with the future returned by `socket.sendClose(...)`. The `onClose` stage is a signal permitting output closure; the `sendClose` future is the outcome of an application-initiated **send** of a Close message.

**Customizing the reciprocal close frame:** When a specific code/reason is required by contract, you may call `socket.sendClose(customCode, reason)` inside `onClose`. Do not mistakenly believe that returning a stage with some numeric value generates a close frame with a custom code. The Javadoc notes that `sendClose` can be called in `onClose` for that purpose.

### 5.2 sendClose Does Not Mean Both Sides Are Closed

The application can initiate closure proactively:

```java
socket.sendClose(WebSocket.NORMAL_CLOSURE, "");
```

This is a code excerpt. `sendClose` closes **output** once the Close is sent successfully; **input may remain open** until the peer sends Close or an error/`abort` occurs. Therefore, completion of the `sendClose` future **is not always a signal that the entire connection is closed**, and you should not tear down all state before handling inbound close/errors according to policy.

`socket.abort()` closes **both sides abruptly**; it is not a replacement for a normal close handshake when Close frames can still be exchanged cleanly. In graceful shutdown designs, you can use `sendClose` with a deadline and fall back to `abort` on timeout; do not implement this with a blocking sleep inside a callback.

### 5.3 Close Codes and Reasons

In Java 11, `onClose` can receive the status code from the Close frame and the decoded reason. When **actively sending** `sendClose(code, reason)`, the Javadoc requires `code` in the range `1000..4999` and forbids certain reserved codes like `1006` and `1015`; `reason` has a UTF-8 representation of at most **123 bytes**. The 123-**byte** rule is not 123 Java characters, because Unicode characters can take multiple UTF-8 bytes.

`1006` is a special code used to describe abnormal closure at the diagnostic level, **not a code sent in a Close frame**. If the server crashes or the network drops without a Close handshake, do not assume the listener will receive `onClose(...,1006,...)`; typically this is handled via `onError` and disconnect/timeout detection mechanisms.

## 6. onError: Terminal Branch, Both Sides Closed

Signature:

```java
@Override
public void onError(WebSocket socket, Throwable error) {
    recordFailure(error);
    completePendingCallsExceptionally(error);
}
```

This is an **excerpt inside a Listener class**, requiring implementations of `recordFailure` and `completePendingCallsExceptionally`. According to the Java 11 Javadoc:

- `onError` is the final callback for that WebSocket.
- When the callback starts, both `socket.isInputClosed()` and `socket.isOutputClosed()` are `true`.
- It can arrive **at any time after `onOpen`**, even without `request(n)` demand.
- If `onError` itself throws an exception, subsequent behavior is **undefined**. The handler must catch errors in its own logging/cleanup path as needed so no exception escapes.
- If another receive callback throws an exception or its returned stage completes exceptionally, WebSocket may forward that error to `onError`.

**Major difference:** `onError` does not necessarily carry a close status code or reason; it carries a `Throwable`. Record the error type, cause, timestamp, and connection ID for diagnostics, while avoiding logging tokens, secret message bodies, or stack traces containing unnecessary sensitive data.

### 6.1 Do Not "Recover" the Same WebSocket After onError

A WebSocket that has received `onError` has both input and output closed. Calling `request(1)` afterward does not reopen the connection; calling `sendText`/`sendBinary` on a closed socket is not a recovery path.

If business logic requires reconnection, create a **new WebSocket** via `newWebSocketBuilder().buildAsync(...)` with a corresponding listener/state; apply backoff, attempt limits, re-authentication, and message resume/replay mechanisms when supported by the server protocol. Do not hammer retries when the server is failing. Outbound messages lacking business confirmation must be tracked separately from `sendText` future completion.

### 6.2 Not Every Error Leads to onError

If the opening handshake fails (e.g., HTTP 403, TLS failure, timeout), `buildAsync` can complete exceptionally **before a WebSocket opens successfully**. Do not write code that only listens to `onError` while ignoring the `CompletableFuture` from `buildAsync`. Handle it properly:

```java
client.newWebSocketBuilder()
        .connectTimeout(Duration.ofSeconds(5))
        .buildAsync(uri, listener)
        .whenComplete((socket, failure) -> {
            if (failure != null) {
                // Record handshake/connect failure.
                return;
            }
            // Connection established; listener receives onOpen.
        });
```

This is an **excerpt** requiring `client`, `uri`, `listener`; it is not a standalone compilable example. `whenComplete` handles only the outcome of the construction future. It **does not replace** `onClose`/`onError` callbacks for the post-open lifecycle.

## 7. Connection Lifecycle Diagram

```text
                      buildAsync(uri, listener)
                               |
                    +----------+-----------+
                    |                      |
             handshake fails        handshake succeeds
                    |                      |
          future exceptional              onOpen
          no OPEN socket yet               |
                                           request(n)
                                              |
                                  onText / onBinary / Ping / Pong
                                              |
                               +--------------+--------------+
                               |                             |
                         Close received               I/O or callback error
                               |                             |
                            onClose                       onError
                         input is closed           both input/output closed
                               |                             |
              stage completes / sendClose / abort            |
                               |                             |
                         output closed                terminated with error
                               |
                       closed with Close
```

**Key takeaway from the diagram:** `onClose` has no path transitioning onward to `onError` within the same listener under the "final callback" contract; nor is `onError` a promise of a subsequent `onClose`. However, outbound operations started by the application have their own futures that must be handled; do not rely solely on callback ordering to assume every send committed.

### 7.1 Separating Protocol State from Business State

An application state machine might use `CONNECTING`, `OPEN`, `CLOSING`, `CLOSED`, `FAILED`, but note these are **application-defined states**. The `WebSocket` API exposes only `isInputClosed()`/`isOutputClosed()`, not such an enum. A completed `sendClose` can transition output to closed while input remains open; an overly simplistic enum can hide half-closed states.

Use a dedicated terminal completion future:

```java
CompletableFuture<Void> terminated = new CompletableFuture<>();

// Inside onClose:
terminated.complete(null);

// Inside onError:
terminated.completeExceptionally(error);
```

This is a design excerpt, not a complete program. If the handshake fails, the `buildAsync` future must also transition into the appropriate terminal state. `CompletableFuture.complete` succeeds only for the first completion, which conveniently avoids duplicate terminal notifications at the application layer. If callbacks run across multiple sockets, each connection should have its own future/state.

## 8. Runnable Example 1 — Normal Lifecycle, Listener Error, and Rejected Handshake

The first example runs entirely on loopback `127.0.0.1`. Because JDK 11 **does not provide a simple public WebSocket server API equivalent to the client**, the test opens a tiny `ServerSocket` solely to satisfy the handshake and a few fixed WebSocket frames. The server side uses SHA-1 + magic GUID to compute `Sec-WebSocket-Accept`, sends a text frame, a Close frame, and reads the reciprocal Close. It is **only a minimal WebSocket test fixture**, not a complete server, and must not be deployed to production or the Internet.

Three scenarios are tested:

1. **NORMAL:** `onOpen` → receives text `"hello"` → `onClose` code `1000`/reason `done`. Inside `onClose`, `isInputClosed()` is already true.
2. **LISTENER_FAILURE:** same successful handshake, but `onText` deliberately throws `IllegalStateException("bad-message")`. Java WebSocket transitions to `onError`, and both input/output are closed. This is an intentional fault-injection technique for testing, **not how message errors should be handled in real applications**.
3. **REJECT_HANDSHAKE:** the server returns HTTP 403 right during the handshake. `buildAsync` completes exceptionally with `WebSocketHandshakeException`; do not rely on `onError` to catch this failure.

The listener records events into a list sequentially inside callbacks; `main` prints only after the terminal latch completes, making stdout easy to verify. Because WebSocket guarantees **sequential callbacks per socket** but does not promise a fixed thread, production applications should use thread-safe state when multiple sockets or other tasks access it concurrently.

Save as **`WebSocketLifecycleDemo.java`**:

```java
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
import java.net.http.WebSocketHandshakeException;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.time.Duration;
import java.util.ArrayList;
import java.util.Base64;
import java.util.List;
import java.util.Locale;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.TimeUnit;

public class WebSocketLifecycleDemo {
    enum Mode { NORMAL, LISTENER_FAILURE, REJECT_HANDSHAKE }

    static final class LocalWsServer implements AutoCloseable {
        private final ServerSocket server;
        private final Thread thread;
        private final CompletableFuture<Void> finished = new CompletableFuture<>();
        private final Mode mode;

        LocalWsServer(Mode mode) throws IOException {
            this.mode = mode;
            this.server = new ServerSocket(
                    0, 1, InetAddress.getByName("127.0.0.1"));
            this.thread = new Thread(this::serve, "local-ws-server");
            thread.setDaemon(true);
            thread.start();
        }

        URI uri() {
            return URI.create("ws://127.0.0.1:" + server.getLocalPort() + "/ws");
        }

        private void serve() {
            try (Socket client = server.accept()) {
                client.setSoTimeout(5000);
                InputStream input = client.getInputStream();
                OutputStream output = client.getOutputStream();
                String headers = readHeaders(input);
                String key = null;
                for (String line : headers.split("\r\n")) {
                    if (line.toLowerCase(Locale.ROOT).startsWith(
                            "sec-websocket-key:")) {
                        key = line.substring(line.indexOf(':') + 1).trim();
                    }
                }
                if (key == null) throw new IOException("Missing WebSocket key");
                if (mode == Mode.REJECT_HANDSHAKE) {
                    output.write(("HTTP/1.1 403 Forbidden\r\n"
                            + "Content-Length: 0\r\nConnection: close\r\n\r\n")
                            .getBytes(StandardCharsets.US_ASCII));
                    output.flush();
                    finished.complete(null);
                    return;
                }
                byte[] digest = MessageDigest.getInstance("SHA-1").digest(
                        (key + "258EAFA5-E914-47DA-95CA-C5AB0DC85B11")
                        .getBytes(StandardCharsets.US_ASCII));
                String accept = Base64.getEncoder().encodeToString(digest);
                String response = "HTTP/1.1 101 Switching Protocols\r\n"
                        + "Upgrade: websocket\r\nConnection: Upgrade\r\n"
                        + "Sec-WebSocket-Accept: " + accept + "\r\n\r\n";
                output.write(response.getBytes(StandardCharsets.US_ASCII));
                output.flush();

                if (mode == Mode.NORMAL) {
                    writeFrame(output, 0x81,
                            "hello".getBytes(StandardCharsets.UTF_8));
                    byte[] reason = "done".getBytes(StandardCharsets.UTF_8);
                    byte[] close = new byte[2 + reason.length];
                    close[0] = 0x03;
                    close[1] = (byte) 0xE8;
                    System.arraycopy(reason, 0, close, 2, reason.length);
                    writeFrame(output, 0x88, close);
                    consumeClientClose(input);
                } else {
                    writeFrame(output, 0x81,
                            "broken".getBytes(StandardCharsets.UTF_8));
                    // onText intentionally throws; Java WebSocket closes both sides.
                    while (input.read() != -1) {
                        // Drain any bytes until client closes after onError.
                    }
                }
                finished.complete(null);
            } catch (Throwable error) {
                finished.completeExceptionally(error);
            }
        }

        static String readHeaders(InputStream input) throws IOException {
            ByteArrayOutputStream bytes = new ByteArrayOutputStream();
            int match = 0, current;
            while ((current = input.read()) != -1) {
                bytes.write(current);
                match = current == "\r\n\r\n".charAt(match)
                        ? match + 1 : current == '\r' ? 1 : 0;
                if (match == 4) {
                    return new String(bytes.toByteArray(),
                            StandardCharsets.US_ASCII);
                }
                if (bytes.size() > 8192) throw new IOException("Header too large");
            }
            throw new IOException("Handshake ended early");
        }

        static void writeFrame(OutputStream output, int firstByte, byte[] data)
                throws IOException {
            if (data.length >= 126) throw new IllegalArgumentException();
            output.write(firstByte);
            output.write(data.length); // Server-to-client frames are unmasked.
            output.write(data);
            output.flush();
        }

        static void consumeClientClose(InputStream input) throws IOException {
            int opcode = input.read(), length = input.read();
            if (opcode != 0x88 || (length & 0x80) == 0) {
                throw new IOException("Expected masked Close frame");
            }
            int count = length & 0x7F;
            if (count >= 126) throw new IOException("Unexpected size");
            byte[] mask = new byte[4], data = new byte[count];
            readFully(input, mask);
            readFully(input, data);
            for (int i = 0; i < count; i++) data[i] ^= mask[i % 4];
            if (count < 2 || data[0] != 0x03 || data[1] != (byte) 0xE8) {
                throw new IOException("Expected normal close code");
            }
        }

        static void readFully(InputStream input, byte[] data)
                throws IOException {
            int offset = 0;
            while (offset < data.length) {
                int n = input.read(data, offset, data.length - offset);
                if (n < 0) throw new IOException("Unexpected EOF");
                offset += n;
            }
        }

        void awaitServer() throws Exception {
            finished.get(5, TimeUnit.SECONDS);
        }

        @Override
        public void close() throws Exception {
            server.close();
            thread.join(5000);
        }
    }

    static final class RecordingListener implements WebSocket.Listener {
        final Mode mode;
        final List<String> events = new ArrayList<>();
        final CountDownLatch terminal = new CountDownLatch(1);

        RecordingListener(Mode mode) {
            this.mode = mode;
        }

        @Override
        public void onOpen(WebSocket socket) {
            events.add("open");
            socket.request(1);
        }

        @Override
        public CompletionStage<?> onText(
                WebSocket socket, CharSequence data, boolean last) {
            if (mode == Mode.LISTENER_FAILURE) {
                throw new IllegalStateException("bad-message");
            }
            events.add("text=" + data + ",last=" + last);
            socket.request(1);
            return CompletableFuture.completedFuture(null);
        }

        @Override
        public CompletionStage<?> onClose(
                WebSocket socket, int statusCode, String reason) {
            events.add("close=" + statusCode + ":" + reason);
            events.add("input-closed=" + socket.isInputClosed());
            terminal.countDown();
            return CompletableFuture.completedFuture(null);
        }

        @Override
        public void onError(WebSocket socket, Throwable error) {
            events.add("error=" + error.getClass().getSimpleName()
                    + ":" + error.getMessage());
            events.add("both-closed=" + (socket.isInputClosed()
                    && socket.isOutputClosed()));
            terminal.countDown();
        }

        void awaitTerminal() throws InterruptedException {
            if (!terminal.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Listener terminal timeout");
            }
        }
    }

    static void run(Mode mode) throws Exception {
        try (LocalWsServer server = new LocalWsServer(mode)) {
            RecordingListener listener = new RecordingListener(mode);
            HttpClient client = HttpClient.newHttpClient();
            if (mode == Mode.REJECT_HANDSHAKE) {
                try {
                    client.newWebSocketBuilder()
                            .connectTimeout(Duration.ofSeconds(5))
                            .buildAsync(server.uri(), listener)
                            .get(5, TimeUnit.SECONDS);
                    throw new AssertionError("Handshake should fail");
                } catch (ExecutionException expected) {
                    System.out.println("handshake-rejected="
                            + (expected.getCause()
                            instanceof WebSocketHandshakeException));
                }
            } else {
                WebSocket socket = client.newWebSocketBuilder()
                        .connectTimeout(Duration.ofSeconds(5))
                        .buildAsync(server.uri(), listener)
                        .get(5, TimeUnit.SECONDS);
                listener.awaitTerminal();
                server.awaitServer();
                System.out.println(mode.name().toLowerCase(Locale.ROOT)
                        + "-events=" + listener.events);
                System.out.println(mode.name().toLowerCase(Locale.ROOT)
                        + "-input-closed=" + socket.isInputClosed());
            }
            if (mode == Mode.REJECT_HANDSHAKE) server.awaitServer();
        }
    }

    public static void main(String[] args) throws Exception {
        run(Mode.NORMAL);
        run(Mode.LISTENER_FAILURE);
        run(Mode.REJECT_HANDSHAKE);
    }
}
```

Compile and run with JDK 11 (or a newer JDK that supports Java 11 target):

```bash
javac --release 11 -encoding UTF-8 WebSocketLifecycleDemo.java
java WebSocketLifecycleDemo
```

**Exact verified output:**

```text
normal-events=[open, text=hello,last=true, close=1000:done, input-closed=true]
normal-input-closed=true
listener_failure-events=[open, error=IllegalStateException:bad-message, both-closed=true]
listener_failure-input-closed=true
handshake-rejected=true
```

### Result Explanation

- `open` always comes first for each WebSocket; `onOpen` calls `request(1)` so text can be received.
- `onText` receives `"hello"` and `last=true`, then calls `request(1)` to allow the listener to receive the next event (Close).
- `onClose` receives `1000` and `done`, observing that input is already closed. No `onError` occurs in the normal branch.
- In the error branch, throwing an exception from `onText` leads to `onError`; no subsequent `onClose` occurs. `both-closed=true` matches the Javadoc.
- HTTP 403 from the test server causes the opening handshake to fail; `buildAsync` completes exceptionally. That is a **connection-opening error**, not a Close frame.

**Safety:** The program caps headers at 8 KiB, uses small fixed frame sizes, loopback sockets, and timeouts so tests do not hang indefinitely. It does not check all RFC 6455 rules, nor support fragmentation, complex masking, extensions, TLS, multiple connections, or real-world payload sizes. Production servers must use a library/network stack with full protocol support.

## 9. Runnable Example 2 — onClose CompletionStage Controls When Output Closes

To demonstrate the meaning of the stage returned by `onClose`, the next listener receives Close but returns an **incomplete `CompletableFuture<Void>`**. Once the callback fires:

- Input is already closed.
- Output remains open because the stage has not completed and the application has not called `sendClose`/`abort`.
- After completing the stage, Java WebSocket is allowed to close output and the test server receives the reciprocal Close.

This program **reuses the helper class `LocalWsServer` defined in `WebSocketLifecycleDemo.java`**; place both files in the same directory/default package and compile them **together**. This avoids duplicating a long RFC 6455 test fixture in every example.

Save as **`WebSocketCloseStageDemo.java`**:

```java
import java.net.http.HttpClient;
import java.net.http.WebSocket;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

public class WebSocketCloseStageDemo {
    static final class HoldingListener implements WebSocket.Listener {
        final CompletableFuture<Void> allowClose = new CompletableFuture<>();
        final CountDownLatch closeSeen = new CountDownLatch(1);
        volatile Throwable failure;

        @Override
        public void onOpen(WebSocket socket) {
            socket.request(1);
        }

        @Override
        public CompletionStage<?> onText(
                WebSocket socket, CharSequence text, boolean last) {
            socket.request(1);
            return CompletableFuture.completedFuture(null);
        }

        @Override
        public CompletionStage<?> onClose(
                WebSocket socket, int statusCode, String reason) {
            closeSeen.countDown();
            return allowClose;
        }

        @Override
        public void onError(WebSocket socket, Throwable error) {
            closeSeen.countDown();
        }
    }

    public static void main(String[] args) throws Exception {
        try (WebSocketLifecycleDemo.LocalWsServer server =
                new WebSocketLifecycleDemo.LocalWsServer(
                        WebSocketLifecycleDemo.Mode.NORMAL)) {
            HoldingListener listener = new HoldingListener();
            WebSocket socket = HttpClient.newHttpClient()
                    .newWebSocketBuilder()
                    .connectTimeout(Duration.ofSeconds(5))
                    .buildAsync(server.uri(), listener)
                    .get(5, TimeUnit.SECONDS);

            if (!listener.closeSeen.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Close callback timeout");
            }
            if (listener.failure != null) {
                throw new IllegalStateException("Unexpected onError", listener.failure);
            }
            System.out.println("input-closed-at-onClose="
                    + socket.isInputClosed());
            System.out.println("output-closed-while-stage-pending="
                    + socket.isOutputClosed());

            listener.allowClose.complete(null);
            server.awaitServer();
            System.out.println("output-closed-after-stage="
                    + socket.isOutputClosed());
        }
    }
}
```

```bash
javac --release 11 -encoding UTF-8 WebSocketLifecycleDemo.java WebSocketCloseStageDemo.java
java WebSocketCloseStageDemo
```

```text
input-closed-at-onClose=true
output-closed-while-stage-pending=false
output-closed-after-stage=true
```

**Why is this worth testing?** Much code assumes "Close received → both sides close immediately". In Java 11, that is not quite true: `onClose` starts with **input already closed**, while output may wait on the stage. If logic delaying Close has no timeout or completion mechanism, it can keep the connection holding resources. In real code, keep the stage pending only when there is truly brief, bounded work. Never create a never-completing stage and expect the application to still close gracefully.

## 10. Runnable Example 3 — request(1) Is One Callback Invocation, Including Close

The third example deliberately **overrides `onOpen` without calling `request(1)`**. The server still sends text and Close, yet the listener is not yet permitted to receive receive callbacks. `main` then grants one unit of demand: `onText` is delivered. Because `onText` does not call `request(1)` again, `onClose` is still not delivered to the listener. Only when `main` calls `request(1)` a second time does the Close callback run.

This program reuses the `LocalWsServer` helper class from the first file; compile both files together, no Internet required.

Save as **`WebSocketDemandDemo.java`**:

```java
import java.net.http.HttpClient;
import java.net.http.WebSocket;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

public class WebSocketDemandDemo {
    static final class DemandListener implements WebSocket.Listener {
        final CountDownLatch opened = new CountDownLatch(1);
        final CountDownLatch message = new CountDownLatch(1);
        final CountDownLatch closed = new CountDownLatch(1);
        volatile String text = "";
        volatile int closeCode = -1;
        volatile Throwable failure;

        @Override
        public void onOpen(WebSocket socket) {
            // Unlike the default implementation, we deliberately request nothing.
            opened.countDown();
        }

        @Override
        public CompletionStage<?> onText(
                WebSocket socket, CharSequence data, boolean last) {
            text = data.toString();
            message.countDown();
            // Deliberately do not request the next receive invocation.
            return CompletableFuture.completedFuture(null);
        }

        @Override
        public CompletionStage<?> onClose(
                WebSocket socket, int statusCode, String reason) {
            closeCode = statusCode;
            closed.countDown();
            return CompletableFuture.completedFuture(null);
        }

        @Override
        public void onError(WebSocket socket, Throwable error) {
            failure = error;
            opened.countDown();
            message.countDown();
            closed.countDown();
        }
    }

    public static void main(String[] args) throws Exception {
        try (WebSocketLifecycleDemo.LocalWsServer server =
                new WebSocketLifecycleDemo.LocalWsServer(
                        WebSocketLifecycleDemo.Mode.NORMAL)) {
            DemandListener listener = new DemandListener();
            WebSocket socket = HttpClient.newHttpClient()
                    .newWebSocketBuilder()
                    .connectTimeout(Duration.ofSeconds(5))
                    .buildAsync(server.uri(), listener)
                    .get(5, TimeUnit.SECONDS);

            if (!listener.opened.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("onOpen timeout");
            }
            if (listener.failure != null) throw new IllegalStateException(listener.failure);
            System.out.println("message-without-request="
                    + (listener.message.getCount() == 0));

            socket.request(1);
            if (!listener.message.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("onText timeout");
            }
            if (listener.failure != null) throw new IllegalStateException(listener.failure);
            System.out.println("message-after-request=" + listener.text);
            System.out.println("close-without-second-request="
                    + (listener.closed.getCount() == 0));

            socket.request(1);
            if (!listener.closed.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("onClose timeout");
            }
            server.awaitServer();
            System.out.println("close-after-second-request="
                    + listener.closeCode);
        }
    }
}
```

```bash
javac --release 11 -encoding UTF-8 WebSocketLifecycleDemo.java WebSocketDemandDemo.java
java WebSocketDemandDemo
```

```text
message-without-request=false
message-after-request=hello
close-without-second-request=false
close-after-second-request=1000
```

Key takeaway: if you override `onOpen` and forget demand, your program can **connect successfully without receiving any text or close callbacks**. Once text arrives, calling `request(1)` again is required to advance to the next event. Do not work around this by calling `Thread.sleep` longer: this is **flow control**, not a "server hasn't sent yet" timing issue.

The example deliberately has `onError` only record the error and release latches, **without throwing an exception from `onError`**. `main` is where errors are checked and exceptions thrown if the test fails. That is an important pattern for organizing error callbacks in real applications.

## 11. Asynchronous Programming and Avoiding Lifecycle Bugs

### 11.1 Do Not Block Inside Callbacks

Several operations seem convenient yet are dangerous inside a WebSocket callback:

- Calling `future.join()`/`future.get()` on a future that depends on the current WebSocket callback.
- `Thread.sleep` or heavy CPU work while the inbound pipeline is delivering data.
- Synchronous network API calls, slow DB queries, or acquiring a lock that may be held by a worker waiting on the callback's outcome.
- Pushing messages into an unbounded queue while continuously calling `request(Long.MAX_VALUE)`.

`WebSocket.Listener` guarantees **sequential invocations on the same socket**. A heavy callback can delay every subsequent inbound event, including `onClose`. Rather than doing heavy work inside `onText`, copy the needed message, enqueue it onto a bounded worker pool, pace demand according to actual throughput, and use `CompletionStage` to protect data lifetimes when needed.

If a listener is shared across **multiple** sockets, callbacks belonging to different sockets can run concurrently. Do not share a single `StringBuilder`/`ArrayList` without synchronization across all connections. Each socket should have its own connection state, or you must use concurrent data structures.

### 11.2 Distinguishing Request Demand and CompletionStage

| Mechanism | What It Controls | What It Does Not Do |
|---|---|---|
| `socket.request(n)` | How many more receive method calls WebSocket is allowed to make | Does not wait for message processing; does not trigger outbound sends |
| Stage from `onText`/`onBinary` | When WebSocket is allowed to reclaim the delivered buffer/fragment | Does not increment the demand counter |
| Stage from `onClose` | When output is allowed to close after receiving Close | Does not mean an external business transaction has committed |
| Future from `sendText`/`sendClose` | Status of the corresponding outbound operation | Does not confirm the peer processed the message at the application layer |
| Future from `buildAsync` | Opening handshake success/failure | Does not cover post-open lifecycle errors |

A `sendText(...).thenAccept` completion only proves the send operation finished per the API; it **does not** prove the server wrote to the database or returned a business ACK. If business delivery guarantees are needed, build request ID/ACK, idempotency, and timeouts at the protocol layer.

### 11.3 Synchronizing Terminal Completion Without Self-Deadlock

In practice, maintain a dedicated `CompletableFuture` for terminal state and a connection lifecycle object:

```java
final CompletableFuture<CloseInfo> finished = new CompletableFuture<>();

// onClose:
finished.complete(new CloseInfo(code, reason));

// onError:
finished.completeExceptionally(error);
```

This is a conceptual excerpt; `CloseInfo` is an application-defined result type. The future allows another thread to wait for termination **outside the callbacks**, inspect the cause, and clean up. Never call `finished.join()` inside `onClose`/`onError`, as it may wait on itself or a coupled pipeline.

A caller can initiate closure with `sendClose`, but do not complete `finished` just because the outbound Close future finished if your contract also requires receiving the inbound Close. Set up a timeout/graceful shutdown with an `abort` fallback when the peer is silent.

### 11.4 Checking Input/Output State

`WebSocket` exposes:

```java
boolean inboundEnded = socket.isInputClosed();
boolean outboundEnded = socket.isOutputClosed();
```

This is an excerpt. The two flags are independent, and once `true`, they stay `true`. `onClose` starts with input closed; output depends on the stage/`sendClose`/`abort`. `onError` starts with both closed. Do not assume the connection is "OPEN" just because `isOutputClosed()==false` when input is already closed.

### 11.5 Logging and Metrics

A straightforward observability model:

| Event | Collect | Meaning |
|---|---|---|
| `connect_started` | Allowed URI/host, request ID | Handshake started |
| `connect_failed` | `Throwable` from `buildAsync` | WebSocket was not established |
| `open` | Timestamp of `onOpen`, connection ID | Connection opened |
| `receive_demand` | Count of `request(n)` | Actual flow control |
| `message_fragment` | Length, `last`, text/binary kind | Data received; message not necessarily complete |
| `close_received` | Status code, sanitized reason | Close received, input closed |
| `error_terminated` | Error type and cause from `onError` | Abnormal termination, both sides closed |
| `close_output_sent` | Completion future of `sendClose` | Close frame sent per API |
| `connection_terminated` | Application's terminal future | Lifecycle ended; cleanup/reconnect policy |

Do not log full payloads, credentials in handshake headers, or tokens in URIs. A Close reason can come from the server; treat it as **untrusted external input**, and never pass it directly into privileged UIs/alerts or unsanitized queries/logs.

## 12. Handling Normal Close, Network Errors, and Reconnect

### 12.1 Normal Close

A typical flow is the application actively calling `sendClose(WebSocket.NORMAL_CLOSURE, "")` or receiving Close from the peer. When Close is received, `onClose` records the code/reason, notifies dependents, and returns a completed stage or `null` to allow output closure per the contract. Users are not required to manually send a reciprocal Close in every case, because the Java WebSocket API handles Close/Pong per the protocol.

### 12.2 Abnormal Errors

Examples: dropped connection, decode error, listener callback throws an exception, receive stage completes exceptionally. `onError` receives a `Throwable` and signals termination. The handler must not throw further errors; record it once and fail pending promises. If business logic needs retries, create a new client socket; retries should use backoff + jitter as appropriate and must not blindly replay messages unconfirmed by the server.

### 12.3 Rejected Handshake

A server may return HTTP 401/403, 404, or not support WebSocket upgrades. When `buildAsync` completes exceptionally, handle handshake failures separately. If it is an auth failure, re-authenticate or fix permissions; do not reconnect infinitely with the same invalid credentials.

### 12.4 Timeouts

`WebSocket.Builder.connectTimeout` is a **connection-establishment timeout**, not a default keep-alive/idle timeout for the entire open WebSocket session. For long-lived sessions, implement bounded health checks/heartbeats and deadlines aligned with the product protocol. `sendPing` can send Pings and Java WebSocket auto-replies with Pong upon receiving Ping, but it does not automatically become a timeout/reconnect system unless configured by the application.

If the client calls `sendClose` and the peer never returns Close, build an application-level timer to `abort` after a reasonable threshold; do not block a callback with `Thread.sleep` to wait for the timer.

### 12.5 Security

Use `wss://` in production over the Internet to protect data in transit, verify endpoints/certificates, and send credentials/subprotocols only per the server contract. Do not allow externally controlled WebSocket URIs to arbitrarily target internal networks. Cap accumulated message sizes, validate schemas, and rate-limit reconnects/sends. Receiving a message from a WebSocket does not mean its data is trustworthy.

## 13. Contract Testing Matrix

| Case | Setup Step | Expected Result |
|---|---|---|
| Successful open | Server returns valid HTTP 101 handshake | `onOpen` first, at most once |
| Default `onOpen` | Not overridden | Calls `request(1)` by default behavior |
| Override `onOpen` without request | Server sends text | No `onText` until demand is granted |
| Single demand | `request(1)` when server already sent text | One receive callback allowed to run |
| Multiple fragments | Text message split with `last=false` | Must request more for each invocation |
| Close held back by demand | Text received without further request | `onClose` not called until new demand is granted |
| Normal Close | Server sends code 1000/reason `done` | `onClose` is final callback; input closed |
| Pending stage in `onClose` | Return incomplete future | Output stays open while waiting for stage (unless `sendClose`/`abort`) |
| Completed stage | Complete future returned by `onClose` | Output can close and send reciprocal Close |
| Client `sendClose` | Client actively sends Close 1000 | Output closes with send future; input may remain open |
| Listener `onText` throws | Intentional error | `onError`, both sides closed, no subsequent `onClose` |
| `onError` does not throw | Handler only logs/updates state/future | No undefined error behavior triggered |
| Server drops network abruptly | Close socket without Close frame | Error handling runs; do not fake a Close 1006 frame |
| HTTP 403 handshake | Server rejects upgrade | `buildAsync` future exceptional; do not wait for `onClose` |
| Illegal close code | Send forbidden code via `sendClose` | `IllegalArgumentException` per API |
| Reconnect | Close or error then create new connection | New WebSocket, new listener/state; never reuse closed socket |
| Multiple sockets sharing listener | Callbacks can interleave across sockets | State is isolated/synchronized |
| Async callback holds fragment reference | Stage completes before reading data | Risk of reading reclaimed buffer; copy beforehand |
| Graceful shutdown with silent peer | Client sends close and waits for deadline | `abort` per policy; do not block callback forever |

The examples in this lesson use latches and timeouts to avoid flaky tests. For real systems, in addition to unit/loopback tests, use a compliant WebSocket server supporting TLS, ping/pong, fragmentation, close codes, proxies, and multiple clients, while maintaining the **same test contract** for `onOpen`/`onClose`/`onError`.

## 14. Common Mistakes and Fixes

| Mistake | Consequence | Correct Approach |
|---|---|---|
| Overriding `onOpen` and forgetting `request(1)` | Connection opens yet receives no text/close callbacks | Grant initial demand |
| Treating `request(1)` as one complete message | Fragmented text may have unreceived parts | Check `last` and grant demand per invocation |
| Granting demand only for text and forgetting Close | `onClose` may never fire | Grant demand throughout the lifecycle |
| Assuming `onOpen` runs on `buildAsync`'s thread | State or UI update races | Never assume a fixed callback thread |
| Assuming `onClose` means both sides closed immediately | Output may wait on `CompletionStage` | Distinguish input and output |
| Returning a never-completing stage in `onClose` | Reciprocal closure never progresses | Use a deadline or complete the stage |
| Sending reciprocal Close twice manually | Redundant or invalid state operation | Understand Java's automatic reciprocity |
| Calling `sendClose` and assuming inbound is closed | Input may still be open | Wait for `onClose`/`onError` or timeout |
| Expecting `onClose(1006)` on network drop | Not a standard Close frame | Handle `onError`/transport errors |
| Catching errors only inside `onError` | Handshake failure may exist only in `buildAsync` future | Handle the WebSocket builder future too |
| Throwing an exception inside `onError` | Undefined WebSocket behavior | Handler must not throw; isolate logging errors |
| Trying to resend on a socket after `onError` | Both input/output are closed | Create a new socket and retry with backoff |
| Blocking inside a listener callback | Stalls all inbound events, risks deadlock | Keep handling brief; offload work to workers |
| Returning completed `onText` stage then keeping `CharSequence` to read later | Data may be reclaimed | Copy data before completing the stage |
| Sharing mutable listener state across sockets unsynchronized | Data race across sockets | Use per-socket state or thread-safe structures |
| Logging raw payloads/tokens/reasons | Sensitive data leaks | Sanitize/redact and bound logs |
| Using `ws://` for sensitive data over Internet | No TLS protection | Use `wss://` with valid TLS config |
| Measuring Close reason by char count instead of UTF-8 bytes | May exceed the 123-byte limit | Validate UTF-8 byte length and valid codes |

## 15. Exercises with Answers

**Exercise 1 — Which callback runs first?** A WebSocket builds successfully and opens. Which callback is guaranteed to be first?  
**Answer:** `onOpen`, invoked at most once. From there, the listener typically calls `request(1)` to receive data callbacks.

**Exercise 2 — Overriding the default.** You write `@Override onOpen` only to log and do not call `request`. The server has sent `"hi"`. Is `onText` guaranteed to be called?  
**Answer:** No. The initial receive counter is 0; you must call `request(n)` to grant receive turns.

**Exercise 3 — Two callbacks.** The server sends a text message in two fragments, `last=false` then `last=true`. Is `request(1)` enough for the entire message?  
**Answer:** No. It grants one receive invocation; you must grant demand for the next fragment.

**Exercise 4 — `onClose` has not arrived yet.** The listener finished receiving text and did not request more. The server sends Close. Why might `onClose` not run yet?  
**Answer:** `onClose` is a receive method and consumes demand; if the counter is 0, the callback is held back until a receive turn is granted.

**Exercise 5 — Input/output.** Inside `onClose`, what is `socket.isInputClosed()`? Is `isOutputClosed()` guaranteed to have the same value?  
**Answer:** Input is already closed. Output is not guaranteed: it may still wait on `onClose`'s `CompletionStage`, `sendClose`, or `abort`.

**Exercise 6 — Pending stage.** Why return an incomplete `CompletableFuture` from `onClose`?  
**Answer:** To delay Java WebSocket from closing output via reciprocal closure. Failing to complete the stage can stall connection closure; use a deadline/cleanup mechanism.

**Exercise 7 — `onError`.** `onError` is invoked after an exception thrown from `onText`. What states are input and output in? Will `onClose` follow?  
**Answer:** Both are closed; `onError` is the final callback for that WebSocket, with no `onClose` afterward.

**Exercise 8 — Rejected handshake.** The server returns HTTP 403 on opening handshake. You wait on `onError` without handling the `buildAsync` future. Is that right?  
**Answer:** No. `buildAsync` can complete exceptionally before a socket ever opens; you must handle the construction future.

**Exercise 9 — Normal close.** What does `sendClose(WebSocket.NORMAL_CLOSURE,"")` completing mean?  
**Answer:** Sending Close and closing the output side completed per the API; it does not prove input has closed or the peer committed business data.

**Exercise 10 — Do not throw.** Why should `onError` never throw an exception even if logging fails?  
**Answer:** The Javadoc specifies undefined behavior if `onError` throws; isolate logging/cleanup errors and report failure via application-level state/futures.

**Exercise 11 — Reconnect.** After `onError`, the application calls `socket.request(1)` to "recover" the connection. Is that valid?  
**Answer:** No. Both input and output are closed; create a new WebSocket connection under a retry policy.

**Exercise 12 — Reason.** Does a reason containing 123 Unicode characters always fit the close limit?  
**Answer:** No. The limit is 123 **UTF-8 bytes**; many characters occupy 2–4 bytes.

## 16. Official Documentation Still Relevant on Modern JDKs

- [Java SE 11 — WebSocket.Listener](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/WebSocket.Listener.html): `onOpen`, `onClose`, `onError`, `onText`/`onBinary`, `CompletionStage`, and callback sequentiality.
- [Java SE 11 — WebSocket](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/WebSocket.html): `request(n)`, `sendClose`, `abort`, `isInputClosed`, `isOutputClosed`, `NORMAL_CLOSURE`.
- [Java SE 11 — WebSocket.Builder](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/WebSocket.Builder.html): `buildAsync`, `connectTimeout`, handshake exception, headers/subprotocols.
- [Java SE 11 — HttpClient](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.html): `newWebSocketBuilder()`, connection configuration.
- [RFC 6455 — The WebSocket Protocol](https://www.rfc-editor.org/rfc/rfc6455): opening handshake, masking, data/control frames, Close status and reason.
- [Java SE 11 — CompletableFuture](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/concurrent/CompletableFuture.html): async completion, exception handling, and terminal signals.

**Practical rule:** `onOpen` signals opened, `request` grants receive turns, `onClose` signals Close received with input closed, and `onError` signals failure with both sides closed. Do not conflate these milestones. Mark work complete only when the corresponding protocol state and business conditions are verified; design separate handling for normal closure, handshake failure, and post-open errors.
