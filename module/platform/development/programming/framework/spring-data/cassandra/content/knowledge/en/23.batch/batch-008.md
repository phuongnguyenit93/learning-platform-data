# Limits on Size, Statement Count, and Timeout

## 1. Why Can Large Batches in Cassandra Be Slower Than Individual Writes?

In Spring Data Cassandra, an application may need to write multiple related mutations: creating a group of events for the same customer, updating several columns of a partition, or persisting changes that need coordination. Apache Cassandra provides the CQL `BATCH` statement and Java Driver provides `BatchStatement`, yet the word "batch" is very easy to misunderstand.

A developer used to JDBC might reason: "Instead of sending 1,000 `INSERT`s, let's pack them all into one batch to save network round trips and run faster." With Cassandra, that approach is **usually wrong if the 1,000 rows span multiple partitions**. The coordinator must route mutations to the respective replicas; if using a **logged batch**, it also must coordinate the batchlog. A huge request puts pressure on memory, network, latency, and timeouts; a cross-partition batch also lacks SQL-transaction isolation.

This lesson focuses on three groups of limits:

1. **Batch size**: total mutation volume (bytes) that Cassandra must receive, parse, and apply.
2. **Statement count and partition count**: number of writes and spread across partitions that the coordinator must handle.
3. **Timeout**: time budgets across the API, Java Driver, and coordinator/replicas; a timeout does not necessarily imply rollback.

The goal is not to find a single "magic number" for every cluster, but to design **measurable limiting policies** suited to the batch type, RF/CL, row sizes, and real workload.

Within the `SPRING_DATA_CASSANDRA` module, we will use CQL, `CqlSession`, `BatchStatement`, entity mapping, and repositories in the context of **query-driven** table design, partition keys, consistency levels, paging, and distributed performance.

### Learning Outcomes

After this lesson, you will be able to:

- Explain the differences between `LOGGED`, `UNLOGGED`, and `COUNTER` batches.
- Distinguish byte limits, statement counts, and distinct partition counts; know why counting only `INSERT`s is insufficient.
- Read, understand, and evaluate Cassandra's batch-size warnings/configurations without confusing them with HTTP request sizes.
- Place service-level guardrails before constructing a `BatchStatement` with the Java Driver.
- Choose timeouts, consistency, and retry policies according to **uncertain-outcome** error semantics.
- Write integration/load tests measuring statement count, payload, partitions, and p95/p99 latency.
- Know when **not to use a batch** and instead use bounded-concurrency asynchronous writes.

> **Version scope:** Examples use Spring Boot 3.x, modern Spring Data Cassandra, and Java Driver 4.x. Specific `cassandra.yaml` properties, default warning thresholds, or builder APIs may vary by Cassandra/Driver version; always verify on your actual cluster. Numbers like `8 statements`, `4 KiB`, or `2 seconds` in the examples are **illustrative application limits**, not standard Cassandra caps.

## 2. BATCH Is a Group of Mutations, Not a General Bulk-Loader

### 2.1. Basic CQL

Example of two inserts into the same partition:

```sql
BEGIN UNLOGGED BATCH

  INSERT INTO learning.events_by_tenant_day (
    tenant_id, event_day, event_at, event_id, event_type, payload
  ) VALUES (
    11111111-1111-1111-1111-111111111111,
    '2026-11-25',
    '2026-11-25T09:00:00Z',
    22222222-2222-2222-2222-222222222222,
    'VIEW', 'View product'
  );

  INSERT INTO learning.events_by_tenant_day (
    tenant_id, event_day, event_at, event_id, event_type, payload
  ) VALUES (
    11111111-1111-1111-1111-111111111111,
    '2026-11-25',
    '2026-11-25T09:01:00Z',
    33333333-3333-3333-3333-333333333333,
    'CART', 'Add to cart'
  );

APPLY BATCH;
```

This is **one CQL batch request** containing **two mutation statements**. They share the same partition key `(tenant_id, event_day)` but have different clustering keys.

You cannot arbitrarily put `SELECT`, DDL statements, or other CQL types into `BATCH`: this mechanism is strictly for CQL-supported mutation statements.

### 2.2. The Coordinator Still Has Work to Do

```mermaid
flowchart TD
    A["Spring service"] --> B["BatchStatement<br/>N mutations"]
    B --> C["Coordinator"]
    C --> D{"How many partitions?"}
    D -->|"Single partition"| E["Replicas of one partition"]
    D -->|"Multiple partitions"| F["Multiple replica sets / token ranges"]
    F --> G{"LOGGED?"}
    G -->|"Yes"| H["Batchlog + coordinate mutations"]
    G -->|"No"| I["No batchlog protecting cross-partition"]
    E --> J["ACK per write CL"]
    H --> J
    I --> J
```

**The size of a CQL batch is not simply a sum of round trips saved.** A coordinator can end up doing much more work when a batch is packed too large or scattered across many partitions.

### 2.3. Four Quantities to Monitor Independently

| Quantity | Example | Why Does It Matter? |
| --- | --- | --- |
| **Statement count** | 8 `INSERT` statements | More mutations increase parse/coordination work and objects to process. |
| **Serialized mutation bytes** | 3 KiB or 300 KiB | Can trigger large-batch warnings/rejections; does not scale linearly with CQL statement count. |
| **Distinct partition count** | 1 or 8 partitions | Determines replica/coordinator fan-out; cross-partition batches are costlier. |
| **Execution time** | p95 20 ms or 2 s | Depends on replicas, CL, batchlog, contention, payloads, and cluster load. |

Never control only one quantity. A batch of **2 statements** where each row holds a 2 MiB payload can be worse than a batch of **10 statements** with 100-byte payloads; a batch of **8 statements across eight partitions** behaves very differently from eight statements in one partition.

## 3. Designing a Schema for a Clear Single Partition

### 3.1. Lab Keyspace

```sql
-- RF=1 is only for a single-node lab in DC dc1.
CREATE KEYSPACE IF NOT EXISTS learning
WITH replication = {
    'class': 'NetworkTopologyStrategy',
    'dc1': 1
};
```

**RF=1 cannot test 2/3 quorums or replica-loss behavior.** In multi-node deployments, RF and DC must match your real topology/keyspace.

### 3.2. Table Storing Events by Tenant/Day

```sql
CREATE TABLE IF NOT EXISTS learning.events_by_tenant_day (
    tenant_id uuid,
    event_day date,
    event_at timestamp,
    event_id uuid,
    event_type text,
    payload text,
    PRIMARY KEY ((tenant_id, event_day), event_at, event_id)
) WITH CLUSTERING ORDER BY (
    event_at DESC,
    event_id ASC
);
```

