# Propagating Context Across Executors or Background Tasks in Spring AI

> **Chapter:** Streaming and Asynchronous Processing  
> **Module:** `SPRING_AI_EVALUATION_OBSERVABILITY` — evaluate Spring AI application quality using datasets, relevance, fact checking, RAG testing, and tool calling; simultaneously monitor metrics, traces, tokens, cost, and latency to find root causes of regressions across prompt, model, and pipeline versions.

## Learning Objectives

After this lesson, you will be able to:

1. Explain why `ThreadLocal`, MDC, active Observations, or security context can be lost when work moves to an `Executor`, `CompletableFuture`, or `@Async`.
2. Distinguish **Reactor Context**, **ThreadLocal**, **Micrometer Context Propagation**, **`Observation.Scope`**, and business data that should be passed explicitly.
3. Choose the right propagation strategy: immutable context objects, `ContextSnapshot`, `TaskDecorator`, wrapped executors, or Spring Security's dedicated mechanisms.
4. Create a child observation for a background task, preserve the right parent/trace, and close the scope on **the executing thread itself**.
5. Combine Reactor pipelines with executors without losing tenant, correlation, model/prompt versions, or traces; never carry request resources or open transactions across threads arbitrarily.
6. Test context propagation, thread reuse, errors/cancellations, and parent–child traces; link results to metrics, token usage, cost, and RAG evaluation.

## 1. Problem: The Task Finishes, Yet Request Context Is Gone

A Spring AI API receives a question, retrieves documents, calls a model, and then writes an audit record asynchronously. On the HTTP thread, the application may hold:

- `request_id` to correlate logs for a single request.
- `trace/span` so retrieval, rerank, and model call spans belong to the same trace.
- `MDC` so logs automatically include the correlation ID.
- `tenant_id` and user identity/authorization.
- Corpus, prompt, model, and pipeline versions for reproducibility.

When execution moves to a thread pool, values bound to the original thread do not follow automatically. The background task may still succeed, yet logs lack the request ID, spans become unintended root spans, or audits record the wrong tenant if unsafe shared state is used.

Example:

```mermaid
flowchart LR
    A["HTTP thread A"] --> B["Request context + active Observation"]
    B --> C["submit(task)"]
    C --> D["Worker thread B"]
    D --> E["Background RAG audit / model call"]
    B -. "ThreadLocal does not move automatically" .-> F["ThreadLocal on B may be empty"]
    B --> G["Capture/explicit context"]
    G --> H["Restore or pass immutable values"]
    H --> E
```

**Key point:** Propagating context does not mean passing the thread itself, nor keeping an `Observation.Scope` open and closing it on another thread. You must carry the **needed values** across the new boundary and manage the lifecycle where the task actually executes.

## 2. Distinguishing Different Kinds of Context

| Type | What It Typically Holds | How It Crosses Async Boundaries |
| --- | --- | --- |
| **Reactor `Context`** | Subscription-bound data: request marker, observation reference, pipeline metadata | `contextWrite` / `deferContextual`; when handing off to a non-Reactor executor, read values and pass explicitly |
| **Java `ThreadLocal`** | Value bound to the current thread as ambient context | Micrometer Context Propagation or capture/restore wrapper |
| **MDC** | Logging fields bound to the thread | Compatible logging accessor/bridge; never assume automatic propagation |
| **Micrometer `Observation`** | Lifecycle of an operation and parent/child linkage | Create child with the right parent; open scope on the task thread and stop at terminal |
| **`Observation.Scope`** | Binds an observation as current on the thread between `openScope()` → `close()` | Synchronous code inside the scope sees current observation; never open on A and close on B |
| **Micrometer Context Propagation** | Bridge between ThreadLocal accessors and context carriers | Can capture/restore registered ThreadLocals per contract |
| **Spring SecurityContext** | Authentication and authorization context | Dedicated Spring Security mechanisms such as delegating executors; do not copy arbitrarily |
| **Transaction context** | Transaction/resource bound to the thread or framework execution context | Start a new transaction inside the background task when needed; never move an open connection/EntityManager across threads |
| **Business context** | Tenant, locale, correlation, versions, actor reference | Immutable record/value object, passed explicitly with re-validated permissions |

Not everything named "context" shares the same semantics. A `request_id` can be passed in a record; an open transaction cannot be copied like a string; an `Observation` object can serve as a parent without automatically becoming an active `ThreadLocal` on a worker.

### Three Questions Before Propagating

