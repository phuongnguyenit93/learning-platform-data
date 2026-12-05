# MapId and Accessing Entities with Multi-Component Keys

## 1. Problem: A Cassandra Row Can Be Identified by Multiple Values

In **Spring Data Cassandra**, entity mapping maps a row in an Apache Cassandra table to a Java object. For tables with a simple primary key, a repository typically takes a single `UUID` or `String` to locate a row. Yet Cassandra frequently uses a **composite primary key** with multiple components: one or more **partition key columns** plus optional **clustering columns**.

For example, an event collection system needs to support two queries:

- Fetch the **20 latest events for a tenant in a month** to render a history page.
- Fetch **one exact event** when tenant, month, timestamp, and event ID are all known, in order to view or edit details.

Both queries share the requirement that the schema must be query-driven. They differ in that they use **different parts of the primary key**:

| Query | Input | Expected Rows | Appropriate Access Method |
| --- | --- | --- | --- |
| Read one exact event | Full primary key | At most one row | `MapId` with `findById`/`selectOneById` or a typed Java key |
| Read a tenant/month event list | Full partition key; clustering key optional | Multiple rows | CQL/`@Query` or `CassandraTemplate`, with paging support |
| Search events system-wide by type | Only `event_type` | Potentially many partitions | Needs a dedicated table/index or search design; not an ID lookup |

The **goal of this lesson** is to use `MapId` to represent a primary key as multiple column-name/value pairs, then access entities through a repository or template. Alongside the API, we need to understand Cassandra keys so we avoid abusing `MapId` as an arbitrary filter.

This lesson uses modern Spring Data Cassandra and Java Driver APIs (`org.springframework.data.cassandra.*` and `com.datastax.oss.driver.api.core.*`). Verify exact signatures against your project's Spring Data version. Examples assume the keyspace and table already exist before the application starts.

## 2. Reviewing Cassandra's Primary Key Model

Suppose a learning cluster has one node in data center `dc1`. In `cqlsh`, create the keyspace and table:

```sql
-- Single-node lab configuration; production requires RF/DC matching actual topology.
CREATE KEYSPACE IF NOT EXISTS learning
WITH replication = {
    'class': 'NetworkTopologyStrategy',
    'dc1': 1
};

CREATE TABLE IF NOT EXISTS learning.events_by_bucket (
    tenant uuid,
    bucket int,
    occurred timestamp,
    event uuid,
    event_type text,
    detail text,
    PRIMARY KEY ((tenant, bucket), occurred, event)
) WITH CLUSTERING ORDER BY (occurred DESC, event ASC);
```

Column roles:

| Column | CQL Type | Role |
| --- | --- | --- |
| `tenant` | `uuid` | First component of the **partition key** |
| `bucket` | `int` | Second component of the **partition key**, e.g. `202611` |
| `occurred` | `timestamp` | First **clustering column**, sorted descending |
| `event` | `uuid` | Second **clustering column**, distinguishing events with identical timestamps |
| `event_type`, `detail` | `text` | Regular data columns, not part of the primary key |

The **full primary key** of a row is the four-value tuple:

```text
(tenant, bucket, occurred, event)
           |                |
   partition key      clustering key
   (tenant, bucket)    (occurred, event)
```

In CQL, `(tenant, bucket)` identifies the **partition**; `(occurred, event)` identifies the row/position inside the partition. Cassandra hashes the partition key into a token to select replicas, then uses the clustering key to sort and identify rows. Spring Data merely maps that structure to Java; mapping does not alter how Cassandra routes requests.

Example inserting two events:

```sql
INSERT INTO learning.events_by_bucket (
    tenant, bucket, occurred, event, event_type, detail
) VALUES (
    11111111-1111-1111-1111-111111111111,
    202611,
    '2026-11-25T08:00:00Z',
    22222222-2222-2222-2222-222222222222,
    'ORDER_CREATED',
    'Order created'
);

INSERT INTO learning.events_by_bucket (
    tenant, bucket, occurred, event, event_type, detail
) VALUES (
    11111111-1111-1111-1111-111111111111,
    202611,
    '2026-11-24T08:00:00Z',
    33333333-3333-3333-3333-333333333333,
    'ORDER_PAID',
    'Paid'
);
```

You can read **one row** with all four components:

```sql
SELECT tenant, bucket, occurred, event, event_type, detail
FROM learning.events_by_bucket
WHERE tenant = 11111111-1111-1111-1111-111111111111
  AND bucket = 202611
  AND occurred = '2026-11-25T08:00:00Z'
  AND event = 22222222-2222-2222-2222-222222222222;
```

Or read **across a partition with a limit**:

```sql
SELECT tenant, bucket, occurred, event, event_type, detail
FROM learning.events_by_bucket
WHERE tenant = 11111111-1111-1111-1111-111111111111
  AND bucket = 202611
LIMIT 20;
```

Both queries are valid, yet **they are not interchangeable**: reading a single row by ID requires every key component; reading a list by partition key can return many rows and requires controlling page size, `LIMIT`, and partition size.

## 3. What Is MapId?

`MapId` is Spring Data Cassandra's way of representing a **multi-component ID as key-name/value pairs**. `BasicMapId` provides a convenient way to construct a `MapId`, such as using the `id(...).with(...)` builder methods.

Suppose a row's ID is:

```text
tenant   = 11111111-1111-1111-1111-111111111111
bucket   = 202611
occurred = 2026-11-25T08:00:00Z
event    = 22222222-2222-2222-2222-222222222222
```

You can picture `MapId` as a key-value structure:

```text
{
  tenant   -> UUID(...),
  bucket   -> 202611,
  occurred -> Instant(...),
  event    -> UUID(...)
}
```

This is a **single-row identifier**, not a flexible `WHERE` filter over arbitrary columns. Do not put `event_type` or `detail` into `MapId` to filter by payload, because they are not part of the primary key.

Key characteristics:

- **Component names** must match the key properties mapped by Spring Data Cassandra. Here, Java field names, mapped column names, and CQL names are all `tenant`, `bucket`, `occurred`, and `event` to avoid confusion. If using camelCase in Java with `@PrimaryKeyColumn(name = "...")`, verify whether your Spring Data version's API expects property names or column names.
- **Values must have valid Java types** accepted by converters/drivers: `UUID` for `uuid`, `Integer` for `int`, `Instant` for `timestamp` per your mapping setup. Do not substitute strings merely because they can be printed.
- **Include all ID components** when looking up an exact row. Omitting a clustering column no longer represents a complete ID for this table model.
- **Do not reuse and mutate a `MapId` across threads**. Create a fresh ID per operation and treat key values as immutable in business logic.
- `MapId` is handy for dynamic or generic access; when a key is an important domain concept, a typed `@PrimaryKeyClass` is usually easier to safeguard.

## 4. Mapping an Entity with Multiple @PrimaryKeyColumn Annotations

A straightforward way to use `MapId` is declaring key components directly on the entity. The code below uses **field names identical to the CQL column names**.

