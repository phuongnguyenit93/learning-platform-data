# WebSocket Client: Handling Fragmentation and Receive Throttling (Java 11+)

## Objectives

After this lesson, you will be able to: (1) distinguish between a WebSocket message, a frame, and individual data chunks delivered to a Java listener; (2) properly reassemble text/binary messages using the `last` flag; (3) use the `request(n)` mechanism to regulate receive callback invocations; (4) avoid unbounded buffer growth or accessing data after the library is permitted to reuse it; and (5) test connections when data arrives piecemeal, slowly, or disconnects mid-stream.

This lesson uses the standard API in the `java.net.http` module: `HttpClient`, `WebSocket`, and `WebSocket.Listener`, introduced in Java 11 and still present in modern JDKs. No external WebSocket library is required to implement a client. WebSocket is appropriate when a long-lived bidirectional channel is needed; the application must still define its own message format, maximum size limits, and business handling logic.

## 1. Understanding Messages, Frames, and Callbacks Correctly

- **Message**: the application's logical unit of data—a text or binary message. A message may be transmitted across one frame or multiple frames.
- **Frame**: the WebSocket protocol unit on the wire. When fragmented, the first frame specifies text/binary, subsequent frames are continuation frames, and the final frame carries the `FIN` flag. Ping/Pong are control frames and may appear between frames of a message.
- **Receive callback**: an invocation by the JDK of `onText` or `onBinary`. This is the application-level view. Do not assume one callback always equals one frame or one message, nor infer callback boundaries from the sender's number of `send` calls.
- **`last`** in `onText`/`onBinary`: `false` means the current message has more parts coming; `true` means the current part finishes the message. `last` does not mean "the entire connection has ended".

For example, the single text message "Xin chào Java" might arrive as follows:

| Callback invocation | data | last | Handling |
| --- | --- | --- | --- |
| onText #1 | "Xin " | false | Accumulate, do not emit message yet |
| onText #2 | "chào " | false | Keep accumulating |
| onPing | Control frame | No `last` | Handle separately, do not clear text being assembled |
| onText #3 | "Java" | true | Assemble and emit one message "Xin chào Java" |

It could also arrive in a single `onText` call containing the entire string with `last=true`. For binary messages, assemble bytes in order from `position` to `limit` of each `ByteBuffer`. WebSocket does not allow arbitrarily interleaving text fragments of one message with binary fragments of another message; Ping/Pong are control frames that are allowed in between.

**Core rule:** only hand data off to the complete-message processing layer when `last=true` arrives. If a system is designed for incremental streaming, it must explicitly define streaming semantics and preserve ordering; individual chunks cannot be treated as standalone messages.

## 2. Callbacks of Java `WebSocket.Listener`

| Method | Primary role | Key notes |
| --- | --- | --- |
| onOpen(WebSocket) | Connection established | If overridden, call `request(1)` to start receiving; initial demand counter is 0 |
| onText(WebSocket, CharSequence, boolean last) | Receives a text part | Copy or process data within valid lifecycle; assemble until `last=true` |
| onBinary(WebSocket, ByteBuffer, boolean last) | Receives a binary part | Use `remaining()`, `position`/`limit`; do not retain the original `ByteBuffer` beyond permitted lifetime |
| onPing(WebSocket, ByteBuffer) | Receives Ping | JDK automatically sends the matching Pong; callback still consumes one demand unit |
| onPong(WebSocket, ByteBuffer) | Receives Pong | Also consumes one demand unit |
| onClose(WebSocket, int, String) | Peer closed incoming side | Final callback for this connection; do not request further |
| onError(WebSocket, Throwable) | Connection or callback error | Final callback; log cause and release resources |

For a single `WebSocket`, the JDK invokes listener methods sequentially, never starting the next callback before the previous one returns. However, if **the same listener instance serves multiple WebSockets**, different connections can invoke it concurrently: do not share a `StringBuilder` or counters without isolating state per connection.

The `CharSequence` and `ByteBuffer` parameters belong to a lifecycle managed by `WebSocket`. The `CompletionStage` returned by a callback tells the JDK when it may reclaim/reuse the data; returning `null` means it may be reclaimed immediately. Therefore, if work runs asynchronously, **copy** the characters/bytes before the callback returns, or manage the data's `CompletionStage` properly. The code below always copies before returning `null`.

