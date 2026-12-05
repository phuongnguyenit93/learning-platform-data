# @Transient and @ReadOnlyProperty

When mapping an **entity** to an **Apache Cassandra** table with **Spring Data Cassandra**, not every Java property needs to be both read from and written to CQL. Two annotations that are easily confused are **`@Transient`** and **`@ReadOnlyProperty`**: both prevent a property from being written through entity mapping, yet **only one of them is still mapped when reading data from Cassandra**.

This lesson belongs to the **Entity Mapping** chapter of the **SPRING_DATA_CASSANDRA** module. After learning it, you will be able to distinguish the two annotations, pick the right one for computed fields or fields owned by another process, understand their impact on repositories, `CassandraTemplate`, CQL, schemas, and paging, and avoid pitfalls in distributed data models.

## 1. Side-by-Side Comparison

| Criterion | `@Transient` | `@ReadOnlyProperty` |
| --- | --- | --- |
| Treated by Spring Data as a persistent property mapped from Cassandra? | **No** | **Yes**, the property still participates in read mapping |
| Reads column value from CQL results into the entity? | **No** | **Yes**, if the matching column is present in the result and mapping is valid |
| Included in generated `INSERT`/`UPDATE` statements for the entity? | **No** | **No** |
| Requires a corresponding column in the Cassandra table? | No, because the field is excluded from mapping | Yes, if you want to read values from that column |
| Typical use cases | UI state, temporary caches, computed values used only in Java | Columns written by another service, batch job, or separate CQL statement that this entity only reads |
| Automatically protects the column from all CQL writes? | Not applicable | **No**: the annotation only restricts writes managed by entity mapping |

**Quick rule of thumb:** if a property is **not stored in the table**, use `@Transient`. If it **is a real column in Cassandra** that the application needs to read without having **repositories/templates overwrite it** on entity save, use `@ReadOnlyProperty`.

Both annotations belong to **Spring Data Commons**:

~~~java
import org.springframework.data.annotation.Transient;
import org.springframework.data.annotation.ReadOnlyProperty;
~~~

Do not confuse Spring Data's `@Transient` with `jakarta.persistence.Transient` from JPA or Java's `transient` keyword. They belong to different mechanisms; when working with Spring Data Cassandra, use `org.springframework.data.annotation.Transient`.

## 2. Business Example: Orders and Risk Assessment Score

Suppose an e-commerce application uses Cassandra to store **orders by customer and day**. The Order Service is responsible for writing `amount` and `status`. A separate analytics service runs asynchronously and writes `risk_level`, such as `LOW` or `HIGH`. The UI also needs a `display_label` formatted from the loaded values, though that label does not need to be stored in Cassandra.

Data ownership split:

~~~text
Order Service ──writes──> amount, status
                        |
                        v
             Cassandra: orders_by_customer_day
                        ^
                        |
Risk Service ──writes──> risk_level

Order Reader ──reads──> status + risk_level
                        |
                        v
              displayLabel only exists in Java
~~~

Example CQL schema:

~~~sql
CREATE KEYSPACE IF NOT EXISTS commerce_ks
WITH replication = {
    'class': 'NetworkTopologyStrategy',
    'dc1': 3
};

CREATE TABLE IF NOT EXISTS commerce_ks.orders_by_customer_day (
    customer_id uuid,
    order_day   date,
    placed_at   timestamp,
    order_id    uuid,
    amount      decimal,
    status      text,
    risk_level  text,
    PRIMARY KEY ((customer_id, order_day), placed_at, order_id)
) WITH CLUSTERING ORDER BY (placed_at DESC, order_id DESC);
~~~

`(customer_id, order_day)` is the **composite partition key**; `placed_at` and `order_id` are **clustering columns**. This example uses datacenter name `dc1` and RF = 3 for illustration; a real cluster must have a matching topology. Do not use RF = 3 in a single-node environment and assume three replicas exist.

The table includes `risk_level` because we **want to read** its real value from Cassandra. The table **does not have a `display_label` column**, because it is a transient application-computed value. That is a crucial distinction when designing entities.

## 3. Mapping the Entity with Both Annotations

A concise Java example:

~~~java
import java.io.Serializable;
import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;
import java.util.UUID;

import org.springframework.data.annotation.ReadOnlyProperty;
import org.springframework.data.annotation.Transient;
import org.springframework.data.cassandra.core.cql.Ordering;
import org.springframework.data.cassandra.core.cql.PrimaryKeyType;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyClass;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;
import org.springframework.data.cassandra.core.mapping.Table;

