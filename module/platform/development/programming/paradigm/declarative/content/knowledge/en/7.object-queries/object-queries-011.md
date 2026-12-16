# Choosing Query APIs by Control Level and Maintainability

In object-oriented applications, data is typically represented as objects such as `Customer`, `Order`, `Product`, or `Invoice`. When searching, filtering, joining, sorting, and aggregating objects, multiple expression options exist: calling repository methods, writing JPQL, building Criteria API queries, using a query DSL, writing SQL directly, or processing collections with Java Streams.

Each API strikes a different balance between **query control** and **maintainability**. APIs closer to the application's data model tend to be easier to read and reuse for common business cases. APIs closer to SQL allow leveraging full DBMS capabilities and tighter control over data plans. There is no single best API for all scenarios: the choice depends on query complexity, condition dynamism, performance requirements, portability, testability, and team familiarity.

Equally critical is choosing where the query executes. Java Streams suit data already resident in memory; SQL and ORM APIs fit when the database should filter, join, paginate, or aggregate data. Loading hundreds of thousands of rows into the application before filtering produces a concise Stream pipeline that is still memory-heavy and far slower than pushing the query down to the database.

## 1. Two Questions Before Choosing an API

### Where Does the Query Run?

Identify where the data lives at query time:

- **In memory:** collections or object graphs already loaded into the JVM. Java Streams can filter, transform, and aggregate those elements.
- **In the database:** data still resides in the database. SQL, JPQL, Criteria API, Query DSLs, or repositories describe the query for the database to process close to storage.
- **Across multiple sources:** coordinating data from databases, services, caches, or files. Query each source with an appropriate API and combine in an application layer, or use dedicated integration platforms at larger scale.

Execution location determines network transfer volume, application memory, index utilization, transactions, and optimization options. A `.filter(...)` step on a Java Stream does not automatically turn into a database `WHERE` clause.

For instance, if `orders` is already a `List<Order>` in memory, we can write:

```java
List<Order> recentPaid = orders.stream()
    .filter(order -> order.status() == Status.PAID)
    .filter(order -> !order.createdAt().isBefore(cutoff))
    .toList();
```

However, if `orders` represents millions of database rows, loading all of them just to filter in memory is usually a poor design. Let the database evaluate the conditions and return only needed rows.

### Is the Query Simple or Dynamic and Complex?

A query may be:

- Fixed conditions easily expressed by a method name.
- Several optional filters driven by a search screen.
- Multiple joins, subqueries, aggregates, window functions, or CTEs.
- A reporting query requiring projections, pagination, and deterministic sorting.
- A query relying on dialect or vendor-specific database features.

The more dynamic or complex the query, the more expressive the API must be without sacrificing readability. A repository method name is convenient for short queries, yet becomes an unmaintainable long chain of keywords as conditions grow. Conversely, explicit SQL is powerful yet can scatter query logic unless organized inside a dedicated module.

## 2. Common Tiers of Query APIs

The table below provides a map. Specific technologies differ in syntax and features, yet generally fall into these categories.

| API | Control Level | Maintainability Strengths | Common Limitations |
|---|---|---|---|
| Repository method derivation | Low to medium | Concise, close to domain vocabulary, easy to reuse | Long method names with many conditions; awkward for complex queries |
| Query by Example | Low | Fast for simple object-template searches | Limited for complex `OR`s, joins, aggregates, and deep custom predicates |
| JPQL/HQL | Medium | Queries over entities and object attributes; fairly readable | ORM-dependent; does not directly express all SQL features |
| Criteria API / Specification | Medium to high | Structured dynamic condition composition; fits optional filters | Verbose, easily fragmented into many tiny classes that are hard to trace |
| Typed Query DSL | High | Fluent API, reusable predicates, refactor-friendly | Requires code-gen/libraries; team must learn the DSL |
| Native SQL / JDBC | Very high | Full control over SQL, projections, hints, and DB features | Coupled to schema/dialect; team manages more result mapping and maintenance |
| Java Stream | High in memory | Expressive collection-transformation pipelines | Does not replace database queries; operates only on data already in the JVM |

