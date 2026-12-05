# Single and composite partition keys in Apache Cassandra

In Apache Cassandra, the **partition key** determines which rows belong to the same *partition* and serves as the input to determine which nodes store replicas of the data. Therefore, choosing the partition key directly affects CQL query patterns, load distribution, partition size, scalability, and application performance.

This lesson in the **Keys and Partitioning** chapter of the **Spring Data Cassandra** module distinguishes between **single-column partition keys** and **composite partition keys**. We will use table examples, CQL, and entity mappings in Spring Data Cassandra to understand how to choose keys based on real-world queries.

## 1. What is a partition key, and how does it differ from a primary key?

Cassandra does not organize queries around relationships and JOIN operations like relational databases. Each table is typically designed to serve a specific query or group of queries. In a table definition:

- **Partition key** determines which rows reside in the same logical partition, helping Cassandra identify the token and the replicas to access.
- **Clustering columns** determine row uniqueness and sort order *within* the same partition.
- Cassandra's **primary key** consists of the **partition key** plus **clustering columns** (if any).

Let's examine easily confused syntaxes:

| CQL key definition | Partition key | Clustering columns | Meaning |
| --- | --- | --- | --- |
| `PRIMARY KEY (user_id)` | `user_id` | None | Single partition key; each partition has at most one row. |
| `PRIMARY KEY (user_id, created_at)` | `user_id` | `created_at` | Partition key is **still single**; multiple rows ordered by time within one partition. |
| `PRIMARY KEY ((tenant_id, event_day))` | `(tenant_id, event_day)` | None | **Composite** partition key of two columns; each partition has at most one row. |
| `PRIMARY KEY ((tenant_id, event_day), event_ts, event_id)` | `(tenant_id, event_day)` | `event_ts`, `event_id` | Composite partition key; each partition holds multiple events in clustering order. |

The distinction lies in the **double parentheses** surrounding the list of partition key components. With `PRIMARY KEY (a, b)`, **only `a`** is the partition key, and `b` is a clustering column. With `PRIMARY KEY ((a, b))`, **both `a` and `b`** form a composite partition key.

```mermaid
flowchart TB
    P["PRIMARY KEY in Cassandra"]
    P --> S["Partition key: one or more columns"]
    P --> C["Clustering columns: 0 or more columns"]
    S --> T["Hash partition key into a token"]
    T --> R["Select replicas by token and replication strategy"]
    C --> O["Order rows inside the partition"]
```

**Single/composite partition key** describes *the number of columns forming the partition key*; it does not indicate how many replicas exist, nor how many clustering columns the table has.

## 2. Single partition key: one column identifies the partition

Suppose an application needs to look up a user profile by `user_id`:

```sql
-- Assume the commerce keyspace has been created with appropriate replication.
CREATE TABLE commerce.profile_by_user (
    user_id uuid PRIMARY KEY,
    display_name text,
    email text,
    registered_at timestamp
);

-- Query by the unique partition key.
SELECT user_id, display_name, email
FROM commerce.profile_by_user
WHERE user_id = 11111111-1111-1111-1111-111111111111;
```

Here, `user_id` is both the **single partition key** and the entire **primary key**. The same `user_id` does not produce multiple rows with different primary keys; a write to that key updates the columns of the corresponding row according to Cassandra's rules.

A single partition key is suitable when:

- The application already knows an exact identifier to query, such as `user_id`, `device_id`, or `order_id`.
- Key values have sufficient distribution so traffic does not concentrate on a few partitions.
- The data size of each partition is kept under control.

### A single-column partition key can still hold multiple rows

The number of columns in a partition key does not determine the number of rows in a partition:

```sql
CREATE TABLE commerce.events_by_user (
    user_id uuid,
    occurred_at timestamp,
    event_id uuid,
    event_type text,
    PRIMARY KEY (user_id, occurred_at, event_id)
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id ASC);
```

