# Testing Restarts, Concurrent Clients, and Abrupt Peer Termination

Unix-domain sockets serve as a communication channel between processes on the same machine. When operating a real service, critical failure cases rarely appear during a single simple request: the server may need to restart on the same pathname, multiple clients may connect simultaneously, or a peer may terminate without sending an application close message.

Tests for these scenarios must verify both protocol data and socket lifecycle. Verify that the server can rebind the pathname after cleanup, concurrent client requests do not interleave, and the surviving side detects when the peer closes the connection. This lesson uses the Unix-domain socket API standardized in Java 16 and testing practices that remain relevant on modern JDKs.

## 1. Behaviors to test

| Scenario | What to verify | Common bug |
|---|---|---|
| Server restart | New server can bind the same pathname after old instance closes and deletes the socket file | Closing only the channel while forgetting to delete the pathname |
| Client connected when server stops | Old client detects connection ended; new server serves new connections | Reusing an old channel or keeping connection state from the previous instance |
| Multiple concurrent clients | Each client receives the exact response matching its own request | Sharing a ByteBuffer, interleaving writes, or accidentally processing clients sequentially |
| Peer closes connection | Server receives EOF or appropriate I/O error and releases client channel | Infinite read loop, failing to remove SelectionKey, or failing to close channel |
| Peer process killed | Surviving process detects peer disappeared despite no prior application message | Waiting forever for a shutdown message that never arrives |
| Server crash | Old socket pathname is handled under a controlled recovery policy | Deleting a pathname owned by another running server |

Separate unit tests for parsers/protocols from integration tests that open real sockets. Integration tests verify operating system, channel, and selector behavior; unit tests verify how the application handles incomplete frames, invalid data, or connection states.

## 2. Preparing the test environment

Unix-domain socket channels were added in Java 16. Tests must run on JDK 16 or later and on an OS/JDK provider that supports the UNIX protocol family. If the environment lacks support, mark integration tests as skipped using a JUnit assumption rather than faking success.

Example checking channel open capability:

~~~java
import static org.junit.jupiter.api.Assumptions.assumeTrue;

import java.io.IOException;
import java.net.StandardProtocolFamily;
import java.net.UnixDomainSocketAddress;
import java.nio.ByteBuffer;
import java.nio.channels.ServerSocketChannel;
import java.nio.channels.SocketChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;

final class UnixSocketTestSupport {
    static void requireUnixDomainSocketSupport() {
        try (ServerSocketChannel ignored =
                     ServerSocketChannel.open(StandardProtocolFamily.UNIX)) {
            // Provider supports opening Unix-domain server channels.
        } catch (UnsupportedOperationException | IOException e) {
            assumeTrue(false,
                    "Unix-domain socket channels are not available: " + e);
        }
    }
}
~~~

Some operating systems limit Unix-domain socket pathname length. The limit is platform-dependent and typically around 100 bytes. When using JUnit `TempDir`, keep filenames and subdirectories short; if binding fails because the pathname is too long, shorten the test path rather than increasing limits in code.

Each test should use its own pathname inside a temporary directory. Do not share one fixed socket path across the entire test suite because parallel tests can collide on bind.

## 3. Simple test protocol: client sends then half-closes output

To test an echo server predictably, you can use a minimal protocol:

1. Client connects.
2. Client writes the entire payload.
3. Client calls `shutdownOutput()` to signal no further bytes will be sent.
4. Server reads until EOF, then echoes back the received payload.
5. Client reads the response until EOF.

`shutdownOutput()` closes the client's sending half while still allowing the client to read the response. This creates a clean request boundary for test examples; real applications typically use length prefixes, delimiters, or custom protocol framing.

The following `exchange` method belongs in the same `UnixSocketTestSupport` class:

~~~java
static String exchange(Path socketPath, String message)
        throws IOException {
    try (SocketChannel client =
                 SocketChannel.open(StandardProtocolFamily.UNIX)) {
        client.connect(UnixDomainSocketAddress.of(socketPath));

        ByteBuffer request = StandardCharsets.UTF_8.encode(message);
        while (request.hasRemaining()) {
            client.write(request);
        }
        client.shutdownOutput();

        ByteBuffer response = ByteBuffer.allocate(8193);
        while (true) {
            int count = client.read(response);
            if (count < 0) {
                break;
            }
            if (!response.hasRemaining()) {
                throw new IOException("Response exceeds test buffer");
            }
        }

        response.flip();
        return StandardCharsets.UTF_8.decode(response).toString();
    }
}
~~~

The client channel is closed by `try-with-resources` even if connect, write, or read fails. The write loop handles partial writes; the read loop does not assume a single read receives the entire response.

In the example, the response is capped at 8192 bytes so the test does not allocate unbounded memory. Production protocols need frame size limits, policies to reject oversized payloads, and handling for UTF-8 sequences split across reads.

## 4. Server fixture handling multiple clients

To test multiple concurrent clients, the server fixture needs an accept loop and the ability to handle each client independently. The following example uses one executor for the accept loop and one executor for handlers. This is a test fixture, not a production thread pool configuration.

~~~java
import java.io.IOException;
import java.net.StandardProtocolFamily;
import java.net.UnixDomainSocketAddress;
import java.nio.ByteBuffer;
import java.nio.channels.ServerSocketChannel;
import java.nio.channels.SocketChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicReference;

final class EchoServer implements AutoCloseable {
    private static final int MAX_REQUEST_BYTES = 8192;

    private final Path socketPath;
    private final ServerSocketChannel listener;
    private final ExecutorService acceptor =
            Executors.newSingleThreadExecutor();
    private final ExecutorService handlers =
            Executors.newCachedThreadPool();
    private final Set<SocketChannel> clients =
            ConcurrentHashMap.newKeySet();
    private final AtomicBoolean running = new AtomicBoolean(true);
    private final AtomicReference<IOException> acceptFailure =
            new AtomicReference<>();
    private final CountDownLatch firstClientAccepted =
            new CountDownLatch(1);

    static EchoServer start(Path socketPath) throws IOException {
        ServerSocketChannel listener =
                ServerSocketChannel.open(StandardProtocolFamily.UNIX);
        try {
            listener.bind(UnixDomainSocketAddress.of(socketPath));
            return new EchoServer(socketPath, listener);
        } catch (IOException | RuntimeException e) {
            try {
                listener.close();
            } catch (IOException closeFailure) {
                e.addSuppressed(closeFailure);
            }
            throw e;
        }
    }

    private EchoServer(Path socketPath, ServerSocketChannel listener) {
        this.socketPath = socketPath;
        this.listener = listener;
        acceptor.execute(this::acceptLoop);
    }

    private void acceptLoop() {
        while (running.get()) {
            try {
                SocketChannel client = listener.accept();
                clients.add(client);
                firstClientAccepted.countDown();
                handlers.execute(() -> echo(client));
            } catch (IOException e) {
                if (running.get()) {
                    acceptFailure.compareAndSet(null, e);
                }
                return;
            } catch (RuntimeException e) {
                if (running.get()) {
                    acceptFailure.compareAndSet(
                            null, new IOException("Accept handler failed", e));
                }
                return;
            }
        }
    }

    private void echo(SocketChannel client) {
        try (client) {
            ByteBuffer request = ByteBuffer.allocate(
                    MAX_REQUEST_BYTES + 1);

            while (true) {
                int count = client.read(request);
                if (count < 0) {
                    break;
                }
                if (request.position() > MAX_REQUEST_BYTES) {
                    throw new IOException("Request exceeds test limit");
                }
            }

            request.flip();
            while (request.hasRemaining()) {
                client.write(request);
            }
        } catch (IOException ignored) {
            // Client may have disconnected or server is shutting down.
        } finally {
            clients.remove(client);
        }
    }

