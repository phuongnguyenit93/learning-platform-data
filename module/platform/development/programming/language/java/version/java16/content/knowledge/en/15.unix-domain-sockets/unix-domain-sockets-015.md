# Managing Channels and Selectors with try-with-resources

Unix-domain sockets in Java use NIO channels. These objects hold operating system resources such as socket endpoints, file descriptors, and selector resources, so you must clearly establish who owns and closes them. **try-with-resources** is the right tool to ensure channels and selectors are closed when processing finishes or when an exception occurs.

When using a Selector, distinguish three responsibilities: Selector manages readiness waiting and SelectionKeys; ServerSocketChannel/SocketChannel manage connections; the application manages the lifecycle of opened channels. Closing a Selector does not automatically close registered channels. Closing a channel cancels its corresponding registrations, whereas SelectionKey.cancel() only requests deregistration and does not close the channel.

This lesson focuses on the Unix-domain socket APIs from Java 16 that remain usable on modern JDKs: opening channels with StandardProtocolFamily.UNIX, configuring non-blocking mode, registering with Selector, processing selected keys, and closing resources in the right order.

## 1. Objects Requiring Lifecycle Management

A Unix-domain socket server typically uses:

| Object | Role | Needs closing? |
|---|---|---|
| ServerSocketChannel | Binds pathname and accepts connections | Yes, to close the listening socket |
| SocketChannel | Communicates with one client | Yes, each client channel must be closed |
| Selector | Waits for channels ready to read, write, or accept | Yes, to release selector resources |
| SelectionKey | Represents channel registration with a Selector | Not AutoCloseable; cancel when deregistering |
| UnixDomainSocketAddress | Value describing the pathname | Holds no closeable resources |
| Socket file on filesystem | Endpoint name created by OS on bind | Usually must be deleted after the server closes, per ownership policy |

Channels and Selector implement Closeable/AutoCloseable and can therefore be managed with try-with-resources. SelectionKey is not an independent resource; a key's lifecycle is tied to the channel and selector it was registered with.

## 2. Resource Closing Rules of try-with-resources

Resources are initialized from left to right and closed in reverse order. For example:

~~~java
try (Selector selector = Selector.open();
     ServerSocketChannel server =
             ServerSocketChannel.open(StandardProtocolFamily.UNIX)) {

    // Configure, bind, register, and handle events.
}
~~~

Upon leaving the try block:

1. ServerSocketChannel is closed first.
2. Selector is closed second.

This order fits when the channel is registered with the selector: the channel stops operating first, and then the selector releases remaining wait resources and registrations.

If the second or a later resource fails to initialize, previously opened resources are still closed. If the try body throws an exception and close also throws an exception, the close exception is attached as a suppressed exception per try-with-resources rules.

## 3. Simple Blocking Server with try-with-resources

If a server only needs to handle one client at a time, blocking channels can be used without a Selector:

~~~java
import java.io.IOException;
import java.net.StandardProtocolFamily;
import java.net.UnixDomainSocketAddress;
import java.nio.ByteBuffer;
import java.nio.channels.ServerSocketChannel;
import java.nio.channels.SocketChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;

public class BlockingUnixServer {
    public static void main(String[] args) throws IOException {
        Path socketPath = Path.of("/tmp/demo-service.sock");
        UnixDomainSocketAddress address =
                UnixDomainSocketAddress.of(socketPath);

        boolean bound = false;
        try (ServerSocketChannel server =
                     ServerSocketChannel.open(StandardProtocolFamily.UNIX)) {
            server.bind(address);
            bound = true;

            try (SocketChannel client = server.accept()) {
                ByteBuffer request = ByteBuffer.allocate(1024);
                int count = client.read(request);

                if (count > 0) {
                    request.flip();
                    while (request.hasRemaining()) {
                        client.write(request);
                    }
                }
            }
        } finally {
            // Only delete the path if this instance bound successfully.
            if (bound) {
                java.nio.file.Files.deleteIfExists(socketPath);
            }
        }
    }
}
~~~

In this example:

- ServerSocketChannel is opened with the UNIX protocol family.
- server.bind(address) creates the endpoint at the socket path.
- server.accept() waits for one client to connect.
- The client SocketChannel closes at the end of the inner try block.
- ServerSocketChannel closes at the end of the outer try block.
- The socket path is deleted in finally after the server closes.

