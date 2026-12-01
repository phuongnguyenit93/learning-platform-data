# Concurrency Limits, Load Regulation, and Connection Resource Management

A Java application using NoSQL often runs smoothly in development but starts failing when there are many concurrent users: **connection pool exhaustion, growing request queues, cascading timeouts, retries overloading the system even further, low application CPU yet very high p99 latency**. In many cases, the problem is not simply that “the database is too slow”, but that the application **allows too much work to contend for a finite resource**, or fails to manage connection resources with the proper lifecycle.

For example, an order-reading API has 20 Java instances. Each instance creates its own pool of 100 connections, while the database cluster only has a usable connection budget of 800. When autoscaling and background jobs run concurrently, the system may have to endure thousands of connections, connection acquisition queues, in-flight queries, and retries exceeding actual processing capacity. **Increasing the connection pool or thread count does not automatically increase throughput**; sometimes it simply turns a bottleneck into a request storm.

In the **Java Integration** chapter of the **NoSQL Database** module, this lesson explains how to coordinate three control layers:

1. **Concurrency limit:** How many operations are allowed to be executing or waiting at most?
2. **Load regulation (rate limiting, backpressure, load shedding):** Should the rate of new requests continue to grow when the system is near its threshold?
3. **Connection resource management (connection/session/client lifecycle):** How are connections, threads, buffers, event loops, cursors, and transactions created, reused, closed, and observed?

Examples focus on Java and NoSQL databases such as MongoDB, Cassandra/ScyllaDB, Redis, and DynamoDB, while distinguishing **connection pool semantics by driver**. Configuration values in this lesson are **illustrative figures** and must be measured and tuned according to the actual product, version, topology, consistency level, workload, and SLOs.

> **Core principle:** Protect the database with **bounded work budgets and explicit backpressure**, rather than using an unbounded queue to mask overload. At the same time, create clients/sessions/pools with the right lifecycle, close resources according to the driver’s contract, and never blindly retry requests that may have already committed.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **connection count**, **in-flight operations**, **concurrent requests**, **threads**, **pending acquires**, **QPS**, and **queue depth**.
2. Explain why **a concurrency limit differs from a rate limit**; when to use a semaphore, token bucket, bounded queue, bulkhead, or load shedding.
3. Estimate concurrency using **Little’s Law** under steady-state conditions without confusing averages with p95/p99.
4. Determine a **cluster-wide connection budget** across multiple pods, replica groups, drivers, background jobs, and autoscaling.
5. Write Java code for **permit acquisition/circuit breakers/timeouts using try-finally** and avoid leaking permits or resources.
6. Use a **bounded ThreadPoolExecutor** or asynchronous APIs without accidentally creating an unbounded work queue.
7. Understand the relationship between **pool wait timeout**, **connect timeout**, **read/socket timeout**, **operation deadline**, and **server-side timeout**.
8. Handle **retries, exponential backoff, jitter, idempotency, and unknown write outcomes** when the database is overloaded.
9. Manage the lifecycle of **MongoClient, CqlSession, Redis connections, async HTTP clients, and cursor/result publishers** per driver.
10. Design **metrics, alerting, load testing, and fault injection** to identify bottlenecks and protect SLOs.

## 2. Running Scenario: Order API Bottlenecked Despite Idle CPU

Suppose the Order API runs 12 Java pods reading orders from a NoSQL cluster:

~~~text
Load balancer
    |
    +-- Order API pod #1  -> Driver/pool -> NoSQL
    +-- Order API pod #2  -> Driver/pool -> NoSQL
    ...
    +-- Order API pod #12 -> Driver/pool -> NoSQL

Daily traffic: low
Peak traffic: 4,000 requests/s
Average DB operation time at normal load: 25 ms
Observed at peak:
  p95 API latency: 900 ms
  DB connection acquisition wait: 400 ms
  retries per logical request: 1.4
~~~

These numbers are just an illustrative case. Operators might observe:

- API CPU at 40%, with no clear sign of CPU saturation.
- DB CPU rising and the number of executing operations exceeding normal levels.
- Thread dumps showing many threads waiting for connections/permits.
- Growing pool queues, with a portion of requests timing out before **even sending the command**.
- Retries from the API gateway and SDK adding even more load to the DB.

The solution is not necessarily raising the pool size from 50 to 200. You must answer: **How many logical requests/s are there? How many DB calls does each request generate? How long does each call take? How many actual connections are held? How much time is spent in queues/pools/backend?**

### 2.1. Three-Layer Resource Diagram

~~~mermaid
flowchart LR
    A["Incoming requests"] --> B["Admission / rate limit"]
    B --> C["In-flight bulkhead"]
    C --> D["Bounded work queue / executor"]
    D --> E["Driver / connection pool"]
    E --> F["NoSQL coordinator / replicas"]
    F --> G["Disk, CPU, IO, network, partitions"]
    B --> H["Reject / Retry-After"]
    C --> H
    D --> H
~~~

A request can bottleneck **before** the connection pool, **when acquiring** a connection, **on the coordinator**, or **at a hot shard**. Not all queues live in the pool; queues can exist simultaneously in the HTTP server, executor, reactive scheduler, SDK, and DB.

### 2.2. One Connection Does Not Always Equal One Operation

Depending on the driver and protocol:

- A sequential connection may only serve one request at a time.
- A connection may **multiplex multiple in-flight operations** (for example, some async drivers/protocols, HTTP/2).
- A NoSQL client may maintain **pools per server/endpoint**, not just one pool for the whole cluster.
- A single DB query may fan out to multiple shards/replicas.
- A single logical HTTP request may generate multiple DB operations, including retries.

Therefore, do not apply a rigid rule like §maxConcurrentQueries == maxConnections§. You must check the **driver pool semantics and in-flight limits per connection/node** of the actual version in use.

## 3. Quantities to Measure Before Tuning Configuration

| Quantity | Meaning | What Not to Confuse It With |
| --- | --- | --- |
| §logicalRequestsPerSecond§ | New user intents/requests per second | Does not equal DB attempts/s |
| §dbOperationsPerRequest§ | Fan-out, read-modify-write, secondary queries | May vary per endpoint |
| §dbAttemptsPerSecond§ | Total dispatches sent to the DB, including retries | Can be larger than logical QPS |
| §inFlightRequests§ | HTTP/worker requests currently being processed | Not synonymous with connection count |
| §inFlightDbOperations§ | Unfinished DB operations | Can exceed connection count |
| §activeConnections§ | Connections currently in use in the pool per driver | A connection may multiplex |
| §idleConnections§ | Pre-established unused connections held by the pool | Still consumes resources |
| §pendingConnectionAcquires§ | Tasks waiting to borrow a connection | If rising, pool/DB is under pressure |
| §queueDepth§ | Work waiting at a given layer | Multiple queues may exist |
| §queueWaitTime§ | Wait before processing begins | Distinct from DB execution time |
| §connectionAcquisitionTime§ | Time spent acquiring from the pool | Can be long even if DB queries are fast |
| §dbOperationDuration§ | Time from dispatch/awaiting result per driver API | Must separate network/server time |
| §p50/p95/p99 latency§ | Latency distribution | Cannot be inferred from average |
| §throttle/rejection rate§ | Requests intentionally rejected | Can indicate system self-protection |
| §retry amplification§ | Attempts per logical operation | Hidden load growth from retries |

### 3.1. What Unit Does §QPS§ Refer To?

An endpoint §GET /orders/{id}§ might issue one lookup. An endpoint §GET /orders/dashboard§ might dispatch **12 queries**. If there are 1,000 HTTP requests/s with an average of 3 DB operations each:

\[
\text{DB logical operations/s}\approx1000\times3=3000
\]

If there are on average 1.2 attempts per DB operation:

\[
\text{DB RPC attempts/s}\approx3000\times1{,}2=3600
\]

Never size a connection pool solely from **HTTP QPS** without accounting for fan-out and retries.

### 3.2. Distinguishing a Saturated Resource from a Symptom

Increasing pool acquisition wait can stem from a pool that is too small, but it can also happen because **operations hold connections too long** when the DB is slow, cursors are left unclosed, transactions run long, the network faults, or a thread fails to return a connection to the pool.

Increasing §maxPoolSize§ only addresses one hypothesis; when the database is already overloaded, more connections can enlarge the queue inside the database.

## 4. Little’s Law: Relationship Between Traffic, Time, and Concurrency

In a stable system modeled by averages:

\[
L=\lambda W
\]

Where:

- \(L\): **average number of work items in the system**.
- \(\lambda\): **average completion throughput** (operations/s) over the same boundary.
- \(W\): **average time each operation spends inside that boundary** (seconds).

For example, if the DB completes 2,000 operations/s and each operation stays in-flight for an average of 40 ms:

\[
L=2000\times0{,}040=80
\]

This means there are **on average about 80 in-flight DB operations** within the measured boundary.

### 4.1. Choosing the Right Boundary

If you want concurrency **currently holding a connection**, use the corresponding resource-hold duration and the operation rate passing through the pool.

If you want concurrency **from HTTP request arrival to response**, use end-to-end HTTP request time and HTTP throughput.

If \(W\) already includes **queue wait**, \(L\) counts work **waiting in queue** as well, not only work running on the DB.

### 4.2. Do Not Substitute p99 Directly for Average

You should not write:

~~~text
L = QPS * p99 latency
~~~

and call that exact Little’s Law. The fundamental formula uses **averages**, whereas p95/p99 relate to headroom sizing and tail-risk under a given model/workload. Using percentiles as a heuristic can be useful, provided you **explicitly document it as safety margin or a separate assumption**, not as the law itself.

### 4.3. The Result Does Not Mean Exactly 80 Connections Are Needed

If the driver multiplexes multiple requests over one connection, fewer connections may be needed than the number of in-flight operations. If each operation holds a connection for the entire query and a connection executes only one operation at a time, the two numbers may be close. Always verify driver behavior.

### 4.4. When the System Is Unstable

If the arrival rate continuously exceeds service capacity, queues grow indefinitely and no steady state exists. Metrics collected during that period are no longer sufficient for simple Little’s Law forecasting; **load shedding or rate control** is required instead of merely enlarging queues.

## 5. Concurrency Limit Differs from Rate Limit

Two guardrails that are frequently confused:

### 5.1. Concurrency Limit

For example:

~~~text
At most 60 requests can execute this expensive DB operation
at the same time within one API pod.
~~~

This caps the **number of concurrently active operations**. A Java §Semaphore§ or bulkhead can enforce this.

### 5.2. Rate Limit

For example:

~~~text
At most 1,000 new operations per second are admitted
for this tenant or endpoint, with bounded burst capacity.
~~~

This caps the **rate of admitting new work over time**. Token bucket/leaky bucket are common models.

### 5.3. Why One Guardrail Cannot Replace the Other

If each operation takes 1 ms, a limit of 50 concurrent operations can theoretically allow a very high number of operations/s. It does **not** cap the request rate.

If a rate limit is 1,000/s but DB operations suddenly take 10 seconds due to a network partition, the in-flight count can grow very large. Rate limiting does **not** automatically cap concurrency.

### 5.4. Coordinated Example

~~~text
Tenant rate budget:
  500 operations/s with burst tokens 100

Per-instance DB bulkhead:
  40 in-flight operations

Bounded waiting:
  at most 20 pending tasks

If overloaded:
  reject with defined retry policy
~~~

Practical limits should reflect the throughput/cost and SLO of each specific resource, rather than arbitrarily copying configuration across services.

## 6. Admission Control and Load Shedding

**Admission control** decides whether to accept work **before it occupies expensive resources**.

~~~mermaid
flowchart TD
    A["Incoming operation"] --> B{"Global / tenant rate budget?"}
    B -->|No| X["429 or policy-specific rejection"]
    B -->|Yes| C{"Bulkhead permit available?"}
    C -->|No| Y["Fast-fail / bounded queue"]
    C -->|Yes| D["Driver operation within deadline"]
    D --> E["Success / known failure / unknown outcome"]
    E --> F["Release resources"]
~~~

