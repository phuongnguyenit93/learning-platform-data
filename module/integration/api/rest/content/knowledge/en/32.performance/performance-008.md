# Thread Pools, Virtual Threads, and Real Resource Limits

> **Chapter:** Performance  
> **Module:** **INTEGRATION_API_REST** — learn REST API design around resources, URIs, HTTP methods and status codes, and clear data contracts; practice pagination, caching, idempotency, OpenAPI, authentication, authorization, error handling, and testing using Java/Spring or equivalent technologies.
>
> **Key message:** Adding threads does not automatically make a REST API process more transactions. A *platform thread pool* bounds and reuses OS threads; *virtual threads* reduce the cost of holding threads while tasks wait on I/O. Both still contend for the same CPU, heap, database connections, sockets, downstream rate quotas, and locks. Handling load requires **admission control, timeouts, work bounds, and backpressure** grounded in real capacity.

## 1. Context, Objectives, and Design Questions

Suppose `orders-api` exposes:

- `GET /v1/orders/{id}`: reads from PostgreSQL and calls `inventory-api` if status verification is needed.
- `POST /v1/orders`: checks authorization, writes to DB, calls `payment-api` with a timeout.
- `GET /v1/orders`: filters, paginates, and can generate heavy queries.
- `POST /v1/report-jobs`: accepts report export jobs taking several minutes.

Under normal load, a request takes around 300 ms while spending only 12 ms on CPU; the rest is waiting on network/DB. As traffic rises, the application might have:

```text
HTTP in-flight:     1,200 requests
DB pool:               16 connections
payment-api quota:     80 requests/second
CPU:                    4 vCPU
Heap:                   2 GiB
Kafka/worker queue:  1,000 pending jobs
```

An engineer sees the thread pool busy and raises it from 200 to 2,000 threads. Latency can **get worse**: 2,000 requests queue behind 16 DB connections, queues lengthen, context switching and heap usage climb, and `payment-api` gets hammered by retries. Switching to 20,000 virtual threads also **does not** turn 16 DB connections into 20,000.

After this lesson, you will be able to:

1. Explain differences among OS/platform threads, virtual threads, worker pools, task queues, concurrency, and throughput.
2. Predict bottlenecks using **Little's Law**, CPU service time, DB connection hold time, and downstream limits.
3. Choose platform thread pools or virtual threads appropriately for CPU-bound work and blocking I/O in Java 21+/Spring Boot.
4. Design concurrency bounds, queues, deadlines, retries, and controlled load shedding using HTTP `429`/`503`.
5. Configure and test real Java/Spring setups while avoiding pitfalls like unbounded thread pools, unbounded queues, blocking inside monitors, leaked permits, and using `@Async` in place of durable jobs.
6. Read metrics, thread dumps, and JFR to distinguish **thread starvation** from **downstream resource exhaustion**.

## 2. Foundations: Tasks, Platform Threads, and Virtual Threads

### 2.1. Platform Threads

A **platform thread** in Java typically maps to an OS-scheduled thread. When Java executes blocking I/O (such as a synchronous JDBC or HTTP call), the platform thread remains blocked; the thread and its stack stay allocated until execution resumes.

An `ExecutorService` backed by `ThreadPoolExecutor` typically uses a **bounded number of platform threads** plus a task queue:

```mermaid
flowchart LR
    R[HTTP request / task] --> Q[Bounded queue]
    Q --> P[Platform thread pool]
    P --> CPU[CPU work]
    P --> IO[Blocking DB / HTTP]
    IO --> P
    P --> D[HTTP response]
```

Implications:

- A 32-worker pool allows roughly at most 32 active tasks in the pool at once, even if several are waiting on I/O.
- The 33rd task typically waits in the queue or is rejected per policy.
- Long queues inflate p99 and mask overload; an overly small pool keeps CPU steady while underutilizing I/O.
- Platform threads remain valuable for bounded CPU-bound tasks, libraries tied to native threads, or work requiring strict scheduling control.

Do not call every `ThreadPoolExecutor` the "HTTP request thread pool": a system can have separate pools for the Servlet container, DB connections, HTTP clients, `@Async`, scheduled tasks, and background workers. Each pool guards a **different resource**.

### 2.2. Virtual Threads (Java 21+)

A **virtual thread** is a `java.lang.Thread` scheduled by the JVM onto a pool of **carrier threads** (platform threads). Many virtual threads can exist cheaply when most of their time is spent waiting on I/O that supports parking/unmounting. Virtual threads are a **concurrency** mechanism; they do not speed up CPU computation on the same cores.

```mermaid
flowchart LR
    subgraph V[Virtual threads - many tasks]
        V1[VT /orders 1]
        V2[VT /orders 2]
        V3[VT /orders 3]
        V4[VT /orders 4]
    end
    subgraph S[JVM scheduler]
        C1[Carrier 1]
        C2[Carrier 2]
    end
    V1 --> C1
    V2 --> C2
    V3 --> C1
    V4 --> C2
    C1 --> R[CPU cores]
    C2 --> R
    V1 -. blocked I/O, parking .-> DB[(Database)]
    V3 -. blocked I/O, parking .-> UP[HTTP upstream]
```

When a virtual thread waits on a JVM-supported blocking API, the JVM can **unmount** it from its carrier so the carrier can run another virtual thread. When I/O becomes ready, the virtual thread is rescheduled. This makes the "one thread per request" style practical at higher thread counts for I/O-bound workloads.

**What virtual threads do not change:**

- They do not multiply CPU cores, DB connections, rate quotas, sockets, or memory endlessly.
- They do not turn a 100 ms CPU-bound task into 10 ms.
- They do not turn JDBC/HTTP calls into non-blocking wire protocols; application code stays blocking while the JVM optimizes waiting where supported.
- They do not automatically eliminate lock contention, deadlocks, queue explosions, or native calls that pin carriers.
- They do not turn a long-running HTTP request into a durable async operation; browsers and proxies still enforce timeouts.

### 2.3. Quick Comparison

| Criterion | Fixed platform thread pool | Virtual thread per task/request |
|---|---|---|
| Cost of I/O-waiting threads | Significant; pools exhaust easily when many requests wait | Lower when unmounting works |
| Scheduling | OS schedules platform threads | JVM schedules VTs onto carriers; OS schedules carriers |
| CPU-bound work | Pool sized near core count is easy to control | Many VTs still contend for the same CPU; no speedup from thread count |
| Overload throttling | Can use worker count + bounded queue | Must build explicit admission/quotas; creating VTs has no built-in cap |
| Thread-local | Usable, though leaks if uncleaned in pools | Usable, yet each VT keeps its own copy; thousands of VTs inflate memory |
| Code style | Familiar blocking code | Familiar blocking code on Java 21+, easier gradual migration |
| Operational risks | Long queues, context switching, pool exhaustion | Excessive waiting tasks, DB/downstream saturation, pinning/native blocking |
| Active task count | Workers + queue; explicit cap if bounded | No default cap in `newVirtualThreadPerTaskExecutor` |

