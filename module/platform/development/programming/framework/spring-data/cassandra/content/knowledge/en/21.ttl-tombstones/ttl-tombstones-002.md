# Configuring Expiration with InsertOptions, UpdateOptions, or CQL

In systems built with **Spring Data Cassandra**, not all data needs to live forever. For example: a device's online status is only useful for tens of seconds; a temporary notice may expire after a few minutes; telemetry data may be retained under a 30-day policy. Apache Cassandra supports **Time To Live (TTL)** so written values automatically **stop being visible** after a set period.

The three common paths to configure TTL in the **SPRING_DATA_CASSANDRA** module are:

1. **CQL `USING TTL`** on an `INSERT` or `UPDATE` statement.
2. **`InsertOptions`** when calling `CassandraTemplate.insert(entity, options)`.
3. **`UpdateOptions`** when calling `CassandraTemplate.update(entity, options)`.

In addition, Cassandra has the **`default_time_to_live`** table property to apply a default retention policy. However, TTL is not a `DELETE` job that runs the instant a timer expires: Cassandra marks expired values and processes them through **tombstones, compaction, and replica synchronization**. Therefore, TTL is a story of both **data semantics** and **distributed system performance**.

> **Scope:** The Java snippets follow **Spring Data Cassandra 4.5.x**, Apache Cassandra Java driver 4.x, and Apache Cassandra CQL style. Examples run against a dedicated lab keyspace. TTL values are illustrative only, not production retention recommendations. There are no additional constraints outside the lesson's scope.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **TTL in seconds** from the CQL `timestamp` column type and **write timestamps in microseconds**.
2. Explain that TTL applies to **written values**, not an automatic countdown on a Java entity.
3. Write `INSERT ... USING TTL 120` and `UPDATE ... USING TTL 45` with valid syntax and identify the affected columns.
4. Read remaining TTL via `SELECT TTL(column)` and understand why `TTL(column)` may return `null`.
5. Use `InsertOptions.builder().ttl(int/Duration)` and `UpdateOptions.builder().ttl(int/Duration)` on `CassandraTemplate`.
6. Use prepared statements with bind markers for both TTL values and business data.
7. Distinguish mutation-level TTL from the table's `default_time_to_live` property, including the `USING TTL 0` case.
8. Understand that TTL expiration creates tombstones and why logical deletion differs from physical storage reclamation.
9. Prevent bugs around retention, TTL overwriting, clock skew, retries, and wide reads causing excessive tombstones.
10. Choose storage designs, expiration windows, and compaction strategies based on access patterns, load, and operational requirements.

## 2. What Does TTL Actually Control?

### 2.1. Definition

**TTL** is the number of seconds from when a value is written under Cassandra's storage rules until that value is no longer considered live.

Example:

```sql
INSERT INTO sdc_ttl_lab.notices_by_id
(notice_id, message, created_at)
VALUES (
    11111111-1111-1111-1111-111111111111,
    'Temporary notice',
    '2026-11-25T09:00:00Z'
)
USING TTL 120;
```

With a **120-second** expiration, the temporary data is readable for roughly two minutes after the write, unless updated/deleted earlier or superseded by another concurrent write. Cassandra may round to seconds, so do not build tests asserting that `TTL(...)` must return **exactly 120** immediately after the request.

### 2.2. TTL Attaches to Values/Cells, Not Arbitrarily to Primary Keys

Cassandra stores regular columns as values carrying metadata that includes a write timestamp and, when TTL is set, an expiration time. For a row with:

```text
notice_id  = UUID primary key
message    = "Notice"
created_at = 2026-11-25T09:00:00Z
```

An `INSERT ... USING TTL 120` typically sets TTL on the **written regular column values** such as `message` and `created_at`. The primary key identifies where the data lives and **has no separate TTL you can query with `TTL(notice_id)`**.

If all live values of a row expire, the row may **no longer appear** in `SELECT` results, even though data/tombstone markers remain on disk until Cassandra can safely clean them up.

With non-frozen collections/UDTs, data can hold multiple component cells with different TTLs. In this lesson, early examples use **regular scalar columns** to learn the baseline behavior accurately.

### 2.3. TTL Differs from `timestamp` Columns and Write Timestamps

| Property | Unit | Purpose |
|---|---|---|
| `USING TTL 120` | **Seconds** | Value is considered expired after the configured duration |
| CQL `created_at timestamp` | Point in time, typically represented as **milliseconds** since epoch | Business data, e.g., event creation time |
| CQL `USING TIMESTAMP 1700000000000000` | **Microseconds** since epoch | Metadata used to compare versions in LWW |
| `TTL(message)` | **Remaining seconds** | Observe the remaining lifespan of a live value |
| `WRITETIME(message)` | **Microseconds** since epoch | Timestamp of the currently winning live value |

**Do not pass `System.currentTimeMillis()` into `ttl(...)`.** A TTL of 120 is a duration, whereas epoch milliseconds represent a completely different absolute point in time.

### 2.4. A Timeline Diagram

```mermaid
flowchart LR
    A["Write message with TTL 120 seconds"] --> B["Value is live and visible to SELECT"]
    B --> C["TTL expires"]
    C --> D["Logically expired / tombstone"]
    D --> E["Compaction when safe"]
    E --> F["Disk space may be reclaimed"]
```

The span from C to F **is not fixed by TTL**. It depends on `gc_grace_seconds`, repair, compaction, SSTable overlap, and deletion safety conditions.

## 3. CQL Practice: Creating a Table and Inserting with TTL

### 3.1. Creating a Temporary Keyspace and Table

```sql
-- Single-node lab environment. Do not use RF=1 + SimpleStrategy
-- as a default for multi-datacenter production.
CREATE KEYSPACE IF NOT EXISTS sdc_ttl_lab
WITH replication = {
    'class': 'SimpleStrategy',
    'replication_factor': 1
};

CREATE TABLE IF NOT EXISTS sdc_ttl_lab.notices_by_id (
    notice_id uuid PRIMARY KEY,
    message text,
    category text,
    created_at timestamp
);
```

The table's primary query path is **reading by `notice_id`**. TTL does not change the partition key, does not create indexes, and does not allow efficiently finding notices by `category` unless the schema supports that query.

