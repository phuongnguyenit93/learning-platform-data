# Tracing Across Service, Transaction, and JDBC Boundaries

An API request can take 800 ms even when the slowest SQL statement took only 12 ms. A service method can return successfully while the transaction still fails at commit. A message received by a consumer can start a brand-new trace even though it originated from the same business operation. When investigating Hibernate, **looking only at SQL logs or a single method's runtime will never tell the whole story**.

This lesson shows how to connect traces from **API/service → Spring transaction interceptor → Hibernate Session/persistence context → connection pool → JDBC driver → database**, while extending across HTTP, message brokers, and asynchronous jobs.

**Core principle:** Traces tell *where a request went and where time was spent*; logs tell *which detailed events occurred*; metrics tell *frequencies and trends*; database diagnostics confirm *actual SQL, locks, and execution plans*. These four data sources complement one another and should never replace one another.

~~~text
HTTP request / traceId
    |
    +-- Controller span
          |
          +-- Service use-case span
                |
                +-- Spring transaction scope
                |     |
                |     +-- Hibernate Session / first-level cache
                |     +-- Flush / dirty checking
                |     +-- Connection pool acquire / JDBC
                |     |      |
                |     |      +-- SQL SELECT/INSERT/UPDATE
                |     |      +-- Database lock / wait / execution
                |     |
                |     +-- COMMIT / ROLLBACK
                |
                +-- Response or event publication
~~~

> **Scope:** Java 17+, Spring Boot/Spring Framework, Spring Data JPA, Hibernate ORM 6.x, JDBC, Micrometer Observation/Tracing, and OpenTelemetry serve as the illustrative context. Span names, metrics, semantic-convention attributes, and auto-instrumentation can change across versions. **Not every layer creates a span automatically.** Illustrative examples require configuration and verification on your actual stack.

---

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **trace, span, log, metric, transaction, and JDBC connection**.
2. Trace a business request across service and transaction boundaries.
3. Understand why **method return**, **Hibernate flush**, and **database commit** are three distinct milestones.
4. Correlate trace IDs with application logs, repository calls, SQL statements, and database waits.
5. Use Micrometer/OpenTelemetry at the service level without assuming auto-instrumentation covers every business operation.
6. Diagnose N+1, connection-pool starvation, lock contention, overly long transactions, rollbacks, and JDBC batching.
7. Propagate trace context across HTTP, async executors, and message brokers under explicit contracts.
8. Protect sensitive data when enabling tracing and SQL logging.
9. Design benchmarks/integration tests proving traces accurately capture critical boundaries.
10. Follow a runbook for handling slow or failed requests in a Hibernate system.

## 2. A Running Scenario

Suppose an order system exposes an API:

~~~http
POST /api/orders/42/confirm
~~~

The controller invokes `OrderApplicationService.confirm(42)`. The service loads the order through a repository, checks inventory, transitions status, and writes history. Hibernate uses a Session and transaction managed by Spring.

~~~java
@RestController
@RequestMapping("/api/orders")
public class OrderController {

    private final OrderApplicationService orders;

    public OrderController(OrderApplicationService orders) {
        this.orders = orders;
    }

    @PostMapping("/{id}/confirm")
    public ResponseEntity<Void> confirm(@PathVariable Long id) {
        orders.confirm(id);
        return ResponseEntity.noContent().build();
    }
}
~~~

~~~java
@Service
public class OrderApplicationService {

    private final OrderRepository orders;
    private final OrderHistoryRepository histories;

    public OrderApplicationService(
            OrderRepository orders,
            OrderHistoryRepository histories) {
        this.orders = orders;
        this.histories = histories;
    }

    @Transactional
    public void confirm(Long orderId) {
        Order order = orders.findById(orderId).orElseThrow();

        order.confirm();

        histories.save(
            OrderHistory.confirmed(order.getId())
        );
    }
}
~~~

If `order` is a managed entity, Hibernate may emit `UPDATE orders` at flush/commit rather than immediately inside `order.confirm()`. An `INSERT order_history` may be ordered alongside pending actions per mapping rules.

**Effective tracing must explain time spent before flush, during SQL emission, and during commit.**

## 3. What Is a Trace?

A **distributed trace** represents the path of an operation across components. Each trace has a **trace ID** and comprises spans representing units of work with start and end timestamps.

Hypothetical example:

~~~text
traceId: 4bf92f3577b34da6a3ce929d0e0e4736

POST /api/orders/{id}/confirm       240 ms
└── order.confirm use-case          221 ms
    ├── inventory.reserve HTTP      70 ms
    ├── SQL SELECT orders            8 ms
    ├── SQL INSERT order_history     7 ms
    ├── SQL UPDATE orders           11 ms
    └── transaction commit          65 ms
~~~

This illustrates **what you want to observe**, not a structure guaranteed to appear out of the box in any given tracing product.

A trace ID links spans, yet the trace ID itself is not:

- A database transaction ID.
- A JPA entity ID.
- A Hibernate Session ID.
- A JDBC connection ID.
- A business order ID.

You can store relationships between these IDs via **safe attributes** or log correlation, but never equate them.

## 4. What Is a Span?

A span typically contains:

- Shared `traceId` for the entire trace.
- Unique `spanId` for the span.
- Parent span or span links.
- Operation name.
- Start/end timestamps and duration.
- Status/error details.
- Selective attributes/annotations/events.
- Resource metadata such as service name/version/environment.

A service span:

~~~text
name: order.confirm
kind: INTERNAL
status: ERROR or OK/UNSET depending on instrumentation
attributes:
  operation: confirm
  aggregate.type: order
  outcome: committed
~~~

These attributes are **illustrative naming**, not necessarily official OpenTelemetry semantic conventions.

Never put `order.id=42` into **low-cardinality metric labels** for every order: it causes massive cardinality. In spans/logs, business IDs can help troubleshoot errors, provided security, sampling, and retention rules are respected; prefer pseudonymous IDs and avoid sensitive data.

## 5. Traces, Logs, and Metrics Solve Different Questions

| Tool | Answers well | Does NOT prove alone |
|---|---|---|
| Distributed trace | Which spans a request traversed, durations/parent-child tree | Whether DB transaction committed unless instrumented |
| Structured logs | Detailed events and context, errors, redacted SQL params | System-wide latency distribution from one request |
| Metrics | Throughput, errors, p95/p99, pool saturation, trends | Where one specific request stalled |
| Hibernate Statistics | Entity loads, flushes, prepared statements, cache metrics | Distributed timeline of a single request |
| JDBC/SQL proxy logs | SQL statements and timing at JDBC boundary | DB CPU vs network/lock time without DB diagnostics |
| DB monitoring | Wait events, locks, execution plans, connection states | Full application/service call path |

A mature observability setup combines layers. With SQL logs alone, you see SQL ran, yet cannot tell which request or transaction issued it.

