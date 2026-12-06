# Purpose-Driven Instrumentation and Controlling Observability Overhead in Hibernate

A Java application using Hibernate runs into very familiar scenarios:

- An order-listing API suddenly degrades from tens to hundreds of milliseconds.
- An endpoint returning 20 records emits over 100 SQL statements.
- Even after enabling second-level cache, the database remains heavily loaded.
- The connection pool repeatedly exhausts under concurrent requests.
- Turning on DEBUG during a production investigation spikes log volume and worsens request latency.
- Dashboards report low query counts while the database still executes queries taking seconds.
- Enabling bind-parameter logging accidentally ships emails, tokens, or personal data into centralized logs.

In these situations, "turn everything on to see what happens" feels convenient, yet **observability consumes CPU, memory, I/O, network, storage, and money—and can leak data**. Worse, measuring too much or at the wrong scope leads to wrong conclusions.

**Purpose-driven instrumentation** means starting from a diagnostic question, selecting signals capable of answering it, bounding scope and duration, evaluating overhead, and turning off or dialing back verbosity once sufficient evidence is gathered.

For example:

- Want to know "does the API emit N+1 SQL?" → count SQL per request/test, inspect query shapes, combine Hibernate Statistics and selective tracing.
- Want to know "is slowness from connection waits or slow SQL?" → monitor pool wait/pending, JDBC timings, database execution plans, and transaction duration.
- Want to know "is the cache reducing database load?" → track query cache hit/miss, L2 hit/miss, SQL count, latency, and cache memory.
- Want to know "which specific query is slow in the database?" → enable threshold slow-query logging, tracing, and `EXPLAIN` on the target DBMS.
- Want to know "why do transactions stall?" → inspect transaction boundaries, lock waits, connection hold times, and DB metrics rather than reading Hibernate SQL logs alone.

This lesson belongs to Hibernate's **Observability and Diagnostics** chapter, explaining instrumentation layers, how to choose and enable them in Spring Boot/Hibernate, the real cost of observability, and a repeatable investigation workflow.

> **Version scope:** examples prioritize Hibernate ORM 6.x–7.x, modern Spring Boot/Micrometer, and Jakarta Persistence. Hibernate 5.x uses different logger names and APIs in places. Always verify slow-query, JDBC bind logger, Statistics, Micrometer, and OpenTelemetry configurations against your **exact running versions**. Illustrative latency and log volume numbers are not benchmarks or Hibernate guarantees.

---

## 1. Observability Does Not Mean Logging as Much as Possible

Three signal groups are often called the *three pillars* (plus profiles and DB diagnostics):

| Signal | Primary question answered | Typical data unit | Notable cost |
| --- | --- | --- | --- |
| **Metrics** | Are system trends improving or degrading? | Counter, gauge, histogram | Cardinality, time-series storage, aggregation |
| **Logs** | What happened in a specific event or operation? | Structured log record | Formatting CPU, bytes, I/O, indexing, privacy |
| **Traces** | Which steps did a request take and where did time go? | Span, trace, attributes | Instrumentation, context propagation, ingestion |
| **Profiles** | Which code consumed CPU, memory, or allocations? | Stack samples, allocation samples | Sampling/recording overhead, data storage |
| **Database diagnostics** | What is the DB scanning, locking, waiting on, or executing? | Query plan, slow SQL, waits, statistics | DB CPU, query logs, execution plans |

During an incident, combine signals—**there is no need to turn every layer to maximum verbosity**.

### Example of Picking the Wrong Tool

You want to know why the connection pool exhausts, yet only turn on SQL DEBUG. Seeing thousands of SELECTs still leaves you unsure:

- How many threads are waiting for a connection?
- Are connections held long after SQL finishes?
- Do transactions make network calls while holding connections?
- What is the pool max size vs DB connection limit?
- Is an SQL statement waiting on a row lock or actively executing?

For pool issues, **pool metrics and transaction/DB timings** belong first. SQL logging is only a targeted supplement.

## 2. Start with a Measurable Question

Before editing configuration, write down:

1. **Symptom:** which endpoint is slow, when, and how often?
2. **Hypothesis:** N+1, query plan, locks, cache misses, pool contention, GC, or downstream I/O?
3. **Required signals:** metrics, traces, SQL logs, DB execution plans, or profiler?
4. **Scope:** test environment, one instance, one endpoint, one tenant, or full production?
5. **Granularity:** per-minute aggregates, sampled traces, or full per-query detail?
6. **Budget:** CPU, memory, log MB/s, collector capacity, retention?
7. **Duration:** permanent baseline or time-boxed diagnostic window?
8. **Exit criteria:** what numbers confirm or refute the hypothesis?

Example investigation brief:

```text
Problem:
  GET /api/orders p95 is ~650ms, previously ~120ms.

Hypothesis:
  New DTO still lazily fetches customer per order.

To measure:
  - JDBC statement count for a typical request.
  - SQL statement shapes.
  - HTTP/DB latency.
  - Hibernate entity/collection fetch metrics.

Scope:
  Staging with representative data;
  if production is needed, single instance for 10 minutes only.

Privacy boundary:
  No bind values or raw response bodies logged.

Exit condition:
  Query count grows linearly with Order count
  => N+1 confirmed, fix fetch plan/projection.
```

This template prevents DEBUG from staying on for weeks simply because everyone forgot to turn it off.

## 3. Principle: Measure What Drives Decisions

A metric is useful only when the action it triggers is clear.

Example:

| Signal | If abnormal, what action follows? |
| --- | --- |
| HTTP p95 latency rises | Separate DB wait, execution, and application time |
| JDBC statements/request grows with rows | Check N+1, lazy associations, and query loops |
| Query cache hit ratio drops | Inspect parameter cardinality/invalidation; consider removing cache |
| High L2 cache misses | Review cacheability, capacity, eviction, and query shapes |
| Pool pending/waits rise | Check connection hold times, leaks, concurrency, DB capacity |
| DB lock waits rise | Inspect transaction boundaries and conflicting writes |
| Session count / tx duration rises | Inspect lifecycles, OSIV, long transactions, batch jobs |
| Log bytes/second spikes | Reduce detail/sampling; strip sensitive data |
| Trace spans/request surges | Check per-statement instrumentation and sampling budget |

No single metric proves root cause automatically. For instance, "prepared statement count rose" signals investigation—not automatic N+1 if the request genuinely performs additional business steps.

## 4. Four Measurement Scopes to Distinguish

**Measurement scope** matters just as much as the measured value.

| Scope | Example | Misreading risk |
| --- | --- | --- |
| Entire application/node | `SessionFactory Statistics` | Concurrent requests accumulate together |
| Single Session/transaction | Session metrics/event listeners | One request may open multiple Sessions |
| Single request/trace | HTTP span and JDBC child spans | Misses async/background work or suffers sampling gaps |
| Single DB statement/plan | Slow queries and `EXPLAIN` | Shows SQL only, hiding the ORM call site |

For example, `Statistics.getPrepareStatementCount()` is normally a `SessionFactory`-wide aggregate counter. Capturing before/after across one HTTP request in production serving 1,000 concurrent requests **cannot attribute the delta** solely to that request.

Similarly, one HTTP request can execute two transactions, and one transaction can span multiple Hibernate Sessions. Never equate boundaries without verifying your framework integration.

---

## 5. Path of a Hibernate Operation

Conceptual diagram:

```mermaid
flowchart LR
    A["HTTP / job / message"] --> B["Application service"]
    B --> C["Hibernate Session / EntityManager"]
    C --> D["Dirty checking / ORM query"]
    D --> E["JDBC / Connection pool"]
    E --> F["Database"]
    F --> E
    E --> D
    D --> C
    C --> B
    B --> G["Response / event"]
```

A slow request can stall at:

- Application logic before opening a Session.
- Query construction / ORM materialization.
- Connection checkout from the pool.
- Row/table lock waits.
- Database execution.
- JDBC result transfer.
- Hydrating thousands of entities/collections.
- Dirty checking / flush.
- Serialization / lazy loading after the service method.
- Remote APIs invoked while a transaction stays open.
- Waiting/GC outside the DB.

**Inspecting SQL text alone misses most of these times.** Place measurements at the right points along the path.

## 6. Hibernate SQL Logger: Seeing Hibernate-Generated SQL

In Hibernate 6.x, the standard logger is:

```properties
logging.level.org.hibernate.SQL=DEBUG
```

An entity query:

```java
List<Order> orders = em.createQuery(
    "select o from Order o where o.status = :status",
    Order.class
)
.setParameter("status", OrderStatus.PAID)
.getResultList();
```

may emit SQL like:

```sql
select
    o.id,
    o.status,
    o.customer_id
from orders o
where o.status=?
```

**SQL logs show statement shape**, not necessarily parameter values or database execution duration.

### When to Enable?

- Checking SELECT/UPDATE/INSERT counts.
- Checking whether JOINs appear.
- Seeing if a lazy association emits separate queries.
- Verifying Hibernate uses `OFFSET`/`LIMIT`, batching, or `EXISTS` as expected.
- Checking SQL execution order at flush.
- Cross-checking HQL/Criteria against generated SQL.

### When Continuous Logging Is Unnecessary?

- High-throughput production workloads.
- DB monitoring already provides sufficient query digests and timings for the problem.
- Log ingestion/retention budgets are tight.
- Risk of logs capturing sensitive data, free-form SQL comments, or developer-built literals.

SQL `DEBUG` is a diagnostic tool, **not a mandatory 24/7 log**.

## 7. Do Not Use `hibernate.show_sql` as Primary Production Logging

Some examples use:

```properties
spring.jpa.show-sql=true
```

or:

```properties
spring.jpa.properties.hibernate.show_sql=true
```

Hibernate `show_sql` normally prints SQL to standard output, bypassing standard logging configuration.

Drawbacks:

- Hard to control levels per logger/package.
- Lacks logging framework routing, filtering, and structured metadata.
- Heavy output affects I/O and log shipping costs.
- Interleaves raw SQL with application logs.
- Provides no reliable elapsed time or bind parameters.

