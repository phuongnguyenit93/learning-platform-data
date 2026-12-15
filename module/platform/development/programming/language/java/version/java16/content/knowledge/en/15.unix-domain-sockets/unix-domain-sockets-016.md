# Testing Message Exchange Between Two Java Processes

> **Chapter:** Unix-domain sockets  
> **Module:** `JAVA_VERSION_JAVA16` — exploring improvements from Java 16 that remain useful in modern Java, especially Unix-domain sockets in NIO. This lesson guides integration testing to verify that two independent JVMs can connect via a socket path, exchange messages according to protocol, and clean up resources safely.

## Learning Objectives

After this lesson, you can:

- Distinguish unit tests for a single channel from integration tests between two Java processes.
- Launch a child server JVM using `ProcessBuilder` from JUnit.
- Synchronize the test with the server using a readiness signal after bind.
- Send and receive UTF-8 messages via `SocketChannel`.
- Test framing when data is written across multiple parts.
- Verify exit code, logs, timeouts, and the socket path after the process exits.
- Safely stop the child process whether the test passes or fails.
- Organize CI to test UDS across target JDKs and operating systems.

## 1. Why Is Cross-Process Testing Needed?

A unit test can open server and client channels in the same JVM. That is useful for testing APIs and protocols, yet it does not fully simulate how the application behaves when server and client are two independent processes.

Integration tests between two JVMs additionally verify:

- Whether the server JVM can start on the target runtime.
- Whether the server can bind to the configured socket path.
- Whether another client process can see the same socket path and connect.
- Whether both sides exchange data with proper encoding and framing.
- Whether the server exits properly after handling the request.
- Whether the socket path is cleaned up after shutdown.
- Whether startup or communication errors are surfaced with useful diagnostics.

In this lesson, JUnit runs in the parent process. The test launches a child server JVM using `ProcessBuilder`, and then the JUnit process acts as the client. Thus, data genuinely crosses the operating system process boundary.

```mermaid
flowchart TD
    A["JUnit JVM (parent process)"] --> B["ProcessBuilder.start()"]
    B --> C["Child server JVM"]
    C --> D["Open ServerSocketChannel (UNIX)"]
    D --> E["Bind socket path"]
    E --> F["Write readiness marker"]
    A --> G["Wait for marker and check process"]
    G --> H["Open SocketChannel (UNIX)"]
    H --> I["Connect and send message"]
    I --> C
    C --> J["Read request and send response"]
    J --> A
    A --> K["Verify exit code, logs, and cleanup"]
```

## 2. Distinguishing Unit Tests and Process Integration Tests

| Test type | How it runs | Main verification target |
| --- | --- | --- |
| Protocol unit test | Creates channels/buffers in same JVM | Framing, encoding, buffer handling |
| Channel integration test | Server/client channels in same JVM | Bind, connect, accept, and I/O |
| Process integration test | Server in child JVM, client in parent JVM | Startup, endpoint, real IPC, exit code, and cleanup |
| Deployment test | Runs on OS/container matching production | Real provider, filesystem, permissions, and namespaces |

There is no need to turn every test into a process integration test. Unit tests remain appropriate for parsers, encoders, and request handling logic. Process integration tests should focus on boundaries that in-JVM tests cannot verify.

## 3. Designing a Small Protocol for Testing

The example uses a UTF-8 text-line protocol:

- The client sends a line terminated by a newline byte (`\n`).
- The server reads up to the newline.
- The server responds with `ACK:` plus the request content and a newline.
- Each connection exchanges one request and one response.

Example:

```text
Request: Xin chào 🌱\n
Response: ACK:Xin chào 🌱\n
```

Stream sockets do not preserve boundaries between `write` calls. Thus, the server must accumulate bytes until encountering the delimiter. The client must also read until the newline instead of assuming one `read` receives the full response.

In this example, the request limit is 4096 bytes to prevent a client from sending an unbounded line. The limit is counted in bytes after UTF-8 encoding, not visible Unicode character count.

## 4. Writing the Server Running in the Child JVM

Create the `IpcServerMain` class. The server accepts two arguments: the socket path and the readiness marker path.

