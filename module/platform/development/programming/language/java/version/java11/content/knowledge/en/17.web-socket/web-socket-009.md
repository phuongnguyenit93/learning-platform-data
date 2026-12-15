# CompletionStage from WebSocket.Listener and Processing Completion Timing in Java 11+

## 1. Problem: Does Returning from a Callback Mean Data Processing Is Done?

Since **Java 11**, `java.net.http.WebSocket` and `WebSocket.Listener` are the JDK's standard HTTP Client/WebSocket API. When receiving text, binary, ping, or pong, WebSocket invokes a method on the listener, such as:

```java
CompletionStage<?> onText(
        WebSocket webSocket, CharSequence data, boolean last);
```

A common source of confusion is that the method signals **two different things at two different times**:

1. **The `onText(...)` method returns on the Java call stack**: the listener has finished the synchronous portion of the *current callback invocation*. It may have just returned an **incomplete** `CompletionStage`.
2. **The returned `CompletionStage` completes**: this signals that the listener has finished reading/processing the callback's input data per contract, and WebSocket **is allowed to reclaim or reuse** the passed data object (`CharSequence` or `ByteBuffer`). Do not read or touch that object after the stage completes.

**Most importantly:** a still-pending `CompletionStage` **does not automatically block the next listener invocation**. The API defines a separate **`webSocket.request(n)`** mechanism to control how many receive callbacks may be delivered. WebSocket can invoke a new callback once the **previous listener method has returned**, even if the previous callback's `CompletionStage` is **not yet complete**, as long as demand permits. This is the distinction between **callback method return**, **stage completion**, and **permission for the next callback**.

This rule still applies on modern JDKs. Never write code assuming "merely returning an incomplete future makes WebSocket wait until processing finishes before delivering new events".

## 2. Method Signatures and Stage Meanings

| `WebSocket.Listener` Method | Return Type | Meaning |
| --- | --- | --- |
| `onOpen(WebSocket)` | `void` | Connection opened; typically calls `request(1)` to start receiving. |
| `onText(WebSocket, CharSequence, boolean)` | `CompletionStage<?>` | When the stage completes, WebSocket may reclaim that callback's `CharSequence`. |
| `onBinary(WebSocket, ByteBuffer, boolean)` | `CompletionStage<?>` | When the stage completes, WebSocket may reclaim that callback's `ByteBuffer`. |
| `onPing(WebSocket, ByteBuffer)` | `CompletionStage<?>` | When the stage completes, WebSocket may reclaim the ping buffer; WebSocket sends pong automatically by default. |
| `onPong(WebSocket, ByteBuffer)` | `CompletionStage<?>` | When the stage completes, WebSocket may reclaim the pong buffer. |
| `onClose(WebSocket, int, String)` | `CompletionStage<?>` | Stage controls when the **output side** may close in response to Close; see Section 8. |
| `onError(WebSocket, Throwable)` | `void` | Terminal error notification; returns **no** stage. |

Receive methods are `onText`, `onBinary`, `onPing`, `onPong`, and `onClose`. `onOpen` and `onError` are outside the demand-counted receive callback group. For a single WebSocket, Java invokes listener callbacks sequentially and non-reentrantly: the next callback begins **only after the previous callback method returns**. However, this is **not** a promise to wait for the previous stage to complete.

Each `WebSocket` manages its own demand and close state. If one listener instance is shared across **multiple distinct WebSockets**, callbacks from different connections **may happen concurrently**; code must isolate state per connection or synchronize appropriately.

## 3. Three Mechanisms to Distinguish: Callback Return, Stage Completion, and `request(n)`

### 3.1. Returning from the Callback

`onText(...)` can copy data into application state, schedule asynchronous work, and **return immediately**. At that moment the call stack unwinds while data processing may still be running on an executor.

If the code will not retain or re-read the JDK-provided `data` object after returning—for instance, it already copied it into its own `String`—it can return a completed stage or `null`. If processing continues directly against `data` after returning, you must keep the stage incomplete **until all accesses to the JDK-provided data are genuinely finished**.

### 3.2. Completed Stage

For `onText`, `onBinary`, `onPing`, and `onPong`:

