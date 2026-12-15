# `stop(delay)`: Controlled Server Shutdown and Resource Cleanup After Tests Finish

> **Chapter:** SimpleFileServer API  
> **Learning module:** JAVA_VERSION_JAVA18 — SimpleFileServer was added in Java 18; HttpServer lifecycle, exchange handling, and test resource cleanup still apply on modern JDKs.  
> **Goal:** Understand precisely what `HttpServer.stop(delay)` waits for, choose an appropriate delay, distinguish stopping the server from shutting down an `ExecutorService`, and ensure temporary directories/files are deleted after exchanges finish.

## 1. Why must HttpServer be stopped in a controlled manner?

An integration test may start a local HttpServer, register a file handler, send HTTP requests, and assert status codes and response bodies. Once assertions finish, the test must stop the server and free resources. Leaving a server or thread pool behind when a test method returns can leave background threads running, ports occupied, or temporary files locked from deletion.

A typical test lifecycle:

~~~text
Create temporary directory/files
        |
        v
Create and configure HttpServer
        |
        v
Register context / handler / filter
        |
        v
server.start()
        |
        v
Send HTTP requests and assert responses
        |
        v
server.stop(delay)
        |
        v
Shut down test-owned ExecutorService
        |
        v
Delete temporary directory and files
~~~

`HttpServer.stop(int delay)` stops accepting requests and waits up to a bounded period for active exchanges. This API belongs to the `jdk.httpserver` module, existed prior to Java 18, and continues to work on modern JDKs.

## 2. Exact contract of `stop(delay)`

Signature:

~~~java
public abstract void stop(int delay)
~~~

The `delay` parameter is the number of seconds to wait for active exchanges to finish. When called, the server proceeds in order:

1. Closes the listening socket and stops accepting new exchanges.
2. Waits for current exchanges to complete or until `delay` seconds elapse — whichever occurs first.
3. Closes any remaining open TCP connections.
4. Returns control to the caller.

| `delay` value | Behavior |
| --- | --- |
| Positive integer | Waits for current exchanges to finish, up to roughly the specified number of seconds. |
| `0` | Returns immediately without waiting for handlers to finish. Open TCP connections are closed. |
| Negative number | Throws `IllegalArgumentException`. |

The wait duration is measured in **seconds**, not milliseconds. The API does not accept a `Duration`.

Important point: `stop(delay)` does not guarantee every handler always finishes. If handlers finish before the timeout, the server can return early. If the timeout expires while an exchange is still open, the server closes open connections and returns. Clients may experience an interrupted response or an I/O error.

Once stopped, an `HttpServer` cannot be restarted. To run another test, create a fresh server instance.

## 3. Graceful stop vs. immediate stop

### 3.1. Stopping with a wait timeout

~~~java
server.stop(3);
~~~

The server stops accepting new requests and allows up to roughly three seconds for current exchanges to finish. If handlers finish after 200 ms, the caller does not wait the full three seconds. If a handler is still running when time expires, that exchange's connection can be closed.

This is commonly used in `finally` for integration tests with short handlers when responses must finish before deleting temporary directories.

### 3.2. Stopping immediately

~~~java
server.stop(0);
~~~

`stop(0)` does not wait for handlers to complete. Use this when tests need to exit quickly and can tolerate active exchanges being cut off. Do not use it if the test expects in-flight request responses to be fully written right before stopping.

### 3.3. Choosing delay based on processing time

| Handler type | How to choose delay |
| --- | --- |
| File handler reading small files in a temp directory | A short wait, e.g., 1–2 seconds, is usually enough for local tests. |
| Handler returning small JSON/text | Choose based on the test's maximum expected processing time. |
| Streaming handler or large responses | Choose based on stream completion time; if not testing streaming, close/bound the test before stopping. |
| Handler calling external services | Set timeouts on outbound I/O; do not rely on stop delay as a substitute for timeouts. |
| Handler that may hang | Fix the handler or use separate timeouts/cancellation; increasing delay indefinitely will not solve the root cause. |

Values like 1–2 seconds are merely suggestions for local examples, not universal production settings. Actual timings depend on workload, OS, and handlers.

## 4. `stop(delay)` is not `ExecutorService` shutdown

These two operations manage different resources:

| Operation | Manages | Effect |
| --- | --- | --- |
| `server.stop(delay)` | HttpServer, listening socket, and TCP connections | Stops accepting new exchanges, waits for current exchanges up to `delay`, then closes remaining connections. |
| `executor.shutdown()` | Application-owned `ExecutorService` | Stops accepting new tasks, lets already-submitted tasks finish. |
| `executor.shutdownNow()` | Application-owned `ExecutorService` | Attempts to interrupt running tasks and returns unstarted tasks. |
| `executor.awaitTermination(...)` | Application-owned `ExecutorService` | Waits for executor termination within a timeout. |

