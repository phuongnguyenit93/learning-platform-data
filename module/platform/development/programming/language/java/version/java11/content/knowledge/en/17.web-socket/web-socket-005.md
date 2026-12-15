# WebSocket: Fragmentation, the `last` Flag, and Content Assembly in Java 11+

> **Scope:** Standard Java 11 WebSocket client `java.net.http.WebSocket`. A text or binary message may be sent or received in multiple parts; the `last` flag indicates whether the current part ends the **message**. This lesson focuses on `WebSocket.Listener.onText`, `onBinary`, `WebSocket.sendText`, `sendBinary`, message assembly, size control, and data lifetimes. These APIs are supported on modern JDKs; do not use obsolete WebSocket libraries.

## 1. Learning Objectives

After this lesson, you will:

1. Distinguish a **WebSocket message**, a **data chunk** delivered to a Java API callback, and a **frame** in the WebSocket protocol.
2. Understand that `last=false` means **the message has not ended yet** and `last=true` means **the final part of the message has arrived**.
3. Assemble text using `StringBuilder` inside `onText(WebSocket, CharSequence, boolean)` without emitting business events prematurely.
4. Assemble binary using `ByteArrayOutputStream` or a stream/file; read only from `ByteBuffer.position()` to `limit()`.
5. Master the lifecycle contract of `CharSequence`/`ByteBuffer`, `CompletionStage<?>`, and `request(n)` rules so you do not retain references to data about to be reclaimed by the client.
6. Send parts using `sendText(data, last)`/`sendBinary(data, last)`, chaining sends via `CompletableFuture` to avoid overlapping sends.
7. Handle ping/pong interleaved between fragments, empty messages, consecutive messages, and `onClose`/`onError` while partial data remains.
8. Enforce size, time, and connection limits to prevent heap growth from an oversized message.
9. Run two standalone Java 11+ programs requiring no external network: one testing listener assembly and one testing sending workflow. The programs use **simulated WebSockets** to test Java logic; they **do not fully simulate wire-level handshakes and framing**.

## 2. Distinguishing Messages, Fragments, and Callbacks

A **WebSocket message** is the unit of content an application wants to send or receive, typed as **text** or **binary**. In the WebSocket protocol (RFC 6455), a message can be transmitted in a single data frame or multiple consecutive frames. When using the Java API, the application primarily works with invocations of:

~~~java
CompletionStage<?> onText(
        WebSocket webSocket, CharSequence data, boolean last);

CompletionStage<?> onBinary(
        WebSocket webSocket, ByteBuffer data, boolean last);
~~~

These are **summarized callback signatures** of `WebSocket.Listener`, not a standalone Java file.

**`last` reflects message completion in the API**, not a guarantee that each `onText`/`onBinary` call matches exactly one frame on the wire. The Java HTTP Client can split incoming data into multiple listener calls; never rely on callback count, chunk size, or TCP packet boundaries to determine business boundaries.

Example where the application receives a text message `"Hello"`:

~~~text
Case A — single callback:
onText("Hello", true)
                  |
                  +--> complete message: Hello

Case B — multiple callbacks:
onText("Hel", false)  -- message not emitted yet
onText("lo",  true)   -- complete message: Hello

Case C — even more callbacks:
onText("H",   false)  -- not finished yet
onText("ell", false)  -- not finished yet
onText("o",   true)   -- complete message: Hello
~~~

All three listener delivery patterns above represent **one complete text message** with the same content. Never treat each callback as a separate message.

### Table of `last` Meanings

| Callback / Send Call | `last=false` | `last=true` |
| --- | --- | --- |
| `Listener.onText(ws, data, last)` | Another text part of the current message; keep accumulating | Final text part of the message; assemble and publish once |
| `Listener.onBinary(ws, data, last)` | More bytes of the current binary message; keep accumulating | Final binary part; complete the message |
| `WebSocket.sendText(data, last)` | Start/continue sending an incomplete text message | Send final part, completing the text message |
| `WebSocket.sendBinary(data, last)` | Start/continue sending an incomplete binary message | Send final part, completing the binary message |

Do not misinterpret `last=false` as a "corrupted frame" or "empty message". It simply signals **the message is not yet finished**. `last=true` can still arrive with empty `data` (an empty message or empty final chunk), depending on the situation.

## 3. State Machine of a Message

For text messages, visualize it as:

~~~text
      no text message currently being received
                    |
                    v
        +---------------------+
        | Empty StringBuilder |
        +---------------------+
                    |
             onText(chunk, ?)
                    |
              append(chunk)
                    |
               last == ?
              /         \
            false        true
             |            |
             v            v
     wait for next     build complete String
             |            |
             |         process/emit message
             |            |
             |         reset StringBuilder
             |            |
             +-----<------+
~~~

Core rules:

1. Each time a text part is received, **copy** its content into the current accumulator.
2. If `last=false`, do **not** parse/dispatch it as a complete message.
3. If `last=true`, produce the final result, pass it to business processing **once**, then **reset state** for the next message.
4. If an error or connection closure happens before `last=true`, **do not treat the partial data as a complete message**.
5. Before appending, check size and resource limits.
6. Ensure one state instance belongs to **one WebSocket**, or clearly partition by socket if a listener is shared.

For binary, replace `StringBuilder` with a byte accumulator or output stream/file. The `last` flag carries the same meaning of ending a **binary message**.

### Multiple Consecutive Messages

~~~text
onText("A", true)       -> message #1: "A"
onText("B", false)      -> message #2 not finished yet
onText("C", true)       -> message #2: "BC"
onText("", true)        -> message #3: "" (empty message)
~~~

Do not leave characters from the previous message in the buffer when starting a new message. Forgetting to reset can merge `"A"` and `"BC"` into the wrong content `"ABC"` or produce duplicate messages.

## 4. Listener.onText: Appending Properly Without Keeping the Original CharSequence

Callback from Java 11:

~~~java
@Override
public CompletionStage<?> onText(
        WebSocket webSocket, CharSequence data, boolean last) {
    text.append(data);

    if (last) {
        String wholeMessage = text.toString();
        text.setLength(0);
        handleWholeText(wholeMessage);
    }

    webSocket.request(1);
    return null;
}
~~~

