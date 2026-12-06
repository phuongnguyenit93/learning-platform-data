# Measuring Query Count, Query Duration, and Loaded Entities in JPA

In **Jakarta Persistence (JPA)**, a short piece of Java code does not necessarily correspond to a short SQL statement. A single repository call can cause the provider to execute multiple queries, load thousands of entities, and construct a large object graph. Conversely, a single SQL statement can still be very slow if it returns too many rows, joins improperly, or uses a poor execution plan.

For example:

```java
List<PurchaseOrder> orders =
    em.createQuery(
        "SELECT o FROM PurchaseOrder o",
        PurchaseOrder.class
    ).getResultList();

for (PurchaseOrder order : orders) {
    System.out.println(order.getCustomer().getName());
}
```

From Java's perspective, there is only **one** explicit JPQL query. However, if `customer` is mapped as `LAZY` and the `Customer` instances are not yet in the persistence context, accessing `getName()` can trigger many additional SQL queries. This is a classic **N+1 query** scenario.

To understand true performance, you need to measure **at least three groups of metrics**:

1. **Number of queries/SQL statements actually executed:** how many round-trips or JDBC calls did the application make to the database?
2. **Duration:** how long did each SQL statement take, how long did an ORM operation take, and how long did the entire request take?
3. **Number of loaded entities:** how many entity instances did JPA load into the persistence context, how many additional relationships were fetched, and how large was the returned data?

> **Principle:** Do not conclude "fast" simply because the SQL count is low, nor conclude "slow" simply because one query returns many entities. You must examine **SQL call count, duration, data volume, cache, and business context together**.

This lesson belongs to the **Performance** chapter in the **Data Persistence Relational Access ORM JPA** module. We will build a repeatable measurement methodology, distinguish types of query counts, use Hibernate Statistics as an example of a provider-specific tool, measure JDBC/database/request latency, distinguish entity load from row count, identify N+1 and over-fetching, control L1/L2 caches, design benchmarks, and prevent performance regressions.

---

## 1. Anatomy of a JPA Operation

A request can pass through the following layers:

```text
HTTP request
    |
    v
Controller / Application Service
    |
    v
Repository / EntityManager / JPQL
    |
    v
Persistence context (L1 cache)
    |
    +---- managed instance already present? ----> return entity
    |
    v
Shared cache (L2, if enabled)
    |
    +---- valid cache hit? -----------> hydrate/reuse state
    |
    v
JPA provider
    |
    v
JDBC PreparedStatement
    |
    v
Connection pool / Network
    |
    v
Database:
  parse / plan / wait / execute / return rows
    |
    v
JDBC ResultSet
    |
    v
ORM hydration, identity map, collections
    |
    v
DTO mapping / JSON serialization
    |
    v
HTTP response
```

Each layer has its own latency and resource cost.

If you only measure:

```java
long start = System.nanoTime();
List<Product> products = repository.findAll();
long elapsed = System.nanoTime() - start;
```

you are measuring the duration of the repository call, **not solely the SQL time on the database**. It may include ORM, JDBC, network, result set processing, and proxy initialization overhead; at the same time, it may **exclude** `LAZY` queries triggered after the method returns.

### 1.1. Three Core Metrics and Units

| Metric | Common Unit | Question Answered |
| --- | --- | --- |
| SQL execution count | Executions | How many times was the database called? |
| JPQL/HQL execution count | Executions | How many ORM queries did the provider execute? |
| Query latency | ms or µs | How long did one SQL statement/operation take? |
| Request latency | ms | How long did the caller wait? |
| Entity load count | Entity instances | How many entities were materialized/put into the persistence context? |
| Entity fetch count | Relationship/entity fetches | How many additional loads occurred as measured by the provider? |
| Collection fetch count | Collection fetches | Could N+1 collections be occurring? |
| Rows returned | Rows | How many records did JDBC/SQL transfer? |
| Bytes transferred | B/KB/MB | How much data was transferred over the network? |

**You cannot use one column to replace all the others.**

### 1.2. Every Metric Must Be Tied to a Measurement Scope

"20 queries" is insufficient information without knowing:

- Within one HTTP request or over 10 minutes?
- Within one transaction or one test?
- Across an `EntityManagerFactory` or the whole service?
- With the same DB/schema and record count?
- Are L1/L2 caches cold or warm?
- Are other requests running concurrently?
- Is the query count counting JPQL, prepared JDBC statements, or SQL executions?
- Does it include SQL generated during flush/commit?

A reliable measurement must clearly state **the start point, the end point, and the meaning of the counter**.

## 2. Why You Should Not Count Repository Calls

For example:

```java
List<PurchaseOrder> orders =
    orderRepository.findAll();

for (PurchaseOrder order : orders) {
    Customer customer = order.getCustomer();
    System.out.println(customer.getName());
}
```

In the Java source code, there is only one repository call. However, the calls to `getCustomer()` can trigger SQL queries.

In the opposite direction:

```java
Product a = em.find(Product.class, 101L);
Product b = em.find(Product.class, 101L);
```

Two `find()` calls in the **same persistence context** may only need to load the entity once; the second call retrieves the existing managed instance.

Therefore:

```text
# Repository method calls
       !=
# JPQL queries
       !=
# JDBC executions
       !=
# SQL statements prepared
       !=
# Rows returned
       !=
# Entity instances loaded
```

### 2.1. SQL Count Is a Key Metric for N+1

If a single response returns 100 Orders and executes 101 SQL statements, it is worth investigating whether one query loaded Orders and 100 queries loaded Customers.

However, **101 SQL statements** does not by itself prove N+1: they could be 101 legitimate operations required by the use case. You need to inspect SQL patterns, call stacks, and association access paths.

### 2.2. Fewer SQL Statements Is Not Always Better

A query like:

```sql
SELECT ...
FROM purchase_orders o
JOIN order_lines l ON l.order_id = o.id
JOIN customers c ON c.id = o.customer_id;
```

can return millions of rows and consume substantial memory, network, and CPU even though it is only **one statement**.

A two- or three-query strategy with batching/projections is sometimes much faster than one massive join.

### 2.3. Individually Fast Queries Can Still Make a Slow Request

If a single SQL query takes 2 ms, but runs 150 times sequentially:

\[
T_{\text{approx total SQL}} = 150 \times 2 \text{ ms} = 300 \text{ ms}
\]

Not to mention network, ORM hydration, and application logic. This is why **count and latency** must be measured simultaneously.

## 3. Example Model: PurchaseOrder, Customer, and OrderLine

Using the model:

```text
Customer (1) -------- (*) PurchaseOrder
                            |
                            | (1)
                            v
                            (*) OrderLine
                                  |
                                  v
                                Product
```

The application has 100 Orders; each Order belongs to one Customer and contains an average of 8 Lines.

### 3.1. Customer

```java
package com.example.shop.domain;

import jakarta.persistence.*;

@Entity
@Table(name = "customers")
public class Customer {

    @Id
    private Long id;

    @Column(nullable = false)
    private String name;

    protected Customer() {}

    public Long getId() { return id; }
    public String getName() { return name; }
}
```

### 3.2. PurchaseOrder

```java
package com.example.shop.domain;

import jakarta.persistence.*;
import java.util.ArrayList;
import java.util.List;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false)
    private String reference;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    @OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
    private List<OrderLine> lines = new ArrayList<>();

    protected PurchaseOrder() {}

    public Long getId() { return id; }
    public String getReference() { return reference; }
    public Customer getCustomer() { return customer; }
    public List<OrderLine> getLines() { return lines; }
}
```

### 3.3. OrderLine

```java
package com.example.shop.domain;

import jakarta.persistence.*;

@Entity
@Table(name = "order_lines")
public class OrderLine {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private PurchaseOrder order;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "product_id", nullable = false)
    private Product product;

    @Column(nullable = false)
    private int quantity;

    protected OrderLine() {}

    public Long getId() { return id; }
    public PurchaseOrder getOrder() { return order; }
    public Product getProduct() { return product; }
    public int getQuantity() { return quantity; }
}
```

### 3.4. Product

```java
package com.example.shop.domain;

import jakarta.persistence.*;

@Entity
@Table(name = "products")
public class Product {

    @Id
    private Long id;

    @Column(nullable = false)
    private String sku;

    protected Product() {}

    public Long getId() { return id; }
    public String getSku() { return sku; }
}
```

The example focuses on read performance; constructors/domain methods for creating test data can be added in a separate fixture.

## 4. Basic N+1 Scenario

Code:

```java
List<PurchaseOrder> orders =
    em.createQuery(
        "SELECT o FROM PurchaseOrder o",
        PurchaseOrder.class
    ).getResultList();

for (PurchaseOrder order : orders) {
    String customerName =
        order.getCustomer().getName();
    System.out.println(customerName);
}
```

If there are 100 Orders and each Order references a **different Customer not yet in L1/L2**, a common execution pattern is:

```sql
-- Query 1: fetch 100 orders
SELECT id, reference, customer_id
FROM purchase_orders;

-- Query 2
SELECT id, name
FROM customers WHERE id = 1;

-- Query 3
SELECT id, name
FROM customers WHERE id = 2;

-- ...

-- Query 101
SELECT id, name
FROM customers WHERE id = 100;
```

### 4.1. Why Is It Called N+1?

One query loads the set of root entities, followed by N additional queries to load the relationships of those N elements.

\[
Q(N) \approx 1 + N
\]

Where `Q(N)` is the number of SQL statements executed in this illustrative model.

**This is not a law for every mapping.** The actual N depends on the number of distinct Customer IDs, the persistence context, cache hits, batching, fetch plan, and provider.

### 4.2. When 100 Orders Share One Customer

If all 100 Orders have the same `customer_id` and the Customer is loaded into L1 after the first access, only one additional query may occur.

Therefore, testing for N+1 only with all Orders sharing a single Customer will **hide** the problem.

### 4.3. When the L2 Cache Is Warm

The provider can retrieve the Customer from L2 instead of running SQL. In a benchmark that only measures SQL count, a faulty fetch pattern may not surface when the cache is warm.

Thus, you must measure both **cold-cache** and **warm-cache**, not just one case.

### 4.4. When Open Session in View Is Still Enabled

In a web app, `LAZY` relationships can be accessed during the JSON serialization step after the service method returns. If you only measure around the repository call, you may miss SQL statements triggered later.

