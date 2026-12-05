# Column Value TTL and Table `default_time_to_live`

## 1. What Problem Does TTL Solve in Spring Data Cassandra?

Apache Cassandra is commonly used for events, notifications, sessions, telemetry, or data with a limited lifespan. For example:

- In-app notifications only need to be kept for **7 days**.
- A temporary result for processing a request should only exist for **15 minutes**.
- An event table has a **30-day** data retention policy, after which the application should no longer read it back as active data.
- A sensitive attribute needs to expire earlier than other attributes in the same row.

In **Spring Data Cassandra**, TTL can be written via CQL, the Java Driver, or Spring Data write APIs. However, what matters is not just calling a `ttl(...)` method, but understanding **which object actually has an expiration**, **which operations extend the expiration**, and **what happens inside Cassandra when the expiration ends**.

TTL (*time to live*) is a lifespan measured in **seconds**, attached to written data. When TTL expires, the corresponding value is treated by Cassandra as logically deleted. TTL expiration **does not mean immediate physical deletion from SSTables**.

This lesson belongs to the **TTL and tombstones** chapter of the `SPRING_DATA_CASSANDRA` module. After this lesson, you should be able to:

1. Distinguish TTL applied to **column/cell values** from the **table's** `default_time_to_live`.
2. Write and read CQL statements `INSERT ... USING TTL`, `UPDATE ... USING TTL`, `ALTER TABLE ... WITH default_time_to_live`, and `TTL(column)`.
3. Accurately predict the expiration of **re-written columns** compared to **untouched columns**.
4. Understand why a row may end up with only partial values left, and why TTL creates tombstones that affect read performance.
5. Set TTL from Spring Data Cassandra or the Java Driver without confusing it with consistency level, paging, or data cleanup policies.
6. Build tests and operational workflows aligned with replication, read repair/repair, compaction, and data retention requirements.

**Limitation to remember:** Cassandra is a distributed database. TTL does not provide multi-row transactions, does not guarantee immediate erasure across all replicas/snapshots, and does not replace query-driven table design.

## 2. Getting Three Concepts Right: Cell TTL, Table Default TTL, and Tombstone

### 2.1. TTL Is Actually Attached to Written Values

Consider a row with a primary key and two data columns:

```text
PRIMARY KEY = (account_id, notification_id)

title       = "Order delivered"      (1 hour TTL remaining)
seen_at     = 2026-11-25 10:00Z      (2 hours TTL remaining)
```

Although both columns are in the same row, they can have **different expiration times** if they were written at different times or in different statements.

| Component | Does it have TTL under normal writes? | Meaning |
| --- | --- | --- |
| Partition key | Not assigned a TTL like a regular data cell. | Identifies the partition/routing path. |
| Clustering columns | Not assigned a TTL like a regular data cell. | Identifies and orders rows within a partition. |
| Regular columns (`title`, `body`, `seen_at`) | Yes. | Each written value can expire according to its effective TTL. |
| Columns omitted from a write statement | Not automatically altered in TTL by that statement. | Keep their previous TTL and data unless changed by another mutation. |
| Values deleted via `DELETE` or `SET column = null` | Marked as deleted using the tombstone mechanism. | Not equivalent to "setting TTL to 0". |

Saying "row TTL" is sometimes convenient in conversation, but for accurate debugging you must understand that TTL is attached to **written values**. When all live data carrying meaning in a row has expired, the row may no longer appear in `SELECT` results, even though the primary key identified data that once existed.

### 2.2. `default_time_to_live` Is a Write-Time Default

The table property `default_time_to_live` specifies the default TTL, in **seconds**, for newly written values when no matching explicit TTL is provided in the statement.

Example:

```sql
CREATE TABLE learning.notifications_by_account_day (
    account_id uuid,
    notification_day date,
    sent_at timestamp,
    notification_id uuid,
    title text,
    body text,
    seen_at timestamp,
    PRIMARY KEY (
        (account_id, notification_day),
        sent_at,
        notification_id
    )
) WITH CLUSTERING ORDER BY (
    sent_at DESC,
    notification_id ASC
)
AND default_time_to_live = 604800;
```

`604800` seconds equals **7 days**. If you execute an `INSERT` without `USING TTL`, the written data columns receive the default TTL of 7 days.

This does **not** mean the database wipes the entire partition at midnight, nor that changing the table property automatically resets the TTL of all historical values.

### 2.3. Tombstones Are Logical Deletion Markers, Not Meaningless Junk Rows

When data expires via TTL, Cassandra must ensure that a replica still holding an older copy does not cause the data to reappear after synchronization. Therefore, expired data enters a **tombstone/logical deletion** lifecycle and is only physically purged when eligible.

```mermaid
flowchart LR
    A["Write column value<br/>TTL = 3600 seconds"] --> B["Within TTL<br/>SELECT returns value"]
    B --> C["TTL expires"]
    C --> D["Value no longer live<br/>logical tombstone"]
    D --> E["Eligible for purging<br/>gc_grace + replica safety"]
    E --> F["Compaction can<br/>physically remove data"]
```

**Expired columns are no longer returned as live data**, but bytes on disk, tombstones, and copies/backups may still exist afterward. Do not treat TTL as a promise of "complete physical deletion down to the exact second".

## 3. Preparing Query-Driven CQL Tables

For practice, let's use a model that **reads notifications for a single account by day**, rather than scanning all notifications across the cluster.

### 3.1. Keyspace for a Single-Node Learning Environment

```sql
-- Example single node in data center dc1; RF=1 is for lab use only.
CREATE KEYSPACE IF NOT EXISTS learning
WITH replication = {
    'class': 'NetworkTopologyStrategy',
    'dc1': 1
};
```

For production clusters with RF=3 or multiple DCs, configure replication according to the actual topology. Changing TTL alone does not increase RF, does not select a consistency level, and does not make an RF=1 keyspace fault-tolerant against node loss.

### 3.2. Table with a 7-Day Default TTL

```sql
CREATE TABLE IF NOT EXISTS learning.notifications_by_account_day (
    account_id uuid,
    notification_day date,
    sent_at timestamp,
    notification_id uuid,
    title text,
    body text,
    seen_at timestamp,
    PRIMARY KEY (
        (account_id, notification_day),
        sent_at,
        notification_id
    )
) WITH CLUSTERING ORDER BY (
    sent_at DESC,
    notification_id ASC
)
AND default_time_to_live = 604800;
```

Key model:

| Column | Role | Why is it needed? |
| --- | --- | --- |
| `account_id` | Partition key component | Reads only data for a specific account. |
| `notification_day` | Partition key component | Buckets data by day, avoiding an unbounded historical partition. |
| `sent_at` | First clustering column, descending | Displays newest notifications first and supports time-range queries. |
| `notification_id` | Second clustering column | Distinguishes notifications sharing the same millisecond timestamp. |
| `title`, `body` | Regular columns | Have TTL per write. |
| `seen_at` | Regular column, nullable | Can be written and expire at a separate time. |

**Key takeaway:** TTL does not alter the primary key. After expiration, querying by `(account_id, notification_day)` still routes to the corresponding partition and may have to process tombstones.

### 3.3. Sample Data

```sql
INSERT INTO learning.notifications_by_account_day (
    account_id, notification_day, sent_at, notification_id,
    title, body
) VALUES (
    aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa,
    '2026-11-25',
    '2026-11-25T09:00:00.000Z',
    bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb,
    'Order delivered',
    'Order 123 has been completed'
);
```

There is no `USING TTL` in this statement, so `title` and `body` use the **default TTL of 604800 seconds** at write time. `seen_at` is not written so its value does not exist yet; do not mistakenly assume that a non-existent `null` value has a 7-day TTL.

Read query:

```sql
SELECT sent_at, notification_id, title, body, seen_at
FROM learning.notifications_by_account_day
WHERE account_id = aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa
  AND notification_day = '2026-11-25'
LIMIT 50;
```

Note that `notification_day` is a date computed by the application according to business rules; it does not automatically determine the TTL expiration of columns.

## 4. Statement-Level TTL with `INSERT USING TTL`

### 4.1. Specifying a Lifespan for Written Values

Add a notification that only needs to live for **1 hour**:

```sql
INSERT INTO learning.notifications_by_account_day (
    account_id, notification_day, sent_at, notification_id,
    title, body
) VALUES (
    aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa,
    '2026-11-25',
    '2026-11-25T10:00:00.000Z',
    cccccccc-cccc-cccc-cccc-cccccccccccc,
    'Discount code',
    'Offer expiring soon'
) USING TTL 3600;
```

`USING TTL 3600` attaches a **3600-second** TTL to the column values written in the statement, instead of using the table's 7-day default. It does not turn the partition key into a column with an arbitrary TTL.

The value `3600` is a **relative lifespan**, not a Unix timestamp or milliseconds. Do not pass `Duration.toMillis()` into CQL `TTL` when seconds are required.

### 4.2. Comparing Two Rows in the Same Partition

| Row | Write method | Effective TTL at write time |
| --- | --- | --- |
| 09:00 notification | `INSERT` without `USING TTL` | Table default 604800 seconds. |
| 10:00 notification | `INSERT ... USING TTL 3600` | 3600 seconds for the written values. |

Two rows in the same partition **do not necessarily expire at the same time**.

If the business rule says "keep all notifications until the end of Saturday in Vietnam time", simply setting `604800` on each write **does not fulfill** that requirement: notifications written at 08:00 and 22:00 will expire at two different times. You must calculate the expiration policy from the desired calendar deadline to determine the remaining TTL, or design an appropriate retention workflow.

### 4.3. A Write Statement's TTL Is Not a Partition-Wide TTL

Even when an `INSERT` contains multiple columns, the TTL affects **the values written in that statement**. It does not:

- Automatically apply to all other rows in the same partition.
- Extend unwritten columns of an existing row.
- Change the expiration of data stored in other tables.
- Physically delete data immediately when the application checks for expiration.

If parts of the content have different retention values, consider splitting them into separate tables rather than repeatedly overwriting per-column TTLs within the same entity.

## 5. `UPDATE USING TTL`: Only Updated Columns Receive the New TTL

Suppose the 10:00 notification has `title` and `body` with a 1-hour TTL. The user opens the notification and the application wants to write `seen_at` with a **2-hour** lifespan:

```sql
UPDATE learning.notifications_by_account_day
USING TTL 7200
SET seen_at = '2026-11-25T10:15:00.000Z'
WHERE account_id = aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa
  AND notification_day = '2026-11-25'
  AND sent_at = '2026-11-25T10:00:00.000Z'
  AND notification_id = cccccccc-cccc-cccc-cccc-cccccccccccc;
```

**Expected semantic outcome:**

- `seen_at` receives a TTL of **7200 seconds** from the new write.
- `title` keeps its TTL of **3600 seconds from the most recent `title` write**.
- `body` keeps its TTL of **3600 seconds from the most recent `body` write**.
- The primary key components still identify the same row.

```mermaid
flowchart TD
    A["INSERT title, body<br/>TTL 3600"] --> B["title and body are live"]
    B --> C["UPDATE seen_at<br/>TTL 7200"]
    C --> D["seen_at gets new expiration"]
    C --> E["title/body keep old expiration"]
    E --> F["After 1 hour: title/body may expire"]
    D --> G["After 2 hours from UPDATE: seen_at expires"]
```

Consequently, **a row may temporarily have only `seen_at` without `title`/`body`**. If the UI assumes every existing notification must have a `title`, this violates the business contract even though the CQL is completely valid.

### 5.1. Rewriting the Same Column Changes That Column's TTL

Example rewriting `title`:

```sql
UPDATE learning.notifications_by_account_day
USING TTL 1800
SET title = 'Offer extended'
WHERE account_id = aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa
  AND notification_day = '2026-11-25'
  AND sent_at = '2026-11-25T10:00:00.000Z'
  AND notification_id = cccccccc-cccc-cccc-cccc-cccccccccccc;
```

