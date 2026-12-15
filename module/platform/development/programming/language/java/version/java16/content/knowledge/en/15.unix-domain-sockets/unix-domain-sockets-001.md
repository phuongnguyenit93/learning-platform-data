# Unix-Domain Sockets from Java 16 and Same-Host Inter-Process Communication

> **Chapter:** Unix-domain sockets  
> **Module:** `JAVA_VERSION_JAVA16` — exploring improvements from Java 16 that remain useful in modern Java, along with how to use stable APIs in real-world applications. Java 16 finalized support for Unix-domain sockets in NIO, enabling processes on the same host to exchange data via OS sockets without requiring an IP address or TCP port.

## Learning Objectives

After this lesson, you can:

- Explain Unix-domain sockets and when to use them for inter-process communication (IPC).
- Distinguish Unix-domain sockets from TCP loopback.
- Use `StandardProtocolFamily.UNIX`, `UnixDomainSocketAddress`, `ServerSocketChannel`, and `SocketChannel`.
- Write server and client programs that exchange data over a socket path.
- Understand how to handle framing, partial reads/writes, and resource closing.
- Manage socket files, access permissions, stale paths, and common errors.
- Recognize platform limitations and choose appropriately between Unix-domain sockets and TCP.

## 1. What Is a Unix-Domain Socket?

A Unix-domain socket (UDS), also called a local-domain socket, is an inter-process communication mechanism provided by the operating system. Two processes on the same machine can open a socket connection and exchange data through the kernel.

Unlike TCP, a standard UDS address in Java is represented by a path in the filesystem, for example:

```text
/run/my-service/control.sock
/tmp/my-service.sock
```

This path is called the *socket path*. It identifies the connection endpoint in the filesystem namespace; it is not an ordinary data file that an application reads/writes like a text file.

Java supports UDS via the NIO API since Java 16, finalized in JEP 380. These APIs let you use channels to create a server, accept connections, connect a client, and transfer bytes.

UDS is suitable when:

- Two processes running on the same machine need to exchange data.
- A daemon provides an internal API to multiple local applications.
- A service needs to communicate with a proxy, agent, or worker on the same host.
- You want to restrict the connection endpoint using filesystem access permissions.
- Network routing or access from another machine is not needed.

UDS does not replace TCP for remote communication. If the client and server may run on different hosts, TCP or an appropriate network protocol remains the necessary choice.

## 2. How Do Unix-Domain Sockets Differ from TCP Loopback?

Both UDS and TCP loopback can connect two processes on the same machine, but their addressing and access control mechanisms differ.

| Criterion | Unix-domain socket | TCP loopback |
| --- | --- | --- |
| Address | Socket path in the filesystem | Loopback IP address and port |
| Scope | Same operating system/host | Can be extended into a network connection when using an appropriate address |
| Protocol | Local communication via socket domain | TCP/IP |
| Initial access control | Permissions on the socket path and parent directory according to the OS | Firewall, bind address, application-layer authentication |
| Endpoint discovery | Knowing the socket path | Knowing the IP address and port |
| Cross-platform deployment | Depends on the OS and JDK provider | More broadly supported |
| Performance | Can reduce overhead compared to TCP/IP for local IPC | Has TCP/IP processing overhead; actual performance depends on load and system |

UDS often avoids some processing steps of the TCP/IP stack, but you should not assume it is always faster in every situation. Message size, number of connections, buffering approach, context switching, and system load all have an impact. Benchmark with a real workload if performance is a deciding criterion.

Filesystem permissions help restrict which processes can connect, but do not by themselves replace business-level authentication. If a client needs its own identity or privileges, the application protocol still needs appropriate authentication and authorization mechanisms.

## 3. Unix-Domain Socket APIs in Java 16

JEP 380 added support for using Unix-domain sockets in the NIO API. The main classes and constants include:

These are standard APIs in the JDK, not preview features, and do not require enabling preview flags when compiling or running. Programs directly use the `java.net` and `java.nio.channels` packages.