`stop(delay)` does not replace `ExecutorService.shutdown()`. If a test creates a thread pool and passes it via `server.setExecutor(executor)`, the test must still manage that pool.

Typical order:

~~~text
server.stop(delay)
        |
        v
executor.shutdown()
        |
        v
executor.awaitTermination(timeout)
        |
        +---- finished ----> delete temp files
        |
        +---- timed out ---> executor.shutdownNow()
                                  |
                                  v
                             wait briefly with limit
~~~

Do not shut down the executor before the server. While the server is still accepting requests, it may need to submit new tasks to the executor. If the executor is already rejecting tasks, new exchanges may not be handled properly.

If using the default executor (because `setExecutor` was not called), the test owns no specific `ExecutorService` to shut down. Shut down only executors the test created or was explicitly assigned to manage; never arbitrarily stop a shared executor belonging to another component.

## 5. Handlers still running after stop delay expires

`stop(delay)` limits how long the server waits for exchanges—it is not a general-purpose interrupt mechanism for every handler. When `delay` expires, the server closes remaining open TCP connections. The API does not promise that running handler code immediately halts at that instant.

If handlers run on an application-managed `ExecutorService`:

- After `server.stop(delay)` returns, call `executor.shutdown()` to stop accepting new tasks.
- Use `awaitTermination(...)` to wait for submitted tasks to finish.
- If that times out, `shutdownNow()` requests interruption of running tasks.
- Handlers must cooperate with interrupts and configure timeouts on I/O operations.

If a handler ignores interrupts or blocks in operations without timeouts, the executor may fail to terminate on schedule. No single call to `stop(delay)` can guarantee safe termination of arbitrary running Java code.

**Never call `server.stop(delay)` from inside the handler of an exchange that the server is waiting to complete.** If a handler calls stop, the method can wait for that very exchange until the delay expires and then close the connection; the handler can proceed only after stop returns. Have the coordinating/test thread call stop once test conditions are met.

## 6. Using try/finally so cleanup always runs

Tests must clean up resources even when requests fail or assertions throw. Basic pattern:

~~~java
HttpServer server = HttpServer.create(address, 0);
boolean started = false;

try {
    server.createContext("/", handler);
    server.start();
    started = true;

    // Send requests and assert responses.
} finally {
    if (started) {
        server.stop(2);
    }
}
~~~

`finally` runs when:

- Requests succeed.
- The client throws `IOException`.
- An assertion throws `AssertionError`.
- Any operation in the test body throws an exception.

If the server never started successfully, there is no need to call stop in this example. If it did start, call stop before deleting the root directory so the file handler is no longer reading files during cleanup.

When the test also owns an executor and temporary directory, use nested `finally` blocks so a failure in one cleanup step does not skip later steps:

~~~java
finally {
    try {
        if (started) {
            server.stop(2);
        }
    } finally {
        try {
            if (executor != null) {
                shutdownExecutor(executor);
            }
        } finally {
            deleteTree(root);
        }
    }
}
~~~

In real applications, record cleanup exceptions so they do not mask the original test failure. The purpose of nesting is to still attempt releasing the executor and temporary files if an earlier cleanup step fails.

## 7. Choosing port and temp directory for independent tests

### 7.1. Using port 0

~~~java
HttpServer server = HttpServer.create(
        new InetSocketAddress(InetAddress.getLoopbackAddress(), 0),
        0);
~~~

Port `0` asks the operating system to allocate an available port. After binding, read the actual port via:

~~~java
int port = server.getAddress().getPort();
~~~

Do not hard-code ports like `8080` in tests. Two parallel tests could collide on the same port; port `0` gives each server its own address.

Bind to loopback if the test runs only on the current machine. This avoids exposing demo servers on other network interfaces.

### 7.2. Creating a separate root per test

~~~java
Path root = Files.createTempDirectory("simple-file-server-test-");
~~~

Each test has its own directory and never reads or overwrites another test's files. After the server stops and the executor finishes, delete the directory tree:

~~~java
static void deleteTree(Path root) throws IOException {
    if (!Files.exists(root)) {
        return;
    }
    try (var paths = Files.walk(root)) {
        for (Path path : paths
                .sorted(Comparator.reverseOrder()).toList()) {
            Files.deleteIfExists(path);
        }
    }
}
~~~