### 3.2. INSERT with a Two-Minute Expiration

```sql
INSERT INTO sdc_ttl_lab.notices_by_id
(notice_id, message, category, created_at)
VALUES (
    11111111-1111-1111-1111-111111111111,
    'Notice that will expire',
    'INFO',
    '2026-11-25T09:00:00Z'
)
USING TTL 120;
```

The `USING TTL` clause is placed **after `VALUES(...)`** in an `INSERT`. The TTL value is a **non-negative integer number of seconds** within the limits accepted by your Cassandra version/config. In production, constrain it to a business-approved range, e.g., 60–3,600 seconds.

### 3.3. Observing TTL

```sql
SELECT notice_id, message, category, created_at,
       TTL(message) AS message_ttl_seconds,
       TTL(category) AS category_ttl_seconds,
       TTL(created_at) AS created_at_ttl_seconds
FROM sdc_ttl_lab.notices_by_id
WHERE notice_id = 11111111-1111-1111-1111-111111111111;
```

Right after writing, the TTL values are normally **around 120** and count down over time. Because they were written together in one `INSERT` with TTL 120, all three columns share the same initial expiration policy.

**Do not call `TTL(notice_id)`**: `notice_id` is a primary key and has no TTL metadata like a regular scalar column. Once the data expires, the query may return no row to inspect, or the column may have no live value left.

### 3.4. What Happens After Two Minutes?

Once `message`, `category`, and `created_at` all expire, the row may no longer appear in `SELECT ... WHERE notice_id = ...`. However, that **does not mean all bytes have been removed from SSTables**. Expired values are handled as tombstones until they can be safely purged.

For testing, use a fresh UUID per run or create a new lab table. Re-running `INSERT` with the same key after expiration creates a new mutation; however, if its write timestamp does not beat prior data/tombstones, the outcome may differ from expectations.

### 3.5. Another Valid CQL Call: Setting Both TTL and Write Timestamp

```sql
INSERT INTO sdc_ttl_lab.notices_by_id
(notice_id, message, category)
VALUES (
    22222222-2222-2222-2222-222222222222,
    'Notice with custom timestamp',
    'INFO'
)
USING TTL 90 AND TIMESTAMP 1700000000000000;
```

Here **`TTL 90` is 90 seconds**, while `TIMESTAMP 1700000000000000` is the **microsecond write timestamp**. Do not assume that because the write timestamp corresponds to a date in 2023, the TTL already expired back in 2023: TTL is expiration metadata computed for the mutation when written, not simple addition between a business timestamp value and TTL.

**Only use custom timestamps in labs.** In multi-writer systems, older timestamps can lose to newer values, while future timestamps can shadow legitimate updates.

## 4. `UPDATE USING TTL`: Only Written Values Receive the New Expiration

### 4.1. A Table Holding Both Durable and Temporary Data

Suppose an IoT system stores device names long-term, while ONLINE status and last-seen time are only meaningful for 60 seconds:

```sql
CREATE TABLE IF NOT EXISTS sdc_ttl_lab.heartbeats_by_device (
    device_id uuid PRIMARY KEY,
    device_name text,
    online_status text,
    last_seen_at timestamp
);
```

Create device info **without TTL**:

```sql
INSERT INTO sdc_ttl_lab.heartbeats_by_device
(device_id, device_name)
VALUES (
    33333333-3333-3333-3333-333333333333,
    'Sensor A'
);
```

Now write the temporary status:

```sql
UPDATE sdc_ttl_lab.heartbeats_by_device
USING TTL 60
SET online_status = 'ONLINE',
    last_seen_at = '2026-11-25T09:30:00Z'
WHERE device_id = 33333333-3333-3333-3333-333333333333;
```

**Only the values written in this mutation** (`online_status` and `last_seen_at`) receive TTL 60. The pre-existing `device_name` column **does not expire** because the UPDATE did not rewrite it.

### 4.2. SELECT to See Different Expirations

```sql
SELECT device_id, device_name, online_status, last_seen_at,
       TTL(device_name) AS name_ttl,
       TTL(online_status) AS status_ttl,
       TTL(last_seen_at) AS last_seen_ttl
FROM sdc_ttl_lab.heartbeats_by_device
WHERE device_id = 33333333-3333-3333-3333-333333333333;
```

Expected right around write time:

| Column | Value | `TTL(column)` |
|---|---|---|
| `device_name` | `Sensor A` | `null` (no expiration) |
| `online_status` | `ONLINE` | ~60 seconds, counting down |
| `last_seen_at` | Written timestamp value | ~60 seconds, counting down |

After TTL expires, `online_status` and `last_seen_at` no longer have live values, while `device_name` remains. Thus **the row does not disappear completely**.

### 4.3. Updating One Column Recomputes TTL Only for That Column

Suppose `status` currently has 20 seconds of TTL left. You write again:

```sql
UPDATE sdc_ttl_lab.heartbeats_by_device
USING TTL 120
SET online_status = 'ONLINE'
WHERE device_id = 33333333-3333-3333-3333-333333333333;
```

If the new mutation wins by **write timestamp**, `online_status` is rewritten with a **fresh 120-second TTL**, while `last_seen_at` **is not rewritten** and continues on its old expiration. Do not think of TTL as a single timer for the whole entity.

**Note:** If two services update status concurrently with unsynchronized clocks, one write can be acknowledged yet still lose to an older cell with a higher timestamp. TTL and **last-write-wins** must always be analyzed together.

### 4.4. What Happens on an UPDATE Without TTL?

In a table with `default_time_to_live = 0`, a new mutation **without a TTL clause** typically writes a non-expiring value:

```sql
UPDATE sdc_ttl_lab.heartbeats_by_device
SET online_status = 'MAINTENANCE'
WHERE device_id = 33333333-3333-3333-3333-333333333333;
```

If the new mutation wins, `online_status` will no longer have a TTL; `TTL(online_status)` normally returns `null`. This statement **does not change the TTL of `last_seen_at`** because it does not update that column.

Therefore, a new code path forgetting `USING TTL` can accidentally make temporary status **live forever**. For retention-critical data, all relevant write paths must follow the same policy.

## 5. TTL of 0 and the Meaning of "No TTL"

CQL has a special case:

```sql
UPDATE sdc_ttl_lab.heartbeats_by_device
USING TTL 0
SET online_status = 'MAINTENANCE'
WHERE device_id = 33333333-3333-3333-3333-333333333333;
```

**`TTL 0` means attaching no expiration to the values being written**. If the table has a non-zero `default_time_to_live`, an explicit TTL 0 also **overrides the table's default TTL policy** for those values under modern CQL.

However, distinguish carefully:

- **New write with TTL 0:** the column in the new mutation has no expiration, assuming the write wins.
- **Leaving a column unwritten:** that column's existing TTL keeps running; it does not "clear its TTL" just because the statement updates another column.
- **Column already expired and tombstoned:** TTL 0 does not resurrect historical data; a new value mutation with a winning timestamp is needed.
- **NULL value in CQL:** does not share the same purpose as `TTL 0`. Writing `NULL` to a regular column can generate a tombstone, not "keep the value while removing TTL".

If you want to remove the expiration from a column while keeping its content, the application must **rewrite the value to keep** in a new mutation with TTL 0 and a winning timestamp. Handle concurrent writes during the read–write window; do not blindly `SELECT` then unconditionally `UPDATE` if that could overwrite a newer value.

## 6. Table-Level Default TTL: `default_time_to_live`

### 6.1. Creating a Table with Default Retention

If nearly every event in a table should live for exactly one day, setting a default TTL at table creation is clean and reduces the risk of clients forgetting TTL:

```sql
CREATE TABLE IF NOT EXISTS sdc_ttl_lab.retained_events_by_id (
    event_id uuid PRIMARY KEY,
    device_id uuid,
    event_type text,
    captured_at timestamp
) WITH default_time_to_live = 86400;
```

`86400` seconds = 24 hours. When `INSERT`/`UPDATE` writes values **without an explicit TTL**, Cassandra applies the table's `default_time_to_live` according to the corresponding CQL/version rules.

### 6.2. Default CQL vs. Explicit Override CQL

**Omitting `USING TTL`:**

```sql
INSERT INTO sdc_ttl_lab.retained_events_by_id
(event_id, device_id, event_type, captured_at)
VALUES (
    44444444-4444-4444-4444-444444444444,
    33333333-3333-3333-3333-333333333333,
    'HEARTBEAT',
    '2026-11-25T09:30:00Z'
);
```

On this table, the new values receive the default TTL of around **86400 seconds**.

**Choosing a shorter TTL for a specific mutation:**

```sql
INSERT INTO sdc_ttl_lab.retained_events_by_id
(event_id, device_id, event_type, captured_at)
VALUES (
    55555555-5555-5555-5555-555555555555,
    33333333-3333-3333-3333-333333333333,
    'TEMP',
    '2026-11-25T09:31:00Z'
)
USING TTL 300;
```

For the values in this mutation, a **300-second** TTL overrides the 86400 default.

**Removing TTL for a specific mutation:**

```sql
INSERT INTO sdc_ttl_lab.retained_events_by_id
(event_id, device_id, event_type, captured_at)
VALUES (
    66666666-6666-6666-6666-666666666666,
    33333333-3333-3333-3333-333333333333,
    'ARCHIVED',
    '2026-11-25T09:32:00Z'
)
USING TTL 0;
```

In modern CQL, explicit `USING TTL 0` **removes TTL from newly written values**, even when the table has a default TTL.

### 6.3. Checking with `TTL(column)`

```sql
SELECT event_id, event_type,
       TTL(event_type) AS remaining_seconds
FROM sdc_ttl_lab.retained_events_by_id
WHERE event_id = 44444444-4444-4444-4444-444444444444;
```

Similarly, querying `event_id = 5555...` shows TTL near 300; `event_id = 6666...` can show `remaining_seconds = null` because the mutation overrode it with TTL 0.

Do not treat `TTL(column) IS NULL` as definitive proof that a value lives forever. `TTL` can also be null when **the column has no live value**; read **both the column value and the key** to tell them apart.

### 6.4. `ALTER TABLE` and Policy Changes

You can alter the default TTL:

```sql
ALTER TABLE sdc_ttl_lab.retained_events_by_id
WITH default_time_to_live = 3600;
```

This changes the **default policy for subsequent writes**, not an operation that automatically scans all SSTables and resets clocks for all existing data. Old values keep the TTL metadata assigned by previous writes; new values follow the new configuration/overrides.

To remove default TTL for **new values**, you can run:

```sql
ALTER TABLE sdc_ttl_lab.retained_events_by_id
WITH default_time_to_live = 0;
```

Note: changing default TTL **does not resurrect expired data**, nor does it strip TTLs already attached to prior values.

### 6.5. Long TTL Limits and the Year 2038

Apache Cassandra documentation notes a maximum configurable `default_time_to_live` of **630720000 seconds (20 years)** and warns about the **Year 2038** problem because expiration timestamp storage has bounds. Depending on version and `ttl_date_overflow_policy`, Cassandra may reject a TTL whose expiration exceeds storage bounds, or apply another handling policy.

Therefore, **do not treat TTL as a mandatory multi-decade data archiving solution**. Use retention policies, archive/export pipelines, and migrations matching your data compliance rules.

## 7. Spring Data Cassandra: Configuring TTL with `InsertOptions`

### 7.1. Creating an Entity Matching the Table

Example Java entity for `notices_by_id`:

```java
import java.time.Instant;
import java.util.UUID;

import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("notices_by_id")
public class NoticeById {

    @PrimaryKey("notice_id")
    private UUID noticeId;

    @Column("message")
    private String message;

    @Column("category")
    private String category;

    @Column("created_at")
    private Instant createdAt;

    public NoticeById() {}

    public NoticeById(
        UUID noticeId, String message,
        String category, Instant createdAt
    ) {
        this.noticeId = noticeId;
        this.message = message;
        this.category = category;
        this.createdAt = createdAt;
    }

    public UUID getNoticeId() { return noticeId; }
    public void setNoticeId(UUID value) { noticeId = value; }

    public String getMessage() { return message; }
    public void setMessage(String value) { message = value; }

    public String getCategory() { return category; }
    public void setCategory(String value) { category = value; }

    public Instant getCreatedAt() { return createdAt; }
    public void setCreatedAt(Instant value) { createdAt = value; }
}
```

