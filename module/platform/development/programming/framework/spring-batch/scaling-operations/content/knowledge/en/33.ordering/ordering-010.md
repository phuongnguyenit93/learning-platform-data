# Testing Out-of-Order Completion

A Spring Batch job splitting 12 million transactions into eight partitions may dispatch work in order `partition0 → partition1 → ... → partition7` yet receive outcomes in order `partition3 → partition1 → partition7 → ... → partition0`. This is **not automatically a bug**: workers run on separate threads/nodes, data complexity varies, and database locks or broker queues introduce varying latencies. Bugs appear when a system **equates completion order with business order**, miscorrelates responses, overwrites newer state with older results, or publishes incomplete data simply because one worker reported completion.

The **“Testing Out-of-Order Completion”** lesson belongs to the **Ordering** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module. The module explores scaling Spring Batch via multi-threaded steps, parallel steps, partitioning, and distributed models, alongside bottleneck measurement, thread safety, retry/restart, and resource-driven architecture choices. This topic focuses on how to **actively force, observe, and verify** chunks, partitions, and worker steps **completing out of dispatch order**, rather than checking only that a `JobExecution` ends with status `COMPLETED`.

> **Principle:** in parallel processing, **correct data** does not necessarily demand **ordered completion**. Enforce ordering only where the business contract genuinely requires it; everywhere else, tests must **tolerate any valid completion order** while still verifying coverage, idempotency, correlation, and durable outcomes.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **source order, dispatch order, start order, processor order, commit order, reply order, observed completion order, and publication order**.
2. Explain why local partitioning, remote partitioning, remote chunking, and multi-threaded steps can produce **out-of-order completion**.
3. Write **deterministic** tests using `CountDownLatch`/barriers to force worker B to finish before worker A without relying on `Thread.sleep`.
4. Inspect `JobRepository` and `StepExecution` by **partition identity**, rather than inferring from callback list positions.
5. Distinguish a returning writer/processor call from a **successfully committed transaction**.
6. Prove replies arriving out of order still correlate cleanly to `correlationId`, `JobExecutionId`, `StepExecutionId`, and `chunkSequence`.
7. Separate valid **unordered completion** from **missing, duplicate, stale, corrupted, or uncommitted completion**.
8. Test idempotency, retry/restart, late replies, and fencing when an old worker finishes after a new worker.
9. Design **reorder buffers, contiguous watermarks, per-key ordering, and publication barriers** when downstream requires ordered reads.
10. Measure stragglers, head-of-line blocking, and tail latency to know when preserving order is worth the cost.

**Running scenario:** job `dailyLedgerImport` ingests records with `batchKey=ledger-2026-11-26` and ascending `sequenceNo`, split across four ranges. The worker handling `range 2000–2999` has lightweight data and commits before `range 0–999`, which performs heavy reconciliation. We need to verify (a) every transaction is written exactly once, (b) the manager never mistakes range 2's reply for range 0's reply, and (c) if downstream requires sequenced publication, `sequenceNo=2000` must never become visible before `0–1999` is ready per contract.

## 2. “Out of Order” — Which Order?

There are multiple ordering axes not to conflate:

| Order | Example | What the System Can Guarantee |
| --- | --- | --- |
| **Source order** | Record IDs 10, 11, 12 in a file or query | `ORDER BY` / file order within one reader |
| **Partition mapping** | `p0=[0,1000)`, `p1=[1000,2000)` | Stable mapping without overlaps |
| **Dispatch order** | Manager sends p0 before p1 | Send invocation order; does **not** guarantee arrival order |
| **Start order** | Worker p1 starts before p0 | Determined by scheduler/broker |
| **Processor order** | Item 101 finishes processing before 100 | Concurrency, retries, blocking |
| **Commit order** | DB transaction p2 commits before p0 | Transaction scheduler / locks |
| **Reply order** | Response p2 reaches manager before p0 | Network, broker, worker runtime |
| **Observed completion** | Manager records p2 `COMPLETED` before p0 | Metadata and callbacks |
| **Publication order** | Downstream sees p0 then p1 | Only with an explicit publication protocol |

**Never write an assertion `replySequence == dispatchSequence` if the contract does not demand it.** Likewise, `JobExecution.getStepExecutions()` returns a collection of executions; iteration order or log order **is not** a per-partition completion commitment.

## 3. “Completion” Must Have an Explicit Definition

In Spring Batch there are distinct milestones:

~~~text
Worker receives request
  → reader/processor finish
  → writer.write(...) returns
  → chunk transaction COMMITs
  → StepExecution status aggregated/persisted by framework
  → worker emits reply/status
  → manager correlates and records outcome
  → whole batch verified/published
~~~

A worker can commit several chunks then crash before metadata/reply confirmation. A response can reach the manager after timeout even though business output already committed. Therefore:

- **Method completion** does not equal database commit.
- **Chunk commit** does not equal full partition completion.
- **Worker step `COMPLETED`** does not equal full reconciliation of all business effects.
- **Broker ACK / reply publish** does not equal accurate manager correlation.
- **Manager aggregation `COMPLETED`** does not equal downstream observing a published batch.

When saying “testing out-of-order completion”, specify **which completion milestone** is being inverted. Checking two processor callbacks does not prove you tested inverted **transaction commit order**.

## 4. Which Patterns Commonly Exhibit Out-of-Order Completion?

| Spring Batch Pattern | Concurrent Work Unit | Reordering Mechanism | Primary Test Focus |
| --- | --- | --- | --- |
| **Local partitioning** | Multiple worker `StepExecution`s in one JVM | Executor scheduling, range skew, DB locks | Partition identity and `StepExecution` outcomes |
| **Remote partitioning** | Worker steps across JVMs/nodes | Broker queues, node load, DB I/O, retries | Worker statuses, reply correlation, late completion |
| **Remote chunking** | `ChunkRequest`s from manager reader | Worker pools, network, chunk weights, redeliveries | Chunk sequence/correlation, in-flight outcomes |
| **Multi-threaded step** | Multiple chunks inside one `StepExecution` | Thread scheduling and shared components | Reader/writer thread safety, checkpoints/ordering |
| **Parallel steps/flows** | Independent flows | Varying costs and dependencies | Join/flow transitions and output barriers |

**Different focus areas:** remote partitioning dispatches a **worker step/`ExecutionContext`**; remote chunking sends **items inside chunks** while the manager typically owns the reader. A test passing messages through an in-JVM `ExecutorChannel` **does not** prove remote middleware routing/ACK/redelivery works.

## 5. An Example of Valid Out-of-Order Completion

~~~text
Manager dispatch:    P0 ---- P1 ---- P2 ---- P3

Worker P0:           [=======================]  finishes 4th
Worker P1:              [========]               finishes 2nd
Worker P2:                 [===]                  finishes 1st
Worker P3:                    [==========]        finishes 3rd

Completion observed: P2, P1, P3, P0
~~~

If partitions hold **disjoint business keys**, the writer is idempotent, and every partition eventually succeeds, the order `P2,P1,P3,P0` can be completely valid. However, if consumers expect `sequence=0` before `sequence=2000`, a separate **publication/reordering layer** is required.

### Processing Flow Diagram

~~~mermaid
sequenceDiagram
    participant M as Manager
    participant W0 as Worker P0
    participant W1 as Worker P1
    participant W2 as Worker P2
    participant DB as Business DB
    M->>W0: Dispatch P0
    M->>W1: Dispatch P1
    M->>W2: Dispatch P2
    W2->>DB: Commit output P2
    W2-->>M: Reply P2 COMPLETED
    W1->>DB: Commit output P1
    W1-->>M: Reply P1 COMPLETED
    W0->>DB: Commit output P0
    W0-->>M: Reply P0 COMPLETED
    Note over M: Aggregate by partition identity, not reply position
~~~

This is a **logical diagram**; in a given deployment the manager may observe status via `JobRepository` rather than a reply flow exactly like this. Tests must match your real topology.

## 6. Core Invariant: Unordered Success Must Still Yield Exact Data

Given an immutable input snapshot:

1. **Coverage:** every expected business record belongs to one exact partition/range or contractually allowed group.
2. **No overlap:** no record is assigned to two workers outside intentional recovery/retries.
3. **Identity:** every completion carries the exact `jobExecutionId`, `stepExecutionId`, `partitionName`, or `chunkSequence`.
4. **Outcome:** mark `COMPLETED` only when work actually satisfies commit/validation conditions, not merely upon receiving a response.
5. **Idempotency:** retries/redeliveries produce zero duplicate logical effects, even when completions arrive late.
6. **Reconciliation:** output keys/values and filtered/quarantined sets match, not merely `COUNT(*)`.
7. **Stable restart:** partition map and source version stay unchanged within the same `JobInstance` when checkpoint recovery is needed.
8. **Publication:** when business ordering applies, downstream sees results only after passing the proper gate.

**Tests need both happy paths and negative controls.** For example, deliberately break correlation code to index `pending[0]` instead of request ID: tests must catch P2's reply being misattributed to P0. If tests stay green, assertions are too weak to protect correctness.

## 7. Data Fixture Enabling Independent Verification

A minimal PostgreSQL fixture:

~~~sql
CREATE TABLE staged_ledger (
    batch_key      VARCHAR(120) NOT NULL,
    sequence_no    BIGINT NOT NULL,
    tenant_id      VARCHAR(100) NOT NULL,
    amount         NUMERIC(18,2) NOT NULL,
    PRIMARY KEY (batch_key, sequence_no)
);

