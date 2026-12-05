# Testing worker restart in Spring Batch: verifying recovery under parallel execution

A batch job processes 24 million events across 16 partitions. After 40 minutes, the worker processing `range-07` is killed right as a chunk commits. The manager records one failed partition, while the other 15 partitions have already completed. On restart, the job reports `COMPLETED`, yet the output table has several events written twice or skipped. Prior happy-path tests missed the bug because they only checked `JobExecution.getStatus() == COMPLETED`.

**Testing worker restart** verifies that a worker that failed, lost connectivity, was canceled, or was restarted can **resume the exact remaining work** without corrupting already-committed data, without re-running completed partitions contrary to policy, and without duplicating business effects when requests are redelivered.

The **"Test worker restart"** lesson belongs to the **Testing concurrency** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module. The module's goal is scaling Spring Batch through multi-threaded steps, parallel steps, partitioning, and distributed models; measuring bottlenecks, preserving thread safety, retry/restart, and operating large data workloads within real resource limits. Thus, testing worker restart is simultaneously **correctness testing** and **concurrency/transaction/resource recovery testing**.

Examples reference **Spring Batch 5.2.x**, **Spring Framework 6.x**, **Java 17+**, **JUnit 5**, **Spring Batch Test**, and **PostgreSQL/Testcontainers**. Java/SQL snippets are reference components requiring integration with your application configuration; do not assume a broker, pods, migrations, or datasources already exist in the learner's project. Numbers shown are illustrative fixtures, not real benchmark results.

**Acceptance principle:** a test passes only when **post-restart business output equals a clean-run reference on the same immutable snapshot**, plus consistent metadata/checkpoints and external side effects; inspecting job status `COMPLETED` alone is **insufficient**.

## 1. Learning objectives

After this lesson, you can:

1. Distinguish **retrying an item/chunk**, **restarting a worker `StepExecution`**, **restarting a `JobExecution`**, and **creating a new `JobInstance`**.
2. Explain the relationship among manager `StepExecution`, worker `StepExecution`s, partition names, `ExecutionContext`, and `JobRepository`.
3. Design **immutable** input snapshots and partitions so tests are not skewed by mutating data.
4. Build a fault-injection matrix before/during/after business commit, before checkpoint, before broker ACK/reply, and on manager crash.
5. Write tests with `@SpringBatchTest`, `JobLauncherTestUtils`/`JobOperator`, JUnit 5, and a real database.
6. Prove `COMPLETED` partitions are not re-executed by default on restart while `FAILED` partitions resume from the right state.
7. Prove **previously committed chunks remain intact**, rolled-back chunks leave no partial writes, and replays do not double business effects.
8. Distinguish in-JVM exception tests from **hard-killing a worker process/container**.
9. Test remote partitioning, remote chunking, duplicate requests, lost ACKs/replies, stale workers, and fencing/leases.
10. Detect race conditions across multiple workers by comparing business key/version/checksum sets and read-only SQL.
11. Measure committed throughput, retry amplification, JDBC pool contention, `JobRepository` update latency, and SLA recovery time.
12. Integrate the test suite into CI with repeatable pass/fail criteria and a runbook for uncertain outcomes.

## 2. What does "worker restart" actually mean?

In Spring Batch, a **`JobInstance`** represents a single logical run identified by job name and **identifying `JobParameters`**. Each execution or restart creates a **`JobExecution`**. Each Step has one or more **`StepExecution`s** in history. With partitioning, the worker step executes for fixed partition names, such as `loadWorker:range-000`.

| Action | Scope | Metadata / recovery |
| --- | --- | --- |
| Retry via `FaultTolerantStepBuilder` | Item/chunk failure within one worker execution | Retry policy and chunk transaction rollback |
| Restart a `FAILED`/`STOPPED` `JobInstance` | New `JobExecution`, **same `JobInstance`** | Framework inspects step/partition statuses and checkpoints |
| Worker process restart | New JVM/pod executes orchestrated work | Requires repository, message transport, liveness/ownership |
| Remote request redelivery | Chunk/partition request re-dispatched | May replay committed work; requires idempotency/fencing |
| Rerun with a new `run.id` | **Different `JobInstance`** if `run.id` is identifying | Does not automatically reuse old instance checkpoint history |
| Reprocess `COMPLETED` results | Separate revision/correction workflow | Must not be mislabeled a safe restart |

**Restarting a worker does not mean Spring Batch spawns new processes itself**: the framework provides metadata and restart mechanisms; the scheduler, container orchestrator, or remote partition manager decides where and when workers restart.

### 2.1. Before/after failure example

~~~text
JobInstance: import(snapshot=v42, logic=v3)

JobExecution 9001:
  managerStep                  FAILED
  loadWorker:range-000         COMPLETED
  loadWorker:range-001         COMPLETED
  loadWorker:range-002         FAILED
  loadWorker:range-003         COMPLETED

JobExecution 9002 (restart same JobInstance):
  managerStep                  COMPLETED
  loadWorker:range-002         COMPLETED
  range-000/001/003            need not re-run by default

After restart:
  expected unique event IDs   == actual unique event IDs
  expected content/version    == actual content/version
  external business effects   zero duplicates
~~~

This example is an **expected model**, not a captured metadata snapshot. A partition's `StepExecution` can have records across multiple `JobExecution`s; tests must query history properly without assuming old worker records are deleted from the repository.

### 2.2. Why testing only FAILED → COMPLETED is insufficient?

A writer can persist 100,000 records in the first execution and commit, yet fail to persist the checkpoint in time. The second execution replays 1,000 records and still reports `COMPLETED`. If SQL uses `INSERT` without a unique key or `balance = balance + amount`, business output is already corrupted despite the success status.

Conversely, a checkpoint can advance ahead of the business commit if metadata and business data use separate local managers; restarting skips some items, the job still finishes `COMPLETED`, yet output is missing records. Thus **two reconciliation directions are needed**:

- **Duplicate/replay:** the same business key is reprocessed without creating repeated side effects.
- **Missing/skip:** every key in the snapshot must have output with the right version/payload, even when checkpoints drift.

## 3. Testing architecture: manager, workers, metadata, and business data

~~~mermaid
flowchart TD
    T["JUnit/Scenario Controller"] --> JL["JobLauncher / JobOperator"]
    JL --> MS["Partition Manager Step"]
    MS --> PH["Local TaskExecutor or Remote PartitionHandler"]
    PH --> W0["Worker range-000"]
    PH --> W1["Worker range-001"]
    PH --> W2["Worker range-002"]
    W0 --> DB[("Business DB")]
    W1 --> DB
    W2 --> DB
    W0 --> JR[("JobRepository BATCH_*")]
    W1 --> JR
    W2 --> JR
    T --> FI["Fault Injection Control"]
    FI --> W1
    T --> O["Read-only Oracle + Reconciliation"]
    O --> DB
    O --> JR
~~~

The test harness controls faults, records markers before/after critical boundaries, and checks **both business rows and Spring Batch metadata**. In remote tests, also include broker/container/network checks and job/worker process health checks.

### 3.1. Four artifacts to keep stable

1. **Source snapshot**: fixed event IDs, payload hashes, source versions, and checksums.
2. **Partition plan**: each partition has a non-overlapping key and shard range; restarts never mint new names.
3. **Business operation key**: fixed event/output/idempotency key across retries.
4. **`JobInstance` identity**: identifying parameters stay unchanged across `JobExecution`s of a restart test.

Never compare results against a source database mutating during the test. If the source is mutable, failures can stem from input drift rather than worker restart.

### 3.2. Never confuse an "exception" with a "crash"

| Failure type | Does worker get cleanup? | Can it persist `FAILED` metadata? | Testing significance |
| --- | --- | --- | --- |
| `ItemProcessor` throws `RuntimeException` | Yes | Usually yes | Tests normal retry, rollback, and restart |
| `ItemWriter` throws before commit | Yes | Usually yes | Verifies chunk atomicity |
| Database timeout/deadlock | Depends on rollback/timeout | Usually yes if process lives | Tests fault tolerance and retry budgets |
| Graceful `SIGTERM` with deadline | Possibly | Possibly `STOPPED`/`FAILED` per path | Tests shutdown contract |
| `SIGKILL` / container OOMKill | **No** | May remain `STARTED` | Tests crash recovery / liveness |
| Broker reply/ACK lost | Worker may have committed | Manager may not know yet | Tests redelivery and idempotency |
| Manager crashes, worker still running | Worker may still commit | Manager stale `STARTED` | Tests fencing/ownership and restart |

A unit test simulating `throw new IllegalStateException()` **does not prove** the system is safe if the JVM loses power right near commit. A separate integration/process-level test layer is required.

## 4. Invariants used as oracles across all scenarios

Every test must declare **what must hold true** before injecting faults.

### 4.1. Data invariants

Suppose snapshot `v42` contains 1,200 items with unique IDs and 4 disjoint partitions:

\[
S=\{eventId_1,\ldots,eventId_{1200}\}.
\]

After a clean run or successful restart, given output `O`:

\[
\operatorname{keys}(O)=S
\]

and:

\[
\forall id\in S:
\operatorname{version}_{O}(id)
=\operatorname{version}_{S}(id),\quad
\operatorname{hash}_{O}(id)
=\operatorname{hash}_{S}(id).
\]

Never check only `COUNT(*)=1200`; one missing and one extra record cancel out in counts. With versioned outputs, compare by `(snapshotId, businessKey, outputRevision)` or the contract-approved key.

### 4.2. Transaction invariants

- Rows from chunks **COMMITTED** before failure are not rolled back by a later chunk failure.
- Chunk rollbacks leave zero partial business writes when the writer participates in the right transaction.
- Restarts **never delete committed data** merely to hide duplicates.
- Reader/checkpoint state accurately reflects the source and restores validly.
- `JobRepository` metadata maintains consistent `FAILED`/`STOPPED`/`COMPLETED` history—never edit statuses via SQL to turn tests green.
- If the business DB and metadata DB do not share a local transaction, tests must catch and handle **both checkpoint-behind and checkpoint-ahead**.

### 4.3. Partition/concurrency invariants

