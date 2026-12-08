# Generating Correlation IDs and Binding Per-Call Context in AOP

## 1. Objectives of This Lesson

When a business operation spans multiple methods, classes, or asynchronous tasks, isolated log lines usually fail to show which events belong to the same execution. A **correlation ID** connects related events into a single chain; a **call context** adds information about each individual execution; an **aspect** applies rules to bind, read, and clean up context at points selected by a pointcut.

For example, an "order processing" operation sequentially checks inventory, calculates charges, and records the result. If each method prints its own logs, tracing the entire operation requires a shared key. In AOP, instead of duplicating ID-retrieval and attachment logic in every business method, we can place advice at appropriate join points.

After this lesson, you should be able to distinguish:

- Correlation IDs group events belonging to the same logical processing flow.
- Call IDs identify **a single traversal** through a join point, even when a method is called multiple times.
- Parent–child relationships between calls help reconstruct the execution path, without implying that every child method must generate a new correlation ID.
- Advice must **restore the previous context** when exiting a scope, even when exceptions, callbacks, or nested calls occur.
- Thread boundaries, asynchronous tasks, and remote systems require explicit context propagation mechanisms.

This lesson presents AOP at a conceptual and general technical level. Plain Java examples illustrate the logic around advice can execute; no specific AOP library is required to run them.

## 2. Distinguishing Identifiers and Context Data

| Component | Identification Scope | When Does It Usually Change? | Role |
| --- | --- | --- | --- |
| Correlation ID | A logical processing flow defined by the system | When starting a new flow with no accepted incoming ID | Find all logs and events for the same business flow |
| Call ID | A single traversal through a selected join point | Each time advice creates a new call scope | Distinguish invocations, including recursion and retries |
| Parent call ID | Direct parent call in the observed scope model | When entering a child call | Reconstruct parent–child relationships |
| Operation name | Kind of operation, e.g. validateOrder | By pointcut or join point | Understand the behavior being observed |
| Trace ID | A trace per the tracing contract in use | Per tracing system rules | Group spans belonging to one trace |
| Span ID | A specific span | Each new span | Identify a traced unit of work |

**Correlation ID is not automatically Trace ID**, and **Call ID is not automatically Span ID**. A system may design them to coincide at certain boundaries, but that mapping must be documented explicitly. In distributed tracing, traces and spans also carry specific semantics for parent–child relationships and cross-process propagation.

A minimal call context can be pictured as:

~~~text
CallContext
  correlationId = "corr-8b29"
  callId        = "call-f17a"
  parentCallId  = "call-a803"
  operation     = "reserveInventory"
~~~

Start timestamps, diagnostic metadata, or **permitted** business data may be added. Do not turn context into an arbitrary "bag" holding the entire request, passwords, access tokens, or personal information.

## 3. At Which Boundary Is a Correlation ID Created?

The most important step is defining what constitutes **a single logical processing flow**. Several valid choices exist:

- At the request ingress boundary: generate one correlation ID per new request; child calls inherit the ID.
- When consuming an event from a queue: adopt the ID per the message contract, or generate a new ID if it is genuinely an independent operation.
- When starting a scheduled job: generate an ID per run, rather than reusing one fixed ID across all runs.
- When handling a distinct part of a transaction: an additional child ID can distinguish branches while preserving the root ID to trace relationships.

Not every method matching a pointcut should generate a **new correlation ID**. If advice does so on every call, logs within the same business operation get split into separate groups, defeating the purpose of correlation.

Common rules:

1. If a valid correlation ID already exists in the current scope, **inherit** that ID.
2. If none exists, select/initialize a correlation ID at the appropriate ingress boundary.
3. For each instrumented join point traversal, create a **separate call ID** if granular analysis is needed.
4. Record `parentCallId` as the current scope's `callId` before entering a child join point.
5. When exiting a join point, **restore the previous scope** rather than wiping the entire context.

Rule 5 is especially critical: a finishing child call must not erase the correlation ID or call ID of a parent call that is still running.

## 4. Context Lives Within a Call Scope, Not Forever on a Thread

Suppose a join point handling order checkout triggers a child call to check inventory:

~~~text
Thread T1
  enter checkout    correlation=corr-01, call=call-01, parent=-
    enter inventory correlation=corr-01, call=call-02, parent=call-01
    exit  inventory -> restore call=call-01
    enter payment   correlation=corr-01, call=call-03, parent=call-01
    exit  payment   -> restore call=call-01
  exit  checkout    -> restore context prior to checkout
~~~

Child calls keep the same correlation ID, but receive new call IDs. After inventory finishes, context returns to checkout; `call-02` must not remain on the thread when payment begins.

The distinction between **call scope** and **thread** is frequently overlooked:

- A single thread may sequentially handle multiple independent tasks. If context is not cleared/restored, a subsequent task may carry the prior task's ID.
- A single logical operation may span multiple threads. A `ThreadLocal` on the initiating thread does not automatically appear on the next executing thread.
- An asynchronous operation may outlive the time the originating method remains on the call stack. Keeping context in `ThreadLocal` until a future finishes by deferring cleanup is usually a flawed design.

Per-call context should be a **value with an explicit lifecycle**, while `ThreadLocal` (if used) is merely an access mechanism during synchronous execution on one thread.

## 5. Roles of Pointcut, Join Point, and Advice

In AOP, a **pointcut** selects join points to observe; **advice** runs at those points. Around advice is well suited here because it wraps invocation of the target behavior:

~~~text
around(joinPoint):
    previous = currentContext()
    context  = createChildOrRootContext(previous, joinPoint)
    bind(context)
    try:
        logStart(context, joinPoint)
        result = proceed()
        return result
    catch error:
        recordFailure(context, error)
        throw error
    finally:
        recordExit(context)
        restore(previous)
~~~

This is a **conceptual algorithm**, not framework-specific syntax. The names and capabilities of `proceed`, join points, and before/after advice depend on the AOP mechanism used.

Points to control:

- **Scope selection:** select functions that form business or technical boundaries genuinely worth measuring. Instrumenting every tiny function creates excessive events, high overhead, and unreadable call trees.
- **Advice ordering:** if multiple aspects wrap the same join point, whichever aspect establishes the correlation ID first determines whether other advice sees the context. Order must be specified when the AOP mechanism supports multiple advice.
- **Per-activation state:** recursive calls and repeated invocations need a distinct call ID for each entry into scope. Do not share a mutable field on the aspect object as per-invocation state.
- **Error path:** if `proceed` throws an error, advice still cleans up context via `finally` and preserves the business exception unless a contract intentionally specifies transforming it.
- **Result preservation:** when purely for logging/correlation, advice does not need to alter the return value, exception, or control flow of the target behavior.

Logging advice can fail independently of business logic. In a real system, telemetry logic should be guarded so logging failures do not accidentally mask the original exception or turn a successful transaction into a failure.

## 6. Runnable Java 17+ Example: Creating, Inheriting, Propagating, and Restoring Context

The example uses an `around(...)` function to **simulate** advice behavior at join points. `ThreadLocal` holds the active scope per thread; an immutable `Context` serves as a snapshot; `propagate(...)` captures the current scope and temporarily binds it to a task dispatched to another thread.

To keep output deterministic for verification, the demo uses a sequential counter; **do not use this counter to generate IDs in real distributed applications**, because separate processes can produce colliding IDs. The next section covers ID policies suitable for production.

Create the file **CallContextDemo.java**:

~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Supplier;

public final class CallContextDemo {
    record Context(
            String correlationId,
            String callId,
            String parentCallId) {}

    private static final ThreadLocal<Context> CURRENT = new ThreadLocal<>();
    private static final AtomicInteger IDS = new AtomicInteger();

    static void log(String event) {
        Context ctx = CURRENT.get();
        if (ctx == null) {
            System.out.println(event + " context=none");
        } else {
            System.out.println(event
                    + " corr=" + ctx.correlationId()
                    + " call=" + ctx.callId()
                    + " parent=" + ctx.parentCallId());
        }
    }