| Component | Role |
| --- | --- |
| `(tenant_id, event_day)` | Composite partition key: events for a tenant on the same day reside in one partition. |
| `event_at` | First clustering column: reads chronologically within the partition. |
| `event_id` | Second clustering column: disambiguates events with the same timestamp. |
| `event_type`, `payload` | Regular columns; payload length directly contributes to mutation size. |

Batching two rows on the same day/tenant is a **single-partition batch**. Changing `event_day` or `tenant_id` creates a **multi-partition batch**, even when all statements target the same table.

### 3.3. Read Query Matching the Query Pattern

```sql
SELECT event_at, event_id, event_type, payload
FROM learning.events_by_tenant_day
WHERE tenant_id = 11111111-1111-1111-1111-111111111111
  AND event_day = '2026-11-25'
  AND event_at >= '2026-11-25T00:00:00Z'
  AND event_at < '2026-11-26T00:00:00Z'
LIMIT 50;
```

This illustrates a **single-partition** query with a clustering key range. Batching is irrelevant for `SELECT` queries; batching's domain is **writing mutations**.

**Date convention:** If `event_day` is computed in `Asia/Ho_Chi_Minh`, convert both bounds of the business day to the corresponding UTC instants. Do not hardcode `00:00Z` boundaries just because seed examples use UTC.

## 4. LOGGED, UNLOGGED, and COUNTER: Choose Correctly Before Measuring Size

### 4.1. LOGGED Batch

```sql
BEGIN BATCH
  INSERT INTO learning.events_by_tenant_day (...) VALUES (...);
  INSERT INTO learning.events_by_tenant_day (...) VALUES (...);
APPLY BATCH;
```

The snippet above uses `...` to represent an **illustrative structure**, not complete runnable CQL.

`BEGIN BATCH` defaults to a **logged batch**. Cassandra writes batch info to the **batchlog** to help guarantee that accepted batch mutations are **eventually applied** if a failure hits the coordination path. It makes sense when atomicity of a mutation group is needed, yet:

- **No SQL-transaction isolation across multiple partitions.** Readers can observe partial changes at intermediate moments.
- **No automatic rollback** for already-applied mutations when the client reports a timeout.
- **The batchlog does not make cross-partition batches faster for bulk inserts**; it adds coordination and I/O.
- **Does not provide business-layer exactly-once.** Retries after timeout must consider IDs, write timestamps, TTLs, and accompanying write effects.
- Does not replace LWT when `IF version = ?` is needed to prevent lost updates.

### 4.2. UNLOGGED Batch

```sql
BEGIN UNLOGGED BATCH
  UPDATE learning.events_by_tenant_day
  SET event_type = 'VIEW'
  WHERE tenant_id = 11111111-1111-1111-1111-111111111111
    AND event_day = '2026-11-25'
    AND event_at = '2026-11-25T09:00:00Z'
    AND event_id = 22222222-2222-2222-2222-222222222222;

  UPDATE learning.events_by_tenant_day
  SET event_type = 'CART'
  WHERE tenant_id = 11111111-1111-1111-1111-111111111111
    AND event_day = '2026-11-25'
    AND event_at = '2026-11-25T09:01:00Z'
    AND event_id = 33333333-3333-3333-3333-333333333333;
APPLY BATCH;
```

`UNLOGGED` does not use a batchlog to protect atomicity across partitions. For **mutations within the same partition**, it is usually the right choice when the application genuinely needs to coordinate a small group of writes.

**Do not pack multiple partitions into UNLOGGED just because it is faster than LOGGED.** If one replica/partition fails, the application can see only part of the group applied; even when every operation has a tiny payload, the coordinator still must route to multiple replica sets.

### 4.3. COUNTER Batch

Counters have semantics distinct from regular `bigint` columns:

```sql
CREATE TABLE IF NOT EXISTS learning.event_counts_by_tenant (
    tenant_id uuid,
    event_day date,
    event_type text,
    total counter,
    PRIMARY KEY ((tenant_id, event_day), event_type)
);

BEGIN COUNTER BATCH
  UPDATE learning.event_counts_by_tenant
  SET total = total + 1
  WHERE tenant_id = 11111111-1111-1111-1111-111111111111
    AND event_day = '2026-11-25'
    AND event_type = 'VIEW';
APPLY BATCH;
```

Never mix counter mutations with non-counter mutations in the same batch. Counter increments are **not idempotent**: on timeout followed by an uncontrolled retry, values can increment multiple times.

If the goal is to increment counts once per event in an ingestion stream requiring exactly-once, a counter batch by itself **does not** handle deduplication.

### 4.4. Quick Comparison Table

| Type | When Appropriate | When to Avoid |
| --- | --- | --- |
| **LOGGED** | Small mutation groups genuinely needing eventual batch atomicity within Cassandra's supported scope. | Packing hundreds/thousands of multi-partition records just to "boost throughput". |
| **UNLOGGED** | Small **same-partition** mutation groups needing a single semantic request. | Multiple partitions when the application requires all-or-nothing guarantees. |
| **COUNTER** | Valid counter mutations; never mix with regular columns. | Writes with non-idempotent retries or wanting transactions with regular tables. |
| **No batch** | Independent writes across multiple partitions. | When proven coordinated atomicity conditions are genuinely required. |

## 5. Batch Size Limits: Count Bytes, Not Lines of Code

### 5.1. Cassandra Has Warning and Rejection Thresholds

In many Cassandra versions, `cassandra.yaml` defines settings like:

- `batch_size_warn_threshold_in_kb` — threshold for emitting oversized-batch warnings.
- `batch_size_fail_threshold_in_kb` — threshold where batches grow so large requests can be rejected.
- `unlogged_batch_across_partitions_warn_threshold` — warning threshold when an **unlogged batch spans too many partitions**, not a global statement count.

Several common versions/configs have reference points near **5 KiB warn** and **50 KiB fail** for batch size, yet **never treat those numbers as immutable rules**. Thresholds vary by version, cluster configuration, or Cassandra-compatible product.

For a guide that cannot inspect a specific project's `cassandra.yaml`, the right approach is to **name the properties, their meaning, and how to verify them**, rather than claiming to have read production configs.

### 5.2. Server-Measured Size Differs From CQL String Length

Example of two queries with identical statement counts:

```text
Batch A: 2 INSERTs, ~100 bytes payload each
Batch B: 2 INSERTs, ~200 KiB payload each

Statement counts are equal, yet batch sizes differ drastically.
```

Cassandra cares about the size of serialized mutations transmitted and processed; it does **not** simply use the length of the `BEGIN BATCH...APPLY BATCH` string or Java `payload.length()` (UTF-16 chars) as the official metric.

Contributing components include:

- Number and size of partition/clustering keys.
- Length and encoding of `text`, `blob`, collection, and UDT columns.
- Mutation metadata/overhead, timestamps, TTLs/tombstones.
- Statement count, written column count, and mutation types.
- Actual encoding in the native protocol and storage engine.

**A client-side UTF-8 byte estimate is only a conservative approximation**, not a replacement for the coordinator's measurement. Actual measurements during load testing are needed to confirm whether a specific batch trips warnings.

### 5.3. Individual Limits for a Single Large Statement

An INSERT with a payload of several hundred KiB is still **one large mutation**. Splitting a 2-statement batch into two single statements does not automatically make a large-row design good; you must evaluate payload modeling, cell sizes, partitions, native frame limits, and server/driver limits.

If data consists of large content or binary files, it is usually worth considering object storage for blobs while keeping only metadata/URIs in Cassandra, depending on product requirements.

### 5.4. Application-Level Guardrails

An **example policy, not a Cassandra default configuration**:

| Metric | Illustrative Service Cap | Interpretation |
| --- | --- | --- |
| Statements/batch | Max **8** | Keeps mutation groups small and easy to analyze. |
| Distinct partitions/batch | **1** for UNLOGGED path | Prevents using the coordinator as a bulk distributor. |
| Estimated bytes/batch | Max **4 KiB** | Guard before sending; still monitor server warnings. |
| Driver timeout | **2 seconds** | Chosen per SLO; does not promise every request finishes in 2s. |
| Concurrent batches | e.g., **8–16** per worker | Applies backpressure; tune after benchmarking. |

These numbers were chosen to **illustrate guardrails**. Production must base limits on payload distributions, partition sizes, CL, node count, latency SLOs, and request volume. Do not blindly copy numbers across systems with different throughput profiles.

## 6. Statement Count and Distinct Partition Count Limits

### 6.1. Why "Max 100 INSERTs Per Batch" Is Insufficient

Suppose an API allows up to 100 mutations:

- 100 INSERTs into **one partition**, tiny payloads → a relatively focused group, though still potentially too large.
- 100 INSERTs into **100 distinct partitions** → the coordinator fans out work to many replica sets, driving up latency and batchlog work if LOGGED.
- 1 INSERT writing a huge collection → can still blow through the byte budget.

Statement count is therefore a **supplementary limit**, not a substitute for byte size or partition count.

### 6.2. There Is No Universal Safe Statement Threshold

There is no rule "Cassandra safely allows at most N statements in every batch" across all workloads/versions. Server warnings typically focus on **serialized batch size** and **partition count of unlogged batches**, while applications should still enforce a **max statements** cap to block anomalous requests.

Factors when choosing N:

1. Mutation sizes at p50/p95/p99.
2. Distinct partition count and replica placement.
3. Number of columns written / collection sizes.
4. CL / serial CL, and whether LWT is used.
5. Timeouts and end-to-end latency budgets.
6. Concurrent batches hitting coordinators.
7. Safe retry capability after errors.
8. Throughput targets vs. p99 latency.

### 6.3. Group by Partition Properly Before Considering a Batch

With key `(tenant_id,event_day)`, grouping must examine **both components**, not just `tenant_id`.

```text
Input 6 events:
  tenant A, day 25: 3 events  -> group 1
  tenant A, day 26: 2 events  -> group 2
  tenant B, day 25: 1 event   -> group 3
```

A sensible ingestion algorithm can group by partition and only batch small groups that genuinely require atomicity; remaining independent writes can be sent individually with bounded concurrency.

**Do not lump all groups into one giant LOGGED batch** just to make a single Java method call.

### 6.4. Controlling Partition Count Matters for UNLOGGED

Cassandra can warn when an unlogged batch spans multiple partitions. Such a warning is not an instruction to "switch UNLOGGED to LOGGED for all bulk ingests". For independent writes, the right fix is usually **splitting requests** or lowering concurrency/size, not adding batchlog overhead.

## 7. Multi-Layer Timeouts: API, Driver, and Server

### 7.1. Time Budget Diagram

```mermaid
flowchart LR
    A["HTTP deadline / job budget"] --> B["Spring service"]
    B --> C["Java Driver request timeout"]
    C --> D["Coordinator / replica work"]
    D --> E["Cassandra server timeouts"]
    E --> F["ACK or timeout"]
    F --> G["Service response / retry"]
```

Different layers can have different deadlines/timeouts:

| Layer | Example | Consequence if Hit |
| --- | --- | --- |
| **HTTP/gateway deadline** | 5 seconds | Client may drop connection while Cassandra continues processing. |
| **Service/job budget** | 4 seconds for all steps | Insufficient time left for consecutive retries. |
| **Java Driver request timeout** | `setTimeout(Duration.ofSeconds(2))` | Client stops waiting per driver policy. |
| **Cassandra write timeout** | Server write-request timeout setting | Coordinator may not receive enough ACKs in time. |
| **Batchlog, replicas, network** | Load, contention, RTT, and disk | Increases latency, risking budget exhaustion or timeouts. |

Do not treat `setTimeout(2s)` as a guarantee that **"the batch was not applied if it exceeded 2 seconds"**. A timeout only indicates **no completion response arrived within the deadline/conditions**, not a rollback mechanism.

### 7.2. Java Driver 4.x Request Timeout

With `BatchStatement`, timeouts can be set directly on the statement/builder (depending on API version). Conceptually:

```java
BatchStatement batch = BatchStatement
    .builder(DefaultBatchType.UNLOGGED)
    .addStatement(firstBoundStatement)
    .addStatement(secondBoundStatement)
    .setTimeout(Duration.ofSeconds(2))
    .build();

session.execute(batch);
```

This assumes `firstBoundStatement` and `secondBoundStatement` are already prepared and validly bound; it is not a standalone runnable program.

Do not set arbitrarily huge timeouts to "never time out": slow requests tie up client, coordinator, and worker resources. Conversely, setting them too short triggers false timeouts and retry storms when the cluster is busy.

### 7.3. Write CL Affects Latency and Availability