- Returning `null` is treated identically to returning a **normally completed stage**: data may be reclaimed immediately.
- Returning `CompletableFuture.completedFuture(null)` likewise signals callback data may be reclaimed immediately.
- Returning an incomplete `CompletableFuture` can retain permission to use the callback data until the stage completes. When finished, call `complete(...)`; on error, call `completeExceptionally(error)` if you genuinely intend to report failure to WebSocket.
- If the listener throws an exception, or the returned stage completes exceptionally, WebSocket generally reports the failure to `onError` unless specified otherwise by the method contract. Thus, distinguish application handling errors from "waiting for completion".

Never return a completed stage while another task still holds and reads the original `CharSequence`/`ByteBuffer`. Conversely, if you already copied the needed data into an application-owned object, you do not need to keep the stage pending **just to protect the original buffer**; you can track business progress with a separate future.

### 3.3. `webSocket.request(n)` Controls Demand

`request(n)` increments the counter of **receive callback invocations** WebSocket is permitted to perform—not byte count and not necessarily complete messages. WebSocket decrements the counter when starting a receive callback. When the counter is 0, WebSocket delivers no further receive callbacks; `onError` may still be called regardless of the counter.

**Example:**

```text
onOpen: request(1)           -> permits 1 receive callback
onText(data, last=false)     -> consumes 1 unit of demand
   calls request(1)          -> permits 1 next callback
   returns pendingStage      -> stage is still incomplete
onText(data, last=true)      -> may be invoked after previous onText RETURNS
                                even though previous pendingStage is incomplete
```

`request(1)` does not mean "receive 1 complete message"; a text/binary message can be split across multiple `onText`/`onBinary` calls with `last` marking the final fragment. `request(0)` or negative values are invalid and throw `IllegalArgumentException`.

**Do not equate `CompletionStage` with the demand counter.** If you explicitly want to receive more data only after finishing the previous chunk, **defer calling `request(1)` until the task completes**, rather than assuming a pending future automatically blocks new callbacks. Account for close/ping callbacks and application behavior so you do not inadvertently stall receiving forever.

## 4. Runnable Java 11+ Example Requiring No Real WebSocket Connection

The example below simulates a `WebSocket` to focus on using **demand** and **`CompletionStage`**. This is a **pure-Java listener test harness**; it performs no handshake and sends no network packets. `FakeSocket` models the demand counter and invokes callbacks after the prior method returns; it **does not fully represent** the JDK's WebSocket implementation.

The program tests:

1. `onOpen` calls `request(1)`.
2. An `onText` callback copies `CharSequence`, calls `request(1)`, and returns an incomplete future.
3. Because new demand exists and the prior `onText` has **returned**, the harness next invokes `onClose` even though the text future is still pending. With a real WebSocket, that ordering is also **permitted** under the contract; there is no guarantee a server will always send Close at that exact moment.
4. Completing the text future and Close cleanup future, observing `isDone()` change.

Save to file **`WebSocketStageDemo.java`**:

```java
import java.net.http.WebSocket;
import java.nio.ByteBuffer;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;

public class WebSocketStageDemo {
    public static void main(String[] args) {
        FakeSocket socket = new FakeSocket();
        DemoListener listener = new DemoListener();

        listener.onOpen(socket);
        System.out.println("demandAfterOpen=" + socket.demand);

        CompletionStage<?> textStage =
                socket.deliverText(listener, "hello", true);
        System.out.println("savedText=" + listener.savedText);
        System.out.println("demandAfterText=" + socket.demand);
        System.out.println("textStageDone=" +
                textStage.toCompletableFuture().isDone());

        CompletionStage<?> closeStage =
                socket.deliverClose(listener, WebSocket.NORMAL_CLOSURE, "bye");
        System.out.println("closeWhileTextPending=" +
                !textStage.toCompletableFuture().isDone());
        System.out.println("closeStageDone=" +
                closeStage.toCompletableFuture().isDone());

        listener.processing.complete(null);
        listener.cleanup.complete(null);

        System.out.println("textStageDoneAfter=" +
                textStage.toCompletableFuture().isDone());
        System.out.println("closeStageDoneAfter=" +
                closeStage.toCompletableFuture().isDone());
    }

    static final class DemoListener implements WebSocket.Listener {
        final CompletableFuture<Void> processing = new CompletableFuture<>();
        final CompletableFuture<Void> cleanup = new CompletableFuture<>();
        String savedText;

        @Override
        public void onOpen(WebSocket socket) {
            socket.request(1);
        }

        @Override
        public CompletionStage<?> onText(
                WebSocket socket, CharSequence data, boolean last) {
            savedText = data.toString(); // Copy out of JDK's CharSequence.
            socket.request(1);
            return processing;           // Incomplete.
        }

        @Override
        public CompletionStage<?> onClose(
                WebSocket socket, int statusCode, String reason) {
            return cleanup;              // Incomplete.
        }
    }

    static final class FakeSocket implements WebSocket {
        long demand;
        boolean inputClosed;

        CompletionStage<?> deliverText(
                WebSocket.Listener listener, String text, boolean last) {
            useOneDemand();
            return listener.onText(this, new StringBuilder(text), last);
        }

        CompletionStage<?> deliverClose(
                WebSocket.Listener listener, int statusCode, String reason) {
            useOneDemand();
            inputClosed = true;
            return listener.onClose(this, statusCode, reason);
        }

        private void useOneDemand() {
            if (demand == 0) {
                throw new IllegalStateException("No receive demand");
            }
            demand--;
        }

        @Override
        public void request(long n) {
            if (n <= 0) {
                throw new IllegalArgumentException("n must be positive");
            }
            demand = Long.MAX_VALUE - demand < n
                    ? Long.MAX_VALUE : demand + n;
        }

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
        public CompletableFuture<WebSocket> sendPing(ByteBuffer data) {
            return CompletableFuture.completedFuture(this);
        }

        @Override
        public CompletableFuture<WebSocket> sendPong(ByteBuffer data) {
            return CompletableFuture.completedFuture(this);
        }

        @Override
        public CompletableFuture<WebSocket> sendClose(
                int statusCode, String reason) {
            return CompletableFuture.completedFuture(this);
        }

        @Override
        public String getSubprotocol() {
            return "";
        }

        @Override
        public boolean isInputClosed() {
            return inputClosed;
        }

        @Override
        public boolean isOutputClosed() {
            return false;
        }

        @Override
        public void abort() {
            inputClosed = true;
        }
    }
}
```

Compile and run with **JDK 17+**; the code is also **Java 11** compatible:

```bash
javac WebSocketStageDemo.java
java WebSocketStageDemo
```

**Exact stdout:**

```text
demandAfterOpen=1
savedText=hello
demandAfterText=1
textStageDone=false
closeWhileTextPending=true
closeStageDone=false
textStageDoneAfter=true
closeStageDoneAfter=true
```

**How to read the output:**

- `demandAfterOpen=1`: `onOpen` granted one receive callback turn.
- `deliverText` decremented one demand and `onText` called `request(1)`, so `demandAfterText=1` even though `textStageDone=false`.
- `deliverClose` can be invoked while the text processing future is still pending; this illustrates that **demand** and **stage completion** are independent mechanisms.
- `listener.processing.complete(null)` completes the text stage. `listener.cleanup.complete(null)` completes the Close stage. On a real socket, the Close stage signals when output may close; in the fake, it is just a future state to observe.
- This is **not** a test of handshake, TLS, TCP, protocol, or the JDK's automatic close feature; its purpose is testing callback/future logic without network dependencies.

## 5. When Real Asynchronous Processing Is Needed in `onText`

A common application pattern is to **copy data** right when the callback runs, then offload business logic to a dedicated executor:

```java
@Override
public CompletionStage<?> onText(
        WebSocket webSocket, CharSequence data, boolean last) {
    String copied = data.toString();
    webSocket.request(1);

    return CompletableFuture.runAsync(() -> {
        process(copied);
    }, workerExecutor);
}
```

This is a **non-standalone illustrative snippet**: `process(String)` is an application method and `workerExecutor` is an application-configured `Executor`. The code returns a future completing after `process` finishes. Because text content was copied before returning, the task no longer needs to read the original `CharSequence`.

Key note: even though a future from `runAsync` is returned, the next callback **can still start before `process(copied)` completes** because `request(1)` was already called and the previous callback returned. If multiple `process` runs update shared state, add ordering or synchronization.

