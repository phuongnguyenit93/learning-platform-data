# Unclosed Connections, Streams, and Resources

## Lesson Objectives

In long-running Java applications, connections, streams, file handles, sockets, channels, and many other resources must be released promptly. If code opens resources without closing them, active resource counts can climb steadily over time. Initially the system continues operating, then begins waiting on connection pools, running out of file descriptors, spawning more threads, retaining buffers, or losing goodput even while CPU is not saturated.

Resource leaks are often hard to catch in a single short run. A bug may surface only when a request fails midway, a client disconnects, a stream is partially read, a transaction throws an exception, or a worker is cancelled. Therefore, reliability testing must observe resource lifecycles across both success and failure paths while collecting enough evidence to pinpoint where resources are retained.

JFR (Java Flight Recorder), heap dumps, and thread dumps offer complementary perspectives during investigation. JFR records activity and events over time; heap dumps reveal objects retained in the heap and their reference paths; thread dumps show where threads are running, waiting, or blocked. Combining them with pool and OS metrics helps isolate root causes rather than merely seeing symptoms.

After this lesson, you will be able to:

- Distinguish resource leaks, object retention, pool exhaustion, and legitimate workload growth.
- Manage the lifecycle of `Connection`, `InputStream`, `OutputStream`, `ResultSet`, `Statement`, sockets, and channels.
- Use `AutoCloseable` and try-with-resources to guarantee resource closure on success or exception.
- Define resource ownership, scope of use, and closure timing.
- Read JFR, heap dumps, and thread dumps to find evidence of leaks or resource waits.
- Design cyclic tests, mid-flight failure tests, and soak tests to uncover resource growth.
- Evaluate recovery of connection pools, goodput, latency, and resource counts after load stops.

## 1. What Is a Resource Leak?

A resource leak occurs when a component opens or acquires a resource and fails to release it when no longer needed. Resources may be heap memory, direct/native memory, file descriptors, sockets, database connections, cursors, transactions, locks, threads, executors, streams, or handles managed by native libraries.

An unreferenced Java object can be reclaimed by the garbage collector if it occupies only heap memory. Yet many off-heap resources must be closed explicitly. Never rely on garbage collection or finalization to close sockets, files, or database connections because reclamation timing is non-deterministic and can arrive far too late.

### 1.1. Leaks vs. High Resource Usage

Not all high resource usage is a leak.

- **Legitimate workload growth:** higher concurrency raises active connections or threads, which then drop when load ends.
- **Intentional caching:** heap climbs to a designed cap and stabilizes; eviction runs per policy.
- **Pool warm-up:** a connection pool opens connections up to its configured maximum and reuses them.
- **Object retention:** objects stay referenced longer than intended; this may be a heap leak or an unbounded cache.
- **Resource leak:** resources are never returned or closed after work completes.
- **Pool exhaustion:** the pool runs out of idle elements; this can be a symptom of a leak, overload beyond capacity, or operations holding connections too long.

To identify a leak, observe trends across multiple load cycles and idle windows. If open resources continue growing after workloads stop, or fail to return toward baseline even after requests finish, investigate lifecycle and ownership.

### 1.2. Consequences by Resource Type

| Resource | Consequence When Unreleased |
|---|---|
| Database connection | Pool exhaustion, request waits, timeouts, and dropping goodput |
| HTTP response/body stream | Sockets or connections stay pinned; client-side pool starves for connections |
| File/input/output stream | File descriptor exhaustion, file locks, or incomplete data writes |
| Socket/channel | Growing open sockets, port/descriptor exhaustion, or retained network buffers |
| JDBC `ResultSet`/`Statement` | Cursors or server-side resources linger, holding connections longer |
| Direct/native buffer | Native memory grows even while heap looks stable |
| Thread/executor | Threads grow, context switches and stack memory rise; JVM may struggle to shut down |
| Lock/transaction | Other threads wait; deadlocks or prolonged lock contention |