- Partition names remain identical across restarts of a `JobInstance`.
- Each source key belongs to exactly one logical partition, unless the algorithm uses a proven deduplication mechanism.
- Already-`COMPLETED` workers do not re-run by default simply because another worker failed.
- At any time, when using ownership/leases, **two generations** must never concurrently write the same logical partition.
- No shared mutable reader/writer state causes races or out-of-order corruption.
- Increasing/decreasing concurrency never alters output keys/versions.
- Task rejections, broker redeliveries, or lost replies never silently drop work.

### 4.4. External side-effect invariants

If a worker sends emails, calls a payment API, or publishes messages, JDBC rollback **does not** undo those effects. Tests need:

- Stable idempotency keys across retries/restarts.
- Outbox/inbox or deduplication ledgers when using brokers.
- Reconciliation for timed-out / unknown-outcome requests.
- Never claiming exactly-once based solely on replies, ACKs, or `BatchStatus.COMPLETED`.

## 5. Fault-injection matrix by commit boundary

| Fault point | Business DB | `JobRepository` | Primary risk | Test expectation |
| --- | --- | --- | --- | --- |
| Before writer | Chunk not written | Prior checkpoint | Retry only unwritten work | Zero missing |
| Inside writer before commit | Transaction rolls back | Context rolls back if coordinated | Partial writes | Atomic chunk rollback |
| After business SQL, before commit | Commit uncertain | Uncertain | Rollback/lock | Query real DB |
| Right at DB COMMIT, connection lost | **Uncertain from client** | May differ | Retry after uncertain commit | Business key reconciliation |
| Business COMMIT, checkpoint not durable | Rows exist | Stale checkpoint | **Replay/duplicate** | Idempotent writer |
| Checkpoint durable, business COMMIT failed | Missing rows | Advanced checkpoint | **Skip/missing** | Reconciliation/repair |
| Worker COMMITted, before reply | Rows exist | May already be updated | Worker request redelivery | Idempotency/fencing |
| Reply sent, manager missed it | May have succeeded | Manager unaggregated | Timeout / duplicate dispatch | Query repository, correlate |
| Worker wrote `COMPLETED`, manager crashed | Rows exist | Worker status `COMPLETED` | Manager restart | Do not re-run finished worker |
| Both manager and worker crash | Depends on chunk | May be `STARTED` | Stale ownership | Verified recovery |
| After outbox publish, before mark SENT | Effect may reach consumer | Outbox not SENT | Duplicate event | Consumer deduplication |
| Restart while old worker still runs | Two generations | Metadata version race | Double business effect | Fencing/lease/idempotency |

**Caution:** the table lists *possible inconsistent states* when **two non-atomic transaction resources** exist, without claiming Spring Batch always commits checkpoints before business writes. When metadata and business writes share the same datasource/transaction manager and properly join that local transaction, business writes and metadata chunk checkpoints commit/roll back atomically; still test external effects and uncertain client commit outcomes.

### 5.1. Why test post-commit?

Many developers only inject faults by `throw`ing inside `ItemWriter`. Those errors usually fire **before commit**, making rollback straightforward. In production, the hardest failures happen when a worker finishes committing and gets killed before metadata/reply/ACK. That window must be tested using **process-boundary barriers/hooks, network faults, or DB proxies** rather than guessing from exception tests.

### 5.2. Never force metadata to fake states

~~~sql
-- ANTI-PATTERN: never use to fabricate restart states.
UPDATE BATCH_STEP_EXECUTION
SET STATUS = 'COMPLETED'
WHERE STEP_EXECUTION_ID = :stepExecutionId;
~~~

This creates no business commit and can break optimistic locking and checkpoint invariants. Perform fault injection via controlled workers, processes, networks, or test adapters. Recovering stale `STARTED` metadata after a hard kill is an **auditable, approved operational procedure**, not an integration test shortcut.

## 6. Data fixtures: small enough to verify accurately, large enough to expose races

A balanced fixture should have:

- Snapshot `v42` with 1,200 events.
- Four partitions with stable names: `p00`, `p01`, `p02`, `p03`.
- 300 events per partition, non-overlapping half-open key ranges.
- Chunk size `100`, giving each partition three chunks on the happy path.
- Partition `p02` failing at its 250th event after two chunks have committed.
- One `JobInstance` with fixed identifying params.
- One business output table unique on snapshot + event ID.
- One source snapshot unchanged from initial run to restart.
- Rows with payload/version/hash fields to test idempotency conflicts, not just `COUNT`.

### 6.1. Reference SQL fixture (PostgreSQL)

~~~sql
CREATE TABLE source_snapshot_event (
    snapshot_id VARCHAR(100) NOT NULL,
    event_id BIGINT NOT NULL,
    source_version BIGINT NOT NULL,
    payload_hash VARCHAR(64) NOT NULL,
    amount NUMERIC(18,2) NOT NULL,
    PRIMARY KEY (snapshot_id, event_id)
);

CREATE TABLE normalized_event (
    snapshot_id VARCHAR(100) NOT NULL,
    event_id BIGINT NOT NULL,
    source_version BIGINT NOT NULL,
    payload_hash VARCHAR(64) NOT NULL,
    amount NUMERIC(18,2) NOT NULL,
    PRIMARY KEY (snapshot_id, event_id)
);
~~~

Seed source data with keys `1..1200` and manifest:

~~~text
snapshot=v42, logic=v3
p00: [1,301)
p01: [301,601)
p02: [601,901)
p03: [901,1201)
~~~

To fail at **p02's 250th item**, target business key `850` when keys increment contiguously from 601 (since `850-601+1=250`). Initially `p02` commits chunks 601–700 and 701–800, then throws before commit while processing chunk 801–900. The test must prove **the first 200 rows of p02 remain intact**, while the third chunk has not committed if the writer participates in the transaction.

### 6.2. Output must guard against replay by business key

~~~sql
INSERT INTO normalized_event (
    snapshot_id, event_id, source_version,
    payload_hash, amount)
VALUES (
    :snapshotId, :eventId, :sourceVersion,
    :payloadHash, :amount)
ON CONFLICT (snapshot_id, event_id) DO NOTHING;
~~~

`ON CONFLICT DO NOTHING` prevents retries of the same event from inserting a second row. **It does not validate payload correctness**: the same `snapshotId,eventId` with a differing `source_version`/`payload_hash` must fail or be audited, never silently skipped. Intentionally inject a conflicting-hash replay in tests to prove the validator catches it.

If the business effect is `balance = balance + :amount`, a unique source event table alone is insufficient unless the deduplication ledger and balance update run **in the same transaction**.

### 6.3. Immutable source across restarts

Never alter rows or source checksums after execution #1 fails, or execution #2 will read different data. For file sources, store URI + immutable version/etag/hash; for JDBC, use frozen staging or versioned sources. Use deterministic sorting and disjoint ranges instead of unstable `ORDER BY` clauses.

## 7. Test pyramid: which layer proves what?

| Layer | Tools | What it proves | What it does **not** prove by itself |
| --- | --- | --- | --- |
| Unit | JUnit 5, pure Java, mocks | Partition plan, failure policy, idempotency keys | DB rollbacks, process crashes |
| Component | `@SpringBatchTest` + local `JobLauncher` | Step statuses/`ExecutionContext`/reader restart | Broker redelivery or JVM kills |
| Integration | PostgreSQL Testcontainers, matching metadata schema | JDBC transactions, unique constraints, restart | Multi-JVM remote liveness |
| Multi-process | Manager + worker processes, broker Testcontainers | Lost ACKs/replies, worker crashes, duplicate requests | Full-cluster production scale/chaos |
| Chaos/staging | K8s pod kills, DB outages, rolling deploys | Recovery outside lab, quotas/locks/HA | Cannot replace deterministic CI oracles |

**Never mock `JobRepository`** in restart acceptance tests: a real repository exercises `JobInstance/StepExecution/ExecutionContext` history, optimistic locking, and transaction boundaries. Mocked unit tests are great for small policies, never a substitute for restart integration tests.

### 7.1. Libraries and database

A Maven/Gradle project requires matching dependencies:

~~~text
spring-batch-core 5.2.x
spring-batch-test 5.2.x (test)
spring-jdbc / Spring Framework 6.x
postgresql JDBC driver
JUnit Jupiter 5.x (test)
Testcontainers PostgreSQL + JUnit Jupiter (test)
Spring Boot test if using @SpringBootTest
Spring Batch Integration / broker client if testing remote
~~~

Do not hardcode mismatched "latest" versions: align Spring Batch, Spring Boot, Spring Framework, and Testcontainers versions via project dependency management. Run the exact **Spring Batch version's** JDBC `JobRepository` schema in the PostgreSQL container rather than mocking metadata on H2 when testing PostgreSQL locking/commit failures.

### 7.2. Test isolation

- Give each test case a **unique identifying `testRunKey`** or safely reset the repository inside a dedicated test DB container.
- Never wipe `BATCH_*` tables in a shared environment.
- When testing restarts, **never alter identifying params between two `JobExecution`s of the same test case**.
- Putting `@Transactional` on the JUnit test method itself can mask visibility/commit behavior; **avoid wrapping the whole restart test in a rollback-only test transaction**.
- Separate fail-once tests from fail-permanent tests so they do not depend on JUnit execution order.
- Use deterministic fixtures and global timeouts; never run tests that can wait indefinitely.

## 8. Local partition restart: minimum verification flow

A concrete scenario:

~~~text
Given:
  JobInstance import(snapshot=v42, testRunKey=X)
  4 partitions p00..p03, chunk=100
  source keys 1..1200, output empty
  fail gate triggers only in worker p02, eventId=850, exactly once

When:
  launch JobExecution #1 synchronously
  p02 processor throws non-retryable exception
  other workers complete (wait for all local task futures)

Then:
  job BatchStatus=FAILED
  p02 BatchStatus=FAILED
  p00/p01/p03 BatchStatus=COMPLETED
  p02 committed keys 601..800 remain in DB
  keys 801..900 of p02 are not partially committed
  JobRepository has persisted checkpoint for p02

When:
  release fail gate
  restart JobExecution #1 using JobOperator.restart(id)
  and wait for terminal JobExecution #2

Then:
  same JobInstance ID, new JobExecution ID
  p02 completes remaining work
  p00/p01/p03 are not reprocessed by default
  final output keyset/hash/version == expected snapshot
~~~

**Race note:** The `TaskExecutor` for local partition workers runs concurrently, so *completion order* is non-deterministic. Tests must wait for the manager to reach terminal status and inspect partition names/statuses, **never** asserting that `p00` always finishes before `p01`.

