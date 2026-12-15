# Modifying the interest set across multiple threads in Java 11 Selector

**Parent topic:** Selector callback  
**Scope:** Java NIO, `Selector`, `SelectionKey`, multi-threaded `interestOps` updates, `wakeup()`, `select(Consumer)` callbacks, and safe event-loop design.

An NIO system typically has one thread waiting for events on a `Selector`, while multiple worker threads process business logic or produce outbound data. A worker may request enabling `OP_WRITE` when a new payload arrives; the selector needs to disable `OP_WRITE` once flushed. On the inbound side, the system may temporarily disable `OP_READ` under overload and re-enable it once workers catch up.

The challenge is not a simple bitwise OR. Threads can update the same `SelectionKey` while `select()` is waiting, a callback is running, or a connection has closed. To apply this properly, you must understand the **interest set**, **ready set**, when the selector observes updates, atomicity of bit updates, and how to wake the loop. Java 11 added APIs that remain useful on modern JDKs: `SelectionKey.interestOpsOr(int)`, `interestOpsAnd(int)`, and the `Selector.select(Consumer<SelectionKey>)` overloads.

## 1. Concepts to distinguish

Each `SelectionKey` represents the registration of a `SelectableChannel` with a `Selector`. A key holds two important bit masks:

| Set | API | Meaning | Modified by |
|---|---|---|---|
| **Interest set** | `key.interestOps()` | I/O operations the application wants monitored | Application via `interestOps(int)`, `interestOpsOr`, `interestOpsAnd` |
| **Ready set** | `key.readyOps()`, `key.isReadable()`, `key.isWritable()` | Operations the selector just detected as ready | Selection operation; application never writes the ready set directly |

A third, application-level state set is needed: **connection business state**, such as whether the output queue still has data, how many bytes the protocol parser is awaiting, whether the connection is closing, or whether workers can accept new work. An interest bit **does not replace** that business state.

Common bits:

| Bit | Suitable channel types | Scenario |
|---|---|---|
| `SelectionKey.OP_READ` | `SocketChannel`, `Pipe.SourceChannel` | Monitor readability |
| `SelectionKey.OP_WRITE` | `SocketChannel`, `Pipe.SinkChannel` | Outbound data pending, wait to write more |
| `SelectionKey.OP_CONNECT` | `SocketChannel` | Wait for non-blocking connect completion |
| `SelectionKey.OP_ACCEPT` | `ServerSocketChannel` | Accept incoming connections |

Choose bits according to `channel.validOps()`. Calling `interestOpsOr(OP_ACCEPT)` on a `SocketChannel` is invalid and throws `IllegalArgumentException`. On `Pipe.SourceChannel`, only `OP_READ` is valid.

**Interest is not readiness.** For example, a key registered with `OP_READ` can still have `readyOps() == 0` because no selection has reported readable data yet. Readiness is also only a point-in-time hint, not a guarantee that subsequent `read` or `write` calls will complete immediately.

## 2. Timing rules when multiple threads share a Selector

Java SE 11 documentation defines rules that remain true in modern Java:

1. A `SelectionKey` is safe for use by multiple threads per the class contract. However, business-state decisions and objects inside `attachment()` must still be synchronized by the application.
2. A selection operation uses the interest set present **at the time the operation starts**. Interest changes made while selection is in progress do not affect that pass; they are considered on **the next selection operation**.
3. `Selector` and `selector.keys()` support concurrent multi-thread access, whereas `selector.selectedKeys()` is **not** a concurrent set safe for arbitrary multi-thread mutation or iteration.
4. Other threads can call `key.cancel()` or close channels at any time. A key's presence in a selector set does not prove the key is still `isValid()` or the channel is still open.
5. `selector.wakeup()` causes a blocking selection to return early, or causes the next selection to return immediately if none is waiting; multiple wakeups before one selection pass coalesce.

Visualize the timeline:

```text
Selector thread                         Worker thread
---------------                         -------------
select() begins with OP_READ
                                        Adds payload to output queue
                                        Requests enabling OP_WRITE
                                        selector.wakeup()
select() returns (possibly 0 keys)
Reads request, updates interest
Begins next select pass
Uses OP_READ + OP_WRITE
Callback receives new readiness
```