## 6. Service Boundaries Differ from Transaction Boundaries

One HTTP request can invoke multiple service methods. A service method may:

- Have no transaction.
- Start a new transaction.
- Join an existing transaction.
- Suspend a transaction for `REQUIRES_NEW`.
- Run logic after commit.
- Call a remote service in another process.

~~~mermaid
flowchart TD
    A["HTTP Controller"] --> B["OrderService.confirm()"]
    B --> C["InventoryService.check()"]
    B --> D["OrderRepository.findById()"]
    B --> E["HistoryRepository.save()"]
    B --> F["Spring Transaction Interceptor"]
    F --> G["Hibernate Session"]
    G --> H["JDBC + DB"]
~~~

**A method call graph does not show transaction boundaries on its own.** For example, if `confirm()` has `@Transactional`, the transaction interceptor normally opens the transaction *before entering the method body* and commits *after the method body returns*.

Distinguish method body time from full transaction interceptor time.

## 7. Transaction Boundaries Wrap Around the Method

With a Spring AOP proxy:

~~~text
Caller
  |
  | calls service via proxy
  v
TransactionInterceptor
  |
  +-- get/create transaction
  |
  +-- invoke @Transactional method body
  |      |
  |      +-- repository calls
  |      +-- mutate managed entities
  |
  +-- flush (if needed)
  +-- commit / rollback
  |
  v
return/exception to Caller
~~~

If you place a stopwatch **inside** the method body:

~~~java
@Transactional
public void confirm(Long orderId) {
    long started = System.nanoTime();
    try {
        // Business logic...
    } finally {
        log.info("business body elapsed={} ns",
            System.nanoTime() - started);
    }
}
~~~

the duration logged in `finally` **excludes** the commit phase executed after the body returns. Never use this number as the command's end-to-end latency.

## 8. Flush Is Not Commit

Hibernate's stateful Session maintains a persistence context and dirty checking.

~~~java
@Transactional
public void confirm(Long id) {
    Order order = orders.findById(id).orElseThrow();
    order.confirm();

    entityManager.flush();

    // SQL UPDATE may have been sent.
    // Transaction has still not committed.
}
~~~

`flush()` synchronizes pending changes to the database within the transaction. The transaction can still roll back afterward. A successful JDBC `executeUpdate()` is not proof that data is durable outside the transaction.

A trace can show a **successful** SQL UPDATE span followed by a **failed** transaction commit. When recording business outcomes, never log `COMMITTED` merely because an SQL update appeared.

## 9. When Is SQL Emitted?

Hibernate can emit SQL at:

- `find()` / HQL SELECT.
- `persist()` under certain ID generation strategies, especially when a DB-generated key is needed.
- Explicit `flush()`.
- Auto-flush before a related query.
- Transaction commit.
- Collection initialization or `LAZY` association loads.
- Bulk HQL/native mutations.
- JDBC code outside Hibernate.

Example:

~~~java
Order order = repo.findById(id).orElseThrow();
order.confirm();
// UPDATE may not happen immediately.

long count = entityManager.createQuery(
    "select count(o) from Order o",
    Long.class
).getSingleResult();
// May auto-flush depending on flush mode and query overlap.
~~~

Thus **the order of SQL spans does not necessarily match the order of setter calls**. That is not a tracing bug; it reflects ORM write-behind.

## 10. Same Request Does Not Mean Same Database Transaction

Suppose:

~~~java
@Transactional
public void placeOrder() {
    createOrder();
    auditService.recordInNewTransaction();
}
~~~

~~~java
@Transactional(propagation = Propagation.REQUIRES_NEW)
public void recordInNewTransaction() {
    // Writes audit in an independent transaction.
}
~~~

One HTTP trace can contain both methods, yet `REQUIRES_NEW` typically:

- Suspends the outer transaction.
- Borrows an additional connection/resource depending on the manager.
- Begins/commits its own transaction.
- Resumes the outer transaction.

The audit commit can succeed even if the outer order transaction rolls back. **One trace can contain multiple transaction outcomes**; never apply a single global `tx.committed=true` to the entire trace if it is not true for every transaction.

## 11. `REQUIRED` Does Not Create a New Commit

With `@Transactional(propagation = REQUIRED)` (the default), a child method joins an existing transaction if one is active.

~~~java
@Transactional
public void confirm(Long id) {
    ledgerService.writeEntry(id);
    // Same transaction if ledgerService uses REQUIRED
    // and is invoked through the proper Spring transaction proxy.
}
~~~

When `ledgerService.writeEntry()` returns is **not** when the transaction commits. A nested service span can succeed while the outer transaction subsequently fails.

To trace accurately:

- Record the method outcome separately.
- Record the transaction outcome at the actual transaction boundary.
- Never emit a "transaction committed" event when a child method finishes.
- Check call paths/proxies to confirm whether the method actually joined the Spring transaction.

## 12. `NESTED`, Savepoints, and Partial Rollback

`Propagation.NESTED` can use database savepoints when supported by the transaction manager/resource. Hibernate/JPA integrations do not necessarily support nested semantics in every configuration.

A child span may end with a rollback to a savepoint while the outer transaction proceeds to commit.

If tracing only shows an `order.confirm` span with OK status, you can miss a recovered local rollback branch. Log/metric savepoint rollbacks whenever workflows use `NESTED`.

**Never infer "nested transaction" from the phrase "nested span."** Span parent-child is an observational hierarchy; transaction nesting depends on transaction manager/database semantics.

## 13. Self-Invocation Breaks Assumptions About Transactions

Spring proxy-based `@Transactional` generally does not intercept internal calls:

~~~java
@Service
public class OrderService {

    public void start(Long id) {
        this.confirm(id); // Does not pass through the AOP proxy.
    }

    @Transactional
    public void confirm(Long id) {
        // ...
    }
}
~~~

A service span or log for `confirm()` may appear, yet the expected transaction was never opened by that method's annotation.

When traces reveal sporadic auto-commit SQL or no active transaction:

- Is the bean managed by Spring?
- Did the call pass through the proxy?
- Was `@Transactional` imported from the right package?
- Was the right transaction manager chosen?
- Did an async/thread boundary drop context?

**A trace showing a method ran does not prove transaction advice ran.**

## 14. Separating Connection Acquisition from SQL Execution

A slow request may be **waiting for a JDBC connection** from the pool while SQL itself is fast.

~~~text
Service          850 ms
  |
  +-- Pool acquire wait: 700 ms
  |
  +-- JDBC execute:      15 ms
  |
  +-- Application:      135 ms
~~~

If instrumentation only wraps `executeQuery()` in a JDBC span, you see "SQL 15 ms" with no explanation for the remaining 700 ms.

Possible causes:

- HikariCP pool is too small for concurrency.
- A transaction holds a connection during a remote HTTP call.
- N+1 queries drive up connection utilization.
- Other slow queries hold the pool.
- A connection leak or unclosed stream/`ResultSet`.
- Database cannot accept enough connections.

