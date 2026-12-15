# Java 11+ — WebSocket: Receiving Text and Binary Messages

## 1. Context: Receiving Data on a WebSocket Connection

`java.net.http.WebSocket` is Java's standard WebSocket client, officially introduced in **Java 11** and still used in current JDKs. Unlike sending one HTTP request and receiving a single response, after a successful handshake WebSocket maintains a bidirectional connection over which the peer can send **multiple messages** within the same session.

In Java 11, applications receive data through **`WebSocket.Listener`**, typically overriding two callbacks:

- **`onText(WebSocket, CharSequence, boolean last)`** — receives a chunk of text data already decoded by WebSocket into a character sequence.
- **`onBinary(WebSocket, ByteBuffer, boolean last)`** — receives a chunk of binary data as raw bytes, with no charset or application structure attached.

Both callbacks receive a **`last`** flag. When `last == true`, **the current message is complete**. When `last == false`, more parts of the same message follow; you must not process that fragment as a complete message if your application protocol requires the entire payload.

The key point is that one *WebSocket message* and one *callback invocation* **do not necessarily correspond 1:1**. The Java API may invoke `onText` or `onBinary` multiple times for a single message; therefore, learners need to understand **fragment assembly**, **demand/backpressure**, and **buffer lifetimes**.

This lesson focuses on **receiving** text/binary. `sendText` and `sendBinary` are mentioned only to avoid confusion with the receiving side. The runnable example uses a WebSocket test double to emit fragments deterministically; it **does not claim to test real handshakes or real networks**.

## 2. Two Message-Receiving Callbacks: Understanding the Parameters

| Callback | Data Type | What Does `last` Mean? | Typical Handling |
| --- | --- | --- | --- |
| `onText(WebSocket ws, CharSequence data, boolean last)` | `CharSequence` containing **character data**; the JDK guarantees it is a valid UTF-16 sequence. | `true` when this text chunk **ends a text message**. | Copy/append into `StringBuilder`, finalize the message when `last` is true, then parse/validate per protocol. |
| `onBinary(WebSocket ws, ByteBuffer data, boolean last)` | Bytes **from `position()` to `limit()`**, not necessarily the entire backing array. | `true` when this binary chunk **ends a binary message**. | Read `remaining()` bytes, copy or consume synchronously, assemble per message, and validate format. |

### Example of Text Split Across Two Callback Invocations

A text message `"Hello Java"` may be delivered to the application as:

```java
onText(ws, "Hello ", false);
onText(ws, "Java", true);
```

This is an example illustrating **two callback invocations**, not a standalone program. Only after the second call do you have the complete message `"Hello Java"`. The `last` flag does **not** mean the WebSocket connection has ended; more messages can arrive afterward.

This matters even if the server "usually sends short messages": never rely on an assumption that every message always arrives in a single callback. Fragmentation also does **not** mean "each network frame maps to exactly one listener invocation" in a way you control; your code must rely on the API's `last` flag.

### ByteBuffer: Do Not Read Outside `remaining()`

Example:

```java
byte[] backing = {99, 1, 2, 88};
ByteBuffer buffer = ByteBuffer.wrap(backing);
buffer.position(1);
buffer.limit(3);

byte[] part = new byte[buffer.remaining()]; // 2 bytes
buffer.get(part);                           // {1, 2}
```

Valid content for the callback is the two bytes `01 02`, not `63 01 02 58`. Do not use `data.array()` as a reliable way to extract the message, because the buffer may be a **direct buffer**, read-only, or have `position/limit` differing from the full array. `data.remaining()` and `data.get(...)` are the standard approach; `data.slice()` can be used when a view is needed, though you must respect data lifetimes.

## 3. Starting to Receive Data: `onOpen` and `WebSocket.request(long)`

`WebSocket` maintains a **demand** counter for receive method invocations. When a WebSocket is newly constructed, this counter is 0. To receive callbacks, the listener must request more:

```java
@Override
public void onOpen(WebSocket webSocket) {
    webSocket.request(1);
}
```

`request(1)` permits one subsequent **receive callback** invocation; it **does not mean "ready to receive one complete message"**. A message split across three callbacks can consume three units of demand.

Per the Java API, receive methods include `onText`, `onBinary`, `onPing`, `onPong`, and `onClose`; `onOpen` and `onError` do not consume demand under this mechanism. WebSocket invokes receive callbacks only when sufficient demand exists; `onError` is a special case that can arrive without prior receive requests.

After finishing a fragment and being ready for the next part:

```java
@Override
public CompletionStage<?> onText(WebSocket ws, CharSequence data, boolean last) {
    // Copy/consume data before completing the stage.
    appendTextFragment(data, last);
    ws.request(1);
    return CompletableFuture.completedFuture(null);
}
```

The snippet above is illustrative and requires defining `appendTextFragment`; the complete program in Section 7 provides concrete handling.

**Note on default methods:** in Java 11, the default implementation of `WebSocket.Listener.onOpen` calls `request(1)`; the default implementations of `onText` and `onBinary` call `request(1)` and return `null`. **However, once you override a method, you are responsible for supplying demand if you want to keep receiving.** Overriding `onText` without calling `request` can stop the connection from delivering subsequent callbacks once demand hits 0.

Calling `request(n)` with `n <= 0` is invalid. Do not reflexively call `request(Long.MAX_VALUE)` if the application can process slowly or accumulate large payloads; demand is a mechanism for controlling incoming workload.

## 4. Two Independent Mechanisms: Demand and `CompletionStage`

The `onText`/`onBinary` signatures return `CompletionStage<?>`:

```java
CompletionStage<?> onText(WebSocket ws, CharSequence data, boolean last);
CompletionStage<?> onBinary(WebSocket ws, ByteBuffer data, boolean last);
```

The returned stage is **not** a new message and **not** the number of requested callbacks. It tells WebSocket **when the listener has finished using the data object** so the JDK can reclaim or reuse that `CharSequence`/`ByteBuffer`.

Per the contract:

- Return `CompletableFuture.completedFuture(null)` when the data has been consumed or copied and you will no longer access `data` afterward.
- Returning `null` is also accepted by the API and treated as a normally completed stage. Using a completed future in examples makes the intent explicit.
- If work continues asynchronously and still needs the original data object, keep the stage **incomplete** until finished; simpler and safer is usually to **copy the data** into an application-owned object first and then complete the stage.
- **An incomplete stage does not automatically decrement or freeze demand.** The number of invocations depends on `request(n)` calls. WebSocket can continue invoking callbacks as long as demand remains, without waiting for the previous fragment's stage to finish.
- If the listener throws an exception or the stage completes exceptionally, WebSocket calls `onError` per the error contract (aside from specified exceptions).

Consequence: the pattern "return a completed future yet keep the JDK-provided `ByteBuffer` to use on another thread" is **unsafe**. The ByteBuffer may be reclaimed or its contents altered by the JDK after the stage completes. Take a snapshot right inside the callback:

```java
int count = data.remaining();
byte[] copy = new byte[count];
data.get(copy);
return CompletableFuture.completedFuture(null);
```

This snippet is an illustrative `onBinary` body; `copy` must be passed to the message assembler or appropriate processing layer before returning. For text, `StringBuilder.append(data)` copies the characters; `data.toString()` can be used to retain a stable `String` when needed.

## 5. Assembling Text Messages Using `last`

Minimal state for one connection:

```java
private final StringBuilder text = new StringBuilder();
```

Inside `onText`:

```java
text.append(data);
if (last) {
    String complete = text.toString();
    text.setLength(0);
    // Process complete as a standalone text message.
}
ws.request(1);
return CompletableFuture.completedFuture(null);
```

This is an illustrative snippet inside a listener class, not a standalone program.

Important points:

