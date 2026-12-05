# Counter Table Design and Column Type Restrictions

In **Apache Cassandra**, the `counter` type is not a regular `bigint` numeric column. It is a **specialized column type** supporting value accumulation via addition/subtraction on distributed data. When building features such as course views, clicks, or total event counts, Cassandra counters can reduce the need to read the current value before writing the new number.

However, this column type comes with strict constraints on **table structure**, **CQL syntax**, **write patterns**, and **correctness under failures**. The most common restrictions are:

- A `counter` column **cannot be part of the primary key**.
- In a table containing a `counter`, **every non-primary-key column must be a counter**; you cannot add regular `text`, `timestamp`, `int`, or `boolean` columns to the same table.
- Counters can only be modified using `UPDATE ... SET value = value + n` or `value = value - n`. Do not use `INSERT` to initialize a counter, nor `SET value = 100`.
- Counters **do not support TTL/expiration** and do not allow specifying `USING TIMESTAMP` in counter updates.
- Counter updates are **not idempotent**: if a client times out and resends the increment, the value can be incremented again.
- Deleting a counter has an important restriction: **do not delete and then continue incrementing the same counter key**, because Cassandra does not guarantee correct behavior for that sequence.

This lesson belongs to the **Counters** chapter of the **SPRING_DATA_CASSANDRA** module. The content connects with entity mapping, repositories, `CassandraTemplate`, `CqlTemplate`, CQL, partition keys, consistency, paging, and performance control in Apache Cassandra. The direct focus is **counter table design and column type restrictions**, not merely increment syntax.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish `counter` from `bigint` even though both are read in Java as 64-bit integers.
2. Design a counter table with a **partition key**, **clustering columns**, and **all non-key columns as counters**.
3. Identify invalid DDL examples caused by mixing counters with regular columns.
4. Write `UPDATE` increments, decrements, and `SELECT` reads for counters using CQL with bound parameters.
5. Explain why `INSERT`, `USING TTL`, `USING TIMESTAMP`, indexes on counters, and absolute value assignments are disallowed.
6. Decide when to separate a **metadata table** and a **counter table** with two distinct query paths.
7. Distinguish a missing counter row from a counter that has been updated and currently holds value 0.
8. Handle deleted counters and reset using a **new epoch/bucket** instead of relying on DELETE followed by increment.
9. Understand risks of **timeouts, non-idempotent retries, duplicate event writes, and non-exact figures**.
10. Implement a counter DAO using Java Driver 4.x and choose suitable Spring Data Cassandra APIs.
11. Identify hot counters and design sharding/bucketing when a key receives heavy updates.
12. Test CQL/schema and counting behavior in a real Cassandra instance before deployment.

## 2. What Problem Do Counters Solve?

Suppose a learning platform wants to track total course views and completions.

If `views bigint` is stored in a regular table, a naive implementation would be:

```text
Writer A: read views = 100
Writer B: read views = 100
Writer A: write views = 101
Writer B: write views = 101

Result:
  Two views, yet only 101 appears instead of 102.
```

This is a **lost update** bug caused by an uncoordinated read-compute-write cycle. With Cassandra counters, the application can send directly:

```sql
UPDATE learning.course_metrics_by_day
SET views = views + 1
WHERE tenant_id = ?
  AND course_id = ?
  AND day_bucket = ?;
```

Cassandra processes the counter increment using counter-specific semantics, without requiring the application to read the current value before each update.

However, a counter is not a tool that guarantees "each business event is counted exactly once". If a service receives the same event again or retries after a timeout, Cassandra cannot automatically tell that two `+1` operations belong to the same view.

### 2.1. What Kind of Metrics Are Counters Suitable For?

Examples to consider:

- Views of a page/course.
- User clicks on an action.
- Occurrences of a specific event type.
- Operational metrics that do not require exactly-once.
- Additive/subtractive statistics where retry drift is acceptable or reconcilable.

Examples where **you should not choose counters just because you need a number**:

- Account balances.
- Inventory requiring an exact non-negative constraint.
- Remaining seats where quota must never be exceeded.
- One-time payments, invoices, or billing.
- Data with strict exactly-once audit requirements that cannot tolerate double-counting.

If correctness matters more than increment speed, you need an **event ledger, business conditions/versioning, LWT on another table, or a suitable transactional system**.

## 3. How Does counter Differ from bigint?

Cassandra has both `bigint` and `counter`. Both represent **64-bit signed integers**, but their operations and storage behavior differ.

| Criterion | `bigint` | `counter` |
| --- | --- | --- |
| Value type | 64-bit signed integer | 64-bit signed counter |
| Allowed in primary key | Yes, depending on schema | **No** |
| Writing an absolute value | `SET value = 100` or `INSERT` | **No** |
| Direct increment/decrement | No counter-style `value = value + n` | **Yes**, the primary update method |
| Mixing with regular `text`/`timestamp` | Yes | **No**, if both are non-key columns |
| TTL | Supported on regular data | **Not supported** |
| Custom write timestamp | Allowed per regular CQL | **Cannot use** `USING TIMESTAMP` |
| Retry update | Setting the same value is often easier to make idempotent | **Not idempotent** |
| Reading in Java | `long`/`Long` | `long`/`Long`, but write semantics differ |
| Index on value | Depends on engine/index/version | Indexing counter columns is not supported |

Notable point: **Java `Long` alone does not specify the Cassandra column type**. If an entity declares `Long views` without specifying the schema, Spring Data may default to `bigint` when generating DDL; verify the exact created column type.

### 3.1. 64-bit Limits

Counters have the range of a 64-bit signed integer. In representation, this matches Java `long`:

```text
-9_223_372_036_854_775_808  to
+9_223_372_036_854_775_807
```

Do not use counters as an arbitrary-precision integer (`varint`) or a financial decimal type. For totals summed across many shards, Java also needs to guard against overflow when summing large values.

### 3.2. Non-Existent Counter vs Value 0

A counter that has never been incremented or decremented has no existing data cell. The first update behaves like adding/subtracting from **0**.

When `SELECT` reads a key that has never been updated, no row may be returned. The application must distinguish:

- **No row found:** no counter has been written for that key yet.
- **Row exists with value 0:** the counter exists, and the net delta is currently 0 (for example, after `+1` and `-1`).
- **Row exists with negative value:** decrements exceeded increments in the recorded data.

Do not assume by default that a repository must return an entity with value 0 when the row does not exist.

## 4. Designing a Compliant Counter Table

Example: tracking course views and completions **by day**. Assume keyspace `learning` already exists.

```sql
CREATE TABLE IF NOT EXISTS learning.course_metrics_by_day (
    tenant_id uuid,
    course_id uuid,
    day_bucket date,
    views counter,
    completions counter,
    shares counter,
    PRIMARY KEY ((tenant_id, course_id), day_bucket)
);
```

Breakdown:

| Column | CQL Type | Role |
| --- | --- | --- |
| `tenant_id` | `uuid` | Partition key component 1 |
| `course_id` | `uuid` | Partition key component 2 |
| `day_bucket` | `date` | Clustering column, one row per day |
| `views` | `counter` | View count |
| `completions` | `counter` | Completion count |
| `shares` | `counter` | Share count |

**All non-primary-key columns are `counter`.** This is the fundamental rule for valid CQL DDL.

The table's read path is:

```sql
SELECT day_bucket, views, completions, shares
FROM learning.course_metrics_by_day
WHERE tenant_id = ? AND course_id = ?;
```

