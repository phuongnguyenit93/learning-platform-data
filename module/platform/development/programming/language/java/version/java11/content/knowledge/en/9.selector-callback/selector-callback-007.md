# `SelectionKey.interestOpsAnd` — updating the interest set with bitwise AND (Java 11)

When writing a non-blocking Java NIO application, `Selector` monitors which channels are ready to read, write, accept connections, or finish connecting. Each channel registered with a `Selector` has a `SelectionKey`, whose **interest set** records which event categories the application currently wants notifications for.

Since **Java 11**, **`SelectionKey.interestOpsAnd(int ops)`** lets you update the interest set using an **atomic bitwise AND**. A classic use case is **clearing interest in `OP_WRITE` when no outbound data remains queued**, preventing the selector loop from repeatedly reporting writability when the application has nothing to write. This API remains present and useful in modern JDKs; you do not need an outdated Java 11 runtime to apply this lesson.

## 1. Learning outcomes

After this lesson, you will be able to:

1. Distinguish `interestOps()`, `readyOps()`, and the `Selector`'s `selectedKeys()` set.
2. Explain `newInterest = oldInterest & mask` accurately and know that **the return value is the previous interest set**.
3. Use `interestOpsAnd(~SelectionKey.OP_WRITE)` to clear one flag without losing other flags.
4. Use `interestOpsOr(SelectionKey.OP_WRITE)` to re-enable a flag atomically.
5. Understand the limits of atomicity and the effect of modifying the interest set while a `select` call is running.
6. Handle `CancelledKeyException`, unsupported channel operations, `Selector.wakeup()`, and `OP_WRITE` busy loops.
7. Apply the method in modern NIO event processing models while knowing when additional application-state synchronization is needed.

## 2. Three concepts: interest set, ready set, and selected-key set

A `SelectionKey` links **one `SelectableChannel` to one `Selector`**. Two bit sets on the key serve distinct roles:

| Concept | Returned by / location | Meaning |
| --- | --- | --- |
| **Interest set** | `key.interestOps()` | Operations the program **wants the selector to monitor** on the next selection. Applications can modify this set. |
| **Ready set** | `key.readyOps()` | Operations the selector **detected as potentially performable** in a selection pass. Not a guarantee I/O will definitely succeed immediately. |
| **Selected-key set** | `selector.selectedKeys()` | Keys inserted or updated with readiness by selection calls; applications must manage removing keys when using APIs returning selected keys. |

For example, a `SocketChannel` can register interest in both reading and writing:

```java
SelectionKey key = channel.register(
        selector, SelectionKey.OP_READ | SelectionKey.OP_WRITE);
```

This is an **illustrative snippet** inside a method where `channel` is an open `SocketChannel` **already configured non-blocking**, and `selector` is a valid `Selector`. Upon registration, the interest set contains `OP_READ` and `OP_WRITE`; that does **not** mean the ready set immediately contains both flags.

Processing flow diagram:

```text
SelectableChannel (non-blocking)
            |
            | register(selector, interestOps)
            v
      SelectionKey
      interestOps = READ | WRITE
            |
            v
   Selector.select(...) / selectNow(...)
            |
            v
  readyOps: detected ready operations
            |
            v
   App handles I/O and adjusts interestOps
```

**Important:** calling `interestOpsAnd` only changes the **interest set**. It **does not directly clear `readyOps`**, does not cancel the key, does not deregister the channel from the selector, and does not remove a key already present in `selectedKeys()`. Stale ready bits can still be observed until updated by an appropriate selection pass.

## 3. API contract of `interestOpsAnd(int)`

Signature:

```java
public int interestOpsAnd(int ops)
```

Mathematical operation:

```text
oldInterest = key.interestOps()
newInterest = oldInterest & ops
key.interestOps() becomes newInterest
Return value of interestOpsAnd(ops) is oldInterest
```

The method performs an **atomic AND** with respect to concurrent `interestOpsAnd` and `interestOpsOr` calls on the same key. In Java 11, the default implementation synchronizes on the key when reading and updating the interest set.