Control level here refers to control over query expressions, projections, joins, database features, and data access patterns. Higher control does not mean an API is automatically faster. The database still chooses execution plans, which must be measured empirically.

## 3. Repository Method Derivation: Strong Choice for Common Queries

The repository is the data-access boundary. With frameworks like Spring Data, methods are declared following naming conventions and the framework derives the corresponding query.

```java
public interface OrderRepository extends
        JpaRepository<Order, Long>, JpaSpecificationExecutor<Order> {
    List<Order> findByCustomerIdAndStatus(
        Long customerId,
        OrderStatus status
    );

    Page<Order> findByStatusAndCreatedAtAfter(
        OrderStatus status,
        Instant cutoff,
        Pageable pageable
    );
}
```

Readers immediately see query intent in the method name. The repository hides SQL/JPQL construction, parameter binding, and result mapping into entities. This is a practical abstraction for CRUD operations and simple, stable conditions.

### When to Use It?

- Conditions are few and rarely change.
- Queries return entities or straightforward projections.
- Method names clearly convey business intent.
- The team wants standardized data access through repositories.

### When Do Method Names Become a Problem?

A query searching orders by status, customer, date range, total amount, delivery region, sorting, and multiple `OR` branches creates a massive name. Long names make it hard for readers to discern condition grouping, reuse partial predicates, or add optional filters.

Avoid creating dozens of method overloads to cover every filter combination. When queries involve multiple branches or dynamic conditions, switching to `Specification`, Criteria API, a Query DSL, or an explicitly named query is usually more maintainable.

## 4. Query by Example: Searching by Object Template

Query by Example (QBE) lets you construct a probe object and find records whose attributes match according to a matcher configuration. Spring Data example:

```java
Customer probe = new Customer();
probe.setCity("Da Nang");
probe.setStatus(CustomerStatus.ACTIVE);

ExampleMatcher matcher = ExampleMatcher.matching()
    .withIgnoreNullValues()
    .withStringMatcher(ExampleMatcher.StringMatcher.CONTAINING)
    .withIgnoreCase();

Example<Customer> example = Example.of(probe, matcher);
List<Customer> matches = customerRepository.findAll(example);
```

The probe expresses desired values. Matcher settings govern string matching and how `null` properties behave. This fits simple search forms with optional fields.

QBE has limitations: it is not a general query language. Conditions like `amount > x`, nested `OR`s, multi-relationship joins, aggregates, subqueries, or complex logic usually do not fit well. Also distinguish "null property means skip condition" from "match records where column is actually `NULL`"; those are distinct requirements.

## 5. JPQL/HQL: Querying on the Object Model

JPQL (Jakarta Persistence Query Language) queries entities and their attributes rather than physical tables and columns. HQL is Hibernate's query language, sharing much with JPQL and adding version-dependent extensions.

Example:

```java
String jpql = """
    select o
    from Order o
    where o.customer.id = :customerId
      and o.status = :status
      and o.createdAt >= :cutoff
    order by o.createdAt desc, o.id desc
    """;

List<Order> result = entityManager.createQuery(jpql, Order.class)
    .setParameter("customerId", customerId)
    .setParameter("status", OrderStatus.PAID)
    .setParameter("cutoff", cutoff)
    .getResultList();
```

JPQL references `Order`, `customer`, `status`, and `createdAt` from the entity model. The ORM translates the query into database-specific SQL. Authors need not couple queries directly to physical table or column names.

### Advantages

- Queries stay close to the object model and entity relationships.
- Can return entities or projections.
- ORM manages mapping and parameter binding.
- Fairly readable for moderately structured queries.

### Limitations

- Not all SQL features exist in standard JPQL.
- Complex queries may require native SQL or provider-specific extensions.
- Requires understanding fetch strategies, lazy loading, persistence contexts, and actual SQL counts.
- Entity-returning queries may fetch more data than screens need.

