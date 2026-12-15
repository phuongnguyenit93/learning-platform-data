# Synchronization limits and operations inside Selector callbacks (Java 11+)

> **Scope:** `java.nio.channels.Selector`, especially the overloads accepting `Consumer<SelectionKey>` introduced in **Java 11**: `select(action)`, `select(action, timeout)`, and `selectNow(action)`. The focus is on **synchronization locks held during the callback**, permitted operations, and operations to avoid. These rules still apply on modern JDKs.

## 1. Most important rule: callbacks run inside the Selector's synchronized region

When calling:

~~~java
int count = selector.select(key -> {
    // Handle a SelectionKey ready for I/O
}, 1000);
~~~

`Selector` performs a channel selection round (*selection*) and invokes `Consumer.accept(key)` for keys reported ready. **The callback runs synchronously within the `select(...)` call itself**, on the thread calling `select`; the API does not spawn a separate worker thread per key.

Specifically, the Javadoc states that **`accept` is invoked while synchronized on the `selector` object and the `selectedKeys()` set**. Selection operations lock in the order:

1. Monitor of the **selector**;
2. Monitor of the **selected-key set**.

The selector also synchronizes on the cancelled-key set during cancelled-key processing phases, though applications cannot directly access that set.

Consequently, a slow callback, blocking I/O call, waiting on another task, or attempting nested `select` on the same selector can block the I/O loop and cause deadlock. Do not treat the callback as an ordinary `Consumer` free to do arbitrary work without system-wide impact.

**Practical rule:** inside a callback, inspect the key, perform a bounded amount of **non-blocking** I/O, update required state, and return control to the `Selector` as fast as possible.

## 2. Distinguishing the three callback overloads and traditional key selection

| API | Blocking or not | How keys are received |
| --- | --- | --- |
| `selector.select(action)` | May block until event, `wakeup`, or interrupt | Directly invokes `action.accept(key)` |
| `selector.select(action, timeout)` | `timeout > 0`: blocks up to roughly that duration; `timeout == 0`: blocks indefinitely per contract | Directly invokes callback |
| `selector.selectNow(action)` | Does not wait for new events | Directly invokes callback with keys ready at selection time |
| `selector.select()` / `select(timeout)` / `selectNow()` | Depends on overload | Updates `selector.selectedKeys()` for **caller to iterate/remove** |

**Decisive difference:** overloads accepting `Consumer` **do not use the selected-key set as the mechanism to return keys to you**; the API invokes the callback directly. Traditional overloads place keys into the selected-key set and the caller normally iterates that set and removes handled keys.

However, **do not assume** `selectedKeys()` is always empty after `select(action)` in every implementation. The Javadoc for the *default implementation* permits that set to still contain elements upon completion. Callback logic must rely on the `key` parameter passed to it, **independent of the size or contents of `selectedKeys()`**.

The return value of callback overloads is **the number of distinct keys handled** (*number of unique keys consumed*), not necessarily equal to the total number of `action.accept` calls. For a key with multiple ready operations, the callback **may be invoked multiple times for the same key** with different `readyOps` subsets.

## 3. Why do synchronization locks restrict what can be done?

A `Selector` enables one thread to wait on multiple I/O channels; this pattern is commonly called an **event loop**. If a callback holds synchronized blocks for a long time, it stretches a single selection round and forces other operations needing those monitors to wait.

### 3.1. Which locks are held?

While the callback runs, the API guarantees synchronization in the order **selector → selected-key set**. Other code using `synchronized(selector)`, `synchronized(selector.selectedKeys())`, or methods that must synchronize on them can be affected.

- `Selector.close()` also synchronizes on the selector and then the selected-key set; closing from **another thread** may have to wait until the callback finishes.
- Selecting keys on the same selector requires the selector lock; you cannot assume two `select` calls can run concurrently on the same selector.
- Long callbacks also force other ready channels in the same event loop to wait, increasing system-wide latency.
- `keys()` has its own thread-safety rules; do not use that as a reason to ignore locks held during callback execution.

**JDK synchronization protects selector state**, which does not mean applications may block arbitrarily inside callbacks or that objects attached via `SelectionKey` are automatically thread-safe. Application state still requires explicit ownership and synchronization policies.

### 3.2. Deadlock from lock-order inversion

