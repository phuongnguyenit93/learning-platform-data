# Testing wakeup, cancelled keys, and closed connections with Selector callbacks (Java 11+)

## 1. Context: why test the Selector lifecycle?

In Java NIO, `Selector` monitors registered `SelectableChannel` instances and reports which channels are ready for I/O operations. Since **Java 11**, alongside selecting keys and manually iterating `selectedKeys()`, the API provides **callback** overloads:

```java
selector.select(key -> handle(key));
selector.select(key -> handle(key), 1_000L);
selector.selectNow(key -> handle(key));
```

The callback receives a ready `SelectionKey` and handles it. These methods remain in modern Java. However, the I/O event flow can change **while the selector is waiting** or **right before the callback runs**:

- Another thread calls `selector.wakeup()`.
- A `SelectionKey` is cancelled via `cancel()`.
- A registered channel is closed.
- The peer closes the TCP connection, causing EOF or an I/O error.
- The `Selector` itself is closed while a selection operation is waiting.

This lesson explicitly tests each case, distinguishing **guaranteed** API behavior from what merely happens on a single run. Complete examples use Java 11+, `CountDownLatch`, `Future`, and local **loopback** connections to avoid depending on Internet servers.

## 2. Quick review of Selector callbacks: how does `select(Consumer)` work?

Java 11 methods to remember:

| Method | Waits for events? | Role |
| --- | --- | --- |
| `select(Consumer<SelectionKey> action)` | May wait indefinitely | Invokes callback for ready keys |
| `select(Consumer<SelectionKey> action, long timeout)` | Waits up to roughly `timeout` ms if `timeout > 0`; `0` means wait indefinitely | Bounded wait time when needed |
| `selectNow(Consumer<SelectionKey> action)` | Does not wait | Polls once and invokes callback for ready keys |
| `wakeup()` | Not a select operation | Wakes up a waiting select or the next select |
| `close()` | — | Closes selector, wakes waiting select, and cancels related registrations |

**The `int` return value of callback overloads** is **the number of distinct keys consumed (unique keys consumed)**, not necessarily the number of `Consumer.accept(...)` calls. The Javadoc permits one key to receive multiple callbacks if ready-operation sets are split into distinct parts.

Unlike traditional `select()`/`selectNow()`, callback overloads **do not add** ready keys to the `selected-key set` under the callback selection contract. Therefore, never write a callback loop and then iterate `selectedKeys()` assuming that set holds all keys just handled by callbacks. Default implementations have compatibility details; avoid relying on the set staying strictly empty after every call.

**Key constraint:** `action.accept(key)` may execute while synchronized on the selector and the selected-key set. Do not make nested `select(...)` calls on **the same selector** inside a callback: reentrant behavior is not generally specified and risks deadlock or failure. Keep callbacks short and avoid unbounded waits or arbitrary lock ordering.

## 3. Testing `wakeup()`: waking properly without confusing it with having data

### 3.1. `wakeup` does not mean a key is ready

`Selector.wakeup()` forces a waiting selection operation to **return early**. If no select operation is currently waiting, its effect is retained so the next selection operation returns early (unless consumed by an operation like `selectNow()` or `selectNow(Consumer)`).

Example:

```java
try (Selector selector = Selector.open()) {
    selector.wakeup();
    int selected = selector.select(key -> {
        throw new AssertionError("No key expected");
    }, 2_000);

    System.out.println(selected); // 0 when no channels are registered
}
```

With no channels registered here, the result is `0`. **Do not** infer from `wakeup()` that the callback must run or that the return value is always `0`: if a channel is ready, the woken select **can** still return a positive key count.

Consecutive `wakeup()` calls before a single selection act as one wakeup; it is not a countable event queue. `selectNow()`, including the callback variant, can consume a pending wakeup.

### 3.2. `wakeup` from another thread: testing without relying on `Thread.sleep`

Good tests use deliberate synchronization. The full Java example in section 6 spawns a worker thread, uses `CountDownLatch` to confirm the worker reached the pre-`select` step, then calls `wakeup()` and awaits `Future.get(...)` with a timeout.

This verifies that **selection finishes after the wakeup signal**, without guessing OS thread-scheduling delays. Notice the latch counts down right **before** calling `select`: `wakeup` might occur before the thread actually enters the wait; that case is still covered by the `wakeup` contract.