1. **Which data does the task actually need?** Only request ID/tenant/versions, or also authentication and permissions?
2. **How long does the task live?** Does it finish before the HTTP response, or can it run after the request closes?
3. **How does the target library read context?** Explicit parameters, Reactor Context, or current `ThreadLocal`/MDC?

Choose the mechanism based on these three questions rather than forcing one propagation tool onto every kind of data.

## 3. Reactor Context Does Not Automatically Flow Into Arbitrary Executors

Reactor Context follows the subscription along a compatible reactive chain. Inside `deferContextual`, you can read the context and **turn the needed values into immutable variables** before submitting work to an executor.

Example:

```java
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

record RequestContext(
        String requestId,
        String tenantId,
        String pipelineVersion) {}

private static final Object REQUEST_CONTEXT_KEY = new Object();

Mono<String> result = Mono.deferContextual(ctx -> {
    RequestContext request = ctx.get(REQUEST_CONTEXT_KEY);

    // RequestContext is captured explicitly by the lambda.
    // The blocking work does not need to read Reactor Context.
    return Mono.fromCallable(() -> legacyService.process(request))
            .subscribeOn(Schedulers.boundedElastic());
}).contextWrite(ctx -> ctx.put(
        REQUEST_CONTEXT_KEY,
        new RequestContext("req-42", "tenant-demo", "rag-v3")));
```

In this example, `deferContextual` runs per subscription and extracts an immutable record. The `fromCallable` lambda carries that record onto the worker thread. This is **explicit business context passing**; it does not automatically restore MDC, `SecurityContext`, or an active `Observation` for synchronous libraries.

### When Is Context Propagation Needed?

If a library on the worker reads only `ThreadLocal` (such as instrumentation checking the current Observation), you need a compatible capture/restore bridge. If a service accepts `RequestContext` as a method parameter, do not force that data into a `ThreadLocal` just for the sake of "having context".

For a pure Reactor chain, `publishOn`/`subscribeOn` preserve Reactor Context per subscriber; when crossing into `ExecutorService.execute(...)` or `CompletableFuture.supplyAsync(...)`, never assume the executor understands Reactor Context.

## 4. Pass Immutable Business Context First

A small record is often the cleanest contract between a request and a background task:

```java
import java.time.Instant;
import java.util.Objects;

public record AiTaskContext(
        String requestId,
        String tenantId,
        String actorReference,
        String corpusVersion,
        String promptVersion,
        String modelVersion,
        Instant requestedAt) {

    public AiTaskContext {
        Objects.requireNonNull(requestId);
        Objects.requireNonNull(tenantId);
        Objects.requireNonNull(corpusVersion);
        Objects.requireNonNull(promptVersion);
        Objects.requireNonNull(modelVersion);
        Objects.requireNonNull(requestedAt);
        if (requestId.isBlank() || tenantId.isBlank()) {
            throw new IllegalArgumentException(
                    "requestId and tenantId must not be blank");
        }
    }
}
```

The background task can use this record to:

- Scope queries strictly to the authenticated tenant.
- Record the exact corpus/index, prompt, and model versions used to produce the answer.
- Link logs/audits back to the original request without retaining the servlet request.
- Reproduce evaluations or analyze regressions later.

**Never dump the entire `HttpServletRequest`, sensitive request bodies, raw `SecurityContext`, or shared mutable objects into a record for convenience.** Keep only the minimal, permitted data needed by the task.

### Correlation Does Not Replace Authorization

`tenantId` or `actorReference` in a record is traceability metadata—it does not prove the caller still has permission to perform the work. For delayed or queued tasks:

1. Decide whether the task runs under **submission-time permissions** or **execution-time permissions**.
2. Use an appropriate service identity or authorization policy.
3. Enforce tenant and data scoping at the data-access layer.
4. Never trust a client-supplied request ID as authorization proof.

## 5. Micrometer Context Propagation: Capture and Restore ThreadLocals

Micrometer Context Propagation provides a registry for accessors and snapshots to move **registered** values across context carriers. With a plain executor, the conceptual flow is:

1. On the submitting thread, capture a snapshot from `ThreadLocal`s that have accessors.
2. Submit a wrapped `Runnable`, or restore the snapshot inside the worker.
3. Run the task inside the restored scope.
4. Close the scope in `finally` to restore the thread's prior state.

Example registering an accessor for a correlation ID (exact APIs must match your `io.micrometer:context-propagation` version):