In a single-DC keyspace with RF=3:

| CL | ACKs Needed in Local DC | Tradeoff |
| --- | ---: | --- |
| `LOCAL_ONE` | 1 replica | Can respond faster, though fewer replicas acknowledge. |
| `LOCAL_QUORUM` | 2 replicas | Raises acknowledgment requirement; can raise latency and unavailable errors on node failures. |
| `ALL` | 3 replicas | Sensitive to any slow or unavailable replica. |

These numbers illustrate **local RF=3** only. With RF=1 in a lab, `LOCAL_QUORUM` needs just one replica.

Batches still follow request/mutation CL per Cassandra rules; **raising CL does not make an oversized batch good**, nor does it give cross-partition writes isolation.

### 7.4. LOGGED Batch Timeouts and Retries

A LOGGED batch adds batchlog work. When the client times out, some mutations may already have applied, the batchlog may be pending replay, or the operation may have finished with the response lost in transit. The system needs **state reconciliation**, not an assumed rollback.

Distinguish between:

- **Driver timeout**: client chose to stop waiting.
- **Coordinator write timeout**: coordinator did not get enough replica responses in time.
- **Unavailable**: insufficient replicas available for CL.
- **Invalid query / batch too large**: invalid statement or rejected by size cap; fix the request/policy.

Never catch everything into `RuntimeException("Batch failed")` and retry endlessly.

## 8. Java Driver 4.x Example: Small, Same-Partition Batch With Guardrails

### 8.1. Write DTO

```java
package com.example.events.write;

import java.time.Instant;
import java.time.LocalDate;
import java.util.UUID;

public record EventWrite(
    UUID tenantId,
    LocalDate eventDay,
    Instant eventAt,
    UUID eventId,
    String eventType,
    String payload
) {
}
```

Each event has an **identifiable primary key**; never generate a fresh UUID on each retry if you want to avoid writing the same event into multiple duplicate rows.

### 8.2. Gateway Using a Prepared Statement

The example below intentionally:

- Accepts only **1–8 statements** per call.
- Accepts only **the same `tenantId` and `eventDay`**.
- Estimates bytes from UTF-8 payloads plus conservative overhead; this is **not the true serialized mutation size**.
- Uses `UNLOGGED` for a small same-partition group.
- Sets CL and timeout per an **example policy**.
- Does not mark idempotent before proving mutations can retry safely.

```java
package com.example.events.write;

import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.time.LocalDate;
import java.util.HashSet;
import java.util.List;
import java.util.Objects;
import java.util.Set;
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.BatchStatement;
import com.datastax.oss.driver.api.core.cql.BatchStatementBuilder;
import com.datastax.oss.driver.api.core.cql.DefaultBatchType;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;

public final class EventBatchGateway {

    private static final int MAX_STATEMENTS = 8;
    private static final long MAX_ESTIMATED_BYTES = 4 * 1024;
    private static final long ESTIMATED_OVERHEAD_PER_ROW = 128;

    private final CqlSession session;
    private final PreparedStatement insertEvent;

    public EventBatchGateway(CqlSession session) {
        this.session = session;
        this.insertEvent = session.prepare(
            "INSERT INTO learning.events_by_tenant_day " +
            "(tenant_id, event_day, event_at, event_id, " +
            "event_type, payload) VALUES (?, ?, ?, ?, ?, ?)"
        );
    }

    public void writeSmallSamePartitionBatch(List<EventWrite> events) {
        Objects.requireNonNull(events, "events");

        if (events.isEmpty()) {
            return;
        }

        if (events.size() > MAX_STATEMENTS) {
            throw new IllegalArgumentException(
                "Exceeded application statement count limit"
            );
        }

        EventWrite first = events.get(0);
        if (first == null) {
            throw new IllegalArgumentException("First event is null");
        }

        UUID tenantId = first.tenantId();
        LocalDate eventDay = first.eventDay();

        if (tenantId == null || eventDay == null) {
            throw new IllegalArgumentException("Partition key is required");
        }

        long estimatedBytes = 0;
        Set<String> seenKeys = new HashSet<>();

        for (EventWrite event : events) {
            if (event == null
                    || event.eventAt() == null
                    || event.eventId() == null
                    || event.eventType() == null
                    || event.payload() == null) {
                throw new IllegalArgumentException("Invalid event");
            }

            if (!tenantId.equals(event.tenantId())
                    || !eventDay.equals(event.eventDay())) {
                throw new IllegalArgumentException(
                    "UNLOGGED batch must share a single partition"
                );
            }

            // Catch duplicate primary keys within the batch input itself.
            // CQL timestamp has millisecond precision.
            String key = event.eventAt().toEpochMilli()
                + "/" + event.eventId();
            if (!seenKeys.add(key)) {
                throw new IllegalArgumentException(
                    "Duplicate clustering key in batch"
                );
            }

            estimatedBytes +=
                event.eventType().getBytes(
                    StandardCharsets.UTF_8).length
                + event.payload().getBytes(
                    StandardCharsets.UTF_8).length
                + ESTIMATED_OVERHEAD_PER_ROW;

            if (estimatedBytes > MAX_ESTIMATED_BYTES) {
                throw new IllegalArgumentException(
                    "Batch exceeds estimated byte budget"
                );
            }
        }

        BatchStatementBuilder builder =
            BatchStatement.builder(DefaultBatchType.UNLOGGED);

        for (EventWrite event : events) {
            builder.addStatement(insertEvent.bind(
                event.tenantId(),
                event.eventDay(),
                event.eventAt(),
                event.eventId(),
                event.eventType(),
                event.payload()
            ));
        }

        BatchStatement batch = builder
            .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
            .setTimeout(Duration.ofSeconds(2))
            .setIdempotent(false)
            .build();

        session.execute(batch);
    }
}
```

Reading the code in flow:

1. **Validate inputs** before building `BatchStatement`.
2. **Control distinct partition count** by requiring all events to share the same composite partition key.
3. **Cap statement count**; never let callers submit 10,000 events as one batch.
4. **Estimate bytes** via UTF-8; `128` bytes/row overhead is only a defensive estimate and **does not certify** compliance with Cassandra server thresholds.
5. **Prepared/bound statements** bind `UUID`, `LocalDate`, `Instant`, and `String` types cleanly, avoiding CQL string concatenation.
6. **No auto-retry** since `setIdempotent(false)`; only mark idempotent and enable retries once application design proves it safe.
7. **2-second timeout** is a sample budget; it does not guarantee the batch did not apply if the response is lost.
8. **Never auto-chunk arbitrary inputs** into consecutive batches when the caller expects all-or-nothing across the whole list.

