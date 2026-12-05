# Default Values When Some Columns Are Not Selected

## 1. The problem: lightweight query yet entity has many properties

With **Spring Data Cassandra**, an Apache Cassandra table may contain many columns, whereas each screen only needs a few fields. An order list screen typically needs only the ID, status, and creation timestamp; long notes, total amounts, or other details are loaded only when the user opens the detail view.

You can use a **projection**: in CQL, `SELECT` only the required columns; in Java, return a DTO/interface containing only the selected properties. This approach can reduce network traffic and object conversion overhead.

The issue arises when developers select a few columns yet still map the result into the **full entity**. In that case, unselected properties may appear to hold **Java default values** (`null`, `0`, `false`) or values initialized by constructors/field initializers. Those values **do not prove** that the data stored in Cassandra actually holds those values.

```mermaid
flowchart TD
    A["orders_by_id<br/>id, status, total, note, paid"] --> B["SELECT order_id, status"]
    B --> C["ResultSet has only 2 columns"]
    C --> D["DTO OrderSummary<br/>id, status"]
    C --> E["Incomplete OrderById entity"]
    E --> F["Must not treat note=null, paid=false<br/>as actual stored state"]
    D --> G["Safe list display"]
```

**Lesson goal:** distinguish **columns absent from the query result** from **columns selected whose value is `null`**, understand the effect of Java defaults on entities, choose projections suited to repositories/`CassandraTemplate`/`CqlTemplate`, and avoid overwriting data when working with a partially loaded object.

## 2. Sample schema and three easily confused states

Create a keyspace/table for practice:

```sql
-- Only use SimpleStrategy and RF=1 on a local single-node Cassandra instance.
CREATE KEYSPACE IF NOT EXISTS shop_demo
WITH replication = {
    'class': 'SimpleStrategy',
    'replication_factor': 1
};

CREATE TABLE IF NOT EXISTS shop_demo.orders_by_id (
    order_id uuid PRIMARY KEY,
    customer_id uuid,
    status text,
    total_amount decimal,
    paid boolean,
    retry_count int,
    note text,
    updated_at timestamp
);
```

`order_id` is the **partition key** and also the entire primary key. A `WHERE order_id = ?` query locates the row by key without scanning the entire table.

Seed a row:

```sql
INSERT INTO shop_demo.orders_by_id (
    order_id, customer_id, status,
    total_amount, paid, retry_count, updated_at
) VALUES (
    11111111-1111-4111-8111-111111111111,
    22222222-2222-4222-8222-222222222222,
    'PAID',
    259000.00,
    true,
    3,
    '2026-11-25T08:00:00Z'
);
```

We do not write a value for `note` in this example. Consider three queries:

**A — `note` column not selected:**

```sql
SELECT order_id, status
FROM shop_demo.orders_by_id
WHERE order_id = 11111111-1111-4111-8111-111111111111;
```

The query result contains only **two columns**: `order_id`, `status`. It **gives no information** about the current values of `note`, `paid`, `retry_count`, `total_amount`, or `updated_at`.

**B — `note` column selected, but its value is absent:**

```sql
SELECT order_id, status, note
FROM shop_demo.orders_by_id
WHERE order_id = 11111111-1111-4111-8111-111111111111;
```

The result includes the **`note` column**, read as `null` if the column has no active value. The column is still present in the result set's **metadata**.

**C — Query finds no row:**

```sql
SELECT order_id, status, note
FROM shop_demo.orders_by_id
WHERE order_id = 33333333-3333-4333-8333-333333333333;
```

In this case **no result row exists**; you should not turn this into an entity with all fields `null` and report that the order exists.

| Scenario | Column in result metadata? | Result row present? | What can be concluded about the data? |
| --- | --- | --- | --- |
| `note` omitted from `SELECT` | **No** | Possibly yes | **Unknown** what `note` holds in Cassandra |
| `note` included in `SELECT`, cell reads `null` | **Yes** | Yes | At read time, the column's observed value is `null` |
| Query returns 0 rows | Query metadata may still list `note` | **No** | No record matches the predicate; no object to read |

This is the most important distinction in the lesson. **"Not loaded" is not the same as "loaded and equal to null".**

## 3. Java defaults are not Cassandra defaults

Java has field initialization rules when an object is instantiated:

| Java field | Java default value if unassigned | Problem when mapping from an incomplete `SELECT` |
| --- | --- | --- |
| `String status` | `null` | May be misread as an empty status |
| `BigDecimal totalAmount` | `null` | Cannot distinguish unloaded from CQL `null` |
| `Boolean paid` | `null` | Allows expressing "unknown", though the reason is still needed |
| `boolean paid` | `false` | Easily misinterpreted as unpaid |
| `Integer retryCount` | `null` | Unloaded and CQL `null` look identical |
| `int retryCount` | `0` | Easily misinterpreted as never retried |
| `Instant updatedAt` | `null` | May display as never updated |

**The values in this table are Java language defaults, not a guarantee across every Spring Data Cassandra version that a column-omitting query always produces an object with those exact values.** Materialization may invoke constructors, set fields, use property access, or run converters. If a constructor requires unselected data, mapping can fail rather than silently applying defaults.

Example entity:

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;

import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("orders_by_id")
public class OrderById {

    @PrimaryKey("order_id")
    private UUID orderId;

    @Column("status")
    private String status;

    @Column("total_amount")
    private BigDecimal totalAmount;

    @Column("paid")
    private boolean paid;

    @Column("retry_count")
    private int retryCount;

    @Column("note")
    private String note;

    @Column("updated_at")
    private Instant updatedAt;

    protected OrderById() {
    }

    // Add constructors and accessors for a real project.
}
```

If the mapper manages to build an `OrderById` from a query selecting only `order_id`, `status`, **unloaded** fields risk showing up with Java defaults such as `paid == false`, `retryCount == 0`, `note == null`. Yet the seeded row actually has `paid = true`, `retry_count = 3`. **The object read does not hold enough data to serve as the source of truth for those properties.**

### Field initializers and constructors can also mislead

```java
private String status = "PENDING";
private boolean paid = false;
```

If materialization **retains** the initial value when a column is not selected, the field may look like `PENDING` even though the stored value is `PAID`. If the mapper overwrites it with `null`/another value or requires a constructor argument, the outcome differs again. **Do not use field initializers as a substitute for data rules when partially reading an entity.**

Similarly, `@Column` or `@CassandraType` only describe CQL mapping/types; they do not create a `DEFAULT` at the Cassandra layer and do not distinguish fields omitted from a projection.

## 4. Distinguishing Row metadata from Cell values

When working directly with **Java Driver 4.x**, distinguish three steps:

1. Does `ResultSet.one()` return a `Row`?
2. Does the `Row`'s column definitions contain the target column name?
3. If the column is present, what do `row.isNull("column")` or the corresponding getter return?

Example of reading an explicit projection with a prepared statement:

```java
import java.util.Optional;
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;

record OrderSummary(UUID orderId, String status) {
}

public final class OrderSummaryReader {

    private final CqlSession session;
    private final PreparedStatement findSummary;

    public OrderSummaryReader(CqlSession session) {
        this.session = session;
        this.findSummary = session.prepare("""
            SELECT order_id, status
            FROM shop_demo.orders_by_id
            WHERE order_id = ?
            """);
    }

    public Optional<OrderSummary> find(UUID id) {
        Row row = session.execute(findSummary.bind(id)).one();
        if (row == null) {
            return Optional.empty();
        }
        return Optional.of(new OrderSummary(
            row.getUuid("order_id"),
            row.getString("status")
        ));
    }
}
```

This snippet never reads `paid`, `note`, or `retry_count`, so there are no fake values for those fields. The service receives **a DTO with exactly two components**.

### If you genuinely need to check whether a column was in SELECT

Conceptual example with Java Driver 4.x:

```java
import com.datastax.oss.driver.api.core.CqlIdentifier;
import com.datastax.oss.driver.api.core.cql.Row;

boolean noteWasSelected = row.getColumnDefinitions()
    .contains(CqlIdentifier.fromCql("note"));

if (!noteWasSelected) {
    // State: note column was not selected / is absent from the result.
} else if (row.isNull("note")) {
    // State: note was selected, observed value is null.
} else {
    String note = row.getString("note");
    // State: note was selected and has a value.
}
```

Metadata-checking API overloads can vary across Java Driver versions; the principle to keep is **check whether the column exists in result metadata first**, before asking for its value. Calling `row.getString("note")` on a result that **never selected `note`** can raise a column-lookup error rather than always returning `null`. Do not write code assuming the driver will invent a default.

In real systems, you should usually avoid dynamic checks like this: a **fixed projection** whose column list is known upfront and returns a matching DTO is simpler and safer.

## 5. Spring Data Cassandra: why shouldn't you map a projection into the full entity?

A repository can declare a `@Query` selecting only a few columns:

```java
import java.util.Optional;
import java.util.UUID;