**Pitfall:** calling `Thread.sleep(100)` and assuming the other thread is definitely blocked inside `select`. Such tests fail intermittently on slow machines or under heavy load.

## 4. Testing cancelled `SelectionKey`: invalid immediately, deregistered later

A `SelectionKey` is created by `SelectableChannel.register(selector, ops)`. Per the `SelectionKey` contract:

1. Calling `key.cancel()` makes `key.isValid()` **`false` immediately**.
2. The key is placed into the **cancelled-key set**; it **does not necessarily disappear immediately** from every selector key set.
3. During **the next selection pass**, the selector processes cancelled keys and completes their deregistration. At that point, the key is removed from the corresponding sets.
4. A cancelled key **can never become valid again**. To monitor again, create a new registration after cancellation/deregistration completes.

You can use `Pipe.SourceChannel` to test key cancellation without opening a TCP socket:

```java
Pipe pipe = Pipe.open();

try (Selector selector = Selector.open();
     Pipe.SourceChannel source = pipe.source();
     Pipe.SinkChannel sink = pipe.sink()) {

    source.configureBlocking(false);
    SelectionKey key = source.register(selector, SelectionKey.OP_READ);
    key.cancel();

    System.out.println(key.isValid()); // false

    selector.selectNow(k -> {
        throw new AssertionError("Cancelled key should not be delivered");
    });

    System.out.println(selector.keys().contains(key)); // false
}
```

This is a **code snippet** inside a method declaring `throws Exception`, with `Pipe`, `Selector`, `SelectionKey`, and `SelectionKey.OP_READ` imported. After `selectNow(callback)`, cancelled-key processing is complete. Calling `cancel()` **does not** automatically wake another thread waiting in `select(...)`: when altering the loop from another thread, also call `selector.wakeup()`.

### 4.1. Cancelling a key right inside a callback

Callbacks are permitted to cancel keys or close channels. Once finished reading data and no longer wanting to monitor it:

```java
selector.selectNow(key -> {
    if (!key.isValid()) return;

    if (key.isReadable()) {
        key.cancel();
    }
});
```

**This is only an illustrative snippet**; make sure application-level I/O data is handled before cancelling. In the full example, the program writes one byte into `Pipe`, the callback reads that byte and then calls `cancel()`; state is verified in the same pass.

**Concurrency:** `key.isValid()` is a useful check, not a lock preventing all race conditions. If another thread cancels the key right after the check, `key.isReadable()`, `readyOps()`, or `interestOps()` can still throw `CancelledKeyException`. Practical callbacks should handle invalidated keys, I/O errors, and channel ownership coordination.

If a key is cancelled or its interest set is modified **while selection is in progress**, Java allows implementation-dependent behavior as to whether the callback receives that key; the callback may even be invoked with an **invalid key**. Never write tests asserting a fixed callback count when deliberately creating multi-thread races.

## 5. Closed TCP connections: peer close vs. local close

### 5.1. Peer close does not automatically make `SelectionKey` invalid

When the remote peer gracefully closes **its TCP write half**, the reading side can receive an **EOF** signal. With `SocketChannel.read(ByteBuffer)`, EOF is represented by **`-1`**:

```java
if (key.isReadable()) {
    SocketChannel channel = (SocketChannel) key.channel();
    int n = channel.read(ByteBuffer.allocate(128));

    if (n == -1) {
        key.cancel();
        channel.close();
    }
}
```

This is a **callback handling snippet** requiring appropriate `IOException` handling. `isReadable()` only indicates the channel is ready for a read attempt, not that positive data bytes will be read. `read(...)` can return:

- **`n > 0`**: `n` bytes read.
- **`n == 0`**: no bytes read this time (especially on non-blocking channels).
- **`n == -1`**: EOF, the connection's read stream has ended.

A peer closing the connection **does not automatically close your local `SocketChannel` object**. Upon reading EOF, the application decides to close the channel and cancel the `SelectionKey` to avoid continuously receiving `OP_READ` signals with no remaining data. If the peer closes abruptly or a network failure occurs, an `IOException` may be thrown instead of a clean EOF; handle both cases.

### 5.2. Local close invalidates the key

Calling `client.close()` on a registered `SocketChannel` cancels its `SelectionKey` and sets `isValid()` to **`false`**. Removing the key from the registered key set completes on a subsequent select pass.