### 8.3. Rule About estimatedBytes

Gateway estimation catches **obviously oversized payloads**, yet it is not the official measurement of the driver/coordinator:

```text
estimatedBytes =
  sum(UTF8(eventType) + UTF8(payload) + roughOverhead)

serializedMutationSize != estimatedBytes
```

Reasons include keys/timestamps/protocol metadata, column data, and internal representations. Combine **client guards + server logs/warnings + integration/load tests**.

If you need exact mutation byte size, do not try to reimplement Cassandra internals to replace server thresholds, because codecs and versions can change.

### 8.4. What If the Batch No Longer Shares One Partition?

The gateway above **intentionally rejects it**. That is a safety feature by design, not a missing feature. If writing across multiple partitions is genuinely needed, examine the business goal:

- **Independent writes**: send individually and asynchronously with bounded concurrency.
- **Need coordinated eventual application of a group**: evaluate a very small logged batch with explicit limits/semantics.
- **Need multi-step transactional invariants**: design workflows/idempotency/outbox/reconciliation rather than assuming LOGGED batches give ACID isolation.

## 9. Spring Data Cassandra Layer Limits: Do Not Confuse saveAll With Batch

Spring Data Cassandra provides entity mapping, `CassandraRepository`, and `CassandraTemplate` for writing data.

Example entity for `events_by_tenant_day`:

```java
package com.example.events.domain;

import java.time.Instant;
import java.time.LocalDate;
import java.util.UUID;

import org.springframework.data.cassandra.core.cql.Ordering;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyType;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("events_by_tenant_day")
public class EventEntity {

    @PrimaryKeyColumn(
        name = "tenant_id",
        type = PrimaryKeyType.PARTITIONED,
        ordinal = 0
    )
    private UUID tenantId;

    @PrimaryKeyColumn(
        name = "event_day",
        type = PrimaryKeyType.PARTITIONED,
        ordinal = 1
    )
    private LocalDate eventDay;

    @PrimaryKeyColumn(
        name = "event_at",
        type = PrimaryKeyType.CLUSTERED,
        ordinal = 0,
        ordering = Ordering.DESCENDING
    )
    private Instant eventAt;

    @PrimaryKeyColumn(
        name = "event_id",
        type = PrimaryKeyType.CLUSTERED,
        ordinal = 1,
        ordering = Ordering.ASCENDING
    )
    private UUID eventId;

    @Column("event_type")
    private String eventType;

    private String payload;

    protected EventEntity() {
    }

    // Add constructors/factories, getters/setters, and validation
    // if using this entity for writes via template/repository.
}
```

**Distinguish clearly:**

- `repository.save(entity)` is the Spring Data API to save a single entity.
- `repository.saveAll(entities)` saves multiple entities; **never assume** it always emits **one CQL BEGIN BATCH** with the exact LOGGED/UNLOGGED semantics you want.
- `CassandraTemplate` exposes write and batch operations depending on version. Read the API for your project's Spring Data Cassandra version before setting statement limits and CL.
- `CqlSession` / Java Driver `BatchStatement` is the transparent approach when you need **explicit control over batch type and individual statements**.

### 9.1. Do Not Accidentally Call saveAll for Tens of Thousands of Entities in One Request

Even though `saveAll` is not a CQL batch by default, passing huge collections into one method call can still cause:

- Materializing giant lists in RAM.
- Inflating HTTP request duration and causing uncertain timeouts.
- Difficulty enforcing backpressure or rate limits.
- Difficulty reconciling individual mutation outcomes on failure.
- Sudden load spikes across coordinators/replicas.

For true bulk ingestion, design a **streaming/chunking/bounded-concurrency pipeline** tailored to repository/template APIs rather than equating "one Java method" with an atomic Cassandra operation.

### 9.2. Choosing the Write Path by Requirement

| Requirement | API to Consider | What to Control |
| --- | --- | --- |
| Save one entity | Repository `save` / `CassandraTemplate` | Partition key, CL, mapping, TTL/version. |
| Write small same-partition group | Java Driver `UNLOGGED BatchStatement` or matching batch API | Statement/byte limits, shared key, timeout. |
| Write small cross-partition group needing batchlog semantics | `LOGGED BatchStatement` with strict review | Batchlog, lack of isolation, retries, coordinator load. |
| Ingest millions of independent events | Separate async/reactive writes with backpressure | Concurrency, chunking, throughput, token-aware routing. |
| Versioned CAS write | `@Version` / appropriate LWT | Serial consistency, conflicts, timeouts; never span partitions freely. |
| Increment counters | Counter update / counter batch | Not idempotent; extreme caution on retries. |

## 10. Batches and Partitioned Queries: Same Request Does Not Mean Same Data

In our example table, all events for `tenant A, event_day 25` share a partition key, while events on day 26 live in a different partition.

```text
Group A:
  (tenant=A, day=25) -> events e1, e2, e3

Group B:
  (tenant=A, day=26) -> events e4, e5

Group C:
  (tenant=B, day=25) -> events e6, e7
```

If grouping to match the query pattern, partition by `(tenantId, eventDay)`, and never put all groups into one batch just because they share a tenant.

### 10.1. Common Time-Bucket Pitfall

For example, timestamp `2026-11-24T18:30:00Z` falls on **November 25** in Vietnam time:

```java
import java.time.Instant;
import java.time.ZoneId;

var day = Instant.parse("2026-11-24T18:30:00Z")
    .atZone(ZoneId.of("Asia/Ho_Chi_Minh"))
    .toLocalDate();
```

If Writer A derives the date in UTC while Writer B uses `Asia/Ho_Chi_Minh`, the same event can be written into **two different partitions**. BATCH does not fix wrong partition keys; same-partition input guards cannot detect business inconsistencies if bucket calculation rules diverge.

Centralize `event_day` calculation in one place and test timezones. For dates in regions with DST, use `LocalDate` + `ZoneId`, never hardcoded +24h offsets.

### 10.2. Hot Partitions Remain a Risk

Single-partition batches avoid multi-partition coordinator overhead, yet if one tenant produces millions of events/day, that partition still becomes huge/hot. Consider hourly buckets, controlled sharding, or a different query table based on measured partition sizes and read patterns.

**Never enlarge batches to "cure" a hot partition.** Doing so can hit the same coordinator/replicas with an even larger burst.

