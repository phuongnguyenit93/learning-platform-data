# Restrictions on TTL, Timestamps, and Conditional Updates

## Learning Objectives

Apache Cassandra provides the **`counter`** data type to increment or decrement an integer value directly via CQL. It is useful for counts such as total visits or total recorded events per bucket. However, counters carry significant restrictions: **they cannot use TTL like regular columns, cannot specify explicit write timestamps in the usual way, and cannot perform conditional updates with LWT/`IF`**. A counter increment is also **non-idempotent**: if a request succeeded yet the response was lost, resending it can increment again.

This is a lesson in the **Counters** chapter of the `SPRING_DATA_CASSANDRA` module. With Spring Data Cassandra, we can still access Apache Cassandra through entity mapping, repositories, `CassandraTemplate`, `CqlTemplate`, and CQL queries; however, choosing a Java API **does not alter the special semantics of counters**. Query-driven design, partition keys, consistency, paging, and distributed performance still need careful thought from the start.

After this lesson, you will be able to:

- Write valid schemas and `UPDATE` statements for counters, distinguishing increments/decrements from absolute value assignments.
- Explain why `USING TTL`, `USING TIMESTAMP`, `TTL(counter)`, and `WRITETIME(counter)` do not apply to counter columns.
- Understand why `UPDATE ... IF ...` or standard optimistic locking cannot be used on counters like on regular columns.
- Distinguish **consistency level**, **counter value**, **idempotency**, and **business conditions**.
- Properly handle timeouts/unknown outcomes without turning one request into multiple increments.
- Use a Spring-managed `CqlSession` to send counter updates with bound parameters and non-idempotence declarations.
- Choose alternative models when the business requires TTL, audit timestamps, uniqueness, non-negative bounds, or exactly-once semantics.
- Design time buckets, shards, and concurrency tests suited to real workloads.

## 1. What Is a Counter, and What Is It Not?

In CQL, a regular `bigint` column can be assigned directly:

```sql
UPDATE normal_totals_by_id
SET total = 15
WHERE id = 11111111-1111-4111-8111-111111111111;
```

By contrast, a counter column is updated via **relative addition or subtraction on the existing value**:

```sql
UPDATE page_views_by_day
SET views = views + 1
WHERE page_id = 11111111-1111-4111-8111-111111111111
  AND view_day = '2026-11-25';
```

With an appropriate counter table, the meaning is "increase `views` by one unit", not "set `views` to 1".

### Comparison Table

| Property | Regular `bigint` | `counter` |
| --- | --- | --- |
| Updating value | Assign directly with `SET total = 15`. | Increment/decrement with `SET total = total + 1` or `- 1`. |
| Loading values via INSERT | Supported per regular schemas. | Counters require `UPDATE` with specific syntax; never INSERT counters like regular values. |
| Per-cell TTL | Supported for eligible data types and statements. | **TTL is not supported on counters.** |
| Explicit write timestamp | Can use `USING TIMESTAMP` when allowed by the statement. | **Client-supplied timestamps are not supported that way.** |
| `WRITETIME(column)` | Used to inspect the write timestamp of eligible regular cells. | **Cannot be used on counters.** |
| `UPDATE ... IF ...` | Can support LWT/CAS per CQL rules. | **LWT/`IF` is not supported on counters.** |
| Idempotent on repeated requests | Some fixed assignments can be idempotent in context. | **Increments/decrements are non-idempotent.** |

**Do not choose `counter` just because the value looks like an integer.** The more important questions are *how it is written*, *how accurate it must be*, *whether conditions are needed*, and *whether uncertain outcomes on timeouts are acceptable*.

## 2. Minimal Schema and Counter Table Constraints

Suppose we need to track views of a page by day:

```sql
CREATE TABLE page_views_by_day (
    page_id uuid,
    view_day date,
    views counter,
    PRIMARY KEY ((page_id), view_day)
);
```

Here:

- `page_id` is the **partition key**.
- `view_day` is a **clustering column**.
- `views` is the **counter column**.

For many products, `tenant_id` must be added to the key to prevent one tenant from accessing or accidentally writing another tenant's data. The table here is kept minimal to explain counters; a later section shows examples for multi-tenant and sharded designs.

### Counter Tables Cannot Arbitrarily Mix Regular Columns

A table containing a counter column follows a strict rule: **all non-primary-key columns must be of type counter**; you cannot add regular columns like `text`/`bigint`/`timestamp` to the same table and update them like a regular row.

The following schema example **is not a valid counter table design**:

```sql
-- Counter-example: last_updated is a regular timestamp in a counter table.
CREATE TABLE invalid_page_views (
    page_id uuid PRIMARY KEY,
    views counter,
    last_updated timestamp
);
```

If you want to store page titles, owners, or business timestamps, use a **separate metadata table**, or replace counters with another data model. Combining everything into one counter table is disallowed by CQL.

### A Counter Table Can Have Multiple Counters

```sql
CREATE TABLE article_reactions_by_id (
    article_id uuid PRIMARY KEY,
    likes counter,
    shares counter
);
```

Both `likes` and `shares` are counters. However, that does not allow the application to assume that incrementing them across separate requests forms an atomic business transaction.

### Valid Write Syntax

```sql
-- One view.
UPDATE page_views_by_day
SET views = views + 1
WHERE page_id = 11111111-1111-4111-8111-111111111111
  AND view_day = '2026-11-25';

-- Decrement one unit when business rules allow.
UPDATE page_views_by_day
SET views = views - 1
WHERE page_id = 11111111-1111-4111-8111-111111111111
  AND view_day = '2026-11-25';
```

Counters allow relative changes; they **do not enforce a built-in non-negative invariant**. If 1 is subtracted from 0, the application cannot expect the counter to reject it via a `CHECK(views >= 0)` rule.

### Invalid Absolute Assignment Syntax

