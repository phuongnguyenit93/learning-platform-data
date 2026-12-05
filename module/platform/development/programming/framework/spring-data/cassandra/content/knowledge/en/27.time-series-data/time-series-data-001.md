# Event Query Patterns by Device, User, or Tenant

A multi-tenant IoT or SaaS system often receives many events with a similar structure: devices reporting status, users performing actions, backends generating notifications, or a service recording audit logs. However, screens ask **three different questions**:

- “In the last 15 minutes, what events occurred for **device D of tenant T**?”
- “Show the 30 latest activities of **user U in tenant T**.”
- “Show the newly ingested events of **the entire tenant T**, which may come from thousands of devices and users.”

With **Apache Cassandra**, these three questions are rarely served efficiently by **a single generic table with arbitrary filtering**. Cassandra is optimized for **query-first data modeling**: designing partition keys and clustering keys from the queries to run; when different read paths are needed, applications typically **write one event to multiple read model tables**.

In **Spring Data Cassandra**, these tables can be mapped using `@Table`, `@PrimaryKeyClass`, queried via `CassandraRepository`/`CassandraTemplate`, or executed using Java driver prepared CQL. The focus is not a special annotation for “time series”, but **partition keys, time bucketing, clustering order, tenant access permissions, fan-out limits, and consistency across data copies**.

This lesson belongs to the **Time-Series Data** chapter of the **SPRING_DATA_CASSANDRA** module, using Java 17+, Spring Data Cassandra **4.5.x**, Apache Cassandra CQL, and Java driver 4.x examples. Keys and data are lab samples, not real production data. The goal is to explain how to build **event query patterns by device, user, or tenant** with controllable performance in a distributed system.

> **Convention:** `event_at` is the time the event occurred at the source; `received_at` is the time the system ingested it; `event_id` is the stable ID of a logical event. All buckets are computed in **UTC**, and examples use `timestamp` + `uuid` to retain multiple events sharing the same millisecond. If the application requires ordering by UUID creation time or strict business ordering, `timeuuid` or a dedicated sequence must be considered; do not infer it from `timestamp`.

## 1. Learning Objectives

After this lesson, you can:

1. List the key queries by **device**, **user**, and **tenant** before creating a Cassandra schema.
2. Design **`PRIMARY KEY ((tenant_id, device_id, event_day), event_at, event_id)`** to read a single device's timeline.
3. Design the corresponding table by **user** without using `ALLOW FILTERING` on the device table.
4. Explain why a tenant-wide feed may need **hourly bucketing and sharding**, as well as the cost of reading multiple shards.
5. Choose **event time** or **ingest time** as the sorting axis based on requirements.
6. Write CQL to read the **N latest events**, read a **range `[start, end)`**, and look up a single event by ID.
7. Use composite partition keys and clustering columns to avoid oversized partitions and prevent overwriting events with identical timestamps.
8. Map read models with Spring Data Cassandra and run `@Query`/`CassandraTemplate.select(...)`.
9. Properly interpret `LIMIT`, page size, paging state, multi-bucket, and multi-shard constraints.
10. Explain the difference between **intentional denormalization** and **multi-table transactions with isolation**.
11. Enforce **tenant isolation at both data keys and the authorization layer**.
12. Evaluate TTL, compaction, hot partitions, retention, retries, duplicates, and late events.
13. Write integration tests proving that device, user, and tenant queries do not read the wrong data.

## 2. Starting from the Query Contract

Before writing `CREATE TABLE`, list the queries that the API actually supports:

| Code | Application Question | Required Parameters | Desired Order |
|---|---|---|---|
| **Q1** | 50 latest events of a device | `tenantId`, `deviceId`, date range | `event_at DESC` |
| **Q2** | Device events in `[from, to)` | `tenantId`, `deviceId`, time range | `event_at DESC` |
| **Q3** | 30 recent activities of a user | `tenantId`, `userId`, date range | `event_at DESC` |
| **Q4** | User timeline in a single day | `tenantId`, `userId`, `day` | `event_at DESC` |
| **Q5** | Newly ingested events of a tenant | `tenantId`, most recent hours | `received_at DESC` |
| **Q6** | Get details of an event by ID | `tenantId`, `eventId` | No ordering needed |
| **Q7** | Tenant-wide dashboard by event type | `tenantId`, `eventType`, time range | Depending on needs; requires separate read model/index if hot query |
| **Q8** | Aggregate 100 latest events across 10,000 devices | `tenantId`, device set, time | Global order; requires merge or specialized read model |

The three tables **by device**, **by user**, and **by tenant feed** are not redundant choices. Each table serves one **access pattern**.

### 2.1. Mapping Queries to Tables

```mermaid
flowchart TD
    E["One logical event with tenantId, eventId, deviceId, userId"] --> D["events_by_device_day"]
    E --> U["events_by_user_day (if userId is present)"]
    E --> T["events_by_tenant_hour_shard"]
    E --> I["events_by_id"]
    D --> Q1["Q1/Q2: timeline by device"]
    U --> Q3["Q3/Q4: timeline by user"]
    T --> Q5["Q5: tenant-wide feed"]
    I --> Q6["Q6: event ID lookup"]
```

**Read model** here means a denormalized table serving a specific read pattern. It is **not required** to be Cassandra's `MATERIALIZED VIEW` feature. The examples deliberately write to multiple tables to make keys and consistency strategies clear.

### 2.2. There Is No One-Size-Fits-All “event” Table

If you store:

```sql
CREATE TABLE events_bad (
    event_id uuid PRIMARY KEY,
    tenant_id uuid,
    device_id uuid,
    user_id uuid,
    event_at timestamp,
    payload text
);
```

then querying:

```sql
-- Does not match the primary key of events_bad:
SELECT *
FROM events_bad
WHERE tenant_id = ?
  AND device_id = ?
ORDER BY event_at DESC;
```

does not become an efficient query simply because columns `tenant_id`, `device_id`, and `event_at` exist. This table is only optimized for **point lookups by `event_id`**, not for device/user timelines.

Adding `ALLOW FILTERING` to run queries over wide ranges usually turns a schema problem into a latency, fan-out, and resource problem. Secondary indexes/SAI have useful use cases, but **they do not automatically replace partition key + clustering order design for frequently read timelines**.

### 2.3. Read Order Must Be Defined

Two systems may receive the same event yet require different ordering:

- **Device timeline:** a sensor event measured at 08:00 may reach the gateway at 08:10; the API sorts by **`event_at`**.
- **Tenant activity feed:** the UI asks “what did the system just receive”, so it sorts by **`received_at`**.
- **Strict audit workflow:** if A must precede B regardless of host clocks, an **authoritative sequence/offset** is required; `timestamp`/`timeuuid` can only sort by their time component and cannot fix clock skew.

In this lesson, all events store both `event_at` and `received_at` so latency can be analyzed and mixing up the two time axes is avoided.

## 3. Three Fundamental Rules of Cassandra

### 3.1. The Partition Key Determines the Unit of Efficient Querying

For example:

```sql
PRIMARY KEY ((tenant_id, device_id, event_day), event_at, event_id)
```

The three columns **`tenant_id`, `device_id`, `event_day`** together form **one composite partition key**. `event_at` and `event_id` are **clustering columns** that order rows within a partition.

A query by `device_id` that omits `tenant_id`/`event_day` **does not know the full partition**, even if the column name “device ID” seems sufficient in business logic.

### 3.2. Clustering Enables Ordered Reads Within One Partition

```sql
WITH CLUSTERING ORDER BY (event_at DESC, event_id ASC)
```

This means when reading one partition:

1. Events with a **newer `event_at` come first**.
2. If two events share the exact same millisecond, `event_id` determines a deterministic order.

Cassandra does not provide a **cluster-wide** `ORDER BY event_at DESC` just because some tables use DESC clustering. Queries spanning multiple partitions must **merge** results or use a read model designed for that read pattern.

### 3.3. No Multi-Table JOINs Like RDBMS

Cassandra does not support the typical relational SQL pattern of “read the events table and JOIN with users/devices to get display fields”. In practice, you typically:

- **Duplicate the columns needed for display** into the read model table.
- Keep only relatively small, necessary fields; avoid copying huge payloads everywhere.
- Accept and manage the cost of synchronizing multiple tables on updates/deletes.
- If sensitive data must be deleted across every copy, maintain a deletion/retention plan for **each table**.

This is **query-driven denormalization**, not a failure of normalized design.

## 4. Preparing the Lab Schema for Four Query Paths

### 4.1. Experimental Keyspace

```sql
-- For a single-node lab cluster only.
CREATE KEYSPACE IF NOT EXISTS sdc_event_lab
WITH replication = {
    'class': 'SimpleStrategy',
    'replication_factor': 1
};
```

Multi-node/datacenter production requires `NetworkTopologyStrategy`, appropriate RF, consistency, TLS, authentication, and repair policies. Do not use the RF=1 example as a production template.

### 4.2. Events by Device Table

```sql
CREATE TABLE IF NOT EXISTS sdc_event_lab.events_by_device_day (
    tenant_id uuid,
    device_id uuid,
    event_day date,
    event_at timestamp,
    event_id uuid,
    user_id uuid,
    event_type text,
    received_at timestamp,
    payload text,
    PRIMARY KEY (
        (tenant_id, device_id, event_day),
        event_at,
        event_id
    )
) WITH CLUSTERING ORDER BY (
    event_at DESC,
    event_id ASC
);
```

Intentional choices:

- `tenant_id` is in the partition key to isolate tenant data scope.
- `device_id` is in the partition key to read one device without scanning other devices.
- `event_day` (UTC) bounds partition size and supports bucket-based retention.
- `event_at timestamp` is the primary clustering column by **event occurrence time**.
- `event_id uuid` preserves **two events sharing the same millisecond** as two distinct rows.
- `user_id`, `event_type`, `received_at`, `payload` are regular columns, not keys for the device query.

**Do not confuse `event_id` in the PK with a version/revision**. A logical event must keep a stable ID across retries, otherwise it will be duplicated.

### 4.3. Events by User Table

```sql
CREATE TABLE IF NOT EXISTS sdc_event_lab.events_by_user_day (
    tenant_id uuid,
    user_id uuid,
    event_day date,
    event_at timestamp,
    event_id uuid,
    device_id uuid,
    event_type text,
    received_at timestamp,
    payload text,
    PRIMARY KEY (
        (tenant_id, user_id, event_day),
        event_at,
        event_id
    )
) WITH CLUSTERING ORDER BY (
    event_at DESC,
    event_id ASC
);
```

