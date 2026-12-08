# Determining Where to Apply Advice and Where Interception Is Strictly Forbidden in AOP Architecture

## 1. Why is this a critical architectural decision?

In Aspect-Oriented Programming (**AOP**), an **aspect** centralizes a concern that cuts across multiple components, such as timing, logging, tracing, permission checking, or managing an execution policy. A **pointcut** selects the **join points** to which **advice** is applied. Therefore, AOP design is not merely writing logic inside advice; the more critical part is defining **the exact set of points permitted for interception** and **the set of points that must be excluded**.

Intervening too narrowly allows some call paths to skip the policy. Intervening too broadly can slow down the program, leak data, create recursive loops in logging, alter exceptions, or accidentally re-execute side effects. More severely, a sweeping rule like "apply to every method" can wrap the very tools that the advice itself needs to call in order to function.

Architectural questions to answer before writing a pointcut:

1. **What does the policy aim to protect or observe?** A business operation, a request, a transaction, a retry attempt, a resource, or a callback?
2. **Which join point accurately represents that boundary?** Method call, method execution, constructor, or another point depending on the AOP model?
3. **Can it alter outcomes?** Does the advice only observe, can it deny, can it re-invoke the target behavior, or can it modify the output?
4. **Which targets must be strictly excluded from the pointcut under consideration?** Loggers/exporters, the aspect's own measurement tools, certain infrastructure methods, sensitive code, or methods whose contracts do not permit such interception.
5. **How do we prove that the right points are covered and forbidden points are not intercepted?** Tests and observation of the actual runtime execution mechanism are mandatory.

**Principle:** there is no list of points "universally forbidden for all AOP" independent of the advice type. A point well suited for tracing may be unsuitable for retry; a business operation appropriate for permission checks may still forbid advice from modifying its return value. Consequently, *forbidden zones must be defined per policy*. Critical security and correctness invariants must be protected at trustworthy boundaries regardless of whether AOP is active.

## 2. Distinguishing where to apply, where not to apply, and unverified areas

When evaluating a join point, classify it into three design states:

| State | Meaning | Action |
| --- | --- | --- |
| **ALLOW / Apply** | Clear reason for advice to run; behavior changes stay within contract | Include in pointcut intentionally, backed by tests |
| **DENY / Exclude** | Advice under consideration could cause recursion, wrong semantics, security risk, or unsafe effects | Explicitly exclude and test that it is not intercepted |
| **REVIEW / Inconclusive** | Missing info on join point kind, side effects, transactions, async, or weaving capability | Do not expand pointcut until evidence is established |

Examples:

- **Timing advice**: suitable for business entry points with meaningful duration; may need to exclude the metric recorder itself to prevent recursion and noisy measurements.
- **Retry advice**: applies only when retryable errors are defined and effects are designed to repeat safely; must exclude non-idempotent operations lacking deduplication.
- **Authorization advice**: suitable at boundaries requiring permission checks; however, must not serve as the sole barrier if call paths can bypass interception.
- **Transaction advice**: suitable around a transactional unit of work; does not automatically cover non-transactional external resources, and must not unintentionally hold transactions open across backoff waits.
- **Result-recording advice**: must sit at the exact outcome boundary; do not record "committed" before the transaction commits or "async success" when a method merely returns a future.

ALLOW/DENY/REVIEW decisions should document **the rationale and the advice kind**, avoiding a vague system-wide "no AOP" label.

## 3. Start from the concern and unit of measurement, not package names

An unsafe approach is selecting an entire package and applying the same advice to every method. This easily creates unintended interception scopes as classes are added or refactored.

Define the concern first:

- **Request observation:** boundary from intake to response; note that one request may traverse many helper functions and callbacks.
- **Business observation:** boundary of a logical operation such as placing an order or approving a document; a method may only initiate a task and thus not represent completion.
- **Data access counting:** select well-defined operations; avoid emitting an event for every tiny getter.
- **Access control:** select sensitive entry points and effect-execution boundaries; ensure decisions rely on trusted principal, action, and resource.
- **Retry policy:** select either an entire safely repeatable operation or a step with clear retry semantics, not merely because a method can throw an exception.
- **Transactions:** select the unit of data updates requiring atomic commit/rollback, with clear propagation rules.

A business unit generally provides a better observation boundary than tiny methods like `getX()`, `setY()`, `hashCode()`, or `toString()`. Still, if instrumenting a group of small functions is required for specialized profiling, that can be a deliberate decision with controlled performance overhead.

## 4. Analyzing the interception points actually available

AOP models are not uniform. Do not build architectural rules on the assumption that every Java call can be intercepted.

### 4.1. Proxy-based interception

