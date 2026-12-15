# Limiting External Resources with Semaphores and Connection Pools

**Virtual threads** enable Java applications to handle many concurrent tasks waiting on I/O without dedicating a separate platform thread to each task for its entire lifetime. However, the low cost of creating virtual threads **does not increase** the number of database connections, the serving capacity of an HTTP API, or the transaction limits of an external service.

Suppose a system has 20,000 requests in flight, while the database only grants 16 connections and the payment API tolerates at most 8 concurrent calls. Allowing every request immediate access can cause virtual threads to **put pressure on external resources faster**, rather than making external resources stronger.

Two practical mechanisms need to be distinguished:

- **`Semaphore`** limits the number of operations **concurrently entering a specific section of code**, such as at most 8 concurrent calls to a payment API.
- **Connection pool** reuses a finite number of **real connections**, such as at most 16 database connections; when the pool is exhausted, tasks borrowing another connection must wait or fail according to pool policy.

This lesson belongs to the chapter **Virtual Threads and Task Context**, module **JAVA_VERSION_JAVA27 – Java 27 and Related Topics**. The content uses current APIs in Java SE 27: `Thread.ofVirtual`, `Executors.newVirtualThreadPerTaskExecutor`, `Semaphore`, `DataSource`, JDBC, and `try-with-resources`. It does not use pooling virtual threads or a fixed thread pool as the default way to limit external resources.

## 1. Three distinct limits that are often confused

| Quantity | Question answered | Control mechanism |
| --- | --- | --- |
| **In-flight tasks** | How many requests or virtual threads are running/waiting? | Admission control, deadlines, bounded queues |
| **Operations using a resource** | How many calls are concurrently accessing an external service? | `Semaphore` or equivalent concurrency limit |
| **Granted connections** | At most how many database sessions or connections exist? | Connection pool and server-side limits |

**Limiting concurrency differs from limiting waiting tasks.** If a semaphore has 8 permits and 100,000 virtual threads call `acquire()`, at most 8 enter the protected region simultaneously, yet the rest **can still wait**, consuming memory and request lifetime.

Diagram:

```text
             Request ingress
                   |
          [Admission/deadline]
                   |
             Virtual threads
                   |
          +--------+--------+
          |                 |
          v                 v
   [Semaphore: 8]     [DB pool: 16]
          |                 |
          v                 v
    Payment API          Database

   Limits active      Limits borrowed
       calls            connections
```

These are **two separate resources**. Do not place every operation of a request under a single semaphore if different downstream services have independent capacities.

## 2. Why not pool virtual threads?

With platform threads, `Executors.newFixedThreadPool(8)` is often used to create the effect of "at most 8 tasks at once." However, the primary purpose of a thread pool is **to reuse relatively expensive threads**, not to model the capacity of a database or an API.

Virtual threads are designed for the **one virtual thread per task** model:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

try (ExecutorService executor =
        Executors.newVirtualThreadPerTaskExecutor()) {
    executor.submit(() -> handleRequest());
}
```

`handleRequest()` is a hypothetical application method. `newVirtualThreadPerTaskExecutor()` creates **a new virtual thread for each task**, not a pool of reusable threads. Nor does it **automatically limit** the total number of submitted tasks.

To limit only calls to API A, place a semaphore at **the boundary of calling API A**, instead of keeping a fixed thread pool for the entire request. A request that does not need API A should not wait on API A's permit.

Virtual threads also **do not make CPU-bound computations run faster**; their main advantage is scaling tasks that frequently wait on I/O.

## 3. How `Semaphore` works: acquire and release

`java.util.concurrent.Semaphore` is a **counting semaphore** managing an abstract set of permits.

```java
import java.util.concurrent.Semaphore;

Semaphore apiLimit = new Semaphore(8);
```

With 8 permits:

1. `acquire()` takes one permit. If none remain, the thread waits until a permit becomes available or it is interrupted.
2. `release()` returns one permit, potentially waking a waiting task.
3. When each successful acquire has exactly one release, **no more than 8** tasks hold permits simultaneously.
4. A Semaphore owns neither HTTP requests nor connections: it only controls permission to enter a code section.

```text
Semaphore(3)
    |
    +-- Task A: acquire --> calling service
    +-- Task B: acquire --> calling service
    +-- Task C: acquire --> calling service
    |
    +-- Task D: waiting
    +-- Task E: waiting
                |
           A release()
                |
                v
           One task proceeds
