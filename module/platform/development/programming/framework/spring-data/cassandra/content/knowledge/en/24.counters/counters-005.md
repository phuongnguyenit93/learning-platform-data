# Non-Idempotency When Retrying Counter Updates

## Learning Objectives

After this lesson, you will be able to:

- Explain why **counter** in Apache Cassandra is a special data type for **increments/decrements** and differs from regular `bigint` columns.
- Prove by example why `UPDATE ... SET views = views + 1` is **non-idempotent**: sending it twice can increment by two units.
- Analyze **timeouts with unknown outcomes**: a request may have already been applied by replicas even if the client receives no confirmation; blind retries can double-count.
- Distinguish retries across **HTTP clients, gateways, Spring services, the Java Driver, message consumers, and batch jobs**, while controlling speculative execution.
- Know how to mark `setIdempotent(false)` for counter mutations in Apache Cassandra Java Driver 4.x without misunderstanding what that flag means.
- Understand the impact of **consistency level, replication factor, and node failures** on write acknowledgment, without confusing consistency with deduplication of increment commands.
- Use proper CQL for counters, counter table constraints, prepared statements, `CqlSession`, and the role of Spring Data Cassandra repositories/`CassandraTemplate`.
- Choose the right architecture: native counters for metrics tolerating small drift; event log + deduplication + rebuildable projection for event-accurate counting; `bigint` + LWT for strong invariants.
- Design tests for post-commit timeouts, multi-layer retries, broker redeliveries, non-atomic deduplication, hot partitions, and multi-DC operation.
- Maintain an operations checklist covering p95/p99, counter drift, throughput, repair/compaction, errors, and reconciliation.

This lesson belongs to the **Counters** chapter of **SPRING_DATA_CASSANDRA**, the module covering Apache Cassandra access via entity mapping, repositories, `CassandraTemplate`, and CQL queries. Query-driven table design, partition keys, consistency, paging, and performance remain foundational: counters do not replace bounding partition sizes, distributing load, or managing duplicate events in a distributed system.

> **Remember:** `counter = counter + 1` is **an additive side effect**, not setting a fixed value. If the same operation executes twice, the result can increase twice. **Prepared statements, LOCAL_QUORUM, retry policies, and standalone idempotency keys do not automatically turn counters into exactly-once.**

## 1. What Is a Counter and When Should You Use It?

Cassandra has a special `counter` data type to store numbers modified via addition/subtraction. Examples include:

- Total page views per day.
- Number of times an API endpoint was invoked during an observation window.
- Total processed operations, when a dashboard **tolerates drift** caused by retries, failures, or delayed synchronization.
- Statistical/informational counts that do not govern money transfers, pricing, or inventory allocation.

Example table:

~~~sql
CREATE KEYSPACE IF NOT EXISTS metrics
WITH replication = {
    'class': 'NetworkTopologyStrategy',
    'dc1': 3
};

CREATE TABLE IF NOT EXISTS metrics.page_views_by_day (
    page_id uuid,
    day_bucket date,
    views counter,
    PRIMARY KEY ((page_id, day_bucket))
);
~~~

`dc1` and RF=3 are illustrative. In production, DC names and replication must match the real topology. Partition key `(page_id, day_bucket)` bounds data by day and enables looking up a specific counter; however, **a very popular page** can still turn that partition into a hot key.

Update statement:

~~~sql
UPDATE metrics.page_views_by_day
SET views = views + 1
WHERE page_id = 11111111-1111-4111-8111-111111111111
  AND day_bucket = '2026-11-25';
~~~

Reading back:

~~~sql
SELECT views
FROM metrics.page_views_by_day
WHERE page_id = 11111111-1111-4111-8111-111111111111
  AND day_bucket = '2026-11-25';
~~~

In a counter table, `views` is not a `bigint` column to assign arbitrarily via `SET views = 100`. CQL counters are for **relative changes**: `views = views + delta` or `views = views - delta`.

### 1.1. Distinguishing counter from bigint

| Criterion | CQL `counter` | CQL `bigint` |
| --- | --- | --- |
| Purpose | Increment/decrement by delta | Store a 64-bit integer value |
| Typical write | `UPDATE SET views = views + 1` | `INSERT/UPDATE SET views = 123` |
| Resending the same command | **Can increment again** | Assigning the same value often yields the same final state under certain conditions |
| CAS condition by version | Direct LWT is not applicable on counters | Can use `UPDATE ... IF version = ?` on regular tables |
| Other data in the same table | Counter tables have special constraints | Can include other regular columns |
| TTL / custom write timestamp | Not usable like regular columns | Supported depending on mutation/conditions |
| Suitable for financial/inventory exactness | Typically no | Potentially yes, with consensus/versioning and business invariants |

The word "counter" in a Java DTO does not determine storage semantics. A `long viewCount` mapped to CQL `counter` has vastly different constraints from a `long viewCount` mapped to `bigint`.

### 1.2. What Is Idempotency?

An operation `f` is idempotent if repeating the operation with the same input produces no additional effect beyond executing it once, under the assumptions being evaluated:

~~~text
f(f(x)) = f(x)
~~~

Two transformations:

~~~text
Absolute assignment:
  f(x) = 100
  f(f(42)) = 100 = f(42)

Relative increment:
  g(x) = x + 1
  g(g(42)) = 44 ≠ 43 = g(42)
~~~

For counters:

~~~sql
UPDATE metrics.page_views_by_day
SET views = views + 1
WHERE page_id = ? AND day_bucket = ?;
~~~

If the database executes it successfully twice, the count changes twice. This holds **even when both submissions use the exact same prepared statement, partition key, delta, and request payload**.

### 1.3. Problems Unsuitable for Native Counters

If the requirement is:

- "Never sell beyond the 10 items remaining in stock."
- "Each payment transaction deducts funds **exactly once**."
- "A voucher can be redeemed at most N times, safe against all concurrent requests."
- "Accounting reports must reconcile precisely per transaction."
- "Each event ID is counted into the total **exactly once**, even on broker redelivery."

then a standalone native counter typically **does not suffice**. You need source data with stable IDs, conditional/coordination mechanisms, or appropriate transactional tools; sections 10–12 discuss those options.

## 2. CQL Syntax and Key Restrictions

### 2.1. Incrementing, Decrementing, and Reading

~~~sql
-- Add three views:
UPDATE metrics.page_views_by_day
SET views = views + 3
WHERE page_id = ? AND day_bucket = ?;

