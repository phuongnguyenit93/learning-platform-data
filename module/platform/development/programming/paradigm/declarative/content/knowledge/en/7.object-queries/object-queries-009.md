# The N+1 Problem and the Gap Between Object Intent and SQL Execution

## Objectives

After this lesson, you will be able to:

- Explain how object-oriented queries express requirements over entities and relationships between entities.
- Distinguish navigating an object graph in source code from the actual SQL statements sent to the database.
- Recognize the N+1 problem arising from lazy loading and repeated relationship accesses.
- Choose an appropriate data-loading approach: lazy loading, fetch join, entity graph, batch fetching, or DTO projection.
- Identify risks when loading multiple collections, paginating, serializing object graphs, and accessing data outside transactions.
- Measure SQL query counts, inspect execution plans, and write tests to ensure queries are both accurate and efficient.

## 1. What Does an Object Query Describe?

In object-oriented applications, data is often represented as objects with state and relationships. For example, a store has these classes:

```java
class Customer {
    Long id;
    String name;
    List<Order> orders;
}

class Order {
    Long id;
    Instant createdAt;
    Customer customer;
    List<OrderItem> items;
}

class OrderItem {
    Long id;
    Product product;
    int quantity;
}

class Product {
    Long id;
    String name;
    BigDecimal price;
}
```

Application code can express intent by working directly with objects:

```java
Customer customer = customerRepository.findById(customerId)
    .orElseThrow();

for (Order order : customer.getOrders()) {
    System.out.println(order.getCreatedAt());
}
```

The author is requesting a `Customer` and its related `Order`s. In the object model, `customer.getOrders()` looks like reading an ordinary property or calling a plain method.

However, if those objects are mapped to a relational database via an ORM (*Object-Relational Mapping*), reading an attribute can trigger SQL queries. A lazy relationship may not have been loaded when `Customer` was fetched. When code invokes `getOrders()`, the ORM may send additional SQL to load the related rows.

Therefore, two layers must be distinguished:

- **Object-level intent**: retrieve a customer and navigate to orders, products, or other relationships.
- **Data-level execution**: the ORM builds SQL statements, sends them to the DBMS, receives rows, maps them to entities, and manages state in the persistence context.

One object-oriented query does not necessarily correspond to a single SQL statement. The ORM may emit one query, many queries, defer querying until an attribute is accessed, or transform the request into a different retrieval plan.

## 2. Object Graphs and Database Relationships

An object graph is a network of objects referencing one another. Example:

```text
Customer
   |
   +-- orders
          |
          +-- Order
          |     |
          |     +-- items
          |            |
          |            +-- OrderItem
          |                    |
          |                    +-- product
          |
          +-- Order
                |
                +-- items
```

In a relational database, these relationships are usually stored using primary keys and foreign keys:

```text
customers
---------
id (PK)
name

orders
------
id (PK)
customer_id (FK -> customers.id)
created_at

order_items
-----------
id (PK)
order_id (FK -> orders.id)
product_id (FK -> products.id)
quantity

products
--------
id (PK)
name
price
```

The ORM bridges both representations using mapping metadata:

- An entity typically maps to a table or data source.
- Simple attributes map to columns.
- One-to-many relationships are typically represented by a foreign key on the many side.
- Many-to-many relationships are typically represented via a join table.
- The persistence context tracks loaded entities and their state within a unit of work.

The object graph can expand incrementally at runtime. Yet the DBMS understands only SQL statements and relational data. The ORM must decide when to load relationships, how to load them, and how to preserve entity consistency.

This is the root of a critical distinction: **source code can look like it is reading data in memory while actually performing I/O against the database**.

## 3. Lazy Loading and Eager Loading

ORMs typically offer strategies for loading relationships. Two common concepts are lazy loading and eager loading.

### 3.1. Lazy Loading

Lazy loading defers loading a relationship until the application actually accesses that relationship.

Example with JPA:

```java
@Entity
class Customer {
    @Id
    private Long id;

    private String name;

    @OneToMany(mappedBy = "customer", fetch = FetchType.LAZY)
    private List<Order> orders;
}
```

When running:

```java
Customer customer = entityManager.find(Customer.class, 42L);
```

the ORM may fetch only the row in the `customers` table. The `orders` collection is not yet loaded. Upon calling:

