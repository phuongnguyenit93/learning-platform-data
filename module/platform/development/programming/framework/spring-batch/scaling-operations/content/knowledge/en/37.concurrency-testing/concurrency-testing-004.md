# Testing remote partitioning in Spring Batch

## 1. A job reports COMPLETED yet data is still missing: what did testing miss?

A batch job importing 2 million transactions is split into 16 partitions. The manager dispatches requests through a broker to four workers, each handling multiple partitions. In sequential testing, everything succeeds. In production, however, a situation occurs: worker A commits a chunk and then loses connectivity; the broker redelivers the request, and worker B picks it up while A has not completely stopped. Eventually the manager reports `COMPLETED`, `writeCount` looks plausible, yet the report contains one transaction added twice and another skipped.

The key insight: **remote partitioning is not merely running multiple threads**. It is a protocol across **the manager, broker/transport, workers, shared `JobRepository`, and business data store**, each with independent failure boundaries. Proper testing must verify **both coordination progress and data correctness**, including duplicates, out-of-order messages, timeouts, restarts, and crashes between commit and ACK boundaries.

The **"Test remote partitioning"** lesson belongs to the **Testing concurrency** chapter of the `SPRING_BATCH_SCALING_OPERATIONS` module. The module teaches how to scale Spring Batch for large workloads via multi-threaded steps, parallel steps, partitioning, and distributed models, alongside bottleneck measurement, thread safety, retry/restart, and operating according to real resource constraints.

After this lesson, you can:

1. Distinguish `Partitioner` unit tests, worker step tests, broker/metadata integration tests, and multi-process end-to-end tests.
2. Create **deterministic** fixtures to verify that partitions cover all data, do not overlap, and have stable restart checkpoints.
3. Verify the manager receives outcomes from the **actual `StepExecution`s**, rather than merely counting reply messages.
4. Simulate worker crashes, lost ACKs/replies, redelivery, delayed requests, slow workers, and manager/broker/DB outages.
5. Design idempotent writers, detect payload-mismatched duplicates, and reconcile business keys after restarts.
6. Use barriers/latches, fault injection, tracing, and Testcontainers to construct reproducible race scenarios.
7. Distinguish business logic bugs from deadlocks, pool starvation, network partitions, and the manager mistakenly thinking a worker has stopped.
8. Build a test matrix, quality gates, and runbook for remote partitioning before going to production.

**Example scope:** Java 17+, Spring Batch 5.2.x, Spring Integration messaging, JUnit 5, AssertJ, Spring Batch Test, Testcontainers, PostgreSQL, and a suitable request/reply-capable broker. The examples explicitly mark **reusable component code** and **topology pseudocode**; exact integration/serialization APIs depend on the Spring Batch 5.x/6.x and Spring Integration versions used and must be verified in your project. Do not treat the examples as a production-ready system runnable by copying a single class.

## 2. What does remote partitioning actually exchange?

In remote partitioning, the manager creates multiple **worker `StepExecution`s**, each with its own `ExecutionContext`; requests sent to workers reference the corresponding execution. A worker **loads the existing execution from the shared metadata repository**, runs the worker step, and writes status/metrics back to `JobRepository`. The manager must wait for and aggregate worker execution statuses using a reply mechanism or repository polling appropriate to the configuration/version.

~~~mermaid
sequenceDiagram
    participant M as Manager / partition step
    participant J as Shared JobRepository
    participant Q as Broker request/reply
    participant W as Remote worker
    participant D as Business database
    M->>J: Create JobExecution + partition StepExecutions
    M->>Q: Dispatch StepExecution requests
    Q->>W: Deliver request
    W->>J: Load StepExecution + ExecutionContext
    W->>D: Read / process / write / chunk commit
    W->>J: Persist StepExecution status + checkpoint
    W-->>Q: Reply / completion message (if topology uses replies)
    Q-->>M: Reply or manager polls state
    M->>J: Aggregate worker executions
    M-->>J: Manager step/job final status
~~~

**Boundaries to distinguish:**

| Concept | What it tells you | What it **does not** tell you |
|---|---|---|
| Request published | Manager sent a message to transport per its acknowledgment | Worker started, processed accurately, or committed |
| Broker ACK | Message handled per broker contract/ACK mode | Business DB and `JobRepository` committed atomically together |
| Reply received | Manager received a signal from worker/transport | Reply is not late, duplicate, or from an old attempt |
| `StepExecution.BATCH_STATUS=COMPLETED` | Metadata recorded worker step completion | External non-DB/broker side effects are exactly-once |
| `ExitStatus` | Exit code used for flow/transitions | Always equals `BatchStatus` or is aggregated accurately from reply count alone |
| Job `COMPLETED` | Orchestration flow reported completion per config | Exact business key set is accurate if writer is not idempotent |
| Business output reconciled | Data satisfies checked invariants | Future infrastructure failures cannot occur |

### 2.1. Distinguishing three commonly confused models

| Model | Who reads items? | Unit dispatched to worker | Primary test focus |
|---|---|---|---|
| **Remote partitioning** | Worker reader via its own `ExecutionContext` | Worker `StepExecution` / partition | Partition boundaries, shared repository, restart, and dispatch |
| **Remote chunking** | Manager reads; workers process/write chunks | Item chunk/message | Payload/chunk accuracy, ACK/replay, manager reader checkpoint |
| **Remote step (Spring Batch 6.x)** | One logical step runs on a remote worker | Remote step execution, not auto-split into N partitions | Placement, shared metadata, execution lifecycle |

Do not use a remote chunking test to conclude remote partitioning is correct: the two models have **different reader locations, checkpoints, and state ownership**.

### 2.2. Questions you must answer before writing tests

- Do the manager and workers point to the **same `JobRepository`**, same schema, and same metadata table structure?
- What **execution identifying reference** (`jobExecutionId`, `stepExecutionId`, `stepName`) does the request carry for your transport/version?
- Are partition names and `ExecutionContext` keys deterministic for restart?
- How many executions can a worker process concurrently? What are broker prefetch/consumer concurrency and pool budgets?
- Does the manager require replies or have a shared-repository polling strategy? How are timeouts and aggregation handled?
- **Which component** is responsible for message retries, ACKs, dead-lettering, and duplicate detection?
- Can worker A still be alive when worker B receives a redelivery of the same request?
- Are business writes idempotent **by event/business key**, even when metadata and the broker are not in the same transaction?

Never build tests assuming "the broker guarantees exactly-once" without end-to-end evidence across database commits, metadata state, ACKs, and replay.

## 3. Choosing a test oracle: which states and data must be verified?

A **test oracle** is the set of conditions determining whether a run passed or failed. A remote partitioning test needs at least three layers:

### 3.1. Orchestration (control plane)

- `JobExecution` ends with the expected `BatchStatus`/`ExitStatus`.
- The manager step knows the **exact set of worker partitions** that were created.
- Each worker `StepExecution` has the appropriate status: completed, failed, stopped, or retried/restarted.
- Do not count duplicate results from one execution as two completed partitions.
- A late reply from an old failed execution/attempt **must not** alter the status of a newer execution.
- Do not leave a partition stuck in `STARTED` indefinitely when a worker vanishes, unless it is an explicitly monitored recovery-pending state.

### 3.2. Data (data plane)

- Deterministic input set from an immutable snapshot.
- Partitions **neither miss records nor overlap unexpectedly**.
- Each valid business key appears once in the logical result, or follows a defined update/aggregation policy.
- Output content/amounts/checksums match accepted inputs.
- Duplicate delivery or restart **produces no extra business effect**.
- If skipping/filtering is enabled, the expected set must reflect the **approved policy** rather than silently relaxing invariants to make tests green.

### 3.3. Infrastructure and resilience

- Crashes, timeouts, DB outages, and broker redelivery do not produce a "false-positive success" job.
- Connection pools, transactions, locks, and consumer concurrency stay within budget.
- Retries are bounded, observable, and use backoff; errors must not retry infinitely.
- Old workers cannot cause uncontrolled side effects after a request is reassigned.
- Restarts use the right `JobInstance` and fixed data/checkpoints.

### Golden rule: do not check only `readCount == writeCount`

Suppose expected IDs are `{1,2,3,4}` and output writes `{1,2,2,4}`. Total row count is still 4, yet ID 3 is missing and ID 2 is duplicated. With a unique-key writer, duplicates may hit `DO NOTHING`, making `writeCount` differ from the count of **newly committed rows**. Therefore, **compare the business key set, counts, checksums/amounts, and metadata states**, not just a single counter.

## 4. Deterministic PostgreSQL fixture for multi-worker tests

A good fixture makes expected output known before the test runs and preserves data intact across retry attempts.

### 4.1. Input, output, and business key schema

~~~sql
CREATE TABLE source_events (
    snapshot_key VARCHAR(80) NOT NULL,
    event_id BIGINT NOT NULL,
    customer_id BIGINT NOT NULL,
    amount_cents BIGINT NOT NULL,
    PRIMARY KEY (snapshot_key, event_id)
);

CREATE TABLE processed_events (
    snapshot_key VARCHAR(80) NOT NULL,
    event_id BIGINT NOT NULL,
    customer_id BIGINT NOT NULL,
    amount_cents BIGINT NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (snapshot_key, event_id)
);
~~~

Fixture of 1,003 events with IDs from 1 to 1003:

~~~sql
INSERT INTO source_events
    (snapshot_key, event_id, customer_id, amount_cents)
