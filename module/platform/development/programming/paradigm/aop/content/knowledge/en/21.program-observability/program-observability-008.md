# Avoiding Duplicate Measurement Across Multiple Aspect Layers or Observation Tools

## 1. A Single Operation Can Be Measured Multiple Times

In **Aspect-Oriented Programming (AOP)**, an aspect can write logs, increment counters, measure durations, or create trace spans at **join points** selected by a **pointcut**. When a program combines multiple aspects, proxies, decorators, interceptors, and automatic instrumentation tools, one business method may be observed by several layers.

For example:

~~~text
Caller
  -> MetricsAspect
     -> LoggingAspect
        -> AutomaticInstrumentation
           -> approveOrder() // executes exactly once
~~~

If all three layers increment the same **business_operation_completed_total** counter when the operation ends, a single approval request gets reported as three executions. Conversely, if they measure **business operation**, **dependency call**, and **trace child span** with distinct meanings, all three measurements may be completely valid.

**Rule:** every measurement must have one **counted unit**, one **specific event/lifecycle milestone**, and one clear **signal owner**. Avoid multiple layers emitting semantically identical events for the same occurrence. Do not merge or delete independent events merely because they share a method name or trace ID.

## 2. Defining Exactly What Counts as Duplicate

One **join point** can match multiple pointcuts and advice; multiple proxies, decorators, or instrumentation agents can observe the same call path. However, an **occurrence** is *one actual happening* of a defined unit (request, operation, attempt, call, or span), whereas a **semantic duplicate** is multiple signals representing *that exact same occurrence at the same level with the same meaning* due to duplicated sources or pipelines.

Two log lines for one method do not automatically prove duplicate measurement: they could be two real calls, a start/end pair, separate attempts, or parent–child spans. Identify **the unit, end milestone, and measurement owner** before removing signals.

## 3. Different Observation Levels

~~~text
One HTTP request
  -> One business operation
     -> Attempt 1 (timeout)
     -> Attempt 2 (success)
        -> Dependency call A
        -> Dependency call B
~~~

Table of units commonly confused:

| Level | One Unit | Appropriate Signals | When Are Multiple Allowed? |
| --- | --- | --- | --- |
| Request | One protocol request | request count, latency | When multiple real requests arrive |
| Business operation | One request to perform a use case | operation outcome, end-to-end duration | When independent operations exist |
| Attempt | One try or retry | attempt count, attempt duration | When an operation can retry |
| Dependency call | One call to a dependency | call outcome, dependency duration | When fan-out or real retries happen |
| Method invocation | One method call/execution | method timer, debug trace | When multiple actual calls occur |
| Trace span | One scoped unit of work | span start/end and attributes | When distinct parent/child spans exist |
| Audit event | One confirmed state transition | event with ID and actor | When multiple real transitions occur |

Do not directly compare **operation count** with **dependency count** to draw flawed conclusions. Do not treat multiple spans in a trace as duplicates: parent and child spans serve distinct roles. Only when they both attempt to represent the exact same outbound call at the same level is there a potential semantic duplicate.

## 4. Symptoms and Damage

### Miscounted Processing Volume

One operation succeeds yet the counter increments by two, doubling reported throughput and conversions. If each failed attempt is recorded as an operation failure, error rates spike even when a subsequent retry succeeded.

### Mixed-Scope Histograms

One timer measures method return after 2 ms, while another measures completion after 700 ms, yet both feed into the same **business_operation_duration_seconds** histogram. Percentiles like p95 lose any clear meaning.

### Traces with Two Spans Describing the Same Action

For example, two instrumenters both create an `"outbound HTTP call"` span around one network request. Span counts and storage costs rise, trace diagrams become cluttered, and readers may mistakenly infer two network calls occurred.

### Duplicated Logs

An `"order.approved"` event is logged by both an outer aspect and an inner interceptor; an appender or forwarding pipeline might also record it twice. Operators cannot easily tell whether two real business actions occurred or one action was logged twice.

### Increased Overhead

