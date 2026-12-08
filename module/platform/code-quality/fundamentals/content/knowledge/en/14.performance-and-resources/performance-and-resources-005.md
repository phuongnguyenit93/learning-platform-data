# Resource Lifecycles and Signs of Leaks

A Java order-processing service might run fine for the first few minutes, yet after several hours start reporting "unable to acquire database connection" even though CPU is nowhere near overloaded. A reporting tool might read data accurately yet gradually become unable to open any more files. A background program might finish its work yet fail to exit because threads it created were never stopped.

These scenarios point to a **resource lifecycle** problem: a resource is created or borrowed but not returned at the right time, or it is held longer than actually needed.

In the **Performance and Resources** chapter of `CODE_QUALITY_FUNDAMENTALS`, this lesson explains how to manage lifecycles, determine **who owns the responsibility to release**, spot signs of leaks, and use evidence to diagnose them. This is a key factor determining whether source code is **reliable, understandable, and easy to change**: a feature running correctly once is not enough if each run silently consumes additional finite resources.

After this lesson, you will be able to distinguish resource leaks from legitimate usage growth, use `try-with-resources` in Java, understand when `close()` returns a connection to a pool, manage `ExecutorService`, design ownership contracts, and pick suitable metrics and tests.

## 1. What Are the Stages of a Resource Lifecycle?

Here, a **resource** is an object or system capability with **finite cost** that may require an explicit release operation. Examples: open files, sockets, database connections, transactions, thread pools, subscriptions, or buffers holding large data.

A typical lifecycle:

1. **Acquire / Open:** Allocate or borrow the resource from the system or a pool.
2. **Use:** Perform permitted operations while the resource remains valid.
3. **Release / Close:** Close, return to pool, unsubscribe, or stop work—even if the task fails.
4. **Observe / Verify:** Confirm release succeeds and track resource limits during real execution.

```mermaid
flowchart TD
    A["Start operation"] --> B["Allocate / borrow resource"]
    B -->|Success| C["Use"]
    B -->|Failure| F["Handle acquisition error"]
    C -->|Completed| D["Release / return"]
    C -->|Exception / cancel| D
    D --> E["Complete or report error appropriately"]
```

**A resource may need closing without ever being used successfully.** For example, right after opening a file, parsing discovers invalid formatting; the file handle must still be closed. Placing `close()` only at the end of the happy path lets early `return`s, `throw`s, or mid-way errors skip it.

### What Is a Leak?

A **resource leak** occurs when a resource that is no longer needed remains occupied or is not released according to its contract. Consequences can include exhausting connections, file descriptors, threads, memory, or external service quotas.

Distinguish carefully:

| Symptom | Meaning | Definitely a Leak? |
| --- | --- | --- |
| Active connections rise with load then drop once requests finish | Resource serves legitimate work | No |
| Borrowed connections climb steadily and do not return to the pool after requests finish | Possible forgotten return or hung tasks | **Suspicious**, investigate |
| Heap grows as a new cache warms up, then stabilizes | Retaining data to serve future reads | Not necessarily |
| Heap after repeated load cycles climbs higher because old data remains referenced | Possible heap memory leak retaining unneeded objects | **Suspicious** |
| Thread count does not drop after background work finishes | Executor, timer, or task may not have been stopped | **Suspicious** |
| A single file read is slow due to large input | May simply reflect input size or I/O | Insufficient evidence of a leak |

Do not diagnose from a single isolated reading. Interpret metrics in the **context of load, resource limits, pooling behavior, and observation duration**.

## 2. Java GC Does Not Replace the Responsibility to Close Resources

Java has a **garbage collector (GC)** to reclaim memory of unreachable objects. However, GC is **not** a reliable lifecycle mechanism for all off-heap or external resources.

For example:

- `FileInputStream` holds resources tied to an OS open file.
- `Socket` holds a network connection along with kernel resources.
- A JDBC `Connection` typically represents a connection that must be closed or returned to the pool.
- `ExecutorService` can keep worker threads alive along with queued tasks.
- Listeners or subscriptions can retain references to other objects, preventing GC from collecting them.

**Never write code relying on GC to close resources on time.** Collection timing is non-deterministic relative to business release needs. An object that is still referenced may not even become eligible for collection.

### Two Categories of Leaks to Separate

| Category | Nature | Examples |
| --- | --- | --- |
| **Off-heap resource leak** | Finite resources not closed/returned per lifecycle | File handles, sockets, connections, threads |
| **Retaining unneeded heap objects** | Objects remain reachable so GC cannot free them | Unbounded `static Map`, unremoved listeners, unbounded caches |

The two can interact: an unstopped executor can retain threads, tasks, closures, and entire object graphs; an unreturned connection can hold buffers and tracking objects. Yet **heap usage alone does not fully reflect open file handles, sockets, or external connections**.

## 3. Who Is Responsible for Releasing? Resource Ownership Rules

One of the hardest parts is deciding **who has the right to close and who must close**. Practical rule:

> **The component that acquires a resource is usually responsible for releasing it**, unless the API explicitly transfers ownership to another party.

Examples:

- A method that calls `Files.newBufferedReader(path)` itself: that method should close the reader before returning the computed result.
- A method receiving an `InputStream` from its caller: it should not automatically close the stream if the contract says the caller retains ownership.
- A repository calling `dataSource.getConnection()`: it must normally `close()` the borrowed connection within the same scope, unless an external transaction framework manages connections differently.
- An application creating a shared thread pool at startup: the application lifecycle manager is responsible for stopping the pool, not each individual task submitting work.
- An API returning a `Stream<String>` backed by an open file: if it intentionally transfers ownership outward, the caller must know to call `close()`.

| Transfer Pattern | Example | Release Responsibility |
| --- | --- | --- |
| **Created & used internally** | `readReport(Path)` opens reader and processes it | `readReport` |
| **Borrowed reference** | `parse(InputStream stream)` reads caller-provided stream | Depends on contract; usually caller keeps responsibility |
| **Ownership transfer** | `openLines(Path)` returns a file-backed stream | Caller receives ownership and must close |
| **Shared resource** | Application-wide `ExecutorService` | Pool lifecycle manager |
| **Pool** | `DataSource` loans a connection temporarily | Borrower closes the *logical handle*; pool owner manages the pool |
| **Subscription** | `registerListener(listener)` returns a handle | Subscriber cancels handle when no longer needed |

**Avoid ambiguous ownership:** When a method accepts or returns a closeable resource, Javadoc or the API contract should state **whether it closes the resource or not**. If two places close it, you risk "resource already closed" errors; if neither closes it, you get a leak.

Some classes make `close()` idempotent, yet not every `AutoCloseable` guarantees this. Do not rely on "closing twice is probably harmless" as a substitute for an ownership contract.

## 4. Java `try-with-resources`: Closing Properly on Both Success and Failure Paths

Java provides **try-with-resources** syntax for objects implementing `AutoCloseable`. `Closeable` also extends `AutoCloseable`, so standard streams and readers work with this construct.

### 4.1. A Leak-Prone Pattern

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

long countLines(Path path) throws IOException {
    BufferedReader reader =
            Files.newBufferedReader(path, StandardCharsets.UTF_8);

    long count = 0L;
    String line;

    while ((line = reader.readLine()) != null) {
        count++;
    }

    reader.close(); // Skipped if readLine() throws IOException.
    return count;
}
```

This snippet **illustrates a bug**: when `readLine()` throws an exception, execution bypasses `reader.close()`. Under frequent runs, unclosed files can accumulate OS resource exhaustion.

### 4.2. Fixing by Tying Lifecycle to Scope

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Objects;

final class ReportLineCounter {
    static long countNonBlankLines(Path path) throws IOException {
        Objects.requireNonNull(path, "path");

        try (BufferedReader reader =
                     Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
            long count = 0L;
            String line;

            while ((line = reader.readLine()) != null) {
                if (!line.isBlank()) {
                    count = Math.addExact(count, 1L);
                }
            }

            return count;
        }
    }
}
```