**This is an illustrative snippet**; it requires `StringBuilder text`, method `handleWholeText`, imports, and a class implementing `WebSocket.Listener`.

Important details:

- `data` is a **`CharSequence`**; never assume it is always a `String`. `StringBuilder.append(CharSequence)` accepts any `CharSequence` implementation.
- The Javadoc for `onText` guarantees the delivered data is a **valid UTF-16 sequence**. Do not perform `new String(data.getBytes(...))` because `CharSequence` has no general `getBytes` method and there is no need to re-decode bytes already converted to text by HTTP Client.
- `StringBuilder.append(data)` **copies the contents** into the accumulator. This honors the `CharSequence` lifecycle warning: once the `CompletionStage` returned by the callback completes, WebSocket is allowed to **reclaim/reuse** the data object. Never store the raw `data` reference in a list and read it later.
- `text.toString()` creates an independent `String` for the processing layer. When `last=true`, reset the builder **before or after dispatch** per your contract; ensure a subsequent handler never accidentally appends to the old builder.
- If the handler runs asynchronously, give it an **independent copy** `String`, not a `StringBuilder` that could be mutated while the task is running.
- Because `StringBuilder` is not thread-safe, state must belong to a listener/socket subject to sequential callback guarantees. **Do not share a single `StringBuilder` across multiple WebSockets** without locking or partitioning.
- `webSocket.request(1)` at the end of the callback permits the next receive callback. If forgotten, the listener can stop receiving when demand reaches 0.
- `return null` is valid per the listener Javadoc: WebSocket treats it as a normally completed `CompletionStage`. Do this only when you are **done using the callback data** before returning; background processing of the whole message requires separate ownership/queue/buffer design.

### Measure Text Length in the Right Units

`StringBuilder.length()` measures **UTF-16 code units**, not UTF-8 byte count and not necessarily Unicode code points. With emoji, the code unit count can exceed the code point count. If a contract allows at most 1 MiB of **UTF-8 bytes**, counting `StringBuilder.length()` is not an exact guarantee; choose an encoded byte-limiting strategy or enforce protection at an appropriate byte-receiving layer.

## 5. Listener.onBinary: ByteBuffer.position to limit, Never the Whole Array

When receiving binary:

~~~java
@Override
public CompletionStage<?> onBinary(
        WebSocket webSocket, ByteBuffer data, boolean last) {

    byte[] piece = new byte[data.remaining()];
    data.get(piece);            // Read only [position, limit).
    pendingBinary.write(piece, 0, piece.length);

    if (last) {
        byte[] complete = pendingBinary.toByteArray();
        pendingBinary.reset();
        handleWholeBinary(complete);
    }

    webSocket.request(1);
    return null;
}
~~~

This is an **illustrative snippet**, requiring `ByteArrayOutputStream pendingBinary`, `handleWholeBinary`, and imports. Suitable for small payloads with enforced limits.

With `ByteBuffer`:

- Valid data spans **from `position()` (inclusive) to `limit()` (exclusive)**.
- `remaining() == limit() - position()` is the byte count of the **current chunk**.
- Do not use `data.capacity()` or `data.array().length` as the content size. The buffer may be **direct/read-only/sliced** or backed by an array larger than the payload; `array()` can throw `UnsupportedOperationException`.
- `data.get(piece)` reads the exact remaining bytes and **advances `position`**. If you need to preserve the buffer's position during the callback, read from `data.asReadOnlyBuffer()`/`duplicate()`, though the duplicate still shares backing memory and must not be retained past the callback's lifecycle.
- Java WebSocket may **reclaim the `ByteBuffer`** once `onBinary`'s `CompletionStage` completes; **copy what you need to keep** before completing the stage.
- `ByteArrayOutputStream` accumulates bytes on the heap; `toByteArray()` creates a **copy**. For large binary payloads, use streams/files/chunk processors with size limits instead of unbounded accumulation.

### Example of a Buffer with Offset

~~~java
ByteBuffer part = ByteBuffer.wrap(
        new byte[] {99, 1, 2, 99});
part.position(1);
part.limit(3);
~~~

Here `part.remaining() == 2` and the data to append consists of **byte 1 and byte 2**. The two `99` bytes at the start and end do **not** belong to the delivered fragment. The runnable example in Section 8 explicitly tests this case.

## 6. onOpen, request(n), and CompletionStage: Two Independent Mechanisms

`WebSocket.Listener` receives data using a **demand** mechanism. When a new socket is constructed, the initial demand counter is 0; Java HTTP Client invokes receive callbacks only when demand exists.

~~~java
@Override
public void onOpen(WebSocket webSocket) {
    webSocket.request(1);
}
~~~

This method can be placed inside `WebSocket.Listener`. If not overridden, the default `onOpen` implementation also calls `request(1)`. If **overridden**, you must ensure appropriate requests are made.

### request(1) Requests One *Callback*, Not One Message

`webSocket.request(1)` increases the allowance by **one receive callback invocation**, without guaranteeing delivery of **one complete message**. Counted callbacks include `onText`, `onBinary`, `onPing`, `onPong`, and `onClose`.

Example:

~~~text
onOpen -> request(1)             demand +1

onText("Hel", false)             uses 1 callback
    -> request(1)               demand +1

onPing(...)                      uses 1 callback
    -> request(1)               demand +1

onText("lo", true)               uses 1 callback
    -> request(1)               demand +1
~~~

If you override `onPing` and **forget to call `request(1)`**, subsequent receives may stop being delivered once demand hits 0. Ping and pong are **control messages**, not text/binary fragments; do not append ping/pong contents into message accumulators.

### CompletionStage Manages Data Lifetime, Not Demand

`onText`/`onBinary` may return a `CompletionStage<?>`. When the stage completes, WebSocket is allowed to reclaim the `CharSequence` or `ByteBuffer` passed into the callback. Returning `null` is treated as a **normally completed** stage.

A very common misconception: per the Java 11 Javadoc, stage completion is **not a demand counter**. An incomplete stage does not prevent WebSocket from invoking other receive callbacks **if you have already called `request(n)` further**. To limit inflight processing, coordinate both demand and message/buffer ownership properly.

