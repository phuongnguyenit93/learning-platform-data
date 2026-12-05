# Lookups by Single and Composite Partition Keys in Spring Data Cassandra

When declaring a repository with Spring Data Cassandra, a developer can write `findByCustomerId(...)` or `findByKey_TenantIdAndKey_EventDay(...)` and let the framework derive the query from the method name (**derived query**). However, **Cassandra is not a relational database**: the fact that Spring Data can parse a method name **does not mean the corresponding CQL will be accepted by Cassandra or execute efficiently**.

This lesson is part of the **Derived Queries** chapter in the **SPRING_DATA_CASSANDRA** module. You will learn how to perform lookups by **single partition key** and **composite partition key**, distinguish them from a **full primary key**, define entities and `CassandraRepository`, use `@PrimaryKeyClass`, handle query restrictions when clustering columns are present, and avoid common design pitfalls when working with `CassandraTemplate` or direct CQL.

Goal after this lesson: by looking at a `PRIMARY KEY` clause in a schema, identify which parameters a derived query must take, write method names based on **Java property names**, and know when to switch to `@Query` or redesign the table.

## 1. Distinguishing Partition Keys from Full Primary Keys

In Cassandra, a **primary key** consists of:

- **Partition key:** one or more columns; the entire combination of values is hashed into a token to determine the replicas holding the partition.
- **Clustering columns:** columns following the partition key, used to sort and uniquely identify rows within a partition.

Three CQL examples:

```sql
-- A. Single partition key, no clustering columns.
PRIMARY KEY (customer_id)

-- B. Single partition key, two clustering columns.
PRIMARY KEY (device_id, recorded_at, event_id)

-- C. Composite partition key consisting of tenant_id and event_day;
--    occurred_at and event_id are clustering columns.
PRIMARY KEY ((tenant_id, event_day), occurred_at, event_id)
```

| Definition | Partition key | Clustering columns | Full primary key |
| --- | --- | --- | --- |
| A | `customer_id` | None | `customer_id` |
| B | `device_id` | `recorded_at`, `event_id` | All three columns |
| C | `tenant_id`, `event_day` | `occurred_at`, `event_id` | All four columns |

**Key point:** In example B, the partition key is still **single**, even though the full primary key has **three columns**. In example C, the **nested parentheses** `((tenant_id, event_day), ...)` are what denote a composite partition key.

```mermaid
flowchart TB
    PK["PRIMARY KEY ((tenant_id, event_day), occurred_at, event_id)"]
    PK --> PART["Partition key: tenant_id + event_day"]
    PK --> CL["Clustering: occurred_at + event_id"]
    PART --> TOKEN["Hash entire combination into token"]
    TOKEN --> REPLICA["Determine replicas"]
    CL --> ROW["Identify and sort rows within partition"]
```

For tables B and C, **looking up a single row** usually requires the full primary key; **looking up a group of rows in the same partition** only requires the full partition key, optionally with valid conditions on clustering columns.

## 2. How Do Derived Queries Work?

Spring Data parses repository method names using the pattern `findBy<Property>And<Property>...`. The part after `By` is based on **the entity's Java property names**, not snake_case CQL column names.

Example:

```java
public interface CustomerRepository
        extends CassandraRepository<CustomerProfile, UUID> {

    Optional<CustomerProfile> findByCustomerId(UUID customerId);
}
```

If the entity has a `customerId` property annotated with `@PrimaryKey("customer_id")`, Spring Data interprets `CustomerId` in the method name as property `customerId` and maps it to the CQL column `customer_id`.

Logical process:

```mermaid
flowchart LR
    API["Repository method: findByCustomerId(UUID)"]
    API --> PARSE["Parse property customerId"]
    PARSE --> MAP["Entity mapping: customerId → customer_id"]
    MAP --> CQL["CQL WHERE customer_id = ?"]
    CQL --> DB["Cassandra routes by partition key"]
```

Things that **do not happen automatically**:

1. Spring Data does not automatically create partition keys or secondary indexes to satisfy arbitrary method names.
2. There are no automatic JOINs or arbitrary efficient queries by a regular column.
3. A method may be accepted by the parser, yet the generated CQL can still be rejected by Cassandra for missing a partition key or violating clustering restrictions.
4. A `findBy...` name does not change the consistency level, replication factor, or partition size.
5. For nested property names or version-specific models, you must verify the actual CQL using integration tests.

## 3. Lookup by Single Partition Key: Customer Profile Table

Requirement: an API to fetch a single profile by `customer_id`. Schema:

```sql
-- Assume the commerce keyspace has already been created.
CREATE TABLE commerce.customer_profile (
    customer_id uuid PRIMARY KEY,
    display_name text,
    email text,
    created_at timestamp
);

INSERT INTO commerce.customer_profile (
    customer_id, display_name, email, created_at
) VALUES (
    11111111-1111-1111-1111-111111111111,
    'Nguyen An', 'an@example.test',
    '2026-11-25T09:00:00Z'
);
```

`customer_id` is a single-column partition key and also the **entire primary key**. Corresponding query:

```sql
SELECT *
FROM commerce.customer_profile
WHERE customer_id = 11111111-1111-1111-1111-111111111111;
```

### 3.1. Defining the Entity

```java
import java.time.Instant;
import java.util.UUID;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("customer_profile")
public class CustomerProfile {

    @PrimaryKey("customer_id")
    private UUID customerId;

    @Column("display_name")
    private String displayName;

    @Column("email")
    private String email;

    @Column("created_at")
    private Instant createdAt;

    public CustomerProfile() {}

    public UUID getCustomerId() { return customerId; }
    public void setCustomerId(UUID value) { customerId = value; }

    public String getDisplayName() { return displayName; }
    public void setDisplayName(String value) { displayName = value; }

    public String getEmail() { return email; }
    public void setEmail(String value) { email = value; }

    public Instant getCreatedAt() { return createdAt; }
    public void setCreatedAt(Instant value) { createdAt = value; }
}
```

Here, the Java property is `customerId`, while the physical column name is `customer_id`. A derived query method must be based on `customerId`; do not write `findByCustomer_id` just because CQL uses an underscore.

### 3.2. Repository and Two Ways to Fetch One Row

```java
import java.util.Optional;
import java.util.UUID;
import org.springframework.data.cassandra.repository.CassandraRepository;

public interface CustomerRepository
        extends CassandraRepository<CustomerProfile, UUID> {

    Optional<CustomerProfile> findByCustomerId(UUID customerId);
}
```

In a service:

```java
import java.util.Optional;
import java.util.UUID;
import org.springframework.stereotype.Service;

@Service
public class CustomerLookupService {
    private final CustomerRepository customers;

    public CustomerLookupService(CustomerRepository customers) {
        this.customers = customers;
    }

    public Optional<CustomerProfile> load(UUID customerId) {
        return customers.findByCustomerId(customerId);
    }

    public Optional<CustomerProfile> loadByPrimaryKey(UUID customerId) {
        return customers.findById(customerId);
    }
}
```

Because the full primary key has only one column, both `findByCustomerId` and `findById` perform a single-row lookup by key. **`findById` is already inherited by the repository and is usually the simplest choice** when the caller already has the complete primary key.

Derived queries become more useful when the API needs to express business intent, add valid criteria, or expose distinct lookup methods on tables with clustering columns.

### 3.3. A Method That Compiles but Does Not Fit the Schema

Example:

```java
// The method name can be parsed into property email,
// but the customer_profile table is not routed by email.
Optional<CustomerProfile> findByEmail(String email);
```

Intended CQL:

```sql
SELECT * FROM commerce.customer_profile
WHERE email = 'an@example.test';
```

Because `email` is not a partition key and has no suitable index/access path, Cassandra cannot execute this as an efficient point lookup. **Derived queries do not automatically create indexes**. If lookup by email is a primary requirement, you may need a `customer_by_email` table with email as the partition key (along with business-managed uniqueness rules and multi-table synchronization).

## 4. Single Partition Key with Multiple Rows: Distinguishing the Full ID

