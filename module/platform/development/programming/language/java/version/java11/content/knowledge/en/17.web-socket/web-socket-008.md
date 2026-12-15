# `WebSocket.request(n)` and Throttling Data-Receiving Calls (Java 11 and Later)

## 1. The Problem: A WebSocket Connection Can Receive Data Faster Than Processing Speed

WebSocket maintains a bidirectional connection, allowing the server to push data to the client at any time. In Java applications, message reception happens through an object implementing `java.net.http.WebSocket.Listener`, typically with callbacks such as `onText`, `onBinary`, `onPing`, and `onPong`.

Real-world scenario: the server sends a continuous stream of events, while the client must parse JSON, write to a database, or update the UI. If the client lets callbacks receive data unboundedly without throttling, queues and pending payloads inside the application can grow indefinitely.

The standard WebSocket API since **Java 11** provides the method:

```java
void request(long n);
```

Example:

```java
@Override
public void onOpen(WebSocket webSocket) {
    webSocket.request(1);
}
```

Meaning of `request(1)`: grants permission for **at most one more receive method invocation** on the listener. When that callback is invoked, one unit from the counter is consumed. The application can explicitly call `request(1)` again when ready for the next turn.

**The most important rule:** `request(n)` throttles the **number of receive callback invocations**, **not the number of complete WebSocket messages, not `n` bytes, not queue size, and not the number of sends performed by the server**.

This knowledge belongs to the `java.net.http.WebSocket` API stabilized in Java 11 and remains applicable in current JDKs. Do not confuse it with obsolete pre-release incubator WebSocket APIs.

## 2. Three Conceptual Layers: Network Frame, Message, and Callback

WebSocket involves three related yet distinct concepts:

1. **Frame:** the encapsulation unit at the WebSocket protocol layer, which may carry data, a control frame, or a fragment of a message.
2. **Message:** a complete text or binary content unit per the protocol; it may span multiple frames.
3. **Listener invocation:** one call made by the HTTP Client to `onText(...)`, `onBinary(...)`, `onPing(...)`, `onPong(...)`, or `onClose(...)` in Java.

The JDK can deliver a single text/binary message to the listener across **one or more callbacks**. The listener knows whether a message has ended via the boolean parameter `last`.

Illustrative example (not a guarantee that one frame corresponds 1:1 to one callback):

```text
One TEXT message: "Hello"

Callback 1: onText(ws, "Hel", false)
Callback 2: onText(ws, "lo",  true)

=> 2 listener invocations
=> 1 complete text message
=> requires 2 units of demand to receive both callbacks
```

Another message might need only one callback:

```text
onText(ws, "Hello", true)

=> 1 invocation
=> 1 complete text message
```

Therefore, `request(2)` **does not guarantee** receiving two messages. Both units of demand might be spent on two fragments of a single message; or the delivered callbacks might be Ping/Pong or Close.

For Ping/Pong/Close, each control message is delivered in its respective callback. These control callbacks **also consume demand** and are not exempt from the counter.

## 3. How Does `WebSocket.request(n)`'s Demand Counter Work?

Per the `java.net.http.WebSocket` Javadoc, each WebSocket maintains an internal counter representing the **number of receive method invocations still permitted**.

### Core Rules

- When a WebSocket is newly created, its initial demand counter is **0**.
- Calling `webSocket.request(n)` with `n > 0` increases demand by `n`.
- Each time WebSocket actually invokes a listener **receive method**, the counter decreases by **1**.
- When the counter reaches **0**, WebSocket **does not invoke** receive methods until more demand is supplied.
- Multiple `request(n)` calls are **cumulative**: calling `request(2)` followed by `request(3)` grants a total of five turns (minus any already consumed).
- `request(0)` or `request(-1)` throws **`IllegalArgumentException`**: never pass `0` to "pause". To stop granting new turns, simply **do not call `request`**.
- Demand is an **upper bound** on permission, not a guarantee that enough data will arrive to trigger `n` callbacks. If there is no data, the server closes, or an error occurs, the actual count can be smaller.

Suppose there is currently no demand; logical model:

```text
Initially:    demand = 0

request(2):   demand = 2
onText(...):  demand = 1
onPing(...):  demand = 0

Server sends more data -> next receive callback is NOT invoked yet
request(1):   demand = 1
onText(...):  demand = 0
```

This is a **counter model illustration**; exact callback timing also depends on received data, connection state, and execution scheduling.

### List of Callbacks That Do and Do Not Consume Demand

| `WebSocket.Listener` Method | Consumes 1 Demand Unit? | Role |
| --- | --- | --- |
| `onText(WebSocket, CharSequence, boolean)` | **Yes** | Receives part or all of a text message |
| `onBinary(WebSocket, ByteBuffer, boolean)` | **Yes** | Receives part or all of a binary message |
| `onPing(WebSocket, ByteBuffer)` | **Yes** | Receives a Ping control message |
| `onPong(WebSocket, ByteBuffer)` | **Yes** | Receives a Pong control message |
| `onClose(WebSocket, int, String)` | **Yes** | Receives Close; terminal callback |
| `onOpen(WebSocket)` | **No** | Notifies connection open, typically where initial demand is granted |
| `onError(WebSocket, Throwable)` | **No** | Notifies error; can be invoked regardless of demand |

**Very common pitfall:** `onClose` **is also a receive method** under the `WebSocket` contract, so delivering the close callback through the normal receive mechanism also requires demand. Meanwhile, `onError` **requires no demand**; it can be called even when the receive counter is 0.

