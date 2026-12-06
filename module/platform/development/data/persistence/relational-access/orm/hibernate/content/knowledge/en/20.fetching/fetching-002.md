# `LAZY` and `EAGER` Do Not Automatically Determine SQL Query Count in Hibernate

When mapping relationships in Hibernate/JPA, two common options are `FetchType.LAZY` and `FetchType.EAGER`. They are easily misunderstood as two simple promises:

- `LAZY` means Hibernate runs no SQL to fetch the relationship.
- `EAGER` means Hibernate uses a single SQL `JOIN` to fetch the relationship right alongside the root entity.

Both interpretations are inaccurate. `LAZY` and `EAGER` primarily describe **when data must be ready** (*fetch timing*). They do not by themselves decide how many SQL statements Hibernate will execute, whether it uses a `JOIN` or separate `SELECT`s, or whether it batches multiple associations into a single query.

Hibernate also has to consider the running query, fetch plan, association kind, persistence context state, caches, batch fetching, specific mappings, and database capabilities. Consequently, an `EAGER` relationship can be loaded via secondary queries and produce `N+1`; a `LAZY` relationship might emit no SQL if the application never touches it, or emit many SQL queries when iterating over each association.

This lesson distinguishes **fetch timing** from **fetch strategy**, analyzes common execution paths for `EntityManager.find` and JPQL/HQL, explains `N+1` under both modes, and shows how to choose a fetch plan and measure SQL counts in real applications.

## 1. Fetch timing and fetch strategy are two different decisions

Let's split the data-loading question into two parts.

**Fetch timing — when does the data need to be loaded?**

- `EAGER`: association data must be available according to the fetch plan when the entity is retrieved or before the corresponding operation completes.
- `LAZY`: the provider is allowed to defer loading until the application accesses the association; for certain association types, `LAZY` is a hint and the provider may require appropriate supporting mechanisms.

**Fetch strategy — how is the data loaded?**

- `JOIN`: uses a join in the same SQL statement to retrieve data across multiple tables.
- `SELECT`: executes one or more separate `SELECT` statements for the association.
- `BATCH`: groups multiple keys to load into a single query using an `IN`-style predicate.
- `SUBSELECT`: loads collections for a group of owners via a secondary query based on the root query in certain Hibernate-supported scenarios.

`LAZY`/`EAGER` do not map directly 1-to-1 to `JOIN`/`SELECT`.

| Fetch timing | Fetch strategy | Observable behavior |
|---|---|---|
| `EAGER` | `JOIN` | Root and association are fetched via a single SQL join |
| `EAGER` | `SELECT` | Root is fetched first, association is fetched with additional SQL |
| `LAZY` | `SELECT` on access | Initially unloaded; later access triggers SQL |
| `LAZY` | `BATCH` on access | Accessing one association may trigger a query fetching multiple associations of the same type |
| `LAZY` | `SUBSELECT` on collection access | One initialization can load collections for the owner group |

This table shows generalized execution patterns; what Hibernate chooses depends on mapping, query, version, and configuration. The key point is that **fetch timing expresses data availability requirements, while fetch strategy expresses how queries are executed**.

## 2. Example model

Let's use a sales model with customers and purchase orders:

```sql
CREATE TABLE customer (
    id BIGINT PRIMARY KEY,
    full_name VARCHAR(150) NOT NULL
);

CREATE TABLE purchase_order (
    id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    order_code VARCHAR(40) NOT NULL,
    status VARCHAR(30) NOT NULL,
    CONSTRAINT fk_order_customer
        FOREIGN KEY (customer_id) REFERENCES customer(id)
);
```

`Customer` entity:

```java
import jakarta.persistence.*;
import java.util.ArrayList;
import java.util.List;

@Entity
@Table(name = "customer")
public class Customer {

    @Id
    private Long id;

    @Column(name = "full_name", nullable = false)
    private String fullName;

    @OneToMany(
        mappedBy = "customer",
        fetch = FetchType.LAZY
    )
    private List<PurchaseOrder> orders = new ArrayList<>();

    protected Customer() {}

    public Long getId() {
        return id;
    }

    public String getFullName() {
        return fullName;
    }

    public List<PurchaseOrder> getOrders() {
        return orders;
    }
}
```

`PurchaseOrder` entity:

```java
@Entity
@Table(name = "purchase_order")
public class PurchaseOrder {

    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    @Column(name = "order_code", nullable = false)
    private String orderCode;

    @Column(name = "status", nullable = false)
    private String status;

    protected PurchaseOrder() {}

    public Long getId() {
        return id;
    }

    public Customer getCustomer() {
        return customer;
    }

    public String getOrderCode() {
        return orderCode;
    }

    public String getStatus() {
        return status;
    }
}
```

Relationship:

```mermaid
flowchart LR
    C["Customer"] -->|"1 : N"| O["PurchaseOrder"]
    O -->|"N : 1"| C
    O --> FK["purchase_order.customer_id"]
    FK --> PK["customer.id"]
```

In this mapping, `Customer.orders` is a one-to-many collection, while `PurchaseOrder.customer` is a many-to-one reference. The example explicitly declares `LAZY` for both to make observing behavior easier.

JPA default notes:

- `@OneToMany` and `@ManyToMany` default to `LAZY`.
- `@ManyToOne` and `@OneToOne` default to `EAGER`.
- `LAZY` on some to-one associations is a fetch hint; the provider may require proxies or bytecode enhancement to perform lazy loading properly.

Do not let annotation defaults dictate the fetch plan for your entire application. Explicitly declare intent and select the data to load per use case.

## 3. `EAGER` requires data readiness, not necessarily a single SQL statement

Suppose we change `PurchaseOrder`'s association to:

```java
@ManyToOne(fetch = FetchType.EAGER, optional = false)
@JoinColumn(name = "customer_id", nullable = false)
private Customer customer;
```

When retrieving a `PurchaseOrder`, the `customer` association must be loaded per the fetch requirement. However, Hibernate can accomplish this in multiple ways.

### 3.1. Single SQL statement using JOIN

One loading plan may generate SQL similar to:

```sql
SELECT
    o.id,
    o.customer_id,
    o.order_code,
    o.status,
    c.id,
    c.full_name
FROM purchase_order o
JOIN customer c ON c.id = o.customer_id
WHERE o.id = ?;
```

This is the case that easily leads learners to think `EAGER = JOIN`. However, that is only one possible strategy.

### 3.2. Root query plus additional SELECT

Another plan may execute:

```sql
SELECT id, customer_id, order_code, status
FROM purchase_order
WHERE id = ?;

SELECT id, full_name
FROM customer
WHERE id = ?;
```

The data is still loaded as required by `EAGER`, but across two SQL statements. For a single order, the difference may be negligible; for a list of 100 orders referencing 100 different customers, the extra selects can become a problem.

### 3.3. Why doesn't Hibernate always JOIN every EAGER association?

Joins can inflate row counts, multiply data when multiple multi-valued relationships participate, and create large SQL results. In addition, the specific query plan must satisfy query structure, pagination, and mapping constraints.

Hibernate may use select fetching to satisfy an `EAGER` requirement when a query does not specify a fetch join. Therefore, **EAGER is not a guarantee on statement count**.

## 4. `LAZY` does not mean emitting no SQL

With the mapping:

```java
@OneToMany(mappedBy = "customer", fetch = FetchType.LAZY)
private List<PurchaseOrder> orders;
```

Fetching a customer:

```java
Customer customer = entityManager.find(Customer.class, 42L);
System.out.println(customer.getFullName());
```

Hibernate may only need one query:

```sql
SELECT id, full_name
FROM customer
WHERE id = 42;
```

The `orders` collection can remain uninitialized. However, when code accesses it:

```java
for (PurchaseOrder order : customer.getOrders()) {
    System.out.println(order.getOrderCode());
}
```

Hibernate must retrieve the related orders, typically with SQL similar to:

```sql
SELECT id, customer_id, order_code, status
FROM purchase_order
WHERE customer_id = 42;
```

`LAZY` delayed the query rather than eliminating it. If the application accesses the collection on 100 distinct customers, Hibernate may issue 100 additional queries unless batch/subselect fetching is enabled or the data is cached.

### 4.1. Fetching only the root without touching the association

```java
List<Customer> customers = entityManager.createQuery(
    "select c from Customer c order by c.id",
    Customer.class
)
.setMaxResults(50)
.getResultList();

for (Customer customer : customers) {
    System.out.println(customer.getFullName());
}
```

If the query does not request the association and the code only reads `fullName`, the lazy collection may stay unloaded. The SQL count in this simple example is typically one query for customers, plus any auxiliary SQL the mapping/provider might require.

### 4.2. Iterating over the association produces N+1

```java
for (Customer customer : customers) {
    for (PurchaseOrder order : customer.getOrders()) {
        System.out.println(order.getOrderCode());
    }
}
```

If all 50 customers have uninitialized collections and are not batched, the common pattern is:

```text
1 query fetching 50 Customers
50 queries fetching orders for each Customer
--------------------------------------
Potentially 51 SELECT statements
```

This is `N+1`: one query fetching the root set, followed by N queries fetching the association. Lazy loading is not wrong; it is a fetch plan misaligned with how the data is used that creates the overhead.

## 5. `EAGER` can also cause N+1

A more telling example: `@ManyToOne` defaults to `EAGER` in JPA.