### 6.1. Failing Early Is Sometimes Better Than Waiting for Timeout

Suppose an endpoint has a 300 ms deadline. If the queue is already 2 seconds deep, holding a request in the queue only to return a timeout later wastes memory, threads, sockets, and client wait time. Returning a **well-defined error** early protects the system and helps clients back off.

### 6.2. HTTP 429 or 503?

- **429 Too Many Requests:** Typically used when caller/tenant rate or quota limits are exceeded, or an explicit rate limit is enforced.
- **503 Service Unavailable:** Suitable when the service temporarily lacks capacity, a circuit is open, or a dependency is overloaded.

Choose according to your API contract. If sending §Retry-After§, clients still need **jitter, deadlines, and a retry budget**; many clients retrying at the exact same instant can trigger a “retry storm”.

### 6.3. Bounded Waiting

Fast-fail is not always required. A short queue can absorb bursts and improve utilization. However, it must have:

- **Max queue depth**.
- **Max queue wait**.
- End-to-end deadline propagation.
- A cancellation policy when the client disconnects.
- Observability on rejected/expired counts.

### 6.4. Unbounded Queues Are a Hazard

A §LinkedBlockingQueue§ constructed without capacity can hold a virtually unbounded number of tasks in memory; under high load, the backlog grows until OOM or mass timeouts occur. Never rely on “a thread pool limited to 16 threads” if it sits behind an **unbounded queue**.

### 6.5. Which Work Should Be Shed?

A system might prioritize:

- Checkout/payments over analytics enrichment.
- Critical reads over background reindexing.
- Interactive requests over bulk exports.
- Tenants according to their respective quotas.

However, the policy must be explicit and fair. Do not let a single noisy tenant consume all in-flight permits and violate other users’ SLOs.

## 7. Java: Bulkhead with Semaphore and Fast-Fail

§Semaphore§ limits how many execution paths can enter a protected section concurrently. The following example does not queue for permits; if full, it rejects immediately.

~~~java
import java.util.Objects;
import java.util.concurrent.Semaphore;

public final class BoundedOrderReader {
    private final OrderRepository repository;
    private final Semaphore permits;

    public BoundedOrderReader(OrderRepository repository, int maxInFlight) {
        this.repository = Objects.requireNonNull(repository);
        if (maxInFlight <= 0) {
            throw new IllegalArgumentException("maxInFlight must be positive");
        }
        this.permits = new Semaphore(maxInFlight, true);
    }

    public Order read(String orderId) {
        if (!permits.tryAcquire()) {
            throw new OverloadedException("ORDER_DB_BULKHEAD_FULL");
        }

        try {
            return repository.findById(orderId);
        } finally {
            permits.release();
        }
    }
}
~~~

§OrderRepository§, §Order§, and §OverloadedException§ are hypothetical domain types. Handling §OverloadedException§ at the HTTP boundary should map it to the appropriate API response, such as 503 or 429 depending on policy.

### 7.1. Why Is `finally` Mandatory?

If §repository.findById§ throws an exception or times out, omitting §finally§ leaks a permit:

~~~text
maxInFlight = 40
40 operations throw an exception without release
availablePermits = 0 forever
~~~

A bulkhead that leaks permits turns into a self-inflicted outage even after the DB recovers.

### 7.2. Why Use a Fair Semaphore?

§new Semaphore(n,true)§ provides fairness per the Java documentation when waiters are queued; however, untimed §tryAcquire()§ may not honor fairness the way you might expect across all API paths. In the fast-fail example there is no queue. If true fairness or priority scheduling is needed, design it at the admission/queue layer.

### 7.3. What Scope Does the Permit Belong To?

This limit applies **within a single JVM instance**. With 12 pods and 40 permits each, the entire API cluster can have up to 480 operations entering this bulkhead concurrently:

\[
12\times40=480
\]

That does not yet include background jobs, pods rolling out, or other services sharing the DB. **A local Semaphore is not a distributed global concurrency limiter.**

### 7.4. One Call with Multiple DB Operations

If §read()§ internally runs three sequential queries, the semaphore guards **one logical request** rather than directly limiting individual RPCs at a moment in time if queries run in parallel inside. Count limits around the **actual critical resource**, not just method names.

### 7.5. Should One Semaphore Be Shared for Both Reads and Writes?

Not always. Short reads can be starved if long write batches consume all permits. Use **per-operation-class bulkheads** (read-critical, write-critical, batch, analytics) when appropriate, paired with an overall cap so summed bulkheads do not exceed DB capacity.

## 8. Java: Waiting for Permits with a Deadline and Handling Interruption

Some endpoints may wait briefly to absorb bursts:

~~~java
import java.time.Duration;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;

public final class BoundedWriter {
    private final Semaphore permits = new Semaphore(32);
    private final OrderRepository repository;

    public BoundedWriter(OrderRepository repository) {
        this.repository = repository;
    }

    public WriteResult update(String orderId, Duration waitBudget)
            throws InterruptedException {
        long nanos = Math.max(0L, waitBudget.toNanos());

        boolean acquired = permits.tryAcquire(
            nanos, TimeUnit.NANOSECONDS
        );
        if (!acquired) {
            throw new OverloadedException("NO_WRITE_CAPACITY");
        }

        try {
            return repository.conditionalUpdate(orderId);
        } finally {
            permits.release();
        }
    }
}
~~~

### 8.1. Waiting for a Permit Does Not Bound Waiters

The snippet above caps **active permits**, but if 10,000 threads simultaneously call §tryAcquire(timeout)§, 10,000 waiter objects/threads still exist. To bound **queued/waiting requests** as well, you need an admission layer or a bounded executor queue.

### 8.2. Interruption Must Have Clear Semantics

§InterruptedException§ may signal that the request was cancelled while waiting for a permit. Never call §permits.release()§ if acquisition **did not succeed**. In the code above, §finally§ executes only after §acquired=true§.

If you catch interruption without rethrowing it, you usually need to restore the interrupt flag via §Thread.currentThread().interrupt()§, following your framework’s conventions/contracts. Never swallow interruption and proceed with an unintended write.

### 8.3. Never Use a waitBudget Longer Than the Request Deadline

If only 120 ms remain on the HTTP deadline, waiting 500 ms for a permit is pointless. All wait limits should use the **remaining deadline** measured from the start of the logical operation, rather than starting a fresh independent timeout on every retry.

## 9. Java: ThreadPoolExecutor with a Bounded Queue

Applications using blocking drivers can isolate I/O from the request event loop using a dedicated executor. Limiting §maximumPoolSize§ is **not enough** if the work queue has no capacity bound.

~~~java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

ThreadPoolExecutor dbExecutor = new ThreadPoolExecutor(
    16,                                  // core workers
    16,                                  // max workers
    30, TimeUnit.SECONDS,
    new ArrayBlockingQueue<>(64),        // bounded queue
    new ThreadPoolExecutor.AbortPolicy()
);

// Later, when the application shuts down:
dbExecutor.shutdown();
~~~

In practice §AbortPolicy§ is a nested class of §ThreadPoolExecutor§; with minimal imports, referencing it as shown in the constructor suffices. A rejected task throws §RejectedExecutionException§; the application should map that to a load-shedding response per contract.

### 9.1. Calculating Maximum Work in Flight

With 16 workers and a queue of 64, there are at most about **80 tasks running or waiting inside this executor** (excluding callers blocked upstream). However, that excludes:

- The HTTP server request queue.
- Client requests held in the framework.
- The driver connection pending-acquire queue.
- The DB server queue.

A bounded executor only bounds **one layer**.

### 9.2. Why Can CallerRunsPolicy Be Dangerous?

§CallerRunsPolicy§ runs the task directly on the **calling thread that submitted it** when the pool is full. That provides a form of backpressure, but if the caller is a **Netty event-loop thread** or HTTP I/O thread, executing a blocking DB operation there can stall the entire server.

Use it only when you understand caller threads and latency implications; an explicit rejection policy is usually safer in event-loop frameworks.

### 9.3. Never Create an Executor per Request

Wrong:

~~~java
public Order handle(String id) {
    var pool = java.util.concurrent.Executors.newFixedThreadPool(16);
    // submit one job...
    // never shutdown
    return ...;
}
~~~

This can spawn thousands of threads/pools and leak resources. An executor should have an **application/component-level lifecycle** and be shut down on shutdown.

### 9.4. Never Call a Blocking Driver on the Event Loop

In Netty/WebFlux/reactive frameworks, a blocking DB call executed on an event loop can stall many unrelated requests. Use a genuinely async driver or offload to a **bounded scheduler/executor**. Reactive streams do not automatically turn blocking I/O into non-blocking I/O.

## 10. Java Virtual Threads Do Not Add Database Capacity

Since Java 21, **virtual threads** allow an application to handle many blocking tasks without dedicating a platform thread to every request waiting on I/O. However:

~~~text
10,000 virtual threads
  -> 10,000 concurrent DB operations
  -> same NoSQL connection pool and backend
~~~

Without limits, the database still overloads. Virtual threads change **the cost of threads**, not:

- Connection pool limits.
- DB query throughput.
- Hot partition capacity.
- Network bandwidth.
- Server-side concurrency.
- Request deadlines.

### 10.1. Example: Pairing Virtual Threads with a Semaphore

~~~java
import java.util.concurrent.Executors;
import java.util.concurrent.Semaphore;

var dbBulkhead = new Semaphore(64);

try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
    for (String orderId : orderIds) {
        executor.submit(() -> {
            if (!dbBulkhead.tryAcquire()) {
                return; // record a defined overload outcome
            }

            try {
                blockingRepository.findById(orderId);
            } finally {
                dbBulkhead.release();
            }
        });
    }
}
~~~

**Note:** §orderIds§ and §blockingRepository§ are assumed to be declared. This is an illustrative pattern; real code must include timeouts, rejection counters, exception handling, cancellation support, and bounds on how many tasks are submitted. A list of 1 million IDs still submits 1 million virtual-thread tasks even if the semaphore lets only 64 hit the DB at once.

### 10.2. Thread Pinning and `synchronized`

Virtual threads have JDK-dependent blocking/pinning behaviors; code holding monitors or invoking native/blocking APIs can affect scalability. Never treat “virtual threads are cheap” as an excuse to skip load testing or assume every driver is perfectly compatible.

### 10.3. What Should Be Bounded Must Still Be Bounded

To avoid creating unbounded tasks, place a bounded producer/executor/admission check **before creating or submitting** virtual-thread tasks, or process via streaming with bounded in-flight concurrency.

## 11. Connection Pools in Java NoSQL Drivers

A **connection pool** is a set of network connections created and reused by the driver so each request does not repeat DNS lookup, TCP/TLS handshake, authentication, and protocol setup. A pool commonly tracks these states:

~~~text
NEW / CONNECTING
       |
       v
AVAILABLE / IDLE
       |
       +--> ACQUIRED / IN_USE --> RETURNED --> IDLE
       |
       +--> STALE / FAILED --> CLOSED

Pending acquirer:
  waiting until a suitable connection is available
  or until its wait deadline expires
~~~

### 11.1. Knobs to Understand

| Conceptual Setting | Purpose | Risk When Misconfigured |
| --- | --- | --- |
| §maxPoolSize§ / max connections | Caps pool connections | Too small causes acquire waits; too large overloads backend |
| §minPoolSize§ / minIdle | Keeps standby connections ready | Creates too many idle connections when scaling pods |
| §maxConnectionIdleTime§ | Closes connections idle for too long | Too short causes handshake churn |
| §maxConnectionLifetime§ | Periodically recycles connections | Churn or mass reconnect if synchronized |
| §maxConnecting§ | Limits concurrent connection setups | Slow startup/failover or connect storm |
| §maxWaitTime§ | Caps acquire wait time | Unbounded waits or premature rejections |
| Connection establish timeout | Caps TCP/TLS/protocol setup | Not identical to query deadline |
| Socket/read timeout | Bounds certain network waits | Does not prove the server cancelled the operation |
| Operation deadline | Client-side deadline for logical operation | Must not reset on each retry |
| Max in-flight/streams | Active requests per connection/node | Different from max socket count |

