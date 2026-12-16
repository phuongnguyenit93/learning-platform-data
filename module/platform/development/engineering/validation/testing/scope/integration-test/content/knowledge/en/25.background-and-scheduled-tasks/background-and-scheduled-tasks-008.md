# Propagating User, Tenant, and Trace Context to Background Threads

## 1. The Problem: The Request Ends While Work Keeps Running

In the learning platform, `POST /courses/{courseId}/exports` receives a report export request. The controller authenticates the user, identifies the tenant, writes the request to the database, and hands file generation off to a background thread. The worker reads data, builds a CSV, uploads it to object storage, and emits `ExportCompleted`.

If the worker receives only `courseId` and relies on thread-bound variables from the HTTP request, things go wrong:

- `SecurityContextHolder` on the background thread has no `Authentication`; code treats the caller as anonymous.
- `TenantContext` stored in a `ThreadLocal` does not follow the task, querying the wrong schema/tenant.
- A thread pool reuses a thread that served tenant A; the next worker accidentally sees tenant A if context was not cleared.
- `MDC` loses `correlationId`, breaking log correlation between the API and worker.
- New tracing spans lack a valid parent; two halves of one operation show up as disconnected traces.
- Scheduled tasks have no HTTP request to inherit user identity from; assuming a user is always present causes errors or authorization bypasses.
- Tasks sent via Kafka/RabbitMQ run in another process; producer `ThreadLocal`s never cross process boundaries.
- Tests invoking handler methods directly instead of going through executors or brokers pass cleanly even when real context propagation is broken.

This topic belongs to the **Background and Scheduled Tasks** chapter, module **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**. The module teaches designing integration tests verifying real interactions across API, service, database, messaging, and external dependencies using JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation for stable CI suites.

**Lesson goal:** understand *which contexts need propagation*, *which mechanism propagates each boundary*, *when to clear contexts*, and *how to verify via integration tests* so data never leaks or mixes across users, tenants, and runs.

### Learning Outcomes

After this lesson, you will be able to:

1. Distinguish user identity, tenant, correlation ID, baggage, and tracing spans.
2. Describe boundaries from HTTP threads to `@Async`, thread pools, schedulers, and message brokers.
3. Configure executors that propagate and restore `SecurityContext`, tenant context, and MDC properly.
4. Know when to carry immutable metadata inside jobs/events instead of copying `ThreadLocal`s.
5. Configure OpenTelemetry/Micrometer propagation without conflating MDC with traces.
6. Design integration tests verifying context propagation, missing context, thread reuse, retries, and concurrency.
7. Verify tenant isolation across application layers, database queries, and logs/traces.

## 2. Four Concepts Commonly Conflated

| Context | Data Source | Purpose | Watch Out For |
|---|---|---|---|
| **User / principal** | Server-verified authentication | Authorization and auditing | Never blindly push tokens or full `SecurityContext` onto queues |
| **Tenant** | Membership, claim/route validated against policy | Data routing and processing scope | Check user access to tenant before creating job; worker validates appropriate scope |
| **Correlation / request ID** | Server-generated or policy-validated ID | Linking logs and business transactions | Neither authorization proof nor a tracing span |
| **Trace context** | Tracer spans and W3C trace context | Causal parent-child links across spans | Needs propagators/instrumentation, not just copying `traceId` to MDC |

Two additional related pieces of data:

- **Baggage:** optional metadata carried alongside distributed traces. Baggage can travel via HTTP/message headers; avoid placing user PII, access tokens, or sensitive tenant data there.
- **Job identity:** immutable `jobId`/`eventId`/`operationId` used for idempotency, retries, and status lookup. One job may execute across multiple traces over retries.

Not every field shares the same lifecycle. A principal can expire or lose permissions after job creation; tenant defines the data scope that must be preserved; traces can start fresh spans per attempt; correlation/job IDs link business events.

## 3. Boundaries That Drop or Mutate Context

```mermaid
flowchart LR
    H["HTTP request: principal, tenant, span"] --> V["Validate authorization + job metadata"]
    V --> A["@Async / executor"]
    V --> DB[("DB job/outbox")]
    DB --> MQ["Kafka / RabbitMQ"]
    MQ --> C["Consumer process"]
    S["@Scheduled: no HTTP caller"] --> J["Service principal + tenant selection"]
    A --> R["Business service / DB / storage"]
    C --> R
    J --> R
```

| Boundary | What Propagates Automatically? | What Must Be Clarified |
|---|---|---|
| Controller → service, **same thread** | `ThreadLocal` generally remains visible | Valid only within the execution; not durable state |
| Request thread → executor | By default no guarantee for `SecurityContext`, tenant `ThreadLocal`, MDC, or tracing | Needs decorators/wrappers or explicit parameters |
| Executor thread → next task | Threads are reused | Must restore/clear state in `finally` |
| `CompletableFuture`, `parallelStream`, raw threads | Depends on actual executor and instrumentation | Does not automatically use configured Spring executors |
| `@Scheduled` → business logic | No request principal | Construct dedicated job context; narrow service permissions |
| Process → broker → process | Only serialized payloads and headers propagate | Zero cross-process `ThreadLocal` |
| Request tx → async DB tx | Does not carry request transaction/`EntityManager` | Worker opens its own tx; await commit before asserting |
| Retry / redelivery | Can preserve job metadata; spans are usually new | Avoid duplicate side effects and cross-delivery context leaks |

