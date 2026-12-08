# Virtual Threads and Version Stack Support Requirements

Virtual threads are lightweight threads managed by the JVM, introduced as a standard Java feature in JDK 21. Instead of tying a Java thread to an operating system thread for its entire lifetime, the JVM can temporarily unmount a virtual thread from its carrier thread when a task executes a yieldable blocking operation. As a result, applications can handle high concurrency in a familiar sequential programming style without maintaining large numbers of platform threads.

Apache Tomcat supports handling requests with virtual threads via an executor. However, installing JDK 21 alone is not enough: the Tomcat version must include the corresponding executor implementation, the Connector configuration must use the right executor, and the application must be compatible with higher concurrency. When evaluating a version stack, verify the JDK version, Tomcat branch, Connector configuration, frameworks, and application libraries separately.

This lesson belongs to the Threads and Concurrency chapter of the `RUNTIME_SERVLET_CONTAINER_TOMCAT` module. The goal is to understand how virtual threads work, determine version support requirements, enable the feature in Tomcat, recognize limitations, and test before adopting in production.

## 1. What Problem Do Virtual Threads Solve?

A web request typically goes through several steps: reading the request, authenticating, querying a database, calling another service, waiting for results, and generating a response. Many steps can spend most of their time waiting on I/O rather than using CPU.

In the traditional platform thread model, each synchronous request typically occupies one platform thread during processing. Platform threads are backed by OS resources and carry higher creation, stack maintenance, and context-switching costs. Thus, the number of platform threads a process can run effectively is finite.

As concurrent requests grow, systems historically had to choose among:

- Limiting thread counts and queuing requests.
- Enlarging thread pools while accepting higher memory and scheduling costs.
- Moving parts of processing to Servlet asynchronous APIs, callbacks, or reactive programming to release threads during I/O waits.

Virtual threads let you continue writing processing flows in a blocking style while the JVM manages a much larger number of lightweight threads. When a virtual thread waits on an operation from which the JVM can unmount it, the carrier thread returns to the scheduler to run another virtual thread.

This is particularly helpful for applications with many concurrent requests frequently waiting on databases, HTTP clients, message brokers, or other I/O. It does not automatically make an SQL query faster, add CPU cores, or turn a CPU-bound algorithm into free parallel execution.

## 2. Platform Threads, Virtual Threads, and Carrier Threads

### 2.1. Platform Threads

A platform thread is a traditional Java thread implemented on top of an operating system thread. For most of its execution, one platform thread occupies one OS thread. OS threads carry dedicated stacks and OS resources, so maintaining very large numbers of platform threads can be resource-intensive.

### 2.2. Virtual Threads

A virtual thread is a `Thread` object managed by the JVM. It can be created with lower overhead than a platform thread and does not require a dedicated OS thread for its entire lifetime. When running, a virtual thread is mounted onto a platform thread to execute; when performing an unmount-capable wait operation, it yields the carrier to other tasks.

### 2.3. Carrier Threads

A carrier thread is the platform thread the JVM uses to execute a virtual thread at a given moment. One carrier can sequentially run many virtual threads. The JVM scheduler schedules virtual threads onto carriers; applications do not need to create or manage carriers manually.

~~~text
Request A -> Virtual thread A ----\
Request B -> Virtual thread B -----+--> JVM scheduler --> Carrier platform threads
Request C -> Virtual thread C ----/          |
                                              +--> mount virtual thread
                                              +--> unmount on eligible I/O wait
                                              +--> carrier runs another task
~~~

The diagram illustrates the scheduling concept, not a fixed mapping of one virtual thread to one carrier. A virtual thread can run on different carriers at different times.

## 3. Java Requirement: Virtual Threads Require JDK 21 or Later

Virtual threads were finalized as an official feature in JDK 21 via JEP 444. Starting with JDK 21, applications can use APIs such as:

~~~java
Thread.startVirtualThread(() -> {
    System.out.println("Running on a virtual thread");
});
~~~

Or create an `ExecutorService` that creates a virtual thread per task:

~~~java
try (var executor = java.util.concurrent.Executors
        .newVirtualThreadPerTaskExecutor()) {
    executor.submit(() -> {
        callRemoteService();
        return null;
    });
}
~~~

The examples above require JDK 21 or later to run. Virtual threads are no longer a preview feature in JDK 21, so preview flags from earlier preview releases are not needed.

Distinguish three Java versions:

1. **Build JDK:** the compiler and APIs used to compile source code.
2. **Java target/release:** the bytecode and API level permitted by the build tool.
3. **Runtime JDK for Tomcat:** the JVM actually starting the Tomcat process in staging/production.

A project may be built on JDK 21 while Tomcat runs on JDK 17. In that case, the application cannot use Java 21 virtual thread APIs. Raising only the compiler version or setting a target does not give an older runtime the APIs and capabilities of a newer JDK.

Verify the runtime of the actual Tomcat process, not just your development terminal:

~~~bash
java -version
~~~

On machines with multiple JDKs, service managers, container images, or startup scripts may invoke a different Java binary than `java` in your interactive shell. Verify `JAVA_HOME` and the command line of the running process.

## 4. Tomcat and JDK Compatibility Matrix

Apache Tomcat added `StandardVirtualThreadExecutor` to the Tomcat 9 and 10.1 branches starting in releases documented in official changelogs. Tomcat 11 also includes this implementation in current configuration documentation.

| Tomcat Branch | First Release with `StandardVirtualThreadExecutor` | Minimum JDK for Tomcat Branch | Minimum JDK to Use Virtual Threads |
|---|---:|---:|---:|
| Tomcat 9.0.x | 9.0.76 | Java 8 | Java 21 |
| Tomcat 10.1.x | 10.1.10 | Java 11 | Java 21 |
| Tomcat 11.0.x | Included in 11.0.x branch | Java 17 | Java 21 |

The table distinguishes the requirement to run Tomcat in general from the requirement for the virtual threads feature. For example, Tomcat 10.1 can run on JDK 11, yet `StandardVirtualThreadExecutor` requires Java 21. Configuring this executor on a Java 11 runtime will fail.

At the time of writing (2026-11-28), the Apache Tomcat *Which Version* page lists stable branches 9.0.x, 10.1.x, and 11.0.x; the latest listed releases are 9.0.124, 10.1.62, and 11.0.29 respectively. Re-check the release page before upgrading because patches and support statuses continue to change.

### 4.1. Requirements per Branch

- **Tomcat 9.0.76 and later:** includes `StandardVirtualThreadExecutor` and requires Java 21 to use this executor. Tomcat 9 uses Servlet 4.0 and the `javax.servlet` namespace.
- **Tomcat 10.1.10 and later:** includes `StandardVirtualThreadExecutor` and requires Java 21. Tomcat 10.1 uses Servlet 6.0 and the `jakarta.servlet` namespace.
- **Tomcat 11.0.x:** current branch 11 configuration docs include `StandardVirtualThreadExecutor`; virtual threads still require Java 21 or later. Tomcat 11 uses Servlet 6.1 and the `jakarta.servlet` namespace.

### 4.2. Upgrading Tomcat for Virtual Threads May Entail API Migration

Virtual threads are a JDK feature and Tomcat executor, independent of the Servlet namespace. However, if upgrading from Tomcat 9 to Tomcat 10.1 or 11 for other goals, the application may need to migrate from `javax.servlet` to `jakarta.servlet` and upgrade frameworks/dependencies accordingly.

Do not combine namespace migration, JDK upgrade, Tomcat upgrade, and enabling virtual threads into a single unverified change. Separating steps makes it easier to identify causes when an application or library is not yet compatible.

## 5. Two Ways to Enable Virtual Threads for Requests in Tomcat

Tomcat supports two common configuration approaches:

1. Use `StandardVirtualThreadExecutor` as an Executor declared in `Service` and attached to one or more Connectors.
2. Use the Connector's `useVirtualThreads` attribute to tell the Connector to use virtual threads with its internal executor.

