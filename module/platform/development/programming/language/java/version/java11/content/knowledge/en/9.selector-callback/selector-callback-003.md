# Java 11+ — `Selector.select` with timeout and callback handling

## 1. The problem: bounded I/O waiting, then handling `SelectionKey`

In Java NIO, `java.nio.channels.Selector` allows a single thread to monitor registered `SelectableChannel` instances to find out which channels can read, write, connect, or accept connections. When I/O is ready, a `SelectionKey` carries information about the channel, interest operations (`interestOps`), ready operations (`readyOps`), and registration state.

Since **Java 11**, `Selector` provides an overload that **waits up to a specified duration and processes ready keys directly inside a callback**:

```java
int count = selector.select(key -> {
    // Handle the ready state of the key.
}, 1_000L);
```

This is `select(Consumer<SelectionKey> action, long timeout)`:

- `action` is a `Consumer<SelectionKey>`; it can be written as a lambda or method reference and is called **synchronously** inside the `select` call.
- `timeout` is the wait duration in **milliseconds**.
- `count` is the **number of distinct keys consumed**, which may be 0. It does not necessarily equal the number of callback invocations.
- The method can throw `IOException` if selection encounters an I/O error; the callback can propagate its own exceptions to the caller.

Unlike the non-callback `select(long timeout)`, this version passes ready keys to `action.accept(key)`. It is a Java 11 API that continues to be maintained in modern Java releases, not a legacy technique to replace.

## 2. Timeout rules: positive, zero, and negative

This is the most critical rule of `select(action, timeout)`:

| `timeout` | Meaning | Result |
| --- | --- | --- |
| **`> 0`** | Wait for a ready channel **up to approximately** `timeout` milliseconds, unless an earlier termination condition occurs. | May return 0 if timed out or woken without keys; may return positive when matching keys exist. |
| **`== 0`** | **Wait indefinitely** (until ready, `wakeup()`, interrupt, or selector close). | Not a "non-blocking single check"; can remain waiting for a very long time. |
| **`< 0`** | Invalid argument. | Throws **`IllegalArgumentException`**. |

Special note: **`selector.select(action, 0L)` is NOT equivalent to `selector.selectNow(action)`**.

```java
// Wait up to about 250 ms:
int ready = selector.select(key -> handle(key), 250L);

// Wait indefinitely:
int indefinitely = selector.select(key -> handle(key), 0L);

// Poll I/O immediately without waiting for newly ready channels:
int immediate = selector.selectNow(key -> handle(key));
```

These three lines are an illustrative snippet and cannot run standalone because `selector`, `handle`, and resource lifecycles are needed. In real applications, pick **one suitable strategy** rather than calling all three in a row just to demonstrate behavior.

### Timeout is not an absolute real-time clock

The Javadoc explicitly states the method does not guarantee **real-time timing**. Actual wait time can be affected by OS scheduling, JVM latency, synchronization state, or other work in the callback. Timeout **bounds the waiting for readiness**, not the **total method duration** including the callback.

If the callback takes 5 seconds to process a key, a `select(action, 100L)` call can still take longer than 100 ms. Therefore, never use a millisecond measurement from a single run to conclude that the JDK violated the timeout.

## 3. Conditions that cause `select` to return early

With a positive timeout, the selector can end the wait step when one of these conditions occurs:

1. At least one channel is selected according to its key's `interestOps`.
2. Another thread calls `selector.wakeup()`.
3. The waiting thread is interrupted.
4. The timeout expires.
5. The selector is closed, resulting in corresponding behavior/exception.

If the call returns `0`, it may simply mean **no keys were processed in this pass**. Do not infer that the peer closed the socket, a network error occurred, no future data will arrive, or the application is finished.

`wakeup()` is especially useful when another thread pushes new work into an internal queue and wants to wake the event loop waiting on I/O. Per the `Selector` contract, a `wakeup()` call made before the selector starts waiting can cause **the next selection operation** to return immediately. However, `wakeup` does not accumulate multiple "wake tickets" like a counter; use a dedicated queue or state flag to pass work items.