This is a complete Java 17 example for the line-counting task. When the `try` block exits, Java invokes `close()` on the reader **even on `return` or exceptions**. Using `Math.addExact` catches integer overflow instead of letting counters wrap silently; exceeding `long` here is unrealistic, yet the operation demonstrates explicit overflow handling.

**What is guaranteed:** the reader is requested to close per `try-with-resources` semantics. If `close()` itself throws `IOException`, that exception can still propagate. "Using try-with-resources" **does not automatically prove** I/O operations always succeed or that closing cannot fail.

### 4.3. Multiple Resources: Closed in Reverse Opening Order

When declaring multiple resources in the same `try`:

```java
try (Resource first = openFirst();
     Resource second = openSecond()) {
    use(first, second);
}
```

`Resource`, `openFirst`, `openSecond`, and `use` are illustrative names here. Java closes **`second` first, then `first`**. If initializing `second` fails, the already-opened `first` is still closed according to the rule.

With JDBC, this behavior fits cleanly: close `ResultSet`, then `PreparedStatement`, and finally the `Connection` borrowed in scope.

### 4.4. When Both the Operation and `close()` Throw Errors

Suppose reading a file fails, and closing the file also fails. `try-with-resources` preserves the primary exception from the `try` body; the exception from `close()` is typically attached as a **suppressed exception**, readable via `Throwable.getSuppressed()`.

```java
try (AutoCloseable resource = openResource()) {
    processResource(resource);
} catch (Exception exception) {
    // Both the primary error and suppressed exceptions can aid investigation.
    for (Throwable suppressed : exception.getSuppressed()) {
        // Record according to the application's safe logging policy.
    }
    throw exception;
}
```

`openResource()` and `processResource()` are illustrative names to clarify semantics, not complete production code. When debugging, do not ignore suppressed exceptions because they can reveal **problems during resource release**. At the same time, avoid logging sensitive data that might appear in exception messages.

## 5. JDBC: Closing a Borrowed Connection vs. Closing the Pool

A connection pool creates and manages a set of connections to a database. Calling `dataSource.getConnection()` usually returns a **logical connection/handle**. Calling `close()` on that handle typically returns the connection to the pool for another request to reuse; it does not necessarily close the underlying physical network socket.

### 5.1. Code That Easily Exhausts the Pool

```java
Connection connection = dataSource.getConnection();
PreparedStatement statement = connection.prepareStatement(
        "SELECT order_id FROM orders WHERE customer_id = ?");
statement.setString(1, customerId);
ResultSet results = statement.executeQuery();

// Read data...
// Fails to close results, statement, and connection on all execution paths.
```

In this snippet, `dataSource` and `customerId` are assumed available. If called per request without returning connections, the pool can run out of available connections. Users then suffer connection-acquisition timeouts even though individual queries might be very fast.

### 5.2. Closing According to Actual Transaction Scope

The example below assumes the repository **borrows a connection itself for an independent read operation**, rather than receiving a connection managed externally by a transaction framework:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import javax.sql.DataSource;

record OrderSummary(String orderId, long totalVnd) {}