## 3. Demand: `request(n)` Regulates Callback Invocations, Not Message Count

`WebSocket` maintains a demand counter. Initially `demand=0`. Each call to `webSocket.request(n)` with `n>0` adds `n` to the counter. Each time the JDK invokes **one** of `onText`, `onBinary`, `onPing`, `onPong`, or `onClose`, the counter decreases by 1. When demand reaches 0, the JDK stops invoking receive callbacks. `onOpen` and `onError` do not consume demand. Calling `request(0)` or `request(negative)` throws `IllegalArgumentException`.

Example policy of "after each handler step, allow one more callback":

1. `onOpen` calls `request(1)`: `demand=1`.
2. `onText("Xin ", false)` arrives: `demand=0`; copy text part, then call `request(1)`.
3. `onPing` arrives: `demand=0`; handle Ping (JDK sends Pong automatically), then call `request(1)`.
4. `onText("chào", true)` arrives: `demand=0`; process complete message, then call `request(1)`.
5. If the peer sends Close, `onClose` consumes the remaining demand unit; the connection ends.

In this example, **three receive callbacks produced just one text message**. Thus `request(1)` does not mean "allow receiving one message". Forgetting to call `request` after `onOpen` or missing `request` in the Ping/Pong branches can make an application appear "stalled" even though the socket remains open.

Two mechanisms that are often confused:

- **Demand** determines how many more times the JDK may invoke the listener. It is the receive-throttling mechanism.
- **The `CompletionStage` returned by `onText`/`onBinary`/`onPing`/`onPong`** tells the JDK when it may reclaim callback data. `CompletionStage` **does not automatically increment, decrement, or block** demand. If you want to wait for business logic before receiving more, place `request(1)` where the work completes.

This mechanism helps prevent callbacks from flooding the application, but **does not guarantee control over all OS, network, and server buffers**. Always pair it with message size limits, queue bounds, timeouts, and connection-closing rules.

## 4. Runnable Java 11+ Example: Assembling Text/Binary and Controlling Demand

**FragmentedWebSocketClient.java** below uses only JDK APIs. The program connects to a WebSocket echo server you have access to, sends a message via two `sendText` calls, and awaits one complete text response. Each callback is driven at a `request(1)` pace; text and bytes are assembled according to `last`; each message has a memory limit. Since receive-side fragmentation boundaries are not guaranteed to match the sender's, the program prints only the final assembled content.

~~~java
import java.io.ByteArrayOutputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.WebSocket;
import java.nio.ByteBuffer;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.TimeUnit;

public final class FragmentedWebSocketClient {
    private static final int MAX_TEXT_CHARS = 64 * 1024;
    private static final int MAX_BINARY_BYTES = 1024 * 1024;

    static final class AssemblingListener implements WebSocket.Listener {
        private final StringBuilder textParts = new StringBuilder();
        private final ByteArrayOutputStream binaryParts = new ByteArrayOutputStream();

        final CompletableFuture<String> firstText = new CompletableFuture<>();
        final CompletableFuture<Void> closed = new CompletableFuture<>();

        @Override
        public void onOpen(WebSocket ws) {
            System.out.println("CONNECTED");
            ws.request(1); // Allow the first receive callback
        }

        @Override
        public CompletionStage<?> onText(WebSocket ws,
                                         CharSequence part,
                                         boolean last) {
            // Subtract first to avoid integer overflow when adding lengths.
            if (part.length() > MAX_TEXT_CHARS - textParts.length()) {
                fail(ws, "Text message exceeded limit");
                return null;
            }

            textParts.append(part); // Copy content while still valid
            if (last) {
                String complete = textParts.toString();
                textParts.setLength(0); // Ready for the next message
                System.out.println("TEXT: " + complete);
                firstText.complete(complete);
            }

            ws.request(1); // Callback finished, allow one more delivery
            return null;
        }

