# Preventing Accidental Context Reuse When Using Thread Pools

## 1. Opening Scenario: One Thread Processing Two Different Organizations

In a multi-tenancy SaaS system, every request or background job must read and write **only the authorized organization's data**. A Spring + Hibernate application can route databases/schemas or add `tenant_id` predicates based on the current organization context.

Suppose the system uses `ThreadLocal<String>` to store the tenant ID:

```java
public final class TenantContext {
    private static final ThreadLocal<String> CURRENT =
        new ThreadLocal<>();

    public static void set(String tenantId) {
        CURRENT.set(tenantId);
    }

    public static String get() {
        return CURRENT.get();
    }

    public static void clear() {
        CURRENT.remove();
    }
}
```

A worker:

```java
executor.execute(() -> {
    TenantContext.set("tenant-A");
    importOrders();
    // Forgot clear().
});
```

Later, the thread pool reuses the **exact same thread** to run a task for tenant B:

```java
executor.execute(() -> {
    // Did not set tenant because code thinks the task needs none.
    generateReport();
});
```

If `generateReport()` reads `TenantContext.get()` and sees `tenant-A`, it can access A's data even though the new task belongs to B or has no selected tenant.

```text
Pooled thread: worker-1
  |
  +-- Job 1: Tenant A
  |     set ThreadLocal = A
  |     query schema A
  |     return; NO clear
  |
  +-- Job 2: Tenant B
        forgot to set context
        get ThreadLocal = A  <-- CONTEXT LEAK
        query schema A       <-- POSSIBLE DATA LEAK
```

**The topic of this lesson** is more than remembering to call `ThreadLocal.remove()`. A sound solution must also guarantee:

- Tenant identity comes from a trusted source and is authorized.
- Tenant context is resolved **before opening a Hibernate `Session`/transaction or acquiring a JDBC connection**.
- Context is bound to **a single task**, not to a pooled thread's lifetime.
- Every exit path (success, exception, timeout, cancellation) cleans up the context properly.
- `Session`, `EntityManager`, or transaction resources are never passed across threads.
- Connection pools return connections to a safe state on release.
- Caches, native SQL, background jobs, and by-ID queries never break tenant isolation.
- Tests intentionally verify **tenant A followed by tenant B on the same worker thread**.

## 2. What Does "Multi-Tenancy" Mean in Hibernate?

Multi-tenancy is one application serving multiple customers/organizations while isolating data and access permissions.

Three common storage models:

| Model | Characteristics | Risk with wrong tenant context |
|---|---|---|
| **Database-per-tenant** | Each organization has its own database | Picks wrong `DataSource`/connection and reads another tenant's entire DB |
| **Schema-per-tenant** | Multiple schemas in the same database | Uses wrong connection `schema` / `search_path` |
| **Shared-table/discriminator** | Multiple tenants share tables with `tenant_id` | Missing or wrong tenant predicate reads rows across tenants |

No model fixes all application bugs by itself. Dedicated databases/schemas create clearer physical boundaries yet can still route to the wrong source. Shared tables require consistent tenant restrictions across every query/mutation path, optionally reinforced with database Row-Level Security (RLS).

### Shared-Table Example

```sql
CREATE TABLE invoices (
    tenant_id VARCHAR(64) NOT NULL,
    invoice_id BIGINT NOT NULL,
    amount NUMERIC(18, 2) NOT NULL,
    PRIMARY KEY (tenant_id, invoice_id)
);

INSERT INTO invoices VALUES
    ('tenant-A', 1001, 500000),
    ('tenant-B', 1001, 900000);
```

Two invoices can share the same invoice ID yet belong to two organizations. Using `invoiceId` alone without checking the tenant can access the wrong object.

## 3. Types of Context Commonly Confused

| Context | Scope/components | Copy across executors? |
|---|---|---|
| **Tenant ID** | Organization identifier for routing/authorization | Pass **trusted value**, re-install per task |
| **Hibernate `Session`** | Persistence Context, identity map, pending changes | **No** |
| **Concrete `EntityManager`** | Context managing entities | **No** |
| **Spring transaction context** | Bound connection, synchronizations, commit/rollback | **No** |
| **JDBC `Connection`** | Connection and DB session/schema state | **No** |
| **`SecurityContext`** | Authentication/authorities | Only via designed security mechanisms; never blind copy |
| **MDC/trace context** | Correlation ID, trace/span | Can propagate via appropriate libraries/decorators |
| **Job metadata** | `jobId`, `tenantId`, `actorId`, retry attempt | Should be stored/passed explicitly |

A task for tenant A is not a Java object that can "carry the entire request context" across threads. What should persist are **identifiers and execution inputs**, while resources are created fresh inside the worker's unit of work.

## 4. Why Is `ThreadLocal` Not Per-Task Storage?

`ThreadLocal` attaches a value to a **Java `Thread`**, not to a `Runnable` or `CompletableFuture`.

In a thread pool:

```text
Thread worker-1 lives for hours
  Runnable A runs 20 ms
  Runnable B runs 50 ms
  Runnable C runs 10 ms
```

If A sets `ThreadLocal` without calling `remove`, B and C can see A's value.

### Not Just a Stale Value

A `ThreadLocal` can hold references to:

- Tenant ID.
- Request DTOs, principals, or tenant config objects.
- A `Map` holding extensive request data.
- Long-lived classloaders/objects.

On long-lived pooled threads, retained references cause **memory retention**. Most dangerously for multi-tenancy, a stale tenant identity turns into **wrong routing or wrong data-access filters**.

### Never Use `null` as a "Default Tenant"

If the resolver receives `null` and silently picks `tenant-A` or the `public` schema, a task missing context can run against an unintended tenant.

For sensitive read/write paths, **missing tenant must fail closed**, unless it is an explicitly authorized, clearly designed system-wide operation with its own API.

## 5. Bug Example: An Exception Leaves Tenant Context Behind

Code:

```java
public void execute(ImportJob job) {
    TenantContext.set(job.tenantId());

    importCsv(job); // May throw RuntimeException.

    TenantContext.clear();
}
```

If `importCsv` throws an exception, `clear` **does not run**.

Better:

```java
public void execute(ImportJob job) {
    TenantContext.set(job.tenantId());
    try {
        importCsv(job);
    } finally {
        TenantContext.clear();
    }
}
```

`finally` runs on both normal returns and standard exceptions. Still, it does not fix a task that opened a Session/connection **before** setting the tenant, nor does it handle process crashes/kills—though a dead process executes no further tasks.

### Test with Real Failures

Seed task A to intentionally throw an exception, then run task B on the same thread in a 1-worker pool. If B sees tenant A, cleanup is broken.

## 6. Using a `Scope` for Structured Opening/Closing of Tenant Context

A concise scope API helps callers avoid forgetting cleanup:

```java
import java.util.Objects;

public final class TenantContext {

    private static final ThreadLocal<String> CURRENT =
        new ThreadLocal<>();

    private TenantContext() {}

    public static String requireCurrent() {
        String id = CURRENT.get();
        if (id == null || id.isBlank()) {
            throw new IllegalStateException(
                "Tenant context is missing"
            );
        }
        return id;
    }

    public static String peek() {
        return CURRENT.get();
    }

    public static Scope use(String tenantId) {
        if (tenantId == null || tenantId.isBlank()) {
            throw new IllegalArgumentException("Tenant ID required");
        }

        String previous = CURRENT.get();
        CURRENT.set(tenantId);

        return () -> {
            if (previous == null) {
                CURRENT.remove();
            } else {
                CURRENT.set(previous);
            }
        };
    }

    public static void clear() {
        CURRENT.remove();
    }

    @FunctionalInterface
    public interface Scope extends AutoCloseable {
        @Override
        void close();
    }
}
```

Usage:

```java
try (TenantContext.Scope ignored =
        TenantContext.use(trustedTenantId)) {
    workerService.process(jobId);
}
```

When exiting the block, `close()` restores the previous value or removes it if none existed prior.

### Crucial Note on Nested Scopes

**Restoring `previous`** is useful when the application has legitimate nested scopes. Yet it can also **restore a stale tenant that was already lingering on a pooled thread**.

Therefore, at the **outermost boundary of each executor task**, add this policy:

- Detect any lingering tenant context at task start as an error or critical alert.
- Source the tenant solely from the new task's valid payload/context.
- Clear tenant context in `finally` at task end, even on error paths.
- Never keep an untrusted `previous` value as the next job's tenant.

`Scope` is a language construct supporting cleanup; correctness depends on the designed **lifecycle boundary**.

## 7. The Outermost Worker Boundary Must Start and End Clean

A wrapper explicitly handling each job:

```java
public final class TenantJobBoundary {

    private final TenantWorkerService workerService;

    public TenantJobBoundary(TenantWorkerService workerService) {
        this.workerService = workerService;
    }

    public void run(TrustedJob job) {
        String tenantId = job.tenantId();

        if (TenantContext.peek() != null) {
            // Log alert/metric about lingering context.
            // Never reuse the stale tenant.
            TenantContext.clear();
        }

        try (TenantContext.Scope ignored =
                TenantContext.use(tenantId)) {
            workerService.process(job.id());
        } finally {
            // Outermost task boundary: clean even on error paths.
            TenantContext.clear();
        }
    }
}
```

`TrustedJob` represents a verified payload from the job store/queue; `tenantId` must never come arbitrarily from someone else's input.

### Why Use Both `use()` and `clear()`?

`use()` provides structured scoping and nested call support. `clear()` at the end of the outer boundary guarantees pooled threads carry no tenant into the **next task**.

If your system has nested executor/task wrappers that legitimately maintain an outer context while the parent runs, define exact lifecycles so an inner task does not wipe out a live parent's context. The **clear at outermost task boundary** rule applies when a worker thread completes an independent task.

## 8. Watch Out: Tenant Must Exist Before the Transaction/`Session` Opens

Wrong code:

```java
@Transactional
public void runJob(TrustedJob job) {
    TenantContext.set(job.tenantId());

    // Transaction advice may have already opened/bound the EntityManager
    // or connection before entering the method body.
    repository.findAll();
}
```

In Spring proxy mode, the transaction interceptor runs **before the method body**. Depending on the transaction manager, creating/binding the `EntityManager` or acquiring the JDBC connection may already have occurred with a missing or stale tenant context.

Consequences:

- Hibernate `Session` is created with the wrong tenant.
- `CurrentTenantIdentifierResolver` returns the old tenant.
- Routing `DataSource` picks the wrong DB.
- JDBC connection sets the wrong schema.

**Never assume setting `ThreadLocal` on the first line of a `@Transactional` method is always early enough.**

### Correct Pattern: Set Context in an Outer Bean, Call an Inner Transactional Bean

```text
TenantJobBoundary (not @Transactional)
    |
    |-- verify tenant
    |-- TenantContext.use(tenant)
    |
    v
TenantWorkerService (@Transactional, Spring proxy)
    |
    |-- create/bind EntityManager for tenant
    |-- acquire right Connection
    |-- query and commit
    |
    v
return -> close Scope -> clear
```

## 9. Complete Spring Pattern: Dispatcher + Transactional Worker

DTO:

```java
public record TrustedJob(
    long id,
    String tenantId,
    String requestedByUserId
) {}
```

Boundary:

```java
@Service
public class TenantJobDispatcher {

    private final TenantTransactionalWorker worker;

    public TenantJobDispatcher(TenantTransactionalWorker worker) {
        this.worker = worker;
    }

    public void dispatch(TrustedJob job) {
        String tenantId = job.tenantId();
        // Verify signature/source and job access permissions at the right layer.

        try (TenantContext.Scope ignored =
                TenantContext.use(tenantId)) {
            worker.process(job.id());
        } finally {
            TenantContext.clear();
        }
    }
}
```

Worker:

```java
@Service
public class TenantTransactionalWorker {

    private final InvoiceRepository repository;

    public TenantTransactionalWorker(InvoiceRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public void process(long jobId) {
        String tenantId = TenantContext.requireCurrent();

        List<Invoice> invoices =
            repository.findPendingForTenant(tenantId);

        for (Invoice invoice : invoices) {
            invoice.markProcessed();
        }
    }
}
```

This pattern assumes `InvoiceRepository.findPendingForTenant` is a repository method with tenant predicates or matching Hibernate tenancy routing, and `Invoice.markProcessed()` is domain-defined.

### Why Separate Two Beans?

`TenantJobDispatcher.dispatch` is **not transactional**: it sets the tenant first.

`TenantTransactionalWorker.process` is a separate bean: invoking it through its Spring proxy opens the transaction after the tenant is already present.

`TenantContext.clear` runs after the transactional method returns or throws—that is, after normal transaction completion.

In production, also add outermost thread cleanup and job failure/retry handling. Never share an entity manager or transaction from caller to worker.

## 10. Self-Invocation and Bypassing the Spring Proxy

Wrong:

```java
@Service
public class TenantJobService {

    public void start(TrustedJob job) {
        try (var ignored = TenantContext.use(job.tenantId())) {
            this.process(job.id());
        }
    }

    @Transactional
    public void process(long id) {
        // May fail to open a transaction due to self-invocation.
    }
}
```

With Spring AOP's default proxy mode, `this.process(...)` skips the proxy, so `@Transactional` can be bypassed.

Similarly, `this.processAsync(...)` can bypass `@Async`.

Preferred solution:

- Dispatcher bean.
- Separate worker bean injected by Spring.
- Transaction annotation on methods invoked through the proxy.
- Integration tests verifying the transaction is active and the tenant is right.

Never instantiate a service manually with `new` expecting Spring to intercept its annotations.

## 11. `@Async` Runs on Another Thread: Does Not Carry the Tenant `ThreadLocal`

Example:

```java
@Transactional
public void acceptInvoice(long invoiceId, String tenantId) {
    TenantContext.set(tenantId);
    asyncWorker.processAsync(invoiceId);
}
```

Even when the request thread has the right tenant, `@Async` typically runs on an executor thread:

```text
http-1:   TenantContext = tenant-A
worker-7: TenantContext = null or stale tenant-B
```

There is no default contract copying the caller's `ThreadLocal` to the worker.

### Never Pass Live Hibernate Objects

```java
asyncWorker.processAsync(managedInvoice); // Strongly discouraged.
```

The entity may detach once the request finishes; lazy properties can fail; `Session` and `EntityManager` are not thread-safe.

Replace with:

```java
asyncWorker.processAsync(
    new InvoiceJobCommand(invoiceId, trustedTenantId)
);
```

The worker uses the command to set context and **reload the entity inside a fresh transaction**.

## 12. `@Async` Pattern with the Tenant Boundary in the Right Place

Outer async bean:

```java
public record InvoiceJobCommand(
    long invoiceId,
    String tenantId,
    long jobId
) {}

@Service
public class InvoiceAsyncWorker {

    private final TenantInvoiceProcessor processor;

    public InvoiceAsyncWorker(TenantInvoiceProcessor processor) {
        this.processor = processor;
    }

    @Async("tenantExecutor")
    public CompletableFuture<Void> processAsync(
            InvoiceJobCommand command) {

        try (TenantContext.Scope ignored =
                TenantContext.use(command.tenantId())) {
            processor.process(command.invoiceId(), command.jobId());
            return CompletableFuture.completedFuture(null);
        } finally {
            TenantContext.clear();
        }
    }
}
```

Transactional inner bean:

```java
@Service
public class TenantInvoiceProcessor {

    private final InvoiceRepository repository;

    public TenantInvoiceProcessor(InvoiceRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public void process(long invoiceId, long jobId) {
        String tenantId = TenantContext.requireCurrent();

        Invoice invoice =
            repository.findByTenantIdAndId(tenantId, invoiceId)
                .orElseThrow();

        invoice.markProcessed(jobId);
    }
}
```

This pattern suits **in-process async**. It does not guarantee task durability if the process crashes. For work that must never be lost, use a durable job table/queue or transactional outbox.

### Preconditions

- `@EnableAsync` and the named executor are configured.
- The `@Async` method is called through a Spring proxy from another bean.
- The command's tenant ID is trusted or already authorized.
- No transaction/Session opens before `TenantContext.use`.
- The transactional worker never shares a Session with the caller.
- Cleanup runs in `finally`, even on exceptions.

## 13. Configuring a Bounded `ThreadPoolTaskExecutor`

Example:

```java
@Configuration
@EnableAsync
public class TenantAsyncConfig {

    @Bean("tenantExecutor")
    public ThreadPoolTaskExecutor tenantExecutor() {
        ThreadPoolTaskExecutor executor =
            new ThreadPoolTaskExecutor();

        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(8);
        executor.setQueueCapacity(100);
        executor.setThreadNamePrefix("tenant-worker-");
        executor.setRejectedExecutionHandler(
            new ThreadPoolExecutor.AbortPolicy()
        );
        executor.initialize();
        return executor;
    }
}
```

Illustrative imports:

```java
import java.util.concurrent.ThreadPoolExecutor;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.annotation.EnableAsync;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;
```

Why is a bounded pool needed?

1. Each worker transaction can hold a DB connection.
2. Too many workers can exhaust the HikariCP pool and starve primary requests.
3. One large tenant can congest smaller tenants.
4. Overly large queues make backlogs hard to control.
5. Executor queues live only in memory and are not durable.

`corePoolSize=4`, `maxPoolSize=8`, and `queueCapacity=100` are **illustrative values**—tune them to your database/connection capacity and service-level objectives.

## 14. `TaskDecorator`: Controlled Metadata Propagation

Spring's `TaskDecorator` lets you wrap tasks executed by the executor. It can capture the tenant ID at submit time, install the right tenant on the worker, and clean up afterward.

