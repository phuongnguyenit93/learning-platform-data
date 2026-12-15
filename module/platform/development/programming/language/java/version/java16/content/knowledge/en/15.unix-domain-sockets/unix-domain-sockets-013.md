# Registering OP_ACCEPT, OP_READ, and OP_WRITE for UNIX Channels

> **Chapter:** Unix-domain sockets  
> **Scope:** Using `Selector` and `SelectionKey` to monitor events on `ServerSocketChannel` and `SocketChannel` of the UNIX protocol family. This lesson focuses on the three interest operations `OP_ACCEPT`, `OP_READ`, and `OP_WRITE`, how keys transition between states, and handling non-blocking data. Unix-domain sockets have been officially supported since Java 16 and remain current NIO APIs.

## Learning Objectives

After this lesson, you can:

1. Create a UNIX server using `ServerSocketChannel` and `UnixDomainSocketAddress`.
2. Register `OP_ACCEPT` to accept new connections.
3. Register `OP_READ` for accepted client channels.
4. Register `OP_WRITE` when outbound data is waiting to be sent.
5. Distinguish interest operations from ready operations.
6. Handle partial reads, partial writes, EOF, and invalidated keys.
7. Design a `Selector`-based event loop without causing a busy loop.

## 1. UNIX Channels and Selector in Java NIO

Java 16 added Unix-domain socket support in `java.nio.channels` per JEP 380. Applications use familiar NIO classes:

- `ServerSocketChannel`: listens for incoming connections.
- `SocketChannel`: exchanges bytes with a connected client.
- `UnixDomainSocketAddress`: socket address bound to a filesystem path.
- `StandardProtocolFamily.UNIX`: selects the UNIX protocol family when opening channels.
- `Selector`: waits for multiple channels to become ready for I/O.
- `SelectionKey`: holds the channel, selector, interest operations, ready operations, and attachment.

There is no separate class named `UnixSocketChannel`. A UNIX channel is still a `ServerSocketChannel` or `SocketChannel`, opened with `StandardProtocolFamily.UNIX`.

Example creating an address:

```java
import java.net.UnixDomainSocketAddress;
import java.nio.file.Path;

Path socketPath = Path.of(
        System.getProperty("java.io.tmpdir"),
        "my-service.sock"
);
UnixDomainSocketAddress address =
        UnixDomainSocketAddress.of(socketPath);
```

The path must conform to OS limits and access permissions. Place sockets in an application-controlled runtime directory, restrict directory/socket permissions per your security model, and avoid shared paths that untrusted processes could replace.

Unix-domain sockets communicate between processes on the same system. They do not open TCP ports or use IP addresses.

## 2. Interest Operations vs. Ready Operations

When registering a channel with a selector, the application declares which events it wants to monitor via `interestOps`. When the selector detects events, `readyOps` indicates which operations can currently proceed.

| Concept | API | Meaning |
| --- | --- | --- |
| Interest operations | `key.interestOps()` | Events the application wants the selector to watch |
| Ready operations | `key.readyOps()` | Events the selector determined the channel is currently ready for |
| Readiness check | `key.isReadable()` | Can attempt reading without blocking |
| Readiness check | `key.isWritable()` | Can attempt writing at least part of the data |
| Readiness check | `key.isAcceptable()` | Server channel can attempt accept |

Registering an interest operation does not mean the event has already happened. Likewise, a selected key does not guarantee the operation will process all data in a single call.

Main operation bits:

| Operation | Valid channel | Meaning |
| --- | --- | --- |
| `OP_ACCEPT` | `ServerSocketChannel` | A new connection is waiting to be accepted |
| `OP_READ` | `SocketChannel` | Bytes can be read or EOF can be detected |
| `OP_WRITE` | `SocketChannel` | Some bytes can be written |
| `OP_CONNECT` | `SocketChannel` | Non-blocking connection can be completed |

`OP_CONNECT` is typically used on the client side when calling `connect()` in non-blocking mode. The main portion of this lesson focuses on the server and the three accept/read/write operations.

## 3. OP_ACCEPT: Registering the Server Channel

The server channel must be opened with the UNIX protocol family, switched to non-blocking, and bound to a UNIX address. Then register `OP_ACCEPT` with the selector:

```java
import java.net.StandardProtocolFamily;
import java.net.UnixDomainSocketAddress;
import java.nio.channels.SelectionKey;
import java.nio.channels.Selector;
import java.nio.channels.ServerSocketChannel;
import java.nio.file.Path;

Path socketPath = Path.of(
        System.getProperty("java.io.tmpdir"),
        "my-service.sock"
);
UnixDomainSocketAddress address =
        UnixDomainSocketAddress.of(socketPath);

try (Selector selector = Selector.open();
     ServerSocketChannel server =
             ServerSocketChannel.open(StandardProtocolFamily.UNIX)) {

    server.configureBlocking(false);
    server.bind(address);
    server.register(selector, SelectionKey.OP_ACCEPT);

    // Event loop is shown in a later section.
}
```

Purpose of each step:

1. `Selector.open()` creates a selector to monitor multiple selectable channels.
2. `ServerSocketChannel.open(StandardProtocolFamily.UNIX)` opens a server channel for Unix-domain sockets.
3. `configureBlocking(false)` enables the selector to dispatch non-blocking I/O.
4. `bind(address)` starts listening at the socket path.
5. `register(selector, OP_ACCEPT)` asks the selector to notify when new connections arrive.

A server channel supports only the accept operation. Never register `OP_READ` or `OP_WRITE` on a server channel.

### Checking valid operations

`channel.validOps()` returns a bitmask of operations supported by the channel. This lets you inspect channel capabilities before registering:

```java
int supported = server.validOps();
boolean canAccept =
        (supported & SelectionKey.OP_ACCEPT) != 0;
```

If you register an operation outside `validOps()`, registration fails with `IllegalArgumentException`. Do not arbitrarily apply the same bitmask to both server and client channels.

## 4. Handling OP_ACCEPT and Registering OP_READ

When the server key becomes acceptable, call `accept()` to obtain client channels. With a non-blocking server, `accept()` returns `null` when no pending connection remains at the time of the call.

Accept in a loop until no connections remain:

```java
import java.io.IOException;
import java.nio.channels.SelectionKey;
import java.nio.channels.Selector;
import java.nio.channels.ServerSocketChannel;
import java.nio.channels.SocketChannel;

static void acceptConnections(
        ServerSocketChannel server,
        Selector selector
) throws IOException {
    SocketChannel client;
    while ((client = server.accept()) != null) {
        client.configureBlocking(false);
        client.register(
                selector,
                SelectionKey.OP_READ,
                new ConnectionState()
        );
    }
}
```

`ConnectionState` is per-client state, typically holding an inbound buffer, an outbound buffer queue, and protocol state:

```java
import java.nio.ByteBuffer;
import java.util.ArrayDeque;
import java.util.Deque;

final class ConnectionState {
    final ByteBuffer inbound = ByteBuffer.allocate(8 * 1024);
    final Deque<ByteBuffer> outbound = new ArrayDeque<>();
    boolean inputClosed;
    boolean readPaused;
}
```

In this example, the client is registered with `OP_READ` immediately after accept. The attachment allows the event loop to retrieve the connection's exact state when handling the key.

### Why does accept use a loop?

One acceptable notification from the selector may correspond to multiple queued connections. Accepting only once and returning to `select()` can cause unnecessary selector wakeups. The loop stops when `accept()` returns `null`.

Never call `accept()` on a blocking channel inside an event loop. That can block the entire selector thread.

## 5. OP_READ: Receiving Data from Clients

`OP_READ` signals that reading can be attempted. It does not guarantee a complete message has arrived.

With a non-blocking `SocketChannel`:

- `read(buffer) > 0`: read that many bytes.
- `read(buffer) == 0`: no bytes currently readable.
- `read(buffer) == -1`: peer closed its output; this is EOF.

Example reading data:

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.SelectionKey;
import java.nio.channels.SocketChannel;

static void readFromClient(SelectionKey key) throws IOException {
    SocketChannel client = (SocketChannel) key.channel();
    ConnectionState state = (ConnectionState) key.attachment();

    int count = client.read(state.inbound);

    if (count == -1) {
        // Peer closed its send side; responses may still need to be flushed.
        state.inputClosed = true;
        if (state.outbound.isEmpty()) {
            closeConnection(key);
        } else {
            updateInterestOps(key, state);
        }
        return;
    }

    if (count == 0) {
        return;
    }

    state.inbound.flip();

    ByteBuffer response = ByteBuffer.allocate(state.inbound.remaining());
    response.put(state.inbound);
    response.flip();
    state.outbound.add(response);

    state.inbound.clear();
    updateInterestOps(key, state);
}
```

This example echoes each received chunk of bytes. In a real protocol, add a frame or delimiter parser because stream sockets do not preserve message boundaries. One `read()` can receive part of a message or multiple messages at once.

### Buffer position and limit when reading

After `read()`, the buffer's position sits right after the received bytes. Call `flip()` to turn the received region into a readable region:

```java
int count = client.read(state.inbound);