| Mechanism | What Does It Control? | What Does It Not Guarantee? |
| --- | --- | --- |
| `request(n)` | How many more callbacks the listener may receive | Does not correspond to `n` complete messages |
| `CompletionStage<?>` returned by `onText`/`onBinary` | When the client may reclaim parameter data | Does not automatically decrement or increment demand for future callbacks |
| `last` | When the current message is complete | Does not replace demand or signal connection closure |
| `sendText`/`sendBinary` Future | Outcome of the **send operation** | Does not indicate the receiver finished business processing |

### Example: Processing Messages in the Background

If you want to push whole messages onto a queue for processing on another thread:

1. Create an **independent copy** (`String`/`byte[]`) inside the callback.
2. Enqueue **only the copy**.
3. Enforce queue bounds, message size caps, and concurrency limits.
4. Call `request(1)` according to a backpressure policy; do not request infinitely and let the queue grow forever.
5. If you need processing to finish before receiving more, invoke `request(1)` upon completion of the processing task; merely holding `CompletionStage` open alone is not a substitute for demand control.

Never keep the original `CharSequence`/`ByteBuffer` past the lifetime of a completed stage.

## 7. Ping, Pong, and Close Interleaved Between Fragments

The WebSocket protocol permits **control frames** such as ping/pong to appear between frames of a fragmented data message. The Java listener provides separate callbacks for them:

~~~java
@Override
public CompletionStage<?> onPing(
        WebSocket webSocket, ByteBuffer message) {
    // Do not append ping into pendingText / pendingBinary.
    webSocket.request(1);
    return null;
}

@Override
public CompletionStage<?> onPong(
        WebSocket webSocket, ByteBuffer message) {
    // Update metrics/heartbeat if needed.
    webSocket.request(1);
    return null;
}
~~~

This is **illustrative code**. The default implementations of `onPing`/`onPong` already call `request(1)`; if you override them to record metrics, remember to maintain demand. Java HTTP Client automatically sends a pong in reply to ping per its API contract; you usually do not need to call `sendPong` manually whenever `onPing` arrives.

Example:

~~~text
onText("Hel", false)
onPing(<control>)
onText("lo", true)  --> TEXT message "Hello"
~~~

Proper assembly keeps `"Hel"` in `pendingText` when the ping callback occurs, then appends `"lo"` when text callbacks resume. **Do not reset `pendingText` just because a ping arrived.**

### Close and Incomplete Data

`onClose(WebSocket, statusCode, reason)` reports that the **receive** side has closed; per the contract, this is the final callback for that socket. If the application still holds a text/binary fragment with `last=false` prior to close, **do not dispatch the partial fragment as a successful message**.

You can record an "incomplete message" metric/error and free the accumulator. To respond to close cleanly, follow the `sendClose`/`onClose` contract; when you must cut a connection quickly due to invalid data or exceeded limits, `abort()` is a stronger option but closes abruptly and may cause the peer to see a connection error.

`onError(WebSocket, Throwable)` can occur on I/O errors or callback failures. Clean up incomplete state, report the error to the management layer, and never "close" a partial message by faking `last=true`.

## 8. Standalone Java 11+ Program: Testing Text and Binary Assembly

This example tests the **fragment receiving algorithm** by invoking listener callbacks directly with a `FakeSocket`. It requires no server, Internet, DNS, or handshake, and its stdout is verified. It **does not prove** that a real WebSocket server produces the exact same callback count as the fixture: the Java API does not promise a 1:1 mapping between wire frames and callbacks.

Create the file **`FragmentAssemblyDemo.java`**:

~~~java
import java.net.http.WebSocket;
import java.nio.ByteBuffer;
import java.util.ArrayList;
import java.util.Base64;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;
import java.io.ByteArrayOutputStream;

public class FragmentAssemblyDemo {

    // Fake only records request(n) and returns completed Futures.
    // Does not perform network I/O or simulate the full WebSocket protocol.
    static final class FakeSocket implements WebSocket {
        long demand;

        @Override
        public void request(long n) {
            if (n <= 0) {
                throw new IllegalArgumentException("n");
            }
            demand += n;
        }

        @Override public String getSubprotocol() { return ""; }
        @Override public boolean isInputClosed() { return false; }
        @Override public boolean isOutputClosed() { return false; }
        @Override public void abort() {}

        @Override
        public CompletableFuture<WebSocket> sendText(
                CharSequence data, boolean last) {
            return CompletableFuture.completedFuture(this);
        }

        @Override
        public CompletableFuture<WebSocket> sendBinary(
                ByteBuffer data, boolean last) {
            return CompletableFuture.completedFuture(this);
        }

        @Override
        public CompletableFuture<WebSocket> sendPing(ByteBuffer message) {
            return CompletableFuture.completedFuture(this);
        }

        @Override
        public CompletableFuture<WebSocket> sendPong(ByteBuffer message) {
            return CompletableFuture.completedFuture(this);
        }

        @Override
        public CompletableFuture<WebSocket> sendClose(
                int statusCode, String reason) {
            return CompletableFuture.completedFuture(this);
        }
    }

    static final class Assembler implements WebSocket.Listener {
        static final int MAX_TEXT_UNITS = 256;
        static final int MAX_BINARY_BYTES = 256;

        final StringBuilder pendingText = new StringBuilder();
        final ByteArrayOutputStream pendingBinary =
                new ByteArrayOutputStream();
        final List<String> completed = new ArrayList<>();

        @Override
        public void onOpen(WebSocket ws) {
            ws.request(1);
        }

        @Override
        public CompletionStage<?> onText(
                WebSocket ws, CharSequence chars, boolean last) {

            // Avoid pendingText.length() + chars.length():
            // addition can overflow in large systems.
            if (chars.length() > MAX_TEXT_UNITS
                    - pendingText.length()) {
                throw new IllegalArgumentException(
                        "text too large");
            }

            // Copy CharSequence into accumulator.
            pendingText.append(chars);

            if (last) {
                completed.add("TEXT:" + pendingText);
                pendingText.setLength(0);
            }

            ws.request(1);
            return null;
        }