Assume Spring Boot / `CqlSession` is connected to the default keyspace **`sdc_ttl_lab`**. Having `@Table("notices_by_id")` alone does not create the keyspace or run migrations.

### 7.2. `InsertOptions.builder().ttl(int)`

Spring Data Cassandra **4.5** provides:

```java
InsertOptions options = InsertOptions.builder()
    .ttl(120)
    .build();
```

`ttl(int)` takes **seconds**, not milliseconds. Complete service example:

```java
import java.time.Instant;
import java.util.UUID;

import org.springframework.data.cassandra.core.CassandraTemplate;
import org.springframework.data.cassandra.core.EntityWriteResult;
import org.springframework.data.cassandra.core.InsertOptions;
import org.springframework.stereotype.Service;

@Service
public class NoticeWriteService {

    private final CassandraTemplate template;

    public NoticeWriteService(CassandraTemplate template) {
        this.template = template;
    }

    public UUID createTemporary(
        String message, String category, int ttlSeconds
    ) {
        if (ttlSeconds < 1 || ttlSeconds > 3600) {
            throw new IllegalArgumentException(
                "TTL must be between 1 and 3600 seconds"
            );
        }

        UUID id = UUID.randomUUID();
        NoticeById notice = new NoticeById(
            id, message, category, Instant.now()
        );

        InsertOptions options = InsertOptions.builder()
            .ttl(ttlSeconds)
            .build();

        EntityWriteResult<NoticeById> result =
            template.insert(notice, options);

        // This is a plain INSERT without IF NOT EXISTS:
        // wasApplied() does not prove the row did not exist beforehand.
        if (!result.wasApplied()) {
            throw new IllegalStateException(
                "Insert was not applied"
            );
        }

        return id;
    }
}
```

**Note:** `EntityWriteResult.wasApplied()` on an **unconditional** write is typically `true` once the statement completes; it does not mean the TTL hasn't expired, that the row was newly and uniquely created, or that the mutation beat every concurrent write. For create-once guarantees, consider `IF NOT EXISTS` and separate idempotency controls.

### 7.3. `InsertOptions.builder().ttl(Duration)`

The builder also accepts `java.time.Duration`:

```java
import java.time.Duration;
import org.springframework.data.cassandra.core.InsertOptions;

InsertOptions options = InsertOptions.builder()
    .ttl(Duration.ofMinutes(5))
    .build();
```

This is easier to read than a raw `300` in business code. However, CQL TTL still has **second** resolution, not nanosecond TTL. Avoid passing negative durations, unintended zeros, or huge durations. Verify the library's conversion/validation on your actual version, especially when durations do not divide evenly into whole seconds.

### 7.4. Does `Repository.save()` Accept `InsertOptions`?

`CassandraRepository.save(entity)` is a convenient CRUD API, but **it does not have an overload accepting `InsertOptions`** like `CassandraTemplate.insert(entity, options)`. If a request needs dynamic business TTLs, a clean approach is placing that write in a **service using `CassandraTemplate`**.

Another option is setting `default_time_to_live` on the table if all values share the same retention policy. There is no need to rewrite every repository just to add TTL when the database policy already expresses it in the schema.

**Never concatenate a TTL number from a request directly into a CQL string.** `InsertOptions` and prepared statements let you pass validated numbers with proper typing.

## 8. Spring Data Cassandra: `UpdateOptions` and Extending TTL

### 8.1. `UpdateOptions.builder().ttl(int)`

With the `NoticeById` entity, suppose you want to **rewrite all managed fields** with a fresh 180-second TTL:

```java
import org.springframework.data.cassandra.core.CassandraTemplate;
import org.springframework.data.cassandra.core.EntityWriteResult;
import org.springframework.data.cassandra.core.UpdateOptions;

public class NoticeRefreshService {

    private final CassandraTemplate template;

    public NoticeRefreshService(CassandraTemplate template) {
        this.template = template;
    }

    public void rewriteWithNewTtl(NoticeById notice) {
        UpdateOptions options = UpdateOptions.builder()
            .ttl(180)
            .build();

        EntityWriteResult<NoticeById> result =
            template.update(notice, options);

        if (!result.wasApplied()) {
            throw new IllegalStateException(
                "Mutation was not applied"
            );
        }
    }
}
```

**Understand the exact behavior:** `UpdateOptions.ttl(180)` applies TTL to the values that `CassandraTemplate.update(entity, options)` actually writes. It **is not a command to "reset the expiration clock for the whole row without rewriting data"**. Depending on the mapper and null handling, an entity update can affect multiple fields, including ones the application meant to leave untouched.

If you only want to extend **one column** without altering another column's expiration, write a mutation **targeting that exact column** with CQL/prepared statements (Section 9), or construct an explicit column-selective update using a verified API.

### 8.2. `UpdateOptions.builder().ttl(Duration)`

```java
import java.time.Duration;
import org.springframework.data.cassandra.core.UpdateOptions;

UpdateOptions options = UpdateOptions.builder()
    .ttl(Duration.ofSeconds(45))
    .build();
```

When the mutation wins with a newer timestamp, updated values receive a **new 45-second lifespan**. This is commonly called **refreshing TTL**, but keep in mind:

- Refreshing means performing a **new write**, generating commit log, memtable/SSTable, and replica work.
- Writing a subset of columns gives only that subset the new TTL.
- Rewriting other entity fields can assign them the same TTL, even if you never meant for them to expire.
- Remaining lifespan from the prior write is not "added onto" the new TTL. For instance, if 15 seconds remain and a winning write uses TTL 45, the new expiration is ~45 seconds after that mutation.
- A write with a **lower** timestamp than the current version can silently fail to update the value/TTL without throwing a syntax error.

### 8.3. `UpdateOptions` Does Not Guarantee Optimistic Locking

With two requests concurrently updating `NoticeById`, timestamps and LWW still decide the winning value; TTL does not stop an older request from overwriting a newer one.

If a condition like "only extend when notice is still ACTIVE" is mandatory, use conditional CQL/LWT (`IF ...`) or versioning with a supported API. LWT has its own latency cost and timestamp semantics. **Do not set a TTL and treat it as a safe distributed lock.**

## 9. Using Java Driver Prepared CQL to Update an Exact Subset of Columns