    static <T> T around(String operation, Supplier<T> proceed) {
        Context previous = CURRENT.get();

        int number = IDS.incrementAndGet();
        String callId = "call-%03d".formatted(number);
        String correlationId = previous == null
                ? "corr-%03d".formatted(number)
                : previous.correlationId();
        String parentId = previous == null ? "-" : previous.callId();

        Context current = new Context(correlationId, callId, parentId);
        CURRENT.set(current);
        try {
            log("enter " + operation);
            return proceed.get();
        } finally {
            log("exit " + operation);
            if (previous == null) {
                CURRENT.remove();
            } else {
                CURRENT.set(previous);
            }
        }
    }

    static Runnable propagate(Runnable task) {
        // Capture scope on the scheduling thread.
        Context captured = CURRENT.get();

        return () -> {
            // The worker thread may already hold its own scope.
            Context previous = CURRENT.get();
            try {
                if (captured == null) {
                    CURRENT.remove();
                } else {
                    CURRENT.set(captured);
                }
                task.run();
            } finally {
                // Restore the worker thread to its original state.
                if (previous == null) {
                    CURRENT.remove();
                } else {
                    CURRENT.set(previous);
                }
            }
        };
    }

    public static void main(String[] args) {
        ExecutorService pool = Executors.newSingleThreadExecutor();
        try {
            around("checkout", () -> {
                log("business checkout");

                around("inventory", () -> {
                    log("business inventory");
                    return null;
                });

                CompletableFuture.runAsync(
                        propagate(() -> around("shipment", () -> {
                            log("business shipment");
                            return null;
                        })),
                        pool
                ).join();

                log("back checkout");
                return null;
            });

            System.out.println("main context clean="
                    + (CURRENT.get() == null));

            CompletableFuture.runAsync(
                    () -> System.out.println("worker context clean="
                            + (CURRENT.get() == null)),
                    pool
            ).join();

            try {
                around("failing", () -> {
                    throw new IllegalStateException("boom");
                });
            } catch (IllegalStateException expected) {
                System.out.println("caller received=" + expected.getMessage());
            }

            System.out.println("main after exception clean="
                    + (CURRENT.get() == null));
        } finally {
            pool.shutdown();
        }
    }
}
~~~

Run with JDK 17 or higher:

~~~bash
javac CallContextDemo.java
java CallContextDemo
~~~

Output:

~~~text
enter checkout corr=corr-001 call=call-001 parent=-
business checkout corr=corr-001 call=call-001 parent=-
enter inventory corr=corr-001 call=call-002 parent=call-001
business inventory corr=corr-001 call=call-002 parent=call-001
exit inventory corr=corr-001 call=call-002 parent=call-001
enter shipment corr=corr-001 call=call-003 parent=call-001
business shipment corr=corr-001 call=call-003 parent=call-001
exit shipment corr=corr-001 call=call-003 parent=call-001
back checkout corr=corr-001 call=call-001 parent=-
exit checkout corr=corr-001 call=call-001 parent=-
main context clean=true
worker context clean=true
enter failing corr=corr-004 call=call-004 parent=-
exit failing corr=corr-004 call=call-004 parent=-
caller received=boom
main after exception clean=true
~~~

Explanation:

1. `checkout` is the root scope, so it generates `corr-001` and `call-001`.
2. `inventory` is a nested call: the correlation ID remains `corr-001`, the call ID changes to `call-002`, and parent points to `call-001`.
3. `propagate` captures `checkout`'s context **when creating the `Runnable`**; the pool thread installs that context before running `shipment`. `shipment` therefore uses `corr-001`, generates `call-003`, and gets `call-001` as its parent.
4. At the end of each scope, `finally` restores the previous context. After `checkout`, the main thread has no scope; after `shipment`, the pool thread has no scope. Checking a subsequent task on the thread pool confirms no context leak.
5. `failing` throws an exception; `finally` still runs, and then the caller still receives `IllegalStateException` as normal.

**Limitations of the demo:** wrapping `Supplier`/`Runnable` only demonstrates the advice and context propagation algorithm. It does not weave code at join points, does not automatically apply to every call in a program, and does not perform distributed tracing. When using real AOP, join point selection and `proceed` invocation must follow the semantics of the corresponding weaving tool.

## 7. Designing Practical Correlation IDs

In multi-process environments, correlation IDs must be sufficiently collision-resistant within the expected observation window. Random UUIDs provided by the Java standard library can be used:

~~~java
import java.util.UUID;