The values `tenant_id` and `course_id` identify a partition. Different days are clustering rows inside that partition.

### 4.1. Writing a Day's Counter

```sql
UPDATE learning.course_metrics_by_day
SET views = views + 1
WHERE tenant_id = ?
  AND course_id = ?
  AND day_bucket = ?;
```

If that key has no row yet, the first counter update creates the corresponding counter state.

Multiple counters can be updated in a single statement:

```sql
UPDATE learning.course_metrics_by_day
SET views = views + 1,
    shares = shares + 1
WHERE tenant_id = ?
  AND course_id = ?
  AND day_bucket = ?;
```

You must still ensure both increments result from the same business event, and not accidentally increment two metrics if the event only represents a single view.

### 4.2. Decrementing a Counter

```sql
UPDATE learning.course_metrics_by_day
SET views = views - 1
WHERE tenant_id = ?
  AND course_id = ?
  AND day_bucket = ?;
```

Decrementing can serve acceptable compensating events, but **counters do not prevent values from going negative**. If the requirement is "never negative", reading before decrementing is insufficient under concurrent writers.

### 4.3. What Does the Composite Partition Key Mean?

With `PRIMARY KEY ((tenant_id, course_id), day_bucket)`:

- One course within one tenant has one partition.
- Each day adds a clustering row inside that partition.
- Querying with both `tenant_id` and `course_id` routes directly to the partition.
- Querying by `tenant_id` alone is not a valid direct read path.
- `day_bucket` is **not** part of the partition key in this design.

If a very popular course receives hundreds of thousands of increments per second, the course partition can become a **hot partition**. Adding day as a clustering column does not change which replica group owns that partition. Section 14 covers bucketing/sharding for high load.

## 5. Invalid Table Designs

Counter column restrictions should be verified right at schema design time.

### 5.1. Mixing Counter with Regular Text

```sql
-- INVALID: title is a regular column in a counter table.
CREATE TABLE learning.invalid_course_metrics (
    tenant_id uuid,
    course_id uuid,
    title text,
    views counter,
    PRIMARY KEY (tenant_id, course_id)
);
```

`title` is not part of the primary key and has type `text`. Cassandra does not allow a counter table to mix non-key `text` with non-key `counter`.

Changing `title` to `static text` is also not a valid workaround to store regular metadata alongside counters; **separate metadata into its own table**.

### 5.2. Using Counter in the Primary Key

```sql
-- INVALID: counter cannot be a key.
CREATE TABLE learning.invalid_counter_key (
    tenant_id uuid,
    total counter,
    PRIMARY KEY (tenant_id, total)
);
```

Counters are data **mutated by addition/subtraction**, and cannot be used as partition/clustering keys. Primary keys should be stable identifiers such as tenant, course, metric bucket, or shard.

### 5.3. Mixing Counter with Regular int/timestamp

```sql
-- INVALID: updated_at and rate are non-key non-counter columns.
CREATE TABLE learning.invalid_counter_stats (
    tenant_id uuid,
    course_id uuid,
    views counter,
    updated_at timestamp,
    rate int,
    PRIMARY KEY (tenant_id, course_id)
);
```

Even if `updated_at` is only used to record the latest update time, it must still be moved to a metadata/ordinary table if you want to record it alongside metrics. A counter table **cannot add a regular column simply because business logic wants one**.

### 5.4. Valid Table with Multiple Counters

```sql
-- VALID: all columns outside the key are counters.
CREATE TABLE learning.student_actions_counter (
    tenant_id uuid,
    student_id uuid,
    lesson_id uuid,
    starts counter,
    completions counter,
    retries counter,
    PRIMARY KEY ((tenant_id, student_id), lesson_id)
);
```

`starts`, `completions`, and `retries` coexist in the table because they are all of type `counter`. However, there are no regular columns like `lesson_title text` or `last_started_at timestamp`.

## 6. Separating the Metadata Table from the Counter Table

If the UI needs to return:

```text
Course title: Spring Data Cassandra
Views today: 12345
Completions today: 327
Last updated: ...
```

separate **descriptive data** from **additive/subtractive counts**.

### 6.1. Regular Metadata Table

```sql
CREATE TABLE IF NOT EXISTS learning.courses_by_id (
    tenant_id uuid,
    course_id uuid,
    course_title text,
    category text,
    updated_at timestamp,
    PRIMARY KEY ((tenant_id), course_id)
);
```

This table has regular `text` and `timestamp` columns because **it contains no counters**.

### 6.2. Separate Counter Table

```sql
CREATE TABLE IF NOT EXISTS learning.course_metrics_by_day (
    tenant_id uuid,
    course_id uuid,
    day_bucket date,
    views counter,
    completions counter,
    shares counter,
    PRIMARY KEY ((tenant_id, course_id), day_bucket)
);
```

The service can read course metadata and a counter row, then combine them into a DTO:

```java
public record CourseStatsView(
    UUID tenantId,
    UUID courseId,
    String title,
    LocalDate day,
    long views,
    long completions) {
}
```

This DTO is illustrative code; import `UUID` and `LocalDate` when implementing. **Cassandra does not JOIN these two tables like an SQL RDBMS**; combining results happens in the service or via intentional denormalization into a suitable read model.

### 6.3. Do Not Assume a Two-Table Snapshot

If a request reads `courses_by_id` and then `course_metrics_by_day`, the two queries do not automatically share a transactional snapshot. `course_title` may change while the service is reading, and counters continue receiving concurrent increments.

For near-real-time statistics pages, this is usually acceptable. For consistent financial/audit reports, use a dedicated snapshot/ledger model.

## 7. Allowed CQL Syntax with Counters

### 7.1. UPDATE Increment

```sql
UPDATE learning.course_metrics_by_day
SET views = views + 1
WHERE tenant_id = ?
  AND course_id = ?
  AND day_bucket = ?;
```

This is the standard counter increment, with the **full primary key** identifying the row.

### 7.2. UPDATE Decrement

```sql
UPDATE learning.course_metrics_by_day
SET views = views - 3
WHERE tenant_id = ?
  AND course_id = ?
  AND day_bucket = ?;
```

Subtracting 3 does not mean Cassandra verifies that 3 prior events occurred to offset. Guarding against invalid decrements belongs to the business layer.

### 7.3. UPDATE with Bound Amount

```sql
UPDATE learning.course_metrics_by_day
SET views = views + ?
WHERE tenant_id = ?
  AND course_id = ?
  AND day_bucket = ?;
```

The first `?` should be bound as an appropriate 64-bit integer type. Use a **PreparedStatement** for repeated write paths; do not concatenate deltas or UUIDs from requests into CQL strings.

### 7.4. SELECT Reading Counters

```sql
SELECT views, completions, shares
FROM learning.course_metrics_by_day
WHERE tenant_id = ?
  AND course_id = ?
  AND day_bucket = ?;
```

Read **by exact partition and clustering key**. Do not search with `views > 1000` as a cluster-wide query, because counters are unindexed and the table is not designed for that predicate.

### 7.5. No "SET Counter to a New Value" Operation

```sql
-- INVALID: counters cannot be assigned an absolute value.
UPDATE learning.course_metrics_by_day
SET views = 100
WHERE tenant_id = ?
  AND course_id = ?
  AND day_bucket = ?;
```

Some people propose:

```text
SELECT views = 47
UPDATE views = views + 53
-> thinking they have "set views to 100".
```