**Field names vary by driver.** Some drivers pool per node, some use event loops and HTTP connection managers, some multiplex requests, and some allow multiple logical streams on one connection.

### 11.2. What Scope Does Max Pool Apply To?

A client connected to a 3-server cluster may maintain a **separate pool per server**. Setting §maxPoolSize=40§ might mean up to 40 connections **per server**, not 40 connections across the entire cluster.

In a sharded cluster, multiple servers/routers/replicas and monitoring sockets make the actual connection count differ from a naive multiplication like §pods×40§.

### 11.3. MaxPoolSize Is Not Max DB Operations

Some drivers multiplex requests; in that case 40 TCP connections can serve more than 40 in-flight operations. Conversely, a long scan query or transaction can tie up resources and exhaust a pool even at low QPS.

All sizing tables must rely on **driver pool telemetry, pending requests, and server-side active work**, not a single configuration variable.

### 11.4. Pool Wait Is a Queue You Must Observe

If an operation waits 350 ms for the pool and the server then takes 30 ms, total request latency approaches 400 ms even though query execution is fast. If you only measure query time after acquiring a connection, you will **miss the primary bottleneck**.

### 11.5. Leaked Connections Are Lifecycle Bugs

Unclosed cursors, streams, explicit sessions, transactions, or resource handles can hold connections or transaction state longer than necessary depending on the driver. You should:

- Use §try-with-resources§ whenever a resource implements §AutoCloseable§.
- Ensure §finally§/callbacks clean up on exceptions or cancellation.
- Close the client/pool **on application shutdown**, not per request.
- Alert if active connections do not drop after traffic subsides.
- Set transaction timeouts and avoid long-lived sessions.

## 12. Lifecycle Principle: One Long-Lived Client, Short-Lived Request Resources

A generally sound pattern is:

~~~text
Application starts
    |
    +-- Create/configure ONE shared driver client or session component
    |
    +-- Request 1: borrow/use connection transparently, release
    +-- Request 2: borrow/use connection transparently, release
    +-- Request 3: borrow/use connection transparently, release
    |
Application shuts down
    |
    +-- Stop accepting work
    +-- Drain/cancel in-flight work within deadline
    +-- Close client/session/pool and executors
~~~

### 12.1. Never Create a Database Client per HTTP Request

Lifecycle anti-pattern:

~~~java
public Order handle(String id) {
    // Illustrative anti-pattern: creating an entire connection
    // manager and pool for every HTTP request.
    var client = createNewDatabaseClient();
    return client.findOrder(id);
    // client may never be closed
}
~~~

Consequences can include:

- TCP/TLS handshake on every request.
- Authentication overhead.
- Excessive background monitor threads.
- Pool fragmentation.
- File descriptor/socket leaks.
- Reconnect storms during database failover.

### 12.2. Share the Client, Not Request-Local State

Client/session thread safety depends on the driver. Many **driver client objects** are designed for reuse, yet:

- Explicit transactions/sessions may not be thread-safe for concurrent operations.
- Cursors/iterators are typically stateful per request.
- Redis connections in transaction/pubsub mode may not be shared the same way as regular connections.
- Mutating request builders or command contexts may not be thread-safe.

Read documentation **per object type**, rather than assuming “thread-safe client” means every object produced by that client is thread-safe.

### 12.3. Graceful Shutdown

Conceptual sequence:

~~~text
1. Mark instance not ready for new traffic.
2. Stop accepting new operations.
3. Wait a bounded time for in-flight operations.
4. Cancel or mark PENDING operations whose outcome is unknown.
5. Close cursors/sessions/subscriptions.
6. Close clients, pools, event loops and executors.
7. Terminate process.
~~~

Do not close the pool the instant Kubernetes sends a shutdown signal and cause all in-flight requests to fail, when you can drain safely. Equally, do not wait forever; enforce a deadline and recovery/idempotency path.

## 13. MongoDB Java Sync Driver: Per-Client Pool Configuration

Basic configuration example for the MongoDB Java synchronous driver matching APIs found in modern versions:

~~~java
import com.mongodb.ConnectionString;
import com.mongodb.MongoClientSettings;
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;
import java.util.concurrent.TimeUnit;

String uri = System.getenv("MONGODB_URI");

MongoClientSettings settings = MongoClientSettings.builder()
    .applyConnectionString(new ConnectionString(uri))
    .applyToConnectionPoolSettings(pool -> pool
        .maxSize(40)
        .minSize(0)
        .maxWaitTime(200, TimeUnit.MILLISECONDS))
    .build();

MongoClient client = MongoClients.create(settings);

// Reuse "client" in application-scoped repository/service.
// During application shutdown:
client.close();
~~~

This shows configuration **for a single §MongoClient§**, not guidance to instantiate a client per request. Depending on the driver version, settings also include §maxConnecting§, event listeners, connection lifetime/idle settings, and retry options.

### 13.1. The Driver Manages Per-Server Pools Automatically

When connecting to a replica set or sharded topology, the driver may maintain pool and monitoring connections per server. §maxSize=40§ should not be assumed to mean strictly 40 sockets across the entire cluster. Inspect per-server metrics, total sockets, and topology.

### 13.2. Cursors Must Be Closed Properly

~~~java
import com.mongodb.client.MongoCursor;
import org.bson.Document;

try (MongoCursor<Document> cursor =
         collection.find(filter).iterator()) {
    while (cursor.hasNext()) {
        Document doc = cursor.next();
        process(doc);
    }
}
~~~

§collection§, §filter§, and §process§ are illustrative application-provided components. The core point: **do not leave cursors open indefinitely**, and ensure cleanup on exceptions.

### 13.3. Long-Running Transactions Impact Pools

A transaction kept open while calling an external HTTP API or waiting for user input can hold snapshots/locks/resources for a long time, causing conflicts and reducing throughput. Keep transactions short, covering only the DB operations that genuinely require atomicity.

### 13.4. MaxWaitTime Differs from Query maxTime

- §maxWaitTime§ applies to **waiting for a connection from the pool**.
- §maxTimeMS§/operation-specific timeouts (where supported by the API) bound **execution** per server/driver semantics.
- Socket timeout and operation timeout can differ.

Never tweak a single config option expecting it to enforce the entire HTTP deadline.

## 14. Cassandra/ScyllaDB Java Driver: Coordinator, Multiplexing, and Session

The Cassandra Java driver uses **§CqlSession§** as a high-level application-scoped object typically reused to manage cluster connections and metadata.

API-style example:

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import java.net.InetSocketAddress;

CqlSession session = CqlSession.builder()
    .addContactPoint(new InetSocketAddress("127.0.0.1", 9042))
    .withLocalDatacenter("dc1")
    .build();

// Reuse session to execute prepared statements / queries.
// On application shutdown:
session.close();
~~~

Contact point and DC values are structural examples only; real environments must configure cluster topology, TLS, authentication, and routing.

### 14.1. Connection Multiplexing

With protocols/drivers allowing multiple in-flight requests on one connection, maximum concurrency is governed by:

- Max requests per connection/node.
- Number of connections per node.
- In-flight request limiting.
- Coordinator availability.
- Token-aware load balancing.
- Per-request timeouts and speculative execution policies.

Do not size assuming “each query requires its own TCP connection”.

### 14.2. Slow Queries at the Coordinator

Queries with an unsuitable partition key, excessive tombstones, compaction pressure, or a hot partition can make the coordinator hold requests longer. Adding client connections can push more work onto the same bottleneck.

### 14.3. Retries and Speculative Execution

Some drivers support **speculative execution** to reduce tail latency for eligible operations, but it sends additional attempts to multiple coordinators.

For non-idempotent writes, retry and speculative behavior require extra caution. Read the driver docs and **mark idempotence accurately according to semantics**; never mark a counter increment or external business side effect as idempotent just to enable retries.

### 14.4. Async Session

§executeAsync§ does not block the calling thread waiting for a result, yet **in-flight requests, network buffers, callbacks, and backend capacity** still exist. A loop firing 100,000 unbounded futures can still overload the session and driver.

### 14.5. Closing the Session

Do not call §session.close()§ after every query. Close it when the component/application shuts down, after stopping incoming traffic and draining in-flight requests within a deadline.

## 15. Redis: Connection Sharing by Usage Mode

Different Redis clients handle connection sharing differently.

### 15.1. Jedis Pool and try-with-resources

Example using §JedisPool§:

~~~java
import redis.clients.jedis.Jedis;
import redis.clients.jedis.JedisPool;

JedisPool pool = new JedisPool("127.0.0.1", 6379);

// Per operation:
try (Jedis jedis = pool.getResource()) {
    String value = jedis.get("order:O900");
    use(value);
}

// Close once during application shutdown:
pool.close();
~~~

§use§ is a hypothetical callback/domain function. In production code, configure TLS, auth, and full settings. Calling §close()§ on a pooled resource returns it per the client’s contract; §pool.close()§ shuts down the entire pool.

### 15.2. Lettuce and Connection Sharing

Lettuce supports asynchronous/reactive usage and allows reusing certain connection types depending on commands and state. However, Pub/Sub, transactions, blocking operations, or stateful modes may require **dedicated connections or non-sharing rules**.

Never assume a single connection can be invoked concurrently for all Redis commands without affecting semantics.

### 15.3. Blocking Redis Commands

Operations such as blocking pops or long-lived subscriptions can occupy a connection for a long time. Do not let them exhaust the same pool used by short GET/SET requests. Separate connection roles or pools as required by the driver and protocol.

### 15.4. Pipelining Is Not Backpressure

Redis pipelining reduces round trips, but flooding commands without reading responses can bloat memory/network buffers on both client and Redis. Bound batch size, pending replies, and deadlines; verify command ordering and failure handling per connection/protocol.

## 16. DynamoDB Java SDK: HTTP Client Capacity and Service Throttling

DynamoDB is a managed service; applications **do not open sockets directly to individual partition servers** as with many self-managed NoSQL databases. The Java SDK uses an HTTP connection manager and event loops for service endpoints.

### 16.1. Sync vs Async Differences

**Synchronous client:** A thread typically waits for the HTTP response; sizing involves thread counts and the HTTP connection pool.

**Asynchronous client:** A small number of event-loop threads can handle many pending requests; you must bound **max concurrency, pending acquires, memory, and callback work**.

### 16.2. Example: Bounded Async HTTP Client Configuration

Depending on the AWS SDK for Java v2 version, one configuration approach is:

~~~java
import software.amazon.awssdk.http.nio.netty.NettyNioAsyncHttpClient;
import software.amazon.awssdk.services.dynamodb.DynamoDbAsyncClient;

DynamoDbAsyncClient client = DynamoDbAsyncClient.builder()
    .httpClientBuilder(
        NettyNioAsyncHttpClient.builder()
            .maxConcurrency(60)
            .maxPendingConnectionAcquires(120))
    .build();

// Application-wide client; close during shutdown:
client.close();
~~~

This illustrates **Java SDK async HTTP transport** configuration, not universal syntax across all SDK versions or services. Always verify exact limits and APIs against the SDK version you deploy.

### 16.3. HTTP maxConcurrency Is Not DynamoDB Partition Throughput

§maxConcurrency=60§ controls **client transport HTTP request capacity** per SDK semantics. It does not raise the read/write capacity limit of a partition key, fix a hot partition, or coordinate across all pods.

### 16.4. SDK Adaptive Retries and Throttling

DynamoDB may return throttling errors when capacity or hot partition limits are exceeded. The SDK provides retry strategies, backoff, and specialized modes. Key practices:

- Do not wrap another retry loop around the SDK while forgetting the total attempt budget.
- Understand the behavior of the active retry mode in terms of both latency and token budgets.
- Avoid treating every §ConditionalCheckFailed§ as a transient retryable error.
- Use key design and backpressure instead of merely raising HTTP connection counts.

### 16.5. Deadlines and Cancellation in the Async SDK

§CompletableFuture.cancel()§ does not guarantee the server did not execute the operation. For writes, timeouts or cancellations can result in an **unknown commit outcome**; rely on idempotency or conditional writes per business semantics.

