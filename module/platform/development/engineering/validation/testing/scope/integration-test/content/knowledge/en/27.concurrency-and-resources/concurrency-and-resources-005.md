# Connection Pools, Thread Pools, and Concurrency Limits

## 1. Problem Statement: Concurrent Processing Does Not Mean Infinite Resources

A learning platform has a course enrollment API, a report export endpoint, and a notification worker. When 300 learners click “Enroll” together, HTTP requests pass through server threads, security filters, service transactions, and PostgreSQL; some requests also publish Kafka messages or make HTTP calls to a payment service.

Initially a single-request test passes easily. Under concurrent load, however, new failures emerge:

- 100 request threads wait on 10 HikariCP connections; timeouts spike even while CPU stays idle.
- An open transaction waiting on external HTTP holds a connection and row lock far too long.
- An executor has a huge queue so wait times climb to minutes while the API still returns `202`.
- An `@Async` method runs on a different pool and cannot see the test's uncommitted transaction/fixture.
- Multiple threads check “does not exist” and then insert a row, causing duplicates or unique violations.
- A task forgets to close a JDBC cursor/connection or release a semaphore, slowly draining the pool.
- Multiple application instances each run 20 workers, sending 200 concurrent jobs into a database that only sustains 50.

**Concurrency and resource integration testing** does more than measure execution time—it verifies which limits are actually enforced, what happens when limits are exceeded, that transactions and resources are returned cleanly across success/error/cancel paths, and whether the system recovers once load subsides.

This lesson belongs to the **Concurrency and Resources** chapter of module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`: learn to design integration tests across API, service, database, messaging, and external dependencies; practice JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to build stable CI tests.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish HTTP request threads, application worker threads, reactive event loops, and JDBC connections.
2. Explain `maximumPoolSize`, `minimumIdle`, `connectionTimeout`, `maxLifetime`, and HikariCP metrics.
3. Design bounded thread pools, queue capacities, rejection policies, and concurrency bulkheads.
4. Approximate capacity from arrival rate, latency, connection budgets, and instance counts.
5. Use PostgreSQL Testcontainers to test connection contention, row locks, and real commits.
6. Write leak-free tests using `CountDownLatch`, `Phaser`, `Awaitility`, deadlines, and clean teardown.
7. Distinguish Spring `@Transactional` with `@Async` from JUnit test-managed transactions.
8. Test timeouts, resource release, and recovery after saturation without relying on `Thread.sleep`.
9. Test interactions across pools, Kafka/RabbitMQ consumer concurrency, and HTTP client limits.
10. Create test matrices and CI checklists covering parallel runs and Spring context caching.

## 2. Model of Resources Along a Request Path

```mermaid
flowchart LR
    HTTP["HTTP clients"] --> TOM["Servlet HTTP connector<br/>maxThreads / connections"]
    TOM --> SEC["Filter / Controller"]
    SEC --> SVC["Service / @Transactional"]
    SVC --> HIKARI["HikariCP<br/>bounded JDBC connections"]
    HIKARI --> PG[("PostgreSQL<br/>sessions / locks")]
    SEC --> ASYNC["ThreadPoolTaskExecutor<br/>workers + queue"]
    ASYNC --> HIKARI
    ASYNC --> REMOTE["HTTP client connection pool"]
    ASYNC --> MSG["Kafka / RabbitMQ"]
    TEST["JUnit / Spring TestContext"] -. "HTTP status + timing" .-> TOM
    TEST -. "worker / queue counts" .-> ASYNC
    TEST -. "active + pending JDBC" .-> HIKARI
    TEST -. "committed DB oracle" .-> PG
```

A single request can occupy different resources **at different times**:

1. The socket is accepted by the HTTP connector; this does not mean the request owns a dedicated worker thread for its entire lifecycle.
2. Controller/service runs on a thread or event loop depending on the web stack.
3. When querying, the thread borrows a JDBC `Connection` from the pool; if exhausted, it waits up to the configured timeout.
4. A transaction can retain the connection after the query until commit/rollback.
5. Work handed off to another executor may need **a different connection** because transaction/thread contexts do not transfer automatically.
6. Outbound calls add their own network client pools, rate limits, and timeouts.

**Thread count differs from connection count**: a thread can block waiting for a connection without holding one; a transaction can hold a connection while the thread waits on the network. Adding threads does not magically create database connections or CPU capacity.

### Comparison Table

| Resource | One Unit Represents | Owned / Managed By | Typical Constraint |
| --- | --- | --- | --- |
| Servlet request thread | Thread executing request logic | Servlet container/async dispatch | Thread count/queue |
| Spring application worker | Thread running background job | TaskExecutor | Core/max threads, queue |
| JDBC pooled connection | Borrowed JDBC session/socket | HikariCP | Maximum pool size, timeout |
| DB backend session | Session inside PostgreSQL | PostgreSQL | `max_connections`, locks, CPU |
| Reactor event loop | Thread running many I/O callbacks | Reactor Netty | No long blocking |
| HTTP outbound connection | Socket to downstream dependency | HTTP client pool | Max total/per-route, timeout |
| Kafka consumer | Group member reading partitions | Client/listener container | Partition assignment, poll timing |
| RabbitMQ consumer | Broker delivery subscription | AMQP listener container | Prefetch, acks, consumer concurrency |

## 3. Concurrency, Parallelism, and Throughput Are Three Different Quantities

**Concurrency** is the number of tasks simultaneously in progress/unfinished; **parallelism** is the number of tasks genuinely executing simultaneously on CPU or infrastructure; **throughput** is the number of tasks completed per unit of time.

For instance, 40 HTTP threads waiting on PostgreSQL locks does not mean the database processes 40 transactions efficiently in parallel. Increasing concurrency can cause throughput to **drop** due to lock contention, context switching, and timeouts.

### Guiding Formula

Suppose arrival rate is `λ` requests/second and average in-system latency is `W` seconds. Under appropriate steady-state conditions, Little's Law gives `L = λ × W`, where `L` is average concurrency. This is an **observational relationship**, not a latency guarantee during bursts or overload.

Example:

```text
Incoming rate:             40 requests/s
Average in-system latency:  0.20 s
Estimated concurrency:     ~8 requests

If downstream latency climbs to 2 s:
Estimated concurrency:     ~80 requests
```

For databases, a practical estimate of connection demand relies on **actual connection hold time**, not overall HTTP latency:

```text
Estimated DB active connections
  ≈ DB-bound request rate × average connection hold time
```

Never treat a simple formula as final production sizing: p95/p99 tails, transaction locks, retries, scheduler bursts, app replica counts, and background consumers can drive demand higher. Load testing, tracing, and metrics are required.

### Multi-Instance Capacity Budget

```text
App instances:                   5
Hikari maximumPoolSize/instance: 12
Maximum potential app sessions:  60

PostgreSQL max_connections:      80
Reserved/admin/other services:   >= 20
```

This is an illustrative budget. Each replica owns its own pool; never mistake `maximumPoolSize=12` for a cluster-wide cap. Reporting workers, migration tools, and monitoring connections must also be subtracted from the budget before sizing.

## 4. HikariCP: A JDBC Connection Pool Is Not an Infinite Store

HikariCP manages created/reused JDBC connections instead of opening a fresh connection per query. Spring Boot typically uses HikariCP when JDBC is on the classpath and no other datasource overrides it.

### 4.1. Key Properties

| Hikari Property | Meaning | What to Test |
| --- | --- | --- |
| `maximumPoolSize` | Max total connections in pool (borrowed + idle) | Active cap under saturation |
| `minimumIdle` | Idle connections pool tries to maintain | Do not confuse with active connections |
| `connectionTimeout` | Max wait to borrow a connection before timing out | Bounded rejection/failure |
| `idleTimeout` | How long excess idle connections stay, per config | Do not assert all idles vanish instantly |
| `maxLifetime` | Max lifetime of a pooled connection | Do not rely on connections living forever |
| `keepaliveTime` | Periodic check keeping idle connections valid per config | Avoid stale connections |
| `validationTimeout` | Connection validation limit | Timeout on broker/DB/network outage |
| `leakDetectionThreshold` | Logs warning if connection is held too long | Warning ≠ proof of connection leak |
| `poolName` | Distinguishes pools in logs/metrics | Observe the right datasource |

Several properties have valid thresholds and version-dependent behaviors in HikariCP. In tests, read back `HikariConfigMXBean`/actual config instead of assuming YAML properties bound as expected.

### 4.2. Active, Idle, Total, Threads Awaiting

```text
TotalConnections = ActiveConnections + IdleConnections

ActiveConnections = currently borrowed connections
IdleConnections   = connections available in pool
ThreadsAwaitingConnection = threads waiting to borrow
```

This is a point-in-time conceptual identity, though JMX metrics are read non-atomically across threads; do not enforce microsecond-exact sums inside concurrent tests. Assert **bounds** and states synchronized by latches rather than comparing numbers mid-race.

### 4.3. A Small Pool Does Not Mean Slow Queries

A pool with `maximumPoolSize=1` can serve many fast requests if each transaction holds the connection for only a few milliseconds. Conversely, a pool with `maximumPoolSize=30` can still stall if 30 transactions contend on a row lock.

## 5. Configuring HikariCP in Spring Boot

A test-only profile to force contention:

```yaml
spring:
  datasource:
    hikari:
      pool-name: it-small-pool
      maximum-pool-size: 2
      minimum-idle: 0
      connection-timeout: 1000
      leak-detection-threshold: 0
