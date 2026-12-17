# Selector, SelectionKey, and Reclaiming Channels in NIO

Java NIO allows one thread to monitor multiple non-blocking channels via Selector. Instead of dedicating one platform thread per waiting socket, an event loop calls select() to determine which channels can accept, connect, read, or write. This model reduces thread counts for many concurrent connections, yet each channel still holds OS resources such as sockets and file descriptors; the selector itself also holds resources and state that must be managed.

The NIO lifecycle has three objects to distinguish:

- **SelectableChannel** represents an I/O endpoint such as SocketChannel, ServerSocketChannel, or DatagramChannel.
- **Selector** monitors readiness of registered channels.
- **SelectionKey** is the registration between one channel and one selector, holding interest operations, ready operations, and an attachment.

A common mistake is equating canceling a SelectionKey with closing a socket. cancel() merely marks the registration for removal; the channel stays open until its owner closes it. Conversely, closing a selector frees selector resources and invalidates keys, but does not automatically close all registered channels. Ownership and cleanup must be designed across all three layers.

Within **RUNTIME_RESOURCE_MANAGEMENT**, this lesson helps learners manage selector, key, and channel lifecycles; release file descriptors promptly; clean up attachments/buffers; handle cancellation and shutdown; and monitor connection counts and event-loop load.

## Learning Objectives

After this lesson, learners can:

- Explain the roles of Selector, SelectionKey, and SelectableChannel.
- Register non-blocking channels with appropriate interest operations.
- Distinguish interestOps and readyOps.
- Process the selected-key set properly so stale keys are not reprocessed.
- Distinguish key cancellation, channel close, and selector close.
- Understand when cancellations are deregistered from the selector.
- Manage attachments, buffers, and state tied to each connection.
- Handle partial reads/writes, accepts, and non-blocking connects.
- Coordinate the event loop with other threads via a task queue and wakeup().
- Close connections, selectors, and listeners in a clear shutdown sequence.
- Monitor file descriptors, active keys, pending bytes, and resource-limit errors.

## 1. The Three Objects and Their Relationships

### 1.1. SelectableChannel

SelectableChannel is a channel that can register with a Selector. Common types in network servers:

- ServerSocketChannel: listens for and accepts TCP connections.
- SocketChannel: reads/writes a TCP connection.
- DatagramChannel: sends/receives UDP datagrams.

Channels must be in non-blocking mode before registering with a selector. Call configureBlocking(false) before register(); if a channel is still blocking, registration throws IllegalBlockingModeException.

FileChannel is not a SelectableChannel and cannot register directly with Selector this way. AsynchronousSocketChannel uses its own asynchronous channel group model rather than Selector registrations.

### 1.2. Selector

Selector is the multiplexing object. An event loop can use one selector to monitor many channels. When a channel is ready for an operation, the selector places its SelectionKey into the selected-key set.

Selector is also a closeable resource. Providers may use OS mechanisms like poller, epoll, kqueue, or equivalents; a selector can hold native descriptors, pipes/event handles, and internal memory.

### 1.3. SelectionKey

SelectionKey represents a registration between one channel and one selector. A channel can register with multiple selectors; each channel-selector pair has its own key. Re-registering the same channel with the same selector while a key is valid returns the existing key and updates interest operations/attachment per the API.

A key holds:

- channel(): the registered channel.
- selector(): the selector managing the registration.
- interestOps(): operations the application wants to monitor.
- readyOps(): operations currently reported ready.
- attachment(): application state object attached to the key.
- isValid(): whether the registration is still valid.

Keys do not own sockets on behalf of the application. They are handles for registration and readiness.

Relationship diagram:

~~~mermaid
flowchart TD
    A["Event loop"] --> B["Selector"]
    B --> C["SelectionKey A"]
    B --> D["SelectionKey B"]
    C --> E["SocketChannel A"]
    D --> F["SocketChannel B"]
    C --> G["Attachment / connection state"]
    D --> H["Attachment / connection state"]
    E --> I["Socket and file descriptor"]
    F --> J["Socket and file descriptor"]