This is a minimal blocking example. It reads only once and echoes back the data received in that single read; real applications must handle partial reads/writes, multiple requests, framing, and protocol timeouts.

Never blindly delete a pre-existing socket path before binding. That path might belong to another server instance. If binding fails, check ownership and process status before cleaning up old sockets.

## 4. Blocking Clients Must Also Close SocketChannel

A client connects to the server using UnixDomainSocketAddress:

~~~java
import java.io.IOException;
import java.net.StandardProtocolFamily;
import java.net.UnixDomainSocketAddress;
import java.nio.ByteBuffer;
import java.nio.channels.SocketChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;

public class BlockingUnixClient {
    public static void main(String[] args) throws IOException {
        var address = UnixDomainSocketAddress.of(
                Path.of("/tmp/demo-service.sock"));

        try (SocketChannel client =
                     SocketChannel.open(StandardProtocolFamily.UNIX)) {
            client.connect(address);

            ByteBuffer request = StandardCharsets.UTF_8
                    .encode("PING");
            while (request.hasRemaining()) {
                client.write(request);
            }

            ByteBuffer response = ByteBuffer.allocate(4);
            while (response.hasRemaining()) {
                int count = client.read(response);
                if (count < 0) {
                    throw new IOException("Server closed before full response");
                }
            }

            response.flip();
            System.out.println(StandardCharsets.UTF_8.decode(response));
        }
    }
}
~~~

SocketChannel is closed even if connect, write, or read throws an IOException. Do not keep channels open longer than communication requires unless a dedicated component explicitly manages their lifecycle.

## 5. When Is a Selector Needed?

Selector allows a single thread to monitor the readiness of multiple non-blocking channels. Instead of dedicating a thread blocked in read() for every client, a server can wait across many channels and handle whichever ones are ready.

Basic steps:

1. Open a Selector.
2. Open ServerSocketChannel with StandardProtocolFamily.UNIX.
3. Switch the server channel to non-blocking.
4. Bind the socket path.
5. Register the server with OP_ACCEPT.
6. Call select() to wait for events.
7. Iterate selectedKeys(), handle each key, and remove it from the selected set.
8. For new clients, configure non-blocking and register OP_READ.
9. Close each client upon completion or error.
10. Close all resources when the server stops.

A channel must be in non-blocking mode before registering with a Selector. A SocketChannel returned by ServerSocketChannel.accept() starts in blocking mode, so call configureBlocking(false) before register().

## 6. Registering ServerSocketChannel with a Selector

Initialization example:

~~~java
Selector selector = Selector.open();
ServerSocketChannel server =
        ServerSocketChannel.open(StandardProtocolFamily.UNIX);

server.configureBlocking(false);
server.bind(address);
server.register(selector, SelectionKey.OP_ACCEPT);
~~~

OP_ACCEPT indicates the server channel can accept a connection without blocking. A server channel registered with a Selector must be in non-blocking mode.

Lifecycle management can be combined into try-with-resources:

~~~java
try (Selector selector = Selector.open();
     ServerSocketChannel server =
             ServerSocketChannel.open(StandardProtocolFamily.UNIX)) {

    server.configureBlocking(false);
    server.bind(address);
    server.register(selector, SelectionKey.OP_ACCEPT);

    // Selector loop.
}
~~~

When the try block finishes, both the server channel and the selector close even if the loop throws an exception.

## 7. Selector Loop and selectedKeys

A Selector keeps the set of ready SelectionKeys in selectedKeys(). This set does not automatically remove keys after the application processes them; the application must call iterator.remove() to avoid re-processing stale keys on the next iteration.

Loop pattern:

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
            // Accept one or more clients.
        } else if (key.isReadable()) {
            // Read client data.
        } else if (key.isWritable()) {
            // Write pending data.
        }
    }
}
~~~

After select(), check key.isValid() before accessing ready operations. The key might have been canceled or the channel closed. If a selected key is not removed, it remains in the selected set and can cause repeated processing.

select() can return because keys are ready, because selector.wakeup() was called, or because the thread was interrupted. Never assume every select() return contains selected keys; the loop must still handle an empty selected set cleanly.

## 8. Managing Accepted SocketChannels

Selector does not own the lifecycle of registered channels. Closing a Selector invalidates registered keys and deregisters channels, yet SocketChannels do not close automatically simply because the Selector closed.