### 8.1. Local tests do not require workers to restart as separate processes

In local partitioning, workers are `StepExecution`s running inside the **same JVM**, typically via a `TaskExecutor`. When a processor throws, the worker step fails; `JobOperator.restart` can later re-run incomplete partitions. This tests **restart logic**, not pod kills.

### 8.2. "Fail once" in tests needs explicit state storage

An `AtomicBoolean` in a test bean works for local **same-JVM** tests:

~~~java
import java.util.concurrent.atomic.AtomicBoolean;

final class OneShotFailureGate {
    private final AtomicBoolean armed = new AtomicBoolean(true);

    void failOnceAt(long eventId) {
        if (eventId == 850L &&
                armed.compareAndSet(true, false)) {
            throw new IllegalStateException(
                    "Injected non-retryable failure at 850");
        }
    }
}
~~~

In a **JVM/process** restart test, in-RAM flags vanish on kill, so use an out-of-process fault controller or a dedicated persistent test marker. `AtomicBoolean` only demonstrates fail-once when worker and test runner live in the same surviving process; never treat it as proof of process restarts.

### 8.3. Do not let tests pass merely via skip/retry policies

If the Step enables `.faultTolerant().retry(IllegalStateException.class).retryLimit(3)`, a fail-once error can be retried and succeed **within the same execution**, so the job never becomes `FAILED`. For restart tests, classify the fault exception as **non-retriable**, or configure the test gate to fail beyond the retry budget.

Conversely, to test **chunk retry**, design a separate test with matching expected statuses and attempt counts. Never mix both goals and assert the wrong thing.


## 9. Java: configuring worker Step and Partitioner for tests

Below is a **streamlined configuration** to highlight failure points. Snippets are split by responsibility; when implementing, place bean methods in `@Configuration`, add full imports, and wire matching `DataSource`/`PlatformTransactionManager` beans.

### 9.1. Declaring data types and fault-gated processor

~~~java
import java.math.BigDecimal;

record SnapshotEvent(
        long eventId,
        long sourceVersion,
        String payloadHash,
        BigDecimal amount) {}
~~~

A processor that fails only on **event 850** during the first run without altering business payloads:

~~~java
import org.springframework.batch.item.ItemProcessor;

final class FailOnceProcessor
        implements ItemProcessor<SnapshotEvent, SnapshotEvent> {

    private final OneShotFailureGate gate;

    FailOnceProcessor(OneShotFailureGate gate) {
        this.gate = gate;
    }

    @Override
    public SnapshotEvent process(SnapshotEvent event) {
        gate.failOnceAt(event.eventId());
        return event;
    }
}
~~~

`OneShotFailureGate` from section 8.2 must be a singleton in the test context injected into the right worker; it is not a built-in Spring Batch feature. In real applications, fault injection needs an authorized **test-only switch**; never expose fault switches on production public APIs.

### 9.2. Step-scoped JDBC reader per partition

~~~java
import javax.sql.DataSource;

import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.item.database.JdbcCursorItemReader;
import org.springframework.batch.item.database.builder.JdbcCursorItemReaderBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;

@Bean("snapshotPartitionReader")
@StepScope
public JdbcCursorItemReader<SnapshotEvent> snapshotPartitionReader(
        @Qualifier("sourceDataSource") DataSource source,
        @Value("#{jobParameters['snapshotId']}")
            String snapshotId,
        @Value("#{stepExecutionContext['startInclusive']}")
            Long startInclusive,
        @Value("#{stepExecutionContext['endExclusive']}")
            Long endExclusive) {

    return new JdbcCursorItemReaderBuilder<SnapshotEvent>()
            .name("snapshotPartitionReader")
            .dataSource(source)
            .sql("""
                SELECT event_id, source_version, payload_hash, amount
                FROM source_snapshot_event
                WHERE snapshot_id = ?
                  AND event_id >= ?
                  AND event_id < ?
                ORDER BY event_id
                """)
            .preparedStatementSetter(ps -> {
                ps.setString(1, snapshotId);
                ps.setLong(2, startInclusive);
                ps.setLong(3, endExclusive);
            })
            .rowMapper((rs, rowNumber) -> new SnapshotEvent(
                    rs.getLong("event_id"),
                    rs.getLong("source_version"),
                    rs.getString("payload_hash"),
                    rs.getBigDecimal("amount")))
            .fetchSize(100)
            .saveState(true)
            .build();
}
~~~

The `>= start` and `< end` condition ensures half-open ranges never duplicate boundary events. `@StepScope` creates a bean/proxy per worker `StepExecution`, giving each partition isolated reader state. It **does not automatically ensure thread safety** if a multi-threaded Step shares a reader within one `StepExecution`.

### 9.3. Idempotent JDBC writer

~~~java
import javax.sql.DataSource;

import org.springframework.batch.item.database.JdbcBatchItemWriter;
import org.springframework.batch.item.database.builder.JdbcBatchItemWriterBuilder;
import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.jdbc.core.namedparam.MapSqlParameterSource;

@Bean("normalizedWriter")
@StepScope
public JdbcBatchItemWriter<SnapshotEvent> normalizedWriter(
        @Qualifier("businessDataSource") DataSource businessDs,
        @Value("#{jobParameters['snapshotId']}")
            String snapshotId) {

    return new JdbcBatchItemWriterBuilder<SnapshotEvent>()
            .dataSource(businessDs)
            .sql("""
                INSERT INTO normalized_event(
                    snapshot_id, event_id, source_version,
                    payload_hash, amount)
                VALUES (
                    :snapshotId, :eventId, :sourceVersion,
                    :payloadHash, :amount)
                ON CONFLICT (snapshot_id, event_id)
                DO NOTHING
                """)
            .itemSqlParameterSourceProvider(event ->
                    new MapSqlParameterSource()
                            .addValue("snapshotId", snapshotId)
                            .addValue("eventId", event.eventId())
                            .addValue("sourceVersion",
                                    event.sourceVersion())
                            .addValue("payloadHash",
                                    event.payloadHash())
                            .addValue("amount", event.amount()))
            .assertUpdates(false)
            .build();
}
~~~

**Implementation detail:** the writer is `@StepScope` so SpEL job parameters resolve within `StepExecution` context; avoid `@Value("#{jobParameters['snapshotId']}")` on a startup-created singleton bean. A `JdbcBatchItemWriter` hitting a `DO NOTHING` no-op returns update count 0, so `.assertUpdates(false)` prevents treating valid replays as writer failures. Checking conflicting payloads must be enforced via validation or another SQL write policy rather than letting `DO NOTHING` silently hide bad data.

### 9.4. Fixed partition plan independent of thread count

~~~java
import java.util.LinkedHashMap;
import java.util.Map;

import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.item.ExecutionContext;

final class FixedFourPartitioner implements Partitioner {

    @Override
    public Map<String, ExecutionContext> partition(int gridSize) {
        Map<String, ExecutionContext> result = new LinkedHashMap<>();

        for (int i = 0; i < 4; i++) {
            long from = 1L + 300L * i;
            long toExclusive = from + 300L;

            ExecutionContext context = new ExecutionContext();
            context.putLong("startInclusive", from);
            context.putLong("endExclusive", toExclusive);

            String key = "p%02d".formatted(i);
            result.put(key, context);
        }
        return result;
    }
}
~~~

In this fixture, `gridSize` is intentionally ignored because the manifest has exactly four fixed partitions. In production, load the immutable work manifest from the snapshot/`JobInstance` instead of hardcoding 4 shards. Map keys are `p00`...`p03`; worker `StepExecution`s are named like `workerStep:p02` by the partitioning framework. Never generate random keys across restarts.

### 9.5. Worker Step and manager Step

~~~java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ItemProcessor;
import org.springframework.batch.item.ItemReader;
import org.springframework.batch.item.ItemWriter;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.core.task.TaskExecutor;
import org.springframework.transaction.PlatformTransactionManager;

@Bean("workerStep")
public Step workerStep(
        JobRepository repository,
        @Qualifier("businessTxManager")
            PlatformTransactionManager businessTx,
        @Qualifier("snapshotPartitionReader")
            ItemReader<SnapshotEvent> reader,
        @Qualifier("normalizedWriter")
            ItemWriter<SnapshotEvent> writer,
        OneShotFailureGate gate) {

    ItemProcessor<SnapshotEvent, SnapshotEvent> processor =
            new FailOnceProcessor(gate);

    return new StepBuilder("workerStep", repository)
            .<SnapshotEvent, SnapshotEvent>chunk(100, businessTx)
            .reader(reader)
            .processor(processor)
            .writer(writer)
            .build();
}

@Bean("partitionManagerStep")
public Step partitionManagerStep(
        JobRepository repository,
        @Qualifier("workerStep") Step worker,
        @Qualifier("partitionExecutor") TaskExecutor executor,
        Partitioner fixedFourPartitioner) {

    return new StepBuilder("partitionManagerStep", repository)
            .partitioner("workerStep", fixedFourPartitioner)
            .step(worker)
            .gridSize(4)
            .taskExecutor(executor)
            .build();
}
~~~

The application also needs a `Job` via `new JobBuilder("snapshotImportJob",repository).start(partitionManagerStep).build()` and a `OneShotFailureGate` bean. The example assumes skip/retry is not enabled for the injected `IllegalStateException`; if worker policy enables `retry(IllegalStateException.class)`, the test must throw a dedicated non-retriable exception.

### 9.6. Bounded executor, never confuse gridSize with threads

~~~java
@Bean("partitionExecutor")
public ThreadPoolTaskExecutor partitionExecutor() {
    ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
    executor.setThreadNamePrefix("restart-test-worker-");
    executor.setCorePoolSize(4);
    executor.setMaxPoolSize(4);
    executor.setQueueCapacity(8);
    executor.setWaitForTasksToCompleteOnShutdown(true);
    return executor;
}
~~~

As a Spring-managed bean, it is initialized per Spring's lifecycle; import `ThreadPoolTaskExecutor`. The example allows **at most 4 active threads** and queues 8 tasks within this JVM. `gridSize(4)` is a hint to the `Partitioner`; actual active workers depend on the handler/executor and resource availability.

**Using a bounded `TaskExecutor` with idempotent output alone does not solve remote restarts**: across multiple JVMs you must also handle the broker, worker owners, and shared `JobRepository` state.

## 10. JUnit 5 + Spring Batch Test: testing local restart