String correlationId = UUID.randomUUID().toString();
~~~

This is an **illustrative snippet**, not a standalone program. The output is a UUID value that changes on every run.

Principles for generating and using IDs:

- **Generate once at the appropriate root boundary**, then inherit across calls in the same processing flow.
- **Do not derive IDs from thread IDs**, because thread pools reuse threads across many requests and one request may traverse multiple threads.
- **Do not rely solely on a clock** for uniqueness: multiple processes or concurrent calls can produce identical values.
- **Do not rely on ID secrecy** for access control. A correlation ID is an observation key; it does not authenticate the caller.
- **Operationally friendly format:** bound length and character set, standardize reading/writing and log labels. If accepting an ID from outside, validate it against policy before retaining it.
- **Sufficiently clear scope:** a request, a task, a job run, or a related flow may be different units. Do not use a single permanent correlation ID for all actions of a user.

When an ID arrives from a caller, it may be accepted if valid per contract and the trust level of the system boundary. If empty, malformed, or exceeding limits, generate a new ID and record the normalization per policy. Never assume arbitrary client-supplied headers are trustworthy.

To reconstruct call trees, call IDs also need an appropriate uniqueness policy. A per-process counter may suffice for a short trace when paired with a process ID or correlation ID per contract, but `call-001` should not be treated as a globally unique identifier. The formatting in the demo is purely for learning purposes.

## 8. Choosing How to Hold Context

Several common strategies in Java and AOP:

### 8.1. Passing Context Explicitly via Parameters

~~~text
processOrder(context, order)
    -> reserveInventory(context, order)
    -> chargePayment(context, order)
~~~

The advantage is that the dependency is explicit in signatures, easy to test, and thread-independent. The drawback is needing to change APIs and pass it across multiple layers, sometimes intruding on business methods.

### 8.2. Holding Active Context in `ThreadLocal`

Around advice sets the value while the join point executes, then restores/removes it in `finally`. The advantage is avoiding parameter passing across a synchronous call stack; the drawback is leak risk on thread pools and lack of automatic propagation across threads.

If the context holds mutable objects shared across multiple tasks, copying the reference to another thread **does not make it thread-safe**. Prefer immutable snapshots and minimal data. Do not store an entire HTTP request, session, or large object graph when only a few IDs are needed.

### 8.3. Runtime-Provided Context Carriers

Some runtimes provide dedicated context scopes or propagation mechanisms. Regardless of implementation, ensure three properties:

1. You can determine which context is active at a join point.
2. You can propagate context across necessary execution boundaries.
3. You can reliably end the scope and restore the previous context.

Do not mix multiple context-holding mechanisms without defining precedence and a single source of truth; two diverging copies of context can cause logs from the same task to carry different IDs.

## 9. Nested Calls, Recursion, Retries, and Fan-Out

### 9.1. Nesting and Recursion

A method calling itself three times can generate three distinct call IDs under the same correlation ID, with chained parent relationships. If every recursive call created a new correlation ID, linking back to the root call would be very difficult.

Restore context following stack discipline:

~~~text
before call A:  context=null
inside call A:  context=A
inside call B:  context=B (parent=A)
after call B:   context=A
after call A:   context=null
~~~

Restoration is especially necessary when the same thread handles nested calls; calling `remove()` unconditionally at the end of B would wipe out A.

### 9.2. Retries

An operation may retry three times. There are at least two reasonable models:

- **One correlation ID for the logical request**, adding an attempt number and separate call ID for each try.
- **One correlation ID per independent try**, paired with a root ID linking all tries.

Choose according to the operational question to answer. Under the first model, a failure in attempt 1 is not necessarily the final outcome of the request. Advice and metrics must distinguish **attempt failed** from **operation failed**.

### 9.3. Fan-Out to Multiple Tasks

A join point may launch multiple background tasks. All tasks belonging to the same logical flow can inherit the shared correlation ID, but each task/branch needs its own call ID if instrumented. Do not share a single mutable object and let concurrent branches overwrite the current `callId`.

~~~text
corr-42 / parent=call-01
    ├── task A -> call-02
    ├── task B -> call-03
    └── task C -> call-04
~~~