The measurement scope must cover **the entire read flow being measured**, or DTO mapping should be designed to complete inside the transaction so the scope is clear.

## 5. Three Query-Counting Concepts That Must Be Named Properly

A system using Hibernate can expose multiple counters. They are not synonymous.

| Metric | Common Meaning | What Cannot Be Inferred |
| --- | --- | --- |
| `Statistics.getQueryExecutionCount()` | Number of executions of Hibernate/HQL/JPQL-level queries tracked by statistics | Does not reliably represent all SQL/JDBC statements |
| `Statistics.getPrepareStatementCount()` | Number of JDBC PreparedStatements prepared according to Hibernate statistics | Not always equal to SQL execution count if statement reuse/caching/batching differs |
| Datasource/JDBC execution count | Number of JDBC execute/query/update calls through an appropriate proxy | Does not directly tell how many entity objects were created |
| SQL text log lines | SQL lines logged by the provider | Not a normalized counter for every execution |
| Database statement metrics | Activity seen by the DBMS according to database accounting | Cannot be automatically attributed to an HTTP request without trace context |

### 5.1. What Can Hibernate Query Count Miss?

An operation like:

```java
em.find(Product.class, 101L);
```

is not the application invoking a JPQL query. If you want to measure total SQL, do not rely solely on `getQueryExecutionCount()`.

SQL generated by lazy loading, flush DML, batch fetching, or ID generation must also be counted according to the observability goal.

### 5.2. Prepare Count Is Not Always Execution Count

In JDBC:

```java
PreparedStatement ps =
    connection.prepareStatement(sql);

ps.setLong(1, 101L);
ps.executeQuery();

ps.setLong(1, 202L);
ps.executeQuery();
```

One `prepareStatement` call, but **two `executeQuery` calls** in this model.

Therefore, the "prepared statement count" statistic is a useful indicator, but you cannot claim it is always strictly equal to the number of SQL executions, especially when statement caching and batching are present.

### 5.3. Batch Execution Needs Its Own Definition

A JDBC batch can add 100 DML operations and call `executeBatch()` once. Depending on the tool, you may see:

- One JDBC `executeBatch` invocation.
- N batch entries.
- Fewer round-trips.
- N database row modifications.

A single "number of queries" metric does not sufficiently describe all of those aspects.

## 6. Easy Way to Start: Enabling SQL Logging

In a development environment, provider SQL logs allow you to observe patterns.

With Hibernate 6:

```properties
hibernate.format_sql=true
hibernate.show_sql=false
```

Logging framework, for example a Spring Boot-style configuration:

```properties
logging.level.org.hibernate.SQL=DEBUG
logging.level.org.hibernate.orm.jdbc.bind=TRACE
```

### 6.1. Meaning

- `org.hibernate.SQL`: typically logs the SQL statements generated by Hibernate.
- `org.hibernate.orm.jdbc.bind`: can log bind parameter values depending on Hibernate 6 logging categories/version.
- `format_sql`: formats SQL for readability.

`show_sql=false` in the example avoids printing SQL directly to the console alongside the logging framework. These are **Hibernate/Spring Boot settings**, not standard Jakarta Persistence performance-measurement properties.

### 6.2. What SQL Logs Help Detect

A repeated pattern:

```text
select ... from purchase_orders ...
select ... from customers where id=?
select ... from customers where id=?
select ... from customers where id=?
...
```

is a clear signal of N+1 or a repeated fetch pattern that needs investigation.

### 6.3. What SQL Logs Are Not Enough For

- Do not automatically include the duration of each SQL statement.
- Do not clearly distinguish prepared vs. executed statements without checking the logger.
- Can introduce significant overhead when logging heavily.
- Can skew benchmark results.
- Do not measure full ORM hydration or JSON serialization time.
- Risk exposing sensitive data through bind parameter logs.

**Do not enable bind parameter TRACE unconditionally in production.** Use it only in controlled environments or with data-masking policies.

### 6.4. Do Not Manually Count Log Lines as a Production Metric

A single SQL statement can be formatted across multiple lines. Logging can be sampled, lose lines, or change categories across versions.

Counting lines containing `select` can only be a rough debugging trick, not a solid definition of SQL execution count.

## 7. Hibernate Statistics: ORM-Level Observation

Jakarta Persistence **does not standardize a complete measurement API** for SQL count, query duration, or entity load count. An application using Hibernate can use the **Hibernate Statistics API**.

Enable:

```properties
hibernate.generate_statistics=true
```

In Spring Boot using Hibernate, you can configure:

```properties
spring.jpa.properties.hibernate.generate_statistics=true
```

Property names and behavior belong to Hibernate. If you switch JPA providers, the following APIs are not portable.

### 7.1. Obtaining Statistics from SessionFactory

```java
import jakarta.persistence.EntityManagerFactory;
import org.hibernate.SessionFactory;
import org.hibernate.stat.Statistics;

SessionFactory sessionFactory =
    emf.unwrap(SessionFactory.class);

Statistics stats =
    sessionFactory.getStatistics();

System.out.println(
    "Prepared statements: " +
    stats.getPrepareStatementCount()
);

System.out.println(
    "ORM query executions: " +
    stats.getQueryExecutionCount()
);

System.out.println(
    "Entity loads: " +
    stats.getEntityLoadCount()
);
```

### 7.2. Useful Counters

| Hibernate Statistics Method | Observation Intent |
| --- | --- |
| `getPrepareStatementCount()` | Prepared JDBC statements according to statistics |
| `getQueryExecutionCount()` | Tracked ORM query executions |
| `getEntityLoadCount()` | Entity load events |
| `getEntityFetchCount()` | Entity fetch events |
| `getCollectionLoadCount()` | Collection loads |
| `getCollectionFetchCount()` | Collection fetch events |
| `getSecondLevelCacheHitCount()` | L2 cache hits |
| `getSecondLevelCacheMissCount()` | L2 cache misses |
| `getSecondLevelCachePutCount()` | L2 cache puts |
| `getQueryExecutionMaxTime()` | Maximum time of query executions tracked by statistics |

Method names are tied to the Hibernate Statistics API; use the version corresponding to the Hibernate version in your project. Specifically, **load** and **fetch** semantics depend on Hibernate accounting; do not equate them to JDBC row counts or SQL statements on your own.

### 7.3. Before–After Measurement Code Snippet

```java
import jakarta.persistence.EntityManagerFactory;
import org.hibernate.SessionFactory;
import org.hibernate.stat.Statistics;

public final class HibernateStatsProbe {

    private final Statistics statistics;

    public HibernateStatsProbe(EntityManagerFactory emf) {
        SessionFactory sessionFactory =
            emf.unwrap(SessionFactory.class);
        this.statistics =
            sessionFactory.getStatistics();
    }

    public Snapshot snapshot() {
        return new Snapshot(
            statistics.getPrepareStatementCount(),
            statistics.getQueryExecutionCount(),
            statistics.getEntityLoadCount(),
            statistics.getEntityFetchCount(),
            statistics.getCollectionLoadCount(),
            statistics.getCollectionFetchCount(),
            statistics.getSecondLevelCacheHitCount()
        );
    }

    public record Snapshot(
        long preparedStatements,
        long ormQueries,
        long entityLoads,
        long entityFetches,
        long collectionLoads,
        long collectionFetches,
        long l2Hits
    ) {
        public Snapshot minus(Snapshot before) {
            return new Snapshot(
                preparedStatements - before.preparedStatements,
                ormQueries - before.ormQueries,
                entityLoads - before.entityLoads,
                entityFetches - before.entityFetches,
                collectionLoads - before.collectionLoads,
                collectionFetches - before.collectionFetches,
                l2Hits - before.l2Hits
            );
        }
    }
}
```

Use in **an isolated test**:

```java
HibernateStatsProbe probe =
    new HibernateStatsProbe(emf);

HibernateStatsProbe.Snapshot before =
    probe.snapshot();

List<PurchaseOrder> orders =
    loadOrdersAndAccessCustomers(em);

HibernateStatsProbe.Snapshot after =
    probe.snapshot();

System.out.println(after.minus(before));
```

`loadOrdersAndAccessCustomers(em)` is a test method defined for the scenario, for example running JPQL and iterating through `Customer`; it is not a JPA API.

### 7.4. What Is the Scope of the Counters?

Hibernate Statistics are typically **`SessionFactory`-wide counters**; they do not automatically belong to a single request/thread/transaction.

If another request runs concurrently:

```text
T1: snapshot before
T2: other request executes 20 SQL statements
T1: load orders executes 5 statements
T1: snapshot after
```

the statistics delta can reflect both workloads.

**Therefore, before/after testing requires workload isolation**, or per-request/per-thread instrumentation at the JDBC/tracing layer.

### 7.5. Should You Call Statistics.clear()?

In a completely isolated test:

```java
stats.clear();
```

can help reset counters to their initial state. However, do not call `clear()` between production requests or parallel tests sharing a `SessionFactory`, because you will erase statistics from other tasks.

Measuring with snapshots also cannot avoid concurrent activity interference; isolation remains an essential condition.

### 7.6. Statistics Have Overhead

Enabling statistics aids observation, but introduces metric-collection overhead that can skew very small benchmarks. When comparing performance, document which instrumentation is enabled and keep conditions equivalent across runs.

## 8. Measuring Exact SQL Executions: DataSource/JDBC Instrumentation

If the goal is to **count SQL calls at the JDBC layer**, tools at the `DataSource` or JDBC driver/proxy level are usually more appropriate than counting JPQL alone.

Practical options:

- A `DataSource` proxy supporting counting `executeQuery`, `executeUpdate`, `execute`, and `executeBatch`.
- JDBC tracing/observability instrumentation.
- P6Spy for configurable SQL/JDBC observation.
- Driver/database telemetry.
- DBMS SQL statement metrics.

### 8.1. Where the JDBC Proxy Sits

```text
JPA EntityManager
        |
        v
Hibernate / EclipseLink
        |
        v
Instrumented DataSource / JDBC proxy
        |
        v
Connection pool / Driver
        |
        v
Database
```

A proxy placed here can observe SQL executions generated by the provider, including lazy loads and DML statements on flush.

### 8.2. Choosing Specific Metrics

A system should distinguish:

```text
jdbc.execute.count
jdbc.execute.duration
jdbc.execute.batch.count
jdbc.execute.batch.items
jdbc.connection.acquire.duration
```

These metric names are naming examples; they are not a mandatory set of Jakarta Persistence names.

### 8.3. Counting per HTTP Request

This can be structured as:

```text
Begin request observation
     |
     v
Open/participate in transaction
     |
     v
Repository operations
     |
     v
DTO mapping / deliberate lazy access
     |
     v
Flush / commit (if write operation)
     |
     v
End request observation
     |
     v
sql_execute_count = 17
```

If designing per-thread, you must understand that **async/reactive processing** can switch threads. `ThreadLocal` cannot always identify the same request across all applications.

### 8.4. Do Not Count Only SELECTs

A write request can generate:

- `SELECT` to check state.
- `INSERT`/`UPDATE`/`DELETE` on flush.
- `SELECT` after insert to retrieve generated values depending on strategy.
- Sequence allocation.
- SQL for collections/associations.
- Other prepared statements from the provider.

If the metric only filters SQL starting with `SELECT`, total database load is underestimated.

### 8.5. Do Not Automatically Attribute Everything to JPA

If the same `DataSource` also serves JdbcTemplate, jOOQ, or custom SQL, the proxy may see those calls as well. When the goal is "JPA SQL count", you need span/caller attribution or proper workload separation.

## 9. Which Duration Is "Query Time"?

A statement like "the query took 100 ms" can have at least four meanings:

1. **DB server execution time**: the database executes the plan and returns data at the server level.
2. **JDBC duration**: the client invokes the statement and waits for the network, driver, and data.
3. **ORM duration**: the provider executes, reads the `ResultSet`, constructs entities, and maintains the persistence context.
4. **End-to-end duration**: repository/service/HTTP request, which may include validation, JSON, and network calls to other services.

```text
HTTP request -------------- 200 ms -----------------
  Controller/service ------- 175 ms ---------------
    ORM operation ---------- 145 ms ----------
      JDBC waits ---------- 100 ms -------
        DB execution ------ 70 ms -----
      ORM hydration ---------- 45 ms ---
  Serialization ------------ 25 ms ----
```

These durations are illustrative, not a simple additive formula across nested layers: one span can encompass child spans.

### 9.1. Measuring Repository Time with System.nanoTime()

```java
long started = System.nanoTime();

try {
    List<Product> products =
        em.createQuery(
            "SELECT p FROM Product p",
            Product.class
        ).getResultList();

    return products;
} finally {
    long elapsedNanos =
        System.nanoTime() - started;

    System.out.printf(
        "JPA operation: %.3f ms%n",
        elapsedNanos / 1_000_000.0
    );
}
```

`System.nanoTime()` is suitable for measuring **elapsed duration within the same process**; do not use `System.currentTimeMillis()` to infer short elapsed benchmarks when the clock can be adjusted.

### 9.2. Scope Considerations

If, after returning, the controller accesses lazy associations or serializes entities, those operations lie **outside** the time measured in the method above.

For the use case "return a list of Orders with Customer names", the timer must include fetching the Customer names.

### 9.3. Flush Can Defer SQL Until Transaction End

A write service:

```java
em.persist(order);
```

may not execute all `INSERT`s immediately at that line; SQL may run on flush or commit depending on the ID strategy, flush mode, and provider.

If you stop the timer before `flush()`/`commit()`, the numbers will omit actual DML costs.

### 9.4. Connection Acquisition Differs from Query Execution

When the connection pool runs out of connections, the application might spend 300 ms waiting to acquire a connection, and then the SQL statement only runs for 5 ms.

If you only look at a 305 ms service timer and call it "slow SQL", the diagnosis is wrong. You need to separate **pool wait**, JDBC execution, and ORM costs when tools allow.

## 10. Measuring Per-Query Latency via JDBC Proxy

Appropriate JDBC instrumentation can produce spans like:

```text
Request: GET /orders
  [SQL #1] SELECT orders                 12 ms
  [SQL #2] SELECT customer WHERE id=?     2 ms
  [SQL #3] SELECT customer WHERE id=?     3 ms
  ...
  [SQL #101] SELECT customer WHERE id=?   2 ms
```

With timings available, we know:

- SQL #1 is not necessarily slow.
- 100 small round-trips are the real problem.
- Total duration is dominated by execution count.

### 10.1. Why JDBC Duration Does Not Equal Database Execution

It can include:

- Lock waits.
- Network latency.
- Driver processing.
- Client-side data reading/transfer.
- Batching behavior.
- Connection/pool waits if instrumentation wraps that step.

Therefore, always document the measurement point.

### 10.2. Be Careful with Streaming ResultSets

If instrumentation only measures the duration of `executeQuery()` without measuring the entire `ResultSet.next()` consumption process, it can miss a significant portion of data transfer and hydration cost.

An observability tool must specify when it ends its span: when `execute()` returns or when all rows have been read.

### 10.3. SQL Fingerprints

The following statements share the same SQL shape:

```sql
SELECT id, name FROM customers WHERE id = 101;
SELECT id, name FROM customers WHERE id = 202;
```

They can be normalized into a fingerprint:

```sql
SELECT id, name FROM customers WHERE id = ?;
```

A fingerprint appearing 100 times in the same request is a stronger N+1 signal than a list of SQL texts with differing literals.

### 10.4. Avoid High-Cardinality Metrics

Do not attach `customerId`, `orderId`, or full SQL text to **metric labels** such as:

```text
jdbc_query_duration{order_id="1234567"}
```

because it creates a massive number of time series and can expose identifiers.

Metric labels should generally use stable operation/endpoint/query-group names; detailed SQL can go into sampled and redacted tracing/logging.

## 11. Measuring Duration with Micrometer in Spring

If the application uses Spring + Micrometer, operation-level latency can be measured using `Timer`.

```java
package com.example.shop.observability;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import java.util.List;

public class OrderReadService {

    @PersistenceContext
    private EntityManager em;

    private final MeterRegistry registry;

    public OrderReadService(MeterRegistry registry) {
        this.registry = registry;
    }

    public List<OrderSummary> listOrderSummaries() {
        Timer.Sample sample = Timer.start(registry);

        try {
            return em.createQuery(
                """
                SELECT new com.example.shop.observability.OrderSummary(
                    o.id, o.reference, c.name
                )
                FROM PurchaseOrder o
                JOIN o.customer c
                ORDER BY o.id
                """,
                OrderSummary.class
            )
            .setMaxResults(100)
            .getResultList();
        } finally {
            sample.stop(
                registry.timer(
                    "shop.jpa.operation.duration",
                    "operation",
                    "list-order-summaries"
                )
            );
        }
    }
}
```

DTO projection:

```java
package com.example.shop.observability;

public record OrderSummary(
    Long id,
    String reference,
    String customerName
) {}
```

With JPQL constructor expressions, the DTO class needs a matching constructor and its fully qualified class name in JPQL. The example uses Java supporting text blocks and records; imports/domain class configuration must match the project.

### 11.1. What Does This Timer Measure?

It measures from entering the service method until the query finishes and the list of DTOs is built, within the `try/finally` scope.

It does **not** directly measure:

- An individual SQL statement.
- SQL execution count.
- HTTP network duration.
- JSON serialization after the service.
- Connection pool time outside the operation scope.

### 11.2. Recording Errors as Well

`finally` ensures the timer records duration even if the query throws an exception. However, duration metrics do not automatically distinguish success from failure; if needed, add a small-cardinality status label or track a separate error counter.

### 11.3. Do Not Attach Business Parameters to Tags

Good practice:

```text
operation=list-order-summaries
```

Dangerous:

```text
orderId=9381238123
customerName=...
rawSql=...
```

Tags that vary per request cause metric cardinality to explode.

### 11.4. Distinguish JPA Operation Timer from End-to-End Timer

HTTP server metrics might show a request p95 of 350 ms while the JPA operation p95 is 40 ms. The remaining time needs to be analyzed across serialization, external calls, thread scheduling, or other steps.

## 12. Percentiles: Do Not Look Only at Averages

Suppose 10 requests have durations (ms):

```text
12, 13, 14, 14, 15, 15, 16, 16, 18, 260
```

Mean value:

\[
\bar{T} = \frac{12+13+14+14+15+15+16+16+18+260}{10}
       = 39.3 \text{ ms}
\]

Most requests are near 15 ms, yet one request took 260 ms. The mean hides the shape of the distribution.

### 12.1. Statistics to Use

| Metric | Question |
| --- | --- |
| Mean/average | What is the average cost? |
| Median (p50) | How long does a "typical" request take? |
| p95 | What threshold do 95% of samples not exceed? |
| p99 | How does tail latency affect the slowest group of requests? |
| Max | Are there large outliers? |
| Throughput | How many requests/transactions are processed per second? |
| Error rate | How many requests time out/fail? |

Percentiles on too small a sample are unstable; a set of 10 observations only illustrates the concept and is not sufficient for a production SLO.

### 12.2. Why Are p95/p99 Important for JPA?

Causes of tail latency:

- Connection pool exhaustion.
- Database locks.
- GC pauses from materializing large graphs.
- Query plan changes depending on parameters.
- Cache misses.
- Certain customers having an unusually large number of orders.
- Statement timeouts/retries.
- N+1 paths appearing only for a subset of data.

### 12.3. Do Not Optimize Solely Based on One Unexplained Outlier

You need to combine traces, SQL timings, DB wait metrics, JVM GC/pool metrics, and workload context before deciding to change a fetch plan.

## 13. What Does Entity Load Count Measure?

A `Product` loaded from the database or a provider-managed cache can be placed into the persistence context as a **managed entity instance**.

`Hibernate Statistics.getEntityLoadCount()` reflects **entity load events** as accounted by Hibernate.

It does **not** equal:

- The number of rows returned by an SQL query.
- The number of `find()` calls.
- The number of arbitrary Java objects created.
- The number of DTO objects returned.
- The number of SQL `SELECT`s.
- The number of distinct entities in the entire database.

### 13.1. Example: Same Entity Twice

```java
Product p1 = em.find(Product.class, 101L);
Product p2 = em.find(Product.class, 101L);

System.out.println(p1 == p2);
```

If both lookups occur in the same persistence context, the JPA identity map guarantees a single managed instance for the same persistence identity. The second lookup typically does not materialize another entity.

