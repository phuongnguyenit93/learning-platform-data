# Reading TTL and WRITETIME to Inspect Metadata

## Learning Objectives

In **Apache Cassandra**, a row contains more than just business values. Each written value also carries metadata about **write time at microsecond precision** and, when an expiration policy applies, its **time-to-live (TTL)**. The two CQL functions `TTL(column)` and `WRITETIME(column)` let you observe part of that metadata directly when reading data.

For **Spring Data Cassandra**, understanding these functions is especially helpful when investigating why a field vanished after a write, why columns in the same row expire at different times, or why a write that looked newer failed to beat older data. However, the observed metadata **is not a complete audit log**, does not reveal who performed the write, does not prove data was physically deleted, and does not replace monitoring consistency, tombstones, or compaction.

This lesson belongs to the **TTL and tombstones** chapter of the `SPRING_DATA_CASSANDRA` module — accessing Cassandra through entity mapping, repositories, `CassandraTemplate`, and CQL, alongside query-driven table design, partition keys, consistency, paging, and distributed performance tuning.

After this lesson, you will be able to:

- Explain the meaning and units of `TTL(column)` and `WRITETIME(column)`.
- Distinguish **per-cell metadata** from a TTL or "update time" of an entire row/partition.
- Write `SELECT` statements with aliases, schema-valid key conditions, and proper `null` handling.
- Practice `INSERT ... USING TTL`, `UPDATE ... USING TTL`, and observe TTLs across different columns.
- Interpret microsecond write timestamps without **assuming they reflect exact real-world request order**.
- Read metadata with the Java Driver/`CqlSession` and organize clear mappings when using Spring Data Cassandra.
- Distinguish **TTL expiration, tombstones, `gc_grace_seconds`, repair, and compaction**.
- Design tests, diagnostic queries, and safe business-level audit tracking.

## 1. TTL and WRITETIME Are Not Ordinary Columns

Suppose a table stores an event:

```text
event_id     : E-101
summary      : "Temperature alert"
status       : "NEW"
```

In Cassandra, a regular column value such as `status` can carry:

```text
status = "NEW"
  write timestamp : 1795595400000000 (microseconds; illustrative)
  TTL at write    : 3600 seconds
  remaining TTL   : counts down over time
```

You do not need to add `status_ttl` or `status_written_at` columns to your schema just to read cell system metadata. CQL provides two selectors:

```sql
TTL(status)
WRITETIME(status)
```

| Function | Typical Result | Unit | What Is It Used For? |
| --- | --- | --- | --- |
| `TTL(column)` | Integer or `null` | **Seconds** | **Remaining** lifespan of a value with a TTL. |
| `WRITETIME(column)` | 64-bit integer or `null` | **Microseconds (µs)** | Write timestamp attached to the stored value. |

**Core point:** both functions read metadata for the **specified column value**, rather than returning a "row-wide TTL" or a "transaction `updated_at`".

### Mental Model Diagram

```mermaid
flowchart TD
    A["Row by primary key"] --> B["Cell: summary"]
    A --> C["Cell: status"]
    B --> D["TTL(summary)"]
    B --> E["WRITETIME(summary)"]
    C --> F["TTL(status)"]
    C --> G["WRITETIME(status)"]
    D --> H["Remaining seconds / null"]
    F --> H
    E --> I["Write timestamp µs / null"]
    G --> I
```

The two columns `summary` and `status` can be written at different times with different lifespans. Results from `TTL(summary)` and `TTL(status)` do not have to match.

## 2. Running Example: Events by Tenant, User, and Day

An application needs to store short-lived events for an API that "views a user's events for a single day". Each event has a summary and processing status, and both fields can be updated independently.

Illustrative CQL schema:

```sql
CREATE TABLE user_events_by_day (
    tenant_id uuid,
    user_id uuid,
    event_day date,
    event_at timestamp,
    event_id uuid,
    summary text,
    status text,
    PRIMARY KEY ((tenant_id, user_id, event_day), event_at, event_id)
) WITH CLUSTERING ORDER BY (event_at DESC, event_id ASC);
```

In this schema:

- **Partition key:** `(tenant_id, user_id, event_day)`. All three components must be provided to route a query to a single partition.
- **Clustering columns:** `event_at DESC` and `event_id ASC`. Both distinguish rows within the partition.
- **Regular columns:** `summary` and `status`. We will inspect metadata on these two columns.

Daily bucketing keeps partition size smaller than storing all events for a user in one eternal partition. However, if a single user generates millions of events per day, hourly buckets or sharding must be evaluated; this design is an extensible example based on workload.

### Why Not Query by `event_id` Alone?

In the schema above, `event_id` is only the second clustering column. To pinpoint a **specific row**, the query supplies the full key:

```sql
SELECT summary, status
FROM user_events_by_day
WHERE tenant_id = 11111111-1111-4111-8111-111111111111
  AND user_id = 22222222-2222-4222-8222-222222222222
  AND event_day = '2026-11-25'
  AND event_at = '2026-11-25T09:30:00Z'
  AND event_id = 33333333-3333-4333-8333-333333333333;
```

`TTL()` and `WRITETIME()` **do not fix a query missing its partition key**. They are simply expressions in the selection list of a `SELECT` statement that must already be valid for Cassandra.

## 3. Writing Data with TTL to Observe Metadata

Suppose an event should be retained for about one hour. CQL:

```sql
INSERT INTO user_events_by_day (
    tenant_id, user_id, event_day,
    event_at, event_id, summary, status
) VALUES (
    11111111-1111-4111-8111-111111111111,
    22222222-2222-4222-8222-222222222222,
    '2026-11-25',
    '2026-11-25T09:30:00Z',
    33333333-3333-4333-8333-333333333333,
    'Temperature alert',
    'NEW'
) USING TTL 3600;
```