The server creates the readiness marker only after binding succeeds. The test process can wait on the marker to know when the server is ready to accept connections.

```java
import java.io.ByteArrayOutputStream;
import java.io.EOFException;
import java.net.StandardProtocolFamily;
import java.net.UnixDomainSocketAddress;
import java.nio.ByteBuffer;
import java.nio.channels.ServerSocketChannel;
import java.nio.channels.SocketChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

public final class IpcServerMain {

    private static final int MAX_REQUEST_BYTES = 4096;

    private IpcServerMain() {
    }

    public static void main(String[] args) throws IOException {
        if (args.length != 2) {
            throw new IllegalArgumentException(
                    "Usage: IpcServerMain <socket-path> <ready-file>"
            );
        }

        Path socketPath = Path.of(args[0]).toAbsolutePath().normalize();
        Path readyFile = Path.of(args[1]).toAbsolutePath().normalize();
        boolean bound = false;

        try (ServerSocketChannel server =
                     ServerSocketChannel.open(StandardProtocolFamily.UNIX)) {

            server.bind(UnixDomainSocketAddress.of(socketPath));
            bound = true;

            Files.writeString(
                    readyFile,
                    "READY",
                    StandardCharsets.UTF_8,
                    StandardOpenOption.CREATE_NEW,
                    StandardOpenOption.WRITE
            );

            System.out.println("Server ready: " + socketPath);

            try (SocketChannel client = server.accept()) {
                String request = readLine(client);

                System.out.println("Received: " + request);

                byte[] responseBytes = (
                        "ACK:" + request + "\n"
                ).getBytes(StandardCharsets.UTF_8);

                writeFully(client, ByteBuffer.wrap(responseBytes));
            }
        } finally {
            if (bound) {
                Files.deleteIfExists(socketPath);
            }

            Files.deleteIfExists(readyFile);
        }
    }

    private static String readLine(SocketChannel channel)
            throws IOException {

        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        ByteBuffer buffer = ByteBuffer.allocate(256);

        while (true) {
            int count = channel.read(buffer);

            if (count == -1) {
                throw new EOFException(
                        "Client closed before sending newline"
                );
            }

            if (count == 0) {
                continue;
            }

            buffer.flip();

            while (buffer.hasRemaining()) {
                byte value = buffer.get();

                if (value == (byte) '\n') {
                    return bytes.toString(StandardCharsets.UTF_8);
                }

                if (bytes.size() >= MAX_REQUEST_BYTES) {
                    throw new IOException("Request is too large");
                }

                bytes.write(value);
            }

            buffer.clear();
        }
    }

    private static void writeFully(
            SocketChannel channel,
            ByteBuffer buffer
    ) throws IOException {

        while (buffer.hasRemaining()) {
            channel.write(buffer);
        }
    }
}
```

The critical detail is that the marker appears only after `server.bind(...)`. If the test only waits for the socket path to appear, OS differences in path-creation timing may cause issues. A marker written by the server itself after binding indicates readiness much more reliably.

The `finally` block deletes the socket path only if this run bound successfully. If binding failed because the path belonged to another server, the process must not delete that process's endpoint.

## 5. Launching the Child JVM with ProcessBuilder

The test needs to locate the Java executable running JUnit. It can retrieve this from `java.home`:

```java
import java.nio.file.Path;
import java.util.Locale;

static Path javaExecutable() {
    boolean windows = System.getProperty("os.name")
            .toLowerCase(Locale.ROOT)
            .contains("win");

    String executable = windows ? "java.exe" : "java";

    return Path.of(
            System.getProperty("java.home"),
            "bin",
            executable
    );
}
```

Then build the process command:

```java
Path java = javaExecutable();

ProcessBuilder builder = new ProcessBuilder(
        java.toString(),
        "-cp",
        System.getProperty("java.class.path"),
        IpcServerMain.class.getName(),
        socketPath.toString(),
        readyFile.toString()
);
```

Using `ProcessBuilder` with separate arguments avoids quoting errors when paths contain spaces. Never concatenate the entire command into a single shell string.