```java
@Entity
public class PurchaseOrder {

    @Id
    private Long id;

    @ManyToOne // Defaults to EAGER in JPA.
    @JoinColumn(name = "customer_id")
    private Customer customer;
}
```

The application queries a list of orders using JPQL:

```java
List<PurchaseOrder> orders = entityManager.createQuery(
    "select o from PurchaseOrder o order by o.id",
    PurchaseOrder.class
).getResultList();
```

A JPQL query without `JOIN FETCH` does not mean the provider will always join `customer` in the SQL. Hibernate must fulfill the association's `EAGER` requirement; one execution path can be:

```text
SELECT purchase_order ...             -- 1 statement fetching orders
SELECT customer WHERE id = ?          -- query for 1st customer
SELECT customer WHERE id = ?          -- query for next customer
SELECT customer WHERE id = ?          -- ...
...
```

If the list contains many distinct customers not yet in the persistence context or cache, this can be N+1 even though the association is `EAGER`.

### 5.1. Why does this example matter?

A developer might set `EAGER` intending to "avoid lazy exceptions", only to have list queries issue numerous secondary SQL queries. If 200 orders reference 200 customers, query counts can spike dramatically.

If an endpoint truly needs the customer, express that need in the query's fetch plan, such as `JOIN FETCH` or an entity graph. If the endpoint does not need the customer, consider leaving the mapping `LAZY` and not accessing the association.

**`EAGER` ensures the data must be fetched; it does not ensure Hibernate fetches it in the most efficient way for every query.**

## 6. `EntityManager.find` and JPQL/HQL can produce different fetch plans

With the exact same entity mapping, two access paths can yield different SQL.

### 6.1. Finding a single entity by ID

```java
PurchaseOrder order = entityManager.find(
    PurchaseOrder.class,
    9001L
);
```

This is an operation to find an entity by identifier. The provider can build a plan to fetch `EAGER` associations during the find operation, such as a join or additional selects depending on the mapping.

### 6.2. Querying a list with JPQL

```java
List<PurchaseOrder> orders = entityManager.createQuery(
    "select o from PurchaseOrder o",
    PurchaseOrder.class
).getResultList();
```

A JPQL query has its own query plan. Hibernate does not necessarily turn every `EAGER` association into a join in the root SQL statement. It may run the root query and then select each required `EAGER` association.

### 6.3. Adding fetch join when the endpoint needs the association

```java
List<PurchaseOrder> orders = entityManager.createQuery(
    "select o from PurchaseOrder o " +
    "join fetch o.customer",
    PurchaseOrder.class
).getResultList();
```

`JOIN FETCH` requests loading `customer` in the same query. Illustrative SQL:

```sql
SELECT o.id, o.customer_id, o.order_code, o.status,
       c.id, c.full_name
FROM purchase_order o
JOIN customer c ON c.id = o.customer_id;
```

For to-one associations, a join fetch is usually appropriate when the endpoint needs that data. Even so, the SQL count can still be affected by other associations, caching, secondary tables, or auxiliary queries outside the example.

## 7. `JOIN FETCH` does not always lower total cost

Joins reduce round-trips, but they can increase row counts and data transfer volume.

Suppose a customer has 20 orders. The query:

```java
Customer customer = entityManager.createQuery(
    "select c from Customer c " +
    "left join fetch c.orders " +
    "where c.id = :id",
    Customer.class
)
.setParameter("id", 42L)
.getSingleResult();
```

can return 20 SQL rows with the customer columns repeated alongside each order. Hibernate merges them into one customer and its `orders` collection in the persistence context.

For a single root and a small collection, this can be efficient. With multiple collections, row counts can multiply:

```text
1 Customer
  20 Orders
  5 Addresses

JOIN both collections:
  20 × 5 = 100 result rows for one Customer
```

A single query does not equate to less data or less work. Consider statement count, returned row count, payload size, CPU, and memory.

### 7.1. Be careful when fetching multiple collections

Simultaneously fetching multiple collections can create a Cartesian product. With bag mappings, Hibernate may also throw `MultipleBagFetchException` in certain cases when fetching multiple bags at once.

Switching `List` to `Set` just to dodge the exception does not solve the multiplied SQL rows. Choose collection types according to domain semantics; design fetch plans to load needed branches in a controlled way.

## 8. Hibernate's `@Fetch(FetchMode.JOIN)`, `SELECT`, and `SUBSELECT`

Beyond JPA's `FetchType`, Hibernate provides `@Fetch` to control the fetch strategy in certain mappings.

```java
import org.hibernate.annotations.Fetch;
import org.hibernate.annotations.FetchMode;
```

### 8.1. `FetchMode.JOIN`

```java
@ManyToOne(fetch = FetchType.EAGER)
@Fetch(FetchMode.JOIN)
@JoinColumn(name = "customer_id")
private Customer customer;
```

