# Business keys, UUIDs, and timeuuids for identity needs

In **Spring Data Cassandra**, choosing an ID for an entity is not merely picking a Java field type. Cassandra distributes data by **partition key**, orders rows inside a partition by **clustering columns**, and identifies a row by its **entire primary key**. Consequently, business IDs, UUIDs, and timeuuids carry different implications depending on how the application looks up, sorts, and updates data.

This lesson belongs to the **Keys and Partitioning** chapter. We apply **query-driven table design** principles to three needs: looking up products by business code, looking up orders by generated ID, and reading event logs chronologically. Examples use CQL, entity mapping, repositories, and `CassandraTemplate` in Spring Data Cassandra, while also covering consistency, pagination, and distributed system performance.

## 1. Three questions to answer before choosing a key

When designing a Cassandra table, separate three questions:

1. **Which identifier is stable for the business?** For example, an SKU code within a tenant, a system-generated order ID, or an event ID.
2. **How will the application query the data?** For example, `(tenant_id, sku)`, `(tenant_id, order_id)`, or `(device_id, day_bucket)`. Values routinely appearing in `WHERE` clauses determine the partition key.
3. **What order must rows have within a partition?** For example, newest event timestamp first. That order determines clustering columns, not merely the ID type.

Example of two different queries on the same order domain:

~~~text
GET /tenants/{tenantId}/orders/{orderId}
  → look up one order by tenant and ID

GET /tenants/{tenantId}/orders?month=2026-11&limit=20
  → list the 20 latest orders in a month
~~~

One ID can work great for looking up **one** order yet fail to satisfy a time-ordered **list** query. Cassandra typically uses two access tables (read models) with different key structures for these two needs.

### 1.1. Distinguishing key concepts in Cassandra

~~~sql
CREATE TABLE events_by_device_day (
    device_id uuid,
    day_bucket date,
    event_id timeuuid,
    event_type text,
    payload text,
    PRIMARY KEY ((device_id, day_bucket), event_id)
) WITH CLUSTERING ORDER BY (event_id DESC);
~~~

| Concept | In the sample table | Effect |
|---|---|---|
| Partition key | `(device_id, day_bucket)` | Identifies the partition and storage placement |
| Clustering column | `event_id` | Distinguishes and orders rows inside the partition |
| Full primary key | `(device_id, day_bucket, event_id)` | Uniquely identifies a single row in the table |
| Business identifier | Could be `device_id` or an external code | Helps systems and users recognize the domain object |

Two events for the same device on the same day **are not the same row** if `event_id` differs. However, writing **the exact same full primary key** performs an **upsert**: column values are updated according to Cassandra's timestamp resolution rules rather than creating a second row.

**Important:** a Java field named `id` or annotated with `@PrimaryKey` does not decide the partition key by itself. The CQL `PRIMARY KEY` definition and matching mapping determine how data is stored and queried.

## 2. Comparing business keys, UUIDs, and timeuuids

| Identifier type | Example | Advantages | Limitations to note |
|---|---|---|---|
| **Business (natural) key** | `(tenant_id, sku)`, `(country_code, tax_id)` | Business meaning; convenient API calls when code is already known | May change, collide across tenants, or require normalization |
| **Random UUID (typically v4)** | `UUID.randomUUID()` | Extremely low collision probability if properly generated; no central ID allocator needed | Carries no time ordering; does not natively support chronological queries |
| **timeuuid (UUID version 1)** | `Uuids.timeBased()`, CQL `now()` | Embeds a timestamp component; useful as an event clustering key | Not a global clock; ordering can be affected by clock skew and generation timing |

In CQL:

- `uuid` is a general UUID storage type; applications typically generate v4 UUIDs for technical IDs.
- `timeuuid` only accepts **version-1 UUIDs**, which carry a timestamp component and are compared by Cassandra using timeuuid semantics.
- The two types are related but **not interchangeable**: a v4 UUID is invalid for inserting into a `timeuuid` column.

Do not conclude "using `timeuuid` automatically sorts every table chronologically." Only when a `timeuuid` column sits in an **appropriate clustering position** and queries supply the partition key does Cassandra have an ordered read path.

## 3. Business keys: suited when callers know a stable code