```sql
-- Counter-example: counters cannot be assigned 0 like a regular bigint.
UPDATE page_views_by_day
SET views = 0
WHERE page_id = 11111111-1111-4111-8111-111111111111
  AND view_day = '2026-11-25';

-- Counter-example: never INSERT a counter value like this.
INSERT INTO page_views_by_day (page_id, view_day, views)
VALUES (
    11111111-1111-4111-8111-111111111111,
    '2026-11-25',
    0
);
```

Never use `DELETE then UPDATE + new value` to simulate a reset on the same key without understanding constraints around counter shards, replicas, and late-arriving data. **Counters are not a good choice for counts that must reset accurately and safely under concurrency.**

## 3. First Restriction: Counters Do Not Support TTL

TTL (time-to-live) on regular columns allows data to expire after a number of seconds. For counters, however, operations like the following are unsupported:

```sql
-- INVALID for counters:
UPDATE page_views_by_day
USING TTL 3600
SET views = views + 1
WHERE page_id = 11111111-1111-4111-8111-111111111111
  AND view_day = '2026-11-25';
```

The practical reason is that **a counter update is not a regular cell overwritten with a TTL**. Counters have dedicated mechanisms for storing and merging increment/decrement updates, whereas TTL requires clearly defining when a version of a cell expires. CQL provides no feature where "each counter increment lives for one hour and then automatically subtracts itself" for the `counter` type.

### Table-Level TTL Does Not Solve It Either

Do not create a counter table expecting `default_time_to_live` to turn increments into self-expiring values. Counters do not support TTL; positive TTL settings on counter tables are restricted/invalid under Cassandra's CQL rules. Verify your exact server version's schema rules and error messages; **never treat default TTL as a way to automatically decay counts over time**.

### There Is No "Per-Increment TTL"

Suppose:

```text
09:00  +1 view
09:15  +1 view
09:30  +1 view
```

A requirement to "count views only in the last 60 minutes" would require:

```text
10:00  the +1 at 09:00 expires
10:15  the +1 at 09:15 expires
10:30  the +1 at 09:30 expires
```

A counter holding a running total **does not store each addition as a separate event with its own TTL to auto-subtract upon expiration**. There is no CQL command like "TTL 3600 for this +1" on counters.

### The `TTL(counter)` Function Also Cannot Be Used

```sql
-- Counter-example: TTL() is not a valid selector on counter columns.
SELECT views, TTL(views)
FROM page_views_by_day
WHERE page_id = 11111111-1111-4111-8111-111111111111
  AND view_day = '2026-11-25';
```

Do not work around this by receiving `null` and treating it as "permanent": applying `TTL()` to a counter **is not a supported selector**. To inspect your system's retention policy, manage it at the business layer.

## 4. Second Restriction: Cannot Set Write Timestamps on Counters Like Regular Columns

On regular columns, Cassandra has the concept of write timestamps and supports expressions like:

```sql
-- Example using a regular column in an ordinary table.
UPDATE ordinary_metrics_by_id
USING TIMESTAMP 1700000000000000
SET total = 42
WHERE metric_id = 11111111-1111-4111-8111-111111111111;
```

For counters, **never use `USING TIMESTAMP` to set a timestamp on an increment**:

```sql
-- INVALID for counters:
UPDATE page_views_by_day
USING TIMESTAMP 1700000000000000
SET views = views + 1
WHERE page_id = 11111111-1111-4111-8111-111111111111
  AND view_day = '2026-11-25';
```

Counters are managed with additive/subtractive accumulation semantics, not as simple regular cells resolved via **last-write-wins** using client-supplied timestamps.

### Do Not Use `WRITETIME(counter)`

```sql
-- Counter-example: cannot retrieve WRITETIME() of a counter like a regular cell.
SELECT views, WRITETIME(views)
FROM page_views_by_day
WHERE page_id = 11111111-1111-4111-8111-111111111111
  AND view_day = '2026-11-25';
```

`WRITETIME(column)` is useful on eligible regular columns, yet **is not an API for querying counter update history**.

### "Count Is 100" Does Not Tell When the Last Increment Happened

Suppose:

```text
current counter: views = 100
```

From the value 100 alone, we do not know:

- Whether 100 requests arrived in one minute or over one year.
- When the latest update occurred.
- Who sent the increment.
- How many retries happened after timeouts.
- Whether an earlier decrement offset previous counts.

**You cannot reconstruct audit history from the final counter state.** If you need timestamps, actors, or operation IDs, record them in a separate data path with an explicit contract.

### Avoid Using the Client Clock to "Emulate" Write Timestamps

Writing:

```text
application sends UPDATE counter + 1
application logs currentTimeMillis()
```

does not create an atomic transaction between Cassandra and the log. The counter command can succeed while the service crashes before logging; or the log writes successfully and Cassandra times out. If accurate auditing is the goal, **design a workflow recording intent and outcome**, rather than treating two independent statements as one indivisible event.

## 5. Third Restriction: Counters Do Not Support Conditional Updates

Applications frequently want:

> "Only increment the count if the quota has not been exceeded."

or:

> "Only subtract one unit if the current counter is greater than 0."

On regular columns, LWT with an `IF` condition can be used within CQL's supported scope. On counter columns, **you cannot use conditional updates like this**:

```sql
-- INVALID for counters:
UPDATE page_views_by_day
SET views = views + 1
WHERE page_id = 11111111-1111-4111-8111-111111111111
  AND view_day = '2026-11-25'
IF views < 1000;
```

The issue is not merely the comparison operator in the example. **Cassandra does not support LWT/CAS on counter updates** the way `IF` works on regular rows.

### Cannot Use IF EXISTS or IF NOT EXISTS as a Shortcut