`JOIN` asks Hibernate to use join fetching for the association in applicable plans. This is a Hibernate-specific configuration; it is not a standard JPA annotation.

With join fetching, data can be retrieved alongside the root SQL, though query-specific fetch plans still need review. In particular, do not assume every query, pagination call, or graph will produce a single simple SQL statement.

### 8.2. `FetchMode.SELECT`

```java
@OneToMany(mappedBy = "customer", fetch = FetchType.LAZY)
@Fetch(FetchMode.SELECT)
private List<PurchaseOrder> orders;
```

`SELECT` uses a separate select to load the association when the fetch plan requires it or when a lazy association is accessed. If many owners are iterated sequentially without batching, it can cause N+1.

This is a common strategy for lazy collections.

### 8.3. `FetchMode.SUBSELECT`

```java
@OneToMany(mappedBy = "customer", fetch = FetchType.LAZY)
@Fetch(FetchMode.SUBSELECT)
private List<PurchaseOrder> orders;
```

In certain situations, when one owner's collection is initialized, Hibernate can use a secondary query to load collections for the group of owners loaded by the associated root query.

Conceptual SQL:

```sql
SELECT o.*
FROM purchase_order o
WHERE o.customer_id IN (
    SELECT c.id
    FROM customer c
    WHERE /* root query condition */
);
```

Actual SQL shape and applicability depend on the Hibernate version and original query. Subselect fetching can reduce N+1, but it can also load collections for more owners than the code actually needs. It does not limit the number of elements within each collection.

### 8.4. Comparison table

| Hibernate fetch strategy | How it loads | Points to watch |
|---|---|---|
| `JOIN` | Joins in the root SQL | Can multiply rows when fetching collections |
| `SELECT` | Separate select for the association | Risk of N+1 |
| `SUBSELECT` | One secondary query for a group of collections | Can load collections for many owners in the group |
| Batch fetching | Groups multiple keys into `IN` | Reduces round-trips but still loads contents of initialized collections |

Do not merge `FetchType` and `FetchMode` into a single mental enum. They address two different aspects of a fetch plan.

## 9. Batch fetching: reducing query count when `LAZY` is accessed

Hibernate can group the initialization of lazy associations across multiple owners.

Global configuration:

```properties
hibernate.default_batch_fetch_size=16
```

Or on an association:

```java
import org.hibernate.annotations.BatchSize;

@OneToMany(mappedBy = "customer", fetch = FetchType.LAZY)
@BatchSize(size = 16)
private List<PurchaseOrder> orders = new ArrayList<>();
```

When the application accesses one customer's collection, Hibernate can fetch the collection for a batch of customer IDs:

```sql
SELECT id, customer_id, order_code, status
FROM purchase_order
WHERE customer_id IN (?, ?, ?, ...);
```

If 50 customers need collection initialization, a batch size of 16 can reduce load trips significantly compared to 50 individual queries; the exact query count depends on the number of associations to load, caches, actual ID counts, and how Hibernate splits batches.

### 9.1. Batch fetching does not limit element count

Suppose 16 customers have a combined total of 30,000 orders. Batch fetching can still load all 30,000 orders when all collections are initialized. It reduces round-trips, not data requirements.

If you only need the 10 most recent orders per customer, design an appropriate child query/projection instead of loading entire collections and slicing in Java.

### 9.2. Batch fetching vs. JDBC batching

Two frequently confused concepts:

- **Batch fetching**: groups multiple association reads into one query containing multiple IDs.
- **JDBC statement batching**: groups similar write statements like `INSERT`/`UPDATE` to send in batches.

`hibernate.default_batch_fetch_size` relates to reading associations; `hibernate.jdbc.batch_size` relates to batching write statements. Configuring one does not enable the other.

## 10. `@EntityGraph`: declaring a fetch plan per use case

JPA `EntityGraph` lets you request specific associations to be loaded in a particular operation without changing the default mapping to `EAGER`.

Example needing an order with its customer:

```java
EntityGraph<PurchaseOrder> graph =
    entityManager.createEntityGraph(PurchaseOrder.class);

graph.addAttributeNodes("customer");

PurchaseOrder order = entityManager.find(
    PurchaseOrder.class,
    9001L,
    java.util.Map.of("jakarta.persistence.fetchgraph", graph)
);
```

Or in Spring Data JPA:

```java
public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, Long> {

    @EntityGraph(attributePaths = "customer")
    Optional<PurchaseOrder> findWithCustomerById(Long id);
}
```

An entity graph describes the associations to fetch; the provider decides the specific SQL strategy. A graph may be executed using joins, selects, or another plan. Thus, **`EntityGraph` does not guarantee a fixed SQL count either**.

### 10.1. `fetchgraph` and `loadgraph`

Two common JPA hints:

- `jakarta.persistence.fetchgraph`: attributes in the graph are requested to be fetched; attributes not in the graph are treated as lazy for the purposes of the fetch graph.
- `jakarta.persistence.loadgraph`: attributes in the graph are requested to be fetched, while keeping the mapping's default fetch rules for remaining attributes.

Providers may fetch additional data per specification and implementation. Regardless of the graph type used, you still need to inspect the generated SQL and actual data.

### 10.2. EntityGraph can include collections

```java
EntityGraph<Customer> graph =
    entityManager.createEntityGraph(Customer.class);

graph.addAttributeNodes("orders");
```

This requests loading the `orders` collection for that use case. If a query paginates on `Customer` and the graph contains a collection, there is still a risk of the collection join breaking root limits or forcing Hibernate to paginate in memory depending on query/provider.

`EntityGraph` is a way to define fetch requirements; it does not automatically turn a large collection into paginated data.

## 11. Query projections can eliminate the need to load associations

A screen that only needs the customer's name and order count does not need a full entity graph.

DTO:

```java
public record CustomerOrderCount(
    Long customerId,
    String fullName,
    long orderCount
) {}
```

JPQL:

```java
List<CustomerOrderCount> rows = entityManager.createQuery(
    "select new com.example.CustomerOrderCount(" +
    " c.id, c.fullName, count(o.id)) " +
    "from Customer c " +
    "left join c.orders o " +
    "group by c.id, c.fullName " +
    "order by c.id",
    CustomerOrderCount.class
).getResultList();
```

The aggregate query can return results directly without initializing `Customer.orders` as a persistent collection. It may use just a single SQL join/group by, depending on how the provider translates JPQL.

If you need a count, use `COUNT`. If you need an existence check, use `EXISTS` or a query limited to one result. If you need a few columns, use a DTO projection. Do not load full entities and collections just to obtain an aggregate value.

## 12. `find`, entity queries, and scalar queries: same data, different outcomes

Distinguish three operations:

**Finding an entity:**

```java
PurchaseOrder order = entityManager.find(
    PurchaseOrder.class, 9001L);
```

Hibernate returns a managed entity by identifier; the fetch plan handles `EAGER`/`LAZY` associations per mapping.

**Entity query:**

```java
List<PurchaseOrder> orders = entityManager.createQuery(
    "select o from PurchaseOrder o",
    PurchaseOrder.class
).getResultList();
```

A JPQL query has its own query plan. Hibernate may need additional queries to satisfy `EAGER` associations that are not fetch-joined.

**Scalar query:**

```java
List<String> codes = entityManager.createQuery(
    "select o.orderCode from PurchaseOrder o",
    String.class
).getResultList();
```

A scalar query only needs the selected values, so it does not require materializing the entire `PurchaseOrder` entity graph and its associations.

Therefore, SQL count depends not only on annotations. It also depends on **the kind of result the query requests**.

## 13. Persistence context and caches affect observed SQL counts

SQL count in an example is not fixed if application state changes.

### 13.1. First-level cache

Within the same persistence context:

```java
Customer first = entityManager.find(Customer.class, 42L);
Customer second = entityManager.find(Customer.class, 42L);
```

The second lookup typically returns the existing managed instance without running `SELECT` again. If the customer was loaded earlier via an association, a subsequent `find` may also reuse the existing instance.

Hence, the exact same query can emit SQL in a fresh context while emitting no SQL in a context that already holds the entity.

### 13.2. Second-level cache

If the second-level cache is enabled and entities/collections are cached per configuration, Hibernate can retrieve some state from the cache instead of the database. This can lower SQL counts on subsequent runs.

Caching is not a fetch strategy guarantee; it is an optimization layer with its own invalidation and consistency policies.

### 13.3. Query cache

The query cache can cache eligible query results, typically involving lists of identifiers/values and requiring cache region configuration. It does not guarantee that all entities and associations are already in memory; materializing entities may still involve first-level/second-level caches or other queries.

### 13.4. Benchmark results must specify the caching context

When comparing SQL counts, clearly state:

- Is the persistence context fresh or previously used?
- Is the second-level cache enabled?
- Is the query cache enabled?
- Is this a cold run or a warm run?
- Were any associations already initialized?

Without fixing these conditions, comparing two runs can lead to wrong conclusions.

## 14. Pagination and collection fetch joins

A common mistake is combining root pagination with a collection fetch join:

```java
List<Customer> page = entityManager.createQuery(
    "select distinct c from Customer c " +
    "left join fetch c.orders " +
    "order by c.id",
    Customer.class
)
.setFirstResult(0)
.setMaxResults(20)
.getResultList();
```

One customer can produce multiple SQL rows due to joining orders. A limit of 20 SQL rows does not correspond to 20 customers. Hibernate may have to load the wide join result and paginate in memory, or emit a warning/error depending on configuration.

