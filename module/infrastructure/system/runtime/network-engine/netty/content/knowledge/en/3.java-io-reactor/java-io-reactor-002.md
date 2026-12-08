# Non-blocking I/O with Channel, Selector, and SelectionKey

> **Chapter: Java I/O and Reactor**  
> **Scope:** Low-level Java NIO and how these concepts lead to the Reactor/EventLoop model in Netty. This lesson belongs to the `RUNTIME_NETWORK_ENGINE_NETTY` module, supporting the goals of building asynchronous network clients/servers, understanding the event loop, managing buffers, and avoiding blocking I/O threads.

## 1. Why Is Non-blocking I/O Needed?

Suppose a TCP server maintains many concurrent connections. With a simple **one thread per connection** design, a thread calling `InputStream.read()` may wait a long time until data arrives. This approach is easy to write and fits many systems, but when the number of connections is large, managing threads, stacks, and context switches can become a significant portion of overhead.

**Non-blocking I/O** allows a program to request read/write operations on a channel and receive a result immediately at call time:

- `read() > 0`: some number of bytes were read;
- `read() == 0`: there are currently no bytes available to read from the non-blocking channel;
- `read() == -1`: the peer has ended its sending side, meaning the input stream has reached EOF;
- `write()` may write **fewer** bytes than are in the buffer, or even 0 bytes if more data cannot currently be accepted.

A problem arises: if you simply loop `read()` when the result is 0, CPU will be wasted on **busy polling**. Java NIO solves this with **`Selector`**, allowing one thread to wait for notifications that one or more channels are capable of performing the I/O operations of interest.

This forms the foundation for the **Reactor pattern**:

1. Register channels and the types of events to monitor.
2. Wait for the selector to report which channels are ready.
3. Retrieve the events and dispatch them to the corresponding processing logic.
4. Update read/write interests and return to waiting.

**Important distinction:** the socket is configured as **non-blocking**; the `selector.select()` call **may block the thread** while no events are available. This purposeful waiting does not contradict non-blocking I/O design: the thread is not stuck inside a dedicated `read()` call for a single connection, and can instead serve many connections after each `select()` return.

## 2. The Channel – Selector – SelectionKey Triad

### 2.1. Channel: The Object Representing an I/O Channel

`Channel` is the general interface in Java NIO. For networking that can be registered with a selector, common classes include:

| Class | Role | Main operations |
|---|---|---|
| `ServerSocketChannel` | Listens for new TCP connections | `bind()`, `accept()` |
| `SocketChannel` | Established or connecting TCP connection | `connect()`, `finishConnect()`, `read()`, `write()` |
| `DatagramChannel` | Sends/receives UDP datagrams | `send()`, `receive()`, `read()/write()` when connected |
| `SelectableChannel` | Superclass supporting selector registration | `configureBlocking(false)`, `register()` |

Each `SocketChannel` represents a specific connection. A `ServerSocketChannel` is only used to **accept new connections**, not to read TCP payloads from accepted clients.

Before registering with a selector, the channel must be switched to non-blocking mode:

~~~java
ServerSocketChannel server = ServerSocketChannel.open();
server.configureBlocking(false);
server.bind(new InetSocketAddress("127.0.0.1", 9000));
~~~

If you register a channel that is still in blocking mode with a selector, Java throws `IllegalBlockingModeException`.

**Note:** `FileChannel` is not a `SelectableChannel`; you cannot use `FileChannel.register(selector, ...)` to wait on disk files via this mechanism.

### 2.2. Selector: The I/O Event Multiplexer

`Selector` is an object managing a set of registered channels, providing the following methods:

- `select()`: waits until at least one channel is ready, the selector is woken up, or a corresponding condition causes the call to return;
- `select(timeout)`: waits for at most the specified duration;
- `selectNow()`: checks immediately without waiting;
- `selectedKeys()`: the set of selected keys;
- `keys()`: the set of currently registered keys;
- `wakeup()`: wakes up a waiting select call or causes the next select call to return immediately according to API rules.

Usually there is **a single loop** responsible for calling `select()` and processing the selected-key set. The number of channels managed by a selector does not equate to the number of Java threads that must be created. Each channel is registered once with a specific selector per registration session; changing selectors requires managing re-registration and lifecycle.