### Pitfall when using `Duration`

If the timeout input is represented as `java.time.Duration`, do not accidentally convert a positive duration **smaller than 1 ms** into `0` and pass it to `select(action, 0)`. For example:

```java
Duration timeout = Duration.ofNanos(500_000);
long ms = timeout.toMillis(); // 0, even though Duration is positive!
```

This snippet illustrates unit conversion and requires importing `java.time.Duration`. When policy requires "bounded wait", define how small durations are rounded: switch to `selectNow(action)` if immediate polling is desired, or clamp to at least 1 ms if a brief wait is acceptable. **Never pass `0` intending a "0 ms timeout"** to timed blocking select.

## 4. How is the callback invoked?

The `select(Consumer<SelectionKey>, long)` overload shares the same key-handling contract as the other `Selector` callback overloads:

- During selection, the runtime queries readiness for registered channels and their corresponding `interestOps`.
- When a key is found ready, its `readyOps()` is updated and `action.accept(key)` is called.
- If a channel is ready for multiple operation categories, the runtime **may invoke the action multiple times with the same key**, each time with a different **subset** of ready bits.
- The return value still counts **distinct keys**, **not callback invocations**. For example, 1 key might be handled while the action runs twice; the returned count is 1.
- With callback overloads, handled keys are **not added to `selectedKeys()`** for caller iteration. In the default implementation, the selected-key set **may or may not be empty** after the call, so do not use `selectedKeys().size()` to infer key or callback counts.

`action.accept(key)` is invoked on **the thread executing `select`**, not automatically dispatched asynchronously to a worker thread or thread pool. This synchronous execution contract allows direct I/O state handling, but requires the callback not to wait on long-running tasks.

A callback typically checks:

```java
// Illustrative snippet inside callback:
if (!key.isValid()) {
    return;
}
if (key.isReadable()) {
    // Read data from non-blocking channel.
}
if (key.isWritable()) {
    // Write remaining buffer data and update interest if needed.
}
```

Inside a `Consumer`, `return` above exits only **the current callback invocation**; it does not return from the enclosing method or cancel the entire selector. A key may be cancelled or closed between operations in a multi-threaded app, so handle `CancelledKeyException` or closed-channel situations according to your system design.

## 5. Comparing selection methods to choose the right API

| Method | Wait behavior | Key handler | Selected-key set management |
| --- | --- | --- | --- |
| `select()` | Waits indefinitely per selector termination rules. | Caller iterates `selectedKeys()`. | Ready keys are added/updated in the set. |
| `select(long timeout)` | Positive timeout: waits up to roughly N ms; 0: indefinitely. | Caller iterates `selectedKeys()`. | Ready keys are added/updated in the set. |
| `selectNow()` | Does not wait for readiness. | Caller iterates `selectedKeys()`. | Ready keys are added/updated in the set. |
| `select(Consumer<SelectionKey>)` | Waits indefinitely. | Callback `action`. | Does not use set as a list of new keys to handle. |
| **`select(Consumer<SelectionKey>, long timeout)`** | Positive timeout is bounded; 0 waits indefinitely. | **Callback `action`**. | Does not add handled keys to set for caller iteration. |
| `selectNow(Consumer<SelectionKey>)` | Does not wait for readiness. | Callback `action`. | Does not add handled keys to set for caller iteration. |

The two callback overloads `select(action)` and `select(action, 0L)` are equivalent in terms of waiting indefinitely.

**Why distinguish them?** With `select(long)`, forgetting to remove handled keys from `selectedKeys()` can cause duplicate processing or stale state. With `select(action, long)`, code in the callback is responsible for handling the provided key; you should not attach a callback and also iterate `selectedKeys()` assuming both lists are identical.

## 6. Prerequisites: non-blocking channel and valid interest

Before registering with a `Selector`, a `SelectableChannel` must be in **non-blocking** mode. Even though `select` can wait, that waiting is at the **readiness selection** step; the registered channel itself must still be non-blocking.