import org.springframework.data.cassandra.repository.CassandraRepository;
import org.springframework.data.cassandra.repository.Query;

public interface OrderByIdRepository
        extends CassandraRepository<OrderById, UUID> {

    @Query("""
        SELECT order_id, status
        FROM orders_by_id
        WHERE order_id = ?0
        """)
    Optional<OrderById> findThinEntity(UUID id);
}
```

**This example illustrates a risk, not a recommended pattern.** The CQL selects only `order_id` and `status`, yet the return type is still `OrderById`, which has many properties. Depending on the mapping, constructor, and Spring Data version, the entity may be instantiated with missing data or fail to materialize if required fields are absent.

Even if instantiated, unselected fields such as `totalAmount`, `note`, and `paid` **must not be treated as the true state in Cassandra**. It is especially dangerous when doing:

```java
OrderById partial = repository.findThinEntity(id).orElseThrow();

// Do not modify a few fields on a partial entity and then save the whole entity.
// repository.save(partial);
```

A `save` operation uses **the provided object state and Spring Data's write strategy**. Depending on null handling, mapping, and generated statements, the application can introduce unintended changes—even clearing or overwriting values of unloaded columns. Never assume unselected fields are automatically protected by the persistence layer.

**Rule of thumb:** if you need an object for **display**, return a projection/DTO; if you need to **update just a few columns**, use an explicit CQL partial update; if you must save the whole entity, read the complete data by key first and manage concurrency.

### Another risk: omitting the primary key from SELECT

An entity is identified by `@PrimaryKey` or `@PrimaryKeyClass`. If a query omits necessary key components, the returned object may lack a full ID, making it unsuitable for `findById`, updates, or deletes. When designing a projection for a query, include the key fields needed for **identity, pagination/cursors, and follow-up operations**.

## 6. Solution A: interface projection exposing only selected fields

In Spring Data Cassandra versions that support interface projections, you can declare:

```java
import java.util.UUID;

public interface OrderSummaryView {
    UUID getOrderId();
    String getStatus();
}
```

Repository:

```java
import java.util.Optional;
import java.util.UUID;

import org.springframework.data.cassandra.repository.CassandraRepository;
import org.springframework.data.cassandra.repository.Query;

public interface OrderByIdRepository
        extends CassandraRepository<OrderById, UUID> {

    @Query("""
        SELECT order_id, status
        FROM orders_by_id
        WHERE order_id = ?0
        """)
    Optional<OrderSummaryView> findSummaryById(UUID id);
}
```

**Design significance:** `OrderSummaryView` **has no** getters for `paid`, `retryCount`, or `note`. As a result, the service/UI layer cannot accidentally read unselected fields as if they had been loaded.

Keep in mind:

- Projection applicability, materialization mechanism, and naming strategy depend on the **Spring Data Cassandra version** and repository method form. Verify this example with an integration test; if specific constructors or aliases are needed, use an explicit DTO or manual row mapping.
- The `orderId` property name must map to the CQL column `order_id` through the corresponding metadata/mapping. Do not alter aliases or property names arbitrarily without verifying.
- An interface projection is a **read view**, not a full entity to pass to `save`.
- If a projection declares a getter whose column is missing from `SELECT`, the getter's value must not be treated as a valid business default; **align the projection and `SELECT`**.

A projection that narrows Java properties while **still running `SELECT *`** does not necessarily reduce bytes read from Cassandra. To cut server response size, verify that the CQL statement actually selects only the required columns.

## 7. Solution B: explicit DTO with RowMapper/CqlTemplate

When you want complete control over selected columns and decoding, use a DTO:

```java
import java.math.BigDecimal;
import java.util.UUID;

public record OrderCard(
    UUID orderId,
    String status,
    BigDecimal totalAmount
) {
}
```

Query:

```sql
SELECT order_id, status, total_amount
FROM shop_demo.orders_by_id
WHERE order_id = ?;
```

With the Java Driver, map the specific columns:

```java
Row row = session.execute(statement.bind(id)).one();
if (row == null) {
    return Optional.empty();
}

