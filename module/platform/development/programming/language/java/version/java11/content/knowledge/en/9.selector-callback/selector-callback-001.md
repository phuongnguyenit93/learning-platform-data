# `Selector.select(Consumer<SelectionKey>)` — handling I/O events with callbacks (Java 11+)

## 1. The problem: knowing when a channel is ready to read/write

In Java NIO, a `Selector` monitors multiple `SelectableChannel` instances. Instead of creating a separate waiting thread for each connection, a program typically registers the operations it wants to track, waits for the operating system to report **readiness**, and then handles the appropriate channel. Each registration is represented by a `SelectionKey`.

Since **Java 11**, `java.nio.channels.Selector` adds the overload:

~~~java
int select(java.util.function.Consumer<SelectionKey> action)
        throws IOException;
~~~

This method lets you pass key-handling logic as a **callback** (`Consumer<SelectionKey>`). When a channel is ready for at least one operation in the key's `interestOps`, the selector invokes `action.accept(key)`. This is an **I/O readiness event dispatch** mechanism; the callback still runs on **the thread calling `select`**, and does not automatically spawn threads or turn `read`/`write` into background tasks.

Conceptual example:

~~~java
selector.select(key -> {
    if (key.isValid() && key.isReadable()) {
        // Read data from the corresponding channel.
    }
});
~~~

This is an **illustrative snippet**, not a standalone program; you still need to create the selector, register a non-blocking channel, handle `IOException`, and close resources.

The `select(Consumer)` method remains supported in current Java releases. It is an API option that coexists with traditional `select()` and `selectedKeys()`; using callbacks **does not change the non-blocking nature of channels or lifecycle management requirements**.

## 2. Components in a selection and handling cycle

Key classes and concepts:

| Component | Role |
| --- | --- |
| `Selector` | Monitors registered channels and selects ready keys |
| `SelectableChannel` | A channel that can be registered with a selector, such as `SocketChannel`, `ServerSocketChannel`, `DatagramChannel`, or `Pipe.SourceChannel` |
| `SelectionKey` | Associates a channel with a selector, storing `interestOps`, `readyOps`, and an optional `attachment` object |
| `Consumer<SelectionKey>` | Callback invoked with a selected key |
| `interestOps` | Operations the program is interested in, such as `OP_READ`, `OP_WRITE`, `OP_CONNECT`, `OP_ACCEPT` |
| `readyOps` | Operations reported ready in the current selection result |
| `wakeup()` | Requests a blocking select call, or the next select call, to return early according to contract |

A typical cycle:

~~~text
Open Selector and SelectableChannel
              |
              v
Channel.configureBlocking(false)
              |
              v
channel.register(selector, interestOps, attachment)
              |
              v
selector.select(key -> { ... })
              |
              v
Callback receives SelectionKey with matching readyOps
              |
              v
Check key.isValid(), key.isReadable()/isWritable() ...
              |
              v
Read/write on channel; manage buffers and interestOps
              |
              v
Loop back to select while continuing to serve
              |
              v
Close channel and selector at the end of lifecycle
~~~

**Registration requirement:** a `SelectableChannel` must be in **non-blocking mode** to register with a selector. `SocketChannel`, `ServerSocketChannel`, `DatagramChannel`, and `Pipe.SourceChannel` are examples; a standard `FileChannel` is **not** a `SelectableChannel` and cannot be registered with a selector.

## 3. Exact contract of `select(Consumer)`

API:

~~~java
int count = selector.select(key -> handle(key));
~~~

Important points:

1. **Blocking:** `select(action)` waits until at least one channel is selected, `wakeup()` is called, the thread is interrupted, or the selector is closed / another contract condition is met. There is no default timeout; when a time limit is needed, use `select(action, timeout)`.
2. **Selection by interest set:** the selector checks readiness for the operations registered in `key.interestOps()`, then passes the key to the callback. It does not process application data itself.
3. **The callback may be invoked more than once for the same key in a single selection:** if a channel is ready for multiple operations, the implementation is allowed to split the operations into distinct `readyOps` sets and invoke the callback multiple times for the same key. These sets do not repeat bits already received by the callback earlier in the same selection.
4. **The return value is the number of distinct keys handled**, which may be 0, and is **not necessarily the number of times the callback was invoked**. Do not treat the return value as a byte count or message count.
5. **Readiness is a hint about I/O capability, not a guarantee of specific progress:** a non-blocking `read` may return 0, read fewer bytes than requested, or return -1 when the peer closes its write side; a non-blocking `write` may write partially or 0. You must handle the actual results of the operation.
6. **Exceptions from the callback are propagated to the caller.** `Consumer.accept` does not declare checked `IOException`, so callback code must catch and decide how to handle it, such as wrapping it in `UncheckedIOException` or storing the error to handle outside the callback.
7. **The callback is invoked while synchronized on the selector and its selected-key set.** Avoid long or blocking work and avoid lock ordering that could cause deadlock; **do not call `select` again on the same selector inside the callback**, because reentrant selection is not consistently specified.

In multi-threaded systems, a key may have been cancelled or its interest set modified before the callback is invoked. The API documentation permits certain implementation-dependent scenarios, including invoking the callback with **a key that is no longer valid**. Therefore, check `key.isValid()` before calling `isReadable()`, `isWritable()`, or `readyOps()` if the application can cancel keys concurrently.

### The callback is triggered, but does it run in parallel automatically?

No. `Consumer<SelectionKey>` is **a function invoked synchronously within the selection operation**, not an `Executor`. This feature makes event loops cleaner to write, but does not by itself solve concurrency, backpressure, or CPU load distribution. If a callback performs heavy CPU processing or blocking I/O on another resource, the entire selector thread can be delayed.

## 4. The three callback overloads in Java 11+

| Method | Blocking | Behavior when no channel is ready |
| --- | --- | --- |
| `select(Consumer<SelectionKey> action)` | Yes, no timeout set | Waits for readiness, `wakeup`, interrupt, or API wake condition |
| `select(Consumer<SelectionKey> action, long timeout)` | Bounded if `timeout > 0` | Waits approximately the given milliseconds; `timeout == 0` means wait indefinitely |
| `selectNow(Consumer<SelectionKey> action)` | No | Returns immediately; key count may be 0 |

Example usage when building an event loop:

~~~java
// Wait up to about 2 seconds.
int processed = selector.select(this::handleKey, 2_000L);

// Check only channels that are ready right now.
int immediate = selector.selectNow(this::handleKey);

// Wait indefinitely until an event occurs or woken up.
int blocking = selector.select(this::handleKey);
~~~

The three lines above are **illustrative code** for a class that has a `handleKey(SelectionKey)` method and a valid `selector` object. `this::handleKey` is a **method reference** equivalent to passing a matching `Consumer<SelectionKey>`.

Limits to remember:

- `timeout > 0` is measured in **milliseconds**, and may return early due to `wakeup`, interrupt, or readiness. This is **not a hard real-time guarantee**.
- `timeout == 0` means **wait indefinitely**, not polling.
- `timeout < 0` throws `IllegalArgumentException`.
- `selectNow(action)` is non-blocking; this call also clears the effect of any previous unconsumed `wakeup()` per contract.
- Regardless of which overload is chosen, if no key is processed, the result can be **0**; do not treat every `0` as an error.
- `select(action)` should be placed in a lifecycle with a clear shutdown mechanism when used in a server, typically via a state flag combined with `wakeup()`/`close()`.

## 5. Complete example: receiving data from a `Pipe` using a callback

The example uses **an internal `Pipe`** instead of a network socket, so there is no need to open ports or depend on an external server. `Pipe.SourceChannel` supports `OP_READ`, which is sufficient to demonstrate the selector handling readiness and reading bytes.

Create the file **SelectorConsumerDemo.java**:

~~~java
import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.ByteBuffer;
import java.nio.channels.Pipe;
import java.nio.channels.SelectionKey;
import java.nio.channels.Selector;
import java.nio.charset.StandardCharsets;

