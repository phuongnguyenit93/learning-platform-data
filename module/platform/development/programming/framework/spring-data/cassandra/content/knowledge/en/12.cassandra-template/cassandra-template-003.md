# selectOneById and Composite Key Access

In **Spring Data Cassandra**, `CassandraTemplate` helps read and write entities using Java mapping metadata while allowing query construction when you need control over CQL conditions. For a row with a single primary key, looking up by ID is straightforward. However, when an Apache Cassandra table uses a **composite partition key and clustering keys**, the concept of an "ID" is no longer a single field: it can be a Java object holding **every component of the primary key**.

This lesson belongs to the **CassandraTemplate** chapter and focuses on `selectOneById` and proper access patterns for tables with **composite keys**. By the end of this lesson, you should be able to distinguish a **single-row lookup** from a query reading **multiple rows in a partition**, map composite keys with `@PrimaryKeyClass`, handle missing results, and avoid queries missing partition keys in a distributed data model.

## 1. Moving from Business Queries to the Primary Key

Suppose a service stores audit events. The two main requirements are:

1. Read **one specific event** when the tenant, UTC day, occurrence timestamp, and event ID are known.
2. Fetch the **50 newest events** for a tenant on a given day.

A table designed for those two read patterns:

```sql
CREATE TABLE events_by_tenant_day (
    tenant_id   text,
    event_day   date,
    occurred_at timestamp,
    event_id    uuid,
    event_type  text,
    payload     text,
    PRIMARY KEY ((tenant_id, event_day), occurred_at, event_id)
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id DESC);
```

The primary key consists of two parts:

| Component | Role in Cassandra | Impact on Queries |
| --- | --- | --- |
| `tenant_id` | First component of the partition key | Scopes data by tenant |
| `event_day` | Second component of the partition key | Partitions data by UTC day |
| `occurred_at` | First clustering column | Orders time within the partition, newest first |
| `event_id` | Second clustering column | Distinguishes events in the same millisecond and provides tie-breaker ordering |

Note the syntax `PRIMARY KEY ((tenant_id, event_day), occurred_at, event_id)`: the **nested parentheses** around `tenant_id, event_day` denote a **composite partition key**. The remaining two columns are **clustering columns**, not part of the partition key. Cassandra hashes the `(tenant_id, event_day)` pair to determine the partition; clustering columns locate rows within the partition.

```mermaid
flowchart TB
    A["Java EventKey"] --> T["tenantId + eventDay"]
    A --> C["occurredAt + eventId"]
    T --> P["Partition key: routes to partition"]
    C --> R["Clustering key: locates exact row in partition"]
    P --> DB[("Cassandra")]
    R --> DB
    S["CassandraTemplate.selectOneById(key, EventRecord.class)"] --> A
```

A CQL query fetching an exact row must identify both the partition and all clustering keys:

```sql
SELECT *
FROM events_by_tenant_day
WHERE tenant_id = ?
  AND event_day = ?
  AND occurred_at = ?
  AND event_id = ?;
```

In contrast, a query listing events for a day only needs the **complete partition key**, and can retrieve rows in clustering order:

```sql
SELECT *
FROM events_by_tenant_day
WHERE tenant_id = ? AND event_day = ?
LIMIT 50;
```

These two queries use the **same table** but differ in result scope. Choosing `selectOneById` versus `select(Query, ...)` must be based on the scope required by the business logic, not on whether the UI displays only one object.

## 2. Mapping Composite Keys with `@PrimaryKeyClass`

In Spring Data Cassandra, represent a composite primary key with a Java class annotated with `@PrimaryKeyClass`. Each key field is annotated with `@PrimaryKeyColumn` specifying `PARTITIONED` or `CLUSTERED` and its `ordinal`.

