# @PrimaryKeyClass and Composite Key Classes in Spring Data Cassandra

In **Spring Data Cassandra**, many tables require more than one column to determine data placement and ordering. In such cases, instead of marking a single `UUID` field with `@PrimaryKey`, we can create a **composite key class** using `@PrimaryKeyClass`, describe each component with `@PrimaryKeyColumn`, and embed that key class in the entity. This mapping must accurately reflect the `PRIMARY KEY` designed in CQL.

This lesson belongs to the **Entity Mapping** chapter of the **SPRING_DATA_CASSANDRA** module. The topic focuses on composite key structure, entity mapping, repositories, `CassandraTemplate`, and CQL queries. We will also examine how partition keys, clustering keys, consistency, paging, and load distribution affect distributed data design.

After this lesson, you will be able to:

1. Distinguish **partition keys**, **clustering columns**, and the **full primary key**.
2. Use `@PrimaryKeyClass` and `@PrimaryKeyColumn` to map a multi-component CQL key.
3. Implement `equals()`/`hashCode()` properly for a key object, and create an entity and repository using the matching ID type.
4. Write partition-key queries and explain why other queries require dedicated access tables.
5. Identify annotation pitfalls, key changes, paging issues, and hot partitions before going to production.

## 1. How Does Cassandra Understand Composite Keys?

Consider a product requirement: "Display the 20 latest orders for **one customer** in **one month**, within **one tenant**". The table can be designed as follows:

~~~sql
CREATE TABLE orders_by_customer_month (
    tenant_id uuid,
    customer_id uuid,
    month_bucket date,
    created_at timestamp,
    order_id uuid,
    status text,
    total_amount decimal,
    PRIMARY KEY (
        (tenant_id, customer_id, month_bucket),
        created_at,
        order_id
    )
) WITH CLUSTERING ORDER BY (created_at DESC, order_id ASC);
~~~

In CQL, the inner parenthesized group `((tenant_id, customer_id, month_bucket))` is the **composite partition key**. The two columns `created_at` and `order_id` are **clustering columns**.

| Component | Role | What Is It Used For? |
|---|---|---|
| `tenant_id` | Partition key component, position 0 | Isolates tenants |
| `customer_id` | Partition key component, position 1 | Identifies the customer within the tenant |
| `month_bucket` | Partition key component, position 2 | Bounds data per partition by month |
| `created_at` | Clustering, position 0 | Orders entries by descending timestamp |
| `order_id` | Clustering, position 1 | Distinguishes two orders with the same timestamp and enforces deterministic ordering |
| `status`, `total_amount` | Regular columns | Store business data; do not participate in primary-key routing |

With this design, Cassandra uses the **entire partition key** to compute the token and locate replicas. Inside a partition, rows are sorted by the clustering columns. Together, all five key columns form the **unique identifier of a row** in the table.

~~~text
Partition (tenant=A, customer=C1, month=2026-11)
    created_at DESC              order_id       status
    2026-11-25T09:12:00Z         O-103          PAID
    2026-11-25T08:20:00Z         O-102          NEW
    2026-11-24T17:00:00Z         O-101          PAID

Partition (tenant=A, customer=C1, month=2026-10)
    ... rows from other months ...

Partition (tenant=A, customer=C2, month=2026-11)
    ... another customer ...
~~~

The diagram above uses short IDs for readability; the actual CQL type of `order_id` is `uuid`.

**Important distinction:** a "composite key" can mean multiple **partition key** columns, multiple **clustering** columns, or a combination of both. The `@PrimaryKeyClass` name alone does not tell whether a field belongs to one group or the other; you must explicitly specify `PrimaryKeyType` for each field.

## 2. Distinguishing PRIMARY KEY Forms via CQL

