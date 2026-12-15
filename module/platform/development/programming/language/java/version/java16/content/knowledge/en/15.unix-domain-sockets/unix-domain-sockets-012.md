# Non-Blocking Connect and `finishConnect()` with Selector

Java 16 added Unix-domain sockets to NIO via `StandardProtocolFamily.UNIX`, `SocketChannel`, and `ServerSocketChannel`. Because `SocketChannel` is a selectable channel, a client can connect in non-blocking mode and use a `Selector` to wait for connection completion without dedicating a waiting thread per socket.

The core workflow is: switch the channel to non-blocking, call `connect(address)`, register `OP_CONNECT` if the connection is pending, wait for the selector to report connectable, and call `finishConnect()`. Only when `finishConnect()` returns `true` should the channel be considered fully connected and its interest switched to subsequent operations such as `OP_READ`.

## 1. Blocking Connect vs. Non-Blocking Connect

In default blocking mode, `connect()` waits until the connection succeeds or fails:

```java
import java.io.IOException;
import java.net.StandardProtocolFamily;
import java.net.UnixDomainSocketAddress;
import java.nio.channels.SocketChannel;
import java.nio.file.Path;

class BlockingUnixClient {
    static void connect(Path socketPath) throws IOException {
        UnixDomainSocketAddress address = UnixDomainSocketAddress.of(socketPath);

        try (SocketChannel channel = SocketChannel.open(StandardProtocolFamily.UNIX)) {
            channel.connect(address); // Waits until connected or failed.
            System.out.println("Connected");
        }
    }
}
```

In non-blocking mode, `connect()` initiates the connection operation and returns immediately:

- Returns `true`: the connection completed immediately during this call.
- Returns `false`: the connection operation is pending; you must wait for readiness and call `finishConnect()`.

Non-blocking connect is useful when one thread manages multiple connections with a `Selector`, or when the application must continue other work while the connection is being established.

## 2. Sequence: `connect()` → `OP_CONNECT` → `finishConnect()`

```mermaid
flowchart TD
    A[Open SocketChannel with UNIX] --> B[configureBlocking false]
    B --> C[connect address]
    C -->|true| F[Connected]
    C -->|false| D[register OP_CONNECT]
    D --> E[selector.select]
    E --> G[Key isConnectable]
    G --> H[finishConnect]
    H -->|true| F
    H -->|false| E
    H -->|IOException| X[Handle error and close channel]
    F --> I[Switch interest to OP_READ/OP_WRITE as needed]
```

Each step has a specific purpose:

1. Open `SocketChannel` with `StandardProtocolFamily.UNIX`.
2. Call `configureBlocking(false)` before registering the channel with the selector.
3. Call `connect(address)` exactly once to start connecting.
4. If the result is `false`, register `SelectionKey.OP_CONNECT`.
5. When the selector reports the key connectable, call `finishConnect()`.
6. If `finishConnect()` returns `true`, the connection is complete; replace `OP_CONNECT` with an appropriate interest such as `OP_READ`.
7. If `finishConnect()` returns `false`, the connection is still pending; continue waiting for `OP_CONNECT`.

Never call `connect()` repeatedly to check status. `finishConnect()` is the method that completes the previously initiated connect operation.

## 3. Example of Non-Blocking Connect with Selector

The example below opens a Unix-domain `SocketChannel`, initiates a non-blocking connect, waits for `OP_CONNECT`, calls `finishConnect()`, and once connected switches the key to `OP_READ`:

```java
import java.io.IOException;
import java.net.StandardProtocolFamily;
import java.net.UnixDomainSocketAddress;
import java.nio.ByteBuffer;
import java.nio.channels.SelectionKey;
import java.nio.channels.Selector;
import java.nio.channels.SocketChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.util.Iterator;

class NonBlockingUnixClient {
    static void connectAndRead(Path socketPath) throws IOException {
        UnixDomainSocketAddress address = UnixDomainSocketAddress.of(socketPath);

        try (Selector selector = Selector.open();
             SocketChannel channel = SocketChannel.open(StandardProtocolFamily.UNIX)) {

            channel.configureBlocking(false);
            boolean connected = channel.connect(address);

            SelectionKey key = channel.register(
                selector,
                connected ? SelectionKey.OP_READ : SelectionKey.OP_CONNECT
            );

            ByteBuffer buffer = ByteBuffer.allocate(1024);

            while (key.isValid()) {
                selector.select();

                Iterator<SelectionKey> selected = selector.selectedKeys().iterator();
                while (selected.hasNext()) {
                    SelectionKey selectedKey = selected.next();
                    selected.remove();

                    if (!selectedKey.isValid()) {
                        continue;
                    }

                    if (selectedKey.isConnectable()) {
                        if (channel.finishConnect()) {
                            // Register read only after connect completes.
                            selectedKey.interestOps(SelectionKey.OP_READ);
                        }
                    }

                    if (selectedKey.isValid() && selectedKey.isReadable()) {
                        int bytesRead = channel.read(buffer);

                        if (bytesRead == -1) {
                            selectedKey.cancel();
                            return; // Peer closed the connection.
                        }

                        if (bytesRead > 0) {
                            buffer.flip();
                            System.out.print(StandardCharsets.UTF_8.decode(buffer));
                            buffer.compact();
                        }
                    }
                }
            }
        }
    }
}
```

To run the example, a Unix-domain socket server must be bound to `socketPath` and sending data to the client. The loop continues waiting for data until the peer closes or the channel is canceled. Reading uses `flip()` followed by `compact()` to retain unprocessed bytes if data remains in the buffer.

If `connect()` returns `true` immediately, the key is registered directly with `OP_READ`; there is no need to wait for `OP_CONNECT` or call `finishConnect()`. If it returns `false`, the key starts with `OP_CONNECT` and switches to `OP_READ` only after `finishConnect()` returns `true`.

## 4. `finishConnect()` Can Return `false`

The `OP_CONNECT` event indicates the connection operation can be checked for progress; it is not proof that the connection has succeeded. Therefore, you must check the return value of `finishConnect()`:

```java
if (key.isConnectable()) {
    if (channel.finishConnect()) {
        key.interestOps(SelectionKey.OP_READ);
    } else {
        // Still pending: keep OP_CONNECT and wait for the next selector cycle.
    }
}
```

Do not switch to `OP_READ` while `finishConnect()` still returns `false`. The channel is not yet ready for the application's data exchange protocol.

If connect fails, `finishConnect()` throws `IOException` (for example, server does not exist, pathname has no listener, or connection refused). Handle the error at the connection management layer, cancel the key, and close the channel. Do not continue waiting on `OP_CONNECT` indefinitely after receiving a terminal error.

`finishConnect()` is needed only while a connect is pending. If the channel is not connected and no connect is pending, the method throws `NoConnectionPendingException`; if the channel is already connected, it returns `true` immediately. `AlreadyConnectedException` can occur if `connect()` is called again on an already-connected channel.

## 5. Adding a Timeout to the Connect Phase

Selector can wait indefinitely if no timeout is supplied. For clients that must bound connection time, compute a deadline with `System.nanoTime()` and call `select(timeoutMillis)` with the remaining time. Using a monotonic clock prevents system clock changes from skewing the deadline:

```java
import java.io.IOException;
import java.net.SocketTimeoutException;
import java.net.StandardProtocolFamily;
import java.net.UnixDomainSocketAddress;
import java.nio.channels.SelectionKey;
import java.nio.channels.Selector;
import java.nio.channels.SocketChannel;
import java.nio.file.Path;
import java.util.Iterator;
import java.util.concurrent.TimeUnit;

class ConnectWithTimeout {
    static SocketChannel connect(Path socketPath, long timeout, TimeUnit unit)
            throws IOException {
        if (timeout <= 0) {
            throw new IllegalArgumentException("timeout must be greater than 0");
        }

        UnixDomainSocketAddress address = UnixDomainSocketAddress.of(socketPath);
        SocketChannel channel = SocketChannel.open(StandardProtocolFamily.UNIX);
        boolean connected = false;

        try {
            channel.configureBlocking(false);
            if (channel.connect(address)) {
                connected = true;
                return channel; // Caller owns and must close the channel.
            }

            try (Selector selector = Selector.open()) {
                channel.register(selector, SelectionKey.OP_CONNECT);
                long timeoutNanos = unit.toNanos(timeout);
                long deadline = System.nanoTime() + timeoutNanos;

                while (true) {
                    long remaining = deadline - System.nanoTime();
                    if (remaining <= 0) {
                        throw new SocketTimeoutException("Unix-domain connect timeout");
                    }

                    long waitMillis = Math.max(
                        1L, TimeUnit.NANOSECONDS.toMillis(remaining)
                    );
                    selector.select(waitMillis);

                    Iterator<SelectionKey> selected = selector.selectedKeys().iterator();
                    while (selected.hasNext()) {
                        SelectionKey selectedKey = selected.next();
                        selected.remove();

                        if (selectedKey.isValid() && selectedKey.isConnectable()
                                && channel.finishConnect()) {
                            connected = true;
                            return channel;
                        }
                    }
                }
            }
        } finally {
            if (!connected) {
                channel.close();
            }
        }
    }
}
```

When connecting succeeds, the selector is closed and the key is deregistered, while the channel remains open for the caller to use or register with a main event-loop selector. The caller is responsible for closing the channel. On timeout or error, the `finally` block closes the channel so resources do not leak.

Note that `TimeUnit.toNanos()` can saturate on very large values; for practical configured timeouts, bound the input values reasonably. If sub-millisecond timeout precision is required, use an appropriate waiting API or compute carefully because `Selector.select(long)` takes milliseconds.

## 6. Why Must You Switch from `OP_CONNECT` to `OP_READ`?

`SelectionKey` describes the events the application wants the selector to notify on:

| Interest op | Meaning for client `SocketChannel` |
| --- | --- |
| `OP_CONNECT` | Non-blocking connect can be completed and requires calling `finishConnect()`. |
| `OP_READ` | Channel is connected and has readable data or the peer closed. |
| `OP_WRITE` | Channel can write additional data without blocking. |

After connect completes, keeping `OP_CONNECT` is no longer needed. Replace it with `OP_READ` when the application wants to receive data. Only add `OP_WRITE` while data remains in the outbound buffer to send; sockets are normally writable, so registering `OP_WRITE` continuously can cause the selector to wake up repeatedly and create a busy loop.

Example switching interest after connect completes:

```java
if (channel.finishConnect()) {
    key.interestOps(SelectionKey.OP_READ);
}
```

When there is data to send:

```java
key.interestOps(key.interestOps() | SelectionKey.OP_WRITE);
```

Once the outbound buffer is fully written, remove `OP_WRITE`:

```java
key.interestOps(key.interestOps() & ~SelectionKey.OP_WRITE);
```

Operations modifying `interestOps` should run on the event loop owning the selector or coordinate via `selector.wakeup()` when another thread needs to update registration.

## 7. Channel Must Be Non-Blocking Before Registering with Selector

`SelectableChannel.register()` requires the channel to be in non-blocking mode. If the channel is still blocking, registration throws `IllegalBlockingModeException`.

Correct order:

```java
SocketChannel channel = SocketChannel.open(StandardProtocolFamily.UNIX);
channel.configureBlocking(false);
boolean connected = channel.connect(address);
int initialOps = connected ? SelectionKey.OP_READ : SelectionKey.OP_CONNECT;
channel.register(selector, initialOps);
```

Never call `configureBlocking(true)` while a channel is still registered with a selector. To switch back to blocking mode, first cancel all keys and ensure the channel is no longer registered with any selector; for event-driven clients, it is usually best to stay non-blocking for the entire I/O lifecycle.

## 8. Managing Selected Keys and Avoiding Busy Loops

`selector.selectedKeys()` is the set of keys selected from the latest select call. After processing each key, you must call `Iterator.remove()` to remove the key from the selected-key set. Otherwise, stale keys remain present and processing repeats unnecessarily.