JPQL abstracts physical schemas, yet does not remove the need to understand SQL. Inspect generated SQL, query counts, returned row counts, and execution plans when tuning performance.

## 6. Criteria API and Specification: Constructing Dynamic Queries

When filters depend on user input, we often do not know upfront which predicates apply. The Criteria API builds queries from objects representing roots, paths, predicates, joins, ordering, and selections.

Example order search query with optional filters:

```java
CriteriaBuilder cb = entityManager.getCriteriaBuilder();
CriteriaQuery<Order> cq = cb.createQuery(Order.class);
Root<Order> order = cq.from(Order.class);

List<Predicate> predicates = new ArrayList<>();

if (customerId != null) {
    predicates.add(cb.equal(
        order.get("customer").get("id"), customerId
    ));
}

if (status != null) {
    predicates.add(cb.equal(order.get("status"), status));
}

if (from != null) {
    predicates.add(cb.greaterThanOrEqualTo(
        order.get("createdAt"), from
    ));
}

cq.select(order)
  .where(predicates.toArray(Predicate[]::new))
  .orderBy(cb.desc(order.get("createdAt")), cb.desc(order.get("id")));

List<Order> result = entityManager.createQuery(cq).getResultList();
```

A condition is added only when its parameter has a value. This avoids duplicating nearly identical queries per filter combination.

### Type Safety of the Criteria API

The snippet above uses string attribute names (`"status"`, `"createdAt"`), meaning typos surface only at runtime. The JPA static metamodel provides typed attribute references:

```java
predicates.add(cb.equal(order.get(Order_.status), status));
```

Metamodels are typically generated during build time. They catch attribute mismatches at compile time and assist refactoring. Even so, the Criteria API can become verbose and hard to follow when combining numerous joins, subqueries, and conditional branches.

### Specifications for Reusing Predicates

With Spring Data JPA, `Specification<T>` encapsulates individual conditions for composition via `and` or `or`:

```java
public final class OrderSpecifications {
    public static Specification<Order> hasStatus(OrderStatus status) {
        return (root, query, cb) ->
            status == null ? cb.conjunction()
                           : cb.equal(root.get(Order_.status), status);
    }

    public static Specification<Order> belongsTo(Long customerId) {
        return (root, query, cb) ->
            customerId == null ? cb.conjunction()
                               : cb.equal(root.get(Order_.customer).get(Customer_.id), customerId);
    }
}
```

At call sites:

```java
Specification<Order> spec = Specification
    .where(OrderSpecifications.hasStatus(status))
    .and(OrderSpecifications.belongsTo(customerId));

Page<Order> page = orderRepository.findAll(spec, pageable);
```

Each specification expresses a named, reusable rule. Still, avoid splitting queries into excessive micro-specifications merely for hypothetical reuse. If reading a query means jumping across a long chain of hard-to-trace classes, group related conditions into a cohesive unit.

### When Are Criteria/Specifications Appropriate?

- Filters have many optional parameters.
- Multiple screens share business predicates.
- Predicates must be composed with `AND`/`OR` logic.
- You want to remain within the ORM model without manually concatenating JPQL strings.

If a query demands advanced SQL features, complex projections, or specialized tuning, the Criteria API may add complexity without commensurate benefit.

## 7. Query DSLs: Expressing Queries with Structured Fluent APIs

A Query DSL is a domain-specific query language exposed via an API or dedicated syntax. In Java, libraries like Querydsl or jOOQ provide typed query expressions, typically offering better autocompletion and refactoring than string concatenation.

### Querydsl Illustration

With Q-types generated from entities, a query can look like:

```java
QOrder order = QOrder.order;

List<Order> result = queryFactory
    .selectFrom(order)
    .where(
        order.status.eq(OrderStatus.PAID),
        customerId == null ? null : order.customer.id.eq(customerId),
        cutoff == null ? null : order.createdAt.goe(cutoff)
    )
    .orderBy(order.createdAt.desc(), order.id.desc())
    .fetch();
```

