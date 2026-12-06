# Distinguishing Portable Optimizations from Provider-Specific Optimizations in JPA

Applications built with **Jakarta Persistence (JPA)** typically begin with standard APIs such as `EntityManager`, JPQL, the Criteria API, `@Entity`, and `@ManyToOne`. As data volumes grow, engineering teams need to optimize SQL query counts, read/write latency, entity hydration volume, memory footprint, and scalability. An important architectural decision then arises:

- **Portable optimizations**: leveraging features inside the Jakarta Persistence/JPA specification, designing queries and processing flows that multiple providers can execute under the same functional contract.
- **Provider-specific optimizations**: using proprietary APIs, annotations, query hints, settings, or extensions of Hibernate, EclipseLink, or another JPA provider to exploit specific implementation capabilities.

For example, a JPQL constructor projection is a standard JPA technique:

```java
List<OrderSummary> summaries = em.createQuery(
    """
    SELECT new com.example.shop.dto.OrderSummary(
        o.id, o.reference, c.name
    )
    FROM PurchaseOrder o
    JOIN o.customer c
    WHERE o.status = :status
    ORDER BY o.id
    """,
    OrderSummary.class
)
.setParameter("status", OrderStatus.SUBMITTED)
.setMaxResults(50)
.getResultList();
```

Conversely, configurations such as:

```properties
hibernate.default_batch_fetch_size=32
hibernate.jdbc.batch_size=50
```

are two examples of **Hibernate-specific optimizations**, not standard Jakarta Persistence properties. They can yield substantial performance gains, yet their behavior, support scope, and property names are bound to a provider and version.

> **Core principle:** Prefer **standard APIs and sound data design** whenever they meet goals. Adopt proprietary extensions when **empirical measurements** prove practical gains outweigh dependency costs, within clear boundaries, and with upgrade tests when bumping provider versions.

Do not interpret "portable" as meaning "identical SQL or identical speed across every database." JPA standardizes part of the **programming contract and semantics**; generated SQL, execution plans, batching, caching, and database engine limits still differ. Even a 100% standard JPA technique still requires testing on your real provider and DBMS.

This lesson belongs to the **Performance** chapter of the **Data Persistence Relational Access ORM JPA** module. It explains dependency levels, standard optimization techniques, common extensions, trade-offs, measurement/testing examples, structuring code to allow provider swaps, and real-world decision principles.

---

## 1. First: What Does "Portable" Mean?

Portability has multiple levels, not a single boolean flag.

| Level | Meaning | Example |
| --- | --- | --- |
| **Standard JPA API** | Source relies on Jakarta Persistence contracts | `EntityManager`, JPQL, Criteria API |
| **Standard metadata** | Uses annotations/XML per specification | `@Entity`, `@JoinColumn`, `orm.xml` |
| **Standard JDBC** | Uses common JDBC APIs | `PreparedStatement`, `setFetchSize` |
| **Broadly common SQL** | SQL runnable across multiple DBMSs with minor differences | Basic `SELECT`/`JOIN`/`GROUP BY` |
| **Provider extension** | Depends on Hibernate/EclipseLink/... | Hibernate `@BatchSize` |
| **Database-specific** | Depends on PostgreSQL/Oracle/MySQL/... | PostgreSQL `jsonb`, `DISTINCT ON` |
| **Infrastructure-specific** | Depends on driver/pool/runtime/cloud | Driver cursor flags, pool behaviors |

### 1.1. Standard APIs Do Not Guarantee Equivalent Optimization

Two JPA providers can execute:

```jpql
SELECT o
FROM PurchaseOrder o
JOIN FETCH o.customer
```

differently regarding SQL aliases, selected columns, hydration, caching, and statement preparation. The query remains **standard language** even when performance outcomes differ.

### 1.2. An Optimization Can Be Standard Yet Performance-Unportable

`setFirstResult(1000)` and `setMaxResults(50)` are standard APIs. Yet DBMSs emit different pagination SQL dialects, and deep offsets are slow on many engines.

Thus distinguish:

- **Source portability**: code compiles and runs across spec-compliant providers.
- **Semantic portability**: identical correct data and transaction results within specification bounds.
- **Performance portability**: comparable speed across providers/DBMSs — **not guaranteed**.

### 1.3. Vendor Lock-In Comes From More Than Annotations

An app using zero `org.hibernate.*` imports can still be locked tightly to PostgreSQL via native SQL, column types, indexes, stored procedures, or database locking behavior.

Conversely, an isolated Hibernate setting confined to a small adapter module can be a well-managed dependency delivering strong returns.

### 1.4. The Right Goal: Deliberate Dependencies

You do not necessarily need zero dependencies. What matters is knowing **where dependencies live, why they exist, how they are measured, and what changing them costs**.

## 2. A Quick Selection Matrix

| Need | Portable Approach to Try First | Provider/Vendor Option to Consider |
| --- | --- | --- |
| List needing only a few columns | JPQL/Criteria DTO projection | DB-tuned native SQL/projection |
| N+1 reading to-one | `JOIN FETCH` or `EntityGraph` | Hibernate `@BatchSize`, batch-fetch tuning |
| N+1 reading to-many | Deliberate split queries, tailored fetch plan | Hibernate `@Fetch(SUBSELECT)`/batch fetching |
| Pagination | `setFirstResult`, `setMaxResults` | Proprietary keyset/scroll API or dialect SQL |
| Bulk writes | Chunking, transactions, JPQL bulk DML | Hibernate JDBC batch settings, `StatelessSession` |
| Read-only reporting screens | Scalar/constructor projection | Hibernate read-only query mode |
| Reduce entity materialization | DTO projection | Provider-specific read-only/stream APIs |
| Control loaded graph | `JOIN FETCH`, `EntityGraph` | Provider-specific fetch profiles |
| Entity caching | `@Cacheable`, `Cache`, cache modes | Hibernate/EclipseLink cache regions, query cache |
| Query timeout | `jakarta.persistence.query.timeout` | Driver/vendor timeout tuning |
| Count loaded entities | Application-level + JDBC instrumentation | Hibernate `Statistics` |
| Optimize SQL plan | Query filters, projections, index migrations | DB hints, specialized indexes, optimizer extensions |

This matrix does not say proprietary optimizations must always be a "last resort." For an app firmly deployed on Hibernate and PostgreSQL, a provider-specific feature can be pragmatic from day one **when supported by clear need and evidence**.

## 3. Example Data Model

We use an order-management model:

```text
Customer
  id, name
    |
    | 1
    v
PurchaseOrder
  id, reference, status, createdAt
    |
    | 1
    v
OrderLine (*)
  id, quantity, unitPrice
    |
    v
Product
  id, sku, name
```

### 3.1. Illustrative Entity

```java
@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false)
    private String reference;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false)
    private OrderStatus status;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    @OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
    private List<OrderLine> lines = new ArrayList<>();

    public Long getId() { return id; }
    public String getReference() { return reference; }
    public OrderStatus getStatus() { return status; }
    public Customer getCustomer() { return customer; }
    public List<OrderLine> getLines() { return lines; }
}
```

`Customer`, `OrderLine`, and `OrderStatus` are assumed to have matching mappings and members; examples focus on queries and optimizations rather than a full project build.

### 3.2. Business Requirement

Endpoint:

```text
GET /orders?status=SUBMITTED&limit=50
```

needs:

- ID and order reference.
- Customer name.
- Status.
- Does not need every line item or full graph.
- Returns at most 50 results in a stable order.

This is a classic problem where **reducing fetched data** matters far more than "turning on every cache" upfront.

## 4. First Portable Optimization Step: Fetch Only Needed Data

An unoptimized implementation:

```java
List<PurchaseOrder> orders = em.createQuery(
    """
    SELECT o
    FROM PurchaseOrder o
    WHERE o.status = :status
    ORDER BY o.id
    """,
    PurchaseOrder.class
)
.setParameter("status", OrderStatus.SUBMITTED)
.setMaxResults(50)
.getResultList();

List<OrderSummary> result = orders.stream()
    .map(o -> new OrderSummary(
        o.getId(),
        o.getReference(),
        o.getCustomer().getName()
    ))
    .toList();
```

If `customer` is `LAZY` and unloaded, the `map` step emits secondary selects.

### 4.1. JPQL DTO Projection

```java
public record OrderSummary(
    Long id,
    String reference,
    String customerName
) {}
```

Query:

```java
List<OrderSummary> result = em.createQuery(
    """
    SELECT new com.example.shop.dto.OrderSummary(
        o.id, o.reference, c.name
    )
    FROM PurchaseOrder o
    JOIN o.customer c
    WHERE o.status = :status
    ORDER BY o.id
    """,
    OrderSummary.class
)
.setParameter("status", OrderStatus.SUBMITTED)
.setMaxResults(50)
.getResultList();
```

**Benefits:**

- Uses JPA's standard JPQL constructor expression.
- Selects only needed fields.
- Avoids materializing whole `PurchaseOrder` and `Customer` entities just to render a list.
- Prevents accidental `LAZY` triggers during DTO mapping.
- Clearly specifies result limits and output contract.

### 4.2. Projection Limitations

- DTO constructor parameter types and order must match selected expressions.
- Queries and DTOs must evolve in lockstep.
- DTOs have no dirty checking like managed entities.
- A complex query can still run slowly despite projection.
- JPQL constructor syntax is standard, yet actual SQL and execution plans depend on provider and DBMS.

