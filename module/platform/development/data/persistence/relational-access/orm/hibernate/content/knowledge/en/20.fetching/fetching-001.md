# Fetch Timing Differs from How Hibernate Retrieves Data

When Hibernate loads an entity that has relationships to other entities or collections, two separate questions must be answered:

1. **When is the related data loaded?** Immediately during the loading of the root entity, or only when the application accesses the relationship?
2. **How does Hibernate retrieve the data?** Using a `JOIN` in the same SQL statement, issuing a separate `SELECT`, batching multiple loads together, or using a subselect?

These two questions are often conflated when configuring `FetchType.LAZY` or `FetchType.EAGER`. However, `LAZY`/`EAGER` primarily describe **when the data must be ready**; they do not exclusively determine whether the SQL will use a `JOIN` or a `SELECT`. Understanding both dimensions helps you choose the right fetch plan, avoid N+1 queries, avoid loading too much data, and avoid coupling your API to an open session.

This lesson uses Jakarta Persistence and Hibernate ORM 6.x. Hibernate-specific annotations such as `@Fetch` and `@BatchSize` are explicitly noted. SQL snippets only illustrate query shapes; Hibernate may vary aliases, join order, and rendering depending on mapping, query, version, and `Dialect`.

## 1. Two dimensions of fetching: timing and style

**Fetch timing** describes whether data needs to be loaded early or delayed:

- **Immediate/eager:** data must be ready during entity loading according to the active fetch plan.
- **Delayed/lazy:** data loading is deferred until the application accesses it or another operation requires it.

**Fetch style** describes how the data is retrieved:

- **JOIN:** uses a join in the same SQL query as the root entity.
- **SELECT:** issues a separate `SELECT` statement to load the association/collection.
- **BATCH:** one `SELECT` loads multiple associations/proxies at once by a group of IDs.
- **SUBSELECT:** loads collections for a group of owners using a query based on the query that loaded those owners.

~~~mermaid
flowchart TD
    A["Fetch plan"] --> B["Fetch timing (when)"]
    A --> C["Fetch style (how)"]
    B --> D["Immediate / Eager"]
    B --> E["Delayed / Lazy"]
    C --> F["JOIN"]
    C --> G["SELECT"]
    C --> H["BATCH"]
    C --> I["SUBSELECT"]
    D --> J["Data ready per plan"]
    E --> K["May load on access"]
    F --> L["Single SQL with join"]
    G --> M["Separate SQL"]
    H --> N["Single SQL for a group of IDs"]
    I --> O["Single SQL for a group of collection owners"]
~~~

Not every timing/style combination is used in the same way across all mappings. `JOIN` usually loads immediately because the data is already present in the result set; a delayed association may use a proxy first and then load via `SELECT` when accessed. `BATCH` may defer loading until the first access, and then load multiple pending proxies at once.

**Asking "LAZY or EAGER?" does not answer "how many SQL queries?"** To know the query count and SQL shape, you must inspect the specific fetch style and fetch plan.

## 2. Example model

Suppose a store has customers, purchase orders, and order items:

~~~java
import jakarta.persistence.*;
import java.util.ArrayList;
import java.util.List;

@Entity
@Table(name = "customers")
public class Customer {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false)
    private String name;

    @OneToMany(mappedBy = "customer", fetch = FetchType.LAZY)
    private List<PurchaseOrder> orders = new ArrayList<>();

    protected Customer() {}

    public Long getId() { return id; }
    public String getName() { return name; }
    public List<PurchaseOrder> getOrders() { return orders; }
}

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    @OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
    private List<OrderItem> items = new ArrayList<>();

    @Column(nullable = false, length = 24)
    private String status;

    protected PurchaseOrder() {}

    public Long getId() { return id; }
    public Customer getCustomer() { return customer; }
    public List<OrderItem> getItems() { return items; }
    public String getStatus() { return status; }
}

@Entity
@Table(name = "order_items")
public class OrderItem {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private PurchaseOrder order;

    @Column(nullable = false)
    private String productName;

    protected OrderItem() {}

    public String getProductName() { return productName; }
}
~~~

The example explicitly declares associations as `LAZY` so callers can choose the data to load per use case. JPA defaults: `@ManyToOne` and `@OneToOne` are `EAGER`; `@OneToMany` and `@ManyToMany` are `LAZY`. `LAZY` is a hint in JPA; providers may have support limitations, especially with basic attributes or inverse one-to-one relationships.