Prefer `org.hibernate.SQL` via SLF4J/logging frameworks whenever SQL logging is needed.

### `format_sql` Is Not a Metric

```properties
spring.jpa.properties.hibernate.format_sql=true
```

pretty-prints multi-line SQL for readability without measuring performance. It also multiplies log bytes/lines when logging is enabled.

## 8. Bind Parameter Logging: Use Extreme Caution

Hibernate 6 uses the common bind logger:

```properties
logging.level.org.hibernate.orm.jdbc.bind=TRACE
```

Hibernate 5.x used loggers like:

```properties
logging.level.org.hibernate.type.descriptor.sql.BasicBinder=TRACE
```

Do not enable both mechanically at the same time. Verify your actual Hibernate version and logger categories.

Bind logs can expose:

- Emails, names, addresses, phone numbers.
- Tenant identifiers or internal customer IDs.
- OTP codes, password hashes, and authentication data if bound.
- Personal health/financial details.
- Sensitive search queries.
- Tokens or client-supplied payloads.
- Payment/order workflow contents.

**Never enable JDBC bind TRACE broadly in production** just to "inspect queries." Log readers often outnumber database table readers, and log retention can outlive DB retention.

### Safer Workflow

1. Build fake data fixtures locally or in staging.
2. Enable bind TRACE for a short window.
3. Inspect a single query with controlled parameters.
4. Disable immediately once evidence is collected.
5. Never paste raw logs containing PII into public tickets.
6. If production capture is truly unavoidable, use an approved access workflow with proper sampling and redaction.

For SQL parameter type errors, use targeted integration tests and JDBC metadata rather than tracing all values.

## 9. `org.hibernate.orm.jdbc.extract` Also Carries Data Risk

Some Hibernate 6.x versions include logging categories for JDBC extracted values:

```properties
logging.level.org.hibernate.orm.jdbc.extract=TRACE
```

This is not a general latency tool. It logs data Hibernate reads back from `ResultSet`s, potentially exposing even more data than bind values.

When investigating N+1 or query plans, **extracted-value logs are usually unnecessary**. Measure query shapes and counts first.

## 10. Threshold-Based Slow-Query Logging

Hibernate supports a slow-statement threshold setting in supporting Hibernate 6.x releases:

```properties
spring.jpa.properties.hibernate.log_slow_query=250
```

The illustrative value is **250 milliseconds**. Pick a meaningful threshold grounded in SLOs and latency distributions rather than treating 250ms as universal.

Depending on version and logger config, Hibernate logs slow SQL under categories such as `org.hibernate.SQL_SLOW`:

```properties
logging.level.org.hibernate.SQL_SLOW=INFO
```

### When Slow-Query Logging Helps

- Production suffers from occasional slow SQL statements.
- You want logs focused on outliers instead of every statement.
- You need SQL shapes to inspect execution plans.
- You want to correlate slow SQL spikes with p95 increases.

### What It Misses

Slow SQL thresholds do not automatically capture:

- Waiting on pool connection checkout.
- Java materialization time.
- DTO construction and JSON serialization.
- Remote API calls inside business services.
- Transaction lock waits outside the logged statement if excluded from query timing.
- N+1 where 100 queries take a few ms each yet sum to slow requests.
- JVM CPU/GC pauses.

**An 800ms request might have zero single SQL statements exceeding 250ms.** The culprit may be numerous tiny queries or pool wait.

### For Accurate Diagnosis

Cross-check DB server slow-query logs, `pg_stat_statements` (PostgreSQL) or equivalent query digests, DB wait events, and query plans. They provide different coverage from Hibernate logs.

## 11. SQL Comments to Identify Query Origins

Hibernate attaches SQL comments when enabled:

```properties
spring.jpa.properties.hibernate.use_sql_comments=true
```

Hibernate's query API also offers:

```java
session.createQuery(
        "select o from Order o where o.status=:status",
        Order.class
    )
    .setParameter("status", OrderStatus.PAID)
    .setComment("orders.list-paid")
    .getResultList();
```

**Developer-controlled** comments help match SQL shapes to use cases.

Things to avoid:

- Never put raw user input, tokens, emails, or secrets in SQL comments.
- Avoid per-request unique request IDs in comments if they fragment DB query digests/plan analysis.
- Do not bloat SQL logs with huge comments.
- Note that comment handling in query plans/caches varies by driver/DBMS.

Stable tags like `orders.list-paid` are far more helpful than arbitrary dynamic strings.

## 12. `StatementInspector`: Observing SQL at an Interception Point

Hibernate provides the SPI:

```java
import org.hibernate.resource.jdbc.spi.StatementInspector;

public final class QueryShapeInspector
        implements StatementInspector {

    @Override
    public String inspect(String sql) {
        // Can record query shape/safe correlation.
        // Returning null leaves SQL unchanged.
        return null;
    }
}
```

Configure Hibernate via the appropriate class/instance:

```properties
spring.jpa.properties.hibernate.session_factory.statement_inspector=com.example.QueryShapeInspector
```

A `StatementInspector` runs as Hibernate prepares SQL and can return modified SQL if genuinely needed.

### Important Limitations

- **Does not measure database execution duration directly.**
- Does not see all JDBC bind values.
- Does not run for raw SQL outside Hibernate Sessions (e.g., standalone `JdbcTemplate`).
- Heavy regexes, JSON serialization, or network calls inside `inspect` slow down every statement.
- Never use it to "inject tenant WHERE clauses via string manipulation" without a full parser—it is not a general security solution.

To count SQL per request, prefer targeted test instrumentation or JDBC proxies/tracing instead of embedding heavy logic in a global inspector.

---

## 13. Hibernate Statistics: ORM Counters and Metrics

Hibernate provides the API:

```java
import org.hibernate.SessionFactory;
import org.hibernate.stat.Statistics;

SessionFactory sessionFactory =
    entityManagerFactory.unwrap(SessionFactory.class);

Statistics stats = sessionFactory.getStatistics();
```

Enable collection:

```properties
spring.jpa.properties.hibernate.generate_statistics=true
```

**Treat this as a mode with runtime cost.** It adds counters, tracking, and internal structures to Hibernate. Never leave it enabled on all production nodes without measuring overhead and purpose.

### Common Metrics

```java
long prepared = stats.getPrepareStatementCount();
long entityLoads = stats.getEntityLoadCount();
long entityFetches = stats.getEntityFetchCount();

long collectionsLoaded = stats.getCollectionLoadCount();
long collectionsFetched = stats.getCollectionFetchCount();

long secondLevelHits =
    stats.getSecondLevelCacheHitCount();
long secondLevelMisses =
    stats.getSecondLevelCacheMissCount();

long queryCacheHits =
    stats.getQueryCacheHitCount();
long queryCacheMisses =
    stats.getQueryCacheMissCount();

long queries = stats.getQueryExecutionCount();
```

API names illustrate modern Hibernate ORM; verify against Javadocs for your exact version.

### Accurate Interpretation

| Counter | Indicates | Cannot be directly inferred |
| --- | --- | --- |
| Prepared statements | JDBC statements prepared by Hibernate | SQL from external tools/`JdbcTemplate` |
| Entity load | Entity state loaded | Every entity fetch is N+1 |
| Entity fetch | Loads/fetches outside primary load per Hibernate rules | Every fetch is slow |
| Collection fetch | Collection retrieval | Exact SQL count per API |
| L2 hit/miss | Domain-data cache usage | Request speed always improved |
| Query cache hit/miss | Reuse of cached query results | Cache hit means zero SQL ran |
| Query execution count | Tracked query executions | Total of all JDBC statements in the app |

A `SELECT` can return 1,000 rows, while "entity load" and "SQL prepare" measure **distinct operations**.

## 14. `Statistics` Is Normally `SessionFactory`-Wide

Wrong pattern in busy production:

```java
long before =
    sessionFactory.getStatistics()
        .getPrepareStatementCount();

service.doSomeWork();

long after =
    sessionFactory.getStatistics()
        .getPrepareStatementCount();

System.out.println(
    "Request SQL count = " + (after - before)
);
```

While `service.doSomeWork()` executes, concurrent threads share the same `SessionFactory` and increment counters. The delta **does not belong solely** to this request.

This approach works **only in isolated, sequential tests** where no concurrent requests or background jobs run.

### Measuring Per Request

Choose from:

- Trace-linked JDBC spans via distributed tracing.
- A `DataSource` proxy with request-scoped counters.
- Custom Session event listeners counting statements per Session, mapped accurately to the request.
- Isolated integration tests running one request/transaction at a time after clearing Statistics.

Never label a global `SessionFactory` counter as "SQL per request" in production.

## 15. Reading Per-Query Metrics by Query Key

Hibernate `Statistics` exposes per-query metrics depending on query type and version:

```java
import org.hibernate.stat.QueryStatistics;

String hql =
    "select o from Order o where o.status=:status";

QueryStatistics qs =
    stats.getQueryStatistics(hql);

long executions = qs.getExecutionCount();
long totalRows = qs.getExecutionRowCount();
long maxTime = qs.getExecutionMaxTime();
```

Query key formatting varies across HQL/JPQL/native queries, Hibernate versions, and normalization rules. Never assume every SQL statement is keyed under the exact HQL string you typed.

### Cardinality Risk of Query Statistics

If the app dynamically builds thousands of distinct query strings, tracking per-query stats consumes memory and explodes metric series when exported. One query per unnormalized filter/sort combination spawns numerous keys.

Many Hibernate releases bound or evict retained query statistics. When exporting per-query metrics in production, verify limits/eviction and use **stable query fingerprints**, never attaching parameter values as metric tags.

## 16. Never Reset Global `Statistics` to Measure Production Requests

The API has:

```java
stats.clear();
```

In an isolated integration test, clearing before a scenario simplifies assertions.

In multi-threaded production, clearing `SessionFactory` statistics:

- Wipes counter context for all concurrent requests.
- Breaks dashboard deltas and rates.
- Distorts trends and alerts.
- Still fails to produce a true "request-local counter."

