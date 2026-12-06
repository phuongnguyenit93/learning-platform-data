# HibernateCriteriaBuilder and Version-Specific Extensions

## 1. Introduction

Jakarta Persistence provides the `CriteriaBuilder` API to build queries from Java expressions instead of concatenating JPQL strings. This is a useful choice for dynamic searches with many optional conditions. Hibernate also provides `org.hibernate.query.criteria.HibernateCriteriaBuilder`, an interface that **extends `CriteriaBuilder`**, adding operations and query types to express HQL capabilities absent from corresponding standard JPA Criteria versions.

Example obtaining the builder:

```java
import org.hibernate.SessionFactory;
import org.hibernate.query.criteria.HibernateCriteriaBuilder;

SessionFactory factory =
    entityManagerFactory.unwrap(SessionFactory.class);

HibernateCriteriaBuilder cb =
    factory.getCriteriaBuilder();
```

Even when using `HibernateCriteriaBuilder`, code can still call standard methods like `createQuery`, `equal`, `and`, `or`, `like`, `between`, `in`, `exists`, and `count`. Additional features include window functions, CTEs, set operations, specialized functions, SQL expression templates, Criteria INSERT, and HQL-to-Criteria conversion utilities depending on the **exact version**.

**Three compatibility axes must be verified separately:**

1. Does the Hibernate ORM version have the required Java method?
2. Which features are standardized in the current Jakarta Persistence version?
3. Does the target Database/Dialect support the SQL Hibernate generates?

Having a Java method does not prove a specific DBMS will run the generated SQL.

## 2. Standard API vs. Extended Hibernate API

| Criterion | JPA CriteriaBuilder | HibernateCriteriaBuilder |
|---|---|---|
| Package | `jakarta.persistence.criteria` | `org.hibernate.query.criteria` |
| Inheritance | Base interface | Extends CriteriaBuilder |
| Dynamic filters | Yes | Fully inherited |
| JOIN, EXISTS, GROUP BY | Yes | Fully inherited |
| Advanced window functions | Depends on Jakarta version | Dedicated Hibernate helpers |
| CTEs, derived roots | Limited per standard | Hibernate extensions |
| Set operations | Depends on standard | Release-specific overloads |
| Criteria INSERT | Absent in traditional Criteria versions | INSERT VALUES/SELECT extensions |
| Native SQL expressions | No direct equivalent helper | `sql(pattern, type, arguments)` |
| Portability across JPA providers | Higher | Hibernate only |

An effective pattern is using the standard API for everyday queries and confining Hibernate-only functionality to repositories that require it.

```mermaid
flowchart TD
    A["Search or query"] --> B{"Is JPA Criteria sufficient?"}
    B -- "Yes" --> C["Standard CriteriaBuilder"]
    B -- "No" --> D{"Does Hibernate version have an extension?"}
    D -- "Yes" --> E{"Do Dialect and database support it?"}
    E -- "Yes" --> F["HibernateCriteriaBuilder"]
    E -- "No" --> G["Fallback / alternate query / native SQL"]
    D -- "No" --> H["Existing HQL or plan upgrade"]
    C --> I["Integration test + measure SQL"]
    F --> I
    G --> I
    H --> I
```

## 3. Accessing the Builder in JPA or Spring Applications

There are three common ways:

```java
// Hibernate native:
HibernateCriteriaBuilder cb1 =
    sessionFactory.getCriteriaBuilder();

// From EntityManagerFactory:
HibernateCriteriaBuilder cb2 =
    entityManagerFactory.unwrap(SessionFactory.class)
        .getCriteriaBuilder();

// From EntityManager:
Session session = entityManager.unwrap(Session.class);
HibernateCriteriaBuilder cb3 =
    session.getCriteriaBuilder();
```

Imports include `org.hibernate.Session`, `org.hibernate.SessionFactory`, and `org.hibernate.query.criteria.HibernateCriteriaBuilder`.

When no extensions are needed, use:

```java
CriteriaBuilder cb =
    entityManager.getCriteriaBuilder();
```

Typing the variable as `CriteriaBuilder` keeps code free from Hibernate-specific methods. If a module must support other JPA providers, do not casually cast the builder to the Hibernate type; using a separate Hibernate repository adapter is cleaner.

## 4. Sample Entities and Dynamic Query Problem

Suppose we have an order entity:

```java
@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "order_code", nullable = false)
    private String orderCode;

    @Enumerated(EnumType.STRING)
    private OrderStatus status;

    private Instant createdAt;
    private BigDecimal totalAmount;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    private Customer customer;

    protected PurchaseOrder() {}
}

@Entity
public class Customer {
    @Id
    private Long id;

    private String name;

    protected Customer() {}
}

public enum OrderStatus {
    DRAFT, CONFIRMED, CANCELLED
}
```

These are illustrative mappings, not complete classes with all constructors, getters, imports, and validation. In a real project, place each public entity in its own file and choose ID generators and column types appropriate for the DBMS.

Search criteria:

```java
public record OrderSearch(
    OrderStatus status,
    String customerName,
    Instant fromInclusive,
    Instant toExclusive,
    BigDecimal minTotal
) {}
```

Using a half-open time interval `[fromInclusive, toExclusive)` is generally clearer than ending at `23:59:59.999` because timestamp precision varies.

## 5. Building Standard Dynamic Criteria

```java
public List<PurchaseOrder> search(
        EntityManager em,
        OrderSearch input,
        int offset,
        int pageSize) {

    CriteriaBuilder cb = em.getCriteriaBuilder();
    CriteriaQuery<PurchaseOrder> query =
        cb.createQuery(PurchaseOrder.class);
    Root<PurchaseOrder> order =
        query.from(PurchaseOrder.class);

    List<Predicate> filters = new ArrayList<>();

    if (input.status() != null) {
        filters.add(cb.equal(
            order.get("status"),
            input.status()
        ));
    }
    if (input.fromInclusive() != null) {
        filters.add(cb.greaterThanOrEqualTo(
            order.get("createdAt"),
            input.fromInclusive()
        ));
    }
    if (input.toExclusive() != null) {
        filters.add(cb.lessThan(
            order.get("createdAt"),
            input.toExclusive()
        ));
    }
    if (input.minTotal() != null) {
        filters.add(cb.greaterThanOrEqualTo(
            order.get("totalAmount"),
            input.minTotal()
        ));
    }
    if (input.customerName() != null &&
            !input.customerName().isBlank()) {

        Join<PurchaseOrder, Customer> customer =
            order.join("customer");

        String pattern = "%" +
            input.customerName()
                .toLowerCase(Locale.ROOT) +
            "%";

        filters.add(cb.like(
            cb.lower(customer.get("name")),
            pattern
        ));
    }

    query.select(order)
         .where(filters.toArray(Predicate[]::new))
         .orderBy(
             cb.desc(order.get("createdAt")),
             cb.desc(order.get("id"))
         );

    return em.createQuery(query)
        .setFirstResult(offset)
        .setMaxResults(pageSize)
        .getResultList();
}
```

Steps:

- `CriteriaQuery` represents the entity-returning SELECT.
- `Root` is the target in FROM.
- `Join` accesses the association.
- `Predicate` expresses conditions.
- `where` combines the list of conditions.
- `orderBy` sets ordering, with ID as a tie-breaker.
- `TypedQuery` binds parameters and applies pagination.

**Criteria does not automatically make SQL more efficient.** Function expressions on columns can prevent index usage; one-to-many JOINs can multiply rows; accessing lazy associations after the query can still cause N+1.

### 5.1. Type Safety with the Static Metamodel

Instead of string attribute names:

```java
Path<Instant> created =
    order.get(PurchaseOrder_.createdAt);

Join<PurchaseOrder, Customer> customer =
    order.join(PurchaseOrder_.customer);

Predicate predicate = cb.like(
    cb.lower(customer.get(Customer_.name)),
    pattern
);
```

Classes `PurchaseOrder_` and `Customer_` are normally generated by an annotation processor such as Hibernate Processor. They help the compiler catch many field-rename mistakes, though they do not guarantee every query is valid on the DBMS.

### 5.2. Safe Input and LIKE

Do not concatenate user input into HQL/SQL text. You can use parameters:

```java
ParameterExpression<OrderStatus> status =
    cb.parameter(OrderStatus.class, "status");

query.where(cb.equal(order.get("status"), status));

List<PurchaseOrder> result =
    em.createQuery(query)
      .setParameter("status", OrderStatus.CONFIRMED)
      .getResultList();
```

If a user enters `%` or `_` in a LIKE search, decide whether they are wildcards or literals and escape as required. Parameter binding prevents SQL injection at value positions, yet does not alter LIKE semantics by itself.

