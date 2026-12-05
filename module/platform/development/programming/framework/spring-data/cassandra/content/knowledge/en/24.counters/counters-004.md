# Increment Semantics vs Assigning a Value

In **Spring Data Cassandra**, two requirements are easily confused as being the same: **"increment views by 1"** and **"set total views to 100"**. To Apache Cassandra, these are **two mutation kinds with different semantics**. Incrementing by a change amount (*delta*) on a `counter` column is not the same as assigning an absolute value to a regular `bigint` column.

This distinction becomes even more critical when multiple application instances write concurrently, requests time out, the driver retries operations, or replicas temporarily lose connectivity. An increment may suit accumulating metrics, yet **does not automatically guarantee each event is counted only once**. An assignment may suit deterministic state, yet reading the current value, adding 1, and writing back risks a **lost update** when multiple writers compete.

This lesson belongs to the **Counters** chapter of the `SPRING_DATA_CASSANDRA` module. We will learn how to write accurate CQL for counters, design tables around partition keys, distinguish delta addition from assignment, implement via `CqlTemplate`/Java Driver 4, handle retries, and decide when **not to use Cassandra counters**.

## 1. From Business Requirements to Write Semantics

Distinguish four questions before choosing a table:

| Requirement | Desired Semantics | Initial Choice |
| --- | --- | --- |
| One more page view occurred | Add 1 to the existing total | Counter with `views = views + 1` |
| Aggregator received 250 more views | Add a delta of 250 | Counter with `views = views + 250` when the delta is trusted |
| Operations finalizes the monthly total as 12,000 | Set an absolute value of 12,000 | Regular `bigint` column with update/version policy |
| Each payment transaction must be counted exactly once | *Exactly-once* invariant per transaction | Store events/idempotency + controlled aggregation pipeline; not just a counter |

**Rule:** an increment means "apply this change", whereas an assignment means "the new value must equal X". The two operations cannot substitute for each other merely by renaming a repository method.

```mermaid
flowchart TD
    A["Request to update a number"] --> B{"Need to write a delta or an absolute value?"}
    B -->|Cumulative delta| C["Evaluate Cassandra counter"]
    B -->|Absolute value| D["Use a regular numeric column"]
    C --> E{"Must each event be counted exactly once?"}
    E -->|Yes| F["Event log / dedup / projection with recovery workflow"]
    E -->|Tolerate retry limits| G["UPDATE counter = counter + delta"]
    D --> H{"Writer contention?"}
    H -->|Yes| I["LWT / version / single writer if suitable"]
    H -->|No| J["Assign value per write contract"]
```

## 2. Counter Tables and Regular Numeric Tables Are Different Data Models

Suppose an application tracks page views per tenant by UTC day. With a Cassandra counter:

```sql
CREATE TABLE page_views_counter_by_day (
    tenant_id  text,
    page_id    uuid,
    view_day   date,
    views      counter,
    PRIMARY KEY ((tenant_id, page_id, view_day))
);
```

Here the triple `(tenant_id, page_id, view_day)` is the **composite partition key and full primary key**. Each tenant/page/day tuple has one logical counter. The `views` column has type **`counter`**, not `bigint`.

A table storing absolute values can be designed separately:

```sql
CREATE TABLE page_view_target_by_day (
    tenant_id  text,
    page_id    uuid,
    view_day   date,
    views      bigint,
    version    bigint,
    PRIMARY KEY ((tenant_id, page_id, view_day))
);
```

Both tables share the same primary key structure but **are not equivalent**:

- In the first table, `views counter` supports **increment/decrement** operations using counter syntax.
- In the second table, `views bigint` is regular numeric data that can be **assigned** in `UPDATE` or `INSERT`; protecting against concurrent writers requires adding a concurrency policy.
- `version` in a regular table is a business column used for conditional comparisons. Cassandra **does not auto-increment `version`** merely because it is named `version`.

The examples that follow assume tables were created by a managed migration. Do not create tables dynamically on every service startup.

## 3. Correct Syntax for Incrementing and Decrementing Counters

For a counter table, use `UPDATE` with arithmetic on **the counter column itself**:

```sql
-- Add one view.
UPDATE page_views_counter_by_day
SET views = views + 1
WHERE tenant_id = 'tenant-a'
  AND page_id = 550e8400-e29b-41d4-a716-446655440000
  AND view_day = '2026-11-25';

-- Add 25 views aggregated from a controlled source.
UPDATE page_views_counter_by_day
SET views = views + 25
WHERE tenant_id = 'tenant-a'
  AND page_id = 550e8400-e29b-41d4-a716-446655440000
  AND view_day = '2026-11-25';

-- Subtract three units per an allowed business rule.
UPDATE page_views_counter_by_day
SET views = views - 3
WHERE tenant_id = 'tenant-a'
  AND page_id = 550e8400-e29b-41d4-a716-446655440000
  AND view_day = '2026-11-25';
```

With no errors, no other concurrent mutations, and starting from 0, these three changes yield a logical total of `0 + 1 + 25 - 3 = 23`. These are **delta additions/subtractions**, not commands setting the counter to 1, 25, or 3.

Reading:

```sql
SELECT views
FROM page_views_counter_by_day
WHERE tenant_id = ?
  AND page_id = ?
  AND view_day = ?;
```

The read uses the **full partition key**. Returning no row should not silently be interpreted as "a counter with value 0 already exists" in every API; the application may choose to return 0 by default for display, while distinguishing **never written** from **written and currently summing to 0** if the business requires it.

### 3.1. Counters Do Not Support Absolute Value Assignment

The following statements **are not valid ways** to set a `counter` column's value:

```sql
-- WRONG: counters do not accept direct assignment.
UPDATE page_views_counter_by_day
SET views = 100
WHERE tenant_id = 'tenant-a'
  AND page_id = 550e8400-e29b-41d4-a716-446655440000
  AND view_day = '2026-11-25';

-- WRONG: do not INSERT a counter like a regular bigint column.
INSERT INTO page_views_counter_by_day
    (tenant_id, page_id, view_day, views)
VALUES ('tenant-a',
        550e8400-e29b-41d4-a716-446655440000,
        '2026-11-25', 100);
```

To start using a new counter key, the application typically only needs **`UPDATE views = views + delta`** with the full primary key; Cassandra handles the counter operation using its own semantics. There is no need to `INSERT` a counter row with an initial value.

### 3.2. Use Bound Values, Do Not Concatenate Numbers from Requests into CQL

```sql
UPDATE page_views_counter_by_day
SET views = views + ?
WHERE tenant_id = ?
  AND page_id = ?
  AND view_day = ?;
```

The first marker is an **integer delta compatible with counters** (typically bound as `long` in Java Driver 4); the next three markers are primary key components. The CQL still requires **the fixed `views` column and structure**. Bound parameters cannot change column names, table names, or turn a `bigint` assignment into a counter operation.

## 4. Counter Tables Have Specific Structural Restrictions

Cassandra counters are a **special column type** with constraints different from a table containing regular `int`/`bigint` columns:

| Rule | Design Implication |
| --- | --- |
| `counter` columns stay outside the primary key | Never use a counter as a partition/clustering key |
| Non-primary-key columns in a counter table must all be counters | Never mix `counter` with regular columns like `title text` in the same table |
| Counter mutations use addition/subtraction on the column itself | Never use `INSERT` to set a number or `SET views = 100` |
| No regular TTL support for counters | Design a separate bucketing/retention strategy |
| No `USING TIMESTAMP` like regular scalar writes | Never force regular timestamp/LWW mechanics onto counters |
| No LWT `IF ...` on counter updates | Never use counters for compare-and-set or hard limits |
| Never mix counter and non-counter mutations in the same batch | When using batches, follow CQL counter batch syntax/rules |

An **invalid** example caused by mixing counter and regular types outside the key:

```sql
-- WRONG: title is a regular column outside the primary key.
CREATE TABLE invalid_views (
    tenant_id text PRIMARY KEY,
    views     counter,
    title     text
);
```

If you need page title, owner, configuration, or update timestamps, store those attributes in a **regular entity table** designed around its access patterns; keep only keys and appropriate counters in the counter table.