This table still uses a **single partition key `user_id`**. The same user can have millions of events, all belonging to *one logical partition* if there is no splitting mechanism. `occurred_at` and `event_id` are only clustering columns; they do **not** automatically spread the same user's events across different partitions.

A well-routed query:

```sql
SELECT occurred_at, event_id, event_type
FROM commerce.events_by_user
WHERE user_id = 11111111-1111-1111-1111-111111111111
LIMIT 20;
```

If certain users generate a very large volume of events, relying solely on `user_id` can cause a **large partition** or **hot partition**. This is the reason to consider a composite partition key for event-stream workloads.

## 3. Composite partition key: multiple columns together identify the partition

A multi-tenant e-commerce platform wants to read events for **one tenant on a given day**. Choosing `(tenant_id, event_day)` as the partition key splits a tenant's data by day.

```sql
CREATE TABLE commerce.events_by_tenant_day (
    tenant_id text,
    event_day date,
    event_ts timestamp,
    event_id uuid,
    event_type text,
    payload text,
    PRIMARY KEY ((tenant_id, event_day), event_ts, event_id)
) WITH CLUSTERING ORDER BY (event_ts DESC, event_id ASC);
```

Key breakdown:

- **`tenant_id` and `event_day` combine into a composite partition key.** Each pair `('shop-42', '2026-11-25')` is a logical partition.
- **`event_ts` and `event_id` are clustering columns.** They order and identify rows inside the partition, without directly deciding which nodes hold the partition.
- `event_type` and `payload` are regular columns and do not participate in partition routing.

```mermaid
flowchart LR
    A["shop-42 + 2026-11-25"] --> H1["Token hash 1"]
    B["shop-42 + 2026-11-26"] --> H2["Token hash 2"]
    C["shop-99 + 2026-11-25"] --> H3["Token hash 3"]
    H1 --> P1["Partition 1: shop-42 events on day 25"]
    H2 --> P2["Partition 2: shop-42 events on day 26"]
    H3 --> P3["Partition 3: shop-99 events on day 25"]
```

Each pair of values produces a different hash input key, typically distributing to different tokens. **There is no guarantee that two different pairs will reside on different nodes**, because token ranges may be owned by the same node or the same replica set.

Write and read examples:

```sql
INSERT INTO commerce.events_by_tenant_day (
    tenant_id, event_day, event_ts, event_id, event_type, payload
) VALUES (
    'shop-42',
    '2026-11-25',
    '2026-11-25T10:30:00Z',
    22222222-2222-2222-2222-222222222222,
    'ORDER_CREATED',
    '{"orderId":"O-1001"}'
);

-- Fetch the latest events in the fully specified partition.
SELECT event_ts, event_id, event_type
FROM commerce.events_by_tenant_day
WHERE tenant_id = 'shop-42'
  AND event_day = '2026-11-25'
LIMIT 20;
```

Because of `CLUSTERING ORDER BY (event_ts DESC, event_id ASC)`, newer events are ordered first within the partition by `event_ts`. If multiple events share the same timestamp, `event_id` distinguishes the rows and provides the secondary order.

### CQL must know all partition key components

With the table above, a read query routes properly when **both** `tenant_id` and `event_day` are specified:

```sql
-- Valid: full partition key, plus a range condition on the clustering column.
SELECT event_ts, event_type
FROM commerce.events_by_tenant_day
WHERE tenant_id = 'shop-42'
  AND event_day = '2026-11-25'
  AND event_ts >= '2026-11-25T08:00:00Z'
LIMIT 50;
```

Conversely, the following queries do not match the table's partition key:

```sql
-- Missing event_day: cannot locate a single partition.
SELECT * FROM commerce.events_by_tenant_day
WHERE tenant_id = 'shop-42';

-- Only the day is known: cannot access by the remaining part of the partition key.
SELECT * FROM commerce.events_by_tenant_day
WHERE event_day = '2026-11-25';
```