### 13.2. 100 Rows Does Not Necessarily Mean 100 Entity Loads

A `JOIN` might return 1,000 rows because the same Order repeats across multiple Lines, yet the provider only materializes 100 Order entities and 1,000 Line entities (illustrative), or fewer if some are already managed.

### 13.3. A Single Query Can Load Multiple Entity Types

```jpql
SELECT o
FROM PurchaseOrder o
JOIN FETCH o.customer
```

One SQL query can hydrate both Order and Customer. Query count is small, yet total entity load count can exceed the number of Orders.

### 13.4. L1/L2 Affect Interpretation

If an entity is already in L1, no new load event may occur. On an L2 cache hit, the provider can construct state into L1 without SQL; how metrics count load/fetch must be interpreted according to the Hibernate version.

Do not use `entityLoadCount == 0` to assert "no data was used"; the application may be using already-managed entities or DTO projections.

## 14. Entity Load vs. Entity Fetch

Hibernate provides counters such as:

```java
stats.getEntityLoadCount();
stats.getEntityFetchCount();
```

Typical intent:

- **Load**: an entity was loaded/materialized into the session/persistence context.
- **Fetch**: related entity fetches according to Hibernate's statistics accounting, often useful when analyzing secondary fetching.

### 14.1. Do Not Infer `entityFetchCount = SELECT count`

A fetch operation may use batching, caching, or joins; one SQL statement can serve multiple entities.

Conversely, SQL can be an aggregate query, DML, or DTO projection and not correspond to an entity fetch.

### 14.2. Collection Metrics Have Their Own Value

```java
stats.getCollectionLoadCount();
stats.getCollectionFetchCount();
```

If 100 Orders are loaded and `order.getLines().size()` is called on `LAZY` collections, these metrics help identify secondary collection loading patterns.

### 14.3. An Illustrative Baseline

| Scenario | SQL executions* | Entity loads* | Collection fetches* |
| --- | ---: | ---: | ---: |
| 100 Orders, no relation access | 1 | ~100 | 0 |
| 100 Orders, each Order has a different Customer, LAZY | ~101 | ~200 | 0 |
| 100 Orders, JOIN FETCH Customers | ~1 | ~200 | 0 |
| 100 Orders, each Order accesses Lines LAZY | ~101 | ~900 (100 Orders + 800 Lines) | ~100 |
| 100 Orders, batch fetch Lines | Can be significantly fewer | ~900 | Depends on provider accounting |

*These numbers are **illustrative assumptions** with a cold cache, specific data, and simple mappings. They are not fixed numbers for JPA or Hibernate across all versions.*

## 15. Collection Load, JDBC Row Count, and Memory

An Order with 1,000 lines and a query:

```jpql
SELECT DISTINCT o
FROM PurchaseOrder o
LEFT JOIN FETCH o.lines
WHERE o.id = :id
```

can return many JDBC rows even though the Java result is only **one PurchaseOrder**.

### 15.1. Row Multiplication Diagram

```text
Database ResultSet:
  Order#10 + Line#1
  Order#10 + Line#2
  Order#10 + Line#3
  ...
  Order#10 + Line#1000

Java result:
  PurchaseOrder#10
    lines=[Line#1,...,Line#1000]
```

If you only count the number of Order objects returned, you miss the amount of data transferred over the network and the cost of materializing lines.

### 15.2. Fetch-Joining Two Collections Creates Multiplication Risk

If an Order has 20 Lines and 15 Payments, fetch-joining two to-many relationships can produce roughly:

\[
20 \times 15 = 300
\]

rows for **one** Order, depending on join semantics. This is the **row multiplication / Cartesian explosion** phenomenon.

A query with fewer round-trips that generates too many rows can be slower than two separate queries.

### 15.3. Hibernate MultipleBagFetchException

Hibernate has specific restrictions when fetching multiple bag collections simultaneously and may throw an exception for certain mappings. This is provider-specific behavior and should not be "fixed" by arbitrarily changing collection types without analyzing the data model.

### 15.4. You Must Measure Data Volume

For critical queries, beyond SQL count and entity loads, you should know:

- Rows returned.
- Columns selected.
- ResultSet bytes.
- Graph depth and collection sizes.
- Allocated memory.
- GC activity.
- Serialization time.

## 16. Measuring Queries from the Database Side

JPA only shows part of the picture. When a specific SQL statement is slow, you need to investigate the **database execution plan**.

With PostgreSQL (example):

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT o.id, o.reference, c.name
FROM purchase_orders o
JOIN customers c
  ON c.id = o.customer_id
WHERE o.status = 'SUBMITTED'
ORDER BY o.id
LIMIT 100;
```

### 16.1. What Does EXPLAIN ANALYZE Show?

Depending on the DBMS, you can observe:

- Sequential scan vs. index scan.
- Join strategy: nested loop, hash join, merge join.
- Estimated rows vs. actual rows.
- Sort and memory usage.
- Buffers/cache effects.
- Execution time and planning time.
- Rows filtered out by conditions.

### 16.2. Do Not Equate Database Plan Time with HTTP Time

The database might take 5 ms to execute a `SELECT`, while the service takes 150 ms due to:

- 100 round-trips of a similar query.
- JDBC data transfer.
- JPA materialization.
- Mapping to DTOs.
- Serialization.
- Pool waits.
- GC.

Place DB time in the context of the full request trace.

### 16.3. Be Careful with EXPLAIN ANALYZE on DML

In PostgreSQL, `EXPLAIN ANALYZE` actually executes the statement to measure it. With `INSERT`/`UPDATE`/`DELETE`, this can modify data if not rolled back/controlled.

Do not run DML plan analysis carelessly in production.

### 16.4. Workload-Level Database Metrics

PostgreSQL offers tools such as `pg_stat_statements` (if enabled), slow query logging, and statistics views. MySQL, SQL Server, and Oracle have their own monitoring mechanisms. These are not standard JPA APIs.

When investigating, combine query fingerprint, call count, total execution time, mean time, and high-percentile latency if the system measures it.

## 17. Optimizing N+1 with JOIN FETCH

One way to improve the Orders–Customers example is to fetch `Customer` right alongside `Orders`:

```java
List<PurchaseOrder> orders =
    em.createQuery(
        """
        SELECT o
        FROM PurchaseOrder o
        JOIN FETCH o.customer
        ORDER BY o.id
        """,
        PurchaseOrder.class
    )
    .setMaxResults(100)
    .getResultList();

for (PurchaseOrder order : orders) {
    System.out.println(order.getCustomer().getName());
}
```

### 17.1. What Usually Improves?

For a `ManyToOne` `Customer`, the provider can use a single SQL join to load both Orders and Customers, avoiding 100 secondary selects.

Model:

```text
Before:
  SELECT orders
  + SELECT customer #1
  + ...
  + SELECT customer #100

After:
  SELECT orders JOIN customers
```

### 17.2. What Needs to Be Measured

| Before–After | Before | After |
| --- | --- | --- |
| SQL executions | ~101 | ~1 |
| Orders loaded | 100 | 100 |
| Customers loaded | 100 | 100 |
| JDBC rows | ~200 across 101 statements* | ~100 via join* |
| Request time | Must measure | Must measure |
| Memory | Must measure | Must measure |

*Hypothetical example, not fixed numbers.*

### 17.3. JOIN FETCH Does Not Always Solve Everything

- Loads full entity state even when the UI only needs the Customer name.
- Can duplicate rows when fetching to-many relationships.
- Can complicate pagination with collection fetch joins.
- Can load data unnecessary for the use case.
- Results still depend on mappings/provider.

**Re-measure duration and entity count**, do not just confirm that SQL count decreased.

## 18. EntityGraph: Controlling Fetch Plans by Use Case

JPA provides `EntityGraph` and cache/fetch graph hints to select which associations to retrieve.

Example:

```java
EntityGraph<PurchaseOrder> graph =
    em.createEntityGraph(PurchaseOrder.class);

graph.addAttributeNodes("customer");

List<PurchaseOrder> orders =
    em.createQuery(
        "SELECT o FROM PurchaseOrder o ORDER BY o.id",
        PurchaseOrder.class
    )
    .setHint("jakarta.persistence.fetchgraph", graph)
    .setMaxResults(100)
    .getResultList();
```

### 18.1. Why Is It Useful?

- The fetch plan is tied to the use case instead of changing a global mapping to `EAGER`.
- Can avoid N+1 for needed associations.
- Keeps default `LAZY` mappings on other access paths.

### 18.2. An EntityGraph Does Not Guarantee Exactly One SQL Statement

JPA only describes fetch intent; the provider may execute via a `JOIN` or secondary selects depending on mapping, graph, and implementation.

**You must count actual SQL statements** after adding a graph.

### 18.3. Do Not Turn Every Relationship into EAGER

Changing:

```java
@ManyToOne(fetch = FetchType.LAZY)
```

to:

```java
@ManyToOne(fetch = FetchType.EAGER)
```

does not automatically guarantee an optimal SQL join. For some JPQL queries, the provider may issue secondary selects to satisfy `EAGER` requirements.

The fetch plan should be decided **per use case**, not merely to make today's N+1 test pass.

## 19. DTO Projection: Reducing Entity Loads When Only Display Data Is Needed

If the UI only needs ID, reference, and Customer name, there is no need to load entire `Order` and `Customer` entities.

```java
List<OrderSummary> summaries =
    em.createQuery(
        """
        SELECT new com.example.shop.observability.OrderSummary(
            o.id,
            o.reference,
            c.name
        )
        FROM PurchaseOrder o
        JOIN o.customer c
        ORDER BY o.id
        """,
        OrderSummary.class
    )
    .setMaxResults(100)
    .getResultList();
