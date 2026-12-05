# Mapping Composite Keys, Static Columns, UDTs, and Collections

This practice builds an order data store on **Apache Cassandra** using **Spring Data Cassandra**. You will create a table queried by tenant and month, define a **composite primary key**, use a **static column** for partition-wide information, map a **UDT** (*User-Defined Type*) for shipping addresses, and store a few small attributes using **collections** (`set`, `list`, `map`).

This exercise belongs to the **Practice** chapter of the **SPRING_DATA_CASSANDRA** module. The goal is not just to make entities persist and load: you need to understand exactly how data is partitioned, which values belong to the entire partition, why a UDT may require `frozen`, and when collections introduce query, row-size, or performance pitfalls. The implementation uses `@PrimaryKeyClass`, `@PrimaryKeyColumn`, `@UserDefinedType`, `@Table`, `CassandraRepository`, `CassandraTemplate`, and CQL.

## 1. Expected Outcomes

Upon completing this exercise, you will be able to:

1. Design a Cassandra table for the query **"fetch orders of a tenant within a month, newest first"** and distinguish partition keys from clustering columns.
2. Map a composite key to a Java class with proper `equals()` and `hashCode()`, and use it with `CassandraRepository`.
3. Write and read a **static column**, and demonstrate that updating a static value affects all rows in the same partition.
4. Define a UDT in CQL, map it with `@UserDefinedType`, and understand the impact of `frozen` on updates.
5. Map `set<text>`, `list<text>`, and `map<text,text>`, practice adding/modifying elements, and observe the risks of large collections.
6. Write queries with the full partition key, apply paging/row limits appropriately, and verify against a real Cassandra instance instead of only mocking repositories.

### Context

A multi-tenant order system has a **"November 2026 Orders"** screen. For each order, it needs to store:

- `tenant_id`, `month_bucket`, `created_at`, `order_id`;
- the tenant's display name for that monthly partition;
- the shipping address (street, city, postal code);
- a set of unique tags (`tags`);
- an ordered list of product SKUs (`item_skus`);
- a small map of extensible attributes (`attributes`).

The application needs to retrieve orders by **tenant + month**, sorted newest first. This is the **access pattern that dictates the key**. If later you need to look up a single order by `order_id` alone, you must design a corresponding read model/table or change the query contract; never assume Cassandra can scan the entire dataset efficiently like a relational database.

```text
GET /tenants/{tenantId}/orders?month=2026-11
                         |
                         v
              OrderQueryService
                         |
                         v
        OrderByTenantMonthRepository
                         |
                         v
       Partition (tenant_id, month_bucket)
          +---------------------------+
          | tenant_display_name static|
          +---------------------------+
          | created_at DESC, order_id |
          | shipping_address (UDT)    |
          | tags / item_skus / map    |
          +---------------------------+
```

In a real application, `tenantId` must come from the authenticated/authorized context or be verified against membership; placing the tenant in the partition key **does not automatically provide authorization**.

## 2. Practice Environment

The examples target **Java 17+, Spring Boot 3.x, Spring Data Cassandra 4.x**, and a compatible Cassandra instance. You need a running Cassandra instance (local/Docker/Testcontainers or lab environment), the `cqlsh` tool, and a connection to the right keyspace.

Basic Gradle dependencies (select versions via your Spring Boot BOM):

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-data-cassandra'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.testcontainers:junit-jupiter'
    testImplementation 'org.testcontainers:cassandra'
}
```

A typical connection configuration in `application.yml`:

```yaml
spring:
  cassandra:
    contact-points: 127.0.0.1
    port: 9042
    local-datacenter: datacenter1
    keyspace-name: practice_cassandra
    schema-action: none
```

The datacenter name, port, and keyspace must match your environment; `datacenter1` is just an example for a typical local cluster. Here, **the schema is created upfront via CQL**, so do not expect the application to auto-generate DDL. If Cassandra has authentication/TLS enabled, configure the driver and secrets per your environment requirements; never place real passwords in docs or source code.

In production, manage schemas through a migration/review workflow compatible with Cassandra. The `CREATE` statements in this lesson are for the practice environment only.

## 3. Creating the Keyspace, UDT, and Table with CQL

### 3.1. Lab Keyspace

In `cqlsh` on a single-node Cassandra instance for the lab:

```sql
CREATE KEYSPACE IF NOT EXISTS practice_cassandra
WITH replication = {
    'class': 'SimpleStrategy',
    'replication_factor': 1
};