SELECT
    'snap-test-001',
    n,
    MOD(n, 17),
    n * 10
FROM generate_series(1, 1003) AS g(n);
~~~

For this snapshot, expected business output is **1,003 event IDs** and `SUM(amount_cents) = 5,035,060`. Yet **total amount and row count still do not prove the key set matches**; compare every key or use `EXCEPT`.

For repeatability, use a **dedicated PostgreSQL container/schema per test suite** rather than running `TRUNCATE` on another environment's shared DB. `BATCH_*` metadata tables must also be initialized from the schema matching your **actual Spring Batch version**; never invent a stripped-down metadata table and assume behavior matches the standard repository.

### 4.2. Range partitioning with half-open intervals

Choose the convention:

~~~text
Partition 0: [1, 252)
Partition 1: [252, 503)
Partition 2: [503, 754)
Partition 3: [754, 1004)
~~~

Meaning worker SQL must read:

~~~sql
SELECT event_id, snapshot_key, customer_id, amount_cents
FROM source_events
WHERE snapshot_key = :snapshotKey
  AND event_id >= :fromInclusive
  AND event_id < :toExclusive
ORDER BY event_id;
~~~

`toExclusive` is **not the last ID processed**. Mistakenly writing `<=` instead of `<` creates overlap between two partitions. If the manager emits overlapping ranges or the reader uses inconsistent boundaries, read counts may still look right in small tests while outputs go missing or duplicate when scaling workers.

### 4.3. Testing skewed data shapes

Beyond the 1,003-row fixture, include:

| Dataset | Purpose |
|---|---|
| 0 rows | No invalid ranges, step does not hang |
| 1 row | No off-by-one errors or unintended empty partitions |
| 3 rows, `gridSize` 16 | Handle `gridSize` larger than number of IDs |
| 1,003 rows, 4 partitions | Verify remainders and boundaries |
| Non-contiguous IDs, 20% gaps | Ranges still cover all existing IDs without assuming row counts per span |
| IDs near `Long.MAX_VALUE` | Check arithmetic overflow when computing ranges |
| Many records sharing a `customer_id` | Verify reader partitions are independent **while writer aggregates may contend on locks** |
| Duplicate messages for same partition | Test idempotency and same-execution coordination |
| Input mutated between restarts | Verify detection of immutable snapshot contract violations |

If your module partitions by file, date, or tenant, replace `event_id` with the right business boundary while still testing **coverage, exclusivity, stable names, checkpoints, and ownership**.

## 5. Unit testing the Partitioner: catching off-by-one without a broker

This is a **fast, deterministic, mandatory** test layer before running messaging integration tests.

### 5.1. Minimal fixed-range Partitioner

~~~java
import java.util.LinkedHashMap;
import java.util.Map;
import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.item.ExecutionContext;

public final class IdRangePartitioner implements Partitioner {
    private final long firstInclusive;
    private final long endExclusive;

    public IdRangePartitioner(long firstInclusive, long endExclusive) {
        if (firstInclusive >= endExclusive) {
            throw new IllegalArgumentException("Expected non-empty ID range");
        }
        this.firstInclusive = firstInclusive;
        this.endExclusive = endExclusive;
    }

    @Override
    public Map<String, ExecutionContext> partition(int gridSize) {
        if (gridSize <= 0) {
            throw new IllegalArgumentException("gridSize must be positive");
        }
        long span = Math.subtractExact(endExclusive, firstInclusive);
        int partitions = Math.toIntExact(Math.min(span, (long) gridSize));
        long width = span / partitions + (span % partitions == 0 ? 0 : 1);

        Map<String, ExecutionContext> plan = new LinkedHashMap<>();
        long from = firstInclusive;
        for (int i = 0; i < partitions; i++) {
            // Last range may be shorter than width. Avoid overflow when
            // endExclusive is close to Long.MAX_VALUE.
            long to = endExclusive - from <= width
                    ? endExclusive : Math.addExact(from, width);
            ExecutionContext ctx = new ExecutionContext();
            ctx.putLong("fromInclusive", from);
            ctx.putLong("toExclusive", to);
            plan.put(String.format("partition-%04d", i), ctx);
            from = to;
            if (from == endExclusive) {
                break;
            }
        }
        return plan;
    }
}
~~~

This example uses `Math.subtractExact` and `Math.addExact` to **fail on** `long` overflow, while checking remaining elements on the final partition **before adding width** so a valid range near `Long.MAX_VALUE` does not falsely trigger overflow. For `[1,1004)`, `gridSize=4` produces the exact four intervals from section 4.2. Empty inputs should be decided at the manager before instantiating the partitioner; the class above **intentionally rejects** empty ranges, and tests must verify that contract.

**Note:** `gridSize` is a planning hint/parameter; actual `StepExecution` counts and active workers also depend on the partitioner/handler/executor and consumer concurrency. Never write a brittle test asserting `gridSize=32` means 32 pods must exist.

### 5.2. JUnit 5 verifying coverage and exclusivity

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import java.util.Comparator;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.batch.item.ExecutionContext;

class IdRangePartitionerTest {

    @Test
    void fourPartitionsCoverAllIdsWithoutOverlap() {
        Map<String, ExecutionContext> plan =
                new IdRangePartitioner(1L, 1004L).partition(4);

        assertThat(plan).hasSize(4);
        List<ExecutionContext> contexts = plan.values().stream()
                .sorted(Comparator.comparingLong(
                        c -> c.getLong("fromInclusive")))
                .toList();

        long expectedFrom = 1;
        long coveredSlots = 0;
        for (ExecutionContext ctx : contexts) {
            long from = ctx.getLong("fromInclusive");
            long to = ctx.getLong("toExclusive");
            assertThat(from).isEqualTo(expectedFrom);
            assertThat(to).isGreaterThan(from);
            coveredSlots += to - from;
            expectedFrom = to;
        }
        assertThat(expectedFrom).isEqualTo(1004L);
        assertThat(coveredSlots).isEqualTo(1003L);
        assertThat(plan.keySet()).containsExactly(
                "partition-0000", "partition-0001",
                "partition-0002", "partition-0003");
    }

    @Test
    void fewerIdsThanGridSizeStillProducesValidPlan() {
        Map<String, ExecutionContext> plan =
                new IdRangePartitioner(1L, 4L).partition(16);
        assertThat(plan).hasSize(3);
        assertThat(plan.values().stream()
                .mapToLong(c -> c.getLong("toExclusive")
                        - c.getLong("fromInclusive")).sum())
                .isEqualTo(3L);
    }

    @Test
    void validRangeNearLongMaxDoesNotOverflowLastPartition() {
        long end = Long.MAX_VALUE;
        Map<String, ExecutionContext> plan =
                new IdRangePartitioner(end - 10, end).partition(3);
        assertThat(plan).hasSize(3);
        assertThat(plan.values().stream()
                .mapToLong(c -> c.getLong("toExclusive")
                        - c.getLong("fromInclusive")).sum())
                .isEqualTo(10L);
        assertThat(plan.get("partition-0002")
                .getLong("toExclusive")).isEqualTo(end);
    }
}
~~~

This is a **broker-independent Java unit test** (requiring Spring Batch, JUnit 5, AssertJ, and `IdRangePartitioner` on the test classpath). In production, also test **partition name stability** across restarts: if the initial run uses `gridSize=4` but a restart generates a `gridSize=8` plan, `StepExecution` names and `ExecutionContext`s may be incompatible with previous state.

### 5.3. Property-based testing and boundary data

Generate valid `min, max, gridSize` combinations within safe `long` limits:

1. Every `from < to`.
2. No two intervals overlap.
3. Union of intervals equals `[min,max)`.
4. Partition keys are unique.
5. Plan ordering is deterministic.
6. If a range contains zero rows due to ID gaps, the worker completes without writing data.

Property-based tests catch off-by-one and overflow bugs that hand-crafted fixtures often miss. Yet **partitioner unit tests do not prove workers query SQL with accurate boundaries**: integration tests come next.

## 6. Worker step must read the right ExecutionContext

A worker reader in remote partitioning must consume inputs from **the right worker `StepExecution`** rather than a singleton state shared across all partitions.

### 6.1. Range-based @StepScope reader

~~~java
import javax.sql.DataSource;
import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.item.database.JdbcCursorItemReader;
import org.springframework.batch.item.database.builder.JdbcCursorItemReaderBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

record SourceEvent(
        String snapshotKey, long eventId, long customerId, long amountCents) {}

@Configuration
public class RemoteWorkerReaderConfiguration {

    @Bean
    @StepScope
    public JdbcCursorItemReader<SourceEvent> partitionReader(
            @Qualifier("businessDataSource") DataSource dataSource,
            @Value("#{jobParameters['snapshotKey']}") String snapshotKey,
            @Value("#{stepExecutionContext['fromInclusive']}") Long from,
            @Value("#{stepExecutionContext['toExclusive']}") Long to) {

        if (snapshotKey == null || snapshotKey.isBlank()
                || from == null || to == null || from >= to) {
            throw new IllegalArgumentException("Invalid partition range");
        }

        return new JdbcCursorItemReaderBuilder<SourceEvent>()
                .name("sourceEventsReader")
                .dataSource(dataSource)
                .sql("""
                    SELECT snapshot_key, event_id,
                           customer_id, amount_cents
                    FROM source_events
                    WHERE snapshot_key = ?
                      AND event_id >= ?
                      AND event_id < ?
                    ORDER BY event_id
                    """)
                .preparedStatementSetter(ps -> {
                    ps.setString(1, snapshotKey);
                    ps.setLong(2, from);
                    ps.setLong(3, to);
                })
                .rowMapper((rs, rowNum) -> new SourceEvent(
                        rs.getString("snapshot_key"),
                        rs.getLong("event_id"),
                        rs.getLong("customer_id"),
                        rs.getLong("amount_cents")))
                .saveState(true)
                .build();
    }
}
~~~

