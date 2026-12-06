# Spring Data Cassandra with Table Mapping, Composite Keys, and Repositories

A Java API needs to fetch course event history by **organization** and **date**, sorted newest first. With MongoDB, you might start with a document and filters; with Redis, typically from a key naming scheme. With **Apache Cassandra**, the first question must be: **which partition key will requests query by, and how should rows be ordered inside each partition?**

Spring Data Cassandra helps map Java classes to CQL tables, create repositories, and standardize part of read/write operations. However, annotations do not fix a poorly designed table: a repository method declared validly in Java can still generate CQL rejected by Cassandra or trigger overly broad scans.

This lesson belongs to the **Java and Cassandra** chapter of the `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS` module. While the curriculum covers how Java applications access NoSQL document, key-value, wide-column, and graph stores using MongoDB, Redis, Cassandra, and Neo4j, the focus here is **Spring Data Cassandra, table mapping, single/composite keys, and repositories**. It also connects to indexing, consistency, transactions, scaling, TTL, and error handling when building an operable persistence layer.

After this lesson, you will be able to:

- Map CQL tables with **@Table**, regular columns with **@Column**, and single keys with **@PrimaryKey**.
- Model composite keys using **@PrimaryKeyClass**, **@PrimaryKeyColumn**, and **@PrimaryKey**, distinguishing partition keys from clustering columns.
- Build **CassandraRepository**, derived query methods from property names, and **@Query** aligned with valid access patterns.
- Understand differences among repository **save**, **insert**, conditional updates, and SQL-style transactions.
- Paginate with **Slice/CassandraPageRequest** and paging state instead of treating Cassandra as supporting arbitrary offsets.
- Decide when to use **CassandraTemplate/CassandraOperations** or **CqlSession + PreparedStatement** rather than cramming every query into a repository.
- Verify mapping, consistency, idempotency, TTL, tombstones, schema migrations, and tenant protection through integration tests.

## 1. The Right Mindset: Cassandra Tables Are Designed Around Queries

In Cassandra, **PRIMARY KEY** is not merely an uniqueness constraint. It also determines:

- **Partition key:** how data is grouped and distributed; queries must normally supply all required components of the partition key.
- **Clustering columns:** sort order and row identity within a partition; supports range queries within CQL design limits.
- **Row identity:** a row is uniquely identified by the full partition key plus clustering key.

Example event table:

~~~text
Organization A, date 2026-11-29
    10:05  event e-103   COURSE_PUBLISHED
    10:02  event e-102   LESSON_ADDED
    09:57  event e-101   COURSE_CREATED

Organization B, date 2026-11-29
    10:00  event e-201   COURSE_CREATED
~~~

The main API must return "events of **org A on 2026-11-29**, newest first". A suitable design uses **(org_id, day_bucket)** as a composite partition key, and **(occurred_at, event_id)** as clustering columns.

~~~mermaid
flowchart TB
    A["Request: orgId + date + pageSize"] --> B["Partition key: (org_id, day_bucket)"]
    B --> C["Partition org A / 2026-11-29"]
    C --> D["Clustering: occurred_at DESC, event_id ASC"]
    D --> E["Event row 1"]
    D --> F["Event row 2"]
    D --> G["Event row 3"]
    H["Events from other dates or orgs"] -.->|"Different partition"| B
~~~

### 1.1. Why Include `day_bucket`?

Using only **org_id** as the partition key lets a long-lived organization accumulate a massive partition. Splitting by **UTC day** bounds partition size and improves distribution, though keep in mind:

- A very high-traffic organization can still create oversized daily partitions; in that case consider hourly buckets or controlled sharding.
- Querying across 30 days is no longer a single `SELECT`; the app may need to read multiple partitions, cap day counts, and merge results.
- Buckets must be computed **consistently** from timestamps; two services using different timezones can write the same event into two different partitions.
- An API for "all events of a course" may need **its own query table keyed by `course_id`** rather than forcing Cassandra to filter across organization partitions.

In Cassandra, creating tables for multiple access patterns is **deliberate denormalization**. A Spring Data repository is not responsible for hiding the cost of an unmodeled access pattern.

## 2. Sample CQL Schema: Keyspace and Event Table

To keep the lesson self-contained, suppose we create keyspace **academy**. The single-node setup below is **for learning only**:

~~~sql
CREATE KEYSPACE IF NOT EXISTS academy
WITH replication = {
    'class': 'SimpleStrategy',
    'replication_factor': 1
};
~~~

For production, choose an appropriate replication strategy such as **NetworkTopologyStrategy** per datacenter and a replication factor meeting fault-tolerance targets. Never copy `RF=1` from a learning lab into a live cluster.

Event table:

~~~sql
CREATE TABLE IF NOT EXISTS academy.course_event_by_org_day (
    org_id uuid,
    day_bucket date,
    occurred_at timestamp,
    event_id uuid,
    course_id uuid,
    event_type text,
    payload text,
    PRIMARY KEY (
        (org_id, day_bucket),
        occurred_at,
        event_id
    )
) WITH CLUSTERING ORDER BY (
    occurred_at DESC,
    event_id ASC
);
~~~

Key components:

| CQL Column | Role | Example Java Type | Notes |
| --- | --- | --- | --- |
| **org_id** | Partition key part 1 | UUID | Tenant ID verified for authorization |
| **day_bucket** | Partition key part 2 | LocalDate | UTC date, a bucket rather than a full timestamp |
| **occurred_at** | Clustering column part 1 | Instant | Chronological order **DESC** within partition |
| **event_id** | Clustering column part 2 | UUID | Tie-breaker and unique identifier of an event |
| **course_id** | Regular column | UUID | Does not automatically become an arbitrary query key |
| **event_type** | Regular column | String | Event type |
| **payload** | Regular column | String | Text example; production needs size limits and schemas |

**Composite keys have two tiers:** **(org_id, day_bucket)** is a two-part partition key; **occurred_at, event_id** are clustering columns. "Composite key" does not mean all columns share the same role.

**Choose a tie-breaker:** two events can share the same **occurred_at**. Without **event_id**, a write at the same timestamp overwrites the previous row under upsert semantics; pagination also lacks deterministic ordering on tied timestamps.

### 2.1. CQL Operations Optimized for This Table

