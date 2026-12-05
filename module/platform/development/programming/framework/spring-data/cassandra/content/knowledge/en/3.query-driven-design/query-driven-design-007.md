# Identifying Query Constraints Before Creating a Repository

In **Spring Data Cassandra**, writing a `CassandraRepository` interface should happen **only after** you have determined how the application needs to read and write data. Repositories help access Apache Cassandra via entity mappings and Java methods, yet they do not automatically produce a data model suited to every query.

Unlike the familiar approach in many relational databases (normalize tables first, then join data and add queries), Cassandra usually demands **query-driven design**. The partition key determines how data is distributed; clustering columns determine row order within a partition. A repository method works correctly and efficiently only when its filter conditions, sort order, result size, and pagination style align with those design decisions.

This lesson belongs to the **Query-Driven Design** chapter. Its goal is to turn business requirements into a **query contract**, verify whether CQL can serve it, and only then create tables, entities, and repositories. The same discipline applies later when choosing `CassandraTemplate`, `CqlTemplate`, or `CqlSession`.

## 1. Why identify queries before writing a repository?

Suppose a system stores audit events for multiple tenants. A developer might imagine one table containing all fields:

```text
AuditEvent
  eventId, tenantId, actorId, eventType, occurredAt, payload
```

Then they plan to create:

```java
List<AuditEvent> findByTenantId(String tenantId);
List<AuditEvent> findByActorId(String actorId);
List<AuditEvent> findByEventType(String eventType);
```

These Java method signatures **do not prove** Cassandra will execute the corresponding queries cleanly. If the table is partitioned by `tenant_id` and day, a query with only `actor_id` may have no way to locate which partition to read. If you want to sort events across multiple partitions by time, clustering order within a single partition does not provide global ordering on its own.

A repository only describes **how to invoke** a query; table design and CQL statements determine **where data is read** and **at what cost**. Therefore, gather constraints first:

- Which fields do users filter by? Which are **required**, and which are **optional**?
- Do results need sorting? By which column, ascending or descending, within one partition or across many partitions?
- Does each read need 1 row, the 50 most recent rows, or the entire history?
- What are the read/write frequencies, latency targets, concurrency levels, and traffic distributions?
- How long is data retained? Do any tenants or keys experience sharp growth spikes?
- Are read-your-writes, multi-datacenter reads, or conditional writes required?

A prematurely created repository can tie table design to an object model and lead to `ALLOW FILTERING`, wide scans, or expensive workarounds later.

## 2. Defining a query contract before writing CQL

A **query contract** is an explicit description of a data operation that a screen, API, or business flow actually needs. It does not have to be a heavy document; a single table agreed upon by product and engineering teams is enough to uncover many risks.

| Component to finalize | Question to answer | Example for the audit system |
| --- | --- | --- |
| Purpose | What task is the user performing? | View a tenant's 50 newest events on a day |
| Required filter keys | Which fields does every request always supply? | `tenantId` and `eventDay` |
| Optional conditions | Which filters may be included or omitted? | `actorId`, `eventType` |
| Result ordering | By which field, ascending or descending? | `eventTime DESC` |
| Time range | One day, a date range, or unbounded? | One day in UTC |
| Result size | Maximum rows per fetch? | 50 rows/page |
| Pagination | Next chunk, jump to page N, or full export? | Next chunk via cursor |
| Load and latency | Request rate, payload size, p95/p99 targets? | Measure against real traffic; numbers not yet fixed |
| Consistency | Must data appear immediately after write? | Tolerate brief sync lag across read tables |
| Data lifecycle | How does data expire or update? | Retain 90 days, potentially using TTL |
| Access scope | Must queries always be scoped by tenant/user? | Every business query bound to tenant |

Values like 50 rows/page or 90 days here are **illustrative assumptions**, not Cassandra defaults. In a real project, confirm them against business requirements and measure on representative data.

If a field is *optional*, ask further: when that field is absent, does the application follow the same access path or a different one? Cassandra does not guarantee every filter combination can be served by a single table. Many queries that look similar require two tables serving two distinct **access patterns**.

### Also record write and data-mutation rules