This is **a separate read model**, not Cassandra automatically re-sorting the device table by `user_id`.

This table suits the query “**what did user U do on day D**”. If an event is **not associated with a user** (for example, an automated device heartbeat), the application **does not create a row** in the user table; do not use a dummy UUID for “all unknown users” as it can create a very hot partition.

### 4.4. Tenant-Wide Feed Table by Hour and Shard

A large tenant may have tens of thousands of devices. Putting all events of a tenant into a single partition creates a **hot/wide partition**. We create a read model with:

- Bucketing by **ingest hour**: `ingest_hour`, normalized in UTC to the start of the hour.
- Shard `0..7` per tenant/hour.
- Ordered by `received_at DESC`, because the tenant feed asks “newly received”.

```sql
CREATE TABLE IF NOT EXISTS sdc_event_lab.events_by_tenant_hour_shard (
    tenant_id uuid,
    ingest_hour timestamp,
    shard smallint,
    received_at timestamp,
    event_id uuid,
    device_id uuid,
    user_id uuid,
    event_type text,
    event_at timestamp,
    payload text,
    PRIMARY KEY (
        (tenant_id, ingest_hour, shard),
        received_at,
        event_id
    )
) WITH CLUSTERING ORDER BY (
    received_at DESC,
    event_id ASC
);
```

**Why is `shard` part of the partition key?** It distributes writes and reads across multiple logical partitions within the same tenant and hour. When finding “the 50 latest events of a tenant”, the application must **read the relevant shards and merge the results**. Sharding increases read cost, so **do not pick 8 mechanically**; the shard count depends on tenant load and fan-out targets.

**Global tenant ordering is not guaranteed** merely by placing `tenant_id` and `received_at` in the schema. CQL only orders **within each partition**, and 8 shards are 8 partitions.

### 4.5. Event Lookup by ID Table

If an API receives `tenantId` and `eventId` without knowing the device or day, a point-lookup read model is needed:

```sql
CREATE TABLE IF NOT EXISTS sdc_event_lab.events_by_id (
    tenant_id uuid,
    event_id uuid,
    device_id uuid,
    user_id uuid,
    event_at timestamp,
    received_at timestamp,
    event_type text,
    payload text,
    PRIMARY KEY ((tenant_id, event_id))
);
```

The pair `(tenant_id, event_id)` is a **composite partition key**, so each event ID of a tenant maps to its own partition. This is a trade-off of **many small partitions for point lookups**, not a table for scanning timelines.

If Q6 is not needed, **do not create this table just because every event feels like it needs a “canonical” table**. Cassandra does not mandate a canonical table for every business model; the decision depends on actual queries and reconciliation needs.

### 4.6. Summary of the Four Keys

| Table | Partition Key | Clustering Keys | Time Axis |
|---|---|---|---|
| `events_by_device_day` | `(tenant_id, device_id, event_day)` | `event_at DESC, event_id ASC` | **Event time** |
| `events_by_user_day` | `(tenant_id, user_id, event_day)` | `event_at DESC, event_id ASC` | **Event time** |
| `events_by_tenant_hour_shard` | `(tenant_id, ingest_hour, shard)` | `received_at DESC, event_id ASC` | **Ingest time** |
| `events_by_id` | `(tenant_id, event_id)` | None | Point lookup |

These are **four tables for four queries**, not four ways to write the same CQL SELECT.

## 5. Writing Lab Data Across Multiple Read Models

### 5.1. One Logical Event

Suppose we have an event:

```text
tenant_id   = 11111111-1111-4111-8111-111111111111
device_id   = 22222222-2222-4222-8222-222222222222
user_id     = 33333333-3333-4333-8333-333333333333
event_id    = aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa
event_type  = USER_ACTION
event_at    = 2026-11-25T09:15:00.123Z
received_at = 2026-11-25T09:15:01.200Z
event_day   = 2026-11-25        (from event_at)
ingest_hour = 2026-11-25T09:00:00Z (from received_at)
shard       = 3                 (example deterministic value)
```

This is **one event**, not four separate events. It is replicated to the tables that correspond to its read paths.

### 5.2. INSERT into the Device Table

```sql
INSERT INTO sdc_event_lab.events_by_device_day
(tenant_id, device_id, event_day, event_at, event_id,
 user_id, event_type, received_at, payload)
VALUES (
    11111111-1111-4111-8111-111111111111,
    22222222-2222-4222-8222-222222222222,
    '2026-11-25',
    '2026-11-25T09:15:00.123Z',
    aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa,
    33333333-3333-4333-8333-333333333333,
    'USER_ACTION',
    '2026-11-25T09:15:01.200Z',
    'Opened dashboard'
);
```

### 5.3. INSERT into the User Table

```sql
INSERT INTO sdc_event_lab.events_by_user_day
(tenant_id, user_id, event_day, event_at, event_id,
 device_id, event_type, received_at, payload)
VALUES (
    11111111-1111-4111-8111-111111111111,
    33333333-3333-4333-8333-333333333333,
    '2026-11-25',
    '2026-11-25T09:15:00.123Z',
    aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa,
    22222222-2222-4222-8222-222222222222,
    'USER_ACTION',
    '2026-11-25T09:15:01.200Z',
    'Opened dashboard'
);
```

### 5.4. INSERT into the Tenant Feed

```sql
INSERT INTO sdc_event_lab.events_by_tenant_hour_shard
(tenant_id, ingest_hour, shard, received_at, event_id,
 device_id, user_id, event_type, event_at, payload)
VALUES (
    11111111-1111-4111-8111-111111111111,
    '2026-11-25T09:00:00Z',
    3,
    '2026-11-25T09:15:01.200Z',
    aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa,
    22222222-2222-4222-8222-222222222222,
    33333333-3333-4333-8333-333333333333,
    'USER_ACTION',
    '2026-11-25T09:15:00.123Z',
    'Opened dashboard'
);
```

### 5.5. INSERT into the Point Lookup Table

```sql
INSERT INTO sdc_event_lab.events_by_id
(tenant_id, event_id, device_id, user_id,
 event_at, received_at, event_type, payload)
VALUES (
    11111111-1111-4111-8111-111111111111,
    aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa,
    22222222-2222-4222-8222-222222222222,
    33333333-3333-4333-8333-333333333333,
    '2026-11-25T09:15:00.123Z',
    '2026-11-25T09:15:01.200Z',
    'USER_ACTION',
    'Opened dashboard'
);
```

Four separate INSERTs illustrate the model. **They do not have multi-table SQL transactions**. If the third operation fails, the first two tables may already have been written. Section 14 covers retries, small logged batches, and reconciliation.

### 5.6. Adding a Second Event in the Same Millisecond

```sql
INSERT INTO sdc_event_lab.events_by_device_day
(tenant_id, device_id, event_day, event_at, event_id,
 user_id, event_type, received_at, payload)
VALUES (
    11111111-1111-4111-8111-111111111111,
    22222222-2222-4222-8222-222222222222,
    '2026-11-25',
    '2026-11-25T09:15:00.123Z',
    bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb,
    33333333-3333-4333-8333-333333333333,
    'USER_ACTION',
    '2026-11-25T09:15:01.250Z',
    'Clicked button'
);
```

Both events have the **same `event_at`** but different `event_id` values, so there will be **two rows**. If the primary key only had `event_at`, the later mutation would overwrite the previous row's values.

The lab only seeds the second event into the **device table** to verify timestamp collision. In a production pipeline, if it is a valid event for user/tenant, all required read models must be written and divergence across them monitored.

## 6. Pattern Q1: Latest Events of a Device

### 6.1. One Day, One Partition

```sql
SELECT event_at, event_id, event_type, received_at, payload
FROM sdc_event_lab.events_by_device_day
WHERE tenant_id = 11111111-1111-4111-8111-111111111111
  AND device_id = 22222222-2222-4222-8222-222222222222
  AND event_day = '2026-11-25'
LIMIT 50;
```

The query knows the **entire partition key**. Because the schema specifies `event_at DESC`, newer events **appear first within the partition**. `LIMIT 50` caps the number of rows returned by the query.

No `ALLOW FILTERING` is needed, no sorting of a million-row `List` in Java is needed, and no separate index on `event_at` is required.

### 6.2. Reading Within a Time Range

```sql
SELECT event_at, event_id, event_type, payload
FROM sdc_event_lab.events_by_device_day
WHERE tenant_id = 11111111-1111-4111-8111-111111111111
  AND device_id = 22222222-2222-4222-8222-222222222222
  AND event_day = '2026-11-25'
  AND event_at >= '2026-11-25T09:00:00Z'
  AND event_at <  '2026-11-25T10:00:00Z'
LIMIT 100;
```

This is a **half-open interval `[from, to)`**: inclusive of the start bound and exclusive of the end bound. It is convenient when chaining consecutive windows and avoids double-counting events falling right on the boundary.

For CQL `timestamp`, conditions use **millisecond resolution**. If Java receives an `Instant` with nanoseconds, normalize the rounding/truncation rule and test boundary behavior.

### 6.3. Why Only WHERE device_id Is Wrong

```sql
-- Wrong access pattern for this table:
SELECT *
FROM sdc_event_lab.events_by_device_day
WHERE device_id = 22222222-2222-4222-8222-222222222222;
```

Because the partition key is **`(tenant_id, device_id, event_day)`**. Cassandra needs all components to route the read; `device_id` cannot be assumed globally unique when the schema/authorization requires tenant scoping.

If an API wants “all events of a device over 90 days”, the application must **resolve the 90 buckets**, and **cap the number of days/partitions** allowed in a single request. If the workload frequently needs unbounded timelines, consider a different read model or a dedicated export mechanism.

### 6.4. Querying the 50 Latest Events Across Multiple Days

If the current day only has 5 rows, while the API needs 50:

1. Read the **current day** partition with `LIMIT 50`.
2. If fewer than 50 rows are returned, read the **previous day** for the remaining count.
3. Repeat until enough rows are collected or the **day limit** is reached, e.g., at most 7 days.
4. Merge results by `event_at DESC, event_id ASC`, accounting for late events and UTC timezone.

**Do not** issue a query without a `WHERE` clause to let Cassandra “find 50 events across the whole table”. That is an uncontrolled wide scan.

### 6.5. Device Timeline Is Not Current State

An event time-series table serves **history**. If the UI needs the “current ONLINE/OFFLINE status”, a dedicated **current-state table by device ID** (latest-state read model) may be needed, rather than reading thousands of events every time and deriving the state.

Ensure state updates follow appropriate ordering/clock policies; a late-arriving event should not automatically overwrite the current state if business rules require monotonic state.