Suppose a multi-tenant retail platform manages products by SKU. SKU `BOOK-001` might exist in both tenant A and tenant B. A sound business key is the **pair** `(tenant_id, sku)`, not `sku` alone.

~~~sql
CREATE TABLE products_by_tenant_sku (
    tenant_id uuid,
    sku text,
    product_name text,
    unit_price decimal,
    updated_at timestamp,
    PRIMARY KEY ((tenant_id, sku))
);

SELECT product_name, unit_price
FROM products_by_tenant_sku
WHERE tenant_id = 11111111-1111-4111-8111-111111111111
  AND sku = 'BOOK-001';
~~~

`(tenant_id, sku)` is a **composite partition key**: both components are hashed to compute the partitioning token. Each pair in this example corresponds to one row. Querying by **tenant alone** cannot efficiently list all SKUs using this table because the `sku` partition key component is missing.

To support listing a tenant's products, evaluate another read path—such as a `products_by_tenant_category` table partitioned by tenant and product category and clustered by name or SKU, or an appropriate index/search solution if real requirements permit. Do not add `ALLOW FILTERING` as a default workaround for key-mismatched queries.

### 3.1. Conditions for a good business key

- **Stability:** the code rarely changes. If SKUs are frequently renamed, a separate technical ID helps preserve links with historical events.
- **Clear uniqueness scope:** a code may be unique within a tenant but not globally; carry `tenant_id` in both the API contract and the key.
- **Input normalization:** decide uppercase/lowercase, whitespace, Unicode, and separator rules **before writing**. `BOOK-001` and `book-001` are distinct strings without normalization.
- **Non-sensitive:** emails, phone numbers, or government IDs can change and are sensitive; they are usually poor choices for long-term storage keys. You can assign a stable technical ID and create a separate lookup path by business value.
- **Sufficient distribution:** using low-cardinality business fields like `status` or `country` alone as a partition key easily creates large or hot partitions even though they are valid business fields.

### 3.2. Changing a business key is not like updating a regular column

If `sku` is in the primary key, changing `BOOK-001` to `BOOK-002` means **inserting a new row at the new key** and **deleting the row at the old key**. Cassandra does not update a row's primary key in place.

~~~text
(tenant-A, BOOK-001)  --delete-->  tombstone
          |
          +--insert--> (tenant-A, BOOK-002)
~~~

Consider updating other lookup tables, external references, partial-failure retries, and policies for retaining old codes. If codes change often, choose `product_id uuid` as the durable product identifier and create `product_id_by_tenant_sku` as a **lookup path** by code.

## 4. Mapping a composite business key with Spring Data Cassandra

`@PrimaryKeyClass` describes the key's components; `@PrimaryKeyColumn` indicates which parts form the partition key and their order.

~~~java
import java.io.Serializable;
import java.util.Objects;
import java.util.UUID;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyClass;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyType;

@PrimaryKeyClass
public class ProductKey implements Serializable {
    @PrimaryKeyColumn(name = "tenant_id", ordinal = 0,
            type = PrimaryKeyType.PARTITIONED)
    private UUID tenantId;

    @PrimaryKeyColumn(name = "sku", ordinal = 1,
            type = PrimaryKeyType.PARTITIONED)
    private String sku;

    public ProductKey() {}

    public ProductKey(UUID tenantId, String sku) {
        this.tenantId = tenantId;
        this.sku = sku;
    }

    public UUID getTenantId() { return tenantId; }
    public void setTenantId(UUID tenantId) { this.tenantId = tenantId; }
    public String getSku() { return sku; }
    public void setSku(String sku) { this.sku = sku; }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof ProductKey)) return false;
        ProductKey that = (ProductKey) other;
        return Objects.equals(tenantId, that.tenantId)
                && Objects.equals(sku, that.sku);
    }

    @Override
    public int hashCode() {
        return Objects.hash(tenantId, sku);
    }
}
~~~

Entity holding the key as an object:

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("products_by_tenant_sku")
public class Product {
    @PrimaryKey
    private ProductKey id;

    @Column("product_name")
    private String productName;

    @Column("unit_price")
    private BigDecimal unitPrice;

    @Column("updated_at")
    private Instant updatedAt;

    public Product() {}
    // Add constructors and getters/setters for the fields.
}
~~~

Repository operating with the **exact key type**:

~~~java
import org.springframework.data.cassandra.repository.CassandraRepository;

public interface ProductRepository
        extends CassandraRepository<Product, ProductKey> {
}

// Example in a service injecting ProductRepository repository:
ProductKey key = new ProductKey(tenantId, "BOOK-001");
Optional<Product> product = repository.findById(key);
~~~

Here `tenantId` is a `UUID` authenticated from the caller's context. Spring Data Cassandra maps `ProductKey` to the composite partition key; `findById` supplies both components, matching the table.

**Boundary of responsibilities:** the repository executes CQL and maps rows to entities, while SKU normalization, tenant authorization, and deciding whether a product code can change remain in the business layer.

## 5. UUID: technical ID independent of name and creation time

Suppose orders have an `external_order_no` supplied by buyers or partners. That code may collide across systems or change format. Using `order_id uuid` as a technical ID gives the system a stable identifier.

~~~sql
CREATE TABLE orders_by_id (
    tenant_id uuid,
    order_id uuid,
    external_order_no text,
    created_at timestamp,
    status text,
    PRIMARY KEY ((tenant_id, order_id))
);
~~~

The key is the **pair** `(tenant_id, order_id)`; `order_id` alone is insufficient to query this table without `tenant_id`.

~~~java
import java.util.UUID;

UUID orderId = UUID.randomUUID(); // UUID v4 in Java.
// Generate once when creating the order and persist with the business operation.
// Reuse that exact orderId when retrying the same request.
~~~

UUID v4 fits when multiple services generate IDs independently without calling a centralized sequence allocator. When the ID is a partition key (or part of one) and values are well distributed, Cassandra can spread load across tokens better than a sequential key concentrating into very few partitions.

However:

- `uuid` **does not express creation order**. Never use `ORDER BY order_id` in place of `ORDER BY created_at`; Cassandra also disallows arbitrary ordering on non-clustering columns.
- UUIDs **do not solve every query**. To list the newest orders by tenant/month, consider an `orders_by_tenant_month` table with a `created_at` or `timeuuid` clustering key.
- UUIDs have extremely low collision probability, yet **are not database-enforced uniqueness guarantees**. Row-level uniqueness depends on the full primary key; if you need "create only if absent", design explicit checks and appropriate atomic compare-and-set.
- A random UUID is an **identifier**, not a secret. Do not treat an unguessable UUID in a URL as authorization; always enforce tenant and caller access checks.

### 5.1. UUID in entity mapping

For a table with a single UUID as partition key:

~~~sql
CREATE TABLE users_by_id (
    user_id uuid PRIMARY KEY,
    display_name text
);
~~~

Spring Data Cassandra can map it directly:

~~~java
import java.util.UUID;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("users_by_id")
public class UserById {
    @PrimaryKey("user_id")
    private UUID userId;

    private String displayName;

    public UserById() {}
    // Add constructors and getters/setters.
}

public interface UserRepository
        extends CassandraRepository<UserById, UUID> {
}
~~~

Here `UUID` is the **entire primary key**, so `findById(userId)` queries the exact partition. In `orders_by_id`, the key has **two fields**, requiring `@PrimaryKeyClass` and a repository parameterized with that composite key type.

### 5.2. Order ID and external order number

A system may need both read paths:

~~~sql
-- Read by technical ID:
-- orders_by_id: PRIMARY KEY ((tenant_id, order_id))

CREATE TABLE order_id_by_external_no (
    tenant_id uuid,
    external_order_no text,
    order_id uuid,
    PRIMARY KEY ((tenant_id, external_order_no))
);
~~~

The `order_id_by_external_no` table is a **secondary lookup table**, returning `order_id` to read primary data. If an external number can change or be reused, define a policy for deleting/updating old mappings. If business rules require external numbers to be unique within a tenant, enforce conflict control at creation time rather than relying on a plain `SELECT` followed by `INSERT`.

## 6. timeuuid: using time to organize an event stream

`timeuuid` is a version-1 UUID containing a timestamp component. Cassandra compares `timeuuid` values in an order aligned with their embedded timestamp, making a single event ID both **distinguish rows** and **act as a sort key approximating generation time**.

Example event log table:

~~~sql
CREATE TABLE events_by_device_day (
    device_id uuid,
    day_bucket date,
    event_id timeuuid,
    event_type text,
    payload text,
    PRIMARY KEY ((device_id, day_bucket), event_id)
) WITH CLUSTERING ORDER BY (event_id DESC);
~~~

To append an event:

~~~sql
INSERT INTO events_by_device_day
    (device_id, day_bucket, event_id, event_type, payload)
VALUES
    (?, ?, now(), 'TEMPERATURE_ALERT', ?);
~~~

The CQL `now()` function generates a fresh **timeuuid** at execution time. It fits an event emitted right at write time, but carries a major trade-off: **re-executing an INSERT with `now()` generates a new ID**, easily creating two rows for one business event on retries.

In practice, many systems should generate the ID **once at the application layer** and reuse it across all write attempts:

~~~java
import java.util.UUID;
import com.datastax.oss.driver.api.core.uuid.Uuids;

UUID eventId = Uuids.timeBased(); // UUID v1 for a CQL timeuuid column.
// Persist eventId in the message/request before retrying.
~~~

`Uuids.timeBased()` belongs to Cassandra Java Driver 4. With other drivers/versions, check the corresponding timeuuid generation API; never insert `UUID.randomUUID()` (typically v4) into a CQL `timeuuid` column.

### 6.1. Querying the newest events

~~~sql
SELECT event_id, event_type, payload
FROM events_by_device_day
WHERE device_id = ?
  AND day_bucket = '2026-11-25'
LIMIT 50;
~~~

Because `event_id` is a clustering column ordered `DESC`, the leading rows in the partition correspond to **newer timeuuids**. `LIMIT 50` helps avoid reading the entire day's history.

CQL also provides `minTimeuuid`/`maxTimeuuid` functions to construct **boundary values** for time-range queries:

~~~sql
SELECT event_id, event_type
FROM events_by_device_day
WHERE device_id = ?
  AND day_bucket = '2026-11-25'
  AND event_id >= minTimeuuid('2026-11-25 09:00:00+0000')
  AND event_id <  minTimeuuid('2026-11-25 10:00:00+0000');
~~~

This represents the **[09:00, 10:00)** UTC interval within a single partition. Values produced by `minTimeuuid`/`maxTimeuuid` are for **boundary comparisons**, not for inserting as actual row IDs.

### 6.2. timeuuid does not replace business event time

At least three timestamps should be distinguished:

| Timestamp | Meaning | When can they diverge? |
|---|---|---|
| **Event time** | When the event actually occurred | Device sends late or backfills historical data |
| **ID generation time** | When the timeuuid was created | Retries, pipelines, clock skew on the ID generator |
| **Write time** | When Cassandra receives/writes the mutation | Network queues, cluster load, retries |

If a device records an event at 09:00 but uploads it at 11:00, a `timeuuid` generated at 11:00 orders it alongside 11:00 events. To display accurately by **event time**, use an `event_time timestamp` column as the clustering key (along with `event_id` to avoid collisions when multiple events share a timestamp), and keep a separate UUID as the identifier.

~~~sql
CREATE TABLE events_by_device_event_time (
    device_id uuid,
    day_bucket date,
    event_time timestamp,
    event_id uuid,
    event_type text,
    PRIMARY KEY ((device_id, day_bucket), event_time, event_id)
) WITH CLUSTERING ORDER BY (event_time DESC, event_id ASC);
~~~

`timeuuid` is useful for **ordering by ID generation time**, yet does not guarantee strict causal ordering across machines or datacenters: clocks can skew, events arrive late, and different ID generators do not share one unified logical clock. If business logic requires strict ordering, design an allocated and controlled sequence/version.

## 7. timeuuid in Spring Data Cassandra

The Java Driver represents both CQL `uuid` and `timeuuid` via `java.util.UUID`; the **CQL column type in the schema** enforces the UUID version constraint. In Spring Data Cassandra, a composite key with a `timeuuid` clustering column can be mapped as:

~~~java
import java.io.Serializable;
import java.time.LocalDate;
import java.util.UUID;
import org.springframework.data.cassandra.core.cql.Ordering;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyClass;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyType;

@PrimaryKeyClass
public class DeviceEventKey implements Serializable {
    @PrimaryKeyColumn(name = "device_id", ordinal = 0,
            type = PrimaryKeyType.PARTITIONED)
    private UUID deviceId;