Some rules:

- Always remove a selected key after taking it for processing.
- Check `key.isValid()` before accessing readiness states.
- Do not assume one `select()` returns only a single readiness type.
- Non-blocking read/write may return `0`; that means no progress right now, not EOF.
- `read()` returning `-1` means the peer closed output or the connection ended per protocol.
- Cancel the key when closing the channel or no longer interested in its events.
- Do not keep `OP_WRITE` when no data remains to be sent.

## 9. Common Mistakes When Non-Blocking Connecting a Unix-Domain Socket

| Mistake | Cause | Fix |
| --- | --- | --- |
| Calling `register()` on a blocking channel | Forgot `configureBlocking(false)`. | Switch to non-blocking before registering. |
| Treating `connect() == false` as failure | `false` means the connection is pending. | Register `OP_CONNECT` and wait for `finishConnect()`. |
| Treating `isConnectable()` as already connected | Readiness only signals progress can be checked. | Call `finishConnect()` and check its result. |
| Ignoring `finishConnect() == false` | Connection is still pending. | Keep `OP_CONNECT` and continue waiting. |
| Switching to `OP_READ` too early | Connect has not completed yet. | Only update interest after `finishConnect()` returns `true`. |
| Calling `connect()` multiple times | Not tracking pending state. | Call once, then use `finishConnect()`. |
| Waiting on selector indefinitely | No timeout configured for connect phase. | Use a monotonic deadline and `select(timeout)`. |
| Not removing selected keys | Stale keys remain in selected-key set. | Call `iterator.remove()` when processing. |
| Always registering `OP_WRITE` | Socket is normally writable, causing repeated wakeups. | Enable only when outbound buffer has data. |

## 10. Testing Connection States

Integration tests should run a Unix-domain socket server on a temporary pathname and verify that the client handles both immediate and pending connections. Whether `connect()` returns `true` or `false` depends on the platform and server state; do not write tests assuming every call must return one specific boolean.

Cases to test:

- Server already bound and listening: client completes connect, then reads/writes data.
- Server does not exist or pathname has no listener: connect/finishConnect fails appropriately.
- Server closes during setup: client handles `IOException` and closes the channel.
- Short configured timeout: client cancels pending connection and releases selector/channel.
- Channel is registered with selector after switching to non-blocking.
- Once connected, `OP_CONNECT` is removed and interest transitions to `OP_READ` or the required state.

Unix-domain sockets are platform-dependent. Use JUnit assumptions or environment conditions when an OS lacks support, while maintaining CI on platforms the application claims to support.

## 11. Key Points to Remember

- A Unix-domain `SocketChannel` is opened with `SocketChannel.open(StandardProtocolFamily.UNIX)`.
- Call `configureBlocking(false)` before registering with a selector.
- `connect()` returns `true` if completed immediately, `false` if pending.
- Only when `connect()` returns `false` do you need to wait for `OP_CONNECT` and call `finishConnect()`.
- `finishConnect()` can return `false`; continue waiting while the operation remains pending.
- Only switch to `OP_READ` after `finishConnect()` returns `true`.
- Connection failures are handled via `IOException`; timeouts should use deadlines based on `System.nanoTime()`.
- Remove selected keys after processing and enable `OP_WRITE` only when data is waiting to be sent.
- Selector enables one thread to manage many channels, yet the event loop must still handle partial reads/writes and close resources properly.

Treat non-blocking connect as a state transition: initiate connection, wait for readiness, complete with `finishConnect()`, and only then transition to reading/writing application data. Selector only notifies when the operation can proceed; `finishConnect()` confirms the connection result.

## References

- [SocketChannel – Java SE 16 API](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/nio/channels/SocketChannel.html)
- [SocketChannel – Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/channels/SocketChannel.html)
- [SelectionKey – Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/channels/SelectionKey.html)
- [Selector – Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/channels/Selector.html)
- [JEP 380: Unix-Domain Socket Channels](https://openjdk.org/jeps/380)