CREATE TABLE ledger_output (
    batch_key      VARCHAR(120) NOT NULL,
    sequence_no    BIGINT NOT NULL,
    tenant_id      VARCHAR(100) NOT NULL,
    net_amount     NUMERIC(18,2) NOT NULL,
    source_hash    VARCHAR(128) NOT NULL,
    PRIMARY KEY (batch_key, sequence_no)
);

CREATE INDEX idx_ledger_source_range
    ON staged_ledger(batch_key, sequence_no);
~~~

Seed 4,000 records with `sequence_no` in `[0,4000)`, divided into four half-open ranges `[0,1000)`, `[1000,2000)`, `[2000,3000)`, and `[3000,4000)`. Add sub-fixtures for:

- **Sparse IDs:** 1, 5, 100, 2001, 3999 to verify readers handle `endExclusive` accurately.
- **Two tenants/batches:** identical IDs with different `batchKey`s to verify isolation.
- **One very slow partition:** inject a failpoint rather than random delays.
- **Zero/one item:** verify empty/degenerate partitions never hang the barrier.
- **Intentional duplicate delivery:** re-run the same logical request; business keys remain accurate.
- **Value mismatch:** same ID with differing `netAmount`/`sourceHash`; writer must catch conflicts.

**Sources must stay immutable across a benchmark/restart.** If staging changes after the manager fixes the partition map, tests can see phantom gaps/overlaps or timing-dependent mutations.

## 8. Test Pyramid: What to Test at Which Layer?

| Layer | Goal | Tools / Methods |
| --- | --- | --- |
| **Unit** | Pure ordering aggregators, contiguous gates, correlation maps | JUnit 5, synthetic completion events |
| **Concurrency component** | Prove P1 finishes before P0 deterministically | `ExecutorService`, `CountDownLatch` |
| **Spring Batch integration** | Worker `StepExecution`s + DB commits + partition metadata | `@SpringBatchTest`, `JobLauncherTestUtils`, PostgreSQL |
| **Broker integration** | Out-of-order replies, redeliveries, late messages | Two JVMs, RabbitMQ/JMS/Kafka matching topology |
| **Crash/restart** | Partial commits, stale owners, new `JobExecution` | Kill child JVM/process, durable DB/`JobRepository` |
| **Load/performance** | Stragglers, buffers, head-of-line blocking | p95/p99 stats, queue age, throughput |

**Not every test needs a broker/cluster**, yet never use a fake in-memory channel to claim broker guarantees. If testing a pure correlation function, synthetic events suffice; if testing reply routing, use real transport and consumer topology.

## 9. Deliberately Inducing Reordering With `CountDownLatch`

**Never use** `Thread.sleep(1000)` expecting P0 to finish slower than P1. Schedulers, CI runners, GC, and databases can flip timings. Use two latches:

~~~java
final class OutOfOrderGate {
    private final CountDownLatch slowStarted = new CountDownLatch(1);
    private final CountDownLatch releaseSlow = new CountDownLatch(1);

    void beforeSlowCompletes() throws InterruptedException {
        slowStarted.countDown();
        if (!releaseSlow.await(10, TimeUnit.SECONDS)) {
            throw new IllegalStateException("Slow worker gate timed out");
        }
    }

    void awaitSlowStarted() throws InterruptedException {
        if (!slowStarted.await(10, TimeUnit.SECONDS)) {
            throw new IllegalStateException("Slow worker did not start");
        }
    }

    void release() {
        releaseSlow.countDown();
    }
}
~~~

When the slow worker reaches the failpoint, it signals start and blocks. The test runner waits for that signal, lets the fast worker finish, verifies **actual fast completion**, and only then releases the slow worker. Thus the test **actively enforces the order** rather than hoping for lucky timing.

**Include timeouts and `finally` blocks:** if the fast worker errors or an assertion fails mid-test, release the slow worker and shut down the executor so CI never hangs. Place the failpoint at **the exact milestone under test**: blocking before `processor.process` proves processor/worker completion order, **not automatically commit order**.

## 10. JUnit 5 Example: P1 Completes Before P0

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.util.List;
import java.util.Queue;
import java.util.concurrent.*;

class OutOfOrderCompletionTest {

    @Test
    void fastPartitionCompletesBeforeEarlierDispatchedPartition()
            throws Exception {

        OutOfOrderGate gate = new OutOfOrderGate();
        ExecutorService pool = Executors.newFixedThreadPool(2);
        Queue<String> completionOrder = new ConcurrentLinkedQueue<>();

        try {
            Future<String> slow = pool.submit(() -> {
                gate.beforeSlowCompletes();
                completionOrder.add("partition0");
                return "partition0";
            });

            gate.awaitSlowStarted();

            Future<String> fast = pool.submit(() -> {
                completionOrder.add("partition1");
                return "partition1";
            });

            // Fast must finish while slow is still blocked.
            assertEquals("partition1", fast.get(10, TimeUnit.SECONDS));
            assertFalse(slow.isDone());

            gate.release();
            assertEquals("partition0", slow.get(10, TimeUnit.SECONDS));

            assertEquals(List.of("partition1", "partition0"),
                    List.copyOf(completionOrder));
        } finally {
            gate.release();
            pool.shutdownNow();
        }
    }
}
~~~

This is a **concurrency component test**, without Spring Batch, DB, or middleware. It proves **completion callbacks can invert dispatch order** and tests can force that reliably. Later sections upgrade this to real worker `StepExecution`s and transaction/broker outcomes.

**Reading the test accurately:** `completionOrder.add` records when task code reached its “completed” point. To prove **the database committed**, never record the event inside `ItemWriter.write`; measure in a post-commit hook or query from another transaction after commit.

## 11. Separating Completion Order From Identity and Payload

Suppose a manager receives responses `P2,P0,P1` while expected partitions are `{P0,P1,P2}`. **Proper assertions:**

~~~text
Observed completion order:  P2 → P0 → P1
Expected partition set:     {P0,P1,P2}

PASS when:
  each expected partition has exactly one valid final logical outcome,
  each outcome carries the exact partition + execution identity,
  zero extra/missing completions exist,
  all business effects are verified accurate.
~~~

Wrong:

~~~java
assertEquals(List.of("P0", "P1", "P2"), receivedReplyNames);
~~~

If the system **has no reply-order requirement**, this assertion causes false failures. Conversely, merely asserting `assertEquals(3, receivedReplyNames.size())` misses `P1` appearing twice and `P2` disappearing.

Proper tests compare **identity sets**, verifying **multiplicity and state**:

~~~java
List<String> received = List.of("P2", "P0", "P1");
Set<String> expected = Set.of("P0", "P1", "P2");

assertEquals(expected, new HashSet<>(received));
assertEquals(expected.size(), received.size());
~~~

Still, **checking size/set alone does not verify payload**: if reply `P2` carried `P0`'s payload due to a serialization/correlation bug, the name list still looks fine. Assert `StepExecutionId`, source range/checksum, and exact business output per partition.

## 12. Completion Collectors Must Never Depend on Arrival Position

Application-layer aggregator model (not internal Spring Batch APIs):

~~~java
record PartitionOutcome(
        long jobExecutionId,
        long stepExecutionId,
        String partitionName,
        String status,
        String sourceVersion) {}

final class PartitionOutcomeCollector {
    private final ConcurrentMap<Long, PartitionOutcome> outcomes =
            new ConcurrentHashMap<>();

    void accept(PartitionOutcome incoming) {
        PartitionOutcome previous = outcomes.putIfAbsent(
                incoming.stepExecutionId(), incoming);

        if (previous != null && !previous.equals(incoming)) {
            throw new IllegalStateException(
                    "Conflicting completion for StepExecution "
                            + incoming.stepExecutionId());
        }
    }

    Map<Long, PartitionOutcome> snapshot() {
        return Map.copyOf(outcomes);
    }
}
~~~

**Meaning:** first arrival records by `stepExecutionId`, duplicate replies **with identical content** are accepted idempotently, and same ID with differing payloads throws a conflict. Never use `List.add` and match the i-th reply to the i-th dispatch.

**Important limitations:**

- `ConcurrentHashMap` is **in-memory**; it does not survive a manager JVM crash. Production relies on `JobRepository`, a durable request ledger, or an appropriate reply protocol.
- `stepExecutionId` suffices only within its job/repository namespace; across multiple `JobRepository` instances or tenants, composite keys must include the full namespace.
- On restart, a new worker `StepExecution` gets a new ID; **logical `partitionName`** stays the same, so never merge outcomes across attempts with an overly naive map key.
- `status="COMPLETED"` is reply payload metadata, **not proof of DB commit or `JobRepository` status** if replies are untrusted.

## 13. Using Half-Open Ranges to Eliminate Overlap

In local/remote partitioning, one bug can masquerade as out-of-order behavior: two workers reading the same boundary record. Every partition should own a stable half-open range:

~~~text
P0: [0, 1000)
P1: [1000, 2000)
P2: [2000, 3000)
P3: [3000, 4000)
~~~

Reader SQL:

~~~sql
SELECT batch_key, sequence_no, tenant_id, amount
FROM staged_ledger
WHERE batch_key = :batchKey
  AND sequence_no >= :startInclusive
  AND sequence_no <  :endExclusive
ORDER BY sequence_no;
~~~

`ORDER BY` ensures read order **within this query**, not commit, reply, or publish order across workers. `BETWEEN start AND endExclusive` is usually wrong because `BETWEEN` is inclusive on both ends.

**Partition-map unit tests** must prove:

1. Every range has `start < end` unless an explicit empty-work policy applies.
2. `end(P0)=start(P1)` and likewise for all adjacent ranges.
3. The union of ranges equals the snapshot's expected domain.
4. No record appears in two partitions on a non-retry happy path.
5. Partition names and bounds stay unchanged across restarts of the same `JobInstance`.

That way an **inverted completion order** test is never polluted by **partition overlap** bugs.

## 14. `@StepScope` Isolates Reader State, Not Completion Order

Each worker step receives its own `ExecutionContext`:

~~~java
@Bean
@StepScope
JdbcCursorItemReader<LedgerInput> partitionReader(
        DataSource dataSource,
        @Value("#{stepExecutionContext['batchKey']}") String batchKey,
        @Value("#{stepExecutionContext['startInclusive']}") Long start,
        @Value("#{stepExecutionContext['endExclusive']}") Long end) {

    return new JdbcCursorItemReaderBuilder<LedgerInput>()
            .name("ledgerPartitionReader")
            .dataSource(dataSource)
            .sql("""
                SELECT batch_key, sequence_no, tenant_id, amount
                FROM staged_ledger
                WHERE batch_key = ?
                  AND sequence_no >= ?
                  AND sequence_no < ?
                ORDER BY sequence_no
                """)
            .preparedStatementSetter(ps -> {
                ps.setString(1, batchKey);
                ps.setLong(2, start);
                ps.setLong(3, end);
            })
            .rowMapper((rs, index) -> new LedgerInput(
                    rs.getString("batch_key"),
                    rs.getLong("sequence_no"),
                    rs.getString("tenant_id"),
                    rs.getBigDecimal("amount")))
            .saveState(true)
            .build();
}
~~~

`LedgerInput` is an application record/domain class. This is a Spring Batch 5.x / Java 17+ skeleton needing DataSource config, imports, test schema, and bean wiring. `@StepScope` gives each `StepExecution` separate reader state, yet **does not synchronize when workers finish**. Singleton processors/writers with mutable fields can still race.

**Never change source version or partition boundaries** while restarting a `JobInstance`. Position-accurate checkpoints reading a mutated source produce corrupt data even when every completion span has the right identity.

## 15. `TaskExecutorPartitionHandler` and Execution Order

Local partitioning configuration example (Spring Batch 5.x):

~~~java
@Bean
ThreadPoolTaskExecutor workerExecutor() {
    ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
    executor.setCorePoolSize(4);
    executor.setMaxPoolSize(4);
    executor.setQueueCapacity(8);
    executor.setThreadNamePrefix("partition-");
    executor.initialize();
    return executor;
}

@Bean
TaskExecutorPartitionHandler localHandler(
        @Qualifier("workerStep") Step workerStep,
        @Qualifier("workerExecutor") TaskExecutor executor) {
    TaskExecutorPartitionHandler handler =
            new TaskExecutorPartitionHandler();
    handler.setStep(workerStep);
    handler.setTaskExecutor(executor);
    handler.setGridSize(4);
    return handler;
}

@Bean
Step managerStep(
        JobRepository repository,
        Partitioner ledgerPartitioner,
        TaskExecutorPartitionHandler localHandler) {
    return new StepBuilder("managerStep", repository)
            .partitioner("workerStep", ledgerPartitioner)
            .partitionHandler(localHandler)
            .build();
}
~~~

`gridSize(4)` **does not promise** exactly four active threads or partitions starting/finishing in map insertion order. Executor queues, the partitioner, DB pools, and workload decide actual execution. Tests must run **at least two workers concurrently**; if the pool accidentally has one thread, an out-of-order test forcing P1 before P0 will fail/time out rather than passing falsely.

**Never add `.taskExecutor(...)` to the worker chunk step** when testing pure local partitioning unless intentionally testing two concurrency layers. Doing so complicates reader/`ItemStream` thread safety and commit order.

## 16. Hooking Tests Into Worker `StepExecution`s

To run a real Spring Batch test, attach a listener **enabled only in the test profile** with partition-specific gates:

~~~java
final class PartitionCompletionGate implements StepExecutionListener {
    private final CountDownLatch slowStarted = new CountDownLatch(1);
    private final CountDownLatch releaseSlow = new CountDownLatch(1);
    private final CountDownLatch fastReachedAfterStep = new CountDownLatch(1);
    private final Queue<String> afterStepOrder =
            new ConcurrentLinkedQueue<>();

    @Override
    public void beforeStep(StepExecution step) {
        if (step.getStepName().endsWith(":partition0")) {
            slowStarted.countDown();
            awaitOrFail(releaseSlow, "slow worker release");
        }
    }

    @Override
    public ExitStatus afterStep(StepExecution step) {
        String name = step.getStepName();
        afterStepOrder.add(name);
        if (name.endsWith(":partition1")) {
            fastReachedAfterStep.countDown();
        }
        return step.getExitStatus();
    }

    void waitForSlow() { awaitOrFail(slowStarted, "slow start"); }
    void waitForFastAfterStep() {
        awaitOrFail(fastReachedAfterStep, "fast afterStep");
    }
    void release() { releaseSlow.countDown(); }
    List<String> order() { return List.copyOf(afterStepOrder); }

    private static void awaitOrFail(
            CountDownLatch latch, String milestone) {
        try {
            if (!latch.await(15, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Timeout: " + milestone);
            }
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException("Interrupted: " + milestone, e);
        }
    }
}
~~~

**Semantics warning:** `afterStep` tells you **the listener ran** after worker step logic; it does **not necessarily** mean `StepExecution` metadata has persisted or all external DB transactions committed. Use `afterStepOrder` only to assert **callback order**. Once `JobExecution` finishes, tests must also query `JobRepository` and the business DB.

Gates are single-use per **test run**; instantiate a fresh listener/probe or reset test contexts between tests so latches never carry over from prior tests.

## 17. `@SpringBatchTest`: Forcing Worker `StepExecution`s Out of Order

An integration-test skeleton:

~~~java
@SpringBatchTest
@SpringBootTest
class LocalPartitionCompletionIntegrationTest {
    @Autowired JobLauncherTestUtils jobs;
    @Autowired PartitionCompletionGate gate;
    @Autowired JdbcTemplate jdbc;

