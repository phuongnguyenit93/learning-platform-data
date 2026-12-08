# Read, Write, Accept, and Connect in the Event Selection Loop

> **Chapter:** Java I/O and Reactor  
> **Module:** `RUNTIME_NETWORK_ENGINE_NETTY`

When building asynchronous clients/servers with Netty, we often write `channelRead(...)`, `connect(...)`, or `writeAndFlush(...)` without seeing much of the underlying Java I/O operations. To understand why **one EventLoop can serve many Channels**, it is necessary to grasp the four core event groups of `java.nio.channels.Selector`: **accept, connect, read, write**.

In Java NIO, these correspond respectively to `SelectionKey.OP_ACCEPT`, `OP_CONNECT`, `OP_READ`, and `OP_WRITE`. The selector notifies **readiness** (a channel appears ready for an operation), while the application must still invoke non-blocking I/O, handle the results, and manage connection state. This model provides an intuitive foundation for studying Reactor, pipeline handlers, buffer management, backpressure, and the principle of never blocking the EventLoop in Netty.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Describe the loop `select → obtain ready keys → process events → update interestOps`.
2. Distinguish the **interest set** (what we want to monitor) and the **ready set** (what has been reported as ready).
3. Handle `OP_ACCEPT` using `ServerSocketChannel.accept()` and `OP_CONNECT` using `SocketChannel.finishConnect()`.
4. Write `OP_READ` and `OP_WRITE` logic properly when data may be read/written **partially**, including `read() == 0`, `read() == -1`, and `write() == 0`.
5. Avoid high CPU usage from permanently registering `OP_WRITE`, and implement backpressure by modifying `interestOps`.
6. Explain how Netty maps these events to `Channel`, `EventLoop`, `ChannelPipeline`, and `ChannelFuture`.

## 2. The Reactor Model: Register Interest First, Process Later

**Blocking I/O** often causes a thread to wait in `accept()`, `read()`, or `connect()`. If a one-thread-per-connection approach is used, thread count and context-switching costs can grow sharply when many connections sit idle.

With **non-blocking I/O**, we switch channels via `configureBlocking(false)`, register them with a `Selector`, and use one thread to coordinate many connections. `select()` may wait inside the OS kernel until some channels have events; it is the `accept/read/write/finishConnect` calls on the configured channels themselves that are **non-blocking** operations.

~~~mermaid
flowchart TD
    A["Selector: select()"] --> B["Get selectedKeys"]
    B --> C{"Ready event?"}
    C -->|OP_ACCEPT| D["accept(): create new SocketChannel"]
    C -->|OP_CONNECT| E["finishConnect(): complete or report error"]
    C -->|OP_READ| F["read(): retrieve data, handle EOF"]
    C -->|OP_WRITE| G["write(): send remaining pending data"]
    D --> H["Register/adjust interestOps"]
    E --> H
    F --> H
    G --> H
    H --> I["Remove key from current round's selectedKeys"]
    I --> A
~~~

Flow example of a TCP echo server:

1. `ServerSocketChannel` is registered with `OP_ACCEPT`.
2. A client connects: the server calls `accept()` and registers the new `SocketChannel` with `OP_READ`.
3. The client sends bytes: the selector reports `OP_READ`, the server calls `read()` and places bytes into a send queue.
4. The server enables `OP_WRITE` to send pending bytes. If `write()` sends only a partial amount, keep the remainder in the queue.
5. The queue is empty: the server **removes `OP_WRITE`**, continuing to wait for incoming data or new connections.

No step guarantees that a single `read()` returns exactly one TCP message. TCP is a **byte stream**, so applications need framing/codecs to distinguish messages.

## 3. The Four Events and Corresponding Channels

| Event | Applicable channels | Application operation | Things to remember |
| --- | --- | --- | --- |
| `OP_ACCEPT` | `ServerSocketChannel` | `accept()` returns a new `SocketChannel` or `null` when no pending connections remain. | Only for the **listening socket**; accepted clients must be registered separately. |
| `OP_CONNECT` | Non-blocking connecting `SocketChannel` | `finishConnect()` to complete the TCP handshake or receive a connection error. | `isConnectable()` can mean **connection succeeded or failed**; must check `finishConnect()`. |
| `OP_READ` | `SocketChannel`, `DatagramChannel`, ... | `read()` or `receive()` depending on channel. | May read 0 bytes; for **TCP**, `read() == -1` is EOF. |
| `OP_WRITE` | `SocketChannel`, `DatagramChannel`, ... | `write()` or `send()` depending on channel. | Ready most of the time; register only when pending data remains to be sent. |