`SourceEvent` is a package-private record in the same package; when splitting Java files, declare it `public` in `SourceEvent.java` if accessed from another package. `@StepScope` late-binds parameters from `StepExecution`. `JdbcCursorItemReader` holds a cursor/state for the step lifecycle, so never share one mutable instance across multiple worker executions.

**What to test:**

- Does the worker actually receive `fromInclusive/toExclusive` from the **shared metadata** of the requested execution?
- Is `JobParameters['snapshotKey']` the same immutable snapshot the manager intended?
- Does the reader use `< toExclusive` rather than `<=`?
- On restart, are the `ItemStream` name `sourceEventsReader` and `ExecutionContext` keys compatible?
- With gapped input, do not assume every interval has `to-from` rows.
- Do the reader/writer use the right datasource and transaction manager, avoiding accidentally using the metadata DB for business data?

### 6.2. Idempotent writer as a replay guardrail

~~~java
import javax.sql.DataSource;
import org.springframework.batch.item.database.JdbcBatchItemWriter;
import org.springframework.batch.item.database.builder.JdbcBatchItemWriterBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jdbc.core.namedparam.MapSqlParameterSource;

@Configuration
public class RemoteWorkerWriterConfiguration {

    @Bean
    public JdbcBatchItemWriter<SourceEvent> processedEventWriter(
            @Qualifier("businessDataSource") DataSource ds) {

        return new JdbcBatchItemWriterBuilder<SourceEvent>()
                .dataSource(ds)
                .sql("""
                    INSERT INTO processed_events
                        (snapshot_key, event_id, customer_id, amount_cents)
                    VALUES
                        (:snapshotKey, :eventId, :customerId, :amountCents)
                    ON CONFLICT (snapshot_key, event_id) DO NOTHING
                    """)
                .itemSqlParameterSourceProvider(e ->
                        new MapSqlParameterSource()
                                .addValue("snapshotKey", e.snapshotKey())
                                .addValue("eventId", e.eventId())
                                .addValue("customerId", e.customerId())
                                .addValue("amountCents", e.amountCents()))
                .assertUpdates(false)
                .build();
    }
}
~~~

`assertUpdates(false)` allows a valid replay to affect **0 rows** when the unique key already exists. This is an **example of row-level deduplication**, not an automatic guarantee of identical payloads. If the same business key arrives with a different amount, `DO NOTHING` can mask an upstream bug; add a checksum/version or business validation to fail/quarantine on mismatch.

For a writer doing `balance += delta`, a unique key on the aggregate output table **is not enough to prevent double-addition**. You must have an event ledger/idempotency key guard **in the same transaction** or an append-only architecture followed by aggregation.

## 7. Test pyramid: each tier must catch a different class of bugs

A durable remote partitioning test suite should not consist solely of a single multi-minute end-to-end test that is hard to debug.

~~~mermaid
flowchart TB
    E["E2E: manager + broker + ≥2 worker processes + DB"]
    I["Integration: handler, transport, shared JobRepository, step scope"]
    W["Worker/DB: reader, writer, transaction, idempotency, restart"]
    U["Unit: Partitioner, boundaries, reply correlation, policies"]
    E --> I
    I --> W
    W --> U
~~~

| Test tier | Real or faked? | What bugs does it catch? | Insufficient to assert |
|---|---|---|---|
| **Unit Partitioner** | In-memory Java, `ExecutionContext` | Overlaps, gaps, names, off-by-one, overflow | Transport/metadata/worker deployment works |
| **Unit reply correlation** | Fake messages, manager aggregator | Duplicates, late replies, wrong execution IDs and attempts | Broker ACK, serialization, real partition execution |
| **Worker DB integration** | Real PostgreSQL, single worker step | Reader SQL, transactions, unique keys, checkpoints | Remote dispatch over broker works |
| **Transport integration** | Real broker + message converters | Serialization, routing, retry/DLQ, correlation metadata | Business output accuracy of the whole job |
| **Multi-context integration** | Separate manager and worker contexts, shared DB | Configuration, `StepLocator`, repository, replies | True process/network isolation |
| **Multi-process E2E** | Manager process, broker, ≥2 worker processes, real DB | Routing, concurrency, restart, kills, recovery | Every outage/cluster scale scenario simulated |
| **Resilience/chaos staging** | Containers/network faults/partition skew | Crashes, network timeouts, redelivery, eventual recovery | Production safety without reconciliation and monitoring |

**Never call a `Partitioner` unit test a "remote integration test".** It is very useful, yet it has never sent a single request over a broker. Conversely, an E2E test that asserts only `JobExecution.COMPLETED` still lacks data verification.

### 7.1. Saving test artifacts for reproduction

Every failed test run should save:

- `testRunId`, `snapshotKey`, JDK/Spring Batch/Integration/driver versions.
- Manager `jobExecutionId` and worker `stepExecutionId`s.
- Partition map: names, `fromInclusive`, `toExclusive`.
- Broker queue/consumer/prefetch, worker replica count, instance identifiers.
- Timeline: publish → delivery → execution start → commit → metadata update → reply.
- PostgreSQL query/update counts and **business reconciliation**.
- Retry/timeout policies and fault injection points.

Ensure passwords, access tokens, sensitive SQL bind values, or raw message payloads are never exposed in uncontrolled CI artifacts.

## 8. Testcontainers: running real infrastructure instead of mocking the entire system

JUnit 5 + Testcontainers can spin up shared **PostgreSQL and RabbitMQ** instances for a test suite. The snippet below handles **infrastructure startup**; it **does not automatically launch remote manager/worker processes**, which must be configured separately.

### 8.1. Testcontainers infrastructure

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.containers.RabbitMQContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@SpringBootTest(properties = "spring.batch.job.enabled=false")
class RemotePartitioningInfrastructureTest {

    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine")
                    .withDatabaseName("remote_partition_test")
                    .withUsername("test")
                    .withPassword("test");

    @Container
    static final RabbitMQContainer rabbit =
            new RabbitMQContainer("rabbitmq:3.13-management-alpine");

    @DynamicPropertySource
    static void properties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
        registry.add("spring.rabbitmq.host", rabbit::getHost);
        registry.add("spring.rabbitmq.port", rabbit::getAmqpPort);
        registry.add("spring.rabbitmq.username", rabbit::getAdminUsername);
        registry.add("spring.rabbitmq.password", rabbit::getAdminPassword);
    }

    @Test
    void infrastructureCanStart() {
        // Real application tests need schema/queues and assertions.
    }
}
~~~

**Version note:** Testcontainers/RabbitMQ methods and modules may vary across versions; verify the artifacts/versions you use. You can replace RabbitMQ with JMS/Kafka depending on production transport; the goal is testing **the matching broker semantics**, without assuming all brokers share identical ACK/requeue/ordering behavior.

`spring.datasource.*` in the example configures only **one auto-configured datasource**. If the application uses separate `businessDataSource` and `batchMetadataDataSource` with custom prefixes, pass the exact custom properties for each pool. A single-datasource test does not prove a production two-datasource architecture is wired properly.

### 8.2. True multi-process requires a different topology from a one-context test

A `@SpringBootTest` creates a single application context; if manager and worker beans happen to be loaded in the same context, the test can **pass without any independent worker process at all**. To test real remote execution:

~~~text
JUnit host/test harness
       |
       +--> PostgreSQL Testcontainer (shared metadata + business schemas)
       |
       +--> RabbitMQ Testcontainer
       |
       +--> Worker process/container A --+
       |                                 +--> same Postgres & Rabbit
       +--> Worker process/container B --+
       |
       +--> Manager process/context
                  |
                  +--> launch job and await result
~~~

When containers share a Docker network, use the **network aliases** of Postgres/broker rather than blindly passing `localhost` or host-mapped ports from the JUnit host. `spring.rabbitmq.host` values used on the test JVM **differ** from the internal network address seen by worker containers.

Clearly separate configuration roles:

- **Manager role:** `JobRepository`, `Partitioner`, manager partition step, request/outbound channel, reply/inbound channel if used.
- **Worker role:** worker step bean, `StepLocator`, `StepExecutionRequestHandler`/matching worker request handler mechanism, inbound request adapter, outbound reply adapter if used.
- **Shared:** compatible Spring Batch/Integration/message serializers, DB metadata schema, broker topology, transaction policies.

Spawning two worker Java threads in the same JVM is an **in-process multi-context concurrency test**—useful, yet it does not verify process crashes, socket reconnects, container shutdowns, or mixed versions.

### 8.3. Preventing Boot from auto-running jobs outside the test harness

In manager tests, `spring.batch.job.enabled=false` usually prevents Spring Boot from auto-launching jobs at context startup (verify for your Boot version). The test then explicitly calls `JobLauncher` with the **prepared identifying `JobParameters`**.

If a custom `ApplicationRunner` or scheduler also launches jobs inside the test context, disable it separately. Never let a job be launched twice by auto-run and the test method and then blame the broker for duplicates.

