# Correlating Application Traces with Storage Operations

A customer calls the order API and receives a response after 2.8 seconds. Application logs only show **POST /orders 2800 ms**, while the PostgreSQL dashboard reports most queries finish in tens of milliseconds. Why was the request slow? The application may have waited **1.5 seconds for the connection pool**, the database may have waited **900 ms on a row lock**, a JDBC query may have executed in 200 ms, and the rest went into business logic and serialization. Looking at a single log line or measuring only SQL execution time easily leads operations teams to optimize the wrong layer.

**Distributed tracing** connects operations belonging to **the same request** using parent–child traces and spans, exposing where time is spent across the path from HTTP controller, application service, transaction, ORM/JDBC, database, and downstream services. To be effective, traces must be created and propagated with **accurate context**, reflect **true boundaries**, avoid capturing secrets, and pair with metrics, logs, and DB-side diagnostics.

This lesson belongs to the **Observability and Operations** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module. The module covers durable Java persistence principles: choosing data models, schemas, queries, indexes, transactions, isolation, concurrency control, connection handling, schema evolution, security, backups, and performance. Examples use **OpenTelemetry, Spring Boot, JDBC, JPA/Hibernate, HikariCP, and PostgreSQL**. Attribute names and automatic instrumentation behavior vary by library version and semantic conventions; inspect your actual emitted telemetry before drawing conclusions from any span.

## 1. Learning Objectives

After completing this lesson, you will be able to:

- Explain **trace ID, span ID, parent span, span event, status, context propagation, and sampling**.
- Read a trace tree to distinguish **application time, connection wait, JDBC execution, lock wait, and commit**.
- Add **OpenTelemetry** instrumentation to Java/Spring, combining manual business spans with automatic JDBC/HTTP instrumentation without duplicate spans.
- Correlate traces with **structured logs, application metrics, HikariCP, `pg_stat_activity`, and `pg_stat_statements`** without assuming both systems share a single transaction ID.
- Spot **N+1 queries**, long transactions, pool exhaustion, optimistic conflicts, deadlocks, and slow retries.
- Design **attributes, span names, error classification, sampling, and retention** safely with respect to personal data and cardinality.
- Identify what traces **cannot prove** on their own and build an end-to-end verification playbook for slow persistence.
- Test span creation, async context propagation, and error recording under realistic application conditions.

## 2. What Questions Does Tracing Answer?

A system generally needs three complementary signals:

| Signal | Usually answers | Cannot fully answer alone |
| --- | --- | --- |
| **Metrics** | Frequency, p95/p99 latency, error rate, pool saturation, trends | Which exact steps a single request took |
| **Logs** | Timestamped events, decisions, and errors with metadata | Parent–child timing relationships without correlation |
| **Traces** | Execution path and operation relationships for a sampled request | All requests, global DB state, or internal DB causes without deeper DB instrumentation |

Example trace:

```text
trace_id = 9fd... (shortened for illustration)

POST /orders                        2800 ms
  |
  +-- checkout.place_order          2690 ms
       |
       +-- pool.acquire             1480 ms
       |
       +-- DB INSERT orders          210 ms
       |
       +-- DB UPDATE inventory       920 ms
       |
       +-- transaction.commit         55 ms
       |
       +-- serialize/other           ...
```

This diagram is illustrative and does not claim every Java agent generates those exact span names. **Some instrumentation does not emit separate `pool.acquire` or `transaction.commit` spans**; without them, you see only a gap or enclosing span rather than confirmed pool waits.

Tracing aims to **ask sharper questions to verify**, not to replace SQL execution plans, PostgreSQL statistics, or incident records.

## 3. Core Concepts

- **Trace:** represents the logical execution path of a request or related workflow.
- **Trace ID:** shared identifier linking spans in a trace; used for log/trace correlation, never as an authentication credential.
- **Span:** a named unit of work with start/end timestamps, attributes, and optional errors or events.
- **Span ID:** identifier of one span within a trace.
- **Parent/child:** represents causal or nested calls; child spans do not have to run strictly sequentially.
- **Span context:** metadata identifying the trace/span and propagating relationships across threads, processes, or network hops.
- **Span event:** a timestamped milestone inside a span, such as starting a retry or falling back to primary reads.
- **Span status:** telemetry status; distinguish it from **HTTP status** or business outcome.
- **Span link:** relates a span to another context when direct parent–child nesting does not fit, such as queue batching.
- **Sampling:** selecting which traces/spans are collected, exported, or stored; a missing trace does not mean the request never ran.

Example:

```text
Trace A
  Span S1: HTTP server
    Span S2: checkout service
      Span S3: JDBC execute
      Span S4: call payment service
        Span S5: HTTP client

Trace B
  Span S6: message consumer (can link to producer context A)
    Span S7: INSERT outbox result
```

**Not every asynchronous event belongs as a child span.** When a message is processed hours later or batched across many producers, span links and properly scoped correlation may work far better than stretching one parent trace across hours of idle waiting.

## 4. Choosing Span Boundaries to Explain Persistence

In an order-write request, distinct phases occur:

```text
HTTP handler
    |
    v
Application service starts use case
    |
    v
Transaction starts / requests connection
    |
    +-- Wait for pool to grant logical connection
    |
    v
Connection acquired, PreparedStatement prepared
    |
    +-- JDBC executeQuery/executeUpdate
    +-- ResultSet fetch / entity mapping
    +-- ORM dirty checking / flush
    |
    v
COMMIT or ROLLBACK
    |
    v
Service returns result and HTTP response completes
```

Name and measure each interval accurately:

| Time interval | Possible measurement source | Caution when concluding |
| --- | --- | --- |
| **HTTP request latency** | HTTP server span and metrics | Includes filters, auth, serialization, and dependencies |
| **Application service duration** | Manual/auto business span | May finish before commit if an outer proxy manages the transaction |
| **Connection acquisition time** | HikariCP metrics or pool instrumentation | Not server-side query time |
| **JDBC call duration** | JDBC spans/instrumentation | Includes driver, network, and possible lock waits; not equal to PostgreSQL executor time |
| **Result mapping / stream consumption** | Separate span when needed with clear scope | Cursor fetches, ORM materialization, and consumption can happen after `execute` |
| **Transaction commit time** | Span around transaction boundary or DB instrumentation | Does not default to the sum of `UPDATE` durations |
| **DB lock wait** | `pg_stat_activity`/`pg_locks`, wait events | A JDBC trace only shows the call was slow, not proof of a lock wait |