-- Subtract one view:
UPDATE metrics.page_views_by_day
SET views = views - 1
WHERE page_id = ? AND day_bucket = ?;

-- Read a bucket:
SELECT views
FROM metrics.page_views_by_day
WHERE page_id = ? AND day_bucket = ?;
~~~

Each increment/decrement is a mutation with a side effect. `views - 1` is no more idempotent than `views + 1`: retrying can subtract twice.

### 2.2. Counter Tables Must Follow Dedicated Schema Rules

Do not create tables like:

~~~sql
-- Invalid under the counter model:
CREATE TABLE page_views_invalid (
    page_id uuid PRIMARY KEY,
    views counter,
    page_title text
);
~~~

In a table with counters, **non-primary-key columns** must be of type counter under Cassandra's rules. You cannot mix `views counter` and `page_title text` as regular columns; store page metadata in a separate table, such as `pages_by_id`.

Regular operations are also restricted:

- Do not assign counters via `INSERT INTO ... VALUES (100)` like regular numeric columns.
- Do not use `UPDATE SET views = 100` to "reset".
- Do not attach `USING TTL` or `USING TIMESTAMP` to counter mutations like regular tables.
- Do not use `IF version = ?`, `IF EXISTS`, or `IF NOT EXISTS` directly to turn a counter increment into LWT/CAS.
- Do not mix counter mutations with regular mutations in the same batch to create an atomic transaction.

These restrictions are why you must choose the data model from business requirements, not merely swap `bigint` for `counter` in an existing schema.

### 2.3. COUNTER BATCH Does Not Become Exactly-Once

Cassandra supports dedicated batch syntax for counters:

~~~sql
BEGIN COUNTER BATCH
    UPDATE metrics.page_views_by_day
    SET views = views + 1
    WHERE page_id = 11111111-1111-4111-8111-111111111111
      AND day_bucket = '2026-11-25';

    UPDATE metrics.page_views_by_day
    SET views = views + 1
    WHERE page_id = 22222222-2222-4222-8222-222222222222
      AND day_bucket = '2026-11-25';
APPLY BATCH;
~~~

**Do not misunderstand:** `COUNTER BATCH` is not a transaction with a unique ID that deduplicates resends. When a batch was applied but its response was lost, retrying **the whole batch** can still add the processed counters again. Multi-partition batches also incur coordination overhead and do not replace event ledgers or exactly-once processing.

In a workload, evaluate whether batching is genuinely needed or if single-partition updates suffice; never stuff thousands of counter mutations into one batch just to "boost throughput".

## 3. Failure Scenario: Counter Incremented, Response Lost

Suppose page views are currently 100. The browser sends event `view-123`, and the service executes:

~~~sql
UPDATE metrics.page_views_by_day
SET views = views + 1
WHERE page_id = ? AND day_bucket = ?;
~~~

Timeline:

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant A as Spring Boot API
    participant D as Java Driver
    participant C as Cassandra
    B->>A: POST view event-123
    A->>D: UPDATE views = views + 1
    D->>C: Send counter mutation
    C->>C: Applied addition
    C--xD: Response lost/delayed
    D-->>A: Timeout
    A-->>B: HTTP 503 / unknown outcome
    B->>A: Retry same event-123
    A->>D: UPDATE views = views + 1
    D->>C: Send mutation a second time
    C->>C: Applied extra addition
    Note over A,C: Can count 102 instead of 101
~~~

Cassandra may **already have applied** the update while the client timed out due to network issues, a slow coordinator, a driver request deadline, or a dropped response. Never infer from a timeout that "the database definitely did not increment".

### 3.1. Three States When a Client Sends a Counter Update

| What the Client Sees | What Can Be Concluded | How to Handle |
| --- | --- | --- |
| Request succeeded per CL | Cassandra responded per chosen threshold | Update is acknowledged, yet this is still not event deduplication |
| Server/driver timeout | **Unknown** outcome; may be fully applied, partially applied, or unapplied | Do not retry blindly if accuracy matters; reconcile using event ID/source data |
| Network disconnect | Unknown whether server received/executed it | Do not treat connection errors as proof the operation did not run |

Some failures may be unavailable errors before the coordinator executes the mutation; however, **not every error type** is safe to retry. Classify errors by driver/server semantics, and more importantly, define business accuracy requirements.

### 3.2. Example Comparing Two Outcomes of the Same Timeout

~~~text
Start: views=100

Case A — first attempt was not applied:
  UPDATE #1 -> timed out before execution
  UPDATE #2 -> +1
  Final value may be 101

Case B — first attempt was already applied:
  UPDATE #1 -> +1, response lost
  UPDATE #2 -> +1
  Final value may be 102
~~~

From the service's perspective after a timeout, the two cases can be indistinguishable from the response status alone. **Re-reading the total is insufficient** if other requests are also incrementing concurrently, because you cannot tell which change came from `event-123`.

### 3.3. Why Re-Reading the Counter Still May Not Resolve It

Suppose after a timeout the API reads `views=101`. You still do not know:

- Whether 101 resulted from the current event applying;
- Or from another user's event;
- Or whether two events applied alongside an earlier decrement or discrepancy.

Counters store only **an aggregate value**, not a mapping from `event_id` to whether the total included it. If per-event conclusions are needed, maintain an **event source/ledger** carrying the identity of each operation.

## 4. At Which Layers Can Retries Happen?

An application often has multiple retry layers active simultaneously:

~~~mermaid
flowchart TD
    A["Mobile/Web client retry"] --> B["Ingress/Gateway retry"]
    B --> C["Spring Service retry (@Retryable)"]
    C --> D["Java Driver retry/speculative policy"]
    D --> E["Cassandra counter mutation"]
    F["Broker redelivery"] --> C
    G["Scheduler/backfill replay"] --> C
~~~

| Layer | Replay Situation | Risk |
| --- | --- | --- |
| Browser/mobile | HTTP 5xx, weak network, user double-tap | One logical event becomes multiple HTTP requests |
| Load balancer/gateway | Upstream timeout/retry policy | Service processes the same request multiple times |
| Spring Retry / Resilience4j | Retrying exceptions in increment method | Double-counts if the first attempt wrote |
| Java Driver | Allowed retry policy or speculative attempt | May issue extra CQL attempts |
| Message broker consumer | Lost ACK, consumer crash before offset commit | Event already updated counter yet is redelivered |
| Batch job/replay | Rerunning job after failure or backfill | Same event can be added again |
| Manual operation | Operator replays a script to fix errors | Unknown which mutations already succeeded |

