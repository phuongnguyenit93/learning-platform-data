# Designing Explicit Ordering Instead of Relying on Implementation Details

## 1. Problem: when multiple aspects intervene at the same point

In **Aspect-Oriented Programming (AOP)**, a **join point** selected by a pointcut can simultaneously match multiple aspects. For instance, an order-processing call may need tracing, latency measurement, transient-failure retries, caching, auditing, authorization checks, and resource management. Each advice merely being **correct in isolation** does not ensure the system is right when combined: **coordination order** can change what each advice observes, when it runs, how many times the target executes, and the final result.

Suppose two advices each work properly on their own:

- `Retry` can re-enter the target multiple times upon encountering a transient error type.
- `Metrics` counts calls and measures elapsed duration.

If Metrics sits **outside** Retry, it can measure one **logical operation** spanning all attempts and backoff. If Metrics sits **inside** Retry, it can run **per attempt**. Both designs can be valid, yet they carry **different meanings**.

Hence, the core principle of this lesson is:

> **Define ordering relationships via verifiable semantic requirements, declare those relationships explicitly, and fail early if multiple advices cannot be arranged into a consistent chain. Never rely on class names, declaration order, package scan order, collection layout, or classloader accidents.**

### Objectives

After this lesson, you can:

1. Distinguish **advice order**, **aspect instantiation order**, **registration order**, **weaving order**, and **runtime event order**.
2. Understand how multiple around advices **nest** and why before, after, error, and `finally` behaviors have different orderings.
3. Build **explicit constraint relationships** such as `Trace wraps Retry` and `Retry wraps MetricAttempt` according to measurement goals.
4. Design precedence using **priorities**, **partial orders / dependency graphs**, **concern groups**, and tie/cycle handling policies.
5. Analyze complex scenarios: retry, cache, authorization, transactions, audit, short-circuiting, error handling, async completion, and nested calls.
6. Avoid pitfalls like relying on reflection order, class loading order, file names, or `HashMap` iteration order.
7. Run a complete **Java 17** program that orders an interceptor chain via explicit priorities and shows how “per attempt” metrics differ from “per logical call” metrics.
8. Test ordering configurations across **success, failure, skip, retry, concurrency, and async**.

Scope is **foundational and advanced AOP in general**. Specific precedence syntax, defaults, and numeric priority meanings **differ across AOP engines**. Ordering examples in this lesson use **explicitly defined policies** rather than imposing them as a standard for all tools.

## 2. Kinds of order that must not be equated

A rule placing **aspect A outside B** does not mean every log line of A must appear before B. To design an **explicit** order, first separate these levels:

| Order | Subject being discussed | Usable as a precedence contract? |
| --- | --- | --- |
| **Source / instantiation** | File order, class declaration, instance creation | Does not guarantee advice order on its own |
| **Registration** | Order interceptors are added to a registry | Only if the API publishes a sorting rule |
| **Build / weaving** | Order compiler/weaver processes inputs | May affect artifacts, does not by default determine runtime nesting |
| **Aspect precedence / advice order** | Mandatory relation among selected advice layers | The subject to specify per engine, including across advice kinds |
| **Runtime events** | Sequence of enter, return, throw, finally, short-circuit, and retry | Consequence of composition order **plus** control flow |
| **Business effects** | Permissions, transactions, data writes, commits, event emission | Cannot be inferred from a single log's position |

**Coverage differs from order.** Even when precedence is specified accurately, an advice still will not run if its pointcut does not match, the join point lies outside weaving scope, the caller bypasses the proxy, a runtime condition is false, or an outer advice skips the continuation. Fixing order never fixes selecting the wrong set of points or the wrong call path.

Likewise, for before, after-returning, after-throwing, finally, and around, the meaning of “before” or “after” is tied to a **specific boundary**. Test across normal return, exception, and short-circuiting; never treat an order seen in one run as a guarantee of the AOP tool.

## 3. Foundational model: outer and inner order

Suppose we have two around advices A and B. We declare **A wraps outside B**:

~~~text
caller
  |
  v
A.before
  |
  +--> A.proceed()
          |
          v
       B.before
          |
          +--> B.proceed()
                  |
                  v
                 target
          |
       B.after
  |
A.after
  |
caller
~~~

If target returns normally and both A and B call `proceed` once, the observed order is:

~~~text
A before
B before
TARGET
B after
A after
~~~

**Core observation:** *Outer `before` runs before inner `before`, whereas outer `after` runs after inner `after`.* Thus a rule “aspect A takes precedence before B” must clarify that it refers to **nesting/precedence**, not that every log line of A precedes every log line of B.

### 3.1. On the error path

If target throws `E` and both advices simply log and rethrow:

~~~text
A before
B before
TARGET throws E
B catch E
B finally
A catch E
A finally
CALLER receives E
~~~

If B **catches E and returns a fallback**, A may only see a **normal return**. If B transforms E into error E2, A sees E2. **Errors observed in outer advice may already have been transformed by inner advice.** Therefore order is part of the error semantics contract.

### 3.2. When outer advice does not call `proceed`

~~~text
A around:
    if cacheHit:
        return cachedValue
    return proceed()
~~~

When `cacheHit=true`, B and target may **not run**. This does not mean B has the wrong priority; B simply never received an occurrence on this branch.

If B is a **mandatory** authorization check sitting inside a cache that can return early, that can be a critical architectural flaw. Design so mandatory policies cannot be skipped or are enforced at an independent trusted boundary.