Therefore, the server must manage accepted client channels. If a client persists across multiple select rounds, you cannot wrap each channel in a local try-with-resources and close it immediately after registration. You need a registry or connection object that owns the channel until the client finishes.

Simple registry example:

~~~java
import java.io.IOException;
import java.nio.channels.SocketChannel;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

final class ClientChannels implements AutoCloseable {
    private final Set<SocketChannel> openChannels = new HashSet<>();

    void add(SocketChannel channel) {
        openChannels.add(channel);
    }

    void close(SocketChannel channel) throws IOException {
        openChannels.remove(channel);
        channel.close();
    }

    @Override
    public void close() throws IOException {
        IOException failure = null;

        for (SocketChannel channel : List.copyOf(openChannels)) {
            try {
                close(channel);
            } catch (IOException e) {
                if (failure == null) {
                    failure = e;
                } else {
                    failure.addSuppressed(e);
                }
            }
        }

        if (failure != null) {
            throw failure;
        }
    }
}
~~~

This registry is used by a single selector thread, so HashSet does not need concurrent access support. If multiple threads can add or remove channels, you must design synchronization or route lifecycle ownership back to a single event loop.

ClientChannels implements AutoCloseable, so it can be placed in try-with-resources. When the server stops, all remaining open client channels close before the server channel and Selector if declared in the proper order.

## 9. Selector Echo Server Example with Explicit Lifecycle

The example below illustrates a non-blocking echo server. Each client has a ByteBuffer as its SelectionKey attachment. The server reads data into the buffer, switches to OP_WRITE to echo it back, and returns to OP_READ once fully written.

~~~java
import java.io.IOException;
import java.net.StandardProtocolFamily;
import java.net.UnixDomainSocketAddress;
import java.nio.ByteBuffer;
import java.nio.channels.SelectionKey;
import java.nio.channels.Selector;
import java.nio.channels.ServerSocketChannel;
import java.nio.channels.SocketChannel;
import java.nio.file.Path;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicReference;
import java.util.Iterator;

public class SelectorUnixEchoServer {
    public static void serve(
            Path socketPath,
            AtomicBoolean running,
            AtomicReference<Selector> selectorReference)
            throws IOException {
        UnixDomainSocketAddress address =
                UnixDomainSocketAddress.of(socketPath);

        boolean bound = false;
        try (Selector selector = Selector.open();
             ServerSocketChannel server =
                     ServerSocketChannel.open(StandardProtocolFamily.UNIX);
             ClientChannels clients = new ClientChannels()) {

            selectorReference.set(selector);
            try {
                server.configureBlocking(false);
                server.bind(address);
                bound = true;
                server.register(selector, SelectionKey.OP_ACCEPT);

                while (running.get()) {
                    selector.select();
                    if (!running.get()) {
                        break;
                    }

                    Iterator<SelectionKey> iterator =
                            selector.selectedKeys().iterator();

                    while (iterator.hasNext()) {
                        SelectionKey key = iterator.next();
                        iterator.remove();

                        if (!key.isValid()) {
                            continue;
                        }

                        if (key.isAcceptable()) {
                            SocketChannel client;
                            while ((client = server.accept()) != null) {
                                clients.add(client);
                                client.configureBlocking(false);
                                client.register(
                                        selector,
                                        SelectionKey.OP_READ,
                                        ByteBuffer.allocate(8192));
                            }
                            continue;
                        }

                        SocketChannel client = (SocketChannel) key.channel();
                        ByteBuffer data = (ByteBuffer) key.attachment();

                        if (key.isReadable()) {
                            int count = client.read(data);
                            if (count < 0) {
                                key.cancel();
                                clients.close(client);
                                continue;
                            }
                            if (count > 0) {
                                data.flip();
                                key.interestOps(SelectionKey.OP_WRITE);
                            }
                        } else if (key.isWritable()) {
                            client.write(data);
                            if (!data.hasRemaining()) {
                                data.clear();
                                key.interestOps(SelectionKey.OP_READ);
                            }
                        }
                    }
                }
            } finally {
                selectorReference.compareAndSet(selector, null);
            }
        } finally {
            // Server resources are closed before deleting the path.
            if (bound) {
                java.nio.file.Files.deleteIfExists(socketPath);
            }
        }
    }
}
~~~