**Do not sum all child span durations to equal request duration.** Children can overlap or run in parallel, making their sum larger than the parent. Analyze **timelines, overlaps, and the critical path**.

## 5. Trace Context and W3C Trace Context

For Server A calling Server B to remain in one trace, A propagates **context** over the transport, typically using W3C Trace Context:

```text
Client                  Service A                   Service B
  |                         |                           |
  |-- HTTP request -------->|                           |
  |                         |-- HTTP call -------------->|
  |                         |   traceparent header       |
  |                         |                           |
  |                         |                 creates child span
  |<------------------------|<---------------------------|
```

Headers like **`traceparent`** carry trace and parent span IDs; **`tracestate`** carries vendor/system tracing context. These headers **are not credentials** and must never be trusted as proof of authorization.

Core rules:

1. **Extract** context at inbound request/message boundaries.
2. **Make current** the active span while executing its work.
3. **Inject** context into outbound HTTP/gRPC/messages where technology and policy permit.
4. **Close/restore `Scope`** on exit so context never leaks into subsequent requests on reused threads.
5. Never generate arbitrary trace IDs inside repository methods when already executing inside a traced request.
6. Treat external trace headers cautiously: validate format, limit baggage, and enforce your own sampling policy.

**Baggage** propagates key-value pairs across services, so never place passwords, tokens, emails, SQL parameters, or sensitive data inside it. Baggage also increases header size and risks spreading data beyond intended trust boundaries.

## 6. OpenTelemetry in Java Applications

**OpenTelemetry** provides APIs/SDKs and instrumentation for traces, metrics, and logs. Java applications use two complementary approaches:

- **Automatic instrumentation:** Java agent or compatible starters automatically emit spans for HTTP, JDBC, frameworks, outbound clients, and supported libraries.
- **Manual instrumentation:** code explicitly creates spans for **business semantics or boundaries not captured automatically**, such as retry loops, workflow steps, or import chunks.

Illustrative **configuration startup command**:

```text
java -javaagent:/opt/otel/opentelemetry-javaagent.jar \
  -Dotel.service.name=order-service \
  -Dotel.exporter.otlp.endpoint=http://otel-collector:4317 \
  -jar order-service.jar
```

Depending on your environment, endpoint/protocol flags, environment variables, and exporter settings depend on agent and collector versions; verify compatibility. This snippet does not show production TLS/authentication. **Never export telemetry containing sensitive data over unencrypted HTTP in real environments.**

Deployment rules:

1. Use stable service identities like **`service.name=order-service`**, not ephemeral pod names that change every deploy.
2. Attach **`service.version`** and **`deployment.environment`** as resource attributes to compare releases.
3. Verify which spans actually appear; never assume an agent instruments every ORM, pool, or library version.
4. Avoid enabling multiple overlapping JDBC instrumentations without checking, which creates **duplicate spans** and distorts durations.
5. Use an **OpenTelemetry Collector** or equivalent pipeline to ingest, process, sample, and route telemetry per policy.
6. Monitor exporter errors and dropped telemetry so the observability pipeline never stalls business execution.

**Having library instrumentation** does not automatically explain performance: a slow **`db.client.operation`** span is only the starting point to investigate where time went underneath.

## 7. Creating Manual Business Spans in Java

Suppose an application service creates an order via **`TransactionTemplate`** and **`JdbcTemplate`**. The goal is **one span enclosing the entire transaction**, while JDBC instrumentation (if enabled) adds child spans for individual SQL calls:

```java
import io.opentelemetry.api.GlobalOpenTelemetry;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.support.TransactionTemplate;

@Service
public final class OrderCommandService {
    private static final Tracer TRACER =
            GlobalOpenTelemetry.getTracer("order-persistence");

    private final TransactionTemplate transactions;
    private final JdbcTemplate jdbc;

    public OrderCommandService(
            TransactionTemplate transactions, JdbcTemplate jdbc) {
        this.transactions = transactions;
        this.jdbc = jdbc;
    }

    public long createOrder(long tenantId, long customerId) {
        Span span = TRACER.spanBuilder("orders.create")
                .setSpanKind(SpanKind.INTERNAL)
                .startSpan();
        span.setAttribute("app.operation", "create_order");

        try (Scope scope = span.makeCurrent()) {
            Long id = transactions.execute(status ->
                    jdbc.queryForObject(
                        """
                        INSERT INTO orders
                            (tenant_id, customer_id, status)
                        VALUES (?, ?, ?)
                        RETURNING id
                        """,
                        Long.class, tenantId, customerId, "NEW"));

            if (id == null) {
                throw new IllegalStateException("No generated order id");
            }
            return id;
        } catch (RuntimeException ex) {
            span.recordException(ex);
            span.setStatus(StatusCode.ERROR);
            throw ex;
        } finally {
            span.end();
        }
    }
}
```

This assumes `orders`, `TransactionTemplate`, `JdbcTemplate`, and the transaction manager are configured; SQL **`RETURNING`** uses PostgreSQL syntax. This illustrates **telemetry scoping**, not a full production use case—real code needs tenant authorization, idempotency keys, inventory checks, error handling, and validation.

Notes:

- **`Scope`** activates the span on the current thread so compatible JDBC spans attach as children of **`orders.create`**.
- **`TransactionTemplate.execute`** returns only after the transaction manager finishes ending the transaction, so the outer span captures commit-time errors. This differs from creating a span inside a Spring proxy-wrapped **`@Transactional`** method.
- Call **`recordException`** and set **`StatusCode.ERROR`** when a real failure breaks the use case; do not mark expected business rejections as system errors if they represent valid API behavior.
- Avoid putting **`customerId`**, emails, card numbers, payloads, or SQL literals into span attributes without explicit privacy approval.
- If a Java agent already generates a service-level span for this method, check for duplicates. Manual spans should add semantics automatic instrumentation lacks.

## 8. Spring `@Transactional` and Where Commit Appears in the Trace

A common pitfall:

```java
@Transactional
public void updateProfile(...) {
    Span span = tracer.spanBuilder("profile.update").startSpan();
    try (Scope scope = span.makeCurrent()) {
        repository.update(...);
    } finally {
        span.end();
    }
}
```

With **Spring proxy-based transaction management**, the transaction interceptor starts the transaction **before entering the method body** and executes `COMMIT` **after the method body returns**. Therefore, the manual span inside the method closes **before commit**, missing commit latency and flush/commit constraint failures.

