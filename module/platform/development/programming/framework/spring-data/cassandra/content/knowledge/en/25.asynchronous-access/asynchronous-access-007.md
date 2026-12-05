# Callback Execution Threads and Isolating Blocking or CPU-Intensive Work

When accessing **Apache Cassandra with Spring Data Cassandra** or **Java Driver 4**, an application can use asynchronous APIs to send CQL statements without **waiting synchronously** on the calling thread. Yet *sending an async request* does not mean every piece of code processing the result runs on a worker thread where long waits are safe.

In the Java Driver, callbacks attached to `CompletionStage<AsyncResultSet>` are often triggered on the driver's **internal I/O thread** when a response completes. If a callback performs a synchronous query, a blocking HTTP call, `Thread.sleep`, `join()`, or long CPU computation, it can tie up an I/O thread serving **many other Cassandra requests**. The fallout goes beyond slowing down the current request: latency rises for unrelated queries, throughput drops, and errors even appear as the driver detects synchronous calls from callbacks.

This lesson belongs to the **Asynchronous Access** chapter of the **SPRING_DATA_CASSANDRA** module. The focus is **callback execution threads and isolating blocking or CPU-intensive work**. We will use CQL, `CqlSession.executeAsync`, `CompletionStage`, `Executor`, `AsyncCassandraOperations`, `CassandraTemplate`, repositories, paging, consistency, and operational practices suited to a distributed data model.

> **Principle:** I/O callbacks should do very little work. If heavy CPU or blocking library calls are required, offload that part to a **dedicated, bounded executor**. If another Cassandra query is required, use **async APIs and `thenCompose`**, never waiting via `get()/join()` inside callbacks.

## 1. Expected Outcomes

After this lesson, you will be able to:

1. Describe a request's path from application threads to Java Driver I/O threads and business executors.
2. Distinguish `thenApply`, `thenCompose`, `thenApplyAsync`, `whenComplete`, `handle`, and `exceptionally` by both **semantics** and **execution thread**.
3. Identify why `session.execute(...)`, `CompletableFuture.join()`, or long CPU processing **must not reside in I/O callbacks**.
4. Configure two separate bounded pools for **CPU-bound** and **blocking I/O** work; explain queues, rejections, and backpressure.
5. Use `AsyncCassandraOperations` in Spring Data Cassandra without confusing it with `@Async` on repositories or reactive APIs.
6. Perform asynchronous paging with `AsyncResultSet.currentPage()` and `fetchNextPage()` while controlling pending work.
7. Test thread boundaries, callback failures, timeouts, cancellation, and p95/p99 latency.

## 2. Three Thread Groups with Distinct Roles

An asynchronous Cassandra access service typically involves at least three groups:

| Thread / Executor | Role | What Must Not Be Done Here |
|---|---|---|
| Calling thread from HTTP/job | Create request, validate input, return `CompletionStage` | `join()` to simulate sync if preserving non-blocking requests |
| **Driver I/O event loop** | Send/receive responses, decode network frames, complete async stages | Blocking HTTP/JDBC, `Thread.sleep`, heavy CPU, sync Cassandra queries |
| **Business executor** | Run CPU work or blocking libraries after offloading | Unbounded queues, missing deadlines, accidental sharing with driver I/O |

The Java Driver also maintains an **admin event loop** group for metadata, topology, schema, and lifecycle tasks. Callbacks completing session creation or admin tasks may run on admin threads; never assume *every* callback runs on the same I/O pool.

~~~mermaid
flowchart LR
    A[HTTP request / service] --> B[CqlSession.executeAsync]
    B --> C[Driver Netty I/O]
    C --> D[CompletionStage completes]
    D --> E{What does the callback do?}
    E -->|Very light mapping| F[thenApply / thenCompose]
    E -->|Heavy CPU| G[thenApplyAsync CPU executor]
    E -->|Blocking I/O| H[thenApplyAsync blocking executor]
    F --> I[Return result / next async query]
    G --> I
    H --> I
~~~

**Important condition:** stages *without* the `Async` suffix (`thenApply`, `thenCompose`, `whenComplete`) **do not guarantee running on a separate executor**. They typically run on the thread completing the stage; for Cassandra responses, that may be a driver I/O thread. If the stage already completed before the callback was registered, the callback can even run inline on the **registering thread**. Therefore, never rely on specific thread names to decide whether code is safe.