### Counter Batches Do Not Turn Multiple Increments into a Business Transaction

Multiple CQL counter statements can be grouped using `BEGIN COUNTER BATCH`, yet batching **does not guarantee each event is counted exactly once**, nor does it create a general transaction spanning counters and an orders table across different partitions. Avoid grouping independent updates merely to save requests if doing so increases coordinator load or creates false expectations about atomicity.

## 5. Incrementing Is Not Reading and Assigning a New Value

Consider a regular table with `views bigint`. Two services both observe the initial value `views=10`:

```text
Service A: SELECT views -> 10
Service B: SELECT views -> 10
Service A: UPDATE SET views = 11
Service B: UPDATE SET views = 11

The result may be 11, even though there were two new views.
```

This is a **lost update**: two assignments computed from the same read snapshot. Cassandra does not automatically deduce "it should have been incremented twice" simply because both set the value to 11.

With counters, both writers issue an operation to **add a delta**:

```sql
UPDATE page_views_counter_by_day
SET views = views + 1
WHERE tenant_id = ? AND page_id = ? AND view_day = ?;
```

When two independent addition mutations are each applied exactly once without errors, the logical total increases by 2. Cassandra supports merging counter changes across writers/replicas without requiring each writer to read the total before writing back.

| Aspect | `counter = counter + 1` | `bigint = 11` |
| --- | --- | --- |
| Meaning | A change of +1 | An absolute value of 11 |
| Depends on a prior application read | Not needed to know current total | Yes, if 11 was computed from `SELECT` |
| Two identical consecutive operations | Semantically adds twice | Sets the same value twice |
| Retry after timeout | **Risk of double-incrementing** | Assigning the same value may leave the final result unchanged, though timestamps and concurrency still matter |
| Checking limit `views <= N` | No direct counter CAS | Can use conditional updates/LWT on regular tables |
| Best suited for | Cumulative statistics with clear error/risk contracts | State, finalized figures, versioned business data |

**Do not equate a counter update with an "exactly once" transaction.** Retry and network-failure issues are analyzed next.

## 6. The Dangerous Case: One Increment Executed Twice

A counter update is a **non-idempotent** operation. Executing the same `views = views + 1` statement twice has a different effect from executing it once.

Suppose a client sends an increment, Cassandra applies the mutation, but the response never reaches the client:

```mermaid
sequenceDiagram
    participant API as Service
    participant C as Cassandra
    API->>C: UPDATE views = views + 1
    Note over C: Mutation may already have been applied
    C--xAPI: ACK lost / client timeout
    Note over API: Unknown whether the first attempt succeeded
    API->>C: Retry same UPDATE views = views + 1
    C-->>API: ACK
    Note over C: Total may have increased by 2 instead of 1
```

Key distinctions:

1. **LWT's `[applied]` does not exist on regular counter UPDATEs.** There is no conditional result inside a counter mutation to ask "has this event ID already incremented?"
2. **A successful ACK does not prove an event was counted only once** if an upstream layer retried or sent duplicates.
3. **A timeout does not prove the operation was not applied.** Blind retrying can increment again.
4. **Not retrying** reduces some double-counting cases but can drop an increment when the mutation truly failed to apply. That is a trade-off, not an exactly-once solution.

Mechanisms like `LOCAL_QUORUM` consistency or reading from multiple replicas cannot fix the fact that **two independent addition mutations were already applied**. Replicas reconcile counter data according to counter semantics; they have no knowledge that both increments came from the same business event.

### 6.1. Idempotency Must Live Outside the Counter Operation

Suppose a webhook carries an `event_id`. You can insert the event into a ledger table by unique key using `IF NOT EXISTS` to detect duplicates. However, **"ledger write succeeded"** and **"counter increment succeeded"** are two separate operations.

If the process stops after the ledger write succeeds and before the counter increments, a retry may see the event already exists and **skip the increment**. Conversely, if the counter increments but the checkpoint is not saved, a replay can **double-increment**.

