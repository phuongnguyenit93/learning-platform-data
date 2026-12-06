# Distinguishing Slowness Caused by the ORM, Network, Connection Pool, or Database

A Spring Boot endpoint using Hibernate returns HTTP 200 but takes 4 seconds. Checking logs, you see the `SELECT` took only 30 ms inside the database. Can you conclude Hibernate is slow? Not necessarily. The request may have **waited 3 seconds for a connection in the pool**, spent extra time transferring data over the network, or spent Java CPU hydrating tens of thousands of entities. Conversely, if Hibernate logs 200 `SELECT` statements, a database running each query very quickly can still make the endpoint slow due to total round-trips.

Thus, the question **"Is the ORM slow or is the database slow?"** should never be answered by intuition or a single log line. Place measurements at **the exact boundaries of each layer**:

- **ORM/application:** query preparation, dirty checking, flush, lazy loading, mapping `ResultSet` into entities/DTOs, serialization.
- **Connection pool:** waiting for a connection, opening new connections, connection hold time, pool saturation.
- **Network/protocol:** DNS/TCP/TLS on new connections, round-trip latency, result transfer, proxy/load balancer delays, and network errors.
- **Database:** parse/plan, execution, index/table scan, lock wait, disk I/O, CPU, temp spills, transaction commit/WAL.
- **Outer layers:** HTTP queues, executor queues, GC pauses, downstream calls, response serialization.

This lesson belongs to the **Observability and Diagnostics** chapter for Hibernate/JPA, presenting how to isolate causes, construct measurements across request/SQL/transaction boundaries, interpret Hibernate Statistics, HikariCP metrics, and database execution plans, and prove hypotheses through controlled experiments. PostgreSQL and Spring Boot examples are representative; map to equivalent tools for other databases, drivers, or Hibernate versions.

---

## 1. Where Does a "Slow" Request Pass Through?

~~~mermaid
flowchart LR
    A["HTTP request"] --> B["Controller/service"]
    B --> C["Transaction/EntityManager"]
    C --> D["Acquire connection from pool"]
    D --> E["Hibernate/JDBC prepare SQL"]
    E --> F["Network round-trip"]
    F --> G["Database: lock/plan/execute/IO"]
    G --> H["Transfer ResultSet"]
    H --> I["Hibernate hydrate entities/DTO"]
    I --> J["Service mapping/serialization"]
    J --> K["HTTP response"]
~~~

The actual path can loop repeatedly: a request can issue 1, 20, or 500 SQL statements; a transaction can flush when a query runs; a connection can be held across multiple SQL statements or acquired/released depending on connection handling mode.

### 1.1. Meaningful Latency Decomposition

For a simple query, conceptually:

\[
T_{\text{query observed}}
\approx
T_{\text{acquire}}
+ T_{\text{JDBC/ORM prep}}
+ T_{\text{round-trips}}
+ T_{\text{DB work/wait}}
+ T_{\text{result transfer}}
+ T_{\text{hydrate}}
\]

However, this is a **mental model**, not a formula for mechanically adding raw metrics. Timers can overlap:

- A timer around `repository.findAll()` usually covers acquisition, SQL, network, and hydration.
- A JDBC timer around `executeQuery()` may exclude reading the entire `ResultSet`.
- Hibernate query metrics count differently from HTTP timers.
- Database `EXPLAIN ANALYZE` excludes Java mapping and HTTP serialization.
- A trace can contain nested spans; summing child span durations easily **double-counts**.

Define the exact *start/end* of each measurement before comparing numbers.

### 1.2. Example Timeline

~~~text
HTTP request: 1,300 ms
  0–45 ms     authentication + service logic
  45–845 ms   waiting to acquire connection from pool
  845–890 ms  JDBC/SQL + network + database
  890–1,180 ms Hibernate hydrating many rows
  1,180–1,300 ms DTO mapping + JSON serialization
~~~

If you only see a 20 ms database query and conclude "DB is fast, Hibernate must be slow," you missed **800 ms of pool wait**. Measure the layers first.

### 1.3. Observed Slow Layer vs Root Cause Can Differ

High pool wait does not mean pool configuration is the root cause. Database locks or slow queries can make transactions hold connections longer, exhausting the pool and inflating wait times.

~~~text
DB lock wait
   -> transactions hold connections longer
   -> active pool hits max
   -> other requests wait on acquisition
   -> p99 HTTP latency rises
~~~

Simply raising `maximumPoolSize` can let more transactions into the DB and worsen lock contention. **Where slowness is observed** differs from **what is causing the slowdown**.

## 2. Distinguishing Latency, Throughput, Concurrency, and Saturation

These four concepts are related yet distinct:

| Concept | Example | Question answered |
|---|---|---|
| **Latency** | Request takes 1.2 seconds | How slow is each individual unit of work? |
| **Throughput** | 800 requests/second | How much work completes per unit time? |
| **Concurrency** | 150 active requests | How many tasks are in flight simultaneously? |
| **Saturation** | Pool pending=40, active=max=20 | How overloaded/queued is the resource? |

### 2.1. Percentiles Matter More Than Averages

~~~text
Before incident:
  p50 = 70 ms
  p95 = 180 ms
  p99 = 350 ms

During incident:
  p50 = 72 ms
  p95 = 900 ms
  p99 = 5,200 ms
~~~

Average latency might barely budge while 1% of requests crawl. DB locks, GC, pool queues, and network retransmissions show up most clearly in tail latency.

Measure p50/p95/p99 by endpoint/query shape and time window, recording sample counts. A p99 computed from 20 requests has limited statistical value.

### 2.2. Low Throughput Does Not Imply Low Latency

A system with few requests can still be slow if one query runs for 90 seconds. Conversely, raising concurrency can boost throughput up to a knee, after which saturation spikes p99 without increasing throughput.

### 2.3. Little's Law as a Capacity Sanity Check

In steady state, approximately:

\[
L = \lambda W
\]

Where `L` is tasks in the system, `λ` is arrival/completion rate, and `W` is time spent in that system.

For example, if each transaction holds a connection for 100 ms on average at ~100 transactions/second, the **average number of connections in use** is roughly:

\[
100 \times 0.1 = 10
\]

This is an average-load sanity check, **not an exact pool-sizing formula**: bursts, tail latency, transactions holding multiple connections, headroom, and DB capacity all still apply.

## 3. Initial Symptom-Identification Matrix

| Measured symptom | Primary suspects | Evidence to inspect |
|---|---|---|
| High HTTP p99, high pool acquire p99 | Pool exhaustion / long connection holds | Hikari active, idle, pending, usage; DB waits |
| Hibernate emits hundreds of SELECTs per request | N+1 or unintended lazy loading | SQL count per request, stack, fetch plan |
| Single SQL statement very slow on DB | Execution plan/IO/lock/CPU | `EXPLAIN`, `pg_stat_statements`, wait events |
| SQL fast on DB, slow returning ResultSet to app | Network transfer or too many rows | Bytes, result cardinality, JDBC fetch/hydration |
| Low query count, high Java CPU/alloc | Hydration, mapping, JSON/GC | JFR, profiler, heap allocation |
| Slow only under rising traffic | Saturation, locks, pool/DB max | Concurrency, pending queue, DB active sessions |
| Slow only on cold start | Connection creation/DNS/TLS/JIT/cache | Connection creation time, handshakes, warm-up |
| Slow only against remote-region DB | RTT/transfer | Network path, per-query latency, packet metrics |
| Slow flush/commit, fast SELECTs | Writes, locks, WAL, FK/index maintenance | Transaction spans, DB waits, storage metrics |
| Query fast in dev, slow in prod | Data volume/stats/indexes/plans/config | Actual rows, `EXPLAIN ANALYZE`, environment diffs |
| Occasional connection acquire timeouts | Pool queue/leak or downstream holding tx | Hikari timeouts, pool usage, thread dumps |
| Slow after deploying extra lazy properties | N+1 or serialization | SQL per request, DTO mapping, entity graph |

This is a **list of hypotheses**, not conclusions. Gather evidence at each layer, especially when multiple causes combine.

## 4. Building Minimal Instrumentation Across Four Boundaries

To separate causes, observe:

1. **HTTP/service duration:** from request arrival to response sent.
2. **Connection acquisition duration:** from code requesting a connection until the pool grants it.
3. **JDBC execution/result processing duration:** driver SQL execution and application result reading, clearly defined.
4. **Database server duration/wait breakdown:** DB execution time, lock waits, I/O, CPU, commit.

