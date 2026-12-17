# Selector, SelectionKey, and Read/Write Readiness

Java NIO `Selector` allows a single thread to monitor multiple non-blocking channels and process whichever channels are ready for I/O operations. Each channel registered with a selector produces a `SelectionKey`. The key stores the operations the application wants to monitor (`interestOps`), the operations currently ready (`readyOps`), and an attachment for storing per-connection state.

`Selector` helps organize an event loop for many TCP connections without requiring a dedicated blocking thread per connection. However, readiness does not mean a single read or write will complete all data. `SocketChannel.read()` and `write()` can still process partially, return 0, or signal EOF. The application must manage buffers, output queues, and update interest ops according to actual state.

After this lesson, you will be able to:

- Explain the roles of `Selector`, `SelectableChannel`, and `SelectionKey`.
- Distinguish `interestOps` from `readyOps`.
- Register and handle `OP_ACCEPT`, `OP_CONNECT`, `OP_READ`, and `OP_WRITE`.
- Iterate over the selected-key set properly and remove processed keys.
- Manage `ByteBuffer` during partial reads and writes.
- Enable `OP_WRITE` only when outbound data remains to be sent.
- Use attachments to store per-connection state.
- Cancel keys, close channels, and wake up the selector safely on shutdown or updates from other threads.

## 1. What problem does Selector solve?

With blocking I/O, a thread typically waits on a single socket. When there are many concurrent connections, a server may need many threads, stack memory, and coordination mechanisms. Java NIO provides non-blocking channels and selectors so a single thread can wait for events across many channels.

`Selector` does not read, write, or parse protocols itself. It only notifies which channels are likely able to perform certain operations without blocking for long. The event loop retrieves ready keys, calls the corresponding I/O operations, updates buffer states, and continues.

```text
                 +----------------------+
                 |       Selector       |
                 | waits readiness evts |
                 +----------+-----------+
                            |
             +--------------+--------------+
             |              |              |
             v              v              v
        ServerSocket     SocketChannel  SocketChannel
         OP_ACCEPT       OP_READ/WRITE   OP_READ/WRITE
             |              |              |
             +--------------+--------------+
                            |
                            v
                    Event loop thread
              read/write, parse, update key
```

`Selector` fits workloads with many I/O-bound connections and short per-event processing times. If each event executes heavy CPU work, makes blocking database calls, or runs for a long time, the event loop can block and slow down all other connections. In that case, offload heavy work to a bounded worker pool.

## 2. Core components of Java NIO

| Component | Role |
|---|---|
| `Selector` | Monitors readiness of multiple selectable channels |
| `SelectableChannel` | A channel registerable with a selector; e.g., `SocketChannel`, `ServerSocketChannel`, `DatagramChannel` |
| `SelectionKey` | Represents a channel's registration with a selector and holds interest/readiness state |
| `interestOps` | Operations the application wants to be notified about when the channel becomes ready |
| `readyOps` | Operations the selector reported as ready on the most recent select |
| `selectedKeys()` | Set of keys detected as ready and awaiting application processing |
| `attachment` | Application object attached to a key to store buffers, queues, and state |
| `ByteBuffer` | Byte region used to read from or write to a channel |

Channels must be configured as non-blocking before registering with a selector:

```java
Selector selector = Selector.open();
ServerSocketChannel server = ServerSocketChannel.open();

server.configureBlocking(false);
server.bind(new InetSocketAddress("0.0.0.0", 9000));
server.register(selector, SelectionKey.OP_ACCEPT);
```

A selectable channel in blocking mode cannot be registered with a selector. Call `configureBlocking(false)` before `register()`.

## 3. How do interestOps and readyOps differ?

`interestOps` is the application's request: the events the application wants the selector to monitor. `readyOps` is the readiness result observed by the selector when selecting the key.

For example:

- `interestOps = OP_READ`: the application wants to know when reading is possible.
- `readyOps` contains `OP_READ`: the channel can currently read without blocking.
- `interestOps = OP_READ | OP_WRITE`: the application wants to monitor both reading and writing.
- `readyOps` contains `OP_WRITE`: the channel can currently accept some data to write.

These two sets are not necessarily identical. A key may register for both read and write yet be ready only for read during a select call. Readiness is also a point-in-time snapshot; state can change before the application invokes I/O. Thus, code must still handle actual `read()`/`write()` return values and exceptions.