If you **want to request the next callback only after processing completes**, move `request(1)` into the completion step:

```java
@Override
public CompletionStage<?> onText(
        WebSocket socket, CharSequence data, boolean last) {
    String copied = data.toString();

    return CompletableFuture.runAsync(
            () -> process(copied), workerExecutor)
            .whenComplete((unused, error) -> {
                if (error == null) {
                    socket.request(1);
                }
                // On error: stage is exceptional so WebSocket calls onError.
            });
}
```

This snippet is not standalone; in an application with continuous traffic, consider backlog, ping/pong, connection closure, and failure exit paths. It applies **proactive backpressure via when `request(1)` is called**, not because a pending `CompletionStage` intrinsically forbids new callbacks. If the caller never sends further demand, incoming data/close callbacks can be delayed according to the counter.

For fragmented receives, you may still want to call `request(1)` right away to fetch the entire message before processing it, and then apply backpressure at message boundaries per your design.

## 6. When a Message Has Multiple Fragments: `last`, Data Retention, and Stage

`onText(..., last=false)` signals that only **part** of the message was received; `last=true` finishes the current text message. The same holds for `onBinary(..., last)`.

**Logically self-contained example (must be placed in a listener class with fields)** accumulating text:

```java
private final StringBuilder fragments = new StringBuilder();

@Override
public CompletionStage<?> onText(
        WebSocket socket, CharSequence data, boolean last) {
    fragments.append(data);  // Copy characters right inside callback.
    socket.request(1);

    if (!last) {
        return null; // No reference retained to original data.
    }

    String fullMessage = fragments.toString();
    fragments.setLength(0);
    handleCompleteMessage(fullMessage); // Application method.
    return null; // Done using original data portion.
}
```

`fragments.append(data)` copies characters into an application-owned builder. Thus, returning `null` for a copied fragment is safe with respect to **`data`'s lifetime**. This snippet processes the whole message synchronously; if processing is heavy, consider an executor and clear backlog policies.

Never store a `List<CharSequence>` holding **direct references** to JDK-provided `data` objects while returning `null` for each fragment: the API permits WebSocket to reclaim data immediately, so retained contents may no longer be safe. To keep fragments long-term, create new `String`s via `data.toString()` or copy into a builder; if you genuinely retain JDK-supplied data directly, the returned stages must remain pending until no further access occurs.

**Do not confuse callback count with message count:** a single text message may span multiple `onText` calls, with ping/pong possibly interleaved. Use `last` to identify message boundaries; never assume every `onText` is a complete message.

## 7. `onBinary` and `ByteBuffer`: Stage Signals Data Ownership

For binary/ping/pong, the delivered object is a `ByteBuffer`. Valid bytes span `position()` to `limit()`; do not use `capacity()` as the actual received byte count.

Safe copy pattern:

```java
@Override
public CompletionStage<?> onBinary(
        WebSocket socket, ByteBuffer data, boolean last) {
    ByteBuffer safeCopy = ByteBuffer.allocate(data.remaining());
    safeCopy.put(data.slice());
    safeCopy.flip();
    socket.request(1);
    return CompletableFuture.runAsync(() -> {
        consume(safeCopy); // Application method: processes remaining() region.
    }, workerExecutor);
}
```

This is an **illustrative snippet** inside a class with `workerExecutor` and `consume(ByteBuffer)`, not a standalone Java program. `data.slice()` alone **shares backing memory** with the original `data`; here, `put(data.slice())` copies bytes into a new independent buffer. `flip()` prepares it for reading. Handing off the copy avoids holding onto WebSocket-provided buffers; however, because the callback already called `request(1)`, processing can run concurrently with the next callback.

If you skip copying and need to read the JDK-supplied buffer on another task, keep the stage **pending until the task finishes using that buffer**. Never read `data` after the stage completes. When handling sensitive data or large buffers, enforce size limits and avoid retaining unnecessary references.

## 8. `onClose` Returns a Stage, Yet Its Semantics Differ from `onText`

`onClose(WebSocket socket, int statusCode, String reason)` is called when a **Close message has been received** and the WebSocket's input side is closed; it is the **final receive callback** from that WebSocket. If output is still open, the stage returned by `onClose` indicates when **output may be closed in reply to Close**.