```java
customer.getOrders().size();
```

the ORM may issue additional SQL to fetch that customer's orders.

Advantages of lazy loading:

- Avoids loading every relationship when the application does not use them.
- Reduces data read in flows that need only the root entity.
- Limits constructing unnecessarily large object graphs.
- Allows the application to access relationships on demand.

Risks:

- A single attribute access can emit hidden SQL.
- Looping over multiple entities can generate many queries.
- Accessing lazy associations outside an active persistence context can fail, depending on ORM and configuration.
- Serializing entities or invoking getters in templates can trigger unexpected queries.

Lazy loading is a deferral strategy, not a guarantee that data will never be loaded.

### 3.2. Eager Loading

Eager loading requires the relationship to be loaded upfront per the mapping contract or query plan.

In JPA:

```java
@ManyToOne(fetch = FetchType.EAGER)
private Customer customer;
```

`EAGER` states that the relationship must be loaded when the entity is loaded under JPA semantics. However, this **does not guarantee the ORM will use a single SQL JOIN statement**. Depending on the query, provider, and plan, the ORM may use a join or issue secondary `SELECT` statements.

Setting `EAGER` on too many relationships can cause simple queries to pull in huge amounts of data. It can increase rows read, objects instantiated, and the risk of row multiplication from joining multiple associations.

Therefore, do not assume:

- `LAZY` = always just one SQL query when untouched.
- `EAGER` = always one SQL query with a `JOIN`.

Fetch mode describes the loading requirement at the ORM level; physical execution depends on the provider and specific query.

### 3.3. Choosing a Strategy per Use Case

One entity can serve multiple business flows:

- A list screen needs only customer names.
- A detail screen needs the customer and recent orders.
- A report needs total spend per customer.
- An export API needs selected fields from customers and orders.

A single fixed fetch strategy across all flows rarely fits. Determine what data each use case needs, then apply an appropriate query or fetch plan.

## 4. What Is the N+1 Problem?

The *N+1 query problem* occurs when an application runs one query to fetch N root entities, and then issues an additional query for each entity when accessing a lazy relationship.

For example, fetching a list of 100 customers:

```java
List<Customer> customers = entityManager.createQuery(
    "select c from Customer c",
    Customer.class
).getResultList();

for (Customer customer : customers) {
    System.out.println(customer.getOrders().size());
}
```

One possible execution sequence is:

1. One SQL query fetches 100 customers.
2. Each call to `getOrders()` causes the ORM to send one SQL query fetching that customer's orders.

In total:

```text
1 query fetching Customer
+
N queries fetching Orders for each Customer
=
N + 1 queries
```

With N = 100, there can be 101 SQL statements. With N = 1,000, the count can reach 1,001.

### 4.1. SQL Illustration

First query:

```sql
SELECT c.id, c.name
FROM customers AS c;
```

Then the ORM repeatedly issues:

```sql
SELECT o.id, o.customer_id, o.created_at
FROM orders AS o
WHERE o.customer_id = ?;
```

The second SQL statement may be sent once per customer. Parameter values change while the query shape stays identical.

### 4.2. Why Is N+1 Dangerous?

An individual query might run very fast, yet hundreds of round trips to the DBMS add up to substantial total latency.

Costs can include:

- Network and communication latency between application and DBMS.
- Parsing, binding, and execution overhead per SQL statement.
- Connection acquisition and synchronization costs.
- Overhead of mapping rows to entities.
- Persistence context and cache management overhead.
- Increased database load under concurrent requests.

If each round trip takes a few milliseconds, hundreds of sequential queries can visibly slow a request even when total row counts are small.

N+1 is especially prone to appearing in entity-list APIs, admin pages, reports, and serializers traversing relationships.

### 4.3. N+1 Can Nest Across Multiple Levels

For example, fetching customers, orders, and each order item:

```java
for (Customer customer : customers) {
    for (Order order : customer.getOrders()) {
        for (OrderItem item : order.getItems()) {
            System.out.println(item.getProduct().getName());
        }
    }
}
```

If every level is lazy and unloaded, query counts can scale with the number of customers, orders, and line items. It is no longer simply N+1 on a single relationship.

Measure the entire object-graph traversal flow, because optimizing only `Customer → Order` can still leave N+1 on `Order → Items` or `Item → Product`.

