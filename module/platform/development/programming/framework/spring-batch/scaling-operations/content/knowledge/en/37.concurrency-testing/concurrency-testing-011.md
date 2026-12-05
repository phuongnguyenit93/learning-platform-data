# Testing ordering and race conditions in Spring Batch

> **Chapter:** Testing concurrency  
> **Goal:** Design tests that reproduce **processing order**, **race condition**, lost update, duplicate write, checkpoint drift, and stale worker bugs when scaling Spring Batch with multi-threaded steps, parallel steps, local/remote partitioning, and remote chunking. Exercises use **Spring Batch 5.2.x**, **Java 17**, **JUnit Jupiter 5**, Spring Batch Test, PostgreSQL, and `java.util.concurrent` primitives.  
> **Principle:** Tests must prove **business invariants** across multiple interleavings—never run once and claim "no bugs seen".

## 1. Problem: same input, different outcomes as workers scale

A job reads 100,000 payment events, processes chunks of 200, and writes to PostgreSQL. On a single thread, valid event counts and balances are always accurate. When configuring an 8-thread `TaskExecutor`, occasionally:

- An event is written twice after retry or broker redelivery.
- Two threads read the same item from a non-thread-safe reader.
- Item B finishes before A, making the final state depend on write order.
- A chunk commits yet the checkpoint never persists; restart replays data.
- Two partitions have overlapping ranges.
- An old worker loses its lease yet keeps writing after a new worker claims ownership.
- The job ends `COMPLETED` while business output is missing records.

Bugs often **vanish** when adding `System.out.println`, running under a debugger, or reducing thread counts. That is the hallmark of timing-sensitive bugs: observation or extra logging shifts execution schedules.

Our approach in this lesson:

1. Explicitly specify **correctness invariants** before running tests.
2. Force **deliberate interleavings** using latches/barriers rather than hoping races appear by luck.
3. Verify both **Spring Batch metadata** and **business effects** across source and sink.
4. Run integration tests against databases/middleware with matching semantics rather than mocks alone.
5. Add stress/chaos tests to discover new interleavings, without treating stress tests as substitutes for deterministic unit reproduction.

## 2. Distinguishing types of ordering

In Spring Batch, "order" has multiple meanings:

| Order type | Question | Guaranteed automatically by framework? |
| --- | --- | --- |
| **Source order** | Which item does the reader return first? | Depends on reader and snapshot/SQL ordering |
| **Processor start order** | Which thread starts processing first? | Non-deterministic under parallel execution |
| **Processor completion order** | Which item finishes processing first? | Non-deterministic |
| **Chunk composition** | Which items land in the same chunk? | Can vary in multi-threaded steps |
| **Writer invocation order** | Which chunk reaches the writer first? | Non-deterministic |
| **Transaction commit order** | Which chunk commits first? | Depends on scheduling/locks |
| **Message delivery order** | In what order does the broker deliver chunks/partitions? | Per transport/consumer/partition contract |
| **Business order** | Which version is permitted to apply first? | Must be explicitly defined by the application |

Per [Spring Batch 5.2 — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/5.2/scalability.html), adding a `TaskExecutor` to a chunk step executes chunks across multiple threads and **items are no longer processed in strict order**; chunks can contain non-contiguous items compared to single-threaded runs.

Thus a test like:

```java
// ANTI-PATTERN in a multi-threaded Step:
assertEquals(
    List.of("event-1", "event-2", "event-3"),
    emittedEventIds);
```

can fail even when results are completely valid, if business logic only requires **all three events with zero duplicates**. Conversely, a set-comparison test can PASS even if business logic requires **version 2 to be written after version 1**.

### Test exact order or test order invariance?

- **Order-insensitive pipeline:** verify **multisets**, counts, checksums, and business outputs; never assert raw writer invocation order.
- **Per-key ordered pipeline:** verify ordering/versions **within the same aggregate/key**, without requiring global order across distinct keys.
- **Globally ordered pipeline:** build a **serialization/reordering** stage at the pipeline tail or a single-writer design; never expect `TaskExecutor` to preserve order automatically.

## 3. Defining correctness invariants before testing

Running in parallel and asserting only `BatchStatus.COMPLETED` is **insufficient**.

A test contract for an invoice-import batch:

| Invariant | How to observe |
| --- | --- |
| **No valid items lost** | Source vs. sink business event ID sets/multisets |
| **No duplicated effects** | `UNIQUE(source_system,event_id)`, event ledger, effect counts |
| **No duplicated external side effects** | Idempotency keys + provider status/reconciliation |
| **No silent payload mutation** | Canonical payload hashes or field-by-field comparison |
| **Monotonic per-key versions** | Latest applied version/sequence never moves backward |
| **Non-overlapping partition ranges** | Intersection of file IDs / ID intervals is empty |
| **Old owner blocked post-reclaim** | Fencing token validated at commit |
| **Safe checkpoints/restarts** | Post-crash + restart output equals clean-run reference |
| **Valid job metadata** | `JobExecution`/`StepExecution` statuses, retry/skip/rollback |
| **No deadlocks/hangs** | Every future/phase has timeouts and cleanup |
| **Resources reclaimed** | Connection pools, threads, and open file handles within tested bounds |

### Multiset vs. set

Suppose the source requires **each event ID to appear exactly once**, and output produces `[A,A,B]`. Comparing `Set.of(A,B)` masks the duplicate A. Check:

- Unique IDs and per-ID counts;
- total records/multiset;
- business rows/effects;
- payload/version of every ID.

If business rules **permit** the same `eventId` multiple times as versioned updates, include the business version in the unique key or apply version guards—never apply "count each ID once" blindly across all domains.

### Example contract

```text
source immutable event IDs:  E1 ... E100000
eligible IDs:               99950
quarantine/rejected:        50

After completion:
  count(distinct applied event keys) = 99950
  missing eligible keys              = 0
  duplicate business effects         = 0
  payload conflicts                  = 0
  quarantine count                   = 50
  per-key applied version monotonic  = true
```

These numbers are examples. Skip thresholds and "eligible" semantics must come from business requirements, never by silently dropping 50 items to make a job look green.

## 4. Common race conditions in Spring Batch

| Race | Dangerous interleaving | Consequence |
| --- | --- | --- |
| **Check-then-act** | Two workers both `SELECT status=READY` before `UPDATE` | Both claim the same file |
| **Lost update** | Both read `balance=100`, then write `110` and `120` | One update is lost |
| **Compound operation** | `get` then `set` on `AtomicInteger` | Lost increment despite atomic primitives |
| **Non-thread-safe reader** | Two threads mutate cursor/stream state | Duplicated or skipped items |
| **Shared mutable processor** | Processor stores mutable `currentItem` in singleton | Item A's payload mixes with B's |
| **Concurrent writer buffer** | Two threads append/clear the same buffer | Corrupted output data |
| **Stale overwrite** | Version 2 commits first, version 1 commits later | Final state regresses |
| **Partition overlap** | Ranges `[1,100]` and `[100,200]` both include 100 | Event 100 processed twice |
| **Commit/checkpoint gap** | DB commit succeeds, metadata checkpoint unsaved | Restart replays already-written data |
| **Broker redelivery** | Worker commits then crashes before ACK | Another worker processes the same chunk |
| **Lease expiration** | Worker A pauses, B reclaims, A wakes up | Stale worker keeps writing |
| **Global vs. thread-bound TX** | Test thread holds TX while workers use own TXs | Test sees unexpected visibility/rollback |
| **Concurrent Job launches** | Two schedulers see "not running", both launch | Contend on same `JobInstance`/input |
| **Metadata race** | Two processes update the same `StepExecution` | Optimistic locking / lifecycle errors |

Some of these are **in-JVM data races**; others are **transaction races across DB sessions** or **distributed ordering races**. Fixing one class does not automatically solve the others.

## 5. Testing toolkit and roles

| Tool | When to use? | Limitations |
| --- | --- | --- |
| `CountDownLatch` | Force two threads to reach a rendezvous before continuing | One-shot; does not verify business semantics |
| `CyclicBarrier` | N threads meet across multiple rounds/phases | Missing worker causes timeout / `BrokenBarrierException` |
| `Phaser` | Multi-phase coordination with dynamic party registration | Requires careful phase and timeout management |
| `ExecutorService` / `Future` | Spawn workers, retrieve exceptions, bound waits | Must `shutdown`/`awaitTermination` |
| `AtomicInteger` / locks | Demo/fix in-memory races | Does not guard cross-JVM/DB business effects |
| JUnit 5 `@Test`, `@Timeout` | Test assertions and outer timeouts | Test timeouts do not replace resource cleanup |
| `@SpringBatchTest`, `JobLauncherTestUtils` | Spring Batch 5.2 Job/Step integration tests | Requires real `JobRepository`/`DataSource` and context |
| `StepScopeTestUtils` | Test step-scoped components | Does not spawn parallel `StepExecution`s |
| PostgreSQL test DB / Testcontainers | Row locks, isolation, unique constraints, deadlocks | Differs from prod if schemas/pools/isolation mismatch |
| Broker test container | Redelivery, ack/reply, DLQ, consumer concurrency | Must use real adapters and policies |
| Metrics + structured logs | Spot interleavings, retries, and metadata conflicts | Heavy logging can alter timing |
| Chaos/fault-injection harness | Simulate crashes, lost ACKs, pauses, timeouts | Does not replace invariant tests with clear oracles |