~~~

Selector manages keys; keys reference channels and attachments. Connection owners must still close channels and release application-allocated state.

## 2. Registering Channels and Choosing Interest Operations

### 2.1. Opening a Selector and Server Channel

~~~java
try (Selector selector = Selector.open();
     ServerSocketChannel server = ServerSocketChannel.open()) {

    server.configureBlocking(false);
    server.bind(new InetSocketAddress("0.0.0.0", 8080));
    server.register(selector, SelectionKey.OP_ACCEPT);

    runEventLoop(selector);
}
~~~

Both Selector and ServerSocketChannel are resources closed by try-with-resources. On exiting scope, the server channel and selector are closed in reverse declaration order. Client SocketChannels accepted inside the event loop are separate resources and must still be closed explicitly.

### 2.2. Interest Operations

| Operation | Meaning | Typical Channel |
|---|---|---|
| OP_ACCEPT | New connection can be accepted | ServerSocketChannel |
| OP_CONNECT | Non-blocking connect can complete | SocketChannel |
| OP_READ | Can read without blocking | SocketChannel, DatagramChannel |
| OP_WRITE | Can write without blocking | SocketChannel, DatagramChannel |

Only register operations valid for the channel type. Calling register() with an unsupported operation throws IllegalArgumentException.

### 2.3. Interest Operations Differ from Ready Operations

interestOps expresses what the application wants to watch. readyOps reflects readiness observed by the selector in the most recent selection.

For example, a SocketChannel may express interest in OP_READ and OP_WRITE, while readyOps at a given moment reports only OP_READ. Readiness does not guarantee one read() returns full data; read() can still return 0 in non-blocking mode.

Check using key.isReadable(), key.isWritable(), key.isAcceptable(), or key.isConnectable(). readyOps() with bitmasks can be used when combined handling is needed.

### 2.4. Do Not Leave OP_WRITE Enabled Permanently

Sockets are writable most of the time. Keeping OP_WRITE always registered can cause the selector to wake the event loop continuously even when nothing needs to be sent, causing busy loops and CPU consumption.

Enable OP_WRITE only while the output queue still has unwritten data. Once buffers are completely written, clear OP_WRITE from interestOps and retain only needed operations, usually OP_READ.

Example:

~~~java
key.interestOps(key.interestOps() | SelectionKey.OP_WRITE);
~~~

When no pending data remains:

~~~java
key.interestOps(key.interestOps() & ~SelectionKey.OP_WRITE);
~~~

Before modifying interestOps, verify the key is still valid. If the channel is closed or the key canceled, the call can throw CancelledKeyException.

## 3. Select Loop and Selected-Key Set

### 3.1. Basic Flow

An event loop typically performs:

1. Call selector.select() or select(timeout).
2. Obtain selectedKeys().
3. Iterate over each ready key.
4. Remove the key from the selected-key set via iterator.remove().
5. Check key validity and process the corresponding operation.
6. Close or deregister the connection on error/EOF.

Example:

~~~java
while (running) {
    selector.select();

    Iterator<SelectionKey> iterator =
            selector.selectedKeys().iterator();

    while (iterator.hasNext()) {
        SelectionKey key = iterator.next();
        iterator.remove();

        if (!key.isValid()) {
            continue;
        }

        if (key.isAcceptable()) {
            acceptConnections(key);
        } else if (key.isConnectable()) {
            finishConnection(key);
        } else {
            if (key.isReadable()) {
                readFromChannel(key);
            }
            if (key.isValid() && key.isWritable()) {
                writeToChannel(key);
            }
        }
    }
}
~~~

The selected-key set retains selected keys until the application removes them. Forgetting iterator.remove() leaves old keys in the set on future iterations, causing duplicate processing. Calling clear() after processing everything also works, though iterator.remove() makes clear which key was consumed.

### 3.2. Ready Does Not Guarantee Progress

Readiness is a signal at the time the selector checked. State can change before the application calls read/write:

- read() returns -1 when the peer closed output or stream hit EOF.
- read() returns 0 when no bytes are currently available.
- write() may write part of a buffer or return 0.
- accept() in non-blocking mode may return null if no pending connections remain.

Code must handle all these outcomes instead of assuming each readiness event yields one complete message.

### 3.3. CancelledKeyException

A key can be canceled or a channel closed while the event loop is processing. Reading interestOps/readyOps or calling readiness checks on an invalid key can throw CancelledKeyException.

Keep cleanup scoped per connection and catch exceptions at key-handling boundaries. Never let one faulty key crash the event loop for all other connections.

## 4. cancel(), channel.close(), and selector.close()

These three operations have distinct semantics.

| Operation | Effect on Key | Effect on Channel/Socket | When Appropriate |
|---|---|---|---|
| key.cancel() | Marks key invalid and requests deregistration | Does not close channel | Stop monitoring channel with that selector |
| channel.close() | Cancels all keys associated with channel | Closes channel and releases its resources | End connection/channel lifecycle |
| selector.close() | Invalidates selector's keys, releases selector | Does not close registered channels | Terminate event loop/selector |

### 4.1. key.cancel() Does Not Close the Socket

cancel() adds the key to the selector's cancelled-key set. Removing the key from the selector and deregistering the channel happens during the next selection operation. In the meantime, the key is invalid yet may still remain in internal key sets.

The channel remains open. The socket's file descriptor stays held until the channel is closed or resources are freed by another lifecycle step. Thus, if the goal is ending the connection, calling key.cancel() alone is insufficient.

### 4.2. channel.close() Cancels Associated Registrations

Closing a SelectableChannel renders the channel unusable and cancels keys attached to it. A channel may be registered with multiple selectors; closing the channel affects all of its registrations.

This is usually what the owner must call when a connection ends, the peer closes, or a protocol error occurs.

### 4.3. selector.close() Does Not Close Registered Channels

Closing a selector invalidates keys belonging to that selector and releases the selector's internal resources. Registered channels remain separate resources; you must close them if the application no longer needs them.

Closing only the selector while forgetting client SocketChannels leaves sockets/file descriptors open even though the event loop no longer monitors them.

### 4.4. Flushing Cancellations with a Selection Operation

After key.cancel(), the selector processes the cancelled-key set on the next selection operation. If the event loop needs to force cancellation processing before another management step, it can call selectNow() from the selector-owning thread. Do not treat it as a channel close; channels still require separate close calls.

If the selector is blocked in select(), another thread can call wakeup() to wake the event loop. Submit cleanup requests onto a task queue and call wakeup so the event loop executes cancel/close in one unified coordination flow.

## 5. Attachments and Connection State Lifecycle

Attachments allow binding application state to a SelectionKey. An attachment commonly holds:

- Read and write ByteBuffers.
- Output queues or lists of pending messages.
- Protocol decoder/encoder state.
- Authentication/session context.
- Timeout, metrics, or request correlation metadata.

### 5.1. Attachments Can Retain Heap Long-Term

A key holds its attachment; the attachment holds large buffers, sessions, callbacks, or object graphs. If a key is canceled while code retains a reference to the key, the attachment can stay pinned on the heap.

When closing a connection:

1. Cancel the key.
2. Detach the attachment via attach(null).
3. Return direct buffers to their pool if pooling is used.
4. Remove the connection from service registries/maps.
5. Close the channel.
6. Log close errors if any.

Exact order can vary by abstraction, but never return a buffer to a pool while another worker may still access it.

### 5.2. Connection Cleanup Example

~~~java
static void closeClient(
        SelectionKey key,
        Set<SocketChannel> activeClients) {

    key.cancel();

    Object attachment = key.attach(null);
    SocketChannel channel = (SocketChannel) key.channel();
    activeClients.remove(channel);

    try {
        channel.close();
    } catch (IOException closeFailure) {
        logCloseFailure(channel, closeFailure);
    } finally {
        if (attachment instanceof ConnectionState) {
            ((ConnectionState) attachment).releaseBuffers();
        }
    }
}
~~~

