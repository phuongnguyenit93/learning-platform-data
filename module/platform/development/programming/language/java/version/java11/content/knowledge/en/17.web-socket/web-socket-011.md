# sendClose, abort, and Properly Closing Stateful WebSocket Connections (Java 11+)

**Parent Topic: WebSocket.** When using `java.net.http.WebSocket` (standard API since Java 11), closing a connection is not as simple as calling a `close()` method. WebSocket is a bidirectional protocol; Java tracks the **output side** and **input side** separately. `sendClose(...)` initiates an **orderly closure** using a Close control frame; `abort()` **abruptly closes both sides**. To terminate properly, an application must also handle `WebSocket.Listener.onClose(...)`, asynchronous interactions, and scenarios where the peer never replies with Close.

This lesson explains the exact Java 11 contract, close code/reason limits, state transitions, future management, graceful shutdown with deadlines, and tests against a small loopback WebSocket server. The APIs used remain supported on modern Java.

## 1. A WebSocket Has Two Independent Closing Directions

Java defines each WebSocket as having an **input side** and an **output side**. Each side can be open or closed. Once a side is closed, it **cannot be reopened** on that same WebSocket.

- **Input open:** the client can still receive events from the server via `WebSocket.Listener`.
- **Output open:** the client can still send text, binary, ping, pong, or an appropriate Close frame.
- **Output closed:** normal data frames can no longer be sent; new send calls will not succeed as they do when open.
- **Input closed:** no further messages will be received from the peer on that WebSocket.
- **Both sides closed:** that WebSocket has ended; reconnecting requires creating a new WebSocket via the builder.

Check with two methods:

```java
boolean inputClosed = webSocket.isInputClosed();
boolean outputClosed = webSocket.isOutputClosed();
```

This is an illustrative snippet with `webSocket` of type `java.net.http.WebSocket`. There is no single `webSocket.isClosed()` method covering both directions in this API.

| `isInputClosed()` | `isOutputClosed()` | Interpretation |
| :---: | :---: | --- |
| `false` | `false` | Still receiving and still sending |
| `false` | `true` | Output closed, **may still be waiting for peer's Close** |
| `true` | `false` | Peer sent Close; output may still be processing reply per `onClose` |
| `true` | `true` | Both directions closed |

These two checks are **instantaneous snapshots at call time**, not synchronization locks. In multithreaded apps, state may change right after `if (!webSocket.isOutputClosed())`; code must still handle errors or failed futures on send operations.

### Close Handshake Diagram

```text
Client                                      Server
  |                                            |
  |             (exchanging data)              |
  |                                            |
  |------ Close(code=1000, reason="") -------->|
  |       client output: closed                |
  |       client input:  open                  |
  |                                            |
  |<----- Close(code=1000, reason="") ---------|
  |       client input: closed                 |
  |                                            |
  +-- both input and output closed ----------->+
```

This is the **ideal progression when the client initiates closure and the server replies**. A WebSocket peer may initiate Close first, or both ends may send Close nearly simultaneously. Never assume "Close sent successfully" equals "reciprocal Close already received".

## 2. sendClose(int statusCode, String reason): Orderly Output Closure

Java 11 signature:

```java
CompletableFuture<WebSocket> sendClose(int statusCode, String reason);
```

This method initiates sending a WebSocket **Close control frame** carrying a code and reason. It returns a `CompletableFuture<WebSocket>`:

- The future **completes normally** when sending the Close frame finishes.
- The future **completes exceptionally** if sending fails (e.g., I/O error, output already closed, invalid status/reason).
- Per the Javadoc, except when invalid arguments cause the future to fail with `IllegalArgumentException` or `NullPointerException` occurs, the **output** side becomes closed under the `sendClose` contract, even if another send error happens.
- **The input side may stay open**, waiting for the peer to send Close, or until `abort()` or an error closes it.

Common usage:

```java
webSocket.sendClose(WebSocket.NORMAL_CLOSURE, "")
        .orTimeout(5, TimeUnit.SECONDS)
        .join();
```

This illustrative snippet requires importing `java.net.http.WebSocket` and `java.util.concurrent.TimeUnit`. `WebSocket.NORMAL_CLOSURE` has the value **1000**. `CompletableFuture.orTimeout` was added in Java 9, so it is compatible with Java 11.

**Important limitation:** This future indicates **Close was sent**, **not** that a reciprocal Close was received or both sides are closed. Calling `join()` on that future alone does not guarantee the entire connection has finished closing.

## 3. abort(): Abruptly Closing Input and Output

Signature:

```java
void abort();
```