### 2.3. SelectionKey: The Link Between Channel and Selector

When calling:

~~~java
SelectionKey key = channel.register(
    selector,
    SelectionKey.OP_READ,
    connectionState
);
~~~

`register()` returns a `SelectionKey` representing the registration relationship between the channel and the selector. You can think of a key as a **registration token** containing:

- `key.channel()`: which channel is being monitored;
- `key.selector()`: the selector owning the registration;
- `key.interestOps()`: which operation types the application **wants to be notified about**;
- `key.readyOps()`: which operation types the selector **just reported as ready to perform**;
- `key.attachment()`: arbitrary connection state attached by the application;
- `key.isValid()` and `key.cancel()`: check/cancel the registration.

#### Four Common Operation Types

| Flag | Registered for | Meaning |
|---|---|---|
| `OP_ACCEPT` | `ServerSocketChannel` | Can accept a new connection |
| `OP_CONNECT` | Connecting `SocketChannel` | Can complete the connect process via `finishConnect()` |
| `OP_READ` | `SocketChannel`/`DatagramChannel` | Can read or detect related states such as EOF/error |
| `OP_WRITE` | `SocketChannel`/`DatagramChannel` | Currently capable of writing some data; does not mean all data will be written |

The flags are **bit masks** and can be combined:

~~~java
key.interestOps(SelectionKey.OP_READ | SelectionKey.OP_WRITE);
~~~

However, not every channel supports every flag. `validOps()` indicates the valid operations for the channel type. For example, `OP_ACCEPT` is not used on a connected `SocketChannel`.

### 2.4. Interest vs. Readiness

Suppose `interestOps = OP_READ`. Bytes arrive at the socket, the selector places the key into `selectedKeys`, and `key.isReadable()` returns `true`. This is a **readiness** notification, not a notification that the application has been handed a complete message.

- The socket may only be able to read **part** of the data.
- A selection result may be triggered by EOF/error; the I/O operation still needs to handle the return value or exception.
- Readiness status can change between checking and invoking I/O.
- `OP_WRITE` is frequently ready whenever the send buffer has space. Keeping interest in `OP_WRITE` when there is nothing to send easily causes continuous wakeup loops.

Therefore, the practical rule is **only enable `OP_WRITE` when there is actually data waiting to be sent**, and turn it off once everything has been sent.

## 3. Lifecycle of a Non-blocking TCP Server

Overview diagram:

~~~mermaid
flowchart TD
    A["Open Selector"] --> B["Open ServerSocketChannel"]
    B --> C["configureBlocking(false), bind"]
    C --> D["register(OP_ACCEPT)"]
    D --> E["selector.select()"]
    E --> F["Iterate selectedKeys and remove each key"]
    F --> G{"Which operation is key ready for?"}
    G -->|ACCEPT| H["accept client, configure non-blocking, register OP_READ"]
    G -->|READ| I["Read into ByteBuffer, handle EOF and 0 result"]
    G -->|WRITE| J["Write pending portion; update interestOps"]
    H --> K["Close or cancel key when needed"]
    I --> K
    J --> K
    K --> E
~~~

Basic steps:

~~~java
try (Selector selector = Selector.open();
     ServerSocketChannel server = ServerSocketChannel.open()) {

    server.configureBlocking(false);
    server.bind(new InetSocketAddress("127.0.0.1", 9000));
    server.register(selector, SelectionKey.OP_ACCEPT);

    while (!Thread.currentThread().isInterrupted()) {
        selector.select();

        Iterator<SelectionKey> iterator =
            selector.selectedKeys().iterator();

        while (iterator.hasNext()) {
            SelectionKey key = iterator.next();
            iterator.remove(); // Required to consume the selectedKeys set properly.

            if (!key.isValid()) {
                continue;
            }

            if (key.isAcceptable()) {
                // Accept new connection.
            }
            if (key.isReadable()) {
                // Read data or EOF.
            }
            if (key.isValid() && key.isWritable()) {
                // Send remaining bytes.
            }
        }
    }
}
~~~

