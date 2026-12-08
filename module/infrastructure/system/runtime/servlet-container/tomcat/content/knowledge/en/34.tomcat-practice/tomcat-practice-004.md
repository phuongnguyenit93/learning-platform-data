# Experimenting with Concurrent Requests and Shared State

A Servlet on Apache Tomcat can be invoked by multiple requests nearly simultaneously. If those requests update an `int` variable, modify a `HashMap`, or read-then-write a shared object concurrently, the result can be wrong even when every request behaves correctly sequentially. A single-request test returning HTTP 200 does not prove an application is safe under concurrent load.

This lesson belongs to the **Tomcat Practice** chapter of the **RUNTIME_SERVLET_CONTAINER_TOMCAT** module. The module covers operating and understanding Apache Tomcat as a servlet container for Java web applications, including Connectors, Servlet lifecycle, classloaders, WAR packaging, sessions, JNDI, TLS, logging, monitoring, performance, and production troubleshooting. This lab builds an experimental setup to generate **concurrent requests**, observe how Tomcat dispatches work, detect race conditions, fix shared state, and re-measure throughput/latency and thread pool limits.

Examples use Jakarta Servlet (matching Tomcat 10.1 and its ecosystem). For Tomcat 9, change `jakarta.servlet.*` imports to `javax.servlet.*` and select compatible dependencies/APIs. Load numbers, durations, and configurations in this article are experimental values; you must measure against your real hardware, JDK, Tomcat version, workload, and resource limits before applying them in production.

## 1. Lab Objectives

After completing this lesson, you will be able to:

1. Explain how a Servlet/Filter is invoked concurrently by multiple threads.
2. Reproduce a lost update bug when multiple requests increment the same counter.
3. Distinguish atomicity, visibility, and thread safety.
4. Choose appropriately among AtomicLong, LongAdder, ConcurrentHashMap, locks, or immutable designs.
5. Identify per-request, per-session, per-JVM, and cross-node shared state.
6. Measure the impact of concurrency on Tomcat worker threads, queues, CPU, connections, and latency.
7. Compare synchronous processing with Servlet asynchronous processing.
8. Design repeatable experiments with warm-up, load limits, and stop criteria.

**Expected outcome:** the same workload runs before and after fixing the bug; increment counts are verified exact with zero lost data, while throughput and p95/p99 latency are measured under identical conditions.

## 2. Concurrent Request Model in Tomcat

Tomcat does not by default create a separate Servlet instance per request. The container normally instantiates one instance per Servlet declaration and can invoke `service()`/`doGet()`/`doPost()` on that instance from **multiple request threads**. Consequently, mutable fields on a Servlet can be read and written simultaneously by multiple threads.

~~~mermaid
flowchart TD
    C1["Client A"] --> K["Tomcat Connector"]
    C2["Client B"] --> K
    C3["Client C"] --> K
    K --> P["Protocol handler / socket processing"]
    P --> E["Worker Executor"]
    E --> T1["Request thread 1"]
    E --> T2["Request thread 2"]
    E --> T3["Request thread 3"]
    T1 --> S["Shared Servlet instance"]
    T2 --> S
    T3 --> S
    S --> D["Database / cache / external service"]
~~~

With HTTP/1.1 keep-alive, a socket can be kept open for reuse across requests; that does not mean a worker thread must remain tied up during idle connection periods in an NIO connector. HTTP/2 can multiplex multiple streams over one connection. Socket handling and dispatching depend on the Connector/protocol, yet **in-flight requests can still execute concurrently**.

### Components That Can Be Shared

| Component | Typical Sharing Scope | Risk |
|---|---|---|
| Servlet instance | Requests hitting the same Servlet declaration | Mutable fields accessed concurrently |
| Filter instance | Requests traversing the Filter mapping | Non-thread-safe fields/cached state |
| Listener/singleton bean | Across the web application/JVM | Multiple requests invoking methods concurrently |
| ServletContext attributes | Entire web application inside one JVM | Concurrent updates and reads |
| HttpSession attributes | Requests sharing the same session | One session can still receive concurrent requests |
| Static fields | Classes within the same classloader/JVM | Broad sharing, hard to reset and isolate in tests |
| Database/Redis | Multiple threads/processes/nodes | Requires transactions/atomic operations and consistency |

Not every object is shared. Local variables on each invocation's stack belong to that request thread, but objects referenced by local variables may still be shared objects. **Variable scope does not determine object ownership.**

## 3. A Servlet Must Not Be Assumed Single-Threaded

The following example has a counter field in a Servlet:

~~~java
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;

@WebServlet("/unsafe-counter")
public class CounterServlet extends HttpServlet {
    private volatile int count = 0;

    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response)
            throws IOException {
        if ("read".equals(request.getParameter("op"))) {
            response.setContentType("text/plain; charset=UTF-8");
            response.getWriter().println(count);
            return;
        }
        count++;
        response.setContentType("text/plain; charset=UTF-8");
        response.getWriter().println(count);
    }
}
~~~

This example is **deliberately buggy** for lab use. Multiple requests can execute `count++` concurrently; that operation is not atomic. One request may read 10, another also reads 10, and both write 11. The right result should be 12, yet the counter incremented only once.

### Do Not Use SingleThreadModel as a Fix

`SingleThreadModel` is a historical mechanism to limit concurrent calls on a Servlet instance, deprecated since Servlet 2.4 and unsuitable for modern applications. It is not a thread-safety strategy for shared state, sessions, or multiple instances/nodes. Use local variables, immutable state, concurrency primitives, or external storage matched to the data's scope.

### Filters Must Also Be Thread-Safe

A Filter is usually instantiated once and handles many requests. Never store request-specific data in Filter fields:

~~~java
// Wrong: the current user's request can be overwritten by another request.
private HttpServletRequest currentRequest;
private String currentUser;
~~~

Keep such variables in the local scope of `doFilter`, or pass data via appropriate request attributes/contexts. Never store `HttpServletRequest`, `HttpServletResponse`, or a mutable request object in a singleton/static field for another request to use.

## 4. Distinguishing Atomicity, Visibility, and Ordering

A concurrency bug can fall into one or more categories:

- **Atomicity:** an operation must happen as an indivisible unit without interleaving. `count++` consists of read, increment, and write; it is not atomic.
- **Visibility:** one thread writes a value, but another thread is not guaranteed to see the new value without a proper happens-before relationship.
- **Ordering:** the compiler/JIT/CPU may reorder operations in the absence of synchronization constraints, causing another thread to observe an unexpected execution order.

In the Java Memory Model, `synchronized`, `volatile`, `java.util.concurrent` classes, and other synchronization mechanisms establish well-defined safety guarantees. A `volatile int` gives single reads and writes proper visibility and ordering, **but it does not make `count++` atomic**.

~~~java
private volatile int count;

void increment() {
    count++; // Still a read-modify-write, prone to lost updates.
}
~~~