```java
import io.micrometer.context.ContextRegistry;
import io.micrometer.context.ThreadLocalAccessor;

public final class RequestCorrelation {
    private RequestCorrelation() {}

    private static final ThreadLocal<String> REQUEST_ID =
            new ThreadLocal<>();
    private static final Object KEY = new Object();

    public static String current() {
        return REQUEST_ID.get();
    }

    public static void set(String value) {
        REQUEST_ID.set(value);
    }

    public static void clear() {
        REQUEST_ID.remove();
    }

    public static void registerAccessor() {
        ContextRegistry.getInstance().registerThreadLocalAccessor(
                new ThreadLocalAccessor<String>() {
                    @Override
                    public Object key() {
                        return KEY;
                    }

                    @Override
                    public String getValue() {
                        return REQUEST_ID.get();
                    }

                    @Override
                    public void setValue(String value) {
                        REQUEST_ID.set(value);
                    }

                    @Override
                    public void reset() {
                        REQUEST_ID.remove();
                    }
                });
    }
}
```

Register accessors **once at bootstrap**, not per request. If your framework/instrumentation already provides accessors for observations, tracing, or logging, use those instead of registering a duplicate under the same key with different semantics.

### Capturing a Snapshot and Running a Task

```java
import io.micrometer.context.ContextSnapshot;
import io.micrometer.context.ContextSnapshotFactory;

import java.util.concurrent.ExecutorService;

public final class ContextAwareSubmitter {
    private final ContextSnapshotFactory snapshotFactory =
            ContextSnapshotFactory.builder().build();

    public void submit(ExecutorService executor, Runnable task) {
        // Call on the thread holding the ThreadLocals to propagate.
        ContextSnapshot snapshot = snapshotFactory.captureAll();

        executor.execute(() -> {
            try (ContextSnapshot.Scope ignored =
                         snapshot.setThreadLocals()) {
                task.run();
            }
            // Scope.close() restores/clears values on the worker thread.
        });
    }
}
```

`captureAll()` captures only values with registered accessors that are present **at capture time**. It does not magically read Reactor Context if values exist only in Reactor Context and have not been bridged to `ThreadLocal`.

### Why Must the Scope Be Closed?

Thread pools reuse workers. If request A sets `REQUEST_ID=req-A` without restoring/clearing it, task B running next on the same worker may mistakenly read `req-A`. This is a context leak and can become severe if tenant/auth data is mishandled.

`ContextSnapshot.Scope` uses try-with-resources to restore the previous thread state when the task finishes, even if an exception is thrown. Never keep a scope open after the task returns or pass the scope object to another thread.

**Limitation:** A snapshot is a point-in-time capture of registered context. If a long-running background task needs up-to-date permissions, tenant status, or configuration, re-query/re-validate per policy; an old snapshot is not a permanent source of truth.

## 6. Using `TaskDecorator` for Spring `TaskExecutor` and `@Async`

Spring Framework provides `TaskDecorator` to wrap a `Runnable` before the executor runs it. This is a clean integration point for `ThreadPoolTaskExecutor` to capture context on the submitting thread and restore it on the worker.

```java
import io.micrometer.context.ContextSnapshot;
import io.micrometer.context.ContextSnapshotFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.TaskDecorator;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

import java.util.concurrent.Executor;

@Configuration
public class BackgroundExecutorConfiguration {

    @Bean
    ContextSnapshotFactory contextSnapshotFactory() {
        return ContextSnapshotFactory.builder().build();
    }

    @Bean(name = "aiBackgroundExecutor")
    Executor aiBackgroundExecutor(
            ContextSnapshotFactory snapshotFactory) {

        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(12);
        executor.setQueueCapacity(200);
        executor.setThreadNamePrefix("ai-background-");

        TaskDecorator decorator = task -> {
            // decorate runs on the submitting thread; capture current context.
            ContextSnapshot snapshot = snapshotFactory.captureAll();
            return () -> {
                try (ContextSnapshot.Scope ignored =
                             snapshot.setThreadLocals()) {
                    task.run();
                }
            };
        };
        executor.setTaskDecorator(decorator);
        return executor;
    }
}
```

This snippet is illustrative configuration. Ensure accessors are registered before tasks are submitted; if relying on Micrometer/Spring Boot auto-configuration, verify your actual context-propagation module and versions. `TaskDecorator` does not invent accessors for arbitrary `ThreadLocal`s.

Usage with `@Async`:

```java
import java.util.concurrent.CompletableFuture;
import org.springframework.scheduling.annotation.Async;
import org.springframework.stereotype.Service;

@Service
public class PolicyAuditService {

    @Async("aiBackgroundExecutor")
    public CompletableFuture<Void> recordAsync(
            AiTaskContext context,
            String resultReference) {

        // Business context is passed explicitly via parameter.
        // MDC/Observation ThreadLocals are restored by the decorator if
        // matching accessors are configured.
        auditRepository.save(
                context.requestId(),
                context.tenantId(),
                resultReference);
        return CompletableFuture.completedFuture(null);
    }
}
```