### Never rely on `Thread.sleep` to "induce a race"

```java
// UNRELIABLE: speed varies across CI hosts.
Thread.sleep(10);
assertEquals(...);
```

`sleep` can help simulate latency in a dedicated test, yet is never a **synchronization point**. To make two workers pass the read step simultaneously, use latches/barriers to control ordering directly.

### Put timeouts on every wait

```java
if (!bothReady.await(3, TimeUnit.SECONDS)) {
    throw new AssertionError("Workers did not reach the race point");
}
```

A deadlocked race test must fail within bounded time and clean up; never let CI pipelines hang forever. Avoid using `assertTimeoutPreemptively` recklessly around tests relying on Spring Test's `@Transactional`: preemptive timeouts run on another thread, losing thread-bound transaction contexts.

## 6. Happens-before: why tests need real synchronization?

In the Java Memory Model, **happens-before** ordering determines when one thread is guaranteed to observe another thread's actions.

`CountDownLatch` example:

```java
Thread A:
    payload = "ready";
    ready.countDown();

Thread B:
    ready.await();
    assertEquals("ready", payload);
```

Per the [JDK 17 CountDownLatch Javadoc](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/CountDownLatch.html), actions prior to `countDown()` on one thread happen-before actions following a successful return from `await()` on another thread, once the count reaches zero.

However:

- `CountDownLatch` does not make arbitrary shared mutable objects thread-safe.
- Only individual `AtomicInteger.get()` and `AtomicInteger.set()` calls are atomic; the compound `get→compute→set` sequence is **not atomic**.
- `volatile` provides visibility/ordering guarantees yet does not make `count++` an atomic increment.
- `synchronized`, `Lock`, and atomic CAS must cover the **exact same critical section**.
- Across two JVMs, in-memory happens-before does not govern database commit ordering or broker delivery.

In concurrency tests, use synchronization to **schedule the exact scenario under test**, never as a hidden "fix" in production code.

## 7. JUnit 5: deterministically reproducing a lost update

Deliberately buggy counterexample: using `AtomicInteger` with a split **read–modify–write**. Both threads read the same value before either writes:

```java
package com.example.batch.concurrency;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;

import org.junit.jupiter.api.Test;

class LostUpdateTest {

    @Test
    void deliberatelyReproducesLostUpdate() throws Exception {
        AtomicInteger counter = new AtomicInteger(0);
        CountDownLatch bothRead = new CountDownLatch(2);
        ExecutorService pool = Executors.newFixedThreadPool(2);

        Callable<Void> wrongIncrement = () -> {
            int snapshot = counter.get();   // both read 0
            bothRead.countDown();
            if (!bothRead.await(3, TimeUnit.SECONDS)) {
                throw new AssertionError("Both workers did not read");
            }

            counter.set(snapshot + 1);      // both set 1
            return null;
        };

        try {
            Future<Void> a = pool.submit(wrongIncrement);
            Future<Void> b = pool.submit(wrongIncrement);
            a.get(5, TimeUnit.SECONDS);
            b.get(5, TimeUnit.SECONDS);

            // Demonstrates the BUG in the anti-pattern, not a production target.
            assertEquals(1, counter.get());
            assertTrue(bothRead.getCount() == 0);
        } finally {
            pool.shutdownNow();
            assertTrue(pool.awaitTermination(5, TimeUnit.SECONDS));
        }
    }

    @Test
    void atomicIncrementPreservesBothUpdates() throws Exception {
        AtomicInteger counter = new AtomicInteger();
        CountDownLatch begin = new CountDownLatch(1);
        ExecutorService pool = Executors.newFixedThreadPool(2);

        Callable<Void> correctIncrement = () -> {
            if (!begin.await(3, TimeUnit.SECONDS)) {
                throw new AssertionError("Start signal missing");
            }
            counter.incrementAndGet();       // single atomic operation
            return null;
        };

        try {
            Future<Void> a = pool.submit(correctIncrement);
            Future<Void> b = pool.submit(correctIncrement);
            begin.countDown();
            a.get(5, TimeUnit.SECONDS);
            b.get(5, TimeUnit.SECONDS);

            assertEquals(2, counter.get());
        } finally {
            pool.shutdownNow();
            assertTrue(pool.awaitTermination(5, TimeUnit.SECONDS));
        }
    }
}
```

**Learning point:** the first test **deliberately asserts the buggy behavior** to demonstrate the race. In tests guarding production code, assert the **correct outcome (=2)** so the test fails if someone reintroduces the broken implementation.

### Is `AtomicInteger` enough for Spring Batch?

No. `AtomicInteger.incrementAndGet` handles a counter **within a single JVM**. When two remote workers update balances in PostgreSQL, you need transactions/locking/conditional `UPDATE`s or a business ledger. Even an atomic database `UPDATE` can be **applied twice** on replay after a lost ACK—idempotency is required.

## 8. Testing ordering: B finishes before A while data remains accurate

Example where items A and B are submitted in order A then B, yet finish in order B then A via a test-controlled interleaving:

```java
package com.example.batch.concurrency;

import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.*;

import org.junit.jupiter.api.Test;

class CompletionOrderTest {

    @Test
    void completionOrderNeedNotEqualSubmissionOrder() throws Exception {
        ExecutorService pool = Executors.newFixedThreadPool(2);
        CountDownLatch aWaiting = new CountDownLatch(1);
        CountDownLatch bCompleted = new CountDownLatch(1);
        ConcurrentLinkedQueue<String> finished =
                new ConcurrentLinkedQueue<>();

        try {
            Future<?> a = pool.submit(() -> {
                aWaiting.countDown();
                try {
                    if (!bCompleted.await(3, TimeUnit.SECONDS)) {
                        throw new AssertionError("B did not complete");
                    }
                } catch (InterruptedException ex) {
                    Thread.currentThread().interrupt();
                    throw new RuntimeException(ex);
                }
                finished.add("A");
            });

            Future<?> b = pool.submit(() -> {
                try {
                    if (!aWaiting.await(3, TimeUnit.SECONDS)) {
                        throw new AssertionError("A was not ready");
                    }
                } catch (InterruptedException ex) {
                    Thread.currentThread().interrupt();
                    throw new RuntimeException(ex);
                }
                finished.add("B");
                bCompleted.countDown();
            });

            a.get(5, TimeUnit.SECONDS);
            b.get(5, TimeUnit.SECONDS);

            // Fixed interleaving forced by THIS test, not a Batch contract.
            assertEquals(List.of("B", "A"),
                    new ArrayList<>(finished));

            // Order-insensitive business pipeline: both A and B must exist.
            assertEquals(java.util.Set.of("A", "B"),
                    new java.util.HashSet<>(finished));
        } finally {
            pool.shutdownNow();
        }
    }
}
```

**Never** turn the `["B","A"]` assertion into a mandatory condition for every Spring Batch multi-threaded job. This test illustrates that completion order can differ from submission order; the correctness contract of an order-insensitive pipeline is **no missing/no duplicate items**, not completion order.

If business logic requires processing the same key in sequence, add per-key serialization or version guards; see section 14.

## 9. Testing shared readers: catching duplicate/missed items instead of checking status alone

Many Spring Batch readers hold mutable cursors, buffers, or `ExecutionContext` state. `FlatFileItemReader` is **not thread-safe** when used directly as a shared reader in a multi-threaded step; Spring Batch provides `SynchronizedItemStreamReader` to synchronize `read()` when needed.

### Bug pattern to catch

```text
Reader cursor = 100
    T1 reads cursor 100, hasn't incremented yet
    T2 reads cursor 100, hasn't incremented yet
    T1 returns item 100 and increments cursor
    T2 returns item 100 and increments cursor

Output: item 100 duplicated, item 101 lost.
```

This is an illustrative interleaving, **not claiming `FlatFileItemReader` internally manifests this exact bug**. A reader can corrupt state in other ways when its thread contract is violated.

### Test invariants

Given a source snapshot with unique IDs from 1 to 10,000:

```text
expectedCount = 10,000
actual total outputs = 10,000
count(distinct eventId) = 10,000
missing IDs = empty
duplicate IDs = empty
payload checksum = expected
```

A test asserting only `assertEquals(10_000, stepExecution.getReadCount())` can still miss duplicates/gaps if counts reflect faulty reads. Reconcile **actual IDs**.

### A decorator does not solve every restart issue

```java
@Bean
SynchronizedItemStreamReader<Invoice> safeReader(
        FlatFileItemReader<Invoice> delegate) {
    return new SynchronizedItemStreamReaderBuilder<Invoice>()
            .delegate(delegate)
            .build();
}
```

This snippet requires importing:

```java
import org.springframework.batch.item.support.SynchronizedItemStreamReader;
import org.springframework.batch.item.support.builder.SynchronizedItemStreamReaderBuilder;
```

`SynchronizedItemStreamReader` synchronizes `read()` calls, yet **does not automatically make checkpoints restart-safe if items are read sequentially and then completed/committed out of order**. When strict restartability is required, consider partitioning over immutable ranges/files, per-partition `ItemStream`s, and idempotent writers.

Reference: [Spring Batch 5.2 — SynchronizedItemStreamReader](https://docs.spring.io/spring-batch/reference/5.2/readers-and-writers/item-reader-writer-implementations.html).

## 10. Configuring a multi-threaded Step to reproduce real concurrency

A concurrency test must genuinely have **at least two worker threads**. If the executor is `SyncTaskExecutor` or the pool has one thread, the test only checks sequential execution.

**Spring Batch 5.2** `StepBuilder` example:

```java
package com.example.batch.concurrency;

import org.springframework.batch.core.Step;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ItemReader;
import org.springframework.batch.item.ItemWriter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;
import org.springframework.transaction.PlatformTransactionManager;

@Configuration(proxyBeanMethods = false)
public class ConcurrentImportStepConfig {

    @Bean
    ThreadPoolTaskExecutor importExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(4);
        executor.setQueueCapacity(32);
        executor.setThreadNamePrefix("import-worker-");
        return executor;
    }

    @Bean
    Step importStep(
            JobRepository repository,
            PlatformTransactionManager transactionManager,
            ItemReader<Invoice> reader,
            ItemWriter<Invoice> writer,
            ThreadPoolTaskExecutor importExecutor) {

        return new StepBuilder("importStep", repository)
                .<Invoice, Invoice>chunk(100, transactionManager)
                .reader(reader)
                .writer(writer)
                .taskExecutor(importExecutor)
                .build();
    }
}
```

`Invoice`, reader/writer, `Job`, and datasource must be defined in the application/test context. This is a **configuration skeleton**, not standalone runnable code.

**What to verify in tests:**

1. Multiple threads actually run in parallel (log thread names, active counts, or a barrier in the write/process phase).
2. Reader, processor, and writer uphold thread-safety contracts for this setup.
3. `@StepScope` creates beans **per `StepExecution`**, which does **not** mean one instance per thread inside a multi-threaded step.
4. `chunk(100)` is a commit interval, not a guarantee of sequential chunk execution/commit matching source order.
5. `TaskExecutor` has a bounded queue, and the DB pool suffices for target concurrency.
6. In Spring Batch 5.2, multi-threaded step `throttleLimit` has been **deprecated since 5.0**. Do not treat bumping `throttleLimit` as a modern scaling strategy; for custom execution bounds, consult docs on `stepOperations(RepeatOperations)` and bounded executors.
7. Before stress testing, measure a single-thread baseline and raise concurrency step by step (2/4/8) to isolate bugs easily.

**Special note:** Stateful Spring Batch sources/readers/writers are not designed for multi-threaded use by default. Never increase thread counts before tests prove thread safety and restart correctness.


## 11. Testing singleton processors and writers with shared state

A Spring `ItemProcessor` bean is normally a singleton unless scoped otherwise. In a multi-threaded step, multiple threads call the same instance. The code below risks mixing data:

```java
// ANTI-PATTERN: mutable field shared across threads.
public final class UnsafeInvoiceProcessor
        implements ItemProcessor<Invoice, OutputInvoice> {

    private String currentTenant;

    @Override
    public OutputInvoice process(Invoice invoice) {
        currentTenant = invoice.tenant();
        // Assume a thread context switch occurs right here.
        return new OutputInvoice(
                invoice.eventId(), currentTenant, invoice.amount());
    }
}
```

A proper processor uses **local variables** and immutable inputs/outputs:

```java
public final class SafeInvoiceProcessor
        implements ItemProcessor<Invoice, OutputInvoice> {

    @Override
    public OutputInvoice process(Invoice invoice) {
        return new OutputInvoice(
                invoice.eventId(), invoice.tenant(), invoice.amount());
    }
}
```

Note `Invoice`/`OutputInvoice` are illustrative domain types defined by the application. Tests must create two tenants A/B, force concurrent calls on the same processor instance, and verify **every output preserves the exact tenant of its input**.

### When a shared writer is equally dangerous

Counterexample of a writer holding an `ArrayList` field; between calls to `write`, it:

1. Adds items to the shared list.
2. Flushes the list to JDBC/file.
3. Clears the list.

If two chunks enter the method concurrently, `add/flush/clear` calls interleave, duplicating or dropping items or sending one chunk's data with another's.

Proper strategies depending on the problem:

- Stateless writer using only local variables and a thread-safe JDBC client.
- Per-`StepExecution` writer in partitioning, without confusing `@StepScope` for per-thread inside a multi-threaded step.
- Proper synchronization around critical sections if mutable writer state is unavoidable and cost is acceptable.
- Output writer keyed by business key with unique constraints and idempotent semantics; **never rely on `synchronized` across multiple JVMs**.

**Tests must check exact outputs** (event IDs, tenants, hashes, counts) even when `JobExecution` finishes `COMPLETED`.

## 12. Database race: two workers claim the same file

A common cross-JVM race:

```text
Worker A: SELECT file.status → READY
Worker B: SELECT file.status → READY
Worker A: UPDATE status=CLAIMED, owner=A
Worker B: UPDATE status=CLAIMED, owner=B
```

Both workers may believe they claimed ownership. Replace that flow with an **atomic conditional `UPDATE`**, where PostgreSQL applies row locks and evaluates predicates per transaction isolation:

```sql
CREATE TABLE test_file_claim (
    file_id BIGINT PRIMARY KEY,
    status VARCHAR(20) NOT NULL,
    owner VARCHAR(80)
);

INSERT INTO test_file_claim(file_id, status)
VALUES (42, 'READY');

-- Atomic claim statement per worker:
UPDATE test_file_claim
SET status='CLAIMED', owner=:owner
WHERE file_id=42 AND status='READY';
```

Only the worker observing `updateCount == 1` may process the file; the worker observing `updateCount == 0` stops/no-ops per orchestration contract.

### Integration test forcing two threads to claim simultaneously

Use a real PostgreSQL test instance and Spring JDBC, **never annotating the test method with `@Transactional`**:

```java
package com.example.batch.concurrency;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.concurrent.*;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;

@SpringBootTest
class AtomicFileClaimIT {

    @Autowired JdbcTemplate jdbc;

    @BeforeEach
    void prepare() {
        // Dedicated test database; never run against production schema.
        jdbc.execute("""
            CREATE TABLE IF NOT EXISTS test_file_claim (
                file_id BIGINT PRIMARY KEY,
                status VARCHAR(20) NOT NULL,
                owner VARCHAR(80)
            )
            """);
        jdbc.update("DELETE FROM test_file_claim");
        jdbc.update("""
            INSERT INTO test_file_claim(file_id,status)
            VALUES (42,'READY')
            """);
    }

    @Test
    void exactlyOneWorkerCanClaimTheFile() throws Exception {
        ExecutorService pool = Executors.newFixedThreadPool(2);
        CountDownLatch start = new CountDownLatch(1);

        Callable<Integer> claimA = () -> {
            if (!start.await(3, TimeUnit.SECONDS)) {
                throw new AssertionError("Missing start signal");
            }
            return jdbc.update("""
                UPDATE test_file_claim
                SET status='CLAIMED', owner='worker-A'
                WHERE file_id=42 AND status='READY'
                """);
        };

        Callable<Integer> claimB = () -> {
            if (!start.await(3, TimeUnit.SECONDS)) {
                throw new AssertionError("Missing start signal");
            }
            return jdbc.update("""
                UPDATE test_file_claim
                SET status='CLAIMED', owner='worker-B'
                WHERE file_id=42 AND status='READY'
                """);
        };

        try {
            Future<Integer> a = pool.submit(claimA);
            Future<Integer> b = pool.submit(claimB);
            start.countDown();

            int claimed = a.get(5, TimeUnit.SECONDS)
                    + b.get(5, TimeUnit.SECONDS);

            assertEquals(1, claimed);
            String owner = jdbc.queryForObject(
                "SELECT owner FROM test_file_claim WHERE file_id=42",
                String.class);
            assertTrue("worker-A".equals(owner)
                    || "worker-B".equals(owner));
        } finally {
            pool.shutdownNow();
            assertTrue(pool.awaitTermination(
                    5, TimeUnit.SECONDS));
        }
    }
}
```

**Limitations of this example:**

1. `@SpringBootTest` requires Spring Boot Test and a configured PostgreSQL datasource (e.g., Testcontainers). The snippet is an **integration test component**, not a self-starting PostgreSQL setup.
2. Under PostgreSQL `READ COMMITTED` isolation, conditional updates and row locking yield the desired claim behavior; stricter isolation levels can throw serialization errors. Real tests must configure the target isolation level and retry policy.
3. Use a datasource pool with **at least two connections** to achieve true concurrency. A pool size of 1 serializes all queries so the test fails to prove a race.
4. Isolate databases/schemas. If multiple JUnit tests share `file_id=42` and run `DELETE` during parallel test execution, they will corrupt each other's fixtures.
5. Do not annotate the test method with `@Transactional` expecting worker threads to share a transaction: Spring transaction contexts are thread-bound.
6. Verify both **row count** and **business effects** after claiming, because a valid claim alone does not stop an old worker from writing after lease expiry.
7. Production systems may also need tokens, leases, and fencing; this tests the first **atomic claim** layer, not a full distributed ownership protocol.

## 13. Database lost updates differ from `AtomicInteger` lost updates

Section 7 reproduced an in-JVM bug. In a database, an analogous pattern is:

```sql
-- Application ANTI-PATTERN:
SELECT balance FROM account_balance WHERE account_id = 1;
-- Java computes newBalance = oldBalance + amount
UPDATE account_balance SET balance = :new_balance
WHERE account_id = 1;
```

Two transactions both read `balance=100` and sequentially update it to `110` and `120`; only one increment survives.

When arithmetic is simple and no ledger is required, one option is:

```sql
UPDATE account_balance
SET balance = balance + :delta
WHERE account_id = :id;
```

PostgreSQL serializes concurrent updates to the same row via locking/isolation; each valid update applies its delta once. **However, if Spring Batch restarts or a broker redelivers the same event**, this `UPDATE` can still run **a second time**. Atomic arithmetic is **not** business idempotency.

### Atomic update and deduplication in the same transaction

```sql
CREATE TABLE applied_event (
    event_id VARCHAR(128) PRIMARY KEY,
    payload_sha256 CHAR(64) NOT NULL
);

CREATE TABLE account_balance (
    account_id BIGINT PRIMARY KEY,
    balance NUMERIC(18,2) NOT NULL
);
```

Business pseudocode:

```text
BEGIN TRANSACTION

INSERT applied_event(event_id, payload_sha256)
    ON CONFLICT DO NOTHING
if inserted:
    UPDATE account_balance
    SET balance = balance + amount
    WHERE account_id = input.accountId
else:
    verify stored payload hash equals incoming payload
    if mismatch: throw conflict (rollback)
    if same: no-op duplicate

COMMIT
```

Never insert `applied_event` in a separate transaction before updating the balance; a crash between transactions leaves the marker present without the effect applied, causing replays to **skip** a valid event.

Proper tests must force two workers with **the same event ID** into the write window simultaneously and verify:

- The ledger holds **1 row**;
- The balance incremented once;
- Identical event ID with differing payload triggers a conflict;
- Job restarts produce zero additional effects;
- No aborted transactions swallow exceptions and still commit.

## 14. Ordering by version: preventing stale versions from overwriting newer ones

A completely valid scenario in a multi-threaded step:

```text
Event A: customer=7, version=1, status=ACTIVE
Event B: customer=7, version=2, status=SUSPENDED

Thread B finishes fast → version=2 commits first
Thread A finishes slow → version=1 commits later

If UPDATE lacks a guard:
    Final status = ACTIVE (WRONG)
```

**When business rules require the latest state**, enforce a version guard at the sink:

```sql
CREATE TABLE customer_projection (
    customer_id BIGINT PRIMARY KEY,
    source_version BIGINT NOT NULL,
    status VARCHAR(30) NOT NULL
);

-- Only a newer version may overwrite.
UPDATE customer_projection
SET source_version = :incoming_version,
    status = :incoming_status
WHERE customer_id = :customer_id
  AND source_version < :incoming_version;
```

Expected behavior:

- Version 2 applied after version 1: ends at version 2.
- Version 2 applied **before** version 1: **still ends at version 2**.
- Same version with differing payload: treat as **conflict**, not silent no-op.
- Rejecting a stale version does not mean the event finished other external side effects.

### When is a version guard not enough?

If you must execute **every state transition** or accumulate every event in sequence, keeping only the highest version **skips intermediate effects**. In that case, choose one of these architectures:

- Partition events by `customerId` so all events for one key enter one worker sequentially.
- Use an event sequence gate (`next_expected_version`) with a bounded reorder buffer/queue.
- Use an event ledger plus deterministic fold/snapshot replay.
- If global ordering is mandatory, build a serialized stage.

**Never use thread IDs, file arrival times, or `StepExecution` IDs** to determine business ordering. Rely strictly on official business sequences/versions.

## 15. Chunk concurrency: commit order does not equal read order

In a multi-threaded Step:

```mermaid
sequenceDiagram
    participant R as Shared Reader
    participant W1 as Worker 1 / chunk A
    participant W2 as Worker 2 / chunk B
    participant DB as Business DB
    R->>W1: Item IDs 1..100
    R->>W2: Item IDs 101..200
    W1->>W1: Process slowly
    W2->>DB: Write + COMMIT 101..200
    DB-->>W2: Commit OK
    W1->>DB: Write + COMMIT 1..100
    DB-->>W1: Commit OK
    Note over R,DB: Commit order B then A, not source order
```

This is an **illustrative interleaving**; actual chunk composition may be non-contiguous in multi-threaded steps. When writing tests:

- For order-insensitive outputs, compare multisets/unique business keys after all chunks reach terminal state.
- For per-key ordering, place guards/serial ownership in the sink and test reversed commit order.
- Inspect `readCount/writeCount/skipCount` on `StepExecution` while **reconciling against the real DB output**.
- If the writer sorts explicitly, test sorting across **the entire target dataset**, not just within individual chunks.
- Never infer "writers ran concurrently" from thread names alone; capture overlapping calls and transaction traces.
- Chunk size 1 can still reorder across workers and offers zero global ordering guarantee.

### When is a barrier needed inside the writer?

You can inject a `CyclicBarrier(2)` into a **test-only writer wrapper** to force two chunks to reach a "pre-commit" point together and let B commit before A. With `JdbcTemplate`/transaction locks, however, placing a barrier **after acquiring the same DB row lock** can deadlock the test itself (worker A holds the lock waiting for B while B waits on A's lock).

Place barriers **before opening transactions or acquiring row locks**, or place coordination hooks at the appropriate layer; every phase must have timeouts and cleanup.

## 16. Partitioning races: two overlapping data ranges

`Partitioner.partition(gridSize)` returns a `partitionName → ExecutionContext` map. Unique map keys **do not prove the data ranges in their values are disjoint**.

Counterexample:

```text
partition-0: minId=1,   maxId=100  (inclusive)
partition-1: minId=100, maxId=200  (inclusive)

ID=100 is read by both.
```

Using half-open intervals for data queries is much cleaner:

```text
partition-0: [1, 101)   → IDs 1..100
partition-1: [101, 201) → IDs 101..200
```

Corresponding SQL:

```sql
SELECT *
FROM source_event
WHERE event_id >= :start_inclusive
  AND event_id < :end_exclusive
ORDER BY event_id;
```

### Partition correctness oracle

Given an immutable manifest, tests should verify:

1. `startInclusive < endExclusive` for every non-empty partition.
2. Zero pairs of intervals overlap.
3. Union of intervals equals **target coverage**.
4. Zero gaps between partitions when a contiguous input range must be covered completely.
5. Partition names remain stable across restarts.
6. Readers use the exact keys in `ExecutionContext`, never mixing up key names from other steps.
7. When `gridSize` changes, mapping/restart rules are explicit; never alter old ranges on a restarting `JobInstance`.

**Domain test example:** generate 1,000 event IDs, partition with `gridSize` 1, 2, 3, 8, 16, and run the union/overlap oracle. For sparse IDs, test against the **business key set** or manifest shards rather than assuming every integer in the interval exists.

### Data skew is not a race

One partition holding far more items than others slows the job down without corrupting data. Keep **coverage/non-overlap** tests (correctness) separate from **partition duration/straggler** benchmarks (performance).

## 17. Testing crashes between commit and checkpoint: chunks may replay even after writing

Suppose Spring Batch writes 1,000 events across chunks:

```text
t0  Worker reads chunk #5
t1  Writer persists business data
t2  Business DB COMMIT succeeds
t3  JVM dies or connection drops before checkpoint/metadata is confirmed
t4  JobExecution fails / stays stale STARTED
t5  Restart may re-read part of chunk #5's input
```

When business writes and metadata share one database/transaction resource, failure semantics differ; this scenario is especially critical when business outputs and `JobRepository` **live on separate resources** or involve non-DB side effects.

### Tests need fault injection at the exact boundary

A useful test needs explicit control points:

```mermaid
flowchart TD
    R["Read source snapshot"] --> P["Process"]
    P --> W["Business write"]
    W --> COMMIT{"Business commit outcome"}
    COMMIT -->|Committed| INJECT["Inject crash/lost ACK<br/>before checkpoint observed"]
    INJECT --> RESTART["Restart JobInstance"]
    RESTART --> VERIFY["Check exact business effect<br/>no missing, no duplicate"]
```

**Never simulate a crash by throwing from a processor before business writes** and claim you tested the commit/checkpoint gap. Use hooks around transaction boundaries or a test topology where business commits are observable independently from `JobRepository`.

A worker dying in-JVM can leave `STARTED` metadata behind, causing `JobOperator.restart` to reject restarts. Tests need a **recovery runbook** appropriate for Spring Batch 5.2 rather than manually editing `BATCH_JOB_EXECUTION.STATUS`/`VERSION` in production.

### Key assertions

- Output event set matches eligible source keys.
- Idempotency ledger holds exactly one marker per business event.
- `JobInstance` keeps identical identifying parameters across restarts.
- Source snapshot/manifest bytes remain unchanged.
- Records committed prior to the crash are never applied a second time.
- For external POSTs/notifications, verify effects via status lookup or provider idempotency contracts.

## 18. Cross-thread transactions: never use `@Transactional` in tests to mask bugs

Spring Framework binds transaction resources/contexts to **the executing thread**. If a JUnit method is annotated `@Transactional`, the test thread's transaction **does not propagate** to worker threads spawned by `ExecutorService` or `TaskExecutor`.

Counterexample:

```java
@Transactional
@Test
void misleadingRollbackAssumption() throws Exception {
    // Data seeded inside the test transaction may remain UNCOMMITTED.
    jdbc.update("INSERT INTO source_event ...");

    // Workers launched on other threads open separate transactions;
    // they may miss new data or COMMIT real outputs.
    startAsyncBatchJob();
    // Rolling back the test transaction at end DOES NOT undo worker effects.
}
```

### Designing integration tests properly

- Seed inputs/manifests and commit setup **before** launching workers.
- Give workers a **real `DataSource` pool** and transaction manager matching production.
- Use `TransactionTemplate` for setup/teardown when explicit transaction boundaries are needed.
- Never assume in-memory H2 mirrors production PostgreSQL isolation/locking.
- Read assertions **after workers reach terminal state**, from a fresh connection/transaction.
- Test `READ COMMITTED`, `REPEATABLE READ`, and `SERIALIZABLE` separately per requirements; `40001`/`40P01` errors may need full-transaction retries.
- When using `@Timeout`, enforce bounded timeouts and cleanup on all worker futures and DB locks.
- Never let two parallel JUnit tests truncate a shared table simultaneously.

**A test that passes solely because JDBC pool size=1 serialized every operation does not prove the writer is safe at concurrency=8.** Tests must confirm concurrent connections are genuinely utilized.


## 19. Stale worker after lease expiry: testing fencing at the commit boundary

In remote partitioning or dynamic file claiming, a worker can acquire a `lease` and token and then pause. After lease expiration, the coordinator grants ownership to a new worker. When the old worker resumes, **leases alone do not stop it from writing output**.

Scenario:

```text
Worker A: claims file F, token=7
Worker A: pauses between two chunks, misses heartbeats
Coordinator: lease=expired, grants token=8 to Worker B
Worker B: processes and writes valid output
Worker A: wakes up and tries writing with token=7
Expected: A is REJECTED at the business commit boundary
```

**Test oracle** includes:

1. Registry holds only one latest active token (`=8`).
2. Worker A may still be alive, yet every attempt using `token=7` fails before committing business effects.
3. Worker B commits freely while `token=8` remains valid.
4. If B replays an event A committed before losing its lease, unique business keys prevent double effects.
5. Zero data is lost when A is blocked; B resumes controllably from manifest/checkpoint/replay.

### Suggested fencing mechanism inside PostgreSQL

```sql
BEGIN;

SELECT file_id
FROM ingest_file
WHERE file_id = :file_id
  AND status = 'CLAIMED'
  AND owner_id = :owner
  AND claim_token = :token
  AND lease_until > CURRENT_TIMESTAMP
FOR UPDATE;

-- If zero rows: ROLLBACK, reject stale worker.
-- If row exists: write business effects in the same transaction.

COMMIT;
```

Tests must verify the ownership check **and business write share the same DB transaction**. With two separate databases or HTTP services, a row lock in the registry **does not lock external services**; downstreams must enforce fencing, idempotency, or reconciliation.

### Never place a barrier after acquiring a lock to force a race

If Worker A holds `FOR UPDATE` on the file row while waiting on Worker B's `CountDownLatch`, and B is waiting on A's lock, the test **creates a harness-induced deadlock**. Place A's pause **between chunks, before acquiring the row lock for the next transaction**, letting the lease expire so B reclaims cleanly. Tests must clearly distinguish harness deadlocks from application bugs on timeout.

## 20. Remote partitioning: duplicate dispatch and StepExecution ownership

When a manager dispatches partitions to remote workers, networks can time out. There is no guarantee the manager receives a reply the instant a worker finishes; if orchestration reassigns the same partition without fencing:

```mermaid
sequenceDiagram
    participant M as Partition manager
    participant Q as Middleware
    participant A as Worker A
    participant B as Worker B
    participant D as Business DB
    M->>Q: Execute partition P
    Q->>A: Deliver P
    A->>D: Begin work
    Note over A: Reply lost / long pause
    M->>Q: Retry dispatch P per policy
    Q->>B: Deliver P
    B->>D: Attempts overlapping work
    A->>D: Attempts finishing work
    Note over A,D: Requires ownership/fencing and idempotency
```

Test acceptance:

- Partitions hold stable names, file/range identities, and matching `ExecutionContext`s.
- **Two active owners are never permitted to commit** the same business range.
- `JobRepository` `StepExecution` is not mutated concurrently by two processes; concurrent metadata updates trigger `OptimisticLockingFailureException`.
- Manager never reports `COMPLETED` while a worker has unverified side effects.
- When a worker fails, retry/reassignment preserves identities, versions, and checkpoints accurately.

**Never "fix" races by manually bumping `StepExecution.VERSION`, deleting metadata, or forcing `COMPLETED`.** If two remote processes run the same `StepExecution`, fix the dispatcher, partition handler, and ownership contract.

### Same `JobExecution` does not imply a single physical worker

`StepExecution` is metadata for a partition attempt. In distributed environments, a late reply can arrive after the coordinator dispatched another worker. Tests should log both **logical partition ID** and **physical worker attempt ID** to tell which worker actually executed what.

## 21. Remote chunking: testing redelivery after commit with lost ACK/reply

Remote chunking has the manager read items and emit `ChunkRequest`s; workers run `ChunkProcessor` and emit `ChunkResponse`s over middleware. Message transport/ACKs and the business DB can have separate transaction boundaries.

```mermaid
sequenceDiagram
    participant M as Chunk manager
    participant Q as Broker
    participant A as Worker A
    participant DB as Business DB
    participant B as Worker B
    M->>Q: ChunkRequest #42 containing event E
    Q->>A: Deliver #42
    A->>DB: BEGIN; apply E; COMMIT
    DB-->>A: Committed
    Note over A,Q: Inject crash / drop reply before ACK
    Q->>B: Redeliver #42 per broker policy
    B->>DB: Replay E with same business key
    DB-->>B: No new effect (same payload)
    B-->>M: Correlated ChunkResponse
```

**Never test only "worker received exactly one message".** Under at-least-once delivery, messages redeliver after lost ACKs, so verify:

| Observation | Expected |
| --- | --- |
| Broker delivery count | May be 2 or more |
| Unique business event effects | Exactly 1 |
| Applied event ledger | One row with stable event key |
| Payload conflicts | 0; matching key with differing payload must FAIL |
| Manager reply/correlation | Completes per integration contract |
| DLQ | No unprocessed poison messages silently lost |
| Job/Step status | Reflects true terminal outcome, never inferred from ACK alone |

### Fault injection points

1. Before worker receives the request.
2. After deserialization, before the business transaction.
3. Mid-processing before DB commit.
4. **After DB commit before ACK/reply** (most critical for duplicate effects).
5. After worker reply, before manager persists contribution.
6. Manager stop/restart while messages remain in flight.

Verify event `E` keeps a stable idempotency key **across new `JobExecution`s** if restart occurs. Never use `jobExecutionId:chunkSequence` as a business key if `jobExecutionId` changes on restart.

### Never equate Step retry with broker redelivery

`retryLimit(3)` on a fault-tolerant Spring Batch Step does not cap broker message deliveries or job restart attempts. Tests should record separately:

- `batchRetryAttempt` (if instrumented);
- `brokerRedeliveryCount`;
- `workerAttemptId`;
- `jobExecutionId`;
- `sourceEventId`.

Each layer can add attempts, yet the final business effect must remain exact.

## 22. Job launch race: two schedulers starting the same JobInstance

A `JobInstance` is identified by job name and **identifying `JobParameters`**. Two schedulers can simultaneously run:

```text
Pod A: getRunningExecutions(job) → empty
Pod B: getRunningExecutions(job) → empty
Pod A: start(job, businessDate=2026-11-25)
Pod B: start(job, businessDate=2026-11-25)
```

`getRunningExecutions→start` is not a distributed compare-and-set; races still occur. With a shared JDBC `JobRepository` and stable identifying params, the repository uses transactions/constraints to arbitrate duplicate logical jobs; APIs reject duplicates as already existing/running rather than creating two instances.

**Minimum test:**

1. Two scheduler clients sharing the **same `JobRepository` DB**.
2. Identical job name, `businessDate`, and immutable manifest ID.
3. Start simultaneously via a latch.
4. Observe at most one logical `JobInstance` for those identifying params; exceptions/`JobExecution`s follow the framework contract.
5. Never auto-generate a random `run.id` when one launch is rejected.
6. Across two real processes, verify shared `JobRegistry` deployment and transaction isolation.
7. If two **different `JobInstance`s** read the same file version, global file claim/dedup still guards inputs; `JobRepository` is not a file-level lock.

### Restarts must not alter logical identity

If the first execution `FAILED` and restarts, `JobExecution` ID changes while **`JobInstance` ID** stays identical. Tests must distinguish:

- Two launches of the same active instance (race/duplicate).
- Valid restart of a failed/stopped instance.
- New instance for a new business date/snapshot.
- Correction/reprocessing job with a distinct logical business identity.

## 23. End-to-end Spring Batch Test: running the job and checking real effects

Spring Batch 5.2's `spring-batch-test` module provides `@SpringBatchTest`, `JobLauncherTestUtils`, and `JobRepositoryTestUtils` for testing Jobs/Steps.

Example **integration test skeleton** (requires the application to provide `Job`, `DataSource`, and schema/outputs):

```java
package com.example.batch.concurrency;

import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.batch.core.BatchStatus;
import org.springframework.batch.core.Job;
import org.springframework.batch.core.JobExecution;
import org.springframework.batch.core.JobParameters;
import org.springframework.batch.core.JobParametersBuilder;
import org.springframework.batch.test.JobLauncherTestUtils;
import org.springframework.batch.test.context.SpringBatchTest;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;

@SpringBatchTest
@SpringBootTest
class ConcurrentImportJobIT {

    @Autowired JobLauncherTestUtils launcher;
    @Autowired Job importJob;
    @Autowired JdbcTemplate jdbc;

    @Test
    void allEligibleEventsHaveExactlyOneBusinessEffect()
            throws Exception {

        // Seed input in a COMMITted transaction with an immutable snapshot.
        // Test support is responsible for isolating business output.
        String runNamespace = "test-" + UUID.randomUUID();

        JobParameters parameters = new JobParametersBuilder()
                .addString("inputSnapshot", "fixture-10000-v1", true)
                .addString("testNamespace", runNamespace, true)
                .toJobParameters();

        launcher.setJob(importJob);
        JobExecution execution = launcher.launchJob(parameters);

        // Synchronous launcher assumed. If async: poll terminal status.
        assertEquals(BatchStatus.COMPLETED,
                execution.getStatus());

        Integer distinctApplied = jdbc.queryForObject("""
            SELECT COUNT(DISTINCT event_id)
            FROM imported_event
            WHERE test_namespace = ?
            """, Integer.class, runNamespace);

        Integer totalApplied = jdbc.queryForObject("""
            SELECT COUNT(*)
            FROM imported_event
            WHERE test_namespace = ?
            """, Integer.class, runNamespace);

        assertEquals(10_000, distinctApplied);
        assertEquals(10_000, totalApplied);
    }
}
```

**Prerequisites before using:**

- `fixture-10000-v1` must be seeded in the real source with **exactly 10,000 eligible event IDs**.
- The test `imported_event` table must have a `test_namespace` column and proper unique business key; SQL assumes a test-specific schema.
- `testNamespace` is strictly for test isolation; production must never generate random identifying UUIDs on retries/restarts needing the same `JobInstance`.
- `launcher.launchJob(...)` uses the active launcher; if configured asynchronously, poll `JobExplorer` until terminal state before querying output.
- If multiple `Job` beans exist in context, `setJob(importJob)` picks the target job under test.
- Checking `BatchStatus.COMPLETED` is only step one; also check payloads, quarantine/skips, input snapshots, missing/duplicate effects, and file consistency.
- Use isolated PostgreSQL test databases/containers rather than letting tests wipe shared output from concurrent tests.
- This test verifies **a single run**. To prove replay safety, pair with fault injection and restarting the same logical identity.

### Testing StepScope separately

`StepScopeTestUtils.doInStepScope(stepExecution, ...)` creates a synthetic step context to test late binding of a reader/writer against `ExecutionContext`. However, a step-scope unit test **does not prove** two concurrent `StepExecution`s share no mutable resources. Always run integration tests with real multiple partitions or threads.

Reference: [Spring Batch 5.2 — Unit Testing](https://docs.spring.io/spring-batch/reference/5.2/testing.html).

## 24. Fault-injection matrix by timing and architecture

| Fault injection | What it aims to catch | Correctness oracle |
| --- | --- | --- |
| Delay one processor | Altered completion order | Complete output, right payloads; ordering per contract |
| Delay before writer | Two chunks enter write together | Zero lost updates, thread-safe writer |
| Barrier at check-then-act | Double file claim | Exactly one valid claim owner |
| Force DB deadlock | Transaction retry/rollback | Zero duplicate effects after retry |
| Drop JDBC connection before commit | Rollback / uncertain outcome | Reconciliation by business key |
| Kill after business commit before checkpoint | Replay on restart | Output matches single-pass clean run |
| Pause worker past lease TTL | Stale owner | Fencing rejects stale token |
| Drop remote `ChunkResponse` | Broker redelivery | One business effect, accurate reply correlation |
| Duplicate partition dispatch | Two worker attempts | Zero double commits, no metadata contention |
| Shuffle version 1/2 events | Stale overwrite | Exact final version per key |
| Mutate source file mid-run | Checkpoint drift | Snapshot/version mismatch fails |
| Scale workers 1→8→16 | Shared-state bugs | Invariants hold as concurrency rises |
| Shrink DB pool | Harness queueing/deadlocks | Bounded timeout; do not misdiagnose as race |
| Restart with new `JobExecution` ID | Unstable business keys | Same logical event never applied twice |
| Duplicate scheduler launch | `JobInstance` race | At-most-one logical instance |
| Inject poison event | Skip/retry recovery | Properly quarantined, never silently dropped |
| Network partition on remote worker | Uncertain lease/reply | Reconciliation + fencing |

To reproduce a bug, inject the fault in the **exact phase**. For example, "throwing from a processor before write" is **not** a test for a lost ACK **after DB commit**.

## 25. When a race test fails: what evidence must be collected?

If CI reports a mismatch, capture a minimal trace:

```text
testScenario=duplicate-file-claim
testRunId=...
jobName=invoiceImport
jobInstanceId=...
jobExecutionId=...
stepExecutionId=...
partitionName=file-42
workerAttemptId=worker-B:attempt-2
threadName=import-worker-4
fileId=42
claimToken=8
sourceEventIdHash=...
eventVersion=2
chunkId=...
transactionPhase=COMMIT
faultPoint=AFTER_DB_COMMIT_BEFORE_REPLY
outcome=APPLIED_ONCE
```

This is a **suggested structured log format**, not a default Spring Batch schema.

Ensure you can correlate:

- Source snapshot/manifest/hashes.
- Claim/file registry and worker ownership tokens.
- `JobRepository` `JobExecution`/`StepExecution`/`ExecutionContext` (read-only).
- Business DB rows, unique constraints, and transaction logs where appropriate.
- Broker message IDs, delivery counts, and ACK/reply correlations.
- Exceptions by family, SQLStates, and retry/skip/rollback counters.
- Thread names and correlated timestamps, while **never trusting wall-clock timestamps across two hosts to infer happens-before**.

**Never use business event IDs, file IDs, or `StepExecution` IDs as Prometheus metric labels**: high cardinality. Keep them in logs/traces; keep metrics to job, step, worker role, exception type, and outcome.

### Heavy logging can mask races

Excessive synchronous logging shifts thread scheduling. In deterministic tests, latch/barrier synchronization must still force the race even when log volume changes. Use sampled/structured tracing and record test seeds and fault phases for repeatability.

## 26. CI test pyramid: deterministic first, stress second

A concurrency verification pipeline can be layered as:

```mermaid
flowchart TD
    UNIT["Deterministic JVM tests<br/>latches/barriers, pure processors"] --> JDBC["DB integration<br/>atomic claims, unique constraints, TX"]
    JDBC --> BATCH["Spring Batch integration<br/>TaskExecutor, partitions, JobRepository"]
    BATCH --> REMOTE["Remote protocol integration<br/>broker, ACK/reply, leases"]
    REMOTE --> STRESS["Repeated randomized stress + chaos"]
    STRESS --> GATE["Correctness gate + metrics + evidence"]
```

### One passing test does not prove all races are gone

- **Deterministic reproduction:** proves a specific interleaving passes or fails; ideal as a regression test on every build.
- **Property-based tests:** generate varied distributions of inputs/versions/ranges to check output invariants.
- **Stress tests:** repeat thousands of times, scale concurrency, skew inputs, inject delays; uncovers new cases without guaranteeing full schedule coverage.
- **JCStress/JMM tests:** useful for testing Java Memory Model visibility/atomicity; does not replace DB/Batch integration.
- **Fault-injection/chaos:** simulates network drops, restarts, and stale workers; requires an isolated test environment.

### Do not turn everyday CI into heavy stress runs

Suggested tiering (illustrative only):

| Tier | When it runs | Verifies |
| --- | --- | --- |
| JVM deterministic | Every commit | Lost updates, processor/thread safety, ordering |
| JDBC integration | PR or pre-merge build | Atomic claims, unique events, version guards |
| Batch integration | PR/nightly per cost | Threaded steps, partition coverage, checkpoints |
| Remote integration | Nightly/pre-release | Redelivery, leases/fencing, lost replies |
| Long stress/chaos | Scheduled or before major releases | 1–16 workers, large inputs, random pauses/crashes |

Every test needs **timeouts, cleanup, and isolation**. Running stress tests against a production database to "catch races" is unacceptable if it produces side effects or impacts users.

### Parameters to save for reproduction

```text
application commit/container digest
Spring Batch version/JDK/driver
database version/isolation/pool size
input snapshot ID / record count / skew
worker count, gridSize, chunk size
executor queue config
retry/skip/backoff settings
test seed + fault point + phase synchronization
job identity and whether run was fresh/restart
result: invariants, SQLSTATE, thread dumps/traces
```

**When tests use randomized data**, save the seed—yet do not expect the seed alone to reproduce exact OS thread scheduling. For concrete races, add deterministic synchronization points.

## 27. Runbook for handling concurrency test failures

1. **Classify the failure:** wrong business output, timeout/deadlock, metadata race, duplicate claim, missing record, or invalid ordering expectation?
2. **Verify the oracle:** is the test asserting global order on an unordered pipeline, or is a true business invariant broken?
3. **Verify real concurrency:** were at least two worker threads/DB connections active? Did barriers reach full party counts?
4. **Check setup isolation:** did inputs COMMIT before workers read? Did another test wipe a shared table? Did `@Transactional` on the test thread mask side effects?
5. **Correlate traces:** source events, partition/worker attempts, claim tokens, transaction outcomes, retries/redeliveries.
6. **Locate the broken boundary:** Java mutable state, DB read–modify–write, `StepExecution` ownership, broker ACK, or lost commit acknowledgment?
7. **Fix at the right layer:** atomic CAS, stateless readers/processors, unique business keys, version guards, partition ownership/fencing, or idempotent writers.
8. **Keep reproduction deterministic:** never merely bump `Thread.sleep` or iteration counts.
9. **Retest with restarts and timeouts:** a fix that passes steady-state can still break after a crash.
10. **Run scaling comparisons:** 1/2/4/8 workers and skewed workloads; assert correctness before comparing throughput.
11. **Never patch `JobRepository` metadata manually** to force a green test; preserve failure evidence.
12. **Document the incident and guardrail:** which constraint/test catches the bug, and which CI tier owns the regression test?

### A stop-the-release signal

If a test shows **the same payment event doubled a balance**, that is a correctness failure—never a "flaky test to rerun until green". Investigate and fix idempotency/transactions, and keep the reproducing test as a permanent regression gate.


## 28. Hands-on exercises and fault injection

**Exercise A — In-JVM read–modify–write race.** Run `LostUpdateTest` from section 7 and explain why two atomic operations (`get()` and `set()`) still lose an update. Switch to `incrementAndGet()`, assert `2`, and repeat.

**Exercise B — Happens-before.** Use `CountDownLatch` so worker A publishes an immutable result while B calls `await` and checks it. Remove synchronization and explain why passing intermittently does not prove memory visibility.

**Exercise C — Completion order.** Send item A to the processor before item B, making A slower. Use a latch so B finishes first; verify order-insensitive output is complete without duplicates. Then add "same customer must preserve sequence" and define what new tests are needed.

**Exercise D — Reader race.** Build a reader intentionally sharing a non-atomic index, run two threads with a latch before incrementing. Inspect duplicate/missing IDs. Replace with a thread-safe reader and test restarts too—do not stop at steady-state multi-threaded runs.

**Exercise E — Shared processor.** Create `UnsafeInvoiceProcessor` with mutable `currentTenant`, forcing two threads through the field before returning. The test must catch tenant mismatches. Fix with a stateless processor and rerun.

**Exercise F — Shared writer buffer.** Create a writer sharing an `ArrayList` and force two chunks to call it concurrently. Check counts, event IDs, payload hashes, and duplicate effects. Fix with local buffers / thread-safe design.

**Exercise G — Atomic claim.** Use PostgreSQL and `AtomicFileClaimIT` from section 12. Run two DB sessions claiming file 42 concurrently: one gets update count 1, the other 0. Also test when the file is already `DONE`.

**Exercise H — Claim race timeout.** Drop the client connection right when the claim `UPDATE` may have committed. Never let the worker process the file with an unknown claim outcome; reconcile owner/token before retrying.

**Exercise I — Database lost update.** Have two sessions read `account.balance=100`, force both to read before computing and writing `110`/`120`. Prove the lost update. Switch to atomic `UPDATE` or optimistic versioning and retest.

**Exercise J — Duplicate business event.** Have two workers apply the same `eventId` with identical payload and verify a single business effect. Then send the same key with a differing payload and assert conflict and proper rollback.

**Exercise K — Reversed version order.** Let event `version=2` commit before `version=1`. Without a guard, final state is wrong. Add `WHERE storedVersion < incomingVersion` or per-key serialization and verify final version.

**Exercise L — Missing intermediate event.** Business rules require applying versions 1, 2, 3 as three distinct side effects. Let event 3 arrive before event 2 and prove "latest version wins" is insufficient. Design a reorder buffer or event-sequence gate with timeouts.

**Exercise M — Chunk commit order.** Run two chunks on a real task executor. Force chunk B to finish before A. Verify business invariants hold without asserting writer invocation order if business rules do not require it.

**Exercise N — Partition overlap.** Build a `Partitioner` creating inclusive intervals overlapping at boundary 100. Write an intersection-detecting oracle; switch to half-open intervals and test `gridSize` 1/2/3/8/16.

**Exercise O — One file in two partitions.** Build a manifest listing the same `fileId` under two different partition names. Manager must reject invalid mappings or worker claims must block double effects; never rely solely on unique map keys.

**Exercise P — Crash before business commit.** Inject an intentional writer failure to roll back a chunk. Restart against the same snapshot and verify zero partially committed effects.

**Exercise Q — Crash after business commit.** Use a test topology with two transaction resources or an external side effect and inject a crash before metadata acknowledgment. Restart and reconcile the event ledger. Never simulate this with a pre-write exception.

**Exercise R — JDBC pool false serialization.** Run the claim test with pool size 1, then pool size 4. Record concurrent connection usage and explain why passing at pool size 1 fails to prove safety under real concurrency.

**Exercise S — Test-thread transaction.** Annotate a JUnit method `@Transactional`, insert uncommitted inputs, and launch async workers. Observe visibility/rollback anomalies. Fix setup to commit before launch and assert after terminal status.

**Exercise T — Duplicate remote partition.** Have the broker/dispatcher send partition P to two worker attempts. Prevent both from writing output using ownership/fencing and protecting `StepExecution` metadata. Log distinct worker attempt IDs.

**Exercise U — Zombie lease expiry.** A claims `token=7` and pauses past TTL; B reclaims `token=8`. When A wakes up, its stale-token transaction is rejected. Never use `Thread.sleep` for synchronization: use latches + test clock/lease control or fault injection.

**Exercise V — Remote chunk lost ACK.** Worker commits event E and crashes before ACK/reply; broker redelivers. Assert E applies once, reply correlation honors policy, and DLQ never silently swallows failed chunks.

**Exercise W — Scheduler launch race.** Have two `JobLauncher` clients start the job concurrently with identical identifying parameters. Verify a single logical `JobInstance` per repository contract and clear exception handling. Never mint random `run.id`s.

**Exercise X — Single-thread vs. multi-thread.** Run the same 100,000 immutable events with 1, 2, 4, and 8 workers; assert identical business multisets/payloads/versions before comparing runtime, `rollbackCount`, and DB waits.

**Exercise Y — Stress tests and deterministic reproduction.** Inject random pauses 1,000 times with a saved seed. Once a bug surfaces, design a latch/barrier interleaving that reproduces it deterministically instead of merely raising iteration counts.

**Exercise Z — Production-like gate.** Build a CI gate requiring zero missing IDs, zero duplicate business effects, zero stale versions, disjoint partitions, bounded completion, valid `JobRepository` statuses, and restart-safe outputs. Add post-commit pre-ACK fault injection and fail on any violation.

### Recommended study sequence

Start with **A–F** on Java thread safety, continue to **G–S** on JDBC and chunk/restart mechanics, and finish with **T–Z** on distributed systems. What matters is not running every exercise at peak worker counts, but **explicitly documenting the interleaving, expected invariant, and assertion evidence** for every scenario.

## 29. Pre-scale production testing checklist

- [ ] Distinguished source/read/process/write/commit/message ordering from **business ordering**.
- [ ] Zero global-order assertions on multi-threaded Steps lacking an ordering contract.
- [ ] Outputs compared via multisets, unique business keys, payload hashes, and reconciliation—not `writeCount` alone.
- [ ] Used `CountDownLatch`/`CyclicBarrier`/`Phaser` to force deliberate interleavings rather than `Thread.sleep`.
- [ ] All waits/futures carry timeouts; executors, DB connections, and file handles are cleaned up.
- [ ] JUnit tests isolate datasets/schemas; no parallel tests truncate shared tables.
- [ ] Tests exercise **real concurrency** with at least two threads/DB connections rather than pool size=1 masking races.
- [ ] Thread-safety contracts verified for stateful readers/processors/writers.
- [ ] Understood `@StepScope` is per `StepExecution`, not automatically per thread in multi-threaded chunk Steps.
- [ ] `SynchronizedItemStreamReader` (if used) is also verified for restart checkpoint accuracy.
- [ ] Distinguished atomic DB updates from idempotent business effects; unique event ledgers protect replays.
- [ ] Tested same-key same-payload and same-key different-payload conflicts.
- [ ] Where business logic requires ordering, enforced per-key version/sequence guards or serialized stages.
- [ ] Partition ranges/files have zero overlaps/gaps and stay stable across restarts.
- [ ] Never double-count manager aggregates together with child worker metrics during analysis.
- [ ] Tested crashes **before** and **after** business commits; checkpoint/`JobRepository` boundaries understood.
- [ ] Never used test-method `@Transactional` assuming rollbacks span worker threads.
- [ ] PostgreSQL integration tests match production isolation, schemas, indexes, and connection pools.
- [ ] Simulated duplicate partition dispatches, stale lease tokens, and lost `ChunkResponse`/ACKs.
- [ ] Stale workers are fenced at the sink rather than relying solely on in-memory flags or lease expiry.
- [ ] Broker retries/redeliveries and Step retries/restarts are tracked at separate layers.
- [ ] `JobInstance` identity / identifying `JobParameters` stay stable across restarts.
- [ ] Structured logs correlate job, step, partition, worker attempt, and transaction phase.
- [ ] Deterministic tests live in fast CI; stress and chaos tests run in isolated test environments.
- [ ] Correctness gates always take precedence over throughput and deadlines.
- [ ] Never manually edit `BATCH_JOB_EXECUTION`/`BATCH_STEP_EXECUTION` metadata to turn tests green.

## 30. Official references

- [Spring Batch 5.2 — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/5.2/scalability.html)
- [Spring Batch 5.2 — Unit Testing, SpringBatchTest, JobLauncherTestUtils](https://docs.spring.io/spring-batch/reference/5.2/testing.html)
- [Spring Batch 5.2 — SynchronizedItemStreamReader](https://docs.spring.io/spring-batch/reference/5.2/readers-and-writers/item-reader-writer-implementations.html)
- [Spring Batch 5.2 — Configuring a Step for Restart](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing/restart.html)
- [Spring Batch 5.2 — Configuring Retry Logic](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing/retry-logic.html)
- [Spring Batch 5.2 — Configuring Skip Logic](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing/configuring-skip.html)
- [Spring Batch 5.2 — Batch Processing and Transactions](https://docs.spring.io/spring-batch/reference/5.2/transaction-appendix.html)
- [Spring Batch 5.2 — Monitoring and Metrics](https://docs.spring.io/spring-batch/reference/5.2/monitoring-and-metrics.html)
- [Spring Batch 5.2 — Spring Batch Integration](https://docs.spring.io/spring-batch/reference/5.2/spring-batch-integration.html)
- [Spring Batch 5.2.6 — StepExecution Javadoc](https://docs.spring.io/spring-batch/docs/5.2.6/api/org/springframework/batch/core/StepExecution.html)
- [Spring Batch 5.2.6 — JobLauncherTestUtils Javadoc](https://docs.spring.io/spring-batch/docs/5.2.6/api/org/springframework/batch/test/JobLauncherTestUtils.html)
- [Java 17 — CountDownLatch and memory consistency](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/CountDownLatch.html)
- [Java 17 — CyclicBarrier](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/CyclicBarrier.html)
- [Java 17 — Phaser](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/Phaser.html)
- [Java 17 — ExecutorService](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ExecutorService.html)
- [JUnit 5 — User Guide](https://junit.org/junit5/docs/current/user-guide/)
- [Spring Framework — Test-managed Transactions](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/tx.html)
- [Spring Framework — Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html)
- [PostgreSQL — Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html)
- [PostgreSQL — Explicit Locking](https://www.postgresql.org/docs/current/explicit-locking.html)
- [PostgreSQL — INSERT ON CONFLICT](https://www.postgresql.org/docs/current/sql-insert.html)
- [PostgreSQL — UPDATE](https://www.postgresql.org/docs/current/sql-update.html)
- [Testcontainers — PostgreSQL Module](https://java.testcontainers.org/modules/databases/postgres/)

> **Version and scope limitations:** This lesson targets **Spring Batch 5.2.x** and Java 17; Spring Batch 6 differs in APIs and multi-threaded execution, so snippets must not be assumed compatible verbatim. Java code blocks are **technical examples and integration test skeletons** requiring JUnit 5, `spring-batch-test`, Spring Boot Test (when using `@SpringBootTest`), a PostgreSQL test instance, datasource, `Job`, reader/writer, transaction manager, and explicit schema. Code was not executed inside this module during authoring; interleavings and test expectations are instructional scenarios, **not measured live test results**. Concurrency testing cannot exhaustively prove every interleaving, yet a suite of deterministic regression tests + integration/fault injection + production reconciliation substantially lowers scaling risk.

**Remember:** **Testing ordering and race conditions** in Spring Batch is not about verifying "every item always completes in source order". First define **the ordering contract and business invariants**, use latches/barriers to reproduce interleavings, and verify **zero lost data, zero duplicated side effects, zero stale overwrites, and clean restarts**. `@StepScope`, `TaskExecutor`, `gridSize`, `retryLimit`, and `JobRepository` each solve one slice of the problem; they **do not automatically create thread safety or exactly-once effects**. Protect shared state in the JVM, transactions/unique keys in the database, and ownership/idempotency in distributed topologies—then verify with explicit-oracle tests before scaling up production workers.