This approach is **unsafe with concurrent writers**. Between reading 47 and adding 53, other requests may increment or decrement. If you need to set absolute values, **a counter is not the right abstraction**.

## 8. Unsupported or Discouraged Operations

| Operation | Status | Alternative |
| --- | --- | --- |
| `INSERT INTO counter_table ...` | Counters do not use INSERT | Use `UPDATE ... counter = counter + n` |
| `SET views = 100` | Invalid for counters | If assignment is needed, use regular `bigint` in another table with versioning |
| `UPDATE ... USING TTL ...` | TTL not supported for counters | Create new buckets/epochs; retain/archive per policy |
| `UPDATE ... USING TIMESTAMP ...` | Custom timestamps not supported for counters | Let Cassandra handle counters with its own mechanism |
| `counter` in `PRIMARY KEY` | Invalid | Use stable keys such as UUID/date/shard |
| `counter` with non-key `text` | Invalid | Separate metadata table |
| `CREATE INDEX` on counter | Not supported | Design separate ranking/aggregation tables |
| Table-wide `SELECT WHERE views > n` | No standard access path | Aggregate metrics, ranking/report tables, or search/analytics |
| `DELETE` then continue incrementing same key | No counter correctness guarantee | New epoch/bucket, rebuild from event source |
| Mixing counters and non-counters in one batch | Wrong batch type | Separate write streams by table/type |
| Using counters for exact balances/stock | Does not meet business invariants | Ledger, conditional writes, or suitable transactional store |

### 8.1. Do Not Use TTL to Make Counters "Auto-Reset Every Day"

Counters have no TTL. If you want "views today", include the **date** in the primary key or design a time-based aggregation pipeline. You cannot write `USING TTL 86400` on a counter update and expect the counter to automatically reset to 0 the next day.

### 8.2. Do Not Use Custom Write Timestamps Like Regular Writes

Cassandra supports `USING TIMESTAMP` in many regular mutations, but **counter updates reject** `USING TIMESTAMP`. This is a key difference from `bigint` tables.

With Java Driver `setQueryTimestamp(...)`, do not treat it as a workaround around CQL rules: counters are a special mutation kind. Keep counter update paths free of custom timestamps and verify statement options against your driver/server version.

### 8.3. Indexes on Counters Are Restricted

Even if a project uses secondary indexes (2i) or Storage-Attached Indexes (SAI) in a supporting Cassandra version, **do not rely on indexing counter columns**. Current CQL documentation explicitly states that indexing counter columns is not supported.

If you need a leaderboard `ORDER BY views DESC` across all courses, build a separate read model, aggregation/ranking pipeline, or suitable system; counter tables do not support arbitrary sorting on accumulated values.

## 9. Handling DELETE and the Counter Reset Problem

A counter can be deleted, but Cassandra documentation emphasizes that **counter deletion is only guaranteed to work properly on the first delete**; after deletion, **do not update the same counter again** because behavior is not guaranteed.

This is another difference from regular columns: on a regular column you can usually DELETE and then INSERT a new value under clearer timestamp/tombstone rules.

### 9.1. Dangerous Reset Pattern

```sql
-- Do NOT treat this as a safe way to reset and reuse the same key.
DELETE FROM learning.course_metrics_by_day
WHERE tenant_id = ?
  AND course_id = ?
  AND day_bucket = ?;

-- Then continuing to UPDATE the same row to increment views.
-- Not recommended due to counter delete/re-update restrictions.
```

Do not build a `resetViews()` API that simply calls DELETE followed by `+1` on the same key without accounting for counter rules.

### 9.2. Resetting with a New Generation/Epoch

If the business needs to reset a counter back to zero at a milestone, add an **epoch ID** to the primary key:

```sql
CREATE TABLE IF NOT EXISTS learning.course_metrics_by_epoch (
    tenant_id uuid,
    course_id uuid,
    epoch_id uuid,
    views counter,
    completions counter,
    PRIMARY KEY ((tenant_id, course_id), epoch_id)
);
```

When resetting, the application generates a **new epoch_id** and directs future increments to the **new key**, rather than deleting and reusing the old counter.

Store the active epoch in **a regular metadata table** with an appropriate coordination mechanism, for example:

```sql
CREATE TABLE IF NOT EXISTS learning.course_metric_epochs (
    tenant_id uuid,
    course_id uuid,
    active_epoch uuid,
    changed_at timestamp,
    PRIMARY KEY (tenant_id, course_id)
);
```

The two tables do not have automatic cross-partition ACID transactions. When switching epochs, define how to handle in-flight requests, late updates, and aggregation/reconciliation.

### 9.3. Time-Based Reset Using Buckets

If "resetting" happens daily/weekly, simply use a **new bucket**:

```text
2026-11-25 -> row day_bucket = 2026-11-25
2026-11-26 -> row day_bucket = 2026-11-26
```

Old-day counters do not need to be deleted to start a new day's counter. However, because counters do not support TTL, old bucket data also **does not expire automatically**; retention must be handled at the table/bucket/export level or through a tested lifecycle process, rather than pretending TTL exists.

## 10. Partition and Clustering Structure for Multiple Metrics

One valid design:

```sql
CREATE TABLE learning.course_metric_counts (
    tenant_id uuid,
    course_id uuid,
    metric_bucket text,
    page_views counter,
    finish_count counter,
    share_count counter,
    PRIMARY KEY ((tenant_id, course_id), metric_bucket)
);
```

`metric_bucket` might hold values like:

```text
2026-11-25
2026-W48
all-time
```

However, mixing multiple bucket types in a single `text` column easily leads to validation bugs, conflicting rules, and ambiguous date queries. A clearer model typically uses `date` for daily buckets, or separates `all-time` vs `daily` tables by access pattern.

### 10.1. Why Not Fold Every Metric into One "metric_value" Column?

You could define:

```sql
CREATE TABLE learning.course_metric_by_name (
    tenant_id uuid,
    course_id uuid,
    day_bucket date,
    metric_name text,
    metric_value counter,
    PRIMARY KEY ((tenant_id, course_id), day_bucket, metric_name)
);
```

This table is **valid**: `metric_name` is a clustering key, not a regular column. It allows adding new metric names without `ALTER TABLE` to add another counter column.

Trade-offs:

- One metric is one row instead of one column.
- Reading multiple metric types may require reading multiple rows.
- Metric names must be validated/allowlisted in the application.
- The partition can still become hot if many updates target the same `tenantId,courseId`.
- You still cannot query all courses sorted by descending `metric_value` just because `metric_name` is a key.

If the list of metrics is small and stable, multiple counter columns in the same row may be simpler. If the list grows dynamically by configuration, a schema with `metric_name` in the primary key can be more convenient.

### 10.2. Do Not Let Arbitrary Client Metric Names Create Data

If `metric_name` is a clustering key, the application should restrict valid values such as `"views"`, `"completions"`, `"shares"`. Do not turn every client-supplied string into an unbounded new metric; doing so can grow row counts and partition sizes uncontrollably.

## 11. Spring Data Cassandra and Counter Mapping

Spring Data Cassandra can map CQL data to entities/DTOs; the `counter` type reads cleanly into Java `long`/`Long`. However, **being able to map data does not mean all standard CRUD APIs issue proper counter mutations**.

### 11.1. Illustrative Read-Only Entity