public class SelectorConsumerDemo {
    public static void main(String[] args) throws IOException {
        Pipe pipe = Pipe.open();
        try (Pipe.SourceChannel source = pipe.source();
             Pipe.SinkChannel sink = pipe.sink();
             Selector selector = Selector.open()) {

            source.configureBlocking(false);
            source.register(selector, SelectionKey.OP_READ, "demoPipe");

            ByteBuffer payload =
                    ByteBuffer.wrap("PING".getBytes(StandardCharsets.UTF_8));
            while (payload.hasRemaining()) {
                sink.write(payload);
            }

            int selected = selector.select(key -> {
                if (!key.isValid() || !key.isReadable()) return;
                try {
                    ByteBuffer buffer = ByteBuffer.allocate(16);
                    int bytesRead = ((Pipe.SourceChannel) key.channel())
                            .read(buffer);
                    if (bytesRead > 0) {
                        buffer.flip();
                        byte[] data = new byte[buffer.remaining()];
                        buffer.get(data);
                        System.out.println("attachment=" + key.attachment());
                        System.out.println("received=" +
                                new String(data, StandardCharsets.UTF_8));
                    }
                } catch (IOException e) {
                    throw new UncheckedIOException(e);
                }
            });

            System.out.println("selected=" + selected);
            int afterDrain = selector.selectNow(key -> {
                System.out.println("unexpectedReady=" + key.readyOps());
            });
            System.out.println("afterDrain=" + afterDrain);
        }
    }
}
~~~

Compile with a JDK supporting Java 11:

~~~bash
javac --release 11 SelectorConsumerDemo.java
java SelectorConsumerDemo
~~~

**Program stdout in the tested environment** (JDK 24, default NIO provider):

~~~text
attachment=demoPipe
received=PING
selected=1
afterDrain=0
~~~

To make the example run reliably: register only **one** `SourceChannel` for `OP_READ`, write a small `PING` payload into `SinkChannel` **before** calling `select`, and read the full payload in the callback. `selectNow` then checks a second time and finds no more pending data.

**Step-by-step explanation:**

1. `Pipe.open()` creates two ends: `sink` for writing and `source` for reading.
2. `source.configureBlocking(false)` switches the source to non-blocking before `register`; if left in blocking mode, `register` is invalid.
3. `source.register(selector, OP_READ, "demoPipe")` registers read interest, along with an `attachment` so the callback has context.
4. The `while (payload.hasRemaining())` loop writes all four bytes; do not assume a single `write` call always writes all bytes for every channel.
5. `selector.select(key -> {...})` waits for readiness and invokes the lambda. The callback checks validity and `isReadable()`, reads bytes from the channel using `ByteBuffer`, and decodes UTF-8.
6. `bytesRead > 0` ensures the buffer is not treated as a new message when a non-blocking read returns 0 or EOF -1.
7. The result `selected=1` is the number of **distinct keys handled** in this selection, not the byte count. `afterDrain=0` shows that the immediate non-blocking selection right after draining the payload finds no ready keys in the test environment.
8. `try-with-resources` closes `source`, `sink`, and `selector` at the end; the callback does not close the selector while running.

The example uses a short payload to illustrate the mechanism. **In real network applications**, a single `read` is not guaranteed to receive a full message: you need a read loop, accumulation buffers, proper encoding decoding, and message framing protocols. Do not treat one callback invocation as one application message.

## 6. Comparison with `select()` and `selectedKeys()`

Before the callback overloads existed, the common pattern was to call `select()`, iterate over keys from `selectedKeys()`, and **remove each handled key from the set** so it would not remain in the selected-key set:

~~~java
int selected = selector.select();
if (selected > 0) {
    java.util.Iterator<SelectionKey> iter =
            selector.selectedKeys().iterator();
    while (iter.hasNext()) {
        SelectionKey key = iter.next();
        iter.remove(); // Remove from selected-key set after retrieving the key.
        if (key.isValid() && key.isReadable()) {
            // Handle the key's channel.
        }
    }
}
~~~

This is an **illustrative snippet**, which can be placed in code that already created a selector and registered channels; specific I/O handling must be added.

With Java 11+ callbacks:

~~~java
int selected = selector.select(key -> {
    if (key.isValid() && key.isReadable()) {
        // Handle the newly selected key directly.
    }
});
~~~

**Main difference:** According to the `Selector` contract, `select(action)`, `select(action, timeout)`, and `selectNow(action)` **perform the action without adding the selected keys to the selected-key set**. Applications generally do not need to iterate manually and call `iterator.remove()` for keys delivered by callback-based selection.