For `@Async` to take effect, async processing must be enabled (e.g., `@EnableAsync`) and the method must be called through the Spring proxy. Calling another async method via `this.recordAsync(...)` inside the same bean bypasses the proxy and will not create the expected async boundary.

### When `TaskDecorator` Is Not Enough

A decorator capturing at submission time works well when submitted from a thread holding the context. However, if a `CompletableFuture` stage finishes on a context-free worker and then submits the next stage, the decorator may capture **an empty context**. For multi-stage pipelines, capture the snapshot once at the origin boundary and apply it explicitly to stages needing the same context, or use an executor wrapped according to that contract.

## 7. `CompletableFuture`: Every Async Stage Is a Boundary

`CompletableFuture.supplyAsync(...)` runs on the common `ForkJoinPool` if no executor is passed. Stages like `thenApplyAsync`/`thenComposeAsync` can also switch threads. Never assume they retain `ThreadLocal`s from the original request.

Example capturing a snapshot once and restoring it inside the task:

```java
import io.micrometer.context.ContextSnapshot;
import io.micrometer.context.ContextSnapshotFactory;

import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;

public final class AsyncModelAudit {
    private final ContextSnapshotFactory snapshotFactory;
    private final Executor executor;

    public AsyncModelAudit(
            ContextSnapshotFactory snapshotFactory,
            Executor executor) {
        this.snapshotFactory = snapshotFactory;
        this.executor = executor;
    }

    public CompletableFuture<String> auditAsync(String answerId) {
        // Capture once at a boundary holding the right context.
        ContextSnapshot snapshot = snapshotFactory.captureAll();

        return CompletableFuture.supplyAsync(() -> {
            try (ContextSnapshot.Scope ignored =
                         snapshot.setThreadLocals()) {
                return auditService.readSummary(answerId);
            }
        }, executor);
    }
}
```

### Chained Stages

If multiple async stages need context, each callback must execute under an appropriate snapshot:

```java
ContextSnapshot snapshot = snapshotFactory.captureAll();

CompletableFuture<Result> future =
        CompletableFuture.supplyAsync(
                () -> runRetrievalWithSnapshot(snapshot),
                executor)
        .thenApplyAsync(
                value -> runEvaluationWithSnapshot(snapshot, value),
                executor);
```

Here both helpers must **individually restore and close** the snapshot inside each callback, or the executor itself must wrap every task. Never hold a single `Scope` open across the entire future chain: callbacks can execute on different threads at different times.

### Non-Async Callbacks Have Different Semantics

`thenApply` does not take an executor; the callback may run on whichever thread completed the previous stage or directly on the calling thread if the future was already complete. Therefore, if a callback depends on `ThreadLocal`, never rely on "it will surely run on the context-carrying worker." Use an async stage with a propagating executor or pass context as a parameter.

## 8. From Reactor Context to a Non-Reactor Executor

This boundary is easy to misunderstand. Reactor Context may hold `AiTaskContext` and a parent observation. Inside `deferContextual`, read those values and pass them explicitly to the task:

```java
import io.micrometer.observation.Observation;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

private static final Object AI_CONTEXT_KEY = new Object();
private static final Object PARENT_OBSERVATION_KEY = new Object();

Mono<AuditResult> audit = Mono.deferContextual(ctx -> {
    AiTaskContext aiContext = ctx.get(AI_CONTEXT_KEY);
    Observation parent = ctx.getOrDefault(
            PARENT_OBSERVATION_KEY, null);

    return Mono.fromCallable(() ->
            runAuditWithObservation(aiContext, parent))
            .subscribeOn(Schedulers.boundedElastic());
}).contextWrite(ctx -> ctx
        .put(AI_CONTEXT_KEY, aiTaskContext)
        .put(PARENT_OBSERVATION_KEY, parentObservation));
```

`AiTaskContext` is passed as an argument. `parent` is passed explicitly so the worker can create a child `Observation`; it is **not a `ThreadLocal` Scope**. This example assumes `parent` remains valid for the pipeline's lifecycle.

A synchronous helper:

```java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;

AuditResult runAuditWithObservation(
        AiTaskContext context,
        Observation parent) {

    Observation child = Observation
            .createNotStarted("app.ai.background.audit",
                    observationRegistry)
            .lowCardinalityKeyValue("stage", "audit");

    if (parent != null) {
        child.parentObservation(parent);
    }
    child.start();

    try (Observation.Scope ignored = child.openScope()) {
        return auditService.run(context);
    } catch (RuntimeException failure) {
        child.error(failure);
        throw failure;
    } finally {
        child.stop();
    }
}
```