```java
package com.example.events.domain;

import java.time.Instant;
import java.util.UUID;

import org.springframework.data.cassandra.core.cql.Ordering;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyType;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("events_by_bucket")
public class EventRow {

    @PrimaryKeyColumn(type = PrimaryKeyType.PARTITIONED, ordinal = 0)
    private UUID tenant;

    @PrimaryKeyColumn(type = PrimaryKeyType.PARTITIONED, ordinal = 1)
    private Integer bucket;

    @PrimaryKeyColumn(
        type = PrimaryKeyType.CLUSTERED,
        ordinal = 0,
        ordering = Ordering.DESCENDING
    )
    private Instant occurred;

    @PrimaryKeyColumn(
        type = PrimaryKeyType.CLUSTERED,
        ordinal = 1,
        ordering = Ordering.ASCENDING
    )
    private UUID event;

    @Column("event_type")
    private String eventType;

    private String detail;

    public EventRow() {
    }

    public EventRow(UUID tenant, Integer bucket, Instant occurred,
                    UUID event, String eventType, String detail) {
        this.tenant = tenant;
        this.bucket = bucket;
        this.occurred = occurred;
        this.event = event;
        this.eventType = eventType;
        this.detail = detail;
    }

    public UUID getTenant() { return tenant; }
    public void setTenant(UUID tenant) { this.tenant = tenant; }

    public Integer getBucket() { return bucket; }
    public void setBucket(Integer bucket) { this.bucket = bucket; }

    public Instant getOccurred() { return occurred; }
    public void setOccurred(Instant occurred) { this.occurred = occurred; }

    public UUID getEvent() { return event; }
    public void setEvent(UUID event) { this.event = event; }

    public String getEventType() { return eventType; }
    public void setEventType(String eventType) { this.eventType = eventType; }

    public String getDetail() { return detail; }
    public void setDetail(String detail) { this.detail = detail; }
}
```

Here:

1. `@Table("events_by_bucket")` maps the entity to the table in the **session's active keyspace**, such as `learning`.
2. `tenant` and `bucket` carry `PrimaryKeyType.PARTITIONED`; `ordinal` distinguishes their positions in the composite partition key.
3. `occurred` and `event` carry `PrimaryKeyType.CLUSTERED`, using `ordering` to reflect clustering sort direction when declaring/verifying the schema.
4. `@Column("event_type")` maps `eventType` to the snake_case column. `detail` keeps the same name.
5. A no-arg constructor and getters/setters keep the example easy to follow with standard mapping. Large applications can use immutable entities/constructor binding if supported and verified on your Spring Data version.
6. Key components must have valid values before saving; Cassandra primary keys do not accept `null` on writes. Changing an entity's key alters **row identity**, not a regular attribute update.

**Schema note:** The table was created via CQL in Section 2. Set Spring Boot to `schema-action: NONE` when migrations/scripts manage the schema, avoiding unintended mapping-driven changes in production.

## 5. Building a MapId and Reading One Row with CassandraTemplate

### 5.1. Constructing the Full Key

`BasicMapId` provides factories to construct a `MapId` from key properties:

```java
import java.time.Instant;
import java.util.UUID;

import org.springframework.data.cassandra.core.mapping.BasicMapId;
import org.springframework.data.cassandra.core.mapping.MapId;

UUID tenantId = UUID.fromString(
    "11111111-1111-1111-1111-111111111111"
);
UUID eventId = UUID.fromString(
    "22222222-2222-2222-2222-222222222222"
);
Instant occurredAt = Instant.parse("2026-11-25T08:00:00Z");

MapId id = BasicMapId.id("tenant", tenantId)
    .with("bucket", 202611)
    .with("occurred", occurredAt)
    .with("event", eventId);
```

When CQL and Java share identical names for all four key columns as in this example, there is no translation gap like `customerId` vs. `customer_id`. In real schemas using `@PrimaryKeyColumn(name = "...")`, check mapping metadata and test constructed IDs on your Spring Data version; mismatched component names or types can cause selects/deletes to behave incorrectly or be rejected by Cassandra.

**Do not include regular columns** `event_type` and `detail` in the ID. They can change without altering the event's identity.

### 5.2. Reading with CassandraTemplate

Inject the `CassandraTemplate` configured by Spring Data Cassandra:

```java
package com.example.events.service;

import java.time.Instant;
import java.util.Optional;
import java.util.UUID;

import org.springframework.data.cassandra.core.CassandraTemplate;
import org.springframework.data.cassandra.core.mapping.BasicMapId;
import org.springframework.data.cassandra.core.mapping.MapId;
import org.springframework.stereotype.Service;

import com.example.events.domain.EventRow;

@Service
public class EventLookupService {

    private final CassandraTemplate template;

    public EventLookupService(CassandraTemplate template) {
        this.template = template;
    }

    public Optional<EventRow> findOne(UUID tenant, int bucket,
                                       Instant occurred, UUID event) {
        MapId id = BasicMapId.id("tenant", tenant)
            .with("bucket", bucket)
            .with("occurred", occurred)
            .with("event", event);

        return Optional.ofNullable(
            template.selectOneById(id, EventRow.class)
        );
    }

    public void deleteOne(UUID tenant, int bucket,
                          Instant occurred, UUID event) {
        MapId id = BasicMapId.id("tenant", tenant)
            .with("bucket", bucket)
            .with("occurred", occurred)
            .with("event", event);

        template.deleteById(id, EventRow.class);
    }
}
```

`selectOneById` performs a **full-key single-row lookup**. When no row exists, it returns `null` under standard API contracts; here it is wrapped in `Optional` for explicit caller handling. `deleteById` deletes the exact row if the ID is valid; deletes in Cassandra create tombstones, so avoid bulk deletes without accounting for read load and retention policies.

### 5.3. Why Is an ID Containing Only the Partition Key Not Enough?

Here is a common pitfall:

```java
// Do not use as a single-row ID when the table also has clustering columns.
MapId partial = BasicMapId.id("tenant", tenantId)
    .with("bucket", 202611);
```

`partial` identifies the **partition**, not a unique event within that partition. It represents a **partition-level query condition**, and does not satisfy the `findById`/`selectOneById` contract of an entity with a four-component primary key.

If the goal is "the 20 latest events", use an appropriate query method rather than misusing an incomplete ID. When a query provides the full partition key, Cassandra bounds its work to that single partition; you still need `LIMIT`, paging, and partition-size limits.

## 6. Accessing MapId via CassandraRepository

Repositories shield service layers from calling templates directly for basic CRUD. For an entity with multiple `@PrimaryKeyColumn` fields as in Section 4, the repository's ID type can be `MapId`:

```java
package com.example.events.repository;

import java.util.List;
import java.util.UUID;

import org.springframework.data.cassandra.core.mapping.MapId;
import org.springframework.data.cassandra.repository.CassandraRepository;
import org.springframework.data.cassandra.repository.Query;

import com.example.events.domain.EventRow;

public interface EventRepository
        extends CassandraRepository<EventRow, MapId> {

    @Query("SELECT * FROM events_by_bucket " +
           "WHERE tenant = ?0 AND bucket = ?1 LIMIT 20")
    List<EventRow> findLatestInBucket(UUID tenant, int bucket);
}
```

Usage:

```java
import java.time.Instant;
import java.util.Optional;
import java.util.UUID;

import org.springframework.data.cassandra.core.mapping.BasicMapId;
import org.springframework.data.cassandra.core.mapping.MapId;

UUID tenantId = UUID.fromString(
    "11111111-1111-1111-1111-111111111111"
);
UUID eventId = UUID.fromString(
    "22222222-2222-2222-2222-222222222222"
);
Instant at = Instant.parse("2026-11-25T08:00:00Z");

MapId id = BasicMapId.id("tenant", tenantId)
    .with("bucket", 202611)
    .with("occurred", at)
    .with("event", eventId);

Optional<EventRow> exactRow = repository.findById(id);
List<EventRow> latestRows = repository.findLatestInBucket(tenantId, 202611);
```