Consider a scenario with an application lock `appLock`:

~~~text
Event loop thread (A)                       Management thread (B)
─────────────────────                       ─────────────────────
select(action) holds selector monitor       synchronized(appLock) holds appLock
and selected-key set                        ↓
↓                                           calls selector.close()
callback calls synchronized(appLock)        ↓
↓                                           waits for selector monitor
waits for appLock held by B                 ↓
A waits for B                               B waits for A  => deadlock
~~~

This is a possible failure mechanism, not code to run. Reversing lock acquisition order between **selector** and **appLock** creates a circular wait.

How to avoid it:

- Minimize acquiring application locks inside callbacks, especially locks also held by other threads when calling `close`, registering channels, or operating on the selector.
- Never `wait`, `join`, `Future.get`, or wait for other task results inside a callback.
- Avoid holding `appLock` when another thread might call a method that can block on the selector; design a **command queue** for the event loop to process instead.
- If multiple locks are unavoidable, enforce a system-wide lock ordering convention and test shutdown/concurrency scenarios; prefer designs that do not share monitors.

## 4. Strictly avoid nested select on the same selector

Do not write:

~~~java
selector.select(key -> {
    // Design ERROR: reentrant selection on the same selector.
    selector.selectNow(otherKey -> {
        // ...
    });
});
~~~

This is an **illustrative anti-pattern**, not code to execute. The Javadoc explicitly states **selection operations are not guaranteed to be reentrant**; calling a nested selection operation on the same selector from a callback is **implementation-specific / unspecified**. It can corrupt ready sets, callbacks, and selection state.

Although Java's `synchronized` monitor supports reentrancy for **the same thread**, that **does not make `Selector.select` a reentrant API**. Monitor reentrancy and selection-algorithm reentrancy are two different things.

The right way is:

1. Let the callback finish quickly.
2. Return to the main event loop.
3. Call `select` again in **the next loop iteration** when appropriate.

Also avoid indirect calls: for instance, a callback calling a helper `pollReady()` that internally invokes `selector.selectNow(...)` on the same instance.

## 5. Operations permitted by the API contract

Do not confuse "the callback holds locks" with "the callback is forbidden from all key operations". The Javadoc explicitly allows certain operations, provided you understand their effects and work limits.

| Operation inside callback | Contract | Practical usage |
| --- | --- | --- |
| `key.isValid()` | Permitted state check | Check before `readyOps()` / `isReadable()` / `interestOps()` |
| `key.readyOps()` / `key.isReadable()` / `key.isWritable()` | Read bits reported ready | Perform I/O only on valid ops; handle concurrent cancellation |
| `channel.read(...)` / `write(...)` on **non-blocking** selectable channel | Can be executed | Handle a **bounded** amount per callback; accept partial I/O or 0 |
| `key.interestOps(newOps)` | **Permitted** to modify interest set | Changes made during current selection **take effect on the next selection** |
| `key.cancel()` | **Permitted** to cancel key | Key becomes invalid; deregistration and set cleanup happen per selection flow |
| `key.channel().close()` | **Permitted** to close registered channel | Channel closes, key cancels; avoid treating key as valid afterward |
| `selector.close()` | May be called, **but throws `ClosedSelectorException` when callback completes** | Usually better to coordinate closing **outside callbacks** when event loop ends |
| Calling `selector.select(...)` / `selectNow(...)` on **same selector** | Reentrant behavior **unspecified** | Avoid completely |
| Long work, app locks, blocking I/O, or waiting on futures | Not prevented by Java syntax, but causes progress and deadlock risks | Offload to workers or handle after selection pass |
| Modifying `selector.selectedKeys()` inside callback | Set is not thread-safe; callback API does not require managing this set | Do not use this set as a callback queue |

**Changing `interestOps`:** for instance, a socket with outbound data enables `OP_WRITE`, and after flushing clears that bit to avoid unnecessary repeated write callbacks. Changing it inside a callback is valid, yet the current selection has already fixed its readiness conditions per its rules; do not expect the new bit to affect the currently running callback immediately.

**Cancelling a key:** `cancel()` causes `isValid()` to return `false`; the key may temporarily remain in sets until selection processes cancellations. Do not use "key is in a set" as proof the channel is still open.

## 6. Keys are not guaranteed to remain valid when delivered to a callback