**Classic mistake:** switching `SecurityContextHolder` to `MODE_INHERITABLETHREADLOCAL` and treating it as a thread-pool fix. That mode applies only when spawning new child threads; long-lived pool threads reuse old instances and retain stale contexts. Never use it as an isolation mechanism for worker pools.

### Design Questions Before Writing Code

For any new job, clarify:

- **Who requested it?** Audit actor ID captured after authentication.
- **In what scope does it run?** Tenant ID verified at intake.
- **Who authorizes execution?** Logged-in user, scoped delegation, or service principal?
- **When does it run?** Immediately, post-commit, scheduled, or after retry?
- **Where does the trace come from?** Current request span, message headers, or a root span for scheduled runs?
- **What if permissions expire or change?** Use a snapshot at job creation or re-authorize at run time?
- **How do we prove it?** Output data/SQL/logs/spans observe the exact context, not merely thread names.

## 4. Passing Immutable Metadata Instead of Relying on Calling Threads

A job may run seconds, minutes, or hours later. Once the request finishes, `SecurityContext`, request-scoped beans, and HTTP headers are no longer valid sources of state.

Create a command holding minimal verified metadata:

```java
import java.util.UUID;

public record ExportJobCommand(
        UUID jobId,
        String tenantId,
        String requestedByUserId,
        UUID courseId,
        String correlationId
) {}
```

At the HTTP boundary, the service must validate membership/authorization against `tenantId` and `courseId` *before creating the job*. The job record carries identity for auditing and scope for loading data; it is **not** a free pass skipping authorization.

Example flow from HTTP to job:

```text
Request JWT + tenant header
  -> authenticate and verify tenant membership
  -> authorize: can user export course in this tenant?
  -> save ExportJobCommand/job row (with audit actor)
  -> commit
  -> scheduler/outbox/worker loads persisted job
  -> execute within validated tenant per worker policy
```

For deferred or brokered tasks, jobs/events should carry immutable metadata in versioned payloads or controlled headers. Never serialize full `SecurityContext`s, access tokens, servlet requests, `EntityManager`s, transaction handles, or request-scoped beans.

**Authorization rule:** `requestedByUserId` suffices for audit logs, not necessarily proving authorization at execution time. Depending on the problem, workers revalidate membership, apply submit-time policy snapshots, or use explicitly scoped, expiring capabilities. Choose a policy and test it.

## 5. When Is ThreadLocal Appropriate?

Some apps use `ThreadLocal<String>` to track the active tenant during synchronous execution. It is a thread convenience, not job metadata storage.

Minimal example:

```java
public final class TenantContext {

    private static final ThreadLocal<String> CURRENT = new ThreadLocal<>();

    private TenantContext() {}

    public static String currentOrNull() {
        return CURRENT.get();
    }

    public static void set(String tenantId) {
        if (tenantId == null || !tenantId.matches("[A-Za-z0-9_-]{1,64}")) {
            throw new IllegalArgumentException("Invalid tenant ID");
        }
        CURRENT.set(tenantId);
    }

    public static void clear() {
        CURRENT.remove();
    }
}
```

This illustrates the technical mechanism. The regex validates format only; it **does not verify tenant existence or user access**. Those checks belong in the application before selecting tenant data.

In environments supporting scoped values or Reactor contexts, other models apply. Still, all models must handle **executor or process handoff boundaries** and prove data never mixes.

### Proper Usage: Set and Restore Inside try/finally

```java
String previous = TenantContext.currentOrNull();
try {
    TenantContext.set(command.tenantId());
    exportService.generateForTenant(command);
} finally {
    if (previous == null) {
        TenantContext.clear();
    } else {
        TenantContext.set(previous);
    }
}
```

Do not call `clear()` only on the happy path; if the service throws, the worker thread must still revert to its prior context. Restoring the previous value helps when scopes nest.

## 6. Spring @Async: Configuring Executors to Propagate User and Tenant

`@Async` routes calls through Spring proxies and executors. Across the proxy, the method executes on a different thread; `SecurityContextHolder` defaults to `ThreadLocal`, so it lacks the caller's `Authentication`.

A sample setup for Spring Boot + Spring Security + SLF4J MDC:

- Spring Security offers `DelegatingSecurityContextAsyncTaskExecutor` to capture and restore `SecurityContext` at submit time.
- A `TaskDecorator` copies tenant and MDC maps, restoring old states in `finally`.
- `@Async` paths name an **explicit executor**, avoiding accidental fallback to another default pool.

### 6.1. TaskDecorator for Tenant and MDC