| API | Required Key Components | When to Use |
| --- | --- | --- |
| `repository.findById(id)` | **Full** row key (partition + clustering) | Fetch one specific event |
| `repository.existsById(id)` | Full row key | Check row existence by ID; mind distributed reads and CL |
| `repository.deleteById(id)` | Full row key | Delete an exact row; consider tombstones |
| `repository.save(entity)` | Entity with all primary key values populated | Write/upsert a row by key |
| `findLatestInBucket(tenant, bucket)` | Full **partition key** | Read a bounded list within a partition |
| `CassandraTemplate` or custom CQL | Per specific query and CQL rules | Dynamic queries, paging, fine-grained statement tuning |

When `repository.save(entity)` is called, Cassandra writes using the **entity's primary key**, while `MapId` serves to specify the key for lookups and deletions. Saving rows does not create multi-table ACID transactions, enforce cross-partition business uniqueness, or speed up queries missing a partition key.

**Note:** `CassandraRepository`, `CassandraTemplate` methods, and some ID options vary across Spring Data Cassandra versions. When upgrading, check the API of your target version and run integration tests against a real schema. The semantics of a **full key** versus a **partition key** remain constant.

## 7. Comparing MapId and Typed @PrimaryKeyClass

`MapId` is not the only way to represent a multi-component key. Spring Data Cassandra also supports **composite primary key classes**. When the domain calls for an explicit key type, you can declare:

```java
import java.io.Serializable;
import java.time.Instant;
import java.util.UUID;

import org.springframework.data.cassandra.core.cql.Ordering;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyClass;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyType;

@PrimaryKeyClass
public class EventKey implements Serializable {

    @PrimaryKeyColumn(
        type = PrimaryKeyType.PARTITIONED, ordinal = 0
    )
    private UUID tenant;

    @PrimaryKeyColumn(
        type = PrimaryKeyType.PARTITIONED, ordinal = 1
    )
    private Integer bucket;

    @PrimaryKeyColumn(
        type = PrimaryKeyType.CLUSTERED,
        ordinal = 0,
        ordering = Ordering.DESCENDING
    )
    private Instant occurred;

    @PrimaryKeyColumn(
        type = PrimaryKeyType.CLUSTERED,
        ordinal = 1,
        ordering = Ordering.ASCENDING
    )
    private UUID event;

    // Add constructors, getters/setters, equals, and hashCode.
}
```

The matching entity declares a single `@PrimaryKey` field:

```java
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("events_by_bucket")
public class EventWithTypedKey {

    @PrimaryKey
    private EventKey key;

    private String detail;

    // Add constructors, getters/setters, and other fields in real usage.
}
```

With a typed key, the repository uses `CassandraRepository<EventWithTypedKey, EventKey>`. The two entities `EventRow` (multiple `@PrimaryKeyColumn` directly) and `EventWithTypedKey` (a single `@PrimaryKey`) are **two alternative mappings for the same schema**; do not register and mix both without clear boundaries. In a real project, pick one consistent style and flesh it out completely.

| Criterion | `MapId` | `@PrimaryKeyClass` |
| --- | --- | --- |
| Key representation | Property name and value pairs | Dedicated Java class with typed fields |
| Java compiler checks | Cannot catch missing or misspelled key names at compile time | Stronger type safety for field names and types |
| Best suited for | Generic/dynamic access and quick repository/template utilities | Domains with heavily reused composite keys needing explicit APIs |
| Renaming a component | Must update all string key-building sites and tests | Cleaner field/class refactoring, though still must sync with CQL |
| Readability in services | Explicit with few fields; verbose with many fields | Concise when paired with clean constructors/factories |
| Design overhead | No extra key class needed | Must design constructors, equality, and key lifecycle |

**Design recommendation:** When a multi-component key flows across multiple layers, a typed key usually prevents more bugs. `MapId` is useful for understanding how Spring Data models row identity and for direct or generic operations. The choice lives at the Java API layer and does not change Cassandra's physical layout.