`volatile` fits simple state where an independent read or write suffices, such as a stop flag. For multi-writer counters, use `AtomicInteger`/`AtomicLong`, `LongAdder`, or locks depending on requirements.

## 5. Creating the Test WAR and Dependencies

Create a minimal web application with the Servlet API provided by the container. Example Maven dependency for Tomcat 10.1:

~~~xml
<dependency>
    <groupId>jakarta.servlet</groupId>
    <artifactId>jakarta.servlet-api</artifactId>
    <version>6.0.0</version>
    <scope>provided</scope>
</dependency>
~~~

Place Servlet classes in the standard Maven webapp source tree, build the WAR with a compatible plugin, and deploy to a dedicated lab Tomcat 10.1 instance. Do not package `jakarta.servlet-api` into `WEB-INF/lib`; Tomcat provides the Servlet API at runtime.

An example structure:

~~~text
tomcat-concurrency-lab/
  pom.xml
  src/main/java/lab/
    UnsafeCounterServlet.java
    SafeCounterServlet.java
    ResetCounterServlet.java
  src/main/webapp/WEB-INF/
    web.xml             # only needed if configuring deployment via descriptor
~~~

If using `@WebServlet` annotations, you may omit Servlet declarations from `web.xml`. Use a dedicated context path such as `/concurrency-lab` so lab endpoints are not confused with other applications.

## 6. Experiment 1 — Reproducing Lost Updates

Deploy the buggy Servlet from Section 3 at `/unsafe-counter`. To have each request increment the counter once, run a concurrent workload. You can read the final snapshot afterward via `/unsafe-counter?op=read`; reset the counter by redeploying/restarting the lab or adding a reset endpoint accessible only in an isolated environment.

One way to test using `xargs` and `curl`:

~~~bash
seq 1 2000 | xargs -P50 -I{} \
  curl -sS http://127.0.0.1:8080/concurrency-lab/unsafe-counter \
  -o /dev/null
~~~

This sends 2,000 requests with up to 50 concurrent `curl` processes. `-P50` is client-side concurrency and does not guarantee Tomcat has exactly 50 worker threads. If your shell or curl version handles `-n1` combined with `-I` differently, omit `-n1` or use a suitable client script. Run against localhost/staging, never against production.

After completion, send a request to read the final counter or inspect a snapshot endpoint response. The total may be less than 2,000 due to lost updates. However, **reproduction is not guaranteed on every machine**: races depend on timing, CPU cores, JIT compilation, worker count, and critical section duration.

### Making Races Easier to Observe in the Lab

You can temporarily add a brief delay between read and write to widen the race window:

~~~java
int current = count;
try {
    Thread.sleep(2); // Used only to demonstrate the race in the lab.
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    throw new IOException(ex);
}
count = current + 1;
~~~

Never keep `sleep` in production code. It intentionally lowers throughput, ties up worker threads longer, and serves solely to observe lost updates.

### Recording Results

Record each run in a table:

| Run | Requests Sent | Client Concurrency | Final Counter | Discrepancy |
|---|---:|---:|---:|---:|
| 1 | 2,000 | 50 | Record actual result | 2,000 minus counter |
| 2 | 2,000 | 100 | Record actual result | 2,000 minus counter |
| 3 | 10,000 | 50 | Record actual result | 10,000 minus counter |

Do not fill the results column with assumed numbers. Record successful HTTP requests, status codes, elapsed time, and the counter value. If any requests fail or time out, distinguish load errors from lost updates.

## 7. Experiment 2 — Fixing the Counter with AtomicLong

If each request just needs to increment an independent counter, use `AtomicLong`:

~~~java
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.util.concurrent.atomic.AtomicLong;

@WebServlet("/safe-counter")
public class SafeCounterServlet extends HttpServlet {
    private final AtomicLong count = new AtomicLong();

    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response)
            throws IOException {
        long current = "read".equals(request.getParameter("op"))
            ? count.get()
            : count.incrementAndGet();
        response.setContentType("text/plain; charset=UTF-8");
        response.getWriter().println(current);
    }
}
~~~

`incrementAndGet()` is atomic. Within one running JVM and Servlet instance, after N successful invocations of the endpoint, the counter advances by N, provided no reset/redeploy occurred in between. **Values returned to individual requests may arrive out of order**, because responses can finish in a different order than the increments occurred.

### Re-Running the Exact Same Workload

Keep client concurrency, request count, endpoint behavior, and warm-up identical. Switch `/unsafe-counter` to `/safe-counter`; after all requests finish, read the snapshot with `/safe-counter?op=read` and compare against successful requests. Note that incrementing on GET conflicts with HTTP safe/idempotent semantics; **a side-effecting counter on GET is for lab use only** and should not be used in production business APIs. Production should use POST or another appropriate operation.

### When to Choose AtomicLong

- You need unique sequential numbers within a single JVM.
- You need atomic increment/decrement/CAS or atomic read/write.
- Contention is moderate and simplicity is preferred.
- The counter represents state requiring an exact, consistent per-operation snapshot.

`AtomicLong` does not create a cluster-wide counter. Across 4 Tomcat nodes, each JVM holds its own `AtomicLong`; totals across nodes do not merge automatically.

## 8. Experiment 3 — LongAdder for High-Frequency Statistics

If the goal is counting requests, throughput, or events across many writers, `LongAdder` generally reduces contention better than `AtomicLong` under heavy multi-thread updates. It stripes updates across cells and aggregates them when `sum()` is called.

~~~java
import java.util.concurrent.atomic.LongAdder;

public final class RequestMetrics {
    private final LongAdder total = new LongAdder();

    public void recordRequest() {
        total.increment();
    }

    public long snapshot() {
        return total.sum();
    }
}
~~~

`sum()` returns the current sum across cells; while writers are actively updating, the snapshot is not a single atomic point-in-time transaction across the whole counter. Therefore:

- Use `LongAdder` for telemetry, metrics, and statistical counters where an approximate read-time snapshot is acceptable.
- Use `AtomicLong` when you need an exact return value per atomic increment or compare-and-set semantics.
- Do not use `LongAdder` to issue unique IDs or track account balances.

**Contention optimization never replaces semantic correctness.** Choose the structure for correctness first, then benchmark.

## 9. Experiment 4 — ConcurrentHashMap and Compound Operations

A regular `HashMap` is unsafe when multiple threads mutate its structure concurrently. `ConcurrentHashMap` supports concurrent reads and updates, but that does not make multi-step operation sequences atomic.

~~~java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.LongAdder;

public final class PerRouteMetrics {
    private final ConcurrentHashMap<String, LongAdder> counts =
        new ConcurrentHashMap<>();

    public void record(String route) {
        counts.computeIfAbsent(route, key -> new LongAdder()).increment();
    }

    public long countFor(String route) {
        LongAdder value = counts.get(route);
        return value == null ? 0L : value.sum();
    }
}
~~~

`computeIfAbsent` creates or returns the value for a key according to `ConcurrentHashMap` semantics; `LongAdder` handles concurrent increments on the same value. Bound the key space so the map cannot grow unboundedly if `route` comes directly from URLs or user input.