    void awaitFirstClient() throws InterruptedException {
        if (!firstClientAccepted.await(5, TimeUnit.SECONDS)) {
            throw new AssertionError("Server did not accept a client in time");
        }
    }

    @Override
    public void close() throws IOException {
        running.set(false);
        IOException failure = null;

        try {
            listener.close();
        } catch (IOException e) {
            failure = e;
        }

        acceptor.shutdownNow();
        try {
            awaitTermination(acceptor, "acceptor");
        } catch (IOException e) {
            failure = append(failure, e);
        }

        for (SocketChannel client : List.copyOf(clients)) {
            try {
                client.close();
            } catch (IOException e) {
                failure = append(failure, e);
            }
        }

        handlers.shutdownNow();
        try {
            awaitTermination(handlers, "client handlers");
        } catch (IOException e) {
            failure = append(failure, e);
        }

        try {
            Files.deleteIfExists(socketPath);
        } catch (IOException e) {
            failure = append(failure, e);
        }

        IOException acceptProblem = acceptFailure.get();
        if (acceptProblem != null) {
            failure = append(failure, acceptProblem);
        }

        if (failure != null) {
            throw failure;
        }
    }

    private static IOException append(
            IOException failure, IOException next) {
        if (failure == null) {
            return next;
        }
        failure.addSuppressed(next);
        return failure;
    }

    private static void awaitTermination(
            ExecutorService executor, String name) throws IOException {
        try {
            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                executor.shutdownNow();
                if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                    throw new IOException(name + " did not terminate");
                }
            }
        } catch (InterruptedException e) {
            executor.shutdownNow();
            Thread.currentThread().interrupt();
            throw new IOException("Interrupted while stopping " + name, e);
        }
    }
}
~~~

This fixture tracks open client channels so it can close them when the server stops. The accept loop is stopped by closing the listening channel, which wakes up the blocking `accept()` call. After the acceptor stops, the fixture closes remaining clients, shuts down the handler executor, and deletes the bound pathname.

In production, do not use an unbounded cached thread pool if client counts can grow large. Set resource limits, queue policies, timeouts, connection limits, and backpressure strategies appropriately. A selector event loop or another connection-handling architecture may be more suitable depending on load.

## 5. Testing server restart on the same pathname

When binding a Unix-domain server socket to a pathname, the operating system creates a socket file. The socket file persists after the channel closes and must be deleted before another server binds the same name. This is an important difference from assuming closing `ServerSocketChannel` automatically frees the pathname as well.

Basic restart test:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;

import java.nio.file.Files;
import java.nio.file.Path;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class UnixSocketRestartTest {
    @TempDir
    Path tempDir;

    @Test
    void restartsServerOnTheSameSocketPath() throws Exception {
        UnixSocketTestSupport.requireUnixDomainSocketSupport();
        Path socketPath = tempDir.resolve("svc.sock");

        try (EchoServer first = EchoServer.start(socketPath)) {
            assertEquals("first",
                    UnixSocketTestSupport.exchange(socketPath, "first"));
        }

        assertFalse(Files.exists(socketPath));

        try (EchoServer second = EchoServer.start(socketPath)) {
            assertEquals("second",
                    UnixSocketTestSupport.exchange(socketPath, "second"));
        }

        assertFalse(Files.exists(socketPath));
    }
}
~~~

This test verifies three things: the first server serves a request, the fixture closes the listener and deletes the socket file, and the second server rebinds the same pathname and serves a new request. Each instance has its own channel and executors.

If a server closes its channel without deleting the socket file, the second bind typically fails because the name already exists. Therefore, tests should check `Files.exists(socketPath)` after shutdown rather than only checking `isOpen()` on the channel.

## 6. Testing old clients when the server restarts

A client already connected to the old server does not automatically switch over to the new server when the pathname is rebound. The `SocketChannel` holds a connection to the old endpoint; the application must detect disconnection and actively open a new connection.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;