`abort()` closes both sides of the WebSocket **immediately per contract**. Once `abort()` returns, both `isInputClosed()` and `isOutputClosed()` are `true`. Any pending send calls may fail with `IOException`; calling `abort()` again has no effect.

**Core differences:**

| Criterion | `sendClose(...)` | `abort()` |
| --- | --- | --- |
| Nature | Sends WebSocket Close frame, closes output side in order | Abruptly closes both sides |
| Protocol Close exchange? | Yes, if sendable | Does not guarantee completing close handshake |
| Return type | `CompletableFuture<WebSocket>` | `void` |
| Input still open after call? | **May remain open** awaiting reply | No; input is closed when `abort()` returns |
| Pending sends | May complete or fail per state/I/O order | Fail with `IOException` |
| Appropriate when | Normal session termination | Timeouts, fatal errors, unresponsive peer, urgent resource cleanup |

Do not call `abort()` right after every `sendClose()` and call it graceful closure: doing so can cancel receiving the reciprocal Close. The better flow is **`sendClose` → wait for peer Close with deadline → `abort` if unable to complete**.

Also do not assume `abort()` guarantees `Listener.onClose(...)` will run. `onClose` corresponds to a **received Close message**, whereas `abort` is an abrupt shutdown. On errors, the listener may receive `onError`; do not rely on a specific callback after your own code calls `abort` to resolve every promise.

## 4. Close Codes and Reasons Have Specific Rules

WebSocket Close frames do not use **HTTP status codes** like 200/404/500. They use WebSocket closure codes.

`WebSocket.NORMAL_CLOSURE` is **1000**, indicating normal closure. In Java 11:

- `statusCode` passed to `sendClose` must be in the range **1000–4999**.
- The Javadoc explicitly specifies that codes **1002, 1003, 1006, 1007, 1009, 1010, 1012, 1013, 1015** are invalid when passed to this method.
- Behavior with certain other codes depends on implementation; do not treat arbitrary numbers in the range as custom app codes, nor conflate RFC-defined codes with what the Java 11 API permits sending.
- Per RFC 6455, **1005, 1006, and 1015 are reserved status-description codes and must not be sent literally on the wire**. Regardless of per-implementation handling, avoid passing these codes to `sendClose`.
- For normal closure, use **`WebSocket.NORMAL_CLOSURE` and `""`**. Use other codes only when both the application contract and the JDK permit them.

**The `reason` limit is 123 UTF-8 bytes, NOT 123 Java characters.** A Close control frame is at most 125 bytes: 2 bytes for the status code and up to 123 bytes for the reason.

| Reason | UTF-16 Characters (`length()`) | UTF-8 Length |
| --- | :---: | :---: |
| `"ok"` | 2 | 2 bytes |
| `"đóng"` | 4 | 6 bytes |
| 30× emoji `😀` | 60 | 120 bytes |
| 31× emoji `😀` | 62 | 124 bytes — **exceeds limit** |

### Standalone Runnable Example: `CloseReasonBytes.java`

```java
import java.nio.charset.StandardCharsets;

public class CloseReasonBytes {
    private static int bytes(String text) {
        return text.getBytes(StandardCharsets.UTF_8).length;
    }

    public static void main(String[] args) {
        String shortText = "đóng";
        String within = "😀".repeat(30);
        String tooLong = "😀".repeat(31);

        System.out.println("Vietnamese chars: " + shortText.length());
        System.out.println("Vietnamese bytes: " + bytes(shortText));
        System.out.println("30 emoji bytes: " + bytes(within));
        System.out.println("31 emoji bytes: " + bytes(tooLong));
        System.out.println("30 eligible: " + (bytes(within) <= 123));
        System.out.println("31 eligible: " + (bytes(tooLong) <= 123));
    }
}
```

```bash
javac --release 11 -encoding UTF-8 CloseReasonBytes.java
java CloseReasonBytes
```

```text
Vietnamese chars: 4
Vietnamese bytes: 6
30 emoji bytes: 120
31 emoji bytes: 124
30 eligible: true
31 eligible: false
```

This tests the **byte length of the reason**, not a replacement for `sendClose`'s actual validation. Passing an invalid reason can cause Java 11 to fail the send future exceptionally with `IllegalArgumentException`. Never allow untrusted users to supply arbitrary codes/reasons exceeding the limit; also never place tokens, credentials, or sensitive internal details inside wire-transmitted reasons.

## 5. onClose: Recording Close from the Peer

`WebSocket.Listener` provides the callback:

```java
CompletionStage<?> onClose(
        WebSocket webSocket, int statusCode, String reason);
```