```java
import java.time.LocalDate;
import java.util.UUID;

import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("course_metrics_by_day")
public class CourseMetricsRow {

    @PrimaryKey
    private CourseMetricKey key;

    @Column("views")
    private Long views;

    @Column("completions")
    private Long completions;

    @Column("shares")
    private Long shares;

    protected CourseMetricsRow() {}

    public CourseMetricKey getKey() { return key; }
    public Long getViews() { return views; }
    public Long getCompletions() { return completions; }
    public Long getShares() { return shares; }

    // Add constructors, setters per mapping/version if needed.
}
```

Composite key:

```java
import java.io.Serializable;
import java.time.LocalDate;
import java.util.UUID;

import org.springframework.data.cassandra.core.cql.PrimaryKeyType;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyClass;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;

@PrimaryKeyClass
public class CourseMetricKey implements Serializable {

    @PrimaryKeyColumn(name = "tenant_id", ordinal = 0,
                      type = PrimaryKeyType.PARTITIONED)
    private UUID tenantId;

    @PrimaryKeyColumn(name = "course_id", ordinal = 1,
                      type = PrimaryKeyType.PARTITIONED)
    private UUID courseId;

    @PrimaryKeyColumn(name = "day_bucket", ordinal = 2,
                      type = PrimaryKeyType.CLUSTERED)
    private LocalDate day;

    protected CourseMetricKey() {}

    // Constructor, getters/setters, equals/hashCode covering the full key.
}
```

**Important:** this entity only illustrates the **read/mapping** path from a counter table created via CQL migration. Do not use `repository.save(row)` as a way to "set view count", and do not enable auto-schema without verifying that counter columns are created with the right type. Java `Long` is a value type, whereas Cassandra distinguishes `bigint` and `counter` in DDL and CQL mutations.

### 11.2. A Repository Can Expose Read Access Only

If you want to read via a repository, declare an interface exposing only lookup methods using `Repository` instead of exposing all `save` operations:

```java
import java.util.Optional;

import org.springframework.data.repository.Repository;

public interface CourseMetricReadRepository
        extends Repository<CourseMetricsRow, CourseMetricKey> {

    Optional<CourseMetricsRow> findById(CourseMetricKey id);
}
```

Proxy creation and mapping behavior must be tested against your exact Spring Data Cassandra version. A dedicated interface makes it clear during code review that **this is not a regular CRUD-writable entity**.

### 11.3. Do Not Use save to Increment

Anti-pattern example:

```java
// DO NOT DO THIS: read-modify-save is not a counter update.
CourseMetricsRow row = repository.findById(key).orElseThrow();
// row.setViews(row.getViews() + 1);
// repository.save(row);
```

Counters require CQL `UPDATE ... SET views = views + 1`. Calling CRUD `save` does not automatically translate entity state into a delta, and can emit `INSERT`/absolute assignment CQL that Cassandra does not support for counters.

For critical write paths, use **`CqlSession`/`PreparedStatement`** or a Spring Data CQL API confirmed by your version's documentation to emit proper counter update statements.

## 12. Counter DAO with Java Driver 4.x

A complete DAO-level example (without Spring Boot/server config) for updating and reading counters:

```java
import java.time.LocalDate;
import java.util.Objects;
import java.util.OptionalLong;
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;
import com.datastax.oss.driver.api.core.cql.Row;

public class CourseCounterDao {

    private final CqlSession session;
    private final PreparedStatement addViews;
    private final PreparedStatement readViews;

    public CourseCounterDao(CqlSession session) {
        this.session = Objects.requireNonNull(session);

        this.addViews = session.prepare("""
            UPDATE learning.course_metrics_by_day
            SET views = views + ?
            WHERE tenant_id = ?
              AND course_id = ?
              AND day_bucket = ?
            """);

        this.readViews = session.prepare("""
            SELECT views
            FROM learning.course_metrics_by_day
            WHERE tenant_id = ?
              AND course_id = ?
              AND day_bucket = ?
            """);
    }

    public void incrementViews(
            UUID tenantId,
            UUID courseId,
            LocalDate day) {

        Objects.requireNonNull(tenantId, "tenantId");
        Objects.requireNonNull(courseId, "courseId");
        Objects.requireNonNull(day, "day");

        session.execute(addViews.bind(
            1L, tenantId, courseId, day
        ));
    }

    public OptionalLong getViews(
            UUID tenantId,
            UUID courseId,
            LocalDate day) {

        Objects.requireNonNull(tenantId, "tenantId");
        Objects.requireNonNull(courseId, "courseId");
        Objects.requireNonNull(day, "day");

        ResultSet result = session.execute(
            readViews.bind(tenantId, courseId, day)
        );

        Row row = result.one();

        if (row == null || row.isNull("views")) {
            return OptionalLong.empty();
        }

        return OptionalLong.of(row.getLong("views"));
    }
}
```

Analysis:

- `PreparedStatement`s are prepared once in the DAO.
- `UPDATE` uses `views = views + ?`; the value `1L` is a delta, **not a new absolute value**.
- `CqlSession` lifecycle is managed by the application; never open a new session per increment.
- `OptionalLong.empty()` distinguishes a missing counter row/value from an existing 0.
- `Row.getLong(...)` reads a 64-bit value; check for null before calling.
- The increment method does not auto-retry. That is intentional because counter updates are **not idempotent**.
- The service must authorize tenant/course access, standardize the `day` definition, and apply rate limits.

### 12.1. Be Careful When Returning 0 to Dashboards

At the presentation layer, you may use:

```java
long displayedViews =
    dao.getViews(tenantId, courseId, day)
       .orElse(0L);
```

This is a **presentation policy**: missing counters are shown as 0. If the system needs to distinguish "not recorded yet" from "actual value is 0" for reconciliation, preserve that distinction in your domain/API instead of collapsing both into the same number.

### 12.2. Ensure the Right Event Date

If a view occurs at `2026-11-25T23:59:59Z`, agree on whether buckets use **UTC** or a product timezone. Do not call `LocalDate.now()` in an uncontrolled server timezone when the date is part of the event contract.

Example using UTC:

```java
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneOffset;

public static LocalDate dayBucketUtc(Instant eventTime) {
    return eventTime.atZone(ZoneOffset.UTC).toLocalDate();
}
```

If the business uses a local timezone, fix the timezone policy and use it consistently across writers, queries, and backfills.

## 13. CqlTemplate, CassandraTemplate, and @Query

Spring Data Cassandra provides data-access layers:

| API | Role | With counters |
| --- | --- | --- |
| `CassandraRepository` | CRUD/entity mapping | Useful for reads, but `save` is not an increment |
| `CassandraTemplate` / `CassandraOperations` | Entity-mapped queries/updates | Must verify the final statement is a counter increment, not an absolute set |
| `CqlTemplate` / `CqlOperations` | CQL execution, mappers, callbacks | Can execute explicit CQL for `UPDATE counter + n` |
| `CqlSession` | Low-level driver API | Controls prepared statements, consistency, and retries |
| Repository fragment | Custom repository API | Good way to encapsulate explicit increment logic |

### 13.1. Wrapping Business Logic Behind a Repository Fragment

A clean design can expose:

```java
public interface CourseCounterCommands {
    void recordView(UUID tenantId, UUID courseId, LocalDate day);
}
```

The implementation uses `CourseCounterDao` from the previous section. Controllers/services call `recordView(...)` without knowing CQL details, while incrementing remains **an explicit, inspectable mutation**.

If you want to use `@Query` for counter UPDATEs on repository methods, verify how the framework handles modifying queries, parameter binding, and return types in **your deployed Spring Data Cassandra version**. Do not extrapolate from how `@Modifying` behaves in Spring Data JPA.

