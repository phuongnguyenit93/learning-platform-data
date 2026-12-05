# Distinguishing True Asynchronous Access from Wrapping Blocking Calls with @Async

## 1. Problem: If Both Return a Future, Why Does Performance Differ?

A Spring Boot API querying Cassandra can return results in several ways:

- Synchronous repository method `findById(...)`: the calling thread **waits** until data arrives.
- Method annotated with `@Async` returning `CompletableFuture<...>`: the **calling thread** may return early, yet an **executor thread** may still sit waiting on a synchronous repository call.
- Java Driver `CqlSession.executeAsync(...)`: the Cassandra request is sent over asynchronous I/O; while awaiting the response, no dedicated application thread needs to sit idle waiting.
- `ReactiveCassandraRepository`: returns `Mono`/`Flux` and operates through a reactive interface; when using the true reactive path, waiting on I/O does not resemble offloading a blocking call to a thread pool.

The word “async” in **asynchronous to caller** and **non-blocking I/O** is not synonymous. Returning `CompletableFuture` is merely the **return shape**; you must know whether any thread underneath is still held waiting on I/O.

This lesson belongs to the **Asynchronous Access** chapter of the `SPRING_DATA_CASSANDRA` module: accessing Apache Cassandra with entity mapping, repositories, `CassandraTemplate`, CQL queries, query-driven table design, partition keys, consistency, paging, and performance in distributed systems.

### Scenario

A service receives heavy traffic polling job processing status:

```text
GET /jobs/{jobId}
  -> find row by job_id
  -> return status, updated_at
```

Cassandra responds after one RTT plus read/replica coordination time. When waiting synchronously, each request occupies a thread for that duration. When offloading via `@Async`, the HTTP thread can be freed, yet the executor task still holds a thread. With **true driver async**, waiting on I/O typically requires zero dedicated application threads per request.

**Lesson objective:** understand the underlying mechanics, choose the right API, avoid turning “non-blocking” flows back into synchronous wait chains, and measure the difference instead of judging by method signatures alone.

## 2. Four Models to Distinguish

| Access Style | Example | Which Thread Waits for Cassandra? | Non-Blocking I/O on App Path? |
| --- | --- | --- | --- |
| **Synchronous** | `repository.findById(id)`, `CassandraTemplate.selectOne(...)` | Calling thread is held until results return. | **No** per synchronous API contract. |
| **Blocking offload with @Async** | `@Async` + `repository.findById(id)` | Executor thread running the method is held during repository call. | **No**; only relocates where blocking happens. |
| **Async Java Driver** | `CqlSession.executeAsync(statement)` | No worker thread held for the whole RTT; completion runs once I/O finishes. | **Yes** at the driver async wait boundary. |
| **Reactive Cassandra** | `ReactiveCassandraRepository.findById(id)` | Publisher executes over non-blocking Cassandra access; no request thread waits synchronously. | **Yes** provided the whole pipeline stays non-blocking. |

Also note an intermediate pattern:

```java
Mono.fromCallable(() -> blockingRepository.findById(id))
    .subscribeOn(Schedulers.boundedElastic());
```

This is a **reactive wrapper around blocking code**. It can be justified when integrating libraries lacking async APIs; however, a `boundedElastic` thread still waits inside `findById`. **Returning `Mono` does not automatically turn internal I/O into non-blocking I/O.**

Similarly:

```java
CompletableFuture.supplyAsync(
    () -> blockingRepository.findById(id), blockingExecutor
);
```

likewise only offloads a blocking call, even though it uses `CompletableFuture`.

### Three Questions to Evaluate an “Async API”

1. **Which call actually sends CQL and receives results?** Spring's sync API, `CqlSession.executeAsync`, or Reactive Cassandra?
2. **While waiting on network/replicas, is any application thread blocked on `get/join/block` or inside a sync repository?**
3. **At 1,000 concurrent requests, is the bottleneck worker threads, in-flight driver requests, queue capacity, or all of them?**

Answer with call graphs and metrics, never from class names or the word `Async`.

## 3. Thread Diagrams: @Async Differs from executeAsync

### 3.1. An @Async Method Calling a Synchronous Repository

```mermaid
sequenceDiagram
    participant HTTP as HTTP thread
    participant Exec as @Async executor thread
    participant Repo as Blocking repository
    participant DB as Cassandra

    HTTP->>Exec: submit getJob(id)
    HTTP-->>HTTP: return Future, release HTTP thread
    Exec->>Repo: repository.findById(id)
    Repo->>DB: Send query
    Note over Exec,DB: Executor thread waits for response
    DB-->>Repo: Rows or error
    Repo-->>Exec: Entity / Optional
    Exec-->>HTTP: Complete Future
```

An executor capped at **16 threads** cannot handle hundreds of simultaneously blocked calls without queuing or rejecting. `@Async` can improve HTTP-layer responsiveness and isolation, yet it still consumes a worker thread for the entire I/O wait.

### 3.2. Driver executeAsync

```mermaid
sequenceDiagram
    participant HTTP as Request/caller
    participant Driver as Java Driver
    participant IO as Driver I/O pipeline
    participant DB as Cassandra

    HTTP->>Driver: session.executeAsync(statement)
    Driver->>IO: Send request without waiting synchronously
    Driver-->>HTTP: CompletionStage<AsyncResultSet>
    Note over HTTP,DB: No dedicated worker thread merely waiting on RTT
    IO->>DB: CQL request
    DB-->>IO: Rows / error
    IO->>Driver: Complete stage
    Driver-->>HTTP: Completion callback
```

The difference: **awaiting results via continuation**, instead of holding an application thread asleep/blocked per request.

Still, non-blocking **does not mean zero threads**: the driver uses event-loop/I/O threads, timers, and callback execution threads; JSON serialization, mapping, authorization, and business logic still consume CPU. If callbacks perform blocking work, they stall those exact critical threads.

## 4. Preparing CQL Schema and Simple Entity for Practice

The table is designed to read **one job by ID**, avoiding cluster-wide scans:

```sql
-- RF=1 is strictly for a single-node lab environment, DC=dc1.
CREATE KEYSPACE IF NOT EXISTS learning
WITH replication = {
  'class': 'NetworkTopologyStrategy',
  'dc1': 1
};

CREATE TABLE IF NOT EXISTS learning.job_status_by_id (
    job_id uuid PRIMARY KEY,
    status text,
    updated_at timestamp
);
```

Sample data:

```sql
INSERT INTO learning.job_status_by_id (
    job_id, status, updated_at
) VALUES (
    11111111-1111-1111-1111-111111111111,
    'COMPLETED',
    '2026-11-25T09:00:00.000Z'
);

SELECT job_id, status, updated_at
FROM learning.job_status_by_id
WHERE job_id = 11111111-1111-1111-1111-111111111111;
```

Characteristics:

- `job_id` is the **partition key**; each `WHERE job_id=?` query targets one partition.
- `status` is a regular column; `updated_at` is CQL `timestamp`, mapped to Java `Instant`.
- `SELECT` supplies the full partition key; no `ALLOW FILTERING` needed.
- In multi-tenant production, design identifiers and enforce **tenant authorization**. Knowing a UUID does not grant access; if tenant-scoped queries are needed, design a composite partition key or query-specific table.
- RF/CL are configured separately. Never treat an RF=1 lab as a fault-tolerance test for an RF=3 cluster.

### 4.1. Entity Mapping for Blocking Repository

```java
package com.example.jobs.domain;

import java.time.Instant;
import java.util.UUID;

import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("job_status_by_id")
public class JobStatus {

    @PrimaryKey("job_id")
    private UUID jobId;

    private String status;

    @Column("updated_at")
    private Instant updatedAt;

    protected JobStatus() {
    }

    public UUID getJobId() { return jobId; }
    public String getStatus() { return status; }
    public Instant getUpdatedAt() { return updatedAt; }
}
```

A blocking repository:

```java
package com.example.jobs.repository;

import java.util.UUID;
import org.springframework.data.cassandra.repository.CassandraRepository;
import com.example.jobs.domain.JobStatus;

public interface JobStatusRepository
        extends CassandraRepository<JobStatus, UUID> {
}
```

`CassandraRepository` is a synchronous API. `findById` returns `Optional<JobStatus>` and the caller waits for completion. Invoking this repo from another thread **does not make driver access non-blocking**.

### 4.2. Spring Boot Configuration

```yaml
spring:
  cassandra:
    contact-points: 127.0.0.1
    port: 9042
    local-datacenter: dc1
    keyspace-name: learning
    schema-action: NONE
```

`schema-action: NONE` because schemas are provisioned via CQL/migrations. When the app runs in a separate container, `127.0.0.1` refers to the app container, not Cassandra; use a network-reachable hostname. `local-datacenter` must match the actual topology.