Consider the problem "retrieve measurements for a device". Schema:

```sql
CREATE TABLE commerce.readings_by_device (
    device_id uuid,
    recorded_at timestamp,
    reading_id uuid,
    temperature decimal,
    PRIMARY KEY (device_id, recorded_at, reading_id)
) WITH CLUSTERING ORDER BY (recorded_at DESC, reading_id ASC);
```

Here:

- Partition key: **`device_id` only**.
- Clustering columns: `recorded_at`, `reading_id`.
- Full primary key: **all three columns**.
- One device can have many rows, and all rows sharing the same `device_id` belong to one logical partition.

### 4.1. The Full Key Class

```java
import java.io.Serializable;
import java.time.Instant;
import java.util.Objects;
import java.util.UUID;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyClass;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyType;

@PrimaryKeyClass
public class DeviceReadingKey implements Serializable {

    @PrimaryKeyColumn(name = "device_id", ordinal = 0,
            type = PrimaryKeyType.PARTITIONED)
    private UUID deviceId;

    @PrimaryKeyColumn(name = "recorded_at", ordinal = 1,
            type = PrimaryKeyType.CLUSTERED)
    private Instant recordedAt;

    @PrimaryKeyColumn(name = "reading_id", ordinal = 2,
            type = PrimaryKeyType.CLUSTERED)
    private UUID readingId;

    public DeviceReadingKey() {}

    public UUID getDeviceId() { return deviceId; }
    public void setDeviceId(UUID value) { deviceId = value; }

    public Instant getRecordedAt() { return recordedAt; }
    public void setRecordedAt(Instant value) { recordedAt = value; }

    public UUID getReadingId() { return readingId; }
    public void setReadingId(UUID value) { readingId = value; }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof DeviceReadingKey)) return false;
        DeviceReadingKey that = (DeviceReadingKey) other;
        return Objects.equals(deviceId, that.deviceId)
            && Objects.equals(recordedAt, that.recordedAt)
            && Objects.equals(readingId, that.readingId);
    }

    @Override
    public int hashCode() {
        return Objects.hash(deviceId, recordedAt, readingId);
    }
}
```

`@PrimaryKeyClass` models the entire full primary key; the `PARTITIONED` and `CLUSTERED` annotations distinguish each column's role. The table was created in CQL with `recorded_at DESC`; if the application auto-generates schemas from mappings, ensure the ordering configuration matches that order.

### 4.2. Entity and Derived Query by Partition Key

```java
import java.math.BigDecimal;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("readings_by_device")
public class DeviceReading {

    @PrimaryKey
    private DeviceReadingKey key;

    @Column("temperature")
    private BigDecimal temperature;

    public DeviceReading() {}

    public DeviceReadingKey getKey() { return key; }
    public void setKey(DeviceReadingKey key) { this.key = key; }

    public BigDecimal getTemperature() { return temperature; }
    public void setTemperature(BigDecimal value) { temperature = value; }
}
```

```java
import java.util.List;
import java.util.UUID;
import org.springframework.data.cassandra.repository.CassandraRepository;

public interface DeviceReadingRepository
        extends CassandraRepository<DeviceReading, DeviceReadingKey> {

    // Key_DeviceId expresses the property path: key.deviceId.
    List<DeviceReading> findByKey_DeviceId(UUID deviceId);
}
```

**Why `Key_DeviceId`?** The Java entity has a `key` field of type `DeviceReadingKey`, which contains `deviceId`. The underscore in the derived query name is a signal **guiding Spring Data's property path parser**: `key.deviceId`. It is not the underscore from the CQL column name `device_id`.

Depending on parsing rules and other property names, `findByKeyDeviceId(...)` might also resolve properly. **Using `Key_DeviceId` makes nested property boundaries explicit to readers**, reducing ambiguity; you should still run integration tests for your Spring Data Cassandra version.

### 4.3. Difference Between `findById` and `findByKey_DeviceId`