### 3.3. When advice calls next multiple times

~~~text
A around retry:
    for attempt in attempts:
        try:
            return proceed()
        catch transientError:
            maybeRetry()
~~~

If B sits inside A, **B can run per attempt**. If B sits outside A, B may run **once for the logical operation**. This semantics also depends on whether the engine permits invoking the continuation multiple times and how inner advices are re-executed. Never apply retry pseudocode blindly to every engine.

## 4. Write semantic goals before setting priorities

A good design does not start with “give aspect X priority 1, Y priority 2” before knowing **why**.

Instead, write testable requirements:

- “Total trace measures from caller entering the boundary until retry ends.”
- “Metric `attempts` increments once per target attempt.”
- “Authorization must be checked before any path can cause sensitive side effects.”
- “Audit success is recorded only after confirmation conditions hold, not merely upon temporary target return.”
- “Does a cache hit count as a logical request or a target invocation?”
- “Span cleanup runs on both success and failure; for async, follows task completion if the span is defined end-to-end.”
- “Telemetry errors must not mask business errors if telemetry is declared best-effort.”

Only then translate into relations:

~~~text
TraceTotal OUTER_THAN Retry
Retry OUTER_THAN MetricPerAttempt
Authorization OUTER_THAN CacheWithEarlyReturn
~~~

This is **a relation representation notation**, not configuration syntax of any tool. In a real system, some constraints are solved by ordering, while security/commit constraints may need enforcement at more explicit boundaries.

### 4.1. Separate “must run” from “runs in order”

If the requirement is “authorization is never bypassed”, simply placing Authorization outside Cache **does not prove** the entire application is protected: direct target calls, self-invocation past a proxy, or another entry point can bypass both. Enforce at a trusted boundary and add negative tests.

If the requirement is “audit logs after commit”, placing Audit after the method body is insufficient if commit occurs later or a future reports completion later. Advice order must pair with the **correct definition of the completion event**.

### 4.2. Name metrics by scope

Two clear names:
- `logical_operation_duration`: includes retries, backoff, and defined completion events.
- `attempt_duration`: measures each target attempt.

If both are named `duration`, changing retry and metric order without renaming dashboards renders before/after numbers semantically incomparable.

## 5. Ways to declare explicit precedence

### 5.1. Total order via an ordered list

When only a few interceptors apply at one boundary, you can declare:

~~~text
outermost -> [TraceTotal, Authorization, Retry, MetricPerAttempt] -> target
~~~

Pros: easy to review and test. Trade-off: with many independent aspects and growing modules, a global list grows long and encourages unwanted coupling.

**Note:** list order only means something if **the composition API actually specifies** “first element is outermost” or “first element runs first”. Document the rule and test it rather than leaving it to helper constructors.

### 5.2. Numeric priority or rank

An internal policy might define:

~~~text
lower priority number = outer layer
TraceTotal:        10
Authorization:     20
Retry:             30
MetricPerAttempt:  40
~~~

This is **an arbitrary policy defined for this lesson**. Another engine may treat larger numbers as higher priority or sort `before` and `after` differently.

Specify:
1. Does smaller/larger priority correspond to **outer/inner** or merely “evaluated earlier”?
2. Are duplicate priority configurations rejected?
3. If only one aspect matches a join point, does priority have any side effect?
4. If an outer advice short-circuits, do inner advices run?
5. On error/return, how is unwinding order defined by the engine?

**Design recommendation:** For advice pairs with mandatory semantic dependencies, **fail fast** on duplicate/undefined priorities rather than silently falling back on class name or registration order.

### 5.3. Partial order

In large systems, not every pair of aspects needs a relative constraint. You can write:

~~~text
TraceTotal      -> Retry
Retry           -> MetricPerAttempt
Authorization   -> Cache
~~~

`A -> B` means **A must sit outside B** in the example. This forms a directed constraint graph, not necessarily forcing a unique order among unrelated nodes.

If a linear chain is needed, **topological sort** can be used. Distinguish:
- A **valid partial order** states only mandatory pairs.
- An **implemented total order** must choose an arrangement for all applied elements.
- **Unconstrained** elements may swap per a defined tie-break, or the system may require additional precedence rules.

Do not assume topological sort always yields **one** unique result. With unrelated nodes, multiple valid orders usually exist.

### 5.4. Detect cycles instead of guessing

Example:

~~~text
A OUTER_THAN B
B OUTER_THAN C
C OUTER_THAN A
~~~

This is a contradictory cycle; no linear nesting satisfies all three. The system should report a **configuration error**, rather than accidentally picking “last one wins”.

In CI, include a graph check:
- Do all aspect/advice names exist?
- Are there dangling dependencies?
- Are there cycles?
- Are there contradictory rules?
- Are any nodes unspecified when policy requires a total order?
- Does ordering shift when feature flags or applied aspect sets change?

### 5.5. When to use concern groups?

You can define **phases/boundaries** instead of a long priority table:

~~~text
RequestBoundary
  └─ Governance (auth, quota)
      └─ LogicalOperation (trace, retry)
          └─ AttemptBoundary (metric, transient-IO)
              └─ Target
~~~

This helps when the aspect count is large. However, “groups” must be **enforced and verified** at runtime, not merely nice source directories or package names.

## 6. Things that should not be the basis of precedence

### 6.1. File names and class names

