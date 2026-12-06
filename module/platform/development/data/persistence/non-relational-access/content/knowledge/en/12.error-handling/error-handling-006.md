# Bounded Retries, Exponential Backoff, and Random Jitter

A Java API calls MongoDB to fetch a customer profile just as a node steps down. The request may fail for a few hundred milliseconds and succeed if retried. Conversely, if a thousand instances immediately retry in unison, they can overwhelm a cluster right as it recovers. Worse still: Java sends Redis **INCR** to increment a counter, the server executes it, and the response is lost. If the service retries unconditionally, the counter increments twice.

Therefore, **retries are never just a catch-and-repeat loop**. A sound mechanism must answer all of these together: *is the error transient; is repeating the operation safe; how many attempts and how much time remain; how long should we wait; are other clients retrying simultaneously; and how do we tell whether the initial write already occurred?*

This lesson belongs to the **Error Handling** chapter of the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module. It applies to Java applications accessing document (MongoDB), key-value (Redis), wide-column (Cassandra), and graph (Neo4j) NoSQL stores, connecting drivers, transactions, consistency, scaling, and multi-instance fault handling.

After this lesson, you will be able to:

- Classify errors into **should retry**, **must not retry**, and **unknown whether write executed**.
- Design **maximum attempts**, **overall deadline**, **per-attempt timeout**, **exponential backoff**, and **jitter**.
- Write a clean, bounded Java retry executor that respects interruption.
- Avoid stacking duplicate retries atop MongoDB, Lettuce/Jedis, Cassandra Java Driver, and Neo4j Java Driver mechanisms.
- Choose idempotency/reconciliation strategies for writes that are unsafe to repeat blindly.
- Test retries under failover, timeouts, and concurrent load—not just a "succeeds on second mock call" unit test.

## 1. When Do Retries Help and When Do They Harm?

**Retrying** means re-executing work after a previous attempt failed or produced an unacceptable result. It helps when the cause is **transient**—such as a freshly closed socket, a temporarily unavailable node, or a read timeout during a topology change.

Retries cannot fix permanent faults like missing permissions, invalid query syntax, nonexistent schemas, or bad input. They can also harm an overloaded system, inflate tail latency, and duplicate side effects.

| Situation | Reasonable to Retry Immediately? | Reason |
| --- | --- | --- |
| MongoDB read disconnects during cluster failover | Possible, with bounded attempts and timeout | A new read can hit a healthy node |
| Redis times out on **GET** | Possible, if stale data rules allow and deadline permits | GET performs no write, though values may change between reads |
| Redis times out on **INCR** | **Do not retry blindly** | Server may have incremented; re-running can double-count |
| Cassandra CQL syntax or bind-type error | No | The same broken query fails identically next time |
| Cassandra LWT returns **wasApplied = false** | Never treat as transient network error | Unmet condition is a **business outcome**; re-read/decide |
| Neo4j managed transaction hits eligible transient error | Driver retries per its API | Avoid wrapping with uncontrolled service-level retries |
| Any engine returns authentication failure | No | Fix credentials, permissions, or config |
| Overloaded cluster with every instance retrying | Only with spacing, jitter, and global budget | Uncontrolled retries trigger a **retry storm** |

An operation can be **safe to retry** even without identical responses across attempts. Retrying a list read while concurrent writes happen can return different items without causing duplicate writes. Yet if an API requires a consistent snapshot, retrying outside a transaction boundary alters semantics; never permit retries blindly just because an operation is a read.

## 2. Three Gates Before Every Retry Attempt

Evaluate three gates:

1. **Is the error recoverable via retry?** Decide from exceptions, results, driver error labels, and system state—never "retry every Exception."
2. **Is repeating the operation business-safe?** Check idempotency, unique keys, transactions, and whether an initial write outcome is unknown.
3. **Is budget remaining?** Attempt count is within limits, the overall deadline hasn't expired, and room remains for backoff plus a meaningful database call.

~~~mermaid
flowchart TD
    A["NoSQL operation fails or outcome unclear"] --> B{"Recoverable error type?"}
    B -- "No" --> F["Stop; return classified error"]
    B -- "Yes" --> C{"Business-safe to retry?"}
    C -- "No / unknown outcome" --> R["Reconcile by operationId or handle separately"]
    C -- "Yes" --> D{"Attempts and deadline remain?"}
    D -- "No" --> F
    D -- "Yes" --> E["Compute capped backoff + jitter"]
    E --> W["Wait boundedly and honor cancellation"]
    W --> T["Execute next attempt"]
    T --> A
~~~

**Not all write failures can be classified from the exception name alone.** When a connection drops while awaiting a reply, the caller may not know whether the command reached the server or committed. In that case, **unknown outcome** needs its own branch—especially for money, quotas, inventory, and external side effects.

## 3. Bounded Attempts: `maxAttempts` Differs from `maxRetries`

Conventions used in this lesson:

- **maxAttempts = 4**: at most **4 executions** total—1 initial attempt plus at most **3 retries**.
- **maxRetries = 3**: at most **3 retries after the initial attempt**; equivalent to `maxAttempts = 4`.
- In metrics, **attemptNumber** starts at 1; **retryCount** starts at 0 and increments only when preparing to retry.

Confusing the two adds an unexpected extra database call. A retry policy should state clear names, counting rules, and bounds:

| Parameter | Example | Meaning |
| --- | --- | --- |
| **maxAttempts** | 4 | Including the first call, at most four invocations |
| **initialBackoff** | 100 ms | Base delay after the first failure |
| **maxBackoff** | 1,600 ms | Per-wait upper cap |
| **overallDeadline** | 3 seconds | Total time budget from start until completion/abort |
| **perAttemptTimeout** | 700 ms | Single DB wait limit via driver/API timeout |
| **retryableFailure** | Classified error set | Only recoverable and safe errors trigger retries |
| **operationId** | Stable request ID | Enables reconciliation/deduplication on uncertain writes |

These numbers are **illustrative**, not universal defaults across workloads. A cache lookup may use few attempts and a tight deadline; background batch jobs may wait longer while staying within bounds so workers aren't starved.

**Attempt limits alone are insufficient** if a single attempt hangs forever. Configure client/driver timeouts alongside the overall business deadline. Conversely, a total deadline without an attempt limit can fire rapid-fire failing queries within that window.

## 4. Exponential Backoff: Growing Delays Instead of Hammering

**Exponential backoff** increases wait time after each failure, typically doubling until hitting a cap:

\[
d_k = \min(d_{\max},\; d_0 \cdot 2^{k-1})
\]

Where:

- \(d_0\): base wait duration after the first failure.
- \(k\): **retry** index starting at 1, not the initial attempt index.
- \(d_{\max}\): maximum wait duration per retry.
- \(d_k\): backoff cap for retry \(k\).

With **initialBackoff = 100 ms** and **maxBackoff = 1,600 ms**, caps follow 100, 200, 400, 800, 1,600, 1,600… ms. Always apply a cap to prevent unbounded exponential growth and integer overflow.

| Failed Attempt | Next Retry | Exponential Cap | Fixed Wait Without Jitter |
| --- | --- | --- | --- |
| 1 | Retry 1 / attempt 2 | 100 ms | 100 ms |
| 2 | Retry 2 / attempt 3 | 200 ms | 200 ms |
| 3 | Retry 3 / attempt 4 | 400 ms | 400 ms |
| 4 | Retry 4 / attempt 5 | 800 ms | 800 ms |
| 5 | Retry 5 / attempt 6 | 1,600 ms | 1,600 ms |
| 6 | Retry 6 / attempt 7 | 1,600 ms | 1,600 ms |

Under **maxAttempts = 4**, the app uses only the first three wait windows: before attempts 2, 3, and 4. Later rows show how the cap flattens, **not** a recommendation to run seven attempts.

Backoff eases pressure on struggling dependencies, yet **deterministic exponential backoff alone fails** when many clients start failing at once.

## 5. Jitter: Why Random Delay Is Needed

Suppose 1,000 instances time out together at 10:00:00. If every one waits exactly 100 ms, all 1,000 retry together at 10:00:00.100, then wait 200 ms and slam the server again. That is **retry synchronization / thundering herd**.

**Jitter** adds randomness to retry schedules to spread load across time. It never fixes a broken query; its purpose is smoothing peak load and breaking client lockstep.

### 5.1. Full Jitter

Given cap \(d_k\):

\[
\mathrm{wait}_k \sim U(0,\;d_k)
\]

Pick uniformly between 0 and that retry's cap. For a 400 ms cap, one request might wait 37 ms and another 302 ms. **Full jitter** is popular for simplicity and strong dispersion; as a trade-off, some waits land near 0.

### 5.2. Equal Jitter

\[
\mathrm{wait}_k = \frac{d_k}{2} + U(0,\; d_k/2)
\]

Always waits at least half the cap plus a random offset. This prevents near-zero waits while changing latency and dispersion characteristics compared to full jitter.

### 5.3. Decorrelated Jitter

A variant feeding the prior wait into the next window:

\[
\mathrm{wait}_{k} =
\min(d_{\max},\;U(d_0,\;3\cdot \mathrm{wait}_{k-1}))
\]

With proper initialization and bounds, waits vary dynamically rather than following a fixed step curve. This is **a distinct algorithm** needing its own initialization, bounds, and testing; avoid mixing formulas across services if you want consistent observability and operations.

| Strategy | How Wait Is Computed | Characteristics |
| --- | --- | --- |
| No jitter | Fixed 100, 200, 400… ms | Easily synchronizes into retry storms |
| Full jitter | Uniform from 0 to growing cap | Strong dispersion; occasional very short waits |
| Equal jitter | At least half the cap + random remainder | Blocks instant retries better; tends toward longer average waits |
| Decorrelated jitter | Random based on previous wait, capped | Flexible spread; requires tracking prior wait and bounds |

**Randomness does not replace hard limits.** Even if jitter draws 0 ms, every request must still obey **maxAttempts**, **overallDeadline**, and concurrency limits. When a server sends **`Retry-After`** or an equivalent backoff hint, respect it against clocks and deadlines rather than overriding it with a tiny random sleep.

## 6. Overall Deadlines and Per-Attempt Timeouts Must Align

Suppose an HTTP request has a **3-second deadline**, while the library sets **requestTimeout = 2 seconds** per call. Four attempts far exceed 3 seconds even though no single call exceeded 2 seconds. Overhead also includes pool waits, DNS, TLS, server selection, backoff, decoding, and response serialization.

~~~mermaid
gantt
    title Request with Finite Overall Deadline (Illustrative)
    dateFormat X
    axisFormat %L
    section Attempt
    Attempt 1 (fails)       :a1, 0, 600
    Backoff + jitter 1      :b1, 600, 700
    Attempt 2 (fails)       :a2, 700, 1400
    Backoff + jitter 2      :b2, 1400, 1580
    Attempt 3 (succeeds)    :a3, 1580, 2180
    section Deadline
    Total budget            :d1, 0, 3000