| Definition | Partition Key | Clustering Columns | Suitable Query Path |
|---|---|---|---|
| `PRIMARY KEY (user_id)` | `user_id` | None | Look up one user by ID |
| `PRIMARY KEY (customer_id, created_at)` | `customer_id` | `created_at` | History by customer |
| `PRIMARY KEY ((tenant_id, sku))` | Pair `tenant_id, sku` | None | Look up one product by two codes |
| `PRIMARY KEY ((device_id, day_bucket), event_time, event_id)` | Pair `device_id, day_bucket` | `event_time`, `event_id` | Device events by day/time |
| `PRIMARY KEY ((tenant_id, customer_id, month_bucket), created_at, order_id)` | First three components | Last two components | Latest orders for a customer in a month |

Two easily confused examples:

~~~sql
-- customer_id is the partition key; created_at is clustering.
PRIMARY KEY (customer_id, created_at)

-- Both customer_id and created_at are partition key components.
PRIMARY KEY ((customer_id, created_at))
~~~

These two forms have **very different** read paths. With the first form, you can read a customer's history chronologically inside one partition. With the second form, `created_at` participates in locating the partition, so a query supplying only `customer_id` lacks part of the partition key.

In this lesson, we use `orders_by_customer_month` because it forces us to map **both a composite partition key and clustering columns**.

## 3. How Does @PrimaryKeyClass Define the Key Object?

`@PrimaryKeyClass` is placed on a **Java type** representing the fields that participate in the primary key. The fields of this class are annotated with `@PrimaryKeyColumn`, where:

- `name`: the corresponding CQL column name.
- `type = PrimaryKeyType.PARTITIONED`: the field is a partition key component.
- `type = PrimaryKeyType.CLUSTERED`: the field is a clustering column.
- `ordinal`: the field's position **relative to the other primary key columns**; in this example numbered sequentially from the first partition key column to the last clustering column.
- `ordering = Ordering.DESCENDING` or `Ordering.ASCENDING`: clustering direction when describing the schema.

Key object for the orders table:

~~~java
package example.orders.cassandra;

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
public class OrderByCustomerMonthKey implements Serializable {

    private static final long serialVersionUID = 1L;

    @PrimaryKeyColumn(name = "tenant_id", ordinal = 0,
            type = PrimaryKeyType.PARTITIONED)
    private UUID tenantId;

    @PrimaryKeyColumn(name = "customer_id", ordinal = 1,
            type = PrimaryKeyType.PARTITIONED)
    private UUID customerId;

    @PrimaryKeyColumn(name = "month_bucket", ordinal = 2,
            type = PrimaryKeyType.PARTITIONED)
    private LocalDate monthBucket;

    @PrimaryKeyColumn(name = "created_at", ordinal = 3,
            type = PrimaryKeyType.CLUSTERED,
            ordering = Ordering.DESCENDING)
    private Instant createdAt;

    @PrimaryKeyColumn(name = "order_id", ordinal = 4,
            type = PrimaryKeyType.CLUSTERED,
            ordering = Ordering.ASCENDING)
    private UUID orderId;

    public OrderByCustomerMonthKey() {
    }

    public OrderByCustomerMonthKey(
            UUID tenantId, UUID customerId, LocalDate monthBucket,
            Instant createdAt, UUID orderId) {
        this.tenantId = tenantId;
        this.customerId = customerId;
        this.monthBucket = monthBucket;
        this.createdAt = createdAt;
        this.orderId = orderId;
    }

    public UUID getTenantId() { return tenantId; }
    public void setTenantId(UUID tenantId) { this.tenantId = tenantId; }

    public UUID getCustomerId() { return customerId; }
    public void setCustomerId(UUID customerId) { this.customerId = customerId; }

    public LocalDate getMonthBucket() { return monthBucket; }
    public void setMonthBucket(LocalDate monthBucket) {
        this.monthBucket = monthBucket;
    }

    public Instant getCreatedAt() { return createdAt; }
    public void setCreatedAt(Instant createdAt) {
        this.createdAt = createdAt;
    }