### 8.4. When to use a fake broker instead of a real one?

Mocking `MessageChannel` is reasonable for testing **routing/correlation logic** at a single layer. However, if the goal is verifying redelivery after missed ACKs, prefetch, durable queues, or consumer restarts, run the **real transport** or an adapter with matching fidelity.

An in-memory channel does not prove:

- Messages survive manager/worker crashes durably.
- Requeue semantics match RabbitMQ/Kafka/JMS.
- Message converters preserve numeric IDs/`ExecutionContext` fields across separate processes.
- The system prevents re-sending the same request after a broker reconnect.

## 9. End-to-end test: launch the job and compare datasets

A minimal E2E test should:

1. Create the official metadata schema + business schema in the test DB.
2. Seed `snap-test-001` with 1,003 events; put output in a **known initial state**.
3. Start the RabbitMQ/JMS broker and **launch ≥2 independent worker processes**; wait for consumers to subscribe.
4. Launch the manager job with the specified `snapshotKey` and partition plan.
5. Wait for job completion with a **bounded deadline**; on timeout, collect thread dumps/logs/metadata.
6. Reload `JobExecution` and all worker `StepExecution`s from the repository.
7. Compare actual output against expected output using SQL and business checksums.
8. Verify worker logs/traces show **at least two instances actually processed partitions**, if concurrency is under test.

### 9.1. Integration test snippet for JobLauncher

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import org.junit.jupiter.api.Test;
import org.springframework.batch.core.BatchStatus;
import org.springframework.batch.core.Job;
import org.springframework.batch.core.JobExecution;
import org.springframework.batch.core.JobParameters;
import org.springframework.batch.core.JobParametersBuilder;
import org.springframework.batch.core.launch.JobLauncher;
import org.springframework.batch.core.explore.JobExplorer;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;

@SpringBootTest(properties = "spring.batch.job.enabled=false")
class RemotePartitioningEndToEndTest {

    @Autowired JobLauncher jobLauncher;
    @Autowired JobExplorer jobExplorer;
    @Autowired @Qualifier("remotePartitionJob") Job remotePartitionJob;
    @Autowired @Qualifier("businessJdbcTemplate") JdbcTemplate jdbc;

    @Test
    void allRemotePartitionsCompleteAndOutputIsExact() throws Exception {
        // Harness has already seeded schema/snapshot and started workers.
        JobParameters params = new JobParametersBuilder()
                .addString("snapshotKey", "snap-test-001", true)
                .toJobParameters();

        JobExecution launched = jobLauncher.run(remotePartitionJob, params);
        JobExecution reloaded =
                jobExplorer.getJobExecution(launched.getId());
        assertThat(reloaded).isNotNull();
        assertThat(reloaded.getStatus())
                .isEqualTo(BatchStatus.COMPLETED);

        Long actualRows = jdbc.queryForObject("""
            SELECT count(*) FROM processed_events
            WHERE snapshot_key = ?
            """, Long.class, "snap-test-001");
        assertThat(actualRows).isEqualTo(1003L);

        Long actualTotal = jdbc.queryForObject("""
            SELECT sum(amount_cents) FROM processed_events
            WHERE snapshot_key = ?
            """, Long.class, "snap-test-001");
        assertThat(actualTotal).isEqualTo(5_035_060L);
    }
}
~~~

This is the **assertion core** of the E2E test, not a self-contained worker-spawning suite. Before running it, configure the harness to create/seed DB and broker, start worker processes, and wire `remotePartitionJob`/`businessJdbcTemplate`; add a bounded timeout to the launcher call if running synchronously. `JobLauncher.run` usually waits for completion with a synchronous launcher, yet **may return early** with an asynchronous launcher; in that case, poll `JobExplorer` with a deadline rather than asserting status immediately.

**Do not run side-effecting E2E tests under `@Transactional` on the test method** assuming worker processes on separate connections will see uncommitted data. Seed fixtures must **commit before** the manager dispatches work. Keep the test DB isolated so JUnit cleanup or transactions do not accidentally hide remote worker output.

### 9.2. Verifying exact key sets with EXCEPT

Comparing counts and sums is necessary but **insufficient**. Run two read-only queries:

~~~sql
-- Present in input but missing from output:
SELECT event_id, customer_id, amount_cents
FROM source_events
WHERE snapshot_key = 'snap-test-001'
EXCEPT
SELECT event_id, customer_id, amount_cents
FROM processed_events
WHERE snapshot_key = 'snap-test-001';
~~~

~~~sql
-- Present in output but not matching input:
SELECT event_id, customer_id, amount_cents
FROM processed_events
WHERE snapshot_key = 'snap-test-001'
EXCEPT
SELECT event_id, customer_id, amount_cents
FROM source_events
WHERE snapshot_key = 'snap-test-001';
~~~

Both differences must be **empty** when the business contract is an identity transform. `EXCEPT` uses set semantics, so unique constraints and count checks are still needed to catch duplicates if the schema lacks a primary key. For pipelines that filter/transform data, compare against the **expected transformed set**, not raw source rows.

### 9.3. Reading worker StepExecution states

In a Spring Batch PostgreSQL test schema, `BATCH_JOB_EXECUTION`, `BATCH_STEP_EXECUTION`, and execution context tables must match the version used. Inspect worker state via `JobExplorer`/repository APIs or a test-scoped read-only query:

~~~sql
SELECT STEP_EXECUTION_ID,
       JOB_EXECUTION_ID,
       STEP_NAME,
       STATUS,
       EXIT_CODE,
       READ_COUNT,
       WRITE_COUNT,
       COMMIT_COUNT,
       ROLLBACK_COUNT
FROM BATCH_STEP_EXECUTION
WHERE JOB_EXECUTION_ID = :jobExecutionId
ORDER BY STEP_EXECUTION_ID;
~~~

In Spring Batch, worker execution names usually follow `workerStepName:partitionName`, though naming depends on configuration. Tests must check **exact names/executions against the job's partition plan**, not match an arbitrary prefix and count N rows. Across step restarts, **one logical partition can have multiple `StepExecution`s over multiple runs**, so separate logical partition identity from attempt/execution ID.

### 9.4. Verifying actual concurrency

A job running 16 partitions with only a single consumer can still complete accurately. If the test aims to verify **remote concurrency**, add an oracle:

- Workers emit structured logs with `workerInstanceId, stepExecutionId, partitionName, start/end`.
- ≥2 **distinct instance IDs** actually processed partitions.
- Partition execution windows **overlap in time**, not just sequentially.
- Total active workers stay within configured concurrency limits.
- No two workers write business effects for the same partition **outside the recovery contract**.

**Do not rely solely on the number of dispatched requests** to prove parallel execution: the broker can queue all of them while one worker processes them one by one.

## 10. Testing message/reply correlation and delayed requests

The transport can return replies out of dispatch order. If the manager dispatches P0, P1, P2 and receives P2, P0, P1, that is normal with multiple workers; the manager must never attribute the "2nd reply" to "partition 2" solely by position.

### 10.1. Correlation must rely on execution identity

A **test-only** envelope to model the logic:

~~~java
record TestPartitionRequest(
        long jobExecutionId,
        long stepExecutionId,
        String partitionName,
        String requestId) {}

record TestPartitionReply(
        long jobExecutionId,
        long stepExecutionId,
        String partitionName,
        String requestId,
        String reportedStatus) {}
~~~

**This is not Spring Batch's standard wire DTO.** Real remote partitioning uses `StepExecutionRequest`/`StepExecution` and dedicated converters/integration adapters. The test envelope illustrates how to design **correlation validation**, not a message structure meant to replace the framework's serializer.

### 10.2. Crucial invariants

- A reply applies only to the **matching awaited `jobExecutionId` and `stepExecutionId`**.
- `partitionName` must match the partition plan/metadata; never trust a self-reported name in the payload alone.
- Receiving the same execution's reply again **does not increment the completed partition count**.
- A late reply from an old execution never transitions a new execution to `COMPLETED`.
- A `FAILED`/`STOPPED` reply must never turn into success simply because the manager received enough messages.
- A reply reporting `COMPLETED` while the shared `JobRepository` has not yet recorded completion needs a **wait/verify/fail policy**, never blind trust.
- Requests with missing/invalid execution IDs must be observably rejected rather than spawning a new `StepExecution` outside the partition plan.

### 10.3. Correlation test scenario table

| Arrival order | Scenario | Correct outcome |
|---|---|---|
| P2, P0, P1 | Out-of-order replies | All three partitions matched; outcome independent of order |
| P0, P0, P1 | Duplicate P0 | Does not count P0 twice in place of P2 |
| P0(old), P0(new) | Late reply from old attempt | Does not overwrite newer execution state |
| P0(jobA), P1(jobB) | Two job instances running concurrently | Does not mix completion across jobs |
| P0 reported FAILED | Worker failed | Manager step/job does not falsely succeed |
| P0 COMPLETED reply, metadata incomplete | Eventual consistency / transport race | Wait/verify repository or fail clearly on timeout |
| Reply for non-existent P99 | Unknown execution | Reject/quarantine with log and alert |
| No reply | Missing reply / worker crash | Bounded deadline/recovery; no infinite wait |

**Depending on the implementation**, `MessageChannelPartitionHandler` may require a reply channel and aggregator, or another version may poll the repository. Never apply one topology's timeout/polling policy to another without inspecting the actual runtime configuration. Tests must reflect **the active request/reply/metadata mechanism**, never "fixing" outcomes with a permissive fake aggregator.