```java
// Find exactly ONE row: requires the full primary key.
DeviceReadingKey fullKey = new DeviceReadingKey();
// set deviceId, recordedAt, and readingId before calling:
repository.findById(fullKey);

// Find MULTIPLE rows in one partition: only needs deviceId.
repository.findByKey_DeviceId(deviceId);
```

`findById` does not accept just `deviceId` and implicitly treat the remaining two clustering columns as "any value". Conversely, `findByKey_DeviceId` must be prepared to return multiple rows because a partition can hold many readings.

Corresponding CQL:

```sql
-- Read all rows of a logical partition (bound results if data is large).
SELECT * FROM commerce.readings_by_device
WHERE device_id = 11111111-1111-1111-1111-111111111111;

-- Read one complete row.
SELECT * FROM commerce.readings_by_device
WHERE device_id = 11111111-1111-1111-1111-111111111111
  AND recorded_at = '2026-11-25T09:00:00Z'
  AND reading_id = 22222222-2222-2222-2222-222222222222;
```

**Performance note:** A method returning an unbounded `List` over a large partition can load too many rows into memory. In production, bound by time, query with `LIMIT`, use paging, or design appropriate buckets.

## 5. Composite Partition Keys: Lookups by the Full Key Combination

A multi-tenant application wants to read events for **one tenant on one day**. Choose `(tenant_id, event_day)` as the composite partition key:

```sql
CREATE TABLE commerce.events_by_tenant_day (
    tenant_id text,
    event_day date,
    occurred_at timestamp,
    event_id uuid,
    event_type text,
    payload text,
    PRIMARY KEY ((tenant_id, event_day), occurred_at, event_id)
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id ASC);
```

Each combination `('shop-42', '2026-11-25')` is **one logical partition**. Within the partition, `occurred_at` orders events chronologically and `event_id` distinguishes records that share the same timestamp.

```mermaid
flowchart LR
    A["tenant=shop-42, day=25"] --> P1["Partition 1"]
    B["tenant=shop-42, day=26"] --> P2["Partition 2"]
    C["tenant=shop-99, day=25"] --> P3["Partition 3"]
    P1 --> R1["Events ordered by occurred_at"]
    P2 --> R2["Events ordered by occurred_at"]
    P3 --> R3["Events ordered by occurred_at"]
```

These partitions **can** hash to different tokens, though they are not guaranteed to reside on different physical nodes; replica placement depends on the token map and replication strategy.

### 5.1. Four-Column Primary Key Class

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

    @PrimaryKeyColumn(name = "occurred_at", ordinal = 2,
            type = PrimaryKeyType.CLUSTERED)
    private Instant occurredAt;

    @PrimaryKeyColumn(name = "event_id", ordinal = 3,
            type = PrimaryKeyType.CLUSTERED)
    private UUID eventId;

    public TenantEventKey() {}

    public TenantEventKey(String tenantId, LocalDate eventDay,
                          Instant occurredAt, UUID eventId) {
        this.tenantId = tenantId;
        this.eventDay = eventDay;
        this.occurredAt = occurredAt;
        this.eventId = eventId;
    }

    public String getTenantId() { return tenantId; }
    public void setTenantId(String value) { tenantId = value; }

    public LocalDate getEventDay() { return eventDay; }
    public void setEventDay(LocalDate value) { eventDay = value; }

    public Instant getOccurredAt() { return occurredAt; }
    public void setOccurredAt(Instant value) { occurredAt = value; }

    public UUID getEventId() { return eventId; }
    public void setEventId(UUID value) { eventId = value; }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof TenantEventKey)) return false;
        TenantEventKey that = (TenantEventKey) other;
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

`ordinal` specifies key column order, while `type = PARTITIONED` designates the two partition key components. Do not confuse **four fields in the full key** with **four partition key components**.

### 5.2. Entity and Repository

```java
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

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
    public void setKey(TenantEventKey value) { key = value; }

    public String getEventType() { return eventType; }
    public void setEventType(String value) { eventType = value; }

    public String getPayload() { return payload; }
    public void setPayload(String value) { payload = value; }
}
```