```java
import java.util.Map;

import org.slf4j.MDC;
import org.springframework.core.task.TaskDecorator;

public final class TenantAndMdcTaskDecorator implements TaskDecorator {

    @Override
    public Runnable decorate(Runnable task) {
        // Runs on submitter side; snapshot before entering pool.
        String submittedTenant = TenantContext.currentOrNull();
        Map<String, String> submittedMdc = MDC.getCopyOfContextMap();

        return () -> {
            // Runs on pool thread; save existing state to restore.
            String previousTenant = TenantContext.currentOrNull();
            Map<String, String> previousMdc = MDC.getCopyOfContextMap();

            try {
                if (submittedTenant == null) {
                    TenantContext.clear();
                } else {
                    TenantContext.set(submittedTenant);
                }

                if (submittedMdc == null) {
                    MDC.clear();
                } else {
                    MDC.setContextMap(submittedMdc);
                }

                task.run();
            } finally {
                if (previousTenant == null) {
                    TenantContext.clear();
                } else {
                    TenantContext.set(previousTenant);
                }

                if (previousMdc == null) {
                    MDC.clear();
                } else {
                    MDC.setContextMap(previousMdc);
                }
            }
        };
    }
}
```

This captures a **submit-time snapshot**. If a job waits long enough for tenant/user state to change, snapshots do not refresh. Use snapshots for short in-process steps; use `ExportJobCommand` and revalidation for deferred/durable jobs.

Note: MDC is purely a logging diagnostic context, **not a replacement for OpenTelemetry Span Context**. Even if a tracer copies `traceId` into MDC, copying MDC alone preserves log correlation without creating parent–child span relationships.

### 6.2. Configuring Executors with Spring-Managed Lifecycle

```java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.AsyncTaskExecutor;
import org.springframework.scheduling.annotation.EnableAsync;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;
import org.springframework.security.task.DelegatingSecurityContextAsyncTaskExecutor;

@Configuration
@EnableAsync
class BackgroundExecutorConfiguration {

    @Bean("rawBackgroundExecutor")
    ThreadPoolTaskExecutor rawBackgroundExecutor() {
        ThreadPoolTaskExecutor pool = new ThreadPoolTaskExecutor();
        pool.setCorePoolSize(1);   // Lets tests easily detect thread reuse.
        pool.setMaxPoolSize(1);
        pool.setQueueCapacity(64);
        pool.setThreadNamePrefix("bg-context-");
        pool.setTaskDecorator(new TenantAndMdcTaskDecorator());
        // Spring manages initialize and destroy for this bean.
        return pool;
    }

    @Bean("contextAwareExecutor")
    AsyncTaskExecutor contextAwareExecutor(
            @Qualifier("rawBackgroundExecutor") ThreadPoolTaskExecutor pool) {
        return new DelegatingSecurityContextAsyncTaskExecutor(pool);
    }
}
```

In production, pool/queue sizes and rejection policies match workload, latency, and shutdown needs. `corePoolSize=1` here lets tests force two tasks onto the same thread to catch context leaks.

**Note on mutable Authentication:** `SecurityContext` wrappers suit short tasks, yet do not freeze principals into immutable permission snapshots. Never mutate `SecurityContext` after submission expecting workers to always see submit-time values; never use request `SecurityContext`s as long-lived credentials for stored jobs.

### 6.3. `@Async` Methods Must Be Called Through the Spring Proxy

```java
import java.util.concurrent.CompletableFuture;

import org.slf4j.MDC;
import org.springframework.scheduling.annotation.Async;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.stereotype.Component;

public record ObservedContext(
        String tenantId, String userName,
        String correlationId, String threadName) {}

@Component
public class BackgroundContextProbe {

    @Async("contextAwareExecutor")
    public CompletableFuture<ObservedContext> observe() {
        Authentication auth =
                SecurityContextHolder.getContext().getAuthentication();

        ObservedContext result = new ObservedContext(
                TenantContext.currentOrNull(),
                auth == null ? null : auth.getName(),
                MDC.get("correlationId"),
                Thread.currentThread().getName());

        return CompletableFuture.completedFuture(result);
    }
}
```

`@Async` typically relies on proxies, so `this.observe()` inside the same bean skips the proxy. Tests should autowire `BackgroundContextProbe` from the Spring `ApplicationContext` and call through that bean. Direct method calls stay on the request thread, showing matching context without **proving propagation**.

**Version caveats:** exact packages and behavior depend on Spring Framework/Security/Boot versions. These configs illustrate standard Spring APIs; real projects must align dependency versions and verify the chosen executor.

## 7. Tracing: Propagate Span Context, Do Not Stitch `traceId` Manually

Tracing involves distinct artifacts:

- **Trace ID:** identifies the overall trace.
- **Span ID:** identifies one operation.
- **Parent span:** causal link between operations.
- **W3C `traceparent`/`tracestate`:** propagation format across HTTP or messaging.
- **MDC `traceId`/`spanId`:** log display data when logging integration is active; not the full span context.

A valid flow:

```mermaid
sequenceDiagram
    participant API as HTTP request
    participant E as Instrumented executor
    participant B as Background worker
    participant T as Tracer/exporter

    API->>T: Create HTTP span
    API->>E: Submit task with trace context
    E->>B: Restore appropriate context
    B->>T: Create child span of request span
    B-->>E: Complete / fail
    E-->>API: Future / status
```

Simply calling `MDC.put("traceId", ...)` makes logs look linked while trace exporters still record disconnected root spans. To confirm real propagation, tests must verify **parent/child span relationships** or active tracing contexts under executor instrumentation.

### With Micrometer Context Propagation / Spring Boot

In Spring versions supporting `ContextPropagatingTaskDecorator`, you can propagate context via Micrometer Context Propagation:

```java
import org.springframework.core.task.support.ContextPropagatingTaskDecorator;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
executor.setThreadNamePrefix("traced-bg-");
executor.setCorePoolSize(2);
executor.setMaxPoolSize(4);
executor.setTaskDecorator(new ContextPropagatingTaskDecorator());
```

This is an **alternative config** to Section 6's custom decorator; `setTaskDecorator` retains only the last decorator set. When needing custom tenant context, `SecurityContext`, and tracing together, compose decorators/wrappers or register proper `ThreadLocalAccessor`s in the context registry per your Micrometer/Spring versions. Never assume custom `TenantContext` propagates automatically just because tracing dependencies exist.

When using OpenTelemetry directly, capture `Context.current()` at submit time and apply `makeCurrent()`/`Scope.close()` inside the worker (or equivalent executor instrumentation). Close `Scope` even if the task throws. Assert span trees via SDK/test exporters instead of manually setting trace IDs.

### What Tests Must Observe

1. Request and background spans link properly per design; asynchronous stages may use span links when lifecycles decouple.
2. Error spans capture exceptions and error status.
3. Trace context never leaks into subsequent tasks on the same thread.
4. Spans executing after the request completes still preserve causal links even after the HTTP span ended; never keep HTTP request objects alive just for tracing.
5. Trace context crosses brokers via standard propagators; externally received headers carry zero authority for user/tenant authentication.

## 8. Integration Test: Going Through a Real Executor to Catch Context Leaks

This is the core integration test: boot the Spring context, autowire the `@Async` bean, submit two tasks sequentially onto a **single-worker thread pool**, and verify the second task inherits neither tenant, user, nor MDC from the first.

### 8.1. JUnit + Spring Boot Example

This uses `TenantContext`, `BackgroundContextProbe`, and `BackgroundExecutorConfiguration` defined above. Test configuration must load those beans.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.slf4j.MDC;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.core.context.SecurityContextHolder;

@SpringBootTest
class BackgroundContextIT {

    @Autowired
    BackgroundContextProbe probe;

    @AfterEach
    void clearCallerContext() {
        TenantContext.clear();
        SecurityContextHolder.clearContext();
        MDC.clear();
    }

    @Test
    void propagatesAndRestoresContextAcrossReusedWorker() throws Exception {
        SecurityContext alice = SecurityContextHolder.createEmptyContext();
        alice.setAuthentication(new UsernamePasswordAuthenticationToken(
                "alice", "not-a-real-password",
                List.of(new SimpleGrantedAuthority("ROLE_USER"))));

        SecurityContextHolder.setContext(alice);
        TenantContext.set("tenantA");
        MDC.put("correlationId", "it-a");

        ObservedContext first = probe.observe().get(5, TimeUnit.SECONDS);

        assertEquals("tenantA", first.tenantId());
        assertEquals("alice", first.userName());
        assertEquals("it-a", first.correlationId());
        assertTrue(first.threadName().startsWith("bg-context-"));

        // Next task is submitted with zero caller context.
        SecurityContextHolder.clearContext();
        TenantContext.clear();
        MDC.clear();

        ObservedContext second = probe.observe().get(5, TimeUnit.SECONDS);

        assertEquals(first.threadName(), second.threadName(),
                "Pool has one worker; tasks must reuse the same thread");
        assertNull(second.tenantId(), "Stale tenant must not leak");
        assertNull(second.userName(), "Stale principal must not leak");
        assertNull(second.correlationId(), "Stale MDC must not leak");
    }
}
```

This test verifies cross-thread propagation and has a **negative oracle** for leaks. Omitting cleanup/restore in the decorator makes the second task fail. If `@Async` accidentally stops working, the thread-name assertion catches it.

Never `Thread.sleep` waiting for tasks; `CompletableFuture.get(timeout)` uses a deterministic completion condition. For DB/broker effects, use Awaitility or bounded business-state polling.

### 8.2. Testing Multiple Tenants Concurrently

Beyond sequential tests, test two concurrent requests/submissions:

| Given | When | Then |
|---|---|---|
| Task A has user A, tenant A, ID A | Submitted alongside B | Accesses only tenant A data |
| Task B has user B, tenant B, ID B | Submitted alongside A | Accesses only tenant B data |
| A throws an exception | B runs afterward on same thread | Carries zero `SecurityContext`/MDC from A |
| Task has no tenant | Worker processes | Fails closed per business policy; never falls back to prior tenant |
| Pool queue full | Submission rejected | Writes no DB side effects and loses no durable jobs per policy |
| Caller clears context right after submit | Worker starts late | Short task sees expected snapshot; durable job uses persisted command |

In real tests, assert against **DB rows with tenant IDs**, output files, and access checks—not just `TenantContext.currentOrNull()`. A right `ThreadLocal` does not prove repository filters or row-level security worked.

To catch races reliably, synchronize two workers at a start gate with `CountDownLatch`/`CyclicBarrier`, always adding timeouts and releasing latches in `finally`. Never write tests depending on arbitrary scheduling order.

## 9. Distinguishing `@Async` from `CompletableFuture` and Raw Threads

Spring propagates context only for tasks routed through configured executors. Easy-to-miss cases:

- `CompletableFuture.supplyAsync(...)` without an executor uses the common pool; Spring decorators never run.
- `new Thread(...)` bypasses Spring executors.
- `parallelStream()` runs on `ForkJoinPool` workers.
- Self-invoked `@Async` inside the same bean skips the proxy.
- Reactor/WebFlux needs `Reactor Context` and matching propagation config rather than `ThreadLocal` alone.
- Callbacks running on I/O framework threads have their own propagation boundaries.

Example passing an explicit executor:

```java
import java.util.concurrent.CompletableFuture;