## 7. Pattern Q2: Events by User Within a Tenant

### 7.1. Reading the Activity Timeline

```sql
SELECT event_at, event_id, device_id, event_type, payload
FROM sdc_event_lab.events_by_user_day
WHERE tenant_id = 11111111-1111-4111-8111-111111111111
  AND user_id = 33333333-3333-4333-8333-333333333333
  AND event_day = '2026-11-25'
LIMIT 30;
```

This differs from the device query only in the **table** and **partition key**. That is why the application writes a user-associated event into the `events_by_user_day` read model at ingest time (or updates it via a projection pipeline).

**Do not** run:

```sql
-- Does not match the events_by_device_day schema:
SELECT *
FROM sdc_event_lab.events_by_device_day
WHERE user_id = 33333333-3333-4333-8333-333333333333;
```

`user_id` in the device table is a regular column. It is not sufficient to query a user timeline by partition. `ALLOW FILTERING` can force Cassandra to discard huge amounts of data.

### 7.2. One User Using Multiple Devices

Suppose user U uses devices A and B on the same day. Because `events_by_user_day` uses `(tenant_id, user_id, event_day)`, events from both A and B belong to the **same user/day partition**, allowing the UI to read the user's timeline without fanning out across individual devices.

In return:

- An extremely high-volume user can create a **hot partition**.
- Storing events by user requires accurately identifying the user at event time.
- Anonymous or background device events may not have a user.
- If filtering specifically by device **within a user timeline** is needed at high load, a more specialized read model may be required.

### 7.3. Multi-Tenant Identity

`user_id` may collide across tenants, especially when user IDs come from external systems. **Do not use `user_id` alone as the partition key** if data must be isolated per tenant.

For example:

```text
Tenant A, User U -> partition (A, U, 2026-11-25)
Tenant B, User U -> partition (B, U, 2026-11-25)
```

This separation exists in the key and query. However, that is only **logical separation via schema**. The application must still verify tenant authorization before executing SELECT.

### 7.4. Events Without a userId

For example, `DEVICE_HEARTBEAT` without a valid user:

- Still write to `events_by_device_day`.
- Still write to `events_by_tenant_hour_shard` if the tenant feed requires it.
- **Do not write** to `events_by_user_day`.

Do not create a “user `00000000-...`” grouping all userless events into one partition, as it can become a hotspot and distort business semantics.

### 7.5. By User Across Multiple Days

For a query over `[2026-11-24T23:30Z, 2026-11-25T00:30Z)`, events belong to **two partitions** by `event_day`:

```text
(tenant_id, user_id, 2026-11-24)
(tenant_id, user_id, 2026-11-25)
```

The application executes two CQL queries by day and merges them. A single `ORDER BY event_at DESC` does not simultaneously sort data across both partitions.

## 8. Pattern Q3: Tenant-Wide Activity Feed

### 8.1. Why Partitioning Only by tenant_id Is Risky

A naive design:

```sql
-- Anti-pattern for high-traffic tenants:
PRIMARY KEY ((tenant_id), received_at, event_id)
```

creates **an ever-growing partition per tenant**, which easily becomes a write hot partition. Long retention, high event volume, and wide range reads will strain disk, SSTables, compaction, coordinators, and repair.

Time bucketing bounds partition width, while **sharding** spreads load for the same tenant within a bucket. The two techniques solve different aspects of scale.

### 8.2. Bucketing by Ingest Hour

Chosen schema:

```sql
PRIMARY KEY (
    (tenant_id, ingest_hour, shard),
    received_at,
    event_id
)
```

`ingest_hour` is derived from **`received_at`**, truncated **down to the start of the UTC hour**.

For example:

```text
received_at = 2026-11-25T09:15:01.200Z
ingest_hour = 2026-11-25T09:00:00.000Z
```

Do not compute `ingest_hour` from `event_at`, because an event that occurred yesterday but was ingested this morning must appear in the **current hour's “newly received” feed**.

### 8.3. Shard Is a Deterministic Rule, Not a Random Number per Retry

Suppose there are 8 shards (`0..7`). A deterministic mapping function:

```java
import java.util.UUID;

public final class TenantShard {

    public static short forEvent(UUID eventId, int shardCount) {
        if (eventId == null || shardCount <= 0 ||
            shardCount > Short.MAX_VALUE) {
            throw new IllegalArgumentException("Invalid shard config");
        }
        return (short) Math.floorMod(
            eventId.hashCode(), shardCount
        );
    }
}
```

`UUID.hashCode()` is used here for illustration to select a deterministic shard for **the same UUID**; actual distribution should be measured. In production, a stable hash with better distribution characteristics can be used, but **do not change the shard algorithm/shardCount arbitrarily**: older events may reside in different shards, and readers must know historical configurations.

**Do not choose a shard with `new Random().nextInt(8)` on each retry**. Doing so can write one logical event to multiple different partitions, causing hard-to-reconcile duplicates.

### 8.4. Querying One Shard of One Hour

```sql
SELECT received_at, event_id, device_id, user_id,
       event_type, event_at, payload
FROM sdc_event_lab.events_by_tenant_hour_shard
WHERE tenant_id = 11111111-1111-4111-8111-111111111111
  AND ingest_hour = '2026-11-25T09:00:00Z'
  AND shard = 3
LIMIT 50;
```

This targets **one partition**: tenant + hour + shard. CQL returns rows ordered by `received_at DESC, event_id ASC` within the partition.

### 8.5. Tenant-Wide Feed Must Read Multiple Shards and Merge

To return the **50 latest tenant-wide events for hour 09:00**, assuming 8 shards:

1. Read the **8 partitions** for `shard = 0..7`, each query with `LIMIT 50`.
2. Each partition returns results already sorted by `received_at DESC` with tie-break `event_id ASC`.
3. The application performs a **k-way merge** on the streams and takes the top 50 events using a consistent tie-breaker.
4. If the current hour has fewer than 50, continue to the previous hour, up to a **maximum hour limit**.
5. Enforce timeouts and concurrency limits instead of firing unbounded queries for all shards/hours.

```mermaid
flowchart TD
    R["GET /tenants/T/events?limit=50"] --> H["Select UTC hours to read"]
    H --> S0["Query shard 0"]
    H --> S1["Query shard 1"]
    H --> S2["Query shard 2"]
    H --> S7["... shard 7"]
    S0 --> M["Merge by received_at DESC, event_id ASC"]
    S1 --> M
    S2 --> M
    S7 --> M
    M --> L["Return up to 50 rows"]
    L --> P{"Reached 50?"}
    P -->|"No"| H2["Read previous hour if within limit"]
    P -->|"Yes"| Done["Done"]
```

**Ordering note:** when merging/paginating in Java, the comparator for `UUID` must match the ordering defined in CQL—do not assume `java.util.UUID.compareTo` always matches Cassandra's comparator for every UUID type. For screens that do not depend on the physical tie-break order of same-millisecond events, define a consistent tie-breaker in the API and merge strictly according to that contract.

### 8.6. When Should You Not Shard?

If a tenant only has a few dozen events per hour, eight shards can increase a feed read from **1 to 8 queries** without meaningfully reducing load. In that case, a single partition by `(tenant_id, ingest_hour)` can be simpler.

If a tenant has hundreds of thousands of events per minute, one hour × eight shards may still be too wide/hot. Consider shorter buckets or more shards, based on **write rate, row size, p95/p99, and read cost**.

**Key trade-off:** more shards spread writes further, but tenant-wide feed reads must fan out and merge across more partitions.

### 8.7. Querying by Event Type at the Tenant Level Is a Different Access Pattern

This query:

```sql
-- event_type is a regular column, not a key of this table:
SELECT *
FROM sdc_event_lab.events_by_tenant_hour_shard
WHERE tenant_id = ?
  AND event_type = 'ALERT'
ORDER BY received_at DESC;
```

is not efficiently supported by the current table; `ingest_hour` and `shard` are also missing.

If `event_type` is a frequent dashboard filter, consider a dedicated table such as:

```sql
CREATE TABLE IF NOT EXISTS sdc_event_lab.alerts_by_tenant_hour_shard (
    tenant_id uuid,
    ingest_hour timestamp,
    shard smallint,
    received_at timestamp,
    event_id uuid,
    device_id uuid,
    event_type text,
    PRIMARY KEY (
        (tenant_id, ingest_hour, shard),
        received_at,
        event_id
    )
) WITH CLUSTERING ORDER BY (
    received_at DESC,
    event_id ASC
);
```

The write path **only inserts events that are actually ALERTs** into this table. This is a **dedicated read model pre-filtered at write time**, not Cassandra automatically “turning every regular column into an index”. If all event types need to be dynamically selectable, evaluate SAI/secondary indexes or a table keyed by `(tenant_id, event_type, bucket, shard)` with appropriate read fan-out.

## 9. Pattern Q4: Looking Up One Event by Tenant and ID

```sql
SELECT event_id, device_id, user_id, event_at,
       received_at, event_type, payload
FROM sdc_event_lab.events_by_id
WHERE tenant_id = 11111111-1111-4111-8111-111111111111
  AND event_id = aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa;
```

With `PRIMARY KEY ((tenant_id, event_id))`, this is a properly keyed point lookup.

Do not use `WHERE event_id = ...` assuming Cassandra will infer the tenant automatically. Even if IDs are globally unique UUIDs, the schema mandates that **`tenant_id` must be present** in the composite partition key.

Side benefit: an API receiving `eventId` can load metadata (`device_id`/`event_at`) from the point table and then know the full keys when inspecting or projecting to timeline tables. However, two read models may be **temporarily out of sync** if the pipeline writes one table before the other.

## 10. Normalizing Timestamps and Keys Before Writing

### 10.1. Use UTC and Milliseconds

CQL `timestamp` represents **milliseconds since the Unix epoch**. Java `Instant` can carry nanoseconds; when stored in Cassandra, precision finer than milliseconds is not preserved.

Therefore, normalize when constructing keys:

```java
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneOffset;
import java.time.temporal.ChronoUnit;

public final class TimeBuckets {

    public static Instant cqlTimestamp(Instant value) {
        if (value == null) {
            throw new IllegalArgumentException("Instant is required");
        }
        return value.truncatedTo(ChronoUnit.MILLIS);
    }

    public static LocalDate eventDayUtc(Instant eventAt) {
        return LocalDate.ofInstant(
            cqlTimestamp(eventAt),
            ZoneOffset.UTC
        );
    }

    public static Instant ingestHourUtc(Instant receivedAt) {
        return cqlTimestamp(receivedAt).truncatedTo(
            ChronoUnit.HOURS
        );
    }
}
```