```

**This is illustrative YAML in the lesson, not an instruction to create `application-test.yml` in the current workspace.** `connection-timeout` is in milliseconds. A ~1 second timeout surfaces connection starvation quickly in tests, though slow CI may need a higher threshold; never treat this number as a production SLA.

### Separating Application and Test Config

Using `@SpringBootTest(properties = {...})`, you can override properties per test class without editing production config:

```java
@SpringBootTest(properties = {
    "spring.datasource.hikari.maximum-pool-size=1",
    "spring.datasource.hikari.minimum-idle=0",
    "spring.datasource.hikari.connection-timeout=1500",
    "app.scheduled-jobs.enabled=false"
})
class JdbcPoolSaturationIT {
    // PostgreSQL Testcontainer, service, and assertions.
}
```

If the app builds `HikariDataSource` manually or uses multiple datasources, ensure you know which properties apply to the pool under test; Boot auto-config properties do not automatically control manually constructed datasources.

## 6. Borrow, Use, Return: Connection Lifecycle

```mermaid
sequenceDiagram
    participant App as Service thread
    participant Pool as HikariCP
    participant DB as PostgreSQL
    App->>Pool: dataSource.getConnection()
    Pool-->>App: Borrowed Connection
    App->>DB: SELECT / UPDATE
    DB-->>App: Result
    App->>Pool: connection.close()
    Note over Pool,DB: close() returns connection to pool;<br/>does not necessarily close physical socket
```

In a JDBC pool, calling `Connection.close()` on the proxy typically returns the connection to the pool. Failing to return one connection drains the pool even if PostgreSQL is healthy.

### Using try-with-resources

```java
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(
         "SELECT count(*) FROM enrollments WHERE course_id = ?")) {

    statement.setObject(1, courseId);
    try (ResultSet rs = statement.executeQuery()) {
        rs.next();
        return rs.getLong(1);
    }
}
```

In Spring, prefer `JdbcTemplate`/repositories and transaction management so the framework closes resources cleanly, rather than manually borrowing connections in domain services and forgetting `close()`. Still, integration tests must verify custom code, cursors, streams, listeners, and error paths actually release resources.

### Leak Detection Can Warn Falsely

Hikari `leakDetectionThreshold` logs if a connection is held beyond the threshold; a legitimate slow query/transaction can emit a warning yet still return the connection. Conversely, no warning does not prove every connection returns. Tests have stronger oracles: release workers, wait for `activeConnections` to settle at baseline, and execute a new borrow/query successfully.

## 7. How Long Does a Transaction Hold a Connection?

A service using `@Transactional`:

```java
@Service
class EnrollmentService {
    private final EnrollmentRepository repository;
    private final ExternalPaymentClient paymentClient;

    @Transactional
    public EnrollmentResult enroll(EnrollmentRequest request) {
        Enrollment enrollment = repository.save(
            Enrollment.from(request));

        paymentClient.authorize(request.paymentToken());
        return EnrollmentResult.from(enrollment);
    }
}
```

This example deliberately highlights a **risk**: if the transaction acquired a DB connection and then calls a slow payment API inside the transaction scope, the connection and row locks stay held until commit/rollback. Moving the HTTP call outside the transaction requires addressing consistency, idempotency/outbox/compensation; never simply reorder two lines of code and claim atomicity still holds.

### Different Milestones

```text
Request thread enters @Transactional method
    → transaction context established
    → connection may be acquired lazily depending on stack
    → SQL uses connection
    → remote call blocks while transaction context still open
    → commit/rollback
    → connection returned to pool
```

**Do not claim every `@Transactional` immediately borrows a connection on method entry**: datasource proxies, Hibernate connection-handling modes, isolation, and transaction managers affect acquisition timing. Tests should measure actual connection borrowing/transactions when timing matters.

### Queries Outliving Transactions Can Hold Resources

If a method returns a `Stream<T>` from JPA/JDBC and the caller leaves it unclosed, the result set/connection can stay alive. Tests can execute a stream query over a real resource, cancel/close it, and verify the connection returns. Never rely on finalizers/GC to close cursors.

## 8. Propagation and Connection Starvation: REQUIRES_NEW Is Not Free

Spring `@Transactional(propagation = Propagation.REQUIRES_NEW)` creates a **transaction independent** of any current one. When an outer transaction exists, Spring suspends the old context and starts a new transaction; with `DataSourceTransactionManager` and JDBC resources, this can require **an additional connection** while the outer connection remains held.

### Dangerous Example

```java
@Service
class EnrollmentOrchestrator {
    private final AuditService audit;
    private final EnrollmentRepository repository;

    @Transactional
    public void process(UUID enrollmentId) {
        repository.markProcessing(enrollmentId);
        audit.recordAttempt(enrollmentId);
        repository.markProcessed(enrollmentId);
    }
}

@Service
class AuditService {
    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void recordAttempt(UUID enrollmentId) {
        // INSERT audit record in an independent transaction.
    }
}
```

Suppose 5 threads already hold all 5 connections of a size-5 pool in their outer transactions. All 5 call `recordAttempt()` and wait for a connection for the inner transaction. Zero connections remain free because the outer ones aren't returned yet. The result is typically a pool acquisition timeout, not a classic SQL deadlock.

### Distinctions to Know

| Propagation | Meaning | Possible Resource Impact |
| --- | --- | --- |
| `REQUIRED` | Join existing transaction or open a new one | Typically reuses the transaction-bound JDBC connection |
| `REQUIRES_NEW` | Suspend outer transaction, start independent one | May require an extra connection |
| `NESTED` | Savepoint inside existing transaction when supported | Usually needs no extra outer connection; support varies by manager |
| `NOT_SUPPORTED` | Run without a current transaction | Outer transaction suspended; JDBC calls may borrow separately |
| `SUPPORTS` | Join if active, else run non-transactionally | Depends on caller |

Do not infer propagation from annotations alone: Spring AOP proxies/self-invocation, transaction manager type, and method visibility affect whether advice runs. When testing resource starvation, invoke through the real bean proxy.

### Invariant for Integration Tests

1. Verify `REQUIRES_NEW` configuration actually creates an independent transaction.
2. Hold outer transactions with latches across threads, constraining a small pool.
3. Observe inner transactions timing out or progressing per allocated capacity.
4. Release all outer transactions in `finally`.
5. Wait for Hikari active/pending to return to baseline and succeed on a subsequent DB query.

Do not run this style of test against a database/schema shared with other workers because it intentionally saturates connections.

## 9. ThreadPoolExecutor: Core, Maximum, and Queue Capacity

`ThreadPoolExecutor` typically accepts tasks in this order:

1. Below `corePoolSize`: spawn a core worker for the task.
2. At core capacity: attempt to place the task into the work queue.
3. Queue full and below `maximumPoolSize`: spawn an extra worker.
4. Queue full and at max workers, or executor shut down: invoke the rejection handler.

### An Easy-to-Read Configuration

```text
corePoolSize = 2
maximumPoolSize = 4
queueCapacity = 3

Task 1-2: run on core workers (if none exist yet).
Task 3-5: can enqueue while core workers are busy.
Task 6-7: can spawn additional workers once queue is full.
Task 8: rejected if 4 workers stay busy and queue holds 3 items.
```

This scenario is **synchronized so workers stay busy**, not a guarantee of absolute runtime scheduling order. If tasks finish during submission, the queue can drain and task 8 will be accepted.

### Relationship with Queue Type

| Queue | Characteristic | Risk |
| --- | --- | --- |
| Bounded `LinkedBlockingQueue` | Bounded FIFO | Queue wait latency grows near capacity |
| Unbounded `LinkedBlockingQueue` | Huge default JDK capacity | Effectively unbounded; easily accumulates excessive tasks |
| `ArrayBlockingQueue` | Array-backed bounded FIFO | Well-suited for saturation tests |
| `SynchronousQueue` | Direct handoff, holds no waiting tasks | Scales workers to max or rejects immediately when busy |
| `PriorityBlockingQueue` | Priority by comparator | Unbounded by default; low-priority starvation |

**Raising `maximumPoolSize` does not mean the executor immediately spawns more threads** while the work queue still has room. With an overly large queue capacity, tasks queue up instead of scaling workers past core.

## 10. Spring ThreadPoolTaskExecutor and Lifecycle

Illustrative Spring bean configuration:

```java
import java.util.concurrent.ThreadPoolExecutor;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
class EnrollmentWorkerConfiguration {