return Optional.of(new OrderCard(
    row.getUuid("order_id"),
    row.getString("status"),
    row.getBigDecimal("total_amount")
));
```

In this example, `statement` is a `PreparedStatement` prepared from the CQL above, and the method returns `Optional<OrderCard>`. All three required columns **appear in `SELECT`**; you can explicitly decide how to handle `total_amount` if it was selected yet is `null`.

`CqlTemplate` can also use a `RowMapper` when mapping below the entity level:

```java
import java.util.List;

import org.springframework.data.cassandra.core.cql.CqlTemplate;

List<String> versions = cqlTemplate.query(
    "SELECT release_version FROM system.local",
    (row, rowNum) -> row.getString("release_version")
);
```

This last snippet illustrates `CqlTemplate`'s mapping API, **without user input**. For domain queries with dynamic parameters, use bind markers or prepared statements per your current version's API; never concatenate HTTP UUIDs/strings into CQL.

### Should you choose an interface, record, or entity?

| Need | Result type | Benefit |
| --- | --- | --- |
| A list page needing only ID/status | Interface projection or record DTO | Carries no unselected fields |
| Data with display logic/multiple sources | Application-layer DTO | API contract decoupled from schema |
| CRUD needing the full state of a row | Fully mapped entity | Fits `save`, mapping, and controlled update flows |
| Custom CQL, CQL functions, custom aggregation | `RowMapper`/DTO via `CqlTemplate` or `CqlSession` | Exact control over result columns and types |
| Partition history pagination | DTO with key/cursor fields | Preserves the data needed to advance pages |

A DTO can still have `status == null` if the column was selected and is genuinely null. **A DTO does not solve every nullability concern**, but it eliminates the serious confusion between **an unselected field** and **a field appearing to carry an entity default**.

## 8. Where should default values live?

Distinguish **display defaults** from **meaningful business values**:

```java
public record OrderCardResponse(
    UUID orderId, String status, String statusLabel
) {
    static OrderCardResponse from(OrderSummary summary) {
        String label = summary.status() == null
            ? "No status"
            : summary.status();
        return new OrderCardResponse(
            summary.orderId(),
            summary.status(),
            label
        );
    }
}
```

`"No status"` is a **presentation fallback**, not a value stored in Cassandra. Do not let a UI display fallback silently write a new business status back to `status`.

| Where to put a default | Appropriate when | What to avoid |
| --- | --- | --- |
| HTTP response/DTO view | Only displaying a UI placeholder | Accidentally writing the placeholder into the database |
| Application service | Business rules genuinely define a default on creation | Using a default to mask a projection missing a column |
| Constructor/value object | Enforcing invariants on a newly constructed object | Treating constructor values as proof of database state |
| CQL `INSERT`/`UPDATE` | Writing a real, well-defined value | Assuming Cassandra fills defaults automatically like SQL |
| Migration/backfill | Normalizing legacy rows after adding a column | Overwriting nulls that carry distinct business meaning |

In a typical Cassandra model, there is no flexible `DEFAULT` column mechanism like in many RDBMSs. **Domain defaults should be defined at write time**; when reading legacy rows, apply an explicit compatibility strategy rather than guessing from an incompletely projected entity.

### When can a selected column's `null` be a valid value?

`note` may validly be absent, whereas `status` may be required by business rules. When reading:

- Selected `note` and it is null: return `null` or omit the note in the UI.
- Selected `status` and it is null: report a data-quality issue or apply an intentionally designed fallback.
- Did not select `status`: **no basis** to decide the status, and you must never assume `PENDING`.

For counts, amounts, or boolean flags, use `Integer`, `BigDecimal`, and `Boolean` in read DTOs when you must distinguish **missing values** from **actual `0`/`false` values**. Even so, nullable wrappers do not prove a field was selected; the projection contract must guarantee the column is selected.

## 9. Projections and pagination in Cassandra

Pagination is especially critical because a narrow projection **does not eliminate** the cost of querying multiple partitions.

To list the latest orders by customer and day, a query-driven table:

```sql
CREATE TABLE IF NOT EXISTS shop_demo.orders_by_customer_day (
    customer_id uuid,
    day_bucket date,
    created_at timestamp,
    order_id uuid,
    status text,
    total_amount decimal,
    note text,
    PRIMARY KEY ((customer_id, day_bucket), created_at, order_id)
) WITH CLUSTERING ORDER BY (created_at DESC, order_id ASC);
```

CQL for the list page:

```sql
SELECT created_at, order_id, status, total_amount
FROM shop_demo.orders_by_customer_day
WHERE customer_id = ?
  AND day_bucket = ?