An integration test should use a **real database** and run the Job with a synchronous `JobLauncher` so a terminal status is reached before asserting; if using an asynchronous launcher, the test must wait within a **bounded deadline**.

### 10.1. Example test structure

~~~java
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.batch.core.BatchStatus;
import org.springframework.batch.core.JobExecution;
import org.springframework.batch.core.JobParameters;
import org.springframework.batch.core.JobParametersBuilder;
import org.springframework.batch.core.explore.JobExplorer;
import org.springframework.batch.core.launch.JobOperator;
import org.springframework.batch.test.JobLauncherTestUtils;
import org.springframework.batch.test.context.SpringBatchTest;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;

import static org.junit.jupiter.api.Assertions.*;

@SpringBatchTest
@SpringBootTest(classes = RestartTestApplication.class)
class WorkerRestartIntegrationTest {

    @Autowired JobLauncherTestUtils jobLauncherTestUtils;
    @Autowired JobOperator jobOperator;
    @Autowired JobExplorer jobExplorer;
    @Autowired JdbcTemplate businessJdbc;

    @Test
    void failedPartitionCanRestartWithoutDuplicateOutput()
            throws Exception {

        // Seed fixture (v42, 1200 rows) and fail-once gate
        // must be prepared in the test context before launch.
        JobParameters params = new JobParametersBuilder()
                .addString("snapshotId", "v42", true)
                .addString("logicVersion", "v3", true)
                .addString("testRunKey",
                        UUID.randomUUID().toString(), true)
                .toJobParameters();

        JobExecution first = jobLauncherTestUtils.launchJob(params);

        // Using a synchronous launcher for this scenario.
        assertEquals(BatchStatus.FAILED, first.getStatus());

        Long jobInstanceId = first.getJobInstance().getId();
        Long firstExecutionId = first.getId();

        // Do not change identifying parameters on restart.
        long restartedId = jobOperator.restart(firstExecutionId);

        JobExecution second =
                jobExplorer.getJobExecution(restartedId);
        assertNotNull(second);
        assertEquals(BatchStatus.COMPLETED, second.getStatus());
        assertEquals(jobInstanceId,
                second.getJobInstance().getId());
        assertNotEquals(firstExecutionId, second.getId());

        Long count = businessJdbc.queryForObject(
                """
                SELECT COUNT(*) FROM normalized_event
                WHERE snapshot_id = ?
                """, Long.class, "v42");

        assertEquals(1_200L, count);
        // Add key-set/hash/version and per-partition status
        // assertions, not just COUNT.
    }
}
~~~

`RestartTestApplication` is your integration test configuration (Job, Steps, Datasources, repository schema, fixture seeding, and `OneShotFailureGate`). The test uses snapshot ID `v42`; **do not run parallel test cases writing to `v42`** unless each case has an isolated database/schema. `testRunKey` is identifying **solely to isolate `JobInstance` in tests**; never alter it between the first execution and the restart.

`@SpringBatchTest` provides utilities such as `JobLauncherTestUtils` and `JobRepositoryTestUtils` in a properly configured test context. If multiple `Job` beans exist, call `jobLauncherTestUtils.setJob(snapshotImportJob)` during setup to select the right job. `@SpringBootTest` applies only when using Spring Boot; with plain Spring, use `@SpringJUnitConfig` and equivalent infrastructure beans.

### 10.2. Why not annotate the test method with @Transactional?

~~~java
// Avoid this on restart acceptance tests:
@Transactional
@Test
void restartTest() {
    // Outer test rollback can hide transactions/visibility
    // used by worker threads and leave fixtures uncommitted.
}
~~~

Fixtures must be **committed before worker threads read them**, and assertions must query the business database after real commits. Test-thread transaction rollback does not span worker threads; placing the wrong annotation can make fixtures invisible or produce non-repeatable outcomes.

### 10.3. Fixture-level Testcontainers

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@SpringBootTest
class PostgresBackedRestartTest {

    @Container
    static PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine")
                    .withDatabaseName("batch_test")
                    .withUsername("batch")
                    .withPassword("batch");

    @DynamicPropertySource
    static void datasourceProperties(
            DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url",
                postgres::getJdbcUrl);
        registry.add("spring.datasource.username",
                postgres::getUsername);
        registry.add("spring.datasource.password",
                postgres::getPassword);
    }

    @Test
    void usesRealPostgresSemantics() {
        // Create Batch schema + business tables in test setup;
        // run JobLauncherTestUtils then assert DB and metadata.
    }
}
~~~

This is a **skeleton**, not a project with full schema migrations. When using `@EnableBatchProcessing`, Spring Boot's automatic Batch schema initialization may behave differently; tests must verify `BATCH_*` tables match the real version and datasource. Never mix two different `JobRepository` configurations and assume you are testing the intended resource.

### 10.4. Use unique test fixtures to avoid false greens

A test whose output already holds 1,200 records before launch can "pass" count assertions even if workers wrote nothing. Therefore:

1. Give each case its own **schema/database or snapshot ID**.
2. Verify output is **empty before launch**.
3. Verify source snapshot count/hash.
4. Verify the fail gate actually fired at event 850.
5. Verify the first execution is `FAILED` with the expected partially committed state.
6. Verify the new second execution and accurate final output.
7. Never use `@DirtiesContext` to mask stale data and ignore root causes.

## 11. Asserting by partition, not by thread order

In concurrent local tests, never assert that thread `p00` finishes before `p01`. Assert **`StepExecution` names and statuses** from the repository.

### 11.1. Inspecting metadata with read-only SQL

~~~sql
SELECT
    je.JOB_INSTANCE_ID,
    se.JOB_EXECUTION_ID,
    se.STEP_EXECUTION_ID,
    se.STEP_NAME,
    se.STATUS,
    se.READ_COUNT,
    se.WRITE_COUNT,
    se.COMMIT_COUNT,
    se.ROLLBACK_COUNT,
    se.VERSION,
    se.START_TIME,
    se.END_TIME
FROM BATCH_STEP_EXECUTION se
JOIN BATCH_JOB_EXECUTION je
  ON je.JOB_EXECUTION_ID = se.JOB_EXECUTION_ID
WHERE je.JOB_INSTANCE_ID = :jobInstanceId
ORDER BY se.STEP_NAME, se.JOB_EXECUTION_ID;
~~~

Expected names include `workerStep:p00`..`workerStep:p03`. On restart, compare history **for the same partition name across multiple `JobExecution`s**. Framework versions may differ in how skipped/non-re-executed records are logged; what matters is **zero worker executions reprocessing a completed partition's output contrary to policy**.

### 11.2. Business assertions stronger than StepExecution counts

An effective technique in local integration tests is adding a test-only audit at **writer entry**:

~~~text
writer_attempt(snapshotId, eventId, jobExecutionId, partitionKey)
writer_committed(snapshotId, eventId, sourceVersion, payloadHash)
~~~

Note `writer_attempt` is strictly a test audit (potentially outside the transaction to preserve attempt history), whereas `writer_committed` is durable business output. If worker `p02` retries, duplicate attempts may appear; yet the business key commits only once logically. For completed partitions `p00`/`p01`/`p03`, assert **zero attempts under the restarted `JobExecution`** if default policy skips completed partitions.

Across remote worker process kills, in-memory audits do not survive; ship event logs/traces to a test collector or a database audit that **does not alter the transaction semantics** under test.

### 11.3. Distinguishing StepExecution ID from partition identity

`StepExecutionId` is a metadata ID for a single execution attempt and can change across restarts. **Stable partition names** (such as `workerStep:p02`), `JobInstance` ID, and snapshot ID are the identifiers to compare across executions.

A test hardcoding that `StepExecutionId` must remain identical across restarts is modeling the framework incorrectly; the framework can allocate a fresh `StepExecution` row on restart.


## 12. Hard-killing a worker process vs. throwing an exception in the JVM

When a worker runs in its own JVM, `SIGKILL` or a container OOMKill prevents running `finally`, `ItemStream.close`, or listener cleanup. The repository may still read `STARTED` even though the process is dead; the business DB may have committed while the manager has not yet received a reply.

Process-level tests require at least the manager and workers running in **two independent processes**:

~~~text
JUnit/Scenario Controller
  +-- PostgreSQL Testcontainer (JobRepository + business tables)
  +-- Broker Testcontainer (if remote)
  +-- Manager JVM / batch application
  +-- Worker-A JVM (with fault-injection endpoint)
  +-- Worker-B JVM (replacement worker)
  +-- Test marker collector / read-only oracle
~~~

Never share a static `AtomicBoolean` across two JVMs and call it controlled fault injection. The test harness must signal over IPC, a test-only HTTP endpoint, a database marker, or a network proxy, with restricted access and explicit deadlines.

### 12.1. Killing after business commit before reply

~~~mermaid
sequenceDiagram
    participant T as Test controller
    participant M as Manager
    participant Q as Broker
    participant W as Worker A
    participant B as Business DB
    participant R as JobRepository
    T->>M: Launch snapshot v42
    M->>Q: Dispatch worker:p02
    Q->>W: Deliver request
    W->>B: Write + COMMIT
    W->>T: Signal AFTER_BUSINESS_COMMIT
    T-xW: Force kill process
    Note over W,Q: No reply / ACK from Worker A
    T->>R: Query StepExecution status
    T->>B: Query committed keys
    T->>M: Controlled recovery after liveness checks
    M->>Q: Re-dispatch only when protocol permits
    T->>B: Reconcile final output
~~~

**Expected:** replay/redelivery, if it occurs, creates zero duplicate effects. Never assert only that the manager reported completed; inspect the business DB, `JobRepository`, and broker state.

### 12.2. Exact-boundary barriers instead of lucky sleeps

If a test sleeps two seconds and kills, it has no idea where execution stood: before the writer, mid-commit, or already replying. Such tests pass only by luck.

With local JDBC transactions, register a **test-only transaction synchronization** to signal after commit:

~~~java
import org.springframework.transaction.support.TransactionSynchronization;
import org.springframework.transaction.support.TransactionSynchronizationManager;

final class TestCommitSignal {

    private final ExternalTestSignalSink sink;

    TestCommitSignal(ExternalTestSignalSink sink) {
        this.sink = sink;
    }

