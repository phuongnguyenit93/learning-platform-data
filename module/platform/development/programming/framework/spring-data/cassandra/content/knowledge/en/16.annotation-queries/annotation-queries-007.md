# USING TTL and USING TIMESTAMP in Write Statements

In **Apache Cassandra**, a CQL write statement can carry two very different time directives: **`USING TTL`** specifies how long a written value remains alive, while **`USING TIMESTAMP`** supplies the *write timestamp* used to resolve competing write versions. When accessing Cassandra with **Spring Data Cassandra**, you can declare CQL directly in repository **`@Query`** annotations and bind both values from Java.

This lesson belongs to the **@Query Queries** chapter of the **SPRING_DATA_CASSANDRA** module. Beyond syntax and hands-on examples, it explains why TTL is not event time, why write timestamp is not a CQL `timestamp` column, how to use `@Modifying`, and how upserts, tombstones, consistency, retries, and testing behave on a distributed data store.

## 1. Two Time Mechanisms: Similar Names, Different Purposes

| Aspect | `USING TTL` | `USING TIMESTAMP` |
| --- | --- | --- |
| Meaning | Time-to-live for the written cell values | Write timestamp used for write conflict resolution |
| Unit | **Seconds** | **Microseconds** since Unix epoch |
| Example | `USING TTL 86400` | `USING TIMESTAMP 1795593600000000` |
| Primary effect | Written values can expire and become tombstones | Writes with newer/older timestamps win/lose on conflicts |
| Is it event time? | No | No; unless the app intentionally aligns them, with known risks |
| Automatically partitions by time? | No | No |
| Can both be used together? | Yes, on compatible `INSERT`/`UPDATE` statements | Yes, on compatible `INSERT`/`UPDATE` statements |

Suppose an event arrives at 10:00 and must be retained for 24 hours. `TTL = 86400` expresses how long it stays alive starting from when the write is applied. If another writer updates concurrently, `TIMESTAMP` decides which cell version takes precedence. The two mechanisms do not replace each other.

**Common pitfall:** sending an older `TIMESTAMP` does not turn `TTL 86400` into "expire 24 hours after that old event timestamp." When retention is measured from event time, the application must calculate the remaining lifetime itself and check expiration policy.

## 2. Schema Design Aligned with the Query

Suppose an application tracks per-tenant events by day, writes statuses with a TTL, and reads history within a single partition.

~~~sql
CREATE KEYSPACE IF NOT EXISTS activity_ks
WITH replication = {
    'class': 'NetworkTopologyStrategy',
    'dc1': 3
};

CREATE TABLE IF NOT EXISTS activity_ks.events_by_tenant_day (
    tenant_id   uuid,
    event_day   date,
    occurred_at timestamp,
    event_id    uuid,
    event_type  text,
    status      text,
    details     text,
    PRIMARY KEY ((tenant_id, event_day), occurred_at, event_id)
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id DESC);
~~~

Here:

- **Partition key** is `(tenant_id, event_day)`: events for the same tenant and day share a partition.
- **Clustering columns** are `occurred_at` and `event_id`: uniquely identify rows and support chronological reads within a day.
- `status` and `details` are regular columns; they can be updated via `UPDATE` without changing the primary key.
- `occurred_at timestamp` stores the **event timestamp**; this value is **distinct from** the write timestamp passed via `USING TIMESTAMP`.

Datacenter name `dc1` and replication factor 3 are illustrative; real clusters need replica, datacenter, and consistency settings matched to topology. In production, manage schemas via migrations rather than letting app instances recreate tables.

Read query for one tenant/day:

~~~sql
SELECT occurred_at, event_id, event_type, status, details
FROM activity_ks.events_by_tenant_day
WHERE tenant_id = ? AND event_day = ?
LIMIT 50;
~~~

The `?` markers are CQL bind placeholders. Daily reads depend on the partition key; TTL and write timestamp choices **do not reduce the number of partitions queried** when an API searches across multiple days.

## 3. `USING TTL` Syntax with `INSERT`

Suppose an event should expire automatically after **one day**:

~~~sql
INSERT INTO activity_ks.events_by_tenant_day (
    tenant_id, event_day, occurred_at, event_id,
    event_type, status, details
) VALUES (?, ?, ?, ?, ?, ?, ?)
USING TTL 86400;
~~~

