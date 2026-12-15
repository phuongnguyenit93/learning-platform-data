# Java 11+ — Selector callback: `selectNow` and non-blocking selection

## 1. Purpose of `selectNow(Consumer<SelectionKey>)`

In Java NIO programming, a `Selector` monitors multiple registered `SelectableChannel` instances (such as `SocketChannel`, `ServerSocketChannel`, `DatagramChannel`, or `Pipe.SourceChannel`) to detect readiness for I/O operations of interest: reading, writing, connecting, or accepting connections.

Since **Java 11**, `Selector` adds a way to select ready channels and **handle each `SelectionKey` immediately via a callback**:

```java
int selected = selector.selectNow(key -> {
    // Handle a key reported ready for an operation of interest.
});
```

`selectNow(Consumer<SelectionKey> action)` performs a readiness check **without waiting for channels to become ready**, then invokes `action.accept(key)` synchronously for the selected keys. It returns an `int` representing **the number of distinct keys handled**, which may be 0.

Two points must be kept distinct:

- **"Non-blocking" in `selectNow`** means the selection step does not wait for new I/O events to arrive. It does **not** turn the callback into a background task, does not automatically make all statements inside the callback non-blocking, and does not eliminate code execution cost or lock contention.
- **"Callback"** means the `Consumer<SelectionKey>` receives ready keys directly within the current `selectNow` call. You do not need to manually iterate `selector.selectedKeys()` to fetch keys from this selection.

The parameterless **`selectNow()`** existed before Java 11; the **`selectNow(Consumer<SelectionKey>)`** variant is the callback API added in Java 11. The two overloads have different contracts regarding the selected-key set.

## 2. Comparing selection options in `Selector`

| Method | Waits for I/O to become ready? | How ready keys are handled | Return value |
| --- | --- | --- | --- |
| `select()` | May block until ready/`wakeup`/interrupt. | Updates `selectedKeys()`; caller iterates and handles. | Number of keys whose ready state was updated. |
| `select(long timeout)` | May block up to the given positive duration; **`timeout == 0` waits indefinitely**, not "polling". | Updates `selectedKeys()`. | Number of keys whose ready state was updated. |
| `selectNow()` | **Does not wait for readiness**. | Updates `selectedKeys()`; caller iterates. | Number of keys whose ready state was updated. |
| `select(Consumer<SelectionKey>)` | May block until ready/`wakeup`/interrupt. | Invokes callback with ready key. | Number of **distinct keys** handled. |
| `select(Consumer<SelectionKey>, long timeout)` | With positive timeout, may wait up to the limit; with 0, waits indefinitely. | Invokes callback. | Number of **distinct keys** handled. |
| **`selectNow(Consumer<SelectionKey>)`** | **Does not wait for readiness**. | Immediately invokes callback with ready keys. | Number of **distinct keys** handled. |

Across the callback overloads, the return value counts **distinct keys**, which is **not necessarily equal to the number of callback invocations**. For a key ready for multiple operations, the callback may run multiple times on the same key with different `readyOps()` bit subsets per the API contract.

Therefore, choose `selectNow(action)` when you want to embed an I/O polling step into a loop that also performs other work. Choose `select(action)` when the thread primarily handles I/O events and can wait. Choose the positive-timeout overload when the loop needs a bounded wait deadline. Do not use `select(action, 0)` as a substitute for `selectNow(action)`.

## 3. Preparation: registering a channel in non-blocking mode

`Selector` tracks the readiness of a `SelectableChannel` via a `SelectionKey`. When registering, you must specify interest operations:

```java
// Illustrative snippet inside a method declaring throws IOException.
try (Selector selector = Selector.open();
     SocketChannel channel = SocketChannel.open()) {

    channel.configureBlocking(false);
    SelectionKey key = channel.register(selector, SelectionKey.OP_CONNECT);

    // When ready to process events, call selector.selectNow(action).
}
```

This snippet only illustrates registering a `SocketChannel`; without a target connection it is not a complete network program. You need to import `java.nio.channels.*` and handle connection state in real code.

Mandatory points:

1. **`configureBlocking(false)` before `register`:** registering a channel that is in blocking mode with a selector throws `IllegalBlockingModeException`. `selectNow` does not automatically switch a channel to non-blocking mode.
2. **Valid interest set:** use `SelectionKey.OP_READ` to monitor reads, `OP_WRITE` for writes, `OP_ACCEPT` for server connection accepts, and `OP_CONNECT` for incomplete connections, only when the channel supports the corresponding operation. Do not register bits unsupported by the channel.
3. **`SelectionKey` is only a readiness hint:** readiness does not mean all data needed by the application is already present. With non-blocking `SocketChannel` or `Pipe.SourceChannel`, `read` can return `0` (temporarily no more bytes readable), a positive number (bytes read), or `-1` (EOF).
4. **Update interest when needed:** if there is no data to write, avoid keeping `OP_WRITE` enabled indefinitely because many channels are almost always writable, causing unnecessary spinning.

`Selector` is an I/O readiness demultiplexer, **not** a thread pool, task queue, or independent asynchronous callback engine.

## 4. Execution flow of `selectNow(action)`

A single handling cycle can be visualized as follows:

```text
Registered channels (interestOps)
               |
               v
    selector.selectNow(action)
               |
      Poll readiness immediately
               |
     +---------+----------+
     |                    |
 No ready keys        Ready keys exist
     |                    |
 return 0          call action.accept(key)
                          |
                appropriate non-blocking read/write
                          |
                  return distinct key count
```

Actual steps per the Java contract:

- The selector processes cancelled keys according to the selection procedure and queries the operating system for operations ready at the moment of the check.
- For each selected key, `readyOps()` is updated and the callback runs for that key. The callback may be invoked more than once on the same key for different groups of ready operations.
- The callback should check `key.isValid()` when there is a risk the channel or key was closed/cancelled, then check `key.isReadable()`, `isWritable()`, `isAcceptable()`, or `isConnectable()` according to registered interests.
- When no key is selected, the return value is `0`. **Do not interpret `0` as EOF, a network error, or application termination**: it may simply mean no matching operation is ready right now.
- Checking readiness does not block waiting for future events. If waiting is needed, the caller can use a blocking variant or be scheduled by an event loop to poll again at an appropriate time.

**Selected-key set difference:** callback overloads do not add processed keys to `selectedKeys()` for the caller to iterate. However, the default implementation contract does not guarantee that `selectedKeys()` is always empty after the callback finishes; it may reflect prior state and implementation details. Therefore, **do not** rely on callbacks while asserting `selectedKeys().size() == callback count`. If you use the parameterless `selectNow()`, you must manually iterate and remove handled keys from the selected-key set via an iterator.

## 5. Standalone Java 11+ example: `Pipe` and non-blocking callback selection

To demonstrate reliably without networking, use an internal `Pipe`. `Pipe.SourceChannel` is configured as non-blocking and registered with `OP_READ`. Once the sink writes `PING`, the source becomes readable, and `selectNow(action)` invokes the callback to read the bytes.

Save to **`SelectorSelectNowDemo.java`**:

```java
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.ByteBuffer;
import java.nio.channels.Pipe;
import java.nio.channels.SelectionKey;
import java.nio.channels.Selector;
import java.nio.charset.StandardCharsets;

public final class SelectorSelectNowDemo {
    public static void main(String[] args) throws IOException {
        Pipe pipe = Pipe.open();

        try (Selector selector = Selector.open();
             Pipe.SourceChannel source = pipe.source();
             Pipe.SinkChannel sink = pipe.sink()) {

            source.configureBlocking(false);

            // No registered channel: selecting now always yields zero.
            int beforeRegistration = selector.selectNow(
                    key -> { throw new AssertionError("unexpected key"); });
            System.out.println("no-registration=" + beforeRegistration);

            source.register(selector, SelectionKey.OP_READ);
            ByteBuffer sent = ByteBuffer.wrap("PING".getBytes(StandardCharsets.UTF_8));
            while (sent.hasRemaining()) {
                sink.write(sent);
            }

            ByteArrayOutputStream received = new ByteArrayOutputStream();

            int selected = selector.selectNow(key -> {
                if (!key.isValid() || !key.isReadable()) {
                    return;
                }

                Pipe.SourceChannel channel = (Pipe.SourceChannel) key.channel();
                ByteBuffer chunk = ByteBuffer.allocate(16);
                try {
                    while (true) {
                        int n = channel.read(chunk);
                        if (n <= 0) {
                            if (n == -1) {
                                key.cancel();
                            }
                            break;
                        }
                        chunk.flip();
                        byte[] bytes = new byte[chunk.remaining()];
                        chunk.get(bytes);
                        received.write(bytes, 0, bytes.length);
                        chunk.clear();
                    }
                } catch (IOException e) {
                    throw new UncheckedIOException(e);
                }
            });

            System.out.println("selected=" + selected);
            System.out.println("payload=" +
                    new String(received.toByteArray(), StandardCharsets.UTF_8));
        }
    }
}
```