**Why must `iterator.remove()` be called?** `selectedKeys()` is a set consumed by the application. The selector does not automatically remove processed keys from this set. Forgetting to remove them can cause the code to repeatedly reprocess an old key or misinterpret the event list in subsequent rounds.

**Why check `isValid()` before continuing?** During reading, a channel may be closed or its key cancelled. Calling further checks or updates on an invalid key can throw `CancelledKeyException`.

## 4. ByteBuffer and the Meaning of Partial Read/Write

### 4.1. Position, Limit, Capacity

Most Java NIO examples combine `SocketChannel` with `ByteBuffer`. Three parameters to understand:

- `capacity`: maximum capacity of the buffer;
- `position`: index of the next byte to read/write;
- `limit`: boundary that must not be exceeded in the current mode.

Right after creating `ByteBuffer.allocate(8)`, we have `position = 0`, `limit = 8`. After reading from the socket into the buffer, `position` advances. For the application to read out the bytes just received, call `flip()`. After processing, use `compact()` to retain unprocessed data and create space for further reading.

~~~java
ByteBuffer buffer = ByteBuffer.allocate(8);

// Write mode: position = 0, limit = capacity.
int count = socketChannel.read(buffer); // Suppose count = 5.

// Switch to read mode: position = 0, limit = 5.
buffer.flip();

while (buffer.hasRemaining()) {
    byte value = buffer.get();
    // Consume byte.
}

// Keep unconsumed portion (if any), return to write mode.
buffer.compact();
~~~

`clear()` resets position/limit to overwrite old data; it **does not erase bytes from memory** and will lose track of unprocessed data if called at the wrong time. `compact()` retains unread bytes, suitable for protocols with incomplete frames.

### 4.2. TCP Is a Byte Stream, Not a Message Stream

If a client calls `write()` once with 100 bytes, the server might see 40 bytes in the first `read()` and 60 bytes in the next. Conversely, two small client `write()` calls might appear together in a single server read.

Thus, a message-based protocol needs to define **framing**:

- Length header: 4-byte length + payload;
- Delimiter character: e.g., newline for simple text protocols;
- Fixed length: each message has a predetermined byte count.

Never assume `read()` returns exactly one request. When parsing header/payload, enforce length limits and handle receiving **part of a header** or **part of a payload**.

### 4.3. Partial Writes Are Normal

Suppose you want to send 8 KiB, but the kernel currently accepts only 2 KiB more:

~~~java
ByteBuffer outgoing = ...; // Already flipped, ready to be read out.
int sent = socketChannel.write(outgoing);

// If outgoing.hasRemaining() == true:
//   data was not fully sent;
//   keep the buffer, enable OP_WRITE, continue sending when ready.
~~~

Do not `clear()` or discard the buffer while unsent bytes remain. Do not actively wait using an infinite loop calling `write()` until empty if the socket is not currently writable.

## 5. Complete Example: TCP Echo Server with Selector

The practical example below uses plain Java NIO to echo a **byte stream**. Whatever bytes the server receives, it tries to send back without defining message boundaries itself. The goal is to observe `OP_ACCEPT`, `OP_READ`, `OP_WRITE`, partial writes, and basic backpressure.

Each client has a buffer of at most **8 KiB** holding bytes received but not yet fully echoed back. When the buffer is full, the server temporarily disables `OP_READ` for that client; once writes make space in the buffer, the server re-enables reading. This is a minimal read/write throttling mechanism to avoid creating an unbounded response queue in the example code.

Save as `NioEchoServer.java`:

~~~java
import java.io.IOException;
import java.net.InetSocketAddress;
import java.nio.ByteBuffer;
import java.nio.channels.SelectionKey;
import java.nio.channels.Selector;
import java.nio.channels.ServerSocketChannel;
import java.nio.channels.SocketChannel;
import java.util.ArrayList;
import java.util.Iterator;

public final class NioEchoServer {
    private static final int PORT = 9000;
    private static final int BUFFER_SIZE = 8 * 1024;

    private static final class ClientState {
        // Always kept in write mode, except temporarily flipped during onWritable().
        final ByteBuffer pendingEcho = ByteBuffer.allocate(BUFFER_SIZE);
        boolean inputClosed;
    }