1. `text` is the **accumulator for the current message**, not the sum of all messages since the connection opened.
2. Call the business parser only when `last == true`, unless the application protocol **explicitly supports streaming partial text**.
3. After completing a message, reset the `StringBuilder` so the next message does not bleed into the previous one.
4. Text data is delivered as valid Unicode strings. Do not try to re-decode `CharSequence` as if it were a UTF-8 byte array.
5. `StringBuilder.length()` counts **UTF-16 code units**, not UTF-8 bytes or visible characters. Any text size limit using `length` must state that unit clearly.
6. If the message actually contains JSON, parse the JSON with a proper JSON library and validate the schema. `last == true` only indicates the **WebSocket message** is complete; it does **not** mean the JSON payload is valid.

A callback can receive a valid empty text message (0 characters) with `last == true`. Do not skip empty messages just because `data.length() == 0`; the business contract determines whether empty messages are accepted or rejected.

## 6. Assembling Binary Messages Using `last`

Binary data should be treated as **raw bytes**. A simple example uses `ByteArrayOutputStream`:

```java
private final ByteArrayOutputStream binary = new ByteArrayOutputStream();
```

Inside `onBinary`:

```java
int size = data.remaining();
byte[] part = new byte[size];
data.get(part);
binary.write(part, 0, part.length);

if (last) {
    byte[] complete = binary.toByteArray();
    binary.reset();
    // Process complete according to the application's binary format.
}
ws.request(1);
return CompletableFuture.completedFuture(null);
```

This is an illustrative snippet inside a listener class, not runnable standalone. Use the buffer by `position/limit`, not by reading all `capacity()` bytes or calling `array()` assuming a backing array always exists.

Whether binary data represents an image, compressed archive, Protobuf, CBOR, audio, or custom binary format, the **application protocol** determines interpretation. `onBinary` does not infer charset, MIME type, or schema. Convert to `String` only when the payload is **defined as text** and the charset is known:

```java
String decoded = new String(completeBytes, StandardCharsets.UTF_8);
```

This snippet requires `completeBytes` as a complete byte array and importing `java.nio.charset.StandardCharsets`. For truly binary data, arbitrary decoding can corrupt invalid byte sequences.

`ByteArrayOutputStream` holds the entire message in RAM, suitable for demos and bounded small payloads; large messages should be handled via streaming/files/bounded buffers rather than unbounded accumulation.

## 7. Complete Java 11 Program: Testing Text and Binary Fragment Receiving

The example below deterministically tests **`WebSocket.Listener` logic** without a WebSocket server. `TestSocket` is a **test double** implementing `WebSocket` and recording `request(n)` calls. The program invokes listener callbacks directly with prepared data chunks; it **does not simulate the full demand counter, framing, handshake, ping/pong, or networking** of a real WebSocket. This is a unit test for message assembly, data copying, and limit error handling.

`onText` copies characters into `StringBuilder`; `onBinary` reads **only the remaining bytes** in the buffer and takes a snapshot. Both complete a message only when `last == true`. The text limiter counts **UTF-16 units**, while the binary limiter counts **bytes**. The listener returns a completed stage because it retains no JDK-owned data objects.

Save with the exact filename **`WebSocketReceiveDemo.java`**:

```java
import java.io.ByteArrayOutputStream;
import java.net.http.WebSocket;
import java.nio.ByteBuffer;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;

public final class WebSocketReceiveDemo {
    static final class ReceivingListener implements WebSocket.Listener {
        private final int maxTextUnits;
        private final int maxBinaryBytes;
        private final StringBuilder text = new StringBuilder();
        private final ByteArrayOutputStream binary = new ByteArrayOutputStream();
        final List<String> textMessages = new ArrayList<>();
        final List<byte[]> binaryMessages = new ArrayList<>();
        String close = "";

        ReceivingListener(int maxTextUnits, int maxBinaryBytes) {
            if (maxTextUnits < 1 || maxBinaryBytes < 1) {
                throw new IllegalArgumentException("Positive limits required");
            }
            this.maxTextUnits = maxTextUnits;
            this.maxBinaryBytes = maxBinaryBytes;
        }

        @Override
        public void onOpen(WebSocket socket) {
            socket.request(1);
        }

        @Override
        public CompletionStage<?> onText(WebSocket socket, CharSequence part, boolean last) {
            if ((long) text.length() + part.length() > maxTextUnits) {
                throw new IllegalArgumentException("Text message too large");
            }
            text.append(part); // Copy CharSequence before completing the stage.
            if (last) {
                textMessages.add(text.toString());
                text.setLength(0);
            }
            socket.request(1); // Demand counts callbacks, not complete messages.
            return CompletableFuture.completedFuture(null);
        }

        @Override
        public CompletionStage<?> onBinary(WebSocket socket, ByteBuffer part, boolean last) {
            int length = part.remaining(); // Read only [position, limit).
            if ((long) binary.size() + length > maxBinaryBytes) {
                throw new IllegalArgumentException("Binary message too large");
            }
            byte[] snapshot = new byte[length];
            part.get(snapshot); // Copy bytes before completing the stage.
            binary.write(snapshot, 0, snapshot.length);
            if (last) {
                binaryMessages.add(binary.toByteArray());
                binary.reset();
            }
            socket.request(1);
            return CompletableFuture.completedFuture(null);
        }

        @Override
        public CompletionStage<?> onClose(WebSocket socket, int statusCode, String reason) {
            close = statusCode + ":" + reason;
            return CompletableFuture.completedFuture(null);
        }

        @Override
        public void onError(WebSocket socket, Throwable error) {
            System.err.println("WebSocket error: " + error.getClass().getSimpleName());
        }
    }

    static final class TestSocket implements WebSocket {
        long requested;

        @Override
        public void request(long n) {
            if (n <= 0) throw new IllegalArgumentException("n must be positive");
            requested = Math.addExact(requested, n);
        }

        @Override
        public CompletableFuture<WebSocket> sendText(CharSequence text, boolean last) {
            throw new UnsupportedOperationException("No network in this fixture");
        }

        @Override
        public CompletableFuture<WebSocket> sendBinary(ByteBuffer data, boolean last) {
            throw new UnsupportedOperationException("No network in this fixture");
        }

        @Override
        public CompletableFuture<WebSocket> sendPing(ByteBuffer data) {
            throw new UnsupportedOperationException("No network in this fixture");
        }

        @Override
        public CompletableFuture<WebSocket> sendPong(ByteBuffer data) {
            throw new UnsupportedOperationException("No network in this fixture");
        }

        @Override
        public CompletableFuture<WebSocket> sendClose(int code, String reason) {
            throw new UnsupportedOperationException("No network in this fixture");
        }

        @Override
        public String getSubprotocol() { return ""; }

        @Override
        public boolean isOutputClosed() { return false; }

        @Override
        public boolean isInputClosed() { return false; }

        @Override
        public void abort() { }
    }

    static String hex(byte[] bytes) {
        StringBuilder result = new StringBuilder();
        for (byte b : bytes) {
            if (result.length() != 0) result.append(' ');
            result.append(String.format("%02X", b & 0xFF));
        }
        return result.toString();
    }

    public static void main(String[] args) {
        ReceivingListener listener = new ReceivingListener(64, 64);
        TestSocket socket = new TestSocket();

        listener.onOpen(socket);
        System.out.println("open-demand=" + socket.requested);

        StringBuilder mutableText = new StringBuilder("Xin ");
        listener.onText(socket, mutableText, false).toCompletableFuture().join();
        mutableText.setLength(0); // Proves that the fragment was copied.
        listener.onText(socket, "chao world", true).toCompletableFuture().join();

        byte[] underlying = {99, 1, 2, 88};
        ByteBuffer slice = ByteBuffer.wrap(underlying);
        slice.position(1);
        slice.limit(3);
        listener.onBinary(socket, slice, false).toCompletableFuture().join();
        underlying[1] = 0;
        underlying[2] = 0;

        byte[] lastPart = {(byte) 0xFF};
        listener.onBinary(socket, ByteBuffer.wrap(lastPart), true)
                .toCompletableFuture().join();
        lastPart[0] = 0;

        System.out.println("text-count=" + listener.textMessages.size());
        System.out.println("text-value=" + listener.textMessages.get(0));
        System.out.println("binary-count=" + listener.binaryMessages.size());
        System.out.println("binary-hex=" + hex(listener.binaryMessages.get(0)));
        System.out.println("receive-requests=" + socket.requested);

        listener.onClose(socket, 1000, "done").toCompletableFuture().join();
        System.out.println("close=" + listener.close);

        ReceivingListener small = new ReceivingListener(4, 3);
        TestSocket secondSocket = new TestSocket();
        small.onOpen(secondSocket);
        try {
            small.onText(secondSocket, "12345", true);
            System.out.println("oversized-text=unexpected-success");
        } catch (IllegalArgumentException ex) {
            System.out.println("oversized-text=IllegalArgumentException");
        }
    }
}
```