`86400` is in **seconds**, not milliseconds and not an absolute timestamp. TTL applies to the cell values written by this statement under Cassandra semantics; once expired, Cassandra treats them as no longer live. Disk space in SSTables is usually **not reclaimed immediately**: cleanup depends on tombstones, compaction, and replica state.

You can use a bind marker:

~~~sql
INSERT INTO activity_ks.events_by_tenant_day (
    tenant_id, event_day, occurred_at, event_id,
    event_type, status, details
) VALUES (?, ?, ?, ?, ?, ?, ?)
USING TTL ?;
~~~

This lets the application pass controlled lifetimes without concatenating TTL values into CQL strings. **Validate TTL in the service layer**: reject negative numbers or lifetimes exceeding business retention policies, and never let clients store data indefinitely when retention limits apply.

### TTL Belongs to the Written Values, Not the "Partition Day"

A partition holds many rows, and each row can hold cells with **different TTLs**. A newer event on the same day can remain alive after an older event in the same partition has expired.

**Time bucketing** via `event_day` bounds partition growth over time; **TTL** expires individual values. The two work together, yet are not identical. TTL does not drop whole buckets on a schedule, and time buckets do not automatically attach TTLs to rows.

## 4. `USING TTL` Syntax with `UPDATE`

To update only `status` and expire the new value after one hour:

~~~sql
UPDATE activity_ks.events_by_tenant_day
USING TTL 3600
SET status = 'PROCESSED'
WHERE tenant_id = ?
  AND event_day = ?
  AND occurred_at = ?
  AND event_id = ?;
~~~

**Clause order matters:** in `UPDATE`, `USING` comes **before `SET`**; in `INSERT`, `USING` comes **after `VALUES`**.

Key behavior to understand:

- The update's TTL applies to the **cells written in that statement**, here `status`.
- Columns not included in `SET`, such as `details`, do not automatically have their TTL extended.
- Rewriting a cell updates its write timestamp and TTL according to Cassandra's rules.
- A normal `UPDATE` behaves as an **upsert**: it does not verify that the row already existed. If the key does not exist, Cassandra creates the specified cells at that key.

Never call `repository.save(entity)` assuming Spring Data only updates one modified field like JPA dirty checking. When TTL should apply strictly to `status`, an explicit CQL statement with `SET status = ...` makes the scope unambiguous.

### Do Not Attach TTL to `DELETE`

`DELETE` removes data rather than writing values with a lifetime. CQL allows specifying a write timestamp on a delete statement:

~~~sql
DELETE FROM activity_ks.events_by_tenant_day
USING TIMESTAMP ?
WHERE tenant_id = ?
  AND event_day = ?
  AND occurred_at = ?
  AND event_id = ?;
~~~

However, **`USING TTL` is not an option on `DELETE`**. To expire data automatically, set TTL when writing the data rather than waiting until deletion.

## 5. `USING TIMESTAMP`: Cell Write Timestamp, Not Event Time

Cassandra uses **write timestamps** to resolve concurrent writes to the same cell. Under standard conflict resolution, the higher timestamp wins; ties follow specific tie-breaking rules, so never intentionally generate identical timestamps for conflicting values.

Example CQL:

~~~sql
INSERT INTO activity_ks.events_by_tenant_day (
    tenant_id, event_day, occurred_at, event_id,
    event_type, status
) VALUES (?, ?, ?, ?, ?, ?)
USING TIMESTAMP 1795593600000000;
~~~

`1795593600000000` is simply an **example number of microseconds since the Unix epoch**, not a TTL or the row's event time. If `USING TIMESTAMP` is omitted, Cassandra/the driver assigns write timestamps automatically per configuration and version.

Comparing the time concepts:

| Data Item | Type / Example | Role |
| --- | --- | --- |
| `occurred_at` in primary key | CQL `timestamp`; Java `Instant` | Records event time and orders rows in clustering order |
| `USING TIMESTAMP` | CQL `bigint` integer in **microseconds** | Orders competing cell writes for conflict resolution |
| `USING TTL` | CQL integer in **seconds** | Expires written cell values |

