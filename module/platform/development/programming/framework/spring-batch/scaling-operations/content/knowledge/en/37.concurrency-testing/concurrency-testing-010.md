# Testing concurrent metadata updates in Spring Batch

## Learning objectives

After this lesson, you can:

- Distinguish updating **Spring Batch metadata** from updating **business data**, especially when a job uses multi-threaded steps, parallel steps, partitioning, or remote workers.
- Understand the roles of `JobRepository`, `JobExplorer`, `JobInstance`, `JobExecution`, `StepExecution`, and the two kinds of `ExecutionContext` when multiple threads or JVMs operate concurrently.
- Explain **optimistic locking via the `VERSION` column** on execution tables, and why it prevents silent overwrites yet **does not automatically solve** all context races or side effects.
- Write controlled concurrency tests using **Java 17, Spring Batch 5.x, JUnit 5, `ExecutorService`, and `CountDownLatch`** where two metadata copies share the same version.
- Detect **lost updates**, **stale checkpoints**, `ExecutionContext` conflicts, ownership confusion on remote worker death, and cases where business commits precede metadata persistence.
- Use PostgreSQL to inspect `VERSION`, `READ_COUNT`, `COMMIT_COUNT`, `ROLLBACK_COUNT`, `STATUS`, and context metadata **using read-only queries**.
- Design tests for commits/rollbacks, retries, restarts, duplicate deliveries, failovers, rolling deployments, and chunk-boundary races.
- Establish PASS criteria based on **metadata accuracy, business results, and restartability** rather than merely "test had two threads and job `COMPLETED`".
- Analyze `JobRepository` load tolerance, connection pools, isolation levels, lock waits, and select safe concurrency limits.

## 1. A subtle bug: two workers concurrently writing progress for the same StepExecution

In the **SPRING_BATCH_SCALING_OPERATIONS** module, we learn to scale Spring Batch via multi-threading, parallel steps, partitioning, and distributed processing. When raising concurrency, not only readers/writers must be thread-safe: **orchestration and checkpoint metadata** must also preserve accurate semantics.

Suppose worker A and worker B accidentally process the same `StepExecutionId=501`:

~~~text
At t0, metadata database:
  StepExecutionId=501
  VERSION=12
  READ_COUNT=2000
  COMMIT_COUNT=10
  STATUS=STARTED

Worker A reads version 12.
Worker B also reads version 12.

A processes 200 more items, writing READ_COUNT=2200.
B processes 200 different items, also intending to write READ_COUNT=2200.
~~~

If a database update overwrites the whole row without checking version, the result can be a **lost update**: metadata still records 2,200 while logical processed work expected 2,400. On restart, the reader risks re-reading or skipping work depending on how checkpoints are used.

In standard `JdbcJobRepository`, key execution tables use `VERSION` for optimistic locking. Once one writer updates successfully, the writer holding the stale version typically receives an optimistic locking error rather than silently overwriting. **However, catching the error does not mean having two workers process one `StepExecution` is valid design.** The system must establish who owns the work, stop/recover safely, and reconcile data. That is the goal of this test.

~~~mermaid
sequenceDiagram
    participant A as Worker A
    participant B as Worker B
    participant R as Jdbc JobRepository
    participant D as BATCH_STEP_EXECUTION
    A->>R: Read StepExecution 501, version 12
    B->>R: Read StepExecution 501, version 12
    A->>R: update(step 501, expected version 12)
    R->>D: Conditional UPDATE
    D-->>R: 1 row, VERSION=13
    R-->>A: Success
    B->>R: update(step 501, expected version 12)
    R->>D: Conditional UPDATE
    D-->>R: 0 rows matched
    R-->>B: OptimisticLockingFailureException
~~~

**Key distinction:** the diagram shows two independently loaded *copies* of `StepExecution` colliding on version. If two threads share **one Java object**, mutate its fields, and call the repository, there is also an in-heap race; that outcome must be tested separately.

## 2. Which metadata belongs to which object?

JDBC metadata objects and tables in Spring Batch 5.x:

| Java domain | Default table | What must hold under concurrency |
| --- | --- | --- |
| `JobInstance` | `BATCH_JOB_INSTANCE` | Identity: job name + identifying parameters |
| `JobExecution` | `BATCH_JOB_EXECUTION` | Lifecycle/status/version of a single job run |
| `JobParameters` | `BATCH_JOB_EXECUTION_PARAMS` | Parameters and identifying flags; never use as shared mutable state |
| `StepExecution` | `BATCH_STEP_EXECUTION` | Counters, status, exit code, `VERSION`, and checkpoint lifecycle |
| Job `ExecutionContext` | `BATCH_JOB_EXECUTION_CONTEXT` | Job-execution-level state; avoid multiple branches writing the same key |
| Step `ExecutionContext` | `BATCH_STEP_EXECUTION_CONTEXT` | Per-step/partition state; must be serializable and stable across restarts |

`JobRepository` is responsible for creating, storing, and updating metadata; `JobExplorer` provides read access to execution history/state. Never treat a row in `BATCH_STEP_EXECUTION` as the sole source of truth for business commits or broker states.

### Why do the two contexts matter so differently?

- **StepExecutionContext**: stores reader positions, partition input keys, read ranges, and `ItemStream` state; in chunk-oriented steps, typically updated at chunk commit points per framework lifecycle.
- **JobExecutionContext**: information shared across steps; under common usage patterns, persisted at step boundaries rather than every chunk commit. Never use it as a live progress counter across concurrent workers.
- **Business database**: stores committed items, idempotency ledgers, or business outputs; may live in a different `DataSource`/transaction from the repository.

For example, two independent partitions can belong to one `JobExecution`, yet should own **two distinct `StepExecution`s**, each with its own context:

~~~text
JobExecution 700
  workerStep:partition0000, StepExecution 701
    snapshotId=snap-42; range=[1,5001); separate reader checkpoint
  workerStep:partition0001, StepExecution 702
    snapshotId=snap-42; range=[5001,10001); separate reader checkpoint
~~~

Do not force both partitions to write to the same `StepExecutionId=701` just to "accumulate `readCount`". Once branches finish, use a manager/aggregator and business reconciliation to compute totals.

## 3. Optimistic locking: the mechanism protecting execution rows

Tables such as `BATCH_JOB_EXECUTION` and `BATCH_STEP_EXECUTION` carry `VERSION`. Conceptually, an update works like this:

~~~sql
-- SQL illustrating compare-and-swap thinking.
-- NEVER run this statement directly against framework-managed BATCH_* tables.
UPDATE BATCH_STEP_EXECUTION
SET READ_COUNT = :newReadCount,
    COMMIT_COUNT = :newCommitCount,
    VERSION = :oldVersion + 1
WHERE STEP_EXECUTION_ID = :stepExecutionId
  AND VERSION = :oldVersion;
~~~

When affected rows = 1, the expected version still matched at update time. When affected rows = 0, another writer already updated the data or the row vanished; the repository handles the conflict per its API. **Never copy this illustrative query into a custom DAO to mutate metadata tables.** Spring Batch manages additional fields, transactions, serialization, and invariants that raw SQL fails to uphold.

### Difference between optimistic and pessimistic locking

| Property | Optimistic locking | Pessimistic locking |
| --- | --- | --- |
| Idea | Check version on `UPDATE`; reject on conflict | Lock row/resource before or during operation |
| On conflict | One writer fails explicitly | Other writers typically wait or hit timeout/deadlock |
| Advantage | Minimizes long-held locks when contention is low | Good when a critical section must serialize |
| Limitation | Conflicts do not auto-merge data accurately | Locks can cause bottlenecks or deadlocks if misordered |
| Used here | Repository execution version and app-level CAS | Ownership/lease locks or row-level guards per design |