    public static void main(String[] args) throws IOException {
        try (Selector selector = Selector.open();
             ServerSocketChannel server = ServerSocketChannel.open()) {

            server.configureBlocking(false);
            server.bind(new InetSocketAddress("127.0.0.1", PORT));
            server.register(selector, SelectionKey.OP_ACCEPT);
            System.out.println("Echo server: 127.0.0.1:" + PORT);

            try {
                while (!Thread.currentThread().isInterrupted()) {
                    selector.select();

                    Iterator<SelectionKey> it =
                        selector.selectedKeys().iterator();

                    while (it.hasNext()) {
                        SelectionKey key = it.next();
                        it.remove();

                        if (!key.isValid()) {
                            continue;
                        }

                        try {
                            if (key.isAcceptable()) {
                                onAccept(selector, key);
                            } else {
                                if (key.isReadable()) {
                                    onReadable(key);
                                }
                                if (key.isValid() && key.isWritable()) {
                                    onWritable(key);
                                }
                            }
                        } catch (IOException error) {
                            if (key.channel() instanceof ServerSocketChannel) {
                                throw error; // Listener error: do not silently ignore.
                            }
                            closeKey(key); // Per-client error: close connection.
                        }
                    }
                }
            } finally {
                // Close client channels too, not just selector and listener.
                for (SelectionKey key : new ArrayList<>(selector.keys())) {
                    closeKey(key);
                }
            }
        }
    }

    private static void onAccept(Selector selector, SelectionKey key)
            throws IOException {
        ServerSocketChannel listener = (ServerSocketChannel) key.channel();
        SocketChannel client;

        // accept() may return null if no connections are waiting.
        while ((client = listener.accept()) != null) {
            try {
                client.configureBlocking(false);
                client.register(
                    selector,
                    SelectionKey.OP_READ,
                    new ClientState()
                );
            } catch (IOException error) {
                client.close();
                throw error;
            }
        }
    }

    private static void onReadable(SelectionKey key) throws IOException {
        SocketChannel client = (SocketChannel) key.channel();
        ClientState state = (ClientState) key.attachment();

        // pendingEcho is in write mode, position = bytes waiting to be echoed.
        int received = client.read(state.pendingEcho);

        if (received == -1) {
            // Peer closed send half; still try to flush received bytes.
            state.inputClosed = true;
        }

        updateInterest(key, state);
    }

    private static void onWritable(SelectionKey key) throws IOException {
        SocketChannel client = (SocketChannel) key.channel();
        ClientState state = (ClientState) key.attachment();

        state.pendingEcho.flip();
        client.write(state.pendingEcho); // May write only a partial amount.
        state.pendingEcho.compact();     // Keep unsent portion.

        updateInterest(key, state);
    }

    private static void updateInterest(
            SelectionKey key, ClientState state) {

        if (state.inputClosed && state.pendingEcho.position() == 0) {
            closeKey(key);
            return;
        }

        int interest = 0;

        // Only continue reading if there is room for bytes waiting to be echoed.
        if (!state.inputClosed && state.pendingEcho.hasRemaining()) {
            interest |= SelectionKey.OP_READ;
        }

        // Only request WRITE notification when bytes are actually pending.
        if (state.pendingEcho.position() > 0) {
            interest |= SelectionKey.OP_WRITE;
        }

        key.interestOps(interest);
    }

    private static void closeKey(SelectionKey key) {
        key.cancel();
        try {
            key.channel().close();
        } catch (IOException ignored) {
            // Demo ignores error during cleanup.
        }
    }
}
~~~

Key characteristics of the example:

1. **One thread handles multiple clients:** the program has only one selector loop; calls to `accept`, `read`, and `write` run briefly inside the loop.
2. **Conditionally enabled `OP_WRITE`:** after each read, if the buffer has pending data, `OP_WRITE` is enabled; once everything is written, the flag is turned off.
3. **`OP_READ` reflects available space:** when `pendingEcho` is full, the server disables reading. After part of it is sent, `compact()` frees space and reading is re-enabled.
4. **EOF is handled separately:** when the peer closes its send half (`read == -1`), the server still sends the remaining received bytes before closing the socket.
5. **No unbounded buffers:** each connection uses a fixed-size buffer. In return, this is only streaming echo; complex business protocols may require queue policies, timeouts, and system-wide limits.
6. **Very short tasks on the event loop:** the code does not call a database, synchronous HTTP, or `Thread.sleep()` inside handlers.