**Therefore, never claim** that merely running `INSERT IF NOT EXISTS event` before `UPDATE counter` creates a cross-table exactly-once transaction. When strict accuracy is required, design a durable event/ledger source of truth and a **repeatable re-aggregation or reconciliation** mechanism by event ID; the Cassandra counter serves only as a projection/metric, not a billing-critical decision maker.

## 7. Java Driver 4 Example: Non-Idempotent Delta Statement

When using Spring Boot with Java Driver 4, `CqlSession` is usually a shared resource. Example service allowing only **positive deltas** to record additional views:

```java
import java.time.LocalDate;
import java.util.OptionalLong;
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;

public final class PageViewCounterGateway {
    private final CqlSession session;
    private final PreparedStatement increment;
    private final PreparedStatement select;

    public PageViewCounterGateway(CqlSession session) {
        this.session = session;
        this.increment = session.prepare(
                "UPDATE page_views_counter_by_day " +
                "SET views = views + ? " +
                "WHERE tenant_id = ? AND page_id = ? AND view_day = ?");
        this.select = session.prepare(
                "SELECT views FROM page_views_counter_by_day " +
                "WHERE tenant_id = ? AND page_id = ? AND view_day = ?");
    }

    public void addViews(String tenantId, UUID pageId,
                         LocalDate day, long positiveDelta) {
        validateKey(tenantId, pageId, day);
        if (positiveDelta <= 0) {
            throw new IllegalArgumentException("Delta must be positive");
        }

        BoundStatement statement = increment.bind(
                positiveDelta, tenantId, pageId, day)
                .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
                .setIdempotent(false);

        session.execute(statement);
    }

    public OptionalLong readViews(String tenantId, UUID pageId,
                                  LocalDate day) {
        validateKey(tenantId, pageId, day);
        BoundStatement statement = select.bind(tenantId, pageId, day)
                .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM);

        Row row = session.execute(statement).one();
        if (row == null || row.isNull("views")) {
            return OptionalLong.empty();
        }
        return OptionalLong.of(row.getLong("views"));
    }

    private static void validateKey(
            String tenantId, UUID pageId, LocalDate day) {
        if (tenantId == null || tenantId.isBlank()
                || pageId == null || day == null) {
            throw new IllegalArgumentException("Missing partition key");
        }
    }
}
```

Explanation:

- `increment` and `select` are **prepared once** and reused by query shape.
- `setIdempotent(false)` communicates the intent **"unsafe to re-execute"** to driver retry/speculative execution policies that inspect this flag. It does not make counters exactly-once.
- `LOCAL_QUORUM` is an **example consistency setting** that must be chosen based on your actual replication factor and local datacenter. It does not prevent events from being double-counted.
- The read method returns `OptionalLong.empty()` when no row matches, leaving the business layer to decide whether to display 0.
- `pageId`, `viewDay`, and `tenantId` are all part of the key; they must be normalized/validated identically across writers and readers.

**If `session.execute` throws a timeout:** do not automatically call `addViews` again inside a catch block assuming the first attempt did not apply. The caller must evaluate accuracy requirements and the entire pipeline's retry policy.

## 8. `CqlTemplate` in Spring Data Cassandra

`CqlTemplate` fits when you want to work with CQL directly and map `Row`s without entity writes. An example of incrementing a counter:

```java
import java.time.LocalDate;
import java.util.UUID;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;
import org.springframework.data.cassandra.core.cql.CqlTemplate;

public void incrementPageViews(
        CqlTemplate template, String tenantId, UUID pageId,
        LocalDate day, long delta) {

    if (tenantId == null || tenantId.isBlank()
            || pageId == null || day == null || delta <= 0) {
        throw new IllegalArgumentException("Invalid input or delta");
    }

    SimpleStatement statement = SimpleStatement.builder(
            "UPDATE page_views_counter_by_day " +
            "SET views = views + ? " +
            "WHERE tenant_id = ? AND page_id = ? AND view_day = ?")
            .addPositionalValues(delta, tenantId, pageId, day)
            .setIdempotent(false)
            .build();

    template.execute(statement);
}
```

The snippet above is an **illustrative method to place inside a service** with a Spring-managed `CqlTemplate`. If the service needs specific consistency settings, configure them on the statement/template/driver per your version's API. What stays constant is that **delta is passed as a bound value** and the statement is **non-idempotent**.