Adding proxies, callbacks, context captures, serialization, allocations, metric labels, log I/O, and exporter queues consumes CPU, memory, storage, and adds latency. The increase depends on implementation; there is no universal rule like "two aspects double the latency".

**Note:** a start log and an end log for the same operation are not duplicates, because the two events have different types.

## 5. Seven Common Sources of Measurement Duplication

### 5.1. Two Aspects Emitting the Same Counter

**MetricsAspect** and **ObservabilityAspect** both intercept the business method, each incrementing a counter with the same name, labels, and definition. The call runs once, yet the counter increments twice.

**Solution:** designate a single owner; convert the other aspect to context enrichment or measure a different signal.

### 5.2. Overly Broad or Overlapping Pointcuts

One pointcut selects all public methods in use-case packages; another selects methods carrying an operation annotation. Methods matching both get measured multiple times. The same advice may also be registered twice through configuration.

**Solution:** choose one canonical pointcut at the boundary, add exclusions, or separate scopes by semantic level; inspect the actual set of join points instrumented at runtime.

### 5.3. Multiple Proxies/Decorators Wrapping the Same Object

A service may be wrapped in multiple layers. Each layer sees the same call, yet not every layer is a business operation boundary. Proxy mechanisms may bypass self-invocation, whereas other weaving styles observe different join points; check actual call paths.

**Solution:** choose which layer owns operation metrics, and give distinct measurement names to any other valid layers.

### 5.4. Manual and Automatic Instrumentation

Application code manually creates a span for a dependency call while an automatic agent also creates a span for that exact call. If semantically identical, they can be semantic duplicates. If the manual span represents the broader repository operation and the automatic span represents the internal network request, both are valid: give them distinct names, parent/child linkage, and scopes.

**Solution:** inventory instrumenters, identify which layer creates each span, and disable one source specifically for the overlapping scope.

### 5.5. Retries Making Attempts Outnumber Operations

`RetryAdvice` may invoke inner business logic three times; an aspect inside retry sees three attempts, while an aspect outside retry sees one operation. If both use the metric name `"operation_total"`, numbers lose meaning.

**Solution:** give attempt and operation counters distinct names; record business outcome at the layer that knows the final result.

### 5.6. Async: Measuring at Both Return and Completion

A method quickly returns a `CompletionStage` and the task runs later. If one advice logs `"success"` when the method returns and another observer logs `"success"` when the stage completes, this both double-counts and equates **returning a handle** with **completing the work**.

**Solution:** separate `"submitted/invocation_returned"` from `"operation_completed"`. Only the observer aligned with the completion lifecycle increments the operation completion counter.

### 5.7. Events Duplicated at Collector, Storage, or Dashboard

The application emits once, yet messages get replayed; an exporter is scraped via two targets; a dashboard sums raw data alongside pre-aggregated data. The fault lies downstream of the producer, not necessarily inside the aspects.

**Solution:** compare counts across producer, collector, storage, and queries; use appropriate event identities to detect delivery duplicates, and review aggregations and source labels.

## 6. Designing the Measurement Contract Before Coding

Every measurement should answer four questions:

1. **What am I counting?** A request, a business operation, an attempt, a call, or a span?
2. **Which milestone confirms what is measured?** On call entry, after method return, when a callback runs, after commit, or once the task truly stops?
3. **Who is authorized to record it?** An aspect, interceptor, exporter, or automatic agent?
4. **Which signals represent outcomes?** `success`, `rejected`, `failed`, `cancelled`, or other contract states?

Build an **ownership matrix**:

| Signal | Canonical Emitter | Unit | Timing |
| --- | --- | --- | --- |
| `business_operation_completed_total` | Advice at use-case boundary | Operation | After final outcome |
| `business_operation_duration` | Same boundary or completion observer | Operation | Contract end milestone |
| `business_operation_finished` log | Owner of business outcome | Operation | One completion event |
| `attempt_total` | Retry controller / attempt advice | Attempt | After each attempt |
| `dependency_call_duration` | Interceptor at dependency boundary | Dependency call | After call |
| `request_total` | Protocol observation component | Request | After request |
| diagnostic child span | Instrumenter owning child step | Child work scope | Per span lifecycle |