```

### 19.1. When Projection Helps

- Selects only the columns needed for UI/API.
- Avoids building full entity graphs for a read-only list.
- Avoids accidentally triggering lazy relationships after the service layer.
- Can reduce heap allocation and persistence context cost.
- Avoids unnecessary dirty checking on read-only objects.

### 19.2. What Happens to Entity Load Count?

With a projection that selects only scalar fields into a DTO and does not select managed entities, the provider does not need to materialize `Order`/`Customer` as managed entities in the same way an entity query does.

Thus, **entity load count can drop sharply**, while the DTO count remains 100. This is why entity load count must not be used to count "number of displayed records".

### 19.3. Projection Is Not Automatically Faster Than Every Entity Query

A projection can still use complex joins/subqueries, produce large rows, or suffer from a poor DB plan. You still must measure latency/rows/SQL count in realistic conditions.

### 19.4. Avoiding Over-Fetching from JSON

Returning entities directly from a controller can cause the serializer to traverse an association graph the service did not intend to load. DTOs make API data boundaries clearer and measurements easier to define.

## 20. Pagination and Loaded Entity Count

A list API over 1 million Orders should never call:

```java
em.createQuery(
    "SELECT o FROM PurchaseOrder o",
    PurchaseOrder.class
).getResultList();
```

and then paginate **in memory**.

### 20.1. Database Pagination

```java
List<PurchaseOrder> page =
    em.createQuery(
        """
        SELECT o
        FROM PurchaseOrder o
        ORDER BY o.id
        """,
        PurchaseOrder.class
    )
    .setFirstResult(0)
    .setMaxResults(50)
    .getResultList();
```

The provider translates pagination into SQL appropriate for the DB dialect.

### 20.2. Stable Ordering Is Required

`ORDER BY o.id` helps make pages deterministic. In production with concurrent inserts/deletes, offset pagination can still suffer from shifting data; keyset pagination may be suitable for large feeds.

### 20.3. Count Query Is an Additional SQL Statement

A paginated API often wants `totalElements`, requiring:

```jpql
SELECT COUNT(o)
FROM PurchaseOrder o
WHERE o.status = :status
```

That is a legitimate additional SQL query in the request. Do not treat every query count greater than 1 as N+1.

### 20.4. Collection Fetch Join and Pagination

`LEFT JOIN FETCH o.lines` combined with `setMaxResults(50)` can cause pagination issues, duplicate rows, or in-memory pagination depending on Hibernate/the provider.

A generally safer approach:

1. Query page IDs/roots.
2. Query details/collections for that page using `IN :ids`.
3. Map results while preserving order.
4. Measure total SQL, rows, and entity loads.

Do not optimize query count by breaking pagination correctness.

## 21. Batch Fetching and Query Count

When fetch join is not appropriate, the provider may support **batch fetching**.

With Hibernate, a provider-specific configuration:

```properties
hibernate.default_batch_fetch_size=32
```

can allow the provider to load `LAZY` associations in groups, depending on mapping and state.

### 21.1. Conceptual Comparison

```text
No batching:
  SELECT customer WHERE id=1
  SELECT customer WHERE id=2
  ...
  SELECT customer WHERE id=100

With batching:
  SELECT customer WHERE id IN (?, ..., ?)
  SELECT customer WHERE id IN (?, ..., ?)
  ...
```

If each batch has 25 keys, 100 customers can be loaded in roughly 4 secondary queries instead of 100, plus the root query. This is an illustrative model; providers may execute differently.

### 21.2. Entity Load Count Does Not Necessarily Decrease

Even though query count drops from 101 to 5, the application still needs 100 Orders + 100 Customers.

**Batching reduces round-trips; projection can reduce entity materialization; pagination reduces the number of records read.** These three strategies serve different needs.

### 21.3. Larger Batch Size Is Not Always Better

An `IN` clause with too many IDs can:

- Hit DBMS parameter limits.
- Increase query planning cost.
- Transfer unnecessary data.
- Consume more memory.
- Result in a suboptimal plan.

You need to benchmark realistic values rather than blindly setting a huge batch size.

## 22. First-Level Cache: A Factor That Skews Benchmarks

Each `EntityManager` has a **persistence context / L1 identity map**.

For example:

```java
Product first = em.find(Product.class, 101L);

// Measure the second lookup:
long started = System.nanoTime();
Product second = em.find(Product.class, 101L);
long elapsed = System.nanoTime() - started;
```

The second lookup can be very fast because the state is already managed; you are measuring a cache hit, not a typical database load.

### 22.1. Controlling L1 in Tests

One approach:

```java
em.clear();
```

detaches managed entities in that persistence context. However, it:

- Does not automatically clear L2.
- Can discard pending changes that were not flushed/committed.
- Alters objects the caller is currently using.
- Should not be called arbitrarily in production.

In read-only performance tests, **opening a new `EntityManager` per operation** usually makes scope clearer.

### 22.2. L1 Is Not Application-Wide

A different `EntityManager` has a different persistence context. Do not infer from a cache hit in EM A that EM B will behave the same when loading.

### 22.3. Flush Mode Impacts Duration

A JPQL query can cause the provider to flush pending changes before reading, depending on flush mode/transaction. A benchmark might end up measuring flushed `INSERT`/`UPDATE` statements rather than only the `SELECT` as the author assumed.

Keep transaction state clean and flush mode consistent when comparing.

## 23. Second-Level Cache: Measuring Cold and Warm Cases

If the provider enables a shared/L2 cache, an entity can be loaded without issuing new SQL.

### 23.1. Two Different Scenarios

**Cold L2:**

```text
New EntityManager
  -> L1 miss
  -> L2 miss
  -> SQL SELECT
  -> entity materialization
```

**Warm L2:**

```text
New EntityManager
  -> L1 miss
  -> L2 hit
  -> entity state reused/hydrated
  -> perhaps no SELECT
```

### 23.2. Explicitly State the Benchmark Goal

- **Cold-cache performance**: newly started system or infrequently accessed data.
- **Warm-cache performance**: repeated requests on popular data.
- **Mixed-cache performance**: closer to production workloads.

All three have value. Clearing caches is not the only "true performance" measurement.

### 23.3. Cache.evict for Testing

```java
emf.getCache().evict(Product.class, 101L);
```

or:

```java
emf.getCache().evictAll();
```

can remove L2 cached entity entries within standard scope, but is not guaranteed to clear **provider-specific query caches**, database buffer caches, or other caches.

Do not call `evictAll()` in production just to run a personal benchmark; it degrades cache hits for other requests.

### 23.4. Hit/Miss Statistics

Hibernate Statistics can help explain cache behavior:

```java
long hits =
    stats.getSecondLevelCacheHitCount();

long misses =
    stats.getSecondLevelCacheMissCount();

long puts =
    stats.getSecondLevelCachePutCount();
```

A low query count due to L2 caching may be the desired outcome, yet business freshness/consistency still needs to be evaluated.

## 24. Query Cache, Database Cache, and Attributing the Right Cause

A provider may have its own query result cache, distinct from entity L2. The database also has:

- Buffer pool/page cache.
- Query plan cache.
- Index caches.
- OS filesystem cache.
- Network/driver caches.

If a query takes 120 ms on the first run and 9 ms on the next, do not rush to conclude that Hibernate L2 made it faster. The data may simply have entered the DB buffer cache or the plan may have been warmed up.

### 24.1. Questions to Ask When Seeing a Discrepancy

1. Was L1 retained from the previous run?
2. Is L2 enabled?
3. Is the query cache enabled?
4. Is the database buffer cache warm?
5. Was there query plan compilation on the first run?
6. Was the JVM JIT warmed up yet?
7. Was the connection pool initializing?
8. Are schema/data/parameters identical?
9. Did GC or lock contention occur?
10. Are tracing/logging settings the same?

### 24.2. L2 Cache Hits Are Not SQL Execution Count

An L2 hit can avoid a `SELECT` while still incurring ORM work. A SQL `COUNT` query can hit the database without generating an entity load event.

### 24.3. Query Cache Needs Separate Measurement

If the provider supports a query cache, you need to know:

- Query cache hits/misses.
- Cache invalidation behavior.
- Rate of query result changes.
- DB rows and entities still needing loading.
- Memory and cache key cardinality.

Do not call `EntityManagerFactory.getCache().evictAll()` "clearing all query caches" as a portable JPA contract.

## 25. Counting Loaded Objects Is Not a Complete Memory Measurement

Two entity types can have the same count yet vastly different memory footprints:

```text
100 Product(id, sku, name)
100 Product(id, sku, name, description LOB,
            embedded details, large collections)