**Optimistic locking detects conflicts; it does not replace business conflict resolution.** Catching the exception and calling `repository.update(staleStepExecution)` 100 times just triggers a retry storm. To retry safely, inspect the stale state, check whether business effects already committed, and determine the valid owner.

### Version is not a timestamp

Never substitute `LAST_UPDATED` for `VERSION`. Timestamps suffer from DB resolution limits, clock skew, and simultaneous updates. `VERSION` provides an **exact state-matching condition** per repository protocol, whereas timestamps are mainly for monitoring.

## 4. ExecutionContext is a different risk zone

An easily missed fact: `BATCH_JOB_EXECUTION_CONTEXT` and `BATCH_STEP_EXECUTION_CONTEXT` in the standard schema **do not have an independent `VERSION` column like `BATCH_STEP_EXECUTION`**. They store serialized contexts keyed by execution ID.

Therefore, never assume **arbitrary updates to any field of `ExecutionContext` get automatic CAS protection** merely because `StepExecution` has a version.

Two threads doing:

~~~java
// Anti-pattern: two parallel steps writing the same job-level key.
ExecutionContext sharedJobContext =
        stepExecution.getJobExecution().getExecutionContext();

sharedJobContext.putString("inputStatus", "READY_A");
// On another thread:
sharedJobContext.putString("inputStatus", "READY_B");
~~~

The final value of `inputStatus` depends on thread scheduling and persistence timing; sharing one `ExecutionContext` across threads is not an ordered business-state exchange protocol. Even if individual map operations are synchronized, **the full read-modify-write sequence is not atomic**.

### Why is context serialization challenging?

- A job/step context is serialized into a representation for persistence; if two writers compute from stale copies, saving the whole context can **clobber each other's keys**.
- `ItemStream` state may hold reader indices/checkpoints. Overwriting context can make restarts read the wrong data.
- Context mutations in RAM not yet persisted can be lost on JVM crash.
- Storing arbitrary hard-to-serialize objects or live resources/connections breaks restart and version upgrades.
- Huge contexts inflate read/write latency and increase contention on metadata transactions.

### Safer design

1. Keep **worker-local state** inside each `StepExecutionContext`; never share one context object across workers.
2. Give each partition its own **`StepExecution` ID/name and input key**.
3. Use immutable snapshots/manifests so a fresh reader can reconstruct exact data.
4. To aggregate multiple branches, use **durable outputs/ledgers with unique keys** and a post-barrier reconciliation step instead of concurrent writes to job context.
5. When promoting state between steps, use distinct keys and clear promotion ordering; never let two sibling flows write the same job key arbitrarily.
6. Never manually update `BATCH_*_EXECUTION_CONTEXT` via JDBC SQL to "fix an offset".

## 5. Concurrency models produce different races

| Model | `StepExecution`s | Metadata race sources | Mandatory tests |
| --- | --- | --- | --- |
| **Sequential step** | Steps run along flow | Restart/state bugs across chunks/steps | Checkpoint commit/rollback and resume |
| **Parallel steps** | Separate steps in sibling flows | Shared `JobExecution`/job context; promotion clashes | Two branches same key, barrier, job-level merge |
| **Multi-threaded step** | One `StepExecution` across chunk threads | Counter/context updates, shared reader/writer | Out-of-order chunk completions, restart |
| **Local partitioning** | Separate `StepExecution` per partition | Wrong partition identity, manager aggregation, shared beans | Verify all partitions and context isolation |
| **Remote partitioning** | `StepExecution`s across multiple JVMs | Duplicate dispatch of one `StepExecution`, duplicate replies, old owners | Two-worker delivery, stale-version/fencing |
| **Remote chunking** | Manager normally owns reader/chunk metadata | Lost requests/replies, redelivery, manager checkpoints | Successful commit with lost reply |
| **Parallel jobs with same parameters** | Contend for `JobInstance` identity | Two launches on same `JobInstance` | At most one valid launch per `JobRepository` policy |

**Never equate multi-threaded steps with partitioning.** `@StepScope` creates beans per `StepExecution`, which helps partitioning, yet does not turn a shared `ItemStreamReader` inside **the same `StepExecution`** into separate per-thread readers.

### System components under test

~~~mermaid
flowchart TD
    J["JobInstance + JobExecution"] --> PA["Parallel/partition manager"]
    PA --> SA["StepExecution A + StepContext A"]
    PA --> SB["StepExecution B + StepContext B"]
    SA --> RA["Reader/Writer A"]
    SB --> RB["Reader/Writer B"]
    RA --> OUT["Business output"]
    RB --> OUT
    SA --> REPO["JobRepository JDBC"]
    SB --> REPO
    J --> JC["JobExecutionContext shared scope"]
    JC --> RISK["Risk: concurrent job-context writes"]
    REPO --> VAL["Version/metadata integrity checks"]
    OUT --> REC["Business reconciliation"]
~~~

## 6. Invariants for evaluating a metadata concurrency test

A test PASSES not simply when "both threads exit without throwing". For concurrent metadata, the goal is usually **blocking invalid updates while preserving recoverability**.

| Invariant | Verification |
| --- | --- |
| No silent lost updates on one `StepExecution` | Two snapshots with same version: at most one stale update succeeds |
| Controlled version increments | Reload DB; verify `VERSION` and final values match exactly one writer |
| Metadata persisted beyond RAM | Use `JobExplorer`/JDBC to reload persisted rows |
| Distinct partition identities | Distinct `StepExecution` IDs/names for distinct partitions |
| A's step context never leaks into B | Reload both contexts; check keys/ranges/reader state |
| Job context never used as a concurrent global counter | Test conflicting keys / post-barrier merge |
| State never advances past business commits | Test rollback; restart checkpoints never skip uncommitted items |
| Replay never doubles business effects | Unique keys / operation ledgers and source–target reconciliation |
| Failures follow explicit handling paths | Conflict logs, ownership, retry/fail policy, zero silent swallows |
| Two nodes never write with unverified ownership | Fencing/isolation and split-brain tests |
| Metrics never substitute for DB truth | Reconcile logs/metrics against metadata and business DB |

### Two failure modes to distinguish

**False success:** both threads report "metadata update succeeded", yet the DB retains only the last thread's values, silently losing the first thread's data.

**Safe rejection:** one thread commits while the other receives `OptimisticLockingFailureException`. The system still needs recovery/investigation, yet a **silent overwrite** on a versioned row was prevented.

For two **distinct `StepExecution` IDs**, both can update concurrently without conflict; that is the intended behavior of local/remote partitioning.

## 7. Test environment: a real JDBC JobRepository is required

To verify Spring Batch optimistic locking on PostgreSQL, use a **JDBC `JobRepository` and `JobExplorer` reading the same metadata database**.

### Recommended setup

- Java 17, Spring Batch **5.x** with compatible Spring Boot and JUnit 5; PostgreSQL test DB or Testcontainers PostgreSQL.
- Use the Batch schema matching your library version (`BATCH_*` tables); never copy random Spring Batch 6.x DDL.
- Keep full `JobRepository` transactions intact. **Never mock `JobRepository.update`** when testing real DB optimistic locking.
- Tests must use two `StepExecution` objects **independently loaded from the DB** sharing the same initial version.
- **Do not annotate the test method with `@Transactional`**, because the test thread's transaction does not propagate to worker threads. An uncommitted parent transaction can hide fixtures from workers or hang on locks.
- Use `CountDownLatch`/`CyclicBarrier` to control the race window, never `Thread.sleep(100)` hoping a race triggers.
- Give each test a `JobInstance` with a **unique identifying parameter** to avoid colliding with other fixtures.
- Never run destructive concurrency tests against a production `JobRepository` or active real `StepExecution`s.

### Why might H2 or mocks fall short?