    public UUID getOrderId() { return orderId; }
    public void setOrderId(UUID orderId) { this.orderId = orderId; }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof OrderByCustomerMonthKey)) return false;
        OrderByCustomerMonthKey that = (OrderByCustomerMonthKey) other;
        return Objects.equals(tenantId, that.tenantId)
                && Objects.equals(customerId, that.customerId)
                && Objects.equals(monthBucket, that.monthBucket)
                && Objects.equals(createdAt, that.createdAt)
                && Objects.equals(orderId, that.orderId);
    }

    @Override
    public int hashCode() {
        return Objects.hash(
                tenantId, customerId, monthBucket, createdAt, orderId);
    }
}
~~~

Here `ordinal` runs **contiguously from 0 to 4 across the entire primary key**: the three `PARTITIONED` components take 0, 1, 2; the two `CLUSTERED` columns take 3, 4. `PrimaryKeyType` separates the two groups, while `ordinal` describes the relative position among **all** key columns. Spring Data uses this metadata to order columns in `PRIMARY KEY`; clustering columns additionally receive `CLUSTERING ORDER BY`.

### 3.1. Why Are Constructors and equals/hashCode Needed?

A key class is a **value object**: two instances with the same five components must be treated as the same key under Java semantics. Overriding `equals()` and `hashCode()` ensures comparisons, storage in a `Set`, or use as a `Map` key work as expected; some framework/cache mechanisms also rely on these semantics.

A no-arg constructor and accessors facilitate Spring Data's materialization/binding process, especially with standard field/property mapping. Constructor mapping or immutable structures supported by your running Spring Data version can also be used, but should be verified in practice. The snippet above prioritizes a clear, broadly compatible structure.

Key comparison semantics in Java must also be compatible with the CQL types. For instance, Cassandra's `timestamp` has **millisecond** precision; if an `Instant` source has nanoseconds, normalize to milliseconds before building the key to avoid two Java objects being treated as unequal while writing the same CQL timestamp value.

**Do not mutate a key after inserting it into a `HashMap` or `HashSet`**: changing a field that affects `hashCode()` leads to unpredictable behavior. In production applications, an immutable key class can be a good choice if mapped properly; once a row is written, changing the primary key in Cassandra terms means writing a new row and handling the old one.

### 3.2. Key Values Must Have Stable Semantics

The `OrderByCustomerMonthKey` object contains `createdAt` and `orderId`. If the application calls `UUID.randomUUID()` on every retry or sets `createdAt = Instant.now()` per attempt, the **entire primary key changes** and Cassandra may create an extra row for the same business action.

Generate the business ID and timestamp **once**, persist them with the request/event or at the authoritative source, and reuse them across retries. Every primary key field must have a valid, non-`null` value when writing.

## 4. Placing the Key Class into the Entity with @PrimaryKey

`@PrimaryKeyClass` only describes the key type. To tell Spring Data that an entity uses that key type, place `@PrimaryKey` on **one field of the entity**:

~~~java
package example.orders.cassandra;

import java.math.BigDecimal;

import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("orders_by_customer_month")
public class OrderByCustomerMonth {

    @PrimaryKey
    private OrderByCustomerMonthKey id;

    @Column("status")
    private String status;

    @Column("total_amount")
    private BigDecimal totalAmount;

    public OrderByCustomerMonth() {
    }

    public OrderByCustomerMonth(
            OrderByCustomerMonthKey id,
            String status, BigDecimal totalAmount) {
        this.id = id;
        this.status = status;
        this.totalAmount = totalAmount;
    }

    public OrderByCustomerMonthKey getId() { return id; }
    public void setId(OrderByCustomerMonthKey id) { this.id = id; }

    public String getStatus() { return status; }
    public void setStatus(String status) { this.status = status; }

    public BigDecimal getTotalAmount() { return totalAmount; }
    public void setTotalAmount(BigDecimal totalAmount) {
        this.totalAmount = totalAmount;
    }
}
~~~

With this mapping:

- `@Table("orders_by_customer_month")` binds the entity to the CQL table.
- `@PrimaryKey` indicates that `id` is the **object holding the full primary key**; there is no need to add `@Column` on `id`.
- `@PrimaryKeyColumn` on the key class determines the physical columns `tenant_id`, `customer_id`, `month_bucket`, `created_at`, `order_id`.
- `status` and `total_amount` are regular columns that can be updated without moving the row to a different key.

