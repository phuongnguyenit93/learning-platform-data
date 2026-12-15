# Configuring an Executor Before `start()` and Managing Shutdown of Application-Owned Threads

> **Chapter:** SimpleFileServer API  
> **Learning module:** JAVA_VERSION_JAVA18 — SimpleFileServer was added in Java 18; HttpServer allows applications to choose an Executor to run HTTP exchanges and manage concurrency resources on modern JDKs.  
> **Goal:** Configure an Executor at the right time, understand the difference between Executor and ExecutorService, stop HttpServer in a safe order, and then release the application-created thread pool.

## 1. Why does HttpServer have an Executor?

HttpServer accepts HTTP connections, routes requests to an HttpContext, and invokes an HttpHandler to process the exchange. Handler execution can be delegated to an Executor. This gives the application control over how requests run, such as using a thread pool instead of relying on the server's default mechanism.

A development server might need to:

- Process multiple requests concurrently.
- Bound the number of worker threads for handlers.
- Name threads for easier observation in logs and thread dumps.
- Control when to stop accepting requests and release workers.
- Choose an executor suited to the I/O characteristics of the handlers.

`HttpServer.setExecutor(Executor)` is a foundational API in the `jdk.httpserver` module. If the application does not configure an executor, the server uses its default implementation. If you pass your own executor, the application must manage that executor's lifecycle.

## 2. Contract of `setExecutor()`

API signature:

~~~java
public abstract void setExecutor(Executor executor)
~~~

You must call `setExecutor(...)` **before `server.start()`**. Calling it after the server has started throws `IllegalStateException`.

Typical configuration sequence:

~~~java
HttpServer server = HttpServer.create(address, 0);
ExecutorService executor = Executors.newFixedThreadPool(4);

server.setExecutor(executor); // Configure before start().
server.createContext("/", handler);
server.start();
~~~

Do not confuse creating the server with starting to serve:

1. `HttpServer.create(address, backlog)` creates and binds the server to an address.
2. `setExecutor(executor)` chooses how exchanges are executed.
3. `createContext(...)` registers routes and handlers.
4. `start()` begins accepting and handling requests.

The executor must be configured before the server starts. Finish setting up all contexts and filters before `start()` so configuration stays predictable.

In an application using a named module, declare the dependency:

~~~java
module demo.fileserver {
    requires jdk.httpserver;
}
~~~

The `Executor` and `ExecutorService` APIs belong to `java.base`, so no separate module declaration is needed for them.

## 3. How do Executor and ExecutorService differ?

`Executor` only requires the `execute(Runnable)` method. This interface defines no way to shut down, wait for completion, or cancel tasks.

`ExecutorService` extends `Executor` and adds lifecycle management:

| API | Meaning |
| --- | --- |
| `execute(Runnable)` | Submits a task for the executor to run. |
| `shutdown()` | Stops accepting new tasks while letting already-submitted tasks run. |
| `shutdownNow()` | Attempts to stop running tasks and returns queued tasks that have not started. |
| `awaitTermination(timeout, unit)` | Waits for the executor to terminate within a bounded timeout. |
| `isShutdown()` | Checks whether shutdown has been requested. |
| `isTerminated()` | Checks whether all tasks have finished after shutdown. |

If you pass an application-created `ExecutorService` to HttpServer, the server does not take over lifecycle management from the application. The application must shut down the executor when no server or task needs it anymore.

If you pass an implementation that only implements `Executor`, use the lifecycle mechanism provided by that specific implementation. You cannot call `shutdown()` on a variable typed as `Executor` unless the object implements `ExecutorService`.

## 4. When no Executor is configured

If `setExecutor(...)` is not called, HttpServer uses the implementation's default executor. Its exact execution details should not be treated as a guarantee about thread count, thread names, or scheduling strategy that an application can depend on.

Example:

~~~java
HttpServer server = HttpServer.create(address, 0);
server.createContext("/", SimpleFileServer.createFileHandler(root));
server.start();
~~~

This concise form suits simple test file servers. When you need thread pool control, concurrency bounds, or worker observability, configure an executor explicitly before `start()`.

There is no need to shut down an executor the application neither created nor owns. Manage only the lifecycle of resources that the application actually created or took ownership of.

## 5. Choosing an appropriate thread pool

### 5.1. Fixed thread pool for development examples

`Executors.newFixedThreadPool(n)` creates a pool with a fixed number of worker threads:

~~~java
ExecutorService executor = Executors.newFixedThreadPool(4);
server.setExecutor(executor);
~~~

Advantages:

- Bounds the number of concurrently running handlers to the worker count.
- Easy to explain and observe in examples.
- Can be shut down and awaited using `ExecutorService`.

Note: `newFixedThreadPool` uses an unbounded task queue. If requests arrive faster than they can be processed over a long period, queued tasks can grow and consume memory. Thus, it is a simple option for demos/controlled loads; real services under heavy load should consider bounded queues, overload policies, timeouts, and request limits.

Threads created by `Executors`'s default thread factory are non-daemon. Therefore, after the server stops, the JVM can remain alive if executor workers are still running. That is a practical reason to call `shutdown()` and await executor termination.

### 5.2. ThreadPoolExecutor with a bounded queue

When you need to bound both workers and queued tasks, construct `ThreadPoolExecutor` directly:

~~~java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

ExecutorService executor = new ThreadPoolExecutor(
        4,                              // corePoolSize
        4,                              // maximumPoolSize
        0L,
        TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(100),  // max 100 queued tasks
        new ThreadPoolExecutor.AbortPolicy());
~~~

This example caps workers at four and queued tasks at one hundred. When both workers and queue are full, `AbortPolicy` rejects new tasks with `RejectedExecutionException`. The application must design how to observe and handle overload appropriately; do not assume HttpServer automatically translates every rejection into an HTTP response with your desired status code.

A bounded queue does not replace rate limits, request timeouts, or body size controls. Design those limits according to the actual workload.

### 5.3. Virtual threads on JDK 21 and later

If the application runs on JDK 21 or later, you can consider:

~~~java
ExecutorService executor =
        Executors.newVirtualThreadPerTaskExecutor();
server.setExecutor(executor);
~~~

Virtual threads were finalized in JDK 21. They are a modern choice for workloads with heavy blocking I/O, though this API is not available when compiling against a Java 18 source target. Code that must remain Java 18-compatible should use traditional executors or select based on runtime version.

Virtual threads do not automatically make CPU-bound handlers faster, nor do they eliminate the need to bound resources such as connection counts, request bodies, database connections, or timeouts.

## 6. Handlers must be safe under concurrent requests

When an executor has multiple workers, multiple handlers can run simultaneously. A single `HttpHandler` instance is typically registered on a context and invoked across many exchanges. Never assume each request gets its own handler instance.

Unsafe example:

~~~java
public class CountingHandler implements HttpHandler {
    private int count = 0;

    @Override
    public void handle(HttpExchange exchange) throws IOException {
        count++; // Race condition if multiple requests update concurrently.
        // Send response...
    }
}
~~~

If a shared counter is needed, use proper synchronization:

~~~java
private final AtomicInteger count = new AtomicInteger();

@Override
public void handle(HttpExchange exchange) throws IOException {
    int current = count.incrementAndGet();
    // Use current to build response.
}
~~~

Other precautions:

- Never store `HttpExchange`, request streams, or response streams in shared fields.
- Never share a mutable buffer across requests without synchronization.
- Set timeouts on outbound I/O such as databases or HTTP clients.
- Do not hold locks while waiting on network I/O unless necessary.
- Always close request/response streams so the exchange finishes.
- If a handler has state, use immutable objects, atomic variables, locks, or appropriate thread-safe structures.

## 7. Why must the server stop before shutting down ExecutorService?

Shutdown order matters:

~~~text
New client request
       |
       v
HttpServer still accepting requests
       |
       v
HttpServer submits exchange to Executor
       |
       v
Worker thread runs handler
~~~

If you shut down the executor first, the server may still be accepting requests and attempting to submit tasks to an executor that has stopped accepting them. Tasks may be rejected or exchanges may fail to process as intended.

Recommended order:

~~~text
1. server.stop(delay)
          |
          v
2. Stop accepting new exchanges and wait for active ones within delay
          |
          v
3. executor.shutdown()
          |
          v
4. executor.awaitTermination(timeout)
          |
          +---- finished ----> done
          |
          +---- timed out ---> executor.shutdownNow()
                                  |
                                  v
                             wait briefly with limit
~~~

`HttpServer.stop(delay)` closes the listening socket and stops accepting new exchanges. It waits for current exchanges to close or until `delay` seconds elapse, whichever comes first; then it closes remaining open TCP connections and returns. `delay` is in seconds.