### 1.3. Leaks Can Surface Late

A single request might leak just one connection. If every request forgets to close and traffic is low, the bug may stay hidden initially. After hours, the pool hits its cap, requests begin waiting, and latency spikes. That is why repeated testing and soak testing are needed instead of relying solely on smoke tests.

## 2. Resource Lifecycle and Ownership

Every resource needs an explicit owner: which component creates it, which component uses it, and which component is responsible for closing it. The core rule is that whichever site creates or receives ownership must define the exact end of the lifecycle.

### 2.1. Resource Ownership

Key principles:

- If a method creates an `InputStream` or `Connection` and hands ownership to the caller, the contract must state clearly that the caller must close it.
- If a method merely borrows a resource passed in by the caller, the method must not close it unless the contract specifies otherwise.
- If a pool or framework manages resources, application code must use the proper API to return resources to the pool.
- If multiple components share a client or connection factory, never close the shared object after each request.
- If a resource passes through callbacks or async tasks, define who holds ownership and who closes it on task completion/cancellation.

### 2.2. Closing Resources in Order

With nested resources, close the inner (later-opened) resource first. Try-with-resources automatically closes resources in reverse order of declaration. For example, a reader is closed before the underlying stream it wraps.

When multiple dependent resources are used, declare them in the same try-with-resources block or establish a clear owner so an exception closing the inner resource does not skip closing the outer one.

### 2.3. `AutoCloseable` and `Closeable`

`AutoCloseable` defines `close()` and enables usage in try-with-resources. `Closeable` is a specialized subtype typically used for I/O with stream/reader/writer closure conventions.

A class managing its own resources should implement `AutoCloseable` where appropriate, ensure `close()` is safe when called per contract, and release all owned resources. If `close()` can throw exceptions, understand how close exceptions are handled so they do not mask the primary failure.

## 3. Try-with-resources in Java

Try-with-resources is the default pattern for `AutoCloseable` resources. The JVM/compiler generates logic to invoke `close()` upon exiting the block, including via exceptions or `return`.

### 3.1. File Reading Example

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

public String readFirstLine(Path path) throws IOException {
    try (BufferedReader reader = Files.newBufferedReader(path)) {
        return reader.readLine();
    }
}
```

`BufferedReader` is closed whether `readLine()` returns normally or throws an exception. Closing the reader also closes the underlying stream per wrapper ownership.

### 3.2. JDBC Example

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

public int countOrders(DataSource dataSource) throws SQLException {
    String sql = "SELECT COUNT(*) FROM orders";

    try (Connection connection = dataSource.getConnection();
         PreparedStatement statement = connection.prepareStatement(sql);
         ResultSet resultSet = statement.executeQuery()) {
        resultSet.next();
        return resultSet.getInt(1);
    }
}
```

Resources close in reverse order: `ResultSet`, `PreparedStatement`, then `Connection`. With a connection pool, `Connection.close()` typically returns the logical connection to the pool rather than closing the physical socket; application code still must call `close()` so the pool knows the connection can be reused.

### 3.3. Primary Exceptions and Suppressed Exceptions

If the `try` body throws an exception and `close()` also throws an exception, try-with-resources preserves the primary exception and attaches close errors as suppressed exceptions. During investigation, inspect `Throwable.getSuppressed()` so cleanup failures are not overlooked.

```java
try (var resource = openResource()) {
    performWork(resource);
} catch (Exception e) {
    for (Throwable suppressed : e.getSuppressed()) {
        logger.warn("Resource close failed", suppressed);
    }
    throw e;
}
```

Do not silently ignore close failures if they indicate issues in the pool, stream, or storage.

### 3.4. Avoiding Unsafe Manual `finally` Blocks

A `finally` block can miss closing a second resource if the first resource throws an exception while closing. Try-with-resources avoids this bug and handles suppressed exceptions consistently.