## 8. Common MapId Errors and Fixes

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| `findById` finds nothing even though CQL shows the row | Missing/wrong key component; timestamp mismatch; different keyspace/CL | Safely log key components; verify all four values, types, and keyspace in CQL |
| CQL throws `InvalidQueryException` or restriction error | Incomplete ID, mismatched property name, or invalid clustering filters | Inspect `PRIMARY KEY` via `DESCRIBE TABLE`; compare with `MapId` and mapping |
| Type conversion error | Passing `String` instead of `UUID`/`Instant`; wrong custom converter | Construct properly typed values and inspect mapping converters |
| Repository bean fails to initialize | Wrong `@EnableCassandraRepositories` package or invalid mapping metadata | Check repository/entity scan config and startup logs |
| List reads are very slow | Query lacks partition key, oversized partition, or heavy tombstones | Measure query execution, partition size, page size, and improve table model |
| `save` creates a new row instead of updating the old one | One of the primary key components was changed | Keep IDs immutable; moving a key requires writing the new row and deleting the old one |
| Deleting many rows slows reads | Tombstones accumulated from deletes/TTL | Review retention, delete volume, and compaction/repair with operations |
| Stale reads or timeouts | Unsynced replicas, unmet CL, or slow nodes | Check read/write CL, RF/DC, latency, and retries before blaming `MapId` |

### Two Design Mistakes to Avoid

**Mistake 1 — Treating MapId as a free-form query builder:** Creating a `MapId` with only `event_type` expecting Cassandra to find all events of that type. `event_type` is not part of the primary key, so that query requires an **appropriate table model or index**.

**Mistake 2 — Confusing row identity with partition identity:** `(tenant, bucket)` is sufficient to locate a partition, yet **insufficient** to identify a row when `occurred` and `event` are clustering columns. To read a list within a partition, use a CQL query with predicates and paging; to read or delete a specific row, supply the complete ID.

## 9. Paging, Consistency, and Performance with Composite Keys

### 9.1. Pagination Lives on List Queries, Not in MapId

`findById` is not a list-loading API and does not use multi-row page sizes. By contrast, `findLatestInBucket(tenant, bucket)` can return many rows ordered by `occurred DESC`. As data grows:

- Cap rows per query using `LIMIT` suited to the use case, without treating `LIMIT` as automatic pagination.
- Configure **fetch page size** and use the Java Driver/Spring Data **paging state** to fetch subsequent pages.
- Do not emulate relational SQL `OFFSET`: Cassandra is not optimized for skipping large numbers of rows via offset.
- Measure partition size and choose bucketing based on real load, not blindly by month.
- Avoid reading or deleting across large piles of tombstones, which sharply increases latency.

Example partition query with the Java Driver:

```java
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;

public final class EventPageReader {

    private final CqlSession session;
    private final PreparedStatement findLatest;

    public EventPageReader(CqlSession session) {
        this.session = session;
        this.findLatest = session.prepare(
            "SELECT tenant, bucket, occurred, event, event_type, detail " +
            "FROM learning.events_by_bucket " +
            "WHERE tenant = ? AND bucket = ? LIMIT 100"
        );
    }

    public ResultSet find(UUID tenantId, int bucket) {
        return session.execute(
            findLatest.bind(tenantId, bucket)
                .setPageSize(20)
        );
    }
}
```

`LIMIT 100` sets the **maximum rows** returned by the query, whereas `setPageSize(20)` controls **rows fetched per network page**. Depending on the Java Driver version, iterating `ResultSet` fetches subsequent pages automatically; async APIs and manual paging use explicit paging state persistence/restoration. Never expose raw paging states to untrusted clients or treat them as permanent pagination cursors.

### 9.2. Consistency Level Does Not Belong to MapId

`MapId` only represents an ID. How many replicas must respond depends on **RF**, **read/write CL**, and topology. For example, in a DC with RF = 3, a `LOCAL_QUORUM` read needs two replicas in the local DC to respond compatibly; if one replica goes down while two remain reachable, the request can still succeed.