`System.getProperty("java.class.path")` works for many simple classpath setups. With Maven Surefire, Gradle workers, executable JARs, or modular applications, the child process's classpath may need to be obtained from the corresponding test/build tool configuration. Ensure the child JVM can load the `IpcServerMain` class.

## 6. Redirecting Server Output to a Log File

Never let a child process write to a pipe that the test does not read. If the pipe fills up, the server can block while logging and cause the test to hang.

You can redirect stdout and stderr into the same file:

```java
Path logFile = tempDir.resolve("server.log");

Process process = new ProcessBuilder(
        javaExecutable().toString(),
        "-cp",
        System.getProperty("java.class.path"),
        IpcServerMain.class.getName(),
        socketPath.toString(),
        readyFile.toString()
)
        .redirectErrorStream(true)
        .redirectOutput(logFile.toFile())
        .start();
```

After the process exits, the test reads the log file for diagnostics:

```java
String serverLog = Files.exists(logFile)
        ? Files.readString(logFile, StandardCharsets.UTF_8)
        : "";
```

Never log credentials or sensitive payloads in real applications. With test fixtures, non-sensitive mock messages help verify whether the request reached the server.

## 7. Synchronizing via a Readiness Marker Instead of Fixed Sleep

Right after `ProcessBuilder.start()`, the child JVM may not have finished initializing. If the client connects immediately, the test can fail because the server has not bound yet.

Do not solve this with a fixed `Thread.sleep(1000)`. Fast machines wait unnecessarily; slow CI runners may still not have enough time.

Instead, have the server write a marker after bind. The test polls for the marker with a deadline while also checking that the process is still alive:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.concurrent.TimeUnit;

static void awaitReady(
        Process process,
        Path readyFile,
        Path logFile
) throws Exception {

    long deadline = System.nanoTime()
            + TimeUnit.SECONDS.toNanos(10);

    while (System.nanoTime() < deadline) {
        if (Files.exists(readyFile)) {
            return;
        }

        if (!process.isAlive()) {
            String log = Files.exists(logFile)
                    ? Files.readString(logFile, StandardCharsets.UTF_8)
                    : "";

            throw new AssertionError(
                    "Server exited before readiness. Log:\n" + log
            );
        }

        Thread.sleep(10);
    }

    String log = Files.exists(logFile)
            ? Files.readString(logFile, StandardCharsets.UTF_8)
            : "";

    throw new AssertionError(
            "Timed out waiting for server readiness. Log:\n" + log
    );
}
```

This is short-interval polling with a deadline, not a fixed sleep guessing startup duration. The test returns early as soon as the marker appears or the process dies, and enforces a total wait cap.

If the test harness has its own readiness/lifecycle mechanism, you can use that mechanism. The rule is that the readiness signal must be emitted only after the server actually binds successfully.

## 8. Writing Helpers to Send Full Buffers and Read a Line

One `SocketChannel.write` call may write only part of a buffer. The helper must loop until the buffer is completely consumed:

```java
static void writeFully(
        SocketChannel channel,
        ByteBuffer buffer
) throws IOException {

    while (buffer.hasRemaining()) {
        channel.write(buffer);
    }
}
```

Client reading up to newline:

```java
import java.io.ByteArrayOutputStream;
import java.io.EOFException;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.SocketChannel;
import java.nio.charset.StandardCharsets;

