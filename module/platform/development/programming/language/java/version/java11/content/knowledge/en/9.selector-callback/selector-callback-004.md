# Selector callback: Differences from iterating the selected-key set (Java 11+)

## Objective

A `Selector` lets a single thread monitor multiple `SelectableChannel` instances in non-blocking mode. When a channel is ready for I/O, Java offers **two primary ways** for an application to receive and process `SelectionKey` instances:

1. Call `selector.select()` or `selectNow()`, then obtain `selector.selectedKeys()` and manually iterate and remove handled keys.
2. Since **Java 11**, call `selector.select(Consumer<SelectionKey>)` or its corresponding overloads, letting the selector pass ready keys directly to a callback.

These are **two supported processing styles in modern Java**; the selected-key set iteration approach has not been removed. What needs to be understood goes beyond writing fewer lines of code: **the differences lie in selected-key set lifecycle, ready operations state, synchronization lock management, and per-event handling**.

After this lesson, you will be able to choose the right API style, accurately explain the return value of `select(...)`, and avoid mistakes such as repeated events, forgetting `iterator.remove()`, overly long callbacks, or recursive `select` calls.

**Version:** callback overloads were added in **Java 11** and remain supported on newer JDKs. The complete code below has been verified to compile with `--release 11`.

## 1. Common foundation: `Selector` and the three key sets

`java.nio.channels.Selector` is created with `Selector.open()`. A selectable channel must be switched to **non-blocking mode** before registration, for example:

```java
source.configureBlocking(false);
SelectionKey key = source.register(selector, SelectionKey.OP_READ);
```

This is an illustrative snippet: `source` must be an appropriate `SelectableChannel`, `selector` must be open, and I/O operations must handle `IOException`. Upon registration, a selector manages distinct key sets:

| Set | Meaning | Access / management |
| --- | --- | --- |
| **Key set** | All channels currently registered with the selector | `selector.keys()`; application must not add/remove directly |
| **Selected-key set** | Keys whose readiness was recorded by set-based selection calls | `selector.selectedKeys()`; application may **remove** keys, must not add directly |
| **Cancelled-key set** | Keys that have been cancelled and await complete deregistration by the selector | Not accessed directly; processed during selection |

Note: `selector.keys()` is **not** equivalent to `selector.selectedKeys()`. The first contains all registrations, even those without ready I/O. The second relates to results of traditional set-based selections.

Each `SelectionKey` also maintains two operation masks:

- **Interest set** via `interestOps()`: which I/O types the application wants to observe (e.g., `OP_ACCEPT`, `OP_CONNECT`, `OP_READ`, `OP_WRITE`).
- **Ready set** via `readyOps()` or `isReadable()/isWritable()/isAcceptable()/isConnectable()`: which I/O types the selector just reported as ready.

Ready **does not mean** a `read/write` operation will definitely complete all bytes. With non-blocking I/O, you must still handle `read() == 0`, `read() == -1`, partial writes, and connection states per the channel type.

## 2. Approach 1: `select()` then iterate `selectedKeys()`

Common form:

```java
int selected = selector.select();

Iterator<SelectionKey> iterator =
        selector.selectedKeys().iterator();

while (iterator.hasNext()) {
    SelectionKey key = iterator.next();
    iterator.remove(); // Remove from selected-key set after retrieving key.

    if (!key.isValid()) {
        continue;
    }
    if (key.isReadable()) {
        // Read non-blocking data from channel.
    }
}
```

**This is an illustrative snippet**, requiring imports `java.nio.channels.*` and `java.util.Iterator`, a valid `selector`, and proper I/O handling. `select()` waits until an event occurs, `wakeup()` wakes it, the thread is interrupted, or another contract return condition occurs.

Mechanism of `select()`, `select(long)`, and `selectNow()`:

1. The selector processes pending cancelled keys.
2. The OS is queried for readiness of remaining registered channels.
3. Newly ready keys are **added to the selected-key set**; keys already in the set have their ready-operation sets **updated**.
4. The method returns; the application iterates the set and **explicitly removes handled keys** via `iterator.remove()` or `selectedKeys().remove(key)`.

For keys already in the selected-key set, the ready-operation set may **accumulate** new readiness via bitwise OR rather than being wiped clean across selection calls. If you fail to remove a key from the set, the application may observe stale info or mistakenly treat it as a new event.

**Important:** the return value of `select()` does not necessarily equal `selector.selectedKeys().size()`. The selected-key set may retain unremoved keys from a previous pass; the return value reflects keys added or whose ready sets were updated according to the JDK specification. Never treat the set size as the count of newly arrived events.

### Why use `iterator.remove()`?

When you already have an iterator, `iterator.remove()` safely removes the just-read key from the selected-key set per the iterator contract. Only call `selectedKeys().clear()` if you **intentionally want to discard all keys** (including unhandled ones); never clear blindly at the start or end.

The `Iterator.remove()` pattern remains **valid and supported**, not a deprecated technique. It fits well when the application wants explicit control over traversal order, event grouping, or deferring certain keys.

## 3. Approach 2: `select(Consumer<SelectionKey>)` — callback (Java 11+)

Since Java 11:

```java
int consumed = selector.select(key -> {
    if (!key.isValid()) {
        return;
    }
    if (key.isReadable()) {
        // Handle key ready for reading.
    }
});
```

This illustrative snippet belongs inside a method handling `IOException`, with an open `selector`. The lambda is a `Consumer<SelectionKey>`: the selector invokes `accept(key)` for channels whose readiness matches their interest set.

Supported overloads:

| API | Waiting behavior | Meaning |
| --- | --- | --- |
| `select(Consumer<SelectionKey> action)` | May block until ready key or wakeup/interrupt | Invokes callback during selection |
| `select(Consumer<SelectionKey> action, long timeout)` | May block up to roughly `timeout` milliseconds if positive | Callback + wait limit |
| `selectNow(Consumer<SelectionKey> action)` | Does not block waiting for I/O | Callback for currently ready channels |

Note that `timeout == 0` with `select(action, timeout)` means **wait indefinitely**, not "do not wait". Use `selectNow(action)` to poll immediately. Negative timeouts are invalid.

Core differences:

- **Callback** overloads execute the action on selected keys **without adding new keys to the selected-key set** under the API semantics.
- The application does not need to create an iterator or call `iterator.remove()` for **keys processed by the callback**.
- Before each callback invocation, the ready-operation set reflects the current selection's result; it is not used as an accumulated readiness history for a key lingering in the selected-key set.
- **A single key may trigger the callback multiple times within the same selection** if it is ready for multiple operation categories. Each invocation may receive a **subset** of ready operations. Do not assume "exactly one call per key".
- The `consumed` return value is **the number of distinct keys consumed** per the API contract, not necessarily the number of `action.accept(...)` invocations.

### Important warning about the selected-key set

Do not deduce that "after using a callback, `selector.selectedKeys()` is always empty." The specification states that callback overloads **do not add** keys to the set, yet in the **default implementation** of `Selector`, the method may clear the selected-key set, delegate to a traditional selection, and then run callbacks; **the set may or may not be empty when the method finishes**.

Furthermore, if earlier code used set iteration without removing all keys, stale state may still exist. Therefore:

1. **Do not use `selectedKeys().isEmpty()` as a correctness condition for callback APIs.**
2. **Do not rely on callbacks automatically clearing every stale selected-key set across all Selector providers.**
3. When switching between both styles in the same event loop, ensure selected-key set management logic is explicitly designed and understand the behavior of the implementation in use.

This point distinguishes **API contract** from implementation detail; it keeps the guidance accurate on Java 11 and newer JDKs.

## 4. Runnable example: same `Pipe`, two handling styles