### 13.2. Schema Migrations Must Be Explicit

Java classes with `Long views` are not a sufficient source of truth to create counter schemas. Use reviewed CQL migrations:

```sql
CREATE TABLE IF NOT EXISTS learning.course_metrics_by_day (
    tenant_id uuid,
    course_id uuid,
    day_bucket date,
    views counter,
    completions counter,
    shares counter,
    PRIMARY KEY ((tenant_id, course_id), day_bucket)
);
```

Verify the column type in real CQL/server metadata. If `views` is mistakenly created as `bigint`, a counter `SET views = views + 1` will not share the same semantics and can be rejected by Cassandra.

## 14. Counter Tables Can Suffer from Hot Partitions

The design `PRIMARY KEY ((tenant_id, course_id), day_bucket)` has a problem when an extremely popular course receives hundreds of thousands of requests per second.

All days of the same course live in **one partition**; every increment for that course hits the same replica group. Even if the cluster has many nodes, one hot partition can cap throughput and cause contention/read latency.

### 14.1. Including the Day in the Partition Key

A variant:

```sql
CREATE TABLE IF NOT EXISTS learning.course_metrics_by_day_partition (
    tenant_id uuid,
    course_id uuid,
    day_bucket date,
    views counter,
    completions counter,
    PRIMARY KEY ((tenant_id, course_id, day_bucket))
);
```

Here `day_bucket` **is part of the partition key**, not a clustering column. Each course/day has its own partition; that splits data over time, yet **still produces a hot partition within the day** if one course receives too many writes.

Do not assume daily partitioning automatically solves arbitrary write volumes.

### 14.2. Sharding a Counter When a Key Is Too Hot

A scaling approach is adding `shard_id` to the partition key:

```sql
CREATE TABLE IF NOT EXISTS learning.course_metrics_by_shard (
    tenant_id uuid,
    course_id uuid,
    day_bucket date,
    shard_id int,
    views counter,
    completions counter,
    PRIMARY KEY ((tenant_id, course_id, day_bucket, shard_id))
);
```

Writers pick a shard from a finite set (for example 16 or 64 shards) and increment that shard's counter.

```text
course X / day D:
  shard 0  -> views = 210
  shard 1  -> views = 194
  shard 2  -> views = 206
  ...
  shard 15 -> views = 201

Total views on day D = sum of views across 16 shards.
```

These numbers are illustrative examples, not benchmark results.

### 14.3. Shards Should Be Selected Deterministically or Policy-Driven

Do not choose a shard with completely irreproducible randomness if you need event traceability. You can use:

```text
shard = stableHash(eventId) mod numberOfShards
```

This ensures the same event usually picks the same shard on retry, yet **does not make counter updates idempotent**: two `+1` writes to the same shard still produce two increments.

Changing the shard count from 16 to 64 alters the routing rule. Version the shard config or partition by epoch, then aggregate both old and new generations according to a clear policy.

### 14.4. Trade-offs of Sharding

| Benefit | Cost |
| --- | --- |
| Distributes increments across multiple partitions | Must read multiple shards to compute the total |
| Reduces hotspots on a single partition | Total may not reflect an atomic point-in-time snapshot |
| Can increase write throughput | More complexity in paging, retries, fan-out, and configuration |
| Easy to bound shard count | Requires migration management when scaling shards up/down |
| Supports measuring load per shard | Does not create exactly-once |

**Do not blindly pick 1,024 shards for every metric**. Excessive shards increase read fan-out and partition counts. Pick shard counts from benchmarks and real traffic distributions.

## 15. Reading Counter Totals Across Multiple Shards

To read total views for a course/day, the application can issue SELECTs per shard or use an appropriate read strategy.

Example CQL for one shard:

```sql
SELECT views
FROM learning.course_metrics_by_shard
WHERE tenant_id = ?
  AND course_id = ?
  AND day_bucket = ?
  AND shard_id = ?;
```

In Java, safe addition can be used:

```java
long total = 0L;

for (int shard = 0; shard < configuredShardCount; shard++) {
    long value = readShardValue(shard); // Assumed DAO method.

    total = Math.addExact(total, value);
}
```

This is pseudo-code for a service method given `readShardValue(...)`. `Math.addExact` catches Java-side overflow instead of silently wrapping around past `long` limits.

If totals can exceed 64-bit range or aggregate over huge shard counts, consider `BigInteger` or an appropriate analytics store for the **aggregated result**, even though each Cassandra counter remains 64-bit.

### 15.1. Total Reads Do Not Automatically Provide an Atomic Snapshot

As the service reads shard 0 at `T0`, shard 1 at `T1`, and shard 2 at `T2`, increments are still occurring. The summed result does not necessarily represent a single consistent snapshot across all shards.

For near-real-time view dashboards, an eventual total is often acceptable. For use cases requiring strict point-in-time exactness, counter shards do not fulfill that contract by themselves.

### 15.2. Consider Snapshot Materialization

You can periodically capture aggregated totals into a regular-column table:

```sql
CREATE TABLE IF NOT EXISTS learning.course_metrics_snapshots (
    tenant_id uuid,
    course_id uuid,
    day_bucket date,
    snapshot_at timestamp,
    views_total bigint,
    completions_total bigint,
    PRIMARY KEY ((tenant_id, course_id, day_bucket), snapshot_at)
) WITH CLUSTERING ORDER BY (snapshot_at DESC);
```

This is a **regular table** containing no counters. It can store absolute values with a computation timestamp and suits reporting. However, snapshotting does not automatically fix double-counting; if the source counter drifted, the snapshot reflects that drift unless reconciled against an event ledger.

## 16. Non-Idempotent Increments and Retry Errors

This is the most critical operational constraint of counters.

Suppose a client sends:

```sql
UPDATE learning.course_metrics_by_day
SET views = views + 1
WHERE tenant_id = ?
  AND course_id = ?
  AND day_bucket = ?;
```

The network can drop the response after the mutation has already been applied. The client sees a timeout and **does not know** whether the increment succeeded.

```mermaid
sequenceDiagram
    participant Client as Spring service
    participant Coord as Cassandra coordinator
    participant Replicas as Counter replicas

    Client->>Coord: UPDATE views = views + 1
    Coord->>Replicas: Apply counter mutation
    Replicas-->>Coord: May already be applied
    Coord--xClient: Timeout / lost response
    Client->>Coord: Retry UPDATE views = views + 1
    Coord->>Replicas: Apply again
    Note over Replicas: Can double-count a single event
```

**Cassandra cannot merge two identical increments into one** just because they share the same primary key and delta.

### 16.1. Do Not Enable Uncontrolled Write Retries

For a statement setting an absolute value on a key, a driver might evaluate idempotency by semantics. For counter updates, **treat them as non-idempotent mutations** and do not auto-retry like regular upserts.

When using Java Driver 4.x, check:

- Retry policies and how the driver determines statement idempotence.
- Never mark a counter increment as idempotent just to let the driver retry it.
- Ensure timeouts/unknown outcomes are recorded clearly in telemetry.
- Ensure the system has stable business event IDs for reconciliation.
- Do not change the delta or shard when retrying an event under a custom recovery mechanism.

### 16.2. Does Attaching eventId Automatically Solve It?

Suppose each view has an `eventId` and the service executes:

```text
1. INSERT event_id IF NOT EXISTS into dedup table.
2. If inserted -> UPDATE views = views + 1.
```