### ConcurrentHashMap Does Not Automatically Protect Mutable Values

The example below remains broken if `Counter` is mutable and not thread-safe:

~~~java
ConcurrentHashMap<String, Counter> map = new ConcurrentHashMap<>();
map.computeIfAbsent("orders", key -> new Counter()).increment();
~~~

The map protects structural map operations; it does not synchronize fields or methods inside `Counter`. Use immutable values, `AtomicLong`/`LongAdder`, or internal locking within the value type.

### Compound Operations Need Atomic Boundaries

Sequences such as:

~~~java
if (!map.containsKey(key)) {
    map.put(key, value);
}
~~~

are not atomic when two threads run concurrently. Use `putIfAbsent`, `computeIfAbsent`, `compute`, `merge`, or appropriate locks/transactions. Pick the API that matches your semantics; avoid calling external services or performing long work inside mapping functions when possible, as it can block related bucket updates.

## 10. When to Use synchronized or Lock?

`AtomicLong` fits a single independent value. If multiple fields must change together as **one invariant**, you need a critical section protecting the whole operation.

~~~java
public final class Inventory {
    private int available;
    private int reserved;

    public synchronized boolean reserve(int quantity) {
        if (quantity <= 0 || available < quantity) {
            return false;
        }
        available -= quantity;
        reserved += quantity;
        return true;
    }

    public synchronized int available() {
        return available;
    }
}
~~~

Here the invariant is that `available` and `reserved` must update together. Using two separate `AtomicInteger` fields leaves each individual field atomic while still allowing intermediate inconsistent states across the two-field transition to be observed.

### Locking Rules

- Keep critical sections short and enclose only the state that needs protection.
- Avoid HTTP/database/remote service calls inside a `synchronized` block whenever possible.
- Avoid acquiring multiple locks in different orders across code paths, which can cause deadlocks.
- Never hold a lock while waiting for user input or streaming a response.
- If using `ReentrantLock`, always unlock in a `finally` block.
- Measure lock contention and wait times before optimizing.

~~~java
import java.util.concurrent.locks.ReentrantLock;

public final class LockedState {
    private final ReentrantLock lock = new ReentrantLock();
    private long value;

    public long incrementAndGet() {
        lock.lock();
        try {
            return ++value;
        } finally {
            lock.unlock();
        }
    }
}
~~~

Avoid `synchronized(this)` on objects that external code might also lock arbitrarily. A `private final` lock object reduces accidental lock interference; consistent lock ordering is still required.

## 11. Never Store Request-Specific Mutable State in Fields

A common mistake is reusing a field as a buffer:

~~~java
// Wrong: concurrent requests overwrite each other.
private StringBuilder responseBuffer = new StringBuilder();
~~~

Move it to a local variable:

~~~java
@Override
protected void doGet(HttpServletRequest request,
                     HttpServletResponse response) throws IOException {
    StringBuilder buffer = new StringBuilder();
    buffer.append("requestId=").append(request.getAttribute("requestId"));
    response.getWriter().println(buffer);
}
~~~

This example uses a `requestId` request attribute set by a trusted filter; this is per-request data. In production code, never store `HttpServletRequest`, `HttpServletResponse`, or mutable request objects in singleton or static fields for cross-request access.

Fields kept on a Servlet should typically be immutable configuration, loggers, or thread-safe collaborators. If you hold caches, maps, counters, or mutable state, explicitly document **who reads/writes it, its lifetime, synchronization, and cleanup**.

## 12. HttpSession Does Not Guarantee One Request at a Time

A browser can open multiple tabs, fire concurrent AJAX calls, or retry before a previous request finishes. Those requests can carry the same session cookie and run simultaneously. Thus `HttpSession` is not a mutex across a user's requests.

~~~java
// Unsafe if multiple requests mutate the same object concurrently.
Cart cart = (Cart) request.getSession().getAttribute("cart");
cart.add(item);
~~~

Even if the container synchronizes certain session attribute map accesses, the `Cart` object stored inside remains application-managed. Two requests can obtain the same `Cart` reference and call `add` concurrently.

### Options

1. Design `Cart` as immutable and replace the attribute using controlled updates.
2. Synchronize mutations on `Cart` with a proper lock.
3. Use database transactions and constraints to protect business invariants.
4. Use version numbers/optimistic locking to detect conflicting updates.
5. Use a per-session/per-cart lock if serialization is truly required, while managing timeouts/cleanup.

Avoid synchronizing on the entire `HttpSession` during long requests making remote calls; doing so can block the user's other tabs and hold worker threads longer.

## 13. Classifying State by Scope and Lifecycle

Before choosing a synchronization mechanism, determine where state must be shared and how long it lives.

| State Type | Examples | Typical Appropriate Mechanisms |
|---|---|---|
| Per-request | Parsed DTO, validation result, buffer | Local variables, immutable objects |
| Per-thread/task | Trace context, diagnostic context | Context propagation with cleanup; controlled ThreadLocal |
| Per-session | Shopping cart, wizard state | Immutable/versioned state, session store, transactions |
| Per-web-app/JVM | Local cache, metrics, config snapshot | Concurrent collections, atomics, locks, immutable snapshots |
| Per-cluster | Rate limits, shared cache, distributed session | Redis/database/service with atomic operations |
| Durable business state | Balances, inventory, orders | Database transactions, constraints, optimistic/pessimistic locking |

A `static ConcurrentHashMap` may be thread-safe across threads inside **one JVM**, but it does not automatically share state between two Tomcat processes. When scaling horizontally, each node has its own classloader, heap, and static state.

### Static State and Redeployment

Static fields live for the lifetime of the class/classloader. On WAR redeploy, Tomcat creates a new classloader for the web application; if an old thread, `ThreadLocal`, timer, or executor still holds a reference to the old classloader, it can cause classloader leaks and memory retention. Do not use static state as long-term storage; shut down executors/listeners/resources at the appropriate lifecycle hook.

## 14. The Database Is the Synchronization Boundary Across Requests and Nodes

When concurrent requests update business data, protecting state with `synchronized` or `AtomicLong` inside a Servlet is insufficient. Those mechanisms protect only in-process JVM state. Database transactions and constraints enforce invariants across threads and processes.

Example conditional inventory update in SQL:

~~~sql
UPDATE inventory
SET available = available - :quantity
WHERE sku = :sku
  AND available >= :quantity;
~~~

The application inspects the updated row count:

- 1 row: the reservation succeeded.
- 0 rows: the SKU does not exist or available stock did not meet the condition; distinguish them with an appropriate query if business logic requires.

This is an illustrative SQL example; execute it inside a transaction with proper error/commit/rollback handling. Putting the condition inside the `UPDATE` keeps check-and-write atomic under database semantics.

### Optimistic Locking

With a `version` column on an entity, two requests may both read version 5. Request A writes first and increments version to 6. Request B tries to update where version is 5; the update matches zero rows and the application detects the conflict instead of overwriting A's change.