- Choose CL based on business requirements: read-after-write, fault tolerance, latency, and topology.
- Keep event IDs and idempotency keys stable across write retries.
- Understand that `WriteTimeout` can occur after some replicas already applied the mutation; a timeout does not prove the write failed everywhere.
- Evaluate concurrent reads/writes, timestamps, and LWT when conditional operations are required; a multi-component ID does not provide linearizability on its own.
- On a single-node RF = 1 lab environment, do not extrapolate distributed guarantees of an RF = 3 cluster.

### 9.3. A Composite Key Does Not Make Every Query Fast

Even with a complete ID, operations can still suffer from network issues, consistency levels, or slow nodes. On multi-row reads, an unbalanced partition key also creates **hot partitions**. Do not judge performance by the number of key components; rely on query patterns, data distribution, cardinality, partition sizes, and metrics.

## 10. Hands-On Verification Across CQL, Repository, and Template

You can verify everything in a lab Cassandra instance with the `learning` keyspace, table, and seed data from Section 2. Spring Boot 3.x can configure the connection as:

```yaml
spring:
  cassandra:
    contact-points: 127.0.0.1
    port: 9042
    local-datacenter: dc1
    keyspace-name: learning
    schema-action: NONE
```

If the app runs on the same Docker network as Cassandra, replace `127.0.0.1` with the Compose service name. The driver's local DC must match `system.local`; `schema-action: NONE` prevents accidental table creation or alteration.

Test in order:

1. Run `DESCRIBE TABLE learning.events_by_bucket;` in `cqlsh` and note the exact partition/clustering keys and column types.
2. Run a `SELECT` with all four key values and confirm it returns the `ORDER_CREATED` row.
3. Build a `MapId` with `BasicMapId` using those four values, call `CassandraTemplate.selectOneById`, and compare against CQL.
4. Call `repository.findById(id)` to confirm the repository uses the same mapping.
5. Call `repository.findLatestInBucket(tenant, 202611)` to read both events in `occurred DESC` order. Explain why this method **does not require** `occurred` or `event`.
6. **Only in the lab environment**, try building a `MapId` omitting `event`; observe the error/behavior and confirm it is not a complete row identifier.
7. Test an ID whose timestamp differs by one millisecond from stored data: because the clustering key differs, it represents a different key.
8. To update `detail`, keep all four primary key components identical. Confirm no extra row is created under a new key.
9. Insert data into another bucket and confirm a partition query for `bucket = 202611` does not return rows from the other bucket.

**Timestamp note:** CQL `timestamp` stores millisecond precision. When constructing `Instant` from nanosecond sources, define a truncation/rounding rule during mapping and key construction; never use the current time to reconstruct a stored clustering key when looking up a specific row.

### Code Review Checklist

- [ ] **Full partition key and clustering columns** verified from DDL.
- [ ] `@PrimaryKeyColumn` fields have `PrimaryKeyType` and `ordinal` aligned with the schema.
- [ ] `MapId` uses the exact mapped property names and value types, with no non-key columns.
- [ ] Single-row reads/deletes via `findById`/`selectOneById` include **all key components**.
- [ ] List reads use partition-key queries with `LIMIT` and paging where needed.
- [ ] Typed `@PrimaryKeyClass` is chosen when domain APIs benefit from stronger type safety.
- [ ] Primary keys are not mutated like regular updates; key moves have an explicit workflow.
- [ ] Read/write CL, timeouts, retries, and idempotency are chosen around business needs.
- [ ] Tested against a real CQL schema, not only unit tests constructing value maps.
- [ ] Partition sizes, tombstones, and latencies are monitored for real queries.

**Conclusion:** `MapId` is Spring Data Cassandra's tool for expressing the **identity of a composite-primary-key row** using multiple values. To use it effectively, keep a clear boundary between **partition keys** and **clustering columns**: fetching a single row requires the full key, whereas reading lists requires a partition-scoped query with controlled paging, consistency, and performance.