## 6. JpaCriteriaQuery and Extended Types

`HibernateCriteriaBuilder` can return concrete types from `org.hibernate.query.criteria`:

```java
HibernateCriteriaBuilder cb =
    sessionFactory.getCriteriaBuilder();

JpaCriteriaQuery<PurchaseOrder> query =
    cb.createQuery(PurchaseOrder.class);

JpaRoot<PurchaseOrder> order =
    query.from(PurchaseOrder.class);
```

`JpaCriteriaQuery<T>` extends JPA `CriteriaQuery<T>`. With the more specific return type, code can call extensions such as `createCountQuery()` in Hibernate 6.4+.

```java
CriteriaQuery<PurchaseOrder> portable =
    cb.createQuery(PurchaseOrder.class);

JpaCriteriaQuery<PurchaseOrder> extended =
    cb.createQuery(PurchaseOrder.class);
```

Both are Criteria queries, yet the `portable` variable exposes only the standard interface methods at compile time. You cannot fix a missing method error by casting if the actual Hibernate binary lacks that method.

## 7. Extension: NULLS FIRST / NULLS LAST

Default ordering of NULL values differs across DBMSs. `HibernateCriteriaBuilder` provides `asc`/`desc` overloads accepting a null-precedence parameter in supporting releases.

```java
HibernateCriteriaBuilder cb =
    sessionFactory.getCriteriaBuilder();

JpaCriteriaQuery<PurchaseOrder> query =
    cb.createQuery(PurchaseOrder.class);

JpaRoot<PurchaseOrder> root =
    query.from(PurchaseOrder.class);

// On releases with the boolean nullsFirst overload:
query.select(root).orderBy(
    cb.asc(root.get("deliveredAt"), false),
    cb.asc(root.get("id"))
);
```

The intent is sorting NULLs last. Hibernate may render `NULLS LAST` or a fallback expression depending on the Dialect. This example assumes the entity has a `deliveredAt` attribute.

In newer Jakarta Persistence versions, null-precedence capabilities may be standardized via dedicated APIs. Do not copy one specific Hibernate signature across every version blindly.

## 8. Extension: format and SQL Functions

The standard API already includes `lower`, `upper`, `concat`, `substring`, `coalesce`, and `function`. Use standard helpers whenever sufficient:

```java
Expression<String> lowerCode =
    cb.lower(order.get("orderCode"));
```

`HibernateCriteriaBuilder` also has non-standard helpers such as `format` for temporal expressions and various string/math/temporal, aggregate, and JSON/array functions depending on release.

Example:

```java
HibernateCriteriaBuilder cb =
    sessionFactory.getCriteriaBuilder();

JpaCriteriaQuery<Tuple> query =
    cb.createTupleQuery();

JpaRoot<PurchaseOrder> order =
    query.from(PurchaseOrder.class);

JpaFunction<String> month =
    cb.format(order.get("createdAt"), "yyyy-MM");

query.multiselect(
    order.get("id").alias("id"),
    month.alias("month")
);
```

The pattern in `format` is interpreted by Hibernate per its documentation—it does not necessarily match PostgreSQL's `to_char` or MySQL's `DATE_FORMAT`. If you are only filtering orders within a month, `createdAt >= start` and `createdAt < nextMonth` is usually much friendlier to indexes.

## 9. Extension: Window Functions

Window functions perform calculations over partitions while still returning one row per record. Example SQL ranking orders per customer:

```sql
SELECT id, customer_id,
       ROW_NUMBER() OVER (
           PARTITION BY customer_id
           ORDER BY created_at DESC, id DESC
       ) AS row_num
FROM purchase_orders;
```

In Hibernate Criteria:

```java
HibernateCriteriaBuilder cb =
    sessionFactory.getCriteriaBuilder();

JpaCriteriaQuery<Tuple> query =
    cb.createTupleQuery();

JpaRoot<PurchaseOrder> root =
    query.from(PurchaseOrder.class);

JpaWindow window = cb.createWindow()
    .partitionBy(root.get("customer").get("id"))
    .orderBy(
        cb.desc(root.get("createdAt")),
        cb.desc(root.get("id"))
    );

JpaExpression<Long> position =
    cb.rowNumber(window);

query.multiselect(
    root.get("id").alias("id"),
    position.alias("position")
);
```