final class JdbcOrderQueries {
    static List<OrderSummary> findByCustomer(
            DataSource dataSource, String customerId) throws SQLException {
        Objects.requireNonNull(dataSource, "dataSource");
        Objects.requireNonNull(customerId, "customerId");

        String sql = """
                SELECT order_id, total_vnd
                FROM orders
                WHERE customer_id = ?
                ORDER BY order_id
                """;

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setString(1, customerId);

            try (ResultSet rows = statement.executeQuery()) {
                List<OrderSummary> results = new ArrayList<>();

                while (rows.next()) {
                    results.add(new OrderSummary(
                            rows.getString("order_id"),
                            rows.getLong("total_vnd")));
                }

                return List.copyOf(results);
            }
        }
    }
}
```

`ResultSet`, `PreparedStatement`, and `Connection` are released according to their `try` block scopes. Even if reading a row fails or building the result throws, cleanup still runs.

**Key ownership boundaries:**

- `JdbcOrderQueries` borrows a connection and returns it via `close()`.
- `DataSource` / the connection pool is normally managed by the application, container, or framework—**not** closed whenever a repository method returns.
- If a transaction framework **already supplies and manages the connection**, the repository must follow the framework's contract; manually fetching or closing connections in the wrong place can break transactions.

This example also materializes all results into a `List`. If a query returns huge row counts, avoiding connection leaks alone is not enough: a huge list can exhaust heap. In that case, design pagination or streaming with an explicit connection lifecycle.

### 5.3. Signs of Abnormal Pool Retention

Useful pool metrics (depending on the pool library) include:

- **Active/borrowed** connections count;
- **Idle** connections count;
- Request **wait time to borrow a connection** and timeout count;
- How long each connection stays borrowed;
- Number of long-running transactions or unfinished queries.

If `active` climbs steadily toward the limit while request completion rate drops, connections may not be getting returned. However, slow queries, transactions holding locks too long, or overload beyond capacity can look similar. **Increasing pool size may only mask symptoms** and put more load on the database; find the root cause first.

Some pools feature **leak detection** that warns when a connection is held beyond a threshold. Treat that as an investigation signal, not conclusive proof of a leak: an unusually long legitimate task can also trigger the warning.

## 6. Streams and Resources with Hidden Lifecycles

Some Java APIs look like pure collection operations while actually holding underlying resources. For instance, `Files.lines(path)` returns a `Stream<String>` reading from a file. That stream **must be closed** after use.

### 6.1. Code That Easily Forgets to Close

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

long count(Path path) throws IOException {
    return Files.lines(path).filter(line -> !line.isBlank()).count();
}
```

Although brief, this snippet lacks `try-with-resources`; it does not ensure the stream is closed when the method exits. `Files.lines` opens a filesystem resource, unlike a pure in-memory collection `Stream`.

### 6.2. Proper Practice: Close the Stream After the Terminal Operation

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.stream.Stream;

final class StreamReportCounter {
    static long countNonBlankLines(Path path) throws IOException {
        try (Stream<String> lines =
                     Files.lines(path, StandardCharsets.UTF_8)) {
            return lines.filter(line -> !line.isBlank()).count();
        }
    }
}
```

One important detail: `Files.lines` can encounter I/O errors while **the stream is being consumed**. When that happens, errors may be wrapped in `UncheckedIOException` (a runtime exception), rather than appearing solely as the declared `IOException` on the signature. API error contracts must reflect actual usage.

### 6.3. Returning a Stream Outward: Who Closes It?

```java
Stream<String> openLines(Path path) throws IOException {
    return Files.lines(path);
}
```

Here, the method **transfers stream-closing responsibility to the caller**. If you intentionally design an API this way, document clearly that the caller must call `close()`, and every call site must use `try-with-resources`.

If lazy processing is not required, a method that opens, consumes, closes, and returns the **computed value** offers a much safer lifecycle contract. Avoid returning a `Stream` tied to an open connection, reader, or file just to save a few lines while hiding a resource that must be released.

## 7. `ExecutorService`, Threads, and Background Tasks: Shut Down by the Right Owner

I/O resources are not the only ones with lifecycles. An `ExecutorService` can create threads and task queues. If an application spins up a new pool per request without shutting it down, thread counts and associated resources can steadily accumulate.

### 7.1. Code Prone to Thread Leaks

```java
void handleRequest(Runnable task) {
    ExecutorService pool = Executors.newFixedThreadPool(2);
    pool.submit(task);
    // Never shut down: the pool can keep worker threads alive.
}
```

This snippet assumes `ExecutorService` and `Executors` are imported. In Java 17, `ExecutorService` is **not** `AutoCloseable` for `try-with-resources` as in newer Java versions. Use lifecycle APIs such as `shutdown()` and `awaitTermination()` with appropriate semantics.

### 7.2. Shared Pools Need Shutdown Hooks in the Application Lifecycle

One approach is creating the pool at startup, passing it to components that submit work, and stopping it when the application shuts down.

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.TimeUnit;

final class ExecutorLifecycle {
    static void stop(ExecutorService executor) {
        executor.shutdown(); // Rejects new tasks.

        try {
            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                executor.shutdownNow(); // Attempts to stop running tasks.
                if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                    // Operations should log tasks that failed to stop.
                }
            }
        } catch (InterruptedException interrupted) {
            executor.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }
}
```