A proxy receives a call and may run advice before forwarding to the target:

~~~text
caller ---> proxy [advice] ---> target.method()
caller -----------------------> target.method()  (direct path)
~~~

If another object holds a reference to the **raw target**, it can invoke it directly without going through the proxy. Certain forms of **self-invocation** on the target itself also do not route back through the proxy. Interface proxies, subclass proxies, or adapters have different limits on which methods they can intercept.

### 4.2. Weaving at execution or call sites

A weaving mechanism can inject advice into bytecode at selected join points. For example, weaving at **method execution** can cover executing a selected method even when entry does not go through a proxy. However, that depends on which code is woven, which classloader loads the class, when weaving occurs, and what join point kinds the tool supports.

`final`/`private`/`static` methods, constructors, method handles, native code, and dynamically loaded code must be evaluated according to the **specific mechanism**. One cannot claim all such points are always skipped or always supported across every AOP tool.

### 4.3. Configuration and ordering are also part of scope

A syntactically valid pointcut does not guarantee runtime interception:

- It may fail to match the expected signature, visibility, type, or call site.
- The aspect might not be registered in the running build/deployment.
- Classes might be unwoven, or objects instantiated via another path.
- Outer advice might return a result without calling `proceed()`, preventing inner advice from running.
- The program might have an alternate entry path reaching the same side effect.

**Runtime call paths must be verified**, not just aspect declarations on paper.

## 5. Places typically suitable for applying AOP

### 5.1. Business-meaningful entry points

Methods at the boundary of a use case, such as `placeOrder()`, `approveDocument()`, or `calculateQuote()`, are often suitable for tracing, correlation IDs, permission checks, duration measurement, and outcome recording.

The advantage is a clear unit of observation: a single operation execution, its outcome, and related effects. If a use case spans multiple asynchronous steps, distinguish when the method returns a handle from when the task actually finishes.

### 5.2. Resource access boundaries

Aspects can collect access metrics or enforce consistent policies on calls to data stores, remote services, files, or queues. However, you must know whether the measured event is an **attempt**, a **transaction**, an **outbound request**, or a **confirmed result**.

For example, logging "database updated" when a SQL-calling method returns can be wrong if the transaction has not committed yet. If you need to assert committed data, observe the actual commit milestone.

### 5.3. Centralized control points with deterministic paths

AOP is useful when a group of behaviors must share policies such as context validation, structured logging, error normalization, or technical precondition checks. The condition is that the join point set is tightly governed and has no critical bypass paths.

For security policies, interception points can reduce duplication, but **the source of truth and permission enforcement** must exist at boundaries appropriate to the resource, rather than relying solely on luck that calls always pass through a proxy.

### 5.4. Operations with explicit retry/idempotency contracts

Retry advice fits side-effect-free read operations, or write operations designed to be idempotent with stable keys and outcome reconciliation. If retry wraps transactions, each attempt usually needs a fresh transaction boundary per the resource manager's policy.

You must specify which errors are retryable, attempt counts, backoff, deadlines, cancellation, uncertain commit states, and any effects outside the transaction.

## 6. Areas that must be excluded from specific advice types

The table below is a **policy-specific matrix**; "exclude" does not mean forbidding all forms of observation under all circumstances.

| Area / Activity | Risky Advice | Why Exclude or Inspect Very Carefully? | Alternative or Permitted Condition |
| --- | --- | --- | --- |
| The aspect's own logger, exporter, metric registry, or telemetry publisher | Overly broad log/tracing/metrics | Advice calls logger; logger matches pointcut; causes recursion, stack overflow, or event amplification | Exclude observability infrastructure, use reentrancy guards, and test |
| Functions used by advice to fetch permissions or query policy | Same-path authorization advice | Guard needs policy evaluator; evaluator gets blocked by same guard, risking recursion or deadlock | Separate trusted policy engine from pointcut or define explicit chain |
| Proxy builders, weaving, classloaders, core bootstrap | General-purpose advice | Infrastructure must work for advice to exist; uncontrolled instrumentation can break initialization | Clearly bound helper classes, check dependency cycles and initialization |
| `equals`/`hashCode`/`toString` or tiny getters | High-frequency retry, transaction, logging | Can be called millions of times by collections/logging; adds overhead, recursion, and alters contracts | Instrument deliberately only for specific profiling/diagnostic needs |
| Functions sending money, payments, emails, or emitting events without dedup | Retry | Each `proceed()` can repeat non-rollbackable effects | Retry only after idempotency/deduplication and failure semantics are established |
| Methods returning future/publisher when advice only catches sync return | Transaction, timeout, final recorder | Returning handle does not mean logical completion; commit/success recording may happen too early | Use completion tracking and matching resource lifecycle |
| Cleanup, rollback, resource close functions | Retry or throwing observers | Repeating cleanup may be unsafe; new errors can mask original error | Dedicated cleanup mechanism, explicit exception policy |
| Code updating core business invariants | Advice transforming results or skipping | May skip validation/authorization and core invariants | Place mandatory invariants at trusted domain/resource boundaries |
| APIs carrying sensitive data | Automatic input/output logging | May leak tokens, PII, or confidential payloads | Log allowlisted fields only; redact per contract |
| Background code running before context setup is ready | `ThreadLocal`-dependent context/authorization | Missing principal or stale context | Initialize scope properly, specify explicit service principal |
| Shared thread pools, schedulers, callbacks/workers | Advice holding mutable/thread-bound state | Can leak context across requests or release resources at wrong time | Immutable snapshot, bind/restore per task, instrument at execution point |
| Native/external code outside join point set | Policy relying solely on interception | Policy may never execute | Place guards at trusted APIs/resources or entry-controlling adapters |