The Java types commonly used here map to Cassandra as follows:

| Java | CQL | Role |
|---|---|---|
| `UUID` | `uuid` | Identifiers for tenant, customer, and order |
| `LocalDate` | `date` | First day of the month, representing the month bucket |
| `Instant` | `timestamp` | Order creation timestamp |
| `String` | `text` | Status |
| `BigDecimal` | `decimal` | Monetary amount with decimal precision |

`monthBucket` uses `LocalDate.of(year, month, 1)` so all requests in the same month produce the exact **same bucket value**. Keep bucket representation consistent across writers, readers, and backfill queries. `Instant` values should be interpreted in UTC when stored and formatted in the appropriate business time zone for display.

## 5. Writing and Reading with CassandraRepository

For an entity with a composite key, the repository's ID type parameter must be the **composite key class**, not a standalone `UUID`:

~~~java
package example.orders.cassandra;

import org.springframework.data.cassandra.repository.CassandraRepository;

public interface OrdersByCustomerMonthRepository
        extends CassandraRepository<
                OrderByCustomerMonth, OrderByCustomerMonthKey> {
}
~~~

Creating an order row:

~~~java
UUID tenantId = UUID.fromString(
        "82d9ca7e-6141-43e2-a3ad-0410427a5177");
UUID customerId = UUID.fromString(
        "b8e2ecf5-6844-4da7-bbf3-c5bb47ff8183");
UUID orderId = UUID.randomUUID();
Instant createdAt = Instant.parse("2026-11-25T09:00:00Z");

OrderByCustomerMonthKey key = new OrderByCustomerMonthKey(
        tenantId,
        customerId,
        LocalDate.of(2026, 11, 1),
        createdAt,
        orderId
);

OrderByCustomerMonth order = new OrderByCustomerMonth(
        key, "PAID", new BigDecimal("125000.00"));

repository.save(order);
~~~

This example sits inside a service with `OrdersByCustomerMonthRepository repository`; import `UUID`, `Instant`, `LocalDate`, and `BigDecimal`. `save` uses Cassandra's upsert semantics for the same primary key. It is not a built-in mechanism to guarantee uniqueness of a **business** order code across tables: if uniqueness is required, design dedicated enforcement, such as conditional writes/LWT on the appropriate key.

Reading a single row by its full primary key:

~~~java
Optional<OrderByCustomerMonth> saved = repository.findById(key);
~~~

`findById(key)` supplies both the partition key and the clustering columns. If you **only know `orderId`**, you **do not have enough of the key** to call `findById` on this table. You usually need a lookup table like `orders_by_id` with a suitable key; do not turn a repository method into a full-table scan.

### 5.1. Querying a List by Partition Key Without the Full Row Key

To serve the API "20 latest orders for a customer in the month", a sensible CQL query is:

~~~sql
SELECT tenant_id, customer_id, month_bucket,
       created_at, order_id, status, total_amount
FROM orders_by_customer_month
WHERE tenant_id = ?
  AND customer_id = ?
  AND month_bucket = ?
LIMIT 20;
~~~

This is a **single-partition** query: it only needs all three partition key components. You do not need `created_at` and `order_id` because you want a list of multiple rows in the pre-designed clustering order.

Repositories support declaring custom methods:

~~~java
import java.time.LocalDate;
import java.util.List;
import java.util.UUID;
import org.springframework.data.cassandra.repository.Query;

public interface OrdersByCustomerMonthRepository
        extends CassandraRepository<
                OrderByCustomerMonth, OrderByCustomerMonthKey> {

    @Query("SELECT * FROM orders_by_customer_month "
         + "WHERE tenant_id = ?0 AND customer_id = ?1 "
         + "AND month_bucket = ?2 LIMIT 20")
    List<OrderByCustomerMonth> findRecent(
            UUID tenantId, UUID customerId, LocalDate monthBucket);
}
~~~

`LIMIT 20` is an illustrative cap. In real systems, APIs typically bound the page size within an allowed range and continue pagination rather than always loading a large set.

## 6. Same Query via CassandraTemplate