    @Bean("enrollmentExecutor")
    ThreadPoolTaskExecutor enrollmentExecutor() {
        ThreadPoolTaskExecutor executor =
            new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(2);
        executor.setMaxPoolSize(4);
        executor.setQueueCapacity(10);
        executor.setThreadNamePrefix("enrollment-worker-");
        executor.setRejectedExecutionHandler(
            new ThreadPoolExecutor.AbortPolicy());
        executor.setWaitForTasksToCompleteOnShutdown(true);
        executor.setAwaitTerminationSeconds(10);
        return executor;
    }
}
```

These numbers are illustrative, not production sizing. **Let Spring manage bean lifecycle initialization**; do not call `initialize()` manually inside the factory method when the container already does so. Conversely, in a unit/integration test instantiating `new ThreadPoolTaskExecutor()` outside a Spring context, call `initialize()` before `execute()`.

### Spring May Translate Exceptions

In a raw JDK executor, `AbortPolicy` throws `RejectedExecutionException`. In `ThreadPoolTaskExecutor`, Spring's TaskExecutor API may translate it to `TaskRejectedException`. Test the actual exception thrown by your bean and Spring version rather than hardcoding one class when using another interface.

### Common Rejection Policies

| Policy | When Pool and Queue Are Full | Testing Advice |
| --- | --- | --- |
| `AbortPolicy` | Throws explicit rejection | Assert caller observes failure and task did not run |
| `CallerRunsPolicy` | Runs task on submitting thread if executor not shut down | Assert thread identity and HTTP latency/timeout policy |
| `DiscardPolicy` | Silently drops task | Avoid for guaranteed work; write tests detecting loss |
| `DiscardOldestPolicy` | Drops head of queue and retries enqueue | Easily violates business ordering; require contract approval |

`CallerRunsPolicy` can turn an HTTP request thread into a heavy worker; on a Reactor event loop, blocking JDBC/CPU work stalls other requests. It is not a universal backpressure solution.

### Virtual Threads Do Not Eliminate All Limits

Modern Java/Spring versions support virtual threads for blocking tasks when configured. Virtual threads enable more concurrent blocked tasks with fewer platform threads in many cases, **yet still borrow JDBC connections, hold DB locks, use memory, and consume downstream quotas**. Tests still need concurrency bounds tailored to resources; never spawn unbounded work merely because thread creation is cheaper.

## 11. `@Async`, Transactions, and Thread Context

`@Async` runs a method on an executor when invoked through a Spring proxy with async support enabled.

```java
import java.util.UUID;
import java.util.concurrent.CompletableFuture;
import org.springframework.scheduling.annotation.Async;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class GradeProjectionService {
    private final GradeRepository grades;

    GradeProjectionService(GradeRepository grades) {
        this.grades = grades;
    }

    @Async("enrollmentExecutor")
    @Transactional
    public CompletableFuture<Void> recordGrade(
            UUID submissionId, int score) {
        grades.upsertScore(submissionId, score);
        return CompletableFuture.completedFuture(null);
    }
}
```

This illustrates framework wiring with a hypothetical repository. When another bean calls the method via proxy, transactional advice starts a transaction **on the worker thread**; it does not automatically inherit the caller thread's transaction.

### Pitfall When the Caller Is Also `@Transactional`

```java
@Transactional
public void submit(Submission submission) {
    submissionRepository.save(submission);
    gradeProjectionService.recordGrade(submission.id(), 80);
}
```

If the caller's transaction has not committed when the worker queries the submission on another connection/transaction, the worker may **not see the new row** or block on locks depending on DB isolation. The worker can also finish/commit before the caller rolls back, causing invalid side effects.

**Alternative designs:** post-commit event publishing, transactional outbox, or a durable work row committed in the same transaction; the worker processes only visible committed data. Choose based on consistency needs. Never put `Thread.sleep(100)` inside a worker to “wait for the transaction to commit”.

### Self-Invocation and Proxies

Calling `this.recordGrade(...)` from within the same class can bypass the `@Async` proxy; the test sees the method execute on the HTTP thread and still pass. Use a separate bean or invoke cleanly via the proxy; in tests, assert thread/correlation and transaction-bound behavior if part of the invariant.

### Future Outcomes

`CompletableFuture` from `@Async` can complete exceptionally when execution fails; submission rejection can occur immediately on the proxy call. Tests must check both stages and release resources in `finally`.

## 12. Servlet Thread Pools Differ from HTTP Connections and Async Requests

In Spring MVC running an embedded servlet container like Tomcat, multiple limits exist:

- Max HTTP worker threads (e.g., Tomcat `server.tomcat.threads.max`).
- Max HTTP connections and accept backlog (e.g., `server.tomcat.max-connections`, `server.tomcat.accept-count`, depending on version/connector).
- Connection timeouts, keep-alive settings, HTTP/2 multiplexing.
- Async servlet request lifecycles using `DeferredResult`, `Callable`, or `SseEmitter`.
- Separate application `TaskExecutor` for background tasks.

**Never equate HTTP sockets with Java worker threads.** One keep-alive connection can serve many requests over time; an asynchronous request can release its servlet worker thread while waiting, yet still hold a connection, response state, and other resources.

### A Test Scenario

```text
Given:
  WebEnvironment.RANDOM_PORT.
  HTTP requests A and B both call a service needing DB.
  Worker A holds the DB connection inside a latched transaction.
  Hikari pool=1, finite connectionTimeout.

When:
  Request B enters the service and tries to borrow a connection.

Then:
  B receives timeout/error mapping per contract, never hanging forever.
  HTTP thread does not leak after B finishes.
  Release A; subsequent request C succeeds.
```

Do not map every connection acquisition failure to HTTP 429. This is typically **internal resource exhaustion**, so the API may return 503 per contract. Never expose database passwords, stack traces, or SQL statements containing PII in error bodies.

### `@WebMvcTest` Does Not Test the Server Pool

`@WebMvcTest` with `MockMvc` is helpful for testing controller/error mapping, yet does not traverse the TCP connector or real Tomcat thread pool. When testing HTTP thread limits or connection accept queues, use a real HTTP server via `RANDOM_PORT` and a client generating parallel requests.

## 13. Reactor Netty and Blocking Thread Pools

Spring WebFlux on Reactor Netty uses event loops to serve high-concurrency I/O. **Never run blocking JDBC, `Thread.sleep`, or long CPU work directly on the event loop** just because a method returns `Mono`/`Flux`.

Pattern to offload blocking calls:

```java
Mono<Enrollment> findEnrollment(UUID id) {
    return Mono.fromCallable(() -> blockingJdbcRepo.find(id))
        .subscribeOn(Schedulers.boundedElastic());
}
```

This merely shows moving blocking work off the event loop; `boundedElastic` has thread/queue bounds governed by config/version and **does not** increase database connection pool capacity. If strict concurrency budgets or workload isolation are needed, use a dedicated scheduler/executor or semaphore alongside Hikari limits.

### Reactive Backpressure Does Not Magically Free Connections

A reactive publisher requesting `request(n)` can limit items in flight, yet:

- Traditional JDBC drivers still use blocking connections if invoked.
- An R2DBC connection pool has different configuration from HikariCP.
- Hot sinks have their own buffering/overflow semantics.
- HTTP clients and Kafka senders maintain their own buffers/in-flight requests.
- Cancelling a stream must release connections/transactions or driver resources via proper APIs.

**Never use Hikari metrics to reason about an R2DBC pool**: they are two completely different connection pools. When using R2DBC, inspect the right pool metrics and transactional model.

## 14. Outbound HTTP Connection Pools Also Limit Concurrency

When a worker calls an external payment/grading API, it can simultaneously hit:

1. Worker thread budget.
2. HTTP client connection pool (max total / per host).
3. Client connect timeout, read/response timeout, and acquire timeout.
4. Concurrency/rate quotas enforced by the remote service.

### WireMock Scenario

```text
Given:
  Real HTTP client, maximum connections per route = 1.
  WireMock response A held until test releases latch /
  fault proxy configured with deterministic delay.

When:
  Request B also calls the same host.

Then:
  B waits until the connection frees, or fails at pool acquire timeout.
  Error maps to retryable/bulkhead exception per contract.
  After releasing A, request C succeeds.
```

WireMock can simulate latency, HTTP status codes, and maintain a request journal, yet accurately testing socket-level pool acquire contention requires configuring a real client pool and holding request A at the exact point rather than relying solely on `Thread.sleep` in the test. If partners are slow, callers need deadlines and retry budgets so app workers aren't tied up indefinitely.

## 15. Bulkheads and Semaphores: Limiting In-Flight Calls to Dependencies

If a downstream tolerates at most 4 concurrent calls, a semaphore bulkhead can enforce that even if the executor has 20 threads. It protects the dependency by **in-flight operations** rather than raw thread count.

```java
import java.time.Duration;
import java.util.concurrent.Semaphore;

final class BoundedGradeGateway {
    private final Semaphore permits = new Semaphore(4);
    private final GradeRemoteClient client;

    BoundedGradeGateway(GradeRemoteClient client) {
        this.client = client;
    }

    GradeResult grade(UUID submissionId) {
        if (!permits.tryAcquire()) {
            throw new GradingCapacityExceededException();
        }
        try {
            return client.grade(submissionId);
        } finally {
            permits.release();
        }
    }
}
```

`GradeRemoteClient`, `GradeResult`, and the custom exception are hypothetical application types. `tryAcquire()` here **fails fast** without queuing. For bounded waiting, use `tryAcquire(timeout, unit)` and handle `InterruptedException` cleanly; never release a permit that was not acquired.

### Four Invariants

- At most 4 concurrent calls hit the remote dependency.
- A fifth request receives a typed rejection while all 4 permits are held.
- Success, exceptions, and cancellation never leak permits.
- Once the 4 calls complete, subsequent requests can proceed.

An in-JVM `Semaphore` protects only one instance. With 10 replicas, 4 permits each allow up to 40 concurrent calls system-wide. For **cluster-wide limits**, use shared quotas or a distributed coordinator matching the contract.

## 16. Concurrency Limits Across Multiple Instances

“Per-instance” limits are frequently mistaken for system-wide limits.

```text
5 application instances
  × 8 worker threads per instance
  = up to 40 active workers in the cluster

5 Hikari pools
  × 10 connections per instance
  = up to 50 connections toward PostgreSQL

1 shared external grading API
  allowed concurrency = 20