```text
Transaction interceptor
    BEGIN / open transaction
       |
       +-- enter service method
       |     span profile.update
       |       repository UPDATE
       |     end span
       |
    COMMIT or ROLLBACK
       |
    return to controller / throw exception
```

Options:

- Create the span in an **outer caller outside the proxy** when full transaction timing is needed.
- Use **`TransactionTemplate`** with an enclosing span as in Section 7.
- Use transaction manager or driver instrumentation capable of measuring commit directly.
- Monitor the **HTTP server span** and exception mapping so requests are never marked successful before the transaction truly commits.

Never alter transaction boundaries solely to "make traces look nicer". Data invariants, propagation, and retry semantics come first. Also watch out for **Spring self-invocation**, which bypasses `@Transactional` proxies and shifts actual commit points unexpectedly.

## 9. Correlating Connection Pools with SQL Execution

A slow JDBC query sometimes means **no connection was available yet**:

```text
Application calls DataSource.getConnection()
                |
                +-- wait for pool to grant connection: 850 ms
                |
                v
Connection acquired
                |
                +-- execute SELECT: 40 ms
                |
                v
Return result
```

If tracing shows only the **40 ms** SQL span, total request time still exceeds 900 ms. Correlate:

- **HikariCP connection acquisition metrics:** wait time to borrow a connection.
- **Active/idle/pending connections** in the pool.
- **Connection usage duration:** how long a logical connection stays borrowed.
- **JDBC statement spans:** execution durations observed by instrumentation.
- **Transaction duration:** whether transactions hold connections while waiting on external services.

Key metrics:

| Metric | Meaning |
| --- | --- |
| **`connections.active`** | Connections currently borrowed |
| **`connections.idle`** | Idle connections in the pool |
| **`connections.pending`** | Threads waiting to borrow |
| **`connection.acquire duration`** | Wait time to acquire a connection |
| **`connection.usage duration`** | Borrow-to-return hold duration |
| **`connection timeout count`** | Borrow attempts exceeding timeout |

Exact names vary across Micrometer, HikariCP, exporters, and configuration. Never hardcode one metric name across all versions. Fast pool acquisition also does not guarantee fast SQL; inspect both.

**Pool exhaustion is not always solved by raising `maximumPoolSize`.** Long open transactions, lock-holding queries, leaked connections, or excessive workers can cause it. Enlarging the pool can shift overload straight onto PostgreSQL as session counts climb.

## 10. A JDBC Span Does Not Equal PostgreSQL CPU Time

Seeing a span:

```text
DB UPDATE inventory     duration = 1200 ms
```

Those 1200 ms can include:

- Driver network request transmission.
- Waiting for PostgreSQL to receive and schedule work.
- Waiting on row or table locks.
- Index/heap scans, disk reads, computation, sorting, or hashing.
- Transferring results and driver response parsing.
- Additional cursor fetches on a `ResultSet`, depending on instrumentation scope.

Thus **DB client span duration differs from server-side execution time** reported by the database. Likewise, the statement may finish quickly while subsequent ORM entity mapping takes significant time.

For root-cause analysis, pair traces with:

1. **PostgreSQL wait events / blockers** from the incident window.
2. **`pg_stat_statements`** to find query patterns dominating total time.
3. Controlled **`EXPLAIN (ANALYZE, BUFFERS)`** to inspect query plans.
4. **HikariCP and JVM metrics**, especially pool waits and GC pauses.
5. **Timestamps, service versions, deploys, and DB instances** to rule out configuration shifts.

Never conclude a query lacks an index solely because its JDBC span was long.

## 11. Database Span Semantics

OpenTelemetry defines **semantic conventions** for database client spans. Common concepts include:

| Information group | Meaning | Low-sensitivity example |
| --- | --- | --- |
| **`db.system.name`** | Database type under newer conventions | `postgresql` |
| **`db.namespace`** | Database or relevant logical namespace | `application_db` |
| **`db.operation.name`** | High-level SQL operation | `SELECT`, `INSERT`, `UPDATE` |
| **`db.collection.name`** | Table/collection name when safely instrumented | `orders` |
| **`db.query.summary`** | Normalized query summary | `INSERT orders` |
| **`server.address` / `server.port`** | Network target | `db-writer.internal`, `5432` |
| **`error.type`** | Privacy-safe error classification | exception class / error category |

Older versions may emit **`db.system`**, **`db.name`**, **`db.statement`**, **`db.operation`**, or other names. Never copy attribute names into dashboards without checking your agent's actual output; conventions evolve and some libraries use opt-in transition modes.

**Span names must be stable and low-cardinality**, for instance:

```text
Good:   "SELECT orders"
        "UPDATE inventory"
        "checkout.place_order"

Avoid:  "SELECT orders WHERE id = 831726"
        "checkout for user alice@example.com"
        "UPDATE /tenant/10012/order/987654"
```

Dynamic IDs explode span-name cardinality and leak sensitive info. When resource-level correlation is needed, use access-controlled logs and bounded identifiers rather than embedding resource IDs in operation names.

## 12. SQL Statements and Bind Parameters: Protecting Data in Traces

An obvious risk is recording full SQL containing literals:

```sql
SELECT id FROM customers
WHERE email = 'someone@example.com'
  AND phone = '...';
```

That pushes personal data into trace backends often accessible to broader teams than the database. Parameterized SQL:

```sql
SELECT id
FROM customers
WHERE tenant_id = ?
  AND email = ?;
```

is safer to observe because structure and values are separated. However, **never assume every agent emits only SQL templates**: some settings or libraries capture statements, bind parameters, exception messages, or custom fields containing literals.

Recommended safeguards:

- Prefer **query summaries / operation names** and normalized SQL where needed.
- Disable capture of **bind values, request/response bodies, credentials, tokens, emails, and account numbers** by default.
- Whenever SQL text is collected, enforce **scrubbing/redaction** and verify against synthetic data.
- Clearly govern telemetry destinations, viewing permissions, encryption, retention, and deletion workflows.
- Watch out for **SQL comments**, query hints, or dynamic identifiers carrying IDs or metadata.
- Never embed PII in exception messages or custom attributes for quick debugging.

**Query parameterization prevents SQL injection**, whereas **observability redaction protects privacy**. Both are required; a proper `PreparedStatement` can still leak parameters if instrumentation is misconfigured.