An **architecturally mandatory** rule is: *never make sensitive behavior depend solely on an interceptor that execution paths can bypass*. This differs from banning all advice on that behavior outright.

## 7. Preventing instrumentation recursion and dependency cycles

A classic bug:

~~~text
around anyMethod():
    log("enter")
    proceed()
    log("exit")
~~~

If `log()` itself matches the "anyMethod" pointcut, the chain can become:

~~~text
advice for business()
  -> log()
      -> advice for log()
          -> log()
              -> advice for log()
                  ...
~~~

Consequences include `StackOverflowError`, application hangs, log storms, or massive resource consumption. The same applies if a metric collector, exporter, tracer, cache, or authorization evaluator falls inside the instrumented point set.

### 7.1. Prefer explicit exclusions

Design pointcuts with an ALLOW condition for target behaviors paired with a DENY condition for infrastructure:

~~~text
selectedJoinPoints =
    businessOperationExecution
    AND NOT telemetryImplementation
    AND NOT policyEvaluatorInternals
    AND NOT instrumentationBootstrap
~~~

This is a **conceptual expression**, not concrete syntax. Block names must be mapped to the pointcut syntax of the chosen AOP model.

### 7.2. Reentrancy guards are only a fallback layer

A scope-based flag can prevent advice from processing repeatedly on the same thread or call chain it spawned. However, the guard must use `finally` to restore state. A `ThreadLocal`-based guard does not automatically protect callbacks on other threads; some systems need dedicated context propagation.

A reentrancy guard can also accidentally suppress valid events in nested business calls. Therefore, distinguish **unintended instrumentation recursion** from **valid nested business calls**. Prefer getting the pointcut design right, then use a guard as an additional defense.

### 7.3. Isolate the observation data stream

If every metric write flows back through the same instrumented pipeline, the system can self-amplify. Design a dedicated telemetry path with bounded scope, load shedding, and an observer error-handling policy. Observability data must not depend on observability data in an unbounded loop.

## 8. Preserving contracts of methods that must not be altered

Some methods have very strict contracts regarding purity, determinism, or absence of side effects. Examples:

- `equals()` must represent a proper equivalence relation consistent with `hashCode()`.
- `hashCode()` should remain stable while hash-relevant state does not change.
- `toString()` may be called by logging tools; this call must not trigger dangerous business effects.
- Getters or pure arithmetic operations may be used in algorithms with tight latency and failure assumptions.

Advice that safely measures duration may be acceptable during profiling, whereas advice that **retries**, **caches with data mutation**, **writes mandatory effects**, **substitutes return values**, or **throws new exceptions** can break the method contract.

This does not mean these methods can never be instrumented: a profiler may need them. However, the interception policy must be proven not to violate their semantic, performance, and resource invariants.

### 8.1. Do not use AOP to invisibly "patch" core invariants

For example, a money transfer operation must ensure sufficient balance, valid accounts, and limit compliance. If checks live only inside advice, a call path bypassing proxies/weaving can skip all of them.

Business invariants belong at the boundary where effects occur or in the appropriate transaction/resource layer. AOP can add telemetry, tracing, and reuse certain checks, but must never become a single point of failure for core correctness.

## 9. Advice kind determines the permitted level of intervention

### 9.1. Before advice

Before advice typically executes **before** the target behavior: checking technical parameters, recording start events, or denying access when policy permits. The risk is that side effects of before advice may occur even if the target fails or is rejected by an inner layer.

### 9.2. After returning advice

Observes normal return of an execution; does not automatically mean business work committed or a future completed. If you need to measure "operation success", identify the actual completion milestone.

### 9.3. After throwing advice