H2 works for unit smoke tests, yet its transaction isolation, row locking, sequences, and timings differ from PostgreSQL. A mocked test only proves your code called `update`; **it does not prove** JDBC CAS, deadlock behavior, or target-DB schema recovery.

In integration tests, record: both future outcomes, exception classes, before/after `VERSION`, row counters, and whether `StepExecution` reloads cleanly.

## 8. Read-only SQL for inspecting metadata

**Run only `SELECT` queries against the Batch schema**; never mutate framework-managed tables.

### StepExecution, counters, and version

~~~sql
SELECT
    STEP_EXECUTION_ID,
    JOB_EXECUTION_ID,
    STEP_NAME,
    VERSION,
    STATUS,
    READ_COUNT,
    WRITE_COUNT,
    COMMIT_COUNT,
    ROLLBACK_COUNT,
    LAST_UPDATED
FROM BATCH_STEP_EXECUTION
WHERE JOB_EXECUTION_ID = :jobExecutionId
ORDER BY STEP_EXECUTION_ID;
~~~

### JobExecution version

~~~sql
SELECT
    JOB_EXECUTION_ID,
    JOB_INSTANCE_ID,
    VERSION,
    STATUS,
    START_TIME,
    END_TIME,
    LAST_UPDATED
FROM BATCH_JOB_EXECUTION
WHERE JOB_EXECUTION_ID = :jobExecutionId;
~~~

### Context metadata existence without dumping sensitive contents

~~~sql
SELECT
    s.STEP_EXECUTION_ID,
    s.STEP_NAME,
    CASE WHEN c.STEP_EXECUTION_ID IS NULL THEN FALSE
         ELSE TRUE END AS has_context
FROM BATCH_STEP_EXECUTION s
LEFT JOIN BATCH_STEP_EXECUTION_CONTEXT c
  ON c.STEP_EXECUTION_ID = s.STEP_EXECUTION_ID
WHERE s.JOB_EXECUTION_ID = :jobExecutionId
ORDER BY s.STEP_EXECUTION_ID;
~~~

Contexts can hold file paths, input keys, tenant names, checkpoints, or sensitive data. Never dump `SERIALIZED_CONTEXT` into public logs just to "debug faster".

### Where is `VERSION` absent?

In the standard 5.x metadata schema, `BATCH_STEP_EXECUTION_CONTEXT`/`BATCH_JOB_EXECUTION_CONTEXT` lack their own `VERSION` column. Never build hypotheses assuming "context updates are CAS'd by a dedicated context-row version" without checking. If a schema was customized, inspect the **deployed DDL**, not assumptions from table names.

## 9. Java 17 + JUnit 5: creating two stale metadata copies and forcing concurrent updates

This integration test verifies that `JobRepository.update(StepExecution)` enforces real optimistic locking. It executes two updates via **two independent objects** sharing the same `VERSION` and uses a latch so both attempt updating after loading stale state.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.UUID;
import java.util.concurrent.Callable;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;
import org.springframework.batch.core.JobExecution;
import org.springframework.batch.core.JobParametersBuilder;
import org.springframework.batch.core.StepExecution;
import org.springframework.batch.core.explore.JobExplorer;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.dao.OptimisticLockingFailureException;

@SpringBootTest
class ConcurrentStepMetadataIntegrationTest {

    @Autowired JobRepository repository;
    @Autowired JobExplorer explorer;

    @Test
    void staleUpdateMustNotSilentlyOverwriteNewerStepVersion()
            throws Exception {

        String jobName = "metadata-probe-" + UUID.randomUUID();
        var parameters = new JobParametersBuilder()
                .addString("snapshotId", "fixed-test-snapshot", true)
                .toJobParameters();

        JobExecution job = repository.createJobExecution(
                jobName, parameters);

        StepExecution initial = job.createStepExecution(
                "workerStep:partition0000");
        repository.add(initial);

        // Two independent objects, never sharing the same heap reference.
        StepExecution left = explorer.getStepExecution(
                job.getId(), initial.getId());
        StepExecution right = explorer.getStepExecution(
                job.getId(), initial.getId());

        assertNotNull(left);
        assertNotNull(right);
        assertNotSame(left, right);
        assertEquals(left.getVersion(), right.getVersion());

        int oldVersion = left.getVersion();
        left.setReadCount(11);
        right.setReadCount(22);

        CountDownLatch ready = new CountDownLatch(2);
        CountDownLatch release = new CountDownLatch(1);

        ExecutorService pool = Executors.newFixedThreadPool(2);
        try {
            Callable<Throwable> updateLeft =
                    () -> tryUpdate(left, ready, release);
            Callable<Throwable> updateRight =
                    () -> tryUpdate(right, ready, release);

            Future<Throwable> a = pool.submit(updateLeft);
            Future<Throwable> b = pool.submit(updateRight);

            assertTrue(ready.await(5, TimeUnit.SECONDS),
                    "Both workers must reach the race gate");
            release.countDown();

            Throwable aError = a.get(15, TimeUnit.SECONDS);
            Throwable bError = b.get(15, TimeUnit.SECONDS);

            // Exactly one stale copy is allowed to win.
            assertTrue(
                    (aError == null) != (bError == null),
                    "Exactly one update should succeed");

            Throwable failure =
                    aError != null ? aError : bError;
            assertTrue(
                    failure instanceof OptimisticLockingFailureException,
                    "Stale writer should be rejected: " + failure);

            StepExecution persisted = explorer.getStepExecution(
                    job.getId(), initial.getId());

            assertNotNull(persisted);
            assertEquals(oldVersion + 1, persisted.getVersion());
            assertTrue(
                    persisted.getReadCount() == 11
                    || persisted.getReadCount() == 22);
        } finally {
            release.countDown(); // Never leave threads waiting if an assertion fails.
            pool.shutdownNow();
            assertTrue(pool.awaitTermination(10, TimeUnit.SECONDS));
        }
    }

    private Throwable tryUpdate(
            StepExecution snapshot,
            CountDownLatch ready,
            CountDownLatch release) throws InterruptedException {

        ready.countDown();
        if (!release.await(5, TimeUnit.SECONDS)) {
            throw new IllegalStateException("Race gate timed out");
        }

        try {
            repository.update(snapshot);
            return null;
        } catch (RuntimeException ex) {
            return ex;
        }
    }

}
~~~

**When running real tests:** configure the Spring test context with JDBC `JobRepository` and `JobExplorer` sharing the same metadata schema, and do not annotate the test with `@Transactional`. The test calls `repository.update(snapshot)` directly against a dedicated integration-test database. If the repository runs behind a transaction proxy, optimistic locking errors may be wrapped by transaction infrastructure; check the cause chain along with the reloaded row/version rather than editing `BATCH_*` tables to force a pass.

**Why avoid sleeps:** both objects loaded the same version **before** spawning futures, and `ready/release` ensures both workers hit the race gate together. Even if the DB serializes the two `UPDATE`s in either order, the version predicate allows at most one stale update to succeed.

**Test scope limitation:** this tests **exactly one versioned execution row**. It does not yet prove two context rows avoid lost updates or that reader checkpoints match the business DB after crashes; follow up with the next tests.

## 10. Testing two independent StepExecutions never contaminate each other's checkpoints

Section 9's test **deliberately pitted two metadata copies with the same ID against each other**. In proper partitioning, each partition owns a separate `StepExecution` and independent `StepExecutionContext`:

~~~text
JobExecution ID=800
  StepExecution ID=801 / workerStep:partition0000
    inputKey=shard-A; lastCommittedId=500
  StepExecution ID=802 / workerStep:partition0001
    inputKey=shard-B; lastCommittedId=1500
~~~