        @Override
        public CompletionStage<?> onBinary(
                WebSocket ws, ByteBuffer buffer, boolean last) {

            int count = buffer.remaining();

            if (count > MAX_BINARY_BYTES
                    - pendingBinary.size()) {
                throw new IllegalArgumentException(
                        "binary too large");
            }

            // Keep only bytes between position and limit.
            byte[] part = new byte[count];
            buffer.get(part);
            pendingBinary.write(part, 0, part.length);

            if (last) {
                completed.add("BINARY:"
                        + Base64.getEncoder().encodeToString(
                                pendingBinary.toByteArray()));
                pendingBinary.reset();
            }

            ws.request(1);
            return null;
        }

        @Override
        public CompletionStage<?> onPing(
                WebSocket ws, ByteBuffer data) {
            // Ping does not alter text/binary message content.
            ws.request(1);
            return null;
        }

        @Override
        public CompletionStage<?> onClose(
                WebSocket ws, int status, String reason) {
            completed.add("CLOSE:incomplete="
                    + (pendingText.length() > 0
                            || pendingBinary.size() > 0));

            // Do not publish unfinished fragments as successful messages.
            pendingText.setLength(0);
            pendingBinary.reset();
            return null;
        }
    }

    public static void main(String[] args) {
        FakeSocket ws = new FakeSocket();
        Assembler listener = new Assembler();

        listener.onOpen(ws);
        listener.onText(ws, "Hel", false);
        System.out.println("completed.afterFirst="
                + listener.completed.size());

        // Control message interleaved between two text fragments.
        listener.onPing(ws, ByteBuffer.wrap(new byte[] {4}));

        listener.onText(ws, "lo", true);
        listener.onText(ws, "OK", true);

        // Binary fragment: take bytes 1 and 2,
        // skip the two 9 bytes outside position..limit.
        ByteBuffer first = ByteBuffer.wrap(
                new byte[] {9, 1, 2, 9});
        first.position(1);
        first.limit(3);

        listener.onBinary(ws, first, false);
        listener.onBinary(
                ws, ByteBuffer.wrap(new byte[] {3}), true);

        // Simulate connection closing mid-text-message.
        listener.onText(ws, "partial", false);
        listener.onClose(ws, 1000, "done");

        for (String event : listener.completed) {
            System.out.println(event);
        }

        System.out.println("requested.invocations=" + ws.demand);
    }
}
~~~

Compile and run with JDK 11 or later:

~~~bash
javac FragmentAssemblyDemo.java
java FragmentAssemblyDemo
~~~

**Stdout verified by Java execution:**

~~~text
completed.afterFirst=0
TEXT:Hello
TEXT:OK
BINARY:AQID
CLOSE:incomplete=true
requested.invocations=8
~~~

### Result Explanation

1. After `onText("Hel", false)`, `completed` is still empty, so `completed.afterFirst=0`.
2. `onPing(...)` does **not** reset `pendingText`. When `onText("lo", true)` runs, the listener finishes `Hello` and records `TEXT:Hello`.
3. `onText("OK", true)` is a separate message; because the builder was reset, the output is `TEXT:OK`, not `TEXT:HelloOK`.
4. The first binary fragment contains bytes **1, 2** (excluding 9). The final fragment contains byte **3**. The three bytes `[1, 2, 3]` are Base64-encoded as **`AQID`**. Base64 is used only to **display binary content** readably for verification, not as a required WebSocket step.
5. `onText("partial", false)` is not terminated by `last=true` before `onClose`. The program records `CLOSE:incomplete=true`, then clears the accumulator. It does not publish `partial` as a successful message.
6. `requested.invocations=8` is the **total number of times the fixture called `request(1)`**, including one `onOpen` plus the text, binary, and ping callbacks. **It is not the number of processed messages**, and the fake does not implement a real WebSocket's decrement/demand mechanics.
7. The example caps text at **256 UTF-16 units** and binary at **256 bytes**. These thresholds are for testing only, **not Java defaults**. In real products, choose caps from business requirements and resource budgets.
8. `FakeSocket` and `Assembler` test only **assembly rules**. Closing mid-message uses simulated data to test cleanup; real networked WebSocket tests require a protocol-compliant server.

**Bottom line:** do not dispatch a message before `last=true`, copy content out of buffers before completing the stage, and do not treat ping as a data fragment.

## 9. Standalone Java 11+ Program: Testing Fragment Sending

The sending side has two key APIs:

~~~java
CompletableFuture<WebSocket> sendText(
        CharSequence data, boolean last);

CompletableFuture<WebSocket> sendBinary(
        ByteBuffer data, boolean last);
~~~

These are **summarized signatures**. The `last` flag means "this is the final part of the message". Send calls return `CompletableFuture<WebSocket>` so callers know when the **send operation** finishes; it does not prove the server finished processing the business payload.

### Standard Sending Sequence

~~~java
socket.sendText("Hel", false)
        .thenCompose(ws -> ws.sendText("lo", true));
~~~

This is an **illustrative snippet**, where `socket` is already connected. The two parts form **one** text message `Hello`. `thenCompose` ensures sending the next part starts only after the previous Future completes normally.

For binary:

~~~java
socket.sendBinary(ByteBuffer.wrap(new byte[] {1, 2}), false)
        .thenCompose(ws -> ws.sendBinary(
                ByteBuffer.wrap(new byte[] {3}), true));
~~~

If two operations are called concurrently while an earlier text/binary send is pending, or a different data type is sent before the current message finishes, the API may complete the Future exceptionally with `IllegalStateException`. Do not overlap sends and assume the JDK will queue them in business order for you.

### Demo Testing Send Sequencing with RecordingSocket

Create **`FragmentSendingDemo.java`**. `RecordingSocket` implements the interface to **record** send calls without establishing a network connection. It illustrates the `last` flag, `thenCompose` usage, and rejecting interleaved text/binary while a message is unfinished:

~~~java
import java.net.http.WebSocket;
import java.nio.ByteBuffer;
import java.util.ArrayList;
import java.util.Base64;
import java.util.List;
import java.util.concurrent.CompletableFuture;

public class FragmentSendingDemo {

    static final class RecordingSocket implements WebSocket {
        final List<String> calls = new ArrayList<>();
        boolean textOpen;
        boolean binaryOpen;