The scope is opened and closed **on the same worker thread**. The child observation starts and stops around the synchronous task. If the task instead returns another publisher, do not stop immediately when creating the publisher; wrap the lifecycle around that publisher's subscription/termination.

### When ThreadLocal Is Unnecessary

If all downstream code receives `AiTaskContext` via parameters, Reactor Context → immutable parameter may be all you need. Avoid capturing/restoring `ThreadLocal` just to carry a request ID. This reduces thread coupling and simplifies unit tests.

## 9. Background Task Observations and Parent Lifetimes

An HTTP request might launch a background task that runs for 20 minutes. Keeping the request's `Observation` scope open until the background task finishes causes serious problems:

- The HTTP request appears unfinished long after the response was sent.
- Span durations are semantically inflated.
- Scopes can leak across threads or callbacks.
- A queue retry minutes later might try to resurrect a context whose business lifecycle has ended.

Choose explicitly between two models:

| Model | When to Use | How to Represent |
| --- | --- | --- |
| **Child operation within the same request** | Work is genuinely part of the response and the request awaits it | Child Observation/span under the parent; parent lives until pipeline finishes |
| **Detached background job** | API responds quickly; job runs independently / queued / retried later | Create a separate job ID and observation; keep correlation references. Use span links if supported by tracing API/backend and semantically appropriate |

Do not assume a detached task must be a live child span under an already-finished request. In queued architectures, it is usually better to create a trace/span for the job, carry `request_id` as correlation metadata, and link back to the parent using whatever linking mechanism your tracing backend supports.

**`Observation` object vs. span context:** To link to a trace that has already finished, you may need to persist tracing context/trace identifiers via your tracing API rather than keeping an active `Observation` object alive. Follow the contract of your Micrometer Tracing/OpenTelemetry bridge.

## 10. Spring Security, Transactions, and Request Scope Need Dedicated Mechanisms

Not every context belongs in a generic `ContextSnapshot`.

### SecurityContext

If a task must run under the caller's security identity, Spring Security provides wrappers such as `DelegatingSecurityContextExecutor` or `DelegatingSecurityContextAsyncTaskExecutor` depending on executor type and version. Follow these mechanisms per application policy rather than copying `SecurityContextHolder` via an ad-hoc `ThreadLocal` accessor.

Decide explicitly:

- Should the work execute under **caller permissions** or a **service account**?
- Should permissions be re-checked when the job actually runs?
- Should the job continue if the user logs out or permissions are revoked?
- Does the audit log record the actor reference and policy version?

A correlation ID or tenant ID is not authorization. Never place bearer tokens or secrets into MDC, trace attributes, or task payloads just for debugging convenience.

### Transactions and Persistence Contexts

Transactions are typically bound to thread/execution context managed by the transaction manager. Never capture an open `EntityManager`, JDBC `Connection`, or transaction and reuse it on another worker thread. If a background task writes to the database:

1. Pass IDs, commands, or value objects.
2. Open a fresh transaction inside the method executed on the worker (e.g., a `@Transactional` method invoked through a Spring proxy).
3. Re-load entities inside the worker's transaction.
4. Design for idempotency/retries since background tasks may execute more than once.

### Servlet Request/Session Attributes

Never retain `HttpServletRequest`, `HttpServletResponse`, mutable sessions, or request-scoped beans past the end of the HTTP request. Copy permitted fields such as locale, tenant reference, and request ID into an immutable context; if fresh data is required, query through an authorized service.

## 11. Spring AI: Passing Context to Background RAG and Tool Calls

A pipeline may use background tasks to:

- Persist evaluation results after streaming finishes.
- Create audit records from the final context manifest.
- Run an offline judge after the user receives the response.
- Calculate costs / reconcile usage once provider billing arrives.
- Re-index or generate embeddings in batches.

These tasks have distinct semantics:

| Task | Context Needed | What Not to Pass |
| --- | --- | --- |
| Post-response evaluation | Request/case ID, corpus/prompt/model versions, final evidence ref, answer ref | Full HTTP request or active Scope |
| Billing reconciliation | Provider request ID, attempt IDs, usage source, pricing version | Only the last attempt's output tokens when retries occurred |
| Background indexing | Tenant scope, document reference, index version, actor/job identity | Request's EntityManager/transaction |
| Tool execution | Tool call ID, tenant, allowlisted arguments, policy reference | Raw authentication token in logs |
| Async judge | Dataset/case ID, answer/evidence snapshot, rubric/judge version | Unnecessary sensitive user data |