Naming `01Tracing`, `02Retry`, or alphabetical prefixes does not guarantee every engine sorts by name. Refactoring a class name can silently alter behavior if you relied on an undocumented convention.

If an application **deliberately** sorts by name, that must be defined as an ordering contract with tests; semantically meaningful priorities/constraints are still preferable.

### 6.2. Reflection order

Java reflection returns method/field arrays under API rules that provide no **general contract on source declaration order** usable as precedence. Never rely on “on my machine's JDK, method A appears before B” to order advices.

### 6.3. HashMap/HashSet iteration order

A `HashMap` or `HashSet` lacks the iteration order contract needed for precedence. Even if output looks stable across a few runs, it must never serve as implicit ordering configuration.

### 6.4. Classloader or module scan order

Scanning configurations can depend on classpath, loaders, artifacts, build tools, and incremental builds. Which class is discovered or loaded first **carries no business meaning** that its advice should wrap outside or inside another.

### 6.5. Weaving order

A tool may transform bytecode in multiple passes and insert hooks at different locations. Even though pass order affects output within an engine, **transformation order** does not always equal **runtime nested advice order**. If behavior depends on pass ordering, consult engine docs and write corresponding bytecode/runtime tests.

### 6.6. “Ran it once and it looked right”

One test only demonstrates behavior for that specific artifact/config/runtime. If ordering is not declared and supported as a contract, new versions, new modules, different classpaths, or a refactor can change results. Tests are **evidence verifying a contract**, not a substitute for defining the contract.

## 7. Java 17 example: two valid orders, two different metric scopes

The following example uses no specific weaving engine or pointcut DSL. It creates an **explicit interceptor chain** in Java 17 and sorts by priority under the policy:

> **Smaller priority number = outer advice. Duplicate priority = configuration error.**

Each run uses a fresh `WorkTarget`. Target fails with `TransientFailure` on the first attempt and succeeds on the second attempt. `Retry` permits at most two attempts. `Metric` prints `begin/end` in `finally` to observe each run of its enclosed segment; this is a **scope marker**, not a nanosecond stopwatch.

The program runs two cases:

- **Case 1:** Trace( Retry( Metric( Target ))) → Metric appears **per attempt**.
- **Case 2:** Trace( Metric( Retry( Target ))) → Metric appears **once per logical call**.

Create the file **`ExplicitAdviceOrderDemo.java`**:

~~~java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

public class ExplicitAdviceOrderDemo {
    @FunctionalInterface
    interface Work {
        String execute();
    }

    @FunctionalInterface
    interface Next {
        String run();
    }

    @FunctionalInterface
    interface Interceptor {
        String around(Next next);
    }

    record Stage(String name, int priority, Interceptor interceptor) {}

    static final class TransientFailure extends RuntimeException {
        TransientFailure() {
            super("temporary outage");
        }
    }

    static final class WorkTarget implements Work {
        int attempts;

        @Override
        public String execute() {
            attempts++;
            System.out.println("TARGET attempt " + attempts);
            if (attempts == 1) {
                throw new TransientFailure();
            }
            return "OK";
        }
    }

    static Interceptor trace() {
        return next -> {
            System.out.println("TRACE enter");
            try {
                String result = next.run();
                System.out.println("TRACE return " + result);
                return result;
            } catch (RuntimeException error) {
                System.out.println("TRACE throw "
                        + error.getClass().getSimpleName());
                throw error;
            } finally {
                System.out.println("TRACE finally");
            }
        };
    }

    static Interceptor retry() {
        return next -> {
            for (int attempt = 1; attempt <= 2; attempt++) {
                System.out.println("RETRY attempt " + attempt);
                try {
                    return next.run();
                } catch (TransientFailure error) {
                    System.out.println("RETRY observed transient");
                    if (attempt == 2) {
                        throw error;
                    }
                }
            }
            throw new AssertionError("unreachable");
        };
    }

    static Interceptor metric() {
        return next -> {
            System.out.println("METRIC begin");
            try {
                return next.run();
            } finally {
                System.out.println("METRIC end");
            }
        };
    }

    static Work compose(Work target, List<Stage> stages) {
        List<Stage> sorted = new ArrayList<>(stages);
        sorted.sort(Comparator.comparingInt(Stage::priority));

        Set<Integer> priorities = new HashSet<>();
        for (Stage stage : sorted) {
            if (!priorities.add(stage.priority())) {
                throw new IllegalArgumentException(
                        "duplicate priority " + stage.priority());
            }
        }

        Work current = target;
        for (int index = sorted.size() - 1; index >= 0; index--) {
            Interceptor interceptor = sorted.get(index).interceptor();
            Work inner = current;
            current = () -> interceptor.around(inner::execute);
        }
        return current;
    }

    static void demonstrate(String title, List<Stage> stages) {
        System.out.println(title);
        Work work = compose(new WorkTarget(), stages);
        System.out.println("CALLER " + work.execute());
    }

    public static void main(String[] args) {
        demonstrate("CASE 1: per attempt", List.of(
                new Stage("Metric", 30, metric()),
                new Stage("Trace", 10, trace()),
                new Stage("Retry", 20, retry())
        ));

        demonstrate("CASE 2: logical call", List.of(
                new Stage("Retry", 30, retry()),
                new Stage("Metric", 20, metric()),
                new Stage("Trace", 10, trace())
        ));
    }
}
~~~

Compile and run with JDK 17 or newer:

~~~bash
javac ExplicitAdviceOrderDemo.java
java ExplicitAdviceOrderDemo
~~~

**Expected stdout, in exact order:**

~~~text
CASE 1: per attempt
TRACE enter
RETRY attempt 1
METRIC begin
TARGET attempt 1
METRIC end
RETRY observed transient
RETRY attempt 2
METRIC begin
TARGET attempt 2
METRIC end
TRACE return OK
TRACE finally
CALLER OK
CASE 2: logical call
TRACE enter
METRIC begin
RETRY attempt 1
TARGET attempt 1
RETRY observed transient
RETRY attempt 2
TARGET attempt 2
METRIC end
TRACE return OK
TRACE finally
CALLER OK
~~~

### 7.1. Why does the declared list order not decide the outcome?

In Case 1, `List.of` is written in the order `Metric, Trace, Retry`. Yet `compose` sorts by priority numbers `10, 20, 30`, producing the chain **Trace → Retry → Metric → Target**. Thus output begins with `TRACE enter`, not `METRIC begin`.

This avoids an implicit dependency on declaration order. **Defining the contract that smaller number sits outside** is part of the design; using `Comparator.comparingInt` directly implements that contract.

### 7.2. Why must the chain be built from inside out?

Once sorted as `Trace(10), Retry(20), Metric(30)`, the loop walks **from the end of the list back to the start**:
- Start with `Target`.
- Wrap `Metric(Target)`.
- Wrap `Retry(Metric(Target))`.
- Wrap `Trace(Retry(Metric(Target)))`.

Consequently, calling `work.execute()` enters **Trace first**. If code wrapped from front to back, the last element could end up outermost and **invert the meaning** of priority; test the builder, not just the comparator.

### 7.3. Why does Case 1 record Metric twice?

`Retry` sits outside `Metric`, so each time `Retry` calls `next.run()`, execution enters `Metric`. Attempt 1 throws `TransientFailure`, Metric's `finally` still prints `METRIC end`; Retry catches the allowed exception type and retries. Attempt 2 succeeds, and Metric runs once more.

Thus a single successful logical operation can produce:
- **Two attempt measurements**.
- **One normal return** at Trace.
- **One internal failure** handled by Retry.

If a “final business error count” metric were incremented inside Metric on the first attempt, a dashboard could report a failed attempt even though the caller received OK. That is fine if the metric is named by **attempt**, yet wrong if advertised as a logical-call failure.

### 7.4. Why does Case 2 record Metric only once?

Metric sits outside Retry. It calls `next.run()` once, yet that continuation is **Retry**; Retry itself calls target twice. Therefore Metric opens one scope before Retry and closes it after Retry finishes successfully.

That is the logical-call scope. When measuring real time, it includes backoff, queueing, and everything inside Retry. A per-attempt metric placed inside Retry has a different scope; define names and histograms clearly.

### 7.5. Why does `TRACE return OK` appear only once per case?

Trace sits outside both Metric and Retry. It observes only the final result of `next.run()`. Retry handled attempt 1's transient error and ultimately returned OK; Trace does not automatically know an internal failure occurred unless separate attempt details are reported.

Similarly, if Retry exhausts attempts and rethrows, Trace prints `TRACE throw TransientFailure` along its error branch. An outer advice observes **the outcome after inner advices have applied their policies**.

### 7.6. Why are duplicate priorities rejected?

`compose` creates a `HashSet<Integer>` to check duplicates after sorting. If two Stages share a priority, the program throws `IllegalArgumentException` instead of relying on element order or sort stability as an implicit tie-break.

Not every system **must** forbid ties. Another design can use an explicit secondary key like phase, immutable identifier name, or `before/after` relation. Still, when an advice pair has an important business relationship, **rejecting under-specified configuration** is usually safer than accidentally changing semantics after a refactor.

### 7.7. Intentional limitations of the program

- This is a plain-Java interceptor chain, **not bytecode weaving** and without a pointcut DSL.
- Target has a single method; all `Stage` layers apply to that method without complex filtering.
- Retry catches only one specific exception type and runs two attempts, without backoff, timeout, or idempotency keys.
- `WorkTarget` is instantiated fresh for each case so attempt counts reset to 1 per case.
- `METRIC begin/end` illustrates scope rather than measuring real duration.
- There is no concurrency or async in the example; advanced testing must cover those cases.
- Do not infer from the example's ordering that another engine interprets numeric priorities identically.

## 8. Designing order for retry, tracing, and metrics

### 8.1. Two observation levels should have distinct names

Many systems need **both** kinds of metrics:

~~~text
TraceTotal(
    LogicalMetrics(
        Retry(
            AttemptMetrics(
                Target
            )
        )
    )
)
~~~

For example:
- `LogicalMetrics`: one measurement per logical request, including retries.
- `AttemptMetrics`: one measurement per attempt performed by Retry.
- `TraceTotal`: trace span of the entire defined boundary.

An AOP tool may express the two metrics via two advice instances or a dedicated tracing/metrics system. What matters is not the number of aspect objects, but **the scope of each event**.

### 8.2. Inside retry there may be multiple other advice layers

If Retry wraps `AuditAttempt` or a per-attempt metric, audit/metrics can run multiple times. If it wraps a transaction scope, each attempt can receive its own transaction, **if** the transaction and retry mechanisms are designed that way.

Do not assume nesting order alone yields desired commit/rollback semantics: transaction resources, propagation, isolation, and external side effects have independent contracts. Tests must prove actual commits and effect counts, not just advice order.