## 13. Using Traces to Spot N+1 Queries

Suppose `GET /orders` lists 50 orders with customer names. If the ORM loads the order list and lazily queries each customer row-by-row:

```text
GET /orders                                950 ms
  |
  +-- SELECT orders                        45 ms
  +-- SELECT customers WHERE id=?          13 ms
  +-- SELECT customers WHERE id=?          17 ms
  +-- SELECT customers WHERE id=?          16 ms
  +-- ... ~50 similar SELECT queries ...
```

Each individual query looks fast, yet **high round-trip count** slows the request. Traces expose the pattern visually, while SQL/ORM metrics count calls accurately.

Remediation options:

- Use **`JOIN FETCH`**, entity graphs, or tailored projections fetching only needed columns.
- Configure provider-appropriate batch fetching.
- Design queries around screen needs rather than materializing deep lazy entity graphs.
- Check trade-offs: joining multiple to-many associations can multiply duplicate rows and payload size.
- Re-measure latency, memory, SQL counts, and correctness afterward.

Look beyond the "single longest span". With N+1 patterns, **many tiny spans create substantial total cost**. At the same time, repeated `SELECT`s are not always an N+1 bug—verify code structure and data intent.

## 14. Tracing Transactions, Commits, and Rollbacks

A use case updating multiple tables:

```text
BEGIN
  UPDATE inventory
  INSERT orders
  INSERT outbox_events
COMMIT
```

The sum of the three SQL queries does not necessarily equal transaction duration:

- **Reads and business checks** occur between SQL statements.
- The DB may **wait on locks** during `UPDATE`.
- ORMs may defer SQL emission until flush.
- **`COMMIT`** incurs WAL flush or synchronous replication ACK latency.
- On failure, **`ROLLBACK`** incurs its own cost and state transitions.

A helpful trace might show:

```text
orders.place                           740 ms
  |
  +-- db.transaction                    720 ms
       +-- UPDATE inventory             480 ms
       +-- INSERT orders                 25 ms
       +-- INSERT outbox                 18 ms
       +-- commit                        90 ms
       +-- other in transaction         ...
```

This is an **idealized model when instrumentation captures everything**, not guaranteed automatic output. Never fake a commit child span by timing code before `COMMIT` and mislabeling it.

**Flush is not COMMIT.** A JPA application can succeed on `flush()` and fail on `COMMIT` afterward; if telemetry marks success before the commit boundary, dashboards lie. Place outcome spans outside the transaction boundary.

## 15. Observing Locks, Deadlocks, and Isolation

Suppose a JDBC span `UPDATE inventory` takes over a second. If PostgreSQL reports the session waiting on **`Lock`**, causes may include:

- Two requests updating the same product concurrently.
- A transaction holding rows open while calling an external service before commit.
- A migration/DDL holding a schema lock.
- Another uncommitted transaction delayed by an error or slow path.

**Wait events** supply DB evidence missing from traces:

```sql
SELECT pid,
       application_name,
       state,
       wait_event_type,
       wait_event,
       clock_timestamp() - query_start AS query_elapsed,
       clock_timestamp() - xact_start AS transaction_elapsed
FROM pg_stat_activity
WHERE datname = current_database()
ORDER BY query_start NULLS LAST;
```

This is a **snapshot at query time**; completed requests are already gone. Appropriate privileges are required, and visibility into other users' sessions may be restricted.

Finding currently lock-blocked sessions:

```sql
SELECT a.pid AS waiting_pid,
       pg_blocking_pids(a.pid) AS blocking_pids,
       a.wait_event_type,
       a.wait_event,
       clock_timestamp() - a.query_start AS waiting_duration
FROM pg_stat_activity AS a
WHERE a.wait_event_type = 'Lock'
  AND a.datname = current_database();
```

Notes:

- **`pg_blocking_pids`** identifies current blockers at observation time, not a full historical transaction graph.
- **`state = 'idle in transaction'`** indicates an open transaction running no SQL; audit application boundaries.
- Never fire **`pg_terminate_backend`** straight from a dashboard just because a session is waiting; require authorization and transaction impact checks.
- If Java receives **`40P01` (`deadlock_detected`)** or **`40001` (`serialization_failure`)**, classify it and retry the **entire transaction** where safe—never retry only the failed SQL inside an aborted transaction.
- Link failed-request traces to conflict/retry metrics, without expecting traces to serve as a complete row-lock ledger.

## 16. `pg_stat_statements` Provides System-Wide Query Visibility

In PostgreSQL, **`pg_stat_statements`** (when installed and configured) tracks aggregate statistics:

```sql
SELECT queryid,
       calls,
       total_exec_time,
       mean_exec_time,
       rows
FROM pg_stat_statements
ORDER BY total_exec_time DESC
LIMIT 20;
```

This reveals SQL shapes dominating total execution time or call volume over an observation period.

Keep these limits in mind:

- It stores **cumulative/normalized per-query aggregates**, not distributed traces.
- **`queryid`** is not a globally immutable trace ID; it can change across versions, configs, and environments.
- **`total_exec_time`** and **`mean_exec_time`** reflect PostgreSQL-side measurement, differing from JDBC client span duration.
- Data exists only if extension, privileges, and tracking are enabled; never install extensions in production impulsively during an incident.
- The **`query`** column can contain sensitive info in certain setups; restrict access and logging.

When one trace shows 60 small `SELECT`s, **`pg_stat_statements`** confirms overall call count and aggregate cost across the cluster, though it does not link individual trace calls directly into those aggregates.

## 17. `EXPLAIN` and the Limits of Reproducing a Trace

When suspecting a bad query plan, gather the **SQL template**, parameter types, data distribution, indexes, and statistics. Example:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, total_amount
FROM orders
WHERE tenant_id = 10
  AND status = 'PAID'
ORDER BY id DESC
LIMIT 50;
```

**`EXPLAIN ANALYZE` actually executes the SQL.** For `INSERT`/`UPDATE`/`DELETE`, use a test environment or carefully designed rollback; even expensive `SELECT`s can burden production. Example queries use synthetic values—never copy real customer values into docs or traces.

A critical distinction:

```text
Slow JDBC span at 10:02:
  PostgreSQL waited 1.5s on a row lock.

Running EXPLAIN at 10:10:
  Blocker is gone.
  The same SELECT/UPDATE runs instantly.
