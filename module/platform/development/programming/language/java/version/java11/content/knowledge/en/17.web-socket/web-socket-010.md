# Lifecycle of `ByteBuffer` and `CharSequence` in `WebSocket.Listener` Callbacks (Java 11+)

## 1. Why Must You Understand Data Lifetimes in WebSocket Callbacks?

`java.net.http.WebSocket` is the **standard WebSocket client API since Java 11**. When the peer sends text, binary, or control messages, Java invokes methods on `WebSocket.Listener` to deliver data into the application.

The two most important callbacks:

```java
CompletionStage<?> onText(WebSocket webSocket,
                          CharSequence data,
                          boolean last);

CompletionStage<?> onBinary(WebSocket webSocket,
                            ByteBuffer data,
                            boolean last);
```

A common pitfall: the `data` parameter is **provided by the WebSocket implementation**. You must not keep that `CharSequence` or `ByteBuffer` indefinitely, hand it to a task running later, and assume its contents remain unchanged. Under the API contract, WebSocket may **reclaim/reuse** the delivered object **once the `CompletionStage` returned by the callback completes**. Returning `null` is treated as equivalent to a normally completed stage, so data may be reclaimed **immediately**.

The Javadoc states explicitly: **you must not access `data` after the stage returned by the callback completes**.

This lesson explains how to work safely with input objects using two strategies:

1. **Copy data inside the callback** into an application-owned `String` or `byte[]`, then return a completed stage. The copies can then be processed asynchronously.
2. **Borrow the original data until processing finishes**, returning an active `CompletionStage` and completing it **only after `data` is no longer accessed**. This requires more careful lifecycle, thread, and flow-control management.

These rules still apply in current JDKs; this is not behavior of an obsolete API.

## 2. `WebSocket.Listener` Callbacks

| Callback | Data / Event | Lifetime to Watch |
| --- | --- | --- |
| `onOpen(WebSocket)` | WebSocket connection established | Should call `webSocket.request(1)` to grant initial receive demand |
| `onText(WebSocket, CharSequence, boolean)` | Part or all of a **text message** | `CharSequence` may be held/accessed only until the returned stage completes |
| `onBinary(WebSocket, ByteBuffer, boolean)` | Part or all of a **binary message** | `ByteBuffer` may be held/accessed only until the returned stage completes |
| `onPing(WebSocket, ByteBuffer)` | Ping control message; up to 125 bytes | Same `ByteBuffer` reclamation contract after stage |
| `onPong(WebSocket, ByteBuffer)` | Pong control message; up to 125 bytes | Same `ByteBuffer` reclamation contract after stage |
| `onClose(WebSocket, int, String)` | WebSocket input closed | Returned stage controls when output may close, **not a `ByteBuffer` retention contract** |
| `onError(WebSocket, Throwable)` | Connection or callback handling error | Returns `void`; final callback for the socket |

**Note:** `onOpen` and `onError` do not consume a receive unit from the `request(n)` counter. Receive calls like `onText`, `onBinary`, `onPing`, `onPong`, and `onClose` belong to WebSocket's receive methods. When a WebSocket is newly created, its initial receive counter is **0**.

Default implementations of `onText`, `onBinary`, `onPing`, and `onPong` essentially call `webSocket.request(1)` and return `null`. If you override a callback, you must proactively design your `request(n)` policy.

## 3. Most Important Contract: `CompletionStage<?>` Is the Data Ownership Signal

### 3.1. What Does Stage Completion Mean?

For `onText` and `onBinary`:

- The callback receives a `data` reference from WebSocket.
- The callback returns **`CompletionStage<?>`**, used to signal **when WebSocket may reclaim** `data`.
- Before the stage completes, the callback/application may use the data per the API contract and proper thread-safety rules.
- **After the stage completes, never access `data` again**; the memory or object provided earlier may be reused.
- Returning **`null`** means data may be reclaimed immediately, just like returning a normally completed stage.

Diagram:

```text
WebSocket receives a chunk of data
           |
           v
onText(ws, CharSequence, last)
        or
onBinary(ws, ByteBuffer, last)
           |
           | application reads/copies data
           v
callback returns CompletionStage
           |
           | while pending: WebSocket has not been signaled
           | permission to reclaim that callback's data
           v
stage completes / callback returns null
           |
           v
WebSocket may reclaim data
           |
           v
DO NOT access borrowed CharSequence / ByteBuffer again
```

The keyword is **"may reclaim"**, not "guaranteed to overwrite memory immediately". A program that appears to read data properly after stage completion relies on **unverified undefined behavior** and can break randomly under load or implementation changes.

