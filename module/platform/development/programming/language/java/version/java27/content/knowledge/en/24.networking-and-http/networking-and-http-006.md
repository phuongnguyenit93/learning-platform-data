# WebSocket Client and Demand-Controlled Message Handling in Java 27

WebSocket is a **bidirectional** data exchange protocol over a long-lived connection. After establishing a connection via an opening handshake, client and server can send text messages, binary messages, and control frames in both directions. It fits real-time notifications, live price tickers, interactive apps, and state synchronization.

In **Java SE 27**, the standard WebSocket client API lives in the `java.net.http` module. Unlike typical unbounded callback programming, this API features **receive demand control**: the program must call `WebSocket.request(n)` to grant permission to invoke receive callbacks. One unit of demand represents **one callback invocation**, not one complete message or a fixed byte count.

This lesson belongs to the **Networking and HTTP** chapter and covers current Java 27 APIs: `HttpClient`, `WebSocket`, `WebSocket.Builder`, `WebSocket.Listener`, `CompletableFuture`, `CompletionStage`, and `ByteBuffer`. Focus areas include demand-controlled reception, message fragmentation, memory safety, asynchronous processing, connection closing, and production-ready design.

## 1. How Does WebSocket Differ from HTTP Request/Response?

With standard HTTP, a client sends one request and receives a matching response. With WebSocket, the client opens a session, after which either side can proactively send multiple messages.

~~~text
HTTP:
Client --- request ---> Server
Client <-- response --- Server

WebSocket:
Client --- opening handshake ---> Server
Client <-- success ---------------- Server
Client --- text/binary -----------> Server
Client <--- text/binary ----------- Server
Client <--- Ping ------------------ Server
Client --- Pong ------------------> Server
Client <--- Close ----------------- Server
~~~

WebSocket is not synonymous with HTTP streaming. It has its own framing, message typing, ping/pong, and close procedure. WebSocket only transports payloads: **JSON schemas, authentication, access control, message IDs, and processing rules** are the application's responsibility.

### 1.1. ws and wss

| Scheme | Meaning | Usage |
|---|---|---|
| `ws://` | WebSocket not protected by TLS | Local development or otherwise protected environments |
| `wss://` | WebSocket using TLS | Production connections and transmitting sensitive data |

Examples:

~~~text
ws://localhost:8080/events
wss://stream.example.org/v1/events
~~~

In production, prefer `wss://` with valid TLS certificates. TLS does not replace application authentication or validation of server-sent data.

## 2. Java 27 API Map

| API | Role |
|---|---|
| `HttpClient` | Provides HTTP, TLS, and proxy config and creates WebSocket builders |
| `HttpClient.newWebSocketBuilder()` | Creates a `WebSocket.Builder` |
| `WebSocket.Builder` | Configures timeout, handshake headers, subprotocols, and URI |
| `buildAsync(uri, listener)` | Establishes connection asynchronously, returning `CompletableFuture<WebSocket>` |
| `WebSocket` | Sends messages, calls `request(n)`, closes input/output |
| `WebSocket.Listener` | Receives callbacks for open, text, binary, ping, pong, close, and error |
| `request(n)` | Permits n additional receive callback invocations |
| `CompletionStage<?>` | Signals when callback data may be reclaimed/reused by WebSocket |
| `sendText`, `sendBinary` | Sends data asynchronously |
| `sendPing`, `sendPong` | Sends control messages |
| `sendClose`, `abort` | Handshake close or abrupt termination |

Application modules must declare `requires java.net.http;` when using JPMS:

~~~java
module com.example.websocketclient {
    requires java.net.http;
}
~~~

Programs running on the regular classpath do not require `module-info.java`.

### 2.1. Initiating a Connection via HttpClient

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.WebSocket;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;

HttpClient client = HttpClient.newHttpClient();

WebSocket.Listener listener = new WebSocket.Listener() {
    @Override
    public void onOpen(WebSocket socket) {
        System.out.println("Connected");
        socket.request(1);
    }
};

CompletableFuture<WebSocket> connecting =
        client.newWebSocketBuilder()
                .connectTimeout(Duration.ofSeconds(10))
                .buildAsync(
                        URI.create("wss://stream.example.org/v1/events"),
                        listener
                );
~~~

This snippet illustrates the API and **is not an assertion that example.org runs a live WebSocket endpoint**. In the complete runnable example below, the endpoint is passed via command-line arguments.

`buildAsync` returns a future, not an immediately connected socket. Connection establishment can fail due to TCP, TLS, the opening handshake, service rejection, or timeout. `WebSocket.Builder` is a mutable configuration object and is **not thread-safe** if used across threads without external synchronization.

### 2.2. Configuring the Opening Handshake

~~~java
WebSocket.Builder builder = client.newWebSocketBuilder()
        .connectTimeout(Duration.ofSeconds(8))
        .subprotocols("chat.v2", "chat.v1");

// Custom header; must not duplicate protocol-managed headers:
builder.header("Authorization", "Bearer " + accessToken);

CompletableFuture<WebSocket> connecting =
        builder.buildAsync(uri, listener);
~~~

This snippet assumes `client`, `accessToken`, `uri`, and `listener` already hold valid values. Send tokens only to authenticated, permitted endpoints. `header` rejects headers managed by the WebSocket protocol itself. Once connected, `socket.getSubprotocol()` returns the negotiated subprotocol, or an empty string if none was chosen.

**Connect timeout applies only to the setup phase**, not to idle timeouts or per-message processing timeouts. Those timeouts must be configured/implemented separately.

## 3. WebSocket.Listener and the Receive Lifecycle

Callbacks of a connection:

~~~text
buildAsync(...)
      |
   onOpen()
      |
      +------ onText(...) or onBinary(...)
      |                   (possibly multiple fragments)
      +------ onPing(...) or onPong(...)
      |
   onClose(...) OR onError(...)
      |
   No further callbacks from that WebSocket
~~~

| Callback | Event | Consumes Receive Demand? |
|---|---|---|
| `onOpen` | Connection opened | No |
| `onText` | Received a text part | Yes |
| `onBinary` | Received a binary part | Yes |
| `onPing` | Received Ping | Yes |
| `onPong` | Received Pong | Yes |
| `onClose` | Received Close | Yes |
| `onError` | Connection or listener error | No |

