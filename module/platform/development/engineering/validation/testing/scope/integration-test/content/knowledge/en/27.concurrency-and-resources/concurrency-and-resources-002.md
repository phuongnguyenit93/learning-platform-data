# Coordinating Threads with Barriers or Latches Instead of Sleep

An integration test sending two concurrent requests to an ordering API sometimes passes 300 times and fails on the 301st run. To “stabilize” it, the author adds `Thread.sleep(200)`, then increases it to 1 second, then 5 seconds, yet the outcome still depends on CPU speed, connection pool, database locks, thread scheduling, and CI load. The deeper cause is that the test **neither truly controls nor observes when threads reach critical boundaries**.

**Coordinating threads with barriers or latches instead of sleep** means designing explicit, purposeful synchronization points: letting two workers get ready, starting on a shared signal, pausing at a business milestone, releasing once the condition is met, and then checking committed state. `CountDownLatch`, `CyclicBarrier`, `Phaser`, and mechanisms like `Future`/`CompletableFuture` improve experiment repeatability; they **do not create atomicity on their own**, do not replace production locks/transactions, and do not guarantee two CPU instructions execute in the same nanosecond.

This lesson belongs to the **Concurrency and Resources** chapter of module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`. The module scope covers designing integration tests for real interactions across API, service, database, messaging, and external dependencies using JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to maintain a stable CI test suite. The examples use Java, JUnit 5, Spring Boot/Spring JDBC, PostgreSQL, and occasionally Kafka/HTTP, focusing on **verifiable contracts** rather than guessing thread schedules.

**After this lesson, learners will be able to:**

- Explain why `sleep`, `yield`, or waiting a fixed duration is not a synchronization condition.
- Choose `CountDownLatch`, `CyclicBarrier`, `Phaser`, `Semaphore`, or bounded polling appropriately for each scenario.
- Build start gates, ready signals, reached-checkpoint gates, and completion signals with timeouts.
- Write a two-concurrent-requests test, distinguishing “starting close together” from “reaching the same control point”.
- Reproduce a read–modify–write race with a test-only hook before a database update; verify unique constraints, optimistic locking, and atomic SQL.
- Avoid false positives when a test inspects intermediate state before a background worker/transaction finishes.
- Collect exceptions from worker threads, stop threads when a test fails, and prevent thread leaks from polluting CI.
- Coordinate integration tests with Spring transaction proxies, database connections, real PostgreSQL Testcontainers, and API/messaging side effects.
- Identify boundaries where an in-JVM barrier **cannot** replace distributed coordination mechanisms.

## 1. Why Is a Concurrency Test Hard to Repeat?

Suppose inventory has only one item left, and two requests place an order simultaneously:

```text
Stock(item=SKU-1) = 1

Request A: check stock > 0 -> reserve
Request B: check stock > 0 -> reserve

Expected invariant:
  Never have two successful reservations for stock=1.
```

An implementation might read `stock=1` in both transactions, then both record an order before updating stock. If the requests happen to execute sequentially, the bug does not surface; the test passes without proving the critical race was exercised.

### 1.1. Scheduler and CI Affect Interleaving

- JVM/JIT and the OS can schedule threads differently across runs.
- CI workers contend for CPU with builds, database containers, and networking.
- A connection pool might make thread A wait before entering the service while B goes first.
- PostgreSQL lock acquisition, isolation levels, statement plans, and I/O affect ordering.
- Spring transaction boundaries can start at a service proxy, not at the moment the test invokes a method.
- Kafka listeners, HTTP client callbacks, and scheduled workers introduce additional queues/executors.
- Retry logic can let a temporarily failed request rerun, masking the initial interleaving.

A test aimed at catching concurrency bugs must **construct or confirm an adversarial schedule**, rather than merely creating two `Future`s and trusting that “they definitely ran at the same time”.

### 1.2. Three Separate Questions

| Question | What Can Be Verified | What Must Not Be Inferred |
|---|---|---|
| Were two threads submitted? | Executor accepted two tasks | Tasks actually started |
| Were two threads ready and released together? | Ready + start latches | Both read the same DB version |
| Did both threads reach the exact point after read, before write? | Barrier/test hook at that point | Commits will happen in a specific order |
| Did both operations finish? | Future results/completion latch | Business state is definitely valid |
| Is the database invariant valid after commit? | Query via independent connection/transaction | No invalid transient side effects occurred |
| Did external-to-DB side effects occur only once? | Downstream ledger/stub/inbox | All production providers are exactly-once |

**Coordination** creates the fault window. **Assertions** verify the invariant. Both tasks must be written as distinct steps.

## 2. Why `Thread.sleep` Is Not Synchronization

A common example:

```java
Future<?> first = pool.submit(() -> service.reserve("SKU-1"));
Thread.sleep(100);
Future<?> second = pool.submit(() -> service.reserve("SKU-1"));

Thread.sleep(1000);
assertThat(repository.currentStock("SKU-1")).isZero();
```

This snippet has multiple flaws:

1. After 100 ms, request A may not even have started due to the scheduler/connection pool.
2. A may have already fully committed before B is submitted.
3. After 1,000 ms, B may still be waiting on a lock/retry; the query only observes transient state.
4. If the `Future` fails in a worker, the test never calls `get()`, so the exception may not fail the test.
5. When CI is slow, increasing sleep slows down the suite without improving logical rigor.
6. If A/B trigger async side effects, both `Future`s completing does not guarantee the consumer has processed them.
7. A test that passes because it never hit the race path is a **false positive**.

`Thread.sleep` asks the current thread to pause for at least some duration, but it does not synchronize on a business event, does not signal that another thread reached a line of code, and does not guarantee system state. `Thread.yield()` is likewise just a scheduler hint, not a deterministic testing primitive.

### 2.1. When Can Sleep Still Be Reasonable?

Sleep **may** be used to intentionally simulate a slow operation in test stub code, test timeout thresholds, or demonstrate latency; however, do not use it as a readiness/completion signal. For delay/time-based logic, prefer a fake/adjustable `Clock`, virtual scheduler, or controllable stub and bounded assertions where appropriate.

## 3. Mental Framework: Ready, Start, Checkpoint, Release, Done

A reliable concurrency scenario typically involves these signals:

```mermaid
sequenceDiagram
    participant T as JUnit test
    participant A as Worker A
    participant B as Worker B
    T->>A: Submit task A
    T->>B: Submit task B
    A-->>T: Ready A
    B-->>T: Ready B
    Note over T: Both ready; no more guessing with sleep
    T->>A: Release start gate
    T->>B: Release start gate
    A-->>T: Reached controlled checkpoint
    B-->>T: Reached controlled checkpoint
    Note over T: Assert at milestone if semantics permit
    T->>A: Release checkpoint gate
    T->>B: Release checkpoint gate
    A-->>T: Future completed / error
    B-->>T: Future completed / error
    T->>T: Assert committed invariant
```

- **Ready**: workers have entered the task and are ready to wait.
- **Start**: the test actively fires the simultaneous go signal.
- **Reached checkpoint**: production flow has arrived at the controlled location, e.g., after `SELECT` but before `UPDATE`.
- **Release**: allows proceeding past that point once assertions/interleaving are established.
- **Done**: all workers finish or are cancelled/timed out.

Not every scenario requires all five signals. A test for atomic SQL stock decrement may only need ready/start/futures and the final invariant; a test for lost updates needs **an actual post-read, pre-write point**. Adding too many hooks can inadvertently turn concurrent execution into a synchronous system different from production.

## 4. `CountDownLatch`: One-Shot, One-Way Signal

`CountDownLatch` is initialized with a non-negative count. Each `countDown()` decrements the count (never below zero); `await()` blocks until the count reaches 0, the thread is interrupted, or the wait time expires. Once at 0, the latch **does not reset**.

```java
CountDownLatch ready = new CountDownLatch(2);
CountDownLatch start = new CountDownLatch(1);

Callable<Void> worker = () -> {
    ready.countDown();

    boolean released = start.await(
        5, TimeUnit.SECONDS
    );

    if (!released) {
        throw new IllegalStateException(
            "Start gate timed out"
        );
    }

    performBusinessOperation();
    return null;
};
```

`Callable<Void>` allows `await` to throw `InterruptedException` to the caller/harness, where the test must handle interruption and cleanup; the snippet only illustrates semantics. In Java, `await(timeout,unit)` returns a boolean: `false` means timeout, which should not be ignored to proceed as if the gate opened.

### 4.1. A Signal Carries No Payload

A latch only reports that the count reached zero; it does not store the return result of an operation. To collect values/exceptions, use `Future<T>`, `CompletableFuture<T>`, queues, or `AtomicReference` as needed; do not assume “ready count zero” means the business call succeeded.

### 4.2. Happens-Before Relationship

`CountDownLatch` provides a memory consistency guarantee: actions in a thread **before `countDown()`** happen-before actions **after another thread successfully returns from the corresponding `await()`**. This supports visibility for JVM memory, but **does not** commit a database transaction, flush a Kafka producer, or finish an HTTP request that occurs after `countDown()`.

If you want to prove state is committed, place the signal **after transaction commit** or inspect the DB with an independent transaction. Placing a latch before the return of a `@Transactional` method can signal while the DB transaction is still uncommitted, because the proxy commits after the method body returns.

## 5. Start Gate: Two Workers Waiting on One Signal

This is the foundational pattern for two concurrent operations in JUnit:

```java
@Test
void bothWorkersStartAfterOneRelease()
        throws Exception {

    ExecutorService pool = Executors.newFixedThreadPool(2);
    CountDownLatch ready = new CountDownLatch(2);
    CountDownLatch start = new CountDownLatch(1);

    Callable<String> operation = () -> {
        ready.countDown();

        if (!start.await(5, TimeUnit.SECONDS)) {
            throw new IllegalStateException(
                "Start gate was not released"
            );
        }

        return Thread.currentThread().getName();
    };

    Future<String> a = null;
    Future<String> b = null;

    try {
        a = pool.submit(operation);
        b = pool.submit(operation);

        assertThat(ready.await(5, TimeUnit.SECONDS))
            .as("Both workers must be ready")
            .isTrue();

        start.countDown();

        String resultA = a.get(5, TimeUnit.SECONDS);
        String resultB = b.get(5, TimeUnit.SECONDS);

        assertThat(resultA).isNotBlank();
        assertThat(resultB).isNotBlank();
    } finally {
        start.countDown(); // Unblock waiters on assertion failure.
        if (a != null) a.cancel(true);
        if (b != null) b.cancel(true);

        pool.shutdownNow();
        assertThat(pool.awaitTermination(
            5, TimeUnit.SECONDS
        )).isTrue();
    }
}
```

This pattern has three strengths: no sleep guesswork, worker failures propagate to the test via `Future.get()`, and `finally` unblocks waiters when assertions fail. It **does not guarantee the two operations execute in parallel throughout the business code**, since they are only released close together; the OS can still let A finish before B.

### 5.1. The Pool Must Have Enough Workers to Reach the Gate

If you use `Executors.newSingleThreadExecutor()` with two tasks and the first task waits for `ready.getCount()==0` for both, the second task sits in the queue and never runs. The test will deadlock until it times out. Rule: the number of active threads capable of reaching the synchronization point must match the participants; with `CyclicBarrier(3)`, never provide only a two-thread pool and make all three `await`.

### 5.2. `ready` Differs from `start`

`ready.countDown()` before `start.await()` proves the worker reached the waiting position. However, if the worker needs a connection in `performBusinessOperation` after start, it does not hold a connection when counting ready. If the goal is “two DB sessions have started transactions”, place the checkpoint **after actually acquiring the connection/starting the transaction**, with an architecture that does not hold a lock blocking the other participant.

## 6. Completion: Do Not Use Sleep to Wait for Results

This test lacks a completion condition:

```java
pool.submit(() -> repository.save(record));
Thread.sleep(500);
assertThat(repository.exists(record.id())).isTrue();
```

Replace it with a `Future` returning a result:

```java
Future<Long> written = pool.submit(() -> {
    return service.saveAndReturnId(record);
});

