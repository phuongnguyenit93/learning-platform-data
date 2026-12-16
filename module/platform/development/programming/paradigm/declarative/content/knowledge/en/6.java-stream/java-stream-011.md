# Distinguishing In-Memory Streams from Queries Pushed Down to the Database

Java Streams and database queries can both be written as a chain of filtering, transformation, sorting, and aggregation operations. On the surface, the two styles can look quite similar, yet where the operations execute is fundamentally different.

When calling stream() on an existing Java Collection, the pipeline executes inside the JVM and processes objects in that collection. When writing JPQL, Criteria, Querydsl, or a jOOQ query, the library builds a query description to translate into SQL; the DBMS executes most of the filtering, joining, grouping, and aggregation over data stored in the database.

This is a critical distinction in application design: **Java Stream is an API for processing data in Java; query pushdown is delegating operations to the DBMS so the DBMS processes close to where data lives.** A Stream can read data from a database incrementally, yet that does not automatically translate filter or map lambdas into SQL.

## 1. Two Distinct Execution Locations

### Stream over a Collection: Processing in the JVM

Suppose a repository returns a list of orders:

~~~java
List<Order> allOrders = orderRepository.findAll();

List<Order> paidOrders = allOrders.stream()
    .filter(order -> order.getStatus() == OrderStatus.PAID)
    .filter(order -> !order.getCreatedAt().isBefore(cutoff))
    .collect(Collectors.toList());
~~~

In this example, findAll() already queried the database and returned the list to the application. When stream() is called, the pipeline's source is an in-memory list. The filter operations run inside the JVM on each Order object; the DBMS receives neither the status condition nor the cutoff condition from those two lambdas.

If the table holds millions of orders, the application may have to read and instantiate huge numbers of entities only to retain a small subset. The cost includes network data transfer, Java object allocation, heap usage, garbage collection, and JVM filtering time.

### Query Pushdown: Letting the DBMS Evaluate Conditions

If conditions can be expressed in a query, send them to the database. With Spring Data JPA, you can use a derived query method:

~~~java
List<Order> findByStatusAndCreatedAtGreaterThanEqual(
    OrderStatus status,
    Instant cutoff
);
~~~

Spring Data JPA generates the corresponding query; status and timestamp predicates execute in the DBMS. The application receives only matching rows. The method name here illustrates Spring Data JPA's derived query naming convention.

For aggregation, grouping and summing can both be expressed in JPQL:

~~~java
@Query("""
    select new com.example.dto.CustomerTotal(
        o.customer.id, sum(o.amount)
    )
    from Order o
    where o.status = :status
      and o.createdAt >= :cutoff
    group by o.customer.id
    having sum(o.amount) >= :minimum
    """)
List<CustomerTotal> summarize(
    @Param("status") OrderStatus status,
    @Param("cutoff") Instant cutoff,
    @Param("minimum") BigDecimal minimum
);
~~~

This is JPQL in Spring Data JPA, not raw SQL: it uses Java entity and property names. The JPA provider translates the query into SQL suited to the target DBMS. The query returns only the required aggregated values rather than loading every order and grouping in Java. The CustomerTotal class must have a constructor matching the arguments in the new expression.

## 2. Why the Name "Stream" Easily Causes Confusion

Two distinct meanings are often conflated:

- **Stream processing in Java:** processing elements through a pipeline in the JVM.
- **Streaming rows from a database:** reading query results in chunks or via a cursor to reduce how much data must be held in application memory at once.

A query can be pre-filtered by the DBMS, and then the driver streams results back in batches for Java to process further. In that setup, both happen at once: query predicates run in the DBMS; lambda processing runs in the JVM.

For example, a repository may declare:

~~~java
@Query("select o from Order o where o.status = :status")
Stream<Order> streamByStatus(@Param("status") OrderStatus status);
~~~

The status condition is described in JPQL and translated by the JPA provider into a DBMS query. Stream<Order> is how the application consumes results. If the application subsequently calls filter on this Stream, the Java predicate generally runs on the JVM side as each element is read from the result source.

Do not infer that receiving Stream<T> means the DBMS executes every Stream operation. Nor assume every provider uses a true database cursor or row-by-row streaming. For instance, Jakarta Persistence's Query.getResultStream() lets providers supply their own implementation; the API's default implementation may simply fall back to getResultList().stream(). Check the documentation of your provider, driver, and version.

## 3. Comparing Execution Boundaries