Do not configure both approaches on the same Connector. If a Connector already references a separate Executor, the `useVirtualThreads` attribute is ignored.

### 5.1. Approach A: Shared StandardVirtualThreadExecutor

Example configuration in `server.xml`:

~~~xml
<Service name="Catalina">
    <Executor
        name="tomcatVirtualThreadExecutor"
        className="org.apache.catalina.core.StandardVirtualThreadExecutor"
        namePrefix="tomcat-virt-" />

    <Connector
        port="8080"
        protocol="org.apache.coyote.http11.Http11NioProtocol"
        executor="tomcatVirtualThreadExecutor"
        connectionTimeout="20000" />

    <Engine name="Catalina" defaultHost="localhost">
        <Host name="localhost" appBase="webapps" />
    </Engine>
</Service>
~~~

In this configuration:

- The Executor is declared inside `Service`.
- The Executor must appear before Connectors referencing it in `server.xml`.
- `className` must be `org.apache.catalina.core.StandardVirtualThreadExecutor`.
- The Connector references the executor via the `executor` attribute.
- One Executor can be used by multiple Connectors in a compatible configuration.
- `namePrefix` helps identify virtual threads in logs, thread dumps, and diagnostic tools.

`StandardVirtualThreadExecutor` creates a new virtual thread for each submitted task. Current Tomcat documentation lists only `namePrefix` as a configuration attribute for this virtual thread implementation. Do not assume `StandardThreadExecutor` attributes such as `maxThreads`, `minSpareThreads`, or `maxIdleTime` apply to `StandardVirtualThreadExecutor`.

When a Connector attaches a separate Executor, internal thread pool attributes like `maxThreads` and `minSpareThreads` no longer control the referenced executor. Concurrency limits must be managed at the appropriate layers such as connection pools, semaphores, rate limits, and dependent service limits.

### 5.2. Approach B: `useVirtualThreads` on the Connector

In Tomcat versions where this attribute exists in Connector documentation, virtual threads can be enabled for the internal executor:

~~~xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    useVirtualThreads="true"
    connectionTimeout="20000" />
~~~

The `useVirtualThreads` attribute defaults to `false`. When set to `true`, the Connector uses virtual threads with its internal executor. If the Connector references an external Executor, this attribute is ignored.

The advantage of this approach is concise configuration when enabling virtual threads on a single Connector. If you want a shared executor or centralized named executor management inside `Service`, `StandardVirtualThreadExecutor` is clearer.

### 5.3. Which Approach to Choose?

| Need | Approach to Evaluate |
|---|---|
| Single Connector needing virtual threads with concise config | `useVirtualThreads="true"` |
| Multiple Connectors needing to share an executor | `StandardVirtualThreadExecutor` |
| Need explicit named executor in `server.xml` | `StandardVirtualThreadExecutor` |
| Keep current platform thread pool | Do not enable virtual threads; keep `StandardThreadExecutor` or existing executor |
| Java runtime below 21 | Do not enable virtual threads; upgrade JDK first |

Check documentation for the exact Tomcat version installed before using an attribute or class. Do not copy configurations from a different Tomcat branch assuming every attribute exists.

## 6. How Do Virtual Threads Change Request Processing?

With a Connector using a platform thread pool, synchronous requests usually execute on a pool thread for the duration of processing. When the application waits on blocking I/O, that platform thread stays occupied.

With a virtual thread executor, Tomcat can hand request-processing tasks to virtual threads. When application code performs blocking operations from which the JVM can unmount the virtual thread, the carrier thread can run other tasks while waiting.

~~~text
Platform-thread model
Request A -> platform thread A -> waits on database -> thread A stays held
Request B -> platform thread B -> processes request
Request C -> waits in thread pool if available threads are exhausted

Virtual-thread model
Request A -> virtual thread A -> waits on database -> unmounts from carrier
Request B -> virtual thread B -> runs on carrier
Request C -> virtual thread C -> waits or runs depending on resources
Database returns result -> virtual thread A is resumed by scheduler
~~~