```java
import java.io.Serializable;
import java.time.Instant;
import java.time.LocalDate;
import java.util.Objects;
import java.util.UUID;
import org.springframework.data.cassandra.core.cql.Ordering;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyClass;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyType;

@PrimaryKeyClass
public class EventKey implements Serializable {

    @PrimaryKeyColumn(name = "tenant_id", ordinal = 0,
            type = PrimaryKeyType.PARTITIONED)
    private String tenantId;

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

    public EventKey() {}

    public EventKey(String tenantId, LocalDate eventDay,
                    Instant occurredAt, UUID eventId) {
        this.tenantId = tenantId;
        this.eventDay = eventDay;
        this.occurredAt = occurredAt;
        this.eventId = eventId;
    }

    public String getTenantId() { return tenantId; }
    public LocalDate getEventDay() { return eventDay; }
    public Instant getOccurredAt() { return occurredAt; }
    public UUID getEventId() { return eventId; }

    public void setTenantId(String tenantId) { this.tenantId = tenantId; }
    public void setEventDay(LocalDate eventDay) { this.eventDay = eventDay; }
    public void setOccurredAt(Instant occurredAt) {
        this.occurredAt = occurredAt;
    }
    public void setEventId(UUID eventId) { this.eventId = eventId; }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof EventKey that)) return false;
        return Objects.equals(tenantId, that.tenantId)
                && Objects.equals(eventDay, that.eventDay)
                && Objects.equals(occurredAt, that.occurredAt)
                && Objects.equals(eventId, that.eventId);
    }

    @Override
    public int hashCode() {
        return Objects.hash(tenantId, eventDay, occurredAt, eventId);
    }
}
```

Key points to remember:

- Each column's `ordinal` and `type` must match the key definition in CQL. `event_day` is declared `PARTITIONED`, not a clustering column.
- `LocalDate` maps to CQL `date`; `Instant` maps to `timestamp`; `UUID` maps to `uuid`.
- `equals()` and `hashCode()` compare all four components by value. Do not treat `eventId` alone as the full key of this table.
- Because the example uses `timestamp`, Cassandra stores **millisecond** precision. `Instant` values used in the key must be normalized consistently when writing and reading back.

The key object may be constructed from a request, but before querying you must verify tenant access permissions and ensure **no key component is null**. A composite key missing `eventDay` or `occurredAt` does not turn into a "fuzzy" lookup via `selectOneById`.

## 3. Entity with a Composite Key Object Annotated with `@PrimaryKey`

```java
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("events_by_tenant_day")
public class EventRecord {

    @PrimaryKey
    private EventKey key;

    @Column("event_type")
    private String eventType;

    @Column("payload")
    private String payload;

    public EventRecord() {}

    public EventRecord(EventKey key, String eventType, String payload) {
        this.key = key;
        this.eventType = eventType;
        this.payload = payload;
    }

    public EventKey getKey() { return key; }
    public String getEventType() { return eventType; }
    public String getPayload() { return payload; }

    public void setKey(EventKey key) { this.key = key; }
    public void setEventType(String eventType) { this.eventType = eventType; }
    public void setPayload(String payload) { this.payload = payload; }
}
```

`@PrimaryKey` is placed on the `EventKey` field. Spring Data Cassandra uses metadata inside `EventKey` to map the key columns, while `event_type` and `payload` are regular data columns. Entities are not directly injected Spring beans; Spring Data instantiates entity objects when reading rows.

Do not place a simple `@Id` on `eventId` alone if the actual schema includes both partition keys and multiple clustering columns. The mapping must describe **the exact primary key Cassandra uses**, otherwise ID lookups and generated read/write statements may fail to match the table.

## 4. `CassandraTemplate.selectOneById`: Finding Exactly One Row

`CassandraTemplate` is Spring Data Cassandra's entity-operations API. Once the application has configured `CqlSession` and mapping, a service can inject the template:

```java
import java.util.Objects;
import java.util.Optional;
import org.springframework.data.cassandra.core.CassandraTemplate;
import org.springframework.stereotype.Service;

@Service
public class EventLookupService {
    private final CassandraTemplate template;

    public EventLookupService(CassandraTemplate template) {
        this.template = template;
    }

    public Optional<EventRecord> findByKey(EventKey key) {
        Objects.requireNonNull(key, "key");
        if (key.getTenantId() == null || key.getTenantId().isBlank()
                || key.getEventDay() == null
                || key.getOccurredAt() == null
                || key.getEventId() == null) {
            throw new IllegalArgumentException("Missing key component");
        }

        EventRecord event = template.selectOneById(
                key, EventRecord.class);
        return Optional.ofNullable(event);
    }
}
```