## 3. Fetch timing: EAGER and LAZY

### 3.1. EAGER does not mean JOIN

~~~java
@ManyToOne(fetch = FetchType.EAGER)
@JoinColumn(name = "customer_id")
private Customer customer;
~~~

`EAGER` requires the association to be ready per fetch semantics when the entity is returned. However, Hibernate **is not required to execute this with a single `JOIN`**. For a JPQL/HQL query without a fetch join, Hibernate may:

1. `SELECT` the list of orders.
2. Read the customer ID from each row.
3. Issue additional `SELECT` statements to load the `EAGER` customers.

If many orders reference many distinct customers, this can generate multiple secondary queries. `EAGER` can lead to N+1; batch fetching/caching may reduce the query count, but you should not assume they are always enabled.

~~~text
EAGER = a requirement on association availability.
JOIN = one way to execute a fetch.
EAGER is not synonymous with JOIN.
~~~

If a use case needs an association in the same SQL query, specify a fetch join or an appropriate fetch plan instead of relying on global `EAGER`.

### 3.2. LAZY does not mean "never load"

~~~java
@ManyToOne(fetch = FetchType.LAZY)
private Customer customer;
~~~

When loading `PurchaseOrder`, Hibernate may only create a proxy/reference for `Customer`. When the code calls:

~~~java
String customerName = order.getCustomer().getName();
~~~

Hibernate initializes the reference if the data has not been loaded yet, typically using a `SELECT`. If the association is already in the persistence context or an applicable cache, an extra SQL query is not necessarily issued.

`LAZY` only defers loading until needed; **it does not eliminate the need for data**. If the caller ends up traversing every association, Hibernate still has to load them.

### 3.3. LAZY basic attributes

For simple fields like long text content, JPA allows declaring:

~~~java
@Basic(fetch = FetchType.LAZY)
@Lob
private String longDescription;
~~~

To defer loading basic attributes, Hibernate usually requires bytecode enhancement supporting lazy attribute loading. If the entity is not enhanced or the environment does not support it, the provider may load the field eagerly. Hibernate also has lazy groups: multiple lazy attributes may be loaded in groups depending on configuration. Do not assume every basic property becomes lazy solely by adding the annotation.

### 3.4. Proxies and when SQL is issued

A proxy can provide the ID without loading the full target. For instance, `order.getCustomer().getId()` sometimes does not need to initialize the proxy because the ID is already known. Accessing `getName()` generally requires loading the target.

Do not over-rely on the runtime proxy representation: bytecode enhancement, inheritance, and mapping can change it. Use DTOs/fetch plans to define the data a caller needs rather than letting a serializer arbitrarily touch proxies.

### 3.5. LazyInitializationException is a lifecycle error

~~~java
PurchaseOrder order;
try (EntityManager em = emf.createEntityManager()) {
    order = em.find(PurchaseOrder.class, 42L);
}

// Persistence context is closed.
String name = order.getCustomer().getName(); // May fail.
~~~

If `customer` is uninitialized when the context closes, Hibernate no longer has an open `Session` to load the data and may throw `LazyInitializationException`. Load the required data within a transaction and return a DTO; do not keep a `Session` open indefinitely or turn every relationship to `EAGER` just to avoid the exception.

## 4. JOIN fetch style: retrieving associations in the same SQL query

### 4.1. Fetch join in JPQL/HQL

~~~java
PurchaseOrder order = entityManager.createQuery(
        "select o from PurchaseOrder o " +
        "join fetch o.customer " +
        "where o.id = :id",
        PurchaseOrder.class
    )
    .setParameter("id", 42L)
    .getSingleResult();
~~~

The SQL may look like:

~~~sql
select o.id, o.customer_id, o.status, c.id, c.name
from purchase_orders o
join customers c on c.id = o.customer_id
where o.id = ?;
~~~

The `fetch` keyword is significant: `join o.customer` uses a join to filter/query by the relationship; `join fetch o.customer` requests loading the association into the resulting entity graph.

If the relationship is optional and you need to keep orders without a customer, use `left join fetch`:

~~~java
List<PurchaseOrder> orders = entityManager.createQuery(
        "select o from PurchaseOrder o " +
        "left join fetch o.customer",
        PurchaseOrder.class
    )
    .getResultList();