LIMIT ?;
```

In this example:

1. `customer_id` and `day_bucket` are the **partition key**, supplied in `WHERE` to scope access to a single partition.
2. `created_at` and `order_id` are **clustering columns**, selected because they may be needed for display, ordering, and business cursors.
3. `note` is not selected because the list screen does not need notes.
4. `LIMIT ?` caps the maximum rows returned by CQL; validate the limit at the API boundary.
5. If using driver paging state, distinguish it from `LIMIT` and page size.

### `LIMIT` differs from page size and cursor

| Concept | Meaning | Risk if misunderstood |
| --- | --- | --- |
| `LIMIT 100` | CQL caps maximum rows returned by the query | Does not mean the UI automatically gets four 25-row pages |
| Driver page size 25 | Target row count per fetch from Cassandra | Iterating the whole `ResultSet` can keep fetching additional pages |
| Paging state | Continuation position for a specific query and parameters | Must not be used as an arbitrary offset or authorization token |
| API cursor | Opaque token managed by the application | Must be bound to tenant, partition, filters, and sort direction |

In production systems, use `Slice`/paging state mechanisms suited to **Spring Data Cassandra or the Java Driver** for your chosen version, rather than building SQL-like `OFFSET` pagination. Paging state can depend on the CQL text, bound values, page size, and protocol/driver format; never reuse a token with an altered query or projection.

**Changing the selected column list can invalidate the statement a cursor is bound to.** Therefore, when modifying the projection of a cursor-enabled API, version the token or reject stale cursors cleanly.

### Unfetched rows from pagination differ from unselected fields

A page containing only 25 **rows** does not mean those 25 rows are missing columns because later pages have not been read yet. Within every returned row, the `SELECT` clause still governs **which columns appear**. These are two orthogonal dimensions:

- **Projection:** restricts the set of **columns** per row.
- **Pagination:** splits the set of **rows** into smaller chunks loaded incrementally.

```mermaid
flowchart LR
    A["1000 rows x 8 columns"] --> B["Projection: select 4 columns"]
    B --> C["1000 rows x 4 columns"]
    C --> D["Pagination: 25 rows per page"]
    D --> E["Current page: 25 rows x 4 columns"]
```

Selecting fewer columns can shrink payload/mapping work, yet **it does not create an index** or make filtering by `status` efficient if the schema does not support it. When reading across multiple days, the service must query the corresponding buckets and merge results; a single partition's paging state does not represent multi-partition history.

### Which columns must be selected for a cursor?

If using **driver paging state**, the application does not necessarily need to compute continuation keys from displayed columns; the driver manages query state. However, if the application builds a **keyset cursor**, merges across partitions, or deduplicates rows, it needs stable identity and ordering fields—for example `(day_bucket, created_at, order_id)` alongside customer/tenant from context.

Do not assume Cassandra automatically attaches key columns to a DTO when they are omitted from `SELECT`. Design the projection to include all fields needed for both the API contract and the chosen cursor strategy.

## 10. Never use a partial entity to write back

Suppose the UI only requests changing an order's `status`:

```http
PATCH /orders/{orderId}
Content-Type: application/json

{"status":"SHIPPED"}
```

Avoid doing this:

```text
SELECT order_id, status
-> materialize OrderById with other fields unloaded
-> set new status
-> save(partialEntity)
```

Because the object holds only the projected data, saving the whole entity can corrupt other columns depending on mapping/null-handling behavior. Instead, use an explicit column-targeted **partial update**:

```sql
UPDATE shop_demo.orders_by_id
SET status = ?
WHERE order_id = ?;
```

Repository example:

```java
import java.util.UUID;

import org.springframework.data.cassandra.repository.CassandraRepository;
import org.springframework.data.cassandra.repository.Modifying;
import org.springframework.data.cassandra.repository.Query;