**Never call `clear()` in production controllers/services.** For time windows, compute time-series deltas in your monitoring backend or use request-scoped instrumentation.

## 17. Toggling Statistics Dynamically by Version

Some Hibernate releases let you control statistics via `Statistics`/`SessionFactory` at runtime, e.g.:

```java
stats.setStatisticsEnabled(true);
```

Check version support, framework integration, and operational policies. Never expose a public HTTP endpoint toggling global diagnostics.

If toggled dynamically in production:

- Restrict to privileged operators.
- Audit every enable/disable event.
- Enforce time limits and auto-disable in config/ops tooling.
- Monitor overhead while active.
- Avoid resetting counters indiscriminately.
- Keep a fast rollback if throughput/latency degrades.

Enabling statistics **does not enable SQL bind TRACE**, and vice versa. Measurement layers are independent.

## 18. Session Metrics and Per-Session Logging

Hibernate supports session event listeners and per-Session statistics logging. In supporting versions, logs may show:

```text
Session Metrics {
    ... nanoseconds spent acquiring JDBC connections;
    ... nanoseconds spent preparing JDBC statements;
    ... nanoseconds spent executing JDBC statements;
    ... nanoseconds spent executing JDBC batches;
    ... nanoseconds spent performing flushes;
}
```

This sample illustrates metric types, not guaranteed formatting across versions.

Related settings include:

```properties
spring.jpa.properties.hibernate.session.events.log=true
```

In some versions, emitting session metrics also depends on `generate_statistics`, listener registration, and logger config. Verify actual output in your target environment.

### Advantages

- Reveals JDBC acquire/prepare/execute/batch timings per Session.
- Helpful when testing a single transaction.
- Explains abnormal flush costs.

### Limitations

- One Session does not always equal one request.
- Multiple Sessions per request require correlation.
- "JDBC execute nanoseconds" does not equal end-to-end DB/network/request latency.
- Logging one record **per Session** floods high-throughput systems.
- A long-lived Session can span multiple business operations.

Do not enable session-metrics logging continuously across production without measuring log volume.

## 19. Practice: Comparing SQL Counts in Integration Tests

Suppose a repository returns 20 Orders with Customer names.

Measurement test:

```java
@Test
void orderListAvoidsNPlusOne() {
    Statistics stats =
        entityManagerFactory
            .unwrap(SessionFactory.class)
            .getStatistics();

    stats.clear();

    // Fixture created beforehand; test runs isolated.
    List<OrderListDto> result =
        orderService.listWithCustomerNames(20);

    assertEquals(20, result.size());

    long statements = stats.getPrepareStatementCount();

    assertTrue(
        statements <= 3,
        "Abnormal SQL count: " + statements
    );
}
```

This is a directional example: expected statement counts depend on actual mappings, queries, fixtures, counts, sequences, flushes, or transaction setup.

**Requirements for valid assertions:**

- Test runs isolated, never concurrently against the same `SessionFactory`.
- Fixtures seeded before `stats.clear()`.
- L1 cache effects removed via fresh Session/transaction boundaries.
- Database matches production closely in mappings/dialect.
- No background jobs increment global counters.
- Identical row/association counts across runs.

A rigid rule like "every endpoint max 1 SQL" can be wrong; the goal is preventing unintended query-count regressions.

## 20. Measuring N+1: Observing SQL Count vs Result Size

Suppose:

```java
List<Order> orders =
    em.createQuery(
        "from Order o order by o.id",
        Order.class
    )
    .setMaxResults(50)
    .getResultList();

for (Order order : orders) {
    System.out.println(
        order.getCustomer().getName()
    );
}
```

If the lazy association is unloaded and every Order has a distinct Customer, the app may run:

```text
1 SELECT fetching 50 Orders
+ 50 SELECTs fetching Customers
= 51 SQL statements
```

This is a **possible** count, not mandatory: L1/L2 caches, batch fetching, duplicate Customer IDs, or fetch plans alter exact SQL counts.

### Practical Diagnosis

1. Seed fixtures of 5, 20, and 50 rows with distinct associations.
2. Open a new transaction/Session per run to neutralize L1 cache.
3. Measure SQL count or JDBC spans for each size.
4. Observe how **returned rows** relate to **statements**.
5. Inspect query shapes to identify which association triggers secondary SELECTs.
6. Apply projection, to-one `JOIN FETCH`, or `@BatchSize`/`EntityGraph` as appropriate.
7. Re-measure SQL counts, latency, and transferred rows.

N+1 is a **cardinality scaling pattern**, not merely "more than one SQL statement."

## 21. Fixing N+1 Without Introducing New Problems

For to-one:

```java
List<Order> orders = em.createQuery(
    """
    select o
    from Order o
    join fetch o.customer
    order by o.id
    """,
    Order.class
)
.setMaxResults(50)
.getResultList();
```

To-one `JOIN FETCH` is usually safer with pagination than collection fetch joins.

However:

- Never fetch-join every association reflexively.
- With to-many, JOINs multiply rows and push pagination into memory.
- `EntityGraph` can over-fetch unused fields/associations.
- L2 caches may hide problems in warm runs yet fail under peak misses.
- DTO projections often suit read APIs better.

**Measure SQL count, rows returned, latency, and memory together.** Dropping from 51 to 1 SQL statement by reading a massive Cartesian product is not necessarily faster.

## 22. Statement Preparation and Batching

Hibernate batches INSERT/UPDATEs over JDBC depending on ID strategy, driver, and mappings.

Illustrative config:

```properties
spring.jpa.properties.hibernate.jdbc.batch_size=50
spring.jpa.properties.hibernate.order_inserts=true
spring.jpa.properties.hibernate.order_updates=true
```

Metrics to watch:

- Statement preparations.
- JDBC batch executions.
- DML row counts.
- Transaction duration.
- Database lock contention.
- Persistence context memory / dirty checking.
- Flush cost.

### Do Not Assume Batching Works Just Because `batch_size` Is Set

`GenerationType.IDENTITY`, varying SQL shapes, driver settings, or flush ordering can disable or break batching.

Verify via Hibernate session metrics, JDBC proxies, or driver/DB metrics instead of trusting properties alone.

## 23. Observing Flush and Dirty Checking

When a transaction mutates many entities:

```java
for (Order order : orders) {
    order.markProcessed();
}
entityManager.flush();
```

Hibernate manages the persistence context and emits SQL.

Cost can arise from:

- Dirty checking numerous managed entities.
- Cascade checks.
- Collection diffing / association processing.
- JDBC prepares and batch execution.
- Database locks.
- Entity lifecycle callbacks.
- Audit listeners such as Envers.

A transaction holding hundreds of thousands of managed entities can crawl even without any slow SELECT.

### Batch Processing Tips

- Chunk transactions.
- Flush and clear after each batch when safe.
- Use `StatelessSession` or bulk DML when semantics allow.
- Monitor JVM memory, GC, SQL counts, and lock waits.
- Never swap to bulk DML if business rules require entity callbacks, Envers audits, or entity optimistic locking semantics.

Observing batch jobs properly goes far beyond "how long did each query take?"

## 24. Monitoring the Connection Pool: The Often-Forgotten Layer

Spring Boot apps commonly use HikariCP or another pool. Exact metric names depend on provider/instrumentation; for HikariCP/Micrometer, typical meters are:

```text
hikaricp.connections.active
hikaricp.connections.idle
hikaricp.connections.pending
hikaricp.connections.max
hikaricp.connections.timeout
```

What to watch:

- How long does `active` stay near `max`?
- Do `pending` spikes align with p95 latency spikes?
- Are connection acquisition timeouts occurring?
- Is connection hold time rising despite short SQL executions?
- Is the database `max_connections` limit sufficient?
- Are transactions holding connections across external API calls?

### Distinguishing Signals

```text
High pool pending + normal SQL duration:
    suspect long transactions or pool sizing/concurrency.

High pool pending + high DB lock waits:
    suspect transaction contention.

Low pool active + high API latency:
    suspect application CPU, downstream I/O, or serialization.

High pool active + maxed DB CPU:
    suspect DB saturation / heavy query workload.
```

These are **hypotheses**; cross-check with traces and DB monitoring.

## 25. Connection Leak Detection Should Not Stay Permanently Enabled

HikariCP offers a leak-detection threshold setting:

```properties
spring.datasource.hikari.leak-detection-threshold=20000
```

The illustrative **20-second** threshold warns about long-held connections, not guaranteed leaks.

Legitimate transactions/queries exceeding 20 seconds also trigger warnings. Compare against expected transaction durations.

When enabling:

- Pick a threshold avoiding false alarms.
- Use only for an appropriate diagnostic window.
- Check stack traces for sensitive data.
- Measure overhead and log volume.
- Disable or adjust once resolved.

Never equate "leak warning = forgot to close Connection"; it is often just a long-running transaction.

## 26. Distinguishing Pool Wait from Database Wait

A 700ms request might break down as:

```text
Wait for pool connection:  400ms
Database SQL execution:     50ms
Entity materialization:     80ms
Business code:             120ms
Serialization:              50ms
Total:                     700ms
```

With Hibernate slow SQL threshold set to 200ms, **zero slow SQL logs appear**, yet the API crawls.

Traces or boundary instrumentation expose this clearly.

### Measuring Connection Acquisition Time

Pool metrics, Micrometer timers, and session diagnostics help here. Never wrap `entityManager.find()` in a manual timer and label all elapsed time "SQL duration."

`find()` can involve L1 hits (no SQL), L2 caches, connection checkout, SQL execution, hydration, and callbacks.

---

## 27. Spring Boot Actuator and Micrometer

In Spring Boot, expose metrics via Actuator/Micrometer per version dependencies and configs.