```

**Running `EXPLAIN` later will not reproduce transient lock schedules from the incident.** Combine metrics history, wait events, collected logs, and controlled concurrency tests.

## 18. Correlating Traces with Structured Logs

Logs become far easier to navigate when every event includes the current **`trace_id`** and **`span_id`**:

```text
timestamp=... level=INFO service=order-service
operation=create_order trace_id=... span_id=...
message="Order creation started"
```

With OpenTelemetry/MDC instrumentation enabled, logging frameworks inject trace/span IDs automatically. To read context manually in Java:

```java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanContext;

SpanContext context = Span.current().getSpanContext();
if (context.isValid()) {
    log.info(
            "Order operation completed trace_id={} span_id={}",
            context.getTraceId(), context.getSpanId());
}
```

**`log`** is the application logger, assuming code runs inside an active span. Never invent random strings called **`trace_id`** disconnected from trace context. When using MDC, ensure it is cleared/restored whenever threads return to pools.

A trace ID is useful only when:

- Logs across participating components share the same trace context.
- Async paths preserve context across thread handoffs.
- Log backend queries enforce proper authorization and retention.
- Trace IDs are never treated as bearer tokens granting access to other users' private logs.

## 19. Extending Trace Correlation to PostgreSQL: What Works and What Doesn't

PostgreSQL **does not automatically understand Java's W3C `traceparent`** merely because the client is traced. A session tracks PID, `application_name`, DB metadata, and SQL; trace IDs belong to application observability.

Practical investigative correlation techniques:

1. Grab **`service.name`**, DB endpoint, and exact timestamps from the trace.
2. Combine **pool metrics**, JDBC call timestamps, and wait-event snapshots.
3. Use a stable **`application_name`** per service/pool (e.g., **`order-service`**), rather than turning it into a per-trace ID.
4. Where supported and permitted, capture **ephemeral backend PID/connection identity** to correlate within one connection lease.
5. Use DB/proxy-level logging/tracing or dedicated correlation tools when finer SQL-level linkage is required, evaluating permissions and overhead.

Specifically:

- **PIDs are reused** after sessions exit. Never treat PID as a permanent identifier.
- Connection pools reuse the same DB session across thousands of requests, so **`application_name` or backend PID does not identify a single trace ID**.
- Mutating **`application_name`** per request creates high cardinality, risks info leaks, or leaks stale state across pooled checkouts if resets fail.
- Injecting trace IDs into **SQL comments** can bloat logs, hurt query normalization/caches, and leak metadata; avoid enabling it by default without security and performance review.
- Per-SQL end-to-end correlation requires coordinated instrumentation across **client, proxy, driver, and DB telemetry**, not just adding an HTTP header.

## 20. Context Propagation Across Async, Executors, and Message Brokers

An application service may dispatch **`CompletableFuture`**, **`ExecutorService`**, **`@Async`**, or broker events. Because context binds to the active thread, **switching threads without propagation** breaks parent–child links.

Example wrapping a `Runnable` with current context:

```java
import io.opentelemetry.context.Context;
import java.util.concurrent.Executor;

public void schedule(Executor executor, Runnable work) {
    Runnable propagated = Context.current().wrap(work);
    executor.execute(propagated);
}
```

In practice:

- Agents or framework integrations may already propagate context; check before wrapping manually to avoid redundancy.
- **Context propagation does not carry JDBC `Connection`s or transactions across threads.** Thread-bound transactions maintain their own lifecycle.
- With **message brokers**, inject/extract trace context via supported headers/metadata alongside message IDs, attempt counts, and business correlation.
- Jobs processing messages hours later often need **span links** to producers rather than stretching one logical parent span across hours.
- During retries, separate **attempt spans** from the **logical business task** so retries do not look like multiple created orders.
- Never stuff bearer tokens, SQL text, or sensitive payloads into baggage just for "easy searching".

A grave mistake is assuming a worker thread shares the caller's JDBC transaction simply because both share a trace ID. **Trace context provides observability**, not atomicity, isolation, or a shared DB session.

## 21. Span Links and Fan-In Batch Jobs

Suppose a consumer batches 100 events into one bulk `INSERT`. The batch has **multiple producers**:

```text
Producer trace A ---- message A ---+
Producer trace B ---- message B ---+--> Consumer batch trace C
Producer trace D ---- message D ---+
```

Here, **span links** to source contexts express causality better than picking one arbitrary parent. However, do not link every item in a million-row batch: span size and telemetry overhead would explode.

Strategies:

- Keep **`job_id`/`batch_id`** in access-controlled correlation metadata rather than span names.
- Use a **bounded number of span links** or representative sampling per use case.
- Track **`rows processed`, `duplicates`, `conflicts`, and `retry attempts`** in metrics rather than counting spans.
- For outbox/inbox consumers, rely on logs/metrics of **event versions and commit outcomes** to verify idempotency rather than traces alone.

## 22. Separating Database Errors from Business Rejections in Traces

Not all exceptions carry equal operational severity.

| Scenario | Technical signal | Common meaning |
| --- | --- | --- |
| **`23505 unique_violation`** | `SQLException` / translated exception | May be expected business conflict or logic bug |
| **`40001 serialization_failure`** | Transaction aborted | Eligible to retry full transaction when safe |
| **`40P01 deadlock_detected`** | One transaction aborted by DB | Bounded retry after analyzing lock contention |
| **`08xxx` connection exception** | Connectivity error | Depending on timing, `COMMIT` outcome may be unknown |
| **`57014 query_canceled`** | Query canceled / timeout | Inspect driver, statement timeout, and deadlines |
| **Hikari pool borrow timeout** | Failed to acquire connection on time | Does not necessarily mean DB queries are slow |
| **Optimistic lock conflict** | `UPDATE` version mismatch or `@Version` failure | Often expected concurrent edit conflict |

**Never flag every business conflict as a system outage** when an API intentionally returns `409` per design. Conversely, a sudden spike in `unique_violation` can signal a bug or retry storm—use categorized metrics to tell them apart.

When recording errors:

- Record **`error.type`** or SQLSTATE per policy without copying raw SQL/payloads.
- Use span events for retry attempts, deadlines, or key fallbacks.
- Set span status `ERROR` only when the operation genuinely fails per defined semantics.
- Never let telemetry catch and swallow transaction exceptions; telemetry must **observe**, never alter error paths.
- An HTTP 200 response can still trigger a failing async transaction later; emit spans/metrics for background stages too.

## 23. Sampled Traces Cannot Serve as the System-Wide Denominator

Not every request is traced. High-throughput systems use sampling to control cost:

```text
100,000 requests/minute
    |
    +-- Metrics record total volume
    |
    +-- Subset sampled as traces
           |
           +-- normal requests
           +-- slow requests
           +-- error requests
