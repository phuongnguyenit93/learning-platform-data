# Verifying Resource Cleanup and Zero Connection Leaks After Failures

## Learning Objectives

An invoicing API calls PostgreSQL, reads data, and then calls a partner HTTP service. When the partner returns `503 Service Unavailable`, the API returns an error as expected. A test asserts `503` and passes. Yet after a few dozen retries, HikariCP reports `Connection is not available, request timed out`: an error branch held onto a connection, stream, or transaction too long without returning it to the pool. In another case, the app reads an HTTP client `ResponseBody` without closing the stream when JSON parsing fails, pinning sockets and HTTP pool connections; normal happy-path runs never expose this bug.

This is **Verifying Resource Cleanup and Zero Connection Leaks After Failures** in the **Errors and Resilience** chapter of module **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**. The learning scope is designing integration tests that verify real interactions across APIs, services, databases, messaging, and external dependencies using JUnit 5, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation for stable CI suites.

After this lesson, you will be able to:

- Explain the difference between a **validly borrowed connection**, a **connection held too long**, an **unreturned connection**, and a **closed pool**.
- Identify lifecycle owners for JDBC `Connection`, `Statement`/`ResultSet`, JPA streams, HTTP response bodies, HTTP clients, sockets, transactions, and threads.
- Use `try-with-resources`, `finally`, Spring `@Transactional`/`JdbcTemplate`, lifecycle beans, and cleanup guards at the right boundaries.
- Measure pools via HikariCP MXBeans/Micrometer and cross-check PostgreSQL `pg_stat_activity` **without drawing wrong conclusions from a single snapshot**.
- Inject controlled failures across databases, partner HTTP calls, parsers, streams, timeouts, cancellations, and retries.
- Write Spring Boot + PostgreSQL Testcontainers + WireMock/real HTTP integration tests verifying connections are returned after failures and subsequent calls succeed.
- Avoid false greens caused by TestContext rollbacks, single-threaded `MockMvc`, thread leaks, or poorly isolated teardowns.
- Design repeated-failure/stress tests with thresholds, deadlines, warm-ups, and negative controls to reliably catch leaks in CI.

## 1. Why Can a Test with the Right Error Response Still Leave a Leak?

Examine this flow:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as Spring API
    participant P as JDBC/Hikari pool
    participant D as PostgreSQL
    participant H as HTTP client pool
    participant R as Remote service
    C->>A: POST /api/billing/reconcile
    A->>P: Borrow JDBC connection
    P->>D: SELECT/UPDATE
    D-->>A: Result
    A->>H: Borrow HTTP connection
    H->>R: GET /risk-score
    R-->>A: 503 or error response
    Note over A,H: Error path may forget to close body
    Note over A,P: Transaction may hold connection across blocked retry
    A-->>C: 503
    C->>A: Retry multiple times
    Note over P,H: Pool saturates, new requests begin timing out
~~~

The minimum invariants of an integration test are not just **"the API returned the right status"**, but also:

1. When the operation finishes, every connection/stream owned by it is returned, closed, or handed off to an owner with an **explicit lifecycle**.
2. Across consecutive failures, retained resource counts do not grow unboundedly.
3. A valid request after failures still acquires a connection and finishes within the test SLA.
4. Transaction rollbacks and business cleanup are not left incomplete.
5. No background task from the test keeps holding connections or mutating data after the test returns.
6. Leak diagnostics identify **which resource, which error path, and which pool**, rather than blaming every open socket on a leak.

### An HTTP Status Does Not Prove Cleanup

| What the Test Checks | Evidence Gained | What Is Missing |
| --- | --- | --- |
| `status().isServiceUnavailable()` | Controller/advice maps error to 503 | Whether JDBC/HTTP connections were returned |
| `verify(mock).close()` | Mock recorded invocation | Whether the real connection pool remains usable |
| `@Transactional` test rollback | Test-managed JDBC transaction rolled back | Whether HTTP sockets, worker threads, or other transactions cleaned up |
| `pool.getActiveConnections()==0` at one instant | No active connections at that sample | Transient leaks, other pools, pending threads, running futures |
| No "leak detected" in logs | No warning crossed configured threshold | Leaks below threshold or inside other clients |
| Single happy-path pass | Happy path works | Repeated failures, slow consumers, post-timeout races |

Combine **pool observation + business invariants + post-failure liveness request + repeated failures**.

## 2. Classifying Resources and Their Owners

| Resource | Typical Owner | Proper Cleanup | Common Mistake |
| --- | --- | --- | --- |
| JDBC `Connection` directly from `DataSource` | Code borrowing connection | `close()` to return to pool | Closing only on happy path |
| JDBC `Statement`/`ResultSet` | Method opening them | `try-with-resources` | Early return before close |
| Connection via Spring `DataSourceUtils` | Spring transaction manager/owner | `DataSourceUtils.releaseConnection` in non-managed flows | Calling raw `close` ignoring tx binding |
| `JdbcTemplate` query | Spring framework | Cleans JDBC resources inside callbacks | Returning `ResultSet` reference outside callback |
| JPA `EntityManager` in transaction | Spring/JPA container | Tx/context closes via Spring | Returning lazy stream outside transaction |
| JPA `Stream<T>` query | Caller consuming stream | `try (Stream<T> stream = ...)` | Not closing on `limit`/`findFirst`/exception |
| HTTP `ResponseBody`/`InputStream` | Caller reading streaming response | Close stream/response | Dropping body on parse error |
| Apache/OkHttp pooled HTTP client | Spring bean or test-owned client | Close per client lifecycle | Creating a new client per request without closing |
| Spring `RestClient`/`WebClient` | Client/config/lifecycle | Consume/release per API, close connector on owner stop | Holding response body or `DataBuffer` indefinitely |
| Reactor Netty event loops | Reactor Netty shared resources / explicit `ConnectionProvider` | Shut down per owner lifecycle | Disposing global provider in each test |
| Kafka consumer | Container/consumer group | Spring container stop/close | Asserting immediately while consumer still processes |
| Executor/scheduler | Spring context or test creator | Shut down in owner, drain tasks | Shutting down shared Spring bean in `@AfterEach` |
| File/Object-storage stream | Service/adapter opening stream | Close across all paths | Aborting transfer without closing remote stream |
| DB/broker Testcontainer | Class/suite fixture | Stop after contexts/clients finish | Stopping container while cached Spring context stays alive |

**Rule:** Whoever opens or borrows a resource must explicitly define **who returns/closes it**; returning a resource after use **is not** destroying the pool or shared client. With HikariCP, `connection.close()` on a pooled connection returns it to the pool; calling `hikariDataSource.close()` shuts down **the entire pool** and must never run after each test sharing a context.

## 3. True Leaks, Legitimate Long Holds, and Pool Exhaustion: Do Not Confuse Them

### 3.1. Connection Leak

Code borrows a pooled connection or response/stream and fails to return it on an exit branch. Active/leased counts can climb with each failure until the pool is exhausted.

### 3.2. Long-Running Transaction

A valid transaction blocks waiting on locks, network calls, or long retries. Active connections drop once the deadline passes. This is **pool starvation** or a timeout design issue, not necessarily a missing close—still something integration tests should catch.

### 3.3. Pool Exhaustion Due to Concurrency

If Hikari max pool size = 4 and 20 requests concurrently need connections, queueing is normal. Active sits at 4, pending rises, then drops. Do not diagnose a leak solely from `active == maxPoolSize` during peak load.

### 3.4. Accidentally Closed Pool

Calling `dataSource.close()` inside `@AfterEach` on a singleton Spring bean breaks subsequent tests trying to borrow connections. That is lifecycle misuse, not a leak. Audit Spring context ownership.

### 3.5. Idle Sockets Kept Open by Keep-Alive

HTTP pools retain **idle keep-alive sockets** for reuse. That is normal behavior. In HTTP connection pools, `leased/active` and `available/idle` metrics differ; demanding `all sockets == 0` after every request creates false positives.

### 3.6. Idle PostgreSQL Sessions Are Not JDBC Leaks

Hikari proactively keeps idle physical connections open. PostgreSQL `pg_stat_activity.state = 'idle'` often reflects connections already returned and resting in the pool. By contrast, `idle in transaction` warrants investigation because a transaction remains open—though you still must check whether an active job owns it legitimately.

## 4. Boundary Diagram: Spring Transactions and Connection Pools

~~~mermaid
flowchart TD
    A["API request / @Transactional service"] --> B["Spring TransactionManager"]
    B --> C["Hikari DataSource"]
    C --> D["Pooled JDBC connection"]
    D --> E["PostgreSQL session"]
    B --> F{"Service finishes?"}
    F -->|Success| G["Commit + release connection"]
    F -->|Runtime exception| H["Rollback by default + release"]
    F -->|Caught exception inside tx| I["May commit unless marked rollback-only"]
    F -->|Timeout / blocked external call| J["Connection may remain leased"]
    G --> K["Pool idle/reusable"]
    H --> K
    I --> K
    J --> L["Await timeout/recover + verify release"]
~~~

### What Spring `@Transactional` Can Do

A method invoked **through a Spring proxy** with an active transaction manager binds a JDBC connection to the transaction context and releases/returns it when the transaction ends, even when an exception escapes the interceptor. Spring does not compensate already-sent HTTP side effects.