Gradle example:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    implementation("io.micrometer:micrometer-registry-prometheus")
}
```

This is a dependency example; versions are usually managed by the Spring Boot BOM.

Illustrative config:

```properties
management.endpoints.web.exposure.include=health,info,prometheus
management.endpoint.prometheus.access=read-only
```

Actuator access properties **change across Spring Boot versions**; consult the docs. Never copy configs exposing endpoints to the public internet without authentication and network policies.

### Hibernate Metrics in Micrometer

Micrometer includes Hibernate Statistics integrations such as `HibernateMetrics` in corresponding versions.

Explicit registration example:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.binder.jpa.HibernateMetrics;
import jakarta.persistence.EntityManagerFactory;
import org.hibernate.SessionFactory;

@Bean
MeterBinder hibernateMetrics(EntityManagerFactory emf) {
    SessionFactory sf = emf.unwrap(SessionFactory.class);

    return new HibernateMetrics(
        sf,
        "primary",
        Tags.empty()
    );
}
```

This illustrates binder intent; import `MeterBinder` and `Tags` from Micrometer and verify constructor signatures for your Micrometer version. Some Spring Boot versions auto-configure Hibernate metrics, so **do not register a duplicate binder** when the framework already provides equivalent meters.

Meaningful Hibernate metrics typically require `hibernate.generate_statistics=true` and active Hibernate Statistics, depending on binder/auto-config.

### Do Not Rely on Memory for Metric Names

Series and tag names differ across Micrometer/Boot versions. Inspect `/actuator/metrics` or Prometheus scrape output in staging to confirm the **actual metric contract** rather than copying names from another version's tutorial.

## 28. Picking Metric Labels Carefully: Cardinality Matters

A clean metric:

```text
app_order_reads_total{
  outcome="success",
  operation="list"
}
```

A dangerous metric:

```text
app_order_reads_total{
  orderId="123456789",
  email="alice@example.com",
  requestId="req-123",
  rawSql="select ...",
  traceId="..."
}
```

Values changing per request/user/order spawn massive numbers of distinct time series.

### Low vs High Cardinality

| Label | Typical cardinality | Recommendation |
| --- | --- | --- |
| `operation=listOrders` | Low | Suitable |
| `outcome=success/failed` | Low | Suitable |
| `http.status=200/404/500` | Low | Suitable |
| `db.system=postgresql` | Low | Suitable |
| `entity=Order/Customer` | Moderate/bounded | Usually fine |
| `tenantId` | Potentially high | Needs cardinality budget/policy |
| `userId` | High | Avoid as metric label |
| `orderId` | Very high | Avoid |
| `requestId` / `traceId` | Nearly unique | Never use as metric label |
| Raw SQL / bind values | Very high + sensitive | Avoid |

Tenant-level observability may be needed for billing or major tenant SLAs, yet requires **aggregation/bounded labeling strategies** and privacy rules instead of dumping all tenant IDs into Prometheus labels.

## 29. Minimum Baseline Metrics for Database Workloads

To monitor a Hibernate service, a baseline metric set includes:

1. HTTP/request latency distribution, request rate, and error rate.
2. CPU, heap, GC, and thread pool saturation.
3. JDBC pool active/idle/pending/timeout and connection acquisition.
4. DB CPU, locks, waits, connections, and slow queries.
5. ORM entity load/fetch/collection/cache counters when needed.
6. Transaction/connection hold times if instrumented.
7. Query cache / L2 hit-miss-put when caches are active.
8. Log/trace pipeline bytes, ingestion, and drop counts to manage observability costs.

Not every Hibernate counter needs to be exported permanently. Several belong only in targeted investigations.

## 30. Histograms and Percentiles: Watch p95/p99

Average latency hides long tails:

```text
99 requests take 20ms
1 request takes 2000ms

Average ≈ 40ms
p99/p100 is very high
```

When APIs carry SLAs, inspect percentiles like p50/p95/p99 over **sufficiently large sample windows**, alongside throughput and error rates.

### Watch Histogram Costs

- Many buckets × many labels = huge series counts.
- Per-instance p99 on low-traffic pods fluctuates wildly.
- Prometheus summaries and histograms aggregate differently across nodes.
- Never attach raw SQL text or request IDs to timer tags.
- Pick SLA-aligned buckets and enable histograms selectively on key operations.

### Never Equate DB p95 with API p95

SQL p95 and API p95 summarize different sample populations; you cannot add them directly to compute total latency. Use traces to break down individual requests.

---

## 31. Distributed Tracing Connects Requests to JDBC Spans

A request traverses:

```mermaid
flowchart LR
    H["HTTP GET /orders"] --> S["OrderService.list"]
    S --> T["JPA transaction"]
    T --> P["Connection acquisition"]
    P --> J1["JDBC select orders"]
    P --> J2["JDBC select customers"]
    T --> M["DTO mapping"]
    M --> R["HTTP response"]
```

OpenTelemetry or APM tools instrument HTTP, Spring services, JDBC, and database calls depending on agents/libraries.

Traces help answer:

- Which request is slow?
- How many JDBC spans ran?
- Did SQL spans run sequentially or concurrently?
- Were secondary SELECTs issued per entity?
- Did non-Hibernate services take most of the time?
- How long was the transaction span vs JDBC spans?

### Separate "Tracing JDBC" from "Understanding HQL"

JDBC instrumentation sees SQL preparation/execution, yet **does not automatically know which HQL, entity property, or business method triggered the SQL**. Application spans, SQL comments, or extra instrumentation bridge that gap.

### Never Put Raw Bind Values in Span Attributes

Traces usually flow through external collectors. When storing SQL text:

- Redact/sanitize sensitive literals or comments.
- Omit PII/secret parameters.
- Cap attribute sizes.
- Prevent span attributes from turning into per-user unique PII records.
- Enforce separate retention and access policies.

OpenTelemetry semantic conventions and agent behavior evolve across releases; inspect actual exported attributes.

## 32. Trace Sampling: Controlling Cost

At 1,000 requests/second with 20 JDBC spans each, full tracing generates massive span volume.

Sampling approaches:

- **Head-based sampling:** decides early when a trace starts; usually cheaper.
- **Tail-based sampling:** decides after observing latency/errors; great for slow traces yet demands collector buffering and memory.
- **Rate limiting:** caps traces/second per service/route.
- **Error-focused sampling:** retains higher percentages of failing traces.
- **Endpoint-specific sampling:** concentrates on an endpoint under investigation.
- **On-demand diagnostic windows:** raises sampling briefly, then dials back.

### Key Trade-Offs

- Low head sampling misses rare bugs.
- Tail sampling adds collector memory and infrastructure cost.
- Sampling cuts stored traces, not necessarily all in-process instrumentation overhead.
- Aggregated metrics must continue tracking system-wide trends even at low trace sampling.
- Never compute exact total request counts from sampled traces without understanding sampling weights.

**Increase sampling purposefully**, never leaving high rates on after incidents close.

## 33. Log Sampling Must Also Follow Rules

Not every log category is eligible for sampling.

**Candidates for sampling:**

- Repetitive `DEBUG` logs for normal queries.
- SQL shape logs during investigations.
- Verbose `INFO` traces for operations already covered by metrics.
- Rate-limited non-security warnings by pattern.

**Never sample or drop arbitrarily:**

- Mandatory security/compliance audit events.
- Data loss or integrity violation errors.
- Required transaction outcome audit records.
- Critical alerts requiring complete diagnostic trails.

Diagnostic logging and compliance audit logging serve **two distinct purposes**. Saving observability cost never justifies dropping required audit evidence.

## 34. Real Cost of SQL Logging

Suppose a system handles:

```text
Requests/second:          200
SQL statements/request:    10
Average bytes/log record: 300
```

A simple estimate:

```text
200 × 10 × 300 = 600,000 bytes/second
≈ 51.8 GB/day (decimal)
```

That is **SQL text alone**, excluding:

- Bind-value logs.
- Extracted-result logs.
- Stack traces.
- Trace spans.
- Backend indexing overhead.
- Compression/replication.
- Metadata and request context.
- Multi-day retention.

If bind/extract TRACE multiplies record count several-fold, total cost skyrockets.

### Cost Formula

```text
bytes/day =
  requests/second
  × statements/request
  × log_records/statement
  × average_bytes/record
  × 86,400 seconds/day
```

When budgeting, plug in **measured** figures from real workloads rather than treating illustrative numbers as fixed production forecasts.

## 35. Logging Can Skew Benchmarks

With `DEBUG` active, a system may:

- Allocate strings/objects to format SQL.
- Hit lock contention inside logging appenders.
- Write massive bytes to disk/network.
- Increase allocations and GC.
- Trigger async log queue backpressure.
- Prolong JDBC/request execution paths.

Comparing two Hibernate strategies:

```text
A: SQL DEBUG enabled
B: SQL DEBUG disabled
```

and declaring B faster due to a better query plan is **methodologically invalid**: observability configs differed.

Proper benchmarking:

1. Measure baseline under normal production-like observability.
2. Enable one instrumentation layer at a time.
3. Measure the instrumentation's own overhead.
4. Compare A/B under identical observability settings.
5. Warm up properly with representative data and concurrency.
6. Check collector/appender backpressure.

### Disabling Logs Does Not Always Eliminate Overhead

An instrumentation agent may still build spans/timers before sampling/export decisions. Check agent flags and profile to confirm residual overhead.

## 36. Track Observability Cost as Its Own SLO

An observability budget table might track:

| Item | Metric to track | Example action on breach |
| --- | --- | --- |
| Application CPU | % increase after enabling diagnostics | Reduce detail/sampling |
| Request p95/p99 | Regression vs baseline | Turn off non-essential diagnostics |
| Heap/GC | Allocations, GC pauses, retained heap | Cut stats cardinality / traces |
| Log ingestion | MB/s and bytes/day | Filter SQL DEBUG, shorten window |
| Trace ingestion | Spans/s, dropped spans | Lower sampling/attributes |
| Monitoring storage | Series count/retention | Drop high-cardinality tags |
| Collector queue | Pending/dropped/export errors | Apply backpressure plan |
| Privacy/security | PII incidents/access scope | Redact and tighten access |

Budgets need not share one global number; tailor them to your workload, infrastructure, and SLOs.

## 37. SQL Fingerprinting Instead of Storing Raw SQL

Statements:

```sql
SELECT * FROM orders WHERE id = 101;
SELECT * FROM orders WHERE id = 102;
```

differ in literals yet share the same **shape**:

```sql
SELECT * FROM orders WHERE id = ?;
```

Normalized query fingerprints:

- Reduce metric cardinality.
- Group latency/throughput by SQL shape.
- Surface statements consuming the highest total time.
- Avoid storing sensitive values.
- Track plans/costs per pattern.

Database engines provide query digests/IDs or statement stats; APMs provide vendor-specific normalization.

### Never Write Naive SQL Regexes

SQL contains strings, comments, quoted identifiers, `IN` lists, JSON operators, and dialect syntax. Simple regex substitution of numbers/letters breaks fingerprints or misses PII.

When stable canonicalization is required, rely on supported DB/APM parsers—never build a naive `replaceAll` parser inside `StatementInspector`.

## 38. Top Queries by Total Time Differ from Top Queries by Max Time

Suppose:

| Query shape | Calls | Average | Total time |
| --- | ---: | ---: | ---: |
| A | 1,000 | 3ms | 3,000ms |
| B | 5 | 300ms | 1,500ms |
| C | 100 | 10ms | 1,000ms |

Query B is slowest per execution, yet Query A consumes the most total DB time in the same window.

Perspectives:

- **Max/p99:** isolates user-facing tail outliers.
- **Total execution time:** isolates resource-burning workloads.
- **Execution count:** exposes N+1 / query chatter.
- **Rows scanned/returned:** exposes poor indexes/plans.
- **Lock wait:** exposes contention rather than CPU.
- **Affected endpoints:** guides prioritization by user impact.

Never fix only the "single slowest query" when a query called millions of times drives system saturation.

## 39. Query Plans: Hibernate Does Not Replace the Database Optimizer

Hibernate generates SQL, yet the DBMS chooses the execution plan.

When SQL is slow:

1. Capture SQL shape and controlled bind patterns.
2. Measure frequency and real latency.
3. Run `EXPLAIN` on a production-equivalent database.
4. Inspect indexes, row estimates, joins, sorts, spills, statistics, and lock waits.
5. Check plans across parameter cardinalities/distributions.
6. Fix SQL/indexes/mappings, then re-measure end-to-end.
7. Never trust one plan when production uses parameter-sensitive plans.

### `EXPLAIN ANALYZE` Can Execute the Query

On many DBMSs, `EXPLAIN ANALYZE` runs the statement to gather runtime numbers. For DML, this creates side effects/locks unless transactionally controlled.

Never run `EXPLAIN ANALYZE UPDATE/DELETE` carelessly in production; use authorized test environments or controlled rollback plans per DBMS rules.

---

## 40. Reading Cache Metrics Purposefully

Hibernate includes:

- L1 cache: Session Persistence Context.
- L2 cache: shared entity/collection state per `SessionFactory`/provider.
- Query cache: results of cacheable queries with cache keys and invalidation.
- Query plan cache: compiled query metadata/plans, not result rows.

Each layer is measured differently.

### L2 Cache Ratio

```java
long hits = stats.getSecondLevelCacheHitCount();
long misses = stats.getSecondLevelCacheMissCount();

double hitRatio =
    hits + misses == 0
        ? 0.0
        : (double) hits / (hits + misses);
```

Hit ratios can mislead:

- 99% hits in one tiny region do not represent the full workload.
- One large-entity miss can cost more than many small-entity hits.
- List queries still run SQL to find IDs even when entity states sit in L2.
- Caches can serve stale data if external SQL bypasses invalidation.
- Caching adds memory/GC/network cost.

**Never judge cache value by hit ratio alone.**

## 41. A Query Cache Hit Does Not Guarantee Zero SQL

In some Hibernate versions/layouts, the query cache stores only entity identifiers (`SHALLOW`). When L2 entity state is missing, Hibernate loads each entity via SQL.

Measure together:

```text
Query cache hits/misses
L2 entity/collection cache hits/misses
Prepared statements / DB executions
End-to-end request latency
Cache memory / eviction
```

If query cache hits are high while SQL counts stay high, check L2 misses and unfetched lazy associations.

Hibernate 6.5+ introduces `hibernate.cache.query_cache_layout` (`AUTO`/`FULL`/`SHALLOW`); do not apply this property on unsupported Hibernate releases. When changing layouts, benchmark memory and SQL counts rather than guessing.

## 42. Cache Miss Spikes After Deployments

A deployment can cause:

- Changed query plans.
- Cold L2/query caches.
- Rotated cache regions.
- Altered entity types/fields.
- Many concurrent requests reloading the same data.
- Connection pool stalls from cache stampedes.

### How to Investigate

1. Compare misses/puts before and after deploy.
2. Check cache evictions and memory.
3. Check JDBC statement rates and DB CPU.
4. Check p95 latency on cache-dependent endpoints.
5. Check write/invalidation rates.
6. If cache warm-up is required, implement rate-limited warm-up rather than flooding startup.

Do not assume "low cache hit ratio after restart" is a bug; cold starts are a normal operational state requiring SLO planning.

## 43. Never Expose Query Strings as Metric Tags

A query:

```text
select o from Order o where o.note like :keyword
```

can spawn huge variants if dynamic HQL embeds inputs. Putting full SQL or user keywords in metric tags explodes time series.

Remedies:

- Use normalized query names or operation names.
- Bound exported business endpoints and SQL fingerprints.
- Keep raw SQL inside controlled diagnostics, never as metric labels.
- Keep high-cardinality metadata in traces/logs with retention and access policies.
- Monitor metrics backend series counts and cardinality.

High cardinality raises bills and can destabilize monitoring backends, turning observability itself into an outage vector.

## 44. Structured Logging and Correlation IDs

A structured record beats free-form text:

```json
{
  "timestamp": "2026-11-15T07:15:00Z",
  "level": "WARN",
  "service": "order-api",
  "operation": "orders.list",
  "traceId": "example-trace-id",
  "durationMs": 680,
  "sqlStatements": 42,
  "outcome": "slow"
}
```

This record is illustrative; log `sqlStatements=42` only when backed by reliable per-request instrumentation. Never attach a global production Statistics delta to a request log.

### Useful Metadata

- Operation/route (templated route, not raw ID paths).
- Trace ID / correlation ID.
- Outcome/status.
- Duration.
- Standardized error classification.
- Tenant tier/region when needed and authorized.
- Query fingerprint or named query label.
- Version/build/deployment environment.

### Keep Out of Logs

- Raw SQL parameters containing secrets/PII.
- Passwords, tokens, authorization headers.
- Full request/response bodies unless under a strict security workflow.
- Full serialized entities traversing lazy graphs.
- High-cardinality labels in metrics.

## 45. Open Session in View Can Skew Observation Scope

When `Open Session in View` (OSIV) is enabled, the Session remains open during controller/serialization rendering.

Example:

```text
Service.transaction:
  SELECT orders

JSON serialization:
  getCustomer().getName()
  -> Lazy SELECT customers
```

Measuring SQL only inside the service method misses SELECTs triggered during serialization.

### How to Detect

- Trace the entire HTTP request, not only the service transaction.
- Inspect SQL logs/statement spans during serialization.
- Test actual endpoint DTO/JSON serialization.
- Run with OSIV disabled in suitable environments to expose out-of-transaction lazy access.
- Avoid returning managed entities directly when DTOs work.

Never rely on OSIV to paper over N+1; it masks architectural flaws and extends Session lifetimes.

## 46. Connection Pool, ORM, and Database Are Three Layers to Reconcile

A dashboard showing only Hibernate Statistics misses:

- SQL from `JdbcTemplate`.
- Queries from other ORMs.
- ETL or migration jobs.
- DB admin traffic.
- Connections used by other apps.
- Database locks held by external writers.

A dashboard showing only DB metrics cannot tell which endpoint or Java call site emitted the query.

Connect them across layers:

```text
HTTP operation
    -> Trace/requestId
    -> Hibernate/JDBC statement shape
    -> Pool instance
    -> DB query ID / trace markers
    -> DB plan/wait metrics
```

This linkage may be partial unless SQL comments/tracing are configured. Build correlation around actual available tooling rather than assuming spans automatically match DB query IDs.

## 47. Measure Production Only When Production Data Is Necessary

Not every problem reproduces on H2 or local fixtures:

- Real index/selectivity distributions.
- Transaction lock contention.
- Connection pool saturation.
- GC on large entity graphs.
- JDBC driver/network latency.
- Replica lag.
- Clustered cache behavior.
- Parameter/tenant query plan skew.
- High-concurrency batch insert throughput.

Still, that does not justify enabling TRACE across all of production. Instead:

1. Use aggregate production metrics as baseline.
2. Enable thresholded slow SQL logging.
3. Boost trace sampling selectively for the affected endpoint.
4. Limit to one instance/canary if needed.
5. Build anonymized representative datasets for staging.
6. Run controlled targeted reproductions.
7. Remove temporary diagnostics once concluded.

**Production observability should escalate in tiers**, never jumping straight from "nothing" to "dump all raw data."

---

## 48. Tiered Instrumentation from Cheapest to Most Expensive

Reference ladder:

| Tier | Signal | Examples | Characteristics |
| --- | --- | --- | --- |
| 0 | Baseline low-cardinality metrics | HTTP latency, pool, DB health | Always on |
| 1 | Intentional aggregate ORM metrics | Hibernate Statistics/Micrometer | Evaluate overhead before broad enablement |
| 2 | Slow-query / error logs | SQL slow thresholds, exception classes | Bounds to outliers |
| 3 | Sampled JDBC tracing | Subset of requests, endpoint-specific | Links requests to SQL |
| 4 | Targeted SQL `DEBUG` | Single instance / short window | High log volume |
| 5 | Bind/extract `TRACE` or deep profiler | Staging / redacted diagnostic session | High cost and privacy risk |

These are not absolute costs: 100% APM sampling with 50 spans/request can cost more than well-filtered SQL DEBUG, and a stats collector tracking unbounded query keys consumes heavy memory. Still, **starting with cheap signals and escalating only when warranted** is sound practice.