Do not confuse CQL `timestamp` (typically millisecond precision in driver/time types) with **microsecond write timestamps**. Passing `System.currentTimeMillis()` directly to `USING TIMESTAMP` yields a number roughly **1,000 times smaller** than the current microsecond epoch: your writes can silently lose to normal writes.

## 6. Using TTL and TIMESTAMP Together

Cassandra supports combining both options on a compatible `INSERT`:

~~~sql
INSERT INTO activity_ks.events_by_tenant_day (
    tenant_id, event_day, occurred_at, event_id,
    event_type, status, details
) VALUES (?, ?, ?, ?, ?, ?, ?)
USING TTL ? AND TIMESTAMP ?;
~~~

And on `UPDATE`:

~~~sql
UPDATE activity_ks.events_by_tenant_day
USING TTL ? AND TIMESTAMP ?
SET status = ?
WHERE tenant_id = ?
  AND event_day = ?
  AND occurred_at = ?
  AND event_id = ?;
~~~

Both `USING` arguments play **independent roles**. TTL governs lifetime; timestamp governs version ordering. A write carrying an older timestamp than an already stored cell can **fail to replace** the current value, even if it supplies a longer TTL. Never assume "calling `UPDATE` with a new TTL guarantees extending the data."

**Example when occurrence time and processing time differ:**

```text
Actual event occurrence:   2026-11-24 23:58 UTC
System receives & writes:  2026-11-25 00:06 UTC
Target retention:          7 days from occurrence time
Write timestamp:           value used for write conflict resolution
TTL to compute:            remaining seconds until retention deadline
```

Do not apply a flat 7-day TTL from ingestion time if policy requires expiration measured from event time. Conversely, do not blindly use event time as the write timestamp either; late-arriving records would carry lower timestamps and lose to already stored updates.

## 7. `@Query` and `@Modifying` in Spring Data Cassandra

The `@Query` annotation lets you declare CQL in a repository. For **data-modifying** statements such as `INSERT`, `UPDATE`, or `DELETE`, also annotate with **`@Modifying`** per your Spring Data Cassandra version's API so the repository executes it as a write operation rather than an entity-mapping query.

Repository example executing an **INSERT with TTL and write timestamp**:

~~~java
import java.time.Instant;
import java.time.LocalDate;
import java.util.UUID;

import org.springframework.data.cassandra.repository.CassandraRepository;
import org.springframework.data.cassandra.repository.Modifying;
import org.springframework.data.cassandra.repository.Query;

public interface EventRepository
        extends CassandraRepository<EventRow, EventKey> {

    @Modifying
    @Query("""
        INSERT INTO events_by_tenant_day
          (tenant_id, event_day, occurred_at, event_id,
           event_type, status, details)
        VALUES (?0, ?1, ?2, ?3, ?4, ?5, ?6)
        USING TTL ?7 AND TIMESTAMP ?8
        """)
    void insertWithExpiry(
        UUID tenantId,
        LocalDate eventDay,
        Instant occurredAt,
        UUID eventId,
        String eventType,
        String status,
        String details,
        int ttlSeconds,
        long writeTimestampMicros
    );
}
~~~

**Important points to read carefully:**

1. `?0` through `?6` bind to the listed columns in order.
2. `?7` is the TTL in seconds, using Java `int`.
3. `?8` is the write timestamp in microseconds, using Java `long`.
4. `occurredAt` is an `Instant` for the **CQL `timestamp` column**; it is never automatically reused as the write timestamp.
5. `@Modifying` does not make `INSERT` conditional. On duplicate primary keys, Cassandra performs a standard upsert.

This example uses **Java text blocks**, requiring Java 15+. On older Java versions, concatenate string literals; if using a different Spring Data Cassandra version, verify `@Modifying` package/support and binding semantics.

### Corresponding Entity and Primary Key

An abbreviated mapping showing the repository ID type:

~~~java
@PrimaryKeyClass
public class EventKey implements Serializable {

    @PrimaryKeyColumn(name = "tenant_id", ordinal = 0,
                      type = PrimaryKeyType.PARTITIONED)
    private UUID tenantId;

    @PrimaryKeyColumn(name = "event_day", ordinal = 1,
                      type = PrimaryKeyType.PARTITIONED)
    private LocalDate eventDay;