Intentional limitations of the demo: no TLS, client count limits, connection timeouts, metrics, detailed exception categorization, or administrative shutdown API. In a real system, fairness must also be considered: an unbounded `accept()` loop per tick can hold the CPU too long if connections arrive continuously.

### 5.1. Running and Testing on Localhost

Using JDK 17+:

~~~bash
javac NioEchoServer.java
java NioEchoServer
~~~

Open a second terminal; you can use a TCP client or try the following Java program (save as `EchoClient.java`):

~~~java
import java.net.Socket;
import java.nio.charset.StandardCharsets;

public final class EchoClient {
    public static void main(String[] args) throws Exception {
        try (Socket socket = new Socket("127.0.0.1", 9000)) {
            byte[] request = "xin chao Netty".getBytes(StandardCharsets.UTF_8);
            socket.getOutputStream().write(request);
            socket.shutdownOutput(); // Signal sending is finished.

            byte[] response = socket.getInputStream().readAllBytes();
            System.out.println(new String(response, StandardCharsets.UTF_8));
        }
    }
}
~~~

Expected output: `xin chao Netty`. This client **intentionally uses a blocking Socket** to simplify testing the server; that does not make the server lose its non-blocking nature. The demo server binds only to `127.0.0.1`, so it will not accept connections from other hosts.

### 5.2. Why Not Enable OP_WRITE from the Start?

Suppose a client has just connected and has no response bytes yet. If you register:

~~~java
client.register(selector,
    SelectionKey.OP_READ | SelectionKey.OP_WRITE);
~~~

Sockets usually have space in the send buffer, so the selector can continuously report `isWritable() == true` even when the application has no data to send. As a result, the event loop runs many useless iterations, increasing CPU usage. In the echo server above, the application enables `OP_WRITE` only when `pendingEcho.position() > 0`, eliminating unnecessary loops.

### 5.3. Why Only Flip ByteBuffer Inside onWritable?

`pendingEcho` is kept **in write mode** while idle between events. When the socket reports writable, the server switches the buffer to read mode with `flip()`, calls `write()`, then `compact()`. This preserves an easily verifiable invariant:

> After every callback, `pendingEcho.position()` equals the number of bytes received but not yet echoed.

If you forget `compact()` and call `clear()` after a partial write, the remaining bytes will be lost. If you forget `flip()`, `write()` may try to send the empty region instead of the newly received data.

## 6. Non-blocking Connect on the Client Side

When a client uses `SocketChannel` in non-blocking mode itself, `connect()` may not finish immediately:

~~~java
SocketChannel channel = SocketChannel.open();
channel.configureBlocking(false);

boolean connected = channel.connect(
    new InetSocketAddress("127.0.0.1", 9000)
);

int initialInterest = connected
    ? SelectionKey.OP_READ
    : SelectionKey.OP_CONNECT;

SelectionKey key = channel.register(selector, initialInterest);

// Inside the event loop:
if (key.isConnectable()) {
    SocketChannel client = (SocketChannel) key.channel();
    if (client.finishConnect()) {
        key.interestOps(SelectionKey.OP_READ);
    }
}
~~~

`OP_CONNECT` **does not guarantee** the connection succeeded; `finishConnect()` can throw `IOException` if the connection was refused or an error occurred. Properly close the channel and cancel the key on failure. For a client sending data, partial writes and `OP_WRITE` must also be managed similarly to the server.

The snippet above illustrates registration and connection completion; it assumes `selector` and the loop have already been created, and does not include timeouts or full send/receive code.

## 7. Reading a Length-Framed TCP Protocol

An echo server can return bytes immediately, but a business protocol needs to determine when **a message is complete**. Suppose the protocol uses:

~~~text
[4-byte payload length - big-endian][payload of exactly N bytes]
~~~