`USING TTL 3600` sets a **3,600-second** TTL on the expirable data written by the operation. Primary key components are not treated as regular cells with separate TTLs you can read via `TTL(primary_key_column)`.

Right after writing, both `summary` and `status` will have nearly 3,600 seconds left. However, the exact number depends on execution/read timing, calculation mechanics, and second-level granularity.

### Reading TTL and WRITETIME

```sql
SELECT
    event_at,
    event_id,
    summary,
    status,
    TTL(summary) AS summary_ttl_seconds,
    WRITETIME(summary) AS summary_written_us,
    TTL(status) AS status_ttl_seconds,
    WRITETIME(status) AS status_written_us
FROM user_events_by_day
WHERE tenant_id = 11111111-1111-4111-8111-111111111111
  AND user_id = 22222222-2222-4222-8222-222222222222
  AND event_day = '2026-11-25'
  AND event_at = '2026-11-25T09:30:00Z'
  AND event_id = 33333333-3333-4333-8333-333333333333;
```

The names after `AS` are **column aliases in the result set**:

- `summary_ttl_seconds`: remaining seconds for `summary`.
- `summary_written_us`: write timestamp of `summary`, in µs.
- `status_ttl_seconds` and `status_written_us`: corresponding metadata for `status`.

An illustrative result could look like:

| Result Column | Illustrative Value |
| --- | --- |
| `summary` | `Temperature alert` |
| `summary_ttl_seconds` | `3578` |
| `summary_written_us` | A 64-bit integer in µs. |
| `status` | `NEW` |
| `status_ttl_seconds` | `3578` |
| `status_written_us` | A 64-bit integer in µs. |

**This is not output captured from a live cluster.** After a few seconds, the returned TTL decreases. Tests should never hard-match an exact value like `3600` at read time.

### `SELECT` May Return Zero Rows

If all useful values of the row have expired and no live data remains to form a readable logical row, `SELECT` may return no rows. In that case, there is no metadata left to read.

You cannot infer that "no row returned" means "the row was never written". It may have been written and later expired via TTL or been deleted.

## 4. TTL Is **Remaining** Time, Not Original TTL

If `TTL 3600` was used on write and you read ~10 minutes later:

```text
TTL at write          : 3600 seconds
Elapsed time          : ~600 seconds
TTL(column) on read   : ~3000 seconds
```

`TTL(column)` does not return the static number "3600" forever. It reflects the remaining lifespan at read time according to how Cassandra evaluates TTL.

### Distinguishing Three Time Quantities

| Quantity | Purpose | How It Is Obtained |
| --- | --- | --- |
| **Original TTL** | Retention policy at write time: keep 1 hour, 7 days, etc. | Business config, write parameters, or table default TTL. |
| **Remaining TTL** | How many seconds remain before the value expires. | `TTL(column)` at query time. |
| **Write timestamp** | Timestamp used to reconcile updates for the value. | `WRITETIME(column)`, in microseconds. |

Do not write business logic like:

```java
// Wrong inference:
// originalTtlSeconds = row.getInt("summary_ttl_seconds");
```

because the returned value shrinks over time. If you need to display or audit "7-day retention policy", store the policy in business configuration or an application-controlled metadata field.

### TTL Has Second-Level Resolution

`TTL(column)` returns seconds, not a microsecond-accurate countdown. Therefore:

- Two queries executed close together can return the exact same number.
- The value can be a few seconds smaller than the initial TTL immediately after writing.
- Do not use it as a precision clock to schedule API calls at "the exact final microsecond".
- Tests should assert ranges and expiration conditions rather than brittle exact values that cause flaky tests.

## 5. Same Row, Different Column TTLs

A common misconception: **"Once TTL is set on a row, all updates share the same expiration date."**

In Cassandra, regular column data is updated per cell. For instance, after inserting an event with `TTL 3600`, the application updates only `status` and wants the new status to live 10 minutes:

```sql
UPDATE user_events_by_day
USING TTL 600
SET status = 'ACKNOWLEDGED'
WHERE tenant_id = 11111111-1111-4111-8111-111111111111
  AND user_id = 22222222-2222-4222-8222-222222222222
  AND event_day = '2026-11-25'
  AND event_at = '2026-11-25T09:30:00Z'
  AND event_id = 33333333-3333-4333-8333-333333333333;
```

Then:

```text
summary:
  Written by the initial INSERT
  Remaining TTL: ~3600 seconds minus elapsed time
  WRITETIME: timestamp of the INSERT

status:
  Rewritten by the later UPDATE
  Remaining TTL: ~600 seconds minus time elapsed since UPDATE
  WRITETIME: timestamp of the UPDATE (per timestamp rules)
```

If you re-run the `SELECT` with all four metadata selectors:

| Expression | Expected Semantic Outcome |
| --- | --- |
| `TTL(summary)` | Remaining time on the `summary` cell from the older write. |
| `TTL(status)` | Remaining time on the `status` cell from the newer write. |
| `WRITETIME(summary)` | Timestamp of the currently effective `summary` version. |
| `WRITETIME(status)` | Timestamp of the updated `status` version. |

Observing two different TTLs **is not necessarily a bug**. It is often the direct result of writing individual columns separately.

### After `status` Expires

Once 10 minutes pass and `status` expires:

- `status` is no longer returned as a live value.
- `summary` may still exist.
- `TTL(status)` and `WRITETIME(status)` can no longer inspect the history of the expired value.
- The row may remain logically present because other cells are still alive.

Inspect **the selected columns individually** instead of assuming "event TTL = `TTL(status)`".