In multi-threaded systems, another thread may close a channel or cancel a key while the selector is performing selection. The Oracle Javadoc permits scenarios where the callback **is invoked with an invalid key**, or where the key's `interestOps` changed before the callback ran.

Hence a practical callback usually begins with a check:

~~~java
selector.select(key -> {
    if (!key.isValid()) {
        return;
    }

    try {
        if (key.isReadable()) {
            // Read from non-blocking channel, bounded.
        }
        if (key.isValid() && key.isWritable()) {
            // Write remaining data of output buffer.
        }
    } catch (java.nio.channels.CancelledKeyException ex) {
        // Key was cancelled concurrently after isValid(); abort current op.
    }
});
~~~

This snippet only **illustrates** callback structure; it is not a complete application since it lacks channels, buffers, or I/O logic.

- `isValid()` is a point-in-time snapshot, **not a permanent state lock**. After checking, the key can still be cancelled.
- `readyOps()` and helpers like `isReadable()` can throw `CancelledKeyException` if the key was cancelled.
- If a callback has an `isReadable` branch followed by `isWritable`, re-check `isValid()` between them if the first branch could close or cancel the channel.
- Never claim that inside a callback the key is guaranteed valid or the ready set unchanged: read the `Selector` and `SelectionKey` contracts carefully.

### Callback may be invoked multiple times for one key

If a channel has multiple readiness categories simultaneously, `select(action)` may split `readyOps` bits across multiple callback calls for **the same `SelectionKey`**, without repeating bits already reported in earlier calls of the same pass.

Do not rely on the assumption "one key = exactly one callback" to:

- Count distinct connections by incrementing a counter inside the callback;
- Free resources or log "closed" on every invocation without checking state;
- Perform a non-idempotent side effect;
- Compare callback invocation count against the `int` returned by `select(action)`.

If you need to count distinct keys processed, use the return value of the selection operation or an appropriate key-tracking structure; do not treat a callback invocation as a permanently unique event.

## 7. Readiness is not a promise that I/O will complete

`SelectionKey` only reports **ready** by category, not a guarantee that you can read all desired application data or write an entire `ByteBuffer` without waiting. The `SelectionKey` Javadoc treats the ready set as a **hint**, which can become stale due to OS/thread activity and prior I/O operations.

Therefore:

- Put `SelectableChannel` in **non-blocking mode** before `register` (`channel.configureBlocking(false)`).
- `SocketChannel.read(buffer)` can return **positive** (bytes read), **0** (no bytes available at that moment), or **-1** (EOF for a reading socket). Do not equate a single call with "full message read".
- `SocketChannel.write(buffer)` can write **fewer** bytes than remain. Keep the buffer/offset for the next ready event.
- Do not spin in an infinite `while` loop inside the callback waiting for a complete message. Each callback should have a byte and iteration budget, then return to the selector to share time with other channels.
- If no more data needs writing, disable `OP_WRITE`, because sockets are frequently writable and can create CPU-burning event loops.
- Never use `Thread.sleep(...)` to wait for data inside a callback: it stalls the callback and produces no new readiness.

An operation can be **permitted** by the API yet still be a poor choice in an event loop if it prolongs lock hold times.

## 8. Complete Java 11+ example: callback handling ready data

This example uses Java NIO's `Pipe` to stage data within the same process. Thus the test **requires no server, port, network connection, sleep, or extra thread**.

Create file **`SelectorCallbackDemo.java`**:

~~~java
import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.ByteBuffer;
import java.nio.channels.Pipe;
import java.nio.channels.SelectionKey;
import java.nio.channels.Selector;
import java.nio.charset.StandardCharsets;