Initial parser state must preserve incomplete bytes across multiple reads. The illustrative code below assumes `buffer` has received more data and is in write mode:

~~~java
buffer.flip(); // Switch to reading the newly received bytes.

while (buffer.remaining() >= Integer.BYTES) {
    buffer.mark();           // Position at start of header.
    int length = buffer.getInt();

    if (length < 0 || length > MAX_FRAME_BYTES) {
        throw new IllegalArgumentException("Invalid frame length");
    }

    if (buffer.remaining() < length) {
        buffer.reset();       // Not enough payload yet; keep the header too.
        break;
    }

    byte[] payload = new byte[length];
    buffer.get(payload);

    // Process one complete message; do not perform blocking work here.
    handleFrame(payload);
}

buffer.compact(); // Retain incomplete header/payload for subsequent reads.
~~~

The `buffer` must be sized to hold the largest frame plus header size, or an explicitly bounded accumulation mechanism must be implemented. In real examples, bound the total number of pending frames, total memory per connection, and parser complexity.

**Safety note:** check `length` *before* allocating `new byte[length]`; never trust a client-supplied length field. The parser must handle cases where the first 2 header bytes arrive first, the next 2 arrive later, and multiple frames arrive in a single read.

In Netty, similar tasks are typically packaged using `LengthFieldBasedFrameDecoder` and handlers inside a `ChannelPipeline`.

## 8. The Reactor Pattern: From Java NIO to Netty EventLoop

Java NIO provides the mechanism; Reactor is a way of **structuring a system** on top of that mechanism.

~~~mermaid
flowchart LR
    A["Multiple SocketChannels"] --> B["Selector / demultiplexer"]
    B --> C["Reactor loop"]
    C --> D["Accept handler"]
    C --> E["Read / decode handler"]
    C --> F["Write / flush handler"]
    E --> G["Short business processing"]
    G --> F
    G --> H["Worker pool for blocking/heavy tasks"]
    H --> I["Return result to loop"]
    I --> F
~~~

A typical Reactor loop has:

- **Demultiplexer:** `Selector` indicates which channels have events.
- **Event loop:** loop thread receiving and dispatching events.
- **Handler:** code handling accept, decode, read, write, exception.
- **Connection state:** per-connection data (e.g., buffer, parser, last access timestamp).
- **Task queue:** queue of work to run on the event loop when results from other threads are handed back.

### 8.1. Single or Multiple Reactor Models

| Organization | Advantage | Limitation |
|---|---|---|
| One selector and one event-loop thread | Easy to understand, little synchronization | One slow callback affects all connections on the same loop |
| One acceptor, multiple event loops serving connections | Distributes many connections across multiple CPUs | Adds routing and loop-group management |
| Event loop combined with worker pool | Separates heavy/synchronous processing from I/O | Requires bounded queues, timeouts, result ordering, and error strategy |

Netty materializes these structures as `EventLoopGroup`, `EventLoop`, `Channel`, `ChannelPipeline`, `ChannelHandler`, `ByteBuf`, and futures/promises for asynchronous operations. With the NIO transport, Netty uses a selector-like mechanism underneath; with native transports (e.g., epoll or kqueue), the demultiplexing implementation may differ, while the programming model remains similar.

### 8.2. Why Must the EventLoop Not Be Blocked?

An event loop usually serves **many connections**. If a handler calls synchronous JDBC, `Thread.sleep(5000)`, or waits on a future with `Future.get()`, the loop may pause processing other channels on the same thread.

The solution is to offload potentially blocking work to an appropriate executor/worker and bound the number of submitted tasks. When a result completes, schedule the connection state update on the event loop; clear conventions for **thread ownership** and response ordering are required.

Conceptual example:

~~~java
// Pseudocode: worker does not mutate connection state directly.
// On worker pool:
Result result = doBlockingWork(input);
eventLoop.execute(() -> sendResponse(channel, result));
~~~

In plain Java NIO there is no built-in `eventLoop.execute()`; the application must build a queue that runs on the selector thread. Netty already provides task scheduling APIs on `EventLoop`.

### 8.3. Waking Up the Selector When Work Arrives from Another Thread