### What `@Transactional` Does Not Automatically Guarantee

- Code calling raw `DataSource.getConnection()` outside Spring transaction binding or leaking streams/result sets outside the method can still leak.
- Swallowing exceptions inside a transaction can commit broken business state even though the connection is eventually returned.
- Self-invocation (`this.otherTransactionalMethod()`) usually bypasses the proxy; tests assuming rollback can fail silently.
- Async tasks, Kafka listeners, and `RANDOM_PORT` requests on separate threads do not share the JUnit thread's test transaction.
- Long transactions wrapping remote HTTP calls still hold DB connections and locks; high active counts during slow HTTP calls reveal a design bottleneck.
- `REQUIRES_NEW` borrows an additional connection; size the pool for nested transactions and concurrency.

### Design to Minimize Connection Hold Times

Never keep a database transaction open across work that does not require ACID atomicity:

~~~java
// Anti-pattern: holds DB transaction open across slow network call.
@Transactional
public void reconcile(UUID id) {
    Row row = repo.findById(id).orElseThrow();
    var remote = partner.callWithTimeout(row.ref());
    row.apply(remote);
}
~~~

Alternative design:

~~~java
// Application service does NOT wrap HTTP inside a DB tx.
public void reconcile(UUID id) {
    ReconcileSnapshot snapshot = reader.loadCommitted(id);
    var remote = partner.callWithTimeout(snapshot.ref());
    writer.applyWithVersionGuard(id, snapshot.version(), remote);
}
~~~

`reader` and `writer` are Spring beans using short transactions, DTO snapshots, and optimistic guards. You don't always need to split every transaction; the goal is **avoiding holding JDBC connections across slow network I/O unnecessarily**.

## 5. Manual JDBC: `try-with-resources` and Failure Paths

Leak-prone anti-pattern:

~~~java
public long countOrders(DataSource source) throws SQLException {
    Connection connection = source.getConnection();
    PreparedStatement statement =
        connection.prepareStatement(
            "SELECT COUNT(*) FROM orders");
    ResultSet rs = statement.executeQuery();

    if (someValidationFails()) {
        throw new IllegalArgumentException("invalid");
    }

    rs.next();
    long count = rs.getLong(1);
    rs.close();
    statement.close();
    connection.close();
    return count;
}
~~~

If an exception occurs anywhere before `close()`, the connection may never return to the pool.

Correct version for a method **owning its own connection outside a Spring-managed transaction**:

~~~java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

public long countOrders(DataSource source) throws SQLException {
    try (Connection conn = source.getConnection();
         PreparedStatement stmt = conn.prepareStatement(
             "SELECT COUNT(*) FROM orders");
         ResultSet rs = stmt.executeQuery()) {

        if (someValidationFails()) {
            throw new IllegalArgumentException("invalid");
        }

        if (!rs.next()) {
            throw new SQLException("Unexpected empty result");
        }
        return rs.getLong(1);
    }
}
~~~

**Important warning:** the code above shows direct JDBC **outside a Spring-managed transaction**. If the app needs to participate in an active transaction, use `JdbcTemplate`, repositories, or `DataSourceUtils.getConnection/releaseConnection` per Spring's contract. Never mix raw `getConnection()` with transaction-bound connections without understanding Spring synchronization, as it can open a second connection or break transaction boundaries.

### `JdbcTemplate` Reduces Boilerplate Leak Risks

~~~java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

@Repository
class OrderCountRepository {
    private final JdbcTemplate jdbc;

    OrderCountRepository(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    long countByTenant(String tenantId) {
        Long count = jdbc.queryForObject("""
            SELECT COUNT(*)
            FROM orders
            WHERE tenant_id = ?
            """, Long.class, tenantId);

        return count == null ? 0L : count;
    }
}
~~~

`JdbcTemplate` manages borrowing and releasing connections, statements, and result sets according to the transaction context. It cannot protect you if you intentionally leak resources out of callbacks or hold transactions open too long in services.

## 6. JDBC `ResultSet`/Streams Are Valid Only Within Owner Scope

Another common defect is returning a `ResultSet` or lazily backed resource past the connection's lifetime:

~~~java
// Bad idea: returns ResultSet while try-with-resources closes connection.
public ResultSet rows() throws SQLException {
    try (Connection c = dataSource.getConnection();
         Statement s = c.createStatement()) {
        return s.executeQuery("SELECT * FROM orders");
    }
}
~~~

When the caller reads it, the `ResultSet` is already closed—or the author "fixes" it by removing `close()` and creating a leak.

### Solution: Map Results Inside the Callback

~~~java
List<OrderSummary> findAll() {
    return jdbc.query(
        "SELECT id, total FROM orders",
        (rs, rowNum) -> new OrderSummary(
            rs.getObject("id", java.util.UUID.class),
            rs.getBigDecimal("total")));
}
~~~

For large streams, explicitly design transaction, pagination, and stream lifetimes. For Spring Data JPA queries returning `Stream<T>`, resource-backed streams must **be closed** and normally consumed within an active transaction:

~~~java
@Transactional(readOnly = true)
public long countHighValueOrders() {
    try (Stream<OrderProjection> rows =
            orderRepository.streamAll()) {

        return rows.filter(
                order -> order.total()
                    .compareTo(new BigDecimal("1000")) > 0)
            .count();
    }
}
~~~

`streamAll()` and `OrderProjection` are application repository/DTO types. A read-only transaction does not automatically close streams across all APIs; `try (Stream...)` makes closure explicit.

### Error Paths to Test for Streams

- Query returns 10,000 rows; the mapping callback throws at row 37.
- Caller uses `findFirst`/`limit` and exits early.
- Client aborts a download while a JDBC stream is exporting a file.
- A JPA lazy association throws an exception.
- Afterward, verify the pool returns to baseline and normal queries still run.

**Do not** check only the exception message and assume the underlying resource was released.

## 7. HTTP Clients: Response Bodies Are Separate Resources from JDBC

HTTP calls typically use pooled TCP/TLS connections and streaming response bodies. Even after reading the status code, an unconsumed/unclosed body can pin the connection—especially on large error responses or incomplete server payloads.

| Client / API | Error-Prone Area | Required Cleanup |
| --- | --- | --- |
| JDK `HttpClient.send(..., BodyHandlers.ofInputStream())` | Caller holds response `InputStream` | Close body stream even if parsing throws |
| Apache HttpClient 5 classic | `CloseableHttpResponse` | Close response / consume entity per API |
| OkHttp | `Response`, `ResponseBody` | `try (Response r = ...)`, close body |
| Spring `RestClient` `retrieve().body(Type)` | Converter reads body via framework | Let framework manage it; do not escape streams |
| Spring `RestClient` `exchange(...)` | Custom response extraction | Consume/close properly inside callback per contract |
| Spring `WebClient` `retrieve`/`exchangeToMono` | Body is a reactive stream | Consume/cancel/release response & `DataBuffer`s |
| Low-level Reactor Netty | `ByteBuf`/connection | Release pooled buffers and return connections via reactive lifecycle |
| HTTP download passthrough | Streaming into servlet response | Close underlying remote body after transfer |

### JDK `HttpClient`: Close Stream Even When JSON Parsing Throws

~~~java
import java.io.InputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

final class PartnerHttpReader {
    private final HttpClient client;

    PartnerHttpReader(HttpClient client) {
        this.client = client;
    }