public class SelectorCallbackDemo {
    public static void main(String[] args) throws IOException {
        Pipe pipe = Pipe.open();

        try (Selector selector = Selector.open();
             Pipe.SourceChannel source = pipe.source();
             Pipe.SinkChannel sink = pipe.sink()) {

            // Selectable channel must be in nonblocking mode before register.
            source.configureBlocking(false);
            source.register(selector, SelectionKey.OP_READ);

            // Push a small payload into Pipe first to create readiness.
            sink.write(ByteBuffer.wrap(
                    "OK".getBytes(StandardCharsets.UTF_8)
            ));

            int count = selector.select(key -> {
                if (!key.isValid() || !key.isReadable()) {
                    return;
                }

                Pipe.SourceChannel readable =
                        (Pipe.SourceChannel) key.channel();
                ByteBuffer buffer = ByteBuffer.allocate(16);

                try {
                    // Nonblocking I/O, at most one small read inside callback.
                    int n = readable.read(buffer);

                    if (n > 0) {
                        buffer.flip();
                        byte[] data = new byte[n];
                        buffer.get(data);

                        System.out.println("payload=" + new String(
                                data, StandardCharsets.UTF_8
                        ));

                        // No need to receive OP_READ on the next select round.
                        key.interestOps(0);
                    }
                } catch (IOException ex) {
                    // Consumer does not declare checked IOException.
                    throw new UncheckedIOException(ex);
                }
            }, 1000);

            System.out.println("uniqueKeys=" + count);
        }
    }
}
~~~

Compile and run:

~~~bash
javac SelectorCallbackDemo.java
java SelectorCallbackDemo
~~~

**Stdout of the example with one source channel and one ready `OP_READ` bit:**

~~~text
payload=OK
uniqueKeys=1
~~~

**Output explanation:**

1. `Pipe.open()` creates source/sink ends. `source.configureBlocking(false)` allows registering the source with the selector.
2. `source.register(selector, SelectionKey.OP_READ)` creates a key interested in reads. `"OK"` is written into the sink **before** selection starts, so the source has data to read.
3. `selector.select(action, 1000)` calls action with the readable key. `ByteBuffer.allocate(16)` bounds the read attempt to 16 bytes; the code reads 2 bytes and prints `payload=OK`.
4. `key.interestOps(0)` is a valid operation inside the callback; it disables read interest for **the next selection round**.
5. `count` is the number of **distinct keys** processed. In this case there is only one key, so it prints `uniqueKeys=1`.
6. `UncheckedIOException` converts checked I/O errors to unchecked inside `Consumer`. If thrown, it propagates to the caller of `select`; `try-with-resources` still closes the pipe and selector.

The example intentionally does not call `selectedKeys()`, does not call nested `select`, and does not wait on workers inside the callback. In real servers, buffers are usually part of per-connection state and reused rather than allocated on every event.

**Result scope:** the example above was verified on OpenJDK, whereas production programs must also handle `read == 0`, cancelled keys, shutdown, callback errors, and multiple concurrent channels. When using selection over a network, do not rely on timing or key order for strict test assertions.

## 9. What can a callback do when it wants to change `interestOps`?

A common pattern in event loops:

~~~java
// Illustrative inside callback, assuming key is a valid SocketChannel key.
if (key.isValid() && key.isWritable()) {
    // Write a bounded amount of data from outboundBuffer...
    // If no bytes remain to send, disable OP_WRITE:
    key.interestOpsAnd(~SelectionKey.OP_WRITE);
}
~~~

`interestOpsAnd`, introduced in Java 11, **clears bits using an atomic bitwise AND** with respect to concurrent `interestOpsAnd` / `interestOpsOr` calls. Above, `~SelectionKey.OP_WRITE` keeps other bits intact and clears `OP_WRITE`, rather than adding new bits.

When new data is ready to write, the bit can be enabled:

~~~java
// Illustrative: key has been checked valid and supports OP_WRITE.
key.interestOpsOr(SelectionKey.OP_WRITE);
key.selector().wakeup();
~~~

- `interestOpsOr` adds `OP_WRITE` while keeping existing bits; the Javadoc specifies it is atomic with respect to `interestOpsOr` / `interestOpsAnd` calls.
- `wakeup` is particularly useful **when another thread** updates the interest set while the selector is blocking, so the select loop returns and picks up the change promptly.
- Do not assume an `interestOpsOr` call from another thread **makes a currently running selection immediately report the new bit**. Changes made during an ongoing selection are observed only in **the next selection pass**.
- Check `isValid()` before operating, yet still handle `CancelledKeyException` from concurrent cancellation.
- Do not call `wakeup` repeatedly in a hot loop without new data; it can cause the selector to return immediately over and over and burn CPU.

**Note:** if the target JDK version is older than Java 11, `interestOpsOr`/`interestOpsAnd` do not exist; this lesson targets Java 11 and above, using current APIs without legacy workarounds.