### JUnit 5 with real repository and barrier

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.UUID;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;
import org.springframework.batch.core.JobExecution;
import org.springframework.batch.core.JobParametersBuilder;
import org.springframework.batch.core.StepExecution;
import org.springframework.batch.core.explore.JobExplorer;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class PartitionContextIsolationIntegrationTest {

    @Autowired JobRepository repository;
    @Autowired JobExplorer explorer;

    @Test
    void differentStepContextsPersistIndependently() throws Exception {
        JobExecution job = repository.createJobExecution(
                "partition-context-" + UUID.randomUUID(),
                new JobParametersBuilder()
                    .addString("snapshotId", "snap-fixture", true)
                    .toJobParameters());

        StepExecution p0 = job.createStepExecution(
                "workerStep:partition0000");
        StepExecution p1 = job.createStepExecution(
                "workerStep:partition0001");
        repository.add(p0);
        repository.add(p1);

        p0.getExecutionContext().putString("inputKey", "shard-A");
        p0.getExecutionContext().putLong("lastCommittedId", 500L);
        p1.getExecutionContext().putString("inputKey", "shard-B");
        p1.getExecutionContext().putLong("lastCommittedId", 1500L);

        CountDownLatch ready = new CountDownLatch(2);
        CountDownLatch go = new CountDownLatch(1);
        ExecutorService pool = Executors.newFixedThreadPool(2);

        try {
            var a = pool.submit(() -> {
                ready.countDown();
                await(go);
                repository.updateExecutionContext(p0);
            });
            var b = pool.submit(() -> {
                ready.countDown();
                await(go);
                repository.updateExecutionContext(p1);
            });

            assertTrue(ready.await(5, TimeUnit.SECONDS));
            go.countDown();
            a.get(15, TimeUnit.SECONDS);
            b.get(15, TimeUnit.SECONDS);
        } finally {
            go.countDown();
            pool.shutdownNow();
            assertTrue(pool.awaitTermination(10, TimeUnit.SECONDS));
        }

        StepExecution reloaded0 = explorer.getStepExecution(
                job.getId(), p0.getId());
        StepExecution reloaded1 = explorer.getStepExecution(
                job.getId(), p1.getId());

        assertNotNull(reloaded0);
        assertNotNull(reloaded1);
        assertEquals("shard-A",
                reloaded0.getExecutionContext().getString("inputKey"));
        assertEquals(500L,
                reloaded0.getExecutionContext().getLong(
                        "lastCommittedId"));
        assertEquals("shard-B",
                reloaded1.getExecutionContext().getString("inputKey"));
        assertEquals(1500L,
                reloaded1.getExecutionContext().getLong(
                        "lastCommittedId"));
    }

    private static void await(CountDownLatch latch) {
        try {
            if (!latch.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Barrier timeout");
            }
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException("Interrupted", ex);
        }
    }
}
~~~

**Run conditions:** the Spring test context provides `JobRepository`/`JobExplorer` against the same JDBC database, without `@Transactional` on the test method. Both `StepExecution`s must have distinct IDs, giving each context its own row. Reload via repository/explorer to verify **persisted state**, not merely in-heap Java object mutations.

This tests **context isolation**, not input-range correctness or writer idempotency. Two contexts can stay isolated while both workers are still misconfigured to read the same business items if the manifest is wrong.

## 11. Testing that JobExecutionContext read–modify–write is not atomic

Even if individual key reads/writes do not corrupt map structure, "read, add one, write back" is not an atomic transaction across two threads.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;
import org.springframework.batch.item.ExecutionContext;

class SharedContextLostUpdateTest {

    @Test
    void concurrentReadModifyWriteCanLoseUpdate()
            throws Exception {

        ExecutionContext context = new ExecutionContext();
        context.putLong("total", 0L);

        CountDownLatch bothHaveRead = new CountDownLatch(2);
        CountDownLatch releaseWrites = new CountDownLatch(1);
        ExecutorService pool = Executors.newFixedThreadPool(2);

        try {
            var a = pool.submit(() -> increment(
                    context, bothHaveRead, releaseWrites));
            var b = pool.submit(() -> increment(
                    context, bothHaveRead, releaseWrites));

            assertTrue(bothHaveRead.await(5, TimeUnit.SECONDS));
            releaseWrites.countDown();
            a.get(10, TimeUnit.SECONDS);
            b.get(10, TimeUnit.SECONDS);

            // Both read 0, then both write 1.
            // This result deliberately reproduces a design flaw.
            assertEquals(1L, context.getLong("total"));
        } finally {
            releaseWrites.countDown();
            pool.shutdownNow();
            assertTrue(pool.awaitTermination(10, TimeUnit.SECONDS));
        }
    }

    private static void increment(
            ExecutionContext context,
            CountDownLatch bothHaveRead,
            CountDownLatch releaseWrites) {
        long before = context.getLong("total");
        bothHaveRead.countDown();

        try {
            if (!releaseWrites.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Barrier timeout");
            }
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException(ex);
        }

        context.putLong("total", before + 1L);
    }
}
~~~

**This test intentionally reproduces a bug.** It PASSES when producing `1` instead of `2` to demonstrate a lost update in read-modify-write. In a real application where both business updates must count, `1` is a **business FAIL**.

### Proper design

- Each step/partition keeps its own `processedCount` inside `StepExecutionContext`.
- Wait for the split/join/barrier, then have an aggregation step sum from committed outputs or states.
- If a cross-JVM shared counter is required, use a database transaction/atomic update or a ledger keyed by unique operation ID.
- `AtomicLong` is safe inside one JVM, yet neither persists automatically nor synchronizes across two worker machines.
- Never use `JobExecutionContext` as a distributed latch, job-wide shared counter, or message queue.

## 12. Testing CAS on an **application table**, never by editing `BATCH_*` tables

To demonstrate optimistic updates for business metadata, create an **application-owned table** in a dedicated test schema:

~~~sql
CREATE TABLE app_partition_summary (
    snapshot_id VARCHAR(100) NOT NULL,
    partition_name VARCHAR(100) NOT NULL,
    processed_count BIGINT NOT NULL DEFAULT 0,
    version BIGINT NOT NULL DEFAULT 0,
    PRIMARY KEY (snapshot_id, partition_name)
);

INSERT INTO app_partition_summary (
    snapshot_id, partition_name, processed_count, version
) VALUES ('snap-fixture', 'partition0000', 100, 7);
~~~

Two clients both read `processed_count=100`, `version=7`. Client A:

~~~sql
UPDATE app_partition_summary
SET processed_count = 150,
    version = version + 1
WHERE snapshot_id = 'snap-fixture'
  AND partition_name = 'partition0000'
  AND version = 7
RETURNING processed_count, version;
~~~

Client B also specifies expected version 7:

~~~sql
UPDATE app_partition_summary
SET processed_count = 160,
    version = version + 1
WHERE snapshot_id = 'snap-fixture'
  AND partition_name = 'partition0000'
  AND version = 7
RETURNING processed_count, version;
~~~

In PostgreSQL, one update succeeds while the other normally returns **0 rows** because `version` incremented to 8, or throws a serialization error under strict isolation levels. **The desired outcome is detecting the conflict**, not requiring A to beat B or vice versa.

Do not blindly "resolve" the conflict by reloading version 8 and writing `processed_count=160`. You must know whether 150 and 160 are two absolute checkpoints, two independent increments, or two workers duplicating business items. Merging must follow the business contract and idempotency.

### A replay-safe ledger is more reliable than counting attempts

~~~sql
CREATE TABLE app_completed_item (
    snapshot_id VARCHAR(100) NOT NULL,
    business_item_id BIGINT NOT NULL,
    partition_name VARCHAR(100) NOT NULL,
    PRIMARY KEY (snapshot_id, business_item_id)
);