public CompletableFuture<String> computeAsync(
        ExportJobCommand command,
        org.springframework.core.task.AsyncTaskExecutor executor) {

    return CompletableFuture.supplyAsync(
            () -> "export:" + command.jobId(),
            executor);
}
```

When using `CompletableFuture` with Spring executors, verify overloads and actual task wrapping in your version; chaining `thenApplyAsync` without passing the executor drops back onto the common pool.

**Principle:** at every handoff, specify *who submits*, *which executor runs*, *which context is captured*, *which context is restored*, and *whether cleanup runs even on exceptions*.

## 10. Scheduled Tasks: No User Request to Inherit

`@Scheduled(cron = ...)` is invoked by the scheduler on a clock tick; it has no HTTP principal. Software must never fabricate an end-user principal or pick up stale users lingering on threads.

Example hourly learning-progress reconciliation job:

```java
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
public class EnrollmentReconciliationSchedule {

    private final TenantCatalog tenantCatalog;
    private final ReconciliationWorker worker;

    public EnrollmentReconciliationSchedule(
            TenantCatalog tenantCatalog,
            ReconciliationWorker worker) {
        this.tenantCatalog = tenantCatalog;
        this.worker = worker;
    }

    @Scheduled(cron = "0 0 * * * *", zone = "UTC")
    public void reconcileHourly() {
        for (String tenantId : tenantCatalog.enabledTenantIds()) {
            // Tenant ID comes from a trusted catalog.
            worker.reconcile(tenantId);
        }
    }
}
```

`TenantCatalog` and `ReconciliationWorker` are illustrative application types. `ReconciliationWorker` sets tenant scope (if repositories use `TenantContext`), runs under a **least-privilege service principal**, and clears scope in `finally`. Never reuse an old request's `SecurityContext`.

A worker can be written as:

```java
public void reconcile(String trustedTenantId) {
    String previous = TenantContext.currentOrNull();
    try {
        TenantContext.set(trustedTenantId);
        reconciliationService.rebuildProjection(trustedTenantId);
    } finally {
        if (previous == null) {
            TenantContext.clear();
        } else {
            TenantContext.set(previous);
        }
    }
}
```

If a schedule invokes `@Transactional` beans, ensure transactions open on the worker thread via a separate Spring service/proxy. Never pass a scheduler/caller's transaction or Hibernate session across threads.

### Note on Multi-Instance Deployments

`@Scheduled` runs independently per instance unless coordinated. With three replicas, one cron triggers three runs per tenant. Depending on contract, use leader election, distributed locks, DB leases, unique job keys, or idempotency. That is a **job identity and coordination** problem—never solved by propagating `SecurityContext`.

### Keeping Schedule Tests Stable in CI

Never wait for real cron wall times. Separate:

1. **Tenant-selection and job-creation logic** into a test-callable service.
2. **Scheduler adapter** merely triggering that service.
3. **Integration tests** using active triggers/test schedulers or controlled entry points, asserting DB state with timeouts.
4. Tests for double triggers or concurrent instances verifying idempotency/leases per policy.

When testing cron expressions/time zones, use controllable clocks or schedulers. Never mutate OS clocks on CI runners or `Thread.sleep` for minutes.

## 11. `@Transactional` and `@Async`: Commit Boundaries Matter Greatly

Spring transactions bind to threads and connections; propagating tenant or `SecurityContext` does not carry transactions. If a request submits a job inside an uncommitted transaction:

- The worker may query the DB before rows commit.
- The request may roll back while the already-submitted job runs and causes off-transaction side effects.
- Tests marked `@Transactional` rolling back at method end can hide expected rows from worker threads.

For **post-commit** work, use a transactional outbox when crash durability is needed, or an after-commit listener if in-memory dispatch suffices.

Example event carrying business context:

```java
import java.util.UUID;

public record ExportRequested(
        UUID jobId,
        String tenantId,
        String actorUserId,
        String correlationId
) {}
```

```java
import org.springframework.scheduling.annotation.Async;
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
class ExportAfterCommitListener {

    private final ExportJobRunner runner;

    ExportAfterCommitListener(ExportJobRunner runner) {
        this.runner = runner;
    }