Example for a `Pipe` source channel:

```java
Pipe pipe = Pipe.open();
try (Selector selector = Selector.open();
     Pipe.SourceChannel source = pipe.source();
     Pipe.SinkChannel sink = pipe.sink()) {

    source.configureBlocking(false);
    SelectionKey registration = source.register(selector, SelectionKey.OP_READ);
    // Sink writes bytes; select(action, timeout) monitors source's OP_READ.
}
```

This is an illustrative skeleton inside a method declaring `throws IOException`, requiring `import java.nio.channels.*`. `source.configureBlocking(false)` must run before `register`; trying to register a channel in blocking mode can throw `IllegalBlockingModeException`.

Common interest flags:

- `OP_READ`: readable bytes available; `read` may return positive, `0`, or `-1` (EOF).
- `OP_WRITE`: writable; a single `write` may write only partially, requiring you to keep the buffer for later.
- `OP_CONNECT`: non-blocking connection completion status; typically checked/completed with `SocketChannel.finishConnect()`.
- `OP_ACCEPT`: server capability to accept a connection; on non-blocking `ServerSocketChannel`, `accept()` can still return `null`.

Register only operations supported by the channel type. Not all channels share the same supported operations. In real loops, avoid keeping `OP_WRITE` registered continuously when there is no data to write: many sockets are almost always writable, causing the selector to return repeatedly and waste CPU.

## 7. Complete Java 11+ example: timeout, callback, negative error, and `wakeup`

The following example uses an internal `Pipe`, **requiring no network**, to verify key behaviors of timed selection. It creates a non-blocking source, tries a short wait with no data, tests a negative timeout, sends two bytes `OK`, reads via callback, and then demonstrates `wakeup()` before a zero-timeout call.

Save to exact filename **`TimedSelectorCallbackDemo.java`**:

```java
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.ByteBuffer;
import java.nio.channels.Pipe;
import java.nio.channels.SelectionKey;
import java.nio.channels.Selector;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicInteger;

public final class TimedSelectorCallbackDemo {
    public static void main(String[] args) throws IOException {
        Pipe pipe = Pipe.open();

        try (Selector selector = Selector.open();
             Pipe.SourceChannel source = pipe.source();
             Pipe.SinkChannel sink = pipe.sink()) {

            source.configureBlocking(false);
            source.register(selector, SelectionKey.OP_READ);

            int idle = selector.select(key -> {
                throw new AssertionError("No data should be ready yet");
            }, 25L);
            System.out.println("idle-count=" + idle);

            try {
                selector.select(key -> { }, -1L);
                System.out.println("negative=unexpected-success");
            } catch (IllegalArgumentException ex) {
                System.out.println("negative=IllegalArgumentException");
            }

            ByteBuffer outgoing = ByteBuffer.wrap("OK".getBytes(StandardCharsets.UTF_8));
            while (outgoing.hasRemaining()) {
                sink.write(outgoing);
            }

            AtomicInteger callbacks = new AtomicInteger();
            ByteArrayOutputStream received = new ByteArrayOutputStream();
            int selected = selector.select(key -> {
                callbacks.incrementAndGet();

                if (!key.isValid() || !key.isReadable()) {
                    return;
                }
                Pipe.SourceChannel channel = (Pipe.SourceChannel) key.channel();
                ByteBuffer buffer = ByteBuffer.allocate(8);
                try {
                    int bytesRead = channel.read(buffer);
                    if (bytesRead > 0) {
                        buffer.flip();
                        byte[] chunk = new byte[buffer.remaining()];
                        buffer.get(chunk);
                        received.write(chunk, 0, chunk.length);
                    }
                } catch (IOException ex) {
                    throw new UncheckedIOException(ex);
                }
            }, 1_000L);

            System.out.println("selected-keys=" + selected);
            System.out.println("callback-calls=" + callbacks.get());
            System.out.println("payload=" +
                    new String(received.toByteArray(), StandardCharsets.UTF_8));
        }

        try (Selector selector = Selector.open()) {
            selector.wakeup();
            int awoken = selector.select(key -> {
                throw new AssertionError("No channels are registered");
            }, 0L);
            System.out.println("woken-count=" + awoken);
        }
    }
}
```