If manual management is unavoidable, close each resource inside separate guarded blocks while preserving the primary exception. Never allow one resource's close failure to prevent remaining resources from being released.

## 4. Database Connections and Connection Pools

Database connections are expensive to create, so applications pool them for reuse. A pool functions properly only when callers return connections after every use.

### 4.1. `close()` on Pooled Connections

For a connection borrowed from a pooled `DataSource`, calling `close()` typically ends the logical lease and returns the connection to the pool. It does not necessarily close the physical socket to the database. Failing to call `close()` leaves the pool believing the connection is still borrowed, preventing reuse by other requests.

Never store connections in singleton fields or per-request caches without explicit transaction-management design. Connection hold time should span only the work that actually requires the database.

### 4.2. Common Leak Paths

- An exception occurs before calling `close()`.
- A `ResultSet` is returned from a method and the caller never closes it.
- A transaction stays open while calling a slow HTTP dependency.
- A stream is partially read and the method returns early.
- An async task holds a connection and cancellation fails to release it.
- A connection is retained in a callback or thread-local too long.
- A conditional `return` branch bypasses cleanup.

### 4.3. Monitoring Pools

Track these metrics:

- Active connections: connections currently borrowed.
- Idle connections: connections ready to be leased.
- Total/max connections: currently open connections vs. configured cap.
- Pending/waiting borrowers: callers waiting for a connection.
- Acquire wait time: time spent waiting to borrow a connection.
- Usage duration: time a connection is held.
- Timeouts and leak-detection events if supported by the pool.

If active connections climb steadily and fail to drop during idle periods, investigate. If active stays pinned at max with high usage duration due to slow queries, the cause may be load or long transactions rather than a leak.

### 4.4. Never Hold Connections Across Slow Dependency Calls

A dangerous anti-pattern is opening a transaction, acquiring a connection, and calling an HTTP service while the transaction remains open. If the HTTP service stalls, connections and locks are pinned for long durations. Move dependency calls outside transactions when business semantics allow; otherwise, enforce strict deadlines and resource-hold bounds.

## 5. HTTP Connections, Response Bodies, and Streams

Modern HTTP clients commonly use connection pools or connection reuse. Reading or closing response bodies properly determines whether connections can be reused.

### 5.1. Closing Response Bodies

With Java's `HttpClient` and `BodyHandlers.ofInputStream()`, the response body is an `InputStream` that the caller must close. Failing to drain and close the stream can pin connection resources or prevent effective reuse.

```java
import java.io.InputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

public byte[] fetch(HttpClient client, URI uri) throws Exception {
    HttpRequest request = HttpRequest.newBuilder(uri).GET().build();
    HttpResponse<InputStream> response = client.send(
        request, HttpResponse.BodyHandlers.ofInputStream());

    try (InputStream body = response.body()) {
        return body.readAllBytes();
    }
}
```

In systems with response size constraints, avoid reading the entire body into the heap unboundedly. Stream in chunks while still closing the body across every execution path.

### 5.2. Partial Reads and Discarding

If a client needs only headers or part of the body, use the proper API/framework methods to consume or close the response. Depending on the HTTP client, closing early may prevent connection reuse while still freeing the underlying resource; draining to EOF may allow reuse. Verify exact behavior against the client implementation.

### 5.3. Timeouts Do Not Automatically Close Every Resource

A caller timeout may stop the calling thread from waiting while streams or async requests remain active. Verify cancellation propagation and ensure response bodies are closed when requests are cancelled or callbacks fail.

With async clients, establish who owns the response body inside callbacks. If a callback throws an exception before transferring ownership, still close the body. If transferring the body to another consumer, the contract must state explicitly that the consumer is responsible for closing it.

## 6. Files, Sockets, Channels, and I/O Resources

### 6.1. File Streams and Readers/Writers