@PrimaryKeyClass
public class OrderKey implements Serializable {

    @PrimaryKeyColumn(name = "customer_id", ordinal = 0,
                      type = PrimaryKeyType.PARTITIONED)
    private UUID customerId;

    @PrimaryKeyColumn(name = "order_day", ordinal = 1,
                      type = PrimaryKeyType.PARTITIONED)
    private LocalDate orderDay;

    @PrimaryKeyColumn(name = "placed_at", ordinal = 2,
                      type = PrimaryKeyType.CLUSTERED,
                      ordering = Ordering.DESCENDING)
    private Instant placedAt;

    @PrimaryKeyColumn(name = "order_id", ordinal = 3,
                      type = PrimaryKeyType.CLUSTERED,
                      ordering = Ordering.DESCENDING)
    private UUID orderId;

    // Add appropriate constructors, getters/setters, and equals/hashCode.
}

@Table("orders_by_customer_day")
public class OrderRow {

    @PrimaryKey
    private OrderKey key;

    @Column("amount")
    private BigDecimal amount;

    @Column("status")
    private String status;

    // Real column, managed by Risk Service.
    @ReadOnlyProperty
    @Column("risk_level")
    private String riskLevel;

    // Application-only: no display_label column.
    @Transient
    private String displayLabel;

    public void refreshDisplayLabel() {
        displayLabel = status
                + (riskLevel == null ? "" : " / risk=" + riskLevel);
    }

    // Add constructors/getters/setters matching the mapping strategy.
}
~~~

This example assumes the application connects to the `commerce_ks` keyspace. The snippet illustrates metadata and read/write behavior; to compile, place `OrderKey` and `OrderRow` into appropriate files/classes, add constructors/accessors, and implement key values according to your Java/Spring Data conventions.

Three property groups in `OrderRow`:

1. **Regular:** `amount` and `status` are mapped for both reading and writing through the entity.
2. **Read-only via entity:** `riskLevel` maps to column `risk_level`, but Spring Data Cassandra **omits this column from entity-generated insert/update statements**.
3. **Excluded from mapping:** `displayLabel` is neither read from CQL nor written to Cassandra. `refreshDisplayLabel()` is pure Java logic and **does not run automatically when the entity is materialized**, unless the application explicitly calls it.

In many applications, `displayLabel` is even better computed directly via a getter or in a DTO/view model to avoid holding potentially stale state. Here the `@Transient` field is retained to illustrate the exact mapping behavior.

## 4. Behavior When Writing via Repository or CassandraTemplate

Synchronous repository:

~~~java
public interface OrderRepository
        extends CassandraRepository<OrderRow, OrderKey> {
}
~~~

When calling:

~~~java
order.setStatus("PAID");
order.setRiskLevel("HIGH");
order.setDisplayLabel("Paid / risk=HIGH");

orderRepository.save(order);
~~~

**What happens?**

- `status` is a regular property: the value `PAID` **is included in the corresponding entity write statement**.
- `riskLevel` is annotated with `@ReadOnlyProperty`: the `HIGH` value just set on the object **is omitted from entity-bound INSERT/UPDATE statements**.
- `displayLabel` is annotated with `@Transient`: it does not participate in mapping or persistence.

Therefore, **simply changing `riskLevel` on the object and calling `save()` will not update the `risk_level` column in the table**. Likewise, `save()` does not refresh `riskLevel` from Cassandra after writing; the Java object may still hold the caller-set value while the database holds something else.

With `CassandraTemplate`, write operations **based on mapped entities** also honor read-only/transient metadata. However, direct CQL APIs or manually constructed statements **are not automatically constrained by entity annotations**.

For example, the Risk Service can update the column using an explicit CQL statement:

~~~sql
UPDATE commerce_ks.orders_by_customer_day
SET risk_level = 'HIGH'
WHERE customer_id = ?
  AND order_day = ?
  AND placed_at = ?
  AND order_id = ?;
~~~

Note that the update query uses the **full primary key** of the example table. This is a separate CQL write path; `@ReadOnlyProperty` in the Order Service's entity does not stop another service from running that statement. To enforce true write permissions, rely on **CQL authorization, credential management, and API boundaries** rather than Java annotations alone.