Common constants:

| Constant | Meaning | Typical channel |
|---|---|---|
| `OP_ACCEPT` | Can accept a new connection | `ServerSocketChannel` |
| `OP_CONNECT` | Non-blocking connect can complete | Client-side `SocketChannel` |
| `OP_READ` | Data available to read or EOF status readable | `SocketChannel`, `DatagramChannel` |
| `OP_WRITE` | Can write additional data | `SocketChannel`, `DatagramChannel` |

Not every channel supports every operation. Calling `register()` or `interestOps()` with an unsupported operation for that channel throws `IllegalArgumentException`.

## 4. Registering a channel and obtaining a SelectionKey

When `register()` is called, the selector returns a `SelectionKey`. The key is the object the application uses to update interest ops, check readiness, and access the attachment.

```java
SocketChannel client = SocketChannel.open();
client.configureBlocking(false);

SelectionKey key = client.register(
    selector,
    SelectionKey.OP_READ
);
```

The example above assumes the channel is already connected or accepted. For a client connecting non-blockingly, initially register `OP_CONNECT`; after `finishConnect()` succeeds, switch to `OP_READ` and add `OP_WRITE` only when outbound data is pending.

A channel can register with multiple selectors, though each registration has its own key. In an event loop, a channel is usually managed by a single selector to simplify ownership and state updates.

## 5. SelectionKey and attachment

The attachment is an arbitrary object the application associates with a key. It commonly holds per-connection state:

- An inbound buffer currently being filled.
- A queue of outbound buffers waiting to be sent.
- Protocol/framing state.
- Last activity timestamp or deadline.
- Metadata such as authenticated user/session ID.

Example:

```java
final class ConnectionState {
    final ByteBuffer readBuffer = ByteBuffer.allocate(16 * 1024);
    final Deque<ByteBuffer> outbound = new ArrayDeque<>();
    boolean closing;
}

ConnectionState state = new ConnectionState();
SelectionKey key = client.register(
    selector,
    SelectionKey.OP_READ,
    state
);
```

Inside the event loop, retrieve state via `key.attachment()`:

```java
ConnectionState state = (ConnectionState) key.attachment();
```

An attachment belongs to the registration and is not inherently thread-safe. If multiple threads access or modify state, define ownership rules and use appropriate queues/atomics/synchronization. A common design lets only the selector thread mutate channels, keys, and connection state; worker threads send commands to the event loop via a queue and call `selector.wakeup()`.

## 6. selectedKeys(): processing and removing selected keys

After `selector.select()`, ready keys are added to the selected-key set. The application must iterate over this set and remove processed keys from the set. If not removed, old keys can keep reappearing in subsequent iterations even without new events.

Standard iteration pattern:

```java
int readyCount = selector.select();
if (readyCount == 0) {
    continue;
}

Iterator<SelectionKey> iterator = selector.selectedKeys().iterator();
while (iterator.hasNext()) {
    SelectionKey key = iterator.next();
    iterator.remove();

    if (!key.isValid()) {
        continue;
    }

    // Check readiness and process channel.
}
```

Call `iterator.remove()` as soon as you pull the key so the event loop does not reprocess stale keys. Do not arbitrarily add to or remove from the selected-key set outside the active iterator while iterating.

Select methods:

- `select()`: blocks until keys are ready, the selector is woken up, the thread is interrupted, or the selector is closed.
- `select(timeout)`: waits up to the specified duration; may return 0 if the timeout expires with no ready keys.
- `selectNow()`: checks immediately without waiting.

The return value is the number of keys whose `readyOps` were updated by that selection operation; it is not the number of readable bytes or open connections. The selected-key set retains selected keys until the application removes them. Do not spin on `selectNow()` in a tight loop without other work or waiting, as that can cause busy-spinning and burn CPU.

## 7. OP_ACCEPT: accepting new connections

`ServerSocketChannel` registers `OP_ACCEPT`. When the key reports acceptable, the server calls `accept()` to obtain a new `SocketChannel`. Because the channel is non-blocking, `accept()` can return `null` if no waiting connections remain when called.

Example:

```java
private static void acceptConnections(
        ServerSocketChannel server,
        Selector selector) throws IOException {

    SocketChannel client;
    while ((client = server.accept()) != null) {
        client.configureBlocking(false);
        client.setOption(StandardSocketOptions.TCP_NODELAY, true);

        ConnectionState state = new ConnectionState();
        client.register(selector, SelectionKey.OP_READ, state);
    }
}
```