A more controllable approach:

1. Query a page of IDs or root entities first, without fetching collections.
2. Fetch collections for that exact group of roots if collection sizes are reasonably bounded.
3. If collections are large, query children separately and paginate the children.
4. If the UI only needs counts or a few fields, use a projection.

Example fetching a page of IDs:

```java
List<Long> customerIds = entityManager.createQuery(
    "select c.id from Customer c order by c.id",
    Long.class
)
.setFirstResult(0)
.setMaxResults(20)
.getResultList();
```

Then fetch customers and associations for that group of IDs:

```java
List<Customer> customers = customerIds.isEmpty()
    ? List.of()
    : entityManager.createQuery(
        "select distinct c from Customer c " +
        "left join fetch c.orders " +
        "where c.id in :ids",
        Customer.class
    )
    .setParameter("ids", customerIds)
    .getResultList();
```

`IN` does not guarantee preserving the initial ID order; if the UI requires exact page order, re-sort in the application layer by the ID list or use a query with appropriate ordering.

## 15. Nested associations can create multi-level N+1

Example graph:

```text
Customer
  └── orders
       └── lines
            └── product
                 └── category
```

If the application traverses all of them:

```java
for (Customer customer : customers) {
    for (PurchaseOrder order : customer.getOrders()) {
        for (OrderLine line : order.getLines()) {
            System.out.println(line.getProduct().getCategory().getName());
        }
    }
}
```

Queries can fire at multiple levels:

- Fetch customers.
- Fetch orders for each customer.
- Fetch lines for each order.
- Fetch product for each line.
- Fetch category for each product.

First-level cache and batch fetching can reduce query counts if many lines share products/categories, but you should not assume it automatically optimizes every graph.

Determine how deep the screen needs data. If it only needs order and product name, a DTO query joining the needed tables can be used instead of loading the full entity graph.

## 16. JPA's EAGER default for to-one is a common source of N+1

JPA defaults:

```java
@ManyToOne
private Customer customer; // EAGER by default

@OneToOne
private Address address;   // EAGER by default
```

For to-one associations in large applications, declaring `LAZY` explicitly often makes fetch plans more flexible:

```java
@ManyToOne(fetch = FetchType.LAZY)
private Customer customer;

@OneToOne(fetch = FetchType.LAZY)
private Address address;
```

Then any query that needs the association uses a fetch join or entity graph.

Note that `LAZY` to-one requires appropriate proxy/bytecode enhancement mechanisms; exact behavior depends on Hibernate version, final classes/methods, access strategy, and enhancement configuration. Do not assume every configuration defers loading identically.

## 17. EAGER on collections can make every use case load too much

Although `@OneToMany` defaults to `LAZY`, an application might change it to:

```java
@OneToMany(mappedBy = "customer", fetch = FetchType.EAGER)
private List<PurchaseOrder> orders;
```

Then every operation loading a `Customer` must satisfy the requirement to load `orders`, even a screen that only needs customer names.

A customer list query can trigger multiple secondary queries or large join results. One customer could have thousands of orders; marking it `EAGER` forces every use case to bear this potential cost.

For collections with unbounded or growing cardinality, keeping `LAZY` is generally safer, querying the right subset per use case.

## 18. Fetch plans should align with use cases

There is no single optimal fetch plan for all endpoints.

| Use case | Data needed | Usually suitable query approach |
|---|---|---|
| Customer list | ID, name | Root query or DTO |
| Customer list with order counts | Name, count | Projection + aggregate |
| Customer detail with recent orders | Customer + subset of orders | Separate customer query and limited order query |
| Order list with customer names | Order + to-one customer | DTO join or to-one fetch join |
| Single order detail with all small lines | One order + naturally bounded collection | Intentional fetch join / entity graph |
| First page of a large collection | Subset of child elements | Separate child query with pagination |
| Check whether orders exist | Boolean | `EXISTS` or query with limit 1 |
| Summary report | Count/sum/group | Aggregate projection |

A useful question before choosing an annotation: **what data does this use case actually need, and does it need fully managed entities or just values for display?**

## 19. Measure SQL count instead of guessing from LAZY/EAGER

Actual SQL counts should be measured against the Hibernate version and DBMS your application uses.

### 19.1. Hibernate Statistics

Statistics can be enabled:

```properties
hibernate.generate_statistics=true
```

Obtain statistics from `SessionFactory`:

```java
import org.hibernate.SessionFactory;
import org.hibernate.stat.Statistics;

SessionFactory sessionFactory =
    entityManagerFactory.unwrap(SessionFactory.class);

Statistics statistics = sessionFactory.getStatistics();
statistics.clear();

// Execute the use case to measure.

long statements = statistics.getPrepareStatementCount();
long entityFetches = statistics.getEntityFetchCount();
long collectionFetches = statistics.getCollectionFetchCount();

System.out.println("Statements: " + statements);
System.out.println("Entity fetches: " + entityFetches);
System.out.println("Collection fetches: " + collectionFetches);
```