## 17. Connection Startup, Warm-Up, and Reconnect Storms

A common operational failure during autoscaling:

~~~text
10 pods start simultaneously.
Each pod minIdle=60 connections.
All pods connect to same cluster.
=> 600 connections established in a short burst.
~~~

If the DB has just failed over or TLS/authentication is CPU-intensive, establishing connections simultaneously can slow down startup, trigger timeouts, and cause retries that create even more connections.

### 17.1. Mitigations

- Keep **minIdle modest**; avoid pre-warming all of maxPoolSize unless warranted.
- Rate-limit connection establishment if the driver supports it.
- Ensure startup/readiness probes distinguish normal initialization from an outage.
- Configure rolling deployments to prevent sudden spikes of combined old and new pods.
- Add jitter to background reconnects and retries.
- Monitor connection creation rate and authentication errors.

### 17.2. Keepalive, Idle Timeout, and Load Balancers

Idle connections can be silently dropped by an LB/NAT/firewall before the driver notices. Some drivers detect stale sockets and reconnect, yet the first request may still error or time out.

Coordinate:

~~~text
client pool idle/lifetime policy
network LB idle timeout
TCP keepalive settings
driver health checks
server connection timeout
~~~

Do not set §maxConnectionLifetime§ to an arbitrary number while ignoring topology and handshake cost.

### 17.3. DNS and Endpoint Rotation

When nodes are replaced, driver topology discovery and DNS caching affect connectivity. Never hardcode shard/replica IPs when the product relies on endpoint discovery; consult driver reconnect behavior and cloud provider guidance.

## 18. Resource Leaks Go Beyond Socket Leaks

Java applications can leak other resources too:

- Unclosed database cursors/streams.
- Abandoned transactions/sessions.
- Unreleased futures or callback chains.
- Event-loop groups instantiated per client.
- ThreadPoolExecutors never shut down.
- Buffers/byte arrays retained in queues.
- Retry tasks whose deadline expired yet remain scheduled.
- Listeners/subscriptions registered repeatedly.
- Semaphore permits lost on exceptions.
- Metrics/tracing contexts holding references to large payloads.

### 18.1. Symptoms of Resource Leaks

~~~text
Traffic returns to idle.
But activeConnections remains high.
InFlight does not decline.
Queue depth never returns to zero.
Heap retained objects grow.
Thread count increases over time.
~~~

If the system intentionally maintains long-lived subscriptions or cursors, that is not necessarily a leak; distinguish **valid long-lived resources** from leaked ones.

### 18.2. Shutdown Hooks Do Not Replace Framework Lifecycle

In Spring Boot/Micronaut/Quarkus, clients may be managed by dependency injection/container lifecycle. Avoid registering multiple independent shutdown hooks that double-close or race with in-flight requests. Use the official framework/driver lifecycle hooks.

### 18.3. Never Close a Shared Client Inside a Request

The opposite of a leak is premature closure:

~~~text
Request A finishes -> closes shared client
Request B still using same client -> fails
~~~

Reuse the client service-wide and close it only when the **component owning the client** shuts down.

## 19. Timeouts and Deadlines: Avoiding Stacked Queues

A single request can be bounded at multiple layers:

~~~text
API request deadline
    |
    +-- waiting for admission / semaphore
    +-- waiting in executor queue
    +-- waiting for DB connection from pool
    +-- DNS/TCP/TLS/connect
    +-- waiting for DB query execution / network response
    +-- mapping and serialization
    +-- optional retry with backoff
~~~

If every layer has an **independent** 1-second timeout, actual elapsed time can far exceed the SLO. Instead of “1 fresh second per retry”, propagate an **end-to-end deadline** for the logical operation.

### 19.1. Example 800 ms Budget Allocation

| Component | Example Budget | Notes |
| --- | --- | --- |
| HTTP end-to-end deadline | 800 ms | Total cap, not independently additive |
| Admission + queue wait | max 50 ms | Fail fast when capacity is unavailable |
| Pool acquisition | max 100 ms | Never exceed remaining deadline |
| DB request attempt | max 400 ms | Per API/driver/server semantics |
| Serialization/response | 100 ms reserve | Maintain headroom |
| Retry/backoff | uses **remaining** time | Never resets to 800 ms |

These figures are not default tuning settings. Summing “max timeouts” cannot guarantee 800 ms unless all components share the same deadline; compute **remaining budget** at the start of each step.

### 19.2. Monotonic Deadlines in Java

§System.nanoTime()§ is appropriate for measuring **elapsed duration within a single process**, avoiding wall-clock jump bugs.

~~~java
import java.time.Duration;
import java.util.concurrent.TimeUnit;

public final class Deadline {
    private final long startedNanos = System.nanoTime();
    private final long budgetNanos;

    public Deadline(Duration totalBudget) {
        if (totalBudget.isNegative()) {
            throw new IllegalArgumentException("negative budget");
        }
        this.budgetNanos = totalBudget.toNanos();
    }

    public long remainingNanos() {
        long elapsed = System.nanoTime() - startedNanos;
        return Math.max(0L, budgetNanos - Math.max(0L, elapsed));
    }

    public long remainingMillis() {
        return TimeUnit.NANOSECONDS.toMillis(remainingNanos());
    }

    public boolean expired() {
        return remainingNanos() == 0L;
    }
}
~~~

This is an educational example: for huge budgets, §Duration.toNanos()§ can overflow; production libraries must handle overflow, cancellation, and context propagation. Sharing deadlines across processes over a network requires an appropriate **header/relative timeout/clock uncertainty policy** rather than sending raw §nanoTime()§ from JVM A to JVM B.

### 19.3. Timeout Is Not Transaction Cancellation

If the client times out or cancels after sending a write:

~~~text
T0: Client submits UPDATE.
T1: Server commits UPDATE.
T2: Network response lost.
T3: Client reports TIMEOUT.
~~~

Never interpret TIMEOUT as a DB rollback. For operations with side effects, use idempotency keys, conditional mutations, or outcome lookup per the driver/product contract.

### 19.4. Too-Short Timeouts Can Trigger Retry Storms

When the database slows down, requests time out early; the gateway retries; the SDK retries too; rising attempt counts slow the database even further. Merely raising timeouts only lengthens queues. Evaluate **admission, request budgets, and retry policies** together.

## 20. Rate Limiting with Token Bucket

A **token bucket** has:

- Average token refill rate \(r\) tokens/s.
- Maximum bucket capacity \(B\) tokens.
- Each operation consumes one or more tokens.
- If insufficient tokens remain: reject, perform bounded wait, or apply another policy.

Example:

~~~text
refillRate = 500 tokens/s
capacity   = 100 tokens
cost       = 1 token per read request
~~~

The bucket permits **short bursts** up to available tokens while sustaining rate \(r\). This limits **arrival rate**, not directly capping in-flight operations.

### 20.1. Java: Simple Local Token Bucket

~~~java
public final class LocalTokenBucket {
    private final double refillPerSecond;
    private final double capacity;
    private double tokens;
    private long lastRefillNanos;

    public LocalTokenBucket(double refillPerSecond, double capacity) {
        if (refillPerSecond <= 0 || capacity <= 0) {
            throw new IllegalArgumentException("positive parameters required");
        }
        this.refillPerSecond = refillPerSecond;
        this.capacity = capacity;
        this.tokens = capacity;
        this.lastRefillNanos = System.nanoTime();
    }

    public synchronized boolean tryAcquire(double cost) {
        if (cost <= 0 || cost > capacity) {
            throw new IllegalArgumentException("invalid token cost");
        }

        long now = System.nanoTime();
        long elapsedNanos = Math.max(0L, now - lastRefillNanos);
        double elapsedSeconds = elapsedNanos / 1_000_000_000.0;

        tokens = Math.min(
            capacity, tokens + elapsedSeconds * refillPerSecond
        );
        lastRefillNanos = now;

        if (tokens < cost) {
            return false;
        }
        tokens -= cost;
        return true;
    }
}
~~~

This is a **single-JVM** rate limiter, not a cluster-wide quota. Production code also needs lifecycle handling, dynamic config updates, fairness, metrics, integer/precision handling for costs, and edge-case protection.

### 20.2. Per-Tenant Bucket or Shared Bucket?

A global bucket can be drained by the busiest tenant. Per-tenant buckets improve isolation but add metadata and require eviction/retention for inactive tenants.

A combined policy:

~~~text
Global database rate budget
  AND
Per-tenant budget
  AND
Per-operation-class budget
~~~

Enforcing quotas across multiple pods requires a **distributed limiter, gateway, or budget distribution system** with clear consistency/availability semantics; copying the same 500/s limit to every pod does not produce a 500/s global limit.

### 20.3. Weighted Token Costs

Not all operations cost the same:

~~~text
point GET       -> cost 1
small range GET -> cost 3
bulk export     -> cost 20
write transaction -> cost based on measured resource usage
~~~

Weighted limiters help allocate resources proportionally, though weights must be measured rather than blindly assuming a “very long” query always equals 20 point reads.

### 20.4. Application Rate Limiter vs Database Rate Capacity

A NoSQL service may throttle by **partition key, table, region, tenant, or account quota**. An API-layer token bucket only protects routes it fronts; batch jobs, CDC connectors, and other services can still exceed quotas.

## 21. Backpressure for Async and Reactive Java

Async APIs can make code look “non-waiting”:

~~~java
for (String orderId : allOrderIds) {
    asyncRepository.findById(orderId);
}
~~~

If §allOrderIds§ has 100,000 items, the loop can create 100,000 in-flight/pending operations almost instantly. **Not blocking the calling thread does not mean the backend uses no resources.**

### 21.1. Semaphore for CompletionStage

~~~java
import java.util.concurrent.CompletionStage;
import java.util.concurrent.Semaphore;

public final class BoundedAsyncReader {
    private final AsyncOrderRepository repository;
    private final Semaphore permits = new Semaphore(64);

    public BoundedAsyncReader(AsyncOrderRepository repository) {
        this.repository = repository;
    }

    public CompletionStage<Order> find(String orderId) {
        if (!permits.tryAcquire()) {
            throw new OverloadedException("ASYNC_DB_LIMIT");
        }

        CompletionStage<Order> call;
        try {
            call = repository.findByIdAsync(orderId);
        } catch (RuntimeException | Error failure) {
            permits.release();
            throw failure;
        }

        return call.whenComplete((value, error) -> permits.release());
    }
}
~~~

Key takeaways:

- Acquire the permit **before submitting** the async DB call.
- If creating the call fails synchronously, release the permit immediately.
- Once submitted, release inside the **completion callback**, not right when §find§ returns the future.
- Never release twice.
- Understand cancellation and driver-level completion semantics: cancelling a future at the HTTP layer does not always halt server-side work.

### 21.2. Do Not Hold a DB Permit Across Subsequent CPU Stages

If a future chain performs heavy CPU work after the DB responds, release the DB permit as soon as the DB stage finishes and hand off CPU work to another executor. Holding the DB permit until the entire workflow finishes turns the DB limit into a combined CPU/HTTP limit.

### 21.3. Reactive flatMap Concurrency

In a Reactor-like API, one limiting construct is:

~~~java
Flux.fromIterable(orderIds)
    .flatMap(id -> reactiveRepository.findById(id), 32)
    .collectList();
~~~

§flatMap(...,32)§ illustrates bounding concurrency at that stage, **without replacing overall driver/client request limits** if other sources or operators generate additional work. Never call §block()§ on an event loop to “wait for capacity”.

### 21.4. Demand/Backpressure Is Not Automatically End-to-End

Reactive Streams propagate demand signals between publisher and subscriber, yet drivers, brokers, networks, and upstream sources have distinct **buffering rules**. Inspect prefetch, concurrency, and buffer sizes; avoid operators that allocate unbounded queues or unnecessarily large prefetches.

### 21.5. Keep Callbacks Lightweight

Do not perform heavy CPU parsing or blocking network calls inside a driver event-loop callback thread. Offload to an appropriate bounded executor/scheduler while preserving tracing context and deadlines.