## 11. Designing reproducible race tests with barriers

Do not use `Thread.sleep(100)` hoping two workers accidentally collide. Across fast and slow CI hosts, sleep-based tests are flaky and fail to prove concurrency.

### 11.1. A test where two transactions INSERT the same key concurrently

The example below **tests only the PostgreSQL idempotency barrier** first; it **does not run over a broker by itself**. Run against a test database where `processed_events` exists and key `race-test/9999` does not yet exist.

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import java.util.concurrent.Callable;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.transaction.support.TransactionTemplate;

@SpringBootTest(properties = "spring.batch.job.enabled=false")
class DuplicateWriteRaceTest {
    private final JdbcTemplate jdbc;
    private final TransactionTemplate tx;

    @Autowired
    DuplicateWriteRaceTest(
            @Qualifier("businessJdbcTemplate")
            JdbcTemplate businessJdbcTemplate,
            @Qualifier("businessTransactionTemplate")
            TransactionTemplate businessTransactionTemplate) {
        this.jdbc = businessJdbcTemplate;
        this.tx = businessTransactionTemplate;
    }

    @Test
    void concurrentDuplicateEventsCreateOneRow() throws Exception {
        CountDownLatch ready = new CountDownLatch(2);
        CountDownLatch start = new CountDownLatch(1);
        ExecutorService executor = Executors.newFixedThreadPool(2);

        Callable<Integer> attempt = () -> {
            ready.countDown();
            if (!start.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Barrier timed out");
            }
            return tx.execute(status -> jdbc.update("""
                INSERT INTO processed_events
                    (snapshot_key, event_id, customer_id, amount_cents)
                VALUES ('race-test', 9999, 1, 250)
                ON CONFLICT (snapshot_key, event_id) DO NOTHING
                """));
        };

        try {
            Future<Integer> a = executor.submit(attempt);
            Future<Integer> b = executor.submit(attempt);
            assertThat(ready.await(5, TimeUnit.SECONDS)).isTrue();
            start.countDown();
            assertThat(a.get(15, TimeUnit.SECONDS)
                    + b.get(15, TimeUnit.SECONDS)).isEqualTo(1);

            Long rows = jdbc.queryForObject("""
                SELECT count(*) FROM processed_events
                WHERE snapshot_key = 'race-test' AND event_id = 9999
                """, Long.class);
            assertThat(rows).isEqualTo(1L);
        } finally {
            start.countDown();
            executor.shutdownNow();
        }
    }
}
~~~

This class uses Spring Boot Test to inject `businessJdbcTemplate` and `businessTransactionTemplate`, which must point to the **same business database and matching transaction manager**. The pool must have enough connections for two concurrent transactions, sized according to measured connection usage; never share one JDBC connection across both threads. The test also needs a `processed_events` schema and an isolated `race-test` namespace/snapshot, never reusing another suite's data.

Do not place `@Transactional` on the test method assuming that transaction spans both worker threads: Spring transaction contexts are thread-bound, and spawned threads **do not inherit** the test's transaction. Using `TransactionTemplate` inside each callable creates separate transactions, and the unique constraint enforces the database-level outcome.

### 11.2. Controllable fault injection points

In E2E tests, to reproduce crashes at exact boundaries, use **test-only hooks** or an instrumented sidecar:

~~~text
Hook A: after worker loads StepExecution, before reader.open()
Hook B: after reading N items, before writing chunk
Hook C: right after writer SQL execution, before business COMMIT
Hook D: after business COMMIT, before worker metadata/reply/ACK
Hook E: after metadata COMPLETED, before reply publish
Hook F: after manager receives reply, before final aggregation
~~~

**Do not assume every hook can be placed arbitrarily with a standard listener.** The point "after COMMIT before metadata" depends on transaction topology; to crash at that exact boundary, use appropriate transaction synchronization/instrumentation or a harness controlling commits/transport. Explicitly document whether the test injects the fault **before or after the actual transaction commit**, not merely "somewhere inside `write()`".

### 11.3. Bounded timeouts instead of hanging tests

- Use `CountDownLatch.await(timeout)`, `Future.get(timeout)`, Awaitility, or deadline polling.
- On timeout, collect thread dumps, process states, `BATCH_STEP_EXECUTION`, broker queue counts, and database locks.
- Clean up all latches/containers/pools in `finally` so subsequent tests are unaffected.
- Do not pick arbitrarily tight timing assertions on weak CI hosts; separate **functional deadlines** from **performance SLOs**.

A test that passes after `sleep(2s)` does not prove manager aggregation works. **Wait for the exact condition** (status, counts, checksums) with an explanatory timeout.

## 12. Remote partitioning failure matrix: business commit, metadata, and ACK

Remote partitioning must test both **failure modes** and **recovery modes**. The goal is not to force every job to `COMPLETED` even when the database breaks; the goal is **never reporting false success**, keeping failure states observable, and ensuring accurate restart/reconciliation once infrastructure recovers.

| Fault injection point | Possible state | Mandatory oracle |
|---|---|---|
| Manager crashes **before publishing** requests | Partition executions created but not dispatched | No partition is permanently lost; recovery finds missing work |
| Publish succeeds but manager **misses publish ACK** | Manager may resend the same request | Transport duplicate does not duplicate business effects |
| Worker crashes before loading `StepExecution` | Broker may redeliver | No spurious execution created outside the repository |
| Worker crashes after `reader.open`, before write | No business commit for that chunk yet | Restart reader resumes at right checkpoint, no gaps |
| Worker crashes mid-JDBC batch before commit | Transaction commit not confirmed | Rollback or uncertain outcome reconciled, never trust update counts |
| Worker crashes **after business commit, before metadata/reply** | Business result persisted, manager unaware | Idempotent replay; `JobRepository` and final output consistent |
| Worker finishes but reply is lost | Metadata may be `COMPLETED`, manager still waits | Timeout/recovery/polling per topology; no infinite hang |
| Reply arrives twice | Aggregator receives duplicate | Never counted twice in place of a missing partition |
| Reply arrives out of order | P3 before P0 | Matched by execution identity, not arrival order |
| Old reply arrives after restart | Stale execution/attempt | Never updates the newer execution with an old reply |
| Broker disconnects while worker is processing | Request may be redelivered/requeued | No duplicate side effects violating contract; clear logs/alerts |
| Metadata DB temporarily unavailable | Worker cannot read/write `StepExecution` | Job does not falsely report `COMPLETED`; bounded retry/rollback |
| Business DB unavailable after metadata load | Worker execution fails or retries | Accurate state, immutable input preserved, safe restart |
| Worker fails with `40P01` deadlock | Transaction rolls back | Retry transaction per policy, never infinite retries |
| Pool exhausted by high concurrency | Workers wait for connections or time out | Backpressure, budgeting, no data loss across the job |
| Manager restarts while workers still run | Two manager generations may track the job | No duplicate `JobInstance`/work units launched outside contract |
| Rolling deploy with mixed worker versions | Old request hits new worker | Serializer/schema/stepName compatibility or safe draining |
| Input snapshot mutated between restarts | Reader sees a different ID set | Test catches contract violation instead of silent success |

**Do not reduce this matrix to "kill worker and job still succeeds"**. Specify **exactly when it is killed**, which transaction managers manager and worker use, what broker ACK mode is active, and the final state of every execution.

### 12.1. Explicitly documenting transaction boundaries

~~~text
Business SQL execute
  |
  +---- transaction COMMIT on business DB
  |
  +---- StepExecution/ExecutionContext metadata update
  |
  +---- Reply publication (if topology uses replies)
  |
  +---- Request ACK at broker (timing depends on adapter)
~~~

This diagram is **one hypothetical topology for designing fault points**, not a claim that every Spring Batch configuration follows this exact order. When business data and metadata share **the same JDBC local transaction**, commit boundaries partially merge. With two separate DBs plus a broker, distributed atomicity does not exist by default.

In test reports, describe **which transaction covers which operation** and whether injection occurred **before or after confirmed COMMIT**.

### 12.2. Never conflate pre-commit and post-commit crashes

**Before business commit:** If the transaction genuinely has not committed and rolls back cleanly, items can be re-read/re-written without duplicate business effects. However, if the connection drops while commit is in flight, the client **does not know the outcome for sure**. Never infer from an exception that the database wrote nothing.

**After business commit:** The DB already holds the output; if worker/metadata/broker disagree on completion, items/chunks may be reprocessed. Writers with unique business keys or event ledgers protect output; API/email/queue side effects require separate outbox/deduplication guards.

### 12.3. Manager must never "count ACKs as results"

If a broker ACK indicates a request was handled at some point by the consumer adapter, yet the business transaction fails afterward, the ACK does not prove final business success. If a reply is delivered twice, the manager must never treat two replies as two completed worker `StepExecution`s. **Shared `JobRepository` and business reconciliation must remain independent verification layers**.

## 13. Restarting a partition: preserving identity vs. creating a new execution?

Spring Batch distinguishes:

- **`JobInstance`:** job name + identifying `JobParameters`.
- **`JobExecution`:** one run of a `JobInstance`; a restart creates a new execution under the same instance.
- **`StepExecution`:** one specific attempt/execution of a step.
- **Logical partition:** a planned data slice with a name/boundary that may span multiple `StepExecution`s across restarts.