Overloads like `thenApplyAsync`/**`thenComposeAsync` with an explicit `Executor`** establish clean boundaries. Omitting an executor on `*Async` overloads usually defaults to `CompletableFuture`'s default executor—typically `ForkJoinPool.commonPool()`—which is rarely appropriate for blocking I/O or isolated CPU workloads.

## 3. Query-Driven Table Design Before Optimizing Callbacks

Suppose an API displays device events for a day and runs risk scoring on payloads:

~~~text
GET /tenants/{tenantId}/devices/{deviceId}/events
    ?day=2026-11-25&pageSize=20

Requirements:
- Read only authorized tenant and device;
- Newest first;
- Support loading subsequent pages;
- Compute risk score per event (CPU);
- Optionally call a legacy enrichment service (blocking HTTP).
~~~

Partition-keyed table:

~~~sql
CREATE TABLE device_events_by_day (
    tenant_id uuid,
    device_id uuid,
    event_day date,
    occurred_at timestamp,
    event_id uuid,
    event_type text,
    payload text,
    PRIMARY KEY (
        (tenant_id, device_id, event_day),
        occurred_at, event_id
    )
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id ASC);
~~~

| Column | Role | Impact on Access |
|---|---|---|
| `tenant_id` | Partition key 1 | Tenant isolation |
| `device_id` | Partition key 2 | Device access path |
| `event_day` | Partition key 3 | Daily bucket, bounds partition size |
| `occurred_at` | Clustering DESC | Recent events first |
| `event_id` | Clustering ASC | Timestamp tie-breaker |
| `event_type` | Regular column | Business metadata |
| `payload` | Regular column | Potentially large; omit when unneeded |

Valid CQL:

~~~sql
SELECT occurred_at, event_id, event_type, payload
FROM device_events_by_day
WHERE tenant_id = ?
  AND device_id = ?
  AND event_day = ?;
~~~

**Async access does not fix a broken key model.** A query omitting `tenant_id` or attempting `ORDER BY payload` can still be rejected or execute poorly in Cassandra. Running a query on a different executor **does not** eliminate partition key requirements or reduce cluster scan costs.

## 4. Java Driver 4: executeAsync Returns CompletionStage

Standard API:

~~~java
import java.time.LocalDate;
import java.util.UUID;
import java.util.concurrent.CompletionStage;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.AsyncResultSet;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;

public CompletionStage<AsyncResultSet> fetchFirstPage(
        CqlSession session, UUID tenantId,
        UUID deviceId, LocalDate day) {

    SimpleStatement statement = SimpleStatement.newInstance(
            "SELECT occurred_at, event_id, event_type, payload " +
            "FROM device_events_by_day " +
            "WHERE tenant_id = ? AND device_id = ? AND event_day = ?",
            tenantId, deviceId, day)
            .setPageSize(20);

    return session.executeAsync(statement);
}
~~~

`executeAsync` returns `CompletionStage<AsyncResultSet>`. It lets you **chain downstream work** without calling `get()` on the current thread. `setPageSize(20)` is the **per-page fetch size**, not a fixed `LIMIT 20` on total results.

`CqlSession` is normally a Spring-managed singleton; **never initialize and close a session per request**. When using Java Driver 4.18+, consult current Apache Java Driver documentation rather than Driver 3 snippets (`ListenableFuture<ResultSet>`), which used a different paging model.

### 4.1. Short Callbacks Can Use thenApply

~~~java
CompletionStage<Integer> countOnFirstPage =
        session.executeAsync(statement)
                .thenApply(rs -> {
                    int count = 0;
                    for (var ignored : rs.currentPage()) {
                        count++;
                    }
                    return count;
                });
~~~

This performs a lightweight count on the **current page**. When page size is small with no heavy CPU or blocking I/O, `thenApply` can be reasonable. Still measure carefully: parsing huge JSON payloads, decompressing tens of megabytes, or iterating thousands of items inside a callback is another story.

**Never assume** callbacks always run on a thread named `s0-io-1`: pool names depend on session/driver config, and callbacks registered after stage completion may run on the calling thread.

## 5. Anti-Pattern: Synchronous Calls Inside Driver Callbacks

A broken example:

~~~java
// ANTI-PATTERN — do not use in production.
CompletionStage<String> bad =
        session.executeAsync(statement)
                .thenApply(rs -> {
                    // If callback runs on an I/O thread, this invokes a
                    // synchronous driver API, risking deadlock.
                    var another = session.execute(
                            "SELECT release_version FROM system.local");

                    // Even worse if calling sleep, JDBC, sync HTTP, etc.
                    return another.one().getString("release_version");
                });
~~~

Java Driver 4 can **detect synchronous API calls from driver threads** and fail fast with a runtime exception due to deadlock risk. Never “fix” this by catching the exception and retrying the same sync code on the I/O thread.

Another anti-pattern:

~~~java
// ANTI-PATTERN — async request followed by blocking wait:
session.executeAsync(statement)
       .toCompletableFuture()
       .join();
~~~

Calling `join()` or `get()` inside a callback (or on WebFlux's Netty event loop) can **block critical threads**. Calling `join()` on a test thread or an **intentionally synchronous** boundary is not necessarily wrong, but it is an **explicit blocking choice** that must stay controlled. Never call it just to “simplify” an async chain in production code.

### 5.1. The Right Way: thenCompose for Follow-Up Queries

If you need another Cassandra query after receiving an ID from the first query, **chain stages**:

~~~java
CompletionStage<AsyncResultSet> chain =
        session.executeAsync(firstStatement)
                .thenCompose(firstPage -> {
                    var row = firstPage.one();
                    if (row == null) {
                        return java.util.concurrent.CompletableFuture
                                .<AsyncResultSet>failedFuture(
                                        new IllegalStateException(
                                                "Missing reference row"));
                    }

                    UUID referencedId = row.getUuid("referenced_id");
                    return session.executeAsync(
                            SimpleStatement.newInstance(
                                    "SELECT * FROM objects_by_id WHERE id = ?",
                                    referencedId));
                });
~~~

Here `firstStatement`, `objects_by_id`, and `referenced_id` represent **another example requiring a provisioned schema** to illustrate the operator, not part of `device_events_by_day` above.

`thenCompose` **flattens** `CompletionStage<CompletionStage<T>>` into `CompletionStage<T>`. `session.executeAsync` is non-blocking, so calling it inside a brief callback is safe. Never substitute `session.execute`, `toCompletableFuture().get()`, or `join()`.

## 6. CompletionStage Operators and Where Callbacks Execute

| Operator | Input → Output | Threading Behavior |
|---|---|---|
| `thenApply(fn)` | `T → U`, synchronous mapping | Runs inline on completing thread (or registering thread if already done) |
| `thenCompose(fn)` | `T → CompletionStage<U>` | Inline callback; used to chain further async I/O |
| `thenAccept(fn)` | Consumes result, returns `Void` | Inline; unsuitable for blocking side effects |
| `whenComplete(fn)` | Observes both success and failure | Inline; resulting stage preserves error unless callback throws |
| `handle(fn)` | Transforms both success/failure | Inline; can recover if returning a value |
| `exceptionally(fn)` | Fallback on failure | Inline; easily masks errors if fallback is inappropriate |
| `thenApplyAsync(fn, executor)` | `T → U` | Explicitly dispatches work onto `executor` |
| `thenComposeAsync(fn, executor)` | `T → CompletionStage<U>` | Dispatches the stage-creating callback onto `executor` |
| `whenCompleteAsync(fn, executor)` | Observes completion | Runs callback on the chosen `executor` |

**Semantic note:** the `Async` suffix does not make `fn` itself non-blocking; it only **changes where it runs**. For example, `thenApplyAsync(x -> jdbcTemplate.queryForObject(...), blockingExecutor)` remains a blocking operation, yet it no longer blocks a driver I/O thread. That is why properly typed pools are needed.

### 6.1. When to Use thenApply vs. thenApplyAsync?

Suppose you map `Row` → DTO with just a few fields: lightweight mapping can run in `thenApply`.

~~~java
import java.time.Instant;
import java.util.UUID;
import com.datastax.oss.driver.api.core.cql.Row;

public record EventInput(
        UUID eventId, Instant occurredAt,
        String eventType, String payload) {

    public static EventInput from(Row row) {
        return new EventInput(
                row.getUuid("event_id"),
                row.getInstant("occurred_at"),
                row.getString("event_type"),
                row.getString("payload"));
    }
}
~~~

However, if a CPU-intensive algorithm must run on `EventInput`, do not place it in `thenApply`. Offload to a dedicated executor:

~~~java
import java.util.concurrent.CompletionStage;
import java.util.concurrent.Executor;

public CompletionStage<Integer> loadAndScore(
        CqlSession session,
        SimpleStatement statement,
        Executor cpuExecutor,
        java.util.function.ToIntFunction<EventInput> scorer) {

    return session.executeAsync(statement)
            .thenApply(rs -> {
                Row row = rs.one();
                return row == null ? null : EventInput.from(row);
            })
            .thenApplyAsync(
                    event -> event == null ? 0 : scorer.applyAsInt(event),
                    cpuExecutor);
}
~~~

`EventInput.from(row)` reads only a few fields, staying fast with no I/O. `scorer.applyAsInt(event)` may be heavy, so it runs on the **CPU executor** without occupying driver I/O threads. When no data exists, this returns score 0 for simplicity; real APIs should choose `Optional`, `404`, or an explicit result type rather than conflating defaults with “record missing”.

## 7. Separating CPU and Blocking I/O Executors in Spring

CPU-bound and blocking I/O pools have different tuning profiles:

- **CPU-bound** (encryption, analytics, computation): usually bounded near the service's available CPU cores, small queue, tight contention control.
- **Blocking I/O** (legacy HTTP/JDBC/files): threads sit waiting on network/storage; size according to connection pools and downstream SLAs, typically differently from CPU executors.
- **Driver I/O**: internal Java Driver/Netty pool, **never** where apps run long CPU or blocking tasks.

Example Spring configuration:

~~~java
package example.telemetry;

import java.util.concurrent.ThreadPoolExecutor;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
public class WorkerExecutorConfig {

    @Bean("cpuWorkExecutor")
    public ThreadPoolTaskExecutor cpuWorkExecutor() {
        int cpuCount = Runtime.getRuntime().availableProcessors();
        int workers = Math.max(1, cpuCount - 1);

        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(workers);
        executor.setMaxPoolSize(workers);
        executor.setQueueCapacity(32);
        executor.setThreadNamePrefix("cpu-work-");
        executor.setRejectedExecutionHandler(
                new ThreadPoolExecutor.AbortPolicy());
        return executor;
    }

    @Bean("blockingWorkExecutor")
    public ThreadPoolTaskExecutor blockingWorkExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(8);
        executor.setMaxPoolSize(16);
        executor.setQueueCapacity(64);
        executor.setThreadNamePrefix("blocking-work-");
        executor.setRejectedExecutionHandler(
                new ThreadPoolExecutor.AbortPolicy());
        return executor;
    }
}
~~~

**Values like 8/16/32/64 are purely illustrative, not universal defaults for every project.** Tune them for container CPU quotas, DB/HTTP connection pools, downstream latency, and real load. Spring manages the lifecycle of these executor beans; never instantiate a new `ThreadPoolTaskExecutor` per request.

### 7.1. Why Avoid Unbounded Queues?

If Cassandra returns 2,000 responses/sec while CPU processes only 200/sec, an unbounded queue piles up DTOs/payloads, inflating latency until memory exhausts. Raising `maxPoolSize` with an unbounded queue usually **does not help** because standard executors queue tasks before growing past `corePoolSize`.

A bounded queue creates **overload signals**, typically `RejectedExecutionException` or `TaskRejectedException` (depending on adapter). Services must define how to return `429/503`, apply backoff retries, or throttle in-flight requests.

### 7.2. Beware of CallerRunsPolicy

`ThreadPoolExecutor.CallerRunsPolicy` executes the task directly on the **submitting thread** when both pool and queue are full. If `thenApplyAsync(..., executor)` is submitted **from a callback completing on a driver I/O thread**, this fallback can **execute the heavy CPU/blocking work right on the I/O thread**—breaking the exact boundary you intended to protect.

~~~text
Driver I/O thread
    -> submits CPU task to executor
    -> executor is full
    -> CallerRunsPolicy
    -> CPU task runs directly on Driver I/O thread  ❌
~~~

That is why the example uses `AbortPolicy` and delegates overload handling to the API layer. **Never swallow rejection errors** or silently run heavy work inline on I/O threads.

## 8. Isolating CPU-Bound Work in a Concrete Service

A service receiving an event, mapping lightly, and scoring on the CPU pool:

~~~java
package example.telemetry;

import java.util.Optional;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.Executor;
import java.util.UUID;
import java.time.LocalDate;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.Row;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

@Service
public class EventRiskService {

    private final CqlSession session;
    private final Executor cpuExecutor;
    private final RiskAnalyzer analyzer;

    public EventRiskService(
            CqlSession session,
            @Qualifier("cpuWorkExecutor") Executor cpuExecutor,
            RiskAnalyzer analyzer) {
        this.session = session;
        this.cpuExecutor = cpuExecutor;
        this.analyzer = analyzer;
    }

    public CompletionStage<Optional<RiskResult>> analyzeFirstEvent(
            UUID tenantId, UUID deviceId, LocalDate day) {

        SimpleStatement statement = SimpleStatement.newInstance(
                "SELECT event_id, occurred_at, event_type, payload " +
                "FROM device_events_by_day " +
                "WHERE tenant_id = ? AND device_id = ? AND event_day = ?",
                tenantId, deviceId, day)
                .setPageSize(1);

        return session.executeAsync(statement)
                .thenApply(rs -> {
                    Row row = rs.one();
                    return row == null
                            ? Optional.<EventInput>empty()
                            : Optional.of(EventInput.from(row));
                })
                .thenApplyAsync(
                        maybeEvent -> maybeEvent.map(
                                event -> new RiskResult(
                                        event.eventId(),
                                        analyzer.score(event))),
                        cpuExecutor);
    }

    public interface RiskAnalyzer {
        int score(EventInput event);
    }

    public record RiskResult(UUID eventId, int riskScore) {}
}
~~~

This is a **service skeleton**: supply a `RiskAnalyzer` bean with real logic, input size bounds, and timeouts. This lesson demonstrates thread boundaries, not a specific scoring algorithm.

With `setPageSize(1)`, `rs.one()` reads the first row from the **current page**. If no events exist, it returns `Optional.empty()`. If the API must iterate full history, use dedicated paging (section 13) rather than treating an `AsyncResultSet` as an infinite list preloaded in RAM.

### 8.1. Why Not Add More I/O Threads to Fix Slow CPU?

If heavy callbacks occupy I/O threads, increasing Netty I/O threads may temporarily mask symptoms without changing the fact that **CPU/business work is running in the wrong place**. Measure and offload first; only then tune driver I/O thread counts for connection counts, CPU quotas, and real load.

## 9. Isolating Blocking Calls from Legacy Libraries

Suppose you must enrich events via an HTTP client **offering only a synchronous API**, such as `LegacyGeoClient.lookup(...)`. Never call it inside a non-`Async` callback.

~~~java
public CompletionStage<EnrichedEvent> enrich(
        CqlSession session,
        SimpleStatement statement,
        LegacyGeoClient legacyClient,
        Executor blockingExecutor) {

    return session.executeAsync(statement)
            .thenApply(rs -> {
                Row row = rs.one();
                return row == null ? null : EventInput.from(row);
            })
            .thenApplyAsync(event -> {
                if (event == null) {
                    return null;
                }
                // This is a blocking call, but it runs
                // on a dedicated blocking I/O executor.
                String region = legacyClient.lookup(event.eventId());
                return new EnrichedEvent(event, region);
            }, blockingExecutor);
}
~~~

`LegacyGeoClient` and `EnrichedEvent` are **illustrative application contracts** to define in your project. Use a blocking executor only when no non-blocking client exists; if the HTTP client has a true async API, compose via `thenCompose` instead of pinning a thread waiting for the response.

### 9.1. Do Not Pretend Blocking Is Non-Blocking Just by Naming It Async

An `@Async` method or `CompletableFuture.supplyAsync` running synchronous JDBC/HTTP on another thread still **blocks on that thread**. That can be acceptable with a dedicated, properly bounded pool, yet it is not equivalent to a non-blocking network API.

If downstream slows to 30 seconds, 16 blocking threads permit at most ~16 concurrent waits on that pool; when demand exceeds capacity, enforce deadlines and overload handling rather than spawning unbounded threads.

## 10. Spring @Async Differs from Driver executeAsync

Three concepts are easily conflated:

| Mechanism | Where Does Execution Happen? | Characteristics |
|---|---|---|
| `CqlSession.executeAsync` | Driver non-blocking I/O | Returns `CompletionStage<AsyncResultSet>` |
| Spring `@Async` | Spring `TaskExecutor` | Dispatches **method invocation** to executor; internals may still block |
| Reactive `Mono/Flux` | Reactor schedulers/operators | Must keep sources non-blocking and avoid `block()` on event loops |

Valid example when wrapping a blocking library:

~~~java
import java.util.UUID;
import java.util.concurrent.CompletableFuture;
import org.springframework.scheduling.annotation.Async;
import org.springframework.stereotype.Service;

@Service
public class LegacyEnrichmentService {
    private final LegacyGeoClient client;

    public LegacyEnrichmentService(LegacyGeoClient client) {
        this.client = client;
    }

    @Async("blockingWorkExecutor")
    public CompletableFuture<String> lookupAsync(UUID eventId) {
        // This is a blocking call, but Spring dispatches
        // the method invocation onto blockingWorkExecutor.
        String value = client.lookup(eventId);
        return CompletableFuture.completedFuture(value);
    }
}
~~~

Enable `@EnableAsync` in Spring configuration so the `@Async` proxy works. Calls must pass **through the Spring proxy**, e.g., from another bean; **self-invocation** (`this.lookupAsync(...)`) bypasses the proxy and does not dispatch asynchronously.

Do not wrap an `@Async` method above inside `CompletableFuture.supplyAsync(...)` again without good reason: that causes **double scheduling**, complicating executor and context control.

### 10.1. @Async Repository Queries Are Not Native Driver Async

Some Spring Data repositories support `@Async` methods returning `Future<T>` or `CompletableFuture<T>`. Per Spring Data documentation, the query can be submitted to a `TaskExecutor`; that **differs from reactive queries** and does not prove the backend executes via a non-blocking driver path across all setups.

To leverage **native Cassandra async**, use `AsyncCassandraOperations`/`AsyncCassandraTemplate` or `CqlSession.executeAsync` and verify API/versions. Never assume putting `@Async` on a repository alters paging, consistency, or CQL semantics.

## 11. AsyncCassandraOperations: Spring Data's Async API

Spring Data Cassandra provides `AsyncCassandraOperations` and its `AsyncCassandraTemplate` implementation; current async methods such as `selectOne`, `select`, and `slice` can return `CompletableFuture`.

An entity mapping for our example table:

~~~java
package example.telemetry;

import java.io.Serializable;
import java.time.Instant;
import java.time.LocalDate;
import java.util.Objects;
import java.util.UUID;

import org.springframework.data.cassandra.core.cql.Ordering;
import org.springframework.data.cassandra.core.cql.PrimaryKeyType;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyClass;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;

@PrimaryKeyClass
public class DeviceEventKey implements Serializable {
    private static final long serialVersionUID = 1L;

    @PrimaryKeyColumn(name = "tenant_id", ordinal = 0,
            type = PrimaryKeyType.PARTITIONED)
    private UUID tenantId;

    @PrimaryKeyColumn(name = "device_id", ordinal = 1,
            type = PrimaryKeyType.PARTITIONED)
    private UUID deviceId;

    @PrimaryKeyColumn(name = "event_day", ordinal = 2,
            type = PrimaryKeyType.PARTITIONED)
    private LocalDate eventDay;

    @PrimaryKeyColumn(name = "occurred_at", ordinal = 3,
            type = PrimaryKeyType.CLUSTERED,
            ordering = Ordering.DESCENDING)
    private Instant occurredAt;

    @PrimaryKeyColumn(name = "event_id", ordinal = 4,
            type = PrimaryKeyType.CLUSTERED,
            ordering = Ordering.ASCENDING)
    private UUID eventId;

    public DeviceEventKey() {}

    public DeviceEventKey(UUID tenantId, UUID deviceId,
            LocalDate eventDay, Instant occurredAt, UUID eventId) {
        this.tenantId = tenantId;
        this.deviceId = deviceId;
        this.eventDay = eventDay;
        this.occurredAt = occurredAt;
        this.eventId = eventId;
    }

    public UUID getTenantId() { return tenantId; }
    public void setTenantId(UUID value) { tenantId = value; }
    public UUID getDeviceId() { return deviceId; }
    public void setDeviceId(UUID value) { deviceId = value; }
    public LocalDate getEventDay() { return eventDay; }
    public void setEventDay(LocalDate value) { eventDay = value; }
    public Instant getOccurredAt() { return occurredAt; }
    public void setOccurredAt(Instant value) { occurredAt = value; }
    public UUID getEventId() { return eventId; }
    public void setEventId(UUID value) { eventId = value; }

    @Override
    public boolean equals(Object candidate) {
        if (this == candidate) return true;
        if (!(candidate instanceof DeviceEventKey)) return false;
        DeviceEventKey other = (DeviceEventKey) candidate;
        return Objects.equals(tenantId, other.tenantId)
                && Objects.equals(deviceId, other.deviceId)
                && Objects.equals(eventDay, other.eventDay)
                && Objects.equals(occurredAt, other.occurredAt)
                && Objects.equals(eventId, other.eventId);
    }

    @Override
    public int hashCode() {
        return Objects.hash(
                tenantId, deviceId, eventDay, occurredAt, eventId);
    }
}
~~~

Entity:

~~~java
package example.telemetry;

import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("device_events_by_day")
public class DeviceEvent {

    @PrimaryKey
    private DeviceEventKey id;

    @Column("event_type")
    private String eventType;

    @Column("payload")
    private String payload;

    public DeviceEvent() {}
    public DeviceEvent(DeviceEventKey id,
            String eventType, String payload) {
        this.id = id;
        this.eventType = eventType;
        this.payload = payload;
    }

    public DeviceEventKey getId() { return id; }
    public void setId(DeviceEventKey value) { id = value; }
    public String getEventType() { return eventType; }
    public void setEventType(String value) { eventType = value; }
    public String getPayload() { return payload; }
    public void setPayload(String value) { payload = value; }
}
~~~

Both `public` classes must live in **separate Java files** with appropriate repository/entity scanning and keyspace config. `PrimaryKeyType` comes from `core.cql`; `ordinal` is numbered sequentially from 0 to 4 across the composite key. `Instant` on the clustering column maps to CQL `timestamp` at millisecond precision.

### 11.1. Fetching an Async Slice and Offloading Computation

~~~java
import java.time.LocalDate;
import java.util.List;
import java.util.UUID;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;

import org.springframework.data.cassandra.core.AsyncCassandraOperations;
import org.springframework.data.cassandra.core.query.CassandraPageRequest;
import org.springframework.data.cassandra.core.query.Criteria;
import org.springframework.data.cassandra.core.query.Query;
import org.springframework.data.domain.Slice;

public CompletableFuture<List<Integer>> analyzeOnePage(
        AsyncCassandraOperations async,
        UUID tenantId, UUID deviceId, LocalDate day,
        Executor cpuExecutor,
        java.util.function.ToIntFunction<DeviceEvent> analyzer) {

    Query base = Query.query(
            Criteria.where("tenant_id").is(tenantId))
            .and(Criteria.where("device_id").is(deviceId))
            .and(Criteria.where("event_day").is(day));

    Query paged = base.pageRequest(
            CassandraPageRequest.first(20));

    return async.slice(paged, DeviceEvent.class)
            .thenApplyAsync(slice -> slice.getContent()
                    .stream()
                    .map(event -> analyzer.applyAsInt(event))
                    .toList(), cpuExecutor);
}
~~~

`Query.pageRequest(pageable)` returns a **new paginated `Query`**; capture the return value rather than discarding it. `AsyncCassandraOperations.slice(...)` returns `CompletableFuture<Slice<T>>`. Score calculation runs inside `thenApplyAsync(..., cpuExecutor)` rather than assuming the template implementation always uses a separate callback pool safe for heavy CPU work.

To fetch page 2, check `Slice.hasNext()` and pass `slice.nextPageable()` to **the exact same query/bind values** on the next call. Never recreate `CassandraPageRequest.first(20)` or change tenant/day while reusing paging state.

### 11.2. Repository/CassandraTemplate Need Not Always Replace Driver APIs

Using synchronous `CassandraRepository`/`CassandraTemplate` for straightforward CRUD remains appropriate in synchronous applications with fitting thread models. When you must avoid blocking event loops, prefer `AsyncCassandraTemplate` or Driver `executeAsync`; **never** call `cassandraTemplate.select(...)` inside an I/O callback hoping `CompletableFuture` makes it non-blocking.

## 12. Constraining Error-Handling Callbacks

Database exceptions **do not automatically log themselves** if you attach a success callback and discard the derived stage:

~~~java
// Anti-pattern: registering only a success callback without observing failure.
session.executeAsync(statement)
        .thenAccept(rs -> sendNotification(rs.one()));
~~~

If the query fails, `thenAccept` does not run; if the app drops the returned stage, failures can go unnoticed. Even `whenComplete` callbacks can throw their own exceptions, creating **a newly failed stage**.

A sound service-layer pattern is **returning the stage to the caller**:

~~~java
public CompletionStage<Integer> queryCount(
        CqlSession session, SimpleStatement statement) {

    return session.executeAsync(statement)
            .thenApply(rs -> {
                int count = 0;
                for (var row : rs.currentPage()) {
                    count++;
                }
                return count;
            })
            .whenComplete((count, error) -> {
                if (error != null) {
                    // Brief, non-blocking log/metrics; never log PII.
                    metrics.recordQueryFailure(error);
                }
            });
}
~~~

`metrics` is an observability dependency of the service whose recording method must be **very fast and non-blocking**; if a logging sink can block (synchronous I/O), offload it or use an asynchronous logger. The caller receives `CompletionStage<Integer>` and handles HTTP/job lifecycle completion rather than “fire and forget”.

### 12.1. whenComplete, handle, and exceptionally Are Not Interchangeable

~~~java
CompletionStage<String> observed =
        stage.whenComplete((value, error) -> logOutcome(value, error));

CompletionStage<String> recovered =
        stage.exceptionally(error -> "safe-fallback");

CompletionStage<String> normalized =
        stage.handle((value, error) ->
                error == null ? value : mapFailure(error));
~~~

- `whenComplete`: observes outcome/error; by itself it **does not turn a failure into success**.
- `exceptionally`: supplies a **replacement value** on failure; use fallbacks only when business rules permit.
- `handle`: transforms both success and error into another result; easily **hides** errors if defaulting blindly.

Never return “no data” when Cassandra actually timed out; that disguises infrastructure outages as empty business results.

### 12.2. CompletionException and Root Causes

Stages may wrap exceptions in `CompletionException`; when logging or classifying errors, unwrap systematically:

~~~java
import java.util.concurrent.CompletionException;

static Throwable unwrap(Throwable failure) {
    Throwable current = failure;
    while (current instanceof CompletionException
            && current.getCause() != null) {
        current = current.getCause();
    }
    return current;
}
~~~

Never catch every error and retry unconditionally. Distinguish `InvalidQueryException`, unavailable, timeouts, authorization failures, executor rejections, mapping bugs, and business logic errors.

## 13. Async Paging Without Holding I/O Threads Too Long

Unlike synchronous `ResultSet`, **`AsyncResultSet` supplies only the current page** via `currentPage()`. To advance, call **`fetchNextPage()`**, which also returns `CompletionStage<AsyncResultSet>`.

~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;
import com.datastax.oss.driver.api.core.cql.AsyncResultSet;
import com.datastax.oss.driver.api.core.cql.Row;

public CompletionStage<Long> countAllPages(
        AsyncResultSet page, long countBefore) {

    long count = countBefore;
    for (Row ignored : page.currentPage()) {
        count++;
    }

    if (!page.hasMorePages()) {
        return CompletableFuture.completedFuture(count);
    }

    long nextCount = count;
    return page.fetchNextPage()
            .thenCompose(next -> countAllPages(next, nextCount));
}
~~~

This example is strictly for **counting in small tests/datasets** to illustrate the API. Unbounded, it can traverse many pages and spend many requests; never use it as a cheap production total-count mechanism. In Cassandra, time-series tables should be queried **by partition key**, and needed totals often require dedicated statistics read models.

### 13.1. Iterating Page-by-Page with CPU Work on a Separate Pool

When each row requires CPU work, **copy minimal fields into a DTO**, offload computation, and **fetch the next page only once the current page finishes processing**:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.Executor;

public CompletionStage<Long> processPages(
        AsyncResultSet page, long completed,
        Executor cpuExecutor,
        java.util.function.Consumer<EventInput> processor) {

    // Minimal mapping on callback/driver thread.
    List<EventInput> snapshot = new ArrayList<>();
    for (Row row : page.currentPage()) {
        snapshot.add(EventInput.from(row));
    }

    // Actual CPU work runs outside driver I/O.
    return CompletableFuture.supplyAsync(() -> {
        for (EventInput event : snapshot) {
            processor.accept(event);
        }
        return (long) snapshot.size();
    }, cpuExecutor).thenCompose(processed -> {
        long nextCount = completed + processed;
        if (!page.hasMorePages()) {
            return CompletableFuture.completedFuture(nextCount);
        }

        // Backpressure: finish page N before fetching N+1.
        return page.fetchNextPage()
                .thenCompose(next ->
                        processPages(next, nextCount,
                                cpuExecutor, processor));
    });
}
~~~

Advantage: retains only one active page snapshot in memory instead of launching hundreds of concurrent page fetches and thousands of CPU tasks.

**Trade-off:** sequential page fetching may not maximize raw throughput, yet it keeps memory and downstream pressure predictable. Cap total pages/rows, duration, and byte volume inside HTTP requests. For massive scans, design an iterative state machine/streaming pipeline with checkpoints instead of an unbounded continuation chain.

### 13.2. Page Size Is Not a CPU Cap

A page size of 100 can still be too large if each payload is megabytes or scoring takes milliseconds of CPU per event. Combine **narrow projections**, payload size caps, concurrent page bounds, and worker capacity. Neither `LIMIT` nor page size eliminates tombstone scans or hot partitions in Cassandra.

## 14. Ingress Backpressure: Bounding In-Flight Tasks

Unbounded async calls easily escalate to **thousands of in-flight queries** if an HTTP handler simply invokes `executeAsync` for every request.

A non-blocking semaphore enables admission control:

~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.Executor;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.Semaphore;

public final class BoundedEventQueries {
    private final CqlSession session;
    private final Executor cpuExecutor;
    private final Semaphore permits = new Semaphore(64);

    public BoundedEventQueries(CqlSession session, Executor cpuExecutor) {
        this.session = session;
        this.cpuExecutor = cpuExecutor;
    }

    public CompletionStage<Integer> loadScore(
            SimpleStatement statement,
            java.util.function.ToIntFunction<EventInput> scorer) {

        if (!permits.tryAcquire()) {
            return CompletableFuture.failedFuture(
                    new RejectedExecutionException("Too many in-flight events"));
        }

        try {
            return session.executeAsync(statement)
                    .thenApply(rs -> {
                        Row row = rs.one();
                        return row == null ? null : EventInput.from(row);
                    })
                    .thenApplyAsync(
                            event -> event == null
                                    ? 0 : scorer.applyAsInt(event),
                            cpuExecutor)
                    .whenComplete((result, error) ->
                            permits.release());
        } catch (RuntimeException failure) {
            permits.release();
            return CompletableFuture.failedFuture(failure);
        }
    }
}
~~~

`tryAcquire()` **never blocks driver I/O threads**. The limit of 64 is illustrative and requires tuning; permits are released only after the **entire query + CPU chain** finishes or fails, not prematurely when Cassandra replies.

When the CPU executor fills up, `thenApplyAsync` can reject, failing the stage. The HTTP/job layer must map overload cleanly (`429` or `503` per policy), never swallowing errors or running heavy work inline on I/O threads.

**Boundary note:** a semaphore in one instance limits **concurrency within a single JVM**, not a global rate limit across all pods. Across multiple instances, plan aggregate cluster and downstream capacity.

## 15. Timeouts, Cancellation, and Retries Do Not Automatically Stop Cassandra Work

Each mechanism has a different scope:

| Mechanism | Meaning | What Must Not Be Assumed |
|---|---|---|
| Driver request timeout | Request wait limit per config/profile | “Mutation definitely did not apply” |
| API deadline | HTTP/job stops waiting past deadline | Cassandra stopped all processing |
| `CompletableFuture.orTimeout` | Stage completes exceptionally after duration | Network request/cluster work auto-aborted |
| `cancel(true)` on a future | Java-side cancellation signal | Guaranteed rollback/reversal of Cassandra mutation |
| Retry policy | Can retry eligible errors | Every command is idempotent |

Example (Java 9+):

~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;

CompletableFuture<Integer> boundedResponse =
        loadAndScore(...).toCompletableFuture()
                .orTimeout(2, TimeUnit.SECONDS);
~~~

`loadAndScore(...)` represents the method from section 6 with arguments supplied. `orTimeout` is a **future-level deadline**, not proof the server stopped executing or that a mutation never occurred. For writes with side effects, post-timeout state may be **unknown**, requiring command IDs/idempotency and key-based verification.

**Never** call `get(2, SECONDS)` inside a driver callback instead of `orTimeout`: that introduces blocking on a sensitive thread.

### 15.1. Retries Must Understand CQL and Write Semantics

- `INSERT` with stable keys/payloads can generally be made idempotent.
- Counter increments, list appends, and generating fresh UUIDs per retry **are not idempotent by default**.
- An LWT may have succeeded (`[applied]=true`) while its response was lost; a retry can observe `[applied]=false`.
- `LOCAL_ONE` or `LOCAL_QUORUM` does not fix missing partition keys or blocking callbacks.
- Keep `statement`/bind values and execution profiles clear; never lower consistency arbitrarily just to “reduce timeouts”.

## 16. ThreadLocal, Security Context, and Distributed Tracing

Switching executors usually means **switching threads**. Data stored in `ThreadLocal` may **not follow automatically**:

- MDC/log correlation IDs.
- Spring Security's thread-local `SecurityContextHolder`.
- Locale/time-zone metadata attached to the request thread.
- Transactions or thread-bound resources from other frameworks.
- Tracing context depending on OpenTelemetry/instrumentation setup.

**Never** assume `tenantId` can be read safely from a `ThreadLocal` inside a callback after offloading. Pass `tenantId` and verified permissions explicitly in immutable context objects, enforce authorization before querying, and avoid logging sensitive payloads/IDs.

Example binding MDC locally for a CPU executor:

~~~java
import org.slf4j.MDC;

CompletionStage<Integer> scored = dataStage.thenApplyAsync(
        event -> {
            try (MDC.MDCCloseable ignored =
                    MDC.putCloseable("requestId", requestId)) {
                return analyzer.score(event);
            }
        },
        cpuExecutor);
~~~

Here `dataStage`, `requestId`, and `analyzer` come from the service context to define. Using `try-with-resources` prevents **leaking MDC entries onto subsequent tasks** when pool threads are reused. For distributed tracing, prefer supported context-propagation SDKs/libraries instead of manually copying arbitrary `ThreadLocal`s.

## 17. Reactor/WebFlux: Async and Schedulers Must Both Be Right

In Spring WebFlux/Reactor apps, you can adapt `CompletionStage` into `Mono`:

~~~java
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

Mono<EventInput> mono =
        Mono.fromCompletionStage(() -> loadInputAsync())
            .publishOn(Schedulers.parallel())
            .map(analyzer::normalize);
~~~

`loadInputAsync()` returns `CompletionStage<EventInput>`; `analyzer.normalize` represents the CPU-bound work to implement. `publishOn(Schedulers.parallel())` moves downstream operators onto a CPU-suited scheduler.

When calling a blocking function is unavoidable:

~~~java
Mono<String> external =
        Mono.fromCallable(() -> legacyClient.lookup(eventId))
            .subscribeOn(Schedulers.boundedElastic());
~~~

`boundedElastic` fits synchronous I/O waits; `parallel()` must never serve as a blocking pool. Never call `block()` on a Netty/WebFlux event loop.

**Do not mix models carelessly:** `Mono.fromCompletionStage(...)` does not make a blocking future non-blocking. If `loadInputAsync()` runs synchronous JDBC right before returning a future, the thread was already blocked before creating the `Mono`.

Spring Data Cassandra also provides dedicated **reactive APIs**; reactive queries differ from `@Async` repositories backed by a `TaskExecutor`. Choose one model deliberately and verify backpressure at every layer.

## 18. Observability: Measure Both Driver and Worker Executors

If p99 climbs after adding an enrichment algorithm, do not jump to “Cassandra is slow”. Measure each stage:

~~~text
HTTP admission
   |
   |  t_submit
   v
Driver executeAsync
   |
   |  t_db_response
   v
Light mapping callback
   |
   |  t_cpu_queue
   v
CPU executor
   |
   |  t_cpu_complete
   v
HTTP response
~~~

Metrics to capture:

| Metric | Reveals |
|---|---|
| Cassandra request latency and timeouts | Database/network/partition access |
| Driver in-flight requests, pool usage | Excessive load on the driver |
| I/O event-loop delay / callback duration | Heavy or blocking callbacks |
| CPU executor active threads, queue depth, rejected tasks | CPU saturation and overload |
| Blocking executor active/queue/rejections | Slow downstream or missing bounds |
| In-flight semaphore available permits | Admission capacity |
| Async page fetch count/latency | Overly broad paging/queries |
| Scoring/enrichment CPU time | Expensive algorithms or oversized payloads |
| End-to-end p95/p99 by route | Actual API experience |
| Errors split by Cassandra/CPU/rejection/timeout | Pinpointing failures instead of blind retries |
| Context/correlation coverage | End-to-end traceability across executors |

**Never** benchmark by calling `Thread.sleep()` inside driver callbacks. Use non-blocking timers/metrics, Java Flight Recorder, controlled profiling, and staging load tests. When logging, avoid printing sensitive CQL bind values or full tenant payloads.

## 19. Integration Testing: Prove Heavy Callbacks Run on a Dedicated Pool

Unit tests with mocked repositories prove the service invokes an executor, yet do not prove the real driver completes stages along the expected path. Against a provisioned Cassandra test instance, run a valid query and inspect the **thread name of an executor you own**, rather than asserting a fixed driver I/O thread name.

### 19.1. JUnit: thenApplyAsync Runs on the Specified Executor

~~~java
package example.telemetry;

import static org.junit.jupiter.api.Assertions.*;

import java.time.LocalDate;
import java.util.UUID;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class AsyncCallbackThreadIntegrationTest {

    @Autowired CqlSession session;

    @Test
    void expensiveStageRunsOnDedicatedExecutor() throws Exception {
        ExecutorService cpu = Executors.newSingleThreadExecutor(
                runnable -> new Thread(runnable, "test-cpu-worker"));

        try {
            SimpleStatement query = SimpleStatement.newInstance(
                    "SELECT event_id FROM device_events_by_day " +
                    "WHERE tenant_id = ? AND device_id = ? AND event_day = ?",
                    UUID.randomUUID(), UUID.randomUUID(),
                    LocalDate.of(2026, 11, 25));

            CompletableFuture<String> callbackThread =
                    session.executeAsync(query)
                            .thenApply(rs -> rs.one()) // Light mapping
                            .thenApplyAsync(
                                    row -> Thread.currentThread().getName(),
                                    cpu)
                            .toCompletableFuture();

            assertEquals("test-cpu-worker",
                    callbackThread.get(10, TimeUnit.SECONDS));
        } finally {
            cpu.shutdownNow();
        }
    }
}
~~~

**Why is this test valid?** The thread name `test-cpu-worker` is created by the test itself; `thenApplyAsync(..., cpu)` is guaranteed to schedule onto that executor. No real events need to exist in the partition: the test only reads the thread name after completion without reading fields from `row`.

**Boundary:** `get(10, SECONDS)` runs on the **JUnit test thread**, not a driver callback. The test requires the keyspace and table from migrations; at STEP 4 we are only authoring documentation, **CI/tests have not been executed yet**.

### 19.2. Testing Failure Propagation Without Cassandra

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.ExecutionException;

@Test
void callbackChainKeepsFailureVisible() {
    CompletionStage<String> failed =
            CompletableFuture.failedFuture(
                    new IllegalStateException("Cassandra unavailable"));

    CompletionStage<Integer> derived =
            failed.thenApply(String::length);

    ExecutionException thrown = assertThrows(
            ExecutionException.class,
            () -> derived.toCompletableFuture().get());

    assertTrue(thrown.getCause() instanceof IllegalStateException);
}
~~~

This test proves downstream stages remain failed; if production code discards the derived stage, callers can never observe that failure.

### 19.3. Load and Rejection Testing

With a small-capacity executor queue, use a latch in an isolated unit test to keep workers busy, submit additional tasks, and verify rejections surface as **controlled failures**. Never use `CallerRunsPolicy` in this test since it may execute tasks on the submitting thread and mask isolation bugs.

To confirm driver I/O is never blocked by callbacks, run a **load test** with many concurrent independent queries comparing p95/p99 between heavy CPU inside `thenApply` vs. `thenApplyAsync` with an executor. Never draw performance conclusions from a tiny test of a few records.

### 19.4. Additional Tests to Include

| Scenario | Expectation |
|---|---|
| Query returns 0 rows | No NPE; absent result per contract |
| Query returns 1 row | Light mapping, CPU offloaded to right executor |
| CPU callback throws exception | Stage fails; metrics/callers observe it cleanly |
| Executor queue full | Controlled busy/rejection; does not fall back onto I/O |
| Driver query timeout | Classified separately from CPU/rejection errors |
| Client cancels HTTP request | Do not assume DB request rolled back |
| Multi-page data | Non-blocking `fetchNextPage()`, bounded pages/in-flight |
| Tenant/day changes during paging | Stale paging state rejected |
| Slow legacy HTTP | Blocking pool bounded without stalling driver I/O |
| MDC/tracing across executors | Context propagated and cleared cleanly |
| Multi-tenant concurrent requests | Zero cross-tenant leakage or auth bypass |
| Hot partition or large payloads | p99 and resource usage measured |
| `@Async` repository | Scheduled thread dispatch not mistaken for non-blocking driver |

## 20. Common Mistakes and Fixes

| Anti-Pattern | Consequence | Fix |
|---|---|---|
| `session.execute()` inside driver `thenApply` | Driver detection failure, deadlock risk | `executeAsync` + `thenCompose` |
| `future.join()` inside I/O callback | Blocks event loop | Chain stages without blocking |
| `Thread.sleep` inside callback | Inflates p99 for unrelated requests | Deadlines/async timers or offload |
| Parsing/decompressing huge payloads in `thenApply` | Consumes driver I/O CPU | `thenApplyAsync(..., cpuExecutor)` |
| Sync HTTP/JDBC inside `thenApply` | Blocks I/O threads | Async client or blocking executor |
| `thenApplyAsync` without an executor | Uses default pool, hard to control | Explicit, bounded executor |
| CPU and blocking sharing one small pool | Slow downstream starves CPU workers | Separate pools with separate bounds |
| Unbounded worker queue | Memory/latency spike under overload | Bounded queue + rejection |
| `CallerRunsPolicy` to avoid rejections | CPU work falls back onto driver I/O thread | `AbortPolicy` and admission control |
| Calling `thenAccept` and dropping returned stage | Errors lost down the chain | Return stage, `whenComplete`/terminal handler |
| `exceptionally` returning empty list on all errors | Masks timeouts as “no data” | Fallback only when contract allows |
| Calling `@Async` via `this.method()` | Bypasses Spring proxy | Call through bean/proxy or redesign |
| Wrapping native async driver API in `@Async` needlessly | Double scheduling | Use native async directly |
| Assuming `cancel(true)` rolls back Cassandra | Broken write state | Idempotency and reconciliation |
| Fetching and collecting all async pages | OOM, overloads Cassandra | Process page-by-page with bounds |
| Omitting partition keys because “async is fast” | Invalid queries/wide scans | Query-driven table design |
| Relying on `ThreadLocal` across executors | Lost tenant/tracing, auth bugs | Explicit context, controlled propagation |

## 21. Practice Exercises

### Exercise A — Identifying a Dangerous Callback

~~~java
session.executeAsync(statement)
        .thenApply(rs -> {
            Thread.sleep(1000);
            return rs.one();
        });
~~~

Why does this hurt throughput? Beyond the checked exception thrown by `Thread.sleep`, how should the **thread boundary** be fixed? If the goal is waiting on another I/O task, should you use an async API with `thenCompose` or a CPU executor?

### Exercise B — CPU Executor

A system with 4 CPU cores runs scoring taking 10 ms CPU per event. Design a `ThreadPoolTaskExecutor` with a bounded queue and measure throughput, active workers, and rejections. Why shouldn't you create 1,000 CPU threads to boost performance?

### Exercise C — Legacy Blocking HTTP

`LegacyGeoClient.lookup` has a p99 latency of 2 seconds. Move it out of the I/O callback, create a blocking executor, and define request timeouts and an overload policy. If downstream latency jumps to 20 seconds, what prevents unbounded queue growth?

### Exercise D — Sequential Queries

One query returns `deviceId`, and the next fetches events for that device/day. Write an `executeAsync(...).thenCompose(...)` chain without `get()/join()`; explain how to handle `null` from the first query.

### Exercise E — Paging and CPU

A partition holds 800 events with page size 50. Design processing so **one page's CPU work finishes before calling `fetchNextPage()`**, without materializing 800 events in one large list. If payloads grow from 1 KB to 2 MB, how should page size and heap be re-evaluated?

### Exercise F — Callback Errors

A `whenComplete` callback logs only success, not failure. When Cassandra times out, what state is the downstream stage in? Why must you **return/observe** the stage instead of discarding it? If the callback itself throws `IllegalArgumentException`, who receives that error?

### Self-Check Questions

1. Where do callbacks attached to `executeAsync`'s `CompletionStage` usually execute?
2. If a stage has already completed when `thenApply` is registered, which thread might run the callback?
3. Why does `session.execute()` inside a Driver callback risk deadlock?
4. How do `thenApply` and `thenCompose` differ in return value types?
5. Which operator/executor should you pick for heavy CPU work?
6. Does `thenApplyAsync` without an executor create an isolated business pool?
7. How is `CallerRunsPolicy` dangerous on I/O callbacks?
8. Mechanically, how does `AsyncCassandraOperations` differ from Spring `@Async`?
9. Does `AsyncResultSet.currentPage()` contain every row of a query?
10. Does `fetchNextPage()` block the calling thread?
11. Does `CompletableFuture.orTimeout` guarantee the server stopped processing a mutation?
12. Why shouldn't tenant context live solely in `ThreadLocal` when crossing pools?
13. Does `LOCAL_QUORUM` fix a slow CPU callback?
14. Does an async API permit `WHERE` clauses missing the partition key?
15. How should CPU pool rejections be handled?

**Suggested Answers:** (1) usually driver I/O when the response completes; (2) potentially the registering thread; (3) blocks the I/O event loop needed to complete requests; (4) mapping `T→U` vs. flattening `T→CompletionStage<U>`; (5) `thenApplyAsync(fn, cpuExecutor)`; (6) no; (7) fallback runs heavy work directly on the driver thread; (8) native non-blocking driver vs. scheduling a method on `TaskExecutor`; (9) no; (10) no, it returns a stage; (11) no; (12) context may not propagate; (13) no; (14) no; (15) overload/busy response with backoff, never running inline.

## 22. Pre-Deployment Checklist

- [ ] Cassandra queries supply the **full partition key** with schema-aligned clustering/ranges.
- [ ] `executeAsync` or `AsyncCassandraOperations` used for non-blocking paths.
- [ ] No `execute()`, `get()`, `join()`, or `sleep()` inside driver I/O callbacks.
- [ ] `thenApply` and `whenComplete` perform only tiny, bounded operations.
- [ ] Sequential queries chained via `thenCompose` without blocking.
- [ ] CPU work dispatched with `thenApplyAsync(..., cpuExecutor)` on a bounded pool.
- [ ] Legacy blocking I/O isolated on a dedicated executor or replaced with a true async client.
- [ ] No `CallerRunsPolicy` where heavy work could fall back onto driver I/O threads.
- [ ] Executor queues bounded, metered, with explicit rejection/admission policies.
- [ ] Total in-flight requests/stages and throughput bounded to match Cassandra capacity.
- [ ] Callers receive/observe `CompletionStage`; exceptions are never swallowed.
- [ ] Timeouts/cancellations/retries distinguished from unknown mutation outcomes.
- [ ] Idempotency policies in place for writes, counters, and LWTs.
- [ ] `@Async` repositories not assumed to be native async driver execution.
- [ ] `@Async` enabled, invoked through Spring proxies, and mapped to proper executors when used.
- [ ] Reactive pipelines use `parallel` for CPU and `boundedElastic` for blocking when appropriate.
- [ ] Async paging uses `currentPage`/`fetchNextPage` rather than unbounded page collection.
- [ ] Query/bind values kept unchanged when resuming paging state.
- [ ] Payload sizes, projections, and hot partitions controlled.
- [ ] Tenant/security/tracing context passed explicitly across executors without relying on implicit `ThreadLocal`.
- [ ] Integration tests verify offloaded threads, errors, rejections, and paging.
- [ ] Driver I/O, executor queues, p95/p99, timeouts, and in-flight counts measured.
- [ ] Exact Java Driver/Spring Data versions and APIs verified before building.
- [ ] Markdown lesson authored at STEP 4; academic QA/Gradle/CI are separate steps.

## References

- [Apache Cassandra Java Driver 4.19 — Async Programming](https://apache.github.io/cassandra-java-driver/4.19.0/core/async/).
- [Apache Cassandra Java Driver 4 — Paging](https://docs.datastax.com/en/developer/java-driver/latest/manual/core/paging/).
- [Apache Cassandra Java Driver — Performance](https://apache.github.io/cassandra-java-driver/4.19.0/core/performance/).
- [Spring Data Cassandra — AsyncCassandraOperations API](https://docs.spring.io/spring-data/cassandra/docs/current/api/org/springframework/data/cassandra/core/AsyncCassandraOperations.html).
- [Spring Data Cassandra — AsyncCassandraTemplate API](https://docs.spring.io/spring-data/cassandra/docs/current/api/org/springframework/data/cassandra/core/AsyncCassandraTemplate.html).
- [Spring Data Cassandra — Repositories: Query Methods](https://docs.spring.io/spring-data/cassandra/reference/repositories/query-methods-details.html).
- [Spring Framework — Task Execution and Scheduling / @Async](https://docs.spring.io/spring-framework/reference/integration/scheduling.html).
- [Apache Cassandra — CQL Data Modeling](https://cassandra.apache.org/doc/latest/cassandra/developing/data-modeling/index.html).
- [Java SE — CompletionStage API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/CompletionStage.html).