Supplement with:

- SQL statements per request/transaction.
- Returned rows, transferred bytes, hydrated entities/collections.
- Transaction connection hold time.
- Pool active/idle/pending and connection creations/timeouts.
- JVM CPU, allocation rate, GC pauses.
- DB CPU, disk, IOPS, locks, temp spills, and backend session count.

### 4.1. A Simple Application-Layer Measurement

~~~java
long start = System.nanoTime();

try {
    List<OrderView> result =
        orderQueryService.findForOrganization(orgId);

    return result;
} finally {
    long elapsedNanos = System.nanoTime() - start;
    metrics.recordServiceElapsed(elapsedNanos);
}
~~~

`System.nanoTime()` is suited for durations because it is monotonic; `Instant.now()`/wall clock is for timestamps, not ideal for durations across clock adjustments.

**Note:** This timer wraps the service operation and can include pool wait, SQL, network, and mapping. It **does not isolate Hibernate time**.

### 4.2. Define Units Before Comparing

| Metric | Unit | Includes |
|---|---|---|
| `http.server.requests` duration | ms/s | HTTP handler depending on instrumentation |
| `hikaricp.connections.acquire` | ms/s | Pool acquisition |
| JDBC statement timer | ms/s | Varies by driver/wrapper and when ResultSet is read |
| DB `mean_exec_time` | ms | Server execution aggregate of normalized statement |
| `hikaricp.connections.usage` | ms/s | Time application holds the connection |
| ORM entity load count | entities | Entity loads, not time |
| Request SQL count | SQL executions | Statements, not business queries |

Never add all duration columns unconditionally; many timers have parent/child relationships.

## 5. Constructing Structured Distributed Traces

A good trace looks like:

~~~text
HTTP GET /orders                   1450 ms
  ├─ Auth                            25 ms
  ├─ OrderService.list             1390 ms
  │    ├─ Hikari acquire            920 ms
  │    ├─ SQL SELECT                 110 ms
  │    ├─ ORM hydration              210 ms
  │    └─ DTO mapping                 80 ms
  └─ JSON serialization              35 ms
~~~

Illustrative figures only; spans can overlap, so child sums do not necessarily equal parent duration.

### 5.1. Where Does Trace Context Travel?

- HTTP inbound → service method.
- Transaction/job context.
- JDBC calls.
- External HTTP/gRPC.
- Async executors.
- Message producers/consumers.
- Background schedulers.

If trace context is not propagated across `@Async` or queues, you may see fast requests alongside slow jobs in disconnected traces. Configure propagation per framework and security policy.

### 5.2. Trace IDs Are Not Tenant/Security Credentials

Attach minimal metadata:

~~~text
operation = listOrders
db.system = postgresql
db.operation = SELECT
query.fingerprint = ...
request.id = ...
organization.scope = ... (if policy permits)
~~~

Avoid putting raw SQL bind values, passwords, JWTs, emails, or business PII in spans. Tenant IDs often have high cardinality; trace/log usage differs from metric labels.

### 5.3. Sampled Traces Do Not Capture All p99 Behavior

Sampling can miss rare, very slow requests. Combine histograms, slow logs, error metrics, slow-query traces, and an appropriate sampling policy. Never dismiss an incident where p99 keeps rising based on one healthy trace.

## 6. Spring Boot / Micrometer: Observing the Pool and HTTP

Illustrative configuration:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus
  metrics:
    distribution:
      percentiles-histogram:
        http.server.requests: true
spring:
  datasource:
    hikari:
      pool-name: orders-pool
      maximum-pool-size: 20
      connection-timeout: 3000
~~~

With Spring Boot Actuator, Micrometer, and HikariCP configured for metrics support, metrics are exposed according to version/registry naming.

**Do not expose actuator metrics/prometheus to the public internet** without authentication and security policies.

### 6.1. Key HikariCP Metrics

| Common metric | Type | Diagnostic role |
|---|---|---|
| `hikaricp.connections.active` | Gauge | Connections currently in use |
| `hikaricp.connections.idle` | Gauge | Idle connections |
| `hikaricp.connections.pending` | Gauge | Threads waiting for a connection |
| `hikaricp.connections.max` | Gauge | Pool limit |
| `hikaricp.connections.acquire` | Timer | Time to obtain a connection from the pool |
| `hikaricp.connections.usage` | Timer | Time connection stays checked out |
| `hikaricp.connections.creation` | Timer | Time to create a connection |
| `hikaricp.connections.timeout` | Counter | Acquisition timeout count |

Metric names/units/tags may be transformed by registries (e.g., Prometheus naming conventions differ from Micrometer's internal names). Verify `/actuator/metrics` or the active registry.

### 6.2. Watch `pool-name` Cardinality

Attaching `pool-name` to metrics is helpful when pool counts are small. In database-per-tenant setups with thousands of pools, per-tenant metric labels cause massive cardinality. Design dedicated aggregation/observability mechanisms instead.

### 6.3. Read Hikari Pending and Active at the Same Timestamp

A snapshot:

~~~text
active  = 20
idle    = 0
pending = 35
max     = 20
~~~

indicates the pool is saturated and queueing. Still check **why usage duration is high**: SQL locks, long transactions, external calls inside transactions, connection leaks, or a pool sized too small for valid load.

## 7. Hibernate Statistics: How Much Work Is the ORM Doing?

In Hibernate, enable Statistics during diagnostic windows:

~~~properties
hibernate.generate_statistics=true
~~~

Or in Spring Boot:

~~~yaml
spring:
  jpa:
    properties:
      hibernate:
        generate_statistics: true
~~~

Supported versions allow reading:

~~~java
import org.hibernate.SessionFactory;
import org.hibernate.stat.Statistics;

Statistics s = sessionFactory.getStatistics();

long queries = s.getQueryExecutionCount();
long prepared = s.getPrepareStatementCount();
long entitiesLoaded = s.getEntityLoadCount();
long entityFetches = s.getEntityFetchCount();
long collectionsFetched = s.getCollectionFetchCount();
long flushes = s.getFlushCount();
long connectionsObtained = s.getConnectCount();
~~~

### 7.1. What Scope Do Statistics Have?

These counters typically aggregate per `SessionFactory`, not automatically per HTTP request. With 200 concurrent requests, before/after counter deltas around one request **are polluted by other requests**.

When you need SQL count per request, use trace/request-scoped instrumentation at the JDBC layer, or single-threaded integration tests with controlled concurrency.

### 7.2. `getQueryExecutionCount()` Differs from `getPrepareStatementCount()`

- `getQueryExecutionCount()` relates to ORM query executions by query/statistics API rules.
- `getPrepareStatementCount()` reflects JDBC statement preparations.
- `getEntityLoadCount()`/`getEntityFetchCount()` reflect entity loads/fetches.
- `getCollectionFetchCount()` reflects collection fetches.

Counters **do not necessarily rise 1:1** because of persistence context, caching, prepared statement batching, native queries, and Hibernate version. Do not assume "100 entity loads means 100 SQL queries" without verifying.

### 7.3. Enabling Statistics Has Overhead

Detailed statistics/logging incurs overhead and is `SessionFactory`-wide. In production, use sampling, profiling windows, or observability configs with measured overhead. Never leave SQL/bind TRACE on indefinitely just "to be sure we have data."

### 7.4. Hibernate Slow-Query Logging

Some Hibernate lines include dedicated slow SQL query logging settings/loggers; exact property names and measurement capabilities vary by Hibernate version. If used, verify **the exact measurement boundary** of the logger: it does not automatically capture the full HTTP request or pool queueing before SQL is sent.

## 8. SQL Logs Are Not Execution Time Logs

Enabling SQL logs:

~~~yaml
logging:
  level:
    org.hibernate.SQL: DEBUG
    org.hibernate.orm.jdbc.bind: TRACE
~~~

helps identify:

- Which SQL statements were emitted.
- Statement order.
- N+1 queries.
- Unexpected flush/UPDATEs.
- Whether tenant predicates are present.

However:

- A `DEBUG` SQL line **does not include duration by itself**.
- Bind `TRACE` can expose passwords, access tokens, addresses, and personal data.
- Heavy logging can slow the system and skew benchmarks.
- SQL appearing in logs does not prove the transaction committed.

### 8.1. What Is Needed to Time JDBC Execution?

Options include:

- OpenTelemetry JDBC instrumentation compatible with your driver/framework.
- A timed DataSource proxy/wrapper.
- Supported driver-level diagnostics.
- Sampled slow SQL logs with execution durations.
- Database-side statement statistics.

Clarify whether timing wraps `executeQuery()`, `executeUpdate()`, `ResultSet.next()`, or the full transaction. A proxy timing only execute calls may **omit row-by-row fetching time** when a `ResultSet` is read lazily/streamed.

### 8.2. Be Careful with SQL Normalization

Two statements differing only in bind values:

~~~sql
SELECT * FROM orders WHERE id = 1;
SELECT * FROM orders WHERE id = 2;
~~~

are normally grouped by query fingerprint during performance analysis. Yet data skew can occur: the same fingerprint with different binds can yield very different plans/row counts. When investigating, retain **the shape plus a safe representative parameter set** rather than comparing only fingerprint averages.

## 9. ORM Slowness Pattern 1: N+1 Queries

Entity:

~~~java
@Entity
public class PurchaseOrder {

    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY)
    private Customer customer;
}
~~~