**Not every channel supports all four flags.** For example, `ServerSocketChannel.validOps()` supports only `OP_ACCEPT`; `SocketChannel` supports `OP_CONNECT | OP_READ | OP_WRITE`. `DatagramChannel` uses read/write events for UDP and has no TCP `accept/connect` handshake. `DatagramChannel.connect(...)` only binds a default peer address and filters datagrams, differing from TCP connection establishment.

### Interest Set and Ready Set

After registration:

~~~java
SelectionKey key = channel.register(selector, SelectionKey.OP_READ);

int interests = key.interestOps(); // What we want the selector to watch
int ready = key.readyOps();        // Which events the selector just detected

if (key.isReadable()) {
    // Try non-blocking read; may not read > 0 bytes.
}
~~~

- `interestOps()` is a mutable bitmask: `key.interestOps(key.interestOps() | SelectionKey.OP_WRITE)` enables write interest; `& ~SelectionKey.OP_WRITE` disables it.
- `readyOps()` is updated by the selector after a selection round; it cannot be modified directly. `key.isReadable()` checks the `OP_READ` flag inside the ready set.
- `select()` and `select(timeout)` perform selection and may block the **loop thread** while there is no work. `selectNow()` does not block; calling `selectNow()` continuously with no work can cause a busy loop.
- `selectedKeys()` is the set of ready keys; with the traditional `select()` form, you must **remove each processed key** via `iterator.remove()`. Otherwise, the same key may be reprocessed on the next iteration even with no new events.
- Readiness flags are only a **hint** about non-blocking capability at notification time. Socket state can change before the operation runs, so always handle 0 bytes, partial writes, and exceptions.

**Common pitfall:** `OP_WRITE` is not a notification that data **has finished sending**. It means the socket can accept more data **at the time of checking**. Completing a `write()` call does not mean the peer has received or processed the data; application-level confirmation requires a dedicated ACK protocol.

## 4. Event Selection Loop: Ordering and State

With one EventLoop thread owning a selector, the skeleton code typically looks like:

~~~java
while (running) {
    selector.select(); // Wait until ready, woken up, or another condition occurs.

    Iterator<SelectionKey> it = selector.selectedKeys().iterator();
    while (it.hasNext()) {
        SelectionKey key = it.next();
        it.remove(); // Remove from this round's selected set.

        if (!key.isValid()) {
            continue; // Channel closed or key cancelled.
        }

        try {
            if (key.isAcceptable()) {
                onAccept(key);
            }
            if (key.isValid() && key.isConnectable()) {
                onConnect(key);
            }
            if (key.isValid() && key.isReadable()) {
                onRead(key);
            }
            if (key.isValid() && key.isWritable()) {
                onWrite(key);
            }
        } catch (IOException e) {
            closeConnection(key, e);
        }
    }
}
~~~

This is an **illustrative skeleton**, with `onAccept/onConnect/onRead/onWrite` implemented by the application. Always check `key.isValid()` after each handler because a handler may close the channel or cancel the key. An `IOException` on one client should normally close only **that client**; errors on the listening socket or selector require a separate restart/shutdown policy.

In multi-threaded designs, each `Selector`/`EventLoop` should have **one owning thread** handling I/O operations and connection state. Other threads submit tasks through a queue and call `selector.wakeup()` so the owner updates `interestOps`, registers channels, or sends data. Although `SelectionKey` has synchronization suitable for multiple threads, interleaving application state mutations and I/O still easily causes races; a single owning thread makes the model simpler.

## 5. Accept: Receiving Connections and Registering Child Channels

Setting up a listening socket with Java NIO:

~~~java
Selector selector = Selector.open();
ServerSocketChannel server = ServerSocketChannel.open();
server.configureBlocking(false);
server.bind(new InetSocketAddress("127.0.0.1", 9000));
server.register(selector, SelectionKey.OP_ACCEPT);
~~~