| API | Role |
| --- | --- |
| `StandardProtocolFamily.UNIX` | Selects the UNIX protocol family when opening a channel |
| `UnixDomainSocketAddress` | Represents an address using a `Path` |
| `ServerSocketChannel.open(StandardProtocolFamily.UNIX)` | Opens a server channel for UDS |
| `SocketChannel.open(StandardProtocolFamily.UNIX)` | Opens a client channel for UDS |
| `ServerSocketChannel.bind(...)` | Binds the server to a socket path |
| `ServerSocketChannel.accept()` | Accepts a connection from a client |
| `SocketChannel.connect(...)` | Connects to a socket path |
| `SocketChannel.read(...)` and `write(...)` | Receives and sends data via `ByteBuffer` |

Common imports:

```java
import java.net.StandardProtocolFamily;
import java.net.UnixDomainSocketAddress;
import java.nio.channels.ServerSocketChannel;
import java.nio.channels.SocketChannel;
import java.nio.file.Path;
```

An address is created from a `Path`:

```java
Path socketPath = Path.of("/tmp/my-service.sock");
UnixDomainSocketAddress address =
        UnixDomainSocketAddress.of(socketPath);
```

The path must be valid on the running operating system. Maximum length, naming rules, and permissions of the socket path depend on the platform; you should not assume the same length limit on every system.

## 4. Connection Model

The server creates a `ServerSocketChannel` of the UNIX protocol family, binds to a UDS address, and calls `accept()`. The client opens a `SocketChannel` of the same family and connects to that exact address.

```mermaid
flowchart TD
    A["Server: open ServerSocketChannel (UNIX)"] --> B["bind(socket path)"]
    B --> C["accept() wait for client"]
    D["Client: open SocketChannel (UNIX)"] --> E["connect(socket path)"]
    E --> F["Connection established"]
    C --> F
    F --> G["Both sides exchange bytes via ByteBuffer"]
    G --> H["Close channels"]
    H --> I["Server deletes application-created socket path"]
```

Both sides must use the same socket path. If the server binds to `/run/app/service.sock` while the client connects to `/tmp/service.sock`, they are pointing to two different addresses.

## 5. Writing a Server That Receives a Line of Data

The server example below:

- Takes the socket path from a command-line argument.
- Opens a `ServerSocketChannel` with `StandardProtocolFamily.UNIX`.
- Binds to the socket path and waits for one client.
- Reads up to a newline character, limiting the request to 4096 bytes.
- Sends an `ACK` response.
- Closes the channels and deletes the socket path after the server has bound successfully.

```java
import java.io.ByteArrayOutputStream;
import java.io.EOFException;
import java.io.IOException;
import java.net.StandardProtocolFamily;
import java.net.UnixDomainSocketAddress;
import java.nio.ByteBuffer;
import java.nio.channels.ServerSocketChannel;
import java.nio.channels.SocketChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public class UnixSocketServer {

    private static final int MAX_REQUEST_BYTES = 4096;

    public static void main(String[] args) throws IOException {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                    "Usage: UnixSocketServer <socket-path>"
            );
        }

        Path socketPath = Path.of(args[0]).toAbsolutePath();
        boolean bound = false;

        try {
            try (ServerSocketChannel server =
                         ServerSocketChannel.open(StandardProtocolFamily.UNIX)) {

                server.bind(UnixDomainSocketAddress.of(socketPath));
                bound = true;

                System.out.println("Listening on " + socketPath);

                try (SocketChannel peer = server.accept()) {
                    String request = readLine(peer);
                    System.out.println("Received: " + request);

                    ByteBuffer response = ByteBuffer.wrap(
                            "ACK\n".getBytes(StandardCharsets.UTF_8)
                    );

                    while (response.hasRemaining()) {
                        peer.write(response);
                    }
                }
            }
        } finally {
            // Only delete the path if this run bound successfully.
            if (bound) {
                Files.deleteIfExists(socketPath);
            }
        }
    }

    private static String readLine(SocketChannel peer) throws IOException {
        ByteArrayOutputStream request = new ByteArrayOutputStream();
        ByteBuffer chunk = ByteBuffer.allocate(256);
        boolean lineComplete = false;

        while (!lineComplete) {
            int count = peer.read(chunk);

            if (count == -1) {
                break;
            }

            if (count == 0) {
                continue;
            }

            chunk.flip();

            while (chunk.hasRemaining()) {
                byte value = chunk.get();

                if (value == (byte) '\n') {
                    lineComplete = true;
                    break;
                }

                if (request.size() >= MAX_REQUEST_BYTES) {
                    throw new IOException("Request line is too long");
                }

                request.write(value);
            }

            chunk.clear();
        }

        if (!lineComplete) {
            throw new EOFException("Client closed before sending a complete line");
        }

        return new String(request.toByteArray(), StandardCharsets.UTF_8);
    }
}
```