~~~

### 4.2. Collection fetch join

~~~java
PurchaseOrder order = entityManager.createQuery(
        "select distinct o from PurchaseOrder o " +
        "left join fetch o.items " +
        "where o.id = :id",
        PurchaseOrder.class
    )
    .setParameter("id", 42L)
    .getSingleResult();
~~~

A single SQL statement joins `purchase_orders` with `order_items`. If an order has 5 items, the result set may contain 5 rows for the same order ID. Hibernate builds one root entity and its collection from those rows. `distinct` typically expresses the intent to deduplicate roots in JPQL; Hibernate 6 also deduplicates root entities in fetch join cases per its semantics. However, **the database still has to process the joined rows**.

### 4.3. Benefits and costs of JOIN

| Benefit | Cost / risk |
| --- | --- |
| Fewer round trips for fetched associations | SQL rows multiply when joining collections |
| Can load the needed graph in one query | Wide result set, repeated root data |
| Fetch plan is explicit at the query | Joining multiple collections can cause a Cartesian product |
| Suits detail pages with a known graph | Pagination over collection fetch joins is complex |
| Avoids secondary `SELECT`s for joined associations | Can hit `MultipleBagFetchException` when fetching multiple bags |

### 4.4. Do not arbitrarily fetch join multiple large collections

Suppose an order has 5 items and 4 notes. Fetch joining both collections in the same query can produce roughly 5 × 4 = 20 rows for a single order, because the child sets combine into a Cartesian product. When collections are large, the result set inflates rapidly.

Hibernate may reject fetching multiple bag-valued associations simultaneously with `MultipleBagFetchException` because it cannot accurately reconstruct bag semantics in some cases. Changing `List` to `Set` solely to bypass the exception is not always right: it alters semantics and can mask legitimate duplicate data.

Better alternatives typically include:

- Fetch join one collection and batch fetch the other.
- Split into two queries within the same persistence context.
- Use a DTO projection.
- Use a collection type whose semantics match the domain, without changing types merely to avoid an error.

### 4.5. Pagination and collection fetch joins

Do not default to using `setFirstResult()`/`setMaxResults()` on a collection fetch join query. SQL pagination slices **joined rows**, not necessarily the exact number of root entities. Hibernate may have to apply pagination in memory or warn/fail depending on configuration, loading far too much data.

A commonly used pattern:

1. Query a page of root entity IDs with stable sorting/filtering.
2. Run a second query to fetch the required associations for that set of IDs.
3. Reassemble the results in the order of the first page's IDs.

Or use a DTO projection/batch fetching if only display data is needed. Inspect the SQL and execution plan against real data.

## 5. SELECT fetch style: separate query when needed

`SELECT` fetching loads an association using a different query from the one that retrieved the owner entity:

~~~text
Query 1: SELECT orders ...
When accessing order.customer:
Query 2: SELECT customer WHERE id = ?
~~~

With a `LAZY` proxy, the `SELECT` may only be issued when the caller accesses it. With an unjoined `EAGER` association, the secondary `SELECT` may fire immediately while completing entity loading. Therefore, **the `SELECT` style does not determine timing**: it can be used with either `LAZY` or `EAGER` depending on the fetch plan.

### 5.1. N+1 queries

~~~java
List<PurchaseOrder> orders = entityManager.createQuery(
        "select o from PurchaseOrder o",
        PurchaseOrder.class
    )
    .getResultList();

for (PurchaseOrder order : orders) {
    System.out.println(order.getCustomer().getName());
}
~~~

If there are N orders and each customer proxy needs separate initialization, this can happen:

~~~sql
select ... from purchase_orders;        -- 1 query
select ... from customers where id=?;   -- secondary query
select ... from customers where id=?;   -- secondary query
-- ...
~~~

This is N+1: one query fetching the root list and many secondary queries fetching the association. If multiple orders reference a customer already present in the persistence context/cache, the query count may be lower than N; do not rely on that as a strategy.

### 5.2. SELECT can be a good choice

`SELECT` is not inherently bad. It fits when an association is not always needed, related data is large, only a subset of owners are accessed, a join would multiply rows, or batch fetching can group multiple loads. Choose `SELECT` deliberately and measure round trips rather than treating every secondary `SELECT` as a bug.