### Why Not Use `repository.save` as an Increment?

If you map a counter into an entity and call:

```java
// NOT the way to represent a counter increment:
counterEntity.setViews(counterEntity.getViews() + 1);
repository.save(counterEntity);
```

then semantically this is "read existing number, set new value", not the counter update `views = views + ?`. Furthermore, entity-style `save`/insert **is not** a valid write mechanism for a CQL `counter` column.

For counter tables, prefer a **dedicated custom repository/service method** issuing CQL `UPDATE` with valid counter syntax, rather than trying to use CRUD `save` to hide this fundamental distinction.

## 9. When You Need to Set an Exact Value of 100

Suppose an operations dashboard lets an administrator "finalize the exact value as 100". With a counter, you cannot write `SET views = 100`. The idea of reading the current total 75 and sending `views = views + 25` **does not create a safe assignment** if:

- Another actor increments by 10 between the read and write steps.
- The initial read did not yet reflect all converging mutations.
- The delta write times out; a retry could apply it twice.

Therefore, **`delta = target - current` is not equivalent to an atomic set**.

For finalized values that must be protected from concurrent updates, use a **regular table** like `page_view_target_by_day`:

```sql
-- Assign an absolute value, not adding a delta.
UPDATE page_view_target_by_day
SET views = 100
WHERE tenant_id = ?
  AND page_id = ?
  AND view_day = ?;
```

This assignment is valid on `bigint`, though multiple writers can still overwrite each other by **write timestamp**. If you need to verify the data has not changed since it was read, use a conditional update on the **regular table**, for instance when the current version is 7:

```sql
UPDATE page_view_target_by_day
SET views = 100,
    version = 8
WHERE tenant_id = ?
  AND page_id = ?
  AND view_day = ?
IF version = 7;
```

This is a **lightweight transaction (LWT)** with a conditional check. Check the `[applied]` column in the result:

- `true`: condition matched; the new value/version was applied under LWT semantics.
- `false`: current version is no longer 7; the service must reload or report a conflict.
- Timeout: unknown whether the result was applied; reconcile rather than guessing.

This example assumes the row already exists with `version = 7`. When creating the row initially, use a controlled flow such as `INSERT ... IF NOT EXISTS`. **Counter tables do not support substituting `IF version = ...` directly**, because they are not regular scalar tables.

## 10. Never Use Counters to Enforce Inventory or Balance Invariants

Some problems involve addition/subtraction yet **are unsuitable for standalone counters**:

- "Remaining seats **must never be negative**."
- "An account can spend money only when **balance is sufficient**."
- "Each order deducts inventory **exactly once**."
- "Never exceed a hard limit of 100 requests."

Counters allow adding/subtracting deltas **without an atomic condition like `IF views >= 1`** to guard those invariants. Doing a `SELECT` to check `remaining=1` and then two writers both subtracting 1 is still a read-then-write race.

Choose tools according to requirements:

| Case | Recommendation |
| --- | --- |
| Views, clicks, task execution counts that can be reconciled | Cassandra counters may fit after evaluating retries and contention |
| Small inventory or hard-capped seat counts | Regular data + LWT/versioning or per-key reservation model |
| Financial balances | Ledger/event model and strong transactional guarantees fitting business needs |
| Count of paid orders | Source of truth is payment orders/events; counter is only a rebuildable projection |
| End-of-day summary dashboard | Aggregation pipeline with checkpointing/idempotency or finalized snapshots |

**Never treat `views = views - 1` as "subtract if enough remains".** Cassandra does not automatically enforce a floor of 0 and will not block negative numbers just because the column is named `remaining`.

## 11. Reading Counters and Consistency Levels

In a multi-replica Cassandra cluster, counters use dedicated storage and update-coordination mechanisms. When reading, the application still chooses a consistency level such as `LOCAL_ONE` or `LOCAL_QUORUM` based on topology and SLAs.