Illustrative pattern:

```java
executor.setTaskDecorator(task -> {
    String capturedTenant = TenantContext.peek();

    return () -> {
        // The task boundary clears any lingering context.
        if (TenantContext.peek() != null) {
            // Emit metric/alert about stale state.
            TenantContext.clear();
        }

        try {
            if (capturedTenant != null) {
                try (TenantContext.Scope ignored =
                        TenantContext.use(capturedTenant)) {
                    task.run();
                }
            } else {
                task.run(); // Worker must fail closed if tenant is required.
            }
        } finally {
            TenantContext.clear();
        }
    };
});
```

Add this code **before `executor.initialize()`** in the bean configuration.

### Benefits

- Propagates a verified tenant value through a managed executor.
- Never passes `EntityManager`, connections, or transactions.
- Cleans up even if the task throws an exception.
- Fits well when many valid `@Async` calls share the same policy.

### Limitations and Trade-Offs

- Applies only to tasks **actually submitted to the decorated executor**.
- Does not cover `CompletableFuture.supplyAsync(...)` using the common pool unless you pass the executor.
- Does not cover manual `new Thread(...)` or other executors.
- Capturing `ThreadLocal` at submit time can be wrong if the caller context is already stale.
- For background jobs pulled from a persistent queue, the tenant must come from the **trusted job record**, not the dispatcher's incidental context.
- A task lacking a tenant must never pick a default tenant.

This is a propagation solution for **trusted per-task metadata**, not an entire isolation policy.

## 15. Choosing Where to Set the Tenant: Decorator or Command?

Two common approaches:

| Approach | Tenant source | Best fit |
|---|---|---|
| `TaskDecorator` captures context | Tenant on submitter thread | In-process handoff from an authenticated request |
| Job command + outer worker boundary | `tenantId` in trusted payload/job record | Queues, scheduled jobs, retries after restart, distributed workers |

**Never blindly enable both** if a task might receive two different tenants.

Example:

```text
Submitter ThreadLocal = tenant-A
Job payload tenantId = tenant-B
```

If the decorator sets A while the worker command sets B, treat that as a **conflict** to detect and log rather than silently flipping back and forth. Define **one source of truth** per task type and assert consistency.

For durable jobs, prefer the tenant stored in the validly created/authorized job row and re-check it when claiming the job.

## 16. Never Use `InheritableThreadLocal` for Worker Pools

`InheritableThreadLocal` copies values from the parent thread **when the child thread is created**, not when **each task** is submitted.

In a thread pool:

```text
Pool creates worker-1 while tenant-A is active
  -> worker-1 may inherit A

Later:
  submit job B
  submit job C
  -> worker-1 still holds the inherited value
```

This makes leaks even less predictable because worker threads are spawned at unrelated times from task execution.

Never treat `InheritableThreadLocal` as a safe tenant propagation mechanism for pools, `@Async`, or async pipelines.

### Same with `CompletableFuture`

```java
CompletableFuture.supplyAsync(() -> loadInvoices());
```

normally uses the common `ForkJoinPool` when no executor is supplied. There is no guarantee the caller's tenant is forwarded, and the task runs in a pool outside your control.

If in-process async is genuinely needed:

```java
CompletableFuture.supplyAsync(
    () -> runWithTrustedTenant(command),
    tenantExecutor
);
```

Ensure the wrapper sets and cleans up the tenant inside the task; merely passing an arbitrary executor is not enough.

## 17. Virtual Threads Do Not Eliminate Tenant Scoping

With virtual threads on supporting Java/Spring versions, each task gets its own virtual thread rather than reusing platform threads the way a fixed pool does.

This changes the reuse model, yet:

- Context must still be established properly before `Session`/transaction.
- Never transfer transactions or `EntityManager`s across threads.
- Job payloads still need a trusted tenant.
- Missing tenants must still fail closed.
- Executor/connection pools and database capacity remain finite.
- Libraries may use `ThreadLocal` or context propagation whose semantics must be verified.

Never translate "using virtual threads" into "multi-tenancy is automatically safe."

## 18. `@Scheduled` Has No Request Tenant to Inherit

A periodic task:

```java
@Scheduled(fixedDelay = 60_000)
public void expireInvoices() {
    // Scheduler is not an HTTP request for a specific tenant.
}
```

If all tenants must be processed, design an **orchestration loop over valid tenants**:

```java
@Component
public class InvoiceExpirationScheduler {

    private final TenantRegistry tenantRegistry;
    private final TenantJobDispatcher dispatcher;

    @Scheduled(fixedDelay = 60_000)
    public void run() {
        for (String tenantId : tenantRegistry.activeTenantIds()) {
            TrustedJob job =
                tenantRegistry.createExpirationJob(tenantId);
            dispatcher.dispatch(job);
        }
    }
}
```

This assumes `TenantRegistry` and `createExpirationJob` are authorized services fetching active tenants and creating jobs. Never query a tenant DB before the tenant context is set, and never wrap all tenants in one long transaction.

### Separate Transactions per Tenant

```text
Scheduler:
  tenant A -> transaction A -> commit -> cleanup
  tenant B -> transaction B -> commit -> cleanup
  tenant C -> transaction C -> commit -> cleanup
```

Never carry the same Hibernate `Session` across three tenants. On every pass, pick the tenant before opening a `Session`/connection.

## 19. Message Consumers and Tenant Context

Consumer:

```java
@KafkaListener(topics = "invoice-jobs")
public void handle(InvoiceJobMessage message) {
    // No HTTP request context.
}
```

In a message consumer, the tenant must come from:

- A verified, trusted event envelope.
- A message/job record loaded from an authorized source.
- Controlled aggregate lookups or trusted routing metadata.

Never assume a `tenantId` header is automatically trustworthy if the producer is unauthenticated or external parties can publish to the topic.

### Handling Pattern

```java
public void handle(InvoiceJobMessage message) {
    TrustedJob job = jobService.loadAndAuthorize(message.jobId());

    try (TenantContext.Scope ignored =
            TenantContext.use(job.tenantId())) {
        transactionalWorker.process(job.id());
    } finally {
        TenantContext.clear();
    }
}
```

If a Kafka listener method is annotated directly with `@Transactional` and the transaction starts **before setting the tenant**, the wrong context can be opened. Keep the non-transactional outer message handler cleanly separated from the inner transactional service.

## 20. HTTP Requests: Tenant Must Be Established from a Trusted Source

Anti-pattern:

```java
String tenantId = request.getHeader("X-Tenant-Id");
TenantContext.set(tenantId);
```

Clients can alter headers at will. If data routing relies solely on that value, attackers can switch tenants.

A better approach:

1. Authenticate the request.
2. Read the verified tenant membership/claim or trusted route mapping.
3. Verify the user has permission to operate on the requested tenant.
4. Set the tenant context before opening repositories/transactions.
5. Clean up in `finally` when the request lifecycle completes.

### Illustrative Filter

```java
@Component
public class TenantRequestFilter extends OncePerRequestFilter {

    private final TenantAuthorizationService authorization;

    public TenantRequestFilter(
            TenantAuthorizationService authorization) {
        this.authorization = authorization;
    }

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain)
            throws ServletException, IOException {

        String tenantId =
            authorization.resolveAuthorizedTenant(request);

        try (TenantContext.Scope ignored =
                TenantContext.use(tenantId)) {
            chain.doFilter(request, response);
        } finally {
            TenantContext.clear();
        }
    }
}
```

`TenantAuthorizationService.resolveAuthorizedTenant` is a **hypothetical helper** that must enforce real permissions from the authenticated identity, not simply echo a request header.

### Filter Ordering and Async Servlets

The tenant filter must run before `EntityManager`/connection creation or any persistence access. Open EntityManager in View (OSIV), security filters, and asynchronous servlet dispatches make ordering/lifecycles trickier.

With servlet async dispatches and tasks offloaded to other threads, **never rely on a single `doFilterInternal` on the request thread covering every worker**; use controlled async task boundaries/context propagation and test filter dispatch configurations.

## 21. How Does the Hibernate Tenant Resolver Obtain the Tenant?

Hibernate offers `CurrentTenantIdentifierResolver` to determine the current tenant ID when creating/looking up a `Session` per configuration.

Conceptual example:

```java
import org.hibernate.context.spi.CurrentTenantIdentifierResolver;

public final class ThreadTenantResolver
        implements CurrentTenantIdentifierResolver<String> {

    @Override
    public String resolveCurrentTenantIdentifier() {
        return TenantContext.requireCurrent();
    }

    @Override
    public boolean validateExistingCurrentSessions() {
        return true;
    }
}
```

Generic type parameters and resolver registration depend on Hibernate ORM version and bootstrapping; this example targets versions using `CurrentTenantIdentifierResolver<String>`.

### Limitations to Remember