    String fetch(URI uri) throws Exception {
        var request = HttpRequest.newBuilder(uri)
            .GET()
            .build();

        HttpResponse<InputStream> response =
            client.send(
                request,
                HttpResponse.BodyHandlers.ofInputStream());

        try (InputStream body = response.body()) {
            if (response.statusCode() >= 400) {
                // Close body after reading bounded error details if needed.
                throw new PartnerUnavailableException(
                    "HTTP " + response.statusCode());
            }

            // Parser may throw; try-with-resources closes the stream.
            return parseResponse(body);
        }
    }
}
~~~

`parseResponse` and `PartnerUnavailableException` are application components. Never read megabytes of raw error bodies into logs; cap error bodies and redact secrets. With other JDK body handlers, close responsibilities may vary; test against the exact API used.

### OkHttp: Close Response Across Every Path

~~~java
import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.Response;

String call(OkHttpClient client, String url)
        throws IOException {

    Request request = new Request.Builder()
        .url(url)
        .build();

    try (Response response = client.newCall(request).execute()) {
        if (!response.isSuccessful()) {
            throw new IOException(
                "Partner HTTP " + response.code());
        }
        if (response.body() == null) {
            throw new IOException("Missing body");
        }
        return response.body().string();
    }
}
~~~

`Response.close()` returns resources to the HTTP client pool per OkHttp's contract. **Never close a shared `OkHttpClient` after each request**; if a test creates its own client, manage its dispatcher/connectionPool lifecycle per your OkHttp version.

## 8. `RestClient`, `WebClient`, Cancellation, and `DataBuffer` Leaks

With Spring `RestClient` and standard converters:

~~~java
record PartnerResult(String status) {}

PartnerResult fetch(RestClient restClient, String id) {
    return restClient.get()
        .uri("/partners/{id}", id)
        .retrieve()
        .body(PartnerResult.class);
}
~~~

The framework performs HTTP response extraction; callers do not touch raw streams. However, custom extractors/streaming callbacks must honor close/consume contracts. Avoid escaping `ClientHttpResponse.getBody()` out of a callback to read after the framework closes the response.

### Use Higher-Level `WebClient` APIs When Possible

~~~java
Mono<PartnerResult> fetchReactive(
        WebClient webClient, String id) {

    return webClient.get()
        .uri("/partners/{id}", id)
        .retrieve()
        .bodyToMono(PartnerResult.class)
        .timeout(Duration.ofSeconds(2));
}
~~~

Never call `block()` on an event-loop thread. Timeouts and cancellations flow through reactive operators, though **custom low-level buffer handling** still requires explicit release.

### Mind `DataBuffer` When Handling Manually

~~~java
import org.springframework.core.io.buffer.DataBuffer;
import org.springframework.core.io.buffer.DataBufferUtils;
import reactor.core.publisher.Flux;

// Illustrative only when actually manipulating DataBuffers directly:
// if a buffer is discarded unconsumed, release per allocator/framework contract.
Flux<DataBuffer> raw = webClient.get()
    .uri("/large-download")
    .retrieve()
    .bodyToFlux(DataBuffer.class)
    .doOnDiscard(
        DataBuffer.class, DataBufferUtils::release);
~~~

This is **not** a universal formula for all buffer cleanup. When streaming buffers into a file writer or response, consumers must use lifecycle-aware APIs like `DataBufferUtils.write(...)` and release buffers per contract. Spring/Reactor Netty handles release internally for higher-level APIs; **double releasing** is also dangerous. Test low-level buffer code with leak detection or allocator metrics rather than calling `DataBufferUtils.release` blindly on framework-managed buffers.

### HTTP Timeouts and Connection Reuse

Verify:

- Connections after timeouts are closed/evicted or eligible for reuse per client/transport semantics; broken sockets are never reused.
- Pool leased/active counts drop back to baseline after operations end.
- Retries are bounded with an overall deadline; parallel HTTP connections cannot grow unboundedly.
- A valid request still succeeds after multiple timeouts.
- When a streaming response is cancelled, the body/response actually releases.
- Slow network calls are not held inside long DB transactions unnecessarily.

## 9. HikariCP Metrics: What They Measure and How to Interpret Them

With Spring Boot/HikariCP, `HikariDataSource` exposes `HikariPoolMXBean`:

~~~java
import com.zaxxer.hikari.HikariDataSource;
import com.zaxxer.hikari.HikariPoolMXBean;

HikariPoolMXBean bean = hikari.getHikariPoolMXBean();

int active = bean.getActiveConnections();
int idle = bean.getIdleConnections();
int total = bean.getTotalConnections();
int waiting = bean.getThreadsAwaitingConnection();
~~~

| Metric | Meaning | Pitfall |
| --- | --- | --- |
| Active | Connections currently borrowed by the application | Not every active connection is a leak |
| Idle | Connections sitting in the pool ready to borrow | Idle != leaked |
| Total | Physical connections managed by the pool | Hikari scales between `minIdle` and `max` |
| Threads awaiting | Threads waiting to borrow a connection | Can result from legitimate load |
| Borrow/usage duration | How long a connection stays borrowed | Long durations may come from locks/queries/network |
| Timeout count | Connection acquisition timeouts | May reflect pool size/load, not necessarily a leak |

**Hikari `leakDetectionThreshold`** warns when a **connection stays borrowed past a threshold**—it is not a mathematical leak proof:

~~~yaml
# Configure only for diagnostics in test/debug.
spring:
  datasource:
    hikari:
      maximum-pool-size: 4
      minimum-idle: 1
      connection-timeout: 1500
      leak-detection-threshold: 5000
~~~

A 5000 ms threshold must exceed valid test operations; HikariCP enforces a minimum threshold by version (typically 2 seconds). A slow query can trigger a warning and still return the connection cleanly; **do not** treat a log warning as proof of a permanent leak. Conversely, zero warnings do not prove leak-freedom if tests finish faster than the threshold or hit another pool.

### Never Poll Pool MXBeans Inside an Active Test Transaction

If a `@Transactional` test method holds a connection open to assert DB rows, `active` stays above baseline even when the application cleaned up completely. To measure the pool after a request/worker, run tests **without an outer test transaction**, commit seeded fixtures beforehand, wait for the operation to settle, and then measure.

## 10. Baseline: Measuring Before/After Without Flakiness

A naive assertion:

~~~java
assertThat(hikari.getHikariPoolMXBean()
    .getActiveConnections()).isZero();
~~~

Can fail if Actuator health checks, Flyway, schedulers, listeners, or concurrent tests touch the pool. Control concurrency and establish a baseline.

**Recommended procedure:**

1. Run the test class against an isolated DB/pool and Spring context (or disable schedulers and parallel runs).
2. Warm up the pool with queries/HTTP requests so lazy connection creation doesn't skew measurements.
3. Wait for prior activity to settle; snapshot active/idle/total/waiting and HTTP leased metrics.
4. Trigger a **failure proven to traverse the acquisition path**.
5. Wait for the request/async task to finish and the pool to settle within a bounded deadline.
6. Compare active returning to baseline with waiting = 0; verify no connections remain borrowed by the fixture.
7. Repeat N times; verify zero upward trend and confirm a subsequent healthy request succeeds.
8. On failure, log snapshots, pool name, job/request ID, thread states, DB sessions, and client errors without secrets.

### Do Not Require Total Connections to Drop to Zero

Hikari keeps idle connections up to `minimumIdle`/lifecycle rules, so `total > 0` after a test is normal. A healthy quiescent pool typically shows `idle > 0` and `active = 0`. `getThreadsAwaitingConnection() == 0` once requests finish provides supporting evidence.

### Multiple Pools

Applications may have writer/reader DataSources, Flyway-only pools, both JDBC and R2DBC factories, and separate HTTP pools. Measure the exact pool traversed by the faulted code path; never declare the whole app leak-free from inspecting only the writer Hikari pool.

## 11. PostgreSQL `pg_stat_activity`: Corroborating Evidence, Not Absolute

Suggested query, executed over a **separate observer connection**:

~~~sql
SELECT application_name,
       state,
       wait_event_type,
       COUNT(*) AS sessions
FROM pg_stat_activity
WHERE datname = current_database()
  AND backend_type = 'client backend'
GROUP BY application_name, state, wait_event_type
ORDER BY application_name, state, wait_event_type;
~~~

Set `ApplicationName` or client name in JDBC URL/properties to filter the test application. User permissions on stats views may be restricted; session counts can include the **observer** running this query, idle pool connections, and background maintenance. Never assert `all active == 0` while your own observer is running an active query.

### States Worth Watching

- `active`: backend currently executing a query; not automatically a leak.
- `idle`: open client connection with no active transaction; usually matches Hikari idle.
- `idle in transaction`: open transaction not executing a query, potentially holding locks and blocking vacuum; investigate.
- `idle in transaction (aborted)`: failed transaction not yet rolled back/closed; usually alarming.
- `wait_event_type = 'Lock'`: query blocked on a lock; explains long-held active connections.
- `application_name`: distinguishes app connections from test observers or other services.

**A JDBC connection leak and PostgreSQL session count are not strictly 1:1** behind PgBouncer/proxies, pool resizing, or disconnects. Combine Hikari MXBeans, request tracing, and server views.

## 12. Failure Modes to Cover Before Writing Tests

| Intentional Fault | Origin | Resource at Risk of Leaking |
| --- | --- | --- |
| JDBC SQL grammar/constraint error | PostgreSQL | Transaction/connection after exception |
| JDBC mapper throws mid-ResultSet | Application callback | `ResultSet`/`Statement`/connection |
| PostgreSQL lock wait / statement timeout | PostgreSQL | Borrowed connection/transaction |
| PostgreSQL connection drop mid-request | Network/container | Stale physical connection, retries |
| Partner returns `503` | HTTP server | HTTP response body / pooled socket |
| Partner returns invalid JSON | Parser | Unclosed HTTP stream/body |
| Partner sends very slow response | HTTP delay | HTTP connection + DB tx if held together |
| Partner disconnects mid-stream | Transport | HTTP connection / buffer cleanup |
| User cancels HTTP request | Servlet/reactive cancellation | Stream/executor/DB connection |
| HTTP timeout during retries | HTTP client/retry | Multiple connections exceeding budget |
| Thread interrupted | Executor | Unfinished JDBC transaction / HTTP call |
| Kafka consumer throws | Messaging | Consumer thread/transaction/resource |
| Object store download fails | S3/MinIO stream | Remote response body |
| File parser throws | I/O/parsing | `InputStream` / temporary file |
| DB commit fails after remote call | Cross-resource | Remote side effect + local cleanup |
| Test teardown stops context mid-task | Spring lifecycle | Still-borrowed connection / queued task |

Every injected fault needs **positive evidence** that it actually fired. For example, a WireMock 503 stub tests nothing if a circuit breaker short-circuited before reaching the server; verify the server received the request, or test the corresponding fallback branch explicitly.

## 13. Preparing a Spring Boot Integration Test with PostgreSQL and WireMock

Example uses Java 17+, Spring Boot 3.1+, JUnit 5, PostgreSQL Testcontainers, WireMock 3, and Awaitility. The sample app exposes:

- `POST /api/partner-checks/{accountId}`: reads account from PostgreSQL then calls partner HTTP API.
- `app.partner.base-url`: partner endpoint; integration test binds WireMock's dynamic port.
- `JdbcTemplate`/JPA repository backed by HikariCP.
- `@RestControllerAdvice` mapping remote errors to `503` and DB errors per API contract.
- Schedulers/background consumers disabled or isolated to avoid polluting pool baselines.

**This setup is a skeleton to integrate into a real application**, not a claim that these endpoints/beans already exist. All required helpers are noted explicitly.

~~~java
import static com.github.tomakehurst.wiremock.client.WireMock.*;
import static com.github.tomakehurst.wiremock.core.WireMockConfiguration.options;

import com.github.tomakehurst.wiremock.WireMockServer;
import com.zaxxer.hikari.HikariDataSource;

import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.context.TestPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@Testcontainers
@TestPropertySource(properties = {
    "spring.datasource.hikari.maximum-pool-size=3",
    "spring.datasource.hikari.minimum-idle=1",
    "spring.datasource.hikari.connection-timeout=1200",
    "spring.datasource.hikari.leak-detection-threshold=5000",
    "app.jobs.scheduler.enabled=false"
})
class ConnectionCleanupIT {