Long id = written.get(5, TimeUnit.SECONDS);
assertThat(repository.findById(id)).isPresent();
```

`Future.get(timeout)` blocks until the task finishes, throwing `ExecutionException` if the task fails, `TimeoutException` if the deadline expires, and `InterruptedException` if the test thread is interrupted. Never merely wait for a `done` latch while ignoring exceptions in the worker.

### 6.1. Completion of a Future Has Boundary-Specific Meaning

If the task calls `service.save(...)` on a synchronous Spring proxy, the Future typically completes only after the service method/transaction returns. If the task only enqueues a message or calls an `@Async` method returning `void`, the outer Future can complete **before** the downstream operation. In that case, wait for **evidence at the right layer**: a committed DB row, listener outcome ledger, outbox delivery, or a `CompletableFuture` representing the terminal operation.

## 7. `CyclicBarrier`: Meet at a Point and Proceed Together

`CyclicBarrier` has a fixed number of participants. Each thread calls `await()`; once enough participants arrive, the barrier trips, allowing all to proceed. After a generation completes, the barrier can be reused for the next generation.

```java
CyclicBarrier afterRead = new CyclicBarrier(2);

Callable<Void> worker = () -> {
    CurrentBalance snapshot = repository.readBalance();
    afterRead.await(5, TimeUnit.SECONDS);

    // Both participants have completed the read before either
    // proceeds past this point, assuming both reached it.
    repository.updateBalance(snapshot);
    return null;
};
```

This only holds if **both calls to the barrier occur after the read** and no alternate path bypasses the barrier. The barrier should be installed in a test-only hook along the service path itself if reproducing read–modify–write, rather than placing it in an outer calling method and assuming JDBC has already read.

### 7.1. `CyclicBarrier` Is Not a Database Lock

A barrier establishes an ordering relationship between threads in the JVM; it does not lock rows, make SQL operations atomic, preserve isolation levels, or prevent lost updates on its own. It enables the test to **create the conditions** under which the bug can occur.

### 7.2. Broken Barriers and Timeouts

A thread timing out, getting interrupted, or encountering `BrokenBarrierException` can leave the current generation **broken**, causing the other participants to fail instead of waiting forever. The test must treat this as a **coordination failure**, distinguish it from a business failure, and clean up. Do not swallow the exception and continue, and do not reset a barrier that still has blocked workers without understanding the effects.

### 7.3. Using a Barrier Action

`new CyclicBarrier(parties, Runnable barrierAction)` runs an action when the generation trips before releasing participants; useful for recording diagnostics/test markers. Do not perform slow I/O or call operations requiring locks held by the waiting workers inside the barrier action, as that can stall the entire generation.

## 8. How Do `CountDownLatch` and `CyclicBarrier` Differ?

| Property | `CountDownLatch` | `CyclicBarrier` |
|---|---|---|
| Purpose | Wait for N one-way signals | N participants rendezvous |
| Who releases? | Thread calling `countDown`, possibly outside workers | The Nth participant arriving at the barrier |
| Reusable? | Does not reset | New generation when barrier trips |
| Waiters | Any number of waiters | Each generation needs exact parties |
| Use as start gate | Very suitable, count=1 | Possible, but needs test as participant |
| Wait for two workers ready | `CountDownLatch(2)` very suitable | Possible, but harder to coordinate |
| Meet after read before write | Two latches or `CyclicBarrier(2)` | Very suitable |
| Failure when one participant doesn't arrive | Await timeout returns false/throws | Timeout/broken barrier |
| Memory visibility | Happens-before per latch | Barrier synchronization semantics |
| Main hazard | Forgetting countDown/release | Party mismatch, broken generation |
| Callback/payload? | No | Barrier action, no business payload returned |

**Quick selection rule:** use a latch for “the test waits for a signal” or “the test opens a gate”; use a barrier for “N workers must reach the same point before any may proceed”. Do not switch everything to barriers just because the name sounds concurrency-related.

## 9. `Phaser`: Multiple Phases or Dynamic Participants

When there are multiple waves or threads registering dynamically, `Phaser` can fit better than `CyclicBarrier`. For example, a test wanting three workers to hit two consecutive checkpoints:

```java
Phaser phaser = new Phaser(3);

Callable<Void> task = () -> {
    // Phase 0: all workers are ready.
    phaser.arriveAndAwaitAdvance();

    performStageOne();

    // Phase 1: all stage-one operations finished.
    phaser.arriveAndAwaitAdvance();

    performStageTwo();
    return null;
};
```

This is just a short example; `arriveAndAwaitAdvance()` has no direct timeout. In tests with failure injection, consider `arrive()` + `awaitAdvanceInterruptibly(phase, timeout, unit)` and `forceTermination()` during cleanup, or use latches if simpler. Parties must deregister properly (`arriveAndDeregister`) when leaving, or later phases may wait forever.

Phaser is useful for multi-stage pipelines; **do not use it merely to release two tasks simultaneously**, as registration/deregistration logic adds risk and hurts readability.

## 10. `Semaphore`, `Condition`, and Bounded Polling: Choosing the Right Mechanism

Not every concurrency problem needs a barrier:

- `Semaphore` limits **how many workers may enter a resource concurrently**; e.g., allowing at most three active HTTP operations, without forcing N participants to meet at the same point.
- `ReentrantLock`/`Condition` supports shared-state predicates with locking and signaling; suitable for complex conditions, though error-prone if you omit a `while` loop rechecking the predicate or fail to place `await` properly inside the locked region.
- `BlockingQueue` transfers messages between producers/consumers and waits for data readiness.
- `Future`/`CompletableFuture` awaits asynchronous work results and surfaces errors to the calling thread.
- `Awaitility` bounded polling targets **externally observable state** (DB, Kafka consumer progress), especially when latches cannot be placed in production code.

### 10.1. Using Semaphore to Test Resource Limits

Suppose a service may process at most three concurrent requests:

```java
Semaphore permits = new Semaphore(3);

void fetchWithLimit() throws InterruptedException {
    if (!permits.tryAcquire(2, TimeUnit.SECONDS)) {
        throw new IllegalStateException("No capacity");
    }

    try {
        fetchRemoteResource();
    } finally {
        permits.release();
    }
}
```

Tests should measure peak concurrent operations using an `AtomicInteger`/test stub underneath `fetchRemoteResource` and assert the peak never exceeds three, **not** use sleep to infer three active calls. Semaphores can be configured fair/unfair and do not guarantee FIFO in all usages. If an exception occurs before acquire, never release an unowned permit.

### 10.2. Polling State Differs from Coordinating Workers

Suppose a Kafka consumer automatically commits a database row on receiving an event; the test **cannot** force the listener to pause at an arbitrary barrier while keeping the production path intact. Use Awaitility:

```java
await()
    .atMost(Duration.ofSeconds(15))
    .pollInterval(Duration.ofMillis(100))
    .untilAsserted(() -> {
        assertThat(repository.findByEventId(eventId))
            .isPresent();
    });
```

This awaits an **eventual outcome**. It does not prove the listener processed a duplicate arriving after the first row appeared; when verifying a specific delivery, use an event-processing ledger, probe, or completion signal tied to **that exact event/delivery**.

## 11. A Safe JUnit Helper to Coordinate Multiple Tasks

To avoid duplicating thread creation and forgetting cleanup, encapsulate the start gate in a test helper. Example using `Callable<T>` and two futures:

```java
static <T> List<T> runTogether(
        Callable<T> left,
        Callable<T> right,
        Duration timeout) throws Exception {

    ExecutorService pool = Executors.newFixedThreadPool(2);
    CountDownLatch ready = new CountDownLatch(2);
    CountDownLatch start = new CountDownLatch(1);

    Callable<T> wrapLeft = () -> {
        ready.countDown();

        if (!start.await(timeout.toMillis(), TimeUnit.MILLISECONDS)) {
            throw new TimeoutException("Start gate timeout");
        }

        return left.call();
    };

    Callable<T> wrapRight = () -> {
        ready.countDown();

        if (!start.await(timeout.toMillis(), TimeUnit.MILLISECONDS)) {
            throw new TimeoutException("Start gate timeout");
        }

        return right.call();
    };

    Future<T> a = null;
    Future<T> b = null;

    try {
        a = pool.submit(wrapLeft);
        b = pool.submit(wrapRight);

        if (!ready.await(
                timeout.toMillis(), TimeUnit.MILLISECONDS)) {
            throw new AssertionError("Workers not ready");
        }

        start.countDown();

        T resultA = a.get(
            timeout.toMillis(), TimeUnit.MILLISECONDS
        );

        T resultB = b.get(
            timeout.toMillis(), TimeUnit.MILLISECONDS
        );

        return List.of(resultA, resultB);
    } finally {
        start.countDown();

        if (a != null) a.cancel(true);
        if (b != null) b.cancel(true);

        pool.shutdownNow();

        if (!pool.awaitTermination(
                timeout.toMillis(), TimeUnit.MILLISECONDS)) {
            throw new AssertionError(
                "Test worker threads did not terminate"
            );
        }
    }
}
```

This snippet requires Java 9+ for `List.of` and Java 8+ for `Duration`; JUC types and assertion helpers must be imported. `List.of` rejects null elements, so if business calls can return null, use a suitable list or outcome wrapper.

### 11.1. A Helper Also Has Limitations

- Each task's `Future.get` timeout runs **after** the previous task, so total elapsed time can exceed a single timeout; for a combined deadline, use `System.nanoTime`/a deadline helper.
- `Future.cancel(true)` only sends an interrupt where possible; blocked native I/O/driver operations may not stop immediately.
- `shutdownNow` does not guarantee termination; the test must report failure and isolate resources.
- If a task throws, `get` throws `ExecutionException`; never just log and continue asserting success.
- `runTogether` guarantees both tasks entered the start gate, **not** that internal operations overlapped at the DB read.
- Use a deadline generous enough for CI yet bounded; never replace with unbounded `get()`.

### 11.2. When One Request Is Expected to Fail per Business Rules

If a test intentionally triggers an optimistic conflict, a task failure may be **expected**; return an `Outcome` instead of letting `Future.get` throw a business exception that the helper treats as a test failure:

```java
record Outcome(boolean success, String category) {}

Outcome reserveSafely(UUID sku) {
    try {
        service.reserve(sku);
        return new Outcome(true, "OK");
    } catch (OptimisticLockingFailureException e) {
        return new Outcome(false, "CONFLICT");
    }
}
```

Catch **only the exact expected domain exception**, never `catch (Exception e) { return CONFLICT; }` because that turns `NullPointerException`, connection refused, or mapping bugs into valid outcomes.

## 12. Creating a Race Window at the Right Spot with a Test-Only Hook

A start gate outside the service only synchronizes **calling** the business method; to reproduce a lost update, you need to prove both transactions read stale data before either updates. A test-only hook can be placed **after SELECT, before UPDATE**:

```java
public interface ConcurrencyProbe {
    void afterRead(UUID scenarioId, long observedVersion);
}

@Component
final class NoOpConcurrencyProbe implements ConcurrencyProbe {
    @Override
    public void afterRead(
            UUID scenarioId, long observedVersion) {
        // No synchronization in normal production flow.
    }
}
```

In a Spring integration test, you can replace the bean with `@TestConfiguration`/`@Primary` (if the production no-op bean still exists), using a `scenarioId → CyclicBarrier` map. Another option is constructor-injecting the interface and using test bean overrides per Spring Boot version.

**Rule:** the probe must be a no-op outside tests, must not hold a global latch capable of blocking production requests, and inside tests must filter by scenario ID so it does not accidentally block other HTTP requests or messages.

### 12.1. Probe Implementation with Timeout and Interruption

```java
final class BarrierProbe implements ConcurrencyProbe {