APIs like `Files.newInputStream`, `Files.newBufferedReader`, `Files.newOutputStream`, and many readers/writers return closeable resources. Closing an output stream may also flush buffers; merely dropping the reference can leave data unwritten and descriptors open.

Do not keep streams open longer than needed. For large files, buffer and read in chunks; avoid loading entire files onto the heap unnecessarily.

### 6.2. Sockets and Channels

`Socket`, `SocketChannel`, `ServerSocketChannel`, and other channels generally implement `AutoCloseable`. Ensure closure on:

- Successful connection and completion of processing.
- Handshake or authentication failures.
- Read/write timeouts.
- Mid-stream client disconnects.
- Worker cancellation or service shutdown.

If a channel is shared across threads, designate one owner to coordinate shutdown so one thread does not close it while another is still using it.

### 6.3. Direct Buffers and Native Resources

Some libraries use direct buffers or native memory for performance. Heap dumps may not fully reflect native memory consumption. Monitor direct buffer pools, Native Memory Tracking if configured on the JVM, and library-specific metrics.

Never assume a stable heap means total process memory is stable. RSS, native memory, file descriptors, and socket counts must also be observed.

## 7. Threads, Executors, Locks, and Resource Lifetimes

Threads are not always closed like streams, yet threads and executors still have lifecycles that require management. An executor created per task without shutting down can keep threads alive long after the work completes.

### 7.1. Executor Lifecycle

If a component owns an `ExecutorService`, run a shutdown sequence when the component stops:

1. Stop accepting new tasks.
2. Call `shutdown()` to let current tasks finish.
3. Wait within a bounded deadline.
4. If needed, call `shutdownNow()` and handle interrupts properly.
5. Verify no unexpected threads remain alive.

Never shut down a shared framework-managed executor simply because a single request finished.

### 7.2. Locks and Transactions

Long-held locks or transactions block other threads. Use `try/finally` or managed transaction APIs for proper release. Avoid unbounded I/O while holding locks or transactions.

### 7.3. Thread Dumps Reveal Waiting Points

Thread dumps can show many threads waiting to acquire connections, waiting on monitors, parked in pools, or blocked on socket reads. They help locate where threads spend time, though a single dump does not prove a resource leak.

Capture multiple thread dumps spaced shortly apart and compare stacks/states to determine whether threads progress or stay stuck. Correlate stacks with pool metrics and JFR to find the cause.

## 8. Signs of Resource Leaks

Never rely on a single metric. Leaks manifest differently depending on resource type.

### 8.1. Application-Level Signs

- Requests wait longer over time to acquire connections or semaphores.
- Timeouts rise even though request rate has not risen proportionally.
- Goodput drops after running for some time.
- Queue depth or pending tasks grow continuously.
- Thread count climbs or `WAITING`/`BLOCKED` threads rise abnormally.
- Errors such as pool exhausted, too many open files, or socket exhaustion appear.
- Shutdown takes a long time because workers or streams remain open.

### 8.2. JVM and OS-Level Signs

- Post-GC heap trends upward across equivalent cycles.
- Direct/native memory or RSS climbs while heap stays relatively flat.
- Open file descriptors/sockets climb after each workload round.
- Thread count fails to return toward baseline after load stops.
- GC pauses or allocation pressure grow because objects/buffers stay retained longer.
- Database sessions or server-side cursors grow abnormally.

### 8.3. Distinguishing Leaks from High Load

Compare phases:

1. Idle or low-load baseline.
2. Sustained steady load.
3. Stop workload and wait for the system to drain.
4. Observe after connections, tasks, and queues have had enough time to finish.
5. Repeat the same workload across multiple cycles.

If resources rise with load and fall back to baseline once load stops, that may reflect normal pool behavior. If the floor climbs across cycles or fails to drop even after operations finish, investigate leaks/retention.

## 9. Using JFR as Time-Series Evidence

Java Flight Recorder records JVM and application events typically at low overhead when properly configured, though overhead and file size depend on event settings, duration, and workload. JFR answers "what happened during this time window?" and links resource activity to latency or thread behavior.