    @Container
    @ServiceConnection
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    static final WireMockServer partner =
        new WireMockServer(options().dynamicPort());

    static {
        partner.start();
    }

    @DynamicPropertySource
    static void partnerEndpoint(
            DynamicPropertyRegistry registry) {
        registry.add("app.partner.base-url",
            partner::baseUrl);
    }

    @LocalServerPort int port;
    @Autowired JdbcTemplate jdbc;
    @Autowired HikariDataSource hikari;

    @BeforeEach
    void resetPartner() {
        partner.resetAll();
    }

    // Tests and helpers in the following sections.
}
~~~

### WireMock and Spring Context Lifecycle

If a static WireMock server stops in `@AfterAll` while Spring's `ApplicationContext` cache keeps a client pointing to the old base URL for another class, later tests fail. In real codebases, adopt one of these strategies:

1. Spring WireMock integration bound to the test context lifecycle, resetting per method.
2. Per-class context closing the context and WireMock in **strict ownership order** after all requests/workers settle.
3. A test-owned `WireMockServer` per class never stopped while any live bean/context still references it.

Never call `resetAll()` on a shared WireMock during parallel runs. Never stop the server mid-stream unless intentionally testing disconnects.

### Why `RANDOM_PORT`?

`RANDOM_PORT` boots a real HTTP server on a dynamic port: requests execute on server threads with independent transactions. Using `MockMvc` on a `@Transactional` test thread can merge work into the test-managed transaction and create false positives for cleanup/commits. `MockMvc` remains useful for fast servlet/controller tests when thread/transaction boundaries are understood.

### Test Dependencies

Requires Spring Boot Starter Test, Spring JDBC/JPA + Hikari, PostgreSQL driver, Testcontainers JUnit 5/PostgreSQL, WireMock, AssertJ, Awaitility, and a Docker/container runtime. `@ServiceConnection` requires Spring Boot 3.1+; match properties/images/SDKs to your version. Run all migrations against PostgreSQL; never substitute H2 when verifying real locks, transactions, or pooling.

## 14. Designing the Fail-Path Endpoint for Meaningful Measurements

The service uses a **short** transaction to load data, then performs the HTTP call outside the transaction:

~~~java
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;
import org.springframework.stereotype.Service;
import org.springframework.web.client.RestClient;

record AccountSnapshot(UUID id, String partnerRef) {}
record PartnerCheckResult(String status) {}

@Repository
class AccountSnapshotRepository {
    private final JdbcTemplate jdbc;

    AccountSnapshotRepository(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    AccountSnapshot load(UUID id) {
        return jdbc.queryForObject("""
            SELECT id, partner_ref
            FROM accounts
            WHERE id = ?
            """,
            (rs, row) -> new AccountSnapshot(
                rs.getObject("id", UUID.class),
                rs.getString("partner_ref")),
            id);
    }
}

@Service
class PartnerCheckService {
    private final AccountSnapshotRepository accounts;
    private final RestClient restClient;

    PartnerCheckService(
            AccountSnapshotRepository accounts,
            RestClient restClient) {
        this.accounts = accounts;
        this.restClient = restClient;
    }

    PartnerCheckResult check(UUID id) {
        AccountSnapshot account = accounts.load(id);

        // Do not hold a JDBC transaction across slow HTTP.
        return restClient.get()
            .uri("/v1/partner-checks/{ref}",
                account.partnerRef())
            .retrieve()
            .body(PartnerCheckResult.class);
    }
}
~~~

Configure the `RestClient` bean with `baseUrl` from `app.partner.base-url` and finite connect/read timeouts. The repository assumes a migrated `accounts(id UUID, partner_ref TEXT)` table; provide matching schema/fixtures in your module.

**Careful:** `load` is not annotated `@Transactional`, yet `JdbcTemplate` still borrows and releases a connection for its single query per DataSource/transaction context. For snapshot reads spanning multiple queries needing consistency, wrap them in a short read-only transaction on a separate bean; never pass lazy JPA entities outside the transaction.

Sample controller and advice:

~~~java
import java.util.UUID;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.client.RestClientException;

@RestController
@RequestMapping("/api/partner-checks")
class PartnerCheckController {
    private final PartnerCheckService service;

    PartnerCheckController(PartnerCheckService service) {
        this.service = service;
    }