    private final ConcurrentMap<UUID, CyclicBarrier> gates =
        new ConcurrentHashMap<>();

    void register(UUID id, int participants) {
        CyclicBarrier previous = gates.putIfAbsent(
            id, new CyclicBarrier(participants)
        );

        if (previous != null) {
            throw new IllegalStateException(
                "Probe already registered"
            );
        }
    }

    @Override
    public void afterRead(
            UUID id, long observedVersion) {

        CyclicBarrier barrier = gates.get(id);
        if (barrier == null) {
            return;
        }

        try {
            barrier.await(10, TimeUnit.SECONDS);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException(
                "Concurrency test interrupted", e
            );
        } catch (TimeoutException | BrokenBarrierException e) {
            throw new IllegalStateException(
                "Participants did not meet after read", e
            );
        }
    }

    void clear(UUID id) {
        CyclicBarrier removed = gates.remove(id);
        if (removed != null) {
            removed.reset();
        }
    }
}
```

`observedVersion` is passed to record evidence that both threads read the same version. `reset()` should only run **after all tasks have completed or been safely cancelled**; resetting while tasks are still waiting can produce `BrokenBarrierException` and invalidate the test.

### 12.2. Inserting Hooks Where They Do Not Create Fake Deadlocks

Placing a barrier **after an unlocked SELECT**, before an optimistic/CAS update, is usually sufficient to force two reads of the same version. **Do not** place `CyclicBarrier(2)` inside a method holding `SELECT ... FOR UPDATE` on the same row: thread A holds the lock and waits for B at the barrier, while B cannot acquire the lock to reach the barrier → fake test deadlock caused by instrumentation itself.

If you need to test pessimistic locking, use an **external coordinating thread** and signals before/after lock acquisition, without requiring two transactions to simultaneously hold an exclusive lock.

## 13. Business Example: Lost Update with Read–Modify–Write

A buggy implementation:

```java
@Transactional
void addPoints(UUID accountId, long delta) {
    long current = jdbc.queryForObject(
        "SELECT points FROM loyalty_accounts WHERE id=?",
        Long.class,
        accountId
    );

    long next = current + delta;

    jdbc.update(
        "UPDATE loyalty_accounts SET points=? WHERE id=?",
        next, accountId
    );
}
```

If both transactions read `points=10` and each adds 5:

```mermaid
sequenceDiagram
    participant A as Transaction A
    participant DB as PostgreSQL
    participant B as Transaction B
    A->>DB: SELECT points => 10
    B->>DB: SELECT points => 10
    Note over A,B: Both pass after-read barrier
    A->>DB: UPDATE points=15
    B->>DB: UPDATE points=15
    Note over DB: Final 15, expected 20
```

At a specific isolation level/engine, one transaction might hit a serialization failure or wait on a lock; not every engine/isolation performs a silent lost update. **Tests must run on the real DB with the configured isolation**, rather than inferring behavior from a diagram alone. PostgreSQL `READ COMMITTED` with the read–modify–write pattern above can lose one increment because the second update writes its stale precomputed value.

### 13.1. Fixing with Atomic SQL

```sql
UPDATE loyalty_accounts
SET points = points + :delta
WHERE id = :account_id;
```

Both increments execute atomically on the row via PostgreSQL update locking, ensuring final points = 20 when both transactions commit and no other business constraints apply. This is the simplest approach when the operation allows accumulation.

### 13.2. When Business Rules Must Be Validated

With only one unit of stock remaining, use a conditional update:

```sql
UPDATE stock_items
SET available = available - 1
WHERE sku_id = :sku
  AND available > 0;
```

Affected rows = 1 means the reservation can proceed **within the same transaction** to create the order/reservation record; 0 means out of stock or item missing (distinguish per contract). Do not run `SELECT stock > 0` and then a separate `UPDATE stock=stock-1` without a lock or precondition.

## 14. Optimistic Locking: Using a Barrier to Force Reading the Same Version

Schema:

```sql
CREATE TABLE loyalty_accounts (
    id UUID PRIMARY KEY,
    points BIGINT NOT NULL DEFAULT 0,
    version BIGINT NOT NULL DEFAULT 0,
    CONSTRAINT ck_loyalty_points_nonnegative
        CHECK (points >= 0)
);
```

Version-checking service:

```java
@Service
final class LoyaltyService {

    private final JdbcTemplate jdbc;
    private final ConcurrencyProbe probe;

    LoyaltyService(
            JdbcTemplate jdbc,
            ConcurrencyProbe probe) {
        this.jdbc = jdbc;
        this.probe = probe;
    }

    @Transactional
    public void addPoints(
            UUID scenarioId, UUID accountId, long delta) {

        AccountSnapshot old = jdbc.queryForObject(
            """
            SELECT points, version
            FROM loyalty_accounts
            WHERE id = ?
            """,
            (rs, row) -> new AccountSnapshot(
                rs.getLong("points"),
                rs.getLong("version")
            ),
            accountId
        );

        probe.afterRead(
            scenarioId, old.version()
        );

        int updated = jdbc.update(
            """
            UPDATE loyalty_accounts
               SET points = ?, version = version + 1
             WHERE id = ? AND version = ?
            """,
            old.points() + delta,
            accountId,
            old.version()
        );

        if (updated != 1) {
            throw new OptimisticLockingFailureException(
                "Account version changed"
            );
        }
    }
}
```

`AccountSnapshot` is a domain record (`record AccountSnapshot(long points,long version) {}`) provided by the app/test. `OptimisticLockingFailureException` belongs to the Spring DAO API. `@Transactional` only works when calling the Spring-managed service through its proxy; tests must inject the bean rather than instantiating `new LoyaltyService` and expecting transactions to work.

### 14.1. Why Does a Post-SELECT Barrier Matter?

For an account at version 0:

1. A begins a transaction and SELECTs version 0.
2. A calls `probe.afterRead` and waits at the barrier.
3. B begins another transaction and SELECTs version 0.
4. B calls `probe.afterRead`; the barrier now has two participants.
5. Both A and B attempt `UPDATE ... WHERE version=0`.
6. PostgreSQL allows only **one UPDATE to commit** with version 0; the other worker gets 0 affected rows after the row version increments, or encounters a failure per the specific isolation/deadlock/timeout.
7. Business logic handles optimistic conflict/retry according to policy.

To reliably test “one success, one explicit conflict”, use PostgreSQL READ COMMITTED without transparent retry in the service; if the service retries automatically, the outcome may be **two successes and points = 20**, which is still valid under the contract if retries are designed properly. Assertions must reflect the **policy**, rather than forcing an out-of-scope result.

### 14.2. Do Not Use a Barrier When Already Holding a Row Lock

If you change SELECT to `SELECT ... FOR UPDATE`, B cannot read the row until A commits. A waits for B at the after-read barrier → test-induced deadlock. When testing pessimistic locking, gate before lock acquisition and observe B blocked/timing out via bounded signals, rather than expecting both to pass an exclusive lock.

## 15. JUnit Integration Test: Two Threads, One Account, Same Version

Once `BarrierProbe` is injected as a bean in the test context, the test can do:

```java
@Test
void optimisticCasRejectsOneStaleWriter()
        throws Exception {

    UUID accountId = UUID.randomUUID();
    UUID scenarioId = UUID.randomUUID();

    jdbc.update(
        """
        INSERT INTO loyalty_accounts (id,points,version)
        VALUES (?,10,0)
        """,
        accountId
    );

    probe.register(scenarioId, 2);

    try {
        List<Outcome> results = runTogether(
            () -> invokeAddPoints(scenarioId, accountId, 5),
            () -> invokeAddPoints(scenarioId, accountId, 5),
            Duration.ofSeconds(15)
        );

        assertThat(results.stream()
            .filter(Outcome::success).count())
            .isEqualTo(1L);

        assertThat(results.stream()
            .filter(x -> "CONFLICT".equals(x.category())).count())
            .isEqualTo(1L);

        AccountSnapshot committed = readAccount(accountId);
        assertThat(committed.points()).isEqualTo(15L);
        assertThat(committed.version()).isEqualTo(1L);

    } finally {
        probe.clear(scenarioId);
    }
}

private Outcome invokeAddPoints(
        UUID scenarioId, UUID accountId, long delta) {
    try {
        loyaltyService.addPoints(scenarioId, accountId, delta);
        return new Outcome(true, "OK");
    } catch (OptimisticLockingFailureException expected) {
        return new Outcome(false, "CONFLICT");
    }
}
```

`runTogether`, `readAccount`, `BarrierProbe`, and `Outcome` are helpers/types from earlier sections; SQL migrations must exist. `probe.clear` must run after tasks complete; the `runTogether` helper must cancel, shut down the executor, and check termination on errors.

**What this test proves:** two independent Spring transactions both read version 0 and PostgreSQL CAS permits only one update for that version, preventing lost or duplicated effects against policy. **Does not prove:** concurrent HTTP authentication/routing (if calling the service directly), process replicas outside the JVM, or correct recovery behavior when a transaction retries automatically.

## 16. Pessimistic Locking Requires Different Coordination from Optimistic CAS

With `SELECT ... FOR UPDATE`, what we want to prove is that B **cannot get past lock acquisition** while A holds the exclusive row lock. A valid scenario:

```text
A starts transaction.
A locks row SKU-1 using SELECT ... FOR UPDATE.
A signals lockAcquired (CountDownLatch).
A waits at releaseLock latch, inside transaction.

Test receives lockAcquired.
Test starts B attempting SELECT ... FOR UPDATE same row.
Test confirms B entered before-lock call path.
Test releases A.
A commits.
B acquires lock, sees latest row and applies business rule.
Test waits both futures, checks committed invariant.
```

### 16.1. Do Not Assert “B Has Not Finished After 200 ms” as Sole Evidence

A negative assertion relying on `sleep` can pass simply because B has not been scheduled yet. You can create a test hook **right before B's lock attempt** and a signal that B reached the call site; then A releases, and you verify **B only acquires the lock after A commits** using a post-lock probe/audit sequence. To prove B actually blocked while A held the lock, use database lock inspection or `lock_timeout`/`statement_timeout` appropriate to a test-only session and assertions with deadlines. Do not turn the test into a deadlock with a two-party barrier after an exclusive lock.

### 16.2. `lock_timeout`, `statement_timeout`, and Future Timeout Differ

- PostgreSQL `lock_timeout`: limits how long a statement waits for a **lock**.
- `statement_timeout`: limits total execution time of a statement.
- JDBC query timeout: driver/framework may cancel the query on the client side.
- `Future.get(timeout)`: limits how long the test waits for a result, **does not necessarily stop SQL**.
- HTTP/socket timeout: applies to networking, does not replace DB lock policy.

A test should know which timeout fired and assert the error category/SQLSTATE when needed; do not treat every `TimeoutException` as proof of proper database locking.

## 17. Deadlocks: Testing Liveness Failures Without Hanging the Suite

Two transactions lock two rows in opposite orders:

```mermaid
sequenceDiagram
    participant A as Transaction A
    participant DB as PostgreSQL
    participant B as Transaction B
    A->>DB: UPDATE row X (lock X)
    B->>DB: UPDATE row Y (lock Y)
    Note over A,B: Barrier after first acquired locks
    A->>DB: UPDATE row Y (wait B)
    B->>DB: UPDATE row X (wait A)
    Note over DB: Deadlock detector aborts one transaction