**Note on upserts and overwrites:** Cassandra has upsert semantics, using timestamps to resolve concurrent writes. Adding `@ReadOnlyProperty` keeps an entity write path from actively sending a column owned by another service, but it does not create a cross-service transaction or guarantee other fields won't be overwritten during concurrent updates.

## 5. Behavior When Reading from Cassandra

Suppose the CQL query below reads a single row (`?` marks bound parameters):

~~~sql
SELECT customer_id, order_day, placed_at, order_id,
       amount, status, risk_level
FROM commerce_ks.orders_by_customer_day
WHERE customer_id = ?
  AND order_day = ?
  AND placed_at = ?
  AND order_id = ?;
~~~

When Spring Data Cassandra maps the result into `OrderRow`:

- `key`, `amount`, and `status` are populated from their corresponding columns.
- `riskLevel` receives the row's `risk_level` value, such as `HIGH`.
- `displayLabel` is **not** read from CQL. On a newly materialized object with no extra assignment, it typically retains its default value (`null`).

The application can compute the label after reading:

~~~java
OrderRow order = orderRepository.findById(orderKey)
        .orElseThrow();

// riskLevel is mapped from risk_level if the column is in the result.
order.refreshDisplayLabel();
String label = order.getDisplayLabel();
~~~

Two requirements when reading `@ReadOnlyProperty`:

1. **The column must exist in the schema** if the application expects queries to read it. Adding `@ReadOnlyProperty` to an entity neither populates values nor modifies an existing table.
2. **The query must return that column.** If a query uses a projection that omits `risk_level`, `riskLevel` will not magically appear in the entity. Do not assume every `SELECT` fetches all columns.

If the Risk Service has not yet written `risk_level` for an order, the Java field will be `null`. Cassandra does not compute risk levels from annotations. Handle the "assessment pending" state in business logic.

## 6. `@Transient` Excludes from Persistence, Not an API Redaction Mechanism

In Spring Data Cassandra, `@Transient` tells the mapper that a property **is not a persistent column**. This is an ORM/ODM mapping decision, not a JSON serialization or security policy.

Example:

~~~java
@Transient
private String internalUiHint;
~~~

This field is neither read nor written as a column by Cassandra converters. Yet if it has a public getter:

~~~java
public String getInternalUiHint() {
    return internalUiHint;
}
~~~

a JSON serializer like Jackson **can still include it in API responses**, depending on serializer configuration. To hide fields from JSON, handle it separately with DTOs, `@JsonIgnore`, or serialization rules. Never use `@Transient` expecting it to automatically strip sensitive data from HTTP responses.

Likewise, the annotation **does not make a Java object immutable**. Code can still assign `displayLabel`, and that value stays in memory until changed or garbage-collected.

### How Does `@Transient` Differ from Java's `transient` Keyword?

~~~java
// Instructs Spring Data mapping:
@Transient
private String derivedLabel;

// For Java Serialization; should not be treated as equivalent:
private transient String serializationHint;
~~~

The `transient` keyword belongs to Java Serialization. Spring Data follows its own mapping rules, and Spring Data Cassandra documentation recommends the **`@Transient` annotation** to exclude a property from persistence. If a field must be excluded from Cassandra as well as JSON or Java Serialization, configure **each mechanism separately**.

### Constructors and Non-Persistent Properties

Spring Data needs to instantiate objects and bind properties read from CQL. Avoid making a `@Transient` property a **required parameter** that a persistence constructor expects from Cassandra: the converter has no column value to materialize it. For immutable entities, design constructors/factories and default values clearly, or compute transient state via methods/DTOs instead of requiring a converter to supply a non-existent column.

For `@ReadOnlyProperty`, the property **is still mapped for reads**, so its data type, column name, and object instantiation must match actual CQL data.

## 7. `@ReadOnlyProperty` Is Readable, Not a "Computed" Column

In some relational databases, developers are used to fields populated automatically by database triggers or computed columns. In Cassandra, **do not assume such auto-generation exists** simply because you added `@ReadOnlyProperty`.

The source of a read-only value must be explicitly defined:

| Data Source | Suitable for `@ReadOnlyProperty`? | Notes |
| --- | --- | --- |
| Another service writing the same CQL column | Yes | Must coordinate lifecycle, consistency, and write permissions |
| Batch job computing and writing the value | Yes | May read stale/empty values before the job finishes |
| Data from a materialized view or separate read table | Depends on design | View/table must have compatible schema and mapping; no automatic JOINs on read |
| Java getter computed from other fields | Usually a method or `@Transient` | No need to add a column just for locally derivable values |
| Field that the same repository needs to write on save | **Not recommended** | `@ReadOnlyProperty` causes mapped inserts/updates to skip the field |