```java
import java.time.LocalDate;
import java.util.List;
import org.springframework.data.cassandra.repository.CassandraRepository;

public interface TenantEventRepository
        extends CassandraRepository<TenantEvent, TenantEventKey> {

    // Two nested property paths inside key:
    // key.tenantId AND key.eventDay.
    List<TenantEvent> findByKey_TenantIdAndKey_EventDay(
        String tenantId, LocalDate eventDay
    );
}
```

The CQL this method **targets**:

```sql
SELECT *
FROM commerce.events_by_tenant_day
WHERE tenant_id = 'shop-42'
  AND event_day = '2026-11-25';
```

Because both `tenant_id` and `event_day` are partition key components, Cassandra has enough information to locate a single partition. The result can include multiple events, ordered by the table's clustering order within that partition.

**Key distinction:** The generic `TenantEventKey` of `CassandraRepository<TenantEvent, TenantEventKey>` is the **full primary key**; whereas the derived query method above **requires only the two partition key fields** to read rows within the partition.

### 5.3. If You Want to Read One Specific Event

You can call `findById` with **all four values**:

```java
TenantEventKey exactId = new TenantEventKey(
    "shop-42",
    LocalDate.parse("2026-11-25"),
    Instant.parse("2026-11-25T09:00:00Z"),
    UUID.fromString("33333333-3333-3333-3333-333333333333")
);

Optional<TenantEvent> one = repository.findById(exactId);
```

`findById` uses the full primary key; it does not expand `eventDay` to all days or assume clustering columns can be left `null`.

## 6. Why Cannot You Drop a Column from a Composite Partition Key?

With `PRIMARY KEY ((tenant_id, event_day), occurred_at, event_id)`, the following two methods **do not form a complete single-partition read path**:

```java
// Missing eventDay.
List<TenantEvent> findByKey_TenantId(String tenantId);

// Missing tenantId.
List<TenantEvent> findByKey_EventDay(LocalDate day);
```

The method names may be valid in terms of Java syntax and Spring Data property parsing, yet Cassandra cannot look up a partition using **only part of a composite partition key** in a standard CQL query.

```sql
-- Incomplete partition key.
SELECT * FROM commerce.events_by_tenant_day
WHERE tenant_id = 'shop-42';

-- Incomplete partition key.
SELECT * FROM commerce.events_by_tenant_day
WHERE event_day = '2026-11-25';
```

If the application needs all events for a tenant over a week, there are several approaches:

1. **Known set of days to read:** send separate queries per `(tenantId, day)` pair for each day, cap the partition count, and merge data on the application side.
2. **Create a table serving a different query:** for instance, a table partitioned by `tenant_id` with an appropriate time bucket, if data volume permits.
3. **Use a dedicated aggregation/analytics system:** when scanning across many tenants/days on large datasets.

Avoid adding `ALLOW FILTERING` as a default way to "work around" a missing key, because it can incur massive and unpredictable scan costs. Secondary indexes or integrated search engines can address some access patterns, but they do not turn every query into efficient partition access; evaluate the specific workload, Cassandra version, and resource limits.

## 7. Combining Clustering Conditions with the Partition Key

Once the full partition key is known, Cassandra also allows clustering columns **in the order and under the rules supported by CQL**.

For example, with `events_by_tenant_day`, finding events from a point in time on a given day:

```sql
SELECT *
FROM commerce.events_by_tenant_day
WHERE tenant_id = 'shop-42'
  AND event_day = '2026-11-25'
  AND occurred_at >= '2026-11-25T09:00:00Z'
LIMIT 50;
```

`occurred_at` is the first clustering column, so a range condition on this column is a natural query path once the full partition key is supplied.

You can express the method via property paths:

```java
import java.time.Instant;
import java.time.LocalDate;
import java.util.List;
import org.springframework.data.cassandra.repository.CassandraRepository;

public interface TenantEventRepository
        extends CassandraRepository<TenantEvent, TenantEventKey> {

    List<TenantEvent>
        findByKey_TenantIdAndKey_EventDayAndKey_OccurredAtGreaterThanEqual(
            String tenantId, LocalDate eventDay, Instant fromInclusive
        );
}
```