- The resolver **does not authenticate** the tenant.
- The resolver only reads whatever tenant the application supplied/prepared.
- If `ThreadLocal` retains an old tenant, the resolver returns the old tenant too.
- Mutating `ThreadLocal` after the `Session` is created does not switch the `Session`'s DB/schema.
- Some Sessions opened with explicit tenant IDs may not consult the resolver on every bootstrap path.

**The resolver cannot fix a broken context lifecycle.** It is simply the bridge forwarding an already-determined tenant to Hibernate.

## 22. `validateExistingCurrentSessions()` Is Not a Permission Check

`validateExistingCurrentSessions()` tells Hibernate whether to compare the requested tenant ID against an existing current `Session` in the current-session context (per version-specific contracts).

It can help catch attempts to reuse the same current `Session` with a different tenant ID.

However:

- It is not authorization.
- It does not check whether the user belongs to the tenant.
- It does not cover all `openSession()` or `EntityManager` lifecycles.
- It does not guarantee `ThreadLocal` is always cleaned up.
- It does not replace tests for thread pools and `Session` reuse.

Do not turn on `validateExistingCurrentSessions=true` and claim cross-tenant access is now prevented.

## 23. Hibernate Multitenancy Configuration Differs Across Versions

Hibernate ORM provides multiple ways to configure tenant resolution:

- `CurrentTenantIdentifierResolver`.
- `MultiTenantConnectionProvider` for selecting/routing connections in database/schema tenancy.
- Explicit tenant identifiers passed when opening a `Session` via builder APIs.
- `@TenantId` for discriminator/shared-table tenancy in supporting versions.
- JPA/Spring Data and tenant context integration in application infrastructure.

Because APIs, property keys, and bootstrapping details changed across Hibernate 5.x/6.x/7.x, never copy a config snippet from another version without verifying Javadocs and runtime dependencies.

Check version:

```java
String ormVersion =
    org.hibernate.Version.getVersionString();
```

Then consult matching documentation and verify with integration tests on your target DB.

## 24. Explicit Tenant Identifier When Opening a `Session`

Instead of having a resolver read `ThreadLocal`, some APIs allow passing the tenant explicitly:

```java
try (Session session = sessionFactory.withOptions()
        .tenantIdentifier(trustedTenantId)
        .openSession()) {

    Transaction tx = session.beginTransaction();
    try {
        List<Invoice> invoices = session.createQuery(
            "from Invoice",
            Invoice.class
        ).getResultList();
        tx.commit();
    } catch (RuntimeException ex) {
        tx.rollback();
        throw ex;
    }
}
```

This is a clean approach when you want **the tenant as an explicit parameter** for a Session processing a background task.

### Never Open a Session for Tenant A While Switching `ThreadLocal` to B

The tenant identity of a `Session`/connection must never be treated as a mutable per-query parameter. Once a Session is open for tenant A, never flip `ThreadLocal` to B and keep using that Session.

Each unit of work/`Session` must bind to **one fixed tenant**. To work on B, close/complete Session A and open a new Session for B.

### Explicit Sessions Also Require Authorization

`tenantIdentifier(...)` does not check permissions. Pass `trustedTenantId` only after verifying source and access rights.

## 25. `MultiTenantConnectionProvider` and JDBC Connection State

In schema-per-tenant, Hibernate uses `MultiTenantConnectionProvider` to acquire a connection for a specific tenant.

Concept:

```text
Tenant identifier = tenant-A
      |
      v
MultiTenantConnectionProvider.getConnection(A)
      |
      v
Connection selects schema A
      |
      v
Hibernate SQL
      |
      v
releaseConnection(A, connection)
      |
      v
Reset schema/connection session state
      |
      v
Return connection to pool
```

If a connection after job A still holds `search_path = tenant_A` when returned to the pool, job B can receive that very connection and **use the wrong schema** if the provider fails to restore state properly.

`ThreadLocal` cleanup and connection reset are **two independent responsibilities**.

## 26. Resetting Schema in `finally` When Releasing a Connection

Simple example illustrating the principle (not a complete interface implementation):

```java
Connection acquireForTenant(String tenantId)
        throws SQLException {

    Connection connection = dataSource.getConnection();

    try {
        String schema = schemaRegistry.requireAllowedSchema(tenantId);
        connection.setSchema(schema);
        return connection;
    } catch (SQLException | RuntimeException ex) {
        connection.close();
        throw ex;
    }
}

void releaseForTenant(Connection connection)
        throws SQLException {
    try {
        connection.setSchema("public");
    } finally {
        connection.close();
    }
}
```

In this snippet, `public` is simply the default schema **of a hypothetical PostgreSQL setup**. Never use it blindly on another DB or an application where `public` also holds sensitive data.

### Critical Conditions

- `schemaRegistry.requireAllowedSchema` maps the tenant ID to an **allowlisted** schema rather than concatenating input into SQL identifiers.
- `Connection.setSchema` support varies by JDBC driver/database.
- Databases using `SET search_path` or custom session contexts must reset accordingly.
- If resetting fails, the connection may be unsafe to return to the pool; follow pool/provider discard/eviction policies.
- Resetting may require handling transaction state before reusing the connection.
- Always test against a real pool, not just one fresh connection per test.

**Never assume `connection.close()` on a pooled connection clears all custom session variables or schema states** unless pool/driver documentation and integration tests prove it.

## 27. Never Mix Tenants on the Same JDBC Transaction

A transaction:

```text
BEGIN
  query tenant A
  switch ThreadLocal to tenant B
  query tenant B
COMMIT
```

may be using the **exact same connection** bound to the transaction and the same tenant-A Hibernate Session. Changing `ThreadLocal` does not switch schemas/connections or reset the Persistence Context.

### Why Is This Dangerous?

- The identity map can hold colliding entity IDs from A and B.
- SQL can run on schema A even though `ThreadLocal` says B.
- Dirty checking can flush stale entities into unexpected places.
- A JDBC transaction is never split automatically per tenant.

Prefer:

```text
Tenant A:
  set A -> open tx A -> work A -> commit -> close -> clear

Tenant B:
  set B -> open tx B -> work B -> commit -> close -> clear
```

If business logic must modify multiple tenants in one operation, use coordination/sagas or purposefully designed distributed handling; never expect one Hibernate Session to perform atomic cross-tenant work.

## 28. Persistence Context and Identity Map Have Tenant Boundaries Too

In a stateful `Session`, Hibernate tracks entities by identity inside the Persistence Context.

Suppose two tenants both have `Invoice#1001`.

If a tenant-A Session loaded:

```java
Invoice invoiceA = session.find(Invoice.class, 1001L);
```

never flip `ThreadLocal` to B and run:

```java
Invoice invoiceB = session.find(Invoice.class, 1001L);
```

expecting `invoiceB` to always be tenant B's row.

`session.find` may return the entity already sitting in the identity map or use the tenant identity bound to Session A.

### Principle

**One Persistence Context belongs to one tenant/unit of work.** Never reuse a context across tenants, even when service methods are "read-only" and IDs look similar.

Spring `@PersistenceContext` typically injects a proxy that resolves the `EntityManager` per active transaction. That still does not permit sharing a concrete `EntityManager` or single transaction across tenants.

## 29. `ThreadLocal` Cleanup Does Not Replace `Session` Cleanup

Wrong:

```java
Session session = factory.openSession();
TenantContext.set("tenant-A");
// ...
TenantContext.clear();

TenantContext.set("tenant-B");
// Reuses the session already created for A.
```

`TenantContext.clear()` only removes the `ThreadLocal` value; it **does not close the Session**, roll back the transaction, or make the connection switch schemas.

Best practices:

- Use `try-with-resources` for manually opened Sessions.
- Commit/roll back transactions cleanly.
- Use Spring-managed transactional services for standard JPA.
- Close the Session before exiting the tenant scope.
- Clear the tenant in the outermost `finally`.

Ideal sequence:

```text
Validate tenant
  -> set tenant
  -> open Session / begin transaction
  -> work
  -> commit/rollback
  -> close Session / release connection
  -> clear tenant
```

## 30. Spring `@Transactional` and `@Async`: Separate Boundaries

Imperative Spring `@Transactional` typically binds transaction resources to the **current thread**.

`@Async` shifts method execution to a **different executor thread** when called through a Spring proxy.

A request method:

```java
@Transactional
public void createInvoice(...) {
    repository.save(invoice);
    asyncFacade.processAsync(invoiceId);
}
```

does not hand off the request's transaction to the worker. If the worker starts before commit, it will not even see the new `Invoice`.

### Better

- Commit the business transaction before workers depend on the data.
- Consider `@TransactionalEventListener(AFTER_COMMIT)` for in-process handoffs.
- When jobs must never be lost, persist a transactional outbox/job row in the same transaction.
- Workers create **their own transaction**, tenant scope, and Session.

### `AFTER_COMMIT` Does Not Guarantee Durability

If the process crashes after DB commit yet before enqueuing/running the task, an in-memory event is lost. An outbox persists the work intent durably so dispatchers can retry.