`CassandraTemplate`/`CassandraOperations` lets you build queries using `Query` and `Criteria` objects. Conditions must still respect Cassandra's partition key structure:

~~~java
import java.time.LocalDate;
import java.util.List;
import java.util.UUID;

import org.springframework.data.cassandra.core.CassandraOperations;
import org.springframework.data.cassandra.core.query.Criteria;
import org.springframework.data.cassandra.core.query.Query;

// Method in service; CassandraOperations is injected.
public List<OrderByCustomerMonth> findRecent(
        UUID tenantId, UUID customerId, LocalDate monthBucket,
        CassandraOperations operations) {
    Query query = Query.query(Criteria.where("tenant_id").is(tenantId))
            .and(Criteria.where("customer_id").is(customerId))
            .and(Criteria.where("month_bucket").is(monthBucket))
            .limit(20);

    return operations.select(query, OrderByCustomerMonth.class);
}
~~~

In a real application, `tenantId` should come from the authenticated context, and access to `customerId` must be authorized before querying. The snippet above illustrates a method placed **inside a service**, not a standalone class.

To read a single row, you can use:

~~~java
OrderByCustomerMonth row =
        operations.selectOneById(key, OrderByCustomerMonth.class);
// No row found: may return null.
~~~

Repositories, templates, and direct CQL all send queries to Cassandra through the driver. No abstraction automatically fixes a `WHERE` clause missing the partition key. When you need fine-grained control over statements, consistency, or paging, use the appropriate template/driver APIs without compromising the key design.

## 7. Clustering Columns, Sorting, and Range Queries

Because the table uses:

~~~sql
PRIMARY KEY (
    (tenant_id, customer_id, month_bucket),
    created_at,
    order_id
)
WITH CLUSTERING ORDER BY (created_at DESC, order_id ASC)
~~~

you can read orders in a month by creation time. A time-range query on the first clustering column:

~~~sql
SELECT *
FROM orders_by_customer_month
WHERE tenant_id = ?
  AND customer_id = ?
  AND month_bucket = ?
  AND created_at >= '2026-11-20T00:00:00+00:00'
  AND created_at <  '2026-11-26T00:00:00+00:00'
LIMIT 100;
~~~

This is an example query within **a single partition**, bounded on the first clustering column. For other queries, follow the clustering column order rules and the predicates supported by your CQL version. Do not arbitrarily filter on `order_id` without constraining preceding clustering columns.

`ORDER BY` in Cassandra is not equivalent to arbitrary sorting on any column in relational SQL:

- Do not use `ORDER BY total_amount DESC` on this table to sort by price; `total_amount` is a regular column.
- Do not expect a single query to automatically sort all orders across **multiple partitions** by time.
- You can reverse the clustering read direction according to CQL rules, though specific sort support still depends on the key definition.
- If the product requires "highest-value orders in the month", consider a **dedicated read table** clustered by amount with suitable partitioning, rather than loading all orders and sorting in the JVM.

If you need to support multiple distinct product queries, **one table per required read path** can fit Cassandra's model well; the application must then account for extra write cost and keeping projections in sync.

## 8. Paging with Composite Keys

Cassandra pagination uses a query's **paging state**. When a partition holds thousands of records, a small `LIMIT` only serves the first read; if the API needs subsequent pages, design a mechanism to pass the paging state (or an appropriate token) bound to the **exact same query and parameters**.

With Spring Data Cassandra, a repository can return `Slice<T>` for a query taking `Pageable`; use `CassandraPageRequest` to advance via paging state:

~~~java
import java.time.LocalDate;
import java.util.UUID;
import org.springframework.data.cassandra.core.query.CassandraPageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Slice;
import org.springframework.data.cassandra.repository.Query;

// Declared in OrdersByCustomerMonthRepository:
@Query("SELECT * FROM orders_by_customer_month "
     + "WHERE tenant_id = ?0 AND customer_id = ?1 "
     + "AND month_bucket = ?2")
Slice<OrderByCustomerMonth> findInMonth(
        UUID tenantId, UUID customerId,
        LocalDate monthBucket, Pageable pageable);