```

Common strategies:

- **Head sampling:** decided at request start; cheap, yet can miss rare failures because outcomes aren't known upfront.
- **Parent-based sampling:** honors upstream sampling decisions per policy; handle untrusted inbound headers carefully.
- **Tail sampling:** decides after observing duration/status/attributes; captures errors and tail latency better, at higher collector memory/buffer/complexity cost.
- **Rule-based sampling:** prioritizes critical services/endpoints/errors within cost caps.

Production systems rely on **broadly collected metrics** for error rates and latency distributions, while traces explain sampled requests. If only 1% of traces are kept, never count `ERROR` spans and report that as the **true error count** without sampling weights and context.

**Sampling is not access control.** Sampled traces still require redaction, encryption, RBAC, and retention limits.

## 24. Linking Metrics and Traces via Exemplars

A latency histogram may show query p99 exceeding one second, yet the team wants **a concrete request** from that tail. Some observability stacks support **exemplars**: metric samples carrying a trace/span reference.

```text
HTTP request duration histogram
  p99 = 1.8 s
      |
      +-- exemplar -> trace_id -> trace timeline
                           |
                           +-- JDBC UPDATE inventory 1.2 s
                           +-- PostgreSQL Lock wait
```

Caveats:

- Not every exporter or backend supports exemplars or shares the same retention window.
- An exemplar points to **one example**, not proof every slow request shares the exact same cause.
- Enforce access control between metric dashboards and trace details whenever traces hold sensitive metadata.
- Keep metric labels low-cardinality; never add **`trace_id`, `customer_id`, or `order_id`** as time-series labels.

Putting **`trace_id` in metric labels** creates explosive cardinality and storage cost. Exemplars provide bounded correlation specifically for this purpose without polluting metric dimensions.

## 25. Cardinality, Overhead, and Telemetry Guardrails

Tracing adds runtime work:

- Allocating spans, contexts, and metadata on the JVM.
- Intercepting every JDBC or HTTP call.
- Buffering and exporting via OTLP/collectors.
- Storing and indexing traces in backends.

On a request executing thousands of SQL statements, capturing every child span can be prohibitive. Best practices:

1. Keep **span names stable** and free of user/order IDs.
2. Cap attribute, event, and link counts; never store huge SQL results.
3. Measure **CPU, heap, GC, and latency overhead** with agents enabled under representative load.
4. Bound exporter queues/buffers with graceful drop policies instead of stalling business threads.
5. Tune sampling around investigative needs; use dedicated metrics for total SQL call counts.
6. Avoid over-instrumenting tiny Java helpers that drown traces in noise.
7. Monitor **dropped spans, exporter failures, collector memory, and tail-sampling state**.

**Telemetry must never become a single point of failure for business transactions.** If the collector goes down, the app must drop/buffer within bounds rather than hanging requests waiting to export spans.

## 26. Multi-Tenant Observability Without Data Leaks

In multi-tenant systems, filtering traces by tenant is genuinely useful. Yet with millions of tenants:

- Using all tenant IDs as **metric labels** explodes cardinality.
- Embedding emails, names, or resource IDs into **span names** leaks data and inflates cost.
- Capturing SQL bind parameters lets trace viewers inspect other tenants' records.
- Shipping traces across regions or third parties can violate data residency rules.

Safer strategies:

1. Use low-cardinality attributes like **`operation`, `outcome`, `dependency`, `environment`**.
2. Use tenant cohorts/tiers or approved protected mappings when grouping is authorized.
3. Use access-controlled **incident/correlation IDs** when investigating a specific request.
4. Enforce role-based access and separate retention on trace backends.
5. Redact exception messages and custom events that may contain payloads.
6. Test data governance using synthetic inputs containing mock sensitive values.

Never let the trace backend turn into a side-door data browser bypassing application authorization.

## 27. Tracing Retries, Idempotency, and Uncertain Commit Outcomes

An order API may retry on deadlocks or connection errors:

```text
orders.create (logical request)
  |
  +-- attempt 1
  |     +-- INSERT orders
  |     +-- COMMIT -> timeout/connection loss
  |
  +-- reconcile request_key
  |
  +-- attempt 2 (only if policy permits)
        +-- check persisted state
        +-- return stored result or write safely
```

Traces should distinguish:

- **Logical request:** one business intent.
- **Attempt:** each execution try.
- **Database transaction:** atomicity boundary of one attempt.
- **Idempotency key:** stable key across retries (avoid logging raw values unnecessarily).
- **Final outcome:** success, conflict, failure, or **unknown** after lost commit response.

Never assume an `SQLException` right after `COMMIT` means **guaranteed rollback**. If the server committed and the response dropped, two attempts must not create two orders. Reconcile using request IDs and unique constraints.

**Traces reveal multiple attempts**, yet cannot prove durability on their own. Verify actual state in the authoritative DB, outbox, and idempotency tables.

## 28. Diagnosing Replica and Cache Delays

Not every `GET` hits the PostgreSQL primary:

```text
GET /profile
   |
   +-- Redis cache hit -> 5 ms
   |
   +-- Cache miss
         |
         +-- PostgreSQL read replica -> 60 ms
         +-- cache fill -> 8 ms
