# insert, update, delete, and select by Entity

**`CassandraTemplate`** is the synchronous data manipulation API of **Spring Data Cassandra**. Instead of writing every CQL statement manually, the application can pass Java entities to the template to perform **`insert`**, **`update`**, **`delete`**, and **`select`**. Spring Data uses metadata such as `@Table`, `@PrimaryKey`, `@Column`, and type conversion mechanisms to build queries and map results.

The key point is that **Cassandra does not share the same CRUD semantics as a relational database**. `INSERT` and `UPDATE` statements are both generally *upserts*; the primary key determines which row is written; `DELETE` creates tombstones; and `SELECT` queries must match partition and clustering keys. This lesson belongs to the **CassandraTemplate** chapter of the **SPRING_DATA_CASSANDRA** module: we will practice the four entity-based operations, then examine trade-offs in consistency, paging, and performance.

## 1. Where Does CassandraTemplate Sit in the Architecture?

~~~text
Application service
       |
       v
CassandraTemplate (synchronous)
       |
       +--> Entity metadata: @Table, @PrimaryKey, @Column
       +--> Mapping / custom conversion
       +--> Generates or executes CQL queries based on the invoked API
       |
       v
Java Driver (CqlSession) --> Coordinator --> Partition replicas
~~~

| Component | When to Use? | Notes |
| --- | --- | --- |
| `CassandraRepository` | Common CRUD, interface-based query methods | Does not remove CQL constraints; often backed by `CassandraTemplate` |
| **`CassandraTemplate`** | When you want direct entity operations and to build `Query`/`Update` | Balances object mapping with query control |
| `CqlSession` / direct CQL | When specific CQL statements/features, bind control, and execution options are needed | You manage binding, codecs, and sometimes result mapping manually |
| `ReactiveCassandraTemplate` | Applications using reactive `Mono`/`Flux` streams | Different API, same Cassandra data rules |

The main examples use **Spring Boot 3.x and a compatible Spring Data Cassandra version**. Method signatures may differ across versions; when applying them in a project, verify the API reference for your actual version. The synchronous template can block the calling thread during I/O.

## 2. Preparing a Query-Driven CQL Table

Suppose a feature needs to: **store an order**, **change its status**, **delete an order**, **read by full key**, and **list a customer's most recent orders on a given day**.

Choose a table tailored to those queries:

~~~sql
CREATE KEYSPACE IF NOT EXISTS commerce_ks
WITH replication = {
    'class': 'NetworkTopologyStrategy',
    'dc1': 3
};

CREATE TABLE IF NOT EXISTS commerce_ks.orders_by_customer_day (
    customer_id  uuid,
    order_day    date,
    placed_at    timestamp,
    order_id     uuid,
    status       text,
    total_amount decimal,
    note         text,
    PRIMARY KEY ((customer_id, order_day), placed_at, order_id)
) WITH CLUSTERING ORDER BY (placed_at DESC, order_id DESC);
~~~

The name `dc1` and replication factor 3 are only examples; the cluster must have a matching datacenter/topology. In production, create and evolve schemas through a schema management process rather than letting the application alter tables on every startup.

Reading the key:

~~~text
PRIMARY KEY (
    (customer_id, order_day),   -- composite partition key
    placed_at,                  -- first clustering column
    order_id                    -- second clustering column
)
~~~

- The pair `(customer_id, order_day)` determines the **partition** and token used to route to replicas.
- `placed_at` and `order_id` distinguish and order rows within the partition.
- All four values form the **full primary key of an order** in this table.
- A query listing a customer's orders for a day supplies the complete partition key; the table's default ordering favors newer orders via `placed_at DESC`.

Do not use `PRIMARY KEY (customer_id, order_day, placed_at, order_id)` if the goal is partitioning by customer **and day**: that syntax only has `customer_id` as the partition key, making `order_day` a clustering column.

## 3. Entity Mapping with a Composite Primary Key

Spring Data Cassandra can represent multi-column keys using `@PrimaryKeyClass` and `@PrimaryKeyColumn`. Java example (some imports/boilerplate omitted, assuming classes are placed in appropriate files):

~~~java
@PrimaryKeyClass
public class OrderKey implements Serializable {

    @PrimaryKeyColumn(
        name = "customer_id", ordinal = 0,
        type = PrimaryKeyType.PARTITIONED)
    private UUID customerId;