Compile and run with JDK 11 or later. `--release 11` confirms the program only uses Java 11 APIs:

```bash
javac -encoding UTF-8 --release 11 TimedSelectorCallbackDemo.java
java TimedSelectorCallbackDemo
```

**Verified stdout:**

```text
idle-count=0
negative=IllegalArgumentException
selected-keys=1
callback-calls=1
payload=OK
woken-count=0
```

Explanation:

1. `idle-count=0`: `Pipe.SourceChannel` has `OP_READ` registered, but no bytes exist yet at the read end; timed select expires after ~25 ms and handles no keys. The program **does not** print actual elapsed time because timeout has no real-time guarantee.
2. `negative=IllegalArgumentException`: `-1L` is an invalid timeout and is rejected. `-1` does not mean "infinite".
3. `ByteBuffer.wrap("OK".getBytes(UTF_8))` creates two bytes; the write loop ensures the sink flushes all bytes. In this fixture the sink uses regular blocking writes, while **the registered source** remains non-blocking.
4. `selected-keys=1`: once data is present, `select(action, 1_000L)` detects one distinct key and invokes the callback. The method may return **before** the 1,000 ms expires.
5. `callback-calls=1`: only one `Pipe.SourceChannel` has `OP_READ` registered in this example. Do not generalize that callback count always equals distinct key count in applications with multiple interest operations.
6. `payload=OK`: the callback reads available bytes into `ByteBuffer`, `flip()` prepares the buffer for reading, and `ByteArrayOutputStream` gathers the bytes. `new String(..., UTF_8)` is only for displaying output; `Selector` does not decode characters itself.
7. `woken-count=0`: the new selector has no registered channels. Calling `wakeup()` **before** `select(action, 0L)` causes that selection to return immediately, even though timeout `0` normally means wait indefinitely. Do not omit `wakeup()` here and assume the call will return right away.

This example focuses on readiness of a `Pipe`. Real network I/O models must also manage connections, buffers for partial reads/writes, protocol framing, closing channels, and application error handling.

## 8. Handling I/O in callbacks without breaking timeouts

Callbacks should not perform operations that can wait indefinitely, because the callback executes **inside** the `select` call.

### Rules for `read`

For a non-blocking channel:

```java
// Illustrative snippet when key represents a Pipe.SourceChannel:
ByteBuffer buffer = ByteBuffer.allocate(4_096);
int n = ((Pipe.SourceChannel) key.channel()).read(buffer);
if (n > 0) {
    buffer.flip();
    // Process the n bytes read.
} else if (n == 0) {
    // No new bytes yet: stop reading in this pass, do not spin.
} else { // n == -1
    key.cancel(); // Peer finished: clean up registration per app policy.
}
```

Do not write a `while` loop "waiting for a full message" without handling the `n == 0` branch; when a non-blocking channel has no more data yet, an unbounded loop keeps the callback busy-spinning. For messages longer than one read, store partial-read state to complete on a future selection.

### Rules for `write`

When writing data, a non-blocking `SocketChannel.write` may write fewer bytes than remaining in the buffer or return 0. Unwritten data must be retained for a subsequent readiness event. Only enable `OP_WRITE` when a buffer is genuinely waiting to be written. Once finished writing, remove `OP_WRITE` from `interestOps` to prevent the selector from repeatedly reporting writable.

### Rules for heavy work

Do not run long synchronous database queries, `Thread.sleep(...)`, blocking `Future.get()`, or heavy CPU-bound work directly inside the callback. If heavy processing is required, copy the relevant state/data and hand it off to another processing mechanism **after** exiting selection or via a carefully managed queue.