Compile and run with JDK 11 or later. `--release 11` verifies the example only uses Java 11 APIs:

```bash
javac -encoding UTF-8 --release 11 SelectorSelectNowDemo.java
java SelectorSelectNowDemo
```

Verified output when the `Pipe` is written before polling:

```text
no-registration=0
selected=1
payload=PING
```

Explanation of key parts:

- `no-registration=0`: no channel is registered yet, so no key is ready and the callback is not invoked. This is the clearest example of a `0` result.
- `configureBlocking(false)` is required to register the source channel with the selector. The sink in this simple fixture keeps default mode and writes all four small bytes; that does not change the **non-waiting readiness** behavior of `selectNow(action)` on the selector.
- `register(..., SelectionKey.OP_READ)` creates a key interested in reading. Once the sink sends `PING`, the pipe has data available to read.
- The callback reads only when `key.isValid()` and `key.isReadable()`. If `read` returns `0`, it exits the read loop for this callback; if it returns `-1`, it cancels the key. On a non-blocking channel, a `while` loop must not continue indefinitely when `read` returns `0`.
- `ByteBuffer.flip()` switches from writing data into the buffer to reading the bytes just read; afterward, `clear()` prepares the buffer for the next read. These are buffer state operations, not clearing the underlying array.
- `ByteArrayOutputStream` simply collects bytes in memory to verify the example result. `new String(..., UTF_8)` converts bytes to text; the selector itself **does not decode UTF-8**.
- `selected=1` is the number of **distinct** keys handled. With one pipe registered only for `OP_READ`, the observed execution result is 1. A real system must not assume every poll yields ready keys.
- `IOException` from `channel.read` is wrapped in `UncheckedIOException` because `Consumer.accept` declares no checked exceptions; exceptions from the callback propagate to the caller.

This example is a one-shot verification program, not a complete network event loop. For a long-running selector, you must keep polling or use appropriate blocking selection, handle connection closing, I/O errors, key cancellation, and work limits per iteration.

## 6. Why can a "non-blocking" callback still stall an application?

`selectNow(action)` does not wait for readiness, yet **executes the callback synchronously**. The following pattern should be avoided:

```java
// Anti-pattern: long-waiting callback (illustrative only, do not run).
selector.selectNow(key -> {
    doSlowDatabaseQuery(); // A call that can block for a long time
});
```

If `doSlowDatabaseQuery()` is slow, the entire `selectNow` call is slow. Per the Java API, the callback executes inside synchronized blocks on the selector and selected-key set. Thus long work or lock waiting inside the callback holds locks longer, affecting other threads and risking deadlock.

Principles that still apply:

1. The callback should inspect the key and quickly handle current I/O state; avoid calling blocking network operations, heavy DB queries, `Thread.sleep`, or waiting on `Future.get` inside the callback.
2. **Never invoke** `selector.select()`, `selector.selectNow()`, or other callback overloads on **the same selector from within a callback**. Selection is not guaranteed to be reentrant; results are implementation-dependent and can break event loop invariants.
3. Ensure channels are in non-blocking mode and do not wait inside the callback until N bytes arrive. A single `read` can read fewer bytes than a message or return `0`.
4. If heavy CPU work is needed, copy the necessary state/data and hand it off to an appropriate processing layer after leaving the callback; be careful with `SelectionKey` lifecycle and cross-thread shared data.
5. Catch or propagate exceptions deliberately. A `RuntimeException` thrown from a callback (including `UncheckedIOException`) propagates to the caller; do not let the I/O loop silently ignore errors.