`onClose` marks input as closed; `onError` is a terminal error notification that can be invoked **without demand**. On a single WebSocket, no further listener callbacks occur after `onClose` or `onError`.

### 3.1. Callback Ordering and Thread Safety

For **one WebSocket**, listener methods are invoked sequentially and non-reentrantly: the next callback does not start before the previous callback **returns**. This allows using an internal `StringBuilder` to assemble sequential fragments.

However:

- The next callback **may be invoked before the `CompletionStage` returned by the previous callback completes**, if demand remains.
- There is no guarantee that every callback runs on one specific thread.
- Sharing a single listener instance across **multiple WebSockets** can cause callbacks from different connections to execute concurrently.
- Asynchronous tasks launched by the listener are not automatically protected by sequential callback invocation.

A simple, controllable pattern is **one listener instance per connection**, with each listener owning its own fragment buffer and close state.

## 4. request(n): Controlling Receive Demand

A newly opened WebSocket starts with a receive demand counter of 0. Calling:

~~~java
socket.request(1);
~~~

adds one unit of demand. Whenever the WebSocket invokes `onText`, `onBinary`, `onPing`, `onPong`, or `onClose`, it decrements the counter by one.

~~~text
demand = 0
    |
request(1)
    v
demand = 1
    |
WebSocket calls onText(...)
    v
demand = 0
    |
Listener processes and decides whether to grant more
    |
request(1)
    v
demand = 1
~~~

When demand is 0, the WebSocket stops invoking further **receive** callbacks. `onOpen` and `onError` are not gated by this counter.

### 4.1. Demand Counts Callbacks, Not Messages

Suppose the server sends **one** text message in three parts:

~~~text
onText("Xin ", false)
onText("chào ", false)
onText("Java!", true)
~~~

To receive the full message, the listener needs **three callback invocations**. If it calls request once and never grants more demand, it receives the first part and cannot expect subsequent parts to arrive on their own.

Ping, Pong, and Close also consume one unit of demand each. Therefore, you cannot grant demand only inside text callbacks while neglecting control messages.

### 4.2. A Listener Requesting One Callback at a Time

~~~java
import java.net.http.WebSocket;
import java.util.concurrent.CompletionStage;

final class SimpleListener implements WebSocket.Listener {
    @Override
    public void onOpen(WebSocket socket) {
        socket.request(1);
    }

    @Override
    public CompletionStage<?> onText(
            WebSocket socket, CharSequence data, boolean last) {

        System.out.println("Received part: " + data);
        System.out.println("Is last part? " + last);

        socket.request(1);
        return null;
    }
}
~~~

This example teaches the demand mechanism. If you replace printing with pushing data into an **unbounded** queue, the application can still run out of RAM. `request(1)` does not automatically guarantee downstream systems have capacity.

### 4.3. request(0) and request(-1) Are Errors

~~~java
// The following calls throw IllegalArgumentException:
// socket.request(0);
// socket.request(-1);

socket.request(1);
~~~

The argument must be greater than 0. Calling `request(n)` multiple times accumulates demand; the increment need not always be 1, though a small demand window makes memory usage easier to reason about when downstream processing is slow.

### 4.4. Why Not Grant Infinite Demand?

Incoming data may require decoding, schema validation, database writes, computation, or queueing. A massive demand window is not a byte cap, does not increase processing throughput, and does not prevent memory growth if callbacks keep spawning asynchronous work.

A safe strategy is usually:

1. Receive a complete message across its fragments.
2. Bound the assembled size.
3. Hand the complete message off to a bounded processing step.
4. **Request more only after downstream accepts or completes the work.**

## 5. CompletionStage Differs from request(n)

`onText`, `onBinary`, `onPing`, and `onPong` return a `CompletionStage<?>`, or may return `null`.

| Mechanism | Function |
|---|---|
| `socket.request(n)` | Grants permission for the WebSocket to invoke n more receive callbacks |
| Callback `CompletionStage` | Signals when the WebSocket may reclaim/reuse the data passed to that callback |

**Completing a `CompletionStage` does not increase demand.** Likewise, calling `request(1)` does not force the WebSocket to wait for an earlier `CompletionStage` to finish before invoking the next callback.

### 5.1. Returning null Once Received/Copied

~~~java
@Override
public CompletionStage<?> onText(
        WebSocket socket, CharSequence data, boolean last) {

    String copy = data.toString();
    System.out.println(copy);

    socket.request(1);
    return null;
}
~~~

Returning `null` means the callback's data may be reused **immediately**. The `String` produced by `toString()` is independent of the `CharSequence` lifetime passed to the callback, making it safe to pass to other processing.

Never retain the raw `data` reference in a queue while returning `null`: the WebSocket is allowed to reuse that data.

### 5.2. An Incomplete CompletionStage Does Not Replace Backpressure

~~~java
@Override
public CompletionStage<?> onText(
        WebSocket socket, CharSequence data, boolean last) {

    CompletableFuture<Void> consumed = new CompletableFuture<>();

    asyncConsumer(data).whenComplete((value, error) -> {
        if (error == null) {
            consumed.complete(null);
        } else {
            consumed.completeExceptionally(error);
        }
    });

    socket.request(1);
    return consumed;
}
~~~

This is a **conceptual** example. `asyncConsumer` must be defined and must not touch `data` after `consumed` completes. Even while `consumed` is still pending, the WebSocket can invoke the next callback because `request(1)` was already granted.

To **avoid receiving a new business message before finishing the current one**, leave demand at 0 after the final fragment and grant more only when processing succeeds.

### 5.3. Copy Data Before Crossing Threads

For text:

~~~java
String copiedText = data.toString();
~~~

For binary:

~~~java
ByteBuffer readOnly = data.asReadOnlyBuffer();
byte[] bytes = new byte[readOnly.remaining()];
readOnly.get(bytes);
~~~

For binary data, valid bytes span from `position` to `limit`. Do not assume `array()` works, because the buffer may lack a backing array or be read-only.

Copying decouples data lifetime from the callback, yet **does not remove the need to bound message sizes and total queued messages**.

## 6. onOpen: Granting Initial Demand

