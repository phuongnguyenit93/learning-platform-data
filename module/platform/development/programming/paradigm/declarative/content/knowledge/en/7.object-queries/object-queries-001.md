# Specifying Queries on the Object Model and Mapping to Relations

In object-oriented applications, data is often represented by objects with attributes and references to one another. An order references a customer and contains order lines; each order line in turn references a product. When searching for data, we want to express conditions on that familiar model rather than manually writing step-by-step code to read tables, join foreign keys, instantiate objects, and reassemble the reference graph.

Object-Relational Mapping (ORM) technologies provide query languages over the object model. With the Java Persistence API (JPA), JPQL allows querying entities and their persistent attributes. The JPA provider (persistence provider) parses the query, maps entity names and attribute paths to tables/columns, generates SQL, and converts the result rows back into entities or DTOs. The author describes the data to retrieve; the provider and the database handle many of the execution details.

To understand how this works, it is necessary to distinguish three layers: the object model in the application, the relational model stored in the database, and the query language sitting between those two models.

## 1. Starting from an Object Model

Suppose a sales system has the following concepts:

- `Customer`: a customer with an ID and a name.
- `PurchaseOrder`: an order with an ID, status, creation timestamp, and a reference to a customer.
- `OrderLine`: an order line belonging to an order, referencing a product, with a quantity and unit price.
- `Product`: a product with an ID and a name.

The relationships between objects can be visualized as follows:

```text
Customer 1 -------- * PurchaseOrder
                         |
                         | 1
                         |
                         *
                     OrderLine * -------- 1 Product
```

In Java, these relationships can be represented using references and collections:

```java
class Customer {
    Long id;
    String name;
    List<PurchaseOrder> orders;
}

class PurchaseOrder {
    Long id;
    OrderStatus status;
    Instant createdAt;
    Customer customer;
    List<OrderLine> lines;
}

class OrderLine {
    Long id;
    PurchaseOrder order;
    Product product;
    int quantity;
    BigDecimal unitPrice;
}

class Product {
    Long id;
    String name;
}
```

The object graph allows navigating from an order to the customer via `order.customer`, or from an order to its order lines via `order.lines`. This is the domain perspective: objects have identity, attributes, and relationships.

## 2. How Is the Object Model Stored as Relations?

A relational database stores data in the form of tables and keys. A common mapping for the model above is:

| Table | Main Columns | Role |
|---|---|---|
| `customer` | `id`, `name` | One row per customer |
| `purchase_order` | `id`, `customer_id`, `status`, `created_at` | `customer_id` is a foreign key to `customer.id` |
| `order_line` | `id`, `order_id`, `product_id`, `quantity`, `unit_price` | Two foreign keys linking the order line to the order and the product |
| `product` | `id`, `name` | One row per product |

A one-to-many relationship is usually stored with a foreign key on the many side. `PurchaseOrder.customer` is a reference to a customer; in the `purchase_order` table, it becomes the `customer_id` column. `Customer.orders` is a collection on the one side; it is populated by finding the `purchase_order` rows with the corresponding `customer_id`.

With JPA, part of the mapping can be written as follows (omitting constructors, getters, and imports):

```java
@Entity
@Table(name = "customer")
class Customer {
    @Id
    Long id;

    String name;

    @OneToMany(mappedBy = "customer")
    List<PurchaseOrder> orders = new ArrayList<>();
}

@Entity
@Table(name = "purchase_order")
class PurchaseOrder {
    @Id
    Long id;

    @Enumerated(EnumType.STRING)
    OrderStatus status;

    Instant createdAt;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "customer_id")
    Customer customer;

    @OneToMany(mappedBy = "order")
    List<OrderLine> lines = new ArrayList<>();
}
```

`mappedBy = "customer"` indicates that the `Customer.orders` collection is the inverse side of the relationship mapped by the `PurchaseOrder.customer` attribute. The foreign key resides on the table of the many side. With `@ManyToMany`, the mapping typically requires a separate join table. A simple value attribute can be mapped directly to a column; a group of value attributes can use `@Embeddable` and `@Embedded`.

In JPA, `@ManyToOne` defaults to `EAGER`, while `@OneToMany` defaults to `LAZY`. For example, setting `fetch = FetchType.LAZY` on `customer` defers loading the relationship; for certain single-valued relationships, `LAZY` is specified as a hint to the provider, and whether loading is actually deferred depends on the provider and proxy/bytecode enhancement configuration.

Entity names and persistent attribute names in JPQL belong to the JPA model. They may differ from physical table and column names. For instance, JPQL uses `PurchaseOrder` and `createdAt`, whereas the database may store them in `purchase_order` and `created_at`. Annotations like `@Table`, `@Column`, `@JoinColumn`, or mapping configurations define that correspondence.

## 3. JPQL Queries Entities and Attributes, Not Table Names Directly