if (count > 0) {
    state.inbound.flip();
    // Process bytes in [position, limit).
    state.inbound.compact();
}
```

`compact()` fits when a parser has not yet consumed all data and needs to keep trailing bytes for the next read. `clear()` fits only when the application has processed or copied every byte it needs to retain.

If the buffer is full without a complete frame, the parser must have a strategy to grow capacity, bound frame sizes, or reject oversized input. Never keep reading into a full buffer.

## 6. OP_WRITE: Sending Pending Data

`OP_WRITE` signals that the channel can write at least part of the data. It does not guarantee the entire buffer will be written in one call.

A `SocketChannel.write(buffer)` call can:

- Write the entire buffer.
- Write a partial buffer, leaving `buffer.hasRemaining()` as `true`.
- Return 0 when no more bytes can be written right now.

Therefore, the application must keep partially written buffers in a queue and continue on subsequent writable events.

Example writing from a queue:

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.SelectionKey;
import java.nio.channels.SocketChannel;

static void writeToClient(SelectionKey key) throws IOException {
    SocketChannel client = (SocketChannel) key.channel();
    ConnectionState state = (ConnectionState) key.attachment();

    while (!state.outbound.isEmpty()) {
        ByteBuffer current = state.outbound.peek();
        client.write(current);

        if (current.hasRemaining()) {
            break;
        }

        state.outbound.remove();
    }

    if (state.inputClosed && state.outbound.isEmpty()) {
        closeConnection(key);
        return;
    }

    updateInterestOps(key, state);
}
```

When `write()` returns 0 or writes only part of a buffer, bytes remain in the buffer and the loop stops. The selector will notify writable on a later pass as long as the key remains registered for `OP_WRITE`.

## 7. Enable OP_WRITE Only When Data Actually Exists

A socket channel is writable most of the time. If `OP_WRITE` stays registered continuously even while the queue is empty, the selector can return immediately over and over and burn CPU.

Therefore:

- Keep `OP_READ` while the application wants to receive data.
- Add `OP_WRITE` when the outbound queue has data.
- Remove `OP_WRITE` immediately when the outbound queue becomes empty.

Example updating interest operations:

```java
import java.nio.channels.SelectionKey;

static void updateInterestOps(
        SelectionKey key,
        ConnectionState state
) {
    if (!key.isValid()) {
        return;
    }

    int ops = key.interestOps();

    if (state.inputClosed || state.readPaused) {
        ops &= ~SelectionKey.OP_READ;
    } else {
        ops |= SelectionKey.OP_READ;
    }

    if (state.outbound.isEmpty()) {
        ops &= ~SelectionKey.OP_WRITE;
    } else {
        ops |= SelectionKey.OP_WRITE;
    }

    key.interestOps(ops);
}
```

The method above assumes the application always wants to read from the client. If backpressure is needed, temporarily clear `OP_READ` when the outbound queue exceeds a threshold, and re-register it once the queue drains.

### Why not register both READ and WRITE from the start?

`OP_READ | OP_WRITE` is a valid bitmask for `SocketChannel`, yet `OP_WRITE` is usually always ready. With no data to send, the selector can wake up continuously. Registering write only when actual work exists keeps the event loop efficient.

## 8. Event Loop Handling ACCEPT, READ, and WRITE

A selector thread typically runs a loop:

1. Call `select()` to wait for events.
2. Iterate through selected keys.
3. Remove each key from `selectedKeys()` upon retrieval.
4. Verify the key is still valid.
5. Handle accept, read, or write based on readiness.

Event loop skeleton example:

```java
import java.io.IOException;
import java.nio.channels.SelectionKey;
import java.nio.channels.Selector;
import java.util.Iterator;

static void runEventLoop(Selector selector) throws IOException {
    while (!Thread.currentThread().isInterrupted()) {
        selector.select();

        Iterator<SelectionKey> iterator =
                selector.selectedKeys().iterator();

        while (iterator.hasNext()) {
            SelectionKey key = iterator.next();
            iterator.remove();

            if (!key.isValid()) {
                continue;
            }

            try {
                if (key.isAcceptable()) {
                    acceptConnections(
                            (java.nio.channels.ServerSocketChannel) key.channel(),
                            selector
                    );
                }

                if (key.isValid() && key.isReadable()) {
                    readFromClient(key);
                }

                if (key.isValid() && key.isWritable()) {
                    writeToClient(key);
                }
            } catch (IOException error) {
                if (key.channel() instanceof
                        java.nio.channels.ServerSocketChannel) {
                    throw error;
                }
                closeConnection(key);
            }
        }
    }
}
```