~~~java
@Override
public void onOpen(WebSocket socket) {
    System.out.println("Connection opened");
    socket.request(1);
}
~~~

The default `onOpen` implementation calls `request(1)`. If you override `onOpen` without calling `request` or invoking the default implementation, that behavior disappears. The connection opens successfully, yet no receive callbacks will fire until demand is granted, except `onError`.

If the system is not yet ready to receive, `request` can be deferred, provided a clear deadline/cancellation policy handles prolonged delays.

## 7. onText: Reassembling Fragments via the last Flag

The callback:

~~~java
CompletionStage<?> onText(
        WebSocket socket, CharSequence data, boolean last)
~~~

can be invoked multiple times for a single message:

- `last == false`: more fragments follow for this message.
- `last == true`: final fragment of the message.

Fragment assembly example:

~~~java
import java.net.http.WebSocket;
import java.util.concurrent.CompletionStage;

final class JoinTextListener implements WebSocket.Listener {
    private final StringBuilder parts = new StringBuilder();

    @Override
    public void onOpen(WebSocket socket) {
        socket.request(1);
    }

    @Override
    public CompletionStage<?> onText(
            WebSocket socket, CharSequence data, boolean last) {

        parts.append(data);

        if (last) {
            String message = parts.toString();
            parts.setLength(0);
            System.out.println("Assembled: " + message);
        }

        socket.request(1);
        return null;
    }
}
~~~

This pattern is **unsafe against huge or never-ending messages** because it has no limit. To avoid running out of RAM, check the bound before every `append`.

### 7.1. Bounding Decoded Text

~~~java
private static final int MAX_UTF16_UNITS = 64 * 1024;
private final StringBuilder parts = new StringBuilder();

private void appendBounded(CharSequence data) {
    if ((long) parts.length() + data.length() > MAX_UTF16_UNITS) {
        throw new IllegalArgumentException("Text too large");
    }
    parts.append(data);
}
~~~

`CharSequence.length()` and `StringBuilder.length()` count **UTF-16 code units**, not wire byte count. If the protocol mandates a UTF-8 byte limit or code-point limit, measure that exact quantity. Bounding RAM for decoded text is still useful, though not an exact wire quota.

### 7.2. Callbacks May Receive a Partial or Complete Message

Never assume every `onText` has `last == true`; messages may be fragmented depending on implementation, size, and receive conditions. Proper logic must yield the same result regardless of whether the server splits a message into one, two, or many fragments.

## 8. onBinary: ByteBuffer and Binary Data

The callback:

~~~java
CompletionStage<?> onBinary(
        WebSocket socket, ByteBuffer data, boolean last)
~~~

receives part of a binary message with byte count `data.remaining()`.

~~~java
@Override
public CompletionStage<?> onBinary(
        WebSocket socket, ByteBuffer data, boolean last) {

    ByteBuffer source = data.asReadOnlyBuffer();
    byte[] chunk = new byte[source.remaining()];
    source.get(chunk);

    processChunk(chunk, last); // Application-defined method.

    socket.request(1);
    return null;
}
~~~

`last` has the same end-of-message meaning as in `onText`. Never assume binary messages arrive in a single callback or that the buffer is always heap-backed.

### 8.1. Reassembling Binary Within Quota

~~~java
import java.io.ByteArrayOutputStream;
import java.nio.ByteBuffer;

final class BoundedBinaryMessage {
    private static final int MAX_BYTES = 256 * 1024;
    private final ByteArrayOutputStream output =
            new ByteArrayOutputStream();

    byte[] accept(ByteBuffer part, boolean last) {
        int length = part.remaining();

        if ((long) output.size() + length > MAX_BYTES) {
            throw new IllegalArgumentException(
                    "Binary message too large"
            );
        }

        ByteBuffer readOnly = part.asReadOnlyBuffer();
        byte[] chunk = new byte[readOnly.remaining()];
        readOnly.get(chunk);

        output.writeBytes(chunk);

        if (!last) {
            return null;
        }

        byte[] completeMessage = output.toByteArray();
        output.reset();
        return completeMessage;
    }
}
~~~

For large payloads, instead of holding everything in RAM, process chunk by chunk or write to bounded, controlled storage. Never convert arbitrary binary data to `String`.

## 9. onPing and onPong Also Consume Demand

WebSocket uses Ping/Pong to check connection liveness. In Java's `WebSocket`, receiving a Ping already has **automatic Pong reply handling** per protocol, so you rarely need to send Pong manually inside `onPing`.

~~~java
@Override
public CompletionStage<?> onPing(
        WebSocket socket, ByteBuffer payload) {

    System.out.println("Ping received");
    socket.request(1);
    return null;
}

@Override
public CompletionStage<?> onPong(
        WebSocket socket, ByteBuffer payload) {

    System.out.println("Pong received");
    socket.request(1);
    return null;
}
~~~

If you override these two callbacks, **replenish demand according to your receive policy**, because both decrement the counter by one. If you only request more in `onText`, an incoming Ping can consume the last unit of demand and stall further reception.

Ping/Pong payloads are capped at **125 bytes**. Example sending a Ping:

~~~java
socket.sendPing(ByteBuffer.wrap(new byte[] {1, 2, 3}));
~~~

The future from `sendPing` only indicates the **send** finished; it does not mean the client received the matching Pong. To detect heartbeat timeouts, observe `onPong` with a separate deadline.

## 10. Sending Text/Binary and Send Ordering

Send methods return `CompletableFuture<WebSocket>`:

~~~java
socket.sendText("Xin chào!", true);
socket.sendBinary(ByteBuffer.wrap(new byte[] {1, 2, 3}), true);
~~~

The `last` flag means:

- `false`: incomplete message; subsequent calls will send more parts.
- `true`: completes the current message.

When sending in multiple parts, **chain the futures**:

~~~java
socket.sendText("Xin ", false)
        .thenCompose(ws -> ws.sendText("chào!", true))
        .thenCompose(ws ->
                ws.sendClose(WebSocket.NORMAL_CLOSURE, ""))
        .join();
~~~

Do not launch independent data sends concurrently and assume ordering: if a data send is still pending or an earlier message is unfinished, the API may throw `IllegalStateException`.

### 10.1. Outbound Data Lifecycle