**No single driver-level flag controls this entire chain.** Even if the driver never retries counters, the API, broker, or operators can still replay the same business intent.

### 4.1. Multi-Layer Retries Compound Unpredictability

Example:

~~~text
Client sends 1 request.
Gateway may attempt up to 2 times.
Spring retries each attempt up to 3 times.
Driver also has its own policy.
Broker may redeliver the message after a crash.
~~~

Do not multiply these numbers and claim there are exactly N mutations, since layers differ in retry conditions, timeouts, and concurrency. The overarching risk is that **one event gets multiple execution chances**. Audit policies across **every layer** and determine where retry decisions are owned.

### 4.2. Timeout Is Not a Mutation Cancellation Command

`setTimeout(Duration.ofSeconds(2))` in the Java Driver bounds how long the client waits for a request. On timeout, the coordinator/replicas may still be processing, or some replicas may already have received the mutation. Never write code assuming the server automatically rolls back a counter increment whenever the client catches an exception.

Even canceling an HTTP request on the caller side does not revert side effects already sent to Cassandra.

## 5. Java Driver 4.x: Prepared Statements Do Not Deduplicate Counters

Using `PreparedStatement` to bind values and reuse CQL is good practice, but it only optimizes execution and enforces parameter types—it **does not** add idempotency.

~~~java
import java.time.Duration;
import java.time.LocalDate;
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;

public final class PageViewCounterDao {

    private final CqlSession session;
    private final PreparedStatement increment;

    public PageViewCounterDao(CqlSession session) {
        this.session = session;
        this.increment = session.prepare(
            "UPDATE metrics.page_views_by_day " +
            "SET views = views + ? " +
            "WHERE page_id = ? AND day_bucket = ?"
        );
    }

    public void addViews(UUID pageId, LocalDate day, long delta) {
        if (delta <= 0) {
            throw new IllegalArgumentException("delta must be positive");
        }

        BoundStatement statement = increment
            .bind(delta, pageId, day)
            .setConsistencyLevel(
                DefaultConsistencyLevel.LOCAL_QUORUM)
            .setTimeout(Duration.ofSeconds(2))
            .setIdempotent(false);

        session.execute(statement);
    }
}
~~~

**Point-by-point explanation:**

1. `prepare` once for a fixed query; `bind` in parameter order.
2. Java `long` `delta` matches counter increment types.
3. `pageId` and `day` bind the full partition key.
4. `LOCAL_QUORUM` is an illustrative setting per RF/local DC, not an "exactly-once mode".
5. `setTimeout` sets a driver-side deadline, not a rollback.
6. `setIdempotent(false)` **declares the operation non-idempotent** so driver/policies do not mistakenly treat it as safe for retries or speculative executions.
7. **Do not** automatically call `addViews` again when catching `DriverTimeoutException` if the business forbids double-counting.

### 5.1. Marking Idempotence Is Metadata, Not a Transformation

~~~java
BoundStatement statement = increment
    .bind(1L, pageId, day)
    .setIdempotent(false);
~~~

`setIdempotent(Boolean)` informs the Java Driver about the safety of repeating attempts. The driver can consult this flag during retries/speculation depending on policy and error type.

**Semantically wrong:**

~~~java
BoundStatement unsafe = increment
    .bind(1L, pageId, day)
    .setIdempotent(true); // DOES NOT make UPDATE idempotent.
~~~

Setting `true` does not make Cassandra recognize a request ID and skip an already-applied delta. To allow automatic driver retries, you must have real proof that the mutation **produces no extra side effect**—which regular counter increments do not satisfy.

### 5.2. Driver 4.x Statements Are Immutable

Another mistake:

~~~java
BoundStatement original = increment.bind(1L, pageId, day);

// Do not discard the return value:
original.setIdempotent(false);

// Use the returned statement:
BoundStatement configured = original.setIdempotent(false);
session.execute(configured);
~~~

Setters on `BoundStatement` return a new statement per the immutable API. Never share a mutable builder across concurrent requests. Each HTTP event should build its own bound statement, though **distinct Java objects still do not deduplicate the same business event**.

### 5.3. Reading Counters Safely

~~~java
import com.datastax.oss.driver.api.core.cql.Row;

PreparedStatement select = session.prepare(
    "SELECT views FROM metrics.page_views_by_day " +
    "WHERE page_id = ? AND day_bucket = ?"
);

Row row = session.execute(select.bind(pageId, day)).one();

Long views = row == null || row.isNull("views")
    ? null
    : row.getLong("views");
~~~

Distinguish "no row yet" from "counter with value 0" per your contract. Never assume a null row means a counter was written with value zero. Creating/initializing counters also follows CQL rules; for non-existent data, the API may adopt a convention to display 0, while noting it is an **application convention**.

## 6. Consistency Level Does Not Create Idempotency

Suppose keyspace `metrics` uses RF=3 in a single DC:

| Consistency level | Typical Response Threshold | Deduplicates Retried Counters? |
| --- | --- | --- |
| `LOCAL_ONE` | One replica in local DC | **No** |
| `LOCAL_QUORUM` | Two of three local replicas | **No** |
| `QUORUM` | Two of three replicas in single-DC example | **No** |
| `ALL` | All three replicas | **No** |

A counter increment can be applied by the coordinator while the response fails to reach the client at **any** CL. If the client retries, it is a brand-new additive mutation; regular CLs do not inspect event IDs to decide "already processed".

### 6.1. Why Is LOCAL_QUORUM Still Useful?

`LOCAL_QUORUM` enforces a replica response quorum per keyspace policy in the local DC. It helps meet SLAs and shapes data visibility. However:

- It does not create an exactly-once transaction.
- It does not prevent double increments on retries.
- It does not eliminate the need to handle network partitions, unavailable errors, and timeouts.
- It does not automatically sync read models in other tables.
- It does not guarantee the counter reflects "unique events processed", because the counter schema has no event IDs.

### 6.2. Multi-DC and Visibility

If a keyspace uses `dc1:3` and `dc2:3`, a writer in `dc1` using `LOCAL_QUORUM` only requires a quorum within `dc1` per policy. A reader in `dc2` using `LOCAL_ONE` may observe stale values. That lag is a **read visibility/replication** issue, distinct from a single event being added twice.

When measuring accuracy, distinguish:

- **Drift from duplicate retries:** one logical event produced multiple mutations.
- **Read lag from replicas/DCs:** the event was added, yet a reader has not seen it yet.
- **Upstream event loss:** the event was never sent or was dropped.
- **Projection lag:** another summary table has not updated yet.
- **Point-in-time reads:** concurrent updates/reads do not form a system-wide snapshot.