Other version-dependent extensions include `rank`, `denseRank`, `firstValue`, `lastValue`, `lag`, `lead`, and aggregate window functions.

### 9.1. Window ORDER BY vs. Result ORDER BY

`window.orderBy(...)` controls the order within each partition. It **does not sort the entire result set**. If the application expects the returned list in a specific order, add `query.orderBy(...)` separately.

### 9.2. Frames for Running Totals

```java
JpaWindow running = cb.createWindow()
    .partitionBy(root.get("customer").get("id"))
    .orderBy(cb.asc(root.get("createdAt")))
    .frameRows(
        cb.frameUnboundedPreceding(),
        cb.frameCurrentRow()
    );
```

DBMSs vary in their support for `ROWS`, `RANGE`, `GROUPS`, and frame exclusion. Having a Hibernate Java method does not guarantee a given DBMS supports the exact syntax or semantics.

## 10. Extension: Filtered Aggregates

Some databases support:

```sql
SELECT customer_id,
       COUNT(*) FILTER (WHERE status = 'CONFIRMED')
FROM purchase_orders
GROUP BY customer_id;
```

In supporting releases, `HibernateCriteriaBuilder` has aggregate overloads taking a `JpaPredicate` filter:

```java
JpaPredicate confirmed = cb.equal(
    root.get("status"),
    OrderStatus.CONFIRMED
);

JpaExpression<Long> confirmedCount =
    cb.count(root.get("id"), confirmed);
```

Helpers like `functionAggregate` and `functionWithinGroup` express other aggregates. If you only need to count one status, standard JPA Criteria `WHERE` + `COUNT` can be simpler and more portable. FILTER is useful when you want multiple differently filtered aggregates in the same GROUP BY.

Never casually JOIN multiple collections and count: row multiplication can inflate counts. You may need `countDistinct` or pre-aggregation.

## 11. Extension: sql(pattern, type, arguments)

`HibernateCriteriaBuilder.sql(...)` embeds a native SQL expression template. Each `?` placeholder in the pattern is substituted with the passed expressions.

Example on PostgreSQL with the `unaccent` function installed:

```java
JpaExpression<String> unaccented = cb.sql(
    "unaccent(?)",
    String.class,
    customer.get("name")
);
```

This is a powerful API, yet **SQL/DBMS-dependent**. Do not use it if `cb.lower`, `cb.coalesce`, or `cb.function` already covers the requirement.

**Security:** the pattern must be a hardcoded string defined by the code—never concatenate function names, column names, or SQL fragments from untrusted input. Dynamic values use `ParameterExpression`/bound parameters; identifiers use an allowlist.

## 12. 6.3 Milestone: Converting an HQL SELECT to Criteria

Javadocs document the `HibernateCriteriaBuilder.createQuery(String hql, Class<T>)` overload as available since Hibernate **6.3**. It parses an HQL SELECT query into a Criteria tree.

```java
HibernateCriteriaBuilder cb =
    sessionFactory.getCriteriaBuilder();

JpaCriteriaQuery<PurchaseOrder> query =
    cb.createQuery(
        """
        select o
        from PurchaseOrder o
        where o.status = :status
        """,
        PurchaseOrder.class
    );

List<PurchaseOrder> orders =
    entityManager.createQuery(query)
        .setParameter("status", OrderStatus.CONFIRMED)
        .getResultList();
```

This feature fits when you already have a fixed HQL base query and want to use it as a starting point for Criteria. It **does not legitimize concatenating user input directly into HQL strings**. On Hibernate 6.2, this method signature does not exist yet.

## 13. 6.3 Milestone: CriteriaDefinition

`org.hibernate.query.criteria.CriteriaDefinition` is a DSL utility documented since Hibernate **6.3**.

```java
CriteriaDefinition<PurchaseOrder> definition =
    new CriteriaDefinition<>(
        sessionFactory,
        PurchaseOrder.class
    ) {{
        var order = from(PurchaseOrder.class);

        where(equal(
            order.get("status"),
            OrderStatus.CONFIRMED
        ));

        orderBy(desc(order.get("createdAt")));
    }};
```

The example uses double-brace initialization to illustrate the DSL. This is not a reason to create anonymous classes for every query. For per-request filters, constructing a fresh Criteria query is usually clearer and avoids shared mutable query state.

If a Criteria definition is cached, do not continue mutating `where`/`orderBy` on that same object concurrently from multiple threads.