That is why you should **never use `stepExecutionId` alone as a business deduplication key**: restarts assign a new ID for the same logical data. Business deduplication should rely on `snapshotKey + eventId` or a persistent event ID, independent of attempt ID.

### 13.1. Test contract for restart

1. Launch the job with identifying `snapshotKey="snap-test-001"`.
2. Force one partition to fail cleanly after a few chunks; let other partitions complete.
3. Verify the job/manager step **does not falsely succeed**.
4. Stop/drain the old worker execution (or enforce fencing if stale workers are possible).
5. Restore infrastructure and trigger a Spring Batch restart of the **same `JobInstance`** with the unchanged input snapshot.
6. Verify metadata/`ExecutionContext` reflects the partition to resume rather than inventing a new plan.
7. Reconcile output across the entire snapshot against the expected set, including chunks committed before failure.
8. Confirm no partition remains stuck in `STARTED` indefinitely or runs duplicated.

If you introduce a new `run.id` parameter to force a rerun, you may have created a **different `JobInstance`** instead of restarting the failed instance. Tests must verify matching **identifying parameters** and job/step names—not merely "the same source file".

### 13.2. Partition plan must remain stable

If the first run produces:

~~~text
partition-0000 [1,252)
partition-0001 [252,503)
partition-0002 [503,754)
partition-0003 [754,1004)
~~~

then on restart, do not arbitrarily change `gridSize=8`, partition names, or `fromInclusive/toExclusive` expecting old checkpoints to remain valid. When topology changes are required, design a controlled **re-partitioning/migration strategy** and test it separately.

### 13.3. Never recover by manually editing metadata tables

Never run:

~~~sql
-- ANTI-PATTERN: strictly never use as a production fix script.
UPDATE BATCH_STEP_EXECUTION
SET STATUS = 'COMPLETED'
WHERE STEP_EXECUTION_ID = :id;
~~~

Editing statuses directly can break invariants across `JobExecution`, `StepExecution`, version columns, `ExecutionContext`, rollback, and restart semantics. Use operational/restart APIs appropriate to your Spring Batch version, backed by a runbook checking stale executions and consistency.

### 13.4. Testing a stale worker returning

Scenario:

~~~text
t0 Worker A receives partition P1 and begins writing
t1 Manager/transport assumes A is lost; P1 is reassigned to B
t2 B finishes and commits P1
t3 A regains connectivity and tries to commit or send its old reply
~~~

**Expected:** output is idempotent, metadata is not corrupted by the stale completion reply, and ownership/fencing rules protect side effects that cannot simply be made idempotent.

If **epoch/lease token fencing** is required, the token must be **checked inside the write operation itself or at the protected resource**; storing a token only in memory/metadata without enforcing it at the business resource **cannot stop a stale worker that keeps writing**. This is an application-level design, **not a built-in guarantee** of `MessageChannelPartitionHandler`.

## 14. Broker semantics: test under at-least-once assumptions

Many messaging systems are configured for **possible redelivery** when consumers die, time out, lose ACKs, or drop connections. Tests must assume **possible duplicate delivery**, unless a stronger contract has been proven **end-to-end across business DB, metadata, and broker**.

### 14.1. Broker parameters to lock in test reports

- Durable vs. transient queues/topics, persistent vs. non-persistent messages.
- Consumer prefetch/batch size/parallel listener concurrency.
- Manual ACK vs. auto ACK, and ACK timing relative to transaction commit.
- Redelivery/requeue, dead-lettering, and max attempts.
- Message TTL, retry delay, and out-of-order contract.
- Correlation ID / request ID / execution ID and serializer version.
- Manager reply timeout and polling/aggregation strategy.

If production uses Kafka while integration tests only use an in-memory `DirectChannel`, those tests miss Kafka consumer group rebalances, offset commits, and partition ordering. If using RabbitMQ, test requeue/ACK/prefetch the exact way the application connects.

### 14.2. Redelivery scenarios to include

| Scenario | How to inject in staging | Oracle |
|---|---|---|
| Consumer dies **before ACK** | Kill process after receiving request | Broker redelivers per policy; no duplicate output |
| ACK lost due to network | Drop connection at controlled point | No lost work or silently duplicated effects |
| Same request published twice | Test harness publishes duplicate with same execution ID | Not treated as two logical partitions |
| Reply sent but missed by manager | Block reply channel | Manager times out/reconciles via metadata |
| Late reply after retry | Hold old reply, let retry finish, then replay | Does not overwrite newer attempt |
| Worker exceeds SLA | Controlled delay | Does not spawn a second worker for the same unit against contract |
| Poison request payload | Send invalid execution metadata | Monitored quarantine/DLQ, no infinite retry |
| Broker restart | Controlled container restart | Durable messages survive per config, bounded worker reconnect |

**Message replay must be performed using project-controlled tooling/harnesses**, never by injecting ad-hoc `StepExecutionRequest`s into a production broker. For requests referencing execution metadata, if the ID does not exist, the worker should fail clearly; that is a **negative test**, not data for "warming up" listeners.

### 14.3. Broker pause is not the same as worker crash

During a broker outage:

- Workers may still be processing a chunk and committing to the business DB.
- The manager may miss completion messages.
- Connections to `JobRepository` may still be alive.
- After reconnect, replies/requests may be resent.

During a worker process crash:

- The OS closes sockets/DB connections; in-flight transactions may roll back.
- Messages are typically requeued per ACK semantics, with timing dependent on the broker.
- In-memory cursors, step-scoped beans, and caches are lost.

Test both failure modes; never call `Thread.interrupt()` inside the same JVM and claim you "tested a process crash".

## 15. Testing transaction isolation, locks, and connection pools

Remote partitioning funnels many concurrent transactions into one business database. Even when partitions read non-overlapping ranges, workers may still update the **same aggregate row** or hot unique index.

### 15.1. Measuring lock contention

~~~sql
SELECT a.pid,
       a.application_name,
       a.wait_event_type,
       a.wait_event,
       pg_blocking_pids(a.pid) AS blocker_pids,
       now() - a.xact_start AS xact_age
FROM pg_stat_activity AS a
WHERE a.datname = current_database()
  AND cardinality(pg_blocking_pids(a.pid)) > 0
ORDER BY xact_age DESC NULLS LAST;
~~~

`xact_age` is transaction age, not exact lock wait duration. PostgreSQL may report waiting on `transactionid` during row update contention without always showing an obvious row-lock line per tuple in `pg_locks`.

### 15.2. Sizing pool budgets per process and cluster

With `N` worker pods, each having a Hikari business pool of `maximumPoolSize=P`, worker connections can approach:

\[
C_{\mathrm{workerBusiness,max}}\le N\times P
\]

Add the manager, metadata pool, other applications, and rolling-deployment surges if targeting the same DB instance. **Active connections do not necessarily equal worker threads**: a cursor reader may hold one connection while the writer transaction needs another, and nested `REQUIRES_NEW` blocks can borrow extra slots.

### 15.3. Meaningful load tests

| Test | Metrics to collect | Warning signs |
|---|---|---|
| 1 worker, sequential | Baseline wall time, commit latency | SQL slow even without contention |
| 2–4 workers | Speedup, DB CPU/IO, pool pending | No throughput gain despite available CPU |
| 8–16 workers | Lock waits, Hikari acquisition p95, retries | Pending/locks rise, throughput drops |
| Hot key distribution | Blocker fan-in, transaction p95 | Different read partitions yet writers hit the same row |
| Large chunks | Transaction duration, rollback cost | Long locks, failures redo many items |
| Small chunks | Commit count, metadata writes | High commit overhead inflates total runtime |
| Worker burst after recovery | Reconnects, DB `max_connections` | Thundering herd prolongs DB outage |

**Do not turn performance SLOs into tight assertions inside every CI unit test.** Functional E2E tests need bounded deadlines and correctness oracles; run performance benchmarks in stable resource environments, recording median/p95/variance.

### 15.4. Testing non-thread-safe readers or writers

Especially when combining a **multi-threaded step** inside **one worker process**, `@StepScope` does not create separate readers for each chunk thread of the **same `StepExecution`**. If a stateful reader cursor is shared, test races, `readCount`, and idempotent output. With remote partitioning, each partition `StepExecution` gets its own step-scoped reader, yet **within the same worker** multiple partition executions can still run in parallel via consumer concurrency.

Never use "passing with 1 worker" as proof of reader/writer thread safety. Create sufficient concurrency tests and analyze bean scopes, shared mutable fields, static caches, and database write conflicts.

## 16. Observability: synchronizing the timeline from manager to business commit

A failing test must answer: **where did the request go, which worker actually processed it, did business data commit, what did metadata record, and why did the manager reach its conclusion?**

### 16.1. Milestones to log

~~~text
manager.jobStarted
manager.partitionPlanCreated
manager.requestPublished
worker.requestReceived
worker.stepExecutionLoaded
worker.stepStarted
worker.firstChunkCommitted
worker.chunkRetried / chunkRolledBack
worker.stepMetadataUpdated
worker.replyPublished (if used)
manager.replyReceived / statusObserved
manager.partitionAggregationCompleted
manager.jobCompleted / jobFailed
business.reconciliationCompleted
~~~

Each event needs timestamps and correlation fields. Across remote processes, **never subtract `System.nanoTime()` values from two different JVMs**. Use trace contexts, reasonably synchronized wall clocks, and monotonic clocks for per-process internal durations.

### 16.2. Tags and cardinality