### Idempotency for Request Retries

Clients or proxies may retry on timeout even if the server already committed. If an order creation request arrives twice, a synchronized counter on one node does not stop duplicates if the retry hits another node. Use an idempotency key backed by a unique constraint or transactional protocol to detect already-processed operations.

**Never turn every concurrency error into unbounded retries.** Retries need attempt limits, backoff/jitter, transient/conflict error classification, and idempotency guarantees.

## 15. Distributed State: Multiple Tomcat Nodes

Suppose a load balancer routes requests to three Tomcat nodes:

~~~mermaid
flowchart TD
    U["Clients"] --> LB["Load balancer"]
    LB --> A["Tomcat node A<br/>JVM A / heap A"]
    LB --> B["Tomcat node B<br/>JVM B / heap B"]
    LB --> C["Tomcat node C<br/>JVM C / heap C"]
    A --> R["Shared Redis / database"]
    B --> R
    C --> R
~~~

Each node has its own `AtomicLong` and `ConcurrentHashMap`. If request 1 lands on A and request 2 lands on B, the two local counters know nothing about each other. Sticky sessions only influence routing; they do not turn static fields into distributed state and do not preserve state across node failures.

### Choosing Where to Store State

- **Local cache:** for reconstructible data where per-node differences are acceptable and TTL/invalidation is clear.
- **Redis or distributed cache:** for shared state needing atomic primitives/transactions; evaluate persistence, failover, and consistency.
- **Database:** for business data requiring ACID transactions, constraints, and auditing.
- **Message broker:** for event/job processing; requires idempotent consumers and acknowledgment semantics.
- **Stateless tokens:** for verifiable authentication claims; do not stuff large or sensitive mutable state into client tokens.

Never store money, inventory, quotas, or critical authorization state solely in one Servlet's local memory.

## 16. ThreadLocal and Context Propagation

`ThreadLocal` is often used for correlation IDs, security contexts, or logging MDC. However, Tomcat worker threads are pooled and reused across requests; a `ThreadLocal` value **can remain on a thread after a request finishes** unless explicitly removed.

~~~java
private static final ThreadLocal<String> REQUEST_ID = new ThreadLocal<>();

try {
    REQUEST_ID.set(requestId);
    chain.doFilter(request, response);
} finally {
    REQUEST_ID.remove();
}
~~~

This snippet belongs in a Filter using a validated or safely generated `requestId`. Even if the next request sets a new value, omitting `remove()` can retain objects longer than necessary and leak context or data between requests.

### Async and Executors Complicate Context Propagation

`ThreadLocal` does not automatically propagate across threads when using `CompletableFuture`, `ExecutorService`, or Servlet async. Implement explicit context propagation (such as task decorators, MDC wrappers, or security context integration) and always clean up on the receiving thread. Never hold `HttpServletRequest`/`HttpServletResponse` objects inside a `ThreadLocal` and access them after the container has completed the request.

## 17. Experiment 5 — Observing Worker Threads and Connectors

A Tomcat Connector accepts connections and dispatches request processing via a protocol handler/executor. When using an internal executor, attributes such as `minSpareThreads` and `maxThreads` govern pool size; when referencing a shared `Executor`, Connector thread attributes may be ignored depending on configuration and version.

An illustrative HTTP/1.1 Connector:

~~~xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    maxThreads="100"
    minSpareThreads="10"
    acceptCount="100"
    maxConnections="8192"
    connectionTimeout="20000" />
~~~

These are lab settings, not recommended production defaults. Consult Tomcat documentation for your exact version and inspect your active Connector. `maxThreads` does not limit total connections; `maxConnections` and the accept queue play distinct roles. When using an external `Executor`, check the `Executor` configuration because it controls the actual thread pool.

### Distinguishing Configuration Limits

| Setting | General Role | What Not to Infer |
|---|---|---|
| maxThreads | Maximum worker threads in internal pool | Not total sockets/connections |
| minSpareThreads | Target idle threads kept ready to serve | Not a fixed concurrent request count |
| maxConnections | Connections Connector can manage per protocol | Not in-flight executing requests |
| acceptCount | Queue/backlog when new connections cannot be accepted immediately per Connector/OS | Not an unbounded work queue |
| connectionTimeout | Read/wait timeout per Connector semantics | Not overall business operation timeout |
| keepAliveTimeout | Time waiting for the next request on a keep-alive connection | Not timeout of an active running request |

Attributes have version-specific defaults, applicability, and interactions across NIO/NIO2/APR, HTTP/1.1/HTTP/2, and Tomcat releases. Do not substitute this table for the official Connector reference.

## 18. Why Increasing maxThreads Does Not Always Increase Throughput

As worker threads increase:

- CPU-bound workloads contend for fewer physical CPU cores.
- The database connection pool may become the bottleneck before Tomcat.
- Downstream HTTP connection pools can become exhausted.
- Heap/native memory, stack usage, and context switching increase.
- Lock contention on caches/counters can spike sharply.
- Higher concurrency can deepen queues and lengthen tail latency.

A system with 100 worker threads but only 20 DB connections leaves most workers waiting on a connection. Raising workers to 300 often just adds queuing and memory overhead.

### Sizing Limits Based on the Bottleneck

Measure:

1. CPU utilization and runnable thread counts.
2. Active/current/max workers, queue/backlog depth, and rejection/timeout signals.
3. Database pool active/idle/pending waiters and query latency.
4. Downstream HTTP pools and DNS/connect/read timeouts.
5. Heap usage, GC pauses, native memory, and file descriptors.
6. Lock contention and critical section durations.

Adjust one limit at a time, re-run the same workload, and compare p50/p95/p99, throughput, errors, and resource consumption. **Higher throughput accompanied by p99 breaching SLO can still be a worse outcome.**

## 19. Experiment 6 — Simulating a Bottleneck from a Small Thread Pool

Create a lab-only endpoint that intentionally sleeps 500 ms to simulate a slow downstream call:

~~~java
@WebServlet("/slow")
public class SlowServlet extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response)
            throws IOException {
        try {
            Thread.sleep(500);
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            response.sendError(HttpServletResponse.SC_SERVICE_UNAVAILABLE);
            return;
        }
        response.setContentType("text/plain");
        response.getWriter().println("done");
    }
}
~~~

Test the endpoint at increasing concurrency (e.g., 5, 10, 25, 50, 100). Sleeping ties up the worker thread during the wait and exposes thread pool limits. This is a **blocking simulation**, not a benchmark of Tomcat's real capacity.

Observe:

- Does the active worker thread count climb to the configured limit?
- Do requests start queuing, p95/p99 rise, or timeouts occur?
- Low CPU alongside high latency often indicates workers are waiting on I/O.
- At saturation, do proxies/clients retry and amplify load?

Do not keep raising `maxThreads` indefinitely just so a sleeping endpoint handles more clients. In real applications, fix downstream latency, pool limits, and backpressure.

## 20. How Servlet Asynchronous Processing Frees Worker Threads