### Escalation Criteria

Escalate only when the current tier fails to answer the question:

- Pool pending climbs → check transactions and DB waits.
- Slow SQL logs pinpoint query shape → run `EXPLAIN` without bind TRACE.
- Call site unclear → sampled traces / static SQL comments.
- Parameter-dependent plan suspected → targeted sanitized parameter repro.

## 49. Playbook: Endpoint Showing Signs of N+1

**Symptom:** p95 climbs proportionally with page size.

**Step 1:** Measure endpoint latency and returned rows.

**Step 2:** In an isolated test, enable Hibernate SQL DEBUG and/or Statistics.

**Step 3:** Run page sizes 5, 20, and 50 and count SQL statements.

**Step 4:** Identify secondary SELECTs keyed by customer or order line ID.

**Step 5:** Fix with DTO projections, to-one `JOIN FETCH`, `EntityGraph`, or batch fetching per use case.

**Step 6:** Re-run with identical data/concurrency and compare SQL counts, rows processed, and p95.

**Step 7:** Disable DEBUG and keep a query-count regression test.

### Required Summary

Never write just "N+1 fixed." Record:

```text
Before:
  pageSize=50, 51 SQL, p95=...

After:
  pageSize=50, 2 SQL, p95=...

Regression protection:
  integration test query count + API latency dashboard
```

Fill in real measured numbers, never tutorial examples.

## 50. Playbook: Connection Pool Exhausted

**Symptom:** request timeouts and rising pool pending counts.

**Step 1:** Inspect active/idle/pending/timeout and DB `max_connections`.

**Step 2:** Identify service routes or batch jobs running long transactions.

**Step 3:** Inspect traces: connection checkout, SQL waits/execution, and remote calls.

**Step 4:** Inspect DB locks and slow queries.

**Step 5:** Tighten transaction boundaries, eliminate remote calls holding connections, fix slow queries/locks, or size the pool per DB capacity.

**Step 6:** Load test at representative concurrency.

### Common Misdiagnosis

Bumping `maximumPoolSize` from 20 to 200 without checking DB capacity often just shifts the bottleneck into the database and worsens contention.

Base changes on measurements of concurrency, connection hold times, and throughput—never "pool ran out, so double the pool."

## 51. Playbook: Slow Query with Few ORM Statements

**Symptom:** only 2 SELECTs/request yet DB time dominates.

**Step 1:** Enable an appropriate slow-query threshold or read DB query digests.

**Step 2:** Gather SQL shapes and safe parameter distributions.

**Step 3:** Run `EXPLAIN` on the target DBMS.

**Step 4:** Check missing indexes, bad joins, sorts, full scans, row estimates, parameter selectivity, and lock waits.

**Step 5:** Improve indexes, SQL, projections, or schema.

**Step 6:** Benchmark on realistic data and check impact on other queries.

Do not start by enabling bind/extract TRACE, as normalized SQL shapes and DB plans usually diagnose this cleanly.

## 52. Playbook: Low Second-Level Cache Hit Rate

**Symptom:** DB load stays high despite enabling L2 cache.

**Step 1:** Confirm which entities/collections are actually cacheable.

**Step 2:** Check L2 hit/miss/put by region, plus evictions and capacity.

**Step 3:** Check whether queries load by ID or still run SQL searching for IDs.

**Step 4:** Check write rates causing constant invalidations.

**Step 5:** Check cluster/network and cache serialization costs.

**Step 6:** Compare throughput, DB SQL, latency, and memory with and without L2.

### Valid Outcome

"Remove L2 cache from entity X" is often the right decision when an entity mutates frequently, hit rates stay low, and cache overhead outweighs gains. Never force every entity into L2 just to boost coverage metrics.

## 53. Playbook: Long Hibernate Transactions

**Symptom:** high active pool count, rising latency, prolonged database locks.

**Step 1:** Measure transaction duration, connection hold time, and DB lock waits.

**Step 2:** Separate ORM query time from business logic time.

**Step 3:** Hunt for network calls, thread waits, or blocking calls inside `@Transactional`.

**Step 4:** Check flush/dirty-checking costs across large numbers of managed entities.

**Step 5:** Narrow transaction boundaries, chunk batch processing, or redesign workflows around business invariants.

**Step 6:** Run fault/retry and concurrency tests.

Never split one transaction into multiple smaller ones arbitrarily when business rules demand atomicity; evaluate invariants and consistency first.

## 54. Playbook: Batch Job Suddenly Slow

**Symptom:** importing 100,000 rows slows down after an upgrade.

Check:

- Hibernate/JDBC batch size.
- Identity vs sequence ID strategy.
- Entity count in the Persistence Context.
- Flush/clear cadence.
- Entity listeners / Envers overhead.
- Index/constraint/trigger costs.
- DB WAL/redo and lock contention.
- GC allocations.
- Newly enabled SQL logging/observability.

Especially if runtime jumped right after turning on bind TRACE, measure logging overhead before blaming Hibernate mappings.

## 55. When Is a Profiler Needed?

When DB execution time is small yet API latency or CPU is high:

- JFR/async-profiler reveals CPU hotspots.
- Allocation profiling highlights entity hydration, proxies, and DTO serialization.
- Heap dumps reveal sessions/persistence contexts retaining excessive managed entities.
- Thread dumps expose lock contention or blocked I/O.

Profilers vary in overhead. Prefer supported, controlled sampling/profiling configs in production; heap dumps hold sensitive in-memory data and demand strict protection.

### Do Not Use SQL Logs to Explain CPU-Only Slowdowns

A query fetching 100,000 rows can run fast on the DB while Java object instantiation and JSON serialization cost heavily. Diagnose those via profiling and row/allocation metrics, not `EXPLAIN` alone.

---

## 56. A/B Testing Observability Tiers

An overhead measurement experiment:

```text
Scenario A: default metrics only
Scenario B: + Hibernate Statistics
Scenario C: + slow SQL logging
Scenario D: + sampled JDBC tracing
Scenario E: + SQL DEBUG
```

Under identical workload, measure:

| Metric | A | B | C | D | E |
| --- | --- | --- | --- | --- | --- |
| Throughput | Measure | Measure | Measure | Measure | Measure |
| Request p95 | Measure | Measure | Measure | Measure | Measure |
| CPU | Measure | Measure | Measure | Measure | Measure |
| Heap/GC | Measure | Measure | Measure | Measure | Measure |
| Log MB/s | Measure | Measure | Measure | Measure | Measure |
| Spans/s | Measure | Measure | Measure | Measure | Measure |
| Dropped telemetry | Measure | Measure | Measure | Measure | Measure |

This is an experimental design, not measured data within this lesson. Changing Hibernate version, DB schema, or request mix at the same time prevents attributing overhead cleanly.

### Base Conclusions on Load Curves

At 50 requests/s, logging cost may look invisible; at 2,000 requests/s, log shippers/collectors can bottleneck. Test across representative concurrency levels rather than single-user local runs.

## 57. Plan for Safely Enabling Diagnostics in Production

Short runbook:

1. Confirm the incident, timeframe, affected endpoint/tenant tier, and SLO.
2. Check baseline metrics and DB health.
3. Pick one priority hypothesis.
4. Choose the minimum telemetry needed to test it.
5. Audit risks of capturing PII, bind values, or secrets.
6. Obtain operational approvals where required.
7. Restrict instance, endpoint, time window, and sampling.
8. Assign rollback/disable configs and an owner.
9. Enable and watch instrumentation's own overhead.
10. Collect metrics, correlating time ranges and request traces.
11. Disable or reduce instrumentation.
12. Document conclusions, redacted evidence, and action items.
13. Add regression tests or right-sized alerts.
14. Purge or expire diagnostic artifacts per retention policy.

**A finished investigation ends in the "temporary instrumentation turned off" state**, not merely a screenshot of a slow query.

## 58. Never Expose Diagnostic Toggles via Public Endpoints

Anti-pattern:

```java
@GetMapping("/debug/enable-all-sql-logs")
public void enable() {
    // Enables global SQL/bind TRACE for all users.
}
```

Risks:

- Anyone can spike system load.
- Sensitive data leaks into logs.
- Zero auditability or operator accountability.
- No time bounds.
- Uncontrolled cluster-wide impact.
- Turns into a cost/DoS attack vector.

If runtime toggles are required, use privileged ops/config interfaces with RBAC, time-bounded settings, change audits, and rollback. Prefer controlled deployment/config management over public HTTP routes.

## 59. Redaction Must Happen Before Sensitive Data Leaves the Process

Strategies:

- Avoid collecting bind values altogether.
- Log only query fingerprints.
- Allowlist stable attributes.
- Mask fields in structured logs.
- Tokenize identifiers per policy.
- Restrict collector access and retention.
- Treat traces/profiles/heap dumps as sensitive internal data.

Weak approach:

```text
Log everything and figure out how to delete PII in the UI later.
```

Once data flows through shippers, queues, and storage backups, late redaction cannot guarantee purging every copy.

**Source-level data minimization beats post-ingestion masking**, especially for bind/extract TRACE.

## 60. Avoid Skewed Measurements from Caches/Warmup

When benchmarking a query:

- The first run warms JVM/JIT, connection pool, query plan cache, L1/L2, and DB buffer cache.
- Subsequent runs hit L1 or L2 and emit different SQL.
- Query cache may return cached result sets.
- Database plans and statistics can shift post-migration.
- Warmed idle pools differ from cold startup.

A sound test specifies clearly:

```text
Cold cache or warm cache?
Same Session or new Session?
Same parameters?
Same result cardinality?
Same isolation/transaction context?
Same DB query plan/data distribution?
Same observability settings?
```

Never compare "cold Hibernate 5" against "warm Hibernate 6" and attribute the gap to version differences.

## 61. Session Lifecycle and Closed Contexts

An `EntityManager`/Session may span wider scopes via OSIV, background workers, or long transactions, altering metric counts and log timestamps.

Example:

```text
HTTP request A
    -> Transaction 1 / Session S1
    -> Transaction 2 / Session S2

HTTP request B
    -> Session S3 spanning serialization
```