    void signalAfterCommit(String marker) {
        if (!TransactionSynchronizationManager.isSynchronizationActive()) {
            throw new IllegalStateException(
                    "No transaction synchronization active");
        }

        TransactionSynchronizationManager.registerSynchronization(
                new TransactionSynchronization() {
                    @Override
                    public void afterCommit() {
                        sink.emit(marker);
                    }
                });
    }
}
~~~

`ExternalTestSignalSink` is a test-harness contract. Register the callback **inside the writer's transaction** and send the signal outside the worker process to the controller. An `afterCommit` signal proves only that **that specific transaction** committed—not that metadata in another datasource or a broker ACK was persisted.

**Never ship a callback that can block indefinitely into production.** If you pause a worker at a barrier before killing it, use a test profile with a watchdog/timeout, and never hold SQL locks across the network from an uncontrolled test hook.

### 12.3. What to verify after a kill?

- The worker process genuinely exited, not merely dropped a heartbeat.
- Is `StepExecution` `STARTED`, `FAILED`, or `UNKNOWN` in the repository?
- Which business keys/versions committed?
- Does the broker hold unacked requests or orphaned replies?
- Does Worker A still hold a lease/fencing token or DB locks?
- Are snapshot checksums and partition names/ranges unchanged?
- Are any external API calls in an **unknown outcome** state?

If the repository still shows stale `STARTED`, **do not assume `JobOperator.restart` will accept it**: the framework may reject restarting a job it believes is running. Follow your recovery runbook/manager protocol after proving the old worker is dead; never edit `BATCH_*` statuses arbitrarily.

### 12.4. Testing stale workers and fencing

~~~text
t0: Worker A owns p02 and is processing.
t1: Network partition; manager misses A's heartbeat.
t2: A's lease expires; worker B acquires p02.
t3: Network heals; A resumes sending business writes.
t4: A and B can both write output without fencing.
~~~

A monotonically increasing `lease_generation` can protect ownership:

~~~sql
UPDATE partition_work_owner
SET lease_generation = lease_generation + 1,
    owner_id = :newWorker,
    lease_until = NOW() + INTERVAL '30 seconds'
WHERE snapshot_id = :snapshotId
  AND partition_key = :partitionKey
  AND lease_generation = :expectedGeneration
RETURNING lease_generation;
~~~

However, **the business writer must also check generation in the same transaction/resource** (or equivalent protocol). Updating a token in one database does not stop a stale worker from writing to another database or API. `JobRepository`'s metadata optimistic locking also does not automatically fence external effects.

## 13. Remote partitioning: testing dispatch, workers, and replies

In remote partitioning, the manager creates/orchestrates worker `StepExecution`s and sends `StepExecutionRequest`s through middleware. Workers read `ExecutionContext`/repository and **read their own partition input**. When remote requests are lost or redelivered, tests must protect identity and business output.

| Fault | Possible observation | Acceptance |
| --- | --- | --- |
| Manager fails to send request | Work never reached broker | Durable retry/dispatch evidence exists |
| Broker receives, manager times out | Work may be pending | Never blindly spawn a new `JobInstance` |
| Request delivered twice | Two workers get same request | Ownership/fencing, idempotency |
| Worker commits, ACK lost | Request may be redelivered | Zero duplicate output |
| Worker commits, reply lost | Manager unaware of outcome | Query repository + output before recovery |
| Old reply arrives after replacement | Late result from old generation | Does not overwrite newer results |
| Worker completed, manager crashes | Worker metadata `COMPLETED` | Manager restart skips finished partition |
| Worker crashes before commit | Chunk rolls back or uncommitted | Unfinished work gets processed |
| Worker crashes after commit | Output exists, reply uncertain | Replay-safe writer + reconciliation |

### 13.1. Correlation keys tests should capture

~~~text
jobInstanceId
jobExecutionId
stepExecutionId
snapshotId
partitionKey
brokerMessageId / requestId
workAttemptId
workerInstanceId
leaseGeneration
businessOperationKey
businessCommitMarker
replyMarker
~~~

`stepExecutionId` can change across restarts; **`businessOperationKey`** must remain stable across attempts/restarts of the same logical operation. Using a fresh `StepExecutionId` as an API idempotency key can accidentally issue a duplicate charge.

### 13.2. ACKs and replies do not replace business transactions

- Broker ACK means transport acknowledged delivery per protocol—it does not prove business data was reconciled.
- Worker success reply means the worker reported a status—it does not prove downstream consumers applied the business effect once.
- `StepExecution.COMPLETED` is framework metadata—it has no automatic knowledge of external API effects.
- Existing business rows do not prove the manager received the ACK/reply.

Never ACK a request immediately upon deserializing unless durable recovery state exists. Even an ACK **after commit** retains a crash-redelivery window requiring an idempotent writer. Kafka offset commits, Rabbit ACKs, and JMS session commits have distinct semantics: test against the exact broker/driver you deploy.

### 13.3. Late replies and duplicate messages

Test the manager receiving **duplicate replies** or **replies from an old-generation worker** after a replacement runs. Acceptance requires accurate partition status, matching identity/correlation, and unique business output per logical key—not strictly a single message.

While an old worker may still be active, **never re-dispatch solely on timeout**; coordinate liveness, leases, ownership, and fencing before admitting a new worker generation.

## 14. Remote chunking: the checkpoint lives at the manager

Unlike remote partitioning, remote chunking typically has **the manager read items** and emit `ChunkRequest`s; workers process/write and emit `ChunkResponse`s. Reader checkpoints and result aggregation sit at the manager; workers do not read source shards themselves.

~~~mermaid
flowchart LR
    subgraph RC["Remote chunking"]
      M1["Manager reader + checkpoint"] --> Q1["ChunkRequest"]
      Q1 --> W1["Worker processor/writer"]
      W1 --> R1["ChunkResponse"]
      R1 --> M1
    end
    subgraph RP["Remote partitioning"]
      M2["Manager partition plan"] --> Q2["StepExecutionRequest"]
      Q2 --> W2["Worker reader/process/writer + checkpoint"]
    end
~~~

### 14.1. Lost reply after worker commit

~~~text
Given:
  Manager sends chunk request #123 containing event IDs 301..400.
When:
  Worker writes 100 events + COMMIT;
  reply #123 is dropped;
  Manager times out and retries/aborts per policy.
Then:
  If #123 is resent, writer creates no duplicate effects;
  response correlation does not advance checkpoint erroneously;
  301..400 exist with accurate version/hash.
~~~

If the manager crashes before checkpointing, some already-processed chunks may be re-sent after restart. Verify **both the manager checkpoint and worker business commits**, not just queue depth.

### 14.2. Remote partitioning recovers the reader inside the worker

~~~text
Partition p02:
  snapshotId = v42
  range      = [601,901)
  reader     = deterministic ORDER BY event_id

After restart:
  partition names/ranges == original immutable plan
  snapshot checksum      == original snapshot
  output keyset p02      == [601,901)
~~~

Do not change `gridSize` or worker pod counts in a way that makes the partitioner re-slice data under new names within the same `JobInstance`. `gridSize` is a hint for the partitioner/handler, not a distributed pause/restart switch.

## 15. Testing chunk transactions and JobRepository

### 15.1. Shared local transaction resource

If repository metadata and the business writer share the same datasource/transaction manager **and** operations join that transaction:

~~~text
BEGIN chunk TX
  write business rows
  ItemStream.update(ExecutionContext)
  JobRepository updates StepExecution/context
  injected failure before COMMIT
ROLLBACK

Expected:
  No uncommitted business rows
  Checkpoint has not advanced past failed chunk
~~~

Never assume "same hostname/DB URL" means the same transaction if two independent JDBC pools/managers exist. Integration tests must inspect data and metadata after faults on real PostgreSQL.

### 15.2. Two datasources, two local commits

| Scenario | Risk | How to test |
| --- | --- | --- |
| Business committed, stale checkpoint | Replay/duplicate | Restart with idempotent writer |
| Checkpoint advanced, business uncommitted | Skip/missing | Reconciliation catches missing rows and repairs |

**An idempotent writer primarily guards against replay; it does not automatically backfill items skipped due to an ahead checkpoint.** When separating `JobRepository` and the business DB, test both inconsistency directions with dedicated recovery protocols.

### 15.3. Uncertain DB commit outcome

If the connection drops right at `COMMIT`, the client receiving an exception **is not sufficient proof of rollback**. Tests must query business keys/versions after the network fault, reconcile against checkpoints, and only then retry/reconcile. The same applies to HTTP payments: a timeout does not prove the server never charged.

### 15.4. One chunk failure does not roll back the entire partition

Chunk 11 failing does not roll back 10 previously committed chunks. A test expecting "the whole partition is empty after failure" only holds if the application implements a custom staging/commit protocol outside Spring Batch's default chunk model.

## 16. Idempotency test: same key, different payload

There are two kinds of replay:

- **Same payload/version/hash:** valid no-op, business effect not doubled.
- **Same business key with differing amount/version/hash:** data conflict; must fail/audit per policy.

Conflict reconciliation SQL:

~~~sql
SELECT s.snapshot_id, s.event_id,
       s.source_version AS expected_version,
       o.source_version AS actual_version,
       s.payload_hash AS expected_hash,
       o.payload_hash AS actual_hash
FROM source_snapshot_event s
JOIN normalized_event o
  ON o.snapshot_id = s.snapshot_id
 AND o.event_id = s.event_id
WHERE s.snapshot_id = :snapshotId
  AND (
      s.source_version <> o.source_version
      OR s.payload_hash <> o.payload_hash
      OR s.amount <> o.amount
  );
~~~

Result must be empty. Deliberately seed a conflicting row and replay; if the writer uses `DO NOTHING` without the validator raising an error, **the test FAILS**. For additive business effects (`balance=balance+amount`), use a transactional applied-event ledger or recompute facts instead of relying solely on a projection's unique key.

### 16.1. External API idempotency

~~~text
operationKey = "charge:" + invoiceId + ":" + sourceVersion
~~~

Use this formula only when invoice and source version truly identify one valid charge. On timeout, keep the **same key** or look up status—never generate a new request ID just because `StepExecutionId` changed. If the API lacks idempotency/status lookup, route `UNKNOWN` outcomes to reconciliation/manual review rather than unconditional retry.

### 16.2. Outbox and inbox fault test