Raising consistency does not solve every cause in the list above.

## 7. An HTTP Idempotency Key Is Insufficient Without Shared Transactions

Suppose an API receives:

~~~http
POST /pages/{pageId}/views
Idempotency-Key: event-123
Content-Type: application/json

{"occurredAt":"2026-11-25T10:00:00Z"}
~~~

The first instinct is to store `event-123` and only increment the counter if the event is new. However, two separate operations cannot be treated as an atomic transaction with a counter.

### 7.1. Order A — Write Marker First, Then Increment Counter

~~~text
1. INSERT event-123 IF NOT EXISTS -> applied=true.
2. Service crashes before UPDATE counter += 1.
3. Broker/client retries event-123.
4. INSERT marker -> applied=false, service skips.
5. Counter is permanently SHORT by one unit without reconciliation.
~~~

LWT on the marker table tracks the event ID, yet does not guarantee **the increment happened**.

### 7.2. Order B — Increment Counter First, Then Write Marker

~~~text
1. UPDATE counter += 1 is applied.
2. Service crashes before saving marker event-123.
3. Broker/client retries event-123.
4. Marker not found, so UPDATE counter += 1 runs again.
5. Counter is OVER by one unit.
~~~

No simple ordering makes those two steps atomic.

### 7.3. Can COUNTER BATCH or Logged Batches Save It?

No. Counter updates have separate semantics and cannot be arbitrarily combined with regular/LWT marker writes into a cross-table transaction. A `COUNTER BATCH` still carries risks on retry. Logged batches also cannot turn `INSERT IF NOT EXISTS` marker + counter increment into a cross-table exactly-once transaction.

**Lesson:** An event ledger with IDs is a solid foundation, but you must design a **replayable/reconcilable aggregation path** or choose a database/transactional mechanism with matching guarantees. Do not stop at pseudo-code "if unseen then increment".

## 8. Three Architectural Strategies Based on Accuracy Requirements

Before optimizing CQL, ask: **is double-counting or dropping an occasional event acceptable, and can totals be recomputed from source data?**

| Strategy | When Suitable | Benefits | Limitations |
| --- | --- | --- | --- |
| **A. Native counter** | Informational metrics, small drift acceptable | Simple CQL increment/decrement | Non-idempotent retries, no per-event traceability |
| **B. Immutable event log + derived total** | Audits, per-event dedup needed, rebuild/reconciliation | Source of truth for re-aggregation | Extra storage/pipeline; totals may update with delay |
| **C. Bigint + LWT/CAS** | Single-row invariants, such as non-negative inventory | Checks version/state before mutation | Paxos cost, contention, not atomic with external systems |

A dashboard displaying "about 2.3 million views" may pick **A** with a documented latency/error contract. A revenue report or strict quota limit usually demands **B/C** or a transactional system with stronger semantics.

### 8.1. Even Approximate Counters Need Governance

Even when some counting error is acceptable:

- Define acceptable drift thresholds over time, per day, and per product.
- Monitor timeouts, retries, request rates, and hot partitions.
- Never enable speculative execution or blind retries on counters.
- Maintain a sampling reconciliation strategy or an independent observation source.
- Separate estimated UI numbers from official billing numbers.

Never rely on column names like `transactionCount` or Java annotations to alter CQL `counter` semantics.

## 9. Using an Immutable Event Log as the Source of Data

If every view has a stable `event_id`, persist the event separately before computing totals:

~~~sql
CREATE TABLE metrics.view_events_by_page_day_shard (
    page_id uuid,
    day_bucket date,
    shard_id int,
    event_id uuid,
    occurred_at timestamp,
    source text,
    PRIMARY KEY ((page_id, day_bucket, shard_id), event_id)
);
~~~

`shard_id` must be computed deterministically from `event_id` (using a defined, versioned algorithm). Redelivered events must land in the **exact same partition and primary key**; choosing a random shard per attempt prevents duplicate detection.

### 9.1. Storing an Event Conditionally

~~~sql
INSERT INTO metrics.view_events_by_page_day_shard (
    page_id, day_bucket, shard_id, event_id, occurred_at, source
)
VALUES (?, ?, ?, ?, ?, ?)
IF NOT EXISTS;
~~~

This is **LWT on a regular data table**, not a counter update. Within properly designed keys and serial consistency, an event ID can be protected against creating duplicate rows for the same key.

- `[applied]=true`: the event row was just accepted.
- `[applied]=false`: row already exists; compare payload/source to distinguish valid retries from accidental ID reuse.
- Timeout: status unknown; read/reconcile by primary key and request ID instead of guessing from the exception.

If multiple datacenters can write duplicate events, `SERIAL` / `LOCAL_SERIAL` must match the uniqueness scope being protected. Local serial independently in two regions does not automatically guarantee global uniqueness.

### 9.2. Rebuildability Is the Key Difference

With an identified event source, define the total:

~~~text
totalViews(page, day)
  = count of valid, unique event_ids
    across shards belonging to page and day.
~~~

A projector can read partitions and aggregate. If the projector crashes, it can **recompute from scratch or from a proven-safe checkpoint**. There is no need to guess whether an earlier `counter + 1` was applied.

Never run `COUNT(*)` across millions of events on every HTTP request. Aggregation belongs in a separate job/stream using paging, backpressure, checkpoints, and resource limits.

### 9.3. Sharding Trade-offs for Distributing Hot Partitions

For a page with huge view counts, a `(page_id, day_bucket)` partition can grow large/hot. Adding `shard_id` spreads load, yet requires reading multiple shards to aggregate. Deterministic sharding ensures an event has one canonical source address; it does not make a projector exactly-once if the projector still uses non-idempotent counter increments.

### 9.4. Broker Redelivery After Writing an Event

~~~mermaid
flowchart TD
    A["Broker delivers Event E123"] --> B["INSERT E123 IF NOT EXISTS"]
    B --> C{"Result?"}
    C -->|true| D["Event row saved"]
    C -->|false| E["Check same ID/payload"]
    C -->|timeout| F["Reconcile by event key"]
    D --> G["Ack per ingest contract"]
    E --> G
    F --> G
    G --> H["Projector reads immutable events"]
    H --> I["Compute total by generation"]
~~~

If the consumer crashes before acking, the broker may redeliver, and the event row with a stable ID enables distinguishing retries. Writing to Cassandra and committing broker offsets still do not form a cross-system transaction by default.