For `heartbeats_by_device`, we only want to set TTL on `online_status` and `last_seen_at`, without affecting `device_name`. The Java driver expresses this cleanly.

### 9.1. Prepared `UPDATE USING TTL ?`

```java
import java.time.Instant;
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;

public class HeartbeatWriter {

    private final CqlSession session;
    private final PreparedStatement heartbeat;

    public HeartbeatWriter(CqlSession session) {
        this.session = session;
        this.heartbeat = session.prepare("""
            UPDATE sdc_ttl_lab.heartbeats_by_device
            USING TTL ?
            SET online_status = ?,
                last_seen_at = ?
            WHERE device_id = ?
            """);
    }

    public void markOnline(UUID deviceId, int ttlSeconds) {
        if (ttlSeconds < 1 || ttlSeconds > 300) {
            throw new IllegalArgumentException("Invalid TTL");
        }

        BoundStatement bound = heartbeat.bind(
            ttlSeconds,
            "ONLINE",
            Instant.now(),
            deviceId
        );

        session.execute(bound);
    }
}
```

Here, `ttlSeconds` is **bound as an integer**, not concatenated into raw CQL. The Java driver encodes the proper type using the prepared statement metadata.

On update, `online_status` and `last_seen_at` receive the TTL, while `device_name` is absent from `SET` and keeps its status unchanged.

### 9.2. Selecting TTL with a Prepared Statement

```java
import java.util.UUID;

import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;

PreparedStatement select = session.prepare("""
    SELECT device_name, online_status,
           TTL(online_status) AS remaining_seconds
    FROM sdc_ttl_lab.heartbeats_by_device
    WHERE device_id = ?
    """);

Row row = session.execute(select.bind(deviceId)).one();

if (row != null) {
    String name = row.getString("device_name");
    String status = row.getString("online_status");

    Integer remainingSeconds = row.isNull("remaining_seconds")
        ? null
        : row.getInt("remaining_seconds");

    // null may mean the value has no TTL or is absent.
    // Evaluate alongside status and the data policy.
}
```

This fragment belongs inside a method that already has `session` and `deviceId`. If only `device_name` remains live, `online_status` may be null because it expired. Do not call `getInt` and treat a null `remaining_seconds` column as `0`.

### 9.3. `CqlTemplate` Also Supports Bound Arguments

If your application already uses `CqlTemplate`, a CQL query like:

```sql
UPDATE sdc_ttl_lab.heartbeats_by_device
USING TTL ?
SET online_status = ?
WHERE device_id = ?;
```

can be executed using argument-binding overloads instead of manually building a string with TTL and `deviceId`. `CqlTemplate` is a Spring abstraction; what determines TTL scope is still the **CQL sent to the server**.

### 9.4. No `USING TTL` in `SELECT` or `DELETE`

`USING TTL` is an option for `INSERT` and `UPDATE`, **not** `SELECT` or `DELETE`:

```sql
-- Invalid: SELECT does not support USING TTL.
SELECT * FROM sdc_ttl_lab.notices_by_id USING TTL 60;

-- Invalid: DELETE does not accept USING TTL.
DELETE FROM sdc_ttl_lab.notices_by_id
USING TTL 60
WHERE notice_id = 11111111-1111-1111-1111-111111111111;
```

To make data auto-expire, **write with TTL**. To delete logically right away, use `DELETE` with the proper key (optionally with `USING TIMESTAMP` where permitted and intentional).

## 10. TTL and Write Timestamps: Effects Under Concurrent Writes

TTL and **last-write-wins** are two separate mechanisms that interact closely:

- **Write timestamp** (microseconds) lets Cassandra pick the winning version of each cell.
- **TTL** (seconds) determines when the live version expires.
- **Arriving later over the network** does not guarantee a higher write timestamp.
- **A longer TTL does not make a write win**; a mutation with TTL 3600 and a lower timestamp than the current version may fail to change the readable value.

Logical example:

| Mutation | Value | Write timestamp | TTL |
|---|---|---:|---:|
| A | `ONLINE` | 300 | 60 seconds |
| B | `OFFLINE` | 250 | No TTL |
| C | `BUSY` | 350 | 30 seconds |

If these values reconcile before C expires, **C** has the highest timestamp and wins. When C expires, the older value B **does not automatically reappear** as a fallback, because the expired value is covered by deletion metadata/tombstones per Cassandra semantics.

### 10.1. TTL Is Not Event Time

Suppose an event has `captured_at` at 10:00, but is ingested into Cassandra at 11:00 with a 60-second TTL. By default, TTL counts from **when the mutation is written**, not "`captured_at` + 60", because Cassandra does not read business columns to compute expiration.

If the business rule is "expire at absolute time 10:01", by 11:00 the data is already past due and **should not be ingested only to stay live for another 60 seconds**. The application must compare event time against the deadline before writing, or use a different retention/batch strategy.

### 10.2. Retries Can Unintentionally Extend Lifespan

A request sends a TTL 120 mutation and times out; the application retries after 30 seconds. If the retry is accepted as a new write with a new timestamp, TTL may be recomputed, pushing the deadline later than the original request intended.

Therefore, in token/lease/notification problems:

- Clarify whether TTL is a **duration from the successful write** or an absolute deadline from the event.
- Attach an **operation ID** and handle idempotency if retries must preserve the original business deadline.
- Do not allow clients to arbitrarily stretch/shrink TTLs without bounds.
- Never rely on TTL alone as a distributed lock with strong guarantees under contention, network partitions, or clock skew.

### 10.3. Clock Skew and TTL

TTL relies on Cassandra's clock mechanics; skewed node clocks can make expiration timing unpredictable, especially across multiple replicas. Run **NTP/chrony** synchronization and monitor clock drift.

Using custom write timestamps **does not solve** clock skew or business deadlines. On the contrary, timestamps far in the future can block legitimate future updates from winning.

## 11. TTL Expiration Creates Tombstones — Gone from SELECT, Not Necessarily Reclaimed

### 11.1. Lifecycle of TTL Data