If `delay` is too short, an in-flight exchange might not finish sending its response before the connection closes. Choose a delay matching the maximum processing time the application allows; do not pick an arbitrarily huge delay to hide hung handlers.

After the server stops, the application calls `shutdown()` on its own executor. `shutdown()` does not cancel running tasks; it gives submitted tasks a chance to finish. If the wait times out, `shutdownNow()` requests interruption of running tasks and returns unstarted tasks. Interruption is cooperative—it does not guarantee a handler stuck in non-interruptible code stops immediately.

## 8. Shutdown pattern with timeout

The following helper suits an application-owned `ExecutorService`:

~~~java
static void shutdownExecutor(
        ExecutorService executor,
        long timeout,
        TimeUnit unit) {
    executor.shutdown();
    try {
        if (!executor.awaitTermination(timeout, unit)) {
            executor.shutdownNow();
            if (!executor.awaitTermination(timeout, unit)) {
                System.err.println("Executor did not terminate after shutdownNow()");
            }
        }
    } catch (InterruptedException e) {
        executor.shutdownNow();
        Thread.currentThread().interrupt();
    }
}
~~~

Points to remember:

- `shutdown()` is called first to stop accepting new tasks.
- `awaitTermination()` waits for a finite duration, avoiding hanging forever.
- `shutdownNow()` only attempts to interrupt; handlers must honor interrupts and set timeouts on blocking I/O.
- When catching `InterruptedException`, restore the interrupt status via `Thread.currentThread().interrupt()`.
- Do not ignore the list of tasks returned by `shutdownNow()` if the application needs to record abandoned work.

## 9. Complete example: file server with fixed thread pool and ordered shutdown

The example creates a temporary directory, serves `hello.txt`, sends a request via `HttpClient`, and then stops the server before shutting down the executor.

Save as `ExecutorManagedFileServer.java`:

~~~java
import com.sun.net.httpserver.HttpServer;
import com.sun.net.httpserver.SimpleFileServer;

import java.net.InetAddress;
import java.net.Inet6Address;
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

public class ExecutorManagedFileServer {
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
                    System.err.println("Executor did not terminate");
                }
            }
        } catch (InterruptedException e) {
            executor.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }

    public static void main(String[] args) throws Exception {
        Path root = Files.createTempDirectory("executor-file-server-")
                .toAbsolutePath().normalize();
        ExecutorService executor = null;
        HttpServer server = null;
        boolean started = false;

        try {
            Files.writeString(
                    root.resolve("hello.txt"),
                    "Hello from HttpServer executor",
                    StandardCharsets.UTF_8);

            executor = Executors.newFixedThreadPool(4);
            server = HttpServer.create(
                    new InetSocketAddress(InetAddress.getLoopbackAddress(), 0),
                    0);

            // Must configure executor before server.start().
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

            if (response.statusCode() != 200
                    || !response.body().equals("Hello from HttpServer executor")) {
                throw new AssertionError("Invalid response");
            }

            System.out.println("URL: " + fileUri);
            System.out.println("HTTP " + response.statusCode());
            System.out.println(response.body());
        } finally {
            // Stop accepting exchanges before executor stops accepting tasks.
            if (started) {
                server.stop(2);
            }
            if (executor != null) {
                shutdownExecutor(executor);
            }

            try (var paths = Files.walk(root)) {
                for (Path path : paths
                        .sorted(Comparator.reverseOrder()).toList()) {
                    Files.deleteIfExists(path);
                }
            }
        }
    }
}
~~~

Compile and run with JDK 18 or later:

~~~bash
javac ExecutorManagedFileServer.java
java ExecutorManagedFileServer
~~~

Output looks like:

~~~text
URL: http://127.0.0.1:54321/hello.txt
HTTP 200
Hello from HttpServer executor
~~~

The port varies by OS. If the chosen loopback address is IPv6, the URL places square brackets around the host.

This example uses a four-worker fixed thread pool to demonstrate configuration and lifecycle. In real applications, choose worker counts, queues, and timeouts based on handler characteristics; do not copy the number four as a universal optimum.

## 10. Common errors