import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.SocketChannel;
import java.net.StandardProtocolFamily;
import java.net.UnixDomainSocketAddress;
import java.nio.file.Files;
import java.nio.file.Path;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class UnixSocketClientRestartTest {
    @TempDir
    Path tempDir;

    @Test
    void oldConnectionEndsAndNewClientConnectsAfterRestart()
            throws Exception {
        UnixSocketTestSupport.requireUnixDomainSocketSupport();
        Path socketPath = tempDir.resolve("svc.sock");
        EchoServer first = EchoServer.start(socketPath);
        SocketChannel oldClient =
                SocketChannel.open(StandardProtocolFamily.UNIX);

        try {
            oldClient.connect(UnixDomainSocketAddress.of(socketPath));
            first.awaitFirstClient();

            first.close();
            assertFalse(Files.exists(socketPath));

            ByteBuffer oneByte = ByteBuffer.allocate(1);
            try {
                int count = oldClient.read(oneByte);
                assertEquals(-1, count);
            } catch (IOException disconnected) {
                // Provider may report an I/O error when the peer has been closed.
            }
        } finally {
            oldClient.close();
            first.close();
        }

        try (EchoServer second = EchoServer.start(socketPath)) {
            assertEquals("new-connection",
                    UnixSocketTestSupport.exchange(
                            socketPath, "new-connection"));
        }
    }
}
~~~

The test verifies that the old client is not treated as connected to the new server. After the first server closes accepted channels and cleans up the pathname, a new client opens a fresh `SocketChannel` to connect to the second instance.

In applications, reconnect logic needs deadlines, bounded backoff, request cancellation handling, and retry rules aligned with operation idempotency. Do not retry infinitely or automatically resend write commands that might already have been processed by the old server before the client received a response.

## 7. Testing multiple clients connecting concurrently

To make a test truly create contention, use `CountDownLatch` so clients wait at the starting line and start together. Do not use `Thread.sleep()` to try creating concurrency because execution timing depends on the scheduler and machine load.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class UnixSocketConcurrentClientTest {
    @TempDir
    Path tempDir;

    @Test
    void servesConcurrentClientsWithoutMixingResponses() throws Exception {
        UnixSocketTestSupport.requireUnixDomainSocketSupport();
        Path socketPath = tempDir.resolve("parallel.sock");
        int clientCount = 12;

        try (EchoServer server = EchoServer.start(socketPath)) {
            ExecutorService pool =
                    Executors.newFixedThreadPool(clientCount);
            CountDownLatch ready = new CountDownLatch(clientCount);
            CountDownLatch start = new CountDownLatch(1);
            List<Future<String>> results = new ArrayList<>();

            try {
                for (int i = 0; i < clientCount; i++) {
                    String request = "client-" + i;
                    results.add(pool.submit(() -> {
                        ready.countDown();
                        if (!start.await(5, TimeUnit.SECONDS)) {
                            throw new IllegalStateException(
                                    "Start signal timed out");
                        }
                        return UnixSocketTestSupport.exchange(
                                socketPath, request);
                    }));
                }

                assertTrue(ready.await(5, TimeUnit.SECONDS),
                        "Not all client tasks became ready");
                start.countDown();

                for (int i = 0; i < clientCount; i++) {
                    assertEquals("client-" + i,
                            results.get(i).get(10, TimeUnit.SECONDS));
                }
            } finally {
                start.countDown();
                pool.shutdownNow();
                assertTrue(pool.awaitTermination(5, TimeUnit.SECONDS),
                        "Client executor did not terminate");
            }
        }
    }
}
~~~

Each task creates its own `SocketChannel` and sends a string with a distinct ID. The test checks each `Future` response against the corresponding ID. If the server shares a single mutable buffer across multiple clients or mixes up state between connections, the test can catch mixed responses.

In the fixture, each client is handled by an independent handler. If a production server uses `Selector`, each `SelectionKey` should have its own attachment or connection state. Do not share a `ByteBuffer` being read/written across clients without clear synchronization and ownership.

## 8. Testing normal peer channel close