```

| API | Meaning |
| --- | --- |
| `new Semaphore(n)` | `n` initial permits; **non-fair** by default |
| `new Semaphore(n, true)` | Enables **fair** waiting policy |
| `acquire()` | Waits interruptibly until a permit is available |
| `tryAcquire()` | Attempts immediately; returns `false` if unavailable |
| `tryAcquire(timeout, unit)` | Waits up to the specified duration; interruptible |
| `release()` | Returns one permit |
| `availablePermits()` | Snapshot of remaining permits, not an invariant metric |
| `getQueueLength()` | Estimate of waiting threads |

There are `acquire(int)`/`release(int)` overloads for multiple permits, though ordinary external service calls should use **one permit per call**. Only use multiple permits when an operation genuinely consumes that number of resource units.

## 4. Safe pattern: acquire before, release in `finally`

Suppose the payment API supports at most 8 concurrent calls:

```java
import java.util.concurrent.Semaphore;

final class PaymentGateway {
    private final Semaphore permits = new Semaphore(8);

    String charge(String paymentId) throws InterruptedException {
        permits.acquire(); // Proceed only after obtaining a permit.
        try {
            return callExternalPaymentApi(paymentId);
        } finally {
            permits.release();
        }
    }

    private String callExternalPaymentApi(String paymentId) {
        // Placeholder for a real HTTP client.
        return "charged:" + paymentId;
    }
}
```

This is only a **concurrency-limiting** model, not a production payment integration: real transactions also require authentication, idempotency keys, network timeouts, and provider status-check policies.

Why place `acquire()` **before** `try/finally`?

```java
gate.acquire();
try {
    callService();
} finally {
    gate.release();
}
```

If the thread is interrupted **while waiting** in `acquire()`, that call throws `InterruptedException` without **ever acquiring a permit**. Because execution never entered `try`, there is no erroneous `release()`.

Do not write:

```java
// Wrong: release can run even if acquire never succeeded.
try {
    gate.acquire();
    callService();
} finally {
    gate.release();
}
```

`Semaphore` does not track permit ownership and **does not prevent extra releases**. An extra release can push permits above the initial limit. Do not use `availablePermits()` to guess whether the current call was granted a permit; design clear control flow instead.

### 4.1. Scope the protected section tightly

```java
String payload = validateAndSerialize(input); // Not using the API yet.

apiLimit.acquire();
String response;
try {
    response = sendToPartner(payload); // Limit only this call.
} finally {
    apiLimit.release();
}

return parseResponse(response); // Permit already returned.
```

These methods are hypothetical application methods. Do not hold a permit during serialization, formatting, or computation that does not use the external resource. If a database is also needed, avoid holding the API permit while querying the DB unless an explicit overarching limit contract requires it.

## 5. Permit wait timeouts and admission control

`acquire()` can wait a long time if downstream is slow or hung. A blocked virtual thread has low overhead, **not zero**, and the request's deadline must still be respected.

```java
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;

static String callLimitedApi(Semaphore limit, String requestId)
        throws InterruptedException {

    boolean admitted =
            limit.tryAcquire(200, TimeUnit.MILLISECONDS);
    if (!admitted) {
        throw new IllegalStateException(
                "Service is busy; try again later");
    }

    try {
        return invokePartner(requestId);
    } finally {
        limit.release();
    }
}
```

`invokePartner` is a hypothetical application method. On timeout, **do not call downstream** and **do not release**; if a permit is acquired, always release; if interrupted while waiting, there is no permit to return.

**Permit wait timeout is not I/O timeout.** A task might wait 200 ms to acquire a permit and then get stuck for 30 seconds in an HTTP call if the client lacks its own deadline.

```text
Overall request deadline
     |
     +-- Wait for admission/permit: timeout
     +-- HTTP/DB call: connect/read/query timeout
     +-- Process result: still within overall deadline