// Example in service:
Slice<OrderByCustomerMonth> first =
        repository.findInMonth(
                tenantId, customerId, monthBucket,
                CassandraPageRequest.first(20));

if (first.hasNext()) {
    Slice<OrderByCustomerMonth> second =
            repository.findInMonth(
                    tenantId, customerId, monthBucket,
                    first.nextPageable());
}
~~~

This snippet combines the **repository signature** and the **service call** to illustrate the flow; place them in their respective classes when implementing. Different versions of Spring Data Cassandra may differ in paging API details, so verify against your project's dependencies.

**Do not use `OFFSET 10000`-style skipping** to jump directly to an arbitrary offset as in many SQL databases. Paging state represents the progress of a specific query; do not reuse it when changing `tenant_id`, `customer_id`, the month, or the query itself. If an API needs to merge lists across multiple months, the application must manage paging **per partition** and handle the merge order.

## 9. Verifying Table Metadata and Mapping

After connecting to Cassandra and creating the table via your schema management workflow, you can inspect it in `cqlsh`:

~~~text
-- This is a cqlsh utility command:
DESCRIBE TABLE orders_by_customer_month;
~~~

Or read CQL metadata directly:

~~~sql
SELECT column_name, kind, position, type
FROM system_schema.columns
WHERE keyspace_name = 'learning_data'
  AND table_name = 'orders_by_customer_month';
~~~

In the example above, replace `learning_data` with your actual configured keyspace. Expected structural output:

| Column | `kind` | `position` | CQL type |
|---|---|---:|---|
| `tenant_id` | `partition_key` | 0 | `uuid` |
| `customer_id` | `partition_key` | 1 | `uuid` |
| `month_bucket` | `partition_key` | 2 | `date` |
| `created_at` | `clustering` | 0 | `timestamp` |
| `order_id` | `clustering` | 1 | `uuid` |
| `status` | `regular` | — | `text` |
| `total_amount` | `regular` | — | `decimal` |

Checking this order and these types catches mismatches when `ordinal`, `type`, or `@Column` annotations diverge from the actual schema. `@PrimaryKeyClass` describes the **Java mapping**, while the Cassandra table is the **physical schema** that must align with it.

### 9.1. `schema-action` Does Not Replace Migrations

A project might set `spring.cassandra.schema-action: CREATE_IF_NOT_EXISTS` in local/dev to generate tables from metadata; production usually sets `NONE` and relies on controlled CQL migrations. If the table already exists:

- Adding a `@PrimaryKeyColumn` or changing `ordinal` **does not transform** the old table into the new schema.
- Changing `PrimaryKeyType.PARTITIONED` to `CLUSTERED` alters how partitions are located; this usually requires a **new table + backfill**.
- Renaming a field inside the primary key does not cause Cassandra to rename the column or move data automatically.
- Recreating tables can cause data loss if a destructive schema action is enabled; never enable it outside authorized environments.

If a production primary key must change, the workflow typically involves designing the new table, rolling out dual-writes or projections, backfilling, reconciling, switching read paths, and dropping the old table only after verification.

## 10. Common Errors with @PrimaryKeyClass

| Symptom | Common Cause | How to Handle |
|---|---|---|
| `findById` does not accept the expected ID | Repository declares ID as `UUID` instead of the key class | Use `CassandraRepository<Entity, CompositeKey>` |
| Query by `customer_id` is rejected | Missing `tenant_id` and `month_bucket` from partition key | Provide the full partition key or build a suitable read table |
| Orders overwrite each other | Missing distinguishing clustering column, or reusing the full primary key | Add `order_id` to the key as designed and generate stable IDs |
| Read order differs from expectations | `ordering` or CQL clustering order is wrong | Cross-check `CLUSTERING ORDER BY` and annotations |
| Missing data in object on read | Java field name or CQL type mismatch | Check `@Column`, converters, and metadata |
| `null` key error on write | Not all primary key components were populated | Validate all key fields before `save` |
| `Map`/`Set` key lookup fails | Missing proper `equals/hashCode` or key mutated after use | Compare all components and do not mutate keys after use |
| Changed annotations but schema stayed the same | Table already exists with no migration | Update schema via migrations and backfill |
| Very large/hot partition | Partitioned by customer without bucketing, or one customer has skewed traffic | Design buckets/shards around actual distribution |
| `ALLOW FILTERING` slows queries | Filtering on a column outside the primary access path | Consider a suitable read model/index instead of scanning |