## 6. What Happens When a New Write Overwrites a Cell?

An upsert-style UPDATE/INSERT in Cassandra creates a new value version for a cell. The observed TTL and write timestamp belong to **whichever version wins under Cassandra's rules**, not a list of prior writes.

Example:

```sql
UPDATE user_events_by_day
USING TTL 1200
SET summary = 'Alert resolved'
WHERE tenant_id = 11111111-1111-4111-8111-111111111111
  AND user_id = 22222222-2222-4222-8222-222222222222
  AND event_day = '2026-11-25'
  AND event_at = '2026-11-25T09:30:00Z'
  AND event_id = 33333333-3333-4333-8333-333333333333;
```

After a successful write that becomes the winning version, `TTL(summary)` will be close to 1,200 seconds, and `WRITETIME(summary)` reflects the new version's timestamp.

**A column does not keep both an "old TTL" and a "new TTL" to SELECT simultaneously** like a history table. To track past edits, use a separate audit/event log.

### Updates Without `USING TTL`

If a column is rewritten without an explicit TTL, how the new TTL behaves depends on the table's `default_time_to_live` setting and the operation's semantics. Never assume a cell automatically inherits the remaining seconds from its previous version.

In particular, when using an ORM/repository:

- A `save(entity)` call may write many regular columns.
- An `UPDATE` changing a single field has a different scope.
- Certain Spring Data mappings/options may apply a TTL on write.
- A `null` field may translate into a cell deletion/tombstone depending on CQL generation.

Always verify the **actual emitted CQL**, rather than relying solely on method names like `save()` or `update()`.

## 7. When Does `TTL(column)` Return `null`?

`TTL(column)` is not always an integer. Important cases:

| Column State | Observed Value / Metadata |
| --- | --- |
| Live cell with TTL | `TTL(column)` is the remaining seconds. |
| Live cell **without TTL** | `TTL(column)` is normally `null`. |
| Regular column never populated in this row | Column value is `null`; metadata also has no live value to return. |
| Cell whose TTL expired | Cell is no longer observed as live; read metadata is typically `null` or the row disappears. |
| Deleted cell (`DELETE`) | You cannot use `TTL(column)` to view tombstone history like a normal record. |

**`TTL(column) = null` does not prove "this data lives forever".**

To conclude a value has no TTL, you must at least confirm that **the column holds a live value** and the result comes from that cell. If the column value itself is `null`, metadata alone cannot definitively distinguish "never written", "deleted", or "TTL expired".

### Anti-Example of a Bad Check

```java
// Wrong if used to make decisions:
// if (ttl == null) {
//     return "This value never expires";
// }
```

Safer interpretation:

```text
value != null && ttl == null
  -> Live value with no TTL observed on this read.

value != null && ttl != null
  -> Live value with the reported remaining TTL.

value == null
  -> SELECT metadata is insufficient to prove why the value is absent.
```

### TTL 0 vs. No TTL

In write/config contexts, `TTL 0` carries special meaning around applying no lifespan to the written value, interacting with table default TTL depending on version. **Do not equate "`USING TTL 0`" in a statement with observing "`TTL(column) = 0`" on read.**

To verify the exact effect of `TTL 0` in your project, test against your real Cassandra version and check `default_time_to_live`. When a live value has no expiration, `TTL(column)` may be `null`; it is not a guarantee that `0` is stored as cell TTL metadata.

## 8. `WRITETIME(column)` Returns Microseconds and What That Means

`WRITETIME(column)` returns the write timestamp attached to the cell's value version. The result is normally a 64-bit integer **in microseconds**.

Example:

```sql
SELECT
    status,
    WRITETIME(status) AS status_written_us
FROM user_events_by_day
WHERE tenant_id = 11111111-1111-4111-8111-111111111111
  AND user_id = 22222222-2222-4222-8222-222222222222
  AND event_day = '2026-11-25'
  AND event_at = '2026-11-25T09:30:00Z'
  AND event_id = 33333333-3333-4333-8333-333333333333;
```

When the result is a `long`, do not treat it as a **millisecond** Unix timestamp:

```text
Unix milliseconds : ~13 digits in the modern era.
Unix microseconds : ~16 digits in the modern era.

1 second = 1,000 milliseconds = 1,000,000 microseconds.
```

### Converting `WRITETIME` to `Instant` in Java

For epoch-based microsecond timestamps, convert to `Instant` by separating seconds and remaining microseconds:

```java
import java.time.Instant;

public final class CassandraTimeUtil {
    private CassandraTimeUtil() {}

    public static Instant fromMicroseconds(long micros) {
        long seconds = Math.floorDiv(micros, 1_000_000L);
        long microsPart = Math.floorMod(micros, 1_000_000L);
        return Instant.ofEpochSecond(seconds, microsPart * 1_000L);
    }
}
```

`Math.floorDiv` and `Math.floorMod` handle negative timestamps (pre-epoch) consistently, unlike naive integer division. **Never** pass raw `micros` directly into `Instant.ofEpochMilli(...)`, as the units will be off by 1,000x.

### `WRITETIME` Is Not `event_at`

The illustrative table has:

```sql
event_at timestamp
```

`event_at` is the **business event timestamp**, whereas `WRITETIME(status)` is the **write timestamp of the `status` cell**.

An event occurring at 09:30 might be ingested into Cassandra at 09:35, and its status updated at 10:00. Hence:

```text
event_at          : 09:30  (event occurrence time)
WRITETIME(summary): 09:35  (summary cell write timestamp)
WRITETIME(status) : 10:00  (status cell write timestamp)
```

`event_at` does not change when the application updates `status`. Conversely, `WRITETIME(status)` changes when the `status` cell is written.

