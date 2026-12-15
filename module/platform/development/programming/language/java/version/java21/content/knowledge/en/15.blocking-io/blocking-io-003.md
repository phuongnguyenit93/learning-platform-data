# Designing sequential request handling with blocking APIs

Java 21 allows writing a request handler in a familiar sequential flow: read data, query the database, call an HTTP service, process the result, and return a response. Each request can run on its own virtual thread, so blocking calls retain a sequential style without dedicating a platform thread for the entire wait duration.

This model is commonly called *thread-per-request*. It makes code easier to read and debug, and directly uses synchronous APIs like JDBC or HTTP Client. Virtual threads make having many requests waiting on I/O concurrently more feasible; they do not make databases, external APIs, CPU, or memory infinite.

## 1. Sequential flow inside a request

A request typically has interdependent steps:

1. Validate input data and authenticate.
2. Read or write data in the database.
3. Call an external service based on the database result.
4. Combine data and build the response.

With blocking APIs, each step can call the next directly. When a call waits on I/O, the virtual thread can unmount from its carrier if that operation is supported by the runtime. The carrier is released to run other virtual threads.

~~~text
Request A                         Request B
    |                                 |
    v                                 v
Validate                          Validate
    |                                 |
    v                                 v
Query database                    Query database
    |                                 |
    |---- blocking / waiting          |---- running
    |                                 |
    |                                 v
    |                            Call HTTP service
    |                                 |
    |                                 |---- blocking / waiting
    |                                 |
    v                                 v
Call HTTP service                Build response
    |
    |---- blocking / waiting
    |
    v
Build response
    |
    v
Complete

        Virtual threads scheduled across
             a pool of carrier threads
~~~

Two requests can progress independently. While Request A waits on the database or HTTP, the carrier can execute Request B. However, steps within Request A itself still run sequentially if the code invokes them sequentially.

Virtual threads do not automatically turn a sequence of synchronous calls into parallel computations. If two HTTP calls are independent and you want them to run concurrently, the application must explicitly design fan-out/concurrency for those two calls.

## 2. Assigning one virtual thread per request

Java 21 supports virtual threads as a standard feature. You can create an executor that spawns a virtual thread per task:

~~~java
ExecutorService requestExecutor =
    Executors.newVirtualThreadPerTaskExecutor();
~~~

If a web server or framework allows configuring the executor, this executor can be used to run request handlers. For example, with the JDK HttpServer:

~~~java
HttpServer server = HttpServer.create(
    new InetSocketAddress(8080),
    0
);

ExecutorService requestExecutor =
    Executors.newVirtualThreadPerTaskExecutor();

server.setExecutor(requestExecutor);
server.createContext("/users", exchange -> {
    // Handler runs on a virtual thread created by the executor.
    handleUserRequest(exchange);
});

server.start();
~~~

The executor creates a new virtual thread for each submitted task. It is not a pool of a fixed number of virtual threads to reuse. When the application shuts down the server, stop accepting requests and close the executor according to the application lifecycle.

In applications using a web framework, use the request executor configuration or virtual-thread support provided by that framework and version. There is no need to manually spawn a thread at every service layer; once a request is running on a virtual thread, synchronous calls beneath it continue running on that same virtual thread until it finishes or suspends.

You can check the current thread during diagnostics:

~~~java
if (Thread.currentThread().isVirtual()) {
    logger.debug("Request is running on a virtual thread");
}
~~~

Do not use this check to branch business logic. Request-handling code should have the same semantics whether invoked from a virtual thread or a platform thread, unless there is a specific operational requirement.

## 3. Writing services with blocking APIs in business order

The example below reads user details via JDBC, closes database resources, and then calls an HTTP service. All calls use blocking APIs, yet the code remains sequential and easy to follow.

~~~java
static String handleRequest(
        long userId,
        DataSource dataSource,
        HttpClient httpClient,
        URI profileServiceUri)
        throws SQLException, IOException, InterruptedException {

    String userName;

    // Step 1: query the database.
    try (Connection connection = dataSource.getConnection();
         PreparedStatement statement = connection.prepareStatement(
             "select name from users where id = ?")) {

        statement.setLong(1, userId);
        statement.setQueryTimeout(3);

        try (ResultSet result = statement.executeQuery()) {
            if (!result.next()) {
                throw new NoSuchElementException(
                    "User not found: " + userId
                );
            }

            userName = result.getString("name");
        }
    }

    // Connection and statement are closed before the HTTP call.

    // Step 2: call the profile service.
    HttpRequest request = HttpRequest.newBuilder(profileServiceUri)
        .timeout(Duration.ofSeconds(2))
        .GET()
        .build();

    HttpResponse<String> response = httpClient.send(
        request,
        HttpResponse.BodyHandlers.ofString()
    );

    if (response.statusCode() != 200) {
        throw new IOException(
            "Profile service returned HTTP " + response.statusCode()
        );
    }

    // Step 3: combine data and produce the result.
    return userName + " | " + response.body();
}
~~~

