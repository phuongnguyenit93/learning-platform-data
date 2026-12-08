# Single Responsibility Principle and Aspect Cohesion in AOP Design

## 1. Goal and context

**Aspect-Oriented Programming (AOP)** is a way to modularize *cross-cutting concerns* that appear across multiple classes or operations: measuring execution time, logging, tracing, permission checks, retry control, context management, and other execution policies. An **aspect** groups **advice** applied at **join points** selected by a **pointcut**. Depending on the execution mechanism, aspect code may be composed via proxies, decorators, code generators, or weaving.

Extracting code out of business logic **does not automatically improve architecture**. If a single aspect bundles security, retry, caching, transactions, logging, and error translation, it can become a "mega-module" where changing one small requirement affects many execution flows. Conversely, splitting every log statement or check into its own separate aspect can make the system hard to understand due to excessive interception points and coordination ordering.

Two design principles address this situation:

1. **Single Responsibility Principle (SRP):** an aspect should have **one primary reason to change**, stemming from one policy or responsibility with a clear owner.
2. **Cohesion:** the advice, pointcuts, configuration, state, and measurements within an aspect should **bind tightly to that shared purpose**. Elements that merely happen to co-occur at the same method do not necessarily belong to the same responsibility.

The practical goal is to recognize what forms a modularizable concern, establish aspect boundaries, design coherent pointcuts, coordinate multiple aspects, and test independent modifiability. This guide presents **general AOP from fundamentals to advanced topics** along with a Java 17+ decorator example illustrating organization around a call.

## 2. What does SRP mean in an aspect?

### 2.1. "One responsibility" means one reason to change

Do not interpret SRP as "every aspect has only one method/advice." A performance-observing aspect may require:

- Before-call advice to capture the start timestamp.
- After-completion advice to compute latency.
- Failure-path handling to update metrics.
- Internal helpers normalizing operation names and metric labels.
- Configuration deciding measurement milestones, observed join point kinds, and overhead budgets.

These elements together serve **a single timing/performance policy**, updated when observability requirements change. They can form a highly cohesive aspect despite having multiple functions.

Conversely, an aspect containing rules for "which roles may approve an order," "how many times to retry on I/O errors," and "what JSON format to log" has **multiple independent reasons to change**: security policy updates, fault-tolerance strategy updates, and telemetry format updates. Putting them in one place increases the blast radius of changes and the risk of breaking unrelated behavior.

Ask: **Who requests the change, why must it change, and do unrelated behaviors have to be touched?** If three changes can be decided by three different operational groups or policies, that is a signal to consider splitting.

### 2.2. "One technical mechanism" is not necessarily one responsibility

Names like `InfrastructureAspect`, `CommonAspect`, or `UtilsAspect` do not prove cohesion. In particular, "everything before/after a call" is not a concrete design purpose. Pieces of logic sharing a technical trait such as "all use reflection" do not automatically share the same responsibility.

At the same time, do not split mechanically by **advice kind** (before/after/around). If one policy needs both before and after hooks to maintain accurate state, separating them into different aspects just to keep one advice per file can expose internal details and increase ordering bugs.

### 2.3. Elements to examine together

An aspect boundary typically comprises:

| Element | What Should It Cohese Around? | Warning Sign |
| --- | --- | --- |
| **Policy/contract** | One consistent commitment or rule | Unrelated rules inside the same aspect |
| **Pointcut** | Join point set serving that exact policy | Overly broad pointcut intercepting every method |
| **Advice** | Steps required to fulfill the policy | Advice mixes business logic and multiple technical tasks |
| **State** | Internal data scoped to the policy lifecycle | Unclear shared counters/timers/permission caches |
| **Configuration** | Parameters changing together with the policy | One config toggles multiple independent features |
| **Dependencies** | Services essential to enforce the policy | Aspect depends on DB, HTTP, cache, mail, and logger |
| **Tests** | Verifying one clear behavior/contract | Editing logging breaks authorization tests |
| **Observability** | Measuring the impact of the policy itself | Unclear which advice layer raised an error |

A highly cohesive aspect has a narrow interface, a name expressing the policy, no extraneous state, and a test suite aligned with anticipated changes.

## 3. Recognizing types of cohesion

In modular design generally, elements grouped because they happen "at the same time" or "use the same tool" are less cohesive than elements serving a single clear functional purpose.

Applied to AOP:

- **Coincidental by timing:** logging, permission checks, and opening a transaction all happen before an operation. This is a weak reason to combine them into one aspect.
- **Shared input data:** trace ID, principal, and request ID sit in the same context. They may share a context abstraction without belonging to the same policy.
- **Shared procedure:** open measurement scope, run business logic, record outcome, close measurement scope. This typically forms one unified observability responsibility.
- **Shared invariant:** every advice in the group must ensure "each operation emits exactly one terminal metric." They are functionally tightly coupled.
- **Shared reason to change:** when latency measurement rules change, start/end points, labels, and timers must update in sync; a single aspect may be appropriate.

Having multiple advice methods does not imply low cohesion. What matters is **the semantic dependency among those advice methods**, not line count.

### 3.1. Pointcut cohesion

A pointcut is cohesive when all selected join points share **the same semantics required by the policy**. For example, a query-timing policy selects only query operations with well-defined completion boundaries.

A pointcut like "all methods starting with `get`" may accidentally intercept:

- Public data-fetching methods.
- Sensitive data-reading methods.
- Cache-reading methods with no I/O.
- Methods returning only an incomplete `Future`.
- Simple getters inside a domain model.

If advice applies the same timeout, transaction, or permission rule to vastly different operations, there is **a lack of cohesion between the policy and the join point set**. Use stable contracts or metadata, meaningful signatures, and API boundaries, then test the exact set of intercepted join points.

### 3.2. State cohesion

A metrics aspect may own counters or timers; a retry aspect may own a retry budget; a security aspect may require a policy evaluator. Do not use a single mutable map inside a `CommonAspect` to store trace context, authentication decisions, and retry counters merely for convenience.

Specifically, an aspect instance may be shared across concurrent calls. Per-invocation state must have clear scoping and synchronization; storing the most recent request's principal or timestamp in a shared field can cause races and data leaks between users.

## 4. Why is a "God Aspect" harmful?

Consider this pseudocode around an arbitrary method:

~~~text
around serviceCall(args):
    if not authorized(args): return emptyResult()
    beginTransaction()
    key = buildCacheKey(args)
    if cache.has(key): return cache.get(key)
    for retry in 1..3:
        try:
            result = proceed(args)
            cache.put(key, result)
            logFullArguments(args, result)
            commit()
            return result
        catch Exception:
            logError()
    rollback()
    return defaultValue()
~~~

This is **anti-pattern pseudocode**, not a runnable program. It contains numerous potential bugs:

- Returning an empty result when unauthorized can mask denial behavior.
- Cache hits return before the transaction closes along the proper path.
- Retries can execute side effects multiple times.
- The cache may receive uncommitted data.
- The original exception may disappear after multiple retries.
- Logging all arguments can leak sensitive data.
- The transaction may fail to roll back on every branch.
- Changing log formatting could inadvertently affect error-handling branches.
- It is unclear who owns each invariant or ordering rule.

Even if syntax and control-flow bugs were fixed, cramming everything into one aspect causes **every policy change to have an excessively wide blast radius**.

### 4.1. Warning signs during review

Indicators include:

1. Names like `EverythingAspect`, `GenericAspect`, or `ServiceInterceptor` that do not describe a single purpose.
2. Multiple flags like `enableSecurity`, `enableCache`, `enableRetry`, `enableAudit` in the same configuration.
3. Advice taking a slew of dependencies just to branch by method kind.
4. Pointcuts full of special-case conditions like "except method X" or "only for service Y".
5. Tests for one feature must spin up database, cache, network, and unrelated policies.
6. Reordering logging changes transaction or exception behavior.
7. Calls protected as "if method has annotation A check permission, if B cache" without a consistent composition contract.
8. Developers cannot identify the policy owner or why the aspect was last modified.

These are signals calling for architectural evaluation, not a rigid command to split every file immediately. Coordination costs, performance, and weaving constraints also influence optimal boundaries.

## 5. Deliberate separation of responsibilities

Instead of one aspect doing everything, responsibilities can be separated:

| Aspect / Module | Primary Responsibility | Should Not Decide On Its Own |
| --- | --- | --- |
| `AuthorizationAspect` | Request allow/deny decision per published policy | Fabricating a "success" fallback when denied |
| `TracingAspect` | Create/link spans, propagate trace context, close span lifecycle | Deciding whether to retry or roll back business work |
| `MetricsAspect` | Record call counts, errors, latency per telemetry contract | Translating failure exceptions into different values |
| `RetryAspect` | Re-execute operations per published retry policy | Allowing retries on non-idempotent writes |
| `TransactionAspect` | Begin, commit, roll back within a defined transaction boundary | Replacing distributed business atomicity with assumptions |
| `CachingAspect` | Look up/store results with explicit key, TTL, invalidation, consistency | Bypassing permission checks on protected data |
| `AuditAspect` | Record audit events per durability and data contract | Using sampled debug logs as complete audit evidence |
| `ContextAspect` | Establish/restore invocation-scoped context when needed | Using shared fields causing principal leaks across invocations |

This table shows one sensible breakdown; occasionally a technical policy needs several small classes or closely coupled concerns can live in one aspect. What matters is **reason to change, contract, and ownership**.

### 5.1. One aspect with multiple advice hooks can still satisfy SRP

Consider a `LatencyAspect`:

~~~java
// Illustrates hypothetical API, not a standalone program.
long startedAt = System.nanoTime();
try {
    return proceed();
} finally {
    metrics.recordDuration(System.nanoTime() - startedAt);
}
~~~

It has one responsibility—measuring elapsed time—one entry, and one exit. If a method returns a `CompletionStage`, synchronous advice measures **time to create the stage**; measuring until completion requires attaching an appropriate callback. Extending it to support async can still belong to **the same reason to change** if the aspect's contract is "measure operation completion time," provided single terminal logic and proper cleanup are ensured.

### 5.2. What should be a helper/library rather than another aspect?

Code such as `normalizeMetricName`, `captureContext`, or `safeTruncate` can be **shared utility functions**, not necessarily a new aspect. An aspect should exist only when it participates in composition at join points. Turning a pure algorithm into an "aspect" solely for reuse adds unnecessary interception and dependencies.

Conversely, if a policy must be injected across many join points and has its own lifecycle, packaging it as an aspect instead of duplicating it in every domain service can be beneficial.

## 6. Java 17+ example: each decorator represents one responsibility

The example below shows three separated cross-cutting layers: **authorization**, **tracing**, and **metrics**. They are implemented as decorators around an interface so composition is clearly observable. Decorators do not weave automatically, but calling `next.call()` matches the concept of `proceed()` in around advice. Each class has one purpose, and the business logic is unaware of which layers wrap it.

Save file `AspectCohesionDemo.java`:

~~~java
import java.util.concurrent.atomic.AtomicLong;

public class AspectCohesionDemo {
    interface OrderOperation {
        String place(String role, String orderId);
    }

    static final class CoreOperation implements OrderOperation {
        @Override
        public String place(String role, String orderId) {
            System.out.println("domain: process");
            return "receipt:" + orderId;
        }
    }

    static final class AuthorizationAspect implements OrderOperation {
        private final OrderOperation next;
        private final AtomicLong denied = new AtomicLong();

        AuthorizationAspect(OrderOperation next) {
            this.next = next;
        }

        @Override
        public String place(String role, String orderId) {
            if (!"operator".equals(role)) {
                denied.incrementAndGet();
                throw new SecurityException("forbidden");
            }
            return next.place(role, orderId);
        }

        long deniedCount() {
            return denied.get();
        }
    }

    static final class TracingAspect implements OrderOperation {
        private final OrderOperation next;

        TracingAspect(OrderOperation next) {
            this.next = next;
        }

        @Override
        public String place(String role, String orderId) {
            System.out.println("trace: begin place");
            try {
                String result = next.place(role, orderId);
                System.out.println("trace: success");
                return result;
            } catch (RuntimeException e) {
                System.out.println("trace: error");
                throw e;
            }
        }
    }

    static final class MetricsAspect implements OrderOperation {
        private final OrderOperation next;
        private final AtomicLong attempts = new AtomicLong();
        private final AtomicLong successes = new AtomicLong();
        private final AtomicLong failures = new AtomicLong();

        MetricsAspect(OrderOperation next) {
            this.next = next;
        }

        @Override
        public String place(String role, String orderId) {
            attempts.incrementAndGet();
            try {
                String result = next.place(role, orderId);
                successes.incrementAndGet();
                return result;
            } catch (RuntimeException e) {
                failures.incrementAndGet();
                throw e;
            }
        }