Two tools can coexist peacefully as long as they do not re-emit the same signal at the same level. If both HTTP latency and business latency are needed, use separate names and labels; never merge them into one histogram.

## 7. Runnable Java 17 Example: Two Advice Layers Double-Counting

This example uses JDK dynamic proxies to simulate two advice layers intercepting an interface method. The first setup records two business metrics for one call; the second assigns the counter to a single owner while the other layer handles tracing separately.

Create the file **DuplicateObservationDemo.java**:

~~~java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;

public final class DuplicateObservationDemo {
    interface ApprovalService {
        String approve(String orderId);
    }

    static final class RealApprovalService implements ApprovalService {
        @Override
        public String approve(String orderId) {
            return "APPROVED";
        }
    }

    static final class Counter {
        int completed;

        void record(String source) {
            completed++;
            System.out.println("COUNT source=" + source
                    + " operation=order.approve");
        }
    }

    static Object proceed(Object target, Method method, Object[] args)
            throws Throwable {
        try {
            return method.invoke(target, args);
        } catch (InvocationTargetException wrapped) {
            throw wrapped.getCause();
        }
    }

    static ApprovalService withCounter(
            ApprovalService next, Counter counter, String owner) {
        return (ApprovalService) Proxy.newProxyInstance(
                ApprovalService.class.getClassLoader(),
                new Class<?>[] { ApprovalService.class },
                (proxy, method, args) -> {
                    Object value = proceed(next, method, args);
                    if (method.getName().equals("approve")) {
                        counter.record(owner);
                    }
                    return value;
                });
    }

    static ApprovalService withTrace(ApprovalService next) {
        return (ApprovalService) Proxy.newProxyInstance(
                ApprovalService.class.getClassLoader(),
                new Class<?>[] { ApprovalService.class },
                (proxy, method, args) -> {
                    boolean observe = method.getName().equals("approve");
                    if (observe) {
                        System.out.println("TRACE operation=order.approve start");
                    }
                    try {
                        return proceed(next, method, args);
                    } finally {
                        if (observe) {
                            System.out.println("TRACE operation=order.approve end");
                        }
                    }
                });
    }

    public static void main(String[] args) {
        ApprovalService real = new RealApprovalService();

        Counter duplicated = new Counter();
        ApprovalService wrong = withCounter(
                withCounter(real, duplicated, "inner"),
                duplicated, "outer");
        System.out.println("result=" + wrong.approve("A-101"));
        System.out.println("duplicate_count=" + duplicated.completed);

        Counter correct = new Counter();
        ApprovalService fixed = withCounter(
                withTrace(real), correct, "business-boundary");
        System.out.println("result=" + fixed.approve("A-102"));
        System.out.println("correct_count=" + correct.completed);
    }
}
~~~

Compile and run:

~~~bash
javac DuplicateObservationDemo.java
java DuplicateObservationDemo
~~~

Exact stdout:

~~~text
COUNT source=inner operation=order.approve
COUNT source=outer operation=order.approve
result=APPROVED
duplicate_count=2
TRACE operation=order.approve start
TRACE operation=order.approve end
COUNT source=business-boundary operation=order.approve
result=APPROVED
correct_count=1
~~~

**Analysis:**

- Both setups call the business method exactly once. Only the misconfigured setup counts two business completions.
- In the fixed setup, printing two `TRACE` lines represents start/end of one scope, not two business operations. Real tracing systems create a single span with context, start/end timestamps, and appropriate parent linkage.
- `withCounter` here counts success only when the method returns normally. Real applications must handle failed/rejected/cancelled under an outcome contract; never count returning an error object as success.
- `Counter` uses `int` for a sequential demo; real counters must be concurrency-safe with proper schemas and cardinality.
- `proceed` unwraps `InvocationTargetException` from reflection to preserve the original exception type.
- The example uses proxies to illustrate general AOP principles; never assume every AOP mechanism intercepts the exact same join-point set.