```

PostgreSQL typically detects the deadlock and aborts one transaction with SQLSTATE `40P01`; on the Java side, Spring may translate the exception into a `DataAccessException` subtype depending on database/driver/translation version. Do not assert “A must fail, B must pass” because the victim is chosen by the engine.

### 17.1. What Should a Deadlock Test Verify?

- Two separate DB connections/transactions.
- A holds X and B holds Y before the barrier opens.
- The barrier waits **after each transaction holds its own lock**, not the same lock.
- After the barrier, each attempts to lock the other's row.
- One transaction rolls back and the other completes if the policy does not retry.
- If the service retries, both logical operations can eventually succeed within the retry budget.
- DB state and business invariants remain valid; no partial writes from the aborted transaction.
- Test awaits using bounded futures; no hanging DB sessions/locks left behind.
- When the test times out, log SQLState, lock waits, transaction IDs (if available and safe), and clean up.

**Do not build a destructive deadlock test against a shared production database.** Use a PostgreSQL Testcontainer/test-owned schema with dedicated rows. To reduce detector wait time, configure a test-only `deadlock_timeout` if permitted and appropriate, without altering global DB settings that affect other tests.

## 18. `@Transactional` in JUnit Can Cause False Positives

Spring `@Transactional` on a **test method** and on a **service method** do not mean the same thing across multiple threads:

- A test-managed transaction is usually bound to the **test thread** via Spring TestContext's ThreadLocal.
- Executor threads **do not automatically inherit** that test-managed transaction.
- A query on the test thread can see uncommitted fixtures if the test keeps its transaction open, while workers on other connections cannot.
- Spring service `@Transactional` works via proxy on worker threads when invoked on a managed bean.
- When the test method ends, Spring may roll back the test transaction, yet **does not roll back transactions already committed in worker threads**.

### 18.1. Anti-Pattern: Seeding Data and Running Workers Inside a Test Transaction

```java
@Test
@Transactional
void concurrencyTestCanBeMisleading() throws Exception {
    jdbc.update(
        "INSERT INTO stock_items (sku_id,available) VALUES (?,1)",
        skuId
    );

    // Test-managed transaction has not committed yet.
    // Worker threads use different transactions/connections.
    runTogether(
        () -> service.reserve(skuId),
        () -> service.reserve(skuId),
        Duration.ofSeconds(5)
    );
}
```

Workers may fail to see the stock row, or block on foreign keys/locks depending on the engine, producing an error that mimics a concurrency bug. The test might also read business state within the test transaction differently from what workers committed.

### 18.2. Safer Pattern

1. Seed fixtures via repository/`JdbcTemplate` **outside** a test transaction, or use `TransactionTemplate` and ensure the transaction commits.
2. Call application service beans through the Spring proxy inside each worker.
3. Each worker gets its own independent transaction/connection.
4. Await both `Future`s and properly capture exceptions.
5. Read final state through a fresh connection/transaction after commits.
6. Clean up **committed** worker data by test-owned IDs; do not rely on test-thread rollback.

If you need to test `@Transactional` code directly, use `TestTransaction.end()/start()` per Spring TestContext semantics when appropriate, being careful with the rollback flag and threads. For concurrency, it is usually clearer if the test method is **not** `@Transactional`.

## 19. Spring Boot + PostgreSQL Testcontainers: Real Infrastructure for Testing Races

A test class can use a PostgreSQL Testcontainer:

```java
@Testcontainers
@SpringBootTest(
    classes = InventoryApplication.class,
    properties = {
        "spring.main.allow-bean-definition-overriding=false"
    }
)
class ReservationConcurrencyIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("concurrency_it");

    @DynamicPropertySource
    static void database(DynamicPropertyRegistry registry) {
        registry.add(
            "spring.datasource.url",
            postgres::getJdbcUrl
        );
        registry.add(
            "spring.datasource.username",
            postgres::getUsername
        );
        registry.add(
            "spring.datasource.password",
            postgres::getPassword
        );
    }

    @Autowired JdbcTemplate jdbc;
    @Autowired ReservationService reservations;

    // Migrations create stock_items / reservations / outbox.
}
```

This is a **test skeleton**, requiring `InventoryApplication`, `ReservationService`, migrations, and real configuration. JUnit `@Testcontainers` manages lifecycle via annotations; module/class names change across Testcontainers major releases, so use consistent BOM/versions. A PostgreSQL container guarantees PostgreSQL `SELECT FOR UPDATE`, unique constraints, transaction isolation, and lock behaviors instead of H2 emulation.

### 19.1. Illustrative Gradle Dependencies

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-jdbc")
    runtimeOnly("org.postgresql:postgresql")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.testcontainers:junit-jupiter")
    testImplementation("org.testcontainers:postgresql")
    testImplementation("org.awaitility:awaitility")
}

tasks.withType<Test>().configureEach {
    useJUnitPlatform()
}
```

Depending on framework versions, coordinates/Testcontainers module names may vary. Gradle is not executed within the scope of authoring this lesson; when implementing in a real project, verify dependencies and Java version.

### 19.2. The Connection Pool Is Part of the Experiment

Two workers need two independent database connections. If HikariCP `maximumPoolSize=1`, worker A acquires the connection and waits at the post-SELECT barrier; worker B cannot get a connection to reach the barrier => **test deadlock caused by pool starvation**. This does not prove the business race was properly prevented.

To use a two-party after-read barrier:

- Allocate a pool large enough for at least two concurrent service transactions plus other infrastructure needs in the test.
- Ensure DB connection acquisition happens before signaling “after read”.
- Do not open an outer transaction on the test thread holding a connection while waiting for workers.
- On timeout, log active/pending pool connections, waiting barrier parties, and transaction statuses.
- Do not blindly raise pool size to infinity; test resource boundaries matching production configuration when the test aims to evaluate pool exhaustion.

### 19.3. Testcontainers Lifecycle and Spring Context Cache

A JUnit class-scoped static `@Container` can stop when the class finishes, while Spring TestContext may cache the `ApplicationContext` across classes. A cached DataSource pointing to the old mapped port causes `Connection refused` when the suite runs together. Use a container lifecycle long enough for the cached context, or close/avoid reusing contexts after container shutdown. `@DirtiesContext` manages the context cache, **not** deleting committed rows in a shared database.

## 20. API Integration: Two Concurrent HTTP Requests

When a bug occurs across HTTP → controller → service → database, a test calling the service directly does not verify routing, JSON binding, authentication, or API conflict mapping.

### 20.1. Real Test with `RANDOM_PORT`

```java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class InventoryHttpRaceIT {

    @LocalServerPort
    int port;

    @Autowired
    TestRestTemplate http;

    // PostgreSQL container + per-test fixtures/tenant.
}
```

A test calls `runTogether` with two `Callable`s sending `POST /api/v1/reservations`, with the same authenticated tenant and SKU stock=1. Each worker builds its **own request body and headers**, never reusing a mutable request builder. The API specifies one request succeeds and the other receives `409 Conflict` or a specific error; final PostgreSQL stock ≥ 0 and exactly one reservation committed.

### 20.2. Difference Between Starting Together and Reading Stock Together

A start latch only releases both HTTP clients together; each request experiences network latency, server request executors, authentication, and connection pools, so they may still execute sequentially. If you need to **force reproducing a same-read race**, put a test-only probe after the business `SELECT` inside the service and use a correlation/scenario ID so only test-owned requests pause at the barrier. Only then do you know both requests traversed the HTTP layer and hit **the exact hazard point**.

### 20.3. Test Thread Security Context Does Not Auto-Propagate to Workers

`@WithMockUser` or Spring SecurityContextHolder is usually thread-bound. When using a real HTTP client, send authentication tokens/headers per the contract on **every request**. If using MockMvc with Spring Security test helpers, apply `.with(jwt())`/mock user request post-processors to each request; never assume the test thread's principal was copied to `ExecutorService` threads.

### 20.4. Inspect Bodies/Responses of Both Requests

Never simply query stock and pass if one client hit a connection timeout/500. Assert:

- One response succeeds matching the schema.
- One response is rejected as a **business conflict** (not 500, 401, 415).
- Each request includes a correlation ID if supported by the contract.
- Committed reservation rows, stock, and outbox counts are consistent.
- Conflict retry is a business decision, not masked by HTTP client auto-retries.

## 21. Unique Constraints: Adding a Guardrail at the Database

Often a race is not about counters, but “two requests creating a booking for the same slot”. Code like:

```java
if (!bookingRepository.existsBySlotId(slotId)) {
    bookingRepository.save(new Booking(slotId, userId));
}
```

can suffer a check-then-act race: both A and B see an empty slot and insert. Use a unique constraint:

```sql
CREATE TABLE bookings (
    booking_id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    slot_id UUID NOT NULL,
    user_id UUID NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, slot_id)
);
```

### 21.1. Testing Two Simultaneous Inserts to the DB

With a start gate, two tasks attempt to insert the same `(tenant,slot)`:

- One insert commits.
- One insert fails with a unique violation (unless the application uses `ON CONFLICT ...` with different semantics).
- Final DB has exactly one booking.
- No duplicate downstream confirmation/outbox event.
- If the API returns 409, error mapping works properly; do not unnecessarily expose 500 to clients.
- Do not assume request A wins, as thread scheduling decides.

If you want to be sure both threads **entered the critical path**, use a probe before INSERT or DB instrumentation with connection boundaries; you still may not force both to write simultaneously because the unique index serializes the conflict, yet the unique constraint itself is the invariant under test.

### 21.2. Is a Constraint Enough?

A unique constraint prevents two booking rows in the DB, but if the application sends the `BookingConfirmed` email **before DB commit**, both A and B might send emails even if one transaction rolls back. Tests should check outbox inserts and DB booking commits in the same transaction; the sender should be idempotent. **Database uniqueness and external side-effect idempotency** are two distinct boundaries.

## 22. Spring `@Async` and Callbacks: Which Future Represents the Real Outcome?

Suppose a controller calls a method:

```java
@Async("notificationExecutor")
public CompletableFuture<Void> sendConfirmation(
        UUID orderId) {
    notificationAdapter.send(orderId);
    return CompletableFuture.completedFuture(null);
}
```

If the caller does not await the returned future and the test only checks HTTP `202 Accepted`, the notification may not have been sent yet. To verify the integration boundary:

```java
CompletableFuture<Void> result =
    notificationService.sendConfirmation(orderId);

result.get(10, TimeUnit.SECONDS);

assertThat(notificationStub.recorded(orderId))
    .hasSize(1);
```

However, if `notificationAdapter.send` only enqueues an async message/broker operation, the returned future still may not represent **terminal delivery**. Define semantics for each stage: accepted, queued, sent, acknowledged, delivered.

### 22.1. `@Async` Proxy and ThreadLocal

`@Async` does not take effect when calling an internal method of the same object (self-invocation), bypassing the Spring proxy; if a test instantiates via `new`, there is no proxy either. Transaction/security contexts, MDC, and custom ThreadLocals do not automatically transfer to worker threads across all executors. Explicit propagation/task decorators or passing identity/correlation in messages/arguments with proper security checks is required. Tests must verify context at the worker boundary rather than assuming an annotation copies all state.

### 22.2. Latch at the Adapter Boundary Instead of the Controller

An integration test checking two notifications sent concurrently can inject a test adapter wrapper:

```text
HTTP request --> Service --> Outbox --> Dispatcher
                                       |
                                       +--> Probe.beforeSend(orderId)
                                       |    CountDownLatch reached
                                       |    Wait release gate
                                       +--> External HTTP stub
```

After the test awaits `reached`, it knows the dispatcher **arrived right before send**; on release, wait for the provider stub/operation ledger to record the terminal result before asserting. Do not use `Thread.sleep(500)` to guess that the dispatcher ran.

