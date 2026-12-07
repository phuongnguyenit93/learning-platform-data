# Observing Executor, CompletableFuture, and Reactive Context

## 1. Learning Objectives

In Java, a request may start on an HTTP thread, submit work to an Executor, continue across multiple `CompletableFuture` stages, and call a reactive library. Thread names change yet the work still belongs to one business journey. Conversely, a single pool thread can sequentially serve thousands of unrelated requests. Proper observability requires distinguishing those two cases.

After this lesson, you can:

- Describe the boundaries requiring context propagation in Executors, `CompletableFuture` chains, and reactive pipelines.
- Distinguish an active span on a thread from causal relationships between spans in a trace.
- Separate resource wait time, task execution time, and overall result wait time.
- Explain subscription-scoped Reactor Context and how it differs from `ThreadLocal` or MDC.
- Investigate split traces, unlinked logs, saturated thread pools, and reactive pipelines that never actually ran.
- Design verification tests covering errors, timeouts, cancellation, and thread reuse while controlling data volume and collection cost.

The scope covers Java or Spring Boot applications observed with Datadog. Automatic context propagation depends on your actual JDK, tracer, framework, and library combination. Examples show what to verify; they do not claim a given tracer version automatically supports every Executor or reactive publisher.

## 2. Thread, Task, and Trace Are Three Different Perspectives

A thread is where code runs at an instant. A task is a unit of work scheduled by the application. A trace describes relationships among related activities in one execution. These three concepts do not map one-to-one.

For instance, a quote request might spawn two concurrent tasks: reading policy rules and fetching pricing. They can run on two workers from the same pool. Afterward, a callback combining results runs on whichever worker finished the last task. All three activities can belong to one trace even without sharing the same thread.

| Concept | What it helps answer | What must not be inferred |
| --- | --- | --- |
| Thread and stack | Which code is running or waiting at sample time? | A thread always belongs to one request |
| Executor task | Which work was queued and when did it run? | Every task automatically creates its own span |
| `CompletableFuture` | Which result completed and what depends on it? | Each future corresponds to a new thread |
| Span | Over what interval was an activity measured? | A span existing means it is active on every thread |
| Trace context | Identifiers and info needed to link activities | All request data must be copied along |
| Reactor Context | Subscription-scoped data accessible by operators | A global `ThreadLocal` map shared across the application |

Do not use thread name as the primary join key between logs and traces. Thread names help investigate pools or schedulers, but trace ID and span ID must come from the exact execution context.

## 3. Seeing Asynchronous Boundaries

```mermaid
flowchart LR
    H[HTTP request] --> S[Submit task]
    S --> Q[Executor queue]
    Q --> W[Worker executes]
    W --> F[Future completes]
    F --> C[Callback or dependent step]
    C --> R[Request result completes]
    H -. causal relationship .-> W
    W -. context to carry forward .-> C
```

This diagram illustrates an execution flow; it does not mandate a span on every component. HTTP instrumentation can create the entry span; JDBC or HTTP client instrumentation can create dependency spans inside the worker. Task scheduling may be handled by the tracer to preserve context without emitting a new span for every task.

Three separate questions apply at every edge:

1. Was the work scheduled or subscribed to?
2. When the work ran, did it receive the right execution context?
3. Were meaningful activities inside measured and sent to Datadog?

If a task never ran because it was rejected, you will not find spans from the task body. If a task ran yet held no instrumented dependencies and you added no business span, seeing no separate task span does not prove context was lost.

## 4. Identify the Combination Under Observation

Before explaining a trace, record the environment's configuration:

| Component | Details to record |
| --- | --- |
| Runtime | JDK, distribution, JVM flags |
| Application | Spring Boot, Spring MVC or WebFlux, packaging model |
| Tracer | Java tracer version, agent attachment method, enabled/disabled integration settings |
| Concurrency | Executor types, custom wrappers, common pool, schedulers |
| Reactive | Reactor or other library, version, and clients used |
| Other telemetry | MDC, logging framework, Micrometer, JVM monitoring integrations |
| Identity | `service`, `env`, `version`, and test environment |