- Do not mutate a `CharSequence` passed to `sendText` before its future completes.
- Do not access a `ByteBuffer` passed to `sendBinary` while the send is pending; upon completion, the buffer's position advances by the bytes sent.
- Prefer immutable `String` values and a dedicated buffer per send.
- Maintain a **bounded send queue** when multiple producers send concurrently. Receive demand does not bound outbound queued messages.

### 10.2. Normal Close and Abort

~~~java
socket.sendClose(WebSocket.NORMAL_CLOSURE, "")
        .join();
~~~

`sendClose` closes **output**, while input may remain open until a Close arrives from the peer or an error/abort occurs. For a normal close, wait for the Close reply with a timeout. If the peer fails to close:

~~~java
socket.abort();
~~~

`abort` abruptly closes both input and output, failing pending sends. This is a recovery fallback when a deadline expires, not a substitute for the handshake close in normal conditions.

## 11. Controlling Demand per Complete Message

A listener receiving fragments with a one-callback window can operate like this:

~~~text
onOpen
   |
 request(1)
   |
onText(last=false) -> copy fragment, check quota -> request(1)
   |
onText(last=true)
   |
assemble message, extract independent String
   |
hand off to downstream processing
   |
DO NOT request more here yet
   |
processing finishes and accepts message
   |
request(1) to receive next callback

onPing/onPong: handle quickly then request(1)
onClose: terminate, do not request more
onError: error, independent of demand
~~~

By deferring `request(1)` after the final fragment, a connection limits **in-flight complete messages** to one while still requesting subsequent fragments needed to finish the current message.

**Mechanism limitation:** Java demand controls callback invocations at the API layer; it does not strictly block every byte sent over TCP/the network. The runtime may already have received/buffered peer data. You still need per-message size limits, storage quotas, processing deadlines, and overload close policies.

## 12. Complete Example: Client Processing One Message per Turn

The following example is a standalone Java program illustrating how to combine:

- `HttpClient.newWebSocketBuilder()` and `buildAsync`.
- `onOpen` granting one unit of demand.
- `onText` assembling fragments bounded by UTF-16 code units.
- Once a full message arrives, **pausing demand** and running processing on a dedicated executor.
- After successful processing, calling `request(1)` to resume receiving.
- `onPing` and `onPong` handling promptly and replenishing demand.
- `onClose`/`onError` completing status futures.
- Falling back to `abort()` if the close handshake times out.

The program accepts **a WebSocket echo endpoint** via arguments. An echo server returns the text sent by the client; the program's response-waiting flow works properly only if the endpoint actually supports echo behavior.

~~~java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.WebSocket;
import java.nio.ByteBuffer;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

public final class DemandControlledWebSocketClient {

    private static final int MAX_UTF16_UNITS = 64 * 1024;

    private static final class BoundedTextListener
            implements WebSocket.Listener {

        private final ExecutorService messageExecutor;
        private final StringBuilder fragments = new StringBuilder();

        private final CompletableFuture<String> firstProcessed =
                new CompletableFuture<>();

        private final CompletableFuture<Void> closed =
                new CompletableFuture<>();

        private BoundedTextListener(ExecutorService messageExecutor) {
            this.messageExecutor = messageExecutor;
        }

        @Override
        public void onOpen(WebSocket socket) {
            System.out.println("Connected successfully");
            socket.request(1);
        }

        @Override
        public CompletionStage<?> onText(
                WebSocket socket, CharSequence data, boolean last) {

            // Bound before appending so unbounded messages are never buffered.
            if ((long) fragments.length() + data.length()
                    > MAX_UTF16_UNITS) {

                fail(socket, new IOException(
                        "Text message exceeds limit"
                ));
                return null;
            }

            // Copy synchronously from the WebSocket-owned CharSequence.
            fragments.append(data);

            if (!last) {
                // Still mid-message; need the next fragment.
                socket.request(1);
                return null;
            }

            // Detach an independent String; do not retain callback buffer.
            String completeMessage = fragments.toString();
            fragments.setLength(0);

            // Do not request here: only one message processed at a time.
            CompletableFuture
                    .runAsync(() -> process(completeMessage),
                            messageExecutor)
                    .whenComplete((unused, error) -> {
                        if (error != null) {
                            fail(socket, error);
                            return;
                        }

                        // Downstream finished: grant next demand.
                        socket.request(1);
                        firstProcessed.complete(completeMessage);
                    });

            // Callback data has already been copied.
            return null;
        }

        private void process(String message) {
            // Replace with bounded real business processing.
            System.out.println("Processed: " + message);
        }

        @Override
        public CompletionStage<?> onBinary(
                WebSocket socket, ByteBuffer data, boolean last) {

            // Example client only supports text.
            fail(socket, new IOException(
                    "Binary messages are not accepted"
            ));
            return null;
        }

        @Override
        public CompletionStage<?> onPing(
                WebSocket socket, ByteBuffer message) {

            // JDK automatically sends Pong per protocol.
            socket.request(1);
            return null;
        }

        @Override
        public CompletionStage<?> onPong(
                WebSocket socket, ByteBuffer message) {

            socket.request(1);
            return null;
        }

        @Override
        public CompletionStage<?> onClose(
                WebSocket socket, int statusCode, String reason) {

            System.out.printf(
                    "Peer closed: code=%d, reason=%s%n",
                    statusCode,
                    reason
            );

            firstProcessed.completeExceptionally(
                    new IOException("Closed before response arrived")
            );
            closed.complete(null);

            // JDK can complete output close by default.
            return null;
        }

        @Override
        public void onError(WebSocket socket, Throwable error) {
            firstProcessed.completeExceptionally(error);
            closed.completeExceptionally(error);
        }

        private void fail(WebSocket socket, Throwable error) {
            firstProcessed.completeExceptionally(error);
            closed.completeExceptionally(error);
            socket.abort();
        }
    }