ConnectionState.releaseBuffers() must be idempotent or guarded so buffers are released only once. For heap buffers managed solely by GC, clearing the attachment lets objects become eligible once unreferenced. For direct or pooled buffers, follow the pool owner's release contract.

### 5.3. Avoid Retaining Large Services via Attachments

Do not attach the entire application context or large object graphs to every key when only a small connection state is needed. Use compact attachments referencing only necessary dependencies and clear them on connection close.

## 6. Accepting and Managing SocketChannels

Non-blocking ServerSocketChannel returns null when no pending connection exists. On OP_ACCEPT readiness, event loops typically accept in a loop until no pending connections remain.

~~~java
static void acceptConnections(
        SelectionKey serverKey,
        Selector selector,
        Set<SocketChannel> activeClients) throws IOException {

    ServerSocketChannel server =
            (ServerSocketChannel) serverKey.channel();

    SocketChannel client;
    while ((client = server.accept()) != null) {
        boolean registered = false;
        try {
            client.configureBlocking(false);
            ConnectionState state = new ConnectionState();
            client.register(selector, SelectionKey.OP_READ, state);
            activeClients.add(client);
            registered = true;
        } finally {
            if (!registered) {
                client.close();
            }
        }
    }
}
~~~

If configureBlocking() or register() fails, the newly accepted channel must be closed. Otherwise, the connection stays absent from application registries while its socket/file descriptor remains open.

### 6.1. Connection Limits

Selectors eliminate needing one thread per connection, yet do not make sockets infinite. Each connection still consumes:

- A file descriptor and kernel socket buffers.
- SelectionKey and attachment on the heap.
- Direct buffers or application buffers.
- Session/protocol state.
- Output queues and pending bytes.

Enforce max active connections, cap total pending output bytes, and reject/close new connections when exceeding budget. Monitor both process FD limits and connection limits at the load balancer.

## 7. Reading Data and Handling EOF

SocketChannel.read(ByteBuffer) reads data into a buffer and returns the byte count read:

- Positive: data arrived.
- 0: no bytes available now or buffer has no remaining space.
- -1: peer closed send direction or stream reached EOF.

Example:

~~~java
static void readFromChannel(
        SelectionKey key,
        Set<SocketChannel> activeClients) throws IOException {
    SocketChannel channel = (SocketChannel) key.channel();
    ConnectionState state = (ConnectionState) key.attachment();

    int bytesRead = channel.read(state.readBuffer);
    if (bytesRead == -1) {
        closeClient(key, activeClients);
        return;
    }
    if (bytesRead == 0) {
        return;
    }

    state.readBuffer.flip();
    state.decodeAvailableBytes();
    state.readBuffer.compact();
}
~~~

This example shows the flip/decode/compact flow. ConnectionState must handle full buffers, incomplete messages, and frame size limits. Never assume one read equals one message; TCP is a byte stream and splits or coalesces data arbitrarily.

If the peer sends EOF while the application still needs to send a final response, half-close semantics and a dedicated state machine may be required. Once the protocol finishes completely, close the channel and clean up key/attachment.

## 8. Writing Data and Partial Writes

SocketChannel.write(ByteBuffer) can write fewer bytes than remaining in the buffer. Unwritten bytes must be retained for the next OP_WRITE event.

~~~java
static void writeToChannel(SelectionKey key) throws IOException {
    SocketChannel channel = (SocketChannel) key.channel();
    ConnectionState state = (ConnectionState) key.attachment();

    while (!state.pendingWrites().isEmpty()) {
        ByteBuffer buffer = state.pendingWrites().peek();
        channel.write(buffer);

        if (buffer.hasRemaining()) {
            break;
        }
        state.pendingWrites().remove();
    }

    if (state.pendingWrites().isEmpty()) {
        key.interestOps(key.interestOps() & ~SelectionKey.OP_WRITE);
    }
}
~~~

When a producer enqueues output, enable OP_WRITE and wake up the selector if the producer is not the event-loop thread. When the queue empties, disable OP_WRITE so the selector does not continuously report writable.

