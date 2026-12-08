# Defining Behavior When Cross-Cutting Functionality Is Unavailable in AOP

In Aspect-Oriented Programming (**AOP**), an **aspect** adds cross-cutting policies such as timing, tracing, logging, auditing, authorization, transactions, caching, or retries at **join points** selected by a **pointcut**. These capabilities are not always available: a log server can slow down, a metrics collector can stop accepting data, an authorization service can stop responding, an audit store can fill up, or an interceptor can fail to initialize.

The critical question is not merely "which exception should be caught?", but: **when cross-cutting functionality is unavailable, may the business operation proceed, under what conditions may it proceed, and what outcome must the caller receive?**

If an **optional observability** mechanism is unavailable, some systems are designed to **continue business execution** and report a degraded status. Yet if a **mandatory security** policy cannot verify permissions, continuing as if the user were authorized can open a vulnerability. If **durable audit recording** is a prerequisite before a critical side effect, failing to record it may require **rejecting before mutating data**. If an error surfaces **only after the business operation has committed its effect**, concluding "it failed, just retry" can produce duplicate effects.

No single `fail-open` or `fail-closed` answer fits every aspect. A **degradation contract** must be defined based on whether the policy is mandatory, trust boundaries, the ability to confirm business state, and any paths that can bypass interception.

This lesson presents **general basic and advanced Aspect/AOP**. Syntax and supported join point kinds vary by tool; the Java 17 example uses a JDK dynamic proxy to demonstrate one implementation path and explicitly documents its limitations.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **core business functionality** from **cross-cutting functionality**, and evaluate which policies merely aid observation vs. which are mandatory safety conditions.
2. Describe the **AVAILABLE, UNAVAILABLE, UNKNOWN, DEGRADED** states and the consequences of interpreting a connectivity error as a business decision.
3. Choose and document **fail-open, fail-closed, fail-safe, fallback**, and **degrade-with-signal** behavioral contracts for each scenario.
4. Separate errors occurring **before the target runs**, **inside the target**, **after the target produces an effect**, and inside **cleanup/advice**.
5. Clearly specify policies for **return values, exceptions, retries, idempotency, auditing, and control data**.
6. Understand the role of **aspect ordering**, especially when an interceptor can block `proceed`.
7. Design properly scoped fallbacks, health checks, timeouts, circuit breakers, backpressure, and recovery without hiding critical errors.
8. Read and run a Java 17 example covering a degradable observer, mandatory authorization, pre-effect auditing, and exception preservation.
9. Build a failure test matrix covering cross-cutting error sources, business error sources, post-commit uncertainty, and AOP bypass paths.
10. Assign responsibility for handling notifications, operational traces, and recovery per contract.

## 2. Understanding "Unavailable" Properly

"Unavailable" can take many different forms:

| Phenomenon | Example | What Must Not Be Inferred |
| --- | --- | --- |
| **Dependency down** | Metrics sink refuses connections | Do not infer the business target also failed |
| **Timeout** | Policy service does not respond in time | Do not infer the user is allowed or denied |
| **Initialization failure** | Aspect/interceptor fails to instantiate | Do not assume the system can safely skip it |
| **Invalid configuration** | Missing mandatory audit config key | Do not silently disable mandatory auditing |
| **Capacity exhausted** | Telemetry queue full, audit store out of space | Do not assume adding retries will solve it |
| **Partial failure** | Data created yet audit failed to record | Do not infer the business effect did not happen |
| **Stale state** | Permission cache holds expired data | Do not treat expired data as a current decision |
| **Path not intercepted** | Caller calls raw target outside proxy | Do not treat this as the aspect backend being down |
| **Advice bug** | `NullPointerException` inside logger | Do not classify every code bug as "service unavailable" |
| **Shutdown/reload** | Runtime stops interceptor or reloads config | Must determine which policy is active at which phase |

An **UNKNOWN** state can be even more critical than "down": for example, an authorization check request was sent yet the response was lost. That is **not proof of permission**. For operations with side effects, a timeout after sending a command also **does not prove the effect did not happen**.

### 2.1. Separate Advice Errors from Target Errors

At a join point, ask:

- Did the error come from the advice or an aspect dependency?
- Was the error thrown by the business target itself?
- Did the proxy/reflection layer convert or wrap the error?
- Was the error caused by skipping, duplicating, or rejecting `proceed`?
- Did the error occur in post-target handling, such as finalizing an audit log?
- Did the error occur inside `finally` while releasing resources?

If an interceptor executes `catch (Exception)` and blindly proceeds, it can accidentally **swallow business errors**. If an interceptor around the target runs `catch (Throwable)` and returns `null`, it can mask critical errors or cause another error on primitive-returning methods.

**Handle only the errors permitted by each policy's contract**; propagate all remaining errors.

## 3. Mandatory Classification Before Writing a Fallback

To decide whether the application may proceed when an aspect is unavailable, classify the **business value and legal/technical obligations** of each policy.

### 3.1. Supporting Observability Group

This may include certain metrics, traces, or debug logs that are **optional** for executing a transaction. The system may tolerate short-term sampling loss if:

- Data loss does not violate compliance/security obligations;
- Observer errors do not modify the target's inputs, outputs, or execution count;
- The degraded state is measured/exposed through an independent, verifiable channel;
- Buffers, retries, and wait times are bounded;
- There is a recovery plan and post-incident observability verification.

**Not all logging is optional.** Logs serving compliance, anti-fraud, or mandatory investigations may belong to a different category.

### 3.2. Mandatory Control Group