## 14. 6.4 Milestone: JpaCriteriaQuery.createCountQuery()

`JpaCriteriaQuery<T>` provides `createCountQuery()`, marked **Since: 6.4** in Javadocs.

```java
JpaCriteriaQuery<PurchaseOrder> query =
    cb.createQuery(PurchaseOrder.class);

JpaRoot<PurchaseOrder> order =
    query.from(PurchaseOrder.class);

query.select(order)
     .where(cb.equal(
         order.get("status"),
         OrderStatus.CONFIRMED
     ));

JpaCriteriaQuery<Long> countQuery =
    query.createCountQuery();

Long total =
    entityManager.createQuery(countQuery)
        .getSingleResult();
```

This method helps reuse query structure when counting results, but you must still understand the **result grain**: a query with a one-to-many JOIN can produce multiple rows per root; `COUNT` of joined rows does not always equal the count of unique root entities.

For pagination:

- If the goal is counting root IDs, use a count query with accurate root semantics.
- With `GROUP BY`, `DISTINCT`, or projections, inspect the generated count query.
- With collection `JOIN FETCH`, do not mechanically carry fetch joins into the count query.
- Write integration tests with data containing multiple children per root.

If you are on Hibernate 6.3, write a separate Criteria COUNT query:

```java
CriteriaQuery<Long> count =
    cb.createQuery(Long.class);

Root<PurchaseOrder> root =
    count.from(PurchaseOrder.class);

count.select(cb.count(root));
count.where(cb.equal(
    root.get("status"),
    OrderStatus.CONFIRMED
));
```

## 15. CTEs and Derived Roots

Common Table Expressions (CTEs) use SQL `WITH`, for example:

```sql
WITH recent_orders AS (
    SELECT id, customer_id, total_amount
    FROM purchase_orders
    WHERE created_at >= :fromDate
)
SELECT customer_id, SUM(total_amount)
FROM recent_orders
GROUP BY customer_id;
```

Hibernate Criteria provides extension types like `JpaCteContainer`, `JpaCteCriteria`, and methods `with(...)` and `withRecursiveUnionAll(...)` in supporting versions.

A recursive CTE can traverse a tree:

```sql
WITH RECURSIVE tree AS (
    SELECT id, parent_id, 0 AS depth
    FROM categories
    WHERE id = :rootId
    UNION ALL
    SELECT c.id, c.parent_id, t.depth + 1
    FROM categories c
    JOIN tree t ON c.parent_id = t.id
)
SELECT id, depth FROM tree;
```

When building with Criteria, check generic types, CTE attribute definitions, and producer callbacks against Javadocs for your exact Hibernate release. Do not assume SQL features like `SEARCH`/`CYCLE` or materialization hints are supported across all DBMSs.

Hibernate also has extensions for derived roots/subqueries in `FROM`. For simple cases like "customer groups with 5 or more orders", standard Criteria `GROUP BY` + `HAVING` is usually easier to use than a derived root.

## 16. Set Operations: UNION, INTERSECT, EXCEPT

Set operators:

- `UNION` combines and deduplicates tuples.
- `UNION ALL` combines while keeping duplicate tuples.
- `INTERSECT` takes the intersection.
- `EXCEPT` takes values from the left set not present in the right set.

Hibernate Criteria example with two ID queries:

```java
JpaCriteriaQuery<Long> q1 =
    cb.createQuery(Long.class);
JpaRoot<PurchaseOrder> a =
    q1.from(PurchaseOrder.class);

q1.select(a.get("id")).where(cb.equal(
    a.get("status"),
    OrderStatus.CONFIRMED
));

JpaCriteriaQuery<Long> q2 =
    cb.createQuery(Long.class);
JpaRoot<PurchaseOrder> b =
    q2.from(PurchaseOrder.class);

q2.select(b.get("id")).where(cb.equal(
    b.get("status"),
    OrderStatus.CANCELLED
));

JpaCriteriaQuery<Long> combined =
    cb.unionAll(q1, q2);
```

This example illustrates the API; on a single status field, `WHERE status IN (...)` is usually simpler. Set operations shine when branches have different structures yet compatible result types.

Signatures and standardization of set operations change across Hibernate/Jakarta Persistence versions. SQL `INTERSECT ALL`/`EXCEPT ALL` may not be portable across DBMSs; check your Dialect.

## 17. Criteria INSERT Is a Hibernate Extension