```sql
-- Counter-example: do not add IF EXISTS to turn an increment into CAS.
UPDATE page_views_by_day
SET views = views + 1
WHERE page_id = 11111111-1111-4111-8111-111111111111
  AND view_day = '2026-11-25'
IF EXISTS;

-- Counter-example: do not INSERT a counter with IF NOT EXISTS.
INSERT INTO page_views_by_day (page_id, view_day, views)
VALUES (
    11111111-1111-4111-8111-111111111111, '2026-11-25', 1
)
IF NOT EXISTS;
```

Do not confuse the `IF NOT EXISTS` capability of a **regular table** with counter update capabilities. They are **two different write models**.

### @Version Does Not Automatically Add CAS to Counters

A regular entity can have `@Version` and use optimistic locking if your Spring Data Cassandra version supports it. However, a counter table cannot simply add a regular `version bigint` metadata column to turn the counter into an LWT row, because **counters cannot be mixed with regular non-key columns** in the same table.

Therefore, do not attempt:

```java
// Conceptual counter-example, not a valid entity mapping for CAS:
// @Table("page_views_by_day")
// class PageViews {
//     @PrimaryKey private PageDayKey key;
//     private Long views;      // counter
//     @Version private Long version; // regular column: schema conflict
// }
```

If you need **quota checks, non-negativity, or CAS on a value**, choose a **regular table + version/LWT or a business coordination service** instead of a counter.

## 6. Quorum Does Not Turn Counters into CAS Either

Suppose an application tries to execute:

```text
1. SELECT views at LOCAL_QUORUM.
2. If views < 1000, UPDATE views = views + 1 at LOCAL_QUORUM.
```

Two requests A and B can both observe `views=999`:

```text
T1: A reads -> 999
T2: B reads -> 999
T3: A allows increment
T4: B allows increment
T5: A updates +1
T6: B updates +1
Result can be -> 1001
```

This is a **check-then-act** race. Even though each SELECT and UPDATE is acknowledged at the chosen quorum level, **the two operations are not combined into one atomic condition**.

| Requirement | Is a Counter Suitable? |
| --- | --- |
| Counting events with telemetry-level accuracy | Can fit if retry risks and reconciliation workflows are accepted. |
| Blocking the 1,001st use at an exact threshold of 1,000 | Should not rely on counter + Java check. |
| Never allowing a negative balance | Counters do not enforce that invariant. |
| Applying a unique operation ID only once | Counters have no per-increment CAS to deduplicate directly. |
| Updating two tables together with atomic rollback | Not a capability of a counter increment. |

**Consistency level defines replica acknowledgment scope; it does not enforce business operation conditions.**

## 7. Counter Increments Are Non-Idempotent

An **idempotent** write can be re-executed with the same input without changing the result further, under appropriate conditions. Conceptual example with a regular row:

```sql
-- Can be idempotent if there is no contention or other side effects:
UPDATE normal_totals_by_id
SET total = 42
WHERE id = 11111111-1111-4111-8111-111111111111;
```

Counter updates are different:

```sql
UPDATE page_views_by_day
SET views = views + 1
WHERE page_id = 11111111-1111-4111-8111-111111111111
  AND view_day = '2026-11-25';
```

If the same `+1` operation **is applied twice**, the total can rise by 2 instead of 1:

```text
Initial:   views=20
Attempt 1: views=21
Attempt 2: views=22
```

Therefore, the driver or infrastructure **must not arbitrarily retry counter updates as if they were idempotent SETs**. Higher consistency levels do not eliminate this risk when the client does not know whether the previous request applied.

### Timeouts Do Not Tell Whether the Counter Incremented

```text
Client                 Coordinator              Replicas
  |                         |                      |
  |--- UPDATE count+1 ----->|--------------------->|
  |                         |   some replicas process
  |<------- TIMEOUT --------|                      |
  |                         |   response arrives late |

Client does not know for sure whether the increment applied.
```

If it automatically retries immediately:

- It can **overcount** if the first attempt applied.
- It can count accurately if the first attempt did not apply.
- Results can vary further depending on replica health and error handling.

**No post-timeout counter SELECT can prove a specific operation ID was added exactly once**, especially when multiple clients increment concurrently.

## 8. COUNTER BATCH Does Not Solve Idempotency

CQL provides dedicated syntax for counter batches in supported scenarios:

```sql
BEGIN COUNTER BATCH
  UPDATE page_views_by_day
  SET views = views + 1
  WHERE page_id = 11111111-1111-4111-8111-111111111111
    AND view_day = '2026-11-25';

  UPDATE page_views_by_day
  SET views = views + 1
  WHERE page_id = 22222222-2222-4222-8222-222222222222
    AND view_day = '2026-11-25';
APPLY BATCH;
```

A counter batch **is not an ACID transaction** for enforcing conditions, deduplicating retries, or preventing double-incrementing on retry. Never arbitrarily mix counter mutations and regular mutations in one batch hoping to turn them into a multi-table transaction.

For incrementing a single counter, there is usually no reason to use a batch. Across many keys, check coordination overhead, token distribution, and business goals; **batches are not a general Cassandra throughput trick**.

## 9. Using CqlSession in Spring Data Cassandra

Even when an application uses Spring Data Cassandra, prefer an **explicit CQL path** for counters rather than assuming `repository.save(entity)` automatically translates a `Long` into an increment. Saving an ordinary entity expresses intent to assign current values; counters require relative addition.

Example gateway using Java 17+, Java Driver 4.x, and a Spring-managed `CqlSession`:

```java
import java.time.LocalDate;
import java.util.OptionalLong;
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;

import org.springframework.stereotype.Repository;

@Repository
public final class PageViewCounterGateway {

    private final CqlSession session;
    private final PreparedStatement increment;
    private final PreparedStatement read;

    public PageViewCounterGateway(CqlSession session) {
        this.session = session;

        this.increment = session.prepare("""
            UPDATE page_views_by_day
            SET views = views + 1
            WHERE page_id = ?
              AND view_day = ?
            """);

        this.read = session.prepare("""
            SELECT views
            FROM page_views_by_day
            WHERE page_id = ?
              AND view_day = ?
            """);
    }

    public void recordView(UUID pageId, LocalDate day) {
        BoundStatement statement = increment.bind(pageId, day)
                .setConsistencyLevel(
                        DefaultConsistencyLevel.LOCAL_QUORUM)
                .setIdempotent(false);

        session.execute(statement);
        // No IF or [applied] to check on this increment.
        // Timeouts must be handled as potentially unknown outcomes.
    }

    public OptionalLong readViews(UUID pageId, LocalDate day) {
        BoundStatement statement = read.bind(pageId, day)
                .setConsistencyLevel(
                        DefaultConsistencyLevel.LOCAL_QUORUM);

        Row row = session.execute(statement).one();
        if (row == null || row.isNull("views")) {
            return OptionalLong.empty();
        }

        return OptionalLong.of(row.getLong("views"));
    }
}
```

This example assumes the `page_views_by_day` table exists and the session connects to the right keyspace. It uses `LOCAL_QUORUM` as an **illustrative choice in a properly configured local datacenter**, not the optimal CL for every system. In multi-DC setups, define replication factors, routing, and read-after-write requirements.

### Why `setIdempotent(false)`?

`setIdempotent(false)` informs the Java Driver that the statement **is not safe to repeat arbitrarily**. This is an important signal for the driver's retry/speculative execution policies, yet it cannot prevent:

- An HTTP gateway from resending a request after a timeout.
- A message broker from delivering the same event multiple times.
- A service from calling `recordView()` twice due to an application bug.
- An operator from rerunning a processing job without checkpoints.

**Declaring non-idempotence does not make the operation idempotent.** It stops automated mechanisms from treating the statement as a harmlessly repeatable write; the application still needs a policy for unknown outcomes.

### Do Not Use `wasApplied()` on Regular Increments

`ResultSet.wasApplied()` applies to **conditional statements**. The counter update in the example has no `IF` and uses no LWT. Therefore, do not build a counter abstraction expecting `"applied=false -> retry after re-reading"` like optimistic locking.

`session.execute(...)` returning normally means the statement was processed per the driver/CL contract, **not a confirmation that the original request executed once across the entire workflow**.

### Why Use Prepared Statements?

- Key values are bound rather than concatenating inputs into CQL strings.
- A prepared statement can be reused across many requests.
- Each request builds its own `BoundStatement`, avoiding shared mutable key state.
- Consistency, timeout, and idempotence can be configured per statement.

Still, the Java Driver **cannot rescue a schema misaligned with business goals**. If you need a condition like "only increment while quota remains", choose a different data-layer model.

## 10. Repository and CassandraTemplate: Avoid Misconceptions About `save()`

Spring Data Cassandra supports entity mapping, converters, and repositories for Cassandra data. That does not mean writing:

```java
// Conceptual counter-example:
PageViews entity = repository.findById(key).orElseThrow();
entity.setViews(entity.getViews() + 1);
repository.save(entity);
```

is equivalent to an **atomic counter increment**. There are two problems:

1. Counter CQL does not accept `SET views = <absolute value>` like regular `bigint`.
2. Reading the old value and adding in Java still carries a read-modify-write race if executed as a regular update.

If using an entity to **read counter results**, verify mapping and conversions in your Spring Data version. But for the **increment write path**, use an API/CQL that genuinely emits `SET views = views + 1`, such as via `CqlSession` or an appropriate `CqlTemplate`.

| Tool | Suitable Capability | What Must Be Checked |
| --- | --- | --- |
| `CassandraRepository` | Reading entities/mapping by key when supported by module. | Never assume `save()` has increment semantics. |
| `CassandraTemplate` | Entity-mapped queries/updates when a suitable API exists. | Is the generated CQL actually a counter update? |
| `CqlTemplate` | Executing CQL and mapping Rows close to the driver. | Parameter binding, statement kind, exceptions/timeouts. |
| `CqlSession` | Prepared CQL, consistency, idempotence, driver options. | Application remains responsible for non-idempotent semantics and retries. |

When business correctness matters, **inspecting the actual CQL** is more meaningful than relying on Java method signatures alone.

## 11. How to Design Data Differently When TTL Is Needed

The requirement "each increment lives 24 hours" cannot be solved simply by adding `USING TTL 86400` to a counter. Clarify **what you want to count**:

- Total views **within a calendar day**?
- Views **in the last 24 hours**, sliding continuously with the current time?
- All-time cumulative views, keeping old buckets for only 30 days?
- **Unique** users within a time interval?

Those are four distinct contracts. No single counter table solves all of them automatically.

### 11.1. Counting by Time Bucket

For daily views, the key already includes `view_day`:

```sql
CREATE TABLE page_views_by_day (
    page_id uuid,
    view_day date,
    views counter,
    PRIMARY KEY ((page_id), view_day)
);
```

When a new day starts, the application writes to the key with the new `view_day`. Data from previous days retains its values for those days.

Advantages:

- Distinguishes totals per day.
- Queries by page and day are deterministic.
- No per-increment TTL needed to achieve daily windows.

Limitations:

- Counters **do not expire automatically**.
- A retention process is needed for old buckets unless kept indefinitely.
- A sliding 24-hour window does not match one calendar day.
- Accuracy remains affected by increment duplicates/retries.

**Partition key note:** in this schema, each `page_id` is one partition holding days as clustering columns. When a page has a very long history or runs too hot, revisit bucketing/sharding in the partition key rather than accumulating unboundedly.

### 11.2. Source Data as Regular Event Rows with TTL

If the product needs to retain individual events for seven days:

```sql
CREATE TABLE page_view_events_by_day (
    tenant_id uuid,
    page_id uuid,
    event_day date,
    event_at timestamp,
    event_id uuid,
    source text,
    PRIMARY KEY (
        (tenant_id, page_id, event_day),
        event_at,
        event_id
    )
) WITH CLUSTERING ORDER BY (event_at DESC, event_id ASC);
```