**Never treat "a 1,000-thread virtual thread pool" as a design target.** Virtual threads are created per task; resource limits should protect **DB/downstream entry points**, with a separate cap on waiting tasks.

## 3. Distinguishing Concurrency, Throughput, and Latency with Numbers

**Concurrency** is the number of operations in progress simultaneously. **Throughput** is completed requests per second. **Latency** is elapsed time from request send to response receipt.

In steady state, Little's Law expresses the average relationship:

\[
L = \lambda W
\]

Where:

- `L`: average number of requests in the system (*in-flight*).
- `λ`: steady-state completion throughput per second.
- `W`: average time a request spends in the system.

For example, at 150 requests/second and 0.4 seconds average latency:

\[
L = 150 \times 0.4 = 60 \text{ requests in-flight}
\]

If average CPU per request is 12 ms:

\[
150 \times 0.012 = 1.8 \text{ CPU-seconds/second}
\]

That requires roughly 1.8 CPU cores continuously busy *for measured request work alone*, excluding GC, runtime overhead, network stack, or other workloads.

If each request **holds a DB connection** for 80 ms on average:

\[
L_{\mathrm{DB}} = 150 \times 0.08 = 12 \text{ DB connections}
\]

An 8-connection Hikari pool has a theoretical ceiling around `8 / 0.08 = 100` operations/second if every connection stays busy and every request holds one for 80 ms. Demand of 150/s exceeds that capacity: DB wait queues will grow even with 10,000 virtual threads. A 16-connection pool handles an average concurrency of 12/16, yet **does not guarantee good p95/p99** because hold times skew, slow queries and long transactions occur, and other workloads compete.

### 3.1. From Telemetry to Capacity Planning

| Observed signal | Rising while CPU stays idle | Where to investigate |
|---|---|---|
| Platform threads `WAITING` | Workers blocked on I/O, locks, or queues | Classify stack traces: DB, HTTP, locks, pools, sleep |
| Hikari `pending connections` | Requests waiting for DB connections | Query time, transaction duration, leaks, pool size, DB max connections |
| HTTP client pool pending | Requests waiting for downstream connections | Max connections, response closing, timeouts, upstream quotas |
| DB lock wait | Transactions holding locks too long | Transaction scopes, indexes, isolation, concurrent updates |
| Queue depth + queue age | Arrival rate > processing rate | Admission/rejection, worker capacity, retry amplification |
| CPU ~100%, many runnable threads | CPU is the bottleneck | Trim CPU work, profile, scale CPU, cap active CPU tasks |
| Rising GC pauses/heap | Large payloads/caches/thread-locals/task counts | Heap allocations, response size, pending jobs, memory bounds |
| p99 rising while median stays flat | Tail bottleneck, timeouts/retries/locks | Trace slow requests, dependency tails, contention |

An **unstable** system with an unbounded growing queue violates steady-state Little's Law assumptions. Measure arrival, completion, and rejection rates separately. **Never infer p99 from mean `W`**: tail distributions and queuing govern high-load behavior.

### 3.2. Waiting Time Is Where Virtual Threads Help

Suppose 200 concurrent requests each spend only 10 ms on CPU while waiting 290 ms on a downstream service. A fixed pool of 32 platform threads forces queuing once 32 threads are waiting. Virtual threads can keep more waiting requests alive without tying up 200 carrier threads.

However, if that downstream permits only **20 concurrent calls**, letting 200 requests hit it simultaneously only increases downstream queuing and timeouts. Place a 20-permit semaphore/bulkhead before the call and return `503`/`429` per policy when capacity is full.

## 4. Platform Thread Pools: Workers, Queues, and Rejection

`ThreadPoolExecutor` exposes key tuning knobs:

- `corePoolSize`: baseline workers retained (subject to config/state).
- `maximumPoolSize`: upper bound on platform workers.
- `workQueue`: holds tasks while core workers are busy; unbounded queues risk RAM bloat and long waits.
- `keepAliveTime`: idle timeout for workers above core (when applicable).
- `RejectedExecutionHandler`: behavior when shut down or unable to accept tasks.

**Key trap:** With an unbounded `LinkedBlockingQueue`, an executor usually never scales beyond `corePoolSize` because the queue always has room. `maximumPoolSize` effectively never kicks in under normal load while the queue grows without limit.

### 4.1. Java Example for a Bounded CPU-Bound Task Pool

```java
package example.orders.capacity;

import java.util.concurrent.*;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class CpuWorkConfiguration {
    @Bean(destroyMethod = "shutdown")
    ExecutorService cpuWorkPool() {
        return new ThreadPoolExecutor(
            4, 4,
            0L, TimeUnit.MILLISECONDS,
            new ArrayBlockingQueue<>(32),
            new ThreadPoolExecutor.AbortPolicy()
        );
    }
}
```

With 4 workers and a queue of 32, the executor holds roughly **4 running tasks + 32 queued tasks**; beyond that it throws `RejectedExecutionException`. Four is an example for heavy CPU tasks on 4 vCPUs, not a universal rule. If cgroup CPU quotas restrict CPU below `availableProcessors`, measure and size accordingly.

- At the HTTP boundary, map rejections to `503 Service Unavailable` for cluster/instance capacity limits or `429 Too Many Requests` for caller quotas.
- **Never enable `CallerRunsPolicy` unconditionally** on Servlet threads: it executes heavy CPU tasks directly on the request thread, triggering timeouts and cascading overload.
- Use bounded queues for realistic latency caps while still measuring queue wait; `queueSize=32` does not guarantee tasks meet their deadline.
- Executors require shutdown lifecycles, graceful drain, and cancellation. `shutdown()` does not wait for all tasks to finish on its own; implement application shutdown policy.

### 4.2. Never Share One Pool Across Unrelated Workloads

An HTTP API runs 50 ms interactive queries, 2-second email sends, and 4-minute exports. Sharing one 16-worker pool lets exports starve fast GETs. Separate **resource classes**:

```text
Interactive GET  -> DB connection pool + read concurrency cap
Short CPU work   -> small bounded platform thread executor
Outbound HTTP    -> per-dependency bulkhead + connection/time limits
Multipart upload -> stream/byte/concurrency caps
Long export      -> durable job queue + limited workers
```

For uploads and long jobs, adding virtual threads does not cap disk bytes, temp files, heap, antivirus workers, or storage throughput. Long queues require TTLs, retention policies, and explicit cancellation.

## 5. Virtual Threads in Java 21+: Using Them Properly and Avoiding Pitfalls

### 5.1. Virtual Thread Per Task

Java 21 provides `Executors.newVirtualThreadPerTaskExecutor()`:

```java
package example.orders.demo;

import java.time.Duration;
import java.util.concurrent.*;

public final class VirtualThreadDemo {
    public static void main(String[] args) throws Exception {
        // Small app example: manage executor lifecycle at program scope.
        try (ExecutorService executor =
                 Executors.newVirtualThreadPerTaskExecutor()) {

            Future<String> a = executor.submit(() -> {
                Thread.sleep(Duration.ofMillis(150)); // simulate blocking I/O
                return "order-A";
            });
            Future<String> b = executor.submit(() -> {
                Thread.sleep(Duration.ofMillis(150));
                return "order-B";
            });

            System.out.println(a.get(1, TimeUnit.SECONDS));
            System.out.println(b.get(1, TimeUnit.SECONDS));
        }
    }
}
```

`Thread.sleep` on a virtual thread yields its carrier, allowing both tasks above to wait concurrently. **Never create and close an executor per HTTP request**: manage executors at service scope or let the framework handle them. `ExecutorService.close()` waits for active tasks to finish per lifecycle; it is not an instant task-cancellation hammer.

Virtual threads fit well for:

- Servlet requests performing blocking I/O with compatible Java APIs.
- Multiple independent HTTP/DB I/O calls, paired with **downstream concurrency bounds**.
- Short I/O tasks with explicit deadlines and error-propagation rules.

They fit poorly when:

- Heavy CPU-bound tasks keep cores continuously busy: cap active CPU workers instead.
- Libraries or native code block without yielding carriers as expected.
- Hundreds of thousands of tasks pile up waiting on one resource while holding large stacks/`ThreadLocal` data.
- Long-running work must survive restarts: use durable job queues/stateful workers.

### 5.2. Spring Boot with Virtual Threads

From **Spring Boot 3.2+** on **Java 21+**, virtual threads can be enabled for Boot-supported components:

```yaml
spring:
  application:
    name: orders-api
  threads:
    virtual:
      enabled: true
  datasource:
    hikari:
      maximum-pool-size: 16
      connection-timeout: 500
```

`maximum-pool-size: 16` bounds **Hikari DB connections** in this instance; it **does not** cap HTTP requests or virtual threads. `connection-timeout` (milliseconds here) caps waiting for a pool connection, not SQL statement execution time. Configure query/transaction timeouts at the JDBC/ORM/DB layers per contract.

Consequences to verify in your own application:

- Supported servlet containers can run request handling on virtual threads per Boot configuration. **Do not** assume every custom executor, JDBC pool, Tomcat connector detail, or third-party library switches to virtual threads automatically.
- Properties like `server.tomcat.threads.max` used for platform workers **no longer measure active requests** once requests run on virtual threads. Check runtime behavior, thread dumps, and real metrics.
- Virtual threads are daemon threads; apps relying solely on virtual-thread schedulers may need `spring.main.keep-alive=true` to stay alive as intended. Web apps with server/listener threads usually stay alive already, though never confuse keep-alive flags with capacity control.
- Newer Boot/JDK releases may evolve integration details; consult documentation for your exact deployed versions and benchmark your own workload.
- Enabling virtual threads **never replaces** Hikari pools, HTTP client timeouts, retry budgets, authentication/authorization, or rate limiting.

### 5.3. Pinning and Special Blocking Cases

On **JDK 21–23**, a virtual thread can become **pinned** to its carrier when blocking inside certain `synchronized` blocks or native/foreign calls. Prolonged pinning shrinks available carriers, causing "virtual threads are enabled yet everything still stalls".

Risky pattern on JDK 21:

```java
public final class BadPaymentGateway {
    private final Object monitor = new Object();

    public void charge() throws Exception {
        synchronized (monitor) {
            // Slow blocking network call inside a monitor.
            paymentHttpClient.executeCharge(); // illustrative
        }
    }
}
```

Another flaw here is **serializing every request through one lock**, regardless of pinning. **JDK 24, JEP 491** largely removes pinning caused by `synchronized` monitors, yet *lock contention*, native/foreign blocking, and downstream connection caps remain. Never "fix" this by deleting locks blindly; profile to isolate bottlenecks, shrink critical sections, and enforce appropriate concurrency caps.

When protecting small in-memory state, keep the lock brief and move HTTP calls **outside** the synchronized block:

```java
public void charge() throws Exception {
    PaymentCommand command;
    synchronized (monitor) {
        command = snapshotCommandAndUpdateLocalState();
    }
    paymentHttpClient.executeCharge(command); // no monitor held over network wait
}
```

If business logic requires ordering or deduplication on payments, separating the lock must pair with transactions, idempotency, or state machines to avoid races. `ReentrantLock` alone does not guarantee semantic consistency. JFR emits virtual-thread pinning events on supported JDKs; **event presence and exact semantics depend on JDK version**. Measure on your target JVM rather than relying on generalities.

### 5.4. `ThreadLocal`, MDC, `SecurityContext`, and Memory

Virtual threads support `ThreadLocal`, yet if each virtual thread holds a 1 MiB cache, 10,000 threads retain massive memory. Never store DB connections, HTTP clients, large byte buffers, or huge object graphs in `ThreadLocal` per request. Clear MDC/tracing context in `finally` and use framework context propagation for async work.

Spring Security contexts normally bind to the request thread via Spring's mechanisms. When spawning tasks with `Executors.newVirtualThreadPerTaskExecutor()`, **neither `SecurityContext` nor MDC propagates automatically to every child task**. Use delegating/wrapped executors or pass verified principal/scopes explicitly per policy. Accept tenant/identity only from verified security contexts, never from client-declared headers or query params.

**Never use `ThreadLocal` as an uncontrolled "permission carrier" into background jobs**: once the HTTP request ends, its auth context expires; background jobs must persist verified subject/tenant/claims and re-authorize execution and result reads per policy.

## 6. Real Resource Limits: Threads Are Only One Layer

### 6.1. Necessary Limit Types

| Resource | Recommended bound | What happens if you only add threads |
|---|---|---|
| CPU | Bounded CPU executor, concurrency/CPU quotas; optimize serialization/filters | Runnable tasks fight for CPU, context switches spike, p99 rises |
| DB connections | Hikari `maximumPoolSize`, acquire timeout, query timeout | Many threads queue behind few connections; DB overloads if pool grows blindly |
| DB queries/transactions | Indexes, pagination, statement timeouts, lock durations, row caps | Heavy table scans, cross-locking, cascading timeouts |
| Outbound HTTP | Connection limits, per-host bulkheads, connect/response timeouts, retry budgets | Floods downstreams, exhausts sockets, triggers retry storms |
| Heap/RAM | Max body bytes, JSON nesting, object size, queue depth, `ThreadLocal` size | OOM when thousands of tasks hold bodies/buffers |
| Queues | Max pending, max queue age, deadlines, rejection | Silent latency creep, stale tasks still execute |
| Uploads | Max multipart/request bytes, concurrent upload cap, scan/quarantine | Exhausts disk/temp/CPU regardless of lightweight threads |
| Long jobs | Durable queues, max queued/running per tenant, TTL, retention | Hours-long VTs still die on restart without durable admission |
| Tenant fairness | Per-tenant quotas/concurrency using trusted identity | One noisy tenant starves pools/DB quotas for everyone else |
| External API billing | Rate/cost quotas, timeouts, circuit breakers | Unexpected call spikes and runaway bills |