This is an example loop intended for learning lifecycle and readiness. In production applications, add logging, client limits, protocol framing, per-client error isolation, and socket path policies. AtomicBoolean allows a control thread to request stopping; AtomicReference provides the waiting Selector so that thread can call wakeup().

Example stop request from a control thread:

~~~java
running.set(false);
Selector current = selectorReference.get();
if (current != null) {
    current.wakeup();
}
~~~

Once select() wakes up, the event loop checks running and exits. The thread owning try-with-resources closes the client registry, server channel, and selector.

When accepting a client:

- The channel is added to the registry before configuring and registering.
- If configureBlocking or register throws an exception, try-with-resources still closes the client via the registry.
- The client channel remains open across multiple select iterations.
- When the client closes normally, read() returns -1; the server cancels the key and closes the channel.
- When the server stops, the registry closes all remaining clients.

The example fails fast if an IOException occurs in the selector loop: the error propagates out, resources close, and the server stops. A real server can isolate per-client errors so other clients keep running, while preserving the same close and cleanup rules.

## 10. Resource Declaration Order with Multiple Clients

In a selector server, there are at least three resource groups to close:

1. Accepted client SocketChannels.
2. Listening ServerSocketChannel.
3. Selector monitoring the channels.

A client registry can be included in try-with-resources:

~~~java
try (Selector selector = Selector.open();
     ServerSocketChannel server =
             ServerSocketChannel.open(StandardProtocolFamily.UNIX);
     ClientChannels clients = new ClientChannels()) {

    // Event loop uses all three resources.
}
~~~

The closing order is:

1. ClientChannels.close() closes open clients.
2. ServerSocketChannel.close() stops the listener.
3. Selector.close() cancels remaining registrations and releases selector resources.

This order is intuitive because higher-level resources are created later and closed first. Selector does not replace ClientChannels; the registry is still needed to close actual channels.

If you declare an additional resource managing the socket path before Selector, it closes last. You can use that approach to delete the pathname after the server channel has closed, as shown next.

## 11. Canceling a SelectionKey Does Not Close the Channel

SelectionKey.cancel() asks the selector to deregister the key. Deregistration typically finishes during the next selection operation. It does not call close() on the channel.

Example:

~~~java
key.cancel();
~~~

After cancel:

- The key is no longer valid for readiness operations.
- The key may still temporarily appear in selectedKeys or the key set until the selector processes cancellation.
- The channel may still be open.
- The application must still close the channel if no longer needed.

When a client finishes, both actions can be made explicit:

~~~java
key.cancel();
clients.close(client);
~~~

Closing SocketChannel also cancels all keys registered by that channel. Calling cancel before close expresses intent to stop monitoring; close is the action that actually releases the socket channel.

Do not retain a canceled key and continue calling interestOps or checking readiness as if the key were still active. Always check isValid() wherever a key might have been canceled.

## 12. Selector.close() Does Not Close Registered Channels

This ownership point is easy to misunderstand. Selector manages registrations and event-waiting resources; channels are independent objects.

When Selector closes:

- Registered SelectionKeys become invalid.
- Channels are deregistered from the selector.
- Resources tied to the selector are released.
- ServerSocketChannel/SocketChannel instances must still be closed separately by their owners.

Therefore, the code below is insufficient to close the entire server and clients:

~~~java
try (Selector selector = Selector.open()) {
    // Register multiple channels.
}
// Channels are not automatically closed merely because the selector closed.
~~~

Put channels in try-with-resources or an application-owned AutoCloseable registry.

## 13. Closing a Channel Cancels Associated Registrations

When a channel closes, keys registering that channel with selectors are canceled. The selector processes deregistration in the next selection operation. If a channel is registered with multiple selectors, closing the channel affects all associated registrations.

Example:

~~~java
client.close();
~~~

After a channel closes, never continue using its key for reading/writing or re-registering the closed channel. If a new connection is needed, open a new SocketChannel and register a new key.

In the event loop, upon reading EOF:

~~~java
int count = client.read(buffer);
if (count < 0) {
    key.cancel();
    clients.close(client);
}
~~~

Removing the key from selectedKeys via iterator.remove() must still be done for the key being processed. Canceling a key and removing it from the selected set are two separate actions.

## 14. Shutting Down the Selector Loop with wakeup()