In synchronous request handling, the worker thread stays occupied for the entire Servlet execution, including blocking I/O waits. Servlet asynchronous processing lets the Servlet initiate async execution and return the initial worker thread to the container while the request stays open. Subsequent work must run on an appropriate executor; **async does not automatically create more CPU capacity or turn blocking I/O into non-blocking I/O**.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant T as Tomcat worker
    participant S as Servlet
    participant E as Application executor
    participant D as Downstream
    C->>T: HTTP request
    T->>S: service/doGet
    S->>S: startAsync()
    S->>E: submit bounded task
    S-->>T: return from service
    T-->>C: worker available for next request
    E->>D: perform work
    D-->>E: result
    E->>S: write response and complete
    S-->>C: HTTP response
~~~

Minimal illustrative example (the executor must be managed by the application lifecycle, not created per request):

~~~java
@WebServlet(urlPatterns = "/async-demo", asyncSupported = true)
public class AsyncDemoServlet extends HttpServlet {
    private ExecutorService executor;

    @Override
    public void init() {
        executor = new ThreadPoolExecutor(
            4, 4, 0L, TimeUnit.MILLISECONDS,
            new ArrayBlockingQueue<>(100),
            new ThreadPoolExecutor.AbortPolicy()
        );
    }

    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response) {
        AsyncContext async = request.startAsync();
        async.setTimeout(5000);
        try {
            executor.execute(() -> {
                try {
                    String result = performBoundedWork();
                    HttpServletResponse asyncResponse =
                        (HttpServletResponse) async.getResponse();
                    asyncResponse.setContentType("text/plain; charset=UTF-8");
                    asyncResponse.getWriter().write(result);
                } catch (Exception ex) {
                    try {
                        ((HttpServletResponse) async.getResponse())
                            .sendError(HttpServletResponse.SC_INTERNAL_SERVER_ERROR);
                    } catch (IOException ignored) {
                        // Client may have disconnected or response already committed.
                    }
                } finally {
                    async.complete();
                }
            });
        } catch (RejectedExecutionException ex) {
            ((HttpServletResponse) async.getResponse())
                .setStatus(HttpServletResponse.SC_SERVICE_UNAVAILABLE);
            async.complete();
        }
    }

    @Override
    public void destroy() {
        executor.shutdown();
    }

    private String performBoundedWork() {
        return "done";
    }
}
~~~

This is a **lab skeleton**, not complete production code. You must import the Java concurrency and Servlet API classes and thoroughly handle rejections, timeouts, disconnects, races between completion/error/timeout, and executor shutdown. `async.complete()` must be called exactly once per lifecycle; in production code, use `AsyncListener` to observe timeouts/errors and avoid writing responses after completion.

### Key Points to Remember

- Every Filter in an async chain must declare `asyncSupported` appropriately if requests pass through async dispatch.
- Use an executor with bounded threads and a bounded queue; unbounded queues accumulate latency and memory.
- Handle rejections with backpressure or 503/429 per contract rather than silently spawning threads.
- Set timeouts on the async context and on every downstream call.
- Never retain request/response objects after completion; never write the response from multiple threads concurrently.
- Shut down the executor in the lifecycle hook, await tasks within a timeout, and cancel according to policy.
- For true non-blocking I/O, use appropriate APIs and test protocol/runtime behavior; merely calling `CompletableFuture` does not convert blocking calls to non-blocking.

## 21. Shared Tomcat Executor Across Multiple Connectors

Tomcat allows declaring an `Executor` at the Service level and referencing it from one or more Connectors. When a Connector references that Executor, that pool executes request tasks per configuration; the Connector's own thread pool attributes may no longer be the primary controls.

Illustrative configuration example:

~~~xml
<Executor
    name="sharedHttpExecutor"
    namePrefix="http-worker-"
    maxThreads="120"
    minSpareThreads="10"
    maxQueueSize="200" />

<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    executor="sharedHttpExecutor"
    acceptCount="100" />
~~~

Numbers are for lab illustration only. Verify class/attribute names and semantics for your Tomcat version. When multiple Connectors share an Executor, traffic on one Connector can starve capacity for the other; measure and consider separating pools when workloads or trust boundaries differ.

### Queues Are Not Infinite Memory

Large queues delay processing, raise response latency, and keep buffers/state alive longer. Smaller queues fail fast under overload. Size queues based on **maximum useful wait time**, arrival rates, and downstream capacity. A huge backlog cannot fix a system whose sustained throughput is lower than its arrival rate.

## 22. Designing Comparable Test Workloads

To compare the unsafe counter with `AtomicLong`, or `maxThreads` 50 with 100, all other variables must remain constant.

### Document the Environment

- CPU, RAM, OS, container limits, and JDK version.
- Tomcat version, Connector/protocol, executor config, and JVM options.
- WAR checksum, application configuration, and database/downstream dependencies.
- Where the load generator runs, its CPU count, and network capacity.
- Client protocol, keep-alive, TLS, and request payloads.
- Request count, concurrency, duration, warm-up, and think time.

### Separate Warm-Up from Measurement

The JVM performs JIT compilation, class loading, cache initialization, and connection pool warm-up. Measuring from the very first request is unrepresentative of steady state. Run a fixed warm-up, then run a sufficiently long measurement window and repeat multiple times.

### Open-Loop vs. Closed-Loop

- **Closed-loop:** clients send the next request only after the previous finishes. When the server slows down, arrival rate drops automatically, masking overload.
- **Open-loop:** clients send requests at a preset rate regardless of latency. Useful to find the arrival rate a system sustains, though generator queues must be bounded to avoid infinite load growth.

A test reporting only concurrency without arrival rate can be hard to interpret. Under closed-loop testing, 100 clients experiencing 1-second latency can generate only a rate capped by response time. Under open-loop testing, send rate is independent and queues grow rapidly if the server falls behind.

## 23. Load Generation Tools and Sample Commands

Choose tools based on protocol, workload complexity, and measurement reliability:

| Tool | Best Suited For | Notes |
|---|---|---|
| curl + xargs | Small smoke/concurrency checks, simple endpoint reproduction | Process spawn overhead; not a primary benchmark tool |
| ApacheBench (ab) | Simple HTTP requests | Limited workload capabilities; check build/protocol support |
| wrk | HTTP throughput with threads/connections | Lua scripting and TLS/protocol require explicit setup |
| hey | Simple HTTP load tests | Inspect request count, concurrency, and error breakdown |
| Apache JMeter | Multi-step scenarios, cookies, auth, CSV, assertions | Avoid GUI for heavy load generation; run non-GUI |
| Gatling/k6 | Scripted scenarios, metrics, and workload profiles | Verify client resources and protocol support |

Example with `wrk` in staging:

~~~bash
wrk -t4 -c50 -d60s --latency \
  http://127.0.0.1:8080/concurrency-lab/slow
~~~