### 8.1. Bounding the Output Queue

A slow-reading peer can cause pending output to grow steadily. Without limits:

- Heap or direct memory holding ByteBuffers grows.
- Connections retain many unsent messages.
- GC and memory pressure climb.
- One slow client can exhaust budget needed by other clients.

Set max pending bytes per connection and globally. When thresholds are exceeded, apply backpressure, reject new messages, or close the connection per policy.

## 9. Non-Blocking Connect

SocketChannel.connect() in non-blocking mode may complete immediately or return false while connection establishment proceeds. Register OP_CONNECT and handle when the selector reports connectable:

~~~java
SocketChannel channel = SocketChannel.open();
channel.configureBlocking(false);

boolean connected = channel.connect(remoteAddress);
int ops = connected
        ? SelectionKey.OP_READ
        : SelectionKey.OP_CONNECT;

SelectionKey key = channel.register(selector, ops, connectionState);

if (connected) {
    onConnected(key);
}
~~~

When OP_CONNECT is ready, call finishConnect() to confirm:

~~~java
if (key.isConnectable()) {
    SocketChannel channel = (SocketChannel) key.channel();
    if (channel.finishConnect()) {
        key.interestOps(SelectionKey.OP_READ);
        onConnected(key);
    }
}
~~~

If connect fails, clean up the key, attachment, and channel. Never leave a connecting channel orphaned when timing out or canceling a request.

## 10. Coordinating Other Threads with selector.wakeup()

A Selector is typically owned by a single event-loop thread. Other threads may need to:

- Request closing a connection.
- Enqueue output onto a connection.
- Update interestOps.
- Register a new channel.
- Request shutdown.

Do not let multiple threads mutate connection state and the selected-key set arbitrarily. A clean pattern is submitting commands to a concurrent task queue and calling selector.wakeup().

~~~java
private final Queue<Runnable> pendingTasks =
        new ConcurrentLinkedQueue<>();

void executeOnEventLoop(Runnable task) {
    pendingTasks.add(task);
    selector.wakeup();
}

void drainPendingTasks() {
    Runnable task;
    while ((task = pendingTasks.poll()) != null) {
        task.run();
    }
}
~~~

The event loop calls drainPendingTasks() after select() returns and before/after processing selected keys per design. wakeup() causes a blocked select to return; multiple wakeups may coalesce into one wakeup.

If another thread updates interestOps directly, synchronize state and handle CancelledKeyException. A task queue centralizes mutations onto the single owning thread and clarifies cleanup ordering.

## 11. Timely Key Cancellation and Deregistration

### 11.1. Cancellation Requests Deregistration

Calling key.cancel():

- Marks the key invalid immediately per API semantics.
- Adds the key to the selector's cancelled-key set.
- Removes registration from the selector during the next selection operation.
- Does not close the channel.

Because deregistration is processed on the next selection operation, the key can remain in internal key sets until the next select. Avoid holding references to keys and attachments longer than necessary.

### 11.2. selectNow() and Cancellation Cleanup

If the event loop needs to process the cancelled-key set without waiting for new I/O, selectNow() performs a non-blocking selection operation. It lets the selector flush canceled keys. It does not replace channel.close() and does not delete sockets.

### 11.3. Never Mutate the Selected-Key Set from Another Thread

selectedKeys() returns a mutable set, yet the application should iterate and remove entries only on the event-loop thread. If another thread wants to cancel a connection, enqueue a command onto the task queue and wake up the selector. This avoids races between the iterator and cleanup.

## 12. Shutting Down the Event Loop and Closing Resources

Shutdown must stop accepting new connections, finish or cancel remaining work, close client channels, and finally close the selector.

A typical sequence:

1. Mark the service as no longer accepting new connections.
2. Wake up the selector so the event loop sees shutdown.
3. Close ServerSocketChannel to stop accepting.
4. Per policy, flush remaining output within a deadline or close clients immediately.
5. Cancel keys and close each SocketChannel.
6. Clear attachments, return buffers, and clear the connection registry.
7. Close the selector.
8. Wait for the event-loop thread to terminate within a timeout.