### 8.3. Retrying a transient error is not necessarily safe

Consider a money-transfer request to an external system. Attempt 1 may have committed yet lost the response; Retry running attempt 2 duplicates the side effect. Even if advice order is completely right, the system is still wrong without idempotency keys, retry policies, and status verification.

**Correct ordering is necessary but not sufficient for correctness.**

## 9. Cache and authorization: order can become a security boundary

Suppose Cache can return early without calling `proceed()`.

**Design 1:**

~~~text
Authorization(
    Cache(
        Target
    )
)
~~~

If every invocation requiring a permission check is guaranteed to pass through the Authorization wrapper, permissions are checked even before a cache hit. Yet this still does not guarantee every application access path goes through the wrapper; the trusted boundary must be protected.

**Design 2:**

~~~text
Cache(
    Authorization(
        Target
    )
)
~~~

On a cache hit, Cache can return immediately and **skip inner Authorization**. If permissions are determined per user/tenant and cached values are improperly shared, unauthorized data leakage risks arise.

### 9.1. When can caching sit outside authorization?

In a tightly engineered system, public data or a cache attached to an already-authenticated boundary whose cache key includes proper permission partitioning can form a different design. Never assert every Cache must always sit inside every Auth advice. The right questions are:

- At which boundary is Auth enforced?
- Does the cache hold user- or tenant-specific data?
- Is a cache hit permitted to skip target and inner advices?
- Are permissions checked on every entry path, including direct target/proxy bypass?
- Can permissions change after a cache entry is created?

Explicit ordering aids review, yet **mandatory security policies must be proven at the trust boundary**, not merely by a nesting diagram.

### 9.2. Cache-hit metrics differ from target-execution metrics

~~~text
RequestMetrics(
    Cache(
        TargetMetrics(
            Target
        )
    )
)
~~~

In this model:
- `RequestMetrics` counts both cache hits and cache misses.
- `TargetMetrics` runs only when Cache forwards to Target.
- A cache hit yields 1 request yet 0 target executions.

Swapping the two metrics changes what dashboards mean. Never apply the same label “requests” to non-equivalent scopes.

## 10. Transactions, auditing, and the moment of “success”

Transaction and audit illustrate where wrapper order can be necessary yet insufficient.

~~~text
Audit(
    Transaction(
        Target
    )
)
~~~

If `Transaction` only returns after a successful commit, outer Audit can observe post-commit outcome. Yet there are transaction models where commit occurs elsewhere; async APIs returning a future before commit; and audit sinks that do not persist atomically with the transaction. **You cannot treat an “after Transaction” log line as proof commit completed** without confirming the contract.

Conversely:

~~~text
Transaction(
    Audit(
        Target
    )
)
~~~

Audit inside the transaction boundary may record “success” when Target returns, before transaction commit fails. If audit is written to an external non-transactional system, audit logs and durable data can diverge.

### 10.1. Name the exact event to audit

There are many distinct milestones:
1. Request received.
2. Authorization checked.
3. Target body executed.
4. Transaction preparing to commit.
5. Commit completed according to storage.
6. Event published/durably stored.
7. Caller received result.
8. Asynchronous task finally completed.

In complex systems, these milestones can be far apart. Identify which milestone an **audit event** represents and place logic where that milestone can be proven. Sometimes a transactional outbox, domain events, or transaction callbacks are needed instead of merely flipping advice priority.

### 10.2. Never create side effects in a “before” advice just because it runs first

A before advice can run before Target is rejected by an inner advice. Recording “payment succeeded” in `before` misnames the event. A before advice may log “attempt started” or “request received”, never presuming the final outcome.

### 10.3. Retry and transaction

A policy requiring a separate transaction per attempt must have **retry wrapping outside the transaction boundary** in an appropriate structure:

~~~text
Retry(
    Transaction(
        Target
    )
)
~~~

Yet that only expresses wrapper scope; whether a real transaction opens/closes per attempt depends on implementation, propagation, and database behavior.

If:

~~~text
Transaction(
    Retry(
        Target
    )
)
~~~

then multiple attempts may execute inside the same transaction context; this can affect rollback, locks, and isolation. Never assume the two structures are equivalent merely because the caller eventually gets OK.

## 11. Exception handling: which advice sees which error?

Suppose `A(B(Target))`.

- Target throws `E`.
- B catches E, then **rethrows E** → A can see E.
- B catches E, then **throws E2** → A sees E2.
- B catches E, then **returns fallback** → A may see normal return.
- B's `finally` itself throws F → F may replace E as seen by A.
- B does not call continuation → Target does not run; outcome depends on B.

Thus a declared order does not just dictate logging: it can determine the **exception type/cause** reaching the caller.

### 11.1. Best-effort telemetry

If logging/metrics are observation-only, usually ensure telemetry errors do not accidentally lose business results/exceptions. A `finally` recording a metric that throws an exception can **mask the original error**. Have a clear error policy for instrumentation.

Never write `catch(Throwable)` and swallow everything: Java `Throwable` includes serious `Error`s and can break correctness. Observing and rethrowing the original error differs from replacing all errors with a fallback.

### 11.2. Outer after-throwing is not a log of every inner error

If Retry catches `TransientFailure` on attempt 1 and succeeds on attempt 2, Trace outside Retry sees a normal return. To track transient failures, record them at the attempt boundary or inside Retry; do not expect outer after-throwing to log already-handled errors.

