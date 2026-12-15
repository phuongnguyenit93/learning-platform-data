# `SelectionKey.interestOpsOr(int)`: enabling interest atomically inside Selector callbacks (Java 11)

## Learning objectives

In Java NIO, applications often have **one thread running the `Selector` event loop** while other threads produce outbound data. When we need to start monitoring an additional event type on an already registered channel, we must **enable the new interest bit without accidentally erasing bits already being monitored**. Java 11 adds `SelectionKey.interestOpsOr(int)` to handle this exact scenario.

After this lesson, you will be able to:

1. Explain the **`SelectableChannel` → `Selector` → `SelectionKey`** relationship and distinguish `interestOps` from `readyOps`.
2. Read the exact contract of `interestOpsOr(int)`: bitwise OR, atomicity, return value, valid bit restrictions, and exceptions.
3. Enable one or more operation bits from a callback or from another thread; understand when the selector observes the change.
4. Combine `interestOpsOr` with `interestOpsAnd` to toggle `OP_READ` and `OP_WRITE` based on I/O state.
5. Use Java 11's `Selector.select(Consumer<SelectionKey>)`, handle callbacks safely, and know when `Selector.wakeup()` must be called.
6. Test behavior with a standalone Java program using `Pipe`, covering OR, AND, callbacks, unsupported bits, and cancelled keys.

`interestOpsOr` is marked **Since: 11** in Javadoc; this API still exists in modern Java specifications and is not a deprecated mechanism.

## 1. Context: which bits does a SelectionKey hold?

### 1.1. Registering a channel with a selector

When registering a `SelectableChannel` configured as non-blocking with a `Selector`, Java returns a `SelectionKey`. The key represents **the registration relationship between a channel and a selector**; a channel can be registered with different selectors, and each registration has its own key.

~~~java
// Illustrative snippet: selector and channel must be created, closed, and handle IOException.
channel.configureBlocking(false);
SelectionKey key = channel.register(selector, SelectionKey.OP_READ);
~~~

A key has two bit sets to distinguish:

- **Interest set (`key.interestOps()`):** the readiness categories the application wants the selector to monitor on the next selection pass.
- **Ready set (`key.readyOps()`):** the readiness categories the selector detected during a selection pass. This is a hint to attempt I/O, **not a guarantee** that an I/O call will definitely not block in every situation.

Javadoc defines the standard bits:

| Bit | Meaning | Channel examples |
| --- | --- | --- |
| `SelectionKey.OP_ACCEPT` | A connection is ready to be accepted. | `ServerSocketChannel` |
| `SelectionKey.OP_CONNECT` | Asynchronous connection is ready to finish or has errored. | `SocketChannel` |
| `SelectionKey.OP_READ` | Ready to attempt reading, read-side EOF/close, or error to handle. | `SocketChannel`, `Pipe.SourceChannel` |
| `SelectionKey.OP_WRITE` | Ready to attempt writing, or close/error condition to handle. | `SocketChannel`, `Pipe.SinkChannel` |

Not every channel supports every bit. Use `channel.validOps()` to obtain the valid bit mask for **that specific channel**. For example, `Pipe.SourceChannel` only supports `OP_READ`: registering or enabling `OP_WRITE` on a source channel is invalid.

Code may **be interested in reading** while **no data is yet available to read**. In that state, `key.interestOps()` contains `OP_READ` while `key.readyOps()` does not necessarily contain that bit. Only after a `select...` operation should `key.isReadable()`/`readyOps()` be treated as readiness info for that selection.

### 1.2. Why change interest during execution?

Suppose a `SocketChannel` initially needs to read a request from a client:

~~~java
key.interestOps(SelectionKey.OP_READ);
~~~

Later the handler has outbound data and wants to **also enable `OP_WRITE` while keeping `OP_READ`**. Once sending finishes, it needs to **turn off only `OP_WRITE`** without losing `OP_READ`.

Enabling a bit via manual read-modify-write:

~~~java
// Prone to lost updates if multiple threads modify the interest set concurrently.
key.interestOps(key.interestOps() | SelectionKey.OP_WRITE);
~~~

This statement reads, computes OR, and writes the new set. If another thread modifies the interest set between the read and write steps, the final result can overwrite that change. **`interestOpsOr` directly solves the OR update on the interest set**.

## 2. Exact contract of `SelectionKey.interestOpsOr(int)`

API signature:

~~~java
public int interestOpsOr(int ops)
~~~

**Since: 11.** Mathematical meaning at the atomic update point:

~~~text
previous = interestSetBeforeUpdate
interestSetAfterUpdate = previous | ops
return previous
~~~

In Java, `|` is **bitwise OR**. Any bit set in either operand is set in the result; existing enabled bits in the interest set are preserved.

Logical example:

~~~text
Before: OP_READ
Input:  OP_WRITE
After:  OP_READ | OP_WRITE
Return value: OP_READ
~~~

Three points to remember:

- `interestOpsOr` **returns an `int` equal to the previous interest set**, **not** the new mask, a boolean, or the `SelectionKey` itself. To inspect the new value, call `key.interestOps()` after updating.
- Calling it again with an already enabled bit is **idempotent on the mask state**: `OP_READ | OP_READ = OP_READ`. The return value is still the mask prior to each call.
- Atomicity is guaranteed with respect to **concurrent `interestOpsOr` or `interestOpsAnd` calls on the same key**. That does not turn arbitrary sequences involving `interestOps()`, `interestOps(int)`, or application state updates into an atomic transaction.

### 2.1. Comparing interest-modifying APIs

| Method | Operation | Return value | Use case |
| --- | --- | --- | --- |
| `key.interestOps()` | Reads current interest mask. | Current `int` mask. | Inspection / tracing. |
| `key.interestOps(mask)` | **Replaces the entire** interest set with `mask`. | Current `SelectionKey`. | Setting a known complete state when update ownership is controlled. |
| `key.interestOpsOr(bits)` | **Enables additional** bits: `old | bits`. | **Previous** `int` mask. | Adding `OP_WRITE` when new outbound data arrives. |
| `key.interestOpsAnd(mask)` | **Keeps intersecting bits**: `old & mask`. | **Previous** `int` mask. | Disabling `OP_WRITE` with `~OP_WRITE` after flushing data. |

Example cycling masks on a socket connection where both `OP_READ` and `OP_WRITE` are valid:

~~~java
int previous = key.interestOpsOr(SelectionKey.OP_WRITE);
int now = key.interestOps();

key.interestOpsAnd(~SelectionKey.OP_WRITE); // disable only OP_WRITE
~~~

This is an **illustrative method snippet**, assuming `key` is a valid key for a `SocketChannel`. `~` is bitwise NOT; `~OP_WRITE` has many bits set to 1, yet passing it to `interestOpsAnd` is permitted to **clear a single bit** without adding other bits.

**Do not** replace the bit-clearing line with `key.interestOpsOr(~OP_WRITE)`: ORing with an inverted mask may contain bits unsupported by the channel and throw `IllegalArgumentException`, and OR cannot turn bits off anyway.

### 2.2. Checking which bits may be enabled

Before enabling a new bit, know what the channel supports:

~~~java
int valid = key.channel().validOps();
int toEnable = SelectionKey.OP_WRITE;
boolean supported = (toEnable & ~valid) == 0;
~~~

This snippet is only a **mask check** and does not prove the channel is open or the key is still valid at update time. `interestOpsOr(int)` enforces validation itself; if `ops` contains any bit outside `channel().validOps()`, it throws `IllegalArgumentException`. If the key was cancelled, it can throw `CancelledKeyException`.

For example: `Pipe.SourceChannel` supports `OP_READ`, not `OP_WRITE`. Hence `sourceKey.interestOpsOr(OP_WRITE)` is an error case you can test without needing a network connection.

### 2.3. `interestOpsOr(0)` and checking the current mask

ORing with 0 enables no new bits:

~~~java
int previous = key.interestOpsOr(0);
int current = key.interestOps();
~~~

If no other thread modifies the key between the two calls, `previous == current`. In concurrent environments, **do not** treat comparing two separate calls as an absolute consistency guarantee: another thread could update the mask before `interestOps()` reads it.

## 3. Relationship with Java 11 Selector callbacks

### 3.1. Receiving events via Consumer

Java 11 provides the method:

~~~java
public int select(Consumer<SelectionKey> action, long timeout)
        throws IOException
~~~

It waits for channels to become ready or until the timeout expires, then invokes the callback for each detected channel's `SelectionKey`. Positive `timeout` is the approximate maximum wait in milliseconds per contract (no hard real-time guarantee); `timeout == 0` means wait indefinitely. The return value is **the number of distinct keys handled**, which may be 0.

Example callback checking `readyOps` and adjusting `interestOps`:

~~~java
selector.select(key -> {
    if (!key.isValid()) {
        return;
    }
    if (key.isReadable()) {
        // Read from key's channel; handle IOException here.
        // When intentionally pausing read monitoring:
        key.interestOpsAnd(~SelectionKey.OP_READ);
    }
}, 1_000);
~~~

This is an **illustrative callback snippet**, not a standalone program; real I/O code must handle channels, buffers, EOF, and exceptions per protocol.

The callback **may be invoked multiple times with the same key during one selection**, each time with a different ready-operations subset if the channel is ready for multiple operation categories. Check `key.isReadable()`, `key.isWritable()`, etc. before handling each category. `isReadable()` reads the **ready set**, rather than merely checking whether you enabled `OP_READ` in the interest set.

The `Selector.select(Consumer, long)` documentation also states:

- The callback is invoked while synchronized on the selector and selected-key set. **Do not make nested `select` calls on the same selector inside the callback**; reentrant behavior is unspecified and risks deadlock.
- The callback is allowed to cancel keys, close channels, or modify the interest set. However, if a key is cancelled or has its interest modified before the action runs, the implementation may still invoke the action with an invalid key; check `key.isValid()` appropriately.
- Do not stall inside the callback or perform uncontrolled blocking tasks, as this delays handling other channels. For network I/O, channels must be configured as **non-blocking**.
- The callback API handles keys via the supplied action. Do not arbitrarily assume `selectedKeys()` is always empty across all implementations: the Javadoc for the default implementation allows selected-key set state to vary by implementation.

### 3.2. When do interest changes inside a callback take effect?

The Javadoc for `SelectionKey.interestOpsOr` and `Selector` specifies: if interest is updated while a **selection operation is in progress**, the update **does not affect that operation**. The new interest value will be observed on **the next selection operation**.

Therefore:

~~~java
selector.select(key -> {
    if (key.isReadable()) {
        // Handle one read-ready event.
        key.interestOpsAnd(~SelectionKey.OP_READ);
        // Do not assume readyOps() immediately becomes 0.
    }
}, 1_000);
~~~

Disabling `OP_READ` here changes **the future interest set**, rather than erasing the ready event history that triggered this callback. Modifying `interestOps` is also **not** a direct command to "perform read/write", "send data", or "cancel the key". The channel stays registered until the key is cancelled or the underlying resource is closed.

## 4. Another thread enabling interest: considering `wakeup()`

In an asynchronous server, a producer thread may enqueue new outbound data while the event-loop thread is blocked in `selector.select()`. For a valid `SocketChannel` supporting `OP_WRITE`, the producer can **enable write monitoring**:

~~~java
// Illustrative snippet in producer: key is a SocketChannel registration.
pendingOutboundQueue.add(buffer); // Queue must have proper synchronization.
try {
    key.interestOpsOr(SelectionKey.OP_WRITE);
    key.selector().wakeup();
} catch (CancelledKeyException ignored) {
    // Connection closed: handle/discard pending data per application policy.
}
~~~

Why call `wakeup()`? Enabling an interest bit does not mean a blocked selection will automatically wake up right away to examine the new bit. `Selector.wakeup()` causes a waiting selection operation (or the next waiting one in certain cases) to return early so the event loop can re-evaluate. **`wakeup()` does not itself invoke callbacks and does not guarantee a new write event**; the event-loop thread must still run subsequent `select` passes.

This snippet only illustrates **enabling interest + waking the selector**. The outbound queue must have proper synchronization, write ordering, and connection state management. Atomicity of `interestOpsOr` **does not replace** queue guarantees, does not solve races between adding and draining buffers, and does not decide channel ownership. In practice, standardize consistently whether the event loop or producer threads mutate the mask and output state.

### 4.1. Why not leave `OP_WRITE` enabled permanently?

For a connected socket, writability is frequently ready. If `OP_WRITE` stays enabled even when **there is no data to send**, the event loop can continuously receive writable events and burn CPU uselessly.

Common pattern:

1. When a producer adds outbound data, **enable `OP_WRITE`** via `interestOpsOr(OP_WRITE)` and `wakeup()` if updated from another thread.
2. When the key is writable, the event loop tries writing from the queue with non-blocking `SocketChannel.write(ByteBuffer)`; a single write may write **fewer** bytes than pending.
3. If bytes remain in the buffer, **keep `OP_WRITE`** and try writing again on the next event.
4. When no pending data remains **and synchronization with the producer is handled**, **clear only `OP_WRITE`** via `interestOpsAnd(~OP_WRITE)` to avoid a busy loop.