The snippet shows composing predicates and optional conditions. Exact syntax depends on Querydsl version and integration.

### jOOQ Illustration

jOOQ models SQL as a typed DSL, usually backed by code generation from the database schema:

```java
var result = dsl
    .select(ORDERS.ID, ORDERS.STATUS, ORDERS.CREATED_AT)
    .from(ORDERS)
    .where(ORDERS.STATUS.eq("PAID"))
    .and(ORDERS.CREATED_AT.ge(cutoff))
    .orderBy(ORDERS.CREATED_AT.desc(), ORDERS.ID.desc())
    .fetch();
```

jOOQ sits closer to SQL than JPQL and can express many database-specific features. In return, the generated model and code-generation step must stay aligned with schema changes.

### Strengths and Costs

Typed DSLs catch many column-name, data-type, and operator errors at compile time. Expressions can be extracted into functions, reused, and composed. Fluent syntax is generally easier to read than the Criteria API for complex queries.

Costs include library dependencies, code-generation pipelines, DSL learning curve, and degree of database coupling. An overly abstracted or heavily wrapped DSL can also obscure the underlying SQL. Preserve visibility into generated queries and inspect execution plans.

## 8. Native SQL and JDBC: Direct Control

When vendor-specific features, complex reporting queries, or deep optimization are required, native SQL can be the right choice.

```java
String sql = """
    select customer_id, sum(total_amount) as revenue
    from orders
    where status = ?
      and created_at >= ?
    group by customer_id
    having sum(total_amount) >= ?
    order by revenue desc, customer_id
    """;

List<CustomerRevenue> rows = jdbcTemplate.query(
    sql,
    (rs, rowNum) -> new CustomerRevenue(
        rs.getLong("customer_id"),
        rs.getBigDecimal("revenue")
    ),
    "PAID",
    Timestamp.from(cutoff),
    minimumRevenue
);
```

SQL gives direct control over joins, CTEs, window functions, aggregates, projections, and DBMS features. JDBC or data-access libraries map rows to DTOs as specified by the application.

### When Is Native SQL a Reasonable Choice?

- Queries use heavy aggregations or window functions.
- Recursive CTEs, JSON operators, full-text search, or database-specific features are needed.
- Precise projection control is needed to avoid hydrating large entity graphs.
- Measured, verified hints or specialized tuning syntax are needed.
- Queries are stable, performance-critical, and demand exact SQL visibility.

### Costs to Manage

- Table/column names and dialects couple tightly to schema/DBMS.
- Row-to-DTO/entity mapping is maintained by the team.
- Schema migrations can break native queries if tests are missing.
- Queries may bypass ORM conveniences like dirty checking or automatic filters, depending on integration.

Native SQL is not inherently unmaintainable. A well-named, parameterized SQL query with a compact projection and solid integration tests can be clearer than a sprawling Criteria API builder. The key is isolating SQL in the right module, managing dialects, and keeping it synchronized with schema migrations.

### Securing Dynamic Queries

Input values must be bound via parameters. Never concatenate user-supplied strings directly into SQL. Parameters generally cannot replace table names, column names, or `ORDER BY` keywords; when dynamic sort columns are needed, use an allowlist mapping UI choices to fixed SQL expressions.

```java
Map<String, String> allowedSorts = Map.of(
    "created", "created_at",
    "revenue", "total_amount"
);

String sortColumn = allowedSorts.get(requestedSort);
if (sortColumn == null) {
    throw new IllegalArgumentException("Unsupported sort field");
}
```

Then interpolate only the allowlisted column name while keeping all filter values parameterized. Enforce page-size caps and tenant/user authorization checks as well.

## 9. Java Streams: Querying Data Already in Memory

Java Streams excel at expressing transformations over collections:

```java
Map<OrderStatus, Long> counts = loadedOrders.stream()
    .filter(order -> order.createdAt().isAfter(cutoff))
    .collect(Collectors.groupingBy(
        Order::status,
        Collectors.counting()
    ));
```