### 3.2. `null`, `completedFuture`, and Async Stages

| Callback Return Value | When WebSocket May Reclaim Data |
| --- | --- |
| `null` | Immediately when the callback returns |
| `CompletableFuture.completedFuture(null)` | Stage already completed; may reclaim immediately |
| A pending `CompletableFuture<Void>` | When that future completes |
| Stage of an async processing task | When the task's stage completes; **do not access `data` afterward** |

Avoid stretching a stage indefinitely just to hold onto the original reference. That complicates resource management and risks error/cancellation issues. To keep data long-term for storage, parsing, or passing across threads, **copying into an application-managed value** is the standard choice.

### 3.3. Stage and `request(n)` Are Not the Same Mechanism

This is a very easy point to confuse:

- **Returned `CompletionStage`:** signals when the data received by a **specific callback** may be reclaimed by WebSocket; also, a failed stage can trigger `onError`.
- **`webSocket.request(n)`:** increases the **number of data-receiving callbacks** WebSocket is allowed to invoke (demand counter).

An **incomplete stage does not automatically prevent** subsequent callbacks if the application already granted demand. The Javadoc specifies that the stage and the receive counter are **independent**: the listener can receive more callbacks while a previous callback's stage is still pending.

**Thought experiment:** the application calls `request(10)` and the first `onBinary` returns a pending stage. Because demand remains, subsequent callbacks can still fire; the pending stage is not a global lock blocking the WebSocket.

To throttle incoming data to processing capacity, **control when you call `request(1)`**, while managing the returned stage around data lifetimes. Never substitute one mechanism for the other.

## 4. `CharSequence` in `onText`: Do Not Assume It Is Always `String`

`onText(WebSocket, CharSequence, boolean)` receives an object implementing `CharSequence`. The compile-time type is only an interface; there is no guarantee it is always an immutable `String`.

`CharSequence` implementations may include `String`, `StringBuilder`, `StringBuffer`, `CharBuffer`, or another implementation. Retaining a direct `CharSequence` reference or calling `subSequence(...)` can leave you pointing at memory that elsewhere is permitted to mutate or reuse.

### 4.1. Safe Snapshot

```java
@Override
public CompletionStage<?> onText(
        WebSocket webSocket, CharSequence data, boolean last) {
    String snapshot = data.toString(); // Capture content as a stable String.
    processTextPiece(snapshot, last);
    webSocket.request(1);
    return CompletableFuture.completedFuture(null);
}
```

**The snippet above illustrates only the callback**; it requires a listener class, imports for `WebSocket`, `CompletionStage`, `CompletableFuture`, and a `processTextPiece` method. A complete standalone compilable example appears in Section 9.

`data.toString()` creates/obtains a `String` containing the content at the time of the call. `String` is immutable: later, even after the borrowed `CharSequence` ends its lifecycle, **the snapshot still retains its own usable content**. If `data` was already a `String`, `toString()` may return itself, which remains safe since `String` cannot be mutated via the API.

### 4.2. Do Not Store the Original `CharSequence` to Assemble Later

Unsafe if the stage already completed:

```java
// WRONG: holding references to WebSocket-supplied objects.
// List<CharSequence> parts = new ArrayList<>();
// public CompletionStage<?> onText(WebSocket ws, CharSequence data, boolean last) {
//     parts.add(data);
//     ws.request(1);
//     return null; // data may be reclaimed immediately.
// }
```

Replace with a copy:

```java
// When handling message fragmentation:
String piece = data.toString();
parts.add(piece); // List<String>, each part immutable.
```

If you want to keep the `CharSequence` directly until processing finishes, keep the stage incomplete **until after the final access**, with proper synchronization and demand management. Keeping a list of `String`s is simpler and easier to test.

### 4.3. `last` Marks Message End, Not Connection End

A text message can arrive across multiple `onText` calls:

```text
onText("Xin ", false)
onText("chào", true)
=> 1 complete message: "Xin chào"
```

**`last == false`:** more parts of the **same message** follow. **`last == true`:** the current callback completes that message. It does not mean the WebSocket will close or no further messages will arrive.

Java 11's Javadoc guarantees `CharSequence` in `onText` is a **valid UTF-16 sequence**. Nevertheless, converting `String` to bytes or measuring wire size still requires choosing an encoding; `String.length()` counts UTF-16 code units, **not UTF-8 bytes**.

If text messages are assembled into a large string, enforce character/byte limits per the application contract. Never let an untrusted client send millions of fragments causing `StringBuilder` to grow without bound.

## 5. `ByteBuffer` in `onBinary`: Read Only `position..limit`