        @Override
        public CompletionStage<?> onBinary(WebSocket ws,
                                           ByteBuffer part,
                                           boolean last) {
            int count = part.remaining(); // Read only position..limit
            if (count > MAX_BINARY_BYTES - binaryParts.size()) {
                fail(ws, "Binary message exceeded limit");
                return null;
            }

            byte[] copy = new byte[count];
            part.get(copy);          // Do not retain the original ByteBuffer
            binaryParts.writeBytes(copy);
            if (last) {
                byte[] complete = binaryParts.toByteArray();
                binaryParts.reset();
                System.out.println("BINARY: " + complete.length + " bytes");
                // Real app: decode/validate the format of complete here.
            }

            ws.request(1);
            return null;
        }

        @Override
        public CompletionStage<?> onPing(WebSocket ws, ByteBuffer message) {
            // JDK automatically sends Pong in response to Ping.
            ws.request(1); // Ping also consumes one demand unit
            return null;
        }

        @Override
        public CompletionStage<?> onPong(WebSocket ws, ByteBuffer message) {
            ws.request(1); // Pong also consumes one demand unit
            return null;
        }

        @Override
        public CompletionStage<?> onClose(WebSocket ws,
                                          int statusCode,
                                          String reason) {
            System.out.println("CLOSE " + statusCode + ": " + reason);
            firstText.completeExceptionally(
                    new IllegalStateException("Peer closed before text reply"));
            closed.complete(null);
            return null; // Do not request further after Close
        }

        @Override
        public void onError(WebSocket ws, Throwable error) {
            firstText.completeExceptionally(error);
            closed.completeExceptionally(error);
        }

        private void fail(WebSocket ws, String message) {
            IllegalStateException error = new IllegalStateException(message);
            firstText.completeExceptionally(error);
            closed.completeExceptionally(error);
            ws.abort(); // Stop immediately when oversized data arrives
        }
    }

    public static void main(String[] args) {
        if (args.length != 1) {
            System.err.println(
                    "Usage: java FragmentedWebSocketClient <WebSocket-URI>");
            return;
        }

        URI uri = URI.create(args[0]);
        String scheme = uri.getScheme();
        if (!"ws".equals(scheme) && !"wss".equals(scheme)) {
            throw new IllegalArgumentException("URI must use ws or wss");
        }

        AssemblingListener listener = new AssemblingListener();
        WebSocket ws = HttpClient.newHttpClient()
                .newWebSocketBuilder()
                .connectTimeout(Duration.ofSeconds(10))
                .buildAsync(uri, listener)
                .join();

        try {
            // Two parts belonging to the SAME outgoing message.
            ws.sendText("Xin ", false)
              .thenCompose(socket -> socket.sendText("chào WebSocket!", true))
              .join();

            // Echo server should reply with text; otherwise time out explicitly.
            listener.firstText.orTimeout(10, TimeUnit.SECONDS).join();
        } finally {
            if (!ws.isOutputClosed()) {
                try {
                    ws.sendClose(WebSocket.NORMAL_CLOSURE, "")
                      .orTimeout(3, TimeUnit.SECONDS).join();
                } catch (CompletionException error) {
                    ws.abort();
                }
            }
            try {
                listener.closed.orTimeout(3, TimeUnit.SECONDS).join();
            } catch (CompletionException error) {
                ws.abort(); // Fallback when peer does not complete closing
            }
        }
    }
}
~~~

Compile with JDK 11 or later (e.g., JDK 17 or 21):

~~~bash
javac FragmentedWebSocketClient.java
java FragmentedWebSocketClient "$ECHO_WS_URL"
~~~

In PowerShell, the equivalent environment variable argument is: **java FragmentedWebSocketClient $env:ECHO_WS_URL**. Set `ECHO_WS_URL` to the `ws://` or `wss://` URI of a real echo server before running. No additional dependencies are needed. If the server echoes the sent data verbatim, the expected content line is:

~~~text
TEXT: Xin chào WebSocket!
~~~

The number of callbacks and how the server replies to Close depend on the server/network; do not assert that the reply will arrive in exactly two fragments as sent. If the server does not echo text, the program reports a timeout instead of waiting forever. When running over the Internet, prefer `wss://` to encrypt traffic.

### Why Does This Example Handle Things Properly?