This is a demonstration server that handles one connection and then exits. Applications serving multiple clients typically place `accept()` in a loop and decide whether to process each connection sequentially or hand it off to a separate worker.

The server does not delete an old socket path before binding. If the path already exists, `bind` may fail. Handling stale paths is covered in the lifecycle management section; arbitrarily deleting a path in use by another server can destroy that process's endpoint.

## 6. Writing a Client That Connects and Sends Data

The client uses the same socket path as the server, sends a UTF-8 line, and reads the response until the server closes the connection.

```java
import java.io.IOException;
import java.net.StandardProtocolFamily;
import java.net.UnixDomainSocketAddress;
import java.nio.ByteBuffer;
import java.nio.channels.SocketChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;

public class UnixSocketClient {

    public static void main(String[] args) throws IOException {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                    "Usage: UnixSocketClient <socket-path>"
            );
        }

        Path socketPath = Path.of(args[0]).toAbsolutePath();
        UnixDomainSocketAddress address =
                UnixDomainSocketAddress.of(socketPath);

        try (SocketChannel channel =
                     SocketChannel.open(StandardProtocolFamily.UNIX)) {

            channel.connect(address);

            ByteBuffer request = ByteBuffer.wrap(
                    "ping\n".getBytes(StandardCharsets.UTF_8)
            );

            while (request.hasRemaining()) {
                channel.write(request);
            }

            ByteBuffer response = ByteBuffer.allocate(32);

            while (true) {
                int count = channel.read(response);

                if (count == -1 || !response.hasRemaining()) {
                    break;
                }
            }

            response.flip();
            System.out.print(StandardCharsets.UTF_8.decode(response));
        }
    }
}
```

The client writes until the buffer is completely consumed, because a single `write` is not guaranteed to write all the data. Similarly, the server reads in chunks and searches for a newline character to determine the message boundary.

## 7. Running the Server and Client

Use a dedicated runtime directory that both processes have permission to access. For example, on a POSIX system:

```bash
mkdir -p /tmp/uds-demo
```

Compile both classes using JDK 16 or later:

```bash
javac UnixSocketServer.java UnixSocketClient.java
```

Run the server in the first terminal:

```bash
java UnixSocketServer /tmp/uds-demo/service.sock
```

Run the client in the second terminal:

```bash
java UnixSocketClient /tmp/uds-demo/service.sock
```

The client receives:

```text
ACK
```

The server displays the received request:

```text
Listening on /tmp/uds-demo/service.sock
Received: ping
```

After processing the connection, the server closes the channel and deletes the socket path created by that run. The example uses a single request to focus on the connection API; in a real-world application, you need to define the protocol, timeouts, size limits, and how to handle multiple clients.

## 8. Why Is Framing Needed for Data?

A Unix-domain stream socket provides a byte stream. It does not guarantee that one `write` on the sender side corresponds to exactly one `read` on the receiver side.

For example, the client sends three times:

```java
channel.write(ByteBuffer.wrap("HEL".getBytes(StandardCharsets.UTF_8)));
channel.write(ByteBuffer.wrap("LO".getBytes(StandardCharsets.UTF_8)));
channel.write(ByteBuffer.wrap("\n".getBytes(StandardCharsets.UTF_8)));
```

The server may receive the data in one read, multiple reads, or chunks of different sizes. The application needs to specify message boundaries (message framing).

Some common approaches:

| Framing method | How it works | Suitable when |
| --- | --- | --- |
| Delimiter | Ends a message with a newline or chosen delimiter | Text data, line-based protocols |
| Length prefix | Sends the byte count first, then sends that exact number of payload bytes | Binary data or messages containing arbitrary delimiters |
| Closing the output stream | Client calls `shutdownOutput()` to signal it has finished sending | One-way exchanges or simple request-response |
| Self-describing format | Uses a parser for JSON, protobuf, or a format with its own framing | Defined application protocols |

You should not assume `read()` will return the entire request in one call. Nor should you assume `write()` always consumes the entire buffer. Even with blocking channels, you still need a write loop and read logic that continues until the full message is received.

## 9. Managing the Socket Path Lifecycle

UDS uses a socket path in the filesystem. The application must manage the path lifecycle alongside the server lifecycle.

Points to remember:

- The parent directory must exist and the server process must have permission to bind.
- When the path already exists, binding may fail.
- Closing `ServerSocketChannel` does not automatically guarantee deletion of the socket file on all operating systems.
- On common POSIX systems, the socket file usually remains after the server closes; the application needs to delete the path it owns.
- If the process terminates abruptly, the `finally` block may not run and a stale socket path may remain.

The server example in section 5 only calls `Files.deleteIfExists` after that specific run binds successfully. This avoids mistakenly deleting a path where binding failed because another endpoint already owns it.

### Safely Handling Stale Socket Paths

On restart, if an old path still exists:

1. Use a dedicated runtime directory for the application or instance.
2. Confirm that the old server process has stopped and that the path is indeed a socket managed by the application.
3. Only delete the old path when you are certain it will not disrupt another server.
4. Bind the new socket.
5. On normal shutdown, close the server and then delete the instance's socket path.

You should not always run `Files.deleteIfExists(socketPath)` before `bind` without verification. If an active server is using that path, unlinking it can prevent new clients from finding the endpoint even though the old server is still running.

For services with multiple instances, use a separate path per instance or an appropriate lock/ownership management mechanism.

## 10. Access Permissions and Security

A UDS path resides in the filesystem, so the permissions of the parent directory and socket file play an important role. On POSIX systems, access permissions are typically governed by owner, group, mode, and operating system policies.

Some principles:

- Place the socket in a runtime directory accessible only to authorized users or groups.
- Restrict write permissions on the parent directory so untrusted users cannot replace or spoof the path.
- Do not place a socket with broad access permissions in a shared directory if the endpoint controls a sensitive service.
- If client authentication by application identity is required, implement it additionally at the protocol or appropriate security layer.
- Do not log sensitive payloads merely for connection diagnostics.

Standard Java NIO provides the address and channel, while the exact way to set permissions depends on the operating system, filesystem, and runtime configuration. In a POSIX deployment, directory permissions can be configured using appropriate file attribute APIs; test the actual permissions after binding in the deployment environment.

UDS does not automatically encrypt payloads. Just because communication happens locally does not mean every process on the machine is trustworthy.

## 11. Non-Blocking and Selector Support

`SocketChannel` and `ServerSocketChannel` belong to NIO, so they can integrate into the non-blocking model and `Selector` on providers that support UDS.

For example, a channel can be switched to non-blocking mode:

```java
SocketChannel channel =
        SocketChannel.open(StandardProtocolFamily.UNIX);

channel.configureBlocking(false);
```

In non-blocking mode:

- `connect` may not complete immediately; you need to finish the connection according to the channel state.
- `read` may return 0 when no data is currently available.
- `write` may only write part of the buffer.
- `Selector` allows a single thread to monitor multiple channels without blocking on each connection.

When using non-blocking mode, you must manage connection state, remaining buffer contents, and interest operations such as connect, read, and write. You should not switch a channel to non-blocking mode and keep the blocking loop from the simple example above without changing the logic.

## 12. Platform and API Limitations

Java 16 brings UDS into the standard NIO API, but actual runtime capability still depends on the operating system and JDK provider.

Notes:

- The platform must support Unix-domain sockets and the provider must implement the UNIX protocol family.
- If unsupported, opening a channel may throw `UnsupportedOperationException`.
- Standard Java addresses use `UnixDomainSocketAddress` and `Path`; do not assume all OS-specific namespaces are represented the same way.
- Socket path length and naming rules depend on the operating system.
- Relative paths are resolved against the process's working directory; use absolute paths in service configuration.
- Both server and client must see the same socket path in their respective filesystem namespaces. Different containers or mount namespaces may not see the same endpoint even when running on the same host.

The standard Java 16 API focuses on stream sockets via `SocketChannel` and `ServerSocketChannel`. If you need specialized features such as passing file descriptors or retrieving peer credentials via native APIs, check platform capabilities and corresponding solutions; do not assume the standard NIO API provides every Unix socket extension.

With UDS channels, use `read`, `write`, `connect`, and `bind` directly. Do not assume all operations of traditional `java.net.Socket` are available via the UNIX channel's `socket()` method; some socket wrapper operations are not supported for this channel type.

## 13. Handling Common Errors

| Situation | Possible cause | Resolution |
| --- | --- | --- |
| `UnsupportedOperationException` when opening a channel | OS or provider does not support the UNIX protocol family | Check the JDK, OS, and actual runtime environment |
| Bind fails | Socket path already exists, invalid parent directory, or insufficient permissions | Check path, ownership, and stale sockets using a safe procedure |
| Client cannot connect | Server has not bound yet, wrong path, or access denied | Verify the server is running and both sides use the same path |
| `AccessDeniedException` or I/O error | Directory/socket permissions or system policy forbids access | Check owner, group, mode, and parent directory permissions |
| Client reads EOF early | Server closed the connection or protocol did not complete | Check framing, shutdown order, and server-side error handling |
| Data split across multiple reads | Stream does not preserve write boundaries | Read using a delimiter or length prefix |
| Server restarts but bind fails | Stale socket path from a previous run | Verify ownership and clean up the old path safely |

Do not merely catch `IOException` and ignore it. Log sufficient information about the operation and socket path (if the path is not sensitive), while preserving the cause for diagnostics. Avoid logging secret payloads.

## 14. Testing Applications Using Unix-Domain Sockets

IPC testing should verify both communication and resource lifecycle.

Some useful test scenarios:

- Server binds successfully to a path in a dedicated test directory.
- Client connects to the right path and receives the expected response.
- Client using a wrong path or connecting while the server is not running fails in a controlled manner.
- Server closes the channel and cleans up the path upon normal shutdown.
- An existing path is handled without accidentally deleting another process's endpoint.
- Data exceeding protocol limits is rejected.
- Data sent in multiple chunks is still reassembled according to the framing correctly.

Create a separate temporary directory for each test, avoiding a shared fixed socket path across tests running in parallel. Clean up the directory after closing the server/client and only delete resources owned by the test.

Example test verifying an address created from a path:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.net.UnixDomainSocketAddress;
import java.nio.file.Path;

import org.junit.jupiter.api.Test;

class UnixDomainSocketAddressTest {