```

Entity load count may be 100 in both cases, yet the second set can consume far more memory/network.

### 25.1. Complementary Measurements

- Heap allocation per operation.
- Young/old GC pauses.
- Live set after the request.
- Size of serialized response.
- JDBC result bytes.
- SQL column count.
- Collection sizes.
- Persistence context size.
- DTO conversion duration.
- Number of proxies initialized.

### 25.2. Long-Lived Persistence Contexts

If a transaction reads tens of thousands of entities and keeps them all managed in the same `EntityManager`, the persistence context can consume significant memory and incur dirty-checking costs.

For batch processing, pagination/chunking is needed, potentially combined with controlled `flush()/clear()` **after ensuring pending changes are handled properly**.

### 25.3. Streaming Is Not Free

`getResultStream()` or a provider cursor/stream can reduce peak memory under certain conditions, yet still requires proper transaction/connection/resource lifecycles and can still populate entities in the persistence context.

Do not treat streaming as an automatic fix for all entity load count issues.

## 26. Designing a Repeatable Measurement

A JPA benchmark should be written like an experiment, not just a single line of `System.nanoTime()`.

### 26.1. Define the Question

For example:

> With 100 Orders, each belonging to a distinct Customer, does `JOIN FETCH` reduce SQL count and p95 latency compared to `LAZY` secondary selects while returning identical business results?

### 26.2. Hold the Dataset Constant

- 100 Orders.
- 100 distinct Customers.
- 8 Lines per Order.
- Same schema/indexes.
- Same DBMS/version.
- Same JPA provider/version.
- Same JVM heap/GC settings.
- Same network topology.
- Same SQL isolation.
- Same concurrency workload.

If the second approach runs on a different database with a new index, you cannot attribute all improvements to `JOIN FETCH`.

### 26.3. State the Cache State Explicitly

Separate the runs:

```text
A. Cold L1, cold L2
B. Cold L1, warm L2
C. Warm application under representative traffic
```

Do not mix A and C into one number and draw conclusions.

### 26.4. Warm Up the JVM and Connection Pool

Initial iterations can include:

- Class loading.
- JIT compilation.
- Connection pool initialization.
- ORM metadata/query plan caching.
- Database buffer cache warming.

Include a warm-up phase and then measure multiple repetitions under well-defined conditions.

### 26.5. Measure Sufficient Metrics

For each run, you can record:

```text
operation
dataset_size
cache_mode
sql_execution_count
jdbc_total_duration_ms
orm_operation_duration_ms
end_to_end_duration_ms
entity_load_count
entity_fetch_count
collection_fetch_count
result_rows
result_items
heap_allocated_bytes
error_count
```

Not every system has all of these metrics. Record metrics from reliable sources rather than fabricating estimates and reporting them as real results.

## 27. Baseline and Before–After Comparison Table

Suppose an experiment in an **illustrative environment, not measured numbers from a real project**:

| Metric | LAZY N+1 | JOIN FETCH Customer | DTO projection |
| --- | ---: | ---: | ---: |
| Business results | 100 | 100 | 100 |
| JDBC SQL executions | 101 | 1 | 1 |
| Entity loads | 200 | 200 | 0 for the two entity types in the scalar DTO example |
| JDBC total duration | 260 ms | 30 ms | 18 ms |
| Service duration | 330 ms | 65 ms | 35 ms |
| Response size | 20 KB | 20 KB | 20 KB |

### 27.1. Correct Interpretation

- `JOIN FETCH` primarily reduces SQL round-trips.
- DTO projection also avoids constructing unnecessary managed entities.
- Response size is identical because the API returns the same display data.
- The latency numbers are **illustrative assumptions** and must be re-measured on the real system.

### 27.2. Incorrect Interpretation

> "DTO projection is always fastest in every case."

No. For use cases that need to update entities, rely on transaction/dirty checking, or perform relationship operations, loading managed entities may be a business requirement.

### 27.3. Do Not Choose a Solution Based Only on the Mean

If `JOIN FETCH` has a low mean yet increases p99 due to a few Orders with very many Lines, you need to analyze tail latency, row multiplication, and memory.

## 28. Query Budgets in Integration Tests

One way to prevent regressions is to set an **SQL count threshold** for a critical use case.

For example:

> The API listing 50 Orders with Customer names must not execute more than 3 SELECTs under the specified test dataset/configuration.

### 28.1. Why Use a Budget?

Suppose before refactoring, the test recorded:

```text
SQL executions: 2
```

Later a developer adds a getter in the DTO mapper:

```java
summary.setCustomerTier(
    order.getCustomer().getMembership().getTier()
);
```

This can trigger a new N+1. A query-budget test can catch it before production.

### 28.2. Measure at the Right Layer

To assert executed SQL count, use an actual SQL execution counter (DataSource/JDBC instrumentation) if that is the target metric. `getPrepareStatementCount()` can serve as an **approximate proxy/indicator** in isolated Hibernate tests, but should not be claimed to always equal execute count.

### 28.3. A Query Budget Is Not an Absolute Rule for Every Input

A budget should be tied to:

- Dataset size.
- Cache mode.
- Query parameters.
- Fetch plan.
- Provider version.
- Transaction boundary.
- Result shape.

A budget of `<= 3` for every case from 1 to 1 million items may be unrealistic; bound or tier it by use case.

### 28.4. Performance Tests Do Not Replace Correctness Tests

A very fast query that returns missing records or bypasses authorization is not a successful optimization.

Tests should verify **business results first**, then measure/budget performance.

## 29. Measuring Inside Write Transactions: SQL Is Not Only SELECT

A service:

```java
@Transactional
public void updatePrices(List<PriceChange> changes) {
    for (PriceChange change : changes) {
        Product product =
            em.find(Product.class, change.productId());

        product.changePrice(change.newPrice());
    }
}
```

can execute:

- N `SELECT`s to load Products.
- N `UPDATE`s on flush.
- Extra SQL depending on cascades/version/generation.
- Batch execution if configuration and DB support it.

### 29.1. A Timer Wrapping Only the Service Method Can Miss Commit

In Spring `@Transactional`, the transaction interceptor typically commits **after the method body returns**. If the timer is inside the method, it may miss the flush/commit cost executed by the interceptor at the end.

To measure end-to-end transaction duration, place instrumentation outside the transaction boundary or at the appropriate transaction/JDBC instrumentation layer.

### 29.2. Dirty Checking Has a Cost

Even when SQL `UPDATE`s are batched, Hibernate still manages dirty state and entity identity. A large number of managed entities can consume CPU/memory.

### 29.3. JDBC Batch Size Differs from Fetch Batch Size

- `hibernate.jdbc.batch_size`: provider-specific setting for batching DML operations.
- `hibernate.default_batch_fetch_size`: provider-specific setting for loading entities/associations in batches.

They solve different problems and produce different metrics.

### 29.4. Do Not Optimize Query Count Alone When Updates Involve Versioning

A bulk JPQL `UPDATE` can reduce SQL count, yet bypasses entity-level lifecycle callbacks and does not automatically preserve versioning semantics in the same way managed changes do.

Any optimization moving from managed updates to bulk DML must evaluate correctness, caching, and transaction behavior.

## 30. Performance and HTTP Response Time

Suppose:

```text
GET /orders -> 620 ms
    |
    +-- Connection acquisition: 200 ms
    +-- JDBC SQL execution:     80 ms
    +-- ORM hydrate:            50 ms
    +-- DTO mapping:            40 ms
    +-- JSON serialization:    120 ms
    +-- Other processing:      130 ms
```

This is an **illustrative breakdown example**. In real systems, spans can overlap, run asynchronously, and totals do not add up as simply as in this sample.

### 30.1. When SQL Count Is Good Yet the Request Is Still Slow

Possible causes:

- Pool waits.
- Large result mapping.
- Lazy access in the serializer.
- Network calls to other services.
- JSON cycles / very large payloads.
- CPU contention/GC.
- Authentication/authorization.
- Long transaction holding locks.
- Slow downstream client.

### 30.2. When DB Execution Is Fast Yet SQL Executions Are Excessive

N+1 is a clear candidate. Improvements may involve fetch plans, batching, projections, or a different API design.

### 30.3. When SQL Executions Are Few Yet SQL Duration Is Very High

Investigate:

- Query plan.
- Missing/wrong index.
- Cardinality estimates.
- Sorting/hashing.
- Lock waits.
- Full scans.
- Parameter skew.
- Excessive rows/columns.
- Long-running transactions.

Do not try to fix N+1 when the problem is a single SQL statement with a slow plan.

## 31. Multi-Layer Tracing

Distributed tracing / OpenTelemetry can attach spans per request:

```text
HTTP GET /orders (traceId=...)
  |
  +-- app.orders.list
      |
      +-- JDBC SELECT purchase_orders
      |
      +-- JDBC SELECT customers
      |
      +-- DTO mapping
      |
      +-- JSON serialization
```

### 31.1. Why Tracing Is Useful

It lets you see which SQL statements **a specific request** generated, when, and in what context, instead of seeing only `SessionFactory`-wide statistics.

### 31.2. Metrics and Traces Complement Each Other

- **Metrics**: high sample volume, trends, p95/p99, alerts.
- **Traces**: causal path of individual requests, SQL spans, bottlenecks.
- **Logs**: detailed SQL/errors when debugging is needed.
- **DB plans**: why a statement has its runtime cost.

### 31.3. Do Not Log Sensitive SQL Params

Tracing SQL statements can contain PII or secrets. Prefer normalized SQL templates/fingerprints and redact bind values according to policy.

### 31.4. Sampling

Full tracing for every request can be expensive in overhead/storage. You can sample intentionally and retain error/slow traces as supported by your observability system.

## 32. Production JPA Observability Dashboard

A dashboard might include:

| Group | Metrics |
| --- | --- |
| HTTP | Request rate, error rate, p50/p95/p99 |
| JPA operations | Count, duration histogram, errors |
| JDBC | Execute count per request, duration, timeout/error |
| Connection pool | Active, idle, pending, acquisition latency |
| Database | QPS, slow statements, wait events, CPU/IO |
| Cache | L2 hit/miss/put, query cache if used |
| ORM hydration | Entity/collection load/fetch counters or sampled traces |
| Memory | Allocation, heap usage, GC pause |
| Business | Result item count, pagination, records scanned |

### 32.1. Operation Names Must Have Low Cardinality

Good:

```text
operation="order-list"
operation="order-detail"
operation="product-search"
```

Avoid:

```text
operation="order-detail-#123456789"
```

### 32.2. Cumulative Counters and Rates

A cumulative counter:

```text
total_sql_executions_since_start = 1020400
```

does not say how much a single request costs. You need rate over time or a per-request distribution.

### 32.3. Process-Wide Entity Counts Are Hard to Attribute to Endpoints

`SessionFactory`-wide Hibernate Statistics can indicate entity load trends, but determining how much load a specific endpoint causes typically requires instrumentation/tracing with operation context or isolated benchmarks.

### 32.4. SLO-Based Alerts

Instead of alerting simply because SQL count > 5, consider monitoring:

- Rising error rate.
- p95 request latency exceeding target.
- Unusual spikes in JDBC wait/DB time.
- Connection pool saturation.
- Sudden jump in query count per request relative to baseline.
- Unusual drop in cache hit rate.

There is no single universal threshold for every application.

## 33. Differences Between Loading Entities and Loading DTOs

Suppose you need to return:

```json
[
  {"id": 1, "reference": "PO-1", "customerName": "A"},
  {"id": 2, "reference": "PO-2", "customerName": "B"}
]
```

Two approaches:

**Approach A — Entity query then map:**

```java
List<PurchaseOrder> orders = ...
return orders.stream()
    .map(o -> new OrderSummary(
        o.getId(),
        o.getReference(),
        o.getCustomer().getName()
    ))
    .toList();
```

**Approach B — JPQL constructor projection:**

```java
SELECT new com.example.shop.observability.OrderSummary(
    o.id, o.reference, c.name
)
FROM PurchaseOrder o
JOIN o.customer c
```

### 33.1. What Needs to Be Measured?

- SQL executions for both.
- SQL rows and columns.
- Entity loads.
- End-to-end DTO materialization time.
- Heap allocation.
- Serialization time.
- Correctness (identical data).
- Query reusability/maintainability.

### 33.2. When Approach A Remains Appropriate

If business logic needs managed entities to modify/cascade/lock/version, DTO projection is not an equivalent substitute.

### 33.3. When Approach B Is Often Appropriate

Read-only list endpoints needing only a few columns and no lifecycle operations on entities.

### 33.4. Existing L1 Data Changes Results

If the `EntityManager` already manages those Orders/Customers from another operation, an entity query can reuse existing state. An isolated benchmark opening a fresh EM will show a different picture than a long transaction that has already loaded lots of data.

## 34. Measuring When a Request Runs Multiple Query Types

An aggregate dashboard might display:

```text
GET /orders?status=SUBMITTED