Do not assume the callback of **the currently running select pass** sees the newly changed `OP_WRITE` bit. The change takes effect on the next pass per the API contract. `wakeup()` helps the loop get to the next pass promptly; it does not supply data itself, does not make a channel ready, and does not invoke callbacks directly.

### Enabling OP_WRITE does not mean writing is complete

`key.interestOpsOr(OP_WRITE)` only registers interest. When the callback reports writable, `SocketChannel.write(buffer)` may write only **partially** or return 0 on a non-blocking channel. Retain unfinished `ByteBuffer` state, keep writing when ready, and disable WRITE once the queue is genuinely empty.

## 3. Three operations for modifying the interest set

### 3.1 Replacing the entire mask with `interestOps(int)`

```java
key.interestOps(SelectionKey.OP_READ | SelectionKey.OP_WRITE);
```

Suitable when a single thread manages interest or code strictly controls update ordering. Because this method **replaces the entire mask**, the following read-modify-write pattern risks lost updates if multiple workers run concurrently:

```java
// Prone to lost updates when multiple threads run concurrently:
key.interestOps(key.interestOps() | SelectionKey.OP_WRITE);
```

For example, A and B both read an initial mask of `0`. A computes `OP_READ`, B computes `OP_WRITE`; if B writes after A, only WRITE remains. Individual call validity **does not** make the "read then write" sequence atomic.

### 3.2 Enabling bits with `interestOpsOr(int)`

```java
int before = key.interestOpsOr(SelectionKey.OP_WRITE);
```

Introduced in Java 11, this performs bitwise OR with the current mask atomically with respect to concurrent `interestOpsOr` and `interestOpsAnd` calls. It preserves other bits. `before` receives **the old mask**, not the post-update mask. Bits outside `channel.validOps()` throw `IllegalArgumentException`. Cancelled keys throw `CancelledKeyException`.

### 3.3 Clearing bits with `interestOpsAnd(int)`

```java
int before = key.interestOpsAnd(~SelectionKey.OP_WRITE);
```

Bitwise AND with the complement of WRITE **clears only OP_WRITE**, leaving any READ or CONNECT bits untouched. `before` is also the old mask. `interestOpsAnd` does not throw `IllegalArgumentException` just because the AND mask contains bits unsupported by the channel; the API permits `~OP_WRITE` to clear bits. Cancelled keys still throw `CancelledKeyException`.

**Limits of atomicity:** `interestOpsOr/And` preserve individual bit toggles, yet they do not arbitrate **business conditions** when one thread wants to enable WRITE while another wants to disable WRITE. The final outcome depends on execution order. When queued data and enable/disable decisions must stay consistent, it is better for one event-loop owner to manage both the output queue and interest bits.

Nor should you assume mask-overwriting `interestOps(int)` participates in the same atomic transaction with Or/And calls; Javadoc guarantees atomicity only for Or/And **with each other**.

## 4. Coordinating workers and `selector.wakeup()`

There are two adoption styles.

**Approach A — multiple threads update bits independently:** a worker pushes data to a safe queue, calls `key.interestOpsOr(OP_WRITE)`, then `selector.wakeup()`. Appropriate when the app has clear ownership and lifecycle rules without queue-decision races; cancelled keys must be handled. This is an excerpt requiring valid `key` and `selector` variables:

```java
outboundQueue.add(payload);
key.interestOpsOr(SelectionKey.OP_WRITE);
selector.wakeup();
```

**Approach B — workers submit commands, a single selector-owning thread executes them:** workers never touch keys directly; they enqueue tasks to a safe queue and call wakeup. The selector thread drains tasks before each `select`:

```java
// Worker:
commands.add(() -> key.interestOpsOr(SelectionKey.OP_WRITE));
selector.wakeup();
```

```java
// Selector thread (structural excerpt):
while (running) {
    Runnable command;
    while ((command = commands.poll()) != null) {
        command.run();
    }
    if (!running) break;
    selector.select(callback);
}
```

These snippets **are not standalone programs**: `outboundQueue`/`payload`/`commands`/`running`/`selector`/`callback` must be declared with a clear thread-safety policy. The complete program in section 5 uses Approach B.