**Critical boundary:** `event_day` is always derived from `event_at`; `ingest_hour` is derived from `received_at`. Do not arbitrarily use the OS timezone/`LocalDate.now()`, as it can produce wrong buckets across UTC midnight.

### 10.2. Event ID Must Be Stable Across Retries

Cassandra treats rows with the **same full primary key components** as the same row. If a retry generates a new `UUID.randomUUID()`, one logical event becomes two rows across all timeline tables.

Rules:

- If the source already provides a unique event ID, **preserve that ID**.
- If an ID must be generated, generate it **once** before persisting and carry it in the message/command during retries.
- Never generate a new ID inside each attempt of a retry operator.
- For strict create-only semantics, consider CAS/`IF NOT EXISTS` at the idempotency source; do not rely on random UUIDs to deduplicate on their own.

### 10.3. Late Arrival Is Normal Data

A device event that occurred at `2026-11-24T23:58Z` but is only received at `2026-11-25T09:00Z`:

```text
events_by_device_day        -> event_day = 2026-11-24
events_by_user_day          -> event_day = 2026-11-24 (if user present)
events_by_tenant_hour_shard -> ingest_hour = 2026-11-25T09:00Z
```

Do not “rewrite” `event_at` to the ingest time just to make it show up on the latest page of the device timeline, as doing so corrupts event-time semantics. If the UI needs both orders, keep **two read models or two time axes** as shown above.

## 11. Spring Data Cassandra: Mapping the Device Table

### 11.1. Composite Key `EventDeviceKey`

```java
import java.io.Serializable;
import java.time.Instant;
import java.time.LocalDate;
import java.util.Objects;
import java.util.UUID;

import org.springframework.data.cassandra.core.cql.Ordering;
import org.springframework.data.cassandra.core.cql.PrimaryKeyType;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyClass;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;

@PrimaryKeyClass
public class EventDeviceKey implements Serializable {

    @PrimaryKeyColumn(
        name = "tenant_id", ordinal = 0,
        type = PrimaryKeyType.PARTITIONED
    )
    private UUID tenantId;

    @PrimaryKeyColumn(
        name = "device_id", ordinal = 1,
        type = PrimaryKeyType.PARTITIONED
    )
    private UUID deviceId;

    @PrimaryKeyColumn(
        name = "event_day", ordinal = 2,
        type = PrimaryKeyType.PARTITIONED
    )
    private LocalDate eventDay;

    @PrimaryKeyColumn(
        name = "event_at", ordinal = 3,
        type = PrimaryKeyType.CLUSTERED,
        ordering = Ordering.DESCENDING
    )
    private Instant eventAt;

    @PrimaryKeyColumn(
        name = "event_id", ordinal = 4,
        type = PrimaryKeyType.CLUSTERED,
        ordering = Ordering.ASCENDING
    )
    private UUID eventId;

    public EventDeviceKey() {}

    public EventDeviceKey(
        UUID tenantId,
        UUID deviceId,
        LocalDate eventDay,
        Instant eventAt,
        UUID eventId
    ) {
        this.tenantId = tenantId;
        this.deviceId = deviceId;
        this.eventDay = eventDay;
        this.eventAt = eventAt;
        this.eventId = eventId;
    }

    public UUID getTenantId() { return tenantId; }
    public void setTenantId(UUID value) { tenantId = value; }

    public UUID getDeviceId() { return deviceId; }
    public void setDeviceId(UUID value) { deviceId = value; }

    public LocalDate getEventDay() { return eventDay; }
    public void setEventDay(LocalDate value) { eventDay = value; }

    public Instant getEventAt() { return eventAt; }
    public void setEventAt(Instant value) { eventAt = value; }

    public UUID getEventId() { return eventId; }
    public void setEventId(UUID value) { eventId = value; }

    @Override
    public boolean equals(Object object) {
        if (this == object) return true;
        if (!(object instanceof EventDeviceKey other)) return false;
        return Objects.equals(tenantId, other.tenantId)
            && Objects.equals(deviceId, other.deviceId)
            && Objects.equals(eventDay, other.eventDay)
            && Objects.equals(eventAt, other.eventAt)
            && Objects.equals(eventId, other.eventId);
    }

    @Override
    public int hashCode() {
        return Objects.hash(
            tenantId, deviceId, eventDay, eventAt, eventId
        );
    }
}
```

With this key:

- `tenant_id`/`device_id`/`event_day` are the **three parts of the composite partition key**.
- `event_at`/`event_id` are **clustering columns**.
- `Ordering.DESCENDING/ASCENDING` must match the **actual CQL schema**; annotations do not migrate production primary keys automatically.
- `Instant` is stored at **millisecond** precision when mapped to a CQL timestamp. Normalize before creating the key to avoid mismatches in Java object comparisons after readback.

### 11.2. Entity `EventByDevice`

```java
import java.time.Instant;
import java.util.UUID;

import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("events_by_device_day")
public class EventByDevice {

    @PrimaryKey
    private EventDeviceKey key;

    @Column("user_id")
    private UUID userId;

    @Column("event_type")
    private String eventType;

    @Column("received_at")
    private Instant receivedAt;

    @Column("payload")
    private String payload;

    public EventByDevice() {}

    public EventByDevice(
        EventDeviceKey key,
        UUID userId,
        String eventType,
        Instant receivedAt,
        String payload
    ) {
        this.key = key;
        this.userId = userId;
        this.eventType = eventType;
        this.receivedAt = receivedAt;
        this.payload = payload;
    }

    public EventDeviceKey getKey() { return key; }
    public void setKey(EventDeviceKey value) { key = value; }

    public UUID getUserId() { return userId; }
    public void setUserId(UUID value) { userId = value; }

    public String getEventType() { return eventType; }
    public void setEventType(String value) { eventType = value; }

    public Instant getReceivedAt() { return receivedAt; }
    public void setReceivedAt(Instant value) { receivedAt = value; }

    public String getPayload() { return payload; }
    public void setPayload(String value) { payload = value; }
}
```

This entity is mapped **specifically to the device table**. To use `CassandraTemplate.insert` for user/tenant tables, separate entity/key classes or **prepared CQL** are required. Do not arbitrarily override `@Table` names at runtime to reuse one object across all tables.

### 11.3. Building the Entity with Accurate eventDay

```java
public EventByDevice forDevice(EventCommand command) {
    Instant at = TimeBuckets.cqlTimestamp(command.eventAt());
    Instant received = TimeBuckets.cqlTimestamp(
        command.receivedAt()
    );

    EventDeviceKey key = new EventDeviceKey(
        command.tenantId(),
        command.deviceId(),
        TimeBuckets.eventDayUtc(at),
        at,
        command.eventId()
    );

    return new EventByDevice(
        key,
        command.userId(),
        command.eventType(),
        received,
        command.payload()
    );
}
```

`EventCommand` in the example is the input DTO declared in Section 13. This is a **fragment** placed inside a service/factory. Do not generate `eventId` inside the entity conversion method if the command already carries a stable ID—doing so breaks idempotency.

## 12. Repository and CassandraTemplate for Reading Device Timelines

### 12.1. Repository with @Query

```java
import java.time.Instant;
import java.time.LocalDate;
import java.util.List;
import java.util.UUID;

import org.springframework.data.cassandra.repository.CassandraRepository;
import org.springframework.data.cassandra.repository.Query;

public interface EventByDeviceRepository
        extends CassandraRepository<EventByDevice, EventDeviceKey> {

    @Query("""
        SELECT *
        FROM events_by_device_day
        WHERE tenant_id = ?0
          AND device_id = ?1
          AND event_day = ?2
          AND event_at >= ?3
          AND event_at < ?4
        LIMIT ?5
        """)
    List<EventByDevice> findInWindow(
        UUID tenantId,
        UUID deviceId,
        LocalDate eventDay,
        Instant fromInclusive,
        Instant toExclusive,
        int limit
    );
}
```

This is CQL **with positional bind markers**, without concatenating raw input into query text. The table name omits the keyspace assuming Spring is connected to **`sdc_event_lab`** as its default keyspace.

When `findInWindow(...)` returns a `List`, the application should validate that `limit` is small and has an upper bound, such as `1..100`. Never issue an unbounded query without `LIMIT` and materialize an entire partition in the heap.

### 12.2. Reading with CassandraTemplate and Criteria

```java
import java.time.Instant;
import java.time.LocalDate;
import java.util.List;
import java.util.UUID;

import org.springframework.data.cassandra.core.CassandraTemplate;
import org.springframework.data.cassandra.core.query.Criteria;
import org.springframework.data.cassandra.core.query.Query;

public class EventDeviceReader {

    private final CassandraTemplate template;

    public EventDeviceReader(CassandraTemplate template) {
        this.template = template;
    }

    public List<EventByDevice> readWindow(
        UUID tenantId,
        UUID deviceId,
        LocalDate day,
        Instant from,
        Instant to,
        int limit
    ) {
        if (!from.isBefore(to) || limit < 1 || limit > 100) {
            throw new IllegalArgumentException(
                "Invalid range or limit"
            );
        }

        Query query = Query.query(
            Criteria.where("tenant_id").is(tenantId),
            Criteria.where("device_id").is(deviceId),
            Criteria.where("event_day").is(day),
            Criteria.where("event_at").gte(from),
            Criteria.where("event_at").lt(to)
        ).limit(limit);

        return template.select(query, EventByDevice.class);
    }
}
```

`Query.query(Criteria...)`, `gte(...)`/`lt(...)`, and `limit(...)` are Spring Data Cassandra 4.5 APIs. **Always capture the return value of `limit(...)`** because `Query` settings follow immutable builder semantics that return a new `Query`. Do not discard the return value and expect the limit to apply.

### 12.3. Do Not Sort Arbitrarily with Pageable

In Cassandra, `Sort.by("eventType")` does not make the server sort all events by `event_type` if that column is not part of the clustering order. Only use orderings valid for the schema, or design a read model for the new criteria.

In this table, queries already return `event_at DESC, event_id ASC` by default. Arbitrary `Sort`/`ORDER BY` clauses can cause CQL errors and/or cause code to misinterpret results.

### 12.4. How Does Repository Differ from CqlTemplate?

- Repository: accepts `EventByDevice` and maps the composite primary key automatically.
- `CassandraTemplate`: builds queries using `Criteria` while still using entity mapping.
- `CqlTemplate`/driver: writes raw CQL, maps `Row`/DTOs manually, and manages prepared statements.
- All three run on **the same Cassandra storage**; abstractions **do not eliminate** the cost of multi-partition scans, counts, tombstones, or paging.