Query A: count orders by status       1 SQL
Query B: fetch page order summaries   1 SQL
Query C: fetch totals by order IDs    1 SQL
Total: 3 SQL
```

These three SQL statements can be a more suitable design than a single massive SQL query.

### 34.1. Defining Query Budgets per Use Case

Example expectations:

- List API: 3 SQL, p95 under 150 ms with 50 rows.
- Detail API: 2 SQL, p95 under 100 ms with 1 Order having up to 20 lines.
- Nightly batch: 20,000 SQL with acceptable throughput.

These are **example targets**, not universal standards or measured numbers.

### 34.2. Do Not Rigidly Enforce Budgets Based on Arbitrary Numbers

An extra query to check authorization/tenant may be necessary. If an overly strict budget causes safety checks to be dropped, that is a harmful "optimization".

### 34.3. Correctness + Latency + Resource Usage

A goal to "reduce 3 SQLs to 1" must preserve:

- No missing/extra results.
- Unchanged transaction semantics.
- No duplicates/row explosion.
- Improved latency, or at least no degradation beyond threshold.
- Acceptable memory/DB load.

## 35. Step-by-Step N+1 Investigation Process

Suppose the Orders endpoint becomes slow as the number of Orders grows.

### Step 1 — Gather Symptoms

```text
/orders?limit=10   -> 11 SQL, 50 ms
/orders?limit=50   -> 51 SQL, 180 ms
/orders?limit=100  -> 101 SQL, 330 ms
```

Illustrative numbers. SQL count grows nearly linearly with the number of Orders—a sign of N+1.

### Step 2 — Find Repeated SQL

Log/tracing:

```sql
SELECT id, name FROM customers WHERE id = ?;
```

appears repeatedly within the same request.

### Step 3 — Find the Triggering Code

```java
order.getCustomer().getName();
```

is called while mapping to the response DTO.

### Step 4 — Determine What Data Is Actually Needed

If only the Customer name is needed, DTO projection can be chosen. If a managed Customer is needed for business logic, `JOIN FETCH`/`EntityGraph` can be chosen.

### Step 5 — Make a Small Change

For example, switch to:

```jpql
SELECT new com.example.shop.observability.OrderSummary(
    o.id, o.reference, c.name
)
FROM PurchaseOrder o
JOIN o.customer c
ORDER BY o.id
```

### Step 6 — Re-measure on the Same Dataset

Record SQL count, entity loads, JDBC total duration, p95, heap/GC, and response correctness.

### Step 7 — Add a Regression Test

Set a query budget or performance test on a dataset with **many distinct Customer IDs**, avoiding test data that hides N+1.

### Step 8 — Check Production-Like Load

A single-threaded test might pass while the real system remains slow due to pool contention or DB saturation. Test with representative concurrency.

## 36. Measurement Mistakes That Often Lead to Wrong Conclusions

### 36.1. Test Dataset Too Small

10 Orders may run fast despite N+1. With 1,000 Orders, 1,001 round-trips can cause high latency.

### 36.2. Testing with Only One Customer

L1 caching prevents Customer N+1 from showing up fully.

### 36.3. Measuring Only the Query Method, Excluding Serialization

`LAZY` loading can happen after the method returns.

### 36.4. Treating Hibernate Prepared Count as Absolute SQL Execution Count

`PreparedStatement`s can be reused/batched; the target metric needs a precise definition.

### 36.5. Resetting Hibernate Statistics in Production

`SessionFactory`-wide counters are erased, disrupting observations for other tasks.

### 36.6. Running Concurrent Benchmarks and Subtracting Global Counters

The diff includes activity from other workers, not just the use case under test.

### 36.7. Confusing Entity Load with Result Item Count

A query returning 100 DTOs may not load 100 managed entities.

### 36.8. Confusing a Single SQL Join with Small Data Volume

To-many `JOIN FETCH` can return a huge number of rows.

### 36.9. Failing to Compare Cold vs. Warm Cache

L2 hit rates cause SQL count to fluctuate; conclusions can easily be skewed.

### 36.10. Not Measuring Against the Target DBMS

Query plans, locks, types, indexes, and networking differ.

### 36.11. Enabling TRACE Logging in Benchmarks and Forgetting Log Overhead

Results may be slowed down by instrumentation.

### 36.12. Measuring Only the Average

Tail latency/GC/lock contention are hidden.

### 36.13. Not Measuring Connection Acquisition

The app spends time waiting on the pool, yet the SQL query gets blamed.

### 36.14. Failing to Distinguish SELECT and DML

A write transaction executes multiple SQL statements due to flush/commit, not just the initial query.

### 36.15. Ignoring the Count Query in Pagination

A list API with page metadata may legitimately need two SQL statements.

### 36.16. Replacing All LAZY with EAGER

Can generate many secondary selects or over-fetching in other use cases.

### 36.17. JOIN FETCHing Multiple Collections Simultaneously

Prone to row multiplication, memory pressure, or provider-specific exceptions.

### 36.18. Batch Fetch Size Too Large

Can make SQL `IN` clauses too large or exceed parameter limits.

### 36.19. Not Preserving Equivalent Business Results

Reducing SQL count by returning incomplete data is not an optimization.

### 36.20. Measuring Microbenchmarks with System.currentTimeMillis

Wall-clock adjustments and resolution may be unsuitable. Use `System.nanoTime()` for in-process elapsed measurements.

### 36.21. Treating Database Execution Time as HTTP Latency

Ignores network, ORM hydration, and serialization.

### 36.22. Failing to Define Transaction Boundaries

A timer ending before flush/commit can miss DML costs.

### 36.23. Continuously Evicting Entity Caches in Production to "Test Cold"

Degrades system-wide cache performance and impacts users.

### 36.24. Failing to Keep DB Statistics/Indexes Stable

Two different query plans may result from changing data and statistics, not from the fetch plan.

### 36.25. Attaching Raw SQL/IDs to Metrics

High cardinality and sensitive data exposure risk.

### 36.26. Assuming Every Number from Hibernate Is Standard JPA

Hibernate Statistics is a provider-specific API.

### 36.27. Assuming EXPLAIN ANALYZE Is Always Read-Only

It can execute DML; side effects must be controlled.

### 36.28. Not Checking Returned Row Counts

A single `SELECT` query can still read millions of rows.

### 36.29. Not Measuring Memory

Similar entity counts can have drastically different memory usage across graphs/LOBs/collections.

### 36.30. Optimizing Query Count Alone While Ignoring Total System Cost

Adding complex joins can increase DB CPU even as SQL count drops.

## 37. Practice Exercises

### Exercise 1 — Distinguishing Query Types

A method calls `em.find()` 10 times for 10 different IDs and executes no JPQL.

**Question:** Is `getQueryExecutionCount()` enough to determine the number of SQL statements executed?

**Answer:** No. Use JDBC execution instrumentation or observe actual SQL; the counters have different semantics.

### Exercise 2 — L1 Reuse

Call `em.find(Product.class, 1L)` twice in the same EM.

**Question:** Are two `SELECT`s guaranteed?

**Answer:** No. The second lookup typically reuses the managed entity in L1.

### Exercise 3 — N+1

100 Orders have 100 distinct Customers. Query Orders and then access `Customer.name`; cache is cold.

**Question:** Typical pattern?

**Answer:** One `SELECT` for Orders plus up to ~100 secondary `SELECT`s for Customers if there is no batch/fetch optimization.

### Exercise 4 — Cache Hiding N+1

A test has 100 Orders all belonging to the same Customer.

**Answer:** The test data does not expose N+1 clearly because the Customer can be reused in L1. Add multiple distinct IDs.

### Exercise 5 — JOIN FETCH

Switch to `JOIN FETCH o.customer`.

**Question:** Must entity load count drop from 200 to 100?

**Answer:** No. The application still needs 100 Orders and 100 Customers, even though SQL executions decrease.

### Exercise 6 — DTO Projection

The API only needs Order ID, reference, and Customer name.

**Hint:** Use a JPQL constructor expression / DTO projection to limit entity materialization.

### Exercise 7 — Low Query Count Yet Slow

A join query returns 1 million rows.

**Answer:** Inspect the SQL execution plan, result rows, bytes, heap, and DTO/entity hydration; a single SQL query can still be very heavy.

### Exercise 8 — Collection N+1

50 Orders, each with a `LAZY` Lines collection; a loop calls `getLines().size()`.

**Answer:** Risk of secondary collection fetches. Measure collection fetch count and JDBC SQL executions; consider batch fetching, projections, or fetching by page.

### Exercise 9 — Prepared Count

One `PreparedStatement` is executed twice.

**Answer:** Prepare count does not equal execution count.

### Exercise 10 — Global Hibernate Stats

Test A and Test B share a `SessionFactory` and run concurrently.

**Answer:** Snapshot deltas will be polluted. Isolate the test workload or use appropriate per-request instrumentation.

### Exercise 11 — Query Method Timer

A timer stops when `getResultList()` returns, and then the serializer accesses lazy collections.

**Answer:** The timer excludes SQL generated in the serializer; expand the scope or map DTOs completely before leaving the service.

### Exercise 12 — Write Transaction

A timer is inside a `@Transactional` method; flush happens during interceptor commit after return.

**Answer:** A timer inside the method can miss end-of-transaction costs; use instrumentation wrapping the transaction boundary.

### Exercise 13 — High p95

Mean SQL time is 10 ms, yet p95 request latency is 700 ms.

**Answer:** Check lock contention, pool waits, GC, query count outliers, serialization, and traces.

### Exercise 14 — SQL Plan

A PostgreSQL query is slow in production yet fast on local H2.

**Answer:** Compare DBMS/version, indexes, statistics, dataset, parameters, and actual execution plans.

### Exercise 15 — Pagination

A to-many fetch-join query uses `setMaxResults(50)`.

**Answer:** Check whether pagination is applied in the DB or processed in memory and check for duplicate row risk. Two-step page IDs + batch details can be used.

### Exercise 16 — Cold Cache

A benchmark calls `emf.getCache().evictAll()` in production before each request.

**Answer:** Inappropriate. Run in an isolated test; production needs monitoring of real workloads.

### Exercise 17 — Entity Load Count

A query returns 500 scalar DTOs.

**Question:** Must `entityLoadCount` be 500?

**Answer:** No; DTO projection does not need to materialize the same number of managed entities.

### Exercise 18 — Metric Cardinality

Attaching `orderId` as a tag on a timer.

**Answer:** Avoid; increases cardinality and risks exposing identifiers. Use a small-cardinality operation label.

### Exercise 19 — SQL Logging

Enabling `org.hibernate.SQL` `DEBUG` and manually counting logger lines.

**Answer:** Useful for debugging patterns, but not an accurate counter when logs span multiple lines, are sampled, or mix multiple activities.

### Exercise 20 — Adding a Regression Guard

An endpoint ran 2 SQLs before refactoring, and 52 SQLs for 50 Orders after refactoring.

**Hint:** Identify the repeated SQL fingerprint and add a query-budget test in an isolated workload with distinct associations.

## 38. Self-Check Questions

**1. What are the three main metric groups when measuring JPA performance?**

SQL/query count, duration, and loaded entity count; include rows/cache/heap when appropriate.

**2. Does one repository method equal one SQL statement?**

No.

**3. What does N+1 query mean?**

One query loads root entities and many secondary queries load data dependent on those roots.

**4. Is SQL count always equal to JPQL count?**

No.

**5. Does Hibernate `getPrepareStatementCount()` always equal SQL execution count?**

No, it measures prepared statements according to statistics.

**6. Does Hibernate `getQueryExecutionCount()` represent all SQL?**

You should not assume so.

**7. Which Hibernate API provides ORM statistics?**

`SessionFactory.getStatistics()` returning `org.hibernate.stat.Statistics`.

**8. Which setting enables Hibernate Statistics?**

`hibernate.generate_statistics=true`.

**9. Is Hibernate Statistics a Jakarta Persistence standard?**

No, it is a provider-specific API.

**10. Do global counters automatically isolate individual HTTP requests?**

No.

**11. What tools are typically suitable for counting JDBC executions?**

Instrumentation/DataSource proxy or JDBC tracing at the execution layer.

**12. Does SQL logging accurately measure all durations?**

Not by default.

**13. How can L1 affect SQL count?**

Already-managed entities can be reused without new SQL.

**14. How can L2 affect SQL count?**

A cache hit can avoid querying the database.

**15. Why must both cold and warm caches be measured?**

The two workloads behave differently; one case does not represent the whole picture.

**16. Is entity load count the same as the number of ResultSet rows?**

No.

**17. How many entity types can one SQL query materialize?**

Potentially multiple entity types simultaneously, depending on projection/fetch plan.

**18. What does `JOIN FETCH Customer` usually help with?**

Reduces secondary selects to load `Customer` when the use case needs that association.

**19. Does `JOIN FETCH` necessarily reduce entity count?**

No.

**20. What can DTO projection help with?**

Reduces the amount of entity state that must be materialized when only scalar result fields are needed.

**21. What does pagination help with?**

Limits the number of rows/entities a request needs to process.

**22. Why is pagination with a collection fetch join dangerous?**

Row multiplication, duplicates, or provider-specific in-memory pagination.

**23. How does batch fetching differ from JDBC write batching?**

One groups loading of related data; the other groups DML executions.

**24. Do query latency and request latency differ?**

Yes, a request has many layers beyond SQL.

**25. Should `System.nanoTime()` or `currentTimeMillis()` be used for short elapsed benchmarks?**

`System.nanoTime()`.

**26. Why are p95/p99 important?**

They reveal slow requests in the tail of the distribution.

**27. When is `EXPLAIN ANALYZE` useful?**

When you need to understand the database execution plan and cost of a specific SQL query.

**28. What impact can `EXPLAIN ANALYZE` with `UPDATE` cause?**

It can execute DML; transaction/environment impact must be controlled.

**29. Why are statement fingerprints useful?**

They help group SQL of the same structure and detect a query pattern repeating many times.

**30. Why should `orderId` not be used as a metric label?**

High cardinality and privacy risk.

**31. When should the connection pool be checked?**

When request/JDBC duration is high while DB statement execution is not correspondingly slow.

**32. Why do benchmarks need a stable dataset?**

To make fair comparisons without confusing the effects of data/indexes with code changes.

**33. Why test with many distinct Customer IDs?**

To prevent L1 reuse from hiding N+1.

**34. Why is measuring a single run not enough?**

JIT, cache warming, scheduling, and system noise cause variance.

**35. Should query count be reduced at all costs?**

No. You must preserve correctness and check latency, rows, memory, and DB load.

**36. When should memory/GC be inspected?**

When query count is low yet large graphs are loaded or tail latency is high.

**37. Does Hibernate entity fetch count equal SQL `SELECT` count?**

Not necessarily; the two metrics have different semantics.

**38. What can a timer inside a `@Transactional` method miss?**

Flush/commit cost occurring after method return due to the interceptor.

**39. How do metrics, traces, and DB plans complement each other?**

Metrics show trends, traces show request execution paths, and plans show database-side SQL behavior.

**40. What is the most important JPA performance measurement principle?**

Measure at the right layer, right scope, and same dataset/cache state; combine SQL count, latency, and entity loads rather than optimizing a single number in isolation.

## 39. Synthesis Scenario: Optimizing an Order List API

A commercial application has an endpoint:

```text
GET /api/orders?status=SUBMITTED&page=0&size=50
```

Display requirements:

- Order ID and reference.
- Customer name.
- Number of lines.
- Total amount from snapshot price.
- Payment status.
- Total Orders for pagination.

### 39.1. Initial Implementation

```text
findAllByStatus(Pageable)
       |
       v