static String readLine(SocketChannel channel) throws IOException {
    ByteArrayOutputStream bytes = new ByteArrayOutputStream();
    ByteBuffer buffer = ByteBuffer.allocate(128);

    while (true) {
        int count = channel.read(buffer);

        if (count == -1) {
            throw new EOFException(
                    "Server closed before sending newline"
            );
        }

        if (count == 0) {
            continue;
        }

        buffer.flip();

        while (buffer.hasRemaining()) {
            byte value = buffer.get();

            if (value == (byte) '\n') {
                return bytes.toString(StandardCharsets.UTF_8);
            }

            bytes.write(value);
        }

        buffer.clear();
    }
}
```

The helper above serves the single-line test protocol. Production protocols must add response size limits and handle multiple frames on the same connection.

## 9. Writing a JUnit Test Exchanging Messages Between Two JVMs

The test below uses `@TempDir` to create dedicated socket path, marker, and log files. The JUnit process starts the child server JVM, awaits the marker, connects via UDS, and exchanges messages.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.io.IOException;
import java.net.StandardProtocolFamily;
import java.net.UnixDomainSocketAddress;
import java.nio.ByteBuffer;
import java.nio.channels.SocketChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Arrays;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.Timeout;
import org.junit.jupiter.api.io.TempDir;

class IpcProcessIntegrationTest {

    @TempDir
    Path tempDir;

    @Test
    @Timeout(value = 20, unit = TimeUnit.SECONDS)
    void exchangesUtf8MessageAcrossJavaProcesses() throws Exception {
        Path socketPath = tempDir.resolve("service.sock");
        Path readyFile = tempDir.resolve("server.ready");
        Path logFile = tempDir.resolve("server.log");

        Process process = new ProcessBuilder(
                javaExecutable().toString(),
                "-cp",
                System.getProperty("java.class.path"),
                IpcServerMain.class.getName(),
                socketPath.toString(),
                readyFile.toString()
        )
                .redirectErrorStream(true)
                .redirectOutput(logFile.toFile())
                .start();

        try {
            assertNotEquals(
                    ProcessHandle.current().pid(),
                    process.pid(),
                    "Server must run in a separate process"
            );

            awaitReady(process, readyFile, logFile);

            try (SocketChannel client =
                         SocketChannel.open(StandardProtocolFamily.UNIX)) {

                client.connect(
                        UnixDomainSocketAddress.of(socketPath)
                );

                byte[] request =
                        "Xin chào 🌱\n".getBytes(StandardCharsets.UTF_8);

                // Split write into two parts, even mid-way through a UTF-8 sequence.
                int splitAt = 7;

                writeFully(
                        client,
                        ByteBuffer.wrap(
                                Arrays.copyOfRange(request, 0, splitAt)
                        )
                );

                writeFully(
                        client,
                        ByteBuffer.wrap(
                                Arrays.copyOfRange(
                                        request,
                                        splitAt,
                                        request.length
                                )
                        )
                );

                assertEquals(
                        "ACK:Xin chào 🌱",
                        readLine(client)
                );
            }

            assertTrue(
                    process.waitFor(5, TimeUnit.SECONDS),
                    "Server did not exit after the request"
            );

            String serverLog = Files.readString(
                    logFile,
                    StandardCharsets.UTF_8
            );

            assertEquals(0, process.exitValue(), serverLog);
            assertTrue(serverLog.contains("Received: Xin chào 🌱"));
            assertFalse(Files.exists(socketPath));
            assertFalse(Files.exists(readyFile));

        } finally {
            stopProcess(process);
        }
    }

    // Place the javaExecutable, awaitReady, writeFully,
    // readLine, and stopProcess helpers in the same test class.
}
```

The test proves the server runs in a different PID than the JUnit process, the UTF-8 request reaches the server, and the response returns with exact content. The two writes deliberately split the payload into pieces; the OS may still coalesce writes into a single read, so the test verifies the parser handles the stream cleanly without depending on specific read boundaries.

In a real project, place `IpcServerMain` in a test fixture or separately built server application. Ensure the child process classpath contains that class.

## 10. Safely Stopping the Child Process

The test must stop the server process even if assertions fail or the client cannot connect.

Helper:

```java
import java.util.concurrent.TimeUnit;

static void stopProcess(Process process) throws InterruptedException {
    if (!process.isAlive()) {
        return;
    }

    process.destroy();

    if (!process.waitFor(2, TimeUnit.SECONDS)) {
        process.destroyForcibly();
        process.waitFor(2, TimeUnit.SECONDS);
    }
}
```

`destroy()` asks the process to terminate via the platform mechanism. If the process does not exit within the deadline, `destroyForcibly()` requests forced termination.

A server should have a shutdown hook or proper channel-closing mechanism if the production application requires graceful shutdown. A simple test fixture can stop the process in `finally`, though that should not be mistaken for a complete service lifecycle design.