This is **still not end-to-end exactly-once**: if the dedup INSERT succeeds but the process crashes before the counter UPDATE, the view is missed. If the counter UPDATE succeeds but the process crashes before recording "applied" state, a retry can double-count.

To achieve exactly-once or tightly bounded error, you need a **durable stateful workflow/ledger**, reconciliation/rebuild mechanisms, or a transactional model suited to the requirement; do not simply add an `eventId` column to a counter table (which also violates non-key column rules if not part of the key).

### 16.3. Replay and Out-of-Order Events

If the same event is replayed due to an at-least-once message queue, it can increment the counter multiple times. Even if `stableHash(eventId)` always selects the same shard, counters do not store the list of applied IDs.

For statistics that tolerate drift, you can accept and monitor the variance. For metrics requiring strict exactness, the architecture must change.

## 17. Counter Batches and Mutation Type Limits

Cassandra provides **`COUNTER BATCH`** specifically for counter updates.

Example:

```sql
BEGIN COUNTER BATCH
    UPDATE learning.course_metrics_by_day
    SET views = views + 1
    WHERE tenant_id = ?
      AND course_id = ?
      AND day_bucket = ?;

    UPDATE learning.course_metrics_by_day
    SET completions = completions + 1
    WHERE tenant_id = ?
      AND course_id = ?
      AND day_bucket = ?;
APPLY BATCH;
```

Counter updates must go in a **counter batch**; do not mix regular-column INSERT/UPDATE statements into the same batch.

### 17.1. Do Not Mix Counters with Regular Updates

Conceptually invalid example:

```sql
-- DO NOT DO THIS: counter updates and regular metadata writes
-- cannot be grouped like a standard transaction.
BEGIN COUNTER BATCH
    UPDATE learning.course_metrics_by_day
    SET views = views + 1
    WHERE tenant_id = ?
      AND course_id = ?
      AND day_bucket = ?;

    UPDATE learning.courses_by_id
    SET updated_at = ?
    WHERE tenant_id = ?
      AND course_id = ?;
APPLY BATCH;
```

Counters and regular data are **two different mutation kinds**. If you need to write metadata and increment a counter in the same workflow, coordinate them explicitly at the service/event-processing layer with proper retry and eventual consistency handling.

### 17.2. COUNTER BATCH Does Not Mean Exactly-Once

Even when counter increments are grouped in a batch, if the client times out after server processing, **retrying the whole batch can increment again**.

Do not use counter batches to mask non-idempotence risks. If you only need a single counter update, a single `UPDATE` suffices; there is no need to wrap it in a batch.

### 17.3. Do Not Use Batches to Bulk-Import a Million Counter Events

A huge counter batch increases coordinator load, latency, memory usage, and timeouts. For high-volume event data, consider an ingestion/aggregation pipeline with backpressure, event ID partitioning, and aggregation/reconciliation instead of sending batches of tens of thousands of increments.

## 18. Consistency and Count Correctness

Cassandra counters are distributed data with specialized replica coordination. Consistency levels such as `ONE`, `LOCAL_QUORUM`, and replication factor affect how many replicas must respond, latency, availability, and data visibility.

**Never infer that raising consistency provides an exactly-once mechanism.** An applied `+1` whose ACK was lost can still be resent; `LOCAL_QUORUM` does not recognize that two submissions belong to one business event.

### 18.1. Reading Immediately After Incrementing

A request that writes `views + 1` and immediately reads back may observe values depending on consistency, replica state, and concurrent writers. This differs from an in-memory counter inside a single thread.

The API contract must clarify:

- Can the dashboard display near-real-time numbers that may lag?
- Is read-your-writes required within a specific scope?
- Are counters updated from multiple datacenters?
- On client timeout, does UX show "uncertain outcome" or retry automatically?
- Is a small discrepancy from duplicate events acceptable?

### 18.2. Do Not Use Counters to Enforce Quotas

If a rule says "each course has only 100 seats", you cannot safely do:

```text
SELECT seats_taken
IF seats_taken < 100:
    UPDATE seats_taken = seats_taken + 1
```

Two concurrent requests can both read 99 and both increment. Counter updates have no business synchronization primitive like `IF seats_taken < 100` to enforce this strictly.

Instead, design conditional event-based reservation/availability, a single-writer queue, LWT on regular rows, or a suitable transactional store. Switching to a regular `bigint` table to use LWT is a **different data model**, no longer a Cassandra counter.

### 18.3. Are Negative Values a Cassandra Bug?

Not necessarily. Counters support decrements; negative values are valid in CQL. If a business metric like "views" must always be non-negative, a negative value is a **signal of a bug in business logic or processing**: double decrements, asymmetric replays, or mismatched events.

Do not expect Cassandra counters to enforce a non-negative invariant, because the counter type provides no such constraint.

## 19. Counter Migration and Backfills

Counter tables migrate differently from regular tables:

- You cannot `INSERT` an absolute value per row.
- You cannot alter a regular `bigint` column into a `counter` as a simple schema migration, because their semantics and type restrictions differ.
- There is no TTL to "auto-clean" old figures.
- You should not delete a counter and continue reusing the same primary key.
- Replaying events to count risks double-incrementing on job restarts.

### 19.1. Migrating from bigint to counter

Suppose the system has a table:

```sql
CREATE TABLE learning.old_course_stats (
    tenant_id uuid,
    course_id uuid,
    views bigint,
    updated_at timestamp,
    PRIMARY KEY (tenant_id, course_id)
);
```

Do not attempt something like "ALTER views from bigint to counter" expecting data to stay intact without semantic changes. A safer approach is:

1. Design a suitable new counter table.
2. Identify the source of truth for counts (event log or legacy snapshot).
3. Define a cutover point and the range of events eligible to be counted.
4. Create new counter keys that do not collide with deleted/reused old keys.
5. If seeding an initial value N, **consider a single increment of N on the new key**, only after designing cutover and error handling. This is not an absolute assignment.
6. Enable the new writer with a clear replay/dedup policy.
7. Reconcile results against the source of truth and monitor discrepancies.
8. Shift the read path gradually while retaining controlled rollback.

The `+N` step must be protected against duplicate retries; resending adds another N. If an event ledger exists, you can choose to rebuild via event sequence and proper checkpoints.

### 19.2. Event-Based Backfills

A job replaying 1,000,000 view events as individual `+1`s can suffer from:

- Duplicate events in the input.
- Job restarts replaying the same offsets.
- Timeouts leaving uncertainty over which events applied.
- Wrong buckets due to timezone bugs.
- Shard count changes mid-run.
- Hot partitions when many events target the same course.

Checkpointing and reconciliation are required. If exact counts are mandatory, a counter table does not replace a proper event-dedup/transactional system.

## 20. Retention and Old Data

Because counters do not support TTL, creating a "daily views" metric does not mean Cassandra deletes rows after 30 days. Over multiple years:

- Partition/row counts can grow.
- Storage and compaction need monitoring.
- A retention policy at the data/epoch/bucket level is needed.
- When deleting old counters, do not continue writing to the deleted keys.
- Late backfills targeting retired buckets need explicit rules (ignore, redirect to a new epoch, or rebuild from events).

If the system needs data to **auto-expire** after a duration and does not need online counter increments, consider regular tables or an aggregation pipeline with regular TTL values. Do not force counters into requirements the data type does not support.

### 20.1. "Dropping an Entire Counter Table" vs "Resetting"