Page<PurchaseOrder>
       |
       +-- for each order:
       |      customer.getName()       -> lazy Customer SELECT
       |      order.getLines().size()  -> lazy Lines SELECT
       |      calculate total          -> may initialize Lines
       |      payment.getStatus()      -> lazy Payment SELECT
       |
       v
JSON response
```

Under 50 Orders, this can issue one SQL for the page, one count SQL, and tens or hundreds of secondary selects.

### 39.2. Establishing the Measurement Baseline

Measure:

```text
HTTP request latency p50/p95/p99
JDBC SQL executions per request
Top repeated SQL fingerprints
JDBC total duration
JPA entity loads
Collection fetches
L2 cache hits/misses
Response item count
Response payload size
DB scan/row counts for slow SQL
```

Choose a dataset whose Customers, Lines, and Payments have production-like distributions, rather than a few identical Orders.

### 39.3. Optimization Plan

One feasible approach:

1. Page Order IDs with conditions/filters, keeping stable sorting.
2. Use a projection query joining Customer to retrieve names.
3. Use an aggregate query grouped by Order IDs to get line counts/totals if business semantics allow.
4. Use a batch query to retrieve payment statuses.
5. Map DTOs in the service rather than returning entities directly to the serializer.
6. Run a separate count query if the UI needs the total element count.
7. Preserve authorization/tenant rules in queries/services.

### 39.4. Why Not JOIN FETCH Everything?

If both Lines and Payments are fetch-joined at once, row counts can multiply and pagination becomes complicated. A few controlled queries can be faster.

### 39.5. What Must a Successful Solution Satisfy?

- Same business results as originally.
- Correct authorization and tenant isolation.
- Accurate page size/sorting.
- SQL count grows slowly or stays constant with page size.
- p95 latency improves under realistic workload.
- Entity loads/heap allocation are appropriate.
- DB CPU/IO/rows scanned do not increase excessively.
- Cache is not used to mask stale data.

### 39.6. Setting Up a Regression Guard

In CI:

- Test database created from migrations.
- 50 Orders with distinct Customers.
- Each Order has multiple Lines.
- Clearly defined cache state.
- Per-request SQL execution measurement.
- Assert response correctness.
- Assert a well-justified SQL budget.
- Maintain baseline latency in performance tests with sufficient samples.

### 39.7. Post-Deployment Observation

Monitor:

- p95/p99 request duration.
- Query execution count distribution.
- DB load and waits.
- Connection pool utilization.
- Error rate.
- Cache hit ratio.
- Response size.
- Traffic changes.

If SQL count drops while DB CPU spikes or p99 worsens, re-investigate query plans/rows; do not consider an optimization complete just because one metric looks better.

## 40. Conclusion

Measuring JPA performance is the process of observing **the full consequences of a persistence operation**, not merely counting repository calls appearing in code.

Key takeaways:

1. **Count SQL executions accurately** if the goal is database round-trips; do not treat JPQL count or prepared-statement count as exact synonyms.
2. **Measure duration at the right layer:** database execution, JDBC operation, ORM operation, transaction boundary, and HTTP response are all distinct.
3. **Measure loaded entities and collections** to detect over-fetching, oversized object graphs, and memory issues, without equating them to JDBC rows or DTO count.
4. **Hibernate Statistics is a useful yet provider-specific tool**; counters are typically `SessionFactory`-scoped and require isolated workloads when measuring deltas.
5. **SQL logging and query fingerprints help detect N+1**, while JDBC instrumentation and tracing pinpoint executions/timings at the right scope.
6. **L1/L2 caches can mask or alter SQL count**, so always record cold/warm state.
7. **`JOIN FETCH`, `EntityGraph`, batching, DTO projection, and pagination address different kinds of cost**; choose based on measured data.
8. **One SQL statement is not always faster than multiple SQL statements** if it multiplies rows or hydrates too many entities.
9. **Measure multiple iterations and inspect p95/p99 distributions**, not a single request or average value.
10. **Preserve correctness, transaction semantics, and schema behavior** while optimizing. A query that returns incomplete data or bypasses access checks is not a performance solution.
11. **Establish baselines and regression tests** per defined use case, dataset, provider, and cache state.
12. **Combine metrics, tracing, database execution plans, and integration tests** to reach reliable conclusions.

The ultimate goal is not "achieving 1 query" or "entity load count equals 0", but **delivering the right business data with acceptable latency, database load, and memory cost when the system operates at realistic scale**.