### Example Audit Service Taking Explicit Context

```java
public record EvaluationJob(
        String jobId,
        String requestId,
        String tenantId,
        String caseId,
        String corpusVersion,
        String promptVersion,
        String modelVersion,
        String evidenceManifestRef,
        String answerReference) {}

public interface EvaluationJobService {
    void evaluate(EvaluationJob job);
}
```

A message queue can persist `EvaluationJob` and workers read it upon execution. The job can outlive the request; use `jobId` for retries/idempotency and `requestId` for correlation. Re-verify access permissions to the evidence manifest when the worker executes, especially if data may have been deleted or permissions changed.

### Do Not Let Background Evaluation Distort User Latency

If evaluation runs after the response, never add judge duration into `user_response_latency`. Record separately:

- `request_latency` for the response path.
- `background_evaluation_duration` for the job.
- `evaluation_queue_wait` for queue wait time.
- `evaluation_status` and `judge_version`.

Only include evaluation in the end-to-end response path if it runs synchronously and the user must wait for its result per contract.

## 12. Cleanup, Thread Reuse, Cancellation, and Exceptions

Proper context propagation is not just "values are present on the worker." They must also be **cleaned up on time**.

| Situation | Risk | How to Handle |
| --- | --- | --- |
| Task finishes normally | `ThreadLocal` leaks into the next task | Close `ContextSnapshot.Scope` in try-with-resources |
| Task throws exception | Cleanup skipped if placed only at method end | Use `finally` / try-with-resources |
| Task cancelled before starting | Snapshot captured, yet task never runs | Do not open scope before task executes; release queued resources if any |
| Task interrupted while running | Code ignores interrupt or leaks scope | `finally` always runs; respect interruption |
| Worker reused | A's context leaks into B | Test two consecutive tasks on the same single-thread executor |
| Task retried | Stale snapshot used after permissions/context changed | Re-validate business/security context per policy |
| Long-lived async job | Retains large request payload or Observation scope too long | Store small job context; create a fresh observation per attempt |
| Exporter/telemetry failure | Unintentionally fails business task | Isolate telemetry errors with safe fallback/logging |

### Helper to Run a Task Under a Snapshot

```java
import io.micrometer.context.ContextSnapshot;

public final class SnapshotTask {
    private SnapshotTask() {}

    public static Runnable wrap(
            ContextSnapshot snapshot,
            Runnable delegate) {
        return () -> {
            try (ContextSnapshot.Scope ignored =
                         snapshot.setThreadLocals()) {
                delegate.run();
            }
        };
    }
}
```

This helper does not capture the snapshot; the caller must capture at the right boundary and share the snapshot only per library contract. Each task execution creates its own scope and closes it on the worker thread.

## 13. Testing Context Propagation with a Real Executor

An essential test uses a **single-thread executor** to guarantee two sequential tasks reuse the exact same worker. It proves the snapshot restores values for task A and never leaks them to task B.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;

import io.micrometer.context.ContextSnapshot;
import io.micrometer.context.ContextSnapshotFactory;
import org.junit.jupiter.api.Test;

import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.CompletableFuture;

class ExecutorContextPropagationTest {

    @Test
    void restoresContextAndClearsItBeforeNextTask() throws Exception {
        ExecutorService executor =
                Executors.newSingleThreadExecutor();
        try {
            RequestCorrelation.registerAccessor();
            ContextSnapshotFactory factory =
                    ContextSnapshotFactory.builder().build();

            RequestCorrelation.set("req-A");
            ContextSnapshot snapshot = factory.captureAll();
            RequestCorrelation.clear();

            String capturedValue = executor.submit(() -> {
                try (ContextSnapshot.Scope ignored =
                             snapshot.setThreadLocals()) {
                    return RequestCorrelation.current();
                }
            }).get();
            assertEquals("req-A", capturedValue);

            // Same worker thread: after scope closes, req-A is gone.
            String leakedValue = executor.submit(
                    RequestCorrelation::current).get();
            assertNull(leakedValue);
        } finally {
            RequestCorrelation.clear();
            executor.shutdownNow();
        }
    }
}
```

This illustrates the Micrometer Context Propagation API; in a real test suite, register accessors **once** in shared test setup to avoid key collisions across tests. If other accessors exist (MDC/Observation), test each individually and verify state before and after task execution.

### Testing Reactor Context and Executor Boundary

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class ReactorToExecutorContextTest {

    private static final Object KEY = new Object();

    @Test
    void readsContextThenPassesImmutableValueToWorker() {
        ExecutorService executor =
                Executors.newSingleThreadExecutor();
        try {
            Mono<String> pipeline = Mono.deferContextual(ctx -> {
                RequestContext request = ctx.get(KEY);
                return Mono.fromFuture(CompletableFuture.supplyAsync(
                        () -> request.requestId() + "/" +
                                request.tenantId(),
                        executor));
            }).contextWrite(ctx -> ctx.put(KEY,
                    new RequestContext("req-7", "tenant-2", "rag-v1")));

            StepVerifier.create(pipeline)
                    .expectNext("req-7/tenant-2")
                    .verifyComplete();
        } finally {
            executor.shutdownNow();
        }
    }
}
```