### 4.3. When Should You Keep Entity Queries?

When a use case modifies entities inside a transaction, relies on locks/versioning, cascades, or domain behaviors tied to managed state, loading entities fits better than DTO projections.

**Do not mechanically replace entity queries with DTOs if doing so discards required lifecycle semantics.**

## 5. Using the Criteria API as a Standard Option

When filters vary dynamically, the Criteria API is part of Jakarta Persistence.

```java
CriteriaBuilder cb = em.getCriteriaBuilder();

CriteriaQuery<OrderSummary> cq =
    cb.createQuery(OrderSummary.class);

Root<PurchaseOrder> order =
    cq.from(PurchaseOrder.class);

Join<PurchaseOrder, Customer> customer =
    order.join("customer");

cq.select(cb.construct(
    OrderSummary.class,
    order.get("id"),
    order.get("reference"),
    customer.get("name")
));

cq.where(cb.equal(
    order.get("status"),
    OrderStatus.SUBMITTED
));

cq.orderBy(cb.asc(order.get("id")));

List<OrderSummary> result = em.createQuery(cq)
    .setMaxResults(50)
    .getResultList();
```

Required JPA imports include `jakarta.persistence.criteria.*`.

### 5.1. Where Does Portability Lie?

- Builder API, Criteria expressions, joins, and typed queries belong to standard JPA.
- Code is not tied to a Hibernate-specific query implementation.

### 5.2. Criteria Is Not Automatically Faster Than JPQL

Equivalent query logic can generate equivalent SQL. Criteria's primary value lies in **composability**, strong typing, and constructing dynamic predicates.

Do not rewrite JPQL into Criteria claiming "CPU optimization" without measurements.

### 5.3. Static Metamodel

`PurchaseOrder_.status` reduces typos in string attribute names when the project generates the static metamodel. Metamodel generation is a build-tooling concern; it does not make queries run faster on its own.

## 6. `JOIN FETCH`: Standard Optimization to Control N+1

When you must return entities and access Customer, `JOIN FETCH` is standard JPQL syntax:

```java
List<PurchaseOrder> orders = em.createQuery(
    """
    SELECT o
    FROM PurchaseOrder o
    JOIN FETCH o.customer
    WHERE o.status = :status
    ORDER BY o.id
    """,
    PurchaseOrder.class
)
.setParameter("status", OrderStatus.SUBMITTED)
.setMaxResults(50)
.getResultList();
```

### 6.1. Meaning

JPA is instructed to fetch the `customer` relationship together with the query per fetch-join semantics, avoiding secondary selects for that association in suitable scenarios.

### 6.2. What the Standard Does Not Guarantee

- Identical SQL text between Hibernate and EclipseLink.
- Identical execution plans between PostgreSQL and Oracle.
- Fetching of any other associations.
- Outperforming a DTO projection.
- Safe pagination combined with to-many fetch joins.
- Identical cache, flush, or locking behavior across every provider.

### 6.3. Notable Fetch Join Limitation

In standard JPQL, the fetched side of `JOIN FETCH` must not be declared with an identification variable (alias) used to filter that fetched association freely like an ordinary join.

When filtering on the association, add a separate regular join or redesign the query within allowed semantics; avoid relying on proprietary provider extensions while calling it standard JPQL.

### 6.4. `LEFT JOIN FETCH`

```jpql
SELECT o
FROM PurchaseOrder o
LEFT JOIN FETCH o.customer
WHERE o.status = :status
```

Useful when an association is optional and root rows without an associated record must still appear. With `optional=false`, an inner join usually fits the model.

## 7. `EntityGraph`: Optimizing Fetch Plans Without Changing Global Mappings

`EntityGraph` is a standard Jakarta Persistence API describing which attributes to fetch per use case.

```java
EntityGraph<PurchaseOrder> graph =
    em.createEntityGraph(PurchaseOrder.class);

graph.addAttributeNodes("customer");

List<PurchaseOrder> orders = em.createQuery(
    """
    SELECT o
    FROM PurchaseOrder o
    WHERE o.status = :status
    ORDER BY o.id
    """,
    PurchaseOrder.class
)
.setParameter("status", OrderStatus.SUBMITTED)
.setHint("jakarta.persistence.fetchgraph", graph)
.setMaxResults(50)
.getResultList();
```

### 7.1. Portability Benefits

- `EntityGraph` and `jakarta.persistence.fetchgraph` are standard mechanisms.
- Mappings can keep `@ManyToOne(fetch=LAZY)` while eager graphs apply only where endpoints need them.
- Avoids forcing every use case to always load Customer.

### 7.2. `fetchgraph` vs. `loadgraph`

Two standard hints:

- `jakarta.persistence.fetchgraph`: specified attributes are treated as eager; unspecified attributes are treated as lazy per fetch-graph semantics, within specification leeway for providers.
- `jakarta.persistence.loadgraph`: attributes in the graph are treated as eager; remaining attributes follow their mapping's fetch type.

In practice, providers **may fetch additional state** beyond the graph. Never treat a graph as a guarantee of an exact SQL shape or exactly one SQL statement.

### 7.3. `NamedEntityGraph`

Can be declared as:

```java
@NamedEntityGraph(
    name = "PurchaseOrder.withCustomer",
    attributeNodes = @NamedAttributeNode("customer")
)
@Entity
public class PurchaseOrder {
    // ...
}
```

Used via:

```java
EntityGraph<?> graph =
    em.getEntityGraph("PurchaseOrder.withCustomer");
```

This setup is standard JPA. Avoid poorly scoped graph names or stuffing too many attributes into one graph causing over-fetching.

### 7.4. When Is `EntityGraph` Not Enough?

When queries involve multiple to-many collections, provider execution of fetch graphs can still emit extra selects or cause row multiplication. Splitting queries or switching to projections may beat stuffing more nodes into a graph.

## 8. Pagination Is a Portable Optimization, Yet Solves Only Part of the Problem

JPA standardizes:

```java
query.setFirstResult(offset);
query.setMaxResults(pageSize);
```

Example:

```java
List<PurchaseOrder> page = em.createQuery(
    """
    SELECT o
    FROM PurchaseOrder o
    ORDER BY o.id
    """,
    PurchaseOrder.class
)
.setFirstResult(100)
.setMaxResults(50)
.getResultList();
```

### 8.1. Benefits

Avoids loading tens of thousands of entities just to slice pages in Java.

### 8.2. Deep Offsets Can Still Be Slow

`setFirstResult(100000)` can force the database to scan and discard huge numbers of rows before emitting 50 rows. Standard JPA syntax does not remove offset pagination costs.

### 8.3. Keyset Pagination

A conceptually portable pattern filters directly on the sort key:

```java
List<PurchaseOrder> nextPage = em.createQuery(
    """
    SELECT o
    FROM PurchaseOrder o
    WHERE o.id > :lastSeenId
    ORDER BY o.id
    """,
    PurchaseOrder.class
)
.setParameter("lastSeenId", lastSeenId)
.setMaxResults(50)
.getResultList();
```

This is standard JPQL when sorting by a suitable single key. For composite sort keys or nullable fields, cursor predicates need careful semantics.

Some providers expose proprietary scrolling/keyset APIs handling complex cursors; at that point optimization moves from a **portable query design** to a **provider-specific API**.

### 8.4. Collection Fetch Joins with Pagination

```jpql
SELECT o FROM PurchaseOrder o
LEFT JOIN FETCH o.lines
ORDER BY o.id
```

combined with `setMaxResults(50)` easily produces duplicate rows, broken page counts, or in-memory pagination depending on the provider.

A usually safer route:

1. Page root IDs.
2. Query details for those IDs.
3. Stitch results in page order.
4. Measure SQL counts, rows, and entity loads.

This is a portable query-structuring strategy rather than relying on a Hibernate flag to patch an unsound query structure.

## 9. Tuning JPQL Queries Is Also a Portable Optimization

Major gains require zero provider extensions:

- Avoid selecting entities when scalar/DTO fields suffice.
- Push filters down to the database instead of filtering large lists in Java.
- Use `JOIN` when related data is needed instead of touching `LAZY` paths inside loops.
- Compute `COUNT` in the DB rather than fetching every row and calling `size()`.
- Use `EXISTS` when only existence matters.
- Pick sorts backed by appropriate indexes.
- Bound result rows with pagination.
- Split one-to-many queries intentionally per workload.
- Use bulk updates/deletes when semantics allow.

### 9.1. Checking Existence via `EXISTS`

Instead of loading all lines:

```java
List<OrderLine> lines = ...;
boolean hasLines = !lines.isEmpty();
```

Use JPQL:

```jpql
SELECT COUNT(l)
FROM OrderLine l
WHERE l.order.id = :orderId
```

checking `count > 0`, or a JPQL `EXISTS` predicate inside a fitting query.

Regarding SQL plans, `EXISTS` can short-circuit on the first matching row, yet measure on your real DBMS and indexes. There is no universal law that "`EXISTS` always beats `COUNT`" across every query shape.

### 9.2. Prioritize Correct Results First

When altering queries, verify:

- Tenant boundaries and authorization.
- Status predicates.
- Result uniqueness.
- Stable sorting.
- Null semantics.
- Pagination correctness.
- Appropriate transaction snapshot/isolation.

A faster query missing an access-control predicate is a failed optimization.

## 10. JPQL Bulk DML: Standard and Fast, Yet Changes Semantics

Standard JPA supports bulk `UPDATE`/`DELETE`:

```java
int changed = em.createQuery(
    """
    UPDATE Product p
    SET p.active = false
    WHERE p.discontinued = true
    """
).executeUpdate();
```

### 10.1. Why Can It Be Fast?

Instead of:

```text
Load 50,000 Products
    -> mutate each managed entity
    -> dirty checking
    -> many UPDATE operations
```

a single JPQL bulk update translates to one or few DML statements at the database.

### 10.2. Why Can It Not Be a Default Drop-In?

Bulk JPQL DML:

- Does not run **per-entity update lifecycles** like dirty checking.
- Does not fire per-row entity callbacks such as `@PreUpdate` in the normal way.
- Does not synchronize state of managed entities already in the persistence context.
- Does not automatically increment optimistic `@Version` columns like managed updates.
- Can affect cache consistency depending on provider behavior.
- Does not support joins in `UPDATE`/`DELETE` the same way `SELECT` does under spec constraints; subqueries or alternatives may be needed.

### 10.3. The Flush, Bulk, Clear Pattern

```java
em.flush();

int updated = em.createQuery(
    """
    UPDATE Product p
    SET p.active = false
    WHERE p.discontinued = true
    """
).executeUpdate();

em.clear();
```

This illustrates a strategy when you **deliberately accept detaching all managed entities** after bulk DML. Never call `clear()` casually if pending unflushed changes exist or the caller expects managed instances to stay attached.

### 10.4. Portable at the API Level, Not Every Interaction

Bulk JPQL DML syntax is standard JPA. Still, generated SQL, row counts, locks, triggers, and cache behavior remain governed by DB/provider semantics. Treat it as **an optimization with altered lifecycle contracts**, not merely fewer SQL statements.

## 11. Chunking, Flush, and Clear: Mostly Portable Standard APIs

For batch imports, you can use standard JPA `EntityManager.persist`, `flush`, and `clear`.

```java
int chunkSize = 100;
int index = 0;

for (ImportRow row : rows) {
    Product product = toProduct(row);
    em.persist(product);

    if (++index % chunkSize == 0) {
        em.flush();
        em.clear();
    }
}

em.flush();
em.clear();
```

### 11.1. Why Does It Help?

A persistence context holding vast numbers of managed entities inflates:

- Memory.
- Dirty-checking overhead.
- Flush duration.
- GC pressure.

Chunking caps concurrent managed entities, subject to your transaction model and workload.

### 11.2. It Does Not Enable JDBC Batching Automatically

`flush()`/`clear()` are standard APIs, yet **do not guarantee the provider combines 100 `INSERT`s into one JDBC batch**.

This marks an important boundary:

```text
Portable EntityManager chunking
                 |
                 v
Provider-specific JDBC batching settings
                 |
                 v
Driver + database batch execution
```

### 11.3. Watch Out for `@GeneratedValue(strategy=IDENTITY)`

With Hibernate, `IDENTITY` commonly prevents or restricts insert batching because the provider needs each ID right after inserting. Batch optimizations must examine the ID strategy; do not just set `hibernate.jdbc.batch_size` expecting all `INSERT`s to batch.

### 11.4. `clear` Detaches Entities

After `em.clear()`, previously held instances are no longer managed. Do not continue editing them expecting dirty checking to flush updates. Re-fetch/merge or structure loops so cleared entities need no further edits.

### 11.5. Transaction Boundaries Are a Separate Concern

Chunking the persistence context does not split one large transaction into multiple commits. If business requirements demand chunk-level commits, the application service must design explicit transaction boundaries, failure recovery, and idempotency.

## 12. Hibernate JDBC Batching: A Clear Provider-Specific Example

Hibernate provides settings such as:

```properties
hibernate.jdbc.batch_size=50
hibernate.order_inserts=true
hibernate.order_updates=true
```

In a Spring Boot application using Hibernate, this may appear as:

```properties
spring.jpa.properties.hibernate.jdbc.batch_size=50
spring.jpa.properties.hibernate.order_inserts=true
spring.jpa.properties.hibernate.order_updates=true
```

This is **Hibernate configuration**, not a Jakarta Persistence standard property.

### 12.1. General Effects

- `hibernate.jdbc.batch_size`: maximum JDBC batch size used by the provider.
- `hibernate.order_inserts`: reorders `INSERT`s to improve batch grouping.
- `hibernate.order_updates`: reorders `UPDATE`s to aid batching and potentially stabilize lock ordering.

### 12.2. Does Not Mean "50 Rows in One SQL String"

JDBC batching sends multiple statement executions via batch protocol rather than necessarily rewriting into `INSERT ... VALUES (...), (...)`.

Distinguish:

- JDBC batch invocations.
- Number of DML entries.
- Network round trips.
- Rows affected.
- End-to-end latency.

### 12.3. Trade-Offs and Limits

- Larger batches increase memory/driver buffers.
- Reordering alters SQL execution order and trigger/constraint interactions.
- Mid-batch errors need careful rollback/recovery handling.
- Some DML cannot batch due to ID strategy or driver constraints.
- Some versions/settings interact differently with optimistic locking.
- Benchmark on target DBMS and workloads, especially multi-table operations.

### 12.4. Choose Thresholds Empirically

No magic `batch_size=50` fits every application. Compare values like 20, 50, and 100 in matching environments and record:

- Throughput.
- p95 commit time.
- DB CPU/waits.
- Batch execution counts.
- Memory/GC.
- Deadlocks and error rates.

## 13. Hibernate Batch Fetching: Cutting Relationship N+1s

Hibernate supports:

```properties
hibernate.default_batch_fetch_size=32
```

and its proprietary annotation:

```java
import org.hibernate.annotations.BatchSize;

@Entity
@BatchSize(size = 32)
public class Customer {
    // ...
}
```

This is not a `jakarta.persistence.*` API.

### 13.1. Illustrative Mechanism

Without batching:

```text
SELECT ... FROM purchase_orders
SELECT ... FROM customers WHERE id=1
SELECT ... FROM customers WHERE id=2
...
SELECT ... FROM customers WHERE id=100
```

Batch fetching allows the provider to load multiple targets together:

```sql
SELECT ...
FROM customers
WHERE id IN (?, ?, ...);
```

### 13.2. Benefits

Cuts secondary `SELECT` counts when numerous `LAZY` associations must load. Useful when fetch joins or projections cannot easily cover every code path.

### 13.3. Limitations

- Exact SQL shapes and batch membership depend on Hibernate.
- L1/L2 cache state changes observed query counts.
- Large batch sizes produce very long `IN` clauses.
- Does not reduce the total Customer entities materialized when all are needed.
- Switching providers loses the annotation/property or alters behavior.

### 13.4. Portable Alternative

When target IDs are known beforehand, a standard JPA query with `IN :ids` explicitly loads targets in batches.

```java
List<Customer> customers = em.createQuery(
    """
    SELECT c
    FROM Customer c
    WHERE c.id IN :ids
    """,
    Customer.class
)
.setParameter("ids", customerIds)
.getResultList();
```

However, this **does not automatically wire all `LAZY` Order relationships**; the service must assemble or consume the results explicitly. It suits applications able to coordinate queries directly, whereas `@BatchSize` acts as provider-layer fetch orchestration.

## 14. Hibernate SUBSELECT Fetching and Its Trade-Offs

Another extension:

```java
import org.hibernate.annotations.Fetch;
import org.hibernate.annotations.FetchMode;

@OneToMany(mappedBy = "order")
@Fetch(FetchMode.SUBSELECT)
private List<OrderLine> lines;
```

### 14.1. Goal

Once multiple Orders are loaded, Hibernate can issue a secondary subselect to load related collections instead of one `SELECT` per Order, depending on context and provider behavior.

### 14.2. When Beneficial

- A use case routinely needs lines for many already-loaded Orders.
- Collection fetch joins cause row multiplication or pagination trouble.
- Data distributions suit subselect execution.

### 14.3. Risks

- Secondary queries can pull collections for more owners than expected in the persistence context.
- Large batches can produce massive payloads.
- Query shape is tightly bound to Hibernate.
- Not portable JPA syntax.
- Exact Hibernate version behavior must be checked.

### 14.4. Comparing Against `JOIN FETCH`

| Approach | Standard JPA? | Strength | Risk |
| --- | --- | --- | --- |
| To-one `JOIN FETCH` | Yes | Cuts secondary loads | Over-fetches entity state |
| To-many `JOIN FETCH` | Yes | Convenient for single aggregate | Row multiplication, pagination issues |
| Query children via `IN :ids` | Yes | Tight scope control, easy per-page batching | Requires orchestration code |
| Hibernate `@BatchSize` | No | Cuts N+1 on lazy access | Tied to Hibernate |
| Hibernate `@Fetch(SUBSELECT)` | No | Consolidates collection loads | Unintended/large secondary queries |

Never pick solely by lowest SQL count; measure rows, bytes, p95, and heap.

## 15. Read-Only Optimizations: Standard Projections vs. Hibernate Extensions