```java
client.close(); // Local channel closed
System.out.println(key.isValid()); // false
selector.selectNow(k -> {});       // Processes pending cancelled keys
```

Do not assume **closing a channel alone** will always immediately wake a blocked selector. When closing a channel or cancelling a key from another thread outside the event loop, coordinate by calling `selector.wakeup()` so the selector returns and processes updates promptly.

Do not confuse the two close levels:

- `SocketChannel.close()`: closes one connection/channel and cancels registrations attached to that channel.
- `Selector.close()`: closes **the entire selector**, invalidates remaining associated keys, and releases selector resources. Subsequent selection API calls throw `ClosedSelectorException`.

## 6. Complete test program: wakeup, cancel, and close

The following program runs on **Java 11+** with no external libraries or Internet servers. It includes six test groups: `wakeup`, cancel before select, cancel inside callback, peer TCP close, local TCP close, and calling selector after close.

The TCP tests create a `ServerSocketChannel` bound to **the loopback address**, a client `SocketChannel` connecting to it, and `accept()` to obtain the peer side. Networking stays strictly on **the local test machine**; environments blocking loopback binding may fail the test with `IOException`.

Create file **`SelectorCallbackTests.java`**:

```java
import java.io.IOException;
import java.io.UncheckedIOException;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.nio.ByteBuffer;
import java.nio.channels.ClosedSelectorException;
import java.nio.channels.Pipe;
import java.nio.channels.SelectionKey;
import java.nio.channels.Selector;
import java.nio.channels.ServerSocketChannel;
import java.nio.channels.SocketChannel;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicInteger;

public class SelectorCallbackTests {
    private static void check(boolean value, String message) {
        if (!value) throw new AssertionError(message);
    }

    private static void wakeupTest() throws Exception {
        try (Selector selector = Selector.open()) {
            selector.wakeup();
            int before = selector.select(key -> {
                throw new AssertionError("No key expected");
            }, 2000);
            check(before == 0, "prearmed wakeup");
            System.out.println("wakeup before select: count=" + before);

            ExecutorService pool = Executors.newSingleThreadExecutor();
            try {
                CountDownLatch started = new CountDownLatch(1);
                Future<Integer> pending = pool.submit(() -> {
                    started.countDown();
                    return selector.select(key -> {
                        throw new AssertionError("No key expected");
                    }, 5000);
                });
                check(started.await(3, TimeUnit.SECONDS), "worker not started");
                selector.wakeup();
                int result = pending.get(3, TimeUnit.SECONDS);
                check(result == 0, "wakeup count");
                System.out.println("wakeup waiting select: count=" + result);
            } finally {
                selector.wakeup();
                pool.shutdownNow();
                check(pool.awaitTermination(3, TimeUnit.SECONDS), "worker shutdown");
            }
        }
    }

    private static void cancelBeforeSelectTest() throws Exception {
        Pipe pipe = Pipe.open();
        try (Selector selector = Selector.open();
             Pipe.SourceChannel source = pipe.source();
             Pipe.SinkChannel sink = pipe.sink()) {
            source.configureBlocking(false);
            SelectionKey key = source.register(selector, SelectionKey.OP_READ);
            key.cancel();
            check(!key.isValid(), "cancel invalidates immediately");
            AtomicInteger callbacks = new AtomicInteger();
            selector.selectNow(k -> callbacks.incrementAndGet());
            check(callbacks.get() == 0, "cancelled key should not be selected");
            check(!selector.keys().contains(key),
                    "cancelled key should be removed after select");
            System.out.println(
                    "cancel before select: invalid=true, removed=true, callbacks=0");
        }
    }

    private static void cancelInsideCallbackTest() throws Exception {
        Pipe pipe = Pipe.open();
        try (Selector selector = Selector.open();
             Pipe.SourceChannel source = pipe.source();
             Pipe.SinkChannel sink = pipe.sink()) {
            source.configureBlocking(false);
            SelectionKey key = source.register(selector, SelectionKey.OP_READ);
            sink.write(ByteBuffer.wrap(new byte[] {42}));
            AtomicInteger callbacks = new AtomicInteger();
            int consumed = selector.selectNow(k -> {
                if (!k.isValid()) return;
                try {
                    int n = ((Pipe.SourceChannel) k.channel())
                            .read(ByteBuffer.allocate(1));
                    check(n == 1, "expected exactly one byte");
                    callbacks.incrementAndGet();
                    k.cancel();
                } catch (IOException ex) {
                    throw new UncheckedIOException(ex);
                }
            });
            check(consumed == 1 && callbacks.get() == 1, "callback delivery");
            check(!key.isValid(), "cancel inside callback");
            selector.selectNow(k -> {
                throw new AssertionError("cancelled key delivered");
            });
            check(!selector.keys().contains(key), "eventually deregistered");
            System.out.println(
                    "cancel in callback: consumed=1, invalid=true, removed=true");
        }
    }

    private static void remoteCloseTest() throws Exception {
        try (Selector selector = Selector.open();
             ServerSocketChannel server = ServerSocketChannel.open()) {
            server.bind(new InetSocketAddress(InetAddress.getLoopbackAddress(), 0));
            try (SocketChannel client = SocketChannel.open(server.getLocalAddress());
                 SocketChannel peer = server.accept()) {
                client.configureBlocking(false);
                SelectionKey key = client.register(selector, SelectionKey.OP_READ);
                peer.close();
                AtomicBoolean eof = new AtomicBoolean();
                int selected = selector.select(k -> {
                    if (!k.isValid()) return;
                    try {
                        if (k.isReadable()) {
                            int n = ((SocketChannel) k.channel())
                                    .read(ByteBuffer.allocate(1));
                            if (n == -1) {
                                eof.set(true);
                                k.cancel();
                                k.channel().close();
                            }
                        }
                    } catch (IOException ex) {
                        throw new UncheckedIOException(ex);
                    }
                }, 5000);
                check(eof.get() && selected == 1, "peer EOF not delivered");
                check(!key.isValid() && !client.isOpen(),
                        "close and cancel after EOF");
                System.out.println(
                        "peer close: eof=true, selected=1, keyValid=false");
            }
        }
    }

    private static void localCloseTest() throws Exception {
        try (Selector selector = Selector.open();
             ServerSocketChannel server = ServerSocketChannel.open()) {
            server.bind(new InetSocketAddress(InetAddress.getLoopbackAddress(), 0));
            try (SocketChannel client = SocketChannel.open(server.getLocalAddress());
                 SocketChannel peer = server.accept()) {
                client.configureBlocking(false);
                SelectionKey key = client.register(selector, SelectionKey.OP_READ);
                client.close();
                check(!key.isValid(), "close invalidates");
                selector.selectNow(k -> {
                    throw new AssertionError("closed channel should not be delivered");
                });
                check(!selector.keys().contains(key), "removed on next select");
                System.out.println("local close: keyValid=false, removed=true");
            }
        }
    }

    private static void closedSelectorTest() throws Exception {
        Selector selector = Selector.open();
        selector.close();
        boolean rejected = false;
        try {
            selector.selectNow(k -> {});
        } catch (ClosedSelectorException ex) {
            rejected = true;
        }
        check(rejected, "closed selector rejection");
        System.out.println("closed selector: ClosedSelectorException");
    }

    public static void main(String[] args) throws Exception {
        wakeupTest();
        cancelBeforeSelectTest();
        cancelInsideCallbackTest();
        remoteCloseTest();
        localCloseTest();
        closedSelectorTest();
        System.out.println("ALL TESTS PASSED");
    }
}
```