The key requirement is that the blocking operation must be implemented in a way that allows the JVM to yield the carrier. Certain native calls, older libraries, or pinned code regions can hold the carrier thread longer than expected.

## 7. Suitable Workloads and Workloads That Benefit Little

### 7.1. Workloads That Usually Benefit

Virtual threads are well suited for testing with applications having high concurrency and significant I/O wait times:

- APIs calling databases via blocking JDBC.
- APIs calling external HTTP services via compatible blocking clients.
- Applications performing many I/O read/write operations.
- Request tasks with long wait times and relatively low CPU usage.
- Traditional Servlet applications wishing to keep sequential code instead of rewriting everything to callbacks.

In these cases, virtual threads can reduce the need to maintain large numbers of platform threads while requests wait.

### 7.2. Workloads That Do Not Automatically Get Faster

Virtual threads do not increase CPU capacity. The following workloads may not see noticeable improvement:

- CPU-bound computation dominating execution time.
- Heavy image processing, encryption, or compression algorithms.
- Tasks without wait operations that already saturate CPU.
- Applications bottlenecked by database connection pools or external service rate limits.
- Blocking libraries holding carrier threads due to native calls or pinning.

If each request requires 100 ms of CPU, virtual threads do not turn 8 CPU cores into hundreds of cores. They help manage I/O waiting more efficiently; actual computation still needs real CPU.

## 8. Virtual Threads Do Not Eliminate Resource Limits

A common misconception is thinking that because virtual threads are cheap, you can accept unlimited concurrent requests. Virtual threads lower thread overhead, yet each request can still consume:

- Memory for stacks and request-associated objects.
- Buffers, upload/download bodies, and decoded payloads.
- Database, cache, message broker, or HTTP service connections.
- File descriptors, sockets, and OS resources.
- CPU when executing logic.
- Locks, semaphores, and shared resource regions.

For example, if the database only allows 40 connections, creating 2,000 virtual threads calling JDBC simultaneously does not create 2,000 database connections. Most requests will wait for the pool, increasing live tasks and response times. With uncontrolled retries, load can escalate further while the database is slow.

### 8.1. Put Limits at the Right Layer

When enabling virtual threads, maintain or explicitly design limits:

| Resource | Control Mechanism |
|---|---|
| Database connections | Max pool size, connection acquisition timeout, query timeout |
| External HTTP services | Connection pool, request timeout, concurrency limit, rate limit |
| Message brokers | Consumer limits, prefetch, and in-flight message counts |
| CPU-bound tasks | Bounded platform thread executor, semaphore, or worker pool |
| Upload/file processing | Body limits, file count, size limits, queues, and disk quota |
| Sensitive endpoints | Rate limits, bulkheads, circuit breakers, and admission control |

Virtual threads fit the thread-per-task model. That does not mean removing all application limits. Use pools for scarce resources rather than mechanically using platform thread pools just to cap virtual thread count.

### 8.2. Avoid Using Virtual Threads as an Unbounded Queue

If the system receives requests faster than the database or external service can process them, waiting virtual threads can pile up heavily. Place concurrency limits in front of dependency calls, return controlled overload statuses, or queue in a bounded component.

## 9. Impact on Application Code and Libraries

Tomcat dispatching request tasks to virtual threads does not automatically make all application code concurrency-safe. The Servlet specification already requires applications to handle concurrent requests. Increasing the capacity to create concurrent tasks can expose shared-state bugs more frequently.

### 9.1. Audit Shared Variables

Servlets, Filters, Listeners, and Spring singletons are commonly accessed concurrently by multiple requests. Do not store request data in shared mutable fields without proper synchronization.

Unsafe example:

~~~java
public class ReportServlet extends HttpServlet {
    private String currentUser;

    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response) {
        currentUser = request.getUserPrincipal().getName();
        generateReport(currentUser);
    }
}
~~~

Two requests can overwrite each other's `currentUser`. Use local variables or pass data via parameters:

~~~java
public class ReportServlet extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response) {
        String user = request.getUserPrincipal().getName();
        generateReport(user);
    }
}
~~~