When `OP_ACCEPT` is ready:

~~~java
ServerSocketChannel server = (ServerSocketChannel) key.channel();
SocketChannel client;

while ((client = server.accept()) != null) {
    client.configureBlocking(false);
    client.register(selector, SelectionKey.OP_READ, new ConnectionState());
}
~~~

Because the channel is non-blocking, `accept()` can return `null` even if the selector previously reported a pending connection. Looping `accept()` until `null` drains connections waiting in the socket queue. Under heavy load, production applications may cap the number of connections accepted per tick to prevent a burst of clients from monopolizing the EventLoop.

`ConnectionState` in the example holds per-client state (receive buffer, send queue, pending byte count, close state...). Use `key.attach(state)` / `key.attachment()` to associate that state with the key; never share a mutable buffer across multiple connections without clear ownership rules.

In Netty, this corresponds to `ServerBootstrap.bind(...)`, accepting a new child `Channel`, and configuring `ChannelPipeline` via `childHandler(...)`. A worker EventLoop manages subsequent I/O for the child Channel; one EventLoop typically handles many Channels.

## 6. Connect: Asynchronous TCP Connection via finishConnect()

A TCP client creates a non-blocking `SocketChannel`:

~~~java
SocketChannel client = SocketChannel.open();
client.configureBlocking(false);

boolean connected = client.connect(new InetSocketAddress("127.0.0.1", 9000));
SelectionKey key = client.register(
    selector,
    connected ? SelectionKey.OP_WRITE : SelectionKey.OP_CONNECT,
    clientState
);
~~~

`connect(...)` has two normal outcomes:

- Returns `true`: connected **immediately**. No need to wait for `OP_CONNECT`; switch to read or write interest per application logic.
- Returns `false`: connection is still **in progress**. Register `OP_CONNECT` and wait for the loop to report it can be completed.

Inside the handler:

~~~java
if (key.isConnectable()) {
    SocketChannel ch = (SocketChannel) key.channel();
    if (ch.finishConnect()) {
        // Connected: no longer need OP_CONNECT interest.
        // OP_WRITE is only needed when the client actually has data queued to send.
        key.interestOps(SelectionKey.OP_READ);
        onConnected(ch, key);
    }
    // If still false, continue monitoring OP_CONNECT.
}
~~~

`finishConnect()` can throw `IOException` when connecting fails, such as connection refused. Even though `isConnectable()` is `true`, the connection is **not guaranteed to succeed**. Real projects need connection timeouts, bounded retry policies, closing the old socket on failure, and explicit DNS handling; `OP_CONNECT` alone does not create a timeout.

In Netty, `Bootstrap.connect(...)` returns a `ChannelFuture`; listeners on the future are invoked when the connect operation succeeds or fails. `channelActive(...)` is a useful hook for handling an active Channel; the application does not call `finishConnect()` itself.

## 7. Read: Arriving Data Does Not Equal One Message

With a non-blocking `SocketChannel`:

~~~java
int n = socket.read(readBuffer);
if (n > 0) {
    readBuffer.flip();          // Switch from write mode to read mode.
    consumeAvailableBytes(readBuffer);
    readBuffer.compact();       // Retain unprocessed portion, prepare to receive more.
} else if (n == 0) {
    // No bytes read yet. Keep OP_READ, wait for next select.
} else {
    // n == -1: peer closed TCP send direction; read has reached EOF.
    // Close or flush pending responses according to application protocol.
}
~~~

The snippet above illustrates the **technique of retaining leftover bytes**; `consumeAvailableBytes` is protocol processing written by the learner and must advance `position` to the end of the consumed portion. If only part is processed, `compact()` preserves unconsumed bytes to merge with the next read. Calling `clear()` after a single read can lose an incomplete frame.

**TCP fragmentation example:**

Suppose the application receives two newline-delimited messages: `ABC\n` and `XYZ\n`. TCP may deliver them as `"AB"`, `"C\nXY"`, `"Z\n"` across three `read()` calls, or both in one call. The decoder must keep `"AB"`, append `"C\n"` to emit the first message, and keep `"XY"` for later. For this reason, Netty codecs such as `LineBasedFrameDecoder` or `LengthFieldBasedFrameDecoder` solve the **framing** layer independently of socket read counts.