**Lesson from the example:** you do not need to remove all observation layers. Let each layer emit its own meaningful signal while a single owner counts operation completion.

## 8. Aspect Ordering, Retries, and Measured Duration

The same call can be wrapped in two ways:

~~~text
A: OperationTimer -> RetryAdvice -> BusinessCall
B: RetryAdvice -> AttemptTimer -> BusinessCall
~~~

In **A**, the outer timer measures the whole operation, including retries and any backoff waits occurring inside retry. In **B**, the inner timer runs per attempt, producing N samples across N attempts. That data is valid if B records **attempt_duration**, not **operation_duration**.

~~~text
OperationTimer
  -> RetryAdvice
      -> AttemptTimer
          -> BusinessCall
    1 operation sample
    N attempt samples
~~~

An operation succeeding after three attempts can have:

- **operation_total{outcome=success}: +1**
- **attempt_total{outcome=failed}: +2**
- **attempt_total{outcome=success}: +1**

This is not duplicate measurement; calling the two failed attempts "operation failures" would be a unit error. Aspect ordering also determines whether advice sees attempt errors or the final outcome. Do not just read configuration on paper; inspect actual wrapping order and execution paths.

Caching also alters semantics. A timer outside the cache sees both cache hits and misses; a timer inside the cache sees only actual target calls. Never merge these two durations if they answer different questions.

## 9. Overlapping Pointcuts: Fix at the Source

Consider three pointcuts:

~~~text
P1: every method in the use-case group
P2: every method carrying the operation annotation
P3: every public method in the business package
~~~

If the same method matches P1, P2, and P3, three advice layers may wrap the same join point. Actions to take:

1. Define one **canonical pointcut** for business outcomes, or use an agreed annotation/contract.
2. Narrow P3 to exclude methods that already have an owner; configure explicit exclusions where supported by the tool.
3. Give P1/P2 metrics distinct names if they intentionally measure **two different levels**.
4. Eliminate duplicate registrations of the same interceptor/aspect across modules.
5. Empirically verify the join-point set: proxied calls may intercept differently from self-invocations; call/execution join-point weaving differs from proxies.
6. Add tests with **all** aspects/observability tools enabled simultaneously, because testing each aspect in isolation misses overlaps.

Good pointcuts express semantics and boundaries. Never select every getter, helper, or public method purely for configuration convenience, especially if the data will count business operations.

## 10. When Should You Use a Reentrancy Guard?

Guards help prevent **reentrancy**: logging code calls a method matched by the pointcut, causing advice to trigger itself endlessly. A thread-local guard can help:

~~~text
advice:
    if alreadyInsideThisInstrumentationOnCurrentThread:
        return proceed()
    markEntered()
    try:
        return observeAndProceed()
    finally:
        clearMarker()
~~~

This is pseudocode, not standalone Java. Limitations:

- With two independent instrumenters, each side's private guard **does not stop both from counting**.
- A single request containing two valid nested business operations can have the inner operation's measurement suppressed by an overly broad guard.
- A global boolean breaks under concurrent requests.
- `ThreadLocal` does not propagate across executors and must be cleaned up on the exact thread that set it. Do not hold a marker from a short invocation into an async callback if the scope does not support it.
- When tasks are retried or re-executed, preserve clear operation/attempt semantics; do not treat every re-invocation as a duplicate.

**Design a single owner first before adding runtime guards.** Recursion guards and event-identity deduplication solve two different problems.

## 11. Identity: Trace, Operation, Attempt, Event

Identifiers serve distinct roles:

| Identifier | Represents | Should Not Be Used To |
| --- | --- | --- |
| `trace_id` | A trace spanning multiple spans/operations | Deduplicate all events within the same trace |
| `operation_id` | One occurrence of a use case | Suppress valid internal attempts |
| `attempt_id` | One specific try | Collapse all retries into one attempt |
| `event_id` | One emitted logical event | Treat all events in an operation as duplicates |
| `message_id` | One logical message | Erase traces of valid deliveries/processing tries |

Example:

~~~text
trace = T5
  operation = O8, order.approve
    attempt A1 -> timeout
    attempt A2 -> success
  operation outcome -> success
~~~

Two valid attempts, one business outcome. If the completion event is delivered twice with the same **event_id**, the pipeline may deduplicate duplicate deliveries under appropriate rules; never drop attempt events simply because they share a trace or operation ID.

If using a cache of seen IDs for deduplication, define TTL, capacity, cross-instance state sharing, restart behavior, and eviction edge cases. Matching log text or close timestamps alone is insufficient to verify the same occurrence. Never place per-request/user/trace IDs into common metric labels because cardinality can explode.

## 12. Logs: Distinguishing Distinct Events from Duplicate Records

These lines are not duplicate measurements:

~~~text
operation=order.approve event=started  operation_id=O8
operation=order.approve event=finished operation_id=O8 outcome=success
~~~

because they represent two different milestones. Conversely:

~~~text
operation=order.approve event=finished operation_id=O8 outcome=success source=A
operation=order.approve event=finished operation_id=O8 outcome=success source=B
~~~

may mean two instrumentation sources both emitted the same business completion. Or a collector may have written the same event twice; check `event_id` and the actual source.

To investigate, inspect in a test environment:

- instrumentation source and aspect version;
- semantic operation name and occurrence ID;
- event type (`started`, `finished`, `attempt_failed`...);
- trace/span ID where appropriate;
- where logs are sent/collected.

Never dump all arguments, tokens, session secrets, payment details, or user content to hunt down double counting. Structured logging with stable schemas, redaction policies, and encoding is safer and easier to reconcile.

## 13. Metrics: Double Counting at the Source vs. at Query Time

If a metric counter is incremented twice inside the application, the producer already emits bad data. Yet sometimes the application emits once while dashboard numbers still double:

- An exporter is scraped via two targets within the same sum.
- A pipeline writes the same series to two stores and a federated query merges without deduplicating.
- A recording rule sums pre-aggregated series together with raw series.
- Federation/remote-forwarding configuration ships the same measurement along two paths.
- Source labels get dropped/rewritten so multiple series merge incorrectly.

To pinpoint the cause:

1. Check event/counter increments directly in unit tests / in-memory collectors.
2. Inspect data exposed by the exporter.
3. Check records/series received by the collector.
4. Inspect storage and query aggregations.
5. Fix **the layer introducing duplication**; do not blindly tweak pointcuts if the producer is already right.

For histograms, one operation should contribute one sample matching its duration definition. With sampling, comparing histogram counts against unsampled counters is misleading. Flush timing differences, pending states, and query windows also create discrepancies that are not duplicates.

## 14. Trace Spans: Parent/Child Spans vs. Duplicate Spans

Valid example:

~~~text
span business.operation (150 ms)
  span repository.load (60 ms)
    span database.query (40 ms)
~~~

The three spans reflect three nested scopes. Do not add 150 + 60 + 40 and conclude the request took 250 ms: parent spans already include child time.

Suspicious example:

~~~text
span http.client.request (42 ms) [manual instrumenter]
span http.client.request (40 ms) [automatic instrumenter]
       for the exact same HTTP call
~~~

If both spans represent the entirety of one HTTP request at the same level, the sources may be duplicating. Check instrumenter, operation name, span kind, peer, parent, call site, and timestamps. If the manual span actually measures extra preparation/parsing work, give it a distinct name such as **dependency.enrichment** or **repository.load** and record appropriate parent/child linkage.

Never filter purely by span name: two distinct HTTP calls can share a span name, and one trace can legitimately repeat identical SQL commands.

## 15. Asynchronous Flows: Difference Between Invocation and Completion

A method may return:

~~~java
CompletionStage<Receipt> submitApprovalAsync(Command command);
~~~

This is merely an illustrative API declaration. When called:

~~~text
enter advice
    proceed() -> returns stage
leave advice -> invocation ends
                         task executes...
                         stage completed
~~~

If **after-returning advice** records business success, the stage may not have run yet or may ultimately fail. Distinguish:

- **invocation_returned:** method returned a handle, final outcome unknown.
- **operation_submitted:** a task was accepted for execution if the contract truly guarantees it.
- **operation_completed:** valid completion signal per API, carrying the final outcome.
- **task_released_resources:** task cleaned up upon actual termination; distinct from handle timeout.

With `CompletionStage`, an observer can register `whenComplete`, yet multiple observers incrementing the same counter create duplicates. Designate one outcome owner; other observers may add trace context or distinct signals. Callbacks may run on another thread or immediately if the stage is already done; callbacks must be lightweight and never assume the caller's `ThreadLocal` remains valid. If a callback throws, the dependent stage's state can change; instrumentation needs policies preserving business results.

With plain `Future`, never call `get()` inside advice just to measure, as that blocks the call and can cause deadlocks. With `Publisher`/lazy streams, creation differs from subscription/completion; never subscribe yourself just to log. In multi-branch workflows, one child task completing does not mean the overall operation completed.

Timeouts/cancellations must also be described accurately: the handle can time out before the background task stops. A `"finished"` event must have a clear contract; never tie closing background resources to an external observer while the task is still using them.

## 16. Retries and Distributed Delivery: Why Exactly-Once Does Not Appear Automatically

In distributed systems, a message may be redelivered, a request retried by the client, a task resubmitted by an executor, or telemetry resent by a collector. That could be a **genuinely new processing attempt**, a **redelivery of an old event**, or **merely a query-time duplicate**.

The right mental model:

1. **Business idempotency:** may a command produce side effects multiple times? This is a business design responsibility, not a logging aspect's job.
2. **Measurement ownership:** within each execution, who counts operations and who counts attempts?
3. **Event delivery:** if an event is sent repeatedly, is there a stable event ID and appropriate tracking store?
4. **Query correctness:** are the same telemetry rows being summed twice?

AOP does not automatically provide transactions, durable events, or **exactly-once** execution across services. If durable deduplication across instances is needed, specify storage, TTL, consistency, and retry behavior for the tracking store. You cannot conclude "one business outcome" merely by eyeballing logs.

## 17. Protecting Program Behavior When Instrumenting

Ideal observational around advice should:

- Call `proceed()` **exactly once**, unless retry is an explicitly specified intent.
- Return the original result or propagate the exact exception; never swallow errors or turn failures into successes.
- Record metrics according to the **defined outcome**, rather than mechanically treating every method return as business success.
- Never acquire resources/locks for a short call and hold them across prolonged async work.
- Never use loggers/collectors that can block indefinitely on request paths unless operational targets permit it.
- Handle observer failures cleanly so logging/serialization exceptions never mask business exceptions.
- Use `System.nanoTime()` for intra-process duration deltas; never sum nested durations as if they were independent.
- Capture minimal context only, with explicit security policies and scope cleanup.

A recursion guard is occasionally necessary, yet it never replaces an ownership matrix and must not drop signals from valid nested operations.

## 18. Testing to Prevent Duplicate Measurement

Use in-memory event/metric recorders or test sinks to verify **occurrence counts and semantic scope**, rather than asserting unstable log strings or exact nanosecond timings.

| Scenario | Expectation |
| --- | --- |
| One successful operation | One operation-level success outcome and one duration |
| Two aspects with overlapping pointcuts | Still exactly one business completion owner |
| Helper method called multiple times | No extra business operation outcomes emitted |
| Operation fails | One failed outcome, no success added |
| Retry fails twice then succeeds | One operation success; three attempts if attempts are instrumented |
| Independent nested use cases | Each valid operation measured separately |
| Two overlapping tracing sources | No semantic duplicate spans for the same call |
| Async stage returns before completion | Return is not counted as final completion |
| Timeout/cancel | Handle milestones and task lifecycles properly separated |
| Thread pool reuse | Context/guards do not leak to subsequent tasks |
| Collector delivers duplicate events | Accurate counts if pipeline has deduplication policy |
| Logger/observer throws exception | Business outcome follows defined preservation policy |
| Two instrumenters enabled together | Accurate signal counts at producer and backend |