## 10. Writing Absolute Totals with bigint and Generation

Totals derived from an event source should live in a **regular table**, avoiding blind additions:

~~~sql
CREATE TABLE metrics.page_view_totals_by_day (
    page_id uuid,
    day_bucket date,
    total_views bigint,
    generation bigint,
    calculated_at timestamp,
    PRIMARY KEY ((page_id, day_bucket))
);
~~~

A projector that computed a full source snapshot can write an absolute value:

~~~sql
UPDATE metrics.page_view_totals_by_day
SET total_views = ?,
    calculated_at = ?
WHERE page_id = ? AND day_bucket = ?;
~~~

Repeating the same assignment without concurrent writers generally does not double the total. However, you still must prevent **an older job overwriting a newer job**.

### 10.1. Why Is Version/Generation Needed?

~~~text
Job A: reads snapshot generation 10, total = 100.
Job B: reads snapshot generation 11, total = 110.

B writes 110 successfully.
A times out, retries late, and writes 100 with a newer write timestamp.
With an unconditional UPDATE, total can regress to 100.
~~~

Use CAS when the row currently has `generation=10`:

~~~sql
UPDATE metrics.page_view_totals_by_day
SET total_views = 110,
    generation = 11,
    calculated_at = ?
WHERE page_id = ?
  AND day_bucket = ?
IF generation = 10;
~~~

When the row does not yet exist, use `INSERT ... IF NOT EXISTS` or a consistent initialization rule. If CAS fails, re-read the generation and check whether the computed data is still valid. **Cassandra does not automatically prefer higher generation numbers** without explicit conditions or writer ordering.

### 10.2. Why Marker + Counter Is Still Not Enough

Both naive approaches retain failure windows:

~~~text
A. Write marker(E123) then counter += 1:
   crash after marker before counter -> undercount

B. Counter += 1 then write marker(E123):
   crash after counter before marker -> retry -> double-count
~~~

Even using LWT to write the marker cannot make the two mutations **marker and counter** atomic together. The architectural shift is to treat the marker/event row as the **source of truth**, while the total is **recomputed** and written as an absolute value under generation control or a single coordinator.

### 10.3. Fast Numbers and Reconciled Numbers Are Two Contracts

A system can return:

~~~json
{
  "pageId": "11111111-1111-4111-8111-111111111111",
  "estimatedViews": 120347,
  "reconciledViews": 120112,
  "reconciledAsOf": "2026-11-25T10:00:00Z"
}
~~~

Numbers are illustrative. `estimatedViews` can come from native counters for the UI; `reconciledViews` comes from the event log up to a clear checkpoint for auditing. Never silently use estimated numbers for billing or hard quota enforcement.

## 11. For Inventory or Quotas: Use bigint + LWT Instead of Counters

Problem: 10 items remain in stock, and two requests both order 7. With only a counter:

~~~sql
-- No protection for remaining >= 0:
UPDATE inventory_counter
SET remaining = remaining - 7
WHERE sku_id = ?;
~~~

Two mutations can drive remaining stock negative. Counters do not offer conditional decrements to enforce `remaining >= 7` with LWT semantics like regular columns.

Replace with a regular table:

~~~sql
CREATE TABLE inventory_by_sku (
    sku_id text PRIMARY KEY,
    remaining bigint,
    version bigint
);
~~~

A writer reads `remaining=10, version=5`, computes `remaining=3`, and runs CAS:

~~~sql
UPDATE inventory_by_sku
SET remaining = 3,
    version = 6
WHERE sku_id = ?
IF version = 5;
~~~

Another writer also holding version 5 cannot win the condition once the version changes. The service must inspect `[applied]` and check remaining stock before retrying.

### 11.1. Driver Example

~~~java
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.BoundStatement;

PreparedStatement reserve = session.prepare(
    "UPDATE inventory_by_sku " +
    "SET remaining = ?, version = ? " +
    "WHERE sku_id = ? IF version = ?"
);

BoundStatement stmt = reserve.bind(3L, 6L, skuId, 5L)
    .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
    .setSerialConsistencyLevel(DefaultConsistencyLevel.LOCAL_SERIAL)
    .setIdempotent(false);

boolean applied = session.execute(stmt).wasApplied();

if (!applied) {
    // Read current version and remaining; handle 409/retry.
}
~~~

`LOCAL_SERIAL` fits when competing writers on a key are coordinated inside an authoritative DC. If writers compete across multiple DCs requiring global invariants, evaluate `SERIAL` or home-DC routing with controlled failover. LWT carries Paxos latency, contention, and unknown-outcome timeouts; it also does not make charging/emailing and the database write a single atomic transaction.

## 12. Spring Data Cassandra: Mapping Does Not Change Counter Semantics

Spring Data Cassandra provides `CassandraRepository`, `CassandraTemplate`, and entity mapping. Yet `save(entity)` **must not be treated as "increment counter"**: counters require addition/subtraction operators and obey specialized CQL constraints.

### 12.1. Entity Describing the Table for Reads

~~~java
import java.time.LocalDate;
import java.util.UUID;

import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyType;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("page_views_by_day")
public class PageViewByDay {

    @PrimaryKeyColumn(name = "page_id",
                      type = PrimaryKeyType.PARTITIONED,
                      ordinal = 0)
    private UUID pageId;

    @PrimaryKeyColumn(name = "day_bucket",
                      type = PrimaryKeyType.PARTITIONED,
                      ordinal = 1)
    private LocalDate day;

    @Column("views")
    private Long views;

    public PageViewByDay() {}
    // Getters/setters...
}
~~~

A Java `Long` property does not turn a CQL `counter` column into an assignable `bigint`. Write paths must follow counter CQL; never call `save(new PageViewByDay(...,100L))` expecting to reset the counter to 100. Verify your Spring Data mapper/version and only use APIs that emit proper **counter increment/decrement** CQL.

### 12.2. Building an Adapter Using Spring's CqlSession

~~~java
import java.time.LocalDate;
import java.util.UUID;
import org.springframework.stereotype.Repository;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.BoundStatement;

@Repository
public class CounterMutationRepository {

    private final CqlSession session;
    private final PreparedStatement increment;

    public CounterMutationRepository(CqlSession session) {
        this.session = session;
        this.increment = session.prepare(
            "UPDATE metrics.page_views_by_day " +
            "SET views = views + ? " +
            "WHERE page_id = ? AND day_bucket = ?"
        );
    }