Compile and run from the file's directory; `--release 11` verifies Java 11 compatibility even on newer JDKs:

```bash
javac --release 11 SelectorCallbackTests.java
java SelectorCallbackTests
```

**Verified output on a modern JDK, compiled with `--release 11`:**

```text
wakeup before select: count=0
wakeup waiting select: count=0
cancel before select: invalid=true, removed=true, callbacks=0
cancel in callback: consumed=1, invalid=true, removed=true
peer close: eof=true, selected=1, keyValid=false
local close: keyValid=false, removed=true
closed selector: ClosedSelectorException
ALL TESTS PASSED
```

The test code uses `check(...)` to throw `AssertionError` on mismatch, so `"PASSED"` appears only if **all** test cases satisfy every assertion. In environments restricting loopback networking or with severely slow thread scheduling, tests may fail due to environmental limits rather than a `Selector` logic bug; timeouts act as **safety bounds**, not millisecond response guarantees.

## 7. Explaining the test cases and avoiding flaky tests

### Case A — `wakeup` before and during select

No channels are registered, so both selects return `0`. After `wakeup()`, no callback needs to run when no data is ready. It can be called from another thread without using `Thread.sleep` to try to time the exact moment.

In `finally`, `selector.wakeup()` is called once more to ensure the worker can be unblocked if the test exits abnormally, followed by `shutdownNow()` and `awaitTermination(...)`. `Selector` is closed with `try`-with-resources.