## 6. BATCH fetch style: grouping multiple proxies or collections

Batch fetching reduces N+1 by combining the IDs of multiple uninitialized proxies/collections into a single `SELECT` statement.

~~~java
import org.hibernate.annotations.BatchSize;

@Entity
@Table(name = "customers")
@BatchSize(size = 16)
public class Customer {
    @Id
    private Long id;
    private String name;
    protected Customer() {}
}
~~~

When the application loads 40 orders and then accesses their customers, Hibernate can load pending customer proxies in groups of up to 16 IDs, depending on the batch queue, cache hits, and DBMS parameter limits.

Illustrative SQL:

~~~sql
select c.id, c.name
from customers c
where c.id in (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
~~~

If 40 distinct customers need loading, it might take around 3 batch queries instead of 40 separate `SELECT`s. The exact number depends on the association, pending proxies, cache, parameter limits, and access pattern.

### 6.1. Batch size on entities and collections

`@BatchSize` can be placed on an entity to batch entity proxies or on a collection mapping to batch collection owners:

~~~java
@OneToMany(mappedBy = "customer", fetch = FetchType.LAZY)
@BatchSize(size = 16)
private List<PurchaseOrder> orders = new ArrayList<>();
~~~

A global default can also be configured:

~~~properties
hibernate.default_batch_fetch_size=16
~~~

In Spring Boot, the property is typically placed under `spring.jpa.properties.hibernate.default_batch_fetch_size=16`. Choose the batch size based on workload, driver, and DBMS parameter limits; an overly large batch can increase memory/result size.

### 6.2. Fetch batching vs. JDBC DML batching

| Mechanism | Purpose | Example |
| --- | --- | --- |
| Fetch batch | Load multiple entities/collections in one `SELECT` | `WHERE id IN (?, ?, ...)` |
| JDBC DML batch | Group multiple `INSERT`/`UPDATE`/`DELETE` statements | `hibernate.jdbc.batch_size` |
| Application batch | Process many items in business chunks | One transaction per chunk |

`@BatchSize` is a read mechanism. It does not enable JDBC insert batching.

### 6.3. BATCH can still keep LAZY timing

The association remains `LAZY`; the first time a proxy is initialized, Hibernate can load multiple pending proxies at once. This is a clear example: delayed timing, `BATCH` style.

## 7. SUBSELECT fetch style: loading collections for a group of owners

`SUBSELECT` fetching applies primarily to collections. When Hibernate loads a set of owners via a query, and then a collection of one owner in that set is initialized, Hibernate can load the collections for **the entire group of owners** using a `SELECT` based on the previous query.

~~~java
import org.hibernate.annotations.Fetch;
import org.hibernate.annotations.FetchMode;

@OneToMany(mappedBy = "customer", fetch = FetchType.LAZY)
@Fetch(FetchMode.SUBSELECT)
private List<PurchaseOrder> orders = new ArrayList<>();
~~~

Example querying 20 customers:

~~~java
List<Customer> customers = entityManager.createQuery(
        "select c from Customer c where c.name like :prefix",
        Customer.class
    )
    .setParameter("prefix", "A%")
    .getResultList();
~~~

When code accesses `customers.get(0).getOrders()`, Hibernate can load the orders for that group of customers with SQL shaped like:

~~~sql
select o.*
from purchase_orders o
where o.customer_id in (
    select c.id
    from customers c
    where c.name like ?
);
~~~

This is illustrative SQL; Hibernate may render the subselect differently depending on the query, filters, and dialect. The key idea is that a single collection initialization can load the collection for the whole group of owners rather than issuing one `SELECT` per customer.

### 7.1. When SUBSELECT is useful

- The application loads a group of owners and traverses the collection of almost every owner.
- Collection sizes are moderate.
- You want to reduce N+1 without joining the collection and multiplying root rows.
- The initial query produces a clearly bounded set of owners.

### 7.2. When to be cautious

- If only one owner's collection is accessed, a subselect may load unneeded collections for other owners.
- If the owner query returns a very large set, the collection results can consume significant memory and DB I/O.
- Filters, pagination, query shape, and persistence context affect the owner group.
- This is a Hibernate-specific fetch mode, not a portable JPQL option.

`BATCH` groups IDs by batch size; `SUBSELECT` uses the owner set from the previous query to load related collections.

## 8. Summary table of fetch styles

| Fetch style | Typical SQL | Typical timing | Strengths | Risks |
| --- | --- | --- | --- | --- |
| JOIN | Single `SELECT` with `JOIN` | Immediate in query | Fewer round trips | Duplicate rows, Cartesian product, pagination |
| SELECT | Separate `SELECT` by ID/owner | Immediate or delayed | Loads only when needed if `LAZY` | N+1 |
| BATCH | `SELECT` with multiple IDs in `IN` list | Usually delayed until access | Reduces N+1 while avoiding large joins | Batch size and over-fetching |
| SUBSELECT | `SELECT` collections by owner set | Usually delayed | One query for a group of collections | May load too many owners |

There is no single best fetch style for every relationship. An order detail page may suit `JOIN`; an order list needing only statuses may not need customers; a customer page with multiple collections may suit `BATCH`/`SUBSELECT`.

## 9. JPA FetchType and Hibernate FetchMode

### 9.1. JPA `FetchType`

`jakarta.persistence.FetchType` consists of `EAGER` and `LAZY`. `EAGER` requires association data to be ready per contract; `LAZY` allows the provider to defer loading. JPA has no standard annotation to specifically request `SELECT`, `BATCH`, or `SUBSELECT`.

### 9.2. Hibernate `@Fetch`

Hibernate provides `org.hibernate.annotations.Fetch` and `FetchMode`:

~~~java
@Fetch(FetchMode.SELECT)
@OneToMany(mappedBy = "customer", fetch = FetchType.LAZY)
private List<PurchaseOrder> orders = new ArrayList<>();
~~~

Common modes:

- `FetchMode.SELECT`: loads via separate `SELECT`.
- `FetchMode.JOIN`: uses `JOIN`; usually implies immediate/eager fetching for the association.
- `FetchMode.SUBSELECT`: loads collections for a group of owners via subselect.

`@Fetch` is Hibernate-specific. Mapping-level `JOIN` configuration may cause an association to load eagerly even if the field declares `LAZY`; verify the semantics for your exact version. For a single query's specific needs, a fetch join or `EntityGraph` usually expresses intent more clearly than changing the default mapping.

### 9.3. `@BatchSize` is not a FetchType

`@BatchSize` adjusts how many entities/collections are grouped when Hibernate performs batch fetching. It does not turn an association from `EAGER` to `LAZY` or vice versa.

## 10. Entity Graph: data needed for a use case

JPA Entity Graph lets you select the associations to fetch for a single query without changing the entity's default fetch type.

~~~java
@Entity
@NamedEntityGraph(
    name = "PurchaseOrder.withCustomer",
    attributeNodes = @NamedAttributeNode("customer")
)
public class PurchaseOrder {
    // Other attributes.
}
~~~

Usage:

~~~java
EntityGraph<?> graph = entityManager.getEntityGraph(
        "PurchaseOrder.withCustomer"
);

PurchaseOrder order = entityManager.find(
        PurchaseOrder.class,
        42L,
        Map.of("jakarta.persistence.fetchgraph", graph)
);
~~~

Missing imports in the snippet: `jakarta.persistence.EntityGraph`, `NamedEntityGraph`, `NamedAttributeNode`, and `java.util.Map`.

Two main hints:

| Hint | General semantics |
| --- | --- |
| `jakarta.persistence.fetchgraph` | Attributes in the graph are treated as eager for this fetch; attributes outside the graph are treated as lazy per fetch graph semantics |
| `jakarta.persistence.loadgraph` | Attributes in the graph are fetched eagerly; attributes outside the graph keep their default fetch semantics |

`EntityGraph` specifies **what data to fetch**, while the provider chooses `JOIN`, `SELECT`, or another appropriate approach; it does not mandate a single SQL `JOIN`. Subgraphs can describe nested association paths. Deep graphs can still produce large joins, secondary `SELECT`s, or Cartesian products.

## 11. Choosing tools per query

| Tool | Scope | When suitable |
| --- | --- | --- |
| JPQL/HQL `join fetch` | One specific query | Need to load associations alongside results |
| JPA EntityGraph | One find/query call | Want to decouple fetch plan from JPQL and mapping |
| `@BatchSize`/default batch size | Hibernate mapping/config | Many lazy proxies or collections accessed in groups |
| `@Fetch(SUBSELECT)` | Collection mapping | Loading collections for the owner set just queried |
| `@Fetch(FetchMode.JOIN)` | Association mapping | Relationship frequently requires an immediate join |
| DTO projection | One specific query | Only need fields for API/report, no managed graph needed |

You do not need to pick a single tool for the entire system. For example: default mappings `LAZY`, query fetch joins customer, and items collection uses batch fetching when needed. Avoid overlapping configurations that are hard to predict, and keep fetch plans easy to understand per use case.

## 12. N+1 and handling approaches

Suppose a page displays 100 orders, customer names, and item counts:

~~~java
List<PurchaseOrder> orders = entityManager.createQuery(
        "select o from PurchaseOrder o order by o.id",
        PurchaseOrder.class
    )
    .getResultList();

for (PurchaseOrder order : orders) {
    String customerName = order.getCustomer().getName();
    int itemCount = order.getItems().size();
}
~~~

This can trigger one query for orders, many queries for customers, and many queries for items. Actual counts depend on the identity map, cache, and batch settings.

### 12.1. To-one fetch join

~~~java
List<PurchaseOrder> orders = entityManager.createQuery(
        "select o from PurchaseOrder o " +
        "join fetch o.customer order by o.id",
        PurchaseOrder.class
    )
    .getResultList();
~~~

Suitable if every order on the page needs its customer. A to-one join generally multiplies rows much less than a collection join.

### 12.2. Batch fetching collections

Keep `items` `LAZY` and add `@BatchSize` on the collection or configure a default batch size. When the loop accesses `items`, Hibernate groups owner IDs into batches, avoiding collection joins that multiply root rows.

### 12.3. DTO projection

If you only need the ID, customer name, and item count, there is no need to hydrate an entity graph:

~~~java
public record OrderRow(
        Long orderId,
        String customerName,
        Long itemCount
) {}
~~~

~~~java
List<OrderRow> rows = entityManager.createQuery(
        "select new com.example.api.OrderRow(" +
        "o.id, c.name, count(i)) " +
        "from PurchaseOrder o " +
        "join o.customer c " +
        "left join o.items i " +
        "group by o.id, c.name " +
        "order by o.id",
        OrderRow.class
    )
    .getResultList();
~~~

The package name `com.example.api.OrderRow` is illustrative and should match your project. Projection returns only the screen's required data and avoids managing unnecessary entity state.

### 12.4. Separate collection query for a page of IDs

For pagination, you can fetch the page of order IDs first and then query items for those IDs:

~~~java
List<Long> ids = entityManager.createQuery(
        "select o.id from PurchaseOrder o order by o.id",
        Long.class
    )
    .setFirstResult(offset)
    .setMaxResults(pageSize)
    .getResultList();

List<OrderItem> items = entityManager.createQuery(
        "select i from OrderItem i where i.order.id in :ids",
        OrderItem.class
    )
    .setParameter("ids", ids)
    .getResultList();
~~~

Then group items by order ID or use batch fetching. Handle empty pages and preserve root ordering from the initial ID list if the second query does not share the same ordering.

## 13. To-one and to-many have different characteristics

### 13.1. To-one

`@ManyToOne` and `@OneToOne` generally return a single target. `JOIN` fetching is usually efficient if only a few to-one associations are needed. However, the `EAGER` default on to-one associations can cause secondary `SELECT`s when root queries do not join them, so they are commonly declared `LAZY` and fetched per use case.

Some inverse one-to-one relationships are difficult to make lazy because Hibernate needs to determine whether the target exists when there is no FK on the owner side. Bytecode enhancement, shared primary keys, and specific mappings can affect this; do not assume `LAZY` is always a simple proxy.

### 13.2. To-many

`@OneToMany`/`@ManyToMany` can return many rows. `JOIN` fetching risks multiplying rows, complicating pagination, and loading large collections unintentionally. `BATCH`/`SUBSELECT` are often worth considering when callers need collections for multiple owners.

Do not set `EAGER` on every collection to dodge `LazyInitializationException`: it can load the entire graph in every use case.

### 13.3. Multiple bag fetch

Hibernate may throw `MultipleBagFetchException` when a single query simultaneously fetches multiple bag collections. This is a limitation related to bag semantics and combining multiple collection result sets. You can fetch one collection and batch the remaining ones, split the queries, or use a projection. Do not switch `List` to `Set` solely to bypass the error if domain semantics allow duplicate elements.

## 14. Fetching and caching: where does data come from?

Fetch style describes how Hibernate organizes association loading; whether an SQL query actually hits the DB also depends on caches:

- **First-level cache / persistence context:** if an entity identity is already managed, Hibernate reuses the existing instance.
- **Second-level cache:** if enabled, entity/collection state may be retrieved from the cache provider depending on mapping and cache mode.
- **Query cache:** caches query result metadata as configured; this is not equivalent to caching a shared object graph.
- **Database buffer/cache:** the DBMS may serve SQL from internal memory, though the JDBC/network round trip still occurs.

Cache hits can reduce SQL statements, but they do not make fetch timing and fetch plans unimportant. When measuring, use a fresh session and control cache state; do not let the first-level cache skew your numbers.

## 15. Choosing a fetch plan by use case

| Use case | Typically suitable fetch plan | Reason |
| --- | --- | --- |
| Order list showing only ID/status | DTO projection or query root fields | Customer/items not needed |
| Order detail page needing customer and a few items | Fetch join to-one + bounded collection or separate query | Specific graph, avoids loading every collection |
| Customer list then iterating orders for most customers | Batch or subselect collection | Reduces N+1 without joining full collections |
| Large data export in chunks | Suitable DTO/stream, controlled context scope | Avoids holding large entity graphs |
| Updating a single order by ID | Load needed entity, keep other relations lazy | Avoids loading unused data |
| Summary report | Aggregate query / DTO projection | DB computes close to the data |
| Displaying customer name for every order | Fetch join to-one or projection | Avoids sequential `SELECT`s |
| Multiple large collections | Separate queries or batch | Avoids Cartesian product / bag-fetch issues |

One entity mapping can be used by many use cases. Do not choose global `EAGER`/`JOIN` just because one screen needs extensive data. Keep default mappings minimal and use query-specific fetch plans.

## 16. Observing SQL and measuring performance

### 16.1. SQL logging

In Hibernate 6, the `org.hibernate.SQL` logger at `DEBUG` level shows SQL; `org.hibernate.orm.jdbc.bind` at `TRACE` level can show bind parameters when truly needed. Logger names/configuration depend on the logging framework. Do not enable bind tracing broadly in production if parameters contain personal data or secrets.

~~~properties
# Example logger names, configured via Logback/Log4j or framework:
# org.hibernate.SQL = DEBUG
# org.hibernate.orm.jdbc.bind = TRACE
~~~

### 16.2. Measure more than query count

When comparing `SELECT`/`JOIN`/`BATCH`/`SUBSELECT`, record:

- Number of SQL statements per request / unit of work.
- Number of result set rows vs. entities/collections actually needed.
- DB time, JDBC time, and total latency.
- Column count, payload size, and amount of over-fetched data.
- DBMS query plan / indexes.
- Cache hits/misses, fresh session vs. populated session.
- Collection sizes and actual association distribution.

A single query is not always faster than five small queries. A `JOIN` can produce millions of repeated rows; several batched `SELECT`s are sometimes better. Conversely, one small to-one join is usually cheaper than dozens of sequential `SELECT`s.

### 16.3. Hibernate statistics

Statistics can be enabled in appropriate environments:

~~~properties
hibernate.generate_statistics=true
~~~

Statistics help observe query/entity/collection fetches and cache metrics depending on version. They add overhead; do not enable them indiscriminately for all production workloads. Cross-reference SQL logging with DB monitoring for a complete picture.

## 17. Common pitfalls

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `EAGER` yet still many `SELECT`s | `EAGER` requires timing, does not mandate `JOIN` | Fetch join / entity graph or batch |
| `LAZY` yet query already loaded relation | Fetch join, entity graph, or `JOIN` mapping | Inspect fetch plan for that specific load |
| `LazyInitializationException` | Accessing unloaded association after context closes | Load in transaction and return DTO |
| N+1 queries | Many proxies/collections using separate `SELECT`s | To-one fetch join, batch/subselect, projection |
| Many duplicate root rows | Collection join | Reduce joined collections or query separately |
| Pagination loads too much data | Pagination over collection fetch join | Page IDs first then fetch graph |
| `MultipleBagFetchException` | Fetching multiple bags in the same query | Split queries, batch, or projection |
| Batch does not reduce queries | No pending proxies, or unsuitable mapping/cache/batch config | Check SQL and batch settings |
| `SUBSELECT` loads too many collections | Initial owner query set too broad | Batch size or bounded collection query |
| Basic `LAZY` not working | Missing enhancement or unsupported provider | Check enhancer/version |
| Global `EAGER` bloats APIs | Default graph loads unused data | `LAZY` mapping and per-use-case fetch plans |

## 18. Process for choosing a fetching strategy

1. **Identify the data the caller needs.** Which fields, which associations, is the full collection needed?
2. **Choose default timing.** For large/rarely used associations, prefer `LAZY`; use `EAGER` only when data must always be ready and consequences are measured.
3. **Choose style by data shape.** Small to-one relations often suit `JOIN`; large collections may suit `BATCH`/`SUBSELECT` or separate queries.
4. **Place the fetch plan at the query/use case.** Use fetch join or `EntityGraph`, avoiding global mapping changes for a single screen.
5. **Check for N+1 and Cartesian products.** Count SQL statements, inspect result rows and loaded associations.
6. **Check pagination.** Do not fetch join large collections and apply offset/limit without understanding how the provider executes it.
7. **Control caches and persistence context.** Measure under appropriate cache conditions.
8. **Measure on a real DBMS.** Compare latency, I/O, row count, and query plans.
9. **Keep reasonable transaction boundaries.** Load data needed for DTOs within the transaction; do not rely on lazy loading outside the session.
10. **Monitor production.** Slow queries, query counts, batch sizes, memory, and cache metrics change with real data.

## 19. Self-check exercises

1. Does `FetchType.EAGER` force Hibernate to use `JOIN`? If not, what approach might Hibernate use?
2. A `LAZY` association is accessed for the first time. Why is its timing delayed while its style can still be `SELECT`?
3. How can loading 100 orders and accessing each order's customer create N+1? How can you reduce queries while keeping `LAZY`?
4. How does `@BatchSize(size = 16)` differ from `hibernate.jdbc.batch_size=16`?
5. How can fetch joining two large collections cause the result set to inflate?
6. Why is pagination over a collection fetch join more complex than pagination over the root?
7. What scope does `FetchMode.SUBSELECT` group collections by?
8. Does `EntityGraph` dictate a specific SQL `JOIN` or describe the graph to fetch?
9. Why might `@Basic(fetch = FetchType.LAZY)` require bytecode enhancement?
10. When an API only needs customer name and item count, why can a DTO projection be better than hydrating the entire graph?

**Hints:** (1) No, it may use secondary `SELECT`s; (2) access triggers a `SELECT`; (3) one root query plus secondary queries—use a to-one fetch join or batching; (4) fetch batching is a `SELECT` over multiple IDs, while JDBC batching groups DML; (5) the product of the collection sizes; (6) limit slices joined rows rather than roots; (7) the owner set of the previous query; (8) the graph describes the data, and the provider chooses the execution strategy; (9) access to basic fields must be intercepted; (10) it loads only the needed columns.

## 20. References

- [Hibernate ORM 6.6 User Guide – Fetching](https://docs.hibernate.org/orm/6.6/userguide/html_single/Hibernate_User_Guide.html#fetching): fetch timing, fetch styles, batch fetching, subselect, and fetch profiles.
- [Hibernate ORM 6.6 HQL Guide](https://docs.hibernate.org/orm/6.6/querylanguage/html_single/Hibernate_Query_Language.html): join fetch and association querying.
- [Jakarta Persistence Specification](https://jakarta.ee/specifications/persistence/): `FetchType`, `EntityGraph`, fetch/load graph hints, and query semantics.
- [Hibernate ORM Documentation](https://hibernate.org/orm/documentation/): selecting the user guide and migration guide matching your runtime version.

**Key takeaway:** *fetch timing* and *how data is retrieved* are two separate dimensions. `EAGER`/`LAZY` answer when data must be ready; `JOIN`/`SELECT`/`BATCH`/`SUBSELECT` describe how Hibernate retrieves it. Choose timing based on lifecycle and business requirements, choose style based on query shape and relationship size, and verify using SQL, row counts, and query plans.