Suppose a worker finishes a computation and needs to update `interestOps`. Do not let the worker concurrently modify buffers or state used by the selector loop. Instead, pass the task into a thread-safe queue:

~~~java
ConcurrentLinkedQueue<Runnable> pendingTasks =
    new ConcurrentLinkedQueue<>();

// Worker thread:
pendingTasks.offer(() -> {
    if (key.isValid()) {
        key.interestOps(key.interestOps() | SelectionKey.OP_WRITE);
    }
});
selector.wakeup(); // Prompt the event loop to process pendingTasks.

// Inside the event loop, after select() returns:
Runnable task;
while ((task = pendingTasks.poll()) != null) {
    task.run();
}
~~~

This snippet **illustrates the mechanism**, requiring imports for `java.util.concurrent.ConcurrentLinkedQueue` and `java.nio.channels.SelectionKey`, and logic inside the task must obey buffer ownership, connection closing, and error-handling contracts. `wakeup()` only wakes the selector; it **does not execute** the task itself. In a real application, place queue processing at a fixed point in the loop and bound work per tick to maintain fairness.

## 9. Backpressure, Resources, and Common Pitfalls

### 9.1. Backpressure in Both Directions

When a data source is faster than its destination, data has to wait somewhere: kernel buffers, application buffers, or business queues. Left uncontrolled, memory and latency will grow.

A minimal non-blocking strategy:

1. Limit pending write bytes per connection and globally for the server.
2. Enable `OP_WRITE` only when bytes remain to be sent; do not busy-spin if `write()` returns 0.
3. Pause `OP_READ` when the output buffer/queue is full, and re-enable it when able to accept more.
4. When a business queue is full, reject requests or close connections according to a documented policy.
5. Monitor queue state, write-zero occurrences, connection stall duration, and rejections.

**Read throttling does not solve all forms of overload:** the kernel still buffers, clients may keep sending, business logic may keep generating results, and many connections can accumulate data together. System-level limits and monitoring under real load are required.

### 9.2. Do Not Confuse Readiness with Completion

Java NIO `Selector` monitors **I/O readiness**: capability to read/write. This differs from the **completion notification** model typically associated with `AsynchronousChannelGroup` and `AsynchronousSocketChannel`. In the readiness model, the application itself calls `read()/write()` after being notified; in the completion model, the application receives notification once an operation has finished.

Calling a system "asynchronous" does not excuse skipping handling `0`, partial writes, EOF, exceptions, or event ordering.

### 9.3. Lifecycle of Key, Channel, and Selector

- When a client fails: `key.cancel()`, close `SocketChannel`, and release associated buffers/state.
- `key.cancel()` cancels the registration, but does not replace **closing the socket**.
- When stopping the server: stop accepting new connections, process or cancel pending work according to policy, close client channels, and then close the listener/selector.
- Track the number of open connections to detect resource leaks; do not assume closing `Selector` automatically closes all registered sockets.

### 9.4. Common Error Table

| Symptom | Possible cause | Resolution |
|---|---|---|
| High CPU when server is idle | Keeping `OP_WRITE` enabled permanently; loop self-polling `read() == 0` | Enable WRITE interest only when bytes are pending; use `select()` |
| Lost bytes or incomplete echo | Writing once then `clear()` even though buffer still has data | Check `hasRemaining()`, retain data, and register WRITE |
| Corrupted parsing or merged messages | Assuming TCP preserves `write()` boundaries | Use length-prefix/delimiter and an accumulating parser |
| No new events despite open socket | Incorrect interest registration or invalid key | Check `interestOps`, `validOps`, `isValid` |
| Cannot register channel | Missing `configureBlocking(false)` | Switch channel to non-blocking before `register` |
| Loop stalls when one client sends a request | Callback performs blocking JDBC/HTTP | Offload, set timeouts, and bound queues |
| RAM grows with slow clients | Unbounded write queue | Bound memory, pause reading, apply overload policy |
| Exception when switching processing threads | Unsynchronized access to channel state | Serialize tasks onto the event loop, use `wakeup()` |
| Many unused sockets remaining open | Forgot to close socket after `cancel()` or error | Clean up resources on every exit path |