In normal CQL queries, Cassandra **does not support efficient lookup using only part of** a composite partition key. Some cases might use an index or `ALLOW FILTERING`, but this is not the default approach for serving production queries. If business requirements call for "all events of a tenant in a month" or "all events of all tenants on a day", design **another query table** or orchestrate multi-partition reads according to a concrete plan.

## 4. Cassandra hashes the entire partition key as a single unit

A partition is not placed by each key component separately. Cassandra uses a **partitioner** (commonly `Murmur3Partitioner`) to hash *the encoded value of the entire partition key* into a token. With a composite key, the components are encoded into a single key value in the order defined in the schema.

```text
Single partition key:
    user_id = U
    → token(U)
    → token range → replica node(s)

Composite partition key:
    tenant_id = T, event_day = D
    → token(T, D)
    → token range → replica node(s)
```

Notes:

1. `(tenant_id, event_day)` is **one two-component partition key**, not two independent partition keys. All rows with the same *pair of values* reside in the same partition.
2. The order of columns in the composite key definition is part of the schema and affects how key values are encoded. Do not arbitrarily swap the order between the CQL schema and entity mapping.
3. The number of nodes holding replicas of a partition depends on the **replication factor** and strategy such as `NetworkTopologyStrategy`; it does not depend on whether the partition key is single or composite.
4. Many partitions may be managed by the same node and its replicas. A composite key expands the **number of logical partition units**, not directly the number of nodes or replicas.

Do not use column names or readable values to guess which node holds a partition. To know for sure, you must examine the partitioner, token map, RF, and current cluster topology.

## 5. Direct comparison: single or composite?

| Criterion | Single partition key | Composite partition key |
| --- | --- | --- |
| Definition | One column: `PRIMARY KEY (user_id, ts)` | Multiple columns: `PRIMARY KEY ((tenant_id, day), ts)` |
| Values required for routing | One partition key value. | All components forming the composite key. |
| Data grouping | Groups all rows with the same single key value. | Groups all rows with the same **combination** of key values. |
| Strengths | Simple schema and access path, ideal for ID-based lookups. | Splits data along multiple business dimensions, e.g. tenant + day. |
| Risks | A single ID can become a huge/hot partition. | Must know all key parts; many partitions can cause scattered reads if aggregate reads are needed. |
| When to use | `profile_by_user`, `order_by_id`. | `events_by_tenant_day`, `readings_by_device_hour`. |

**Neither form is inherently faster by default.** If a single column has high cardinality and moderate partition sizes, it can be a great fit. If a key like `tenant_id` accumulates too much data, adding `event_day` to the partition key can split and control data better. The decision must follow **queries + data distribution + real-world load**.

### Examples of requirement-driven decisions

**Requirement A:** "Look up details of a product by `product_id`."

Designing `PRIMARY KEY (product_id)` is usually sufficient. Adding `shop_id` to the partition key can force callers to know both columns even though the main query only has `product_id`.

**Requirement B:** "Display the 50 most recent logs of a device in a day."

If you use `PRIMARY KEY (device_id, logged_at)`, all logs ever recorded for that device share one partition. `PRIMARY KEY ((device_id, log_day), logged_at, log_id)` bounds the amount of data per partition to a single day, provided the application knows `log_day`.

**Requirement C:** "Aggregate log counts across all devices system-wide."

Whether using a single or composite key, this query does not fit a single-partition read pattern. Consider a periodic summary table, analytics pipeline, or another appropriate query mechanism instead of overusing `ALLOW FILTERING`.

## 6. When do you need to add a bucket to the partition key?

Combining `(tenant_id, event_day)` solves unbounded partition growth over time, yet a very large tenant can still generate massive write volume within **a single day**. In that case, the same partition and replica group absorb a hot load.

You can consider adding a **bucket** dimension:

```sql
CREATE TABLE commerce.events_by_tenant_day_bucket (
    tenant_id text,
    event_day date,
    bucket smallint,
    event_ts timestamp,
    event_id uuid,
    event_type text,
    PRIMARY KEY ((tenant_id, event_day, bucket), event_ts, event_id)
) WITH CLUSTERING ORDER BY (event_ts DESC, event_id ASC);
```