Spring Boot provides application configuration; it does not guarantee every async library uses the same context propagation mechanism. Spring MVC can also use `CompletableFuture` or background tasks. WebFlux can encounter blocking code placed on an unsuitable scheduler. Observe the exact execution path.

In particular, internal wrappers, custom publishers, or task runners outside supported integrations can alter automatic context handoff. Do not add manual context-propagation code before checking what existing integrations already do.

## 5. Executor: Measure Both Wait Time and Execution Time

For an accepted task, mark the timestamps:

- `t_submit`: application submits the task.
- `t_start`: worker begins executing the task body.
- `t_end`: task body finishes.
- `t_observed`: waiter or callback processes the result.

Using the same monotonic clock inside the JVM to measure intervals:

```text
submit_to_start = t_start - t_submit
execution_time  = t_end - t_start
submit_to_end   = t_end - t_submit
```

`submit_to_start` is the time from submission until execution starts. It can include queue wait, scheduling overhead, and pre-execution delays. Do not call this entire interval CPU time or assume it reflects only queue depth.

Example:

```text
0 ms       submit
600 ms     task starts
680 ms     JDBC query finishes
700 ms     task finishes
710 ms     callback aggregates result
```

An 80 ms JDBC span can be completely accurate while the user waits over 700 ms. If you only optimize the SQL query, you may miss 600 ms of worker wait. The final 10 ms can also relate to callback scheduling or aggregation work depending on code.

Times of concurrent tasks do not add linearly into total request time. Two 400 ms tasks can overlap almost completely; the request typically waits on the longest dependency path plus orchestration. Inspect the waterfall and dependencies rather than summing all durations.

## 6. Helpful Metrics Around Thread Pools

The measurements below are conceptual names. They do not guarantee exact metric names or claim the Java tracer emits all of them automatically. Identify collection sources from the application, Micrometer/JMX, or matching integrations.

| Measurement | Investigative value |
| --- | --- |
| Active workers | How many workers the pool is currently using |
| Pool size and limits | Whether the pool still has room to scale per config |
| Queued tasks | Backlog pressure building in the queue |
| Submit-to-start time | Pre-execution delay experienced by callers |
| Task execution time | How long work inside actually runs |
| Tasks completed and submitted | Rate of work entering and leaving |
| Tasks rejected | Work refused due to policy or shutdown |
| Timeouts and cancellations | How often callers stop waiting or request stop |

Read these measurements together. A growing queue while active workers hit their limit suggests insufficient throughput relative to incoming load, yet the cause can be a slow dependency, blocking, locks, or CPU. Adding workers might simply overload the database sooner.

With `ThreadPoolExecutor`, the rejection policy also alters user experience. One policy throws an error; another runs the task on the calling thread. Running on the calling thread changes the execution path, so assuming "submit always returns immediately" no longer holds in all cases.

Avoid treating unbounded queues as a solution to load. They can convert early rejections into prolonged latency, growing memory usage, and stale work still sitting in queue.

## 7. Context Is Captured and Activated at Two Different Moments

Context propagation can be pictured in four steps:

```text
When scheduling:
    capture the appropriate logical context of the work

When the task starts running:
    activate that context for the execution scope
    run the task body

When the task finishes, even on error:
    restore the worker's previous context
```

This is pseudocode illustrating the principle, not Datadog API code to copy into an application.

Capturing does not mean keeping one active scope across the submitting thread and the receiving thread. A scope is tied to an execution frame and must be closed in the right place. Context activation must also be cleaned up when code throws exceptions. Otherwise, a reused worker can carry request A's context into request B.

Another mistake is capturing context too early during singleton initialization or when pre-building a reusable task. That context may be empty or belong to a different execution. The unit to examine is each execution of the work, not only where a `Runnable` object was instantiated.

Plain `ThreadLocal` stores data per current thread only. It does not provide propagation rules across pools or publishers. `InheritableThreadLocal` also does not generally solve pools reusing threads created prior to a request.

If manual instrumentation is needed, use the API and guidance matching your running tracer, clearly establishing span ownership, activation scope, and cleanup. Do not manually re-attach trace IDs or span IDs from log strings to "patch" a trace tree.

## 8. Observing a Task Submitted to an Executor