This spawns 4 generator threads, up to 50 connections for 60 seconds, and prints latency distributions. It does not guarantee exactly 50 concurrent requests at every instant; inspect errors, actual requests/sec, and latencies.

Example with ApacheBench:

~~~bash
ab -n 5000 -c 50 \
  http://127.0.0.1:8080/concurrency-lab/safe-counter
~~~

This is a lab-only GET workload. For POST or complex payloads, configure bodies/headers and confirm the client does not become the bottleneck.

### Checking the Load Generator

If load generator CPU hits 100%, the network saturates, or open file limits trigger, measurements reflect client limits rather than Tomcat. Run the generator on a separate host if possible, monitor both sides, and ramp load in small steps.

## 24. Measuring Results: Throughput, Latency, and Errors

Record at minimum:

- **Throughput:** requests/second completed successfully.
- **Latency:** p50, p90, p95, p99, and max; never only the average.
- **Error rate:** 4xx/5xx statuses, connection errors, timeouts, and rejected tasks.
- **Concurrency:** client in-flight requests and server active worker threads.
- **Resources:** CPU, heap, GC, RSS/native memory, file descriptors.
- **Dependencies:** DB pool wait, query latency, downstream connection pools/timeouts.
- **Correctness:** final counter, created record counts, duplicate/lost updates, and invariants.

### Why Average Latency Is Not Enough

A system with 30 ms p50 and 5 s p99 still delivers poor user experience and retry storms. As concurrency rises, queuing causes tail latency to climb well before the average shows the full picture. Capture histograms/percentiles instead of a single mean.

### Checking Little's Law

In a steady-state system, Little's Law states:

\[
L = \lambda W
\]

Where `L` is the average number of requests in the system, `lambda` is throughput (requests/second), and `W` is the average time spent in the system (seconds). For example, completing 100 requests/s at 0.2 s average time implies roughly 20 concurrent requests are in flight or waiting on average. This is a steady-state average relationship, **not a direct formula for sizing `maxThreads`**; you must still account for queues, downstream delays, and non-steady bursts.

## 25. Monitoring Tomcat with JMX and Metrics

JMX exposes Tomcat runtime telemetry. Exact MBean names and attributes vary by version and protocol, but key observation groups include:

- **Thread pool:** current thread count, current busy threads, max threads.
- **Connector:** connection count, request processing, bytes sent/received, and error signals where exposed.
- **Request processing:** max/processing time, request count, and error count via AccessLog/GlobalRequestProcessor.
- **Application:** request rate, status codes, endpoint latency, queue depth, and business correctness.
- **JVM:** heap/non-heap, GC, threads, class loading, direct buffers, and process RSS.

### JMX Is Not Automatically a Safe Dashboard

Remote JMX can grant deep JVM control. Never expose an unauthenticated or public JMX port. Prefer protected monitoring agents/collectors inside a management network; enable TLS/authentication and restrict source IPs when remote JMX is necessary.

### Application Metrics to Add

A servlet container does not know the business meaning of your counters. Export additional metrics:

| Metric | Meaning |
|---|---|
| request_total by route/status | Completed request counts by group |
| request_duration histogram | p50/p95/p99 and tail latency |
| active_requests | In-flight requests |
| executor_active_threads | Executing threads |
| executor_queue_depth | Queued tasks |
| executor_rejected_total | Rejected tasks |
| db_pool_active/pending | Connection pool state |
| downstream_latency | Time spent calling dependencies |
| lost_update/test_invariant_failures | Correctness verification in labs/tests |

Never attach unbounded-cardinality labels such as raw URLs, session IDs, user IDs, or query values to metrics. Use route templates and grouped status codes; keep sensitive details in access-controlled traces/logs.

## 26. Thread Dumps to Identify Where Threads Wait

When latency rises while CPU remains low, thread dumps show whether worker threads are:

- Waiting to borrow a database connection.
- Waiting on an HTTP downstream response.
- `BLOCKED` on a monitor/lock.
- `WAITING`/`TIMED_WAITING` on a queue, semaphore, or sleep.
- Executing CPU-bound code in `RUNNABLE` state.

Example taking a thread dump from a local JVM in an authorized environment:

~~~bash
jcmd <pid> Thread.print
~~~

Or use the matching JDK tool for your environment. Inside containers, PIDs and attach permissions depend on namespaces, users, and JDK images. Avoid granting broad `ptrace` capabilities in production just to grab a single dump.

### Reading Thread Dumps Systematically

1. Capture 3–5 dumps spaced several seconds apart while the issue is active.
2. Identify Tomcat worker thread names and recurring stack frames.
3. Compare the same thread across snapshots: is the stack advancing or stuck on the same call?
4. Look for `BLOCKED` threads and monitor owners; check for deadlock cycles if reported.
5. Cross-check pool metrics: busy workers, pending DB pool waiters, active downstream connections.
6. Redact sensitive data before storing or sharing dumps.

A `WAITING` thread alone does not prove deadlock; it may simply be an idle pool worker. Likewise, a `RUNNABLE` thread may be performing native I/O or waiting to be scheduled. Combine multiple dumps with metrics.

## 27. Java Flight Recorder and Lock Contention

JFR can record thread states, monitor contention, allocations, GC, socket/file I/O, and other runtime events depending on JDK/config. It helps pinpoint **lock wait times**, allocation pressure, or downstream waits.

Example taking a short lab recording:

~~~bash
jcmd <pid> JFR.start name=concurrency-lab settings=profile duration=60s filename=/tmp/concurrency-lab.jfr
~~~

Option syntax and file write permissions depend on the JDK. Ensure `/tmp` has ample space, bound the recording duration, and protect the output file; JFR recordings can contain class names, paths, URLs, or application data depending on enabled events.

### Signals to Look For

- Elevated monitor enter/block times on the same lock.
- Prolonged thread park/queue waits.
- Allocation rates scaling steeply with concurrent requests.
- GC pauses rising alongside queues/backlogs.
- Socket read/write latency rising when downstream slows down.
- Unusual thread count growth from unbounded executors or thread leaks.

Do not leave verbose JFR profiling enabled indefinitely in production. Choose an appropriate profile, duration, and retention policy, then compare before/after changes.

## 28. Session Lab: Two Requests Updating a Cart Concurrently

Send two concurrent requests that add items to a `Cart` object stored in `HttpSession`. A naive implementation might use `ArrayList`:

~~~java
public final class Cart {
    private final List<String> items = new ArrayList<>();

    public void add(String item) {
        items.add(item);
    }

    public int size() {
        return items.size();
    }
}
~~~

`ArrayList` is not thread-safe. Two requests calling `add` simultaneously can lose updates or corrupt internal state. Synchronizing `add`/`size` protects the object within one JVM:

~~~java
public final class SynchronizedCart {
    private final List<String> items = new ArrayList<>();

    public synchronized void add(String item) {
        items.add(item);
    }

    public synchronized int size() {
        return items.size();
    }
}
~~~

This remains local state for one session in one JVM. If session replication or an external session store serializes the object, inspect serialization/versioning and semantics; `synchronized` does not coordinate objects deserialized on another node.