Looping `accept()` until it returns `null` drains all pending connections without waiting for another select cycle per connection. Depending on load, you can cap accepts per iteration so a connection burst does not monopolize the event loop.

If channel configuration or key registration fails, close the newly accepted client channel to prevent leaking file descriptors/sockets. Do not let an exception on one client crash the entire server.

## 8. OP_CONNECT: completing a non-blocking connection

A non-blocking TCP client calls `connect()`:

```java
SocketChannel client = SocketChannel.open();
client.configureBlocking(false);

boolean connected = client.connect(
    new InetSocketAddress("198.51.100.25", 9000)
);

if (connected) {
    client.register(selector, SelectionKey.OP_READ, new ConnectionState());
} else {
    client.register(selector, SelectionKey.OP_CONNECT, new ConnectionState());
}
```

If `connect()` returns `false`, connection establishment is in progress. When the key reports `isConnectable()`, call `finishConnect()`:

```java
if (key.isConnectable()) {
    SocketChannel channel = (SocketChannel) key.channel();
    if (channel.finishConnect()) {
        key.interestOps(SelectionKey.OP_READ);
    }
}
```

`finishConnect()` can throw `IOException` if connection fails. Once connected, remove `OP_CONNECT`; leaving `OP_CONNECT` enabled can cause the event loop to revisit a state that is no longer needed. Add `OP_WRITE` only when there is data to send.

## 9. OP_READ: reading data from SocketChannel

When a key reports readable, call `SocketChannel.read(ByteBuffer)`. Possible return values:

- Positive number: number of bytes just read into the buffer.
- `0`: no bytes currently readable; does not mean EOF.
- `-1`: peer closed its send direction and the stream reached EOF.

Basic read example:

```java
int bytesRead = channel.read(state.readBuffer);

if (bytesRead > 0) {
    state.readBuffer.flip();
    processAvailableFrames(state.readBuffer);
    state.readBuffer.compact();
} else if (bytesRead == -1) {
    closeConnection(key);
}
```

`flip()` switches the buffer from write mode to read mode: limit is set to the current position and position resets to 0. The parser reads available bytes. `compact()` shifts unread bytes to the beginning of the buffer and sets position right after the remainder so the next `read()` appends from there.

If the parser fails to preserve incomplete frame data, it can lose bytes on `compact()` or misparse when headers/payloads span multiple reads. The parser must manage framing and check size limits before allocating.

## 10. ByteBuffer: flip, compact, and clear

`ByteBuffer` has three commonly used operations:

| Method | Effect | When to use |
|---|---|---|
| `clear()` | Sets position to 0, limit to capacity; old data is not zeroed | Preparing the buffer to write fresh from the start |
| `flip()` | Sets limit to current position, position to 0 | Switching from writing to reading |
| `compact()` | Moves remaining bytes to the front, position after remainder, limit to capacity | Preserving unconsumed bytes before reading more |

Example receive cycle:

```text
Empty buffer / write mode
    read() writes bytes in
           |
           v
         flip()
           |
           v
      parser reads bytes
           |
           v
        compact()
           |
           v
  leftover bytes at front, ready for next read()
```

Do not call `clear()` after the parser only consumed a partial frame if the remaining bytes must be kept. `clear()` does not physically erase data, yet it marks the entire capacity as writable, causing unread bytes to be overwritten on the next read.

If the buffer fills completely while the parser still cannot consume any bytes, the frame may exceed limits or the parser is making no progress. Detect this condition and reject the connection rather than looping read/write endlessly.

## 11. OP_WRITE: writing data and handling partial writes

When a key reports writable, `SocketChannel.write(ByteBuffer)` writes up to as many bytes as the channel can currently accept. The result can be less than `buffer.remaining()` or equal to 0. The buffer's position advances by the number of bytes written.

Partial write example:

```java
ByteBuffer output = ByteBuffer.wrap(payload);
int written = channel.write(output);

if (output.hasRemaining()) {
    // Unwritten bytes remain; keep buffer to continue writing on next OP_WRITE event.
}
```

Do not discard the buffer while `hasRemaining()` is true. Discarding it loses unwritten data. Also do not call `flip()` again on a buffer already in read mode after each write; `write()` updates position automatically.