When a peer calls `close()` or `shutdownOutput()`, the other side reads any previously sent data and then receives EOF. With a stream-oriented `SocketChannel`, `read()` returns `-1` when input has ended after buffered data is consumed.

Server-side example:

~~~java
try (SocketChannel client = server.accept()) {
    ByteBuffer buffer = ByteBuffer.allocate(1024);

    while (true) {
        int count = client.read(buffer);
        if (count < 0) {
            break;
        }
    }

    buffer.flip();
    // Process data received before EOF.
}
~~~

If the channel is in non-blocking mode, `read()` can return `0` when no data is currently available; `0` does not mean the peer closed. Only `-1` indicates EOF. Therefore, never write a condition like `count <= 0` and immediately close the client in a non-blocking event loop.

Upon receiving EOF, the server needs to:

1. Finish processing already-received data if the protocol permits.
2. Cancel the `SelectionKey` or clear unneeded interest operations.
3. Close the `SocketChannel`.
4. Remove the connection from the registry.
5. Release buffers and application state attached to the connection.

If the protocol requires complete frames yet the peer closes partway through, distinguish EOF at a frame boundary from EOF when a frame has incomplete bytes. The latter is a truncated request and generally must be rejected or logged as a protocol error.

## 9. Testing a peer process killed abruptly

Closing a `SocketChannel` inside the same JVM tests the channel-level disconnect path. To test the case where a peer process disappears, you can launch a child JVM, have it connect and wait, and then call `destroyForcibly()` from the test process.

Child process:

~~~java
import java.net.StandardProtocolFamily;
import java.net.UnixDomainSocketAddress;
import java.nio.ByteBuffer;
import java.nio.channels.SocketChannel;
import java.nio.file.Path;

public final class PeerProcessMain {
    public static void main(String[] args) throws Exception {
        Path socketPath = Path.of(args[0]);

        try (SocketChannel peer =
                     SocketChannel.open(StandardProtocolFamily.UNIX)) {
            peer.connect(UnixDomainSocketAddress.of(socketPath));

            System.out.println("CONNECTED");
            System.out.flush();

            // Wait on server; the test process will forcibly terminate this JVM.
            peer.read(ByteBuffer.allocate(1));
        }
    }
}
~~~

Save this class in `PeerProcessMain.java` in the test source set. Place it in the same package as the test class so the child JVM can load this class from the test runtime classpath.

Test process:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStreamReader;
import java.nio.ByteBuffer;
import java.nio.channels.ServerSocketChannel;
import java.nio.channels.SocketChannel;
import java.net.StandardProtocolFamily;
import java.net.UnixDomainSocketAddress;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class UnixSocketPeerProcessTest {
    @TempDir
    Path tempDir;

    @Test
    void detectsEofWhenPeerProcessIsKilled() throws Exception {
        UnixSocketTestSupport.requireUnixDomainSocketSupport();
        Path socketPath = tempDir.resolve("peer.sock");
        ExecutorService outputReader = Executors.newSingleThreadExecutor();
        Process child = null;

        try (ServerSocketChannel server =
                     ServerSocketChannel.open(StandardProtocolFamily.UNIX)) {
            server.bind(UnixDomainSocketAddress.of(socketPath));

            Path javaExecutable = Path.of(
                    System.getProperty("java.home"),
                    "bin",
                    isWindows() ? "java.exe" : "java");

            child = new ProcessBuilder(
                    javaExecutable.toString(),
                    "-cp",
                    System.getProperty("java.class.path"),
                    PeerProcessMain.class.getName(),
                    socketPath.toString())
                    .redirectErrorStream(true)
                    .start();

            Process peerProcess = child;
            Future<String> readyLine = outputReader.submit(() -> {
                try (BufferedReader reader = new BufferedReader(
                        new InputStreamReader(
                                peerProcess.getInputStream(),
                                StandardCharsets.UTF_8))) {
                    return reader.readLine();
                }
            });

            assertEquals("CONNECTED",
                    readyLine.get(10, TimeUnit.SECONDS));

            try (SocketChannel accepted = server.accept()) {
                child.destroyForcibly();
                assertTrue(child.waitFor(10, TimeUnit.SECONDS),
                        "Peer process did not terminate");

                Future<Integer> readResult = outputReader.submit(
                        () -> accepted.read(ByteBuffer.allocate(1)));

                try {
                    assertEquals(-1, readResult.get(5, TimeUnit.SECONDS));
                } catch (ExecutionException e) {
                    assertTrue(e.getCause() instanceof IOException,
                            "Expected EOF or an I/O disconnect");
                }
            }
        } finally {
            if (child != null && child.isAlive()) {
                child.destroyForcibly();
                child.waitFor(5, TimeUnit.SECONDS);
            }
            outputReader.shutdownNow();
            outputReader.awaitTermination(5, TimeUnit.SECONDS);
            Files.deleteIfExists(socketPath);
        }
    }

    private static boolean isWindows() {
        return System.getProperty("os.name")
                .toLowerCase(java.util.Locale.ROOT)
                .contains("win");
    }
}
~~~