## 13. Ingest Flow: One Logical Event, Multiple Tables

### 13.1. Input DTO

```java
import java.time.Instant;
import java.util.UUID;

public record EventCommand(
    UUID tenantId,
    UUID deviceId,
    UUID userId,
    UUID eventId,
    String eventType,
    Instant eventAt,
    Instant receivedAt,
    String payload
) {}
```

**Data constraints:**

- `tenantId`, `deviceId`, `eventId`, `eventType`, `eventAt`, `receivedAt` are required.
- `userId` may be **null** when the event does not belong to a specific user.
- `eventId` must be a **stable ID for the logical event**, possibly supplied by upstream.
- `eventAt` may originate from a device, so timestamps too far in the past/future should be validated.
- `receivedAt` should be set using a controlled ingestion clock, rather than fully trusting a client's raw payload.

### 13.2. Write Fan-Out Diagram

```mermaid
sequenceDiagram
    participant API as Ingest API
    participant V as Validation / ID policy
    participant D as Device model
    participant U as User model
    participant T as Tenant feed
    participant I as Point lookup
    API->>V: EventCommand
    V->>V: UTC normalize, shard, stable ID
    V->>D: INSERT by device/day
    opt userId is present
        V->>U: INSERT by user/day
    end
    V->>T: INSERT by tenant/hour/shard
    V->>I: INSERT by tenant/eventId
    Note over V,I: Tables have independent partitions and read visibility
```

Writing to multiple tables is **intentional denormalization**, but requires a retry/partial-failure policy; do not treat four `INSERT` calls as an SQL transaction.

### 13.3. Prepared INSERT into the Tenant Feed

Example code using the Java driver to write to the tenant read model:

```java
import java.time.Instant;
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;

public final class TenantFeedWriter {

    private final CqlSession session;
    private final PreparedStatement insert;

    public TenantFeedWriter(CqlSession session) {
        this.session = session;
        this.insert = session.prepare("""
            INSERT INTO sdc_event_lab.events_by_tenant_hour_shard
            (tenant_id, ingest_hour, shard, received_at, event_id,
             device_id, user_id, event_type, event_at, payload)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """);
    }

    public void write(EventCommand command, int shardCount) {
        Instant eventAt = TimeBuckets.cqlTimestamp(
            command.eventAt()
        );
        Instant receivedAt = TimeBuckets.cqlTimestamp(
            command.receivedAt()
        );
        Instant hour = TimeBuckets.ingestHourUtc(receivedAt);
        short shard = TenantShard.forEvent(
            command.eventId(), shardCount
        );

        session.execute(insert.bind(
            command.tenantId(),
            hour,
            shard,
            receivedAt,
            command.eventId(),
            command.deviceId(),
            command.userId(),
            command.eventType(),
            eventAt,
            command.payload()
        ));
    }
}
```

**Note on optional columns:** if `userId` is null, binding `null` in the driver for a regular column has specific CQL semantics (it can create tombstones on some write paths). In high-volume pipelines, consider **UNSET** or a mutation omitting null columns, according to driver APIs and schema rules, to avoid unnecessary tombstones. Skipping `events_by_user_day` for userless events is required by business logic, though it does not mean every remaining table must drop the user column.

### 13.4. Writing the Device Table with Spring Data

```java
import org.springframework.data.cassandra.core.CassandraTemplate;

public final class DeviceEventWriter {

    private final CassandraTemplate template;

    public DeviceEventWriter(CassandraTemplate template) {
        this.template = template;
    }

    public void write(EventCommand command) {
        Instant at = TimeBuckets.cqlTimestamp(command.eventAt());
        EventDeviceKey key = new EventDeviceKey(
            command.tenantId(),
            command.deviceId(),
            TimeBuckets.eventDayUtc(at),
            at,
            command.eventId()
        );

        EventByDevice entity = new EventByDevice(
            key,
            command.userId(),
            command.eventType(),
            TimeBuckets.cqlTimestamp(command.receivedAt()),
            command.payload()
        );

        template.insert(entity);
    }
}
```

This is **one write** into the device table. If additional writers for user/tenant are invoked, earlier commands may already be applied before a later command fails. `template.insert(...)` does not coordinate multiple tables into a transaction.

### 13.5. If User Is Absent

An ingest pipeline must check:

```text
if command.userId != null:
    write events_by_user_day
else:
    skip user projection

always write device projection if device is valid
write tenant feed by ingest hour/shard
write point-lookup projection if API needs it
```

This is pseudocode. Do not invent a dummy user ID just so “the user table always has a row”; it is both semantically wrong and risks creating a hot partition.

## 14. Consistency Across Read Models

### 14.1. One Event, Multiple Partitions

Even when all four tables store the same event, they span **multiple table-partitions**:

```text
Device table:  (T, D, event_day)
User table:    (T, U, event_day)
Tenant table:  (T, ingest_hour, shard)
ID table:      (T, event_id)
```

Therefore, a reader may see the event in the device timeline before seeing it in the tenant feed if ingestion performs separate writes.

### 14.2. Small LOGGED Batches Can Help Eventual Completion, Not Multi-Table Isolation

When you genuinely need a **small group of related mutations** to complete together, a Cassandra **LOGGED batch** uses a batchlog to aid eventual completion upon failure. However:

- **There is no snapshot isolation across multiple partitions**.
- Readers may temporarily see the new device table while the user table still shows old state.
- Large batches spanning many partitions are an anti-pattern, not a bulk import accelerator.
- A timeout does not prove the batch was not applied.
- There is no SQL transaction spanning Kafka, HTTP services, or payment systems.

If the pipeline tolerates eventual consistency, another option is **idempotent writes + retries + reconciliation**. Choose based on SLAs/invariants, not merely to “make fewer network calls”.

### 14.3. Reconciling by Event ID

Every projection stores the **stable `event_id`**, allowing the system to:

1. Identify a single event from upstream.
2. Check whether the event is present in each read model.
3. Retry only the missing projections.
4. Avoid duplicating the event when a request is re-sent.
5. Handle deletion/retention across tables without relying on joins.

**Do not run full-table `COUNT(*)` to “reconcile every minute”**. At scale, use pipelines/checkpoints, sampling, event logs, or batch/time-bucket reconciliation.

### 14.4. Updates and Deletes Must Touch All Relevant Views

An event deleted under privacy/retention rules that still remains in `events_by_user_day` is a system bug. You must:

- Retain enough keys or metadata to delete from **each projection**.
- Define permissions and retention periods per table.
- Guard against races between ingest and delete pipelines.
- Monitor projection errors and queue backlogs.
- Remember that `DELETE`/TTL creates tombstones; bytes are reclaimed by compaction when safe, not immediately.

## 15. Paging: One Partition vs. Multiple Buckets or Shards

### 15.1. `LIMIT` Differs from Page Size

| Mechanism | Meaning | Automatically stops reading the rest? |
|---|---|---|
| CQL `LIMIT 50` | Maximum number of rows for **that query** | Yes, per query |
| Driver `setPageSize(50)` | Target number of rows per **single page** | No, the query may have subsequent pages |
| Spring `CassandraPageRequest.first(50)` | Forward-only pagination using paging state | Does not create a long-lived snapshot |
| Next query to another day/shard | Reads a **different partition** | Must merge and throttle separately |

A single query by **device/day** is easier to page than a tenant feed requiring **multiple shards**. A single Cassandra cursor applies to **one specific query**, not automatically across eight different queries.

### 15.2. Spring Data CassandraPageRequest and Slice

Example repository method using paging instead of hardcoding `LIMIT`:

```java
import java.time.LocalDate;
import java.util.UUID;

import org.springframework.data.cassandra.repository.Query;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Slice;

public interface DeviceSliceRepository
        extends CassandraRepository<EventByDevice, EventDeviceKey> {

    @Query("""
        SELECT *
        FROM events_by_device_day
        WHERE tenant_id = ?0
          AND device_id = ?1
          AND event_day = ?2
        """)
    Slice<EventByDevice> findDay(
        UUID tenantId,
        UUID deviceId,
        LocalDate day,
        Pageable pageable
    );
}
```

Caller:

```java
import org.springframework.data.cassandra.core.query.CassandraPageRequest;
import org.springframework.data.domain.Slice;

CassandraPageRequest first = CassandraPageRequest.first(25);

Slice<EventByDevice> slice = repository.findDay(
    tenantId, deviceId, day, first
);

if (slice.hasNext()) {
    Slice<EventByDevice> second = repository.findDay(
        tenantId, deviceId, day, slice.nextPageable()
    );
}
```

`CassandraPageRequest` supports **forward-only** pagination; do not assume you can jump straight to page 100 like SQL `OFFSET 2500`. `Slice` is useful because it avoids counting total rows, whereas `Page` with total counts is usually expensive in Cassandra.

### 15.3. Cursor Across Multiple Days

If returning the 25 latest events of a device across multiple day buckets, the business cursor needs to know:

- `tenantId`, `deviceId`.
- **The `event_day` currently being read**.
- Paging state of the current partition query or **enough clustering keys** to resume.
- Remaining time range or day scan budget.
- Query/configuration version info if the API supports multiple filter types.

If `event_at` is used as a cursor without `event_id`, same-millisecond events can be skipped on the next page.

**Paging state is not a transactional snapshot**: late events, TTL expirations, deletes, or retries can shift results across pages.

### 15.4. Multi-Shard Tenant-Wide Cursor

With 8 shards, an opaque cursor may require **8 continuation positions** for the current hour, plus the hour position, filter parameters, and k-way merge state. You cannot send a single Cassandra paging state from shard 3 and treat it as the combined position of shards 0..7.

A safe algorithm must define:

1. A consistent feed-wide comparator.
2. Per-shard state and unconsumed rows.
3. How to transition to the previous hour.
4. Limits on shards/hours/pages.
5. How to handle late inserts and deduplication.

That is an **application-level pagination design**, not something Spring Data does automatically via `Pageable` alone.

## 16. Tenant Isolation: Data Keys Do Not Replace Authorization

### 16.1. Having Tenant in the Partition Key Does Not Automatically Enforce Permissions

CQL:

```sql
WHERE tenant_id = ?
```

routes the data. However, a client could pass a different `tenant_id` if the API does not authenticate and authorize access.

The service must derive the tenant scope from a **trusted identity/security context**, verify the actor has permission on the tenant's device/user, and bind the verified tenant into every query.

### 16.2. Measures to Enforce