```

### 5.1. `tryAcquire()` for fail-fast

```java
if (!limit.tryAcquire()) {
    return "busy"; // Illustrative convention only.
}
try {
    return invokePartner(requestId);
} finally {
    limit.release();
}
```

Fail-fast is useful when a request is not permitted to wait. However, it can reject a request even if a permit becomes free a few milliseconds later; choose based on your SLO rather than assuming one policy fits every service.

### 5.2. Limiting waiting tasks is a separate layer

A Semaphore only limits **active calls**, not the number of waiting virtual threads. For massive input rates, also add:

1. **Admission control** at ingress: accept or reject in a controlled way.
2. **Bounded queue** or a cap on live requests, with a full-queue policy.
3. **Timeouts/deadlines** for permits and I/O; do not retain expired work.
4. **Cancellation** for tasks nobody is waiting on anymore; downstream clients must also cooperate with cancellation.

Do not treat cheap virtual threads as an excuse for **unbounded queues**.

## 6. Interruption and cancellation

`Semaphore.acquire()` and `tryAcquire(timeout, unit)` are **interruptible** operations; when interrupted, they throw `InterruptedException`. If a method declares `throws InterruptedException`, it can propagate the error directly to the caller:

```java
static void doWork(Semaphore semaphore)
        throws InterruptedException {
    semaphore.acquire();
    try {
        runExternalOperation();
    } finally {
        semaphore.release();
    }
}
```

If catching `InterruptedException` to translate it into another exception, restore the interrupted status:

```java
try {
    semaphore.acquire();
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    throw new IllegalStateException("Task was interrupted", ex);
}
```

This covers only interrupt handling; after a successful acquire, you still need `try/finally` to guarantee release. Never catch, ignore it, and proceed to call downstream.

With `ExecutorService`, `Future.cancel(true)` requests interrupting the thread running the task. If the virtual thread is waiting on a permit, the task can stop waiting early. **Interrupt is not a forcible task kill**: a specific JDBC driver or HTTP client may require its own timeout/cancellation mechanism. Avoid `acquireUninterruptibly()` on requests needing deadlines/cancellation unless a special technical rationale justifies it.

## 7. `Semaphore` fairness

`new Semaphore(permits, true)` enables the **fair** policy. Under contention, `acquire()` calls are selected in the order they arrive at the **internal queuing point**, not necessarily the order they appear in logs.

```java
Semaphore fairGate = new Semaphore(8, true);
Semaphore nonFairGate = new Semaphore(8); // Default.
```

| Mode | Advantage | Caveat |
| --- | --- | --- |
| Fair | Reduces risk of later tasks jumping ahead of waiting ones | Can reduce throughput; FIFO at internal synchronization point |
| Non-fair | Can improve throughput in some workloads | Allows barging, does not promise FIFO order |

**Exception:** untimed `tryAcquire()` can acquire a permit even when `fair=true` and threads are already waiting. If you need a non-waiting attempt that still respects fairness, the Javadoc suggests `tryAcquire(0, TimeUnit.SECONDS)` (which also checks interruption).

Fairness does not replace priority policies based on deadlines, customers, or workload classes; if request classes need different SLOs, use appropriate admission/queue policies.

## 8. Concurrency limit vs. rate limit

An 8-permit semaphore can allow well over 100 calls/second if each call finishes very quickly. It only guarantees **at most 8 active calls**, not a "100 calls/minute" quota.

| Limit type | Example | Right mechanism |
| --- | --- | --- |
| Concurrent in-flight | At most 8 running HTTP calls | `Semaphore(8)` |
| Time-window quota | At most 100 requests/minute | Rate limiter / token bucket |
| Physical connections | At most 16 database sessions | Connection pool |
| Total admitted load | At most 500 requests in the system | Admission control, bounded queue, deadlines |

Production systems may need **both a concurrency limit and a rate limit**; the two mechanisms do not replace each other.

Ideally, if each call holds a permit for 100 ms and 8 operations run concurrently, theoretical saturation throughput is roughly 80 operations/second, **not a guarantee**. Varying latency, timeouts, retries, overhead, and server capacity alter the real number.

## 9. Connection pools and `DataSource`

`javax.sql.DataSource` is the standard JDBC interface for obtaining a `java.sql.Connection`. A `DataSource` implementation may be:

- **Basic data source:** creates ordinary connections, **with no guarantee of pooling**.
- **Pooled data source:** works with a connection pool manager to borrow/return logical connection handles backed by a set of physical connections.
- A data source integrated with transaction management per configuration.

**The JDK does not automatically supply a managed general-purpose connection pool just because code uses the `DataSource` type.** You need an actual configured implementation/pool manager from a framework, application server, or library/driver. Java SE 27 provides the `DataSource`, `ConnectionPoolDataSource`, `PooledConnection`, and `Connection` contracts.

```text
Task A ----- getConnection() ---+
Task B ----- getConnection() ---+--> Pool [max=3] --> DB
Task C ----- getConnection() ---+
Task D ----- getConnection() ------> Wait/timeout per pool