Traditional JPA Criteria has SELECT, bulk UPDATE, and DELETE. `HibernateCriteriaBuilder` also adds:

```java
JpaCriteriaInsertValues<ArchivedOrder> values =
    cb.createCriteriaInsertValues(ArchivedOrder.class);

JpaCriteriaInsertSelect<ArchivedOrder> select =
    cb.createCriteriaInsertSelect(ArchivedOrder.class);
```

These two calls **only create mutation objects**; they do not yet specify target columns/values or the source SELECT.

SQL meaning:

```sql
INSERT INTO archived_orders (id, order_code)
VALUES (:id, :code);

INSERT INTO archived_orders (id, order_code)
SELECT id, order_code
FROM purchase_orders
WHERE status = 'CANCELLED';
```

Bulk Criteria INSERT is not a loop of `entityManager.persist`; it does not execute per-entity lifecycle callbacks or cascades. Just like bulk UPDATE/DELETE, the persistence context can retain stale entities, and `@Version` is not handled like dirty-checked managed updates. Ensure proper transactions, foreign keys, auditing, and cache synchronization.

## 18. 7.0 Milestone: Set-Returning Functions

Hibernate 7.0 onward provides helpers creating functions that return **multiple rows**, such as `setReturningFunction`, `generateSeries`, `unnestArray`, and `unnestCollection`, per the Javadocs of those overloads.

SQL example:

```sql
SELECT x
FROM generate_series(1, 10) AS x;
```

Hibernate 7.x API entry point:

```java
// Only on versions that provide this method:
var series = cb.generateSeries(1, 10);

// Use JpaSelectCriteria / JpaFrom.from or join
// accordingly to construct a complete SELECT.
```

This only shows **creating the expression**, not a complete executable query. A DBMS might not support `generate_series` or might need dialect translation. Do not copy this helper into Hibernate 6.6 expecting it to compile.

## 19. Version Matrix

| Hibernate Milestone | Notable Capabilities |
|---|---|
| 5.x | JPA Criteria and legacy Hibernate APIs; do not assume 6.x packages/signatures |
| **6.0** | `HibernateCriteriaBuilder` available from 6.0 |
| **6.3** | `createQuery(String, Class)` to parse HQL SELECT into Criteria; `CriteriaDefinition` |
| **6.4** | `JpaCriteriaQuery.createCountQuery()` |
| **6.5/6.6** | Window, CTE, aggregate, and set-operation APIs documented; verify individual overloads |
| **7.0+** | Set-returning function helpers, such as `generateSeries`, starting in 7.0 |

**These are major milestones, not an exhaustive list of every release feature.** An HQL/SQL feature may exist before a corresponding Criteria helper is added.

When upgrading, evaluate **Hibernate ORM**, **Jakarta Persistence**, **JDK**, **Spring Boot/Spring Data if used**, and **DBMS/Dialect** together. A Java API that compiles can still emit SQL unsupported by an older database engine.

## 20. `@Incubating` and Maintenance Cost

Many Hibernate extensions are annotated with `@Incubating` in Javadocs. This signals the API may evolve, not a promise that the feature will be removed.

Good practices:

- Document the minimum Hibernate version for each extension used.
- Confine extensions inside repositories/adapters instead of leaking Hibernate types into public application APIs.
- Avoid calling `internal` or SPI classes when public APIs have solutions.
- Build a fresh Criteria query per request if the query mutates.
- Write integration tests for DBMS-dependent methods and SQL.
- Review migration guides when upgrading minor/major versions, especially for incubating APIs.

Example business interface hiding Hibernate types:

```java
public interface OrderSearchRepository {
    List<OrderSummary> search(
        OrderSearch filter,
        int offset,
        int limit
    );
}
```

The internal implementation can use `HibernateCriteriaBuilder`, while services only see DTOs and business contracts.

## 21. Common Errors and How to Handle Them