### Test Steps

1. Create a session and store a `Cart`.
2. Open two client requests carrying the same session cookie.
3. Send 100 `add` calls concurrently from each client.
4. Read the final size; expect 200 if every request was accepted.
5. Repeat with the unsynchronized `ArrayList` and the synchronized implementation.
6. Repeat across two Tomcat nodes if your lab has a cluster.

Across multiple nodes, a local `synchronized` `Cart` on each node does not lock the corresponding copy on another node. Use an external store/transaction or optimistic version checks.

## 29. Database Lab: Two Requests Reserving Inventory Concurrently

A better business check than a simple counter is **never allowing reservations to exceed available stock**.

Suppose SKU A has `available = 10`. Send 100 requests, each attempting to reserve 1 unit. Valid results require:

- Total successful reservations do not exceed 10.
- `available` never goes negative.
- Total successful reservations equal the committed reservation records.
- Retries using the same idempotency key do not create duplicate reservations.

### Execution Steps

1. Reset the lab database fixture to `available = 10`.
2. Send 100 concurrent POST requests with distinct request IDs.
3. In the service, run a conditional `UPDATE` and inspect rows affected.
4. Insert the reservation record in the same transaction when the update succeeds.
5. Re-read `available` and reservation counts after all transactions finish.
6. Repeat with optimistic or pessimistic locking if business rules require it.

**Never simulate balances/inventory using only an `AtomicInteger` in a Servlet** if production runs multiple instances. The database must be the source of truth; tests must verify transaction commit/rollback and duplicate handling.

## 30. Planning Stepped Load Benchmarks

A test plan can ramp load in stages:

| Stage | Target Concurrency | Duration | Purpose |
|---|---:|---:|---|
| Smoke | 1-5 | 1-2 minutes | Verify endpoints and seed data |
| Warm-up | 5-10 | 2-5 minutes | JIT, class loading, pool warm-up |
| Baseline | 10-25 | 5 minutes | Measure initial steady-state performance |
| Load | 50 | 5-10 minutes | Observe latency/throughput trends |
| Stress | 100, 200... | Short steps | Identify bottlenecks in a controlled way |
| Soak | Expected load | 30-60 minutes or per target | Detect leaks, pool exhaustion, state drift |
| Recovery | Drop back to baseline | 5 minutes | Do queues drain and latency recover? |

This is a starter template, not a mandatory schedule. Abort the test if error rates, p99, CPU, heap, DB pool, queues, or downstreams breach agreed safety thresholds. Never keep pushing load solely to find an absolute breaking point once instability appears.

### Keeping Comparisons Fair

- Use the exact same WAR/config/database fixture.
- Reset state before each run and verify the reset succeeded.
- Keep the load generator machine, protocol, TLS, connection reuse, and payload identical.
- Do not run other tests concurrently on the same server.
- Repeat measurements; record medians/ranges and outliers instead of cherry-picking the best run.
- Separate correctness tests from performance tests if heavy logging/assertions skew load, while still keeping at least one test verifying business invariants under concurrency.

## 31. Backpressure, Timeouts, and Queue Limits

When arrival rate exceeds processing capacity over a sustained period, queues grow. Unbounded queues drive latency and memory up until the system can no longer serve useful work. **Backpressure** slows, throttles, or rejects new work to protect the healthy portion of the system.

Cooperating mechanisms typically include:

- Bounded thread pools and bounded queues.
- Per-endpoint/per-tenant concurrency limits.
- Connection pools with max size and acquisition timeouts.
- Downstream connect/read/response timeouts.
- Rate limiting and admission control at the gateway/application.
- Circuit breakers for persistently failing dependencies.
- Bulkheads separating pools for critical vs. heavy workloads.
- HTTP 429 or 503 with appropriate retry guidance when unable to accept more work.

### Why Unbounded Queues Are Dangerous

Queues merely delay rejection. If a server completes 100 requests/s while receiving 200 requests/s over time, the backlog grows by 100 requests every second. Requests waiting too long hit client/proxy deadlines and trigger retries that add even more load. When workers finally process already-expired requests, resources are wasted further.

### Timeouts Need an End-to-End Budget

Design timeouts hierarchically:

~~~text
Client deadline
  > Gateway/proxy timeout
    > Tomcat/application request budget
      > DB/downstream call budgets
~~~

Exact ordering depends on architecture, yet there must be an **overall deadline** with nested timeouts shorter than remaining budgets. A request should never wait 30 seconds on a DB query if the gateway closes the connection after 10 seconds.

Do not set socket timeouts alone. Tasks in an application executor also need deadlines/cancellation; when a client disconnects, consider canceling unneeded work and ensure transactions/resources are closed.

## 32. Common Failure Scenarios Under Higher Concurrency

| Symptom | Likely Cause | Evidence to Collect |
|---|---|---|
| Counter lower than successful requests | Lost update on mutable field | Final counter, race window, thread dump |
| Corrupt HashMap or missing entries | Concurrent structural mutation | Stack traces, map operations |
| p99 spikes while CPU stays low | Workers waiting on DB/downstream/locks | Pool pending waiters, thread dump |
| 100% CPU, flat throughput | CPU saturation, contention, context switching | CPU profiles, runnable threads, JFR |
| 503/rejected tasks | Executor queue/pool hit limit | Active threads, queue depth, rejection count |
| DB pool timeout | Worker concurrency exceeds DB capacity | Active/pending connections, query latency |
| Concurrent requests on one session lose items | Non-thread-safe session attribute object | Hashed session ID, concurrent calls |
| Memory grows over time | Queue/cache/thread/ThreadLocal leak | Heap histogram, queue size, thread count |
| Metaspace grows across redeploys | Thread/executor retaining old classloader | Thread dump, leak warnings, classloader refs |
| Request processed twice | Client retry after timeout, non-idempotent op | Idempotency key, transaction/audit records |
| Async requests never finish | Missing `complete` or callback race | Async timeout/error metrics |
| Queue drains very slowly after peak | Downstream bottleneck or overly deep queue | Queue age, arrival/completion rates |

### Do Not Treat Every Symptom with maxThreads

If the DB pool is exhausted, increasing Tomcat `maxThreads` increases the number of workers stalled on the DB. If a lock serializes requests, adding threads puts more threads in line for the lock. If CPU is already saturated, extra threads add scheduling overhead. **Locate the bottleneck with metrics and thread dumps before resizing pools.**

## 33. Runbook for Tomcat Overload During Practice

### Step 1 — Protect the System

Run only in authorized lab/staging environments. Stop ramping load if p99/error rates exceed thresholds, DB pools saturate, heap/GC turn abnormal, or a node becomes unstable. Never attempt to "crash production to find its limit."

### Step 2 — Classify the Bottleneck