Streams do not query databases by themselves. If `loadedOrders` is a loaded collection, every element is already in the JVM. This makes sense for small datasets, caches, or data already fetched for another step.

### When Not to Use Streams Instead of SQL

Suppose a database holds one million orders while the UI needs a customer's 20 most recent orders. Fetching a million rows and calling `.filter(...).sorted(...).limit(20)` wastes network bandwidth and memory. SQL can apply `WHERE`, `ORDER BY`, and `LIMIT` inside the database while utilizing appropriate indexes.

Push filtering, joining, pagination, and aggregation down to the database whenever data lives there and the engine handles them efficiently. Use Streams afterward on appropriately sized result sets for pure business logic or transformations awkward to express in query APIs.

### Streams Over ORM Results and Lazy Loading

Some ORM APIs return database-backed `Stream`s or cursors. This differs from `collection.stream()` over in-memory lists. Cursor-style streams can hold database connections, statements, result sets, or transactions open during traversal. Close streams properly, bound transactions appropriately, and do not let streams outlive their persistence context.

If each element in a stream accesses an unloaded lazy relationship, the ORM can emit extra queries per element—the N+1 phenomenon. Address this with projections, suitable fetch strategies, batch fetching, or deliberate join queries. Avoid casually adding collection fetch joins to paginated queries because joining collections multiplies rows and conflicts with page limits.

## 10. Projections, Pagination, and Performance Are Part of API Selection

### Fetch Only Needed Data

If a screen needs only customer ID, name, and total revenue, loading full entities with relationships is unnecessary. Projections or DTOs cut data transfer and prevent unintended lazy loading.

JPQL can build DTO projections:

```java
select new com.example.CustomerRevenue(
    o.customer.id,
    o.customer.name,
    sum(o.totalAmount)
)
from Order o
where o.status = :status
group by o.customer.id, o.customer.name
```

Native SQL/JDBC can also map results directly into DTOs. The choice depends on query complexity and mapping needs.

### Pagination Requires Deterministic Ordering

Offset pagination needs deterministic ordering. Sorting solely by timestamp allows rows sharing timestamps to shift positions between pages. Adding a unique tie-breaker key stabilizes ordering:

```sql
ORDER BY created_at DESC, order_id DESC
```

For very large or rapidly changing datasets, keyset pagination (seek pagination) can outperform offset pagination. Repository APIs, JPQL, Query DSLs, and native SQL support different pagination styles with varying syntax and control levels.

### Measure Queries Instead of Measuring Code Brevity

Evaluate at minimum:

- SQL statements issued per request.
- Rows scanned and returned.
- Network data volume.
- Database execution time and application mapping time.
- Lazy-load frequency and N+1 occurrences.
- Execution plans, indexes, and cardinality estimates.
- Memory footprint, connection hold times, and transaction durations.

A one-line repository method can trigger hundreds of SQL statements. A longer native query might read a tiny projection cleanly. Judge by runtime behavior to see true cost.

## 11. Situation-Based API Selection Matrix

| Situation | Usually Suitable API | Rationale |
|---|---|---|
| Finding entities by one or two fixed fields | Repository derivation | Short, readable method names |
| Search form with a few optional fields | Specification/Criteria or Query DSL | Composes predicates dynamically by parameter |
| Entity query with moderate joins | JPQL/HQL | Close to object model; avoids hardcoding table names |
| Many dynamic conditions needing a type-safe fluent API | Querydsl or equivalent DSL | Easy to extract and reuse expressions |
| Reporting with aggregates, window functions, or DB features | Native SQL or jOOQ | Fine control over projections and SQL features |
| Simple search matching fields of a sample object | Query by Example | Minimal boilerplate for basic filters |
| Filtering/transforming small sets already in the JVM | Java Stream | Suited for in-memory processing |
| Computing across millions of rows in the database | SQL/JPQL/DSL executed in DB | Minimizes transfer and leverages engine/indexes |

This matrix is a starting point. If a team has standardized around a query library and operates it proficiently, consistent usage lowers maintenance cost. However, do not force every query into one API if doing so cripples expressiveness or makes performance hard to control.