## 23. Kafka/Messaging: An In-JVM Barrier Does Not Control the Broker

A listener receives an event, updates the database, and then acks/commits the offset. With Kafka, listeners may run on container threads; a test-controlled latch inside the listener only coordinates **Java code in that listener**:

- It does not force Kafka producer/partition assignment into arbitrary orders.
- It does not guarantee the record committed to the broker when the latch opens.
- It does not guarantee the offset committed when the listener method returns under different ack modes/configs.
- It does not replace producer idempotence, consumer inbox, or DB transactions.
- It does not coordinate consumers in another process/pod.

### 23.1. Testing Duplicate Delivery and Races

For instance, a `PaymentConfirmed` event is delivered twice to two workers:

1. Create event ID E, aggregate ID A, and DB fixture.
2. Ensure both handler invocations reach the same database inbox INSERT path; use a start gate or test probe before insert if needed.
3. Await both to reach terminal state and collect errors.
4. Query the inbox unique key `(consumerName,eventId)`, business rows, and outbox effects.
5. Assert one logical state transition, no duplicate refund/email.
6. If using Kafka Testcontainers, verify listener wiring and broker deliveries; the same consumer group/partition may process sequentially, so do not assume two records on the same partition run concurrently.
7. For queues with competing consumers or listener concurrency, choose routing carefully so contention genuinely happens on the business key.

### 23.2. Do Not Wait Only for a State That “Looks Done”

Polling the DB with `Awaitility` for `exists(eventId)` after the first delivery does not prove the **second duplicate** was received; you need a per-delivery completion probe/ledger, broker offset outcome, or downstream request history as appropriate. Counting inbox rows = 1 can also pass if the second delivery hasn't run yet. The test must signal each invocation's arrival/completion and await all `Future`/listener outcomes before concluding.

## 24. Races in Cache/Redis: Testing Stampedes and Distributed Locks

Two threads miss a cache key simultaneously and both call an expensive upstream API. A cache-stampede guard/single-flight mechanism should reduce duplicate recomputation, though semantics can vary:

```text
A: cache miss K
B: cache miss K
A: attempt acquire lock K
B: waits or returns stale value
A: compute -> set cache K
B: read computed value
```

### 24.1. Testing Single-Flight with a Latch at the Upstream Stub

- The upstream test stub has an `entered` latch and a `release` latch.
- A calls the cache loader; the stub signals entry into the operation without returning yet.
- B calls the loader for the same key.
- The test releases A and awaits both requests.
- Assert the upstream call count per contract (e.g., exactly one), verify both results are right, and check cache key TTL/version.
- Avoid `sleep` followed by asserting count=1 when B might not even have been scheduled; require **B to reach the cache-miss/lock path** or the operation outcome to complete.

### 24.2. A Redis Distributed Lock Is Not Like a Java Lock

`CountDownLatch` only coordinates test threads within one JVM. A Redis lock between two app instances needs testing for lock expiry, ownership tokens, stale owners, unlocking someone else's lock, network pauses, and fencing at downstream resources. A single-JVM test can catch some logical races, but does not prove production distributed locking. Use Redis Testcontainers and independent processes/contexts when real verification is required.

## 25. Connection Pool Starvation: When the Failure Is Resources, Not a Business Race

A concurrency test with three workers and pool size two:

```text
Worker A: holds DB connection, waits at barrier(3)
Worker B: holds DB connection, waits at barrier(3)
Worker C: waits for connection in Hikari pool
=> Barrier never reaches full parties, test times out.
```

This is a **test orchestration deadlock**, not evidence that the database prevents a race. Likewise, if a 2-thread executor runs 2 tasks holding their threads while waiting on a 3rd task to release a latch in the **same executor**, the 3rd task will never be scheduled.

### 25.1. Distinguishing Signs

| Symptom | Suspected Cause |
|---|---|
| Barrier parties waiting < expected | Worker failed to reach checkpoint |
| Hikari pending connections > 0 | Pool lacks slots or leaks connections |
| Executor active threads = pool size, tasks queued | Thread pool starvation |
| Test hook placed after SELECT FOR UPDATE | Lock prevents other worker from reaching barrier |
| One Future fails early, other worker waits forever | Failure not propagated / gate not released |
| Single test passes, whole suite times out | Shared locks/fixtures/pools/context |
| Thread count grows after each test | Executor cleanup improper |
| Kafka group not yet assigned | Listener readiness, not CPU sleep |

On failure, log barrier count/numberWaiting, latch counts, active connections, queued tasks, SQL lock waits, and thread stack traces where tooling allows. Never simply raise timeouts from 5 to 60 seconds to hide starvation.

### 25.2. Testing Intentional Resource Exhaustion

If the test's **actual goal** is checking connection pool limits, define expected backpressure/fail-fast/timeout and do not use a barrier requiring more connections than capacity. You can have A hold one connection, let B attempt acquisition and assert timeout behavior within a deadline, then release A and verify pool recovery. Never use a shared production datasource for tests that exhaust connections.

## 26. `CompletableFuture` and Structured Observation of Multiple Workers

`CompletableFuture.allOf(a,b)` can wait for all futures to complete, yet exception handling is easily hidden if you fail to call `join()/get()` or ignore `CompletionException`. Example:

```java
CompletableFuture<Outcome> a =
    CompletableFuture.supplyAsync(
        () -> reserveSafely(sku), testExecutor
    );

CompletableFuture<Outcome> b =
    CompletableFuture.supplyAsync(
        () -> reserveSafely(sku), testExecutor
    );

CompletableFuture.allOf(a, b)
    .get(10, TimeUnit.SECONDS);

Outcome one = a.join();
Outcome two = b.join();
```

**Do not use** the default common pool uncontrolled in integration tests if it is shared with unrelated library tasks, making cleanup/parallelism hard. Inject a test-owned executor, shut it down in `finally`, and verify termination. If using Java 21 virtual threads/structured concurrency APIs, the same rules apply for deadlines, cancellation, error propagation, and database connection bounds; virtual threads do not expand JDBC connections or change transaction semantics.

### 26.1. Future Timeout Does Not Automatically Cancel Tasks

When `allOf.get(timeout)` throws `TimeoutException`, underlying futures may keep running. The test must cancel/interrupt appropriately, stop test-owned executors, and quiesce external writes before cleaning up fixtures. Otherwise, background side effects may appear after another test begins.

## 27. Confirming the Test Actually Exercised the Target Interleaving

A race test is unreliable if it merely spawns two threads and asserts the final value. Add **evidence that the adversarial schedule actually occurred**:

- After `SELECT`, both A and B must report the same `observedVersion=0`.
- Probe `afterRead` must record received participants count = 2.
- The barrier releases only after both arrive; timeout must **fail the test**, not “skip”.
- After release, await both operations to reach terminal states.
- Business conflicts or retries must be classified; do not catch broad exceptions.
- Final DB invariants must hold and the test must verify committed state.
- If there are outbox/HTTP/Kafka effects, verify them at the proper boundary.

### 27.1. Adding Evidence Records to a Test Probe

A `BarrierProbe` can store thread-safe observations:

```java
record ReadObservation(
    UUID scenarioId,
    String worker,
    long version
) {}

final class ObservingProbe implements ConcurrencyProbe {

    private final ConcurrentMap<UUID, CyclicBarrier> barriers =
        new ConcurrentHashMap<>();

    private final ConcurrentMap<UUID, Queue<ReadObservation>> observed =
        new ConcurrentHashMap<>();

    void install(UUID scenarioId, int parties) {
        barriers.put(
            scenarioId, new CyclicBarrier(parties)
        );

        observed.put(
            scenarioId, new ConcurrentLinkedQueue<>()
        );
    }

    @Override
    public void afterRead(UUID id, long version) {
        CyclicBarrier gate = barriers.get(id);
        if (gate == null) return;

        observed.get(id).add(
            new ReadObservation(
                id,
                Thread.currentThread().getName(),
                version
            )
        );

        try {
            gate.await(10, TimeUnit.SECONDS);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new TestCoordinationException(e);
        } catch (TimeoutException | BrokenBarrierException e) {
            throw new TestCoordinationException(e);
        }
    }

    List<ReadObservation> observations(UUID id) {
        return List.copyOf(observed.get(id));
    }

    void remove(UUID id) {
        CyclicBarrier gate = barriers.remove(id);
        if (gate != null) gate.reset();
        observed.remove(id);
    }
}
```

`TestCoordinationException` is an assumed unchecked exception for test support. Call `remove` **after tasks complete/stop**, not while the barrier still has waiting participants. If a task can pass through the probe multiple times (retries), the test must identify generation and operation attempt; do not lump observations from retries together and mistake them for two independent workers reading together.

### 27.2. Asserting on Evidence

```java
List<ReadObservation> reads =
    probe.observations(scenarioId);

assertThat(reads).hasSize(2);

assertThat(reads)
    .extracting(ReadObservation::version)
    .containsExactlyInAnyOrder(0L, 0L);

assertThat(reads)
    .extracting(ReadObservation::worker)
    .doesNotHaveDuplicates();
```

Different thread names alone do not prove **two distinct transactions** if the application uses async handoffs/shared transaction paths; when needed, record connection/session IDs in the probe to verify independence. Avoid logging sensitive values from real business data.

## 28. Test Cleanup: Worker Exceptions Must Not Hang the Test

A dangerous pattern:

```java
Runnable workerA = () -> {
    performSetup();          // May throw.
    reached.countDown();
    release.await();
};
```

If `performSetup` throws before `countDown`, the test thread waits at `reached.await()` forever. If `release` never opens when an assertion fails, the worker outlives the test and may hold DB locks or connections.

### 28.1. Cleanup Always Opens Gates on Error Paths

```java
CountDownLatch reached = new CountDownLatch(1);
CountDownLatch release = new CountDownLatch(1);

Future<?> worker = pool.submit(() -> {
    try {
        enterCriticalPath();

        reached.countDown();

        if (!release.await(5, TimeUnit.SECONDS)) {
            throw new TimeoutException("Release gate timeout");
        }

        completeBusinessOperation();
        return null;
    } finally {
        // No unconditional reached.countDown here:
        // that would falsely claim critical path was reached.
    }
});

try {
    assertThat(reached.await(5, TimeUnit.SECONDS))
        .as("Worker must reach critical point")
        .isTrue();

    assertExpectedIntermediateState();

} finally {
    release.countDown();
    worker.cancel(true);
    pool.shutdownNow();

    assertThat(pool.awaitTermination(
        5, TimeUnit.SECONDS
    )).isTrue();
}
```

The snippet is a conceptual test fragment: an exception in the worker can occur **before** `reached`, causing the test to time out, after which `finally` releases, cancels, and cleans up. To preserve the root cause, after cleanup read `Future.get()` or store an `AtomicReference<Throwable>` per policy, since timeout alone can mask the original exception. Never place an unconditional `reached.countDown()` in the worker's `finally`: doing so turns a failure before the critical point into **false proof that the point was reached**.

### 28.2. Worker Interruption Must Be Preserved Properly

```java
try {
    gate.await(5, TimeUnit.SECONDS);
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    throw new IllegalStateException(
        "Worker interrupted while waiting", e
    );
}
```

Even better if worker logic handles interruption by returning without further writes. Never catch and ignore an interrupt to continue DB writes after the test cancelled. For blocking I/O, interruption may not stop immediately; use driver/socket/SQL timeouts and stop resource owners cleanly.

### 28.3. AssertJ/JUnit Assertions in Worker Threads