The snippet below shows where scheduling occurs and where work runs. Business methods and error handling are left to the application; this is not a complete program.

```java
Future<OrderResult> future = orderExecutor.submit(() -> {
    return loadAndPriceOrder(orderId);
});
```

Verify at least three outcomes:

1. Inside the task, do supported JDBC or HTTP client spans link into the trace of the request that submitted the task?
2. When `loadAndPriceOrder` throws an error, which component catches it and turns it into the user-visible outcome?
3. After the task ends, does the worker retain any leftover context when running a task for the next request?

With `submit`, `Callable` errors are surfaced via the `Future`. If the application ignores the `Future` and has no other error observability path, business failures may never reach the intended handler. Do not infer from the absence of stack traces in logs that the task succeeded.

Calling `future.get()` creates a blocking wait point. Placing it directly on the request-handling thread can still make the application wait for the full task even though another pool was used. When investigating, measure the waiting thread, the target pool's queue, and downstream dependencies. Offloading work to an Executor does not make total time vanish.

For fire-and-forget work, establish separate completion and failure tracking. HTTP returning 202 or 200 does not prove background work finished. If work must survive restarts or support reliable redelivery, an in-memory task alone does not provide those guarantees.

## 9. CompletableFuture Is a Result Dependency Graph

`CompletableFuture` expresses dependent steps, not a fixed map of threads. Key traits when reading code:

| Combination method | Semantics to observe |
| --- | --- |
| `thenApply` | Transforms a result into a new value |
| `thenCompose` | Chains a step returning another `CompletionStage` |
| `Async` variants | Introduce an asynchronous scheduling boundary |
| `thenCombine` | Combines results from two branches |
| `allOf` | Coordinating future completing once all input futures complete |
| `whenComplete` | Observes the result or error of a stage |
| `handle` or `exceptionally` | Can turn errors into a fallback value or recovery branch |

Callbacks without the `Async` suffix may execute on the thread completing the stage or a thread invoking the completion call depending on state and registration. Do not rely on a specific thread name observed in one test run.

With `Async` variants that omit an `Executor`, the application delegates to the implementation's default execution mechanism. Do not assume that is a dedicated pool suited for your service's I/O work. When resource control and clear load visibility are needed, consider an explicit `Executor` with a managed lifecycle.

Picking an explicit `Executor` does not automatically guarantee trace context. The tracer still must support that scheduling path, or the application needs proper propagation matching the chosen integration.

## 10. Read a CompletableFuture Chain Boundary by Boundary

The example below highlights handoff points. `fetchOrder`, `calculatePrice`, `renderResponse`, and `recordOutcome` are application business methods.

```java
CompletableFuture<Response> result =
    CompletableFuture
        .supplyAsync(() -> fetchOrder(orderId), ioExecutor)
        .thenCompose(order ->
            CompletableFuture.supplyAsync(
                () -> calculatePrice(order), pricingExecutor))
        .thenApply(price -> renderResponse(price))
        .whenComplete((response, error) ->
            recordOutcome(response, error));
```

Read step by step:

- Submitting to `ioExecutor` is the first boundary; queue wait can happen before `fetchOrder`.
- `thenCompose` registers the continuation based on the result. Pricing work is again dispatched to `pricingExecutor`.
- `thenApply` specifies no separate pool. Check whether it performs substantial work or any blocking call.
- `whenComplete` is also a stage in the returned chain; if this callback throws an exception, the chain's outcome can be affected. Outcome-observation code should be designed carefully.

If only `fetchOrder`'s span appears, several possibilities exist: the later branch did not run due to an error, the result was cancelled, pricing created no spans, or context was lost. Confirm the stage ran and performed instrumented work before concluding the tracer lacks propagation.

Do not wrap every line of code in a span just to make the trace tree look fuller. Pick meaningful business steps or boundaries with wait times worth measuring; keep span counts and operation names stable.

## 11. Concurrency, Errors, Timeouts, and Cancellation

Two parallel branches can complete at different times. With `allOf`, one branch failing should not be read as automatically stopping the remaining branches. Cancelling a coordinating future is also not a universal cancellation mechanism for all downstream I/O or work.