With an outbound queue, each buffer is retained until fully written:

```java
while (!state.outbound.isEmpty()) {
    ByteBuffer head = state.outbound.peek();
    channel.write(head);

    if (head.hasRemaining()) {
        break; // Socket temporarily cannot accept more bytes.
    }

    state.outbound.remove();
}
```

If data remains in the queue, the key needs `OP_WRITE` interest. Once the queue is empty, clear `OP_WRITE` so the selector does not continuously wake the event loop merely because the socket is typically writable.

## 12. Why shouldn't OP_WRITE always be enabled?

A TCP socket is writable most of the time because the kernel send buffer has room. If every connection stays registered for `OP_WRITE`, the selector can return immediately on nearly every loop iteration even when the application has no data to send. This causes a busy-loop, consumes CPU, and takes time away from reads and accepts.

Practical rule:

- When there is no output: express interest only in `OP_READ` (and other needed operations).
- When the output queue transitions from empty to non-empty: add `OP_WRITE`.
- When all buffers have been written: remove `OP_WRITE`.
- If write returns 0 or a buffer still has data: keep `OP_WRITE` and wait for the next readiness event.

Updating interest ops can use a bitmask:

```java
private static void updateWriteInterest(SelectionKey key, boolean pending) {
    if (!key.isValid()) {
        return;
    }

    int ops = key.interestOps();
    if (pending) {
        ops |= SelectionKey.OP_WRITE;
    } else {
        ops &= ~SelectionKey.OP_WRITE;
    }
    key.interestOps(ops);
}
```

Preserve other interest bits such as `OP_READ`; do not overwrite with `interestOps(OP_WRITE)` if the channel still needs to receive data. When a channel is not yet connected, do not register `OP_WRITE` as if the connection were ready.

## 13. State machine for a TCP connection

A connection typically transitions through these states:

```text
CONNECTING
    | OP_CONNECT + finishConnect succeeds
    v
OPEN (OP_READ)
    | application has output
    v
WRITING (OP_READ | OP_WRITE)
    | output queue empty
    v
OPEN (OP_READ)
    | EOF / error / shutdown
    v
CLOSING -> CLOSED
```

In practice, a connection can both read and write concurrently; `OP_READ` and `OP_WRITE` can be ready at the same time. The state machine must support independent read and write directions instead of assuming a connection is only in a reading or writing state at one time.

Attachments commonly hold:

```java
final class ConnectionState {
    final ByteBuffer readBuffer = ByteBuffer.allocate(16 * 1024);
    final Deque<ByteBuffer> outbound = new ArrayDeque<>();
    boolean closeAfterWrite;
    boolean closed;
}
```

`closeAfterWrite` is useful when the server wants to send a final response before closing the socket. When EOF occurs on the read direction, the application may still have data to send on the write direction; whether to close immediately or drain output depends on the protocol. TCP supports half-close, so EOF from the peer does not necessarily mean the local socket's send direction is unusable.

## 14. General event loop structure

A basic event loop handles each readiness type:

```java
while (running) {
    selector.select();

    Iterator<SelectionKey> iterator = selector.selectedKeys().iterator();
    while (iterator.hasNext()) {
        SelectionKey key = iterator.next();
        iterator.remove();

        if (!key.isValid()) {
            continue;
        }

        try {
            if (key.isAcceptable()) {
                acceptConnections((ServerSocketChannel) key.channel(), selector);
            }

            if (key.isValid() && key.isConnectable()) {
                finishConnection(key);
            }

            if (key.isValid() && key.isReadable()) {
                readFromChannel(key);
            }

            if (key.isValid() && key.isWritable()) {
                writeToChannel(key);
            }
        } catch (IOException | CancelledKeyException ex) {
            closeConnectionSafely(key, ex);
        }
    }
}
```

This is a skeleton: helpers must update interest ops, buffers, and connection state as covered in previous sections. Check `key.isValid()` between steps because handling read or connect might cancel the key or close the channel before reaching the next step. For server channels, handle `OP_ACCEPT`; for client sockets, handle `OP_CONNECT`, `OP_READ`, and `OP_WRITE` depending on state.

Do not catch all `Exception`s and silently ignore them. I/O errors should be logged and close the affected connection; programming bugs or violated invariants should be surfaced rather than hidden.