After `onClose` or `onError` on the same WebSocket, no further callbacks are invoked on that listener, regardless of any remaining demand.

### Demand Does Not Translate to a Byte Limit

`request(1)` is not a cap of "1 KB", "1 frame", "1 message", or "one TCP read". A single `onBinary` may carry many bytes; a single `onText` may carry a large text fragment; the same amount of data can be delivered across varying callback counts.

To bound memory, an application must **also** limit message size, buffer and queue capacity, concurrent in-flight tasks, and over-limit rejection policies. `request(n)` is only one part of a receive-pressure management strategy.

## 4. Why Must `onOpen` Supply Initial Demand?

When a connection is created via `HttpClient.newWebSocketBuilder().buildAsync(...)`, WebSocket's demand starts at 0. `onOpen` is the first callback and does not consume demand. Thus, initial turns must be granted here, for example:

```java
@Override
public void onOpen(WebSocket webSocket) {
    webSocket.request(1);
}
```

If you override `onOpen` and **forget `request(1)`**, data-receiving callbacks will not appear even if the server sends messages. Beginners often think WebSocket is failing to receive data when in reality the client never granted demand.

### Default `onOpen` Supplies One Unit Automatically

The `WebSocket.Listener` interface provides a **default method**:

```java
default void onOpen(WebSocket webSocket) {
    webSocket.request(1);
}
```

This explains why a listener that does not override `onOpen` still receives an initial callback. However, **when overridden**, your implementation replaces the default, so you must explicitly call `request` to keep receiving.

### Other Default Callbacks Also Request the Next Turn

In Java 11, the default implementations of `onText`, `onBinary`, `onPing`, and `onPong` essentially perform `webSocket.request(1)` and return `null`. This keeps **non-overridden** callbacks from stalling the pipeline simply by failing to request another turn.

Once you override a callback to process data, you must **decide when to call `request` yourself**. Never assume the JDK will silently top up `request(1)` after a custom `onText` returns.

Default `onClose` does not request further demand; it is the terminal event on the receive side. Default `onError` needs no demand, and you must not write logic requesting infinitely after the connection has errored.

## 5. Common Throttling Pattern: Request One Callback, Process, Then Request Next

The simplest pattern is **`request(1)` in `onOpen` and another `request(1)` after each callback**.

```java
import java.net.http.WebSocket;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;

public final class SimpleDemandListener implements WebSocket.Listener {
    @Override
    public void onOpen(WebSocket ws) {
        ws.request(1);
    }

    @Override
    public CompletionStage<?> onText(
            WebSocket ws, CharSequence data, boolean last) {
        System.out.println("Received fragment: " + data);
        ws.request(1);
        return CompletableFuture.completedFuture(null);
    }

    @Override
    public CompletionStage<?> onBinary(
            WebSocket ws, java.nio.ByteBuffer data, boolean last) {
        System.out.println("Binary bytes: " + data.remaining());
        ws.request(1);
        return CompletableFuture.completedFuture(null);
    }

    @Override
    public CompletionStage<?> onPing(
            WebSocket ws, java.nio.ByteBuffer message) {
        ws.request(1);
        return CompletableFuture.completedFuture(null);
    }

    @Override
    public CompletionStage<?> onPong(
            WebSocket ws, java.nio.ByteBuffer message) {
        ws.request(1);
        return CompletableFuture.completedFuture(null);
    }
}
```

This is a **compilable class** placed in `SimpleDemandListener.java`; it is not a program with `main`. Create a connection via `HttpClient.newHttpClient().newWebSocketBuilder().buildAsync(uri, new SimpleDemandListener())` elsewhere.

The pattern above sustains callback flow when processing is **fast and synchronous** inside the callback. However, it **does not automatically bound asynchronous work**: pushing data into an unbounded queue and calling `request(1)` immediately still allows the queue to grow without limit.

Instead of merely counting callbacks, define which point in your application means **ready for the next receive turn**:

- For simple, non-blocking work without large data retention: right after processing inside the callback.
- For async I/O or parsing: after the processing system or a **bounded** queue accepts the data.
- For fragmented messages: request the next turn for each fragment, **without waiting until `last=true` to request the next part**, if doing so would starve demand.

### Do Not Handle Only `onText`

Ping, Pong, and Close also consume a unit of demand. If you override `onPing`/`onPong` and forget to replenish demand while putting `request(1)` only in `onText`, a Ping/Pong can consume the last receive permission and stall the text stream.

When no custom Ping/Pong behavior is needed, you can **leave them un-overridden**; Java 11's default implementations automatically request the next turn. When overriding to measure latency, log, or enforce policy, include demand replenishment in the design.

## 6. `last` and Fragmented Text/Binary Messages

### Text Messages Can Arrive Across Multiple `onText` Calls

For `"HELLO"`, WebSocket may invoke:

```java
onText(ws, "HE", false);
onText(ws, "LL", false);
onText(ws, "O", true);
```

The three callbacks above represent **one complete message** and consume **three units of demand**. If the listener calls `request(1)` only when `last==true`, demand drops to 0 after the first `last=false` callback; the listener never receives the rest, so it never sees `last=true` to request more. This is a common logical deadlock.

Correct accumulation pattern for small text:

```java
private final StringBuilder currentText = new StringBuilder();

@Override
public CompletionStage<?> onText(
        WebSocket ws, CharSequence data, boolean last) {
    currentText.append(data);

    if (last) {
        String complete = currentText.toString();
        currentText.setLength(0);
        processCompleteMessage(complete);
    }

    ws.request(1); // Applies EVEN to non-final fragments.
    return CompletableFuture.completedFuture(null);
}
```