```

If all workers call the grading API, `8 threads/instance` does not enforce the cluster-wide limit of 20. You need service-level quotas, centralized scheduling, distributed semaphores/leases, or load-balancer admission policies. Redis/DB-backed distributed semaphores also carry failure modes: lease expiry, network partitions, workers holding permits too long, and fencing.

### Testing at the Right Level

| Limit | Enforcement Scope | How Many Processes/Instances Needed to Prove? |
| --- | --- | --- |
| `ThreadPoolTaskExecutor.maxPoolSize` | One bean inside a JVM | One application context suffices for local behavior |
| Hikari `maximumPoolSize` | One datasource pool | One context for the pool; multiple contexts for total budget |
| Tenant quota in DB | Per tenant across instances | At least two concurrent transactions/clients |
| Distributed lock/lease | Cluster-wide via shared store | Two independent actors/contexts sharing DB/Redis |
| Kafka consumer group partition assignment | Consumers in one group | Two consumer members suffice to test sharing |
| Server HTTP connection cap | Per connector instance | One real server locally; multiple when testing LB |

Never call two methods on the same instance under `synchronized` and conclude the system blocks concurrent jobs on Kubernetes. In-JVM mutexes do not cross process boundaries.

## 17. Deterministic Concurrency in JUnit with CountDownLatch and Phaser

To test a limit, force workers to **arrive together at the check point**. Firing off a batch of `CompletableFuture.supplyAsync(...)` calls and checking `activeCount` is flaky because tasks may finish before observation.

### Pattern for Testing Active Worker Limits

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

import org.junit.jupiter.api.Test;
import org.springframework.core.task.TaskRejectedException;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

class ExecutorCapacityIT {

    @Test
    void allowsOneRunningAndOneQueuedThenRejectsNext()
            throws Exception {

        ThreadPoolTaskExecutor pool = new ThreadPoolTaskExecutor();
        pool.setCorePoolSize(1);
        pool.setMaxPoolSize(1);
        pool.setQueueCapacity(1);
        pool.setRejectedExecutionHandler(
            new ThreadPoolExecutor.AbortPolicy());
        pool.setWaitForTasksToCompleteOnShutdown(true);
        pool.setAwaitTerminationSeconds(10);
        pool.initialize(); // Created manually outside Spring context.

        CountDownLatch workerStarted = new CountDownLatch(1);
        CountDownLatch releaseWorker = new CountDownLatch(1);
        CountDownLatch secondFinished = new CountDownLatch(1);
        AtomicInteger rejectedExecuted = new AtomicInteger();

        try {
            pool.execute(() -> {
                workerStarted.countDown();
                try {
                    if (!releaseWorker.await(
                            10, TimeUnit.SECONDS)) {
                        throw new AssertionError(
                            "Worker was never released");
                    }
                } catch (InterruptedException interrupted) {
                    Thread.currentThread().interrupt();
                }
            });

            assertThat(workerStarted.await(
                5, TimeUnit.SECONDS)).isTrue();

            pool.execute(secondFinished::countDown);
            assertThat(pool.getThreadPoolExecutor()
                .getQueue().size()).isEqualTo(1);

            assertThatThrownBy(() -> pool.execute(
                rejectedExecuted::incrementAndGet))
                .isInstanceOf(TaskRejectedException.class);

            assertThat(rejectedExecuted.get()).isZero();
        } finally {
            releaseWorker.countDown();
            pool.shutdown();
        }

        assertThat(secondFinished.getCount()).isZero();
        assertThat(rejectedExecuted.get()).isZero();
    }
}
```

This test targets a **real Spring TaskExecutor** without HTTP or database layers. For Spring-managed beans, do not manually initialize/shut down per request; rely on context lifecycle. `setWaitForTasksToCompleteOnShutdown(true)` and `setAwaitTerminationSeconds` keep the test from exiting while task two is still running.

### Why Is Checking Queue Size Reliable Here?

Task one signaled `workerStarted` and then blocks on `releaseWorker`. Since `core=max=1`, no other worker can pull task two from the queue. Task two was accepted by `execute`, so the queue holds exactly one item. Task three must be rejected. Without pinning the worker like this, `queue.size()==1` would only be true by sheer luck.

### Using Phaser When Testing Max Concurrency

With N workers, `Phaser` aligns all workers at a barrier before leaving the critical section. Tests track `inFlight.incrementAndGet()` on entry and decrement in `finally`, updating `maxObserved.accumulateAndGet(value, Math::max)`. With a semaphore limit of 4 and 20 concurrent tasks, assert `maxObserved <= 4` and every accepted task finishes within the deadline.

Phaser can hang a suite if one task fails to participate; every barrier needs a cancellation/timeout/cleanup plan. When you only need to hold one worker, `CountDownLatch` is simpler.

## 18. PostgreSQL Testcontainers: Testing Real Pool Exhaustion

To test Hikari acquisition timeouts, you don't need Mockito to simulate SQL errors. Use a **real PostgreSQL container** and a datasource pool sized to one connection.

### 18.1. Spring Boot Test Fixture

```java
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import com.zaxxer.hikari.HikariDataSource;

@Tag("integration")
@Tag("resources")
@Testcontainers
@SpringBootTest(properties = {
    "spring.datasource.hikari.maximum-pool-size=1",
    "spring.datasource.hikari.minimum-idle=0",
    "spring.datasource.hikari.connection-timeout=1500",
    "app.scheduled-jobs.enabled=false"
})
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
class JdbcPoolCapacityIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void databaseProperties(
            DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url",
            postgres::getJdbcUrl);
        registry.add("spring.datasource.username",
            postgres::getUsername);
        registry.add("spring.datasource.password",
            postgres::getPassword);
    }

    @Autowired HikariDataSource dataSource;

    // Test method in Section 18.2.
}
```

Assumes Boot creates a single `HikariDataSource`; if the app uses a routing datasource or multiple pools, inject the target bean with a qualifier. Docker must be available; Flyway/Liquibase migrations must finish before tests hit domain tables. `@DirtiesContext` here prevents the context from being reused after the class-scoped container stops; do not put it on every method just to clean up data.

### 18.2. Exhausting Connections and Awaiting Timeout

Add this method to the class above:

```java
import java.sql.Connection;
import java.sql.SQLTransientConnectionException;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

@Test
void timesOutAtCapacityAndRecoversAfterConnectionReturn()
        throws Exception {
    CountDownLatch connectionBorrowed = new CountDownLatch(1);
    CountDownLatch releaseConnection = new CountDownLatch(1);
    ExecutorService holder = Executors.newSingleThreadExecutor();

    Future<?> hold = holder.submit(() -> {
        try (Connection connection = dataSource.getConnection()) {
            connectionBorrowed.countDown();
            if (!releaseConnection.await(
                    10, TimeUnit.SECONDS)) {
                throw new AssertionError("Borrow holder timed out");
            }
        } catch (Exception failure) {
            throw new RuntimeException(failure);
        }
    });

    try {
        assertThat(connectionBorrowed.await(
            5, TimeUnit.SECONDS)).isTrue();

        assertThat(dataSource.getHikariPoolMXBean()
            .getActiveConnections()).isEqualTo(1);

        assertThatThrownBy(() -> {
            try (Connection ignored =
                     dataSource.getConnection()) {
                // maxPoolSize=1, connection is already held.
            }
        }).isInstanceOf(SQLTransientConnectionException.class);
    } finally {
        releaseConnection.countDown();
        try {
            hold.get(10, TimeUnit.SECONDS);
        } finally {
            holder.shutdownNow();
        }
    }

    try (Connection recovered = dataSource.getConnection()) {
        assertThat(recovered.isValid(2)).isTrue();
    }

    assertThat(dataSource.getHikariPoolMXBean()
        .getActiveConnections()).isZero();
}
```

**Strength of evidence:** one thread borrowed a connection, a second caller failed to borrow within the deadline, and once returned, the pool served a fresh borrow/query. The test uses no `Thread.sleep`; `connectionTimeout` is Hikari's own timeout under test.

### 18.3. Limitations of This Example

- It does not prove transaction rollback: it holds a **raw JDBC** connection with no `@Transactional`. To test transaction/cursor leaks, run the service through the Spring proxy and synchronize at the proper boundary.
- Do not assert `getThreadsAwaitingConnection()==1` at arbitrary moments: the metric is a snapshot, and a blocking test thread is awkward to observe sequentially. Use a third thread and Awaitility if that is an invariant.
- Background schedulers/listeners touching the datasource mid-test cause noise. Disable out-of-scope background workers and isolate the context.
- If a Hikari acquisition timeout is wrapped into `DataAccessException` at the repository layer, controller/service tests must assert that layer's **exception translation**, not necessarily `SQLTransientConnectionException` directly.

## 19. Testing Real Transactions with Row Locks

Connection pool starvation and database lock contention often present the same symptom (“slow request”), yet have different root causes.

### PostgreSQL Row Lock

```sql
-- Session A:
BEGIN;
UPDATE seats
SET reserved_count = reserved_count + 1
WHERE course_id = '22222222-2222-4222-8222-222222222222';
-- Keep transaction open, uncommitted.

-- Session B:
BEGIN;
SET LOCAL lock_timeout = '500ms';
UPDATE seats
SET reserved_count = reserved_count + 1
WHERE course_id = '22222222-2222-4222-8222-222222222222';
-- Can hit lock timeout if A still holds the row lock.
```

Tests must create the fixture table and seed rows first, use **two independent connections/transactions**, and use a latch confirming Session A actually updated the row and stays uncommitted. Only then does Session B execute its update and verify the lock-timeout SQLSTATE/exception. Finally release A (roll back or commit per scenario) and verify data with an independent query.

### Never Mix Timeout Types

| Timeout Type | When It Fires | Example Cause |
| --- | --- | --- |
| Hikari `connectionTimeout` | Failed to borrow JDBC connection | Pool exhausted |
| PostgreSQL `lock_timeout` | Waiting too long to acquire lock | Row held by another transaction |
| PostgreSQL `statement_timeout` | SQL statement runs too long | Slow query / lock wait |
| Spring transaction timeout | Transaction exceeds timeout policy | Enforcement depends on transaction manager |
| HTTP response timeout | Slow downstream response | External call |
| Executor queue wait | Task waits for a worker | Pool already busy |

If a test merely expects “some timeout” without distinguishing the cause, an exhausted pool can make a lock-contention test pass falsely **before the SQL lock is ever touched**.

## 20. Race Condition: Check-Then-Insert Is Not Solved by More Threads

Enrollment scenario:

```text
Thread A: SELECT enrollment WHERE user_id=U AND course_id=C → none
Thread B: SELECT enrollment WHERE user_id=U AND course_id=C → none
Thread A: INSERT (U,C)
Thread B: INSERT (U,C)
```

Without a unique constraint on the table, two duplicate rows can commit together. With a constraint, one transaction fails or upserts per policy. `synchronized` on a single service instance does not protect requests across multiple JVMs.

### Database Invariant

```sql
ALTER TABLE enrollments
ADD CONSTRAINT ux_enrollment_user_course
UNIQUE (user_id, course_id);
```

This is an illustrative schema; if the business allows re-enrollment after cancellation or multiple enrollments per term, the unique key must match domain semantics (e.g., a partial unique index filtered by status).

### Integration Test Scenario