    public void record(UUID pageId, LocalDate day, long delta) {
        if (delta <= 0) {
            throw new IllegalArgumentException("delta must be positive");
        }

        BoundStatement stmt = increment
            .bind(delta, pageId, day)
            .setIdempotent(false);

        session.execute(stmt);
    }
}
~~~

In real deployments, CL/timeouts typically come from execution profiles or statements, and errors must be classified by business accuracy needs. Never instantiate `CqlSession` per HTTP request.

`CassandraTemplate` exposes update/options APIs that vary across versions, but the rule remains: verify generated CQL uses counter operators as intended and never accidentally assigns absolute values. When explicit `setIdempotent(false)` and timeout handling matter, a direct `CqlSession` adapter is often easier to audit.

### 12.3. @Version and @Transactional Do Not Turn Counters into CAS

Spring Data Cassandra supports optimistic locking via `@Version` on eligible entities using LWT/conditional statements. However, **counter mutations cannot be converted to LWT by adding `@Version`**. Similarly, Spring's `@Transactional` does not create a cross-table atomic transaction spanning "write event marker + increment counter + commit broker offset".

If CAS/versioning is needed, use a regular `bigint` table or a reconcilable event-source model instead of forcing relational transaction semantics onto a counter table.

## 13. Spring Retry, HTTP Retries, and Broker Redelivery

### 13.1. Do Not Wrap Counter Mutations in Unconditional @Retryable

Anti-pattern example:

~~~java
// Anti-pattern when accurate counting is needed.
@Retryable
public void recordView(UUID pageId, LocalDate day) {
    counterMutationRepository.record(pageId, day, 1);
}
~~~

If Cassandra applied the increment yet the response was lost, `@Retryable` can re-run the entire method and increment a second time. The annotation has no knowledge of the previous mutation's outcome.

In an API, base decisions on the contract:

- **Approximate metrics:** delayed or slightly drifted numbers may be acceptable if measured and documented.
- **Exact events:** accept stable event IDs, store an idempotent source, and build totals from the source.
- **Quotas/inventory:** use CAS/writer coordination with conditional checks.
- **Unknown-outcome errors:** report an appropriate status and provide a reconciliation path rather than claiming it was not written.

### 13.2. Broker Redelivery After a Counter Write

~~~mermaid
sequenceDiagram
    participant B as Broker
    participant C as Consumer
    participant K as Cassandra Counter
    B->>C: Event E7
    C->>K: UPDATE views = views + 1
    K-->>C: Mutation acknowledged
    Note over C: Crash before broker ack
    B->>C: Redeliver E7
    C->>K: UPDATE views = views + 1 a second time
    Note over K: One event may be counted twice
~~~

Committing an offset or acking **after** calling `session.execute` does not join the Cassandra counter write and broker acknowledgment into one transaction. Even if a broker provides transactional features, verify whether those features **actually cover the Cassandra sink**; never assume so.

Mitigation approaches:

1. Persist immutable events with trusted source IDs.
2. Enforce uniqueness at the source where needed; check same-ID/different-payload mismatches.
3. Aggregate with checkpoints, rebuildability, and versioning to stop stale snapshots from overwriting newer ones.
4. Define rules for late events, corrections/retractions, and replays.
5. Limit retries and avoid speculative execution on counters.
6. Maintain a reconciliation system instead of treating counter values as final proof.

### 13.3. HTTP Response Rules

| Internal Outcome | API Contract Guidance |
| --- | --- |
| CQL counter write acknowledged | Success per chosen CL, yet does not promise event uniqueness |
| Duplicate event ID, source already has same payload | Return idempotent ingest result without creating a new event row |
| Duplicate event ID, payload differs | Return a clear conflict error |
| Driver timeout after mutation | Unknown outcome, include request ID for inspection/reconciliation |
| Insufficient replicas / unavailable | Appropriate infrastructure error response; do not assume retries are safe |

Never leak raw Cassandra exceptions or unnecessary sensitive data to clients. Never design clients that treat any HTTP 500 by automatically resending `+1` indefinitely.

## 14. Sharded Counters, Buckets, and Hot Partitions

An extremely popular page can cause every request to contend on a single key:

~~~text
page_id = popular-page
day_bucket = today
5,000 requests/second -> one counter partition
~~~

If throughput/p99 falls short, test distributing load via sharded counters:

~~~sql
CREATE TABLE metrics.page_view_shard_by_day (
    page_id uuid,
    day_bucket date,
    shard_id int,
    views counter,
    PRIMARY KEY ((page_id, day_bucket, shard_id))
);
~~~

Each event routes to a shard using a defined rule. The total is the sum of shards, potentially requiring multiple reads across different partitions.

### 14.1. Sharding Does Not Deduplicate Events

Suppose the same event E42 is retried:

- Both attempts hit shard 3: shard 3 increments by two.
- First attempt hits shard 3, second hits shard 7: both shards increment by one, total still increases by two.
- Picking a random shard on every attempt makes root-causing drift even harder.

Sharding solves **load distribution**, not **idempotency**. Protecting by event ID requires a properly designed event source or deduplication mechanism.

### 14.2. Multi-Shard Totals Have No Default Snapshot

If the application reads shard 0 at T0 and shard 1 at T1 while writers continue incrementing, the sum combines values from **different points in time**. For approximate UIs this may be fine. For official reports, rely on a single data source and explicit snapshot/checkpoint markers.

### 14.3. Accurate Time Bucketing and Retention

`day_bucket date` helps query and manage data by day, but you must standardize whether dates use UTC or a business timezone. Misinterpreting milliseconds vs microseconds on a timestamp can place events in the wrong bucket. Counters lack regular-cell TTLs; retention requires controlled bucket management/deletion. For detailed history queries and paging, use a separate event table instead of storing only an aggregate count.

## 15. Monitoring Drift, Error Budgets, and Resources

**Counter drift** is the divergence between a counter and a baseline from an independent/reconciled data source, if one exists.

| Group | Useful Metrics | Questions |
| --- | --- | --- |
| Ingest | Incoming events, unique IDs, duplicate IDs | How many times is an event received? |
| HTTP/service | Retry attempts, unknown outcomes, timeouts | How often could double-increments occur? |
| Driver | Statement idempotence, retries, speculation, in-flight | Are more CQL attempts issued than expected? |
| Cassandra | Write latency, unavailable, timeouts, dropped messages | Which node/replica is unhealthy? |
| Topology | RF, DCs, cross-DC lag, node health | Are readers seeing stale data? |
| Data | Native count vs unique event count | On which partition/bucket does drift appear? |
| Projection | Snapshot generation, checkpoint age, rebuild failures | Up to what point is the reconciled total current? |
| Capacity | CPU, disk I/O, compaction, hot partition QPS | Bottlenecked by load or contention? |