| Pattern | Where Filtering/Transformation Executes | Data Transferred to Application |
|---|---|---|
| findAll().stream().filter(...) | Filter runs in the JVM after findAll returns results. | Potentially every entity in the table. |
| findByStatus(...).stream() | Status predicate runs in the DBMS; subsequent Stream processing runs in the JVM. | Matching rows, potentially streamed in batches if supported by provider. |
| JPQL/Criteria with WHERE, GROUP BY, SUM | DBMS executes predicates and aggregations per generated SQL. | Potentially only selected columns or summary DTOs. |
| Querydsl/jOOQ query with predicates and grouping | Query provider translates query expressions to SQL; DBMS executes. | Result set already filtered or aggregated by DBMS. |
| Stream over an already-loaded DTO list | Entire pipeline runs in the JVM. | DTO list already residing on the heap. |

The distinction does not lie in whether the syntax contains filter(), map(), or groupBy(). Identify whether the API builds a Java pipeline or a query expression that the provider can translate to SQL.

## 4. Java Streams Are Not Automatically Translated to SQL

A Java lambda is a function object executing in the JVM. A query library cannot arbitrarily convert every lambda into equivalent SQL, because a function body may contain:

- Arbitrary method calls on entities or services.
- Reads of local variables, application state, clocks, or configuration.
- External API calls, logging, or state mutations.
- Java libraries with no SQL equivalent.
- Exceptions or reliance on Java evaluation order.

Query DSLs typically construct structured expressions (an expression tree or query model) so the provider knows which column, operator, comparison, and table join are involved. Java Streams typically accept Predicate<T> or Function<T, R> for direct execution; they do not provide a general relational query representation for a DBMS.

Example with Java Stream:

~~~java
orders.stream()
    .filter(order -> customPricingService.isEligible(order))
    .map(order -> calculateDiscount(order, currentUser))
    .collect(Collectors.toList());
~~~

These functions may depend on a service and currentUser. You cannot assume the JPA provider will convert them into SQL WHERE or SELECT clauses.

If conditions can be expressed using data fields and operators, put them in the query:

~~~java
@Query("""
    select o
    from Order o
    where o.status = :status
      and o.totalAmount >= :minimum
    """)
List<Order> findEligibleOrders(
    @Param("status") OrderStatus status,
    @Param("minimum") BigDecimal minimum
);
~~~

Then use Java only for business logic that genuinely belongs in the application.

## 5. How Query Pushdown Works Through a Provider

In a Java application using an ORM or query DSL, the flow typically follows these steps:

~~~text
Query code in Java
(JPQL / Criteria / Querydsl / jOOQ)
              |
              v
     Query provider / ORM
  parses expressions, maps entities
              |
              v
        Generated SQL
              |
              v
     DBMS query optimizer
 picks scan, join, filter, aggregate
              |
              v
     DBMS query executor
              |
              v
  JDBC driver transfers results
              |
              v
    Java receives entity / DTO
~~~

The provider does not translate arbitrary Java code into SQL. It only translates supported query constructs and functions according to the specific query language, dialect, and version. An untranslatable expression may throw an error at query creation time, or fall back to client-side evaluation in certain frameworks and versions. Do not rely on implicit client evaluation because it can load far more data than intended.

For example, JPQL:

~~~sql
select o
from Order o
where o.status = :status
  and o.createdAt >= :cutoff
~~~

is mapped by the provider into SQL based on table names, column names, types, and dialect. The actual SQL can differ across PostgreSQL, MySQL, SQL Server, or other DBMS engines.

With jOOQ, the author works with a DSL structurally closer to SQL and jOOQ generates SQL for the configured dialect. With JPA Criteria or Querydsl JPA, expressions are translated according to the JPA model. Despite differing tools, the rule remains: query expressions must stay in a form the provider understands so they can be pushed down to the DBMS.

## 6. Operations Worth Pushing Down to the Database

A DBMS is built to work with relational data, indexes, statistics, and database buffer memory. The following operations usually benefit from executing close to the data:

- **Filter:** fetch only matching rows, reducing data sent to the JVM.
- **Projection:** select only needed columns instead of loading full entities.
- **Join:** combine tables in the DBMS, where the optimizer can choose join algorithms and join order.
- **Group and aggregate:** compute COUNT, SUM, AVG, MIN, and MAX in the DBMS to return fewer rows.
- **Sort and pagination:** sort, limit, and paginate at the data source in the requested order.
- **Existence check:** use EXISTS or equivalent instead of loading an entire list merely to test if any element exists.