    @Test
    void laterPartitionCanFinishFirstButJobRemainsCorrect()
            throws Exception {
        String batchKey = "ordering-it-001";
        seedImmutableLedger(batchKey, 4000);

        JobParameters params = new JobParametersBuilder()
                .addString("batchKey", batchKey)
                .addLong("sourceVersion", 1L)
                .toJobParameters();

        ExecutorService launcher = Executors.newSingleThreadExecutor();
        try {
            Future<JobExecution> job = launcher.submit(
                    () -> jobs.launchJob(params));

            gate.waitForSlow();
            gate.waitForFastAfterStep();
            assertFalse(job.isDone());
            gate.release();

            JobExecution execution = job.get(60, TimeUnit.SECONDS);
            assertEquals(BatchStatus.COMPLETED, execution.getStatus());
            assertTrue(gate.order().indexOf("workerStep:partition1")
                    < gate.order().indexOf("workerStep:partition0"));
            assertExpectedWorkerStepStates(execution);
            assertExactLedgerKeysAndValues(batchKey, jdbc);
        } finally {
            gate.release();
            launcher.shutdownNow();
        }
    }
}
~~~

`seedImmutableLedger`, `assertExpectedWorkerStepStates`, and `assertExactLedgerKeysAndValues` are **application test helpers you write**. Test config must attach `PartitionCompletionGate` to the **worker Step**, use a `TaskExecutor` with at least two active workers, have the partitioner emit non-empty ranges, and inject the right `Job` bean into `JobLauncherTestUtils` if multiple jobs exist. Your `JobLauncher` test setup must let the test thread wait for `JobExecution` return per launcher semantics; with an asynchronous `TaskExecutorJobLauncher`, poll final status in `JobRepository` instead of assuming `launchJob` returns post-completion.

**Never use `assertFalse(job.isDone())` alone as proof of concurrency**; `gate.waitForFastAfterStep()` firing while P0 stays blocked is what proves **another worker overtook the blocked one**.

## 18. Verifying Worker `StepExecution`s by ID, Not Collection Order

After the job:

~~~java
Map<String, StepExecution> byStepName = execution
        .getStepExecutions()
        .stream()
        .filter(s -> s.getStepName().startsWith("workerStep:"))
        .collect(Collectors.toMap(
                StepExecution::getStepName,
                Function.identity()));

assertEquals(Set.of(
        "workerStep:partition0",
        "workerStep:partition1",
        "workerStep:partition2",
        "workerStep:partition3"), byStepName.keySet());

assertTrue(byStepName.values().stream()
        .allMatch(s -> s.getStatus() == BatchStatus.COMPLETED));
~~~

Across **restarts**, the same logical partition name can have **multiple `StepExecution`s across distinct `JobExecution`s**; filter to a specific execution or group by `JobExecutionId + StepExecutionId`. On a single happy-path `JobExecution`, mapping by name detects missing/duplicate partitions; in forensic job history, keep all attempts.

**Never treat `execution.getStepExecutions().iterator()` order as proof of temporal order.** Repository collection order is not a completion ordering contract.

## 19. Commit Order Must Be Measured Post-Transaction, Not Post-Writer-Callback

In a chunk-oriented step, `ItemWriter.write` executes inside a transaction. If a test does:

~~~java
void write(Chunk<? extends Output> items) {
    delegate.write(items);
    completionOrder.add("committed"); // WRONG: commit is not guaranteed yet
}
~~~

An exception can occur after the writer returns and roll back the transaction. That event is only **writer-invoked**, not **commit-verified**.

With Spring-managed transactions, instrument outcomes like this:

~~~java
void registerCommitProbe(String partition,
                         Queue<String> committedPartitions) {
    if (!TransactionSynchronizationManager.isSynchronizationActive()) {
        throw new IllegalStateException("No active synchronization");
    }
    TransactionSynchronizationManager.registerSynchronization(
            new TransactionSynchronization() {
                @Override
                public void afterCommit() {
                    committedPartitions.add(partition);
                }
            });
}
~~~

**Constraint:** this callback tells you only that the transaction manager reported commit **on the managed resource**. It does not mean a remote broker ACKed or external side effects committed too. If `JobRepository` uses a separate DB, the business DB callback does not simultaneously confirm the metadata DB. Tests should **query outputs from another connection/transaction** after the callback to verify committed rows, and check `JobRepository` once the framework completes.

**Distinguish in assertions:**

- `afterStepOrder`: when `afterStep` callbacks ran.
- `chunkCommitEvents`: observed business transaction commits.
- `replyReceivedOrder`: order the manager received replies.
- `publishedSequenceOrder`: order downstream is permitted to observe data.

These can all differ and **still be valid** when data contracts are protected.

## 20. Concurrency Does Not Mean Arbitrary Commit Order Is Always Safe

For **independent upserts by business key** `(batch_key,sequence_no)`, P2 committing before P0 does not corrupt output keys or values. However, **history-dependent effects** may not commute:

~~~text
Event E1: account.balance = 100
Event E2: account.balance = account.balance + 20
Event E3: account.balance = account.balance * 2

E1 → E2 → E3  => 240
E1 → E3 → E2  => 220
~~~

If workers finish out of order and apply operations as independent transactions, results break. Unique `eventId`s alone are insufficient; you need **per-account serialization, sequence gates, optimistic version checks, or ordered folds**.

**Comparing two classes of problems:**

| Business Characteristic | Out-of-Order Commit Allowed? | Solution |
| --- | --- | --- |
| Independent record inserts by unique key | Usually yes | Idempotency + set/value reconciliation |
| Commutative summation with operation ledger | Possible if arithmetic/rounding and dedup hold | Ledger + atomic reduce |
| “Latest status” updates by event version | Only if stale versions are rejected | Compare-and-set version |
| Debit/credit processing on account history | Never freely | Per-key ordered processing / ledger |
| Exporting a report in mandatory sequence | Completion can skew; publication must be ordered | Reorder buffer / contiguous watermark |
| Scanning CSV and appending to one shared file | Unsafe without protocol | Per-partition files + sequenced merge |

Always **determine whether transformations commute** before choosing an ordering strategy, rather than slapping a global mutex onto every out-of-order commit and losing scalability.

## 21. Remote Chunking: Dispatch C1 First Yet Receive C2 First

In **remote chunking**, the manager owns the reader and sends `ChunkRequest`s to workers via middleware. Requests can reach different workers, or one worker can stall:

~~~mermaid
sequenceDiagram
    participant M as Manager Reader
    participant Q as Broker
    participant A as Worker A
    participant B as Worker B
    M->>Q: C1 seq=1
    M->>Q: C2 seq=2
    Q->>A: C1
    Q->>B: C2
    B-->>M: Reply C2 COMMITTED/processed
    Note over M: C1 stays pending; never assign C2's reply to C1
    A-->>M: Reply C1 COMMITTED/processed
    Note over M: Pass barrier only after both logical outcomes arrive
~~~

**What tests must verify:**

1. Requests C1 and C2 carry **independent identities**; sequences tie to `JobExecution`/`StepExecution` or an appropriate batch namespace.
2. Manager receives C2 first yet transitions **only C2** to completed; C1 stays pending.
3. Never treat C2 as the batch's “last chunk” while C1 lacks a valid outcome.
4. If C2's reply duplicates, record **one logical completion**, yet flag conflicts if contents differ.
5. If C1 rolls back, the manager handles failure/retry per policy rather than letting C2 mask status.
6. After retries, writers guarantee accurate business effects even when the same `ChunkRequest` is redelivered.

**Never force the manager to dispatch the next chunk only after the previous reply returns when business rules do not require order.** That serializes the pipeline and forfeits remote chunking gains. Instead, use **bounded in-flight budgets and per-request correlation**.

## 22. Correlation Keys Must Carry More Than `chunkSequence`

An application protocol may use envelopes:

~~~java
record ReplyKey(
        String repositoryNamespace,
        long jobExecutionId,
        long stepExecutionId,
        long chunkSequence) {}

record ChunkResult(
        ReplyKey key,
        String requestCorrelationId,
        String outcome,
        String payloadHash) {}
~~~

These types are **illustrative application classes**, not Spring Batch `ChunkRequest`/`ChunkResponse` constructor signatures. Pull available metadata and header mappings from **your running Spring Batch / Spring Integration version**.

**Common pitfall:** two executions both have `chunkSequence=17`, one from `JobExecution 845` and one from `846`. If the registry keys solely by sequence, a late reply from the old execution can falsely mark the new execution's chunk done. Similarly, redeliveries carry the same logical request on a different delivery attempt.

### Correlation Rules

- Match replies to **the exact active request**, never by dispatch list index.
- Verify job/step execution identity and source snapshot version.
- Track `pending/committed/failed/unknown` states per protocol.
- For duplicate replies with **same ID and same outcome**, handle idempotently.
- For same ID with **differing outcome/payload hash**, alert/reconcile; never allow last-write-wins.
- For replies belonging to expired executions, log `stale_reply` and reconcile committed side effects rather than attaching to the current execution.

## 23. Unit Testing Out-of-Order Synthetic Replies

A minimal fake correlation registry suffices to test ordering logic in isolation:

~~~java
final class ChunkReplyRegistry {
    private final ConcurrentMap<ReplyKey, ChunkResult> results =
            new ConcurrentHashMap<>();
    private final Set<ReplyKey> expected;

    ChunkReplyRegistry(Set<ReplyKey> expected) {
        this.expected = Set.copyOf(expected);
    }

    void onReply(ChunkResult reply) {
        if (!expected.contains(reply.key())) {
            throw new IllegalArgumentException(
                    "Unknown or stale reply: " + reply.key());
        }
        ChunkResult previous =
                results.putIfAbsent(reply.key(), reply);
        if (previous != null && !previous.equals(reply)) {
            throw new IllegalStateException("Conflicting duplicate reply");
        }
    }

    boolean allHaveOutcomes() {
        return results.keySet().containsAll(expected);
    }