`acceptConnections`, `readFromClient`, `writeToClient`, and `closeConnection` are the functions defined in earlier sections. In a complete server, isolate server-channel errors from per-client errors so one broken client does not stop the listener.

### Always remove processed keys from selectedKeys

`selectedKeys()` is the set of ready keys. Selector does not automatically remove keys after the application processes them. If you do not call `iterator.remove()`, stale keys stay in the set and cause the event loop to re-process them repeatedly.

### Check key validity after each operation

A read operation may detect EOF and close the channel, leaving the key invalid. Before handling a subsequent write, check `key.isValid()`.

## 9. Safely Closing Connections

When a client sends EOF or encounters an I/O error, cancel the key and close the channel:

```java
import java.io.IOException;
import java.nio.channels.SelectionKey;

static void closeConnection(SelectionKey key) {
    key.cancel();
    try {
        key.channel().close();
    } catch (IOException ignored) {
        // Log here if the application tracks resource-close errors.
    }
}
```

Do not retain canceled keys in connection tracking structures. If the attachment holds large buffers or protocol state, clear references when the connection closes.

Close the selector and server channel when stopping the service. For socket paths, manage socket file lifecycles inside a controlled runtime directory; clean up an old path only when certain no active server is using it.

## 10. Non-Blocking Client and OP_CONNECT

The client side can use `SocketChannel` with `StandardProtocolFamily.UNIX`. When using non-blocking connect, monitor `OP_CONNECT` before registering read/write:

```java
import java.net.StandardProtocolFamily;
import java.net.UnixDomainSocketAddress;
import java.nio.channels.SelectionKey;
import java.nio.channels.Selector;
import java.nio.channels.SocketChannel;

SocketChannel client =
        SocketChannel.open(StandardProtocolFamily.UNIX);
client.configureBlocking(false);

boolean connected = client.connect(address);

if (connected) {
    client.register(selector, SelectionKey.OP_READ);
} else {
    client.register(selector, SelectionKey.OP_CONNECT);
}
```

When the key becomes connectable (`key.isConnectable()`), call `finishConnect()`. Once connected, change interest operations to `OP_READ`; enable `OP_WRITE` only when outbound data exists:

```java
if (key.isConnectable()) {
    SocketChannel client = (SocketChannel) key.channel();

    if (client.finishConnect()) {
        key.interestOps(SelectionKey.OP_READ);
    }
}
```

If `connect()` returns `true` right away, the connection is already complete and there is no need to wait for `OP_CONNECT`.

## 11. Backpressure and Queue Limits

A slow client can cause the outbound queue to grow continuously. Without bounds, the application can consume excessive memory.

Common safeguards:

- Bound the total pending outbound bytes per connection.
- Temporarily clear `OP_READ` when the outbound queue exceeds a high watermark.
- Re-register `OP_READ` when the queue drops below a low watermark.
- Bound frame sizes and receive buffers.
- Close the connection if a peer violates protocol limits.

Example toggling read based on thresholds:

```java
static final int MAX_PENDING_BYTES = 1024 * 1024;
static final int RESUME_READ_BYTES = 256 * 1024;

static void updateBackpressure(
        SelectionKey key,
        ConnectionState state,
        int pendingBytes
) {
    if (!key.isValid()) {
        return;
    }

    if (pendingBytes >= MAX_PENDING_BYTES) {
        state.readPaused = true;
    } else if (pendingBytes <= RESUME_READ_BYTES) {
        state.readPaused = false;
    }

    updateInterestOps(key, state);
}
```

In real implementations, track byte counts accurately in the queue and ensure one connection cannot exhaust resources for other connections.

## 12. Updating interestOps from Another Thread

Normally, the selector thread should own and modify `interestOps`. If another thread needs to enqueue outbound data, submit a task through a concurrent queue and call `selector.wakeup()` to wake the event loop. The selector thread drains the task and updates the key.

Pattern:

```java
// Pseudocode: producer thread
pendingTasks.add(() -> {
    state.outbound.add(responseBuffer);
    updateInterestOps(key, state);
});
selector.wakeup();
```

After `select()` returns, the selector thread processes `pendingTasks` before or after iterating selected keys by design. Avoid mutating queues or interest operations concurrently from multiple threads without clear synchronization.

## 13. Common Mistakes