## 10. Coordinating with other threads: task queues and wakeup

In real designs, an external thread may want to register channels, enable `OP_WRITE`, update connection state, or request closing.

A controllable pattern is **one event-loop thread owning selector state mutations**, while workers submit commands via a thread-safe queue:

~~~text
Worker / HTTP handler                Selector event-loop thread
─────────────────────                ──────────────────────────
enqueue(command)       ───────────>  ConcurrentLinkedQueue
selector.wakeup()      ───────────>  select(...) returns when possible
                                     drain commands
                                     update valid keys/channels
                                     select(callback)
                                     short I/O callback, return
~~~

The Java 11 illustration below **is not a standalone application**; it shows the dispatch core, assuming `selector` and `commands` exist in the enclosing class, while error handling and shutdown lifecycle are managed by that class:

~~~java
private final Selector selector = Selector.open();
private final java.util.concurrent.ConcurrentLinkedQueue<Runnable> commands =
        new java.util.concurrent.ConcurrentLinkedQueue<>();

// May be called from another thread.
void requestInterestChange(SelectionKey key, int newOps) {
    commands.offer(() -> {
        if (key.isValid()) {
            try {
                key.interestOps(newOps);
            } catch (java.nio.channels.CancelledKeyException ignored) {
                // Key was cancelled before event loop processed the command.
            }
        }
    });

    selector.wakeup();
}

// Called on the event-loop thread, outside callbacks.
void drainCommands() {
    Runnable command;
    while ((command = commands.poll()) != null) {
        command.run();
    }
}

// One iteration in the event loop:
// drainCommands();
// selector.select(key -> processReadyKey(key));
~~~

**Why is `wakeup` needed?** If the event loop is blocked in `select`, merely pushing a `Runnable` onto a queue **does not wake up the selector**. `selector.wakeup()` causes the blocked `select` call to return so the event loop can process commands. If `wakeup` is called before a `select` starts, the next select call returns immediately per the wakeup contract (except when a `selectNow` consumes that effect).

**Example limitations:** `drainCommands()` must be placed clearly in the event loop, with a stop flag, selector lifecycle, close-time exceptions, and bounded queues if workload can grow unboundedly. A `ConcurrentLinkedQueue` is unbounded; if workers can enqueue unbounded data, you still need application-level backpressure/limits.

### Do not put heavy work into callbacks

Example to avoid:

~~~java
selector.select(key -> {
    // Design ERROR: holding callback to wait on computation or slow I/O.
    byte[] report = remoteServiceCallAndWait();
    saveReportToDisk(report);
});
~~~

This is an illustrative anti-pattern lacking helper definitions. Instead, the callback should record/update minimal I/O state, **dispatch heavy work to a bounded executor**, and once the worker finishes, send results back to the event loop via queue + `wakeup`. Avoid letting workers directly mutate buffers or attachments accessed concurrently by the event loop without ownership rules.

**Do not hold an app monitor while waiting for a worker**, and do not let a worker hold an app monitor and call `selector.close` concurrently with a callback that might request that exact monitor.

## 11. Proper exception handling and shutdown

### 11.1. Exceptions from callbacks propagate out of select

Per `Selector.select(action)` documentation, **exceptions thrown by the action are propagated to the caller**. Because `Consumer<SelectionKey>` cannot directly declare `throws IOException`, code typically chooses one of two approaches:

- Handle the `IOException` inside the callback, cancel the key / close the channel and log appropriately, if the error pertains only to that connection.
- Wrap it in `UncheckedIOException` or a custom unchecked exception for the event-loop layer to handle, if selection/loop termination is needed.

Structural example:

~~~java
try {
    selector.select(key -> {
        try {
            handleReady(key); // This method may throw IOException.
        } catch (IOException e) {
            throw new java.io.UncheckedIOException(e);
        }
    });
} catch (java.io.UncheckedIOException e) {
    // Decide log/close/retry per event-loop policy.
    System.err.println(e.getCause());
}
~~~

This is an **illustrative snippet inside a method declaring `throws IOException`**, needing `handleReady` defined and `selector` owned by outer code.

Never silently swallow an exception and assume data was handled cleanly. If a callback throws after reading partial data, maintain proper state/cleanup; never assume automatic rollback exists.

### 11.2. Closing the selector inside a callback