### 9.1. Useful Event Types

Depending on JDK and recording settings, you can inspect:

- Thread start/end and thread park.
- Java monitor enter/wait and contention.
- Socket read/write and I/O duration.
- File read/write.
- Object allocation and garbage collection.
- Safepoints, CPU load, and execution samples.
- Exceptions and custom application events.

Event names, fields, and recording thresholds vary by JDK version. Verify event metadata on your target runtime before writing queries or automation tied to a specific event.

### 9.2. Recording JFR During a Test Window

Example commands with `jcmd` on JFR-capable runtimes:

```text
jcmd <pid> JFR.start name=resource-leak settings=profile duration=120s filename=resource-leak.jfr
```

Or start a recording and dump on demand:

```text
jcmd <pid> JFR.start name=resource-leak settings=profile
jcmd <pid> JFR.dump name=resource-leak filename=resource-leak.jfr
```

Exact syntax and options depend on the JDK. Check `jcmd <pid> help JFR.start` on your specific runtime. Ensure the account has attach permissions and the output directory has adequate space and proper protection.

### 9.3. Analyzing JFR

In JDK Mission Control or a compatible JFR reader:

1. Select the exact test, fault, and recovery time windows.
2. Inspect thread parks, monitor contention, and socket/file I/O durations.
3. Compare allocation rate, GC, and object lifetimes between baseline and soak windows.
4. Look for repeated stack traces at resource acquisition or pool wait sites.
5. Correlate timestamps with pool active/idle/pending metrics.
6. Check whether threads keep holding resources after request timeout/cancellation.

JFR records observed activity; it does not automatically conclude which object leaked. Cross-check code paths, ownership, and final operation states.

### 9.4. JFR and Custom Events

Applications can emit custom JFR events for milestones such as resource acquired, resource released, operation ID, or connection hold time. Avoid placing sensitive data or high-cardinality IDs in events without policy approval.

An event measuring connection hold duration can record resource type, operation class, and duration; correlated with pool metrics, it pinpoints code paths holding connections too long.

## 10. Heap Dumps: Finding Retained Objects

A heap dump captures the heap object graph at a point in time. It is useful when suspecting objects, wrappers, buffers, or collections remain referenced after work finishes.

### 10.1. Generating a Heap Dump

Example command with `jcmd`:

```text
jcmd <pid> GC.heap_dump /secure/path/heap-after-soak.hprof
```

Command names and options may vary by JDK. Heap dumps can be large, cause heavy I/O, and pause the application in some configurations. Capture only in environments and windows where impact has been evaluated; protect the file since heap memory can contain tokens, user data, or sensitive content.

### 10.2. Analyzing with Dominator Trees and Paths to GC Roots

In Eclipse Memory Analyzer or an equivalent tool:

- Check the histogram to see which classes account for the most instances/bytes.
- Use the dominator tree to find objects retaining large object subgraphs.
- Inspect retained heap to understand how much memory would be freed if an object were no longer held.
- Use paths to GC roots to trace the references keeping objects alive.
- Compare two heap dumps taken in equivalent load/idle states to spot growth over time.

For example, a static collection retaining many response wrappers or buffers may indicate an uncleaned cache/list. A heap dump does not necessarily reveal open native file descriptors or sockets; combine it with OS metrics and JFR.

### 10.3. Heap Dumps Are Not Sole Proof

A `Connection` wrapper sitting in the heap does not automatically prove a physical connection leak; pools retain wrapper objects for reuse. Conversely, native resources can leak even when Java objects lose references or heap stays flat.

Connect heap objects with pool metrics, native memory, file descriptors, JFR events, and resource-closing code paths.

## 11. Thread Dumps: Finding Threads Holding or Waiting on Resources

A thread dump captures thread states and stack traces at the moment of capture. It helps identify threads waiting on pools, waiting on locks, stuck in I/O, or ignoring interruption.