## 9. `USING TIMESTAMP`: `WRITETIME` Can Differ from Real Wall-Clock Time

Cassandra uses timestamps for **last-write-wins** conflict resolution. Applications or drivers can specify explicit write timestamps.

Illustrative CQL example:

```sql
UPDATE user_events_by_day
USING TIMESTAMP 1700000000000000
SET status = 'IMPORTED'
WHERE tenant_id = 11111111-1111-4111-8111-111111111111
  AND user_id = 22222222-2222-4222-8222-222222222222
  AND event_day = '2026-11-25'
  AND event_at = '2026-11-25T09:30:00Z'
  AND event_id = 33333333-3333-4333-8333-333333333333;
```

`1700000000000000` is a **fixed illustrative timestamp**, not the time of the event date in the example. If this UPDATE wins, `WRITETIME(status)` reflects that timestamp even though the statement ran on another day.

**Warning:** because Cassandra resolves conflicts via timestamps, an UPDATE with an overly old timestamp may **lose** to existing values, while a timestamp far in the future can make subsequent normal writes fail to overwrite it. Do not run test `USING TIMESTAMP` statements on production data.

### Why Is `WRITETIME` Insufficient for Auditing?

`WRITETIME(column)` does not tell you:

- Which client or user performed the write.
- When the request arrived at the HTTP service.
- When the coordinator acknowledged the client.
- How many times a write was retried.
- Which upstream table/system originated the write.
- The complete business ordering of state transitions.

If timestamps are client-supplied off real clocks, replayed/backfilled, or skewed across clients, write timestamps are even less reliable as a sole audit source.

For audit history, build an **audit event** or separate change log capturing operation ID, actor, application timestamp, and business context rather than "reading `WRITETIME` to find out who edited last".

## 10. Which Columns Support `TTL` and `WRITETIME`?

CQL metadata functions are mainly used on **regular columns** stored as cells, and in cases supported by your Cassandra version for specific column types.

### Cases to Avoid

```sql
-- Do not call TTL/WRITETIME on primary key columns as cell metadata:
-- SELECT TTL(tenant_id), WRITETIME(event_id)
-- FROM user_events_by_day
-- WHERE ...;

-- Counters have distinct semantics and are not regular columns
-- supporting TTL or WRITETIME:
-- SELECT TTL(total_counter), WRITETIME(total_counter) FROM ...;
```

You normally cannot apply `TTL()`/`WRITETIME()` to **primary-key columns** or **counter columns** like regular columns; Cassandra rejects unsupported forms.

### Collection Columns and Complex Types

`list`/`set`/`map` columns can be stored as multi-cell structures depending on frozen/non-frozen declarations and write patterns. Metadata expressions over collections or individual elements have **version- and type-specific limitations and syntax**. Do not assume:

```sql
-- Example of what NOT to assume:
-- TTL(my_map) or WRITETIME(my_list)
-- always returns a single metadata value for the whole collection.
```

If your data requires per-element TTLs or collection write timestamps, check the CQL documentation for your running version and write integration tests against that schema. In this lesson, runnable examples use **two plain text columns** to avoid ambiguity.

## 11. Table Default TTL vs. Write-Time TTL

Cassandra provides the `default_time_to_live` schema option to apply a default TTL to eligible data written into the table when no override is given.

Standalone table example illustrating a 24-hour retention policy:

```sql
CREATE TABLE transient_notices_by_id (
    notice_id uuid PRIMARY KEY,
    message text,
    state text
) WITH default_time_to_live = 86400;
```

If you write:

```sql
INSERT INTO transient_notices_by_id (notice_id, message, state)
VALUES (
    44444444-4444-4444-8444-444444444444,
    'System alert',
    'ACTIVE'
);
```

then under matching schema and TTL semantics, the written regular cells inherit the table's default TTL. On read:

```sql
SELECT message,
       TTL(message) AS message_ttl,
       WRITETIME(message) AS message_written_us
FROM transient_notices_by_id
WHERE notice_id = 44444444-4444-4444-8444-444444444444;
```

`message_ttl` shows the **remaining TTL**, without revealing whether the TTL came from:

- A statement-level `USING TTL`.
- The schema's `default_time_to_live`.
- A write option configured through Spring Data.

To identify the **source of the policy**, inspect both the schema and the write paths. Metadata selector functions do not record how the TTL was applied.

### What to Watch When Modifying Default TTL

Changing a table's `default_time_to_live` does not automatically update the TTL of **all previously written cell versions**. Subsequent column changes must be evaluated based on write timing, explicit options, and Cassandra version.

Therefore:

1. Check old TTL values in a test environment.
2. Test new writes after the schema change.
3. Test updating an existing column.
4. Compare `TTL(column)` and `WRITETIME(column)` at each step.
5. Avoid claiming that altering the table configuration "extended" all existing data.

## 12. TTL Expiration, Tombstones, and Physical Data Cleanup

TTL is a **logical expiration** mechanism after a duration. Cassandra does not necessarily erase a value's bytes from every SSTable the exact second TTL hits 0.

```mermaid
flowchart TD
    A["Write regular cell with TTL"] --> B["Cell is live"]
    B --> C["TTL counts down over time"]
    C --> D["Cell expires"]
    D --> E["Deletion marker / tombstone in storage engine"]
    E --> F["Repair / compaction / eligible purge conditions"]
    F --> G["Old data can be physically reclaimed"]
```

### Distinguishing Three Stages

| Stage | What Happens | What Do `TTL()`/`WRITETIME()` Tell You? |
| --- | --- | --- |
| **Live cell** | Value can still be returned. | Can read remaining TTL / write timestamp. |
| **Expired or deleted cell** | No longer live data for read results. | No live metadata left to reconstruct that cell's history. |
| **Physical compaction cleanup** | Old data may be dropped from SSTables under safety conditions. | These two SELECT functions do not prove all bytes are gone. |