**Correct required order:** enqueue first, then `wakeup()`. If wakeup occurs before the event loop enters `select`, the API ensures the next select returns immediately (unless a `selectNow` consumes the wakeup in between). This prevents a lost-wakeup race where the loop goes to sleep right after a worker enqueues a task.

**Do not count wakeups:** calling `wakeup` multiple times between two selection passes has the same effect as calling it once. The queue holds the tasks, not a wakeup counter. `select()` returning 0 keys after a wakeup is completely normal.

## 5. Runnable example — command queue and selector callback across two threads

This program uses `Pipe`, avoiding network dependencies, and Java 11's `select(Consumer<SelectionKey>)`. `Pipe.SourceChannel` monitors `OP_READ`. Main acts as the worker: it enqueues a command to enable READ, wakes the selector, waits for confirmation that the command ran, and then sends byte 65. The callback reads the byte, disables READ, and signals completion. Latches verify execution order; the 5-second timeout is merely a diagnostic guard against bugs, **not a delay the algorithm relies on**.

Save as **`SelectorInterestDemo.java`**:

```java
import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.ByteBuffer;
import java.nio.channels.Pipe;
import java.nio.channels.SelectionKey;
import java.nio.channels.Selector;
import java.util.Queue;
import java.util.concurrent.ConcurrentLinkedQueue;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicReference;

public class SelectorInterestDemo {
    static void await(CountDownLatch latch, String step)
            throws InterruptedException {
        if (!latch.await(5, TimeUnit.SECONDS)) {
            throw new IllegalStateException("Timeout: " + step);
        }
    }

    public static void main(String[] args) throws Exception {
        Pipe pipe = Pipe.open();
        try (Selector selector = Selector.open();
             Pipe.SourceChannel source = pipe.source();
             Pipe.SinkChannel sink = pipe.sink()) {

            source.configureBlocking(false);
            SelectionKey key = source.register(selector, 0);

            Queue<Runnable> commands = new ConcurrentLinkedQueue<>();
            AtomicBoolean running = new AtomicBoolean(true);
            AtomicReference<Throwable> failure = new AtomicReference<>();
            CountDownLatch enabled = new CountDownLatch(1);
            CountDownLatch received = new CountDownLatch(1);

            Thread eventLoop = new Thread(() -> {
                try {
                    while (running.get()) {
                        Runnable command;
                        while ((command = commands.poll()) != null) {
                            command.run();
                        }
                        if (!running.get()) break;

                        selector.select(selected -> {
                            if (!selected.isValid() || !selected.isReadable()) {
                                return;
                            }
                            ByteBuffer data = ByteBuffer.allocate(8);
                            try {
                                int count = source.read(data);
                                if (count > 0) {
                                    System.out.println("received="
                                            + Byte.toUnsignedInt(data.get(0)));
                                    selected.interestOpsAnd(
                                            ~SelectionKey.OP_READ);
                                    received.countDown();
                                }
                            } catch (IOException ex) {
                                throw new UncheckedIOException(ex);
                            }
                        });
                    }
                } catch (Throwable error) {
                    failure.set(error);
                    enabled.countDown();
                    received.countDown();
                }
            }, "selector-loop");
            eventLoop.start();

            try {
                commands.add(() -> {
                    key.interestOpsOr(SelectionKey.OP_READ);
                    System.out.println("read-enabled="
                            + ((key.interestOps() & SelectionKey.OP_READ) != 0));
                    enabled.countDown();
                });
                selector.wakeup();

                await(enabled, "enable");
                if (failure.get() != null) {
                    throw new IllegalStateException(failure.get());
                }

                sink.write(ByteBuffer.wrap(new byte[]{65}));
                await(received, "receive");
                if (failure.get() != null) {
                    throw new IllegalStateException(failure.get());
                }
                System.out.println("read-enabled-after="
                        + ((key.interestOps() & SelectionKey.OP_READ) != 0));
            } finally {
                running.set(false);
                selector.wakeup();
                eventLoop.join(5000);
            }

            if (eventLoop.isAlive()) {
                throw new IllegalStateException("Event loop did not stop");
            }
            System.out.println("selected-keys="
                    + selector.selectedKeys().size());
        }
    }
}
```

Compile and run on JDK 11 or a newer JDK supporting `--release 11`:

```bash
javac --release 11 -encoding UTF-8 SelectorInterestDemo.java
java SelectorInterestDemo
```