Read-only queries can be optimized by **avoiding managed entities when unnecessary**.

### 15.1. Portable: DTO Projection

```jpql
SELECT new com.example.shop.dto.OrderSummary(
    o.id, o.reference, c.name
)
FROM PurchaseOrder o
JOIN o.customer c
```

DTOs are not managed as JPA entities; no dirty tracking is needed for them.

### 15.2. Provider-Specific: Hibernate Read-Only Query

For example, when **entity objects are genuinely needed without Hibernate dirty-tracking snapshots under Hibernate's read-only semantics**:

```java
jakarta.persistence.TypedQuery<PurchaseOrder> jpaQuery =
    em.createQuery(
        "SELECT o FROM PurchaseOrder o",
        PurchaseOrder.class
    );

org.hibernate.query.Query<PurchaseOrder> hibernateQuery =
    jpaQuery.unwrap(org.hibernate.query.Query.class);

hibernateQuery.setReadOnly(true);

List<PurchaseOrder> orders =
    hibernateQuery.getResultList();
```

This is Hibernate-specific code; raw/type casts may need adjustment depending on your compiler and Hibernate version generics.

### 15.3. Important Warning

Hibernate read-only mode alters dirty-checking/snapshot behavior; **never treat it as a database read-only lock or a guarantee that data cannot be mutated**.

Do not use `setReadOnly(true)` on queries whose returned entities will later be modified inside the same transaction expecting normal JPA dirty flush.

### 15.4. Choose by Contract

If a screen displays three columns, projections are simpler and carry fewer dependencies. Reserve provider read-only entity modes for cases genuinely requiring entities, once semantics are understood and gains measured.

## 16. JDBC Fetch Size: Standard API, Unportable Effectiveness

JDBC offers a standard API:

```java
PreparedStatement statement =
    connection.prepareStatement(sql);

statement.setFetchSize(100);
```

This is a hint to the JDBC driver regarding how many rows to retrieve per fetch batch, not a hard guarantee providers/drivers must obey identically.

Hibernate exposes a proprietary configuration such as:

```properties
hibernate.jdbc.fetch_size=100
```

### 16.1. Where They Intersect

- `PreparedStatement.setFetchSize` is a standard JDBC API.
- Whether a JPA provider applies fetch size onto statements it creates is an integration/configuration question.
- Real behavior depends on driver, cursor mode, transaction, DBMS, and result shape.

### 16.2. Fetch Size Differs from Page Size

- **Page size**: logical result limit returned to the application.
- **Fetch size**: hint on rows fetched per driver round trip.

A query matching 100,000 rows with `fetchSize=100` still delivers 100,000 rows into the JVM if the app reads them all.

### 16.3. Do Not Hold Connections Open Excessively via Streaming

Streaming/cursors reduce peak memory at the cost of holding DB connections and transactions open longer. Manage resource lifetimes, timeouts, and real load carefully.

## 17. L2 Cache: Standard Parts and Proprietary Parts

JPA includes standard cache constructs:

- `@Cacheable`.
- `SharedCacheMode` in persistence-unit settings.
- `EntityManagerFactory.getCache()`.
- `Cache.contains()`, `evict()`, `evictAll()`.
- `CacheRetrieveMode` and `CacheStoreMode` with matching query hints.

### 17.1. Configuring Cache via the Standard

Example entity:

```java
@Entity
@Cacheable
public class Product {
    // ...
}
```

In `persistence.xml`:

```xml
<shared-cache-mode>ENABLE_SELECTIVE</shared-cache-mode>
```

Actual shared/L2 cache behavior depends on provider support and configuring an underlying cache backend.

### 17.2. Standard Query Cache Modes

```java
query.setHint(
    "jakarta.persistence.cache.retrieveMode",
    CacheRetrieveMode.BYPASS
);

query.setHint(
    "jakarta.persistence.cache.storeMode",
    CacheStoreMode.BYPASS
);
```

These hints control shared entity cache retrieval/storage policies when supported; they do not establish a portable **query result cache**.

### 17.3. Provider-Specific L2 Caches

Hibernate offers proprietary cache-region annotations/settings and cache provider integrations. EclipseLink has its own shared cache settings, cache coordination, and invalidation.

Dependency cost rises when applications depend on:

- Cache region names.
- Concurrency strategies.
- Query cache settings.
- Distributed cache invalidation.
- Provider-specific fetch/cache hints.
- Cache metrics APIs.

### 17.4. Query Cache Is Not a Shared Standard JPA Feature

Enabling Hibernate's query cache via proprietary settings/hints does not mean another provider understands them. Query caches also bring distinct invalidation, consistency, and cache-key trade-offs.

### 17.5. Caching Does Not Replace Correctness

Cached Products can serve stale data when external writers or bulk DML modify the DB without proper invalidation. Measuring cache hit rates must go hand in hand with stale-data policies and consistency requirements.

## 18. Standard Query Hints vs. Provider Hints

JPA offers `Query.setHint(String, Object)`, yet **a standard API for setting hints does not make every hint name portable**.

### 18.1. Standard Hint Example

```java
query.setHint(
    "jakarta.persistence.query.timeout",
    3000
);
```

The timeout hint is normally expressed in milliseconds per contract; actual support, enforcement, and exception timing depend on provider and DBMS.

Other standard hints govern caching and fetch graphs as covered earlier.

### 18.2. Proprietary Hints Pass Through the Same API

```java
query.setHint("some.provider.option", value);
```

Although `setHint` is standard JPA, the key `some.provider.option` can be an extension. Unrecognized providers may silently ignore it or apply implementation-specific handling.

### 18.3. Query Timeout Is Not a Latency Optimization

Timeouts bound wait durations where supported; they **never make SQL execute faster**. When timeouts trigger, requests fail or cancel per layer semantics.

### 18.4. Lock Hints Also Require Caution

`jakarta.persistence.lock.timeout` and lock modes belong to JPA, yet DB lock behaviors, `NOWAIT`/`WAIT`/`SKIP LOCKED` support, and SQL dialects vary.

Switching to `PESSIMISTIC_WRITE` just to "avoid retries" can amplify lock contention and tank throughput. Locking is a correctness/concurrency decision first, performance second.

### 18.5. Verify Hints Actually Take Effect

Do not stop because code compiles or `Query.setHint()` throws no error. Verify SQL behavior, timeouts, cache statistics, or provider logs under matching test scenarios.

## 19. Native SQL: Standard API, Potentially DB-Dependent SQL Content

Standard JPA provides:

```java
Query query = em.createNativeQuery(
    "SELECT id, sku FROM products WHERE active = true"
);
```

**`createNativeQuery()` is a standard API**, yet the SQL string executes directly against the database and can depend on SQL dialects.

### 19.1. Using a Portable SQL Subset

Basic `SELECT ... WHERE ...` queries can run on many DBMSs, modulo differences in boolean literals, functions, identifier quoting, and data types.

Do not declare every `createNativeQuery()` vendor-locked, nor assume calling the standard API makes arbitrary SQL portable.

### 19.2. Clearly Database-Specific Cases

PostgreSQL:

```sql
SELECT id, payload
FROM events
WHERE payload @> '{"type":"payment"}'::jsonb;
```

Syntax `@>` and cast `::jsonb` are PostgreSQL-specific.

### 19.3. Why Use Native SQL?

- Window functions or syntax unavailable in your JPQL version.
- Specialized recursive CTEs.
- JSON/array/full-text operators.
- Vendor optimizer hints or execution-plan controls.
- Highly complex aggregate reporting.
- Querying database views, materialized views, or specialized engine features.

Newer JPQL/HQL/provider releases support more of these features natively; distinguish standard JPQL versions from provider extensions.

### 19.4. Dependency Costs

- Must maintain DBMS-specific SQL.
- Returned columns and result mappings need manual upkeep.
- Tighter coupling to physical table/column names than JPQL.
- Changing naming strategies won't rewrite native SQL strings.
- Unit tests on different in-memory DBs may fail to parse vendor SQL.

### 19.5. Do Not Ban Native SQL Out of Dogmatic Portability Slogans

If a reporting query runs strictly on PostgreSQL and measured native SQL is far faster, clearer, tested, and encapsulated inside a repository boundary, it can be the right engineering choice.

## 20. Hibernate HQL Extensions and SQL Dialect Features

Hibernate often extends HQL beyond strict standard JPQL. A query passing Hibernate `createQuery` is not automatically portable JPQL if it relies on HQL-specific constructs.

### 20.1. Warning

Code like:

```java
em.createQuery("... HQL-specific syntax ...");
```

still enters through standard `EntityManager`, yet **the query string is no longer guaranteed portable**.

### 20.2. How to Stay in Control

- Document which queries are standard JPQL vs. Hibernate HQL extensions.
- Test against alternate providers when portability is genuinely required.
- Isolate specialized queries inside dedicated repositories/adapters.
- Prevent syntax extensions from leaking throughout application services.

### 20.3. Switching Providers Touches More Than Java Imports

Migrating Hibernate → EclipseLink can affect:

- HQL-specific syntax.
- Cache configuration and hints.
- Lazy-loading and bytecode enhancement behavior.
- Flush ordering.
- ID generation.
- SQL dialect assumptions.
- Entity graph execution.
- Lock timeout support.
- Native SQL result mappings.
- Statistics and tracing integrations.