~~~sql
-- Retrieve latest events in one partition:
SELECT occurred_at, event_id, course_id, event_type
FROM academy.course_event_by_org_day
WHERE org_id = 11111111-1111-4111-8111-111111111111
  AND day_bucket = '2026-11-29'
LIMIT 50;
~~~

~~~sql
-- Retrieve a time range within the same partition:
SELECT *
FROM academy.course_event_by_org_day
WHERE org_id = 11111111-1111-4111-8111-111111111111
  AND day_bucket = '2026-11-29'
  AND occurred_at >= '2026-11-29T09:00:00Z';
~~~

These queries align tightly with the partition and clustering keys. They stand in contrast to writing **WHERE event_type = 'COURSE_CREATED'** across the whole table without a supporting index or table design.

## 3. Mapping Annotations in Spring Data Cassandra

Common annotations live under **org.springframework.data.cassandra.core.mapping**, unless noted otherwise:

| Annotation | Placed On | Meaning |
| --- | --- | --- |
| **@Table("...")** | Entity class | Maps class to CQL table |
| **@Column("...")** | Property/field | Specifies CQL column name, especially between Java camelCase and CQL snake_case |
| **@PrimaryKey("...")** | Single ID property or composite key property | Identifies the entity's key |
| **@PrimaryKeyClass** | Composite key class | Marks a class used as a composite key |
| **@PrimaryKeyColumn** | Fields of primary key | Specifies CQL name, **ordinal**, **PrimaryKeyType**, and optional **ordering** |
| **@CassandraType** | Property needing CQL type control | When default mapping does not match target CQL type |
| **@UserDefinedType** | Value class mapped to UDT | Used with CQL UDT structures where appropriate |
| **@Version** | Version field when supported by framework | Optimistic locking with Cassandra-specific semantics |

**@Table does not turn Cassandra into JPA.** Spring Data Cassandra provides no **EntityManager** with lazy relations, cascading SQL joins, object-graph dirty checking, or multi-table ACID transactions like an RDBMS. It maps objects to CQL schemas and provides query/CRUD helpers.

### 3.1. Simple Example with a Single Key

If an API primarily reads a course by a known globally unique ID:

~~~sql
CREATE TABLE IF NOT EXISTS academy.course_by_id (
    course_id uuid PRIMARY KEY,
    title text,
    status text
);
~~~

Java entity:

~~~java
import java.util.UUID;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("course_by_id")
public class CourseById {
    @PrimaryKey("course_id")
    private UUID id;

    @Column("title")
    private String title;

    @Column("status")
    private String status;

    public CourseById() {}

    public CourseById(UUID id, String title, String status) {
        this.id = id;
        this.title = title;
        this.status = status;
    }

    public UUID getId() { return id; }
    public void setId(UUID id) { this.id = id; }
    public String getTitle() { return title; }
    public void setTitle(String title) { this.title = title; }
    public String getStatus() { return status; }
    public void setStatus(String status) { this.status = status; }
}
~~~

For a single key, **@PrimaryKey("course_id")** suffices to map Java property **id** to column **course_id**. For **course_event_by_org_day**, however, the key has four components with distinct roles, requiring an explicit composite key model.

## 4. @PrimaryKeyClass and @PrimaryKeyColumn: Modeling Composite Keys

In Spring Data Cassandra, one way to express a **composite primary key** is a dedicated ID class annotated with **@PrimaryKeyClass** and field annotations.

### 4.1. Java Class `EventKey`

~~~java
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
    private static final long serialVersionUID = 1L;

    @PrimaryKeyColumn(
        name = "org_id", ordinal = 0,
        type = PrimaryKeyType.PARTITIONED
    )
    private UUID orgId;

    @PrimaryKeyColumn(
        name = "day_bucket", ordinal = 1,
        type = PrimaryKeyType.PARTITIONED
    )
    private LocalDate dayBucket;

    @PrimaryKeyColumn(
        name = "occurred_at", ordinal = 2,
        type = PrimaryKeyType.CLUSTERED,
        ordering = Ordering.DESCENDING
    )
    private Instant occurredAt;

    @PrimaryKeyColumn(
        name = "event_id", ordinal = 3,
        type = PrimaryKeyType.CLUSTERED,
        ordering = Ordering.ASCENDING
    )
    private UUID eventId;

    public EventKey() {}

    public EventKey(
            UUID orgId, LocalDate dayBucket,
            Instant occurredAt, UUID eventId) {
        this.orgId = Objects.requireNonNull(orgId);
        this.dayBucket = Objects.requireNonNull(dayBucket);
        this.occurredAt = Objects.requireNonNull(occurredAt);
        this.eventId = Objects.requireNonNull(eventId);
    }

    public UUID getOrgId() { return orgId; }
    public void setOrgId(UUID orgId) { this.orgId = orgId; }
    public LocalDate getDayBucket() { return dayBucket; }
    public void setDayBucket(LocalDate dayBucket) {
        this.dayBucket = dayBucket;
    }
    public Instant getOccurredAt() { return occurredAt; }
    public void setOccurredAt(Instant occurredAt) {
        this.occurredAt = occurredAt;
    }
    public UUID getEventId() { return eventId; }
    public void setEventId(UUID eventId) { this.eventId = eventId; }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof EventKey key)) return false;
        return Objects.equals(orgId, key.orgId)
            && Objects.equals(dayBucket, key.dayBucket)
            && Objects.equals(occurredAt, key.occurredAt)
            && Objects.equals(eventId, key.eventId);
    }

    @Override
    public int hashCode() {
        return Objects.hash(orgId, dayBucket, occurredAt, eventId);
    }
}
~~~

Points to note:

- **PrimaryKeyType.PARTITIONED** marks partition key components, whereas **CLUSTERED** marks clustering components.
- **ordinal** specifies the key component order in the mapping and must match the CQL `PRIMARY KEY` definition. It is not a record sequence number in results.
- **ordering = DESCENDING/ASCENDING** mirrors the defined clustering order; the annotation does not alter the CQL schema of an existing production table.
- **equals/hashCode** use all four key parts and **must not** depend on payload or event type. A Java composite ID needs consistent identity across save/lookup.
- Treat **EventKey** semantics as immutable once assigned to an entity; setters are included here for standard mapping conventions, yet applications must never mutate persisted key fields and call save expecting an in-place key UPDATE.
- If two services compute **dayBucket** differently, the same event lands in different partitions; annotations cannot fix that.