### 11.3. Do not count the same error multiple times

One `Throwable` can traverse three nested advices; all three may log “failure”. Dashboards must distinguish:
- Failure **at each boundary**.
- Failure **of an attempt**.
- Failure **of a logical operation**.
- Failure **of transaction commit**.

You cannot simply sum them all into total failed requests.

## 12. Async: advice order does not automatically extend lifetime

A Java method can return `CompletionStage<T>` before the task finishes. Consider:

~~~text
Trace(
    Retry(
        Target.fetchAsync()
    )
)
~~~

If Trace measures until `proceed()` **returns the future**, it measures only invocation/dispatch latency; it does not automatically span future completion. Similarly, a `catch` around `proceed()` does not automatically catch a future completing exceptionally **after the method returned normally**.

### 12.1. Two independent axes

- **Nesting precedence:** Is Trace outside or inside Retry?
- **Completion semantics:** When is the logical operation considered completed?

Changing priority does not change “method returned stage” into “task completed”. Hook completion/error/cancellation on the appropriate abstraction.

### 12.2. Original stage and dependent stage

With `CompletionStage`, `whenComplete` creates a dependent stage. If an around advice attaches a callback yet returns the **original stage**, the caller still holds the original stage; callback errors may surface only on the ignored dependent stage. If the advice returns the **dependent stage**, instrumentation errors inside the callback can impact the caller's outcome.

Thus ordering among Trace, Retry, and CompletionObserver must also examine:
- Which stage is returned?
- Does a completion callback run before or after another callback?
- Does any callback alter the result/exception?
- Is context/`ThreadLocal` propagated to the right thread?
- Do cancellation/timeout propagate to the real task?

Do not assume source registration order of callbacks dictates runtime callback order across threads. Use a scheduler/serialization or explicit coordination when a happens-before relation is mandatory.

### 12.3. Callbacks and context lifecycle

A tracing aspect outside retry may want to keep a trace span open until the logical task completes. Using a caller `ThreadLocal` and closing the span in `finally` when the method returns a future can close the span prematurely. Yet leaving the caller's `ThreadLocal` open until completion can leak context into the thread pool's next request.

Pass a **minimal snapshot** with the task and open/restore scopes appropriately when callbacks run, rather than relying on advice ordering to propagate context across async boundaries.

## 13. Multiple join points and nested calls: where does order apply?

An outer operation can invoke multiple methods that have their own aspects:

~~~text
caller -> A.outer()
            |
            +-> B.inner()
            |
            +-> C.helper()
~~~

Alongside **advice order at a single join point**, there is also **the order of distinct method executions**. If `A.outer` calls `B.inner` before `C.helper`, log interleaving comes from business control flow, not only precedence.

An advice selected at execution of `outer` can span a call stack containing multiple join points. When `B.inner` runs, its advices nest inside the still-active outer advice. Do not inspect global system logs and imagine every aspect has a single global total order.

### 13.1. Self-invocation and proxy bypass

In a delegating proxy model, `target.outer` calling `this.inner()` may not pass through the proxy handler dedicated to `inner`. Even with explicit precedence `AspectX OUTER_THAN AspectY`, if the inner handler is never invoked, that order has no effect on the internal call.

Test all call paths: proxy invocation, direct target, self-call, async callback, and interface/class dispatch per tool.

### 13.2. Pointcut runtime conditions

If advice B applies only when an argument meets a condition, some invocations run A without B. The ordering map applies only to the **set of advices actually activated on a given occurrence**. If an outer aspect short-circuits, inner ones are not activated.

### 13.3. Multiple targets and threads

Two targets may run on two threads. Even when `Trace → Retry → Metric` is deterministic within each invocation, log lines from the two invocations **can interleave**. Never demand a total order across concurrent requests unless business logic truly requires synchronization.

## 14. Testing ordering as a contract

### 14.1. Test the ordering diagram, not merely “both advices ran”

A test asserting only that both `TRACE` and `METRIC` logs exist misses when Metric shifts from per-attempt to per-logical. Check **exact relative order** and **execution counts**.

Example with target failing once then succeeding:

| Configuration | Trace enter | Retry attempts | Metric begin/end | Caller result |
| --- | --- | --- | --- | --- |
| `Trace(Retry(Metric(Target)))` | 1 time. | 2 attempts. | 2 pairs. | OK. |
| `Trace(Metric(Retry(Target)))` | 1 time. | 2 attempts. | 1 pair. | OK. |

Identical output at the caller does not prove instrumentation has the right scope.

### 14.2. Minimum QA matrix

| Case | What to check |
| --- | --- |
| **Single aspect** | When only one advice remains, no dependency on unrelated layers |
| **Two aspects** | Before goes outer-to-inner, after/finally unwinds inner-to-outer |
| **Three around aspects** | Nesting matches chosen total/partial order |
| **Duplicate priority** | Fail fast or use published tie-break, never silent |
| **Cycle precedence** | Reports config error, never builds impossible ordering |
| **Target success** | Accurate result/call counts |
| **Target exception** | Catch/finally follow unwind direction, exception contract preserved |
| **Inner advice fallback** | Outer sees normal return, does not report target failure as final failure |
| **Outer short-circuit** | Inner/target do not run per skip contract |
| **Retry two attempts** | Per-attempt metric runs 2 times, per-logical metric runs 1 time |
| **Cache hit** | Mandatory authorization/policy not bypassed; request/target metrics separated properly |
| **Transaction commit failure** | Audit does not log success at an uncommitted moment |
| **Async failure** | Method return-handle differs from terminal completion; observer watches right stage |
| **Nested method calls** | Distinguish nested join points from precedence on one join point |
| **Proxy bypass** | Do not expect handler logs when caller invokes target directly |
| **Concurrency** | Ordering within each invocation holds, no assumed global log order |
| **Upgrade** | Changing config/advisor set still satisfies declared relations |