    @PrimaryKeyColumn(name = "day_bucket", ordinal = 1,
            type = PrimaryKeyType.PARTITIONED)
    private LocalDate dayBucket;

    @PrimaryKeyColumn(name = "event_id", ordinal = 2,
            type = PrimaryKeyType.CLUSTERED, ordering = Ordering.DESCENDING)
    private UUID eventId;

    public DeviceEventKey() {}
    // Add constructors, getters/setters, and equals/hashCode
    // covering all three components before using in an application.
}
~~~

Entity and repository:

~~~java
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;
import org.springframework.data.cassandra.repository.CassandraRepository;
import org.springframework.data.cassandra.repository.Query;

@Table("events_by_device_day")
public class DeviceEvent {
    @PrimaryKey
    private DeviceEventKey id;

    @Column("event_type")
    private String eventType;

    @Column("payload")
    private String payload;

    public DeviceEvent() {}
    // Add constructors and getters/setters.
}

public interface DeviceEventRepository
        extends CassandraRepository<DeviceEvent, DeviceEventKey> {

    @Query("SELECT * FROM events_by_device_day " +
           "WHERE device_id = ?0 AND day_bucket = ?1 LIMIT 50")
    java.util.List<DeviceEvent> findRecent(UUID deviceId, LocalDate dayBucket);
}
~~~

The snippet shows mapping structure and query path; add accessors/constructors and `UUID`/`LocalDate` imports in real files. CQL criteria pass through **the full partition key** before Cassandra returns rows in clustering order.

With `CassandraTemplate`, the same query can be written:

~~~java
import org.springframework.data.cassandra.core.query.Criteria;
import org.springframework.data.cassandra.core.query.Query;

// Inside a service injecting CassandraTemplate template:
Query query = Query.query(Criteria.where("device_id").is(deviceId))
        .and(Criteria.where("day_bucket").is(dayBucket))
        .limit(50);

List<DeviceEvent> result = template.select(query, DeviceEvent.class);
~~~

Here `deviceId` is `UUID`, `dayBucket` is `LocalDate`, and `List` is from `java.util`. Repositories and templates provide two ways to express queries; neither alters how Cassandra determines partitions.

When reading many rows, use **paging state** via the appropriate repository/template/driver paging API instead of returning an unbounded list. Across multiple days, query multiple `(device_id, day_bucket)` partitions and merge results; one partition's paging state does not become a valid cursor for another day's partition.

## 8. Pitfalls when choosing a partition key

### 8.1. A unique identifier does not guarantee good load distribution

Suppose every read uses:

~~~sql
SELECT *
FROM events_by_device_day
WHERE device_id = ?
  AND day_bucket = ?;
~~~

Even if `device_id` is a UUID and devices are evenly spread, a single device emitting millions of events on the same day can create a **hot/large partition**. Device UUID uniqueness does not shrink the row count inside partition `(device_id, day_bucket)`.

Potential fixes include hourly buckets, deterministic sharding, or changing the query design:

~~~sql
CREATE TABLE events_by_device_hour (
    device_id uuid,
    hour_bucket text,
    event_id timeuuid,
    event_type text,
    PRIMARY KEY ((device_id, hour_bucket), event_id)
) WITH CLUSTERING ORDER BY (event_id DESC);
~~~

Hourly buckets cap how long one partition accumulates data, yet do not guarantee every partition stays small: an extremely hot device can still write too many events in one hour. Adding shards improves write spread, but forces fan-out on reads and chronological merging.

### 8.2. Choosing a low-cardinality key causes hotspots

Bad example for a large event table:

~~~sql
CREATE TABLE events_by_status (
    status text,
    event_id timeuuid,
    payload text,
    PRIMARY KEY (status, event_id)
);
~~~

`status` has only a handful of values such as `OPEN` and `CLOSED`. A common status can grow a massive partition. Nor is it partitioned by tenant or time. Start from real queries and consider `(tenant_id, status, day_bucket, shard)` when bounded-scope status queries are needed; sharding carries its own read cost and is not needed on every table by default.

### 8.3. Do not confuse row uniqueness with cross-table relationships