### 4.2. Entity Mapping a Composite-Key Table

~~~java
import java.util.UUID;

import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("course_event_by_org_day")
public class CourseEventEntity {
    @PrimaryKey
    private EventKey key;

    @Column("course_id")
    private UUID courseId;

    @Column("event_type")
    private String eventType;

    @Column("payload")
    private String payload;

    public CourseEventEntity() {}

    public CourseEventEntity(
            EventKey key, UUID courseId,
            String eventType, String payload) {
        this.key = key;
        this.courseId = courseId;
        this.eventType = eventType;
        this.payload = payload;
    }

    public EventKey getKey() { return key; }
    public void setKey(EventKey key) { this.key = key; }

    public UUID getCourseId() { return courseId; }
    public void setCourseId(UUID courseId) {
        this.courseId = courseId;
    }

    public String getEventType() { return eventType; }
    public void setEventType(String eventType) {
        this.eventType = eventType;
    }

    public String getPayload() { return payload; }
    public void setPayload(String payload) {
        this.payload = payload;
    }
}
~~~

**EventKey** is a single Java property, yet it maps to **four CQL columns**, not a single column named **key** containing JSON. This is the crucial distinction between an embedded composite key and an ordinary value object.

### 4.3. Why Not Use JPA-Style `@Id`?

JPA typically uses **@EmbeddedId** or **@IdClass** from **jakarta.persistence**. Spring Data Cassandra uses annotations from its own namespace. Mixing JPA annotations into Cassandra entities expecting `CassandraRepository` to interpret them can lead to broken mappings.

A project using both Spring Data JPA and Spring Data Cassandra should separate entities or verify repository scan configuration so repositories do not bind to the wrong datastore.

## 5. Comparing Single Key, Composite Key, and Composite Partition Key

| Design | Example CQL | When Appropriate | Notes |
| --- | --- | --- | --- |
| Single key | `PRIMARY KEY (id)` | Lookup by ID | Poor fit for tenant/time queries without another table |
| Partition + clustering | `PRIMARY KEY (tenant_id, event_id)` | Listing events per tenant | Partition risks growing unboundedly |
| Composite partition key | `PRIMARY KEY ((tenant_id, day_bucket), occurred_at, event_id)` | Listing events by tenant and day | Queries must supply both tenant and bucket |
| Partition key `(course_id, bucket)` | `PRIMARY KEY ((course_id, bucket), event_time)` | Course timeline by period | Does not directly serve org-wide timelines |

**Do not choose a composite key merely because an object has many fields.** Choose it because requests read by that group and ordering. Query-driven modeling decides how many tables/projections must be maintained.

### CQL Does Not Automatically Index Every Entity Field

For example, a developer writes **findByEventType("COURSE_CREATED")** expecting Spring Data to scan/index the cluster efficiently. In our sample table, **event_type** is a regular column outside the primary key. That query is not equivalent to **findByKeyOrgIdAndKeyDayBucket(...)**. Cassandra offers supported index types depending on version (including options like SAI in some deployments), yet those require dedicated evaluation rather than assuming a Java method creates an index.

## 6. CassandraRepository: Entity-Keyed CRUD

Repositories are typically declared as:

~~~java
import java.util.UUID;
import org.springframework.data.cassandra.repository.CassandraRepository;

public interface CourseByIdRepository
        extends CassandraRepository<CourseById, UUID> {
}
~~~

For an entity with a composite key:

~~~java
import org.springframework.data.cassandra.repository.CassandraRepository;

public interface CourseEventRepository
        extends CassandraRepository<CourseEventEntity, EventKey> {
}
~~~

The two generic parameters are the **entity type** and **Java ID type**. For a composite-key table, the Java ID is **EventKey**, not just **UUID eventId**.

~~~java
import java.time.Instant;
import java.time.LocalDate;
import java.util.UUID;
import java.util.Optional;

EventKey key = new EventKey(
    orgId,
    LocalDate.of(2026, 11, 29),
    Instant.parse("2026-11-29T10:05:00Z"),
    eventId
);

Optional<CourseEventEntity> event =
    courseEventRepository.findById(key);
~~~

This fragment assumes a service with **orgId**, **eventId**, and an injected repository. If a caller knows only `eventId` without `orgId`, `dayBucket`, or `occurredAt`, **findById** on this table cannot look it up from a partial key. Supply the full key or maintain a separate lookup/mapping table per access pattern.

**CassandraRepository is not an SQL transaction manager.** Methods like **save**, **insert**, and **delete** follow CQL semantics. Never assume multiple objects and repository calls in Java form a rollbackable transaction.

## 7. Repository Query Methods Must Follow the Primary Key

Spring Data can derive queries from method names. With a composite key stored in property **key**, nested property paths can be used in derived queries:

~~~java
import java.time.LocalDate;
import java.util.List;
import java.util.UUID;

import org.springframework.data.cassandra.repository.CassandraRepository;

public interface CourseEventQueryRepository
        extends CassandraRepository<CourseEventEntity, EventKey> {

    List<CourseEventEntity> findByKeyOrgIdAndKeyDayBucket(
        UUID orgId, LocalDate dayBucket);
}
~~~

Semantically, the method name resolves to **key.orgId** and **key.dayBucket**, the two **partition key** components. Spring Data uses mapping metadata to emit CQL column names **org_id** and **day_bucket**.

**Point to verify in integration tests:** the specific derived method must be supported by your Spring Data Cassandra version, emit a query hitting the partition key, and bound results properly. When queries grow complex or nested property paths become unclear, use explicit **@Query**.

### 7.1. `@Query` When You Want Exact CQL Visibility

~~~java
import java.time.Instant;
import java.time.LocalDate;
import java.util.List;
import java.util.UUID;

import org.springframework.data.cassandra.repository.CassandraRepository;
import org.springframework.data.cassandra.repository.Query;
import org.springframework.data.repository.query.Param;

public interface CourseEventSearchRepository
        extends CassandraRepository<CourseEventEntity, EventKey> {

    @Query("""
        SELECT * FROM course_event_by_org_day
        WHERE org_id = :orgId
          AND day_bucket = :dayBucket
          AND occurred_at >= :fromTime
        """)
    List<CourseEventEntity> findRecentInDay(
        @Param("orgId") UUID orgId,
        @Param("dayBucket") LocalDate dayBucket,
        @Param("fromTime") Instant fromTime
    );
}
~~~