A migration can create a new table/generation and switch reads/writes. That is a different strategy from deleting individual rows and immediately reusing old keys.

Never run `TRUNCATE` or `DROP TABLE` in production to reset dashboards without a data plan, as that affects all tenants and requires restoration.

## 21. Observability, Alerting, and Performance

At minimum, measure:

| Group | Metrics/Questions |
| --- | --- |
| Write path | Counter update throughput, p50/p95/p99 latency |
| Errors | Write timeouts, unavailable exceptions, server warnings |
| Read path | Read latency, number of partitions/shards read |
| Distribution | Hot courses, hot tenants, writes per partition |
| Data correctness | Drift against event ledger, duplicate rate |
| Sharding | Shard count, skew across shards, read fan-out |
| Backfill | Checkpoint lag, replay count, duplicated events |
| Storage | Disk usage, compaction backlog, partition/bucket counts |
| Retries | How many counter writes were retried or had uncertain outcomes |
| Consistency | Replica/DC config, read/write consistency policies |

**Do not watch only the final counter values.** A dashboard showing "views going up" can hide the fact that every event is being replayed twice.

### 21.1. Signs of a Hot Counter

- One key/course has much higher p99 than the rest.
- The coordinator/replicas owning that partition carry disproportionate load.
- Adding nodes helps little because one partition still maps to one replica group.
- Timeouts spike when events burst for the same course.
- Summing reads across many shards sees rising latency when shard count is too large.

When these symptoms appear, measure partition distribution and throughput before increasing shard counts. Rate limiting or an ingestion pipeline to absorb bursts may also be needed.

## 22. Testing Counters on Real Cassandra

You cannot verify CQL counter behavior with unit tests mocking a repository. An integration test against real Cassandra (Testcontainers or an isolated cluster) is required to verify schema, statements, and mapping.

### 22.1. Fixtures and Basic Scenarios

1. Create keyspace `learning`.
2. Create table `course_metrics_by_day` with `views counter` and other counter columns.
3. Choose dedicated test UUIDs and a specific date.
4. Check `SELECT` before writing: no row or value yet; **do not enforce 0**.
5. Call `UPDATE views = views + 1` three times and verify the value increases as expected in a stable test environment.
6. Call `UPDATE views = views - 1` once and verify the value decreases.
7. Read other counters and verify they do not change when only `views` is updated.
8. Run negative DDL tests: tables mixing counters/text must be rejected.
9. Run negative CQL tests: `INSERT`, absolute set, `USING TTL`, and `USING TIMESTAMP` are invalid.
10. Test the Java Driver DAO and Java `Long` mapping.
11. Use dedicated keys/test tables to avoid DELETE followed by reusing the same counter in tests.
12. When testing deletion, use a fresh key and **do not increment that key again**.

### 22.2. Functional Verification CQL Example

```sql
-- Dedicated illustrative fixture keys for testing.
UPDATE learning.course_metrics_by_day
SET views = views + 3
WHERE tenant_id = 11111111-1111-1111-1111-111111111111
  AND course_id = 22222222-2222-2222-2222-222222222222
  AND day_bucket = '2026-11-25';

UPDATE learning.course_metrics_by_day
SET views = views - 1
WHERE tenant_id = 11111111-1111-1111-1111-111111111111
  AND course_id = 22222222-2222-2222-2222-222222222222
  AND day_bucket = '2026-11-25';

SELECT views
FROM learning.course_metrics_by_day
WHERE tenant_id = 11111111-1111-1111-1111-111111111111
  AND course_id = 22222222-2222-2222-2222-222222222222
  AND day_bucket = '2026-11-25';
```

On a **fresh key with no other mutations**, the expected result is `views = 2`. When re-running the test on the same key, the result will no longer be 2: counter increments accumulate. Therefore, each test case needs **isolated keys and an isolated environment**.

### 22.3. Testing the Java DAO

Body of an integration test:

```java
UUID tenantId = UUID.randomUUID();
UUID courseId = UUID.randomUUID();
LocalDate day = LocalDate.of(2026, 11, 25);

CourseCounterDao dao = new CourseCounterDao(session);

assertThat(dao.getViews(tenantId, courseId, day).isPresent())
    .isFalse();

dao.incrementViews(tenantId, courseId, day);
dao.incrementViews(tenantId, courseId, day);

assertThat(dao.getViews(tenantId, courseId, day))
    .hasValue(2L);
```

This snippet is **inside a test method**: it requires imports, a `session` from Testcontainers, and AssertJ support for `OptionalLong`. If your AssertJ version lacks `OptionalLong.hasValue`, check `isPresent()` and assert on `getAsLong()`.

### 22.4. Concurrency and Fault-Injection Testing

You can test many concurrent increments against the same key on a Cassandra test cluster to observe throughput and correctness when there are **no timeouts and no retries**.

However, a passing test with 100 threads does not prove exactly-once when:

- The coordinator loses connectivity after applying an increment.
- The driver retries the same mutation after a timeout.
- A message broker replays the same `eventId`.
- A node fails and replicas synchronize later.
- The workload spans multiple datacenters.

Proper fault-injection and multi-node tests are needed to evaluate risks, and the product must define how discrepancies are tolerated or reconciled.

### 22.5. Test Column Types, Not Just Values

A basic check is verifying the schema **actually uses type `counter`** for views. If a migration mistakenly creates `bigint`, SELECT tests may still receive Java `Long`, yet `views = views + 1` updates will not have counter semantics.

## 23. Common Errors and Troubleshooting

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| CREATE TABLE rejected | Mixing `counter` with non-key `text`/`timestamp` | Move metadata to a regular table |
| `counter` in primary key causes error | Counters cannot be keys | Use UUID/date/shard as keys |
| INSERT on counter fails | Counters only update via UPDATE | `SET views = views + n` |
| `SET views = 100` fails | No absolute assignment | Choose a regular `bigint` model if setting is needed |
| UPDATE with TTL rejected | Counters do not support expiration | Use buckets/epochs or a regular table with TTL |
| UPDATE with TIMESTAMP rejected | Counters forbid custom write timestamps | Follow standard counter mutation rules |
| CREATE INDEX on views rejected | Counter columns cannot be indexed | Build a separate read model/report |
| Row missing yet API returns null | Counter has not been incremented | Map `OptionalLong`/display zero per policy |
| Retrying after timeout inflates count | Increments are not idempotent | Avoid auto-retry; use event ledger/reconciliation |
| DELETE then +1 reset gives strange results | Counter delete/re-update is not guaranteed | Create a new epoch/bucket key |
| Views become negative | Incorrect decrements/compensations | Inspect event ledger and policy |
| `repository.save` does not increment | Save does not translate objects to deltas | Use CQL counter UPDATE |
| Auto-schema creates views as bigint | Mapping Long does not imply counter DDL | Explicit migration with `views counter` |
| Slow on a hot course | Writes concentrated on one partition | Sharding/partitioning, benchmarking |
| Multi-shard sum is unstable | No cross-partition atomic snapshot | Define eventual total/snapshot semantics |
| Counter batch retried twice | Counter batch is not exactly-once | Track event IDs, avoid blind retries |
| Backfill rerun double-counts | Replaying already-counted events | Checkpointing/dedup/rebuild strategy |
| Dashboard asks for ORDER BY views DESC | Counters are not clustering/indexed columns | Create a ranking/materialized report table |
| Data does not auto-expire after 30 days | No TTL support | Bucket/generation-based retention or pipeline |
| Raising consistency still double-counts | Consistency does not prevent duplicate events | Fix event processing and idempotency |