| Read CL | Considerations |
| --- | --- |
| `LOCAL_ONE` | Usually prioritizes fewer responses; may observe unconverged state |
| `LOCAL_QUORUM` | Requires more local replicas, typically higher cost/latency |
| `QUORUM` or other levels | Requires analyzing RF, multi-DC topology, network paths, and application scope |

**Higher consistency does not make increments idempotent.** If the same event successfully applied two increment mutations, a quorum reader will still read a value containing both additions. Nor should you promise strict instantaneous accuracy under every network failure, retry, and failover based solely on CL.

When testing, distinguish three failure categories:

1. **Unconverged data across replicas:** reading at different times and CLs can yield different values.
2. **Event applied multiple times:** the counter itself was double-incremented; raising read CL cannot fix it.
3. **Event never applied:** the counter is missing a delta; re-reading repeatedly will not materialize a lost delta.

Fixes must match the root cause: adjust retry policies, reconcile against event sources, review cluster/consistency settings, or revise the design.

## 12. Resetting Counters: Why Resetting via DELETE Is Risky

With a `bigint` column, resetting to 0 is a normal assignment. With a counter, there is no `SET views = 0` syntax. Some teams try `DELETE` followed by updating the same key again, but that **is not equivalent to an atomic reset**:

- Increment mutations may still be in flight or a client may be retrying.
- Replicas, tombstones, repair, and prior state may not yet have converged.
- A delete command provides no guarantee that "all increments from the old generation have stopped".

If the problem has **statistical periods** like day/week/month, placing a time bucket in the primary key already starts a fresh count under a **new key**:

```sql
-- A new day is a distinct partition key.
UPDATE page_views_counter_by_day
SET views = views + 1
WHERE tenant_id = 'tenant-a'
  AND page_id = 550e8400-e29b-41d4-a716-446655440000
  AND view_day = '2026-11-26';
```

If an immediate "reset right now" within the same day is required, design a **counter epoch/generation** in the key:

```sql
CREATE TABLE page_views_by_epoch (
    tenant_id  text,
    page_id    uuid,
    view_day   date,
    epoch_id   uuid,
    views      counter,
    PRIMARY KEY ((tenant_id, page_id, view_day, epoch_id))
);
```

Conceptual workflow:

1. Store the **active epoch** in a regular configuration table updated in a controlled way (using LWT if multiple writers can trigger resets concurrently).
2. On reset, create a new `epoch_id` and route writers/readers to that epoch.
3. Late increments carrying the old epoch **do not add into the new epoch**; they only affect the old key.
4. Track retention of old epochs and a separate deletion/recovery policy, because **counters do not support regular TTL**.

**Limitation:** switching the epoch in a regular table and incrementing in a counter table are **two separate operations**. When multiple services cache epochs, transition lag can occur; design epoch publishing, cache refresh, and reconciliation. An epoch establishes a **logical data boundary**, not an automatic cross-table transaction.

## 13. High Volume, Hot Partitions, and Sharding

A very popular page can receive thousands of views per second. If every mutation hits **one counter key**, contention/coordination and replica pressure rise; p95/p99 latency will not scale linearly with node count.

One scale-out strategy splits into multiple **counter shards**:

```sql
CREATE TABLE page_views_counter_sharded (
    tenant_id  text,
    page_id    uuid,
    view_day   date,
    shard_id   int,
    views      counter,
    PRIMARY KEY ((tenant_id, page_id, view_day, shard_id))
);
```

Writers pick a `shard_id` from a finite set using a controlled rule and issue `views = views + 1` to that shard. Readers aggregate all shards for that tenant/page/day to compute the total.

**Trade-offs:**

- Reduces contention on **one** counter key, at the cost of increasing the number of partitions read and summed.
- When shard count changes, readers must know which shard generations hold data; do not forget data in old shards.
- Summing shards across multiple requests does not form a globally atomic snapshot.
- Blind retries still double-increment **within a shard**; sharding does not solve idempotency.
- Cap shard counts, bound concurrent read fan-out, and choose caching/refresh strategies matching SLAs.

Do not shard merely because "Cassandra is distributed". Measure update rates, latencies, replica load, and key hotness first; sharding adds substantial complexity to read paths.

## 14. Limits on TTL, Deletion, and Retention