| Symptom | Common Cause | Resolution |
|---|---|---|
| `createWindow()` not recognized | Variable typed as standard `CriteriaBuilder` or version lacks method | Use `HibernateCriteriaBuilder` on a compatible version |
| `createQuery(String, Class)` fails to compile | Hibernate earlier than 6.3 | Build standard Criteria, keep HQL, or upgrade |
| `createCountQuery()` fails to compile | `JpaCriteriaQuery` earlier than 6.4 | Write a separate count query |
| `generateSeries()` fails to compile | Hibernate 6.x lacks 7.0 helpers | Use another SQL/HQL approach or upgrade intentionally |
| Function exists in Criteria yet SQL errors | Dialect/DBMS does not support it | Check DB version, function registration, and SQL |
| Count wrong with collection JOIN | One root produces multiple SQL rows | `COUNT DISTINCT` root ID / EXISTS / separate count query |
| Pagination wrong with collection fetch | JOIN multiplies SQL rows | Page root IDs first then fetch graph |
| SQL template query has injection risk | Pattern built from untrusted input | Fixed pattern, bound parameters, allowlisted identifiers |
| Same query object modified across threads | Shared mutable Criteria tree | Build separate queries or immutable templates |
| Passes on H2, fails in production | SQL/dialect/locking differs by DBMS | Integration test on target DBMS |

Never use `distinct` as a blanket patch for every collection-JOIN query; SQL DISTINCT does not fix row multiplication, pagination cardinality, or multiple-bag fetching.

## 22. Testing and Inspecting SQL

In Spring Boot with Hibernate 6:

```properties
logging.level.org.hibernate.SQL=DEBUG
spring.jpa.properties.hibernate.generate_statistics=true
```

If bind tracing is needed:

```properties
logging.level.org.hibernate.orm.jdbc.bind=TRACE
```

TRACE can expose personal data or secrets; enable only under strict control.

Essential integration tests:

1. **Dynamic filters:** test no filters, multiple filters, nulls, empty intervals, and OR/AND conditions.
2. **Windows:** test multiple customers, tied timestamps, verify partition ordering and tie-breakers.
3. **Counts:** test one-to-many JOINs and DISTINCT; verify against actual root ID counts.
4. **CTEs/recursive CTEs:** test multi-level trees, cycle/depth limits, and DBMS support.
5. **Set operations:** test UNION vs. UNION ALL with duplicate values.
6. **Native SQL functions:** verify the function exists in the DB and handles nulls/types properly.
7. **Version upgrades:** re-run queries using `@Incubating` APIs and check whether generated SQL changed.

Measure query counts, JDBC rows returned, execution plans, memory, and hydration cost. A concise Criteria tree does not automatically mean optimal SQL.

## 23. Conclusion

**`HibernateCriteriaBuilder` extends JPA `CriteriaBuilder`**, fitting well when dynamic queries need advanced HQL features that your current standard JPA API cannot express cleanly.

- For standard searches, prefer standard `CriteriaBuilder`: filters, joins, exists, group by, and projections.
- For advanced requirements, consider Hibernate extensions: windows, filtered aggregates, CTEs, set operations, Criteria INSERT, and SQL expression templates.
- For each extension, verify the **exact method signature and version milestone**: 6.3 for HQL-to-Criteria, 6.4 for `createCountQuery()`, 7.0 for certain set-returning functions.
- Separate compile-time API compatibility from SQL dialect/database capabilities.
- Isolate vendor-specific code inside adapters, bind inputs safely, and test on the real DBMS.

### Version-Specific References

- [Jakarta Persistence Specification](https://jakarta.ee/specifications/persistence/) — standard Criteria.
- [HibernateCriteriaBuilder 6.0](https://docs.hibernate.org/orm/6.0/javadocs/org/hibernate/query/criteria/HibernateCriteriaBuilder.html) — initial extended API.
- [HibernateCriteriaBuilder 6.6](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/query/criteria/HibernateCriteriaBuilder.html) — methods in the 6.x line.
- [JpaCriteriaQuery 6.6](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/query/criteria/JpaCriteriaQuery.html) — `createCountQuery` and CTE query extensions.
- [CriteriaDefinition 6.6](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/query/criteria/CriteriaDefinition.html) — 6.3 milestone.
- [HibernateCriteriaBuilder 7.1](https://docs.hibernate.org/orm/7.1/javadocs/org/hibernate/query/criteria/HibernateCriteriaBuilder.html) — set-returning functions from 7.0.
- [Hibernate HQL Reference 6.6](https://docs.hibernate.org/orm/6.6/querylanguage/html_single/) — windows, CTEs, set operators, functions.
- [Hibernate User Guide 6.6](https://docs.hibernate.org/orm/6.6/userguide/html_single/) — Criteria, mappings, SQL, and performance.

Never cite `/current/` Javadocs as proof that a method exists in an older Hibernate release; always read docs for the exact artifact version deployed.