    @PrimaryKeyColumn(
        name = "order_day", ordinal = 1,
        type = PrimaryKeyType.PARTITIONED)
    private LocalDate orderDay;

    @PrimaryKeyColumn(
        name = "placed_at", ordinal = 2,
        type = PrimaryKeyType.CLUSTERED,
        ordering = Ordering.DESCENDING)
    private Instant placedAt;

    @PrimaryKeyColumn(
        name = "order_id", ordinal = 3,
        type = PrimaryKeyType.CLUSTERED,
        ordering = Ordering.DESCENDING)
    private UUID orderId;

    // Constructor, getters/setters, equals, and hashCode.
}

@Table("orders_by_customer_day")
public class OrderRow {

    @PrimaryKey
    private OrderKey key;

    @Column("status")
    private String status;

    @Column("total_amount")
    private BigDecimal totalAmount;

    @Column("note")
    private String note;

    // Constructor, getters/setters.
}
~~~

The main Java types are `UUID`, `LocalDate`, `Instant`, and `BigDecimal`, mapping to `uuid`, `date`, `timestamp`, and `decimal` in CQL. The entity and key need constructors/accessors compatible with how Spring Data materializes objects; the key value object should properly implement `equals/hashCode`.

**Do not use `@GeneratedValue` out of JPA habit.** Cassandra does not auto-generate keys like an identity column in a relational database. The application must supply a complete, valid primary key before writing, such as generating a `UUID` for `order_id` in the business layer.

## 4. Configuring and Injecting CassandraTemplate

With Spring Boot 3.x, the synchronous dependency is typically:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-data-cassandra</artifactId>
</dependency>
~~~

Configuration example:

~~~yaml
spring:
  cassandra:
    contact-points: 127.0.0.1
    port: 9042
    local-datacenter: dc1
    keyspace-name: commerce_ks
    schema-action: none
~~~

`schema-action: none` means not relying on Spring Data to recreate the schema on startup; the keyspace and tables must already exist. If the application runs in a container, `127.0.0.1` refers to the application's own machine/container, not automatically another Cassandra host.

When auto-configuration is properly enabled, the template can be injected:

~~~java
@Service
public class OrderStorage {

    private final CassandraTemplate template;

    public OrderStorage(CassandraTemplate template) {
        this.template = template;
    }

    // Entity operations are shown in the following sections.
}
~~~

Do not create a new `CqlSession` or `CassandraTemplate` on every HTTP request. Prefer Spring-managed beans with the environment's driver, keyspace, authentication, and TLS settings.

## 5. insert: Creating or Overwriting Values by Primary Key

Using an entity with a complete key:

~~~java
OrderKey key = new OrderKey(
        customerId,
        LocalDate.of(2026, 11, 25),
        Instant.parse("2026-11-25T09:30:00Z"),
        UUID.randomUUID()
);

OrderRow order = new OrderRow(
        key,
        "NEW",
        new BigDecimal("250000.00"),
        "Deliver during business hours"
);

template.insert(order);
~~~

This example assumes `OrderKey` and `OrderRow` have matching constructors, and `template` is an injected bean. The template uses mapping metadata to build a statement corresponding to the entity data. Conceptually, the CQL takes the form:

~~~sql
INSERT INTO commerce_ks.orders_by_customer_day
    (customer_id, order_day, placed_at, order_id,
     status, total_amount, note)
VALUES (?, ?, ?, ?, ?, ?, ?);
~~~

The `?` placeholders represent parameters bound from the entity; never concatenate user input into CQL strings. Metadata can affect which columns actually appear in the statement, such as `@Transient` or `@ReadOnlyProperty` properties.

### The Word "insert" Does Not Guarantee the Row Did Not Previously Exist

Cassandra normally uses **upsert semantics**:

- If the primary key **does not exist**, the write creates the corresponding row.
- If the primary key **already exists**, the values are written to the corresponding columns of that row under timestamp/last-write-wins semantics.
- Writing the same primary key again does not create a second logical record with the same key.
- A successful write does not guarantee "this is the first time it was created."

If business logic requires "create only if it does not already exist," CQL provides **lightweight transactions (LWT)** such as:

~~~sql
INSERT INTO commerce_ks.orders_by_customer_day (
    customer_id, order_day, placed_at, order_id,
    status, total_amount
) VALUES (?, ?, ?, ?, ?, ?)
IF NOT EXISTS;
~~~