**Place capacity bounds right in front of expensive resources**, paired with early rejection at the gateway/app so millions of requests are not accepted only to pile up on backend pools.

### 6.2. Global Bulkheads and Per-Tenant Quotas Are Orthogonal Dimensions

A request may be authorized with plenty of tenant quota left yet still be rejected because the cluster-wide DB is saturated. Conversely, the DB may have headroom while Tenant A sends 1,000 req/s, requiring Tenant A's quota to protect Tenant B.

```mermaid
flowchart TD
    R[HTTP request] --> AUTH[Authentication + Authorization]
    AUTH --> SIZE[Per-request size/complexity bounds]
    SIZE --> Q{Tenant rate/cost quota?}
    Q -->|No| C429[429 Too Many Requests]
    Q -->|Yes| G{Global / dependency bulkhead available?}
    G -->|No| C503[503 Service Unavailable]
    G -->|Yes| DB[(DB or downstream)]
    DB --> RELEASE[Release permit in finally]
    RELEASE --> RESP[200 / 201 / 4xx / 5xx per result]
```

A local `Semaphore` inside one instance bounds **only that instance**. Across 8 replicas with 16 permits each, cluster concurrency can reach 128. Use cluster-wide quotas, distributed admission tokens, queue partitioning, or system-wide capacity caps when global bounds are needed. Distributed state introduces races, timeouts, and failure modes—test under autoscaling.

### 6.3. Spring MVC: Rejecting Overload Before Touching the DB

Example controller receiving a Bearer token authenticated by Spring Security. `OrderService` enforces per-principal/tenant visibility. The limiter below allows 16 permits **per JVM** with no unbounded queue:

```java
package example.orders.api;

import java.util.concurrent.Callable;
import java.util.concurrent.Semaphore;
import org.springframework.stereotype.Component;

@Component
public final class DatabaseBulkhead {
    private final Semaphore permits = new Semaphore(16);

    public <T> T execute(Callable<T> work) throws Exception {
        if (!permits.tryAcquire()) {
            throw new GlobalCapacityExceeded();
        }
        try {
            return work.call();
        } finally {
            permits.release();
        }
    }
}
```

`GlobalCapacityExceeded` is a simple internal exception:

```java
package example.orders.api;

public final class GlobalCapacityExceeded extends RuntimeException {
    public GlobalCapacityExceeded() {
        super("global_capacity_exceeded");
    }
}
```

Controller:

```java
package example.orders.api;

import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/v1/orders")
public final class OrderController {
    private final DatabaseBulkhead bulkhead;
    private final OrderService orders;

    public OrderController(DatabaseBulkhead bulkhead, OrderService orders) {
        this.bulkhead = bulkhead;
        this.orders = orders;
    }

    @GetMapping("/{id}")
    public ResponseEntity<OrderDto> get(@PathVariable String id,
            Authentication principal) throws Exception {
        return bulkhead.execute(() ->
            ResponseEntity.ok(orders.findVisibleById(id, principal)));
    }
}
```

`OrderService` and `OrderDto` represent domain implementations added during integration. **Acquire the bulkhead permit before opening a transaction or borrowing a DB connection**; placing `@Transactional` outside the bulkhead opens the DB connection first and undermines load shedding. The bulkhead is just one layer: `orders.findVisibleById` still requires query bounds, deadlines, tenant/owner checks, Hikari sizing, and error mapping.

HTTP handler when permits are exhausted:

```java
package example.orders.api;

import org.springframework.http.*;
import org.springframework.web.bind.annotation.*;

@RestControllerAdvice
public final class CapacityAdvice {
    @ExceptionHandler(GlobalCapacityExceeded.class)
    ResponseEntity<ProblemDetail> busy(GlobalCapacityExceeded ex) {
        ProblemDetail detail = ProblemDetail.forStatusAndDetail(
            HttpStatus.SERVICE_UNAVAILABLE,
            "System is receiving too many concurrent requests");
        detail.setTitle("Capacity exhausted");
        return ResponseEntity.status(HttpStatus.SERVICE_UNAVAILABLE)
            .header(HttpHeaders.RETRY_AFTER, "1")
            .cacheControl(CacheControl.noStore())
            .body(detail);
    }
}
```

Because this is **global/instance capacity exhaustion**, `503` is appropriate. For **per-caller/per-tenant rate quotas**, use `429` with `Retry-After` and clear quota metadata. A "1 second" value is a policy hint, not a guarantee that capacity will be free after exactly one second.

### 6.4. Why `tryAcquire()` Instead of Unbounded `acquire()`?

`acquire()` can park hundreds of thousands of virtual threads on a semaphore. While they may not occupy carriers, they still retain requests, stacks, object contexts, deadlines, sockets/sessions, and memory. Hidden queues behind semaphores make deadlines unpredictable.

`tryAcquire()` decides **admit or reject immediately** without queuing. If short waits are desired, `tryAcquire(timeout, unit)` must pair with a cap on waiting threads, timeouts, and cancellation; adding a timeout without bounding waiter count still leaks heap under spikes.

**Fairness risk:** non-fair semaphores by default can let certain callers grab slots repeatedly; if tenant fairness is required, per-tenant admission schedulers or partitioned queues work better than one global fair semaphore. Never derive quotas from a client-supplied `tenantId`: use the verified security context.

### 6.5. Hikari and DB Sizing

Companion configuration example:

```yaml
spring:
  datasource:
    hikari:
      maximum-pool-size: 16
      minimum-idle: 8
      connection-timeout: 500
```

`connection-timeout: 500` caps how long Hikari waits to hand out a connection (ms) before failing; it **does not** cap how long an active SQL query runs. Enforce JDBC statement timeouts, transaction deadlines, lock timeouts, and bounded pagination at the proper layers.

Oversized pools do not raise throughput indefinitely: DBs have finite CPU, disk IOPS, memory, max connections, and lock contention limits. If 10 app replicas × 16 Hikari connections = 160, also add background workers, admin tools, and other services into the total DB budget. Re-evaluate total connections under autoscaling so scaling the app does not take down the database.

If a request acquires a DB connection and makes an outbound HTTP call inside the transaction, connection hold time scales with upstream latency and starves other callers. Keep transactions short, never hold DB locks across network calls, and use outbox/saga patterns for cross-service consistency.

## 7. Timeouts, Deadlines, Cancellation, and Retries Belong Together with Threading

