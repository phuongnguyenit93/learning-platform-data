# Selecting Columns, Aliasing, and Result Mapping

## Learning Objectives

With Spring Data Cassandra, the `@Query` annotation lets you declare CQL directly on repository methods. A key benefit is controlling **which columns are selected in `SELECT`**, how **columns are aliased with `AS`**, and **what Java type receives the results**. These three concerns are related but distinct: selecting fewer columns does not automatically create a DTO, and renaming a column with an alias does not automatically update entity mapping.

Within the **@Query Queries** chapter of the `SPRING_DATA_CASSANDRA` module, this lesson focuses on writing clear CQL queries aligned with the partition key, then deciding whether results should map to an entity, a projection, or a DTO through an explicit mapper.

After this lesson, you will be able to:

- Select specific columns instead of `SELECT *`, understanding the impact on payload, paging, and missing data when instantiating entities.
- Use `AS` to rename columns in CQL results; distinguish aliases from underlying schema column names.
- Write `@Query` methods with bound parameters, full partition key components, and appropriate result limits.
- Distinguish between a **full entity**, a **partially loaded entity**, an **interface projection**, a **DTO**, and **explicit row mapping**.
- Identify cases where an alias does not match property/`@Column` names, causing Spring Data not to map as expected.
- Test column ordering, data types, `null` handling, composite keys, performance, and queries after schema changes.

## 1. Three Independent Decisions in a SELECT Statement

Consider this query:

```sql
SELECT order_id,
       placed_at,
       order_status AS status_label,
       total_cents AS amount_cents
FROM orders_by_customer_month
WHERE tenant_id = 11111111-1111-4111-8111-111111111111
  AND customer_id = 22222222-2222-4222-8222-222222222222
  AND order_month = '2026-11'
LIMIT 20;
```

You are making three decisions:

1. **Columns retrieved:** `order_id`, `placed_at`, `order_status`, and `total_cents`.
2. **Column names in the result:** the last two columns are reported as `status_label` and `amount_cents`.
3. **How results are consumed:** Java must know how to read those four values and convert them into the desired entity/projection/DTO.

Diagram:

```mermaid
flowchart LR
    Q["SELECT real columns<br/>AS aliases"] --> D["CqlSession / Driver"]
    D --> R["Row + result column metadata"]
    R --> A["Spring Data entity mapping"]
    R --> B["Manual RowMapper / DTO"]
    A --> E["Entity or projection"]
    B --> F["DTO"]
```

The `WHERE` clause still relies on the **actual table columns**. An alias in `SELECT` does not create a new partition key, clustering key, or index.

### Distinguishing Four Concepts

| Concept | Example | Meaning |
| --- | --- | --- |
| **CQL column name** | `order_status` | Actual column name in the Cassandra table. |
| **CQL result alias** | `order_status AS status_label` | Name returned for the expression/column in the query result. |
| **Java property** | `private String status;` | Field/property on the entity or DTO. |
| **Spring Data mapping** | `@Column("order_status")` | Declares which storage column corresponds to the Java property. |

These are separate naming layers. An alias chosen for reporting needs may no longer match the entity mapper you configured.

## 2. Real-World Context: Orders by Customer and Month Table

Suppose an e-commerce application needs two screens:

- **List:** the 20 newest orders for a customer in a month, displaying only timestamp, status, and total amount.
- **Detail:** also views customer notes, tracking details, and receipt contents for one order.

To serve the list screen, Cassandra is modeled around the query:

```sql
CREATE TABLE orders_by_customer_month (
    tenant_id uuid,
    customer_id uuid,
    order_month text,
    placed_at timestamp,
    order_id uuid,
    order_status text,
    total_cents bigint,
    currency text,
    customer_note text,
    receipt_blob blob,
    PRIMARY KEY ((tenant_id, customer_id, order_month), placed_at, order_id)
) WITH CLUSTERING ORDER BY (placed_at DESC, order_id ASC);
```

Key breakdown:

```text
Partition key:
  (tenant_id, customer_id, order_month)

Clustering columns:
  placed_at DESC
  order_id ASC

Regular columns:
  order_status, total_cents, currency,
  customer_note, receipt_blob
```

Each logical partition stores the orders for one tenant/customer/month. Newer orders sort first via `placed_at DESC`; `order_id` distinguishes orders with identical timestamps.

### Sample Data

```sql
INSERT INTO orders_by_customer_month (
    tenant_id, customer_id, order_month,
    placed_at, order_id, order_status,
    total_cents, currency, customer_note, receipt_blob
) VALUES (
    11111111-1111-4111-8111-111111111111,
    22222222-2222-4222-8222-222222222222,
    '2026-11',
    '2026-11-25T09:30:00Z',
    33333333-3333-4333-8333-333333333333,
    'PAID',
    149900,
    'VND',
    'Deliver after 6 PM',
    0x0123FE
);
```