**Core signature:** `selectOneById(Object id, Class<T> entityClass)`. With the entity above, the `id` argument is an `EventKey` containing the **complete primary key**, not just `UUID eventId`.

Behavior to understand:

1. The template uses entity metadata to determine the table and primary key components.
2. It constructs/executes the keyed read operation and maps the resulting row to `EventRecord`.
3. If no matching row exists, this synchronous API returns `null`; the service can wrap it in `Optional.ofNullable(...)` to express the not-found case.
4. If connectivity/driver/CQL/mapping fails, that is a **data access error**, not a "not found" case; do not swallow every exception into `Optional.empty()`.

Example of constructing the key on the caller side:

```java
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneOffset;
import java.util.UUID;

Instant occurredAt = Instant.parse("2026-11-25T02:30:12.123Z");
LocalDate eventDay = occurredAt.atZone(ZoneOffset.UTC).toLocalDate();
UUID eventId = UUID.fromString(
        "550e8400-e29b-41d4-a716-446655440000");

EventKey key = new EventKey(
        "tenant-a", eventDay, occurredAt, eventId);

// Once EventLookupService is injected:
// Optional<EventRecord> result = lookup.findByKey(key);
```

If the writer buckets dates by UTC, the reader must also derive `eventDay` in UTC. Computing the date in a browser's local time zone when the writer bucketed in UTC can make the request query the wrong partition. For `timestamp`, consistently truncate/round to milliseconds before building the key; two `Instant` values differing only in sub-millisecond fractions represent the exact same `timestamp` value in Cassandra.

### 4.1. Writing a Row and Querying It Back by Key

With a valid entity:

```java
EventRecord record = new EventRecord(
        key, "LOGIN", "{\"ok\":true}");

template.insert(record);

EventRecord fetched = template.selectOneById(
        record.getKey(), EventRecord.class);
```

`insert` is a write operation performed by the template using entity mapping. Cassandra uses upsert semantics in many write statements: do not assume `insert` enforces a "record must not already exist" constraint like some relational databases. If business logic requires preventing duplicates, consider **conditional writes/LWT** and their cost.

In a distributed system, whether an immediate read sees a just-written row also depends on consistency level, replication factor, topology, and execution path. This example illustrates the Java-layer API and does not promise a read-after-write SLA for every cluster configuration.

## 5. Full Primary Key vs. Full Partition Key

Two concepts are often confused:

**Full primary key** = all columns `tenant_id`, `event_day`, `occurred_at`, `event_id`. It identifies **a single row** and fits `selectOneById(EventKey, EventRecord.class)`.

**Full partition key** = only `tenant_id`, `event_day`. It identifies **a partition**, which can contain many rows; when querying lists, use `Query`/`Criteria`, limits, and appropriate paging.

| Known Inputs | Identifiable Result | API to Consider |
| --- | --- | --- |
| `tenantId + eventDay + occurredAt + eventId` | One specific row | `selectOneById(EventKey, EventRecord.class)` |
| `tenantId + eventDay` | Multiple rows in one partition | `select(Query, EventRecord.class)` |
| `tenantId + eventDay + occurredAt` | Potentially multiple rows in the same millisecond | `select(Query, EventRecord.class)` |
| `eventId` only | Partition and full key unknown | Requires another lookup table/access pattern |
| `tenantId` only | Does not identify a partition when `eventDay` is also part of the partition key | Query by day or design a different table |

Because `eventId` is merely a clustering column, a lone `UUID` is insufficient to locate a row in this table. Naming a method `findByEventId` or passing a standalone UUID to `selectOneById` will not make Cassandra automatically locate which partition holds the data.

## 6. Reading Multiple Rows in a Partition with `Query` and `Criteria`

To read the 50 newest events on a day, use `select(Query, Class<T>)`:

```java
import java.time.LocalDate;
import java.util.List;
import org.springframework.data.cassandra.core.CassandraTemplate;
import org.springframework.data.cassandra.core.query.Criteria;
import org.springframework.data.cassandra.core.query.Query;

public List<EventRecord> latestInDay(
        CassandraTemplate template,
        String tenantId, LocalDate eventDay, int limit) {

    if (tenantId == null || tenantId.isBlank()
            || eventDay == null || limit < 1 || limit > 100) {
        throw new IllegalArgumentException("Invalid query parameters");
    }

    Query query = Query.query(Criteria.where("tenant_id").is(tenantId))
            .and(Criteria.where("event_day").is(eventDay))
            .limit(limit);

    return template.select(query, EventRecord.class);
}
```