1. High CPU and many `RUNNABLE` threads: inspect CPU-bound code, serialization, regex, crypto, or contention.
2. Low CPU, busy workers: inspect DB/downstream waits, locks, and socket I/O.
3. Executor queue growing: arrival rate exceeds service rate or downstream is slow.
4. Rejections rising: pool/queue hit limit; inspect policy and retries.
5. Heap/GC rising: inspect queues, request buffers, cache cardinality, and object retention.
6. DB pool pending rising: inspect connection acquisition, transaction durations, and query plans.

### Step 3 — Gather Evidence

- Snapshot Tomcat/JMX thread pools and Connectors.
- Application metrics: p50/p95/p99, requests/s, and error counts.
- DB pool/downstream pool metrics.
- Thread dumps taken a few seconds apart.
- Short controlled JFR recording if needed.
- Redacted logs containing request/trace IDs.
- Counters/business invariants and actual successful request counts.

### Step 4 — Mitigate in a Controlled Manner

- Lower concurrency or rate at the load generator/gateway.
- Pause heavy workloads or throttle expensive endpoints.
- Restore degraded dependencies before enlarging worker pools.
- Align queues/timeouts with overall deadlines.
- Fail fast with 429/503 instead of holding requests indefinitely.
- If a restart is needed, drain traffic and preserve telemetry/logs beforehand.

### Step 5 — Verify Recovery

Drop load back to baseline; verify queues drain, p99/error rates recover, DB pools normalize, no hung tasks remain, and correctness checks still pass. Then re-run stepped tests changing one configuration variable at a time.

## 34. Capstone Lab — Comparing Three State Strategies

Run the same workload, request count, and concurrency across three implementations:

| Version | Update Mechanism | Result to Observe |
|---|---|---|
| A | `int` field + `count++` | Potential lost updates |
| B | `AtomicLong.incrementAndGet()` | Atomic per call within one JVM |
| C | `LongAdder.increment()` | Multi-writer telemetry; snapshot not linearizable |

For each version, record:

- Requests sent, successful requests, and errors.
- Final counter after all requests finish.
- Throughput, p50/p95/p99.
- CPU, heap/GC, active/max workers, and queues.
- Number of runs and warm-up conditions.

Never conclude `LongAdder` is "faster" if the test lacked sufficient contention or the load generator was bottlenecked. Never compare final counters across A/B/C without resetting state or when requests failed. Where exactness is required, correctness is a prerequisite; compare performance only after semantics match.

## 35. Checklist Before Shipping Concurrent Code to Production

1. Identify which objects are shared across requests/threads.
2. Separate request-local data from Servlet/Filter fields.
3. Never rely on one Servlet instance per request.
4. Never use `SingleThreadModel` as a solution.
5. Distinguish atomicity, visibility, and ordering.
6. Never assume `volatile` makes read-modify-write atomic.
7. Use immutable objects when state does not require mutation.
8. Choose `AtomicLong`/`LongAdder` by semantics, not benchmarks alone.
9. Use `ConcurrentHashMap` for map structure; protect mutable values separately.
10. Use compound operations (`compute`/`merge`/`putIfAbsent`) instead of check-then-act.
11. Use `synchronized`/`Lock` to guard multi-field invariants.
12. Keep critical sections short; avoid remote I/O inside locks.
13. Account for `HttpSession` receiving concurrent requests.
14. Never retain request/response objects in static/singleton/`ThreadLocal` fields.
15. Remove `ThreadLocal` values in `finally` and propagate context explicitly across async boundaries.
16. Use database transactions/constraints for business state across JVMs.
17. Use idempotency keys for retries with side effects.
18. Never treat sticky sessions as distributed state.
19. Bound executors and queues; implement rejection/backpressure.
20. Set timeouts/deadlines on requests, DB calls, downstreams, and async tasks.
21. Never spawn a new thread/executor per request.
22. Shut down executor/listener/cache resources in lifecycle hooks.
23. Test for thread/classloader leaks across redeploys.
24. Monitor active/busy/max threads, queues, rejections, and connection limits.
25. Monitor DB/downstream pool saturation alongside Tomcat.
26. Use thread dumps/JFR when needed, with proper data redaction.
27. Load-test on staging in stepped increments with explicit stop conditions.
28. Verify the load generator is not the bottleneck.
29. Measure throughput, percentiles, errors, and business correctness together.
30. Repeat tests with identical artifacts/configs and clean state resets.
31. Test multiple Tomcat nodes if production scales horizontally.
32. Verify session/cache/message schema compatibility for rolling upgrades.
33. Never run destructive stress tests on production.
34. Maintain runbooks for load shedding, draining, rollback, and recovery.

## 36. References

- Apache Tomcat 10.1 Configuration Reference — HTTP Connector: https://tomcat.apache.org/tomcat-10.1-doc/config/http.html
- Apache Tomcat 10.1 Executor Configuration: https://tomcat.apache.org/tomcat-10.1-doc/config/executor.html
- Apache Tomcat 10.1 Monitoring and Management: https://tomcat.apache.org/tomcat-10.1-doc/monitoring.html
- Jakarta Servlet Specification (lifecycle, threading, async processing): https://jakarta.ee/specifications/servlet/
- Java Language Specification — Threads and Locks / Java Memory Model: https://docs.oracle.com/javase/specs/jls/se21/html/jls-17.html
- Java Concurrency Utilities: https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/package-summary.html
- AtomicLong API: https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/atomic/AtomicLong.html
- LongAdder API: https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/atomic/LongAdder.html
- ConcurrentHashMap API: https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ConcurrentHashMap.html
- Java Flight Recorder and jcmd: https://docs.oracle.com/en/java/javase/21/docs/specs/man/jcmd.html
- Apache JMeter: https://jmeter.apache.org/
- wrk HTTP benchmarking tool: https://github.com/wg/wrk
- ApacheBench documentation: https://httpd.apache.org/docs/2.4/programs/ab.html

These sources serve as starting references; always consult documentation for the exact JDK/Tomcat/Servlet API version you run. Connector and Executor defaults, MBean names, and protocol behavior can change across releases and Connector implementations.

## Conclusion

**Tomcat can execute multiple requests concurrently on the same Servlet/Filter instance, so all shared mutable state requires an explicit thread-safety strategy.** Local variables do not automatically make referenced objects private; `volatile` does not make increments atomic; `ConcurrentHashMap` does not protect mutable values; and `synchronized` in one JVM does not protect state across nodes.

The lab should begin with observable lost updates, fix them with `AtomicLong`/`LongAdder` or locks matched to semantics, and verify again with the identical workload. From there, extend to sessions, database transactions, distributed state, Tomcat Executors, and async processing. Measure throughput, p95/p99, errors, workers/queues, DB/downstream pools, and correctness; raising `maxThreads` is not a universal fix for every bottleneck.

A production application safe under concurrent load requires **clear state ownership, atomic business operations, bounded queues, timeouts/backpressure, context cleanup, and repeatable testing against the real Tomcat runtime**. Success is not merely getting many HTTP 200 responses, but ensuring every operation executes accurately per contract without lost/corrupted data and that the system recovers cleanly when load exceeds capacity.