## 15. Canceling keys and closing channels

When a connection ends, call `key.cancel()` to cancel the registration and close the channel to release resources:

```java
private static void closeConnection(SelectionKey key) {
    key.cancel();
    try {
        key.channel().close();
    } catch (IOException ignored) {
        // Log/metric if needed; channel is still treated as closing.
    }
}
```

After `cancel()`, the key is no longer valid. Removal of the registration from the selector may be processed on the next select call. Do not continue calling `interestOps()` or I/O on a closed key/channel.

Closing a channel normally invalidates its associated keys. Even so, the event loop must still check `isValid()` and handle `CancelledKeyException` for race conditions that can arise.

## 16. Updating interestOps from another thread

In many servers, worker threads process requests and build responses. Workers need to ask the event loop to add data to the output queue and enable `OP_WRITE`. Avoid letting multiple threads arbitrarily mutate channels, keys, and buffers simultaneously, as that easily creates race conditions.

A safer model:

1. Worker builds the complete response.
2. Worker pushes a `(connection, response)` command into a concurrent task queue.
3. Worker calls `selector.wakeup()` to wake the thread currently blocked in select.
4. Event loop drains the command, appends buffers to the output queue, and updates `interestOps`.
5. Event loop continues handling `OP_WRITE` when the channel is ready.

Conceptual example:

```java
ConcurrentLinkedQueue<Runnable> tasks = new ConcurrentLinkedQueue<>();

void submitToEventLoop(Runnable task) {
    tasks.add(task);
    selector.wakeup();
}

// Inside the event loop, after select():
Runnable task;
while ((task = tasks.poll()) != null) {
    task.run();
}
```

Only tasks running on the event loop thread should modify `interestOps` and connection-owned state. `wakeup()` causes a currently blocked selector to return; if called before select, the next select also wakes immediately. Do not use wakeup as a message queue; a command queue is still needed to hold actual work.

## 17. Reading frames and retaining incomplete bytes

With a length-prefixed protocol, `OP_READ` can report readable when only part of a header or payload has arrived. The parser must retain incomplete bytes until a frame is complete.

Typical flow:

1. Buffer in write mode; call `channel.read(readBuffer)`.
2. If the result is `-1`, handle EOF.
3. Call `flip()` so the parser reads available bytes.
4. While enough bytes exist for a header, read the length and validate min/max before allocating.
5. If payload bytes are insufficient, stop parsing and keep remaining bytes.
6. Call `compact()` to shift unprocessed bytes to the start of the buffer.
7. Subsequent `OP_READ` appends into the remaining free space.

If the buffer cannot hold one maximum-sized frame, use one of two approaches:

- Size the buffer to fit the max frame limit if that limit is small and scales across connections.
- Use an incremental parser with a small buffer and a bounded payload region allocated only after length validation.

Never allocate payload buffers from an unvalidated length. Also cap the number of frames parsed per read turn so one connection sending back-to-back frames does not hold the event loop too long.

## 18. Backpressure and outbound queue limits

If a peer reads slowly, `SocketChannel.write()` may write few bytes or 0; the output queue grows. If the server keeps accepting requests and producing responses without bounding the queue, memory can grow unboundedly.

Mitigations:

- Cap pending outbound bytes per connection.
- Cap total pending outbound bytes server-wide.
- Pause `OP_READ` or reject new requests when the queue exceeds a high-water mark.
- Resume reading when the queue drops below a low-water mark.
- Set response deadlines and close slow connections if necessary.
- Avoid storing duplicate copies of the same payload in the queue.

High/low watermarks prevent rapid toggling of `OP_READ` when the queue hovers near a single threshold. For instance, pause reading when pending output exceeds 1 MiB and re-enable only when it drops below 512 KiB. These numbers are illustrative; actual values must reflect your memory budget, connection count, and response sizes.

## 19. Diagnosing selector and read/write state

When connections hang or CPU spikes unexpectedly, inspect both key state and buffer state:

| Symptom | Possible cause | Check |
|---|---|---|
| High CPU, event loop spinning | `OP_WRITE` stays enabled with no output; or busy-spinning with `selectNow()` | Log `interestOps`, output queue, and select duration |
| Client sends data but receives no response | Output queue not drained or `OP_WRITE` not enabled | Inspect queue, `readyOps`, write return values, and key validity |
| Truncated response tail | Code drops buffer after partial `write()` | Check `ByteBuffer.hasRemaining()` and queue removal logic |
| Parser randomly misparses frames | Incorrect flip/compact/clear or assuming one recv holds a full frame | Trace buffer position/limit and framing parser |
| Connections not accepted | Server channel not non-blocking/wrong registration or `OP_ACCEPT` unhandled | Check bind/listen, interest ops, and selected keys |
| Client connect never finishes | `OP_CONNECT` unhandled or `finishConnect()` not called | Check connect state and exceptions from finishConnect |
| Key keeps reappearing | Not removed from selected-key set | Verify `iterator.remove()` in iteration loop |
| `CancelledKeyException` | Key already cancelled/closed yet code still updates or accesses it | Check `isValid()` and close/cancel ordering |
| Memory grows per connection | Unbounded read/write buffers or output queues | Monitor pending bytes and connection counts |

Useful connection/event-level logs:

- Channel ID and peer address.
- `interestOps` before/after updates.
- `readyOps` of the select cycle.
- Bytes read/written and buffer remaining.
- Output queue pending bytes.
- Cancel/close reason and exceptions.
- Processing time per event and event count per select iteration.

Do not log sensitive payloads by default. Use sampling to avoid log floods under high connection counts.

## 20. Observing packets with Wireshark and tcpdump

`Selector` is a user-space mechanism, so packet captures do not directly show `SelectionKey` or `interestOps`. However, captures help verify whether a channel is waiting on network data, whether the peer sent a response, or whether TCP is hitting flow control/retransmissions.

Useful Wireshark display filters:

```text
tcp.stream == 0
tcp.analysis.retransmission
tcp.analysis.zero_window
tcp.flags.fin == 1
tcp.flags.reset == 1
```

On Linux:

```bash
sudo tcpdump -nn -i any 'tcp port 9000' -s 0 -w selector-server.pcap
ss -tin
```

If the capture shows the peer already sent data yet the application did not process it, check the event loop, `OP_READ`, buffer capacity, and whether the thread is blocked. If the server wrote a response to the socket yet the client did not receive all of it, check partial writes, retransmissions, peer receive window, and whether the server kept outbound buffers until fully written.

## 21. Common misconceptions

- **"interestOps are events that just occurred."** They are the events the application wants to monitor; `readyOps` represents the readiness observed by the selector.
- **"OP_READ means a full message can be read."** Only part of a header/payload may be readable; the parser must keep the remainder.
- **"OP_WRITE means the entire response will be written."** `write()` can write partially or 0 bytes.
- **"Always register OP_WRITE."** Sockets are usually writable, waking the event loop continuously; enable only when outbound data is pending.
- **"selectedKeys are cleared automatically after processing."** The application must remove keys from the selected-key set while iterating.
- **"select() returns the number of ready bytes."** It returns the number of keys whose `readyOps` were updated in that selection operation.
- **"read() returning 0 means the peer closed."** For non-blocking channels, 0 means no bytes are currently readable; `-1` is EOF.
- **"clear() preserves unparsed data."** `clear()` discards unread state tracking; use `compact()` to retain unprocessed bytes.
- **"Attachments are automatically thread-safe."** Attachments are application-managed state; ownership rules and synchronization are required.
- **"Worker threads can modify keys at any time."** Send commands to the event loop and use `wakeup()` for controlled state updates.

## 22. Key takeaways

`Selector` monitors readiness across multiple non-blocking channels; `SelectionKey` stores the channel, `interestOps`, `readyOps`, and attachment. `OP_ACCEPT` accepts new connections, `OP_CONNECT` finishes connections, `OP_READ` reads bytes, and `OP_WRITE` sends queued bytes. Readiness does not guarantee an operation completes all data: TCP reads/writes can be partial, reads can return 0 or -1, and buffer state must be preserved accurately.

The event loop must remove keys from the selected-key set after processing, verify keys remain valid, update interest ops according to the output queue, and enable `OP_WRITE` only when data remains. Use `flip()` to read, `compact()` to retain unparsed bytes, and avoid `clear()` when data remains. Keep a single thread owning the selector/keys/channels, route worker commands through a queue, and call `wakeup()` to wake the event loop. Finally, bound buffers/queues and enforce backpressure so one slow peer cannot exhaust server resources.