    public static void main(String[] args) {
        if (args.length != 1) {
            System.err.println(
                    "Usage: java DemandControlledWebSocketClient "
                    + "wss://<echo-server>/socket"
            );
            return;
        }

        URI uri = URI.create(args[0]);

        if (!"wss".equalsIgnoreCase(uri.getScheme())
                && !"ws".equalsIgnoreCase(uri.getScheme())) {
            throw new IllegalArgumentException(
                    "Endpoint must use ws:// or wss://"
            );
        }

        try (HttpClient http = HttpClient.newHttpClient();
             ExecutorService messageExecutor =
                     Executors.newSingleThreadExecutor()) {

            BoundedTextListener listener =
                    new BoundedTextListener(messageExecutor);

            WebSocket socket = http.newWebSocketBuilder()
                    .connectTimeout(Duration.ofSeconds(8))
                    .buildAsync(uri, listener)
                    .orTimeout(10, TimeUnit.SECONDS)
                    .join();

            try {
                socket.sendText("Xin chào từ Java 27", true)
                        .orTimeout(5, TimeUnit.SECONDS)
                        .join();

                // This demo waits for the echo server to reply and finish processing.
                String echo = listener.firstProcessed
                        .orTimeout(15, TimeUnit.SECONDS)
                        .join();

                System.out.println("Echo received: " + echo);

                socket.sendClose(WebSocket.NORMAL_CLOSURE, "")
                        .orTimeout(5, TimeUnit.SECONDS)
                        .join();

                // Wait for peer Close reply; if timed out,
                // finally will abort any still-open connection.
                listener.closed
                        .orTimeout(5, TimeUnit.SECONDS)
                        .join();
            } finally {
                if (!socket.isInputClosed()
                        || !socket.isOutputClosed()) {
                    socket.abort();
                }
            }
        }
    }
}
~~~

### 12.1. How to Run

Save the entire program as `DemandControlledWebSocketClient.java`, then compile:

~~~shell
javac --release 27 -encoding UTF-8 DemandControlledWebSocketClient.java
~~~

Run against an endpoint **that you operate or have verified as trustworthy**:

~~~shell
java DemandControlledWebSocketClient wss://your-echo-host.example/socket
~~~

The hostname above is only a placeholder. A typical WebSocket endpoint is not automatically an echo server; if the server does not return matching text, the example times out as designed.

The example also allows `ws://` for internal testing, but **never send tokens or sensitive data over unencrypted ws**. In production services, validate URIs/hosts against an allowlist; never allow untrusted input to determine connection destinations directly.

### 12.2. Detailed Request Flow Analysis

Suppose the echo server returns text in three fragments:

~~~text
onOpen: request(1)
    |
    v
onText("Xin ", false)
    |
    +--> append, request(1)
    v
onText("chào ", false)
    |
    +--> append, request(1)
    v
onText("Java 27", true)
    |
    +--> copy full message, dispatch to messageExecutor
    |    demand is now 0
    |
    v
process(...) finishes
    |
    +--> request(1)
    +--> firstProcessed.complete(message)
    |
    v
onClose may arrive when peer sends Close
~~~

If downstream is slow, no new text callback is **requested** until the previous message finishes processing. This creates a single-message processing window, rather than launching a future inside the callback and requesting again right away.

### 12.3. Why Do onPing/onPong Still Request?

Ping and Pong also decrement demand. If a Ping arrives mid-message during reassembly, another callback grant is needed so the remaining text fragments can arrive. When the program intentionally holds demand at 0 while downstream is busy, Ping/Pong callbacks are also withheld from the listener until demand is granted.

Therefore, heartbeats must align with the receive policy; a successful `sendPing` cannot be used as proof that `onPong` ran.

### 12.4. Why Is Returning null Still Correct?

In `onText`, the program called `fragments.append(data)` synchronously. Once the message is complete, it is extracted into an independent `String`. No asynchronous task retains the callback-owned `CharSequence`. Thus returning `null` satisfies the data-lifetime contract.

Slow asynchronous processing is throttled by **when `request(1)` is called**, not by leaving a callback `CompletionStage` pending.

### 12.5. Limitations of the Sample Program

This is a teaching example, not a complete production WebSocket client:

- It permits only one complete text message in processing at a time.
- The `MAX_UTF16_UNITS` cap does not measure wire bytes.
- Binary messages are unsupported; receiving binary aborts and reports an error.
- `CompletableFuture` error handling may wrap causes in `CompletionException`; production apps need proper classification/logging.
- While processing in `messageExecutor` runs long, demand stays at 0; that work also needs a deadline.
- There is no reconnect/backoff, credential refresh, or full heartbeat policy.
- Controlling outbound queued messages also requires a **bounded send queue**.
- No echo server is built in; execution depends on the endpoint you specify.

## 13. onClose, onError, and Input/Output State

`WebSocket` has **two independent directions**:

- Input: receiving from the peer.
- Output: sending to the peer.

The methods:

~~~java
boolean inputClosed = socket.isInputClosed();
boolean outputClosed = socket.isOutputClosed();
~~~

report current state. Once a direction is closed, it cannot be reopened.

### 13.1. onClose Receives Status Code and Reason

~~~java
@Override
public CompletionStage<?> onClose(
        WebSocket socket, int statusCode, String reason) {

    System.out.printf(
            "Peer closed: %d, reason=%s%n",
            statusCode, reason
    );

    terminated.complete(null);
    return null;
}
~~~

This snippet assumes `terminated` is an already-declared `CompletableFuture<Void>`. When `onClose` is called, input is already closed. If output is not yet closed, completing the returned stage allows the implementation to close output via its default Close response flow.

`onClose` **consumes one unit of demand**. If the application pauses requesting indefinitely, it can also delay observing Close from the peer.

### 13.2. Do Not Request More After onClose

`onClose` is a terminal callback, not a business message requiring further requests. Return `null` or a completed stage per contract so closing can finish; never return a stage that never completes if you actually want the WebSocket to close properly.

### 13.3. onError Is Final and Requires No Demand

~~~java
@Override
public void onError(WebSocket socket, Throwable error) {
    System.err.println("WebSocket failed: " + error);
    terminated.completeExceptionally(error);
}
~~~

When `onError` begins, both input and output are already closed per contract. Do not continue sending or requesting expecting the connection to recover. To reconnect, create a new WebSocket and start a fresh session protocol.

Never throw an exception from `onError`: behavior from doing so is unspecified by the listener contract. Record the error in a future or other tracking channel instead.

### 13.4. sendClose and abort Differ