When aggregating results, clearly describe the completion boundary: task A's callback finishing does not mean tasks B/C have completed. Correlation IDs link events; they **do not by themselves provide** task joining or synchronization.

### 9.4. Independent Work Spawned Inside the Current Scope

Not every task spawned from a request should keep the same correlation ID. For instance, scheduling an independent job to run many hours later may warrant its own correlation ID plus an "originating request" link. Choose based on business semantics and data retention policies.

## 10. Propagating Context Across Asynchronous Boundaries

**`ThreadLocal` does not automatically cross executors, futures, or callbacks.** If advice stores an ID in `ThreadLocal` on the calling thread, a callback on another thread may read `null` or stale data left over from an earlier task.

A proper scoped propagation pattern:

~~~text
Calling thread:
    current = requestContext
    snapshot = capture(current)
    submit(wrap(task, snapshot))

Worker thread:
    old = currentContext
    install(snapshot)
    try:
        execute(task)
    finally:
        restore(old)
~~~

In the Java snippet above, `propagate(...)` follows this exact sequence. Capture must happen before the calling thread's context ends; capturing too late may yield `null` or another call's context.

Notable cases:

**`CompletionStage`/`CompletableFuture`.** Callbacks may run on the completing thread, the calling thread, or a configured executor, depending on the API and callback variant. Do not rely on the active `ThreadLocal` of a specific thread. For callbacks needing context, wrap the callback with a dedicated scope snapshot or use a runtime-supported carrier. The fact that the original call returns a `CompletableFuture` does not make advice automatically cover post-completion processing.

**Immediately returned futures.** Advice around the call creating a future only wraps handle creation/retrieval. To log final status, observe completion per contract; to have context inside callbacks, pass context to the callbacks explicitly.

**Publishers or multi-subscription APIs.** Creating a publisher is distinct from subscribing to it. A single publisher object may have multiple subscriptions, and each subscription should have its own observation scope. Whether context is inherited at publisher creation or at subscription time is a design decision that must be documented according to hot/cold semantics and the data contract.

**Multi-hop thread switches.** Each step may hop to a different executor. Wrapping only the initial `Runnable` does not guarantee all downstream callbacks receive context; propagate at every boundary where context is still needed.

**Cancellation and timeouts.** If the final callback does not run via the normal path, context cleanup must not depend on a single event that might never fire. Worker scopes must be restored in `finally` when the worker leaves its unit of work; asynchronous result lifecycles are tracked separately.

Do not keep the calling thread's `ThreadLocal` alive until background work finishes: the calling thread may already have been assigned another task. Instead, pass an immutable snapshot for each execution segment.

## 11. Propagating IDs Across Processes

When processing crosses HTTP, queues, or RPC protocols, a `ThreadLocal` in one process has no effect in another. **Carry correlation metadata on the message** according to an agreed contract.

Conceptual illustration, not a mandatory header standard:

~~~text
Service A:
  correlationId=corr-8b29
  outgoing request:
    X-Correlation-ID: corr-8b29

Service B:
  receives header and validates format/trust policy
  binds correlationId=corr-8b29 in processing scope
  creates new call/span as needed for observation
  propagates onward when calling Service C
~~~

If the system already uses a distributed tracing standard such as **W3C Trace Context**, follow its field semantics and formats (e.g., `traceparent`/`tracestate`) using compatible tools. Do not treat an arbitrary `X-Correlation-ID` string as `traceparent`, or assemble an invalid trace ID and label it standard tracing data.

At untrusted boundaries, enforce length limits, filter control/newline characters, identify the ID's origin, and apply regeneration policies. Never allow correlation metadata to replace access control checks or user authentication.

For messages that are retried or reprocessed multiple times, the correlation ID may stay the same, but **the processing attempt** needs its own ID. This distinguishes receiving one message multiple times from the business logic producing multiple distinct messages.

## 12. Structured Logging and Avoiding Observability Overload

Logs should record separate fields rather than concatenating all metadata into a hard-to-parse string:

~~~text
timestamp=... level=INFO event=inventory.reserved
correlation_id=corr-8b29
call_id=call-f17a
parent_call_id=call-a803
operation=reserveInventory
outcome=success
duration_ms=12
~~~