INSERT INTO app_completed_item (
    snapshot_id, business_item_id, partition_name
)
VALUES (:snapshotId, :businessItemId, :partitionName)
ON CONFLICT (snapshot_id, business_item_id) DO NOTHING;
~~~

The unique key stops the same business item from inserting duplicate rows on replay. However, `ON CONFLICT DO NOTHING` alone does not prevent duplicate email/API/payment side effects or prove valid partitioning; pair it with ownership checks and reconciliation.

## 13. Transaction boundaries: business commit differs from metadata commit

If `JobRepository` and the business writer use **two independent datasources or transaction managers**, business output may commit while checkpoint metadata remains stale:

~~~mermaid
sequenceDiagram
    participant W as Worker
    participant B as Business DB
    participant J as JobRepository
    participant R as Recovery Worker
    W->>B: Commit chunk N
    B-->>W: COMMIT OK
    Note over W,J: JVM crash before metadata checkpoint
    R->>J: Read StepExecutionContext
    J-->>R: Last durable checkpoint N-1
    R->>B: Replay chunk N
    B-->>R: UPSERT/dedup, final output accurate
~~~

**Metadata `VERSION` columns do not create a distributed transaction** across the business DB, repository, and broker. When business outputs and metadata properly share **one local DB transaction**, chunk-boundary atomicity is much stronger; always test your actual configuration.

### Mandatory failure-window test

1. Prepare a small immutable snapshot with a unique deterministic read order.
2. Let the writer finish committing a chunk to the business DB.
3. Inject a failure on the metadata persistence path in a setup with **two separate transaction resources**, simulating "business commit before checkpoint".
4. Recover the same `JobInstance` once state is brought back to restartable via a valid procedure.
5. Verify the reader replays the uncheckpointed portion while the writer does not duplicate effects.
6. Reconcile source–target business keys, payloads/versions, and external side effects.
7. Verify `StepExecutionContext` never skips an uncommitted item.
8. Record the actual failure window rather than merely counting test threads.

`READ_COUNT`/`WRITE_COUNT` are framework metadata, not directly the count of newly inserted unique business rows in the DB when retries, skips, upserts, and rollbacks occur. Oracles must inspect the input snapshot and committed outputs.

## 14. Concurrent launches of the same JobInstance: two schedulers collide

Another race happens when **two schedulers** start a job with the **exact same job name and identifying parameters**.

~~~text
Scheduler A -> launch import-orders(snapshotId=snap-42)
Scheduler B -> launch import-orders(snapshotId=snap-42)

Both reach JobRepository nearly simultaneously.
~~~

With a properly configured JDBC `JobRepository`, creating `JobInstance`/`JobExecution` uses transactions and isolation to guard identity. Depending on job state, timing, and database, one request is rejected due to an already-running execution, duplicate identity, or transaction conflict.

### Test checklist

- Real `JobLauncher` setup with real JDBC `JobRepository`; never mock the repository.
- Both launches share the exact **identifying `JobParameters`** and a start barrier.
- Never allow two worker sets to process the same `snapshotId` unintentionally.
- Reload `BATCH_JOB_INSTANCE`/`BATCH_JOB_EXECUTION` via `SELECT` to verify identity, execution count, and statuses.
- Record the actual exception: `JobExecutionAlreadyRunningException`, instance-creation race, or serialization/duplicate-key exceptions may depend on timing.
- If the job already `COMPLETED`, a relaunch may be rejected by the completed-instance policy; **do not** force every race to throw the exact same exception class.
- If an orphaned `STARTED` execution remains after a crash, follow the recovery/ownership runbook; never edit `BATCH_*` directly or invent a new identifying `run.id` just to bypass the error.

**Isolation levels on repository `create*` methods are configurable** and impact contention. In Spring Batch 5.x, check your active config against your database; `SERIALIZABLE` offers stronger protection in some contexts yet increases waits and serialization failures. Never conclude "`READ_COMMITTED` is always safe" from a smoke test.

## 15. Remote partitioning: duplicate delivery and stale owners

In remote partitioning, the manager dispatches a request to run a `StepExecution` over middleware. If a worker finishes processing yet its reply is lost, the request may be redelivered to another worker.

~~~mermaid
sequenceDiagram
    participant M as Manager
    participant Q as Broker
    participant A as Worker A
    participant J as JDBC JobRepository
    participant B as Worker B
    M->>Q: Request StepExecution 501
    Q->>A: Deliver 501
    A->>J: Update version 12 -> 13
    Note over A,M: Reply lost
    Q->>B: Redelivery 501
    B->>J: Reload current state
    J-->>B: Version 13 + current status/context
    B->>M: Follow ownership/recovery protocol
~~~

### Required tests

1. Two consumers receive the same `StepExecutionId` within one time window.
2. Worker A commits output and loses its reply; worker B receives the redelivered request.
3. Worker A loses connectivity to the manager while still able to write to the business DB.
4. Worker B takes over only after **fencing/isolating** A or proving A is no longer running.
5. B loads the latest state from `JobRepository` rather than treating a serialized stale request as the source of truth.
6. Worker replies arrive out of dispatch order; manager enforces proper correlation/ownership.
7. New workers use metadata schemas/serializers compatible with older workers.
8. Manager dies while some workers are still running; recovery reconciles current metadata and outputs.
9. Multiple parallel partitions never reuse names/IDs for different input ranges within the same `JobInstance`.

**`StepExecution` version alone cannot fence all business effects.** A can still call external APIs or write to another DB before being rejected by the repository. For active takeovers during network partitions, enforce generations/leases checked at the **write target**, or isolate the old owner.

### Remote chunking needs different tests

Remote chunking normally lets the manager own the reader/checkpoint while workers receive item chunks to process/write. Therefore, never assume remote partitioning's per-worker reader offset model. Test request/reply correlation, redeliveries, manager checkpoints, and writer idempotency on the same operation identity.

## 16. Parallel steps: testing conflicts when promoting job context

A job has two sibling flows:

~~~text
Flow customers:
  customerStep -> promote key "loadedCount"

Flow orders:
  orderStep    -> promote key "loadedCount"

After split:
  reportStep reads "loadedCount"
~~~

There is zero guarantee that "`loadedCount` equals the sum of both" simply because both flows `COMPLETED`. One promotion can overwrite the other, or both branches can share the same heap context object.

### Adversarial scheduling test

- Test A: hold customers at a barrier before finishing, letting orders finish first.
- Test B: hold orders at a barrier, letting customers finish first.
- In both runs, business report data must be identical.
- If outputs differ, the job likely relies on **last-writer-wins** or reads staging before `READY`.
- Right pattern: each stage writes its own output/marker; after the split barrier, a validation/reconciliation step checks all committed stages.

### Application-owned metadata

~~~sql
CREATE TABLE app_stage_marker (
    snapshot_id VARCHAR(100) NOT NULL,
    stage_name VARCHAR(50) NOT NULL,
    expected_count BIGINT NOT NULL,
    committed_count BIGINT NOT NULL,
    validated BOOLEAN NOT NULL DEFAULT FALSE,
    PRIMARY KEY (snapshot_id, stage_name)
);
~~~

Downstream gate query:

~~~sql
WITH required(stage_name) AS (
    VALUES ('customers'), ('orders')
)
SELECT r.stage_name
FROM required r
LEFT JOIN app_stage_marker m
  ON m.snapshot_id = :snapshotId
 AND m.stage_name = r.stage_name
WHERE m.stage_name IS NULL
   OR m.validated IS DISTINCT FROM TRUE
   OR m.expected_count IS DISTINCT FROM m.committed_count;
~~~

Require **0 rows** before proceeding. Count equality can hide canceling missing/extra rows, so critical reports must reconcile business keys/versions, not counts alone. Markers must be published **post-commit** for the exact immutable snapshot.

### JobExecutionContext is not a distributed barrier