| API | Meaning | When to Use |
|---|---|---|
| `sendClose(WebSocket.NORMAL_CLOSURE, "")` | Begins sending Close, closes output gracefully | Normal shutdown |
| `onClose(...)` | Peer sent Close, input is closed | Observing close handshake |
| `abort()` | Abruptly closes both directions, fails pending sends | Timeouts, fatal errors, or emergency cancellation |

With `sendClose`, the status code must be valid per API. `WebSocket.NORMAL_CLOSURE` is `1000`. Do not pass prohibited status codes such as `1006` or `1009` into `sendClose`, even though they appear in protocol specs for other descriptive purposes.

The close reason is UTF-8 encoded, at most **123 bytes**. Never send exception stack traces or sensitive data inside a Close reason.

## 14. Handshake, Authentication, and Subprotocols

### 14.1. URI and TLS

When connecting, the client should verify:

1. Is the scheme `ws` or `wss`?
2. Is the host on the list of permitted endpoints?
3. For `wss`, is the TLS certificate trusted and matching the hostname?
4. Is authentication required, and is the token fetched from secure storage?
5. Has a connect timeout been configured?
6. Are the subprotocol and message schema supported by the server known?

When user input chooses an endpoint, guard against **SSRF** or unintended connections to loopback, metadata services, or internal networks. Simple CLI examples taking a URI are appropriate only when an operator explicitly controls arguments.

### 14.2. Authorization Header

~~~java
WebSocket socket = client.newWebSocketBuilder()
        .connectTimeout(Duration.ofSeconds(10))
        .header("Authorization", "Bearer " + token)
        .buildAsync(uri, listener)
        .join();
~~~

Ensure:

- `token` comes from a secure source, never hardcoded in source files.
- Tokens are sent only to trusted servers over `wss`.
- Tokens are never written into logs, exception messages, or arbitrary URL queries.
- `header(...)` is not used to set protocol-managed headers owned by the JDK.

### 14.3. Negotiated Subprotocol

~~~java
WebSocket socket = client.newWebSocketBuilder()
        .subprotocols("events.v2", "events.v1")
        .buildAsync(uri, listener)
        .join();

String protocol = socket.getSubprotocol();

if (!protocol.isEmpty()) {
    System.out.println("Selected protocol: " + protocol);
}
~~~

Place this snippet in a method with appropriate variables. If no subprotocol is negotiated, `getSubprotocol()` returns an empty string. If the application requires a specific subprotocol, **check and fail fast** when the result does not match rather than silently parsing payloads under an assumed schema.

### 14.4. Opening Handshake Errors

`buildAsync` may complete exceptionally with `WebSocketHandshakeException` when the server rejects or fails to complete a valid handshake. This exception exposes the associated HTTP response details to aid diagnosis.

Avoid arbitrarily logging sensitive headers or personal data from responses. Distinguish handshake failure from a connection that opened successfully and later encountered `onError` during message exchange.

## 15. Responsible Timeout, Cancellation, and Reconnect Handling

A real-world WebSocket client has multiple clocks:

| Timeout Type | Problem Solved |
|---|---|
| Connect/handshake timeout | Avoids waiting forever to establish a connection |
| Send operation timeout | Avoids keeping outbound futures pending indefinitely |
| Idle timeout | Detects no data arriving within the allowed window |
| Heartbeat/Pong timeout | Detects a connection unresponsive to heartbeats |
| Downstream processing timeout | Avoids holding demand at 0 for too long |
| Close handshake timeout | Triggers abort fallback if peer doesn't finish closing |
| Overall business request deadline | Caps total workflow duration |

Never configure only `connectTimeout` and assume it also serves as an idle timeout or whole-session timeout.

### 15.1. CompletableFuture.orTimeout

~~~java
WebSocket socket = client.newWebSocketBuilder()
        .connectTimeout(Duration.ofSeconds(8))
        .buildAsync(uri, listener)
        .orTimeout(10, TimeUnit.SECONDS)
        .join();
~~~

`orTimeout` completes the future exceptionally on expiry, yet **should not be assumed to release all resources or cancel all underlying I/O**. Provide dedicated cleanup logic even when initialization has started.

For an already-established connection, manage `WebSocket.abort()` or normal closing upon deadline expiration.

### 15.2. Heartbeats Require Ping/Pong Correlation

~~~java
ByteBuffer ping = ByteBuffer.wrap(new byte[] {42});
socket.sendPing(ping)
        .orTimeout(3, TimeUnit.SECONDS);
~~~

This snippet only waits for **sending the Ping**, not for receiving Pong. For a real heartbeat:

1. Record the timestamp and valid Ping payload/ID.
2. Send Ping and monitor send errors.
3. Observe `onPong`, matching ID/payload if needed.
4. Track deadlines using `System.nanoTime()` or a scheduler.
5. If no valid Pong arrives on time, decide to reconnect/abort.

Because Ping and Pong callbacks also consume demand, pausing `request` during heavy processing can delay heartbeat handling at the listener level. Deadlines must account for the receive demand policy.

### 15.3. Reconnecting with Backoff and Jitter

When the network drops or a server restarts, reconnecting may make sense. However:

- Never reconnect immediately in an infinite tight loop.
- Use exponential backoff with **jitter** and time/attempt caps.
- Do not launch multiple overlapping reconnect loops for the same session.
- On reconnect, account for token expiry and re-authentication.
- If the protocol has sequence IDs, handle resume, duplicates, and missed messages.
- Do not assume reconnecting automatically recovers messages lost while offline.

For example, WebSocket can carry event data, yet the Java API itself **provides no exactly-once delivery guarantee**. Design application protocols for such guarantees.

## 16. A Bounded Send Queue to Prevent Outbound Overload

Receive demand controls only inbound callbacks. If dozens of producers repeatedly call `sendText`, many pending payloads/futures can accumulate and trigger concurrent-send exceptions.

A simple management pattern is serializing sends on a connection. Idea:

~~~java
CompletableFuture<WebSocket> chain =
        CompletableFuture.completedFuture(socket);

chain = chain.thenCompose(ws ->
        ws.sendText("message A", true));

chain = chain.thenCompose(ws ->
        ws.sendText("message B", true));
~~~