By default, the example table declares clustering order `occurred_at DESC, event_id DESC`, which matches the requirement to fetch newer events first. To filter a time range within the same day, add `Criteria` for the `occurred_at` clustering column:

```java
Query rangeQuery = Query
        .query(Criteria.where("tenant_id").is(tenantId))
        .and(Criteria.where("event_day").is(eventDay))
        .and(Criteria.where("occurred_at").gte(fromInclusive))
        .and(Criteria.where("occurred_at").lt(toExclusive))
        .limit(50);

List<EventRecord> rows = template.select(
        rangeQuery, EventRecord.class);
```

`fromInclusive` and `toExclusive` are `Instant` values validated beforehand. The `[fromInclusive, toExclusive)` interval avoids overlaps at time boundaries. If the time span crosses multiple UTC days, querying one `eventDay` **does not automatically cover other daily partitions**; the service must query the relevant buckets and control fan-out.

### Why Not Use `selectOne` for List Queries?

`CassandraTemplate` also provides `selectOne(Query, Class<T>)` when a query is expected to return **one** entity. However, if the condition only restricts a partition containing many rows, it is inherently a **multi-row** query. Do not rely on `selectOne` to silently pick the "first row" of an unbounded or contractually unordered set.

When you want the newest record, explicitly define the clustering order, query limit, and selection rationale. When you want to read a row with its complete ID, `selectOneById` is clearer and avoids manually building predicates for every key column.

## 7. Comparing Access Layers When Using Composite Keys

An application may use multiple Cassandra access APIs, none of which bypass key rules:

| API | How Access Is Expressed | Usage with Composite Keys |
| --- | --- | --- |
| `CassandraTemplate.selectOneById` | ID object + entity class | Pass `EventKey` with all four components |
| `CassandraTemplate.select` | `Query`/`Criteria` + entity class | Query a single partition or valid range |
| `CassandraRepository.findById` | Repository interface, returns `Optional<Entity>` | `CassandraRepository<EventRecord, EventKey>` |
| `CqlTemplate` | CQL and `RowMapper` | Bind each key column, map `Row` manually |
| Java Driver `CqlSession` | Prepared/bound statements, `Row` | Control statements, paging, and execution options |

Equivalent repository example for reading by full key:

```java
import org.springframework.data.cassandra.repository.CassandraRepository;

public interface EventRepository
        extends CassandraRepository<EventRecord, EventKey> {
}
```

```java
// Repository returns Optional; synchronous template returns entity or null.
Optional<EventRecord> fromRepository = repository.findById(key);
Optional<EventRecord> fromTemplate = Optional.ofNullable(
        template.selectOneById(key, EventRecord.class));
```

There is no need to redeclare a `findById` that duplicates the default repository API. When a service has many valid dynamic queries along the partition key, `CassandraTemplate` lets you control `Query` directly while preserving entity mapping. When specialized CQL is needed, `CqlTemplate` or `CqlSession` allows deeper control at the statement/driver level.

## 8. Accessing When Only `eventId` Is Known: Need Another Access Pattern

Systems often expose URLs like `/events/{eventId}`, yet `events_by_tenant_day` **does not support point reads by `event_id` alone**. This is a data modeling issue, not a limitation solvable with another `selectOneById` overload.

One option is an event **location lookup** table:

```sql
CREATE TABLE event_location_by_id (
    event_id    uuid PRIMARY KEY,
    tenant_id   text,
    event_day   date,
    occurred_at timestamp
);
```

Read flow:

1. Look up `eventId` in `event_location_by_id` to retrieve tenant/day/timestamp (a single-key partition).
2. Verify tenant ownership and access permissions against the authenticated context.
3. Construct `EventKey(tenantId, eventDay, occurredAt, eventId)`.
4. Call `CassandraTemplate.selectOneById(key, EventRecord.class)` on the main events table.

This involves **two reads** across two explicitly designed access patterns. The lookup table must be written and updated synchronously at the business level; if writing to one of the two tables fails, retries/idempotency and reconciliation are required. Do not assume a single repository call will automatically join two tables like a relational database.