    @Async("contextAwareExecutor")
    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void onCommitted(ExportRequested event) {
        // Runner reads validated/persisted tenant/actor from event,
        // opens its own transaction if needed, and runs per policy.
        runner.run(event);
    }
}
```

`ExportJobRunner` is the application service validating data and handling errors per policy. The event persists tenant/actor/correlation because request context can change before execution. `AFTER_COMMIT` ensures the listener fires only after the publishing transaction commits; **it does not make jobs durable** across process crashes or executor rejections. To prevent lost jobs, write outbox rows in the same transaction and poll/publish post-commit.

### Integration Test Oracles for Commit Boundaries

- Inside the app transaction, create the export job + outbox entry.
- Post-commit, wait for the worker or consumer to see the row via an independent connection/transaction.
- Assert outputs match the right tenant, actor, and job ID.
- On rollback, verify zero jobs were published/processed per contract.
- Fault the worker/retry; confirm no duplicate files or notifications outside policy.

Never claim transaction correctness merely because an `@Transactional` method ran. Query the DB post-commit from an independent session or real API.

## 12. Over Kafka/RabbitMQ: Serialize and Validate Metadata

Across processes, `ThreadLocal` and `SecurityContextHolder` do not travel. Payloads/headers must carry business metadata explicitly while trace propagators inject/extract trace context.

Example message contract:

```json
{
  "eventId": "c633d1ee-3b74-44b8-8437-d78c9d75c7af",
  "jobId": "6d8fe5e7-69b3-4b0b-9502-2cbd42068b4b",
  "tenantId": "tenantA",
  "actorUserId": "user42",
  "correlationId": "export-req-174",
  "eventType": "ExportRequested",
  "version": 1
}
```

Message headers can carry W3C `traceparent`, `tracestate`, and routing metadata. Never put raw access tokens or serialized principals in events just so consumers can replay them as if handling the live HTTP request.

### Producer → Broker → Consumer

```mermaid
sequenceDiagram
    participant P as API/Publisher
    participant K as Kafka/RabbitMQ
    participant C as Consumer
    participant DB as Database

    P->>P: Validate user + tenant
    P->>K: Event payload + injected trace headers
    K->>C: Delivery/retry/redelivery
    C->>C: Validate schema + trusted tenant scope
    C->>C: Extract trace + create processing span
    C->>DB: Transaction with explicit tenant
    DB-->>C: Commit
    C->>K: Ack/commit per processing policy
```

Consumers must handle:

1. Validating event schema/version, tenant ID, and sender identity.
2. Resolving tenants from trusted sources; never trust arbitrary external client headers to access tenant data.
3. Wrapping tenant scope in `try/finally`; closing spans/scopes afterward.
4. Checking `eventId` or `jobId` to block duplicate processing.
5. Opening a fresh DB transaction inside the consumer; committing before ack per contract.
6. On retry/redelivery, rechecking actor/tenant validity per policy and keeping log correlation consistent.

Brokers may deliver messages multiple times; **traces are not idempotency keys**. Each attempt may have its own span ID despite sharing `eventId`.

### When to Use Headers vs. Payload?

| Category | Information | Rationale |
|---|---|---|
| Business payload | `jobId`, validated `tenantId`, actor ID, version | Durable and replayable/auditable |
| Propagation headers | `traceparent`, `tracestate`, correlation ID per contract | Connects observability and routing |
| Never pass directly | Raw bearer tokens, servlet sessions, `EntityManager`s, private credentials | Expire, leak data, lack cross-process semantics |

For data crossing external trust boundaries, authenticating messages/channels/sources is an independent requirement from extracting trace context.

## 13. Testcontainers: Real Testing Across Brokers and Databases

A messaging + context integration test should use a real broker via Testcontainers when verifying serializers, headers, consumer wiring, and transactions:

```text
SpringBootTest
  -> PostgreSQLContainer (job/outbox/projection)
  -> KafkaContainer or RabbitMQContainer
  -> Real Spring producer
  -> Real Kafka/Rabbit listener
  -> Context validation + per-tenant DB write
  -> Awaitility query result by eventId/jobId
```

High-value checks:

- Producer writes validated tenant/actor into events.
- Listener recovers metadata accurately on consumer threads without relying on producer-process context.
- Interleaved tenant A/B events never mix output/DB rows.
- Concurrent consumers on the same topic/queue set up and clear contexts per message.
- Missing-tenant or invalid-tenant events are rejected/dead-lettered per contract without falling back to a prior tenant.
- Retries or redeliveries of the same `eventId` produce no duplicate side effects.
- Trace headers follow valid format; consumer spans link properly per instrumentation.
- Consumer restarts/group changes never leak runs across tests because fixtures, group IDs, and event IDs are isolated.

Never use an embedded in-memory queue to conclude Kafka/Rabbit propagation works. Testcontainers tests the real boundary. If omitting a broker in a specific test, label its scope as a *logic test*, not a messaging integration test.

### How to Wait for Results

Use Awaitility or bounded polling:

```java
await()
    .atMost(java.time.Duration.ofSeconds(10))
    .untilAsserted(() -> {
        ExportRecord row = exportRepository.findByJobId(jobId).orElseThrow();
        assertEquals("tenantA", row.getTenantId());
        assertEquals("COMPLETED", row.getStatus());
    });