Program output on normal completion:

```text
read-enabled=true
received=65
read-enabled-after=false
selected-keys=0
```

**Explanation:**

1. `source.register(selector, 0)` registers the non-blocking source without monitoring any events yet.
2. The task enabling `OP_READ` runs on the selector thread; latch `enabled` confirms completion before main sends byte 65.
3. The `select(Consumer)` callback receives the ready key, reads byte 65, and calls `interestOpsAnd(~OP_READ)`.
4. Subsequent selection passes do not monitor READ for this key until the application re-enables it. Main prints `read-enabled-after=false` only after the callback counts down `received`.
5. `selected-keys=0` because callback overloads **do not add** keys to `selectedKeys()`. Main reads the set size only after `eventLoop` has terminated to avoid concurrent access.
6. The `finally` block sets `running` to false, wakes the selector, and calls `join` to close resources in proper order.

The example handles a single byte for deterministic stdout. In real systems, you must handle partial reads, EOF, I/O errors, repeated callbacks, and shutdown when no connections remain; do not treat allocating a `ByteBuffer` per callback as a default optimization.

## 6. Runnable example — two workers modifying two bits concurrently

The next example tests **mask atomicity** specifically without performing TCP connections or I/O. A `SocketChannel` is created in non-blocking mode and registered with interest 0; two workers enable READ and WRITE nearly simultaneously using `interestOpsOr`. Because they avoid `interestOps(key.interestOps() | bit)`, they do not overwrite each other's bits.

Save as **`AtomicInterestDemo.java`**:

```java
import java.nio.channels.SelectionKey;
import java.nio.channels.Selector;
import java.nio.channels.SocketChannel;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;

public class AtomicInterestDemo {
    static Thread adder(String name, SelectionKey key, int operation,
                        CountDownLatch ready, CountDownLatch start,
                        AtomicReference<Throwable> failure) {
        return new Thread(() -> {
            try {
                ready.countDown();
                if (!start.await(5, TimeUnit.SECONDS)) {
                    throw new IllegalStateException("Start timeout");
                }
                key.interestOpsOr(operation);
            } catch (Throwable ex) {
                failure.compareAndSet(null, ex);
            }
        }, name);
    }

    public static void main(String[] args) throws Exception {
        try (Selector selector = Selector.open();
             SocketChannel channel = SocketChannel.open()) {
            channel.configureBlocking(false);
            SelectionKey key = channel.register(selector, 0);

            CountDownLatch ready = new CountDownLatch(2);
            CountDownLatch start = new CountDownLatch(1);
            AtomicReference<Throwable> failure = new AtomicReference<>();

            Thread read = adder("enable-read", key, SelectionKey.OP_READ,
                    ready, start, failure);
            Thread write = adder("enable-write", key, SelectionKey.OP_WRITE,
                    ready, start, failure);

            read.start();
            write.start();
            if (!ready.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Workers not ready");
            }
            start.countDown();
            read.join(5000);
            write.join(5000);
            if (read.isAlive() || write.isAlive() || failure.get() != null) {
                throw new IllegalStateException("Worker failure",
                        failure.get());
            }

            int expected = SelectionKey.OP_READ | SelectionKey.OP_WRITE;
            if (key.interestOps() != expected) {
                throw new AssertionError("Lost interest bit");
            }
            System.out.println("both-bits=true");

            int old = key.interestOpsAnd(~SelectionKey.OP_WRITE);
            System.out.println("previous-had-write="
                    + ((old & SelectionKey.OP_WRITE) != 0));
            System.out.println("read-only="
                    + (key.interestOps() == SelectionKey.OP_READ));

            try {
                key.interestOpsOr(SelectionKey.OP_ACCEPT);
                throw new AssertionError("OP_ACCEPT unexpectedly accepted");
            } catch (IllegalArgumentException expectedError) {
                System.out.println("unsupported-op-rejected=true");
            }
        }
    }
}
```

```bash
javac --release 11 -encoding UTF-8 AtomicInterestDemo.java
java AtomicInterestDemo
```

```text
both-bits=true
previous-had-write=true
read-only=true
unsupported-op-rejected=true
```