Task B ----- connection.close() ---> Returns logical handle for reuse
```

Application code typically calls `DataSource.getConnection()` to receive a **Connection handle**. With a pooled implementation, `Connection.close()` returns the handle to the pool; the physical connection normally stays open for reuse. With an unpooled basic data source, `close()` may close the physical connection.

`PooledConnection` is an interface for the **pool/driver management layer**, not an object business code should borrow and manage directly.

### 9.1. A pool already acts as a semaphore for connections

If a pool has at most 16 connections and each task needs to borrow one connection, **at most 16 tasks** can hold connections from that pool simultaneously. The 17th task typically waits or times out per configuration.

Accordingly, Java 27 documentation emphasizes that **a connection pool itself already acts as a semaphore**. Do not add a `Semaphore(16)` in front of `dataSource.getConnection()` by default: doing so usually creates two layers of queuing/timeouts without adding database protection.

## 10. Always return connections with `try-with-resources`

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Optional;
import javax.sql.DataSource;

record Customer(long id, String name) {}

static Optional<Customer> findCustomer(
        DataSource dataSource, long customerId) throws SQLException {

    String sql = "SELECT name FROM customers WHERE id = ?";

    try (Connection connection = dataSource.getConnection();
         PreparedStatement statement =
                 connection.prepareStatement(sql)) {

        statement.setLong(1, customerId);
        try (ResultSet results = statement.executeQuery()) {
            if (results.next()) {
                return Optional.of(
                        new Customer(customerId, results.getString(1)));
            }
            return Optional.empty();
        }
    }
}
```

The example assumes a `customers(id, name)` table and a configured `DataSource`, so it is **not a standalone program** without a database/driver.

Workflow: borrow a connection only when truly needed, use a parameterized `PreparedStatement` instead of concatenating SQL from input, read the `ResultSet` in a narrow scope, and use `try-with-resources` so resources close in the proper order even on `return` or exceptions. With a pooled implementation, `Connection.close()` **returns the handle** so other requests can borrow it.

### 10.1. Keep connection scope as short as possible — while preserving correct transactions

Anti-pattern when a single DB transaction is not required:

```java
try (Connection connection = dataSource.getConnection()) {
    Customer customer = readCustomer(connection, customerId);
    String quote = callPartnerApi(customer); // Long network wait!
    persistQuote(connection, quote);
}
```

If calling the partner does not need to sit inside an open DB transaction, split it:

```java
Customer customer = readCustomerInShortConnection(dataSource, customerId);
String quote = callPartnerApi(customer);
writeQuoteInShortConnection(dataSource, quote);
```

This is illustrative; the methods must be implemented in a real system. **Do not split transactions mechanically:** if business logic requires consistency, design proper transaction boundaries, isolation, commits, and rollbacks; never assume `Connection.close()` automatically replaces rollback for an incomplete transaction.

### 10.2. Do not share one `Connection` across multiple virtual threads

Never store a `Connection` in a static field for concurrent requests to call simultaneously. Connections hold session/transaction state, and many drivers do not guarantee thread-safe concurrent operations on the same handle. Let each task borrow a connection from the pool and return it when finished. Do not create a `ThreadLocal<Connection>` per virtual thread — virtual threads are not pooled/reused across requests, so doing so only risks holding resources open longer.

## 11. When does a semaphore complement a connection pool?

**Usually unnecessary** if the sole goal is "no more than 16 tasks holding database connections at once" and the pool already caps at 16. Add a semaphore only when protecting a **different constraint**:

| Situation | Which approach to pick? |
| --- | --- |
| Pool capped at 16 connections, only need to cap borrowed connections | **Use the pool**, do not add a matching semaphore |
| Payment API capped at 8 concurrent requests, no corresponding pool | Use a **dedicated semaphore** around the HTTP call |
| Special report query allows only 3 heavy tasks even though pool has 16 connections | Can use a **semaphore of 3** for that heavy query type |
| Multiple replicas access the same database | Sum **total pool sizes**; a local semaphore is not global |
| Need a quota of 100 requests/minute | Use a **rate limiter**, not just a semaphore |

Example of a heavy-report group:

```java
static void generateHeavyReport(
        Semaphore heavyReportLimit, DataSource dataSource)
        throws InterruptedException, SQLException {

    heavyReportLimit.acquire();
    try {
        try (Connection connection = dataSource.getConnection()) {
            runHeavyQuery(connection);
        }
    } finally {
        heavyReportLimit.release();
    }
}
```

`runHeavyQuery` is a hypothetical method. Here, the semaphore protects the **heavy-query budget**, while the pool protects the **connection budget**. However, if the pool runs out of connections, the three report permits may be held by tasks **merely waiting on the pool**. Measure wait times at both layers, use timeouts if needed, and consider reordering admission if it causes bottlenecks.

If one code path holds resource `A` and waits for `B`, while another holds `B` and waits for `A`, the system risks **deadlock**. Prefer not holding multiple resources at once; when unavoidable, define a consistent acquisition order and appropriate deadlines.

### 11.1. A local semaphore does not limit the whole cluster

A `new Semaphore(8)` inside each instance only limits **8 concurrent calls from that instance**. With 4 instances running, the system can send up to **32 concurrent calls** to the same downstream (excluding other applications).

If a partner enforces an **account-wide** limit of 8 calls, a local semaphore per replica is **not enough**. You need global/distributed coordination, or static/dynamic budget allocation across replicas plus upstream controls. Do not confuse a JVM-local limit with a system-wide quota.

## 12. Sizing a connection pool: by database capacity, not virtual thread count

There is no formula saying "every virtual thread needs a connection" or "pool size should equal core count." Pool size depends on:

- Database session/connection limits, including other shared services.
- Number of application instances/replicas and pools per instance.
- Actual **connection hold time**, including queries, transactions, and lock waits; avoid including external HTTP waits unless necessary.
- Query duration, DB I/O/CPU, index health, locking, and transaction scopes.
- Peak load, connection-borrow SLOs, and DB protection thresholds.

Hypothetical example:

```text
4 application instances
  each instance has a max pool of 8 connections
             |
             v
 4 x 8 = up to 32 connections
         from those pools
```

You cannot assume 32 is safe if the DB also needs connections for operations, migrations, background worker jobs, and other services. `max pool size` is a **configured ceiling**, not a guarantee that the exact physical count is always available.

### 12.1. Little's Law is a measurement guide, not a single configuration formula

In steady state, the average concurrency of a stage is approximately:

\[
L = \lambda W
\]

Where `L` is the average concurrent operations, `λ` is throughput (operations/second), and `W` is average time spent in the stage (seconds).

Suppose an application completes 100 queries/second, each **holding a connection** for 0.05 seconds on average. Average busy connections for that stage is roughly `100 × 0.05 = 5`. This is **not** advice to set pool size to exactly 5: account for peaks, latency distributions, long transactions, variance, DB capacity, and safety margins.

Do not include **pool wait time** in `W` for the *connection-holding* stage and work backward to required connections; measure **borrow wait** and **hold time** separately.

### 12.2. Different timeouts are not the same

A connection pool/driver may configure:

1. **Borrow/acquisition timeout:** waiting for an available connection from the pool.
2. **Connect/login timeout:** establishing a physical connection to the database.
3. **Query timeout:** query execution duration (e.g., `Statement.setQueryTimeout(...)`, with exact mechanics depending on driver/DB).
4. **Transaction timeout/deadline:** if supported by the transaction manager.

`DataSource.setLoginTimeout(...)` is **not** a universal standard forcing every connection pool to apply it to connection-borrow waits. Check the documentation of your actual implementation.

## 13. Do virtual threads make the database faster?

Virtual threads help an application sustain many **waiting tasks** without dedicating a platform thread for the entire wait; `Semaphore.acquire()` is a blocking synchronization point well suited to this model.

However:

1. A 16-connection pool still grants at most 16 concurrent connections from that pool.
2. Slow queries or an overloaded DB do not run faster merely because the caller is a virtual thread.
3. An API accepting only 8 in-flight calls still needs protection even if the app has 100,000 virtual threads.
4. Scalability of JDBC operations also depends on the **driver, native code, I/O path**, and how blocking is implemented.

**Do not assume every JDBC call unmounts a virtual thread identically.** Benchmark and observe your real driver and database stack, measuring throughput, CPU, pool waits, and signs of pinning when in doubt.