Key details:

- If `onClose` returns `null`, output can close immediately per default behavior.
- If an incomplete stage is returned, WebSocket may wait for the stage to complete **before closing output to reciprocate Close**, unless the application explicitly calls `sendClose(...)` or `abort()` sooner.
- Per the API, output closes at the earliest of: stage completion, `sendClose(...)` being called, or `abort()` being called.
- An `onClose` stage that **never completes** can stall reciprocal output closure if no other close action occurs. Do not return an eternally pending future to "block closing" without a timeout/cleanup policy.
- If the application must flush metadata, finish a final task, or release resources before reciprocating Close, return a stage tied to **bounded work** with error handling. Do not equate this stage with the future returned by `webSocket.sendClose(...)`: one is a listener signal, while the other tracks sending a Close frame.

Illustrative example:

```java
@Override
public CompletionStage<?> onClose(
        WebSocket socket, int statusCode, String reason) {
    return CompletableFuture.runAsync(
            () -> cleanupForClose(statusCode, reason),
            cleanupExecutor);
}
```

Requires `cleanupForClose` and `cleanupExecutor` in the listener class; this code is not standalone. Prevent cleanup from hanging infinitely and handle exceptional completion per the `onError` contract. If cleanup does not require keeping the output side open, you can complete immediately and manage cleanup separately, provided application logic does not depend on delaying connection closure.

`onError(WebSocket, Throwable)` returns `void`, with no stage. By contract, it is the final call for that WebSocket and both input and output are already closed. Never throw an exception from `onError`; behavior if thrown is undefined. Record errors and clean up resources on a separate safe path.

## 9. Preserving Business Processing Order When Stages Overlap

Java guarantees callbacks for the **same WebSocket** are invoked sequentially with respect to **method entry/exit**. However, if `onText` merely schedules async tasks and returns, tasks for different messages **can run in parallel or finish out of order**, depending on the executor.

If messages must be processed strictly in order, chain a `CompletableFuture` sequence:

```java
private CompletableFuture<Void> tail =
        CompletableFuture.completedFuture(null);

@Override
public CompletionStage<?> onText(
        WebSocket socket, CharSequence data, boolean last) {
    fragments.append(data);
    socket.request(1);

    if (!last) {
        return null; // Fragment already copied; original data no longer used.
    }

    String message = fragments.toString();
    fragments.setLength(0);

    tail = tail.thenRunAsync(() -> handleInOrder(message), appExecutor);
    return tail;
}
```

This is an **illustrative snippet inside a listener class** with `StringBuilder fragments`, `Executor appExecutor`, and user-defined `handleInOrder(String)`. Thanks to the `tail` chain, each message's handler starts only after the previous one completes normally. If a prior task fails, the chain completes exceptionally and subsequent tasks do not run; define an explicit error policy instead of silently dropping messages.

However, **demand here is still requested immediately**, so the listener can keep receiving new callbacks before business logic finishes. To prevent unbounded queues, combine with backlog caps/counters or call `request(1)` only when the system actually has capacity to accept more. Returned stage completion timing **does not replace** flow-control policies.

Especially when multiple WebSockets share a listener, `tail` and `fragments` state must be isolated per connection. Otherwise, data across connections will mix or race.

## 10. Differences Between Send Futures and Receive Stages

WebSocket also has send methods:

```java
CompletableFuture<WebSocket> sent =
        socket.sendText("hello", true);
```

This is an **illustrative snippet** with a real `socket`. `sendText`'s future completes when the **send** operation finishes per contract, not when the server has **processed the business logic** or when the client listener receives a reply.

Comparison:

| Future / Stage | Where Is It Created? | Main Completion Condition |
| --- | --- | --- |
| `HttpClient.newWebSocketBuilder().buildAsync(uri, listener)` | Connection initiation | WebSocket handshake/connection established or failed |
| `socket.sendText(data, last)` | Sending outbound message | Send operation performed by WebSocket succeeded or failed |
| `listener.onText(...): CompletionStage<?>` | Text receive callback | WebSocket may reclaim that callback's input data |
| `listener.onClose(...): CompletionStage<?>` | Close receive callback | WebSocket may close output side to reciprocate Close |
| Application-created business Future | Application data processing | Decided by application when processing finishes/fails |