`shutdown()` lets already-submitted tasks proceed per the executor's mechanics. `shutdownNow()` attempts to interrupt active tasks and returns unstarted ones, yet **does not guarantee** every task stops immediately: tasks may ignore interrupts or block in uninterruptible I/O.

Therefore, **shutdown points** and **cancellation policies** belong to the application lifecycle. An individual task must never shut down a shared executor upon completion while other tasks still use it.

When running inside a managed framework, follow the framework's lifecycle rather than creating unmanaged pools unknown to the container.

### 7.3. Listeners, Subscriptions, and `ThreadLocal` Can Also Retain Resources

Some leaks do not pass through a traditional `close()`:

- **Unremoved listeners:** an event emitter holds references to listeners, which hold references to many other objects, keeping them reachable.
- **Uncancelled scheduled tasks:** periodic jobs keep running even after a screen or session ends.
- **`ThreadLocal` on thread pools:** values stay attached to long-lived threads; without `remove()` at scope exit, data can survive across requests or leak context between callers.

Example of cleaning up `ThreadLocal`:

```java
private static final ThreadLocal<String> REQUEST_CONTEXT = new ThreadLocal<>();

static void handle(String requestId, Runnable action) {
    REQUEST_CONTEXT.set(requestId);
    try {
        action.run();
    } finally {
        REQUEST_CONTEXT.remove();
    }
}
```

This snippet sits **inside a Java class**. `finally` clears the value even if `action.run()` throws. Still, code using `ThreadLocal` must account for inheritance or context propagation across threads; values do not automatically transfer across every `CompletableFuture` or executor.

## 8. Test Resource Lifecycles Instead of Only Testing Outputs

A unit test can return the exact right data even when resources are left open. Thus, where ownership is explicit, test **both behavior and release**.

### 8.1. Integration Test: Real File Handled Properly

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class ReportLineCounterTest {
    @TempDir
    Path directory;

    @Test
    void countsNonBlankLines() throws Exception {
        Path report = directory.resolve("report.txt");
        Files.writeString(
                report,
                "ORD-1\n\nORD-2\n",
                StandardCharsets.UTF_8);

        assertEquals(2L, ReportLineCounter.countNonBlankLines(report));
    }
}
```

This test verifies reading a real filesystem file. However, **checking the count alone does not prove** the reader closes on all error paths; inspect the code and add lifecycle-focused tests where risk is high.

### 8.2. Unit Test: Resource Closes Even When the Task Fails

A fake resource can record closure to verify the contract:

```java
final class CloseProbe implements AutoCloseable {
    private boolean closed;

    boolean isClosed() {
        return closed;
    }

    @Override
    public void close() {
        closed = true;
    }
}

final class ProbeWorker {
    // Contract: this method takes ownership and closes probe.
    static void process(CloseProbe probe, boolean simulateFailure) {
        try (probe) {
            if (simulateFailure) {
                throw new IllegalStateException("Simulated failure");
            }
        }
    }
}
```

In Java 9 and later, `try (probe)` is valid when `probe` is final or effectively final. This code uses Java 17.

```java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