    @PrimaryKeyColumn(name = "occurred_at", ordinal = 2,
                      type = PrimaryKeyType.CLUSTERED,
                      ordering = Ordering.DESCENDING)
    private Instant occurredAt;

    @PrimaryKeyColumn(name = "event_id", ordinal = 3,
                      type = PrimaryKeyType.CLUSTERED,
                      ordering = Ordering.DESCENDING)
    private UUID eventId;

    // Appropriate constructor, getters/setters, equals/hashCode.
}

@Table("events_by_tenant_day")
public class EventRow {
    @PrimaryKey
    private EventKey key;

    @Column("event_type")
    private String eventType;

    @Column("status")
    private String status;

    @Column("details")
    private String details;
}
~~~

To compile, add imports for `Serializable`, mapping annotations, `Ordering`, `PrimaryKeyType`, constructors, and accessors for your version. The example also assumes a **default keyspace `activity_ks`** is configured, or that the table name is qualified in `@Query`.

Writing CQL directly in the repository gives explicit control over **TTL/timestamp and column lists**, instead of assuming `repository.save(entity)` automatically supplies the TTL or timestamp required by business logic.

## 8. `@Query` `UPDATE` Writing Only One Column

When updating only `status` (without attaching TTL to `details`), write an explicit statement:

~~~java
public interface EventRepository
        extends CassandraRepository<EventRow, EventKey> {

    @Modifying
    @Query("""
        UPDATE events_by_tenant_day
        USING TTL ?0 AND TIMESTAMP ?1
        SET status = ?2
        WHERE tenant_id = ?3
          AND event_day = ?4
          AND occurred_at = ?5
          AND event_id = ?6
        """)
    void updateStatusWithExpiry(
        int ttlSeconds,
        long writeTimestampMicros,
        String status,
        UUID tenantId,
        LocalDate eventDay,
        Instant occurredAt,
        UUID eventId
    );
}
~~~

The two interface declarations in sections 7 and 8 are **illustrative method snippets**; in an actual project, place both methods inside the **same `EventRepository`**, not two identically named Java interfaces.

With the full primary key, the `UPDATE` targets a single row unambiguously. Providing only `tenant_id` without `event_day` or clustering columns is invalid or behaves differently than intended. Never use `ALLOW FILTERING` to rescue a malformed write key: writes must strictly obey CQL key rules.

### When Omitting `TIMESTAMP`

If the use case only needs TTL, use the simpler CQL form:

~~~java
@Modifying
@Query("""
    UPDATE events_by_tenant_day
    USING TTL ?0
    SET status = ?1
    WHERE tenant_id = ?2 AND event_day = ?3
      AND occurred_at = ?4 AND event_id = ?5
    """)
void updateStatusWithTtl(
    int ttlSeconds,
    String status,
    UUID tenantId,
    LocalDate eventDay,
    Instant occurredAt,
    UUID eventId
);
~~~

**This is usually easier to operate** when there is no special requirement for client-assigned timestamps. Letting the driver/Cassandra manage write timestamps consistently reduces the risk of clock skew across app nodes stamping writes far into the future.

## 9. Converting `Instant` to Microseconds Explicitly

Java's `Instant` stores **Unix epoch seconds and nanoseconds**. `USING TIMESTAMP` requires **microseconds**. When the application truly must assign write timestamps, convert with overflow checks:

~~~java
import java.time.Instant;

public final class WriteTimestamps {
    private WriteTimestamps() {}

    public static long toEpochMicros(Instant instant) {
        return Math.addExact(
            Math.multiplyExact(instant.getEpochSecond(), 1_000_000L),
            instant.getNano() / 1_000L
        );
    }
}
~~~

Example:

~~~java
Instant timestampForWrite = Instant.now();
long writeTimestampMicros =
        WriteTimestamps.toEpochMicros(timestampForWrite);

// Use this only if business logic explicitly requires client-assigned write timestamps.
repository.updateStatusWithExpiry(
    3600,
    writeTimestampMicros,
    "PROCESSED",
    tenantId,
    eventDay,
    occurredAt,
    eventId
);
~~~