        String summary() {
            return "attempts=" + attempts.get()
                    + " successes=" + successes.get()
                    + " failures=" + failures.get();
        }
    }

    public static void main(String[] args) {
        AuthorizationAspect auth =
                new AuthorizationAspect(new CoreOperation());
        TracingAspect tracing = new TracingAspect(auth);
        MetricsAspect metrics = new MetricsAspect(tracing);

        System.out.println("caller: " + metrics.place("operator", "order-1"));
        try {
            metrics.place("guest", "order-2");
        } catch (SecurityException e) {
            System.out.println("caller: " + e.getMessage());
        }

        System.out.println("metrics: " + metrics.summary());
        System.out.println("auth: denied=" + auth.deniedCount());
    }
}
~~~

Compile and run:

~~~bash
javac --release 17 AspectCohesionDemo.java
java AspectCohesionDemo
~~~

**Exact stdout:**

~~~text
trace: begin place
domain: process
trace: success
caller: receipt:order-1
trace: begin place
trace: error
caller: forbidden
metrics: attempts=2 successes=1 failures=1
auth: denied=1
~~~

Key takeaways:

- `AuthorizationAspect` only checks permissions per a simple policy, without recording metrics or emitting traces; unauthorized calls never enter `CoreOperation`.
- `TracingAspect` marks invocation lifecycle and distinguishes success/error while **not altering** the return value or exception.
- `MetricsAspect` only counts events; every invocation passing through the wrapper is counted, including the denied call. `failures` in this demo includes `SecurityException`; production systems may need to separate `denied` from `businessFailed`.
- `CoreOperation` owns the business logic. In the demo, `role` is a plain string to show structure; real systems must obtain the principal from a trusted authentication context and enforce permissions at appropriate boundaries.
- Changing the trace formatter only touches `TracingAspect`. Changing authorization rules only touches `AuthorizationAspect` and security tests. Changing metric names only touches `MetricsAspect`.
- Wrapper ordering here is **Metrics -> Tracing -> Authorization -> Core**. Moving `MetricsAspect` inside `AuthorizationAspect` would mean denied calls do not increment `attempts`. That changes statistical semantics and must be decided per the metric contract.

The example is intentionally synchronous and omits caching/transactions to clearly illustrate SRP. Other cross-cutting policies can be added as separate layers when genuinely needed. Do not confuse "each aspect does one thing" with "adding any number of aspects has zero risk": composition order and performance still matter.

## 7. Cohesion and coupling among aspects

**Cohesion** asks: do the parts inside an aspect serve the same policy? **Coupling** asks: how much must one aspect know about or change alongside other aspects?

A desirable architecture has **high cohesion** while minimizing **unnecessary coupling**. For example:

- Metrics does not need to call `AuthorizationAspect.check()` directly; it observes outcomes/error types per contract.
- Tracing should not directly mutate retry counters.
- Authorization should not know how cache exporters format data.
- Transactions should not format sensitive logs or decide sampling rates.

However, **genuine semantic dependencies** exist and must be stated explicitly. Caches returning sensitive data must sit behind proper enforcement. Retries and transactions must coordinate so side effects are not repeated outside contract. Tracing may need to know how many attempts a logical operation made in order to set spans and tags sensibly. Splitting files **does not erase these dependencies**; it surfaces them in the composition structure instead of hiding them inside one long method.

### 7.1. Avoid dependency cycles

A cycle like the following is hard to operate:

~~~text
TracingAspect -> MetricsAspect -> RetryAspect
       ^                             |
       +-----------------------------+
~~~

If aspects call directly back into one another or an interceptor invokes the very join point it intercepts, recursion, double-counting, or deadlocks can result. Place narrow abstractions at a lower layer:

- `TraceContext` carries context without forcing Metrics to call Tracing.
- `PolicyDecision` is a neutral result supplied by Authorization at the boundary.
- `OperationOutcome`/`ExecutionAttempt` describes results for telemetry consumption.
- `Clock`/`Scheduler` can be independent dependencies aiding testability.

Shared abstractions need **state-ownership rules**; if every aspect mutates a shared unconstrained context map, the dependency cycle merely changes shape.

### 7.2. DIP and depending on contracts

The Dependency Inversion Principle (DIP) is useful in AOP: advice depends on small interfaces such as `MetricRecorder`, `PolicyEvaluator`, or `Clock` rather than instantiating database clients, network exporters, and caches inline. This enables:

- Testing advice with fakes without spinning up full infrastructure.
- Swapping observability backends or policy engines without changing interception logic.
- Keeping business code independent of specific weaving tools.
- Capturing dependency failure modes clearly: missing evaluator, failing recorder, clock jumps, or congested exporter.

Do not create meaningless interface abstractions around a trivial function. Place abstractions where they protect genuine axes of change.

## 8. Composition order belongs to architecture, not individual SRP

An aspect with sound SRP can still break the system if ordered incorrectly. Examples:

### 8.1. Authorization and cache

~~~text
Authorization -> Cache -> Domain   (authorization runs on every return path)
Cache -> Authorization -> Domain   (cache hit may skip authorization)
~~~

If a cache stores protected data and returns it directly on a hit, the second chain can leak data. Partitioning cache keys by user mitigates some risk yet **does not replace permission checks** when permissions are revoked or context changes. Thus even a highly cohesive `AuthorizationAspect` requires an explicit composition contract with `CachingAspect`.

### 8.2. Retry and transaction

~~~text
Retry -> Transaction -> Domain
Transaction -> Retry -> Domain
~~~

The two orders produce major differences. With retry outside, each attempt can get its own transaction. With transaction outside, multiple attempts may run inside one transaction unsuitable for recovering after errors. This is valid only when the operation permits retry and the database provides corresponding semantics. A failed transaction may have to roll back completely before a new attempt; never assume every transaction remains usable after arbitrary exceptions.

### 8.3. Logging, tracing, and errors

If an outer error-mapping aspect turns exceptions into fallback results, an inner metrics aspect records an error while an outer metrics aspect records success. Both can be right if they measure **two different quantities** (attempt outcome vs. caller-visible outcome), but they must be named distinctly. Otherwise, conflicting dashboards signal unclear contract boundaries.

Separating responsibilities creates **visible and testable coordination points**. Never let advice order depend accidentally on classpath order, unguaranteed registration order, or filenames.

## 9. How does SRP relate to business rules?

A cross-cutting concern appearing across modules is not automatically allowed to be hidden inside an Aspect. Rules like "cancelled orders cannot be shipped," "balance must not go negative," and "do not transfer money twice" are domain invariants requiring business contracts and independent tests. If only an aspect checks them, paths bypassing proxies/weaving can break the invariant.

An aspect can help **enforce a published policy** across boundaries—such as a standard permission-checking mechanism. However, allow/deny conditions must have a trustworthy policy source and enforcement point. Do not use a generic "ValidationAspect" to silently coerce invalid data into seemingly valid data or swallow exceptions just to keep execution going.

A reasonable split:

| Need | Primary Owner | Reasonable Aspect Role |
| --- | --- | --- |
| Entity invariants | Domain model / service | May measure/record outcomes, never sole protector |
| API preconditions | API contract / boundary | Reuse declared validation, preserve errors |
| Access control | Security policy and trusted boundary | Enforce PEP per clear pointcut, test bypass |
| Retry | Operation contract, idempotency, failure policy | Coordinate attempts under right conditions |
| Audit | Audit contract and durable storage path | Collect lifecycle-accurate events, do not turn debug logs into audit |
| Performance telemetry | Observability contract | Measure per chosen semantics, bound overhead |

**SRP does not mean a policy may exist in only one place.** Multiple protection layers may enforce the same invariant across different boundaries; what matters is having named responsibilities and contracts rather than divergent duplicates.

## 10. Cohesion at asynchronous boundaries

A method may return `CompletionStage<T>` before work finishes. If an aspect records success when the method returns the stage, it is measuring **handle return**, not the business terminal outcome. Supporting async is a decision about **policy semantics**, not arbitrarily tacking on callbacks.

If `TracingAspect` commits to observing a logical operation until completion, it may need to:

- Open a span at start.
- Propagate context across executors/callbacks explicitly.
- Attach an observer to the appropriate completion stage.
- Mark success/error/cancel/timeout at the right moment.
- Ensure the span closes **once**, avoiding races between completion and cancellation.
- Avoid corrupting the business result if the exporter fails.

These steps share high cohesion under a single tracing responsibility. Yet it has no authority to decide retries, rollbacks, or closing worker resources merely because a handle timed out.

A `MetricsAspect` may record the same time under different semantics (queue time, worker time, caller wait time). Avoid generic `latency` names; define start/end points so metrics remain comparable.