class ProbeWorkerTest {
    @Test
    void closesOnSuccess() {
        CloseProbe probe = new CloseProbe();

        ProbeWorker.process(probe, false);

        assertTrue(probe.isClosed());
    }

    @Test
    void closesOnFailure() {
        CloseProbe probe = new CloseProbe();

        assertThrows(IllegalStateException.class,
                () -> ProbeWorker.process(probe, true));

        assertTrue(probe.isClosed());
    }
}
```

The second test confirms the failure path still calls `close()`. Similar tests can use spies/fakes for connections or HTTP response bodies, keeping in mind that **a fake proves your code called `close()`**, while integration tests verify the real pool reclaimed the connection or the external system released properly.

**Note:** The fake resource only toggles a boolean; it needs no real file handle or socket. That is intentional so unit tests stay fast and isolate closing responsibility.

### 8.3. Reproducing Leaks Under Realistic Conditions

If you suspect connection leaks on failing requests, write an integration test repeating deliberately failing calls and observe:

- Whether active connections return to baseline after requests finish;
- Whether connection wait time grows abnormally;
- Whether any exception gets swallowed, bypassing cleanup paths.

Do not require connections to drop **to 0** if the pool maintains idle connections; read metrics in terms of **active/borrowed vs. idle/total** and pool configuration.

For off-heap resources, inspect **OS/process metrics** or specialized indicators; a test looking only at heap can miss leaked file handles or sockets.

## 9. Spotting Leaks in Operations: Watch Trends, Not a Single Snapshot

Over time, metrics help detect warning signs before resources run out.

| Resource | Metrics or Symptoms to Watch | What to Distinguish |
| --- | --- | --- |
| **JDBC pool** | Active connections, borrow duration, wait timeouts | Forgotten return vs. slow queries/transactions? |
| **File descriptors / handles** | Continuously rising open handles, failing to open files/sockets | Handles serving active load vs. forgotten? |
| **Threads** | Thread count growing per request, app refuses to exit | Shared pool vs. unstopped per-request pools? |
| **Heap** | Post-GC used heap climbing across load cycles; `OutOfMemoryError` | Valid cache/queue vs. unbounded object retention? |
| **Native/off-heap memory** | RSS/native memory rising unexplained by heap | Direct buffers, native libraries, or background resources? |
| **Sockets/network** | Open connections, abnormal socket states, timeouts | Designed connection pool vs. unclosed sockets? |
| **Tasks/queues** | Growing queues, slow completions, pending work not draining | Arrival exceeding capacity vs. stuck tasks? |

One symptom can have multiple causes. For instance, `OutOfMemoryError` does not always mean a heap leak; it can result from processing too large a batch at once, an undersized heap, or off-heap limits. Similarly, an exhausted connection pool can stem from **legitimate high load** or slow queries rather than missing `close()`.

### Evidence-Based Investigation Workflow

1. **Identify the constrained resource.** Heap, file handles, connections, threads, or task queue?
2. **Record initial state and load.** Request rate, workload type, configured limits?
3. **Reproduce under controlled volume.** Repeat the same workload and observe after work completes.
4. **Separate load peaks from unreturned resources.** Check `active` vs. `idle`, post-GC heap, and remaining handles/threads.
5. **Find the owner and cleanup path.** Match acquire sites with `close/shutdown/unsubscribe/remove`; check exception and cancellation branches.
6. **Use appropriate tools.** Java Flight Recorder (JFR), heap dumps, thread dumps, profilers, pool JMX/metrics, OS handle/socket utilities.
7. **Fix the root cause and re-verify.** Measure before/after on the same workload, add regression tests, and monitor risk thresholds.

**Never use `System.gc()` as a leak fix.** Calling it does not replace closing contracts, does not guarantee immediate reclamation, and does not fix pools, streams, or threads held past their lifecycle.

### A Diagnostic Scenario

A reporting service has a pool of at most 20 connections. After 20 report download requests are cancelled mid-flight, new requests begin timing out waiting for connections. Metrics show `active = 20` and `idle = 0` even though all 20 prior requests have stopped.

Initial hypothesis: the report cancellation path **does not return connections**. Inspect cancellation handling, when `ResultSet/Statement/Connection` are closed, and whether background tasks still hold connections.

If fixing code to close connections in `finally` or `try-with-resources` at the right boundary makes `active` drop once load finishes, that supports the hypothesis. Even then, check for hung queries, long-open transactions, and pool behavior before concluding definitively.

## 10. Resource Limits Are Part of Reliability Design

Closing resources properly is necessary, yet the system must also decide **how many resources may be used concurrently**.

Additional safeguards:

- **Concurrency limits:** use appropriate pools or semaphores to prevent opening too many connections/sockets at once.
- **Time limits:** timeouts when borrowing connections, reading data, or calling external services, aligned with business needs and API contracts.
- **Data volume limits:** pagination, streaming, or chunking for large datasets; avoid collecting unbounded results into a `List`.
- **Backpressure:** when producers create work faster than consumers process it, bound queues or throttle upstream sources.
- **Cancellation:** define how tasks, streams, queries, and connections stop/close when a request is cancelled.
- **Valid periodic cleanup:** caches or subscriptions need explicit expiration, eviction, and unsubscription policies.

**Key trade-off:** closing physical connections after every task can raise reconnection overhead; connection pools enable reuse while requiring two lifecycles to be managed correctly: **the per-operation borrowed handle** and **the application's pool**. The goal is not "hold zero resources", but **hold the right resources, in the right amount, for the right duration**.

If a cache is designed to hold at most 5,000 items or retain entries for a fixed TTL, memory rising to that ceiling and stabilizing can be completely normal. By contrast, an unbounded cache with ever-new keys and no eviction lets the object graph grow indefinitely. Define capacity limits, TTLs, and acceptable staleness bounds explicitly.

## 11. Common Misconceptions

| Misconception | More Accurate Understanding |
| --- | --- |
| "Java has GC, so resources cannot leak." | GC mainly manages heap; files, sockets, connections, and threads need explicit lifecycle contracts. |
| "`final` means the object will be released properly." | `final` only prevents reassigning the variable/reference; it never calls `close()`. |
| "Calling `close()` on a JDBC connection always closes the physical socket." | With pooling, `close()` normally returns the logical handle to the pool. |
| "Using `try-with-resources` eliminates I/O errors." | It ensures closing across all paths; reading, writing, or closing can still fail. |
| "Closing at the end of a method is enough." | Early `return`, exceptions, or task cancellation can bypass trailing close statements. |
| "`Collections.unmodifiableList` and caches are leaks." | Not automatically; inspect lifecycles, capacity bounds, and release behavior. |
| "Once `ExecutorService` finishes a task, threads disappear immediately." | Executors can keep worker threads alive waiting for future tasks; manage shutdown explicitly. |
| "If the pool runs out, just increase the pool size." | Can mask forgotten closes, slow queries, or database limits; investigate first. |
| "Stable heap means no leaks." | File handles, sockets, threads, or connections can leak outside the heap. |
| "Passing a test once is enough." | Leaks often appear only under repeated load, failures, timeouts, or mid-flight cancellations. |

## 12. Code Review Checklist

When reviewing code that opens files, uses JDBC, spawns threads, or registers listeners, check:

1. **Who acquires the resource?** Is there an explicit owner responsible for releasing it?
2. **Do all exit paths release?** Normal completion, early `return`, exceptions, timeouts, cancellation, and failed initialization.
3. **Is the right mechanism used?** `try-with-resources`, `finally`, lifecycle hooks, `shutdown`, unsubscribe, or `ThreadLocal.remove`.
4. **Is closing scoped properly?** Do not close caller-owned connections/streams; do not shut down a shared pool from a child task.
5. **Are resources retained through callbacks or lazy streams?** Does a return value hide an open file handle or connection?
6. **Are time and capacity bounded?** Pools, timeouts, task counts, caches, queues, and result sizes.
7. **Is there test evidence?** Do error-path and cancellation tests check closing/return behavior?
8. **Are operational metrics present?** Active vs. idle connections, handles, threads, heap/off-heap, and pending tasks.
9. **Are leaks distinguished from valid usage?** Did usage grow due to load or forgotten releases?
10. **Is ownership documented in the API?** Do callers know when they must call `close()` and when they must not?

## 13. Self-Check Exercises

**Question 1.** A method opens a `BufferedReader`, reads data, and calls `close()` after the loop. What can happen if `readLine()` throws an exception?

*Hint:* Execution skips `close()`. Use `try-with-resources` so closing is requested when leaving scope.

**Question 2.** When calling `Files.lines(path).count()` without assigning the stream to a variable, does it still need closing?

*Hint:* Yes. `Files.lines` holds file-backed resources. Use `try (Stream<String> lines = Files.lines(path)) { ... }`.

**Question 3.** A repository borrows a connection from a pool without calling `close()`. Why can the pool run out of connections even when GC runs frequently?

*Hint:* The pool needs the handle explicitly returned. GC does not replace timely connection-return contracts and does not guarantee request-scoped cleanup.

**Question 4.** A service returns `Stream<Order>` from a database query. Who closes the `ResultSet` and `Connection` once the caller finishes reading?

*Hint:* The contract must specify this explicitly. If the stream holds an open query/connection, the caller needs a way to `close()` the stream and the pipeline must release resources properly. Materializing a list or using a scoped callback API can be simpler and safer when data fits.

**Question 5.** Why can a thread pool prevent an application from exiting after all tasks have finished running?

*Hint:* Pool worker threads can stay alive waiting for new tasks; shut down the pool per application lifecycle and handle non-stopping tasks.

**Question 6.** A `static` `Map` stores results per user without bounding user count. What kind of leak could this be?

*Hint:* Retaining unneeded objects on the heap. GC cannot reclaim entries still reachable from the static map. Add capacity/eviction policies or change the data retention contract.

**Question 7.** A pool shows `active = 20/20` while 20 requests run slow queries. Is this proof of a leak?

*Hint:* Not yet. It may be legitimate slow usage. Observe after requests finish, inspect connection hold duration, and verify release paths.

**Question 8.** Why is a unit test checking only line counts insufficient to prove a reader does not leak?

*Hint:* Counts can be right even if closing was forgotten. Inspect the `try-with-resources` structure and add tests targeting exception/close paths, then verify via integration tests where risk warrants.

**Question 9.** Does calling `shutdownNow()` guarantee every thread stops immediately?

*Hint:* No. It attempts to interrupt tasks; tasks may not respond to interruption. You need cancellation, timeout, and monitoring contracts.

**Question 10.** Using `List.copyOf` to make a snapshot and storing a huge list in an unbounded cache—does immutability eliminate unbounded memory growth risk?

*Hint:* No. Immutability prevents unintended mutation, but data still occupies heap as long as the cache holds a reference. Capacity and lifecycle policies are still required.

## Takeaways

**Resource lifecycles are part of the code quality contract.** Every resource must have a clear acquisition point, release point, and ownership rule. In Java, use `try-with-resources` for `AutoCloseable` resources where appropriate, manage connection pools and executors at their proper scope, and control resources held indirectly via streams, callbacks, or caches.

**A sign of a leak is a trend where resources fail to return to baseline after work completes**, not merely a single high reading. Monitor connections, file handles, threads, heap/off-heap memory, and task queues; reproduce under load and inspect error paths before concluding. When resources are held at the right time, in the right amount, and returned by the right owner, source code becomes **more reliable, understandable, and maintainable** as the system grows.