If you call `assertThat(...)` inside a worker, the assertion failure stays in the `Future`/`CompletionStage`; the test must await/`get()` so the failure propagates. A worker submitted via `execute(Runnable)` may just log an uncaught exception while the test thread turns green if it only checks DB state too early. Prefer `submit(Callable<T>)` and collect `Future.get` with a deadline.

## 29. Do Not Use `sleep` to Test “Nothing Happened”

Testing non-occurrence is often harder than positive outcomes. E.g., “B must not acquire the lock while A holds it”:

```java
// Weak and scheduler-dependent:
Thread.sleep(100);
assertThat(bHasAcquiredLock.get()).isFalse();
```

B might simply not have been scheduled yet; the test passes meaninglessly. A stronger proof:

1. A signals `lockAcquired` after the real database confirms A holds the lock.
2. B signals `attemptingLock` right before its statement on a separate connection.
3. The test observes B in a DB wait state via test-only diagnostics/lock tables where appropriate, or `lock_timeout` causes B to receive a **database-reported lock wait failure** before A releases.
4. The test releases A and verifies recovery of B/another attempt.
5. Assertions on terminal state and cleanup.

### 29.1. Negative Assertions Must Tie to an Event

If the contract is “do not send an email when the transaction rolls back”, wait until the transaction **has rolled back** and the dispatcher has processed all related outbox rows; then assert no email exists for that eventId. Do not merely sleep 500 ms and assert no calls: the email could be sent at 501 ms. You can use a quiescence barrier, processed-outbox marker, or bounded observation window combined with producer completion, depending on semantics.

If the contract only guarantees “do not send within 30 seconds”, a timed non-occurrence assertion can match that SLA; however, that tests **timing**, not proof that the effect never occurs at any time.

## 30. Testing Multi-Round Schedules: Repeated Barriers Do Not Mean Total Determinism

A race may require multiple interleavings: A reads before B, B reads before A, A updates before B, B updates before A, timeout after write, retry before commit. A single `CyclicBarrier(2)` after read enforces the same snapshot but does not control who updates first.

You can build a test harness with per-checkpoint gates:

```text
afterRead(A) ---+
                +--> test sees both read version 0
afterRead(B) ---+

test releases A's update gate
A attempts CAS and commits
test sees A completed

test releases B's update gate
B attempts stale CAS and receives conflict
```

Or flip A/B to test symmetry. This requires **distinguishing worker identity in the test-only hook** and avoiding holding locks incompatible with the gate sequence. Not every engine allows forcing an arbitrary commit order when transactions hold locks; if a test cannot force an interleaving without distorting production logic, verify invariants across multiple schedules and document coverage.

### 30.1. At Least Two Kinds of Tests

- **Deterministic controlled-interleaving test**: test hooks only at critical boundaries, assertions prove the race was exercised.
- **High-contention stress test**: many workers/iterations without hooks, verifying invariants/throughput/resource leaks; finds bugs outside designed schedules.

Stress tests do not replace deterministic regressions. Deterministic tests do not replace stress tests: a post-read barrier can miss races in caches, thread pools, transaction retries, shutdown, and messaging.

### 30.2. Bounded Stress Tests to Avoid Breaking CI

Cap worker counts, iterations, and resource quotas. Use distinct tenant/scenario IDs; never run 10,000 requests against a single unbounded bucket/DB. On failure, capture seeds/input IDs/interleaving evidence to reproduce. If a test relies on random scheduling, label it probabilistic, not “deterministic”.

## 31. Test Timeouts and Deadlines Need an Explicit Budget

A test with:

```text
ready.await(10 s)
start.await(10 s) x 2
futureA.get(10 s)
futureB.get(10 s)
await DB state(20 s)
cleanup termination(10 s)
```

can take far longer than the “10 s timeout” a reader assumes. Distinguish:

- **Barrier timeout:** max time each worker waits at a checkpoint.
- **Task operation timeout:** max duration for a JDBC/HTTP/broker call.
- **Future completion timeout:** how long JUnit waits for tasks.
- **Eventual observation timeout:** how long DB/consumer state has to converge.
- **Test overall timeout:** total budget for the entire test.
- **Cleanup timeout:** how long before reporting leaked workers/resources.

### 31.1. Deadlines Using `System.nanoTime`

```java
long deadlineNanos = System.nanoTime()
    + Duration.ofSeconds(15).toNanos();

long remainingNanos = deadlineNanos - System.nanoTime();
if (remainingNanos <= 0) {
    throw new TimeoutException("Test deadline expired");
}
// future.get(remainingNanos, TimeUnit.NANOSECONDS);
```

The snippet illustrates code inside a method capable of throwing `TimeoutException`. `System.nanoTime` measures elapsed/relative deadlines, unlike `System.currentTimeMillis` which can jump with wall-clock changes. Before **every** blocking call, recompute remaining time; when `remaining <= 0`, fail immediately with diagnostics, avoiding passing negative timeouts into wait APIs whose semantics might mean “wait forever”.

### 31.2. Limitations of JUnit `@Timeout`

`@Timeout` bounds test execution, but does not safely cancel all external DB locks, subprocesses, or background executors. Combine it with explicit cancellations/`finally`, resource ownership, and driver timeouts. JUnit timeout thread-execution modes can affect ThreadLocal/test-managed transactions; do not rely on `@Timeout` in place of cleanup logic.

## 32. Do Not Use a Fake Clock as a Barrier

For time-dependent behavior like “retry after 5 minutes”, use a controllable `Clock` or virtual scheduler to avoid real waiting. However, a fake clock **does not** bring two threads to the same critical section. Conversely, latches/barriers do not replace a clock for testing TTL/backoff: to test lease expiry, you need the right time source (e.g., PostgreSQL `now()`) and transaction semantics.

For example, cache TTL uses a ticker/fake clock; a race right as TTL expires uses a start gate or test hook to force two readers to see the expired cache together. The two controls complement rather than replace each other.

## 33. Database Connection vs Transaction Boundary Races

Multiple threads do not always mean multiple transactions:

- A connection might have `autoCommit=true`, making every statement its own transaction.
- `@Transactional` opens a transaction when the Spring proxy starts invocation, not when creating a Future.
- `REQUIRES_NEW` opens a separate transaction/connection per the transaction manager.
- Service calls on the same worker might reuse a connection while committing in between.
- Reactive database clients use subscriptions/contexts different from traditional ThreadLocals; blocking barrier tests can break the event loop.
- A mock repository lacks PostgreSQL locking, so it cannot verify deadlock/CAS engine behavior.
- A `READ COMMITTED` database differs from `REPEATABLE READ` and `SERIALIZABLE` in snapshots, conflicts, and retries.

### 33.1. Reading Committed State After Worker Completion

A `JdbcTemplate` on the test thread **does not** automatically know a worker's DB transaction committed if the test queries too early. Wait for `Future.get()`/service return after proxy commit, then query via a fresh connection/transaction. For asynchronous listeners, await a business completion signal/DB state. Never wrap the test in a transaction and compare an uncommitted snapshot against worker-committed state.

### 33.2. Do Not Force SERIALIZABLE to “Fix” Test Timing

If production uses `READ COMMITTED`, testing under `SERIALIZABLE` can turn a silent lost update into a serialization failure and mask the anti-pattern. Test at **production's actual isolation level** for protection semantics, and optionally add scenarios at other isolation levels to understand trade-offs. Never claim a Java barrier makes the database serializable.

## 34. Fixture Isolation: Let Races Happen Inside a Test, Not Between Tests

Integration tests intentionally create contention on the **same key within a scenario**, yet between independent scenarios must **not compete for each other's resources**. If every test uses fixed `skuId=SKU-1` and `tenantId=test`, parallel CI can mutate each other's stock and cause unreproducible failures.

### 34.1. ID Allocation Rules

```text
CI run     = pipeline-789
worker     = shard-03
scenarioId = new UUID per test method

Within one race scenario:
    both requests share:
      tenantId = T
      skuId    = S
      business reservation key (if conflict is desired)

Across separate scenarios:
    different tenantId/skuId/scenarioId
    own database rows, outbox events, cache keys
```

If two requests must contend for the **same booking slot**, share that slot ID within the scenario. If testing two independent users/tenants, use different keys and assert zero cross-tenant side effects. Never unconditionally generate a new UUID per request if doing so accidentally removes the very contention under test.

### 34.2. Resource Ownership

| Resource | Desired Scope | Cleanup Behavior |
|---|---|---|
| PostgreSQL rows | Tenant/scenario IDs | Delete only owned rows, or container teardown |
| Unique booking slot | Same slot within one race | Delete scenario's booking/slot after workers stop |
| Kafka topic/group | Test-owned when broker is shared | Do not reset offsets of other groups |
| Redis cache key/lock | Scenario namespace | Do not `FLUSHDB` shared Redis |
| Object storage key | Scenario/run prefix | Do not delete shared buckets |
| Java executor | Per test or helper-controlled | Cancel/shutdown/await termination |
| CountDownLatch/Barrier | Per invocation | Do not store in a shared static gate |
| Test-only probe | Map keyed by scenarioId | Clear when no waiters remain |
| Spring context | Bound to container lifetime | Do not reuse datasource pointing to stopped container |
| HTTP stub | Separate session/port/correlation | Reset after all callbacks are terminal |
| Scheduler/async workers | Test-owned job identity | Stop/join before cleanup |
| Metrics/probes | Scenario-scoped | Do not rely on unreset global counts |

### 34.3. JUnit `@Execution(CONCURRENT)` Requires Evaluating Shared State

JUnit 5 can run classes/methods in parallel depending on configuration. A static mutable map, `AtomicBoolean failOnce`, or `CyclicBarrier(2)` shared across tests can mix participants from different scenarios:

```text
Scenario A worker A1 reaches shared barrier
Scenario B worker B1 reaches shared barrier
Barrier(2) opens unexpectedly

A1/B1 are released even though A2/B2 haven't arrived.
Test reports false result / races wrong data.
```

Do not patch this by forcing `@Execution(SAME_THREAD)` across the whole suite without evaluating the goal; prefer proper scoping/ownership. You can guard finite shared test resources with JUnit `@ResourceLock`, though that does not replace business concurrency tests, and overly broad locks slow CI down.

### 34.4. Testcontainers, Spring Cache, and Ports

PostgreSQL/Kafka/Redis Testcontainers usually use dynamic mapped ports. When a Spring context stays cached longer than a test class's static containers, app beans can hold dead endpoints. Strategies:

- Container test classes get their own contexts and do not reuse contexts past container lifetime.
- Or shared containers follow suite lifecycle aligned with cached contexts.
- When contexts change, dynamic properties must point to the live container's endpoints.
- Never hardcode host mapped ports 5432/6379/9092 across multiple workers.
- Never delete another worker's data in a shared container merely because a row name resembles a fixture.

## 35. Race, Timeout, and Resource Testing Matrix