The `total_cents` value is an integer in the **smallest monetary unit defined by the system**, which is only meaningful alongside `currency` and currency rules. The receipt blob here is only three bytes to illustrate the type; real binary payloads can be much larger.

**Key point:** this design fits queries that already know `tenant_id`, `customer_id`, and `order_month`. It does not natively support searching all orders across a tenant by `order_status` or looking up an order by `order_id` alone. Those requirements may call for separate query-driven tables.

## 3. Why Prefer Selecting Specific Columns Over SELECT *?

The order list only needs a few fields. A simple but potentially expensive approach:

```sql
SELECT *
FROM orders_by_customer_month
WHERE tenant_id = 11111111-1111-4111-8111-111111111111
  AND customer_id = 22222222-2222-4222-8222-222222222222
  AND order_month = '2026-11'
LIMIT 20;
```

This returns both `customer_note` and `receipt_blob` even though the screen does not need them. If blobs are large, network traffic and decoding overhead can rise significantly.

Replace it with a query selecting only the columns needed for the list:

```sql
SELECT tenant_id,
       customer_id,
       order_month,
       placed_at,
       order_id,
       order_status,
       total_cents,
       currency
FROM orders_by_customer_month
WHERE tenant_id = 11111111-1111-4111-8111-111111111111
  AND customer_id = 22222222-2222-4222-8222-222222222222
  AND order_month = '2026-11'
LIMIT 20;
```

The query still reads the **same partition** and uses the **same clustering order**, without pulling note and receipt fields across the wire.

### Common Benefits

| Benefit | Explanation |
| --- | --- |
| **Smaller network payload** | Fewer columns returned, especially impactful when skipping large blobs/text. |
| **Lower decoding overhead** | Fewer values to deserialize and map at the application tier. |
| **Clear data contract** | Query readers see immediately which columns an API consumes. |
| **Reduced coupling** | Adding a new column to the table does not automatically pull it into every list query. |
| **Cleaner DTO design** | The selected column set corresponds directly to the displayed fields. |

However, do not overstate these benefits:

- `SELECT`ing fewer columns **does not change the partition key** or fix a hot partition.
- `LIMIT 20` caps returned rows; it **does not guarantee** every query only incurs the cost of reading 20 cells when tombstones or other factors exist.
- Fewer columns shrink payload size, but do not replace evaluating consistency, paging, and latency.

### Should You Select the Entire Primary Key?

If your goal is to **materialize a complete entity with identity**, select all primary key columns. For this table, those are:

```text
tenant_id, customer_id, order_month, placed_at, order_id
```

Omitting a key component can leave the entity without full identity for `findById`, `update`, or `delete`. If you only want a list DTO, you may select fewer columns, but you should **map directly to an appropriate DTO/projection** instead of treating a partially loaded entity as a complete record.

## 4. Declaring Column-Selecting @Query Methods on a Repository

Spring Data Cassandra provides the annotation:

```java
import org.springframework.data.cassandra.repository.Query;
```

A `@Query` method can specify explicit CQL and bind parameters:

```java
@Query("""
    SELECT tenant_id, customer_id, order_month,
           placed_at, order_id,
           order_status, total_cents, currency
    FROM orders_by_customer_month
    WHERE tenant_id = ?0
      AND customer_id = ?1
      AND order_month = ?2
    LIMIT ?3
    """)
List<OrderListRow> findListRows(
        UUID tenantId,
        UUID customerId,
        String orderMonth,
        int limit);
```

In this example:

- `?0` is `tenantId`, `?1` is `customerId`.
- `?2` is `orderMonth`, completing the partition key.
- `?3` is `limit`; the application should validate and cap this value before calling.
- The selected columns are **real CQL column names**, with no aliases yet.
- The `OrderListRow` type must be declared and mapped to match the table.

Unlike string concatenation:

```java
// Counter-example: do not concatenate user input into the CQL query.
String unsafe = "SELECT * FROM orders_by_customer_month " +
        "WHERE order_month = '" + orderMonth + "'";
```

binding separates statement structure from parameter values and lets the framework/driver apply CQL-typed codecs. It is far easier to test and safer than assembling CQL with string concatenation.

## 5. Mapping an Entity with a Composite Key

To see the consequences of a partial `SELECT`, first look at an entity representing the full schema.

### 5.1. Primary Key Class