Several details are worth noting:

- JDBC is still called synchronously via DataSource, Connection, PreparedStatement, and ResultSet.
- HttpClient uses the send method, which waits for the response before returning.
- try-with-resources ensures JDBC resources are closed on success or when an exception occurs.
- The database connection is closed before the HTTP call. As a result, the request does not hold a connection for the entire duration of waiting on the external service.
- The processing order directly expresses dependencies: the user must be retrieved before building the final result.

Create a shared HttpClient for the application instead of creating a new client per request:

~~~java
static final HttpClient HTTP_CLIENT = HttpClient.newBuilder()
    .connectTimeout(Duration.ofSeconds(1))
    .build();
~~~

HttpClient can be reused across many requests. Meanwhile, JDBC connections should be obtained from a DataSource/connection pool and returned to the pool after short transactions complete.

## 4. Blocking does not mean occupying a carrier for the entire wait

When a platform thread calls a blocking API, the OS thread usually remains occupied while waiting. With virtual threads, many JDK blocking operations are implemented so the virtual thread unmounts from the carrier while waiting.

Common examples include socket I/O, certain synchronous operations in networking APIs, waiting on Java synchronizers, and structures such as BlockingQueue. When the operation finishes, the scheduler brings the virtual thread back to resume on a carrier.

This does not mean every blocking call in every library is guaranteed to unmount. You need to consider how libraries and drivers perform I/O:

- The JDK's HttpClient integrates with the runtime and is suitable for use from virtual threads.
- JDBC is a synchronous API; its virtual-thread friendliness also depends on the driver, how the driver performs socket/native I/O, and the connection pool.
- Libraries calling native methods or foreign functions can hold the virtual thread on a carrier during execution.
- A blocking call may wait on an external resource even though the carrier has been released; the virtual thread and request data remain alive.

For critical libraries in your system, test on the exact driver and JDK versions, measure pinned virtual threads, and verify recovery under high load.

## 5. Setting timeouts at each I/O boundary

Virtual threads help manage many waiting requests, but they do not impose deadlines on blocking calls automatically. Each I/O boundary needs appropriate timeouts so requests do not wait indefinitely.

| Boundary | Mechanism to configure |
|---|---|
| HTTP connection | HttpClient connect timeout |
| Single HTTP request | HttpRequest timeout |
| Acquiring connection from pool | Connection acquisition timeout provided by the pool |
| JDBC query | Statement query timeout and driver-appropriate network timeouts |
| Entire request | Request deadline/timeout at the server or application layer |

Example with HttpClient:

~~~java
HttpClient client = HttpClient.newBuilder()
    .connectTimeout(Duration.ofSeconds(1))
    .build();

HttpRequest request = HttpRequest.newBuilder(uri)
    .timeout(Duration.ofSeconds(3))
    .GET()
    .build();

HttpResponse<String> response = client.send(
    request,
    HttpResponse.BodyHandlers.ofString()
);
~~~

Connect timeout limits connection establishment time; request timeout limits wait time for the request. These are two distinct scopes.

With JDBC, query timeout can be used:

~~~java
try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setQueryTimeout(3);
    // bind parameters and execute query
}
~~~

Query timeout behavior in detail depends on the JDBC driver and database. Check the driver documentation, especially if you need timeouts for connection acquisition, socket reads, or statement cancellation. Do not assume Thread.interrupt() will cancel every JDBC query instantaneously.

Step-level timeouts should fit within the overall request deadline budget. If a request only has 500 ms remaining, do not start a downstream call with a 5-second timeout.

## 6. Limiting resources used by requests

Virtual threads allow many requests to wait concurrently, but they do not increase the number of database connections or the throughput capacity of external APIs.

For example, if a connection pool only has 30 connections, the 31st request may have to wait for a connection. If each request holds a connection while making a subsequent HTTP service call, the pool stays occupied longer than necessary and other requests must wait.

Good design should:

- Acquire connections only when database access is needed.
- Keep transactions short and close/return connections early.
- Avoid holding a database connection while calling an independent HTTP service.
- Configure connection limits and connection wait timeouts on the pool.
- Apply rate limits or semaphores for downstream services if needed to protect their limits.

A Semaphore can be used to limit concurrent calls to an external service:

~~~java
private static final Semaphore API_LIMIT = new Semaphore(25);

static Result callService(Request request)
        throws InterruptedException {
    API_LIMIT.acquire();
    try {
        return blockingApiCall(request);
    } finally {
        API_LIMIT.release();
    }
}
~~~

If waiting on the semaphore unmounts the virtual thread, the carrier is released during the wait. However, each request waiting for a permit is still a live virtual thread that may hold the request body, context, or other data.