### 10.1. A Key Class Is Not Authorization Logic

For instance, `tenantId` is part of the partition key, but simply having this field in Java **does not enforce access control**. The endpoint must still verify that the caller is authorized to access that tenant. Never accept a tenant ID from the client and blindly trust it when building CQL.

### 10.2. Updating a Key Column Means Moving the Row

Suppose an order needs its `created_at` or `month_bucket` corrected. Since those values are part of the primary key, Cassandra cannot update them in place with a standard `UPDATE`. You must insert the row under the new key and clean up the old row, along with any related projections. Deletions create tombstones, so account for read overhead and TTL policies.

If creation time should not change by business rules, keep it immutable; if the product needs sorting by a frequently changing update timestamp, design an **access table keyed by update timestamp** rather than forcing changes to the clustering key of the existing table.

## 11. Connecting to Cassandra Consistency and Performance

`@PrimaryKeyClass` defines **how keys are mapped**; it does not directly control consistency levels. Choosing `LOCAL_ONE`, `LOCAL_QUORUM`, or another level belongs in the appropriate statement/driver/repository configuration, while replication belongs to the keyspace.

A read table like `orders_by_customer_month` may be chosen for fast list reads, while the application also maintains `orders_by_id` for single-order lookups. Writing to both tables requires **two mutations**, and readers may temporarily observe out-of-sync projections. Picking a higher consistency level per statement does not merge two tables into a single ACID transaction. You need idempotency, step-by-step error handling, and reconciliation mechanisms.

Metrics to monitor after deployment:

- **Partition size** and customers with disproportionately high order volume.
- **p50/p95/p99 latency** of monthly queries; timeouts, retries, and in-flight requests.
- **Tombstones** caused by deletions, key updates, or TTL policies.
- **Pages and rows read**, plus memory usage when merging results across months.
- **Write amplification** when a single order is written across multiple query-specific tables.

There is no single ideal partition size or page size for every system. Measure on representative data and enforce API bounds rather than assuming that using UUIDs or adding a month bucket eliminates all hot partitions.

## 12. Hands-On Exercise

A logistics system needs to store package barcode scan logs. The API requires:

~~~text
GET /packages/{packageId}/scans?day=2026-11-25&limit=50
~~~

Within a single day, it needs to fetch the 50 most recent scans for a specific package. A proposed table is:

~~~sql
CREATE TABLE package_scans_by_day (
    package_id uuid,
    scan_day date,
    scanned_at timestamp,
    scan_id uuid,
    hub_id uuid,
    scan_status text,
    PRIMARY KEY ((package_id, scan_day), scanned_at, scan_id)
) WITH CLUSTERING ORDER BY (scanned_at DESC, scan_id ASC);
~~~

**Tasks to complete:**

1. Create `PackageScanKey` annotated with `@PrimaryKeyClass`.
2. Mark `package_id` and `scan_day` as `PARTITIONED` with ordinals 0 and 1.
3. Mark `scanned_at` and `scan_id` as `CLUSTERED` with ordinals 2 and 3; set the timestamp column to `DESCENDING`.
4. Create `PackageScan` with `@PrimaryKey PackageScanKey id`, `@Column("hub_id")`, and `@Column("scan_status")`.
5. Create a repository extending `CassandraRepository<PackageScan, PackageScanKey>` with a CQL query method fetching 50 rows by `package_id`/`scan_day`.
6. Determine what must change if the product adds "find all scans in a day at a given `hub_id`".

Key declaration hint:

~~~java
@PrimaryKeyClass
public class PackageScanKey implements Serializable {
    @PrimaryKeyColumn(name = "package_id", ordinal = 0,
            type = PrimaryKeyType.PARTITIONED)
    private UUID packageId;