In Cassandra, **reading a column** also depends on consistency level, replica state, and when the writer performed its update. For example, Order Service writes `status=PAID`, and Risk Service writes `risk_level=HIGH` a few seconds later. A read between the two steps may observe the new `status` while `risk_level` is still missing or stale.

`@ReadOnlyProperty` does not solve cross-service consistency; define business contracts, "pending" states, completion timing, and appropriate consistency/processing paths.

## 8. Choosing the Right Annotation to Avoid Schema Drift

Suppose column `risk_level` truly exists in Cassandra. If you mistakenly use:

~~~java
@Transient
private String riskLevel;
~~~

the entity **will not read** `risk_level`, even though the data sits in the table. Using `@ReadOnlyProperty` paired with the column name is the right choice when the goal is read-without-write:

~~~java
@ReadOnlyProperty
@Column("risk_level")
private String riskLevel;
~~~

Conversely, if you add:

~~~java
@ReadOnlyProperty
@Column("display_label")
private String displayLabel;
~~~

when the table **has no `display_label` column**, the mapper cannot synthesize a label from `status`. A query/statement selecting a non-existent column will be rejected by Cassandra. If you only want a display label, compute it in Java or a DTO; if you truly want to store the label, design a proper column and writer.

**Schema action is not a safe migration tool.** Adding or changing annotations does not automatically alter existing tables. For production, manage schemas via reviewed CQL migrations rather than letting the application recreate tables to patch mapping mismatches.

## 9. Impact on Keys, Queries, and Performance

These two annotations only affect **property mapping selection**; they do not change partitioning or clustering order in Cassandra.

In our example:

~~~sql
PRIMARY KEY ((customer_id, order_day), placed_at, order_id)
~~~

Therefore:

- Querying a customer's daily history still requires `customer_id` and `order_day` to locate the partition.
- `risk_level` is a regular column. Marking it `@ReadOnlyProperty` **does not create an index** and does not make `WHERE risk_level = 'HIGH'` a partition-routed query.
- `displayLabel` is marked `@Transient`; it **does not exist in CQL**, so you cannot use `WHERE display_label ...` or `ORDER BY display_label` in Cassandra.
- When reading many rows, `risk_level` still adds to network payload size. If unused in a particular view, consider a query/projection selecting only the needed columns.
- Paging with paging state and `LIMIT` is still required when partitions hold many rows; annotation choices do not fix oversized partitions, tombstones, or hot partitions.

Example query with full partition key and row limit:

~~~sql
SELECT customer_id, order_day, placed_at, order_id,
       amount, status, risk_level
FROM commerce_ks.orders_by_customer_day
WHERE customer_id = ?
  AND order_day = ?
LIMIT 30;
~~~

With reactive repositories or `ReactiveCassandraTemplate`, results may be wrapped in `Flux`/`Mono`, yet **the mapping rules of `@Transient` and `@ReadOnlyProperty` remain unchanged**. Likewise, reactive I/O does not make a query missing its partition key fast.

## 10. Three Practical Scenarios

### Scenario A — UI-Only Derived Field

The UI needs to display `"PAID / 250.00 USD"`, formatted from `status` and `amount`.

~~~java
@Transient
private String formattedSummary;
~~~

Choose `@Transient` if this is temporary state stored on the entity; or even better, use a computed getter or an API-specific DTO. There is no reason to add a Cassandra column solely for presentation.

### Scenario B — Analytics Output Written by Another Service

The Risk Service is responsible for writing `risk_level`. The Order Service only reads it for display and must not overwrite it when saving `OrderRow`.

~~~java
@ReadOnlyProperty
@Column("risk_level")
private String riskLevel;
~~~

Choose `@ReadOnlyProperty`. If you also want to block updates from the Order Service at the database level, enforce credentials/roles and API boundaries; annotations **do not replace security controls**.

### Scenario C — Temporary Debug Field on an Entity

During request handling, code attaches a debug note to the object, and it must never appear in CQL:

~~~java
@Transient
private String debugNote;
~~~

Note that `debugNote` may still appear in JSON responses if a serializer sees its getter; manage API contracts and sensitive data separately from Cassandra mapping.