This illustrates only the future-chaining structure. In an application with concurrent producers, synchronize updates to `chain` or use an actor/single-writer queue; never let multiple threads mutate that variable unprotected.

**An unbounded chain of futures can still retain massive payloads in memory.** For true outbound backpressure:

- Use a queue bounded by K messages or B bytes.
- When full, block with a timeout, reject, coalesce events, or apply a business-appropriate drop policy.
- Never retain mutable payloads still in use by `sendBinary`.
- Monitor pending sends and completion latencies.
- Decide how queued messages are handled when closing.

### 16.1. Do Not Use synchronized as Your Only Backpressure

A `synchronized send(...)` method only ensures Java calls do not overlap at entry. If each call fires `sendText` and returns right away, many send operations can still stack up pending on the WebSocket.

Coordinate on **future completion**, not merely locking around send initiation.

## 17. Security and Quotas in Production Systems

### 17.1. Never Trust Peer Payloads

A text message may contain malformed JSON, huge content, complex Unicode, or resource-exhaustion payloads.

For every payload:

1. Enforce size caps before and during fragment reassembly.
2. Parse with depth/size limits.
3. Validate schemas and data types.
4. Check authorization for each business action.
5. Never log full payloads containing tokens or sensitive data.
6. Never pass a path/URL straight from a message to file or network APIs.
7. Define invalid-message handling: controlled ignore, rejection, or connection close.

### 17.2. Demand Does Not Replace Memory Quotas

Suppose a text message arrives split into a million fragments. If a listener still calls `request(1)` after each fragment while capping only concurrent complete messages, the reassembly buffer **can still grow unboundedly**.

Therefore, combine two layers:

- **Fragment accumulation quota:** cap bytes/code units for a single incomplete message.
- **Processing concurrency quota:** allow at most K complete messages downstream.

Also watch concurrent connections, total RAM, ingest rates, timeouts for abandoned partial messages, and network infrastructure limits.

### 17.3. Never Block Long Inside Callbacks

Problematic pattern:

~~~java
@Override
public CompletionStage<?> onText(
        WebSocket socket, CharSequence data, boolean last) {

    database.save(data.toString()); // May block for a long time.
    socket.request(1);
    return null;
}
~~~

If `database.save` slows down or hangs, the callback thread stays occupied, delaying control messages and degrading connection responsiveness. Usually, copy the data, hand it off to an appropriate worker/executor, and **request more demand only when downstream is ready**.

However, simply dumping into an unbounded queue is wrong. The queue must be bounded with an overload policy.

### 17.4. Connection Limits and Source Validation

For apps connecting to many endpoints:

- Enforce host/port/protocol allowlists.
- Prefer `wss`.
- Omit credentials from URIs when unnecessary.
- Bound active connections and reconnect attempts.
- Verify certificates and subprotocols.
- Distinguish handshake, network, and application errors.
- Never bypass TLS validation to “fix” certificate errors.

## 18. Common Errors and Diagnostics

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Connected yet no `onText` received | Overrode `onOpen` without calling `request` | Grant initial demand |
| Received one fragment then stalled | Demand hit 0 without another request | Request per fragment |
| Ping arrived then text stopped | `onPing` consumed demand without replenishing | Handle Ping and grant new demand |
| `onClose` never observed | No receive demand remaining | Maintain request/timeout policy; abort if needed |
| Truncated messages | Treated each `onText` as a full message | Assemble fragments until `last == true` |
| Heap grows steadily | Unbounded messages or unbounded downstream queue | Per-message quotas and bounded queues |
| Corrupted binary data | Used `ByteBuffer.array()` or ignored `position/limit` | Read `remaining()` properly, copy safely |
| Post-callback buffer error | Kept reference after stage completed | Copy data or manage stage lifetime properly |
| `IllegalStateException` on send | Pending data send or incomplete prior message | Serialize sends via bounded future chain |
| `sendPing` completes but no Pong | Send future does not represent Pong receipt | Track `onPong` and timeout |
| `sendClose` done yet connection not fully closed | Only output closed | Wait for `onClose` or abort on deadline |
| `WebSocketHandshakeException` | Server rejected handshake | Check URL, auth, TLS, subprotocol, and response |
| `HttpTimeoutException` on connect | Handshake/connect exceeded timeout | Check network, proxy, server, and timeout |
| `onError` absent after stopping requests | `onError` needs no demand, though silent stalls aren't always I/O errors | Use active heartbeats/deadlines |
| Duplicate messages on reconnect | App protocol lacks IDs/dedup | Design IDs, resume, and idempotency |

## 19. Testing Demand and Fragmentation

For testing, use a **local WebSocket test server** or embedded server in the test environment. Java SE 27 includes a standard WebSocket **client** in `java.net.http`, without providing a matching WebSocket server API in that same package.

### 19.1. Essential Test Cases

| Test | Expected Outcome |
|---|---|
| Listener does not request after `onOpen` | No regular receive callbacks fire, except `onError` |
| Request 1, server sends multi-fragment text | Receives one callback; needs another request for next fragment |
| Request 1, receives Ping | Demand decrements; must replenish to continue |
| Send multi-fragment text | Correctly assembles one logical message |
| Empty message | Handled cleanly when `last == true` |
| Message exceeding MAX_UTF16_UNITS | Rejected without unbounded buffer growth |
| Out-of-schema binary | Handled via error policy, never coerced to text |
| Slow worker | Does not request new complete message prematurely |
| Worker throws exception | Connection terminates/supervisor observes failure |
| Peer sends Close | `onClose` completes once when demand exists |
| Peer drops connection | `onError` or heartbeat/timeout detects failure |
| Two concurrent data sends | Design does not rely on unspecified concurrency behavior |
| Send close then peer goes silent | Close deadline triggers abort |
| Untrusted URI | Blocked by allowlist policy |
| Reconnect after error | Backoff/jitter and connection limits enforced |

### 19.2. Avoid Testing with Arbitrary Thread.sleep

~~~java
Thread.sleep(100);
// Does not prove the listener processed the message.
~~~

A slow CI runner can make such tests flaky. Instead, use a `CompletableFuture` or latch completed by the **actual event** inside the listener, then call `get(timeout, unit)`.