For example, if you only need to know whether any overdue order exists, do not load all orders:

~~~sql
SELECT EXISTS (
    SELECT 1
    FROM orders
    WHERE status = 'OPEN'
      AND due_at < CURRENT_TIMESTAMP
);
~~~

Or use a repository method returning boolean/exists if the framework supports it and generates an appropriate query.

### Projection Avoids Loading Unnecessary Entities

If a report only needs customer ID and total amount, returning a DTO or scalar projection is usually leaner than loading full entities along with relationships. It reduces network traffic, object allocations, and the risk of triggering unintended lazy loading.

However, projections must preserve data types and aggregation semantics. For example, SUM over a decimal column might return a type different from the declared Java field type; verify JPQL, JDBC, and provider rules.

## 7. When Should Processing Happen in Java Streams?

Not every transformation belongs in the DBMS. Processing in the JVM makes sense when:

- The dataset is already small and already loaded for another purpose.
- Logic relies on Java services, libraries, or algorithms that cannot be expressed in SQL.
- Results from multiple sources outside the same DBMS must be combined.
- The data to process is an already-established, reusable snapshot.
- Processing is business post-processing after the DBMS has appropriately filtered and projected data.
- The cost of translating or writing complex queries exceeds measurable benefits.

For example, after the DBMS returns a filtered DTO list, Java can format display labels, apply presentation rules, or merge with data from another API.

A hybrid design often makes sense:

1. Use queries to filter, join, group, or aggregate large data in the DBMS.
2. Fetch only required columns or DTOs.
3. Use Java Streams for post-processing rules that cannot or should not be translated.
4. Measure DBMS time, data transfer, object mapping, and JVM processing together.

## 8. Semantic Differences to Watch Out For

Moving a filter or aggregate from Java to SQL does not always preserve identical results. Java and SQL follow different rules; verify before pushing down.

### NULL and Missing Values

In Java, a boolean expression can encounter null if using Boolean instead of boolean, causing NullPointerException on unboxing. In SQL, NULL participates in three-valued logic: TRUE, FALSE, and UNKNOWN. WHERE only keeps rows evaluating to TRUE.

For example, the SQL condition:

~~~sql
WHERE status <> 'CANCELLED'
~~~

will not select rows where status is NULL, because the expression evaluates to UNKNOWN. A Java predicate might be written differently and treat nulls differently. Define explicitly whether missing data should be included.

### String Comparison and Collations

Java String.equals typically compares exact character content and is case-sensitive. SQL depends on column or expression collation; a collation may be case-insensitive or accent-insensitive. Moving a filter from Java to SQL can therefore alter the result set.

### Time and Time Zones

Java has Instant, LocalDate, LocalDateTime, and OffsetDateTime with distinct semantics. DBMS engines also have their own timestamp types and time-zone conversion rules. When pushing time conditions down to the DBMS, align storage types, time zones, and conversion behavior.

### Arithmetic and Precision

BigDecimal and double in Java versus DECIMAL/NUMERIC and FLOAT in a DBMS have different precision, rounding, and result-type rules. SUM or division in SQL can yield a different type or value than Java arithmetic unless types are controlled.

### Duplicates and Ordering

SQL typically retains duplicate rows under bag semantics unless DISTINCT is used; Java Streams also keep source elements, whereas collectors or Sets may deduplicate via equals/hashCode. SQL ordering is not guaranteed without ORDER BY; Java Streams may have encounter order depending on the source. When moving sort or distinct, check ordering contracts and duplicate definitions.

### Clock Functions and Changing Data

CURRENT_TIMESTAMP in SQL and Instant.now() in Java can be evaluated at different moments. A query may run inside a transaction snapshot while subsequent Java steps read newer state. When moving logic across the DB/JVM boundary, specify when data is observed and what consistency guarantees are required.

## 9. Pagination, Lazy Loading, and N+1

### Apply Pagination at the Right Layer

If the goal is retrieving the top 20 matching orders, ask the DBMS to filter, sort, and limit rows before transferring data. Loading the entire list and then calling Stream.filter(...).limit(20) can force the application to process huge volumes of unnecessary data.

Conversely, calling findAll(Pageable) to fetch a page and then filtering in Java will not match filtering the full dataset first and then paginating. The order of filter, sort, and limit is part of query semantics.

For stable pagination, use ORDER BY with a unique tie-breaker key when rows can tie on the sort column. Otherwise, pages can repeat or skip rows when data changes or the DBMS picks a different execution plan.