Similarly, a Future timeout may only make the caller stop waiting or complete the stage via a timeout path. It does not guarantee SQL queries, HTTP calls, or background tasks halted. Check deadlines and cancellation semantics for each client or framework involved.

| Situation | Data needed |
| --- | --- |
| One branch errors | Error type, originating stage, recovery branch, and final outcome |
| Caller times out | Wait start time, timeout limit, whether downstream keeps running |
| Future is cancelled | Where cancellation was requested, state of related work |
| Task is rejected | Pool, rejection policy, response returned to caller |
| Retry succeeds | Attempt count, total duration, and cause of prior failures |

`exceptionally` returning a fallback value can let the final future succeed even when a dependency failed. In that case, distinguish the technical failure of the dependency call from the final business state. Traces, logs, and metrics should let you recognize both without counting one failure as multiple separate incidents.

Also monitor work still running after timeouts. It continues consuming connections, workers, and CPU. Many expired requests leaving work behind can keep pools saturated even after user traffic drops.

## 12. Reactive: Assembly Differs from Execution

In Reactor, declaring an operator chain usually assembles a pipeline. With many lazy sources, work begins only upon subscription and matching demand. Hot sources, caches, or side effects occurring right inside assembly code behave differently; know which kind of publisher is in use.

```java
Mono<Order> pipeline = repository.findOrder(orderId)
    .map(this::normalizeOrder);
```

Reading the variable assignment alone does not prove the query executed. In WebFlux, the framework typically manages subscription to the returned value. Calling `subscribe()` manually inside a handler "just to be sure it runs" can spawn a separate execution stream, separate errors, and a lifecycle detached from the response.

A publisher can also be subscribed to multiple times. `retry` or `repeat` can trigger extra executions depending on the operator and placement. Thus, assembly count, subscription count, dependency call count, and HTTP request count are all different counts.

When spans are missing, ask first: was the pipeline subscribed to, was there demand, was it cancelled early, or did a conditional branch skip the dependency? Only then inspect propagation and instrumentation.

## 13. Reactor Context Belongs to the Subscription

Reactor Context is data attached to a subscription that operators can read per Reactor rules. It is not pinned to a single thread; schedulers can switch threads while the same subscription continues.

Example using Reactor's `deferContextual` API:

```java
Mono<String> message = Mono.deferContextual(context -> {
    String requestKey = context.getOrDefault("requestKey", "missing");
    return Mono.just("processing:" + requestKey);
}).contextWrite(context -> context.put("requestKey", "demo-a"));
```

The example illustrates application data; `requestKey` is not Datadog trace context and is not guidance to place request IDs as metric tags.

Key points to understand:

- Context flows along the subscription process, so where `contextWrite` sits in the chain affects which operators see the value.
- Context is immutable on update: writing produces a new context for the corresponding scope rather than mutating a global map.
- `deferContextual` reads context when subscription occurs, avoiding stale reads during pipeline assembly.
- Different subscribers can have different contexts even when sharing the same pipeline object.

Do not place a shared mutable variable outside the pipeline and treat it as per-request context. Under concurrent subscriptions, data can be overwritten or cross-contaminated. Nor should you stash entire HTTP request objects, bodies, or sensitive data into context just to correlate traces.

## 14. Switching Schedulers Does Not Mean Losing Context

`publishOn` and `subscribeOn` affect where pipeline execution runs at different stages. They are not "start a new trace" commands. Changing threads also does not automatically prove context was lost.

What needs checking is whether tracing integrations carry context across the operators and clients in use. Application Reactor Context, tracer trace context, and logging MDC are separate mechanisms; whether a bridge connects them depends on specific configuration and versions.

A common situation:

```text
HTTP entry span links properly to dependency spans
yet logs inside a callback lack trace IDs
```

This case may involve log injection, MDC, callback location, or log formatting. It is not enough to conclude all reactive tracing is broken. Conversely, logs sharing an application-passed request ID string do not prove spans are linked properly.

If a blocking API must be called inside a reactive flow, use resource scheduling suited to your workload and framework. Shifting it onto another scheduler avoids blocking event-loop threads, yet still requires managing worker limits, queues, deadlines, and dependencies. A scheduler named for blocking does not conjure infinite resources.