This is the callback **when a Close message is received from the peer**. Per the Javadoc:

1. When `onClose` begins, **input is already closed**.
2. This is the **final call** from that WebSocket to the listener.
3. If **output is not yet closed**, the `CompletionStage` returned by the listener determines when WebSocket is allowed to close output. Returning `null` is treated as immediately completed.
4. If the program wants to reply with a specific allowed code/reason, it may call `sendClose(...)` inside `onClose` per the contract. Never return a stage that hangs forever: that can prevent output from closing.
5. If output was **already** closed because the client previously called `sendClose`, receiving `onClose` completes the bidirectional closure.

Example of a listener that records the close code:

```java
static final class CloseListener implements WebSocket.Listener {
    final CompletableFuture<Integer> peerClose = new CompletableFuture<>();

    @Override
    public void onOpen(WebSocket ws) {
        ws.request(1);
    }

    @Override
    public CompletionStage<?> onText(
            WebSocket ws, CharSequence data, boolean last) {
        ws.request(1);
        return null;
    }

    @Override
    public CompletionStage<?> onClose(
            WebSocket ws, int code, String reason) {
        peerClose.complete(code);
        return null;
    }

    @Override
    public void onError(WebSocket ws, Throwable error) {
        peerClose.completeExceptionally(error);
    }
}
```

This is an **illustrative nested class declaration**, requiring imports for `WebSocket`, `CompletableFuture`, and `CompletionStage` inside a Java class. `ws.request(1)` is essential: Java WebSocket uses a **receive callback demand counter** for receive methods, including `onClose`. The listener must keep requesting callbacks while handling data and awaiting Close.

Do not confuse `request(1)` with "reading one byte": it permits **one receive callback** (text can be fragmented; Close is a single callback). `onOpen` and `onError` do not consume the receive counter. Once `onClose` or `onError` has occurred, no further callbacks arrive from that same WebSocket.

## 6. onError Differs from onClose

`onClose` and `onError` both end the callback stream on a WebSocket, yet they are not the same:

- **`onClose(ws, code, reason)`:** a Close control frame arrived from the peer; input is closed, and code/reason reflect the received message.
- **`onError(ws, Throwable)`:** reports an operational or callback error. When this callback starts, both input and output are already closed per contract; no peer Close code is guaranteed to exist.
- `onError` is not a guarantee that an application-initiated `abort()` will **always** generate this callback. During cleanup, ensure application close futures complete even if the listener receives no further callbacks.
- Never throw an exception from `onError`. The Javadoc notes behavior when `onError` itself throws is undefined; record it, complete promises, and clean up resources separately.

Do not wait indefinitely for `onClose` while the peer lost connectivity or was aborted. Always design a deadline and a clear error path for all application-layer futures.

## 7. Future Semantics: "Sent" Differs from "Received"

When calling:

```java
CompletableFuture<WebSocket> sent =
        ws.sendClose(WebSocket.NORMAL_CLOSURE, "");

sent.thenRun(() -> System.out.println("Close frame was sent"));
```

The `sent` future is **not** the future for the peer sending a reciprocal Close. It tracks only the **client-side Close send operation**. To know when the peer replied, create a separate `CompletableFuture` and complete it inside `Listener.onClose` as in the previous section.

Distinguish three milestones:

| Milestone | Signal Source | What You Can Conclude |
| --- | --- | --- |
| Close send future completes normally | `sendClose(...)` | Client-side Close frame finished sending |
| Listener receives `onClose` | Peer sent Close | Client input side is closed |
| `isInputClosed() && isOutputClosed()` | Bidirectional state | That WebSocket can no longer send or receive |

Use `CompletableFuture.orTimeout(...)` or an equivalent deadline tool to avoid waiting forever. **Note:** `orTimeout` only completes the awaited future exceptionally on expiry; it **does not automatically call `ws.abort()`**. If the system must actually release resources on timeout, proactively abort or close per policy.

## 8. Complete Client Example: sendClose Followed by Bounded Wait for Reply

This example requires a running WebSocket server at the supplied URI, such as `ws://127.0.0.1:8080/ws`. The server must accept one text message and reply to the Close handshake. Because it depends on an external server, **it has no fixed stdout**; a self-contained local test with deterministic output follows in the next section.

### File `WebSocketGracefulClient.java`

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.WebSocket;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.TimeUnit;

public class WebSocketGracefulClient {
    static final class Listener implements WebSocket.Listener {
        final CompletableFuture<Integer> peerClose =
                new CompletableFuture<>();

        @Override
        public void onOpen(WebSocket ws) {
            ws.request(1);
        }