This is a **conditional write** with different cost and semantics than a standard write. Do not assume `template.insert(entity)` is equivalent to `INSERT ... IF NOT EXISTS` by default; if LWT is needed, use an API that supports explicit conditions/statements and inspect the **applied result**. Choosing LWT should be based on actual business needs and performance measurements.

### Retries and Idempotency

Generating `UUID.randomUUID()` on every retry of the **same order** can create multiple rows because each gets a new primary key. Generate the order ID **once** when accepting the business request, persist/retain it, and reuse it across retries. Even though normal writes are upserts, the idempotency of a workflow also depends on external side effects and timestamps of concurrent writes.

## 6. update: Writing an Entity Back by Key

Suppose an entity has been read and you want to change its status:

~~~java
OrderRow stored = template.selectOneById(key, OrderRow.class);

if (stored == null) {
    throw new IllegalArgumentException("Order not found");
}

stored.setStatus("PAID");
template.update(stored);
~~~

`template.update(stored)` uses entity metadata to build the write operation. **You must understand which columns your specific Spring Data version includes in the statement**: entity-based writes do not automatically mean "update only the property that just changed" like a JPA *dirty checking* session. Other values on the entity may also be included in the CQL, overwriting prior data or writing nulls with unintended consequences depending on mapping and statement behavior.

### UPDATE in Cassandra Is Also Usually an Upsert

A plain CQL statement:

~~~sql
UPDATE commerce_ks.orders_by_customer_day
SET status = 'PAID'
WHERE customer_id = ?
  AND order_day = ?
  AND placed_at = ?
  AND order_id = ?;
~~~

typically does not require Cassandra to verify the row already existed before updating. If the full key is valid and the row is absent, Cassandra can still create new data for the written values. Therefore:

- **`update(entity)` should not be interpreted as a SQL UPDATE guaranteed to affect exactly one existing row.**
- Calling `selectOneById` followed by `update` does not form an atomic transaction: between the two calls, another writer may update or delete the row.
- When conditions based on current state are required, consider LWT such as `IF status = 'NEW'` and evaluate the cost.

### When You Only Want to Change One Column

Reading the full entity and calling `update(entity)` can generate unnecessary writes and increase conflicts when multiple services manage different columns. For a requirement like "change only `status`," prefer a **partial update** with explicit key conditions:

~~~sql
UPDATE commerce_ks.orders_by_customer_day
SET status = ?
WHERE customer_id = ?
  AND order_day = ?
  AND placed_at = ?
  AND order_id = ?;
~~~

This can be done using the appropriate update/query API on `CassandraTemplate` or a prepared statement on `CqlSession`. Choose the right method for your library version, and inspect the actual CQL rather than assuming every `update(entity)` writes only a single property.

In Cassandra, assigning `null` to a column, deleting a column, or writing with TTL can produce tombstones. How Spring Data handles nulls when generating statements depends on the API/options/version; when you need to distinguish **"skip column"** from **"delete column,"** express that intent explicitly in the write operation and verify against actual CQL.

## 7. delete: Removing a Row by the Entity's Key

To delete an exact order, the application must know the **entire primary key**. With an entity holding the full key:

~~~java
OrderRow stored = template.selectOneById(key, OrderRow.class);
if (stored != null) {
    template.delete(stored);
}
~~~

The corresponding CQL semantics delete the row by key:

~~~sql
DELETE FROM commerce_ks.orders_by_customer_day
WHERE customer_id = ?
  AND order_day = ?
  AND placed_at = ?
  AND order_id = ?;
~~~

Do not pass an entity missing `placed_at` or `order_id` and expect it to delete "just the latest order" according to application logic. Partition and clustering keys must match the target row.

### DELETE Creates Tombstones Rather Than Freeing Disk Space Immediately

Cassandra uses **tombstones** to represent deletions in a distributed system. When data disappears from logical queries and when disk space is reclaimed via compaction are **two different points in time**.

In addition:

- A normal `DELETE` statement is not a check for "whether the row exists" prior to deleting.
- A return value or absence of an exception from the template **should not be interpreted as proof that the row previously existed**.
- Reading before deleting is not atomic; if business logic requires concurrency conditions, use an appropriate conditional mechanism.
- Bulk deletes or deleting a wide partition can generate many tombstones and hurt read latency; do not design pipelines with frequent high-volume write/delete cycles without benchmarking.

If business rules require audit history, a **soft delete** model or immutable event table may be more suitable than physically deleting every change. This decision depends on query requirements, retention, and data compliance.