This typically includes authorization checks before sensitive operations, mandatory order-acceptance policies, durable audit requirements, or pre-commit consistency checks. Without a trustworthy result, the system must **reject or switch to a verified fallback path**.

A policy service being down is not a reason to interpret `UNKNOWN` as `ALLOW`. A fallback is safe only when it upholds the **same invariant**—for example, a valid signed decision verified under strict rules—rather than simply returning `true`.

### 3.3. Optimization Group

Caches, batching/aggregation, or auxiliary rate-limiting mechanisms may fall back to the primary execution path **if** bypassing them does not break invariants. For example, a read cache can fall back to the primary store when the cache is down; whereas a cache holding authorization data or a mandatory quota enforcer might **not** be bypassable.

Calling a feature an "optimization" is not enough: verify whether it is the **sole enforcement point of a control**.

### 3.4. Lifecycle Preservation Group

Aspects opening transactions, locks, tracing scopes, or session resources are responsible for releasing them per contract. If a mandatory scope cannot be opened, execution generally cannot continue as if the scope were open. If it was opened and cleanup fails, handle the **root error, lingering resources, and uncertain state** rather than ignoring them in a broad `catch`.

## 4. Fail-Open, Fail-Closed, and Fail-Safe

| Strategy | Meaning | Contract-Appropriate Scenario |
| --- | --- | --- |
| **Fail-open** | Allow a business path to continue when an auxiliary policy cannot serve | Auxiliary telemetry that is not a safety condition |
| **Fail-closed** | Prevent the protected action from proceeding if a mandatory policy cannot be confirmed | Unable to verify authorization |
| **Degrade-with-signal** | Continue with reduced quality while emitting an explicit signal | Loss of metrics sampling, without affecting effects |
| **Verified fallback** | Use a backup path carrying the same mandatory commitments | Sufficiently trustworthy backup authorization policy |
| **Queue/defer** | Temporarily accept a request in an incomplete state with an appropriate recording commitment | Only when valid durable acceptance exists |
| **Read-only mode** | Block writes while allowing certain safe reads | Lost ability to verify requirements for write operations |
| **Hard stop** | Refuse to start or serve if mandatory conditions are misconfigured | Missing mandatory audit configuration key |

**Fail-open does not mean "ignore every exception from advice".** It applies only to **error types and policies classified as permitted to continue**. If an error is an invariant violation or design bug, relabeling it "observer temporarily paused" hinders diagnostics and can corrupt data.

**Fail-closed does not mean always throwing a generic `RuntimeException`.** The API contract may return a defined error code, a pending status, a typed rejection result, or a specialized exception. The core rule is **never executing an action that is no longer authorized to proceed**.

### 4.1. Sample Decision Matrix

| Unavailable Cross-Cutting Capability | Continue Target? | Notes |
| --- | --- | --- |
| Optional debug trace | Possibly, if losing traces is allowed | Emit degraded signal, do not block target |
| Auxiliary metrics collector | Possibly, if not a mandatory obligation | Bounded buffer or controlled drop |
| Mandatory authorization | No, unless another trusted verification path exists | `UNKNOWN != ALLOW` |
| Mandatory pre-effect admission audit | No, unless an equivalent durable fallback exists | Block before target |
| Audit failed **after effect** | Cannot pretend effect was undone | Needs in-doubt state, reconciliation/outbox |
| Bypassable cache | Can call primary source | Do not bypass validation/security |
| Mandatory rate limit | Policy-dependent, usually block or strong fallback | Do not silently disable quotas |
| Transaction scope creation failed | Usually do not run effect needing transaction | Protect atomicity |
| Trace span opened yet close failed | Handle observation error per contract | Do not mask target exceptions against rules |
| Invalid policy config at startup | Usually fail startup | Do not silently disable guards |

This is a **design matrix**, not a universal default law. In particular, auditing and logging may be mandatory or optional depending on risk level and commitments.

## 5. Writing a Verifiable Degradation Contract

A good operational contract should document:

1. **Which policy?** Name and specific responsibility: telemetry, authorization, audit, cache, transaction, etc.
2. **For which operations is it mandatory?** A read request and a write transaction may differ.
3. **What does unavailable mean?** Down, timeout, error response, invalid config, unknown, overloaded, etc.
4. **At what point did the error occur?** Before target runs, inside target, post-commit, during cleanup, or at initialization.
5. **Is there a valid fallback path?** Verification criteria, data freshness, time limits.
6. **What does the caller receive?** Value, exception, error code, pending/in-doubt status, idempotency token.
7. **Could side effects have happened?** If so, do not retry without proof.
8. **Who is authorized to retry?** Aspect, caller, orchestrator, or recovery worker.
9. **What are the retry limits?** Deadline, attempts, backoff, bulkhead, circuit breaker, and budget.
10. **Which degraded signals are emitted?** Internal metrics, readiness/health, alerts, operational events.
11. **How does it recover?** When the backend returns: backlog, resync, reconciliation, and state reset.
12. **How is it tested?** All branches, including bypass paths and partial-success cases.

Short contract example:

```text
Policy: OptionalMeasurement
Failure: exporter timeout / queue full
Action: keep one target invocation, do not alter result/exception
Buffer: bounded; drop samples after budget exhausted
Signal: exporter_degraded, dropped_samples
Recovery: resume on successful health probe

Policy: MandatoryAuthorization
Failure: denied -> reject; unknown/unreachable -> unavailable error
Action: do not execute sensitive effect
Fallback: only independently verified authorization decision
Signal: policy_unavailable; no private data in event
Recovery: health check then allow new verified decisions
```

This is a **contract specification template**, not general AOP configuration syntax.

## 6. Failure Points Relative to `proceed`