**Tombstones** ensure replicas recognize deleted or expired data across a distributed cluster. Deletion markers may need to be retained long enough to prevent replicas with stale data from resurrecting old values (*zombie data*) if repair is incomplete.

### `gc_grace_seconds` Is Not a Data-Deletion Timer

The `gc_grace_seconds` table option relates to the safety window and eligibility for tombstone garbage collection in Cassandra. It does **not** mean:

```text
TTL = 3600 seconds
gc_grace_seconds = 864000 seconds

=> guaranteed bytes are purged at exactly
   write time + 3600 + 864000.
```

Compaction, replica state, repair, tombstone type, and storage settings also affect the outcome. **Do not arbitrarily drop `gc_grace_seconds` to 0 just to reclaim space quickly** without assessing zombie-data resurrection risks.

### Read Path After TTL Expiration

A read query may still have to scan through many tombstones to find enough live rows, even with `LIMIT 20`. Therefore, high TTL churn inside a large partition impacts latency, CPU, I/O, and compaction.

`TTL(column)` is helpful for **diagnosing remaining lifespan**, but cannot replace tombstone metrics, SSTable sizing, and compaction/repair monitoring.

## 13. Reading Metadata with a Spring-Managed `CqlSession`

From Java, a clean way to access both metadata expressions is via **prepared CQL** using a Spring-injected `CqlSession`.

To keep metadata return types separate from domain entities, define dedicated DTOs:

```java
import java.time.Instant;
import java.time.LocalDate;
import java.util.Optional;
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;

public final class EventCellMetadataReader {

    public record CellMetadata(Integer ttlSeconds, Long writeTimeMicros) {
        public Optional<Instant> writeTimeAsInstant() {
            if (writeTimeMicros == null) {
                return Optional.empty();
            }
            long seconds = Math.floorDiv(writeTimeMicros, 1_000_000L);
            long remainder = Math.floorMod(writeTimeMicros, 1_000_000L);
            return Optional.of(
                    Instant.ofEpochSecond(seconds, remainder * 1_000L));
        }
    }

    public record EventDiagnostics(
            String summary,
            CellMetadata summaryMetadata,
            String status,
            CellMetadata statusMetadata) {
    }

    private final CqlSession session;
    private final PreparedStatement readMetadata;

    public EventCellMetadataReader(CqlSession session) {
        this.session = session;
        this.readMetadata = session.prepare("""
            SELECT summary,
                   TTL(summary) AS summary_ttl_seconds,
                   WRITETIME(summary) AS summary_written_us,
                   status,
                   TTL(status) AS status_ttl_seconds,
                   WRITETIME(status) AS status_written_us
            FROM user_events_by_day
            WHERE tenant_id = ?
              AND user_id = ?
              AND event_day = ?
              AND event_at = ?
              AND event_id = ?
            """);
    }

    public Optional<EventDiagnostics> find(
            UUID tenantId,
            UUID userId,
            LocalDate eventDay,
            Instant eventAt,
            UUID eventId) {

        Row row = session.execute(readMetadata.bind(
                tenantId, userId, eventDay, eventAt, eventId)).one();

        if (row == null) {
            return Optional.empty();
        }

        return Optional.of(new EventDiagnostics(
                row.getString("summary"),
                cell(row, "summary_ttl_seconds", "summary_written_us"),
                row.getString("status"),
                cell(row, "status_ttl_seconds", "status_written_us")
        ));
    }

    private static CellMetadata cell(
            Row row, String ttlColumn, String writeTimeColumn) {

        Integer ttl = row.isNull(ttlColumn)
                ? null : row.getInt(ttlColumn);

        Long writeTime = row.isNull(writeTimeColumn)
                ? null : row.getLong(writeTimeColumn);

        return new CellMetadata(ttl, writeTime);
    }
}
```

This example targets **Java 17+ and Java Driver 4.x**, assuming the table exists in the active keyspace, the session is Spring-managed, and codecs for `UUID`/`LocalDate`/`Instant` are available.

### Key Points in the Code

1. The prepared statement is created once for the reader's lifecycle.
2. Key values are **bound**, not concatenated into CQL.
3. The query supplies the complete partition key and clustering columns to locate a single row.
4. `row.isNull(...)` is checked **before** calling primitive getters `getInt`/`getLong`.
5. DTOs separate metadata from business entity fields.
6. Microsecond-to-`Instant` conversion preserves units and handles negative values.
7. `session.close()` is not called per request because the session belongs to the Spring context lifecycle.

**Note:** preparing statements in a constructor requires the Cassandra schema and connection to be ready at bean creation time. In production, use proper migration/schema-readiness checks or a controlled preparation strategy.

### Why Check `isNull` Before `getLong`?

Primitive getters cannot distinguish these two cases on their own:

```text
WRITETIME(status) = null
WRITETIME(status) = 0
```

Calling `getLong(...)` directly and feeding it into business logic without checking `isNull` loses the distinction of "no metadata". The same applies to TTL: **null does not always mean 0 seconds left**.

## 14. Spring Data Cassandra: Repositories, `@Query`, and Metadata Results

An entity repository reads and writes domain data:

```java
import org.springframework.data.cassandra.repository.CassandraRepository;

public interface UserEventRepository
        extends CassandraRepository<UserEvent, UserEventKey> {
}
```

where `UserEvent` and `UserEventKey` are entity/key classes mapped to `user_events_by_day` (defined in your project). Repositories offer clean ID-based APIs, however:

**A standard `findById(...)` returns the entity and does not automatically populate `TTL(column)`/`WRITETIME(column)` onto the object.**