## 22. Circuit Breakers Differ from Bulkheads and Rate Limiters

These mechanisms address distinct failure modes:

| Mechanism | Primary Purpose | Outcome When Threshold Exceeded |
| --- | --- | --- |
| **Concurrency limiter/bulkhead** | Caps active work and isolates workloads | Stops granting new permits |
| **Rate limiter** | Caps rate of admitting work | Reject/delay |
| **Circuit breaker** | Stops calling a dependency with abnormal error/latency rate | Timed fast-fail, followed by probing |
| **Timeout/deadline** | Caps how long an intent may wait | Cancel/report unknown per contract |
| **Retry policy** | Recovers from eligible transient failures | Increases attempts; needs budget |
| **Queue/buffer** | Absorbs temporary bursts | Can fill up; requires policy |

### 22.1. Circuit Breaker States

~~~mermaid
flowchart LR
    C["CLOSED: requests flow"] -->|Failure/latency threshold| O["OPEN: fast-fail"]
    O -->|Cooldown| H["HALF_OPEN: bounded probes"]
    H -->|Healthy probes| C
    H -->|Failed probes| O
~~~

This illustrates the standard conceptual model. Exact thresholds, sliding windows, and probe semantics depend on the library.

### 22.2. A Circuit Breaker Does Not Affect Every Operation Equally

If one shard fails while others remain healthy, a **global circuit breaker** can unnecessarily break the entire system. Consider scoping breakers per dependency, endpoint, shard group, or operation class depending on routing and cardinality.

### 22.3. An OPEN Breaker Does Not Prove Prior Requests Did Not Commit

A breaker only gates new requests. A write dispatched right before the breaker opened can still have an **unknown outcome**. Never resend the same business mutation to another server while skipping idempotency.

### 22.4. Protect Probe Traffic

When transitioning to HALF_OPEN, do not allow all threads to probe concurrently. If 10,000 requests probe at once, a recovering database gets knocked back down. Enforce **bounded probe concurrency**, jitter, and an admission budget.

## 23. Retries: Budgets, Backoff, Jitter, and Idempotency

The goal of retrying is to recover from **truly transient failures likely to succeed on a subsequent attempt**, not to force every error into SUCCESS.

### 23.1. Do Not Retry Every Error

| Error Category | Example | Handling Guidance |
| --- | --- | --- |
| Business conflict | Version CAS mismatch | Re-read and re-evaluate intent |
| Validation error | Invalid partition key/payload | Do not retry |
| Auth/permission | Wrong credentials/ACL | Fix config; do not hammer with retries |
| Known overload/throttle | Capacity exceeded | Bounded retry with backoff, or reject |
| Transient connect failure before send | Connect failed | Retry per driver contract |
| Timeout after sending write | Outcome may be UNKNOWN | Idempotency / outcome lookup |
| Non-idempotent counter update | Increment may have committed | Do not retry blindly |
| Prolonged server unavailability | Dependency outage | Circuit breaker / backpressure |

### 23.2. Exponential Backoff with Full Jitter

Example delay cap:

\[
d_n = \min(d_{\max}, d_{\text{base}}\times 2^n)
\]

Full jitter:

~~~text
sleep randomly within [0, d_n]
~~~

Compute `n` from the attempt index while guarding against shift/multiplication overflow and attempt caps. Only retry if **sufficient remaining deadline exists**; never let an already-expired request sleep 30 seconds to retry.

### 23.3. Multi-Layer Retry Amplification

For example:

~~~text
API gateway retries up to 3
  Service retry wrapper retries up to 3
    SDK retries up to 3
~~~

In the worst case, a single logical user operation can generate **up to 27 attempts at the deepest layer** if each layer exhausts its retries. Never give every layer an independent retry budget blind to the others.

### 23.4. Inspect Default SDK Retry Policies

Some SDKs automatically retry throttling or connection failures, issuing hidden extra attempts. Measure §attempts per logical request§ rather than only counting controller calls to the repository.

### 23.5. Idempotent Reads Differ from Idempotent Writes

A side-effect-free point read is usually safer to retry. By contrast, writes such as:

~~~text
DECREMENT inventory
INCREMENT counter
CAPTURE payment
~~~

can produce duplicate effects. Without an idempotency token/dedup record or conditional state check, a timeout is not permission to retry blindly.

### 23.6. Service-Wide Retry Budgets

In addition to per-request attempt caps, you can enforce a **system-wide retry budget**:

~~~text
Retries allowed per second <= fraction of normal traffic
~~~

During widespread dependency outages, this policy prevents retries from consuming all capacity needed by fresh requests and recovery.

## 24. Cluster-Wide Connection Budgets and Autoscaling

Suppose:

~~~text
Maximum useful connections the DB can support: 1,000
Reserved for administrators/monitoring:         100
Reserved for batch/CDC/migration jobs:           150
Available application connection budget:         750
Expected max concurrent API pods:                20
~~~

If each pod keeps one pool targeting the same endpoint:

\[
\text{Per-pod budget}\le \left\lfloor\frac{750}{20}\right\rfloor=37
\]

This conceptual division is only a starting point for allocation, before accounting for **per-server pools, extra monitoring connections, connection setup bursts, deployment overlap, or other clients**.

### 24.1. Rollouts Can Temporarily Double Pod Counts

If 20 old pods and 10 new pods coexist during a rolling deployment, total clients/pools increase temporarily. Never compute budgets purely from steady-state replicaCount.

### 24.2. Application Autoscaling Does Not Create Database Capacity

Adding API pods increases aggregate concurrency and connection attempts if every pod keeps the same local limits. When the DB is already saturated, scaling up app pods due to CPU/latency can make things worse.

A resilient system coordinates:

- Pod scaling based on business load and dependency health.
- Per-pod concurrency and pool budgets.
- Shared/global rate budgets or quotas.
- Database/capacity autoscaling where supported by the product.
- Load shedding when DB capacity cannot scale immediately.

### 24.3. Relationship with Replicas

In a MongoDB replica set, read preference determines whether reads hit primary or secondaries and which pools are used. In Cassandra, the driver holds per-node connections and selects coordinators. In DynamoDB, HTTP transport targets endpoints while capacity lives per table/partition. Never apply a universal “DB has N nodes => maxPool×N” formula across engines.

### 24.4. Global Quotas Across Multiple API Services

Suppose:

~~~text
Order API
Inventory API
Admin export job
Reconciliation worker
Analytics ingest
~~~

all share one NoSQL cluster. If each service sets its own limit equal to **the entire database budget**, the combined workload still overloads the cluster. **Partition the budget** and establish workload priorities.

### 24.5. Distributed Limiters Have Trade-offs

If you use Redis or a coordination service to grant cluster-wide permits, that limiter introduces **network latency, failure modes, stale leases, timeouts, and consistency semantics**. It can become a new dependency on the hot path. In many systems, static or dynamically adjusted per-pod budget allocation with sufficient headroom is simpler and more robust.

## 25. NoSQL Systems Often Bottleneck on a Shard/Partition, Not Total Connections

A 20-node cluster may have 35% average CPU while one **hot partition key** is overloaded:

~~~text
tenantId = "super-tenant"
  -> same partition / same shard routing hot spot
  -> 90% reads/writes to one small area
~~~

Raising client concurrency may simply pile more requests into queues on that hot coordinator or shard.

### 25.1. Hot Key Example

A view-counter API runs:

~~~text
UPDATE counters
SET views = views + 1
WHERE id = "global-homepage";
~~~

If every request writes to the same counter, heavy contention hits one key. Options include:

- Sharded counters when business semantics allow.
- Buffering/aggregating events and batch-updating.
- CQRS/read models for dashboards.
- Per-key rate limiting.
- Bounded write queues.
- Data modeling suited for partition-key distribution.

### 25.2. Never Split Keys Blindly When Atomicity Is Required

Sharding a counter into 100 keys can boost throughput, yet summing them yields an eventual aggregate; do not automatically use that sum as the **authoritative source for deciding whether the last item of inventory remains**.

### 25.3. Transaction Contention Differs from Connection Saturation

Many concurrent transactions updating the same document cause conflicts and aborts. The pool still shows idle connections, yet throughput stagnates. Reduce contention or adjust aggregate/data modeling; adding connections will not resolve logical write contention.

### 25.4. Tombstones, Indexes, and Query Shape

Large range scans, scatter-gather fan-out lacking a partition key, overloaded secondary indexes, tombstones/compaction, or missing indexes slow down every operation, inflating required concurrency under Little’s Law. Often the fix lies in **query/access-pattern redesign**, not another semaphore.

## 26. Queueing and the “Knee” of the Latency Curve

When a resource approaches capacity, a tiny increase in arrival load can cause **queue wait to shoot up sharply**.

In an idealized **M/M/1 model** with arrival rate \(\lambda\) below service rate \(\mu\):

\[
W=\frac{1}{\mu-\lambda}
\]

Where \(W\) is mean time in the system (waiting plus service) under the model’s arrival/service distribution, single-server, and steady-state assumptions. This is **not a direct tuning formula for a multi-connection, multi-server NoSQL cluster**.

Illustrative table:

| Arrival \(\lambda\) | Service rate \(\mu\) | Mean W in M/M/1 |
| --- | --- | --- |
| 50 req/s | 100 req/s | 20 ms |
| 80 req/s | 100 req/s | 50 ms |
| 90 req/s | 100 req/s | 100 ms |
| 95 req/s | 100 req/s | 200 ms |
| 99 req/s | 100 req/s | 1,000 ms |

Even a simple model demonstrates that **latency rises nonlinearly as utilization approaches 100%**. On real systems, burstiness, lock contention, hot keys, compaction, GC, and query mix make tail latency diverge even more dramatically.

### 26.1. Why Should You Avoid Targeting 100% Utilization?

A system needs headroom for:

- Unexpected bursts.
- Leader failover/rebalance.
- Slow queries and long-tail behavior.
- Backups/compaction/repair.
- Legitimate retry traffic.
- Shifts in query mix.

Target headroom must be measured against SLOs, capacity models, and failure tolerance; no single 70% or 80% rule fits all NoSQL systems.

### 26.2. A Short Queue Can Help

If requests burst for 50 ms and then return to normal, a small queue absorbs the spike. If the arrival rate exceeds capacity for minutes, queueing only **accumulates latency debt**.

### 26.3. Queue Delay Counts Against SLOs

If queue wait is 180 ms and query execution is 20 ms, the user waited over 200 ms. Monitoring must separate both segments so nobody claims “DB queries take only 20 ms, so there’s no DB-path problem”.

## 27. Adaptive Concurrency Limiting: Adjusting from Observed Signals

Fixed limits such as §maxInFlight=40§ are simple and predictable, though actual capacity fluctuates with query mix, read/write quorums, partitions, and node failures.

An **adaptive limiter** adjusts concurrency up or down based on:

- Minimum/baseline latency.
- Queue wait or saturation signals.
- Error/throttle rates.
- In-flight requests and completed throughput.
- Deadline expiration rates.

### 27.1. Simple Adjustment Direction

Conceptual idea, **not a complete production algorithm**:

~~~text
Every evaluation window:
  if latency stable AND rejection low AND queue empty:
       cautiously increase concurrency limit
  else if p95/p99 rises sharply OR throttling increases:
       reduce limit faster
~~~

Algorithms in this spirit include additive increase/multiplicative decrease (AIMD) or gradient/latency-based approaches. Verify stability, sampling accuracy, fairness, and behavior during low traffic.

### 27.2. Risk of Oscillation

If every pod raises its limit when latency looks good and cuts it together when the DB slows, the cluster can oscillate:

~~~text
Increase -> saturation -> decrease -> low latency
-> increase again -> saturation ...
~~~

You need smoothing, sensible step sizes, hysteresis, jitter, and potentially a **budget coordinator** so instances do not react in lockstep.

### 27.3. Adaptive Concurrency Does Not Replace Global Quotas

Each pod adjusting itself from 40 up to 100 can push total concurrency past budget during autoscaling. An adaptive limiter still needs a **hard cap and cluster-wide visibility**.