        @Override
        public CompletionStage<?> onText(
                WebSocket ws, CharSequence data, boolean last) {
            ws.request(1);
            return null;
        }

        @Override
        public CompletionStage<?> onClose(
                WebSocket ws, int code, String reason) {
            peerClose.complete(code);
            return null;
        }

        @Override
        public void onError(WebSocket ws, Throwable error) {
            peerClose.completeExceptionally(error);
        }
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                    "Usage: java WebSocketGracefulClient ws://host/path");
        }

        Listener listener = new Listener();
        WebSocket ws = HttpClient.newHttpClient()
                .newWebSocketBuilder()
                .connectTimeout(Duration.ofSeconds(5))
                .buildAsync(URI.create(args[0]), listener)
                .orTimeout(5, TimeUnit.SECONDS)
                .join();

        try {
            ws.sendText("hello", true)
                    .orTimeout(5, TimeUnit.SECONDS).join();

            ws.sendClose(WebSocket.NORMAL_CLOSURE, "")
                    .orTimeout(5, TimeUnit.SECONDS).join();

            int code = listener.peerClose
                    .orTimeout(5, TimeUnit.SECONDS).join();

            System.out.println("peer close code: " + code);
            System.out.println("both directions closed: "
                    + (ws.isInputClosed() && ws.isOutputClosed()));
        } finally {
            if (!ws.isInputClosed() || !ws.isOutputClosed()) {
                ws.abort();
            }
        }
    }
}
```

Compile:

```bash
javac --release 11 -encoding UTF-8 WebSocketGracefulClient.java
```

Run against an actual WebSocket server:

```bash
java WebSocketGracefulClient ws://127.0.0.1:8080/ws
```

**Mechanism:** `sendText("hello", true)` finishes a text message; next it sends Close. A separate future in the listener waits for the reciprocal Close. `finally` uses `abort()` as the cleanup path if both directions are not yet closed—for example, if the server failed to return Close or an operation failed.

**Example limitations:** `buildAsync(...).join()` occurs **before** the `try` block because there is no WebSocket to abort if connecting fails. This deadline applies to connection setup, not as a substitute for full application heartbeats/idle timeouts. If the server sends Close before the client calls `sendClose`, send futures may fail; the caller must define handling policy instead of trying to keep sending.

## 9. Local Integration Test: Observing Both Graceful Close and Abort

To verify the **actual state of Java 11 WebSocket** without depending on the Internet, we use a minimal WebSocket server on loopback. This server exists solely as a fixture: it reads the HTTP opening handshake, sends `101 Switching Protocols`, receives a **masked Close frame** from the Java client, and then:

- In the **graceful** run, replies with Close frame code 1000.
- In the **unresponsive** run, holds the connection open so the client observes `sendClose` **only closed output** and explicitly calls `abort()`.

The test server deliberately omits full RFC 6455 support (multiple messages, fragmentation, extensions, compression, etc.). **Do not use it as a production WebSocket server.** Its advantage is verifying the close handshake with zero external dependencies.

### File `LocalWebSocketCloseTest.java`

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
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.Base64;
import java.util.Locale;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.TimeUnit;

public class LocalWebSocketCloseTest {
    private static final String MAGIC =
            "258EAFA5-E914-47DA-95CA-C5AB0DC85B11";

    static String readLine(InputStream in) throws IOException {
        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        while (true) {
            int ch = in.read();
            if (ch < 0) {
                throw new EOFException("HTTP handshake ended");
            }
            if (ch == '\n') {
                byte[] data = bytes.toByteArray();
                int len = data.length;
                if (len > 0 && data[len - 1] == '\r') {
                    len--;
                }
                return new String(data, 0, len,
                        StandardCharsets.US_ASCII);
            }
            if (bytes.size() >= 8192) {
                throw new IOException("Header line too long");
            }
            bytes.write(ch);
        }
    }

    static void handshake(InputStream in, OutputStream out)
            throws Exception {
        String start = readLine(in);
        if (!start.startsWith("GET ")) {
            throw new IOException("Not a WebSocket opening GET");
        }

        String key = null;
        while (true) {
            String line = readLine(in);
            if (line.isEmpty()) {
                break;
            }
            if (line.toLowerCase(Locale.ROOT)
                    .startsWith("sec-websocket-key:")) {
                key = line.substring(line.indexOf(':') + 1).trim();
            }
        }

        if (key == null) {
            throw new IOException("Missing Sec-WebSocket-Key");
        }

        byte[] digest = MessageDigest.getInstance("SHA-1").digest(
                (key + MAGIC).getBytes(StandardCharsets.US_ASCII));
        String accept = Base64.getEncoder().encodeToString(digest);

        String reply = "HTTP/1.1 101 Switching Protocols\r\n"
                + "Upgrade: websocket\r\n"
                + "Connection: Upgrade\r\n"
                + "Sec-WebSocket-Accept: " + accept + "\r\n\r\n";

        out.write(reply.getBytes(StandardCharsets.US_ASCII));
        out.flush();
    }

    static int readClientCloseCode(InputStream in) throws IOException {
        int first = in.read();
        int second = in.read();

        if (first != 0x88 || second < 0 || (second & 0x80) == 0) {
            throw new IOException("Expected masked final Close frame");
        }

        int length = second & 0x7F;
        if (length < 2 || length > 125) {
            throw new IOException("Invalid Close frame length");
        }

        byte[] mask = in.readNBytes(4);
        byte[] payload = in.readNBytes(length);
        if (mask.length != 4 || payload.length != length) {
            throw new EOFException("Truncated Close frame");
        }

        int hi = (payload[0] ^ mask[0]) & 0xFF;
        int lo = (payload[1] ^ mask[1]) & 0xFF;
        return (hi << 8) | lo;
    }

    static final class MiniServer implements AutoCloseable {
        final ServerSocket listener;
        final boolean replyWithClose;
        final CompletableFuture<Integer> received =
                new CompletableFuture<>();

        MiniServer(boolean replyWithClose) throws IOException {
            this.replyWithClose = replyWithClose;
            listener = new ServerSocket(0, 1,
                    InetAddress.getByName("127.0.0.1"));

            Thread serverThread = new Thread(
                    this::serve, "mini-websocket-server");
            serverThread.setDaemon(true);
            serverThread.start();
        }

        void serve() {
            try (Socket socket = listener.accept()) {
                socket.setSoTimeout(5000);
                InputStream in = socket.getInputStream();
                OutputStream out = socket.getOutputStream();
                handshake(in, out);

                int code = readClientCloseCode(in);
                received.complete(code);

                if (replyWithClose) {
                    // FIN + opcode Close, 2-byte code 1000.
                    out.write(new byte[] {
                            (byte) 0x88, 0x02, 0x03, (byte) 0xE8
                    });
                    out.flush();
                } else {
                    // Wait for client abort/close; do not reply with Close.
                    while (in.read() != -1) {
                        // No further data frames in this fixture.
                    }
                }
            } catch (Throwable error) {
                received.completeExceptionally(error);
            }
        }

        URI uri() {
            return URI.create("ws://127.0.0.1:"
                    + listener.getLocalPort() + "/test");
        }

        @Override
        public void close() throws IOException {
            listener.close();
        }
    }

    static final class CloseListener implements WebSocket.Listener {
        final CompletableFuture<Integer> peerClose =
                new CompletableFuture<>();

        @Override
        public void onOpen(WebSocket ws) {
            ws.request(1);
        }

        @Override
        public CompletionStage<?> onClose(
                WebSocket ws, int code, String reason) {
            peerClose.complete(code);
            return null;
        }

        @Override
        public void onError(WebSocket ws, Throwable error) {
            peerClose.completeExceptionally(error);
        }
    }

    static WebSocket connect(
            HttpClient client, MiniServer server, CloseListener observer) {
        return client.newWebSocketBuilder()
                .buildAsync(server.uri(), observer)
                .orTimeout(5, TimeUnit.SECONDS)
                .join();
    }

    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newHttpClient();

        try (MiniServer server = new MiniServer(true)) {
            CloseListener observer = new CloseListener();
            WebSocket ws = connect(client, server, observer);

            ws.sendClose(WebSocket.NORMAL_CLOSURE, "demo")
                    .orTimeout(5, TimeUnit.SECONDS).join();

            int peerCode = observer.peerClose
                    .orTimeout(5, TimeUnit.SECONDS).join();
            int sentCode = server.received
                    .orTimeout(5, TimeUnit.SECONDS).join();

            System.out.println("graceful peer code: " + peerCode);
            System.out.println("graceful sent code: " + sentCode);
            System.out.println("graceful both closed: "
                    + (ws.isInputClosed() && ws.isOutputClosed()));
        }

        try (MiniServer server = new MiniServer(false)) {
            CloseListener observer = new CloseListener();
            WebSocket ws = connect(client, server, observer);

            ws.sendClose(WebSocket.NORMAL_CLOSURE, "")
                    .orTimeout(5, TimeUnit.SECONDS).join();
            server.received.orTimeout(5, TimeUnit.SECONDS).join();

            System.out.println("output closed: "
                    + ws.isOutputClosed());
            System.out.println("input still open: "
                    + !ws.isInputClosed());

            ws.abort();
            ws.abort(); // Second call does nothing.
            System.out.println("abort both closed: "
                    + (ws.isInputClosed() && ws.isOutputClosed()));
        }
    }
}
```