- **Parameter `ops` is a bit mask**, not a single operation name.
- **The `int` return value** is the **bit set prior to the change**, not `SelectionKey` and not the new bit set.
- The method can only **preserve or clear bits**; bitwise AND **cannot add a `1` bit that was not already set**.
- If the key is cancelled, the method throws **`CancelledKeyException`**.
- Unlike `interestOps(int)` and `interestOpsOr(int)`, this method **does not throw `IllegalArgumentException` merely because the mask contains bits outside `channel.validOps()`**. This allows passing bitwise complements like `~SelectionKey.OP_WRITE`.
- When the change occurs while a selection operation is running, the **in-progress** selection is unaffected by the new interest set; the selector uses the new value starting from **the next selection operation**.

This contract applies since Java 11 and remains published in current Java SE documentation.

### Primary example: clearing one flag while keeping others

Suppose the current interest set is `OP_READ | OP_WRITE`:

```text
OP_READ  = 0001 (1)
OP_WRITE = 0100 (4)
old      = 0101 (5)
~WRITE   = ...1011 (bitwise negation of all bits of WRITE mask in int)
old & ~WRITE = 0001 (1)
```

The statement:

```java
int previous = key.interestOpsAnd(~SelectionKey.OP_WRITE);
```

produces:

- `previous` equals **5**: the bit set **before updating**.
- `key.interestOps()` equals **1**: `OP_READ` remains, `OP_WRITE` has been cleared.

You never compute `5` manually; the actual value depends on the current interest set.

**The `~` operator is crucial:**

| Expression | Meaning |
| --- | --- |
| `key.interestOpsAnd(~SelectionKey.OP_WRITE)` | **Clears** `OP_WRITE`, keeps all other bits. |
| `key.interestOpsAnd(~SelectionKey.OP_READ)` | **Clears** `OP_READ`, keeps all other bits. |
| `key.interestOpsAnd(SelectionKey.OP_READ)` | **Keeps only** `OP_READ` if already set; clears all other bits. |
| `key.interestOpsAnd(0)` | Clears **the entire interest set**; channel stays registered with no monitored operations. |
| `key.interestOpsAnd(~0)` | Keeps all bits unchanged (all-`1`s mask). |
| `key.interestOpsOr(SelectionKey.OP_WRITE)` | **Adds or keeps** `OP_WRITE` without clearing other bits. |

Calling `interestOpsAnd(SelectionKey.OP_WRITE)` **does not mean "stop monitoring writes"**: it keeps only the WRITE bit if present. This is a very common bit-mask misreading.

## 4. Operation flags and `validOps()`

Java NIO defines four primary flags in `SelectionKey`:

| Flag | Bit value | Purpose |
| --- | ---: | --- |
| `OP_READ` | `1` | Monitor readability or special read states such as EOF. |
| `OP_WRITE` | `4` | Monitor writability, including connection error conditions requiring handling. |
| `OP_CONNECT` | `8` | Monitor completion or failure of a non-blocking connect. |
| `OP_ACCEPT` | `16` | Monitor readiness to accept an incoming connection. |

Not every channel supports every flag. `channel.validOps()` publishes the valid flags for a channel type:

- `SocketChannel` supports `OP_CONNECT | OP_READ | OP_WRITE`.
- `ServerSocketChannel` supports `OP_ACCEPT`.
- `Pipe.SourceChannel` supports `OP_READ`.
- `Pipe.SinkChannel` supports `OP_WRITE`.

Thus, `interestOpsOr(SelectionKey.OP_WRITE)` on a `Pipe.SourceChannel` key throws `IllegalArgumentException` because that bit is unsupported. However, **`interestOpsAnd(~SelectionKey.OP_WRITE)` is still valid** on that key: the mask only preserves or clears **existing** bits; it does not add WRITE to the interest set.

Every channel must be placed in **non-blocking mode** before registering with a selector. Check `isOpen()`, `isValid()`, and manage cancellation/closing according to the application lifecycle.

## 5. Standalone program: observing bit masks and previous values