Do not invent a rule like "1% drift is always safe" for every product; SLAs depend on whether numbers drive dashboards, billing, or hard quotas. If financial balances are computed from counters, the flaw is **the wrong data model**, not merely insufficient monitoring.

### 15.1. Do Not Watch Only the Total Value

Seeing `views=101` after a timeout does not prove the in-flight event was applied: another event may have just incremented it, or a duplicate increment may be masking an unrelated drop. Reconciliation requires source event IDs, request traces, or a reliable independent dataset.

### 15.2. Distinguishing Causes of Overcounts and Undercounts

- **Overcount from retries:** the same event executed multiple mutations.
- **Undercount from crashes:** marker saved but increment never ran.
- **Read lag:** a replica/DC had not converged to the expected state at read time.
- **Upstream loss:** events were never sent or were dropped.
- **Projection lag:** event source has data, yet the derived total has not caught up.
- **Bucket mismatch:** events landed in another day/shard due to timestamp or hashing bugs.

Each cause requires a different fix. Raising CL does not fix event loss; retrying counters does not fix projection lag; changing shards does not deduplicate.

## 16. Testing Non-Idempotency and Fault Injection

### 16.1. Test Matrix

| Test Case | What Must Be Proven |
| --- | --- |
| Send one `+1` successfully | Reading at chosen CL returns expected value |
| Send two sequential `+1` commands | Can increase by two, demonstrating non-idempotency |
| Resend a `-1` command | Can decrement again |
| Timeout **before** server receives mutation | Retry can produce one effect |
| Timeout **after** server applies mutation | Retry can produce two effects |
| Statement with `setIdempotent(false)` | Driver policy must not treat mutation as safe by default |
| Spring `@Retryable` wrapping increment | Risks double-counting after unknown outcome |
| Broker redelivery of E123 | Without source dedup, risks re-adding |
| Marker then crash before counter | Can undercount |
| Counter then crash before marker | Can overcount |
| Retry `COUNTER BATCH` | Mutations inside the batch can repeat |
| Event E123 `IF NOT EXISTS`, resent | Event row is not duplicated when key/protocol match |
| Projector replays same source snapshot | Recomputed total does not inflate |
| Generation 10 job writes after generation 11 | CAS/writer ordering prevents total regression |
| RF3, one replica down | Availability/latency matches real CL |
| Reader in another DC | Distinguishes replication lag from double increment |
| Viral page with sharded counters | Measures throughput, tail latency, and drift |

### 16.2. Illustrative JUnit Integration Test

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.time.LocalDate;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class CounterIntegrationTest {

    private PageViewCounterDao dao;

    @Test
    void twoUpdatesHaveTwoEffects() {
        UUID pageId = UUID.randomUUID();
        LocalDate day = LocalDate.of(2026, 11, 25);

        dao.addViews(pageId, day, 1L);
        dao.addViews(pageId, day, 1L);

        long views = readViews(pageId, day);
        assertEquals(2L, views);
    }

    private long readViews(UUID pageId, LocalDate day) {
        // Must implement SELECT query and test keyspace connection.
        throw new UnsupportedOperationException("test fixture");
    }
}
~~~

This is an **integration test skeleton**: inject the DAO, provision a test Cassandra fixture, and implement `readViews` before running. Never target production or treat `UnsupportedOperationException` as a passing test.

### 16.3. Mocking Errors Before Sending Is Insufficient

A mock that only throws an exception **before** CQL is sent misses the hardest failure mode: the server already incremented, yet the response was lost. The test suite should cover both cases:

1. **Before-apply:** mutation never reached the server; retry may be the sole execution.
2. **After-apply/response-loss:** mutation applied, yet the client sees a timeout and resends.

You can test API logic with an outcome-simulating adapter and complement it with fault injection on a test cluster. Pure unit tests cannot prove consistency, network faults, or coordinator/replica behavior.

### 16.4. Testing Event Source Accuracy

When using an event log:

- Two requests with the same `event_id` must route to the same shard/primary key.
- Same ID + same payload is treated as a valid duplicate.
- Same ID + different payload is treated as an error/conflict.
- The projector can rerun after a crash without doubling the total.
- Two generations writing out of order do not regress the total.
- Late events or retractions have reconciliation rules.
- Never use `ALLOW FILTERING` to scan an entire table during an HTTP request.

## 17. Runbook When Counter Drift Is Detected

### 17.1. Isolate Before Fixing

1. Identify the table, `page_id`, bucket, shard (if any), and time window.
2. Check for recent changes in gateways, Spring Retry, driver config, or brokers.
3. Compare request IDs and event IDs against observed mutation counts.
4. Inspect post-send CQL timeouts and coordinator/network incidents.
5. Check RF, local DC, and read CL to rule out replication lag.
6. Look for hot partitions and abnormal attempt spikes.
7. If an event log exists, sum unique events within the exact scope.
8. Stop the unsafe retry source before fixing data.

### 17.2. Do Not Blindly Subtract Back

Suppose the counter reads 1,002 while the reconciled total is 1,000:

~~~sql
UPDATE metrics.page_views_by_day
SET views = views - 2
WHERE page_id = ? AND day_bucket = ?;
~~~

This subtraction **is also non-idempotent**. If the response drops and an operator runs it again, the counter can drop to 998, while active writers may still be incrementing. Never schedule a self-retrying "drift-fix" script as if `views - 2` were reassigning a value.

The reliable recovery approach when exactness is required: rebuild a **regular `bigint` absolute projection** from the event source by generation and publish the snapshot timestamp. If a native counter must be adjusted manually, follow a runbook controlling writers, tracking outcomes, validating in staging, and planning rollback/reconciliation.

### 17.3. Retention/Reset Requires Distributed Awareness

Deleting a counter row does not erase event history, nor does it stop a broker from redelivering. Resetting or deleting counters introduces tombstone/replication/repair effects and races with active writers. Never run manual resets in production to "zero out a counter" without understanding counter lifecycle behavior in your Cassandra version.