~~~

This diagram illustrates relative intervals, not production logs. A retry mechanism should measure **remaining time on a monotonic clock** and use it to:

1. Decide whether enough budget remains to sleep before retrying.
2. Bound the next attempt's timeout (where the driver API supports per-call timeouts).
3. Abort retries before exceeding the HTTP/job deadline.
4. Return a meaningful error on expiry rather than firing doomed requests.

**Note:** a Java-side timer does not prove a command was canceled on the server. When a write times out, the server may still execute or have committed; handle unknown outcomes explicitly. In async/reactive stacks, propagate cancellation downstream, release connections, and follow driver contracts.

## 7. Pure Java Example: Bounded Retry with Full Jitter

The following Java code shows a **synchronous** retry executor. It bounds attempts, tracks elapsed time via **`System.nanoTime()`**, computes capped exponential backoff, and applies full jitter. Data access code must still configure **per-DB-operation timeouts**; this helper **cannot preempt a hung blocking call**.

~~~java
import java.time.Duration;
import java.util.Objects;
import java.util.concurrent.Callable;
import java.util.concurrent.ThreadLocalRandom;
import java.util.concurrent.TimeUnit;
import java.util.function.Predicate;

public final class BoundedRetry {
    private BoundedRetry() {}

    public record Policy(
            int maxAttempts,
            Duration initialBackoff,
            Duration maxBackoff,
            Duration totalBudget) {

        public Policy {
            if (maxAttempts < 1) {
                throw new IllegalArgumentException("maxAttempts < 1");
            }
            Objects.requireNonNull(initialBackoff);
            Objects.requireNonNull(maxBackoff);
            Objects.requireNonNull(totalBudget);
            if (initialBackoff.isZero()
                    || initialBackoff.isNegative()
                    || maxBackoff.compareTo(initialBackoff) < 0
                    || totalBudget.isZero()
                    || totalBudget.isNegative()) {
                throw new IllegalArgumentException(
                    "Durations must be positive with valid cap");
            }
            // Example policy caps durations so toNanos and + 1 below cannot overflow.
            if (maxBackoff.compareTo(Duration.ofMinutes(1)) > 0
                    || totalBudget.compareTo(Duration.ofMinutes(5)) > 0) {
                throw new IllegalArgumentException(
                    "Exceeds example implementation bounds");
            }
        }
    }

    public static <T> T call(
            Callable<T> operation,
            Predicate<Exception> retryable,
            Policy policy) throws Exception {

        Objects.requireNonNull(operation);
        Objects.requireNonNull(retryable);
        Objects.requireNonNull(policy);

        final long started = System.nanoTime();
        final long totalNanos = policy.totalBudget().toNanos();
        Exception lastFailure = null;

        for (int attempt = 1; attempt <= policy.maxAttempts(); attempt++) {
            // Do not start another attempt once budget is exhausted.
            // Blocking operations still require their own driver timeouts.
            if (attempt > 1
                    && System.nanoTime() - started >= totalNanos) {
                throw lastFailure;
            }
            try {
                return operation.call();
            } catch (Exception failure) {
                lastFailure = failure;
                if (!retryable.test(failure)
                        || attempt == policy.maxAttempts()) {
                    throw failure;
                }

                long elapsed = System.nanoTime() - started;
                long remaining = totalNanos - elapsed;
                if (remaining <= 0) {
                    throw failure;
                }

                long capNanos = backoffCapNanos(
                    attempt,
                    policy.initialBackoff().toNanos(),
                    policy.maxBackoff().toNanos()
                );

                // Full jitter: [0, cap] nanoseconds.
                long randomWait =
                    ThreadLocalRandom.current().nextLong(capNanos + 1);
                if (randomWait >= remaining) {
                    throw failure; // No budget would remain after sleeping.
                }

                try {
                    TimeUnit.NANOSECONDS.sleep(randomWait);
                } catch (InterruptedException interrupted) {
                    Thread.currentThread().interrupt();
                    throw interrupted;
                }
            }
        }
        throw new IllegalStateException("Unreachable");
    }

    private static long backoffCapNanos(
            int failedAttempt,
            long initial,
            long maximum) {

        long cap = initial;
        for (int i = 1; i < failedAttempt; i++) {
            if (cap >= maximum / 2) {
                return maximum;
            }
            cap *= 2;
        }
        return Math.min(cap, maximum);
    }
}
~~~

Understand the **limitations of this example**:

- `maxAttempts` includes the initial call. After the final attempt fails, the executor **never sleeps again**.
- The **`retryable`** predicate must return true only when **the failure is recoverable and the operation is safe to repeat**. Never pass `e -> true`.
- **`System.nanoTime()`** measures elapsed process duration; never persist it as a wall-clock database timestamp.
- If an operation blocks for 10 seconds against a 3-second `totalBudget`, the executor cannot preempt the blocking call. Configure **driver request/command timeouts** smaller than remaining budget or use cancellable APIs.
- Sleeping occupies blocking threads; in async/reactive stacks, use non-blocking timers/schedulers—never `Thread.sleep()` on an event loop.
- If interrupted while waiting, preserve the interrupt flag and stop; never swallow `InterruptedException` to keep retrying.
- In production, inject randomness, clock/sleeper, logging, and metrics for deterministic testing and observability.

### 7.1. Retrying an Idempotent Read