USE practice_cassandra;
```

**Limitation:** `SimpleStrategy`/RF=1 is for learning and single-node functional testing. Multi-node/multi-datacenter production clusters typically need `NetworkTopologyStrategy` and an appropriate replication factor, followed by choosing consistency levels according to data and availability requirements. RF=1 cannot prove quorum or failover behavior.

### 3.2. UDT for Address

```sql
CREATE TYPE IF NOT EXISTS shipping_address (
    street      text,
    city        text,
    postal_code text
);
```

A UDT is a data type with fixed fields, suitable for a small **value object**. Unlike a separate table, a UDT has no partition key of its own and cannot be queried independently with `SELECT` like a table.

### 3.3. Table with Composite Key, Static Column, Frozen UDT, and Collections

```sql
CREATE TABLE IF NOT EXISTS orders_by_tenant_month (
    tenant_id           uuid,
    month_bucket        text,
    created_at          timestamp,
    order_id            uuid,

    tenant_display_name text static,
    shipping_address    frozen<shipping_address>,
    tags                set<text>,
    item_skus           list<text>,
    attributes          map<text, text>,

    PRIMARY KEY (
        (tenant_id, month_bucket),
        created_at,
        order_id
    )
)
WITH CLUSTERING ORDER BY (
    created_at DESC,
    order_id ASC
);
```

Explanation of each part:

| Column / Column Group | Type | Meaning |
| --- | --- | --- |
| `tenant_id` + `month_bucket` | **Composite partition key** | Locates orders for one tenant within one month. |
| `created_at` | First clustering column | Organizes data newest-to-oldest **within the same partition**. |
| `order_id` | Second clustering column | Distinguishes two orders with the same `created_at`, giving deterministic tie-breaking order. |
| `tenant_display_name` | **Static column** | A single shared value for the entire `(tenant_id, month_bucket)` partition. |
| `shipping_address` | `frozen<shipping_address>` | A UDT value object stored and updated as an atomic whole value. |
| `tags` | `set<text>` | Set of unique elements, no business-order guarantee. |
| `item_skus` | `list<text>` | Ordered list allowing duplicate values. |
| `attributes` | `map<text,text>` | Small key–value pairs, not for unbounded search usage. |

### Composite Key Syntax Trap

These two declarations have **different** semantics:

```sql
-- A single partition key with two components: tenant + month.
PRIMARY KEY ((tenant_id, month_bucket), created_at, order_id)

-- Only tenant is the partition key; month_bucket becomes a clustering column.
PRIMARY KEY (tenant_id, month_bucket, created_at, order_id)
```

With the second syntax, a tenant's entire order history can pile into **one huge partition**. The purpose of the month bucket is to bound partition size, so the **nested parentheses** wrapping the partition-key columns in CQL are critical.

**Data warning:** monthly buckets may not suffice for tenants with very high write rates. If a tenant generates millions of orders in a month, consider daily/hourly buckets or another partitioning strategy based on actual row count, size, and access patterns.

## 4. Seeding Sample Data to Observe

The UUIDs and timestamps below are for testing only. In `cqlsh`, after `USE practice_cassandra`:

```sql
INSERT INTO orders_by_tenant_month (
    tenant_id,
    month_bucket,
    created_at,
    order_id,
    tenant_display_name,
    shipping_address,
    tags,
    item_skus,
    attributes
)
VALUES (
    11111111-1111-1111-1111-111111111111,
    '2026-11',
    '2026-11-25T09:00:00Z',
    aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaa1,
    'Tenant Alpha',
    {street: '12 Nguyen Hue', city: 'Ho Chi Minh City',
     postal_code: '700000'},
    {'priority', 'gift'},
    ['SKU-001', 'SKU-002'],
    {'channel': 'web', 'currency': 'VND'}
);

INSERT INTO orders_by_tenant_month (
    tenant_id, month_bucket, created_at, order_id,
    shipping_address, tags, item_skus, attributes
)
VALUES (
    11111111-1111-1111-1111-111111111111,
    '2026-11',
    '2026-11-25T08:00:00Z',
    aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaa2,
    {street: '8 Le Loi', city: 'Ho Chi Minh City',
     postal_code: '700000'},
    {'fragile'},
    ['SKU-003'],
    {'channel': 'mobile'}
);

INSERT INTO orders_by_tenant_month (
    tenant_id, month_bucket, created_at, order_id,
    tenant_display_name, tags, item_skus
)
VALUES (
    22222222-2222-2222-2222-222222222222,
    '2026-11',
    '2026-11-25T07:00:00Z',
    bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbb1,
    'Tenant Beta',
    {'standard'},
    ['SKU-004']
);
```

In the second record for Tenant Alpha, we **did not write the static column again**. Because both rows share the same partition, querying the table still returns `tenant_display_name = 'Tenant Alpha'` for both. If two rows in the same partition write different static values, the final value is resolved by Cassandra according to write-timestamp rules; there is no per-row static value.

Verification query:

```sql
SELECT tenant_id, month_bucket, created_at, order_id,
       tenant_display_name, shipping_address,
       tags, item_skus, attributes
FROM orders_by_tenant_month
WHERE tenant_id = 11111111-1111-1111-1111-111111111111
  AND month_bucket = '2026-11';
```

Expected: **two rows** for Alpha, `created_at 09:00Z` before `08:00Z`; both see the same `tenant_display_name`. None of Beta's data appears because the query specifies the **full partition key**.

## 5. Mapping the Composite Primary Key with Spring Data Cassandra

Spring Data Cassandra needs to know which columns belong to the partition key, which are clustering keys, and their order. Use `@PrimaryKeyClass` for the composite key type and `@PrimaryKeyColumn` for each field.

### 5.1. The Key Class

```java
package example.cassandra.practice;

import java.io.Serializable;
import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

import org.springframework.data.cassandra.core.cql.Ordering;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyClass;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyType;

@PrimaryKeyClass
public class OrderMonthKey implements Serializable {