Reading sits at the center of query-driven design, yet the contract must also state how writes behave: can an event be edited; do retries rewrite records; must multiple query-serving tables receive the same data; are per-tenant deletes or TTLs required? Supporting multiple read paths usually trades off against **writing to multiple tables** and maintaining consistency across them.

## 3. Building a query matrix for a concrete scenario

Suppose the audit application has four requirements:

| ID | Business query | Required inputs | Order/limit | Initial observation |
| --- | --- | --- | --- | --- |
| Q1 | Latest events of a tenant on a given day | `tenantId`, `eventDay` | Newest first, max 50 | Fits partition by tenant + day |
| Q2 | View event details from an ID in a link | `eventId` | Max 1 | Needs an ID lookup path |
| Q3 | View one actor's activity on a given day | `tenantId`, `actorId`, `eventDay` | Newest first, max 50 | Likely needs an actor-keyed table |
| Q4 | Count events by type over 30 days | `tenantId`, type, and date range | Aggregation | Consider summary table / dedicated pipeline |

Do not lump Q1–Q4 into one repository method full of optional parameters hoping Cassandra figures out an efficient execution plan. First establish a **predictable read path** for each query.

Decision flow:

```mermaid
flowchart TD
    A["API / business requirement"] --> B["List query contract"]
    B --> C{"Suitable partition key exists?"}
    C -- "Yes" --> D["Verify clustering, ORDER BY, range, LIMIT"]
    C -- "No" --> E["Design new read table or access pattern"]
    E --> D
    D --> F{"Load, partition size, paging acceptable?"}
    F -- "No" --> G["Adjust bucket/shard, projection, or read flow"]
    G --> D
    F -- "Yes" --> H["Define CQL and primary key"]
    H --> I["Map entities and create repository"]
```

## 4. From Q1 to the Cassandra primary key

Q1 always supplies `tenantId` and a day, returning the newest results first. One viable design:

```sql
CREATE TABLE audit_events_by_tenant_day (
    tenant_id   text,
    event_day   date,
    event_time  timeuuid,
    event_id    uuid,
    actor_id    text,
    event_type  text,
    payload     text,
    PRIMARY KEY ((tenant_id, event_day), event_time)
) WITH CLUSTERING ORDER BY (event_time DESC);
```

In `PRIMARY KEY ((tenant_id, event_day), event_time)`:

1. `tenant_id` and `event_day` form a **composite partition key**. Both components must be supplied to target the exact partition under this design.
2. `event_time` is a `timeuuid` **clustering column**, sorting rows inside the same partition. This type combines timestamp information with a uniqueness component to separate events.
3. `event_id` is the business ID stored in the row; it **does not automatically act as a table-wide lookup key**. If Q2 only knows `eventId`, another access path is needed.
4. `CLUSTERING ORDER BY (event_time DESC)` serves Q1 reading newest data first without sorting bulk results in the application.

CQL representing Q1:

```sql
SELECT tenant_id, event_day, event_time, event_id,
       actor_id, event_type, payload
FROM audit_events_by_tenant_day
WHERE tenant_id = ? AND event_day = ?
LIMIT 50;
```

All partition key conditions use equality, and the system returns only a bounded row count. If the application picks an `event_time` interval within the same day, you can add a range condition on the clustering column, such as `event_time < ?` for the next page.

**Time model note:** `event_day` must be derived under a consistent rule (such as the UTC date of when the event occurred). If the UI shows dates in the user's local timezone, the service must translate the time window into the corresponding UTC buckets; never assume a local calendar day aligns with a single UTC day.

### Why not use one partition for all events of a tenant?

If the partition key is just `tenant_id`, a large tenant's data can pile into an enormous partition and create a **hot partition** under continuous reads/writes. Adding a daily bucket bounds data per partition, in exchange for multi-day queries having to read multiple partitions and merge them in the application or a dedicated layer.

Choosing daily, hourly, or sharded buckets has no fixed formula. It depends on per-tenant write rate, row size, retention duration, traffic distribution, and the fan-out cost a query can tolerate.

## 5. Spotting which queries the table does not support

With `audit_events_by_tenant_day` above:

| Requirement or CQL | Assessment | Reason |
| --- | --- | --- |
| `WHERE tenant_id = ? AND event_day = ?` | Fits | Supplies full partition key |
| Plus `AND event_time < ?` | Fits | Clustering column bound within the partition |
| `WHERE tenant_id = ?` | Does not match chosen read path | Missing `event_day` component of partition key |
| `WHERE actor_id = ?` | Does not fit | `actor_id` is not a partition key in this table |
| `WHERE tenant_id = ? AND event_day = ? ORDER BY event_type` | Not served by current clustering order | `event_type` is not a clustering column |
| `SELECT * FROM audit_events_by_tenant_day LIMIT 50` | May run, but not a predictable-cost production query | Not scoped to a partition; must traverse across data ranges |
| Table-wide `SELECT count(*)` to draw pagination | Should not be on a hot read path | Can force reading massive amounts of data |

Cassandra features like secondary indexes, Storage-Attached Indexes (on supported versions/deployments), materialized views, or `ALLOW FILTERING` can enable certain queries. They **do not automatically make every query efficient**: verify cluster support, selectivity, data distribution, and operational plans before choosing them. In particular, `ALLOW FILTERING` should never be the default fix for an unsuitable partition key.

This is why you must verify **the intended CQL before writing `findByActorId(...)`**. Spring Data method names do not change how Cassandra routes or reads data.

## 6. Designing additional tables for other queries

### Q2: lookup by `eventId`

If an API receives a standalone `eventId`, create a table serving that key directly:

```sql
CREATE TABLE audit_events_by_id (
    event_id    uuid PRIMARY KEY,
    tenant_id   text,
    event_day   date,
    event_time  timeuuid,
    actor_id    text,
    event_type  text,
    payload     text
);
```

```sql
SELECT * FROM audit_events_by_id
WHERE event_id = ?;
```

In the API, still enforce authorization for the current tenant. When `event_id` is a globally unique lookup key, the application can fetch the row by ID and verify `tenant_id` against the authenticated context; if strict isolation must be enforced directly in the query, evaluate key `(tenant_id, event_id)` and adjust the API contract to always require `tenantId`.

### Q3: viewing activity by actor

If Q3 is a frequent read path, create a table keyed by actor:

```sql
CREATE TABLE audit_events_by_actor_day (
    tenant_id   text,
    actor_id    text,
    event_day   date,
    event_time  timeuuid,
    event_id    uuid,
    event_type  text,
    PRIMARY KEY ((tenant_id, actor_id, event_day), event_time)
) WITH CLUSTERING ORDER BY (event_time DESC);
```

```sql
SELECT event_id, event_time, event_type
FROM audit_events_by_actor_day
WHERE tenant_id = ? AND actor_id = ? AND event_day = ?
LIMIT 50;
```

This table stores only the columns needed for the Q3 list. If detailed `payload` is needed, look it up by `event_id` via Q2; this trades duplicated data size against extra reads.

### Q4: aggregated metrics

The requirement "count events by type over 30 days" should not blindly become `repository.countByEventType(...)` on the event table. Clarify whether real-time figures are needed or lag is acceptable, then consider an **aggregation table by tenant/type/day** maintained by a data processing pipeline. Avoid assuming `COUNT(*)` is cheap just because a repository returns a single integer.

**Trade-off to agree on upfront:** each event may need to be written into `audit_events_by_tenant_day`, `audit_events_by_id`, and `audit_events_by_actor_day`. Cassandra does not provide a relational ACID transaction spanning arbitrary tables; the system must specify retries, partial writes, resynchronization, and acceptable consistency guarantees. Do not treat batches as a generic way to "make all writes safe and faster"; large batches spanning many partitions carry significant overhead.

## 7. Checking load, partition size, and pagination capability

A syntactically valid query can still perform poorly at real scale. Before finalizing schemas, evaluate at least three aspects.

### 7.1. Partition size and hotness

Rough estimate:

```text
rows_per_partition ≈ events_per_second_per_key × seconds_per_bucket
raw_payload_bytes ≈ rows_per_partition × average_event_bytes
```