`read() == -1` represents EOF only for TCP byte streams. For UDP, datagrams are distinct packets without TCP-style EOF; handle `DatagramChannel.receive()`/`DatagramPacket` with packet semantics.

**Avoid endless read loops:** reading multiple times in one tick can reduce overhead, but a connection continuously sending data would monopolize the EventLoop. You can cap read count, byte count, or processing time per tick, then let the selector pick it up again while data remains.

## 8. Write: Partial Writes, Send Queues, and OP_WRITE

When sending a `ByteBuffer` containing 10 KB, `SocketChannel.write(buffer)` **does not guarantee** writing all 10 KB in one pass. It may return 0 (kernel send buffer cannot accept more) or a number smaller than `buffer.remaining()`. `ByteBuffer.position()` advances by the bytes written; the remaining buffer must be preserved for the next write pass.

~~~java
Deque<ByteBuffer> outbound = new ArrayDeque<>();

// Call when application wants to send; buffer is flipped and ready to read.
outbound.addLast(ByteBuffer.wrap("pong\n".getBytes(StandardCharsets.UTF_8)));
key.interestOps(key.interestOps() | SelectionKey.OP_WRITE);

// Call when selector reports OP_WRITE.
while (!outbound.isEmpty()) {
    ByteBuffer current = outbound.peekFirst();
    int written = socket.write(current);

    if (current.hasRemaining()) {
        // Partial write or written == 0; keep buffer and OP_WRITE.
        break;
    }
    outbound.removeFirst();
}
if (outbound.isEmpty()) {
    key.interestOps(key.interestOps() & ~SelectionKey.OP_WRITE);
}
~~~

**Note:** The code above describes a minimal handler. In a multi-threaded application, only the thread owning the channel may modify `outbound` and `interestOps`; other threads submit requests through the EventLoop's queue. Java collections like `ArrayDeque` are not thread-safe.

### Why Remove OP_WRITE When Outbound Data Is Empty?

A socket is usually **immediately writable** whenever the send buffer has room. If `OP_WRITE` is permanently registered, the selector may keep returning the same key as ready, spinning the EventLoop rapidly even when there is no payload to send. This increases CPU usage, hurts fairness across connections, and obscures real bottlenecks.

~~~text
No outbound data:  interestOps = OP_READ
Has outbound data: interestOps = OP_READ | OP_WRITE
Write congested:   keep OP_WRITE + remaining buffer
Fully sent:        clear OP_WRITE, keep OP_READ
~~~

In production applications, bound **pending buffer count**, **total pending bytes**, and **write processing time per tick**. The kernel accepting bytes does not mean the remote application has processed them.

## 9. Complete Example: TCP Echo Server with One Selector

The Java 17 example below runs a TCP server on `127.0.0.1:9000`. It uses **one thread** for the selector, loops `accept`, reads byte blocks, echoes back the exact byte sequence received, handles partial writes, and applies simple per-client backpressure.

**Example limitations:** This is a **byte-stream** echo to demonstrate Reactor, not a message decoder or production Internet server. Each client holds up to roughly the high watermark plus bytes currently being read into the outbound queue; a real deployment also needs connection limits, timeouts, monitoring, and a server-wide total memory cap.

~~~java
import java.io.IOException;
import java.net.InetSocketAddress;
import java.nio.ByteBuffer;
import java.nio.channels.SelectionKey;
import java.nio.channels.Selector;
import java.nio.channels.ServerSocketChannel;
import java.nio.channels.SocketChannel;
import java.util.ArrayDeque;
import java.util.Deque;
import java.util.Iterator;

public final class SelectorEchoServer {
    private static final int HIGH = 256 * 1024;
    private static final int LOW  = 128 * 1024;
    private static final int READS_PER_TICK = 16;
    private static final int WRITES_PER_TICK = 16;

    private static final class Peer {
        final ByteBuffer inbound = ByteBuffer.allocate(8192);
        final Deque<ByteBuffer> outbound = new ArrayDeque<>();
        int pendingBytes;
        boolean readEof;
    }