Writing an event is a **regular write**, so TTL can be specified:

```sql
INSERT INTO page_view_events_by_day (
    tenant_id, page_id, event_day,
    event_at, event_id, source
) VALUES (
    11111111-1111-4111-8111-111111111111,
    22222222-2222-4222-8222-222222222222,
    '2026-11-25',
    '2026-11-25T09:30:00Z',
    33333333-3333-4333-8333-333333333333,
    'WEB'
) USING TTL 604800;
```

Eligible regular cells expire per TTL. However, **never assume** deleting/expiring an event in this table automatically subtracts from a counter in another table. If both an event ledger and a counter aggregate exist, design an explicit aggregation, reconciliation, or rebuild workflow.

### 11.3. Finer Buckets for Sliding Windows

For "the last 24 hours", a system can use minute or hour buckets and sum buckets falling within the window:

```text
10:15 on Nov 25:
  sum hourly buckets from 11:00 on Nov 24
  through the 10:00 bucket on Nov 25
```

This is only an **approximation along bucket boundaries** unless detailed timestamps are retained. Smaller windows require reading/summing more buckets; larger windows drift more at boundaries. If exact per-event results are required, use an event source with explicit processing rules.

### 11.4. Deleting Old Buckets Is Not a "Free Counter Reset"

Counters do not support direct assignment to 0. Deleting and then updating **the same counter key** carries risks involving stale replicas, counter state, late-arriving data, and repair; do not treat it as a safe reset in all conditions.

If retention requires deleting buckets:

1. Define which buckets are closed and **no longer accept writes**.
2. Define how late-arriving events are handled.
3. Verify deletion/repair/compaction policies for your Cassandra version.
4. Avoid reusing the same key for a new counting generation; consider keys with a `generation` or new bucket.
5. Keep source data or reconciliation procedures to restore totals when needed.

TTL, tombstones, and `gc_grace_seconds` on regular data remain important operational concerns, yet **never rely on unsupported counter TTL** to simplify retention.

## 12. When Timestamps and Auditing Are Needed, Store Events Instead of `WRITETIME(counter)`

If the business asks:

> "Who incremented the counter, when, and by which operation?"

a counter holds only **the accumulated result**. Never try to extract history via `WRITETIME(views)` or add a non-counter `last_updated timestamp` column to the same table.

A regular event table should store:

- Stable `operation_id` or `event_id`.
- `actor_id`/request source, where policy permits.
- `event_at` and `received_at` with distinct business meanings.
- Event type and delta (if applicable).
- Tenant, resource, and bucket time for querying.

### Event Time Is Not Write Timestamp

`event_at` is when the event occurred per the application; `received_at` is when the service received it; write timestamp is internal metadata under Cassandra rules for eligible regular cells. They can diverge due to networking, async processing, replays, or clock skew.

For accurate auditing, reading `WRITETIME(event_type)` on a regular event table **also cannot replace** an audit record containing actor and operation ID. Write timestamps govern write resolution, not full business history.

### Separating Source Data from Aggregates

```mermaid
flowchart TD
    A["Event with operation ID"] --> B["Validate/record event source"]
    B --> C["Event store of regular rows"]
    C --> D["Checkpointed aggregator"]
    D --> E["Metrics table / projection"]
    E --> F["Dashboard"]
```

This is a **conceptual architectural pattern**, not a guarantee that every event is counted once. If a project needs an exactly-once effect, design a protocol defining how checkpoints and aggregate state are committed/recovered, and evaluate steps spanning multiple partitions. Choose an appropriate stream-processing or transactional store when requirements exceed what counters can safely provide.

## 13. When Conditional Updates Are Needed, Use Regular Tables and LWT

Suppose an API must guarantee remaining quota never goes negative. A **counter cannot use `IF remaining >= amount`**. The alternative is a versioned regular row model:

```sql
CREATE TABLE quota_by_tenant_key (
    tenant_id uuid,
    quota_key text,
    remaining bigint,
    version bigint,
    PRIMARY KEY ((tenant_id, quota_key))
);
```

Initialize with conditional INSERT:

```sql
INSERT INTO quota_by_tenant_key (
    tenant_id, quota_key, remaining, version
) VALUES (
    11111111-1111-4111-8111-111111111111,
    'daily-api-requests',
    1000,
    0
) IF NOT EXISTS;
```

Suppose the application just read `remaining=5, version=17` and wants to consume two units. It checks `5 >= 2` and sends:

```sql
UPDATE quota_by_tenant_key
SET remaining = 3,
    version = 18
WHERE tenant_id = 11111111-1111-4111-8111-111111111111
  AND quota_key = 'daily-api-requests'
IF version = 17;
```

If another request already changed the version, LWT returns `[applied]=false`. The application **re-reads, checks the new quota, recomputes, and retries within bounds**. When `remaining < amount`, it returns an insufficient-quota error instead of bumping versions to force a win.

### Why Does This Design Differ from Counters?

| Counter | Regular row + version/LWT |
| --- | --- |
| Writes `value = value + delta`. | Writes new value **if current version matches**. |
| No `IF`. | Can use valid conditional CQL. |
| No read-modify-write CAS on counters. | Can protect an invariant within LWT's supported scope. |
| Increment/decrement non-idempotent; blind retries dangerous. | Deterministic conflict branch, yet LWT timeouts **still require idempotency/outcome handling**. |
| No TTL support. | Regular data can use TTL under suitable conditions. |

**LWT does not make an entire workflow exactly-once.** After a timeout, a conditional update may have succeeded while the response was lost. When external side effects or multi-table operations exist, operation IDs and reconciliation are required.

### Drawbacks of Regular Row + LWT