This example uses `Pipe.SourceChannel`, requiring no TCP ports or external servers. The goal is to test interest-set updates **before running selection**, keeping bit output completely deterministic.

Create file **`KeyMaskDemo.java`**:

```java
import java.nio.channels.CancelledKeyException;
import java.nio.channels.Pipe;
import java.nio.channels.SelectionKey;
import java.nio.channels.Selector;

public class KeyMaskDemo {
    public static void main(String[] args) throws Exception {
        Pipe pipe = Pipe.open();

        try (Selector selector = Selector.open();
             Pipe.SourceChannel source = pipe.source();
             Pipe.SinkChannel sink = pipe.sink()) {

            source.configureBlocking(false);
            SelectionKey key =
                    source.register(selector, SelectionKey.OP_READ);

            System.out.println("Source validOps: " + source.validOps());
            System.out.println("Initial interestOps: " + key.interestOps());

            int beforeClear =
                    key.interestOpsAnd(~SelectionKey.OP_READ);
            System.out.println("Before clearing READ: " + beforeClear);
            System.out.println("After clearing READ: " + key.interestOps());

            int beforeRestore =
                    key.interestOpsOr(SelectionKey.OP_READ);
            System.out.println("Before restoring READ: " + beforeRestore);
            System.out.println("After restoring READ: " + key.interestOps());

            key.interestOpsAnd(~SelectionKey.OP_WRITE);
            System.out.println("After ~WRITE mask: " + key.interestOps());

            key.interestOpsAnd(0);
            System.out.println("After clearing all: " + key.interestOps());

            key.cancel();
            System.out.println("Key valid after cancel: " + key.isValid());

            try {
                key.interestOpsAnd(~SelectionKey.OP_READ);
            } catch (CancelledKeyException expected) {
                System.out.println("CancelledKeyException: yes");
            }
        }
    }
}
```

Compile and run with a JDK supporting Java 11:

```sh
javac --release 11 -encoding UTF-8 KeyMaskDemo.java
java KeyMaskDemo
```

**Exact stdout:**

```text
Source validOps: 1
Initial interestOps: 1
Before clearing READ: 1
After clearing READ: 0
Before restoring READ: 0
After restoring READ: 1
After ~WRITE mask: 1
After clearing all: 0
Key valid after cancel: false
CancelledKeyException: yes
```

**Step-by-step explanation:**

1. `source.validOps() == 1` because `Pipe`'s source end supports only `OP_READ`.
2. `source.register(selector, OP_READ)` creates a new key with interest set `1`.
3. `interestOpsAnd(~OP_READ)` clears the READ bit; the method returns **1**, while the new `key.interestOps()` is **0**.
4. `interestOpsOr(OP_READ)` restores the READ bit; it returns **0**, while the new interest set is **1**.
5. `interestOpsAnd(~OP_WRITE)` does not throw `IllegalArgumentException` even though `SourceChannel` does not support WRITE; it simply keeps the existing READ bit.
6. `interestOpsAnd(0)` turns off all monitored operations **without cancelling registration**.
7. `key.cancel()` invalidates the key; calling `interestOpsAnd` afterward throws `CancelledKeyException`. `cancel()` and `interestOpsAnd(0)` are **two different actions**.

`Pipe.SinkChannel` is opened and closed alongside the source for complete resource cleanup even though the demo writes no data.

## 6. Selector callbacks: acting after receiving an event

Here "callback" refers to the action **supplied by the program** to handle ready keys; `SelectionKey` does not automatically invoke an application function whenever the interest set changes.

Java 11 provides `Selector.select(Consumer<SelectionKey>)`, `select(Consumer<SelectionKey>, long)`, and `selectNow(Consumer<SelectionKey>)`. They let you write event-handling logic as an **action/callback** without manually looping and removing elements from `selectedKeys()`. A callback can adjust the interest set via `interestOpsAnd`, though the effect on operation selection takes place on **the next selection pass**.

The next example uses a `Pipe` pre-loaded with one byte. Create **`SelectorActionDemo.java`**:

```java
import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.ByteBuffer;
import java.nio.channels.Pipe;
import java.nio.channels.SelectionKey;
import java.nio.channels.Selector;
import java.util.concurrent.atomic.AtomicInteger;

public class SelectorActionDemo {
    public static void main(String[] args) throws IOException {
        Pipe pipe = Pipe.open();

        try (Selector selector = Selector.open();
             Pipe.SourceChannel source = pipe.source();
             Pipe.SinkChannel sink = pipe.sink()) {

            source.configureBlocking(false);
            SelectionKey key =
                    source.register(selector, SelectionKey.OP_READ);

            ByteBuffer outbound = ByteBuffer.wrap(new byte[] {42});
            while (outbound.hasRemaining()) {
                sink.write(outbound);
            }

            AtomicInteger received = new AtomicInteger(-1);
            long deadlineNanos = System.nanoTime()
                    + 3_000_000_000L;

            while (received.get() < 0
                    && System.nanoTime() < deadlineNanos) {
                selector.select(readyKey -> {
                    if (!readyKey.isValid()
                            || !readyKey.isReadable()) {
                        return;
                    }

                    ByteBuffer oneByte = ByteBuffer.allocate(1);
                    try {
                        int count = source.read(oneByte);
                        if (count == 1) {
                            oneByte.flip();
                            received.set(
                                    Byte.toUnsignedInt(oneByte.get()));
                            readyKey.interestOpsAnd(
                                    ~SelectionKey.OP_READ);
                        }
                    } catch (IOException e) {
                        throw new UncheckedIOException(e);
                    }
                }, 200);
            }

            if (received.get() < 0) {
                throw new IOException("Read event timed out");
            }

            System.out.println("Received: " + received.get());
            System.out.println("Interest after callback: "
                    + key.interestOps());
        }
    }
}
```

Run:

```sh
javac --release 11 -encoding UTF-8 SelectorActionDemo.java
java SelectorActionDemo
```

**Stdout when the read event arrives within the 3-second deadline:**

```text
Received: 42
Interest after callback: 0
```

In this program:

- `source` is set to non-blocking; `selector` monitors only `OP_READ`.
- The sink writes byte `42` before selection, so the source will become readable under normal operating conditions.
- `select(Consumer, 200)` invokes the callback upon detecting a ready key, waiting up to roughly 200 ms per pass. The loop has an overall deadline to avoid hanging indefinitely if the platform does not surface the event during testing.
- The callback reads exactly one byte, checks `count == 1`, and converts it to an unsigned `0..255` integer with `Byte.toUnsignedInt`.
- After reading the required data, `interestOpsAnd(~OP_READ)` disarms future read interest; because the source initially registered only READ, the interest set becomes `0`.
- `AtomicInteger` here simply holds mutable state updated from the lambda; the example **does not require multi-threading**. In real systems, connection state and synchronization are separate design concerns.

**Note:** Readiness is a **hint**, not a guarantee that one `read` call will definitely read bytes; checking `count` and having a deadline illustrate realistic event handling. The program can exit with a timeout error on a malfunctioning I/O environment rather than printing the two success lines. Do not treat this snippet as a complete production library.

### If using `selectedKeys()` instead of callbacks

A classic loop remains valid in modern Java:

```java
selector.select();
Iterator<SelectionKey> iter =
        selector.selectedKeys().iterator();

while (iter.hasNext()) {
    SelectionKey readyKey = iter.next();
    iter.remove(); // Remove retrieved key from selected-key set

    if (!readyKey.isValid()) {
        continue;
    }
    if (readyKey.isReadable()) {
        // Read data and process per protocol.
    }
}
```

This is an **illustrative snippet inside a method having `selector` and importing `java.util.Iterator`**, not a standalone program. `selectedKeys()` **does not clear itself** after processing, so retrieved keys must be removed via `iter.remove()`. When using `select(Consumer)`, the selector passes keys directly to the action and does not add them to the selected-key set per the API contract.

Do not arbitrarily iterate or modify `selectedKeys()` from multiple threads: this set is not designed for concurrent modification across threads without proper synchronization.