The Javadoc permits the action to close the selector, but specifies **`ClosedSelectorException` is thrown when the callback completes**. Thus:

~~~java
selector.select(key -> {
    selector.close(); // Should not be the default shutdown path.
});
~~~

This illustrates an approach to avoid. Even though `close` is callable, it is not a "normal return from select" and can invalidate associated keys/channels.

A cleaner lifecycle design is to **signal stop, call wakeup from the managing thread if needed, exit the loop, and close the selector in `try-with-resources` / cleanup block**. Closing the selector does not mean every application channel closes cleanly according to business rules; manage channel resources explicitly.

### 11.3. Cancelling keys or closing channels inside callbacks

`key.cancel()` and `key.channel().close()` **are permitted**. After cancelling a key, do not call `key.readyOps()` or `key.interestOps()` as if it were still valid. Key cancellation is a deregistration request processed during selection; do not use a cancelled key to initiate subsequent I/O.

Callbacks can still arrive for a key cancelled **before the action runs** due to a race. That is why the contract always demands careful `isValid()` checks and handling close/cancel races.

## 12. False assumptions that easily cause bugs

| False assumption | Reality per API contract | How to handle |
| --- | --- | --- |
| "Callback runs on a separate thread so it can wait arbitrarily." | Callback runs inside selection call while selector and selected-key set are synchronized | Keep callback short; offload heavy work to workers |
| "Because Java monitors are reentrant, nested `selectNow` is safe." | `Selector` selection **is not guaranteed reentrant** | Let the outer loop make the next select call |
| "All key operations are forbidden inside callbacks." | `cancel`, closing channels, changing `interestOps` are allowed | Use intentionally; check validity and state |
| "Changing `interestOps` takes effect immediately in current selection." | Changes made while select is running take effect on the next selection | Record state and return to event loop |
| "Callback runs at most once per key." | May run multiple times for one key with different ready bits | Never tie non-idempotent side effects to invocation count |
| "`select(action)` always leaves `selectedKeys()` empty." | Default implementation does not promise empty set on completion | Do not use selected-key set in callback flow |
| "Receiving a callback guarantees the key is valid." | Key may be cancelled/closed before action runs or mid-execution | Check `isValid` and catch races as needed |
| "Ready means full message read / full buffer written." | Readiness is a hint that can go stale; non-blocking I/O can be partial or 0 | Store state and process incrementally |
| "`synchronized(appLock)` then `selector.close` from another thread is harmless." | Can invert lock order and deadlock | Use command queue, wakeup, and single owner |
| "`wakeup` immediately aborts a running callback." | Affects a waiting or next selection, **does not preempt running callback** | Never design assuming preemption |
| "Return value equals number of callback runs." | Return value is **distinct keys** consumed | Measure the actual metric needed |
| "Thread-safe `Selector` implies thread-safe `selectedKeys`." | Selected-key set is not generally thread-safe | Avoid arbitrary multi-thread access/mutation |
| "Ignoring exceptions in callback keeps event loop healthy." | Errors can leave connection state inconsistent | Define error policy, cleanup, and monitoring |

## 13. Exercises and scenario Q&A

**Scenario A — Nested select:** you have `selector.select(key -> selector.selectNow(other -> {...}))`. What is wrong?

**Answer:** creates reentrant selection on the same selector, whose result the API leaves unspecified. Finish the callback and execute the next select in the event loop.

**Scenario B — Worker waiting on lock:** the event loop runs a callback and acquires `appLock`. A worker holds `appLock` and calls `selector.close()`. What can happen?

**Answer:** deadlock from monitor order inversion. Never acquire app locks in callbacks if another thread holds that lock while waiting on the selector; coordinate via queues/wakeup or explicit ownership.

**Scenario C — Changing interest:** inside the callback, `key.interestOps(SelectionKey.OP_READ)` sets interest solely to reading. Can we expect the key to be re-selected immediately in **the same select** because of that change?

**Answer:** No. Interest-set changes during selection are observed on the next selection pass.

**Scenario D — Key cancellation:** a callback receives a key with `key.isValid()==false`. Is this a JDK bug?

**Answer:** Not necessarily; when a key is cancelled or interest changed before the action runs, the implementation may still invoke the action for an invalid key. Callbacks must handle this case.