## 21. EclipseLink-Specific Optimizations Also Exist

Hibernate is not the only provider with proprietary extensions.

EclipseLink offers its own optimizations and query hints—such as batch reading/prefetching, cache configuration, and statement/query tuning. A provider-specific annotation example:

```java
import org.eclipse.persistence.annotations.BatchFetch;
import org.eclipse.persistence.annotations.BatchFetchType;

@BatchFetch(BatchFetchType.IN)
@ManyToOne(fetch = FetchType.LAZY)
private Customer customer;
```

### 21.1. Purpose of the Extension

A use case can benefit when EclipseLink batches queries to load association targets via its supported fetching strategies.

### 21.2. Interchangeability

Hibernate `@BatchSize` and EclipseLink `@BatchFetch` **are neither the same annotation** nor the same API contract. While targeting similar N+1 problems, generated SQL and cache behavior must be tested directly.

### 21.3. Never Blindly Mix Two Providers' Annotations on One Entity

Putting both `org.hibernate.annotations.*` and `org.eclipse.persistence.annotations.*` on the classpath and same entity does not produce portability. It clutters metadata and makes provider behavior hard to predict.

When genuinely supporting multiple providers, prefer:

- Standard JPA entity mappings.
- Provider-specific properties isolated in bootstrap/config modules.
- Separate provider adapters or repositories for specialized optimizations.
- Automated tests run on each provider.

### 21.4. Check Versions and Supported Hints

Provider extensions evolve across versions. Never copy an old blog query hint assuming it still applies on your runtime version.

## 22. Hibernate `StatelessSession`: A Bigger Trade-Off Than Batching

For heavy bulk ingestion/export workloads, Hibernate offers `StatelessSession`—a proprietary API outside standard `EntityManager`.

### 22.1. Why Can It Be Fast?

A stateless session removes persistence-context management, automatic dirty checking, entity lifecycle tracking, and caching overhead compared to regular stateful `Session`s.

### 22.2. Price Paid

Managed-JPA entity assumptions do not apply to stateless operations:

- No standard persistence context/identity map.
- No automatic dirty checking along the JPA lifecycle.
- Cascades, callbacks, collection handling, and interceptors differ.
- Inserts, updates, deletes, and transactions require explicit handling.
- Mixing stateful and stateless sessions carelessly risks aliasing and stale state.

### 22.3. When Is It Reasonable?

- ETL/batch imports operating on independent rows.
- Very high volume where measured persistence-context overhead is the bottleneck.
- Simple entity shapes needing no full entity lifecycle.
- Covered by dedicated integration tests and recovery logic.

### 22.4. When Should You Avoid It?

If the use case depends on full cascades/`orphanRemoval`, entity listeners, optimistic versioning, and domain aggregate invariants, do not adopt `StatelessSession` merely chasing "more speed."

### 22.5. Selection Mindset

If standard JPA chunking + Hibernate JDBC batching already runs fast enough cleanly, there is no reason to adopt an API with drastically altered lifecycle semantics.

## 23. `@DynamicUpdate` and Other Mapping Extensions

Hibernate includes annotations such as:

```java
import org.hibernate.annotations.DynamicUpdate;

@Entity
@DynamicUpdate
public class Product {
    // ...
}
```

### 23.1. Idea

Hibernate can generate SQL `UPDATE`s updating only modified columns instead of a fixed per-entity `UPDATE` template, depending on entity state and config.

### 23.2. Not Always Beneficial

- Reduces written columns on very wide entities.
- Yet generates more distinct SQL statement shapes.
- Can reduce driver/DB prepared-statement cache reuse and JDBC batching.
- Requires clean dirty-state tracking, careful detached workflows, and clear mappings.
- Never replaces optimistic locking.

### 23.3. Portable Alternatives

Often you can avoid unnecessary whole-entity updates via:

- Narrow domain methods mutating only required fields.
- Tailored fetch plans.
- JPQL bulk updates when semantics allow.
- Splitting wide aggregates or write models.
- Command/DTO update flows avoiding partial graph merges.

No provider-specific annotation fixes an overly bloated domain model with unfocused responsibilities.

## 24. Indexes and Physical Schema: Optimizations Beyond the JPA Provider

An app can declare standard JPA metadata:

```java
@Entity
@Table(
    name = "products",
    indexes = @Index(
        name = "idx_product_status_created",
        columnList = "status, created_at"
    )
)
```

`@Index` supplies metadata for schema generation. Yet production schemas are typically managed via migrations.

### 24.1. Portable at Intent Level

"Having an index supporting `status` filtering and `created_at` sorting" is a **general design intent**.

### 24.2. Database-Dependent at Implementation Level

DBMSs vary in:

- B-tree/Hash/GiST/GIN/index types.
- Partial/filtered indexes.
- Expression/function indexes.
- `INCLUDE` columns.
- Clustering/partitioning.
- Index visibility.
- Locking impact during online builds.
- Execution plans and cardinality estimates.

### 24.3. Do Not Call Every Index a Provider-Specific JPA Optimization

A PostgreSQL index created via Flyway is not a "Hibernate optimization" even though Hibernate queries benefit. It is a **database-specific physical optimization**.

### 24.4. Match Optimization to the Bottleneck

If a SQL query runs slowly due to a missing index, replacing `JOIN FETCH` with Hibernate `@BatchSize` will not fix the root cause.

Use DBMS `EXPLAIN`/`EXPLAIN ANALYZE` in a suitable environment to inspect plans, scanned rows, buffers, and wait events.

## 25. Standardizing Measurements Before Accepting Dependencies

Any decision on "whether to adopt an extension" must rest on evidence.

### 25.1. Establish a Baseline

Example fixed test environment:

```text
DBMS: PostgreSQL (matching target major version)
JPA provider: Hibernate (pinned version)
Dataset: 10,000 Orders / 10,000 Customers
Page size: 50
Cache state: cold L1; L2 disabled
Concurrency: 20 virtual users
Measurements: 2 min warm-up, 10 min observation
```

This is a **benchmark template**, not real measured output.

### 25.2. Minimum Metrics

| Metric | Why It Matters |
| --- | --- |
| SQL execution count/request | Detects round trips / N+1 |
| p50/p95/p99 request latency | Reflects user response and tail behavior |
| JDBC total duration/request | Separates SQL time from ORM/app work |
| SQL rows/bytes returned | Exposes row multiplication |
| Entity/collection loads | Quantifies hydration / persistence context work |
| Heap allocation/GC | Spots over-fetching |
| DB CPU/IO/waits | Prevents speeding up app by overloading DB |
| Connection pool utilization | Identifies connection contention |
| Error/timeout rate | Ensures performance doesn't break reliability |

### 25.3. Be Careful with Hibernate `Statistics`

`org.hibernate.stat.Statistics` exposes counters like `getEntityLoadCount()` and `getPrepareStatementCount()`. While useful, **prepare count does not always equal SQL executions**; global counters also aggregate concurrent requests.

For exact per-request JDBC execution counts, use proper JDBC/`DataSource` instrumentation or per-request tracing.

### 25.4. Time the Right Scope

Timing strictly around `getResultList()` can miss:

- `LAZY` loading triggered during DTO mapping.
- JSON serialization post-repository.
- Flush/commit inside write transactions.
- Pool acquisition waits or retries outside the block.

Measure both operation-level and end-to-end spans to avoid misdiagnosis.

### 25.5. Compare Approaches Side by Side

Evaluate in order:

1. Baseline mapping/query.
2. Portable JPQL projection.
3. Portable fetch join.
4. Portable `EntityGraph`.
5. Hibernate batch fetching.
6. Native SQL/DB extensions if needed.

**You do not need every technique in production.** The goal is proving which approach meets SLOs with acceptable dependency cost.

## 26. Illustrative Comparison Table

Assume an API returning 50 Orders + Customer name, across many distinct Customers with cold caches.

| Approach | SQL Executions* | Managed Entities Loaded* | p95 Latency* | Portability |
| --- | ---: | ---: | ---: | --- |
| `LAZY` N+1 | 51 | ~100 | 240 ms | Standard API, poor query pattern |
| `JOIN FETCH` | 1 | ~100 | 46 ms | Standard JPA |
| `EntityGraph` | 1–a few | ~100 | 50 ms | Standard JPA; SQL provider-dependent |
| DTO projection | 1 | ~0 for scalar Order/Customer DTO | 32 ms | Standard JPA |
| Hibernate batch fetch 16 | ~5 | ~100 | 76 ms | Hibernate-specific |
| Native DB-tuned query | 1 | ~0 if scalar DTO | 25 ms | SQL/DB-specific |

*Numbers are purely **illustrative**, not benchmarked results. Real figures depend on datasets, caches, SQL, providers, DBMSs, and load.*

### 26.1. How to Interpret

If the 32 ms DTO projection already satisfies a p95 SLO under 100 ms, a 25 ms native SQL query is rarely worth the lost portability, test overhead, and maintenance cost.

Conversely, if a report runs millions of times an hour, even modest gains can produce substantial infrastructure savings, justifying an isolated extension.

### 26.2. Do Not Pick Based on Random Noise

Single runs showing 25 ms vs. 32 ms prove nothing. Gather repeated samples after warm-up, track variance, apply representative load, and validate business outputs.