public interface OrderByIdRepository
        extends CassandraRepository<OrderById, UUID> {

    @Modifying
    @Query("UPDATE orders_by_id SET status = ?1 WHERE order_id = ?0")
    void updateStatus(UUID id, String newStatus);
}
```

The statement references only the `status` column. **It still carries Cassandra upsert semantics**: if the ID does not yet exist, an unconditional update can create a row containing only `status`. If business rules require "update only existing orders", enforce conditions—such as LWT `IF EXISTS` or `IF status = ...` where appropriate—and inspect `[applied]` through an API with a clear result contract.

**Do not treat read-then-update as a transaction.** Another request can alter the status between the two operations; raising the consistency level does not turn two separate statements into an atomic conditional operation.

## 11. Schema evolution: adding columns and historical data

Suppose you add a `priority` column:

```sql
ALTER TABLE shop_demo.orders_by_id
ADD priority text;
```

Earlier rows do not automatically acquire the business value `priority = 'NORMAL'`. When executing `SELECT priority` on legacy rows, the application may receive `null` and must decide what `null` means.

A rollout process:

1. **Define semantics:** does an absent `priority` truly mean `NORMAL`, or must "unspecified" remain distinct?
2. **Update writers:** when creating new orders, write `priority` according to the new rule.
3. **Update readers:** select the new column in projections as needed; apply intentional display/domain fallbacks.
4. **Backfill legacy data:** only if required by business rules, using a rate-limited process that protects cluster load.
5. **Reconcile:** verify legacy rows, new rows, and rolling deployments where old and new application versions run concurrently.
6. **Update cursors/contracts:** if the column list or query order changes, ensure old cursors are handled safely.

While old application versions or pre-migration schemas coexist, avoid deploying a `SELECT priority` query **before the column exists in Cassandra**. A column missing from the schema differs from a schema column whose cell value is `null` in a given row.

### Nulls, TTL, and tombstones

A value whose TTL has expired or that was deleted via `DELETE` can be read as `null` when the column is selected. That is **an observed result from Cassandra**, not an omission from `SELECT`. Tombstones, repair, and compaction affect data lifecycle and performance, yet projections must not be used to guess why a value is `null`.

With multiple denormalized read models, extra care is needed: if one table has not yet synchronized a new value, its DTO may show stale or `null` data; reading a projection from another table does not eliminate consistency lag across tables.

## 12. Testing properly: do not check only the final JSON

An integration test against real Cassandra should prepare rows with clearly distinct data states:

| Test case | Data state | CQL | Expectation |
| --- | --- | --- | --- |
| Column has a value | `paid = true`, `retry_count = 3` | Select only `order_id, status` | DTO omits paid/retry; never infer `false`/`0` |
| Column has no value | `note` never written | Select `order_id, note` | Row exists, `note` column is selected and reads `null` |
| No row exists | Non-existent ID | Select `order_id, status` | No `Row` / `Optional.empty()` |
| Entity missing key | Query omits primary key | Materialize into entity | Detect insufficient data or mapping error; never save |
| Strict constructor | Constructor requires `totalAmount` | Select only ID/status | Record version-specific materialization behavior |
| Primitive field | Entity has `boolean paid` | Omit `paid` | Never treat `false` as a business conclusion |
| Column added after migration | Legacy row lacks `priority` | Select `priority` | Handle `null` per agreed contract |
| First and next pages | Multiple rows in same partition | Projection + paging | Correct row count and order; cursor columns preserved |

### Minimum test workflow

1. Create the table and seed a row with `paid=true`, `retry_count=3`, `status=PAID`.
2. Execute `SELECT order_id, status` and verify result metadata **does not contain** `paid` or `retry_count`.
3. Execute `SELECT order_id, status, paid, retry_count` and confirm the real values are `true` and `3`.
4. Query a non-existent ID and confirm `Row == null` or `Optional.empty()` rather than an empty object.
5. Run the repository projection/DTO on the **exact Spring Data Cassandra version**, verifying column names and return types.
6. Test a partial update, confirming untouched columns remain intact and non-existent IDs behave as required.
7. Test page size, paging state, projection changes, and concurrent writes during traversal.

**Unit tests with mocks do not prove** that Spring Data maps the entity properly or that Cassandra returns the expected column definitions. Use unit tests for fallback/business logic; use integration tests for actual mapping behavior and real CQL.

## 13. Common mistakes

| Mistake | Consequence | How to fix |
| --- | --- | --- |
| Treating an unselected column as CQL `null` | Uses unloaded state as real stored data | Distinguish result metadata from cell `null` |
| Inferring `false` from an entity's `boolean paid` | Actual row may have `paid=true` | Projections/DTOs include only selected columns; use wrappers for nullables |
| Entity has field initializer `"PENDING"` | Displays wrong state during partial mapping | Never treat initializers as proof of stored state |
| Query selects only ID/status yet returns full entity and calls `save` | Risk of overwriting/clearing unloaded values | Return a DTO or use CQL partial updates |
| Projection getter asks for a column missing from `SELECT` | Confusing null/error/values | Ensure projections match the selected column list |
| DTO returns null when query finds no rows | Confuses "does not exist" with "null column" | Check `Row` existence before reading columns |
| Calling `Row.getString("note")` without selecting `note` | Column lookup error | Read only columns present in result metadata |
| Using projection while still running `SELECT *` on wide tables | Fails to reduce network bytes as expected | Verify CQL actually selects fewer columns |
| Reusing paging state after changing query/projection | Incompatible cursor or wrong results | Bind cursors to query/version and validate |
| Using `Page`/`count()` casually on large tables | Expensive counting or wide scans | Partition-scoped `Slice`/cursor; avoid arbitrary total counts |
| Uncontrolled write-back of defaults for legacy rows | May alter record semantics | Clear domain rules and planned migrations |
| Increasing timeouts instead of fixing fan-out | Cluster load and tail latency stay high | Design tables around queries; monitor partitions and tombstones |

## 14. Practice exercises

**Exercise 1 — Three distinct states:** Using `orders_by_id`, write three CQL statements demonstrating: `note` omitted; `note` selected on a row where `note` is null; querying a non-existent ID. Explain the differences in result metadata and returned row count.

**Exercise 2 — Primitives vs. wrappers:** An entity has `boolean paid`, `int retryCount`, and `String note`. A query selects only ID and status. Why can displaying `false`, `0`, `null` from a partially populated entity be wrong? Write an `OrderSummary` without those fields.

**Exercise 3 — Interface projection:** Create `OrderSummaryView` with `getOrderId()` and `getStatus()`, plus a repository method selecting only `order_id, status`. Write an integration test and explain why `save` must not be called with the projection result.

**Exercise 4 — DTO and driver:** Write a `PreparedStatement` reading `order_id, status, total_amount` and map it into a record DTO. Handle non-existent rows and a `null` `total_amount` without assigning an incorrect business default.

**Exercise 5 — Partial update:** A PATCH API only updates status. Write `UPDATE ... SET status = ? WHERE order_id = ?`, demonstrating that `note` and `total_amount` are not touched in the command. Explain upsert behavior for non-existent IDs and when `IF EXISTS` is needed.

**Exercise 6 — Pagination:** `orders_by_customer_day` has 8 columns, but the list page needs only four. Design a projection including the fields needed for a cursor, distinguishing `LIMIT`, page size, and paging state when reading across seven days.

**Exercise 7 — Schema evolution:** Add `priority text` for legacy orders. Propose a strategy for defaults on new orders, fallbacks when reading old orders, backfilling if needed, and testing while two application versions run side by side.

### Self-check questions

1. Does omitting a column from `SELECT` mean its CQL value is `null`?
2. Why does `Row == null` differ from `row.isNull("note")`?
3. What are the Java defaults for `boolean` and `int`, and why are they dangerous in partial entities?
4. Do `@Column` or field initializers create default values in Cassandra?
5. Why is a projection containing only ID/status better for lists than returning a full entity missing columns?
6. When do you need to select clustering columns to construct a keyset cursor?
7. Which dimensions do `LIMIT`, page size, and paging state each constrain?
8. Should you call `repository.save` on an entity loaded from a `SELECT` of only a few columns?
9. When adding a new column, why don't existing rows automatically receive a business default?
10. Which test proves Spring Data mapping truly handles selected and unselected columns properly?

## Conclusion

In **Spring Data Cassandra**, projections trim the columns returned for a read path, yet **omitting a column does not mean its value is `null`, `0`, or `false` in Cassandra**. Those values may merely be Java defaults when an object is only partially mapped—or mapping may fail altogether if a constructor requires missing data. Use DTOs/interface projections matching the exact columns to read; check result metadata when working with the Java Driver; distinguish missing rows from null cells; and never save a partial entity back as though it were complete. When combining with pagination, preserve key/cursor fields, bound partition count, and ensure paging state matches the exact query. Display defaults and business defaults must have explicit contracts rather than being guessed from columns omitted from `SELECT`.