    public static void main(String[] args) throws IOException {
        try (Selector selector = Selector.open();
             ServerSocketChannel listener = ServerSocketChannel.open()) {
            listener.configureBlocking(false);
            listener.bind(new InetSocketAddress("127.0.0.1", 9000));
            listener.register(selector, SelectionKey.OP_ACCEPT);
            System.out.println("NIO Echo listening at 127.0.0.1:9000");

            while (!Thread.currentThread().isInterrupted()) {
                selector.select(); // May wake up with no ready keys.
                Iterator<SelectionKey> it = selector.selectedKeys().iterator();
                while (it.hasNext()) {
                    SelectionKey key = it.next();
                    it.remove();
                    if (!key.isValid()) continue;
                    try {
                        if (key.isAcceptable()) onAccept(selector, key);
                        if (key.isValid() && key.isReadable()) onRead(key);
                        if (key.isValid() && key.isWritable()) onWrite(key);
                    } catch (IOException e) {
                        System.err.println("I/O error: " + e);
                        close(key);
                    }
                }
            }
        }
    }

    private static void onAccept(Selector selector, SelectionKey key)
            throws IOException {
        ServerSocketChannel listener = (ServerSocketChannel) key.channel();
        SocketChannel client;
        int accepted = 0;
        while (accepted < 32 && (client = listener.accept()) != null) {
            client.configureBlocking(false);
            client.register(selector, SelectionKey.OP_READ, new Peer());
            accepted++;
        }
    }

    private static void onRead(SelectionKey key) throws IOException {
        SocketChannel client = (SocketChannel) key.channel();
        Peer peer = (Peer) key.attachment();

        for (int i = 0; i < READS_PER_TICK; i++) {
            peer.inbound.clear();
            int n = client.read(peer.inbound);
            if (n == -1) {
                // Peer finished send side. Flush outbound then close.
                peer.readEof = true;
                int ops = key.interestOps() & ~SelectionKey.OP_READ;
                if (!peer.outbound.isEmpty()) ops |= SelectionKey.OP_WRITE;
                key.interestOps(ops);
                if (peer.outbound.isEmpty()) close(key);
                return;
            }
            if (n == 0) break;

            peer.inbound.flip();
            byte[] bytes = new byte[peer.inbound.remaining()];
            peer.inbound.get(bytes); // Copy because inbound will be reused.
            peer.outbound.addLast(ByteBuffer.wrap(bytes));
            peer.pendingBytes += bytes.length;

            if (peer.pendingBytes >= HIGH) {
                // Outbound large: pause reading to reduce memory pressure.
                key.interestOps((key.interestOps() & ~SelectionKey.OP_READ)
                        | SelectionKey.OP_WRITE);
                return;
            }
        }

        if (!peer.outbound.isEmpty()) {
            key.interestOps(key.interestOps() | SelectionKey.OP_WRITE);
        }
    }

    private static void onWrite(SelectionKey key) throws IOException {
        SocketChannel client = (SocketChannel) key.channel();
        Peer peer = (Peer) key.attachment();

        for (int i = 0; i < WRITES_PER_TICK && !peer.outbound.isEmpty(); i++) {
            ByteBuffer current = peer.outbound.peekFirst();
            int written = client.write(current);
            peer.pendingBytes -= written;

            if (current.hasRemaining()) break; // Partial/zero write.
            peer.outbound.removeFirst();
        }

        if (peer.pendingBytes <= LOW && !peer.readEof) {
            key.interestOps(key.interestOps() | SelectionKey.OP_READ);
        }
        if (peer.outbound.isEmpty()) {
            key.interestOps(key.interestOps() & ~SelectionKey.OP_WRITE);
            if (peer.readEof) close(key);
        }
    }

    private static void close(SelectionKey key) {
        key.cancel();
        try {
            key.channel().close();
        } catch (IOException e) {
            System.err.println("Close error: " + e);
        }
    }
}
~~~

**Run and test with a TCP client:**

~~~bash
javac SelectorEchoServer.java
java SelectorEchoServer

# In another terminal (on a machine with netcat):
printf 'hello Netty\n' | nc 127.0.0.1 9000
~~~

Some `nc` versions wait for the connection to close; use the appropriate close-after-EOF option for your netcat build (e.g., `-N` on some systems). Besides `nc`, you can use a custom TCP client. Try sending a long payload and reading slowly to observe `pendingBytes`, pausing reads at HIGH, and re-enabling at LOW.