`onBinary(WebSocket, ByteBuffer, boolean)` delivers bytes within the region:

```text
data.position() <= index < data.limit()
```

Never assume data starts at index `0` or has byte count equal to `capacity()`.

| Property | Meaning |
| --- | --- |
| `capacity()` | Total capacity of the backing memory region |
| `position()` | Index of the next valid byte to read |
| `limit()` | Upper bound of the data region passed to the callback |
| `remaining()` | Number of unread bytes: `limit() - position()` |
| `hasArray()` | Indicates whether the buffer exposes a backing `byte[]` |

**Right:** `data.remaining()` is the byte count of the current binary chunk when starting to read `position..limit`.

**Wrong:** `data.capacity()` or `data.array().length` as the callback's actual byte count. The buffer may have prefixes/suffixes, be a **direct buffer**, or disallow backing-array access.

### 5.1. How to Copy Bytes Safely

```java
ByteBuffer view = data.asReadOnlyBuffer();
byte[] snapshot = new byte[view.remaining()];
view.get(snapshot);
```

Explanation:

1. `asReadOnlyBuffer()` creates a **view** with its own `position`/`limit` state for reading, avoiding modifying the original `data`'s position when calling `view.get(...)`.
2. `view.remaining()` computes the exact byte count from position to callback limit.
3. `new byte[view.remaining()]` allocates an **application-owned** array.
4. `view.get(snapshot)` **copies each byte** into the new array. Once copied, `snapshot` can be kept past the callback lifetime.
5. **`view` itself is not an independent data copy!** It still shares backing memory with the original buffer; only the newly allocated `byte[] snapshot` is independent.

Alternative:

```java
ByteBuffer view = data.duplicate();
byte[] snapshot = new byte[view.remaining()];
view.get(snapshot);
```

`duplicate()` creates a view with independent `position`/`limit` while **sharing underlying content**. It is safe for retention only if you **copy** before the callback stage completes.

### 5.2. Why Are `slice` and `asReadOnlyBuffer` Insufficient?

The following **do not own a copy of the data bytes**:

```java
ByteBuffer duplicate = data.duplicate();
ByteBuffer slice = data.slice();
ByteBuffer readOnly = data.asReadOnlyBuffer();
```

All of them can share backing storage with `data`. Once WebSocket is permitted to reclaim `data`, those views can also observe mutated data. **Read-only** only forbids writing **through that view**; it does not make shared memory immutable.

If you need to retain an independent `ByteBuffer` instead of a `byte[]`:

```java
ByteBuffer view = data.asReadOnlyBuffer();
ByteBuffer owned = ByteBuffer.allocate(view.remaining());
owned.put(view);
owned.flip();
// 'owned' holds its own separate copy of the bytes.
```

Here `owned`'s memory is newly allocated, so it can be passed through an async queue after the callback returns a completed stage. `owned` is still a mutable application-managed buffer; protect it against unintended concurrent modification.

### 5.3. Direct Buffers and Backing Arrays

Callback `ByteBuffer`s **are not guaranteed to be heap buffers**. Therefore:

```java
// Unsafe for arbitrary ByteBuffers:
// byte[] raw = data.array();
```

For direct buffers, `hasArray() == false`; calling `array()` throws `UnsupportedOperationException`. Even for heap buffers, `array()` may contain bytes outside `position..limit`, and `arrayOffset()` may be non-zero.

Using `duplicate()`/`asReadOnlyBuffer()` + `get(byte[])` works regardless of buffer kind and cleanly stays within the valid byte region.

## 6. Retaining Data for Asynchronous Processing

### 6.1. Recommended Approach: Copy Before Returning the Stage

When passing data to a worker/queue, snapshot inside the callback first:

```java
@Override
public CompletionStage<?> onBinary(
        WebSocket webSocket, ByteBuffer data, boolean last) {
    ByteBuffer view = data.asReadOnlyBuffer();
    byte[] snapshot = new byte[view.remaining()];
    view.get(snapshot); // Copy before WebSocket is allowed to reclaim.

    enqueue(snapshot, last); // Pass only the application-owned copy.
    webSocket.request(1);
    return CompletableFuture.completedFuture(null);
}
```

This is **illustrative code** requiring a valid `enqueue` method. Queue policy and `enqueue` error handling must be designed carefully. With a bounded queue, never call `request(1)` unconditionally when the queue is full: defer demand or handle overload per application contract.

After the callback returns, the worker **never reads `data` or `view`**, only `snapshot`.

### 6.2. When You Must Keep Original Data Until the Task Finishes

An alternative design returns a stage that completes only once processing on the original input finishes:

```java
@Override
public CompletionStage<?> onBinary(
        WebSocket socket, ByteBuffer data, boolean last) {
    CompletableFuture<Void> processing =
            CompletableFuture.runAsync(
                    () -> consumeBorrowedBuffer(data, last),
                    processingExecutor);

    return processing.whenComplete((ignored, error) -> {
        if (error == null) {
            socket.request(1);
        }
    });
}
```

This is **non-standalone illustrative code**: you must declare `processingExecutor`, `consumeBorrowedBuffer`, and error/close handling when the task fails. Ensure:

- `consumeBorrowedBuffer` **retains no references and never accesses `data`** after the task finishes.
- No other callback or thread touches the same data outside the scope guaranteed by the API.
- If processing fails, the stage completes **exceptionally**, and WebSocket can invoke `onError` per contract.
- `socket.request(1)` controls receiving more data; **do not assume** a pending stage automatically blocks the next callback if demand remained earlier.
- Never use an unbounded executor or indefinitely blocking tasks; monitor resources, timeouts, and cancellation.

This option is **more complex**; unless avoiding a copy is essential, snapshotting and working solely on the copy is generally preferable.

### 6.3. `CompletionStage` Does Not Replace Memory Limits

Even if the application calls `request(1)` only after processing, a single large message can arrive across many fragments. You must cap total bytes or characters per message and total pending data in queues. An untrusted client can send a huge message even when every individual fragment is small.

Avoid calling `join()` or `get()` on an incomplete future **right inside the callback** just to artificially hold data longer: that blocks the callback thread. Use continuations/queues with the stage, or copy fast and release ownership.

## 7. Fragmentation and Per-Message Accumulation State

### 7.1. Multi-Callback Text Messages

A message can split into multiple `last=false` parts followed by `last=true`:

```java
StringBuilder wholeText = new StringBuilder();

@Override
public CompletionStage<?> onText(
        WebSocket socket, CharSequence data, boolean last) {
    wholeText.append(data.toString());
    if (last) {
        String completeMessage = wholeText.toString();
        wholeText.setLength(0);
        handleCompleteText(completeMessage);
    }
    socket.request(1);
    return CompletableFuture.completedFuture(null);
}
```

**Illustrative code** requiring enclosing class, imports, and `handleCompleteText`. Check `wholeText.length()` before appending if data arrives from untrusted sources.

Do not treat every `onText` as a complete message. `last` only tells you whether the current chunk ends the message.

### 7.2. Multi-Callback Binary Messages

Similarly, use `ByteArrayOutputStream` or an application-managed buffer to assemble **copied bytes** from received parts:

```java
ByteArrayOutputStream parts = new ByteArrayOutputStream();

@Override
public CompletionStage<?> onBinary(
        WebSocket socket, ByteBuffer data, boolean last) {
    ByteBuffer view = data.asReadOnlyBuffer();
    byte[] fragment = new byte[view.remaining()];
    view.get(fragment);
    parts.write(fragment, 0, fragment.length);

    if (last) {
        byte[] completeMessage = parts.toByteArray();
        parts.reset();
        handleCompleteBinary(completeMessage);
    }
    socket.request(1);
    return CompletableFuture.completedFuture(null);
}
```

This is **illustrative code** requiring fields, imports, and handler methods. Note `toByteArray()` returns a `byte[]` copy, while `reset()` lets you reuse the accumulator buffer for the next message.

### 7.3. Control Messages and Lifecycle

A Ping/Pong carries a `ByteBuffer` payload of up to 125 bytes per the WebSocket protocol; `onPing`/`onPong` callbacks have the **same reclaim contract** as `onBinary`. If you need to retain control frame payloads for logging or testing, copy them before the stage completes.

The WebSocket client handles Pong replies to Ping and the Close handshake automatically per protocol; applications usually do not need to send Pong manually just because `onPing` fired. However, if you override `onPing`/`onPong`, you still must design demand and stages; default callbacks already call `request(1)` and return `null`.

Control frames can arrive while a data message is being fragmented. Therefore, text/binary accumulation state must be managed separately and never reset merely upon receiving Ping/Pong.

## 8. `request(n)`, Callback Sequentiality, and Parallel Processing

### 8.1. How Does the Demand Counter Operate?

A newly created WebSocket has an internal receive counter of `0`:

1. `onOpen` typically calls `request(1)` to allow **one receive callback**.
2. When WebSocket calls a receive method, the counter decreases by `1`.
3. Once the listener has received/processed the desired data chunk, it can call `request(1)` to allow the next callback.
4. When the counter hits `0`, WebSocket **stops invoking receive methods** until the application supplies more demand; `onError` follows a separate path and can occur regardless of demand.