Maintain separate metrics for **pool acquisition time**, active/idle/pending connections, timeouts, and usage duration.

## 15. JDBC Execute Duration Does Not Equal DB CPU Duration

A JDBC `PreparedStatement.executeQuery()` span can include:

- Client/driver request preparation and dispatch.
- Network round-trip.
- Database lock waiting.
- Server-side SQL parsing/planning/execution.
- Driver receive/initial result handling.

It **does not automatically separate** DB CPU from network, lock waits, or query plan work. Many drivers also stream rows in batches/cursors, so iterating `ResultSet.next()` can take longer than the execute span itself.

Therefore, for "slow" SQL, check:

- DB slow-query logs.
- Execution plans and indexes.
- Lock/wait events.
- Network latency.
- Row counts/fetch sizes.
- `ResultSet` iteration/hydration time.
- Connection pool pressure.

## 16. Hibernate Hydration Can Dominate Latency

Hibernate does not just send SQL; it also:

1. Reads rows from JDBC.
2. Hydrates entity attributes.
3. Consults the persistence context identity map.
4. Creates or resolves association references.
5. Manages entity state/snapshots.
6. Initializes collections per the fetch plan.
7. Runs lifecycle-related hooks when needed.

An SQL statement returning 100,000 rows can execute quickly in the DB while the application spends heavy time allocating objects and running GC.

Tracing must observe both **query operation duration** and **application heap/CPU metrics**. A `db.query` span does not necessarily cover all Hibernate hydration work.

## 17. Hypothetical Trace Waterfall

~~~text
POST /orders/{id}/confirm                   620 ms
├─ HTTP authentication                       12 ms
└─ usecase.order.confirm                    588 ms
   ├─ inventory.check HTTP                   70 ms
   ├─ repository.findById                    90 ms
   │  ├─ Hikari acquire                      65 ms
   │  └─ JDBC SELECT                         10 ms
   ├─ business validate                      30 ms
   ├─ Hibernate flush                       120 ms
   │  ├─ JDBC INSERT order_history           35 ms
   │  └─ JDBC UPDATE orders                  75 ms
   └─ database COMMIT                        65 ms
~~~

These numbers are illustrative and need not sum exactly because spans may overlap or have uninstrumented overhead/idle gaps. When reading a waterfall:

- Service duration includes uninstrumented gaps with no child span.
- Child spans may execute concurrently.
- Sums of child durations do not necessarily equal parent duration.
- An uninstrumented stretch does not mean elapsed time was 0.
- Commit may or may not appear as an explicit span depending on tracing setup.

**Do not sum all child durations to compute request latency if they overlap.**

## 18. Distributed Tracing Across HTTP: Trace Context

W3C Trace Context standardizes HTTP headers such as:

~~~http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
tracestate: vendor=value
~~~

`traceparent` encodes version, trace ID, parent span ID, and trace flags. Client/service tracing instrumentation automatically injects/extracts headers to connect spans across processes.

Never hand-roll string-splitting parsers when your framework supports the standard. Use OpenTelemetry/Micrometer instrumentation compatible with your HTTP clients.

Never put order IDs, emails, or JWTs into `tracestate`/baggage casually; context propagates across systems and gets logged.

## 19. Tracing Service A → Service B Without a Shared Transaction

~~~mermaid
sequenceDiagram
    participant API as API Gateway
    participant S1 as Order Service
    participant S2 as Inventory Service
    participant D1 as Order DB
    participant D2 as Inventory DB
    API->>S1: HTTP (traceparent)
    S1->>S2: HTTP (traceparent)
    S2->>D2: JDBC transaction T2
    D2-->>S2: commit T2
    S2-->>S1: reservation result
    S1->>D1: JDBC transaction T1
    D1-->>S1: commit T1
    S1-->>API: HTTP result
~~~

Sharing a trace ID **does not create a distributed database transaction**. Order DB transaction T1 and Inventory DB transaction T2 remain independent unless an actual distributed transaction protocol is used.

If T2 commits and T1 then rolls back, one trace contains both outcomes. When business rules require cross-service consistency, design sagas, compensations, outboxes, or similar patterns—do not expect tracing to provide atomicity.

## 20. Correlation IDs Differ from Trace IDs

A system may carry:

- `traceId`: technical tracing across a request/operation.
- `requestId`: gateway-assigned ID, useful even when the trace is not sampled.
- `orderId`: business aggregate ID.
- `transactionId`: DB transaction ID or app-generated unit-of-work ID.
- `eventId`: message/outbox event ID.
- `sessionId`: Hibernate Session identity (rarely needs exposing).

Never substitute one ID for all others. A single order spans hundreds of requests over its lifetime, hence many trace IDs. One request can also touch multiple orders.

If grouping logs by business ID is needed, use a dedicated field with proper retention, access control, and privacy enforcement.

## 21. Structured Logging Linked to Traces

A useful log record:

~~~json
{
  "timestamp": "2026-11-15T08:00:00Z",
  "level": "INFO",
  "service": "order-service",
  "traceId": "4bf92f3577b34da6a3ce929d0e0e4736",
  "spanId": "00f067aa0ba902b7",
  "operation": "order.confirm",
  "outcome": "completed"
}
~~~

In Spring/Micrometer Tracing, `traceId`/`spanId` are automatically populated into MDC/logging context when integration is enabled properly.

Illustrative Logback pattern:

~~~properties
logging.pattern.level=%5p [traceId=%X{traceId},spanId=%X{spanId}]
~~~

Do not manually manage trace IDs via custom `ThreadLocal` variables when instrumentation already exists. Tracing context must follow scoped lifecycles; with async executors, propagation behaves differently.

## 22. Placing the Service Span Around Transaction Commit

A common mistake is putting timing **inside** a `@Transactional` method and calling it "the whole transaction."

If a controller or outer caller instruments the scope around the call through the Spring transaction proxy:

~~~java
@PostMapping("/{id}/confirm")
public ResponseEntity<Void> confirm(@PathVariable Long id) {
    Observation.createNotStarted(
        "usecase.order.confirm",
        observationRegistry
    )
    .lowCardinalityKeyValue("operation", "confirm")
    .observe(() -> orderService.confirm(id));

    return ResponseEntity.noContent().build();
}
~~~

`Observation` is Micrometer's Observation API (conceptual example). Wrapping the call **across the proxy** includes transaction begin/body/commit/rollback triggered by that call.

If `orderService.confirm()` merely joins an outer transaction opened elsewhere, this span still does not enclose the final commit. **Place observations at the true boundary**, not just on a method name.

Never place each order's `id` into `lowCardinalityKeyValue`. If business ID correlation is needed, use high-cardinality keys under proper privacy/cardinality rules.

## 23. Spring AOP and `@Observed`