## 8. select: Reading Exactly One Row by Full Primary Key

`CassandraTemplate` supports reading a single entity by ID:

~~~java
OrderRow order = template.selectOneById(key, OrderRow.class);

if (order == null) {
    // No matching row exists in the current read result.
}
~~~

In this example, `key` is an `OrderKey` object containing all of `customerId`, `orderDay`, `placedAt`, and `orderId`. Logically, the CQL is:

~~~sql
SELECT customer_id, order_day, placed_at, order_id,
       status, total_amount, note
FROM commerce_ks.orders_by_customer_day
WHERE customer_id = ?
  AND order_day = ?
  AND placed_at = ?
  AND order_id = ?;
~~~

For tables using a **composite key**, having only `orderId` is not enough to route a read if the CQL key includes other columns. If a screen needs to "find an order by `order_id` on any day," you need a **dedicated access path**, such as an `order_by_id` table designed for that query, rather than abusing `ALLOW FILTERING`.

### How Does selectOneById Differ from repository.findById?

| API | Typical Return Type | How Missing Rows Are Interpreted |
| --- | --- | --- |
| `template.selectOneById(key, OrderRow.class)` | `OrderRow` or `null` | Check for `null` |
| `repository.findById(key)` | `Optional<OrderRow>` | Check `Optional.empty()` |

Both still require the full primary key and follow the active consistency level. Not finding a row on a read **does not by default prove the data never existed**: it could be due to deletion, TTL, a wrong key/bucket, or Cassandra's consistency/synchronization conditions.

## 9. select: Reading Multiple Entities with Query

A screen displaying the most recent orders for **one customer on one day** does not need to know `placed_at` and `order_id` for each row beforehand, but it must specify the **complete partition key**.

Example using Spring Data Cassandra's query DSL:

~~~java
Query query = Query.query(
        Criteria.where("customer_id").is(customerId)
    )
    .and(Criteria.where("order_day").is(orderDay))
    .limit(20);

List<OrderRow> orders = template.select(query, OrderRow.class);
~~~

CQL meaning:

~~~sql
SELECT customer_id, order_day, placed_at, order_id,
       status, total_amount, note
FROM commerce_ks.orders_by_customer_day
WHERE customer_id = ?
  AND order_day = ?
LIMIT 20;
~~~

In the example schema, rows within a partition are ordered by `placed_at DESC, order_id DESC`. Results retrieve the most recent orders without an extra `ORDER BY`. Note that ordering exists **only within a single partition**, not globally across multiple customers or days.

Example filtering within a time range:

~~~sql
SELECT order_id, placed_at, status
FROM commerce_ks.orders_by_customer_day
WHERE customer_id = ?
  AND order_day = ?
  AND placed_at >= ?
  AND placed_at < ?
LIMIT 20;
~~~

Time ranges should be standardized on UTC and match how `order_day` is computed. A query crossing a day boundary must touch **multiple daily partitions** and cannot be solved automatically by a `WHERE placed_at BETWEEN ...` clause that omits the partition key.

### Notes on the Query DSL and Column Names

Classes like `Query` and `Criteria` are part of Spring Data Cassandra's query API. When Java properties use camelCase while the CQL schema uses snake_case, ensure the query builder and mapping for your project version resolve column names properly; rely on mapping metadata or write explicit CQL when appropriate. Inspect the generated CQL to avoid "unknown column" errors or wrong-key conditions.

## 10. How Do INSERT, UPDATE, and DELETE Differ in Guarantees?

| Operation | When Key Does Not Exist | When Key Already Exists | Auto-Verifies Existence? |
| --- | --- | --- | --- |
| `template.insert(entity)` | Usually creates a new row | Upserts the written values | **No** by default |
| `template.update(entity)` | Can usually create data for the written key | Upserts/updates the written values | **No** by default |
| `template.delete(entity)` | Writes a CQL deletion; not a "no-op" guaranteed free of tombstones | Deletes the specified row/values | **No** by default |
| `template.selectOneById(...)` | May return `null` | Reads one entity by key | A read operation; does not lock subsequent writes |

In Cassandra, **upsert** is a more fundamental semantic than Java method naming. By default, there is no:

- Auto-increment/identity primary key like in some RDBMSs.
- Foreign keys, joins, or multi-table transactions in the traditional SQL sense.
- Automatic dirty checking that writes only changed Java fields.
- Atomic transaction spanning `select → update → delete`.
- `DELETE` that reliably answers "a row existed before deletion."