An interceptor chain can be pictured as:

```text
Caller
  |
  v
Telemetry (optional)
  |
  v
Authorization (mandatory)
  |
  v
AdmissionAudit (mandatory)
  |
  v
Target (effect)
  |
  v
Completion processing
```

The crucial distinction is **whether the failure occurred before or after the call crossed the effect-producing boundary**.

### 6.1. Failure Before Forwarding

An authorization interceptor cannot verify permissions:

```text
before target:
    decision = UNKNOWN
    -> reject without proceed()
```

If the target has not run, blocking is straightforward: no target effect occurred **through this path**. Still, ensure there are no bypass paths.

### 6.2. Failure in the Target Call

If the target throws `IllegalArgumentException`, an outer telemetry interceptor **must not treat this as a telemetry backend failure** and swallow it. Distinguish business throw paths from errors occurring while executing the observation logic itself.

When using reflection, `Method.invoke` can wrap exceptions thrown by the target in `InvocationTargetException`. A proxy/interceptor must unwrap `getCause()` properly when preserving original error types.

### 6.3. Failure After Effects Have Occurred

A post-processing audit writer or exporter can fail **after the target has committed**:

```text
Target creates effect -> returns successful result
After-advice sends audit -> network timeout
```

If the after-advice throws to the client, the client sees a failure even though the effect may already be complete. If the client retries immediately without idempotency, it can produce a **second effect**. If the advice swallows the error and returns success when auditing is actually mandatory, the system **violates its recording commitment**.

The solution typically requires adjusting **commit boundaries, durable audit/outbox, confirmation protocols, or in-doubt states**, rather than merely adding a `catch` inside after advice.

### 6.4. Failure in Cleanup

If the target already threw a primary error and an advice's `finally` throws another error, the caller may see only the cleanup error. For observation-only aspects, the desired rule is usually **preserving the primary error** and reporting the observation incident on a separate channel.

For mandatory resources, cleanup failures can leave transaction state uncertain. Do not always swallow cleanup errors if doing so hides unreleased locks or transactions.

## 7. Aspect Ordering Changes Semantics When a Component Fails

Consider:

```text
Cache(Authorization(Target))
```

If `Cache` hits and skips calling `proceed`, inner `Authorization` does not run. If the data requires per-read authorization checks, this order can expose a contract-violating access path when the cache does not enforce permissions.

Conversely:

```text
Authorization(Cache(Target))
```

helps ensure the auth check runs before the cache path in the chain model, **yet** you must still protect permissions across all other call paths and design cache keys scoped properly to tenant/user.

### 7.1. Telemetry Outside the Guard

```text
Telemetry(Authorization(Target))
```

If `Telemetry` handles failures of **the exporter itself** and continues, the guard still runs. If `Telemetry` puts `catch (Throwable)` around `proceed` and treats every error as "exporter offline", it can swallow exceptions **from Authorization or Target**. That is a failure to classify **error sources**, not a valid fail-open policy.

### 7.2. Retry Wrapping Outside the Guard

```text
Retry(Authorization(Target))
```

A broad `Retry` catching all `RuntimeException`s might retry even **`SecurityException`** or input validation errors. That does not grant permission; it only repeats checks uselessly or amplifies load. Classify retryable errors, total deadlines, and attempt limits.

### 7.3. Rate Limits, Fallbacks, and Short-Circuiting

A fallback can return a result without `proceed`. If a mandatory policy sits inside, that fallback could skip the guard. If a rate-limit interceptor loses its backend, it needs an approved policy decision: block, enforce a safe local quota, or proceed with risk explicitly accepted in the contract.

You cannot define "temporarily disable the entire chain when one interceptor fails" and consider that compliant AOP behavior.

## 8. Dependency State Model

Production has more than a Boolean `available` flag. A dependency can transition through:

```text
HEALTHY
   |
   v
SUSPECT (timeouts, increased latency)
   |
   v
UNAVAILABLE / CIRCUIT_OPEN
   |
  probes
   v
RECOVERING (half-open / controlled traffic)
   |
   v
HEALTHY
```

This is an illustrative diagram; circuit breakers have many variants and are not mandatory in every AOP architecture.

### 8.1. Policy Errors Must Not Turn into `ALLOW` via Timeout

A decision API can return `ALLOW`, `DENY`, or `UNKNOWN`. `UNKNOWN` generally means **insufficient evidence**; it must never be converted into `ALLOW` for operations requiring mandatory control. A cache holding a valid signed decision can serve as an approved fallback, provided expiry, revocation, scope, subject, operation, and risk are checked.

### 8.2. Timeouts Need Budgets

If the target takes at most 100 ms yet each aspect has a 1-second timeout, the real call path can become many times slower. Use a **total deadline** and allocate budgets to each dependency.

A timeout does not prove the remote side failed to execute an operation. Especially for auditing and commits, retain the possibility of an **unknown state** for reconciliation.

### 8.3. Backpressure and Queues

An optional observer can push events onto a bounded queue. When the queue is full, the contract must specify:

- Which events are dropped, with bounded limits;
- Whether callers are blocked and for how long at most;
- Whether sampling applies and whether any event types cannot be dropped;
- Who measures dropped event counts;
- Whether sensitive data is stripped before queuing.

Never use an unbounded queue to "guarantee no lost logs"; during prolonged downstream outages, the queue can retain requests/payloads in memory and trigger wider system failures.

## 9. Java 17 Example: Three Policies, Three Error-Handling Strategies

The following program uses a **JDK dynamic proxy** to illustrate:

- **Optional observer:** when the sink is unavailable, logs `OBSERVE degraded` and lets the call continue without altering the target's return/throw.
- **Mandatory authorization:** when permissions cannot be verified, blocks **before the target**; when denied, returns a clear error.
- **Mandatory pre-effect admission audit:** if **intent to process** cannot be recorded in the model, blocks **before the target**.
- **Target:** produces an illustrative effect with a counter; an invalid code causes the target to throw before incrementing the counter.
- Dependency states are toggled intentionally in `main` to test each branch.

**Safety boundary:** `AUDIT intent` represents only an event recorded prior to target processing; it **does not** claim the effect committed. The example prints to the console, performs no durable audit persistence, and has no real authentication. Checking the token `"approved"` is purely for this educational program. Real transactional auditing requires a proper durable/transactional mechanism; real access control must protect effects at a trusted boundary.

Save as `CrosscutFailureContractDemo.java`:

```java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;

public class CrosscutFailureContractDemo {
    interface OrderPort {
        String submit(String principal, String id);
    }

    static final class OrderService implements OrderPort {
        int effects;

        @Override
        public String submit(String principal, String id) {
            if ("bad".equals(id)) {
                throw new IllegalArgumentException("invalid order");
            }
            effects++;
            System.out.println("EFFECT " + id + " #" + effects);
            return "OK:" + id;
        }
    }

    static final class Dependencies {
        boolean observerUp = true;
        boolean policyUp = true;
        boolean auditUp = true;
    }

    static final class OptionalObserver {
        void emit(Dependencies deps, String event) {
            try {
                if (!deps.observerUp) {
                    throw new IllegalStateException("observer offline");
                }
                System.out.println("OBSERVE " + event);
            } catch (IllegalStateException unavailable) {
                System.out.println("OBSERVE degraded");
            }
        }
    }

    static final class RequiredAuthorization {
        void check(Dependencies deps, String principal) {
            if (!deps.policyUp) {
                System.out.println("POLICY unavailable");
                throw new IllegalStateException("policy unavailable");
            }
            if (!"approved".equals(principal)) {
                System.out.println("POLICY denied");
                throw new SecurityException("denied");
            }
            System.out.println("POLICY allowed");
        }
    }

    static final class RequiredAdmissionAudit {
        void recordIntent(Dependencies deps, String id) {
            if (!deps.auditUp) {
                System.out.println("AUDIT unavailable");
                throw new IllegalStateException("audit unavailable");
            }
            System.out.println("AUDIT intent " + id);
        }
    }

    static Object callTarget(Method method, Object target, Object[] args)
            throws Throwable {
        try {
            return method.invoke(target, args);
        } catch (InvocationTargetException wrapper) {
            throw wrapper.getCause();
        }
    }

    static OrderPort wrap(OrderPort target, Dependencies deps) {
        OptionalObserver observer = new OptionalObserver();
        RequiredAuthorization authorization = new RequiredAuthorization();
        RequiredAdmissionAudit audit = new RequiredAdmissionAudit();

        return (OrderPort) Proxy.newProxyInstance(
                OrderPort.class.getClassLoader(),
                new Class<?>[] { OrderPort.class },
                (proxy, method, args) -> {
                    String principal = (String) args[0];
                    String id = (String) args[1];

                    observer.emit(deps, "start:" + id);
                    authorization.check(deps, principal);
                    audit.recordIntent(deps, id);

                    try {
                        Object result = callTarget(method, target, args);
                        observer.emit(deps, "return:" + id);
                        return result;
                    } catch (Throwable targetFailure) {
                        observer.emit(deps, "throw:" + id);
                        throw targetFailure;
                    }
                });
    }

    static void attempt(OrderPort port, String principal, String id) {
        try {
            System.out.println("CALL " + port.submit(principal, id));
        } catch (RuntimeException error) {
            System.out.println("CALL_ERROR "
                    + error.getClass().getSimpleName() + ":"
                    + error.getMessage());
        }
    }

    public static void main(String[] args) {
        OrderService service = new OrderService();
        Dependencies deps = new Dependencies();
        OrderPort protectedPort = wrap(service, deps);

        System.out.println("CASE healthy");
        attempt(protectedPort, "approved", "A");

        deps.observerUp = false;
        System.out.println("CASE observer-down");
        attempt(protectedPort, "approved", "B");

        deps.policyUp = false;
        System.out.println("CASE policy-down");
        attempt(protectedPort, "approved", "C");

        deps.policyUp = true;
        deps.auditUp = false;
        System.out.println("CASE audit-down");
        attempt(protectedPort, "approved", "D");

        deps.auditUp = true;
        System.out.println("CASE denied");
        attempt(protectedPort, "guest", "E");

        System.out.println("CASE target-error");
        attempt(protectedPort, "approved", "bad");

        System.out.println("TOTAL_EFFECTS " + service.effects);
    }
}
```

Compile and run with Java 17 or later:

```bash
javac -encoding UTF-8 CrosscutFailureContractDemo.java
java CrosscutFailureContractDemo
```

Expected stdout output:

```text
CASE healthy
OBSERVE start:A
POLICY allowed
AUDIT intent A
EFFECT A #1
OBSERVE return:A
CALL OK:A
CASE observer-down
OBSERVE degraded
POLICY allowed
AUDIT intent B
EFFECT B #2
OBSERVE degraded
CALL OK:B
CASE policy-down
OBSERVE degraded
POLICY unavailable
CALL_ERROR IllegalStateException:policy unavailable
CASE audit-down
OBSERVE degraded
POLICY allowed
AUDIT unavailable
CALL_ERROR IllegalStateException:audit unavailable
CASE denied
OBSERVE degraded
POLICY denied
CALL_ERROR SecurityException:denied
CASE target-error
OBSERVE degraded
POLICY allowed
AUDIT intent bad
OBSERVE degraded
CALL_ERROR IllegalArgumentException:invalid order
TOTAL_EFFECTS 2
```