```bash
javac --release 11 -encoding UTF-8 LocalWebSocketCloseTest.java
java LocalWebSocketCloseTest
```

Expected stdout when loopback sockets are allowed and both runs succeed:

```text
graceful peer code: 1000
graceful sent code: 1000
graceful both closed: true
output closed: true
input still open: true
abort both closed: true
```

**Explanation:**

1. In the first run, `sendClose` sent code 1000, the fixture server read the masked Close frame, and returned Close 1000. The listener received `onClose`, so both sides of the client closed.
2. In the second run, the server received Close yet **did not send a Close reply**; the Java client closed output while keeping input open. `abort()` closed both sides, and the second call was a no-op.
3. `MiniServer` is solely for testing; it lacks origin validation, general data handling, and production server resource controls.
4. The server uses a daemon thread per fixture; environments forbidding loopback connections may fail the example, which is not evidence that `sendClose` is broken.
5. In production, always use `wss://` when possible and verify TLS/certificates properly. `ws://127.0.0.1` here is strictly for loopback testing.

## 10. Closing with a Deadline: An Escape Hatch Is Mandatory

A long-lived application needs a deadline-bounded procedure because a peer may crash, lose connectivity, or fail to return Close. Typical workflow:

1. **Stop accepting new data messages** for the closing session. With multiple producers, lock application state to prevent races.
2. **Wait for critical in-flight messages to finish sending**, up to a reasonable deadline. Avoid calling `sendClose` before finishing a fragmented text/binary message sequence.
3. **Call `sendClose(WebSocket.NORMAL_CLOSURE, "")`** and observe the send-Close future.
4. **Wait for `Listener.onClose`** or `onError`, with per-step/overall deadlines.
5. On timeout, failed operation, or inability to finish, call **`abort()`** to clean up resources.
6. **Complete application promises/states** so waiters do not hang; log termination status and never claim Close was received when it was only sent.