**Do not equate a non-blocking selector with "always runs in O(1) time"**: the number of ready keys, work in the callback, locks, and data volume still govern real execution time.

## 7. Proper key handling: readiness, interest, and state flow

| Key state | Common handling | Notes |
| --- | --- | --- |
| `key.isReadable()` | `SocketChannel.read(buffer)` or `Pipe.SourceChannel.read(buffer)`. | `read()` may return positive, 0, or -1; check result and manage partial message state. |
| `key.isWritable()` | Write from `ByteBuffer` with remaining data. | May write only **partially**; retain remainder and update `OP_WRITE` as needed. |
| `key.isConnectable()` | With `SocketChannel`, typically call `finishConnect()`. | Handle connection state/result and errors; connection may not yet be complete before the call. |
| `key.isAcceptable()` | With `ServerSocketChannel`, call `accept()`, then configure the new socket non-blocking if registering it. | In non-blocking mode, `accept()` can return `null`; always check. |

A key can be interested in multiple operations (if the channel supports them), but remember the callback may be called multiple times on the same key in **one** selection, each time with the corresponding `readyOps()` subset. Do not assume the callback always receives all bits at once.

When you no longer need to write, clear `OP_WRITE` from `interestOps` using an appropriate interest update, for example:

```java
// Illustrative snippet: key is valid and belongs to a channel supporting OP_WRITE.
int withoutWrite = key.interestOps() & ~SelectionKey.OP_WRITE;
key.interestOps(withoutWrite);
```

Interest changes made while selection is in progress take effect on the next selection operation per the `Selector` contract. Do not treat an interest update as guaranteeing the currently executing callback immediately sees a different state. When a channel closes or a key is `cancel()`ed, selector structures may be cleaned up on the next selection; check validity before operating.

## 8. Application loops and choosing the right waiting strategy

If the application simultaneously updates other state (such as program ticks, internal queue tasks, or multiple event sources), `selectNow(action)` lets each loop iteration **poll and yield time to other work**:

```java
// Illustrative pseudocode, not a standalone runnable program.
while (running) {
    int readyCount = selector.selectNow(key -> handleReadyKey(key));
    performOtherWork();
    // Choose an appropriate wait/reschedule mechanism when there are no events.
}
```

Using `selectNow` in a tight `while(true)` loop without a wait strategy causes **busy spinning** and consumes CPU even when no keys are ready. When I/O is the main workload, `select(action)` or a positive-timeout `select(action, timeout)` may fit better. In event-loop applications, integrate polling schedules and CPU-yielding policies instead of sprinkling arbitrary `Thread.sleep` calls inside callbacks.

Additionally, `selectNow()` and `selectNow(action)` **clear the effect of a prior `wakeup()` call** per the API contract. If multiple threads coordinate waking up a waiting selection, design a clear ordering for calling `wakeup`, setting flags, and consuming tasks. `wakeup` is not a countable event queue.

**What if there is only one channel?** `Selector` still works, though its main advantage is centrally monitoring **many** channels without dedicating a waiting thread per channel. For a single simple I/O operation, a selector may not be necessary if a direct API is clearer.

## 9. Parameterless `selectNow()`: why must `selectedKeys()` be processed?

To avoid confusion with the Java 11 overload, look at the older version where the caller must iterate the selected-key set manually:

```java
// Illustrative snippet inside a method declaring throws IOException.
// Requires importing java.nio.channels.SelectionKey and java.util.Iterator.
int updated = selector.selectNow();
Iterator<SelectionKey> it = selector.selectedKeys().iterator();
while (it.hasNext()) {
    SelectionKey key = it.next();
    it.remove(); // Remove handled key from selected-key set.
    if (!key.isValid()) {
        continue;
    }
    // Handle key readiness.
}
```

If you forget `it.remove()`, selected keys remain in the set; that set is not a fresh event list cleared automatically after each pass. This leads to duplicate handling and confusing state.

With `selector.selectNow(action)`, most set-iteration boilerplate is encapsulated by the API. However, **do not use the current size of `selectedKeys()` to deduce callback count or newly handled keys**: the two selection styles have different mechanics and callback overloads do not promise that the selected-key set ends up empty. Avoid mixing both models on the same selector without explicitly defining how `selectedKeys()` is managed.