This is an **illustrative method snippet**; `processCompleteMessage` is application-defined. In production, cap `currentText` size to prevent huge messages from exhausting RAM. Do not split/parse JSON fragment-by-fragment before having the complete message unless your parser properly supports streaming fragments.

### Binary Messages Are Similar

`onBinary(WebSocket, ByteBuffer, boolean last)` delivers data from `buffer.position()` to `buffer.limit()`. Multiple fragments may need to be accumulated until `last=true`.

```java
@Override
public CompletionStage<?> onBinary(
        WebSocket ws, ByteBuffer data, boolean last) {
    byte[] copy = new byte[data.remaining()];
    data.get(copy); // Read only available bytes.

    appendBinaryFragment(copy); // Application code must enforce size limits.
    if (last) {
        finishBinaryMessage();
    }

    ws.request(1);
    return CompletableFuture.completedFuture(null);
}
```

`appendBinaryFragment` and `finishBinaryMessage` are **hypothetical methods** implemented by the application. Note that the received `ByteBuffer` has a JDK-managed lifecycle: once the `CompletionStage` returned by the callback completes, the buffer may be reclaimed or reused. If async work still needs the bytes, **copy or transfer ownership under a clear contract** before the stage completes.

### Ping Can Appear Interleaved Between Fragments

Because Ping/Pong are control messages, they can arrive in the middle of a long data message transmission. Never assume every callback after `onText(..., false)` is `onText`: an `onPing` can also consume demand and must be handled properly.

Consequently, the mental model "calling `request(1)` gets the next chunk of text" holds only if the next callback happens to be text. Robust code manages **demand for all receive methods**, while maintaining the in-progress text/binary assembly state.

## 7. The `CompletionStage` Returned by Callbacks Differs from Demand

A `WebSocket.Listener` callback receiving text/binary/ping/pong returns `CompletionStage<?>`. This mechanism is **distinct** from `request(n)`.

Per the Javadoc, the returned stage indicates **when the listener has finished using the provided data so the JDK may reclaim/reuse the `CharSequence` or `ByteBuffer`**.

Example:

```java
@Override
public CompletionStage<?> onText(
        WebSocket ws, CharSequence data, boolean last) {
    String snapshot = data.toString();
    ws.request(1);
    return CompletableFuture.runAsync(() -> save(snapshot));
}
```

This is an **illustrative snippet** with application-defined `save`. `String snapshot` is a logical copy safe to keep after the callback; the stage reflects processing lifecycle, yet **because `request(1)` was called immediately**, the client may still deliver a new receive callback **before `save` completes**.

The Javadoc explicitly specifies: completion of `CompletionStage` is **not a precondition** for WebSocket to invoke further listener callbacks if demand remains. Thus:

- **Demand:** how many callback invocations may be triggered.
- **Stage:** processing lifetime and when callback data may be reclaimed.
- **Business backpressure:** deciding when to grant new demand based on actual capacity/throughput.

The two mechanisms are related but not equivalent.

### What If You Want to Grant Demand Only After Processing Finishes?

You can **defer `request(1)` until the async task completes**:

```java
@Override
public CompletionStage<?> onText(
        WebSocket ws, CharSequence data, boolean last) {
    String snapshot = data.toString();

    CompletableFuture<Void> processed =
            CompletableFuture.runAsync(
                    () -> process(snapshot), workerExecutor);

    return processed.whenComplete((ignored, error) -> {
        if (error == null) {
            ws.request(1);
        }
    });
}
```

This is an **illustrative method**; `process` and `workerExecutor` belong to the application. In practice, processing individual fragments may be invalid format-wise; it is better to accumulate messages up to `last` and process only complete ones, as shown in the full pattern in Section 8.

Define a policy when the task fails: do not blindly grant more demand and ignore the error; let `CompletionStage` complete exceptionally so the JDK invokes `onError` or closes the connection per protocol.

### Do Not Retain Data References Past Stage Lifetime

For `onText`, `CharSequence data` may be reclaimed by the JDK once the returned stage completes; never pass the raw reference to a worker for later use if the stage is already complete. For `onBinary`/`onPing`/`onPong`, `ByteBuffer` follows the same rule.

The safest approach when offloading work outside the callback is to **snapshot data** into an application-owned `String` or `byte[]`. Never rely on a JDK-provided mutable buffer staying intact after the callback finishes.

### Callbacks on the Same WebSocket Are Serialized

`WebSocket.Listener` guarantees callbacks for the **same WebSocket** are never invoked concurrently; the next callback can start only after the current callback **returns**. This is a **non-reentrant** relationship.

However, the next callback can start while the previous callback's `CompletionStage` is still pending. And if the same listener instance is shared across **multiple WebSockets**, callbacks from different connections can run concurrently, so shared state must be synchronized properly. Do not use single-connection sequentiality to assume all async application processing is serialized.

## 8. Listener Pattern with Complete-Message Backpressure

The following pattern manages two aspects:

1. **Every non-final fragment** is accumulated and requests the next callback to keep receiving the in-progress message.
2. Upon receiving the **final fragment**, the application hands the complete message off to a worker executor and **requests the next turn only after processing finishes**. This prevents flooding an unbounded queue when downstream work is slow.