### 12.1. Selector Must Have a Closing Owner

During graceful shutdown, the event-loop thread is usually the owner calling selector.close() after channel cleanup. If another thread closes the selector abruptly, a blocked select wakes up and keys become invalid, yet channels still must be closed separately.

### 12.2. Example Closing All Clients

~~~java
static void closeAllClients(
        Set<SocketChannel> clients,
        Selector selector) {

    for (SocketChannel client : clients) {
        SelectionKey key = client.keyFor(selector);
        ConnectionState state = null;
        if (key != null) {
            key.cancel();
            Object attachment = key.attach(null);
            if (attachment instanceof ConnectionState) {
                state = (ConnectionState) attachment;
            }
        }

        try {
            client.close();
        } catch (IOException closeFailure) {
            logCloseFailure(client, closeFailure);
        } finally {
            if (state != null) {
                state.releaseBuffers();
            }
        }
    }
    clients.clear();
}
~~~

If a channel is registered with multiple selectors, keyFor(selector) returns only the key for the supplied selector. Closing the channel cancels registrations on all selectors. Each other selector still needs its own lifecycle managed by its event loop.

### 12.3. Shutdown with Deadlines

Never wait forever for slow clients or output queues that never drain. Set a maximum drain window; past the deadline, close remaining channels and release buffers. If tasks run outside the event loop, await their termination within a timeout and never return pooled buffers while workers still use them.

## 13. File Descriptors and Connection Limits

NIO multiplexing reduces thread count but does not eliminate per-socket file descriptors. Besides sockets, a process opens files, logs, pipes, selector backends, and other resources.

### 13.1. Signs of Approaching Limits

- Opening new connections fails with OS errors such as Too many open files.
- Active channel count grows without matching completed/closed connections.
- Canceled keys accumulate or cleanup is delayed.
- The selector event loop lags processing selected keys.
- Attachments and pending output bytes grow over time.
- Close failures or orphan connections increase.

### 13.2. Metrics to Monitor

| Metric | Meaning |
|---|---|
| Active channels | Number of open channels |
| Registered keys | Registrations still managed by selector |
| Cancelled keys pending cleanup | Keys canceled but not yet processed |
| Open file descriptors | Process FD utilization |
| Accept/connect failures | Connection creation errors |
| Read/write bytes | Data throughput |
| Pending outbound bytes | Data awaiting write |
| OP_WRITE enabled duration | Time connections wait to write |
| Event-loop lag | Delay processing events/tasks |
| Selector wakeup count | Event loop wakeup frequency |
| Close/cleanup failures | Resource release failures |

On Linux, inspect file descriptors via /proc/PID/fd or tools like lsof. These paths and tools are OS-dependent; use telemetry sources appropriate for the deployment environment.

After SocketChannel closes, the process file descriptor is released, though kernel TCP state such as TIME_WAIT may persist briefly. Do not confuse sockets in those TCP states with open channels/FDs still held in the JVM; compare process FDs against OS socket states.

### 13.3. Do Not Count SelectionKeys Alone

Key count does not necessarily equal active connection count:

- One channel can have keys on multiple selectors.
- A canceled key may not be deregistered until the next selection operation.
- One selector can monitor server channels, datagram channels, and socket channels.
- Attachments and buffers have separate lifecycles.

Cross-check registered keys, active channels, OS file descriptors, and connection registries to spot discrepancies.

## 14. Backpressure and Protecting the Event Loop

The event loop must run fast, avoiding blocking or CPU-heavy work directly inside handlers. If one key takes seconds to process a request, all other connections on that selector must wait.

Principles:

- Perform only brief decode/dispatch inside the event loop.
- Offload CPU-heavy or blocking work to a bounded executor.
- Bound the task queue between event loop and workers.
- Bound pending bytes per connection and service-wide.
- Do not submit unbounded tasks when the worker pool is saturated.
- Once a worker finishes, post responses back to the event loop via task queue and wakeup.
- Cancel or close connections if the peer fails to read/send within deadlines.