~~~text
1. Worker writes business row + outbox event in the same JDBC TX.
2. COMMIT.
3. Dispatcher publishes message.
4. Kill dispatcher before marking SENT.
5. Dispatcher restarts and re-publishes event.
6. Consumer inbox/dedup yields exactly one logical business effect.
7. Audit attempts may be >1 while final state is exact.
~~~

An outbox guarantees durable intent to send, not that the broker sees only one message; test by **final business effect**.

## 17. Testing concurrency and resource pools during recovery

| Run | Partitions P | Active workers C | Chunk K | Fault | Acceptance |
| --- | ---: | ---: | ---: | --- | --- |
| A | 4 | 1 | 100 | None | Clean reference |
| B | 4 | 2 | 100 | p02 fail once | Clean restart |
| C | 4 | 4 | 100 | p02 fail once | Zero races |
| D | 4 | 4 | 25 | Writer transient | Accurate retry/rollback |
| E | 4 | 4 | 300 | Worker hard kill | Accurate recovery |
| F | 8 | 4 | 100 | p07 skew/slow | Manager waits properly |
| G | 16 | 4/8 | 100 | Lost ACK/reply | Accurate dedup/fencing |
| H | 8 | 8 | 100 | Hikari max=3 | Bounded fail/backoff |
| I | 16 | 8 | 100 | Redelivery burst | Output invariant holds |
| J | 16 | 8→2 | 100 | Restart with lower C | Plan unchanged |
| K | 16 | 2→8 | 100 | Restart with higher C | Plan unchanged |

These numbers are test configurations, not throughput measurements. Vary `C` while holding `P`/`K` constant to isolate variables; `gridSize` does not necessarily equal active threads.

### 17.1. What to measure during worker restart?

- Committed unique items/s, not just `readCount` or total attempts.
- Max/p95 partition duration and stragglers.
- Retry attempts, rollbacks, `StepExecution` failures.
- `JobRepository` update latency and optimistic-lock conflicts.
- Hikari active/pending counts and connection acquire/hold p99.
- Broker ready/unacked/replies/redeliveries.
- CPU throttling, heap/RSS/GC, pod restart counts.
- Mean time to recovery, reconciliation duration, SLA buffer.
- Business duplicate/missing/conflict keys.

### 17.2. Tests must not pass via infinite retries

A worker hitting Hikari timeouts must never loop infinitely until it "luckily" passes when the DB recovers. Tests must enforce deadlines, bounded retry budgets, explicit failure reporting, and durable work ownership. When DB capacity runs out, never `skip` required business items just to hit `COMPLETED`.

### 17.3. Never assert overly tight wall-clock thresholds on CI

`assertTrue(jobFinishedUnder2Seconds)` easily flakes across CI environments. Use timeouts wide enough to catch deadlocks/hangs, benchmark performance over multiple trials, and evaluate p95/p99/throughput in controlled environments. **Data correctness is a hard gate**; performance thresholds are separate calibrated criteria.


## 18. Bidirectional SQL oracle: missing, extra, and bad payloads

A test asserting only `COUNT(*) = 1200` misses "missing event 850 while extra event 2000 appeared". Check at least three angles: **missing**, **extra**, and **content mismatch**.

### 18.1. Missing business keys

~~~sql
SELECT s.event_id
FROM source_snapshot_event s
WHERE s.snapshot_id = :snapshotId

EXCEPT

SELECT o.event_id
FROM normalized_event o
WHERE o.snapshot_id = :snapshotId;
~~~

Result must be empty after restart completes. PostgreSQL `EXCEPT` performs set difference (deduplicating by default), so maintain unique output constraints and separate duplicate tests.

### 18.2. Extra business keys

~~~sql
SELECT o.event_id
FROM normalized_event o
WHERE o.snapshot_id = :snapshotId

EXCEPT

SELECT s.event_id
FROM source_snapshot_event s
WHERE s.snapshot_id = :snapshotId;
~~~

Result must also be empty. A unique output key does not prevent an event **outside the snapshot** from being written mistakenly.

### 18.3. Mismatched versions, hashes, and amounts

~~~sql
SELECT s.event_id,
       s.source_version AS expected_version,
       o.source_version AS actual_version,
       s.payload_hash AS expected_hash,
       o.payload_hash AS actual_hash
FROM source_snapshot_event s
JOIN normalized_event o
  ON o.snapshot_id = s.snapshot_id
 AND o.event_id = s.event_id
WHERE s.snapshot_id = :snapshotId
  AND (
       s.source_version <> o.source_version
       OR s.payload_hash <> o.payload_hash
       OR s.amount <> o.amount
  );
~~~

Result must be empty for an immutable source. `amount` is PostgreSQL `NUMERIC(18,2)` in the fixture, avoiding binary floating-point comparisons without tolerance policies.

### 18.4. Duplicates and output versions

~~~sql
SELECT snapshot_id, event_id, COUNT(*) AS copies
FROM normalized_event
WHERE snapshot_id = :snapshotId
GROUP BY snapshot_id, event_id
HAVING COUNT(*) > 1;
~~~

With a proper primary key, this query returns zero rows; that proves the constraint works, **not that the writer was never invoked twice**. To verify replay attempts, use a test audit log outside business outputs without letting the audit alter transaction semantics.

### 18.5. JUnit oracle with JdbcTemplate

~~~java
import java.util.List;
import org.springframework.jdbc.core.JdbcTemplate;

import static org.junit.jupiter.api.Assertions.assertTrue;

final class SnapshotReconciliation {

    static void assertNoMissingOrExtra(
            JdbcTemplate jdbc, String snapshotId) {

        List<Long> missing = jdbc.queryForList(
                """
                SELECT event_id
                FROM source_snapshot_event WHERE snapshot_id = ?
                EXCEPT
                SELECT event_id
                FROM normalized_event WHERE snapshot_id = ?
                """,
                Long.class, snapshotId, snapshotId);

        List<Long> extra = jdbc.queryForList(
                """
                SELECT event_id
                FROM normalized_event WHERE snapshot_id = ?
                EXCEPT
                SELECT event_id
                FROM source_snapshot_event WHERE snapshot_id = ?
                """,
                Long.class, snapshotId, snapshotId);

        assertTrue(missing.isEmpty(),
                () -> "Missing event IDs: " + missing);
        assertTrue(extra.isEmpty(),
                () -> "Extra event IDs: " + extra);
    }
}
~~~

Production oracles also verify versions/hashes/amounts and external effects. Run the oracle **after the initial failure** against the expected partial state, and **after the successful restart** against the expected complete state.

### 18.6. Clean reference must not contaminate failure tests

Run clean references in an **isolated database/schema** or under a distinct output revision namespace. Never let a clean reference and a fail/restart test both write to an unversioned `normalized_event(snapshotId,eventId)` output; if results already exist, the restart test could falsely pass even if it wrote nothing.

## 19. Verifying partial commits before restarting

With the 4 partitions × 300 records fixture, chunk 100, and `p02` failing at event 850:

| Partition | Key range | Initial status | Committed rows |
| --- | --- | --- | ---: |
| p00 | [1,301) | COMPLETED | 300 |
| p01 | [301,601) | COMPLETED | 300 |
| p02 | [601,901) | FAILED | 200 (601–800) |
| p03 | [901,1201) | COMPLETED | 300 |
| **Total** | 1–1200 | Job FAILED | **1100** |

With a **local partition handler** waiting for all tasks to finish, these are the exact expected numbers. With remote workers potentially still in-flight, verify liveness and wait for true terminal states before asserting.

### 19.1. SQL verifying partial state

~~~sql
SELECT COUNT(*) AS already_committed
FROM normalized_event
WHERE snapshot_id = :snapshotId;

SELECT COUNT(*) AS p02_committed
FROM normalized_event
WHERE snapshot_id = :snapshotId
  AND event_id >= 601 AND event_id < 901;

SELECT COUNT(*) AS uncommitted_chunk_rows
FROM normalized_event
WHERE snapshot_id = :snapshotId
  AND event_id >= 801 AND event_id < 901;
~~~

Expected: `already_committed=1100`, `p02_committed=200`, and `uncommitted_chunk_rows=0`. If a rolled-back chunk still shows 1–99 rows, the writer may not be participating in the business transaction or the fault fired at a different point than intended.

### 19.2. Identity and skipping completed partitions

~~~text
first.JobInstanceId   == restarted.JobInstanceId
first.JobExecutionId  != restarted.JobExecutionId
partition names       == original plan names
completed p00,p01,p03 do not re-execute by default
failed p02 resumes/replays safely
~~~

To prove completed partitions did not re-execute, check both **metadata history** and **test-only writer attempts** in the second `JobExecution`. If `allowStartIfComplete(true)` or a custom splitter policy is enabled, expectations differ; explicitly document that configuration in the test case.

## 20. Failure tests to include in CI and staging

### 20.1. Input file/source drift

Worker `p02` fails after two chunks; before restart, the test replaces the file at the same URI with different content/checksum. Expected: the manifest checksum/version guard **fails closed**, without reading an old offset on a new file or publishing. In production, use immutable object versions/URIs rather than relying solely on post-overwrite checksums.

### 20.2. Partition plan drift

~~~text
Before: p02 -> [601,901)
After:  p02 -> [551,851)
~~~

If restart applies `p02`'s old checkpoint onto the new range, items can duplicate or drop. Tests must detect the mismatch rather than auto-repartitioning the old `JobInstance`. To apply a new shard plan, create a separate revision/`JobInstance` per reprocessing policy.

### 20.3. Worker A still alive when manager dispatches B

Simulate a network partition blocking A's heartbeats to the manager while A can still write to the DB. After lease timeout, the manager assigns `p02` to B. The writer must reject stale generations, or idempotency + reconciliation must ensure accurate business effects. If JDBC rows are unique while HTTP payments are unprotected, the test **FAILS**.

### 20.4. Manager crashes while workers still run

The manager JVM dies while worker A is still processing. Recovery must not launch worker B merely because stale manager metadata says `STARTED`. Tests must verify liveness, ownership, and A's commit rights before re-dispatching.

### 20.5. JobRepository DB outage

Block repository updates while the business writer stays healthy. Check `StepExecution` status, dirty `ExecutionContext`, partial business effects, unknown outcomes, and the recovery protocol. Never call the job `COMPLETED` simply because business rows exist in the database.

### 20.6. Duplicate and reordered messages

Inject duplicate `StepExecutionRequest` or chunk requests; deliver replies to the manager in reverse order. Test correlation IDs, generations, and idempotency; never treat "last reply wins" as valid because an old worker's reply can arrive late.