Application example using an injected **`MongoCollection`** (assuming read-only semantics and properly configured timeouts):

~~~java
import com.mongodb.MongoSocketException;
import com.mongodb.client.MongoCollection;
import org.bson.Document;
import java.time.Duration;

import static com.mongodb.client.model.Filters.eq;

BoundedRetry.Policy policy = new BoundedRetry.Policy(
    3, Duration.ofMillis(100),
    Duration.ofMillis(800), Duration.ofSeconds(2)
);

Document customer = BoundedRetry.call(
    () -> customers.find(eq("_id", "customer-42")).first(),
    error -> error instanceof MongoSocketException,
    policy
);
~~~

**`customers`** is an existing `MongoCollection<Document>`. This illustrates a narrow retry predicate for certain socket failures on a **read operation**; real applications must inspect specific error types, driver state, node failover behavior, timeouts, and built-in driver retries. **`MongoSocketException`** alone does not justify retrying **write operations**, since the server may already have executed the write.

Each retry issues a fresh query and may observe updated data from concurrent writers. When business logic needs snapshot/transaction consistency, retry at the **transaction boundary** rather than re-running a standalone query outside that context.

## 8. Idempotency Determines Whether Retrying a Write Is Safe

An **idempotent** operation produces the same effect across multiple invocations with the same input. Still, distinguish **single-statement idempotency** from **end-to-end business idempotency**.

| Operation | Repeatable Without Extra Side Effects? | Pitfalls |
| --- | --- | --- |
| **GET by ID** | Usually yes, zero write effect | Data may change between reads |
| **SET status = "PAID" by same ID** | Often for a single field unless overwriting newer state | Can mask concurrent updates; evaluate versions/conditions |
| **MongoDB $inc(counter, 1)** | No | Timeout + retry can increment twice |
| **Redis INCR(key)** | No | Lost reply does not mean unexecuted |
| **Cassandra UPDATE status = ?** | Usually value-idempotent for simple targets | Must weigh timestamps/writetime, races, and consistency |
| **Cassandra counter increment** | No | Counters carry special semantics; blind retry is dangerous |
| **Neo4j MERGE on ID with unique constraint** | Supports stable create-if-absent | Callback might hold increments or external side effects |
| **Create event with fresh UUID per attempt** | No | Each attempt generates a new ID and extra event |
| **Create-if-absent with stable operationId** | Can be designed idempotent | Requires atomic constraint/conditional write and handling existing records |

An **order creation** request can carry a fixed **`idempotencyKey`**. Within the primary source transaction, the service atomically checks and records `operationId` alongside the business outcome so later attempts replay the stored result. Unprotected `read("key absent") -> insert` across concurrent requests **is not enough** without unique constraints or conditional writes.

### 8.1. Timeout After Server Already Wrote

~~~mermaid
sequenceDiagram
    participant A as Java Service
    participant D as Driver
    participant S as DB Server
    A->>D: Write with operationId = op-17
    D->>S: Write command
    S->>S: Write succeeds
    S--xD: Response lost
    D-->>A: Timeout / unknown outcome
    Note over A,S: Cannot infer server did not execute
    A->>A: Look up op-17 / reconcile before retry
~~~

If a **commit** succeeds while the client loses the reply, HTTP callers may perceive a "failure." Retrying with a **new ID** triggers a second business effect. Safe retries require stable operation tracking and understanding the engine's commit semantics.

**Reconciliation** can involve querying by `operationId`, checking order/transaction state and sequence/version, and deciding whether to return the prior result, retry, or route to manual review. When uncertain, returning **unknown/pending** per contract is better than claiming definite failure.

## 9. MongoDB: Which Layer Should Own Retries?

MongoDB Java Driver supports **retryable reads/writes** depending on configuration, operation type, topology, and version. In addition, **transactions** carry error labels and **`withTransaction`** handles eligible retries automatically.

### 9.1. Avoid Unintentionally Multiplying Retries

A service might leave driver retries enabled while wrapping calls with:

~~~text
HTTP client retry (3 attempts)
  └─ Spring service retry (3 attempts)
       └─ MongoDB Driver retry (per operation/config)
~~~

Just two layers each retrying 3 times multiplies requests unexpectedly; adding driver retries makes load unpredictable. **Actual total physical calls**—not any single layer's config—determines cluster load.

Guidelines:

- Prefer understanding and leveraging **driver built-in retries** where they handle the right errors at the right scope.
- Wrap application retries only around **safe operations with deadlines and explicit error classification**, without altering transaction semantics.
- Monitor **driver-level retries** via metrics/tracing rather than counting only service invocations.
- On **duplicate key**, **validation errors**, or schema errors, do not assume retries will cure them.

### 9.2. Transaction Errors Carry Dedicated Labels

MongoDB uses labels such as **`TransientTransactionError`** and **`UnknownTransactionCommitResult`** in transactions, representing two distinct situations:

| Signal | Handling Meaning |
| --- | --- |
| **`TransientTransactionError`** | May require retrying the **entire transaction** per driver rules |
| **`UnknownTransactionCommitResult`** | Commit outcome uncertain; follow **commit-retry** rules rather than blindly re-running all business logic |
| **`DuplicateKey`** from constraint | May be a business conflict or prior attempt creating the same ID; look up result by key |
| **Socket/timeout during write** | Never assume unwritten; evaluate idempotency and built-in retry support |

With MongoDB Driver:

~~~java
import com.mongodb.MongoException;