## 7. Production scenario: stopping `OP_WRITE` monitoring when no outbound data remains

For non-blocking sockets, `OP_WRITE` is typically ready whenever the send buffer has space. If an application **keeps WRITE interest always registered**, the selector may fire write events continuously even when the write queue is empty; the event loop consumes CPU doing useless work.

The standard design pattern is:

1. **Outbound data exists:** enable `OP_WRITE` with `interestOpsOr(SelectionKey.OP_WRITE)`.
2. **Selector reports writable:** call `SocketChannel.write(ByteBuffer)` to flush queued buffers incrementally.
3. **Partial write because socket send buffer is full:** **keep `OP_WRITE`** to retry when the selector notifies again.
4. **All queued buffers flushed:** call `interestOpsAnd(~SelectionKey.OP_WRITE)` to avoid unnecessary WRITE notifications.
5. **New data arrives from another thread:** enqueue the request on a thread-safe queue, coordinate with the event-loop owner thread; enable WRITE and call `selector.wakeup()` as needed to wake a blocked event loop.

Write-handling illustration (**a class method snippet**, not a standalone program):

```java
static void flushPending(SelectionKey key,
                         Deque<ByteBuffer> pending)
        throws IOException {
    SocketChannel channel = (SocketChannel) key.channel();

    while (!pending.isEmpty()) {
        ByteBuffer buffer = pending.peekFirst();
        channel.write(buffer); // Non-blocking: may write 0 bytes

        if (buffer.hasRemaining()) {
            return; // Data remains, keep OP_WRITE to retry
        }

        pending.removeFirst();
    }

    // Reached only when all pending buffers are flushed.
    key.interestOpsAnd(~SelectionKey.OP_WRITE);
}
```

This snippet requires importing `java.io.IOException`, `java.nio.ByteBuffer`, `java.nio.channels.SocketChannel`, `java.nio.channels.SelectionKey`, and `java.util.Deque`. It assumes `key` belongs to a **non-blocking, connected** `SocketChannel`, `pending` is owned by the event-loop thread, and buffers are ready for writing. It does not cover full disconnect errors, protocol framing, or queue allocation.

To re-enable WRITE on the selector-owning thread:

```java
// After adding data to pending:
key.interestOpsOr(SelectionKey.OP_WRITE);
```

When **another** thread adds data, you must synchronize queue ownership and interest-update decisions so the callback does not clear `OP_WRITE` just as a new buffer arrives. A robust design **enqueues requests into a thread-safe queue**, calls `selector.wakeup()`, and lets **a single event-loop thread** append buffers, toggle interest bits, and perform I/O. Never treat `interestOpsAnd` as synchronizing the entire queue automatically.

**Another application:** When inbound processing falls behind, you can temporarily clear `OP_READ` using `interestOpsAnd(~SelectionKey.OP_READ)`, then re-enable `OP_READ` when ready to accept more data. This adjusts **which events the selector monitors**, without directly making the channel unreadable or closing the stream.

## 8. Atomicity, multi-threading, and `Selector.wakeup()`

### Why is `interestOpsAnd` better than manual read–modify–write?

Consider:

```java
key.interestOps(key.interestOps()
        & ~SelectionKey.OP_WRITE);
```

This involves two separate steps: **reading the interest set** and **writing the entire new bit set**. If another thread adds `OP_READ` or `OP_WRITE` between the two steps, the final write can lose that thread's valid update.

`interestOpsAnd(~SelectionKey.OP_WRITE)` performs **bit clearing as an atomic update** guaranteed to be atomic with respect to concurrent `interestOpsAnd` and `interestOpsOr` calls. It works well when multiple components toggle distinct bits.

**Important limit:** this contract **does not make all connection logic thread-safe**, nor does it turn multi-step call sequences into transactions. Do not arbitrarily mix `interestOps(int)` (overwriting the whole set) from another thread with bit-toggling calls, or write manual read–modify–write code that can still drop updates.

### Changes while the selector is waiting

Interest-set update methods **do not force an in-progress `select()` to recompute immediately**. Java specifies that interest-set changes made during a selection operation take effect when **the next selection operation** begins. If an event originates from an external thread, you may need:

```java
key.interestOpsOr(SelectionKey.OP_WRITE);
key.selector().wakeup();
```

This is an **illustrative snippet in code with a valid key**. `wakeup()` causes a waiting `select` to return early (or the next select to return early if none is running). It **does not fabricate `OP_WRITE`**, does not guarantee the socket is ready, and does not send data by itself.

### Is `isValid()` a sufficient guarantee?

No. In multi-threaded systems, a key can be cancelled **right after** you check `key.isValid()`. `interestOpsAnd` or `readyOps()` can then still throw `CancelledKeyException`. Design clear channel lifecycles, catch exceptions at appropriate handling boundaries, and never reuse a cancelled key.

## 9. Comparing interest-set update methods

| API | Role | Return value | When to use |
| --- | --- | --- | --- |
| `interestOps()` | Reads current interest bits only | Current `int` | Inspecting state, logging/diagnostics |
| `interestOps(int ops)` | Sets **entire** new bit set | `SelectionKey` | When exact full mask is known and coordination is controlled |
| **`interestOpsAnd(int ops)`** | **Atomic AND** with mask | **Previous `int` value** | Clearing individual flags such as `~OP_WRITE`, `~OP_READ` |
| `interestOpsOr(int ops)` | Atomic OR with mask | Previous `int` value | Enabling individual flags such as `OP_WRITE` |
| `readyOps()` | Reads bits detected ready | `int` | Dispatching I/O handling after selection |
| `cancel()` | Cancels key, requests deregistration | `void` | Ending registration lifecycle |
| `selector.wakeup()` | Wakes selection pass | `Selector` | When another thread needs the event loop to re-check state |

**Do not confuse `interestOpsAnd(0)` with `cancel()`:** passing 0 only disables **operation interest**. The key remains valid and attached to the selector until cancelled or the channel/selector is closed.

**Do not confuse interest with readiness:** `key.isWritable()` checks the ready set, **not** whether the application currently expresses interest in `OP_WRITE`. To check the interest set, use `(key.interestOps() & SelectionKey.OP_WRITE) != 0`. The ready set may reflect a prior selection pass; do not infer current interest-set state solely from `isWritable()`.

## 10. Common mistakes

| Symptom | Common cause | Fix |
| --- | --- | --- |
| Clearing `OP_WRITE` also clears other flags | Used `interestOpsAnd(SelectionKey.OP_WRITE)` or `interestOps(0)` | Use **`interestOpsAnd(~SelectionKey.OP_WRITE)`** to clear only WRITE |
| Cannot turn a bit back on using AND | `AND` only preserves/clears bits, never adds | Use `interestOpsOr(SelectionKey.OP_WRITE)` |
| Storing `previous` and thinking it is the new set | Method returns the **previous value** | Read `key.interestOps()` if the new state is needed |
| `IllegalArgumentException` when adding a flag | Channel does not support that flag | Check `channel.validOps()`; do not register `OP_WRITE` on `Pipe.SourceChannel` |
| `CancelledKeyException` | Key was cancelled or channel/selector closed | Control lifecycle; avoid stale keys |
| Selector repeatedly reports WRITE, high CPU | `OP_WRITE` stays enabled with empty outbound queue | Clear WRITE once outbound queue is drained |
| Selector does not react promptly after another thread adds work | New interest applies only on next selection, and event loop is blocked | Coordinate requests and call `selector.wakeup()` when needed |
| Bit cleared in interest, yet `isReadable()/isWritable()` still true | Ready set reflects prior selection | Distinguish ready set from interest set; handle selected-key lifecycle properly |
| `selectedKeys()` returns the same key repeatedly | Processed element was not removed | With `selectedKeys()` API, use iterator and `remove()` |
| Concurrent interest-set updates lose bits | Mixing manual read–modify–write with other updates | Use atomic bit methods; centralize state management in event-loop thread |
| Callback calls `selector.select(...)` on the same selector | Reentrant selection is not guaranteed | Avoid nested select inside callbacks; let main event loop drive selection |
| Believing ready WRITE guarantees full buffer write | Readiness is a hint; `SocketChannel.write` may write 0 or partially | Track `ByteBuffer` position, handle partial writes, keep WRITE until flushed |