### 20.7. Timeout after external side effect

A fake payment API records a charge and drops its response. The worker restarts and retries with the same stable operation key. The test must assert **one logical charge**, not merely one HTTP attempt. If the API does not support idempotency/status lookup, the workflow needs reconciliation/manual review for uncertain outcomes.

## 21. Reducing flakiness: deterministic orchestration

Concurrency bugs may not trigger on a single CI run; yet tests built on random sleeps also produce false failures.

### 21.1. Use barriers with deterministic checkpoints

- `CountDownLatch`/`Phaser` for local JVMs.
- Test-only endpoints/DB markers for multi-process workers.
- Fault proxies to delay/drop packets on targeted request IDs.
- `TransactionSynchronization.afterCommit` to record markers **after local business commits**.
- Broker interceptors to drop targeted replies deterministically.
- Unique snapshots/job parameters/test IDs to prevent cross-test contamination.

### 21.2. Every scenario needs explicit deadlines

~~~text
maxJobStartWait
maxWorkerReadyWait
maxFaultMarkerWait
maxJobTerminationWait
maxRecoveryWait
maxReconciliationWait
~~~

Never use `Thread.sleep(60000)` assuming a Job finished. Poll with a bounded deadline, and on timeout capture diagnostics: `JobExecution`/`StepExecution` statuses, committed rows, pool pending counts, and broker lag.

### 21.3. Isolation and cleanup

- Give each test its own schema/test DB or snapshot/output namespace.
- Commit source fixtures before concurrent worker threads read them.
- Never let rollback-only `@Transactional` test annotations mask commit behavior.
- Reset fail gates, clocks/correlations, and fault hooks between test cases.
- Never edit/delete `BATCH_*` metadata in shared environments.
- In multi-process tests, clean up worker processes/containers/broker subscriptions by test ID.
- Never enable infinite auto-retries in tests; fail with a clear message on deadline expiry.

### 21.4. Reproducing via seeds

For stress/property-based tests, log the random seed, snapshot manifest, partition plan, fault markers, and execution IDs. Run many seeds for broad coverage while always preserving the ability to **reproduce a failing seed**. Evaluate p99 performance thresholds in stable environments rather than asserting tight wall-clock limits on shared CI.


## 22. Tiered test suites in CI/CD

Not every fault test must run on every pull request, yet every release needs evidence matching the architecture's risk profile.

| Execution tier | When it runs | Minimum test suite | Acceptance |
| --- | --- | --- | --- |
| Unit | Every PR | Partition planner, key uniqueness, snapshot hashes, idempotency classification | Deterministic, fast, DB-free |
| Local Spring Batch integration | Every PR or merge | PostgreSQL, 4 partitions, fail-once `p02`, `JobOperator.restart`, SQL oracles | Final output matches snapshot, metadata accurate |
| Transaction fault suite | Nightly / critical merges | Pre-commit, deadlocks, rollbacks, uncertain commits | Zero partial data; unknown outcomes reconciled |
| Remote multi-process | Nightly | Worker kills, lost ACKs/replies, duplicate requests, stale workers | Zero duplicate business effects, verified recovery |
| Load/concurrency | Nightly or release candidate | C=1/2/4/8, skew, pool pressure | Output invariant holds, clear timeouts/budgets |
| Chaos/staging | Before major releases | Pod kills, broker outages, metadata DB outages, rolling updates | SLA/recovery/operability meet runbook |

### 22.1. Test naming and reporting

Name tests by **fault boundary + expected recovery**, rather than generic `testRestartWorks`:

~~~text
workerRestart_whenProcessorFailsBeforeCommit_resumesFromCheckpoint
workerRestart_whenBusinessCommittedAndReplyLost_dedupesReplay
workerRestart_whenMetadataAheadOfBusiness_detectsMissingKeys
workerRestart_whenManagerDiesAfterWorkerComplete_skipsFinishedPartition
workerRestart_whenStaleWorkerReturns_rejectsOldFenceToken
workerRestart_whenSnapshotChanges_failsClosed
workerRestart_whenPoolExhausted_preservesDurableWork
~~~

Each test report should include:

- Test scenario ID, seed/fixture version, snapshot checksum.
- Initial/restarted `JobInstanceId` and `JobExecutionId`s.
- Partition keys and statuses before/after failure.
- Fault marker and exact injection timing.
- Committed business row counts before/after.
- Missing, extra, and mismatch counts.
- Retry/redelivery/ACK/reply attempts.
- Liveness/fencing results.
- Recovery duration and pass/fail decision.

### 22.2. Pass/fail conventions

**PASS only when** all of the following hold:

1. The intended fault actually fired at the right marker.
2. Initial execution/worker statuses reflect the fault per contract.
3. `JobInstance` identity and immutable partition plan were preserved.
4. Completed partitions did not re-execute contrary to policy.
5. The business DB contains zero partial uncommitted chunk rows.
6. Retries/restarts stayed bounded without hanging.
7. Missing/extra/mismatch SQL oracles are all empty after the final run.
8. External business effects were not duplicated.
9. No stale worker/lease was permitted to commit.
10. Resource pools/broker queues are released or have a durable recovery owner.

A run that failed to trigger the fault (because execution never reached the marker) is an **invalid/failed test**, never counted as PASS just because the Job took the clean path.

### 22.3. Evaluating flaky tests

If a test fails 1 in 100 runs, do not immediately blame "slow CI". Capture seeds, chronologies, worker process states, DB transaction markers, and broker delivery IDs. If failure depends on thread interleaving, it may be a real race condition needing a fix.

Conversely, if a test asserts a millisecond threshold unrelated to correctness, separate performance benchmarks from functional restart assertions and use generous, evidence-backed deadlines.

## 23. Runbook when worker restart fails in production

When a production job processing large datasets loses a worker mid-run, prioritize **diagnosing commit scope and ownership** before restarting.

### 23.1. Gathering evidence

1. Record `JobInstanceId`, `JobExecutionId`, worker `StepExecutionId`, `partitionKey`, `snapshotId`, timestamp, and deployment version.
2. Determine whether the worker died or merely lost contact; save pod/container exit reasons, logs, and heartbeats.
3. Inspect `JobRepository` `BatchStatus`, `ExitStatus`, start/end/last-updated timestamps, and rollback/commit counts.
4. Inspect reader `ExecutionContext` and immutable source manifest.
5. Query the business DB: source/target keys, source versions/hashes, and committed chunk ranges.
6. Inspect HTTP/broker/outbox: request IDs, ACK/reply statuses, and external idempotency keys.
7. Check Hikari pending counts, DB lock waits, CPU/memory, and broker lag to locate the root cause.
8. If status is stale `STARTED`, verify no active worker is still writing before taking recovery actions.

### 23.2. Deciding recovery

9. If it was purely a retriable transient error and the Step is `FAILED`, fix the dependency and evaluate restarting the **same `JobInstance`**.
10. If business commit outcomes are uncertain, reconcile DB/external systems before retrying.
11. If the metadata checkpoint is behind, ensure writers are idempotent on replay.
12. If the checkpoint is ahead while business output is missing, perform controlled repair/reprocessing from the immutable snapshot rather than restarting blindly from the old cursor.
13. If source checksums or partition manifests changed, **fail closed** and plan a new revision.
14. If a stale worker is still alive, coordinate lease/fencing/termination before dispatching a replacement.
15. If a remote reply was lost, inspect worker results/`JobRepository` rather than unconditionally sending a fresh request.
16. If a service is overloaded, reduce concurrency/admission; never add workers to "recover faster".

### 23.3. Restart and acceptance

17. For an eligible `JobInstance`, call `JobOperator.restart(failedOrStoppedExecutionId)` per procedure; never inject a new identifying `run.id`.
18. Monitor `StepExecution`s per partition and timeout/retry budgets.
19. Confirm already-`COMPLETED` partitions did not re-run against policy.
20. Run missing/extra/mismatch SQL oracles against the snapshot/reference version.
21. Reconcile external effects/outbox/inbox and source totals.
22. Publish outputs only once quality gates PASS.
23. Record root cause, reproducible fault markers, regression tests, and capacity/fencing updates.

### 23.4. Things to strictly avoid

Never run SQL to edit `BATCH_STEP_EXECUTION.STATUS` to force a Step `COMPLETED` or `FAILED`. Never delete committed chunk rows without an approved rewind/checkpoint migration. Never start a new `JobInstance` merely to dodge `JobRestartException`. Never kill all worker pods on a lost manager reply without understanding in-flight transactions. Never allow unbounded retries on side-effecting APIs.

## 24. Common misconceptions

| Claim | Correction |
| --- | --- |
| "Worker restart just means spawning a new Thread." | Must consider `JobInstance`/`StepExecution`/checkpoints and durable work. |
| "Job `COMPLETED` after restart means output is accurate." | Requires missing/extra/hash/version and side-effect oracles. |
| "Throwing an exception is equivalent to killing the JVM." | Exceptions run cleanup/metadata; process kills do not. |
| "One chunk failure rolls back the entire partition." | Previously committed chunks remain persisted. |
| "`retryLimit(3)` means the job restarts three times." | In-step retry differs from Job restart. |
| "Change `run.id` to rerun the same `JobInstance`." | A new identifying `run.id` creates a different `JobInstance`. |
| "`StepExecutionId` must stay identical across restarts." | New `StepExecution`s can get new IDs; partition names stay stable. |
| "`gridSize` equals worker thread count." | Partitioning hints differ from executor/remote concurrency. |
| "`@StepScope` reader gives every chunk thread its own instance." | Scope is per `StepExecution`, not per thread. |
| "A `COMPLETED` partition must always rerun when manager fails." | Splitters normally skip completed partitions by default. |
| "Same DB URL means same transaction." | Separate datasources, managers, or physical connections may exist. |
| "If commit throws, it definitely rolled back." | Outcome may be uncertain when connections drop near commit. |
| "Having a checkpoint is enough to prevent duplicates." | Metadata can lag behind business commits. |
| "Idempotent upsert fixes missing items from an ahead checkpoint." | It only protects replays; reconciliation is still needed. |
| "`ON CONFLICT DO NOTHING` guarantees identical payloads." | Requires source version/hash conflict checking. |
| "Unique output rows mean the writer was called only once." | It may run multiple times while the DB deduplicates. |
| "Worker missed ACK means DB didn't commit." | It may have committed and then lost reply/ACK. |
| "Duplicate broker reply is an error that must fail the job." | Protocols must correlate/deduplicate without doubling effects. |
| "Manager stop means remote workers stopped." | Old workers may still be alive and committing. |
| "Metadata optimistic locking stops stale HTTP calls." | Requires dedicated business fencing/idempotency. |
| "Sleeping 5 seconds before killing is deterministic." | Use barriers/hooks at exact fault boundaries. |
| "Changing partition ranges on restart is harmless." | Checkpoints are bound to old partition identities. |
| "Matching `COUNT` is enough." | Missing and extra records can cancel out. |
| "Hikari exhausted means skip records to keep the job green." | Capacity failures are not business skips. |
| "Remote tests must always produce exactly one message." | At-least-once can redeliver; verify business effects. |
| "`STARTED` after hard kill means the worker is alive." | Status may be stale because the worker died before updating the repo. |
| "Infinite retries help jobs self-heal." | Causes retry storms, SLA breaches, and potential double side effects. |