Metric names and APIs may differ across Hibernate major versions. Statistics are `SessionFactory`-scoped and can be skewed by concurrent requests; isolate the measurement environment or use per-request tracking tools.

### 19.2. SQL logging

SQL logging can be enabled in dev/test environments to inspect statements:

```properties
hibernate.show_sql=true
hibernate.format_sql=true
```

In Spring Boot, configuration typically lives under the `spring.jpa.properties.hibernate.*` namespace or corresponding logging categories.

SQL logging helps clearly spot:

- How many `SELECT`s run.
- Whether associations are joined or selected separately.
- Whether repeated queries share the same owner ID predicate.
- Whether `IN` batching occurs.
- Whether extra SQL runs due to `EAGER` associations.

Do not log sensitive parameters indiscriminately in production. Logging has overhead and can record personal data or secrets.

### 19.3. StatementInspector or datasource proxy

Hibernate's `StatementInspector` can observe SQL before execution:

```java
import org.hibernate.resource.jdbc.spi.StatementInspector;

public class SqlInspector implements StatementInspector {

    @Override
    public String inspect(String sql) {
        System.out.println("SQL: " + sql);
        return sql;
    }
}
```

This is a minimal example. In real applications, use structured metrics and per-request correlation IDs rather than printing every SQL statement to stdout.

Datasource proxy / APM tools can also count statements and timings per request, which is helpful for spotting N+1 in production.

### 19.4. Counting queries in tests

An integration test can reset statistics before a use case, run the exact transaction, and check statement counts against test expectations. However, avoid brittle assertions on exact SQL counts if a Hibernate or DBMS upgrade can legitimately change the query plan. Assert architectural goals instead, such as "does not emit one query per customer" or "collection is not initialized in the summary endpoint".

## 20. Other factors that change SQL count

Beyond fetch timing and fetch strategy, SQL statement counts can be affected by:

- **First-level cache:** an already-managed entity may not need a new `SELECT`.
- **Second-level cache:** entity/collection state may come from cache.
- **Query cache:** query results may be reused when configured appropriately.
- **Batch fetching:** multiple association keys are grouped into a single query.
- **Subselect fetching:** collections for a group of owners can be loaded together.
- **Fetch join / entity graph:** a specific query requests loading associations.
- **Generated identifiers:** some ID generation strategies may emit SQL early.
- **Auto-flush:** pending changes may be flushed before a query depending on flush mode.
- **Secondary tables / inheritance:** a single entity may require reading multiple tables.
- **Lazy basic attributes / LOBs:** bytecode enhancement and mappings can create separate reads.
- **Database dialect and provider version:** exact SQL may differ.

Thus, you cannot deduce a fixed statement count solely from a `fetch` annotation.

## 21. Common misconceptions

### 21.1. "EAGER always uses JOIN"

False. `EAGER` requires the association to be ready; Hibernate may use additional selects, especially with entity queries lacking a fetch join.

### 21.2. "LAZY means no SQL"

False. When the application accesses a lazy proxy or collection, Hibernate may issue SQL. Accessing many owners sequentially can create N+1.

### 21.3. "Just change LAZY to EAGER to fix LazyInitializationException"

This can cause every query to load extra data and create N+1. Determine which associations each endpoint needs and fetch intentionally within a transaction.

### 21.4. "One SQL query is always faster than multiple queries"

Not true. Joining multiple collections can create huge result sets and repeat root data. Compare total cost, not just statement count.

### 21.5. "Batch size limits the number of elements in a collection"

No. Batch size groups owners/associations to initialize; it does not cap the number of children in a collection.

### 21.6. "EntityGraph always generates a single JOIN"

No. `EntityGraph` describes fetch requirements; the provider chooses the strategy. You must inspect actual SQL.

### 21.7. "JDBC batch size solves N+1 SELECTs"

No. JDBC batching optimizes write statements; batch fetching optimizes reading associations.

### 21.8. "A JPQL query always produces the same SQL as find"

No. `find` and JPQL have different query plans; eager associations may be handled differently.

### 21.9. "Using stream limit is database pagination"

No. Streaming over a persistent collection can initialize the entire collection before limiting in Java.

### 21.10. "One run's SQL count represents all runs"

No. Context, cache, fixture data, and collection state affect results. Measure cold and warm scenarios separately.

## 22. Practice exercise: comparing three fetch plans

Suppose the database has:

- 50 customers.
- Each customer has 10 orders on average.
- Second-level cache is disabled.
- Fresh persistence context at the start of each scenario.
- No collections initialized yet.