Code:

~~~java
List<PurchaseOrder> orders =
    em.createQuery("""
        select o from PurchaseOrder o
        order by o.id
        """, PurchaseOrder.class)
      .setMaxResults(100)
      .getResultList();

for (PurchaseOrder order : orders) {
    System.out.println(
        order.getCustomer().getDisplayName()
    );
}
~~~

If each order references a Customer not yet in the persistence context, Hibernate may run:

~~~text
1 SELECT orders
+ many SELECT customer
= 1 + N queries
~~~

In practice, actual SELECT count depends on distinct customers, caching, batch fetching, and entity state, so **N+1 is a pattern**, not a guaranteed fixed count on every run.

### 9.1. Why Does Each Query Look Fast on the DB?

Suppose 101 SQL statements, each taking 2 ms on the DB, with each round-trip adding 7 ms:

\[
101 \times (2 + 7) \approx 909\text{ ms}
\]

No single SQL statement is "slow," yet total request latency approaches a second before counting hydration.

This is an **ORM query-shape problem creating excessive network round-trips**. It is not purely a network bug; the ORM produced a pattern ill-suited to the current RTT.

### 9.2. How to Detect

- Enable per-request SQL counting in test/staging.
- Spot repeated SQL of the same shape with varying parameters.
- Inspect traces showing 1 parent SELECT span and many child SELECT spans.
- Check entity/collection fetch metrics.
- Review `LAZY`/`EAGER` mappings and where DTOs/serializers touch relations.

### 9.3. Fix with Controlled `JOIN FETCH`

~~~java
List<PurchaseOrder> orders =
    em.createQuery("""
        select o
        from PurchaseOrder o
        join fetch o.customer
        where o.tenantId = :tenantId
        order by o.id
        """, PurchaseOrder.class)
      .setParameter("tenantId", tenantId)
      .setMaxResults(100)
      .getResultList();
~~~

For to-one `customer`, join fetch is often a strong candidate when Customer is needed alongside Order. It reduces round-trips.

### 9.4. Do Not `JOIN FETCH` Every Collection

If an Order has 100 lines and 50 tags, fetch-joining two to-many associations can create a huge Cartesian product, causing:

- More rows read/returned by the database.
- Large network transfers.
- Heavy Hibernate deduplication/hydration.
- Memory pressure.
- Unexpected root entity pagination behavior.
- Exceptions on multiple bag mappings.

Choose a fetch plan suited to cardinality rather than making everything `EAGER`.

## 10. ORM Slowness Pattern 2: Fetching Too Much Data

An endpoint needs only order code and total amount yet loads the entire entity graph:

~~~java
List<PurchaseOrder> orders =
    repository.findAll();
~~~

Hibernate may hydrate numerous fields, collections, and proxies, and then the serializer touches lazy relations.

### 10.1. DTO Projection

If the UI only needs a summary:

~~~java
public record OrderSummary(
    Long id,
    String status,
    BigDecimal totalAmount
) {}
~~~

~~~java
List<OrderSummary> rows = em.createQuery("""
    select new com.example.api.OrderSummary(
        o.id, o.status, o.totalAmount
    )
    from PurchaseOrder o
    where o.tenantId = :tenantId
    order by o.id
    """, OrderSummary.class)
    .setParameter("tenantId", tenantId)
    .setMaxResults(50)
    .getResultList();
~~~

Projections reduce columns, hydration, lazy loading, and JSON payload size. Benchmark them and remember they do not by themselves fix a slow SQL plan.

### 10.2. Pagination and Row Limits

Never return `findAll()` on a multi-million-row table. Use pagination with deterministic ordering; for very deep `OFFSET` or streaming workflows, consider keyset/seek pagination when the API contract supports it.

### 10.3. Fetch Size and Streaming

JDBC fetch size lets the driver retrieve results in chunks instead of buffering everything immediately; exact behavior depends on driver, `autoCommit`, cursor mode, and database.

With PostgreSQL JDBC, cursor-based fetching typically requires appropriate transaction/`autoCommit` settings and positive fetch size; do not just call `setFetchSize(100)` and assume every driver streams.

When streaming entities:

- Keep the transaction/session open while consuming the stream.
- Close the stream/`ResultSet`.
- Never share an `EntityManager` across threads.
- Note that the persistence context can still accumulate managed entities.
- Avoid letting slow HTTP clients hold connections open too long when exporting DTOs/chunks is possible.

## 11. ORM Slowness Pattern 3: Dirty Checking and Flush

When Hibernate manages many entities, flush must detect changes and execute SQL actions.

Example:

~~~java
@Transactional
public void importRows(List<ImportRow> items) {
    for (ImportRow item : items) {
        em.persist(toEntity(item));
    }

    em.flush();
}
~~~

If the persistence context retains hundreds of thousands of entities, memory and flush overhead climb. Hibernate also runs cascades, collection diffing, listeners, optimistic locking, and statement ordering.

### 11.1. Recognizing Slow Flushes

- High service time around flush/commit.
- Large SQL statement counts, many INSERTs/UPDATEs.
- Rising Java allocations/CPU.
- Elevated Hibernate flush metrics.
- Large entity/collection action queues.
- DB server SQL execution may be quick, yet total flush is slow due to statement volume/round-trips.

### 11.2. Proper Batch Writing

~~~yaml
spring:
  jpa:
    properties:
      hibernate:
        jdbc:
          batch_size: 50
        order_inserts: true
        order_updates: true
~~~

And when the workload permits:

~~~java
for (int i = 0; i < items.size(); i++) {
    em.persist(toEntity(items.get(i)));

    if ((i + 1) % 50 == 0) {
        em.flush();
        em.clear();
    }
}

em.flush();
em.clear();
~~~

`flush()` pushes SQL to the DB; `clear()` detaches entities. **Flush/clear is not commit**; transaction boundaries and idempotency still require explicit design. With managed parent-child graphs, `clear()` detaches references, so understand lifecycle implications.

### 11.3. ID Strategy Affects Batching

`GenerationType.IDENTITY` often restricts INSERT batching because Hibernate needs the generated key from each INSERT. Sequence/allocation strategies can improve batching on supported databases/versions, but benchmark them and preserve ID semantics.

### 11.4. Bulk HQL Can Outperform Entity Update Loops

If only one status column changes across many rows and per-entity lifecycle semantics are unnecessary, bulk HQL/JDBC reduces ORM overhead. However, it has different semantics for callbacks, persistence context synchronization, versioning, Envers, and tenant filters. Never switch to bulk SQL for speed if it drops audit or concurrency invariants.

## 12. ORM Slowness Pattern 4: Lazy Loading During JSON Serialization

Controller returns an entity directly:

~~~java
@GetMapping("/orders/{id}")
public PurchaseOrder getOrder(@PathVariable Long id) {
    return repository.findById(id).orElseThrow();
}
~~~

The serializer can invoke getters on lazy relations. Consequences:

- N+1 queries occur **after the service method**, during serialization.
- If the session is closed, `LazyInitializationException` occurs.
- With Open Session in View enabled, SQL can execute outside the service transaction.
- HTTP duration grows even while the service timer stays small.
- JSON output can bloat or hit graph cycles causing recursion.

### 12.1. Remedies

- Return DTOs rather than exposing JPA entities.
- Fetch required relations within the service transaction.
- Disable/configure OSIV deliberately; never use OSIV to mask query plans.
- Measure response serialization too, not only repository methods.