If the test spawns additional child processes, manage the entire process tree per application policy. Never leave the test finished with a server JVM still running in the background.

## 11. Checking Timeouts and Startup Errors

A good integration test should distinguish these failure modes:

- Child JVM fails to start.
- Server fails to open channel because provider does not support UDS.
- Bind fails due to socket path or permissions.
- Server dies before writing the readiness marker.
- Client fails to connect after server reports ready.
- Server receives request yet sends no response.
- Server does not exit after processing the request.

A readiness timeout catches a server that fails to become ready. `Process.waitFor(timeout, unit)` bounds waiting for process exit. For client operations that could hang, design protocol-level timeouts or use a non-blocking model with deadlines.

Do not use a huge timeout to mask synchronization bugs. Choose timeouts based on reasonable startup and response times in CI, and print server logs on failure.

## 12. Testing Framing and UTF-8 Data

For a line-based protocol, verify at least:

| Case | What to assert |
| --- | --- |
| Simple ASCII | Server receives basic string accurately |
| Diacritic Vietnamese text | UTF-8 is decoded properly |
| Non-BMP characters like emoji | Does not split strings improperly by UTF-16 code unit count |
| Payload split across multiple writes | Server accumulates bytes up to delimiter |
| Payload missing newline before client closes | Server reports EOF/incomplete frame |
| Payload exceeding limit | Server rejects oversized request |
| Multiple frames on one connection | Parser preserves trailing bytes after delimiter if protocol permits |

The current example processes only one line per connection. If extended to multiple frames, the parser must retain leftover bytes after the newline instead of discarding the rest of the buffer.

When splitting a UTF-8 payload across multiple writes, the split boundary can fall between bytes of a single code point. The server must accumulate bytes first and decode only once complete; never build separate `String` instances from individual chunks.

## 13. Testing Multiple Clients or Multiple Server Instances

If a production server accepts multiple clients, add process integration tests covering:

- Two clients connecting sequentially and receiving independent responses.
- Multiple clients connecting concurrently up to configured worker limits.
- One client sending incomplete data without blocking the server from accepting other clients if concurrency is required by the architecture.
- Client disconnecting early or sending an oversized request.
- Server shutting down while clients are active.
- Two server instances using distinct socket paths.
- Two servers attempting to bind the same path: the second instance must fail and must not delete the first instance's endpoint.

Do not run multiple server tests sharing a single fixed socket path. Using `@TempDir` and a distinct path per test makes parallel execution safe.

## 14. Checking Socket Path and Cleanup

After a server binds, the socket path typically exists in the filesystem. When the server closes, the application must clean up the path owned by that instance per platform behavior.

Tests should verify:

- The path exists after the readiness marker appears.
- The client can connect to that path.
- The server closes channels after handling the request.
- The server deletes the path it created.
- If bind fails because the path already exists, the process does not delete another server's path.
- If the process is forcefully killed, stale paths are handled by a separate startup procedure.

Never unconditionally run `Files.deleteIfExists(socketPath)` in `finally` without tracking successful bind. A process could accidentally delete a socket path owned by another process.

`@TempDir` cleans up the temporary directory when the test finishes, yet test cleanup does not replace proper cleanup inside the server. Tests should still verify the server manages its endpoint per its own contract.

## 15. Running Tests on Target Platforms

Unix-domain sockets have been part of standard NIO since Java 16, yet actual capability depends on the JDK provider, OS, and deployment environment.

A useful CI matrix may include:

| Environment | Objective |
| --- | --- |
| Linux with target JDK | Verify UDS end-to-end |
| macOS with target JDK | Verify provider and socket paths |
| Windows with suitable AF_UNIX | Verify exact OS build and JDK |
| Production-like container | Verify mounts, permissions, and namespaces |
| Supported JDK vendor/version | Verify the product's actual runtime |

If UDS is a mandatory feature on an environment, integration tests must run and pass on that environment. If UDS is optional, tests can be marked skipped with a clear reason once the runtime is confirmed unsupported. Never skip solely due to OS name or a permission error.