## 5. Case A: Direct Synchronous Call

Minimal service:

```java
package com.example.jobs.service;

import java.util.Optional;
import java.util.UUID;

import org.springframework.stereotype.Service;

import com.example.jobs.domain.JobStatus;
import com.example.jobs.repository.JobStatusRepository;

@Service
public class BlockingJobLookup {

    private final JobStatusRepository repository;

    public BlockingJobLookup(JobStatusRepository repository) {
        this.repository = repository;
    }

    public Optional<JobStatus> get(UUID id) {
        return repository.findById(id); // BLOCKS calling thread.
    }
}
```

Call stack:

```text
HTTP thread
  -> BlockingJobLookup.get(id)
    -> JobStatusRepository.findById(id)
      -> synchronous Cassandra access
        -> waits for I/O and response
      <- Optional<JobStatus>
  <- HTTP response
```

For traditional MVC apps with moderate traffic, this **is not necessarily bad design**. It has a straightforward flow and easy debugging. Issues emerge when concurrent waits exceed request thread capacity, when APIs fan out many queries, or when reactive event loops call sync repositories.

**Do not optimize purely out of trendiness.** Choose async/non-blocking when throughput, concurrency, latency, or architecture genuinely warrants it, and measure before/after.

## 6. Case B: @Async Wrapping a Synchronous Repository

### 6.1. Configuring a Dedicated Executor for Blocking Cassandra Calls

A bounded executor prevents blocking Cassandra tasks from exhausting shared pools uncontrollably:

```java
package com.example.jobs.config;

import java.util.concurrent.Executor;
import java.util.concurrent.ThreadPoolExecutor;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.annotation.EnableAsync;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
@EnableAsync
public class BlockingAsyncConfiguration {

    @Bean("blockingCassandraExecutor")
    public Executor blockingCassandraExecutor() {
        ThreadPoolTaskExecutor executor =
            new ThreadPoolTaskExecutor();

        executor.setCorePoolSize(8);
        executor.setMaxPoolSize(16);
        executor.setQueueCapacity(100);
        executor.setThreadNamePrefix("cassandra-blocking-");
        executor.setRejectedExecutionHandler(
            new ThreadPoolExecutor.AbortPolicy()
        );
        executor.initialize();

        return executor;
    }
}
```

Numbers **8/16/100** are illustrative only. In production, size pools and queues from concurrency, RTT, Cassandra resources, and SLAs; monitor **active threads, queue length, and rejected tasks**. Avoid unbounded queues as they mask overload and drive latency steadily upward.

### 6.2. The @Async Method Still Blocks a Worker Thread

```java
package com.example.jobs.service;

import java.util.Optional;
import java.util.UUID;
import java.util.concurrent.CompletableFuture;

import org.springframework.scheduling.annotation.Async;
import org.springframework.stereotype.Service;

import com.example.jobs.domain.JobStatus;
import com.example.jobs.repository.JobStatusRepository;

@Service
public class OffloadedJobLookup {

    private final JobStatusRepository repository;

    public OffloadedJobLookup(JobStatusRepository repository) {
        this.repository = repository;
    }

    @Async("blockingCassandraExecutor")
    public CompletableFuture<Optional<JobStatus>> get(UUID id) {
        Optional<JobStatus> result =
            repository.findById(id); // BLOCKS executor thread.

        return CompletableFuture.completedFuture(result);
    }
}
```

**Accurate observations:**

- The caller invokes the method through a **Spring proxy** and receives a `CompletableFuture` once submitted.
- The worker executor executes `repository.findById` **synchronously**; it stays held until Cassandra responds, errors, or times out.
- `completedFuture(result)` does not make internal I/O async; it simply wraps an **already-fetched value** in a future.
- Exceptions propagate through the future per `@Async` contract; callers must handle failed completions.
- If the task is rejected due to a full queue, that is a **capacity** error; return appropriate busy/backpressure signals rather than queuing unboundedly.

### 6.3. @Async Depends on the Spring Proxy

A classic bug:

```java
@Service
public class WrongSelfInvocation {

    public void handler() {
        getBlockingInBackground(); // Called within the same object.
    }

    @Async("blockingCassandraExecutor")
    public CompletableFuture<Void> getBlockingInBackground() {
        doBlockingDatabaseWork();
        return CompletableFuture.completedFuture(null);
    }

    private void doBlockingDatabaseWork() {
        // Illustrative blocking call.
    }
}
```

With standard proxy-based `@Async` config, internal calls like **`this.getBlockingInBackground()`** bypass the proxy, so the annotation may not apply. The code then blocks the calling thread directly.

Solution: invoke from another bean through the Spring proxy, or establish clean service boundaries; verify proxy/AspectJ behavior if using non-default config. **Never infer from an annotation alone that every call path runs on the executor**.

### 6.4. When Is @Async Useful?

- Offloading long blocking work off HTTP request threads in MVC applications.
- Isolating a sync library lacking an async API onto a **dedicated executor**.
- Moving **bounded** workloads to background processing where unlimited throughput is not expected.
- Incremental legacy migration before replacing the persistence layer.

Still, `@Async` **does not solve underlying I/O thread consumption**. If database latency climbs, worker threads stay pinned longer, queues grow, tasks reject, and p99 degrades.

## 7. How Does @Async Differ from CompletableFuture.supplyAsync?

Another pattern often labeled “async”:

```java
public CompletableFuture<Optional<JobStatus>> getAsync(UUID id) {
    return CompletableFuture.supplyAsync(
        () -> repository.findById(id),
        blockingExecutor
    );
}
```

It shares one trait with `@Async`: **both execute a blocking call on an executor thread**. Key differences:

| Criterion | `@Async` | `CompletableFuture.supplyAsync` |
| --- | --- | --- |
| Who dispatches the task? | Spring AOP/proxy when invoked through proxy. | Method calls Java API directly. |
| Executor | Declared via `@Async("...")` or default config. | Should pass `Executor` explicitly. |
| Self-invocation issue | Present with proxy-based `@Async`. | No proxy issue, since it submits directly. |
| Thread-local context | Does not automatically preserve Security/MDC/transaction context. | Also does not preserve automatically. |
| Sync Cassandra call inside | Still blocks worker thread. | Still blocks worker thread. |
| When suitable | Spring-managed service/task boundaries. | Direct Java orchestration with an isolated executor. |

**Avoid calling `CompletableFuture.supplyAsync(...)` without an executor** for bulk blocking Cassandra calls, as it defaults to the common pool (per API conditions) and contends with other work. Whenever offloading blocking calls, enforce an explicit **concurrency budget**.

## 8. Case C: True Java Driver executeAsync

Java Driver 4.x provides:

```java
CompletionStage<AsyncResultSet> stage =
    session.executeAsync(boundStatement);
```

Here `CompletionStage` represents the future result. While awaiting Cassandra's response, the application **does not** pin a dedicated thread blocking on `ResultSet`.

### 8.1. DTO and Single-Row Read Gateway

DTO:

```java
package com.example.jobs.dto;

import java.time.Instant;
import java.util.UUID;

public record JobView(
    UUID jobId,
    String status,
    Instant updatedAt
) {
}
```

Complete read gateway using a prepared statement:

```java
package com.example.jobs.gateway;

import java.time.Duration;
import java.util.Iterator;
import java.util.Optional;
import java.util.UUID;
import java.util.concurrent.CompletionStage;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.AsyncResultSet;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;

import com.example.jobs.dto.JobView;

public final class AsyncJobGateway {

    private final CqlSession session;
    private final PreparedStatement findById;

    public AsyncJobGateway(CqlSession session) {
        this.session = session;

        // Prepare synchronously once at initialization.
        // Never re-prepare per HTTP request.
        this.findById = session.prepare(
            "SELECT job_id, status, updated_at " +
            "FROM learning.job_status_by_id WHERE job_id = ?"
        );
    }

    public CompletionStage<Optional<JobView>> find(UUID id) {
        if (id == null) {
            throw new IllegalArgumentException("jobId is required");
        }

        BoundStatement statement = findById.bind(id)
            .setConsistencyLevel(
                DefaultConsistencyLevel.LOCAL_QUORUM)
            .setTimeout(Duration.ofSeconds(2))
            .setIdempotent(true);

        return session.executeAsync(statement).thenApply(result -> {
            Iterator<Row> rows = result.currentPage().iterator();

            if (!rows.hasNext()) {
                return Optional.<JobView>empty();
            }

            Row row = rows.next();

            return Optional.of(new JobView(
                row.getUuid("job_id"),
                row.getString("status"),
                row.getInstant("updated_at")
            ));
        });
    }
}
```