### Reusable Class: `GracefulCloseWithDeadline.java`

This is a **compilable** utility class for Java 11 with no `main`. It assumes a listener-managed `CompletionStage<?> peerClose` that completes normally on `onClose` and exceptionally if `onError` occurs.

```java
import java.net.http.WebSocket;
import java.time.Duration;
import java.util.Objects;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.TimeUnit;

public final class GracefulCloseWithDeadline {
    private GracefulCloseWithDeadline() {
    }

    public static CompletableFuture<Void> close(
            WebSocket ws, CompletionStage<?> peerClose, Duration timeout) {
        Objects.requireNonNull(ws);
        Objects.requireNonNull(peerClose);
        Objects.requireNonNull(timeout);
        if (timeout.isZero() || timeout.isNegative()) {
            throw new IllegalArgumentException("timeout must be positive");
        }

        CompletableFuture<WebSocket> sent = ws.isOutputClosed()
                ? CompletableFuture.completedFuture(ws)
                : ws.sendClose(WebSocket.NORMAL_CLOSURE, "");

        CompletableFuture<Void> peer = peerClose
                .toCompletableFuture()
                .thenApply(ignored -> (Void) null);

        CompletableFuture<Void> finished = sent.thenCombine(
                peer, (socket, ignored) -> (Void) null);

        return finished
                .orTimeout(timeout.toMillis(), TimeUnit.MILLISECONDS)
                .whenComplete((ignored, failure) -> {
                    if (failure != null) {
                        ws.abort();
                    }
                });
    }
}
```

```bash
javac --release 11 -encoding UTF-8 GracefulCloseWithDeadline.java
```

Integration example given `WebSocket ws`, `CloseListener listener`, and `Duration` imported:

```java
GracefulCloseWithDeadline.close(
        ws, listener.peerClose, Duration.ofSeconds(5)).join();
```

**Important points when applying:**

- `thenCombine` waits for **two conditions**: normal completion of the send-Close future and normal completion of the receive-Close stage.
- `orTimeout` sets a deadline on the combined future, **without closing the socket itself**; `whenComplete` calls `abort()` on failure.
- If `onError` fails the stage or `sendClose` fails, the WebSocket is also cleaned up via `abort`.
- `isOutputClosed` is a snapshot; if output changes state right at the call, the send future may fail and the cleanup branch handles it.
- `timeout.toMillis()` can become 0 for sub-millisecond durations or overflow for huge values; in real apps, clamp timeouts to a sensible range (e.g., 1–60 seconds).
- This reflects a **single-close-per-session policy**. If multiple threads invoke close concurrently, coordinate idempotency at the application layer, such as storing one shared close future per session.
- When the peer initiates Close first, the listener may automatically close output before you call the utility; account for state and avoid waiting on a pointless `sendClose`.