This test uses an independent Java process to create a real peer. The `CONNECTED` line on stdout confirms the child connected before the parent accepts and kills the process. After the process terminates, the server-side channel must detect the closed connection; typically `read()` returns `-1`, while some scenarios/providers may represent disconnection with an `IOException`.

This test is an integration pattern: the child process's classpath must contain the test classes and required dependencies. Some build runners use a custom launcher classpath; in that case pass the test runtime classpath provided by the build tool instead of the parent JVM's `java.class.path`.

Do not assert that every peer crash always produces the exact same exception. Data already buffered by the kernel before the peer died can still be read before EOF. On write errors, the application may receive an `IOException`. Production code should handle both EOF and `IOException` as connection termination signals and log the cause appropriately.

## 10. Server crash and leftover socket pathnames

When a server binds a pathname, a socket file is created on the filesystem. This file persists after `ServerSocketChannel` closes and can also remain if the process is killed before running cleanup. Therefore, restarting after a crash needs a policy for handling stale socket paths.

Never delete a pathname just because a new bind receives an "already exists" error. Another server instance might still be running and own that endpoint. A safer strategy:

1. Use a process supervisor or lock file to determine which instance owns the endpoint.
2. On startup, inspect application-managed owner/lease metadata.
3. If the old instance is confirmed dead, attempt to connect or inspect endpoint state per system policy.
4. Delete the socket file only after confirming it is a stale pathname belonging to this service.
5. Bind the new server and record the new owner/instance.

A failed connect attempt alone does not prove a socket file is stale: the failure could be due to access permissions, OS limits, or the server still starting up. Never delete another process's file.

During normal server shutdown, close the listener first and then call `Files.deleteIfExists(path)`. Put cleanup in `finally` or a resource managing the pathname so it runs when exceptions occur. On process crashes or power loss, `finally` does not run; controlled startup recovery is needed.

## 11. Testing bounded retries and reconnects

A client may need to reconnect when the server restarts. Retries should have a time limit and backoff instead of an infinite loop:

~~~java
static SocketChannel connectWithRetry(
        Path socketPath,
        int maxAttempts,
        long delayMillis) throws IOException, InterruptedException {

    if (maxAttempts < 1 || delayMillis < 0) {
        throw new IllegalArgumentException(
                "maxAttempts must be positive and delayMillis non-negative");
    }

    IOException lastFailure = null;

    for (int attempt = 1; attempt <= maxAttempts; attempt++) {
        SocketChannel channel =
                SocketChannel.open(StandardProtocolFamily.UNIX);
        try {
            channel.connect(UnixDomainSocketAddress.of(socketPath));
            return channel;
        } catch (IOException e) {
            lastFailure = e;
            channel.close();
        }

        if (attempt < maxAttempts) {
            try {
                Thread.sleep(delayMillis);
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                throw e;
            }
        }
    }

    throw new IOException(
            "Could not connect after " + maxAttempts + " attempts",
            lastFailure);
}
~~~