This `@Query` specifies both partition key predicates and a leading clustering column condition; it does **not** filter freely on regular columns. Production queries still require **LIMIT/pageSize, deadlines, and result-size bounds**. A method returning **List** can materialize excessive rows on the heap if unbounded.

### 7.2. A Valid Derived Query Does Not Mean a Cheap Query

Even with the full partition key supplied, a partition holding a million rows causes **findByKeyOrgIdAndKeyDayBucket(...)** to return massive data. Beyond choosing the right key, bound:

- Rows returned per call.
- Payload sizes and selected columns.
- Partition sizes per bucket/tenant.
- Partitions read when an API spans a time window.
- Concurrent requests and driver timeouts.

Never call **repository.findAll()** to serve an API and filter by tenant in Java. That breaks the access pattern and risks reading another organization's data.

## 8. Spring Data Cassandra Pagination: Slice and Paging State

In relational databases, many APIs use **OFFSET** to jump to page N. Cassandra is optimized for sequential access via **paging state**, not skipping to arbitrary positions past a large OFFSET. Spring Data Cassandra offers abstractions such as **CassandraPageRequest** to carry paging state.

Concept:

~~~text
HTTP page 1 -> SELECT by partition key -> 50 rows + paging state
HTTP page 2 -> same query + paging state -> next 50 rows
HTTP page 3 -> same query + paging state -> ...
~~~

Repository:

~~~java
import java.time.LocalDate;
import java.util.UUID;

import org.springframework.data.cassandra.repository.CassandraRepository;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Slice;

public interface PagedCourseEventRepository
        extends CassandraRepository<CourseEventEntity, EventKey> {

    Slice<CourseEventEntity> findByKeyOrgIdAndKeyDayBucket(
        UUID orgId, LocalDate dayBucket, Pageable pageable);
}
~~~

Using a paging request:

~~~java
import java.time.LocalDate;
import java.util.UUID;

import org.springframework.data.cassandra.core.query.CassandraPageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Slice;

public final class EventPageService {
    private final PagedCourseEventRepository repository;

    public EventPageService(PagedCourseEventRepository repository) {
        this.repository = repository;
    }

    public Slice<CourseEventEntity> firstPage(
            UUID orgId, LocalDate dayBucket) {
        Pageable pageable = CassandraPageRequest.first(50);
        return repository.findByKeyOrgIdAndKeyDayBucket(
            orgId, dayBucket, pageable);
    }
}
~~~

This snippet illustrates **the first page**. Within the same application, read subsequent pages using **Slice.nextPageable()** or the pagination state returned by your Spring Data Cassandra version's API, checking **hasNext()**. Never construct "page 20" by incrementing an offset like SQL when the driver does not support those semantics.

| Concept | Meaning | Pitfall |
| --- | --- | --- |
| **CassandraPageRequest.first(50)** | Starts page 1 with page size 50 | Not a cap on total rows across the whole result set |
| **Slice** | Holds page content and whether a next page exists | Does not provide total rows or total pages like `Page` by default |
| **Paging state** | Resumption marker for the query per engine/driver | Not a business ID; not guaranteed stable across all schema/version changes |
| **LIMIT 50** | Total row limit of a CQL query | Different from fetch/page size 50 |
| **Keyset continuation** | Resumes after the last clustering key seen | Fits APIs needing stable business continuation tokens |

### 8.1. An HTTP Pagination Token Is Not Access Authorization

Never accept a client-supplied paging state and skip validating `tenantId` or filters. Bind tokens to **orgId**, **dayBucket**, `pageSize`, and query/schema shape; prevent tampering via signatures or server-side storage where appropriate.

If a token cannot be verified or expires, return a pagination error or restart from page 1 per contract. Never assume a paging state from day A can be applied to day B.

**Paging state does not create an immutable snapshot** when writers insert or delete concurrently. If an important job must read every event exactly once, use checkpoints/idempotency or queries with stable watermarks.

## 9. When to Use `CassandraTemplate`/`CassandraOperations`?