| ID | Scenario | What to Verify |
|---|---|---|
| C01 | Two tasks with ready/start latches | Both ready before release |
| C02 | One task fails to reach ready | Clear timeout, leak-free cleanup |
| C03 | One task throws before ready | Test does not report false reached |
| C04 | Start latch unreleased on assertion fail | `finally` opens the gate |
| C05 | Future task throws | `Future.get` propagates error |
| C06 | Single-thread executor + barrier(2) | Pool starvation detected, no infinite hang |
| C07 | Latch misused for reuse | One-shot semantics respected |
| C08 | Barrier reusable across two generations | Phases do not mix |
| C09 | One participant times out at barrier | Broken barrier, test fails properly |
| C10 | Participant interrupted | Restore interrupt + cleanup |
| C11 | Phaser party missing deregister | Timeout/termination detects it |
| C12 | Atomic increment two threads | Final total correct |
| C13 | Lost update non-atomic read/write | Controlled race reproduces bug in demo test |
| C14 | Optimistic lock same read version | One CAS success, conflict handled properly |
| C15 | Transparent retry after CAS conflict | Both final outcomes valid, no lost update |
| C16 | Conditional stock decrement from 1 | Only one reservation, stock ≥ 0 |
| C17 | Concurrent unique booking slot | Unique constraint blocks duplicate |
| C18 | `FOR UPDATE` already held + barrier after lock | Avoid fake-deadlock setup |
| C19 | A holds lock, B tries lock | B waits/fails per timeout policy |
| C20 | Two row locks in reverse order | Deadlock abort/retry, final invariant |
| C21 | Test method has outer `@Transactional` | Avoid broken uncommitted seeding |
| C22 | Worker calls Spring bean via proxy | Transaction boundary valid |
| C23 | Hikari pool smaller than barrier parties | Detect connection starvation |
| C24 | HTTP clients start together | Status codes valid, DB commit invariant |
| C25 | HTTP requests need same-read race | Post-service-SELECT probe confirms |
| C26 | Auth principal not propagated to threads | Explicit per-request auth valid |
| C27 | Async service Future returns early | Await actual terminal effect |
| C28 | Kafka listener duplicate | Await both delivery outcomes |
| C29 | Serial Kafka partition consumer | Do not falsely claim concurrent handler calls |
| C30 | Duplicate outbox send | Stable event ID, idempotent receiver |
| C31 | Concurrent Redis cache miss | Single-flight/downstream call count valid |
| C32 | Redis lock expired/stale owner | Fencing/ownership per policy |
| C33 | Worker Future timeout | Cancel + shutdown + await termination |
| C34 | Lock/SQL statement timeout | Distinguish DB vs Future error |
| C35 | Negative assertion “no email” | Await quiescence/producer completion |
| C36 | Same scenarioID reused across tests | Prevent probes from mixing participants |
| C37 | Four CI shards running concurrently | Do not share mutable fixtures |
| C38 | Spring context cached after container stop | Do not connect to dead endpoint |
| C39 | Two transactions commit same business row | Final exact state/version valid |
| C40 | Race with invalid intermediate transition | Audit catches it, not just final state |
| C41 | Service exception caught broadly | Test does not fake business conflict |
| C42 | Barrier hit twice on retry | Generation/attempt identity clear |
| C43 | `@Async` context/MDC propagation | Identity/security not lost |
| C44 | Virtual threads with small JDBC pool | Pool pressure handled properly |
| C45 | Eventual DB result arrives after HTTP 202 | Awaitility + completion signal |
| C46 | Test-only hook runs on unrelated prod request | Scope via scenario key |
| C47 | Fake clock combined with concurrency gate | Do not confuse TTL with thread scheduling |
| C48 | Cleanup while worker still in blocking I/O | Timeout/cancel and owner quiescence |
| C49 | Count right but wrong event IDs | Exact set / correlation assertion |
| C50 | High-contention stress test | Bounded workers, isolated, diagnostics |

**Select tests by risk**, rather than running C01–C50 end-to-end everywhere. C01–C11 test the harness, C12–C22 test DB concurrency, C23–C32 test resources/protocols, and C33–C50 test resilience, CI, and observability.

### 35.1. Some Combinations Should Be Split Into Two Tests

- Optimistic lock with same-read hook: tests CAS correctness; add a no-hook test under moderate load to cover broader schedules.
- Direct Spring service call: tests transactions/DB; add HTTP `RANDOM_PORT` to test auth/routing/error mapping.
- Direct Kafka handler invocation: tests business idempotency; add Kafka Testcontainers to test actual broker/listener wiring.
- Single-JVM Redis lock: tests API logic; add multi-process/container tests when proving distributed ownership.
- Timeout tests via fake clock: test policy; async gating tests via latch/barrier: test synchronization.

## 36. Diagnostic Table for Flaky Concurrency Tests

| Symptom | Possible Cause | Check |
|---|---|---|
| Test passes even though lost update bug exists | A/B ran sequentially | Probe after-read/same-version evidence |
| Test fails only on busy CI | Real race or pool/thread starvation | Error categories + pool/DB metrics |
| Test hangs at `CyclicBarrier.await` | Missing party, unarrived thread, lock holder wait | Barrier numberWaiting, stack traces |
| B never reaches barrier | Executor lacks threads | Active/queued task counts |
| B waits forever for connection | Hikari maximumPoolSize too small | Connection pool active/pending |
| A holds row lock, waits for B at barrier | Instrumentation deadlock | Move gate before lock |
| A Future has an exception, test stays green | Didn't await `get`/join | Propagate worker failure |
| `await(timeout)` returns false yet test keeps going | Ignored boolean | Throw coordination failure |
| Test times out and rows keep appearing | Workers not stopped | Cancel/await termination |
| Final stock non-negative yet two orders exist | Missing domain invariant assertion | Count reservations/outbox effects |
| COUNT matches but item IDs wrong | Duplicate/missing effects | Exact set + unique keys |
| HTTP test gets 401 instead of 409 | Security context did not propagate | Explicit auth per request |
| Single test green, suite fails | Shared static gate/fixtures | Scenario IDs + ownership |
| PostgreSQL row invisible inside worker | Uncommitted test fixture | Remove outer `@Transactional` |
| Database deadlock unexpected | Nondeterministic victim | Assert invariant/SQLState class |
| Intermediate state assertion wrong | Latch signaled before transaction commit | Signal post-commit or poll DB |
| Kafka duplicate test passes with only one delivered | Second completion never happened | Per-delivery ledger/probe |
| Redis cache stampede test flaky | B didn't reach cache-miss path | Test hook/attempt signal |
| Hikari connection leak | Futures interrupted but connections unclosed | Pool active count + teardown |
| B times out while A still unreleased | `finally` missing `countDown` | Review gate lifecycle |
| Test takes 60 s despite 10 s per-step timeouts | Sequential waits accumulated | Overall deadline |
| Test probe blocks unrelated requests | Global unscoped barrier | ScenarioId/correlation filter |
| False green from broad `catch Exception` | Infra bug mapped to CONFLICT | Catch exact domain exception |
| Cached Spring datasource points to stopped port | Context reused stopped container | Align lifecycles |

### 36.1. Coherent Debugging Workflow

1. Write down the **business invariant** to protect (one booking/non-negative stock/monotonic version...).
2. Specify the exact code point requiring contention: after SELECT, before INSERT, during CAS, while holding a lock, or async callback.
3. Confirm participant counts, executor capacity, and DB connections.
4. Check signals proving the target boundary was reached (ready/after-read/after-lock).
5. Await both futures, collect all exceptions, and classify business vs infrastructure failures.
6. Inspect committed DB state and external side effects.
7. On timeout, gather thread stacks, connection pool stats, DB lock waits, and structured probe logs.
8. Check fixture ownership, context, and container lifecycles if failures only occur in the full suite/CI.
9. Fix synchronization or the business invariant, rather than just extending sleeps/timeouts.
10. Keep a regression test with a deterministic gate and add bounded stress tests if risk is high.

## 37. Capstone Exercise: Two Requests Competing for the Last Seat

**Context:** A ticketing application has one seat left, `seatId=S`, in tenant T. Two customers A and B concurrently call `POST /api/v1/reservations`. Business contract: at most one active reservation for seat S; never two `ReservationConfirmed` events; one request returns success, the other returns 409 Conflict. The app uses Spring MVC, a Spring service, PostgreSQL, transactions, and an outbox.

### 37.1. Schema Protecting the Invariant

```sql
CREATE TABLE seats (
    seat_id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    available BOOLEAN NOT NULL DEFAULT TRUE,
    version BIGINT NOT NULL DEFAULT 0
);

CREATE TABLE reservations (
    reservation_id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    seat_id UUID NOT NULL,
    user_id UUID NOT NULL,
    status VARCHAR(20) NOT NULL
);

-- PostgreSQL partial unique index:
-- Only one active reservation per tenant/seat.
CREATE UNIQUE INDEX uq_one_active_reservation_per_seat
    ON reservations (tenant_id, seat_id)
    WHERE status = 'ACTIVE';

CREATE TABLE reservation_outbox (
    event_id UUID PRIMARY KEY,
    reservation_id UUID NOT NULL,
    event_type TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

There are two layers of protection: conditional update/optimistic locking on `seats` and the unique index on `reservations`. Clearly define semantics when a seat is released/cancelled, when status transitions ACTIVE→EXPIRED, and on retries. Do not rely solely on the unique index if seat stock/version logic remains broken.

### 37.2. Service Performing Conditional Update in the Same Transaction

```java
@Service
final class ReservationService {

    private final JdbcTemplate jdbc;
    private final ConcurrencyProbe probe;

    ReservationService(
            JdbcTemplate jdbc,
            ConcurrencyProbe probe) {
        this.jdbc = jdbc;
        this.probe = probe;
    }

    @Transactional
    public UUID reserve(
            UUID scenarioId,
            UUID tenantId,
            UUID seatId,
            UUID userId) {

        Boolean available = jdbc.queryForObject(
            """
            SELECT available
            FROM seats
            WHERE tenant_id=? AND seat_id=?
            """,
            Boolean.class, tenantId, seatId
        );

        // Test-only probe after read, before conditional write.
        probe.afterRead(scenarioId, available ? 1L : 0L);

        int reserved = jdbc.update(
            """
            UPDATE seats
            SET available=FALSE,
                version=version+1
            WHERE tenant_id=?
              AND seat_id=?
              AND available=TRUE
            """,
            tenantId, seatId
        );

        if (reserved != 1) {
            throw new ReservationConflictException(
                "Seat not available"
            );
        }

        UUID reservationId = UUID.randomUUID();

        jdbc.update(
            """
            INSERT INTO reservations
                (reservation_id,tenant_id,seat_id,user_id,status)
            VALUES (?,?,?,?,'ACTIVE')
            """,
            reservationId,tenantId,seatId,userId
        );

        jdbc.update(
            """
            INSERT INTO reservation_outbox
                (event_id,reservation_id,event_type)
            VALUES (?,?,'ReservationConfirmed')
            """,
            UUID.randomUUID(), reservationId
        );

        return reservationId;
    }
}
```

This is sample code; `ReservationConflictException` must be defined as unchecked and mapped to 409 in the controller. `Boolean available` can be null if the SQL value is nullable/missing; production code should handle missing seat/tenant and pass an explicit token/version. `probe.afterRead` uses the same `scenarioId` only in tests; in production it is a no-op. The service must run through the Spring transactional proxy, and the outbox insert must reside in the **same** database transaction.

### 37.3. Deterministic Gate via CyclicBarrier

```text
Given:
  Seat S, tenant T, available=true, version=0.
  No reservation rows, no outbox rows.
  Probe(scenario=R) has CyclicBarrier(2).
  Two users A/B with separate request IDs.

When:
  A starts reservation for S.
  B starts reservation for S.
  Both read available=true and reach after-read probe.
  Barrier releases both.
  A and B attempt conditional UPDATE simultaneously.

Then:
  Exactly one transaction commits seat reservation.
  One request returns success; other returns 409 domain conflict.
  Seat available=false, version=1.
  Exactly one ACTIVE reservation for T,S.
  Exactly one ReservationConfirmed outbox event.
  Every failed transaction leaves no partial reservation/outbox.
```

Use `runTogether` and `Outcome` to collect results, then query the database **after both futures finish**. Do not assert A is the winner; do not claim both JDBC UPDATE statements start at the exact same nanosecond. What matters is **evidence both reads saw available=true** and the invariant holds after CAS/unique constraint.

### 37.4. Anti-Example: Only Sleeping in the Test Method

```java
Future<?> a = pool.submit(
    () -> service.reserve(R,T,S,userA)
);