## 9. Synchronization, reentrancy, and callback exceptions

The Java `Selector` contract states that selection operations synchronize on the selector and the selected-key set. Callbacks in this overload are also invoked while these locks are held. This leads to the following requirements:

- **Do not make nested selection calls on the same selector** from a callback (e.g., `selector.selectNow()`, `selector.select(...)`). Reentrant selection is not guaranteed and results are implementation-dependent; it can lead to erratic state or deadlock.
- Avoid holding an application lock inside a callback while waiting on another thread that needs the selector lock in reverse order.
- When multiple threads share a selector, `interestOps` changes made while selection is in progress do not take effect for the running selection; they will be considered on the next selection operation.
- A key may be cancelled or a channel closed between readiness detection and callback execution; check validity, channel state, and handle exceptions under concurrency.
- If the callback throws an exception, it **propagates to the caller**. `Consumer.accept` does not declare `throws IOException`, so inside a lambda catch `IOException` and either handle it or wrap it in `UncheckedIOException` as shown in section 7.
- A selector closed before or during a selection call can result in `ClosedSelectorException`. If the callback closes the selector, Javadoc specifies `ClosedSelectorException` is thrown once the action completes.

Avoid wrapping callbacks in `catch (Exception ignored)` to silently discard all errors; an error may indicate a broken channel, partially processed data, or a condition requiring the event loop to stop.

## 10. Designing loops with deadlines and timeouts

Timed selection is typically placed inside a loop: waiting on keys until I/O arrives, a timeout occurs, or other work must be handled.

```java
// Illustrative pseudocode, not a standalone runnable program.
while (running) {
    int consumed = selector.select(key -> handleReadyKey(key), 200L);

    runQueuedTasks();
    if (consumed == 0) {
        onIdleTick();
    }
}
```

- `runQueuedTasks()` and `onIdleTick()` are application methods; neither is a Java `Selector` API.
- `200L` is the **timeout per wait iteration**, not an absolute deadline for the entire lifecycle. When a stricter schedule is needed, compute remaining time from a **monotonic clock** such as `System.nanoTime()`, then pass a positive timeout or call `selectNow(action)` once time has elapsed.
- When calculating budgets with sub-millisecond durations (<1 ms), avoid accidentally rounding down to 0 as explained earlier; otherwise it becomes an indefinite wait.
- `select(action, timeout)` does not automatically know when non-I/O application events arrive. When another thread adds work to a queue, it can call `wakeup()` to make the selector exit waiting and process the queue. Task payloads must still be passed via synchronized queues/flags, **not** through `wakeup` itself.
- Do not call `selectNow(action)` continuously in a tight loop when there is no work: this causes **busy spinning**. Use timed or blocking selection appropriate to your application model.

If the loop is asked to stop, set a state flag visible across threads (`volatile`, `AtomicBoolean`, or proper synchronization) and wake the selector with `wakeup()`. `wakeup()` alone does not set any stop flag, so the caller must check state after `select` returns.

## 11. Proper testing for timeouts and callbacks

High-value test cases include:

| Scenario | How to verify | What NOT to assume |
| --- | --- | --- |
| No ready channels with positive timeout | Create empty `Pipe`, register `OP_READ`, call `select(action, 25L)`, assert callback receives no bytes. | Do not assert exact 25 ms wall-clock timing. |
| Ready before timeout | Write data into `Pipe` before selection, use positive timeout, verify bytes read. | Do not assume it must always wait the full timeout. |
| Negative timeout | `select(action, -1L)` throws `IllegalArgumentException`. | Does not mean "wait forever". |
| Zero timeout + prior `wakeup` | Call `wakeup()` then `select(action, 0L)` with no keys. | Do not infer `0` itself is non-blocking. |
| Callback throws error | Test with consumer intentionally throwing exception; verify exception reaches caller. | Do not expect selector to convert callback errors into a special int value. |
| Key with multiple readiness states | Design tests for each readiness/interest type with appropriate channels. | Do not assert callback count equals distinct key count in all cases. |
| Non-blocking not configured on registered channel | Try `register` on blocking channel, verify `IllegalBlockingModeException`. | Do not expect timed `select` to fix blocking mode automatically. |

