# Combining Virtual Threads with I/O Tasks and External Resource Limits

A dashboard request may need to read profile, progress, and course catalog from different services. Running independent operations concurrently avoids sequential waiting. However, when many requests arrive simultaneously, spawning more virtual threads does not give the database extra connections or enable a remote service to handle more calls.

The design must coordinate three mechanisms: **virtual threads execute I/O-bound work; structured concurrency manages the task group's lifecycle; resource limits control how much work is allowed to reach dependencies**. Each mechanism handles a distinct responsibility within the same processing flow.

## 1. Java Milestones and Enduring Knowledge

Virtual threads have been a standard feature since Java 21. Structured Concurrency appeared in Java 22 as a preview feature under JEP 462. Task coordination, lifecycle ownership, and resource control principles remain useful in modern Java; see [Virtual Threads guide](https://docs.oracle.com/en/java/javase/27/core/virtual-threads.html) and [Java 22 Structured Concurrency](https://docs.oracle.com/en/java/javase/22/core/structured-concurrency.html).

Concrete code in this article uses the **JDK 27 API**. At this milestone, `StructuredTaskScope` is still in preview; preview must be enabled when compiling and running. The article uses `StructuredTaskScope.open()` in place of constructors and policy classes that changed across earlier previews. Current status and contracts reside in [JDK 27 StructuredTaskScope API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html).

Timeout numbers and concurrency levels in the examples serve to explain the mechanisms. They must be chosen according to dependency capacity and verified against application operational telemetry.

## 2. Why Are Virtual Threads Suitable for Many I/O Tasks?

When a virtual thread blocks on a runtime-supported blocking I/O operation, the runtime can park the virtual thread and yield the underlying OS thread to other work. This allows keeping a sequential call style inside each task while still serving many waiting tasks. Virtual threads do not make CPU computations run faster and do not inherently reduce a remote service's response time. See [virtual thread mechanics and use cases](https://docs.oracle.com/en/java/javase/27/core/virtual-threads.html).

Illustrative example assuming profile lookup takes 250 ms and progress lookup takes 400 ms:

```text
Sequential execution, no extra wait: about 250 + 400 = 650 ms
Concurrent execution, sufficient resources: close to max(250, 400) = 400 ms
```

This calculation illustrates ideal conditions. Waiting for permits, connections, CPU, and result processing all add real latency. If both calls pass through a gate allowing only one active call at a time, they still serialize at that gate.

A branch that reads data and then performs heavy processing for hundreds of milliseconds still consumes CPU during that processing phase. Measure each stage instead of assuming every task involving HTTP or JDBC is purely I/O-bound.

## 3. A Scope Is Not a Dependency Load Limiter

Suppose an application has 400 in-flight requests and each request forks three independent calls. Without limits at another layer, the application can generate demand for up to 1,200 outbound calls. That number is the fan-out scale, not proof that the dependency can serve that many concurrent calls.

| Component | Primary Role | What Cannot Be Inferred From It |
| --- | --- | --- |
| Virtual thread | Provides lightweight execution thread for tasks | Dependency has infinite capacity |
| Request scope | Collects outcomes and manages child group termination | Total load across all requests is capped |
| Dependency semaphore | Limits how many operation segments hold permits | Requests per second are capped |
| Connection pool | Manages reusable connections | Every query is fast or uncontended |
| Request admission control | Caps incoming work entering the system | Each dependency has an appropriate budget |

Oracle guidance recommends using tools like `Semaphore` to restrict service access when using virtual threads, rather than creating a fixed pool of virtual threads merely to limit concurrency. See [applying virtual threads and limiting concurrency](https://docs.oracle.com/en/java/javase/27/core/virtual-threads.html).

A model for a single dependency:

```mermaid
flowchart LR
    R["Many incoming requests"] --> S["Each request has its own scope"]
    S --> V["I/O tasks on virtual threads"]
    V --> G["Shared gate: at most C permits"]
    G --> D["External dependency"]
    G --> W["Out of permits: bounded wait or reject"]
```

In this model, the scope has a per-request lifetime. The limiting gate has a longer lifetime and is shared across requests accessing the same dependency.

## 4. Placing Limits on the Right Resource

### One Shared Limit per Dependency

If each request creates `new Semaphore(8)` on its own, 100 requests can hold up to 800 permits total. That is 100 independent limits, not an eight-call limit for the application.

To control total calls within an application instance, place the semaphore in a shared component per dependency. Every call path belonging to that budget must pass through the same component. Do not create a new semaphore inside each request-handler method.

With multiple dependencies, separate gates can be used:

| Dependency | Assumed Limit per Instance | Purpose |
| --- | --- | --- |
| Profile service | 8 operations holding permits | Bound load on profile service |
| Progress service | 12 operations holding permits | Isolate budget from profile service |
| Database | Pool of at most 20 connections | Control DB access sessions via pool |

These values are design examples. A slow dependency should not exhaust the budget of unrelated dependencies merely because all share a single application-wide semaphore.

### Concurrency Limit Differs from Rate Limit

An eight-permit semaphore limits eight operations holding permits simultaneously. It does not guarantee at most eight calls per second. If eight operations finish in about 100 ms and are immediately replaced by new ones, even the ideal math corresponds to roughly 80 operations per second.

If a provider enforces both a concurrency cap and a per-second or per-minute quota, both must be respected. Rate limiting controls the start cadence; concurrency limiting controls how much work is occupying resources. Both limits may be needed together.

### Per-Instance Limit Differs from System-Wide Limit

With five instances each configured with eight permits, the total local budget can reach 40 operations holding permits. When a dependency enforces a shared quota, divide the budget across the instance count or use a suitable coordination mechanism. Scaling up replicas must be accompanied by revisiting outbound call budgets.

## 5. Acquiring and Releasing Permits Aligned with Operation Lifecycle

`Semaphore` allows acquiring a permit before accessing a resource and releasing it upon completion. `tryAcquire(timeout, unit)` waits boundedly, returns `false` on expiration, and can throw `InterruptedException` if interrupted. See [Semaphore contract](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/Semaphore.html).

Important structural pattern:

```java
if (!permits.tryAcquire(150, java.util.concurrent.TimeUnit.MILLISECONDS)) {
    throw new java.util.concurrent.RejectedExecutionException("Dependency dang ban");
}

try {
    // Perform the bounded operation.
} finally {
    permits.release();
}
```

Two invariants must be preserved:

1. **Release a permit only when it was acquired.** If waiting timed out or was interrupted before obtaining a permit, never inflate permit count with an extra `release`.
2. **Hold the permit throughout the entire portion occupying the bounded resource.** Do not release immediately after sending a request if the work you intend to meter is still running on the client side.

The example places permit acquisition inside each forked callable. The owner can still coordinate the group, while a branch waiting for a permit can respond to interruption when the group is cancelled. Avoid having the parent hold a permit and wait for a subtask that also needs that same permit.

Do not use `availablePermits()` to decide “there's room so call” as two separate operations. Between reading the permit count and calling the service, another thread can take that slot. Use the acquire operation itself as the admission gate.

## 6. Complete Example: Scope, Virtual Threads, and Bounded HTTP

The following example reads two independent resources from **the same dependency**. One `LimitedReader` holds a semaphore shared across all `loadPair` calls passing through that instance. Each `loadPair` call opens its own scope, and the scope's default is forking via virtual threads.

Save to `BoundedIoDemo.java`:

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.Semaphore;
import java.util.concurrent.StructuredTaskScope;
import java.util.concurrent.TimeUnit;

public class BoundedIoDemo {
    record Pair(String first, String second) {}

    static final class LimitedReader {
        private final HttpClient client;
        private final Semaphore permits;

        LimitedReader(HttpClient client, int maxConcurrentCalls) {
            if (maxConcurrentCalls <= 0) {
                throw new IllegalArgumentException("Gioi han phai duong");
            }
            this.client = client;
            this.permits = new Semaphore(maxConcurrentCalls, true);
        }

        String get(URI uri) throws IOException, InterruptedException {
            HttpRequest request = HttpRequest.newBuilder(uri)
                    .timeout(Duration.ofSeconds(1))
                    .GET()
                    .build();

            if (!permits.tryAcquire(150, TimeUnit.MILLISECONDS)) {
                throw new RejectedExecutionException("Het ngan sach goi dependency");
            }

            try {
                HttpResponse<String> response = client.send(
                        request, HttpResponse.BodyHandlers.ofString());

                if (response.statusCode() / 100 != 2) {
                    throw new IOException("Dependency tra HTTP " + response.statusCode());
                }
                return response.body();
            } finally {
                permits.release();
            }
        }
    }

    static Pair loadPair(LimitedReader reader, URI first, URI second)
            throws InterruptedException, ExecutionException {
        try (var scope = StructuredTaskScope.open(
                config -> config.withTimeout(Duration.ofSeconds(2)))) {
            var a = scope.fork(() -> reader.get(first));
            var b = scope.fork(() -> reader.get(second));

            scope.join();
            return new Pair(a.get(), b.get());
        }
    }

    public static void main(String[] args)
            throws InterruptedException, ExecutionException {
        if (args.length != 2) {
            System.out.println("Can hai URL cua cung dependency");
            return;
        }

        try (HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofMillis(500))
                .build()) {
            LimitedReader reader = new LimitedReader(client, 8);
            Pair result = loadPair(reader, URI.create(args[0]), URI.create(args[1]));
            System.out.println("Do dai hai body: "
                    + result.first().length() + ", " + result.second().length());
        }
    }
}
```

Compile with JDK 27:

```shell
javac --enable-preview --release 27 BoundedIoDemo.java
```

If you have prepared a local service with two endpoints returning small payloads with HTTP 2xx, you can run:

```shell
java --enable-preview BoundedIoDemo "http://localhost:8080/profile" "http://localhost:8080/progress"
```

The two URLs are practice example addresses; the program does not start those endpoints itself. Successful output prints the lengths of the two bodies and depends on the content the service returns. If an endpoint is unavailable, fails to connect, or exceeds timeout, the program reports the corresponding exception via the group outcome.

### Where Are Responsibilities Placed?

- `loadPair` owns the scope and the two branches of a single request execution.
- `LimitedReader` owns the dependency-call budget; it must be reused across requests in a server application.
- `HttpClient` is reused and closed by the component that created it, after uses have completed. Creating a client per call generally loses connection-reuse benefits; see [HttpClient connection management](https://docs.oracle.com/en/java/javase/27/docs/api/java.net.http/java/net/http/HttpClient.html).
- `finally` releases the permit across success, HTTP error, I/O error, and interrupt after acquisition.

`main` only performs one pair of calls, so by itself it does not generate enough load to observe all eight permits. On a server, multiple concurrent `loadPair` calls must receive the same `reader` for the gate to cap total load as designed. If the two URLs belong to two dependencies with independent budgets, use two separate readers.

### Scope of Guarantees in the Example

At most eight calls going through the same reader hold permits concurrently. With `BodyHandlers.ofString()`, the body has been fully received into a string when the HTTP response is returned; see [body handlers](https://docs.oracle.com/en/java/javase/27/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html).

The example assumes small bodies and does not cap body size itself. The two resulting strings remain in `Pair` even after permits are released. Therefore, this semaphore is not a bound on the program's total memory.

If switching to a streaming body, do not release the permit and return an open stream to the caller while still intending to count body-reading duration inside that budget. Define clearly who reads, who closes the stream, and when the permit is released. Receiving headers does not mean a streaming response's resources have been freed.

## 7. Splitting Timeouts by Stage

The values in the example serve different roles:

| Setting | Illustrative Value | Work Bounded |
| --- | --- | --- |
| Permit wait | 150 ms | Waiting for permission to start the HTTP operation |
| Connect timeout | 500 ms | Establishing a new connection when needed |
| Request timeout | 1 second | Executing one HTTP request per client contract |
| Scope timeout | 2 seconds | Group budget from scope opening |

`connectTimeout` does not replace request timeout: when an existing connection is reused, the new-connection establishment limit has no effect. See [`HttpClient.Builder.connectTimeout`](https://docs.oracle.com/en/java/javase/27/docs/api/java.net.http/java/net/http/HttpClient.Builder.html).

In JDK 27, the request timeout contract covers at least up to creating the `HttpResponse`, including acquiring a connection and receiving headers; the JDK's built-in implementation applies the timeout until the body subscriber completes. See [`HttpRequest.Builder.timeout`](https://docs.oracle.com/en/java/javase/27/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html).

Semaphore wait occurs before `client.send`, so it is not automatically subtracted from the one-second request timeout. Scope timeout counts from scope opening and can cancel while a branch is still waiting for a permit or performing I/O.

When an application has an end-to-end deadline, budgeting should consider **remaining time**. For instance, with 120 ms left, it makes no sense to wait a full 150 ms for a permit and then grant a full request timeout. One option is capping each step by the smaller of the step's budget and the remaining deadline; if budget is already exhausted, stop before initiating a new call. When measuring elapsed time within one JVM, a monotonic clock like `System.nanoTime()` is more appropriate than subtracting wall-clock timestamps.

Do not add up all timeouts in the table to derive a return-time guarantee. Group timeout and cleanup duration can overlap or continue after the group already has a failure outcome.

## 8. Group Cancellation Must Penetrate Resource-Waiting Layers

Suppose branch A reports an error while B is still waiting for a permit:

```text
A reports error
    → Group policy cancels remaining branches
    → Thread running B receives interrupt
    → B's tryAcquire exits with InterruptedException
    → B does not release permit since it never acquired one
    → Scope waits for child threads to finish
```

If B already acquired a permit and is in `send`, that branch exits the HTTP call and runs `finally` to release the permit. Do not catch `InterruptedException` and keep acquiring or retrying as a normal call.

With `open()` and the configuration used in the example, the group requires all tasks to succeed; a failure on one branch causes `join()` to throw `ExecutionException`, while `close()` completes waiting for child threads. A scope timeout does not turn cleanup into an instantaneous step either. See [scope lifecycle and cancellation](https://docs.oracle.com/en/java/javase/27/core/structured-concurrency.html).

### Releasing a Local Permit Does Not Prove the Server Stopped

When `send` is interrupted, the default `HttpClient` implementation attempts to cancel the HTTP exchange, but does not guarantee when cancellation takes effect. The request may already have been sent, the server may still be processing, and transport resources may be freed asynchronously. See [`HttpClient.send` contract](https://docs.oracle.com/en/java/javase/27/docs/api/java.net.http/java/net/http/HttpClient.html).

Thus, eight permits caps local work managed by the reader, not proof that the server never has more than eight operations continuing after cancellations. A data-mutating request also does not roll back automatically just because the client side was interrupted.

If hard limits are required on the provider side, the dependency or gateway must enforce appropriate limits. Client-side caps and deadlines still reduce load, but cannot completely replace server-side mechanisms.

## 9. When the Dependency Is a Database

With JDBC, a `DataSource` can be an implementation creating regular connections or a pooling implementation; declaring type `DataSource` does not automatically mean a bounded pool is present. See [`DataSource` implementation types](https://docs.oracle.com/en/java/javase/27/docs/api/java.sql/javax/sql/DataSource.html).

When using a pool capped at 20 connections and all DB access passes through that pool, the pool itself is the connection-control gate. Do not add a 20-permit semaphore just to duplicate the same limit. An extra limit makes sense only if it expresses a different budget, such as allowing at most four heavy queries concurrently.

Example of a JDBC task managing its own resources:

```java
static int countCompleted(javax.sql.DataSource dataSource, long learnerId)
        throws java.sql.SQLException {
    String sql = "SELECT COUNT(*) FROM completed_lessons WHERE learner_id = ?";

    try (var connection = dataSource.getConnection();
         var statement = connection.prepareStatement(sql)) {
        statement.setQueryTimeout(1);
        statement.setLong(1, learnerId);

        try (var result = statement.executeQuery()) {
            if (!result.next()) {
                throw new java.sql.SQLException("Thieu dong ket qua COUNT");
            }
            return result.getInt(1);
        }
    }
}
```

This snippet assumes a `completed_lessons` table, driver, and configured `DataSource` exist. It illustrates the lifetime of connection, statement, and result set, and does not create a pool or schema itself. Do not pass a single `Connection` obtained by the parent to multiple branches just to bypass pool limits; define transaction needs and ownership of each connection clearly.

With pooling, closing the `Connection` handle returns reusability to the pool instead of forcing physical connection closure each time. See [`PooledConnection` mechanism](https://docs.oracle.com/en/java/javase/27/docs/api/java.sql/javax/sql/PooledConnection.html).

Distinguish time spent borrowing a connection from query execution time. `setQueryTimeout(1)` bounds statement execution time per JDBC, not pool wait time. Cancellation capability, result-set reading, and timeout support must be verified against the specific driver; see [`Statement.setQueryTimeout`](https://docs.oracle.com/en/java/javase/27/docs/api/java.sql/java/sql/Statement.html).

If the DB allocates a 100-connection budget to the application and there are five instances, configuring 20 per instance already uses up that assumed budget. Background jobs, operational tools, additional replicas, and other applications must also be considered before picking practical numbers.

## 10. Fewer OS Threads Does Not Mean Less Backlogged Work

A semaphore limits holders of permits, but does not automatically cap the number of virtual threads created to wait. Bounded waiting ends each individual wait, yet an overly large surge of incoming requests can still increase memory, object count, and scheduler pressure.

For an API processing thousands of items, add limits on per-request fan-out, admitted requests, or batch size. Creating a million tasks and letting most of them wait on eight permits still creates a massive queue, merely represented as waiting tasks.

This can be organized in layers:

```text
Bounded admission
    → Bounded branches per request
    → Per-dependency concurrency gate
    → I/O operation timeout
    → Dependency limits
```

Each layer must have a clear purpose. Stacking multiple queues without tracking wait time can cause requests to exhaust their deadlines before useful work begins.

### Retries Also Consume the Same Budget

A request retrying three times can generate more work than a normal request. If a dependency is overloaded, retrying immediately on every branch can amplify load right when the system needs relief.

If business logic requires retries, cap retry attempts and total deadline, and route each attempt through the dependency's gate. Typically do not hold an I/O permit while merely sleeping for backoff; when retrying, re-acquire permission under the same policy. Do not retry once the group has been cancelled, and retry only operations whose semantics safely allow re-execution.

## 11. Choosing Limit Levels Through Observation

Do not raise permit counts simply because many virtual threads are waiting. When a dependency is saturated, increasing concurrency can make each operation slower, causing the whole request group to retain memory longer.

Useful metrics for choosing and tuning budgets:

| Metric | What to Analyze |
| --- | --- |
| Permits currently held | Is the limit frequently hit? |
| Permit wait time and rejection count | Is the budget too small or is arrival rate exceeding processing capacity? |
| I/O latency after admission | Does the dependency slow down as concurrency increases? |
| Timeouts, HTTP 429/503, connection errors | Are external quotas or capacity being exceeded? |
| Connections borrowed and waiting on pool | Is the DB bottlenecked on connections or on queries? |
| Memory, CPU, and waiting task count | Has the bottleneck shifted back into the application? |
| Time from cancellation request to termination | Are tasks and drivers responding to cancellation fast enough? |

Averages fail to reflect long-tail waiting requests; inspect appropriate latency percentiles as well. When scaling instance count or changing branches per request, re-evaluate total outbound load.

For the learner dashboard, a clear design keeps scopes per-request, readers shared per-dependency, connection pools aligned to DB budgets, and deadlines propagated end-to-end. Virtual threads then help execute abundant I/O-bound work, while actual load remains governed by the resources the application consumes.