```mermaid
flowchart TD
    A["INSERT/UPDATE with TTL"] --> B["Live regular value"]
    B --> C["Expiration reached"]
    C --> D["Value read as expired/tombstone"]
    D --> E["gc_grace_seconds and safety conditions"]
    E --> F["Compaction/garbage collection"]
    F --> G["SSTable may reclaim disk space"]
    H["Offline replica or older data in other SSTables"] --> E
```

At C, **normal SELECT queries stop returning the expired value**. However, SSTables are immutable files; Cassandra can only drop physical data during compaction when safe to do so without letting older versions/tombstones corrupt state.

### 11.2. `gc_grace_seconds` Is Not "10 Extra Days of TTL"

`gc_grace_seconds` is the grace period during which **tombstones** can be retained so replicas and repair avoid resurrecting old data. The traditional Cassandra table default is **864000 seconds (10 days)**.

This does **not** mean a 120-second TTL notice remains readable for 10 more days. After TTL, it is **logically expired**; `gc_grace_seconds` governs deletion-metadata retention and purge safety.

Do not arbitrarily lower `gc_grace_seconds` to "reclaim disk faster". If a replica stays offline too long and tombstones vanish before repair/sync, old data can **resurrect (zombie data)**.

### 11.3. Expired SSTables Are Not Always Dropped Immediately

Even after both TTL and grace have elapsed, an SSTable may still hold old data that must shadow/be shadowed by tombstones or overlap with other SSTables. Cassandra checks safety conditions before dropping them.

So if a 30-day TTL table uses more disk than expected, measure:

- SSTable sizes and timestamp distributions.
- Compaction strategy, compaction status, and disk headroom.
- Tombstone ratio, expired SSTables, and overlap.
- TTL lengths and whether **non-TTL** columns share the same partition/SSTable.
- Repair/hint status and any previously offline replicas.

**Do not immediately conclude "TTL isn't working" just because disk usage hasn't dropped.** First check `TTL(column)` and whether `SELECT` sees live values; then inspect compaction and reclamation.

## 12. Designing TTL at Scale and Compaction Strategies

### 12.1. Do Not Mix Temporary and Durable Data Arbitrarily

The `heartbeats_by_device` table demonstrates combining a durable `device_name` column with temporary `online_status`. This makes sense for small per-device data; at massive scale, mixing different lifespans in the same partition/SSTable can hinder tombstone reclamation.

One design alternative is separating:

- A durable, rarely changing device metadata table.
- A short-TTL temporary online-status table with a matching read path.
- A time-bucketed historical events table by day with clear retention.

In exchange, the application maintains multiple read models and must define consistency across them. Do not split tables mechanically; measure write/read loads and query needs.

### 12.2. `TimeWindowCompactionStrategy` (TWCS)

**TWCS** is a common choice for **time-series/TTL** workloads when writes arrive roughly in chronological order with fairly uniform retention. It groups SSTables by time windows so that when an entire window expires, Cassandra can drop SSTables much more efficiently.

Illustrative example of a new table with a 1-day TTL:

```sql
CREATE TABLE IF NOT EXISTS sdc_ttl_lab.metrics_by_device_day (
    device_id uuid,
    metric_day date,
    sample_at timestamp,
    metric_name text,
    metric_value double,
    PRIMARY KEY ((device_id, metric_day), sample_at, metric_name)
) WITH CLUSTERING ORDER BY (sample_at DESC, metric_name ASC)
  AND default_time_to_live = 86400
  AND compaction = {
      'class': 'TimeWindowCompactionStrategy',
      'compaction_window_unit': 'DAYS',
      'compaction_window_size': '1'
  };
```

**This is for discussion only**, not a universal production recommendation for every Cassandra 5.0 table. Choosing TWCS, UCS, or another strategy must be based on server version, write patterns, TTLs, data sizes, and benchmarks.

Scenarios that hinder TWCS SSTable drops:

- Writing very old data into open windows (out-of-order backfills).
- Repeatedly updating old rows days later.
- Mixing very long TTLs, very short TTLs, and non-TTL data.
- SSTable overlap blocking drops.
- Missing repairs or tombstone spikes from frequent deletes/overwrites.

### 12.3. Pagination and Query Access Patterns Must Still Be Right

A telemetry table keyed by `device_id` and `metric_day` supports partition/bucket reads. However, `TTL 86400` **does not make** an unfiltered `SELECT * FROM metrics_by_device_day` cheap. That query can still scan numerous partitions, SSTables, and tombstones.

`LIMIT 20` only caps returned rows; `pageSize(20)` only caps the target rows per network round-trip. Neither replaces **proper partition key design** and tombstone management.

## 13. Observing TTL and Tombstones in Real Environments

### 13.1. From `cqlsh`

Inspection commands you can run against the lab keyspace:

```sql
DESCRIBE TABLE sdc_ttl_lab.notices_by_id;
DESCRIBE TABLE sdc_ttl_lab.retained_events_by_id;

SELECT notice_id, message,
       TTL(message) AS remaining,
       WRITETIME(message) AS write_ts
FROM sdc_ttl_lab.notices_by_id
WHERE notice_id = 11111111-1111-1111-1111-111111111111;
```

Interpreting `remaining`:

- **Positive integer:** value is live and has a TTL.
- **`null` with a live value:** column has no TTL.
- **`null` with a null value / missing row:** column may be absent or expired.
- **Row not found:** data may have expired/been deleted, or key does not exist; do not conclude from a single SELECT alone.

`WRITETIME(message)` helps inspect the write timestamp of a live value; it is not a historical audit log of all TTLs and deletions.

### 13.2. From Cassandra Nodes and Metrics

You can inspect:

```bash
nodetool tablestats sdc_ttl_lab.notices_by_id
nodetool tablestats sdc_ttl_lab.metrics_by_device_day
```

With operational access, inspect metrics such as:

| Group | Signal to Analyze |
|---|---|
| **Tombstones per read** | Reads have to skip many expired/deleted values |
| **Tombstone warnings/failures** | Queries encounter too many tombstones; check TTL/deletes/partitions |
| **SSTable count / disk usage** | Expired data remains in SSTables due to compaction/overlap |
| **Compaction pending / throughput** | System cannot keep up with compacting eligible data |
| **Read latency p95/p99** | Cost of skipping tombstones in partition/range queries |
| **Write/update rate** | High TTL refresh frequency may generate many versions/tombstones |
| **Repair/replica health** | Safety for tombstone purging, especially with previously offline nodes |