Observes exceptions thrown synchronously from the join point per model semantics. Does not automatically observe errors delivered later via `CompletionStage`, callbacks, or terminal signals.

### 9.4. After/finally advice

Suitable for cleaning up short-lived scopes if it wraps the proper lifecycle. However, the "finally of a future-creating call" can run while background work continues. Do not close resources still used by a worker merely because the future-creating method returned.

### 9.5. Around advice

Has the greatest power: it can skip `proceed()`, call it once, call it multiple times, replace exceptions, alter return values, or shift execution timing. This requires the strictest control.

For operations that must not be retried or skipped, the around advice contract must be explicitly specified as:

~~~text
- proceed() called exactly once
- return value identity/structure unchanged
- target exceptions not swallowed
- observer failures do not alter business outcome
- resource lifecycle not extended or closed prematurely
~~~

If an intentional policy permits otherwise—such as caching, fallback, or retry—the governing conditions must be proven and documented in the design.

## 10. Interaction among multiple aspects: interception boundaries shift with order

Advice layers can nest:

~~~text
Outer(Middle(Inner(operation)))
~~~

The outer layer enters first and exits last. If an outer advice **does not call `proceed()`**, all inner advice layers may be skipped. Thus, a correct pointcut table can still be insufficient if application order is wrong.

### 10.1. Authorization and cache

~~~text
Cache(Authorization(readPrivateData))
~~~

On a cache hit, `Cache` may return data without executing `Authorization` inside. For private data, this area requires strict review. Ensure guards cover both cache hits and misses, cache keys bind proper context, and every resource is protected at a trusted boundary.

### 10.2. Retry and transaction

~~~text
Retry(Transaction(operation))
~~~

If `Transaction` actually starts a new transaction on each `proceed()`, each attempt gets its own commit/rollback scope.

~~~text
Transaction(Retry(operation))
~~~

All attempts may share the same transaction; after the first failure, the transaction may become rollback-only or aborted. In particular, never let long backoff waits unintentionally hold locks inside a transaction.

A proper retry pointcut **must not blindly match every data-writing method**. It must be paired with idempotency and commit-state semantics.

### 10.3. Recorder and telemetry failures

~~~text
Retry(RecordAttempt(Transaction(operation)))
~~~

If `RecordAttempt` throws after the transaction has committed, `Retry` could inadvertently re-run the business operation simply because the recorder failed. For best-effort logs/metrics, isolate observer errors. If the recorder is mandatory, define a separate failure policy and transactional consistency model.

### 10.4. Fallback and authorization

~~~text
Fallback(Authorization(operation))
~~~

If `Fallback` catches authorization denials and executes an alternate path with side effects, it can neutralize the security policy. Fallback must classify exceptions and must not apply blindly to authorization errors.

## 11. Java 17+ example: selective interception and telemetry exclusion

This example uses a Java Dynamic Proxy to **simulate an intentionally applied interceptor**. Only methods annotated with `@Observed` on the interface are observed by the advice. Both `health()` and `emitMetric()` are outside the pointcut; in particular, `emitMetric()` must be excluded from metric-recording advice to prevent instrumentation from recursively calling itself.

This demonstrates **interception scope**, not advice to turn annotations into automatic security rules or a general bytecode weaving example.

Create file **SelectiveAspectDemo.java**:

~~~java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;

public final class SelectiveAspectDemo {
    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.METHOD)
    @interface Observed {}

    interface Operations {
        @Observed
        String execute(String input);

        String health();

        void emitMetric(String event);
    }

    static final class RealOperations implements Operations {
        @Override
        public String execute(String input) {
            System.out.println("business execute " + input);
            return "done-" + input;
        }

        @Override
        public String health() {
            System.out.println("business health");
            return "UP";
        }

        @Override
        public void emitMetric(String event) {
            System.out.println("metric " + event);
        }
    }

    static Object invokeTarget(
            Object target, Method method, Object[] arguments) throws Throwable {
        try {
            return method.invoke(target, arguments);
        } catch (InvocationTargetException error) {
            throw error.getCause();
        }
    }

    public static void main(String[] args) {
        RealOperations target = new RealOperations();

        Operations proxy = (Operations) Proxy.newProxyInstance(
                Operations.class.getClassLoader(),
                new Class<?>[]{Operations.class},
                (instance, method, arguments) -> {
                    if (!method.isAnnotationPresent(Observed.class)) {
                        return invokeTarget(target, method, arguments);
                    }

                    System.out.println("advice before execute");
                    try {
                        Object result = invokeTarget(
                                target, method, arguments);
                        System.out.println("advice after execute");

                        // emitMetric is NOT in the observed method set.
                        // Calling target directly avoids the proxy loop in this demo.
                        try {
                            target.emitMetric("execute.success");
                        } catch (RuntimeException ignored) {
                            // Best-effort telemetry in demo.
                        }
                        return result;
                    } catch (Throwable error) {
                        System.out.println("advice observed failure");
                        throw error;
                    }
                });

        System.out.println("caller=" + proxy.execute("A"));
        System.out.println("health=" + proxy.health());
        proxy.emitMetric("manual");
    }
}
~~~