## 11. Setting Timeouts and Concurrency Around Real Budgets

### 11.1. Concrete Example

Suppose an API has a **5-second** deadline: 100 ms validation, 200 ms auth and cache lookup, leaving about 4.7 seconds for data operations.

If you configure a 4.5-second batch timeout and blindly retry twice at 4.5 seconds each, total elapsed time **far exceeds the API deadline**. Even idempotent retries cannot meet the client deadline.

Proper budgeting:

```text
HTTP deadline           5.0 s
  - auth + parse         0.3 s
  - business validation  0.2 s
  - data budget          4.0 s
  - response margin      0.5 s
```

Within the data budget, decide request counts, per-request timeouts, and bounded retries. Set timeouts around **observed p95/p99**, not one lucky fast run on an idle cluster.

### 11.2. Bounded Concurrency

To persist 50,000 independent events:

- **Do not** build a 50,000-statement batch.
- Split input into units aligned with partitions/groups if needed.
- Dispatch bounded concurrent requests — e.g., `8–16` worker tasks **only as a starting point for benchmarking**.
- Apply backpressure when queues fill instead of spawning unbounded futures.
- Monitor **in-flight requests**, queue depth, p95/p99, timeouts, and retries.
- Reduce concurrency when coordinators/replicas overload rather than inflating batch sizes.
- Prefer prepared statements to avoid repeated query parsing.
- Maintain checkpoints/idempotency keys so ingestion retries after errors without duplicating events.

### 11.3. Why Can Raising Timeouts Mask Problems?

Suppose a large batch times out at 2 seconds. Increasing the timeout to 30 seconds may hide errors in logs, yet:

- Clients hold requests open longer.
- Coordinators still process oversized bytes/partitions.
- The batchlog can lag inside an already overloaded system.
- In-flight requests pile up whenever arrival rate exceeds capacity.
- Retry ambiguity after uncertain timeouts remains unsolved.

Therefore, your first step should be **shrinking batch size/scope**, inspecting metrics, and only adjusting timeouts afterward if latency budget allows.

## 12. Timeouts, Partial Application, and Retries: Handle With Precision

### 12.1. Outcome Meaning Table

| Scenario | Can We Conclude All Mutations Applied? | How to React |
| --- | --- | --- |
| Batch succeeds at requested CL | Operation satisfied chosen ACK condition; logged batches carry batchlog semantics. | Proceed with business flow, without assuming all replicas synced immediately. |
| Request timeout | **Uncertain**; some mutations may have applied. | Check state; retry only if semantics allow. |
| `UnavailableException` | Not enough replicas available for CL; do not infer data state from exception alone. | Check topology/CL, fail/backoff, investigate. |
| Batch rejected as too large | Batch exceeded server policy or hit statement error. | **Shrink/redesign**, do not raise timeout to bypass. |
| `InvalidQueryException` | Invalid statement/schema/CQL. | Fix query/mapping; never retry verbatim. |
| Counter batch timeout | Cannot tell from timeout whether increment applied. | Needs counter/reconciliation strategy; never retry blindly. |
| Conditional batch LWT failure | `[applied]=false` or conflict per supported API. | Handle conflict; do not treat as transport retry. |

### 12.2. Never Promise SQL-Style All-or-Nothing

Example LOGGED batch across two partitions `P1` and `P2`:

```text
T0: coordinator receives batch
T1: batchlog satisfies requirements, begins applying mutations
T2: P1 receives mutation; P2 is slow
T3: client times out
T4: batchlog/recovery may continue applying P2
```

A consumer reading at `T2/T3` can see **new P1, stale P2**; logged batches **have no isolation** across multiple partitions. The client has no basis to assume rollback on timeout.

If the business requires transferring money, updating two accounts, and auditing as one multi-table transaction, a `BEGIN BATCH` alone cannot provide ACID guarantees. You need orchestration, idempotency, reconciliation, or an appropriate transactional system.

### 12.3. Batch Idempotency Must Evaluate Every Mutation

A batch containing:

```text
INSERT event_id=X with fixed payload
UPDATE account_counter SET count = count + 1
```

cannot be marked wholly idempotent just because the INSERT uses a fixed UUID. The counter increment can execute again and double-count.

Even an INSERT with the same primary key must be checked for:

- Does the client/server write timestamp change on retry?
- Is there a TTL? Will retrying extend retention?
- Are there competing writers or LWT conditions?
- Is the business ID stable or regenerated?
- Are there downstream side effects outside Cassandra?

Unless the entire batch is proven safe to retry, **never blindly set `idempotent(true)`** on `BatchStatement`.

### 12.4. Safer Retries

For a write command with a stable ID and deterministic semantics:

1. Record command ID/partition key and stage outcomes at the business layer.
2. On timeout, perform readback/reconciliation at an appropriate CL if needed.
3. Classify unknown outcomes, conflicts, rejected-too-large errors, and transient availability failures.
4. Retry only statements proven idempotent, using backoff/jitter and a total deadline cap.
5. Never use retries to mask oversized cross-partition batches.
6. For counters/LWTs, build retry strategies tailored to their specific semantics.

Never log full sensitive `payload` values just for debugging.

## 13. LWT and Conditional Batches: Different Limits From Regular Batches

Some problems require an `IF` condition rather than merely grouping mutations:

```sql
-- Example updating a row conditionally on version:
UPDATE learning.preferences_by_id
SET value = 'new', version = 2
WHERE id = 11111111-1111-1111-1111-111111111111
IF version = 1;
```

This is illustrative CQL for a conditional update (`preferences_by_id` must be created appropriately before running), not an example using the article's events table.

**Conditional batches/LWT have dedicated constraints**, including partition scope and condition-combining rules. Never stuff conditional updates across many partitions into a batch expecting a cluster-wide CAS transaction.

Differences:

- Spring Data Cassandra `@Version` and LWT detect stale writes.
- Regular consistency and serial consistency play distinct roles.
- `[applied]=false` means condition unmet, not timeout.
- LWT contention drives latency up; switching to `UNLOGGED` does not make CAS cheap.
- For multi-table/partition workflows, design orchestration and compensation/reconciliation.

This lesson focuses on regular batch limits, yet whenever you see `IF NOT EXISTS` or `IF version = ?`, switch to **LWT** analysis rather than mechanically applying unconditional-batch throughput policies.

## 14. Observing Oversized-Batch Warnings and Latency

### 14.1. Cluster Signals

When tuning batch workloads, watch:

- Warnings when batches exceed `batch_size_warn_threshold_in_kb`.
- Rejection errors when batches exceed server size limits.
- Warnings for unlogged batches spanning multiple partitions.
- Coordinator write latency p95/p99 and timeout rate.
- Batchlog activity/replay backlog when using LOGGED.
- Hints/replica health and requests failing CL.
- GC pressure, pending compactions, disk I/O, and network saturation.
- Tombstones/TTLs if batches repeatedly overwrite/DELETE heavy volumes.
- Application in-flight requests, queue depth, and retry counts.

Log/metric messages can vary across Cassandra versions, so focus on **meaning** rather than matching one fixed log string.

### 14.2. Sample Application Telemetry to Capture

```text
batch_kind          = UNLOGGED
statement_count     = 6
distinct_partitions = 1
estimated_bytes     = 2_940
write_cl            = LOCAL_QUORUM
request_timeout_ms  = 2000
elapsed_ms          = 41
result              = success
```

These numbers are only an **illustrative log sample**, not a benchmark or claim of a live cluster run. For production telemetry, add service/operation names and anonymized IDs rather than logging raw tenant IDs, payload contents, or credentials.

### 14.3. Measuring to Tune Limits

Run an experiment instead of guessing:

1. Sample `small/medium/large` payloads from real distributions using anonymized data.
2. For each group, test 1, 2, 4, and 8 statements while holding **distinct partitions = 1** to isolate statement-count impact.
3. Then hold byte size roughly constant and vary distinct partition count in a **test environment** to measure coordinator/batchlog cost.
4. Compare LOGGED/UNLOGGED where semantically valid; **never** run cross-partition UNLOGGED experiments in production.
5. Measure throughput, p50/p95/p99, timeout/retry rates, server warnings, heap/network, and compaction.
6. Set guardrails with headroom from that data; if hitting warn thresholds, shrink batches/payloads before touching Cassandra thresholds.

Evaluate both **steady-state** and **burst loads**; a batch running fast on an idle cluster does not prove it survives peak traffic.

## 15. Typical Anti-Patterns

| Anti-Pattern | Why Is It Wrong/Costly? | Replace With |
| --- | --- | --- |
| Packing 10,000 multi-partition INSERTs into a LOGGED batch to bulk load | Overloads coordinator/batchlog, high latency and timeouts. | Bounded async prepared writes. |
| Using cross-partition UNLOGGED thinking it is atomic | No batchlog protecting cross-partition; partial application possible. | Single-partition batch or proper workflow design. |
| Capping only statement count without measuring payloads | Two statements can carry huge payloads. | Measure/estimate bytes and monitor server warnings. |
| Watching only bytes and ignoring partition count | Same bytes, vastly different partition fan-out. | Guard distinct partition count. |
| Raising timeout from 2s to 30s when batches exceed server limits | Requests are rejected for size, not timing out. | Shrink batches / adjust data model. |
| Retrying every LOGGED batch timeout infinitely | Operation may be replaying; duplicate effects/overload. | Error classification, idempotency, readback, and bounded retries. |
| Retrying counter batches after timeout like regular INSERTs | Counter increments are non-idempotent. | Dedicated counter/reconciliation design. |
| Treating `repository.saveAll` as an atomic CQL batch | Repository API does not share `BEGIN BATCH` contract. | Check actual API; use `BatchStatement` when CQL semantics are required. |
| Treating batches as multi-partition ACID transactions | Logged batches do not provide RDBMS isolation/rollback. | Sagas/outbox/reconciliation or another transaction system. |
| Continuously batch-updating one giant partition | Hot partition, tombstones, bad p99 latency. | Bucket/shard per query pattern; measure partition sizes. |
| Setting `idempotent(true)` on every batch | One mutation in the group might be unsafe to retry. | Enable only when all mutations are proven idempotent. |
| Concatenating CQL strings from HTTP inputs | Type/syntax risks and poor prepared-statement caching. | Prepare/bind typed values. |

## 16. Test Matrix and Controlled Labs

### 16.1. Functional Lab With Two Statements, One Partition

Set up the keyspace and table from Section 3. Execute `BEGIN UNLOGGED BATCH` with two rows sharing tenant/day, then read by partition.

Expected:

- Both mutations succeed when the environment is ready.
- Querying the exact partition finds two rows with distinct `event_id`s.
- Clustering order descends by `event_at`.
- Draw no conclusions about multi-replica quorums from an RF=1 lab.

### 16.2. Guardrail Tests on the Java Gateway

| Input | Expected Result Before Sending to Cassandra |
| --- | --- |
| `events = null` | Rejected by validation. |
| `events = []` | Returns immediately without sending a batch. |
| 1–8 small events, same partition, distinct IDs | Allowed to build `BatchStatement`. |
| 9 events | Fails statement-count check. |
| 2 events with different `eventDay` | Fails distinct-partition check. |
| 2 events with different `tenantId` | Fails distinct-partition check. |
| Single payload exceeding 4 KiB estimated budget | Fails byte check before sending. |
| Same `eventAt` and `eventId` in one partition | Rejects duplicate primary key in input. |
| Same `eventAt` with different `eventId` | Valid; two distinct clustering keys. |
| `eventId=null` or null payload | Rejected by validation. |

The sample gateway uses `toEpochMilli()` for duplicate-key detection so two `Instant`s differing only in sub-millisecond nanoseconds are not treated as two distinct CQL keys. Production code should **normalize timestamps to milliseconds at the write boundary**, reuse that exact convention for IDs, deduplication, and queries, and verify CQL round-trips rather than relying solely on string concatenation.

### 16.3. Load Testing Size and Partition Fan-Out

Only on an authorized test cluster:

1. Hold one partition constant, sweep payload bytes across 1 KiB, 2 KiB, 4 KiB, 8 KiB, and measure warnings/latency.
2. Hold payload small, sweep statement counts 1, 2, 4, 8, 16. Distinguish app policy thresholds from Cassandra server thresholds.
3. Vary distinct partition counts (1, 2, 4, 8) and compare LOGGED/UNLOGGED **with clear semantics in mind**.
4. When the server warns or rejects due to batch size, log the type/message and shrink sizes; never alter production settings from a single lab test.
5. Measure p95/p99, timeout rate, server CPU, heap, I/O, batchlog, and in-flight concurrency.
6. Repeat with RF=3-appropriate CL in a multi-node lab if available; never extrapolate from RF=1.

### 16.4. Fault-Injection With Timeouts