```

In real tests, ensure repository queries do not return stale entities from a cached persistence context blind to worker transactions. Use an independent query when verifying commits.

## 14. Testing Traces: Inspect Spans Instead of Guessing from Logs

A thorough trace test uses an SDK/exporter capturing spans, such as the OpenTelemetry SDK with a test/in-memory span exporter if supported.

Matrix to verify:

| Case | Oracle |
|---|---|
| HTTP submit `@Async` with propagation | Worker span is a valid child/link of request span per design |
| Missing propagation | Test catches worker span wrongly becoming an independent root |
| Scheduled job | Root span for scheduled run, job/tenant attributes per policy |
| Broker producer → consumer | Consume span linked via trace headers/links per instrumentation |
| Event retry | Attempts distinguished; `jobId` stays immutable |
| Task B runs after A on same thread | B's trace context carries neither parent nor span of A |
| Exception | Error span closed; no leaked active `Scope` |
| Sampled-out trace | System still processes cleanly; test does not assume every span exports |

Avoid asserting hardcoded trace ID strings—each run generates new ones. Assert parent-ID relationships or links, span names/expected attributes, and statuses. When sampling is active, configure test exporters/samplers accordingly; never treat a log containing a trace ID as proof of real tracing.

Never attach emails, tokens, user CSV contents, or sensitive data to span attributes just for testing convenience. Tenant IDs themselves may be sensitive in some systems; follow your project's observability policy.

## 15. Failure States, Retries, and Changing Permissions

Background tasks are asynchronous, so context handling must pair with error policies:

### When User Permissions Change Before the Worker Runs

For instance, a user requests an export at 10:00, loses access at 10:01, and the worker starts at 10:05.

Two common valid contracts:

- **Authorization-at-submit:** decide permissions at job creation, save audit/snapshot, and allow completion per policy.
- **Authorization-at-execution:** worker revalidates membership/permissions at run time and halts if revoked.

Pick an explicit policy and write integration tests proving it. Never "re-propagate" a stale `Authentication` inadvertently to bypass revocation.

### When a Worker Fails Mid-Run

- `CompletableFuture` surfaces exceptions via `get`/`join`; tests must assert the failure branch.
- `@Async void` gives the caller no future; configure `AsyncUncaughtExceptionHandler`/job status/monitoring.
- With queues, exceptions can trigger retries/redelivery. Consumer context must restore in `finally` before the next delivery.
- Retries need stable idempotency keys. Use `jobId`/`eventId` for business deduplication; tracing span IDs can change.
- Never call APIs relying on request scope from a worker after the request has ended.

### When Context Is Missing

**Fail closed** if an operation requires a tenant yet lacks a verified one. Never pick a default tenant from a global variable, first user, or leftover worker value. For system-wide scheduled maintenance, define an explicit service scope instead of faking an empty tenant.

## 16. Isolating Fixtures and Test State Across CI Runs

Propagation tests can pass individually yet fail under parallel suites if:

- Cached Spring contexts keep executors running leftover tasks from earlier tests.
- Tests A and B share tenant/job IDs, causing oracles to match each other's rows.
- Test-thread MDC/`ThreadLocal` is not cleared after an assertion failure.
- One test alters the global `SecurityContextHolder` strategy without restoring it.
- Consumer groups, topics, or queues are shared across CI shards.
- A JVM-wide tracing exporter filters spans by name instead of correlation ID.
- Background tasks keep running after the test method finishes, racing with premature DB/container cleanup.

Isolate by **test-run namespace**, dedicated `tenantId`/`jobId`, dedicated event IDs, and clear executor lifecycles. With Spring TestContext, align context lifetimes with resources or close contexts at proper boundaries. For Testcontainers databases and brokers, containers must outlive all producers/consumers using them.

Clear `SecurityContextHolder`, `TenantContext`, and `MDC` in `@AfterEach` whenever the test set them. Never assume a test-thread transaction rollback undoes async worker side effects; workers run separate transactions and truly commit.

## 17. Testing Patterns Prone to False Positives

| Flawed Test | Why It Falsely Passes | Better Alternative |
|---|---|---|
| Calling `probe.observe()` on `new`-created object | Bypasses `@Async` proxy | Autowire bean and assert thread differs |
| Asserting `MDC.get("traceId")` | Checks log string only | Check span parent/links via exporter |
| Running two tasks on two fresh threads | Misses reuse leaks | Use a single-thread pool and run A then B |
| Using `Thread.sleep(2000)` | Fast/slow CI causes flakiness | Future/latch/Awaitility with timeout |
| Asserting tenant `ThreadLocal` only | Repository might ignore tenant filters | Assert DB rows and real access scopes |
| Mocking producer/consumer | Skips serializers/headers/broker | Testcontainers for messaging boundaries |
| Putting `@Transactional` on test then awaiting worker read | Row uncommitted or rolled back | Commit real app tx then observe independently |
| Putting full access token in event | Token leaks or expires | Minimal job metadata + server-side policy |
| Sharing unfiltered tracing exporter | Captures spans from other runs | Filter by `jobId`/correlation ID, clear collector |
| Testing happy path only | Skips `finally` cleanup | Inject exceptions/retries then run next task |

## 18. Practice Exercise: Multi-Tenant Learning Report Export

**Context:** Alice in tenant A and Bob in tenant B both submit export requests. The API authorizes, writes jobs to PostgreSQL, a publisher sends `ExportRequested`, and a consumer builds CSV reports in object storage and updates jobs to `COMPLETED`.

### Implementation Requirements

1. Create `ExportJobCommand` with `jobId`, validated `tenantId`, `requestedByUserId`, and `correlationId`.
2. Persist job/outbox inside the application transaction and publish events post-commit.
3. For in-process `@Async`, configure an executor propagating/restoring `SecurityContext`, tenant, and MDC for short tasks.
4. Producer injects trace headers; consumer extracts trace context via tracing library and starts a processing span.
5. Consumer resolves tenant from the verified event, opens its own transaction, and writes outputs under `tenantId` + `jobId`.
6. Use Testcontainers for PostgreSQL and broker; object storage can use MinIO/Testcontainers or a contract-clear fake storage per scope.
7. Send two parallel requests from Alice and Bob; await with timeout and verify each sees only their tenant's report.
8. Send one event missing a tenant and one with an invalid tenant; verify rejection/dead-lettering without fallback.
9. Inject an exception after creating staging files; check cleanup, `FAILED`/retry state, and zero leaked context.
10. Replay an already-processed `eventId`, verifying idempotency; then run another tenant's event on the same worker thread.
11. Build a scheduled reconciliation job without a request user; verify service principal and tenant scope.
12. Collect spans per job and verify producer/consumer links without depending on hardcoded random IDs.

### Given–When–Then Matrix

| Given | When | Then |
|---|---|---|
| Alice in tenant A authorized to export | HTTP submit, worker runs | Output belongs to A, audited to Alice, correlation intact |
| Bob in tenant B runs concurrently | Submitted alongside Alice | B reads/writes zero records/files of A |
| Worker just finished A | B enters same thread pool | B sees no `TenantContext`/`SecurityContext`/MDC from A |
| Event lacks tenant | Consumer receives | Rejected and error status recorded per contract |
| User lost permission before execution | Worker starts | Follows authorization-at-execution or at-submit policy |
| Event redelivered | Consumer runs 2nd time | No duplicate output/business event |
| HTTP transaction rolls back | Export attempted | Rolled-back job never published |
| Cron runs on multiple instances | Trigger concurrently | No double processing if single-execution contracted |
| Trace propagation enabled | Consumer handles event | Proper parent/link spans; audits not confused with traces |
| Task A throws exception | Task B starts | B runs with fresh or empty context per specification |

### Self-Check Questions

1. Why don't `ThreadLocal`s automatically carry into `@Async` or Kafka consumers?
2. Why is `MODE_INHERITABLETHREADLOCAL` hazardous with reused thread pools?
3. What must a proper `TaskDecorator` do in both success and exception paths?
4. What does `DelegatingSecurityContextAsyncTaskExecutor` solve, and what still needs job metadata?
5. Why does copying `traceId` to MDC fail to prove span context propagation?
6. Under which identity should a scheduled job run when it lacks an HTTP principal?
7. When a user's permissions are revoked after job creation, which policies can workers apply?
8. Why does `@TransactionalEventListener(AFTER_COMMIT)` not guarantee durable delivery?
9. If tests invoke handlers directly, which boundary goes untested?
10. How do you catch context A leaking into B on the same worker thread?
11. Why is a stable `eventId` needed even when span IDs change on every retry?
12. How must DB/object-storage data be tested to catch cross-tenant leaks?

## 19. Review Checklist for Background Context Integration Tests

- [ ] Separates user principal, tenant, audit actor, correlation/job ID, and trace context.
- [ ] Tenant ID and user permissions are verified at the request/message boundary.
- [ ] Deferred jobs persist immutable metadata without retaining servlet requests/`EntityManager`s/tokens.
- [ ] `@Async` routes through Spring proxies and explicitly configured executors.
- [ ] `SecurityContext` propagates/restores via proper wrappers where needed for short tasks.
- [ ] Tenant `ThreadLocal`/MDC is captured and restored inside `finally`.
- [ ] Trace context propagates via instrumentation/propagators and is verified via spans.
- [ ] Scheduled tasks use clear service identities and tenant-scoping policies.
- [ ] Workers open their own transactions; jobs dispatch post-commit or via outbox.
- [ ] Message brokers carry business metadata and trace headers per contract.
- [ ] Consumers never trust raw tenant/actor headers as authorization proof.
- [ ] Integration tests execute through real executors/brokers rather than calling handlers directly.
- [ ] Tests cover no-context, exceptions, thread reuse, concurrent tenants, and retries.
- [ ] DB/output/job state asserted post-commit with timeouts; no fixed sleeps.
- [ ] Idempotency ties to `jobId`/`eventId`, never trace IDs.
- [ ] Fixtures, tenant/job IDs, broker resources, and trace exporters are isolated per run.
- [ ] Contexts, executors, containers, and background tasks clean up properly per CI lifecycle.

## 20. Summary

Propagating context into background tasks is about **defining trust boundaries and lifecycles for every piece of information**. For short executor tasks, `SecurityContext`, tenant `ThreadLocal`, and MDC can be captured and restored; tracing needs dedicated propagation to preserve span links. For scheduled jobs or brokered work, persist minimal metadata, reconstruct context at execution time, and enforce appropriate authorization policies.

Trustworthy integration tests run through **real executors, schedulers, or brokers**, observe DB/storage/log/span outcomes, and test negative cases: missing tenants, exceptions, retries, thread reuse, and concurrent requests. Grounded in JUnit, Spring TestContext, Testcontainers, transactions, and isolated fixtures, your tests prove background tasks execute for the right user and tenant, remain traceable, and never leak context from one run into another.