Step-by-step analysis:

1. `session.prepare(...)` runs **once when creating the gateway**; the example does not claim bean initialization is 100% async. If runtime preparation is needed, `prepareAsync(...)` exists, requiring cache and lifecycle management.
2. `bind(id)` builds a typed statement; the query supplies the full **partition key** with no `ALLOW FILTERING`.
3. `executeAsync(...)` transitions to **asynchronous I/O**; the method returns `CompletionStage` without waiting on the network.
4. `thenApply(...)` maps **one small row** at low CPU cost; it performs no file I/O, blocking HTTP, or `Thread.sleep` inside the callback.
5. The query looks up one row by primary key, so checking only the current page suffices; there is no intent to read thousands of rows.
6. `LOCAL_QUORUM` is an example CL. In an RF=1 lab, local quorum = 1; production must pick CL matching RF/topology and consistency needs.
7. `setIdempotent(true)` applies here to a side-effect-free **SELECT**. Never blindly copy this flag onto CQL counter increments or LWTs with different semantics.
8. `setTimeout(...)` caps wait time per driver policy; it does not guarantee writes roll back if another method performs async writes.

**Key point:** This gateway **never calls `.get()`, `.join()`, or `.block()`** before returning `CompletionStage`.

### 8.2. Propagating Errors Through CompletionStage

Client/service example:

```java
CompletionStage<Optional<JobView>> stage = gateway.find(jobId);

CompletionStage<String> message =
    stage.thenApply(opt -> opt
        .map(job -> "status=" + job.status())
        .orElse("not found")
    );

CompletionStage<String> reported =
    message.whenComplete((value, error) -> {
        if (error != null) {
            // Log exception type + correlation ID; never log PII.
        }
    });
```

`whenComplete(...)` **observes** results/errors; it never converts Cassandra errors into “not found”. `Optional.empty()` solely represents a query that **succeeded with zero rows**; timeouts and unavailable errors must be handled separately.

Exceptions inside callbacks cause downstream stages to fail. When observed via `CompletableFuture.join()` in tests or blocking adapters, failures may arrive wrapped in `CompletionException`; unwrap causes and handle per contract.

### 8.3. Spring MVC Returning Futures Without @Async

In Spring MVC, a controller can return a `CompletableFuture` so MVC's async request processing handles completion:

```java
package com.example.jobs.api;

import java.util.UUID;
import java.util.concurrent.CompletableFuture;

import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import com.example.jobs.dto.JobView;
import com.example.jobs.gateway.AsyncJobGateway;

@RestController
@RequestMapping("/jobs")
public class JobController {

    private final AsyncJobGateway gateway;

    public JobController(AsyncJobGateway gateway) {
        this.gateway = gateway;
    }

    @GetMapping("/{id}")
    public CompletableFuture<ResponseEntity<JobView>> get(
            @PathVariable UUID id) {

        return gateway.find(id)
            .thenApply(ResponseEntity::of)
            .toCompletableFuture();
    }
}
```

`ResponseEntity.of(Optional)` returns `200` when present and `404` when the query succeeded with no row. If the driver returns a timeout/unavailable error, the failed stage must route through controller **error handling**, never turning into 404.

**There is no `@Async` in either the controller or gateway.** This is a true asynchronous query path through the Java Driver returning a future to Spring MVC. Still, framework request serialization and response handling consume CPU/threads; “non-blocking Cassandra I/O” never means zero threads anywhere in the process.

## 9. Ways Developers Accidentally Destroy executeAsync Benefits

### 9.1. Calling join Immediately in the Service

```java
// ANTI-PATTERN: immediately turns an async stage into a blocking wait.
AsyncResultSet result = session.executeAsync(statement)
    .toCompletableFuture()
    .join();
```

Despite calling `executeAsync`, the calling thread **waits until the stage completes**. On a request path, performance reverts to a synchronous call plus added complexity.

Replace with **composition**:

```java
return session.executeAsync(statement)
    .thenApply(this::mapSmallResult);
```

`mapSmallResult` is a hypothetical helper quickly reading/mapping the current page. When chaining dependent operations, use `thenCompose` instead of calling `join` inside callbacks.

### 9.2. Calling Future.get() on the Request Thread

```java
// Similar ANTI-PATTERN:
AsyncResultSet result = session.executeAsync(statement)
    .toCompletableFuture()
    .get();
```

`get()` is a blocking wait. Never call it inside controllers or event loops just “to grab a Row easily”. At a synchronous batch/script boundary, waiting may be fine, yet call it what it is: **blocking at the boundary**, never end-to-end non-blocking.

### 9.3. Blocking Inside a Completion Callback

```java
// ANTI-PATTERN: callback may execute on a driver/completion thread.
return session.executeAsync(statement)
    .thenApply(result -> {
        try {
            Thread.sleep(1000); // Deliberately blocking completion thread: WRONG.
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException(ex);
        }
        return result;
    });
```

This snippet deliberately illustrates an **anti-pattern**, not a solution: **never run blocking operations in callbacks**. A `thenApply` callback does not automatically run on a separate executor; it can run on the completing thread or the calling thread if already complete.

When a heavy transform genuinely needs CPU:

```java
return session.executeAsync(statement)
    .thenApplyAsync(
        this::heavyCpuTransform,
        boundedCpuExecutor
    );
```

`boundedCpuExecutor` is a separately bounded executor and `heavyCpuTransform` is an illustrative helper. Separating CPU work keeps I/O threads unblocked, though queues and backpressure must still be bounded.

### 9.4. Putting @Async on a Method That Already Calls executeAsync

```java
@Async("blockingCassandraExecutor")
public CompletableFuture<Optional<JobView>> find(UUID id) {
    return gateway.find(id).toCompletableFuture();
}
```

This usually just adds an extra executor dispatch even though the gateway already uses driver async. It **does not make I/O “more async”** and adds context-switching overhead. Only add `@Async` for clear reasons like isolating other blocking/CPU work or specific boundaries.

### 9.5. Wrapping a Future Inside Another Future

```java
// No need for supplyAsync just to wait on an already-async stage:
CompletableFuture<Optional<JobView>> awkward =
    CompletableFuture.supplyAsync(
        () -> gateway.find(id).toCompletableFuture().join(),
        blockingExecutor
    );
```

This pins **a worker thread solely to join** an async API's result, forfeiting all benefits. Return the stage directly or compose with `thenApply`/`thenCompose`.

## 10. Composition: Dependent Queries vs. Independent Queries

### 10.1. Two Dependent Queries with thenCompose

Suppose you look up a job and then fetch further details based on the result (hypothetical helpers):

```java
CompletionStage<JobDetails> result = gateway.find(id)
    .thenCompose(opt -> {
        if (opt.isEmpty()) {
            return CompletableFuture.failedFuture(
                new JobNotFoundException(id)
            );
        }
        return detailsGateway.fetch(opt.get().jobId());
    });
```

Here:

- `gateway.find` returns a non-blocking stage.
- `detailsGateway.fetch` must also return a non-blocking stage to preserve non-blocking flow.
- `thenCompose` **flattens** the inner stage. Using `thenApply` to produce `CompletionStage<CompletionStage<T>>` is rarely desired.
- `JobDetails`, `JobNotFoundException`, and `detailsGateway` are illustrative types/helpers to define in real code.
- Even when composed cleanly, both queries still incur **additive latency** because the second depends on the first's output.

### 10.2. Two Independent Queries Can Run Concurrently

```java
CompletionStage<Optional<JobView>> a = gateway.find(jobA);
CompletionStage<Optional<JobView>> b = gateway.find(jobB);

CompletionStage<DashboardPair> pair =
    a.thenCombine(b, (left, right) ->
        new DashboardPair(left, right)
    );
```

`DashboardPair` is an illustrative DTO. Both I/O calls are dispatched before joining results via `thenCombine`, without dedicating a worker thread to await each query.

**Do not equate this with “firing unlimited requests”.** With 10,000 job IDs, firing 10,000 concurrent queries can overwhelm driver, coordinator, or replica capacity. Enforce in-flight, queue, and deadline limits even with true async.

### 10.3. When Result Order Must Be Preserved

Parallel queries can complete **out of input order**. If an API requires original ordering, track indexes or use operators/collections with explicit ordering guarantees rather than relying on callback completion order.

## 11. Async Pagination: currentPage Does Not Mean All Results

Querying a partition can return more than one fetch page. With Java Driver 4.x:

```java
CompletionStage<AsyncResultSet> first =
    session.executeAsync(statement);

CompletionStage<AsyncResultSet> second =
    first.thenCompose(result -> {
        if (result.hasMorePages()) {
            return result.fetchNextPage();
        }
        return CompletableFuture.completedFuture(result);
    });
```