### 27.4. Do Not Optimize for Raw Throughput Alone

A limiter might observe higher raw throughput with more concurrent queries while p99 and error rates worsen. The optimization target is **useful throughput within SLO**, not maximum attempted calls.

## 28. Hierarchical Bulkheads and Tenant Fairness

If the entire service shares one 100-permit semaphore, a batch export can consume every permit, starving interactive Order reads that require minimal resources.

Reference structure:

~~~text
Global DB permits: 150
  |
  +-- interactive reads: max 100
  +-- critical writes:  max 60
  +-- background jobs:  max 20
~~~

Class caps **do not add independently** to 180 active operations; all traffic still passes through the 150 global limit. This merely illustrates organization, not a built-in driver setting.

### 28.1. Two-Level Acquisition

~~~text
1. Acquire global permit.
2. Acquire class-specific permit.
3. Execute operation.
4. Release class permit.
5. Release global permit.
~~~

Maintain the exact same acquisition order across all code paths and release on downstream failures to prevent leaks and deadlocks.

### 28.2. Deadlocks from Holding One Permit While Waiting for Another

For example, service A holds 100 global permits while waiting for class permits, while service B needs a global permit to finish work that frees class permits. Circular waits across permit pools can deadlock. Design strict acquisition ordering, timeouts, and cancellation.

### 28.3. Tenant Quotas

Per-tenant rate limits and concurrency quotas prevent one tenant from monopolizing capacity meant for others. Plan for:

- A default policy for unknown tenants.
- Bounding the number of per-tenant buckets/states kept in RAM.
- Eviction of idle tenant state.
- Clear quota tiers, auditing, and metrics.
- Weighted fairness when tenants have different tiers.

### 28.4. Do Not Assume FIFO Is Fair Enough

A long FIFO queue holding 10,000 tasks from tenant A can force a single request from tenant B to wait indefinitely. Per-tenant queues, weighted fair queuing, or admission quotas may be fairer, though more complex and requiring measurement.

## 29. SLO-Driven Capacity Planning

Suppose the SLOs are:

~~~text
GET /orders/{id}:
  p99 < 250 ms
  error rate < 0.1% under expected load

POST /orders/{id}/confirm:
  p99 < 500 ms
  no duplicate business transition

Background analytics:
  completed within 20 minutes
~~~

You should not apply the exact same pool/queue/retry policy to all three workloads:

- Interactive GETs need low latency, minimal queues, or fast-fail.
- Critical writes need idempotency/CAS, sensible timeout budgets, and outcome reconciliation.
- Background analytics can queue or throttle longer without starving DB capacity.

### 29.1. Capacity Sizing Steps

1. Measure arrivals/s and concurrency per endpoint.
2. Separate reads, writes, batches, and hot keys.
3. Measure operation latency **while the DB is unsaturated**.
4. Apply Little’s Law to estimate average in-flight work at each scope.
5. Sweep concurrency levels measuring throughput/latency/errors to locate the queueing knee.
6. Choose limits leaving headroom for failover and bursts.
7. Allocate pools/permits based on **max pods during rollout**, not just steady-state pods.
8. Verify reconnect and connection-creation rates when scaling.
9. Load test using the actual driver and consistency mode.
10. Verify business SLOs and idempotency under retries and cancellations.

### 29.2. Do Not Replace Load Testing with Formulas

Little’s Law relates averages. Real NoSQL capacity also depends on data locality, replica selection, compaction, networking, transaction contention, and data modeling. Formulas give a starting estimate, which you must **verify empirically**.

### 29.3. Estimating Permits from Service Time

If the database completes an average of 800 operations/s at 50 ms service time:

\[
L=800\times0{,}05=40
\]

A bulkhead of 40 concurrent operations is a **starting point for testing**, not a proven optimal setting. If p99 breaches the deadline, you may need a tighter cap or query tuning; if multiplexing or parallel DB capacity differs from assumptions, the right cap will differ too.

## 30. Metrics and Operational Dashboards

### 30.1. HTTP / Admission Layer Metrics

| Metric | Purpose |
| --- | --- |
| §incoming_requests_total§ | Arrival rate per endpoint |
| §admitted_requests_total§ | Admitted volume |
| §overload_rejections_total§ | Requests shed due to capacity |
| §rate_limit_rejections_total§ | Requests shed due to quota |
| §inflight_requests§ | Currently executing work |
| §request_queue_depth§ | Ingress queue depth |
| §request_queue_wait_ms§ | Time spent waiting in queue |
| §request_end_to_end_latency_ms§ | User-facing latency |
| §deadline_exceeded_total§ | Deadline expirations |
| §client_cancellations_total§ | Client-aborted requests |

### 30.2. Driver / Pool Layer Metrics

| Metric | Purpose |
| --- | --- |
| §db_pool_max_connections§ | Configured pool limit per scope |
| §db_pool_open_connections§ | Open sockets |
| §db_pool_active_connections§ | Connections in use |
| §db_pool_idle_connections§ | Idle connections |
| §db_pool_pending_acquires§ | Tasks waiting for a connection |
| §db_pool_acquire_wait_ms§ | Pool wait latency |
| §db_connections_created_total§ | Connection churn |
| §db_connection_creation_failures_total§ | TLS/auth/network issues |
| §db_operations_inflight§ | Dispatched unfinished requests |
| §db_operation_latency_ms§ | DB call latency |
| §db_operation_timeout_total§ | Timeouts |
| §db_retry_attempts_total§ | Retry-generated attempts |
| §db_speculative_attempts_total§ | Parallel speculative attempts if enabled |
| §db_circuit_breaker_state§ | OPEN/HALF_OPEN/CLOSED |

Actual metric names depend on driver/Micrometer/OpenTelemetry instrumentation. Not every driver exposes all of these out of the box; build custom wrappers where missing.

### 30.3. Database Layer Metrics

- CPU/memory/GC/server threads/event loops.
- Active queries/coordinators/replica lag.
- Per-node/partition/shard throughput.
- Hot key/partition throttling.
- Disk I/O, compaction, tombstones, background operations.
- Open connections per node.
- Query plans/fan-out and long-running operations.
- Lock/transaction conflicts, quorum failures.
- Database-side latency distribution.

### 30.4. Four Charts to View Together

~~~text
Top: HTTP logical QPS and p99
Second: In-flight count and bulkhead rejections
Third: Pool active/pending/acquire-wait
Fourth: DB server throughput/throttle/latency
~~~

If p99 rises alongside pending acquires while DB throughput stays flat, investigate pool sizing or backend bottlenecks. If p99 rises alongside retry attempts, check for a retry storm. If only one shard throttles, raising the global pool rarely helps.

### 30.5. Retry Amplification Expression

\[
\text{Retry amplification}
= \frac{\text{DB RPC attempts}}{\text{logical DB operations}}
\]

For example, 12,000 attempts for 10,000 logical operations:

\[
\frac{12000}{10000}=1{,}2
\]

Without a consistent definition of “logical DB operation”, this metric becomes meaningless. Avoid lumping attempts from unrelated operation types into one denominator.

### 30.6. Bounded-Cardinality Logging and Labels

Never put raw userId/orderId/tenantId into metric labels when millions of values exist. Use operation class, shard/node, and error reason in metrics, paired with sampled traces carrying request IDs under sensitive-data controls.

## 31. Signals Distinguishing Bottlenecks

| Symptom | Hypothesis | Verification Step |
| --- | --- | --- |
| Pool active=max, pending rising, DB CPU low | Pool cap too low or leaks/long-held connections | Acquisition time, connection lifetime, traces |
| Pool has idle connections, DB p99 high | Backend/hot key/query issue | Per-shard latency, query shape |
| API CPU low, requests timing out | Blocking waits or downstream saturation | Thread dumps, queue/pool wait |
| API CPU high, DB fast | Serialization/compression/CPU tasks | Profiling, GC |
| Adding pods worsens DB performance | Excessive global concurrency | Pods×pool/permits, retries |
| Reconnect failures after rollout | Startup connection storm | Creation rate, TLS/auth logs |
| One tenant slow, others healthy | Hot partition/tenant quota | Per-tenant load, partition health |
| Many 429s while DB is healthy | Admission too tight or quota misconfigured | Rejection rate vs utilization |
| No 429s yet p99 in seconds | Unbounded queues, overly long timeouts | Queue depth and wait time |
| Retry rate spikes after failover | Client/SDK retry storm | Error classification and backoff |
| Open connections keep climbing after traffic | Client/session/cursor leak | Heap/thread dump, pool metrics |
| Plenty of idle connections yet low throughput | Lock contention or serial bottleneck | Transaction conflicts, hot keys |
| Async memory grows while threads stay flat | Unbounded futures/buffers | In-flight tasks, retained heap |
| Throttling despite spare cluster capacity | Per-partition/table/tenant service quota | Service metrics and key distribution |

### 31.1. Diagnose from Outside In

A practical sequence:

1. HTTP requests/s, error codes, p95/p99.
2. Admission rejections, in-flight counts, queue waits.
3. Executor queue depth, worker utilization, thread blocking.
4. Driver pool acquired/pending/creation rate.
5. DB attempts, retries, speculative requests.
6. Per-node/partition latency and throttling.
7. Query shape, index usage, transaction duration.
8. Resource leaks, GC, network and connection churn.

Never announce “we need to raise maxPoolSize” before identifying **the first queue forming and which resource is genuinely saturated**.

## 32. Controlled Load Testing and Fault Injection

To choose concurrency limits and pool sizes, you must observe **how the system actually reacts as load increases or components fail**. Run tests in an isolated environment using synthetic data and a topology as close to production as practical. Never trigger network partitions or kill production databases just to test.

### 32.1. Baseline: Measure Under Non-Overload

1. Seed representative data: partition counts, document sizes, indexes, hot keys.
2. Run a representative query mix: reads/writes, transactions, scans.
3. Warm up JIT, connection pools, and caches per policy.
4. Hold steady moderate load.
5. Record p50/p95/p99, pool acquire latency, DB execution time, active connections, CPU/IO.
6. Establish a baseline before changing concurrency limits.

**Never benchmark only point reads and extrapolate capacity for a write/transaction-heavy workload.**

### 32.2. Step-Load Test

Increase arrival rates in steps, for instance:

~~~text
500 req/s for 5 min
750 req/s for 5 min
1000 req/s for 5 min
1250 req/s for 5 min
1500 req/s for 5 min
~~~

Measure:

- Actual completed useful throughput.
- p95/p99 and queue wait.
- Resource saturation.
- Load-shed responses and timeout rate.
- Retry amplification.
- Downstream database health.

Identify where **latency begins rising faster than throughput**. Choose concurrency/rate caps leaving headroom and meeting SLOs.

### 32.3. Spike/Burst Test

Triple arrival rate for 10–30 seconds, then return to normal. Verify:

- Queue depth does not grow without bound.
- Excess load is shed early once budgets fill.
- Backlogs drain and p99 recovers.
- No reconnect storms or thousands of requests keep executing after clients timed out.

### 32.4. Soak Test

Run near expected load for several hours. Observe:

~~~text
Active connections return to baseline after quiet period.
Heap retained objects do not grow without bound.
In-flight and queue-depth gauges settle.
Threads and event loops remain bounded.
No gradual permit leakage or pool acquire starvation.
~~~

If metrics creep upward across GC cycles or traffic bursts, investigate leaked cursors, unclosed sessions, subscriptions, or futures retaining references.

### 32.5. Slow Database Test

Simulate backend latency increasing from 20 ms to 500 ms. At constant request rate, Little’s Law predicts a sharp rise in in-flight demand.

Verify:

- Bulkheads prevent in-flight counts from exceeding caps.
- Deadlines and bounded queues stop wait times from growing unboundedly.
- Circuit breakers use safe probe policies.
- Retries do not pile extra load onto an already slow DB.
- Critical writes follow idempotency/unknown-outcome paths.

### 32.6. Failover/Rebalance Test

Simulate a leader/replica failover or topology change in the test lab:

1. Observe driver DNS/topology refresh.
2. Monitor connection creation/reconnect rates.
3. Check in-flight request outcomes: success, known failure, unknown.
4. Verify retry policies and circuit breaker state transitions.
5. Confirm concurrency stays within safe limits.
6. Validate query/transaction correctness after recovery.

If the driver retains stale connections briefly, never build application logic that relies solely on TCP §connected=true§ to conclude a query will succeed.

### 32.7. Autoscale Test

Scale from 5 pods → 20 pods, each with its own pool and bulkhead:

- Is the DB connection budget exceeded?
- Do TLS/auth startup storms appear?
- Do per-pod limiters let total in-flight jump 4×?
- Does old+new pod overlap during rollouts create an unexpected peak?
- Do global quotas and fairness remain intact?

### 32.8. Timeout/Cancellation Test on Writes

1. Client sends a write with a logicalOperationId.
2. Server commits, while the lab drops the response.
3. Client deadline expires.
4. Retry path runs per policy.
5. Verify the side effect was applied once per business invariants, or UNKNOWN/PENDING outcomes are reconciled.

This is not merely a performance test: **under high load, retries and cancellations become data corruption bugs if code lacks idempotency**.

### 32.9. Noisy Tenant Test

Have tenant A send 90% of traffic and tenant B send 10%:

- Is a global rate limit enough to protect B?
- Do per-tenant quotas throttle A appropriately?
- Does a hot partition owned by A bleed latency into B?
- Are queues/buffers fair?

### 32.10. Bounded Executor Test

Submit more than §workers+queueCapacity§ tasks to trigger §RejectedExecutionException§. Verify:

- Requests map to a clear overload response.
- Blocking DB work never executes on an event-loop caller.
- Queue memory stays bounded.
- No permits leak when submission or execution is rejected.

## 33. Anti-Patterns and Fixes

| Anti-Pattern | Harm | Fix |
| --- | --- | --- |
| Creating a client per request | Connection churn, leaks, auth overhead | Application-scoped client |
| Leaving cursors/sessions unclosed | Pool exhaustion, memory/transaction leaks | try-with-resources / finally |
| Closing a shared client after one operation | Breaks concurrent requests | Owner-managed lifecycle |
| Giant pool to “increase throughput” | DB overload, failover storms | Capacity-budgeted max |
| Overly high minIdle across many pods | Idle sockets and startup surges | Warm up only as needed |
| Thread pool with unbounded queue | Latency debt, OOM | Bounded queue + rejection |
| Semaphore permit not released on exception | Permanent saturation | finally / completion handler |
| Per-pod limits ignoring max pods | Global overload after autoscale | Cluster-wide budget |
| Replacing concurrency limits with rate limits | In-flight swells when DB slows | Combine both |
| Replacing rate limits with concurrency limits | Fast ops still reach huge QPS | Add token bucket / quota |
| Retrying every write timeout | Duplicate business effects | Idempotency / outcome lookup |
| Uncoordinated multi-layer retries | Retry storm | Shared attempt/deadline budget |
| Waiting indefinitely for permits | Hanging requests | Bounded wait / deadline |
| Independent timeouts per step | End-to-end breaches SLO | Propagate remaining deadline |
| Treating cancellation as rollback | DB may have committed | Unknown outcome semantics |
| Using virtual threads with zero limits | Excessive in-flight requests | Admission / bulkhead |
| Blocking DB call on event loop | Stalls unrelated requests | Async driver / bounded offload |
| Unbounded async future fan-out | Queue/buffer memory pressure | Concurrency-controlled pipeline |
| Sharing Redis pool for blocking commands and GETs | Pool starvation | Separate connections/roles |
| Cassandra retries/speculation ignoring idempotence | Duplicate effects, added load | Driver policy + operation semantics |
| Enlarging pool on hot partition bottleneck | Worse throttling | Fix partition key / data model |
| Huge scan queries on interactive endpoints | Ties up resources | Pagination / batching / index redesign |
| Single shared bulkhead for all traffic | Batch steals checkout permits | Isolate critical vs batch traffic |
| Measuring only average latency | Hides tail and queues | Track p95/p99 + queue metrics |
| Watching only DB CPU | Misses pool/client waits | End-to-end tracing |
| Health check only pings DB | Hides workflow saturation | Dependency readiness and SLO metrics |
| Untested warm-up and reconnects | Fails during rollouts/failovers | Controlled warm-up + chaos lab |

## 34. Practice Exercises

### Exercise 1 — Concurrency vs Rate

A service has a rate limit of 2,000 requests/s, while each DB request averages 200 ms when the backend slows down:

1. Estimate average in-flight work via Little’s Law if throughput holds steady at 2,000/s.
2. Does this rate limit cap in-flight work at 100?
3. Propose an additional concurrency limit.
4. If each request makes two DB operations, which concurrency counts must be distinguished?

### Exercise 2 — Little’s Law Across Two Boundaries

HTTP QPS = 1,000/s, HTTP mean latency is 120 ms. Each request issues one DB query whose mean in-flight duration is 40 ms.

1. Compute average HTTP in-flight requests.
2. Compute average DB operations in-flight assuming DB throughput equals HTTP QPS.
3. Why do the two numbers differ?
4. If 80 ms of pool acquisition wait is included in DB-operation duration, how does the calculation change?

### Exercise 3 — Autoscaling and Connection Budgets

A database allows 900 application connections. There are 15 API pods normally, 25 pods during rollout, plus 100 connections reserved for batch jobs.

1. What budget remains for the API during rollout?
2. What is the per-pod average budget if split evenly?
3. Why do per-server driver pools make this division only an estimate?
4. Should extra margin be reserved for monitoring and hot failovers?

### Exercise 4 — Semaphore Leak

Code:

~~~java
if (permits.tryAcquire()) {
    return repository.findById(id);
}
throw new OverloadedException();
~~~

1. When does a permit leak?
2. Rewrite it using §try/finally§.
3. If §tryAcquire()§ returns false, should a permit be released?
4. If an async DB call returns a future, where does release belong?

### Exercise 5 — Unbounded Queue

An executor has 16 threads and an unbounded §LinkedBlockingQueue§.

1. When requests arrive faster than processing capacity, what happens?
2. Why does setting §maximumPoolSize=16§ alone fail to bound memory?
3. How does switching to §ArrayBlockingQueue(64)§ change the failure mode?
4. What HTTP response should rejection map to per contract?

### Exercise 6 — Virtual Threads

A batch of 100,000 IDs spawns 100,000 virtual threads, all wanting to query NoSQL.

- The JVM may not need 100,000 platform threads, so what remains constrained?
- How should a bulkhead and bounded producer be applied?
- If a write query times out after committing, do virtual threads resolve the outcome?

### Exercise 7 — MongoDB Java Pool

A §MongoClient§ connects to a 3-server replica set with §maxSize=50§.

1. Does the client definitely open at most 50 sockets across the entire cluster?
2. Which layer does §maxWaitTime§ govern?
3. Why must cursors be closed?
4. Why should §MongoClient§ not be created per REST controller request?

### Exercise 8 — Cassandra Async

A service invokes §session.executeAsync§ for 50,000 statements before awaiting the futures:

1. Why does “async” not mean low memory or low in-flight load?
2. Can the driver multiplex connections?
3. If speculative execution is enabled, how do RPC attempts change?
4. Which writes require careful idempotence handling?

### Exercise 9 — Redis Pool

A single 20-connection pool serves both fast §GET§ calls and blocking subscriptions.

- Why can §GET§ wait even when Redis is healthy?
- How should connection roles be separated?
- When should a Jedis pooled connection be returned to the pool?
- How can pipelining increase buffer memory?

### Exercise 10 — DynamoDB HTTP Client

A service sets §maxConcurrency=100§ on the HTTP client, yet a single partition key is throttling.

1. Will raising it to 500 necessarily improve throughput?
2. Distinguish HTTP pending acquisition from service-side throttling.
3. How do retry mode and attempt budgets affect behavior?
4. How might the partition key or workload need to change?

### Exercise 11 — Deadline Propagation

HTTP deadline = 500 ms. A request has already spent 150 ms in admission and 100 ms waiting on the pool, and still needs a DB call plus result serialization.

1. How much theoretical end-to-end budget remains?
2. Should a DB call with an independent 500 ms timeout be started?
3. If the client times out during a DB write, what is the outcome?
4. Why use monotonic elapsed time within the same process?

### Exercise 12 — Retry Storm

Gateway retries up to 3 times; application service retries 4 times; DB SDK retries 3 times.

- What is the maximum number of attempts at the deepest layer if all layers exhaust retries?
- At 1,000 logical requests/s, what can worst-case load look like?
- Propose a shared retry budget, backoff, and circuit breaker.
- Which operations must not be retried blindly?

### Exercise 13 — Local Rate Limiter

There are 10 pods, each with a 500 tokens/s token bucket.

1. Does this guarantee a global rate ≤500/s?
2. What is the theoretical steady-state upper bound if all pods receive enough traffic?
3. To enforce a 500/s global quota, what design options exist?
4. What failure modes does a distributed limiter on the hot path introduce?

### Exercise 14 — Hot Key

The NoSQL cluster as a whole has 70% idle CPU, yet one partition key serves 90% of write traffic.

1. Why can raising max pool size worsen throttling?
2. Would a sharded counter help?
3. Why should an eventual sharded counter not serve as the authority for final stock?
4. What per-partition metrics are needed?

### Exercise 15 — Adaptive Limiter

An adaptive limiter raises the concurrent limit from 40 to 100. Throughput rises 10%, while p99 jumps from 100 ms to 1,000 ms.

- What should the SLO optimization goal be?
- Which signals should trigger reducing the limit?
- How can oscillation be prevented?
- Should individual pods increase without a cap?

### Exercise 16 — Leak Investigation

After 3 hours of load, requests/s drop to 0, yet:

~~~text
pool active = 50/50
pending acquire = 0
open cursors = many
heap gradually increases
~~~

1. What hypotheses explain this?
2. Why have active connections not returned to baseline?
3. How would you use tracing, thread dumps, and driver metrics?
4. Where should cursor/session lifecycles be fixed?

### Exercise 17 — Bounded Retries on Writes

A client sends §reserveInventory(requestId=R42)§; the DB commits, then the response is lost.

1. Why does a timeout not prove a no-op?
2. What happens if the retry generates a new request ID?
3. Design an idempotency ledger or conditional inventory reservation.
4. If the SDK retries automatically too, what must the application account for?

### Exercise 18 — End-to-End Design

A service handles:

~~~text
GET /orders/{id}:  2000 req/s, p99 target <250 ms
POST /orders:      300 req/s, p99 target <500 ms
Batch export:      100 jobs/min, can finish in 10 min
12–24 pods
NoSQL backend with hot tenants and failover events
~~~

Propose:

1. Per-endpoint and per-tenant rate budgets.
2. Global + per-class concurrency bulkheads.
3. Driver connection pool sizing for 24 pods plus rollout headroom.
4. Bounded executors, async queues, and cancellation.
5. Timeouts/deadlines for interactive vs batch traffic.
6. Idempotency and retry semantics for POST.
7. Monitoring dashboards and alerts.
8. Fault injection tests for slow DB, hot keys, failover, and reconnects.

### Exercise 19 — Java Code Review: Four Bugs in One Handler

~~~java
public Order process(String id) {
    ExecutorService executor = Executors.newFixedThreadPool(100);
    MongoClient client = MongoClients.create(uri);
    var cursor = client.getDatabase("app")
        .getCollection("orders").find().iterator();

    // Scan all orders, then pick the matching one.
    Order order = findInCursor(cursor, id);
    executor.submit(() -> sendMetrics(order));
    return order;
}
~~~

Identify at least:

- All lifecycle leaks.
- Why scanning the entire collection drives high latency.
- Why creating an executor per request is harmful.
- Why a shared client/repository + targeted query is better.
- Why async metrics emission also needs bounded queues/workers.

### Exercise 20 — Test Plan

Design a three-stage lab:

1. Steady load, selecting an optimal concurrency limit for p99.
2. DB latency increases 10× and half the servers become unreachable.
3. Autoscaling from 8 to 24 pods while the SDK is retrying.