This is a **log format illustration**, not the stdout of the Java example. Depending on the system, use JSON or a logger supporting structured attributes.

Distinguish among:

- **Logs:** record `correlationId`, `callId`, and `operation` for exact querying.
- **Traces:** use traces/spans per the tracing model, storing parent–child relationships and timestamps.
- **Metrics:** count invocations, latency, and errors by bounded-value labels such as `operation`/`outcome`.

Do not place nearly unbounded values like `correlationId`, `callId`, or `userId` into **high-cardinality metric labels**, as this can cause time-series count and storage costs to spike. Individual IDs belong in logs or traces, while aggregated metrics should use stable labels.

Observational advice also incurs overhead: ID generation, context creation, log storage, timing, and callback propagation. Choose pointcuts deliberately; reduce event volume via filtering, sampling, and exporter optimization. Even when sampling, maintain consistent ID creation/propagation policies if other components depend on them to link events.

## 13. Data Safety Rules When Binding Context

Do not use context as an uncontrolled channel for sensitive data. Practical principles:

1. Use the **minimum necessary fields**: correlation ID, call ID, operation name, and a few approved diagnostic fields.
2. Do not log passwords, secrets, access tokens, private keys, personal identifiers, or full payloads just because an aspect can access them.
3. Treat IDs received from clients as external input. Before putting them into logs/headers, validate length and characters to prevent log injection and header injection.
4. Do not use correlation IDs to decide access permissions, tenant, or logged-in user; this is observability data.
5. If tenant or security attributes are needed for business execution, obtain them from an authenticated source and pass them under a dedicated policy rather than trusting self-asserted metadata from the sender.
6. Define log retention periods and ID-sharing rules across organizational boundaries.

Even a seemingly random ID can be used to look up a user's activity. Therefore, exposing or retaining IDs in logs/tracing also requires appropriate data policies.

## 14. Common Implementation Mistakes

### 14.1. Creating a New Correlation ID at Every Join Point

**Consequence:** logs from `checkout` and `inventory` have different IDs, making it impossible to find the same request.

**Fix:** create at the root only if absent; child scopes inherit the same correlation ID; use separate call IDs per invocation.

### 14.2. Only Removing `ThreadLocal` at the End of a Child Call

**Consequence:** the parent scope vanishes even though it is still running.

**Fix:** save `previous` before setting, restore `previous` at the end; call `remove()` only when `previous` is truly `null`.

### 14.3. Forgetting `finally` When `proceed` Throws

**Consequence:** the thread pool continues running subsequent tasks under the old context; logs get tagged with the wrong ID, potentially leaking data across requests.

**Fix:** every exit path from a scope goes through `finally`, including synchronous exceptions. For callbacks and workers, each execution segment also needs its own `finally`.

### 14.4. Using an Aspect Instance Field as `currentCorrelationId`

**Consequence:** concurrent threads/requests overwrite each other if the aspect instance is shared.

**Fix:** do not place per-call data in unsynchronized shared mutable state; use scoped context or explicit passing. When multiple threads share a context, avoid unsafe mutable state.

### 14.5. Assuming `CompletableFuture` Automatically Propagates `ThreadLocal`

**Consequence:** callbacks running on another thread lack the correlation ID.

**Fix:** capture and bind context at callback/task boundaries; always restore the prior context upon completion. Do not assume an executor propagates context unless its contract explicitly states so.

### 14.6. Mixing Up Correlation ID with Call/Span ID

**Consequence:** call graphs fail to represent parent–child relationships accurately, or child calls split into unrelated traces.

**Fix:** clearly define the ID model, when to inherit, and when to create new ones; if a tracing system is in use, follow its API/standard properly.

### 14.7. Putting IDs into Metric Labels

**Consequence:** time-series count grows with request volume, making metrics hard to operate.

**Fix:** keep IDs in logs/tracing and use low-cardinality metric labels.

### 14.8. Accepting Any Incoming Correlation ID Without Validation

**Consequence:** overly long values or control characters can corrupt logs, metadata, or downstream systems.

**Fix:** enforce length limits, valid character sets, invalid-value handling, and trust-boundary policies; IDs carry no security authority.

### 14.9. Creating Context After Logging Starts or Ending Scope Too Early