- **Authentication:** verify the actor/service caller.
- **Authorization:** check that the actor may access the tenant, device, and user.
- **Query scoping:** always bind the authorized `tenant_id` into the partition key.
- **Input validation:** bound days, `LIMIT`, event types, shards/buckets, and page sizes.
- **Resource isolation:** rate limits, concurrency controls, and quotas for large tenants.
- **Observability:** log queries by operation/tenant with appropriate anonymization, never logging sensitive payloads.
- **Retention/deletion:** delete every copy belonging to a tenant per data policy.

### 16.3. Avoid Assuming Device IDs Are Globally Unique

Some systems assign device IDs within a tenant scope, or ingest data from third-party vendors. Omitting tenant from keys and authorization allows a `device_id` to collide or be guessed. Composite keys `(tenant_id, device_id, bucket)` express scope, but **do not replace** verifying the tenant-device relationship.

## 17. TTL and Compaction for Event Data

### 17.1. Business Retention

A common requirement: keep telemetry for 30 days, user activity for 90 days, and tenant audits for one year. When replicating one event into three tables, **retention can differ per table**.

For example, creating a **new** table dedicated to 30-day telemetry:

```sql
CREATE TABLE IF NOT EXISTS sdc_event_lab.telemetry_30d_by_device_day (
    tenant_id uuid,
    device_id uuid,
    event_day date,
    event_at timestamp,
    event_id uuid,
    value double,
    PRIMARY KEY (
        (tenant_id, device_id, event_day),
        event_at,
        event_id
    )
) WITH CLUSTERING ORDER BY (
    event_at DESC,
    event_id ASC
)
AND default_time_to_live = 2592000;
```

`2592000` seconds = 30 days. CQL TTL applies to **written values** (and expiration metadata); it does not mean “automatically delete all events with `event_at` older than now minus 30 days”.

### 17.2. TTL Is Measured from Write Time, Not event_at

A late event whose `event_at` was 29 days ago but is **newly ingested** will normally start its TTL **from the new write** if `USING TTL`/default TTL is used. It may then stay alive for 30 days **from write time**, rather than just one more day until event+30.

If retention must follow **event time** (absolute event age), ingestion needs to calculate the remaining TTL itself or reject/archive already-expired events. For strict legal/retention compliance, design specifically around clocks, timestamp validity, and auditing.

### 17.3. Tombstones and gc_grace

When TTL expires, regular values are treated as expired/tombstones, but SSTables are not physically deleted immediately. `gc_grace_seconds` and compaction/repair govern safe tombstone cleanup; **they do not extend the time a value remains visible to SELECT**.

Many short-lived events in large partitions can create tombstone pressure and read latency. Do not arbitrarily lower `gc_grace_seconds` just to reclaim disk space, as doing so risks resurrecting old data if replicas are offline or repairs do not run properly.

### 17.4. TWCS and UCS

**TimeWindowCompactionStrategy (TWCS)** is often helpful for time-series/TTL workloads when data is written close to chronological order and expires orderly. It groups SSTables into time windows so expired SSTables can be dropped cleanly.

However, Cassandra 5.0 documentation also highlights **UnifiedCompactionStrategy (UCS)** as the recommended general-purpose choice for many workloads; do not blindly choose TWCS for every table containing a `timestamp`.

Be especially careful with:

- **Late data/backfills** writing old timestamps into new SSTables.
- Mixed TTL lengths or non-TTL data.
- Updates/deletes to older rows causing SSTable overlap.
- Repair/clock behavior.
- The difference between **the timestamp in the clustering key** and **the write timestamp** used by compaction.

Evaluate with benchmarks on your actual Cassandra version; do not assume having `event_at` in the schema automatically makes compaction optimal.

## 18. Performance: Partition Size, Hot Tenants, and Read Fan-Out

### 18.1. Estimate Partition Size Before Choosing a Bucket

Suppose a device records 100 events/second. Over one day:

```text
100 events/second × 86,400 seconds ≈ 8.64 million rows/day
```

That many rows in **one partition/day** can be very large, depending on row/SSTable size. Hourly or shorter buckets should be considered.

**Cassandra data modeling documentation guidelines** often advise keeping partitions under roughly 100,000 values and 100 MB, though this is only a **guideline**, not a hard cap or latency guarantee. Measure row width, workload, compaction, repair, and the hottest device.

### 18.2. Do Not Default to a One-Day Bucket

| Bucket | Pros | Trade-Offs |
|---|---|---|
| 5 minutes | Bounds partitions for very high-frequency devices | A 24-hour query must read up to 288 buckets |
| Hourly | Smaller partitions than daily, easier to bound hot writes | Weekly queries span many partitions |
| Daily | Easy to implement 1–7 day timelines | Very high-load devices can become wide partitions |
| Monthly | Fewer partitions for long queries | High risk of oversized partitions |
| Daily + shard | Stronger write distribution | Increases fan-out and merging on device/user reads |

Do not rely solely on “average tenant size”: **the largest tenant/hottest device** determines the bottleneck.

### 18.3. How Many Partitions Does One Query Read?

| Query | Table | Minimum Partitions by Design |
|---|---|---|
| Device D, day X | `events_by_device_day` | **1** |
| User U, three days | `events_by_user_day` | **3** |
| Tenant T, one hour, 8 shards | `events_by_tenant_hour_shard` | **8** |
| Tenant T, 24 hours, 8 shards | `events_by_tenant_hour_shard` | **Up to 192** if scanning all hours/shards |
| Event ID within tenant | `events_by_id` | **1** |

Counting partitions is a crucial step before tuning Java code or thread pools. For tenant feeds, if requests frequently need 24 hours across 8 shards, consider a dedicated read model/aggregation or cap the API time window.

### 18.4. Do Not Change Shard Count Without Migration

If historical data was written with 8 shards while a new writer uses 16, readers must know which time window uses which policy; otherwise old shards may be missed or queries wasted.

Changing `shardCount` requires:

- Projection/schema versioning or time-based configuration.
- A dual-read/dual-write or backfill plan.
- Compatible pagination cursors.
- Metrics to detect data loss/duplicates.
- A rollback policy.

Do not treat `shardCount` as an arbitrary runtime knob to “fix load immediately” without addressing read impact.

### 18.5. LIMIT Does Not Fix Every Wide-Scan Query

`LIMIT 20` does not eliminate the cost of scanning thousands of partitions to find 20 rows without an appropriate key filter. Cassandra may have to scan indexes/partitions/tombstones before returning 20 rows.

To keep queries cheap, **routing to the right partition + reading a clustering range** is fundamental; page size, `LIMIT`, and caching only help once the query shape is sound.

## 19. Consistency, Concurrent Writes, and Ordering

### 19.1. Consistency Level

Cassandra reads/writes can choose `LOCAL_ONE`, `LOCAL_QUORUM`, etc., depending on replication topology and SLAs. For example, `LOCAL_QUORUM` in production requires appropriate RF/datacenter configuration; do not copy RF=1 lab settings into operations.

Consistency levels govern replica acknowledgment behavior, but **they do not turn multiple SELECTs across multiple tables into a multi-partition snapshot**.

### 19.2. Event Time Is Not Write Timestamp

- `event_at`: business data, CQL `timestamp` type, millisecond resolution.
- `received_at`: ingest time, also a regular/clustering timestamp depending on the table.
- `WRITETIME(payload)`: write timestamp metadata of a live cell, measured in microseconds.
- `USING TIMESTAMP ...`: optional write timestamp override; **does not alter stored primary key/clustering order**.

Thus, a late-arriving event still has its `event_at` in an older bucket even though its write timestamp is today.

### 19.3. No System-Wide Total Order Using Timestamps Alone

Two devices may experience clock skew, or two ingest services may generate nearly identical `received_at` values. Sorting by timestamps only yields an order **according to stored values**, not an absolute causal/global order.

If the business requires strict ordering within a stream:

- A single writer/sequencer per stream.
- Offsets/sequences from a trusted source.
- CAS/LWT if conditional checks are needed.
- Explicit merge logic across streams.

**Do not promote `event_id uuid v4` into a “true sequence number”**. UUID tie-breaking provides deterministic ordering on equal timestamps; it does not reflect which event occurred first.

### 19.4. Concurrent Retries and Last-Write-Wins

Two attempts with the same `event_id` but different payloads write to **the same primary key**. Cassandra reconciles cells by write timestamps; an acknowledged write does not guarantee that mutation beats all concurrent writes.

Determine whether events are **immutable** or mutable. If immutable, use deduplication/validation so conflicting payloads cannot exist for the same event ID. For conditional updates, use appropriate LWT/idempotency policies rather than silently overwriting history.

## 20. API Design and Production Observability

### 20.1. Suggested HTTP Endpoints

| Endpoint | Read Model | Limits to Validate |
|---|---|---|
| `GET /tenants/{t}/devices/{d}/events` | `events_by_device_day` | Max days, limit, cursor |
| `GET /tenants/{t}/users/{u}/events` | `events_by_user_day` | Tenant scope, day/window |
| `GET /tenants/{t}/events` | `events_by_tenant_hour_shard` | Max hours, shards, limit, rate limit |
| `GET /tenants/{t}/events/{id}` | `events_by_id` | Tenant + event ID access permission |

These are routing suggestions; production requires concrete authentication/authorization and pagination protocols. Do not leak sensitive `payload` fields into logs or API responses just because they exist in the read model.

### 20.2. Metrics to Monitor

- **p50/p95/p99** read latency for device/user/tenant endpoints.
- Number of **table-partitions** actually touched per request.
- Rows/page, bytes/page, and total rows returned.
- Rate of queries using unintended `ALLOW FILTERING`.
- Hot tenants/devices, shard skew, largest partition.
- Write throughput per projection, retries/timeouts, and projection lag.
- Event duplicates, late arrivals, clock skew.
- Tombstones read, SSTable count, compaction/repair health.
- Client/server timeouts and workloads exceeding hourly/daily limits.

### 20.3. Logging Without Leaking Data

Tracking `tenantId`/`deviceId` may be needed for debugging, yet identifiers and payloads can be sensitive data. Use correlation IDs, masking/hashing, or cardinality-controlled metrics; do not create a metric label for every UUID if your monitoring system cannot handle very high cardinality.

### 20.4. Quick Decision Flowchart