### 12.2. Why Pool Metrics Can Be Misleading Here

OSIV keeps the `EntityManager` open across the request, yet **does not guarantee a physical connection stays held for the entire request**; connection acquisition/release depends on Hibernate connection handling/transactions. Measure actual connection usage rather than assuming based on OSIV settings.

## 13. Connection Pool: What Is Acquire Time?

HikariCP maintains open connections or creates them on demand. When the app requests a connection:

~~~java
Connection connection = dataSource.getConnection();
~~~

it may:

- Grab an idle connection quickly.
- Wait because all connections are active.
- Need to open a new connection if below max size.
- Fail on timeout or DB/network inability to open a connection.

### 13.1. Acquire Wait Differs from Query Execution

If a timer around a repository reads 800 ms while `hikaricp.connections.acquire` p95 is 650 ms, requests are very likely waiting on the **pool**, not a single 800 ms SQL statement.

Still, pool waits can be caused by slow DB queries holding connections too long; inspect `usage` and DB waits together.

### 13.2. Key Hikari Settings

~~~yaml
spring:
  datasource:
    hikari:
      maximum-pool-size: 20
      minimum-idle: 10
      connection-timeout: 3000
      validation-timeout: 1000
      idle-timeout: 600000
      max-lifetime: 1800000
~~~

These are example settings, not universal optimal values. Each parameter has specific conditions:

- `maximum-pool-size`: max connections in the pool.
- `minimum-idle`: target idle connections.
- `connection-timeout`: max wait when acquiring a connection.
- `validation-timeout`: connection validation timeout.
- `idle-timeout`: idle connection cleanup when applicable.
- `max-lifetime`: max age before a connection retires per pool lifecycle.

An active in-use connection is not "yanked" mid-transaction merely upon reaching `maxLifetime` under normal pool behavior.

### 13.3. Connection Timeout Does Not Equal SQL Timeout

Hikari's `"Connection is not available, request timed out"` exception relates to **failing to obtain a connection from the pool**, not proving a specific SQL statement exceeded a query timeout.

Conversely, DB `statement_timeout` or JDBC query timeout governs **statement execution duration**. Distinguish which appears in logs/exceptions.

## 14. Why Can a Pool Exhaust?

Common causes:

1. Traffic/concurrency exceeds capacity.
2. Slow SQL or lock waits.
3. Transactions enclosing slow external HTTP calls.
4. Unclosed streams/`ResultSet`s holding connections.
5. Connection leaks (unclosed connections in plain JDBC).
6. Nested `@Transactional(REQUIRES_NEW)` demanding extra connections.
7. Too many application instances, each with a large pool.
8. DB slow to accept or rejecting new connections.
9. Blocked event-loop/executor threads failing to release resources promptly.
10. Connections held across CPU/file I/O steps that need no DB.

### 14.1. Example: Transaction Holding a Connection Across an HTTP Call

~~~java
@Transactional
public void checkout(OrderRequest request) {
    orderRepository.save(toEntity(request));
    paymentGateway.capture(request); // HTTP call can take seconds
    auditRepository.save(toAudit(request));
}
~~~

If a transaction/connection was acquired before the HTTP call, it can remain held while waiting on the gateway, inflating `hikaricp.connections.usage` and pool pressure.

Not every transaction acquires a physical connection upfront; measure actual behavior. Still, **long-running external calls inside transactions** are always worth reviewing.

### 14.2. Separate External Calls from Transactions Thoughtfully

Verify atomicity and failure semantics—never blindly move an HTTP line outside a transaction and call it done. Payment/order flows require sagas, idempotency keys, outboxes, or proper workflow state machines.

### 14.3. `REQUIRES_NEW` and Pool Pressure

If an outer transaction holds connection A and an inner `REQUIRES_NEW` transaction needs connection B, high concurrency can deadlock/exhaust the pool. Size pools and architect code to avoid gratuitous nested transactions.

## 15. Connection Leaks and Leak Detection

A plain JDBC bug:

~~~java
Connection c = dataSource.getConnection();
// Not closed on every control path.
~~~

Safe pattern:

~~~java
try (Connection c = dataSource.getConnection();
     PreparedStatement ps =
         c.prepareStatement("select 1");
     ResultSet rs = ps.executeQuery()) {

    if (rs.next()) {
        System.out.println(rs.getInt(1));
    }
}
~~~

In Spring-managed JPA/JDBC transactions, the framework manages resource lifecycles. Do not manually close a Connection managed by the transaction manager unless explicitly required by an API contract.

### 15.1. Hikari `leakDetectionThreshold`

Can be enabled temporarily:

~~~yaml
spring:
  datasource:
    hikari:
      leak-detection-threshold: 20000
~~~

If a connection stays checked out beyond the threshold, Hikari logs a stack trace to help investigate. However:

- **This warns about long-held connections; it does not prove a real leak.**
- Valid long transactions can trigger warnings too.
- Too low a threshold creates noise.
- Leak detection does not automatically reclaim/close lost connections.
- Bound/sample usage and evaluate cost in production.

### 15.2. Signs of a Real Leak

- Active count climbs and never drops when traffic stops.
- Pending count climbs continuously.
- Connections only free up when requests/threads are killed.
- Stack traces repeat at the exact same checkout site.
- No matching connection release occurs.
- The same buggy code path degrades the pool over time.

Do not equate all pool saturation with leaks; a 60-second DB query holds a connection legitimately, even if overly long.

## 16. Pool Size: Does Adding Connections Help?

Suppose 5 app instances, each with `maximumPoolSize=40`:

~~~text
Max theoretical app connections = 5 × 40 = 200
~~~

The DB also handles maintenance connections, monitoring, migrations, and other apps. If PostgreSQL `max_connections` is lower than total demand, connection creation errors can occur.

### 16.1. Bigger Pools Do Not Always Boost Throughput

Too many active DB sessions can:

- Increase context switching.
- Contend for CPU/disk/cache.
- Increase lock contention.
- Starve concurrent queries of resources.
- Worsen p99.

Test pool sizing against **throughput and tail latency**, not just whether connection-timeouts vanish.

### 16.2. Controlled Experimentation

Compare configurations:

~~~text
MaxPool = 10, 20, 30
Load = 100, 200, 300 rps

Measure:
  HTTP p95/p99
  pool pending, acquire p95
  pool usage p95
  DB active sessions
  DB CPU, lock waits, I/O
  error/timeout rate
~~~

If raising pool size from 10→20 reduces pending while the DB still has headroom, it may help. If DB CPU is already at 100%, raising pool size merely moves the queue into the DB instead of the app.

## 17. Network Latency: Round-Trips or Data Transfer?

There are at least three distinct network components:

1. **New connections:** DNS lookup, TCP handshake, TLS handshake, authentication.
2. **Per-SQL round-trip:** request/response over the network, protocol overhead.
3. **Large result transfer:** bytes transferred, bandwidth, packet loss/retransmissions, multiple fetch rounds.

### 17.1. RTT Multiplied by Query Count

Suppose the database is in another region with 35 ms average RTT. If Hibernate runs 100 sequential queries, minimum round-trip latency alone becomes massive:

\[
100 \times 35\text{ ms} = 3,500\text{ ms}
\]

If the database executes each query in 1 ms, a slow-query log inspecting only server execution sees zero "slow SQL." Yet fixing ORM N+1 or colocating app and DB yields dramatic gains.

### 17.2. Data Transfer Differs from RTT

A SELECT returning 500,000 rows can emit just one SQL statement while transferring many MBs. Slowness can stem from:

- Low bandwidth.
- Driver fetch/cursor settings.
- TLS encryption cost.
- `ResultSet` decoding.
- Hibernate hydration/GC.
- Subsequent serialization.

Never conclude "only 1 SQL so the ORM isn't involved." The ORM may be loading far too many entities/columns.

### 17.3. Connection Creation Separate from Acquire Wait

If the pool is empty and must open a connection, acquisition includes DNS/TCP/TLS/authentication costs. Hikari's `creation` timer separates **slow connection creation** from **waiting for an idle connection in a full pool**.

Some pool metrics do not break down every sub-step; collect network/driver logs and traces when needed.

## 18. How to Measure the Network Properly

A network test must use the **same application host/region/container network path** to the real DB or an equivalent staging setup.

### 18.1. Do Not Treat Ping as an SQL Round-Trip