## 10. Exceptions and concurrency

| Case | Behavior / handling |
| --- | --- |
| Selector already closed | `ClosedSelectorException` when invoking selection. |
| Callback closes the selector itself | `ClosedSelectorException` when the callback finishes, per the callback overload contract. |
| System error during selection | May throw `IOException`; caller must handle at the I/O boundary. |
| `action == null` | `NullPointerException` due to missing valid callback. |
| Callback throws exception | Exception propagates to caller; a consumer does not declare checked `IOException`, so handle or wrap in `UncheckedIOException`. |
| Key cancelled/closed during selection | Key may be invalid when received by callback; check `isValid()` and handle state changes. |
| Multiple threads sharing selector | Selector and key set have concurrency contracts; **selected-key set is not generally thread-safe**, and callbacks run under selector/selected-key set locks. |
| `selectNow(action)` returns 0 | No matching key ready on this poll; does **not** mean EOF or error. |

Avoid acquiring locks in reverse order relative to the locks held by selection. A callback holding selector locks while waiting for another thread can cause deadlock. Rather than invoking another selection recursively, structure work so the callback finishes before the outer loop selects again.

## 11. Common misconceptions

- **"`selectNow(action)` processes asynchronously on another thread."** False. The consumer runs immediately inside the current call; it can slow down the caller.
- **"`selectNow` guarantees non-blocking behavior on every line of code."** False. Only the selection step does not wait for readiness; the callback or other operations can still block.
- **"`selectNow()` and `selectNow(action)` differ only in lambda syntax."** False. The non-callback form manages `selectedKeys()`; the callback form passes keys to `Consumer` and does not add selected keys to the set for caller iteration.
- **"`selectNow(action)` returns the number of `action` invocations."** Not guaranteed. The return value counts distinct keys; one key may trigger the callback multiple times if multiple operations are ready.
- **"No need for `configureBlocking(false)` when calling `selectNow`."** False. Registered channels must be non-blocking.
- **"`select(action, 0)` is equivalent to `selectNow(action)`."** False. A timeout of 0 in `select(action, long)` means wait indefinitely.
- **"`selectNow(action)` returning 0 means the peer closed the channel."** False. There may simply be no ready events yet; during actual reading, `-1` is the `read` EOF signal.
- **"Keep `OP_WRITE` permanently enabled for faster handling."** Unreasonable. Channels are almost always writable, causing busy loops.
- **"Catch exceptions inside the callback and ignore them to keep selecting."** Easily masks I/O errors and desynchronizes state. Apply an explicit error policy per channel and connection.
- **"Calling `selector.selectNow()` again from inside the callback is safe."** Reentrancy is not guaranteed; avoid this operation.

## 12. Practical implementation checklist

1. Use **`Selector.selectNow(Consumer<SelectionKey>)`** when you need to poll readiness without waiting and handle keys directly via callback in the same selection pass.
2. Open the selector with proper lifecycle management; configure channels as **non-blocking before registering** with supported `interestOps`.
3. Inside the callback, check `key.isValid()` and readiness flags; handle `read == 0`, `read == -1`, partial writes, and key cancellation.
4. Keep callbacks short, do not call nested selection on the same selector, and do not perform blocking I/O or heavy work while holding locks.
5. Understand that the return value is **distinct keys**; do not equate callback count or `selectedKeys().size()` with it.
6. When `0` is returned, ensure the application has a plan to continue work and an appropriate wait strategy to avoid busy loops.
7. When using non-callback overloads, iterate `selectedKeys()` and remove handled keys; do not depend on that set when using callback overloads.
8. Handle `IOException` and callback exceptions; close selector/channels with try-with-resources and maintain clear resource ownership.

### Official documentation

- [Java SE 11 — `Selector`: `selectNow(Consumer<SelectionKey>)` (Since 11), callback semantics, concurrency](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/channels/Selector.html)
- [Java SE 25 — `Selector`: current contract for `selectNow` and callbacks](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/channels/Selector.html)
- [Java SE 11 — `SelectionKey`: `readyOps`, `interestOps`, validity](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/channels/SelectionKey.html)
- [Java SE 11 — `SelectableChannel`: `configureBlocking` and registration](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/channels/SelectableChannel.html)