    @Test
    void createsAddressFromPath() {
        Path path = Path.of("/tmp/uds-test.sock");

        UnixDomainSocketAddress address =
                UnixDomainSocketAddress.of(path);

        assertEquals(path, address.getPath());
    }
}
```

This is a small test for the address API. Server-client integration tests need to run on a platform that supports the UNIX protocol family and should use a temporary directory allocated specifically for the test.

## 15. When to Choose UDS vs. When to Choose TCP?

| Requirement | Suitable choice |
| --- | --- |
| Two processes on the same host, internal endpoint | Unix-domain socket |
| Client may run on a different machine | TCP or network protocol |
| Need to integrate with a local service that already exposes a socket path | Unix-domain socket |
| Need IP addresses, ports, and familiar network infrastructure | TCP |
| Want endpoint access permissions tied to the filesystem | Unix-domain socket, combined with permission checks |
| Need consistent deployment across heterogeneous OSes | TCP is often more predictable |
| Uncertain whether the workload benefits in performance | Benchmark UDS and TCP loopback |

UDS is especially useful for daemons and local services, but take containers, filesystem permissions, socket path management, and OS support into account in your deployment architecture.

## 16. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Treating UDS like a TCP connection with a port | Wrong addressing model and API usage | Use `UnixDomainSocketAddress` and the UNIX protocol family |
| Assuming one read receives the whole request | Data is truncated or parsed incorrectly | Design framing and read until the message is complete |
| Assuming one write sends the entire buffer | The tail of the message may not be sent | Loop until `hasRemaining()` is false |
| Unconditionally deleting the socket path before binding | May destroy the endpoint of an active server | Verify stale path and ownership before deleting |
| Not cleaning up the socket file after shutdown | Subsequent runs may fail to bind | Delete the application-owned path after closing the server |
| Placing the socket in a shared directory with broad permissions | Unintended processes may connect or replace the path | Use a runtime directory with restricted permissions |
| Assuming UDS automatically authenticates or encrypts | May leave an internal endpoint overly exposed | Control permissions and authenticate at the application layer when needed |
| Assuming every OS supports it | Application fails when deployed to another platform | Check support and have a TCP alternative when needed |
| Assuming the socket path is the same in every container | Client cannot find the endpoint | Share the appropriate mount/namespace or configure the path accordingly |
| Estimating performance by guessing | Choosing the wrong transport for the workload | Benchmark with actual load and deployment configuration |

## 17. Self-Practice Exercises

### Exercise 1: Choosing an Address

A local server listens at `/run/reporting/report.sock`. Which Java API represents this address?

**Reference answer:**

```java
UnixDomainSocketAddress address =
        UnixDomainSocketAddress.of(
                Path.of("/run/reporting/report.sock")
        );
```

### Exercise 2: Choosing the Channel Family

Write the statements to open a server channel and a client channel for a Unix-domain socket.

**Reference answer:**

```java
ServerSocketChannel server =
        ServerSocketChannel.open(StandardProtocolFamily.UNIX);

SocketChannel client =
        SocketChannel.open(StandardProtocolFamily.UNIX);
```

In a real application, place the channels inside try-with-resources to close resources properly.

### Exercise 3: Why Is Framing Required?

A client calls `write` three times for three parts of a single message. How might the server receive them?

**Answer:** The server might receive everything in one read or in multiple chunks of varying sizes. Stream sockets do not preserve boundaries between write calls. Use a delimiter, length prefix, or another framing rule.

### Exercise 4: Socket Path Remains After Server Closes

A server closed its channel, but on the next startup `bind` fails because the old path still exists. How should this be handled?

**Answer:** Verify that the old server has stopped and that the path belongs to the application before deleting it. Use a dedicated runtime directory, only clean up stale paths with clear ownership, and delete the path created by the current run after normal shutdown.

### Exercise 5: Choosing UDS or TCP

An application has a worker running in a container on a different host that needs to call a service. Should UDS be used?

**Answer:** No, UDS only connects through the operating system's local namespace. For different hosts, use TCP or a network protocol. If containers are on the same host and share a socket path via an appropriate volume/mount, UDS can be an option for local IPC.

## Key Takeaways

Java 16 finalized Unix-domain sockets in NIO via `StandardProtocolFamily.UNIX`, `UnixDomainSocketAddress`, `ServerSocketChannel`, and `SocketChannel`. UDS uses a socket path to connect processes on the same host, making it suitable for daemons and local IPC. Stream sockets do not preserve message boundaries, so applications must define their own framing and handle partial reads and writes. Manage socket paths, filesystem permissions, stale endpoints, and channel lifecycles carefully. UDS does not automatically encrypt or authenticate payloads; if application-level protection is needed, add appropriate mechanisms. Choose UDS or TCP based on deployment scope, platform support, and actual benchmarks.

## References

- [JEP 380 — Unix-Domain Socket Channels](https://openjdk.org/jeps/380).
- [Java API — StandardProtocolFamily](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/StandardProtocolFamily.html).
- [Java API — UnixDomainSocketAddress](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/UnixDomainSocketAddress.html).
- [Java API — ServerSocketChannel](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/channels/ServerSocketChannel.html).
- [Java API — SocketChannel](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/channels/SocketChannel.html).
- [Java API — Selector](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/channels/Selector.html).