An internal `Pipe` creates a source channel that can register `OP_READ` **without opening network ports or depending on an external server**. The program writes byte `A` and iterates `selectedKeys()` to read it; then writes `B` and uses a callback to read it.

**File: `SelectorCallbackVsSet.java`** — Java 11+

```java
import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.ByteBuffer;
import java.nio.channels.Pipe;
import java.nio.channels.SelectionKey;
import java.nio.channels.Selector;
import java.util.Iterator;

public class SelectorCallbackVsSet {
    private static void writeByte(Pipe.SinkChannel sink, byte value)
            throws IOException {
        ByteBuffer buffer = ByteBuffer.wrap(new byte[] { value });
        while (buffer.hasRemaining()) {
            sink.write(buffer);
        }
    }

    private static void readReadyKey(SelectionKey key, String label) {
        if (!key.isValid() || !key.isReadable()) {
            return;
        }

        ByteBuffer buffer = ByteBuffer.allocate(1);
        try {
            int count = ((Pipe.SourceChannel) key.channel()).read(buffer);
            if (count == 1) {
                buffer.flip();
                System.out.println(
                        label + ": " + (char) (buffer.get() & 0xff));
            }
        } catch (IOException ex) {
            throw new UncheckedIOException(ex);
        }
    }

    public static void main(String[] args) throws IOException {
        Pipe pipe = Pipe.open();

        try (Pipe.SourceChannel source = pipe.source();
             Pipe.SinkChannel sink = pipe.sink();
             Selector selector = Selector.open()) {

            source.configureBlocking(false);
            source.register(selector, SelectionKey.OP_READ);

            // Approach 1: traditional — manually iterate selected-key set.
            writeByte(sink, (byte) 'A');

            selector.select();
            Iterator<SelectionKey> iterator =
                    selector.selectedKeys().iterator();

            while (iterator.hasNext()) {
                SelectionKey key = iterator.next();
                iterator.remove();
                readReadyKey(key, "set");
            }

            // Approach 2: Java 11+ — selector invokes callback.
            writeByte(sink, (byte) 'B');

            selector.select(
                    key -> readReadyKey(key, "callback"));
        }
    }
}
```

Run in the directory containing the source file:

```bash
javac -encoding UTF-8 SelectorCallbackVsSet.java
java SelectorCallbackVsSet
```

On JDK 11+ you can also run directly:

```bash
java SelectorCallbackVsSet.java
```

If using a newer JDK and wanting to **compile against Java 11 APIs**:

```bash
javac --release 11 -encoding UTF-8 SelectorCallbackVsSet.java
java SelectorCallbackVsSet
```

**Expected and verified stdout:**

```text
set: A
callback: B
```

The example compiles cleanly with `javac --release 11` and outputs those exact two lines.

### Key points in the example

1. `Pipe.SourceChannel` is set to non-blocking before `register(selector, OP_READ)`. `Pipe.SinkChannel` sends one byte, making the source readable.
2. In the first pass, `selector.select()` updates the selected-key set. Then `Iterator` retrieves the key, `iterator.remove()` **removes the key from the set**, and the handler reads byte `A`.
3. In the second pass, `selector.select(key -> ...)` passes the key straight to the handler **with no application-side selected-key set iteration**. The handler reads byte `B`.
4. Both paths ultimately process the same `SelectionKey`; the callback **does not read data itself** and does not replace real I/O code.
5. `readReadyKey(...)` checks `isValid()`/`isReadable()` because key state can change. In this example, it reads one byte at a time to keep output short.
6. If an `IOException` occurs in the handler invoked from the lambda, the code wraps it in `UncheckedIOException` because `Consumer.accept` declares no checked exceptions. In real apps, catch at the event loop boundary and decide how to close the channel, cancel the key, or report the error.
7. `try-with-resources` closes the selector and both Pipe ends. Every channel registered with a selector should have its resources released when done.

