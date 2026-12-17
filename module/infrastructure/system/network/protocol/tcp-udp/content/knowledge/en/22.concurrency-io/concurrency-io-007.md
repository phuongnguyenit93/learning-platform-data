# Java Virtual Threads and Connection Control Requirements

A TCP server often has to manage many concurrent connections. Under a one-platform-thread-per-connection model, every connection waiting on I/O still holds an OS thread and its associated resources. As connections scale up, thread overhead can become the bottleneck before the CPU is actually busy.

Java Virtual Threads help implement the thread-per-connection model at lower cost. A virtual thread is managed by the JVM; when it blocks on supported I/O operations, the JVM can suspend the virtual thread and free the carrier thread to run other work. As a result, connection-handling code can stay sequential and easy to read while the server handles many more I/O-waiting connections.

Virtual threads do not make server resources infinite. Every socket still consumes a file descriptor, kernel buffers, application memory, and protocol state. A connection may also occupy database slots, external API limits, or work queues. Therefore, the application must still bound the number of connections and operations using scarce resources.

## Objectives

After this lesson, you will be able to:

- Explain the difference between platform threads and virtual threads.
- Create virtual threads using Java 21+ APIs.
- Apply a one-virtual-thread-per-TCP-connection model.
- Limit concurrent connections using a Semaphore and an admission control policy.
- Distinguish active connection count, in-flight request count, and TCP listener backlog.
- Independently bound resources such as database connections, CPU workers, and queues.
- Manage timeouts, errors, and shutdown to properly release sockets and permits.
- Understand why UDP lacks long-lived connections like TCP yet still needs processing load limits.

## 1. Platform threads vs. virtual threads

A **platform thread** is typically tied to an OS thread. The JVM schedules platform threads through the operating system. If a platform thread blocks on an I/O operation, that OS thread usually has to wait until the operation progresses or finishes.

A **virtual thread** is scheduled by the JVM over a pool of platform threads called carrier threads. When a virtual thread performs a JVM-supported blocking operation, it can unmount from its running carrier and remount later when able to continue. The carrier thread can thus run another virtual thread while the previous task waits on I/O.

| Characteristic | Platform thread | Virtual thread |
|---|---|---|
| Scheduling | Primarily OS-managed | JVM-scheduled on carrier threads |
| Per-thread overhead | Higher; tied to an OS thread | Significantly lighter for I/O-waiting workloads |
| On supported blocking I/O | Typically holds the OS thread | Typically unmounts from the carrier |
| CPU-bound | Uses CPU like any other thread | Does not make compute tasks run faster |
| Usage model | Fixed-size thread pool | Typically one virtual thread per task |
| Resources still need bounds | Yes | Yes; sockets, heap, DB, CPU, and network remain finite |

Virtual threads became standard in Java 21. You can start an individual virtual thread:

~~~java
Thread thread = Thread.ofVirtual()
    .name("client-handler")
    .start(() -> handleClient());

thread.join();
~~~

In servers, it is common to use an executor that creates a virtual thread per task:

~~~java
try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
    executor.submit(() -> handleClient());
}
~~~

This executor spawns a new virtual thread for every submitted task. It is not a fixed-size pool and does not automatically cap concurrent running tasks. That is why the application needs its own admission control mechanism.

## 2. Why does thread-per-connection suit virtual threads?

A TCP connection typically spends time in waiting phases:

- Waiting for the client to send a request.
- Waiting for more bytes to complete a frame.
- Waiting for the client to send the next request.
- Waiting for a downstream service or database response.
- Waiting for the socket to become writable for more data.

Using one platform thread per connection at high connection counts can create too many OS threads. Virtual threads preserve sequential code style while reducing the cost of threads waiting on I/O.

Model:

~~~text
TCP listener
     |
     | accept()
     v