```mermaid
flowchart TD
    Q["How does the API want to read events?"] --> D{"By a single device?"}
    D -->|"Yes"| DV["Table by_device + event bucket"]
    D -->|"No"| U{"By a single user?"}
    U -->|"Yes"| UV["Table by_user + event bucket"]
    U -->|"No"| T{"Across entire tenant?"}
    T -->|"Yes"| TV["Table by_tenant + ingest bucket"]
    TV --> S{"Hot tenant?"}
    S -->|"Yes"| SH["Add shards, read and merge with bounds"]
    S -->|"No"| NO["Bucket alone may suffice"]
    T -->|"No"| I{"Event ID known?"}
    I -->|"Yes"| ID["Point lookup by (tenant,eventId)"]
    I -->|"No"| R["Define new query, design matching read model"]
```

## 21. Integration Test: Querying by Exact Tenant/Device/Day

### 21.1. Test Prerequisites

Use a Cassandra test cluster where `sdc_event_lab` and `events_by_device_day` have been created. Spring Boot connects to the right keyspace; `@SpringBootTest` alone **does not start a Cassandra server automatically**. Testcontainers or a dedicated CI cluster can be used.

### 21.2. Testing Three Key Requirements

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.time.Instant;
import java.time.LocalDate;
import java.util.List;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class EventDeviceQueryIT {

    @Autowired
    private EventByDeviceRepository repository;

    @Test
    void shouldRespectTenantDeviceAndTimeOrder() {
        UUID tenantA = UUID.randomUUID();
        UUID tenantB = UUID.randomUUID();
        UUID device = UUID.randomUUID();
        LocalDate day = LocalDate.parse("2026-11-25");

        Instant older = Instant.parse(
            "2026-11-25T09:00:00.123Z"
        );
        Instant newer = Instant.parse(
            "2026-11-25T09:01:00.000Z"
        );

        EventByDevice a1 = new EventByDevice(
            new EventDeviceKey(
                tenantA, device, day, older, UUID.randomUUID()
            ),
            null, "SAMPLE", older, "old"
        );

        EventByDevice a2 = new EventByDevice(
            new EventDeviceKey(
                tenantA, device, day, newer, UUID.randomUUID()
            ),
            null, "SAMPLE", newer, "new"
        );

        EventByDevice b = new EventByDevice(
            new EventDeviceKey(
                tenantB, device, day, newer, UUID.randomUUID()
            ),
            null, "SAMPLE", newer, "other tenant"
        );

        repository.save(a1);
        repository.save(a2);
        repository.save(b);

        List<EventByDevice> own = repository.findInWindow(
            tenantA, device, day,
            Instant.parse("2026-11-25T09:00:00Z"),
            Instant.parse("2026-11-25T09:02:00Z"),
            10
        );

        assertThat(own).hasSize(2);
        assertThat(own.get(0).getKey().getEventAt())
            .isEqualTo(newer);
        assertThat(own.get(1).getKey().getEventAt())
            .isEqualTo(older);
        assertThat(own)
            .extracting(EventByDevice::getPayload)
            .doesNotContain("other tenant");
    }
}
```

This test proves **partition scoping and clustering order within one day** against a real Cassandra instance. It **does not prove authorization**: the HTTP service must verify the user has permission for tenant A, rather than just binding a UUID.

### 21.3. Testing Same-Millisecond Events

```java
@Test
void twoEventsAtSameMillisecondHaveDistinctKeys() {
    UUID tenantId = UUID.randomUUID();
    UUID deviceId = UUID.randomUUID();
    Instant at = Instant.parse("2026-11-25T09:00:00.123Z");
    LocalDate day = LocalDate.parse("2026-11-25");

    UUID id1 = UUID.randomUUID();
    UUID id2 = UUID.randomUUID();

    repository.save(new EventByDevice(
        new EventDeviceKey(tenantId, deviceId, day, at, id1),
        null, "A", at, "event A"
    ));
    repository.save(new EventByDevice(
        new EventDeviceKey(tenantId, deviceId, day, at, id2),
        null, "B", at, "event B"
    ));

    List<EventByDevice> result = repository.findInWindow(
        tenantId, deviceId, day,
        Instant.parse("2026-11-25T09:00:00Z"),
        Instant.parse("2026-11-25T09:01:00Z"),
        10
    );

    assertThat(result).hasSize(2);
    assertThat(result)
        .extracting(row -> row.getKey().getEventId())
        .containsExactlyInAnyOrder(id1, id2);
}
```

This is a test method fragment added to a class with `repository` injected as in Section 21.2. Do not rely on the ordering of two UUID v4 values to infer which event happened earlier when timestamps are equal.

### 21.4. Testing Other Read Models

On the test cluster, create all three/four tables from Section 4, write the same event with a stable ID to the views, and verify:

- Querying `events_by_user_day` returns events when a user exists, and none for another user.
- Querying `events_by_tenant_hour_shard` only finds the event in **the exact shard and ingest hour**.
- Querying `events_by_id` under tenant A returns no row when looking up the same ID under tenant B.
- When intentionally skipping one projection, reconciliation detects and recovers the missing entry.
- Multi-day/multi-hour queries can merge results while enforcing fan-out bounds.
- TTL/late-arrival clocks do not corrupt bucket calculations.

Mocking repositories is useful for testing business logic, but **does not verify CQL partitions, clustering, paging, or compaction**. Integration tests against an appropriate Cassandra instance are required.

## 22. Troubleshooting: Slow or Incorrect Event Queries

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Device query fails to execute | Missing `tenant_id` or `event_day` in partition key | Query with full keys; write bounded multi-bucket queries |
| User query requires `ALLOW FILTERING` | Using device table where `user_id` is a regular column | Create/write `events_by_user_day` table |
| Tenant feed is slow for large tenants | Single tenant partition is too wide/hot | Time buckets and shards; measure fan-out |
| Sharded feed still out of order | Reading only one shard or failing to merge | Read relevant shards and perform k-way merge |
| Shard count increased, old events missing | Hash/shard policy changed without migration | Version configuration, dual read/migration |
| Same-timestamp events lost | Missing `event_id` in clustering key | Add tie-breaker via new schema/backfill |
| Late event missing from today's device timeline | Bucketed by yesterday's **event time** | Query the proper bucket/support late-event policy |
| Late event missing from current tenant feed | Mistakenly bucketed by `event_at` | Derive ingest hour from `received_at` |
| Cluster-wide ORDER BY query rejected | Clustering order applies only within a partition | Bounded fan-out/merge or new read model |
| `LIMIT 20` is still slow | Wide scan or many tombstones | Fix schema/partitioning and inspect query plan |
| `COUNT(*)` over history times out | Counting many rows in Cassandra | Pre-aggregation/dedicated read model |
| Retries create duplicates | Regenerating `event_id` on every attempt | Stable ID/idempotency |
| Event appears in device view but not tenant view | Projection write failed/lagged | Retry and reconciliation; consider small logged batch if appropriate |
| Query for another tenant returns data | API trusts tenant from request without checking permissions | Authorize tenant from security context |
| `CassandraPageRequest.of(10,25)` throws error | Cannot jump to arbitrary page without paging state | Start with `first(25)` and follow cursor |
| Cursor skips same-millisecond events | Storing only `event_at`, missing `event_id` | Include full clustering keys or paging state |
| Backfill has “too long” TTL | TTL starts at write time, not `event_at` | Compute remaining retention/archival policy |
| Disk does not shrink after TTL | Tombstones/compaction/repair | Measure SSTables, gc grace, compaction; avoid arbitrary forced deletes |
| Payload column is too large | Denormalizing full payloads across multiple tables | Store metadata/summaries or appropriate references |
| Hot device despite daily bucketing | Too many rows/writes for one device/day | Shorter bucket or different distribution strategy |

### 22.1. Ordered Investigation Checklist

1. Restate the **query to execute**, including tenant/device/user keys and time range.
2. Inspect the schema of **the exact read model table**.
3. Count how many **table-partitions** and which clustering range are being read.
4. Check `event_at`/`received_at`/timezone and UTC bucketing rules.
5. Check whether the query uses `ALLOW FILTERING`, counts, or filters on regular columns.
6. Check `LIMIT`, page size, cursor, and bucket/shard bounds.
7. Verify stable `event_id` across retries/duplicates.
8. Check projection lag across device/user/tenant/id tables.
9. Verify tenant authorization, not just the CQL WHERE clause.
10. Measure p95/p99, hot partitions, tombstones, compaction, and RF/consistency.
11. If new queries keep appearing, design a **query-specific read model**, rather than patching with full-table scans.

## 23. Practice Exercises

### Exercise 1 — Choose the Right Table

An API needs the **30 recent events of user U in tenant T**, regardless of which device the user used.

**Answer:** `events_by_user_day` keyed by `(tenant_id, user_id, event_day)`; query day buckets with a bounded limit. Do not search for users with `ALLOW FILTERING` in `events_by_device_day`.

### Exercise 2 — Count Partitions

A tenant feed has 8 shards/hour, and the API queries at most the last 6 hours.

**Question:** If all shards across all 6 hours are read, what is the maximum number of partitions?

**Answer:** **48 partitions**. This excludes retry/read consistency overhead; limit concurrency and stop early once enough results are collected.

### Exercise 3 — Separate Event Time and Ingest Time

An event occurred at 20:00 yesterday and was received by the system at 09:00 today.

**Question:** Which buckets store this data in the device timeline and the tenant feed?

**Answer:** Device/user timeline → yesterday's day by `event_at`. Tenant feed → today's hour by `received_at`.

### Exercise 4 — Why Is event_id Needed?

Two events for the same device/day both have `event_at` equal to `09:00:00.123Z`. If the primary key only contains `event_at`, what is the consequence?

**Answer:** Same primary key, so they overwrite/reconcile into a single row; add a stable `event_id` to preserve both.

### Exercise 5 — CQL with the Right Partition Key

Write CQL returning 20 events for device D, tenant T, on 2026-11-25 in `[09:00, 10:00)`.

```sql
SELECT event_at, event_id, event_type
FROM sdc_event_lab.events_by_device_day
WHERE tenant_id = ?
  AND device_id = ?
  AND event_day = ?
  AND event_at >= ?
  AND event_at < ?