1. **Makes no assumption on fragment count:** `onText`/`onBinary` accumulate until `last=true`, then reset the buffer for the next message.
2. **Does not retain live callback data:** `StringBuilder.append` copies characters; `ByteBuffer` is copied into `byte[]` immediately inside the callback; returning `null` is safe once data has been copied.
3. **Does not grant unbounded demand:** starts with `request(1)` and replenishes one unit after each callback finishes, including Ping/Pong. Close/Error mark termination.
4. **Per-message bounds:** `MAX_TEXT_CHARS` and `MAX_BINARY_BYTES` prevent an infinitely fragmented message from growing the application buffer without bound. On overflow, the example chooses `abort`; production systems should define the error policy with the server.
5. **Ordered sending:** `thenCompose` waits for the first `sendText` to complete before sending the final part. Passing `false` then `true` represents a single outgoing message. Never issue two concurrent data send operations arbitrarily.

**Limitations of the example:** the program demonstrates receiving the first text reply, while also being able to log binary messages if the server sends any. It does not define a business protocol for binary frames and does not auto-reconnect. The text limit uses UTF-16 character units, not UTF-8 bytes; if your application contract enforces a byte limit, add the corresponding byte-size check. Callback handling here is brief; for slow business logic, use the throttling pattern in the next section.

## 5. Throttling to Actual Processing Speed: Request Only When Downstream Is Ready

In the example above, printing a complete message is fast. If each message needs to write to a database, decompress, call an API, or parse large payloads, you should not perform heavy work inside the network callback or immediately request more data, which lets work pile up. You can process asynchronously **after copying the data into a self-managed object**, and call `request(1)` only when the task completes.

The snippet below illustrates how to **replace the `last=true` branch of `onText`** in a listener that has its own `ExecutorService worker` and a `handleCompleteText(String)` method. This is an integration pattern, not a standalone program:

~~~java
// Inside onText, after appending part to textParts:
if (!last) {
    ws.request(1); // More fragments of the same message remain, keep receiving
    return null;
}

String complete = textParts.toString();
textParts.setLength(0); // Already copied, no need to retain original CharSequence

CompletableFuture.runAsync(() -> handleCompleteText(complete), worker)
        .whenComplete((ignored, error) -> {
            if (error == null && !ws.isInputClosed()) {
                ws.request(1); // Only open the next slot after downstream finishes
            } else if (error != null) {
                ws.abort(); // Apply corresponding error/close policy
            }
        });
return null;
~~~

Here, when `last=true` and work is still running, no further `request` is issued, so the connection's demand can drop to 0. Returning `null` for the callback's `CompletionStage` **does not create backpressure by itself**; where `request` is called is what achieves it. Because the data was copied, the JDK can reuse its buffer without affecting the async task.

If using a multi-worker queue, define maximum queue capacity, processing order, and full-queue policy. If message order must be preserved, use a single sequential worker per connection or an appropriate sequencing mechanism; do not assume parallel workers will finish in send order. Also manage the worker's lifecycle, cancel tasks on Close/Error, and avoid calling `request` after input is closed.

**Do not confuse:** returning an incomplete `CompletableFuture` from `onText` only governs permission to reuse callback data; it is **not** a signal to pause demand. To wait for async work to finish before receiving more, you must defer the `request(1)` call.

## 6. Outbound Fragmentation and API Constraints

- `sendText(part, false)` sends part of a text message; `sendText(part, true)` ends that message. `sendBinary(ByteBuffer, last)` works analogously for binary.
- Each send call returns `CompletableFuture<WebSocket>`; use `thenCompose`/chaining to preserve order. Attempting a new text/binary send while the previous one is still pending, or switching types before the current message finishes, can throw `IllegalStateException`.
- Do not mutate the `CharSequence` while `sendText` is still in flight; do not touch a `ByteBuffer` while `sendBinary` is using it. Once binary sending completes, the buffer's position has been consumed per the API contract.
- `sendPing`/`sendPong` use control frames with a maximum payload of 125 bytes. Java's WebSocket client automatically replies with Pong upon receiving Ping; do not manually send a duplicate Pong.
- `sendClose(WebSocket.NORMAL_CLOSURE, "")` performs a normal outbound close; the receive side may remain open until the peer closes. `abort()` terminates both directions immediately.
- **Exact Java API note:** although the WebSocket protocol defines Close code 1009 for message-too-big, the JDK's `WebSocket.sendClose` lists 1009 among codes that **must not be sent via this method**. Do not write `sendClose(1009, ...)` expecting it to work; the example chooses `abort` on overflow. If an application close code is needed, agree on a valid code with the server and consult the JDK documentation.