**Implementation note:** Java allows the default implementation of some callback overloads to **use the selected-key set as an intermediate step**, and the documentation states that this set **may or may not be empty when the call completes**. Moreover, if the program previously used traditional `select()` methods, the selected-key set might already contain entries. Therefore:

- **Do not rely on `selector.selectedKeys().isEmpty()` to infer whether callbacks were or were not invoked**.
- Do not treat the selected-key set as a log of all callbacks.
- When mixing both API styles on the same selector, understand and manage selected-key set state according to the exact contract.
- Traditional `select()` methods remain supported and valuable when an application wants active control over the selected-key set. Do not treat them as removed APIs.

## 7. `SelectionKey`: checking and handling operations properly

Depending on the channel type, a key can be interested in:

| Operation bit | Meaning | Example channels |
| --- | --- | --- |
| `SelectionKey.OP_ACCEPT` | Server socket has an incoming connection ready to accept | `ServerSocketChannel` |
| `SelectionKey.OP_CONNECT` | Non-blocking connection can complete | `SocketChannel` |
| `SelectionKey.OP_READ` | Channel is ready for reading | `SocketChannel`, `Pipe.SourceChannel`, `DatagramChannel` |
| `SelectionKey.OP_WRITE` | Channel is ready for writing | `SocketChannel`, `Pipe.SinkChannel`, `DatagramChannel` |

**Not every channel supports every bit.** Check with `channel.validOps()` or use the appropriate channel type. Registering an unsupported operation may throw `IllegalArgumentException`. Registering a channel still in blocking mode throws `IllegalBlockingModeException`.

Inside the callback:

~~~java
selector.select(key -> {
    if (!key.isValid()) return;
    if (key.isAcceptable()) {
        // Accept connection on ServerSocketChannel.
    }
    if (key.isConnectable()) {
        // Finish connection on SocketChannel when needed.
    }
    if (key.isReadable()) {
        // Read incrementally and handle EOF.
    }
    if (key.isWritable()) {
        // Write incrementally, retaining unwritten buffer data.
    }
});
~~~

This is a **dispatch pattern**, not standalone runnable code. Actual operations depend on the channel type, with checked `IOException` handling and key lifecycle checks.

`key.interestOps()` represents what we want to monitor; `key.readyOps()` and `isReadable()`/`isWritable()` indicate which readiness operations were selected. **Readiness is not the same as ability to finish all work.** When a callback reads and no more data is available, or writes and buffer data remains, manage state and wait for the next event.

### Attachments help callbacks distinguish connections

`SelectionKey` provides `attach(Object)` / `attachment()`. For example, you can attach an object holding a `ByteBuffer`, session ID, protocol state, or connection context:

~~~java
SelectionKey key = channel.register(
        selector, SelectionKey.OP_READ, connectionState);

// Inside Consumer:
Object state = key.attachment();
~~~

This snippet is **illustrative code**: `channel` and `connectionState` must be validly created. When building a server with many connections, attachments let the callback access state without needing a separate map just to look up each key. However, the attached object must still be safely managed when accessed by multiple threads.

## 8. Managing the interest set to avoid busy loops

For `SocketChannel`, `OP_WRITE` is often reported ready whenever the OS send buffer has space, even when the application **has no data to send**. Keeping `OP_WRITE` registered at all times can easily cause the event loop to spin continuously and waste CPU.

A common policy:

1. Only express interest in `OP_WRITE` when there is actually data waiting to be written in a buffer or queue.
2. When the callback sees `isWritable()`, write as much as possible and keep the remaining data if unfinished.
3. Once the buffer is drained, clear the `OP_WRITE` bit from `interestOps`.
4. When new data arrives from another thread, update the interest set according to your synchronization design and call `selector.wakeup()` as needed so the selection loop picks up the change.

Example of updating the interest set:

~~~java
if (key.isValid()) {
    key.interestOps(key.interestOps() | SelectionKey.OP_WRITE);
}
// When done sending:
if (key.isValid()) {
    key.interestOps(key.interestOps() & ~SelectionKey.OP_WRITE);
}
~~~