To find paid orders for a customer, JPQL can be written as:

```java
String jpql = """
    SELECT o
    FROM PurchaseOrder o
    JOIN o.customer c
    WHERE c.id = :customerId
      AND o.status = :status
    ORDER BY o.createdAt DESC, o.id DESC
    """;

List<PurchaseOrder> result = entityManager
    .createQuery(jpql, PurchaseOrder.class)
    .setParameter("customerId", customerId)
    .setParameter("status", OrderStatus.PAID)
    .getResultList();
```

The query describes the entity to retrieve, the relationship to join, the filter conditions, and the result ordering. `PurchaseOrder` is the entity name, `o.customer` is the association attribute, and `c.id` and `o.status` are persistent attributes. `:customerId` and `:status` are named parameters bound separately to values.

The provider may translate this query into roughly equivalent SQL:

```sql
SELECT o.id, o.customer_id, o.status, o.created_at
FROM purchase_order o
JOIN customer c ON c.id = o.customer_id
WHERE c.id = ?
  AND o.status = ?
ORDER BY o.created_at DESC, o.id DESC;
```

The actual SQL may select additional columns, use different aliases, add discriminator conditions, or execute multiple queries depending on the mapping and provider. This SQL snippet merely illustrates the relationship between the two representations; it is not a guarantee of the exact SQL string.

JPQL lets the author focus on the application model. The provider handles translating attribute names to columns, joining foreign keys, and mapping results back to objects. The database continues to choose the physical execution plan, such as index scans, table scans, join algorithms, and join order.

## 4. Relationship Navigation and JOIN

JPQL supports navigating from an entity through an association attribute. For example, `o.customer.name` accesses the customer name from an order. For single-valued relationships, path navigation may generate an implicit join; if you want to make the query structure clear or place conditions on an alias, write an explicit `JOIN`:

```jpql
SELECT o
FROM PurchaseOrder o
JOIN o.customer c
WHERE c.name = :customerName
```

`JOIN` defaults to an inner join: orders without a matching customer will not appear in the result. If you need to retain the left-side entities even when there is no matching relationship, use `LEFT JOIN`:

```jpql
SELECT c
FROM Customer c
LEFT JOIN c.orders o ON o.status = :status
WHERE c.id = :customerId
```

In this example, the customer can still appear even if they have no orders in the selected status. The status condition is placed in `ON`, so it restricts which orders are joined. Moving the `o.status = :status` condition into `WHERE` may filter out extended rows where `o.status` is `NULL`, defeating the row-preserving behavior of the outer join. `ON` conditions for association joins have been supported since JPA 2.1; on older versions, check syntax and provider compatibility.

With collections, a single order can have multiple order lines. The query:

```jpql
SELECT o
FROM PurchaseOrder o
JOIN o.lines line
WHERE line.product.id = :productId
```

can produce multiple relational result rows for the same order if multiple lines of that order match the condition. If the contract requires each order to appear once in the entity list, use `SELECT DISTINCT o`. Distinguish between the row count after a join and the number of root entities: a join can multiply rows without creating additional actual orders.

## 5. Entity Queries and DTO Projections Serve Different Purposes

`SELECT o` returns `PurchaseOrder` entities. Entities are managed by the persistence context within the appropriate persistence context scope. If the same entity identity is loaded multiple times within the same persistence context, JPA typically maintains the same managed instance for that identity.

However, many screens only need a few fields rather than the entire entity and its relationships. In such cases, a DTO projection defines the exact output data:

```java
public record OrderSummary(
    Long orderId,
    String customerName,
    BigDecimal total
) {}
```

```jpql
SELECT new com.example.OrderSummary(
    o.id,
    c.name,
    SUM(line.quantity * line.unitPrice)
)
FROM PurchaseOrder o
JOIN o.customer c
JOIN o.lines line
WHERE o.status = :status
GROUP BY o.id, c.name
ORDER BY SUM(line.quantity * line.unitPrice) DESC, o.id
```

The JPQL `new` constructor expression invokes the DTO constructor matching the selected expression list. The DTO class must have a compatible constructor; a record can use its canonical constructor if the Java/JPA provider version supports this projection style. The query groups by order and customer name, then computes the total from the order lines.

DTO projections are well suited for reports, read lists, and API responses because they fetch only the required data, reduce entity hydration, and avoid accidentally triggering lazy relationships. On the other hand, DTOs are not managed entities; changes to a DTO are not automatically tracked by JPA for persistence back to the database.

## 6. Fetching Relationships: JOIN Is Not Equivalent to FETCH JOIN

A query can use `JOIN` to filter by a relationship while still selecting only the root entity. If application code subsequently reads `order.customer`, the provider may load the customer according to the configured fetch strategy. To instruct the provider to load the relationship in the same query, JPQL provides `JOIN FETCH`:

```jpql
SELECT o
FROM PurchaseOrder o
JOIN FETCH o.customer
WHERE o.status = :status
```

This query both selects orders and requests loading the associated customer. It is useful when subsequent processing is guaranteed to need `customer` and you want to avoid an extra query per order.

Collection relationships require greater care:

```jpql
SELECT DISTINCT o
FROM PurchaseOrder o
LEFT JOIN FETCH o.lines
WHERE o.id = :orderId
```

An order with multiple lines multiplies the SQL result rows. `DISTINCT` may be needed to deduplicate root entities in the JPQL result, but it does not eliminate the cost of transmitting and processing the multiplied rows at the database/provider level.

Do not fetch-join a large collection in a paginated query without thoroughly understanding provider behavior. Joining a collection changes the physical row count, making it difficult for the database to apply a row limit equivalent to limiting the number of orders. Some providers warn, reject the query, or fall back to in-memory pagination. For large lists, consider querying a page of IDs first and then batch-fetching relationships, using an entity graph, or using an appropriate DTO query.

## 7. Lazy Loading and the N+1 Problem

ORMs typically allow deferring relationship loading until the application accesses it. This avoids loading the entire object graph for every query. However, accessing a lazy relationship inside a loop can inadvertently cause the application to issue many queries.

For example:

```java
List<PurchaseOrder> orders = entityManager
    .createQuery(
        "SELECT o FROM PurchaseOrder o WHERE o.status = :status",
        PurchaseOrder.class
    )
    .setParameter("status", OrderStatus.PAID)
    .getResultList();

for (PurchaseOrder order : orders) {
    System.out.println(order.customer.name);
}
```

If customers have not been loaded and the provider fetches each customer individually, one query for the order list plus many queries for the customers can occur. This is the N+1 problem: one main query and N additional queries.

It can be addressed using fetch joins, entity graphs, batch fetching, or DTO projections depending on requirements. Avoid making every relationship eager by default; loading too much data also increases memory, bandwidth, and processing overhead. Design the fetch plan per use case.

Lazy associations can usually only be loaded while the persistence context is still active. Accessing a relationship after the entity manager/session has closed may throw `LazyInitializationException` or an equivalent provider-specific error. Therefore, define transaction boundaries clearly and transform required data into DTOs before leaving the data access layer.

## 8. Dynamic Queries and the Criteria API

String-based JPQL works well when the query structure is relatively fixed. When filters vary across many optional conditions, concatenating SQL/JPQL strings by interpolating input values easily leads to bugs and injection risks. Queries can be built using the Criteria API instead:

```java
CriteriaBuilder cb = entityManager.getCriteriaBuilder();
CriteriaQuery<PurchaseOrder> query =
    cb.createQuery(PurchaseOrder.class);
Root<PurchaseOrder> order = query.from(PurchaseOrder.class);
Join<PurchaseOrder, Customer> customer =
    order.join("customer", JoinType.INNER);

List<Predicate> conditions = new ArrayList<>();
conditions.add(cb.equal(customer.get("id"), customerId));

if (status != null) {
    conditions.add(cb.equal(order.get("status"), status));
}

query.select(order)
    .where(conditions.toArray(Predicate[]::new))
    .orderBy(cb.desc(order.get("createdAt")), cb.desc(order.get("id")));

List<PurchaseOrder> result = entityManager
    .createQuery(query)
    .getResultList();
```

The Criteria API represents a query using typed objects and allows composing predicates conditionally. The example uses string attribute names for brevity; a generated static metamodel can be used for compile-time attribute checking. Whether using JPQL or Criteria, input values should still be passed as parameters rather than concatenated directly into the query.

## 9. Parameterization and Query Safety

Never concatenate user data directly into JPQL:

```java
// Avoid: concatenating input strings into query syntax
String jpql = "SELECT o FROM PurchaseOrder o WHERE o.status = '"
    + userInput + "'";
```

Use parameters instead:

```java
TypedQuery<PurchaseOrder> query = entityManager.createQuery(
    "SELECT o FROM PurchaseOrder o WHERE o.status = :status",
    PurchaseOrder.class
);
query.setParameter("status", status);
```

Parameter binding keeps values separate from query syntax, allowing the provider to handle data types properly and reducing injection risk. Table names, attribute names, or sort directions generally cannot be passed as value parameters; if these structural elements must be selected dynamically, map inputs through an application-controlled allowlist.

## 10. Provider Query Translation and Database Plan Optimization

Upon receiving JPQL, a provider typically performs these general steps:

1. Parse the syntax and validate entity names, attributes, functions, and expression types.
2. Consult mapping metadata to determine the necessary tables, columns, foreign keys, discriminators, and joins.
3. Generate SQL appropriate for the database dialect and bind parameters.
4. The database parses the SQL, selects a physical execution plan, and executes it.
5. The provider reads result rows, instantiates entities or DTOs, and manages identity and persistence context state.