    @PrimaryKeyColumn(
        name = "tenant_id",
        ordinal = 0,
        type = PrimaryKeyType.PARTITIONED)
    private UUID tenantId;

    @PrimaryKeyColumn(
        name = "month_bucket",
        ordinal = 1,
        type = PrimaryKeyType.PARTITIONED)
    private String monthBucket;

    @PrimaryKeyColumn(
        name = "created_at",
        ordinal = 2,
        type = PrimaryKeyType.CLUSTERED,
        ordering = Ordering.DESCENDING)
    private Instant createdAt;

    @PrimaryKeyColumn(
        name = "order_id",
        ordinal = 3,
        type = PrimaryKeyType.CLUSTERED,
        ordering = Ordering.ASCENDING)
    private UUID orderId;

    public OrderMonthKey() {}

    public OrderMonthKey(
            UUID tenantId, String monthBucket,
            Instant createdAt, UUID orderId) {
        this.tenantId = Objects.requireNonNull(tenantId);
        this.monthBucket = Objects.requireNonNull(monthBucket);
        this.createdAt = Objects.requireNonNull(createdAt);
        this.orderId = Objects.requireNonNull(orderId);
    }

    public UUID getTenantId() { return tenantId; }
    public String getMonthBucket() { return monthBucket; }
    public Instant getCreatedAt() { return createdAt; }
    public UUID getOrderId() { return orderId; }

    public void setTenantId(UUID tenantId) { this.tenantId = tenantId; }
    public void setMonthBucket(String monthBucket) {
        this.monthBucket = monthBucket;
    }
    public void setCreatedAt(Instant createdAt) {
        this.createdAt = createdAt;
    }
    public void setOrderId(UUID orderId) { this.orderId = orderId; }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof OrderMonthKey key)) return false;
        return Objects.equals(tenantId, key.tenantId)
            && Objects.equals(monthBucket, key.monthBucket)
            && Objects.equals(createdAt, key.createdAt)
            && Objects.equals(orderId, key.orderId);
    }

    @Override
    public int hashCode() {
        return Objects.hash(
            tenantId, monthBucket, createdAt, orderId);
    }
}
```

**Explanation:**

- `type = PARTITIONED` marks the two partition key components; `type = CLUSTERED` marks the two clustering columns.
- `ordinal` reflects the key definition order; `ordering` must be compatible with `CLUSTERING ORDER BY` in the schema.
- `equals()`/`hashCode()` matter when keys are used in repositories, caches, Java collections, or unit tests.
- The no-arg constructor and getters/setters support mutable object mapping. If choosing an immutable style, configure constructor mapping appropriately rather than arbitrarily deleting setters.
- Do not derive `monthBucket` from an arbitrary system timezone. In this example, the bucket convention is **UTC month**; key-construction logic must be consistent between writes and reads.

### 5.2. UDT as a Value Object

```java
package example.cassandra.practice;

import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.UserDefinedType;

@UserDefinedType("shipping_address")
public class ShippingAddress {

    @Column("street")
    private String street;

    @Column("city")
    private String city;

    @Column("postal_code")
    private String postalCode;

    public ShippingAddress() {}

    public ShippingAddress(
            String street, String city, String postalCode) {
        this.street = street;
        this.city = city;
        this.postalCode = postalCode;
    }

    public String getStreet() { return street; }
    public String getCity() { return city; }
    public String getPostalCode() { return postalCode; }

    public void setStreet(String street) { this.street = street; }
    public void setCity(String city) { this.city = city; }
    public void setPostalCode(String postalCode) {
        this.postalCode = postalCode;
    }
}
```

The name `shipping_address` in `@UserDefinedType` must match the UDT created in the keyspace. The Java type `ShippingAddress` is mapped by Spring Data Cassandra converters to the UDT using schema metadata. If you rename a Java field and forget `@Column("postal_code")`, data may be read incorrectly or fail to map.

A UDT is a **structured value**, useful when fields are typically read and written together. Because the table column is declared `frozen<shipping_address>`, each address change should replace **the entire UDT**. Do not expect to directly update `shipping_address.city` as an independent subfield of a frozen UDT.

### 5.3. Entity Containing the Static Column, UDT, and Three Collections

```java
package example.cassandra.practice;

import java.util.List;
import java.util.Map;
import java.util.Set;

import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("orders_by_tenant_month")
public class OrderByTenantMonth {

    @PrimaryKey
    private OrderMonthKey key;

    @Column("tenant_display_name")
    private String tenantDisplayName;

    @Column("shipping_address")
    private ShippingAddress shippingAddress;

    @Column("tags")
    private Set<String> tags;

    @Column("item_skus")
    private List<String> itemSkus;

    @Column("attributes")
    private Map<String, String> attributes;

    public OrderByTenantMonth() {}

    public OrderMonthKey getKey() { return key; }
    public void setKey(OrderMonthKey key) { this.key = key; }

    public String getTenantDisplayName() { return tenantDisplayName; }
    public void setTenantDisplayName(String tenantDisplayName) {
        this.tenantDisplayName = tenantDisplayName;
    }

    public ShippingAddress getShippingAddress() {
        return shippingAddress;
    }
    public void setShippingAddress(ShippingAddress shippingAddress) {
        this.shippingAddress = shippingAddress;
    }