In a controlled lab environment:

- Create a small LOGGED batch with mutations carrying stable IDs.
- Inject controlled slowness/dropped responses.
- Observe that client timeout **does not mean** the server rolled back.
- Re-read partitions at an appropriate CL and watch convergence once stabilized.
- Retry **only** mutations proven safe.
- For COUNTER batches, observe double-increment risks instead of retrying directly.

Without a multi-node cluster, use unit tests simulating exceptions solely to verify **application error-handling flows**, without claiming to have verified Cassandra's batchlog/replay.

### 16.5. API-Layer Timeout Tests

Suppose the HTTP deadline is 5s. Test that total elapsed time across validation, request, retry/backoff, and response **stays within the intended budget**. When the Driver times out, the service must return an appropriate status instead of defaulting to 404 or reporting success.

Do not crash shared nodes to test these failures; use authorized environments and coordinated fault injection.

## 17. Diagnostic Workflow for Slow or Failing Batches

```mermaid
flowchart TD
    A["Slow / failing batch"] --> B{"Batch too large error?"}
    B -->|"Yes"| C["Shrink bytes / statement count<br/>do not raise timeout"]
    B -->|"No"| D{"Multi-partition UNLOGGED?"}
    D -->|"Yes"| E["Split by partition<br/>or bounded single writes"]
    D -->|"No"| F{"Cross-partition LOGGED?"}
    F -->|"Yes"| G["Re-evaluate atomicity need<br/>and batchlog overhead"]
    F -->|"No"| H{"Timeout / unavailable?"}
    H -->|"Yes"| I["Check RF/CL, replica health,<br/>queues, p95/p99, uncertain state"]
    H -->|"No"| J["Check CQL, keys, payloads,<br/>mapping, and server warnings"]
    I --> K["Idempotency / bounded retries<br/>after reconciliation"]
```

Questions in order:

1. **What is the batch type?** LOGGED, UNLOGGED, or COUNTER? Any LWT conditions?
2. **How many statements?** And how many distinct partition keys across all partition components?
3. **How large are the mutations?** Are there oversized text/blob/collection columns?
4. **What warn/fail thresholds are set on the server?** Inspect actual cluster/version configuration.
5. **What are CL and topology?** RF, local DC, available replicas, coordinator health.
6. **Which layer timed out?** HTTP, Driver, or Cassandra coordinator; is budget left for retries?
7. **Were some mutations partially applied?** Especially on response timeouts or cross-partition writes.
8. **Is the whole group idempotent?** Or are counters, TTLs, LWTs, and side effects involved?
9. **Is there overload?** In-flight count, batchlog, GC, compaction, and p99.
10. **Can batching be dropped?** If writes are independent, separate writes with backpressure are often the simplest fix.

## 18. Pre-Production Review Checklist

- [ ] Purpose of CQL BATCH is documented: single-partition atomicity or specific LOGGED need; never general bulk inserting.
- [ ] Chose LOGGED/UNLOGGED/COUNTER matching semantics; never mixed counters with regular data.
- [ ] Tables and partition keys designed **around queries**; grouping uses the **full composite partition key**.
- [ ] Application-level **statement count** cap and validation for empty/null/duplicate keys.
- [ ] **Estimated byte** cap based on UTF-8 and overhead; client estimate not mistaken for true serialized mutation size.
- [ ] Guard on **distinct partition count**; regular-path UNLOGGED batches enforce single partition.
- [ ] Cross-checked batch size warn/fail and cross-partition unlogged thresholds on the active Cassandra version.
- [ ] Large payloads/cells evaluated individually, even for single-statement batches.
- [ ] Not assuming Spring Data Cassandra `saveAll` builds a CQL batch with desired semantics.
- [ ] Prepared statements reused, values bound with exact CQL types; no string concatenation from inputs.
- [ ] CL and local DC match RF/topology; RF=1 labs not used to claim RF=3 fault tolerance.
- [ ] Java Driver timeouts, coordinator timeouts, and HTTP deadlines fit end-to-end SLOs.
- [ ] **Unknown outcome** policy for timeouts; never assuming rollback.
- [ ] Bounded retries/backoff; `idempotent(true)` set only when all mutations are genuinely safe.
- [ ] Dedicated timeout/conflict strategies for counters and LWTs.
- [ ] Concurrency bounds and backpressure for ingestion; never spawning unbounded batches/futures.
- [ ] Measured p50/p95/p99, throughput, warnings, timeouts, batchlog, and replica load on realistic workloads.
- [ ] Cross-partition LOGGED batches never treated as isolated ACID transactions.
- [ ] Tested single/multi-partition, large payloads, fail thresholds, CL/timeouts, and retries in authorized environments.
- [ ] Runbook covers oversized batches, partial/unknown writes, reconciliation, and protecting sensitive data in logs.

## 19. References and Further Reading

When applying to a project, prioritize **version-exact** documentation:

- [Apache Cassandra — CQL Batch Statement](https://cassandra.apache.org/doc/latest/cassandra/developing/cql/dml.html): `BEGIN BATCH`, `UNLOGGED`/`COUNTER` syntax, atomicity, and conditional batch limits.
- [Apache Cassandra — Configuration Reference](https://cassandra.apache.org/doc/latest/cassandra/managing/configuration/cass_yaml_file.html): batch size thresholds, warnings, and timeout/replica settings.
- [Apache Cassandra — Architecture](https://cassandra.apache.org/doc/latest/cassandra/architecture/overview.html): coordinator, replication, consistency, and write path.
- [Java Driver 4.x — Batch Statements](https://apache.github.io/cassandra-java-driver/4.18.0/core/statements/batch/): `BatchStatement`, `BatchStatementBuilder`, LOGGED/UNLOGGED, and prepared statements.
- [Spring Data Cassandra — Reference](https://docs.spring.io/spring-data/cassandra/reference/): repositories, `CassandraTemplate`, entity mapping, and write-path choices.

**Conclusion:** A Cassandra batch must be bounded **simultaneously by mutation size, statement count, partition count, and timeouts**. For small same-partition mutation groups, `UNLOGGED` is usually a reasonable starting point when batching is needed; for cross-partition writes, use `LOGGED` only when batchlog semantics are genuinely required, never to speed up bulk inserts. Timeouts can leave uncertain state, so retries must account for idempotency, CL, and reconciliation. Implementation quality depends on **query-driven schemas, service guardrails, prepared statements, backpressure, and real latency/cluster observability**, not packing as many CQL statements as possible into one call.