Never rely on `Thread.sleep` to "wait for commit"; that is a race condition, not synchronization.

## 31. Difference Between Tenant and Actor in Jobs

A job may be initiated by a user in tenant A and executed hours later by a service account.

Payload:

```java
public record JobMetadata(
    long jobId,
    String tenantId,
    String requestedByUserId,
    String traceId
) {}
```

Inside the worker:

- `tenantId`: governs data isolation and routing.
- `requestedByUserId`: audits who initiated the job.
- `servicePrincipal`: the worker's execution permissions.
- `traceId`: links logs and traces.

Never substitute user ID for tenant ID, or pull "current logged-in user" from `SecurityContext` on a background thread to infer the tenant.

### Authorization at Enqueue Time vs. Execution Time

One system checks permissions when creating the job and lets the job finish even if the user logs out. Another system re-validates permissions when the worker executes.

These choices carry different business semantics. Specify and audit the policy explicitly—**never let a missing `SecurityContext` in a worker decide policy by accident**.

## 32. `SecurityContext` and MDC Are Not Transaction Contexts

Spring Security uses `SecurityContextHolder`; logging uses MDC:

```java
SecurityContextHolder.getContext()
                     .getAuthentication();
MDC.get("traceId");
```

Often these are `ThreadLocal`-backed. They can be propagated across executors using:

- Delegating `SecurityContext` wrappers provided by Spring Security.
- A `TaskDecorator` for MDC or approved metadata.
- Distributed tracing/context propagation libraries.

**Never do**:

```text
Copy all ThreadLocals
  including EntityManager/Session/Connection/transaction
```

because transactions cannot be arbitrarily transferred across threads while preserving Hibernate/Spring guarantees.

Rather than cloning every context, pass a controlled **minimal dataset** and create transactions inside the worker thread.

## 33. MDC Cleanup Matters Even Though It Is Only for Logs

Suppose `worker-1` handles:

```text
Job A:
  tenantId=A, traceId=trace-A

Job B:
  tenantId=B, traceId=trace-B
```

If MDC is not cleaned up, B's logs can carry A's tags, misleading incident investigations or leaking organization metadata.

Pattern:

```java
Map<String, String> captured = MDC.getCopyOfContextMap();

Runnable wrapped = () -> {
    try {
        MDC.clear();
        if (captured != null) {
            MDC.setContextMap(captured);
        }
        delegate.run();
    } finally {
        MDC.clear();
    }
};
```

For nested executions on the same thread, saving/restoring the previous MDC may be needed. For **outermost independent executor tasks**, clearing in `finally` prevents leaks into the next task.

Never use MDC as the source of truth deciding the database tenant. Logging contexts can be modified or overridden for observability purposes.

## 34. Never Treat `@Filter` as Absolute Tenant Security

An application may use Hibernate dynamic filters:

```java
@FilterDef(
    name = "tenantFilter",
    parameters = @ParamDef(
        name = "tenantId",
        type = String.class
    )
)
@Filter(
    name = "tenantFilter",
    condition = "tenant_id = :tenantId"
)
@Entity
public class Invoice {
    @Id private Long id;
    @Column(name = "tenant_id")
    private String tenantId;
}
```

And:

```java
session.enableFilter("tenantFilter")
       .setParameter("tenantId", tenantId);
```

Filters apply to many entity queries, yet note:

- Direct `find(id)` and to-one identifier loads may skip filters by default in Hibernate 6.6/7.x if `applyToLoadByKey=false`.
- Entities/collections already loaded into the Persistence Context are not revoked when changing filters.
- Native SQL/`JdbcTemplate` do not inherit filters automatically.
- Bulk DML requires checking scope separately.
- If a worker forgets to enable the filter in a fresh Session, queries run unfiltered.

### Proper Solutions for Shared-Table Tenants

- Use a Hibernate tenant discriminator mapping appropriate for your version (e.g., `@TenantId` if applicable).
- For sensitive queries, verify explicit tenant predicates.
- Use tenant-scoped composite keys/foreign keys when needed.
- Consider database RLS as an extra defense layer if the topology supports it.
- Write tests for direct lookups, lazy relations, native SQL, and bulk operations.

Never use `ThreadLocal` + `@Filter` as the **sole security boundary** when strict isolation is required.

## 35. `@TenantId` with Shared-Table Multi-Tenancy

Hibernate 6.x/7.x supports `@TenantId` to declare a tenant discriminator in supported mappings.

Example:

```java
@Entity
@Table(name = "invoices")
public class Invoice {

    @Id
    private Long id;

    @TenantId
    @Column(name = "tenant_id", nullable = false)
    private String tenantId;

    private BigDecimal amount;
}
```

Hibernate uses the Session's tenant ID when writing and filtering entities under discriminator multitenancy, avoiding complete reliance on every service remembering to enable a dynamic filter.

However:

- Features, mapping constraints, and bulk/native operation support must be verified against your version.
- Never allow clients to pick the tenant ID freely.
- Connections/Sessions must still be created with the right tenant.
- Never run unscoped raw native SQL assuming `@TenantId` rewrites it automatically.
- Row-level constraints and tenant-scoped foreign keys are still needed in the database.

`@TenantId` does not replace authentication/authorization, though it is cleaner than optional enable/disable filters for certain shared-table designs.

## 36. Database Row-Level Security

On databases supporting RLS like PostgreSQL, policies can make the database itself restrict rows accessible to a DB session.

Concept:

```sql
SELECT *
FROM invoices
WHERE tenant_id = current_setting('app.tenant_id');
```

With PostgreSQL, an RLS policy can reference a similar session setting, though concrete designs must address:

- Who is permitted to set `app.tenant_id`?
- Using `SET LOCAL` inside transactions or custom session variables?
- How to prevent session settings from leaking when connections return to the pool?
- Do DB roles have RLS bypass or table-owner privileges?
- Are native SQL and background jobs covered?
- Can another tenant be set arbitrarily via JDBC SQL?

**RLS is stronger than app-level filters across many SQL paths**, yet if the application DB role can set arbitrary tenants without auth binding, it can still hit the wrong tenant. Design defense in depth.

## 37. Connection Pools Must Reset Custom DB Session State Too

A pooled JDBC connection can retain many states:

- Current schema/catalog.
- Auto-commit and transaction isolation.
- Read-only mode.
- Session variables / custom `SET`.
- Temporary tables / session-level settings.
- Role / `search_path`.
- Time zones or vendor-specific settings.

Clearing `ThreadLocal` in Java is not enough. After using connection A, connection state must be reset per policy/provider before returning to the pool.

### Trap When Resetting Only in the Success Path

```java
Connection c = pool.getConnection();
c.setSchema(schemaA);
doWork(c); // Throws exception.
c.setSchema(defaultSchema);
c.close();
```

If `doWork` fails, reset/close may never execute.

Use `try/finally`, and if resetting fails, remove/evict or close the broken connection per the pool's contract rather than returning an unsafe connection.

### When Should the Schema Be Set?

Right after acquiring the connection and before any tenant-sensitive query or prepared statement. If a transaction already used the connection, changing schemas mid-transaction is a dangerous mutation to avoid.

## 38. L2 Cache Is Not a Tenant Boundary and Must Be Tested

Hibernate's second-level cache stores entity/collection data shared across Sessions.

In standard Hibernate multi-tenancy, provider/cache key designs can include the tenant identifier per API, yet do not infer that **all custom cache keys or filter-based tenancies** are partitioned properly.

Example:

```text
Tenant A: Invoice#1001 = 500000
Tenant B: Invoice#1001 = 900000
```

If a custom layer keys caches solely by `entityName + id`, data for A and B can overwrite or bleed into each other.

### What to Verify

- Hibernate multitenancy cache key semantics for your version.
- Cache region names, tenant identifiers, and custom cache implementations.
- Whether application-level caches (Caffeine/Redis) include the tenant in keys.
- Compatibility of collection caches with dynamic filters.
- Tenant scope of cache evictions/updates.
- Whether switching requests A → B on a pooled thread interacts with cached Session/data.

In custom keys, you typically need:

```text
cache key = tenantId + entityType + entityId (+ version/scope)
```

Never allow a missing tenant to implicitly form a "global cache key" for private data.

## 39. JPA `EntityManager` Proxies and `Session` Lifecycles

A singleton Spring service:

```java
@PersistenceContext
private EntityManager entityManager;
```

normally receives a shared proxy that resolves the `EntityManager` per transaction/thread. Spring supports this.

However, that **does not** mean a concrete `EntityManager` or Hibernate `Session` created by:

```java
EntityManager em = emf.createEntityManager();
```

can be shared concurrently across tasks.

Never place `em`, `session`, or managed entity graphs into queues or DTOs.

In every background job:

1. Obtain a trusted tenant ID.
2. Install the tenant context.
3. Enter a transactional bean or open a fresh `Session` with an explicit tenant.
4. Load data for the tenant.
5. Commit/roll back.
6. Close/release resources.
7. Clean up the tenant context.

## 40. Open EntityManager in View and Filter Ordering

In some Spring web configurations, Open EntityManager in View (OSIV) keeps the `EntityManager` open throughout the HTTP request for lazy loading at the view/controller layer.

With multi-tenancy, this raises a vital question:

> Has the tenant been resolved before OSIV creates the `EntityManager`?

If the tenant is set only in the controller or service, it can be **too late** for an `EntityManager` already created/bound earlier.

### Approach

- Check exact filter/interceptor ordering.
- Place tenant authentication/routing ahead of ORM resource acquisition.
- Consider turning off OSIV if domain/services manage fetching completely.
- Never rely on lazy loading during JSON serialization as a substitute for data-access authorization.
- Inspect nested servlet/async dispatches.

Never assume "because OSIV is on, tenant context follows the request automatically" without checking Session creation order and participating threads.

## 41. `@TransactionalEventListener` After Commit and Tenant Context

A service:

```java
@Transactional
public void createInvoice(...) {
    repository.save(invoice);
    publisher.publishEvent(
        new InvoiceCreatedEvent(invoice.getId(), tenantId)
    );
}
```

Listener:

```java
@TransactionalEventListener(
    phase = TransactionPhase.AFTER_COMMIT
)
public void afterCommit(InvoiceCreatedEvent event) {
    asyncFacade.processAsync(event);
}
```

`AFTER_COMMIT` prevents the async worker from reading an **uncommitted** invoice, yet:

- The listener may run while Spring transaction resources/synchronizations are finalizing.
- Never perform extra DB writes inside the callback assuming the committed transaction will commit again.
- Async workers on other threads must set the tenant from the event payload and open a fresh transaction.
- Events not durably persisted can be lost if the app crashes after commit.

When work cannot be lost, persist an outbox event/job row inside the original transaction and dispatch after commit.

## 42. Tenant Payload in a Transactional Outbox

Example table:

```sql
CREATE TABLE outbox_events (
    id BIGINT PRIMARY KEY,
    tenant_id VARCHAR(64) NOT NULL,
    aggregate_id BIGINT NOT NULL,
    event_type VARCHAR(80) NOT NULL,
    payload_json TEXT NOT NULL,
    status VARCHAR(20) NOT NULL
);
```

Inside the transaction writing Invoice:

```text
BEGIN tenant A
  INSERT invoice tenant A
  INSERT outbox_event tenant A
COMMIT
```

Dispatcher:

```text
load trusted outbox event
  -> tenantId=A from persisted row
  -> set tenant A
  -> new transaction A
  -> process
  -> mark outcome and clear
```

Outbox patterns usually achieve **at-least-once delivery**, so workers must be idempotent. When retrying job A, always re-execute inside tenant A—never inherit a tenant from the preceding task.

### Metadata from a Trusted Source

If an external message carries a `tenantId` differing from the DB outbox/job row, define a reject/quarantine policy rather than blindly accepting the incoming value.

## 43. Retries Must Have a Fresh Tenant Context and Fresh Transaction

Job A encounters a deadlock:

```text
attempt 1:
  tenant A set
  begin transaction A
  deadlock -> rollback
  close Session
  clear tenant

backoff

attempt 2:
  tenant A set from persisted job
  begin NEW transaction A
  re-read current state
  commit
  clear tenant
```

Do not:

- Reuse a failed transaction/Session.
- Keep the tenant `ThreadLocal` held across the backoff delay if the thread serves other tasks.
- Let a retry pick "current tenant" from a pooled thread.
- Forward a business ID while dropping the tenant ID.

### Which Layer Handles Retries?

With Spring Retry or Resilience4j, verify decorator/advice ordering:

```text
tenant boundary
   -> retry coordinator
       -> transactional worker attempt 1
       -> transactional worker attempt 2
```

Each attempt needs a fresh transaction; the tenant must be set prior to every transaction. When retrying from a durable queue after a restart, re-read the tenant from trusted persisted data.

## 44. Cancellation, Timeouts, and Exceptions Must Leave No Context Behind

Non-success termination paths:

- `RuntimeException`/`SQLException`.
- Executor rejection at submit time.
- `InterruptedException`/cancellation requests.
- Transaction timeouts.
- Worker connection drops.
- Exhausted retries.
- Consumer nacks/dead-letters.

`try/finally` inside the worker guarantees cleanup across normal and exceptional Java control flow. Still:

- If a task is **rejected before running**, the worker wrapper never runs; the caller must handle job state.
- If the process is killed, no cleanup runs; connection pools close with the process, while work needs durable retries.
- Timeouts do not automatically roll back already-committed chunks.
- With nested scopes, clearing at the wrong level can wipe an active outer caller's context.

Each independent task needs **one clearly defined outer cleanup boundary**, rather than scattering `set`/`clear` calls across unrelated methods.

## 45. Parallel Streams and Nested Futures

Example:

```java
List<InvoiceResult> results = invoiceIds.parallelStream()
    .map(this::processInvoice)
    .toList();
```

`parallelStream` can execute work across multiple threads, not all carrying the caller's tenant context. If `processInvoice` reads `ThreadLocal`, results are unreliable.

Similarly:

```java
CompletableFuture.supplyAsync(...)
    .thenApplyAsync(...)
    .thenComposeAsync(...);
```

Each async stage can run on a different thread/executor. Context is not guaranteed across the entire chain.

### Approaches

- Make the tenant part of an immutable command.
- Pass a managed executor to every async stage.
- Wrap every stage needing the database with its own tenant scope and transaction.
- Avoid running JPA `EntityManager`/`Session` inside parallel streams.
- When fanning out, enforce explicit concurrency and DB pool limits.

## 46. Multiple Tenants Inside One Batch Job

A bulk import may contain rows from multiple organizations:

```text
Row 1: tenant-A
Row 2: tenant-B
Row 3: tenant-A
Row 4: tenant-C
```

Anti-pattern:

```java
@Transactional
public void importAll(List<Row> rows) {
    for (Row row : rows) {
        TenantContext.set(row.tenantId());
        repository.save(map(row));
    }
}
```

The transaction/`Session` is already open before the loop; flipping `TenantContext` does not create tenant-appropriate DB connections or transactions.

### Design

1. Verify provenance and authorization for every row/tenant.
2. Partition rows by tenant.
3. For each tenant: enter an **outer tenant boundary**.
4. Open separate chunk transactions for that tenant.
5. Commit/roll back; close `Session`/connection.
6. Clear the tenant before the next tenant.

```text
Partition by tenant
  A: rows [1,3] -> transactions A1, A2...
  B: rows [2]   -> transaction B1...
  C: rows [4]   -> transaction C1...
```

If global all-or-nothing semantics across multiple databases are needed, that is a distributed transaction/saga problem—never solvable with `@Transactional` in one JVM and a mutable `ThreadLocal`.

## 47. One Tenant with Many Jobs: Fairness Limits

Example:

```text
tenant-A: 100,000 pending jobs
tenant-B: 10 pending jobs
tenant-C: 20 pending jobs
```

If a single FIFO executor grabs all of A's jobs first, B and C suffer starvation. Even without leaking tenant context, the system operates unfairly.

Strategies:

- Per-tenant concurrency limits.
- Weighted fair scheduling.
- Partitioned queues and worker quotas.
- Backpressure and rate limiting.
- Bounded transaction/chunk durations.
- Per-tenant queue depth and latency metrics.

**Context isolation** and **resource fairness** are complementary goals that do not replace each other.

## 48. Tests: One Worker Thread Processing A Then B

This is a simple yet vital test.

```java
ExecutorService executor =
    Executors.newSingleThreadExecutor();

try {
    Future<String> first = executor.submit(() -> {
        try (TenantContext.Scope ignored =
                TenantContext.use("tenant-A")) {
            return TenantContext.requireCurrent();
        } finally {
            TenantContext.clear();
        }
    });

    Future<String> second = executor.submit(() -> {
        return TenantContext.peek();
    });

    assertEquals("tenant-A", first.get());
    assertNull(second.get());  // No A left on the worker thread.
} finally {
    executor.shutdownNow();
}
```

This test verifies **Java context cleanup**. It **does not prove** `Session` and DB connection isolation, since it runs no Hibernate queries.

### Failure Test

Run A and throw an exception:

```java
executor.submit(() -> {
    try (var ignored = TenantContext.use("tenant-A")) {
        throw new IllegalStateException("Simulated failure");
    } finally {
        TenantContext.clear();
    }
});
```

Then submit B and verify no `tenant-A` remains. Call `Future.get()` on the failing task to inspect the exception without hanging the test.

## 49. Tests: Proper Connection Routing Under Pool Reuse

With schema-per-tenant, create:

```text
tenant_a.invoices
  id=1001 amount=500000

tenant_b.invoices
  id=1001 amount=900000
```