### 26.3. Speed Is Never the Only Metric

A faster path that leaks tenant data, bypasses optimistic locking, or reads stale caches **fails requirements**.

## 27. Decision Workflow: Prefer Standard When Good Enough

Follow this sequence:

```text
Is there a measurable bottleneck?
       |
       +-- No
       |     -> Add metrics, SQL tracing,
       |        and representative benchmarks
       |
       +-- Yes
             |
             v
      Identify the root cause
        /        |         \
       /         |          \
  N+1/overfetch  Slow SQL   Write throughput
       |             |            |
       v             v            v
  Projection/      Filter/index    Chunking/bulk
  fetch plan       and plan        DML/batch design
       \             |            /
        \            |           /
         v           v          v
       Re-measure on the same workload
                 |
        +--------+--------+
        |                 |
      Meets SLO        Misses SLO
        |                 |
        v                 v
    Stay portable    Evaluate extension
                          |
                          v
                  Is gain large enough?
                   /          \
                 No            Yes
                  |            |
             Keep simple   Isolate dependency,
                           benchmark, test,
                           plan upgrades/fallbacks
```

### 27.1. Diagnose Before Picking an Extension

| Symptom | Check First |
| --- | --- |
| SQL count scales with Orders | N+1, `LAZY` access, DTO mapping |
| Low SQL count yet slow | SQL plan, missing index, row volume |
| Too many entities loaded | Projections, page size, graph breadth |
| Slow insert batch | JDBC batching, ID strategy, transaction size |
| GC spikes after reports | Object hydration, collections, streaming |
| Sudden p99 latency spikes | DB locks, pool waits, cache misses |
| Low L2 hit rate | Cache working set, expiry, invalidation |
| Stale data | Bulk DML/external writers, cache policy |

### 27.2. Questions to Approve an Extension

1. What confirmed bottleneck does it solve?
2. Were portable alternatives tried first?
3. What measured improvement occurs in p95, throughput, and DB load?
4. Which exact provider and version own the feature?
5. What is the cost during major upgrades?
6. Does a fallback or alternate implementation exist?
7. Are correctness tests in place for transactions, caching, and locking?
8. Is post-deploy observability ready?
9. Is the dependency clearly documented?
10. Across how many entities/services will this choice spread?

## 28. Isolating Provider-Specific Code at Adapter Boundaries

An anti-pattern is sprinkling Hibernate APIs across every application service:

```java
public class OrderService {

    void process() {
        org.hibernate.Session session = ...;
        // Entire workflow depends on Hibernate internals.
    }
}
```

Switching providers later would force massive edits.

### 28.1. Separate Business Contracts from Persistence Implementations

```text
Application Service
       |
       v
OrderReadRepository (interface)
       |
       +---------------------------+
       |                           |
       v                           v
JpaOrderReadRepository      HibernateOptimizedRepository
(JPA standardized query)    (provider extension)
       |                           |
       +-------------+-------------+
                     |
                Database
```

### 28.2. Keep Interfaces Provider-Agnostic

```java
public interface OrderReadRepository {

    List<OrderSummary> findSummaries(
        OrderStatus status,
        int limit
    );
}
```

### 28.3. Default Implementation Uses Standard JPA Only

```java
public final class JpaOrderReadRepository
        implements OrderReadRepository {

    private final EntityManager em;

    public JpaOrderReadRepository(EntityManager em) {
        this.em = em;
    }

    @Override
    public List<OrderSummary> findSummaries(
            OrderStatus status,
            int limit) {

        return em.createQuery(
            """
            SELECT new com.example.shop.dto.OrderSummary(
                o.id, o.reference, c.name
            )
            FROM PurchaseOrder o
            JOIN o.customer c
            WHERE o.status = :status
            ORDER BY o.id
            """,
            OrderSummary.class
        )
        .setParameter("status", status)
        .setMaxResults(limit)
        .getResultList();
    }
}
```

In production apps, validate `limit` (non-negative, bounded max) and enforce tenant/authorization checks. This example focuses strictly on dependency boundaries.

### 28.4. Dedicated Optimized Implementation Only If Truly Needed

A Hibernate adapter can use `Query.unwrap(...)`, `Session`, or proprietary hints inside its isolated module while honoring the exact `List<OrderSummary>` contract.

**Do not invent bloated generic abstractions covering every feature of every provider** if the abstraction grows heavier than the implementation itself. Abstract only the contracts your app uses.

### 28.5. Separate Configurations

```text
application-common.properties:
  JPA datasource/transaction config

application-hibernate.properties:
  hibernate.jdbc.batch_size=50
  hibernate.default_batch_fetch_size=32

application-eclipselink.properties:
  EclipseLink-specific options (when active)
```

This is an organizational diagram; exact filenames and profile mechanics depend on your framework. Never load incompatible provider settings together.

## 29. Dependency Management and Provider Upgrades

A proprietary extension working today may change behavior across version bumps.

### 29.1. Upgrade Risk Categories

- Annotations/hints renamed or deprecated.
- Default query behaviors changed.
- JDBC batching implementation changed.
- SQL generation changed.
- L2 cache region handling changed.
- Lazy loading/bytecode enhancement changed.
- Native query result-type mappings changed.
- Hibernate `Statistics` API changed across versions.
- `IDENTITY`/`SEQUENCE` behaviors shifted.
- Property prefixes migrated from `javax.persistence` to `jakarta.persistence` on stack upgrades.

### 29.2. Why Pin Versions?

Performance regressions can trace back to provider, JDBC driver, dialect, JVM, or DB upgrades. Logging exact versions in benchmarks and release notes speeds root-cause analysis.

### 29.3. Pre-Upgrade Tests

- Contract tests covering repository outputs.
- Query and fetch-plan tests.
- N+1 SQL count regression budgets.
- Entity lifecycle and cascade tests.
- Optimistic locking tests.
- Cache consistency tests.
- Batch insert/update throughput tests.
- SQL plan checks on the target DBMS.
- Performance baselines on representative workloads.

### 29.4. Never Rely on H2 to Prove Provider Swaps

H2 tests help sanity-check basic logic, yet PostgreSQL/Oracle/MySQL differ in dialects, locks, and indexes. If portability is a real requirement, run integration tests across every committed provider and DBMS.

## 30. Portability Test Suite: Verifying Portability Claims

If a product claims support for both Hibernate and EclipseLink, maintain a corresponding **test matrix**.

### 30.1. Test Functional Correctness First

For example, the same `OrderReadRepository` must pass:

- Exact expected Orders.
- No cross-tenant leaks.
- Proper sort order.
- Exact pagination.
- Correct null/optional relationship behavior.
- Exact values, enums, and versions mapped.

### 30.2. Test Provider Swapping

```text
               Same JPA repository tests
                         |
              +----------+----------+
              |                     |
              v                     v
         Hibernate PU          EclipseLink PU
              |                     |
              v                     v
       DBMS test target       DBMS test target
```

Not every product needs dual-provider CI. Only run it when **provider portability is an actual commitment**; otherwise keeping explicit dependencies and testing your true stack is more efficient.

### 30.3. Performance Is a Separate Goal

Matching functional outputs across providers does not mean matching SLOs. Profile each provider/DBMS pair separately.

### 30.4. Provider-Specific Optimizations Need Portable Alternatives

If the Hibernate implementation uses `@Fetch(SUBSELECT)`, EclipseLink tests cannot assume that annotation works identically.

Options:

- Supply an alternate JPQL-query repository implementation.
- Provide deployment-time provider settings.
- Adopt a shared portable strategy instead.
- Or formally narrow the supported provider list.

### 30.5. Never Claim Portability Just Because `jakarta.persistence` Is Imported

A single code path can mix:

- Standard `EntityManager`.
- Non-standard HQL query extensions.
- `setHint` with Hibernate hint strings.
- PostgreSQL-only native SQL.
- Mappings relying on Hibernate naming conventions.

**Portability must be judged across the entire execution path**, not just top-of-file imports.

## 31. Transactions, Caching, and Consistency When Optimizing

An optimization succeeds only when it preserves business semantics.

### 31.1. Bulk Updates vs. Dirty Checking

Replacing managed updates with bulk JPQL `UPDATE` cuts SQL counts yet skips per-row entity callbacks and leaves loaded managed instances out of sync.

### 31.2. Read-Only Mode vs. Writes

A provider read-only optimization can alter dirty checking. If callers later mutate returned entities expecting automatic flush, subtle data-loss bugs emerge.

### 31.3. Native SQL vs. L1/L2 State

Native SQL updates bypass and desynchronize the persistence context. Applications must manage flush/clear/reload and cache invalidation explicitly.

### 31.4. Batching vs. Failure Recovery

A batched DML failure can roll back the whole transaction; retries, idempotency, and per-row failure isolation must be planned when business rules demand them.

### 31.5. Fetch Joins vs. Paginated Results

To-many fetch joins with paging risk missing/duplicate roots or in-memory pagination. Never sacrifice correctness just to squeeze into one SQL query.

### 31.6. Cache vs. Freshness

L2/query caches speed reads yet risk stale data when external writers bypass invalidation. Align cache TTL/invalidation policies with business freshness rules.

### 31.7. Locking vs. Throughput

Pessimistic locking prevents certain races while increasing lock waits. Never pick lock modes merely as a performance hack.