If the application always knows `tenantId` when reading by ID, you can key the lookup table by `(tenant_id, event_id)` to keep tenant isolation inside the key itself. The choice depends on the query contract, authorization requirements, and data volume.

## 9. Key Precision and Queries Returning Nothing

A subtle bug: the caller believes it has the "same timestamp," yet the `Instant` differs in precision from the value actually stored in Cassandra.

```java
import java.time.Instant;

Instant input = Instant.parse("2026-11-25T02:30:12.123456789Z");
Instant normalized = Instant.ofEpochMilli(input.toEpochMilli());

// normalized = 2026-11-25T02:30:12.123Z
```

CQL `timestamp` stores millisecond precision, whereas `Instant` can hold nanoseconds. If the key is built from `input` before writing, and a later lookup reconstructs the key with a different value, the query may fail to find the intended row. Apply a single normalization rule **before writing and when reconstructing keys**, and never recompute a fresh timestamp with `Instant.now()` when looking up an existing event.

Other reasons `selectOneById` returns no result:

- `eventDay` was computed in local time instead of UTC.
- `tenantId` does not match the row's tenant.
- `eventId` differs from the row's actual ID, or a business ID was confused with the clustering key.
- The row was not successfully written, expired via TTL, was deleted, or is not yet visible under the current consistency configuration.
- The table/keyspace configured on `CassandraTemplate` is not where the data was actually written.

**Not found** should be reported as "no row matches this key" at the application layer. Driver errors, timeouts, or invalid queries/schemas must be handled as a separate error category rather than returning `Optional.empty()` to mask operational incidents.

## 10. Consistency, Performance, and Paging

`selectOneById` with a full primary key is a **point lookup** following a well-defined access path. It generally offers a more predictable read scope than queries lacking a partition key, though response latency still depends on row size, replica health, topology, and consistency level.

### 10.1. Consistency Is Not a Property of the Java Method

Levels such as `LOCAL_ONE` and `LOCAL_QUORUM` are **Cassandra execution options**, configurable at the driver, template, or statement level depending on version and setup. Simply using `selectOneById` does not mean every read is guaranteed the same consistency level. Choose a level aligned with your replication factor, data centers, read-after-write requirements, and latency targets.

Reading by full key does not automatically fix partial writes across auxiliary tables. If you added an `event_location_by_id` table, you need a synchronization and reconciliation process between the two tables.

### 10.2. Paging Is Only for Multi-Row Read Paths

`selectOneById` identifies a single row and therefore **needs no paging**. Queries like `latestInDay` can return many rows, so limit results and design next-page navigation if the UI allows browsing deep history. Cassandra uses **paging state** and clustering-key queries; there is no arbitrary `OFFSET` model like traditional SQL.

With clustering order `occurred_at DESC, event_id DESC`, a next-page cursor needs the last row's key details (including both `occurred_at` and `event_id` for keyset paging), rather than keeping only the timestamp, because multiple rows may share the same millisecond. When querying across multiple days, you must coordinate multiple partitions and merge results; `selectOneById` does not do this automatically.

### 10.3. Observing Access Costs

For point lookups and related APIs, monitor:

- P95/P99 latency, timeouts, retries, and effective query consistency.
- Number of partitions and rows requested, especially in list queries.
- Row/partition sizes, TTL/tombstones, and any queries using `ALLOW FILTERING`.
- Not-found rates broken down by business cause, wrong key/bucket, or data sync errors.

Do not try to replace query-driven data modeling by switching from `CassandraTemplate` to a lower-level API. CQL validity and cost are still governed by table keys and the cluster.

## 11. Common Mistakes When Working with Composite Keys