## 10. Is Selector Always Better Than Blocking I/O?

No. With few connections and simple processing, a blocking design or virtual threads (Java 21+) can be easier to program and maintain. `Selector` is well suited when **a small number of threads must manage many connections**, with explicit readiness control and buffer management. In return, the developer must maintain state machines, framing, write queues, timeouts, and connection lifecycles manually.

A standard HTTP application should usually start from a framework or high-level client library. A gateway with a custom TCP/UDP protocol, many long-lived connections, and a custom codec can benefit from Netty, which hides much of the selector boilerplate and provides pipeline handlers, buffer management, and appropriate transports.

**Do not assume an application using Selector will outperform every other option.** Compare under equal processing workload and measure p95/p99 latency, throughput, CPU, memory, stable connection count, and behavior under high load.

## 11. Practice and Self-Check Questions

### Exercise 1 — Identifying Interest and Readiness

A `SocketChannel` is registered with `OP_READ`. The selector returns the key with `isReadable() == true`, yet `read()` returns 0. Explain why you must not loop continuously calling `read()`; what should the loop do next? How is `read() == -1` different?

**Hint:** readiness does not guarantee a complete message. Finish or update state handling, keep appropriate interests, and continue the `select()` loop; EOF must be managed according to close or half-close policy.

### Exercise 2 — Testing Partial Write and Backpressure

Using the echo server, create multiple clients sending large payloads while reading responses very slowly. Observe `pendingEcho.position()`, the count of `write() == 0`, and changes in `interestOps`. Explain why `OP_READ` must be turned off when the buffer is full and `OP_WRITE` must be turned off when the buffer is empty.

**Expectation:** the buffer does not exceed 8 KiB per connection at the application layer; nonetheless, total server memory must still account for kernel buffers and connection states.

### Exercise 3 — Length-Prefix Framing

Design a decoder with a maximum 64 KiB payload limit. The client sends the 4-byte header in two batches (2 + 2), then the payload in three batches. Describe `position/limit` after each `flip/compact`, emitting the message only once the payload is complete, and rejecting negative or oversized lengths.

### Exercise 4 — Comparing Java NIO and Netty

Fill in the table according to your understanding:

| Responsibility | Plain Java NIO | Netty |
|---|---|---|
| Waiting for I/O events | `Selector` and `select()` | `EventLoop`/transport implementation |
| Managing TCP connections | `SocketChannel` + `SelectionKey` | `Channel` |
| Reading/writing and managing buffers | `ByteBuffer` | `ByteBuf` (may use reference counting) |
| Splitting frames, codecs | Implement parser/encoder manually | Codec handlers in `ChannelPipeline` |
| Running handlers sequentially on the I/O thread | Build Reactor loop manually | `EventLoop` and handler callbacks |
| Testing pipelines | Build test harness/sockets manually | `EmbeddedChannel` for many handler tests |

When working with Netty, remember: receiving `channelRead` notifications, writing via `writeAndFlush`, managing `ByteBuf`/reference counting, and avoiding blocking the event loop are direct continuations of the non-blocking I/O principles just learned.

## 12. Summary of Key Takeaways

- `Channel` represents an I/O channel; `Selector` aggregates events; `SelectionKey` holds registration, interest, and readiness.
- A non-blocking socket can read 0 bytes, read EOF, or write partially; the program must handle all of these outcomes.
- `OP_WRITE` should be enabled only when pending data exists; `selectedKeys` must be consumed properly; `interestOps` controls which events the loop wants to receive.
- `ByteBuffer.flip()` enables reading received data; `compact()` preserves unprocessed bytes. TCP requires framing if the application processes messages.
- Reactor separates waiting for I/O from handler logic, forming the foundation for understanding Netty's `EventLoop`, `Channel`, codecs, and pipelines.
- Applications must manage backpressure, resource limits, timeouts, errors, and avoid blocking tasks directly inside the event loop.

Once you master the **Channel – Selector – SelectionKey** triad, you will understand why Netty organizes execution around EventLoop and ChannelPipeline, as well as the problems Netty solves in place of writing a Reactor from scratch.