### `@Query` Can SELECT Metadata

In Spring Data Cassandra, you can express metadata queries using `@Query`:

```java
import org.springframework.data.cassandra.repository.Query;

// Illustrative method inside an appropriate repository.
@Query("""
    SELECT summary, status,
           TTL(summary) AS summary_ttl_seconds,
           WRITETIME(summary) AS summary_written_us,
           TTL(status) AS status_ttl_seconds,
           WRITETIME(status) AS status_written_us
    FROM user_events_by_day
    WHERE tenant_id = ?0
      AND user_id = ?1
      AND event_day = ?2
      AND event_at = ?3
      AND event_id = ?4
    """)
// Choose a return type / projection whose metadata mapping is verified
// against your actual Spring Data Cassandra version.
```

The snippet above shows only the **CQL/annotation portion**, not a complete Java method declaration, because materializing `TTL(...)` and `WRITETIME(...)` into DTOs depends on the projection and mapping support of your Spring Data Cassandra version.

If an entity merely declares:

```java
@Column("status")
private String status;
```

Spring Data does not automatically know to map `status_written_us` onto any property. A SELECT alias is a **result column name**, not an automatic extension of the entity schema.

### Choosing an API by Result Contract

| Need | Recommended Approach |
| --- | --- |
| Read/write entities by primary key | Repository or `CassandraTemplate`. |
| Read single-column metadata with full control over aliases and return types | `CqlTemplate` with `RowMapper` or `CqlSession` directly. |
| Use `@Query` returning a DTO/projection | Verify version-specific mapping support with integration tests. |
| Analyze timestamps/TTLs across multiple columns | Single query explicitly selecting the expressions with an explicit mapper. |
| Read history of prior changes | Design a dedicated audit/event table; `WRITETIME` is not an audit log. |

Do not create an entity storing "old metadata" by assuming every returned alias corresponds to a writable CQL column.

## 15. Two Uses of Timestamps: Write Metadata vs. Business Time

In some systems, business requirements ask:

> "Display the event's expiration date and who changed its status last."

`TTL(status)` and `WRITETIME(status)` only answer **part** of that, and are not enough to satisfy the full requirement.

### Wanting to Display an Expiration Date

If the UI needs a stable `expires_at` field, consider storing a dedicated **business expiration timestamp** or deriving it from a policy controlled at the write layer.

Do not rely solely on adding:

```text
expires_at = WRITETIME(status) + TTL(status)
```

because:

- `WRITETIME` is a write timestamp (µs), while `TTL` is **remaining time** (seconds), not original TTL.
- Two values read at one instant may not correspond to the same sum that formed the original expiration date.
- Timestamps may be client-supplied or skewed.
- Metadata can be null; a cell might have been overwritten or expired.

An API displaying expiration dates should expose an **explicit data contract**, such as `expiresAt` computed by the service on emission alongside consistently applied TTL rules. If server-exact accuracy is needed, also evaluate clock skew and Cassandra's expiration handling.

### Wanting to Know Who Changed It Last

`WRITETIME(status)` does not store an actor. Create an audit record containing:

- `operation_id` for identification and deduplication.
- `actor_id` or authenticated principal.
- Business timestamp and service recording timestamp.
- Old/new values or states if permitted by data policy.
- Application outcome or conflict reason.

To support audit lookups, design the audit table around its queries and partition keys instead of relying on the current row's `WRITETIME`.

## 16. Consistency and Concurrent Updates

Cassandra uses replication and configurable consistency levels. A read:

```text
SELECT status, TTL(status), WRITETIME(status) ...
```

returns metadata corresponding to **the observed value/version** under how the request and replicas were processed. That result does not guarantee other requests have stopped writing or that no newer version exists on an unobserved replica in all scenarios.

### Quorum Does Not Turn `WRITETIME` into Absolute Real-Time Order

Suppose:

```text
Client A: UPDATE status='A' with timestamp=2000000
          -> QUORUM succeeds

Client B: UPDATE status='B' with timestamp=1000000
          -> arrives later, also acknowledged by QUORUM

Client C: SELECT status, WRITETIME(status)
          -> may observe status='A' and timestamp=2000000
```

Due to **timestamp-based last-write-wins**, a write with a larger timestamp wins even if another request was sent later in wall-clock time. Quorum overlap `R + W > RF` alone does not create linearizability or a wall-clock-ordered change history.

**The application must enforce versioning and business conditions** if requirements say "only change status when it is currently NEW", e.g., using conditional statements `UPDATE ... IF status = 'NEW'`/LWT when appropriate, rather than reading `WRITETIME` and issuing a plain update.

### Read-Then-Write Is Not Compare-and-Set

The sequence:

```text
1. SELECT WRITETIME(status)
2. Verify read timestamp matches expected
3. UPDATE status = 'ACKNOWLEDGED'
```

consists of **two separate operations** unless step 3 carries an atomic condition. Another writer can update between steps 1 and 3. Reading `WRITETIME` to build manual optimistic locking in Java **is not inherently safe**.

## 17. Performance: Only Read Metadata on Valid Query Paths

`TTL()` and `WRITETIME()` run inside `SELECT`; they are not an index for finding all soon-to-expire rows.

### Appropriate Query

```sql
SELECT summary, TTL(summary), WRITETIME(summary)
FROM user_events_by_day
WHERE tenant_id = 11111111-1111-4111-8111-111111111111
  AND user_id = 22222222-2222-4222-8222-222222222222
  AND event_day = '2026-11-25'
LIMIT 20;
```

This query supplies the full partition key, reads rows within one bucket, and bounds the result size. It is useful for a debug screen or a narrowly scoped operational task.