## 32. Common Mistakes

### Mistake 1 — Equating Standard JPA APIs with Identical SQL

Portable JPA source does not mean every DBMS executes identical SQL or achieves identical latency.

### Mistake 2 — Treating All Native SQL as Unmanageable

Vendor SQL wrapped cleanly inside tested adapters is often manageable; deliberate dependencies are not automatically flawed design.

### Mistake 3 — Optimizing Before Measuring

Without baselines, you cannot tell whether an extension helped or merely added complexity.

### Mistake 4 — Using Hibernate Annotations and Calling Them Portable

`@BatchSize` and `@Fetch(SUBSELECT)` are not standard JPA.

### Mistake 5 — Thinking `hibernate.jdbc.batch_size` Is a JPA Property

It is Hibernate-specific configuration, not part of `jakarta.persistence.*`.

### Mistake 6 — Thinking `flush/clear` Automatically Enables JDBC Batching

Persistence-context chunking and JDBC driver batching are separate mechanisms.

### Mistake 7 — Thinking `saveAll` Always Produces One Multi-Row SQL INSERT

Statement count, batching, and semantics depend on provider, configuration, and ID strategy.

### Mistake 8 — Setting `EAGER` Everywhere to Prevent N+1

Often creates secondary selects or massive over-fetching in other endpoints.

### Mistake 9 — Using Multi-Collection `JOIN FETCH` with Pagination

Risks row multiplication and in-memory pagination.

### Mistake 10 — Assuming `EntityGraph` Guarantees One Exact SQL Statement

Specifications let providers choose execution strategies.

### Mistake 11 — Using DTO Projections Where Managed Entity Lifecycles Are Needed

DTOs lack dirty checking and cascades.

### Mistake 12 — Mutating Entities Returned by Read-Only Queries

Provider read-only modes may suppress or alter expected dirty checking.

### Mistake 13 — Running Bulk DML Without Managing Persistence Context State

Loaded managed entities can go stale, and callback/version semantics differ.

### Mistake 14 — Treating L2 Entity Cache as Standard Query Caching

Query caching is provider-specific, not a shared standard API.

### Mistake 15 — Enabling Caches Without Consistency Policies

External writes can leave cached entries stale.

### Mistake 16 — Treating `query.timeout` as a Query Speedup

Timeouts limit waits; they do not fix execution plans.

### Mistake 17 — Ignoring Database Indexes and Execution Plans

Slow SQL caused by missing indexes rarely improves by swapping fetch strategies.

### Mistake 18 — Optimizing Only SQL Count

One bloated SQL join can burn far more CPU, I/O, and memory than a few targeted queries.

### Mistake 19 — Testing Only on Tiny Datasets

N+1 queries and row explosions easily hide at 10 rows.

### Mistake 20 — Comparing Cold Caches Against Warm Caches

Unmatched cache states invalidate comparisons.

### Mistake 21 — Using Global Hibernate `Statistics` Under Concurrency

Counters mix signals across concurrent threads.

### Mistake 22 — Forgetting JDBC Prepare Count Differs from Execution Count

Statement preparation and execution are distinct metrics.

### Mistake 23 — Timing Methods Without Timing Commit

In Spring transaction proxies, flush and commit run after the method body returns.

### Mistake 24 — Putting Raw SQL or IDs in Metric Tags

Creates cardinality explosions and risks leaking sensitive data.

### Mistake 25 — Skipping Provider Upgrade Performance Tests

Hints, SQL generation, and cache defaults shift across versions.

### Mistake 26 — Enabling Every Hibernate Optimization at Once

Obscures what helped, hides interactions, and complicates regressions.

### Mistake 27 — Using `StatelessSession` Like a Normal `EntityManager`

Lifecycle, dirty-checking, and cascade expectations diverge sharply.

### Mistake 28 — Treating `@DynamicUpdate` as Unconditionally Faster

More SQL shapes and lost statement-cache reuse can outweigh fewer updated columns.

### Mistake 29 — Guessing an Index Will Help Without Checking Plans

Verify DB plans and weigh write overhead.

### Mistake 30 — Claiming Portability Based Solely on Zero Hibernate Imports

SQL dialects, hint strings, XML mappings, and DB indexes still introduce vendor lock-in.

## 33. Practice Exercises

### Exercise 1 — Classify the Solution

```java
query.setMaxResults(50);
```

**Answer:** Standard JPA API. Contract is portable; execution plan depends on provider and DBMS.

### Exercise 2 — Classify the Hibernate Annotation

```java
@BatchSize(size = 32)
private List<OrderLine> lines;
```

**Answer:** Provider-specific. Optimizes lazy batch fetching under Hibernate.

### Exercise 3 — Choosing Between Projection and Fetch Join

An API needs only Order ID, reference, and Customer name.

**Hint:** Try a JPQL DTO projection first; no need to materialize managed Orders or Customers when no entity updates happen.

### Exercise 4 — When Managed Entities Are Needed

A service updates `PurchaseOrder` relying on `@Version` and dirty checking.

**Hint:** Use an entity query with a focused fetch plan; DTO projections do not replace managed lifecycles.

### Exercise 5 — Batch Import

A team calls `flush()/clear()` every 100 records yet SQL statements remain numerous.

**Answer:** `flush/clear` is standard chunking, not proof of JDBC batching. Inspect Hibernate batch config, ID strategy, and driver metrics.

### Exercise 6 — `IDENTITY` and Batching

500 Products use `GenerationType.IDENTITY`; the team sets `hibernate.jdbc.batch_size=50` expecting all `INSERT`s to batch.

**Answer:** Hibernate limits insert batching with `IDENTITY` in many configs. Measure empirically and evaluate key strategies if schema/DB permit.

### Exercise 7 — Optimizing SQL Count

A massive `JOIN FETCH` produces 300,000 rows vs. 3 targeted queries totaling 10,000 rows.

**Answer:** The 3 targeted queries can win handily; compare rows, bytes, p95, and heap rather than counting SQL alone.

### Exercise 8 — `EntityGraph`

```java
query.setHint("jakarta.persistence.fetchgraph", graph);
```

**Answer:** Standard JPA hint; does not mandate identical SQL across providers.

### Exercise 9 — PostgreSQL Native SQL

A query uses `jsonb @>`.

**Answer:** `createNativeQuery()` is standard JPA, while the SQL operator is PostgreSQL-specific.

### Exercise 10 — Query Timeout

```java
query.setHint("jakarta.persistence.query.timeout", 2000);
```

**Answer:** Standard timeout hint; does not speed up SQL plans, and actual enforcement must be tested.

### Exercise 11 — Provider Migration

A project using Hibernate `@Fetch(SUBSELECT)` plans to move to EclipseLink.

**Hint:** Do not expect the annotation to work identically; redesign via JPQL batching/fetching queries or add a tested EclipseLink-specific adapter.

### Exercise 12 — Caching

A project enables Hibernate query cache alongside `@Cacheable`.

**Answer:** `@Cacheable` belongs to JPA; Hibernate query cache is provider-specific. Measure hit/miss behavior and data freshness.

### Exercise 13 — Indexing

A query filtering `status` and sorting `created_at` runs slowly.

**Hint:** Inspect the query plan and indexes; SQL indexes belong in database migrations rather than JPA-layer tweaks.

### Exercise 14 — Evaluating Trade-Offs

Portable JPA projection achieves p95 = 80 ms, native SQL achieves p95 = 77 ms, and SLO is 150 ms.

**Hint:** When the difference is tiny and maintenance cost high, keeping the portable projection makes sense. Confirm with real representative benchmarks.

### Exercise 15 — Batch Fetch Does Not Shrink Entity Count

Previously 100 Customers ran 100 `SELECT`s; batch fetching drops to 4 `SELECT`s yet still loads 100 Customers.

**Answer:** Expected. Batching cuts SQL round trips rather than materialized entity counts.

### Exercise 16 — Bulk Update

Replacing 10,000 managed updates with one bulk JPQL `UPDATE`.

**Answer:** Can run faster, provided versioning, callbacks, stale persistence contexts, and cache rules are handled safely.

### Exercise 17 — Preventing Extension Sprawl

An application service calls Hibernate `Session` across 50 methods.

**Hint:** Isolate into repository/adapter boundaries so business interfaces stay provider-agnostic.

### Exercise 18 — Testing Portability

A JPA query runs on Hibernate + H2; the team announces support for EclipseLink + PostgreSQL.

**Answer:** Insufficient. Test directly against every supported provider and DBMS.

### Exercise 19 — Statistics

`getPrepareStatementCount() == 5`.

**Answer:** Does not guarantee exactly 5 JDBC executions everywhere; inspect actual telemetry tooling.

### Exercise 20 — Provider Version Bump

After a major Hibernate upgrade, p95 jumps 30%.

**Hint:** Compare SQL shapes, fetch behaviors, cache settings, JDBC batching, query plans, and workloads before/after; review changed defaults and extension APIs.

## 34. Self-Check Questions

**1. What is a portable optimization?**

Optimizing via standard JPA contracts or provider-agnostic query/data design, noting real runtime measurements remain essential.

**2. What is a provider-specific optimization?**

Optimizing using proprietary APIs, annotations, config settings, query hints, or behaviors tied to one provider.

**3. Does JPA standardize query speed?**