For example, the application computes `bucket` in the range 0–7 deterministically from `event_id`. From `(tenant_id, event_day)`, we get multiple independent partitions: `(tenant_id, event_day, 0)`, `(..., 1)`, etc. This is **partition-level bucketing/sharding**, not a replication concept.

Important trade-offs:

- **Writes:** the same tenant/day can be distributed across more partitions/tokens, reducing pressure on a single hot partition.
- **Reading a single event:** if the bucket can be recomputed from `event_id`, the application can query the exact partition.
- **Reading all events in a day:** must read multiple buckets and then merge/sort results in the application or an aggregation service. Cassandra does not automatically merge multiple partitions into a globally ordered stream.
- **Bucket count:** too few may fail to resolve hot partitions; too many increases fan-out and query cost. Measure and design based on actual traffic.

Add a bucket only when measurements show it is needed. A sensible composite partition key usually starts with a combination that is **sufficient for query routing** and **sufficiently distributed to keep load under control**.

## 7. Key mapping in Spring Data Cassandra

At the **Spring Data Cassandra** layer, entity mapping must preserve the exact distinction between single partition keys, composite partition keys, and clustering columns. `CassandraRepository`, `CassandraTemplate`, and CQL all ultimately operate on the schema enforced by Cassandra; Java annotations do not alter how Cassandra places partitions.

### 7.1. Single partition key with `@PrimaryKey`

Suppose we have the `profile_by_user` table from section 2:

```java
import java.util.UUID;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("profile_by_user")
public class UserProfile {
    @PrimaryKey("user_id")
    private UUID userId;

    @Column("display_name")
    private String displayName;

    public UserProfile() {}

    public UUID getUserId() { return userId; }
    public void setUserId(UUID userId) { this.userId = userId; }
    public String getDisplayName() { return displayName; }
    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }
}
```

```java
import java.util.UUID;
import org.springframework.data.cassandra.repository.CassandraRepository;

public interface UserProfileRepository
        extends CassandraRepository<UserProfile, UUID> {
}
```

`findById(userId)` queries a full primary key, which is also a single partition key. `UUID` in the second generic parameter is the entity's **primary key type**.

### 7.2. Composite partition key with clustering columns using `@PrimaryKeyClass`

The `events_by_tenant_day` table has a **full primary key** of four columns, where **the first two columns form a composite partition key**. We can represent them with a Java key class:

```java
import java.io.Serializable;
import java.time.Instant;
import java.time.LocalDate;
import java.util.Objects;
import java.util.UUID;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyClass;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyType;

@PrimaryKeyClass
public class TenantEventKey implements Serializable {
    @PrimaryKeyColumn(name = "tenant_id", ordinal = 0,
            type = PrimaryKeyType.PARTITIONED)
    private String tenantId;

    @PrimaryKeyColumn(name = "event_day", ordinal = 1,
            type = PrimaryKeyType.PARTITIONED)
    private LocalDate eventDay;

    @PrimaryKeyColumn(name = "event_ts", ordinal = 2,
            type = PrimaryKeyType.CLUSTERED)
    private Instant eventTs;

    @PrimaryKeyColumn(name = "event_id", ordinal = 3,
            type = PrimaryKeyType.CLUSTERED)
    private UUID eventId;

    public TenantEventKey() {}

    public String getTenantId() { return tenantId; }
    public void setTenantId(String tenantId) { this.tenantId = tenantId; }
    public LocalDate getEventDay() { return eventDay; }
    public void setEventDay(LocalDate eventDay) { this.eventDay = eventDay; }
    public Instant getEventTs() { return eventTs; }
    public void setEventTs(Instant eventTs) { this.eventTs = eventTs; }
    public UUID getEventId() { return eventId; }
    public void setEventId(UUID eventId) { this.eventId = eventId; }

    @Override
    public boolean equals(Object value) {
        if (this == value) return true;
        if (!(value instanceof TenantEventKey)) return false;
        TenantEventKey that = (TenantEventKey) value;
        return Objects.equals(tenantId, that.tenantId)
            && Objects.equals(eventDay, that.eventDay)
            && Objects.equals(eventTs, that.eventTs)
            && Objects.equals(eventId, that.eventId);
    }

    @Override
    public int hashCode() {
        return Objects.hash(tenantId, eventDay, eventTs, eventId);
    }
}
```