### Analyzing Design Decisions in the Example

| Detail | Purpose |
| --- | --- |
| `listener.configureBlocking(false)` | Ensures `accept()` does not block the thread waiting for a client. |
| `client.configureBlocking(false)` | `read()`/`write()` do not block when bytes are unavailable or send buffer is full. |
| `listener.register(selector, OP_ACCEPT)` | Only the listening channel receives connection-accept events. |
| `client.register(selector, OP_READ, new Peer())` | Each client has its own key and state. |
| `it.remove()` | Marks the ready key as handled for the current select round. |
| `READS_PER_TICK`, `WRITES_PER_TICK` | Bounds processing time for one client per round to improve fairness. |
| Copying bytes after `flip()` | Avoids reusing `ByteBuffer` while outbound still holds previous data. |
| `HIGH/LOW` | Disables `OP_READ` when outbound is too large, re-enables after draining: a form of backpressure. |
| `readEof` | When peer half-closes, still sends all pending data before closing. |
| Clearing `OP_WRITE` when outbound is empty | Prevents the selector from continuously reporting writable, causing a busy loop. |

This echo server **does not need `OP_CONNECT`** because it does not initiate outbound connections. `OP_CONNECT` belongs on the TCP client side, as illustrated in Section 6. A single program acting as both server and client, such as a proxy/gateway, will handle all four readiness types.

## 10. Backpressure: How Does a Slow Receiver Affect the Sender?

Suppose a client socket reads slowly; the server's send buffer gradually fills up. The server can no longer write the full payload; `write()` starts sending fewer bytes or returning 0. If the application keeps reading and generating responses faster than they can be written out, **the outbound queue grows continuously**, leading to heavy memory consumption.

~~~mermaid
flowchart LR
    A["TCP peer sends fast"] --> B["OP_READ / read data"]
    B --> C["Create response"]
    C --> D["Outbound queue"]
    D --> E["OP_WRITE / write()"]
    E --> F["Peer receives slowly"]
    D --> G{"Queue exceeds HIGH?"}
    G -->|Yes| H["Temporarily clear OP_READ"]
    E --> I{"Queue drops below LOW?"}
    I -->|Yes| J["Re-enable OP_READ"]
~~~

Watermarks provide simple **read throttling**:

- When the response queue exceeds `HIGH`, clear `OP_READ` to temporarily stop receiving more bytes from this socket.
- When drained down to `LOW`, re-enable `OP_READ`.
- Always keep `OP_WRITE` while outbound data remains pending, and clear it when empty.
- Add hard caps on pending byte count, connection lifetime, and a policy to close the client if load exceeds capacity.

With Netty, application writers do not enable `OP_WRITE` directly: Netty manages transport writability and the outbound buffer. However, **`Channel.isWritable()` and `channelWritabilityChanged(...)`** allow observing write-buffer watermarks; `ChannelOption.AUTO_READ` or `ctx.read()` allow throttling on the read side. This is backpressure at the I/O transport level; if the application has its own business queue, that queue must also be measured and bounded.

## 11. From Java NIO Selector to Netty EventLoop

Netty hides `SelectionKey` and implements I/O dispatchers for transports such as Java NIO, Linux epoll, or io_uring. A Channel's EventLoop is responsible for coordinating I/O and running callbacks associated with the Channel; one EventLoop can typically manage many Channels. The pipeline handles application-level data and event processing.

| Low-level Java NIO / Reactor | Netty equivalent |
| --- | --- |
| `Selector` + `select()` loop | `EventLoop` with transport/I/O implementation. |
| `ServerSocketChannel.accept()` | `ServerBootstrap.bind()`, accepts child `Channel` and runs `childHandler`. |
| `SocketChannel.connect()/finishConnect()` | `Bootstrap.connect()` returning `ChannelFuture`; `channelActive` when Channel is active. |
| `SelectionKey.OP_READ` and `SocketChannel.read()` | Inbound transport reads and fires `channelRead(...)` / `channelReadComplete(...)`. |
| Outbound queue + `OP_WRITE` + partial write | `ctx.write(...)`, `flush()`, `writeAndFlush(...)`, and Netty-managed outbound buffer. |
| `interestOps` for read throttling | `AUTO_READ`, `ctx.read()`, along with managing pending work volume. |
| `ByteBuffer` | `ByteBuf` with `readerIndex/writerIndex`, allocator, and reference counting. |
| `key.attachment()` | `ChannelHandlerContext`, `Channel.attr(...)`, or per-Channel handler state. |
| `key.cancel()` / `channel.close()` | `ctx.close()` / `ChannelFuture` of the close operation. |