This is an **illustrative snippet**, valid only when the channel supports `OP_WRITE`; avoid running it on the `Pipe.SourceChannel` from section 5. Changes to `interestOps` made during a selection operation may only take effect on **the next selection operation**, because the OS is queried for readiness based on the interest set at the time the operation started.

Do not design a loop like:

~~~java
while (running) {
    selector.selectNow(key -> process(key));
}
~~~

without a wait or throttling mechanism; calling `selectNow` continuously can burn CPU when no events occur. In long-running event loops, combine `select(action)` or `select(action, timeout)` with a stop flag and `wakeup`.

## 9. Errors and special cases to handle

### 9.1 Callback throws an exception

`Consumer.accept` does not declare `throws IOException`. If you read from a channel inside the callback, you must choose how to handle it:

~~~java
selector.select(key -> {
    try {
        handleIO(key); // Suppose handleIO throws IOException.
    } catch (IOException e) {
        throw new java.io.UncheckedIOException(e);
    }
});
~~~

This is **illustrative code**; `handleIO` must be provided by the application. If the callback throws an exception, the selection operation propagates the exception to the caller. Do not silently swallow I/O errors, because doing so can leave a broken connection continuously reporting ready.

When the application needs to keep serving other connections, design an explicit strategy: log with sufficient context, cancel the key / close the broken channel at the right time, and manage errors per connection. **Do not assume** a callback throwing an exception will automatically clean up all channels.

### 9.2 Invalid or cancelled key

`key.cancel()` cancels registration; `channel.close()` also causes related registrations to be cancelled. A cancelled key may not be removed from all sets until the next selection operation. Callbacks should check `isValid()` if concurrent cancellation is possible.

~~~java
if (!key.isValid()) return;
// Only then use isReadable()/readyOps(), handling races if multi-threaded.
~~~

Checking once **does not completely eliminate races** when another thread can close the channel immediately afterward. Protect connection state and handle exceptions at the I/O point.

### 9.3 `wakeup()`, interrupt, and close

- `selector.wakeup()` causes a waiting `select` call to return early. The `select` call may return **0** without ever invoking the callback; this is not necessarily an error.
- Calling `interrupt()` on the waiting thread can also wake the selector; manage interrupt status appropriately.
- `selector.close()` ends the selector's lifecycle and invalidates/cancels associated keys, **without automatically closing all registered channels**. Channel owners must still manage closing channels separately.
- If the callback closes the selector itself, after the action finishes `select(Consumer)` may throw `ClosedSelectorException` according to the documentation. Your design should let the outer orchestration loop decide when to close.
- Do not make nested `select` calls on the same selector inside a callback; the documentation specifies reentrant selection behavior as **implementation-specific**, with no portable contract.

### 9.4 Synchronization and callback stalls

`select(action)` executes the callback while synchronized on the selector and the selected-key set. Waiting on locks or performing long blocking I/O inside the callback can stall selector operations and delay other connections. If you want to offload heavy work to an executor, copy or encapsulate the needed context and manage registration/`interestOps` in a thread-safe design; do not hold onto a `SelectionKey` and rely on stale readiness state indefinitely as an immutable event.

Regarding `readyOps`, values may be updated on the next selection. Do not use this data as proof that a channel is **still** ready by the time another worker thread runs.

## 10. When to use callbacks vs. iterating the key set?

**`select(Consumer)` fits well when:**

- Event loop logic is already organized as a handler accepting `SelectionKey`.
- You want to handle ready keys directly and avoid manually managing the `selectedKeys()` iterator for events in callback-based selection.
- You want to attach state to a key via attachment and dispatch `OP_ACCEPT`/`OP_READ`/`OP_WRITE` cleanly.
- You are on Java 11+ and want code focused on readiness handling behavior.

**`select()` + `selectedKeys()` fits well when:**

- The current design needs to collect keys as a set and process them in a separate dispatch phase.
- Existing frameworks or code already manage the selected-key set according to contract.
- You need control over iteration timing and key removal according to application strategy.

Both API families **are current and supported**. Choose based on architecture and state clarity; do not mechanically convert between styles while ignoring selected-key set rules and I/O error handling.

## 11. Technical checklist and common mistakes