Selector.select() can block a thread until events arrive. If a control thread wants to ask the server to stop, it must wake up the selector thread.

Selector.wakeup() is the right mechanism:

~~~java
running.set(false);

Selector current = selectorReference.get();
if (current != null) {
    current.wakeup();
}
~~~

The selector thread waiting in select() wakes up, checks the running flag, and exits the loop. Then the thread owning try-with-resources closes the client registry, server channel, and selector in order.

Let the thread owning the event loop perform resource closing. The control thread only updates state and calls wakeup(), avoiding closing partial resources from multiple threads without ownership rules.

If the selector is closed from another thread, a waiting select() wakes up and returns; subsequent operations on the closed selector throw ClosedSelectorException. That is a forced close, whereas coordinated shutdown via a running flag and wakeup() is usually easier to manage.

## 15. Managing the Socket Path Alongside the ServerSocketChannel Lifecycle

Closing ServerSocketChannel releases the channel and listener, yet the socket pathname on the filesystem may still exist. If the application binds a fixed path, it needs a policy to clean up the path after the server has closed.

Never delete an old path before verifying ownership. If another server is using the path, deleting it can remove the endpoint name used by that process or cause unpredictable behavior.

Path cleanup can be wrapped into a resource:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

final class BoundSocketPath implements AutoCloseable {
    private final Path path;
    private boolean bound;

    BoundSocketPath(Path path) {
        this.path = path;
    }

    Path path() {
        return path;
    }

    void markBound() {
        bound = true;
    }

    @Override
    public void close() throws IOException {
        if (bound) {
            Files.deleteIfExists(path);
        }
    }
}
~~~

Declare resources in order:

~~~java
try (BoundSocketPath socketPath = new BoundSocketPath(path);
     Selector selector = Selector.open();
     ServerSocketChannel server =
             ServerSocketChannel.open(StandardProtocolFamily.UNIX);
     ClientChannels clients = new ClientChannels()) {

    server.configureBlocking(false);
    server.bind(UnixDomainSocketAddress.of(socketPath.path()));
    socketPath.markBound();

    server.register(selector, SelectionKey.OP_ACCEPT);
    // Event loop.
}
~~~

Upon leaving the try block, ClientChannels closes first, then server closes, Selector closes, and finally BoundSocketPath deletes the pathname. If bind fails before markBound(), the path resource does not delete a file the application has not proven it created.

In real applications, account for process crashes because finally/try-with-resources does not run if the process is forcefully killed or power is lost. Startup recovery must identify stale sockets safely rather than deleting paths solely because a file exists.

## 16. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Forgetting to close ServerSocketChannel | Listener and file descriptor stay open | Put server channel in try-with-resources |
| Forgetting to close Selector | Selector resources are not released promptly | Put Selector in try-with-resources |
| Thinking closing Selector closes all channels | Client/server channels remain open | Manage channels via separate resources or a registry |
| Calling only SelectionKey.cancel() | Registration is canceled yet channel remains open | Close the channel when no longer needed |
| Closing client right after registering | Channel disappears before event loop handles it | Keep ownership in a registry/connection object |
| Registering channel in blocking mode | Invalid registration | Call configureBlocking(false) before register |
| Not removing selected key | Stale key processed repeatedly | Call iterator.remove() when taking key |
| Not checking key.isValid() | Operating on a canceled/closed key | Check validity before processing |
| Using forEach to iterate selectedKeys and mutating set | May encounter concurrent modification error | Use Iterator and remove properly |
| Using a mutable channel from multiple threads | Race conditions and unclear lifecycle | Assign ownership to event loop or synchronize explicitly |
| Deleting socket path before bind without checks | May affect another server instance | Clean up only paths owned by the current instance |
| Closing channel from external thread while handling key | Event loop hits invalid key or ClosedChannelException | Use shutdown state and wakeup to coordinate |

## 17. Testing Channel and Selector Lifecycles

Tests should verify both channel states and selector behavior:

~~~java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.net.StandardProtocolFamily;
import java.nio.channels.SelectionKey;
import java.nio.channels.Selector;
import java.nio.channels.ServerSocketChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class UnixChannelLifecycleTest {
    @TempDir
    Path tempDir;

    @Test
    void closesChannelAndSelectorWithTryWithResources() throws Exception {
        Path socketPath = tempDir.resolve("service.sock");
        Selector selector = Selector.open();
        ServerSocketChannel server =
                ServerSocketChannel.open(StandardProtocolFamily.UNIX);

        try {
            try (selector; server) {
                server.configureBlocking(false);
                server.bind(java.net.UnixDomainSocketAddress.of(socketPath));
                server.register(selector, SelectionKey.OP_ACCEPT);

                assertTrue(server.isOpen());
                assertTrue(selector.isOpen());
            }
        } finally {
            Files.deleteIfExists(socketPath);
        }

        assertFalse(server.isOpen());
        assertFalse(selector.isOpen());
        assertFalse(Files.exists(socketPath));
    }
}
~~~

This test verifies both the server channel and selector close after the try block. The socket path is deleted after the server has closed.

You can also verify that closing the selector does not automatically close the channel:

~~~java
@Test
void closingSelectorDoesNotCloseRegisteredChannel() throws Exception {
    try (ServerSocketChannel server =
                 ServerSocketChannel.open(StandardProtocolFamily.UNIX)) {
        server.configureBlocking(false);

        try (Selector selector = Selector.open()) {
            server.register(selector, SelectionKey.OP_ACCEPT);
            assertTrue(server.isOpen());
        }

        assertTrue(server.isOpen());
    }
}
~~~

The second test clarifies ownership: after the selector closes, the server channel remains open until the server's try block ends.

In integration tests, also verify:

- Clients close upon receiving EOF.
- Client registry closes all remaining open clients on server shutdown.
- SelectionKey is invalid after cancel/close.
- Socket path is cleaned up after the server channel closes.
- Errors during accept/register still clean up the newly accepted client.
- Selector wakes up when shutdown is requested from another thread.

## 18. Review Checklist

- [ ] Are Selector and server channel inside try-with-resources?
- [ ] Are channels configured non-blocking before register?
- [ ] Does every accepted SocketChannel have a clear owner?
- [ ] Does the client registry close all remaining open channels when the server stops?
- [ ] Is closing Selector ever mistaken for closing channels?
- [ ] When canceling a key, is the channel closed if no longer needed?
- [ ] Are selected keys removed from selectedKeys()?
- [ ] Does the code check key.isValid() before processing?
- [ ] Do client EOF and exceptions lead to proper close?
- [ ] Does shutdown wake up the selector and let the owner thread close resources?
- [ ] Is the socket path deleted only after the server closes and ownership is verified?
- [ ] Do tests cover normal closing and exception cleanup?

## 19. Key Takeaways

- ServerSocketChannel, SocketChannel, and Selector must all be closed.
- try-with-resources closes resources in reverse order of declaration.
- Channels must be in non-blocking mode before registering with Selector.
- Accepted SocketChannels start in blocking mode; reconfigure before registering.
- Selector manages readiness and SelectionKeys, not channel lifecycles.
- Selector.close() invalidates keys and deregisters channels, yet does not close channels automatically.
- SelectionKey.cancel() cancels registration and does not replace channel.close().
- Closing a channel cancels associated registrations.
- selectedKeys() must be iterated via Iterator with processed keys removed.
- With multiple clients, use a registry or connection object to close open channels on shutdown.
- Use Selector.wakeup() to wake the event loop; let the loop-owning thread close resources.
- Socket pathnames may remain after the server channel closes; delete only paths bound and owned by the instance.

Safe channel and selector management starts with defining ownership. Putting Selector, the server channel, and the client registry in try-with-resources, closing each client when done, handling cancellation properly, and cleaning up the socket path after the server closes will ensure a Unix-domain socket server releases resources reliably during both normal operation and failures.

## References

- [Java SE 26 Selector API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/channels/Selector.html) — selector lifecycle, selection, and wakeup.
- [Java SE 26 SelectionKey API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/channels/SelectionKey.html) — cancellation, validity, interest operations, and attachments.
- [Java SE 26 ServerSocketChannel API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/channels/ServerSocketChannel.html) — bind, accept, and blocking mode.
- [Java SE 26 SocketChannel API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/channels/SocketChannel.html) — connect, read, write, and close.
- [Java SE 26 Channel API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/channels/Channel.html) — closing channels and open state.
- [JEP 380: Unix-Domain Socket Channels](https://openjdk.org/jeps/380) — Unix-domain socket channel support standardized in Java 16.