## 18. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "Resending `views + 1` doesn't change data because the CQL is identical." | Each execution can increment by one more. |
| "Prepared statements prevent duplicates." | Preparing only compiles the query shape and bind types. |
| "LOCAL_QUORUM guarantees exactly-once." | CL does not track event IDs. |
| "A timeout means it did not increment." | The mutation may already have applied. |
| "Re-reading the total tells whether the event was counted." | A sum does not reveal which deltas contributed to it. |
| "`setIdempotent(true)` makes addition safe." | The flag describes semantics; it does not change them. |
| "Disabling driver retries removes all risk." | HTTP, Spring, brokers, and operators can still replay. |
| "`COUNTER BATCH` is a deduplicating transaction." | Retrying a batch can still reapply effects. |
| "Marker IF NOT EXISTS then counter += 1 is atomic." | Crashing between the two mutations undercounts. |
| "Counter first then marker is enough." | Crashing between the two mutations double-counts. |
| "`@Version` turns counters into conditional updates." | Counters lack direct LWT like regular `bigint`. |
| "`save(entity)` can reset a counter." | Counters use add/subtract operators, not arbitrary assignment. |
| "Sharding solves duplicates." | It only distributes load; double-counting still happens. |
| "Absolute totals don't need versions." | Older jobs can overwrite newer snapshots. |
| "Counters suit enforcing non-negative inventory." | Appropriate CAS/conditional coordination is needed. |
| "Fixing drift with `views - 2` is safe to retry." | Subtraction is also non-idempotent. |

## 19. Self-Check Questions

**Question 1.** Why is `views = views + 1` non-idempotent?

*Answer:* Executing it twice can increment by two, whereas executing once increments by one.

**Question 2.** After a timeout, can the service be certain the counter did not increment?

*Answer:* No; the request may have applied while the response was lost.

**Question 3.** What does `setIdempotent(false)` protect against?

*Hint:* Prevents driver policies from treating the addition as safe for extra attempts, though it does not stop retries at other layers.

**Question 4.** Why doesn't `LOCAL_QUORUM` deduplicate?

*Hint:* It has no event IDs or deduplication logic.

**Question 5.** What is the risk of writing a marker first and incrementing afterwards?

*Hint:* Crashing between the two steps causes an undercount.

**Question 6.** What is the risk of incrementing first and saving a marker afterwards?

*Hint:* Crashing between the two steps causes a double-count on retry.

**Question 7.** Is `COUNTER BATCH` exactly-once when resent?

*Answer:* No.

**Question 8.** Why are immutable events needed for accurate event-based reporting?

*Hint:* Allows deduplication by ID and rebuilding totals.

**Question 9.** Does sharding counters prevent duplicate events?

*Answer:* No; it only distributes load.

**Question 10.** Why can a `bigint` total regress?

*Hint:* An older snapshot projector can write after a newer snapshot without CAS/generation checks.

**Question 11.** What should you choose to protect non-negative inventory?

*Hint:* `bigint` + LWT/CAS or an appropriate transactional tool.

**Question 12.** Why isn't committing the broker offset after a counter update sufficient?

*Hint:* A consumer crash before ack causes the broker to redeliver.

**Question 13.** What test uncovers unknown-outcome handling?

*Hint:* Server applies the mutation and intentionally drops the response.

**Question 14.** Is `views = views - 2` safe to retry?

*Answer:* No, subtraction is also non-idempotent.

## 20. Production Checklist

- **Model:** Choose native counters only when the business accepts counter semantics.
- **Schema:** Only counter columns outside the primary key; partition/bucket by access pattern.
- **CQL:** Use increment/decrement; never assume resets by assignment, TTL, or direct LWT.
- **Driver:** Prepare/bind proper types; set `setIdempotent(false)` on counter mutations.
- **Retries:** Audit client, gateway, Spring, Java Driver, broker, scheduler, and manual replays.
- **Unknown outcomes:** Timeouts do not prove a write did not occur; define error/reconciliation contracts.
- **CL/RF:** Choose consistency for SLAs/visibility, never treating it as event dedup.
- **Source of truth:** When exactness is required, keep event IDs, stable primary keys, and an immutable source.
- **Atomicity:** Do not treat marker + counter as a single transaction.
- **Derived totals:** Use absolute totals with generation/CAS or writer ordering.
- **Invariants:** For quotas/inventory, use regular tables and suitable conditional protocols.
- **Hot keys:** Monitor per-partition QPS and p95/p99; sharding helps load, not dedup.
- **Retention:** Bucket by consistent timezone, with deletion/reconciliation policies.
- **Observability:** Log request IDs per policy; track timeout/retry/drift/checkpoint metrics.
- **Testing:** Before-apply, after-apply response loss, broker redelivery, duplicate IDs, mid-write crashes.
- **Operations:** Stop the duplicate source first; never blindly subtract back on counter drift.
- **QA:** This is STEP_4 knowledge authoring; the specialized STEP_6 Content QA pass has not been run yet.

## References

- [Apache Cassandra — CQL Types](https://cassandra.apache.org/doc/latest/cassandra/developing/cql/types.html): the `counter` type and table constraints.
- [Apache Cassandra — CQL Reference](https://cassandra.apache.org/doc/latest/cassandra/developing/cql/index.html): `UPDATE`, counter add/subtract, batches, and conditional CQL.
- [Apache Cassandra — Architecture](https://cassandra.apache.org/doc/latest/cassandra/architecture/): replication, distributed writes, and consistency.
- [Apache Cassandra Java Driver](https://apache.github.io/cassandra-java-driver/): `BoundStatement`, idempotency, retries, and execution profiles.
- [Spring Data Cassandra Reference](https://docs.spring.io/spring-data/cassandra/reference/): `CqlSession`, repositories, `CassandraTemplate`, LWT, and entity mapping.
- [Spring Retry Reference](https://docs.spring.io/spring-retry/docs/current/apidocs/): evaluating operation semantics before applying automatic retries.

## Conclusion

**Cassandra counter increments/decrements are non-idempotent.** If `views = views + 1` applies twice, the count can rise by two; if the first response is lost, the client typically cannot tell the final outcome and a blind retry can double-count. `PreparedStatement`, `LOCAL_QUORUM`, `setTimeout`, and `setIdempotent(false)` each play a role, yet cannot create an exactly-once guarantee for a business event.

In **SPRING_DATA_CASSANDRA**, use native counters for metrics that tolerate drift and control retries at every layer. When exact, auditable totals are needed, persist an immutable event source with stable IDs, deduplicate at the source, aggregate into versioned absolute totals, and support replay/reconciliation. For invariants like non-negative inventory, choose a `bigint` table with CAS/LWT or an appropriate transactional mechanism. Only combining the right access patterns, partition keys, consistency, paging, load observability, and real failure testing lets a distributed Cassandra system count reliably.