Compile and run with JDK 17 or later:

~~~bash
javac SelectiveAspectDemo.java
java SelectiveAspectDemo
~~~

Exact stdout:

~~~text
advice before execute
business execute A
advice after execute
metric execute.success
caller=done-A
business health
health=UP
metric manual
~~~

Analysis:

1. `execute()` carries `@Observed` on the interface; the `InvocationHandler` runs advice and forwards the call to the target.
2. `health()` does not match, so no "advice before/after" lines appear for the `health` call.
3. `emitMetric()` also does not match. The line `metric manual` prints without triggering advice.
4. The advice can emit metrics without infinitely recursing through its own pointcut.
5. The demo preserves the return value `"done-A"` and only observes—no retry, no caching, no result mutation.

**Limitation:** the Java Dynamic Proxy in this example is interface-based interception; direct calls to the raw target bypass the proxy. In production, raw targets should not be freely exposed on sensitive business paths. Calling `target.emitMetric()` directly illustrates isolating the telemetry zone, not a pattern for bypassing access control.

The example also intentionally prints simple logs/metrics. A real telemetry system requires data limits, log failure handling, concurrency handling, context, and asynchronous observation design.

## 12. Defining forbidden zones via pointcut policies

A pointcut should combine **positive conditions** identifying work to cover and **negative conditions** for parts known to require exclusion.

Tool-independent pseudocode pattern:

~~~text
observedBusinessOperation(joinPoint) =
    matchesApprovedBusinessBoundary(joinPoint)
    AND NOT matchesTelemetryInternals(joinPoint)
    AND NOT matchesAdviceInfrastructure(joinPoint)
    AND NOT matchesBootstrapOrLifecycleInternals(joinPoint)
    AND NOT isExplicitlyExcluded(joinPoint)
~~~

Depending on the advice kind, additional conditions apply:

~~~text
retryableOperation(joinPoint) =
    explicitlyRetryApproved(joinPoint)
    AND hasDefinedRetryableFailurePolicy(joinPoint)
    AND hasSafeRepeatedEffectContract(joinPoint)
    AND NOT isCleanupOrCompensation(joinPoint)
~~~

~~~text
authorizationBoundary(joinPoint) =
    handlesProtectedActionAndResource(joinPoint)
    AND canResolveTrustedPrincipal(joinPoint)
    AND canDenyBeforeSensitiveEffect(joinPoint)
~~~

These expressions express **policy intent**, not a substitute for verifying pointcut semantics in the tool being used. In particular, "has safe effect contract" is not something any AOP engine can automatically detect; it must be proven through design and testing.

### 12.1. Allowlist and denylist

An **Allowlist** lists approved boundaries: operation names, unambiguous annotations, stable packages/modules, or audited signature sets.

A **Denylist** excludes dangerous regions: instrumenters, exporters, lifecycle methods, and operation kinds that the corresponding advice must not touch.

Both layers should complement each other: the allowlist narrows scope by intent; the denylist guards against regions known to be unsafe. Relying solely on a denylist over an "all methods" pointcut easily misses unknown new components; relying solely on an allowlist without verifying proxies/weaving can miss paths that need protection.

### 12.2. Authority to modify the application list

For aspects capable of altering behavior (authorization, retry, transaction, fallback), adding a method to an allowlist is not a cosmetic change. Review must cover:

- Side effects and sensitivity level.
- Transaction and async scope.
- Error types and return values.
- Risks of repetition, skipping, or mismanaging lifecycle.
- Tests proving the pointcut matches the right method and excludes forbidden zones.

Architecture documentation should identify the **policy owner** and how such changes are evaluated.

## 13. Security: where you must not rely on advice alone

For sensitive access boundaries, "strictly forbidden to intervene" has two distinct meanings:

1. **Do not inject dangerous advice**, such as non-idempotent retries or logging confidential payloads.
2. **Do not make a sensitive operation depend solely on advice for permission enforcement** when call paths can bypass the interceptor.

A trustworthy permission check requires verified **principal**, **action**, **resource**, and **context**. If a worker, job, callback, or another caller can invoke the target directly, checking only at an outer proxy is insufficient.

Points to examine:

- Self-invocation bypassing proxies in certain models.
- Callers holding raw targets or instantiating objects without interceptors.
- Pointcuts matching only interfaces when real call paths invoke non-interface methods.
- Non-overridable methods under subclass-proxy mechanisms.
- Code left unwoven or uninstrumented at runtime.
- Caches or fallbacks returning results before an inner guard has a chance to run.
- Background workers running without identity context or using stale principals.

You cannot declare a system secure merely because "the annotation is there." Check permissions at boundaries capable of preventing **actual side effects**, add resource-level controls where appropriate, and test all entry paths.

### Sensitive data and logging

Advice logging arguments or all return values can capture passwords, secrets, tokens, health data, payment details, or personal data. Hence a data policy separate from the pointcut is needed:

- Log only allowlisted fields.
- Strip or mask sensitive data per contract.
- Limit payload size, retention, and sharing scope.
- Check whether formatting/`toString()` can leak data or trigger side effects.
- Do not log full payloads by default simply because the aspect has access to them.

## 14. Context, threads, and asynchrony determine where advice ends

When a method returns a `Future` or `CompletionStage`, around advice typically finishes the **method invocation** when receiving the handle. The logical task may finish later on another thread.

~~~text
t0 advice before
t1 method creates future
t2 method returns future
t3 advice after return
...
t4 future complete/fail/cancel
~~~

If the goal is measuring **invocation** duration, `t0–t3` may be accurate. If the goal is measuring **end-to-end operation** duration, recording success at `t3` is premature.

Common risks:

- Closing the transaction in `finally` at `t3` while a worker is still using that resource.
- Clearing `ThreadLocal` holding correlation/principal before the task captures context.
- Failing to restore `ThreadLocal` on the worker after a callback, causing subsequent tasks to use stale context.
- A timeout only stops waiting while the task keeps running and producing effects.
- A `Publisher` may have multiple subscriptions; each subscription has a different boundary, with no single completion for all consumers.

**Application decision:** instrument at the appropriate execution boundary (e.g., where the worker actually runs) or observe completion via the API's async contract. Do not arbitrarily extend thread-bound resources across callbacks merely to make one advice "cover" the whole operation.

## 15. Side effects, retries, and transactions: zones forbidden from blind repetition

If retry advice has authority to invoke `proceed()` multiple times, every side effect inside its scope must be audited:

| Side Effect | If `proceed()` Runs Multiple Times | Required Safe Boundary |
| --- | --- | --- |
| Pure data read | Mostly extra load, may read different version | Deadline, retry budget, suitable consistency |
| Database record write | May create duplicate rows, increment counters multiple times | Transaction and idempotency/unique key |
| Money transfer | May charge/transfer multiple times | Durable idempotency key, reconciliation |
| Send email | May send multiple copies | Outbox, event ID, deduplication |
| Publish message | May publish duplicates or out of order | Outbox/consumer idempotency, sequencing |
| Create audit event | May double-count or lose records | Clear audit level, durability, dedup key |
| Cleanup/compensation | May undo twice or corrupt state | Dedicated idempotent contract, specific failure policy |

A database transaction does not automatically roll back emails, external payments, or messages that have left the process. If commit returns an ambiguous error, retrying without idempotency can cause duplicate effects even when the prior attempt committed.

Do not place methods with dangerous effects into a retry pointcut just because they share an annotation or package. Expand scope only when the operation has an explicit deduplication contract tested under crash, timeout, and unknown-commit scenarios.

## 16. Performance and reliability: avoid intercepting every tiny call

A method may be called millions of times—for example `equals()`, `hashCode()`, tiny getters, serializers, or tight computation loops. Running advice before/after every invocation can cause:

- Overhead exceeding the actual work.
- Increased object/context allocation and garbage collection pressure.
- Contention on shared locks or centralized counters.
- Excessive log/trace cardinality and expensive storage.
- Skewed measurements because instrumentation dominates execution time.
- Reentrancy when formatters or loggers call instrumented methods themselves.

If deep profiling is required, set **targets, sampling, and performance budgets**, include switches to disable/reduce instrumentation, and measure overhead. This differs from applying the same broad pointcut on normal production paths.

Some advice must strictly never block on latency-sensitive paths by contract. If logging goes through a slow exporter, explicitly choose an overflow policy: drop, backpressure, or fail the operation. For best-effort telemetry, exporter failures must not become business failures.

## 17. Resource lifecycles: avoiding ill-timed interception

In systems managing connections, locks, file handles, transactions, or context scopes, advice may span a boundary shorter or longer than the resource's actual lifecycle.

Example:

~~~text
around method:
    open resource
    future = proceed()
    close resource
    return future
~~~

If the future keeps using the resource, closing happens too early. Conversely, if advice holds the resource indefinitely until an event whose delivery is unguaranteed completes, resources can leak.