Admission control
     |
     +---- out of capacity ----> reject / close socket
     |
     +---- capacity available -> spawn virtual thread
                                  |
                                  v
                             handle connection
                                  |
                                  v
                              close socket
                                  |
                                  v
                             release permit
~~~

This model fits servers with many concurrent connections where each connection spends most of its time waiting on I/O—for example, API servers, TCP request/response services, proxies, or gateways with explicit resource limits.

Virtual threads do not improve throughput if the bottleneck is CPU, a database, or an external service. If every request performs heavy computation, creating more virtual threads does not add CPU capacity; it only increases the number of tasks contending for CPU.

## 3. Building a TCP server with virtual threads

The example below illustrates a Java 21 server using one virtual thread per connection. Echo handling is used solely to demonstrate the socket lifecycle; real protocols require proper parsers and framing.

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.ServerSocket;
import java.net.Socket;
import java.net.SocketException;
import java.net.SocketTimeoutException;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;

public final class VirtualThreadTcpServer {
    private static final int PORT = 9000;
    private static final int MAX_CONNECTIONS = 500;
    private static final int READ_IDLE_TIMEOUT_MS = 30_000;

    public static void main(String[] args) throws Exception {
        try (ServerSocket listener = new ServerSocket(PORT)) {
            serve(listener, MAX_CONNECTIONS);
        }
    }

    static void serve(ServerSocket listener, int maxConnections)
            throws IOException, InterruptedException {
        if (maxConnections <= 0) {
            throw new IllegalArgumentException("maxConnections must be positive");
        }

        Semaphore connectionSlots = new Semaphore(maxConnections);
        Set<Socket> activeSockets = ConcurrentHashMap.newKeySet();
        ExecutorService executor = Executors.newVirtualThreadPerTaskExecutor();

        try {
            while (!listener.isClosed()) {
                Socket client;

                try {
                    client = listener.accept();
                } catch (SocketException e) {
                    if (listener.isClosed()) {
                        break;
                    }
                    throw e;
                }

                // Reject immediately if the connection handler limit is reached.
                if (!connectionSlots.tryAcquire()) {
                    closeQuietly(client);
                    continue;
                }

                activeSockets.add(client);

                try {
                    executor.execute(() -> {
                        try (client) {
                            client.setSoTimeout(READ_IDLE_TIMEOUT_MS);
                            handle(client);
                        } catch (SocketTimeoutException e) {
                            System.err.println("Connection idle timeout");
                        } catch (IOException e) {
                            System.err.println("Connection I/O error: " + e);
                        } finally {
                            activeSockets.remove(client);
                            connectionSlots.release();
                        }
                    });
                } catch (RejectedExecutionException e) {
                    activeSockets.remove(client);
                    connectionSlots.release();
                    closeQuietly(client);
                    throw e;
                }
            }
        } finally {
            // Close active sockets to wake handlers blocked on I/O.
            activeSockets.forEach(VirtualThreadTcpServer::closeQuietly);

            executor.shutdown();
            try {
                if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
                    executor.shutdownNow();

                    if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
                        System.err.println("Some handlers did not terminate");
                    }
                }
            } catch (InterruptedException e) {
                executor.shutdownNow();
                Thread.currentThread().interrupt();
                throw e;
            }
        }
    }

    static void handle(Socket client) throws IOException {
        InputStream input = client.getInputStream();
        OutputStream output = client.getOutputStream();
        byte[] buffer = new byte[4096];

        while (true) {
            int count = input.read(buffer);
            if (count == -1) {
                return;
            }

            // Demo echo; real protocols must handle framing and payload limits.
            output.write(buffer, 0, count);
            output.flush();
        }
    }

    static void closeQuietly(Socket socket) {
        try {
            socket.close();
        } catch (IOException ignored) {
            // Cleanup best-effort.
        }
    }
}
~~~

Key points to note:

- `newVirtualThreadPerTaskExecutor()` creates a dedicated virtual thread for each handler.
- `Semaphore` limits the number of connections the server admits for concurrent handling.
- `tryAcquire()` does not wait for a permit. When capacity is exhausted, the server closes the newly accepted socket.
- The permit is released inside `finally`, whether the handler finishes normally or due to an error.
- If the executor rejects the task, the code releases the permit and closes the socket to prevent resource leaks.
- `activeSockets` allows shutdown to close sockets currently in use by handlers.
- `ServerSocket` is closed by the coordinator when stopping the server; closing the listener wakes the blocked `accept()` with a socket error.

This example is a server skeleton for learning connection lifecycles and limits. Production systems require authentication, framing, request limits, structured logging, metrics, TLS, and application-protocol shutdown handling.

## 4. What does a Semaphore limit?

In the example, one permit represents one active connection handler being served. With a limit of 500, the server admits at most 500 sockets into processing. When a handler finishes, its permit is returned.

There are two common policies:

**Reject when full:** accept the connection, try to acquire a permit, and close the socket immediately if no capacity remains. The client may see a closed or reset connection and must handle the error appropriately. This policy clearly signals overload, though one socket is momentarily accepted before rejection.

**Backpressure before accept:** acquire a permit before calling `accept()`. When permits are exhausted, the listener stops accepting new connections; incoming connection requests may wait in the TCP listen backlog. The backlog is finite and does not replace connection handler limits. Clients may wait or time out when the backlog fills.

Comparison diagram:

~~~text
Reject when full:
accept() -> tryAcquire()
                 |
                 +-- permit acquired --> handle
                 |
                 +-- no permit --------> close socket

Backpressure before accept:
acquire permit -> accept() -> handle
       |
       +-- no permit: stop accepting, backlog buffers pending connections
~~~

Choose the policy based on protocol and client experience. Either way, enforce backlog bounds, connection timeouts, and monitor active connection counts.

A Semaphore is not a rate limiter. It limits concurrent tasks, whereas a rate limiter caps the rate of new connections or requests over a time window. A client could open and close thousands of connections per minute while concurrency stays low; that case requires separate rate limiting.

## 5. Do not limit only the connection count

Connection limits are one layer of protection. Each connection can consume other resources, so never assume one number protects the entire server.

| Resource | Risk if unbounded | How to control |
|---|---|---|
| Sockets and file descriptors | Exhausting descriptors or kernel sockets | Cap connections, check OS limits |
| Heap and buffers | Each client holds large buffers or sends slowly | Cap frames, buffers, and pending requests |
| Database connections | Many handlers wait on or exhaust the DB pool | Use a bounded DB pool |
| CPU | Many compute tasks compete | Use a bounded CPU executor or CPU semaphore |
| External APIs | Too many concurrent requests to a dependency | Bound separately per service or tenant |
| Outbound queue | Slow-reading clients accumulate outbound data | Bound queues, apply backpressure |
| Bandwidth and socket buffers | Rising network load and buffer usage | Apply rate limits, cap message sizes |
| Per-connection memory | Sessions store large state or caches | Enforce idle timeouts, session caps, and quotas |

For instance, a server might permit 500 TCP connections yet have only 40 database connections. If all 500 handlers query the database simultaneously and wait for a connection, many virtual threads still stall at the DB pool. This is not a threading issue; it is a dependency capacity limit.

You can use a separate semaphore for the database:

~~~java
private static final Semaphore DB_SLOTS = new Semaphore(40);

Result queryDatabase(Request request) throws InterruptedException {
    if (!DB_SLOTS.tryAcquire()) {
        throw new ServiceOverloadedException("Database capacity reached");
    }

    try {
        return databaseClient.query(request);
    } finally {
        DB_SLOTS.release();
    }
}
~~~

In real applications, the database pool usually already manages its connection count. Avoid adding redundant semaphores without a clear policy; what matters is bounding total requests waiting on the DB and enforcing deadlines.

## 6. Virtual threads are not a CPU thread pool