boolean hasTransactionRetryLabel(MongoException e) {
    return e.hasErrorLabel("TransientTransactionError")
        || e.hasErrorLabel("UnknownTransactionCommitResult");
}
~~~

This snippet **illustrates label detection only**—never use it as a blanket predicate to rerun entire transactions unconditionally. **`UnknownTransactionCommitResult`** and **`TransientTransactionError`** follow different recovery paths. When using **`ClientSession.withTransaction`**, avoid wrapping an uncontrolled outer retry loop around the entire business flow.

Never invoke external payment APIs, send emails, or publish non-idempotent messages inside a retryable transaction callback. Use an outbox if post-commit events must be reliably reconcilable.

## 10. Redis: `GET` Retries Differ from `INCR` Retries

Redis command behavior varies by command type. With Lettuce/Jedis, connectivity errors or timeouts do not reveal whether a command reached the server. Lettuce also manages reconnection, command queues, and timeouts per API/config; external app retries must account for how commands can be queued or resent internally.

### 10.1. `GET`: Bounded Read Retries

Spring Data Redis example:

~~~java
import java.time.Duration;
import org.springframework.data.redis.core.StringRedisTemplate;

BoundedRetry.Policy policy = new BoundedRetry.Policy(
    3,
    Duration.ofMillis(50),
    Duration.ofMillis(300),
    Duration.ofSeconds(1)
);

String status = BoundedRetry.call(
    () -> redis.opsForValue().get("order:42:status"),
    error -> error instanceof TemporaryCacheConnectionException,
    policy
);
~~~

**`TemporaryCacheConnectionException`** here is a *custom adapter exception* raised after the adapter classifies transient connection issues from Lettuce/Jedis/Spring Data; it is not a built-in Redis client class:

~~~java
public final class TemporaryCacheConnectionException
        extends RuntimeException {
    public TemporaryCacheConnectionException(
            String message, Throwable cause) {
        super(message, cause);
    }
}
~~~

Adapters must classify concrete exceptions from the library version in use. This pattern emphasizes that **business services must never catch every `RuntimeException` to retry**. For optional caches, returning a **cache miss and falling back to the primary store** is often better than heavy cache retries.

### 10.2. `INCR`: Preventing Duplicate Effects

Never reuse that same retry executor for:

~~~java
// Unsafe if the command was sent and the reply got lost:
Long count = BoundedRetry.call(
    () -> redis.opsForValue().increment("quota:user-42"),
    error -> true,
    policy
);
~~~

If the server incremented the quota before losing the reply, the next attempt increments again. Achieving "at most one increment per `operationId`" requires an atomic mechanism like a **Lua script / Redis Function** or a data structure binding `operationId` to its outcome. In Redis Cluster, multi-key operations also enforce hash-slot constraints; simply adding an arbitrary dedup key is insufficient.

### 10.3. When Redis Is Overloaded

If Redis slows down from CPU-heavy commands, keyspace scans, or network saturation, retries worsen overload. Before increasing attempts, check:

- Expensive commands (**`KEYS`**, huge range/collection scans).
- Payload sizes, pool waits, and client command timeouts.
- Eviction, memory pressure, replication/cluster failover, and connectivity.
- Whether to **fail fast**, trip a circuit breaker, or serve degraded responses from another store.

Never use retries to mask a query design that routinely exceeds timeouts.

## 11. Cassandra: Retry Policies Must Account for Consistency and Idempotence

Apache Cassandra Java Driver provides retry policies/configs tailored to request properties. Ordinary **`SELECT`** queries can often be retried safely under proper policies, whereas non-idempotent writes like **counter updates** or **LWTs** require careful treatment.

### 11.1. Marking Statements Idempotent Only When True

Cassandra Driver 4.x accepts an **`idempotent`** flag per statement:

~~~java
import com.datastax.oss.driver.api.core.cql.SimpleStatement;
import java.util.UUID;

UUID customerId = UUID.fromString(
    "6f9f2d4e-94d3-47bd-94a4-55853e534d35");

SimpleStatement lookup = SimpleStatement.builder(
        "SELECT name FROM customer_by_id WHERE customer_id = ?")
    .addPositionalValue(customerId)
    .setIdempotent(true)
    .build();
~~~

Setting **`idempotent`** does not magically make a query safe if mislabeled. It only informs driver components governing retries and speculative execution per configuration. Inspect your retry policy, request timeout, load balancing, and actual query semantics.

**Never** mark **`UPDATE counter = counter + 1`** idempotent under Cassandra counter semantics just to let the driver retry it. Even with standard CQL updates setting fixed values, evaluate **write timestamps**, TTLs, concurrent writer races, and other effects before labeling them idempotent.

### 11.2. Read Timeouts, Write Timeouts, and Unknown States

| Case | Approach |
| --- | --- |
| **Read timeout** on safe query | Bounded retry per policy, deadline, and cluster health |
| **Write timeout** | Replicas may already have persisted or completed; never assume "unwritten" |
| **Unavailable** (insufficient replicas for CL) | Immediate retry against same cluster won't create replicas; use backoff/breaker and inspect health |
| **Overloaded/Busy** | Shed load, backoff/jitter, limit concurrency rather than piling on requests |
| **LWT `wasApplied=false`** | Unmet condition, not an exception for infinite retries |
| **Bad partition key/query/schema** | Fix design and data; retries cannot make invalid queries valid |

Under **`LOCAL_QUORUM`**, **`QUORUM`**, or other consistency levels, retries shift replica load and latency. Never downgrade consistency on error just to "make reads/writes succeed" if it violates business correctness.