Illustrative example: a tenant averages **20 events/second**. With daily buckets, that partition holds roughly `20 × 86,400 = 1,728,000` events/day. At 1 KiB/event on average, raw payload alone is ~1.65 GiB before overhead, indexes, compression, and replicas. Such a large partition warrants re-evaluation and load testing rather than assuming daily partitioning is safe.

You can consider hourly buckets or adding deterministic shards hashed from the event ID, though each added shard requires "50 most recent events" to query multiple partitions and merge results on the client side. Base decisions on **the largest tenant's distribution and real queries**, not merely system-wide averages.

### 7.2. Pagination

Cassandra uses **paging state** to continue reading data; this is not an arbitrary `OFFSET` model. If a contract demands jumping straight to "page 1000," revisit the UX or query design. For a stream of newest events, one viable pattern is a **cursor on the clustering key**:

```sql
-- First page of a partition
SELECT * FROM audit_events_by_tenant_day
WHERE tenant_id = ? AND event_day = ?
LIMIT 50;

-- Next page: event_time smaller than the last key on the previous page
SELECT * FROM audit_events_by_tenant_day
WHERE tenant_id = ? AND event_day = ?
  AND event_time < ?
LIMIT 50;
```

This example assumes `event_time` is unique per row and sorted descending. The cursor must stay bound to the right tenant, day bucket, and query conditions, and pass authorization checks. When using the driver's paging state, treat the token as opaque data and reuse it only for the identical query and parameters; never treat it as an incrementable page number.

**Distinction:** `LIMIT 50` caps the rows returned by the query; driver `page size` primarily controls how many rows are fetched per network page round-trip. The two mechanisms serve different purposes.

### 7.3. Latency, consistency, and retention period

The contract should record target p95/p99 latency, call frequency, and expected consistency level. For example, `LOCAL_ONE` generally requires fewer responding replicas than `LOCAL_QUORUM`, yet the actual choice depends on replication factor, topology, fault tolerance, and read/write consistency requirements. You cannot infer that simply switching from Repository to `CqlTemplate` satisfies an SLA.

If audit data must be kept for 90 days, evaluate TTL according to retention policies and tombstone impact on queries. TTL does not replace choosing sensible partition buckets; mass expirations and scanning across many tombstones can degrade performance.

## 8. Create entities and repositories only after locking down the contract

Once Q1 is confirmed to fit `audit_events_by_tenant_day`, map the composite key with Spring Data Cassandra:

```java
import java.io.Serializable;
import java.time.LocalDate;
import java.util.UUID;
import org.springframework.data.cassandra.core.cql.Ordering;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyClass;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyType;

@PrimaryKeyClass
public class AuditEventKey implements Serializable {

    @PrimaryKeyColumn(name = "tenant_id", ordinal = 0,
            type = PrimaryKeyType.PARTITIONED)
    private String tenantId;

    @PrimaryKeyColumn(name = "event_day", ordinal = 1,
            type = PrimaryKeyType.PARTITIONED)
    private LocalDate eventDay;

    @PrimaryKeyColumn(name = "event_time", ordinal = 2,
            type = PrimaryKeyType.CLUSTERED,
            ordering = Ordering.DESCENDING)
    private UUID eventTime;

    public AuditEventKey() {}

    // Complete constructors, getters/setters, equals(), and hashCode().
}
```

```java
import java.util.UUID;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("audit_events_by_tenant_day")
public class AuditEvent {

    @PrimaryKey
    private AuditEventKey key;

    @Column("event_id")
    private UUID eventId;

    @Column("actor_id")
    private String actorId;

    @Column("event_type")
    private String eventType;

    @Column("payload")
    private String payload;

    public AuditEvent() {}

    // Complete constructors and getters/setters.
}
```

`AuditEventKey` is the entity ID in the Q1 table, combining tenant, day, and event time; it **differs from** the business `eventId`. The illustrative code focuses on mapping, so add the noted methods before using it in an application. Key `equals()` and `hashCode()` must compare by value.

Only now declare a repository whose queries align with the partition key:

```java
import java.time.LocalDate;
import java.util.List;
import java.util.UUID;
import org.springframework.data.cassandra.repository.CassandraRepository;
import org.springframework.data.cassandra.repository.Query;

public interface AuditEventByTenantDayRepository
        extends CassandraRepository<AuditEvent, AuditEventKey> {

    @Query("SELECT * FROM audit_events_by_tenant_day " +
           "WHERE tenant_id = ?0 AND event_day = ?1 LIMIT 50")
    List<AuditEvent> findLatest(String tenantId, LocalDate eventDay);

    @Query("SELECT * FROM audit_events_by_tenant_day " +
           "WHERE tenant_id = ?0 AND event_day = ?1 " +
           "AND event_time < ?2 LIMIT 50")
    List<AuditEvent> findBefore(
            String tenantId, LocalDate eventDay, UUID beforeEventTime);
}
```

The benefit is that signatures `findLatest` and `findBefore` express **the exact Q1 contract**, reducing the chance a caller accidentally omits the partition key. Still, the service layer must authenticate `tenantId`, validate inputs/cursors, enforce authorization, and convert dates under the agreed rule.

For Q2 and Q3, create entities and repositories matching their dedicated tables, or use `CassandraTemplate` for controlled dynamic queries. When low-level CQL or statement options are required, use `CqlTemplate` or `CqlSession`. **Switching APIs does not make a query missing its partition key efficient.**

### What can a repository hide?

- `findById(...)` looks up efficiently only by **the primary key of the table the entity represents**; it does not understand business `eventId` in the Q1 table on its own.
- `findAll()` on large datasets can trigger wide scans; it is not a suitable default endpoint for browsing full history.
- A derived query such as `findByActorId(...)` still obeys CQL rules. If the schema does not support it, renaming the method or adding `@Query` will not cure the design flaw.
- Repositories and templates handle mapping/data access; they do not replace decisions about consistency, TTL, idempotency, or cluster resource bounds.

## 9. Checklist before accepting a new repository

Before creating or reviewing a repository, use this checklist:

1. **Clear use-case name:** each method ties to a specific business requirement with an expected frequency.
2. **Unambiguous inputs:** distinguishes required filters, optional filters, and tenant authorization checks.
3. **Access pattern stated:** knows which table the query hits, via which partition key, and whether it touches one or multiple partitions.
4. **CQL verified:** clustering conditions, `ORDER BY`, `LIMIT`, and in-/out-of-Cassandra sorting expectations are valid.
5. **Resource limits defined:** specifies page size, max results, peak traffic, hot partitions, and retention policy.
6. **Next-page model defined:** clustering-key cursor or paging state; never defaults to offset and total row counts.
7. **Read-table write synchronization planned:** specifies idempotency, retries, TTL, schema evolution, and acceptable consistency level.
8. **Measured on representative data:** validates p95/p99, driver queries, partition sizes, round trips, and timeout errors before declaring SLA compliance.

Whenever an item lacks an answer, return to query or table design before adding methods to a repository.

## 10. Self-practice

**Scenario A:** The UI lets users view all tenant events over 7 days, sorted newest first. Can the Q1 table serve this with one simple CQL statement?

**Hint:** Q1 partitions by individual day. The application must query the relevant days and merge results chronologically, or design another read path if load/frequency demands it. Clustering order only guarantees ordering inside a single partition.

**Scenario B:** Product adds an optional `eventType` filter on the Q1 screen. Should you immediately add `findByTenantIdAndEventDayAndEventType`?

**Hint:** First capture frequency, selectivity, and data bounds. Under the current schema, `event_type` is not a key component serving that filter. You may need a table serving a new query path or an appropriate index feature after evaluation, rather than just adding a method name.

**Scenario C:** An endpoint uses `count()` to display the cluster-wide total event count. Since it returns only a single number, is it fast?

**Hint:** Result payload size says nothing about how many rows Cassandra must read to compute the total. Evaluate scan cost and consider a dedicated statistics/aggregation model.

## Conclusion

In Spring Data Cassandra, **a repository is the outcome of a validated query design**, not the starting point to discover a schema later. Before writing `CassandraRepository`, lock down business queries, required filters, partition keys, clustering order, data bounds, pagination, load, consistency, and write paths. From those constraints, design tables matching access patterns, verify the CQL, and only at the end create entity mappings and repository methods.