**Scenario E — Blocking in callback:** a callback invokes a synchronous database API taking several seconds. Will other channels be served on time?

**Answer:** Low latency cannot be maintained while the callback holds the event-loop thread and selector monitors. Offload blocking work to a bounded executor and return results to the event loop upon completion.

**Scenario F — Counting callbacks:** a key has both `OP_READ` and `OP_WRITE`, and the callback runs twice. Must `select(action)` return 2?

**Answer:** No. The API returns **distinct keys** consumed; it may return 1 even when one key triggers multiple callback calls.

**Scenario G — Closing selector:** the callback calls `selector.close()` and finishes normally. Should we expect `select` to return 0?

**Answer:** No. The Javadoc specifies `ClosedSelectorException` is thrown when the action closes the selector and completes.

### High-value verification checklist

- [ ] Callback does not call nested `select`/`selectNow` on the same selector.
- [ ] No `sleep`, `join`, `Future.get` wait, synchronous networking, or long CPU work inside callbacks.
- [ ] No two threads acquire app lock and selector monitor in opposite orders.
- [ ] Callback checks invalid keys, `CancelledKeyException`, EOF/0/partial I/O.
- [ ] Interest-set updates are verified on **the next selection pass**, not assumed immediate.
- [ ] Does not rely on one callback per key, key ordering, or `selectedKeys().isEmpty()` after `select(action)`.
- [ ] Paths exist for handling `IOException`/`UncheckedIOException`/`ClosedSelectorException` and cleaning up resources.
- [ ] Policies exist for backpressure, bounded callback work, and event-loop shutdown.
- [ ] Code is tested using target JDK APIs (Java 11+), avoiding internal JDK classes or obsolete mechanisms.

## 14. Designing efficient callbacks as programs scale

A well-structured callback generally follows this flow:

~~~text
Selector.select(action)
    └── action(key)
         ├── if (!key.isValid()) return
         ├── read ready bits
         ├── perform bounded non-blocking I/O
         ├── update connection state / interestOps
         ├── enqueue blocking or heavy work if needed
         └── return quickly
             ↓
         next select iteration
~~~

When scaling to many connections, per-connection state can be attached via `key.attach(...)` and retrieved with `key.attachment()`. Confining state mutations to the event-loop thread simplifies synchronization. If workers genuinely must share state, explicit synchronization or message passing is still required. Having an `attachment` **does not automatically make everything inside thread-safe**.

For output buffers, enabling and clearing `OP_WRITE` should track whether the queue has data. When the buffer is empty, clear `OP_WRITE` to prevent repeated "writable events". When a worker produces a response, enqueue data for the event loop, enable `OP_WRITE`, and call `wakeup` if the selector may be blocked.

For input parsing, bound bytes/work per callback so one busy connection does not starve others. If processing cannot finish in one pass, keep the remainder in connection state and continue on the appropriate event or scheduling policy. Avoid unbounded `while(true) read(...)` loops inside callbacks.

## Official and current references

- [`Selector` — Java SE 11](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/channels/Selector.html) — `select(Consumer)` methods, callback synchronization, non-reentrant selection, closing/cancelling keys, and selected-key set defaults.
- [`Selector` — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/channels/Selector.html) — cross-reference for callback contract on modern JDKs.
- [`SelectionKey` — Java SE 11](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/channels/SelectionKey.html) — `isValid`, `interestOps`, `readyOps`, `CancelledKeyException`, `interestOpsAnd`/`interestOpsOr`.
- [`SelectableChannel` — Java SE 11](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/channels/SelectableChannel.html) — switching to non-blocking before register and blocking-mode rules.
- [`Pipe` — Java SE 11](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/channels/Pipe.html) — source and sink used in runnable examples.
- [`ConcurrentLinkedQueue` — Java SE 11](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/concurrent/ConcurrentLinkedQueue.html) — thread-safe queue illustrating coordination with `wakeup`.

**Key takeaway:** `Selector.select(Consumer)` is a callback API **executed inside the selector's synchronized region**. Never call nested select on the same selector; keep actions short and non-blocking; cancelling keys, closing channels, and updating `interestOps` are allowed, but you must handle next-round visibility, invalid keys, and exceptions. Offload slow work to workers and pass results back to the event loop via controlled mechanisms and `wakeup`.