### 9.1. Why Does `observer-down` Still Produce Effect B?

`OptionalObserver.emit` catches only the expected error of **the observer itself**. When the observer is down, it prints `OBSERVE degraded`, after which Authorization and Audit operate normally. The target produces effect B and the caller receives `OK:B`.

This demonstrates a pre-designed **contract permitting degradation**. In real code, there must be an independent degradation monitoring channel or bounded drop counter; `System.out` in the example is solely for visibility.

### 9.2. Why Do `policy-down` and `audit-down` Produce No Effects?

Both mandatory checks sit **before** `callTarget`. When Authorization is unavailable, it throws `IllegalStateException("policy unavailable")` without calling further. When auditing is unavailable, authorization passed yet audit intent **was not accepted**, so `recordIntent` throws and the target still never runs.

Requests C and D do not increment the counter. Specific errors propagate to the caller; no fake `OK` is returned.

### 9.3. Why Is `guest` Denied?

For principal `guest`, the policy has a definite **DENY** decision, distinct from policy unavailability. It throws `SecurityException("denied")`; per the designed order, it neither logs admission audit intent nor invokes the target.

If policy requires recording rejected requests as well, a separate **denial audit** must sit before/outside the guard with an appropriate fail-safe contract. Do not conflate `admission audit` with `denial audit` to assume denials do not need reporting.

### 9.4. Why Does `target-error` Still Print `AUDIT intent bad`?

Audit in the example records **accepted intent to attempt processing**, not "transaction committed". The target then sees ID `bad` and throws `IllegalArgumentException` before incrementing the counter. The observer records the `throw` branch; the caller receives the original error thanks to `InvocationTargetException.getCause()`.

Thus `TOTAL_EFFECTS 2`—only requests A and B produced effects. Never use an intent event to conclude a business operation succeeded.

### 9.5. What Does the Example Leave Unaddressed?

- A real observer can fail for unexpected reasons, and not every `IllegalStateException` should automatically be swallowed. The educational demo uses a single error type for simplicity; production code must classify specific errors from the sink API.
- There are no timeouts or async calls; down states are toggled sequentially between calls.
- There is no durable audit transaction. Printing to the console provides no reliable persistence guarantee.
- There is no boundary protection if callers obtain the raw `OrderService` object and invoke it directly; the proxy can be bypassed.
- There is no retry logic or request idempotency; deliberately omitted to avoid creating an effect-duplicating example.
- There are no overload checks because the interface has only one `submit` method.
- The Boolean state flags are not thread-safe for concurrent mutation outside a thread-safety contract; the program is single-threaded.
- The post-return observer in the example only signals synchronous method completion; with `CompletableFuture`, returning the future is not task completion.

## 10. Do Not Swallow Target Exceptions While Handling Telemetry Errors

A common buggy pattern:

```java
try {
    observeBefore();
    return invocation.proceed();
} catch (Exception any) {
    return fallback;
}
```

This is **illustrative**, with undefined names and variables. The `catch` wraps `proceed` too, so it can catch **business or inner-guard errors**, not merely errors from `observeBefore`. Continuing to return `fallback` alters security behavior and exception contracts.

A cleaner conceptual separation:

```text
try:
    emitOptionalBefore()
catch EXPECTED_OBSERVER_FAILURE:
    markObserverDegraded()

try:
    result = proceed()  // do not swallow target errors
catch targetFailure:
    try:
        emitOptionalFailure(targetFailure)
    catch EXPECTED_OBSERVER_FAILURE:
        markObserverDegraded()
    rethrow SAME targetFailure

try:
    emitOptionalReturn(result)
catch EXPECTED_OBSERVER_FAILURE:
    markObserverDegraded()

return result
```

This is **control-flow pseudocode**, not a standard AOP API. The key point is that `catch` blocks for observer errors **do not enclose `proceed`**.

For mandatory functions, do not replace `markObserverDegraded()` with "ignore and pass": enforce that function's contract properly.

### 10.1. Logging Errors Can Mask Business Errors

If an advice tries to log an exception and the logger itself fails, the outcome depends on how the advice handles it. For supporting observers, preserve the business error intact, record the observation incident along the designated path, or enrich diagnostics without hiding the root cause.

For mandatory resources and transactions, **suppressed exceptions** or a result object describing both errors may be needed. There is no universal "always swallow every cleanup error" rule across all policies.

## 11. When Failure Occurs Post-Commit: Uncertain State Contracts

A tough problem:

```text
1. Receive request X
2. Target commits effect X
3. Audit/response transport fails
4. Caller sees timeout or error
5. Caller retries X
```

Without protection, step 5 can produce a second effect. This is an architectural bug often mistaken for "cross-cutting feature was down, so retry".

### 11.1. Three Outcome Levels to Distinguish

- **REJECTED BEFORE EFFECT:** known with certainty that the action did not run via this path.
- **CONFIRMED COMMITTED:** evidence exists that the business operation completed at the system's commitment level.
- **IN_DOUBT:** insufficient evidence to confirm whether the effect happened or not; reconciliation is required.

Never equate `IN_DOUBT` with `REJECTED`. Nor return a fake `SUCCESS` merely to stop callers from retrying.

### 11.2. Idempotency and Reconciliation

For operations with lasting effects, you may need:

- An **idempotency key** bound to the logical request, stable across attempts;
- Binding the key to the request contents appropriately;
- A reliable store recording committed outcomes;
- Ability to return the previous result instead of creating a new effect;
- A process to detect and resolve `IN_DOUBT` states;
- Key TTL/lifetime covering the contracted retry window;
- A strategy for handling concurrent duplicates.

Not every operation needs the same idempotency layer. Yet whenever retrying after a transport failure, specifically ask: **could the side effect already have happened?**

### 11.3. Durable Outbox

If the business operation needs **both to persist state and guarantee a later event/audit about that change**, one approach is writing an **outbox record within the same reliable transaction boundary** as the business update, and having a worker publish it later. That way, "audit/transport backend down" does not lose durably accepted information.

This is an **architectural pattern**, not a default AOP capability or an exactly-once delivery guarantee. Consumers and replays usually still require idempotency.

If even the mandatory outbox store cannot be written, **you cannot claim the request was durably accepted**. Block or return an error state per contract.

## 12. Retry Only Eligible Errors

A retry aspect must distinguish:

| Error Type | Auto-Retry? | Notes |
| --- | --- | --- |
| Optional logger down | Usually do not retry whole business operation | Degrade observation or retry telemetry independently |
| Authorization `DENY` | No | Do not turn rejections into repeated load |
| Authorization `UNKNOWN` | May retry **the check decision** within deadline, not the target | Do not permit when unverified |
| Invalid input validation | No | Caller must fix data |
| Transient network before sending effect | Possibly, if proven no effect occurred | Transport contract matters |
| Timeout after sending effectful command | No blind retry | Idempotency and reconciliation |
| Audit sink full | May back off separately if a durable buffer exists | No unbounded queues |
| Transaction conflict | May retry if entire operation is retry-safe | Transaction scope and side effects |
| Critical JVM `Error` | Never catch and treat as broken logger | Preserve proper error semantics |

### 12.1. Retry Limits

A retry policy must have maximum attempts, an overall deadline, sensible delay/backoff, load limits, and termination conditions. If multiple nested aspects all retry, target execution count can be the **product of retry levels**, exceeding expectations.

For example, `RetryOuter(RetryInner(Target))` with two attempts per layer can result in **up to four target attempts** on matching failure paths. Never guess execution counts from aspect names; inspect the actual `proceed` structure.

### 12.2. Circuit Breakers Do Not Replace Authorization

A circuit breaker can shed load to a down dependency, yet if that dependency is a mandatory authorization service, an open circuit must lead to **rejection or a valid verified fallback**, never automatic permission.

A circuit breaker does not enforce security policies. It manages **dependency reachability**, not trusted authorization decisions.

## 13. Startup, Runtime, and Recovery

Cross-cutting functionality can be unavailable across multiple phases:

### 13.1. Startup

If the system **mandates** authorization checks or auditing before serving, invalid configuration may be a reason **not to start in ready-to-serve mode**. Readiness/health checks must reflect actual readiness.

An application process may still boot to recover, yet should not advertise `READY` for operations whose contracts it would violate.

### 13.2. During Runtime

An optional observer going down can transition the system to `DEGRADED`; a mandatory guard going down can make a group of endpoints return unavailable or switch to read-only per policy.

**Degradation granularity can be per-operation**, rather than a single global flag for the entire application. For example, public data reads may continue while money transfers requiring mandatory authorization checks are blocked.

### 13.3. During Recovery

When a dependency recovers, check:

- Are health probe results reliable yet?
- Is there an event backlog needing re-delivery?
- How are `IN_DOUBT` requests reconciled?
- Were stale permission caches properly invalidated?
- Will simultaneous retries cause a thundering-herd burst?
- Do stale local/context states need closing and reinitializing?

A socket reconnecting does not prove all data is consistent. Recovery requires **defined exit criteria**, not just an "Enable aspect" switch.

## 14. Observing Degradation Without Depending Solely on the Broken Feature

A paradox: if the metrics collector is down, sending a `"metrics down"` metric to that exact collector will not arrive. Therefore, degraded state needs one or more alternative channels:

- Internal health/readiness endpoints;
- Bounded in-process counters/state;
- Minimal structured diagnostics to a separate channel;
- Monitoring-side alerts based on heartbeat/absence detection;
- Access-controlled status endpoints;
- Durable batch records when required by contract.

Do not spam full stack traces on every request during prolonged dependency outages. Logging errors itself creates load, leaks data, and increases memory retention. Use sampling, rate limiting, and state-transition markers where appropriate.

### 14.1. Turn Observation Loss into Accurate Metrics

When dropping events is permitted, record `droppedSamples` in a bounded counter and export totals upon recovery. Distinguish:

- **Request processed:** business logic traversed the valid path;
- **Advice attempted:** attempted to record telemetry;
- **Telemetry delivered:** delivery receipt confirmed;
- **Telemetry dropped:** discarded due to budget or failure;
- **Business effect committed:** business operation actually produced an effect.

Never let one metric represent all of them. An advice invocation count may not equal persisted records.

## 15. Errors When Altering the Exception Contract

An around aspect can handle `Throwable` and alter:

- Exception type;
- Cause chain;
- Suppressed exceptions;
- When the caller sees the error;
- Caller retry rules;
- Certainty regarding effects.

For example, if the target throws `IllegalArgumentException` while the observer is down, **the observer must not turn the outcome into `OK`** when the contract is observation-only. If exception translation is mandatory, clearly define the output type and preserve cause/state-boundary details.

### 15.1. Checked Exceptions Through JDK Dynamic Proxies