```java
import java.io.Serializable;
import java.time.Instant;
import java.util.UUID;

import org.springframework.data.cassandra.core.cql.Ordering;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyClass;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyType;

@PrimaryKeyClass
public class OrderListKey implements Serializable {

    @PrimaryKeyColumn(name = "tenant_id", ordinal = 0,
            type = PrimaryKeyType.PARTITIONED)
    private UUID tenantId;

    @PrimaryKeyColumn(name = "customer_id", ordinal = 1,
            type = PrimaryKeyType.PARTITIONED)
    private UUID customerId;

    @PrimaryKeyColumn(name = "order_month", ordinal = 2,
            type = PrimaryKeyType.PARTITIONED)
    private String orderMonth;

    @PrimaryKeyColumn(name = "placed_at", ordinal = 3,
            type = PrimaryKeyType.CLUSTERED,
            ordering = Ordering.DESCENDING)
    private Instant placedAt;

    @PrimaryKeyColumn(name = "order_id", ordinal = 4,
            type = PrimaryKeyType.CLUSTERED,
            ordering = Ordering.ASCENDING)
    private UUID orderId;

    // Add constructor, getters/setters, equals/hashCode.
}
```

The key class above is an **illustrative skeleton**, omitting full accessors and equality logic needed for direct deployment. Every key component must match the CQL key order and type.

### 5.2. Full Entity

```java
import java.nio.ByteBuffer;

import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("orders_by_customer_month")
public class OrderListRow {

    @PrimaryKey
    private OrderListKey key;

    @Column("order_status")
    private String status;

    @Column("total_cents")
    private Long totalCents;

    @Column("currency")
    private String currency;

    @Column("customer_note")
    private String customerNote;

    @Column("receipt_blob")
    private ByteBuffer receiptBlob;

    // Add constructor, getters/setters.
}
```

Repository:

```java
import java.util.List;
import java.util.UUID;

import org.springframework.data.cassandra.repository.CassandraRepository;
import org.springframework.data.cassandra.repository.Query;

public interface OrderListRepository
        extends CassandraRepository<OrderListRow, OrderListKey> {

    @Query("""
        SELECT tenant_id, customer_id, order_month,
               placed_at, order_id,
               order_status, total_cents, currency
        FROM orders_by_customer_month
        WHERE tenant_id = ?0
          AND customer_id = ?1
          AND order_month = ?2
        LIMIT ?3
        """)
    List<OrderListRow> findListRows(
            UUID tenantId, UUID customerId,
            String orderMonth, int limit);
}
```

The example uses Java text blocks (Java 15+) and assumes the repository connects to the keyspace containing this table.

### 5.3. Is a Partially Read Entity Still "Complete"?

In this case, the `SELECT` **omits** `customer_note` and `receipt_blob`. Even if mapping succeeds in instantiating `OrderListRow`, fields missing from the row do not hold the stored table values; for reference types they may be `null` or defaults depending on mapping and constructors.

This introduces a critical risk:

```text
Actual row in Cassandra:
  order_status = PAID
  total_cents = 149900
  customer_note = "Deliver after 6 PM"
  receipt_blob = 0x0123FE

Entity read from SELECT omitting the last 2 columns:
  status       = PAID
  totalCents   = 149900
  customerNote = null / not loaded
  receiptBlob  = null / not loaded
```

**Never call `save()` on a partially loaded entity expecting omitted columns to remain untouched under every configuration.** The framework's persistence behavior and null-handling policy can issue statements that overwrite existing data or write tombstones. If the goal is display only, return a DTO/projection; if the goal is updating one field, execute a targeted column update using the full key.

## 6. What Does an AS Alias Change?

CQL lets you give a different name to a returned column or expression in the result set:

```sql
SELECT order_id AS order_ref,
       placed_at AS ordered_at,
       order_status AS status_label,
       total_cents AS amount_cents
FROM orders_by_customer_month
WHERE tenant_id = 11111111-1111-4111-8111-111111111111
  AND customer_id = 22222222-2222-4222-8222-222222222222
  AND order_month = '2026-11'
LIMIT 20;
```

In the result set, the driver sees these names:

```text
order_ref | ordered_at | status_label | amount_cents
----------+------------+--------------+-------------
...       | ...        | PAID         | 149900
```

Yet the underlying schema **keeps** the original names:

```text
order_id | placed_at | order_status | total_cents
```

### What AS Cannot Do

- It does not rename columns on disk; changing schema requires proper migration.
- It does not change the partition key or clustering order.
- An alias cannot arbitrarily replace a real column in partition-routing `WHERE` clauses.
- It does not automatically create a matching Java property in every mapping mode.
- It does not shrink payload size on its own: **the selected columns** determine what values are transferred.

### Prefer Simple, Case-Insensitive-Friendly Aliases

In CQL, unquoted identifiers are normalized according to CQL identifier rules. For example:

```sql
-- Simple alias:
SELECT total_cents AS amount_cents
FROM orders_by_customer_month
WHERE tenant_id = 11111111-1111-4111-8111-111111111111
  AND customer_id = 22222222-2222-4222-8222-222222222222
  AND order_month = '2026-11'
LIMIT 1;
```

With double-quoted aliases like `"amountCents"`, exact case preservation can affect column-name lookups. Unless you have a specific need, use `snake_case` aliases so they align consistently with CQL names and `RowMapper` code.

## 7. Aliases and @Column: Be Careful When Returning Entities

The entity above declares:

```java
@Column("order_status")
private String status;

@Column("total_cents")
private Long totalCents;
```

These annotations map Java fields to the **real column names** `order_status` and `total_cents`.

If you write:

```java
@Query("""
    SELECT order_status AS status_label,
           total_cents AS amount_cents
    FROM orders_by_customer_month
    WHERE tenant_id = ?0 AND customer_id = ?1 AND order_month = ?2
    LIMIT ?3
    """)
List<OrderListRow> findWithAliases(
        UUID tenantId, UUID customerId, String month, int limit);
```

you **must not assume** `status_label` automatically populates `status` or `amount_cents` populates `totalCents`. Spring Data's entity converter resolves column names from mapping metadata and row lookups, not by treating aliases as arbitrary property-renaming rules.

Furthermore, this query **does not select the primary key columns**. Even if a given framework version can populate some projection types from a limited column set, returning a **full entity** in this example is not a reliable mapping contract.

Two clearer choices:

1. **When returning an entity:** select columns using CQL names matching the entity mapping, and prefer including the full primary key.
2. **When needing different names/shapes:** return a DTO/projection whose mapping behavior is verified, or use a `RowMapper` that explicitly reads the aliases.

The core distinction: a CQL query alias belongs to the **query result contract**, whereas an entity's `@Column` belongs to the **storage mapping contract**. Never assume the two automatically match.

## 8. DTOs: Receiving the Exact Shape Needed by the UI

The list screen only needs a compact structure:

```java
import java.time.Instant;
import java.util.UUID;

public record OrderCard(
        UUID orderId,
        Instant placedAt,
        String status,
        Long totalCents,
        String currency) {
}
```

This is a **DTO**, not a Cassandra entity. It omits `tenant_id`, `customer_id`, and `order_month` because the UI may not display them; it also carries no `@Table` or `@PrimaryKey`.

### Can @Query Return a DTO Directly?

Support for returning DTOs/class-based projections directly from repositories depends on your **Spring Data Cassandra version, projection type, and result materialization mechanism**. Do not assume that merely changing the signature:

```java
// Not enough to assume the mapper supports this DTO:
// List<OrderCard> findCards(...);
```

will make the framework map `order_status` to `status`, or alias `status_label` to the desired constructor parameter.

In a real project, pick one of two paths:

- **Spring Data-supported and tested projection:** define a projection/interface aligned with entity properties, verify `@Query` selects the right columns, and test the real query round-trip.
- **Explicit row mapping:** use `CqlTemplate`/`CqlSession` with a `RowMapper` or explicit `Row`-reading code, specifying every column/alias and the DTO constructor directly.

The second path is usually easier to control when CQL uses multiple aliases or expressions that do not map naturally onto an entity.

## 9. Unambiguous Alias Example: Row → DTO

To demonstrate reading aliases without depending on version-specific Spring Data projection mechanics, you can use the Java Driver `PreparedStatement` API and construct the DTO explicitly.

```java
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;

public final class OrderCardReader {

    private final CqlSession session;
    private final PreparedStatement selectCards;

    public OrderCardReader(CqlSession session) {
        this.session = session;
        this.selectCards = session.prepare("""
            SELECT order_id AS order_ref,
                   placed_at AS ordered_at,
                   order_status AS status_label,
                   total_cents AS amount_cents,
                   currency
            FROM orders_by_customer_month
            WHERE tenant_id = ?
              AND customer_id = ?
              AND order_month = ?
            LIMIT ?
            """);
    }

    public List<OrderCard> findCards(
            UUID tenantId, UUID customerId, String month, int limit) {

        if (limit < 1 || limit > 100) {
            throw new IllegalArgumentException("limit must be 1..100");
        }

        BoundStatement bound = selectCards.bind(
                tenantId, customerId, month, limit);

        List<OrderCard> result = new ArrayList<>();
        for (Row row : session.execute(bound)) {
            result.add(new OrderCard(
                    row.getUuid("order_ref"),
                    row.getInstant("ordered_at"),
                    row.getString("status_label"),
                    row.getLong("amount_cents"),
                    row.getString("currency")
            ));
        }
        return result;
    }
}
```

This snippet assumes Java 17+, Java Driver 4.x, the `OrderCard` record defined above, and an injected Spring-managed `CqlSession`. In real applications, do not close the Spring-shared session at the end of the method.

Notable characteristics:

1. CQL still uses **real column names** in `FROM` and `WHERE`.
2. `Row.getUuid("order_ref")` reads the **result alias name**.
3. The DTO is instantiated via its constructor and does not require `@Table`.
4. The query avoids reading `receipt_blob` and `customer_note`.
5. `PreparedStatement` is prepared once and reused, while each request creates a fresh `BoundStatement` with its own arguments.

### Handling Nulls and Primitive Getters

When `total_cents` can be absent, calling `row.getLong("amount_cents")` returns a primitive `long`, which cannot distinguish `null` as a business state. When you need to separate "missing value" from `0`, check `row.isNull("amount_cents")` first:

```java
Long amount = row.isNull("amount_cents")
        ? null
        : row.getLong("amount_cents");
```

`OrderCard.totalCents` uses `Long` so missing values can be represented cleanly. For financial data, also track currency and formatting rules explicitly; a `bigint` column does not self-describe whether it represents VND, USD, or another unit.

### Using CqlTemplate Instead of Raw Row Iteration

If you prefer organizing the same pattern within Spring Data's template layer, `CqlTemplate` runs CQL and maps results via mappers/callbacks. Where supported by your API version, a `RowMapper<OrderCard>` can read alias names like `order_ref`, `ordered_at`, `status_label`, and `amount_cents`.

The benefit is idiomatic Spring Data structure while retaining explicit control over result columns. Check the exact binding/`RowMapper` overloads in your Spring Data Cassandra version, and do not confuse `CqlTemplate` with the entity-oriented `CassandraTemplate`.

## 10. Interface Projections with @Query: When Do They Fit?

Spring Data provides **projections** to express a subset of properties to read. When your Spring Data Cassandra version supports interface-based projections on repositories, you can define:

```java
import java.time.Instant;
import java.util.UUID;

public interface OrderCardView {
    UUID getOrderId();
    Instant getPlacedAt();
    String getStatus();
    Long getTotalCents();
    String getCurrency();
}
```

This projection is based on the entity's **Java property names**, not a new CQL table. In `OrderListRow` above, `orderId` and `placedAt` live inside the `key` object, **not as top-level properties**. Thus, `OrderCardView` illustrates the desired shape, but **cannot be assumed to work with that entity automatically**.

Solutions:

- Adjust the projection to match the property structure supported by Spring Data, such as exposing the composite key property if appropriate.
- Use an entity with flat key fields (`@PrimaryKeyColumn` directly on the entity) so `orderId`/`placedAt` are top-level properties when architecture and version allow.
- Use an explicit DTO/`RowMapper` as shown earlier, especially when outputs require different names from the entity mapping.

### What to Check Before Using Projections

| Question | Why It Matters |
| --- | --- |
| Does this API version support the projection style used? | Spring Data modules and versions vary in projection support. |
| Does the projection match **entity properties** or **aliases**? | You cannot assume CQL aliases automatically bind to getter names. |
| Does the query select every column the projection needs? | Missing columns produce nulls or materialization errors. |
| Does it fetch the full entity before projecting? | If so, network traffic may not drop as expected. |
| Does the query omit entity key components? | Verify how the framework materializes identity/projections. |

**Never assume a projection reduces network payload simply because the return interface has fewer getters.** To optimize bandwidth, verify that the executed CQL selects only the required columns.

## 11. Selecting Expressions/Aggregates: Where Aliases Shine

When CQL returns an expression rather than a normal entity column, aliasing makes reading the result much clearer.

Example counting rows inside a **fully specified partition**:

```sql
SELECT count(*) AS total_orders
FROM orders_by_customer_month
WHERE tenant_id = 11111111-1111-4111-8111-111111111111
  AND customer_id = 22222222-2222-4222-8222-222222222222
  AND order_month = '2026-11';
```

The result contains one column named `total_orders`. When using the driver or `CqlTemplate` with a mapper, read it by alias:

```java
Row row = resultSet.one();
long count = row == null ? 0L : row.getLong("total_orders");
```

This snippet assumes `resultSet` holds the result of `SELECT count(*) AS total_orders ...` with appropriate driver imports.

### Aliases Do Not Turn Aggregate Results into Entities

Entity `OrderListRow` models an order row with key and status. A result such as:

```text
total_orders = 42
```

is not an `OrderListRow`. A scalar/DTO return type or dedicated mapper matches the contract cleanly rather than forcing a count result into an entity.

### Count Can Be Expensive

In Cassandra, `count(*)` is not an instant O(1) lookup from a pre-maintained index across every partition. On large partitions, counting may have to scan many rows and tombstones; running it repeatedly per second for a dashboard can be unsuitable.

If the application needs continuously updated counts, consider:

- A dedicated query-driven summary table with explicit update logic.
- Asynchronous computation/reconciliation pipelines.
- Accepting slight staleness if business requirements permit.

Do not use an alias to disguise a costly count operation.

## 12. Other Aliases: Expressions, Metadata, and Version Rules

CQL can return special metadata expressions such as `ttl(column)` or `writetime(column)` in supported scenarios. For example:

```sql
SELECT order_id,
       ttl(order_status) AS status_ttl_seconds
FROM orders_by_customer_month
WHERE tenant_id = 11111111-1111-4111-8111-111111111111
  AND customer_id = 22222222-2222-4222-8222-222222222222
  AND order_month = '2026-11'
LIMIT 10;
```