An `ExecutionContextPromotionListener` can copy values from step context to job context **when a step completes**, yet does not replace locks, barriers, or merge rules between sibling flows. For concurrent critical data, use stage-specific keys, explicit flow ordering, and durable outputs/ledgers.

## 17. Multi-threaded step: one StepExecution, many chunk threads

In a multi-threaded step, multiple chunks run concurrently through one `StepExecution`. Beyond DB optimistic locking, **in-memory and checkpoint** races occur:

- `ItemReader` with a non-thread-safe mutable cursor/index.
- `ItemWriter` or `ItemProcessor` holding unguarded singleton state.
- Chunks finishing out of read order, so cursor checkpoints no longer represent a clean committed input prefix.
- Listeners writing a `lastProcessedId` variable from multiple threads in arbitrary completion order.
- Code calling `repository.update(...)` manually on worker threads and colliding with the framework lifecycle.
- One chunk rolling back while another commits, skewing shared-counter progress views.
- A `@StepScope` reader inside the same `StepExecution` does not create a separate bean **per thread**.

### Required tests

1. Build a 10,000-item snapshot with unique business keys and deterministic ordering.
2. Run a single-thread baseline to establish expected output.
3. Run concurrency 2, 4, 8 on the same workload and DB quotas.
4. Inject controlled processing delays to force out-of-order chunk commits.
5. Kill the JVM right as one chunk commits while another is in flight.
6. Restart the same `JobInstance`, snapshot, and checkpoint without changing reader ordering.
7. Query source–output missing/extra/version mismatches and duplicate effects by business identity.
8. Compare `StepExecution`/`VERSION`/`ExecutionContext` in the repository against logs/metrics.
9. Verify reader/writer thread safety from Javadocs and tests, never from "saw no exceptions".
10. If checkpoints are unsafe, switch to partitioning (giving each worker its own `StepExecution`) or use process-indicators/idempotency rather than blindly adding `synchronized`.

`SynchronizedItemStreamReader` or locking `read()` reduces reader-call races, yet **does not automatically make restarts accurate** when chunks complete or roll back out of order. Always verify with fault injection.

## 18. Metadata contention: affecting not just correctness, but throughput

As worker/chunk counts climb, `JobRepository` writes more metadata. On a shared database, `BATCH_STEP_EXECUTION`/context tables can become a bottleneck.

### Relevant signals

| Group | Signal | Question |
| --- | --- | --- |
| Metadata integrity | `OptimisticLockingFailureException` | Are two writers contending on one `StepExecution`, or is there a lifecycle bug? |
| Repository DB | Write latency, lock waits, deadlocks, I/O | Are metadata transactions unusually slow? |
| JDBC pool | Active/idle/pending/max, acquire p95 | Are workers waiting for repo connections? |
| Chunk | Commit/rollback rate, chunk p95/p99 | Are excessive commits/s causing metadata churn? |
| Step | `READ_COUNT`, `WRITE_COUNT`, `COMMIT_COUNT` | Is metadata advancing in line with expected work? |
| Worker | Active threads, queues, retry counts | Is backpressure properly bounded? |
| Recovery | Last durable checkpoint, RTO | Can restarts resume from accurate state? |
| Business | Unique commits/s, reconciliation mismatches | High throughput aside, is data accurate? |

`StepExecution.VERSION` **incrementing is normal** as the framework updates rows, not automatically an error. Optimistic conflicts, exceptions, or mismatches are the signals requiring classification.

### PostgreSQL: locks/sessions when repository is under load

~~~sql
SELECT
    application_name,
    state,
    wait_event_type,
    wait_event,
    COUNT(*) AS sessions
FROM pg_stat_activity
WHERE datname = current_database()
GROUP BY application_name, state, wait_event_type, wait_event
ORDER BY sessions DESC;
~~~

~~~sql
SELECT
    pid,
    pg_blocking_pids(pid) AS blocking_pids,
    now() - query_start AS query_age,
    left(query, 140) AS query_sample
FROM pg_stat_activity
WHERE datname = current_database()
  AND cardinality(pg_blocking_pids(pid)) > 0;
~~~

Use appropriate monitoring privileges and never log SQL containing sensitive data. Do not assume many `BATCH_STEP_EXECUTION` rows indicate contention if they belong to **distinct `StepExecution` IDs**; a large partitioned job naturally has many valid rows.

### Why not fix it by turning off checkpoints?

Reducing metadata frequency can raise throughput on some workloads, at the cost of larger uncheckpointed work windows and higher retry/restart overhead. Disabling state persistence to "eliminate optimistic locks" can prevent jobs from resuming accurately. Before tuning chunk sizes, identify **who is writing the same row** and why.

## 19. Metadata concurrency and fault-injection test matrix

A reliable test suite separates **logic races**, **repository races**, **transaction races**, and **inter-worker ownership races**.

| Scenario | Trigger | Oracle / expectation |
| --- | --- | --- |
| Two copies, same `StepExecutionId`/version | Load before barrier, call `repository.update` concurrently | One succeeds, stale writer rejected, zero silent lost updates |
| Two contexts, distinct IDs | Persist concurrently | Each partition context reloads exact input key/offset |
| Two threads increment shared context | Both read before barrier, then both write | Reproduces lost update, drives safer design |
| Two clients CAS application row | Same expected version | One wins, one gets explicit conflict |
| Two schedulers launch same instance | Barrier before `JobLauncher.run` | Never spawns two worker sets on the same `JobInstance` |
| Sibling flows promote same key | Finish A then B, and vice versa | Catches finish-order-dependent outputs |
| Multi-threaded chunks finish out of order | Block one chunk before writer | Checkpoints/restarts drop zero business items |
| Chunk rollback after context mutation | Inject writer failure | Durable checkpoint never passes uncommitted work |
| Business DB commits before metadata | Two resources, inject failure | Replay causes zero double effects |
| Repository commits, reply lost | Drop reply | Manager reconciles state and correlation |
| Worker A network-partitioned | Block control plane, keep business DB path | Owner fencing/isolation blocks double effects |
| Manager crashes while workers run | Kill manager | Recovery from persisted state, no blind dispatch |
| Rolling deploy alters serializer | New worker opens old context | Compatibility or clear failure notice |
| Snapshot expired retention | Reopen checkpoint | Fails cleanly, never falls back to live source |
| Undersized repository JDBC pool | Raise chunk/worker concurrency | Pending/lock waits instrumented, backpressure holds |
| Business output missing/duplicated | Inject against test app tables | Reconciliation FAILS even if step `COMPLETED` |

### Rules for injecting faults

- Run in **staging/test**, never altering metadata of active production jobs.
- Inject faults at **test** DAO/proxy/network/transaction boundaries; never mutate `VERSION`/`STATUS` in `BATCH_*` to "force races".
- Use latches or barriers to control timing, with timeouts so CI never hangs; `Thread.sleep` never reliably creates races.
- Give every test unique identifying `JobInstance` parameters so parallel tests never pollute fixtures.
- Never let tests churn metadata versions in infinite retry loops.
- Clean up fixtures via isolated test databases and framework lifecycles.
- Record Spring Batch version, JDBC driver, DB isolation, connection pool, and detailed outcomes.
- Test multiple schedules/seeds to increase bug detection; **never replace barriers with 1,000 random runs**.

## 20. Three oracle layers: metadata, business output, and recovery

An accurately reported optimistic conflict is not enough to PASS. Verify all three gates:

~~~mermaid
flowchart TD
    T["Concurrent metadata / fault test"] --> M["A: Metadata integrity"]
    T --> O["B: Business reconciliation"]
    T --> R["C: Restart/recovery"]
    M --> G{"All PASS?"}
    O --> G
    R --> G
    G -->|"Yes"| OK["Test PASS"]
    G -->|"No"| FAIL["Test FAIL + root cause"]