Avoid calling `block()` or `join()` where it can stall threads needed for completion. A sluggish reactive pipeline can stem from resource starvation or deadlocks caused by blocking, not a context bug.

## 15. Span Lifecycle When Work Outlives the HTTP Request

A span has a start and end time. Propagating context to other work does not mean the HTTP span must stay active until all background work finishes. Causality and lifetime are two distinct aspects.

For instance, HTTP accepts a request and returns a response before a background task completes. Decide clearly what is being measured:

- Time to accept the HTTP request.
- Time queued and spent processing background work.
- Time until business status reaches completion or failure.

Do not artificially stretch the entry span just to wrap every background task. Nor should you mark business work complete the moment submission succeeds. If a manual business span is needed, its end boundary must match the measurement goal, handling errors, cancellations, and rejections.

For long-running work or cross-system handoffs, choosing parent relationships, links, or separate traces must follow business semantics and supported features. Do not tamper with IDs to force everything into an endless trace.

An incomplete-looking trace can also result from sampling, collection limits, query windows, or in-flight ingestion. Use task state, logs, and metrics to verify work actually ran rather than relying solely on "does a span show up in Explorer?"

## 16. Workflow to Investigate Split or Mislinked Traces

Test with low traffic, clear environment tags, and comparable configurations:

1. Pick a request with a known path; record timestamp, `service`, `env`, and `version`.
2. Confirm the HTTP entry span exists and the dependency actually ran.
3. Mark the last boundary still linked properly and the first boundary where linkage breaks: submit, callback, scheduler switch, or custom publisher.
4. Check tracer startup loading, relevant integrations, and version combinations.
5. Look for internal wrappers, reused tasks, premature context capture, or duplicate manual instrumentation.
6. Run two concurrent requests with distinguishable data; confirm they do not cross-contaminate contexts.
7. Run another request afterward on the reused pool to detect missing cleanup.
8. Cross-check tracer logs, application state, Agent, and telemetry delivery before concluding.

| Symptom | First direction to check |
| --- | --- |
| Worker has no separate span | Does the task execute instrumented work or a custom span? |
| Dependency becomes a detached trace | Integration, propagation across execution boundary, manual instrumentation |
| Request B gets request A's ID | Scope cleanup, MDC lifecycle, shared mutable context |
| Breaks only after adding a wrapper | Wrapper alters task type, capture timing, or delegation |
| Span ends early | Finish placement, which completion stage is tracked, still-running work |
| No span on timeout | Did the task start, was it cancelled early, sampling and delivery |
| Only logs lose linkage | Log injection, MDC, log format, callback execution site |

Do not work around this by storing an active span in a static field or using a global `ThreadLocal` across all work. Those hacks may make a single-user test appear right yet cause context leakage under concurrency.

## 17. Scenario: Latency Rises Yet JDBC Remains Fast

A quoting service sees HTTP P95 climb from 200 ms to 1.5 seconds. JDBC spans remain around 40–70 ms. Operations initially suspect Datadog is under-measuring database time.

Additional evidence reveals:

- HTTP requests submit tasks to an Executor shared with a data-sync job.
- Active workers frequently hit the pool limit.
- Queued tasks and submit-to-start time rise together.
- JDBC durations inside tasks that have started do not increase correspondingly.
- Several requests time out, yet their tasks continue running.

A better-supported hypothesis is work waiting on execution resources compounded by expired tasks still running. You still need to investigate why workers are held so long: data sync, I/O, locks, or CPU. Growing queues alone do not dictate enlarging the pool.

Remediation options may include isolating workloads by resource goals, bounding queues, enforcing deadlines, and load shedding. Each change requires monitoring errors, throughput, queue wait, dependencies, and business outcomes. HTTP P95 dropping because the system rejects more requests is not proof that all goals improved.

## 18. Controlled Lab Exercise

Use a test environment, synthetic data, and small bounded load. Prepare an endpoint or business flow per case; there is no need to attach spans to every task.