Sort paths in reverse order to delete child files before deleting parent directories. On Windows, deleting an open file can fail; hence you must stop the server and wait for handlers/executors to finish before deleting.

## 8. Complete example: testing file handler with controlled cleanup

The following example creates a local file server, uses a test-owned fixed thread pool, sends a request with `HttpClient`, verifies the response, and then stops the server, shuts down the executor, and deletes the temp directory.

Save as `StopServerAfterTest.java`:

~~~java
import com.sun.net.httpserver.HttpServer;
import com.sun.net.httpserver.SimpleFileServer;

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
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

public class StopServerAfterTest {
    private static URI uri(InetSocketAddress address, String path) {
        InetAddress ip = address.getAddress();
        String host = ip.getHostAddress();
        if (ip instanceof Inet6Address) {
            host = "[" + host + "]";
        }
        return URI.create(
                "http://" + host + ":" + address.getPort() + path);
    }

    private static void shutdownExecutor(ExecutorService executor) {
        executor.shutdown();
        try {
            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                executor.shutdownNow();
                if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                    System.err.println("Executor did not terminate after timeout");
                }
            }
        } catch (InterruptedException e) {
            executor.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }

    private static void deleteTree(Path root) throws IOException {
        if (!Files.exists(root)) {
            return;
        }
        try (var paths = Files.walk(root)) {
            for (Path path : paths
                    .sorted(Comparator.reverseOrder()).toList()) {
                Files.deleteIfExists(path);
            }
        }
    }

    public static void main(String[] args) throws Exception {
        Path root = Files.createTempDirectory("simple-file-server-test-");
        ExecutorService executor = null;
        HttpServer server = null;
        boolean started = false;

        try {
            Files.writeString(
                    root.resolve("hello.txt"),
                    "Hello from a temporary root",
                    StandardCharsets.UTF_8);

            executor = Executors.newFixedThreadPool(2);
            server = HttpServer.create(
                    new InetSocketAddress(InetAddress.getLoopbackAddress(), 0),
                    0);

            server.setExecutor(executor);
            server.createContext(
                    "/", SimpleFileServer.createFileHandler(root));
            server.start();
            started = true;

            URI fileUri = uri(server.getAddress(), "/hello.txt");
            HttpResponse<String> response = HttpClient.newHttpClient().send(
                    HttpRequest.newBuilder(fileUri).GET().build(),
                    HttpResponse.BodyHandlers.ofString(
                            StandardCharsets.UTF_8));

            if (response.statusCode() != 200) {
                throw new AssertionError(
                        "Expected 200 but got " + response.statusCode());
            }
            if (!response.body().equals("Hello from a temporary root")) {
                throw new AssertionError("Unexpected response body");
            }

            System.out.println("URL: " + fileUri);
            System.out.println("HTTP " + response.statusCode());
            System.out.println(response.body());
        } finally {
            try {
                if (started) {
                    // Wait up to two seconds for active exchanges to finish.
                    server.stop(2);
                }
            } finally {
                try {
                    if (executor != null) {
                        shutdownExecutor(executor);
                    }
                } finally {
                    // Delete files only after server and workers have stopped.
                    deleteTree(root);
                }
            }
        }
    }
}
~~~

Compile and run with JDK 18 or later:

~~~bash
javac StopServerAfterTest.java
java StopServerAfterTest
~~~

Output looks like:

~~~text
URL: http://127.0.0.1:54321/hello.txt
HTTP 200
Hello from a temporary root
~~~

The actual port varies per run. If the system picks IPv6 loopback, the `uri(...)` helper places the address in square brackets.

## 9. Intentionally testing delay

You can verify the difference between waiting stop and immediate stop using a handler with a deterministic processing duration. For instance, a handler sleeping for a short bounded interval:

~~~java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpHandler;

import java.io.IOException;
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;

HttpHandler slowHandler = exchange -> {
    try {
        Thread.sleep(800);
        byte[] body = "done".getBytes(StandardCharsets.UTF_8);
        exchange.sendResponseHeaders(200, body.length);
        try (OutputStream out = exchange.getResponseBody()) {
            out.write(body);
        }
    } catch (InterruptedException e) {
        Thread.currentThread().interrupt();
        throw new IOException("Handler interrupted", e);
    }
};
~~~

If a test sends a request to this handler and calls `server.stop(2)` from the coordinating thread, the two-second wait is enough for an 800 ms handler to finish under normal test conditions. If `server.stop(0)` is called right after sending an asynchronous request, the connection can close before the response finishes.

Do not rely on `Thread.sleep()` to measure exact stop timings in reliable tests. OS scheduling and machine load cause timing variance. Use `CountDownLatch`, `Future`, or synchronization conditions to observe when a handler enters and exits the tested section.