Cassandra ensures mutations to the same primary key merge under Cassandra's write rules; it does **not** automatically guarantee an external code exists in only one table or that simultaneous updates across multiple partitions form an ACID transaction.

If multiple writers might register the same SKU or external order number concurrently, you may need a conditional write:

~~~sql
INSERT INTO order_id_by_external_no
    (tenant_id, external_order_no, order_id)
VALUES (?, ?, ?)
IF NOT EXISTS;
~~~

`IF NOT EXISTS` is a **lightweight transaction (LWT)**, enabling a conditional operation on the target row/partition to prevent "read absent, then both write" race conditions. LWTs incur extra cost and do not create multi-table transactions. The application must inspect the statement's **[applied]** outcome, distinguish already-existing codes from ambiguous timeouts, and apply appropriate reconciliation workflows.

### 8.4. ID generation timing and retries

| ID generation approach | Retrying the same event | Consequence |
|---|---|---|
| `UUID.randomUUID()` inside each retry call | Generates a new ID if code re-runs | Can create business-level duplicate records |
| `Uuids.timeBased()` at start of each attempt | Generates a new timeuuid | Can insert an extra row at a newer timestamp |
| Generate ID once, store in request/event, and reuse | Reuses the exact primary key | Foundation for key-idempotent writes; still manage payload/versioning |
| Call `now()` directly in CQL on retries | Cassandra generates a new timeuuid every time | Unsafe for events needing business-level exactly-once semantics |

A request with its own idempotency key and execution state may be required if the system needs **a business action applied only once**. Keeping the same UUID avoids creating extra keys, yet is insufficient on its own for handling all contention, out-of-order version updates, or multiple projections.

## 9. Rules for choosing keys by API requirement

| Business question | Identifier to consider | Table/key design | Notes |
|---|---|---|---|
| Look up product by tenant SKU | Business key `(tenant_id, sku)` | `PRIMARY KEY ((tenant_id, sku))` | SKU normalization, code changes |
| Look up user by technical ID | UUID v4 | `PRIMARY KEY (user_id)` | No chronological ordering |
| Look up order by ID within tenant | UUID v4 + tenant | `PRIMARY KEY ((tenant_id, order_id))` | API must supply tenant ID |
| Look up order by partner-supplied code | Lookup business key → UUID | Separate `order_id_by_external_no` table | Handle race conditions and mapping updates |
| 50 latest events for a device in a day | timeuuid as clustering column | `PRIMARY KEY ((device_id, day_bucket), event_id)` | Ordered by ID generation time |
| Late-arriving events ordered by occurrence time | UUID + business `timestamp` | `PRIMARY KEY ((device_id, day), event_time, event_id)` | ID generation time differs from event time |
| Monthly report across all events | Not solved by changing ID type | Summary table or analytics engine | Avoid scanning too many partitions |

A useful decision flow:

~~~mermaid
flowchart TD
    A[Read query contract] --> B{Is there a stable, scope-unique business code?}
    B -->|Yes| C[Evaluate business key + tenant scope]
    B -->|No| D[Choose technical UUID]
    C --> E{Need to list multiple rows chronologically?}
    D --> E
    E -->|No| F[Design lookup table with exact partition key]
    E -->|Yes| G{Is order by ID generation time or business event time?}
    G -->|ID generation time| H[timeuuid as clustering key]
    G -->|Event time| I[timestamp + tie-breaker UUID]
    H --> J[Choose bucket, paging, check hot partitions]
    I --> J
    F --> K[Benchmark queries, uniqueness, and update cost]
    J --> K
~~~

## 10. Consistency and performance related to keys

### 10.1. Choose consistency level by requirement, not by ID type

`LOCAL_ONE` or `LOCAL_QUORUM` sets the replica acknowledgment requirement in the local datacenter for a given operation, depending on replication configuration. They do not change whether a `uuid` is random or a `timeuuid` embeds a timestamp; nor do they merge multiple access tables into a single atomic transaction.

If `orders_by_id` and `order_id_by_external_no` are written in two separate statements, readers may momentarily observe data in one table before the other is updated. Design synchronization, retries, idempotency, and reconciliation to match the required business consistency.

### 10.2. Monitor row counts, write rates, and pagination

There is no fixed "safe row-count threshold" for all partitions. Measure against row sizes, write throughput, node capacity, and SLAs. Metrics to watch include:

- Partition size and distribution: median, largest partitions, and hot keys.
- `p50/p95/p99` latency for single-partition reads and multi-partition fan-out.
- Timeouts, in-flight requests, retries, heap/GC, and inter-node traffic.
- Tombstones from business key changes or moving rows between status tables.
- Page count read, fetch size, response payload size, and actual rows returned.

**Key insight:** choosing random UUIDs for row IDs only helps spread load if the UUID participates in the partition key appropriately. If the partition key is fixed on a hot `device_id`, changing the clustering column from `uuid` to `timeuuid` **does not split the partition**.

## 11. Case study exercise

A logistics platform receives these requirements:

1. Look up a package by partner-provided `tracking_no`. Codes may collide across partners.
2. Look up a package by a technical ID that stays unchanged even if the partner updates the tracking number.
3. Display the 100 most recent barcode scans of a package in a day.
4. Sensors may upload a 10:00 scan at 13:00; the UI must sort by **actual scan time**.
5. A partner sends the same event three times due to network timeouts.

**Suggested solution:**

1. Lookup path by `(partner_id, tracking_no)`; normalize codes and handle conflicts per business rules.
2. Generate `package_id uuid` once; `packages_by_id` holds primary data, while a tracking-number lookup table holds the mapping.
3. If viewing by event emission/write time, use `PRIMARY KEY ((package_id, day_bucket), event_id)` with `event_id timeuuid` and `DESC`; monitor for oversized partitions.
4. Use `scan_time timestamp` as the clustering column, adding `event_id uuid` to distinguish multiple events at the same timestamp. A timeuuid generated at 13:00 does not reflect a 10:00 event.
5. Generate and preserve a stable `event_id` across retries; add idempotency and reconciliation when prior write outcomes are uncertain.

### Self-check

1. Why doesn't a `PRIMARY KEY ((tenant_id, sku))` table automatically support listing all products by `tenant_id`?
2. Can a UUID v4 be inserted directly into a `timeuuid` column?
3. Does making `event_id timeuuid` a regular column enable `ORDER BY event_id DESC`?
4. Why does changing an SKU inside a primary key require a new row and handling the old row?
5. Why can calling `UUID.randomUUID()` again on retries produce business-level duplicate data?

**Short answers:** (1) missing the `sku` partition key component; (2) no, `timeuuid` requires UUID v1; (3) no, query ordering depends on clustering columns; (4) primary keys are immutable at their storage location; (5) each retry gets a new key, so Cassandra treats it as a distinct row.

## 12. Checklist when designing Cassandra identifiers

- [ ] Clearly defined business keys, technical IDs, and required queries.
- [ ] Distinguished **full primary key**, **partition key**, and **clustering columns**.
- [ ] Business codes have a clear uniqueness scope, normalization rules, and change policy.
- [ ] Distinguished CQL `uuid` (can store multiple UUID versions, typically v4 for random IDs) from `timeuuid` (requires valid UUID v1).
- [ ] Clarified whether ordering follows **ID generation time** or **business event time**.
- [ ] Every query returns bounded data; buckets/paging are applied where needed.
- [ ] IDs stay stable across retries; uniqueness/LWT needs are identified if applicable.
- [ ] Evaluated hot partitions, duplicated data across access tables, TTL/tombstones, and consistency.
- [ ] Tested query patterns with representative data and measured p95/p99 alongside partitions touched.

## References

- [Apache Cassandra — Data Modeling](https://cassandra.apache.org/doc/latest/cassandra/developing/data-modeling/index.html).
- [Apache Cassandra — CQL Types](https://cassandra.apache.org/doc/latest/cassandra/developing/cql/types.html).
- [Apache Cassandra — CQL Functions](https://cassandra.apache.org/doc/latest/cassandra/developing/cql/functions.html).
- [Spring Data Cassandra — Object Mapping](https://docs.spring.io/spring-data/cassandra/reference/cassandra/object-mapping.html).
- [Spring Data Cassandra — Repository Query Methods](https://docs.spring.io/spring-data/cassandra/reference/cassandra/repositories/query-methods.html).
- [Spring Data Cassandra — CassandraTemplate](https://docs.spring.io/spring-data/cassandra/reference/cassandra/template.html).