Determine:

1. Who owns the resource?
2. Which threads/callbacks use the resource?
3. What signal proves all usage has finished?
4. Are there synchronous throws, async exceptions, timeouts, cancellations, or shutdown paths?
5. Could cleanup failures mask the prior business error?
6. Might a transaction already be rollback-only or terminated before the advice assumes?

Points like `close()`, `rollback()`, `unlock()`, and `cleanup()` do not necessarily ban all instrumentation, but they must be **excluded from retries or execution-altering advice** unless a contract permits repeated calls without breaking safety.

## 18. Testing both allowed sites and forbidden zones

A test that merely checks a business method returns the right value is insufficient. You must verify **whether advice runs where selected and does not run where excluded**.

### 18.1. Positive coverage testing

- For allowlisted operations, verify advice executes the exact expected number of times.
- If authorization exists, verify permissions are checked before side effects.
- If transactions exist, verify begin/commit/rollback occur in actual expected order.
- If final recorders exist, verify outcomes reflect commits or async completions per contract.
- If retries exist, verify attempt counts and corresponding transaction creations.

### 18.2. Exclusion zone testing

- Call the logger, exporter, or `emitMetric()` directly and verify they do not trigger the advice that uses them.
- Call `health()`, infrastructure utilities, and explicitly excluded methods; verify no extra advice runs.
- Test `equals()`/`hashCode()`/`toString()` if they sit in the forbidden zone of the relevant pointcut.
- With proxies, test self-invocation, raw targets, and alternate instantiation paths.
- With weaving, verify classes/methods are actually woven in the deployed build.
- On cache hits or fallbacks, verify mandatory guards/recorders are not skipped.

### 18.3. Failure and side-effect testing

Use fault injection at these points:

- Target fails before side effects.
- Failure after external side effects have occurred.
- Commit fails or yields unknown outcome.
- Logger/metric exporter throws an exception.
- Retry after timeout or cancellation while worker keeps running.
- Concurrent requests, multiple callbacks, or tasks reusing threads.

A policy is only accepted when tests verify **results, errors, effect counts, event order, and resource preservation**, not merely asserting an exception was thrown.

### 18.4. Test matrix

| Path Group | Expected ALLOW | Expected DENY | Signal to Observe |
| --- | --- | --- | --- |
| Business entry point | Operation tracing/metrics | Unrelated advice | Start/end events in proper scope |
| Telemetry exporter | Normal execution | Advice calling exporter | No recursion, single write |
| Authorization boundary | Guard executes | Guard bypass | Principal/action/resource and no unauthorized effect |
| Sensitive mutation | Appropriate transaction | Retry lacking idempotency | Commit/rollback and side-effect count |
| Async worker | Context/guard at execution time | Assuming submit method alone suffices | Completion outcome and restored context |
| Cleanup/lifecycle | Standard cleanup | Unapproved retry/mutation | Resource released once per contract |

## 19. Architectural decision process

This can be carried out in nine steps:

**Step 1 — Inventory concerns.** Separate observability, security, transactions, retries, caching, fallback, and lifecycle. Do not bundle everything into a "general aspect".

**Step 2 — Define behavioral contracts.** Does the method have side effects? Can it be repeated or skipped? Does its return value represent the final outcome?

**Step 3 — Choose logical boundaries.** Pick meaningful operation/service boundaries instead of every method in a package. For async flows, also identify completion boundaries.

**Step 4 — Identify the AOP mechanism and real join points.** Proxy or weaving, method call or execution, method modifier/classloader constraints, and internal call paths.

**Step 5 — Build a per-policy ALLOW/DENY/REVIEW table.** Record methods and rationales. Specifically exclude the advice's own infrastructure and operations unsuitable for retry/transaction.

**Step 6 — Diagram advice ordering.** E.g., `RecordFinal(Retry(Transaction(operation)))`. Identify which layers may skip `proceed()`, invoke multiple times, or translate errors.

**Step 7 — Define ownership and trust boundaries.** How long do resources live? Is the principal trusted? Do permission checks have an unbypassable enforcement point?

**Step 8 — Test both applied points and excluded points.** Cover self-calls, raw targets, workers, callbacks, retries, timeouts, commit failures, and telemetry failures.

**Step 9 — Monitor and review as the system evolves.** Every new method, interface change, build/weaving scope change, or new entry path can shift the join point set. Update policies and tests alongside changes.

## 20. Common mistakes

**Mistake 1: pointcuts matching entire packages and all methods.** When telemetry or utility classes are added, they get intercepted too. Fix with behavior-based allowlists, infrastructure exclusions, and coverage tests.