This illustrates **fetching the next page**, not a complete full-result collector: you must consume `currentPage()` before advancing, or rows will be skipped.

### 11.1. Collecting Up to N Rows with Async Paging

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.AsyncResultSet;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.Row;

public final class AsyncPageCollector {

    private AsyncPageCollector() {
    }

    public static CompletionStage<List<String>> collectStatuses(
            AsyncResultSet page, List<String> collected, int limit) {

        for (Row row : page.currentPage()) {
            if (collected.size() >= limit) {
                break;
            }
            collected.add(row.getString("status"));
        }

        if (collected.size() >= limit || !page.hasMorePages()) {
            return CompletableFuture.completedFuture(
                List.copyOf(collected)
            );
        }

        return page.fetchNextPage().thenCompose(next ->
            collectStatuses(next, collected, limit)
        );
    }

    public static CompletionStage<List<String>> load(
            CqlSession session, BoundStatement statement, int limit) {

        if (limit <= 0 || limit > 500) {
            throw new IllegalArgumentException("Invalid limit");
        }

        return session.executeAsync(statement)
            .thenCompose(first ->
                collectStatuses(first, new ArrayList<>(), limit)
            );
    }
}
```

This demonstrates **retaining at most 500 values in RAM** per application limit. In real code, invoke on queries selecting the `status` column and keep data scoped per call; `collected` is mutated sequentially across the page-fetch chain, never shared across requests. This is not a “complete HTTP pagination utility”: it drops remaining rows if stopping mid-page and **does not** emit an application paging state.

Understand clearly:

- `setPageSize(25)` hints row count **per fetch**, not a total query row cap.
- CQL `LIMIT 100` caps the **entire query**.
- `fetchNextPage` returns `CompletionStage`; no `join` needed.
- `currentPage()` holds only the current page; never treat one page's `Iterable<Row>` as the entire dataset.
- When building HTTP cursors with driver paging state, handle mid-page positions carefully, keep the **exact same statement/bind values**, sign/protect tokens, and prevent client tampering.
- For “continue from last event” APIs, keyset cursors using the **full clustering key** may fit better, though they still do not form an immutable snapshot.
- For very large datasets, **stream pages with backpressure** instead of collecting an entire partition into one list.

### 11.2. Async Does Not Fix Missing Partition Keys

Changing:

```sql
SELECT status FROM learning.job_status_by_id;
```

from `execute` to `executeAsync` does not make it a better query. Scanning across partitions still loads the cluster heavily; async changes only how the **application awaits results**.

For time-series tables, define explicit partitions/buckets, use equality on partition keys, bound clustering ranges, and size pages wisely. Never add `ALLOW FILTERING` just to make code “run async”.

## 12. Case D: ReactiveCassandraRepository and WebFlux

Spring Data Cassandra provides Reactive Repository/Template paths for reactive stacks. The API difference is visible right away:

```java
// Synchronous repository:
Optional<JobStatus> job = blockingRepo.findById(id);

// Reactive repository:
Mono<JobStatus> jobMono = reactiveRepo.findById(id);
```

`Mono` does not mean “already done”; it represents a lazy/subscribable pipeline. When backed by true **Reactive Cassandra**, Cassandra I/O executes asynchronously rather than calling a sync repository on a worker thread.

### 12.1. Separate Dependency for the Reactive Stack

Gradle example:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-data-cassandra-reactive'
    implementation 'org.springframework.boot:spring-boot-starter-webflux'
}
```

Treat this as an **application variant** for learning Reactive Cassandra rather than enabling both blocking and reactive starters unnecessarily. Mixed projects may exist, but you must know which path uses which API.

### 12.2. Reactive Repository and Service

```java
package com.example.jobs.reactive;

import java.util.UUID;
import org.springframework.data.cassandra.repository.ReactiveCassandraRepository;
import com.example.jobs.domain.JobStatus;

public interface ReactiveJobStatusRepository
        extends ReactiveCassandraRepository<JobStatus, UUID> {
}
```

```java
package com.example.jobs.reactive;

import java.util.UUID;
import org.springframework.stereotype.Service;
import reactor.core.publisher.Mono;

import com.example.jobs.domain.JobStatus;

@Service
public class ReactiveJobLookup {

    private final ReactiveJobStatusRepository repository;

    public ReactiveJobLookup(ReactiveJobStatusRepository repository) {
        this.repository = repository;
    }

    public Mono<JobStatus> get(UUID id) {
        // No block(), get(), or join() here.
        return repository.findById(id);
    }
}
```

### 12.3. WebFlux Controller Without block()

```java
package com.example.jobs.reactive;

import java.util.UUID;

import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import reactor.core.publisher.Mono;

import com.example.jobs.domain.JobStatus;

@RestController
@RequestMapping("/reactive/jobs")
public class ReactiveJobController {

    private final ReactiveJobLookup lookup;

    public ReactiveJobController(ReactiveJobLookup lookup) {
        this.lookup = lookup;
    }

    @GetMapping("/{id}")
    public Mono<ResponseEntity<JobStatus>> get(
            @PathVariable UUID id) {

        return lookup.get(id)
            .map(ResponseEntity::ok)
            .defaultIfEmpty(ResponseEntity.notFound().build());
    }
}
```

The request handler **returns the publisher**; the framework subscribes and handles completion/errors. Never call:

```java
// ANTI-PATTERN in WebFlux flows:
JobStatus job = reactiveRepo.findById(id).block();
```

`block()` turns a reactive flow back into blocking, stalling event loops or triggering framework warnings/rejections. Never call `block()` just “to get the object” in a reactive controller.

### 12.4. Reactor Wrappers Around Blocking Repositories Remain Blocking I/O

```java
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

Mono<JobStatus> wrapped = Mono.fromCallable(() ->
        blockingRepo.findById(id).orElse(null)
    )
    .subscribeOn(Schedulers.boundedElastic());
```

This is an acceptable **offloading** technique when legacy code lacks a non-blocking API. It differs from `ReactiveCassandraRepository`: a thread in `boundedElastic` still blocks waiting on Cassandra. If kept long-term, monitor saturation/queues, cap concurrency, and plan migration or workload isolation.

### 12.5. Bridging CompletionStage -> Reactor Without Blocking

Given `AsyncJobGateway.find(id)`, adapt it into a `Mono`:

```java
import reactor.core.publisher.Mono;

Mono<JobView> jobMono = Mono
    .fromCompletionStage(() -> gateway.find(id))
    .flatMap(optional -> Mono.justOrEmpty(optional));
```

Because the supplier is invoked per subscription, this pipeline is **lazy**. The gateway returns a non-blocking `CompletionStage`. By contrast, `Mono.fromFuture(CompletableFuture.supplyAsync(() -> blockingRepo.findById(...)))` remains **blocking offload** underneath; the wrapper type never changes Cassandra I/O mechanics.

### 12.6. Backpressure and Concurrency in Reactor

Given a list of IDs, bound in-flight queries:

```java
import java.util.UUID;
import reactor.core.publisher.Flux;

Flux<JobStatus> jobs = Flux.fromIterable(jobIds)
    .flatMap(id -> reactiveRepo.findById(id), 8);
```

`8` is an **illustrative concurrency limit**, not a universal recommendation for every cluster.

- `flatMap` allows queries to finish **out of input order**.
- `flatMapSequential` preserves emission order by buffering early completions.
- `concatMap` preserves order sequentially at potentially lower throughput.
- Publisher-level backpressure does not replace **request concurrency caps**, fetch page sizes, query limits, and memory budgets.
- Never enable unbounded `onBackpressureBuffer()` to cope with overload; it merely shifts overload from Cassandra into JVM RAM.

## 13. Thread Pools, In-Flight Requests, and Queues: Limits Do Not Vanish

### 13.1. @Async with Blocking Repositories Has a Waiting Factor

Suppose Cassandra averages `250 ms` per request and the system receives `120 requests/sec`. By Little's Law in steady state:

\[
L \approx \lambda \times W
\]

where:

- `L`: average number of concurrent operations in the system.
- `λ`: steady-state arrival/completion throughput (requests/sec).
- `W`: average residence time per operation in the pipeline segment (seconds).

With the illustrative numbers: `120 × 0.25 ≈ 30` concurrent operations waiting on I/O. With only **16 worker threads** where each task blocks for the whole query, the thread pool cannot hold all 30 waiting operations simultaneously; queues grow whenever arrival rates exceed capacity.

This is **not** proof that a 30-thread pool is “enough for production”. You must still account for tail latency, CPU mapping, network, retries, bursts, and server limits.

