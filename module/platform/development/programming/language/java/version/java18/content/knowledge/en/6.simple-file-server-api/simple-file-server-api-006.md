# Using Port 0 and Reading the Actual Address to Avoid Test Conflicts

> **Chapter:** SimpleFileServer API  
> **Learning module:** `JAVA_VERSION_JAVA18` — focusing on `SimpleFileServer` added in Java 18 and how to use foundational networking APIs still applicable on modern JDKs.  
> **Goal:** Use port `0` so the OS assigns an available port, retrieve the actual port from `HttpServer.getAddress()`, build client URLs, and manage the server lifecycle in automated tests.

## 1. Why shouldn't tests hard-code a port?

A simple example typically binds to a fixed port:

```java
InetSocketAddress address = new InetSocketAddress(
        InetAddress.getLoopbackAddress(), 8080);
HttpServer server = SimpleFileServer.createFileServer(
        address, rootDirectory, OutputLevel.INFO);
server.start();
```

This is easy to understand when running manually, but it creates an environment dependency in tests:

- Port `8080` may already be in use by another application.
- Multiple tests running in parallel may try to bind the same port simultaneously.
- A previously unstopped process may still hold the port.
- CI runners, developer machines, and containers may have different background services.

When the port is already occupied or cannot be bound, creating the server can fail with an I/O error (wrapped in `UncheckedIOException` by `SimpleFileServer`'s factory). The test outcome then depends on machine state, even when the request-handling code has no bugs.

The right solution for test servers is passing **port `0`** to `InetSocketAddress`. This asks the operating system to select an available port when the socket binds. After the factory creates the server, read the assigned port via `server.getAddress().getPort()`.

## 2. What does port 0 mean?

In Java's socket API, valid ports range from `0` to `65535`. Specifically, **port `0` at bind time** has a special meaning: the application asks the operating system to choose an available port itself. The server is then bound to the actual port assigned by the OS.

```java
InetAddress loopback = InetAddress.getLoopbackAddress();
InetSocketAddress address = new InetSocketAddress(loopback, 0);

HttpServer server = SimpleFileServer.createFileServer(
        address, rootDirectory, OutputLevel.NONE);

int actualPort = server.getAddress().getPort();
System.out.println("Actual port: " + actualPort);
```

Do not think the server continues listening on port `0`. The number `0` is only an allocation request during the bind step. The **actual port** has a non-zero value and must be retrieved from the bound address.

### When to read the actual port

With `SimpleFileServer.createFileServer(addr, rootDirectory, outputLevel)`, the factory creates and binds the server, registers the `/` context, and returns an **unstarted `HttpServer`**. Thus, you can read the address right after calling the factory, even before `server.start()`:

```java
HttpServer server = SimpleFileServer.createFileServer(
        address, root, OutputLevel.NONE);

InetSocketAddress boundAddress = server.getAddress();
int actualPort = boundAddress.getPort(); // Already the OS-assigned port.

server.start(); // Only after this step does the server begin serving HTTP.
```

This highlights the important difference between **bind** and **start**:

1. The factory binds the socket to an address and port.
2. `getAddress()` reports the socket address to which the server is bound.
3. `start()` initiates accepting and processing HTTP exchanges.

If you forget `start()`, having received an actual port does not mean clients can use the file server yet.

## 3. Combining loopback with port 0

When testing only on the current machine, combine port `0` with an explicit loopback address:

```java
InetSocketAddress address = new InetSocketAddress(
        InetAddress.getLoopbackAddress(), 0);
```

Do not shorten this to:

```java
new InetSocketAddress(0);
```

The port-only constructor creates a **wildcard/any-local** address. It can cause the server to listen on all suitable local network interfaces. Port `0` only resolves port number conflicts; it does **not** restrict network access scope. Choose loopback when local-only access is required.

`InetAddress.getLoopbackAddress()` can return an IPv4 loopback or an IPv6 loopback. If you construct a URL from the bound address, enclose IPv6 addresses in square brackets:

| Bound address | Host in URL |
| --- | --- |
| IPv4 loopback `127.0.0.1` | `127.0.0.1` |
| IPv6 loopback `::1` | `[::1]` |

Example URLs:

```text
http://127.0.0.1:54321/hello.txt
http://[::1]:54321/hello.txt
```

In the examples, `54321` is only an illustrative number; do not hard-code this value. Use the port and address reported by the server.

## 4. Complete example: starting a file server on an OS-assigned port

The following example creates a temporary directory, writes a test file, creates a file server on loopback with port `0`, reads the actual port, and sends an HTTP request using `java.net.http.HttpClient`. Finally, it always stops the server and deletes the temporary directory.

Save as `EphemeralPortFileServerTest.java`:

```java
import com.sun.net.httpserver.HttpServer;
import com.sun.net.httpserver.SimpleFileServer;
import com.sun.net.httpserver.SimpleFileServer.OutputLevel;

import java.io.IOException;
import java.net.Inet6Address;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Comparator;

public class EphemeralPortFileServerTest {
    public static void main(String[] args) throws IOException, InterruptedException {
        Path root = Files.createTempDirectory("simple-file-server-")
                .toAbsolutePath().normalize();
        Files.writeString(root.resolve("hello.txt"), "Hello from test",
                StandardCharsets.UTF_8);

        InetAddress loopback = InetAddress.getLoopbackAddress();
        InetSocketAddress requestedAddress =
                new InetSocketAddress(loopback, 0);
        HttpServer server = null;

        try {
            // Factory binds the socket upon creation; server is not started yet.
            server = SimpleFileServer.createFileServer(
                    requestedAddress, root, OutputLevel.NONE);

            // Read the address and port assigned by the OS.
            InetSocketAddress bound = server.getAddress();
            InetAddress boundIp = bound.getAddress();
            int actualPort = bound.getPort();

            if (actualPort == 0 || boundIp == null
                    || !boundIp.isLoopbackAddress()) {
                throw new IllegalStateException(
                        "Unexpected bind address: " + bound);
            }

            // start() begins accepting requests.
            server.start();

            // Build syntactically valid host for IPv4 or IPv6.
            String host = boundIp.getHostAddress();
            if (boundIp instanceof Inet6Address) {
                host = "[" + host + "]";
            }
            URI uri = URI.create(
                    "http://" + host + ":" + actualPort + "/hello.txt");

            HttpRequest request = HttpRequest.newBuilder(uri)
                    .GET()
                    .build();
            HttpResponse<String> response = HttpClient.newHttpClient().send(
                    request,
                    HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

            if (response.statusCode() != 200
                    || !response.body().equals("Hello from test")) {
                throw new AssertionError(
                        "Unexpected HTTP response: " + response.statusCode()
                                + ", body=" + response.body());
            }

            System.out.println("Bound address: " + bound);
            System.out.println("Test URL: " + uri);
            System.out.println("HTTP " + response.statusCode()
                    + " - " + response.body());
        } finally {
            // Release socket before deleting data on disk.
            if (server != null) {
                server.stop(0);
            }
            try (var paths = Files.walk(root)) {
                for (Path path : paths.sorted(Comparator.reverseOrder()).toList()) {
                    Files.deleteIfExists(path);
                }
            }
        }
    }
}
```

Compile and run on JDK 18 or later:

```bash
javac EphemeralPortFileServerTest.java
java EphemeralPortFileServerTest
```

Output looks like:

```text
Bound address: localhost/127.0.0.1:54321
Test URL: http://127.0.0.1:54321/hello.txt
HTTP 200 - Hello from test
```

The address and port in the output depend on the OS and are not fixed. If the JDK selects IPv6, the URL will look like `http://[...]:<port>/hello.txt`. The example verifies three things at once:

- `actualPort != 0`: the OS assigned a concrete port.
- `boundIp.isLoopbackAddress()`: the server is restricted to loopback.
- The HTTP response has status `200` and the right body: the server actually serves content.

## 5. Why is probing for a free port beforehand unsafe?

Some older tests try to find a free port by opening a temporary socket:

```java
// Anti-pattern: demonstrates an approach with a race condition.
int port;
try (java.net.ServerSocket probe = new java.net.ServerSocket(0)) {
    port = probe.getLocalPort();
}

// After probe closes, another process can claim the port
// before HttpServer binds to the retrieved port.
HttpServer server = SimpleFileServer.createFileServer(
        new InetSocketAddress(InetAddress.getLoopbackAddress(), port),
        root, OutputLevel.NONE);
```

The problem lies in the window between **closing the probe socket** and **binding the real server**:

1. Test A opens a temporary socket; the OS assigns port `54321`.
2. Test A reads the port and closes the temporary socket.
3. Another process can bind `54321`.
4. Test A creates the HTTP server with port `54321` and fails to bind.

This is a form of **time-of-check to time-of-use (TOCTOU)**. Probing tells you the port was free at the moment of the check, but does not preserve ownership after the probe socket closes.

With `SimpleFileServer`, the direct approach is to let the server itself bind with port `0`, then read `server.getAddress().getPort()`. The real socket already claims the assigned port and holds it for the lifetime of the server. There is no gap between a probe socket and the server socket under test.

## 6. Using port 0 in parallel tests

Suppose multiple tests each need a file server:

| Test | Fixed port | Port `0` |
| --- | --- | --- |
| Test A | Tries to bind `8080` | OS assigns port A |
| Test B | Also tries to bind `8080`, may fail | OS assigns a different port B while A is still bound |
| Test C | May conflict with A/B or another service | OS continues assigning an available port |

While each server holds its socket, binds to the same loopback address cannot simultaneously occupy the same IP/port pair. Thus port `0` works very well for parallel tests, repeated runs, and CI environments.

Rules for reliable tests:

1. **Create the real server with port 0** instead of probing a port and closing the socket.
2. Read the port via `server.getAddress().getPort()` after the factory and before or after `start()`; do not store an illustrative port in test config.
3. Call `server.start()` before sending requests.
4. Use the host matching the IP family of the bound address; with IPv6, use square brackets in URLs.
5. Always call `server.stop(delay)` in `finally` or a teardown hook to release the socket, even when assertions fail.
6. Clean up temporary directories after the server stops so tests do not leave stale files behind.

Port `0` does not eliminate every system error: the OS can still run out of resources/ephemeral ports, or a bind operation can still be rejected. If the factory throws `UncheckedIOException`, inspect the root cause. However, port `0` eliminates most collisions caused by multiple tests picking the same fixed port number.

### Minimal teardown snippet

If the test framework manages temporary directories itself, the key part remains stopping the server:

```java
HttpServer server = SimpleFileServer.createFileServer(
        new InetSocketAddress(InetAddress.getLoopbackAddress(), 0),
        root, OutputLevel.NONE);
try {
    int port = server.getAddress().getPort();
    server.start();
    // Send requests and assert here.
} finally {
    server.stop(0);
}
```

In JUnit or similar frameworks, place server creation in setup and `server.stop(0)` in teardown/`@AfterEach`. If the test uses a temporary directory, let the framework manage the directory lifecycle, but ensure the server has stopped before the framework deletes its contents.

## 7. Common errors when using port 0

| Symptom | Cause | How to fix |
| --- | --- | --- |
| Constructed URL still contains `:0` | Used the initial requested port instead of the bound address. | Read `server.getAddress().getPort()`. |
| Server creates fine but client cannot connect | Forgot `server.start()`, or client uses wrong host/port. | Call start; use the loopback host and actual port. |
| Used `0.0.0.0` or `::` as URL host | Confused wildcard bind address with client target address. | Use loopback or a specific IP as the client host. |
| IPv4 client cannot reach a server bound only to IPv6 loopback | Mismatched address families. | Use an IPv6 host with square brackets or bind IPv4 loopback. |
| Test still fails with bind error | Exhausted resources, bind permissions, or socket environment error. | Inspect the cause of `UncheckedIOException`; port 0 does not guarantee every bind succeeds. |
| Port remains occupied after test | Server not stopped in failure/assertion branch. | Put `server.stop(0)` in `finally`/teardown. |
| Port changes on every run | This is the expected behavior of port 0. | Do not assert a specific port number; check only that port is non-zero and requests succeed. |

## 8. Limitations to remember

- **Port 0 is not a fixed service port:** suitable for tests and ephemeral servers; if external clients must know the port ahead of time, use a fixed port configuration suited to the deployment environment.
- **Port 0 does not restrict the network address:** always choose loopback if local-only is needed. A random port is not a security mechanism.
- **Port 0 does not start the server automatically:** you must still call `start()` after creating and configuring it.
- **Do not assume a specific port or port range:** the OS manages allocation. Use only the value read back from the server.
- **The server must be stopped:** the port is released only when the server socket closes. Use `stop(delay)` in `finally` or a teardown hook.
- **`SimpleFileServer` still serves the chosen directory's contents:** use a dedicated test directory and do not point to sensitive data. This is a testing/development/debugging tool, not a full production web server.

## 9. Self-check questions

1. When passing port `0` to `InetSocketAddress`, what is the operating system being asked to do?
2. Why can `server.getAddress().getPort()` be read right after `createFileServer(...)` without calling `start()` yet?
3. Why must a client URL never contain port `0`?
4. What is the difference between `new InetSocketAddress(0)` and `new InetSocketAddress(InetAddress.getLoopbackAddress(), 0)`?
5. Why does creating `ServerSocket(0)`, reading the port, closing the socket, and then binding the HTTP server to that port still suffer from a race condition?
6. Why can multiple parallel tests use port 0 without configuring a separate fixed port for each test?
7. If the server binds IPv6 loopback, how must the host be written in an HTTP URL?
8. Why must `server.stop(0)` be called in `finally`, even when a test assertion fails?

**Hands-on exercise:** run `EphemeralPortFileServerTest` several times in a row and observe the changing port. Then run two instances simultaneously, verify each gets its own port, requests return the right content, and both release their sockets on stop. Finally, replace loopback with wildcard to observe the difference in `getAddress()`; restore loopback afterward.

## Official references

- [Oracle JDK 27 — `InetSocketAddress`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/net/InetSocketAddress.html): constructors, port range, and representation of the requested port.
- [Oracle JDK 27 — `HttpServer`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpServer.html): `getAddress()`, bind, `start()`, `stop(delay)`.
- [Oracle JDK 27 — `SimpleFileServer`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.httpserver/com/sun/net/httpserver/SimpleFileServer.html): factory creating the file server, bind address, and unstarted state.
- [Oracle JDK 27 — `InetAddress`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/net/InetAddress.html): loopback, any-local, IPv4/IPv6 addresses.
- [Oracle JDK 27 — `HttpClient`](https://docs.oracle.com/en/java/javase/27/docs/api/java.net.http/java/net/http/HttpClient.html): sending HTTP requests in the integration test example.