| In time-series metrics | In structured logs/traces |
|---|---|
| `jobName`, `stepName`, `workerRole`, `poolName` | `jobExecutionId`, `stepExecutionId` |
| `status`, `errorCategory`, `brokerName` | `partitionName`, `requestId`, `messageId` |
| `result=completed/failed` | `snapshotKey`, `workerInstanceId`, attempt/epoch if any |

Never attach every `stepExecutionId` or `requestId` as a long-retention metric label, as cardinality explodes quickly. Test logs can keep full IDs while masking sensitive/PII fields.

### 16.3. Metrics to inspect side by side

- `partition dispatch → worker start` p50/p95.
- `StepExecution` active/completed/failed/stopped counts.
- Chunk read/write/commit/rollback/retry/skip.
- End-to-end wall clock and slowest partition duration.
- Broker queue age/depth, redelivery count, consumer count, DLQ size.
- Hikari business/metadata active/idle/pending, connection acquire time.
- PostgreSQL CPU/IO/WAL, lock blockers, long transactions.
- **Business unique committed keys** and mismatch/reconciliation count.

If worker throughput climbs while `business unique keys/s` stays flat, workers may be retrying, processing duplicates, or hitting `DO NOTHING` writes. **A pretty `writeCount` metric alone does not prove the job is right.**

## 17. Anti-patterns that keep tests green while production breaks

| Anti-pattern | Why it is dangerous | Replacement |
|---|---|---|
| Calling only `Partitioner.partition(4)` | Does not test transport or workers | Unit tests + separate multi-process E2E |
| Asserting only `JobExecution.COMPLETED` | Misses duplicate/missing data | Expected business key set + metadata checks |
| Using H2 to represent PostgreSQL | Differs in transactions/SQL/locks/driver behavior | Testcontainers matching production DB |
| Manager and worker in same context called "remote" | Does not test process isolation | Run ≥2 real worker processes |
| `Thread.sleep` instead of barriers | Flaky, fails to guarantee races | Latches/barriers, test hooks, and deadlines |
| Mocking ACK and treating it as business commit | ACK does not make DB/metadata atomic | Fault tests around commit/reply/ACK |
| Counting replies instead of execution IDs | Duplicate replies mask missing partitions | Correlation + shared repository |
| Changing `run.id` on every retry | Creates new `JobInstance`, defeats restart testing | Restart with same identifying parameters |
| `ON CONFLICT DO NOTHING` for all payloads | Can hide duplicates with wrong amounts | Checksum/version/business validation |
| Checking `writeCount` instead of committed keys | Retries/skips/`DO NOTHING` skew counts | SQL reconciliation by business key |
| `@Transactional` on JUnit test wrapping worker threads | Transactions do not cross threads/processes | Commit fixtures separately, `TransactionTemplate` for races |
| Testing with only 1 consumer | Does not test parallelism/concurrency | Multiple processes, verify overlapping runs |
| Killing one thread and calling it a process crash | Socket/DB/broker cleanup differs | Kill real container/process |
| Unbounded timeouts in E2E | CI can hang indefinitely | Deadlines with log/metadata artifacts |
| Editing `BATCH_STEP_EXECUTION` to test "recovery" | Breaks repository invariants | Use lifecycle/restart APIs |
| Wiping shared DB between parallel tests | Cross-test contamination, flaky | Isolate DB/schema/snapshot per suite |
| Disabling unique/FK constraints to speed up CI | Tests fail to reflect production correctness | Keep identical constraints |

## 18. Runbook when remote partitioning tests time out or fail to finish

An E2E timeout does not only mean "workers are too slow". The manager may not have created partitions, the broker may not have received messages, workers may lack matching bean names, the metadata DB may not be shared, transactions may be locked, or replies may never arrive.

### Step 1 — Freeze evidence, do not restart immediately

Record:

- `jobExecutionId`, `stepExecutionId`s, and expected partition plan.
- Manager/worker images, roles, versions, and broker configuration.
- Request messages/routing keys/queue depth, consumer count, redelivery count, DLQ.
- `JobRepository` state for manager and workers.
- Hikari active/idle/pending and PostgreSQL `pg_stat_activity`.
- Transaction/commit timeline, root-cause errors, and log/trace correlation.

**Do not purge queues or edit metadata statuses immediately** just to make the test green again: you will destroy evidence and lose visibility into whether old workers are still writing.

### Step 2 — Distinguish un-dispatched, un-executed, and un-aggregated

| Observation | Suspected area |
|---|---|
| No partition `StepExecution` in repository | `Partitioner`/manager step did not run or failed before saving metadata |
| Partition executions exist but no requests | Outbound channel/manager/broker publish failure |
| Requests sit in queue with no consumers | Workers not started, subscription/credentials/routing |
| Consumer receives request but no `StepExecution` loaded | Mismatched repository/schema, ID, converter, or `StepLocator` |
| Worker stuck `STARTED` indefinitely | Long processing, DB locks/pool, lost process, stale metadata |
| Worker `COMPLETED` yet manager still waits | Lost reply, aggregator/timeout/polling policy mismatch |
| Manager `COMPLETED` yet output missing | Writer/skip/filter/partition coverage/idempotency bug |
| Output accurate yet manager `FAILED` | Metadata/reply/aggregation failure; repair/restart per contract |

### Step 3 — Find the worker holding a business transaction

With PostgreSQL and appropriate privileges:

~~~sql
SELECT
    pid,
    application_name,
    state,
    wait_event_type,
    wait_event,
    now() - xact_start AS xact_age,
    pg_blocking_pids(pid) AS blockers
FROM pg_stat_activity
WHERE datname = current_database()
ORDER BY xact_age DESC NULLS LAST;
~~~

A worker can block on a row lock while holding a JDBC connection. Hikari's `Connection is not available, request timed out` can be a **symptom** of long-held connections rather than the root cause. Distinguish `Lock`, `IO`, WAL waits, CPU-bound processors, network timeouts, and broker lag.

### Step 4 — Identify the failure boundary

Did the failure occur **before business commit**, **during commit with an uncertain outcome**, or **after commit before metadata/reply**? Inspect output/ledger tables and transaction logs. A `BatchUpdateException` or connection reset does not prove the business transaction never committed.

### Step 5 — Protect state before retrying

Do not redispatch the same partition to a new worker if the old worker can still produce unwanted side effects. Depending on architecture, wait for timeout/stop/drain or enforce fencing/idempotency. Keep the snapshot and partition plan immutable; limit in-flight retry requests.

### Step 6 — Restart the right JobInstance

Use the Spring Batch restart/lifecycle API appropriate to your version and application workflow. Preserve identifying `JobParameters`; never invent a new `run.id` just to bypass failed metadata. In mixed deployments, verify worker compatibility and drain rules.

### Step 7 — Reconcile all data

On the test fixture:

~~~sql
SELECT count(*) AS rows,
       count(DISTINCT event_id) AS unique_ids,
       sum(amount_cents) AS total_amount_cents
FROM processed_events
WHERE snapshot_key = 'snap-test-001';
~~~

Then run both `EXCEPT` queries from section 9.2 to detect both missing rows and bad payloads. For transforming pipelines, compare against the expected transformed set.

### Step 8 — Finalize findings and add a regression test

Document the root cause, failure boundary, reproduction steps, impact on output, applied timeouts, and fix. If a bug only surfaced after 100 random CI runs, turn it into a **deterministic scenario** with barriers/fault injection instead of merely bumping timeouts and calling it done.

## 19. Designing CI quality gates by cost tier

A strong remote partitioning suite does not need to run every chaos test on every single-line Java change. You can tier them:

| Gate | Trigger | Minimum requirements |
|---|---|---|
| **G1: Unit** | Every commit/PR | Range coverage, deterministic partition names, serializer/correlation policies |
| **G2: Worker DB** | Every PR | Reader boundaries, writer idempotency, transaction rollback, no lost updates |
| **G3: Multi-process E2E** | Main PR/merge | Manager + real broker + ≥2 workers + shared metadata, exact expected output |
| **G4: Recovery** | Merge/periodic | Worker kill before/after commit, duplicate replies, broker reconnect, restart |
| **G5: Staging resilience/perf** | Release/periodic | DB/broker outage, mixed versions, load skew, pool budgets, timeouts |

**Gates are process recommendations**, not built-in Spring Batch features. Each environment needs Docker/container runtimes and matching permissions. If CI lacks Docker, do not "replace" Testcontainers with a mock and call it the same test; report unrunnable gates explicitly and keep integration gates in a supported environment.

### 19.1. Preventing flaky tests

- Use **immutable fixtures** with fixed IDs and expected checksums.
- Isolate DB/schema and broker queues per suite/run; never reuse `JobParameters` that collide with old `JobInstance`s.
- Wait on exact **conditions** rather than arbitrary sleep durations.
- Use bounded deadlines with log/metadata artifacts on timeout.
- Clean up worker/broker/DB resources in teardown; ensure no stale process still consumes from the queue.
- Do not put strict performance thresholds inside functional tests on shared CI runners.
- Log seeds, versions, correlation IDs, and fault injection points so tests stay reproducible.
- Never disable unique keys or transaction boundaries just to make tests run faster.

### 19.2. Keep production independent of test harnesses

Fault injection hooks, artificial delays, and message replay endpoints must **exist only or be strictly locked down in test/staging profiles**, with authentication if integration is unavoidable. Never expose public endpoints allowing worker kills, direct `StepExecution` edits, or production message replays.