This test **does not require** Micrometer `ContextSnapshot`: it demonstrates reading a value from Reactor Context and passing it explicitly via lambda to an executor. In production, use an appropriate async adapter and manage executor lifecycles via Spring; never block the event loop.

### Additional Tests Worth Having

| Case | What to Verify |
| --- | --- |
| Two concurrent requests A/B | Never mix tenant, request ID, or parent Observation |
| Task throws exception | `ThreadLocal` restored/cleared |
| Task cancelled/interrupted | Scope and resources cleaned up |
| `@Async` via proxy | `TaskDecorator` is actually invoked |
| Multi-stage `CompletableFuture` chain | Context present in every required async callback |
| Non-Spring executor | Snapshot wrapper works and thread does not leak |
| Reactor `publishOn` | Reactor Context intact; active Observation bridged properly |
| Retries | Each attempt has its own ID/Observation and proper correlation |
| Detached job | Does not hold request Scope; job has separate trace/correlation |
| Security context | Permissions propagated/checked per dedicated policy |

## 14. Metrics and Traces for Background Work

A request may finish quickly while an evaluation job runs for another 5 seconds. Dashboards must separate the two lifecycles:

| Metric | Meaning |
| --- | --- |
| `background_job_submitted_total` | Number of jobs submitted |
| `background_job_started_total` | Number of jobs started |
| `background_job_completed_total` | Number of jobs completed |
| `background_job_failed_total` | Number of jobs failed |
| `background_job_cancelled_total` | Number of jobs cancelled |
| `background_queue_wait` | From submit to start |
| `background_execution_duration` | From start to terminal |
| `context_propagation_missing_total` | Tasks missing mandatory context per contract |
| `evaluation_cost` | Judge/model/tool cost when reliable usage is available |
| `usage_coverage` | Ratio of attempts with final usage |

These metric names are application-defined. Use low-cardinality tags such as `job_type`, `outcome`, executor group, or pipeline version. Never use `request_id`, `job_id`, raw tenant ID, prompts, or document IDs as metric labels.

### Sample Trace

```text
HTTP request span
  RAG answer span
    vector search
    model stream
  response sent

background evaluation job span (detached task)
  queue wait
  load evidence manifest
  judge call attempt
  persist score
```

If a background job is designed as a synchronous part of the request, it can be a child span in the root trace. If detached, consider a separate trace linked via correlation/parent context as supported by your tracing backend. Never stretch the HTTP span just to wait for an already-detached job.

### Linking with Quality Evaluation

Background jobs must retain enough version metadata so scores are never misattributed:

- `dataset_version` and `case_id`.
- `corpus_version`/`index_version` plus evidence manifest.
- `prompt_version`, `model_version`, and `pipeline_version`.
- `judge_version` and `rubric_version`.
- `request_id`, `job_id`, `attempt_number`, and trace reference.
- Token usage, usage state, pricing version, and verified cost.

If a background judge runs after the corpus has changed, it must still score the **evidence snapshot actually used in the original request**, or explicitly note that it is evaluating against the new corpus. Never re-query "the same question" against the current corpus and pretend that was the evidence for the old answer.

## 15. Common Pitfalls and How to Isolate Them