**Operational note:** both `select()` calls in the example **can block**; they are invoked after writing data into the Pipe so the demo actively creates readiness. In real systems, you need timeouts, `wakeup()`, loop stop conditions, and proper resource closing—never assume a single select always returns exactly one key.

## 5. Comparison table of the two approaches

| Criterion | `select()` + `selectedKeys()` | `select(action)` |
| --- | --- | --- |
| Available since? | Original NIO API, still supported | **Java 11** and above |
| Who iterates keys? | **Application** iterates the set via iterator/for | **Selector** calls `Consumer.accept(key)` |
| New keys added to selected-key set? | **Yes** when readiness occurs | **No** per API semantics |
| Who removes handled keys from selected-key set? | **Application**, usually via `iterator.remove()` | Callback path does not require the app to remove callback-delivered keys |
| Ready operations when key stays in set? | May be updated by **ORing** new readiness with old | Set per current readiness; callback may run multiple times with subsets |
| Return value | Keys added or whose ready set was updated per spec | Number of **distinct keys** handled via callback |
| Ordering and loop control | Application iterates and manages each key explicitly | Callback driven by selection; no guaranteed key order |
| Synchronization locks | Selection locks selector and selected-key set | **Callback executes while these locks are still held** |
| Best fit | Code needing control over event set, frameworks with iterator-based event loops | Code wanting ready keys via callback without managing an iterator directly |

This table describes the **API contract**, does not promise one approach is always faster, and does not rule out `selectedKeys()` having entries after a callback due to implementation details or prior operations.

## 6. In what synchronization context is the callback invoked?

The Javadoc for `Selector.select(Consumer, long)` explicitly states `action.accept(key)` is invoked while synchronized on the **selector** and **selected-key set**. This differs from the traditional style: after `select()` returns, the application iterates the set outside the selection call body.

Consequences for event loop design:

- Callbacks should be **short, bounded, and non-blocking**. If a callback waits on blocking I/O, external locks, database queries, or long CPU work, it holds selection locks too long and stalls related operations.
- Avoid calling `selector.select(...)`, `selectNow(...)`, or another selection operation **on the same selector from inside the callback**. Selection is not guaranteed to be reentrant; reentrant behavior is implementation-dependent and may cause errors or deadlocks.
- Do not assume `selectedKeys()` can be safely manipulated from another thread: this set is **not thread-safe**. If multiple threads access and modify it, proper synchronization is required.
- `key.cancel()`, modifying `interestOps(...)`, or closing a channel can be valid actions when handling readiness; however, understand that keys can become invalid. If another thread cancels a key between selection and callback, the specification allows the callback to be invoked with an invalid key depending on implementation.
- If `action.accept(...)` throws an exception, it is **propagated to the caller of selection**; there is no guarantee other keys were already processed in that pass. Error handling strategy is needed at the outer loop.

A solid handler pattern checks readiness, performs bounded non-blocking I/O, updates connection state, and returns control promptly. Heavy CPU processing or blocking work can be offloaded to dedicated queues/workers with an explicit synchronization plan.

### Avoiding the "one key = one callback" assumption

Per the specification, if a channel is ready for multiple operations, the callback may be invoked **multiple times with the same key**, each time with a different subset of ready operations. Therefore, the following code makes a false assumption about the general contract:

```java
// Never assume each key enters the callback only once.
// Never treat callback count as distinct key count.
AtomicInteger callbackCount = new AtomicInteger();
selector.select(key -> callbackCount.incrementAndGet());
```

This is only an illustrative snippet requiring `AtomicInteger`, a valid `selector`, and `IOException` handling. The number of `accept(...)` calls can differ from the integer returned by `select(action)` (the number of **unique keys consumed**). If you need per-key metrics, design an explicit tracking mechanism rather than relying on raw callback counts.

## 7. Readiness conditions and safe non-blocking handling

The two APIs differ only in **how keys are delivered**; the following I/O rules remain the same:

- `OP_ACCEPT` on `ServerSocketChannel`: requires non-blocking `accept()` and registering accepted sockets with appropriate interest ops.
- `OP_CONNECT` on `SocketChannel`: typically requires `finishConnect()` to complete the connection.
- `OP_READ`: `read(...)` can return `0` when no more data is available yet, a positive number when data is read, or `-1` when the peer has closed its write stream per channel contract.
- `OP_WRITE`: a channel frequently being writable **does not mean `OP_WRITE` should stay registered**. Adjust the interest set to avoid waking up continuously when no outbound data is queued; handle partial writes and output queues.

The example below only illustrates **enabling and disabling write interest**, not a standalone program:

```java
// Assume key is registered on a valid SocketChannel.
key.interestOps(key.interestOps() | SelectionKey.OP_WRITE);
// When no more data is waiting to be written:
key.interestOps(key.interestOps() & ~SelectionKey.OP_WRITE);
```

You cannot add operations unsupported by the channel type. `interestOps(...)` may throw if the key was cancelled or an operation bit is invalid. Changes to the interest set during a running selection take effect on **the next selection pass** per the specification.

In both paths, always check `key.isValid()` before reading ready/interest operations if cancellation is possible, and close channels / cancel registrations on unrecoverable errors.

## 8. When to choose which style?

### Prefer iterating selected-key set if

- Your framework already has an event loop using `selectedKeys()` with consistent key-removal logic.
- You want the application to control the iterator, group readiness events, and dispatch them according to internal structures.
- You need to interact directly with the accumulated event set, track its state, and explicitly remove keys once processed.

This style is **not obsolete**. However, with many keys and complex handlers, forgetting to remove keys or confusing `selectedKeys()` with all registered keys are common risks.

### Prefer callbacks if

- Your goal is simply "when a key is ready, invoke the handler".
- You do not need to iterate or maintain a separate ready-key list.
- You want to avoid `iterator/iterator.remove()` boilerplate for selected keys.

Yet callbacks are **not a parallel job queue**: invoking the action remains part of the selection operation, is synchronized under the locks noted above, and can hurt throughput if heavy. Nor is there any guarantee that callbacks are faster or invoked once per key.

### Mixing both styles on one selector: possible, but be deliberate

If you called `select()` and left unprocessed keys in `selectedKeys()`, then switched to callbacks, do not expect the callback to resolve all stale state automatically. Conversely, after a callback pass, do not use `selectedKeys().size()` as a count of keys just processed by the callback.

Recommendation for event loops: **pick one consistent style** for the main processing path. If you must transition, define clear ownership of `selectedKeys()`, drain or cancel remaining keys, and test behavior on your actual JDK/provider.

## 9. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Iterating selected-key set without `remove()` | Keys remain in set; readiness can accumulate, causing wrong re-processing | Remove handled keys, usually via `iterator.remove()` |
| Using `selector.keys()` instead of `selector.selectedKeys()` | Iterates all registrations, even unready ones | Distinguish key set from selected-key set |
| Using callback then still iterating `selectedKeys()` as callback output | May process duplicates or read unrelated state | Let callback handle keys directly; don't infer from set size |
| Assuming `selectedKeys()` is always empty after callback | Not true across default implementations or prior state | Follow callback contract; do not depend on empty set |
| Assuming one key always triggers callback once | Breaks with multiple ready ops delivered as subsets | Check `readyOps()`/`isReadable()`… on each invocation |
| Counting `accept` calls as equal to `select(action)` return value | Callback may run multiple times for one key | Use the true meaning: **unique keys consumed** |
| Calling `select()` again on same selector inside callback | Reentrant behavior unguaranteed; risk of error/deadlock | Return control to event loop; avoid nested select |
| Running blocking network calls or long CPU work in callback | Holds selection locks too long, stalling progress | Keep handlers short, non-blocking, use workers when needed |
| Forgetting `configureBlocking(false)` before `register` | May throw `IllegalBlockingModeException` | Put channel in non-blocking mode |
| Assuming ready for read/write means all bytes handle immediately | Misses EOF, zero reads, partial writes | Track I/O state and buffers properly |
| Keeping `OP_WRITE` registered unnecessarily | Event loop can busy-loop | Express interest only when outbound data awaits |
| Calling `select(action, 0)` thinking "do not wait" | Can block indefinitely | Use `selectNow(action)` |
| Assuming selected-key set is thread-safe | Can cause races / wrong synchronization | Use proper synchronization and clear event-loop ownership |