Compile and run on JDK 11 or later. `--release 11` verifies Java 11 syntax/API compatibility:

```bash
javac -encoding UTF-8 --release 11 WebSocketReceiveDemo.java
java WebSocketReceiveDemo
```

**Exact verified stdout:**

```text
open-demand=1
text-count=1
text-value=Xin chao world
binary-count=1
binary-hex=01 02 FF
receive-requests=5
close=1000:done
oversized-text=IllegalArgumentException
```

Interpretation:

1. `open-demand=1`: `onOpen` called `request(1)` once.
2. `text-count=1` and `text-value=Xin chao world`: two `onText` calls (first fragment `last=false`, final fragment `last=true`) were assembled into **one message**. `mutableText.setLength(0)` after the first callback did not alter the accumulated message because the listener copied the data.
3. `binary-count=1`, `binary-hex=01 02 FF`: two binary fragments became a single three-byte message. The callback read only `position=1..limit=3` of the first buffer; mutations to the backing array after the callback did not alter the saved message.
4. `receive-requests=5`: one `request(1)` from `onOpen` + four `request(1)` calls from two text callbacks and two binary callbacks. **This is the demand call count on the test double**, not a measurement of a real WebSocket's internal counter.
5. `close=1000:done`: the listener received simulated termination info from `onClose`.
6. `oversized-text=IllegalArgumentException`: the test double passed a fragment exceeding the 4 UTF-16 unit limit; the listener rejected it. On a real WebSocket connection, if a listener throws an exception, the runtime can terminate via `onError` per the contract. The test double does not automatically call `onError` because it does not implement real dispatch mechanics.

## 8. Using the Listener with a Real WebSocket Client

When connecting to an accessible WebSocket server, use `HttpClient`'s builder:

```java
// Integration illustration, NOT a standalone runnable program.
// Requires importing HttpClient, WebSocket, URI, Duration.
// The address must be configured for a real WebSocket server.
WebSocket.Listener listener = new ReceivingListener(1_000_000, 2_000_000);

CompletableFuture<WebSocket> connected = HttpClient.newHttpClient()
        .newWebSocketBuilder()
        .connectTimeout(Duration.ofSeconds(5))
        .buildAsync(URI.create("wss://ws.example.com/events"), listener);

// After handshake succeeds, WebSocket uses listener to receive data.
// Handle connected and connection lifecycle per application design.
```

`ReceivingListener` is the class from Section 7, though in a real project you should design a dedicated listener with callbacks/queues/handlers for business logic rather than retaining every message indefinitely in a `List`. The URI `wss://ws.example.com/events` is only an **example**, not a tested endpoint.

Additional notes:

- **`ws://`** is WebSocket without TLS; **`wss://`** protects the connection with TLS. When authentication and sensitive data are involved, prefer `wss://`.
- `buildAsync(URI, listener)` performs connection/handshake asynchronously and returns `CompletableFuture<WebSocket>`. Handshake completion **does not mean all future messages have arrived**.
- `connectTimeout` limits connection establishment per the API; it does not limit total message lifetime, idle timeout, or total work inside the listener.
- For tokens/cookies/extra headers, use `WebSocket.Builder.header(...)` when permitted; do not manually alter WebSocket handshake control headers. Never hardcode secrets or log tokens.
- `WebSocket` is used per connection. A `WebSocket.Listener` can receive callbacks from multiple WebSockets if intentionally shared, in which case state and thread-safety must be managed per connection.

**Do not call `connected.join()` or block on event-loop/UI threads just to "turn async into sync".** In UI applications or multi-connection services, handle future completion/exceptions without locking coordinating threads.

## 9. Errors, Closing Connections, and Control Frames

### `onClose`

```java
@Override
public CompletionStage<?> onClose(WebSocket ws, int statusCode, String reason) {
    // Record status, release any partially assembled message if needed.
    return CompletableFuture.completedFuture(null);
}
```

`onClose` is invoked when a Close message is received. It is the final listener call for that connection under the API contract; no further data-receiving callbacks follow `onClose`. The stage returned from `onClose` participates in coordinating output closure and does not carry the same data-reclamation meaning as `onText`/`onBinary`.

If a message still has incomplete fragments when the connection closes, **discard or mark the partial message as failed per protocol**, never treating it as a complete message. When the application needs to close proactively, `WebSocket.sendClose(code, reason)` is the **send** close operation, distinct from `onClose` which is the **receive** close callback.

### `onError`

```java
@Override
public void onError(WebSocket ws, Throwable error) {
    // Record error, clean up state; do not throw another exception.
}
```

`onError` can arrive at any time after `onOpen`, and per the Javadoc, when this callback starts both input and output are closed. It is the final callback for that WebSocket. Never throw a new exception from `onError` because the resulting behavior is undefined. Distinguish **I/O or protocol errors** from **application content validation errors** if you want the application to keep using the connection after rejecting a malformed business message: do not throw recklessly from the listener if you only intend to reject one record.

### Ping/Pong

Besides text/binary, WebSocket has `onPing` and `onPong`. When not overridden, the listener's default implementation requests one more callback. The JDK WebSocket automatically sends a matching Pong when receiving Ping per its standard contract; normally you **do not** need to write a manual `sendPong` inside `onPing`.

If you override `onPing`/`onPong`, remember `request(1)` and `ByteBuffer` lifetimes as well. Ping/Pong are **control frames**, not text/binary parts to be appended into your message. A fragmented message may have control frames interleaved in between.

## 10. Lifecycle, Concurrency, and Heavy Processing

The Javadoc specifies that callbacks for the **same WebSocket** are invoked strictly sequentially and non-reentrantly: the next listener call begins only after the previous one returns. This allows keeping `StringBuilder` and `ByteArrayOutputStream` as state for **one connection** without locking around every operation.

However, when the same listener is used for **multiple WebSockets**, callbacks from different connections **may run concurrently** and single shared buffers would easily mix messages. Therefore:

- Each connection should have its own **listener/state**, or bind state to the WebSocket with full thread-safety protection.
- Do not use a global `StringBuilder` across all clients.
- Do not perform blocking DB queries, `Thread.sleep`, blocking `join/get`, massive payload parsing, or long CPU tasks directly inside callbacks if it can stall receiving.
- If heavy processing is required, **copy the necessary bytes/text** and hand them off to a bounded executor/queue. Call `request(1)` only while capacity remains under your backpressure policy.
- Monitor memory, queue depth, connection count, and messages-per-second; a single message may split into many fragments and each fragment consumes resources.