This is **one way to express the intended query** as a derived query when your Spring Data Cassandra version supports the corresponding operator. Verify the method parser, generated CQL, and execution against the exact schema; long method names with many conditions can be a sign to use `@Query` for explicit `LIMIT` and result control.

Explicit `@Query` example (used as an **alternative** in the same repository):

```java
import java.time.Instant;
import java.time.LocalDate;
import java.util.List;
import org.springframework.data.cassandra.repository.CassandraRepository;
import org.springframework.data.cassandra.repository.Query;

public interface TenantEventRepository
        extends CassandraRepository<TenantEvent, TenantEventKey> {

    @Query("SELECT * FROM events_by_tenant_day " +
           "WHERE tenant_id = ?0 AND event_day = ?1 " +
           "AND occurred_at >= ?2 LIMIT 50")
    List<TenantEvent> findRecentEvents(
        String tenantId, LocalDate day, Instant fromInclusive
    );
}
```

Place repository examples sharing the same name across different sections of this lesson into **a single interface when implementing**, rather than defining multiple public interfaces with the same name in one package.

**Do not arbitrarily filter on the second clustering column** `event_id` without a suitable condition on `occurred_at`. Cassandra rules generally require progressing left-to-right along clustering columns; range conditions also restrict which subsequent columns can be filtered.

## 8. Derived Queries, `@Query`, and `findById`: Choosing the Right Tool

| Requirement | Appropriate Approach | Remarks |
| --- | --- | --- |
| Find one customer by `customer_id` | `findById(UUID)` or `findByCustomerId(UUID)` | Single-column full primary key. |
| Read measurements for one device | `findByKey_DeviceId(UUID)` | Single partition key; multiple clustering rows. |
| Read events for a tenant on a day | `findByKey_TenantIdAndKey_EventDay(...)` | Must include full composite partition key. |
| Read one exact event | `findById(TenantEventKey)` | Needs four-column full primary key. |
| Read 50 latest events with time filter | `@Query` with full partition key and `LIMIT` | Explicit and easy to control limits. |
| Read all events without knowing tenant/day | Do not create a default scan method | Needs a different access model or data processing platform. |

Derived queries shine when conditions are **simple, stable, and aligned with keys**. `@Query` helps when you need CQL with `LIMIT`, specific clustering constraints, or explicit control over selected columns. `CassandraTemplate` and `CqlTemplate` are considered when you need dynamic query APIs, options, statement-level consistency, or paging control, yet **all are constrained by the Cassandra schema**.

A long method name does not prove it is optimal; cost depends on partition count, replica count, data volume per partition, clustering structure, and key hotness.

## 9. LIMIT, Paging, and Oversized Partition Risks

A `(tenant_id, event_day)` partition can hold hundreds or millions of events. Calling a method returning an unbounded `List<TenantEvent>` can cause:

- Higher request latency and network payload size.
- Service memory pressure from buffering results into a `List`.
- Higher coordinator/replica load when the partition is huge or under heavy write load.
- Unstable pagination if results change between calls.

Common solutions:

1. **CQL limit:** add `LIMIT 50` on suitable queries.
2. **Paging state:** use Cassandra/driver mechanisms or `Slice<T>` and `Pageable` if your Spring Data Cassandra version supports your exact needs. Do not assume arbitrary `OFFSET`.
3. **Clustering conditions:** query events newer or older than a timestamp boundary, keeping in mind records with identical timestamps need tie-breaker `event_id`.
4. **Partition bucketing:** if one tenant/day grows too large, consider adding a bucket/hour to the partition key; reading a full day then requires controlled fan-out.
5. **Load monitoring:** track row counts and bytes on hot partitions, request latency, timeouts, pages read, and memory limits.

**Page size differs from `LIMIT`:** page size controls how much data is fetched per round-trip, whereas `LIMIT` caps the total number of rows returned by the query. Even with a small page size, a method collecting everything into a `List` can still consume huge memory.