Virtual threads help when tasks frequently wait on I/O. When code is CPU-bound, virtual threads still need carrier threads and CPU cores to run. Spawning tens of thousands of compute tasks does not give the machine more CPU cores.

A sensible separation:

- Use virtual threads for requests or connections with multiple blocking I/O steps.
- Use a bounded pool for heavy CPU-bound work.
- Cap concurrency when calling databases, file services, or external APIs.
- Do not maintain unbounded queues holding requests past their deadlines.
- Use backpressure to stop accepting or throttle when downstream cannot keep up.

Example separating a CPU executor:

~~~java
ExecutorService cpuExecutor =
    Executors.newFixedThreadPool(Runtime.getRuntime().availableProcessors());

ExecutorService ioExecutor =
    Executors.newVirtualThreadPerTaskExecutor();

try {
    // Blocking I/O runs on a virtual thread.
    Future<Response> response = ioExecutor.submit(() -> fetchFromNetwork());

    // Heavy computation goes into a bounded CPU pool.
    Future<Summary> summary = cpuExecutor.submit(() -> computeSummary(data));

    // Caller must enforce deadlines when waiting on results.
} finally {
    ioExecutor.close();
    cpuExecutor.shutdown();
}
~~~

This merely illustrates separating work types. Real applications must await or cancel tasks within deadlines and tie executor lifecycles to the service lifecycle. Never create new executors per request; executors and resource pools belong at the server scope.

## 7. Timeouts and connection lifetime limits

Virtual threads make waiting on I/O cheaper, yet a client can still hold a connection open for a long time without sending data. Thousands of idle connections still consume sockets, file descriptors, kernel memory, and application state.

Distinguish:

- **Read idle timeout:** maximum time waiting for new data in a single read.
- **Request deadline:** total time allowed for a request or business operation.
- **Connection lifetime:** maximum duration a connection is allowed to stay open.
- **Admission limit:** maximum concurrent active connections allowed.
- **Rate limit:** rate of opening connections or sending new requests.

In Java `Socket`, `setSoTimeout()` sets the timeout for blocking read calls. It is not an overall connection timeout and does not set a write timeout. If a client sends one byte before every timeout expires, the connection can outlive the `SO_TIMEOUT` value many times over.

Example:

~~~java
try (Socket client = listener.accept()) {
    client.setSoTimeout(30_000);

    // Each read can wait up to 30 seconds.
    // Request deadlines or connection lifetimes must be managed separately.
    handle(client);
}
~~~

For protocols allowing multiple requests per connection, enforce per-request deadlines and cap idle time between requests. Also limit header size, body size, and time allowed to receive a frame to counter slow-client behavior.

## 8. Virtual threads, pinning, and ThreadLocal

Virtual threads normally unmount from their carrier when blocking in JVM-supported I/O APIs. However, certain operations can cause a virtual thread to hold onto its carrier while blocking; this phenomenon is called **pinning**.

Pinning behavior depends on the JDK version and operation type. In JDK versions where blocking inside `synchronized` blocks or native methods can pin, avoid holding monitors across blocking I/O. Do not hold shared locks while waiting on the network or database if you can redesign around them.

You can use Java Flight Recorder to observe virtual-thread events, including `jdk.VirtualThreadPinned` on JDK versions that provide this event. Check the documentation for your specific deployed JDK because pinning behavior and observability events evolve across versions.

Virtual threads can also hold their own `ThreadLocal` values. If very many virtual threads are created and each holds a cache or large object in `ThreadLocal`, total heap usage can still spike sharply. Avoid storing heavy long-lived resources in `ThreadLocal` on every virtual thread; prefer explicit context passing or context mechanisms suited to your Java version.

## 9. UDP and concurrency limits

UDP does not have connection handshakes or long-lived protocol-level connection state like TCP. A UDP server usually binds one socket and receives many datagrams from many source addresses.