Never let a test wait forever when the server stops sending callbacks due to zero demand.

### 19.3. What to Measure?

Useful metrics:

- Open connections and handshake success/failure rates.
- Messages and fragments received by type.
- Assembled message sizes; quota-violation counts.
- Downstream processing latency.
- Messages in bounded queues and rejection rates.
- Outbound send duration and pending send counts.
- Heartbeat round-trip times or deadline breaches.
- Close status codes, reconnect counts, and backoff delays.

Never include payloads or credentials in metric labels. Do not treat callback counts as complete message counts, since one message can span multiple callbacks.

## 20. Choosing a Design by Requirement

| Requirement | Suitable Design |
|---|---|
| Receive small text messages for logging | Simple listener, per-callback request and basic quota |
| Receive multi-fragment text | Bounded `StringBuilder`, process when `last == true` |
| Receive binary | Read `ByteBuffer.remaining`, byte cap, and copy/stream |
| Slow downstream | Do not request next message before current processing finishes |
| Concurrent message processing | Bounded queue, worker pool, demand tied to capacity |
| Only one message in flight | Request remaining fragments; pause after `last` until processed |
| Multiple outbound producers | Serialized send queue bounded by messages/bytes |
| Health check needed | Correlated Ping/Pong with deadline |
| Clean shutdown | `sendClose`, wait for `onClose` with timeout, fallback `abort` |
| Auto-reconnect | Reconnect with backoff/jitter, resume and dedup policy |
| Production safety | `wss`, auth, allowlist, quotas, schema validation, no secret logging |

## 21. Practice Exercises

### Exercise 1: Basic Demand

Create a listener that calls `request(1)` only in `onOpen`, then connect to a test server sending two text messages. Observe callbacks. Next, add `request` inside `onText`.

**Question:** Why does one unit of demand not equal one text message?

### Exercise 2: Text Fragmentation

Build a text assembler with `MAX_UTF16_UNITS = 1000`. Have a test server send fragments sequentially with `last=false`, `last=false`, `last=true`.

Requirement: process a logical message only once all fragments arrive; reset the buffer after `last=true`; abort the connection if the quota is exceeded.

### Exercise 3: Downstream-Driven Backpressure

Simulate slow message processing using a single-threaded executor.

Requirement: grant `request(1)` after the final fragment only when the processing future completes; enforce a processing deadline; if the executor rejects a task, fail and cancel per policy.

**Question:** Does returning an incomplete `CompletionStage` prevent the next callback if demand was already granted?

### Exercise 4: Binary and ByteBuffer Lifetime

Build a binary listener that copies the exact `position/limit` slice and hands the copy to a worker. Never touch the callback buffer after the stage completes.

**Question:** Why is `data.array()` not valid for every `ByteBuffer`?

### Exercise 5: Ping, Close, and Errors

Create a test server that sends a Ping before text and then sends Close. The listener must replenish demand after Ping, receive the text cleanly, and complete `onClose`. Then simulate an abrupt drop without Close.

**Question:** When is `abort()` needed instead of only `sendClose()`?

## 22. Safe Implementation Checklist

- [ ] Does the endpoint use `wss://` in production?
- [ ] Are hosts and ports validated against an allowlist when coming from external input?
- [ ] Are tokens/credentials protected and excluded from logs?
- [ ] Are connect timeout and overall deadlines configured?
- [ ] Does the listener grant initial demand in `onOpen`?
- [ ] Is it accounted for that Ping, Pong, and Close also consume demand?
- [ ] Are callback counts distinguished from message/byte counts?
- [ ] Are text and binary messages reassembled via `last`?
- [ ] Are incomplete messages bounded in size?
- [ ] Is data copied or the stage held properly to avoid reading reused callback buffers?
- [ ] Is `CompletionStage` distinguished from `request` backpressure?
- [ ] When downstream is slow, is demand deferred appropriately?
- [ ] Are worker queues and send queues bounded by count/bytes?
- [ ] Are outbound sends serialized by future completion?
- [ ] Are heartbeats/idle timeouts, Pong tracking, and expiry cancellation in place?
- [ ] Are `onClose`/`onError` handled without leaking resources?
- [ ] Does the close handshake have a deadline and `abort` fallback?
- [ ] Is there a reconnect/backoff policy with session recovery and deduplication?
- [ ] Are fragments, Pings, oversized payloads, silent servers, and handshake errors tested?
- [ ] Has the source been checked against Java SE 27 APIs rather than incubator/deprecated APIs?

## 23. Summary

- **Java 27** provides a standard WebSocket client via `java.net.http.HttpClient` and `WebSocket`.
- `buildAsync` establishes connections asynchronously and returns a future.
- `WebSocket.Listener` receives text, binary, control message, and close/error callbacks.
- **`request(n)` grants permission for n receive callbacks, not n logical messages or n bytes.**
- `onOpen` and `onError` do not consume demand; `onText`, `onBinary`, `onPing`, `onPong`, and `onClose` all do.
- The `last` flag identifies when a text/binary message is complete across fragments.
- **`CompletionStage` signals callback buffer lifetime, not receive demand control.**
- If downstream is slow, copy fragments with bounds, process the complete message, and **request more only when downstream is ready**.
- `sendText`/`sendBinary` are asynchronous; coordinate sends using a future chain or bounded queue.
- `sendClose` only starts closing output; wait for a Close reply with a deadline, then `abort` if needed.
- A production client must also enforce TLS, auth, schema validation, timeouts, quotas, heartbeats, and controlled reconnects.

## Official References

- [WebSocket — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.net.http/java/net/http/WebSocket.html)
- [WebSocket.Listener — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.net.http/java/net/http/WebSocket.Listener.html)
- [WebSocket.Builder — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.net.http/java/net/http/WebSocket.Builder.html)
- [HttpClient — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.net.http/java/net/http/HttpClient.html)
- [WebSocketHandshakeException — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.net.http/java/net/http/WebSocketHandshakeException.html)
- [CompletableFuture — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/CompletableFuture.html)
- [CompletionStage — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/CompletionStage.html)
- [ByteBuffer — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/ByteBuffer.html)
- [RFC 6455 — The WebSocket Protocol](https://www.rfc-editor.org/rfc/rfc6455)