If session metrics log upon Session close, records appear **after** the service method returned. Use `requestId`/`traceId` correlation to link them accurately.

Never assume an SQL log line belongs to the immediately preceding request in multi-threaded logs.

## 62. Limitations of Custom-Built Instrumentation

Hand-rolling a JDBC proxy, `StatementInspector`, or interceptor gives fine control, yet must account for:

- Concurrent threads and requests.
- Transaction/Session vs request boundaries.
- Prepared statement lifecycles.
- Async/Reactive context propagation.
- Named queries, native SQL, and stored procedures coverage.
- Connection acquire vs execute timing.
- Bind-value redaction.
- SQL normalization.
- Batching and generated keys.
- Resource cleanup and backpressure.

When supported libraries like Micrometer, OpenTelemetry, or existing JDBC proxies fit, prefer them to cut maintenance burden. If writing custom instrumentation, keep it minimal, measure its overhead separately, and ensure it never alters SQL semantics.

## 63. Do Not Confuse Observability with Auditing

**Observability:**

- Why is the API slow?
- How many SQL queries ran?
- How many connections are pending?
- What is the cache hit ratio?

**Audit/compliance:**

- Who modified an order?
- Who accessed sensitive records?
- Was the action allowed or denied?
- Is the evidence log tamper-resistant?

Never rely on sampled traces/logs as mandatory compliance evidence, nor retain verbose `DEBUG` SQL logs for years as a makeshift audit trail.

You can use correlation IDs to link observability and audit records, yet **retention, integrity, and completeness requirements differ**.

---

## 64. Common Mistakes When Instrumenting Hibernate

### Mistake 1: Leaving `show_sql` Enabled Indefinitely in Production

Causes massive log volumes and bypasses log pipelines.

**Fix:** use structured loggers with proper levels, time windows, and scope.

### Mistake 2: Enabling Bind TRACE to Find N+1

N+1 is visible from query shapes and counts, without values.

**Fix:** count statements and spot repeated secondary SELECTs first.

### Mistake 3: Enabling Extracted-Value TRACE Without PII Review

Risks leaking raw database reads.

**Fix:** never collect unless strictly necessary and protected.

### Mistake 4: Reading Global `getPrepareStatementCount()` as SQL/Request

Concurrent requests increment the same counter.

**Fix:** use per-request tracing or isolated tests.

### Mistake 5: Calling `stats.clear()` from Production Controllers

Corrupts metrics across the entire `SessionFactory`.

**Fix:** clear only in isolated tests; use time-series deltas in production.

### Mistake 6: Assuming Hibernate Statistics Covers Raw JDBC

`JdbcTemplate` and external tools bypass Hibernate Statistics.

**Fix:** combine with datasource/DB instrumentation.

### Mistake 7: Enabling Only Slow-Query Logs and Missing N+1

Many tiny SQL calls add up to slow requests.

**Fix:** track statement counts and request traces.

### Mistake 8: Watching Only Average Latency

Hides long tails and outliers.

**Fix:** track percentiles, error rates, and throughput.

### Mistake 9: Judging L2 Cache Solely by Hit Ratio

Memory, GC, secondary SQL, and invalidation can still cost heavily.

**Fix:** measure end-to-end impact.

### Mistake 10: Putting Full SQL Text in Metric Labels

Explodes series counts and risks PII leaks.

**Fix:** use bounded query fingerprints/operation names.

### Mistake 11: Using `tenantId`/`userId`/`orderId` as Unbounded Tags

Uncontrolled cardinality and privacy risk.

**Fix:** bounded dimensions; keep IDs in protected logs/traces.

### Mistake 12: Tracing at 100% Assuming Sampling Is Free

Instrumentation, export, and collectors carry real cost.

**Fix:** measure baseline overhead and configure sampling intentionally.

### Mistake 13: Tail Sampling Without Collector Buffer Sizing

Collectors run out of memory and drop spans.

**Fix:** capacity plan and alert on dropped telemetry.

### Mistake 14: Evaluating Query Plans on H2 While Production Runs PostgreSQL

Dialects, indexes, and planners differ.

**Fix:** test on the real DB engine with representative data.

### Mistake 15: Running `EXPLAIN ANALYZE UPDATE` Carelessly in Production

Executes actual SQL and creates locks/mutations.

**Fix:** run in authorized non-production environments.

### Mistake 16: SQL DEBUG Slows the App and Gets Blamed on Hibernate Regression

Observability settings differed between runs.

**Fix:** run A/B tests with identical observability settings.

### Mistake 17: Forgetting OSIV/Serialization SQL After Service Return

Measuring only the service method misses lazy SELECTs.

**Fix:** trace full HTTP requests or map to DTOs.

### Mistake 18: Logging Session Metrics Continuously Without Volume Bounds

Every Session adds a large record.

**Fix:** restrict by environment and time window.

### Mistake 19: Measuring Queries Inside One Session

L1 cache hides JDBC work, giving unrepresentative counts.

**Fix:** separate and specify cold vs warm Session runs.

### Mistake 20: Equating Prepared Statement Count with Query Execution Count

The two counters measure different concepts.

**Fix:** understand semantics and correlate multiple metrics.

### Mistake 21: Tracking Only Max SQL Time

A tiny query executed millions of times can cost far more overall.

**Fix:** monitor total time, call count, and percentiles.

### Mistake 22: Increasing Pool Size Before Checking Transaction Hold Times

Shifts bottlenecks onto the DB.

**Fix:** inspect pool waits, locks, and concurrency.

### Mistake 23: Treating `StatementInspector` as an Execution Timer

It inspects SQL at preparation time, not full JDBC execution.

**Fix:** use JDBC timings, DB stats, and traces.

### Mistake 24: Putting User Input in SQL Comments

Exposes data and fragments query fingerprints.

**Fix:** restrict comments to stable developer-defined labels.

### Mistake 25: Copying Metric Names from Docs for Other Versions

Binders/Boot/agents change meter names and tags.

**Fix:** verify actual emitted series on your stack.

### Mistake 26: Ignoring Monitoring Backend Indexing Limits

Querying over bloated series slows or breaks dashboards.

**Fix:** enforce cardinality and retention limits.

### Mistake 27: Retaining Incident Logs/Traces Too Long

Increases storage costs and prolonged PII risk.

**Fix:** enforce retention and cleanup policies.

### Mistake 28: Turning Off All Logs to Cut Costs

Loses incident visibility and mandatory forensic evidence.

**Fix:** keep baseline metrics, errors, and security audits; trim redundant diagnostics.

### Mistake 29: Enabling Global Diagnostics with No Owner to Disable

Overhead lingers long after incidents close.

**Fix:** enforce time-boxed changes and explicit rollback owners.

### Mistake 30: Failing to Convert Findings into Regression Guards

The same N+1 returns in the next release.

**Fix:** add integration tests, bounded alerts, and query/latency budgets.

---

## 65. Practice 1 — Set a Measurement Goal

An endpoint has p95=600ms. Write three independent hypotheses:

- N+1.
- Connection pool contention.
- A full table scan SQL query.

For each hypothesis, select the minimal telemetry needed and clear confirmation/refutation criteria.

## 66. Practice 2 — Hibernate SQL DEBUG

Locally or in staging, enable:

```properties
logging.level.org.hibernate.SQL=DEBUG
```

Run the list-Orders query and record:

- Number of statement shapes.
- Joins present.
- Whether secondary Customer SELECTs fire.
- Whether pagination uses `LIMIT`/`OFFSET`.

Disable DEBUG afterward.

## 67. Practice 3 — Safely Test Bind TRACE

Using fake data, enable `org.hibernate.orm.jdbc.bind=TRACE` on Hibernate 6.x. Observe how values print and identify privacy risks.

Draft a rule forbidding broad production bind logging without authorization and controls.

## 68. Practice 4 — Using Hibernate Statistics

Enable:

```properties
spring.jpa.properties.hibernate.generate_statistics=true
```

In an isolated test, read via `Statistics`:

- Prepared statement count.
- Entity load/fetch counts.
- Collection fetch count.
- Query cache / L2 cache hit/miss if caching is active.

Explain which counters are `SessionFactory`-wide and when deltas are valid.

## 69. Practice 5 — N+1 Across Three Page Sizes

Seed 5, 20, and 50 Orders with distinct Customers. Count SQL for each.

If statements scale with rows, fix the fetch plan/projection and re-measure without altering cache settings between runs.

## 70. Practice 6 — Slow-Query Threshold

In staging, choose a meaningful threshold. Enable `hibernate.log_slow_query` and run:

- One genuinely slow query.
- Many short queries inside one request.

Explain why the second scenario misses the slow-query logger even though the overall request is slow.

## 71. Practice 7 — Measuring Pool Pending

Generate concurrent load (safely in staging) and watch Hikari metrics. Compare:

- Pool wait time.
- SQL execution time.
- Transaction duration.
- Request latency.

Propose fixes targeting the real bottleneck rather than just bumping pool max.

## 72. Practice 8 — Micrometer/Actuator

In a Spring Boot project, expose the metrics endpoint in a secured environment. Inspect actual emitted Hikari, JVM, HTTP, and Hibernate binder series.

Avoid adding a binder that duplicates auto-configuration.

## 73. Practice 9 — Tracing a Request

Use OpenTelemetry/APM with low sampling to inspect one list-Orders request.

Note the JDBC span count and where Customer SELECTs occur. Never export bind values or PII.

## 74. Practice 10 — Cardinality

Compare time series counts between:

```text
db.query{operation="orders.list",outcome="ok"}
```

and:

```text
db.query{requestId="unique-per-request"}
```

Explain why the second breaks metrics backends.

## 75. Practice 11 — Calculating Log Budgets

Suppose 200 requests/s, 10 SQL/request, 300 bytes/record.

Compute bytes/day and factor in bind/extract logs, metadata, compression, and retention. Design sensible sampling and time windows.

## 76. Practice 12 — Cache Usefulness