        @Override
        public CompletableFuture<WebSocket> sendText(
                CharSequence text, boolean last) {

            if (binaryOpen) {
                return CompletableFuture.failedFuture(
                        new IllegalStateException(
                                "unfinished binary"));
            }

            calls.add("sendText=" + text + ":last=" + last);
            textOpen = !last;

            return CompletableFuture.completedFuture(this);
        }

        @Override
        public CompletableFuture<WebSocket> sendBinary(
                ByteBuffer input, boolean last) {

            if (textOpen) {
                return CompletableFuture.failedFuture(
                        new IllegalStateException(
                                "unfinished text"));
            }

            byte[] bytes = new byte[input.remaining()];
            input.get(bytes);

            calls.add("sendBinary="
                    + Base64.getEncoder().encodeToString(bytes)
                    + ":last=" + last);
            binaryOpen = !last;

            return CompletableFuture.completedFuture(this);
        }

        @Override
        public CompletableFuture<WebSocket> sendPing(
                ByteBuffer payload) {
            return CompletableFuture.completedFuture(this);
        }

        @Override
        public CompletableFuture<WebSocket> sendPong(
                ByteBuffer payload) {
            return CompletableFuture.completedFuture(this);
        }

        @Override
        public CompletableFuture<WebSocket> sendClose(
                int code, String reason) {
            return CompletableFuture.completedFuture(this);
        }

        @Override
        public void request(long n) {
            if (n <= 0) {
                throw new IllegalArgumentException();
            }
        }

        @Override public String getSubprotocol() { return ""; }
        @Override public boolean isInputClosed() { return false; }
        @Override public boolean isOutputClosed() { return false; }
        @Override public void abort() {}

    }

    public static void main(String[] args) {
        RecordingSocket ws = new RecordingSocket();

        ws.sendText("Hel", false)
                .thenCompose(it -> it.sendText("lo", true))
                .join();

        ws.sendBinary(
                ByteBuffer.wrap(new byte[] {1, 2}), false)
                .thenCompose(it -> it.sendBinary(
                        ByteBuffer.wrap(new byte[] {3}), true))
                .join();

        ws.calls.forEach(System.out::println);
    }
}
~~~

Run:

~~~bash
javac FragmentSendingDemo.java
java FragmentSendingDemo
~~~

**Verified stdout:**

~~~text
sendText=Hel:last=false
sendText=lo:last=true
sendBinary=AQI=:last=false
sendBinary=Aw==:last=true
~~~

**Fixture limitation:** This is a mock returning already-completed Futures; it sends no WebSocket frames on the wire and does not reflect real server timing or I/O errors. It tests **send call structure and the `last` flag**. In a real implementation, use `HttpClient.newWebSocketBuilder().buildAsync(...)` to connect to a WebSocket server, then run the same `thenCompose` chain on the connected socket.

## 10. Creating a Real WebSocket Client in Java 11

The previous sections intentionally used fakes to test fragment logic without infrastructure dependencies. Against a real WebSocket endpoint you control, the standard connection pattern is:

~~~java
HttpClient client = HttpClient.newHttpClient();

WebSocket.Listener listener = new MyFragmentListener();

CompletableFuture<WebSocket> connecting =
        client.newWebSocketBuilder()
                .buildAsync(
                        URI.create("wss://ws.example.com/events"),
                        listener);

CompletableFuture<WebSocket> sent =
        connecting.thenCompose(ws ->
                ws.sendText("Hel", false)
                        .thenCompose(connected ->
                                connected.sendText("lo", true)));
~~~

**This is an illustrative snippet**, not a standalone program: `MyFragmentListener` is a listener the application must implement and `wss://ws.example.com/events` is an example address with no uptime guarantee. You must import `HttpClient`, `WebSocket`, `URI`, `CompletableFuture` and establish an error-handling policy.

- `buildAsync` returns `CompletableFuture<WebSocket>`; upon normal completion, the WebSocket has been created/established and `onOpen` is called per the API contract.
- `thenCompose` chains sends in strict order.
- If the handshake fails, the connection Future completes exceptionally. Do not catch the error and proceed to send on a non-existent socket.
- Choose `wss:` (WebSocket over TLS) for real systems with sensitive data; `ws:` is appropriate when intentionally using non-TLS networks such as loopback fixtures. Never disable TLS verification.
- `WebSocket.Listener` receives separate **callbacks** and must call `request(n)` to receive data.
- Listeners are managed by the application, so design **one listener with isolated state per connection** to prevent mixing fragments across sockets.

### Closing the Connection at the Right Time

After sending messages finishes, you can use:

~~~java
CompletableFuture<WebSocket> closed =
        sent.thenCompose(ws ->
                ws.sendClose(WebSocket.NORMAL_CLOSURE, ""));
~~~

This is an illustrative snippet. `sendClose` initiates closing the **send side**. It does not mean the receive side closes immediately; typically you must handle `onClose`/`onError` and apply a close timeout. `abort()` closes abruptly and suits cleanup when continuing safely is impossible, though it may drop data still in transit.

## 11. CharSequence and ByteBuffer Lifetimes on Both Sides

A subtle bug is **retaining or mutating a buffer while HTTP Client is still using it**.

### 11.1. Receiving Side

For `onText`/`onBinary`, the Javadoc defines the `CompletionStage<?>` returned by the callback as the signal allowing WebSocket to reclaim the data object. After the stage completes:

- **Do not access the original `CharSequence`** supplied by the callback.
- **Do not access the original `ByteBuffer`** supplied by the callback.
- If processing in the background, create a **copied `String`/`byte[]` before finishing the stage**, and use only the copy on the other worker.

**Wrong** example:

~~~java
List<ByteBuffer> parts = new ArrayList<>();

@Override
public CompletionStage<?> onBinary(
        WebSocket ws, ByteBuffer data, boolean last) {
    parts.add(data);             // Retains client-owned buffer.
    ws.request(1);
    return null;                 // Permits reclaiming data immediately!
}
~~~

This wrong snippet illustrates an ownership bug: bytes may be read corrupted or invalidly if the buffer is reused.