1. Seed unique `userId`/`courseId` and commit the fixture.
2. Have two threads or HTTP clients call the API concurrently, using a barrier so requests start close together.
3. Force service/DB to contend on the same business key; to reproduce the race reliably, add a hook/test fixture right after existence check and before insert.
4. Await both requests within a deadline.
5. Query PostgreSQL in an independent transaction to observe **at most one active enrollment**.
6. Verify HTTP statuses match policy: one `201`, the other `200` idempotent or `409`, depending on the contract.
7. Outbox/audit events do not duplicate beyond business semantics.

**Never assert solely on repository call counts.** Two calls can occur, yet what must be protected is committed database state and external effects.

### Optimistic Locking

With JPA `@Version`, two updates on the same entity version can trigger `OptimisticLockException`/translated concurrency exceptions. Tests use two transactions reading the same version, synchronize before update/flush, and verify one commit succeeds per policy while the other fails/retries; never let the first-level persistence context mask DB state.

### Pessimistic Locking

`SELECT ... FOR UPDATE` serializes updates on the same row, yet holding locks too long cuts throughput. Tests should check lock timeouts and strategies to avoid deadlocks when locking multiple rows in different orders.

## 21. JUnit Test Transactions and “False Passes”

Spring TestContext supports `@Transactional` on test methods. For some integration tests, rolling back the test transaction afterward helps cleanup, yet can easily mislead concurrency/commit tests.

### 21.1. Test Transactions Do Not Propagate to Other Threads

```java
@Test
@Transactional
void thisTestTransactionDoesNotCoverWorkerThread() {
    repository.save(new Enrollment(...));
    asyncService.handle(...);
    // Worker runs on another thread; test data may be uncommitted.
}
```

This is an illustrative skeleton. Spring transactions typically bind to the current thread via transaction synchronization; `@Async` workers, `RANDOM_PORT` HTTP server threads, and `Executors` threads do not automatically join the test-managed transaction. Workers may:

- Fail to see the saved fixture row because the test transaction hasn't committed.
- Time out contending for locks held by the test transaction.
- Commit their own side effects that remain even though the test transaction rolls back.

Therefore, in HTTP/worker concurrency tests, **seed committed fixtures before issuing requests**, or use `TransactionTemplate`/`TestTransaction` purposefully. Clean up data by correlation/business ID or isolated DB/schema.

### 21.2. Synchronous MockMvc Differs

`MockMvc` can run MVC requests on the test thread while the test transaction stays active; `@Transactional(REQUIRED)` services can join the test transaction. A query in the test sharing the same persistence context sees uncommitted writes and passes, whereas a real API over sockets runs on separate threads with distinct commit boundaries.

To prove committed state over HTTP, use `@SpringBootTest(webEnvironment=RANDOM_PORT)` and a real HTTP client, then query the DB independently; or ensure the separate service transaction ended before asserting.

### 21.3. EntityManager Cache Also Masks Bugs

JPA's first-level persistence context can return stale entities unless the test calls `flush()/clear()` when inspecting DB state. For race/locking tests, run an independent `JdbcTemplate` query on a fresh connection/transaction after all futures complete.

### 21.4. Test Timeouts Are Not Transaction Timeouts

JUnit `assertTimeoutPreemptively` can run the executable on another thread, causing surprises with Spring test-managed transactions/thread-bound contexts. Prefer latch/future deadlines, Awaitility, or `assertTimeout` with proper teardown; if using preemptive timeouts, understand the thread/transaction implications.

## 22. Kafka Consumers: Listener Concurrency Must Match Partitions and DB Pool

In a service processing `EnrollmentCreated`, a Spring Kafka listener might be configured with `concurrency=8`. Yet if the topic has only 3 partitions, a consumer group generally assigns at most 3 active members to those partitions simultaneously. Meanwhile, each record handler may need a JDBC connection.

```mermaid
flowchart TD
    K[("Kafka topic: 3 partitions")] --> LC["Spring Kafka listener container<br/>concurrency=8"]
    LC --> P0["Assigned consumer for partition 0"]
    LC --> P1["Assigned consumer for partition 1"]
    LC --> P2["Assigned consumer for partition 2"]
    P0 --> PG[("Hikari pool / PostgreSQL")]
    P1 --> PG
    P2 --> PG
```

### Distinct Limits

| Setting | Controls | Does Not Directly Control |
| --- | --- | --- |
| `@KafkaListener(concurrency=...)` or container concurrency | Child consumers in group | Global consumer count across replicas |
| Topic partitions | Parallel group assignments | SQL connections, CPU |
| `max.poll.records` | Max records returned per `poll` | Records retained on broker |
| Consumer `pause()/resume()` | Pause fetching per partition | Producer continuing to append |
| Hikari pool size | Concurrent borrowed JDBC connections | Kafka lag and group assignments |
| Consumer ack mode | When offsets commit | Atomic DB commits outside Kafka |

### Failure Mode

A listener polls a batch of 500 records and spawns `CompletableFuture.runAsync` for each into an unbounded executor. That can exhaust the Hikari pool while offsets commit early. If the process dies after offset commit yet before DB side effects finish, events are lost on the consumer side.

**Test design:** write unique record IDs, hold DB workers with latches, measure `activeConnections`, pending queues, and consumer lag; verify ack/commit behavior post-DB-commit per policy. Once workers release, all events should reach committed state idempotently. Never assume Kafka producer acks mean the Spring Kafka consumer already finished.

### Two Instances in the Same Group

To test true consumer group concurrency, run two listener containers/contexts sharing a group and topic; observe partition assignments. Never require both consumers in the same group to receive the **same** record. To fan out independently to projection and analytics, use two distinct group IDs.

## 23. RabbitMQ: Consumer Concurrency, Prefetch, and Resources

A Spring AMQP listener container can run multiple consumers on a queue. With `prefetchCount=20` and 5 consumers, many unacknowledged deliveries can be in flight concurrently; exact numbers depend on container/AMQP version, channels, and broker policies.

### Thresholds to Coordinate

- `concurrentConsumers`, `maxConcurrentConsumers`, or concurrency configuration.
- `prefetchCount`, `AUTO`/`MANUAL` ack modes, message conversion.
- DB pool `maximumPoolSize`.
- Worker timeouts, retry/requeue, dead-letter strategies.
- Queue maximum length/overflow policy if broker backlogs must be bounded.

**Prefetch does not cap queue size in the broker.** A slow consumer causes ready messages to build up; prefetch caps in-flight unacked deliveries per consumer according to applicable semantics. Too many consumers × excessive prefetch can lead to unfair distribution and hold too many unacknowledged deliveries.

### Testing a Consumer Holding a Message

```text
Given:
  RabbitMQ Testcontainer, real queue/binding.
  Consumer A receives event E1 and is held before ack via latch.
  Consumer prefetch and concurrency pinned in test.

When:
  Publish E2, E3...

Then:
  Ready/unacked counts match configured policy.
  Active DB workers do not exceed bulkhead/Hikari cap.
  When A is released, message acks or nacks per policy.
  When consumer dies before ack, redelivery is handled idempotently.
```

Never call `RabbitTemplate.receiveAndConvert` on the **same queue** while a production `@RabbitListener` is consuming and expect the test to always receive the message; the two consumers will compete. Create a separate probe queue/binding or inspect consumer side effects in the database.

### Consumer Concurrency vs Queue Fairness

Raising consumer count can improve throughput for independent I/O work, yet can also saturate the DB connection pool and downstream dependencies. Throughput tests should measure throughput/latency and connection pressure; contract tests only need to prove limits hold and saturation behaves cleanly.

## 24. Spring Batch, Schedulers, and Background Tasks Sharing the Pool

An application may serve HTTP traffic, run `@Scheduled` reconciliation every minute, and process Spring Batch and Kafka listeners. They typically share PostgreSQL, yet do **not** share a `ThreadPoolTaskExecutor` unless explicitly configured.

### A Bad Configuration

```text
Hikari max = 8
HTTP requests can hold 8 JDBC connections
Scheduled report uses 4 workers, needing 4 connections
Kafka listener concurrency = 6, each needing 1 connection
Batch step concurrency = 4, each needing 1 connection

Potential concurrent demand > 8 connections
```

Pool exhaustion here does not mean Hikari is broken; it is an **under-budgeted resource design**. The sum of all executor maxes does not strictly need to be below Hikari max if tasks don't borrow simultaneously, yet connection hold times, peak concurrency, priorities, and workload isolation must be quantified.

### Separating Budgets by Workload

| Workload | Priority | Design Guidance |
| --- | --- | --- |
| Enrollment HTTP | High | Keep connections brief, minimize contention |
| Kafka consumer projection | Medium/High | Size listener concurrency to partitions and DB budget |
| Scheduled reconciliation | Low | Run off-peak, use semaphores/bulkheads |
| CSV export | Low | Tightly manage paging/cursor resources |
| Long-running partner HTTP calls | Medium | Dedicated HTTP client pool, timeouts, circuit breakers |

These are selection principles, not fixed capacity numbers.

### Integration Test

1. Start the application with schedulers **disabled via test profile** if out of scope.
2. Point both HTTP requests and Kafka listeners to the real PostgreSQL Testcontainer.
3. Hold one workload with a latch; verify another workload fails fast or retains reserved capacity per contract.
4. Release, verify business effects, and check connection counts return to baseline.
5. Test schedulers and Batch jobs separately to ensure their concurrency limits are enforced.

`@Scheduled` running across multiple application replicas does not automatically acquire a distributed lock. Use claims/leases/DB locks or centralized scheduling when the business requires cluster-wide single execution; Hikari pool limits only bound connections, not duplicate business processing.

## 25. Timeouts: Deadlines Must Span Across Layers

One request can encounter multiple deadlines:

```mermaid
flowchart LR
    C["Client timeout"] --> H["HTTP handler deadline"]
    H --> Q["Executor queue wait"]
    Q --> DBB["JDBC pool acquire timeout"]
    DBB --> SQL["SQL statement/lock timeout"]
    H --> O["Outbound HTTP acquire/connect/read timeout"]
    H --> K["Kafka producer delivery timeout"]
```

### Deadline Contract

If a client waits at most 2 seconds overall, yet a worker can queue for 10 seconds before borrowing a DB connection, the response times out before the backend does any work. If the backend later commits the side effect, the client retries and may create duplicates.

Synchronous APIs should have an **end-to-end deadline** and coherent sub-timeouts. Asynchronous jobs should return a true accepted `202` (usually requiring durable acceptance) plus a status endpoint/correlation ID, never pretending the work finished inside the HTTP response window.

### Timeout Matrix

| Timeout | Measured Interval | Expected Behavior |
| --- | --- | --- |
| Executor admission wait | Waiting for task slot | Explicit rejection when budget exhausted |
| Executor queue wait | Waiting for worker start | Pending state or expiry per contract |
| JDBC pool acquisition | Waiting to borrow connection | Resource acquisition failure |
| SQL lock/statement | Query/lock duration | DB error/rollback |
| HTTP client connection acquire | Waiting for outbound socket | Timeout/retryable client error |
| HTTP response/read | Waiting for downstream data | Timeout, release resource |
| Kafka delivery | Producer misses valid ack in budget | Failed future/pending outbox retry |
| Rabbit publisher confirm | Waiting for broker confirm | Never falsely mark event published |

### Timeouts Do Not Automatically Cancel Side Effects

When a client times out, the server worker/transaction may still be running. When `Future.get(timeout)` throws `TimeoutException`, the future/task does not automatically stop unless the caller cancels and the code cooperates. Tests must distinguish **caller stopped waiting** from **task stopped** and **transaction rolled back**.

## 26. Resource Cleanup Across Every Branch: Success, Error, Timeout, Cancel

A proper concurrency test verifies the system **returns resources**, not merely that it throws an expected exception.

### With Semaphores

```java
if (!permits.tryAcquire()) {
    throw new TooManyConcurrentJobsException();
}

try {
    performWork();
} finally {
    permits.release();
}
```

If `performWork()` throws, `finally` still releases the permit. Never release before work finishes, and never release when `tryAcquire()` failed. For async callbacks, release permits once in terminal callbacks (success/error/cancel) to avoid double releases.

### With JDBC

- `try-with-resources` for connections, statements, and result sets in raw JDBC.
- `JdbcTemplate`/JPA transaction management for common paths.
- Never keep a repository `Stream<T>` open beyond its required lifecycle.
- Never hold a transaction while waiting on another thread that needs a connection from a too-small pool.
- After rollback/exception, run an independent query and verify a fresh borrow succeeds.

### With HTTP Clients

Close response bodies/streams per the client API. Unconsumed/unclosed `ClientResponse`/input streams can exhaust the outbound connection pool even after the service method returns.

### With Reactor

`doFinally(...)` observes COMPLETE/ERROR/CANCEL; resource cleanup can use `usingWhen` or scoped APIs. Never clean up solely in `doOnComplete`, as client cancellations or errors skip it.

### With Executors

Shut down properly at test end; release latches in `finally` before awaiting pool termination. Never leave live background threads hanging the suite. If a task blocks on network I/O, test timeout/cancel/interrupt semantics explicitly.

## 27. Observability and Diagnostics: Which Metrics Prove Pool Contention?

### HikariCP

```java
HikariPoolMXBean pool = dataSource.getHikariPoolMXBean();

int active = pool.getActiveConnections();
int idle = pool.getIdleConnections();
int total = pool.getTotalConnections();
int waiting = pool.getThreadsAwaitingConnection();
```

The Hikari pool MXBean gives runtime visibility; Spring Boot/Micrometer/Actuator can also expose pool metrics when enabled. Values are snapshots; in tests, align timing with latches to avoid races when checking thresholds.

### ThreadPoolTaskExecutor

```java
int active = executor.getActiveCount();
int currentSize = executor.getPoolSize();
int queued = executor.getThreadPoolExecutor().getQueue().size();
int remaining = executor.getThreadPoolExecutor()
    .getQueue().remainingCapacity();
```

These metrics reflect only **that specific executor**, excluding HTTP workers or Kafka consumer threads. Never see `activeCount=0` and conclude the whole system has no background work left if schedulers or broker threads remain active.

### Signals to Inspect Together

| Metric | Distinguishes | Does Not Directly Prove |
| --- | --- | --- |
| Hikari active/pending | DB pool held/awaited | Business query correctness |
| Executor active/queued/rejected | Worker saturation | DB connection committed |
| Tomcat busy threads/active connections | HTTP concurrency/socket pressure | Background executor is idle |
| DB `pg_stat_activity`/lock wait | Sessions waiting on locks/queries | Business operation finished |
| Kafka group lag | Uncommitted backlog by group offset | Producer buffer full |
| Rabbit ready/unacked | Queue backlog/in-flight deliveries | Event consumer DB committed |
| Job oldest pending age | Workflow delay | HTTP API latency |
| JVM threads/heap/GC | Process resource pressure | Why a SQL query failed |

**Combine tracing/correlation IDs**, post-commit DB queries, and network/broker oracles to verify business correctness. Never use `userId`/`jobId` as unbounded-cardinality metric labels; put such IDs in controlled logs/traces and mask PII.

## 28. Integration Test Matrix for Connection Pools and Thread Pools

Not every test needs to boot Kafka, RabbitMQ, an HTTP server, and PostgreSQL all at once. Pick the **minimum scope that proves the invariant**.

| # | Scenario | Scope / Fixture | Oracle |
| --- | --- | --- | --- |
| 1 | Executor worker available | Real `ThreadPoolTaskExecutor` | First task runs and succeeds |
| 2 | Worker busy, queue has room | Executor core=max=1, queue=1, latch | Second task queued, does not run early |
| 3 | Worker busy, queue full | Same fixture | Third task throws `TaskRejectedException` |
| 4 | Worker completes | Release latch | Second task runs; queue depth returns to 0 |
| 5 | Task fails | Worker throws exception | Pool stays usable, resources released |
| 6 | CallerRunsPolicy | Executor + caller thread identity | Overflow task runs on caller per policy, not silent |
| 7 | HTTP mapping | `RANDOM_PORT` + real executor | 503/`Retry-After` or domain status |
| 8 | HTTP async accepted | HTTP + durable DB | 202 only after accepted state commits |
| 9 | Hikari pool exhausted | PostgreSQL Testcontainer + maxPoolSize=1 | Second borrow times out within bound |
| 10 | Hikari recovery | Return connection | Fresh borrow/query succeeds |
| 11 | JDBC connection leak | Error/cancel/query stream | Active connections return to baseline |
| 12 | Row-lock contention | Two PostgreSQL sessions | Lock timeout, proper rollback/commit |
| 13 | Unique constraint race | Two concurrent API/service calls | One active enrollment, valid outbox |
| 14 | `REQUIRES_NEW` pressure | Outer + inner transactions, small pool | Acquisition contention detected |
| 15 | `@Async` blind to uncommitted row | Caller transaction + worker | Proper isolation behavior, no false pass |
| 16 | Semaphore bulkhead | 5 calls, 4 permits | Max in-flight <= 4, reject or wait per policy |
| 17 | Outbound HTTP pool full | HTTP client + WireMock/controlled delay | Acquire timeout and release |
| 18 | Kafka listener concurrency | Kafka topic partitions + real listener | Assignment and DB pressure within budget |
| 19 | Rabbit prefetch | Rabbit queue + listener | Ready/unacked match config, DB effect valid |
| 20 | Spring Batch parallel step | Batch/DB | Idempotent commits and step status |
| 21 | Multi-instance scheduler | 2 claimers + PostgreSQL | No double claims/business effects |
| 22 | Cluster resource budget | N contexts/instances | Combined concurrency obeys policy |
| 23 | Recovery after overload | Release all blockers | Worker/connection pools leak-free |
| 24 | Parallel CI runs | Namespaced fixtures | No unintended mutable state sharing |

### Logical Order of Test Layers

1. Unit/component: concurrency primitives, semaphores, request validation.
2. Narrow integration: real Spring executor, Hikari + PostgreSQL, HTTP client pool.
3. Full integration: Controller → service → PostgreSQL/worker, selected job/broker flows.
4. Reliability/load (separate): multiple instances, fault injection, soak, and performance.

When verifying only SQL transactions, do not mock PostgreSQL. When verifying only HTTP mapping without needing a DB, mocking the service is fine—just never report “Hikari pool verified”.

## 29. Anti-Patterns: Why Tests Pass While Production Still Bottlenecks