When handing work off to an executor, attachments and buffers may be touched by both event loop and worker. Define explicit ownership/hand-off: never compact or reuse a buffer while a worker is still reading it.

## 15. Common Mistakes

- **Calling only key.cancel() and assuming the socket closed:** channel/FD may stay open.
- **Calling only selector.close():** registered channels still must be closed separately.
- **Closing channel while keeping attachment:** buffers/session state can still be retained through another key reference.
- **Forgetting iterator.remove():** selected keys get reprocessed repeatedly.
- **Leaving OP_WRITE always enabled:** event loop can busy-spin.
- **Assuming one read is one message:** TCP does not preserve message boundaries.
- **Assuming write sends entire buffer:** partial writes require retaining the remainder.
- **Failing to close accepted channel when registration fails:** leaks sockets/FDs.
- **Letting an exception escape a handler:** can crash the event loop.
- **Mutating selected-key set from another thread:** races with event-loop iterator.
- **Canceling a key without waking up selector:** cleanup waits until next selection operation.
- **Using one unbounded selector for everything:** keys/attachments and event loop become bottlenecks.
- **Letting workers retain buffers that the event loop reuses:** causes races or data corruption.
- **Unbounded output queues:** slow peers grow heap/direct memory.
- **Closing selector before cleaning up channels:** loses event dispatch while sockets remain open.

## 16. Connection Lifecycle Handling Workflow

**1. Open resources.** Create Selector and channels; assign owners for selector, listener, and each client channel.

**2. Set non-blocking.** Call configureBlocking(false) before register().

**3. Register right operations.** Use OP_ACCEPT for listeners, OP_CONNECT while connecting, OP_READ for incoming data, and OP_WRITE only when output is pending.

**4. Attach minimal state.** Attachments hold required buffers/protocol state and expose clear cleanup methods.

**5. Process selected keys.** Remove keys from selected-key set with iterator.remove(), check validity, and handle partial I/O.

**6. Handle errors/EOF.** Enqueue cleanup onto the event loop; cancel key, clear attachment, return buffers, remove from registry, and close channel.

**7. Handle cancellation.** Remember cancel only requests deregistration; the next selection operation processes the cancelled-key set.

**8. Coordinate threads.** Use a task queue and selector.wakeup() for state mutations from other threads.

**9. Shutdown.** Stop accepting, drain or cancel connections by deadline, close all channels, then close the selector.

**10. Reconcile metrics.** Compare active channels, registered keys, OS FDs, attachments, and pending bytes to detect leaks.

## 17. Operations Checklist

- [ ] Selector is opened and closed by a clear owner.
- [ ] All SelectableChannels are configured non-blocking before registration.
- [ ] Interest operations match channel type.
- [ ] OP_WRITE is enabled only when data is pending.
- [ ] selected-key set is iterated with iterator.remove() per key.
- [ ] Handlers check EOF, zero-byte reads, and partial writes.
- [ ] Accepted/connecting channels close if registration fails.
- [ ] key.cancel() is not confused with channel.close().
- [ ] selector.close() is not confused with closing registered channels.
- [ ] Attachments and pooled/direct buffers are released when connections end.
- [ ] Cross-thread mutations go through task queue/wakeup or explicit synchronization.
- [ ] Connections, pending output, and worker queues are all bounded.
- [ ] Shutdown enforces a deadline and closes all remaining channels.
- [ ] Active channels, registered keys, OS FDs, and cleanup failures are monitored.
- [ ] Tested peer disconnects, timeouts, cancellations, partial writes, and shutdowns.

Selector manages readiness, SelectionKey manages registration, and channels hold actual I/O resources. cancel() only cancels registration; channel.close() frees the socket/file descriptor; selector.close() frees multiplexing resources without closing registered channels. Assigning distinct owners per resource, clearing attachments/buffers, and enforcing shutdown deadlines prevent FD leaks, heap retention, and event-loop starvation.