If business logic requires conditional guarantees, consider **LWT** where appropriate. If correctness is needed across multiple services, design idempotency, event synchronization, and concurrency control at the business layer; the template does not provide these guarantees automatically.

## 11. Null Semantics, TTL, and Mapping Effects on CRUD

### Nulls and Non-Persistent Properties

A Java object may have a `null` field because it was not loaded, because the application did not set it, or because the intention is to clear the value. These three intents **are not always equivalent**. Depending on the API and statement settings, null may be ignored or written in a way that creates tombstones. For partial updates, use operations with explicit columns/semantics rather than sending an "incomplete" entity that might unintentionally affect other columns.

Annotations:

- `@Transient`: the property is not treated by the mapper as persistent data; it is neither read from nor written to a column.
- `@ReadOnlyProperty`: the property can be mapped on reads but is excluded from entity-mapped inserts/updates.

Neither annotation modifies the database schema or prevents hand-written CQL from accessing the column.

### TTL and Data Expiration

Cassandra supports TTL on write operations. CQL example:

~~~sql
INSERT INTO commerce_ks.orders_by_customer_day (
    customer_id, order_day, placed_at, order_id, status
) VALUES (?, ?, ?, ?, ?)
USING TTL 86400;
~~~

`86400` is in **seconds** (one day); data written with a TTL logically expires after that duration. Do not infer that all physical data is reclaimed immediately or that other columns in the row share the same TTL if written separately. Depending on requirements, template APIs provide write options; check the exact Spring Data Cassandra version signatures when using options instead of hard-coding this example.

Updates to the same cell can change the value's timestamp/TTL; retention design must be carefully tested when multiple writers exist.

## 12. Consistency, Retries, and Fault Tolerance

The template sends queries through the Java Driver, and Cassandra distributes reads/writes to replicas according to the replication strategy and **consistency level (CL)**. For a keyspace with RF = 3 in one datacenter:

| Example CL | Local Datacenter Response Requirement | Trade-off |
| --- | --- | --- |
| `ONE` | One replica | Fewer replicas to wait for; may read stale data in some scenarios |
| `LOCAL_QUORUM` | Two out of three local replicas | Higher response requirement; needs enough available replicas |
| `ALL` | All matching replicas | Less tolerant of unavailable replicas |

This is a single-datacenter illustration; details also depend on topology and the CL in use. Consistency level can be configured at the driver level or per statement via the appropriate API. It is **not determined** by `@Table` or the `insert`/`update` method name.

On timeout:

- Do not assume "timeout = definitely not written." The request may have reached some replicas.
- Retrying with a stable key and values is generally easier to control than retrying with a newly generated ID.
- Conditional writes (LWT), counters, list mutations, and external side effects require separate idempotency analysis.
- Do not blindly raise timeouts or retry infinitely to mask hot partitions, tombstones, or an overloaded cluster.

Applications should explicitly handle errors for connectivity, authentication, timeouts, missing schemas, mapping, and invalid input. Returning raw stack traces or CQL containing sensitive data in HTTP responses is inappropriate.

## 13. Paging When Selecting Many Rows

`LIMIT 20` caps the data returned by an illustrative query, which is **different** from driver paging. Cassandra typically uses **paging state** to read portions of the same query across multiple fetches.

Things to keep in mind:

1. **Page/fetch size** controls how many rows are requested per fetch round-trip, not a mechanism for jumping arbitrarily to a huge offset.
2. **Paging state** belongs to the specific query and parameter set; do not reuse it arbitrarily across different keyspaces, conditions, or filter timestamps.
3. Paging through a partition by clustering key does not produce an immutable snapshot while rows continue to be written or deleted.
4. Reading across multiple days or shards usually requires **managing multiple partitions and merging order**, which is not solved automatically by a single `select(query)` call.
5. `List<OrderRow>` from `template.select(...)` can materialize many rows into memory; bound results or consume page-by-page when data is large.

For advanced paging APIs, use the mechanism provided by your **exact Spring Data Cassandra and Java Driver versions**. Do not treat `PageRequest.of(100, 20)` as instant random access to row 2,001 in Cassandra.

## 14. When Should You Use Template Instead of Repository?