    public Set<String> getTags() { return tags; }
    public void setTags(Set<String> tags) { this.tags = tags; }

    public List<String> getItemSkus() { return itemSkus; }
    public void setItemSkus(List<String> itemSkus) {
        this.itemSkus = itemSkus;
    }

    public Map<String, String> getAttributes() { return attributes; }
    public void setAttributes(Map<String, String> attributes) {
        this.attributes = attributes;
    }
}
```

Important note about `tenantDisplayName`: it is mapped as a property to **read the value**, while the CQL schema defines it as a **static column**. If saving an entity with a `null` static field or different values across multiple rows in the same partition, inspect the actual CQL generated by `save` to avoid accidentally clearing or overwriting the static value. In a real application, it is usually best to have a **separate, service-controlled static update path** instead of letting every order save arbitrarily modify the tenant name.

## 6. Repository and Service Layer for Practice

### 6.1. Repository

```java
package example.cassandra.practice;

import java.util.List;
import java.util.UUID;

import org.springframework.data.cassandra.repository.CassandraRepository;
import org.springframework.data.cassandra.repository.Query;

public interface OrderByTenantMonthRepository
        extends CassandraRepository<OrderByTenantMonth, OrderMonthKey> {

    @Query("""
        SELECT * FROM orders_by_tenant_month
        WHERE tenant_id = ?0
          AND month_bucket = ?1
        """)
    List<OrderByTenantMonth> findInMonth(
        UUID tenantId, String monthBucket);
}
```

`CassandraRepository` provides operations by **full primary key**: `save`, `findById`, `deleteById`. The `findInMonth` method has a concrete CQL query by partition key and returns multiple rows **within one partition**. Returning `List` is only suitable for small, bounded result sets; for large data, add query limits and **paging state**.

If you want to practice query derivation, you can try declaring methods matching the embedded key properties, but always **verify the actual CQL** to ensure the query matches the schema. `@Query` in this exercise makes the tenant and month predicates explicit.

### 6.2. Creating a New Order with a Composite Key

The following service snippet demonstrates building the key from tenant and `Instant`:

```java
package example.cassandra.practice;

import java.time.Instant;
import java.time.YearMonth;
import java.time.ZoneOffset;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;

import org.springframework.stereotype.Service;

@Service
public class OrderPracticeService {

    private final OrderByTenantMonthRepository repository;

    public OrderPracticeService(
            OrderByTenantMonthRepository repository) {
        this.repository = repository;
    }

    public OrderMonthKey create(
            UUID authorizedTenantId,
            Instant createdAt,
            ShippingAddress address,
            Set<String> tags,
            List<String> itemSkus,
            Map<String, String> attributes) {

        if (authorizedTenantId == null || createdAt == null) {
            throw new IllegalArgumentException(
                "Tenant and createdAt are required");
        }

        String bucket = YearMonth.from(
            createdAt.atZone(ZoneOffset.UTC)).toString();

        OrderMonthKey key = new OrderMonthKey(
            authorizedTenantId,
            bucket,
            createdAt,
            UUID.randomUUID());

        OrderByTenantMonth row = new OrderByTenantMonth();
        row.setKey(key);
        row.setShippingAddress(address);
        row.setTags(tags);
        row.setItemSkus(itemSkus);
        row.setAttributes(attributes);

        // Demo: do not supply a new static name when creating each order.
        // Static operations should have a separate controlled update path.
        repository.save(row);
        return key;
    }
}
```

**Production readiness requirement:** `authorizedTenantId` must be supplied or verified by the authentication/authorization layer, never taken blindly from a client-supplied request body. With `repository.save`, check how your Spring Data version emits CQL when static properties are null; if `save` writes null to the static column, separate the entity/write path or configure an appropriate write strategy so you don't erase partition-shared data. The static practice in step 7 uses explicit CQL updates.

Another check is the UTC `month_bucket` logic. If business rules group by the tenant's local day/month, specify the timezone in the data contract and compute buckets consistently across all write and read paths.

### 6.3. Reading by Primary Key

```java
OrderMonthKey key = new OrderMonthKey(
    tenantId,
    "2026-11",
    Instant.parse("2026-11-25T09:00:00Z"),
    orderId);

Optional<OrderByTenantMonth> result =
    repository.findById(key);
```

This is a **full primary key** lookup, distinct from fetching a page of monthly orders (which only needs the composite partition key and a limit). Do not use `findAll()` to power a tenant list screen: it does not automatically apply tenant filtering and can be very expensive on large datasets.

## 7. Practicing Static Columns: Partition-Shared Values

A static column belongs to the **partition**, not to individual clustering rows. With key `((tenant_id, month_bucket), created_at, order_id)`, the `tenant_display_name` value is shared by every order of the same tenant and month.

### 7.1. Updating a Static Column Without Specifying Clustering Keys

```sql
UPDATE orders_by_tenant_month
SET tenant_display_name = 'Alpha Vietnam'
WHERE tenant_id = 11111111-1111-1111-1111-111111111111
  AND month_bucket = '2026-11';
```

Neither `created_at` nor `order_id` is needed because you are updating a **partition-level** attribute. Verify:

```sql
SELECT created_at, order_id, tenant_display_name
FROM orders_by_tenant_month
WHERE tenant_id = 11111111-1111-1111-1111-111111111111
  AND month_bucket = '2026-11';