## 11. onClose Replying with a Custom Code and the Risk of Incomplete CompletionStage

By default, `WebSocket.Listener.onClose` returns `null`, signaling output may close immediately. If the application wants to send a Close with an allowed code/reason itself, the Javadoc permits calling `sendClose` directly **inside the callback**:

```java
@Override
public CompletionStage<?> onClose(
        WebSocket ws, int code, String reason) {

    if (ws.isOutputClosed()) {
        return null;
    }
    return ws.sendClose(WebSocket.NORMAL_CLOSURE, "");
}
```

This is an illustrative snippet inside `WebSocket.Listener`. It assumes `CompletionStage` is imported. The `sendClose` future completes when the Close frame is sent; returning it as the callback's stage expresses that the listener finishes the reply action before closing completes. Never throw unhandled errors from the listener.

**Warning:** Never return a `CompletableFuture` from `onClose` that never completes without explicit intent and a cleanup mechanism; per the Javadoc, doing so can **prevent the output side from closing**. The application must manage completion or explicitly send Close/abort per contract.

**Peer closes first:** When Close arrives, input is already closed. If output is not yet closed, the application should let the listener mechanism or `sendClose` reply appropriately; never send more data messages before replying to Close. If output was already closed earlier, do not send Close a second time.

## 12. Send State and Ordering of Pending Messages

Common pitfalls:

- `sendText(data, false)` indicates an **unfinished text message**. If a message is fragmented, terminate it properly with `sendText(..., true)` before closing along the proper business flow.
- `sendText`/`sendBinary`/`sendPing`/`sendPong` all return futures. Never fire off sends in bulk and assume business ordering when multiple producers race.
- `sendClose` closes output per contract. Data send operations **after output closes** do not succeed; handle exceptional futures rather than treating the data as sent.
- `abort` can fail pending sends. Never ignore failed futures or treat them as received by the peer.
- Sending a close request **does not guarantee prior sent data has been processed by the peer application**. If business logic requires delivery/commit confirmation, require an **application-level ACK before closing**.
- Listener callbacks on a **single WebSocket** run sequentially without overlap, yet callbacks across **different WebSockets** can run concurrently. State shared across sessions must be synchronized properly.
- Closing a WebSocket session and **reconnecting** requires building a new WebSocket; there is no `reopen()` on a closed session.

### Action Selection Table by Scenario

| Scenario | Handling |
| --- | --- |
| User clicks Disconnect normally | Stop new sends → `sendClose(1000,"")` → wait for `onClose` with deadline |
| Server sends Close first | Receive `onClose`; if custom reply needed, use callback/`sendClose` per contract |
| Client sent Close, peer never replies | Timeout → `abort()` and record incomplete handshake closure |
| Fatal I/O error | Record `onError`/exceptional future, clean up resources; `abort` as needed |
| Multiple threads request close simultaneously | Coordinate one shared close future/state |
| App shutting down with unsent data | Decide controlled drain vs. drop, then close with deadline |
| Invalid Close code or reason | Fix arguments; do not bypass API checks |
| Reconnect requested | Create a new WebSocket and a fresh state machine |

## 13. Test Scenarios and Common Mistakes

### Cases to Test

| Test Case | Setup | Expected Outcome |
| --- | --- | --- |
| Bidirectional graceful close | Server sends reciprocal Close | `onClose` recorded, both closed flags are `true` |
| Silent peer after Close | Server holds socket open | `isOutputClosed()==true`, input may stay open; timeout/abort closes both |
| Repeated `abort()` | Call twice | No error or change after the first call |
| Invalid Close status | Pass out-of-range or forbidden code | `IllegalArgumentException` per API |
| Reason > 123 UTF-8 bytes | String with many emojis | Argument error; do not measure with `String.length()` |
| Output already closed | Call new data/Close send | Future can complete exceptionally with `IOException` |
| Peer closes first | Server sends unexpected Close | Input closes and listener stops receiving messages |
| `onError` | Sever network / improper connection drop | Error path releases waiters; never misreport as graceful |
| Timeout waiting for peer | No Close reply | Task does not hang forever; `abort` called per policy |
| Multiple producers | Sending while closing | No lost business ACKs from races; state coordinated |