ICMP ping may be deprioritized/blocked and does not reflect TCP/TLS/proxy/database protocol overhead. `ping=1ms` does not guarantee `JDBC query=1ms`.

### 18.2. Measure Lightweight SQL

Example:

~~~sql
SELECT 1;
~~~

Repeat on an **already-open connection** and measure the latency distribution of a trivial statement (after warm-up). If `SELECT 1` is slow from the app host yet fast near the DB, suspect the network/driver/proxy path. Still account for pool wait and JDBC overhead.

### 18.3. Compare Two Environments

~~~text
A: psql/app client running near DB
B: JDBC client running on app host

Same SQL, same data and bind values
Compare:
  server execution time
  client-observed elapsed time
  rows/bytes returned
  network RTT/retransmissions
  connection creation duration
~~~

Differences can also arise from client protocols, prepared statements, result decoding, and network; control those variables.

### 18.4. TLS/DNS and Cold/Warm Effects

If only the first request is slow:

- Pool warm-up and connection creation.
- DNS cache.
- TLS handshake/certificate validation.
- JIT/class loading.
- DB plan/data cache.

If every sequential SQL statement incurs the same RTT penalty, look at per-statement network/protocol overhead and query count.

### 18.5. Packet Loss Often Creates Tail Spikes

Networks with packet loss or retransmissions generate sporadic p99 spikes. Collect TCP retransmits, connection resets, and network telemetry where authorized; avoid concluding from a single traceroute.

## 19. Database Slowness: Separating Execution, Locks, and I/O

An SQL statement that is "slow in the database" also has multiple causes:

~~~text
SQL server elapsed
  = parse/plan + scheduling/resource wait
  + lock wait
  + execution CPU
  + disk/cache IO wait
  + temp/sort spill
  + commit-related waits (when transaction completes)
~~~

Components depend on the DB, can overlap, and are not always separated by a single query log.

### 19.1. Query Execution Plans

Example:

~~~sql
SELECT id, status, created_at
FROM purchase_orders
WHERE organization_id = :org
  AND status = :status
ORDER BY created_at DESC, id DESC
LIMIT 50;
~~~

A candidate index:

~~~sql
CREATE INDEX idx_orders_org_status_created_id
ON purchase_orders (
    organization_id,
    status,
    created_at DESC,
    id DESC
);
~~~

Never conclude this index is optimal without knowing predicate selectivity, data distribution, write cost, and the DB optimizer's behavior.

### 19.2. `EXPLAIN ANALYZE`

PostgreSQL:

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, status, created_at
FROM purchase_orders
WHERE organization_id = 'org-A'
  AND status = 'PAID'
ORDER BY created_at DESC, id DESC
LIMIT 50;
~~~

Inspect:

- Planned vs actual row counts.
- Index scan, bitmap scan, sequential scan.
- Loops/rows per loop.
- Sort and temp spills.
- Shared buffer hits/reads.
- Execution time.
- Filters and rows removed.
- Nested loops/cardinality explosions.

**`EXPLAIN ANALYZE` actually executes the statement.** For UPDATE/DELETE/INSERT, it modifies data; run only under safe conditions, typically in staging or a controlled rolled-back test transaction (understanding non-transactional side effects like sequences/external calls).

### 19.3. `EXPLAIN` Excludes Parts of Client Latency

PostgreSQL `EXPLAIN ANALYZE` generally does not transfer the full raw `ResultSet` to the application, hydrate Java entities, or serialize JSON. A query returning millions of rows can show an execution plan several times faster than client-observed processing.

Hence "EXPLAIN 20 ms, endpoint 3 s" is a **clue**, not automatic proof that the network is guilty.

## 20. PostgreSQL `pg_stat_statements`

When the extension is installed and configured by the DBA:

~~~sql
SELECT
    queryid,
    calls,
    total_exec_time,
    mean_exec_time,
    rows,
    LEFT(query, 160) AS sql_shape
FROM pg_stat_statements
ORDER BY total_exec_time DESC
LIMIT 20;
~~~

Column names depend on PostgreSQL/extension version. This illustrates modern PostgreSQL; verify the extension is enabled and stats permissions exist.

### 20.1. Total Time Differs from Mean Time

A query called 100,000 times at 2 ms each consumes more total DB time than a rare 500 ms query.

Prioritize optimization by goal:

- Cut total resource cost: inspect `total_exec_time` × frequency.
- Cut endpoint p99: inspect queries on the critical path, especially outliers.
- Cut pool usage: inspect transaction duration, not only query mean.

### 20.2. Aggregation Hides Outlier Details

`mean_exec_time` does not fully capture p99. A query averaging 10 ms yet occasionally blocked for 5 seconds on locks requires slow-query logs, wait events, or tracing. Aggregated views also blend bind values and tenants.

### 20.3. Normalized SQL Can Mask Data Skew

The same statement shape may hit a giant tenant with 50 million orders and a small tenant with 1,000 orders. If plans rely on global stats or generic prepared plans, performance varies by bind values. When investigating, preserve appropriate distribution/workload context without exposing sensitive data.

## 21. Database Lock Waits

An UPDATE can be slow not due to a missing index, but because it is **waiting on another transaction**.

PostgreSQL example:

~~~sql
SELECT
    pid,
    state,
    wait_event_type,
    wait_event,
    NOW() - query_start AS query_age,
    NOW() - xact_start AS transaction_age,
    pg_blocking_pids(pid) AS blocking_pids,
    LEFT(query, 160) AS query_sample
FROM pg_stat_activity
WHERE datname = current_database()
  AND state <> 'idle';
~~~

Interpret carefully: `query_start` is when the current/last query started; `xact_start` is when the transaction started. Values can be NULL, and visibility depends on database privileges.

### 21.1. `wait_event_type = Lock`

If a backend shows:

~~~text
state = active
wait_event_type = Lock
wait_event = transactionid
blocking_pids = {12345}
~~~

the query is very likely waiting on a lock held by another transaction. Investigate the **blocking transaction** and the business logic holding locks rather than adding indexes prematurely.

### 21.2. Idle in Transaction

A connection with:

~~~text
state = idle in transaction
transaction_age = 120 seconds
~~~

is holding a transaction open without running SQL. This holds locks/snapshots, disrupts vacuuming, and forms blocker chains.

Investigate the application path:

- Did a transaction open and then call an external HTTP service?
- Was a stream/iterator left unclosed?
- Was an exception swallowed?
- Is it waiting on user input?
- Is a batch job processing files inside a transaction?
- Is a thread pool worker blocked?

### 21.3. Do Not Automatically Kill Every Long Session

Terminating sessions rolls back business transactions and can trigger cascading retries. In production incidents, follow operational runbooks: identify the blocker, owner, data impact, and safe rollback/compensation plan.

## 22. Disk I/O, Buffer Cache, and Sort Spills

Slow SQL can be bottlenecked by:

- Table scans reading many pages.
- Random reads from poorly matched index patterns.
- Sort/hash aggregations exceeding `work_mem` (PostgreSQL) and spilling to temporary files.
- Storage throughput/IOPS.
- Cold caches after restart or new data.
- Bloat or stale statistics.
- Indexes misaligned with filter/sort predicates.
- Misestimated join cardinality.

### 22.1. Sequential Scan Is Not Always a Bug

If a query needs 80% of table rows, sequential scan can beat index lookups. Never see `Seq Scan` in `EXPLAIN` and immediately conclude an index must be added.

### 22.2. Actual vs Estimated Rows

If the planner estimates 100 rows yet 10 million rows actually return, join order and strategy can be wrong. Inspect statistics, data skew, predicates, parameterization, and schema design.

### 22.3. Sort and Pagination

~~~sql
SELECT *
FROM purchase_orders
ORDER BY created_at DESC
OFFSET 1000000 LIMIT 50;
~~~

Deep `OFFSET` can force the database to scan and discard huge numbers of rows. Keyset pagination with a stable sort key is worth evaluating for large feeds.

If random access to page 2000 by page number is required, keyset pagination carries API trade-offs; do not switch every pagination flow to seek without considering product requirements.

## 23. Slow Commits: Do Not Measure Only SELECTs

A transaction:

~~~java
@Transactional
public void transfer(...) {
    em.persist(...);
    em.flush();
    // Transaction manager commits after method return.
}
~~~

Can experience:

- Fast SQL UPDATE/INSERTs.
- Commit waiting on WAL fsync or synchronous replication.
- Deferred constraint checks failing at commit.
- Transaction holding locks causing blocking.
- Slow/lost network response for COMMIT.

### 23.1. Flush Differs from Commit

`em.flush()` sends SQL but does not finish the transaction. A timer around `flush()` excludes full commit cost. With Spring proxies, commit usually runs after the transactional method returns and the interceptor handles completion.

### 23.2. Measure Transaction Boundaries Outside the Proxy

Example:

~~~java
long start = System.nanoTime();

try {
    transactionWorker.performBusinessOperation();
} finally {
    recordElapsed(System.nanoTime() - start);
}
~~~

If `transactionWorker` is a Spring bean proxy and the `@Transactional` method starts a local transaction, timing around the invocation normally captures its commit/rollback. If it joins an outer transaction, actual commit happens at the outer boundary, so this timer does not capture the final commit.

### 23.3. Commit-Unknown Is Not a Performance-Only Bug

If the network drops after sending COMMIT, the caller may not know whether the DB committed or rolled back. Write retries require idempotency and reconciliation by business key; never blindly re-run because of a timeout.

## 24. Java CPU, Memory, and GC Are the Fifth Layer

Consider:

~~~text
DB execution:          15 ms
Connection acquisition: 2 ms
Request elapsed:     1600 ms
JVM CPU:              high
Allocations:          high
GC pauses:            repeated
~~~

Suspects:

- Hydrating hundreds of thousands of entities/collections.
- Complex DTO mapping.
- Sorting/filtering in Java.
- Serializing large JSON graphs.
- Duplicate data from fetch-join Cartesian products.
- GC pressure.
- ORM reflection/bytecode enhancement/proxy initialization.
- Regex/string transforms or business CPU work.

### 24.1. Java Flight Recorder (JFR)

JFR helps reveal:

- CPU hot methods.
- Object allocations.
- GC pauses/safepoints.
- Thread blocking/parking.
- Socket read/write timings on supported events.
- JDBC instrumentation when integrated.

JFR sampling/profiling carries overhead; choose configuration and retention matching your workload.

### 24.2. Flame Graphs

If flame graphs concentrate in `org.hibernate.*` hydration code, entity mapping, Jackson, or application mappers, that is far stronger evidence than merely spotting Hibernate in a stack trace.

Yet high CPU in Hibernate can still be a **symptom of a query returning too many rows**. Fixing SQL projections/cardinality usually beats JVM tuning.

### 24.3. GC Pauses Are Not Automatically Hibernate's Fault

GC pressure can stem from many sources (HTTP JSON, logs, caches). Correlate allocation profiles with traces to pinpoint which object graph drives pressure.

## 25. Combining Instrumentation: Each Layer Proves One Piece

| Tool | Good at showing | Insufficient to conclude alone |
|---|---|---|
| HTTP Actuator metrics | Request p95/p99, throughput, errors | Which SQL is slow |
| OpenTelemetry traces | Critical path across services/JDBC | DB IO/locks if server metrics are missing |
| Hibernate Statistics | Entities/queries/flushes/prepares | Accurate per-request DB wall time |
| SQL DEBUG logs | Query shapes, N+1, ordering | Execution/commit duration |
| HikariCP metrics | Acquire, usage, pending, timeouts | Why connections are held long |
| JDBC proxy/instrumentation | Client-observed SQL execution | DB CPU/IO breakdown |
| `pg_stat_statements` | SQL shape frequency, total/mean server time | Tail outliers, Java hydration |
| `EXPLAIN ANALYZE` | Query plan, actual rows, buffer usage | Network transfer, Java mapping |
| `pg_stat_activity`/waits | Lock/session waits | Full business call graph |
| DB CPU/IO/WAL metrics | Resource saturation | Exact caller/ORM statement shape |
| JFR/profiler | Java CPU, allocations, blocking | DB plan details |
| Network telemetry | RTT, retransmits, connection resets | N+1/business query shape |
| Load tests | End-to-end behavior under load | Root cause without per-layer metrics |

Good diagnostics **combine** evidence instead of picking one tool and trying to deduce every layer from it.

## 26. An Ordered Incident Investigation Workflow

### Step 1 — Define the Symptom

Record clearly:

- Which endpoint/use case/job?
- Which p50/p95/p99 rose?
- When did it start? Any deploy, index change, or traffic spike?
- Affects all tenants or one tenant?
- Reads only or writes too?
- Any timeouts/errors?
- Correlations with CPU/DB/connection metrics?

Never start by "bumping pool size to 100" before knowing the symptom.

### Step 2 — Capture a Trace of a Typical Slow Request

Assemble the timeline across service, connection acquisition, JDBC, external calls, and serialization.

### Step 3 — Count Statements and Result Sizes

Did one request emit 200 queries or 1? Did the query return 50 rows or 500,000 rows?

### Step 4 — Inspect the Pool

`active / idle / pending / acquire p95 / usage p95 / timeouts`. If pending is high, investigate why connections stay checked out.

### Step 5 — Inspect the Database

Check top total-time queries, per-query execution, lock waits, I/O pressure, and `EXPLAIN` on representative binds.

### Step 6 — Inspect Network/Client

Compare server execution against client-observed duration, RTT, payload bytes, connection creation, and `ResultSet` processing.

### Step 7 — Inspect the JVM

JFR/profiler, allocations, GC, thread dumps, serialization, entity hydration.

### Step 8 — Test One Hypothesis at a Time

For example:

- Cut 200 SELECTs to 2 via fetch plan.
- Replace large entity graph with DTO projection.
- Add an index matching the query.
- Shrink a transaction enclosing an HTTP external call.
- Adjust connection pool size after verifying DB capacity.
- Colocate app and DB or reduce round-trips.

### Step 9 — Measure Before/After

Compare equal workloads, DB sizes, data distributions, concurrency, warm-up, and metrics. If p99 drops yet DB CPU triples, evaluate the trade-off.

### Step 10 — Document Evidence-Based Conclusions

An incident report should capture root cause, contributing factors, changes, measurements, rollback plan, and preventive alerts.

## 27. Scenario A: N+1 Under High Network RTT

Symptoms:

~~~text
Endpoint GET /orders
HTTP p95:             1,450 ms
Pool acquire p95:         2 ms
SQL statements/request: 152
DB mean per SELECT:       1.5 ms
App-to-DB RTT:            7 ms
Returned orders:        150
~~~

Hypothesis: Hibernate lazy loading executes sequential SELECT statements.

**Evidence:** trace shows 1 order query and many customer queries; SQL logs repeat the same shape. Each DB query is fast, and the pool has no wait.

**Action:** DTO projection or to-one fetch join/batch fetching; benchmark query counts/rows and HTTP p95.

Hypothetical post-fix numbers:

~~~text
SQL statements/request:   2
HTTP p95:              180 ms
DB CPU:               similar or lower
~~~

No need to add indexes for 150 tiny lookups when the root cause is query multiplicity.

## 28. Scenario B: Pool Wait Due to Overly Long Transactions

Symptoms:

~~~text
HTTP p99:              5,000 ms
Pool max:                  20
Active:                    20
Pending:                   45
Acquire p95:           3,200 ms
Connection usage p95:  2,800 ms
DB query mean:            30 ms
~~~

The SQL server is fast, yet connections are held long. Thread dumps/traces show the app calling a 2-second payment gateway **inside the transaction**.

**Probable root cause:** transaction scope spanning external I/O.

**Action:** redesign workflow/idempotency/outbox/saga to avoid holding DB transactions during HTTP calls; re-check pool usage afterward. Raising `maximumPoolSize` before fixing the workflow can overload the DB.

## 29. Scenario C: Pool Wait Caused by DB Locks

Symptoms:

~~~text
Pool pending:              35
Connection usage p95:   4,500 ms
DB CPU:                    low
Many sessions:             waiting on Lock
One blocker:               idle in transaction
~~~

The pool is only the victim layer. Queries are waiting on locks held by another transaction.

**Action:** identify the blocker and business operation holding the transaction; shorten transactions, enforce consistent lock ordering, set proper timeouts, and measure retries. Do not add connections if it merely creates more blocked sessions.

## 30. Scenario D: Poor Single-Query Execution Plan

Symptoms:

~~~text
HTTP p95:               2,200 ms
Pool acquire p95:          1 ms
SQL statements/request:    1
DB execution:           1,900 ms
Result rows:                50
~~~