```

Both Alpha orders in that month see the new name. Beta's order is unaffected because it belongs to a different partition. If Alpha has data in another month, the static value in that month's partition **does not automatically change**.

### 7.2. Update Path via the Java Driver

To avoid relying on how `save` handles null fields, use an explicit prepared statement to update the static column:

```java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import java.util.UUID;

public final class TenantLabelWriter {

    private final CqlSession session;
    private final PreparedStatement updateLabel;

    public TenantLabelWriter(CqlSession session) {
        this.session = session;
        this.updateLabel = session.prepare("""
            UPDATE orders_by_tenant_month
            SET tenant_display_name = ?
            WHERE tenant_id = ?
              AND month_bucket = ?
            """);
    }

    public void renameMonthPartition(
            UUID authorizedTenantId,
            String monthBucket,
            String newLabel) {

        if (authorizedTenantId == null ||
                monthBucket == null ||
                newLabel == null || newLabel.isBlank()) {
            throw new IllegalArgumentException("Invalid arguments");
        }

        session.execute(updateLabel.bind(
            newLabel, authorizedTenantId, monthBucket));
    }
}
```

In real code, the service must verify the caller has permission to rename the tenant. Prepared statements protect parameter binding, **not authorization**. If renaming a tenant must apply to **every month**, design a canonical name store or a mechanism to update all relevant partitions; a static column is not a tenant-global variable.

### 7.3. When Should Static Not Be Used?

Do not use a static column to store **each order's shipping address**: orders in the same tenant/month can have different addresses, and static would overwrite a single shared value. Likewise, do not use static for a per-`order_id` "order status."

Static is useful when the value is **immutable or genuinely shared across the partition**, such as a tenant name snapshot or bucket configuration. Confirm that the "shared" scope is precisely `(tenant_id, month_bucket)`, not merely `tenant_id`.

## 8. Practicing UDTs and Frozen Semantics

### 8.1. Reading a UDT with Spring Data

When reading the first Alpha row via the repository, `getShippingAddress()` returns a `ShippingAddress` object with three fields. Example:

```java
OrderByTenantMonth order =
    repository.findById(existingKey).orElseThrow();

ShippingAddress address = order.getShippingAddress();
System.out.println(address.getCity());
```

Verify that Spring mapping converts `postal_code` -> `postalCode` properly via `@Column("postal_code")` and distinguishes `null` from empty values.

### 8.2. Replacing the Entire Frozen Address

CQL update for a specific row:

```sql
UPDATE orders_by_tenant_month
SET shipping_address = {
    street: '99 Dong Khoi',
    city: 'Ho Chi Minh City',
    postal_code: '700000'
}
WHERE tenant_id = 11111111-1111-1111-1111-111111111111
  AND month_bucket = '2026-11'
  AND created_at = '2026-11-25T09:00:00Z'
  AND order_id = aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaa1;
```

Because `shipping_address` is declared **`frozen<shipping_address>`**, this operation replaces the entire UDT value. If you only want to change `city` without losing the remaining fields, the application must construct a new UDT value with all retained fields and update it as a unit. If independent per-field updates are needed at high frequency, evaluate a different model (regular columns, non-frozen UDTs where suitably supported, or a separate table), along with their respective costs and consistency constraints.

### 8.3. A UDT Is Not a Child Table

A UDT fits a small, schema-bound group of fields typically read together. It has no separate partition, no foreign key, and no automatic per-field indexing. If the system needs to find "all orders where `shipping_address.city='...'`", do not assume you can filter efficiently on a UDT field as in relational SQL. Design a **read table by city** or an indexing/search strategy suited to your Cassandra version, and measure it in practice.

## 9. Practicing Collections: Set, List, Map

Cassandra supports multiple collection types, but they are best suited for **small, bounded sets of elements**. Spring Data Cassandra maps them naturally to `Set<String>`, `List<String>`, and `Map<String,String>` in entities.

### 9.1. Set: Unique Tags

```sql
UPDATE orders_by_tenant_month
SET tags = tags + {'vip', 'gift'}
WHERE tenant_id = 11111111-1111-1111-1111-111111111111
  AND month_bucket = '2026-11'
  AND created_at = '2026-11-25T09:00:00Z'
  AND order_id = aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaa1;
```

A `set` does not store two copies of a value like `'gift'`, and **does not guarantee business display order**. If the UI requires a user-defined order, `set` is not the right choice.

### 9.2. List: Ordered and Allows Duplicates

```sql
UPDATE orders_by_tenant_month
SET item_skus = item_skus + ['SKU-005']
WHERE tenant_id = 11111111-1111-1111-1111-111111111111
  AND month_bucket = '2026-11'
  AND created_at = '2026-11-25T09:00:00Z'
  AND order_id = aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaa1;