```

Traces should reflect cache/DB boundaries using non-sensitive metadata:

- **Cache hit/miss** spans are helpful when instrumented, without recording PII-bearing cache keys.
- **Replica reads** can be fast yet return stale data due to replication lag.
- **Read-your-writes** requires version/LSN fences or primary routing; a fast `GET` span proves nothing about freshness.
- **Fallbacks** from replica to primary should emit events/metrics to monitor cost and rate.
- When queries pass through a proxy, know whether the trace endpoint names the **proxy** or the actual DB node.

**Latency** and **freshness/correctness** are orthogonal axes. Dashboards optimizing response time alone can overlook stale-data bugs.

## 29. From Symptom to Root Cause: Playbook for a Slow Request

Suppose a `POST /orders` request takes 2.8 seconds. Workflow:

**Step 1 — Pick a representative traced request.** Grab a `trace_id` from logs/correlation or an exemplar; confirm endpoint, timestamp, service version, region, outcome, and sampling context.

**Step 2 — Read the timeline.** Inspect parent HTTP span, service span, JDBC spans, outbound calls, and uninstrumented gaps. Never blindly add child durations.

**Step 3 — Compare against pool metrics.** If there is a long gap before JDBC starts, inspect **connection acquire p99, pending, active, and usage duration**. Never blame missing indexes before a connection was even borrowed.

**Step 4 — Inspect DB wait events and contention.** For slow JDBC `UPDATE` spans, inspect **`pg_stat_activity`, blockers, lock waits, and transaction durations** from that exact time window. Post-incident snapshots may no longer show the blocker.

**Step 5 — Inspect query workload.** If there are many `SELECT`s, check for N+1; for one heavy query, review `pg_stat_statements`, controlled `EXPLAIN`, indexes, and data skew.

**Step 6 — Inspect transactions and commits.** If `COMMIT` dominates, check WAL/storage flushes, synchronous replication, long transactions, and network. Low SQL execution time does not guarantee fast commit.

**Step 7 — Check errors and retries.** Multiple attempts stretch requests; inspect SQLSTATEs, idempotency, and verify only safe full-transaction retries occur.

**Step 8 — Re-verify after changes.** Compare p95/p99 metrics, pool pending, DB load, error rates, correctness, and fresh traces across representative requests.

### 29.1. Numerical Analysis Example

```text
HTTP request                                    2800 ms
  checkout.create                              2670 ms
    pool acquire                               1300 ms
    INSERT orders                               45 ms
    UPDATE inventory                           850 ms
    INSERT outbox                               30 ms
    commit                                      90 ms
    other intervals                            ...

Parallel observations:
  Hikari pending connections spiked sharply.
  PostgreSQL: UPDATE inventory waiting on Lock.
  HTTP 5xx rising as requests breach deadlines.