Micrometer offers `@Observed` for method-level observations when the appropriate aspect/instrumentation is configured.

~~~java
@Observed(
    name = "order.confirm",
    contextualName = "order confirmation"
)
public void confirm(Long id) {
    // ...
}
~~~

**Writing `@Observed` alone does not guarantee a span appears.** Verify that `ObservedAspect`/AOP or stack auto-instrumentation actually intercepts the method. Self-invocation and aspect proxy ordering can also shift boundaries unexpectedly.

If your goal is measuring **commit after the method body**, check ordering between the observation aspect and transaction advice. Instrument at the outer boundary or write a specialized interceptor around the transaction manager when truly needed.

## 24. Micrometer Observation and Tracing Differ

**Micrometer Observation** provides an abstraction to record observations and wire handlers, producing metrics and/or traces depending on registries and dependencies.

**Micrometer Tracing** is a bridge to tracers like OpenTelemetry or Brave, managing trace/span context.

**OpenTelemetry** defines the API/SDK/semantic conventions and exporter/collector ecosystem. The OTel Java agent can auto-instrument HTTP and JDBC without modifying business code.

Related layers:

~~~text
Spring application
   |
Micrometer Observation / custom business observations
   |
Micrometer Tracing bridge or OpenTelemetry instrumentation
   |
OTLP exporter / Collector
   |
Jaeger / Tempo / Zipkin / tracing backend
~~~

Do not enable multiple instrumentation agents/bridges simultaneously without checks: they can emit **duplicate HTTP/JDBC spans**, skew nesting, and add overhead.

## 25. Spring Boot Tracing Setup Is Version-Sensitive

For a Spring Boot 3.x stack with Micrometer/OTel, example dependencies may include:

~~~kotlin
implementation("org.springframework.boot:spring-boot-starter-actuator")
implementation("io.micrometer:micrometer-tracing-bridge-otel")
runtimeOnly("io.opentelemetry:opentelemetry-exporter-otlp")
~~~

Illustrative configuration:

~~~properties
management.tracing.sampling.probability=0.1
management.otlp.tracing.endpoint=http://otel-collector:4318/v1/traces
~~~

Property paths and exporter dependencies **can change across Spring Boot minor/major versions**. Consult the Actuator/Observability guide for your exact version and confirm spans actually arrive at the backend.

Production sampling must consider volume/cost; `1.0` belongs in tests or low-volume controlled environments.

## 26. Java Agent Option for Instrumentation

Another approach is the OpenTelemetry Java agent:

~~~text
java
  -javaagent:/opt/otel/opentelemetry-javaagent.jar
  -jar order-service.jar
~~~

Illustrative environment variables:

~~~text
OTEL_SERVICE_NAME=order-service
OTEL_EXPORTER_OTLP_ENDPOINT=http://collector:4317
OTEL_TRACES_SAMPLER=parentbased_traceidratio
OTEL_TRACES_SAMPLER_ARG=0.1
~~~

Exact exporter protocols and endpoints depend on agent and collector versions. The Java agent auto-instruments HTTP, JDBC, and various libraries depending on release.

**Do not assume the Java agent automatically creates an exact database transaction span for every Spring `@Transactional`.** Supplement auto-generated client spans with intentional business/transaction observations.

If already using Micrometer Tracing with an exporter, check for double instrumentation before adding the agent.

## 27. JDBC Instrumentation and SQL Visibility

Several strategies exist:

1. **OpenTelemetry JDBC instrumentation** via Java agent or library wrapper.
2. **Datasource proxy/P6Spy** to log SQL timings (library/config dependent).
3. **Hibernate SQL logging** to view generated SQL.
4. **Hibernate Statistics** to aggregate entity/query/flush metrics.
5. **Database logs/monitoring** to view server SQL runtime and waits.

Each layer sees a slice:

~~~text
Hibernate ORM
   |
   | generated SQL + bind values
   v
Connection pool / JDBC wrapper
   |
   | connection acquisition and statement timing
   v
JDBC Driver
   |
   | network protocol
   v
DB server
   |
   | execution plan, locks, WAL, commit
~~~

Never stack multiple SQL loggers uncontrollably: it creates duplicate logs, hurts performance, and can expose bind values in multiple places.

## 28. Hibernate SQL Logging

With Hibernate ORM 6.x in Spring Boot, common configuration is:

~~~properties
logging.level.org.hibernate.SQL=DEBUG
logging.level.org.hibernate.orm.jdbc.bind=TRACE
~~~

Bind logger names may vary by version. SQL logging helps expose:

- Actual SQL SELECT/INSERT/UPDATE/DELETE statements.
- N+1 statements.
- When `flush()` emits DML.
- Whether batching or ordering alters SQL shapes.
- SQL comments/tags when enabled.

**Caution:** Bind logging can expose emails, tokens, phone numbers, financial details, or private data. Enable only on test/sanitized data whenever possible; production requires retention/access controls and never indiscriminate TRACE.

Logged SQL **does not guarantee** a trace span links it to an HTTP request unless MDC/correlation is configured.

## 29. Hibernate Statistics

Enable statistics in a controlled environment:

~~~properties
hibernate.generate_statistics=true
~~~

With Hibernate `SessionFactory`:

~~~java
SessionFactory sessionFactory =
    entityManagerFactory.unwrap(SessionFactory.class);

Statistics statistics = sessionFactory.getStatistics();

long loaded = statistics.getEntityLoadCount();
long updates = statistics.getEntityUpdateCount();
long flushes = statistics.getFlushCount();
long prepared = statistics.getPrepareStatementCount();
~~~

Requires importing `org.hibernate.stat.Statistics`.

**`SessionFactory` statistics are aggregated**, not exclusive to a single request under concurrent traffic. To measure one scenario, isolate the workload or use a per-request metric such as custom observations or a test query counter.

Never clear global statistics mid-production traffic: it corrupts measurements for concurrent threads.

## 30. Relationship Between Hibernate Events and Traces

Hibernate provides lifecycle/internal events such as:

- Pre/PostLoad or JPA `@PostLoad`.
- PreInsert/PostInsert.
- PreUpdate/PostUpdate.
- Flush events.
- Collection actions.

You can instrument some events to observe persistence lifecycles, yet:

- `PostUpdate` does not mean transaction commit.
- Hibernate event SPIs are tied to provider-internal operations.
- Bulk SQL bypasses normal ORM per-entity lifecycles.
- Listeners may fire multiple times or at timings different from business-code expectations.

To answer "Was the Order confirmed and committed?", track the business command and transaction outcome—**not just a `PostUpdateEvent`**.

## 31. JDBC Batching and Span Counts

A loop calling `persist()` on 1,000 entities does not mean 1,000 network round-trips. Hibernate can batch prepared statements depending on config, mapping, ID generator, and dialect.

~~~properties
hibernate.jdbc.batch_size=50
hibernate.order_inserts=true
hibernate.order_updates=true
~~~