### 9.2. ThreadLocal and InheritableThreadLocal

A virtual thread is a distinct Java `Thread` per task, so `ThreadLocal` still functions per Java's model. However, review carefully:

- Do not use `ThreadLocal` as an unbounded cache for large objects.
- Do not retain connections, requests, or closeable resources in `ThreadLocal` without cleanup.
- Evaluate the cost of copying values via `InheritableThreadLocal`.
- Check libraries that assume threads are reused from a platform thread pool.
- Ensure contexts such as tracing, security principals, and transactions propagate properly across executors.

With a platform thread pool, `ThreadLocal` values can persist across requests if not cleared properly. With virtual threads typically created fresh per task, value lifetime differs, yet large objects still consume memory for the virtual thread's lifetime.

### 9.3. Sessions and User Data

Two concurrent requests from the same user can read or modify the session simultaneously. Virtual threads do not automatically serialize operations on `HttpSession`. Ensure data structures inside the session are concurrency-safe and do not use the session as a global lock without clear design.

### 9.4. Blocking Libraries and Native Code

An older library might:

- Hold locks for extended periods.
- Perform I/O via native methods.
- Wrap wait operations in `synchronized`.
- Rely on assuming each request has a fixed pool thread.

These behaviors can diminish virtual thread benefits or cause pinning. Review library docs, upgrade versions, and measure in practice before deploying.

## 10. Pinning and Differences Between JDK 21–23 and JDK 24+

Virtual threads run on carrier threads. In certain situations, a virtual thread can become pinned to its carrier during a blocking operation. When that happens, the carrier is not returned to the scheduler as expected, reducing scalability.

### 10.1. JDK 21 Through JDK 23

In these versions, a blocking operation inside a `synchronized` block/method can pin the virtual thread to its carrier. Blocking inside a native method or foreign function can also pin.

If an application has many `synchronized` sections wrapping JDBC, file I/O, or external service calls, inspect thoroughly before enabling virtual threads under heavy load.

### 10.2. JDK 24 and Later

JEP 491 in JDK 24 improved how virtual threads interact with `synchronized` methods and blocks. When a virtual thread blocks inside ordinary `synchronized` constructs, the JVM can release the carrier for another virtual thread. This eliminates most monitor-related pinning cases.

JDK 24 does not eliminate every possible pinning case. Native code, certain class loading interactions, or specific I/O paths still need observation against the actual JDK and libraries.

### 10.3. Observing Pinning

Java Flight Recorder provides the `jdk.VirtualThreadPinned` event to help detect virtual threads pinned for noticeable durations. On JDK 21–23, a diagnostic option can be used:

~~~bash
java -Djdk.tracePinnedThreads=full -jar application.jar
~~~

Check exact flags and event details against the JDK in use. In production, prefer controlled JFR recording to capture data and analyze pinning duration rather than leaving verbose tracing enabled long-term and inflating logs.

## 11. Configuration and Scope When Using Tomcat

Tomcat's virtual thread executor handles tasks handed to it by the Connector. It does not automatically switch every application-created thread, scheduler, background job, or third-party library thread to virtual threads.

When using `StandardVirtualThreadExecutor`, Tomcat documentation notes this implementation creates a new virtual thread per task. It is not `StandardThreadExecutor` with a bounded platform thread pool. Therefore, application and Connector resource limits still must be calculated.

When using `useVirtualThreads` on the Connector, the default is `false`. If the Connector has a separate executor attached, this attribute has no effect. Avoid setting both mechanisms simultaneously and guessing which one is active.

In multi-Connector setups, identify which Connectors receive application traffic that needs virtual threads. An unconfigured Connector does not automatically use another Connector's executor unless both reference the same Executor declared in `Service`.

## 12. Verifying Configuration After Enabling

Do not conclude virtual threads are active solely because Tomcat starts cleanly. Verify across multiple layers:

1. **Runtime:** The Tomcat process actually runs on JDK 21+.
2. **Tomcat:** The version includes `StandardVirtualThreadExecutor` or the corresponding Connector attribute.
3. **Configuration:** Executor is placed properly inside `Service`, appears before Connectors, and Connectors reference the exact name.
4. **Startup logs:** No class not found, unsupported class version, or Executor initialization errors.
5. **Runtime behavior:** Observe thread names, JFR, thread dumps, or appropriate MBeans.
6. **Workload:** Run concurrent load tests against real dependencies and inspect downstream resources.

If `StandardVirtualThreadExecutor` yields a class-not-found error, Tomcat is usually too old or the runtime classpath uses the wrong installation. If `UnsupportedClassVersionError` appears, check the JDK running Tomcat. If Tomcat starts yet shows no virtual threads, verify whether the Connector actually references the executor or whether `useVirtualThreads` is configured in the right place.

## 13. Before-and-After Testing Example for Virtual Threads

Suppose an API performs:

1. Read request details.
2. Call database via JDBC.
3. Call an internal HTTP service.
4. Aggregate results and return JSON.

Create two equivalent staging configurations:

- Configuration A using `StandardThreadExecutor` with platform threads.
- Configuration B using `StandardVirtualThreadExecutor` with JDK 21 or newer.

Keep the application version, database, instance count, test dataset, and external service limits identical. The sole change is the request-processing executor.

Measure these metrics:

| Metric | Purpose |
|---|---|
| Throughput (requests/second) | Determine overall processing capacity |
| p50, p95, p99 latency | Evaluate user experience and latency tail |
| CPU utilization | Identify whether workload is CPU-limited |
| Heap and GC | Track concurrent live requests/objects |
| Virtual threads and carriers | Understand concurrency and scheduler behavior |
| JDBC pool active/idle/wait | Determine if the database pool becomes a bottleneck |
| HTTP client pool and downstream latency | Identify external service limits |
| JFR pinning events | Detect carriers held long |
| Errors, timeouts, rejected tasks | Evaluate stability under rising load |

Step load up gradually and hold each step long enough for the system to stabilize. Do not compare requests/second over a brief burst alone. If throughput rises while p99 latency, pool waits, or timeout errors surge, the configuration has not met its target.

## 14. Troubleshooting

| Symptom | Possible Cause | What to Check |
|---|---|---|
| Tomcat reports `StandardVirtualThreadExecutor` not found | Tomcat older than supported release or runtime using wrong installation | Check Tomcat version and presence of class in `catalina.jar` |
| `UnsupportedClassVersionError` | Tomcat running on JDK below 21 | Check Java binary of service process, `JAVA_HOME`, and startup scripts |
| Tomcat starts but still uses platform threads | Connector does not reference executor, `useVirtualThreads` not enabled, or overridden by separate executor | Inspect `server.xml` and effective config of each Connector |
| Many virtual threads yet slow requests | Database pool, downstream, CPU, or rate limit bottlenecked | Measure wait time in dependencies and concurrency limits |
| CPU spikes after enabling | CPU-bound workload or higher concurrency overloading backend | CPU profile, tighten admission/concurrency, inspect algorithms |
| Carrier threads pinned | Blocking inside `synchronized` on older JDK, native calls, or incompatible libraries | Use JFR, upgrade JDK/libraries, shorten lock scopes |
| `OutOfMemoryError` or GC pressure | Too many concurrent live requests, large bodies/buffers/contexts | Cap requests, uploads, queues, and dependencies |
| Corrupted session or shared data | Race conditions in shared mutable state | Audit servlet singletons, session attributes, and `ThreadLocal` |
| Tomcat takes long to stop | Unfinished tasks, blocking calls without timeouts, or unmanaged background tasks | Check shutdown, timeouts, and executor lifecycles |

## 15. Production Adoption Roadmap

An upgrade plan can be broken into stages:

1. **Inventory versions:** Record Tomcat, JDK runtime, frameworks, JDBC/HTTP client libraries, and Connector types.
2. **Confirm prerequisites:** Ensure Tomcat has executor support and runtime is Java 21+.
3. **Audit application:** Inspect `synchronized`, `ThreadLocal`, shared mutable state, native libraries, and bounded dependencies.
4. **Establish baseline:** Measure current load with platform threads; record throughput, p95/p99, CPU, memory, and pool waits.
5. **Enable in staging:** Configure one Connector or a test instance group.
6. **Load and fault testing:** Test slow dependencies, exhausted DB pools, timeouts, burst traffic, and shutdown.
7. **Canary:** Route only a fraction of traffic; watch JFR, metrics, and logs.
8. **Expand:** Increase traffic share once metrics meet targets.
9. **Rollback:** Keep the platform thread configuration ready for quick restoration if pinning, resource exhaustion, or compatibility errors arise.

Do not simultaneously upgrade the JDK, change Tomcat major versions, upgrade frameworks, and enable virtual threads without sufficient test coverage. If multiple components must change, split into smaller releases with clear rollback criteria.

## 16. Version Support Verification Checklist

Before enabling virtual threads, verify:

- [ ] Tomcat's JDK runtime is Java 21 or later.
- [ ] Tomcat 9 is at least 9.0.76 if `StandardVirtualThreadExecutor` is needed.
- [ ] Tomcat 10.1 is at least 10.1.10 if `StandardVirtualThreadExecutor` is needed.
- [ ] Tomcat 11 belongs to a branch with `StandardVirtualThreadExecutor` per version docs.
- [ ] Checked Connector and Executor documentation for the exact installed Tomcat version.
- [ ] Executor is declared in the proper place inside `Service` and before referencing Connectors.
- [ ] Connector does not have conflicting `executor` and `useVirtualThreads` configuration.
- [ ] Application is safe under concurrent request execution and does not rely on thread pool reuse.
- [ ] `ThreadLocal`, sessions, locks, and native libraries have been evaluated.
- [ ] Databases, HTTP clients, message brokers, and other dependencies have explicit concurrency limits.
- [ ] Inspected JFR/pinning and ran staging load tests.
- [ ] Have canary rollout, dashboards, stop criteria, and a rollback plan.

## 17. Official References

- [JEP 444 - Virtual Threads](https://openjdk.org/jeps/444): virtual thread design finalized in JDK 21.
- [Apache Tomcat 9 - Executor Configuration](https://tomcat.apache.org/tomcat-9.0-doc/config/executor.html): `StandardVirtualThreadExecutor` and Java 21 requirement.
- [Apache Tomcat 10.1 - Executor Configuration](https://tomcat.apache.org/tomcat-10.1-doc/config/executor.html): Executor configuration and virtual thread implementation.
- [Apache Tomcat 11 - Executor Configuration](https://tomcat.apache.org/tomcat-11.0-doc/config/executor.html): executors in the Tomcat 11 branch.
- [Apache Tomcat 10.1 - HTTP Connector](https://tomcat.apache.org/tomcat-10.1-doc/config/http.html): `useVirtualThreads` attribute and how Connectors reference Executors.
- [Apache Tomcat 9.0.76 Changelog](https://tomcat.apache.org/tomcat-9.0-doc/changelog.html): milestone adding `StandardVirtualThreadExecutor` to Tomcat 9.
- [Apache Tomcat 10.1.10 Changelog](https://tomcat.apache.org/tomcat-10.1-doc/changelog.html): milestone adding `StandardVirtualThreadExecutor` to Tomcat 10.1.
- [Apache Tomcat - Which Version Do I Want?](https://tomcat.apache.org/whichversion): stable releases and supported Java matrix.
- [JEP 491 - Synchronize Virtual Threads without Pinning](https://openjdk.org/jeps/491): pinning improvements for `synchronized` in JDK 24.

Virtual threads are a tool to improve managing concurrent tasks, particularly for I/O-waiting requests. To use them in Tomcat, both a Tomcat version with executor support and a Java 21+ runtime must be satisfied. Once enabled, applications still need limits on databases, external services, memory, and finite resources. Load test, monitor pinning, verify concurrency safety, and roll out incrementally rather than treating virtual threads as unlimited capacity.