Enabling READ and WRITE can run in either order; because they OR distinct bits, the final result must hold **both**. `old` from `interestOpsAnd` includes WRITE, even though the post-call mask retains only READ. Finally, `OP_ACCEPT` is rejected because it is not in SocketChannel's `validOps`.

Do not infer from this output that the socket is ready to read or write. In the demo, the socket is unconnected and **never calls `select`**; this is purely a standalone test of interest-set operations. To make a blocked selector notice changes promptly, a `wakeup` strategy is still required.

## 7. Cancelled keys: checking state and handling errors

`key.cancel()` makes the key invalid immediately. Closing the channel or closing the selector also invalidates the key; deregistration finishes during a selection operation. A worker might still hold a key for a closed connection, so late tasks must be guarded.

Standalone runnable example — **`KeyStateDemo.java`**:

```java
import java.nio.channels.Pipe;
import java.nio.channels.SelectionKey;
import java.nio.channels.Selector;

public class KeyStateDemo {
    public static void main(String[] args) throws Exception {
        Pipe pipe = Pipe.open();
        try (Selector selector = Selector.open();
             Pipe.SourceChannel source = pipe.source();
             Pipe.SinkChannel sink = pipe.sink()) {
            source.configureBlocking(false);
            SelectionKey key = source.register(selector, SelectionKey.OP_READ);

            System.out.println("initial-read-interest="
                    + ((key.interestOps() & SelectionKey.OP_READ) != 0));
            System.out.println("initial-ready-ops=" + key.readyOps());

            key.interestOpsAnd(~SelectionKey.OP_READ);
            System.out.println("after-disable=" + key.interestOps());

            key.cancel();
            System.out.println("valid-after-cancel=" + key.isValid());

            try {
                key.interestOpsOr(SelectionKey.OP_READ);
                throw new AssertionError("Expected CancelledKeyException");
            } catch (java.nio.channels.CancelledKeyException expected) {
                System.out.println("cancelled-update-rejected=true");
            }
        }
    }
}
```

```bash
javac --release 11 -encoding UTF-8 KeyStateDemo.java
java KeyStateDemo
```

```text
initial-read-interest=true
initial-ready-ops=0
after-disable=0
valid-after-cancel=false
cancelled-update-rejected=true
```

`readyOps() == 0` initially is correct: a newly registered key has an empty ready set even though its interest contains READ. `isValid()` helps skip operations on cancelled keys, yet another thread can cancel **immediately after the check**; never treat a validity check as a permanent lock. Manage connection lifecycles in the owner thread and handle `CancelledKeyException` from late tasks per policy instead of crashing the entire event loop.

## 8. `select(Consumer)` callbacks and concurrency limits

Java 11 adds these overloads:

- `selector.select(Consumer<SelectionKey> action)`.
- `selector.select(Consumer<SelectionKey> action, long timeout)`.
- `selector.selectNow(Consumer<SelectionKey> action)`.

These run the action for ready keys **without adding keys to the selected-key set**. A single key can cause the action to run **multiple times in one selection** if multiple readiness categories are dispatched as separate bit subsets. Callbacks must process the bits provided on each call without implicitly assuming "exactly one callback per key".

**Locking concern:** Java 11 documentation states that the action of `select(Consumer)` runs while synchronized on the selector itself and the selected-key set. Therefore:

1. Keep callbacks short; avoid blocking HTTP calls, DB transactions, `Future.get()`, `Thread.join()`, or heavy CPU work inside callbacks.
2. Do not make **nested `select(...)` calls on the same selector** inside the action; selection has no general reentrant contract and may exhibit implementation-dependent behavior.
3. Avoid lock-order inversion: a worker holding application lock A while waiting on the selector, while a callback holds selector locks and waits on A. Asynchronous work queues are usually much cleaner.
4. Callbacks **are allowed** to change interest, cancel keys, or close channels, though not all previously prepared readiness immediately vanishes; check actual state.
5. `SelectionKey.attachment()` can hold a connection-state object, yet mutable fields inside attachments **are not automatically thread-safe**. Use thread confinement, immutable messages, or deliberate synchronization.

Do not equate callback count with `wakeup` count. Wakeup merely makes selection return; callbacks run when channels are ready per interest. When no channel is ready, `select` can return 0.

## 9. Applying to `OP_WRITE` and backpressure

### 9.1 Enabling WRITE at the right time