The pattern accepts only **text messages**. If the protocol requires binary, implement a dedicated binary parser rather than silently dropping bytes.

```java
import java.net.http.WebSocket;
import java.nio.ByteBuffer;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.Executor;
import java.util.function.Consumer;

public final class BoundedTextListener implements WebSocket.Listener {
    private static final int MAX_CHARS = 1_000_000;

    private final Executor worker;
    private final Consumer<String> sink;
    private final StringBuilder partial = new StringBuilder();

    public BoundedTextListener(
            Executor worker, Consumer<String> sink) {
        this.worker = worker;
        this.sink = sink;
    }

    @Override
    public void onOpen(WebSocket ws) {
        ws.request(1);
    }

    @Override
    public CompletionStage<?> onText(
            WebSocket ws, CharSequence fragment, boolean last) {

        if (fragment.length() > MAX_CHARS - partial.length()) {
            throw new IllegalStateException("Text message too large");
        }

        // Copy fragment content while it is still valid.
        partial.append(fragment);

        if (!last) {
            // Request another turn for the next part, even if Ping interleaves.
            ws.request(1);
            return CompletableFuture.completedFuture(null);
        }

        String complete = partial.toString();
        partial.setLength(0);

        CompletableFuture<Void> processed =
                CompletableFuture.runAsync(
                        () -> sink.accept(complete), worker);

        // Do not grant demand for a new message while worker is busy.
        return processed.whenComplete((ignored, error) -> {
            if (error == null) {
                ws.request(1);
            }
        });
    }

    @Override
    public CompletionStage<?> onPing(
            WebSocket ws, ByteBuffer data) {
        // JDK automatically replies with Pong per protocol.
        ws.request(1);
        return CompletableFuture.completedFuture(null);
    }

    @Override
    public CompletionStage<?> onPong(
            WebSocket ws, ByteBuffer data) {
        ws.request(1);
        return CompletableFuture.completedFuture(null);
    }

    @Override
    public CompletionStage<?> onBinary(
            WebSocket ws, ByteBuffer data, boolean last) {
        throw new IllegalStateException(
                "Binary messages not supported");
    }

    @Override
    public CompletionStage<?> onClose(
            WebSocket ws, int statusCode, String reason) {
        // Receive ended, no further requests.
        return CompletableFuture.completedFuture(null);
    }

    @Override
    public void onError(WebSocket ws, Throwable error) {
        // Log sanitized message without sensitive data and report failure.
        System.err.println(
                "WebSocket receive failed: " +
                error.getClass().getSimpleName());
    }
}
```

Place the class in **`BoundedTextListener.java`** and compile:

```bash
javac --release 11 BoundedTextListener.java
```

This is a **compilable class** without `main`. To use it, create a bounded `Executor` and an application `Consumer<String>`, then pass the listener to `buildAsync`.

**Design limitations to understand:** This pattern caps accumulated text characters per message and delays demand between messages; it does **not** configure a bounded queue on the worker executor itself, cap total binary frame sizes, or protect against every network-level flooding/DoS vector. If `sink.accept` throws, the stage completes exceptionally and the JDK may invoke `onError`; production code must handle shutdown, telemetry, and resource cleanup properly.

A subtle point: for fragmented messages, the code requests next turns for each fragment and Ping/Pong so the message can finish; after the final fragment, it grants demand only once the message is processed. This is **message-boundary backpressure** built atop **callback-boundary demand primitives**.

## 9. Complete Java 11+ Program: Testing `request(1)` with a Real Loopback WebSocket

To observe `request(n)` actually throttling callbacks, use a tiny WebSocket server fixture running on loopback (`127.0.0.1`). The server performs a standard RFC 6455 WebSocket handshake, sends two **text messages** `"ONE"` and `"TWO"`, and then sends Close with code 1000.

The client listener is designed so that:

- `onOpen` calls `request(1)` only.
- `onText` receives one callback but **does not request the next turn**.
- After receiving `"ONE"`, even though the server already sent `"TWO"`, the listener is not yet permitted the second callback.
- Only when code calls `socket.request(1)` again is the second callback delivered.
- **One more demand** must be granted for `onClose` to run.
- `request(0)` must throw `IllegalArgumentException`.

**The fixture uses a local socket for testing**, does not contact any Internet server, and uses no credentials. It does not replace a production WebSocket server; its purpose is observing the exact Java Client contract.

Save the complete program as **`WebSocketDemandDemo.java`**:

```java
import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.io.OutputStream;
import java.net.InetAddress;
import java.net.ServerSocket;
import java.net.Socket;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.WebSocket;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Base64;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.TimeUnit;

public class WebSocketDemandDemo {
    static void sendFrame(
            OutputStream out, int opcode, byte[] content)
            throws Exception {
        if (content.length >= 126) {
            throw new IllegalArgumentException();
        }
        out.write(0x80 | opcode);
        out.write(content.length);
        out.write(content);
        out.flush();
    }

    static void runServer(ServerSocket listener) {
        try (Socket socket = listener.accept()) {
            BufferedReader reader = new BufferedReader(
                    new InputStreamReader(
                            socket.getInputStream(),
                            StandardCharsets.US_ASCII));
            String line;
            String key = null;

            while ((line = reader.readLine()) != null && !line.isEmpty()) {
                if (line.regionMatches(
                        true, 0, "Sec-WebSocket-Key:", 0, 18)) {
                    key = line.substring(18).trim();
                }
            }

            if (key == null) {
                throw new IllegalStateException("Missing WebSocket key");
            }

            byte[] hash = MessageDigest.getInstance("SHA-1").digest(
                    (key + "258EAFA5-E914-47DA-95CA-C5AB0DC85B11")
                            .getBytes(StandardCharsets.US_ASCII));
            String accept =
                    Base64.getEncoder().encodeToString(hash);

            OutputStream out = socket.getOutputStream();
            String handshake =
                    "HTTP/1.1 101 Switching Protocols\r\n"
                    + "Upgrade: websocket\r\n"
                    + "Connection: Upgrade\r\n"
                    + "Sec-WebSocket-Accept: " + accept + "\r\n\r\n";

            out.write(
                    handshake.getBytes(StandardCharsets.US_ASCII));
            out.flush();

            // Server sends two text messages then Close.
            sendFrame(out, 1, "ONE".getBytes(StandardCharsets.UTF_8));
            sendFrame(out, 1, "TWO".getBytes(StandardCharsets.UTF_8));
            sendFrame(out, 8, new byte[]{3, (byte) 0xE8});
            Thread.sleep(1500);
        } catch (Exception e) {
            throw new RuntimeException(e);
        }
    }

    static final class MeteredListener implements WebSocket.Listener {
        final List<String> events =
                Collections.synchronizedList(
                        new ArrayList<String>());
        final CompletableFuture<String> first =
                new CompletableFuture<>();
        final CompletableFuture<String> second =
                new CompletableFuture<>();
        final CompletableFuture<Integer> closed =
                new CompletableFuture<>();

        @Override
        public void onOpen(WebSocket socket) {
            events.add("open");
            socket.request(1);
        }

        @Override
        public CompletionStage<?> onText(
                WebSocket socket, CharSequence data, boolean last) {
            String value = data.toString();
            events.add("text=" + value + ",last=" + last);
            if (!first.isDone()) {
                first.complete(value);
            } else {
                second.complete(value);
            }
            // Deliberately do NOT request(1) here.
            return CompletableFuture.completedFuture(null);
        }

        @Override
        public CompletionStage<?> onClose(
                WebSocket socket, int code, String reason) {
            events.add("close=" + code);
            closed.complete(code);
            return CompletableFuture.completedFuture(null);
        }

        @Override
        public void onError(WebSocket socket, Throwable error) {
            first.completeExceptionally(error);
            second.completeExceptionally(error);
            closed.completeExceptionally(error);
        }
    }

    public static void main(String[] args) throws Exception {
        try (ServerSocket server = new ServerSocket(
                0, 1, InetAddress.getLoopbackAddress())) {

            CompletableFuture<Void> serving =
                    CompletableFuture.runAsync(
                            () -> runServer(server));

            MeteredListener meter = new MeteredListener();
            WebSocket socket = HttpClient.newHttpClient()
                    .newWebSocketBuilder()
                    .buildAsync(
                            URI.create(
                                    "ws://127.0.0.1:"
                                    + server.getLocalPort() + "/demo"),
                            meter)
                    .get(4, TimeUnit.SECONDS);

            System.out.println(
                    "first=" + meter.first.get(4, TimeUnit.SECONDS));

            try {
                socket.request(0);
                System.out.println("zeroRejected=false");
            } catch (IllegalArgumentException expected) {
                System.out.println("zeroRejected=true");
            }

            Thread.sleep(150);
            long seen = meter.events.stream()
                    .filter(e -> e.startsWith("text="))
                    .count();
            System.out.println(
                    "beforeSecondCredit=" + seen);

            socket.request(1);
            System.out.println(
                    "second=" + meter.second.get(4, TimeUnit.SECONDS));

            socket.request(1);
            System.out.println(
                    "close=" + meter.closed.get(4, TimeUnit.SECONDS));

            System.out.println("events=" + meter.events);
            serving.get(4, TimeUnit.SECONDS);
        }
    }
}
```

Compile and run with JDK 11 or later:

```bash
javac --release 11 WebSocketDemandDemo.java
java WebSocketDemandDemo
```

**Stdout verified with an actual WebSocket handshake and frames:**

```text
first=ONE
zeroRejected=true
beforeSecondCredit=1
second=TWO
close=1000
events=[open, text=ONE,last=true, text=TWO,last=true, close=1000]
```

### What Happened?

1. `onOpen` called `request(1)`, so the client was allowed to invoke the first receive callback.
2. The server sent `"ONE"`, `"TWO"`, and Close; `onText("ONE", true)` consumed the remaining demand. The listener deliberately did **not** request more.
3. The line `beforeSecondCredit=1` shows that at the time of inspection only one text callback had been delivered, even though the server had already sent the second message.
4. `socket.request(1)` in `main` granted one new unit, allowing the `onText("TWO", true)` callback.
5. The next `socket.request(1)` allowed the `onClose(..., 1000, ...)` callback. `onClose` also belongs to the demand-consuming group.
6. `request(0)` threw `IllegalArgumentException` per Javadoc; the program printed `zeroRejected=true`.
7. `events` shows the callback ordering after granting demand; no two text callbacks fired automatically while demand was 0.

**Fixture usage warning:** The server here sends simple, very short frames, requiring no TLS, authentication, or multi-client handling. Never use this fixture class as a production server. Execution timing in a real WebSocket may vary; the content assertions above synchronize on the listener's `CompletableFuture`s.

## 10. Why Does Simply Returning `completedFuture(null)` Not Replenish Turns?

A common mistake is writing:

```java
@Override
public CompletionStage<?> onText(
        WebSocket ws, CharSequence data, boolean last) {
    process(data);
    return CompletableFuture.completedFuture(null);
}
```

Once called, the callback finishes processing and returns a completed stage; however, **demand is not replenished**. If only `request(1)` had been called earlier, the counter is now 0, so the listener stops receiving data.

A similar variant:

```java
@Override
public CompletionStage<?> onText(
        WebSocket ws, CharSequence data, boolean last) {
    process(data);
    return null;
}
```

The Javadoc allows returning `null` and treats it as a normally completed stage so the JDK can reclaim data; **that still does not automatically replenish demand**. To receive more callbacks, you must explicitly call `request(n)` or design a stage/completion handler that grants demand when downstream is ready.

In other words: **stage complete ≠ `request(1)`**.

If a listener relies on default `onText` without overriding, the default includes `request(1)`. Overriding it and returning only `null` loses that demand-replenishment behavior.

## 11. `onClose`, `onError`, and Ending the Connection

### `onClose` Is the Final Receive Callback

`onClose` is invoked when a Close message arrives, and it is a **demand-throttled receive method**. For WebSocket Client, once `onClose` begins, the input side is already closed; no further callbacks occur for that connection afterward.

```java
@Override
public CompletionStage<?> onClose(
        WebSocket ws, int statusCode, String reason) {
    System.out.println("Closed: " + statusCode);
    return CompletableFuture.completedFuture(null);
}
```

If output is not yet closed, completion of the stage returned by `onClose` signals WebSocket that output may be closed; the JDK automatically handles reciprocating Close per the contract. You do not have to manually send Pong for Ping or manually handle the Close handshake in every application. However, the application can call `sendClose` when it needs to proactively close with an appropriate status/reason.

**`sendClose(...)` and `request(n)` are not the same operation.** `sendClose` starts closing the **output** side, not necessarily closing input right away. To close both sides abruptly, use `abort()`; use it only when policy/timeouts require it, and never treat it as a graceful closure.

### `onError` Does Not Wait for Demand

`onError(WebSocket, Throwable)` can be invoked even when demand is 0. When this callback occurs, both input and output are closed and no subsequent listener callbacks follow for that connection.

```java
@Override
public void onError(WebSocket ws, Throwable error) {
    logSanitized(error); // Application method, not a JDK API.
}
```

The snippet above is **illustrative only**. Never throw another exception from `onError`: the Javadoc states behavior when this callback throws is undefined. Report the error to observability systems per policy with sensitive data masked.

### Watch Out for Zero Demand When Needing to Know the Peer Closed

Because `onClose` is a receive method, if the application stops granting demand, a Close message may not be delivered promptly to the listener. Do not design an "indefinite pause" and assume `onClose` is guaranteed to have been delivered to clean up resources. Define deadlines, app states, timeouts, or proactively call `abort()` when a connection cannot continue and exceeds wait policies.

Even so, do not use `request(Long.MAX_VALUE)` just to "ensure `onClose` arrives": doing so renders callback throttling practically meaningless. Pick an appropriate demand level or maintain a dedicated lifecycle strategy.

## 12. WebSocket Backpressure Is Not System-Wide Pressure Control

### `request(n)` Throttles Callbacks, Not Peer Network Sends

When demand drops to 0, Java stops invoking receive callbacks, yet **the peer can still send bytes onto the network**. OS buffers, TCP flow control, HTTP/WebSocket implementations, and other buffers can feel the pressure over time. `request(n)` is not a command sent to the server saying "only send me `n` messages".

Therefore:

- `request(n)` paces **data delivery to the application**.
- TCP flow control can indirectly slow what the peer sends, but it is not an SLA on queue capacity or buffer sizes at every layer.
- To coordinate with the server at the application layer, you may need an application protocol with credits/windows/ACKs/slow-consumer handling or rate limiting.
- Application memory must be protected by bounded queues, message size limits, timeouts, and drop/disconnect policies under overload.

If the listener receives an oversized payload, it can throw or abort per contract rather than accumulating unboundedly.

### Do Not Confuse Receive Demand with Send Backpressure

`WebSocket.request(n)` affects **receive callbacks**. It does not alter how many `sendText` or `sendBinary` calls are allowed.

On the sending side, methods like `sendText`/`sendBinary` return `CompletableFuture<WebSocket>` reflecting send progress. If an application sends many messages, it must manage queues and send ordering per contract, such as chaining futures when needed:

```java
webSocket.sendText("first", true)
        .thenCompose(ws -> ws.sendText("second", true))
        .exceptionally(error -> {
            logSanitized(error); // Application method.
            return null;
        });
```

This is an **illustrative snippet**; exact exception handling and lifecycle depend on the application. `request(n)` does not throttle `sendText` and does not allow bypassing pending-send restrictions.

### Difference from `Flow.Subscription.request(n)`

The WebSocket Javadoc compares the WebSocket–Listener relationship to `Flow.Subscription`–`Flow.Subscriber`. However, they are **two separate APIs**:

| `WebSocket.request(n)` | `Flow.Subscription.request(n)` |
| --- | --- |
| Grants `onText`/`onBinary`/`onPing`/`onPong`/`onClose` invocations | Grants demand for `onNext` items in Flow |
| One callback is not necessarily one complete message | One `onNext` item is one Publisher element under that contract |
| `onOpen` handles initial demand setup | `Flow.Subscriber.onSubscribe` receives the Subscription |
| `onError` does not consume demand | Flow `onError` is also an error signal, on a different lifecycle |
| Has `last` to mark the final fragment | `onNext` has no universal `last` flag across all Publishers |