### Case B — cancel before select

`cancel()` sets `isValid() == false` immediately, then `selectNow(action)` processes the cancelled-key set and removes the key from `selector.keys()`. Because nothing was written to the channel, the callback has no data to handle.

### Case C — cancel inside callback

`Pipe.SinkChannel` writes byte `42`. `SourceChannel` is registered with `OP_READ` in non-blocking mode. The callback receives the read event, reads one byte, and cancels the key. After the subsequent selection pass, the key is no longer in `keys()`. Monitoring one key and one read operation makes the outcome easy to observe.

### Case D — peer closes connection

The loopback server accepts the connection and then `peer.close()` runs. The client monitors `OP_READ`; the callback reads `-1` (EOF), sets the flag, cancels the key, and closes `client`. The key becomes invalid **because the application handled EOF and closed the channel**, not merely because the peer closed one side of the connection.

### Case E — local close

`client.close()` is called on the registered channel. `SelectionKey` immediately becomes invalid, and `selectNow(action)` processes deregistration; no callback is expected for a key invalidated before selection.

### Case F — closed Selector

After `selector.close()`, `selectNow(action)` throws `ClosedSelectorException`. Closing the selector also wakes any waiting selection and invalidates associated keys; never attempt to reuse a closed selector object.

**Note on determinism:** these cases avoid creating accidental races between cancelling a key and invoking callbacks. In real applications, a `SelectionKey` may be cancelled right as the selector selects, and the callback **may** be called with an invalid key; Javadoc describes this as implementation-dependent behavior. Do not force every JVM/OS to deliver identical callback ordering in complex race tests.

## 8. Designing safe callbacks in real applications

A reasonable handling pattern with `SocketChannel`:

```java
// Snippet inside event loop; requires importing NIO classes and IOException.
selector.select(key -> {
    if (!key.isValid()) return;

    try {
        if (key.isReadable()) {
            SocketChannel channel = (SocketChannel) key.channel();
            ByteBuffer buffer = ByteBuffer.allocate(4096);
            int n = channel.read(buffer);

            if (n == -1) {
                key.cancel();
                channel.close();
            } else if (n > 0) {
                buffer.flip();
                // Pass data to the application's processor.
            }
        }
    } catch (java.nio.channels.CancelledKeyException ignored) {
        // Key may have been cancelled concurrently between isValid and isReadable.
    } catch (IOException e) {
        key.cancel();
        try {
            key.channel().close();
        } catch (IOException closeError) {
            e.addSuppressed(closeError);
        }
        throw new UncheckedIOException(e);
    }
});
```

This is an **illustrative snippet**, not a complete server application: production code must also manage buffers, protocol framing, write channels, backpressure, and error reporting strategies. If a callback throws an exception, it propagates to the caller of `select(...)`; decide whether to handle errors **inside the callback or in the event loop**, avoiding unintended termination of the entire loop.

Key principles:

1. **Check `key.isValid()`** before accessing `readyOps`/`interestOps`. Still account for races after checking.
2. **Ensure channels are non-blocking** before registering: `channel.configureBlocking(false)`. Registering a blocking channel throws `IllegalBlockingModeException`.
3. **Never call `select` recursively on the same selector inside a callback**. Offload heavy or blocking tasks outside the callback using proper coordination.
4. **When changing `interestOps` from another thread**, call `wakeup()` so the loop notices the update promptly. `interestOps` updates made mid-selection are only guaranteed to affect the next selection pass.
5. **When cancelling keys or closing channels from another thread**, call `wakeup()` if the loop must exit waiting immediately; cancel/close itself is not guaranteed to act as a wakeup.
6. **When closing the selector**, stop the loop and do not reuse that selector. `ClosedSelectorException` signals lifecycle state, distinct from a single connection's data error.
7. **Do not rely on callback counts**; a callback may be called multiple times for the same key in one pass or receive an invalid key under concurrent changes, depending on implementation.

## 9. Common errors and troubleshooting