Counters differ from regular cells in that **they cannot use TTL like expiring `text`/`bigint` columns**. Consequently, daily counter tables accumulate data indefinitely unless an explicit retention process exists.

| Requirement | Considerations |
| --- | --- |
| Retain only 90 days of history | Use daily keys/buckets and an approved cleanup plan |
| Auto-expire individual counts | Counters do not support `USING TTL` |
| Delete/reconfigure a counter | Deletion must account for tombstones, in-flight increments, and key reuse |
| Track timestamp/owner per event | Do not mix regular fields with counters in one counter table |
| Freeze an end-of-period total | Snapshot to a regular table with versioning and a rebuildable source |

When deleting old counter data, account for **clients that might still write to old buckets**, retry/replay windows, node recovery, and repair/tombstones. If a system requires complex per-cell TTL expiration across the entire lifecycle, counters may not be the right choice.

## 15. Testing Distributed Edge Cases Properly

A simple test saying "call `UPDATE += 1` three times and `SELECT` returns 3" only verifies the **happy path**. The hard cases arise when success outcomes or request ordering become ambiguous.

| Test Scenario | Expected Outcome / What to Verify |
| --- | --- |
| Three sequential increments, no errors | Adds three deltas accurately in the test environment |
| Two services increment the same key | Avoids regular read-modify-write lost updates |
| Duplicate submission of the same event | Two increments **may** be counted; do not expect automatic dedup |
| Cassandra applies mutation but ACK is lost | Caller marks **unknown outcome**, avoids blind retry |
| One node/replica degrades | Impact on CL, timeouts, retries, and observed counts |
| Increment then decrement with valid deltas | Result reflects algebraic sum of applied mutations |
| Read a key never written | API distinguishes missing row from display-0 policy |
| UTC day rollover | Writers and readers follow the exact same bucket rule |
| Reset via new epoch | Late mutations bearing old epoch do not inflate new epoch |
| Non-negative requirement | Counters do not enforce the invariant; test alternative model |
| Multi-key sharding | Aggregates all shards and bounds fan-out; does not claim global snapshot |

For integration tests, use **real Cassandra or an equivalent test environment** to verify counter syntax, consistency, and CQL restrictions; mock repositories cannot accurately simulate counter shards, timeouts, and races.

## 16. Typical Mistakes and How to Fix Them

| Mistake | Consequence | Recommended Approach |
| --- | --- | --- |
| `SET views = 100` on a counter | Invalid counter syntax/semantics | Use a `bigint` table for absolute values |
| `INSERT` into a counter table like a regular entity | Operation incompatible with counter CQL | `UPDATE views = views + ?` |
| `SELECT views` then `UPDATE bigint = old + 1` | Lost updates when two writers read the same snapshot | Counters for deltas or LWT/versioning for regular data |
| Timeout -> immediately retry counter | Can double-count | Classify unknown outcomes and design an idempotent pipeline |
| Treating `LOCAL_QUORUM` as exactly-once | Confuses replica consistency with event dedup | Ledger/event source + reconciliation; suitable CL |
| Treating a counter as a non-negative balance | No atomic conditions on counters | State/ledger model + LWT/suitable transactions |
| `USING TTL` on counters | Unsupported | Separate buckets and retention workflow |
| Storing `title` alongside counters in one table | Violates counter table structure | Separate regular metadata table |
| `repository.save` to increment a counter | Does not express `counter += delta` | Dedicated custom CQL/driver writer |
| Using `DELETE` as an instant reset | Vulnerable to in-flight mutations/tombstones/key reuse | Switch to a new bucket or epoch |
| Very hot key, only raising replication factor | Contention likely persists | Measure load, consider bounded shards and aggregation |
| Not saving event IDs, later needing audits | Cannot trace which events were counted | Use event/ledger as source of truth |

## 17. Pre-Deployment Checklist