```

Likely **two interacting issues exist simultaneously**: pool starvation driven by long transaction holds, and lock contention on `inventory`. Simply enlarging the pool could worsen contention. Identify which transactions hold locks, how long they stay open, concurrency on hot products, and whether the update scope can be narrowed.

## 30. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| "Having a trace ID means PostgreSQL knows which request is running." | DBs do not natively track Java W3C trace context; dedicated correlation is needed |
| "A 1-second JDBC span means 1 second of DB CPU." | Includes network, lock waits, driver overhead, and fetching |
| "No JDBC span means no queries ran." | Instrumentation, sampling, or context may be missing/unsupported |
| "Child durations always add up to the parent." | Spans can nest, run in parallel, or leave uninstrumented gaps |
| "Returning from a service method means the transaction committed." | With `@Transactional` proxies, commit occurs after the method body |
| "Successful `flush()` means durable write." | Flush is not commit; transactions can still roll back |
| "Using `PreparedStatement` prevents traces from leaking data." | Agents may still capture parameters/messages if misconfigured |
| "Logging full SQL text is best for debugging." | Easily leaks PII, tokens, and literals; prefer summaries and redaction |
| "High Hikari pending means raise pool size." | Check long transactions, connection leaks, and DB capacity first |
| "A fast read means fresh data." | Replicas/caches can be stale; enforce consistency contracts |
| "Put `trace_id` as a label on every metric." | Explodes cardinality; use exemplars/correlation instead |
| "1% trace sampling accurately measures error rate." | Use broad-coverage metrics as the denominator |
| "Switching threads keeps the same transaction via trace context." | Trace context does not propagate JDBC connections or transactions |
| "`queryid` in `pg_stat_statements` is a trace ID." | It identifies normalized SQL stats, not an individual request trace |
| "A JDBC error proves the transaction didn't commit." | Disconnects during commit yield uncertain outcomes |
| "Enable every span and attribute everywhere." | Overhead, cardinality, and privacy risks can be severe |

## 31. Testing Instrumentation Instead of Just Checking Dashboards

Verify tracing **semantics** in automated tests. Suggested scenarios:

1. An HTTP request yields **server span**, service span, and JDBC spans in proper parent–child order with auto-instrumentation enabled.
2. **Manual business spans** wrap transactions as designed; commit failures record errors on the enclosing span.
3. Two independent requests receive distinct trace IDs with zero context leakage across pooled worker threads.
4. Outbound HTTP/messages propagate trace context per policy without dropping parents or links.
5. Queries hitting SQLSTATE **`23505`/`40001`** classify exceptions properly and handle transactions per rules.
6. **Connection acquisition timeouts** are not misattributed in telemetry as slow server-side SQL execution.
7. ORM N+1 patterns remain visible via span patterns or SQL call-count metrics.
8. Lowering trace sampling leaves **total request/error metrics intact** without losing business counts.
9. Inputs with mock emails, tokens, and SQL bind values never leak into **span names, attributes, or logs** outside permitted rules.
10. Collector outages do not hang the API indefinitely or OOM the JVM from unbounded telemetry buffers.

For OpenTelemetry Java unit/integration tests, use a version-compatible **in-memory exporter / test SDK** to assert span names, parent links, events, and attributes. Still, in-memory exporter tests **cannot replace** real PostgreSQL integration tests for real SQL and transaction boundaries.

When testing Java-agent auto-instrumentation, launch test JVMs with the agent or matching instrumentation active; adding only the OpenTelemetry API dependency will not produce JDBC spans. Validate against your exact runtime stack instead of brittle assertions tied to another version's span names.

## 32. Hands-On Exercises

### Exercise 1. Reading the Timeline

A request takes 1.6 seconds. The JDBC query span is 80 ms, while Hikari acquire duration is ~1.1 seconds. What should you investigate first?

**Hint:** Investigate the connection pool: active/pending counts, connection usage duration, long transactions, or connection leaks. Never blame missing indexes from total request duration alone.

### Exercise 2. Commit Outside the Service Method

A **`@Transactional`** method creates a span inside its body, calls a repository, and ends the span. Then the Spring proxy fails on `COMMIT`. Why might the span look successful even though the request failed?

**Hint:** The manual span closed before the transaction interceptor committed. Enclose the transaction from outside or instrument commit boundaries directly, handling exceptions at the outer layer.

### Exercise 3. Slow JDBC Span

An `UPDATE` span takes 2 seconds. Can we conclude an index is missing?

**Hint:** No. Check lock waits, network, DB server execution, and driver behavior using `pg_stat_activity`, `pg_stat_statements`, and controlled `EXPLAIN`.

### Exercise 4. N+1

A `GET` displays 100 orders, and the trace shows 1 `SELECT orders` plus 100 `SELECT customers`. What pattern does this suggest?

**Hint:** Likely N+1 queries. Inspect ORM lazy loading, projections, `JOIN FETCH`/batch fetching, and re-measure SQL call counts.

### Exercise 5. SQL Parameters

A team enables recording all bind parameters in traces for debugging. Why is this risky even when using `PreparedStatement`?

**Hint:** Parameters may hold PII, tokens, or payment data, and trace backends often have broader access and different retention. `PreparedStatement` prevents injection, not telemetry data exposure.

### Exercise 6. Trace Context Across Executors

A service spawns a `CompletableFuture` on a thread pool, and downstream JDBC spans appear as a brand-new trace. Where should you look?

**Hint:** Thread-boundary context propagation; check auto-instrumentation or wrap `Runnable`/`Callable`/`CompletionStage` context. Never confuse trace propagation with transaction propagation.

### Exercise 7. Traces and `pg_stat_statements`

A PostgreSQL dashboard shows a `queryid` with `mean_exec_time` 200 ms. Can you use `queryid` as a trace ID to pull up the exact request that ran it?

**Hint:** No. `queryid` aggregates normalized SQL shapes, not individual requests. Use timestamps, service metadata, normalized queries, and proper correlation.

### Exercise 8. Trace ID in Metrics

A team wants to add **`trace_id`** as a label on the HTTP latency histogram. Why is this a bad idea?

**Hint:** It creates a unique time series per request, exploding cardinality. Keep metric labels low-cardinality and use exemplars to jump to traces.

### Exercise 9. Traces vs. Data Correctness

A `GET profile` against a replica returns in 10 ms yet shows stale data right after a `PUT`. Does tracing fix the problem?

**Hint:** Tracing confirms the `GET` hit the replica/cache and measures latency. Enforcing read-your-writes requires primary routing, version/LSN fences, or contract-aligned fallbacks; low latency does not guarantee freshness.

### Exercise 10. Retrying After a Failed `COMMIT`

A JDBC `COMMIT` span ends with a connection exception. Can the app assume the transaction rolled back and resend order creation with a new request ID?

**Hint:** No. The commit may have succeeded while the response was lost; use a stable idempotency key and reconcile against the authoritative source.

### Exercise 11. Sampling

With 10,000 requests/min and only 100 traces stored, can you count 2 error traces and report an error rate of 0.02%?

**Hint:** No. Sampling rules may bias captured errors; use full-coverage metrics or statistically valid weighted estimators.

### Exercise 12. Lock Waits

PostgreSQL reports an `UPDATE` waiting on `Lock`, and a trace from the same period shows a long JDBC span. What should you verify next?

**Hint:** Identify the blocker, transaction duration, and lock hold time; correlate services, retries, and affected data. A single snapshot does not reveal full history.

### Exercise 13. Testing the Agent

A unit test adds the OpenTelemetry API without running the Java agent and expects JDBC spans to appear automatically. Is that realistic?

**Hint:** No. The API alone does not instrument JDBC; you need an agent, starter, or configured instrumentation.

### Exercise 14. Measuring Tracing Overhead

After enabling full SQL instrumentation, JVM allocations jump and the collector starts dropping spans. What should change?

**Hint:** Measure overhead, trim noisy spans/attributes, tune sampling, bound exporter buffers, and check for duplicate instrumentation. Never let telemetry endanger business transactions.

## 33. Persistence Tracing Checklist

1. **Purpose:** Which use cases must traces diagnose—latency, timeouts, contention, retries, failovers, or stale reads?
2. **Service identity:** Are `service.name`, version, and environment configured consistently without dynamic IDs?
3. **Context:** Do HTTP, messaging, and executors propagate trace context cleanly without leaking across requests?
4. **Span boundaries:** Are business use cases, transactions, pool acquisition, JDBC execution, and commits separated?
5. **Auto/manual balance:** Have you checked agent/starter behavior and eliminated duplicate JDBC spans?
6. **JPA/Spring:** Do transaction spans properly encompass commit/rollback around proxies and transaction managers?
7. **Queries:** Do SQL span names and attributes use safe summaries/operations without bind values or PII?
8. **Pools:** Are active/idle/pending, acquisition/usage durations, and connection timeouts measured?
9. **Database:** Are `pg_stat_activity`, wait events, `pg_stat_statements`, and `EXPLAIN` available under safe permissions and workflows?
10. **Concurrency:** Are SQLSTATEs, optimistic conflicts, deadlocks, and retry attempts classified?
11. **Consistency:** Do traces across primary/replica/cache paths support investigating freshness and version fences?
12. **Errors:** Are failed transactions, unknown commits, and business conflicts handled with accurate semantics?
13. **Sampling:** Do you capture slow/error traces while keeping full-coverage metrics and monitoring dropped telemetry?
14. **Cardinality:** Are dynamic IDs excluded from span names and metric labels, with bounded links and events?
15. **Privacy:** Are secrets, tokens, emails, SQL literals, and payloads blocked, with RBAC and retention on backends?
16. **Reliability:** Can collector/exporter outages occur without hanging the application or causing OOM?
17. **Tests:** Are instrumentation, parent–child links, async propagation, error status, and redaction tested?
18. **Runbooks:** Is there a documented path from `trace_id` to pools, DB waits, query plans, and post-fix verification?

## 34. Summary

**Correlating application traces with storage operations** means creating a consistent observational chain across **HTTP requests, application services, transactions, connection pools, JDBC/ORMs, and PostgreSQL**—not merely printing a trace ID in logs. Traces reveal **ordering and durations** across sampled requests, while pool metrics, SQL statistics, and wait events explain underlying bottlenecks. A long JDBC span does not automatically prove a missing index, just as a fast PostgreSQL query does not explain a slow end-to-end request.

In Java, pair **OpenTelemetry automatic instrumentation** with **meaningful manual business spans**, propagate context cleanly across threads and messages, align spans with Spring **commit/rollback** boundaries, and prevent duplicate instrumentation. Always protect **SQL parameters, personal data, and credentials**, enforce stable low-cardinality naming/attributes, and bound sampling and overhead. Finally, tie tracing to **metrics, structured logs, PostgreSQL diagnostics, concurrency tests, and runbooks** so persistence incidents are solved with evidence rather than guesswork.