- Higher Paxos/consensus cost than regular writes.
- A key with many competing writers becomes a hotspot.
- Must verify all writers follow the same protocol uniformly.
- Must handle `applied=false` and retry budgets.
- Conditions spanning multiple partitions/tables do not automatically form one ACID transaction.

Choose mechanisms by **business invariant**, not merely peak theoretical throughput numbers.

## 14. Idempotency Key in a Separate Table: Helpful Yet Insufficient

A team might try preventing double additions using:

```sql
CREATE TABLE processed_view_events_by_id (
    operation_id uuid PRIMARY KEY,
    page_id uuid,
    event_day date,
    processed_at timestamp
);
```

Then:

```text
1. INSERT processed_view_events_by_id ... IF NOT EXISTS
2. If applied=true, UPDATE page_views_by_day SET views=views+1
```

This workflow **has a failure gap**:

```text
LWT inserts operation ID -> succeeds
Service crashes before incrementing counter
Request arrives again -> operation ID already exists
Skips incrementing counter -> misses one count
```

Reversing the order:

```text
1. Increment counter
2. Save operation ID
```

also has a flaw:

```text
Increment counter -> succeeds
Service crashes before writing operation ID
Request arrives again -> assumes work was not done
Increments again -> double-counts one event
```

This illustrates the **dual-write problem**. An `INSERT IF NOT EXISTS` in a regular table does not form an atomic transaction with a counter increment in another partition. Nor can a counter participate in the same LWT as a conditional regular column.

### Choosing Solutions by Guarantee Level

| Goal | Reference Direction |
| --- | --- |
| Non-critical telemetry | Counters with careful retry handling, accepting drift and reconciliation. |
| Count each event ID once and remain rebuildable | Store an authoritative event source; aggregate from source with checkpoints. |
| Quotas/orders must never exceed limits | Regular row + LWT or business-constraint coordinator. |
| Exactly-once effect across multiple services | Transactional/reconciliation protocol or suitable infrastructure; not just counter + ID table. |
| Full auditing and retention required | Event ledger with explicit timestamps, actors, and TTL/policy. |

Never advertise counters as **"an exact transactional counter"** while retries and partial failures remain unresolved.

## 15. Sharding Counters to Relieve a Hot Partition

A very popular page can receive thousands of views per second. If every client updates the same counter key, all requests converge on **the same replica set**, easily creating a hotspot.

You can design a table with shard in the **partition key**:

```sql
CREATE TABLE page_views_by_day_shard (
    tenant_id uuid,
    page_id uuid,
    view_day date,
    shard_id smallint,
    views counter,
    PRIMARY KEY ((tenant_id, page_id, view_day, shard_id))
);
```

In this example, each `tenant_id/page_id/view_day/shard_id` combination is a distinct partition. The application distributes increments across a fixed shard count, such as 16 shards.

### Distribution Pattern

```text
Page P, day D:

shard 0  -> +1, +1, ...
shard 1  -> +1, ...
...
shard 15 -> +1, +1, ...

Displayed result:
  total(P,D) = sum(views across 16 shards)
```

Example increment:

```sql
UPDATE page_views_by_day_shard
SET views = views + 1
WHERE tenant_id = 11111111-1111-4111-8111-111111111111
  AND page_id = 22222222-2222-4222-8222-222222222222
  AND view_day = '2026-11-25'
  AND shard_id = 7;
```

### Important Conditions When Sharding

1. Pick shards via a controlled distribution mechanism; never let every client pick 0.
2. Put **`shard_id` inside the partition key** when the goal is spreading load across tokens.
3. Reading the total requires querying **multiple partitions**; there is no `SELECT sum(views)` that automatically merges all shards into a cluster-consistent transactional total.
4. Individual shard reads can observe different points in time.
5. Changing shard counts requires configuration versioning or a migration procedure so old data is not missed.
6. Never treat sharding as a fix for lack of idempotency: a resent increment can still double-count.

**Trade-off:** fewer hotspots at the cost of higher read/aggregation overhead and no atomic snapshot across all shards. Therefore, a daily summary dashboard may tolerate slight lag/approximation, while strict quotas must never rely on summing regular counter shards.

## 16. Consistency, Replication, and Counter Correctness

Cassandra allows setting consistency levels for counter updates and reads per server capabilities. Still, distinguish clearly:

```text
Counter update succeeding at LOCAL_QUORUM
    does NOT mean:
  - the request ID was deduplicated;
  - every increment applied once in all cases;
  - no competing counter updates exist;
  - a read in another DC sees it immediately;
  - data is synchronized with an audit table;
  - values can be CAS-checked against a quota.
```

### Multi-Datacenter

`LOCAL_QUORUM` typically counts replicas in the local datacenter. A write in DC-A and a read in DC-B using `LOCAL_QUORUM` hit **two disjoint replica sets**; you cannot conclude from single-DC quorum intersection formulas that cross-region reads always see updates immediately.

With counters, beyond replication lag, counter state mechanics and retry handling also matter. Verify directly against your version, replication strategy, topology, and real network faults rather than describing correctness solely as `R + W > RF`.

### No SERIAL/LOCAL_SERIAL for Counter Updates

`SERIAL` and `LOCAL_SERIAL` are for conditional LWT phases. Because counter updates lack `IF`, **never set a serial CL on a counter increment hoping to turn it into CAS**. If compare-and-set is needed, change the data model.

### Paging Does Not Create a Total Snapshot

A job paging across rows or sequentially reading multiple shards can observe them at **different moments in time**. `CassandraPageRequest` or paging state never creates a transactional snapshot spanning all partitions. For dashboards, define acceptable staleness and display an "aggregated as of" timestamp.

## 17. When Should You NOT Use Counters?