### 7.1. Multi-Tier Timeouts

A request traverses:

```text
Browser / mobile client
  -> CDN / gateway
  -> Servlet container
  -> Authentication & controller
  -> DB pool / JDBC query
  -> inventory-api / payment-api
```

Related yet distinct timeouts:

| Timeout | Protects | Does not replace |
|---|---|---|
| Client end-to-end deadline | Users do not wait forever | Server cancellation, DB timeouts |
| Gateway read/request timeout | Caps upstream connection waits | Business job deadlines |
| HTTP client connect timeout | Caps TCP/TLS socket opening | Read/response timeout once connected |
| HTTP client response timeout | Caps waiting on upstream response | Admission/bulkheads under high concurrency |
| Hikari connection timeout | Caps waiting for a DB pool slot | SQL statement/lock timeouts |
| SQL statement timeout | Aborts/cuts off slow queries | Query quotas and row limits |
| Job execution deadline | Stops workers from running forever | Idempotency, durable state, cancellation |

Configure timeouts from **remaining budget**: if the client waits at most 3 seconds, individual DB/HTTP calls should not each wait 30 seconds. Align timeouts with retry budgets, serialization, and network slack.

### 7.2. Interrupting a Virtual Thread Does Not Guarantee Rollback

`Future.cancel(true)` or interrupting a virtual thread can stop supported blocking calls and free carriers. However:

- Not every JDBC driver, native library, or downstream client aborts promptly on interrupt.
- Client disconnects do not automatically roll back committed DB transactions or reverse external payments.
- Handle `InterruptedException` properly, restoring the interrupt flag where responsible rather than swallowing it and continuing critical work.
- Retrying after a timeout can duplicate side effects; POSTs need idempotency keys, transactions, and outbox contracts.

In REST APIs, when commit status is unknown, clients should query status by ID or idempotency key before retrying. Blindly resending because a thread was interrupted can create duplicate orders.

### 7.3. Bounded Retries

```text
request -> payment-api 503
        -> retry 1 after backoff+jitter
        -> retry 2 while deadline remains
        -> fail with controlled HTTP error if budget exhausted
```

Never retry unboundedly. If browser, gateway, service, and HTTP client each retry 3 times, one request amplifies into `3 × 3 × 3 = 27` calls. Centralize retries in one responsible layer where possible, respect valid `Retry-After`, and pair with circuit breakers and downstream quotas.

### 7.4. Long Jobs Are Not "Keep a Virtual Thread Alive for 10 Minutes"

If an export takes minutes, return `202 Accepted` after **durably persisting/enqueuing the job**, with a job resource:

```http
POST /v1/report-jobs HTTP/1.1
Authorization: Bearer <access-token>
Idempotency-Key: <same-intent-key>
Content-Type: application/json

{"type":"ORDERS_EXPORT","from":"2026-11-01","to":"2026-11-15"}
```

```http
HTTP/1.1 202 Accepted
Location: /v1/report-jobs/job-72e4
Retry-After: 3
Content-Type: application/json

{"id":"job-72e4","state":"QUEUED"}
```

Workers enforce queue depth, concurrency caps, leases, max attempts, deadlines, cancellation, and retention. Neither Spring `@Async` nor a virtual thread executor **provides durable queuing** across restarts. `202` confirms durable acceptance, not job completion; protect job status and results by tenant/owner.

## 8. HTTP Semantics Under Overload and API Security

### 8.1. Status Codes Must Reflect the Cause

| Condition | Typical HTTP status | Client action |
|---|---|---|
| Invalid query/filter/body or exceeded parameter bounds | `400 Bad Request` or `422 Unprocessable Content` per contract | Fix request; do not retry verbatim |
| Upload exceeds byte cap | `413 Content Too Large` | Shrink or chunk payload per protocol |
| Missing/invalid token or lacking permission | `401 Unauthorized` / `403 Forbidden` | Fix auth/permissions; never add threads |
| Client or tenant rate/quota exceeded | `429 Too Many Requests` | Back off per `Retry-After`, lower request rate |
| Instance/cluster temporarily out of capacity | `503 Service Unavailable` | Bounded backoff, monitor service health |
| Gateway timed out waiting on upstream | `504 Gateway Timeout` when acting as gateway | Check status/idempotency before retrying writes |
| Job durably accepted | `202 Accepted` + `Location` | Poll/watch job status; do not assume completion |

`401` and `403` still require consistent OAuth/JWT, scope, tenant, and owner enforcement. Browser CORS rules can prevent JS from reading status codes if headers are missing, which is a separate concern from capacity limits.

Quota rejection example:

```http
HTTP/1.1 429 Too Many Requests
Content-Type: application/problem+json
Retry-After: 10
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/quota-exceeded",
  "title": "Request quota exceeded",
  "status": 429
}
```

Never expose other tenants' quota metrics, tokens, client IPs, stack traces, or internal DB details in error responses. When a gateway rejects requests ahead of the app, the gateway itself must emit the error contract and metrics/logs; `@RestControllerAdvice` never sees those requests.

### 8.2. Admission, Authentication, and Fairness

Two responsibilities must cooperate:

1. **Pre-authentication bounds:** gateways/WAFs apply cautious IP/network throttling and cap body/connection sizes to defend against floods and HTTP parser exhaustion.
2. **Post-authentication bounds:** resolve trusted principal/tenant identity, enforce per-tenant quotas and object-level authorization; never read `tenantId` from client-written headers or bodies.

Even if a malicious client triggers millions of `401` rejections, security filters and JWT decoders still burn CPU. Shield ingress before parsing oversized tokens and bound JWT lengths. Even with virtual threads, early-rejected requests still create and tear down contexts, so never bypass ingress protections.

### 8.3. Preventing Resource Exhaustion

Common attack/failure vectors:

- `GET /v1/orders?limit=1000000` or deep offsets forcing full scans.
- Multi-hundred-MB JSON bodies or deep nesting exhausting parser CPU/heap.
- One user launching 10,000 virtual tasks reading the same tenant and DB pool.
- Multipart uploads filling temp disk or unpacking "zip bombs".
- Retry storms when `payment-api` returns `503`.
- Spawning unbounded report jobs and polling every 10 ms.
- Holding monitors across blocking HTTP calls, pinning carriers / starving threads on older JDKs.

Capping request counts **is insufficient**: bound query cost, payload bytes, item/batch counts, upload sizes, job counts, pending work, wall-clock duration, and downstream spend.

## 9. Empirical Measurement to Choose Configuration

### 9.1. State Hypotheses Before Benchmarking

Example SLO targets:

- `GET /v1/orders/{id}` p95 under 200 ms at 100 RPS.
- `POST /v1/orders` p95 under 500 ms at 50 RPS.
- `5xx` error rate under 0.5% at design load.
- At 2× load, API **sheds load cleanly** instead of OOMing or stalling requests for minutes.
- Active DB connections never exceed pool size; queue age stays bounded.