Repositories suit CRUD and common entity queries. When you need finer control over queries, inserts, updates, or options while keeping mapping metadata without bloating repository interfaces, use **CassandraOperations**/**CassandraTemplate**.

Example reading by composite key:

~~~java
import java.util.Optional;

import org.springframework.data.cassandra.core.CassandraOperations;

public final class EventLookupAdapter {
    private final CassandraOperations operations;

    public EventLookupAdapter(CassandraOperations operations) {
        this.operations = operations;
    }

    public Optional<CourseEventEntity> find(EventKey key) {
        return Optional.ofNullable(
            operations.selectOneById(key, CourseEventEntity.class));
    }
}
~~~

**CassandraOperations** is a Spring Data abstraction, distinct from native driver `CqlSession`. Its advantage is understanding **@Table/@Column/@PrimaryKey** mappings. However, **it cannot make a query lacking a partition key cheap**.

### Distinguishing Three API Levels

| Level | Example | Best Fit |
| --- | --- | --- |
| **CassandraRepository** | `findById`, `save`, derived methods | Common CRUD/lookups per entity |
| **CassandraOperations/Template** | `selectOneById`, `Query`, `InsertOptions` | Controlled queries/options using Spring Data mapping |
| **CqlSession + PreparedStatement** | Explicit CQL, binding, consistency, LWT, TTL | Fine-grained CQL/driver features or conditional operations |

Not every project needs all three levels. Pick APIs with clear boundaries; if a custom `CqlSession` handles a special write path, repositories can still serve basic reads.

## 10. Native `CqlSession`: `PreparedStatement` for Special Operations

Spring Data Cassandra sits atop the driver. For CQL statements needing fine control, inject **CqlSession** (Apache Cassandra Java Driver 4.x), prepare statements, and reuse them:

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;

import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneOffset;
import java.util.UUID;

public final class NativeEventWriter {
    private final CqlSession session;
    private final PreparedStatement insert;

    public NativeEventWriter(CqlSession session) {
        this.session = session;
        this.insert = session.prepare("""
            INSERT INTO academy.course_event_by_org_day (
                org_id, day_bucket, occurred_at, event_id,
                course_id, event_type, payload
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            IF NOT EXISTS
            """);
    }

    public boolean createOnce(
            UUID orgId, UUID eventId, UUID courseId,
            Instant occurredAt, String eventType, String payload) {

        LocalDate bucket =
            LocalDate.ofInstant(occurredAt, ZoneOffset.UTC);

        ResultSet result = session.execute(insert.bind(
            orgId, bucket, occurredAt, eventId,
            courseId, eventType, payload
        ));
        return result.wasApplied();
    }
}
~~~

**IF NOT EXISTS** uses **lightweight transactions (LWT)** to arbitrate by row key, carrying higher cost than normal writes. Getting **wasApplied() = false** does not mean a connection error; it is a **conditional outcome**. At high throughput, benchmark LWTs, pick the right uniqueness scope, and evaluate whether every event genuinely requires "create if absent".

**Critical for idempotency:** so retries hit the exact same row, callers must keep **orgId, eventId, occurredAt, and dayBucket** unchanged. If a retry recomputes **Instant.now()** and produces a new timestamp, the same `eventId` lands in a different composite key. LWT on the new row will not catch business duplicates across two different keys.

If `eventId` must be unique **system-wide**, uniqueness on `(orgId, dayBucket, occurredAt, eventId)` **is not enough** to prove `eventId` does not collide in another partition. Design separate deduplication by ID/`operationId` at the appropriate source.

### 10.1. When You Need TTL via CQL

~~~sql
INSERT INTO academy.course_event_by_org_day (
    org_id, day_bucket, occurred_at, event_id,
    event_type, payload
) VALUES (?, ?, ?, ?, ?, ?)
USING TTL ?;
~~~

Prepare this query with `CqlSession` and bind TTL in whole seconds. Understand:

- Cassandra TTL attaches to written values/cells, unlike Redis `EXPIRE` on an entire key.
- A row can hold cells with different lifetimes if some columns are updated later.
- Expired TTL data generates tombstones, raising compaction/read overhead.
- Never apply TTLs to events subject to audit retention without checking retention policy.

Do not assume Spring Data repository **save** applies your desired TTL unless the adapter configures explicit write options/mechanisms.

## 11. `save` Does Not Mean SQL `UPDATE` with Lost-Update Protection

A common pitfall when moving from Spring Data JPA to Cassandra:

~~~java
CourseEventEntity entity = repository.findById(key)
    .orElseThrow();
entity.setPayload("new-value");
repository.save(entity);
~~~

This works when writes never contend; however, understand:

1. **Cassandra INSERT/UPDATE typically has upsert semantics**: writing by key can create a missing row or overwrite an existing one.
2. **save** does not automatically protect optimistic concurrency between two services that read the same old version.
3. Mutations across multiple tables/partitions are not wrapped in an SQL-style rollback transaction.
4. Write order and conflicts resolve by Cassandra timestamp/consistency semantics; do not assume the later-arriving response always holds the "most correct" business value.
5. **Null fields**, TTLs, and partial updates follow driver/converter/config rules, not JPA dirty-checking assumptions.

For an entity updating only **payload**, consider a **field-targeted UPDATE** with suitable version/LWT conditions rather than rewriting the whole object from stale state. If events are meant to be immutable appends, avoid mutating payloads post-creation; emit a new event or update a dedicated projection table.

### 11.1. `@Version` and Optimistic Locking

Spring Data offers **@Version** on some write paths for optimistic locking on Cassandra, backed by conditional operations with engine-specific semantics and cost. Conceptual model:

~~~java
import java.util.UUID;
import org.springframework.data.annotation.Version;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("projection_by_id")
public class ProjectionEntity {
    @PrimaryKey
    private UUID id;

    private String state;

    @Version
    private Long version;

    // Constructors, getters/setters per project mapping rules.
}
~~~

To use this in practice, **the CQL table must have the matching version column**, and every writer must honor the conditional mechanism. If another service runs native `UPDATE`s bypassing version, optimistic locking in the repository no longer fully protects state.

Never equate **@Version** with a workflow-wide distributed transaction or cross-store transactions spanning Cassandra, Redis, and MongoDB. Integrate and test versioning against your **exact Spring Data Cassandra and driver versions**.

## 12. Multi-Tenancy: Keys and Queries Are a Data Boundary

In the sample table, **org_id** is part of the partition key, which helps scope data cleanly:

~~~text
Authenticated HTTP
  -> Authorization checks access to orgId
  -> EventPageService(orgId, dayBucket)
  -> repository query includes org_id and day_bucket
  -> Cassandra hits the exact organization/date partition
~~~

**However, prefixes/keys do not automatically enforce authorization.** If an API lets callers pass any arbitrary `orgId` without membership checks, the repository queries that `orgId`, and Cassandra cannot deduce the HTTP user's permissions.

A safe read path looks like:

~~~java
public final class CourseEventService {
    private final PagedCourseEventRepository repository;
    private final OrganizationAuthorization authorization;

    public CourseEventService(
            PagedCourseEventRepository repository,
            OrganizationAuthorization authorization) {
        this.repository = repository;
        this.authorization = authorization;
    }

    public org.springframework.data.domain.Slice<CourseEventEntity>
            firstPage(
                String principalId, java.util.UUID orgId,
                java.time.LocalDate dayBucket) {

        authorization.requireAccess(principalId, orgId);
        return repository.findByKeyOrgIdAndKeyDayBucket(
            orgId, dayBucket,
            org.springframework.data.cassandra.core.query
                .CassandraPageRequest.first(50)
        );
    }
}
~~~

**OrganizationAuthorization** is a domain abstraction to implement and test separately, not a built-in Spring Data class. Beyond permissions, validate **dayBucket** within allowed date bounds, cap `pageSize`, and avoid logging sensitive payloads.

### Is Partition Separation Enough for Physical Isolation?

No. Different orgs get distinct partition keys yet can still reside on the same nodes/disks and share cluster resources. Where regulatory isolation or noisy-neighbor protection is required, plan dedicated authorization, separate keyspaces/clusters, quotas, or load limits; partition keys are not security sandboxes.

## 13. Consistency, Replication, and Timeouts in Repositories

Outcomes of **repository.save** or **findById** also depend on **consistency level**, replica counts, timeouts, and cluster health. A valid query does not guarantee seeing the latest write in every topology.

| Goal | Decision Needed |
| --- | --- |
| Read-your-writes | Read/write consistency and same-datacenter alignment per requirements |
| Fault tolerance | Replication factor, live node counts, failure domains |
| Write confirmation | Write consistency and driver write path |
| Read latency | Replica availability, page size, partition size, networking |
| Timeouts | Per-request timeout, overall API/job deadline, and retry policy |
| Unknown write outcomes | Idempotency/reconciliation when client loses the response |

For instance, weak read consistency can observe stale data from a lagging replica; raising consistency adds cost and still requires handling concurrent writes. Never casually drop consistency on `Unavailable` just to return 200 if doing so violates the business contract.

**PreparedStatement** and the driver support per-request execution profiles, consistency, and timeouts. Coordinate those parameters with repositories/templates so a native write path never silently uses incompatible semantics from a Spring Data read path.

## 14. Errors and Retries: Distinguishing Safe Reads from Unknown Writes

A Java service may encounter:

| Outcome / Error | Handling Semantics |
| --- | --- |
| **No node available / All nodes failed** | Dependency unavailable; check connectivity/topology, bounded retry where suitable |
| **Read timeout** | Query missed deadline; safe to re-read if consistency permits |
| **Write timeout** | Some replicas or coordinator may have applied mutation; never assume unapplied |
| **Unavailable** | Insufficient replicas for requested CL; immediate tight retries are usually futile |
| **Query validation / invalid CQL** | Schema/query/typing error; retries cannot fix it |
| **Mapping/codec failure** | Java type mismatches CQL column; fix code/schema/data |
| **LWT `wasApplied=false`** | Condition unmet; a business outcome to handle |
| **Timeout after list append / counter** | Never blindly retry because operation may apply twice |

For event creation:

- Set **eventId and occurredAt once** before all attempts; never regenerate on retries.
- If exactly-once by `operationId` is required, define true uniqueness scope and deduplication store (not necessarily the timeline table).
- Propagate overall deadlines; inspect Cassandra Java Driver built-in retry behavior to avoid multi-layer retry amplification.
- Use capped exponential backoff with jitter for classified transient errors; never retry mapping/invalid-query errors.
- Monitor real attempt counts in both driver and application to prevent retry storms during overload.

**A CQL statement that is value-idempotent is not always effect-idempotent.** Rewriting the same content with a fresh TTL, fresh timestamp, or external event emission can shift deadlines and business outcomes.

## 15. Collections, UDTs, and Java Types in Entities

Beyond scalar text/uuid/timestamp columns, Cassandra supports **set**, **list**, **map**, and **UDT**. Spring Data Cassandra maps them via its mapping context and corresponding codecs/annotations.

Example:

~~~sql
CREATE TYPE IF NOT EXISTS academy.contact_info (
    contact_name text,
    contact_email text
);

CREATE TABLE IF NOT EXISTS academy.course_metadata_by_id (
    course_id uuid PRIMARY KEY,
    tags set<text>,
    lesson_order list<text>,
    preferences map<text, text>,
    contact frozen<contact_info>
);
~~~

Java entity with collections:

~~~java
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;

import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("course_metadata_by_id")
public class CourseMetadataEntity {
    @PrimaryKey("course_id")
    private UUID courseId;

    @Column("tags")
    private Set<String> tags;

    @Column("lesson_order")
    private List<String> lessonOrder;

    @Column("preferences")
    private Map<String, String> preferences;

    // Constructors/getters/setters per mapping rules.
}
~~~

For **contact `frozen<contact_info>`**, use a mapped **@UserDefinedType** Java class or a converter/driver **UdtValue** in the adapter. Never assume every Java record binds automatically to a UDT without metadata.

Notes:

- **set** has no business ordering; **list** is ordered and allows duplicates; **map** enforces key/value types.
- Collections must be **size-bounded**; never store millions of child items simply because Java has `List`.
- **frozen** restricts partial updates of individual fields rather than acting as a domain immutability constraint.
- Cassandra TTL attaches per cell/mutation, unlike Redis key-level TTL.
- Replacing whole collections can cause write amplification/tombstones; monitor concurrency and compaction.

## 16. Schema Migration: Annotations Do Not Alter Running Tables

During development, a team renames Java property **eventType** to **type** and deletes **@Column("event_type")**. If default mapping derives a different column name, the repository will query/write a column missing from the CQL schema or fail to read legacy rows.

**Changing an annotation does not run `ALTER TABLE`.** Production CQL schemas need versioned, controlled migrations:

1. **Audit current schema:** keyspace, tables, partition/clustering columns, types, indexes, and partition sizes.
2. **Lock new contract:** fixed CQL names, types, nullability, TTLs, queries, and service compatibility.
3. **Deploy compatible schema first:** add new columns/tables, create indexes only if genuinely required, and verify cluster schema agreement.
4. **Roll out new readers/writers carefully:** avoid two versions reading/writing incompatible types on the same column.
5. **Backfill if required:** old rows do not automatically populate new columns; run partition/page-based backfills with checkpoints and throttling.
6. **Reconcile and monitor:** scoped row counts, codec errors, latency, tombstones, missing fields, and data consistency.
7. **End compatibility:** drop legacy paths only after zero consumers remain and rollback/retention plans are verified.

**Changing PRIMARY KEY components** generally cannot be done with a simple `ALTER TABLE` like a regular column. Changing partition/clustering keys usually requires **a new table**, data migration, and controlled cutover of readers/writers.

In Cassandra, switching event buckets from daily to hourly also changes **identity and query topology**. Never edit only `EventKey` annotations expecting old events to move automatically into new partitions.

### 16.1. Should Schema Auto-Create Be Enabled in Applications?

In demos, frameworks can auto-create tables/schemas from mappings when configured. In production, however:

- CQL migrations must be reviewed, rollback-capable, and permission-controlled.
- Types and partition orderings must remain compatible with live data.
- Auto-create cannot replace replication design, clustering order, and indexing analysis.
- Never execute DDL inside HTTP requests or treat Java annotations as the sole source of truth for schema.

## 17. Comparing Spring Data Cassandra with Other NoSQL Adapters

| Criterion | Spring Data Cassandra | Spring Data MongoDB | Spring Data Redis | Neo4j Java Driver / Spring Data Neo4j |
| --- | --- | --- | --- | --- |
| Primary unit | Row in CQL partition | Document in collection | Key/Hash/String | Node/relationship |
| ID | Partition + clustering key | Document `_id` | App-chosen Redis key | Node key/property or graph identity |
| Mapping | `@Table`, `@PrimaryKeyColumn`, `@Column` | `@Document`, `@Id`, `@Field` | Serializer/hash mapping | Node/relationship mapping or Cypher |
| Query | Must fit CQL keys/access patterns | More flexible filters/indexes | Primarily by key; manual indexes if needed | Graph traversals/Cypher |
| Pagination | Paging state/`Slice`, no arbitrary offsets | Cursor/keyset/bounded skip | `SCAN` or sorted sets/app logic | `SKIP`/`LIMIT` or keyset per query |
| Multi-record writes | Cassandra `BATCH`/LWT with narrow scope | Transactions per topology/driver | `MULTI`/`EXEC`/scripts with limits | Graph transactions |

This table highlights **distinct access strategies**; no shared repository abstraction provides identical guarantees across stores. In polyglot systems, separate domain policies (tenant, IDs, idempotency, deadlines) from datastore-specific adapters.

## 18. Testing Mappings and Repositories Against Real Cassandra

Unit tests mocking repositories only check which methods a service called; they do not verify generated CQL, composite key mapping, or whether real tables match annotation clustering orders.

Integration tests should run against **Cassandra matching your Spring Data/Driver versions**, e.g., using Testcontainers:

| Scenario | What to Verify |
| --- | --- |
| Create CQL table and entity | `@Table` points to exact table; Java fields map to exact CQL columns |
| `EventKey` with all four components | **`findById(key)`** finds exact row without mixing org/date |
| Same `event_id` in two partitions | Understand composite-key uniqueness scope |
| Same timestamp, two `event_id`s | No row overwrite; deterministic clustering order |
| Derived repository query | Generates CQL using `org_id` and `day_bucket` without `ALLOW FILTERING` |
| `@Query` with time range | Clustering range supported by schema |
| `Slice`/`pageSize=50` | Next page neither duplicates nor skips on static data |
| Query with a very large partition | Heap, latency, paging, and cluster load remain bounded |
| `save` on nonexistent key | Understand upsert/insert semantics; not UPDATE-only |
| `IF NOT EXISTS` | **`wasApplied`** false on existing row without infinite retries |
| Write timeout after mutation | Does not generate new `eventId`/timestamp on retry |
| `@Version` where applied | Detects stale writes on supported write paths |
| Timestamp/`LocalDate` | Day bucket computed in UTC without timezone drift |
| Collections/UDT | Sets/lists/maps and UDTs round-trip via codecs, handling nulls/frozen |
| Short TTL | Values expire; never assume physical bytes immediately reclaimed |
| Two tenants sharing `courseId`/`eventId` | API still enforces authorization and prevents cross-tenant reads |
| Mixed-version schema | Old/new readers do not break mapping during rollout |

### 18.1. Unit Testing Day Buckets Independent of Host Timezone

~~~java
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneOffset;

import static org.junit.jupiter.api.Assertions.assertEquals;

Instant time = Instant.parse("2026-11-29T23:45:00Z");
LocalDate bucket = LocalDate.ofInstant(time, ZoneOffset.UTC);

assertEquals(LocalDate.of(2026, 11, 29), bucket);
~~~

If one service runs in `Asia/Ho_Chi_Minh`, that timestamp falls on **2026-11-30** in local time. The same event must never change partitions simply because an instance runs in a different region. Enforce the UTC contract uniformly.

### 18.2. Spring Data Integration Test Skeleton

~~~java
import java.time.Instant;
import java.time.LocalDate;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.data.cassandra.DataCassandraTest;

import static org.junit.jupiter.api.Assertions.*;

@DataCassandraTest
class CourseEventRepositoryTest {
    @Autowired CourseEventRepository repository;

    @Test
    void canFindEntityByCompositeKey() {
        UUID orgId = UUID.randomUUID();
        UUID eventId = UUID.randomUUID();
        Instant occurredAt =
            Instant.parse("2026-11-29T10:05:00Z");

        EventKey key = new EventKey(
            orgId,
            LocalDate.ofInstant(occurredAt, java.time.ZoneOffset.UTC),
            occurredAt,
            eventId
        );
        CourseEventEntity entity = new CourseEventEntity(
            key, UUID.randomUUID(), "COURSE_CREATED", "{}"
        );

        repository.save(entity);

        CourseEventEntity read = repository.findById(key)
            .orElseThrow();
        assertEquals(key, read.getKey());
        assertEquals("COURSE_CREATED", read.getEventType());
    }
}
~~~

**`@DataCassandraTest` does not automatically start Cassandra in every environment.** Supply a test cluster/keyspace/schema, e.g., via Testcontainers and matching configuration. Randomizing `orgId`/`eventId` isolates tests; cleanup and test timeouts are still needed. This verifies mapping/CRUD against real Cassandra, not full production consistency/replication.

### 18.3. Query/Paging Tests Need Multi-Row Datasets

To test `Slice`, seed more than 50 events in **the same partition** with distinct timestamps and unique `event_id`s; read pages 1 and 2, and assert:

1. Each page contains at most `pageSize` items.
2. When `hasNext()` is true, `nextPageable()` carries continuation state for the next page.
3. No keys repeat across pages when test data is static.
4. Keys follow the CQL clustering order.
5. Switching `orgId`/`dayBucket` never mixes data.
6. Under concurrent writes, tests explicitly reflect paging-state snapshot limits rather than claiming exactly-once without checkpoints.

## 19. Common Mistakes

**"@Table creates a JPA-style table with automatic joins."** No. Cassandra does not auto-join tables from Java relations; design tables around queries.

**"A composite key means concatenating four columns into one String with `@PrimaryKey`."** Not necessary. Spring Data Cassandra has **@PrimaryKeyClass/@PrimaryKeyColumn** to model partition and clustering semantics accurately.

**"Having `org_id` in the table means Cassandra isolates tenant permissions."** Wrong. The application must enforce authorization instead of trusting arbitrary HTTP `orgId` values.

**"Any repository method can query by any field."** Wrong. CQL is constrained by partition/clustering keys and supported indexes; repositories do not invent access paths.

**"`CassandraPageRequest.first(50)` means the query returns at most 50 events total."** Wrong. Page size controls pagination chunks; total matches can be much larger.

**"Spring Data `save` works like JPA `save` with dirty checking and rollback."** Wrong. Evaluate upsert semantics, concurrency, TTLs, and Cassandra write rules.

**"Adding `@Version` is enough for all writers."** Wrong. Native write paths bypassing version break optimistic-locking assumptions.

**"LWT `IF NOT EXISTS` makes `eventId` unique cluster-wide across different partitions."** Wrong. Conditions apply to that row key; cluster-wide uniqueness needs its own design.

**"Editing `@PrimaryKeyColumn` automatically re-partitions existing tables."** Wrong. Changing primary keys usually demands a new table and migration.

**"A write timeout means Cassandra definitely did not write."** Wrong. Clients cannot know how far replicas applied the mutation.

**"CQL `BATCH` turns multiple operations into an SQL transaction."** Wrong. `BATCH` has narrow semantics and provides no general multi-partition isolation.

## 20. Case-Study Exercises

**Case 1 — Composite key.** An API reads org A's events by day, yet the table only has `PRIMARY KEY(event_id)`. Why does `CassandraRepository.findByOrgIdAndDayBucket` not automatically become an efficient query?

**Case 2 — Partition and clustering.** A table has `PRIMARY KEY ((org_id, day_bucket), occurred_at, event_id)`. Identify partition keys, clustering columns, and what `ordinal` means.

**Case 3 — Java ID.** For the event table above, should you declare `CassandraRepository<CourseEventEntity, UUID>` or `CassandraRepository<CourseEventEntity, EventKey>`? Why?

**Case 4 — Missing key.** A caller knows only `event_id` and wants to call `findById`. Why can the API not perform the lookup without the remaining key parts?

**Case 5 — Bucketing.** Service A uses UTC while Service B uses local timezone to compute `dayBucket` from timestamp `23:45Z`. What risk arises?

**Case 6 — Derived method.** A developer writes `findByEventType("COURSE_CREATED")` on the timeline table. Why does compiling not guarantee the query runs or runs fast?

**Case 7 — Page 50.** The repository returns a 50-event `Slice`. The API wants direct access to page 100 via `OFFSET 4,950`. Why must pagination be redesigned?

**Case 8 — Upsert.** A service calls `save(entity)` with a nonexistent key expecting a "record not found" error. Is that assumption right?

**Case 9 — Concurrent updates.** Two workers read the same payload, edit different fields, and call `save`. What hazard occurs, and what mechanism prevents it?

**Case 10 — LWT.** Two requests concurrently insert the same `EventKey` with `IF NOT EXISTS`. One receives `wasApplied=false`. Should it retry the same statement infinitely?

**Case 11 — Uniqueness.** Same `eventId` yet different `occurredAt` within the same org/day. Does `IF NOT EXISTS` on the composite key prevent two rows?

**Case 12 — Timeouts.** The server applied an event mutation, yet Java missed the response. A retry generates a new `UUID` and `Instant`. What is the consequence?

**Case 13 — TTL.** A repository writes an event with 1-hour TTL and another service updates `payload` with a different TTL. Can the whole row be assumed to share one uniform expiration?

**Case 14 — Migration.** You want to switch the partition key from `(org_id, day_bucket)` to `(course_id, day_bucket)`. Can you just edit annotations without changing CQL tables?

**Case 15 — Testing.** A team mocks `CassandraRepository.save`, asserts the returned object, and concludes `@PrimaryKeyColumn` ordinals and clustering order are right. What remains unproven?

**Case 16 — Tenant isolation.** An HTTP endpoint takes `orgId` from the query string and passes it directly into the repository query. What risk exists even though `WHERE` includes `org_id`?

### Suggested Answers

1. A table keyed by `event_id` does not serve org/date queries; repositories do not generate matching indexes. You need a query-oriented table like `course_event_by_org_day`.
2. Partition key: **org_id, day_bucket**; clustering columns: **occurred_at, event_id**. `ordinal` sets component ordering in the mapping matching CQL.
3. Use **EventKey**, because the ID spans the full partition key and clustering key.
4. Composite keys require all parts; if only `eventId` is known, maintain an `eventId` lookup table or require the full key in the API.
5. Events may be written/read across two different daily partitions, causing misses or duplicates. Enforce UTC consistently.
6. `event_type` is a regular column; Cassandra does not support efficient queries on it without an appropriate index or dedicated table. Derived queries cannot replace data modeling.
7. Cassandra uses paging state/sequential reading rather than cheap random offset jumps. Use `Slice` + continuation tokens or clustering keysets.
8. Incorrect. Cassandra `save`/INSERT/UPDATE typically use upsert semantics; if create-only is required, use `IF NOT EXISTS`/LWT.
9. Lost updates. Use conditional updates/versioning/LWT or immutable event models.
10. No. That is an unmet-condition result; return conflict or read/reconcile the existing row.
11. No. Different `occurredAt` yields a different full primary key; deduplicate by `eventId` elsewhere if global uniqueness is needed.
12. Creates a second row under a different key, duplicating business events. Keep `operationId`/`EventKey` constant across retries and reconcile.
13. No. Cassandra TTL can vary per cell/mutation; revisit retention and tombstone policies.
14. No. Design a new table, migrate/backfill, and shift readers/writers safely.
15. Mocks never execute CQL or codecs; integration tests against real Cassandra must verify schema, queries, clustering order, and paging.
16. Can read another organization's data if the user lacks permission. Enforce authorization before querying, taking `orgId` from authenticated context.

## Key Takeaways

**Spring Data Cassandra provides mapping and repositories, never replacing query-driven table design.** Use **@Table/@Column** to map columns, **@PrimaryKey** for single IDs or composite key holders, and **@PrimaryKeyClass/@PrimaryKeyColumn** for composite keys with explicit partition and clustering roles. **CassandraRepository** supports CRUD and keyed queries, yet derived methods must still produce valid CQL; **Slice/CassandraPageRequest** aligns with paging state better than assuming SQL offsets. When TTLs, LWTs, or fine-grained options are needed, step down to **CassandraTemplate/CassandraOperations** or **CqlSession + PreparedStatement** with clear boundaries. Always verify via integration tests: mappings, CQL schemas, tenant permissions, consistency, concurrency, retries, tombstones, and pagination under realistic load.