### Queries Not to Rely On

```sql
-- There is no full-table lookup by TTL as a default index:
-- SELECT * FROM user_events_by_day
-- WHERE TTL(status) < 300;

-- Missing partition keys cannot be fixed with:
-- SELECT * FROM user_events_by_day
-- WHERE user_id = ?
-- ALLOW FILTERING;
```

If the business regularly needs "fetch all events expiring in the next five minutes", design a **table keyed by expiration time/bucket**, a bounded scan job, or self-expiring TTL policies; never treat `TTL(column)` as an indexed column for cluster-wide queries.

### What Should Operations Measure?

| Factor | What to Observe |
| --- | --- |
| **Partition size** | How many events per tenant/user/day? Are hourly buckets needed? |
| **TTL churn** | How do write and expiration rates generate tombstones? |
| **Read latency** | Do metadata SELECT queries slow down on large partitions? |
| **Tombstone scanning** | Do many deletion markers make `LIMIT` queries expensive? |
| **Consistency** | Do read CL and replication match diagnostic goals? |
| **Paging** | Could a job accidentally load an entire partition into memory? |
| **Repair/compaction** | How safely are expired rows reclaimed? |

A `LIMIT 20` query does not guarantee Cassandra only touches 20 live cells; if many tombstones exist, the read path can still be costly.

## 18. Paging and Reading TTL Multiple Times

When a repository returns `Slice<T>` or a job uses paging state, pages are fetched at **different times**. Therefore:

- `TTL(column)` for the same cell decreases between reads.
- A cell may be alive on an earlier page and expire before the next page is loaded.
- Another writer may change `WRITETIME(column)` between two calls.
- Paging state does not create an immutable transactional snapshot.
- Each daily bucket is a partition with its own query context.

Do not compare:

```text
Record A's TTL at 09:00
directly against
Record B's TTL at 09:10
```

to infer which expires first **without clear clock synchronization and business metadata rules**. Remaining seconds are only meaningful relative to the instant they were observed.

### Must Metadata Be Read Row by Row?

Not necessarily. A single query can select multiple rows within **one partition** and evaluate `TTL(status)`/`WRITETIME(status)` for every returned row. Still, never program a full scan across all tenants/days just to build a dashboard without load limits, checkpoints, paging, and an efficient collection strategy.

In large jobs, manage permissions, concurrency, page size, selected columns, and retries; the driver's **fetch size** does not cap total rows when code iterates through all pages.

## 19. Using Metadata for Security and Compliance

Cassandra TTL can assist **data retention policies**, but distinguish carefully:

- **Values stop appearing in queries** once expired.
- **Tombstones may still need to be retained** for an operational window/mechanism.
- **Physical data is removed from SSTables** via compaction.
- **Backups, snapshots, derived systems, and caches** may still hold copies.

Never promise "data has been permanently erased everywhere" merely because `TTL(column)` returns no value. For privacy-mandated deletion, define system scope, copies, and separate retention policies; dedicated erasure verification workflows may be required.

### Metadata Can Be Sensitive

`WRITETIME(column)` can expose approximate write history or feature usage patterns. Do not expose write timestamps and remaining TTLs in every public API just because CQL makes them available.

A debug/operations API should:

1. Authorize the requester for the tenant and data.
2. Return only necessary metadata.
3. Avoid leaking identifiers or sensitive activity timelines.
4. Log diagnostics sparingly with an appropriate retention policy.
5. Never substitute this data for a controlled audit log.

## 20. Common Errors and Diagnostics

| Symptom | Common Misinterpretation | How to Investigate |
| --- | --- | --- |
| `TTL(status) = null` | "`status` definitely lives forever." | Check whether `status` has a live value; if null, it may be unwritten/expired/deleted. |
| TTL is smaller immediately after INSERT | "TTL was written wrong." | TTL is **remaining seconds**; time has elapsed since the write. |
| `summary` and `status` have different TTLs | "Row metadata is corrupted." | Inspect separate per-cell UPDATEs and their individual TTLs. |
| `WRITETIME(status)` looks far in the past/future | "UI clock bug." | Check for µs vs ms confusion, `USING TIMESTAMP`, backfills, or clock skew. |
| `WRITETIME(status)` is older than latest write in logs | "Cassandra dropped a successful write." | Inspect LWW timestamps, consistency, and competing writers. |
| Cannot read `TTL(event_id)` | "UUID columns don't support TTL." | That column is a **primary key**, not a regular cell supporting TTL. |
| Error reading `WRITETIME(counter)` | "Must cast counter." | Counters have special semantics; metadata selectors don't apply like regular columns. |
| Row still consumes disk after TTL | "TTL isn't working." | Logical expiration differs from SSTable cleanup; check tombstones/compaction/repair. |
| Query filtering rows below a TTL threshold fails | "Missing ALLOW FILTERING." | TTL is a metadata selector, not a key/index for full-table WHERE clauses. |
| Job reading all metadata is very slow | "Need more replicas." | Inspect partition sizes, tombstones, paging, payloads, and concurrency. |
| Different DC shows a different TTL | "Impossible difference." | Inspect clocks, consistency, replica state, and replication progress. |
| Column loses old TTL after `save()` | "Repository preserves TTL automatically." | Check upsert behavior, default TTL, written columns, and Spring Data options. |

### Step-by-Step Debugging Workflow