### Debugging Process

1. Confirm the schema column is **`counter`**, not `bigint`.
2. Check the **PRIMARY KEY** and partition keys of all increments.
3. Verify the statement is truly `UPDATE counter = counter +/- n`.
4. Check for disallowed options: `INSERT`, TTL, custom timestamps, indexes on counters.
5. Correlate request/event IDs against actual update execution counts.
6. Inspect timeouts, retry policies, and message replays.
7. Verify bucket/shard values are deterministic/stable.
8. Observe write latency, hot partitions, and consistency settings.
9. Compare totals against the event source/ledger when high accuracy is required.
10. Write an integration test using a fresh key on an isolated Cassandra instance.

## 24. Hands-on Exercise

Suppose the learning platform needs to:

- Count views of a course by day.
- Count lesson completions.
- Display course title, instructor name, and last updated timestamp.
- Reset displayed metrics when starting a new semester.
- Support a viral course with sudden traffic spikes.

Examine the following schema:

```sql
-- INVALID schema, used as an exercise.
CREATE TABLE learning.course_activity_stats (
    tenant_id uuid,
    course_id uuid,
    day_bucket date,
    title text,
    views counter,
    completions counter,
    updated_at timestamp,
    PRIMARY KEY ((tenant_id, course_id), day_bucket)
);
```

Answer these questions:

1. Why is the schema above invalid?
2. Which columns are allowed to have non-`counter` types inside a counter table?
3. Is `day_bucket date` in this schema a partition key or a clustering column?
4. If you want `day_bucket` to be part of the partition key, how must `PRIMARY KEY` change?
5. How do `counter` and `bigint` differ even though Java uses `long` for both?
6. Write a valid counter table schema with three metrics: `views`, `completions`, and `shares`.
7. Write a separate metadata table containing `title`, `instructor_name`, and `updated_at`.
8. Write CQL to increment views for a course/day by 1.
9. Write CQL to decrement completions by 2 (assuming business rules permit it).
10. Why is `INSERT INTO counter_table` not the way to initialize a counter?
11. Can you use `UPDATE SET views = 100`? Why or why not?
12. Can you use `USING TTL 86400` to automatically reset a counter after one day?
13. Why shouldn't you create an index directly on `views` for ranking?
14. If a counter has no row yet, how can the API layer display 0 without confusing it with persisted data?
15. When a client times out after `views = views + 1`, why can a retry increment twice?
16. Is a stable event ID enough to make counter increments exactly-once?
17. When do you need to split a counter into multiple shards?
18. If a course/day has 16 shards, how do you read the total, and is there an atomic snapshot?
19. If resetting per semester is required, should you DELETE and re-increment the same key?
20. When metadata and counters live in two tables, does Spring Data automatically JOIN them?
21. Why does `repository.save(entity)` not replace a counter increment?
22. When upgrading Spring Data versions, what mapping/DAO behaviors should you re-verify?
23. Can you use a counter to guarantee course seats never exceed 100?
24. In which business cases can LWT/ledgers/event processing replace counters?
25. Which metrics should you monitor when counter write volume grows 100x?

**Solution outline:** Non-key columns in a counter table must have type `counter`; `title` and `updated_at` belong in a regular table. Write counters with `UPDATE ... SET views = views + 1`; do not use `INSERT`, TTL, absolute assignments, or custom timestamps. Counters are non-idempotent, so handle timeouts/retries carefully. Reset using a new key/epoch/bucket; when hot, shard and aggregate while accepting read fan-out trade-offs. If exactly-once or hard quotas are required, change the architecture.

## 25. Pre-Deployment Checklist

- [ ] Confirmed `counter` type in CQL schema, not confused with `bigint`.
- [ ] Counters are not placed in partition/clustering keys.
- [ ] All columns **outside the primary key** in the counter table are counters.
- [ ] Text/timestamp/boolean metadata is stored in a separate regular table.
- [ ] Schema is created via verified migrations, not relying solely on Java `Long`.
- [ ] Every counter update includes the full primary key.
- [ ] Writes use `UPDATE counter = counter + n` or `- n`.
- [ ] No INSERT, absolute assignment, TTL, or USING TIMESTAMP on counters.
- [ ] No indexes created on counter columns.
- [ ] Counters are not used to enforce exact quotas/balances.
- [ ] Missing rows are handled distinctly from rows with value 0.
- [ ] Never DELETE and then continue incrementing the same key.
- [ ] Resets use a new epoch/bucket with a policy for late requests.
- [ ] Defined a **non-idempotent** retry policy.
- [ ] Reconciliation exists for duplicate/lost events if the product requires it.
- [ ] `COUNTER BATCH` is not treated as "exactly once".
- [ ] Counter and regular mutations are not mixed in a batch.
- [ ] Strategy exists for hot partitions, buckets, shards, and aggregated reads.
- [ ] If sharding, shard count is versioned and cursor/read fan-out is accounted for.
- [ ] Consistency policy fits RF/DC and SLAs.
- [ ] Benchmarked reads/writes on realistic hot-course distributions.
- [ ] Integration tests run against real Cassandra on the target version.
- [ ] Tests cover invalid schemas, counter updates, and timeout/replay policies.
- [ ] Telemetry tracks p95/p99, timeouts, shard skew, and drift against source of truth.
- [ ] Retention/migration policy does not rely on counter TTL.

## 26. Key Takeaways

**A counter is a specialized data type, not a bigint with convenient addition syntax.** In Cassandra, counter columns **cannot be part of the primary key**, and when a table contains counters, **every column outside the primary key must have type `counter`**. Regular metadata such as course titles, statuses, or timestamps must be stored separately.

**Counters only change via UPDATE increment/decrement operations.** Do not use INSERT, absolute assignments, TTL, custom write timestamps, or direct indexes on counters. Deleting and reusing the same counter key is not guaranteed to behave correctly, so reset using a new epoch/bucket with a clear lifecycle strategy.

**Counter updates are not idempotent.** Timeouts, retries, or replaying an event can cause overcounting; consistency levels and COUNTER BATCH do not automatically provide exactly-once semantics. When designing with Spring Data Cassandra, use explicit CQL/DAOs, manage partitions/shards, and test against real Cassandra. For figures requiring strict exactness or hard quotas, consider ledgers, conditional writes, or another transactional model matching the requirements.

### References

- [Apache Cassandra — CQL Data Types: Counters](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/types.html#counters)
- [Apache Cassandra — Using a Counter](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/counter-column.html)
- [Apache Cassandra — CQL UPDATE and COUNTER BATCH](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/dml.html)
- [Apache Cassandra — CREATE TABLE / Index Restrictions](https://cassandra.apache.org/doc/stable/cassandra/reference/cql-commands/create-table.html)
- [Spring Data Cassandra — Object Mapping](https://docs.spring.io/spring-data/cassandra/reference/object-mapping.html)
- [Spring Data Cassandra — Repository Query Methods](https://docs.spring.io/spring-data/cassandra/reference/cassandra/repositories/query-methods.html)
- [Spring Data Cassandra — CassandraTemplate](https://docs.spring.io/spring-data/cassandra/reference/cassandra/template.html)
- [Apache Cassandra Java Driver 4 — Prepared Statements](https://docs.datastax.com/en/developer/java-driver/4.17/manual/core/statements/prepared/)