Here, the new `title` value will have a TTL of 1800 seconds (assuming the mutation wins under Cassandra's conflict resolution rules). `body` and `seen_at` **are not extended**.

If the business requires an **entire** notification to be extended whenever a user views it, you must design an intentional write operation covering all values to be extended, or change the data model. Rewriting individual columns across multiple requests can cause inconsistent TTL states and increase mutations/tombstones.

### 5.2. Writing Without `USING TTL` When the Table Has a Default TTL

On a table with `default_time_to_live = 604800`, the statement:

```sql
UPDATE learning.notifications_by_account_day
SET body = 'Updated content'
WHERE account_id = aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa
  AND notification_day = '2026-11-25'
  AND sent_at = '2026-11-25T10:00:00.000Z'
  AND notification_id = cccccccc-cccc-cccc-cccc-cccccccccccc;
```

uses the **default 7-day TTL for the newly written `body` value**, because this statement specifies no explicit TTL. It **does not automatically extend** the TTL of `title` or `seen_at`.

A new write can make one column outlive all other columns in the same row. That is why when data shares a common lifecycle, you must review **every write path**, including repositories, templates, backfill jobs, and direct CQL.

## 6. `default_time_to_live`: Table Default, Not a One-Time Bulk Purge

### 6.1. Creating Tables With or Without a Default TTL

Two common configurations:

```sql
-- Default with expiration: 7 days.
CREATE TABLE IF NOT EXISTS learning.retained_messages (
    message_id uuid PRIMARY KEY,
    content text
) WITH default_time_to_live = 604800;

-- Default WITHOUT TTL.
CREATE TABLE IF NOT EXISTS learning.permanent_messages (
    message_id uuid PRIMARY KEY,
    content text
) WITH default_time_to_live = 0;
```

`default_time_to_live = 0` means **no default TTL**. It does not prevent the application from using `INSERT ... USING TTL` for values that need to expire.

The property's default value when omitted is normally `0`; declaring it explicitly in the lesson makes it easy to contrast with the 7-day retention table example.

### 6.2. Changing Default TTL with `ALTER TABLE`

Suppose the new policy changes from 7 days down to 3 days:

```sql
ALTER TABLE learning.notifications_by_account_day
WITH default_time_to_live = 259200;
```

`259200` seconds is **3 days**. This changes the **default policy for subsequent writes**; do not assume all previously written cells are automatically backfilled with the new TTL or collectively renewed/deleted.

| Scenario | Expected TTL |
| --- | --- |
| Cell written before table change, already had 7-day TTL | Retains the expiration attached to the old value until updated/overwritten or expired. |
| New cell written after table change, statement without `USING TTL` | Uses the new 3-day default. |
| New cell written after table change, statement with `USING TTL 600` | Uses the explicit 600-second TTL. |
| Cell not written during a new UPDATE | Does not change TTL just because another column was updated. |

**Changing `default_time_to_live` is not a retention migration on historical data.** If you need to delete/expire old data according to the new policy, you need a separate plan, write/tombstone load measurement, replica/repair checks, and a rollback strategy.

### 6.3. How to Inspect Table Properties

In `cqlsh`:

```text
DESCRIBE TABLE learning.notifications_by_account_day;
```

Look for the `default_time_to_live` property in the printed DDL. When using another tool, you can inspect the cluster schema metadata via the driver. Do not infer default TTL from Java annotations if the table is managed outside the application.

## 7. Explicit TTL vs. Table Default: Precedence Rules

There are three cases to remember:

| Table Setting | Write Statement | Typical Effective TTL |
| --- | --- | --- |
| `default_time_to_live = 0` | No `USING TTL` | No TTL; value can persist until another mutation replaces/deletes it. |
| `default_time_to_live = 604800` | No `USING TTL` | Default 604800 seconds on newly written values. |
| `default_time_to_live = 604800` | `USING TTL 3600` | Explicit 3600-second TTL for values in the statement. |
| `default_time_to_live = 0` | `USING TTL 3600` | Explicit 3600-second TTL. |
| `default_time_to_live = 604800` | `USING TTL 0` | Writes without TTL expiration under CQL's TTL=0 interpretation; verify on your running version. |

`USING TTL 0` expresses **applying no TTL** to the values written in the statement on CQL versions supporting this semantics, unlike **omitting `USING TTL`** when the table has a default TTL.

Example to verify in the lab:

```sql
INSERT INTO learning.retained_messages
(message_id, content)
VALUES (
    11111111-1111-1111-1111-111111111111,
    'Keep as exception'
) USING TTL 0;
```

Use `TTL(content)` to verify, **do not guess** from the option name. Certain version combinations, configuration limits, and system setups may require special checks; confirm the behavior on your project's Cassandra/driver version before relying on TTL=0 as a long-term retention mechanism in a table with a default expiration.

**Modeling recommendation:** If many values must live permanently while most others have a TTL, a separate table with `default_time_to_live = 0` is usually clearer and easier to control than mixing many TTL=0 exceptions in the same table.

## 8. Reading Remaining TTL with `TTL(column)` and `WRITETIME(column)`

Cassandra allows querying metadata attached to column values:

- `TTL(column)`: the **remaining** lifespan, in seconds, for a value with an active TTL.
- `WRITETIME(column)`: the write timestamp of the column value, typically in **microseconds** at the CQL write-time level.

Example:

```sql
SELECT
    notification_id,
    title,
    TTL(title) AS ttl_title_seconds,
    WRITETIME(title) AS title_write_timestamp,
    body,
    TTL(body) AS ttl_body_seconds,
    seen_at,
    TTL(seen_at) AS ttl_seen_seconds
FROM learning.notifications_by_account_day
WHERE account_id = aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa
  AND notification_day = '2026-11-25'
LIMIT 20;
```

### How Should the Results Be Interpreted?

- The displayed TTL **decreases over time**; it is not the originally configured number of seconds.
- For a column that has a value **without a TTL**, `TTL(column)` typically returns `null`, not an infinite number.
- For a column that **has no value yet** or has expired, the read may also return `null`/no row. Therefore, do not use `TTL(column) IS NULL` alone to distinguish among "absent", "non-expiring", and "expired".
- `WRITETIME` helps debug mutation timestamps, but it **is not** an absolute expiration time; for retention contracts, you must know both the TTL and the write time.
- Do not call `TTL()` or `WRITETIME()` on primary key columns as if they were regular cells.
- Do not use these functions as query predicates across all columns to scan data; they are primarily observation/debugging tools for read values.

### Timeline Illustration

Assuming no other mutations, at relative milestones:

| Time | `title` | `body` | `seen_at` |
| --- | --- | --- | --- |
| `t0`: INSERT 1h | TTL ~3600 | TTL ~3600 | No value yet |
| `t0 + 15 min`: UPDATE `seen_at` 2h | TTL ~2700 | TTL ~2700 | TTL ~7200 |
| `t0 + 60 min` | May have expired | May have expired | ~4500 seconds left |
| `t0 + 135 min` | Expired | Expired | Approaching expiration |
| After all live data expires | Value not visible | Value not visible | Value not visible |

This is a **relative calculation model**: actual results depend on write timing, second-level granularity, node clocks, latency, and other mutations. Use a lab with short TTLs to observe behavior, rather than treating an illustrative table as an absolute timing standard.

## 9. TTL Is Not the Same as a Business "Expiration Date"

### 9.1. TTL Is Relative, `expiresAt` Is Absolute

These two policies are different:

- **"Each notification lives 7 days from when it was written"**: use TTL 604800 on write.
- **"All campaign notifications expire at exactly 00:00 on Dec 1 Vietnam time"**: you must compute the remaining time on each write or enforce an additional policy to block reads past an absolute `expiresAt`.

Java example:

```java
import java.time.Duration;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;

Instant now = Instant.parse("2026-11-25T10:00:00Z");
ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");

Instant expiresAt = LocalDate.of(2026, 12, 1)
    .atStartOfDay(zone)
    .toInstant();

long remainingSeconds = Duration.between(now, expiresAt).getSeconds();

if (remainingSeconds <= 0) {
    throw new IllegalStateException("Do not write already-expired value");
}

int ttlSeconds = Math.toIntExact(remainingSeconds);
```

In real systems, code should obtain the current time from an injected clock for testing and **avoid arbitrary rounding** if strict expiration timing is required. CQL TTL is measured in seconds; when converting an absolute deadline to seconds, define how fractional seconds are handled.

### 9.2. Backfills Can Skew Expiration If a Fixed TTL Is Used

Suppose a job on Dec 1 re-imports an event that originally occurred on Nov 1 with a policy of "retain 30 days from the **event time**". If the job simply runs `INSERT USING TTL 2592000`, the data could live for another 30 days from the **backfill write**, violating the business intent.

A proper workflow must:

1. Identify the source of truth for the expiration baseline (`event_at`, `created_at`, or `retention_deadline`).
2. Calculate the remaining TTL at backfill time.
3. Skip or handle already-expired data separately.
4. Validate TTL limits/second granularity.
5. Reconcile written rows using `TTL(column)` or a business deadline column.

Do not arbitrarily use `USING TIMESTAMP` to simulate an older expiration: write timestamps also affect **data reconciliation** via last-write-wins and can cause unintended conflicts.

### 9.3. TTL Is Not a Legal SLA Deletion Tool

For data that must be permanently erased under legal/privacy requirements, TTL alone does not guarantee:

- Immediate disappearance from every SSTable.
- Absence from snapshots, backups, archives, or external logs/streams outside Cassandra.
- Synchronization across all replicas if a node was offline.
- That no downstream services still hold copies of the data.

You need system-wide backup/snapshot retention policies, repair, active deletion, auditing, and deletion verification.

## 10. Post-TTL Tombstones and Query Impact

### 10.1. Why Can't Expired Values Simply Be "Forgotten"?

Cassandra maintains multiple replicas. Suppose one replica has seen the TTL expire, while another replica was offline and still holds the old value. If all traces of expiration were physically deleted immediately, an old copy could be synchronized back as valid data.

Tombstones give the system knowledge that **a value once existed but is no longer live**. Physical cleanup must account for replica safety alongside retention/repair configuration and compaction conditions.

```mermaid
sequenceDiagram
    participant App as Application
    participant R1 as Replica 1
    participant R2 as Replica 2
    participant R3 as Replica 3

    App->>R1: Write V, TTL 3600
    App->>R2: Write V, TTL 3600
    App->>R3: Write V, TTL 3600
    Note over R1,R3: Time passes
    R1->>R1: V expires -> no longer live
    R2->>R2: V expires -> no longer live
    Note over R3: May be offline/lagging
    App->>R1: SELECT after TTL
    R1-->>App: Does not return live V
    Note over R1,R3: Deletion marker must stay long enough<br/>to prevent old data resurrection
```

This diagram is simplified; it does not imply every `SELECT` contacts only one replica or that all nodes process TTL simultaneously to the millisecond.

### 10.2. TTL Expiration Is Logical Invalidation, Not Guaranteed Space Reclamation

Distinguish three stages:

| Stage | Can data be read as live? | Is data still on disk? |
| --- | --- | --- |
| Before TTL expires | Yes, if replica/query/CL succeed and the cell exists. | Yes. |
| Right after TTL expires | No longer treated as a live value. | **May still be present**, as expired data/tombstone. |
| After purge conditions and suitable compaction | No. | Can be reclaimed, with no fixed-time guarantee. |

**TTL is not an instant file-shrink command.** Disk space reclamation depends on Cassandra's compaction mechanism and purge eligibility, not just the TTL duration in seconds.

### 10.3. Tombstone-Heavy Reads and Read Amplification

A partition that has recorded hundreds of thousands of short-lived values can accumulate many tombstones. If a query:

```sql
SELECT sent_at, notification_id, title
FROM learning.notifications_by_account_day
WHERE account_id = ?
  AND notification_day = ?
LIMIT 50;
```

must scan through many expired values to find **50 live rows**, the amount of data processed by the storage engine can be far larger than the number of rows the API receives. Consequences may include:

- Increased read latency; degraded p95/p99 tail latency.
- Wasted I/O and CPU inspecting tombstones.
- Warnings about scanned tombstones or read timeouts.
- `LIMIT 50` does not guarantee the engine touches only 50 physical cells/rows.
- Higher CL requires coordinating more replicas, which **does not fix excessive tombstones**.

Therefore, retention, partition, and compaction design must go hand in hand.

## 11. `gc_grace_seconds`, Repair, and Compaction

### 11.1. What Is the Role of `gc_grace_seconds`?

The table property `gc_grace_seconds` is the grace period that helps retain deletion markers long enough to protect replica synchronization in relevant scenarios. A common default is **864000 seconds (10 days)**, though the effective value must be read from the **actual schema**.

Do not confuse them:

```text
TTL = 3600 seconds      -> how long data is considered live
gc_grace = 864000 seconds -> part of safety conditions for purging tombstones
compaction              -> storage task that can clean up eligible data
```

**Do not use TTL = 1 hour as a reason to set `gc_grace_seconds = 0`.** In certain topologies, altering GC grace and misconfiguring repair conditions can increase the risk of old data reappearing (*zombie data*) after a long-offline replica rejoins.

### 11.2. Anti-Entropy Repair and Replica State

For distributed clusters, a scheduled and monitored repair process is essential. Hinted handoff does not guarantee full recovery for every offline window; repair is a critical part of keeping replicas consistent.

Operational principles:

- Design repair cycles aligned with `gc_grace_seconds`, workload characteristics, and the requirements of your Cassandra version.
- Monitor long-offline nodes, compaction backlog, disk pressure, and tombstone metrics.
- Verify backup/snapshot retention so "unreadable after TTL" is not mistaken for "completely erased from all copies".
- Changing `gc_grace_seconds` requires an operator runbook/approval and testing in an appropriate environment; do not optimize by guessing.

### 11.3. Compaction Strategy and TTL-Heavy Workloads

For **time-series** workloads with relatively uniform TTLs written chronologically, `TimeWindowCompactionStrategy` (TWCS) can be suitable because it organizes SSTables by time windows. However, it is not an automatic choice for every table with TTL:

- Highly varying TTLs across cells/rows can make data reclamation unpredictable.
- Late writes (*out-of-order writes*, backfills) can mix data from different time windows into the same compaction bucket.
- Frequent updates to old rows can give SSTables heterogeneous lifecycles.
- You must weigh partition size, query patterns, tombstone ratio, disk capacity, and compaction duration.

**Do not change the compaction strategy in a lab and assume it fits production.** Optimization must be based on real metrics and operational guidance for your Cassandra version.

## 12. Spring Data Cassandra: Entity Mapping Does Not Automatically Manage TTL

Spring Data Cassandra maps CQL columns to Java fields. Example:

```java
package com.example.notifications.domain;

import java.time.Instant;
import java.time.LocalDate;
import java.util.UUID;

import org.springframework.data.cassandra.core.cql.Ordering;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyType;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("notifications_by_account_day")
public class NotificationEntity {

    @PrimaryKeyColumn(
        name = "account_id", ordinal = 0,
        type = PrimaryKeyType.PARTITIONED)
    private UUID accountId;

    @PrimaryKeyColumn(
        name = "notification_day", ordinal = 1,
        type = PrimaryKeyType.PARTITIONED)
    private LocalDate notificationDay;

    @PrimaryKeyColumn(
        name = "sent_at", ordinal = 0,
        type = PrimaryKeyType.CLUSTERED,
        ordering = Ordering.DESCENDING)
    private Instant sentAt;

    @PrimaryKeyColumn(
        name = "notification_id", ordinal = 1,
        type = PrimaryKeyType.CLUSTERED,
        ordering = Ordering.ASCENDING)
    private UUID notificationId;

    private String title;

    private String body;

    @Column("seen_at")
    private Instant seenAt;

    protected NotificationEntity() {
    }

    public UUID getAccountId() { return accountId; }
    public LocalDate getNotificationDay() { return notificationDay; }
    public Instant getSentAt() { return sentAt; }
    public UUID getNotificationId() { return notificationId; }
    public String getTitle() { return title; }
    public String getBody() { return body; }
    public Instant getSeenAt() { return seenAt; }

    // Add factory/constructor/setters when saving the entity via template.
}
```

The annotations above describe **table name, keys, and data types**, without specifying a concrete TTL. If no TTL is passed in the write operation and the table has `default_time_to_live`, written values receive the table's default TTL.

Keyspaces and tables should be created outside the application in production-like setups, rather than letting every instance manage schema on its own:

```yaml
spring:
  cassandra:
    contact-points: 127.0.0.1
    port: 9042
    local-datacenter: dc1
    keyspace-name: learning
    schema-action: NONE
```

In a Docker network, use the Cassandra service hostname instead of `127.0.0.1` inside the application container. `local-datacenter` must match the topology advertised by the cluster.

### 12.1. `@TimeToLive` and Entity-Level TTL

Some versions of Spring Data Cassandra support the `@TimeToLive` annotation to express TTL associated with an entity/property. When using this mechanism, verify how the framework applies the TTL to the **actual write statement**, its precedence if write options are also provided, and its behavior during partial entity updates.

**Do not assume that annotating one Java field with `@TimeToLive` causes Cassandra to expire only that field.** Mapping-level annotations may use that property's value as the **TTL for the write operation**, which is different from expiring a single CQL column independently. For a requirement like "column A lives 1 hour, column B lives 1 week" in the same row, explicit per-column CQL UPDATE statements with explicit TTLs generally yield much more verifiable semantics.

Similarly, `QueryOptions` for read queries (page size, CL, timeout) **are not where write TTL is configured**. TTL must belong to the write statement or supported write options/APIs.

## 13. Spring Data Cassandra: Writing with `InsertOptions` and `CassandraTemplate`

Depending on the Spring Data version, `CassandraTemplate` provides write APIs accepting `InsertOptions` to set TTL for an insert statement.

Example focused on TTL semantics:

```java
import java.time.Duration;

import org.springframework.data.cassandra.core.CassandraTemplate;
import org.springframework.data.cassandra.core.InsertOptions;

public class NotificationWriter {

    private final CassandraTemplate template;

    public NotificationWriter(CassandraTemplate template) {
        this.template = template;
    }

    public void saveForOneHour(NotificationEntity entity) {
        InsertOptions options = InsertOptions.builder()
            .ttl(Duration.ofHours(1))
            .build();

        template.insert(entity, options);
    }
}
```

When applying this in a project:

1. Ensure the **constructor/property mapping** of `NotificationEntity` is complete; the entity example in section 12 only illustrates mapping.
2. Confirm that `InsertOptions.builder().ttl(...)` is supported by your exact version of Spring Data Cassandra.
3. Verify **which column values are emitted by the generated insert statement**, especially nullable or omitted fields.
4. The 1-hour TTL of this insert must be distinguished from `default_time_to_live = 7 days` on the table.
5. Read back `TTL(title)`/`TTL(body)` in integration tests rather than relying on the method name `saveForOneHour` to draw conclusions.

**Important point:** `CassandraTemplate.insert(...)` at the Spring Data layer does not turn TTL into a mechanism that "deletes the whole row at one exact second". When updating the same row via repository, template, or driver, re-written columns can get different new TTLs depending on the respective write path.

### 13.1. Be Careful with `repository.save()`

A `repository.save(entity)` call can generate mutations based on mapping and entity state. On a table with a default TTL, columns rewritten by that operation may receive a **fresh** default TTL; this can cause **unintended retention extension** if service code frequently re-saves full entities.

Example:

```text
t0: Write title/body with 7-day TTL.
t0+1 day: Read entity, change seenAt, call save(entity).

If save rewrites title/body without an explicit TTL,
those columns may receive a new 7-day TTL from the save.
```

Do not conclude `save` "only updates changed fields" without inspecting the actual statements emitted by your Spring Data version and mapping configuration. If you must avoid extending old TTLs, use a dedicated update writing only the changed columns, then verify via TTL readback.

## 14. Java Driver: Prepared Statements with Explicit TTL

When you need exact control over the CQL statement, use Java Driver 4.x `CqlSession`:

```java
package com.example.notifications.gateway;

import java.time.Instant;
import java.time.LocalDate;
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;

public final class NotificationCqlGateway {

    private final CqlSession session;
    private final PreparedStatement insertWithTtl;

    public NotificationCqlGateway(CqlSession session) {
        this.session = session;
        this.insertWithTtl = session.prepare(
            "INSERT INTO learning.notifications_by_account_day " +
            "(account_id, notification_day, sent_at, notification_id, " +
            "title, body) VALUES (?, ?, ?, ?, ?, ?) USING TTL ?"
        );
    }

    public void insert(
            UUID accountId,
            LocalDate notificationDay,
            Instant sentAt,
            UUID notificationId,
            String title,
            String body,
            int ttlSeconds) {

        if (ttlSeconds <= 0) {
            throw new IllegalArgumentException(
                "TTL must be a positive number of seconds in this gateway");
        }

        session.execute(insertWithTtl.bind(
            accountId, notificationDay, sentAt, notificationId,
            title, body, ttlSeconds
        ));
    }
}
```

Key things to understand:

- `USING TTL ?` is a bind marker for the **number of TTL seconds**, not a primary key field.
- `UUID`, `LocalDate`, `Instant` bind to CQL `uuid`, `date`, `timestamp`.
- The gateway above intentionally accepts only `ttlSeconds > 0`; if the business needs **no TTL**, create a separate, clearly named API rather than overloading `0` in the same method.
- CQL `timestamp` has millisecond precision. `notificationDay` must be computed using the same `ZoneId` on both writes and reads.
- Production should configure write CL/timeout/retry via reviewed policies, rather than letting HTTP callers arbitrarily pick unbounded TTLs or CLs.
- Prepared statements should be reused; do not re-prepare for every row.

### 14.1. Setting CL Separately from TTL

Example configuring the statement:

```java
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;

session.execute(
    insertWithTtl.bind(
        accountId, notificationDay, sentAt, notificationId,
        title, body, ttlSeconds
    ).setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
);
```

**Consistency level and TTL are two separate mechanisms**: CL governs how many replicas must respond; TTL governs value lifespan. Writing with `LOCAL_QUORUM` does not make TTL last longer, and TTL expiration does not lower CL.

In a single-node RF=1 lab, `LOCAL_QUORUM` only requires one replica in the DC and does not simulate a 2/3 quorum.

## 15. Edge Cases That Easily Cause Data Bugs

### 15.1. TTL Cannot Be Set on Primary Keys

A partition/clustering key is not a regular cell value that can be extended with its own TTL. If retention is defined for the whole row, explicitly design **all live columns** under the same policy, or use an appropriate bucket/time-window table.

### 15.2. Writing `null` Differs from Omitting a Column

Example:

```sql
-- Delete body content (creates delete/tombstone semantics):
UPDATE learning.notifications_by_account_day
SET body = null
WHERE account_id = aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa
  AND notification_day = '2026-11-25'
  AND sent_at = '2026-11-25T10:00:00.000Z'
  AND notification_id = cccccccc-cccc-cccc-cccc-cccccccccccc;
```

This differs from **not mentioning `body`** in another UPDATE. In Spring Data mapping, check the null-value policy / insert-update strategy to see whether null fields are skipped or turned into deletions.

### 15.3. Counters Do Not Use TTL Like Regular Values

Cassandra **counters** have special update rules; you cannot use `USING TTL` on counters like regular `bigint` columns, and counter tables have restrictions with default TTL. If the business requires daily counts with retention, design a time-bucket/counter model or appropriate aggregation rather than merely attaching a TTL to a counter cell.

### 15.4. Collections and UDTs Have Semantics Requiring Separate Verification

For maps/sets/lists/UDTs, Cassandra stores multiple cells or a single frozen value depending on the schema. TTL when updating collection elements can behave differently from overwriting a primitive column. Before applying multi-level TTLs to large collections, inspect how write statements actually execute, what tombstones are generated on element rewrites/deletes, and the risk of read amplification.

Do not assume "the TTL of the Java object" always equals "every element of the collection expires simultaneously".

### 15.5. Very Large or Invalid TTLs

TTL must be a valid number of seconds per Cassandra/version rules. There are limits on the value range and representable expiration timestamps. Avoid using a huge magic number to mean "forever"; use TTL=0 / no default TTL if semantically appropriate, or use a separate table.

Check `Duration` before converting to `int` to avoid overflow:

```java
import java.time.Duration;

Duration retention = Duration.ofDays(30);
int seconds = Math.toIntExact(retention.getSeconds());
```

If retention comes from users, enforce min/max bounds per product policy; never let arbitrary input decide how long rows live.

### 15.6. TTL and Competing Write Timestamps

Cassandra reconciles mutations by write timestamp and related rules. If a later writer arrives with a lower timestamp, the new value may **not win** over the old value, even if the statement specifies a different TTL.

Do not arbitrarily use `USING TIMESTAMP` to backfill or "rescue" an expired TTL value; doing so can interfere with reconciliation order. When versioning conditions are needed, consider `@Version` or LWT via supported APIs.

### 15.7. Clock Accuracy and Absolute Time

TTL is evaluated using write execution time and Cassandra's clock state. Unsynchronized cluster clocks can cause expiration skew relative to expectations. Operating NTP/clock sync is a prerequisite for TTL-based systems, alongside declaring the correct `ZoneId` for bucket dates.

## 16. Impact on Consistency Level, Paging, and Query Patterns

### 16.1. Eventual Consistency Does Not Mean TTL Is Ignored

When TTL expires, expired values are no longer treated as live in Cassandra's read semantics. However, replicas can experience varying synchronization states/delays, especially with concurrent writes/deletes, clock skew, or offline nodes.

Do not infer:

- "Reading with `LOCAL_ONE` returns null" ⇒ data has been purged from all replicas/SSTables.
- "Reading with `LOCAL_QUORUM` returns null" ⇒ all snapshots/backups have been deleted.
- "Increasing CL" ⇒ reduces tombstones or frees disk sooner.
- "Adding TTL" ⇒ fixes a query missing the partition key.

If the same key has concurrent writes or varying TTLs, you must analyze write timestamps, write/read CLs, and replica states—not just remaining TTL.

### 16.2. Partition and Clustering Queries Remain Fundamental

Example reading notifications for an account/day:

```sql
SELECT sent_at, notification_id, title
FROM learning.notifications_by_account_day
WHERE account_id = aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa
  AND notification_day = '2026-11-25'
  AND sent_at >= '2026-11-25T00:00:00Z'
  AND sent_at < '2026-11-26T00:00:00Z'
LIMIT 50;
```

If `notification_day` is computed in **Asia/Ho_Chi_Minh**, the two UTC bounds in the example only match if that is also the exact business time window you intend to query. If the goal is a **Vietnam calendar day**, you must compute the UTC start/end from the Vietnam `ZoneId` instead of hardcoding `00:00Z`. A wrong day/bucket is a partition routing bug that cannot be fixed with TTL or CL.

### 16.3. Paging When Data Expires Mid-Read

With `Slice`/`CassandraPageRequest` or Java Driver paging state, a read traversal can span multiple requests. While the client views page one, some rows may hit their TTL before page two is fetched.

Therefore:

- **Paging state** continues a query; it does not create an immutable snapshot.
- **Keyset cursors** over complete clustering keys allow resuming from a business position, but do not prevent values from expiring between pages.
- `LIMIT 50` caps the number of returned rows, not the number of tombstones the storage engine may scan to locate 50 live rows.
- If a complete/reproducible export is needed, design a watermark/snapshot or dedicated pipeline rather than just tweaking page size.

### 16.4. Separate Tables for Different Retention Periods If Needed

If `title` should live 7 days while `seen_at` needs to persist for 1 year for reporting, putting both in one table with a 7-day default TTL can cause data bugs due to inconsistent write paths.

A clearer model:

```text
notifications_by_account_day
  -> title/body, 7-day TTL, query by account/day

notification_receipts_by_account
  -> seen_at/acknowledgement, separate retention, query by account
```

Accept controlled data duplication and reconciliation as normal in Cassandra; this is **query-driven** modeling, not RDBMS 3NF normalization. Each table has keys and TTL suited to its specific responsibility.

## 17. Test Matrix and Step-by-Step Lab

### 17.1. Short Lab with 10–30 Second TTLs

To avoid waiting 1 hour, create a dedicated table:

```sql
CREATE TABLE IF NOT EXISTS learning.ttl_lab (
    id uuid PRIMARY KEY,
    col_a text,
    col_b text
) WITH default_time_to_live = 30;

INSERT INTO learning.ttl_lab (id, col_a, col_b)
VALUES (
    11111111-1111-1111-1111-111111111111,
    'A default 30s',
    'B default 30s'
);

SELECT col_a, TTL(col_a) AS ttl_a,
       col_b, TTL(col_b) AS ttl_b
FROM learning.ttl_lab
WHERE id = 11111111-1111-1111-1111-111111111111;
```

Immediately after insert, `TTL(col_a)` and `TTL(col_b)` are usually close to 30, not necessarily exactly 30 due to execution time.

Next, update only `col_b` with a 60-second TTL:

```sql
UPDATE learning.ttl_lab USING TTL 60
SET col_b = 'B new 60s'
WHERE id = 11111111-1111-1111-1111-111111111111;

SELECT col_a, TTL(col_a) AS ttl_a,
       col_b, TTL(col_b) AS ttl_b
FROM learning.ttl_lab
WHERE id = 11111111-1111-1111-1111-111111111111;
```

Expected: `col_a` **is not extended**, while `col_b` has a TTL around 60s. After about 30s from the insert, `col_a` may disappear while `col_b` remains.

**Practice note:** If you re-run the lab multiple times with the same ID, results are affected by previous mutations; use a fresh ID per run, or clean up the lab according to approved procedures. Avoid overly short test TTLs if a slow environment causes values to expire before you observe them.

### 17.2. Testing Table Default vs. Explicit TTL

```sql
-- Override 30s default with explicit 10s TTL for col_a.
INSERT INTO learning.ttl_lab (id, col_a)
VALUES (
    22222222-2222-2222-2222-222222222222,
    'A 10s'
) USING TTL 10;

SELECT TTL(col_a) AS ttl_a
FROM learning.ttl_lab
WHERE id = 22222222-2222-2222-2222-222222222222;
```

Check immediately after the write; remaining TTL should be close to **10 seconds**, not 30.

Experiment in the lab with `USING TTL 0` to verify how your running Cassandra version handles the no-TTL exception, checking `TTL(col_a)` and value persistence. Do not rely on an untested exception to store critical data.

### 17.3. Verifying `ALTER TABLE` Does Not Backfill Existing Values

1. Insert a row into `ttl_lab` when default TTL is **30s**.
2. Alter the table:

```sql
ALTER TABLE learning.ttl_lab
WITH default_time_to_live = 120;
```

3. Insert a new row with a different ID, without `USING TTL`.
4. Compare `TTL(col_a)` of both rows right after step 3: the old row retains the expiration from its previous write, while the new row is around **120s**.
5. Reset the default as appropriate for the lab, and do not treat the test table as a production schema.

### 17.4. Mandatory Test Matrix

| Test Case | Action | Expected |
| --- | --- | --- |
| No default TTL | Table `default_time_to_live=0`, insert without TTL | Value has no default expiration; `TTL(col)` is typically null. |
| Table default 30s | Insert without `USING TTL` | New cell has TTL near 30s. |
| Override with 10s statement | `INSERT ... USING TTL 10` | New cell near 10s, not following 30s default. |
| Single-column update | `UPDATE col_b USING TTL 60` | Does not extend `col_a`. |
| Update without TTL on default-TTL table | Rewrite `col_b` without TTL | `col_b` gets the fresh default TTL. |
| Write `USING TTL 0` | Write a column in a table with positive default TTL | Verify no-TTL semantics on actual CQL/driver version. |
| Null vs absent | `SET col_a = null` vs omitting `col_a` | Different semantics, especially regarding tombstones and TTL. |
| TTL expiration | Wait past expiration in lab | Value is no longer read as a live cell. |
| Physical purge | Observe files/tombstones/compaction | Do not expect disk usage to drop immediately upon expiration. |
| Multiple CLs | Read `LOCAL_ONE`/`LOCAL_QUORUM` in lab | Do not use RF=1 to prove RF=3 quorum behavior. |
| Paging across expiration | Fetch two pages with a pause | Results can change; no automatic snapshot. |
| Overwrite with different TTL | Same key/column, TTL 10 then TTL 60 | Winning mutation by timestamp gets new expiration; test race conditions. |
| Historical backfill | Old `event_at` data, written now | TTL must reflect business retention deadline, not blindly 30 days from backfill. |
| Tombstone-heavy partition read | Generate dense TTL workload in allowed lab | Observe latency and tombstone metrics, do not conclude from `LIMIT`. |

### 17.5. Design Exercises

**Exercise A — Notification Policy:** Write one table retaining notification content for 7 days and another retaining read receipts for 90 days. Explain why splitting data with different retention periods is better than trying to store `seen_at` longer in the same 7-day TTL row.

**Exercise B — Absolute Expiration Time:** An API receives `expiresAt` in the user's timezone. Design a function that converts to `Instant`, computes remaining seconds, and handles already-expired values, rounding, and TTL bounds.

**Exercise C — Row Missing a Column:** A row still has `seen_at`, but `title` has hit its TTL. Describe the mutation sequence that could create this state and how to redesign if the UI requires both to always exist together.

**Exercise D — Operations:** Create a checklist for a TTL-heavy table: partition size, tombstone scans, compaction backlog, GC grace, repair cadence, snapshot/backup retention, read timeouts, and policy when a node is offline for an extended period.

## 18. Common Errors and Troubleshooting

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Value disappears earlier than expected | `USING TTL` shorter than table default; seconds vs milliseconds unit error; clock skew. | Check write CQL, `TTL(column)` right after write, cluster time, and `Duration` conversions. |
| Value lives longer than expected | UPDATE/`save` rewrote column and reset TTL; backfill set TTL from run time; `USING TTL 0`. | Audit all write paths, `WRITETIME` and TTL readback; define explicit retention deadlines. |
| Only `seen_at` remains, `title`/`body` gone | Columns were written with different TTLs. | Review per-column timeline; enforce uniform policy or split tables by retention. |
| Changed `default_time_to_live` but old data hasn't expired | Schema change does not retroactively backfill TTLs on old cells. | Plan a controlled migration/backfill/delete if policy requires retroactive enforcement. |
| `TTL(title)` returns null | Value has no TTL, was never written, or already expired. | Also read value/`WRITETIME` and check row state; do not rely solely on null. |
| `SELECT` returns fewer rows than `LIMIT 50` | Many values expired or partition has fewer live rows. | Check TTL, paging, partition key, and read CL; do not treat LIMIT as a guarantee of 50 rows. |
| Slow reads despite few live rows | Tombstone-heavy partition, many SSTables, lagging compaction/replicas. | Check tombstone metrics and storage, choose bucketing/TWCS where appropriate, bound queries. |
| Disk space doesn't shrink right after TTL | Tombstones and expired data are not yet eligible for purge/compaction. | Evaluate `gc_grace`, repair, compaction, snapshots; do not force arbitrary manual deletions. |
| Old data reappears | Long-term repair/grace/replica issues or unmanaged competing timestamps. | Investigate replicas, write timestamps, repair, and tombstone policies; CL alone won't fix it. |
| Spring Data writes unexpected TTL | Different insert/update API, omitted fields, missing options, entity re-saved. | Verify actual emitted statements and per-column TTLs with integration tests. |
| `InvalidQueryException` when setting TTL | Setting TTL on key/counter column or invalid CQL syntax/limits. | Check table/column types, `USING TTL` syntax, and Cassandra version. |
| TTL expired but data remains in backups | Backups/snapshots have a separate lifecycle from live SSTables. | Enforce cross-system retention and data erasure policies. |

### Ordered Diagnostic Flow

```mermaid
flowchart TD
    A["Data has unexpected TTL"] --> B{"Does write statement have USING TTL?"}
    B -->|"Yes"| C["Check explicit TTL and seconds unit"]
    B -->|"No"| D["Inspect table default_time_to_live"]
    C --> E["TTL(column) + WRITETIME(column)"]
    D --> E
    E --> F{"Was the same column updated again?"}
    F -->|"Yes"| G["Trace save/template/job/backfill"]
    F -->|"No"| H{"Expired yet still uses disk / slow reads?"}
    H -->|"Yes"| I["Tombstones, gc_grace, repair, compaction"]
    H -->|"No"| J["Check CL, clock, schema, partition/bucket"]
```

When debugging, log the query fingerprint, statement type, requested TTL, table/keyspace, CL, timestamp, and error code; avoid logging raw notification/body content or personal data.

## 19. Production Readiness Checklist for TTL

- [ ] Retention is defined relative to **write time** or an **absolute business deadline**, not just a vague "7 days".
- [ ] Whether columns in the same row must expire together is decided; if not, partial-row states are documented.
- [ ] `default_time_to_live` is configured on the proper table and verified against the live schema.
- [ ] Every `INSERT/UPDATE USING TTL` uses **seconds** and validates bounds.
- [ ] Explicit TTL vs. default TTL precedence is understood; `USING TTL 0` has been tested if used.
- [ ] Regular column TTL is not confused with partition/clustering keys or counters.
- [ ] Updating one field is never assumed to extend all other columns.
- [ ] All write paths (`repository.save`, `CassandraTemplate`, Java Driver, batch jobs) are audited to prevent unintended TTL resets.
- [ ] `TTL(column)`/`WRITETIME(column)` are used in integration tests to confirm effective TTL.
- [ ] If table default TTL changes, a plan exists for **previously written data** with no assumption of automatic backfill.
- [ ] Expiration is understood as logical deletion; tombstones may remain and compaction only purges when eligible.
- [ ] `gc_grace_seconds` is never lowered without reviewing repair, offline replicas, and zombie data risks.
- [ ] Plans exist for compaction, repair, snapshot/backup retention, and monitoring tombstone-heavy reads.
- [ ] Tables have query-appropriate partition/buckets and clustering order, with `LIMIT`/paging to bound result sizes.
- [ ] It is understood how CL, RF, local DC, and cluster clocks affect distributed behavior; TTL does not replace consistency.
- [ ] Tests cover records with differing TTLs, single-column updates, null values, expired data, and concurrency.
- [ ] For mandatory deletion data, an erasure process spans replicas, snapshots, backups, logs, and downstream systems.

## 20. References and Next Topics

When applying to a real project, read the documentation matching your exact versions of:

- **Apache Cassandra CQL DML**: `INSERT/UPDATE USING TTL`, `TTL()`, `WRITETIME()`, and mutation rules.
- **Apache Cassandra CQL DDL**: table properties `default_time_to_live` and `gc_grace_seconds`.
- **Apache Cassandra compaction / repair**: tombstone lifecycle, purge conditions, and compaction strategies.
- **Spring Data Cassandra**: `CassandraTemplate`, `InsertOptions`, entity mapping, `@TimeToLive`, and conditional write APIs.
- **Java Driver 4.x**: prepared/bound statements, consistency levels, request timeouts, and tracing observation.

Related topics to connect with this lesson include **partition keys, clustering ranges, paging state, consistency levels, last-write-wins, hinted handoff/repair**, and time-series table design.

**Conclusion:** TTL in Cassandra is the **lifespan of written values**, not an instant row-level deletion timer. `default_time_to_live` provides a default for newly written values in a table, while `USING TTL` specifies statement-level overrides; each UPDATE can alter the expiration **only of the columns actually rewritten**, without automatically extending all columns. After TTL expires, tombstones and physical data remain tied to compaction, repair, and replica safety. Combining proper CQL, Spring Data Cassandra, partition/bucket design, consistency, and performance observability is what produces a reliable retention policy.