## 5. Object Intent Differs from SQL Execution Count

An object expression typically states *which data is needed*. The ORM must translate that intent into relational access operations.

Example:

```java
List<Customer> customers = customerRepository.findAll();

customers.forEach(customer ->
    customer.getOrders().forEach(this::renderOrder)
);
```

At the object level, the program iterates over customers and their orders. Actual SQL, however, may look like:

```text
SELECT customers ...
SELECT orders WHERE customer_id = ?
SELECT orders WHERE customer_id = ?
SELECT orders WHERE customer_id = ?
...
```

An alternative approach requests preloading the relationship:

```java
List<Customer> customers = entityManager.createQuery(
    "select distinct c from Customer c left join fetch c.orders",
    Customer.class
).getResultList();
```

SQL may translate into a single `JOIN`:

```sql
SELECT c.id, c.name, o.id, o.customer_id, o.created_at
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.id;
```

Round trips drop from N+1 down to one statement. Yet that `JOIN` statement can return multiple rows for the same customer. The ORM must fold those rows back into the object graph.

Consequently, queries cannot be evaluated purely by SQL statement count. Also consider:

- Number of round trips.
- Total rows returned by the DBMS.
- Duplicated data across `JOIN` rows.
- Number of instantiated entities and collections.
- Memory and hydration time.
- Execution plan complexity.

An overly broad `JOIN` query can cut round trips while returning massive amounts of data. The goal is an appropriate fetch plan, not forcing every relationship into a single SQL statement.

## 6. Approaches to Handling N+1

No single solution fits every scenario. Choose based on data shape, screen requirements, and ORM constraints.

### 6.1. Fetch Join

With JPA/JPQL, `JOIN FETCH` loads relationships alongside the root entity:

```java
List<Customer> customers = entityManager.createQuery(
    "select distinct c " +
    "from Customer c " +
    "left join fetch c.orders",
    Customer.class
).getResultList();
```

`left join fetch` requests loading `orders` along with `Customer` in the query. `LEFT JOIN` retains customers without orders; `INNER JOIN` would drop customers lacking related rows.

Advantages:

- Can reduce N+1 down to a single query.
- Makes loaded relationships explicit in the query.
- Fits use cases needing both the root entity and the relationship.

Limitations:

- Collection `JOIN`s multiply SQL rows by collection element counts.
- Multiple collections can produce a large row product.
- Pagination over collection fetch joins may not behave as expected.
- Some ORMs restrict fetching multiple bag collections simultaneously.

The `DISTINCT` keyword in JPQL requests deduplicating root entities in the object result under JPQL/provider semantics. It does not eliminate duplicate row overhead at the SQL level for free; the DBMS may still process duplicated `JOIN` rows.

### 6.2. Entity Graph

JPA provides `EntityGraph` to specify attributes to load for a query or entity lookup.

Example:

```java
EntityGraph<Customer> graph =
    entityManager.createEntityGraph(Customer.class);

graph.addAttributeNodes("orders");

List<Customer> customers = entityManager.createQuery(
    "select c from Customer c",
    Customer.class
)
.setHint("jakarta.persistence.fetchgraph", graph)
.getResultList();
```

An entity graph describes the fetch plan at the attribute level. The provider chooses the implementation, which may use a `JOIN` or secondary queries. Always inspect the actual SQL and never assume an entity graph always generates a single query.

Entity graphs are useful when decoupling a use case's data needs from the entity's default mapping.

### 6.3. Batch Fetching

Batch fetching groups loading of multiple lazy associations into a single query instead of sending one query per entity.

Conceptually, instead of:

```sql
SELECT * FROM orders WHERE customer_id = 1;
SELECT * FROM orders WHERE customer_id = 2;
SELECT * FROM orders WHERE customer_id = 3;
```

the ORM can emit a query using a key list:

```sql
SELECT *
FROM orders
WHERE customer_id IN (1, 2, 3);
```

In Hibernate, batch size can be configured using `@BatchSize` or `hibernate.default_batch_fetch_size` depending on scope.

Batch fetching reduces round trips while still loading relationships on demand. If N entities are divided into batches of size B, relationship queries can drop to roughly `ceil(N / B)` in addition to the root entity query. This is an approximation; providers also depend on caches, key sets awaiting load, and DBMS parameter limits.