In Java 27, using `synchronized` also no longer suffers from all the pinning limitations of early virtual-thread releases: monitor support was improved in Java 24. So do not mechanically apply the old advice "every blocking operation inside `synchronized` pins the carrier." Native/foreign calls and special cases still warrant inspection, yet **that is no reason to discard semaphores or connection pools**.

## 14. Retries, circuit breakers, quotas, and backpressure are separate concerns

A Semaphore protects **concurrent** calls; it does not automatically:

- Cap total **retries** sent downstream.
- Immediately cancel every task past its deadline.
- Cap total queued tasks.
- Open a circuit breaker when an external service fails systematically.
- Enforce requests/minute.
- Guarantee transactions are not executed twice.

A controlled processing pipeline might include:

```text
Request deadline and admission limit
                  |
                  v
        Check circuit state
                  |
                  v
      Try acquire with timeout
                  |
                  v
     Call downstream with I/O timeout
                  |
                  v
      Release permit in finally
                  |
                  v
       Handle result / failure
```

Step ordering varies by architecture, yet every retry attempt **consumes** downstream capacity. Avoid holding a permit across backoff sleeps while not using the resource; never retry indefinitely. For payment APIs or operations with side effects, use **idempotency keys** or proper status verification — semaphores do not prevent duplicate transactions.

## 15. Measurement: distinguishing pool, permit, and downstream bottlenecks

| Metric | Meaning | Signs to investigate |
| --- | --- | --- |
| Semaphore permits in use | Calls inside protected region | Sustained at ceiling |
| Semaphore wait duration | How long waiting for a permit takes | Rising p95/p99 or many timeouts |
| Acquire rejected/timed out | Failed to enter before deadline | Overload or misconfigured limit |
| Pool active connections | Connections currently borrowed | Sustained near max; overly long transaction scopes |
| Pool idle connections | Connections ready to borrow | Near 0 while waits climb |
| Pool acquisition wait | Waiting to borrow a connection | Pool bottleneck or high connection hold time |
| Pool acquisition timeout | Failed to borrow connection in time | Over capacity or connection leak |
| Downstream latency/errors | How DB/API responds | Real root cause may lie downstream |
| Total in-flight/queued tasks | Volume of live tasks | Backlog growing unboundedly despite unchanged limits |

`availablePermits()` and `getQueueLength()` only describe state at the moment of reading or **estimates** under concurrency. Do not rely on a single read to make coordination decisions requiring strict precision; prefer time-series metrics, latency histograms, and error counts.

If pool active equals max, pool wait rises, and DB query latency also climbs, **increasing max pool size may overload the DB further**. Inspect slow queries, locks, transaction scope, leaks, and combined pool budgets across replicas before changing settings.

When logging, do not expose connection strings containing credentials, personal data in SQL parameters, or payment HTTP bodies. Measure durations and aggregate statuses without leaking sensitive data.

## 16. Complete example: 12 virtual threads, at most 3 concurrent operations

Create file `Demo.java` below. The example uses only standard Java 27 APIs without requiring a database or external libraries. `Thread.sleep(...)` **simulates I/O latency** rather than sending real HTTP requests.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

public class Demo {
    private static final int LIMIT = 3;

    private static String simulatedExternalCall(
            int id,
            Semaphore gate,
            AtomicInteger active,
            AtomicInteger peak) throws InterruptedException {

        if (!gate.tryAcquire(5, TimeUnit.SECONDS)) {
            return "busy-" + id;
        }

        try {
            int inFlight = active.incrementAndGet();
            try {
                peak.accumulateAndGet(inFlight, Math::max);
                Thread.sleep(80); // Simulate blocking I/O.
                return "ok-" + id;
            } finally {
                active.decrementAndGet();
            }
        } finally {
            gate.release();
        }
    }