**Protocol constraints:** Ping/Pong and Close cannot be fragmented across multiple control frames; control frames may appear between data fragments. Do not use frame boundaries as business boundaries or assume each `sendText` call maps to exactly one `onText` on the other end.

## 7. Common Errors and Fixes

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| Connected successfully but receives nothing | Overrode `onOpen` and forgot `request(1)`, or a callback branch failed to request more | Grant initial demand; check all data/Ping/Pong branches |
| Each received sentence is truncated or split | Treated each `onText` call as a complete message | Accumulate in order until `last=true` before processing |
| Memory grows steadily on large server sends | Unbounded buffer accumulation across fragments | Enforce a *per-message* cap, handle overflow and close connection |
| Data corruption after callback returns | Retained original `ByteBuffer`/`CharSequence` past its lifetime | Copy immediately, or manage `CompletionStage` properly |
| Slow processing yet queue keeps swelling | Issued `request` before worker completed | Defer `request` until downstream is truly ready; bound the queue |
| Receiving Ping mid-text loses data | Cleared `textParts` on control frames | Handle Ping/Pong independently; reset text only on `last=true` |
| `IllegalStateException` when sending | Overlapping data sends or switching text/binary mid-message | Chain `CompletableFuture`; finish current message before switching type |
| Waits forever on Close | Out of demand, peer never sends Close, or connection failed | Use timeouts, handle `onClose`/`onError`, and fall back to `abort` |
| Test run sees different fragment counts than expected | Sender, network, or implementation can split/coalesce boundaries | Assert complete message content, never fixed callback counts |

## 8. Hands-on Practice and Verification Criteria

Against a test server you control, construct scenarios for: a text message delivered in one callback; a message split across multiple `last=false` callbacks followed by `last=true`; an empty message with `last=true`; a Ping interleaved between text parts; multi-part binary; an oversized message; peer closing before sending a reply; and an intentionally slow downstream consumer. In every scenario, verify that assembled content is in exact order, no message is emitted before `last=true`, declared buffer bounds are not exceeded, callback data is never accessed after reclamation is allowed, and closing/errors never hang.

A pure unit-test sequence for the text assembler's logic:

~~~text
onText("Java ", false)  -> no message emitted yet
onPing(...)             -> assembler state unchanged
onText("11+", true)     -> emits exactly one message: "Java 11+"
onText("", true)        -> emits an independent empty message
~~~

Distinguish **unit tests** (directly driving accumulation logic in code to verify `last`/reset rules) from **integration tests** (a real WebSocket server controlling frame splitting, Ping/Pong, and closing). When measuring backpressure, log `request` counts, callback counts, buffer/queue sizes, and downstream latency; verify that callbacks do not exceed granted demand, while not assuming total network memory is always 0 when `demand=0`.

## 9. Key Takeaways and Standard References

- **`last`** ends *one message*, not the connection.
- **`request(n)`** permits *n more receive callbacks*, not n messages; Ping/Pong/Close also consume demand.
- **Returned `CompletionStage`** governs when data may be reclaimed; to throttle delivery rate, control when you call `request` next.
- **Protect resources:** assemble in order, enforce per-message and queue limits, copy data before async processing, and use explicit timeouts/Close/Error handling.
- **Compatibility:** `java.net.http.WebSocket` and `Listener` have been standard APIs since Java 11 and remain present in Java 21/25; the example does not rely on superseded legacy WebSocket APIs.

References:
1. [Oracle Java SE 25 – WebSocket](https://docs.oracle.com/en/java/javase/25/docs/api/java.net.http/java/net/http/WebSocket.html): demand, `request(n)`, `sendText`/`sendBinary`, `sendClose`/`abort`.
2. [Oracle Java SE 25 – WebSocket.Listener](https://docs.oracle.com/en/java/javase/25/docs/api/java.net.http/java/net/http/WebSocket.Listener.html): `last`, callback ordering, `CharSequence`/`ByteBuffer` lifecycle, and `CompletionStage`.
3. [RFC 6455 – WebSocket Protocol, Sections 5.4–5.5](https://www.rfc-editor.org/rfc/rfc6455.html): fragmentation, continuation, and interleaved control frames.