**Do not use the returned future as the sole "flow valve":** `CompletionStage` manages data lifetime, whereas `request` manages callback delivery count. The two mechanisms are related yet **independent**. When offloading processing to another thread, consider a dedicated bounded queue and grant demand after processing or safely accepting responsibility for the message.

## 11. Size Limits and Untrusted Data

A WebSocket receiving data from the network may encounter huge payloads or excessive numbers of fragments. To prevent failures:

| Issue | Safeguard |
| --- | --- |
| Overly long text message | Limit UTF-16 code units, or limit bytes at a layer with byte access; do not confuse `String.length()` with UTF-8 bytes. |
| Overly long binary message | Check `(long) accumulatedBytes + data.remaining() <= MAX` **before** allocating arrays. |
| Too many small fragments | Enforce total message limits, deadlines/timeouts, and fragment count caps when needed; never accumulate infinitely. |
| Memory growth from retaining all messages | Hand messages to bounded consumers/queues, not an unbounded `ArrayList` like the demo. |
| Invalid binary schema | Parse with a defined codec (CBOR/Protobuf/image/custom format); validate header, type, length, and integrity. |
| Invalid text JSON/schema | Parse only after the text message is complete; validate parser, schema, and business rules. |
| `ByteBuffer` mutated unexpectedly | Snapshot within callback scope or keep stage incomplete per rules; never hold buffer past completed stage. |
| Connection lost mid-message | Discard/fail the incomplete portion; report status and never emit a fabricated message. |
| Processing slower than receive rate | Throttle via `request(n)` and queues/backpressure; never request infinite demand and buffer unboundedly. |

In the runnable example, size checks use `(long) text.length() + part.length()` or `(long) binary.size() + length` to avoid `int` overflow during pre-checks. Only after passing the quota check is a new array allocated.

The application layer still needs limits on message rate, wait times, concurrent connections, and retries/reconnects. **`wss` protects the transport channel**, not schema compliance or sender authorization.

## 12. How to Test Receiving Text/Binary

Categorize tests by behavior, not merely checking "whether the callback ran":

| Test | Fixture | Assertion |
| --- | --- | --- |
| Single-fragment text | `onText(..., "hello", true)` | One message `"hello"` delivered exactly once. |
| Multi-fragment text | `"Xin "`/`false`, `"chao"`/`true` | Complete message emitted only after the final fragment. |
| Mutable/ephemeral text | Pass `StringBuilder`, mutate source after callback | Stored result remains intact thanks to copying in callback. |
| Multi-fragment binary | Buffer with `position/limit`, then final fragment | Final bytes match in order, with no extra bytes taken. |
| Backing array mutated | Overwrite original array after completed stage | Saved snapshot remains unchanged. |
| Demand | `onOpen` and each receive callback call `request(1)` | Count **invocation demand**, not message count. |
| Empty message | Empty text `""`/empty binary buffer with `last=true` | Depending on contract, empty message handled properly. |
| Close mid-message | `last=false` followed by `onClose` | Partial message is not emitted as complete. |
| Payload over quota | Fragment exceeding max | Clear error reported, buffer never expands unboundedly. |
| Malformed message | Invalid JSON/schema text, invalid binary codec | Rejected at parse/validate layer, distinct from WebSocket transport errors. |
| Real network behavior | Local WebSocket test server with handshake, fragments, ping/close | Verify real callbacks, connection lifetime, TLS/proxy/auth in dedicated test env. |

The Section 7 example is a **listener unit test** using a test double, so there is no guarantee a real WebSocket emits the exact same fragment split as the fixture. When verifying runtime events, use a **controlled test WebSocket server** (never a production server) and assert on **complete messages**, independent of frame/callback count per message.

In CI, replace `System.out.println` calls with assertions (`assertEquals`, `assertArrayEquals`, `assertThrows`), and create a fresh fixture per case to avoid shared state. Exceeding limits is a negative test; with a real socket, choosing whether to close the connection or return an application-level error depends on the business protocol.