Do not reuse `Flow.Subscriber` code in place of `WebSocket.Listener` while ignoring WebSocket-specific callbacks.

## 13. Throttling with Batches of `request(n)`

Not every system needs `request(1)`. When downstream has a known capacity, you can grant a **batch** of demand:

```java
@Override
public void onOpen(WebSocket ws) {
    ws.request(8);
}
```

This permits up to eight receive callbacks before new demand must be granted. Yet it **does not mean up to eight messages**, because fragments, ping, pong, and close all consume turns.

A batch strategy fits when:

- Downstream processors and **bounded** queues have room for the expected callback count.
- Each callback processes quickly with bounded size.
- The system tracks backlog and refills demand only as capacity frees up.

A batch strategy does not fit when each callback can carry a massive message without size caps, or when refill criteria are missing. `request(1000)` does not make WebSocket "faster" if CPU, disk, or network is the bottleneck.

### Avoid Accidentally Multiplying Demand

If `onOpen` calls `request(8)`, and **every callback immediately calls `request(8)`** again, demand escalates rapidly. To maintain a maximum window of eight turns, explicitly track granted vs. consumed credits and replenish according to capacity rather than multiplying exponentially.

If you strictly want "one processed callback replenishes one turn" for a window of `n` callbacks, start with `request(n)` and **replenish exactly one turn** after each unit of work finishes, while properly accounting for granted callbacks and fragmented messages. All queues, workers, and byte budgets must still be bounded independently.

## 14. Threading, Buffers, and Long-Lived Operation

### Threading

Callbacks on a **single WebSocket instance** are invoked sequentially and non-reentrantly. That does not mean they always run on the UI thread or a single fixed thread. Never block event/HTTP client threads with slow database calls; offload heavy work to a dedicated executor when needed.

`request(n)` can be called wherever the application is ready to handle more, not exclusively inside `onOpen`/`onText`. The loopback program in Section 9 deliberately called it from `main` after receiving the first signal. Thus, demand replenishment can integrate with queue callbacks, UI lifecycles, or worker task completion.

### Data Lifetimes

- `CharSequence` from `onText`: never access after the returned stage completes; copy into a `String` if retained longer.
- `ByteBuffer` from `onBinary`, `onPing`, `onPong`: read from `position` to `limit`, copying if processed asynchronously after the callback/stage.
- `last` delineates complete text/binary messages, not "the final callback of the connection".
- If a returned `CompletionStage` completes exceptionally or a callback throws, WebSocket may call `onError`; handle error details cleanly and safely.
- Isolate state per WebSocket instance, or synchronize/actor-isolate if a listener instance is reused.

### Timeouts and Shutdown

Do not keep a connection "silent forever" merely because the demand counter is 0. Production applications need connection liveness checks, idle timeouts, heartbeat/ping, and graceful shutdown aligned with system requirements. The WebSocket API does not replace full protocol-level heartbeats, reconnect/backoff, or auth token refresh.

When closing normally:

```java
webSocket.sendClose(WebSocket.NORMAL_CLOSURE, "done")
        .whenComplete((ignored, error) -> {
            if (error != null) {
                webSocket.abort();
            }
        });
```

This is an illustrative snippet. `sendClose` initiates closing the output side; the input side can stay open until Close is received from the peer, `abort` is called, or an error occurs. Never reconnect blindly in an infinite loop on authentication failures or unsupported status codes.

## 15. Common Errors and Fixes

| Symptom | Cause | Fix |
| --- | --- | --- |
| WebSocket connects successfully yet no `onText` fires | Overrode `onOpen` without calling `request(1)` | Grant initial demand in `onOpen` |
| Only one callback ever arrives | Custom callback didn't call `request` again | Explicitly call `request(1)` when ready |
| Stalls mid-way through a long text message | Called `request` only on `last=true`; first `last=false` fragment consumed demand | Request after every non-final fragment |
| A Ping causes data to stop arriving | Overrode `onPing` and forgot to grant new demand | Request again in `onPing` or use default |
| `request(2)` does not deliver two text messages | Demand counts callbacks; Ping/Pong and fragmentation consume turns too | Count actual callbacks; use `last` to assemble messages |
| `request(0)` throws an exception | `n <= 0` is invalid | Omit calling `request` to pause; pass positive values when ready |
| Returned `completedFuture(null)` yet pipeline stalls | Completed stage does not increase demand | Separate stage lifecycle from `request(n)` |
| Work queue grows huge despite `request(1)` | Callback immediately enqueues and requests next turn | Refill only when capacity frees up; use bounded queues |
| Binary data mutates during async processing | Kept reference to JDK-owned `ByteBuffer` past stage | Copy bytes in callback or keep stage incomplete until finished |
| JSON parsing fails | Parsed each fragment as a whole message | Accumulate until `last=true` with byte/char limits |
| Connection Close not delivered to listener | `onClose` is a receive callback and demand was 0 | Manage lifecycle/demand so close is delivered, with timeout/abort policy |
| Errors still arrive while receiving is paused | `onError` is not subject to receive demand | Always handle `onError`; never assume pausing suppresses errors |
| Data from multiple WebSockets overwrites each other | One listener shares unsynchronized state | Per-connection state, synchronization, or queue/actor |
| Confusing `request(n)` with sending `n` messages | `request` governs receiving; sending uses separate APIs | Manage `sendText`/`sendBinary` separately |
| Believing `request(n)` strictly caps all memory | OS/network buffers still exist | Cap message size, queues, processing, timeouts, and transport |
| Using old Java 9/10 incubator APIs | Referenced `jdk.incubator.http` package by mistake | Use standard `java.net.http.WebSocket` from Java 11 |