When batching is active, each JDBC batch can hold multiple statement executions. Instrumentation may emit a span around `executeBatch()` or per statement depending on the library.

Thus, never deduce:

- JDBC span count = row count.
- Prepared statement count = network packet count.
- A trace with 1,000 Hibernate entity actions necessarily has 1,000 JDBC execute spans.
- Setting `batch_size=50` guarantees the driver batched 50 rows.

Measure actual JDBC batches, driver metrics, and throughput against the real DB.

## 32. Flush Time and Lock Waiting

If `flush()` is slow, causes may include:

- Hibernate dirty checking and action queues.
- Number of entities/collections.
- JDBC statement preparation/batching.
- Database row/table locks.
- Foreign key/unique constraint checks.
- DB I/O / WAL.
- Network latency.
- Driver result handling.

A long `hibernate.flush` span alone does not distinguish all of these. With child JDBC spans, the remainder suggests ORM overhead, though not with absolute precision if instrumentation omits part of the operation.

Cross-check with DB monitoring/lock waits and heap/CPU profiles.

## 33. Tracing the HikariCP Connection Pool

Useful HikariCP metrics with Micrometer typically include:

- `hikaricp.connections.active`
- `hikaricp.connections.idle`
- `hikaricp.connections.pending`
- `hikaricp.connections.acquire`
- `hikaricp.connections.usage`
- `hikaricp.connections.timeout`

Metric names and tags can vary by version and registry. Check your actual actuator/metrics endpoint.

Example:

~~~text
p95 HTTP latency rises
  +-- Hikari pending connections rise
  +-- acquire time rises
  +-- JDBC execute time stays flat
~~~

The bottleneck is very likely pool/connection lifetime rather than SQL execution itself.

**Do not raise `maxPoolSize` immediately** if the DB is already saturated: more connections can worsen lock contention and DB load.

## 34. Transactions Prolonged by HTTP Calls While Holding a Connection

Anti-pattern:

~~~java
@Transactional
public void confirm(Long id) {
    Order order = orders.findById(id).orElseThrow();

    inventoryClient.reserve(order.getItems()); // Slow remote call.

    order.confirm();
}
~~~

Depending on Spring/Hibernate connection acquisition mode, the connection may already be borrowed prior to the remote call. If the inventory service is slow, transactions/connections/resources stay held.

Traces may show:

~~~text
transaction scope: 900 ms
    |
    +-- DB SELECT: 20 ms
    +-- inventory HTTP: 700 ms
    +-- DB UPDATE: 20 ms
~~~

Fixes must preserve correctness:

- Move remote calls outside DB transactions where the domain permits.
- Use sagas/outboxes for distributed workflow coordination.
- Design reservation tokens/idempotency.
- Enforce remote timeouts.
- Never blindly pull an HTTP call out of a transaction if doing so breaks invariants without compensation.

## 35. PostgreSQL Database: What Is It Waiting On?

With PostgreSQL, a diagnostic query can read `pg_stat_activity`:

~~~sql
SELECT
    pid,
    application_name,
    state,
    wait_event_type,
    wait_event,
    now() - query_start AS query_age
FROM pg_stat_activity
WHERE application_name = 'order-service';
~~~

Depending on DB privileges, visible columns may be restricted. `wait_event_type='Lock'` indicates lock contention; `Client`, `IO`, and other wait types should be interpreted per PostgreSQL version.

You can use `pg_blocking_pids(pid)` to find blockers:

~~~sql
SELECT pid, pg_blocking_pids(pid) AS blockers
FROM pg_stat_activity
WHERE wait_event_type = 'Lock';
~~~

Never treat PID as a trace ID. PID is a server backend process identifier with an independent lifecycle.

## 36. SQL Query Plans and EXPLAIN

Slow SQL can stem from:

- Missing indexes.
- Bad cardinality estimates.
- Unsuitable join algorithms.
- Large sorts/hashes.
- Filtering many rows.
- Application-level N+1.
- Lock/IO contention.

PostgreSQL example:

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, status
FROM orders
WHERE customer_id = 42
ORDER BY created_at DESC
LIMIT 20;
~~~

**`ANALYZE` actually executes the SQL.** For mutating queries it produces side effects unless wrapped in a controlled rolled-back transaction; run only on test DBs or under explicit authorization.

`EXPLAIN` reveals the execution plan, not request correlation. Use SQL shapes/normalized query identities from traces to choose the right query for `EXPLAIN`.

## 37. `pg_stat_statements` and Normalized SQL

The PostgreSQL extension `pg_stat_statements` (when installed and permitted) aggregates execution statistics by normalized statement. It locates heavy SQL **across the whole system**, unlike a single trace.

Combined workflow:

1. Traces identify high-latency operations.
2. JDBC spans/logs identify SQL shapes.
3. DB monitoring/`pg_stat_statements` shows aggregate cost.
4. `EXPLAIN` checks query plans on a representative dataset.
5. Return to the application to measure heap, ORM hydration, and pool acquisition.

Never assume DB query text logs contain `traceId`. If correlation is injected into SQL comments, manage PII, log volume, and effects on query normalization/plan caches.

## 38. SQL Comments for Tagging Queries

Hibernate Query supports comments, depending on settings and query API:

~~~java
Query<Order> query = session.createQuery(
    "select o from Order o where o.status = :status",
    Order.class
);

query.setParameter("status", OrderStatus.PENDING);
query.setComment("usecase=order-pending-list");
~~~

Hibernate offers SQL comment options such as `hibernate.use_sql_comments` to prepend comments to generated SQL where supported.

**Use only static/controlled tags**; never inject `traceId`, tenant names, emails, or user inputs into SQL comments on every request without evaluating privacy, log volume, and plan-cache impact.

An SQL comment helps identify query origins, yet never replaces W3C distributed trace context.

## 39. N+1 Queries in Traces

Example:

~~~java
List<Order> orders = orderRepository.findAll();

for (Order order : orders) {
    System.out.println(order.getCustomer().getName());
}
~~~

If `customer` is LAZY, Hibernate may emit:

~~~text
SELECT orders ...                  1 time
SELECT customer WHERE id = ?     N times
~~~

Traces reveal repeated SQL spans of identical shape. Hibernate Statistics also show elevated prepared statement counts.

Remedies:

- DTO projection with needed joins.
- `join fetch` or `EntityGraph` where appropriate.
- Batch fetching.
- Pagination and row limits.
- Avoid indiscriminate `EAGER` mappings that expand graphs and queries unexpectedly.

Check statement count per request/operation, not only latency of individual SQL statements.

## 40. N+1 from OSIV or Serialization

If a REST controller returns JPA entities directly:

~~~java
return orderRepository.findAll();
~~~

the serializer can access lazy fields **after the service method finished**, especially with Open Session in View enabled. Traces can show SQL running during HTTP response serialization instead of inside the service span.