### 11.1. Capturing Thread Dumps

```text
jcmd <pid> Thread.print -l
```

`-l` may request additional lock information depending on the JDK. Capture several dumps a few seconds apart for comparison. Avoid concluding from one isolated dump without load and metric context.

### 11.2. Pattern Indicators

- Many threads at `getConnection()` or pool acquire methods: possible pool exhaustion or long-held connections.
- Many threads waiting on the same monitor: possible lock contention or deadlock.
- Threads in `SocketInputStream.read` or equivalent: waiting on network; verify deadlines and cancellation.
- Workers still executing after caller timeout: verify whether background continuation was intended or cancellation failed to propagate.
- Many threads stuck at identical stacks across dumps: possible prolonged blocking.

Exact method names depend on the driver, HTTP client, and JDK. Read stacks from application frames down into library frames to find where resources were acquired and where they should have been released.

### 11.3. Thread Dumps Do Not Directly List Every Resource Owner

A thread dump is not an exhaustive inventory of sockets, connections, or file handles. A connection may be held inside an object whose creating thread has already exited; a resource may be shared across threads. Use thread dumps to understand execution state, then cross-check with heap dumps, JFR, and resource metrics.

## 12. Combining JFR, Heap Dumps, and Thread Dumps

These three evidence sources complement each other:

| Evidence | Primary Question Answered | Limitations |
|---|---|---|
| JFR | When did thread/I/O/allocation/GC events occur? | Records only enabled events; does not prove a leak by itself |
| Heap dump | Which objects are retained and via which references? | Does not fully show native resources/OS handles |
| Thread dump | Where are threads running, waiting, or blocked? | Point-in-time snapshot; does not list all resources or prove leaks alone |
| Pool/OS metrics | How many connections/sockets/descriptors are open or waiting? | Shows levels and trends, not always code owners |
| Application logs/traces | Which operations opened, used, or timed out before symptoms appeared? | Useful only if IDs and timestamps are correlated |

### 12.1. Investigation Workflow

1. Confirm upward resource trend using metrics across multiple cycles.
2. Log workload, operation, fault, and idle phase milestones.
3. Capture JFR while symptoms are occurring.
4. Capture thread dumps to identify threads holding/waiting on resources.
5. Capture heap dumps if suspecting object retention or unreleased wrappers.
6. Correlate stacks, paths to GC roots, resource IDs, and code paths.
7. Fix ownership/close paths and re-run the identical workload.
8. Compare baseline, peak, post-idle, and post-fix trends.

### 12.2. Illustrative Timeline

```mermaid
flowchart LR
    A[Baseline metrics] --> B[Run workload]
    B --> C[Resource count rises]
    C --> D[Capture JFR]
    D --> E[Capture thread dump]
    E --> F[Capture heap dump if needed]
    F --> G[Correlate with operation IDs and code]
    G --> H[Fix close/ownership path]
    H --> I[Repeat soak and verify recovery]
```

Dump collection must weigh system impact. In production, prefer approved low-overhead recordings and diagnostics; heap dumps generally require separate assessment for pauses, disk size, and sensitive data.

## 13. Designing Tests to Catch Unclosed Resources

Tests must exercise both normal and failure paths. Testing only happy paths often misses leaks in exceptions, cancellations, and early returns.

### 13.1. Resource Closure on Success

- Open streams/connections, run work, verify `close()` is called or resources return to the pool.
- Check that active connections drop after requests complete.
- Verify response bodies close after full reads.
- Check file handles are released after reads/writes.

### 13.2. Resource Closure on Error

Inject exceptions at:

- After acquiring a connection but before querying.
- While executing a query or reading a `ResultSet`.
- While parsing a stream or deserializing a response.
- Mid-file write failures.
- Dependency timeouts or socket resets.
- Callbacks or async tasks throwing exceptions.