Measure query cache hits/misses, L2 hits/misses, SQL count, and p95 before and after enabling caches.

Explain why a query cache hit can still trigger SQL when L2 misses.

## 77. Practice 13 — JFR or Allocation Profiler

Build a query returning many entity fields/collections. Compare DB execution time with Java CPU/allocations.

Find a case where DTO projections improve performance even without lowering SQL count.

## 78. Practice 14 — Observability A/B Comparison

Under identical workload, enable progressively:

- Baseline only.
- Statistics.
- Slow-query logging.
- Sampled JDBC tracing.
- SQL DEBUG.

Measure p95, CPU, GC, and log MB/s to quantify each layer's cost in your environment.

## 79. Practice 15 — Diagnostic Shutdown Runbook

Write a runbook specifying:

- Owner.
- Goal/hypothesis.
- Instance/endpoint scope.
- Sensitive data exclusions.
- Time window.
- Metric overhead guardrails.
- Rollback/disable procedure.
- Evidence and conclusions.

Practice enabling and disabling in staging before using in production.

---

## 80. Self-Check Questions

**1. What is "purpose-driven instrumentation"?**

Choosing signals and verbosity driven by a specific diagnostic question, bounded scope, cost budget, and exit criteria.

**2. How do metrics differ from logs?**

Metrics track aggregate trends/counters/distributions; logs capture discrete event records with different cost and detail profiles.

**3. When are traces most useful?**

When tracking which steps/spans a request traverses and where time is spent across boundaries.

**4. What does Hibernate `org.hibernate.SQL` show?**

SQL shapes generated by Hibernate—useful for spotting JOINs and N+1.

**5. Should `show_sql` be used as primary production logging?**

Usually no; prefer a logging framework with levels and policies.

**6. What is the standard bind logger in Hibernate 6?**

`org.hibernate.orm.jdbc.bind` at `TRACE`.

**7. Why is bind TRACE sensitive?**

It can capture PII, secrets, and confidential business data.

**8. Does Hibernate 5 use the same bind logger as Hibernate 6?**

Not necessarily; Hibernate 5 used `BasicBinder` and older category names.

**9. Does slow-query threshold logging catch N+1 of many short SQL calls?**

Not necessarily.

**10. What does `hibernate.generate_statistics` do?**

Enables Hibernate statistics collection at `SessionFactory` scope per supported mechanisms.

**11. Is `getPrepareStatementCount()` a single request's SQL count?**

Not under concurrent production traffic; it is normally a global counter.

**12. Should `stats.clear()` be called inside production controllers?**

No; it resets shared statistics.

**13. Why must N+1 be measured across varying row cardinalities?**

Because secondary SELECTs typically scale with the number of accessed entities/associations.

**14. Does `StatementInspector` directly measure database execution time?**

No; it inspects SQL text during preparation.

**15. What is `hibernate.use_sql_comments` for?**

Adding comments to help identify SQL origins when enabled and configured.

**16. Why shouldn't SQL comments contain request IDs or emails?**

It leaks data and fragments query fingerprints/monitoring.

**17. Why does API p95 not equal SQL p95?**

They measure different populations and execution boundaries.

**18. Does high pool pending prove SQL is slow?**

No. It can stem from long transactions or pool sizing/concurrency.

**19. Why doesn't raising max pool size always fix outages?**

DB capacity, locks, or contention may be the real bottleneck.

**20. Does a high L2 cache hit ratio prove an API is fast?**

No; query SQL, materialization, network, and other overhead still exist.

**21. Does a query cache hit guarantee zero JDBC execution?**

No, especially when L2 entity loads or lazy associations are needed.

**22. What causes high metric cardinality?**

Labels with unbounded values such as `requestId`, `userId`, raw SQL text, or entity IDs.

**23. Where do `traceId`s belong?**

In traces and properly secured logs—never as per-series metric labels.

**24. How do head sampling and tail sampling differ?**

Head decides before a trace finishes; tail decides after observing outcomes, requiring collector buffers and extra infrastructure cost.

**25. Does sampling eliminate all instrumentation overhead?**

No; instrumentation and aggregation still incur cost prior to export filtering.

**26. May mandatory security audit logs be sampled arbitrarily?**

No; follow audit and completeness policies.

**27. Can `EXPLAIN ANALYZE` execute DML?**

Yes on many DBMSs; handle side effects carefully.

**28. Why do cold/warm caches matter in benchmarks?**

L1/L2, DB buffers, query plans, and JVM warmup drastically alter SQL counts and timings.

**29. When is a profiler needed instead of SQL logs?**

When DB time is low yet CPU, allocations, GC, or Java materialization are high.

**30. Should DEBUG stay on permanently across all of production?**

No, unless benefits are proven, costs bounded, and data protected.

**31. What should you watch while observability is enabled?**

Its own CPU, p95, GC, log MB/s, spans/s, and collector drops.

**32. What must you measure before declaring a cache effective?**

Cache hits/misses, SQL counts, latency, memory/GC, and invalidation rates.

**33. Do Session metrics equal HTTP request metrics?**

Not necessarily; one request can open multiple Sessions and vice versa.

**34. Why shouldn't raw SQL strings serve as tags?**

High cardinality and sensitive data exposure.

**35. What deliverables conclude a successful investigation?**

Confirmed hypothesis/measurements, root cause, verified fix, regression guard, and disabled/dialed-back temporary diagnostics.

---

## 81. Practical Rollout Checklist

Before enabling detailed observability in a Hibernate system:

1. [ ] Clear diagnostic question and testable hypothesis defined.
2. [ ] Exact Hibernate, Spring Boot, Micrometer, and agent versions verified.
3. [ ] `SessionFactory` counters distinguished from per-request/per-Session data.
4. [ ] Baseline HTTP/DB/pool/JVM metrics established.
5. [ ] Cheapest signal capable of answering the question selected.
6. [ ] Metrics/slow-query preferred before full SQL `DEBUG` when sufficient.
7. [ ] Sensitive bind/extract `TRACE` avoided unless strictly controlled.
8. [ ] Thresholds, sampling, instance scope, and time windows defined.
9. [ ] Tracing includes trace IDs, spans, and proper context propagation.
10. [ ] Metric labels stay within cardinality budgets and contain no PII.
11. [ ] SQL comments/fingerprints exclude raw user inputs.
12. [ ] Cache stats and query counts interpreted per version/layout.
13. [ ] Pool metrics evaluated alongside DB waits and transaction durations.
14. [ ] Way to observe SQL outside Hibernate Statistics exists when applicable.
15. [ ] Benchmarks hold cache warmup and observability settings constant.
16. [ ] Overhead of instrumentation and collectors measured.
17. [ ] Alerts monitor log/trace backend congestion or drops.
18. [ ] Access controls, redaction, and retention configured for logs/traces/profiles.
19. [ ] Named owner and shutdown plan assigned for temporary diagnostics.
20. [ ] Findings recorded as reproducible evidence.
21. [ ] Regression tests/alerts added to prevent recurrence.
22. [ ] Mandatory audit/security logs left unsampled per policy.
23. [ ] Logger names and metric series verified rather than assumed across versions.
24. [ ] Temporary instrumentation disabled or dialed back post-investigation.

## 82. Summary

- **Instrumentation is a tool for making decisions, not an end in itself.**
- Start from **symptoms, hypotheses, scope, and required signals** before changing log levels.
- **Hibernate SQL `DEBUG`** reveals query shapes; bind/extract `TRACE` carries steep privacy risks and higher overhead.
- **Hibernate Statistics** provides helpful counters yet is normally `SessionFactory`-scoped; never read global deltas as per-request SQL counts under concurrency.
- **Slow-query logging** catches SQL outliers yet can miss N+1 composed of many short statements.
- **Micrometer, pool metrics, distributed tracing, and DB diagnostics** complement one another to decompose request latency.
- **Cardinality and PII** are strict boundaries whenever exporting SQL, traces, or metrics.
- **Sampling and time-boxed diagnostics** bound cost, though they never erase all instrumentation overhead.
- **Measure observability's own overhead** via CPU, p95, allocations/GC, bytes, and collector drops.
- **Never optimize solely for SQL count or cache hit ratio**; what matters is throughput, latency, DB load, and correctness.
- **Always plan to disable temporary diagnostics** and convert findings into regression tests and alerts.

**Final takeaway:** when investigating Hibernate performance, the right question is not "what extra logs can we turn on?" but **"what is the smallest signal that proves or refutes this hypothesis at acceptable cost and risk?"** A strong observability strategy is detailed enough to isolate root causes, lean enough to run sustainably, and safe enough never to turn diagnostics into a data leak or new bottleneck.

---

## References for Version Verification

1. [Hibernate ORM 6.6 User Guide — Statistics and SQL logging](https://docs.hibernate.org/orm/6.6/userguide/html_single/Hibernate_User_Guide.html#statistics): logging categories, SessionFactory statistics, and measurement mechanisms.
2. [Hibernate ORM 6.6 Javadocs — Statistics](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/stat/Statistics.html): counters, control methods, and query statistics.
3. [Hibernate ORM 6.6 Javadocs — StatementInspector](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/resource/jdbc/spi/StatementInspector.html): SQL interception prior to prepare.
4. [Hibernate ORM 6.6 Javadocs — AvailableSettings](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/cfg/AvailableSettings.html): Hibernate settings, including query/statistics/SQL logging.
5. [Spring Boot Actuator Metrics Reference](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Micrometer integration and HTTP/JVM/JDBC pool/Hibernate metrics per version.
6. [Micrometer Reference](https://docs.micrometer.io/micrometer/reference/): meter types, histograms, tags, and instrumentation.
7. [OpenTelemetry Java Documentation](https://opentelemetry.io/docs/languages/java/): instrumentation, traces, sampling, and context propagation.
8. [HikariCP Configuration](https://github.com/brettwooldridge/HikariCP): pool metrics, connection timeouts, and leak-detection settings.

Official documentation is the reference for verifying exact property, logger, and API names; choosing instrumentation levels and enabling them in production still depends on workload, data governance, budgets, and empirical measurement.