When using derived methods with `findFirst...`/`findTop...` prefixes, verify whether your Spring Data Cassandra version supports the corresponding limiting syntax and actual CQL limit; do not assume all JPA query derivation features carry over verbatim to Cassandra.

## 10. Java Property Names, CQL Column Names, and Composite Keys

A common source of bugs is mixing up three representations:

| Element | Example | Role |
| --- | --- | --- |
| Entity property name | `key` | Java field holding the full primary key. |
| Property names in key class | `tenantId`, `eventDay` | Method property paths: `key.tenantId`, `key.eventDay`. |
| CQL column names | `tenant_id`, `event_day` | Names stored in the Cassandra table. |
| Mapping annotation | `@PrimaryKeyColumn(name="tenant_id", ...)` | Bridges Java property to CQL column. |
| Derived method | `findByKey_TenantIdAndKey_EventDay` | Parser operates on **Java property paths**. |

If the schema uses quoted/mixed-case columns, `@Table`, `@Column`, and `@PrimaryKeyColumn` annotations must reflect the exact CQL identifiers. Renaming annotations **does not automatically alter the Cassandra schema**; a separate migration is needed when columns actually change.

Common anti-pattern:

```java
// Do not name methods using CQL snake_case:
List<TenantEvent> findByTenant_idAndEvent_day(
    String tenantId, LocalDate day
);
```

If the entity lacks matching Java properties structured the way the parser expects, the method may fail to create a repository query or generate the wrong query. The reliable approach is following the `key.tenantId` and `key.eventDay` paths; when absolute explicitness is desired, use `@Query` with `tenant_id` and `event_day` in CQL.

## 11. Error Handling: Method Compiles Yet Query Fails

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Startup error reporting property not found in method | Derived method name does not match Java property/nested key. | Check entity, key class, and property names; use `Key_TenantId` for nested paths. |
| `InvalidQueryException` or CQL error when filtering only `tenant_id` | Missing `event_day` from composite partition key. | Supply all key components or redesign the table. |
| `findById` cannot be called with just `deviceId` UUID | Actual repository ID is `DeviceReadingKey` including clustering columns. | Use full key for one row, or derived query by partition key for multiple rows. |
| Method filtering `event_type` rejected by Cassandra | `event_type` is not part of a valid query key/index. | Design table per access pattern or choose an intentional index. |
| Result too large, API times out | Huge partition, unbounded query. | Add `LIMIT`/paging, clustering filters, or bucketing. |
| Derived query with `OrderBy` rejected | CQL does not allow arbitrary cluster-wide ORDER BY. | Use table clustering order and valid partition key conditions. |
| Renamed column in Java but query still fails | Mapping/schema mismatch, or hand-written CQL not updated. | Inspect `system_schema` and migrations. |
| Stale data read immediately after write | Read/write consistency and replica convergence. | Check RF, local DC, CL, and read-after-write requirements. |
| Repository works, yet a few partitions are very slow | Hot partition or skewed partition sizes. | Measure traffic/partition, adjust keys/buckets for the workload. |

A systematic debugging approach:

1. **Inspect actual CQL schema** — clearly separate partition key and clustering columns.
2. **Inspect entity mapping** — verify property names, `@PrimaryKey`, `@PrimaryKeyColumn`, Java types.
3. **Inspect method parser** — which property paths does the method name express?
4. **Inspect generated CQL** — does it have the full partition key, valid clustering conditions, and result limits?
5. **Run integration tests** with representative data — results, ordering, paging, timeouts, partitions accessed.
6. **Inspect consistency and topology** if schema/query are right yet results still miss expectations.

Do not "fix" every error with `ALLOW FILTERING`, longer timeouts, or arbitrary indexes. Those usually only mask an access-model problem.

## 12. Integration Testing with Spring Data Cassandra

A minimal test needs data from **two tenants** and **two days** to prove the query does not cross partitions:

```sql
INSERT INTO commerce.events_by_tenant_day (
    tenant_id, event_day, occurred_at, event_id, event_type
) VALUES ('shop-42', '2026-11-25', '2026-11-25T09:00:00Z',
          11111111-1111-1111-1111-111111111111, 'CREATED');

INSERT INTO commerce.events_by_tenant_day (
    tenant_id, event_day, occurred_at, event_id, event_type
) VALUES ('shop-42', '2026-11-26', '2026-11-26T09:00:00Z',
          22222222-2222-2222-2222-222222222222, 'UPDATED');

INSERT INTO commerce.events_by_tenant_day (
    tenant_id, event_day, occurred_at, event_id, event_type
) VALUES ('shop-99', '2026-11-25', '2026-11-25T10:00:00Z',
          33333333-3333-3333-3333-333333333333, 'CREATED');
```

Invoke:

```java
List<TenantEvent> events =
    repository.findByKey_TenantIdAndKey_EventDay(
        "shop-42", LocalDate.parse("2026-11-25")
    );

// Expect only rows belonging to ('shop-42', '2026-11-25').
for (TenantEvent event : events) {
    assert "shop-42".equals(event.getKey().getTenantId());
    assert LocalDate.parse("2026-11-25")
        .equals(event.getKey().getEventDay());
}
```

The final snippet uses Java `assert` to illustrate expected conditions; production tests should use an assertion framework (JUnit/AssertJ) and a real Cassandra environment matching the project's version, rather than depending on whether Java assertions are enabled.

Both sides must be verified: the query method is parsed by Spring Data into the intended CQL **and** Cassandra actually executes the statement against the created schema. This test suite should also verify `findById` with a full `TenantEventKey` and a missing-partition-key case (expecting the query to be rejected when no special access path exists).

## 13. Scenario Exercises

**Scenario A — Single key:** Table `profile_by_user` has `PRIMARY KEY (user_id)`. Entity has `userId`. When should you use `findByUserId(UUID)` and when is `findById(UUID)` sufficient?

**Scenario B — Single partition, multiple rows:** Table `readings_by_device` uses `PRIMARY KEY (device_id, recorded_at, reading_id)`. Can you pass just `device_id` into `findById` to get all readings? If not, which method is appropriate?

**Scenario C — Composite key:** Table `events_by_tenant_day` has `PRIMARY KEY ((tenant_id, event_day), occurred_at, event_id)`. The API only knows `tenant_id`. Why is `findByKey_TenantId(...)` insufficient? What options exist if you need to read the last 7 days?

**Scenario D — Derived query and CQL:** A developer adds `findByEventType(String)` to the repository, but Cassandra rejects it. Why does a valid method name not guarantee an efficient query path?

**Scenario E — Property name:** Entity has field `key` of type `TenantEventKey`; this class has field `eventDay`. Why is `findByKey_EventDay` clearer than `findByEvent_day`?

**Scenario F — Paging:** A method returning `List` for all events of a tenant/day times out. When should you add `LIMIT`, paging, or bucketing, and how does page size differ from LIMIT?

**Suggested Answers:**

1. Both work because the primary key has only one column; `findById` is the most convenient inherited method when the caller has the full ID.
2. No. `findById` requires the three-column full key; `findByKey_DeviceId(UUID)` expresses a partition-key query and returns multiple rows.
3. Both `tenant_id` and `event_day` are required. You can issue up to 7 per-day queries, adjust the table model, or use an aggregation/analytics table for broad queries.
4. Cassandra still requires a query path aligned with the schema or an index; Spring does not create indexes automatically from method names.
5. The derived parser resolves the **Java property path** `key.eventDay`; the underscore here separates nested property paths, not CQL snake_case.
6. `LIMIT` caps total rows returned by a query; page size limits how much data is fetched per page. When partitions are large or hot, bucketing and read limits may be necessary.

**Key takeaway:** With **Spring Data Cassandra**, derived queries are a convenience that turns **method names and Java properties** into queries, not a way to bypass Cassandra rules. A **single key** requires only the single partition key value; a **composite key** must include **all components** to access a partition. `findById` locates one row using the **full primary key**, whereas a partition-key method can return multiple rows. Always check the CQL schema, bound row counts, and test performance before deploying.