### Scenario A — LAZY, reading only customer names

```java
List<Customer> customers = entityManager.createQuery(
    "select c from Customer c order by c.id",
    Customer.class
).setMaxResults(50).getResultList();

for (Customer c : customers) {
    System.out.println(c.getFullName());
}
```

Expected: one root query; the `orders` collection does not need to be loaded.

### Scenario B — LAZY, iterating orders per customer

```java
for (Customer c : customers) {
    for (PurchaseOrder o : c.getOrders()) {
        System.out.println(o.getOrderCode());
    }
}
```

Expected without batch/subselect: one root query and potentially 50 collection queries. This is N+1.

### Scenario C — Fetch join

```java
List<Customer> customers = entityManager.createQuery(
    "select distinct c from Customer c " +
    "left join fetch c.orders " +
    "order by c.id",
    Customer.class
).getResultList();
```

Expected: one join query in this simple example, yet SQL returns around 500 combined order/customer rows with repeated customer columns. There is no pagination in this example; if root pagination is added, it must be re-evaluated.

### Questions

1. Why can Scenario A take only one query even though the entity has a collection?
2. Why does Scenario B cause N+1?
3. Scenario C has fewer SQL statements, so why must we still measure row count and result size?
4. If each customer had 100,000 orders, would fetch join still make sense?
5. If only the order count is needed, what query should be used?
6. If query C added `setMaxResults(20)`, what risk appears?

**Suggested answers:**

1. Because the `LAZY` collection was never accessed.
2. Each customer's collection initialization can trigger a separate `SELECT`.
3. Joins repeat root information and can produce large results; one query is not necessarily lighter on resources.
4. Usually not. Query a subset or aggregate as needed.
5. Use `COUNT` / projection.
6. Paginating over a collection fetch join may fail to limit roots accurately and be processed in memory or trigger a warning/error depending on Hibernate configuration.

## 23. Practice exercise: EAGER to-one in JPQL

Entity `PurchaseOrder` has:

```java
@ManyToOne(fetch = FetchType.EAGER)
private Customer customer;
```

The repository runs:

```java
List<PurchaseOrder> orders = entityManager.createQuery(
    "select o from PurchaseOrder o where o.status = :status",
    PurchaseOrder.class
)
.setParameter("status", "PAID")
.getResultList();
```

### Tasks

1. Name two strategies that can be used to satisfy `EAGER`.
2. Explain why one root query plus multiple customer selects can occur.
3. Fix the query to load the customer within the same fetch plan.
4. If the endpoint does not need the customer, what mapping change avoids extra loading?
5. State why SQL should be measured rather than just reading annotations.

### Reference answer

Join fetching or select fetching can be used. With select fetching, Hibernate retrieves the list of orders and then queries customers by the required foreign keys; with many distinct customers and no batching/caching, this can become N+1.

If the endpoint needs the customer:

```java
List<PurchaseOrder> orders = entityManager.createQuery(
    "select o from PurchaseOrder o " +
    "join fetch o.customer " +
    "where o.status = :status",
    PurchaseOrder.class
)
.setParameter("status", "PAID")
.getResultList();
```

If the endpoint does not need the customer, you can explicitly map `fetch = FetchType.LAZY` and avoid accessing the association. However, `LAZY` to-one requires the provider to support appropriate proxying/enhancement.

## 24. Project application principles

- **Treat `LAZY`/`EAGER` as fetch timing**, not a SQL count guarantee.
- **Distinguish fetch timing from fetch strategy**: `JOIN`, `SELECT`, `BATCH`, and `SUBSELECT` are distinct execution mechanisms.
- **Prefer `LAZY` for large collections**, then choose a fetch plan per use case.
- **Watch out for JPA's default `EAGER` on to-one**; entity queries can issue secondary selects and create N+1.
- **Use fetch joins or `EntityGraph` when a query truly needs an association**, while controlling collection fetches and pagination.
- **Use batch fetching when accessing collections across multiple owners**, understanding that it does not limit child counts.
- **Use DTOs/projections/`COUNT`/`EXISTS`** when a full entity graph is unnecessary.
- **Do not fetch multiple large collections at once** without evaluating Cartesian products and bag limits.
- **Measure statement counts, row counts, and timings** against the real DBMS and Hibernate version.
- **Fix cache and persistence context state when benchmarking**, so measurements remain comparable.
- **Inspect SQL for `find`, JPQL, native queries, and specific queries**, since the same mapping can yield different fetch plans.

What matters is not making every relationship `LAZY` or `EAGER`. Start from the data the use case needs, then choose the appropriate fetch plan and query. Hibernate can load associations in multiple ways; only by observing SQL and real data volumes can you tell whether the plan fits your application.