Common pattern:

```java
@Override
public void onOpen(WebSocket socket) {
    socket.request(1);
}
```

If you override `onText`/`onBinary` and **forget to call `request` again**, the application may receive just one callback and then wait forever, even while the connection stays open.

### 8.2. Are Callbacks Strictly Sequential?

Per the Javadoc, **for a specific WebSocket**, listener callbacks are invoked safely in sequence, **non-reentrantly**: the next callback begins only after the **previous callback method has returned**.

However, distinguish:

- **Callback method returned:** the next callback may be invoked if demand remains.
- **`CompletionStage` returned by previous callback completed:** not a condition for invoking the next callback.

Two async tasks started by two consecutive callbacks can **run simultaneously**, even though the two callback method invocations themselves do not overlap. If worker threads mutate the listener's `StringBuilder`/`ByteArrayOutputStream`, add synchronization or enforce clear single-threaded processing.

If the **same listener instance** is attached to **multiple WebSockets**, callbacks from different sockets can run concurrently. Never share message state between socket A and socket B without identifying and isolating each session.

### 8.3. Failed Stages and Terminal Callbacks

Per the API, if a listener callback throws an exception or its returned stage completes exceptionally, WebSocket may invoke `onError`. Never bury exceptions in futures without monitoring. `onError` is the final callback for that WebSocket; never throw another exception from `onError` as subsequent behavior is undefined.

`onClose` is a special callback: its returned stage controls when WebSocket **may close the output side**, serving a different purpose from the `ByteBuffer`/`CharSequence` lifetime in data callbacks.

## 9. Complete Java 11 Program — Verifying Copy Before Reclaim

The program below **opens no network connections**. It creates a realistic application listener and a **simulated `CountingSocket`** that only records `request(n)` calls. `main` then **invokes callbacks directly** to verify:

- Mutable `CharSequence` (a `StringBuilder`) changes afterward, yet the listener's `String` copy stays unchanged.
- Direct `ByteBuffer` copies only the `position..limit` region.
- After the callback, the original buffer is mutated, yet the copied `byte[]` retains its original values.
- Stage completion and the demand counter are two independent concepts.

This is a **unit test of callback-handling code**, not a simulation of a real WebSocket protocol engine, and **does not prove the implementation's internal memory reclamation policy**; the lifetime policy is specified by the Javadoc in Section 3.

Create **`CallbackDataLifecycleDemo.java`**:

```java
import java.io.ByteArrayOutputStream;
import java.net.http.WebSocket;
import java.nio.ByteBuffer;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;

public class CallbackDataLifecycleDemo {
    static final class SafeListener implements WebSocket.Listener {
        private final StringBuilder textParts = new StringBuilder();
        private final ByteArrayOutputStream binaryParts = new ByteArrayOutputStream();
        private final List<String> texts = new ArrayList<>();
        private final List<byte[]> binaries = new ArrayList<>();

        @Override
        public void onOpen(WebSocket socket) {
            socket.request(1);
        }

        @Override
        public CompletionStage<?> onText(
                WebSocket socket, CharSequence data, boolean last) {
            String snapshot = data.toString();
            textParts.append(snapshot);
            if (last) {
                texts.add(textParts.toString());
                textParts.setLength(0);
            }
            socket.request(1);
            return CompletableFuture.completedFuture(null);
        }

        @Override
        public CompletionStage<?> onBinary(
                WebSocket socket, ByteBuffer data, boolean last) {
            ByteBuffer view = data.asReadOnlyBuffer();
            byte[] snapshot = new byte[view.remaining()];
            view.get(snapshot);
            binaryParts.write(snapshot, 0, snapshot.length);
            if (last) {
                binaries.add(binaryParts.toByteArray());
                binaryParts.reset();
            }
            socket.request(1);
            return CompletableFuture.completedFuture(null);
        }
    }

    static final class CountingSocket implements WebSocket {
        private long requests;

        @Override
        public void request(long n) {
            if (n <= 0) {
                throw new IllegalArgumentException("n must be positive");
            }
            requests += n;
        }

        @Override
        public CompletableFuture<WebSocket> sendText(CharSequence data, boolean last) {
            throw new UnsupportedOperationException("test only");
        }

        @Override
        public CompletableFuture<WebSocket> sendBinary(ByteBuffer data, boolean last) {
            throw new UnsupportedOperationException("test only");
        }

        @Override
        public CompletableFuture<WebSocket> sendPing(ByteBuffer data) {
            throw new UnsupportedOperationException("test only");
        }

        @Override
        public CompletableFuture<WebSocket> sendPong(ByteBuffer data) {
            throw new UnsupportedOperationException("test only");
        }

        @Override
        public CompletableFuture<WebSocket> sendClose(int statusCode, String reason) {
            throw new UnsupportedOperationException("test only");
        }

        @Override
        public String getSubprotocol() {
            return "";
        }

        @Override
        public boolean isInputClosed() {
            return false;
        }

        @Override
        public boolean isOutputClosed() {
            return false;
        }

        @Override
        public void abort() {
        }
    }

    public static void main(String[] args) {
        CountingSocket socket = new CountingSocket();
        SafeListener listener = new SafeListener();
        listener.onOpen(socket);

        StringBuilder mutableText = new StringBuilder("Xin ");
        listener.onText(socket, mutableText, false);
        mutableText.replace(0, mutableText.length(), "OVERWRITTEN");
        listener.onText(socket, new StringBuilder("chào"), true);
        System.out.println("complete text: " + listener.texts.get(0));
        System.out.println("original text now: " + mutableText);

        ByteBuffer direct = ByteBuffer.allocateDirect(6);
        direct.put(new byte[] {99, 1, 2, 3, 88, 77});
        direct.flip();
        direct.position(1);
        direct.limit(4);
        listener.onBinary(socket, direct, false);
        direct.put(1, (byte) 42);
        listener.onBinary(socket, ByteBuffer.wrap(new byte[] {4, 5}), true);
        System.out.println("complete binary: " + Arrays.toString(listener.binaries.get(0)));
        System.out.println("original buffer position: " + direct.position());
        System.out.println("original buffer first byte now: " + direct.get(1));
        System.out.println("requested callbacks: " + socket.requests);

        CompletableFuture<Void> pending = new CompletableFuture<>();
        WebSocket.Listener deferred = new WebSocket.Listener() {
            @Override
            public CompletionStage<?> onBinary(
                    WebSocket socket, ByteBuffer data, boolean last) {
                return pending; // Simulates stage signal only, no network send.
            }
        };
        deferred.onBinary(socket, ByteBuffer.wrap(new byte[] {6}), true);
        System.out.println("stage done before: " + pending.isDone());
        pending.complete(null);
        System.out.println("stage done after: " + pending.isDone());
        System.out.println("requests after completing stage: " + socket.requests);
    }
}
```

Compile and run with **JDK 11+**. On newer JDKs, `--release 11` ensures the code uses only APIs/language features present in Java 11:

```bash
javac --release 11 -encoding UTF-8 CallbackDataLifecycleDemo.java
java CallbackDataLifecycleDemo
```

**Exact tested output:**

```text
complete text: Xin chào
original text now: OVERWRITTEN
complete binary: [1, 2, 3, 4, 5]
original buffer position: 1
original buffer first byte now: 42
requested callbacks: 5
stage done before: false
stage done after: true
requests after completing stage: 5
```

### 9.1. Interpreting the Results

1. The listener received two text parts: `"Xin "` with `last=false` and `"chào"` with `last=true`. It called `toString()` right inside the callback to keep a snapshot, assembling one complete message `"Xin chào"`.
2. After the first callback, `main` overwrote the original `StringBuilder` to `"OVERWRITTEN"`. Because the listener stored a **`String` snapshot**, the earlier text stayed intact.
3. The direct `ByteBuffer` held six bytes, yet the callback was given only `position=1` to `limit=4`, i.e., **`[1, 2, 3]`**. The next callback added `[4, 5]`, yielding the complete binary message `[1, 2, 3, 4, 5]`.
4. `asReadOnlyBuffer()` provides a view with an independent position for reading. Thus **the original buffer's position remained `1`**. When `main` mutated `direct.put(1, 42)`, the saved snapshot array was unaffected.
5. `requested callbacks: 5` is the **total demand units recorded by the simulated `CountingSocket`**: one `request(1)` from `onOpen` plus four from two `onText` and two `onBinary` calls. This is **not** remaining demand in a real WebSocket, since the fake does not decrement the counter on each callback.
6. `pending` illustrates an incomplete stage followed by completion. Completing the stage **does not automatically call `request(1)`** in the fake, so total requests stayed at 5. This separately verifies how an application uses futures; it **does not** verify when a WebSocket engine reclaims buffers.

In real systems, never use `CountingSocket` for HTTP/WebSocket traffic. It is solely a test double whose send methods deliberately throw `UnsupportedOperationException` to isolate the lifetime problem from networking.

## 10. Do Not Confuse Receive Data Lifetimes with Send Data Lifetimes

`WebSocket` outbound methods also accept `ByteBuffer` or `CharSequence`, yet **their ownership contracts differ**.