Test with a tiny connection pool (e.g., max 1 connection) to force reuse:

1. Open tenant A Session, read `Invoice#1001`.
2. Commit/close Session A, return connection.
3. Open tenant B Session, read `Invoice#1001`.
4. Assert B's amount is `900000`.
5. Open tenant A Session again; amount is still `500000`.
6. Repeat with an exception/rollback in A before B begins.
7. Inspect JDBC current schema/`search_path` before and after release.

Do not merely assert `ThreadLocal` is cleared: verify **which schema/database the SQL actually hit**.

## 50. Tests: Shared-Table Query and Mutation Isolation

Seed two tenants with identical business IDs:

```sql
INSERT INTO invoices(tenant_id, invoice_id, amount)
VALUES
('tenant-A', 1001, 500000),
('tenant-B', 1001, 900000);
```

Test:

- HQL/Criteria list queries.
- Direct `find` by ID.
- Lazy `@ManyToOne` and collection loads.
- JPQL/HQL bulk `UPDATE`/`DELETE`.
- Native SQL/`JdbcTemplate`.
- Spring Data `findById`/custom repositories.
- L2/application caches.
- Background tasks after requests.

When using Hibernate tenancy, identifier APIs may need tenant-aware identity keys; align mappings before writing tests.

### Business Assertion Example

In context A, updating `Invoice#1001` changes only row A while row B remains untouched. Even after retries and worker thread reuse, this invariant must hold.

## 51. Tests: Tenant A, B, Exceptions, Cancellation, and Schedulers

Matrix:

| Test | Objective |
|---|---|
| A → B on 1 thread | Never use tenant A for B |
| A throws → B | Cleanup on exception path |
| Task without tenant | Fail closed, no default tenant |
| A → system task → B | System task does not inherit tenant A |
| Concurrent A/B on 2 threads | No cross-context overwrites |
| Nested tenant scope on same thread | Restores previous cleanly or rejects cross-tenant nesting |
| `@Async` with named executor | Proper propagation/cleanup |
| `CompletableFuture` common pool | Confirm no reliance on implicit propagation |
| `@Scheduled` without request | Each tenant gets isolated scope |
| Message retry after restart | Tenant read from durable record |
| RLS/session variable | Reset after every connection |
| L2 cache hit/miss | Zero cross-tenant cached data |

Run against your real DB vendor/version when verifying `Connection.setSchema`, tenant discriminators, or RLS. H2/in-memory databases do not always mirror PostgreSQL/MySQL/Oracle semantics.

## 52. Logging/Observability When Stale Context Is Detected

A system should maintain:

- `tenantId` from trusted context on key logs (properly redacted).
- `jobId`, `traceId`, `attempt`.
- `tenant-context-missing` metric.
- `stale-context-found-at-task-start` metric.
- Tenant mismatch metric between command and Session/connection.
- Per-tenant DB connection acquisition failures.
- Job retry and cross-tenant authorization failure counts.

### Never Log Sensitive Data

Tenant IDs can be sensitive business metadata; never log raw tokens, passwords, or entire request payloads.

A stale context is a signal requiring serious investigation. Never mask it by swallowing exceptions, picking a default tenant, and continuing to query.

## 53. Detecting Mismatches Between Job and Session

When your Hibernate version's API lets you inspect a Session's tenant identifier, verify:

```text
Expected tenant (trusted job record): tenant-B
Actual Hibernate Session tenant:       tenant-A
```

If they differ:

1. **Halt the job** before reading or writing.
2. Roll back any active transaction.
3. Close the Session/connection per lifecycle.
4. Raise an error, emit metrics, and log without PII.
5. Quarantine/retry only after fixing the routing root cause.

Never attempt to "flip `ThreadLocal` back to B" inside Session A and continue. That Session already holds A's resources; build a clean Session/transaction from the start.

## 54. Common Misconceptions

### "ThreadLocal clears automatically when a Runnable finishes"

False for pooled threads. The `Runnable` finishes, yet the `Thread` stays alive and its `ThreadLocal` value can persist.

### "Setting tenant in the controller is enough"

Insufficient if OSIV/transactions/connections open earlier or async workers run afterward.

### "Clearing in the success path is enough"

False. Use `finally` to cover exceptions.

### "Scope restores previous, so leaks are impossible"

Not unconditionally. If `previous` was stale, it restores stale state. Outermost task boundaries must start clean.

### "`@Async` inherits the transaction and tenant"

Not by default. Worker threads need their own context and transaction.

### "`@Transactional` on a method sets tenant early enough if put on line one"

Not guaranteed. The transaction interceptor may open resources before the method body runs.

### "`MultiTenantConnectionProvider` fixes stale ThreadLocals automatically"

No. The provider routes by whatever tenant ID it receives; stale input still produces wrong routing.

### "`ThreadLocal.clear` switches an open Hibernate Session's tenant"

No. Sessions and connections bind their tenant along their own lifecycle.

### "`Connection.close` always resets custom schemas"

Not guaranteed across all pools/drivers and custom session variables.

### "`InheritableThreadLocal` propagates tenant per task"

No. It inherits at thread creation time and is hazardous with pool reuse.

### "`@Filter` blocks all `find(id)` and native SQL cross-tenant reads"

No. Load-by-ID paths, native/bulk SQL, and caches must be checked separately.

### "Enabling RLS makes everything safe without trusting the tenant setting"

No. If the DB role can bypass RLS or the app sets arbitrary tenants, vulnerabilities remain.

### "One transaction can switch tenants between rows"

No. Tenant is a unit-of-work/Session attribute, not a per-query variable.

### "Jobs without a tenant should default to `tenant-A`"

Dangerous. Missing tenants must fail closed on paths requiring isolation.

### "A larger executor pool processes multiple tenants faster"

Not necessarily. Connection pool/DB contention and fairness may degrade.

## 55. Practice 1: Proving `ThreadLocal` Leakage

Write:

```java
ExecutorService executor =
    Executors.newSingleThreadExecutor();

executor.submit(() -> TenantContext.set("tenant-A")).get();
String leaked = executor.submit(TenantContext::peek).get();
```

Expect `leaked` to equal `tenant-A` in the buggy version.

Next:

1. Wrap `set` with `try/finally clear`.
2. Re-run the test.
3. Throw an exception in task A.
4. Run task B with no tenant.
5. Assert B does not pick up `tenant-A`.
6. Add a metric detecting stale context at task start.

Do not stop here and treat this as testing the whole system; test Session/connection routing separately.

## 56. Practice 2: Setting Tenant Before `@Transactional`

Create a Hibernate resolver reading `TenantContext.requireCurrent()`.

1. Write a `@Transactional` method setting tenant on the first line of its body.
2. Measure when the `EntityManager`/connection is created.
3. Refactor into a non-transactional dispatcher calling a separate transactional worker bean.
4. Assert the right tenant inside the Session.
5. Try self-invocation to observe advice being bypassed.
6. Test two tenants sharing an invoice ID.
7. Verify transaction rollback/close occurs before clearing the tenant.

Do not rely on accidental lazy datasource connection acquisition; proper design ensures the tenant exists **before any resource can be created**.

## 57. Practice 3: JDBC Schema Reset

Create a PostgreSQL test database with two schemas:

```sql
CREATE SCHEMA tenant_a;
CREATE SCHEMA tenant_b;

CREATE TABLE tenant_a.invoices(
    id BIGINT PRIMARY KEY,
    amount NUMERIC(18, 2)
);
CREATE TABLE tenant_b.invoices(
    id BIGINT PRIMARY KEY,
    amount NUMERIC(18, 2)
);

INSERT INTO tenant_a.invoices VALUES(1001, 500000);
INSERT INTO tenant_b.invoices VALUES(1001, 900000);
```

1. Pool size 1.
2. Acquire a connection for tenant A, query `amount`.
3. Close/release, reacquire for B.
4. Query B's `amount`.
5. Deliberately omit schema reset in the test DB and observe the leak risk.
6. Add reset inside `finally`.
7. Simulate an SQL exception before release.
8. Ensure the connection is not returned to the pool if reset fails per pool contract.

## 58. Practice 4: `@Async`, `TaskDecorator`, and Message Retries

1. Create a named `ThreadPoolTaskExecutor` with one worker.
2. Create jobs A and B; submit sequentially.
3. Test `@Async` without a decorator and without an explicit command tenant.
4. Add a `TaskDecorator` capturing tenant + cleanup.
5. Submit from a caller lacking a tenant; worker must fail closed if a tenant is required.
6. Throw an exception in A, then run B.
7. Compare with commands carrying a tenant ID read from a durable job row.
8. Simulate restarting the app for a retry; never rely on lost `ThreadLocal`s.

Explain why `TaskDecorator` helps **in-process context propagation** yet does not replace durable identities for queued jobs.

## 59. Practice 5: Multi-Tenant Queries, Caching, and Security