With **`CqlSession.executeAsync(...)`**, bound each attempt and enforce an overall deadline; never leave unbounded in-flight futures running after the application layer times out.

## 12. Neo4j: Managed Transactions Already Include Retries

Neo4j Java Driver provides managed transactions—**`Session.executeRead(...)`** and **`Session.executeWrite(...)`**. The driver retries the **transaction callback** on eligible transient failures per policy, so callbacks must be safe across multiple runs.

~~~java
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.Values;

// driver is the shared application Neo4j Driver.
try (Session session = driver.session()) {
    String result = session.executeWrite(tx -> {
        tx.run(
            "MERGE (o:Order {id: $id}) "
                + "SET o.status = $status",
            Values.parameters(
                "id", "order-42",
                "status", "PAID"
            )
        ).consume();
        return "processed";
    });
    System.out.println(result);
}
~~~

Here **`MERGE` on a stable ID backed by a constraint** plus **`SET status`** illustrates a retry-tolerant pattern. Conversely, if a callback executes **`SET o.counter = o.counter + 1`**, creates unconstrained relationships, or calls external services, callback retries produce unwanted side effects.

Neo4j Driver exposes **transaction retry time** limits and related timeouts depending on version. When relying on `executeWrite` retries, avoid blindly wrapping the whole use case with **Spring `@Retryable`**.

When retrying Neo4j transactions, separate transient/retryable errors from **`ConstraintViolation`**, invalid Cypher, or business rejections. Close `Session` instances per scope; keep the shared `Driver` open across calls.

### Neo4j and External Side Effects Inside Transactions

~~~java
// Unsafe pattern:
session.executeWrite(tx -> {
    tx.run("MERGE (o:Order {id:$id})", params).consume();
    sendEmail(); // May fire multiple times if callback retries.
    return null;
});
~~~

Send emails after transaction commit or use a transactional outbox with proper idempotency. Remember "send after commit" still has a crash gap between DB commit and sending; if events cannot be dropped, write them into the same source transaction via an outbox and deliver at-least-once to idempotent consumers.

## 13. Multi-Layer Retries: The Request Amplification Problem

Consider three layers:

~~~text
HTTP client -> Java API -> Repository/Driver -> Database
     retry 3      retry 3          retry 2
~~~

When every layer retries on failure, **one external request can trigger far more database calls** than the 3 attempts each team thought it configured. This happens frequently in microservices when gateways, SDKs, Spring, and drivers each run independent retry logic.

~~~mermaid
flowchart LR
    C["HTTP client"] --> S["Service retry"]
    S --> D["Driver retry"]
    D --> DB["NoSQL cluster"]
    DB -.->|"Overloaded"| D
    D -.->|"Error"| S
    S -.->|"Error"| C
    C -.->|"Retry"| S
~~~

Design principles:

1. **Assign one retry owner** per failure category: drivers handle brief socket/node hiccups; services own business retries requiring idempotency; gateways retry only requests permitted by contract.
2. **Propagate remaining deadlines** downstream whenever possible instead of starting a fresh deadline at every hop.
3. **Cap total attempts** and concurrency; measure both logical requests and physical DB commands.
4. **Never restart an entire multi-step workflow** on a secondary failure without checking prior committed steps.
5. **Prefer failing fast** on permanent errors or clearly overloaded dependencies.

Simple rule of thumb: **retry at the lowest layer that safely understands the transient failure, and retry higher up only when business context decides the outcome**. Systems do not always use a single retry layer, yet all layers must share a coordinated budget and ownership model.

## 14. Retry Storms, Backpressure, Circuit Breakers, and Bulkheads

Backoff + jitter breaks synchronization, yet when inbound traffic exceeds capacity, retries still **add extra work**. If 10,000 req/s fail and each retries up to 4 times, dependencies can face 40,000 calls/s without concurrency caps and fast failure.

| Mechanism | Role | What It Does Not Replace |
| --- | --- | --- |
| **Backoff + jitter** | Spreads retry timing across clients | Attempt caps and timeouts |
| **Retry budget** | Caps retries as a fraction of traffic/resources system-wide | Idempotency configuration |
| **Circuit breaker** | Stops calling failing dependencies briefly; probes recovery safely | Monitoring and fixing root causes |
| **Bulkhead / concurrency limit** | Protects pools, threads, and DBs from excessive concurrent calls | Proper queries, indexes, and sizing |
| **Load shedding / fail fast** | Rejects non-essential requests early under overload | Durable processing for accepted work |
| **Backpressure / bounded queues** | Throttles producers to match consumers | Exactly-once delivery |

A **system-wide retry budget** can limit retries to a small percentage of baseline traffic over a time window, rather than granting every failing request full retries. Under heavy load, this protects recovering nodes far better than random sleeps alone.

When a circuit breaker opens, return errors or degraded responses promptly per contract—never wait and retry infinitely behind an open breaker. On half-open, limit probe concurrency so instances don't all probe at once.

## 15. Observability and Testing Retries

### 15.1. Essential Metrics

| Metric / Log Field | Question Answered |
| --- | --- |
| **`attempt_count` / `retry_count`** | How many physical calls did each logical request generate? |
| **`retry_reason` / `exception_class`** | Which errors are actually triggering retries? |
| **`outcome_unknown_count`** | How many write timeouts/uncertain commits need reconciliation? |
| **`retry_success_after_attempt`** | How many requests succeed on attempt 2, 3…? |
| **`backoff_delay_ms`** | Is jitter spreading delays as expected or synchronizing? |
| **`overall_latency` p50/p95/p99** | Are retries pushing tail latency past SLO? |
| **`driver_retry_metric`** | Are hidden driver retries occurring beneath the service layer? |
| **`pool_wait` / `in_flight` / `connection_errors`** | Are retries exhausting pools or increasing congestion? |
| **`reconcile_pending_count`** | How many uncertain writes are awaiting reconciliation? |
| **`circuit_breaker_state`** | Is the service failing fast or probing recovery? |