For multi-element streams, one aspect may manage **subscription** lifecycle while a separate module counts items; splitting or merging depends on whether they share the same budget, owner, and reason to change. Avoid creating an aspect chain per item if overhead exceeds budget.

## 11. Choosing granularity: too big vs. too small

### 11.1. Aspect too big

When one aspect contains multiple independent policies, change cost rises because:

- Test surface is huge and regressions hit unintended paths.
- Configuration bloats; flag combinations become hard to cover.
- It is unclear which rule caused a given exception.
- Teams owning separate policies edit the same file, increasing conflicts.
- Hard to benchmark individual policy overhead.
- Hard to replace one weaving mechanism or backend without touching the whole module.

### 11.2. Aspect too small

If every step of one policy becomes its own aspect, you may encounter:

- Requiring hyper-granular ordering just for one operation to work correctly.
- Passing `startTime` or correlation context across many places.
- One policy change requiring edits across an entire chain of components.
- Every layer adding interceptor invocations/callbacks, increasing overhead.
- Hard to trace because one behavior is fragmented across too many files.

For instance, there is no need to split `LatencyStartAspect` and `LatencyStopAspect` if both must always run together to measure one duration correctly. Compact around advice managing both start/stop is clearer and safer when exceptions occur.

### 11.3. Rules for choosing granularity

Group elements that share:

1. The same **invariant/policy**.
2. The same **reason to change** and owner.
3. The same **invocation/context lifecycle**.
4. The same explainable **pointcut scope**.
5. The same **testing strategy**.

Split when two groups have different contracts, owners, coordination order, or lifecycles and can evolve independently. Do not decide based solely on method count, line count, or the label "concern."

## 12. Designing pointcuts to support cohesion

Pointcuts decide where an aspect runs. Picking the wrong scope forces advice into numerous special-case branches, reducing cohesion:

~~~java
// PSEUDOCODE / illustration, not a specific AOP API:
// if (methodName.startsWith("get") && !isHealthCheck()
//     && !isInternalCall() && !isCachedSpecialCase()) { ... }
~~~

If you constantly add exceptions by method name, revisit the input abstraction. Consider:

- **Contracts/metadata** expressing the policy to apply, such as a custom-defined `@MeasuredOperation` marker.
- Stable **API boundaries** like a designated group of endpoints or interfaces.
- **Tested configuration rules** describing allowed operations rather than arbitrary name matching.
- **Grouping by lifecycle:** sync, async, and streaming may need different advice or adapters.
- **Join-point coverage tests** to catch new methods accidentally left unintercepted.

A broader pointcut does not mean safer coverage. If a security aspect intercepts only methods outside a proxy, self-invocation can bypass it; if a `MetricsAspect` intercepts internal telemetry methods, it can recurse infinitely.

## 13. Testing SRP and cohesion through independent changeability

A useful test suite spans four layers.

### 13.1. Testing each aspect in isolation

With fake targets:

- `AuthorizationAspect`: allow passes through once; deny never invokes target; proper error type; no secret-leaking logs.
- `MetricsAspect`: counts success, failure, cancellation per contract; exporter failure does not break business execution if policy permits.
- `TracingAspect`: context restored, span closed exactly once on all paths, never retains context from another invocation.
- `RetryAspect`: retries only eligible errors; preserves deadlines and idempotency; does not multiply unsafe side effects.

You should not need to boot the entire application to test a single policy. If tests require every subsystem, the aspect likely has too many dependencies.

### 13.2. Testing composition

Passing unit tests alone are not enough. Execution order must be verified:

| Scenario | What Must Be Asserted |
| --- | --- |
| Authorization deny + metrics | Request/rejection definitions counted accurately; domain does not run |
| Cache hit after permission revoked | Permission check is not bypassed |
| Retry after transaction failure | Fresh transaction/rollback per policy |
| Trace on nested calls | Parent-child context accurate, no duplicate spans |
| Fallback and exception mapping | Caller-visible outcome and attempt outcome recorded under distinct names |
| Async completion/timeout | Observer closed per lifecycle, no double terminal events |
| Self-call bypassing proxy | Does not break business invariants or data protection |
| Slow/unavailable exporter | Telemetry overhead/queue stays bounded |

### 13.3. Deliberate change testing

Try changing a logging policy in tests:

1. Change the trace format.
2. Confirm tracing tests need updating.
3. Verify authorization, business invariant, transaction, and retry tests stay unchanged.

Next try changing permission from `operator` to a configured set of roles: authorization tests change accordingly; metric semantics do not accidentally shift. If one change forces edits across every Aspect, reconsider coupling, interfaces, and shared state placement.

### 13.4. Performance and concurrency

AOP adds code at intercepted join points; multiple nested aspects can increase call overhead, allocations, context switches, or contention. Benchmark:

- Normal and p99 latency with policies enabled/disabled.
- Allocations, context size, and per-advice overhead.
- Cost of pointcut matching and reflection (if any).
- Impact of an overloaded logging/metrics sink.
- Races when an aspect instance is shared across threads.
- Actual invocation counts when combining retry, cache, and transaction.

Never drop permission checks because a benchmark shows cost; optimize the architecture while upholding the security contract.

## 14. Process for refactoring an overloaded aspect

A pragmatic sequence helps split gradually without unintended behavior changes:

1. **List existing behaviors:** all pointcuts, before/around/after hooks, exception mappings, retries, caching, transactions, auditing, and telemetry.
2. **Document observable contracts:** when the target runs, how many times, state transition order, exceptions/returns, resource cleanup, and metrics.
3. **Group by reason to change:** which policies have distinct owners/configs/lifecycles; mark where composition ordering matters.
4. **Write characterization tests:** preserve currently **valid** behavior while flagging anti-patterns that must be fixed per approved requirements.
5. **Extract shared dependencies at the right layer:** `PolicyEvaluator`, `TraceContext`, `Clock`, `CacheAdapter`; do not pull business logic into "common helpers."
6. **Extract one policy at a time:** e.g., telemetry first, then authorization; avoid changing every policy simultaneously.
7. **Declare order explicitly:** check cache hits, denials, retries, commits, and async callbacks on both success and failure paths.
8. **Run integration tests and benchmarks:** verify no join points were lost, no double counting occurs, and exceptions or side effects did not shift.
9. **Remove obsolete branches:** once a policy is extracted, remove unused flags, guards, and legacy code to avoid dual execution paths.
10. **Document owners and contracts:** specify what each aspect is responsible for, what it is not responsible for, and how composition works.

During refactoring, **do not assume all legacy behavior is correct**. If a God Aspect was swallowing `SecurityException`, that is a bug requiring an explicit contract fix and matching tests; preserving broken behavior merely to avoid "regression" can be unacceptable.

## 15. Signs of a healthy architecture

A well-designed aspect typically exhibits:

- A name reflecting one specific policy, e.g., `LatencyMetricsAspect`, `AuthorizationEnforcementAspect`.
- A join point set sharing semantics, backed by coverage tests.
- Advice and helpers serving a single invariant or reason to change.
- Minimal dependencies and a narrow interface; dependencies are contracts with clear interfaces.
- Lifecycle-aligned state handled safely under concurrency/asynchrony.
- Returns and exceptions preserved outside the published policy scope.
- Ordering relative to other aspects configured, documented, and tested.
- No accidental security bypasses via cache hits, retries, callbacks, or direct calls.
- Metrics/logs identifying which policy acted and execution counts.
- Predictable code and test scope when a policy changes.

### 15.1. Quick review checklist

| Question | Healthy Sign | Sign to Revisit |
| --- | --- | --- |
| Why does the aspect change? | One clear owner/policy | Requests from multiple unrelated groups |
| What does the pointcut select? | Join points with shared contract | Broad name pattern with many exclusions |
| How often does advice call target? | Per defined policy | Hidden retries or skipped `proceed` |
| Who owns state? | Proper invocation/adapter scope | Mixing principal, retry count, and cache state |
| Adding a new feature? | Separate module or coherent extension | Adding `if` branches to a catch-all aspect |
| Splitting out a policy? | Unrelated policies stay untouched | Must edit authorization, cache, and metrics together |
| Testable? | Fake target + fake dependencies | Requires spinning up all infrastructure |
| Security/consistency? | Integration tests verify order | Relies on accidental ordering assumptions |

**Practical conclusion:** an aspect satisfies SRP well when **all its parts serve one reason to change**, not when it is shortest or has only one advice method. High cohesion makes policies easier to understand, modify, and test. When multiple aspects are needed, treat **composition order and business contracts** as mandatory design artifacts so independent modules coordinate accurately.