### 13.2. Async Driver Handles the Same I/O with Different Thread Ownership

With `executeAsync`, 30 in-flight requests can be tracked by the driver without pinning 30 application worker threads just to wait. However:

- Coordinators and replicas still have to **process 30 requests**.
- The driver still has limits on in-flight requests, connections, stream IDs, timeouts, and response memory.
- Result mapping and serialization still consume CPU.
- Launching 10,000 concurrent requests with a non-blocking client does not magically give the cluster 10,000× capacity.
- Every follow-up page fetch adds network round-trips that must be throttled.

**Non-blocking saves resources at the waiting layer**, it does not make system-wide resources free.

### 13.3. Comparing Behavior When Latency Spikes

| Phenomenon | `@Async + blocking repository` | `executeAsync / Reactive Cassandra` |
| --- | --- | --- |
| Cassandra RTT jumps from 100 ms to 1 s | Worker threads stay pinned longer; queues swell. | In-flight stages live longer; waiting app threads do not grow linearly with pending requests. |
| API fans out 20 independent queries | Needs enough worker threads for parallel blocking calls. | Composes many async requests, yet still needs an in-flight cap. |
| Very large result sets | Worker threads stay blocked during sync page fetches. | Pages can fetch asynchronously; still requires bounded buffers and CPU. |
| Driver/cluster overloaded | Tasks queue up or reject. | Driver/cluster throttles, rejects, or times out. |
| Callback calls `Thread.sleep` | Blocks executor/continuation thread. | Can stall completion threads or event loops dangerously. |
| API handles only a few queries/sec | Sync path may be simpler and sufficient. | Async does not reduce network RTT or business latency by default. |

Never use thread count as the sole KPI. Compare **completed requests/s, p95/p99 latency, error rates, saturation, and Cassandra-side load**.

## 14. Bounding In-Flight Requests with executeAsync

Even without blocking threads, applications need a **concurrency budget**. A simple approach rejects early when too many queries remain incomplete.

### 14.1. Non-Blocking Semaphore Example

```java
package com.example.jobs.gateway;

import java.time.Duration;
import java.util.UUID;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.Semaphore;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.AsyncResultSet;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;

public final class LimitedAsyncGateway {

    private final CqlSession session;
    private final PreparedStatement query;
    private final Semaphore permits = new Semaphore(32);

    public LimitedAsyncGateway(CqlSession session) {
        this.session = session;
        this.query = session.prepare(
            "SELECT job_id, status, updated_at " +
            "FROM learning.job_status_by_id WHERE job_id = ?"
        );
    }

    public CompletionStage<AsyncResultSet> read(UUID jobId) {
        if (jobId == null) {
            throw new IllegalArgumentException("jobId is required");
        }

        // Never call permits.acquire(): acquire() can block.
        if (!permits.tryAcquire()) {
            return CompletableFuture.failedFuture(
                new RejectedExecutionException(
                    "Too many Cassandra requests in flight"
                )
            );
        }

        try {
            BoundStatement statement = query.bind(jobId)
                .setTimeout(Duration.ofSeconds(2))
                .setIdempotent(true);

            return session.executeAsync(statement)
                .whenComplete((value, error) -> permits.release());
        } catch (RuntimeException ex) {
            // Ensure no permit leak if executeAsync throws synchronously.
            permits.release();
            return CompletableFuture.failedFuture(ex);
        }
    }
}
```

**Meaning:** `tryAcquire()` does not wait; when 32 requests are already in flight, callers receive a failed stage. `whenComplete(...)` releases the permit on both success and failure.

This cap is **local to one gateway/JVM instance**, not a global cap across 100 pods. Distributed systems also need rate limiting, quotas, capacity planning, and cluster-wide load monitoring.

### 14.2. Production Hardening Checklist

- `32` is illustrative; benchmark against p95/p99, driver pools, and replica capacity.
- Separate overload/rejections from not-found; return `429` or `503` per API contract.
- Ensure every request **releases its permit exactly once**, including on cancellation/exception; test error paths.
- `whenComplete` above only releases a permit at tiny cost; never run blocking work inside it.
- If callers cancel a stage after the request was sent, **never assume Cassandra stopped the query**; track lifecycle and still-executing requests.
- Avoid holding locks or semaphore permits across unrelated non-query work.
- In reactive code, use operator concurrency bounds (e.g., `flatMap(..., 8)`) and ingress queues/backpressure.

### 14.3. Bounded Queue vs. Fail Fast?

When limits are hit frequently:

- **Short/bounded queues** absorb minor bursts, yet add wait time and risk deadline expiry.
- **Fail fast** signals high load and shields downstream, requiring client backoff/retries.
- **Per-tenant rate limiting** prevents one tenant from starving others.
- **Bulkheads** isolate critical reads (status lookups) from background work (exports/scans).

Never enlarge queues just to lower logged errors: long queues slow every request and trigger retry storms.

## 15. Timeouts: Async Does Not Eliminate Uncertain State

### 15.1. Multiple Deadlines Exist

```mermaid
flowchart LR
    A["HTTP request timeout"] --> B["Service deadline"]
    B --> C["Driver request timeout"]
    C --> D["Coordinator/replica timeout"]
    D --> E["ACK / result / error"]
```

A request can expire at the HTTP gateway before the driver returns, or expire at the driver before Cassandra finishes. Applications must **budget end-to-end**, never retrying repeatedly past the user's overall deadline.

| Layer | Example | Key Reminder |
| --- | --- | --- |
| HTTP/gateway | 5 seconds | Client may drop while Cassandra already received CQL. |
| Service timeout | 4 seconds | Covers validation, queries, mapping, retries, serialization. |
| Driver timeout | `setTimeout(Duration.ofSeconds(2))` | Stops waiting per driver policy; not transactional rollback. |
| Server-side read/write timeout | Depends on Cassandra config/workload | Replicas/coordinators could not satisfy conditions in time. |
| Reactive operator timeout | `Mono.timeout(Duration)` | Cancels downstream subscription; **does not guarantee cancelling sent Cassandra mutations**. |

Durations in the table merely illustrate budgeting, not default configs or recommended SLAs for all apps.

### 15.2. SELECT Timeout Differs from “Not Found”

With `AsyncJobGateway.find(id)`:

- Query succeeds, no row → `Optional.empty()` or `Mono.empty()`.
- Query fails with timeout/unavailable → failed stage/Publisher; never turn into empty and return 404.
- Invalid input ID → validation error.
- Unauthorized access to ID → authorization error, independent of whether the row exists.

Avoid:

```java
// ANTI-PATTERN: disguising infrastructure failures as missing data.
return gateway.find(jobId)
    .exceptionally(error -> Optional.empty());
```

This blurs timeouts with not-found, causing dashboards to claim jobs “do not exist” during Cassandra overload.

### 15.3. Async Write Timeout: Uncertain Outcome

Suppose a service invokes:

```java
CompletionStage<AsyncResultSet> write =
    session.executeAsync(updateBoundStatement);
```

If the stage fails with `WriteTimeoutException` or a dropped connection, you cannot infer that the mutation **was not written**. Some replicas may already have persisted it; failure can surface after dispatch.

Considerations:

1. Use a stable **business operation ID** when writing.
2. Verify whether the statement is genuinely **idempotent**.
3. On unknown outcomes, read back or reconcile per consistency policy.
4. Apply bounded retries/backoff within deadlines for specific errors.
5. Never blindly retry `total = total + 1` counters; counter increments are non-idempotent.
6. With LWT `IF version = ?`, separate `[applied]=false` (conflict) from timeouts (uncertain).

**Non-blocking I/O only changes how you wait**, not Cassandra write semantics.

### 15.4. Cancellation Is Not Rollback

Calling `CompletableFuture.cancel(true)`, cancelling a `Mono`, or disconnecting an HTTP client stops **waiting/delivering results** at the app layer. It does not guarantee a mutation sent to Cassandra is retracted.

For side-effecting operations, build **reconciliation** or idempotent command models; never treat cancellation as a transaction mechanism.

## 16. Exception Handling and Consistent Error Responses

### 16.1. CompletableFuture and CompletionException

As results flow through `CompletionStage`, callers may observe `CompletionException` wrapping the root cause when calling `join` or when callbacks fail.

Handling pattern:

```java
CompletionStage<Optional<JobView>> stage =
    gateway.find(jobId);

return stage.whenComplete((value, failure) -> {
    if (failure != null) {
        // Record metrics/traces; unwrap cause when needed.
        // Never turn failures into Optional.empty().
    }
});
```

This example **observes failures** without mapping HTTP status codes. Controllers can use exception handlers/controller advice to translate timeouts, unavailable errors, invalid queries, and CAS conflicts into appropriate status codes.