| Anti-Pattern | Why It Misleads | Replace With |
| --- | --- | --- |
| `Thread.sleep(1000)` before reading `activeCount` | Worker may already have finished or not started | Latch/barrier + deadline |
| Using `Executors.newCachedThreadPool()` everywhere | Thread count can grow unboundedly | Bounded executor/bulkhead |
| Thread pool `max=100` with giant queue capacity | Queue rarely fills so pool barely scales past core | Size queue/pool to latency budget |
| Raising Hikari max to “fix” every timeout | Increases DB sessions/lock contention | Measure connection hold times/SQL locks |
| Omitting pool acquisition timeout | Requests wait indefinitely, causing cascades | Finite timeout, recovery oracle |
| Equating thread count with concurrent DB queries | Threads may block on pools/network | Hikari metrics and DB sessions |
| Assuming `@Transactional` always borrows connection immediately | Acquisition may be lazy | Measure actual borrow/SQL boundary |
| Calling `@Async` method via `this.method()` | Can bypass Spring proxy | Call via real bean, assert thread context |
| Assuming JUnit test transaction propagates to workers | Transactions are normally thread-bound | Seed committed fixtures and query independently |
| Using H2 for PostgreSQL row locks/`SKIP LOCKED` | Different dialects/locks | PostgreSQL Testcontainers |
| Testing one request and claiming races are gone | Zero contention | Two clients/transactions with barriers |
| Relying on `exists()` before `insert()` | TOCTOU race | DB unique constraint/upsert |
| Checking only HTTP 503 status | Accepted row may still have been written | Query side effects by requestId |
| Spawning more consumers than topic partitions | Extra consumers sit idle without boosting throughput | Verify assignments + partition count |
| Treating Rabbit prefetch as max broker queue length | Prefetch only throttles unacked deliveries | Broker queue policies + metrics |
| Using per-instance semaphores to claim global limits | N replicas multiply the limit | Shared admission/distributed locks |
| Ignoring Future completion/errors | Accepted task does not mean success | Await terminal state / DB commit |
| Leaving `ResultSet`/response bodies unclosed | Leaks JDBC/HTTP connections | try-with-resources and test cleanup |
| Cleaning up only on happy path | Leaks permits on exceptions/cancellations | `finally`/`doFinally` |
| Using `@DirtiesContext` to wipe all state | Slow, fails to clear external broker/DB fixtures | Resource-ownership cleanup |
| Class-scoped Testcontainers, cached context pointing to stopped container | `Connection refused` in next class | Align container/context lifecycles |
| Global `TRUNCATE` in parallel tests | Wipes another test's fixture data | Distinct UUIDs/source IDs or schemas |
| Careless JUnit preemptive timeouts | Switches threads, breaks test transactions | Await/future deadlines, teardown |
| Asserting absolute p99 throughput on shared CI | Variable CPU/scheduler | Separate load benchmarks from contract tests |
| Sparse diagnostics | Cannot separate queue waits from SQL locks | Metrics, correlation IDs, `pg_stat_activity` |

## 30. Resource Incident Diagnosis Workflow

```mermaid
flowchart TD
    A["Request slow or timed out"] --> B{"Executor queue growing?"}
    B -->|Yes| C["Inspect core/max/queue, active,<br/>rejections, and blocking tasks"]
    B -->|No| D{"Hikari awaiting connection > 0?"}
    C --> D
    D -->|Yes| E["Connection hold times,<br/>transaction boundaries, leaks"]
    D -->|No| F{"DB lock wait / slow query?"}
    E --> F
    F -->|Yes| G["PostgreSQL locks, execution plans,<br/>SQL/transaction timeouts"]
    F -->|No| H{"Outbound dependency slow?"}
    H -->|Yes| I["HTTP pool/connect/read,<br/>broker acks, circuit breakers"]
    H -->|No| J{"HTTP connector/Event-loop pressure?"}
    J -->|Yes| K["Tomcat busy threads, sockets,<br/>Netty blocking / backpressure"]
    J -->|No| L["Check clocks, fixtures,<br/>log correlation, and test timing"]
```

### Specific Symptoms

| Symptom | Possible Cause | Priority Check |
| --- | --- | --- |
| Hikari active=max, idle=0, waiting rising | Connections held long or leaked | Borrow durations, transaction stacks |
| Hikari active low yet requests slow | SQL/query/HTTP connector/worker queue or CPU | Executor queues, traces |
| PostgreSQL `lock_timeout` while Hikari still has idles | Row lock contention | `pg_stat_activity`/locks |
| Executor queue growing, active low | Small core, wide queue, scheduling policy | core/max/queue/thread dumps |
| Executor rejects while DB sits idle | Application thread limit/queue cap | Rejection handler and active tasks |
| Race test sometimes fails to reproduce bug | Latch didn't hold at contention point | Barrier at read/insert/commit boundary |
| `@Async` misses newly seeded fixture | Test/caller uncommitted | Thread/transaction boundaries |
| Worker restarts, DB stays PENDING without running | Claim/lease/scheduler bug | Work state and ownership |
| Kafka lag climbs while DB shows low activity | Consumers unassigned/paused or app error | Group assignments, listener logs |
| Rabbit queue grows while consumers sit idle | Listener unsubscribed/bad routing | Queue/binding/startup |
| Connection remains active after test error | Response/stream/transaction unclosed | Resource owner lifecycle |
| Single service instance exceeds remote global quota | Per-instance limit mistaken for global | Replica count/quotas |

### Diagnosing by Event ID and Transaction

Attach a `requestId` or `correlationId` from HTTP through tasks, SQL audit/outbox rows, and broker headers. Log timestamps for request accepted, task queued/started, connection acquired/released, transaction committed, and message acknowledged as permitted by contract. Never log credentials, tokens, full SQL bind parameters with sensitive data, or entire customer payloads.

## 31. Practice Exercise: Enrollment Transactions Under 20 Concurrent Requests

### Context

The enrollment service exposes `POST /api/courses/{courseId}/enrollments`. PostgreSQL stores enrollments with a unique user–course key; an outbox publishes `EnrollmentCreated` events to Kafka. A scheduled reconciliation job also reads the same table.

Assumed design:

- HTTP server uses Spring MVC with an embedded servlet container.
- HikariCP max 4 connections **in the test profile**.
- Dedicated `enrollmentExecutor` with core=2, max=3, queue=2.
- HTTP returns accepted status per API contract only after admission succeeds / transaction commits.
- Outbox publisher runs separately and never sends to Kafka before commit.
- Duplicate user/course requests are idempotent/409 per policy.

### Tasks

1. Use PostgreSQL Testcontainers and application migrations.
2. Write a JUnit test with executor `core=max=1, queue=1` to deterministically catch rejections.
3. Write a test holding one connection in Hikari max=1, proving borrow timeout and recovery.
4. Write an HTTP `RANDOM_PORT` test sending concurrent requests to the same business key.
5. Verify DB contains only one active enrollment and outbox has no duplicates.
6. Have one transaction hold a row lock; a second request waits/fails by deadline and rolls back cleanly.
7. Write an `@Async` consumer test seeing fixtures only post-commit, not relying on test-managed transactions.
8. Inject an error inside a task and prove semaphores/connections release cleanly.
9. Introduce a Kafka listener matching topic partition counts and verify DB connection pressure.
10. Run two schedulers/claimers against the same datasource to test duplicate job claims.
11. Run parallel tests with distinct IDs, avoiding full-table `TRUNCATE`.
12. Monitor Hikari/Executor active, pending, rejected metrics and clean up after every test.

### Given–When–Then

| Test | Given | When | Then |
| --- | --- | --- | --- |
| `rejectsExecutorWorkAtCapacity` | One worker held and queue full | Submit another task | Explicitly rejected, task didn't run |
| `recoversJdbcPoolAfterTimeout` | Pool size 1, connection held | Borrow another | Finite timeout; post-release query succeeds |
| `doesNotDoubleEnroll` | Same user/course | Two concurrent POSTs | One row committed, status per contract |
| `rollsBackSecondTransactionOnLockTimeout` | Session A holds lock | B updates row | B times out/rolls back, A commits per policy |
| `doesNotSeeUncommittedSubmission` | Caller transaction uncommitted | Async worker queries | Proper isolation, no false pass |
| `limitsRemoteCalls` | Four permits held | Fifth call made | Typed rejection or bounded wait |
| `cleansResourcesOnFailure` | Worker fails internally | Retry other work | Permits/pool do not leak |
| `keepsBatchDistinctFromHttpBudget` | Report job running | HTTP request arrives | Capacity/reservation policy holds |
| `consumerLoadRespectsDbBudget` | Kafka/Rabbit events and small Hikari | Consumers process | Within in-flight contract |
| `contextDoesNotReuseStoppedContainer` | Two test classes | Context startup/teardown | Datasource never points to stopped container |

### Mutation Fault-Discovery Scenarios

On a practice branch, intentionally introduce one by one:

- Change queue capacity from 1 to a huge number.
- Wrap the JUnit method in `@Transactional` and assert SQL via the same `EntityManager`.
- Call `@Async` via `this`, making the method synchronous.
- Omit `Connection.close()` on an error path.
- Remove `finally` around semaphore release.
- Switch `REQUIRED` to `REQUIRES_NEW` when the Hikari pool has only one connection.
- Crank `@KafkaListener(concurrency=20)` on a 2-partition topic and remove DB call limits.
- Drop the user–course unique constraint.
- Share global fixture IDs across two parallel tests.
- Treat `HTTP 202` as proof the DB transaction committed.

Each mutation should cause a test to **fail on the corresponding invariant**, not merely time out because fixtures weren't cleaned up. Restore the code after practicing.

## 32. Self-Assessment Questions

1. Why does increasing HTTP threads not automatically increase database throughput?
2. How do thread pools and JDBC connection pools differ in resource units?
3. How do Hikari `maximumPoolSize` and `minimumIdle` differ?
4. At which boundary does `connectionTimeout` differ from SQL `lock_timeout`?
5. Why does `Connection.close()` not necessarily close the physical socket?
6. When does `@Transactional` begin borrowing a JDBC connection?
7. How can calling a partner HTTP endpoint inside a transaction stall the pool?
8. Why can `REQUIRES_NEW` exhaust a pool where `REQUIRED` runs fine?
9. How does a giant queue prevent scaling workers from core to maximum?
10. How do `AbortPolicy` and `CallerRunsPolicy` differ when the server is saturated?
11. Why do virtual threads not remove Hikari/database limits?
12. Does `@Async` carry the caller's transaction over to the worker?
13. Why might `this.asyncMethod()` fail to run on the executor?
14. How can a JUnit `@Transactional` test prevent workers from seeing fixtures?
15. How do MockMvc and `RANDOM_PORT` differ regarding thread/HTTP boundaries?
16. Why does `Mono` not turn blocking JDBC into non-blocking I/O?
17. When is a semaphore bulkhead more useful than just increasing the thread pool?
18. Does a per-replica semaphore limit total cluster concurrency?
19. Why is using `Thread.sleep` to create saturation flaky?
20. How do you test Hikari max=1 without mocking the datasource?
21. How does row lock contention differ from pool starvation?
22. Why are unique constraints necessary against check-then-insert races?
23. Why does optimistic locking require independent transactions/persistence contexts in tests?
24. What does Kafka consumer concurrency=8 on a 3-partition topic mean?
25. Does RabbitMQ prefetch cap the number of messages stored in the queue?
26. Do two HTTP requests returning 202 prove both DB writes committed?
27. How do you prove a permit/connection returns after an exception?
28. Why must thread-local MDC/security contexts be handled when dispatching workers?
29. Which metrics distinguish a saturated executor queue from a saturated Hikari pool?
30. What is the strongest oracle that enrollment succeeded under concurrent requests?