```

A `list` preserves element order and can hold duplicates. However, appending to a list has retry/concurrency characteristics to consider: if a request times out after the server applied it and the client retries, the element can be appended twice. **Never assume all collection mutations are idempotent.** For business orders requiring exact line items, a separate line-item table keyed by `order_id + line_id` is usually safer and scales better than an unbounded list.

### 9.3. Map: Keyed Metadata

```sql
UPDATE orders_by_tenant_month
SET attributes['channel'] = 'partner'
WHERE tenant_id = 11111111-1111-1111-1111-111111111111
  AND month_bucket = '2026-11'
  AND created_at = '2026-11-25T09:00:00Z'
  AND order_id = aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaa1;
```

A `map` works well for a few **small, size- and count-bounded** extensible attributes. When a map turns into an "unbounded JSON blob" holding thousands of keys, updates, reads, serialization, tombstones, and storage become expensive. If you need to search or sort by a map key, do not treat the entire map as an index: design queries around explicit access patterns and specific indexing capabilities.

### 9.4. Reading and Inspecting Collections

```sql
SELECT order_id, tags, item_skus, attributes
FROM orders_by_tenant_month
WHERE tenant_id = 11111111-1111-1111-1111-111111111111
  AND month_bucket = '2026-11';
```

In Java:

```java
OrderByTenantMonth row =
    repository.findById(existingKey).orElseThrow();

Set<String> tags = row.getTags();
List<String> skus = row.getItemSkus();
Map<String, String> attributes = row.getAttributes();

// Avoid assuming collections are always non-null.
boolean isVip = tags != null && tags.contains("vip");
String channel =
    attributes == null ? null : attributes.get("channel");
```

In practice, absent collection values may be mapped to `null` or empty depending on circumstances and converters. Your API design must define the representation clearly and test against that contract, avoiding calls like `row.getTags().add(...)` when a property has not been initialized.

### 9.5. Comparing Collections

| Criterion | `set<text>` | `list<text>` | `map<text,text>` |
| --- | --- | --- | --- |
| Java type | `Set<String>` | `List<String>` | `Map<String,String>` |
| Business ordering | Not guaranteed | Ordered | Not designed for ordering |
| Duplicate values | No | Yes | Unique keys |
| Common operations | Add/remove a tag | Append, update element | Set/delete value by key |
| Risks | Unbounded tag growth | Append retries, concurrent edits, large lists | Large maps, hard-to-control dynamic keys |
| Alternative when large | Separate table per element | Line-item table by ID | Attribute table or explicit schema |

**Performance note:** large collections affect read/write amplification, row size, serialization, and tombstones when elements are deleted or modified. `LIMIT 20` caps the number of rows returned by the query, **not the number of elements inside a collection on each row**.

## 10. CassandraTemplate, CQL, and Repository: Which Path to Use?

This exercise focuses on entity mapping, yet you should know the three common access paths.

### Repository

`CassandraRepository` fits CRUD operations by `OrderMonthKey`. Read a single order with `findById(key)`, save an entity with `save(row)`, or declare partition-scoped read queries. When saving a full entity, control null/collection/static writes so you do not inadvertently alter partition-wide values.

### CassandraTemplate / CassandraOperations

`CassandraOperations` uses entity mapping to convert CQL results into Java objects, convenient for conditional queries:

```java
import java.util.List;
import java.util.UUID;

import org.springframework.data.cassandra.core.CassandraOperations;
import org.springframework.data.cassandra.core.query.Criteria;
import org.springframework.data.cassandra.core.query.Query;

public final class OrderMonthReader {

    private final CassandraOperations cassandra;

    public OrderMonthReader(CassandraOperations cassandra) {
        this.cassandra = cassandra;
    }