## 11. Practice exercises

**Exercise 1 — Predicting masks.** A `SocketChannel` has interest set `OP_READ | OP_WRITE` (value `5`). Compute the resulting mask and return value of:

```java
int before = key.interestOpsAnd(~SelectionKey.OP_WRITE);
```

Answer: `before == 5`, `key.interestOps() == 1`, because the WRITE bit is cleared and READ is preserved.

**Exercise 2 — Keeping only READ.** Given interest set `OP_READ | OP_WRITE`, predict the result of `interestOpsAnd(SelectionKey.OP_READ)`. Explain why this **differs** from `interestOpsAnd(~SelectionKey.OP_READ)`. Both commands yield `READ` and `WRITE` bit sets respectively.

**Exercise 3 — Cancelling and restoring.** Run `KeyMaskDemo.java` and compare lines before/after clearing READ and restoring READ. Explain why `interestOpsAnd(0)` does not cancel the key, whereas `key.cancel()` causes reads/updates of interest to throw `CancelledKeyException`.

**Exercise 4 — Java 11 callbacks.** Run `SelectorActionDemo.java`. Describe why the callback is invoked via `select(Consumer, timeout)`, why the program must handle non-blocking `read()`, and when `interestOpsAnd(~OP_READ)` takes effect on the selector.

**Exercise 5 — Avoiding WRITE loops.** Design a policy for a socket sending data from a queue: when to add `OP_WRITE`, when to retain it on partial writes, when to clear WRITE, and how another thread wakes the event loop without missing new buffers.

**Exercise 6 — Testing unsupported operations.** For a `Pipe.SourceChannel`, compare `interestOpsAnd(~OP_WRITE)` and `interestOpsOr(OP_WRITE)`. Why is the AND valid while the OR must be rejected?

### Completion checklist

- [ ] Knows `SelectionKey.interestOpsAnd(int)` was added in Java 11 and remains useful today.
- [ ] Distinguishes `interestOps`, `readyOps`, and `selectedKeys`.
- [ ] Clearly understands **`old & mask`**, with return value equal to **old interest set**.
- [ ] Uses `~OP_WRITE` to clear WRITE while keeping READ.
- [ ] Uses `interestOpsOr` to re-enable flags.
- [ ] Can explain atomicity of AND/OR and its limits across multi-step logic.
- [ ] Explains `wakeup()`, next-selection visibility, and handling cancelled keys.
- [ ] Runs examples on a modern JDK with `javac --release 11`, understanding how `OP_WRITE` prevents busy loops.

## 12. Official references

1. [Java SE 11 — SelectionKey](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/channels/SelectionKey.html): `interestOpsAnd` (Since 11), `interestOpsOr`, `interestOps`, `readyOps`, `validOps`, `CancelledKeyException`, and interest/ready rules.
2. [Java SE 11 — Selector](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/channels/Selector.html): key selection, `selectedKeys()`, `select(Consumer)`, and `wakeup()`; concurrency and callback notes.
3. [Java SE 11 — SocketChannel](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/channels/SocketChannel.html): `validOps`, non-blocking channels, and read/write behavior.
4. [Java SE 11 — Pipe](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/channels/Pipe.html): `Pipe.SourceChannel` and `Pipe.SinkChannel` used for standalone examples.
5. [Java SE 25 — SelectionKey](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/channels/SelectionKey.html): confirms `interestOpsAnd` continues in modern LTS JDKs.

**Key takeaway:** `interestOpsAnd(~OP_WRITE)` **atomically clears an interest bit**, preserves other flags, and **returns the previous value**. It is invaluable for toggling selector interest according to real application state, especially avoiding wasted cycles when a socket is writable while its outbound queue is empty. To handle real systems properly, combine it with the distinction between interest and readiness, event-loop coordination, `wakeup()`, and `SelectionKey` lifecycle management.