1. **Define the metric contract:** does the counter accumulate deltas, or must an exact value be set?
2. **Design the full primary key:** tenant, target object, and time bucket normalized consistently across writers/readers.
3. **Choose the right schema:** table has only primary key and counter columns; regular metadata lives separately.
4. **Use proper CQL:** `UPDATE counter = counter + ?` or `counter - ?`, never `INSERT`/`SET absolute`.
5. **Mark non-idempotent:** driver retries/speculative execution must align with counter semantics.
6. **Handle unknown outcomes:** timeouts, lost ACKs, and duplicate requests handled per business contract.
7. **Separate correctness tiers:** reconcilable stats differ from money, inventory, bookings, or hard quotas.
8. **Verify CL and topology:** read/write consistency does not replace idempotency.
9. **Plan lifecycle:** counters have no TTL; buckets, retention, resets/epochs, and cleanup need a plan.
10. **Measure hot keys:** continuous increments/decrements cause contention; sharding carries aggregation cost.
11. **Test failure modes:** timeout after apply, duplicate events, node failures, reading missing keys.
12. **Keep source of truth if rebuildable:** event IDs/checkpoints/snapshots with versioning and reconciliation.

## 18. Scenario Exercises

**Scenario A — Assigning via increment.** A counter currently returns 75 and an admin wants to set the total to 100. A developer plans to read 75 and send `views = views + 25`. Is the result guaranteed to be 100?

**Suggested answer:** No. Another writer can increment between the read and write, and the counter mutation could be retried. If an exact absolute value is required, use a regular table with versioning/LWT under concurrency.

**Scenario B — Retry after timeout.** A page-view request is sent once from mobile, but the gateway retries `UPDATE += 1` when no ACK arrives. Can it be guaranteed that exactly one view is recorded?

**Suggested answer:** No guarantee. The first mutation may have already applied. Retrying can double-count; not retrying can drop the view if the first mutation failed. You need an error-tolerance contract or an event/idempotency pipeline capable of reconciliation.

**Scenario C — Inventory.** A system has `remaining counter`; two customers buy concurrently when 1 item remains and each issues `remaining = remaining - 1`. Does the counter prevent the value from becoming -1?

**Suggested answer:** No. There is no CAS `IF remaining >= 1` on counters. Use key-based reservations, LWT on a regular table, or a suitable transaction to protect the invariant.

**Scenario D — Metadata.** A developer creates a table with `tenant_id PRIMARY KEY, views counter, title text`. Why is this wrong?

**Suggested answer:** Counter tables cannot mix counters with regular non-primary-key columns. Move the title into a metadata table; keep only keys and counter columns in the counter table.

**Scenario E — Reset at 12:00.** A scheduler deletes the counter row and continues incrementing on the same key. A message from before 12:00 arrives late after the reset. Can you guarantee the old message will not leak into the new total?

**Suggested answer:** No. Put a bucket/epoch in the key and tag messages with the right epoch; manage epoch transitions, writer cache staleness, and retention.

**Scenario F — Exactly once.** A system writes the event ID with `INSERT IF NOT EXISTS`, then increments a counter. Can the two steps be treated as an exactly-once transaction?

**Suggested answer:** Not yet. The process can crash between the two operations, or the counter can increment while the checkpoint is lost. You need compensation/reconciliation, rebuilding projections from an event ledger, or an architecture with matching atomicity.

**Scenario G — Performance.** A page receives 100,000 views/sec all writing to one counter key. Will merely raising RF from 3 to 5 reliably solve contention?

**Suggested answer:** No. Measure load, routing, latency, and write distribution; consider controlled sharding. Sharding increases read fan-out cost and does not fix duplicate-retry risks.

## Conclusion

In Cassandra, **incrementing a counter sends a delta** such as `views = views + 1`, whereas **assigning an absolute value** such as `views = 100` belongs to regular numeric columns, not `counter`. The two operations differ in concurrency behavior, storage, and especially **idempotency**: executing the same counter increment twice can increase the total twice.

With Spring Data Cassandra, proceed in order: **clarify business semantics -> design keys/buckets -> choose counter or regular numeric table -> use type-appropriate CQL -> control retries/timeouts -> select suitable consistency -> measure hot keys -> design retention and reconciliation**. Counters are valuable for cumulative metrics; they do not replace ledgers, LWT, or transactions when a problem demands exact values and strict business invariants.