| Case | Behavior induced | Evidence to observe |
| --- | --- | --- |
| Normal Executor | Task calls an instrumented dependency | Trace links properly and task completes |
| Queue wait | A few slow tasks occupy workers | Submit-to-start rises; do not mislabel as query time |
| Task failure | Throw an error inside `Callable` or supplier | Future/stage reflects error; app handles it cleanly |
| Async callback | Hand off a step to another Executor | Trace linkage and execution pool confirmed |
| Two parallel branches | Two dependencies with different latencies | Overlapping spans and matching request duration |
| Error recovery | One stage returns a fallback | Dependency fails yet final outcome has clear semantics |
| Timeout | Caller stops waiting before downstream | Know whether downstream stopped or kept running |
| Reactor scheduler switch | Pipeline crosses a scheduler boundary | Right subscription, no cross-request linking |
| Multiple requests | Two contexts run concurrently then reuse the pool | No context or MDC bleed across requests |

Do not apply unbounded load to fill queues. Use few workers and bounded task counts in lab configuration, with wait limits and resource cleanup. Application-created Executors must handle shutdown; framework-managed resources must follow their lifecycle.

Record results with timestamps and observed outcomes. Do not write "tracing works" from seeing a single trace of a single request. Context bugs typically surface under concurrency, failing callbacks, or worker reuse.

## 19. Tags, Log Correlation, and Cost

Use `service`, `env`, and `version` consistently to filter by deployment version. For pools or work types, pick finite sets with stable names, such as workload category or application-managed pool name.

Avoid using task IDs, future IDs, request IDs, user IDs, or variable thread names as tags on every metric. They can create high cardinality. When you need to trace a specific execution, use appropriate log fields or trace attributes per data policy instead of turning every identifier into an aggregation dimension.

Do not place tokens, cookies, request bodies, or objects containing personal data into context just for convenience across threads. Context can stay alive longer than expected when tasks sit in queues, futures remain incomplete, or subscriptions stay unreleased. Select minimal required data and define its lifetime.

Adding custom spans to every tiny callback can increase overhead, volume, and visual clutter. Prioritize points with investigative value: business stages, critical queues, dependencies, and errors. Measure impacts on CPU, memory, throughput, latency, and telemetry volume in a representative workload.

Do not infer billing mechanics from thread or future counts. Cost depends on products, collected volume, and active configuration. The goal is sufficient evidence to investigate alongside measured, well-understood collection limits.

## 20. Operational Record Template

```text
Business flow:
Service / env / version:
JDK / Spring / tracer / Reactor:
Entry point and user-facing outcome:

Async boundaries:
Executor or scheduler:
Queue type and rejection policy:
Context capture point / execution point:
Instrumented work inside:

Timing breakdown:
Submit-to-start:
Execution:
Total outcome duration:
Parallel branches:

Errors and lifecycle:
Stage where errors are observed:
Does timeout/cancel stop downstream:
Work still running after response:
Resource cleanup and lifecycle:

Evidence:
Traces or investigation timeframe:
Pool / scheduler / dependency metrics:
Correlated logs:
Multi-request and worker-reuse test results:
Remaining observability limits:
```

This template helps shift from "context was lost in async" to a specific verifiable boundary. No sensitive data needs to be stored to describe the phenomenon.

## 21. Self-Check Questions

1. Why does sharing the same thread name not prove two logs belong to the same request?
2. Does a 50 ms JDBC span contradict a task finishing after 900 ms? Which extra interval should be measured?
3. How do capturing context and activating context differ? Why must cleanup run even on errors?
4. Why can you not conclude `thenApply` always runs on one specific thread?
5. What kind of dependency does `thenCompose` express in a future chain?
6. Does a future timeout or cancellation guarantee all downstream I/O stops?
7. How do assembly and subscription differ? What can calling `subscribe()` manually inside a handler alter?
8. Why should Reactor Context not be viewed as a shared `ThreadLocal`?
9. When traces link cleanly yet logs lack trace IDs, which hypotheses should be separated?
10. Is a task having no separate span enough to prove the tracer failed to propagate context?
11. How would you detect context leakage between two requests reusing the same worker?
12. What must you observe to tell that lower latency did not merely come from higher rejection or fallback rates?

Explain using a concrete flow, pointing out where tasks are scheduled, where context must live, and when business outcomes are confirmed. Asynchronous observability pays off when you connect the full work journey, measure wait times, and spot work that keeps running after callers stop waiting.