`status_ttl_seconds` represents the metadata function's output, **not** a new regular column on the table. Values may be `null` when no TTL is set, depending on the function and row state.

**Version and column-type note:** not every CQL function applies to every column type or every Cassandra version; do not apply `ttl(...)` or `writetime(...)` arbitrarily to primary keys or unsupported types. When reading special metadata, add integration tests against your running version.

If a DTO needs both business fields and metadata, explicit mapping is clearer than trying to force `status_ttl_seconds` onto an entity that has no such column.

## 13. ORDER BY, Aliases, and Clustering Order

In the `orders_by_customer_month` schema:

```sql
PRIMARY KEY ((tenant_id, customer_id, order_month), placed_at, order_id)
WITH CLUSTERING ORDER BY (placed_at DESC, order_id ASC)
```

This ordering is designed to fetch the newest orders within **one customer/month partition**.

Example using real column names:

```sql
SELECT placed_at AS ordered_at,
       order_id AS order_ref,
       order_status AS status_label
FROM orders_by_customer_month
WHERE tenant_id = 11111111-1111-4111-8111-111111111111
  AND customer_id = 22222222-2222-4222-8222-222222222222
  AND order_month = '2026-11'
ORDER BY placed_at DESC, order_id ASC
LIMIT 20;
```

`ORDER BY` still follows the table's **clustering columns**. Do not treat `ordered_at` as a new clustering column merely because it is an alias in `SELECT`.

### Common Misconceptions

| Request | Why It Does Not Work Directly |
| --- | --- |
| `ORDER BY total_cents DESC` | `total_cents` is a regular column, not part of the table's clustering order. |
| Sorting all tenant orders regardless of customer/month | Data spans multiple partitions; the table defines no global ordering. |
| Dropping `order_month` to read all months | Partition key is incomplete; no longer a single-partition query. |
| Using alias `ordered_at` instead of the real column in `WHERE`/`ORDER BY` | Aliases belong to the result list, not the schema or routing clauses. |

If you need a "highest-value orders across the tenant" screen, you likely need **another query-driven table** or a separate aggregation/analytics system—not just adding `AS` to `SELECT`.

## 14. Paging: Selected Columns and Result Shape Must Stay Consistent

When the UI scrolls through multiple pages of orders, these elements must stay consistent:

1. **Partition key:** same `tenant_id`, `customer_id`, and `order_month`.
2. **CQL/conditions:** selected columns, clustering filters, and ordering must match the cursor.
3. **Page size and LIMIT:** distinguish rows per network page from total rows allowed.
4. **Result shape:** DTO/`RowMapper` must continue reading the exact expected column/alias names.
5. **Schema:** if selected column names or types change, coordinate API/cursor versioning.

Cassandra's paging state is tied to its query context; never pass a cursor from query A into query B just because both read the same table.

### Changing an Alias Can Be a Breaking Change

Suppose the backend reads:

```java
row.getLong("amount_cents")
```

If a developer changes `AS amount_cents` to `AS amount`, CQL still executes cleanly, yet the mapper expecting `amount_cents` fails because that result column name no longer exists.

Therefore, **an alias is part of the contract between CQL and the `Row`-reading code**. Whenever a mapper or integration layer relies on it, changing an alias requires tests and coordinated updates to the consuming code.

## 15. Nulls, Data Types, and Incomplete Results

Even when column/alias names match, handle data types carefully:

| CQL | Common Java Driver Type | Mapping Note |
| --- | --- | --- |
| `uuid` | `UUID` | Do not treat as an arbitrary `String` without intentional conversion. |
| `timestamp` | `Instant` | Keep time/zone interpretation consistent. |
| `text` | `String` | May be missing/null if the regular column was never written. |
| `bigint` | `Long` / `long` | Distinguish `0` from `null` when business logic requires it. |
| `blob` | `ByteBuffer` | Watch buffer position/limit and payload size. |

A crucial part of accurate mapping is distinguishing three cases:

- **Column not selected:** the query result does not contain the column at all.
- **Column selected, value is null:** metadata includes the column, but the row holds no value for that regular column.
- **Column selected under a different alias:** metadata uses the new name, and the mapper must read that exact alias.

All three can leave a Java property `null` if mapping is careless, yet their meaning and fixes differ completely.

### When a DTO Has Only Certain Fields

If the UI requires a non-missing value, validate it at the application layer and surface a clear error. Do not silently coerce every `null` to `0` or an empty string if doing so distorts business meaning.

If historical records lack `currency`, define an explicit rule: backward compatibility with old schema, backfill, or rejecting incomplete rows. `@Query` does not invent business defaults.

## 16. Performance: Selecting the Right Columns Is Not Enough

Cassandra is a distributed datastore; the cost of a `SELECT` depends on more than the number of returned columns. Main factors include:

| Factor | Example Impact |
| --- | --- |
| **Partition key** | Omitting `order_month` prevents expected partition routing. |
| **Partition size** | One customer may accumulate very many orders in a single month. |
| **Hot partition** | Dashboards repeatedly reading the same tenant/customer/month. |
| **Clustering order** | Allows reading newest orders without cluster-wide sorting. |
| **Columns and payload** | Skipping `receipt_blob` cuts wire transfer for list views. |
| **Tombstones** | Many deletes or expired TTLs increase scan cost to gather live rows. |
| **Consistency** | `LOCAL_QUORUM` vs. other levels affects replica coordination overhead. |
| **Paging and limits** | Page size and round-trip count impact latency and heap usage. |
| **Java mapping** | Materializing heavy entities can cost more than compact DTOs. |

For the list query:

```sql
SELECT placed_at, order_id, order_status, total_cents
FROM orders_by_customer_month
WHERE tenant_id = 11111111-1111-4111-8111-111111111111
  AND customer_id = 22222222-2222-4222-8222-222222222222
  AND order_month = '2026-11'
LIMIT 20;
```

the read path has a complete partition key, minimal columns, and bounded output. That gives a solid baseline for load testing, though it is **not a guarantee of p95/p99 latency** if a partition grows huge or replicas are overloaded.

To verify the impact of omitting blobs, compare queries against the same partition and row count while measuring response size, bandwidth, latency, and heap usage under comparable load. Never judge cost purely from SQL/CQL string length.

## 17. When to Use @Query, CqlTemplate, or CassandraTemplate?

| Goal | Usually Suitable Path |
| --- | --- |
| Querying entities by key with standard column mapping | Repository with `@Query` or derived query. |
| Selecting fewer columns while keeping full key-mapped entity | `@Query` with explicit column list, avoiding blind `save()` on partial results. |
| Returning a projection supported by module/version | Repository projection with integration tests confirming return type and selected columns. |
| Returning a DTO with aliases differing from entity or metadata expressions | `CqlTemplate`/`RowMapper` or `CqlSession` with explicit mapping. |
| CQL with driver-specific requirements | `PreparedStatement` via `CqlSession` or compatible template APIs. |
| Queries requiring JOINs or arbitrary table-wide filter/sort | Different table design or external engine; changing Java APIs does not change Cassandra limits. |

`CassandraTemplate` queries and materializes entities using mapping contexts and converters. `CqlTemplate` fits better when working closer to raw CQL and `RowMapper`. Pick the API based on **result contract and mapping needs**, not just whichever method looks shorter.

## 18. Debugging When @Query Returns Wrong Results

| Symptom | Cause to Check | Resolution |
| --- | --- | --- |
| CQL runs but Java field is null | Column not selected, alias differs from mapping name, or stored value is null. | Compare row column metadata with `@Column`/properties. |
| Reading `row.getString("status_label")` fails | Query dropped/renamed the alias or column type is not `text`. | Inspect result column names and CQL types. |
| Repository fails to instantiate entity | Missing key columns/constructor binding or incompatible types. | Select full identity, verify real mapping, or switch to DTO/`RowMapper`. |
| Count result fails to map to entity | Aggregate returns a scalar, not an order row. | Use a scalar/DTO mapper. |
| Query misses data for another month | `order_month` is part of the partition key, reading one bucket only. | Orchestrate queries across the needed months. |
| Query rejects `WHERE` clause | Missing partition key or filtering on a regular column. | Redesign CQL/table around the query. |
| Large blobs still transferred despite aliases | Query still selects the blob or uses `SELECT *`. | Explicitly list only allowed columns. |
| Overlapping pages after editing query | Cursor reused with altered CQL or mutating data. | Version cursors, keep query context fixed, handle live changes. |
| Wrong column names after migration | Schema/driver metadata stale or entity mapping out of sync. | Coordinate migration, schema agreement, and app rollout. |

### Ordered Investigation Steps

1. **Verify the real CQL table:** column names and types, partition key, clustering columns.
2. **Write down the exact intended CQL:** `SELECT` list, aliases, `WHERE`, `LIMIT`, and `ORDER BY`.
3. **Check bound values:** `?0, ?1, ...` order and corresponding Java types.
4. **Compare result metadata:** do `Row` column names match the aliases/columns expected by the mapper?
5. **Check Java types:** do `UUID`, `Instant`, `Long`, `String`, and `ByteBuffer` line up?
6. **Confirm return type:** full entity, partial entity, projection, or DTO?
7. **Evaluate performance:** partition size, tombstones, payload, paging, consistency, and workload.

Never try to fix an alias mismatch by arbitrarily editing `@Table` or `@PrimaryKey`: those annotations describe the table schema and entity identity, not temporary `SELECT` column labels.

## 19. Testing Against Real Cassandra or an Integration Environment

Unit tests can verify DTO logic or parameter checks, but cannot prove CQL validity. Write integration tests for these scenarios:

| Test Case | Expectation |
| --- | --- |
| `SELECT *` vs. narrow column `SELECT` on same row | Shared fields match; narrow query does not load notes/blobs. |
| `@Query` returning entity with full keys | IDs and selected regular columns map accurately. |
| Partial entity | Unselected columns are not mistaken for fully loaded fields. |
| Alias `order_status AS status_label` | Driver/`RowMapper` reads `status_label` accurately. |
| Alias renamed during refactoring | Test catches mapper still reading the old name. |
| Scalar `count(*) AS total_orders` | Returns accurate integer without attempting entity mapping. |
| `null` in a regular column | Distinguishes `null` from `0` without losing semantics via primitive getters. |
| Single partition with multiple orders | Sorted by clustering order and bounded by `LIMIT` as expected. |
| Multi-page reading | Cursor binds to the same query and advances predictably under test conditions. |
| Large blob column | Narrow `SELECT` cuts payload; verify latency/memory. |
| Data across multiple months | Single-month query does not pull other months; aggregation logic tested separately. |

### Example Mapper Verification

For `OrderCardReader` above, tests can:

1. Create the table in a test keyspace.
2. Insert two orders with the same `tenant_id/customer_id/order_month` and different `placed_at` timestamps.
3. Populate distinct `customer_note` and `receipt_blob` values so their presence is observable.
4. Call `findCards(..., 20)` and assert `orderId`, `placedAt`, `status`, `totalCents`, and `currency`.
5. Temporarily alter the `amount_cents` alias in a negative test to confirm the mapper contract is enforced.
6. Test a `null` regular column if permitted by the schema/workflow.

For repository `@Query` methods returning interface projections, integration tests are essential to confirm **actual projection support in your Spring Data version**, rather than guessing from interface getters.

## 20. Practice Exercises

**Question 1 — Optimizing a List View.** A screen only needs ID, timestamp, status, and price, yet the repository uses `SELECT *`. If each row carries a large blob, what would you change?

**Hint:** Select only the needed columns while keeping the full partition key in CQL; map into an appropriate DTO/projection or mapper so a partial entity is never mistakenly passed to `save()`.

**Question 2 — Renaming with AS.** The table column is `order_status`. The query uses `order_status AS status_label`. Did the column in Cassandra change to `status_label`?

**Hint:** No. That is only the column name in the query result. Schema and `WHERE` clauses still use the real CQL column name.

**Question 3 — Partially Loaded Entity.** A query returns `OrderListRow` without selecting `customer_note` or `receipt_blob`. Should you modify `status` and call `save()` right away?

**Hint:** No, not by default. The entity lacks stored fields, and null-write semantics could cause damage. Use a targeted column update with the full key, or load the full entity when required.

**Question 4 — Aliases and @Column.** The entity has `@Column("total_cents") private Long totalCents;`. The query uses `total_cents AS amount_cents`. Is the framework required to map this alias into `totalCents` automatically?

**Hint:** Never assume that. Entity mapping uses the original column metadata; if you want custom aliases, verify projection/mapper behavior or use an explicit `RowMapper`.

**Question 5 — DTO by Alias Name.** Using the driver, a query returns `order_id AS order_ref`. Should you call `row.getUuid("order_id")` or `row.getUuid("order_ref")`?

**Hint:** Read the column name in result metadata: `order_ref`. Add a test to enforce the contract if the alias changes.

**Question 6 — Count.** Can you run `count(*) AS total_orders` on a dashboard without worrying about cost because the result is only one cell?

**Hint:** No. A tiny result does not imply low execution cost; Cassandra may have to scan many rows in the partition. Consider pre-aggregation.

**Question 7 — Query Missing Partition Key.** A `SELECT` picks only three columns with `LIMIT 10`, yet `WHERE` filters only on `order_status`. Does that make it an efficient query on this table?

**Hint:** No. Selected column lists and `LIMIT` never replace the routing condition `(tenant_id, customer_id, order_month)`.

**Question 8 — Return Type.** A `@Query` selects `count(*)` while the method returns `List<OrderListRow>`. Where is the mistake?

**Hint:** The aggregate returns a scalar, not data for order entities. Use a scalar/DTO return type or an appropriate mapper.

## Summary

In Spring Data Cassandra, `@Query` lets you write explicit CQL to **select exact columns**, eliminate unnecessary payload, and apply aliases when results need clearer labels. Still, **`SELECT` determines what data is retrieved**, **`AS` determines result column names**, and **entities/projections/`RowMapper` determine how data becomes Java objects**. All three layers must be designed and tested independently.

When returning entities, prefer selecting the full primary key and keeping column names aligned with mapping; never blindly save partially loaded entities. When you need custom aliases, expressions, or display-only DTOs, an explicit `RowMapper` or verified projection is clearer. Whether using `@Query`, `CassandraTemplate`, `CqlTemplate`, or `CqlSession` directly, your application must still respect Apache Cassandra's **partition keys, clustering order, consistency, paging, and performance bounds**.