| Scenario | Why Counters Are Unsuitable | Alternative |
| --- | --- | --- |
| Reserving inventory with non-negative constraint | No `IF remaining >= quantity`. | Regular row + LWT or reservation service. |
| Deducting money / account balance | Requires strong invariants, audits, and idempotency policies. | Appropriate ledger / transaction store. |
| Counting unique users | Counters add events; they do not deduplicate identities. | Design around unique keys, event sets, or specialized aggregates. |
| Expiring each increment after N seconds | Per-increment TTL is unsupported. | Event ledger with TTL/buckets and re-aggregation. |
| Knowing who incremented and when | No `WRITETIME(counter)`/actor history. | Separate audit/event log. |
| Enforcing exact quota cutoff at boundary | Counters lack conditional updates. | Regular row CAS/LWT or coordinator. |
| Safely resetting absolute value at 00:00 | No `SET counter = 0`; deleting/reusing keys has caveats. | New bucket key, new generation, or regular state. |
| Guaranteeing exactly-once across queues/retries | Non-idempotent increments and dual-write problem. | Checkpointed idempotent aggregation/workflow. |

Conversely, counters remain useful for **statistics/telemetry** when the application understands retry-induced drift, maintains reconciliation, and does not tie counts directly to financial or strict business constraints.

## 18. Production Deployment: Monitoring and Error Policies

A counter write path needs more than `UPDATE ... SET count=count+1`.

### Request Path Checklist

1. **Event identity:** does the request carry a stable operation/event ID?
2. **Accuracy tier:** is drift from duplicate/missed updates acceptable?
3. **Timeout:** what does the API return when it is unknown whether the increment applied?
4. **Retries:** can the driver and HTTP/queue layers repeat calls?
5. **Idempotence:** is the statement marked non-idempotent?
6. **Schema:** does the partition key cover tenant/resource/time bucket properly?
7. **Load:** do hot keys need sharding, and what is the read aggregation cost?
8. **Retention:** is there a process for retiring old buckets?
9. **Auditing:** are events stored when business requires traceability?
10. **Monitoring:** are latency, timeouts, retries, mismatches, and partition load tracked?

### Metrics to Monitor

| Metric | Meaning |
| --- | --- |
| Counter update QPS per key/tenant | Identifies hot partitions. |
| Write/read p50, p95, p99 latency | Reflects replication, load, and compaction impact. |
| Timeouts and unknown-outcome rate | Risk of retries causing over/undercounts. |
| Duplicate operation IDs at source | Rate of message/request redeliveries. |
| Ledger vs aggregate mismatch | Drift of counts relative to source events. |
| Shards read per query | Fan-out cost and dashboard latency. |
| Repair/backlog/node health | Distributed cluster operational state. |
| Retention backlog | How many expired-lifecycle buckets remain pending? |

Never conclude "counters are 100% exact" merely because test requests succeed at `LOCAL_QUORUM`; simulate timeouts, duplicates, and failovers to expose true boundaries.

## 19. Common Errors and Resolutions

| Symptom | Cause to Check | Resolution |
| --- | --- | --- |
| `UPDATE ... USING TTL` fails | Counters do not support TTL. | Use buckets/event sources; never force TTL onto counters. |
| `TTL(views)` rejected | TTL selector does not apply to counters. | Manage retention in schema/app; do not read counter TTL. |
| `UPDATE ... USING TIMESTAMP` fails | Cannot set client timestamps on counters like regular cells. | Use an event/audit table for business metadata. |
| `WRITETIME(views)` fails | Counters do not expose write timestamps like regular columns. | Store event times in another regular table. |
| `UPDATE ... IF views < ...` fails | LWT/conditional updates do not support counters. | Switch to regular row + version/CAS. |
| Schema with counter and text/timestamp fails | Counter tables disallow mixing arbitrary regular non-key columns. | Separate metadata table. |
| `INSERT ... views = 0` fails | Counters cannot be INSERTed/assigned absolutely. | Use counter UPDATE for relative changes, not value forcing. |
| Retries double the value | Non-idempotent increment with unknown prior outcome. | Avoid blind retries; use operation IDs and reconciliation. |
| Count never returns to 0 | No simple TTL/reset on counters. | New bucket, retention workflow, or regular state. |
| Counter goes negative after decrement | No non-negative guard. | Use regular row CAS if invariant is mandatory. |
| Quota occasionally exceeded | Check-then-write is two requests, not CAS. | LWT on regular state or coordinator service. |
| Ledger and counter diverge | Dual writes are non-atomic, retries/unknown outcomes. | Design source of truth and reconciliation. |
| Slow aggregate reads | High shard/bucket fan-out or hot partition. | Bound scope, cache/aggregate appropriately, and benchmark load. |

### Debugging Order

1. **Inspect schema:** which columns are `counter`, which are primary keys? Any invalid regular columns?
2. **Inspect CQL:** does it use `USING TTL`, `TIMESTAMP`, `IF`, or absolute assignment?
3. **Inspect driver:** is the statement marked `setIdempotent(false)` with an appropriate retry policy?
4. **Inspect request chain:** are HTTP retries, queue redeliveries, or job replays occurring?
5. **Inspect consistency/topology:** CL, RF, datacenter, replica/node health.
6. **Inspect business requirements:** are you expecting TTL, auditing, uniqueness, or exact quotas from a counter?
7. **Inspect partitions/shards:** is load concentrated on one key? How many partitions does a total read touch?
8. **Cross-check source data:** can the aggregate be rebuilt or reconciled?

Fixing the right layer usually matters more than raising retry counts, increasing CL, or adding indexes.

## 20. Testing Counter Restrictions

Unit tests checking parameter binding and request orchestration are necessary, yet cannot replace testing **CQL against a real Cassandra server or equivalent integration environment**.

### Test Case Suite