**Do not assign timestamps mechanically on every operation.** Clocks across app instances can drift. If one writer accidentally writes a timestamp far in the future, subsequent normal writes can lose to that stale value for a long time. Time synchronization, retry policies, and timestamp selection rules must be clearly defined whenever the app takes control of write timestamps.

## 10. Event-Time Retention and Late-Arriving Data

Suppose the business contract is **retain events for 30 days from occurrence time**, not 30 days from worker ingestion time. If an event arrives two days late, its TTL must reflect the **remaining time**.

Example service helper computing TTL at second resolution:

~~~java
import java.time.Duration;
import java.time.Instant;
import java.time.temporal.ChronoUnit;

public final class Retention {

    public static int remainingTtlSeconds(
            Instant occurredAt, Instant now) {

        Instant expiresAt = occurredAt.plus(30, ChronoUnit.DAYS);
        long seconds = Duration.between(now, expiresAt).getSeconds();

        if (seconds <= 0) {
            throw new IllegalArgumentException(
                "Event has exceeded its retention period");
        }
        if (seconds > Integer.MAX_VALUE) {
            throw new IllegalArgumentException("TTL exceeds maximum limit");
        }
        return Math.toIntExact(seconds);
    }
}
~~~

In production, check your Cassandra version's maximum allowed TTL and **rounding rules** for sub-second remainders. Clock skew between app nodes and the cluster can also cause small differences; if exact expiration cutoffs are critical, add application-side filtering rather than relying solely on TTL.

If an event is already past retention upon arrival, you can **skip writing**, route it to a dead-letter/archive queue, or store it in cold storage per policy. Never convert a negative TTL into a positive value, and never allow expired historical events to live on indefinitely just because they were replayed.

### Why Not Use Event Time as the Write Timestamp?

A late-arriving event may have an `occurred_at` earlier than when another service already updated the same cell. Using event time as `USING TIMESTAMP` would cause the late write to **lose** under last-write-wins even though it is the latest system action.

**Event time**, **processing time**, **retention deadline**, and **write timestamp** are four separate concepts; combine them only with an explicit design for ordering and conflict resolution.

## 11. Inspecting TTL and Write Timestamp After Writing

Cassandra provides built-in functions to inspect simple columns:

~~~sql
SELECT
    status,
    TTL(status),
    WRITETIME(status)
FROM activity_ks.events_by_tenant_day
WHERE tenant_id = ?
  AND event_day = ?
  AND occurred_at = ?
  AND event_id = ?;
~~~

Meaning:

- `TTL(status)` returns remaining seconds for `status` if a TTL is set; when no TTL applies, it returns `null`.
- `WRITETIME(status)` returns the write timestamp of the `status` cell in microseconds.
- These functions do not summarize an entire entity; columns written at different times can carry different TTLs and write timestamps.

A verification sequence:

1. Write an event with a short TTL **only in a test environment**, e.g., 120 seconds.
2. Read `TTL(status)` right after writing; expect close to 120 and decreasing over time.
3. Read `WRITETIME(status)`, verifying microsecond scale and matching the requested value when `USING TIMESTAMP` was supplied.
4. Update **only `status`** with a different TTL and compare against `TTL(details)` to see independent column lifetimes.
5. Execute a test write with an older write timestamp than the existing cell to observe conflict resolution.
6. Verify rows disappear from reads once TTL expires, keeping in mind disk space reclamation waits for compaction.

When calling system functions via Java Driver or `CqlTemplate`, do not confuse a cell's `WRITETIME` with the `occurred_at` column. `TTL()` and `WRITETIME()` have limitations on collections/UDTs and primary key columns; the example intentionally uses scalar column `status text`.

## 12. Table Default TTL vs. Per-Statement TTL

Cassandra also offers a table option **`default_time_to_live`**. Example:

~~~sql
ALTER TABLE activity_ks.events_by_tenant_day
WITH default_time_to_live = 604800;
~~~

This illustrates a **7-day** default policy for eligible writes; never apply it casually to a production table. Changing the option affects future writes, **not the TTL of existing rows**.

Comparison:

| Mechanism | Configured By | Scope |
| --- | --- | --- |
| `default_time_to_live` | Table schema | Default TTL policy for eligible writes |
| `USING TTL ...` | `INSERT`/`UPDATE` statement | Explicit TTL for values written by that statement |
| No TTL specified | Write statement / defaults | No expiration, unless table default specifies otherwise |

When writing critical records, never assume "omitting TTL" means "lives forever": **a table default TTL** might be active. Passing TTL `0` to clear or override a table default has version-specific rules and constraints; verify behavior before relying on it.

Likewise, never pick huge TTLs solely to avoid tombstones. TTLs, compaction, and data retention are operational trade-offs that must be measured under real workloads.

## 13. Retries, Consistency, and Timestamps in Distributed Systems

Suppose one client writes `status='READY'` with timestamp T1 and another writes `status='PROCESSED'` with timestamp T2. Cassandra compares cell versions by their write timestamps—not by the order the application fired HTTP requests or received responses.

~~~text
Writer A: status=READY,     write timestamp=T1
Writer B: status=PROCESSED, write timestamp=T2

If T2 > T1: PROCESSED wins by write timestamp.
If T2 < T1: Writer B's write may not replace the current value.
If T2 = T1: tie-break rules apply; avoid intentionally creating conflicts.
~~~

**Consistency level** dictates how many replicas must acknowledge a read or write; it does not turn write timestamps into global transaction ordering. With replication factor 3 in one datacenter, `LOCAL_QUORUM` requires responses from a local majority (2 of 3), while correctness still depends on workload, failures, and write timestamp selection.

**A timeout does not prove the write never happened.** The request may have reached replicas before the client timed out. Retries must account for:

- Keeping the **primary key stable**, rather than generating a new `event_id` on each retry of the same event.
- Applying consistent timestamp rules if assigning client timestamps for idempotency—while avoiding accidentally writing two different values with the exact same timestamp.
- Re-writing with TTL at different moments shifts expiration deadlines; test replay and retry cases.
- Preventing an excessively high timestamp from "locking out" valid future updates.
- When conditional writes/LWTs are required, verify compatibility between client-supplied timestamps, conditional statements, and your Cassandra version rather than mixing them blindly.

**`@Query` and `@Modifying` do not provide multi-table ACID transactions.** Updating multiple denormalized read tables still requires explicit synchronization, retries, and reconciliation.

## 14. Choosing the Right Tool in Spring Data Cassandra

| Need | Usually Suitable Choice | Reason |
| --- | --- | --- |
| Save entity without custom TTL/timestamp | `CassandraRepository.save(...)` | Simple, reuses entity mapping |
| Write a single column with per-request TTL | `@Modifying` + explicit `@Query` `UPDATE` | Controls which column gets TTL and binds parameters cleanly |
| `INSERT` with explicit TTL and timestamp | `@Modifying` + explicit `@Query` `INSERT` | Clear `USING` clause and parameter types |
| Write multiple entity fields with options | `CassandraTemplate` with version-supported write options | Combines entity mapping with write option control |
| Specialized CQL or fine-grained parameter codecs | `CqlTemplate` or Java Driver `CqlSession` | Full control over binding, consistency, timeout, and timestamp |
| Reactive stack | `ReactiveCassandraRepository` / `ReactiveCassandraTemplate` | Same CQL semantics, reactive execution model |

When using `@Query` in repositories, ensure statements are parameterized and inputs validated. Table and column names cannot be replaced arbitrarily by bind markers; only **values** are bound.

Some Spring Data Cassandra versions offer dedicated APIs/annotations for TTL or write timestamps on entity writes. Even so, they **do not replace** understanding the underlying CQL when business rules require single-column updates or custom timestamp logic.

## 15. Common Pitfalls