| Mistake | Why It Causes Errors or Wrong Results | How to Fix |
| --- | --- | --- |
| Calling `selectOneById(eventId, EventRecord.class)` | `eventId` is only part of the primary key | Pass a full `EventKey` or design a lookup table by ID |
| Confusing the partition key with the full primary key | Knowing only tenant and day does not identify a single row | Use `select(Query, ...)` to read a list within the partition |
| Swapping `ordinal` or misdeclaring `PARTITIONED`/`CLUSTERED` | Mapping does not match the CQL schema | Cross-check `PRIMARY KEY` and `CLUSTERING ORDER` |
| Deriving the date from server local time zone | Reader computes a different partition than writer | Define a consistent UTC or business-zone bucketing rule |
| Using an unnormalized `Instant` as a timestamp key | Millisecond precision mismatch | Normalize and reuse the exact stored ID values |
| Returning `Optional.empty()` for all exceptions | Hides CQL/driver/mapping failures | Distinguish not-found from data access errors |
| Using `selectOne(Query)` with conditions matching many rows | Cannot guarantee which row is right if query contract is unclear | Query by full key or define explicit limit/ordering |
| Querying only with `tenantId` on a composite partition key | Cannot locate a single partition under the current access pattern | Supply the day or design another table |
| Using `ALLOW FILTERING` to "fix" missing keys | Can cause expensive scans and unpredictable latency | Design tables around query patterns and proper keys |
| Using `COUNT(*)` to paginate long lists | Can scan data across many partitions | Use `LIMIT`, cursor/paging state, and bounded ranges |

## 12. Implementation Checklist

1. **Lock down the query first:** point lookup by full key or list by partition?
2. **Inspect the CQL schema:** verify exact partition keys, clustering keys, column types, and ordering.
3. **Map the entity:** `@PrimaryKeyClass` and `@PrimaryKeyColumn` match schema; `@PrimaryKey` holds the key object.
4. **Confirm data types:** `LocalDate` for `date`, `Instant` for `timestamp`, `UUID` for `uuid`; consistent UTC and precision.
5. **Validate input keys:** all components present, non-null, tenant and authorization verified.
6. **Pick the right API:** `selectOneById` for full IDs, `select(Query, ...)` for multiple rows in a partition.
7. **Define error handling:** `null` means not found; exceptions must be monitored and classified.
8. **Define lookup paths for partial keys:** is there a separate lookup table or must clients supply full partition keys?
9. **Test against real Cassandra:** round-trip read/write, same-millisecond timestamps, wrong buckets, timeouts, and consistency.
10. **Monitor performance:** latency, paging, fan-out, partition size, and cluster request counts.

## 13. Self-Practice

**Scenario A.** A table has `PRIMARY KEY ((tenant_id, event_day), occurred_at, event_id)`. The API receives `tenantId`, `eventDay`, and `eventId`, but not `occurredAt`. Can you call `selectOneById` directly?

**Hint:** The full primary key is incomplete. You need the exact timestamp or a lookup table by ID; do not assume Cassandra automatically searches all rows in the partition by a trailing clustering column when a leading column is missing.

**Scenario B.** You want the 50 newest events for a day, knowing `tenantId` and `eventDay`. Should you call `selectOneById` 50 times?

**Hint:** You do not have the 50 IDs upfront, and the query is inherently reading multiple rows in one partition. Use `Query` over the full partition key with `limit(50)`, taking advantage of the table's clustering order.

**Scenario C.** The writer generates `Instant.parse("2026-11-25T02:30:12.123456789Z")` as a `timestamp` clustering key. The reader only preserves the original nanosecond value in a token. What should you watch out for?

**Hint:** Cassandra `timestamp` has millisecond precision, so normalize and exchange the stored key value. Avoid assuming sub-millisecond nanoseconds survive a round-trip.

**Scenario D.** `selectOneById` occasionally times out. A developer catches all exceptions and returns `Optional.empty()` so the API does not fail. Is that right?

**Hint:** No. A timeout is a data access error, not proof that the row does not exist. Apply an explicit retry policy, monitor consistency, and return an appropriate error.

## Conclusion

`CassandraTemplate.selectOneById` is a concise way to retrieve **a single entity when you have the exact full primary key**. With composite keys, the Java ID is a `@PrimaryKeyClass` object containing both partition keys and clustering keys. When you only know the full **partition key** and want to read multiple rows, use `select(Query, Entity.class)` with valid CQL conditions, result limits, and appropriate paging.

In Spring Data Cassandra, mapping API convenience does not remove the distributed data model. **Design access patterns → define partition/clustering keys → map the composite ID → choose `selectOneById` or partition queries → control consistency and performance** is the sequence that keeps Cassandra access accurate and predictable.