Symptoms:

- Fast repository span.
- High overall response latency.
- SQL statements appearing after service return.
- N+1 tied to JSON serialization.

Fix using DTOs/projections/fetch plans in the service and explicit OSIV control, rather than tuning only the repository method.

## 41. Rollback and `UnexpectedRollbackException`

A child method may catch an exception while the transaction was already marked rollback-only.

~~~java
@Transactional
public void confirm(Long id) {
    try {
        pricingService.applyDiscount(id);
    } catch (RuntimeException ex) {
        log.warn("Discount failed", ex);
    }

    // Outer method may return normally.
}
~~~

If the inner `REQUIRED` call marked the shared transaction rollback-only, the outer boundary throws `UnexpectedRollbackException` when attempting to commit.

A trace should distinguish:

- Business method body completed normally.
- Transaction outcome was `ROLLBACK`.
- Exception occurred at the transaction interceptor/outer boundary.
- Prior JDBC statements may have succeeded yet are not durable.

**Never mark the use-case span OK before the transaction outcome is known.**

## 42. Constraint Violations Can Surface at Flush/Commit

~~~java
@Transactional
public void createOrder(Order order) {
    entityManager.persist(order);
    // INSERT may not execute immediately.
}
~~~

If a unique/FK constraint is violated, the exception may arise at flush or transaction commit, after the method body returns.

When investigating:

- Capture full stack traces at the outer boundary.
- Correlate SQL statements and redacted constraint names.
- Never swallow Hibernate exceptions and keep using the Session.
- Distinguish application validation from DB constraint enforcement.
- Never equate `persist()` succeeding with commit succeeding.

Traces wrapping the transaction proxy capture failures missed by method-body-only spans.

## 43. Transaction Timeouts and JDBC Query Timeouts

Distinct timeouts:

- HTTP server/client timeout.
- Spring transaction timeout.
- Hibernate/JPA query timeout.
- JDBC statement timeout.
- Database statement/lock timeout.
- Connection pool acquisition timeout.

A 5-second request timeout does not automatically prove the database query was canceled after 5 seconds. Check each timeout and cancellation propagation.

PostgreSQL example:

~~~sql
SET LOCAL statement_timeout = '3s';
~~~

This command is DB-specific and scoped to the active transaction. Do not inject it into every request without an intentional policy.

At the tracing layer, distinguish **client gave up** from **DB statement aborted**. A canceled request can still leave background work/resources running until the driver/DB processes cancellation.

## 44. Async Execution and Thread-Local Context

Imperative Spring transactions are normally thread-bound. Example:

~~~java
@Transactional
public void confirm(Long id) {
    executor.execute(() -> {
        // Work runs on another thread.
    });
}
~~~

An async task does not automatically join the caller thread's open database transaction. Nor does trace context **always propagate automatically** into a custom `Executor` without context propagation/instrumentation.

To propagate trace context, use Micrometer Context Propagation, OpenTelemetry context-aware executors, or your stack's Spring instrumentation.

Never pass an `EntityManager`/`Session` to a worker thread; Hibernate `Session` is not thread-safe.

## 45. Reactor/Reactive Context Differs from Imperative ThreadLocal

In Reactor or reactive data access, context is carried in the Reactor Context rather than imperative `ThreadLocal`.

An operator switching schedulers can drop context if instrumentation lacks support or code spawns threads outside the pipeline.

Distinguish:

- Traditional Spring Data JPA / Hibernate ORM: imperative thread/transaction model.
- R2DBC: reactive transaction integration, not using JDBC/Hibernate Session the same way.
- Reactive HTTP caller calling a JPA service: requires explicit boundary bridging.

Never treat ThreadLocal MDC copying code as a universal solution for reactive flows. Verify trace/span continuity across `publishOn`, `subscribeOn`, and custom schedulers when using Reactor.

## 46. Tracing Across Message Brokers and Outboxes

A command can:

1. Commit the Order transaction.
2. Write an outbox row in the same transaction.
3. Have a dispatcher send a message.
4. Have a consumer in another service handle the message in a new transaction.

~~~mermaid
sequenceDiagram
    participant S as Order Service
    participant DB as Order DB
    participant P as Outbox Publisher
    participant B as Broker
    participant C as Consumer
    S->>DB: UPDATE Order + INSERT Outbox
    DB-->>S: COMMIT
    P->>DB: Read committed outbox
    P->>B: Publish event + context headers
    B->>C: Deliver event
    C->>C: New processing span / transaction
~~~

You can propagate W3C context in message headers or start a new trace with a **span link** to the producer context. Choose parent/link semantics based on async architecture and tooling—do not blindly attach consumer processing hours later to the original request trace.

Keep IDs separate: `eventId`, `aggregateId`, trace context/correlation ID. Events can retry or duplicate; consumers must remain idempotent. **Tracing does not guarantee delivery or exactly-once processing.**

## 47. `AFTER_COMMIT` Listeners Are Also a Separate Boundary

Spring:

~~~java
@TransactionalEventListener(
    phase = TransactionPhase.AFTER_COMMIT
)
public void afterCommit(OrderConfirmed event) {
    notificationService.send(event);
}
~~~

The listener executes after database commit when published inside a properly managed transaction. However:

- The listener runs after the main transaction finished.
- Resources may still be bound during completion callbacks.
- Any new DB write inside the listener needs a new transaction to commit explicitly.
- Process crashes can still lose the event.
- If the listener is async, trace context propagation must be supported.

A trace showing a successful `AFTER_COMMIT` span does not guarantee a broker persisted the event if the client returned success prematurely. For durable integration delivery, use outbox/retry/acks and business idempotency.

## 48. Sampling and Rare Failures

With 10% trace sampling, a rare error may go unsampled. Metrics and structured logs remain indispensable.

Strategies:

- Head-based sampling, e.g., 0.1 probability.
- Parent-based sampling to preserve cross-service continuity where appropriate.
- Tail-based sampling at the Collector for slow/error traces when supported by your architecture.
- Exemplars linking metrics to sampled traces.
- Time-boxed, controlled dynamic debugging.

Never promise tail sampling captures 100% of errors under collector overload or data loss. Account for ingestion cost, storage, latency, and PII exposure.

A healthy system maintains error-rate and latency metrics even when trace sampling is low.

## 49. Cardinality and Security

Never put uncontrolled data into span names or metric labels:

**Bad:**

~~~text
span.name = "GET /orders/123456789"
metric label userId = "user-998877"
db.statement = "select ... password='secret'"
~~~

**Better:**

~~~text
span.name = "GET /orders/{id}"
metric label route = "/orders/{id}"
db.operation.name = "SELECT"
query template = "select ... where id = ?"
~~~

Principles:

- Redact SQL bind values by default, especially PII/secrets.
- Never log tokens/JWTs/passwords or raw request/response bodies indiscriminately.
- Keep low-cardinality tags on metrics; allow high-cardinality IDs in logs/traces only where permitted.
- Enforce retention, access control, and sampling policies.
- Audit exporters/collectors so sensitive data never leaves contractual trust boundaries.
- Review trace context headers crossing trust boundaries.

## 50. Log Correlation When a Span Is Not Sampled

A request may be dropped by trace sampling while application logs still carry `requestId`/`traceId` if context generation and logging integration are active.

Maintain:

- A stable `requestId` for support log lookups.
- `traceId` to correlate with sampled spans when present.
- `eventId` to correlate async messages.
- Transaction outcome logs at the right boundary.
- Structured error codes/classifications rather than raw exception strings alone.

Do not invent hundreds of custom identifiers if diagnostic workflows never use them. Every ID needs a clear scope and lifetime.

## 51. Traces Are Not the Source of Truth for Commits

A span `SQL UPDATE status=OK` means the JDBC operation succeeded according to instrumentation. It does **not** mean:

- The application committed.
- The transaction will not roll back later.
- A replica has applied the new row.
- An outbox event was published by the broker.
- A consumer processed the message.
- Business invariants completed across all services.

To know commit outcomes, instrument the transaction manager/completion boundary or log after commit with clear semantics. To confirm end-to-end business outcomes, rely on database state transitions, audit logs, or outbox records.

## 52. Common Symptom Diagnostic Table

| Symptom | Signals to inspect | Investigation direction |
|---|---|---|
| HTTP p95 rises while SQL spans stay short | Pool acquire/pending, service gaps | Connection starvation, remote calls |
| Many identical SELECTs | Statement count, N+1 pattern | Fetch plan/DTO/batch fetch |
| SQL UPDATE succeeds yet DB unchanged | Commit/rollback outcome, tx exceptions | Flush ≠ commit |
| Method body OK yet request fails | Transaction interceptor exception | Commit/rollback-only |
| Single query unusually slow | DB waits/locks/EXPLAIN | Locks, indexes, IO, plan |
| Long `flush()` | JDBC spans + ORM CPU/GC | Dirty checking, batching, DB writes |
| Few JDBC spans yet large read is slow | `ResultSet`/hydration time, heap | Fetch size, mapping/projections |
| Hikari pending climbs | Acquire/usage metrics | Pool sizing, transaction duration |
| SQL logs lack `traceId` | MDC/tracing context integration | Logging correlation |
| Trace breaks across HTTP call | Propagation headers/client instrumentation | W3C trace context |
| Trace breaks in async task | Executor/Reactor propagation | Context-aware scheduling |
| Consumer event outside trace | Broker headers/links, async semantics | Extract/parent/link design |
| Bulk update skips entity callbacks | Hibernate lifecycle bypass | Explicit business/audit logic |
| SQL bind logs expose PII | Logging categories/exporter policy | Redaction and access controls |

## 53. End-to-End Runbook for Investigating a Slow Request

**Step 1 — Define the symptom.** Capture route, service version, environment, time window, p95/p99, and error rate. Do not generalize from a single outlier request.

**Step 2 — Locate a trace or `requestId`.** Examine parent/child spans and missing instrumentation. Identify callers, downstream calls, and DB operations.

**Step 3 — Establish transaction boundaries.** Inspect `@Transactional`, propagation, transaction manager, and outer vs inner scopes. Locate where commit/rollback happens.

**Step 4 — Classify elapsed time.** Separate business CPU, remote HTTP, pool acquire, JDBC execute, result hydration, flush, and commit where instrumentation permits.

**Step 5 — Cross-check metrics.** Hikari active/pending, JVM heap/GC, DB CPU/IO, lock waits, throughput.

**Step 6 — Inspect SQL shapes.** Look for N+1, high row counts, missing limits, unexpected flushes, repeated queries, and ineffective batching.

**Step 7 — Analyze DB internals.** Slow logs, `EXPLAIN`, lock/wait events, `pg_stat_statements` per permissions and environment.

**Step 8 — Verify correctness.** DB commit outcome, rollbacks, eventual consistency, outbox message state.

**Step 9 — Test a controlled fix.** Adjust query/index/fetch/transaction boundary and re-measure under equivalent load.

**Step 10 — Document conclusions.** Record stack versions and evidence across traces, logs, metrics, and DB—not a single guess.

## 54. Designing Boundary-Accurate Observability Tests

An integration test can define a use case:

~~~java
@Service
public class TestOrderService {

    @Transactional
    public void updateAndRollback(Long id) {
        Order order = repository.findById(id).orElseThrow();
        order.confirm();

        entityManager.flush();

        throw new IllegalStateException("force rollback");
    }
}
~~~

Verify:

1. SQL UPDATE may emit on flush.
2. The transaction rolls back.
3. Opening a new transaction/`EntityManager`, the Order is not in confirmed state.
4. Service trace/logs capture the exception.
5. No `committed=true` log appears before outcome.
6. Any `AFTER_COMMIT` listener does not run for the rolled-back transaction.

In Spring tests, remember `@Transactional` on test methods rolls back by default, which can obscure real service commit behavior. Structure explicit test transaction boundaries when testing real commits.

## 55. Testing Propagation and Commit Spans

Create two beans:

~~~java
@Service
public class OuterService {

    @Transactional
    public void run(Long id) {
        innerService.updateWithRequiresNew(id);
        // May fail after inner commit.
        throw new IllegalStateException("outer failed");
    }
}
~~~

~~~java
@Service
public class InnerService {

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void updateWithRequiresNew(Long id) {
        // DB mutation in its own transaction.
    }
}
~~~

A good trace shows the business call chain, while explicitly recording **inner commit** and **outer rollback** as two separate outcomes.

Run tests through Spring-managed beans/proxies. Self-invocation will bypass `REQUIRES_NEW`.

## 56. Testing N+1 and Pool Pressure

N+1 scenario:

~~~java
List<Order> orders = orderRepository.findAll();
orders.forEach(o -> o.getCustomer().getName());
~~~

Test:

- SQL statement count via instrumentation.
- Repeated query shapes.
- Latency as N orders grow.
- Swap in DTO projection / fetch join and compare.
- Confirm collection fetch joins do not cause row explosions or broken pagination.

Pool scenario:

- Run a bounded-concurrency load test.
- Observe Hikari acquire/pending/usage.
- Keep DB query shapes constant.
- Check for connection leaks or long transactions.
- Never intentionally overload production just to capture a trace.

One solid application test beats generic advice like "just raise pool size."

## 57. Instrumentation Checklist for Spring/Hibernate

**Trace context**

- [ ] Do incoming/outgoing HTTP calls propagate W3C `traceparent`?
- [ ] Are service name, version, and environment tagged consistently?
- [ ] Do custom business spans avoid duplicating auto-generated spans?
- [ ] Do async executors / Reactor tasks propagate context?
- [ ] Do message headers or span links capture event processing?
- [ ] Do sampling and retention match traffic volume and compliance?