### Lazy Loading Can Trigger Unexpected Queries

When an application loads a list of entities and uses a Stream to access lazy associations, each access can fire an extra query. This is a common cause of the N+1 problem: one query fetches the main list, followed by many small queries for each entity.

This can be addressed using projections, fetch joins, EntityGraphs, or batch fetching depending on the case. However, collection fetch joins combined with pagination have provider-specific behaviors and limits; inspect actual SQL and ORM warnings.

### Streams Returned from Repositories Require Resource Management

A repository method returning Stream<T> may keep a database cursor, ResultSet, statement, and connection open while the application consumes results. You must close the Stream and keep the transaction/session alive for the duration of reading.

~~~java
@Transactional(readOnly = true)
public void processPaidOrders() {
    try (Stream<Order> orders =
             orderRepository.streamByStatus(OrderStatus.PAID)) {
        orders.forEach(this::processOrder);
    }
}
~~~

This example follows Spring Data JPA; the repository declaration must return Stream<Order> with an appropriate query. try-with-resources closes the Stream; the transaction maintains the data-access context during reading. Check provider and JDBC driver documentation regarding fetch size, buffering, and cursor limits.

## 10. Parallel Stream Does Not Mean Parallel Queries in the DBMS

Calling parallelStream() on a Collection makes Java execute the pipeline in parallel inside the JVM via ForkJoinPool or related executors. It does not automatically push work down to the DBMS, nor does it parallelize SQL execution.

A DBMS has its own parallel planning and execution engine. A query may be split across database workers by the DBMS; that decision belongs to the optimizer, configuration, and database engine capabilities.

Do not wrap per-element repository/JDBC calls arbitrarily in parallelStream(). Doing so can spawn many concurrent queries, exhaust the connection pool, increase lock contention, or overload the DBMS. If concurrency is needed, define clearly which layer owns concurrency, bound task counts, and measure under realistic load.

## 11. How to Verify Whether a Query Is Actually Pushed Down

Do not draw conclusions solely from repository method names or API appearance. Inspect the generated SQL and actual data transferred.

1. **Enable SQL logging in an appropriate environment.** Check what SQL the provider emits and whether WHERE, JOIN, GROUP BY, and LIMIT appear.
2. **Inspect bind parameters.** Verify status, cutoff, tenant, or user scope values are passed accurately; avoid logging sensitive data in production.
3. **Run EXPLAIN on the actual SQL.** Check whether the DBMS uses appropriate scans, indexes, joins, and aggregations.
4. **Count rows returned.** Compare rows returned by the DBMS against rows remaining after the Stream to detect JVM-side filtering.
5. **Measure data transfer and heap usage.** Monitor network bytes, hydrated entities, heap allocations, and garbage collection.
6. **Check query counts.** Use metrics or datasource instrumentation to detect N+1 and repeated queries.
7. **Compare results.** On boundary data, verify handling of NULLs, duplicates, ordering, timestamps, and numeric precision.

For example, if logs show SQL is simply SELECT * FROM orders and the application filters status afterward, the condition was not pushed down. If SQL includes WHERE status = ?, yet the application filters further using a Java predicate, only the first condition runs in the DBMS.

## 12. Workflow for Choosing Between Streams and Query Pushdown

When designing a data processing flow, ask:

1. Where does the data currently live: already in a Collection or still in the DBMS?
2. How many rows and columns need to be read?
3. Can predicates, joins, grouping, and aggregations be expressed in a query DSL/JPQL/SQL?
4. Do predicates or mappers depend on services, application state, or side effects?
5. If logic moves to SQL, do NULLs, collation, timestamps, arithmetic, and duplicates retain intended semantics?
6. Are pagination, streaming cursors, or transactional snapshots required?
7. What do actual SQL, EXPLAIN plans, returned row counts, and heap metrics show as the bottleneck layer?

A useful practical rule is to let the DBMS reduce data as early as possible with suitable relational operations, and then use Java for processing that needs application language features and libraries. Still, verify that rule against the semantics and metrics of your specific system.

## Summary Notes

stream() on a Collection processes elements inside the JVM; query pushdown requires a query provider to translate query expressions into SQL for the DBMS to execute. A Stream returned by a repository may merely be a way to consume results incrementally while lambdas still run in Java. Inspect generated SQL, returned row counts, EXPLAIN plans, and the semantics of NULLs, ordering, and data types before deciding whether to push an operation to the DBMS or keep it in a Java Stream.