## 11. Verifying Real Behavior with CQL and Java

In a lab environment with test data, you can run through these steps:

1. Create the example table and use CQL to insert a valid order with `risk_level='LOW'`. UUID and timestamp values must be valid literals or bound parameters.
2. Read the entity through the repository using the full primary key; verify `riskLevel` receives `LOW` while `displayLabel` has not been computed automatically.
3. Set `riskLevel='HIGH'` and `displayLabel='test'` in Java, then call `repository.save(order)`.
4. Read **again from Cassandra** via another session/query or a fresh entity fetch; verify `risk_level` did not change from step 3's save, while `displayLabel` has no storage column.
5. Use an explicit CQL statement from an authorized writer to update `risk_level='HIGH'`, then re-read the entity to confirm the new value maps properly.

To inspect data directly:

~~~sql
SELECT status, risk_level
FROM commerce_ks.orders_by_customer_day
WHERE customer_id = ?
  AND order_day = ?
  AND placed_at = ?
  AND order_id = ?;
~~~

If the new value does not appear immediately, check **write timing, consistency level, replicas, the actual CQL statement, and the read path** before blaming the mapping. Never run `SELECT COUNT(*)` or scan the whole cluster just to test a single property.

When inspecting write statements generated by Spring Data, enable controlled CQL logging in test environments. Avoid logging sensitive values or personal payloads in production logs.

### Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "Both annotations skip writes, so they are equivalent." | `@Transient` **does not map on read**; `@ReadOnlyProperty` still maps **on read**, while skipping mapped writes. |
| "`@ReadOnlyProperty` computes the column value automatically." | It computes nothing; a real writer and CQL column are required. |
| "Marking read-only prevents every service from writing." | Manual CQL and other services can still write; database permissions are needed. |
| "`@Transient` hides the property from REST JSON." | It controls persistence mapping, not API serialization. |
| "Adding a new field to an entity makes Cassandra add the column." | Schemas must be managed separately; existing tables are not safely migrated via annotation edits. |
| "Read-only properties make queries on that column faster." | Annotations do not create partition keys or indexes. |
| "Calling `save()` refreshes all database-managed values." | `save()` does not re-read the entity by default; re-read explicitly to refresh Java state. |
| "A non-persistent property still works as a required persistence constructor parameter." | Converters have no CQL data for a transient property; avoid requiring it as a constructor parameter. |

## 12. Self-Check Questions

**Question 1.** An entity has a `taxPreview` field computed solely from `amount` for display, and Cassandra has no such column. Which annotation do you choose?

**Answer:** `@Transient` (or compute directly via a method/DTO if no state needs to live on the entity).

**Question 2.** Cassandra has a `review_result` column written by a nightly job; the current service wants to read it without overwriting it on `save()`. Which annotation do you choose?

**Answer:** `@ReadOnlyProperty` together with `@Column("review_result")` to map the exact column name.

**Question 3.** Does setting `reviewResult = "PASS"` and calling `repository.save(entity)` update the `review_result` column?

**Answer:** No, not through Spring Data Cassandra's mapped insert/update when the property has `@ReadOnlyProperty`.

**Question 4.** Suppose `@Transient` is placed on `riskLevel` while Cassandra has `risk_level`. Will a `SELECT *` returning that column populate the field in Spring Data?

**Answer:** No. The field is excluded from persistent mapping.

**Question 5.** Does `@ReadOnlyProperty` make `WHERE risk_level = 'HIGH'` efficient across all partitions?

**Answer:** No. Query efficiency depends on partition key structure, clustering keys, indexes, and Cassandra workload; the annotation only affects mapping.

---

**References:** [Spring Data Cassandra — Mapping](https://docs.spring.io/spring-data/cassandra/reference/object-mapping.html), Mapping Annotations section (describing `@Transient` and `@ReadOnlyProperty`); [Spring Data Commons — `ReadOnlyProperty`](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/annotation/ReadOnlyProperty.html). When your project uses a different version, verify the matching API/reference documentation before applying.

**Key takeaway:** `@Transient` excludes a property from both **reading and writing** in Cassandra mapping; `@ReadOnlyProperty` keeps the property for **reading**, while excluding it from entity-generated `INSERT`/`UPDATE` statements. Neither alters the schema, partition key, consistency, or manual CQL statements. Choosing the right annotation clarifies data ownership across services and prevents unintended overwrites in Spring Data Cassandra applications.