Do not close a channel or cancel a key merely because one `write` returns 0: on non-blocking channels, making zero write progress can be normal. Distinguish closed or broken connections according to the API and protocol.

### 4.2. Illustrative handler code example

~~~java
// Placed inside a class managing a valid SocketChannel.
// pending is a ByteBuffer loaded with outbound data, in read mode.
void onWritable(SelectionKey key, ByteBuffer pending) throws IOException {
    SocketChannel channel = (SocketChannel) key.channel();
    channel.write(pending);
    if (!pending.hasRemaining()) {
        key.interestOpsAnd(~SelectionKey.OP_WRITE);
    }
}
~~~

This is an **illustrative method**, lacking full queue handling, synchronization, channel lifecycle, or EOF logic. Use it only when mechanisms ensure all pending buffers are drained and races with another thread adding data are avoided. In an event loop owned by one thread, adding/removing interest and queue management can be consolidated onto that thread to control ordering.

## 5. Runnable example: Pipe + SelectionKey + callback

The following program **needs no network**, using `Pipe.SourceChannel` (which supports only `OP_READ`) as the registered channel and `Pipe.SinkChannel` to send two bytes. This lets us test OR, AND, real callbacks, unsupported-bit errors, and cancelled keys.

Create file **InterestOpsOrDemo.java**:

~~~java
import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.ByteBuffer;
import java.nio.channels.CancelledKeyException;
import java.nio.channels.Pipe;
import java.nio.channels.SelectionKey;
import java.nio.channels.Selector;
import java.util.concurrent.atomic.AtomicInteger;

public class InterestOpsOrDemo {
    private static void check(boolean condition, String label) {
        if (!condition) throw new AssertionError(label);
    }

    public static void main(String[] args) throws IOException {
        Pipe pipe = Pipe.open();
        try (Selector selector = Selector.open();
             Pipe.SourceChannel source = pipe.source();
             Pipe.SinkChannel sink = pipe.sink()) {
            source.configureBlocking(false);
            SelectionKey key = source.register(selector, 0);

            int old = key.interestOpsOr(SelectionKey.OP_READ);
            check(old == 0 && key.interestOps() == SelectionKey.OP_READ,
                    "OR must enable OP_READ and return the previous set");
            int again = key.interestOpsOr(SelectionKey.OP_READ);
            check(again == SelectionKey.OP_READ,
                    "OR with an existing bit is idempotent");
            System.out.println("PASS OR returns previous set");

            boolean invalidRejected = false;
            try {
                key.interestOpsOr(SelectionKey.OP_WRITE);
            } catch (IllegalArgumentException expected) {
                invalidRejected = true;
            }
            check(invalidRejected, "source channel cannot select OP_WRITE");
            System.out.println("PASS invalid operation rejected");

            int beforeClear = key.interestOpsAnd(~SelectionKey.OP_READ);
            check(beforeClear == SelectionKey.OP_READ && key.interestOps() == 0,
                    "AND must clear only OP_READ");
            System.out.println("PASS AND clears a bit");

            key.interestOpsOr(SelectionKey.OP_READ);
            ByteBuffer output = ByteBuffer.wrap(new byte[] {65, 66});
            while (output.hasRemaining()) sink.write(output);

            AtomicInteger callbackCalls = new AtomicInteger();
            AtomicInteger byteCount = new AtomicInteger();
            int selected = selector.select(readyKey -> {
                if (!readyKey.isValid() || !readyKey.isReadable()) return;
                try {
                    ByteBuffer input = ByteBuffer.allocate(8);
                    int read = ((Pipe.SourceChannel) readyKey.channel()).read(input);
                    byteCount.set(read);
                    readyKey.interestOpsAnd(~SelectionKey.OP_READ);
                    callbackCalls.incrementAndGet();
                } catch (IOException e) {
                    throw new UncheckedIOException(e);
                }
            }, 1000);
            check(selected == 1 && callbackCalls.get() == 1 && byteCount.get() == 2,
                    "selector callback must consume two bytes");
            check(key.interestOps() == 0, "callback must disarm OP_READ");
            System.out.println("PASS select callback consumes data");

            key.cancel();
            boolean cancelledRejected = false;
            try {
                key.interestOpsOr(SelectionKey.OP_READ);
            } catch (CancelledKeyException expected) {
                cancelledRejected = true;
            }
            check(cancelledRejected, "cancelled key must reject interestOpsOr");
            System.out.println("PASS cancelled key rejected");
            System.out.println("ALL INTEREST OPS TESTS PASSED");
        }
    }
}
~~~