Seed two tenants sharing an Invoice ID.

1. Test repository queries per tenant.
2. Test `findById`/HQL/direct loads.
3. Test lazy to-one/collections.
4. Test native SQL and bulk `UPDATE`.
5. Enable L2 or custom cache; check tenant in keys.
6. Run A/B on the same executor thread.
7. Verify results remain identical when task order is reversed.
8. Add RLS if supported by the DB, and test with non-Hibernate SQL.

In every test, assert **not only counts** but actual tenant-correct returned values.

## 60. Practice 6: Scheduler Processing All Tenants

Suppose:

```text
active tenants: A, B, C
```

Build a scheduler:

1. Fetch tenant list from a trusted registry.
2. Create one job/transaction boundary per tenant.
3. Attach job ID and tenant ID to each command.
4. Inject a failure while processing B.
5. Verify C can still be processed per failure policy.
6. Verify neither Session nor connection from B is reused for C.
7. With multiple replicas, add distributed job claiming/idempotency.
8. Measure fairness and connection pool usage.

Do not confuse "separate transactions" with "automatic exactly-once job execution."

## 61. Self-Check Questions

1. Why can `ThreadLocal` retain `tenant-A` after a `Runnable` finishes?
2. How does `ThreadLocal.remove()` differ from `set(null)` in cleanup semantics?
3. Why is `try/finally` needed instead of clearing only at the end of the happy path?
4. Why does restoring `previous` in a nested scope not necessarily prevent leaks at outer task boundaries?
5. Where should the tenant come from in an HTTP request?
6. Why must raw `X-Tenant-Id` never serve as proof of authorization?
7. Why must the tenant be set before opening a transaction/`Session`?
8. Does a `@Transactional` method body always run before the transaction interceptor?
9. Why does `@Async` need its own tenant and transaction?
10. Why should managed entities or `Session`s never be passed across an executor?
11. Does `TaskDecorator` automatically cover `ForkJoinPool.commonPool`?
12. When does `InheritableThreadLocal` copy context?
13. Does tenant context cleanup automatically reset JDBC `search_path`?
14. If resetting a connection's schema fails, what must happen to the connection?
15. Does `CurrentTenantIdentifierResolver` authorize the tenant identity?
16. Does `validateExistingCurrentSessions` replace authorization?
17. May tenants be switched mid-way within one Hibernate `Session`?
18. Why does the L1 identity map make reusing a `Session` across tenants dangerous?
19. Does `@Filter` guarantee all native SQL/by-ID lookups obey the tenant?
20. What do `@TenantId` and DB RLS help with, and what limitations remain?
21. Why must a scheduled job never use "the last tenant left in `ThreadLocal`"?
22. How does an outbox help job context survive restarts?
23. On retry, why must a fresh transaction be opened with a trusted tenant?
24. Why can an oversized pool starve other tenants?
25. What minimal test detects an A → B leak on a pooled thread?

**Hints:** (1) thread outlives the task; (2) `remove` deletes the entry per `ThreadLocal` mechanics; (3) handles exceptions; (4) `previous` may be stale; (5) verified identity/membership; (6) headers are client-editable; (7) ORM/connection routing can happen early; (8) no; (9) thread-bound; (10) not thread-safe/detached; (11) no; (12) on child thread creation; (13) no; (14) discard/evict; (15) no; (16) no; (17) no; (18) cached entity identity; (19) no; (20) assist mapping/DB enforcement, do not authenticate actors; (21) stale tenant; (22) persists tenant/job row; (23) resets failed state; (24) resource contention; (25) single-thread executor A then B, including an exception path.

## 62. Production Checklist for Context Isolation

| Check | Why it matters |
|---|---|
| Trusted tenant resolution | Prevents clients from picking unauthorized data scopes |
| Fail closed when tenant is missing | Prevents falling back to an arbitrary default tenant |
| Tenant setup before transaction/`Session` | Prevents wrong ORM/DB routing |
| One `Session` per tenant | Never shares identity maps/connections across organizations |
| Outer task `finally` cleanup | Prevents stale `ThreadLocal` on pooled threads |
| Nested scope restore policy | Avoids breaking caller context or restoring stale state |
| `@Async` named executor | Exact knowledge of thread pool and context propagation |
| No unmanaged `CompletableFuture` common pool | Avoids bypassing policies |
| `TaskDecorator`/command consistency | Avoids conflicting tenant sources |
| Scheduler/message consumer tenant scoping | No HTTP request context to inherit |
| Transactional worker bean/proxy | Proper boundaries and avoids self-invocation |
| Connection schema/variable reset | Pool returns clean connections |
| Tenant-aware cache keys/regions | Prevents L2/custom cache leaks |
| Native/bulk/by-ID tests | Goes beyond HQL list queries |
| RLS/DB isolation when needed | Defense in depth |
| Retry from durable job records | Tenant stays right across crashes/restarts |
| Job idempotency & claims | Prevents duplicate processing across replicas |
| Context mismatch logs/metrics | Early incident detection |
| A → B same-thread integration test | Reproduces pool reuse bugs |
| Cross-tenant authorization | Proves zero cross-reads/writes |

## 63. Principles to Remember

1. **`ThreadLocal` attaches to a Java `Thread`, not a request or task**; pooled threads can reuse stale tenant values.
2. **Tenants must come from trusted sources and be authorized**, never accepted raw from arbitrary headers or messages.
3. **Set the tenant before creating a Hibernate `Session`, `EntityManager` transaction, or acquiring a JDBC connection.** Setting it inside a `@Transactional` body can be too late.
4. **One unit of work/`Session` binds to exactly one tenant**; never switch `ThreadLocal` and reuse a Persistence Context.
5. **Clean up context in `finally` at the task's outermost boundary.** Nested scopes require consistent restore/clear policies.
6. **`@Async`, scheduled jobs, and message consumers need dedicated context.** HTTP request context does not transfer automatically to worker threads.
7. **`TaskDecorator` propagates only deliberate metadata**, never copying Hibernate `Session`s or transaction resources.
8. **`InheritableThreadLocal` is not a propagation mechanism for thread pools**; it inherits at thread creation time.
9. **Connection pools also need schema/session variable resets** on connection return; `ThreadLocal` cleanup does not do that.
10. **`CurrentTenantIdentifierResolver` is not an authorization layer**; bad inputs still route wrong.
11. **Shared-table `@Filter` is not absolute tenant security.** Consider `@TenantId`, explicit predicates, and DB RLS.
12. **L1/L2 caches and association loading must be tested across tenants**, not just HQL lists.
13. **Retries need a trusted tenant and a fresh transaction per attempt**; never inherit leftover tenants.
14. **Durable jobs/outboxes persist the tenant alongside the work intent** so restarts do not depend on `ThreadLocal`.
15. **Testing A → B on the same worker thread, including when A fails**, is the minimum test proving no accidental context reuse.

When using thread pools in a multi-organization Hibernate system, a safe design treats **tenant identity as an immutable input to every unit of work**. The resolver reads the right tenant, the `Session`/transaction uses the right tenant, the connection resets before returning to the pool, and `ThreadLocal` is cleared when the task finishes. Calling `remove()` is necessary, yet meaningful only as part of that **complete chain of guarantees**.

### Official References

- [Hibernate ORM User Guide — Multitenancy](https://docs.hibernate.org/orm/current/userguide/html_single/#multitenacy)
- [Hibernate ORM Javadocs — CurrentTenantIdentifierResolver](https://docs.hibernate.org/orm/current/javadocs/org/hibernate/context/spi/CurrentTenantIdentifierResolver.html)
- [Hibernate ORM Javadocs — MultiTenantConnectionProvider](https://docs.hibernate.org/orm/current/javadocs/org/hibernate/engine/jdbc/connections/spi/MultiTenantConnectionProvider.html)
- [Hibernate ORM Javadocs — TenantId](https://docs.hibernate.org/orm/current/javadocs/org/hibernate/annotations/TenantId.html)
- [Hibernate ORM Javadocs — SessionBuilder](https://docs.hibernate.org/orm/current/javadocs/org/hibernate/SessionBuilder.html)
- [Spring Framework Reference — Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html)
- [Spring Framework Reference — Task Execution and Scheduling](https://docs.spring.io/spring-framework/reference/integration/scheduling.html)
- [Spring Framework Javadocs — TaskDecorator](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/core/task/TaskDecorator.html)
- [Spring Security Reference — Concurrency Support](https://docs.spring.io/spring-security/reference/features/integrations/concurrency.html)
- [Java SE — ThreadLocal](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/ThreadLocal.html)
- [Java SE — InheritableThreadLocal](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/InheritableThreadLocal.html)
- [PostgreSQL Documentation — Row Security Policies](https://www.postgresql.org/docs/current/ddl-rowsecurity.html)
- [PostgreSQL Documentation — SET](https://www.postgresql.org/docs/current/sql-set.html)