JDK dynamic proxies enforce contracts on which checked exceptions are allowed per the interface method signature. An undeclared checked exception can be wrapped in `UndeclaredThrowableException`. When teaching or writing advice, never assume throwing an arbitrary `Throwable` reaches the caller with the same type.

The runnable example above uses unchecked exceptions and unwraps reflection wrappers to keep outcomes transparent.

### 15.2. `void`, `null`, and Primitives

A fail-open interceptor cannot return `null` by default for every method. If the method returns `int`, the proxy will attempt unboxing and returning `null` throws `NullPointerException`. If the method returns `void`, a "fake success" fallback can hide an unexecuted operation. Inspect the exact signature and contract before returning fallbacks.

## 16. Coverage: AOP Does Not Automatically Enforce Policies on Every Path

A JDK dynamic proxy intercepts only calls passing **through the proxy and its represented interfaces**. Direct target calls, self-invocations, or paths on unproxied classes can bypass advice.

A bytecode weaver has a different reach, yet you must still verify **which code is woven, which join point kinds are supported, and which artifact is running**. Never claim all effects are protected merely because an Authorization aspect exists.

**For mandatory policies, place or verify trustworthy enforcement boundaries**, test bypass paths, and ensure fallbacks do not open unauthorized entry paths.

A distinct failure mode is **proxy/interceptor initialization failure** causing the application to silently return the raw target object. For optional features, a valid degraded mode may exist; for mandatory guards, that should generally be treated as **unavailable to serve** rather than silently "stripping the aspect and running anyway".

## 17. Contract Test Matrix When Cross-Cutting Functionality Fails

| Scenario | Expected Verification |
| --- | --- |
| Healthy observer | Event attempted/recorded, target runs exactly once |
| Observer down | If optional: target still runs, return/throw preserved |
| Observer logger throws | Does not swallow target or guard errors |
| Authorization `ALLOW` | Proceeds to subsequent mandatory checks |
| Authorization `DENY` | Target not invoked, no fake success returned |
| Authorization `UNKNOWN`/timeout | Does not allow by default |
| Mandatory admission audit down pre-target | No effect created via this path |
| "Committed" audit down post-effect | No blind retry; state/reconciliation right |
| Target throws validation error | Original error propagated, not treated as telemetry error |
| Aspect cleanup fails | Handled per policy, does not accidentally mask primary error |
| Cache down | Falls back to target only after mandatory guards |
| Cache hit | Guards not short-circuited against contract |
| Multi-layer retry | Total attempts bounded and observable |
| Circuit breaker open | Allow/deny decision remains accurate |
| Dependency recovers | Exits degraded mode under clear conditions; valid backlog handled |
| Telemetry queue full | Memory does not grow unbounded |
| Proxy bypass call | Unguarded paths detected/eliminated |
| Advice not woven | Mandatory policy not falsely claimed active |
| Concurrent requests | Authorization state and contexts not mixed |
| Future-returning calls | Synchronous return separated from async completion |
| Idempotency rules | Retries do not duplicate effects against contract |

### 17.1. Testing Errors at the Exact Phase

Mocking "dependency throws" is not enough. Inject failures:

1. **Before the transaction begins**;
2. **Before the target is permitted to run**;
3. **Inside the target before the effect**;
4. **Right after the effect yet before the response**;
5. **Inside after advice**;
6. **Inside `finally`/`close`**;
7. **Inside consumers/background tasks**;
8. **During initialization and recovery**.

Different phases can require **different** right behaviors even for the exact same exception class.

### 17.2. Asserting on Side Effects

A test asserting only that the caller received `IllegalStateException` can pass even if the target incremented a counter beforehand. Assert **effect counts, persisted data, and target invocation counts**, in addition to status/exceptions.

In the Java 17 example, `TOTAL_EFFECTS 2` is a useful signal: the `policy-down`, `audit-down`, `denied`, and `target-error` paths created zero effects in the model. In real systems, verify persisted state, not merely in-memory counters.

## 18. Common Mistakes

| Mistake | Consequence | How to Avoid |
| --- | --- | --- |
| "Skip any advice that goes down" | Bypasses mandatory permissions/audits | Classify policies, fail closed when needed |
| Catch all `Throwable` around `proceed` | Swallows target errors and critical errors | Narrow `catch` scope to exact error source |
| Observer hits `NullPointerException` | Auxiliary bug masks business logic | Verify bindings, separate error policy |
| Returning `null` as generic fallback | Breaks primitives/void, fakes success | Tailor results to signatures |
| Treating policy timeout as `ALLOW` | Bypasses access control | `UNKNOWN` is not `ALLOW` |
| Confusing intent audit with committed effect | Misreports state | Separate admitted, committed, in-doubt |
| Retrying whole transaction when post-audit fails | Likely creates duplicate effects | Outbox/idempotency/reconciliation |
| Unbounded telemetry queue | Exhausts heap during downstream outage | Bounded buffer/drop/backpressure |
| Treating simple health checks as fresh data | Misses stale/failing states | Align probes with contract |
| Uncontrolled stale permission cache | Outdated access decisions | TTL, revocation, verified fallback |
| Logging degraded state via broken channel | No signal delivered | Independent monitoring channel |
| Swapping Cache/Authorization order | Short-circuit bypasses guard | Precedence and coverage tests |
| Falling back to raw target if proxy init fails | Bypasses mandatory policy | Fail startup/readiness or trusted route |
| Unbounded automatic retries | Amplifies load and holds resources | Deadlines, attempt budgets, circuit breakers |
| Storing state in static `currentRequest` | Cross-thread data mixing, leaks | Per-invocation/lifecycle-scoped context |
| Inferring uncommitted state from HTTP error status | Wrong retries after effects | In-doubt states and idempotency |
| Skipping startup/recovery tests | Misconfigured instance still serves | Readiness, fault injection, rollback |