    public static void main(String[] args)
            throws InterruptedException, ExecutionException {

        Semaphore gate = new Semaphore(LIMIT, true);
        AtomicInteger active = new AtomicInteger();
        AtomicInteger peak = new AtomicInteger();

        try (ExecutorService executor =
                Executors.newVirtualThreadPerTaskExecutor()) {

            List<Future<String>> futures = new ArrayList<>();

            for (int i = 1; i <= 12; i++) {
                final int id = i;
                futures.add(executor.submit(() ->
                        simulatedExternalCall(id, gate, active, peak)));
            }

            // Collect results in submission order, without assuming virtual
            // thread execution or completion order.
            for (Future<String> future : futures) {
                System.out.println(future.get());
            }
        }

        System.out.println("peak in-flight = " + peak.get());
        System.out.println("final active = " + active.get());
        System.out.println("permits available = "
                + gate.availablePermits());

        if (peak.get() > LIMIT || active.get() != 0
                || gate.availablePermits() != LIMIT) {
            throw new AssertionError("Permit accounting failed");
        }
    }
}
```

Compile and run:

```shell
javac Demo.java
java Demo
```

A typical run:

```text
ok-1
ok-2
ok-3
ok-4
ok-5
ok-6
ok-7
ok-8
ok-9
ok-10
ok-11
ok-12
peak in-flight = 3
final active = 0
permits available = 3
```

`peak in-flight` may be **less than 3** depending on the scheduler; the invariant to verify is that **it never exceeds 3**. In an unusually slow environment, `tryAcquire(5, SECONDS)` can expire and a `busy-...` line may appear. Tasks do not necessarily **complete** in ID order; output appears in ID order because the loop calls `Future.get()` in submission order.

Technical points:

1. There are **12 tasks**; the executor creates a separate virtual thread for each task; **there is no pool of 3 virtual threads**.
2. `Semaphore(3, true)` admits at most **3 simulated calls** into the protected section concurrently.
3. `tryAcquire` bounds wait time and supports interruption.
4. `active` increments **after acquiring the permit**, and decrements and releases inside `finally` blocks, even if `Thread.sleep` is interrupted.
5. `AtomicInteger` safely observes in-flight counts across threads; it does not replace the semaphore.
6. `ExecutorService` uses `try-with-resources`; `close()` waits for submitted tasks to finish per contract.
7. `Future.get()` lets the caller observe task failures via `ExecutionException` instead of silently ignoring failures.

In a real application, replace `Thread.sleep` with I/O that has timeouts and choose `LIMIT` based on downstream capacity rather than treating 3 as a default setting.

## 17. Common implementation mistakes

| Practice | Problem | Better approach |
| --- | --- | --- |
| Using a fixed thread pool of size 8 to cap a virtual-thread workload | Pooling virtual threads is discouraged; wrongly constrains all tasks | Virtual thread per task + `Semaphore(8)` at the resource boundary |
| Having 100,000 virtual threads waiting in `acquire()` for 8 permits | Limits only active calls, backlog remains huge | Admission control, timeouts, bounded queues |
| Releasing in `finally` even when `acquire` failed | Extra release pushes permits above limit | Enter `try/finally` only after successful acquire |
| Forgetting to release when an HTTP call throws an exception | Permit leak, later tasks wait forever | Use `finally` for every exit path |
| `acquireUninterruptibly()` for requests with deadlines | Cancellation struggles to stop permit waiting | `acquire()`/`tryAcquire(timeout, unit)` |
| Assuming `fair=true` means `tryAcquire()` is always FIFO | Untimed `tryAcquire()` allows barging | Use the timed variant when fairness is needed |
| Using a semaphore to enforce a 100 req/min quota | Concurrency is not rate | Independent rate limiter |
| Using `DataSource` thinking the JDK enables pooling automatically | Basic DataSource has no pool | Configure a pooled implementation |
| Adding a 16-permit semaphore in front of a pool already capped at 16 connections | Duplicate throttling creating an extra queue layer | Let the pool limit connections itself |
| Forgetting `Connection.close()` thinking the pool reclaims it automatically | Logical connection leak | `try-with-resources` on every borrow |
| Holding a connection across multi-second HTTP calls | Occupies DB slot unnecessarily | Narrow connection/transaction scope |
| Sharing a `Connection` across virtual threads | Session state and thread safety are hard to control | Borrow/return connection per task |
| Increasing pool size to match virtual thread count | Can overload the database | Size according to DB capacity and connection hold time |
| Forgetting to account for multiple replicas | Exceeds total database connection budget | Sum limits across the whole system |
| Treating `setLoginTimeout` as every pool's borrow timeout | Configuration varies by implementation | Consult pool and driver documentation |
| Holding a permit over code that does not use the external resource | Lowers throughput | Scope the permit tightly around the I/O call |
| Acquiring multiple resources in inconsistent orders | Can deadlock | Minimize simultaneous holds, enforce consistent order |
| Retrying infinitely when downstream fails | Amplifies load and side effects | Deadlines, retry budgets, backoff, idempotency |
| Believing every JDBC call on a virtual thread is non-blocking | Behavior depends on driver and runtime path | Load test and profile the real stack |
| Monitoring only CPU while ignoring wait time | Hard to spot pool/semaphore bottlenecks | Measure permit wait, pool borrow, timeouts, and latency |

## 18. Production checklist

1. **What resource is being limited?** Concurrent calls, connections, quota/minute, or waiting task count?
2. **Where is the limit already enforced?** Pool, client, ingress, or is a new semaphore needed?
3. **Are you pooling virtual threads instead of placing limits at the resource boundary?**
4. **Does every successful acquire have exactly one release?** Check exceptions, interruption, and timeouts.
5. **Does the semaphore wrap only the I/O section?** Do not hold it across unrelated work.
6. **Is there a permit-wait timeout?** Does every request have an explicit deadline?
7. **Does downstream I/O have its own timeout?** Permit wait and socket/query are two separate stages.
8. **Is the total queue controlled?** Virtual threads do not provide infinite memory.
9. **Is cancellation propagated properly?** Do not swallow interrupt signals.
10. **Is fairness truly needed?** If so, do you understand `tryAcquire()` semantics?
11. **Is the pool properly configured?** Max size, borrow timeout, lifetime, validation, replica count.
12. **Does JDBC code use `try-with-resources`?** Including throw and return paths.
13. **Are connection/transaction scopes too long?** Avoid holding them while calling other resources.
14. **Can multiple resource limits cause deadlocks?** Define acquisition order or separate phases.
15. **Are rate limiters/circuit breakers needed beyond concurrency limits?** Do not conflate them.
16. **Do metrics separate wait time from execution time?** Monitor p95/p99, error rates, pool waits.
17. **Load tested with real driver, DB, and pool?** Do not extrapolate performance from `Thread.sleep`.
18. **Tested overload and recovery?** When resources are unavailable, the system rejects/backs off cleanly.

## 19. Summary

Virtual threads make **waiting tasks** cheaper, yet databases and external APIs **do not have infinite capacity**. In Java 27, choose **`Semaphore`** when you need to cap concurrent operations against a resource not already throttled at that layer. Place `acquire` at the right boundary, **release only after a successful acquire**, guard with `try/finally`, and account for timeouts/cancellation.

For databases, **a connection pool already limits borrowed connections**. Applications borrow logical connections through a genuinely configured pooled `DataSource`, return them with `try-with-resources`, and keep transaction/connection scopes as short as business correctness allows. **Do not automatically stack an identical semaphore on top** unless there is a distinct protection policy.

The key when deploying is distinguishing **concurrency, rate, connection capacity, and queue capacity**; budgeting across the whole system, setting deadlines, and monitoring real bottlenecks. Then virtual threads scale I/O tasks without sacrificing safety for external resources.

## References

- [Virtual Threads — Java SE 27 Core Libraries](https://docs.oracle.com/en/java/javase/27/core/virtual-threads.html) — do not pool virtual threads, use semaphores to limit concurrency and connection pools to throttle connections.
- [Semaphore (Java SE 27 API)](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/Semaphore.html) — permits, `acquire`/`release`, fairness, timed `tryAcquire`.
- [Executors (Java SE 27 API)](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/Executors.html) — `newVirtualThreadPerTaskExecutor()`.
- [ExecutorService (Java SE 27 API)](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/ExecutorService.html) — `submit`, shutdown, and `close()`.
- [Future (Java SE 27 API)](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/Future.html) — `get()`, `cancel(true)`, and task errors.
- [DataSource (Java SE 27 API)](https://docs.oracle.com/en/java/javase/27/docs/api/java.sql/javax/sql/DataSource.html) — basic/pooling, `getConnection()`.
- [PooledConnection (Java SE 27 API)](https://docs.oracle.com/en/java/javase/27/docs/api/java.sql/javax/sql/PooledConnection.html) — logical handles and physical connections in pools.
- [Connection (Java SE 27 API)](https://docs.oracle.com/en/java/javase/27/docs/api/java.sql/java/sql/Connection.html) — sessions, transactions, `close()`, `AutoCloseable`.
- [PreparedStatement (Java SE 27 API)](https://docs.oracle.com/en/java/javase/27/docs/api/java.sql/java/sql/PreparedStatement.html) — parameterizing JDBC queries.
- [AtomicInteger (Java SE 27 API)](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/atomic/AtomicInteger.html) — concurrent counter used in the example.