**Fix:** use `byte[] copy = new byte[data.remaining()]`; `data.get(copy)`; keep the bounded copy, never `data`.

### 11.2. Text Sending Side

The `sendText(CharSequence, boolean)` Javadoc requires **not modifying the `CharSequence`** until the send Future completes.

~~~java
StringBuilder mutable = new StringBuilder("Hel");
CompletableFuture<WebSocket> sent =
        socket.sendText(mutable, false);

// Do not call mutable.append(...) right here while sent is pending.
// Safer to pass an immutable String:
CompletableFuture<WebSocket> safe =
        sent.thenCompose(ws -> ws.sendText("lo", true));
~~~

**Illustrative snippet** inside a method with a connected socket. If content is computed with a `StringBuilder`, converting to an immutable `String` before sending helps avoid mutating pending content.

### 11.3. Binary Sending Side

For `sendBinary(ByteBuffer, boolean)`, content is taken from `position` to `limit`. Per the Javadoc, after the send Future **completes normally**, the buffer has **no remaining bytes**; until the operation finishes, the caller **must not access the buffer**.

~~~java
ByteBuffer payload = ByteBuffer.wrap(new byte[] {1, 2, 3});

CompletableFuture<WebSocket> sent =
        socket.sendBinary(payload, true);

// Inspect or reset the buffer only AFTER sent completes.
// Do not modify or read payload while send is pending.
~~~

**Illustrative snippet**; do not reuse the same buffer for concurrent sends. To send multiple fragments, create a separate buffer per fragment or properly prepare the buffer again after the prior Future finishes.

### Differences Between `last` and Future Completion

- `last=true`: **this sent/received chunk concludes the message**.
- `sendText`/`sendBinary` Future completes: **this send operation has completed**.
- Receive callback `CompletionStage<?>` completes: **the listener has permitted reclaiming that callback's buffer**.
- `request(n)`: **grants `n` more receive callbacks**.

These are **four distinct concepts**. Never use one concept to infer that the server parsed the message, wrote to a database, or confirmed business processing.

## 12. Size Limits: Never Let Fragments Accumulate Unboundedly

A WebSocket message can be very large and arrive over many `last=false` callbacks. If you keep appending until `last=true` without a cap, a sender can grow the heap continuously or hold the connection open indefinitely.

### 12.1. Text Quota

With a `StringBuilder` accumulator:

~~~java
static final int MAX_TEXT_UNITS = 64 * 1024;

if (data.length() > MAX_TEXT_UNITS
        - text.length()) {
    throw new IllegalArgumentException(
            "Text message exceeds limit");
}
text.append(data);
~~~

**Illustrative snippet**: the cap is **64 Ki UTF-16 units**, not a UTF-8 byte cap; `text` is a `StringBuilder`. Comparing against the **remaining allowance** avoids computing `text.length() + data.length()`, which can overflow.

If the contract specifies a cap in **encoded UTF-8 bytes**, add a check at the decoding/byte layer or calculate the encoded size properly; do not confuse code units with bytes. For huge text needing streaming parsing, design an incremental parser with depth and structure limits.

### 12.2. Binary Quota

~~~java
int bytes = data.remaining();

if (bytes > MAX_BINARY_BYTES - pendingBinary.size()) {
    throw new IllegalArgumentException(
            "Binary message exceeds limit");
}
~~~

**Illustrative snippet** inside `onBinary`. `MAX_BINARY_BYTES` is an application-chosen trusted limit. If large files must be saved, process chunk by chunk or write to a **capped** file, publishing the complete file only after `last=true`; delete temporary files if the connection closes or errors.

### 12.3. What to Do When Exceeding Limits?

Size violations are usually **application protocol or policy errors**; do not try to keep the prefix of the message and treat it as valid. Depending on policy:

1. Report an appropriate business error and mark the message rejected.
2. Clean up the accumulator/temporary files.
3. Do not grant infinite additional demand for an over-limit message.
4. Consider closing the connection with an appropriate code if possible, or call `abort()` if continuing safely is impossible.
5. Record metrics and a redacted reason, avoiding logging full payloads or tokens.
6. Set a timeout/deadline waiting for `last=true`; a byte cap alone does not stop a peer from sending one tiny fragment and then staying silent forever.

**Do not rely on `OutOfMemoryError` as a size limiter**; reject before allocating.

## 13. When Should You Stream Instead of Assembling on the Heap?

Assembling with `StringBuilder`/`ByteArrayOutputStream` suits small messages. For large or unknown-length messages:

| Need | Recommended Strategy |
| --- | --- |
| Small text, parsed once complete | `StringBuilder` + cap + `last=true` |
| Small binary, needs checksum or full-array processing | `ByteArrayOutputStream` + cap |
| Large binary written to file | Write each chunk to a capped `OutputStream`/temp file; publish after `last=true` |
| Large text parsed progressively | Bounded incremental parser; mind encoding and syntax boundaries |
| Need only a prefix | Define explicit prefix rules; **do not** treat a prefix as a complete message |
| Many concurrent connections | Per-connection state, per-message cap, and global concurrency cap |
| Message wait might hang | Deadline/idle timeout and cleanup on close/error |

### Temporary Files Must Depend on Final Outcome

If receiving multi-part binary data and writing to a file:

~~~java
// Design pattern, not a standalone program.
@Override
public CompletionStage<?> onBinary(
        WebSocket ws, ByteBuffer data, boolean last) {

    writeChunkWithLimit(data);  // Write only [position, limit).
    if (last) {
        finishAndPublishFile(); // Only after the final byte.
    }

    ws.request(1);
    return null;
}
~~~

You must implement `writeChunkWithLimit`, `finishAndPublishFile`, manage the `OutputStream`, permissions, and cleanup in `onError/onClose`. Never publish a file if 99% arrived before an error occurred. File operations can block; if offloaded to an executor, make safe byte copies and maintain backpressure.

## 14. Callback Ordering, Multiple Connections, and Concurrency

The Java 11 Javadoc states that calls from a single WebSocket to its listener are invoked in a **strictly sequential** manner, and the next callback starts **only after the previous callback returns**. Therefore, a listener generally does not have to handle reentrancy across receive callbacks **for the same socket**.