## 12. Workflow for Choosing and Organizing Query Code

### Step 1: State Business Intent

Specify the result set, conditions, ordering, pagination, projection, and null handling. Clarify whether the data lives in the database or already resides in memory.

### Step 2: Pick the Simplest Abstraction Meeting Requirements

For basic CRUD queries, repository methods usually suffice. For optional filters, use Specifications/Criteria or a Query DSL. For complex queries or vendor features, consider extended JPQL, jOOQ, or native SQL. For data already inside the JVM, use Streams.

### Step 3: Place Queries at the Data Access Boundary

Do not scatter SQL/JPQL across controllers or UI code. Centralize queries inside repositories, query objects, or dedicated modules. Name methods after business intent like `findOverdueOrders` or `calculateRevenueByRegion` rather than vague names like `getData`.

### Step 4: Choose Projections and Fetch Strategies

Fetch only needed fields. Specify which associations to fetch eagerly, which remain lazy, and how N+1 is prevented. Watch out for collection joins combined with pagination.

### Step 5: Test Semantics

Test empty datasets, nulls, duplicates, time boundaries, tenant scoping, `OR` logic, ordering, and pagination. For ORMs, run integration tests against a compatible database to verify actual SQL and mappings.

### Step 6: Measure Performance and Keep Evidence

Record query counts, execution plans, rows read, latency, and memory on representative data. Whenever changing APIs or rewriting queries, compare outputs and before/after metrics. Never optimize merely because code looks shorter or an API seems newer.

### Step 7: Manage Schema and Versions

Keep native SQL, code generation, and metamodels updated alongside schema migrations. Add integration tests to catch broken queries when renaming columns, altering types, or upgrading databases. If supporting multiple DBMSs, test every target dialect instead of assuming equivalent syntax.

## 13. Common Misconceptions

**"Using an ORM means you don't need to know SQL."** False. ORMs handle object mapping and query management, yet generated SQL still governs performance and database behavior.

**"Repository methods are always the easiest to maintain."** False. Long method names encoding many filter combinations can be harder to read than a structured Specification or Query DSL.

**"The Criteria API is always type-safe."** Not entirely. String-based attribute access can still fail at runtime; the static metamodel adds compile-time checks.

**"Java Streams can replace WHERE and JOIN."** Not when data resides in the database. Streams process whatever data source they are handed; they do not push filters down to the database.

**"Native SQL is always hard to maintain."** False. Named, parameterized SQL with clean projections and solid tests can be far clearer than an over-engineered query builder.

**"A type-safe query API guarantees fast queries."** False. Type safety catches structural bugs at compile time; it does not ensure good indexes, selectivity, or execution plans.

**"Loading full entities is always more convenient than DTOs."** False. Loading full object graphs increases data transfer, memory usage, and lazy queries. Projections usually fit reports and partial-field screens better.

## 14. Check Your Understanding

1. Why is a Java Stream pipeline filtering one million loaded orders usually worse than an SQL query with `WHERE` and `ORDER BY`?
2. When does repository method derivation become hard to maintain? Which APIs can replace it?
3. How does JPQL differ from SQL in referencing entities, attributes, and tables/columns?
4. What problem do Criteria API and Specifications solve when filters are optional?
5. What advantages does a typed Query DSL offer over concatenating SQL or JPQL strings? What costs must be accepted?
6. When is native SQL/JDBC a sensible choice even when an application uses an ORM?
7. Why do projections and fetch strategies affect row counts, query counts, and memory?
8. Why do paginated queries need deterministic ordering and a unique tie-breaker criterion?
9. If a query API looks readable yet produces N+1 queries, what should you inspect before changing it?

Choosing a query API is an architectural decision about boundaries between domain models, application code, and data engines. Use simple APIs for simple queries, dynamic composable tools for dynamic filters, and SQL/DSLs close to the database when deep query control is needed. Regardless of choice, verify the actual data read, executed SQL, result ordering, transactions, and operational cost.