To test deadlines, you can measure latency with `System.nanoTime()`, but use a **generous tolerance** and avoid "assert exact 25 ms". CI environments experience variable load, so tests based on **state, data, key counts, or well-defined contract exceptions** are far more stable than absolute timing assertions.

When testing `wakeup` from another thread, use synchronization to know when the selector thread is ready or at least trigger `wakeup` at the intended point; do not rely on fixed `Thread.sleep` delays as an ordering guarantee.

## 12. Common misconceptions

| Misconception | Correct understanding |
| --- | --- |
| "`select(action, 0)` is a non-blocking select." | False: 0 means **wait indefinitely**; non-blocking is `selectNow(action)`. |
| "Negative timeout means infinite." | False: throws `IllegalArgumentException`. |
| "Timeout is in seconds." | False: the API accepts `long` milliseconds. |
| "`select(action, 100)` definitely returns after exactly 100 ms." | False: can return early; no real-time guarantee, and callback may run longer. |
| "Timeout expiration means socket EOF." | False: simply no keys handled this pass; EOF is a specific result of `read`. |
| "Return value equals consumer invocation count." | Not guaranteed: the value counts **distinct keys**. |
| "Callback processes I/O on a different thread." | False: consumer runs synchronously inside the selection call. |
| "Callback overload still requires iterating `selectedKeys()`." | Do not use selected-key set as callback result list; the set is not guaranteed to stay empty. |
| "You can call `selectNow` recursively inside the callback." | Reentrant selection is not guaranteed; avoid doing this. |
| "`select` allows blocking channels to be registered." | False: channel must call `configureBlocking(false)` before `register`. |
| "`wakeup()` transfers work between threads." | False: only signals selector to stop waiting; app still needs queues/flags. |
| "Doing `Thread.sleep` inside callback keeps the overall method timeout." | False: timeout governs only the wait step, not callback execution. |
| "Converting `Duration.ofNanos(500_000).toMillis()` gives a short timeout." | Result is 0, which accidentally waits indefinitely if passed directly to `select(action, 0)`. |

## 13. Implementation checklist

1. **Choose wait semantics:** use `select(action, positiveMillis)` to bound readiness waiting; `selectNow(action)` for immediate polling; `select(action)` when waiting indefinitely is allowed.
2. **Validate timeout:** milliseconds, negative is invalid, 0 is infinite. Watch out for `Duration.toMillis()` rounding down to 0.
3. **Register properly:** switch channel to non-blocking before `register`; express interest only in operations actually needed.
4. **Keep callbacks short:** non-blocking read/write, handle `read == 0`, `read == -1`, and partial writes; no nested selection.
5. **Return value is distinct keys:** do not treat callback count or `selectedKeys().size()` as equivalent.
6. **Design wakeup mechanism:** when tasks or stop signals arrive from other threads, pass state via queue/flag, then call `wakeup` to exit timed selection.
7. **Keep errors transparent:** handle `IOException`, callback errors, and cancelled key / closed selector states; close resources with try-with-resources.
8. **Test state over stopwatches:** use `Pipe`/socket tests appropriately, verifying positive, 0, and negative timeouts, ready data, and callbacks.

### Official documentation

- [Oracle Java SE 11 — `Selector`: `select(Consumer<SelectionKey>, long)`, `selectNow`, `wakeup`](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/channels/Selector.html)
- [Oracle Java SE 25 — `Selector`: maintained API contract](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/channels/Selector.html)
- [Oracle Java SE 11 — `SelectionKey`: `isReadable()`, `isValid()`, `interestOps()`, and `readyOps()`](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/channels/SelectionKey.html)
- [Oracle Java SE 11 — `SelectableChannel`: `configureBlocking` and `register`](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/channels/SelectableChannel.html)