~~~

### Gate A: metadata integrity

- A `StepExecution`'s `VERSION` increments only on valid repository updates.
- Stale copies never silently overwrite counters or checkpoints.
- `StepExecutionContext` matches the right partition, snapshot, and reader state.
- Context is **reloaded from the DB** post-commit; never assert solely on in-heap objects.
- `JobExecutionContext` is never used by multiple flows to add progress without a merge protocol.
- Old worker owners never run in parallel unchecked alongside new workers.

### Gate B: business output

Suppose the application owns `app_input_snapshot` and `app_output` with `(snapshot_id,record_id)` as business identity:

~~~sql
-- Required records absent from output.
SELECT record_id
FROM app_input_snapshot
WHERE snapshot_id = :snapshotId
EXCEPT
SELECT record_id
FROM app_output
WHERE snapshot_id = :snapshotId;
~~~

~~~sql
-- Outputs not belonging to the target snapshot.
SELECT record_id
FROM app_output
WHERE snapshot_id = :snapshotId
EXCEPT
SELECT record_id
FROM app_input_snapshot
WHERE snapshot_id = :snapshotId;
~~~

~~~sql
-- Matching key with differing version/payload.
SELECT s.record_id
FROM app_input_snapshot s
JOIN app_output o
  ON o.snapshot_id = s.snapshot_id
 AND o.record_id = s.record_id
WHERE s.snapshot_id = :snapshotId
  AND (
      s.source_version IS DISTINCT FROM o.source_version
      OR s.payload IS DISTINCT FROM o.payload
  );
~~~

For a verbatim snapshot copy, expect **0 rows** across all queries. If processors filter/transform, reconcile against the **business-expected output set** rather than assuming output count = input count. Never rely on `COUNT(*)` alone because one missing and one extra record cancel out.

### Gate C: restart/recovery

- The fault occurred at the defined window, with matching output/metadata evidence.
- Verified the old worker stopped or was fenced.
- Restarted with identical identifying `JobParameters` and snapshot/partition mapping.
- Verified reader sort order, restored checkpoints, and idempotent writers.
- Reconciled business DB/ledgers after replay.
- If an orphaned `STARTED` execution remains, use the runbook and framework controls—never edit `BATCH_*` manually.

## 21. Why unconditionally retrying OptimisticLockingFailureException is dangerous?

Illustrative anti-pattern:

~~~java
// Do NOT copy into production.
for (int attempt = 0; attempt < 100; attempt++) {
    try {
        repository.update(staleStepExecution);
        break;
    } catch (OptimisticLockingFailureException ignored) {
        // Still using the stale object without verifying owner.
    }
}
~~~

Why this is broken:

1. `staleStepExecution` holds outdated version, counters, and checkpoint.
2. Business effects may already have committed before the metadata conflict.
3. The updating worker may **have already lost partition ownership**.
4. A retry loop spikes load on the `JobRepository` DB and connection pool.
5. "Copying the new version" onto the stale object and saving overwrites the true owner's progress.
6. Checkpoints have no automatic merge semantics; you cannot arbitrarily add two offsets/counters.

| Root cause | Remediation |
| --- | --- |
| Two workers updating the same `StepExecution` ID | Fix dispatch/ownership; block double processing |
| Multi-threaded step manually updating metadata outside framework | Remove custom concurrent updates; fix reader/writer state |
| Shared `JobExecutionContext` key | Split keys/step contexts; merge post-barrier |
| Duplicate request/reply | Correlation/owner fencing, reload state, idempotent writer |
| Business commits ahead of metadata | Recover/replay by business key and reconcile |
| Repository JDBC lock/pool saturation | Backpressure, pool sizing, shorter transactions |
| Schema/serializer version mismatch | Migrations and rolling-deploy compatibility tests |

**A conflict proves contention was caught, not an error to swallow** so dashboards stay green.

## 22. Observability for concurrent metadata updates

| Signal | Why it is needed |
| --- | --- |
| `jobName`/`jobInstanceId` | Identifies the logical run |
| `jobExecutionId` | Distinguishes attempts/restarts |
| `stepExecutionId`/`stepName` | Pinpoints the metadata row |
| `snapshotId`/`partitionName` | Identifies the worker's assigned slice |
| `expectedVersion`/`persistedVersion` | Explains stale updates |
| `workerId`/owner epoch | Identifies which node holds write rights |
| `commitCount`/last checkpoint | Places conflicts inside exact failure windows |
| Repository transaction p95/p99 | Separates contention from slow DB I/O |
| Hikari pending/acquisition timeouts | Reveals metadata writes waiting on connections |
| Retry/rollback/skip counts | Separates duplicate attempts from useful work |
| Unique business commits + mismatches | Verifies real data accuracy |

Never log full `ExecutionContext`s or sensitive payloads for debugging. Use properly scoped structured logs/traces; keep `stepExecutionId` and item IDs out of high-cardinality Prometheus labels.

### Be careful interpreting "many rows" in metadata

Having many `BATCH_STEP_EXECUTION` rows is normal for partitioning. Watch for **competing writes to the same `StepExecution` ID**, invalid versions, mixed contexts, or duplicate owners—not high total row counts.

## 23. Runbook when abnormal concurrent metadata updates occur

When `OptimisticLockingFailureException` fires or checkpoints/metadata diverge:

1. **Scope** the job, `JobInstance`, `JobExecution`, `StepExecution` ID/name, partition, and timestamps.
2. **Check the contested ID:** is it the exact same `StepExecutionId` or independent `StepExecution`s?
3. **`SELECT` metadata:** `VERSION`, `STATUS`, `READ_COUNT`, `WRITE_COUNT`, `COMMIT_COUNT`, `ROLLBACK_COUNT`, `LAST_UPDATED`. Never alter framework schemas.
4. **Verify ownership:** look for duplicate deliveries, dual schedulers, stale-worker failovers, or custom updates in multi-threaded steps.
5. **Inspect context:** input keys/ranges, reader checkpoints, job-level promotions; never dump serialized contexts publicly.
6. **Check transaction boundaries:** do business DB, repository, and broker actually share one transaction resource?
7. **Reconcile business output** by unique key/version and audit email/payment/event side effects.
8. **Confirm old workers stopped or were fenced** before redispatching.
9. **Classify root cause:** in-heap lost update, stale JDBC update, context overwrite, DB lock/timeout, serializer mismatch, or message redelivery.
10. **Recover executions via the framework runbook**, never by manually editing `BATCH_*` tables.
11. **Throttle load controllably** if retry storms or metadata pool saturation are active.
12. **Add a regression test** using barriers/injection at the exact failure window.
13. **Re-evaluate** metadata transaction latency, optimistic conflicts, last durable checkpoint, RTO, and output reconciliation.
14. **Close the incident** only when metadata, business data, and ownership are all verified—not merely when exceptions stop appearing.

### Knee-jerk reactions to avoid

- Running SQL `UPDATE BATCH_STEP_EXECUTION SET VERSION=...` to force past errors.
- Deleting `BATCH_STEP_EXECUTION_CONTEXT` to "reset checkpoints".
- Bumping `run.id` to spawn a new `JobInstance` while the old execution is still running.
- Catching and ignoring `OptimisticLockingFailureException` and reporting `COMPLETED`.
- Taking a stale object, bumping its version to match the DB, and writing back stale counters.
- Treating log timestamps across two JVMs as absolute commit-order proof.
- Simply growing thread/JDBC pools when the root cause is duplicate ownership.
- Disabling `saveState` without an alternative restart and idempotency strategy.

## 24. Case study exercise: version 12 and two remote workers

A remote partitioning job processes a 10,000-order snapshot. Due to a dispatch bug, `StepExecutionId=501` is sent to **both A and B**.