That does not mean a UDP server needs no load limits. Spawning a new virtual thread per datagram without bounds lets senders trigger excessive task creation, retain payloads on the heap, or flood downstream queues.

A common pattern:

1. One or a few receiver threads read datagrams from the socket.
2. Validate size, source address, and message structure.
3. Push work into a bounded queue or acquire a processing permit.
4. If capacity is exhausted, apply a drop policy, overload response, or protocol rate throttling.
5. Workers release the permit and buffer after processing.

Do not spawn a thread per datagram if arrival rates can be high without admission control. UDP has no built-in flow control; the application and upper-layer protocol must define how to react when the receiver is overloaded.

For both TCP and UDP, place limits wherever resources are consumed: connections, requests, databases, CPU, outbound calls, and queues. A single limit cannot protect every layer.

## 10. Monitoring and testing connection limits

A server needs metrics to verify whether its limits are appropriate:

| Metric | Meaning |
|---|---|
| Active connections | Number of sockets currently being served |
| Rejected connections | Number of connections refused due to exhausted permits |
| Virtual threads active | Number of virtual threads currently running or waiting |
| Request latency | Request processing time, including p50/p95/p99 |
| Read idle timeouts | Number of connections closed due to inactivity |
| DB pool wait time | Time handlers spend waiting for a database connection |
| Queue depth | Number of tasks waiting to be processed |
| Open file descriptors | Process descriptor usage |
| Heap usage | Application memory currently in use |
| CPU utilization | CPU usage and compute pressure |

Testing should step up client counts gradually rather than running a single large burst. Observe p95/p99 latency, rejected connections, heap, file descriptors, and DB wait times. Limits should be chosen from measured capacity and service objectives, leaving headroom for spikes and background work.

Scenarios worth testing:

- Many clients connecting without sending data.
- Clients sending requests slowly byte by byte.
- Clients disconnecting mid-frame.
- Handlers slowed down by a database or external API.
- Connections hitting the limit and new clients being rejected.
- Server shutdown while many connections remain active.
- UDP receiver receiving datagrams faster than processing speed.

Use `tcpdump` or Wireshark to verify handshakes, FIN/RST, and retransmissions; use application metrics to see whether handlers are waiting on DB, CPU, or queues. Network captures cannot replace metrics for heap, threads, or database state.

## 11. Common misconceptions

- **Virtual threads are lighter OS threads.** False; virtual threads are JVM-managed and scheduled onto carrier platform threads.
- **With virtual threads, connection limits are unnecessary.** False; sockets, descriptors, heap, databases, and bandwidth remain finite.
- **`newVirtualThreadPerTaskExecutor()` limits task counts automatically.** False; the executor spawns a virtual thread per submitted task rather than acting as a fixed-capacity pool.
- **Virtual threads should be pooled like platform threads.** Usually unnecessary; spawn virtual threads per task and bound scarce resources where they are used.
- **Virtual threads make CPU-bound tasks faster.** False; the number of CPU cores does not increase.
- **A Semaphore limits the rate of new connections.** No; a Semaphore bounds concurrency. A rate limiter caps counts over a time interval.
- **TCP listen backlog is the maximum number of connection handlers.** False; the backlog queues connections waiting for `accept()`, not running handler limits.
- **`SO_TIMEOUT` is an overall deadline.** False; it limits a single blocking read, not total request duration or write time.
- **UDP has no connections so it needs no concurrency control.** False; processing datagrams still consumes CPU, heap, queues, and downstream resources.

## Conclusion

Java virtual threads let you write servers using one thread per connection while lowering the cost of tasks waiting on I/O. Yet virtual threads do not create extra sockets, heap, database connections, CPU, or bandwidth. Combine a virtual thread executor with admission control, semaphores, rate limits, deadlines, buffer caps, and shutdown management. Measure active connections, rejections, latency, and downstream resources to choose appropriate capacity. With UDP, despite having no long-lived connections, receivers still need task and queue limits to prevent overload.