**Mistake 2: checking permissions only in a proxy.** A path reaching the raw target or an internal call can bypass it. Move authorization decisions to trustworthy effect-execution boundaries, then use AOP to support consistency.

**Mistake 3: retrying every data-writing call.** Repeating effects outside transactions can cause duplicate payments or emails. Retry only where idempotency/reconciliation is guaranteed.

**Mistake 4: instrumenting the aspect's own logger.** Creates recursive loops and uncontrolled load. Exclude telemetry internals and add reentrancy guards when needed.

**Mistake 5: treating method return as task success.** A `Future` can complete exceptionally after the method returns. Track completion properly if policy requires logical outcomes.

**Mistake 6: treating all errors as retryable.** Authorization denials, validation failures, business rejections, or exporter errors should not be blindly retried.

**Mistake 7: closing resources in `finally` while a worker still uses them.** Wrong ownership/lifecycle. Place cleanup at the true final usage boundary.

**Mistake 8: treating annotation presence as proof of interception.** Declaring an aspect does not prove the pointcut matches and intercepts every path needing protection at runtime. Test against real mechanisms/artifacts.

**Mistake 9: logging all arguments and results.** Can expose confidential data, incur high cost, or trigger dangerous `toString()` calls. Log only allowlisted metadata.

**Mistake 10: testing only where advice must run.** Failing to test where advice **must not** run misses recursion, overhead, and unintended side effects.

## 21. Self-check scenarios

**Scenario A.** A timing aspect matches all methods, including `MetricsExporter.publish()` itself. The advice calls `publish()` to record metrics. What is the risk?

**Answer:** `publish()` can re-trigger the timing aspect and call `publish()` again, causing recursion. Exclude the exporter from the pointcut and test against unwanted reentrancy.

**Scenario B.** Retry advice is attached to `chargeCard()`. On the first attempt, the payment gateway records the charge, but the caller times out. Is it safe to retry solely because of an internal database transaction?

**Answer:** No. An internal database transaction cannot roll back effects at an external payment provider. Idempotency keys, status checks, and reconciliation per contract are needed.

**Scenario C.** Authorization advice runs when calling a target through a proxy, yet inside the target a method calls `this.delete()`. Is the guard guaranteed to run?

**Answer:** Not guaranteed under proxy-based interception. The `this.delete()` call may bypass the proxy. With method-execution weaving, behavior can differ; verify real join points and enforce permissions at a trustworthy boundary.

**Scenario D.** An after-returning recorder sees a `CompletableFuture` returned and logs "completed successfully". What is wrong?

**Answer:** Returning a handle does not mean the future completed successfully. To measure operation outcomes, observe completion of the result object per contract.

**Scenario E.** Caching advice is placed outside authorization; a cache hit returns private data immediately. What must be evaluated?

**Answer:** Inner authorization may be skipped because the cache does not call `proceed()`. Permissions must be enforced across both hit and miss paths, with properly partitioned keys and guards on sensitive data.

**Scenario F.** Should all instrumentation on `hashCode()` be banned?

**Answer:** There is no universal rule. In normal production monitoring, avoid advice causing heavy effects, retries, or result changes. A specialized profiler may still need to measure `hashCode()` if overhead and semantics are controlled.

**Scenario G.** Tests only assert that allowlisted methods are intercepted once. Is that enough?

**Answer:** Not yet. You must test that excluded regions are not instrumented, alternate paths to the same effect do not bypass security, and error/async/resource lifecycles behave properly.

**Scenario H.** A cleanup method throws while closing a resource, and advice in `finally` also throws a logging error. What information might the caller lose?

**Answer:** The observer error can mask the cleanup failure or prior business error. Define a policy to preserve root causes/suppressed exceptions or handle observers best-effort, depending on contract.

## 22. Technical conclusion

Determining where to apply AOP is a problem of **choosing the right behavioral boundaries**; determining where not to intervene is a problem of **protecting contracts, performance, access safety, and resource lifecycles**. Do not start with an overly broad pointcut and hope exceptions take care of themselves.

A sound design clearly defines:

- **ALLOW:** operations/join points with clear rationale for intervention and approved policy.
- **DENY:** components where that advice kind could cause recursion, repeated effects, wrong outcomes, or broken invariants.
- **REVIEW:** cases whose method semantics, proxy/weaving behavior, transactions, or async behavior are not yet proven.
- **VALIDATION:** tests for positive coverage, excluded zones, bypass paths, advice ordering, errors, and side effects.

AOP is valuable when cross-cutting concerns are applied deliberately. Architectural quality lies in ensuring **selected points truly need advice, excluded points never run advice accidentally, and all critical invariants remain protected at trustworthy boundaries**.