`nodetool tablestats` reports **per-node statistics**, not a cluster-wide `COUNT(*)`. Exact metric names may vary across Cassandra versions and monitoring stacks.

### 13.3. Controlled Tracing

In test environments, you can use:

```sql
TRACING ON;

SELECT notice_id, message, TTL(message)
FROM sdc_ttl_lab.notices_by_id
WHERE notice_id = 11111111-1111-1111-1111-111111111111;

TRACING OFF;
```

Tracing adds overhead, so do not enable it indiscriminately in production. When troubleshooting "TTL not expiring", check CQL/`InsertOptions`/`UpdateOptions` before tuning compaction settings.

## 14. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| "`USING TTL 60` means 60 milliseconds." | TTL is measured in **seconds**. |
| "A CQL `timestamp` column is TTL." | `timestamp` stores a business point in time; TTL is expiration metadata on a value. |
| "TTL lives on the primary key." | Primary keys identify rows/partitions; you cannot call `TTL(primary_key)`. |
| "Setting TTL on one column deletes the whole entity when it expires." | Other columns may remain live. |
| "`UPDATE ... USING TTL 60` changes TTL for every column in the row." | TTL applies only to the values written in that mutation. |
| "`ttl(Duration.ofMinutes(2))` passes `2`." | Spring Data converts `Duration` to **seconds** per the API. |
| "`CassandraTemplate.update(entity, options)` only updates changed Java fields." | Never assume this; verify which fields the mapper actually writes. |
| "`USING TTL 0` deletes the value immediately." | It **removes TTL** from newly written values; it is not `DELETE`. |
| "No `USING TTL` means permanent by default." | If the table sets `default_time_to_live`, the default policy still applies. |
| "Changing default TTL updates deadlines for all old data." | It is not a retroactive full-table rewrite. |
| "Once TTL expires, SSTables disappear immediately." | Values expire logically; tombstones/compaction govern physical reclamation. |
| "`gc_grace_seconds` adds extra seconds to visible TTL." | No. It governs tombstone retention, not how long values stay live. |
| "Lowering `gc_grace_seconds` to 0 is always optimal." | Can cause zombie data when repair/replicas fall behind; evaluate operationally. |
| "Retrying a TTL write never shifts the deadline." | A retry with a new timestamp can reset TTL. |
| "Setting TTL makes a `SELECT` without `WHERE` fast." | Queries must still respect partition keys, clustering, and tombstone costs. |

## 15. Practice Exercises

### Exercise 1 — Unit Check

An endpoint receives `ttlMillis = 120000`, but the code calls:

```java
InsertOptions options = InsertOptions.builder()
    .ttl(ttlMillis)
    .build();
```

**Question:** How long is the value retained?

**Answer:** `ttl(int)` expects **seconds**, so 120000 means roughly 33 hours and 20 minutes, not two minutes. Convert accurately to seconds or use `ttl(Duration.ofMinutes(2))` along with validation.

### Exercise 2 — Two Columns, Two Policies

In `heartbeats_by_device`:

```text
device_name  = Sensor A, no TTL
online_status = ONLINE, 60-second TTL
last_seen_at = current time, 60-second TTL
```

After 70 seconds with no other mutations, what does `SELECT` return?

**Answer:** `device_name` remains; `online_status` and `last_seen_at` have logically expired.

### Exercise 3 — Does New TTL Stack?

Column `online_status` has 10 seconds left and receives a new `UPDATE ... USING TTL 45` with a winning timestamp.

**Question:** Is the new TTL 10+45 or ~45?

**Answer:** Roughly **45 seconds from the new mutation**, not added onto the remaining time.

### Exercise 4 — Fixing Spring Data Code

Write a service using:

```java
InsertOptions.builder().ttl(Duration.ofMinutes(5)).build()
```

and calling `CassandraTemplate.insert(entity, options)`. Inspect the returned `EntityWriteResult<T>`. Why does `wasApplied() == true` on an unconditional INSERT not prove the row was newly and uniquely created?

### Exercise 5 — `UpdateOptions` or Targeted CQL?

An entity has `device_name`, `online_status`, and `last_seen_at`. Only `online_status`/`last_seen_at` should expire.

**Task:** Compare:

- `template.update(entity, UpdateOptions.builder().ttl(60).build())`.
- `UPDATE ... USING TTL 60 SET online_status = ?, last_seen_at = ? WHERE device_id = ?`.

**Guided Answer:** Targeted CQL explicitly identifies the two columns being written. An entity update may write additional fields depending on the mapper and should not be assumed safe for selective TTL without verification.

### Exercise 6 — `default_time_to_live`

A table has `default_time_to_live = 3600`. One INSERT omits TTL; another uses `USING TTL 120`; a third uses `USING TTL 0`.

**Question:** What are the expirations of the three new mutations?

**Answer:** Respectively **3600 seconds**, **120 seconds**, and **no TTL** for the written values, assuming they are accepted under CQL rules and no other mutations interfere.

### Exercise 7 — When TTL Expires

After TTL 120, `SELECT` no longer finds the notice, yet `nodetool tablestats` still reports large disk/SSTable sizes.

**Question:** Does this prove TTL failed?

**Answer:** No. The values may have logically expired while tombstones/SSTables have not yet been compacted and physically reclaimed.

### Exercise 8 — Refresh and Retries

A service writes online status with TTL 60; due to a timeout, it retries 40 seconds later. State two risks when the business requirement is an **absolute deadline** rather than "60 seconds from the last write".

**Hint:** The retry can shift the deadline forward; competing writers/timestamps can yield out-of-order outcomes. You may need to store a business expiry deadline and handle idempotency.

### Exercise 9 — Telemetry Data Problem

A table receives millions of samples/day with a 30-day TTL and occasionally updates old samples weeks later. Choose bucketing, compaction strategy, and a tombstone monitoring plan. Explain why **TWCS is not automatically optimal** if late writes or mixed expirations occur frequently.

### Exercise 10 — Write Your Own Test

Write an integration test against a Cassandra test cluster:

1. Write a notice with `TTL 5`.
2. Immediately read `TTL(message)`; accept a value **close to 5**, not strictly 5.
3. Use bounded polling to wait until `SELECT` returns no live value.
4. Verify a durable column in a separate table still exists.
5. Never run short-TTL tests against production and never rely on millisecond-exact `sleep` timing.