## 19. Checklist for Applying to an AOP Architecture

1. List relevant aspects and the join point kinds actually supported by the mechanism.
2. Classify each policy as optional, mandatory, optimization, or resource lifecycle, per operation.
3. Define each dependency's distinct errors and separate **DOWN, DENY, UNKNOWN, INVALID, IN_DOUBT**.
4. State explicitly whether `proceed` is permitted when a policy is unavailable; never let advice flip decisions ad-hoc.
5. Define caller outcomes: success, denied, unavailable, pending, or indeterminate.
6. Place mandatory guards before every effect path needing control; verify bypass paths.
7. Separate observer `try/catch` blocks from the `proceed` block so target errors are never masked.
8. Specify ordering relative to caches, rate limits, retries, transactions, audits, and fallbacks.
9. Identify the commit point and protect retries with idempotency/reconciliation where needed.
10. Bound timeouts, queues, retries, cache lifetimes, and resources; prepare explicit degraded modes.
11. Expose health/readiness, alerts, and dropped-event metrics independent of broken dependencies.
12. Run fault-injection tests before/during/after effects, covering return, throw, cleanup, startup, and recovery.
13. Verify actual actions and effects—not just exceptions/statuses—against the real artifact and runtime path.
14. Write runbooks for recovery, draining backlogs, and resolving `IN_DOUBT` states.

## 20. Applied Exercises with Answers

### Exercise 1 — Auxiliary Observer

A metrics-recording aspect encounters a backend error. The metrics policy is classified as optional and must not alter business outcomes. What is the right behavior?

**Answer:** Catch only the exporter's defined errors, bound wait time, mark degraded / drop within budget, and continue the business path. Never wrap `proceed` in a broad `catch` that could swallow target errors.

### Exercise 2 — Indeterminate Authorization Check

Authorization returns `UNKNOWN` due to a timeout. Can we default to allow to preserve uptime?

**Answer:** No, if permission verification is mandatory. Block or use a pre-defined trustworthy verified fallback; `UNKNOWN` is not `ALLOW`.

### Exercise 3 — Audit Before Effect

A contract requires a successful admission audit before the target runs. The audit backend goes down; can we still run the target and buffer logs in an unbounded in-memory list for later?

**Answer:** No. An unbounded, non-durable in-memory list does not provide an equivalent commitment. Either use a contract-approved durable fallback or reject before producing effects.

### Exercise 4 — Post-Commit Error

The target persisted a payment, and then an after-advice sending an audit timed out. The caller sees an error. Should the entire payment be retried immediately?

**Answer:** No blind retry. The effect may already have committed. Idempotency keys, transaction/outbox boundaries, or status query/reconciliation are needed before deciding to retry.

### Exercise 5 — Target Error Swallowed

An optional interceptor wraps `proceed` in `catch(Exception)` and returns `null`. The target throws `IllegalArgumentException`. What is wrong?

**Answer:** The interceptor altered the business error contract. It should handle only errors of the optional feature itself in a narrow `catch`, while propagating target errors accurately.

### Exercise 6 — Cache and Guard

Cache sits outside authorization; on a cache hit it skips calling further. Why can this be a bug?

**Answer:** Inner authorization may never run. If data requires permission checks on every access, place the guard at the proper boundary and scope caches by authorization context.

### Exercise 7 — Circuit Breaker

A circuit breaker opens because the policy service is down. Does it decide whether the user is authorized?

**Answer:** No. A circuit breaker only decides whether to call a dependency. When a mandatory policy cannot be reached, reject or use a fallback with equivalent safety guarantees.

### Exercise 8 — Example Output

In the Java 17 program, why is `TOTAL_EFFECTS` equal to `2` despite six `attempt` calls?

**Answer:** Only A and B passed mandatory checks without target errors. C and D were blocked because policy/audit were unavailable; E was denied; `bad` threw before incrementing the counter. `observer-down` did not block B.

### Exercise 9 — Future

A method returns a `CompletableFuture` normally, and after-returning audit logs "completed". Why can this be wrong?

**Answer:** The method return only hands back the future; the task may still be running or fail later. Committed audits must tie to actual completion/commit per contract.

### Exercise 10 — Recovery

The observer recovers after 30 minutes. Can events dropped during the outage be claimed to have been delivered in full?

**Answer:** No. If the contract permitted drops, report accurate loss counts and never claim completeness. If the contract required durable delivery, a durable buffer and replay/reconciliation mechanism are needed.

## 21. Key Takeaways

- **When any cross-cutting policy is unavailable, handle it per its own contract**, rather than applying a single catch/fallback across all aspects.
- **Fail-open** is valid only when policy allows; **fail-closed** protects mandatory invariants when trustworthy information is absent.
- **Observer errors differ from target errors**, and timeout/`UNKNOWN` differs from `DENY`, committed state, and `IN_DOUBT`.
- Identify **when an error occurs relative to effects** before deciding to return errors, retry, or report success.
- **Interceptor ordering and short-circuiting** can cause a mandatory policy to be skipped; verify coverage across proxies and weaving.
- Optional observers should minimize impact on returns/exceptions, whereas mandatory guards/audits need trustworthy fallbacks or must block before side effects.
- **Post-effect** failures demand idempotency, outboxes, or reconciliation contracts where appropriate; never blindly retry the whole business operation.
- Availability, queues/backpressure, health, recovery, and fault-injection testing are part of **AOP's operational contract**, not afterthoughts to a few lines of advice.