### 14.3. Unit tests for the sorting algorithm

If you have a composition builder, test at least:

1. Input stages written **out of order**; output still follows priority.
2. An outer stage has `try/finally`; `finally` runs at the end of its scope.
3. Duplicate priority raises an error with the right label.
4. Empty list returns target with unchanged semantics.
5. Inserting a new stage does not invert mandatory relations among existing stages.
6. Wrapping loop from back to front matches “smaller priority = outer”.

For relation graphs:
- Test topological sort.
- Test cycle detection.
- Test missing target node.
- Test partial order allowing multiple valid orders.
- If deterministic total order is required, test explicit tie-break.

### 14.4. Integration tests with the real engine

A correct custom comparator does not prove the real AOP engine applies that order. Run tests with the **exact engine, runtime version, weaving/proxy config, and artifacts**; record events at advice boundaries.

If the engine has its own precedence language or annotations, verify:
- Where priority is read from?
- What the default value is?
- Whether across-aspects and within-one-aspect orders differ?
- Whether matching, classloader, and instantiation affect order?
- Whether advisory warnings appear on ambiguous order?

Never use documentation or logic from one engine to claim another engine behaves the same.

## 15. Detecting unintended ordering changes

### 15.1. Snapshot of effective order

In environments with multiple plugins/config modules, generate a startup or build report:

~~~text
Join-point group: service-operation
Effective outer-to-inner chain:
  TraceTotal
  Authorization
  Retry
  AttemptMetrics
  Target
~~~

The report must derive from **actual resolved configuration**, not merely list aspect names found in source. If pointcuts are dynamic, describe representative join point groups and verify at runtime.

### 15.2. Diff when adding a new aspect

A new aspect might:
- Sit outside Retry and run only once.
- Sit inside Retry and run per attempt.
- Short-circuit before Authorization.
- Catch and translate errors before Audit.
- Close spans before completion.
- Acquire a lock before another wrapper and create a deadlock.

Therefore reviewing a new aspect requires checking **matching conditions + precedence + data/side effects**, not just the advice body.

### 15.3. Maintaining stability across builds/refactors

Warning signs to watch for:
- Adding a module alters classpath scanning.
- Renaming an aspect or package.
- Upgrading compiler/bytecode weaver versions.
- Changing how proxy/interceptor chains are assembled.
- Switching from an ordered collection to an unordered collection.
- Adding an ordering annotation without handling ties.
- Moving a method from component A to B, changing call paths.

An ordering test suite like Section 14 catches semantic shifts before production.

## 16. Common pitfalls and fixes

**“Aspect A is declared first, so advice A always runs first.”** No universal contract. Use explicit precedence and verify.

**“Smaller priority number always runs first in every tool.”** True only if your chosen engine/policy defines it that way. Read the contract.

**“A takes precedence before B means all A logs appear before all B logs.”** False for nested wrappers: `A.before` precedes `B.before`, yet `A.after` follows `B.after`.

**“If both advices run, order does not matter.”** False: cache, retry, auth, metrics, and audit can differ semantically by order.

**“Swapping Retry and Metrics only changes log counts.”** Not just that. It changes the unit of measurement and how many times the observer runs.

**“Having an outer trace means every inner exception is marked failed by outer trace.”** No: retry/fallback can handle errors and return normally.

**“Wrapper order guarantees the transaction committed when the method returns.”** Not by default; verify transaction boundaries and async/commit lifecycles.

**“Topological sort produces only one unique chain.”** Not if a partial order leaves independent pairs unconstrained.

**“Precedence cycles can be solved by picking whichever aspect initializes first.”** No; cycles are contradictory and must report config errors.

**“HashMap iteration looks stable so use it for advice order.”** Never do this because it lacks an appropriate ordering contract.

**“Using class name as tie-break is always harmless.”** Not if class names change during refactoring; use meaningful, tested tie-breaks.

**“Just change priority to intercept self-invocation.”** Doesn't work if internal calls bypass the proxy/handler.

**“Priority solves mandatory access control.”** Cannot guarantee it if bypass paths or other short-circuits exist; enforce security invariants at a trusted boundary.

**“AOP engines always allow calling `proceed` multiple times for retries.”** No. Verify capability and semantics.

**“An async call returning a stage successfully means the logical task succeeded.”** False: the future can fail later.

**“Sorting unit tests suffice; no need to test the real engine/runtime.”** Insufficient; test the configuration actually applied at join points.

## 17. Practice exercises

### Exercise 1 — Two around advices

`A(B(Target))`, both have before/after, Target returns normally. Write the order of the four log statements.

**Answer:** `A.before`, `B.before`, `B.after`, `A.after`.

### Exercise 2 — Retry and Metrics

A target fails attempt 1 and succeeds attempt 2. How many Metric runs occur in `Retry(Metric(Target))` if Retry forwards twice?