Never log passwords, credentialed URIs, tokens, or full queries containing PII. Use **`operationId`**, `traceId`, datastore name, operation type, and error codes for tracing. Keep high-cardinality `customerId` or per-request UUIDs out of metric labels.

### 15.2. Unit-Testing Algorithm Properties

Separate **delay calculation**, **random source**, and **sleeping** so unit tests never wait on wall-clock time. Verify:

- **`maxAttempts=1`**: single invocation, zero sleeps.
- **`maxAttempts=4`**: at most four calls, at most three waits.
- Non-retryable failure: exits immediately after first call with zero sleeps.
- Backoff caps scale 100, 200, 400, 800, 1,600 ms and clamp at 1,600 ms.
- Full jitter stays within **0..cap**, never negative and never exceeding `maxBackoff`.
- Remaining time shorter than backoff: never sleeps past deadline.
- Interruption during sleep: exits and preserves the interrupt flag.
- `operationId` remains unchanged across retries; no fresh IDs minted per attempt.
- Success on attempt N: stops retrying and returns the result.
- Driver-level internal retries: aggregate metrics reflect physical command counts and time.

Simple Java test checking attempt limit and retry predicate:

~~~java
import java.time.Duration;
import java.util.concurrent.atomic.AtomicInteger;

AtomicInteger calls = new AtomicInteger();

try {
    BoundedRetry.call(
        () -> {
            calls.incrementAndGet();
            throw new IllegalStateException("Permanent error");
        },
        error -> false,
        new BoundedRetry.Policy(
            4,
            Duration.ofMillis(10),
            Duration.ofMillis(100),
            Duration.ofSeconds(1)
        )
    );
    throw new AssertionError("Should have thrown");
} catch (IllegalStateException expected) {
    if (calls.get() != 1) {
        throw new AssertionError("Must not retry permanent error");
    }
}
~~~

This test uses no randomness because the predicate forbids retries. To test retry schedules without real **`Thread.sleep`**, inject a fake sleeper and deterministic RNG.

### 15.3. Integration / Chaos Tests Across NoSQL Stores

| Scenario | Goal |
| --- | --- |
| MongoDB primary step-down during read | Read retries respect deadline without triggering a retry storm |
| MongoDB commit timeout or transaction error labels | Business effects never execute twice |
| Flaky Redis on **`GET`** | Read retries stay bounded and fall back cleanly |
| Lost Redis reply after **`INCR`** | Never increments twice without `operationId`/dedup |
| Cassandra read timeout / Unavailable | Policy never downgrades consistency outside contract |
| Cassandra LWT `wasApplied=false` | Never retries an unmet precondition infinitely |
| Neo4j managed transaction transient failure | Callback never emits duplicate external side effects |
| 1,000 clients timing out together | Jitter spreads load; concurrency/pool limits hold |
| Prolonged DB outage | Circuit breaker/fail-fast prevents unbounded waiting |
| Cancelled thread or timed-out request | Stale futures/tasks stop firing queries past deadline |

In test environments, use network proxies or fault-injection hooks to simulate **lost responses after server execution**, not solely pre-send connection refusals. Those two failures carry completely different retry semantics.

## 16. Starting Policy Guidelines by Use Case

| Use Case | Initial Retry Policy to Evaluate | Mandatory Guardrails |
| --- | --- | --- |
| Redis cache read with primary store | 1–2 attempts, short deadline, fallback | Accept cache miss; protect primary store from stampede |
| MongoDB read by ID | 2–3 attempts, capped backoff + jitter, API deadline | Check built-in driver retries and consistency needs |
| Cassandra read by partition key | Few attempts via driver retry policy, with timeout | Valid partition key, CL, no arbitrary consistency downgrades |
| Neo4j managed transaction | Prefer driver retries within configured limits | Idempotent callback; zero external side effects |
| MongoDB create with stable ID | Retry per driver/API semantics | Unique constraint and duplicate/unknown reconciliation |
| Redis `INCR` / Cassandra counter | Never retry blindly | `operationId`/dedup guard or different data model |
| Background batch jobs | Dedicated budget, jittered backoff, checkpoints | Retries never duplicate effects; progress + DLQ/review |
| Prolonged dependency outage | Fail fast / circuit breaker, limited probes | Avoid retry storms; monitor and alert |

Numbers like "2–3 attempts" are **starting points for evaluation**. Tune against p99 latency, recovery speed, error rates, cluster capacity, idempotency guarantees, and error budgets. If production telemetry shows retries mostly fail, lower retry counts or fix the root cause instead of adding attempts.

## 17. Common Pitfalls

**"Always retry on timeout."** Wrong. Writes can time out after server commit. Classify unknown outcomes and reconcile.

**"Three retries means three attempts."** Wrong if your API defines retries as attempts *after the first*; name and document counting rules clearly.

**"Waiting 100, 200, 400 ms stops retry storms."** Insufficient. Concurrent instances still align in lockstep; add jitter and concurrency limits.

**"With `maxAttempts`, timeouts aren't needed."** Wrong. One hung attempt can exceed your entire SLO.