An invariant check under **N completed synchronous operations, no retries, no sampling** could be:

~~~text
operation_completed_total delta = N
operation_duration_sample_count delta = N
success + rejected + failed + cancelled delta = N
~~~

This holds only if outcomes are mutually exclusive and exhaustive. Account for pending async work, dropped telemetry, sampling, or mismatched query windows when reconciling.

## 19. Process for Tracking Down Doubled Numbers

**Step 1: confirm the unit.** Is the expected figure requests, operations, attempts, or dependency calls? Pick the right source of truth for occurrences.

**Step 2: locate the earliest duplication point.** Send a single call with a fixed ID in a test environment, count events right after advice, then through exporter/collector/storage and dashboard. The first place where 1 becomes 2 is where to fix.

**Step 3: map the call chain.** Identify aspect order and where each metric increments, including automatic tool registrations and manual instrumentation.

**Step 4: inspect pointcuts and scopes.** Check overlapping matches, nested proxies, annotations, advice ordering, self-invocation, recursion, and alternate paths.

**Step 5: designate one owner.** Keep business counters at the boundary that has full outcome contracts; move internal signals to attempt/dependency metrics or distinct traces where meaningful.

**Step 6: test edge paths.** Success, failure, rejection, retries, nested operations, asynchronous completion, timeouts/cancellations, and observer errors.

**Step 7: monitor post-fix.** Cross-check request counts, business operation counts, attempts, and latency histograms over matching windows with compatible labels and sampling policies.

## 20. Common Misconceptions

**"Two spans with the same name are duplicates."** Insufficient: check occurrence identity, instrumenter, and scope. Multiple distinct calls can share a span name.

**"All metric counts must be equal."** False: one request can trigger multiple business operations, one operation multiple attempts, and one attempt multiple dependency calls.

**"Filtering on the dashboard is enough."** It may hide duplicates in queries without fixing mis-incremented counters, duplicated logs, or observers altering behavior.

**"Use a global boolean to prevent duplicates."** Breaks measurements for concurrent requests. `ThreadLocal` also has limits across async boundaries and nested operations.

**"Turn off all internal logs inside an operation."** That can erase useful dependency failures or business milestones. Distinguish distinct meaningful events from duplicated outcome events.

**"Method return equals operation success."** False for `Result.Failure`, `Future`, `CompletionStage`, fire-and-forget tasks, and deferred-commit transactions.

**"Doubled numbers mean the aspect has a bug."** It can also be collector retries, duplicate exporter scrapes, recording rules, or query aggregations.

**"A method intercepted twice means business logic ran twice."** Interception can have multiple layers while the proceed chain enters the target once. Conversely, a buggy advice calling `proceed` multiple times genuinely risks repeating side effects.

## 21. Practical Checklist

- [ ] Every signal has a clear name, unit, completion boundary, and owner.
- [ ] Metric names differ when scopes differ across operation, attempt, dependency, or invocation.
- [ ] Pointcuts are narrow enough, checked for overlaps and duplicate registrations.
- [ ] All manual and automatic instrumentation sources are inventoried.
- [ ] No two sources emit the final outcome for the same operation occurrence.
- [ ] Valid parent/child trace spans are kept; same-scope semantic duplicates are removed.
- [ ] Counters and histograms use low-cardinality labels and identical measurement contracts.
- [ ] Async return, task completion, cancellation, and timeout are distinguished.
- [ ] Retries are not recorded as multiple business operations when they are merely attempts.
- [ ] Context/guard cleanup matches threads and lifecycles properly.
- [ ] Queries and collectors are checked when the producer emits accurately yet dashboards are wrong.
- [ ] Unit/integration tests enable multiple aspects simultaneously and assert exact event counts.
- [ ] Logging never leaks sensitive data and instrumentation never alters business behavior.

**Key takeaway:** the sustainable solution is **giving every signal a clear owner and meaning**, rather than trying to force the whole system down to one aspect, one log, or one span. A business operation is counted once at the operation level; genuinely distinct attempts, dependency calls, and child spans remain fully observable.