Batch fetching is an ORM-specific feature, not a portable JPA syntax guarantee.

### 6.4. Subselect Fetching

Some ORMs, such as Hibernate, support loading collections for a group of entities via a subquery derived from the query that fetched the root entities.

The idea is that instead of running one query per customer, the ORM loads collections for the customer batch using one shared query.

This is a provider-dependent strategy. Verify how it interacts with pagination, filters, persistence context state, and current entity counts.

### 6.5. DTO Projection

If a screen needs only selected fields, loading full entities and all relationships is unnecessary. Query directly into a DTO:

```java
public record CustomerOrderSummary(
    Long customerId,
    String customerName,
    Long orderCount
) {}
```

JPQL constructor projection:

```java
List<CustomerOrderSummary> summaries =
    entityManager.createQuery(
        "select new com.example.CustomerOrderSummary(" +
        "c.id, c.name, count(o)) " +
        "from Customer c " +
        "left join c.orders o " +
        "group by c.id, c.name",
        CustomerOrderSummary.class
    ).getResultList();
```

DTO projections fetch only data needed for the use case, reducing entity instantiation and accidental lazy loading.

On the other hand, DTOs are not managed entities in the persistence context. If you need to update an aggregate or apply domain behavior on entities, a projection may not fit.

### 6.6. Aggregate First, Then JOIN

If you need order counts per customer, use an aggregate instead of loading the collection and calling `size()`:

```sql
SELECT
    c.id,
    c.name,
    COUNT(o.id) AS order_count
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.id
GROUP BY c.id, c.name;
```

This lets the DBMS compute the aggregate and return a flat result. It typically suits lists, reports, and screens displaying only counts.

Remember to `COUNT` on the child table's primary key to avoid counting `NULL` rows produced by `LEFT JOIN`. If combining additional one-to-many relationships, row multiplication can distort sums; aggregate each relationship separately or use subqueries/CTEs appropriately.

## 7. Pagination and Fetching Collections

Pagination is a common source of N+1 issues, yet also prone to bugs when using fetch joins.

Suppose you want 20 customers and all their orders. Joining `customers` with `orders` first and applying `LIMIT 20` on SQL rows means those 20 rows could belong to just a few customers because each customer has multiple orders.

For example:

```text
Customer 1 -> 8 orders
Customer 2 -> 7 orders
Customer 3 -> 9 orders
...
```

Limiting to 20 joined rows is not equivalent to 20 customers.

Some ORMs emit warnings or fall back to in-memory pagination when combining pagination with collection fetch joins. This can read excessive data and degrade performance.

### 7.1. Two-Step Strategy

A common pattern:

**Step 1: fetch a page of root entity IDs**

```sql
SELECT c.id
FROM customers AS c
ORDER BY c.created_at DESC, c.id DESC
OFFSET 0 ROWS FETCH NEXT 20 ROWS ONLY;
```

**Step 2: fetch entities with collections for those IDs**

```sql
SELECT c.*, o.*
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.id
WHERE c.id IN ( ... list of IDs ... );
```

Then re-sort results according to the ID order from step one if needed, since `IN` does not guarantee result order.

The two-step approach ensures pagination applies to root entities. Still, handle empty ID lists, DBMS parameter count limits, transaction consistency, and order preservation.

### 7.2. Entity Graphs and Pagination

Entity graphs can help with pagination, though the provider still chooses how to load relationships. Inspect actual SQL, row counts, query counts, and ORM warnings. Never assume `EntityGraph` automatically prevents N+1 or is always safe for collection pagination.

## 8. Sources of N+1 Outside Explicit Loops

N+1 does not arise solely from obvious `for` loops.

### 8.1. Serializers and JSON APIs

For example, a controller returning entities:

```java
@GetMapping("/customers")
public List<Customer> customers() {
    return customerRepository.findAll();
}
```

A serializer can invoke getters on each relationship to construct JSON. Thus, serialization triggers lazy loading and causes N+1 even though the controller code contains no loop.

It can also cause:

- Loading a deeper object graph than intended.
- Reference cycles between `Customer` and `Order`.
- Lazy initialization errors if the persistence context has closed.
- Bloated API responses or unexpected schema changes whenever new relationships are added.