Define:

- In-flight and pending caps across all pods.
- How to stay within the database connection budget.
- Expected 429/503/retry behaviors.
- Assertions against memory/connection leaks after recovery.
- Assertions for unknown write outcomes and idempotency.
- Metrics and traces to collect.

## 35. Suggested Solutions for Selected Calculations and Scenarios

### 35.1. Exercise 1 — Average Concurrency

At 2,000 requests/s and 0.2 s mean duration over the same boundary:

\[
L=2000\times0{,}2=400
\]

A 2,000/s rate limit does **not** cap in-flight work at 100. If the database only handles around 100 concurrent operations reliably within the chosen SLO, place a bulkhead near that range (and continue measuring), queuing briefly or shedding once capacity is full.

### 35.2. Exercise 2 — Distinguishing Two Durations

HTTP average in-flight:

\[
L_{\text{http}}=1000\times0{,}120=120
\]

DB average in-flight:

\[
L_{\text{db}}=1000\times0{,}040=40
\]

The two numbers differ because the scope of \(W\) differs. If DB operation duration grows due to pool wait, clarify whether you are calculating **operations executing on the DB** or **total time a DB call spends waiting and executing**.

### 35.3. Exercise 3 — Rollout Budget

If 900 application connections is the budget before subtracting batch jobs, reserve 100 for batch:

\[
900-100=800
\]

Across 25 pods:

\[
\left\lfloor800/25\right\rfloor=32
\]

32 is only an **initial even split**. Per-server pools, monitoring sockets, multiple clients, topology failover, and differing workloads may demand a lower cap or unequal allocation.

### 35.4. Exercise 12 — Multi-Layer Retries

Gateway 3 × service 4 × SDK 3 can lead to:

\[
3\times4\times3=36
\]

attempts at the deepest layer if every layer exhausts all retries and invokes the next layer on every attempt. Under widespread failure, 1,000 logical requests/s can amplify up to **36,000 attempts/s** in this model, vastly exceeding the initial request rate. Actual behavior depends on timeouts, SDK mechanics, retry budgets, and how layers dispatch requests.

### 35.5. Exercise 13 — Per-Pod Limiter

10 pods × 500 tokens/s allows **up to roughly 5,000 tokens/s** at steady state if all pods receive enough traffic and use independent local rate limiters. This is **not** a 500/s global quota.

To enforce a global quota, you can use a gateway limiter, a distributed token bucket with defined consistency guarantees, or dynamically allocated per-pod budget shares as pods scale; every option trades off latency, availability, and fairness.

### 35.6. Exercise 4 — Permits and Exceptions

~~~java
if (!permits.tryAcquire()) {
    throw new OverloadedException("BUSY");
}
try {
    return repository.findById(id);
} finally {
    permits.release();
}
~~~

Release only after a successful acquire, even if the DB call throws. For async APIs, release when the underlying operation completes or is verified not to have started—never immediately upon returning the future.

### 35.7. Exercise 17 — Write Timeout

If the DB commits and the client times out, retrying §reserveInventory§ with a different ID can reserve twice. Reuse the same §requestId=R42§ with an appropriate idempotency ledger or conditional reservation within the atomicity guarantees of the product contract. While the outcome is unknown, mark the state **UNKNOWN/PENDING or re-query the source**, never asserting FAILED with certainty.

## 36. Runbook When DB p99 Spikes Suddenly

A straightforward runbook helps operators respond methodically instead of instinctively raising pool size.

### Step 1 — Distinguish a Spike from Sustained Overload

Inspect arrival rate, request mix, p99, and error rates over the last 5–15 minutes. Were there deployments, autoscaling events, batch jobs, or new query shapes?

### Step 2 — Locate the First Queue

~~~text
HTTP admission queue?
Executor queue?
Driver pool pending acquisitions?
Driver in-flight requests?
Coordinator queue?
One hot shard/partition?
~~~

The queue that **appears first** is usually the strongest clue to the contended resource, though you still must trace actual request flow.

### Step 3 — Stop Error Amplification

- Cap retries according to budget.
- Shed noncritical batch/analytics work.
- Reduce concurrency if too many DB operations are being injected.
- Check circuit breaker states.
- Preserve idempotency on critical writes; avoid blind retries.

### Step 4 — Diagnose the Backend

Check hot partitions, server-side timeouts, query fan-out, compaction, transactions, replica lag, throttling, and authentication/connectivity errors.

### Step 5 — Controlled Recovery

- Do not reopen all permits simultaneously after an outage.
- Step capacity/limits back up gradually while watching metrics.
- Let background jobs recover under their own budget.
- Reconcile timed-out writes that had unknown outcomes.
- Watch queue drainage and tail latency return to normal.

### Step 6 — Post-Incident Review

Gather:

~~~text
What changed?
Which queue first saturated?
How many logical operations and DB attempts occurred?
Did retry amplify the outage?
Were any connections/sessions leaked?
Were unknown write outcomes reconciled?
Which SLOs and tenants were affected?
What limit/runbook/config should change?
~~~

## 37. Java NoSQL Implementation Checklist

### Capacity Allocation

1. Have you measured **logical QPS, DB operations/s, and RPC attempts/s**?
2. Does measured operation duration **cover the exact scope** used for concurrency sizing?
3. Do you distinguish average, p95, and p99?
4. Have you checked capacity per shard/partition, not only cluster totals?
5. Is the total **connections + in-flight** budget sized for max rollout pods?
6. Did you account for background jobs, migrations, CDC, and other services sharing the DB?

### Admission and Backpressure

7. Is there a concurrency limit/bulkhead in front of expensive resources?
8. Is there a rate limit where throughput or quotas must be bounded?
9. Are queues and wait times bounded?
10. Do overloaded paths fast-fail with 429/503 per the API contract?
11. Are fairness and tenant isolation in place for multi-tenant workloads?
12. Do per-class bulkheads share an overall hard cap?
13. If using adaptive limits, are there hard caps and anti-oscillation safeguards?

### Driver, Pool, and Lifecycle

14. Is the database client/session created **at application scope**?
15. Are §maxPoolSize§/§maxConcurrency§ understood according to **driver scope**?
16. Do you know how many per-server pools and monitoring connections the driver opens?
17. Are §minIdle§ and connection creation rates safe during scaling and failover?
18. Are cursors, sessions, transactions, and subscriptions closed properly?
19. Are semaphore permits always released in §finally§ or async completion callbacks?
20. Are executors and event loops shut down cleanly on lifecycle exit?
21. Are blocking DB calls kept off event-loop threads?
22. Is async/virtual-thread task submission bounded?

### Deadlines, Retries, and Correctness

23. Is a single **overall request deadline** propagated across every layer?
24. Do pool wait, connect, socket/read, and operation timeouts have distinct roles?
25. Do retries preserve the deadline rather than resetting it?
26. Are SDK auto-retries and speculative execution counted in the attempt budget?
27. Are exponential backoff + jitter applied appropriately?
28. Are business conflicts distinguished from transient failures?
29. Do unknown write outcomes have idempotency, conditional updates, or outcome lookup?
30. Do circuit breakers preserve accurate write outcome tracking?

### Observability and Verification

31. Do you emit metrics for pool active/idle/pending/acquire wait?
32. Do you measure in-flight counts, queue depths, load-shed counts, and retry amplification?
33. Do dashboards break down p99 by endpoint, DB operation class, and shard/tenant grouping?
34. Are alerts configured for reconnect storms, leaks, and persistent saturation?
35. Have you run step/spike/soak, failover, and autoscaling load tests?
36. Have you run fault-injection tests where responses drop after write commits?
37. Is the SLO targeting **useful throughput** rather than maximum DB attempts?

## 38. Reference Architecture Example

Suppose Order Service exposes a REST API across up to 20 Java pods at peak rollout, backed by MongoDB/Cassandra/Redis/DynamoDB depending on deployment. A starting architecture might look like:

~~~mermaid
flowchart TD
    LB["Load balancer"] --> HTTP["HTTP admission"]
    HTTP --> Q["Tenant / API rate budget"]
    Q --> G["Global per-pod DB bulkhead"]
    G --> R["Critical read bulkhead"]
    G --> W["Critical write bulkhead"]
    G --> B["Batch bulkhead"]
    R --> D["Shared NoSQL driver client / pool"]
    W --> D
    B --> D
    D --> DB["NoSQL backend / replicas / partitions"]
    HTTP --> REJ["Overload response when not admitted"]
    Q --> REJ
    G --> REJ
~~~

### 38.1. Illustrative Values

~~~yaml
deployment:
  maximumPodsDuringRollout: 20

db:
  connectionBudgetForThisService: 700
  # Per-pod sizing below is only a starting hypothesis.
  targetPoolConnectionsPerPod: 30

admission:
  globalDbInFlightPerPod: 60
  criticalReadInFlightPerPod: 40
  criticalWriteInFlightPerPod: 25
  batchInFlightPerPod: 10
  maxPendingRequestsPerPod: 20

timeouts:
  httpRequestBudgetMs: 500
  maxAdmissionWaitMs: 20
  maxConnectionAcquireWaitMs: 80

retry:
  overallAttemptBudget: 2
  useBackoffWithJitter: true
  requireIdempotencyForRiskyWrites: true
~~~

This is an **illustrative configuration model**, not a runnable driver/framework config file. Notably, §globalDbInFlightPerPod=60§ can exceed §targetPoolConnectionsPerPod=30§ only if the protocol multiplexes requests; that is valid only when supported by the driver/backend and proven by load tests. Per-class caps share the global cap rather than adding independently.

### 38.2. Aspects Requiring Customization

- Is the backend a managed HTTP API or a self-managed cluster?
- How many per-server pools exist?
- Are reads distributed to replicas?
- Do writes require quorum or transactions?
- Does traffic have hot keys or hot tenants?
- Does the SDK perform automatic retries or speculative execution?
- Does the application use blocking threads, virtual threads, or reactive streams?
- Do operations require read-your-writes, idempotency, or strict business consistency?

Only after answering these questions and measuring under realistic load should illustrative values become production policy.

## Conclusion

In Java applications integrating with NoSQL, **stable load handling** does not come from opening as many connections or threads as possible. It comes from identifying finite resources, enforcing **bounded concurrency and admission-rate budgets**, controlling queues, and managing client/session/connection lifecycles properly.

Key takeaways to remember:

- **Concurrency is not QPS.** Rate limits control arrivals, while bulkheads control active operations; loaded systems usually need both.
- **Little’s Law applies to averages over matching scopes.** It estimates in-flight work rather than directly dictating optimal connection counts.
- **A connection is not synonymous with a DB request.** Drivers differ across per-server pools, multiplexing, async HTTP transports, and multiple coordinators/replicas.
- **Application-scoped clients/sessions are generally reused**, while cursors, transactions, and request-scoped resources must be closed cleanly.
- **Oversized pools can overload the backend**; enlarging the pool will not fix a hot partition, transaction contention, or slow scan query.
- **Bounded queues and load shedding protect SLOs.** Unbounded queues only inflate wait times, memory usage, and timeouts.
- **Virtual threads and async APIs do not add database capacity.** In-flight operations and pending tasks still need bounds.
- **Deadlines must flow end-to-end** from admission through DB calls and retries, rather than stacking independent timeouts.
- **Retries require budgets, backoff, jitter, and idempotency awareness**; a write timeout can mean an unknown commit outcome.
- **Pod autoscaling raises aggregate connections/in-flight work** unless governed by global budgets or properly adjusted per-pod allocations.
- **Measure the first saturating queue**, p95/p99 latency, pool acquisition time, retry amplification, and per-partition throttling before tuning settings.
- **Test failover, reconnects, spikes, and soaks**, not only healthy-state point-read benchmarks.

The right question when tuning Java–NoSQL connectivity is not “How high should §maxPoolSize§ be?”, but rather: **“At each layer, how much work is executing and waiting, which resource is actually saturated, what is the cluster-wide budget, and when limits are reached, does the application shed or throttle safely while preserving business invariants?”**