Sockets typically report writable whenever send-buffer space exists. If `OP_WRITE` stays enabled even with no outbound payload, the event loop can continuously receive readiness and spin idly, spiking CPU.

A typical state machine:

1. **Empty queue:** `OP_WRITE` disabled.
2. **Worker has payload:** enqueue payload with proper ordering and safe publication.
3. **Request update:** enqueue a command to enable `OP_WRITE` on the owner thread; call `wakeup()`.
4. **Writable callback:** write from the head buffer of the queue. A single `channel.write(buffer)` may write partially or return 0; keep incomplete buffers.
5. **Data remains:** keep monitoring WRITE. **No data remains:** disable WRITE.

To avoid the race where "a worker just enqueued data while the callback disables WRITE based on a stale empty snapshot", place enqueue/enable and drain/disable under one explicit ordering contract—ideally letting the selector owner manage both queue and bits. `interestOpsOr/And` ensure atomic bit updates, **not** an automatically sound network state machine.

### 9.2 Pausing and resuming READ

When a worker pool is overloaded, a connection can temporarily disable `OP_READ`. Once workers finish backlog and can accept more work, enqueue a task to enable `OP_READ` and call wakeup. This acts as application-level **backpressure**.

Disabling READ **does not** discard bytes already sitting in the socket buffer or immediately stop the peer from sending. Parsers must retain partially read data and protocol framing without losing message boundaries. Once OS receive buffers fill up, network flow control can slow down the peer.

### 9.3 Closing connections while workers still have tasks

A tricky case occurs when a key is cancelled inside a callback, yet a worker completes late and sends a command to enable WRITE. The event-loop owner must know the connection is `CLOSING/CLOSED` to discard the task or report a meaningful error. Touching `interestOps` anyway can throw `CancelledKeyException`; handle that error at the operation boundary and log the cause rather than silently swallowing all exceptions.

When multiple threads submit to the same queue, order is determined by actual enqueue timing; if business logic requires ordering by sequence ID, design explicit sequence/version checks. Atomic bit masks cannot substitute for message ordering.

## 10. Meaningful concurrency testing

Never use `Thread.sleep(100)` hoping worker and selector "had enough time to run". Use latches/barriers or explicit state checkpoints to control test conditions. Your test matrix should include:

| Case | Condition | Expected result |
|---|---|---|
| Two workers concurrently add READ and WRITE | `interestOpsOr` from two threads | Both bits present |
| Clear one bit | Mask READ and WRITE, then `interestOpsAnd(~WRITE)` | READ remains, WRITE cleared |
| Invalid bit call | OP_ACCEPT on SocketChannel | `IllegalArgumentException` |
| Cancelled key | `cancel` then `interestOpsOr` | `CancelledKeyException` |
| Before select | Key has READ interest | `readyOps() == 0` |
| Enqueue then wakeup | Selector waiting | Task runs; may return zero ready keys |
| Worker changes interest during select | Update mask and wakeup | Next selection pass sees new interest |
| Worker sends multiple payloads | Queue and WRITE toggle | No lost messages, no busy-spin |
| Channel writes partially | `write` returns fewer bytes than `remaining` | Remaining buffer preserved correctly |
| Worker finishes after close | Late task for invalid key | Does not crash event loop; handled per policy |
| Shutdown while selector blocks | Toggle running, wakeup, join | Event loop stops and resources close |

A stable test verifies **business outcomes** without hardcoding scheduler timing: select calls may return 0 after wakeup; readiness may be delivered on a later iteration; I/O completion has no real-time guarantees. Test timeouts only detect hangs or broken flows, not thread ordering.

`Pipe` works well for network-free READ tests; `SocketChannel` can verify valid READ/WRITE masks; TCP integration tests must properly manage resources and real connections per contract.

## 11. Common mistakes