### 16.2. Separating Error Categories

| Result | Meaning | Suggested App Response |
| --- | --- | --- |
| `Optional.empty()` after successful query | No data matches the key/query. | `404` if resource absence per contract. |
| Driver read timeout | Failed to retrieve result in time. | `503`/`504` per API boundary, with retry policy. |
| Driver unavailable | Insufficient replicas for CL. | Infrastructure/availability error; never map to 404. |
| `InvalidQueryException` | Broken CQL/schema/bind types. | Fix code/config; do not retry verbatim. |
| `[applied] = false` on LWT | Write precondition unmet. | `409`/`412` per optimistic concurrency contract. |
| Write timeout | Mutation may have applied; state uncertain. | Readback/idempotency/reconciliation. |
| Executor queue rejection (`@Async`) | Blocking offload pool overloaded. | Throttle/fail-fast/bulkhead; never call blocking repo on event loop as a “fix”. |
| Concurrency permit rejection | Too many in-flight async requests. | Clear overload response or bounded queue. |

Exact HTTP codes depend on gateway and product policies; the table gives **classification guidance**, not rigid status mandates.

### 16.3. Never Use Default onErrorResume to Swallow All Errors

```java
// ANTI-PATTERN: turns every Cassandra error into "job missing".
return reactiveRepo.findById(id)
    .onErrorResume(error -> Mono.empty());
```

When fallbacks are needed, match **specific error branches**, emit metrics, and keep contracts explicit: a fallback cache may serve stale data labeled stale, never silently pretending to be quorum-fresh state.

## 17. Cross-Thread Context: MDC, Security, and Transactions

### 17.1. @Async Switches Threads; ThreadLocals Do Not Follow Automatically

In Spring, certain contexts such as:

- MDC/logging correlation IDs.
- `SecurityContextHolder` under thread-local strategies.
- Request-scoped data.
- `TransactionSynchronizationManager` and thread-bound resources.

attach to the **calling thread**. When `@Async` switches to an executor thread, they are not automatically inherited safely across all setups.

Worse, if a shared pool copies context manually without cleanup, **one request's tenant/correlation ID can leak into the next request**.

Principles:

1. Pass critical business data (tenant ID, request ID, auth decisions, version) as **explicit parameters** whenever possible.
2. Use `TaskDecorator` or tested context-propagation mechanisms when copying logging/security context.
3. Always restore/clear context after task completion to prevent leaks across thread reuse.
4. Never rely on `@Async` inheriting transactions or Spring Security principals automatically.
5. Cassandra does not gain multi-partition ACID transactions just because an app has `@Transactional`; async boundaries certainly do not carry thread-bound transaction scopes.

### 17.2. CompletionStage Does Not Guarantee Same-Thread Execution Either

A `thenApply` callback can run on the stage-completing thread or another thread depending on completion state. Never assume thread-local MDC/Security remains intact inside callbacks.

Reactor offers **Reactor Context** traveling with subscribers, yet not every `ThreadLocal` automatically appears inside every operator. Use proper context propagation, test tracing/security, and never use `ThreadLocal` as the source of truth for tenant authorization.

### 17.3. Security Never Relies on Future Types

`executeAsync` does not replace authorization. Before querying:

- Verify the caller is authorized for the job/tenant.
- Bind full partition keys rather than querying globally and filtering tenants in Java.
- Bound per-user ID counts and fan-out.
- Redact PII in logs/traces.
- Prevent callbacks from reading stale tenant context left by thread reuse.

## 18. Event Loops Must Never Contain Blocking Business Code

Non-blocking Cassandra access is only part of the pipeline. The following still stall event loops or completion threads:

| Activity | Risk | Mitigation |
| --- | --- | --- |
| `Thread.sleep(...)` | Blocks thread. | Use async timers/scheduling; never sleep in callbacks. |
| `Files.readAllBytes(...)` on large files | Blocks file I/O and spikes RAM. | Offload to bounded I/O pool or use proper streaming I/O. |
| Synchronous HTTP client calls | Blocks waiting on another network hop. | Use async/reactive HTTP client or temporary bounded offload. |
| Synchronous `repository.findById(...)` | Waits on Cassandra. | Use reactive repo/driver async, or `boundedElastic` as a transition step. |
| `Future.get/join` | Waits on stage, losing non-blocking benefits. | `thenCompose`, `flatMap`, or return stage. |
| `Mono.block()` | Blocks awaiting subscription completion. | Compose Publishers. |
| Heavy JSON mapping / large CPU encryption | Ties up event-loop/driver callbacks. | Use dedicated bounded CPU executor/scheduler if truly needed. |
| Long locks / contended `synchronized` | Serialization / mutex contention. | Shrink critical sections, partition state. |

### Isolating Blocking Work in Reactor While Legacy Libraries Remain

```java
Mono<JobStatus> legacy = Mono
    .fromCallable(() ->
        blockingRepo.findById(id).orElse(null)
    )
    .subscribeOn(Schedulers.boundedElastic());
```

This is a valid **transitional measure** provided pool/queue limits are understood and no non-blocking driver path exists yet. Performance still remains bounded by threads allocated for blocking waits.

If a WebFlux controller mixes reactive Cassandra, sync JDBC, sync file I/O, and a sync HTTP client, the endpoint **is not end-to-end non-blocking** even though its signature returns `Mono`.

## 19. Consistency, Partition Keys, and Paging Do Not Change Because of Async

### 19.1. Swapping execute for executeAsync Does Not Alter RF/CL

| Factor | Nature | Does Async Change It? |
| --- | --- | --- |
| RF and replica placement | Topology/keyspace/partition key | **No**. |
| `LOCAL_ONE`/`LOCAL_QUORUM` | Required responsive replicas in local DC | **No**; must configure explicitly. |
| LWT `IF version = ?` | Conditional write / consensus mechanism | **No**; callbacks merely observe `[applied]` and errors. |
| `counter` increments | Non-idempotent mutation | **No**; async retries can still double-count. |
| TTL/tombstones | Value lifetime and read cost | **No**; async only avoids synchronous caller blocking. |
| Partition/clustering keys | Routing and row ordering | **No**. |
| Paging state/keyset cursors | Resuming queries/lists | **No**; still requires proper semantics. |

If **read-after-write** is needed:

```java
return asyncWrite(statement)
    .thenCompose(ignored -> asyncRead(sameKey));
```

Both helpers must genuinely return `CompletionStage`s, with the write stage succeeding before the read starts. Chaining with `thenCompose` is a **necessary condition**, not a substitute for matching write/read CLs, handling timestamp races, and caches. With RF=3 in one DC, `LOCAL_QUORUM` write + `LOCAL_QUORUM` read provides quorum overlap under normal assumptions; multi-DC or lower write CLs behave differently.

### 19.2. Concurrent Writes and Optimistic Locking Still Need Control

Two async writes can race. To prevent lost updates:

- Use version-aware persistence via `@Version` where supported.
- Or CQL LWT `UPDATE ... IF version = ?` and inspect `[applied]`.
- Distinguish conflicts from ambiguous timeouts.
- Never treat `CompletableFuture.allOf` or `Mono.when` as a transaction.
- Across multiple partitions/tables, use idempotency/reconciliation/outbox or proper workflow patterns.

### 19.3. Non-Blocking Does Not Justify Scanning Huge Partitions

Returning a `Flux` for `SELECT *` scanning millions of rows keeps requests alive for a long time, inflating in-flight counts, memory buffers, and replica load. Cassandra tables must still be modeled **around query patterns**, with valid partition keys, clustering ranges, and sensible limits.

When streaming multiple pages, account for client cancellation, timeouts, per-fetch consistency, and data mutating between pages; never promise an immutable snapshot.

## 20. Testing: Proving Whether Threads Are Blocked

### 20.1. Testing That @Async Is Offloading, Not Non-Blocking Driver I/O

Use a mock repository with `CountDownLatch` to pause `findById` inside the test:

```java
// Idea for testing through a Spring-managed @Async proxy:
CountDownLatch entered = new CountDownLatch(1);
CountDownLatch release = new CountDownLatch(1);

when(repository.findById(jobId)).thenAnswer(invocation -> {
    entered.countDown();
    release.await();
    return Optional.empty();
});

CompletableFuture<Optional<JobStatus>> stage =
    offloadedJobLookup.get(jobId);

assertTrue(entered.await(1, TimeUnit.SECONDS));
assertFalse(stage.isDone()); // Worker is blocked waiting inside repo.

release.countDown();
assertTrue(stage.get(2, TimeUnit.SECONDS).isEmpty());
```