**Answer:** Two Metric runs (one per attempt). `Metric(Retry(Target))` typically has only one Metric run wrapping the logical operation.

### Exercise 3 — Cache hit branch

`Cache(Authorization(Target))`, Cache returns immediately on hit. Does inner Authorization run?

**Answer:** No on an early cache return that skips continuation. If authorization is mandatory, change the architecture/boundary so no bypass exists rather than trusting order alone.

### Exercise 4 — Multiple errors in one request

Retry handles two transient failures and then succeeds. Outer Trace logs only success. Does that mean the request had zero attempt failures?

**Answer:** No. Outer Trace logs the final outcome; attempt-boundary metrics/logs are needed to see inner failures.

### Exercise 5 — Cycle

Requirements state A outside B, B outside C, C outside A. Can a linear chain satisfy all three?

**Answer:** No. Fix the constraints and fail fast.

### Exercise 6 — Source order

Aspect X is at the top of the file; Y is below it. At runtime `Y.before` runs before `X.before`. Is this definitely an engine bug?

**Answer:** Cannot conclude that. Source declaration order is not necessarily a precedence contract. Check config and engine docs.

### Exercise 7 — Transactions and auditing

An Audit advice sits outside Transaction, yet target returns an incomplete future while commit happens later. When Audit sees normal method return, can it conclude commit succeeded?

**Answer:** No. Identify the real commit/completion event; method-invocation ordering does not automatically span async lifecycles.

### Exercise 8 — Concurrent invocations

Two threads run the same `Trace(Retry(Target))` chain, logs interleave. Does request B's TRACE line appearing between two attempts of A prove precedence is broken?

**Answer:** No. Ordering is guaranteed **within each invocation**, not globally ordering every request across the system.

### Exercise 9 — Duplicate priority

Two interceptors share priority 20 and have a mandatory business order. What should be done?

**Answer:** Define an explicit secondary precedence or report a configuration error; never rely on accidental scan/discovery order.

### Exercise 10 — Refactoring to direct target calls

An ordering test passed when calling via proxy, yet a new code path calls target directly. Can fixing priority resolve it?

**Answer:** No. Fix coverage/wiring or use a mechanism with suitable hooks, then test the new call path.

### Exercise 11 — Which metric is which?

`RequestMetric(Cache(TargetMetric(Target)))`. On a cache hit, how many RequestMetric and TargetMetric runs occur if each wrapper forwards once?

**Answer:** RequestMetric once; TargetMetric zero times if Cache returns without calling continuation.

### Exercise 12 — Measurement callback error

An advice returns `stage.whenComplete(callback)`, and the callback sometimes throws. Does merely swapping priority between the callback and Trace solve transparency?

**Answer:** No. Examine which stage is returned, how callback errors are handled, and the completion contract; ordering does not replace error handling.

## 18. Advice ordering design checklist for reviews

1. **Boundary:** Which join points does the advice apply to, via proxy or weaving, and are bypasses possible?
2. **Concern:** Does the advice only observe, or can it skip, retry, or mutate results/exceptions?
3. **Measurement scope:** Logical operation, target invocation, or attempt?
4. **Outer/inner:** Are outer and inner layers represented accurately?
5. **Before/after:** Is unwinding order understood across return, throw, and finally?
6. **Short-circuit:** Which advices can skip `proceed`; which critical policies might be bypassed?
7. **Retry:** Who runs multiple times; are target idempotency and total timeout clear?
8. **Cache:** How do hits/misses affect Authorization, metrics, and target execution?
9. **Transaction:** Where do commit/rollback occur, and do they belong to an async lifecycle?
10. **Audit:** Does “Success” mean method return, commit, or task completion?
11. **Exceptions:** Can inner advices catch/transform/swallow errors?
12. **Priorities:** Is numeric comparison direction clear, and are there collisions/cycles?
13. **Partial order:** Which pairs genuinely need precedence, and which are independent?
14. **Tie handling:** Is there fail-fast or a deterministic explicit tie-break?
15. **Construction:** Does the builder accidentally invert wrapper order?
16. **Runtime:** Does the real engine enforce declared ordering, including after advices and call paths?
17. **Async:** Which observer sees terminal completion and original/dependent stages?
18. **Concurrency:** Is ordering required within one call or across requests? Is state thread-safe?
19. **Versioning:** Could adding modules/refactoring/upgrading alter the effective chain?
20. **Evidence:** Are there positive/negative tests with artifacts and an effective-order report?
21. **Security:** Do critical invariants live at a trusted boundary rather than solely proxy priority?
22. **Operations:** Do metric/trace names accurately reflect attempt vs logical success/failure?

## Conclusion

When multiple aspects select the same join point, **ordering is part of system semantics**, not a decorative detail. An outer advice executes its “before” part prior to inner advice and its “after/finally” part after inner advice; short-circuiting can skip inner layers; retry can execute inner layers multiple times; error handling in an inner layer can alter the outcome seen by outer layers.

Reliable design starts with **verifiable business and observation rules**: who must wrap whom, who runs per attempt, who runs per logical operation, which policies may never be skipped, and what constitutes true completion. Only then declare precedence using **explicit lists, priorities, or constraint graphs**, with clear tie/cycle policies. Verify with tests at both the composition layer and the real AOP engine/runtime; never rely on class names, source order, reflection, classloaders, or a single accidental test run. Above all, correct ordering does not replace proving **interception coverage, idempotency, transaction consistency, and async completion semantics**.