After each case, verify resources close/return to the pool and the original exception is preserved for diagnostics.

### 13.3. Cancellation and Timeout Tests

1. Start a request holding a stream or connection in a controllable operation.
2. Trigger caller timeout/cancellation.
3. Check whether the cancel signal reaches the worker and dependency.
4. Verify response bodies, connections, statements, and transactions are released.
5. Confirm no workers keep running indefinitely after the operation ends.

Do not treat the client stopping its wait as proof the server closed resources.

### 13.4. Repeated and Soak Tests

Run the same workload across many cycles:

- Open and close connections at a steady cadence.
- Read large streams and mid-stream aborted streams.
- Call dependencies with a controlled error rate.
- Raise concurrency so pools bear load without violating policies.
- Stop load, wait for drain, and measure resource counts.

Observe trends in active/idle connections, pending borrowers, file descriptors, sockets, threads, post-GC heap, and native memory. Leaks typically manifest as an upward-creeping baseline across cycles.

### 13.5. Pool-Limit Tests

Set a small pool size in the test environment to expose missing closes faster. Send concurrent requests exceeding pool size, then verify:

- Requests wait or reject per policy.
- When operations finish, connections return to the pool.
- Pending borrowers drop to 0 after load stops.
- No connections remain pinned due to exceptions or timeouts.
- Goodput and latency return to baseline.

Do not use a small pool size as your sole proof. It accelerates reproduction, but you still must verify under realistic configurations.

## 14. Reading Results via Reliability Metrics

Resource leaks may not cause immediate failures, yet they erode effective capacity over time.

Monitor concurrently:

- Goodput and logical operation completion rate.
- Request rate, retry amplification, and timeout rate.
- p95/p99 latency.
- Active/idle/pending connections and acquire wait.
- Queue depth, worker utilization, and thread count.
- File descriptors, sockets, and native/direct memory.
- Post-GC heap, allocation rate, and GC pauses.
- Errors such as pool exhaustion, too many open files, or rejected executions.

A common pattern is active connections creeping up, pending borrowers rising, acquire wait lengthening, followed by request timeouts and falling goodput. CPU may stay low because threads mostly wait on resources. Monitoring only CPU will miss the bug.

### 14.1. Verifying Recovery After Load Stops

After stopping the workload:

- In-flight requests complete or cancel per policy.
- Active connections drop back to normal levels.
- Pending borrowers return to 0.
- File descriptors/sockets are released.
- Threads/executors do not keep climbing.
- Queue backlogs drain.
- Goodput and latency return to baseline.

Pools may retain some idle connections per configuration; do not require open connections to hit 0. Compare against min-idle, max-idle, and pool policies rather than an absolute zero.

## 15. Investigation Example: Connection Pool Exhausted After Soak Test

Suppose Order Service runs stably for the first 20 minutes. After 90 minutes, p99 latency spikes, request timeouts appear, and the pool reports many waiting borrowers.

### 15.1. Initial Observations

| Metric | Baseline | After 90 Minutes |
|---|---:|---:|
| Offered load | 120 op/s | 120 op/s |
| Goodput | 118 op/s | 72 op/s |
| Active DB connections | 8 | 40 (max) |
| Idle DB connections | 32 | 0 |
| Pending borrowers | 0 | 27 |
| p99 latency | 180 ms | 4.8 s |

Numbers are illustrative. Because offered load stayed constant while active connections hit max and goodput fell, the team suspects connections are being held too long or never returned.

### 15.2. Collecting Evidence

1. Record JFR during the window when the pool begins exhausting to inspect socket I/O, thread parks, allocations, and exceptions.
2. Capture multiple thread dumps to locate threads stuck in queries, waiting for connections, or waiting on network.
3. If heap retention is suspected, capture a heap dump on a test instance and inspect objects retaining `Connection` wrappers or statements.
4. Correlate stacks with trace/operation IDs to identify the endpoint and code branch.
5. Check logs to see if exceptions occurred after `getConnection()` but before `close()`.