| Symptom | Likely Cause | Resolution |
| --- | --- | --- |
| Worker logs lack request ID | `ThreadLocal` not captured/restored or missing accessor | Inspect accessor, snapshot, and task boundary |
| Reactor Context has key, yet library reports null current Observation | Carrier holds data, but active scope was not restored | Check Micrometer/Reactor bridge and callback scope |
| Wrong parent span or became root | Snapshot captured at wrong time or parent lifecycle mismatch | Check trace hierarchy and parent reference |
| Task B sees Task A's tenant | `ThreadLocal` leak or shared mutable state | Use immutable context, close scopes, test thread reuse |
| `@Async` has no propagation | Call bypassed proxy, wrong executor bean, or missing decorator | Verify proxy invocation and `@Async` executor qualifier |
| `thenApply` stage lacks context | Callback ran on previous stage's thread | Pass explicit parameters or use async stage with wrapper |
| Background transaction error | Reused transaction/resource from request thread | Open a new transaction inside the worker |
| Job runs after logout with stale permissions | Security snapshot lived too long | Re-validate permissions or run under service identity |
| Span count jumps after retry | Attempts counted as requests | Separate `request_id` and `attempt_id` |
| Missing job cost | Provider usage not final or one attempt lost metadata | Record usage state; reconcile with billing |
| Unreproducible evaluation | Missing evidence/prompt/model/judge versions | Attach provenance and manifest references |

## 16. Practice Exercise

A Spring AI application receives request `req-77` from tenant `tenant-A`. The pipeline retrieves documents and generates an answer. After returning the HTTP response, it dispatches two tasks:

1. `auditAnswer` runs on `ThreadPoolTaskExecutor` to persist the manifest and model version.
2. `judgeAnswer` runs via `CompletableFuture` on another executor to evaluate groundedness.

The development team observes:

| Scenario | Observation |
| --- | --- |
| A | `auditAnswer` records the right `request_id`, yet its span has no parent |
| B | `judgeAnswer` sees neither the MDC request ID nor the current Observation |
| C | A subsequent task B reads the wrong tenant from a prior task on the same worker |
| D | An open JPA transaction from the HTTP thread is passed into a background task and fails |
| E | The model call retries twice; the report counts only the final attempt's usage |

**Questions:**

1. For A, why can correlation be right while the parent span is still wrong? What should you inspect?
2. For B, distinguish missing MDC from missing Reactor Context / active Observation. Which propagation is required?
3. For C, describe how to prevent `ThreadLocal` leaks and write a test to confirm it.
4. For D, what should be passed into the task and where should the transaction be opened?
5. For E, which IDs/states must be stored so usage/cost are neither under- nor double-counted?
6. If `judgeAnswer` is a detached job, should the HTTP `Observation` Scope be kept open until the job completes?

### Suggested Answers

1. `request_id` may have been passed explicitly via a record or parameter, while the parent Observation was not attached to the child. Inspect snapshot capture, accessors, parent lifetime, explicit `parentObservation`, trace exporter, and `parentSpanId`.
2. MDC is logging context; Reactor Context is a subscription carrier; active Observation may rely on `ThreadLocal`. Use appropriate accessors/bridges for MDC/Observation, or pass business data explicitly; do not assume one mechanism automatically covers all three.
3. Wrap tasks with `ContextSnapshot.Scope` in try-with-resources to restore prior thread state. Test with a single-thread executor: task A observes `req-A`, and the next task B observes `null`/default baseline, never `req-A`.
4. Pass IDs/commands/value objects (e.g., validated tenant and entity IDs), never an open `EntityManager`/transaction. Open a new transaction on the worker via a `@Transactional` service method invoked through a Spring proxy.
5. Record `request_id`, `call_id`, `attempt_number`, provider request ID if available, terminal outcome, usage state, final/partial snapshots, and pricing version. Each attempt has its own final usage; never sum cumulative snapshots within one attempt and never ignore attempts that consumed tokens.
6. No. A detached job has its own lifecycle; create an observation/span for the job and retain a correlation reference or span link. The HTTP request/span ends when the response path finishes.

## Takeaways

- **Executors do not automatically carry `ThreadLocal`:** crossing threads requires explicit parameter passing or capturing/restoring registered `ThreadLocal`s.
- **Reactor Context differs from `ThreadLocal`:** read values in `deferContextual`, then pass an immutable context to the executor; a context carrier does not automatically create an active Observation on a worker.
- **Micrometer `ContextSnapshot` requires accessors:** capture at the right point, restore inside the worker, and close the `Scope` via try-with-resources to prevent leaks across pooled threads.
- **`TaskDecorator` helps Spring `@Async`:** yet every async stage and executor boundary needs proper propagation; chained `CompletableFuture` stages may need the original snapshot explicitly.
- **An `Observation.Scope` lives only within a single callback/thread:** create children with the right parent, open/close on the worker; detached jobs have independent lifecycles.
- **Security and transactions require dedicated mechanisms:** never carry servlet requests, tokens, `EntityManager`s, or open transactions across threads.
- **Evaluations require provenance:** attach request/job/attempt IDs, corpus/prompt/model/judge versions, evidence manifests, usage, and cost to trace RAG behavior and reproduce results.