Do not use `sendText(...).join()` to infer that the remote server committed data. If the application protocol needs **acknowledgment**, define dedicated ACK messages or confirmation mechanisms at the business layer.

## 11. Common Mistakes

| Misconception / Mistake | Consequence | Correct Practice |
| --- | --- | --- |
| Thinking a pending future from `onText` always blocks the next callback | Next callback can arrive before old work finishes if demand > 0 | Manage `request(n)` and backlog independently of stage |
| Returning `null` while an async worker still reads raw `data`/`ByteBuffer` | JDK has permission to reclaim data before worker reads it | Copy data or complete stage only after finishing with it |
| Calling `request(1)` and assuming one complete message arrives | One message may span multiple callbacks | Use `last` to assemble text/binary fragments |
| Forgetting `request(...)` in a custom listener | Once demand runs out, no further receive callbacks arrive | Explicitly grant demand per processing capacity |
| Treating `request(1)` as requesting one byte | Demand counts **callback invocations**, not bytes | Separate callback count from byte count |
| Using `data.slice()` and thinking the buffer is independent | `slice()` shares memory with the original buffer | Copy bytes into a new buffer if keeping long-term |
| Sharing one `StringBuilder` across multiple WebSockets | Callbacks from different connections can overlap | Per-socket state or synchronization |
| Waiting for text stage completion to ensure business ordering | Stage does not automatically serialize arbitrary app tasks | Use a queue/chain or request next only after processing |
| Returning a never-completing `onClose` stage | Reciprocal output closure can hang | Complete cleanup or close explicitly via `sendClose`/`abort` |
| Throwing an exception from `onError` | Subsequent behavior is undefined | Record error, release resources, never throw |
| Thinking `sendText` future means remote server processed message | Only client-side send completion | Design an application ACK protocol if needed |

## 12. Self-Check Questions

**Q1:** `onText(...)` returns an incomplete `CompletableFuture`, yet `webSocket.request(1)` was called. Can WebSocket invoke `onText` again?

**Answer:** Yes, **after the prior `onText` method body has returned** and if demand remains. A pending `CompletionStage` does not block new callbacks.

**Q2:** Which event permits the JDK to reclaim the `ByteBuffer` passed to `onBinary`?

**Answer:** Normal completion of the stage returned by `onBinary`, or the listener returning `null` (equivalent to a completed stage). Do not access the JDK-supplied buffer afterward.

**Q3:** Does `request(1)` mean receiving one complete WebSocket message?

**Answer:** No. It grants permission for **one receive callback**. Text/binary can span multiple fragments; use `last`.

**Q4:** If text was already copied via `String copied = data.toString()`, do you need to keep the stage pending just to protect the original `data`?

**Answer:** No. If the application no longer accesses the original `data`, you can complete the stage / return `null` immediately. Business futures can be tracked separately; even if you return a business future, you still must manage demand separately.

**Q5:** `onClose` returns an incomplete future for cleanup. Is WebSocket output guaranteed to close immediately?

**Answer:** No. If output is not yet closed, it can wait for the stage to complete; `sendClose` or `abort` can close output sooner.

**Q6:** Can `onError` return a `CompletionStage`?

**Answer:** No. `onError` has return type `void` and is a terminal error callback.

**Remember:** For Java 11+ `WebSocket.Listener`, **callback return**, **`CompletionStage` completion**, and **`request(n)` demand** are three distinct mechanisms. The stage from `onText`/`onBinary`/`onPing`/`onPong` primarily signals **when callback data may be reclaimed**; demand controls **how many callbacks may be received**; `onClose`'s stage controls when **the output side may close**. For correct async processing, copy data when needed, manage buffer lifetimes, flow control, and business ordering explicitly.

**Official Documentation:** [Java SE 11 — WebSocket.Listener](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/WebSocket.Listener.html); [Java SE 11 — WebSocket](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/WebSocket.html); [Java SE 25 — WebSocket.Listener](https://docs.oracle.com/en/java/javase/25/docs/api/java.net.http/java/net/http/WebSocket.Listener.html); [Java SE 11 — CompletionStage](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/concurrent/CompletionStage.html).