For modular applications, launch the child JVM using module path and module name instead of classpath. How the module path is obtained depends on the build configuration; never assume `java.class.path` represents the module path.

## 16. Common Mistakes in Process-to-Process Testing

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Connecting right after `ProcessBuilder.start()` | Server has not bound yet, causing flaky failures | Use a readiness marker after bind |
| Using a long fixed `Thread.sleep` | Tests are slow and still flaky on slow CI | Poll readiness with a deadline |
| Not checking if process is alive | Waits until marker timeout even after server crashed | Check `process.isAlive()` and read logs |
| Not redirecting child output | Full pipe can block the server | Redirect stdout/stderr to a file or drain continuously |
| Using a fixed socket path | Parallel tests collide on the endpoint | Use `@TempDir` and distinct paths |
| Assuming one write equals one read | Tests depend on OS chunking behavior | Test framing over byte streams |
| Decoding each UTF-8 chunk separately | Can corrupt code points split across chunks | Accumulate bytes then decode complete frames |
| Not stopping process in `finally` | Leaves server JVM running in background | Use destroy, wait, and bounded destroyForcibly |
| Not checking exit code | Server may error after sending response | Verify `waitFor` and `exitValue` |
| Deleting path even when bind failed | May delete another process's endpoint | Clean up only when this instance bound successfully |
| Running only single-JVM tests | Misses startup, classpath, and process lifecycle bugs | Add process integration tests |

## 17. Self-Practice Exercises

### Exercise 1: Why Use a Readiness Marker?

A test calls `ProcessBuilder.start()` and immediately connects to the socket path. Why might the test fail flakily?

**Answer:** `start()` only means the child process was spawned, not that the server has opened its channel and bound. Have the server write a readiness marker after bind and have the test wait for the marker with a deadline.

### Exercise 2: Splitting a UTF-8 Message

A client sends a Vietnamese string and splits its bytes across two write calls, where the split boundary falls inside a code point. How should the server decode it?

**Answer:** The server accumulates bytes until receiving the complete frame, and only then decodes UTF-8. Never create independent `String` objects from individual chunks.

### Exercise 3: Child Process Exits Before Readiness

A test waits 10 seconds for a marker, yet the server process exited after 100 ms. What should be done?

**Answer:** Check `process.isAlive()` inside the wait loop. If the process has already exited, read the log and fail immediately instead of waiting for the full timeout.

### Exercise 4: Tests Running in Parallel

Multiple tests bind to `/tmp/service.sock` at the same time. What problem can occur?

**Answer:** The tests contend for the same endpoint, leading to bind failures or accidentally deleting each other's socket paths. Use a separate temporary directory and socket path for each test.

### Exercise 5: Cleanup After Failed Bind

A server fails to bind because the path belongs to another process. Should `finally` delete the path?

**Answer:** No. Only delete the socket path if the current process bound successfully and owns the endpoint. If bind failed, the path may belong to another active server.

## Key Takeaways

Process integration tests verify the entire path across two JVMs: launching the server, binding the socket path, signaling readiness, client connect, message exchange, and cleanup. Use `ProcessBuilder` with separate arguments, redirect logs, wait for readiness via a deadline-bounded marker while checking process liveness. Stream protocols must handle partial reads/writes, framing, and byte-level UTF-8. Always stop child processes in `finally`, check exit codes, and delete only socket paths owned by the test server. Run tests on the JDKs, OSes, and containers actually within your supported scope.

## References

- [JEP 380 — Unix-Domain Socket Channels](https://openjdk.org/jeps/380).
- [Java API — ProcessBuilder](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/ProcessBuilder.html).
- [Java API — Process](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Process.html).
- [Java API — SocketChannel](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/channels/SocketChannel.html).
- [Java API — ServerSocketChannel](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/channels/ServerSocketChannel.html).
- [JUnit Jupiter User Guide — Temporary Directory](https://junit.org/junit5/docs/current/user-guide/#writing-tests-built-in-extensions-TempDirectory).
- [JUnit Jupiter User Guide — Assertions](https://junit.org/junit5/docs/current/user-guide/#writing-tests-assertions).