| Symptom | Cause | How to fix |
| --- | --- | --- |
| `IllegalStateException` calling `setExecutor` | Server already started. | Configure executor before `start()`. |
| Requests fail after executor shutdown | Server still accepts requests while executor refuses new tasks. | Call `server.stop(delay)` before `executor.shutdown()`. |
| JVM does not exit after server stops | Executor worker threads are still alive. | Shut down executor and await `awaitTermination`. |
| A handler holds a thread too long | Blocking I/O has no timeout or handler ignores interrupts. | Set timeouts, check interrupts, and bound processing time. |
| Memory grows under heavy load | Fixed thread pool has unbounded queue and requests arrive faster than processed. | Use bounded queue, overload policy, and request limits. |
| Request counter is wrong under concurrency | Mutable state updated without synchronization. | Use atomic/concurrent structures or locks. |
| Some exchanges aborted on shutdown | `stop(delay)` times out before exchanges finish. | Choose an appropriate delay and ensure handlers finish in bounded time. |
| `shutdownNow()` called yet threads still run | Task ignores interrupts or blocks in non-timeout operations. | Design cooperative cancellation and I/O timeouts. |
| Using `newVirtualThreadPerTaskExecutor` when targeting Java 18 | API exists only from JDK 21. | Use only when build/runtime targets JDK 21 or later. |

## 11. Operational principles

1. **Configure once before start:** call `setExecutor` before `server.start()`.
2. **Know who owns the executor:** if the application creates an `ExecutorService`, the application must shut it down.
3. **Stop the server before the executor:** stop accepting new exchanges before refusing new tasks.
4. **Wait with bounds:** use `awaitTermination` and have a fallback plan when it times out.
5. **Make handlers stoppable:** use I/O timeouts, handle interrupts, and close exchanges in all branches.
6. **Design for concurrency:** handlers and shared state must be thread-safe.
7. **Control overload:** consider bounded queues, worker counts, request sizes, and timeouts.
8. **Do not assume every executor needs shutdown:** shut down only resources owned by the application.
9. **Do not restart a stopped server:** create a new `HttpServer` for a new lifecycle.
10. **Distinguish Java 18 from newer JDKs:** `setExecutor` and `ExecutorService` work on Java 18; virtual-thread-per-task executors are only from JDK 21 onward.

## 12. Self-check questions

1. Why must `setExecutor()` be called before `server.start()`?
2. If `setExecutor()` is not called, what mechanism does `HttpServer` use?
3. What is the difference between `Executor` and `ExecutorService`?
4. Why can `newFixedThreadPool()` accumulate queued tasks under sustained high load?
5. Why must a handler be thread-safe when multiple requests run concurrently?
6. What does `server.stop(delay)` wait for, and what unit is `delay` in?
7. Why should `server.stop()` be called before `executor.shutdown()`?
8. How does `shutdown()` differ from `shutdownNow()`?
9. Why does `shutdownNow()` not guarantee every handler stops immediately?
10. Starting from which JDK is `newVirtualThreadPerTaskExecutor()` available?
11. If using an executor managed by another library, should you shut it down yourself?
12. Why are timeouts needed for handlers and I/O operations during shutdown?

**Hands-on exercise:** run `ExecutorManagedFileServer`, observe requests being handled and the program exiting once the server stops and the executor terminates. Try calling `setExecutor` after `start()` to observe `IllegalStateException`; restore the proper order. Next, issue multiple concurrent requests and switch to a smaller fixed pool to observe wait times. Finally, test a slow handler to compare `stop(0)` with `stop(2)`, then restore a fast handler and sensible timeouts.

## Official references

- [Oracle JDK 27 — HttpServer](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpServer.html): executor configuration and requirement to call before `start()`; closing listening socket, waiting for active exchanges, and closing TCP connections.
- [Oracle JDK 27 — Executor](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/Executor.html): contract for executing `Runnable`.
- [Oracle JDK 27 — ExecutorService](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/ExecutorService.html): `shutdown`, `shutdownNow`, and `awaitTermination`.
- [Oracle JDK 27 — Executors](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/Executors.html): factories creating thread pools and virtual-thread-per-task executor.
- [Oracle JDK 27 — ThreadPoolExecutor](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html): worker pool, queue, and rejection policy.
- [Oracle JDK 21 — Virtual Threads](https://docs.oracle.com/en/java/javase/21/core/virtual-threads.html): virtual threads finalized in JDK 21.
- [Oracle JDK 18 — HttpServer](https://docs.oracle.com/en/java/javase/18/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpServer.html): cross-reference for executor API and server lifecycle from Java 18.