These numbers are for the exercise only, not default SLAs. Account for warmup, cached vs. uncached DB, realistic dataset scale, GET/POST mix, client network, and real container limits. Never extrapolate production capacity from a localhost single-endpoint test.

### 9.2. An Experiment Matrix

| Variant | Configuration | Question |
|---|---|---|
| A — platform | 64 Servlet workers, Hikari 16, downstream cap 12 | Baseline latency/throughput and queued request count |
| B — virtual | Virtual threads via Boot, Hikari 16, downstream cap 12 | Does cutting worker wait improve p95/p99? |
| C — virtual without bulkhead | Virtual threads, Hikari 16, uncapped downstream | How much do timeouts and downstream saturation climb? |
| D — oversized platform pool | 512 workers, Hikari 16, downstream cap 12 | How do context switching, queuing, and heap change? |
| E — virtual + admission | Virtual threads, Hikari 16, concurrency cap + 503 | Does the system keep latency stable under overload? |

Change one variable at a time to isolate causes, holding dataset, JVM, CPU quota, heap, JDBC/HTTP client versions, retry policy, cache warmup, and input distribution constant. Repeat runs to see variance and compare spreads. The goal is **measuring and explaining**, not claiming virtual threads are always faster.

### 9.3. Load Script Sample with k6

JavaScript example for `k6` (requires k6 installed and test base URL/token env vars). Never use production tokens:

```javascript
import http from "k6/http";
import { check, sleep } from "k6";

export const options = {
  scenarios: {
    orders_read: {
      executor: "constant-arrival-rate",
      rate: 100,
      timeUnit: "1s",
      duration: "2m",
      preAllocatedVUs: 100,
      maxVUs: 500
    }
  },
  thresholds: {
    http_req_failed: ["rate<0.01"],
    http_req_duration: ["p(95)<300"]
  }
};

export default function () {
  const baseUrl = __ENV.API_BASE_URL;
  const token = __ENV.TEST_ACCESS_TOKEN;
  if (!baseUrl || !token) {
    throw new Error("Missing test configuration");
  }
  const id = `ord-1001`;
  const result = http.get(`${baseUrl}/v1/orders/${id}`, {
    headers: { Authorization: `Bearer ${token}` },
    timeout: "3s"
  });
  check(result, {
    "successful or explicitly rejected": (r) =>
      r.status === 200 || r.status === 429 || r.status === 503
  });
  sleep(0.1);
}
```

**Interpret results accurately:** `http_req_failed` and `check` track different things. A `503` may be **valid policy load shedding**, yet k6 counts it as an HTTP failure by default unless configured otherwise. Under overload testing, do not just look at "checks passing" while ignoring rejection ratios. Report successful RPS, `429`/`503` counts, p95/p99 of **accepted** requests, queue/DB saturation, and VU `dropped_iterations` separately. This snippet tests GET reads only; add POST/idempotency and realistic distributions to test the whole API.

### 9.4. Essential Metrics

| Metric | Why it is needed | Reference tools / components |
|---|---|---|
| HTTP RPS by route/method/status | Tracks throughput, errors, and rejection rates | Micrometer/Prometheus |
| p50/p95/p99 latency | Tail latency and user experience | HTTP server timer/histogram |
| In-flight request count | Applies Little's Law and spots backlogs | HTTP instrumentation |
| JVM CPU, process CPU | Distinguishes CPU-bound vs. I/O-bound | JVM/container metrics |
| Heap/GC allocation/pauses | Shows memory retained by tasks/queues/caches/payloads | JVM/GC metrics |
| Hikari active/idle/pending | Separates DB connection wait from thread wait | Hikari pool metrics |
| DB query/lock wait | Pinpoints true DB bottlenecks | DB monitor/traces |
| HTTP client connections/pending | Spots downstream bottlenecks and fan-out | Client instrumentation |
| Bulkhead available/rejected | Measures admission pressure and rejections | Application metrics |
| Queue depth/oldest age | Protects deadlines and detects stuck jobs | Queue/job metrics |
| Virtual thread/JFR events | Checks carrier pinning and thread lifecycles | JFR/JVM tools per JDK version |
| Retries/timeouts/circuit breaker | Catches retry storms and cascading failures | Resilience instrumentation |

Never log raw tokens, session cookies, body PII, or tag metrics with user IDs or order IDs. Use `http.route` (template `/v1/orders/{id}`) rather than raw URIs (where every ID creates a distinct series). Run JFR recordings with controlled overhead, retention, and access permissions.

### 9.5. Analyzing a Hypothetical Result

Suppose test runs yield:

```text
Platform threads, 64 workers:
  completed: 90 RPS
  p95 accepted: 820 ms
  Hikari pending: frequently > 0

Virtual threads, no bulkhead:
  completed: 100 RPS
  p95 accepted: 1,900 ms
  Hikari pending: sharp surge
  timeouts: rising

Virtual threads + DB/downstream bulkheads:
  completed: 95 RPS
  p95 accepted: 300 ms
  HTTP 503 rejections: controlled rise above capacity
```

These are **illustrative hypothetical numbers**, not real benchmarks or rigid recommendations. The sound conclusion is that DB/downstream pools and admitted work govern latency; virtual threads cut OS-thread wait overhead yet cannot bypass dependency limits. Evaluate **latency, throughput, errors/rejections, fairness, and resource cost together** rather than picking an option for a few percent more RPS.

## 10. Choosing Architecture by Workload

| Workload | Usually sound approach | Rationale |
|---|---|---|
| Synchronous REST mostly waiting on DB/HTTP | Virtual threads + per-dependency bulkheads + deadlines | Cuts waiting-thread cost while keeping blocking code readable |
| CPU-bound image/JSON processing | Bounded platform thread executor or CPU permit cap | CPU does not scale with virtual thread count |
| Batch DB writes | Bound items/bytes/cost, short transactions, bounded workers | Protects memory, locks, and connection pools |
| Large uploads | Byte-capped streaming, concurrency caps, object storage/quarantine | Bottleneck is I/O/storage/scanning, not thread count |
| Long report exports | Durable queue + worker concurrency + `202` status resource | Survives restarts/cancellations/retries without holding HTTP requests |
| True end-to-end nonblocking WebFlux | Reactive runtime with proper backpressure; weigh trade-offs | No need to rewrite working reactive stacks onto virtual threads |
| Legacy blocking JDBC/service calls | Virtual threads often apply cleanly if JDK/libs cooperate | Still benchmark pinning, pools, and timeouts |
| Multi-tenant API | Per-tenant quotas + shared global capacity | Stops noisy neighbors; threading models do not enforce fairness |

Virtual threads and reactive stacks are not a binary "one must win" choice. One application can use different models per workload class. Never mix careless `.block()` calls onto reactive event loops; understand the threading and scheduler semantics of whichever stack you choose.