**"Per-query timeouts guarantee the HTTP deadline."** Wrong. Multiple attempts plus backoff sums can easily exceed the deadline.

**"Driver retries plus service retries are extra safe."** No. Stacked retries multiply DB requests exponentially and repeat transactions/side effects.

**"Re-running the exact same query is always idempotent."** Wrong. `INCR`, `$inc`, counter increments, minting new event IDs, or email-sending callbacks are not idempotent.

**"Precondition failures are transient errors."** No. Cassandra LWT `wasApplied=false` or unique-constraint conflicts require business handling, not endless retries.

**"Random sleeps prevent all overload."** No. Jitter breaks synchronization, yet cannot replace bulkheads, retry budgets, circuit breakers, and query tuning.

**"Read retries have no side effects so they always return the same data."** No. A second read can see changed data due to consistency, replicas, caches, or concurrent writers.

## 18. Scenario Exercises

**Scenario 1 — Attempt Count.** A policy specifies **`maxAttempts = 4`**. Attempts 1, 2, and 3 hit transient errors; attempt 4 also fails. How many DB calls occur, how many sleep intervals occur, and should it sleep after the final error?

**Scenario 2 — Backoff.** `initialBackoff = 100 ms`, `maxBackoff = 800 ms`. Compute caps for the first six retries. With full jitter, what is the delay range for retry #4?

**Scenario 3 — Herd.** One thousand instances fail simultaneously during a primary election. All sleep a fixed 200 ms before retrying. Why does jitterless backoff slow cluster recovery?

**Scenario 4 — Deadline.** An API deadline is 2 seconds; attempt 1 takes 1.6 seconds, and planned backoff is 600 ms. Should it sleep 600 ms and launch attempt 2 with a 2-second timeout?

**Scenario 5 — MongoDB.** Java catches a socket error updating a document with **`$inc("count", 1)`**, having lost the server reply. Is re-running the command guaranteed not to increment twice?

**Scenario 6 — Redis.** Redis `GET` times out, and the cache is purely an accelerator backed by MongoDB. Should it retry 10 times to reach the cache? What behavior should you design?

**Scenario 7 — Cassandra.** LWT returns **`wasApplied=false`** because the version changed. If the service retries five times with the old `IF version`, what happens? What must happen before re-attempting the write?

**Scenario 8 — Cassandra.** The driver is told a **counter increment** statement is idempotent so it auto-retries. Why is that dangerous?

**Scenario 9 — Neo4j.** Inside `executeWrite`, a callback creates a relationship and sends an email. A transient error triggers a driver retry. How many emails might the user receive, and how do you fix it?

**Scenario 10 — Multi-Layer.** Gateway retries, Spring Retry, and driver retries all sit on one call path. During an outage, DB load spikes sharply. Which settings and metrics should you inspect?

**Scenario 11 — Unknown Outcome.** An order API receives `operationId = op-42`. The database commits, the response is lost, and the client resends with a brand-new order ID. How do you guarantee two orders are not created?

**Scenario 12 — Testing.** A unit test sleeps 100 ms and asserts success on attempt 2. Which essential retry properties remain untested?

### Suggested Answers

1. 4 DB calls, up to 3 waits before attempts 2–4. Return the final error immediately without sleeping again.
2. Caps are **100, 200, 400, 800, 800, 800 ms**. Full jitter on retry #4 draws between 0 and 800 ms.
3. Clients resend in lockstep after 200 ms, creating sharp load spikes that re-overload the recovering node. Randomize waits and cap concurrency/retries.
4. No. Only 400 ms remain—not enough for a 600 ms sleep plus useful execution. Skip/trim the retry and honor the overall deadline.
5. Not guaranteed. **`$inc`** is non-idempotent; the server may have incremented. Track operations by `operationId` or reconcile/redesign.
6. Avoid heavy retries on optional caches. Use minimal attempts with short deadlines and fall back to the primary store while guarding against stampedes.
7. Retrying the stale predicate keeps failing. Re-read fresh state/version, check business invariants, and decide whether to retry with the updated version or return conflict.
8. The driver can replay the counter increment after timeouts, double-counting. Never mislabel non-idempotent statements as idempotent.
9. Multiple emails if the callback retries. Move side effects outside callbacks; use an outbox and idempotent consumers when delivery guarantees matter.
10. Identify retry ownership, total physical attempts, effective deadlines, classified error predicates, driver retry metrics, pool waits, concurrency, backoff/jitter, and circuit breakers.
11. Keep `operationId` stable, enforce uniqueness/transactions/conditional writes at the primary store, and query **`op-42`** on unknown outcomes; never mint new IDs per retry.
12. `maxAttempts`, deadlines, jitter bounds, error classification, thread interruption, multi-layer amplification, unknown commits, idempotency, and concurrent/failover behavior remain untested.

## Key Takeaways

**Retries work only when errors are recoverable, operations are safe to repeat, and budget remains.** Configure **bounded attempts**, **per-attempt timeouts**, **overall deadlines**, **capped exponential backoff**, and **jitter** to spread load. MongoDB, Redis, Cassandra, and Neo4j differ in retry and error mechanics—rely on driver semantics, transactions, and idempotency rather than catch-all retry loops. When a write response disappears, treat the outcome as **unknown**, reconcile using `operationId`, and never assume the server skipped the write. Finally, pair retries with concurrency limits, circuit breakers, telemetry, and real network fault tests so systems recover cleanly without triggering retry storms.