Thread.sleep(100);

Future<?> b = pool.submit(
    () -> service.reserve(R,T,S,userB)
);

Thread.sleep(1000);
assertThat(countReservations(T,S)).isEqualTo(1);
```

A may commit before B starts; the test passes on buggy code simply due to sequential execution. Or B may not have finished yet when counting; the test passes even though two reservations are written right afterward. Hence a controlled after-read probe and awaiting both futures are required.

### 37.5. End-to-End HTTP Version

Add a second test using `@SpringBootTest(RANDOM_PORT)` and two HTTP clients: never inject a test hook via a public query parameter in production. You can pass a test-only correlation/fixture tag through an authenticated test context or internal test configuration; never let external clients pick arbitrary barrier IDs to block production requests.

Await both responses; assert 201/409 per contract, valid error body, accurate stock/booking rows/outbox, non-bypassed user/tenant authorization, and safe per-request HTTP client instances/request bodies.

### 37.6. If Testing a Buggy No-Lock Implementation

In a **separate demo test**, replace the conditional update with `UPDATE seats SET available=false WHERE seat_id=?` and remove the unique constraint or simulate the business effect. After the barrier, both requests may return success even though the final stock boolean is false. This demonstrates why **asserting final flag = false is weak**; you need to check booking count, active reservation uniqueness policy, event/outbox count, and response outcomes.

Never drop unique constraints in production or a shared database just to “see the bug”; demos belong in a dedicated test schema/container serving no real traffic.

## 38. Extended Exercises and Challenges

### 38.1. Lab A — CountDownLatch Replacing Sleep in an API Test

**Prompt:** Write a test where two threads update the same stock item. First use `Thread.sleep` and observe run-to-run variability; then replace with `ready(2)` and `start(1)`. Document the new scope verified: both workers are ready before release, though reading the same version is not yet guaranteed.

**Acceptance criteria:** every worker future awaited; no unbounded awaits; executor cleaned up in `finally`; stock non-negative; test uses no global fixture.

### 38.2. Lab B — Creating a Post-Read Race with CyclicBarrier

**Prompt:** Create a `ConcurrencyProbe` on the service path right after `SELECT` and before `UPDATE`. Both transactions must record the same `version` in the probe and wait together at the barrier. Compare a non-CAS implementation against CAS.

**Acceptance criteria:** barrier has exactly two participants; read-version observations = [0,0]; no barrier while holding a `FOR UPDATE` lock; final state/exception classification matches contract.

### 38.3. Lab C — Testing Pessimistic Locks Without Self-Deadlock

**Prompt:** A uses `SELECT FOR UPDATE` to lock seat S and signals `lockAcquired`; B signals `aboutToAcquire` and then attempts to acquire the lock. Use a test-only `lock_timeout` or DB lock diagnostics to prove contention, then release A. Avoid placing a barrier after the lock for A/B.

**Acceptance criteria:** A and B on separate connections, bounded test, one clean commit per business semantics; no connection leak.

### 38.4. Lab D — Kafka Duplicate Event

**Prompt:** Inject two handler invocations with the same eventId/aggregateId into the Spring service using a start gate before inbox claim; then expand to Kafka Testcontainers with real routing/group config.

**Acceptance criteria:** one logical state change, one outbox event, both delivery invocations have terminal signals rather than just waiting for a row to exist.

### 38.5. Lab E — Connection Pool Starvation

**Prompt:** With pool size 2, create two transactions holding connections and waiting at a gate; a third task requests a connection. Check timeout/backpressure per policy, then release and prove pool recovery. Do not use a 3-party barrier behind connection acquisition unless the goal is illustrating a harness deadlock.

**Acceptance criteria:** diagnostics state pool active/pending; bounded test; does not exhaust shared CI resources.

### 38.6. Lab F — Parallel CI Execution

**Prompt:** Run four request scenarios concurrently, each with two workers contending on their **own** key. Use a `scenarioId → Probe` map, test-owned rows/UUIDs, and owner-scoped cleanup.

**Acceptance criteria:** no mixing of participants across barriers, no global static latches, no deletion of another scenario's rows, sufficient IDs logged on failure to replay.

## 39. Self-Assessment Questions

1. Why does `Thread.sleep(100)` fail to prove request A reached `SELECT`?
2. How does a start gate differ in purpose from an after-read barrier?
3. Why are two submitted `Future`s not guaranteed to run in parallel?
4. When do you choose `CountDownLatch` over `CyclicBarrier`?
5. Once a latch count reaches zero, can it be reset for reuse?
6. In `CountDownLatch.await(timeout)`, what does returning `false` mean?
7. Why must you call `Future.get()` instead of only checking `done`?
8. Does `Future.get(timeout)` automatically cancel the DB query on timeout?
9. What does a `CyclicBarrier(3)` with a two-thread executor lead to?
10. When `CyclicBarrier` breaks due to a participant timeout, how do the remaining threads handle it?
11. When is `Phaser` a better fit than a fixed barrier?
12. Does `Semaphore` enforce a resource limit or a rendezvous between threads?
13. Why must a test hook be scoped by scenario ID?
14. How can a hook after `SELECT FOR UPDATE` create a fake deadlock?
15. Does memory happens-before from a latch cause PostgreSQL to commit?
16. Does `@Transactional` on a test method propagate to executor threads?
17. Why must seed fixtures commit before worker threads read them?
18. Why does a database connection pool of size one prevent a two-worker barrier from opening?
19. How does optimistic locking via `WHERE version=?` prevent lost updates?
20. If a service automatically retries CAS conflicts, does the assertion “one success, one conflict” still hold?
21. Why does atomic `UPDATE counter=counter+1` differ from read–modify–write in Java?
22. Does a unique constraint automatically prevent duplicate external emails?
23. Is the PostgreSQL deadlock victim always transaction B?
24. When testing pessimistic locks, how do you prove B reached the attempt without sleep?
25. Why is `@WithMockUser` on the test thread insufficient for real HTTP clients on executor threads?
26. Can a concurrent MockMvc test verify TCP server scheduling?
27. When a Kafka consumer processes messages on the same partition sequentially, can you use that test to claim concurrent handler calls?
28. Why must you wait until the second duplicate delivery reaches terminal state before asserting a single inbox row?
29. Can a Redis distributed lock be proven using a `CountDownLatch` in a single JVM?
30. Why is `CompletableFuture.allOf` insufficient without inspecting exceptions?
31. If a worker throws before `reached.countDown`, should you call `countDown` in `finally` so the test passes?
32. Why is a negative assertion like “no email sent after 500 ms” weak?
33. How do `System.nanoTime` and a controllable `Clock` solve two different needs?
34. Does a 10,000-iteration stress test replace a deterministic after-read test?
35. Why is an exact business ID set more important than a final count?
36. Why might a failure that only appears during parallel suite execution be caused by a shared static barrier?
37. Does `@DirtiesContext` delete committed DB rows and Kafka messages?
38. If a worker is interrupted while waiting at a gate, why must the interrupt flag be restored?
39. Does a test asserting only `stock=0` detect two successful reservations?
40. When should an integration test move from in-JVM threads to two app processes/containers?

## 40. Checklist Before Adding Concurrency Integration Tests to CI

- [ ] Business invariant is explicitly written before creating threads.
- [ ] Contention location is identified: start, after read, before update, lock acquisition, or side-effect boundary.
- [ ] `Thread.sleep` is never used as a ready/completion signal.
- [ ] If using a start gate, a ready latch covers all participants before release.
- [ ] If a same-read race is needed, a probe/barrier sits directly **after read, before write**.
- [ ] Multi-worker barriers are never placed inside the same exclusive row lock.
- [ ] Executor has enough threads for all participants to reach the gate.
- [ ] Connection pool has enough DB connections for test semantics.
- [ ] Every `await` and `Future.get` has a bounded timeout.
- [ ] Boolean return of `await(timeout)` is asserted/handled, never ignored.
- [ ] `BrokenBarrierException`/`InterruptedException` are propagated and cleaned up.
- [ ] Interrupted workers restore the interrupt flag per policy.
- [ ] Worker exceptions are collected via `Future`/completion stages.
- [ ] No broad `catch (Exception)` assuming all errors are business conflicts.
- [ ] Gates/latches are released on failure paths (`finally`).
- [ ] `Future.cancel` and executor shutdown/await termination are executed.
- [ ] On test timeout, diagnostics cover barrier/latch/pool/DB state.
- [ ] Test hooks are no-ops outside tests and scoped by scenario ID.
- [ ] Test probes capture evidence of matching reads/versions when needed.
- [ ] Static barriers are never reused across different scenarios/CI workers.
- [ ] DB fixtures commit before worker threads start.
- [ ] JUnit tests are not wrapped in outer transactions that skew snapshots when committed observation is required.
- [ ] `@Transactional` services are invoked through the real Spring proxy.
- [ ] Test isolation level and SQL engine match production risk.
- [ ] PostgreSQL unique/CAS/row locks are tested with Testcontainers when critical.
- [ ] Optimistic locking tests classify conflicts/retries per contract.
- [ ] Pessimistic locking tests do not self-deadlock the test harness.
- [ ] Deadlock tests do not hardcode a fixed victim and have bounded cleanup.
- [ ] Assertions verify final committed business state and exact affected IDs.
- [ ] For outbox/HTTP/Kafka, verify logical side effects, not just DB stock.
- [ ] Async consumer completion is proven before asserting duplicate paths.
- [ ] HTTP tests supply independent authentication per request.
- [ ] Tests use a real HTTP server when verifying network/server threading.
- [ ] Multi-process Kafka/Redis guarantees are not inferred from in-JVM latches.
- [ ] At least one deterministic controlled-interleaving regression test exists for dangerous races.
- [ ] Any stress tests are bounded, isolated, and provide diagnostics/replay hints.
- [ ] Time-based behaviors use a fake clock/virtual scheduler where appropriate.
- [ ] Test-owned tenant, scenario, row, topic, cache, object, and executor IDs are explicit.
- [ ] Background workers/listeners stop before shared resources are cleaned up.
- [ ] Never truncate shared tables, flush shared Redis, or reset another worker's Kafka group.
- [ ] Spring context cache and Testcontainers lifecycles are compatible.
- [ ] No leaked threads, connections, locks, or test hooks after failures.
- [ ] Tests run standalone, in the full suite, and in parallel without order dependencies.
- [ ] Scope is explicitly reported: start synchronization, same-read interleaving, DB locking, HTTP, broker, or distributed processes.
- [ ] Explicitly documented what the test proves and what it **does not** prove.

## Conclusion

**Stable concurrency tests are not built by sleeping longer, but by coordinating at the exact point and observing the right outcome.** `CountDownLatch` fits waiting for workers to be ready or opening a gate; `CyclicBarrier` fits workers meeting at a checkpoint; `Phaser` helps with multiple stages. `Future`, timeouts, and cleanup turn worker failures into clear test failures rather than false greens.

When a bug lives in read–modify–write, place a barrier **after read and before write** so two transactions genuinely observe the same version, then verify the database protects the invariant via atomic SQL, unique constraints, optimistic locking, or pessimistic locks. However, never place a barrier after acquiring the same exclusive row lock, never confuse memory happens-before with a database commit, and never assume two in-JVM threads prove distributed coordination across pods.

In **integration tests**, use **JUnit, Spring TestContext, and PostgreSQL Testcontainers**, committed fixtures, Spring proxy services, scoped test-only probes, and bounded futures to deliberately reproduce races and verify committed state and side effects. When thread pools, connections, callbacks, CI workers, and containers all have explicit ownership and lifecycles, the test suite catches real concurrency bugs without `Thread.sleep`, flaky timing, or test-coordination-induced false conclusions.