| Direction | API | Rule |
| --- | --- | --- |
| **Receive** | `Listener.onText(ws, CharSequence, last)` | Do not access the original parameter after the **callback's returned stage** completes |
| **Receive** | `Listener.onBinary(ws, ByteBuffer, last)` | Do not access the original parameter after the **callback's returned stage** completes |
| **Send** | `webSocket.sendText(CharSequence data, last)` | **Caller must not modify** `CharSequence` until **`sendText`'s `CompletableFuture`** completes |
| **Send** | `webSocket.sendBinary(ByteBuffer data, last)` | **Caller must not access** `ByteBuffer` until **`sendBinary`'s `CompletableFuture`** completes; on successful send, buffer has no remaining bytes |
| **Send** | `sendPing`/`sendPong(ByteBuffer)` | Same rule: do not access buffer until the send future completes |

Example sending binary following the proper lifecycle:

```java
ByteBuffer output = ByteBuffer.wrap(new byte[] {10, 20, 30});
CompletableFuture<WebSocket> sent = webSocket.sendBinary(output, true);

// While 'sent' is pending: DO NOT read/write/clear/flip 'output'.
sent.thenAccept(socket -> {
    // Once send future succeeds, the buffer may be reused.
    output.clear();
});
```

This is **illustrative code** requiring a real WebSocket and imports. Avoid reading/modifying buffers on other threads while sends are pending. Likewise, `sendText`'s `CharSequence` source must not be modified before the send future completes. `last=true` when sending marks message completion, not closing the connection.

**Main difference:** receiving is WebSocket lending data and reclaiming it after the **listener stage**; sending is the application lending data and waiting for the **send future** to complete before touching that memory again.

## 11. Common Mistakes

| Misconception / Error | Risk | Correct Practice |
| --- | --- | --- |
| Storing `CharSequence data` directly in a `List` and returning `null` | Implementation may reclaim/reuse `CharSequence` | Call `data.toString()` in callback and store `String` |
| Pushing `ByteBuffer data` into a queue and returning a completed stage | Another thread reads an expired buffer | Copy `byte[]` or defer stage completion past final access |
| Saving `data.slice()` or `data.asReadOnlyBuffer()` thinking it copied | View still shares source memory bytes | `get(byte[])` or `owned.put(view)` to copy |
| Reading from `0` to `capacity` | Includes prefix, suffix, or bytes outside fragment | Use only `position..limit` / `remaining()` |
| Always calling `data.array()` | Direct/read-only buffers expose no backing array | Use `duplicate` or `asReadOnlyBuffer` and `get` |
| Ignoring `last` | Treats fragments as standalone messages | Accumulate parts, finalize when `last=true` |
| Using `String.length()` as byte count | UTF-16 code units differ from UTF-8 byte counts | Encode with target charset before counting bytes |
| Thinking a pending stage blocks the next callback | Demand and stage are independent mechanisms | Coordinate `request(n)` and queue limits |
| Forgetting `request(1)` after overriding a callback | Counter drains, next message never arrives | Replenish demand when ready to process more |
| Calling `request(Long.MAX_VALUE)` while processing slowly/retaining unboundedly | App builds massive backlog and spikes RAM | Use controlled demand; bound message size and queues |
| Assuming callbacks across multiple WebSockets never run concurrently | Shared listener across sockets can be entered concurrently | Isolate state per socket or synchronize |
| Async workers mutating the same `StringBuilder` unlocked | Data race in application state | Copy and use single-threaded queues / thread-safe design |
| Failing mapper/handler without monitoring `CompletionStage` | WebSocket can invoke `onError`, dropping data | Monitor errors, close, and clean up per contract |
| Accessing outbound buffer immediately after `sendBinary` | Send future is still pending | Access only after the send future completes |
| Treating Ping/Pong as unbounded messages | Risk holding payload past lifetime | Copy payload and remember the 125-byte limit |
| Treating `onClose` like `onBinary` | `onClose` stage governs output closure | Handle close handshake; do not assume buffer retention |

## 12. Best Practices for WebSocket Systems