## 20. Final verification matrix

| Area | Mandatory test case | Goal |
|---|---|---|
| Partition plan | Non-overlapping half-open ranges | No duplicates/gaps |
| Partition plan | 0/1/gapped/overflow inputs | Exact boundaries |
| Step scope | Two partitions running concurrently | Independent reader state |
| Metadata | Worker loads shared `StepExecution` | No spurious executions created |
| Messaging | Out-of-order replies | Correlate to right execution |
| Messaging | Duplicate request/reply | No false success or extra business effects |
| Messaging | Stale reply from previous attempt | Does not overwrite new status |
| Messaging | Missing reply/consumer | Manager enforces deadline and recovery policy |
| Business | Duplicate same key / same payload | Idempotent |
| Business | Duplicate same key / different payload | Conflict detected per contract |
| Business | Exact expected key set | No missing/duplicate/corrupted payloads |
| Transaction | Crash before commit | Proper rollback/restart |
| Transaction | Uncertain commit outcome | Reconcile / idempotent replay |
| Metadata | Business commit before metadata/reply | No double effect |
| Failure | Worker process kill | Broker recovery + accurate `JobRepository` |
| Failure | Broker restart / network cut | No lost work / no infinite hang |
| Failure | DB unavailable / lock timeout | Bounded failure/retry |
| Restart | Same identifying parameters | Same `JobInstance` resumed |
| Restart | Stable partition names/contexts | Reads right checkpoint |
| Ownership | Old worker returns after redispatch | Fencing/idempotency or safe non-overlapping execution |
| Concurrency | ≥2 worker instances overlap | True remote parallelism |
| Resources | Pool/DB locks/queues under load | Stay within budget |
| Performance | 1/2/4/8 workers on same snapshot | Throughput + correctness + bottlenecks |
| Deployment | Mixed image/serializer versions | Compatibility / safe draining |

**A scenario is considered PASS** only when it meets *expected metadata state*, *expected business data state*, and *bounded outcomes*—not merely when the test method exits without throwing an exception.

## 21. Production / code review checklist

- [ ] `Partitioner` tests cover full range, non-overlap, stable names, and boundary conditions.
- [ ] Reader consumes `StepExecutionContext`/`JobParameters` of the **exact partition**, avoiding mutable singletons.
- [ ] Manager and workers point to the **same `JobRepository`** with matching schema/version.
- [ ] Worker step name / `StepLocator` / message converters match the actual runtime contract.
- [ ] E2E suite runs manager + real broker + at least two separate worker **processes**.
- [ ] Tests prove worker processes genuinely execute concurrently, not merely queue requests.
- [ ] `JobInstance`, `JobExecution`, `StepExecution`, and logical partition identity are kept distinct.
- [ ] Replies correlate by execution identity and discard duplicates/stale results.
- [ ] Timeout/recovery policies handle dead workers and lost replies cleanly; no infinite waits.
- [ ] Tests cover message redelivery/requeue/ACK semantics of the target broker.
- [ ] Input snapshots are immutable, and partition plans/reader checkpoints stay stable across restarts.
- [ ] Writer is idempotent by **business key**, never relying solely on `stepExecutionId` for deduplication.
- [ ] Duplicate IDs with mismatched payloads are detected or handled per version contract.
- [ ] Crash-before-commit and crash-after-commit are tested **separately**.
- [ ] Strategy exists for uncertain commit outcomes; never infer DB state from exceptions alone.
- [ ] Tests cover stale workers continuing after redispatch, with fencing/ownership where needed.
- [ ] Never manually edit `BATCH_*` tables to force a successful status.
- [ ] Bounded timeouts and test hooks/barriers keep race testing deterministic.
- [ ] Business key sets and checksums are reconciled after **every** critical failure scenario.
- [ ] Monitor broker queue age, worker concurrency, pool pending counts, DB locks, and slowest partition.
- [ ] Plan exists for mixed-version rolling deployments, worker draining, and serializer compatibility.
- [ ] CI enforces appropriate gates and clearly tracks any gates unsupported in the current environment.

## 22. Hands-on exercises

### Exercise 1 — Catching an off-by-one ID bug

Use the 1,003-event fixture from section 4. Create `IdRangePartitioner` with four partitions and intentionally change the reader condition from `event_id < :toExclusive` to `event_id <= :toExclusive`. Run the worker integration test and verify:

1. Certain boundary IDs are read by two partitions.
2. Unique keys prevent duplicate output rows, yet read/write attempt counts may increase.
3. The **partition coverage/exclusivity** test fails, even if `processed_events` still ends up with 1,003 rows thanks to `DO NOTHING`.

### Exercise 2 — Testing out-of-order replies

Create three test execution IDs for P0, P1, P2; deliver fake replies in order P2, P0, P1. Assert the aggregator reports the right completed set. Repeat with P0, P0, P1 and confirm **P2 remains incomplete**. Next, send a `FAILED` reply followed by a `COMPLETED` reply for the same execution; verify the policy never turns the job into success.

### Exercise 3 — Building multi-process E2E

Using PostgreSQL + RabbitMQ Testcontainers, one manager, and two separate worker Java processes/containers: configure the shared `JobRepository`, worker step, request/reply channels, and `StepExecutionRequestHandler` matching your Spring Batch Integration version. Launch the job with `snapshotKey="snap-test-001"`, prove at least two worker instances handle distinct partitions, and verify bidirectional `EXCEPT` reconciliation returns zero mismatches.

### Exercise 4 — Worker killed before commit

Inject a controlled fault after a worker reads a chunk but before committing. Kill the process, let the broker/manager detect the failure per policy, and restart the **same `JobInstance`**. Verify the expected key set, `BATCH_STEP_EXECUTION` status, rollback/retry counters, and absence of ghost writes.

### Exercise 5 — Worker killed after business commit

In a topology where business DB and metadata/broker have independent boundaries, let the writer commit and crash before updating metadata or replying. Trigger redelivery/restart. Test first with a writer lacking a unique business key to observe the double-effect risk in staging, then add an idempotency guard and verify exact output.

### Exercise 6 — Late reply from an old execution

Hold a reply from a prior attempt, let the manager/worker proceed with a new attempt, and then replay the old reply. Assert the new attempt's metadata status is not overwritten and the manager does not double-count partitions. Verify correlation relies on the **shared repository** rather than trusting message status fields alone.

### Exercise 7 — Long-running hot key

Create a workload where 80% of events belong to one account and the writer updates an aggregate row. Compare 1/2/4/8 workers; measure PostgreSQL `pg_blocking_pids`, Hikari pending counts, throughput, and retries. Redesign the workflow to write append-only events and aggregate per account afterward; verify correctness and measured gains.

### Exercise 8 — Scaling workers and startup overhead

Compare 2 always-on workers against scaling from zero up to 8 worker pods. Measure scheduler → consumer ready → first chunk commit → job completion, along with DB connection budgets. A small job may have good steady-state throughput yet poor wall-clock time due to startup overhead; explain the trade-off for a concrete SLA.

### Exercise 9 — Data reconciliation instead of row counting

Prepare expected IDs 1..1003; introduce a test fault where a worker processes ID 251 twice and skips ID 252. If the output table lacks a unique constraint in a **controlled staging test**, total row count may still be 1003. Write assertions checking exact key sets, multiplicity, and payloads to catch the bug. Keep unique constraints enabled in production configurations.

### Exercise 10 — Writing a timeout runbook

Suppose the manager publishes 12 requests, `JobRepository` shows 12 worker executions with only 11 `COMPLETED`, the queue has zero pending messages, the last worker pod was killed, and the manager waits indefinitely for its reply. Write the diagnostic order across broker logs, `StepExecution` states, business DB commits, and old ownership; describe data-safe recovery/restart and alert thresholds.

**Self-check questions:** Why is `JobExecution.COMPLETED` insufficient to prove business output is accurate? What is the difference between remote partitioning and remote chunking? Why must `StepExecutionRequest` point to an execution already persisted in the shared repository? Does `gridSize=16` guarantee 16 worker pods run simultaneously? Why does `ON CONFLICT DO NOTHING` both aid idempotency and risk masking wrong payloads? When does a commit error leave the client uncertain whether the transaction succeeded? Why avoid `Thread.sleep` to prove races? Why do restarts require the same identifying parameters and partition plan? Which execution identity should late replies be matched against? How do you test that a worker genuinely died rather than merely being interrupted?

## 23. Summary

**Testing remote partitioning** requires viewing Spring Batch as a **distributed system with explicit transaction boundaries**, not just a step with multiple threads. The manager creates partition `StepExecution`s, the broker transports requests/replies, workers process data, `JobRepository` persists metadata, and the business database receives results. A failure at any boundary can cause **delayed or duplicate requests/replies, stale execution states, mistimed retries, and repeated business side effects**.

A solid test strategy progresses from **`Partitioner` unit tests → worker database integration → broker/metadata integration → multi-process E2E → fault injection/restart**. At every layer, verify **exact business key sets, per-execution status, bounded timeouts, correlation, and idempotency**. Multiple delivery attempts may occur, yet only one valid business effect is permitted; a reply may be lost, yet data must never be lost or reported as a false success.

**The ultimate criterion is not "all 16 partitions finished", but rather: after concurrency, crashes, redelivery, and restarts, all valid data remains accurate, execution state is explainable, and the system recovers according to a verified procedure.**