| Mistake | Impact | Fix |
|---|---|---|
| `key.interestOps(key.interestOps() | bit)` across threads | Lost update, drops another thread's bit | Use `interestOpsOr/And` or single owner thread |
| Assuming bit change affects current select immediately | Readiness misses expectation | Design for the next selection pass |
| Forgetting wakeup when fast reaction is needed | Selector stays blocked with old interest | Enqueue/update mask then wakeup |
| Treating wakeup as an event queue | Signals coalesce, carry no payload | Queue/state is the source of truth |
| Confusing `readyOps` with `interestOps` | Checking wrong thing vs. registered interest | Read proper mask and distinguish readiness |
| Leaving WRITE enabled for entire lifecycle | Continuous callbacks, high CPU | Enable only when output is pending |
| Directly iterating `selectedKeys()` from workers | Set is not thread-safe | Use callbacks or proper API synchronization |
| Blocking or nested select inside callbacks | Deadlock / undefined behavior | Keep callbacks short; offload work to workers |
| Blindly trusting `isValid()` before updating | Key can be cancelled right after check | Clear ownership; handle invalid-key errors |
| Using bit outside `validOps()` | `IllegalArgumentException` | Check channel type and mask |
| Worker mutates `ByteBuffer` currently being sent by selector | Position/content race, corrupted message | Transfer ownership or synchronize |
| Writing all bytes in a single `write` call | Drops data on partial write | Retain buffer and OP_WRITE |
| Swallowing all callback exceptions | Hard to debug, silent connection drops | Handle and log specific errors |

## 12. Self-check exercises (with answers)

**1.** Two threads both read an initial interest of `0`; one intends to enable READ, the other WRITE, and both call `interestOps(int)`. Why can the result miss one bit?  
**Answer:** both operations read the same stale mask, and the last set call overwrites the entire mask. Use `interestOpsOr` or serialize execution on an owner thread.

**2.** Need to clear WRITE while keeping READ and CONNECT if present. What do you write?  
**Answer:** `key.interestOpsAnd(~SelectionKey.OP_WRITE)`. The method returns **the previous mask**.

**3.** A worker enables READ while the selector is inside `select`. Must the callback of that pass see READ?  
**Answer:** no. New interest is evaluated on the next selection pass.

**4.** A worker calls `selector.wakeup()`, yet `select()` returns 0. Is that an error?  
**Answer:** no. Wakeup does not create ready channels. The event loop must still drain tasks and process requests.

**5.** Why is `OP_WRITE` typically disabled when the outbound queue is empty?  
**Answer:** writable readiness can fire continuously, causing a busy loop.

**6.** `key.isValid()` returns true, and immediately afterward `interestOpsOr` throws `CancelledKeyException`. Is this a contradiction?  
**Answer:** no. Another thread can cancel the key between the two statements; that is a check-then-act race.

**7.** When using `select(Consumer)`, is the callback guaranteed to run only once per key in a single pass?  
**Answer:** no; readiness for multiple operations can be dispatched across multiple callback invocations. Never tie logic to a single-callback assumption.

**8.** Should a callback wait on a worker via `Future.get()` if that worker needs the event loop to do something first?  
**Answer:** no. The callback holds selection-related locks, and waiting back on it can deadlock. Dispatch asynchronously, and when the worker finishes, enqueue a task and call wakeup.

**9.** `interestOpsOr(OP_WRITE)` and `interestOpsAnd(~OP_WRITE)` are atomic—is that enough to guarantee no outbound message is missed?  
**Answer:** not enough. They are atomic on the mask, yet can conflict with enqueue/disable ordering. Both queue state and bits must follow a single ordering contract.

## 13. Official and applicable documentation

- [Java SE 11 — Selector](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/channels/Selector.html): concurrency, `wakeup`, `select(Consumer)`, and key sets.
- [Java SE 11 — SelectionKey](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/channels/SelectionKey.html): interest/ready, `interestOpsOr`, `interestOpsAnd`, `cancel`, `OP_*` bits.
- [Java SE 11 — SelectableChannel](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/channels/SelectableChannel.html): `validOps`, `register`, non-blocking.
- [Java SE 11 — Pipe](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/channels/Pipe.html): creating event sources for testing.
- [Java SE 11 — SocketChannel](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/channels/SocketChannel.html): READ/WRITE/CONNECT and partial I/O.
- [Java SE 11 — ConcurrentLinkedQueue](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/concurrent/ConcurrentLinkedQueue.html): passing tasks across threads.

**Practical rule:** Clearly define **who publishes data**, **who decides interest**, and **when to wake the selector**. For independent bits, use Java 11 atomic operations; for connection state and message ordering, having the selector owner drain a queue and select in a loop is the easiest approach to reason about.