## 10. Questions and exercises

**Exercise 1 — Comparing set lifecycle.** Fill in the missing operation:

```java
selector.select();
Iterator<SelectionKey> it = selector.selectedKeys().iterator();
while (it.hasNext()) {
    SelectionKey key = it.next();
    // ?
    handle(key);
}
```

This is **illustrative code** with a user-defined `handle(key)`. **Answer:** `it.remove();` to remove the retrieved key from the selected-key set. Decide error handling explicitly if the handler fails after removing the key.

**Exercise 2 — Converting to callback.** Rewrite the set-iteration loop using:

```java
selector.select(key -> handle(key));
```

If `handle` throws checked `IOException`, it cannot be passed directly since `Consumer.accept` declares no checked exceptions. Catch/wrap the error according to application strategy, as in the complete example using `UncheckedIOException`.

**Exercise 3 — Counting callbacks.** A key has readiness for two operations and the callback is invoked **twice** for that key in the same pass. How many unique keys handled does `select(action)` return? **Answer:** 1, even though the callback ran twice.

**Exercise 4 — Understanding selected-key set.** If a provider uses the default callback implementation and after `selectNow(action)`, the selected-key set is non-empty, does that necessarily violate the spec? **No**: the documentation states the default implementation may leave the set empty or non-empty.

**Exercise 5 — Practice.** Modify the handler in `SelectorCallbackVsSet` to count total bytes read. Try writing three bytes `A`, `B`, `C` sequentially and decide how to read until `read() == 0` so no data is missed. Preserve EOF handling and resource cleanup per I/O contract.

**Exercise 6 — Event loop hygiene.** List three things not to do inside a callback: (1) nested `select` on the same selector, (2) long blocking operations, (3) counting callbacks as unique keys. Explain why based on the specification.

### Practical application checklist

Before choosing the callback or selected-key set path, verify: (1) is the channel in non-blocking mode; (2) is the interest set accurate; (3) is the key valid and ready for the right operation; (4) is the selected-key set cleared per lifecycle; (5) is the callback short with no reentrant selection; (6) are zero reads/EOF/partial writes handled; (7) do exceptions reach the proper channel close/cancel handler; (8) do you avoid mistakenly relying on key order, callback count, or selected-key set size.

## Official documentation

- [Oracle Java SE 11 — Selector](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/channels/Selector.html): two selection styles, selected-key set, `select(Consumer)`/`selectNow(Consumer)`, locking, and default implementation.
- [Oracle Java SE 25 — Selector](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/channels/Selector.html): confirms API remains supported, along with notes on callbacks, ready operations, and default implementation.
- [Oracle Java SE 11 — SelectionKey](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/channels/SelectionKey.html): `interestOps`, `readyOps`, operation types, and cancellation.
- [Oracle Java SE 11 — SelectableChannel](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/channels/SelectableChannel.html): `configureBlocking(false)` and registering with a selector.
- [Oracle Java SE 11 — Pipe](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/channels/Pipe.html): example transferring bytes via SourceChannel/SinkChannel.

**Conclusion:** when iterating the selected-key set, the application is responsible for **reading and removing selected keys**. With Java 11+ callbacks, the selector delivers keys directly to the action, but callbacks carry their own synchronization, key-counting, and readiness rules. Both are valid; choose the one that fits your event loop lifecycle and I/O control needs.