### 10.1. Short Decision Workflow

1. **Measure:** CPU, p95/p99, thread states, Hikari pending, DB/HTTP latency, and queue age.
2. **Classify:** is time mostly CPU, blocking I/O, locks, connection pools, or queues?
3. **Set limits:** per-request caps, tenant quotas, bounded queues, bulkheads, timeouts/deadlines, retries.
4. **Pick thread model:** fixed platform workers for CPU-bound work; virtual threads when blocking I/O dominates and libraries/JDK fit.
5. **Benchmark:** steady load, ramp load, bursts, slow dependencies, node restarts, client cancellations.
6. **Observe and operate:** metrics, alerts, rejection contracts, runbooks, rollout/rollback plans.

Never ship a thread-model change to production just because **unit tests pass**. Threading and resource limits are emergent properties under concurrent load; run load and chaos tests.

## 11. Testing Performance and Limit Correctness

### 11.1. Bulkhead Unit Test: Permits Must Always Release

A bulkhead must release its permit even when the business call throws an exception. The test below triggers a failure first, then acquires all **16 permits** concurrently: if the failed call leaked a permit, at least one concurrent task will be blocked and the assertion will fail.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;

class DatabaseBulkheadTest {
    @Test
    void releasesPermitAfterFailure() throws Exception {
        DatabaseBulkhead gate = new DatabaseBulkhead();

        assertThrows(IllegalStateException.class, () ->
            gate.execute(() -> {
                throw new IllegalStateException("business_failure");
            }));

        CountDownLatch entered = new CountDownLatch(16);
        CountDownLatch release = new CountDownLatch(1);
        ExecutorService workers = Executors.newFixedThreadPool(16);
        try {
            List<Future<Integer>> pending = new ArrayList<>();
            for (int i = 0; i < 16; i++) {
                pending.add(workers.submit(() -> gate.execute(() -> {
                    entered.countDown();
                    if (!release.await(5, TimeUnit.SECONDS)) {
                        throw new IllegalStateException("test_timeout");
                    }
                    return 42;
                })));
            }
            assertTrue(entered.await(5, TimeUnit.SECONDS));
            assertThrows(GlobalCapacityExceeded.class,
                () -> gate.execute(() -> 99));

            release.countDown();
            for (Future<Integer> future : pending) {
                assertEquals(42, future.get(5, TimeUnit.SECONDS));
            }
        } finally {
            release.countDown();
            workers.shutdownNow();
        }
    }
}
```

This verifies that a failure never leaks a permit, at most 16 tasks execute inside the bulkhead, and a 17th task is rejected when full. Bounded latches/timeouts minimize flakiness; ensure CI environments can provide 16 platform workers or adjust timeouts realistically rather than using `Thread.sleep()` to guess scheduling order.

### 11.2. Integration Test for HTTP Responses When Capacity Is Exhausted

Create a latch-controlled slow fake service or HTTP stub. Send 16 valid requests into `DatabaseBulkhead`; the 17th request should:

- Receive `503` and `Retry-After` per contract without occupying a DB connection.
- Create zero new side effects or duplicate orders.
- Once the slow service returns, permits release and subsequent requests succeed.
- When a request is interrupted or throws, zero permits leak.
- Other tenants retain their own quotas if per-tenant fairness is implemented.

Similarly for Hikari tests: with pool max 4, run more than 4 controlled transactions and assert connection timeout **matching configuration**, rather than assuming all exceptions map to `HTTP 500`. Ensure test cleanup closes transactions properly.

### 11.3. Testing Failures That Appear Only Under High Load

| Scenario | Expectation |
|---|---|
| 10,000 requests waiting on one DB pool | Zero OOM or unbounded queues; reject/time out per budget |
| Downstream suddenly slows 10× | Bulkhead caps active calls; retries bounded; circuit breaker trips |
| Surge of CPU-bound tasks | CPU executor caps work; other requests do not starve indefinitely |
| JSON body > size cap | Rejected early at ingress/parser; no virtual task allocated holding huge bodies |
| DB deadlock or long query | SQL times out, releases connections/permits, emits clear metrics |
| 100 tenants, one sends 80% of traffic | Per-tenant quotas/fairness protect remaining tenants |
| Client cancels during payment call | Never claim rollback; use idempotency/compensation |
| Virtual thread hits synchronized blocking (JDK 21) | Detected via JFR/profiling where supported; shrink lock span |
| `ThreadLocal` retaining 1 MiB/request | Heap climbs with in-flight count; trim context and clean up |
| Worker restarts after `202` | Job persists; at-least-once processing paired with idempotency |
| `503` triggers multi-layer retries | Total retries bounded; no storm amplification |
| Scaling from 2 to 10 replicas | Total DB connections and global quotas stay safe |

### 11.4. Canary Rollouts and Rollbacks

When enabling virtual threads on a live system:

1. Keep Hikari pools, downstream bulkheads, timeouts, JVM heap, and capacity guards unchanged to isolate the thread-model effect.
2. Canary on a small traffic slice, monitoring p95/p99, CPU, GC, Hikari pending, `503`/`429`, JFR, and library compatibility errors.
3. Run spike and stale-connection tests against baseline before ramping up only if zero regressions appear.
4. Keep an explicit feature flag / config rollback (`spring.threads.virtual.enabled`), verify restart policies, and avoid mixed configurations that muddle metrics.
5. Re-validate cancellation semantics, thread-local contexts, and async logs/traces across the deployment.

A clean canary at light load does not guarantee resilience at 10× traffic; complete burst/soak tests and load-shedding checks before broad rollout.

## 12. Practice Exercises

### Exercise 1 — Computing Concurrency and Locating the Bottleneck

`orders-api` has 4 vCPUs, 8 DB connections, 150 RPS arrival rate, 12 ms CPU/request, and 80 ms DB connection hold time/request. Compute CPU-seconds/second, in-flight requests at 400 ms mean latency, and average DB connections needed for 150 RPS. Explain why raising to 1,000 platform threads or 10,000 virtual threads cannot sustain 150 RPS if DB hold time stays constant.

**Requirements:** apply Little's Law, state theoretical capacity assumptions, distinguish mean from p95/p99, and propose lowering DB hold time, enlarging the pool **if DB capacity allows**, or enforcing admission/backpressure.

### Exercise 2 — Fixing a Misconfigured `ThreadPoolExecutor`

A project uses:

```java
new ThreadPoolExecutor(
    8, 128, 60, TimeUnit.SECONDS,
    new LinkedBlockingQueue<>()
);
```

Explain why `maximumPoolSize=128` typically fails to relieve backlogs with an unbounded queue. Replace with a bounded queue + rejection policy and pick the right HTTP error when tasks are rejected. Contrast CPU-bound vs. I/O-bound tasks.

### Exercise 3 — Enabling Virtual Threads While Preserving Capacity Control

Given a Spring Boot 3.2+ / Java 21 app handling `GET /v1/orders/{id}` synchronously and calling `inventory-api`: enable virtual threads, set Hikari max 16, add a 12-permit bulkhead for inventory, configure connect/response timeouts, and cap retries. Explain what happens when inventory stalls for 5 seconds and 500 concurrent requests arrive.

**Requirements:** write a `@RestControllerAdvice` returning `503`, emit available/rejected permit metrics, leak zero cross-tenant info, and never double-charge on timeouts.

### Exercise 4 — Checking Pinning and Locking Across JDK Versions

Review a service holding `synchronized` across a blocking HTTP call. Describe risks on JDK 21–23, the impact of JEP 491 on JDK 24, and why lock contention still persists. Propose shrinking the critical section, testing correctness after splitting locks, profiling via JFR, and shielding downstream with a bulkhead.

### Exercise 5 — Controlled Performance Experiment

Build platform-thread and virtual-thread variants on identical hardware, dataset, and `GET` + `POST` workload. Ramp arrival rate with a load generator, recording successful/rejected RPS, p50/p95/p99, CPU, heap, Hikari pending, queue age, downstream timeouts, retry counts, and JFR findings. State clear hypotheses, cover steady and burst loads, and explain results from measured bottlenecks.

### Exercise 6 — Report Jobs and Consistency Protection

A team runs an 8-minute export via `@Async` and returns `202` immediately with no DB job state. After a restart, customers lose their results. Redesign `POST /v1/report-jobs` / `GET /v1/report-jobs/{id}` with a durable queue, idempotency key, worker concurrency caps, cancellation, max attempts, retention, and result authorization. Prove why virtual threads alone do not provide job durability.

### Self-Check Questions

1. Do virtual threads use OS threads, and what role do "carrier threads" play?
2. Why can 10,000 virtual threads still only run concurrent DB queries up to the connection pool size?
3. When is a fixed platform worker pool better than spawning many virtual threads?
4. Under what conditions does Little's Law apply? Why can't you derive p99 directly from the mean?
5. How does an unbounded `LinkedBlockingQueue` affect `maximumPoolSize`?
6. Why use `tryAcquire()` at ingress instead of letting virtual threads block indefinitely on a semaphore?
7. Does `spring.threads.virtual.enabled=true` automatically cap HTTP concurrency?
8. Does Hikari's `connection-timeout` abort a running SQL query?
9. What does JDK 24 change regarding monitor pinning, and what remains unchanged?
10. Does `Future.cancel(true)` prove a payment was rolled back?
11. How do `429` and `503` express two distinct kinds of load rejection?
12. Why does `202 Accepted` require durable enqueueing and a job status resource?
13. If autoscaling reaches 10 replicas each with Hikari max 16, how should DB capacity be sized?
14. Which metrics distinguish CPU saturation from Hikari pending waits?
15. Why must request bodies and job counts still be bounded even when virtual threads are cheap?

**Completion criteria:** learners can explain *bottlenecks numerically*, place limiters at the right layers, match thread models to specific workloads, define HTTP overload behavior, and design benchmark/chaos tests proving the system neither queues unboundedly nor duplicates side effects.

## 13. REST API Performance Review Checklist

- [ ] SLOs (p95/p99), target RPS, and CPU/heap/DB/downstream budgets are defined and measured on realistic workloads.
- [ ] HTTP worker models, `@Async` executors, DB/HTTP connection pools, queues, and limits are explicitly documented.
- [ ] If virtual threads are enabled, compatible Java 21+/Boot versions are used and JFR/pinning/native blocking are measured per JDK.
- [ ] Virtual threads are never used as an excuse to drop admission control, tenant quotas, or global bulkheads.
- [ ] CPU-bound tasks run via bounded executors/permits so requests cannot build unbounded CPU queues.
- [ ] Hikari pools and total connections across max replicas stay within the DB's budget.
- [ ] Queries have indexes, pagination/complexity bounds, and timeouts; transactions never hold locks across network calls.
- [ ] Downstream HTTP calls enforce timeouts, bulkheads, circuit breakers, and bounded retry budgets.
- [ ] Payloads, bodies, uploads, queues, and job counts are capped; temporary files and outputs have retention policies.
- [ ] `tryAcquire`/admission avoids unbounded hidden queues; permits always release in `finally`.
- [ ] Global caps and per-tenant fairness use trusted identity and cluster-appropriate enforcement.
- [ ] HTTP `400/413/429/503/504` and `Retry-After` follow contracts; `202` follows durable enqueueing only.
- [ ] POSTs enforce idempotency and handle unknown timeout outcomes across multi-layer retries.
- [ ] Metrics cover active/pending/rejected counts, DB pool pending, HTTP latency, CPU/GC, queue age, and retries.
- [ ] Load/soak/burst tests, concurrency tests, chaos tests, and canary/rollback plans are executed.
- [ ] Logs and metrics strip bearer tokens, PII, raw queries, and unbounded dynamic IDs.

## 14. Conclusion and References

**Platform threads** are OS-scheduled workers well suited to bounded pools and CPU-bound tasks; **virtual threads** make high-concurrency I/O waiting practical with readable blocking Java syntax. Both remain bounded by CPU, databases, networks, memory, queues, and downstream dependencies. A high-performing REST API **admits only the work it can complete within deadlines**, rejects excess load explicitly, preserves authorization/idempotency, and validates behavior with measurements under load.

References:

- [JEP 444 — Virtual Threads (Java 21)](https://openjdk.org/jeps/444) — virtual thread model and throughput goals.
- [JEP 491 — Synchronize Virtual Threads without Pinning (Java 24)](https://openjdk.org/jeps/491) — changes to monitor pinning behavior.
- [Oracle Java 21: Virtual Threads](https://docs.oracle.com/en/java/javase/21/core/virtual-threads.html) — usage, limits, and observability of virtual threads.
- [Java 21 ThreadPoolExecutor Javadoc](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html) — sizing, queuing, and rejection.
- [Spring Boot — Task Execution and Scheduling](https://docs.spring.io/spring-boot/reference/features/task-execution-and-scheduling.html) — executors, schedulers, and virtual thread support.
- [HikariCP README](https://github.com/brettwooldridge/HikariCP) — connection and timeout configuration.
- [Micrometer Documentation](https://docs.micrometer.io/micrometer/reference/) — latency, pool, and capacity metrics.
- [OWASP API Security Top 10 — Unrestricted Resource Consumption](https://owasp.org/API-Security/editions/2023/en/0xa4-unrestricted-resource-consumption/) — protecting APIs from resource exhaustion.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) — HTTP 202/413/503/504 and `Retry-After`.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585) — `429 Too Many Requests`.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457) — structured HTTP error responses.