This is a simple example that only limits the number of attempts; a blocking connect can still take time depending on OS behavior. Production needs a true deadline for the entire process, such as using non-blocking connect with `Selector` and measuring with `System.nanoTime()`, combined with exponential backoff with jitter and cancellation. Do not use wall-clock time to measure timeouts because the system clock can change.

Only retry safe operations. For write requests, if the client loses connection before receiving a response, it does not know whether the server processed the request. The protocol needs a request ID/idempotency key or result-lookup mechanism to prevent duplicate execution.

## 12. Testing a server handling multiple clients when one peer is lost

An important scenario is having multiple active clients, killing one client, and verifying the remaining clients still receive proper responses. Tests should verify the server isolates errors per connection:

- Each client has its own `SocketChannel` and buffers.
- EOF or `IOException` on one client closes only that connection.
- `Selector` continues serving other valid keys.
- The registry removes only the terminated client.
- The server does not halt the entire event loop just because one peer was lost, unless that is the chosen policy.

You can test isolation right inside the same JVM by closing one open client and then sending a request from another client:

~~~java
@Test
void oneDisconnectedClientDoesNotAffectAnotherClient()
        throws Exception {
    UnixSocketTestSupport.requireUnixDomainSocketSupport();
    Path socketPath = tempDir.resolve("isolation.sock");

    try (EchoServer server = EchoServer.start(socketPath);
         java.nio.channels.SocketChannel abandoned =
                 java.nio.channels.SocketChannel.open(
                         java.net.StandardProtocolFamily.UNIX)) {

        abandoned.connect(
                java.net.UnixDomainSocketAddress.of(socketPath));
        server.awaitFirstClient();

        abandoned.close();

        assertEquals("survivor",
                UnixSocketTestSupport.exchange(socketPath, "survivor"));
    }
}
~~~

This test verifies the server still accepts and responds to new requests after one connection is closed. You can place this method inside a test class with a `TempDir` field like the earlier examples.

In a selector loop, avoid catching `IOException` at the entire server scope and immediately closing the listener if the error belongs to just one client. Handle errors per key:

~~~java
try {
    readClient(key);
} catch (IOException clientFailure) {
    closeClient(key);
    // Log per connection; continue the selector loop if the server is still running.
}
~~~

Closing a connection typically involves canceling the key, closing the channel, and removing the attachment/registry entry. Only when the `Selector` is closed or the listener encounters a fatal error does the server need to shut down.

## 13. Do not rely on sleep to synchronize tests

The following practices often create flaky tests:

- Starting the server and calling `Thread.sleep(500)` to guess that the server has bound.
- Letting a client run and sleeping to guess that the request reached the server.
- Killing a child process and sleeping to guess that EOF has appeared.
- Starting multiple clients with different sleeps to simulate concurrent load.

Synchronize on events instead:

| Need | Suitable tool |
|---|---|
| Server has bound | Constructor/start method returns only after bind succeeds |
| Server has accepted client | `CountDownLatch` or `Future` |
| All clients are ready | `CountDownLatch` |
| Simultaneous start | `CountDownLatch` or `CyclicBarrier` |
| Child process connected | Marker over stdout/pipe or socket handshake |
| Child process exited | `Process.waitFor(timeout, unit)` |
| Peer closed | `read()` EOF or `Future` with timeout |
| Server stopped | `Future.get(timeout)` or `awaitTermination` |

Every wait in a test should have a timeout. Timeouts ensure tests fail clearly rather than hanging the entire build. When a test fails, `finally` must close sockets, stop executors, and terminate child processes.

## 14. Recommended test matrix