1. **Distinguish ownership:** callback inputs are temporary resources lent by WebSocket; for long-term use, either copy or hold the stage open until the last access.
2. **Prefer fast snapshots:** `String snapshot = data.toString()` for text; `byte[] snapshot` copied from `ByteBuffer` using `remaining()` for binary.
3. **Never assume buffer kind (heap/direct/read-only):** copying code should handle any valid `ByteBuffer`.
4. **Use `last` to assemble messages:** never assume each callback is a full message; multiple callbacks may form one message.
5. **Control backpressure:** `request(n)` should reflect receive/queue capacity; stage completion does not auto-increment demand.
6. **Enforce size limits:** bound per-fragment size, total message size, in-flight messages, and queue depth, especially with untrusted servers.
7. **Monitor errors and close promptly:** handle `onError`, `onClose`, state cleanup, and resources; never auto-retry infinitely when operations have side effects.
8. **Never block callbacks for long:** avoid `join()`, long I/O, or heavy parsing directly inside callbacks; offload to suitable executors with clear data boundaries.
9. **Isolate state per connection:** a listener shared across sockets needs per-socket data structures and synchronization as needed.
10. **Never log raw sensitive payloads:** mask credentials, tokens, and PII; limit text/binary logging.
11. **Do not confuse send and receive directions:** `sendBinary`/`sendText` futures govern when the caller may reuse outbound data; listener stages govern when WebSocket may reclaim inbound data.
12. **Use modern Java 11+ APIs:** `java.net.http.WebSocket` and `WebSocket.Listener` remain maintained in modern JDKs. No need for obsolete libraries or incubator APIs to learn these contracts.

## 13. Self-Check Exercises

**Q1.** `onText` receives a `StringBuilder`, stores it in a list, and returns `null`. Is reading the list later safe?  
**Answer:** No. WebSocket may reclaim the `CharSequence` immediately when the callback returns `null`. Convert it to a `String` before storing.

**Q2.** `onBinary` receives a buffer with `position=2`, `limit=5`, `capacity=10`. How many bytes belong to this callback?  
**Answer:** **3 bytes**, at indices 2, 3, and 4. Do not use capacity 10 to deduce received byte count.

**Q3.** Is `data.asReadOnlyBuffer()` enough to preserve bytes after stage completion?  
**Answer:** No. A read-only view can share backing storage. Copy the data into a new array/buffer or keep the stage pending until reading finishes.

**Q4.** `onBinary`'s stage is still incomplete. Can WebSocket invoke another receive callback?  
**Answer:** Yes, if demand remains. The `request(n)` counter and stage completion are independent mechanisms.

**Q5.** Does `last=true` in `onText` close the WebSocket?  
**Answer:** No. It marks the end of the **current text message**.

**Q6.** When overriding `onText` and forgetting `request(1)`, what can happen?  
**Answer:** The demand counter drains and no further receive callbacks are invoked until a new `request(n)` occurs.

**Q7.** Can `onPing`/`onPong` retain the `ByteBuffer` after returning a completed stage?  
**Answer:** No. The reclaim rule is identical to `onBinary`; copy if you need to keep it.

**Q8.** After calling `sendBinary(buffer, true)`, can you call `buffer.clear()` immediately?  
**Answer:** No. Wait for the send future to complete; on a successful send, the buffer will have no remaining bytes.

**Q9.** Does a non-reentrant listener guarantee that all async tasks spawned by the listener will never run in parallel?  
**Answer:** No. Only the **callback method invocations** are sequential on a single WebSocket; async stages/tasks can overlap.

## 14. Key Takeaways

- **`CharSequence` in `onText`** and **`ByteBuffer` in `onBinary`** are **data borrowed from WebSocket**, not objects owned long-term by the application by default.
- **The `CompletionStage` returned by a callback** marks when WebSocket **may reclaim** the data; **`null` is equivalent to immediate completion**. Never access the original object past this point.
- For text: **`data.toString()` gives a stable `String`**. For binary: **copy the `position..limit` region** into a `byte[]` or a new `ByteBuffer` that truly owns its bytes.
- `duplicate()`, `slice()`, and `asReadOnlyBuffer()` **do not copy content**.
- **`request(n)` controls how many callbacks may be invoked**, separate from `CompletionStage`; a pending stage does not block subsequent callbacks.
- **`last` marks the end of a message**, not WebSocket closure; assemble fragments and bound total size.
- `onPing` and `onPong` share the same `ByteBuffer` lifetime rule.
- On the **sending side**, `sendText`/`sendBinary` return their own futures; callers must not modify/access outbound data until the future completes per the API contract.

**Official Current Documentation:** [Oracle Java 11 — WebSocket.Listener](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/WebSocket.Listener.html), [Oracle Java 11 — WebSocket (request, sendBinary, sendText)](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/WebSocket.html), [Oracle Java 11 — ByteBuffer](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/ByteBuffer.html), [Oracle Java 11 — CompletionStage](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/concurrent/CompletionStage.html), [Oracle Java 26 — WebSocket.Listener](https://docs.oracle.com/en/java/javase/26/docs/api/java.net.http/java/net/http/WebSocket.Listener.html).