| Mistake / misconception | Consequence | Fix |
| --- | --- | --- |
| Registering a channel while still blocking | `IllegalBlockingModeException` | Call `configureBlocking(false)` before `register` |
| Using `FileChannel` with a selector | Not a `SelectableChannel` | Use a selectable channel type or suitable file I/O API |
| Assuming `select(Consumer)` runs callbacks on a background thread | Heavy work blocks the selector | Keep handlers short; offload heavy work separately |
| Calling `selector.select(...)` inside the callback itself | Reentrant behavior is not guaranteed | Finish callback, then select again from event loop |
| Treating `selected` as lambda invocation count or byte count | Wrong processing metrics | Remember it is the **number of distinct keys handled** |
| Assuming each key gets at most one callback | Breaks when multiple readiness types occur | Handler must tolerate multiple callback calls for the same key |
| Skipping `key.isValid()` check | May hit `CancelledKeyException` / race | Check validity, handle cancellation and concurrency |
| Interpreting `isReadable()` as having received a full message | Truncated frames / network payloads | Read/write in loops, buffer, and frame protocol messages |
| Keeping `OP_WRITE` enabled continuously | CPU spin since channel is usually writable | Enable only when data awaits sending; disable when done |
| Treating `selectNow(action)` as a waiting call | Busy polling loop | Choose blocking select/timeout or a wait mechanism |
| Treating `timeout == 0` as polling | Can block indefinitely | Use `selectNow(action)` if immediate return is needed |
| Using `selectedKeys().isEmpty()` as a callback signal | Depends on history / implementation | Rely on action results and application state |
| Throwing `IOException` directly from callback | Fails to compile because `Consumer.accept` declares no checked exception | Catch/wrap errors, e.g., `UncheckedIOException` |
| Closing selector and assuming all sockets are closed | Channel resource leak | Manage selector and channel lifecycles separately |
| No exit mechanism for blocking select | Thread waits unnecessarily | Use stop state coordinated with `wakeup()/close()` |

**Code review checklist:**

1. Is the channel selectable and switched to non-blocking before `register`?
2. Are the registered `interestOps` valid according to the channel's `validOps()`?
3. Do the selector and channels use `try-with-resources` or an explicit closing strategy?
4. Does the callback check key validity and use the right readiness bits?
5. Are `read() == 0`, `read() == -1`, and partial writes handled when needed?
6. Does the callback perform long blocking work or nested select calls?
7. Are callback errors, `IOException`, cancellation, and shutdown/wakeup handled?
8. Is it clear that `select(action, 0)` blocks indefinitely while `selectNow(action)` does not block?
9. Is the selected-key set confused with callback count or processed event list?
10. For real servers, are `OP_WRITE`, buffering, backpressure, and thread-safety controlled?

**Key takeaway:** `Selector.select(Consumer<SelectionKey>)` is a **Java 11+** API that uses callbacks to handle keys with ready channels directly during the selection operation. Callbacks are invoked synchronously, may be called multiple times for one key, and the return value is the **number of distinct keys**. Even without manually iterating `selectedKeys()` for callback events, applications must still manage non-blocking I/O, channel/selector lifecycles, errors, and synchronization.

## Official and current references

- [Oracle Java SE 11 — `Selector`](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/channels/Selector.html): signatures for `select(Consumer)` and `selectNow(Consumer)` overloads, `Since: 11`, selection semantics, and callback constraints.
- [Oracle Java SE 25 — `Selector`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/channels/Selector.html): current API documentation on callbacks, selected-key set, blocking, and concurrency.
- [Oracle Java SE 25 — `SelectionKey`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/channels/SelectionKey.html): `interestOps`, `readyOps`, key validity, attachments, and operation bits.
- [Oracle Java SE 25 — `SelectableChannel`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/channels/SelectableChannel.html): `configureBlocking(false)` and channel registration.
- [Oracle Java SE 25 — `Pipe`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/channels/Pipe.html): `SourceChannel`/`SinkChannel` used in the examples.
- [Oracle Java SE 25 — `Consumer`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/function/Consumer.html): functional interface used as the callback.

This lesson uses APIs introduced in Java 11 that remain maintained, clearly distinguishing the standard `Selector` contract from provider-dependent behavior.