## 16. Self-Check Questions with Answers

**1.** Does `webSocket.request(3)` guarantee receiving three complete messages?

**Answer:** No. It permits up to three additional **receive callback invocations**, which may include text/binary fragments or Ping/Pong/Close. Fewer than three complete messages may arrive.

**2.** Why might a newly connected listener with an empty `onOpen` override never receive `onText`?

**Answer:** Initial demand is 0. Overriding `onOpen` replaces the default method that calls `request(1)`, so the client must explicitly supply demand.

**3.** Do `onOpen` and `onError` consume demand?

**Answer:** No. `onOpen` runs first and typically supplies demand; `onError` can arrive at any time regardless of demand.

**4.** Is `onClose` a receive method, and does it consume demand?

**Answer:** Yes, per the `WebSocket` Javadoc. `onClose` is the final callback for the connection and must be accounted for in throttling policies.

**5.** A text message arrives via `onText("A", false)` then `onText("B", true)`. How much demand is needed?

**Answer:** Two units of demand to permit the two callbacks; it is still a single `"AB"` message.

**6.** Calling `request(1)` only when `last=true`, when the first message starts with a `last=false` fragment—what happens?

**Answer:** The pipeline can stall because demand was consumed without requesting the next part. Request again after non-final fragments.

**7.** Can `request(0)` or `request(-5)` be used to pause or cancel receiving?

**Answer:** No. `request(n)` requires `n > 0`, otherwise throwing `IllegalArgumentException`. To temporarily stop granting callbacks, stop issuing new requests; to close the connection, use `sendClose`/`abort` per policy.

**8.** When the `CompletionStage` returned from `onText` completes without calling `request`, does the client automatically grant new demand?

**Answer:** No. Stages are not demand. Only explicit `request(n)` calls or default logic in un-overridden callbacks add demand.

**9.** If `onPing` is overridden, what must be done to keep the receive flow from stalling?

**Answer:** Supply subsequent demand (e.g., `request(1)`) when ready, since Ping consumes one turn. The JDK automatically sends Pong; manual `sendPong` is usually unnecessary.

**10.** Can you retain the `ByteBuffer` provided to `onBinary` after the stage completes?

**Answer:** Never rely on it; the JDK can reclaim/reuse the data. Copy the bytes into application-owned memory if still needed past the callback/stage.

**11.** A listener returns an incomplete future and already called `request(1)` in the callback. Must the next callback wait for that future to complete?

**Answer:** No. Per the Javadoc, `CompletionStage` completion is independent of the demand counter; the next callback can start once the current callback returns, even while the prior stage is still pending.

**12.** What is a simple way to process complete messages one by one?

**Answer:** Request again on every non-final fragment to assemble the full message. On `last=true`, process the message (synchronously or asynchronously), requesting more only when downstream is ready; also handle Ping/Pong and size caps.

**13.** Does `WebSocket.request(n)` block the server from sending more bytes over TCP?

**Answer:** Not directly. It limits callbacks delivered to the listener. TCP flow control and buffering operate separately; add application protocols and queue caps for end-to-end pressure control.

**14.** Why is calling `request(8)` initially and then `request(8)` after every callback dangerous?

**Answer:** Demand grows far faster than consumption; the bounded receive window loses meaning and can overload downstream. Replenish credit according to actual capacity.

**15.** Can `Flow.Subscription.request(n)` be used instead of `WebSocket.request(n)`?

**Answer:** No. They are separate APIs despite sharing the demand concept. `WebSocket` uses `WebSocket.Listener` and its specific callbacks directly.

## Official Documentation Still Applicable

- [Java SE 11 — `java.net.http.WebSocket`](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/WebSocket.html): defines `request(long)`, callback counter, `n <= 0`, `sendClose`/`abort`, and receive/send separation.
- [Java SE 11 — `WebSocket.Listener`](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/WebSocket.Listener.html): `onOpen`, `onText`, `onBinary`, `onPing`, `onPong`, `onClose`, `onError`, default requests, and `CompletionStage` lifecycle.
- [Java SE 26 — `WebSocket.Listener`](https://docs.oracle.com/en/java/javase/26/docs/api/java.net.http/java/net/http/WebSocket.Listener.html): confirms callback, stage, and demand rules remain applicable in current JDKs.
- [Java SE 25 — `java.net.http.WebSocket`](https://docs.oracle.com/en/java/javase/25/docs/api/java.net.http/java/net/http/WebSocket.html): reference for request/counter behavior in recent versions.
- [Java SE 11 — `HttpClient`](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.html): creating `WebSocket.Builder` via `newWebSocketBuilder()`.
- [RFC 6455 — The WebSocket Protocol](https://www.rfc-editor.org/rfc/rfc6455.html): frames, continuation, Ping/Pong, Close handshake, protocol framing.

**Remember:** `request(n)` grants **permission to deliver `n` additional receive callbacks**, not `n` messages. `onOpen` and `onError` sit outside the counter; `onText`/`onBinary`/`onPing`/`onPong`/`onClose` all consume demand. Handle `last` to assemble messages, keep `CompletionStage` distinct from demand, and grant more credit only when the processing layer can safely accept it.