1. **Verify schema:** table/column names, regular vs primary key, column types.
2. **Identify exact keys:** distinguish partition key and clustering columns; don't look up events by ID alone if unsupported.
3. **Read values alongside metadata:** `SELECT col, TTL(col), WRITETIME(col)` to disambiguate nulls.
4. **Inspect write statements:** `USING TTL`, `USING TIMESTAMP`, default TTL, or single-column updates?
5. **Check multiple writers:** could timestamps/LWW and retries affect the outcome?
6. **Check consistency levels:** which replicas served the read under the configured CL?
7. **Check tombstones:** are expired-but-uncompacted cells adding read overhead?
8. **Check Spring Data mapping:** are metadata aliases/RowMappers using the right types and units?
9. **Check business expectations:** are you trying to use system metadata in place of `expiresAt`/audit logs?

## 21. Integration Testing with Cassandra

Unit tests can verify microsecond-to-`Instant` conversion and `null` handling. To confirm CQL `TTL()`/`WRITETIME()` behave properly, you need **integration tests against your actual Cassandra version**.

### Minimum Test Suite

| Test Case | Expected Outcome |
| --- | --- |
| Write with `USING TTL 3600` | `TTL(summary)` and `TTL(status)` are positive values close to the write-time TTL. |
| Read again after a pause | Remaining TTL decreases over time; do not assert an exact fixed number. |
| Update only `status USING TTL 600` | `status` TTL and WRITETIME can differ from `summary`. |
| Write a cell with no TTL | While live, `TTL(cell)` normally returns `null`. |
| Unpopulated regular column | Value and metadata are null; mapper does not turn null into 0. |
| Wait for a very short TTL to expire in test | Value can logically disappear; do not rely on WRITETIME to trace history. |
| `USING TIMESTAMP` in an isolated test | `WRITETIME(column)` reflects the winning version's timestamp. |
| Write with lower timestamp than existing version | LWW can retain the higher-timestamp value; do not assume send order wins. |
| Read metadata via Java Driver | Aliases resolve cleanly, TTL is `Integer`/null, writetime is `Long`/null. |
| Query missing partition key | Cassandra rejects or fails to support the intended read path. |
| High event volume and TTL churn | Measure paging, tombstones, and latency at scale. |

### Pseudocode Test Example

```java
// Arrange: write summary/status with USING TTL 60 in test keyspace.
// Act: read TTL(summary) right after write.
// Assert:
//   summary != null
//   ttl != null
//   0 < ttl && ttl <= 60
//
// Only assert approximate bounds; execution time may elapse.
```

For tests that "wait for a cell to expire", use short TTLs in an **isolated test environment** with bounded-timeout polling; avoid hardcoded `Thread.sleep(...)` right on the boundary since CI runners can lag.

Isolate CQL tests using `USING TIMESTAMP` away from production data so abnormal timestamps never enter regular write paths.

## 22. Practice Exercises

**Question 1.** You just wrote `summary` with `USING TTL 3600`. Five minutes later, must `TTL(summary)` equal 3600?

**Hint:** No. It returns **remaining** seconds, expected around 3,300 seconds depending on read timing.

**Question 2.** `TTL(status)` returns `null`. Can you conclude `status` never expires?

**Hint:** No. Check whether `status` has a live value. Null may mean no TTL, never written, or already expired/deleted.

**Question 3.** After `UPDATE ... USING TTL 600 SET status = ...`, does `summary`'s TTL automatically reset to 600?

**Hint:** Not if the UPDATE did not write `summary`. Two cells can have different TTLs and WRITETIMEs.

**Question 4.** An API needs to know "who updated `status` last". Is `WRITETIME(status)` enough?

**Hint:** No. Write timestamp does not store actor, operation ID, or full history; you need a dedicated audit record.

**Question 5.** Why shouldn't you call `Instant.ofEpochMilli(row.getLong("status_written_us"))`?

**Hint:** `WRITETIME` returns **microseconds**, not milliseconds. Convert units accurately.

**Question 6.** Can you write `SELECT * FROM ... WHERE TTL(status) < 300` to fetch all soon-to-expire events?

**Hint:** Do not treat TTL as a regular/indexed column for full-table filtering. Model data with expiration buckets/jobs or appropriate TTL policies.

**Question 7.** A cell's TTL has expired yet disk still holds data; can you conclude Cassandra failed to enforce TTL?

**Hint:** No. Logical expiration differs from physical cleanup; tombstones, `gc_grace_seconds`, repair, and compaction remain involved.

**Question 8.** `WRITETIME(status)` is earlier than the last HTTP request time; does that always prove data corruption?

**Hint:** No. Write timestamp may be client-supplied, skewed, or from an LWW-winning version.

**Question 9.** If `status` must remain live for exactly 7 days from a mutable business milestone, is `TTL(status)` alone enough to implement the policy?

**Hint:** Not necessarily. You need a clear contract for the start point, TTL calculation, update handling, clock skew, and observability of business `expiresAt`.

**Question 10.** A query returns `TTL(status) AS ttl_seconds`. What risk arises if a Java mapper calls `getInt("ttl_seconds")` without checking `isNull`?

**Hint:** Null metadata can easily be mistaken for primitive `0`. Use `Integer` and `row.isNull(...)` to preserve missingness.

## Summary

In Apache Cassandra, **`TTL(column)`** returns the **remaining seconds** of an expiring value, whereas **`WRITETIME(column)`** returns the **write timestamp in microseconds** of the observed value version. This is **per-cell** metadata, not a row-wide TTL or global change history. Two columns in the same row can have different TTLs/WRITETIMEs, especially after single-column UPDATEs.

When reading metadata from Spring Data Cassandra, target **proper regular columns**, provide **complete CQL keys**, use clear aliases, and handle `null` carefully via `CqlTemplate`/RowMapper or `CqlSession`. Never use `WRITETIME` to prove business ordering or actors; never use `TTL` to claim data has been physically erased. True data lifecycle control requires combining **TTL policies, tombstones, repair/compaction, consistency, paging, and query-driven table design**.