    @PostMapping("/{accountId}")
    PartnerCheckResult check(
            @PathVariable UUID accountId) {
        return service.check(accountId);
    }
}

@RestControllerAdvice
class PartnerErrorHandler {
    @ExceptionHandler(RestClientException.class)
    @ResponseStatus(HttpStatus.SERVICE_UNAVAILABLE)
    ErrorResponse upstream(RestClientException ex) {
        return new ErrorResponse(
            "PARTNER_TEMPORARILY_UNAVAILABLE");
    }
}

record ErrorResponse(String code) {}
~~~

This is an **illustrative contract**; production must distinguish 4xx business errors from 5xx/timeouts and avoid leaking raw upstream bodies/credentials. If a circuit breaker is active, verify requests actually hit WireMock when measuring network resource cleanup.

## 15. Helper to Await Pool Settling

Use this helper only inside an isolated integration class with no uncontrolled background activity:

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

import com.zaxxer.hikari.HikariDataSource;
import java.time.Duration;

static void awaitPoolSettled(
        HikariDataSource hikari,
        int baselineActive) {

    await().atMost(Duration.ofSeconds(10))
        .pollInterval(Duration.ofMillis(100))
        .untilAsserted(() -> {
            var p = hikari.getHikariPoolMXBean();
            assertThat(p.getActiveConnections())
                .isEqualTo(baselineActive);
            assertThat(p.getThreadsAwaitingConnection())
                .isZero();
        });
}
~~~

**Condition:** measure baseline **after warm-up and when no requests/jobs are running**. If health checks or metric scrapers borrow connections, strict equality can flake; in such contexts use a test-owned pool/namespace or measure quiescent windows with app-level borrow tracking rather than loosening thresholds arbitrarily.

### Diagnostic Snapshots

~~~java
record PoolSnapshot(
    int active, int idle, int total, int pending
) {}

static PoolSnapshot snapshot(HikariDataSource hikari) {
    var p = hikari.getHikariPoolMXBean();
    return new PoolSnapshot(
        p.getActiveConnections(),
        p.getIdleConnections(),
        p.getTotalConnections(),
        p.getThreadsAwaitingConnection());
}
~~~

Capture snapshots before and after tests for failure diagnostics. `total` and `idle` can shift after load/handover without indicating a leak; the key signal is borrowed connections returning to normal and pending requests clearing.

### Pre-Baseline Warm-Up

~~~java
jdbc.queryForObject("SELECT 1", Integer.class);

await().atMost(Duration.ofSeconds(5))
    .untilAsserted(() -> assertThat(
        hikari.getHikariPoolMXBean().getActiveConnections())
        .isZero());

PoolSnapshot before = snapshot(hikari);
~~~

If the test also uses a REST server/partner, warm up the endpoint first and wait for background traces/requests to settle. Never annotate the test method `@Transactional`, which holds a JDBC connection open across assertions.

## 16. Test 1 — SQL Exception Does Not Hold JDBC Connection

Real JDBC error test on PostgreSQL:

~~~java
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import org.springframework.dao.DataAccessException;

@Test
void sqlFailureReleasesConnectionAndNextQueryWorks() {
    jdbc.queryForObject("SELECT 1", Integer.class);
    int baseline = snapshot(hikari).active();

    // PostgreSQL division-by-zero.
    assertThatThrownBy(() ->
        jdbc.queryForObject("SELECT 1 / 0", Integer.class))
        .isInstanceOf(DataAccessException.class);

    awaitPoolSettled(hikari, baseline);

    // Prove the pool/connection remains usable after failure.
    Integer ok = jdbc.queryForObject(
        "SELECT 42", Integer.class);

    assertThat(ok).isEqualTo(42);
    awaitPoolSettled(hikari, baseline);
}
~~~

This exercises `JdbcTemplate`, HikariCP, and real PostgreSQL, verifying exception translation and resource release in the Spring stack. It **does not** prove another manual JDBC path is leak-free—test that path separately.

### Negative Control: Prove the Measurement Is Sensitive

In an isolated test pool **with zero background activity**, intentionally borrow a connection in `try-with-resources`, verify active rises, then close it:

~~~java
@Test
void poolProbeObservesBorrowAndRelease() throws Exception {
    jdbc.queryForObject("SELECT 1", Integer.class);
    int baseline = snapshot(hikari).active();

    try (var borrowed = hikari.getConnection()) {
        assertThat(snapshot(hikari).active())
            .isGreaterThan(baseline);
        assertThat(borrowed.isClosed()).isFalse();
    }

    awaitPoolSettled(hikari, baseline);
}
~~~

If a positive test passes even while a connection is held, the negative control reveals that you measured the wrong pool or sensor. **Never create a real leak** outside `try/finally` on a shared pool; to test leak detection mechanisms deeper, use a dedicated pool/container and close it in teardown.

### Why Can Active Pool Baseline Be 0?

When `JdbcTemplate` queries finish outside an active transaction, Spring releases the connection, so an isolated pool's active count drops to 0. Do not hardcode 0 across all environments; measure baseline and control background tasks.

## 17. Test 2 — Every 503 Error Returns Its Connection

Use WireMock to emit upstream `503` and test real HTTP requests via `RANDOM_PORT`:

~~~java
import static com.github.tomakehurst.wiremock.client.WireMock.*;
import static org.assertj.core.api.Assertions.*;
import static org.awaitility.Awaitility.await;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.UUID;

@Test
void upstream503DoesNotExhaustJdbcPool() throws Exception {
    UUID id = seedAccountCommitted("tenant-a", "ref-9");

    partner.stubFor(get(urlEqualTo(
        "/v1/partner-checks/ref-9"))
        .willReturn(aResponse()
            .withStatus(503)
            .withHeader("Content-Type", "application/json")
            .withBody("{\"error\":\"TEMPORARY\"}")));

    int baseline = snapshot(hikari).active();

    try (HttpClientAdapter client = new HttpClientAdapter()) {
        for (int n = 0; n < 15; n++) {
            int httpStatus = client.postStatus(URI.create(
                "http://localhost:" + port
                + "/api/partner-checks/" + id));

            assertThat(httpStatus).isEqualTo(503);
            awaitPoolSettled(hikari, baseline);
        }
    }

    partner.verify(15, getRequestedFor(
        urlEqualTo("/v1/partner-checks/ref-9")));

    jdbc.queryForObject("SELECT 1", Integer.class);
    awaitPoolSettled(hikari, baseline);
}
~~~

**In this example:** `seedAccountCommitted` and `HttpClientAdapter` are test harness helpers, not Spring classes. `HttpClientAdapter.postStatus` must genuinely send an HTTP POST to `RANDOM_PORT`, consume/close the response body, enforce a timeout, and `close()` only when the client is test-owned; one simple implementation uses JDK `HttpClient` with `BodyHandlers.discarding()`, suitable here because only status is checked. If your Java/HTTP client version lacks `close()`, manage resources according to that client's API.

### Assert Beyond the WireMock Request Count

- Verifying 15 requests confirms no circuit breaker unexpectedly short-circuited the path.
- Checking the JDBC pool verifies only DB connections; to confirm HTTP connections don't leak, add **HTTP client leased metrics** or run a small bounded HTTP pool test checking liveness/draining.
- If the API retries, WireMock's count will exceed 15; follow the real retry contract rather than forcing 15 when retries are configured.
- On remote 503, verify error response mapping and confirm no erroneous business transactions/rows committed.

### Malformed JSON Variant

Stub `200 OK` with an unparseable `PartnerCheckResult` body such as `{"status": ` (truncated). The client converter throws; assert the normalized API error, JDBC active returning to baseline, and a subsequent healthy request succeeding. Parse errors exercise a **critical cleanup path** distinct from clean 503 responses.

## 18. Test 3 — Response Parser Throws, HTTP Pool Still Releases

Hikari metrics **do not measure HTTP pools**. With Apache HttpClient 5 classic, create a small test-only client backed by `PoolingHttpClientConnectionManager` and inspect leased connections:

~~~java
import static org.assertj.core.api.Assertions.*;

import java.io.IOException;

import org.apache.hc.client5.http.classic.methods.HttpGet;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;

@Test
void handlerExceptionStillReleasesHttpConnections()
        throws Exception {

    var manager =
        PoolingHttpClientConnectionManagerBuilder.create()
            .setMaxConnTotal(2)
            .setMaxConnPerRoute(2)
            .build();

    try (var client = HttpClients.custom()
            .setConnectionManager(manager)
            .build()) {

        partner.stubFor(get(urlEqualTo("/malformed"))
            .willReturn(ok("not-valid-json")));

        for (int n = 0; n < 12; n++) {
            HttpGet get =
                new HttpGet(partner.baseUrl() + "/malformed");

            assertThatThrownBy(() ->
                client.execute(get, response -> {
                    // Fail inside the response handler callback.
                    throw new IOException("Injected parse failure");
                }))
                .isInstanceOf(IOException.class);
        }

        await().atMost(Duration.ofSeconds(5))
            .untilAsserted(() ->
                assertThat(
                    manager.getTotalStats().getLeased())
                    .isZero());
    }
}
~~~

**Nature of the test:** Apache's response-handler execution pattern ensures the response is closed even when the handler throws. This verifies **the HTTP client code path used in the test**, not that a different `RestClient`/`WebClient` in your app uses the same connection manager. To test the real app, inject the app's actual pooled client/manager into its HTTP adapter, induce a parse failure through the service, and check `manager.getTotalStats()` afterward.

### `max=2` Exposes Leaks Rapidly

If each failure leaks a leased connection, the 3rd attempt blocks or times out; you don't need thousands of iterations to spot the bug. However, **never** shrink the pool so small that normal concurrent requests collide; disable parallel tests or isolate the client.

## 19. Test 4 — Mid-Response Aborts, Cancellations, and Timeouts

An incomplete response tests a different boundary from 503: the client receives HTTP headers, begins reading bytes, and then the server stops sending or drops the socket.

### Fault Design

1. WireMock or an HTTP test server supporting chunked/streaming responses and faults after N bytes.
2. The application opens the response and begins reading/parsing.
3. The server closes the socket or stalls long enough to exceed the read timeout.
4. The application exits via its error path and releases the response stream/socket per client semantics.
5. Another HTTP request succeeds on the same client/pool.
6. HTTP leased connections return to baseline; no threads stay blocked indefinitely.

In WireMock, depending on version, a connection reset fault looks like:

~~~java
import static com.github.tomakehurst.wiremock.client.WireMock.*;

partner.stubFor(get(urlEqualTo("/unstable-stream"))
    .willReturn(aResponse()
        .withFault(
            com.github.tomakehurst.wiremock.http.Fault.CONNECTION_RESET_BY_PEER)));
~~~

WireMock connection resets test transport errors, though they **do not always** simulate "sent 3 chunks then reset"; for true mid-body failures, use a streaming fake server or Toxiproxy with precise cut control.

### Timeout Tests Need Bounded Deadlines

- Connect timeout, response/read timeout, and overall business deadline are distinct.
- A server accepting a request without sending a body can hold the connection until timeout; wait for both the operation **and workers/futures** to finish.
- `Future.cancel(true)`/reactive cancellation does not guarantee the remote provider stopped; never use cancellation alone as proof sockets/resources were released.
- Client pools may evict broken sockets rather than reusing them; verify liveness and metrics instead of asserting the exact same TCP connection ID is reused.
- When a service queries the DB and then calls HTTP **inside one transaction**, monitoring active JDBC connections during the HTTP delay exposes long-held connection bugs even if they eventually release.

## 20. Test 5 — JDBC Transaction Rollback After Runtime Failure

Illustrative transactional method:

~~~java
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class FailingInvoiceWriter {
    private final JdbcTemplate jdbc;

    FailingInvoiceWriter(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void insertThenThrow(UUID id) {
        jdbc.update("""
            INSERT INTO invoices(id, state)
            VALUES (?, 'PENDING')
            """, id);

        throw new IllegalStateException(
            "Injected business failure");
    }
}
~~~

Integration test:

~~~java
@Test
void transactionalFailureRollsBackAndReleasesPool() {
    UUID id = UUID.randomUUID();
    int baseline = snapshot(hikari).active();

    assertThatThrownBy(() ->
        failingInvoiceWriter.insertThenThrow(id))
        .isInstanceOf(IllegalStateException.class);

    Integer count = jdbc.queryForObject("""
        SELECT COUNT(*) FROM invoices WHERE id = ?
        """, Integer.class, id);

    assertThat(count).isZero();
    awaitPoolSettled(hikari, baseline);
}
~~~

**Mandatory preconditions:** invoke `FailingInvoiceWriter` through the Spring-managed proxy, ensure PostgreSQL migrations created `invoices`, and do not wrap the test in an outer `@Transactional` masking service behavior. Because a runtime exception escapes the interceptor, Spring `@Transactional` rolls back by default. If the service catches/swallows exceptions or throws unconfigured checked exceptions, behavior differs; test the real contract.

### Transaction Rollback != External Cleanup

If the method also called HTTP or wrote to object storage before throwing, JDBC rollback **does not** undo non-database side effects. While this lesson focuses on connection cleanup, integration tests must still detect orphaned/partial successes and verify compensation or outbox mechanisms.

## 21. Test 6 — Data Mapper Throws Mid-Iteration

`JdbcTemplate.query` example:

~~~java
@Test
void mapperFailureDoesNotLeakConnection() {
    int baseline = snapshot(hikari).active();

    assertThatThrownBy(() ->
        jdbc.query("""
            SELECT generate_series(1, 100) AS n
            """,
            (rs, rowNum) -> {
                int number = rs.getInt("n");
                if (number == 37) {
                    throw new IllegalArgumentException(
                        "Injected mapping error");
                }
                return number;
            }))
        .isInstanceOf(IllegalArgumentException.class);

    awaitPoolSettled(hikari, baseline);
    assertThat(jdbc.queryForObject(
        "SELECT 1", Integer.class)).isEqualTo(1);
}
~~~

Objective: fail **after the `ResultSet` genuinely holds multiple rows**, not merely before connection acquisition. Spring `JdbcTemplate` must clean up statements, result sets, and connections when the callback throws. Test raw manual JDBC paths separately if the application opens any directly.

### JPA Stream Variant

If a repository returns a `Stream`, throwing during iteration inside `try-with-resources` must release the connection when the transaction finishes. Write dedicated tests for `Stream<T>`, `findFirst`/`limit`, partially consumed streams, and early exceptions. `@Transactional(readOnly=true)` does not replace `Stream.close()`.

## 22. Test 7 — Intentional Pool Exhaustion Is Not a Leak

To avoid misdiagnosis, tests must distinguish **legitimate holds** from **leaks**. Create a test-owned pool with max=2, hold two connections across two tasks via barriers, and let a third task time out on acquisition per config.

~~~java
try (var c1 = hikari.getConnection();
     var c2 = hikari.getConnection()) {

    assertThat(snapshot(hikari).active())
        .isGreaterThanOrEqualTo(2);

    // Another attempt may time out due to exhausted pool;
    // this is expected behavior while both connections
    // are held intentionally by their owners.
}

awaitPoolSettled(hikari, baseline);
~~~

**Adjust if `maximumPoolSize=3`** as in section 13's skeleton; for a `max=2` test, use an isolated context with zero background borrowers. Borrowing pooled connections inside `try-with-resources` and releasing them after verifies probe sensitivity without creating a lasting leak.

### Pool Exhausted by Lock Waits

One transaction holds a row lock while another waits; active connections climb while waiting. Using real PostgreSQL Testcontainers, two independent connections/transactions, and a `CountDownLatch` to hold the lock, release in `finally`. Verify afterward that both transactions finish and the pool returns to baseline. Never use fixed `Thread.sleep` to "wait for locks".

## 23. Test 8 — Mid-Flight Connection Reset and Failed Transaction

An advanced fault injection: cut network connectivity to PostgreSQL mid-transaction. Use Toxiproxy Testcontainers, a TCP proxy, or an isolated network fault instead of stopping a PostgreSQL container shared across the suite.

### Controlled Procedure

1. Start PostgreSQL Testcontainers and a proxy in front of the `DataSource`.
2. Verify PostgreSQL/Hikari are ready and record baseline.
3. Begin a service operation executing a query or commit.
4. Use a test barrier to confirm the query started, then inject TCP reset/blackhole.
5. Verify the operation terminates with the contract exception/timeout without pinning the connection forever.
6. Restore the network and allow Hikari to evict the broken connection and open a replacement if needed.
7. Confirm a new query succeeds and DB transactions hold no half-finished invalid state.
8. Close proxy/container cleanly per lifecycle and report diagnostics if the pool fails to recover.

**Do not** assert `Hikari active==0` the exact instant TCP resets; drivers may wait on timeouts to notice disconnects. Tests need finite network/query timeouts and an overall deadline. When commit outcome is ambiguous (response lost after commit), **reconcile business state by unique operation ID** rather than blindly retrying and creating duplicates.

### Testing `statement_timeout` as a Fast Proxy Alternative

PostgreSQL cancels slow queries via `statement_timeout`. Inside a test-owned transaction:

~~~sql
SET LOCAL statement_timeout = '150ms';
SELECT pg_sleep(1);
~~~

`SET LOCAL` scopes to the current transaction; execute on the **same connection/transaction**. Once canceled, the PostgreSQL transaction enters an aborted state until `ROLLBACK`. Spring's transaction manager/owner must roll back and release the connection so later queries succeed. Leaving an aborted transaction on an unreturned connection creates false positives/contamination.

### Limitation: Do Not Treat Testcontainers as Full Proof of Production Failover

Testcontainers PostgreSQL + proxy tests prove adapter/driver/pool recovery under the injected fault. They do not fully replicate production primary failover, PgBouncer, DNS flips, TLS termination, transaction routing, or connection-draining policies. Add staging tests where HA behavior is required.

## 24. Retries, Circuit Breakers, and Bulkheads Alter How Leaks Manifest

Resilience patterns help handle downstream errors, yet introduce extra resource borrow/hold paths to test.

### Retry

An HTTP request might retry up to three times, so each attempt must enforce timeouts and **close its response body** before the next attempt. Leaving failed bodies unclosed lets one logical request pin three connections.

~~~mermaid
sequenceDiagram
    participant C as API Client
    participant S as Service + Retry
    participant P as HTTP Connection Pool
    participant R as Remote Partner
    C->>S: Reconcile request
    loop Up to 3 attempts
        S->>P: Lease connection
        P->>R: HTTP request
        R-->>S: 503 / timeout
        S->>P: Release/discard response + connection
        Note over S: Backoff does not hold JDBC transaction
    end
    S-->>C: 503 after budget
~~~

Tests should observe:

- Actual attempts reaching the partner (WireMock request journal/metrics).
- Leased HTTP connections after all retries conclude.
- Hikari active returning to baseline if PostgreSQL was queried beforehand.
- An overall deadline covering all attempts + backoff, not only per-attempt read timeouts.
- A request succeeding after the failure burst; breaker reset/open policies work properly.
- Retries restricted to idempotent operations or carrying stable idempotency keys; timeouts on mutating POSTs may represent unknown outcomes.

### Circuit Breaker

When open, new requests fail fast **before borrowing an HTTP connection**. A "partner returns 503" test does not test HTTP cleanup if an open breaker short-circuits calls left over from an earlier test. Reset breakers per test-owned lifecycle or isolate instances, and verify WireMock actually received requests when measuring network cleanup.

### Bulkhead

Semaphore/thread-pool bulkheads bound concurrency. Rejections from a full bulkhead do not indicate leaked DB or HTTP pools. Test separately:

- Rejection **before** resource acquisition → no new resources borrowed.
- Timeout after acquisition → resource must be returned.
- Queued calls can grow briefly yet eventually drain within deadline.
- Cancelled/expired tasks do not keep touching fixtures after the test ends.

### Where Should Timeouts Live?

| Timeout | Protects | Does Not Replace |
| --- | --- | --- |
| Hikari connection acquisition | Wait time to borrow JDBC connection | Query/transaction timeout |
| JDBC query/statement timeout | Query execution time | HTTP read timeout |
| JDBC network/socket timeout | Unresponsive DB network | Business deadline |
| HTTP connect timeout | TCP/TLS handshake | HTTP response read timeout |
| HTTP response/read timeout | Waiting for response/body bytes | Overall retry budget |
| Resilience operation timeout | Total operation duration | Closing custom `InputStream`s |
| End-to-end request deadline | Total caller wait | Post-timeout compensation/reconciliation |

Never simply increase Hikari pool size to make timeout tests pass: that **hides** leaks. Inspect pending/active counts, query locks, and unclosed resources first.

## 25. Async, `@Scheduled`, Kafka, and Worker Threads: Work May Continue After API Errors

An API can return `503` while still having emitted a message or scheduled a retry beforehand. When inspecting pools, distinguish foreground and background work:

~~~mermaid
flowchart TD
    A["API returns 503"] --> B{"Were tasks/consumers submitted?"}
    B -->|Yes| C["Block new submissions for fixture"]
    C --> D["Await/cancel + reconcile in-flight work"]
    D --> E["Verify JDBC/HTTP pools settled"]
    B -->|No| E
    E --> F["Clean up metadata + external side effects"]
~~~

### Spring `@Async`

`@Async` executes on a separate executor thread without joining the JUnit thread's test transaction. If the task holds a connection when the API responds, checking `active==0` immediately can fail even without a leak. Wait for futures/attempts to finish within a bounded deadline before checking the pool.

### `@Scheduled`

Singleton schedulers in the Spring context keep ticking between tests. Run most integration tests with `app.jobs.scheduler.enabled=false` and trigger dispatchers manually, keeping a dedicated test group with live scheduling to verify wiring. Never shut down a shared Spring-managed scheduler in `@AfterEach` if the context is cached, or later tests break.

### Kafka Consumers

Consumer threads may run transactions or touch separate DataSources. In a message-failure test:

- Event is consumed; handler throws.
- JDBC transaction rolls back and returns the connection per transaction manager.
- Broker redelivers per retry budget and DLT policy.
- After consumer stops or retries finish, active pool connections do not grow with redelivery count.
- Inbox deduplication / business side effects remain accurate.
- Test observer groups do not steal partitions from the application's consumer.

### Virtual Threads and Structured Concurrency

With virtual threads, blocking a virtual thread doesn't pin a platform thread forever, yet physical connection pools remain finite. Test **connection lease counts and operation deadlines**, not just thread counts. Cancelling a task does not automatically release sockets or response streams unless code honors lifecycle hooks.

## 26. JDBC Leaks Are Not Only Performance Bugs: Locks and State Contamination

A retained or improperly cleaned connection can carry uncommitted transactions, session variables, temp tables, or locks.

### Connection Returned to Pool with Dirty Session State

Standard Hikari resets basic JDBC attributes like `autoCommit`/`readOnly`/`isolation` when modified through JDBC APIs. However, it does not automatically reset all **session-level SQL state**: `SET search_path`, `SET ROLE`, `SET application_name`, temporary tables, or session advisory locks can persist across connection reuse per PostgreSQL semantics.

Thus "`active` returned to 0" **does not guarantee clean connection state**. Multi-tenant suites must verify one tenant/session never bleeds into another.

Prefer `SET LOCAL` inside transactions instead of permanent session changes for scoped settings:

~~~sql
BEGIN;
SET LOCAL app.tenant_id = 'tenant-a';
SELECT * FROM tenant_documents;
COMMIT;
~~~

`SET LOCAL` scopes to the current transaction in PostgreSQL. In Spring transactions, execute on the same transaction-bound connection with proper permissions. If `SET ROLE` or session-level settings are used, enforce explicit cleanup and run integration tests forcing **reuse of the same pooled connection** under real environment settings.

### Lock Leaks

An `idle in transaction` connection can hold row locks and block other requests. Test:

1. Transaction A updates a row and pauses on a latch at a safe point.
2. Transaction B updates the same row and hits a controlled wait/timeout.
3. Release/roll back A in `finally`.
4. Verify B or a subsequent request succeeds once the lock clears.
5. Verify Hikari returns to baseline and `pg_stat_activity` shows no test-owned `idle in transaction`.

Never use `Thread.sleep` to stage lock races; use `CountDownLatch`/barriers and separate connections/transactions. Never leave Transaction A open when a test fails, or subsequent tests stall.

### Cross-Tenant Session State Leak

A subtle but critical test:

- Request A uses Tenant A with row-level security or a session variable.
- Operation A fails mid-way.
- Request B runs for Tenant B on the same pool.
- Assert B sees no A data and holds Tenant B's exact session context.

Even when active counts don't leak, **failing to reset tenant/security context** poses a far graver security risk than pool exhaustion.

## 27. JUnit Cleanup: Order and Ownership

Teardown in resource-leak tests must avoid two extremes:

- **Too early:** deleting fixtures or stopping servers while requests/workers still hold resources.
- **Too aggressive:** calling `hikari.close()`, `executor.shutdown()`, or `container.stop()` while the Spring context or other tests share them.

Recommended order:

1. Stop new test-owned work submissions (disable scheduler ticks, close test-owned publisher inputs, mark jobs cancelled per contract).
2. Release any test-only latches/proxies blocking threads, even when assertions fail.
3. Await completion of submitted requests/futures/consumers within a bounded deadline.
4. Verify connection pools settle with zero pending/leased connections for the fixture.
5. Clean up external artifacts by operation/test ID and close response streams.
6. Delete PostgreSQL rows, outbox/inbox/audit/fixtures in FK order.
7. Reset WireMock/stubs/fault gates **within test scope**, never resetting shared endpoints used by parallel classes.
8. Close **test-created** clients/pools/executors in `@AfterEach`/`@AfterAll` by owner; Spring context manages Spring beans.
9. Capture diagnostics on teardown failure instead of wiping everything and marking green.

### `@AfterEach` Skeleton

~~~java
import org.junit.jupiter.api.AfterEach;
import java.time.Duration;
import java.util.Set;
import java.util.UUID;

@AfterEach
void cleanup() {
    Set<UUID> ids = Set.copyOf(fixtureIds);

    try {
        fixtureScheduler.preventNewSubmissions(ids);

        for (UUID id : ids) {
            faultGates.releaseIfPresent(id);
        }

        await().atMost(Duration.ofSeconds(10))
            .untilAsserted(() -> {
                assertThat(
                    requestsAndJobsCompleted(ids))
                    .isTrue();

                assertThat(
                    allOwnedHttpResponsesClosed(ids))
                    .isTrue();
            });

        awaitPoolSettled(hikari, expectedActiveBaseline);

        for (UUID id : ids) {
            partnerFixture.cleanup(id);
            dbFixtureCleanup.deleteExactly(id);
        }

    } finally {
        for (UUID id : ids) {
            faultGates.releaseIfPresent(id);
            faultGates.remove(id);
        }
        fixtureIds.clear();
    }
}
~~~

This is **test harness pseudocode**: `fixtureScheduler`, `requestsAndJobsCompleted`, `allOwnedHttpResponsesClosed`, `partnerFixture`, `dbFixtureCleanup`, and baseline tracking must be implemented by your module. None of those helper names are Spring APIs. If `await` times out, still release latches in `finally` and **do not** blindly delete rows while workers might still write; fail the test and capture status, traces, and borrow metrics.

### When Teardown Itself Throws

JUnit can report teardown errors alongside assertion failures; mature harnesses aggregate failures and clean up independent IDs without swallowing the primary error. Never wrap cleanup in `catch (Exception ignored)` just to keep CI green.

## 28. Spring Context Caching and Testcontainers Lifecycle

Specific teardown pitfalls:

| Action | Why It Is Wrong | Right Approach |
| --- | --- | --- |
| Calling `HikariDataSource.close()` in `@AfterEach` | Cached Spring context reuses the closed DataSource | Let Spring bean lifecycle close it with the context |
| Stopping PostgreSQL container after Test A | Context B still points its pool at the dead DB | Align container lifecycle with context/suite |
| Stopping WireMock before HTTP requests finish | Causes unintended socket resets masking root cause | Drain in-flight work, stop by fixture owner |
| `@DirtiesContext` after every method | Slows startup without cleaning external side effects | Use only when context state is genuinely dirtied |
| Closing shared `WebClient` Reactor resources per test | Breaks other requests sharing event loops | Dispose by component/context owner |
| Checking global JVM thread count | Kafka/JVM/Testcontainers threads are unrelated | Measure specific pools, clients, futures, fixtures |
| Calling Hikari `softEvictConnections()` to "fix" leaks | Masks unclosed connections and disrupts active work | Fix ownership/close paths instead |
| Truncating all DB tables | Destroys other tests' state | Delete strictly by test-owned IDs or schema |

### When Is a Separate Context Needed?

If a test deliberately alters bean lifecycles, disposes an HTTP connection manager, or closes a DataSource to verify shutdown behavior, run it in an **isolated context** rather than breaking shared suite beans. `@DirtiesContext(classMode=AFTER_CLASS)` tells Spring TestContext to evict/close the context after the class, but does not stop external jobs or delete external resources.

### Restart/Failover Tests Differ from Normal Cleanup

If a test kills/restarts a PostgreSQL container, never share that container or context with normal tests. Isolate the class and container with explicit readiness/recovery steps; never mistake another test stopping a shared container for application resilience.

## 29. Writing Sensitive Yet Stable Repeated-Failure Tests

Leaks often surface only after repeated failures. With a small pool and an isolated failure path, 20–100 iterations usually suffice without running 100,000 times.

~~~java
@Test
void repeatedFailureDoesNotAccumulateBorrowedConnections() {
    int baseline = snapshot(hikari).active();

    for (int attempt = 0; attempt < 30; attempt++) {
        assertThatThrownBy(() ->
            failingRepository.queryAndThrow())
            .isInstanceOf(ExpectedQueryFailure.class);

        awaitPoolSettled(hikari, baseline);
    }

    // Subsequent valid request must still succeed.
    assertThat(jdbc.queryForObject(
        "SELECT 42", Integer.class))
        .isEqualTo(42);
}
~~~

`failingRepository.queryAndThrow` and `ExpectedQueryFailure` are application test fixtures; make sure the helper actually borrows a connection and throws **after acquisition**, rather than throwing before querying. For raw JDBC paths, expect `DataAccessException`/`SQLException` matching the real contract.

### Thresholds and Conditions to Prevent Flakiness

- Never run in parallel with other tests sharing the same pool when asserting active baselines.
- Put bounded deadlines on every poll instead of `Thread.sleep`.
- Start after warm-up so JIT, classloading, and initial connection creation don't add noise.
- For reactive HTTP, await subscription cancellation/disposal rather than just main-thread completion.
- Use separate performance tests for percentiles/throughput; integration tests focus on **resource correctness**.
- Maintain a negative control intentionally holding a connection to prove detection reacts and then releases cleanly.
- Verify order independence by running the suite repeatedly.
- Cap request volume and target Testcontainers/WireMock so real hosts are never overloaded.

### Can a "Pool = 0" Test Mask a Leak?

Yes. If the error branch never borrowed a connection in the first place, `active` stays 0. Therefore require **positive evidence** that the path acquired the resource: a spy DataSource borrow counter, query log correlation, SQL side effects/locks, HTTP server request journals, or per-request instrumentation. Otherwise the test proves only that the path skipped the pool, not borrow → release.

## 30. Failure Cleanup Test Matrix

| Scenario | Injection | Expected Observation |
| --- | --- | --- |
| JDBC SQL exception | `SELECT 1/0` on PostgreSQL | Proper exception, active returns to baseline, next query OK |
| JDBC mapper throws | Throw at row 37 | `ResultSet`/statement/connection released |
| Raw JDBC early return/throw | Error after acquisition | `try-with-resources` releases |
| JPA stream processing throws | Throw mid-`Stream<T>` | Stream closes + transaction ends |
| JDBC transaction runtime rollback | `INSERT` then `RuntimeException` | No commit, connection returned |
| Checked exception without rollback rule | Per service contract | Distinguish commit policy vs. pool release |
| DB statement timeout | `SET LOCAL statement_timeout` | Aborted tx rolled back, next query OK |
| Row lock wait | Two transactions + latches | After release, no `idle in transaction` |
| DB network reset | Isolated Toxiproxy | Broken connection evicted/recovered |
| Upstream HTTP 503 | WireMock | Body/response closed, pool stable |
| HTTP invalid JSON | Converter/parser throws | HTTP leased count does not climb |
| HTTP reset mid-stream | Fault proxy/server | Stream released, next request OK |
| HTTP long delayed body | Finite timeout | No stuck leased connection |
| JDK `HttpClient` `InputStream` | Error before reading full body | Stream closed in `finally`/`try` |
| Apache HttpClient handler throws | Real leased pool max 2 | Leased → 0 |
| `WebClient` response cancelled | Cancellation signal | No `DataBuffer`/connection leak |
| Retry 3× 503 | Controlled retry count | Each attempt releases, bounded budget |
| Circuit breaker open | Breaker state test | Short-circuits without borrowing resource |
| Bulkhead rejection | Saturated test pool | Rejection holds no connections |
| `@Async` task error | Worker future/DB state | Await completion then pool settles |
| Late `@Scheduled` tick | Disabled or isolated scheduler | No late fixture writes |
| Kafka redelivery | Broker Testcontainers | Handler cleans up on every retry |
| Hikari pool intentionally borrowed | Negative control | Active rises then settles on close |
| Pool closed too early | Isolated context only | Catches lifecycle misuse |
| Tenant session state after failure | `SET LOCAL`/role test | No tenant leakage into next request |
| 20–30 repeated failures | Small isolated pool | No monotonic active growth |
| Test fails mid-assertion | Latch/fault injection | `finally` releases, no orphan tasks |
| Cross-resource partial success | PUT object + DB fail | Cleanup/reconcile, DB conn released |
| Re-run suite twice | CI | No accumulated leases, threads, or artifacts |

Resource-heavy cases can run nightly, provided at least every **resource owner and major failure path** has an integration test on its real stack.

## 31. Guided Lab

**Context:** A Spring Boot API reconciles invoices by reading from PostgreSQL and calling a Partner API over HTTP. After a burst of errors, users report DB connection acquisition timeouts and the API becomes unresponsive.

### Part A — Setup

1. Start PostgreSQL Testcontainers with `accounts`/`invoices` migrations and HikariCP max pool size 3; use `RANDOM_PORT`.
2. Start WireMock on a dynamic port and set `app.partner.base-url` via `@DynamicPropertySource`.
3. Implement `POST /api/partner-checks/{id}`, a service using a JDBC repository and HTTP client with explicit timeouts.
4. Add a `HikariPoolMXBean` helper snapshotting active/idle/total/pending; warm up and record baseline.
5. Write a positive/negative control borrowing one connection and closing it, confirming the metric rises and settles back to baseline.

### Part B — Failure Paths

6. Inject JDBC `SELECT 1/0` and a row-mapper throw; verify connection release and that the next query succeeds.
7. Inject WireMock `503`, invalid JSON, and connection reset; check response mappings and request/connection metrics.
8. With Apache pooled HTTP client or your project's real HTTP client, measure leased connections after 20 failures.
9. Trigger a JDBC statement timeout inside a transaction; verify rollback and zero lingering fixture `idle in transaction` sessions.
10. Add bounded retries, verifying each attempt releases responses and respects an overall deadline; test that an open breaker skips HTTP calls.
11. Trigger an asynchronous failure: Kafka listener or `@Async` worker throwing; await completion with Awaitility and check the pool.
12. Use a fault proxy to reset the PostgreSQL connection in an isolated test class and verify querying recovers after restoration.

### Part C — Cleanup and CI

13. Implement `@AfterEach` to halt new submissions, release latches, await outstanding attempts, delete artifacts/DB rows by UUID, and reset gates.
14. Never call `hikari.close()`/`executor.shutdown()` on shared Spring beans per method; respect ownership lifecycles.
15. Run a 30-iteration repeated-failure test, verifying pool active/waiting return to baseline and a subsequent request succeeds.
16. Add a Tenant A/B session-context test ensuring no state or privilege leaks after failures.
17. Run the suite twice in different orders; capture failure metrics and eliminate blind `Thread.sleep` calls.
18. If the app uses S3 streams or Reactor Netty `WebClient`, add dedicated tests for stream cancellation and `DataBuffer` lifecycles.

**Pass Criteria:** Tests prove requests traversed the real DB/HTTP acquisition paths, intentionally faulted after acquisition, returned/closed all resources, drained related tasks, preserved accurate DB/remote state, and allowed a new operation to **succeed** after repeated failures. An HTTP error status or absence of log warnings alone is never sufficient proof.

## 32. Pre-Review Checklist

| Question | Expected Evidence |
| --- | --- |
| Distinguished leaks, long-running tx, and load contention? | Resource ownership + timeline |
| Identified all pools in use? | JDBC, HTTP, R2DBC if present |
| Clarified whether `DataSource` belongs to Spring or test? | Explicit owner/lifecycle |
| Manual JDBC paths use `try-with-resources`? | Early exception path tests |
| Spring `@Transactional` called through proxy properly? | DB rollback/commit evidence |
| Avoided long network I/O inside DB tx unnecessarily? | Snapshot + short tx design |
| `JdbcTemplate` mapper error tested? | Row 37 throw + pool release |
| JPA streams closed on early return/throw? | Streaming tests |
| HTTP body/Response closed on failures? | Parser/stream fault tests |
| Low-level `WebClient` `DataBuffer`s released properly? | Cancellation/buffer metrics |
| HTTP timeouts bounded by overall deadline? | Post-timeout requests still succeed |
| Retry budget enforced without retry storms? | WireMock attempt counts |
| Breaker short-circuits separated from remote 503? | Server request verification |
| Hikari active/idle/total/pending interpreted accurately? | MXBean snapshots |
| Avoided treating idle connections as leaks? | Clear interpretation |
| Recognized `leakDetectionThreshold` is only a signal? | Threshold/baseline notes |
| Baseline measured without active test tx/background work? | Warm-up + quiescence |
| Included negative control for borrow/release measurement? | Active rises then settles |
| Verified a healthy query/request after failures? | Liveness test |
| Used real PostgreSQL for SQL errors? | Testcontainers + migrations |
| Tested lock/statement timeouts and rollbacks? | DB state + `pg_stat_activity` |
| Excluded observer session in `pg_stat_activity`? | `app_name`/filter context |
| Handled session-level tenant/security state? | Cross-tenant reuse test |
| Awaited async/Kafka jobs before cleanup? | Futures/probes/DB terminal state |
| Teardown releases latches in `finally`? | Failing test scenario |
| Avoided shutting down shared Spring pools? | Context reuse test |
| Cleaned fixtures by test ID instead of truncating? | UUID-scoped cleanup |
| Isolated DB network fault tests? | Dedicated proxy/container |
| Evaluated separate R2DBC/HTTP pools if present? | Right client metrics |
| Ran repeated-failure test with bounded deadline? | 20–30 attempts, stable pool |
| Prevented false positives from parallel scheduling? | Dedicated context/pool |
| Logs/metrics/traces suffice to diagnose leaks? | Pool name/request ID/error path |
| No secrets/PII/connection credentials in logs? | Redacted diagnostics |
| Verified retries/partial side effects don't duplicate? | Idempotency/reconciliation |
| Suite runs twice in CI without accumulating resources? | Repeated-run evidence |

## 33. Summary: Measure Returned Resources, Not Just Caught Errors

A resilient system does more than return HTTP `503` or throw the expected exception. It must **return connections, end transactions, close response streams, drain background work, and keep pools healthy for the next request**. Some active connections are normal under load; idle keep-alive sockets are not leaks; and returning a connection while leaving dirty session-level tenant state is still a severe defect.

In integration tests, progress from **resource owner → post-acquisition failure point → borrowed/leased and side-effect checks → bounded quiescence → subsequent liveness request**. Use PostgreSQL Testcontainers, HTTP test servers, and the application's real clients and pools; pick reproducible faults, include negative controls, and never let one test's cleanup break the next test.

**Key Takeaway:** Zero "connection leak" warnings do not prove a system is leak-free; a strong integration test proves that **even across repeated failures, every resource acquired by an operation has a verified release and recovery path**.