**Consequence:** early/late logs of an operation lack the same ID, or background tasks start after context has been cleared without being captured.

**Fix:** bind before emitting the first meaningful event, capture before scheduling tasks, and restore when **the current execution segment** finishes. Measuring the logical completion of async tasks is the responsibility of a separate observer.

### 14.10. Logging "Operation Success" When a Join Point Merely Returns a Handle

**Consequence:** the future may later complete with an error even though logs already reported success.

**Fix:** name events clearly, such as `invocation-returned` and `async-completed`. Completion callbacks must distinguish success, failure, cancel, and timeout per the API contract.

## 15. Pre-Deployment Checklist for a Correlation Aspect

| Question | Passing Criterion |
| --- | --- |
| Where is the root of the processing flow? | Clear boundary for creating/accepting correlation IDs |
| Which join points are observed? | Pointcuts are sufficiently precise; avoid excessive duplication |
| How are child calls identified? | Preserve correlation ID, create call ID, record appropriate parent |
| When a child call finishes? | Properly restores the parent's context |
| When there is a synchronous throw? | Original exception preserved; `finally` cleans up scope |
| When switching threads? | Capture, bind, execute, and restore at each boundary |
| When a call returns a future/publisher? | Distinguishes invocation end from logical completion |
| When crossing to another service? | Metadata propagation, input validation, and tracing standard compliance if used |
| When multiple calls run concurrently? | No shared mutable per-call state causing races |
| When recording logs/traces/metrics? | Consistent field names; IDs not placed in high-cardinality metric labels |
| When requests contain sensitive data? | Only permitted metadata included, avoiding secrets/payloads |
| When testing? | Covers nested, concurrent, async, exception, retry, and post-exit restoration |

## 16. Self-Check Exercises

**Scenario 1.** The root request has `corr-A`, and the `checkout` call is `call-01`. It calls `inventory` twice sequentially. What IDs should the two `inventory` logs carry?

**Answer:** both share `corr-A`, but have two distinct call IDs; `parentCallId` can be `call-01` for both if each is called directly from `checkout`.

**Scenario 2.** The `inventory` call finishes and advice calls `CURRENT.remove()`, while `checkout` is still running. What is wrong?

**Answer:** `checkout` loses its context. Advice must restore the `previous` value saved when `inventory` began, not remove unconditionally.

**Scenario 3.** `checkout` schedules a `Runnable` onto a thread pool. Advice restores `ThreadLocal` on the `checkout` thread immediately after submitting the `Runnable`. How can the worker still have the correlation ID?

**Answer:** capture a snapshot before scheduling, bind the snapshot within the `Runnable`'s scope when the worker executes, then restore the worker's `ThreadLocal` via `finally`. Cleanup on the `checkout` thread must still happen at the proper time.

**Scenario 4.** A future is returned normally but completes with an exception after 100 ms. Should business success be logged in after-returning advice?

**Answer:** no. That is merely the join point returning. If the logical task outcome is needed, observe completion and record failure when the future completes exceptionally.

**Scenario 5.** A system uses UUID correlation IDs and puts that ID as a label on a latency histogram. What is the problem?

**Answer:** each request can create a new time series, causing very high cardinality. Replace with low-cardinality `operation`/`outcome` labels; keep correlation IDs in logs or traces.

**Scenario 6.** A request spawns three parallel processing branches. Should they share a single mutable `Context` object so branches update `callId`?

**Answer:** no, if branches mutate `callId` concurrently, races and misattributed logs occur. Share the immutable correlation ID field; each branch creates its own scope and call ID or uses an equivalent context propagation mechanism.

## 17. Key Takeaways

The way to build a reliable correlation aspect is: **accept/create a correlation ID at the processing flow boundary, inherit that ID down into child calls, create a call ID per observed join point, bind context within scope, and always restore the previous context**. When crossing threads, callbacks, or other services, propagate context under an explicit contract. When observing futures or publishers, separate the call's return event from asynchronous work completion.

Correlation IDs answer "which logical flow do these events belong to?", while call context answers "which execution did this event occur in and how does it relate to others?". Aspects are effective when these two rules are applied consistently, at the right boundaries, and without altering business behavior.