JPQL does not prescribe which join order, indexes, or table scan algorithms the database must use. The query planner can change plans as statistics, data, indexes, or database versions change. As long as the result satisfies the query semantics, physical plans may vary.

Therefore, a short JPQL query does not guarantee cheap generated SQL. Joining multiple collections, fetching excessive columns, non-indexable predicates, or lazy loading in loops can still incur high costs. When performance matters, inspect the actual SQL, query count, returned row count, and database execution plan.

## 11. Nulls, Empty Collections, and Polymorphism

In an object model, an association reference can be `null`, and a collection can often be empty. Both states must be handled explicitly in queries:

- `JOIN` (inner join) excludes entities without a matching association.
- `LEFT JOIN` retains the left-side entity even when no right-side association exists.
- Comparisons with `NULL` must use `IS NULL` or `IS NOT NULL`; `= NULL` is not a valid check.
- Path navigation across an association can trigger an implicit join and exclude rows lacking the association, so write explicit joins when semantics must be clear.

JPA supports polymorphic queries over an entity hierarchy. Querying a parent entity can typically return subclass instances matching the mapping. This enables queries to operate on domain types instead of enumerating every subclass table manually, though the inheritance storage strategy (single table, joined, or table per class) affects the generated SQL.

## 12. Bulk Update/Delete and Persistence Context State

JPQL also supports bulk updates and deletes, for example:

```jpql
UPDATE PurchaseOrder o
SET o.status = :newStatus
WHERE o.createdAt < :cutoff
  AND o.status = :oldStatus
```

Bulk operations execute directly against database data and do not update individual managed entities in the persistence context the way mutating objects and flushing does. Consequently, previously loaded entities can become stale relative to the database. After a bulk update/delete, the application typically needs to flush beforehand if there are pending changes and clear or refresh the persistence context appropriately to avoid reading stale state. Bulk operations also do not trigger the same lifecycle callbacks or cascades as per-entity modifications; verify JPA semantics before using them.

## 13. When to Use JPQL, Criteria, or Native SQL?

| Query Approach | Best Suited When | Trade-offs to Know |
|---|---|---|
| JPQL | Stable queries operating on entities and attributes | Requires understanding mapping and fetch plans |
| Criteria API | Filters and query structure are composed dynamically | More verbose code and query builder objects |
| DTO projection | Only a specific set of fields is needed for reports/APIs | Results are not managed entities |
| Native SQL | Database-specific features, CTEs, window functions, or specialized optimization are needed | Tighter coupling to schema and dialect; result mapping must be explicit |

Not every query should return entities. Large list-reading queries often suit DTO projections; domain update operations may need managed entities to preserve invariants and lifecycle behavior. Choose the query form based on how the data will be used.

## 14. Testing and Measuring Object Queries

A syntactically valid query can still be semantically wrong or incur unexpected costs. A test suite should cover:

1. Entities without optional associations to verify inner join and left join behave differently as expected.
2. Entities with multiple collection elements to verify row multiplication and `DISTINCT`.
3. Data with null relationships and empty collections.
4. Filter conditions with and without optional parameters.
5. Projections with `NULL` values, aggregates, and grouping.
6. Paginated queries combined with fetch plans to detect collection join pagination behavior.
7. Persistence contexts holding preloaded entities before running bulk updates/deletes.

For performance, record the number of SQL statements executed, relationship loads, returned row counts, and database time. Enable SQL logging in development or use provider observability tools. For slow queries, inspect execution plans and verify indexes on foreign keys, filter columns, and sort columns. Use data close to production scale; a query that runs fast on a few test rows can become very slow as data grows.

## 15. How to Read an Object Query as a Specification

When reading a JPQL or Criteria query, identify:

1. **Root entity:** Which object is the primary unit of the result?
2. **Relationships:** Does the query navigate single-valued references or collections? Does it use inner or outer joins?
3. **Conditions:** Are conditions in `WHERE` or `ON`, and do they inadvertently drop entities without associations?
4. **Result shape:** Does it return entities, scalars, aggregates, or a DTO projection?
5. **Multiplicity:** Can a collection join duplicate the root entity? Is `DISTINCT` needed?
6. **Fetch plan:** Which relationships are loaded eagerly, and which might trigger lazy queries later?
7. **Ordering and pagination:** Is there a complete `ORDER BY` with a tie-breaker? Is pagination compatible with fetch joins?
8. **Cost:** How many SQL queries does the provider generate, what plan does the database choose, and is there an N+1 risk?

Querying on the object model lets you describe data using entities and relationships close to the domain language. ORM mapping translates that specification into relational operations and reconstructs entities or DTOs from the results. Understanding both sides lets you leverage declarative expressiveness while maintaining control over joins, query counts, object lifecycles, and database performance.