`EXPLAIN ANALYZE` shows scanning massive rows and an external sort before `LIMIT`, or bad join estimates.

**Action:** inspect query predicates, composite indexes, statistics, join strategy, data skew, and plan cache behavior. For tenant + status + sort, an index starting with tenant/status is a candidate; verify via real `EXPLAIN`.

Never try fixing a single 1,900 ms DB SQL statement by setting "Hibernate `lazy=true`."

## 31. Scenario E: Network and Large `ResultSet`

Symptoms:

~~~text
HTTP p95:               3,500 ms
Pool acquire:              2 ms
SQL count:                 1
DB execution:             70 ms
Rows returned:       250,000
App-to-DB bytes:      large
Java hydration:      high CPU/allocations
~~~

Root cause is not simply a "slow network," but **transferring/hydrating far more data than needed**.

**Action:** `LIMIT`/pagination, DTO projections, fewer columns, appropriate streaming/fetch-size, shrinking graphs; only then examine network bandwidth.

## 32. Scenario F: Cold Connection Creation

Symptoms:

~~~text
First request after scale-up: 1,200 ms
Subsequent requests:             70 ms
Pool creation p95:              900 ms
Pool pending:                     0 in steady state
DB execution:                    10 ms
~~~

Suspect DNS/TLS/authentication/DB connection startup or pool warm-up. Measure from the app host, check creation metrics, DNS failures, and connection churn on autoscale. Consider tuning pre-warming/`minimumIdle`/connection lifecycle if warranted.

Never raise timeouts indefinitely to mask connection handshake problems.

## 33. Scenario G: Many Schema/Tenant Pools

A database-per-tenant system has 300 tenants, each with a pool of maximum 10.

~~~text
300 × 10 = 3,000 potential connections
~~~

If pools open near max, the DB/cluster can overload even when each tenant's traffic is low.

Possible solutions:

- Pools per active tenant with proper eviction/lifecycle.
- Global connection cap per cluster.
- Shared pool/routing strategy where the model allows.
- Connection proxy/pooling layer aware of transaction semantics.
- Per-tenant concurrency limits.
- Tracking hot-tenant vs cold-tenant demand.

**Pool sizing in multi-tenant deployments is a total-capacity problem**, not configuring one Hikari pool in isolation.

## 34. Scenario H: Slow Commits Due to WAL/Replication

Symptoms:

~~~text
INSERT/UPDATE execution:     40 ms
Transaction completion:     600 ms
Pool acquire:                 1 ms
DB wait:                   WAL/synchronous replication
~~~

The transaction may be waiting on durable commit or synchronous replica acknowledgment. Inspect DB commit-related waits, storage I/O, replication health, and transaction sizes.

Do not call `flush()` extra times to "speed up commit"; flush performs different SQL work and cannot solve storage/replication bottlenecks.

## 35. Diagnostic Anti-Patterns

| Anti-pattern | Why it is wrong | Correct approach |
|---|---|---|
| Seeing Hibernate in a stack trace and blaming the ORM | Every JPA call passes through Hibernate | Measure SQL count, hydration, DB time, pool wait |
| Seeing SQL DEBUG and inferring statement speed | DEBUG usually lacks duration | Use JDBC timers + DB metrics |
| Looking only at averages | p99 can be terrible | Use histograms and tail traces |
| Summing all span durations | Spans can nest/overlap | Read critical path and timing boundaries |
| Query is fast in psql so DB has no issue | Binds, cache, network, concurrency differ | Compare matching workload/binds/host |
| Running `EXPLAIN ANALYZE` directly on prod UPDATE | It actually executes DML | Staging or controlled rolled-back transaction |
| Assuming every `Seq Scan` is bad | Sequential scan can be optimal | Judge by cardinality and plan |
| High Hikari pending → immediately raise pool | DB lock/long transaction may be root cause | Check usage and DB waits |
| Hikari leak warning → definite memory leak | Only flags long checkout | Inspect release paths and stacks |
| Server SQL 10 ms → client must be ~10 ms | Round-trips, transfer, hydration | Measure layers separately |
| "One query" means ORM isn't involved | One query can hydrate millions of rows | Projections/fetching/pagination |
| `EAGER`/`JOIN FETCH` everywhere | Cartesian products and memory bloat | Fetch plan per use case |
| Streaming holding transaction across HTTP response | Holds connections long, hard to clean up | Chunked processing with clear lifecycle |
| Oversized pool | Excess concurrent DB sessions slow DB | Capacity testing |
| Adding indexes without reading plans | Wrong indexes and write overhead | Controlled `EXPLAIN`/`ANALYZE` |
| Enabling bind TRACE in production | Data exposure, log overhead | Sampling and redaction |
| Monitoring only DB CPU | Lock waits can show low CPU | Wait events and blockers |
| Testing only on H2/in-memory | Plans/locks differ from production | Testcontainers / production-like DB |
| Counting SQL only when cache is warm | Caches skew measurements | Control cache state |
| Changing multiple variables at once | Cannot tell which change helped | Controlled experiments |

## 36. Designing Repeatable Benchmarks

A meaningful benchmark must record:

- Git commit / application / Hibernate version.
- Database version / dialect / driver.
- Schema/indexes and DB statistics.
- Dataset size / data distribution.
- Read/write ratio, hot keys, tenant skew.
- Concurrent users, arrival rate, ramp-up.
- Connection pool settings and instance count.
- Cache warm/cold state, plan warm-up.
- Network topology/RTT.
- Representative query binds.
- HTTP p50/p95/p99, errors.
- Pool acquisition/usage/creation.
- Server execution/locks/IO.
- JVM allocation/GC/CPU.

### 36.1. Never Benchmark Without Warm-Up

JIT compilation, connection pool creation, statement caches, DB buffer caches, and TLS sessions behave very differently between cold runs and steady state. Separate cold-start latency from steady-state latency.

### 36.2. Do Not Treat "Attempted" Throughput as Success

If requests time out yet the DB commits, or retries create duplicates, logical throughput must count **confirmed business outcomes**. For write workloads, measure latency and correctness together.

### 36.3. Control Load Generator Capacity

The load generator itself can bottleneck (CPU, network, file/connection limits). Monitor generator resources to avoid declaring the app saturated when the generator is starved.

### 36.4. Compare with Confidence / Variance

Run multiple trials and report percentiles and variance. A 10 ms p95 improvement can fall within noise in an unstable environment.

## 37. Minimum Observability Checklist for Spring Boot + Hibernate

- [ ] HTTP response latency histograms, throughput, and error rates.
- [ ] Trace IDs across HTTP, service, JDBC, and downstream calls.
- [ ] SQL statement count per request/transaction in appropriate test/staging setups.
- [ ] Hibernate entity/collection fetch/flush metrics or equivalent profiles.
- [ ] Hikari active/idle/pending and acquire/usage/creation/timeout metrics.
- [ ] Clear distinction between acquisition timeouts and statement timeouts.
- [ ] Known transaction boundaries and connection hold times.
- [ ] DB slow-query insights and normalized SQL frequency/total time.
- [ ] Query plans for top high-cost statements.
- [ ] DB lock/wait, CPU, IO, and WAL/replication metrics.
- [ ] Network RTT/retransmission signals between app and DB.
- [ ] JVM CPU/allocation/GC observations.
- [ ] Query row counts and response payload sizes.
- [ ] p95/p99 measurements, not just averages.
- [ ] Alerts on pool pending/timeouts, query waits, and SQL count spikes.
- [ ] Access controls on SQL, binds, and tenant data.
- [ ] Load tests against a production-like DB with realistic data volume.
- [ ] Incident reports separating symptoms from root causes.

## 38. Practice Exercises

### Exercise 1 — Time Breakdown

A request takes 1,400 ms; pool acquire is 1,050 ms, DB query is 20 ms, DTO/serialization is 120 ms. Which layer should you investigate first? Why shouldn't Hibernate be blamed immediately?

### Exercise 2 — N+1

A request loads 100 Orders and 100 distinct lazy Customers, generating 101 SELECTs. RTT is 8 ms, DB execution is 1 ms per query. Estimate the sequential latency portion and propose two fetch strategies.

### Exercise 3 — Hikari Metrics

Pool max=20, active=20, idle=0, pending=35, acquire p95=2,000 ms. Must pool size always be raised to 40? Which additional metrics must you inspect?

### Exercise 4 — Long Transaction