### Netty 4.2 Echo Handler Example

The following snippet illustrates **mapping OP_READ to a Netty callback**. Assume the server has been configured with `ServerBootstrap`, compatible groups/channels, and the child pipeline includes this handler.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

final class EchoHandler extends SimpleChannelInboundHandler<ByteBuf> {
    @Override
    protected void channelRead0(ChannelHandlerContext ctx, ByteBuf data) {
        // SimpleChannelInboundHandler auto-releases the message after callback.
        // retain() keeps 1 extra reference when transferring ownership to outbound.
        ctx.writeAndFlush(data.retain());
    }

    @Override
    public void channelWritabilityChanged(ChannelHandlerContext ctx) {
        if (!ctx.channel().isWritable()) {
            // Pause producing more data from upstream source if any.
        } else {
            // Upstream source can resume once pending data has decreased.
        }
        ctx.fireChannelWritabilityChanged();
    }

    @Override
    public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
        cause.printStackTrace();
        ctx.close();
    }
}
~~~

**Why call `retain()`?** `SimpleChannelInboundHandler<ByteBuf>` automatically releases the inbound message after `channelRead0`; meanwhile, `writeAndFlush` needs continued ownership of the data until outbound processing finishes. `retain()` increments the reference count so the message is not freed prematurely. If using `ChannelInboundHandlerAdapter` and passing the message directly to `writeAndFlush`, the auto-release behavior differs; do not copy-paste `retain`/`release` arbitrarily as it easily causes leaks or `IllegalReferenceCountException`.

**Netty does not turn callbacks into unbounded long-running tasks.** If `channelRead` runs heavy computation, calls blocking JDBC, `Thread.sleep`, or waits on `Future.get()`, the very EventLoop serving many Channels gets blocked. Offload blocking work to an appropriate executor, then return responses to the Channel in a thread-safe way. Combine with `EmbeddedChannel` to test handler ordering, encoders/decoders, and `ByteBuf` release without binding a socket.

## 12. Typical Bugs When Implementing an Event Selection Loop

| Symptom | Common cause | Fix |
| --- | --- | --- |
| Near-100% CPU with no traffic | Keeping `OP_WRITE` when outbound is empty; calling `selectNow()` continuously. | Clear `OP_WRITE` when no data remains; use `select()` or a sensible dispatch strategy. |
| Selector reports ready but `read() == 0` | Readiness is a hint; socket state changed. | Keep connection open, wait for next select; do not infer EOF. |
| Client receives only the beginning of response | Application ignores partial writes. | Retain buffer with `hasRemaining()`, register `OP_WRITE` for remainder. |
| Client connection hangs/`NotYetConnectedException` | Ignoring `finishConnect()` after `connect()==false`. | Register `OP_CONNECT`, complete via `finishConnect()`, manage timeouts. |
| Corrupted reads or merged/split messages | Assuming each `read()` is one message. | Use framing/codec: delimiter, fixed-length, or length field. |
| New connection receives no data | Improper child socket registration or missing `configureBlocking(false)`. | Each child socket must be non-blocking and registered with a valid interest set. |
| `CancelledKeyException` | Handler closed the key but code still checks readiness. | Check `isValid()` after any handler that may close the connection. |
| Duplicate processing of stale events | Missing `iterator.remove()` on `selectedKeys()`. | Remove key as soon as it is popped for processing. |
| Outbound queue grows until OOM | Slow receiver, missing watermarks and pending limits. | Throttle/pause reading, bound queue, apply timeout or close overloaded connections. |
| Latency rises for all clients due to one client | Callback performs heavy work or loop lacks per-tick quota. | Cap time/bytes per tick; offload blocking work to another executor. |
| `ByteBuf` leak/exception in Netty | Wrong reference counting when passing messages between handlers. | Define ownership; use `retain()` and `release()` per handler contract. |