Define explicit DTOs or response models for APIs, and load the required data inside transaction/service boundaries.

### 8.2. Templates and Views

Template engines can invoke getters while rendering lists. A page displaying 50 orders and customer names can emit 50 extra queries if the `Customer` relationship is unloaded.

Inspect the presentation layer and every attribute it reads, not just repository methods.

### 8.3. Mappers and Logging

Object mappers translating entities to DTOs can traverse lazy relationships. Logging via `toString()`, debuggers, or observability tools can also trigger getters depending on implementation.

Never implement entity `toString()` to traverse full collections or bidirectional relationships. Doing so risks both infinite recursion and unwanted SQL queries.

## 9. Transactions, Persistence Context, and Lazy Loading

The persistence context is the ORM's entity management scope. In JPA, `EntityManager` maps to a persistence context; in Hibernate, `Session` serves a similar role.

Lazy proxies or collections typically require an active persistence context to fetch data when accessed. Accessing them after the context closes can raise a lazy initialization error.

Example:

```java
Customer customer;

try (EntityManager em = emf.createEntityManager()) {
    customer = em.find(Customer.class, 42L);
}

// Persistence context is closed
customer.getOrders().size();
```

This code can fail if `orders` was not initialized before `EntityManager` closed.

Do not default to keeping the persistence context open across every layer or holding transactions open too long. A better pattern is determining what data the use case needs, loading it within proper boundaries, and converting to DTOs before leaving the data access layer.

Also avoid accessing lazy associations in loops after a transaction ends, or enabling Open Session in View without understanding the queries triggered during response rendering.

## 10. Measuring and Detecting N+1

N+1 cannot be confirmed merely by reading repository methods. Actual SQL must be observed.

### 10.1. SQL Logging

Enable ORM SQL logging in development or test environments. With Hibernate, enabling SQL and bind-parameter logging reveals:

- The `SELECT` fetching root entities.
- Repeated `SELECT` statements keyed by foreign keys.
- How many times a single SQL pattern executes.
- Parameter values changing per entity.

Never enable bind-parameter logging containing sensitive data in production without proper protections.

### 10.2. ORM Statistics

Hibernate exposes `Statistics` to count prepared statements, entity loads, collection fetches, and query executions. These metrics reveal query counts scaling with entity count.

Compare as N grows:

| Customer Count | Lazy Causing N+1 | Single Fetch Query |
|---:|---:|---:|
| 1 | 2 queries | Potentially 1 query |
| 10 | 11 queries | Potentially 1 query |
| 100 | 101 queries | Potentially 1 query |

The table illustrates a collection relationship loaded via one query per customer. Caching, batch fetching, other relationships, and provider internals can change actual numbers.

### 10.3. Inspecting Execution Plans

After identifying SQL counts, inspect execution plans of costly queries:

- Are foreign keys indexed?
- Does the DBMS use appropriate index scans/seeks?
- Are there unnecessary full table scans?
- Do estimated and actual row counts diverge sharply?
- Do `JOIN`s produce excessive intermediate rows?
- Are sorts, hashes, or temporary spills resource-heavy?

Fewer SQL queries do not automatically mean lower total cost. One massive `JOIN` can cost more than several small queries if row multiplication explodes. Measure round trips, row counts, memory, and latency.

## 11. Writing Tests to Prevent N+1 Regressions

An optimization stays intact only with suitable tests. Typical functional tests miss N+1 because test fixtures often contain only one or two entities.

### 11.1. Testing with Sufficient Volume

Create multiple root entities, each with multiple associations. For example:

- 30 customers.
- Each customer has 3 orders.
- Each order has 2 items.

Then invoke the service or API under test and measure query count.

If query count scales linearly with customer or order counts, an N+1 issue likely exists at some association level.

### 11.2. Setting Query Count Thresholds

Use Hibernate Statistics, a datasource proxy, or an SQL counting tool in tests to enforce bounds:

```text
Given: 30 customers with orders
When: load customer summary
Then: query count stays within expected bound
```

Avoid asserting overly brittle exact counts if a provider or version can legitimately vary plans. Set thresholds aligned with performance requirements and use-case structure, and verify how query counts behave as data scales up.

### 11.3. Tests Must Exercise Relationship Access

If a test calls only the repository without reading the collection, lazy loading never triggers and N+1 goes undetected.