| Group | Case | Expectation |
|---|---|---|
| Startup | Bind non-existent pathname | Server starts successfully |
| Graceful restart | Close server, delete path, rebind | New instance starts successfully |
| Restart cleanup | Server closes but path remains | Test detects missing cleanup |
| Existing connection | Client connected when server closes | Client receives EOF or IOException |
| New connection | New client after restart | Connects to the new instance |
| Concurrent clients | Multiple clients send distinct IDs concurrently | Responses match each client's ID |
| Partial write | Client writes payload across multiple write calls | Server receives full frame |
| Partial read | Server reads response across multiple read calls | Client reassembles full response |
| Peer close | Client closes or calls shutdownOutput | Server receives EOF and cleans up connection |
| Peer crash | Child process destroyed with destroyForcibly | Server detects connection termination |
| Truncated frame | Peer stops mid-frame | Parser rejects incomplete request |
| One peer fails | One client drops while other clients stay active | Remaining connections continue |
| Server crash | Process dies and socket file remains | Recovery deletes path only after confirming stale |
| Retry | Server temporarily unready | Client retries within deadline, no infinite loop |

Not every test needs to run on every commit. Fast unit tests can run frequently while child-process/crash integration tests live in an appropriate CI profile, but restart and concurrent-client scenarios should have steady coverage.

## 15. Review checklist

- [ ] Each test uses its own short pathname.
- [ ] Tests run only when the provider supports `StandardProtocolFamily.UNIX`.
- [ ] Server reports ready only after bind succeeds.
- [ ] Socket file is deleted after normal shutdown.
- [ ] Restart test rebinds the same pathname after cleanup.
- [ ] Old pathnames are not deleted without determining ownership.
- [ ] Old clients are treated as disconnected after the old server instance stops.
- [ ] Each concurrent client has its own channel, buffer, and connection state.
- [ ] Concurrency tests use latches/barriers instead of sleep.
- [ ] Partial reads/writes are handled via loops.
- [ ] EOF is distinguished from `read()` returning `0` in non-blocking mode.
- [ ] One failing peer does not stop other clients outside defined policy.
- [ ] Child process tests have timeouts and cleanup in `finally`.
- [ ] Tests accept EOF or appropriate `IOException` when a peer disappears.
- [ ] Retries have deadlines/backoff and apply only to safe operations.
- [ ] Truncated frames are distinguished from complete requests.

## 16. Key takeaways

- Java 16 adds Unix-domain socket channels via `StandardProtocolFamily.UNIX` and `UnixDomainSocketAddress`.
- Socket pathnames persist after the channel closes; delete them before rebinding the same name.
- Old clients do not automatically switch to a new server after a restart; a new `SocketChannel` must be created.
- Use distinct request IDs to detect mixed responses across concurrent clients.
- Each connection must own its own channel, buffers, and protocol state.
- With stream sockets, read until EOF; in non-blocking mode, `read()` returning `0` only means no data is currently available.
- When a peer process dies, data already buffered by the kernel may still arrive before EOF; writes may fail with `IOException`.
- Do not assume a single specific exception for every kind of peer termination.
- Synchronize tests with latches, barriers, `Future`, and timeouts instead of `Thread.sleep()`.
- Process crashes can leave socket files behind; recovery must verify ownership before deleting.
- Retries need appropriate deadlines, backoff, and idempotency.

Testing restarts, concurrency, and peer termination confirms that the system handles common IPC lifecycle changes. By testing pathname cleanup, per-client data, EOF, and process death using timeout-bounded synchronization, Unix-domain socket applications become easier to operate and recover on modern JDKs.

## References

- [JEP 380: Unix-Domain Socket Channels](https://openjdk.org/jeps/380) — standardizes Unix-domain socket channels in Java 16.
- [Java SE 26 ServerSocketChannel API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/channels/ServerSocketChannel.html) — pathname bind, backlog, and socket files persisting after channel close.
- [Java SE 26 SocketChannel API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/channels/SocketChannel.html) — connect, shutdownOutput, read, write, and EOF.
- [Java SE 26 Selector API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/channels/Selector.html) — readiness, selected keys, and wakeup.
- [JUnit 5 User Guide](https://junit.org/junit5/docs/current/user-guide/) — TempDir, assumptions, assertions, and test lifecycle.