## 16. Self-Check Questions

1. **What unit does CQL TTL use?** Seconds.
2. **What does `InsertOptions.builder().ttl(int)` take?** Number of seconds the written values remain live.
3. **Is `ttl(Duration)` available in Spring Data Cassandra 4.5?** Yes; the builder converts the duration into seconds.
4. **Does `UpdateOptions.ttl(60)` alter the whole row without rewriting values?** No; it applies to the mutation executed by the mapper.
5. **Which statements accept `USING TTL`?** `INSERT` and `UPDATE`.
6. **Can you call `TTL(primary_key_column)`?** No.
7. **What is `TTL(column)`?** Remaining seconds of a live value that has a TTL.
8. **Does `TTL(column) = null` always mean permanent data?** No; the column could be absent or expired.
9. **Where does `default_time_to_live` live?** As a CQL table property.
10. **Does an explicit TTL override default TTL?** Yes, for the newly written values.
11. **What does `USING TTL 0` do?** Removes expiration on the newly written values, overriding default TTL in modern CQL.
12. **Does changing default TTL rewrite TTLs on all existing data?** No.
13. **Does TTL expiration immediately delete bytes from disk?** No; tombstones and compaction remain involved.
14. **Does `gc_grace_seconds` extend how long a value stays live?** No.
15. **Can TTL fix a full-table scan query?** No.
16. **How do you set TTL only on `online_status` while preserving `device_name`?** Use a mutation writing only `online_status`, e.g., CQL `UPDATE ... USING TTL ... SET online_status = ...`.
17. **Can a lower write timestamp cause a TTL refresh to have no effect?** Yes; it must win LWW.
18. **Can retrying a TTL write shift the deadline?** Yes, depending on the mutation/timestamp and whether it applies.
19. **When should you consider TWCS?** For suitable time-series/TTL workloads evaluated against real write patterns and compaction behavior.
20. **What must be verified before reducing `gc_grace_seconds`?** Replica health, repair cadence, offline duration, tombstone lifecycle, and zombie data risk.

## 17. Summary

- **TTL** is a lifespan in **seconds** for written CQL values, distinct from write timestamps in **microseconds**.
- Use **`INSERT ... USING TTL n`** and **`UPDATE ... USING TTL n`** for targeted TTLs; `TTL(column)` lets you inspect remaining lifespan of live values.
- In **Spring Data Cassandra 4.5**, **`InsertOptions.builder().ttl(int/Duration)`** and **`UpdateOptions.builder().ttl(int/Duration)`** pass TTL policies to **CassandraTemplate**. Entity updates can touch multiple columns: understand the mapper before applying selective TTL.
- **`default_time_to_live`** is a table policy; `USING TTL n` overrides it per mutation, and **`USING TTL 0`** removes TTL for newly written values.
- **TTL 0 is not DELETE**; unwritten columns keep their old TTLs, and tombstones from expired values are not immediately erased.
- Once TTL expires, data becomes unreadable, while **tombstones, `gc_grace_seconds`, and compaction** determine when physical space is safely reclaimed.
- Watch out for **clock skew, retries, LWW, per-column TTL**, partition keys, TWCS/workload fit, and tombstone metrics; TTL never replaces query-driven modeling or concurrency safeguards.
- Verify with **cqlsh, `TTL(column)`, `WRITETIME(column)`, integration tests, and metrics**, avoiding assumptions based solely on absolute wall-clock logs or disk size.

## References

1. [Apache Cassandra — CQL Data Manipulation](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/dml.html): `INSERT`/`UPDATE USING TTL`, TTL=0, `TTL(column)`, `WRITETIME(column)`, and mutation semantics.
2. [Apache Cassandra — CQL Changes](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/changes.html): CQL 3.4.2 milestone for handling explicit TTL 0 when a table has `default_time_to_live`.
3. [Apache Cassandra — CREATE TABLE](https://cassandra.apache.org/doc/stable/cassandra/reference/cql-commands/create-table.html): `default_time_to_live`, TTL limits, `gc_grace_seconds`, and expiration time warnings.
4. [Apache Cassandra — ALTER TABLE](https://cassandra.apache.org/doc/stable/cassandra/reference/cql-commands/alter-table.html): changing table-level default policies.
5. [Apache Cassandra — Tombstones](https://cassandra.apache.org/doc/stable/cassandra/managing/operating/compaction/tombstones.html): expiration, tombstones, and why deletion markers are needed in distributed clusters.
6. [Apache Cassandra — Compaction Overview](https://cassandra.apache.org/doc/stable/cassandra/managing/operating/compaction/overview.html): TTL/tombstones, SSTables, and safe purge conditions.
7. [Apache Cassandra — TimeWindowCompactionStrategy](https://cassandra.apache.org/doc/stable/cassandra/managing/operating/compaction/twcs.html): performance with time-series and TTL data.
8. [Spring Data Cassandra 4.5 — InsertOptions.Builder](https://docs.spring.io/spring-data/cassandra/docs/4.5.x/api/org/springframework/data/cassandra/core/InsertOptions.InsertOptionsBuilder.html): `ttl(int)` and `ttl(Duration)`.
9. [Spring Data Cassandra 4.5 — UpdateOptions.Builder](https://docs.spring.io/spring-data/cassandra/docs/4.5.x/api/org/springframework/data/cassandra/core/UpdateOptions.UpdateOptionsBuilder.html): `ttl(int)`, `ttl(Duration)`, and write options.
10. [Spring Data Cassandra 4.5 — CassandraTemplate](https://docs.spring.io/spring-data/cassandra/docs/4.5.x/api/org/springframework/data/cassandra/core/CassandraTemplate.html): `insert(entity, options)`, `update(entity, options)`, and mapping.
11. [Spring Data Cassandra — Template / Persisting Entities](https://docs.spring.io/spring-data/cassandra/reference/cassandra/template.html): entity operations and write options.
12. [Apache Cassandra Java Driver 4.19 — Prepared Statements](https://apache.github.io/cassandra-java-driver/4.19.0/core/statements/prepared/): bind markers, typed values, and statement reuse.