`PrimaryKeyType.PARTITIONED` marks **the columns participating in the partition key**. `PrimaryKeyType.CLUSTERED` marks clustering columns. `ordinal` indicates the column order within the key structure. If the application uses Spring Data to **generate schemas**, you must also configure the corresponding clustering direction (`ordering`); this example assumes the table was already created via CQL with `event_ts DESC, event_id ASC`.

Entity and repository:

```java
import java.time.LocalDate;
import java.util.List;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;
import org.springframework.data.cassandra.repository.CassandraRepository;
import org.springframework.data.cassandra.repository.Query;

@Table("events_by_tenant_day")
public class TenantEvent {
    @PrimaryKey
    private TenantEventKey key;

    @Column("event_type")
    private String eventType;

    @Column("payload")
    private String payload;

    public TenantEvent() {}
    public TenantEventKey getKey() { return key; }
    public void setKey(TenantEventKey key) { this.key = key; }
    public String getEventType() { return eventType; }
    public void setEventType(String eventType) { this.eventType = eventType; }
    public String getPayload() { return payload; }
    public void setPayload(String payload) { this.payload = payload; }
}

public interface TenantEventRepository
        extends CassandraRepository<TenantEvent, TenantEventKey> {
    @Query("SELECT * FROM events_by_tenant_day " +
           "WHERE tenant_id = ?0 AND event_day = ?1")
    List<TenantEvent> findByTenantAndDay(String tenantId, LocalDate day);
}
```

The illustrative example places both types in the same code block; in real Java projects, each `public` top-level type must be placed in its own file per Java language rules. The key class needs valid `equals/hashCode` because the primary key represents **full row identity**. In production projects, manage schemas with appropriate migrations and keep the keyspace name aligned with `spring.cassandra.keyspace-name`.

Key distinctions:

- `repository.findById(fullKey)` requires **both the partition key and all clustering columns**, since it accesses **a single row**.
- `findByTenantAndDay(tenantId, day)` only requires the **full composite partition key**, and can return **multiple rows within one partition**.
- Operations using `CassandraTemplate` or raw CQL must also supply proper partition key conditions; using a repository does not make a query missing key components efficient.

Avoid returning an unbounded `List` for partitions that can grow very large in production. When large datasets are needed, apply limits, time bounds, paging, or streaming mechanisms appropriate for the API version in use.

## 8. Common design mistakes

### Mistake 1: Confusing a clustering column for a partition key component

```sql
PRIMARY KEY (tenant_id, event_day, event_ts)
```

The schema above has **only `tenant_id` as the partition key**; `event_day` and `event_ts` are clustering columns. It **does not split** a tenant into daily partitions. To split by `tenant_id + event_day`, you need:

```sql
PRIMARY KEY ((tenant_id, event_day), event_ts)
```

### Mistake 2: Choosing a low-cardinality key, concentrating writes into one partition

For example, `PRIMARY KEY (status, created_at)` where `status` only has values like `NEW`, `DONE`, `FAILED`: all rows with the same status reside in one partition. Heavy writes cause hotspots and unbounded partition growth. Having a clustering column `created_at` does not distribute the data.

### Mistake 3: Choosing a composite key when the application only knows part of it

If the API only receives `tenant_id` while the table uses `(tenant_id, event_day)`, the API must add date information or have another access design. **Do not rely on `ALLOW FILTERING` as a general solution** for missing partition key components.