LIMIT 20;
```

**Note:** Use prepared/bound arguments instead of concatenating CQL strings directly. `?` here are driver placeholders.

### Exercise 6 — Optimizing the User Feed

A user has events from 200 devices. Compare reading 200 device partitions and merging versus writing `events_by_user_day`.

**Guidance:** The user table groups events by user/day so reads touch far fewer partitions; the trade-off is extra writes/read-model maintenance and potential hot user partitions.

### Exercise 7 — Choosing a Bucket

A device writes 200,000 events/day with an average payload of 500 bytes; the API usually only views the latest 15 minutes.

**Question:** Should you always keep a daily bucket?

**Hint:** Estimate partition size and benchmark; an hourly or smaller bucket may be better. Changing to smaller buckets increases partition count for multi-day queries.

### Exercise 8 — Tenant Authorization

If an API accepts `tenantId` from the URL and binds it into CQL, does that already prevent a user from reading another tenant?

**Answer:** No. Tenant scope must be authorized from the identity/security context and permissions verified on the device/user.

### Exercise 9 — Sharding Is Not Random Retry

An event `E` is first written to the tenant feed in shard 3. On retry, the writer picks shard 5.

**Question:** What is the risk?

**Answer:** Duplicates or divergence across two partitions; shards must be computed deterministically from a stable ID.

### Exercise 10 — Denormalization and Partial Failure

The pipeline writes the device projection successfully, but the user projection times out.

**Question:** Can you report “no event was saved”?

**Answer:** Not reliably. Define the contract and run reconciliation/retries by event ID. Small logged batches offer eventual completion but not multi-table isolation.

### Exercise 11 — Paging on Duplicate Timestamps

A page stops at `event_at=09:00:00.123Z`, with three more events at that exact timestamp unread.

**Question:** Is using only `event_at < lastTimestamp` for the next page correct?

**Answer:** No; it skips same-millisecond events. The cursor needs `event_id` or the paging state of an unchanged query.

### Exercise 12 — TTL and Late Arrival

A table has a default TTL of 30 days. An event that occurred 29 days ago is inserted today.

**Question:** Will it expire automatically tomorrow?

**Answer:** Not just because `event_at` is old. Standard TTL counts from write time, so the application needs an event-deadline retention policy if that is the contract.

### Exercise 13 — Cross-Tenant Test

Create the same `deviceId` under different `tenantId` values, then query tenant A's device timeline.

**Expected:** No events from tenant B are returned. Also test at the API layer that an actor from tenant B is denied access to tenant A's data.

### Exercise 14 — Global Feed and Sorting

Why does CQL `ORDER BY received_at DESC` not return the top 50 tenant-wide events if the feed has 8 shards?

**Answer:** Sorting only happens within each partition; relevant shards must be read and merged, or another read model built.

### Exercise 15 — Querying by event_type

You want to query recent ALERTs for tenant T, and `event_type` is a regular column.

**Question:** Should you add `ALLOW FILTERING` to the main feed?

**Answer:** Not by default. If it is a hot query, create a dedicated alert table or a table keyed by event type/tenant/bucket/shard and measure read/write trade-offs.

## 24. Self-Check Questions

1. **From what should a Cassandra schema be designed?** Access patterns / queries to serve.
2. **What are the three main timelines in this lesson?** Device, user, tenant.
3. **What is the partition key of `events_by_device_day`?** `tenant_id, device_id, event_day`.
4. **What is the partition key of `events_by_user_day`?** `tenant_id, user_id, event_day`.
5. **Why is `tenant_id` in the composite key?** To route data scope properly and avoid logically mixing tenants.
6. **Is having `tenant_id` in WHERE enough to authorize the user?** No.
7. **What is `event_at` used for in device/user timelines?** Clustering by event occurrence time.
8. **What is `received_at` used for in the tenant feed?** Clustering by ingest time.
9. **What resolution does CQL `timestamp` have?** Millisecond.
10. **Why add `event_id` after `event_at`?** To distinguish same-millisecond events and provide a tie-breaker.
11. **Does a UUID v4 tie-breaker guarantee causal order?** No.
12. **Does hourly bucketing automatically spread writes across multiple partitions?** It splits by hour, but a hot tenant within one hour can still be hot; shards can be added.
13. **What is the trade-off of sharding?** Reduces hot partitions, increases read fan-out/merging.
14. **Should shard selection change on retries?** No; it must be deterministic.
15. **If an event has no userId, should it be written to `events_by_user_day`?** No.
16. **Does `LIMIT 50` replace knowing the partition key?** No.
17. **Does a page size of 50 mean a total limit of 50?** No.
18. **Can `CassandraPageRequest` jump arbitrarily to page 100?** Not without paging state; it is forward-only.
19. **What advantage does `Slice` usually have over `Page`?** Avoids expensive total counts.
20. **Does a single paging state apply across all eight shards?** No.
21. **Does a single CQL ORDER BY sort across two day buckets?** Not automatically.
22. **Why have multiple read model tables?** Each query needs an appropriate primary key/clustering order.
23. **Do multi-table writes have multi-table SQL transactions?** No.
24. **Does a LOGGED batch provide multi-partition isolation?** No.
25. **What should you do if a projection is missing?** Retry/reconcile by stable event ID.
26. **Is TTL measured from `event_at` or write time?** Usually from write time and TTL metadata, not automatically from `event_at`.
27. **Does Cassandra JOIN multiple read models like an RDBMS?** No, not in standard CQL query patterns.
28. **What should you do if tenant queries by event type are frequent?** Build an appropriate read model/index rather than blind scanning.
29. **Does `CassandraTemplate` automatically make wrong-partition queries fast?** No.
30. **Can strict multi-writer ordering be guaranteed by timestamps alone?** No; requires an authoritative sequence/ownership/CAS.
31. **What should be benchmarked when choosing a bucket?** Partition rows/bytes, hot keys, fan-out, p95/p99, compaction.
32. **What is a dangerous retry bug?** Generating a new event ID/shard, creating duplicates or altering keys.
33. **What is the most dangerous security bug?** Trusting a client-supplied `tenantId` without verifying permissions.
34. **Which query pattern does the ID read model optimize?** Lookup when `tenantId` + `eventId` are known.
35. **What is the ultimate goal of query-first modeling?** Reading the fewest partitions possible with appropriate ordering/bounds and clear write/maintenance costs.

## 25. Summary

- **One event has multiple read paths**: by device, user, tenant, or ID. Cassandra optimizes via **tables/read models tailored to each query**, not a single arbitrary table with `ALLOW FILTERING`.
- By **device**: `PRIMARY KEY ((tenant_id, device_id, event_day), event_at, event_id)`; reads event time within a partition/day.
- By **user**: `PRIMARY KEY ((tenant_id, user_id, event_day), event_at, event_id)`; aggregates events across multiple devices for a user without scanning the device table.
- By **tenant feed**: `PRIMARY KEY ((tenant_id, ingest_hour, shard), received_at, event_id)`; hourly buckets + shards mitigate hot partitions, though **multiple shards must be read and merged**.
- By **event ID**: the `events_by_id` table uses composite key `(tenant_id, event_id)` for point lookups.
- **Separate event time and ingest time**; bucket using the right timestamp source. Late-arriving events may belong to an older bucket in device/user timelines while appearing in the current tenant feed.
- **`timestamp` + `event_id`** retains same-millisecond events. IDs must remain **stable across retries**, and shards must be computed deterministically.
- **Spring Data Cassandra** supports `@PrimaryKeyClass`/`@PrimaryKeyColumn`, repository `@Query`, `CassandraTemplate`, and prepared CQL, without removing partition key, paging, and latency requirements.
- **Multi-table denormalization** requires idempotency, retries, reconciliation, and deletion/retention plans. Small logged batches can help eventual completion without providing multi-table isolation.
- **Tenant isolation** requires both tenantId in keys and **real API authorization**, not just binding a UUID in WHERE.
- **TTL, TWCS/UCS, time buckets, sharding, paging, and consistency** must be evaluated per workload; there is no single configuration right for every tenant/device.
- **Efficient querying starts from the query contract**: know the partition, bound the time range, match the clustering order, and measure actual partitions/bytes touched.

## References

1. [Apache Cassandra — Data Modeling: Introduction](https://cassandra.apache.org/doc/stable/cassandra/developing/data-modeling/intro.html): query-first modeling, denormalization, partition sizing, and principles for minimizing partition reads.
2. [Apache Cassandra — Logical Data Modeling](https://cassandra.apache.org/doc/latest/cassandra/developing/data-modeling/data-modeling_logical.html): defining one table/read model per query and choosing primary keys.
3. [Apache Cassandra — CQL Data Definition](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/ddl.html): partition keys, clustering columns, `CLUSTERING ORDER BY`, and ordering constraints.
4. [Apache Cassandra — CQL Data Manipulation](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/dml.html): `WHERE`, `ORDER BY`, `LIMIT`, `ALLOW FILTERING`, and partition-scoped data access.
5. [Spring Data Cassandra — Cassandra-specific Query Methods](https://docs.spring.io/spring-data/cassandra/reference/4.5/cassandra/repositories/query-methods.html): repository queries, `Slice`, `Pageable`, `@Query`, and Cassandra limitations.
6. [Spring Data Cassandra 4.5 — CassandraPageRequest API](https://docs.spring.io/spring-data/cassandra/reference/4.5/api/java/org/springframework/data/cassandra/core/query/CassandraPageRequest.html): paging state and forward-only pagination.
7. [Spring Data Cassandra 4.5 — Query API](https://docs.spring.io/spring-data/cassandra/docs/4.5.x/api/java/org/springframework/data/cassandra/core/query/Query.html): `Query.query`, `limit`, `pageRequest`, and Query settings.
8. [Spring Data Cassandra — Persisting Entities/CassandraTemplate](https://docs.spring.io/spring-data/cassandra/reference/cassandra/template.html): `Criteria`, `Query`, `select`, and entity mapping.
9. [Spring Data Cassandra 4.5 — PrimaryKeyColumn API](https://docs.spring.io/spring-data/cassandra/reference/4.5/api/java/org/springframework/data/cassandra/core/mapping/PrimaryKeyColumn.html): `ordinal`, `PrimaryKeyType`, and `Ordering`.
10. [Spring Data Cassandra — Object Mapping](https://docs.spring.io/spring-data/cassandra/reference/object-mapping.html): composite primary keys, `@Table`/`@PrimaryKeyClass`.
11. [Apache Cassandra — Time Window Compaction Strategy](https://cassandra.apache.org/doc/stable/cassandra/managing/operating/compaction/twcs.html): time-series/TTL, expired SSTables, and caveats with out-of-order data.
12. [Apache Cassandra — Compaction Overview](https://cassandra.apache.org/doc/stable/cassandra/managing/operating/compaction/overview.html): tombstones, TTL, grace, and space reclamation.
13. [Apache Cassandra Java Driver 4.19 — Prepared Statements](https://apache.github.io/cassandra-java-driver/4.19.0/core/statements/prepared/): prepared CQL, typed bind arguments, and reuse.
14. [Apache Cassandra Java Driver 4.19 — Paging](https://apache.github.io/cassandra-java-driver/4.19.0/core/paging/): paging state/fetch size, efficiency, and snapshot limitations.