    public List<OrderByTenantMonth> findInMonth(
            UUID tenantId, String monthBucket, int limit) {
        if (tenantId == null || monthBucket == null
                || limit < 1 || limit > 100) {
            throw new IllegalArgumentException("Invalid arguments");
        }

        Query query = Query
            .query(Criteria.where("tenant_id").is(tenantId))
            .and(Criteria.where("month_bucket").is(monthBucket))
            .limit(limit);

        return cassandra.select(
            query, OrderByTenantMonth.class);
    }
}
```

This snippet leverages Spring Data entity/UDT/collection mapping. However, **Criteria does not change Cassandra query rules**: if part of the partition key is missing or a filter targets a regular column without a suitable access path, the CQL statement can still be rejected or execute expensively. Integration tests must validate generated CQL against a real schema.

### Java Driver / CqlSession

`CqlSession` is suitable when exact CQL or specialized operations are required, such as static updates, UDT replacements, or collection element mutations via prepared statements. When using the Driver directly, mapping `Row`/UDT/collections into entities may need manual code or custom converters. This path allows per-statement consistency, page size, and timeout configuration; choose settings from system requirements rather than setting them ad hoc per query.

## 11. Testing the Practice Against Real Cassandra

Mocking a repository verifies that the service passes the expected `OrderMonthKey`; **mocks do not prove** partition-shared static columns, UDT mapping, or valid CQL queries. Run integration tests against a single-node Cassandra instance to verify functionality, then use a representative environment if you need distributed/performance conclusions.

### 11.1. Minimum Test Suite

| Case | Data / Condition | Expectation |
| --- | --- | --- |
| Composite key | Two tenants in the same month, two orders with identical timestamp | No key collision; each full key identifies a distinct row |
| Partition | Query Tenant Alpha in month 11 | Does not return Tenant Beta or another month |
| Clustering order | Seed data out of chronological order | Results within partition follow `created_at DESC` |
| Static | Two orders in the same partition; update name via CQL | Both see the new name |
| Static across partitions | Rename Alpha/month 11 | Beta and Alpha/month 10 remain unchanged |
| UDT | Write all 3 fields, read entity back | `postalCode`/`city` match schema |
| Frozen UDT | Replace entire address via CQL | Reads back new value; do not expect per-field partial updates |
| Set | Add an already-existing tag | No duplicate values |
| List | Append SKU | Order and append count match actual operations |
| Map | Set `attributes['channel']` | Only that key changes as expected |
| Null and empty data | Missing UDT/collection | Mapping does not cause NPE in service/API |
| Paging | Partition has more rows than page size | Reads next page without mixing tenants |
| Invalid CQL | Omit `month_bucket` from restrictions | Query rejected or fails designed access path |

### 11.2. Integration Test Example Reading Keys and Mapped Values

Once the test starts Cassandra, creates the keyspace/type/table matching the DDL, and wires Spring Data to the container, write tests following this pattern:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Instant;
import java.util.Map;
import java.util.Set;
import java.util.List;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;

class OrderMappingIntegrationTest {

    @Autowired
    OrderByTenantMonthRepository repository;

    @Test
    void roundTripCompositeKeyUdtAndCollection() {
        UUID tenant = UUID.randomUUID();
        UUID orderId = UUID.randomUUID();
        Instant createdAt =
            Instant.parse("2026-11-25T12:00:00Z");

        OrderMonthKey key = new OrderMonthKey(
            tenant, "2026-11", createdAt, orderId);

        OrderByTenantMonth row = new OrderByTenantMonth();
        row.setKey(key);
        row.setTenantDisplayName("Tenant Test");
        row.setShippingAddress(new ShippingAddress(
            "1 Tran Hung Dao", "Ha Noi", "100000"));
        row.setTags(Set.of("gift", "priority"));
        row.setItemSkus(List.of("SKU-A", "SKU-B"));
        row.setAttributes(Map.of("channel", "web"));

        repository.save(row);

        OrderByTenantMonth actual =
            repository.findById(key).orElseThrow();

        assertEquals(key, actual.getKey());
        assertEquals("Ha Noi",
            actual.getShippingAddress().getCity());
        assertEquals("100000",
            actual.getShippingAddress().getPostalCode());
        assertEquals(Set.of("gift", "priority"),
            actual.getTags());
        assertEquals(List.of("SKU-A", "SKU-B"),
            actual.getItemSkus());
        assertEquals("web",
            actual.getAttributes().get("channel"));
    }
}
```

This is a **test body template** assuming the context/repository is configured against real Cassandra; it omits full Testcontainers bootstrap, keyspace lifecycle, and cleanup. For reproducible tests, run schema migration in setup, keep each test isolated, and avoid relying on manual CQL seed data from earlier sections. Single-node RF=1 tests verify **basic mapping and CQL**, not quorum/failover behavior.

### 11.3. Testing Static Columns Requires Two Rows

Another test should:

1. Create two `OrderMonthKey` instances with the same `tenantId` and `monthBucket`, but different `createdAt`/`orderId`.
2. Save both rows normally, ensuring they belong to the same partition.
3. Run CQL `UPDATE ... SET tenant_display_name = ? WHERE tenant_id = ? AND month_bucket = ?`.
4. Read **both rows** back via the repository and assert the same new name.
5. Add a row belonging to another tenant and assert it is unaffected.

Static semantics cannot be proved with a unit test mocking the repository to return the same name for two entities; the test must **go through a real Cassandra server**.

### 11.4. Checking Invalid CQL

The following query omits part of the partition key:

```sql
SELECT *
FROM orders_by_tenant_month
WHERE tenant_id = 11111111-1111-1111-1111-111111111111;
```

With this schema, do not handle the requirement "all months of a tenant" by adding `ALLOW FILTERING`. Design another read table—for example `orders_by_tenant_day` with an appropriate bucket or a summary table of available months—then execute bounded per-bucket queries.

## 12. Paging, Consistency, and Performance in This Practice

### 12.1. Distinguishing LIMIT from Fetch Size

`LIMIT 50` in CQL caps the **total maximum rows** returned by the query. The driver's page size only controls how many rows are loaded **per fetch**, and `ResultSet` can automatically load subsequent pages as the application iterates. `repository.findInMonth(...)` loads all results into a `List`, so it is unsuitable for large partitions.

When building a "Load More" API, return a cursor/paging state bound to the tenant, month, filters, and query; never let clients arbitrarily reuse a cursor from another tenant. On a dataset receiving concurrent writes, paging does not automatically provide a fixed snapshot like a read-only transaction in some RDBMSs.

### 12.2. Consistency Does Not Replace Key Modeling

`LOCAL_ONE`, `LOCAL_QUORUM`, or other consistency levels control how many replicas must respond according to cluster replication. They **do not** fix queries missing a partition key, shrink large collections, or enforce tenant authorization. In a single-node RF=1 lab, consistency results do not reflect multi-replica cluster scenarios.

### 12.3. Cost of the Design

Factors to monitor as load grows:

- **Partition size**: a tenant with too many orders in a month can create a large partition despite a two-part partition key.
- **Clustering scan**: reading the right partition without limiting results can load many rows.
- **Collection growth**: oversized rows caused by `tags`, `item_skus`, or `attributes` growing without bounds.
- **Tombstones**: deleting/updating collection elements, TTLs, or data mutations can generate tombstones that degrade the read path.
- **Static updates**: static belongs to the partition; continuous updates can cause write contention and require business controls.
- **Frozen UDT**: changing one field requires rewriting the entire value, so evaluate when addresses are large or frequently updated.

Use Cassandra metrics, `nodetool tablestats`, selective tracing, and benchmarks across multiple partition sizes to evaluate behavior. Never extrapolate production performance from a handful of lab rows reading fast.

## 13. Common Errors and How to Fix Them

| Symptom | Possible Cause | How to Check / Fix |
| --- | --- | --- |
| `InvalidQueryException` on restriction | Query missing `month_bucket` or invalid clustering predicate | Check `PRIMARY KEY` vs. CQL; do not force `ALLOW FILTERING` |
| Two orders with same timestamp overwrite each other | Key missing `order_id` or ID generator collides | Add clustering discriminator and verify uniqueness |
| Wrong `OrderMonthKey` mapping | Missing/wrong `@PrimaryKeyColumn` type, ordinal, or column name | Compare annotations against DDL; run integration tests |
| `ShippingAddress` reads null/missing fields | UDT/type/field name mismatch | Check `@UserDefinedType`, `@Column`, and keyspace |
| Updating `shipping_address.city` fails | UDT column is `frozen` | Replace the entire UDT or choose another storage model |
| Different tenant names across orders in a partition | Writing static field from multiple rows in the same partition | Move static updates to a dedicated path and enforce invariants |
| Collection returns null causing NPE | Assuming set/list/map is always present | Standardize nullable/empty handling in API and tests |
| Appending to list duplicates items after retry | List append is not idempotent | Use stable IDs / a detail table or design appropriate retries |
| Slow reads despite partition key | Large partition/row/collection or many tombstones | Measure partition size, bound results, adjust bucket/model |
| Mock tests pass, real execution fails | Mocks skip CQL/schema/UDT conversion | Run integration tests against real Cassandra |

## 14. Extension Exercises

**Exercise 1 — Change the time bucket.** Switch `month_bucket` to `day_bucket`. Update the schema, `OrderMonthKey`, queries, and tests. Explain why the "orders of the month" API must now query multiple partitions; how would you bound request count and merge results?

**Exercise 2 — UDT with a new field.** Add `country_code` to the UDT via an appropriate migration, update `ShippingAddress`, and write compatibility tests for older rows lacking that field. Define the semantics of `null` and how to backfill.

**Exercise 3 — Misused static column.** Try turning `shipping_address` into a static column. Create two orders in the same partition with different addresses and explain the discrepancy. Identify which attributes are **truly partition-shared** so static makes sense.

**Exercise 4 — Large growing collection.** Simulate an order with 10,000 `item_skus`. Compare list serialization/read/update costs against an `order_items_by_order` table partitioned by tenant and order, clustered by `line_id`. Describe how to page line items without materializing the entire list.

**Exercise 5 — Access by order ID.** Add `GET /orders/{orderId}` where the client only knows tenant and orderId. Design a second read model with `PRIMARY KEY ((tenant_id, order_id))`, describe how writes/updates target both tables, and test consistency when one write step fails.

**Exercise 6 — Multi-tenant API.** Create a test where Tenant A requests Tenant B's orders, try reusing a paging cursor from another tenant, and verify every query uses the verified `authorizedTenantId`. Explain why `tenant_id` in the partition key is necessary for the access pattern yet insufficient as an authorization substitute.

## 15. Submission Checklist

- [ ] CQL schema has **composite partition key** `(tenant_id, month_bucket)` and two clustering columns in the right order.
- [ ] `@PrimaryKeyClass`, `@PrimaryKeyColumn`, and entity mapping match CQL; the key implements `equals()/hashCode()`.
- [ ] `@UserDefinedType("shipping_address")` is present with a clear explanation of `frozen`.
- [ ] `tenant_display_name` is static in the schema; tested with two rows in the same partition sharing the value.
- [ ] `Set<String>`, `List<String>`, `Map<String,String>` save/read properly with understanding of semantic differences.
- [ ] Collections are not used as unbounded tables, and static columns are not used for per-order varying data.
- [ ] Repository/Template queries provide the **full partition key**, separating single-key reads from list reads.
- [ ] Integration tests run against real Cassandra, not just mocked `CassandraRepository`.
- [ ] Tested nulls, invalid CQL, cross-tenant isolation, equal timestamps, static updates, and UDT updates.
- [ ] Data limits/paging are implemented with awareness of consistency, tombstones, and partition size.

**Takeaway:** successful entity mapping is only the first step. In **Spring Data Cassandra**, the **composite key** determines partitioning and data ordering, a **static column** belongs to the whole partition, a **frozen UDT** represents an atomically updated value object, and **collections** fit small bounded datasets. Only when Java code, CQL schema, access patterns, and integration tests all reflect those semantics does an application have a solid foundation to run accurately and scale on distributed Cassandra.