### Mistake 4: Using a composite partition key expecting arbitrary JOIN or GROUP BY behavior

A composite key does not create a general secondary index on each component column. It creates **a specific way of grouping partitions**. Querying along a different dimension may require a separate table organized for that query.

### Mistake 5: Not controlling partition size and hotness

A table with partition key `device_id` may work for a few hundred events per device, but not if each device generates millions of events in one partition. Forecast rows/partition, row size, TTL, read/write ratio, and hot keys. There is no single capacity threshold right for every workload; measure under representative load.

### Mistake 6: Trying to update a partition key like a regular column

The partition key is part of row identity and storage placement. Cassandra does not allow modifying a primary key in place with `UPDATE`. When business logic changes a column used as a partition key, you typically write a new row under the new key and process/delete the old row according to data rules, or design a more suitable model.

## 9. Query-driven process for choosing a partition key

Before creating a table for a new use case, answer these in order:

1. **What parameters does the most important query know?** If only `product_id` is known, a single partition key is an intuitive choice. If `tenant_id` and date are always known, a composite key may make sense.
2. **Which rows need to be read together?** A partition is the unit that enables efficient reads when fetching a group of rows ordered by clustering columns.
3. **How many rows and bytes will a partition hold after 30, 90, 365 days?** Estimate from real traffic, TTL, and data growth rate.
4. **Is traffic skewed toward certain "hot" keys?** Evaluate the largest tenant, the noisiest device, and peak traffic rather than averages alone.
5. **Does an API response require reading multiple partitions?** When fan-out is unavoidable, bound the partition count, query count, latency, and merge logic; consider another query-serving table.
6. **How should paging, consistency, and retries be handled?** Spring Data Cassandra and Java driver settings must align with the partition model to avoid timeouts/stale rows or uncontrolled fan-out.

For example, an endpoint `GET /tenants/{tenantId}/events?day=2026-11-25` has the full `tenantId + day` pair to query `events_by_tenant_day`. An endpoint `GET /tenants/{tenantId}/events` without a day requires clearly defining the search scope—such as limiting to the last 7 days and querying at most 7 partitions, or using another table built to support that query.

## 10. Practice exercises

Given three designs:

```sql
-- A
PRIMARY KEY (device_id, recorded_at)

-- B
PRIMARY KEY ((device_id, recorded_day), recorded_at)

-- C
PRIMARY KEY ((device_id, recorded_day, bucket), recorded_at, reading_id)
```

**Questions:**

1. How many partition key columns does design A have? Do records for the same device across multiple years belong to the same partition?
2. Which parameters does design B require to query a single partition? What role does `recorded_at` play?
3. When a device writes hundreds of thousands of records per day, how can design C help? What trade-off appears when reading all records for the day?
4. If the repository uses a full primary key including `recorded_at`, is calling `findById` different from reading all records of a day?
5. Can a requirement to "look up all devices with events today" use B efficiently when only `recorded_day` is known? How should that problem be handled?

**Suggested answers:**

1. A has one partition key column, `device_id`; all rows for the same device belong to the same logical partition, even when `recorded_at` differs.
2. B requires both `device_id` and `recorded_day`; `recorded_at` is a clustering column.
3. C splits a day into multiple partitions/buckets to reduce hotspots; reading the whole day requires fan-out and merging multiple buckets.
4. `findById` identifies a single row, whereas reading the entire day by partition key can return multiple rows.
5. No; knowing only `recorded_day` omits part of the partition key. You need a daily-lookup table, aggregated data, or an analytics platform depending on the requirement.

**Takeaway:** A single partition key uses **one column** to locate a partition; a composite partition key uses **a combination of columns**. In both cases, choose keys based on **the queries to serve** and **data distribution characteristics**. Spring Data Cassandra helps represent both key styles via entities/repositories, but actual effectiveness is still governed by the CQL schema, partition size, token distribution, and how the application reads and writes.