No. It standardizes certain APIs and semantics, never SQL plans or latency.

**4. Which category does `EntityManager` belong to?**

Standard JPA.

**5. Which category do JPQL constructor projections belong to?**

Standard JPA.

**6. Which category does the Criteria API belong to?**

Standard JPA.

**7. Which category does `JOIN FETCH` belong to?**

Standard JPQL.

**8. Which category does `EntityGraph` belong to?**

Standard JPA.

**9. Which category does `hibernate.jdbc.batch_size` belong to?**

Hibernate-specific configuration.

**10. Is `@BatchSize` portable between Hibernate and EclipseLink?**

No, it is Hibernate-specific.

**11. Is `@Fetch(SUBSELECT)` part of standard JPA?**

No.

**12. Is `@Cacheable` part of standard JPA?**

Yes, though cache backends and runtime performance depend on the provider.

**13. Is Hibernate's query cache part of standard JPA?**

No.

**14. Since `setHint` is standard, are `org.hibernate.*` hint names portable?**

No. The setter API is standard, whereas hint keys and values can be proprietary.

**15. Does `jakarta.persistence.query.timeout` speed up SQL?**

No. It bounds execution wait times where supported.

**16. Is `createNativeQuery` standard JPA?**

Yes, though the SQL string inside can be vendor-specific.

**17. Is `jsonb @>` portable SQL?**

No, that syntax is PostgreSQL-specific.

**18. Does `flush()/clear()` automatically enable JDBC batching?**

No.

**19. How do Hibernate JDBC batching and batch fetching differ?**

One batches DML write executions; the other batches association/entity loads.

**20. Can `GenerationType.IDENTITY` restrict batching?**

Yes, particularly with Hibernate insert batching strategies.

**21. What caveats apply when using to-many `JOIN FETCH` with paging?**

Row multiplication, duplicate roots, and risk of in-memory pagination.

**22. Can DTO projections replace entity dirty checking?**

No.

**23. Does Hibernate `StatelessSession` share JPA `EntityManager` lifecycle semantics?**

No.

**24. Why isn't `@DynamicUpdate` always better?**

It trades off extra SQL shapes, statement-cache fragmentation, and dirty-checking work.

**25. Is a 1-SQL query always faster than 3 SQL queries?**

No; extra rows, bytes, poor plans, and heavy hydration can make 1 SQL slower.

**26. Is a database index a Hibernate-only optimization?**

No; it is a physical schema/database optimization, often strongly DBMS-specific.

**27. Why benchmark before adopting extensions?**

To confirm actual bottlenecks and verify benefits outweigh coupling costs.

**28. What are the key metrics?**

SQL count, p95/p99 latency, rows/bytes, entity loads, memory/GC, and DB load.

**29. Does Hibernate `Statistics` belong to standard JPA?**

No.

**30. Can global Hibernate counters isolate one concurrent request accurately?**

Not without isolating workloads or using per-request attribution.

**31. Why does cache state matter?**

L1/L2 hits alter SQL counts and timings dramatically.

**32. Why verify business accuracy before optimizing?**

Fast queries returning wrong data, broken transactions, or unauthorized rows are invalid.

**33. How do you lower provider-switch costs?**

Program to interfaces, isolate adapters/config, and keep extensions out of domain/application layers.

**34. When is a proprietary extension the right choice?**

When backed by a measured bottleneck, clear payoff, full stack support, tests, and a maintenance plan.

**35. Does omitting `org.hibernate.*` imports guarantee portability?**

No; HQL extensions, native SQL, hint strings, and schema dependencies still bind you to vendors.

## 35. Synthesis Scenario: Choosing Solutions for 1 Million Orders

A production commerce service running Hibernate + PostgreSQL:

- `purchase_orders` table holds 1 million rows.
- API displays 50 Orders per page.
- Each Order has a Customer and averages 12 Lines.
- API returns reference, Customer name, Line count, and total amount.
- SLO p95 is under 200 ms.
- Team wants to retain the option to swap JPA providers, though no swap is scheduled yet.

### 35.1. Assumed Current State

Implementation:

```text
Load Page<PurchaseOrder>
    |
    +-- for each Order:
    |       Customer.name -> lazy load
    |       Lines.size() -> lazy load
    |       calculateTotal() -> materialize Lines
    |
    v
Map DTO -> JSON
```

With page size 50, SQL count explodes, heap allocation surges, and latency fluctuates wildly by Line count.

### 35.2. Step 1 — Measure Baseline

Collect:

- Per-request SQL execution count.
- SQL fingerprints.
- p50/p95/p99.
- DB execution plans for slow queries.
- Entity/collection loads.
- Returned rows.
- Cache hit/miss stats.
- Heap/GC metrics.
- Monetary total correctness.

### 35.3. Step 2 — Design a Portable Solution

Instead of fetching every Line, use:

1. One query fetching the page of Order IDs, references, and Customer names.
2. One JPQL aggregate query computing `COUNT(l)` and `SUM(l.quantity * l.unitPrice)` for those Order IDs.
3. One count query for total pages if required.
4. Service-layer DTO assembly.
5. Tenant/authorization predicates kept on every query.
6. Matching indexes deployed via migrations.

Illustrative aggregate JPQL:

```jpql
SELECT
    l.order.id,
    COUNT(l),
    SUM(l.quantity * l.unitPrice)
FROM OrderLine l
WHERE l.order.id IN :orderIds
GROUP BY l.order.id
```

Handle Orders with zero Lines, null aggregate sums, `SUM` return types, and currency rounding rules in the service. This query is just one piece of the workflow.

### 35.4. Step 3 — Re-Measure

If p95 meets SLO and SQL counts stay flat relative to page size, keep the portable design. There is zero reason to add Hibernate `@Fetch(SUBSELECT)` when aggregate projection already solves it.

### 35.5. Step 4 — When Portable Is Still Insufficient

If the aggregate query still lags on PostgreSQL under real plans/loads, evaluate:

- Database indexes and updated statistics.
- Materialized aggregations or persisted totals with a consistency policy.
- Optimized PostgreSQL native SQL queries.
- Workload-matched caching.
- Provider-specific hints isolated in an adapter.
- Pool/connection tuning beyond JPQL.

Benchmark every option alongside correctness tests.

### 35.6. Step 5 — Isolate Vendor Choices

```text
OrderSummaryService
       |
       v
OrderSummaryRepository
       |
       +-- JpaOrderSummaryRepository
       |
       +-- PostgresOptimizedOrderSummaryRepository
```

The service remains unaware of SQL dialects. Only the adapter swaps when targeting a different provider or DBMS.

### 35.7. Step 6 — Regression Guardrails

In CI:

- Seed representative distinct Customers.
- Seed skewed Line counts per Order (0, 1, 12, 200).
- Enforce a query budget for page size 50.
- Assert identical business outputs across repository implementations.
- Run integration tests against a production-like DBMS.
- Run performance tests with adequate sample counts for p95/p99.
- Test optimistic locking/caching if stateful.

### 35.8. When Should You Accept Long-Term Vendor Lock-In?

If a PostgreSQL-specific query slashes infrastructure cost, satisfies SLOs, aligns with in-house DB expertise, and carries no planned DB switch, it can be completely justified. What matters is **documenting the dependency and bounding its scope**, never pretending the query remains portable.

## 36. Conclusion

In JPA, portable optimizations and provider-specific optimizations are **not strict opposites**. They are two tiers of tools serving the same goal: accurate data, fast responses, and reasonable operational cost.

Principles to remember:

1. **Separate API, semantic, and performance portability.** Standard JPQL still generates different execution plans and latencies across DBs and providers.
2. **Cut unnecessary data first:** projections, pagination, use-case-driven fetch plans, query aggregations, and lean object graphs.
3. **Use standard JPA before adding extensions whenever sufficient**, especially `JOIN FETCH`, `EntityGraph`, JPQL/Criteria, and `setMaxResults`.
4. **Identify extensions explicitly:** Hibernate `@BatchSize`, `@Fetch(SUBSELECT)`, `hibernate.jdbc.batch_size`, `StatelessSession`, and EclipseLink batch fetching are not portable JPA APIs.
5. **Never confuse a standard JPA hint setter API with portable hint content.** Hint keys govern portability.
6. **Never confuse standard JDBC APIs with uniform driver behavior.** Fetch sizes and batching still need measurement.
7. **Native SQL can be the right choice** when delivering substantial gains while isolated and tested on the target DBMS.
8. **Optimize beyond SQL counts:** track p95/p99, rows, entity loads, heap, pool waits, and DB CPU/IO.
9. **Every optimization must preserve transaction, cache, version, and authorization semantics**, especially bulk DML, read-only modes, and caching.
10. **Isolate provider-specific code inside repositories/adapters**, keeping domain and application APIs loosely coupled.
11. **Re-run performance and correctness tests on provider/version upgrades** rather than assuming extensions behave identically.
12. **Decide from measured bottlenecks and ownership cost**, never slogans like "portable is always best" or "provider-specific is always fastest."

A system running **90% standard JPA and 10% measured, documented, tested extensions** can stay maintainable and fast. Success is measured not by zero `org.hibernate.*` imports, but by **ensuring every dependency is deliberate, cleanly bounded, clearly beneficial, and harmless to data correctness**.