| Symptom | Cause | Fix |
| --- | --- | --- |
| Selector returns immediately repeatedly | `OP_WRITE` registered while outbound queue is empty | Clear `OP_WRITE` when nothing is queued to send |
| Connections arrive yet server does not accept | Forgot `OP_ACCEPT` or server is blocking | Use non-blocking server channel and register `OP_ACCEPT` |
| Client accepted yet nothing is read | `OP_READ` not registered on client channel | Register `OP_READ` after accept |
| Trailing data lost | Assumed one `read()` gets a complete message | Use framing and retain unprocessed bytes in buffer |
| Sent data truncated | Assumed one `write()` sends the entire buffer | Keep buffer in queue while `hasRemaining()` |
| Event loop repeats the same key | Key not removed from `selectedKeys()` | Call `iterator.remove()` after retrieving key |
| `CancelledKeyException` | Modifying `interestOps` on a canceled key | Check `isValid()` and manage connection lifecycle |
| `IllegalArgumentException` on register | Operation not in `channel.validOps()` | Register `OP_ACCEPT` for server; READ/WRITE for socket |
| High CPU with zero traffic | Busy-wait loop or `OP_WRITE` always enabled | Use `select()` and enable write only when data exists |
| Memory grows with slow clients | Unbounded outbound queue | Apply backpressure and cap pending bytes |

## 14. Implementation Checklist

| Item | Verification question |
| --- | --- |
| Protocol family | Was the channel opened with `StandardProtocolFamily.UNIX`? |
| Address | Does the address use `UnixDomainSocketAddress` and a path with proper permissions? |
| Blocking mode | Were server and client channels set non-blocking before registering? |
| Accept | Does the server key have `OP_ACCEPT`? |
| Read | Does the client key have `OP_READ` when the application wants to receive data? |
| Write | Is `OP_WRITE` enabled only while the outbound queue has bytes? |
| Valid operations | Are interest ops within `channel.validOps()`? |
| Partial I/O | Are 0-byte read/write, EOF, and partial writes handled? |
| Selected keys | Are keys removed from the selected set after processing? |
| Lifecycle | Are channels closed and keys canceled when connections end? |
| Backpressure | Are buffers and outbound queues bounded? |
| Threading | Does the selector thread manage key updates consistently? |
| Portability | Was Unix-domain socket support verified on the target OS/JDK? |

## 15. Hands-On Exercises

### Exercise 1 — Registering OP_ACCEPT

Create a `ServerSocketChannel` with `StandardProtocolFamily.UNIX`, bind to a `UnixDomainSocketAddress`, and register `OP_ACCEPT`. Connect from a client and verify the selector reports acceptable.

### Exercise 2 — Registering OP_READ

After accepting, switch the client channel to non-blocking and register `OP_READ`. Send multiple data chunks from the client, observe read results, and detect EOF.

### Exercise 3 — Conditionally Registering OP_WRITE

Create an outbound queue. Add `OP_WRITE` only when the queue has data; after sending everything, remove that operation from the interest set. Observe event loop activity when the queue is empty.

### Exercise 4 — Handling Partial Writes

Use a large buffer or a slow-reading client to observe `write()` sending only a partial buffer. Retain the remaining buffer in the queue and continue when the channel becomes writable.

### Exercise 5 — Building an Echo Server

Combine accept/read/write into a UNIX echo server. Use an attachment for per-client state, handle EOF, and close connections properly.

### Exercise 6 — Adding Backpressure

Bound the outbound queue. When it exceeds a threshold, temporarily clear `OP_READ`; when the queue drops, re-register it. Verify a slow client cannot cause unbounded memory growth.

## Official References

- [Java SE 16 — `SelectionKey`](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/nio/channels/SelectionKey.html) — `OP_ACCEPT`, `OP_READ`, `OP_WRITE` operations, interestOps, and readyOps.
- [Java SE 16 — `Selector`](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/nio/channels/Selector.html) — registering channels and processing selected keys.
- [Java SE 16 — `ServerSocketChannel`](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/nio/channels/ServerSocketChannel.html) — opening server channels by protocol family and non-blocking accept.
- [Java SE 16 — `SocketChannel`](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/nio/channels/SocketChannel.html) — connecting, reading/writing, and non-blocking operations.
- [Java SE 16 — `UnixDomainSocketAddress`](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/net/UnixDomainSocketAddress.html) — Unix-domain socket address.
- [JEP 380 — Unix-Domain Socket Channels](https://openjdk.org/jeps/380) — Unix-domain socket support in Java 16.
- [Java SE 25 — `SelectionKey`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/channels/SelectionKey.html) — confirms selector operation APIs remain supported in modern JDKs.

**Practical guideline:** Register `OP_ACCEPT` for the server channel, `OP_READ` for clients needing to receive data, and enable `OP_WRITE` only while bytes await sending. Always handle partial I/O, EOF, selected-key lifecycle, and queue bounds so a UNIX event loop runs reliably.