## 33. ThreadLocal, SecurityContext, MDC, and Hard-to-Observe Leaks

Thread pools **reuse threads** across tasks. If an application stores request data in `ThreadLocal`, MDC logging context, security context, or tenant context without cleaning up properly, subsequent tasks can see data from previous tasks.

### A Dangerous Example

```java
static final ThreadLocal<UUID> CURRENT_TENANT =
    new ThreadLocal<>();

void runJob(UUID tenantId) {
    CURRENT_TENANT.set(tenantId);
    processJob();
    // Missing CURRENT_TENANT.remove() if processJob throws.
}
```

If the worker thread is reused after an exception, the prior job's tenant context can linger, breaking isolation or leaking data across tenants.

### Proper Cleanup at Ownership Boundaries

```java
void runJob(UUID tenantId) {
    CURRENT_TENANT.set(tenantId);
    try {
        processJob();
    } finally {
        CURRENT_TENANT.remove();
    }
}
```

For Spring Security, use proper security context propagation/clearing mechanisms (e.g., delegated security-context executors when truly needed) instead of copying thread-locals by hand. For MDC, a `TaskDecorator` can capture/copy/restore logging context across task boundaries; always clean up on task finish and exceptions.

### Testing Thread Reuse on a Single Thread

1. Configure an executor with `core=max=1`.
2. Task A sets tenant context and intentionally throws.
3. Task B is submitted **to the same executor** without setting tenant.
4. Inside task B, assert tenant context is empty/equals tenant B per contract.
5. Assert the main test thread's context was not polluted.

A two-thread executor does not guarantee B runs on A's thread, so leaks can go undetected. With one worker, thread reuse is tested deterministically. Wait for task A to terminate and avoid shutting down the executor between A and B.

### Never Propagate Transaction Context Arbitrarily

Spring transactions tie to thread/resource lifecycles. Never try to pass `TransactionSynchronizationManager` from an HTTP thread to a worker thread via `TaskDecorator` to “share connections”; that breaks concurrency safety and transaction ownership. If a worker needs committed data, use a new transaction or post-commit events/outbox by design.

## 34. Designing Tests That Run in Parallel Without Destroying Each Other's Resources

### 34.1. Isolation Matrix

| Resource | How to Isolate | When to Clean Up? |
| --- | --- | --- |
| PostgreSQL rows | Unique `userId`/`courseId`/`requestId` | Post-test, by IDs or isolated schema |
| PostgreSQL schema | Per-class/suite schema/database if needed | After consumers stop |
| Hikari datasource | Controlled Spring context/container | On context close; never mid-other-test |
| Spring executor | Context-scoped bean or test-local executor | When no tasks remain; release latches before shutdown |
| Kafka topic/group | Per-test-class names, distinct event IDs | After listeners stop; delete awaiting metadata |
| RabbitMQ queue/binding | Dedicated namespace; never purge shared queues | By ownership while container is alive |
| HTTP client pool | Client scoped to class/application context | Close clients/responses post-test |
| `ThreadLocal`/MDC | Clear in `finally`/decorator | After each task |
| Scheduler/Batch job | Disable out of scope, distinct identifying params | Stop scheduler; avoid deleting metadata mid-restart |

### 34.2. Spring TestContext Cache and Container Lifecycle

Spring TestContext can reuse `ApplicationContext`s across test classes sharing configuration. JUnit's Testcontainers extension may stop a `static @Container` when its class ends. If a cached context retains a `HikariDataSource` or Kafka consumer pointing to a stopped container, the next class fails with `Connection refused` even though test logic is fine.

Pick one intentional strategy:

- Containers live long enough for all contexts reusing them.
- Separate contexts when container endpoints differ.
- Use `@DirtiesContext` at the exact boundary where closing the context matches stopping the container.

Never use `@DirtiesContext` as a substitute for transaction cleanup or resource naming. Contexts can close and recreate while external broker queues/topics or PostgreSQL schemas still retain data if containers are shared.

### 34.3. Test Preflight

Before exhausting a pool:

1. Ensure context started and migrations completed.
2. Disable out-of-scope schedulers/listeners so they don't compete for the datasource.
3. Set capacities and timeouts via test properties; confirm actual applied config.
4. Seed fixtures in a **committed** transaction.
5. Initialize distinct latches and event IDs.
6. Begin assertions only after the holder worker signals readiness.

### 34.4. Teardown Without Hanging the Suite

In `finally`, release all latches first, await futures with deadlines, then shut down executors/clients; read metrics after workers terminate. Avoid the reverse order (shutting down waiting on workers that are still waiting on a latch only the main test holds), which causes a test-fixture self-deadlock.

If a test is interrupted, restore the interrupt flag where appropriate and never swallow exceptions so CI falsely reports success. Produce clear reports when deadlines expire.

## 35. Review Checklist for Testing Connection Pools, Thread Pools, and Concurrency Limits

- [ ] Boundaries identified: HTTP threads, executors, JDBC pools, DB locks, HTTP clients, and brokers.
- [ ] Distinguished concurrency, parallelism, throughput, and latency.
- [ ] Resource budgets calculated per application instance and cluster-wide.
- [ ] Hikari `maximumPoolSize`, `minimumIdle`, `connectionTimeout` configured/tested properly.
- [ ] Verified the runtime datasource is actually Hikari if reading Hikari metrics.
- [ ] Tests check active/pending connection oracles and fresh borrow/query after recovery.
- [ ] Raw JDBC connections, streams, statements, and response bodies close cleanly per lifecycle.
- [ ] Never hold transactions accidentally while waiting on slow HTTP/workers/locks.
- [ ] Tested `REQUIRES_NEW` and nested/outer transactions when used and pool exhaustion is a risk.
- [ ] JDBC connection timeouts distinguished from SQL lock/statement timeouts.
- [ ] PostgreSQL Testcontainers run real migrations, constraints, and transactions when needed.
- [ ] Race tests use two independent transactions/clients and barriers with deadlines.
- [ ] Never rely solely on `exists()` before insert; DB uniqueness/idempotency guards concurrent writes.
- [ ] JPA first-level persistence context never masks committed DB state.
- [ ] Test-managed `@Transactional` never mistaken for HTTP/worker transactions.
- [ ] Executor core/max/queue capacities are finite and suited to workloads.
- [ ] Rejection policies defined; no silent dropping of business-critical tasks.
- [ ] Executor saturation tests use latches instead of `Thread.sleep`.
- [ ] Asserted rejected tasks cause no business side effects and recovery accepts new tasks.
- [ ] `@Async` invoked via Spring proxy; both submission and execution exceptions have oracles.
- [ ] Async workers never assume visibility into uncommitted caller-transaction fixtures.
- [ ] Reactor event loops never blocked by JDBC or long CPU work.
- [ ] Virtual threads not treated as bypassing DB/downstream capacity limits.
- [ ] HTTP `RANDOM_PORT` used when verifying servlet connectors/real threads.
- [ ] Outbound HTTP client pools, response closes, and timeouts tested when in scope.
- [ ] Bulkheads/semaphores release on success, error, and cancellation.
- [ ] Per-instance semaphores never claimed as cluster-wide caps.
- [ ] Kafka listener concurrency balanced with partitions and DB pool.
- [ ] RabbitMQ consumer count/prefetch separated from queue max-length.
- [ ] Spring Batch/scheduler background concurrency managed independently from HTTP.
- [ ] Timeout budgets cover queue wait, DB borrow, SQL, remote calls, and producer acks.
- [ ] `Future.get(timeout)` not mistaken for automatic task cancellation/rollback.
- [ ] `ThreadLocal`/MDC/SecurityContext cleaned up between tasks on reused threads.
- [ ] Resource IDs, PostgreSQL fixtures, and topic/group/queue namespaces isolated for parallel CI.
- [ ] Spring TestContext cache and Testcontainers lifecycles do not leave stale connections.
- [ ] All latches/futures/executors released/closed in `finally` with deadlines.
- [ ] Metrics for Hikari active/pending, executor active/queue/reject, and DB lock waits observable.
- [ ] CI verifies test discovery, counts, secret-masked logs/diagnostics, and avoids absolute benchmarks on shared runners.

## 36. Summary

**Connection pools, thread pools, and concurrency limits are independent resource budgets that directly affect one another.** A request that seems fast in unit tests stalls when many clients borrow Hikari connections concurrently, when `REQUIRES_NEW` requires extra connections, when tasks queue behind an executor, or when SQL blocks on locks held by another transaction. Raising one limit often merely shifts the bottleneck to another.

In integration tests, use **PostgreSQL Testcontainers** to observe real JDBC borrows/commits/locks, **Spring TestContext** to run real beans/proxies and understand thread-bound transactions, **JUnit CountDownLatch/Phaser/Awaitility** to trigger repeatable contention, and **real HTTP servers/brokers** when their limits are part of the contract. Assert responses, queue/pool states, committed database rows, task termination, and resource cleanup. Crucially, once held workloads release, verify the system accepts and processes new work.

Reliable concurrency limits mean more than “at most N threads”; they govern **who is allowed to use resources, which work gets rejected or queued, which side effects commit, and which resources are released**. Designing tests around these invariants catches starvation, races, timeouts, deadlocks, duplicate effects, and leaks before they strike in CI or production.