However:

- One listener may be shared by **multiple WebSockets**; callbacks from different sockets can run concurrently with no global ordering. Sharing a single `StringBuilder` can interleave data across sockets.
- If a callback hands data off to another thread for parsing or file I/O, that background work may still be running when the next callback arrives. Design explicit queue/ownership/concurrency boundaries.
- `CompletionStage<?>` does not block later callbacks once additional `request(n)` calls have been made, per the API notes.
- `WebSocket.sendText`/`sendBinary` return Futures and can fail if another send is pending; do not have multiple threads call send independently without an ordering coordinator.
- Do not equate TCP packet boundaries, frame boundaries, and callback boundaries.
- For application protocols with message IDs or request-response correlation, track state by an appropriate key/connection, never by inferring IDs from callback counts.

Simplest rule: **create one listener instance per connection**, each with isolated state reporting completions to a service via queues or callbacks; the service limits total connections and in-flight messages.

## 15. Common Error Scenarios

| Code or Assumption | Problem | How to Fix |
| --- | --- | --- |
| Every `onText` is one message | `false` fragments emitted prematurely | Dispatch only when `last=true` |
| `last=false` means empty/broken message | Misunderstanding the contract | Hold state and wait for the final part |
| `last=true` means connection ended | Confusing message boundary with connection | More messages can arrive afterward |
| Forgetting to reset `StringBuilder` on `last=true` | Two messages concatenated together | Build the complete String, then reset |
| `onPing` resets the accumulator | Corrupts an ongoing text/binary message | Ping/pong are not payload data |
| Calling `request(1)` once thinking it asks for one message | Covers only one callback | Request again on every callback as needed |
| Passing callback's `CharSequence` directly to worker | Client may reclaim it after stage | Copy to `String` first |
| Saving raw `ByteBuffer` in a list | Buffer/data may be reused by client | Copy bytes in `[position, limit)` |
| Using `data.array()` instead of `remaining`/`get` | Fails on sliced/direct/read-only buffers | Read the exact data slice |
| Relying only on `capacity()` | Reads extra bytes outside fragment | Use `remaining()` |
| Not capping total size across fragments | Heap grows until message finishes | Cap before append/write |
| Confusing UTF-16 code units with UTF-8 bytes | Cap enforces wrong unit | Count in the required unit |
| Sending `sendText(false)` then immediately `sendBinary` | Text message still unfinished | Finish text before switching type |
| Sending parts concurrently | Future may fail or reorder logic | Chain with `thenCompose` |
| Mutating `StringBuilder` used by `sendText` | Outbound payload can corrupt | Pass immutable `String` or wait for Future |
| Accessing `ByteBuffer` while `sendBinary` is pending | Violates lifecycle contract | Wait for Future completion |
| Waiting on each chunk with `join` on event-loop | Unnecessarily blocks threads | Compose asynchronously |
| Treating `onClose` like `last=true` | Publishes incomplete message | Discard pending data and clean up |
| Sharing one listener's mutable state across sockets unsynchronized | Data corruption across connections | Per-socket state or synchronized map |
| Ignoring failed Futures and `onError` | Unaware of aborted messages | Observe errors and clean up resources |
| Assuming mock tests verified network framing | Misses real server/protocol risks | Add integration tests with a real WebSocket endpoint |

## 16. Required Test Matrix

A practical test suite should cover:

| Test Case | Data / Callback Sequence | Outcome |
| --- | --- | --- |
| Single-part text | `onText("OK", true)` | One message `OK` |
| Multi-part text | `onText("Hel", false)`, `onText("lo", true)` | One message `Hello` |
| Three-part text | false/false/true | Dispatched only on the last call |
| Consecutive messages | `("A",true)`, `("B",true)` | Two separate messages |
| Empty message | `("",true)` | One empty text message, not dropped |
| Two-part binary | bytes `[1,2]` false, `[3]` true | Complete bytes `[1,2,3]` |
| Offset `ByteBuffer` | Buffer with `position`/`limit` smaller than `capacity` | No out-of-bounds bytes read |
| Direct `ByteBuffer` | `ByteBuffer.allocateDirect(...)` | No reliance on `array()` |
| Interleaved Ping | text false, ping, text true | Text still assembled accurately |
| Interleaved Pong | binary false, pong, binary true | Binary still assembled accurately |
| Close mid-message | text false then `onClose` | Partial data not dispatched |
| Network error mid-message | binary false then `onError` | State cleaned up, error surfaced |
| Over text limit | Fragments pushing total code units > cap | Rejected before append |
| Over binary limit | Fragments pushing total bytes > cap | Rejected before allocation/accumulation |
| Multi-part text send | `sendText(false)` then `sendText(true)` | One complete message |
| Multi-part binary send | `sendBinary(false)` then `sendBinary(true)` | One complete message |
| Mixed-type send error | Unfinished text then `sendBinary` | Fails per contract, does not force send |
| Send Future failure | One send operation fails | Subsequent steps do not assume success |
| Multiple sockets sharing listener | Interleaved fragments across sockets | No cross-talk (isolated state) |

**Unit tests** can invoke the listener directly with a fake like the demo. **Integration tests** should use a real test WebSocket server, send valid frames/fragments and control frames, and verify final messages; do not hard-assert that every frame always yields its own callback. Against untrusted servers, bound time, size, and connection counts so tests never hang indefinitely.

### Console-Independent Assertion Example

Using the `listener` and `ws` variables from the demo:

~~~java
if (!listener.completed.contains("TEXT:Hello")) {
    throw new AssertionError("Text was not assembled");
}
if (!listener.completed.contains("BINARY:AQID")) {
    throw new AssertionError("Binary was not assembled");
}
~~~

**Illustrative snippet**, run after the two complete messages have been emitted. In a JUnit test suite, you can use `assertEquals`/`assertArrayEquals`; JUnit is a separate dependency not bundled in Java SE 11.

## 17. Java 11 Contracts Remain Valid on Modern JDKs

The following core APIs exist in Java 11 and remain maintained:

- `java.net.http.WebSocket`, `WebSocket.Listener`, and `WebSocket.Builder`.
- `HttpClient.newWebSocketBuilder().buildAsync(URI, Listener)`.
- `WebSocket.sendText(CharSequence, boolean)` and `sendBinary(ByteBuffer, boolean)`.
- `WebSocket.Listener.onText(..., boolean last)` and `onBinary(..., boolean last)`.
- `WebSocket.request(long n)`, `sendClose(...)`, `abort()`, `onClose`, and `onError`.
- `java.util.concurrent.CompletableFuture`/`CompletionStage`.
- `StringBuilder`, `ByteBuffer`, `ByteArrayOutputStream`, and `Base64`.

There is no need to use `javax.websocket` or legacy WebSocket libraries when demonstrating Java 11 APIs. `javax.websocket`/Jakarta WebSocket is a separate API ecosystem suited to specific server/framework stacks, yet **distinct** from `java.net.http.WebSocket`; do not mix their type names and contracts in the same Java SE snippet.

### Remember Implementation Boundaries

- No guarantee that every callback maps to **one frame** or has a fixed fragment size.
- Do not assume all servers support the same extensions/compression/subprotocols; read the negotiated subprotocol via `getSubprotocol()`.
- Do not infer business ACK timing from send Future completion.
- Do not assume default size/queue limits are safe for your application: enforce your own caps.
- Do not rely on internal JDK implementation details of WebSocket to drive business logic.

## 18. Self-Check Questions

**Q1.** The listener receives `onText("Hel", false)` then `onText("lo", true)`. How many complete messages are there?

**One.** `last=false` is only the first part; `last=true` marks completion of the message `Hello`.

**Q2.** Are `onText("A", true)` followed by `onText("B", true)` a single message `AB`?

**No.** Those are **two messages**. You must reset state after the first message's `last=true`.

**Q3.** `ByteBuffer.capacity() == 100`, while `position=10` and `limit=13`; how many bytes long is the fragment?

**Three bytes** (`remaining()==3`). Do not read 100 bytes from the backing array.

**Q4.** Can you keep `onBinary`'s `ByteBuffer` in a list and read it after the callback returns `null`?

**You should not.** Returning `null` indicates the data may be reclaimed immediately. If you need to keep it, copy the bytes before returning.

**Q5.** Does `webSocket.request(1)` request one message or one callback?

**One callback.** If a message is split into multiple parts, you must request more; ping/pong also consume demand.

**Q6.** Is a Ping arriving mid-text-message considered a text fragment?

**No.** Ping is a control message. Do not append ping payloads to `pendingText` and do not clear text fragments waiting for the final part.

**Q7.** Why should you chain the Future after sending `sendText("Hel", false)` before sending `sendText("lo", true)`?

**Because** it prevents overlapping send operations and guarantees ordering. `last=true` finishes the **same text message**.

**Q8.** If a binary message is 100 MiB and the application enforces no limit, is `ByteArrayOutputStream` safe simply because each fragment is only 8 KiB?

**No.** Total accumulated data can still grow huge. Enforce caps, streaming/files, and concurrency limits.

**Q9.** `onClose` occurs while `pendingText` still holds `"partial"` from `last=false`. May `"partial"` be dispatched as a complete message?

**No.** There was no `last=true`; treat it as an incomplete message and clear state.

**Q10.** Does `last=true` mean the server has saved the data to a database?

**No.** It only marks the end of the **WebSocket message** in the API. Business confirmation requires an application-level protocol (e.g., confirmation messages with IDs/ACKs).

## 19. Code Review Checklist

- [ ] Listener separates text and binary, never mixing fragments belonging to different message types.
- [ ] Dispatches messages only when the callback has `last=true`.
- [ ] Accumulator is reset after every complete message.
- [ ] Ping/pong do not corrupt accumulators, and callbacks maintain sensible demand.
- [ ] `request(n)` is treated as callback count, not message count.
- [ ] Callback `CharSequence`/`ByteBuffer` are copied if needed past the stage lifetime.
- [ ] Binary reads only bytes from `position()` to `limit()`.
- [ ] Text/binary limits use **clearly defined units** and check before appending.
- [ ] Cleanup runs in `onClose`/`onError` without publishing partial fragments.
- [ ] Text/binary sends are chained by Future, avoiding pending sends and switching types mid-message.
- [ ] Outbound `CharSequence` is not mutated and outbound `ByteBuffer` is not accessed before the Future completes.
- [ ] Timeouts, memory limits, concurrency bounds, and connection-close policies are enforced.
- [ ] Tests cover `last=false/true`, multiple messages, buffer offsets, interleaved ping, empty messages, limits, and errors.
- [ ] Code targeting Java 11 does not accidentally use APIs introduced only after Java 11.

## 20. Official Documentation

- [`WebSocket` — Java SE 11](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/WebSocket.html): `sendText`, `sendBinary`, `request`, `sendClose`, Future semantics, and `last`.
- [`WebSocket.Listener` — Java SE 11](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/WebSocket.Listener.html): `onText`/`onBinary`, `CompletionStage` contract, buffer lifetimes, callback ordering, and message assembly examples.
- [`WebSocket.Builder` — Java SE 11](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/WebSocket.Builder.html): creating WebSockets with `buildAsync`, headers/subprotocols, and connect timeout.
- [`HttpClient` — Java SE 11](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.html): `newWebSocketBuilder()`, HTTP Client configuration.
- [`ByteBuffer` — Java SE 11](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/ByteBuffer.html): `position`, `limit`, `remaining`, `get`, and buffer properties.
- [`CompletionStage` — Java SE 11](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/concurrent/CompletionStage.html): chaining and completing asynchronous operations.
- [`WebSocket.Listener` — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.net.http/java/net/http/WebSocket.Listener.html): cross-checking core methods still supported on modern JDKs.
- [RFC 6455 — The WebSocket Protocol](https://www.rfc-editor.org/rfc/rfc6455): concepts of messages, frames, fragmentation, FIN, and control frames.

**Remember:** `last=false` means **more parts of the message follow**, `last=true` means **the final part has been received/sent**. Publish a message only after assembling all parts; copy data before the stage allows reclamation; maintain demand via `request(n)`; enforce size limits and clean up state on close/error. This Java 11 contract remains valid across modern JDKs.