| Need | Viable Choice | Explanation |
| --- | --- | --- |
| Simple CRUD by full primary key | Repository or `CassandraTemplate` | Both leverage entity mapping |
| Multiple queries with varying conditions and limits | `CassandraTemplate` with `Query` | Explicit query construction aligned with partition/clustering model |
| Partial update of a few columns | Template update API or bound CQL statement | Avoids unintended whole-entity overwrites |
| Conditional writes, custom timestamp/TTL, specialized CQL | APIs supporting statement/options or `CqlSession` | Explicit control over write semantics and results |
| Application already uses non-blocking WebFlux | `ReactiveCassandraTemplate` | Uses `Mono`/`Flux` pipelines without blocking the event loop with synchronous template calls |
| Reports scanning across tenants/entire system | Different read table or analytics system | Template cannot fix an unsuitable data model |

Do not switch everything to hand-written CQL just because the template offers more flexibility than a repository; at the same time, do not force every operation into full-entity CRUD when you need a targeted column update or LWT condition.

## 15. Practice Checklist and Common Pitfalls

Before shipping a CRUD operation to production:

- [ ] Entity matches schema: table name, column names, Java–CQL types, and primary key.
- [ ] Every single-row operation supplies the **complete primary key**, without confusing partition keys and clustering keys.
- [ ] Idempotency and retry/timeout behavior are defined.
- [ ] Team understands `insert`/`update` are normally upserts and do not verify existence by default.
- [ ] Checked which columns are included in mapped updates, along with null handling and read-only properties.
- [ ] `delete` has a clear policy for tombstones, retention, and deletion requirements.
- [ ] List queries provide complete partition keys and appropriate `LIMIT` and paging.
- [ ] CL/timeouts are chosen based on business requirements and replica conditions, not just method names.
- [ ] Tested against actual schema, Spring Data version, and driver.

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| Second insert modifies old data | Same primary key → upsert | Check ID generation; use conditional insert if required by business logic |
| Update "succeeds" even though row did not exist | Cassandra UPDATE can upsert | Do not infer row existence from write success |
| Save/update overwrites other columns | Mapped write may include multiple properties | Use explicit partial update/CQL and inspect generated statements |
| Select by `order_id` returns no results | Table requires additional key columns | Query with full key or create a lookup table by `order_id` |
| Query is slow despite using template | Oversized partition, tombstones, missing partition key | Redesign access pattern and monitor metrics |
| Disk space not freed after delete | Tombstones and compaction | Do not expect immediate disk reclamation |
| Recently written data not visible | Wrong key/bucket, CL, TTL, concurrent write/delete | Verify CQL values, schema, CL, and timestamps |

## 16. Self-Check

**Question 1.** `template.insert(order)` is called twice with the same primary key. Is Cassandra guaranteed to contain two distinct order rows?

**Answer:** No. Cassandra identifies rows by primary key; normal writes have upsert semantics. To guarantee creating only once under a condition, you need a stable key strategy and possibly a conditional write.

**Question 2.** Why shouldn't `template.update(order)` be assumed to mean "update only the status field that just changed"?

**Answer:** Spring Data does not provide JPA-style persistence context dirty checking for every field. A mapped update can write multiple properties depending on the generated statement; check your version/API and use a partial update if you want to change only a single column.

**Question 3.** What values does `template.selectOneById(key, OrderRow.class)` require?

**Answer:** All of `customer_id`, `order_day`, `placed_at`, and `order_id`, because together they form the row's primary key.

**Question 4.** Calling `template.delete(order)` completes successfully. Can you conclude with certainty that the row existed beforehand?

**Answer:** No. A standard DELETE statement is not an existence check and Cassandra uses tombstones; use a business model or explicit condition if existence prior to deletion must be proven.

**Question 5.** To list a customer's 20 most recent orders on a given day, what conditions must be provided?

**Answer:** The complete composite partition key `customer_id` and `order_day`; rows inside the partition are already ordered by clustering `placed_at DESC, order_id DESC`. Use a query with `LIMIT 20`, and consider paging if results exceed a single page.

---

**Key Takeaway:** `CassandraTemplate` makes **entity-based insert, update, delete, and select** convenient, but **does not alter Cassandra semantics**: insert/update are normally upserts, delete creates tombstones, reading one row requires the exact primary key, reading lists requires partition/clustering-aligned design, and consistency depends on replicas/CL. Use entity mapping where appropriate, partial CQL when single-column or conditional control is needed, and always test against real schemas and drivers before deployment.