This is a **test sketch**: add mock setup, Spring context/proxy, JUnit/Mockito imports, and a `finally` block releasing the latch so failed assertions do not hang tests.

It proves:

1. The caller receives a future before the blocking worker finishes.
2. A worker thread remains pinned at `release.await()`/repository call.
3. Calling `@Async` via self-invocation or `new OffloadedJobLookup` runs blocking directly on the caller; always test through the Spring bean/proxy.

It **does not** prove whether real driver queries are non-blocking; its purpose is exposing the difference between caller async and non-blocking I/O.

### 20.2. Testing Java Driver Async with an Incomplete Stage

Mock `CqlSession.executeAsync` to return an **incomplete** `CompletableFuture<AsyncResultSet>`, then call the gateway:

```java
CompletableFuture<AsyncResultSet> pending =
    new CompletableFuture<>();

when(session.executeAsync(any(BoundStatement.class)))
    .thenReturn(pending);

CompletionStage<Optional<JobView>> result =
    gateway.find(jobId);

// Method returns a stage even before DB data arrives.
assertFalse(result.toCompletableFuture().isDone());

// Complete pending with a mocked AsyncResultSet containing currentPage(),
// and verify result maps properly.
// Or call completeExceptionally(...) to verify error propagation.
```

This is a **test outline**: stub `PreparedStatement.bind` in the constructor, `AsyncResultSet.currentPage`, and row mapping properly. Avoid over-mocking if integration tests against real Cassandra already verify data access.

Also read code to confirm methods never call `join/get`. A fake-stage test proves only that **control flow does not block at the call site**, not real network performance.

### 20.3. Integration Testing Against Real Cassandra

Test at least:

- Primary-key query with row → returns accurate `JobView`.
- Keyed query with missing row → succeeds with empty Optional/Mono.
- Query timeout/unavailable → failed stage/Publisher, **never** converted to empty.
- Concurrent requests → results never mix IDs; prepared statements reused safely.
- Multi-page fetches → zero dropped rows, no blocking waits inside collectors.
- Cancelling subscription/future mid-flight → verify semantics without claiming mutation rollback.
- Read-after-write via async stages → write completes before read starts; RF/CL/replicas match.
- `@Async` invoked via Spring proxy with bounded executor; queue rejections handled.
- Reactive code never calls `block` on event loops.

Use an isolated test keyspace/container/cluster. **Never inject faults on production** to “verify” replica loss scenarios.

### 20.4. Load Testing with a Clear Baseline

A fair comparison keeps constant:

1. Identical CQL, prepared statements, and `SELECT` projections.
2. Identical partition distribution, response sizes, and page sizes.
3. Identical cluster, RF, local DC, CL, data volume, and read/write mix.
4. Identical request-rate profiles (steady + burst) and sufficiently long test runs.
5. Identical timeout/retry policies when comparing backend mechanics.
6. Identical explicitly documented in-flight/concurrency limits.
7. Never compare full scans on one implementation against keyed PK lookups on another.

Measure **p50/p95/p99 latency, successful throughput, timeout/rejection rates, CPU, heap, GC, thread counts, pool queues, driver in-flight counts, and Cassandra coordinator/replica metrics**.

## 21. Production Observability and Diagnostics

### 21.1. Key Metrics

| Metric | `@Async` Blocking Offload | Driver/Reactive Async |
| --- | --- | --- |
| Active worker thread count | Critical; threads stay pinned during sync queries. | Not the primary I/O wait bottleneck if genuinely non-blocking. |
| Executor queue/rejections | Earliest saturation signal. | Still monitor separately if using CPU/offload executors. |
| Pending `CompletionStage` / reactive subscriptions | Present, though doesn't directly reflect worker occupancy. | Critical for tracking in-flight requests. |
| Driver in-flight requests, timeouts | Must measure. | Must measure. |
| Coordinator latency and replica health | Primary driver of Cassandra latency. | Primary driver of Cassandra latency. |
| Application p95/p99 and throughput | Check queue + blocking duration. | Check in-flight budget + completion duration. |
| Event-loop blocked warnings | Not always applicable in MVC. | Crucial to monitor under WebFlux/reactive. |
| Retry count / CL / read timeouts | Essential. | Essential. |

### 21.2. Signs Code Is Still Blocking

- Thread dumps / JFR show many threads parked in synchronous data access or `CompletableFuture.join`.
- `cassandra-blocking-*` executor active threads pinned at max with persistent queues.
- Reactor detects blocking calls on non-blocking schedulers; event-loop p99 spikes alongside heavy CPU callbacks.
- Controller returns `Mono` while call trees contain sync `repository.findById` or sync HTTP/JDBC.
- `executeAsync` appears in source, yet callers immediately invoke `get/join`.
- A `thenApply` callback calls sync libraries like file or HTTP clients.
- Retrying async writes overloads Cassandra; non-blocking I/O still generates server work.

### 21.3. Isolation Sequence

```mermaid
flowchart TD
    A["API slow / threads rising"] --> B{"Sync data access or executeAsync/reactive?"}
    B -->|"Sync"| C{"Uses @Async or boundedElastic?"}
    C -->|"Yes"| D["Measure executor active/queue/rejection<br/>still blocking offload"]
    C -->|"No"| E["Measure blocked request threads<br/>evaluate API migration"]
    B -->|"True Async"| F{"Any get/join/block or blocking callbacks?"}
    F -->|"Yes"| G["Replace with compose/flatMap<br/>or bounded offload"]
    F -->|"No"| H["Measure in-flight, pool/stream IDs,<br/>coordinator/replica, and page size"]
    D --> I["Set limits & load test"]
    E --> I
    G --> I
    H --> I
```

**Never diagnose from thread names alone.** A thread named “async” can still be blocking, while driver event loops can be CPU-starved by mapping. Inspect both stack traces and throughput/latency numbers.

## 22. Anti-Patterns and Replacements

| Anti-Pattern | Why Is It Problematic? | Replacement |
| --- | --- | --- |
| `@Async` on `repository.findById` advertised as non-blocking Cassandra | Worker still waits on I/O. | Label accurately as blocking offload; use `executeAsync` or Reactive Cassandra when non-blocking is needed. |
| `CompletableFuture.completedFuture(repository.findById(id))` without offload | Repository runs **before** future creation; caller blocks. | Use driver async; if sync is forced, offload explicitly with bounds. |
| `supplyAsync(...repo.findById...)` on default common pool | Shared pool blocked by Cassandra, poor isolation. | Dedicated bounded executor or reactive/driver async. |
| `executeAsync(...).join()` right after calling | Caller blocks, losing non-blocking benefits. | Compose with `thenApply`/`thenCompose`. |
| Calling `Thread.sleep`/blocking HTTP inside `thenApply` | Callback can stall I/O/completion threads. | Async client or bounded CPU/I/O executor. |
| `Mono.just(blockingRepo.findById(id))` | Blocking runs **before** publisher creation. | `Mono.fromCallable(...).subscribeOn(boundedElastic())` transitionally, or Reactive Repository. |
| `reactiveRepo.findById(id).block()` in WebFlux | Blocks event loop/caller. | Return `Mono` directly and compose operators. |
| `@Async` self-invocation in the same bean | Bypasses Spring proxy; annotation ignored. | Clean bean boundaries and proxy-aware tests. |
| Unbounded `CompletableFuture.allOf` across 10,000 IDs | Overloads driver/cluster. | Bounded concurrency, queues, backpressure, rate limiting. |
| Unbounded `flatMap` over huge sources | Excessive in-flight fan-out. | `flatMap(mapper, concurrency)` and query/page budgets. |
| Using `onErrorResume(e -> Mono.empty())` for all errors | Turns timeouts into “not found”. | Classify errors; emit domain errors and metrics. |
| Retrying counter writes on timeout like SELECT | Risks double increments. | Idempotency/reconciliation/event-based aggregation. |
| Treating cancel as rollback | Cassandra may already have persisted mutation. | Readback/idempotency by request ID. |
| Growing thread pools to fix wide scan queries | Pins more threads on expensive queries. | Fix partition keys/queries/data models first. |
| Measuring average latency only | p99/queues/timeouts explode during bursts. | Benchmark matching workloads tracking p95/p99/saturation. |

## 23. Practice Exercises and Test Matrix

### Exercise 1 — Identifying Which Thread Is Held

Given three snippets:

```java
// A
Optional<JobStatus> a = blockingRepo.findById(id);

// B
@Async("blockingCassandraExecutor")
CompletableFuture<Optional<JobStatus>> get(UUID id) {
    return CompletableFuture.completedFuture(
        blockingRepo.findById(id)
    );
}

// C
CompletionStage<AsyncResultSet> c =
    session.executeAsync(statement);
```

Answers:

- A: calling thread is blocked.
- B: when invoked via Spring proxy, caller receives a future; executor thread still blocks inside the repository.
- C: driver returns an async stage; no need to pin an application worker thread merely waiting on I/O, **provided the caller avoids `join/get`**.
- In all three: Cassandra still executes the query; partition keys, CL, timeouts, and concurrency limits still matter.

### Exercise 2 — Replacing Blocking Callbacks with Composition

Broken snippet:

```java
return gateway.find(id).thenApply(opt ->
    detailsGateway.fetch(opt.get().jobId())
        .toCompletableFuture()
        .join()
);
```

Rewrite using `thenCompose`, handling empty optionals and errors separately. Verify the return type is not `CompletionStage<CompletionStage<T>>` and contains no `join`.

### Exercise 3 — Reactive Wrapper or True Reactive?

Classify:

```java
// 1
Mono.fromCallable(() -> blockingRepo.findById(id))
    .subscribeOn(Schedulers.boundedElastic());

// 2
reactiveRepo.findById(id);

// 3
Mono.fromCompletionStage(() -> gateway.find(id));

// 4
Mono.just(blockingRepo.findById(id));
```

Expectations:

- (1) Blocking offload; still uses a thread waiting on Cassandra.
- (2) True Reactive Cassandra if `reactiveRepo` is a `ReactiveCassandraRepository`.
- (3) Adapts driver async result; non-blocking if `gateway` is truly non-blocking.
- (4) Blocking executes eagerly when constructing `Mono.just`; unsafe for event loops.

### Exercise 4 — Executor Configuration and Load

Using the `@Async` blocking service with 8 core, 16 max, queue 100 (lab only):

1. Increase concurrent requests against simulated latency.
2. Measure active workers, queue depth, rejections, and p95.
3. Switch the exact same CQL to `executeAsync` with concurrency budget 32.
4. Measure thread occupancy, driver in-flight counts, p95/p99, and timeouts.
5. Verify identical data/CL/partitions across both paths; never conclude “async is always faster” from one run.
6. Once the server saturates, both paths can still time out.

### Exercise 5 — Timeouts, Cancellation, and Writes

Send an `INSERT` with a stable business ID via `executeAsync` in the lab. Simulate a client timeout after dispatch; explain why you cannot conclude the insert failed to apply. Design readback/idempotency without retrying using a brand-new ID.

Compare with `counter total = total + 1`: explain why auto-retrying increments risks double-counting.

### Exercise 6 — Fetching Multiple Pages Without Blocking

Given a table with partition key and clustering columns, seed over 100 rows in one lab partition. Use `setPageSize(25)`, `AsyncResultSet.currentPage()`, `hasMorePages()`, and `fetchNextPage()` to collect up to **100 rows** without `join/get` in the service.

Explain why a method returning `CompletionStage<List<Row>>` can avoid blocking during page fetches while **collecting 1 million rows into RAM** remains broken design.

### Exercise 7 — Testing Context and Security

Send requests from two tenants to the same executor. Verify correlation IDs and authorization never leak across thread reuse. Repeat inside `CompletionStage` callbacks using controlled context/parameter propagation.

### Expectation Matrix

| Case | What to Verify |
| --- | --- |
| `@Async` invoked via Spring proxy | Caller receives future; blocking repo runs on executor. |
| `@Async` self-invocation | Annotation may not apply in proxy mode. |
| Executor queue full | Clear rejections or overload policy; never unbounded queuing. |
| `executeAsync` with incomplete stage | Gateway returns stage without waiting. |
| `executeAsync + join` | Calling thread blocks; caught in code review/tests. |
| `ReactiveCassandraRepository` | Mono/Flux contains zero blocking repository calls. |
| `Mono.just(blockingCall())` | Blocking executes eagerly when creating the publisher. |
| `Mono.fromCallable(...).subscribeOn(boundedElastic())` | Blocking offloaded, **not** non-blocking DB I/O. |
| Query with no row | Empty result via success path, not timeout. |
| Driver timeout/unavailable | Classified as failure, never turned into 404. |
| Callback with blocking I/O | Isolated off driver I/O/completion threads. |
| Fan-out exceeds in-flight limit | Requests throttled/rejected as overloaded; heap does not grow unboundedly. |
| Multi-page pagination | No skipped/duplicated rows from mishandling `currentPage`/paging state. |
| Read-after-write via async stages | Write completes before read begins; CL/RF and races considered. |
| Counter/LWT timeout | No blind retries; unknown outcomes/conflicts handled separately. |
| Client cancellation | No claim of Cassandra rollback. |
| Multi-DC | CL/local DC verified; async does not change topology. |
| Load test | Same CQL/CL/partitions/responses compared across throughput and tail latency. |

## 24. Architecture Selection Checklist

- [ ] Clarified whether async means **non-blocking to caller** or **non-blocking I/O**; documented precisely.
- [ ] Identified whether actual data access uses sync `CassandraRepository/CassandraTemplate`, `CqlSession.executeAsync`, or Reactive Cassandra.
- [ ] When using `@Async`, verified `@EnableAsync`, Spring proxy boundaries, and a bounded dedicated executor.
- [ ] Tested `@Async` for self-invocation bugs and future exception propagation.
- [ ] Never using the common pool for bulk blocking Cassandra work.
- [ ] Zero `get/join/block` calls inside request handlers or driver completion callbacks.
- [ ] Zero file/HTTP/JDBC blocking I/O or oversized CPU work inside I/O thread callbacks.
- [ ] When forced to integrate blocking legacy code in WebFlux, using bounded offloading and monitoring saturation.
- [ ] With reactive repositories, audited the entire downstream pipeline for blocking operators.
- [ ] Limits set on concurrent queries, in-flight stages, queue lengths, and per-tenant rates.
- [ ] Query budgets defined: partition keys, clustering ranges, CQL LIMIT, driver page size, and memory.
- [ ] HTTP/service/driver/cluster timeouts aligned with deadlines; retries stay within budget.
- [ ] Future cancellation never treated as mutation rollback; write timeouts handled as unknown outcomes.
- [ ] Dedicated idempotency/conflict/recovery strategies for counters and LWTs.
- [ ] MDC/security/correlation/tenant contexts propagated and cleared safely across thread/scheduler boundaries.
- [ ] Consistency levels, RF, local DC, and read-after-write semantics preserved as intended.
- [ ] Tests cover empty results, timeouts, cancellations, pagination, concurrency/rejections, and read/write failures.
- [ ] Metrics cover executor saturation, driver in-flight counts, p95/p99, timeouts, retries, event-loop blocking, and replica health.
- [ ] Benchmarks compare **identical CQL, data distributions, and CL**, never judging by thread count alone.
- [ ] Choose synchronous APIs when simple enough to meet SLOs; choose non-blocking when concurrency/architecture truly needs it and gains are measured.

## 25. References

When implementing, cross-check your **exact versions** of Spring Boot, Spring Data Cassandra, Cassandra, and Java Driver:

- [Spring Framework — @Async and asynchronous execution](https://docs.spring.io/spring-framework/reference/integration/scheduling.html): Spring proxies, executors, return types, and exception handling.
- [Spring Data Cassandra Reference](https://docs.spring.io/spring-data/cassandra/reference/): synchronous/repositories, reactive Cassandra, query methods, mapping, and paging.
- [Apache Cassandra Java Driver 4.x — Asynchronous API](https://apache.github.io/cassandra-java-driver/4.18.0/core/async/): `executeAsync`, `CompletionStage`, `AsyncResultSet`, and non-blocking data access.
- [Apache Cassandra Java Driver 4.x — Paging](https://apache.github.io/cassandra-java-driver/4.18.0/core/paging/): current page, fetch next page, page size, and paging state.
- [Project Reactor Reference](https://projectreactor.io/docs/core/release/reference/): `Mono`, `Flux`, `flatMap`, scheduling, backpressure, and context.
- [Apache Cassandra — CQL data manipulation](https://cassandra.apache.org/doc/latest/cassandra/developing/cql/dml.html): partition key restrictions, query patterns, and read/write operations.

**Conclusion:** `@Async` can make a Spring Data Cassandra call **asynchronous to the calling thread**, yet if it delegates internally to synchronous `CassandraRepository` or `CassandraTemplate`, **an executor thread still waits on I/O**. `CqlSession.executeAsync(...)` and Reactive Cassandra provide non-blocking Cassandra access while awaiting the network when composed properly; calling `get/join/block` or placing blocking code inside callbacks erases those gains. Whichever path you choose, performance and correctness still depend on **partition keys, consistency, in-flight bounds, timeouts, paging, retries/idempotency, backpressure, observability, and real load testing**.