A `@Transactional` method calls a 3-second remote payment service after its first SQL statement. Propose a workflow reducing connection hold time while preserving correctness and idempotency.

### Exercise 5 — Connection Creation

Only a pod's first request takes 1 second, with a high creation timer. Name three causes other than query execution time.

### Exercise 6 — Hibernate Statistics

`getEntityLoadCount()=500` and `getPrepareStatementCount()=20`. Can you conclude each entity load required a SELECT? Why are `SessionFactory`-wide statistics hard to apply to a single request?

### Exercise 7 — Lazy Serialization

A service method finishes in 40 ms, the HTTP response finishes in 2 seconds, and SQL logs appear during Jackson serialization. Likely cause and fix?

### Exercise 8 — EXPLAIN

A query uses `Seq Scan` yet returns 80% of the table. Do you need an index right away? What if it returns 0.01% of rows while scanning the entire table?

### Exercise 9 — Lock Wait

DB CPU is low, many `pg_stat_activity` rows wait on `Lock`, and one blocker is `idle in transaction`. Why won't adding DB CPU help? What must be investigated?

### Exercise 10 — Result Size

A query executes in 25 ms on the server, yet the JDBC client takes 2 seconds reading 500,000 rows. List the network, driver, and ORM factors to inspect.

### Exercise 11 — DML EXPLAIN

Why is running `EXPLAIN (ANALYZE, BUFFERS) UPDATE ...` in production risky? Describe a safe testing approach.

### Exercise 12 — Commit Time

`em.flush()` takes 40 ms yet the transactional service call takes 700 ms. Name three places where time can accrue after flush.

### Exercise 13 — Query Shape

`pg_stat_statements` shows query A called 1 million times × 2 ms and query B called 100 times × 500 ms. Which should be optimized first? What decides?

### Exercise 14 — Network RTT

App-to-DB RTT is 40 ms, a request issues 80 sequential queries, and the server executes each in 1 ms. Explain why SQL logs show no slow statement yet the request is very slow.

### Exercise 15 — DTO Projection

The UI needs 3 fields, yet the repository returns a 40-field entity with 4 relations. Compare entity loading vs DTO projection on rows, columns, GC, and network.

### Exercise 16 — Nested Transactions

A request has an outer transaction holding a connection, then a `REQUIRES_NEW` inner transaction borrows another connection. Under high concurrency, what risk faces the pool?

### Exercise 17 — Database Index

Design a candidate index for a query filtering by `organization_id`, `status`, `ORDER BY created_at DESC, id DESC`, `LIMIT 50`. State how to verify it via a plan.

### Exercise 18 — Timeouts

Distinguish Hikari `connection-timeout`, JDBC query timeout, and database `statement_timeout`. Which occurs before SQL is sent?

### Exercise 19 — Caches

An endpoint is fast on the second call yet slow on the first. Why shouldn't you blame a DB index right away? Which caches/warm-ups should you check?

### Exercise 20 — Threads

A thread dump shows many threads `BLOCKED`/`WAITING` and high pool pending. Why must you separate threads waiting for the pool, DB locks, and Java monitor locks?

### Exercise 21 — SQL Logs

Hibernate DEBUG prints SQL without timings. How can you tell whether the DB server, network, or hydration is slow?

### Exercise 22 — Multi-Tenancy

One instance has 200 tenant pools, each max 10. Why is the theoretical connection count a risk even when per-tenant traffic is low? Propose management strategies.

### Exercise 23 — Query Plan Skew

Same normalized SQL, yet a large tenant is slow while a small tenant is fast. Explain the roles of parameter values, cardinality, statistics, and generic plans.

### Exercise 24 — JFR

Server queries are fast and pool wait is low, yet Java allocation/GC is high. Which tool pinpoints object allocations? Why won't enlarging the pool help?

### Exercise 25 — Incident

Draft an incident report including evidence for p99, Hikari, JDBC, database waits, network, code change, before/after results, and rollback plan. Separate symptoms from root causes.

### Suggested Answers

- **Exercise 1:** Pool acquisition dominates the request; inspect active/usage/pending and why connections are held long.
- **Exercise 2:** Roughly `101 × (8+1) = 909 ms` before hydration; use to-one fetch join, batch fetching, or DTO projection.
- **Exercise 3:** No. Inspect usage p95, DB locks, CPU/IO, transaction duration, leaks, and request concurrency.
- **Exercise 4:** Shrink the transaction around DB work, using idempotency/outbox/saga per domain needs; avoid holding locks across remote calls.
- **Exercise 5:** DNS/TCP/TLS/authentication, pool warm-up, or driver connection setup.
- **Exercise 6:** Not 1:1; caches, batch fetching, and query shapes differ; `SessionFactory` counters include all requests.
- **Exercise 7:** Lazy loading/N+1 in serializer or OSIV; return DTOs and fetch needed data inside the service.
- **Exercise 8:** Scanning 80% can be optimal; scanning the whole table for 0.01% warrants checking indexes/stats/plans.
- **Exercise 9:** Queries are lock-blocked; investigate the blocking transaction and code holding transactions open.
- **Exercise 10:** Network bytes/bandwidth/RTT, fetch size/`ResultSet` streaming, ORM hydration/GC.
- **Exercise 11:** `ANALYZE` executes DML; run in staging or a controlled rolled-back transaction while understanding side effects.
- **Exercise 12:** Commit WAL/replication, deferred constraints, network COMMIT acknowledgement, and transaction manager completion.
- **Exercise 13:** A has huge total server cost, B has high tail latency; prioritize per SLO and critical path.
- **Exercise 14:** Sequential round-trips take ~3.2 seconds; cut query count or colocate app and DB.
- **Exercise 15:** Projection cuts columns, entities, relations, and allocations when queried properly.
- **Exercise 16:** Nested connection demand risks pool exhaustion; check outer/inner resource usage and sizing.
- **Exercise 17:** Candidate index `(organization_id, status, created_at DESC, id DESC)`; verify `EXPLAIN` actual rows/buffers.
- **Exercise 18:** Hikari `connection-timeout` occurs waiting to acquire; the other two apply to statement execution.
- **Exercise 19:** JIT, DB buffer cache, ORM/second-level/application caches, pool warm-up, DNS/TLS.
- **Exercise 20:** `WAITING` thread state alone is inconclusive; inspect stack traces and resource metrics.
- **Exercise 21:** JDBC timers/traces, DB execution metrics/EXPLAIN, pool metrics, and JVM profiler.
- **Exercise 22:** Up to 2,000 connections; enforce global limits, pool lifecycle eviction, and per-tenant concurrency caps.
- **Exercise 23:** Data skew, statistics, plan cache, and bind values yield different performance per tenant.
- **Exercise 24:** JFR/allocation profiler/flame graph; bottleneck is Java CPU/heap, not missing connections.
- **Exercise 25:** Include timeline, SLO, hypotheses, per-layer data, root cause, experiment, and before/after results.

---

## Summary

**Latency of a Hibernate request is not identical to database SQL execution time.** To find the real cause:

1. **Measure the right boundaries:** HTTP/service, connection acquisition/usage, JDBC statement and `ResultSet`, DB execution/waits, network transfer, ORM hydration, and serialization.
2. **Recognize ORM issues:** N+1, oversized fetch graphs, missing pagination limits, dirty checking/flush, and excessive SQL round-trips. A DB running each statement quickly can still yield a very slow request.
3. **Recognize pool issues:** active hitting max, rising pending/timeouts, high acquire p95. Still find out why connections are held—DB locks, long transactions, leaks, or concurrency.
4. **Recognize network issues:** connection creation, DNS/TCP/TLS, per-query RTT, data transfer, and packet loss. Short server execution does not mean short client-observed latency.
5. **Recognize DB issues:** query plans, indexes, cardinality estimates, lock waits, I/O, temp spills, WAL/commit, and replication. Use `EXPLAIN`, wait events, and server metrics.
6. **Verify experimentally:** hold workload, data, driver, and DB equivalent; measure p95/p99 and total costs before/after; never resize pools, swap fetch strategies, or add indexes by guesswork.

**Most important takeaway:** Separate **where time is spent** from **what root cause drives that time up**. A waiting pool may originate from database locks; a database receiving too many round-trips may originate from ORM N+1; a request "slow on the network" may actually be transferring too many rows. Only by measuring across all layers can you pick the right optimization without shifting the bottleneck elsewhere.