~~~text
BATCH_STEP_EXECUTION:
  STEP_EXECUTION_ID = 501
  VERSION = 12
  READ_COUNT = 2000
  COMMIT_COUNT = 10
  STATUS = STARTED

Workers A and B both load version 12.

A tries to save READ_COUNT=2200, COMMIT_COUNT=11.
B tries to save READ_COUNT=2400, COMMIT_COUNT=12.

A has already written 200 orders to the business DB.
B may also have written 200 orders.
Business DB and repository use two separate transaction managers.
~~~

**Questions:**

1. Under standard optimistic locking, can both A and B succeed in updating `VERSION=12`?
2. If A wins, what might `VERSION` and `READ_COUNT` be?
3. Does B receiving `OptimisticLockingFailureException` prove B has not committed business output?
4. Why can't you add A's and B's `READ_COUNT`s together as the "total"?
5. How do you determine whether B's 200 orders duplicate or differ from A's 200 orders?
6. Why is `JobExecution.getStatus()==COMPLETED` insufficient to PASS?
7. If `partition0000` and `partition0001` are genuinely independent, how many `StepExecution` IDs should exist?
8. Will two sibling flows writing job context key `processedTotal` produce the right sum?
9. Describe how to use `CountDownLatch` to reproduce a stale-version conflict deterministically.
10. Describe a test proving two contexts with different IDs persist independently via `JobRepository`.
11. Why does changing an identifying `run.id` risk reprocessing instead of resuming the old checkpoint?
12. Name the three oracle classes required before declaring recovery successful.

### Answer key

- **(1)** No; when two stale copies update the same row/version via JDBC optimistic locking, at most one stale-version update wins.
- **(2)** Typically `VERSION=13`, `READ_COUNT=2200` when A succeeds. Always reload the DB rather than trusting pre-commit logs.
- **(3)** No. B may have committed business output before failing to persist metadata; two resources are not atomic by default.
- **(4)** `READ_COUNT` is an absolute progress counter for **the same `StepExecution`**, not two independent item batches.
- **(5)** Check business keys, snapshot membership, partition ranges, ledgers, and source–target reconciliation.
- **(6)** You also need valid metadata, complete non-duplicated outputs, and safe restartability.
- **(7)** One independent `StepExecution` per worker partition; at least two `StepExecution` IDs for two partitions in a valid attempt.
- **(8)** No. Shared context is not an atomic counter; merge post-barrier.
- **(9)** Load both copies before releasing a barrier, invoke `repository.update` concurrently, assert one success and one conflict, and reload final version.
- **(10)** Create two distinct `StepExecution` IDs, update contexts through the repository, and reload each by ID.
- **(11)** A new identifying parameter creates a different `JobInstance`, potentially rescanning the snapshot and repeating side effects.
- **(12)** Metadata integrity, business reconciliation, and restart/recovery/ownership.

## 25. Pre-production checklist

- [ ] Verified `BATCH_JOB_EXECUTION`/`BATCH_STEP_EXECUTION`/context schemas match your deployed Spring Batch version.
- [ ] Distinguished execution-row `VERSION` from serialized context tables **lacking their own version**.
- [ ] Integration test uses two independent copies of **the same `StepExecution` ID/version**.
- [ ] Tested that a stale writer is rejected and DB version/counters reload accurately.
- [ ] Tested two distinct `StepExecution` IDs persisting contexts concurrently without cross-contaminating input keys/offsets.
- [ ] Tested shared `ExecutionContext` read-modify-write to expose lost-update risks.
- [ ] Job context is never used as a distributed counter or latch across parallel steps.
- [ ] Uses latches/barriers/timeouts; never tests races with `Thread.sleep`.
- [ ] Uses a real JDBC repository and production-compatible DB/test schema rather than mocks alone.
- [ ] Multi-threaded test methods do not wrap workers in a parent transaction hiding uncommitted fixtures.
- [ ] Never writes directly to `BATCH_*` outside the framework.
- [ ] Tested concurrent launches with identical identifying `JobParameters`.
- [ ] Tested duplicate deliveries and stale owners in remote partitioning.
- [ ] Tested lost replies and replay-safe writers in remote chunking.
- [ ] Tested commits/rollbacks/crashes before and after metadata checkpoints across multiple transaction resources.
- [ ] Immutable snapshots/manifests and stable partition IDs are used for restarts.
- [ ] Writers are idempotent by business key; external effects use ledgers/outboxes/fencing where needed.
- [ ] Tested multi-threaded steps when chunks commit/roll back out of order.
- [ ] Monitored optimistic conflicts, metadata DB locks/pools, chunk latencies, and RTO.
- [ ] Never unconditionally retry optimistic exceptions or increase concurrency when the repository is saturated.
- [ ] Stage-specific outputs merge post-barrier and reconcile keys/versions prior to publication.
- [ ] Runbooks exist for orphaned `STARTED` runs, duplicate owners, and serializer/schema compatibility.

## 26. References

- [Spring Batch 5.2 – Meta-Data Schema](https://docs.spring.io/spring-batch/reference/5.2/schema-appendix.html): `VERSION` columns, execution tables, and context tables.
- [Spring Batch 5.2 – JobRepository Configuration](https://docs.spring.io/spring-batch/reference/5.2/job/configuring-repository.html): JDBC transactions and isolation in execution creation.
- [Spring Batch 5.2 – Common Batch Patterns](https://docs.spring.io/spring-batch/reference/5.2/common-patterns.html): Job vs. Step context and post-step promotion.
- [Spring Batch 5.2 – Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/5.2/scalability.html): multi-threaded steps, parallel steps, and partitioning.
- [Spring Batch 5.2 – Configuring a Step](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing/configuring.html): checkpoints/metadata and chunk transactions.
- [Spring Batch Reference – Domain Language](https://docs.spring.io/spring-batch/reference/domain.html): `JobInstance`, `JobExecution`, `StepExecution`, and `ExecutionContext`.
- [Spring Batch Reference – ItemStream](https://docs.spring.io/spring-batch/reference/readers-and-writers/item-stream.html): `open/update/close` and restart state.
- [Spring Batch Reference – Spring Batch Integration](https://docs.spring.io/spring-batch/reference/spring-batch-integration.html): remote partitioning/chunking.
- [Spring Batch Reference – Testing](https://docs.spring.io/spring-batch/reference/testing.html): integration testing batch workflows.
- [Spring Framework – Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html): transaction boundaries and rollbacks.
- [JUnit 5 User Guide](https://docs.junit.org/5.11.4/user-guide/): test fixtures, assertions, and timeouts.
- [Java 17 – CountDownLatch](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/CountDownLatch.html): synchronizing threads in tests.
- [PostgreSQL – Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html): concurrent `UPDATE`s, row locks, and serializability.
- [PostgreSQL – Monitoring Database Activity](https://www.postgresql.org/docs/current/monitoring-stats.html): session/lock wait diagnostics.
- [PostgreSQL – INSERT / ON CONFLICT](https://www.postgresql.org/docs/current/sql-insert.html): idempotent business ledgers.

## Remember

**Testing concurrent metadata updates must prove that multiple threads or JVMs cannot silently overwrite batch progress or corrupt restart checkpoints.** In Spring Batch JDBC, `VERSION` protects execution rows with optimistic locking; stale writers fail instead of silently overwriting. Yet context serialization, shared mutable objects, business DBs, and middleware each have distinct failure windows: **optimistic locking does not automatically guarantee exactly-once**. Use barriers to reproduce races, test independent `StepExecution` IDs, never write custom SQL to patch `BATCH_*` tables, and always verify **metadata, business output, and recovery capability together**. A concurrency test PASSES only when **persisted state is accurate, ownership is unambiguous, restarts are safe, and zero business effects are missed or duplicated**.