| Pitfall | Consequence | Resolution |
| --- | --- | --- |
| Passing TTL in milliseconds | Lifetime is ~1,000x longer than intended | CQL TTL is always in **seconds** |
| Passing `System.currentTimeMillis()` as write timestamp | Timestamp is ~1,000x smaller than current micros | Convert explicitly to **microseconds** |
| Assuming `USING TIMESTAMP` populates `occurred_at` | Event time and write timestamp serve different roles | Bind the event-time column separately |
| Using a flat 7-day TTL for late events under event-time retention | Data stays alive past the retention contract | Compute remaining TTL until deadline |
| Trying `USING TTL` on `DELETE` | Invalid purpose and CQL syntax | Apply TTL on `INSERT`/`UPDATE`; `DELETE` accepts `USING TIMESTAMP` |
| Assuming TTL applies to the whole partition | One partition can contain cells with varying TTLs | Scope writes carefully and inspect `TTL(column)` |
| Thinking higher `TIMESTAMP` is always better | Future timestamps block valid subsequent writes | Assign timestamps strategically and sync clocks |
| Treating `@Modifying` as a transaction | Multi-writes and read-before-write still race | Handle consistency, LWTs where needed, and reconciliation |
| Assuming a timeout means the write failed | Retries may cause duplicate writes | Use stable keys and design for idempotency |
| Changing TTL in `UPDATE` expecting all columns to refresh | Unwritten columns keep their old TTL | Explicitly update every column needing extension |
| Expecting disk usage to drop immediately on TTL expiry | Tombstones and compaction take time | Monitor disk, tombstones, and compaction |
| Using `@Query` without a partition key | Violates Cassandra data model | Write by full key and design tables around queries |

## 16. End-to-End Testing Workflow

Using a test cluster and matching Spring Data Cassandra version:

1. **Create schema:** set up the keyspace and table from section 2, check replicas/datacenter, and never run destructive DDL on production data.
2. **Write via repository:** call `insertWithExpiry(...)` with a fixed `event_id`, a 120-second TTL, and a valid microsecond timestamp.
3. **Verify via CQL:** read `status` along with `TTL(status)` and `WRITETIME(status)`.
4. **Partial update:** call `updateStatusWithExpiry(...)` with a different TTL and newer timestamp; verify `status` changes while `details` is untouched.
5. **Test older write timestamp:** intentionally send a lower timestamp in test to observe conflict resolution.
6. **Verify expiration:** confirm live queries no longer return the expired value after TTL elapses, without expecting immediate disk reclamation.
7. **Test time boundaries:** simulate late events near UTC midnight; verify `event_day` targets the intended partition and TTL matches the retention deadline.
8. **Test retries:** replay with the same key and write metadata per idempotency policy; test timestamp ties and timeout scenarios.
9. **Test pagination:** query multiple rows within a partition using paging state, keeping in mind TTL and timestamps do not fix oversized partitions.

### Self-Check Questions

**Question 1.** Does `USING TTL 300` mean 300 milliseconds or 300 seconds?

**Answer:** 300 **seconds**. TTL is a duration of validity, not an absolute timestamp.

**Question 2.** Does `USING TIMESTAMP 1795593600000000` automatically store that value in the `occurred_at` column?

**Answer:** No. That is the write timestamp used for conflict resolution. `occurred_at` must be bound separately.

**Question 3.** In `UPDATE ... USING TTL 3600 SET status = 'READY' ...`, does `details` also get its TTL extended?

**Answer:** Not by default. TTL applies to the cell values written by that statement, here `status`.

**Question 4.** Why should replaying late events not default to using `occurred_at` as `USING TIMESTAMP`?

**Answer:** Because an older timestamp can lose to an already stored update, regardless of when the replay runs. Event time and write timestamp serve different purposes.

**Question 5.** What annotations and binding details matter when using `@Query` for `INSERT`/`UPDATE`?

**Answer:** Use `@Modifying` per your Spring Data Cassandra version, bind every value to its exact marker, ensure TTL is in seconds and timestamp in microseconds, and supply full key conditions in CQL.

**Question 6.** How can you inspect the actual TTL of the `status` column?

**Answer:** Query `TTL(status)` for remaining seconds and `WRITETIME(status)` for the cell's write timestamp on test data with matching schema and version.

---

**Key Takeaway:** **`USING TTL`** sets the lifetime of **written values** in **seconds**; **`USING TIMESTAMP`** sets the write timestamp for write conflict resolution in **microseconds**. In Spring Data Cassandra, combining `@Modifying` and `@Query` lets you express explicit `INSERT`/`UPDATE` CQL, while you must still normalize parameter units, separate event time from write time, manage retries and consistency, bound partition sizes, and verify behavior with `TTL()`/`WRITETIME()` before deploying.