## 25. Worker restart pre-acceptance checklist

- [ ] Test scope clarifies local partitioning, multi-threaded step, remote partitioning, or remote chunking.
- [ ] Snapshot IDs, input rows, versions, and hashes are immutable.
- [ ] Partition keys and ranges remain unchanged across restarts.
- [ ] `JobInstance` identifying parameters remain unchanged.
- [ ] First run confirms the fault marker genuinely fired.
- [ ] Local fail-once test distinguishes in-execution retry from restarting a new `JobExecution`.
- [ ] Source fixtures and business outputs are isolated across test cases.
- [ ] `@SpringBatchTest` uses real repository/transaction managers, not full mocks.
- [ ] Test DB uses the same vendor as production for critical transaction/locking tests.
- [ ] Worker reader `ItemStream`/`ExecutionContext` saves and restores state validly.
- [ ] Readers/writers share zero non-thread-safe mutable state.
- [ ] Prior committed chunks remain intact; rolled-back chunks leave zero partial writes.
- [ ] Completed partitions do not re-run contrary to policy.
- [ ] Failed partitions eventually complete with accurate output.
- [ ] Writer is idempotent by stable business key/version/operation.
- [ ] Conflicting payload replays are detected, never silently ignored.
- [ ] Missing/extra/mismatch SQL oracles all PASS.
- [ ] If metadata and business DB use separate resources, both checkpoint-ahead and checkpoint-behind are tested.
- [ ] Hard-kill tests are not equated with exception injection.
- [ ] Worker liveness/lease/fencing is tested when manager loses connectivity.
- [ ] Broker duplicates/redeliveries and lost ACKs/replies are tested.
- [ ] Remote chunking and partitioning have oracles matching their reader checkpoint location.
- [ ] Side-effecting APIs use stable idempotency keys across restarts.
- [ ] Outbox crash between publish and SENT causes zero double consumer effects.
- [ ] Resource saturation loses no durable work.
- [ ] Retry budgets, deadlines, and timeouts are finite to prevent hangs.
- [ ] Stale `STARTED` metadata has a recovery runbook, never ad-hoc SQL edits.
- [ ] Concurrency levels C=1/2/4/8 produce identical output to reference.
- [ ] CI records snapshot hashes, execution IDs, partition statuses, and fault markers.
- [ ] Business results are never published until reconciliation passes.
- [ ] SLA/recovery times and resource headroom are verified in staging.

## 26. Self-check questions

1. How do worker `StepExecution`, `JobExecution`, and `JobInstance` differ?
2. Why does restarting with identical identifying parameters differ from adding a new `run.id`?
3. After worker `p02` fails at event 850, are `p02`'s two previously committed chunks rolled back?
4. In the 4×300-item fixture, if `p02` committed 200 items while the other partitions completed, what is the total row count after failure?
5. With chunk size 100 and event 850 in `p02`, which chunk rolls back when the processor throws?
6. Why doesn't "throwing inside `ItemWriter`" prove safety under `SIGKILL`?
7. What causes `StepExecution.STARTED` to become stale after a hard kill?
8. Which artifacts must stay stable when restarting a partition?
9. Why shouldn't you assert identical `StepExecutionId`s across restarts?
10. What does `PartitionNameProvider` help with, and does it itself distinguish failed partitions?
11. What are `JobLauncherTestUtils`/`@SpringBatchTest` used to test?
12. Why should integration tests run real PostgreSQL rather than mocking the repository alone?
13. Why avoid rollback-only `@Transactional` on a test method with concurrent workers?
14. When the DB commits but the checkpoint remains stale, what is the risk?
15. When the checkpoint advances while the business DB rolls back, does an idempotent writer fix it automatically?
16. Why isn't `ON CONFLICT DO NOTHING` enough to check payload conflicts?
17. Why don't unique output rows prove the writer was invoked only once?
18. What does bidirectional SQL `EXCEPT` verify?
19. Why is `COUNT(*)=expected` alone insufficient?
20. Why are explicit fail markers and deadlines required when killing processes?
21. Worker reply lost after DB COMMIT: may the manager immediately dispatch a new request?
22. Does lease expiry mean the old worker is definitely dead?
23. How does a lease/fencing token differ from an idempotency key?
24. Where do remote chunking and remote partitioning store reader checkpoints?
25. Why might a `COMPLETED` worker not need to re-run when the manager `FAILED`?
26. What is expected in an outbox publisher crash-after-publish-before-SENT test?
27. When testing concurrency at C=1 and C=8, which variables must stay constant for fair comparison?
28. Should an exhausted Hikari pool be treated as a business skip?
29. Does `retryLimit(3)` limit the number of restarts across multiple `JobExecution`s?
30. When metadata remains `STARTED` after a hard kill, why not edit status via SQL?
31. Which signals distinguish a worker slowed by the DB connection pool from a CPU-bound worker?
32. Why doesn't a `COMPLETED` happy-path test replace reconciliation/quality gates?

**Answer key:** (1) `JobInstance` is logical identity; `JobExecution` is one run attempt; worker `StepExecution` is per step/partition. (2) A new identifying `run.id` can create a new instance. (3) No, prior chunk commits are durable. (4) 1100. (5) Chunk 801–900. (6) Throwing runs cleanup/metadata; killing does not. (7) Process died before updating status. (8) Snapshot, partition name/range, identifying params, and business key. (9) New execution IDs can change. (10) Stable partition names; splitter/repository determine restart. (11) Launching/testing Jobs in a Spring Batch context. (12) Real transactions, locking, and checkpoint persistence. (13) Fixtures may be invisible and commit behavior is masked. (14) Risk of replay/duplicates. (15) No, requires reconciliation/repair. (16) Silently ignores same key with differing payload. (17) DB constraints deduplicate despite multiple attempts. (18) Missing and extra rows. (19) Missing/extra rows can cancel out. (20) Pinpoints exact fault boundary and avoids flaky tests. (21) No, requires status/liveness/ownership and idempotency. (22) No. (23) Local ownership rights vs. preventing duplicate downstream effects. (24) Manager in remote chunking; worker in remote partitioning. (25) Standard splitters skip completed workers by default. (26) At-least-once publish, consumer deduplication. (27) Snapshot, plan, and business rules. (28) No, preserve durable work. (29) No. (30) Can break version/context/actual output consistency. (31) Hikari pending/acquire/locks vs. CPU usage/throttling. (32) Job status does not prove keysets, hashes, or external effects.

## References

- [Spring Batch Reference 5.2 — Testing](https://docs.spring.io/spring-batch/reference/5.2/testing.html): `@SpringBatchTest`, `JobLauncherTestUtils`, and test scoping.
- [Spring Batch Reference 5.2 — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/5.2/scalability.html): local/remote partitioning, `Partitioner`, `gridSize`, and `StepExecution`s.
- [Spring Batch Reference 5.2 — Configuring a Step for Restart](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing/restart.html): `ItemStream`, `ExecutionContext`, and checkpoints.
- [Spring Batch Reference 5.2 — Job Metadata](https://docs.spring.io/spring-batch/reference/5.2/job/advanced-meta-data.html): `JobInstance`/`JobExecution` and `JobOperator` lifecycle.
- [Spring Batch Reference 5.2 — Retry Logic](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing/retry-logic.html): fault-tolerant retries and error classification.
- [Spring Batch Reference 5.2 — JobRepository](https://docs.spring.io/spring-batch/reference/5.2/job/configuring-repository.html): metadata persistence and transaction isolation.
- [Spring Batch Reference 5.2 — Spring Batch Integration](https://docs.spring.io/spring-batch/reference/5.2/spring-batch-integration.html): remote chunking/partitioning integration patterns.
- [Spring Batch API 5.2 — JobOperator](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/launch/JobOperator.html): `restart` and operations.
- [Spring Batch API 5.2 — JobLauncherTestUtils](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/test/JobLauncherTestUtils.html): launching Jobs and Steps in integration tests.
- [Spring Batch API 5.2 — JdbcCursorItemReaderBuilder](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/item/database/builder/JdbcCursorItemReaderBuilder.html): JDBC readers and checkpoints.
- [Spring Framework — Transaction Synchronization](https://docs.spring.io/spring-framework/reference/data-access/transaction.html): transaction boundaries and callback semantics.
- [Testcontainers — PostgreSQL Module](https://java.testcontainers.org/modules/databases/postgres/): real PostgreSQL in integration tests.
- [PostgreSQL — INSERT / ON CONFLICT](https://www.postgresql.org/docs/current/sql-insert.html): idempotent inserts and conflict behavior.
- [PostgreSQL — Set Operations](https://www.postgresql.org/docs/current/queries-union.html): `EXCEPT` for checking missing/extra keys.

**Core takeaway:** **Testing worker restart is not merely making a worker `FAILED` and verifying the Job ends `COMPLETED` after restart.** Lock down **`JobInstance` + immutable snapshot + partition plan**, inject faults at **transaction and delivery boundaries**, verify metadata and worker ownership, and reconcile **missing records, extra records, payload/version conflicts, and external side effects**. Local tests prove checkpoints and rollbacks; hard-kill and remote tests expose lost ACKs/replies and stale workers. Only when **post-restart output equals the clean reference, zero business effects are lost or duplicated, and recovery stays within resource/SLA budgets** should worker restart be considered safe for scaling workloads.