Perform the same operations the application performs: map DTOs, render responses, or compute from associations. Flush/clear when appropriate so persistence context caches do not mask query counts.

### 11.4. Verify Results, Not Just Query Counts

A fetch join or DTO projection might lower query counts while accidentally:

- Dropping customers without orders due to `INNER JOIN`.
- Duplicating customers in results.
- Miscounting totals due to multi-collection joins.
- Breaking pagination ordering.
- Omitting fields required by the response.

Tests must verify business correctness, data completeness, and query count limits together.

## 12. Choosing a Fetch Plan by Use Case

| Use Case | Typically Suitable Approach | Points to Check |
|---|---|---|
| List showing only root entity fields | Entity query or simple DTO | Avoid accidentally serializing lazy associations |
| List with counts or relationship aggregates | Aggregate query or DTO projection | Does `JOIN` multiply rows and miscount? |
| Single entity detail with one small collection | Fetch join or entity graph | `JOIN` row count and duplicate roots |
| List of many entities with collections | Batch fetching or two-step IDs then fetch | Pagination, parameter limits, query count |
| Multi-table report needing selected columns | DTO/projection or dedicated SQL | Execution plan and transferred data volume |
| Aggregate update flow | Load entity and relationships needed by domain rules | Transactions, consistency, and dirty checking |

This is a selection guide, not a rigid rulebook. Base decisions on data sizes, relationship depth, ORM capabilities, and empirical metrics.

## 13. Common Misconceptions

**"One repository method always produces one SQL query."** False. A single call can emit multiple SQL statements via eager fetching, lazy access, cascades, flushes, or other ORM operations.

**"Lazy is slow, eager is fast."** False. Lazy avoids loading unneeded data; eager can trigger huge `JOIN`s or extra queries. Speed depends on the use case and fetch plan.

**"EAGER always uses a JOIN."** False. `EAGER` requires loading the relationship; the provider may issue separate `SELECT`s.

**"Just fetch-join every relationship to eliminate N+1."** False. Multiple collections can multiply rows, consume excessive memory, or break pagination.

**"Using DISTINCT eliminates all row-multiplication cost."** False. `DISTINCT` defines query/ORM result semantics, yet the DBMS may still process duplicated `JOIN` rows.

**"N+1 only happens inside loops."** False. Serializers, mappers, templates, debuggers, and logging can all invoke lazy getters.

**"Keeping sessions open longer always solves lazy loading."** False. It masks persistence context scope bugs while letting unexpected queries run and tying up resources longer.

**"Fewer queries always make the application faster."** False. Balance round trips, row counts, data transfer, memory, CPU, and execution plans.

## 14. Workflow for Resolving N+1 in an Application

When an endpoint or service is slow, follow this workflow:

1. **Reproduce with realistic volume**: use multiple root entities and multiple child relationships.
2. **Capture actual SQL**: enable logging or ORM statistics in a suitable environment.
3. **Group identical SQL patterns**: look for repeated queries where only foreign key parameters vary.
4. **Trace back to object graph access**: getters, mappers, serializers, templates, or loops.
5. **Determine what data the use case actually needs**: full entities, collections, aggregates, or a DTO.
6. **Choose a fetch plan**: fetch join, entity graph, batching, subselect, or projection.
7. **Verify pagination and multi-collection relationships**: prevent Cartesian row products and broken pagination.
8. **Re-measure**: query count, row count, data volume, memory, and execution plan.
9. **Add a regression test**: ensure both business results and query counts stay within acceptable bounds.

## Conclusion

Object queries let developers express intent using entities and relationships in an object graph. The ORM translates that intent into SQL, manages data loading, and maps results back into objects. A navigation step that looks like reading an attribute can issue database queries.

The N+1 problem emerges when one query fetching root entities is followed by many queries loading relationships, typically via lazy loading in loops or serializers. It can be addressed via fetch joins, entity graphs, batch fetching, subselects, or DTO projections, each carrying trade-offs around row counts, pagination, memory, and provider features.

When optimizing, start from what data the use case genuinely needs, observe the emitted SQL, and measure both round trips and data volume. Testing with multiple entities and exercising actual object graph traversals catches N+1 before it regresses. The aim is keeping object code expressive while maintaining control over how the ORM executes SQL.