## 13. Self-Check Through Scenarios

**Scenario A: client connecting for the first time.** `SocketChannel.connect(...)` returns `false`. Shortly after, the key has `OP_CONNECT`, but `finishConnect()` throws `ConnectException`. Question: has it connected successfully? Answer: **no**; `OP_CONNECT` readiness also reports failed connection attempts. You must close the channel, report the error per application mechanism, and consider retrying per policy.

**Scenario B: 12 KB waiting to be sent.** `write()` sends 4 KB, then returns 0. Question: may you call `clear()` on the buffer still holding 8 KB? **No**. Keep `position/limit`, continue `OP_WRITE` interest, and discard the buffer only when `hasRemaining()==false`.

**Scenario C: client closes send side while server still has responses.** `read() == -1`. Question: must you close immediately and drop outbound? Depends on the protocol; for the echo in this lesson, the server disables `OP_READ`, **flushes the queue first**, and then closes. If longer-lived TCP half-close is needed, model read/write states separately.

**Scenario D: selector keeps reporting `OP_WRITE` for 10,000 idle clients.** Question: where to fix? Remove `OP_WRITE` from `interestOps` when a client's queue is empty; enable it only while data is pending.

**Hands-on exercises:**

1. Run `SelectorEchoServer` with two TCP clients sending bytes interleaved. Record the order of `OP_ACCEPT` and `OP_READ`; explain why a `select()` pass does not represent a message.
2. Add `totalBytesRead` and `totalBytesWritten` counters and track `pendingBytes` per client. Verify that bytes read equal bytes echoed after a client closes gracefully.
3. Replace raw byte echo with a `\n`-terminated line protocol. Use a buffer to hold leftovers and set a line-length limit so unbounded messages are not accepted.
4. Write a TCP client using `OP_CONNECT`, sending multiple frames from an outbound queue, handling all partial writes and connection timeouts.
5. Map each event in this lesson to Netty callbacks; test the pipeline with `EmbeddedChannel` and describe when `ByteBuf` must be released.

### Quick Assessment Questions

1. **Does `OP_READ` guarantee `read() > 0`?** No; 0 is valid on a non-blocking channel, and -1 can indicate EOF.
2. **Does `OP_CONNECT` guarantee success?** No; `finishConnect()` must be called to confirm connection or receive an error.
3. **When should `OP_WRITE` be enabled?** When the queue has unsent data; disable it once the queue is empty.
4. **Why must partial writes be handled?** Because the bytes accepted by the socket may be fewer than requested; discarding the rest loses data.
5. **Does Netty eliminate the need for backpressure and avoiding blocking?** No; Netty manages the transport, but handlers must still obey resource bounds and never block the EventLoop.

## 14. References

- [Java SE 21 — `Selector`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/channels/Selector.html): selection, ready keys, wakeup, and selection loop.
- [Java SE 21 — `SelectionKey`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/channels/SelectionKey.html): `OP_ACCEPT`, `OP_CONNECT`, `OP_READ`, `OP_WRITE`; interest set and ready set.
- [Java SE 21 — `SocketChannel`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/channels/SocketChannel.html): `connect()`, `finishConnect()`, non-blocking `read/write`, and partial writes.
- [Netty 4.2 — `EventLoop`](https://netty.io/4.2/api/io/netty/channel/EventLoop.html) and [`ChannelPipeline`](https://netty.io/4.2/api/io/netty/channel/ChannelPipeline.html): mapping from I/O to handlers.
- [Netty 4.2 — `ChannelInboundHandler`](https://netty.io/4.2/api/io/netty/channel/ChannelInboundHandler.html), [`ChannelConfig`](https://netty.io/4.2/api/io/netty/channel/ChannelConfig.html), and [`WriteBufferWaterMark`](https://netty.io/4.2/api/io/netty/channel/WriteBufferWaterMark.html): callbacks and read/write throttling.

The key point when moving from Java NIO to Netty is understanding the **underlying mechanism**: the selector detects readiness, the EventLoop coordinates I/O, the pipeline processes data, and send/receive state must still be controlled. With that, you can explain the root causes of hangs, lost bytes, high CPU, and memory pressure instead of looking only at handler callbacks.