Run on **JDK 11 or a newer JDK supporting target 11**:

~~~bash
javac --release 11 -encoding UTF-8 InterestOpsOrDemo.java
java InterestOpsOrDemo
~~~

Exact output on success:

~~~text
PASS OR returns previous set
PASS invalid operation rejected
PASS AND clears a bit
PASS select callback consumes data
PASS cancelled key rejected
ALL INTEREST OPS TESTS PASSED
~~~

Step-by-step analysis:

1. Non-blocking source channel registers with interest set `0`. `interestOpsOr(OP_READ)` returns `0` and enables `OP_READ`.
2. Calling OR with `OP_READ` again leaves the mask unchanged and returns the previous mask `OP_READ`.
3. Attempting to enable `OP_WRITE` on `Pipe.SourceChannel` throws `IllegalArgumentException` because `validOps()` does not contain that bit.
4. `interestOpsAnd(~OP_READ)` returns the previous mask `OP_READ`, then sets the interest set to `0`.
5. `OP_READ` is re-enabled; the sink writes two ASCII bytes `A`, `B` into the pipe. `Selector.select(action, 1000)` observes readiness and invokes the callback. The callback reads both bytes and disables `OP_READ` for subsequent selections.
6. `key.cancel()` invalidates the key. The subsequent `interestOpsOr(OP_READ)` call must throw `CancelledKeyException`.

In this example, only one source channel is registered for `OP_READ` and bytes are written before calling `select`, so the callback is expected to run once. That is **not** a claim that `select(Consumer)` across all channel sets invokes the callback only once per key. The program uses `check` throwing `AssertionError`, so assertions are not disabled when `-ea` is omitted.

`AtomicInteger` here captures results from the lambda in a mutable holder; the program executes the callback on the thread calling `select`. It does **not** imply callbacks run automatically on a new thread: `Selector.select(Consumer)` is a synchronous call on the selecting thread.

## 6. Common mistakes and fixes

| Mistake | Symptom | Fix |
| --- | --- | --- |
| Assuming `interestOpsOr` returns the new mask. | Logic checks the wrong value after enabling a bit. | Remember **return = previous interest set**; call `key.interestOps()` to inspect the current mask. |
| Using `interestOps(int)` to add a bit by passing only `OP_WRITE`. | Accidentally clears already-enabled `OP_READ`. | Use `interestOpsOr(OP_WRITE)` when adding a bit. |
| Using `interestOps(key.interestOps() | bit)` across threads. | Can overwrite another thread's update. | Use `interestOpsOr`/`interestOpsAnd` for bit operations; define clear ownership. |
| Using `interestOpsOr(~OP_WRITE)` to "clear" the write bit. | May throw `IllegalArgumentException` and is the wrong operation. | Use `interestOpsAnd(~OP_WRITE)`. |
| Enabling `OP_WRITE` on `Pipe.SourceChannel`. | `IllegalArgumentException`. | Check `channel.validOps()`; `SourceChannel` only supports reading. |
| Confusing `interestOps()` with `readyOps()`. | Performing I/O without matching readiness or misreading callbacks. | Use interest to register demand; inside callbacks check `isReadable/isWritable` before I/O. |
| Assuming interest updates immediately affect the running `select`. | New event does not appear in the same callback/selection pass. | New value takes effect on **the next selection operation**. |
| Enabling interest from a producer without waking a blocked selector. | Event loop keeps waiting under old interest. | When needed, call `selector.wakeup()` after updating and let the event loop select again. |
| Leaving `OP_WRITE` enabled when outbound queue is empty. | Repeated writable readiness events burning CPU. | Enable only when data awaits sending; disable after draining and synchronizing with producer. |
| Treating atomic OR as a full thread-safe protocol. | Races with queue, callback, or key cancellation. | Define state-owning thread, synchronize queue, and handle `CancelledKeyException`. |
| Calling nested `select` from callback on same selector. | Unspecified behavior, possible deadlock. | Keep callback short and let the event loop run the next `select`. |
| Not handling cancelled keys / closed channels. | `CancelledKeyException` or I/O errors. | Manage lifecycle; check `isValid` when needed and handle exceptions/races. |

## 7. How to test in real projects

The example above verifies **the API contract** with a single channel. For systems using `SocketChannel` and producer threads, add tests for:

- **No lost mask bits:** after enabling `OP_WRITE`, previously enabled bits remain; after `interestOpsAnd(~OP_WRITE)`, other bits are not cleared.
- **Channel/bit validity:** test one bit included in `validOps` and one bit outside `validOps`.
- **Producer + event-loop threads:** producer enqueues buffers, enables `OP_WRITE`, calls `wakeup`; event loop drains data and disables `OP_WRITE` only when queue is truly empty. Run repeatedly to expose races rather than treating a single pass as proof for all thread schedules.
- **Partial writes:** on non-blocking `SocketChannel`, test cases where `write(ByteBuffer)` writes fewer bytes or returns 0; do not lose buffer position or disable `OP_WRITE` prematurely.
- **Concurrent connection close:** a producer may enable interest right as the event loop cancels the key; handle `CancelledKeyException` and release buffers per app rules.
- **Event loop load:** when no output is pending, `OP_WRITE` must not cause a CPU busy loop; measure callback/selection counts in tests or live metrics.

Do not write a test claiming to "absolutely prove atomicity" with a single two-thread run: **atomicity is guaranteed by the Javadoc contract**; multi-threaded tests uncover integration bugs across queues, wakeup, and lifecycles, but cannot exhaustively simulate all thread schedules.

### Self-assessment questions

**1.** Current interest set is `OP_READ`. What does `key.interestOpsOr(OP_WRITE)` return, and what is the new mask?

**Answer:** Returns **`OP_READ`**, and the new mask is **`OP_READ | OP_WRITE`**, assuming the channel supports both bits and the key is valid.

**2.** Once outbound buffers are flushed, why use `interestOpsAnd(~OP_WRITE)`?

**Answer:** To clear only write interest, avoiding continuous writable events while preserving other interests such as `OP_READ`.

**3.** Can you rely on `interestOpsOr(OP_WRITE)` from another thread immediately waking `Selector.select()`?

**Answer:** No. Changing interest does not promise to wake a blocked selection; to prompt the event loop, call `selector.wakeup()` and let the loop inspect the updated interest.

**4.** If a callback calls `key.interestOpsAnd(~OP_READ)`, does `key.isReadable()` inside the currently running callback immediately become `false`?

**Answer:** Do not infer that. `isReadable()` reads **the selection's ready set**, while `interestOpsAnd` updates **the interest set for future selection passes**.

**5.** Can `Pipe.SourceChannel` call `interestOpsOr(OP_WRITE)`?

**Answer:** No; that bit is invalid for a source channel and the method throws `IllegalArgumentException`.

**6.** Which calls is `interestOpsOr` guaranteed to be atomic with respect to?

**Answer:** Concurrent `interestOpsOr` or `interestOpsAnd` calls on **the same key**. Do not extrapolate this guarantee to arbitrary read-modify-write code or external queue state.

**7.** What happens if a key is cancelled between the producer checking `isValid()` and calling `interestOpsOr(...)`?

**Answer:** This is a normal race to account for. Even after checking `isValid()`, the update call can still throw `CancelledKeyException`; the application must handle it per connection lifecycle.

## 8. Completion checklist

- [ ] Can explain **interest set**, **ready set**, and `validOps()`.
- [ ] Uses `interestOpsOr(bits)` to **enable** bits and remembers **the return value is the previous mask**.
- [ ] Uses `interestOpsAnd(~bits)` to **disable** bits while preserving others.
- [ ] Knows when to call `selector.wakeup()` after updates from another thread.
- [ ] Knows interest updates inside callbacks **only affect subsequent selection operations**.
- [ ] Never calls reentrant selection on the same selector inside a callback.
- [ ] Creates valid keys using `configureBlocking(false)` and `register` before modifying interest.
- [ ] Successfully runs `InterestOpsOrDemo.java` with `javac --release 11`, passing all OR/AND/callback/invalid/cancelled cases.
- [ ] Defines queue synchronization and partial-write handling strategies when using `OP_WRITE` in production.

## Official documentation

- [Java SE 11 — SelectionKey: interestOpsOr, interestOpsAnd, interestOps, and readyOps](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/channels/SelectionKey.html)
- [Java SE 11 — Selector: select(Consumer), callbacks, concurrency, and wakeup](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/channels/Selector.html)
- [Java SE 11 — SelectableChannel: register and validOps](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/channels/SelectableChannel.html)
- [Java SE 11 — Pipe: SourceChannel and SinkChannel](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/channels/Pipe.html)
- [Java SE 11 — SocketChannel: non-blocking read/write](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/channels/SocketChannel.html)
- [Java SE 26 — SelectionKey (reference for API remaining supported in newer JDKs)](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/channels/SelectionKey.html)