A semaphore inside the handler limits running calls, but does not limit the total number of requests already accepted and turned into virtual threads. If incoming traffic exceeds system capacity for a sustained period, add admission control/backpressure at the ingress layer: bounded queues, maximum in-flight request limits, early rejection, or overload responses.

Do not create a pool of virtual threads to limit request concurrency. Separate the two concerns: virtual threads represent individual tasks; admission control and resource limits determine how many tasks the system accepts simultaneously.

## 7. Exception handling and interruption

Sequential code allows exceptions to follow the call stack naturally. A JDBC error can be a SQLException; an HTTP error can be an IOException; a blocking call can be interrupted and throw InterruptedException.

Do not catch all exceptions and return a fake success response. Classify errors by boundary:

- Invalid input or missing data: return the corresponding business error response.
- Downstream timeout or service error: map to a transient error or gateway timeout per the API contract.
- Unexpected errors: log with request/correlation ID and pass to a global error handler.
- Interruption: preserve the task cancellation signal properly.

If you must catch InterruptedException without propagating it, restore the interrupt status:

~~~java
try {
    return client.send(request, HttpResponse.BodyHandlers.ofString());
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    throw new CancellationException("Request canceled");
}
~~~

If a method can declare throws InterruptedException, it is usually best to propagate the exception to the caller so the caller can decide on cancellation and response handling. Avoid swallowing the exception or continuing as if the request were still valid.

Future.cancel(true) requests interrupting the task, but whether a blocking call actually stops quickly depends on the API, driver, and library. Therefore, timeouts at the API, database, and request levels must still be configured independently.

## 8. Do not hold monitors while waiting on I/O on Java 21

On Java 21 through Java 23, a virtual thread can be pinned to its carrier if it performs a blocking operation while holding an intrinsic monitor, such as inside a synchronized block. When that happens, the carrier is not released during the wait and scalability can suffer.

Example to avoid:

~~~java
synchronized (lock) {
    // Calling network or database while still holding the monitor.
    callBlockingService();
}
~~~

Narrow the synchronized region so it protects only shared state:

~~~java
RequestData snapshot;

synchronized (lock) {
    snapshot = copyRequiredState();
}

// Perform I/O outside the monitor.
callBlockingService(snapshot);
~~~

If synchronization is needed while a task may wait, consider ReentrantLock and keep locked sections short, but replace locks only when synchronization semantics and data protection requirements allow. There is no need to replace every synchronized block across the application.

Starting in Java 24, JEP 491 changes how virtual threads interact with monitors so that blocking inside synchronized no longer causes monitor-related pinning as in Java 21–23. Native methods and foreign functions can still pin virtual threads. When deploying on a JDK other than Java 21, verify behavior according to the target runtime version.

## 9. When should the sequential style be used?

The sequential style with blocking APIs fits well when:

- Steps within a request depend on results from previous steps.
- Libraries in use provide stable synchronous APIs, such as JDBC.
- You want to use try-with-resources, standard exception handling, and normal call stacks.
- Many requests can wait on I/O independently of one another.
- The team needs code that is easy to read and debug along the business flow.

It does not inherently provide an advantage when tasks are primarily CPU-bound. If a request requires heavy computation, the number of carriers/CPUs remains the limit. If multiple independent calls within the same request can run in parallel to reduce latency, design explicit concurrency rather than assuming virtual threads automatically parallelize sequential statements.

## 10. Checklist for request handlers using blocking APIs

- [ ] Run each request on a virtual thread if the workload and server/framework support this model.
- [ ] Use blocking APIs directly in business order.
- [ ] Create and reuse HttpClient; use a DataSource/connection pool for JDBC.
- [ ] Close connections and statements early; do not hold database connections across unrelated HTTP calls.
- [ ] Set connect timeouts, request timeouts, query timeouts, and overall deadlines.
- [ ] Bound downstream resources with connection pools, semaphores, or rate limiters.
- [ ] Implement admission control/backpressure to limit total live requests.
- [ ] Handle exceptions according to error type and do not swallow interruption.
- [ ] On Java 21–23, avoid blocking I/O while holding an intrinsic monitor.
- [ ] Measure heap usage, live virtual thread counts, wait times, connection pools, and pinning events under realistic load.

## Official references

- [JEP 444: Virtual Threads](https://openjdk.org/jeps/444)
- [Java SE 21 API — Executors](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Executors.html)
- [Java SE 21 API — ExecutorService](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ExecutorService.html)
- [Java SE 21 API — HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html)
- [Java SE 21 API — HttpRequest.Builder](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html)
- [Java SE 21 API — Statement](https://docs.oracle.com/en/java/javase/21/docs/api/java.sql/java/sql/Statement.html)
- [Java SE 21 API — DataSource](https://docs.oracle.com/en/java/javase/21/docs/api/java.sql/javax/sql/DataSource.html)
- [Java SE 21 API — Semaphore](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Semaphore.html)
- [JEP 491: Synchronize Virtual Threads without Pinning](https://openjdk.org/jeps/491)