The example above merely illustrates a bounded-duration handler. Real handlers should set I/O timeouts and never rely on `stop` delay to interrupt them.

## 10. Common errors

| Symptom | Cause | How to fix |
| --- | --- | --- |
| Test finishes yet JVM does not exit | Test-created `ExecutorService` still has live workers. | Stop server, shut down executor, and await termination. |
| Subsequent test cannot bind port | Previous server not stopped, or test hard-codes a shared port. | Use port `0` and clean up in `finally`. |
| In-flight response gets truncated | `stop(0)` called or delay expired before exchange finished. | Pick a delay sufficient for the handler/test and finish reading response before stop. |
| Temp file cannot be deleted on Windows | File handler or worker still holds the file open. | Stop server, wait for executor to terminate, then delete root. |
| Handler keeps running after stop | `stop` closes connections but does not guarantee halting handler code. | Shut down executor with timeout; design handlers to honor interrupts and I/O timeouts. |
| Calling `stop` from inside handler delays response | `stop` waits for active exchanges, including the calling exchange. | Call `stop` from the coordinating thread after handler/test completes. |
| Calling `stop` with negative delay | Invalid parameter. | Pass only a non-negative number of seconds. |
| Trying to start a stopped server again | A stopped `HttpServer` cannot be reused. | Create a new instance for the next test/lifecycle. |
| Shutting down a shared executor too early | Executor is still used by other servers/components. | Shut down only where lifecycle ownership belongs, or after all consumers finish. |
| Using a huge delay to mask a hung handler | Handler lacks timeouts or never finishes. | Fix the handler, add timeouts and cooperative cancellation. |

## 11. Cleanup checklist for integration tests

Before finishing a test, check the sequence:

1. Client response body has been completely read if the test verifies content.
2. No more new requests will be sent to the server.
3. Call `server.stop(delay)` to stop accepting requests and wait up to the limit for active exchanges.
4. If the test created an `ExecutorService`, call `shutdown()`.
5. Await `awaitTermination()` for a finite period; use `shutdownNow()` if timed out.
6. Delete the root directory only after both server and workers have stopped using it.
7. If using a shared executor, let its owner decide when to shut it down.
8. Create a fresh server and directory for the next test; never reuse a stopped `HttpServer`.

With test frameworks, place this logic in `@AfterEach`, `@AfterAll`, or a closeable fixture depending on resource scope. Ensure cleanup is registered immediately after creating resources so mid-test failures still clean up what was created.

## 12. Self-check questions

1. Which resources does `HttpServer.stop(delay)` close?
2. What unit is `delay` measured in?
3. What is the difference between `stop(0)` and `stop(2)`?
4. When `delay` expires while an exchange is still incomplete, what happens?
5. Why does `stop` not replace `ExecutorService.shutdown()`?
6. Why should `stop` be called before shutting down the executor?
7. Why should `stop` not be called from inside the handler processing an exchange?
8. Why should tests use port `0` and loopback addresses?
9. Why must the server be stopped and workers awaited before deleting temporary directories?
10. Can an `HttpServer` be started again after `stop`?
11. If an executor is shared with other components, who should shut it down?
12. Why does increasing `delay` not solve an infinitely hung handler?

**Hands-on exercise:** run `StopServerAfterTest` and observe the response completing before the program cleans up the temp directory. Try replacing `server.stop(2)` with `server.stop(0)` in a test issuing a slow request; observe the potential interrupted response. Try calling `setExecutor` and `start` on a new server, then verify a stopped instance cannot be reused. Restore an appropriate finite delay and keep cleanup in `finally`.

## Official references

- [Oracle JDK 27 — HttpServer.stop(int)](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpServer.html): closing listening socket, waiting for active exchanges up to `delay` seconds, and closing TCP connections.
- [Oracle JDK 18 — HttpServer.stop(int)](https://docs.oracle.com/en/java/javase/18/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpServer.html): `stop(delay)` contract from Java 18.
- [Oracle JDK 27 — ExecutorService](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/ExecutorService.html): `shutdown`, `shutdownNow`, and `awaitTermination`.
- [Oracle JDK 27 — HttpExchange](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpExchange.html): finishing exchanges and closing request/response streams.
- [Oracle JDK 27 — Files](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/Files.html): creating temporary directories, walking, and deleting files in tests.
- [Oracle JDK 27 — HttpClient](https://docs.oracle.com/en/java/javase/27/docs/api/java.net.http/java/net/http/HttpClient.html): sending requests and receiving responses when testing servers.