| Test Case | Expectation |
| --- | --- |
| Create table with only keys and counters | Valid schema on counter-supporting versions. |
| Create table mixing counters and regular timestamp | Server rejects per counter table constraints. |
| UPDATE `views = views + 1` | Value increases per counter semantics. |
| UPDATE `views = views - 1` | Value decreases; no built-in non-negative guard. |
| INSERT an absolute counter value | Invalid query. |
| UPDATE with `USING TTL` | Query rejected; increments do not auto-expire. |
| `TTL(views)`/`WRITETIME(views)` | Cannot be used like regular column selectors. |
| UPDATE with `USING TIMESTAMP` | Server rejects unsupported syntax/option for counters. |
| UPDATE with `IF views < ...` or `IF EXISTS` | No valid conditional counter update. |
| Two distinct `+1` requests | Observe total change when both are processed. |
| Repeat the same `+1` request twice | Demonstrates non-idempotency: total can increase by two. |
| Fault-inject timeout after likely successful write | API handles unknown outcome without infinite auto-retries. |
| Multi-DC and local quorum | Verify read-after-write behavior per topology. |
| 16 distributed shards | Verify fan-out and summing across multiple partitions. |
| Event ledger with TTL | Verify event expiration **does not automatically subtract** from counter aggregates. |

### Representative Repetition Test

```text
Given:
  counter views=20 (created via prior increments)

When:
  send increment +1 for fixed key
  send increment +1 again for the same user intent

Then:
  views=22 may be observed
  => repeated request causes overcounting; no automatic dedup
```

For timeout tests, random timeouts are hard to reproduce reliably. Use fault injection or a test harness controlling responses between driver and server—**do not** rely on `Thread.sleep` or mocking `applied=false`, since counters do not return that field.

### Do Not Confuse CQL Tests with Business Guarantees

A test proving 1,000 concurrent increments yield a plausible count under specific load conditions **does not prove** future retries, partition failures, or client crashes will never cause duplicate/missed events. Aggregate quality must be evaluated against real contracts and reconciliation strategies.

## 21. Applied Exercises

**Question 1 — TTL.** A team writes `UPDATE counter SET views=views+1 USING TTL 3600` intending each view to expire after one hour. What is the problem?

**Hint:** Counters do not support TTL for increments. For a one-hour window, use buckets/events and aggregate properly; never attach TTL directly to counters.

**Question 2 — WRITETIME.** An administrator wants to use `WRITETIME(views)` to find out who incremented views last. Is this appropriate?

**Hint:** No. WRITETIME does not apply to counters, and even regular write timestamps do not record actors. You need an audit/event record.

**Question 3 — Reset to 0.** A UI needs stats reset at midnight. Can `SET views=0` be used on a counter?

**Hint:** No. Use a new daily bucket key/new generation or choose regular state with an appropriate protocol. Never arbitrarily delete and reuse old counter keys.

**Question 4 — IF.** An API wants to block the 1,001st increment using `IF views < 1000`. Why can't this be written directly on a counter?

**Hint:** Counters do not support conditional updates/LWT. Choose regular rows + version/CAS or a coordination service if exact blocking is required.

**Question 5 — Timeout.** Counter +1 timed out, yet may have been applied. Is it safe to resend immediately?

**Hint:** No. Increments are non-idempotent. Handle unknown outcomes according to your system's accuracy, idempotency, and reconciliation model.

**Question 6 — Idempotency.** Does setting `setIdempotent(false)` guarantee an HTTP gateway will not resend the request?

**Hint:** No. That is statement metadata for the driver; HTTP layers, queues, or applications can still retry.

**Question 7 — Dual write.** A service creates `operation_id` via LWT and then crashes before incrementing the counter. Can we say the operation applied exactly once?

**Hint:** No. The operation marker exists while the aggregate may be missing the increment. Two tables/partitions do not commit together automatically.

**Question 8 — Non-negative.** Can you rely on a counter plus a SELECT before UPDATE to guarantee a count never goes negative?

**Hint:** No. Two clients can observe the same stale value; SELECT+UPDATE does not form CAS.

**Question 9 — Sharding.** Does splitting a counter into 16 shards fix non-idempotent retries?

**Hint:** No. It reduces load concentration when distributed well, yet every increment on each shard can still be repeated.

**Question 10 — Daily stats.** Does using `view_day` to count by day mean old days' counters automatically expire?

**Hint:** No. Buckets separate counts over time; retention requires a separate policy.

**Question 11 — Regular table.** A quota must check a version and decrement remaining uses. Can you use `IF version = ?` on a regular table with `bigint remaining`?

**Hint:** Suitable LWT can be used, though you still must re-read and recompute on conflict, handle timeouts/idempotency, and ensure no other writer bypasses the protocol.

**Question 12 — Consistency.** Does setting `LOCAL_QUORUM` on a counter write prove the request only incremented once and another DC sees it immediately?

**Hint:** No. It sets local replica acknowledgment requirements; it does not solve dedup, idempotency, or cross-DC quorum intersection.

## Summary

**A counter in Apache Cassandra is a data type allowing relative increments/decrements**, not a regular `bigint` with extra operators. Because of its specialized semantics, **counters do not support TTL, explicit write timestamps like `USING TIMESTAMP`, or conditional updates/LWT with `IF`**; `TTL(counter)` and `WRITETIME(counter)` are likewise invalid diagnostic tools for counters.

The most critical restriction in distributed applications is that **increments are non-idempotent**. A timed-out request may already have applied; arbitrary resending causes overcounting. `COUNTER BATCH`, `LOCAL_QUORUM`, and marking statements non-idempotent only address specific aspects—**they do not turn counters into exact deduplicated transactions**.

In the `SPRING_DATA_CASSANDRA` module, use explicit CQL/`CqlSession` for increments; design **partition keys, time buckets, and shards** around workloads; and monitor latency, retries, and aggregate drift. Whenever you need **per-event TTL, timestamps/auditing, uniqueness, non-negative quotas, or conditional updates**, switch to **regular tables, LWT/CAS, event ledgers, or an appropriate coordinator**. Repositories, `CassandraTemplate`, and drivers are data-access tools; ultimate correctness depends on the data model and business protocol you choose.