| Symptom | Possible cause | Check / fix |
| --- | --- | --- |
| `select(...)` keeps waiting after `cancel()` from another thread | Cancelling a key does not wake the selector | Call `selector.wakeup()` so event loop processes promptly |
| Callback does not run after `wakeup()` | No ready keys; wakeup only wakes selection | Check select return count and readiness conditions |
| `CancelledKeyException` on `isReadable()` | Key cancelled or channel closed before accessing readyOps | Check `isValid()`, handle races and lifecycle |
| `ClosedSelectorException` after `close()` | Calling selection methods on a closed selector | Stop the loop and open a new selector if needed |
| Peer TCP disconnect undetected | Checking readiness only, never reading to detect EOF | For `OP_READ`, read and handle `n == -1`; catch `IOException` |
| Callback fires endlessly after EOF | Channel/key not closed or cancelled on EOF | Call `key.cancel()` and `channel.close()` per app policy |
| `IllegalBlockingModeException` on register | Channel not set to non-blocking | Call `configureBlocking(false)` before `register` |
| Flaky tests | Relying on `Thread.sleep`, callback order, or OS socket timing | Use latches/futures, timeouts, loopback, and contract assertions |
| Test asserts callback count equals distinct keys | `select(Consumer)` may invoke action multiple times on one key | Distinguish callback count from returned distinct key count |
| Loop uses high CPU or hangs | Failing to handle timeout/wakeup/EOF/cancel and I/O errors | Define clear exit conditions and lifecycle control |

## 10. Self-check questions

**Question 1.** `selector.wakeup()` is called with no ready channels. Must the callback run?  
**Answer:** No. `wakeup` only affects the selection wait; the return value can be `0`.

**Question 2.** Immediately after `key.cancel()`, what is `key.isValid()`? Is the key guaranteed gone from `selector.keys()` right away?  
**Answer:** `false` immediately; deregistration takes place during a subsequent selection pass.

**Question 3.** Why can `if (key.isValid()) key.isReadable()` still throw `CancelledKeyException`?  
**Answer:** Another thread may cancel the key **between the two calls**; the check does not lock overall state.

**Question 4.** A socket reports read readiness, yet `read(buffer)` returns `-1`. What does that mean?  
**Answer:** EOF / the read stream reached end-of-stream; the application should close the connection and cancel interest if appropriate.

**Question 5.** How does `selector.close()` differ from `socketChannel.close()`?  
**Answer:** Closing the selector renders the entire selector unusable and invalidates associated keys; closing an individual channel cancels only that channel's registrations, without closing the selector.

**Question 6.** Should you call `selector.select(...)` again directly **inside** a `select(...)` callback on the same selector?  
**Answer:** No. Reentrant behavior is not generally specified; it can cause deadlocks or implementation-dependent behavior.

**Question 7.** After cancelling a key from another thread, what must you call to wake a waiting event loop so it updates promptly?  
**Answer:** `selector.wakeup()`.

## 11. Summary

For **Selector callbacks in Java 11+**, test each case explicitly:

- **`wakeup()`:** wakes a waiting `select` or the next one, **creates no false readiness**, and does not guarantee callbacks run.
- **`SelectionKey.cancel()`:** invalidates the key **immediately**; registration is removed on **the next select pass**. Across threads, use `wakeup()` when prompt response is needed.
- **Peer close:** a reading channel may yield `read() == -1` or an I/O error; detecting and closing/cancelling **is the application's decision**, never equate peer close automatically with an invalid key.
- **Local channel close:** invalidates the key; the next selection completes deregistration.
- **`Selector.close()`:** invalidates the selector and remaining keys; further `select` calls throw `ClosedSelectorException`.

A solid test suite relies on **loopback, latches/futures, timeouts, and contract-based assertions** instead of assuming thread scheduling or callback order.

### Official documentation (still-supported APIs)

- [Java SE 11 — Selector: select(Consumer), selectNow(Consumer), wakeup, and close](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/channels/Selector.html)
- [Java SE 25 — Selector, callback behavior, and synchronization](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/channels/Selector.html)
- [Java SE 11 — SelectionKey: cancel, isValid, and CancelledKeyException](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/channels/SelectionKey.html)
- [Java SE 11 — SocketChannel.read: reading EOF as -1](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/channels/SocketChannel.html)
- [Java SE 11 — Pipe and Pipe.SourceChannel](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/channels/Pipe.html)