## 13. Common Misconceptions

| Misconception | Correct Understanding |
| --- | --- |
| "`onText` is called exactly once per text message." | Not guaranteed; rely on `last` to assemble complete messages. |
| "`last=true` means the WebSocket is closing." | Ends only the **current message**, not the connection. |
| "`request(1)` requests one complete message." | It grants **one receive method invocation**; a message can span multiple callbacks. |
| "While `CompletionStage` is incomplete, no new callbacks arrive." | Not guaranteed; demand is a separate mechanism. |
| "Overriding `onText` without `request` still keeps receiving forever." | Once demand reaches zero, the listener stops receiving callbacks as expected. |
| "Returning a completed future and keeping `ByteBuffer` to read later is safe." | No; the buffer can be reclaimed/reused after the stage completes. |
| "`ByteBuffer.array()` always equals the exact message." | False: direct buffers, read-only buffers, `position`/`limit`, and backing arrays break that assumption. |
| "`ByteBuffer.capacity()` is the number of newly received bytes." | False: use `remaining()` over `position..limit`. |
| "Binary data is always UTF-8." | No; bytes can be any format. |
| "Received text is guaranteed to be valid JSON/schema." | No; parse and validate after assembling the complete message. |
| "One listener can safely share a buffer across multiple WebSockets." | Callbacks across connections can run concurrently; per-connection state or synchronization is required. |
| "Limiting text with `String.length()` caps network bytes." | No; it counts **UTF-16 code units**. |
| "You can request infinite demand to skip backpressure." | Risks receiving faster than processing capacity; bound demand. |
| "Ping is a fragment of the binary message being assembled." | Ping/Pong are control frames with separate callbacks. |
| "The Section 7 test double proves handshake/proxy/TLS work." | No; it tests only listener logic and demand calls. |

## 14. Java 11+ Implementation Checklist

1. Create a `WebSocket.Listener` **per connection** or manage isolated state per socket.
2. Inside `onOpen`, call `request(1)` or set intentional initial demand.
3. Inside `onText`, copy `CharSequence`, check quota, and assemble fragments; process complete messages only when `last=true`.
4. Inside `onBinary`, use `data.remaining()`/`data.get(...)` over `position..limit`, copying before completing the stage.
5. Distinguish `request(n)` demand from `CompletionStage` data lifetimes; never retain buffers past completion.
6. Replenish demand according to processing capacity and queue policy; do not block on heavy work directly inside the listener.
7. Clearly define encoding/codec and parsers at the application layer; binary is not text by default.
8. Handle `onClose`/`onError`, clean up partial messages, resources, and connection state.
9. Enforce limits on bytes/characters, fragment count, time, and message count; do not retain full history in RAM.
10. Unit-test fragments and data snapshots with a test double; integration-test handshake, ping/pong, closure, and real payloads with a dedicated test server.
11. For real services, use `wss://` for confidential data and enforce authentication/authorization; WebSocket does not validate schemas itself.

### Official Documentation

- [Oracle Java SE 11 — `WebSocket.Listener`, `onText`, `onBinary`, `onOpen`, `onClose`, `onError`](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/WebSocket.Listener.html)
- [Oracle Java SE 11 — `WebSocket`, demand counter, `request(long)`, `sendText`, `sendBinary`](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/WebSocket.html)
- [Oracle Java SE 11 — `WebSocket.Builder`: `buildAsync` and `connectTimeout`](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/WebSocket.Builder.html)
- [Oracle Java SE 25 — `WebSocket.Listener`: callback contract continues to be maintained](https://docs.oracle.com/en/java/javase/25/docs/api/java.net.http/java/net/http/WebSocket.Listener.html)
- [Oracle Java SE 25 — `WebSocket`: current demand and message contract](https://docs.oracle.com/en/java/javase/25/docs/api/java.net.http/java/net/http/WebSocket.html)