**Transactions**

- [ ] Are transaction manager and propagation known for every use case?
- [ ] Do observations enclose commit/rollback when claiming to time the full transaction?
- [ ] Are flush and commit clearly distinguished?
- [ ] Are rollback-only and commit exceptions captured?
- [ ] Do `REQUIRES_NEW`/nested transactions record separate outcomes?
- [ ] Are Hibernate Sessions never shared across threads?

**JDBC and DB**

- [ ] Are pool acquire wait, JDBC execute, and `ResultSet` fetch separated?
- [ ] Are Hikari pending/active/acquire/usage monitored?
- [ ] Are Hibernate SQL logging and Statistics enabled cleanly under control?
- [ ] Are tools ready for DB wait events, query plans, and lock analysis?
- [ ] Can N+1, batching, and high row counts be detected?
- [ ] Are SQL/query attributes free of secrets and bind PII?

**Operations**

- [ ] Is there a runbook keyed by `traceId`/`requestId`?
- [ ] Are dashboards tracking p95/p99 and DB pool saturation?
- [ ] Are there integration tests for flush→rollback and propagation?
- [ ] Is context continuity tested across HTTP/async/broker hops?
- [ ] Are observation gaps from trace sampling accounted for?

## 58. Hands-On Exercises

1. **Trace a CRUD request:** Sketch controller→service→repository→Hibernate→JDBC→database for confirming an Order, noting which spans are automatic and which require custom instrumentation.
2. **Flush vs commit:** Inside a transaction, mutate a managed entity, call `flush()`, then throw an exception. Compare SQL logs with DB state from a new transaction.
3. **Timer inside body:** Place a stopwatch inside a `@Transactional` method and another on the caller outside the proxy. Explain the duration gap when commit is slow.
4. **REQUIRED:** Outer and inner services both use `REQUIRED`; prove the inner return performs no separate commit.
5. **`REQUIRES_NEW`:** Inner commits while outer rolls back; design logs/trace attributes that never conflate the two outcomes.
6. **Pool acquisition:** Safely simulate pool saturation in a test, measuring Hikari pending/acquire alongside SQL latency.
7. **N+1:** Seed 100 Orders with LAZY Customers, measure statement count, then replace with DTO projection or fetch join.
8. **`ResultSet` hydration:** Return many rows and compare JDBC execute duration against total time to materialize the `List`.
9. **SQL binding privacy:** Enable Hibernate bind logging on fake data, identify PII fields, and propose a redaction policy.
10. **HTTP trace propagation:** Send `traceparent` from service A to B and verify `traceId` continuity in the backend.
11. **Async context:** Use a custom `Executor` to observe trace discontinuity; fix it with context propagation suited to your stack.
12. **Messaging:** Write an outbox row, dispatch an event with `eventId`/trace context, and verify consumer trace linkage and duplicate handling.
13. **DB locks:** On a PostgreSQL test DB, make two transactions contend on the same row; inspect `pg_stat_activity` lock waits and JDBC duration.
14. **Sampling:** Compare traces at 1.0 sampling in tests vs 0.1 and explain why error-rate metrics remain essential.
15. **Runbook:** Take a hypothetical trace showing a 1 s request, 10 ms JDBC SQL, and 800 ms pool acquire. Write a diagnosis and verification plan.

## 59. Diagnostic Decision Diagram

~~~mermaid
flowchart TD
    A["Slow or failing request"] --> B["Find traceId and service span"]
    B --> C{"JDBC spans present?"}
    C -- "No" --> D["Check instrumentation / context / cache"]
    C -- "Yes" --> E{"Long SQL execute?"}
    E -- "No" --> F["Pool acquire / hydration / CPU / remote calls"]
    E -- "Yes" --> G["DB locks / waits / EXPLAIN / IO"]
    D --> H["Identify transaction boundary"]
    F --> H
    G --> H
    H --> I{"COMMIT or ROLLBACK?"}
    I -- "Rollback/error" --> J["Trace exception / rollback-only / constraints"]
    I -- "Commit" --> K["Verify outcome and downstream events"]
    J --> L["Controlled fix and re-measure"]
    K --> L
~~~

## 60. References for Version Verification

- [OpenTelemetry Documentation](https://opentelemetry.io/docs/) — distributed traces, context propagation, Java instrumentation, and semantic conventions.
- [W3C Trace Context](https://www.w3.org/TR/trace-context/) — `traceparent`/`tracestate` headers and trace identifier structure.
- [Micrometer Observation](https://docs.micrometer.io/micrometer/reference/observation.html) — observations, handlers, context, and integration.
- [Micrometer Tracing](https://docs.micrometer.io/tracing/reference/) — bridges, tracing context, and propagation.
- [Spring Boot Actuator Reference](https://docs.spring.io/spring-boot/reference/actuator/index.html) — observability, tracing, metrics, and version-specific configuration.
- [Spring Framework Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html) — declarative transactions, propagation, and proxy boundaries.
- [Hibernate ORM User Guide](https://docs.hibernate.org/orm/current/userguide/html_single/Hibernate_User_Guide.html) — Session, flush, batching, and statistics.
- [PostgreSQL Monitoring Statistics](https://www.postgresql.org/docs/current/monitoring-stats.html) — `pg_stat_activity` and wait events.

Pages pointing to `current` may describe newer releases than your system runs. Always verify exact metric names, semantic-convention fields, dependencies, and tracing properties against the **exact Spring Boot, Micrometer, OpenTelemetry, Hibernate, and JDBC driver versions** deployed.

## 61. Summary

**Traces across service, transaction, and JDBC boundaries are trustworthy only when every boundary is named accurately.**

- **Service spans** measure use-case processing, yet instrumenting inside a `@Transactional` method can miss proxy-level commit duration.
- **Hibernate flush** synchronizes pending changes to the database within the transaction; **flush is not commit**.
- **JDBC spans** measure at the client/driver boundary, potentially including network and DB waits; they do not equal DB CPU time.
- **Connection pool acquire wait** can dominate latency even when SQL runs fast.
- **Distributed trace IDs** link HTTP/async/message processing; they **do not create atomic cross-service transactions**.
- **After-commit/events/outboxes** have distinct durability/delivery milestones; sharing a trace does not guarantee the consumer received the event.
- **Logs, metrics, Hibernate Statistics, SQL logging, and database diagnostics** complement traces to separate N+1, lock contention, GC, batching, pool starvation, and rollbacks.
- **Observability data security** matters as much as trace completeness: never expose PII/secrets in SQL binds, baggage, metric labels, or span names.

When investigating a real incident, walk from **trace/`requestId` → transaction boundary → pool/JDBC SQL → database waits/query plan → commit outcome → side effects**, then re-measure under controlled load. That turns traces into diagnostic proof rather than just a pretty chart.