    @PrimaryKeyColumn(name = "scan_day", ordinal = 1,
            type = PrimaryKeyType.PARTITIONED)
    private LocalDate scanDay;

    @PrimaryKeyColumn(name = "scanned_at", ordinal = 2,
            type = PrimaryKeyType.CLUSTERED,
            ordering = Ordering.DESCENDING)
    private Instant scannedAt;

    @PrimaryKeyColumn(name = "scan_id", ordinal = 3,
            type = PrimaryKeyType.CLUSTERED,
            ordering = Ordering.ASCENDING)
    private UUID scanId;

    // Constructor, getters/setters, equals/hashCode across all four fields.
}
~~~

The snippet above is a **class outline**; add imports as in the main example and complete the methods before compiling. Question (6) can lead to an access table `package_scans_by_hub_day` partitioned by `(hub_id, scan_day)` and clustered by timestamp and `scan_id`, after considering high-traffic hubs, time buckets, or shards. You cannot simply add `findByHubId` to the existing table's repository and expect efficient queries.

### Self-Check Questions

1. Is `@PrimaryKeyClass` placed on the entity or on the type holding the key components?
2. How does `@PrimaryKeyColumn(type = PARTITIONED)` differ from `CLUSTERED`?
3. Why does the repository's `findById` need the entire `OrderByCustomerMonthKey`, whereas the monthly list query only needs the three partition key fields?
4. If two orders have the same `created_at` within a partition, which component distinguishes them?
5. Does changing the `ordinal` of `created_at` in Java automatically reorganize an existing populated Cassandra table?
6. Why cannot a paging state from November be reused for an October query?

**Short answers:** (1) on the key class; (2) partition determines placement, clustering determines row order within a partition; (3) one row requires the full primary key, whereas a partition of multiple rows only requires the partition key; (4) `order_id`; (5) no, changing keys requires migrations/a new table; (6) paging state is tied to a specific query and its parameters.

## 13. Checklist for Implementing Composite Keys

- [ ] Concrete business queries are defined before deciding on the primary key.
- [ ] Clear distinction between **composite partition key**, **clustering columns**, and the **full row key**.
- [ ] `@PrimaryKeyClass` contains the exact key columns, and `@PrimaryKeyColumn` declares accurate `name/type/ordinal/ordering`.
- [ ] The entity places `@PrimaryKey` on a field of the exact key class type.
- [ ] The repository declares its ID type as the composite key class, not a standalone UUID field.
- [ ] The key class has appropriate constructors/accessors and `equals/hashCode` over all key components.
- [ ] All key fields have valid values; business IDs and timestamps are reused on retries.
- [ ] Verified against the actual schema, CQL types, partition/clustering positions, and clustering order.
- [ ] CQL queries supply the full partition key; `ALLOW FILTERING` is not used as a default shortcut.
- [ ] Single-partition size is practically bounded, and APIs use paging and concurrency limits where needed.
- [ ] If the primary key changes, there is a plan for a new table/migration/backfill and consistency checks.
- [ ] Measured p95/p99, hot partitions, tombstones, and read/write costs on representative data.

## References

- [Spring Data Cassandra — Object Mapping](https://docs.spring.io/spring-data/cassandra/reference/cassandra/object-mapping.html).
- [Spring Data Cassandra — Repository Query Methods](https://docs.spring.io/spring-data/cassandra/reference/cassandra/repositories/query-methods.html).
- [Spring Data Cassandra — CassandraTemplate](https://docs.spring.io/spring-data/cassandra/reference/cassandra/template.html).
- [Spring Data Cassandra — Configuration](https://docs.spring.io/spring-data/cassandra/reference/cassandra/configuration.html).
- [Apache Cassandra — Data Modeling](https://cassandra.apache.org/doc/latest/cassandra/developing/data-modeling/index.html).
- [Apache Cassandra — CQL Data Definition](https://cassandra.apache.org/doc/latest/cassandra/developing/cql/ddl.html).