### Common Mistakes

1. **Calling `sendClose` and assuming both sides closed.** Input may still be open; wait on listener or timeout/abort.
2. **Calling `abort` immediately after `sendClose` every time.** Defeats the graceful handshake; use `abort` as fallback.
3. **Waiting on `sendClose(...).join()` without a timeout.** Peer/network may hang; enforce deadlines and cleanup.
4. **Using `String.length()` to validate close reason.** The limit is measured in UTF-8 bytes.
5. **Sending code 1006 thinking it is a valid "abnormal closure" code to send.** It is reserved and rejected by Java 11.
6. **Confusing WebSocket code 1000 with HTTP 200.** Two completely different code spaces.
7. **Not calling `request(n)` in the listener.** Receive callbacks, including `onClose`, can go undelivered when demand is 0.
8. **Believing `onError` will always fire after calling `abort` yourself.** Never rely on an unguaranteed callback as the sole cleanup path.
9. **Returning a never-completing stage from `onClose`.** Can stall output closure indefinitely.
10. **Failing to manage pending sends.** `abort()` can fail pending send futures; observe and complete them cleanly.
11. **Assuming checking `isOutputClosed` before sending eliminates all races.** It is only a snapshot; async error handling is still required.
12. **Reusing a closed WebSocket.** Always create a new connection to reconnect.

## 14. Practice Questions

**A.** `sendClose(1000,"")`'s future completes normally. Can the client conclude a Close was received from the peer?

**B.** After `sendClose`, if `isOutputClosed()==true` yet `isInputClosed()==false`, what is happening?

**C.** Is calling `abort()` the same as a normal Close exchange?

**D.** Is `sendClose(1006,"")` a valid way to signal "abnormal close"?

**E.** Is a reason string of 31 `😀` emojis valid just because `String.length()==62`?

**F.** Is `onClose` guaranteed to be invoked after the program calls `abort` itself?

**G.** To receive a Close message via `Listener`, do you need to maintain receive demand with `request(n)`?

**H.** If `onClose` returns a stage that never completes while output is still open, what can happen?

**I.** If no business ACK was received for a sent command, does a successful `sendClose` prove the server processed the command?

**Answers:** A. Not yet; it only proves the client-side Close was sent. B. Output is closed while still waiting for input to end, typically via peer Close. C. No, `abort` abruptly closes both sides. D. No, code 1006 is forbidden in Java 11. E. No, 31 emojis take 124 UTF-8 bytes, exceeding 123. F. No; `onClose` is for received Close frames. G. Yes, the request counter governs receive callbacks. H. It can delay output closure indefinitely. I. No, business ACKs are a separate mechanism.

## 15. Implementation Checklist

- **State model:** Maintain an application-level closing flag/state and a shared close future for callers, preventing new sends once shutdown starts.
- **Close reason:** Code per contract; normally `WebSocket.NORMAL_CLOSURE` and empty string; 123 UTF-8 byte cap.
- **Operation futures:** Track data-send futures, `sendClose`, and peer `onClose` promises as **distinct events**.
- **Inbound demand:** Listener calls `request(n)` sensibly; never drop `onClose` by failing to request receive callbacks.
- **Deadline:** Waiting on the peer has a deadline; `orTimeout` does not automatically abort the WebSocket.
- **Error path:** Complete error futures/promises and release resources; never swallow `onError`, never fake a successful Close.
- **Fallback:** Call `abort()` after deadline or fatal error; do not use it in place of normal graceful close.
- **Security:** For real systems, prefer `wss://`, validate TLS properly, and restrict targets; never log close reasons containing secrets.
- **Tests:** Cover at least graceful close, silent peer, abort, invalid close code/reason, multi-thread races, and application-level ACK.
- **Compatibility:** Use standard `java.net.http.WebSocket` from Java 11, avoiding old incubator APIs.

## Official Documentation

- [Java SE 11 — WebSocket: sendClose, abort, input/output states, request](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/WebSocket.html).
- [Java SE 11 — WebSocket.Listener: onClose, onError, CompletionStage](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/WebSocket.Listener.html).
- [Java SE 11 — WebSocket.Builder: buildAsync, connectTimeout](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/WebSocket.Builder.html).
- [Java SE 25 — WebSocket API continues to be maintained](https://docs.oracle.com/en/java/javase/25/docs/api/java.net.http/java/net/http/WebSocket.html).
- [RFC 6455 — The WebSocket Protocol: Closing Handshake and status codes](https://www.rfc-editor.org/rfc/rfc6455).