### 15.3. Example Root Cause

An error-handling branch called an external dependency while holding a connection. When the dependency timed out, the code returned early without closing the connection because cleanup sat only on the success branch. Each failure leaked one connection; after enough requests, the pool ran dry.

### 15.4. Post-Fix Verification

Move queries and dependency calls into proper transaction scopes, use try-with-resources, and guarantee exception paths also close connections. Re-run the exact workload and fault profile. Results must show active connections oscillating within expected bounds, pending borrowers not climbing over time, stable goodput, and the pool returning to normal after load stops.

## 16. Technical Checklist for Code Review

- [ ] Every resource has an explicit owner and close contract.
- [ ] `Connection`, `Statement`, and `ResultSet` are managed via try-with-resources or equivalent.
- [ ] Streams/response bodies close even on partial reads, parse failures, or callback errors.
- [ ] Caller-supplied resources are not erroneously closed.
- [ ] Shared framework/pool resources are not closed at the wrong scope.
- [ ] Async tasks define ownership transfer rules and cleanup on cancellation.
- [ ] Transactions do not hold connections across unnecessary slow I/O.
- [ ] Executors/threads have shutdown lifecycles and deadlines.
- [ ] `close()` errors are not swallowed if they impact reliability.
- [ ] Timeouts and exception paths never bypass cleanup.
- [ ] Direct/native resources have corresponding metrics and release procedures.

## 17. Checklist for Reliability Testing and Investigation

- [ ] Recorded baselines for pools, threads, descriptors, sockets, heap, and native memory.
- [ ] Workload covers happy paths, exceptions, timeouts, cancellations, and partial reads.
- [ ] Ran multiple load cycles and idle windows to catch creeping baselines.
- [ ] Tested against pool limits in an isolated environment.
- [ ] Monitored active/idle/pending connections and acquire wait times.
- [ ] Captured JFR during symptom windows with JDK/settings documented.
- [ ] Captured thread dumps when pools or workers blocked.
- [ ] Captured heap dumps when object retention investigation was needed, with dumps protected.
- [ ] Correlated JFR, heap dumps, thread dumps with metrics and operation IDs.
- [ ] Verified resources return toward baseline after workloads stop.
- [ ] Goodput, latency, and queue recovery met criteria after fixes.
- [ ] Archived artifacts, timelines, root causes, and test results under Run ID.

## 18. Common Mistakes

- **Relying on garbage collection to close resources:** GC timing is non-deterministic and never replaces `close()`.
- **Forgetting `close()` on pooled connections:** logical connections are never returned to the pool.
- **Closing shared resources:** breaks clients, datasources, or executors managed by frameworks.
- **Testing only happy paths:** misses leaks during exceptions, timeouts, or cancellations.
- **Partially reading responses then dropping streams:** connections or body resources stay unreleased.
- **Holding connections during HTTP dependency calls:** pins transactions and pool slots during network waits.
- **Looking only at the heap:** misses native memory, descriptors, sockets, and pool states.
- **Treating a single thread dump as conclusive:** a dump is a snapshot; compare multiple and correlate metrics.
- **Taking heap dumps without impact assessment:** risks pauses, heavy I/O, and sensitive data exposure.
- **Not measuring after load stops:** fails to distinguish normal pooling from cumulative leaks.
- **Counting idle pool connections as leaks:** pools retain idle connections per configuration for reuse.
- **Failing to record JDK/settings and timestamps:** makes evidence hard to reproduce or compare.

Resources are closed properly when their lifecycles end across every path: success, exception, timeout, and cancellation. Monitor pool/OS metrics over multiple cycles, then use JFR for time-based behavior, heap dumps for retained objects, and thread dumps to locate where threads wait or hold resources. Combining this evidence with goodput, latency, and post-idle checks catches leaks before they escalate into pool exhaustion or reliability incidents.