    Map<ReplyKey, ChunkResult> snapshot() {
        return Map.copyOf(results);
    }
}
~~~

Test:

~~~java
@Test
void acceptsOutOfOrderRepliesWithoutMixingRequests() {
    ReplyKey c1 = new ReplyKey("repo-A", 845L, 880L, 1L);
    ReplyKey c2 = new ReplyKey("repo-A", 845L, 880L, 2L);
    ChunkReplyRegistry registry =
            new ChunkReplyRegistry(Set.of(c1, c2));

    ChunkResult second =
            new ChunkResult(c2, "request-C2", "COMPLETED", "hash-2");
    ChunkResult first =
            new ChunkResult(c1, "request-C1", "COMPLETED", "hash-1");

    registry.onReply(second);
    assertFalse(registry.allHaveOutcomes());
    assertEquals(second, registry.snapshot().get(c2));
    assertFalse(registry.snapshot().containsKey(c1));

    registry.onReply(first);
    registry.onReply(second); // Same duplicate is harmless.
    assertTrue(registry.allHaveOutcomes());
    assertEquals(first, registry.snapshot().get(c1));
    assertEquals(2, registry.snapshot().size());
}
~~~

**Limit:** `allHaveOutcomes()` only states one result arrived per expected key, **not automatically distinguishing whether every outcome succeeded**. Production must inspect statuses, `StepExecution`s, and business reconciliation before aggregating success. This registry is also **in-memory**, unsuitable as a durable pending ledger across manager crashes.

## 24. Why Do ACK and Reply Not Equal Completed Transaction?

~~~text
T1 Worker receives C1
T2 Worker processes items
T3 DB commit succeeds
T4 Worker sends ChunkResponse
T5 Broker ACKs request / reply transport confirms
T6 Manager receives reply and correlates
~~~

Depending on container/broker, ACKs can occur before/after replies or get lost; these milestones **do not share one ACID transaction** by default.

Scenario:

~~~text
Worker B commits C2 at T3.
B crashes before sending response at T4.
Broker redelivers C2 to Worker C.
C reprocesses, yet idempotent writer creates no second effect.
Manager eventually receives a valid outcome.
~~~

Traces may show two attempts, while business output records **one logical operation**. **Never treat reply counts, ACK counts, or writer call counts as newly committed item counts.**

**Mandatory test:** inject a crash **after commit but before reply**, then query the DB and verify broker redelivery/correlation. Using a fake `ItemWriter` that returns without proving a real DB commit leaves that failure window untested.

## 25. Remote Partitioning: Worker Step P2 Finishes Before P0

In remote partitioning, the manager dispatches `StepExecutionRequest`s and each worker usually creates its own reader from `ExecutionContext`. Some deployments use explicit replies, while others poll `JobRepository`; **in common**, worker `StepExecution`s carry distinct identities and outcomes.

**Test scenario:**

~~~text
Manager JobExecution 845 dispatches P0, P1, P2.
Worker A stalls on P0 due to DB lock or injected gate.
Worker B finishes P2 and persists StepExecution COMPLETED.
Worker C finishes P1.
Worker A finally finishes P0.
Manager aggregates all by StepExecution identity.
~~~

**Assertion:** P2 reaching `COMPLETED` before P0 **never** causes the manager to mark `P0 COMPLETED`; P2's `StepExecution` holds its own range/key/response. Once all worker outcomes are valid, the manager reaches `COMPLETED` and downstream publishes per batch barrier if needed.

### Never Assume Remote Partitioning Replies Always Share One Shape

`TaskExecutorPartitionHandler` runs inside one JVM; remote partitioning via Spring Batch Integration can use gateways/handlers, brokers, and shared repositories. **How the manager learns a worker finished** depends on your exact remote partitioning configuration. Tests must inspect **the real milestone your framework uses** rather than inventing a reply contract absent from deployment.

## 26. Late Reply After Restart: Same Partition, Different Execution

~~~mermaid
sequenceDiagram
    participant M1 as Manager JobExecution 845
    participant A as Worker A StepExecution 884
    participant M2 as Manager JobExecution 846
    participant B as Worker B StepExecution 901
    M1->>A: P0, old execution
    Note over A: Paused / slow reply
    M2->>B: P0, restart execution
    B-->>M2: P0 COMPLETED (current execution)
    A-->>M2: P0 reply old execution 884
    Note over M2: Reject stale reply / reconcile old business side effects
~~~

**Never rely solely on `partitionName=P0` to accept replies after restart.** For the same logical partition, worker `StepExecution` IDs and `JobExecution` IDs differ; an old reply can arrive after the new manager starts. Required actions:

- Identify `jobInstanceId/jobExecutionId/stepExecutionId` and request attempt.
- Record completions only for **the active execution or durable outcomes valid under restart policy**.
- Never let a stale result overwrite a newer `FAILED/RETRYING/COMPLETED`.
- If the old worker already committed business effects, rely on **idempotency, fencing, or reconciliation**; “dropping an old reply” does not roll back its side effects.
- Never treat a lease timeout as proof the old worker is dead; a worker can wake up after a GC pause or network partition.

## 27. Out-of-Order Completion and Per-Key Ordering

**Global** ordering is often expensive. Many domains require only **per-key ordering**, e.g., each `accountId` applies events by `accountSequence` while independent accounts run concurrently.

~~~text
Account A: A1 -> A2 -> A3   (must keep A's order)
Account B: B1 -> B2 -> B3   (must keep B's order)

Valid sequences:
  A1, B1, B2, A2, A3, B3

Invalid:
  A2 before A1 on A's business sink.
~~~

Approaches:

1. **Partition by business key:** each key belongs to one guaranteed serial worker/stream.
2. **Optimistic version gate:** update `WHERE current_version = event_version - 1`.
3. **Reorder per key:** buffer future events in a bounded buffer until missing earlier sequences arrive.
4. **Event-sourced ledger/fold:** store immutable events and rebuild ordered views per key.

**Never use random UUIDs, broker offsets from different topic-partitions, or worker completion timestamps as business ordering.** Sequences must be defined by an authoritative producer/source under contract.

## 28. SQL Optimistic Sequencing for One Aggregate

Suppose the account state table tracks version:

~~~sql
CREATE TABLE account_state (
    account_id    VARCHAR(100) PRIMARY KEY,
    version_no    BIGINT NOT NULL,
    balance       NUMERIC(18, 2) NOT NULL
);

-- Event has sequence :eventVersion and delta;
-- apply only when matching the exact next version.
UPDATE account_state
SET version_no = :eventVersion,
    balance = balance + :delta
WHERE account_id = :accountId
  AND version_no = :eventVersion - 1;
~~~

Check **affected row count**:

- **1 row:** the exact next-version event applied in that transaction.
- **0 rows with state version lower than expected:** event arrived early; keep pending / retry with bounds.
- **0 rows with state version equal to or higher than event:** duplicate or stale; verify ledger/payload before skipping.
- **0 rows because account does not exist:** needs an initialization/creation policy rather than blaming ordering.

**Never use `ON CONFLICT DO NOTHING` alone on the ledger while skipping value checks.** Same event ID with a different delta is a data conflict requiring failure/alerting. Record the operation ledger and business state **in the same transaction** to prevent replays from double-applying.

### Out-of-Order Test for an Account

~~~text
Initial account.version=0, balance=100
Submit event(version=2, delta=20) before event(version=1, delta=10)

Event v2 UPDATE affected 0 -> pending (do not mark success)
Event v1 UPDATE affected 1 -> balance=110, version=1
Retry v2 UPDATE affected 1 -> balance=130, version=2
Duplicate v1 must NOT apply -> balance stays 130
~~~

This is a **business-sink sequencing strategy**, distinct from forcing all workers to finish in order; workers can still process/precompute in parallel while **dependent effect commits** are controlled.

## 29. When Downstream Requires Ordered Visibility, Use a Reorder Buffer

If work executes concurrently yet downstream must read in sequence, separate two concepts:

~~~text
Workers:
  C2 finished, C0 pending, C1 finished

Staging:
  completed = {C1, C2}
  not-yet-completed = {C0}

Publication:
  do not publish C1/C2 if contract requires contiguous prefix C0..Cn
  C0 finished -> publish C0, C1, C2 in logical order
~~~

An **in-memory reorder buffer** works well as a unit-test model, while production needs:

- Bounded memory/disk quotas because one stalled head chunk can hold back millions of later chunks.
- Durable status/payload references so restarts never lose finished items.
- Deduplication and conflict checks when replies arrive multiple times.
- Timeouts/recovery when a chunk is permanently missing.
- Fencing so stale workers cannot publish stale data.
- Atomic updates to the publication cursor/pointer where downstream actually reads.

**Never assume “putting results into a `TreeMap` solves ordering”:** if a publisher writes a file/event/DB before checkpointing or crashes between publish and cursor update, idempotent publish/reconciliation is mandatory.

## 30. Java Reorder Buffer With Duplicate Checks

Pure in-memory model for unit tests:

~~~java
record VerifiedResult(long sequenceNo, String payloadHash) {}

final class ContiguousReorderBuffer {
    private long nextExpected;
    private final NavigableMap<Long, VerifiedResult> pending =
            new TreeMap<>();
    private final Map<Long, String> seenHashes = new HashMap<>();

    ContiguousReorderBuffer(long firstSequence) {
        nextExpected = firstSequence;
    }

    synchronized List<VerifiedResult> accept(VerifiedResult result) {
        String previous = seenHashes.putIfAbsent(
                result.sequenceNo(), result.payloadHash());
        if (previous != null && !previous.equals(result.payloadHash())) {
            throw new IllegalStateException("Conflicting duplicate");
        }
        if (result.sequenceNo() < nextExpected) {
            return List.of(); // Already released in this test run.
        }

        pending.putIfAbsent(result.sequenceNo(), result);
        List<VerifiedResult> ready = new ArrayList<>();
        VerifiedResult candidate;
        while ((candidate = pending.remove(nextExpected)) != null) {
            ready.add(candidate);
            nextExpected++;
        }
        return List.copyOf(ready);
    }

    synchronized long nextExpected() {
        return nextExpected;
    }
}
~~~

Test:

~~~java
@Test
void onlyContiguousResultsBecomeVisible() {
    var buffer = new ContiguousReorderBuffer(0);

    assertTrue(buffer.accept(new VerifiedResult(2, "h2")).isEmpty());
    assertTrue(buffer.accept(new VerifiedResult(1, "h1")).isEmpty());
    assertEquals(0, buffer.nextExpected());

    assertEquals(List.of(
            new VerifiedResult(0, "h0"),
            new VerifiedResult(1, "h1"),
            new VerifiedResult(2, "h2")),
            buffer.accept(new VerifiedResult(0, "h0")));
    assertEquals(3, buffer.nextExpected());

    assertTrue(buffer.accept(new VerifiedResult(1, "h1")).isEmpty());
    assertThrows(IllegalStateException.class,
            () -> buffer.accept(new VerifiedResult(2, "DIFFERENT")));
}
~~~

**Limitations:** this stores all `seenHashes` and `pending` entries in RAM, growing unboundedly on large streams; `nextExpected++` needs overflow guards near `Long.MAX_VALUE`. It **does not perform DB/file/broker publication**, returning only records **eligible** to publish. Production must maintain durable ledgers/pointers and publish with transactions/CAS/idempotency.

## 31. Durable Publication Cursor Instead of Unbounded RAM Buffers

For jobs with millions of records/chunks, a better approach stores outcomes in a **staging table** and publishes via a **contiguous cursor**:

~~~sql
CREATE TABLE verified_segment (
    batch_key      VARCHAR(120) NOT NULL,
    start_seq      BIGINT NOT NULL,
    end_exclusive  BIGINT NOT NULL,
    payload_hash   VARCHAR(128) NOT NULL,
    status         VARCHAR(20) NOT NULL
                   CHECK (status IN ('STAGED','VALIDATED','FAILED')),
    PRIMARY KEY (batch_key, start_seq),
    CHECK (end_exclusive > start_seq)
);

CREATE TABLE publication_cursor (
    batch_key      VARCHAR(120) PRIMARY KEY,
    next_sequence  BIGINT NOT NULL,
    cursor_version BIGINT NOT NULL DEFAULT 0
);
~~~

Inside a **short DB transaction**, the publisher:

1. `SELECT publication_cursor ... FOR UPDATE` for the batch.
2. Reads `next_sequence=N`; selects only a `verified_segment` with `start_seq=N`, `status='VALIDATED'`, and `end_exclusive > N`.
3. Verifies **no segment overlap/corruption**, immutable source/payloads, and committed business effects.
4. Advances the cursor to `end_exclusive` (and `cursor_version`) in the same transaction.
5. Continues to the next segment if it starts at the new cursor, until hitting a gap or finishing work.

**Crucial prerequisite:** staging segments must have a **stable partition map/snapshot with non-overlapping ranges**, and validators must mark `VALIDATED` only after **every expected record in the segment** has a valid outcome. When source IDs are sparse, “contiguous” means **segments in manifest order**, not necessarily every integer between min and max being a real record.

### Transaction Pattern With Cursor Lock

~~~sql
BEGIN;

SELECT next_sequence, cursor_version
FROM publication_cursor
WHERE batch_key = :batchKey
FOR UPDATE;

-- Application publisher selects segment with
-- start_seq = next_sequence, status = VALIDATED.
-- If none exists: stop; do not jump across the gap.
-- After verifying segment and source version:

UPDATE publication_cursor
SET next_sequence = :verifiedEndExclusive,
    cursor_version = cursor_version + 1
WHERE batch_key = :batchKey
  AND next_sequence = :expectedStart;

COMMIT;
~~~

This is a **transaction sketch**: the application must verify updated row counts, enforce cursor locking/CAS, and protect immutable segment states. When consumers **read directly from the DB** using `sequence_no < publication_cursor.next_sequence`, the cursor serves as a **logical visibility gate**. When publishing to Kafka/S3/filesystem, updating the DB cursor **does not atomically publish** those external targets; pair with **transactional outboxes, immutable versioned artifacts, and consumer idempotency** per topology.

## 32. Out-of-Order Does Not Mean You Can “Jump the Watermark”

Example segment test:

~~~text
Expected: [0,100), [100,200), [200,300), [300,400)

Completion order: [200,300), [300,400), [0,100), [100,200)

Initial cursor = 0
Receive [200,300) -> cursor stays 0
Receive [300,400) -> cursor stays 0
Receive [0,100)   -> cursor becomes 100
Receive [100,200) -> cursor can become 400
~~~

**Mandatory negative tests:**

- Receiving `[200,300)` first **must not** advance the cursor to 300.
- Receiving `[0,100)` with status `FAILED` → cursor stays 0.
- Receiving `[0,100)` with bad checksum → fail/alert, cursor stays 0.
- Receiving duplicate `[100,200)` with matching hash → no-op; differing hash → conflict.
- `[100,200)` overlapping `[150,250)` → reject/investigate, never auto-merge.
- Cursor updates cleanly yet publisher crashes before ACK → retry recognizes cursor already moved and avoids duplicate emission.
- Whole-batch rule requiring **all partitions `VALIDATED`** before exposing any record → do not treat a prefix cursor as sufficient; use a **batch-level publication barrier**.

**Two distinct contracts exist:** *ordered streaming visibility* exposes prefixes `0..N` once `N` is safe; *all-or-nothing batch visibility* exposes everything only when the full batch is ready. Tests must match whichever contract is implemented.

## 33. Head-of-Line Blocking Is the Cost of Ordered Publication

~~~text
P0 takes 90 seconds
P1/P2/P3 finish in 2 seconds

Under unordered publish:
  P1/P2/P3 become visible early; P0 arrives later.

Under global contiguous publication:
  P1/P2/P3 must wait for P0 -> time-to-first-prefix grows.
~~~

This is **head-of-line blocking** at the publication gate. Adding workers boosts compute/commit throughput yet **cannot** fill P0's gap if P0 is the slowest partition.

Ways to cut this cost:

- Shrink initial segment granularity so head gaps close sooner.
- Balance partitions by record count/cost rather than ID range width alone.
- Bound reorder buffers and apply backpressure on prolonged pending gaps.
- Use **per-key ordering** instead of global when business rules permit.
- Prioritize missing earlier segments without starving other workloads.
- Alert on oldest gap / straggler; never silently skip without an explicit data-loss policy.

**Never fall back to “wait 5 seconds then publish anyway”** if contiguous order is contracted. A timeout signals **fail/retry/escalate**, not proof an uncommitted segment is safe to skip.

## 34. Kafka, RabbitMQ, and JMS: Transport Order Differs From Completion Order

| Transport | Typical Order Guarantee | What Not to Deduce |
| --- | --- | --- |
| **Kafka** | Broker preserves offset order **within one topic-partition**; consumers read by offset when configured right | Multiple consumers/async tasks cannot process/commit out of order |
| **RabbitMQ** | Queues maintain enqueue/delivery order under specific conditions | Multiple consumers/prefetch/requeues still yield global FIFO commits |
| **JMS** | Provider/session ordering per configuration | Multiple sessions/consumers or redeliveries finish in send order |
| **Spring Integration `DirectChannel`** | Handler calls typically run synchronously on sender thread | Async gateways/brokers behave identically |
| **`ExecutorChannel`/`TaskExecutor`** | Tasks dispatch via executor | Start/completion order matches submission order |

Even when **transport delivery order holds**, worker A takes 5 seconds on the first message while worker B takes 100 ms on the second; **completions still invert** under concurrency.

### Choosing the Right Partition Key

If Kafka uses `accountId` as the message key, events for the same key normally map to the same topic-partition under the partitioning strategy. Still, the consumer application must enforce **sequential processing/offset commits** if business needs order; dispatching each message onto an ungated executor can commit effects out of order inside the very same Kafka partition.

**Never treat broker offsets from two different topic-partitions as a global order**, and never use Kafka transport ordering to replace business dedup/sequence checks across retries or replays.

## 35. Out-of-Order Completion in a Multi-Threaded Step

Multi-threaded steps and partitioned steps are easy to mix up. In a **multi-threaded step**, chunks run across multiple threads **inside one `StepExecution`**, making shared reader/`ItemStream` state sensitive.

~~~text
Chunk 1 read/submit
Chunk 2 read/submit
Chunk 3 read/submit

Chunk 2 commits before Chunk 1.
Chunk 3 may fail and roll back.
~~~

**Tests must check:**

1. Reader and writer are thread-safe as used (or non-thread-safe components are serialized).
2. Assign stable source snapshot/record IDs; never infer record order from callback position.
3. Reconcile business key sets and values; test chunk rollbacks/retries.
4. Test `ExecutionContext` checkpoints/restarts when chunk completions invert read order.
5. If output requires ordering, stage by sequence and publish through a gate rather than letting threads append to one file.

**Never claim exactly-once checkpoints merely from `saveState(true)`:** in multi-threaded steps, stateful readers and checkpoint semantics are subtle; design within your reader/version limits and use idempotent writers/snapshots.

## 36. Parallel Flows: Early Branch Completion Does Not Mean the Whole Job Is Ready

A job with two branches:

~~~mermaid
flowchart TD
    J["Job start"] --> SPL["Split / parallel flows"]
    SPL --> A["Flow A: import customers (fast)"]
    SPL --> B["Flow B: update accounts (slow)"]
    A --> JOIN["Join / next dependent step"]
    B --> JOIN
    JOIN --> PUB["Validate + publish"]
~~~

Flow A reaching `COMPLETED` before B is normal. **A downstream publish step depending on both** must wait for and verify terminal states properly; never publish from A's listener merely because A succeeded.

Test:

- Intentionally block B while A finishes.
- Verify the publisher has not run before B achieves a valid outcome.
- Fail B; verify the publisher still never marks the batch complete.
- Restart by `JobInstance`/snapshot and verify already-completed branches cause zero duplicate business effects.

**Caution:** `afterStep` callback order across branches is not an ordering contract. Dependencies belong explicitly in **job flow / publication state**.

## 37. When Should You Force Global Order?

| Need | Global Ordering Needed? | Preferred Solution |
| --- | --- | --- |
| Bulk import independent rows | Usually no | Allow inverted completion, verify key sets |
| Event updates for one account | **Per-key** only | Keyed partition + sequence/CAS |
| CSV report sorted by sequence number | Ordered output, unordered worker completion | Parallel staging + sort/merge |
| Whole-batch publication | No commit order needed; **visibility barrier** only | Batch manifest `VALIDATED`/`PUBLISHED` |
| External API requiring sequential calls | Yes within API/key scope | Serial executor/queue per key |
| Commutative reconciliation totals | No, if math and dedup are sound | Independent commits + aggregation |
| Regulatory financial ledger sequence | Per ledger contract; may be strict | Durable sequence ledger, explicit ordering gate |

**Trade-off:** global ordering increases worker coupling, lets one straggler stall everyone, and creates lock contention and head-of-line blocking. Keep ordering **strictly within required boundaries**, letting independent compute/validation run concurrently wherever safe.

## 38. Performance Tests: Does Reordering Cause Backlogs?

Measure these signals:

| Metric | Question Answered |
| --- | --- |
| `worker_step_duration_seconds` | Which partition is the straggler? |
| `chunk_commit_duration_seconds` | Are DB commits or lock waits slow? |
| `completion_lag_seconds` | How long from dispatch → valid outcome? |
| `reply_out_of_order_total` | How many replies arrived after a later logical request finished? |
| `reply_stale_total` | Are outcomes from old executions still arriving? |
| `reorder_pending_segments` | How many segments are validated yet not visible? |
| `reorder_pending_bytes` | How many bytes is the ordering buffer consuming? |
| `publication_gap_oldest_age` | How long has the lowest missing segment stalled? |
| `publication_watermark` | How far has the verified contiguous prefix advanced? |
| `consumer_end_to_end_p99` | How does ordered visibility impact SLAs? |
| `business_reconciliation_mismatch` | Are any outputs missing, duplicated, or wrong? |

**Never put `recordId`, `chunkSequence`, or `StepExecutionId` as metric labels per item:** time-series cardinality explodes. Record those IDs in access-controlled logs/traces/DB manifests.

### Load Test With a Straggler

~~~text
1. Baseline run: 4 equal-duration partitions.
2. Intentionally make P0 10x slower.
3. Compare unordered publication vs. contiguous publication.
4. Measure worker throughput, job makespan, pending buffer bytes,
   time-to-first-visible, and p99 record-to-visible latency.
5. Try smaller segments or per-key ordering.
6. Ensure every variant passes full reconciliation.
~~~

**Never compare p99s of different latency definitions:** `worker.compute_p99` and `record-to-visible_p99` diverge dramatically under reorder waits for the same workload.

## 39. Fault Injection: Testing Difficult Timing Windows

| ID | Fault / Reordering Point | What Must Be Verified |
| --- | --- | --- |
| T01 | Block P0 at `beforeStep`, let P1 finish first | Callback order deliberately inverted; Job/DB stay accurate |
| T02 | P2 commits faster than P0 | Commit events recorded on actual resource; verified via DB query |
| T03 | C2 replies before C1 | Manager keeps C1 pending; correlates C2 by key |
| T04 | C1 and C2 reply concurrently | Registry thread-safe; no dropped or double-counted outcomes |
| T05 | C2 replies twice identically | Single logical outcome; duplicate metric incremented |
| T06 | C2 replies twice with differing payloads | Rejected/conflict; no last-write-wins |
| T07 | C3 replies despite never being dispatched | Unknown correlation; never marks job `COMPLETED` |
| T08 | P0 rolls back after writer callback | Never logs “committed” from method callback |
| T09 | P0 `FAILED`, P1/P2 `COMPLETED` | Job/manager fails per policy; partial commits reconciled |
| T10 | Restart same `JobInstance` with stable partition names | Failed work re-runs cleanly; writer is replay-safe |
| T11 | Stale reply from `JobExecution` 845 arrives after restart 846 | Never matched to 846; old effects reconciled |
| T12 | Worker crashes after DB commit before reply | Redelivery/retry applies zero duplicate business effects |
| T13 | Worker crashes before DB commit | Rollback/partial chunks recover cleanly |
| T14 | Two JVM workers claim same logical partition | Global ownership/`StepExecution` protocol prevents duplicate writes |
| T15 | Source snapshot/range mutates before restart | Mismatch detected; stale checkpoints rejected |
| T16 | Reorder buffer receives seq 2, 1, 0 | Holds before 0; emits 0,1,2 once 0 arrives |
| T17 | Overlapping segment ranges or differing hashes | Rejected/alerted; cursor never jumps |
| T18 | Publisher crashes right after cursor update | Idempotent replay/outbox prevents duplicate publish |
| T19 | Head segment slow, tail segments fast | Pending buffer bounded; head-of-line latency measured |
| T20 | Worker output depends on account sequence | State version/CAS blocks v2 ahead of v1 |
| T21 | Reply routed to manager that did not dispatch request | Never corrupts pending registry; alerted |
| T22 | Broker redelivers during consumer restart | New attempt carries clear identity; business deduplicated |
| T23 | Executor pool has only one thread | Deterministic overlap test fails as expected |
| T24 | Source file/input records have skewed sizes | Straggler/p99 and publication buffers reflect skew |

**Not every test belongs in the same suite:** T01–T07 and T16–T17 fit unit/component tests; T11–T14, T18, and T21–T22 require a real DB/broker/process and precise fault injection. After every fault test, run **data reconciliation**; merely seeing the expected exception is insufficient.

## 40. Broker Integration Test With Two JVMs and Out-of-Order Replies

For real remote chunking or remote partitioning, an in-JVM `DirectChannel` test cannot prove broker delivery/redelivery, dropped connections, or reply routing. A solid harness:

1. Start a controlled broker (RabbitMQ/JMS/Kafka matching topology) and PostgreSQL for business/`JobRepository`.
2. Launch the manager and **at least two separate worker JVMs/processes** against the same source snapshot.
3. Attach `requestCorrelationId` and `JobExecution`/`StepExecution`/`chunkSequence` per protocol; never substitute trace IDs.
4. Let worker A pick up its request early but block before commit/reply via a handshake hook.
5. Worker B picks up a later request, finishes, and sends its reply to the manager first.
6. Verify **the manager correlated B** while A stays pending without corrupting `StepExecution`/chunk states.
7. Release A; verify clean manager completion and complete output keys/values.
8. Repeat with duplicate replies, out-of-order ACKs, stale replies post-restart, and worker process kills.

### Event Envelope for Debugging

~~~json
{
  "event": "reply_received",
  "jobInstanceId": 819,
  "jobExecutionId": 845,
  "stepExecutionId": 884,
  "partitionName": "partition2",
  "chunkSequence": 12,
  "requestCorrelationId": "845/884/12",
  "deliveryAttempt": 2,
  "outcome": "COMPLETED",
  "sourceVersion": "snapshot-v1"
}
~~~

This envelope is an **illustrative log/audit model**, not a default Spring Batch JSON schema. In practice a message might not carry both partition name and chunk sequence; pick meaningful fields for **your protocol type**. Never rely on `deliveryAttempt` for idempotency unless middleware guarantees durable attempt numbers; business logical keys remain the deduplication source.

### Never Equate ACK With Commit

A broker ACK confirms **delivery was received/handled per consumer policy**, not by default a business DB `COMMIT`; event ordering depends on transaction/broker container settings. When testing a crash after commit before ACK, expect redelivery/reconciliation **may** occur. Claim exactly-once only when an integrated transactional protocol proves it within a clear scope.

## 41. Crash and Restart Tests Must Have Durable State

A test throwing an exception inside a processor **does not simulate** killing a worker JVM right after transaction commit. For real crashes:

~~~text
Child JVM Worker A:
  - receives C1
  - opens business transaction
  - COMMITs
  - signals test hook COMMIT_CONFIRMED
  - waits before reply ACK

Test runner:
  - receives COMMIT_CONFIRMED over control channel
  - kills worker A
  - preserves DB and broker volumes

Worker B:
  - redelivery/recovery per protocol
  - verifies idempotency key/payload
  - replies with valid outcome

Manager:
  - correlates active request cleanly
  - JobRepository/ledger and final output stay accurate
~~~

**Never kill based on `sleep(500)`**, as you cannot know whether the transaction committed. Test hooks must signal **after commit outcome is confirmed**. Also test pre-commit rollbacks and **indeterminate** outcomes when connections drop mid-commit response.

### Restarting by `JobInstance`

In Spring Batch, restarts reuse **identifying `JobParameters`**, creating a new `JobExecution` under the same `JobInstance` when the prior execution is restartable. Partition names, `ExecutionContext`, and source snapshots must remain stable. Never supply a fresh `run.id` and call it a restart test; that creates a **different `JobInstance`**.

If a killed JVM leaves metadata in `STARTED`/`UNKNOWN`, never assume `JobLauncher` automatically detects the dead process. Establish a **recovery runbook** and liveness/state checks matching your framework and deployment; never patch `BATCH_STEP_EXECUTION` to `COMPLETED` to “skip past” failed work.

## 42. Verifying Outcomes After Restart

After failure/restart, assert at minimum:

1. `JobInstanceId` stays identical and `JobExecutionId` increments per restart contract.
2. Partition names, source ranges, and source version stay unchanged.
3. Old and new `StepExecution`s are kept distinct; old replies never miscorrelate.
4. Expected source keys/values have **zero missing, extra, or wrong items**.
5. Business operations committed before the crash **are never applied twice**.
6. Uncommitted work replays cleanly to valid final outcomes.
7. All expected work finishes with no dangling pending requests or skipped partitions.
8. If using a contiguous publish cursor, it never jumps a gap even when late replies arrive later.
9. `FAILED`/`RETRY`/`UNKNOWN` states are never counted as logical successes.
10. Dashboards/audits track retries/redeliveries without inflating committed throughput.

SQL to verify gaps:

~~~sql
-- Expected valid input missing in sink.
SELECT s.sequence_no
FROM staged_ledger s
LEFT JOIN ledger_output o
  ON o.batch_key = s.batch_key
 AND o.sequence_no = s.sequence_no
WHERE s.batch_key = :batchKey
  AND o.sequence_no IS NULL;

-- Output outside source snapshot.
SELECT o.sequence_no
FROM ledger_output o
LEFT JOIN staged_ledger s
  ON s.batch_key = o.batch_key
 AND s.sequence_no = o.sequence_no
WHERE o.batch_key = :batchKey
  AND s.sequence_no IS NULL;
~~~

Both queries must return **0 rows** when every input yields one output. With filtering/quarantine or different cardinality, adjust expected sets per policy. **Also check `netAmount`, `tenantId`, and `sourceHash`/`ruleVersion`** to catch corrupted values even when keys match.

## 43. Why “Out-of-Order” Tests Become Flaky

| Symptom | Cause | Fix |
| --- | --- | --- |
| Test passes sometimes, fails others | `Thread.sleep` instead of barriers | Latches + explicit milestones + timeouts |
| CI hangs on small pools | Barrier needs 4 tasks yet pool has 2 | Need only 2 participants, sufficient pool, bounded waits |
| Wrong callback assertions | Relying on unordered collection iteration | Explicit concurrent completion log |
| Tracing shows order differing from metadata | Span/clock skew or different callback boundaries | Define exact milestones and correlate IDs |
| Test logs “committed” despite rollback | Recording inside `write()` | `afterCommit` + separate DB query |
| Test passes despite partition overlap | Writer `ON CONFLICT DO NOTHING` hides duplicates | Unit-test ranges + happy-path visit audit |
| Test passes despite reply mix-up | Asserting only reply count | Correlation ID + execution identity + values |
| Retry test expects processor called once | Retries/rollbacks invoke again | Assert logical business effects |
| Restart test actually runs a new job | Mutated identifying `JobParameters` | Same `JobInstance`; compare IDs |
| Snapshot mutates across test runs | Fixtures not isolated/persisted cleanly | Stable `batchKey`/version and proper cleanup |
| Fake broker never redelivers | In-memory channel / test double | Transport integration + worker kill |
| Reorder buffer hides memory leak | Testing only 3 segments | Stress-test gaps/bytes/timeouts |
| Slow partition faked via busy CPU loop | Creates noise / CI variance | Controlled gates/failpoints; separate timed perf suite |
| Tests share singleton gate across runs | Latch already counted down from prior test | Fresh instance/context per test |

**Test instrumentation itself must be thread-safe:** use `ConcurrentLinkedQueue`, `ConcurrentHashMap`, and `AtomicInteger` when multiple workers record logs/audits; avoid unsynchronized `ArrayList.add` and blaming batch code for test-harness races.

## 44. Runbook: Manager Receives Replies Out of Order

1. **Confirm contract:** is unordered completion allowed? If ordering is required, is it **per-key, per-partition, or whole-batch**?
2. **Pick the boundary:** dispatch, worker start, chunk DB commit, `StepExecution` final, broker reply, or publication?
3. **Collect IDs:** `JobInstance`/`JobExecution`, `StepExecution`, partition/chunk sequence, request correlation, source snapshot.
4. **Inspect broker/workers:** in what order did replies actually arrive; were there redeliveries, duplicates, or late replies; is producer/consumer routing right?
5. **Inspect `JobRepository`:** which worker `StepExecution`s finished, failed, or are unknown; did manager aggregation time out?
6. **Inspect business DB:** partial chunk commits, missing/extra keys, value conflicts, and idempotency ledgers.
7. **Check stale owners:** did a restart issue a new execution while an old worker kept processing? Does the sink enforce fencing/quiescence?
8. **Inspect publication:** did watermarks/prefixes advance properly, were low gaps skipped, and what is the reorder buffer backlog/bytes?
9. **Choose recovery:** keep waiting within budget, replay missing work idempotently, quarantine conflicts, or fail the job — never misattribute replies.
10. **Verify post-recovery:** exact source/output coverage, business values, metadata outcomes, and publication order.
11. **Optimize if needed:** reduce stragglers, tune partition granularity, per-key ordering, queue fairness, or buffer capacity.
12. **Close the incident:** archive execution IDs, request IDs, timestamps, commit evidence, and new fault-injection tests.

### Scenario A — P2 Replies Before P0, Everything Is Valid

~~~text
P2 StepExecution COMPLETED, exact range, DB rows verified.
P0 still PROCESSING, within SLA timeout.
Manager keeps P0 pending without mismatching replies.
Publication buffer holds P2 if strict prefix is required.

=> Do not treat out-of-order as an error.
   Monitor P0 and buffer; publish when contract allows.
~~~

### Scenario B — Reply C2 Arrives Twice, Second Differs in Payload

~~~text
requestCorrelationId=R2, chunkSequence=2
First reply: COMPLETED, hash=abc
Second reply: COMPLETED, hash=def

=> Conflict/corruption or request identity reuse.
   No last-write-wins, no blind success marking;
   inspect request ledger, source snapshot, worker attempts.
~~~

### Scenario C — Old Reply Arrives After Restart

~~~text
Old JobExecution=845, WorkerStepExecution=884, partition=P0
Current JobExecution=846, WorkerStepExecution=901, partition=P0
Late reply references 845/884

=> Never update 846/901 from old reply.
   Reconcile business effects of 845, use replay-safe
   writer and recovery contract for current execution.
~~~

**Never force `JobRepository` to `COMPLETED`, purge request queues, or push publishers past sequence gaps** just to clear pending alerts on a dashboard. Doing so hides data loss or creates duplicates.

## 45. End-of-Lesson Lab

**Requirement:** build a Spring Batch 5.x / Java 17+ job processing **4,000 records** from immutable PostgreSQL staging across four partitions in one JVM, writing output with unique `(batchKey,sequenceNo)`, then extend a remote chunking variant over a broker.

**Part A — Local Partitioning**

1. Split `[0,4000)` into four half-open ranges with a stable snapshot/version.
2. Use `TaskExecutorPartitionHandler` with a pool of at least two workers.
3. Attach `PartitionCompletionGate`: hold partition0 at `beforeStep`, let partition1 process and reach `afterStep` first.
4. Assert callback order `P1 before P0`, then release P0.
5. Assert Job/worker `StepExecution` statuses and exact source/output keys and values.
6. Instrument commit-verified events to distinguish callback order from transaction outcomes.

**Part B — Logical Completion / Replies**

7. Build a fake registry and feed replies `C2,C0,C1`; manager records every outcome by identity.
8. Send an identical duplicate C2, then a different-hash duplicate; verify first is no-op and second flags conflict.
9. Build a reorder buffer; feed `2,1,0`; verify `0,1,2` releases only once complete.
10. Verify DB publication cursor never jumps a gap or `FAILED` status.

**Part C — Failure / Restart**

11. Inject a permanent error in partition0 after a few chunks; verify partition1 may already have committed.
12. Restart the same `JobInstance`, keep source snapshot intact, and verify the idempotent writer.
13. Inject a stale reply from the old execution while the new execution runs; test rejection/correlation.
14. Kill a worker JVM post-commit before reply on a real broker; observe redelivery and one logical effect.

**Part D — Performance**

15. Intentionally slow P0 and compare unordered vs. contiguous publication.
16. Measure p95/p99 record-to-visible latency, reorder pending bytes, oldest gap age, and job makespan.
17. Test finer granularity or per-key ordering and evaluate the latency/throughput trade-off.

**Pass criteria:** tests **actively force** inverted completion order, zero assertions assume undocumented FIFO, data is complete/accurate/duplicate-free, replies correlate cleanly across retries/restarts, and publication preserves sequence **strictly where business requires it**.

## 46. Pre-Production Checklist

- [ ] Clearly defined which **order** is discussed: source, dispatch, start, process, commit, reply, completion, or publication.
- [ ] Distinguished valid out-of-order completion from duplicate/missing/stale/failed/unknown outcomes.
- [ ] Deterministic reordering tests use `CountDownLatch`/barriers, never `Thread.sleep`.
- [ ] All gates have timeouts, release inside `finally`, and are never reused across test runs.
- [ ] `gridSize`, executor pool, and partition counts allow at least two genuinely concurrent workers.
- [ ] Partition ranges/IDs are stable, free of overlaps/gaps, and match source snapshots/tenants.
- [ ] Reader state isolates per `StepExecution`; shared writer components are concurrency-safe.
- [ ] `JobRepository` assertions check `StepExecution` identity, never iterator order.
- [ ] `ItemWriter.write`, `afterStep`, and broker ACKs are never treated as proof every transaction committed.
- [ ] Commit-outcome probes sit on the right resource and pair with business DB reconciliation.
- [ ] Remote reply correlation uses request/execution identity, never FIFO or trace IDs.
- [ ] Duplicate replies with matching content no-op; differing content conflicts; unknown/stale replies are handled.
- [ ] Late replies post-restart never overwrite outcomes of newer `JobExecution`/`StepExecution` runs.
- [ ] Business effects are idempotent with ledger/payload verification on retry/redelivery.
- [ ] If per-key sequences are required, sinks enforce ordering/version gates.
- [ ] If ordered publication is required, bounded reorder buffers / durable cursors never skip gaps.
- [ ] Whole-batch atomic visibility has its own gate rather than relying on contiguous prefixes alone.
- [ ] Backpressure and recovery handle stragglers stalling buffers too long.
- [ ] Broker ordering guarantees are verified against your actual transport/consumer topology.
- [ ] Tests cover two JVMs, out-of-order replies, worker kills, stale owners, redeliveries, and restarts.
- [ ] Inputs/outputs reconcile keys/values/source versions, not merely `COUNT(*)`.
- [ ] Metrics track pending/gap age, completion lag, stale replies, p99 latencies, and buffer memory.
- [ ] High-cardinality IDs are excluded from metric tags; appropriate logs/traces/manifests carry them.
- [ ] CI runs unit/component/integration/crash/performance tests with isolated fixtures.
- [ ] Runbooks forbid ad-hoc metadata edits or blindly jumping sequence gaps.

**Remember:** **testing out-of-order completion** means proving Spring Batch and your orchestration logic **remain correct when completion order diverges from dispatch order**. Inverted callback order alone does not prove a bug; verify **identity, commit outcomes, `JobRepository`, business keys/values, retries/restarts, and reply correlation**. Whenever output strictly requires sequence, **decouple parallel processing from ordered publication** using per-key gates, immutable staging, and recoverable contiguous cursors, then measure head-of-line blocking cost. The goal is **parallelism wherever permitted**, ordering at **genuinely necessary boundaries**, and tests that actively prove both via explicit fault injection.
