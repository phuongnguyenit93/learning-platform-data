# Encapsulating Aspects Around a Single Clear Responsibility

## 1. The problem: an aspect itself can become an overloaded monolith

In **Aspect-Oriented Programming (AOP)**, an **aspect** is the unit encapsulating a **cross-cutting concern**, typically described by a **pointcut** selecting **join points** and **advice** defining behavior at those selected points. AOP eliminates cross-cutting code duplicated across business methods, yet aspects themselves still require proper design boundaries.

A common architectural mistake is creating a `CommonAspect` or `GlobalAspect` that does everything:

```text
MegaAspect:
    - authorization
    - audit
    - logging
    - request tracing
    - timing metrics
    - retry and timeout
    - cache
    - transaction
    - exception translation
```

These behaviors usually have **different policy owners, reliability requirements, and reasons to change**. If changing an audit schema forces touching retry code, or tweaking a timing metric breaks authorization tests, the aspect suffers from low cohesion and high coupling.

**Core principle:** *An aspect should embody a single clear responsibility, have a concisely stated observation or interception contract, use an accurately scoped pointcut, and be independently testable.*

A clearer structure looks like:

```text
AuthorizationAspect    -- Decides whether an operation is allowed or denied.
AuditAspect            -- Records audit events per contract.
TimingAspect           -- Measures duration and outcomes.
RetryAspect            -- Controls attempts per policy.
ErrorMappingAspect     -- Translates errors at an abstraction boundary.
```

Multiple aspects may match the same method, yet **that does not make them a single concern**.

> **Scope:** This article presents general basic and advanced AOP. Pointcut/advice syntax, supported join-point kinds, aspect instantiation policies, and weaving depend on each engine. The Java 17+ example below uses Java Dynamic Proxy as a simple interceptor to **illustrate responsibility organization**, not a full AOP language or universal pointcut syntax across every runtime.

## 2. SRP in AOP means “one reason to change”, not “one advice”

The **Single Responsibility Principle (SRP)** does not dictate that an aspect may contain only one method or one advice. A better design criterion is **whether all members of the aspect share one primary reason to change**.

For instance, an `AuditAspect` can cleanly contain:

- A pointcut selecting operations requiring auditing.
- Before advice creating a start record.
- After-returning advice recording a success outcome.
- After-throwing advice recording failure.
- Logic constructing events under one shared audit schema.
- An `AuditRecorder` dependency responsible for persisting events.

All of these serve **one audit contract**. An aspect with three advices can uphold SRP cleanly.

Conversely, an aspect with a single around advice that checks permissions, retries network calls, updates cache, commits transactions, and writes audits **severely violates SRP**, even though the code has only one method.

### A diagnostic question

Complete this sentence:

> “This aspect is responsible for **[goal]** over **[join-point set]**, under the contract **[outcome/failure policy]**.”

If you have to list unrelated goals joined by “and it also...”, consider splitting concerns.

## 3. Distinguishing “cross-cutting” from “one concern”

**Cross-cutting** merely states that a behavior applies across many places in the software structure. It **does not** mean every behavior appearing in many places belongs to the same aspect.

| Concern | Purpose | Specific constraints |
| --- | --- | --- |
| **Logging** | Technical diagnostics | Level filtering, masking, volume |
| **Audit** | Evidence of actions, actors, and outcomes | Retention, durability, access control |
| **Tracing** | Relationships across operations | Trace/span IDs, context propagation |
| **Timing/metrics** | Volume, latency, error rates | Counters, histograms, label cardinality |
| **Authorization** | Allow or deny operations | Verified principal, resource, fail-closed |
| **Retry** | Control execution attempts | Deadlines, budgets, idempotency |
| **Cache** | Reuse results | Keys, TTL, consistency, invalidation |
| **Transaction** | Consistent change boundaries | Begin, commit, rollback |
| **Exception mapping** | Uphold abstraction contracts | Types, causes, caller expectations |

### Logging and auditing are not synonymous

Logging may allow sampling, buffering, or best-effort delivery. Mandatory auditing may require durable persistence, accurate identities, and recording denied attempts too. Merging both simply because “both print events” risks dropping audit evidence on log errors or swallowing mandatory audit failures like auxiliary logs.

### Timing and tracing are not synonymous either

A trace span tracks duration, yet tracing also carries parent links and propagation across task boundaries; timing metrics typically aggregate durations using low-cardinality labels. They may share a clock helper, while policy ownership differs.

### Validation, authorization, and business logic

Validation checks input well-formedness; authorization checks permissions; business logic decides whether an action is valid per domain rules. Merging all three inside one aspect blurs “bad input” with “unauthorized” or pulls domain logic out of domain services.

## 4. Pointcuts and advice serve one responsibility together

An aspect typically bundles:

```text
             Concern contract
                   |
          +--------+--------+
          |                 |
       Pointcut            Advice
     Select where?     Perform what?
          |                 |
          +--------+--------+
                   |
                 Aspect
```

**Pointcuts** must select the **exact join-point set** for the concern. **Advice** handles only behavior within that concern's contract.

A `TimingAspect` may match request-handling methods; its advice captures a local timestamp, forwards to the target, and records elapsed duration. It need not decide whether the request is authorized or retried.

An `AuditAspect` may select sensitive create/update/delete operations; its advice builds schema-compliant audit events. It need not count every method execution for performance.

### One concern may combine multiple named pointcuts

```text
mutationOperation =
      createOperation
  OR  updateOperation
  OR  deleteOperation
```

If all belong to the same audit contract, they can form one composite audit pointcut. **The number of pointcuts is not a measure of how many responsibilities an aspect has.**

## 5. Designing from real reasons to change

Test three new requirements:

- “Add a sensitive-data filter to audit events.”
- “Change histogram buckets and latency units.”
- “Adjust backoff delays when a dependency times out.”

If all three force edits to one `CrossCuttingAspect`, that aspect likely bundles unrelated policies.

When separated:

```text
Audit change  -> AuditAspect / AuditRecorder / AuditPolicy
Metric change -> TimingAspect / MetricsRegistry
Retry change  -> RetryAspect / RetryPolicy
```

Each concern has its own tests and owners. Aspects **must still be tested in composition**, yet one policy's code need not contain another policy's logic.

### Different reasons to change can coincide in time

A single release may require updating both audits and metrics. Simultaneous scheduling **does not prove they are one responsibility**. Ask whether they change together due to one unified contract or merely happened to be requested in the same sprint.

## 6. Aspect cohesion and coupling

**High cohesion**: the aspect's pointcut, advice, state, event model, and dependencies all serve one concern.

**Low coupling**: changing internals of concern A does not require understanding or modifying concern B's implementation.

Signs of good cohesion:

- Advice has a concise, describable purpose.
- Helpers directly support one contract.
- Field names reflect state owned by that concern.
- Behavior can be tested with fake dependencies.
- Exception and failure policies are explicit.

Signs of poor coupling:

- One around advice full of `if (featureEnabled)` checks across unrelated domains.
- A shared `currentRequestId` field written by both audit and timing.
- One helper acting as logger, retry policy, and exception translator.
- Multiple module owners frequently editing the same class.
- Unable to test the timer without an audit database.

**A small aspect can still have low cohesion; a long aspect can still have high cohesion** if every line serves one contract.

## 7. Separating aspects does not remove interaction ordering

Suppose a method receives:

```text
Caller
  |
  AuthorizationAspect
    |
    AuditAspect
      |
      TimingAspect
        |
        Business Method
```

This is **one precedence example**, not a mandatory rule.

**Authorization outside Audit:** if authorization rejects before `proceed`, inner Audit may never see the denied attempt.

**Audit outside Authorization:** can record denied attempts too, if the audit contract requires it.

**Retry outside Timing:** each attempt runs an inner `TimingAspect`, measuring per-attempt metrics.

**Timing outside Retry:** duration includes all attempts and backoffs.

**Mapping inside Retry:** retry sees mapped exceptions rather than raw dependency errors.

**Transaction inside Retry:** each attempt can open its own transaction. Reversing order alters semantics.

Separating concerns clarifies ownership, yet **ordering remains a vital inter-aspect contract**.

## 8. A GodAspect is not fixed merely by extracting private methods

Consider pseudocode:

```text
around everyMethod:
    checkPermission()
    readCache()
    startTimer()
    beginTransaction()
    retry(...)
    audit(...)
    updateCache()
    endTimer()
    translateException()
```

Splitting this into ten private methods while leaving **one aspect owning all policies and state** barely improves SRP.

A sounder refactor:

1. Identify each concern and its failure policy.
2. Identify join points and required coverage.
3. Separate advice and state by concern.
4. Use interfaces for recording/config dependencies.
5. Configure/document necessary precedence.
6. Verify outcomes, target execution counts, and side effects after refactoring.

Cleaner-looking source code is not enough; verify **runtime behavior remains accurate**.

## 9. Runnable Java 17+ example: two aspects, two responsibilities

Below is a standalone Java SE program using **Java Dynamic Proxy** to simulate interceptor composition:

- **`AuditAspect`:** selects only `transfer` and records three events: request, success, or failure.
- **`TimingAspect`:** observes every call through the proxy, measures duration, and increments shared metrics.
- **`LedgerImpl`:** contains only business logic, unaware of either aspect.
- **`Metrics`:** holds thread-safe aggregate counters via `LongAdder`.
- Two proxies are nested **Audit outside, Timing inside**, so `transfer` gets both auditing and timing.

Audit output in the demo **never prints private references**. The demo teaches responsibility and ordering only, without implementing a production-grade durable audit sink.

### 9.1. File `AspectResponsibilityDemo.java`

```java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.util.concurrent.atomic.LongAdder;

public class AspectResponsibilityDemo {
    interface Ledger {
        String transfer(String privateReference, int units);
        int balance();
    }

    static final class LedgerImpl implements Ledger {
        @Override
        public String transfer(String privateReference, int units) {
            // Do not print privateReference to output.
            System.out.println("ledger.transfer");
            if (units <= 0) {
                throw new IllegalArgumentException(
                        "units must be positive");
            }
            return "receipt:" + units;
        }

        @Override
        public int balance() {
            System.out.println("ledger.balance");
            return 100;
        }
    }

    static final class Metrics {
        final LongAdder calls = new LongAdder();
        final LongAdder failures = new LongAdder();
        final LongAdder totalNanos = new LongAdder();
    }

    static Object invoke(
            Ledger target, Method method, Object[] arguments)
            throws Throwable {
        try {
            return method.invoke(target, arguments);
        } catch (InvocationTargetException wrapped) {
            throw wrapped.getCause();
        }
    }

    static Ledger proxy(
            Ledger target,
            java.lang.reflect.InvocationHandler handler) {
        return (Ledger) Proxy.newProxyInstance(
                Ledger.class.getClassLoader(),
                new Class<?>[]{Ledger.class},
                handler);
    }

    // Single responsibility: measure timing and outcomes.
    static final class TimingAspect {
        private final Metrics metrics;

        TimingAspect(Metrics metrics) {
            this.metrics = metrics;
        }

        Ledger wrap(Ledger target) {
            return proxy(target, (p, method, args) -> {
                String operation = method.getName();
                long started = System.nanoTime();
                System.out.println("timing.start " + operation);

                try {
                    Object result = invoke(target, method, args);
                    System.out.println("timing.success " + operation);
                    return result;
                } catch (Throwable original) {
                    metrics.failures.increment();
                    System.out.println(
                            "timing.failure " + operation + " "
                            + original.getClass().getSimpleName());
                    throw original;
                } finally {
                    metrics.calls.increment();
                    metrics.totalNanos.add(
                            System.nanoTime() - started);
                    System.out.println("timing.end " + operation);
                }
            });
        }
    }

    // Single responsibility: audit selected operations.
    static final class AuditAspect {
        Ledger wrap(Ledger target) {
            return proxy(target, (p, method, args) -> {
                boolean auditable =
                        "transfer".equals(method.getName())
                        && method.getParameterCount() == 2;

                if (!auditable) {
                    return invoke(target, method, args);
                }

                System.out.println("audit.request transfer");
                try {
                    Object result = invoke(target, method, args);
                    System.out.println("audit.success transfer");
                    return result;
                } catch (Throwable original) {
                    System.out.println(
                            "audit.failure transfer "
                            + original.getClass().getSimpleName());
                    throw original;
                }
            });
        }
    }

    public static void main(String[] args) {
        Metrics metrics = new Metrics();
        Ledger business = new LedgerImpl();

        Ledger timed = new TimingAspect(metrics).wrap(business);
        Ledger observed = new AuditAspect().wrap(timed);

        System.out.println("== successful transfer ==");
        System.out.println("caller "
                + observed.transfer("private-reference", 5));

        System.out.println("== read balance ==");
        System.out.println("caller balance=" + observed.balance());

        System.out.println("== failed transfer ==");
        try {
            observed.transfer("private-reference", -2);
        } catch (IllegalArgumentException error) {
            System.out.println("caller error " + error.getMessage());
        }

        System.out.println("metrics calls=" + metrics.calls.sum()
                + " failures=" + metrics.failures.sum());
    }
}
```

### 9.2. Compile and run commands

Use JDK 17+ and save with the exact filename `AspectResponsibilityDemo.java`:

```bash
javac --release 17 -encoding UTF-8 AspectResponsibilityDemo.java
java AspectResponsibilityDemo
```

**Standard output** (nanosecond durations vary by environment and are not printed in the example):

```text
== successful transfer ==
audit.request transfer
timing.start transfer
ledger.transfer
timing.success transfer
timing.end transfer
audit.success transfer
caller receipt:5
== read balance ==
timing.start balance
ledger.balance
timing.success balance
timing.end balance
caller balance=100
== failed transfer ==
audit.request transfer
timing.start transfer
ledger.transfer
timing.failure transfer IllegalArgumentException
timing.end transfer
audit.failure transfer IllegalArgumentException
caller error units must be positive
metrics calls=3 failures=1
```

### 9.3. Why is `transfer` both audited and timed?

`observed` is the Audit proxy. It receives `transfer`, the selector returns true, and it prints `audit.request`. Audit invokes `timed`, the Timing proxy, so Timing captures a local `started` and prints `timing.start`. The target returns a receipt; Timing prints success/end first, and Audit prints success afterward.

Each component knows **just enough for its own responsibility**:

- Audit knows the selected operation, not metrics histograms.
- Timing knows method start/end, never storing raw private references.
- Target knows business logic, importing no aspects.
- Shared `Metrics` accumulates aggregates without holding current request state.

### 9.4. Why does `balance` receive only timing?

`AuditAspect` selects only two-parameter `transfer`. `balance()` does not match, so the proxy forwards to its target (which is the Timing proxy) **without emitting audit events**. Timing still runs.

**Not matching a pointcut does not mean skipping the target.** The interceptor must still forward with exact return/exception contracts unless an explicit blocking policy exists.

### 9.5. When the target throws

`transfer` with `units=-2` throws `IllegalArgumentException`. The helper unwraps reflection's `InvocationTargetException` and rethrows the original cause. Timing logs failure and `finally`, Audit logs failure and rethrows. The caller receives message `units must be positive`.

**A single `Throwable` observed by two aspects is not two business failures.** Shared metrics increment failure count only once for that Timing invocation.

### 9.6. Why use a local timer and shared counters?

`started` belongs to **one advice invocation**, so it is a local variable. Storing `currentStart` in a singleton `TimingAspect` field would let concurrent or nested calls overwrite each other.

`calls`/`failures` track **aggregate totals**, so they share a lifecycle and use `LongAdder` appropriately. Note that `LongAdder.sum()` is not an atomic snapshot during active concurrent updates; in the demo all calls finish before printing.

### 9.7. Composition order is a contract

`Audit outside Timing` produces events:

```text
audit.request
  timing.start
    ledger.transfer
  timing.end
audit.success / audit.failure
```

Reversing the proxies causes timing to measure audit overhead as well. Never assume two aspects are completely runtime-independent just because their source files are separate.

### 9.8. Limitations of the demo

- Java Dynamic Proxy intercepts only invocations passing through interface proxies.
- Raw target calls or target self-invocations bypass wrappers.
- `matches` here is an in-handler condition, not a pointcut DSL or weaver.
- `System.out.println` is neither durable auditing nor compliance-grade.
- The demo implements no auth, retries, transactions, or async completion.
- `Object` methods (`toString`, `equals`, `hashCode`) on proxies may need dedicated handling if used.
- Failures from real metric sinks or audit recorders require policies; the demo only prints to stdout and increments counters.
- Compilation/execution results verify structure and ordering **within this mechanism**, not every AOP runtime.

## 10. Concerns applying to the same join point do not share ownership

A `transfer` API may require:

1. Authorization before mutation.
2. Auditing request/outcome.
3. Timing.
4. Transactions.
5. Retrying an internal dependency if needed.
6. Exception translation at a public boundary.

All relate to `transfer`, yet each concern has a **distinct owner**. A **composition root** can configure the chain while each aspect owns only its own logic.

### An illustrative order

```text
API boundary
  -> AuthAspect
     -> AuditAspect
        -> TimingAspect
           -> TransactionAspect
              -> Target
```

Do not claim this exact order fits every business need. If Audit sits inside Auth, denied attempts may go unrecorded; if outside Auth, it records denied attempts too. If transactions sit outside timing, metrics include commit; if inside, duration differs.

**Ordering is a business/operational requirement**, not merely an aesthetic arrangement.

## 11. Aspect scope determines correctness

Even a small aspect with a wrong pointcut is dangerous. For instance, an `AuthorizationAspect` matching `delete` while missing overload `delete(String,boolean)` leaves a bypass open.

Check these factors:

- **Join-point kind:** call or execution?
- **Method signature:** name, overloads, return, parameter types.
- **Target type:** interface, implementation, subclass, bridge method.
- **Metadata:** annotations on interfaces vs. implementation methods.
- **Argument binding:** nulls, subtypes, primitives/boxing, varargs.
- **Dynamic control flow:** does it require `cflow` or request-context filtering?
- **Interception coverage:** are classes/methods woven or must callers use proxies?
- **Self-invocation:** do internal `this` calls bypass?
- **Async:** at which boundary are worker/callback executions instrumented?
- **Runtime classloaders/modules:** are they inside weaving scope?

**Pointcuts are part of the concern's contract**, not an incidental filter.

### Security cannot rely on a bypassable proxy path

If authorization is mandatory, ensure all untrusted entry points are protected; having a proxy wrapper alone does not prove nobody holds a raw target reference. Defense-in-depth at trusted boundaries may be necessary.

## 12. One aspect may have multiple hooks while keeping one responsibility

A `TraceContextAspect` may:

- On entry: extract/set trace context.
- Before `proceed`: open a span.
- When target throws: attach failure status.
- In `finally`: close scope/restore context.
- For async callbacks: propagate context through a lifecycle-managed carrier.

Despite multiple hooks, it has one concern: **managing trace scope**. Distinguish **multi-step execution within one concern** from **mixing independent concerns**.

Likewise, `AuditAspect` may select create/update/delete operations using one event schema. Having three pointcuts does not make it three responsibilities if the audit policy is unified.

## 13. Helpers and dependencies: separate implementation details while keeping ownership

An aspect should not hardcode all I/O internally. You can structure it as:

```text
AuditAspect
    |
    +--> AuditRecorder (interface)
            |
            +--> DurableRecorder
            +--> TestRecorder
```

`AuditAspect` decides **when to create events**. The recorder decides **how to persist events** per audit contract. Unit tests can mock or fake the recorder.

`TimingAspect` can use a `Clock` abstraction and `MetricRecorder`. `RetryAspect` can use `RetryPolicy` and scheduler/backoff helpers.

**Do not turn shared helpers into a `GodService`**: a helper persisting audits, deciding permissions, and managing transactions merely recreates coupling under another name.

### Shared mutable helpers can still break

Even if two aspects are separate classes, both writing to a singleton helper holding `currentId` still race. Class-level SRP alone does not fix deep ownership or correlation flaws in the object graph.

## 14. State and lifecycle must match responsibility

| Data | Common proper owner | Unsafe default |
| --- | --- | --- |
| Method start time | Invocation-local in `TimingAspect` | Shared `start` field |
| Attempt count | Single retry operation | Singleton `currentAttempt` field |
| Trace ID | Properly propagated request/task context | Aspect-global `currentTraceId` |
| Total calls | Shared metrics recorder | Local counter discarded after call |
| Audit policy | Immutable config snapshot | Mutable config mutated mid-call |
| Target metadata cache | Thread-safe shared cache with proper keys | Unbounded map ignoring loaders |
| Current `Throwable` | Advice invocation-local | Shared `lastError` field |
| Audit write queue | `AuditRecorder` with concurrency contract | Request objects retained indefinitely on aspect |

### Reentrancy does not require multiple threads

If advice invokes a helper that hits a join point also matched by instrumentation, advice can re-enter on **the exact same thread**. A shared `currentId` field still gets overwritten. Simple `volatile` or `synchronized` setters/getters do not make it per-invocation state.

The solution is usually **local variables**, invocation contexts, or properly scoped stacks — never a single shared slot.

## 15. Each concern's failure policy must be independent

What happens when the concern itself fails?

**Timing metric sink fails:** many systems do not want auxiliary metrics failures to fail business operations. Still, log operational errors appropriately instead of swallowing severe `Throwable`s indiscriminately.

**Mandatory audit fails:** may require fail-closed behavior, or durable recording prior to commit. This is a dedicated compliance contract.

**Authorization policy fails to load:** never default to “allow” on infrastructure failures.

**Retry fails:** distinguish transient vs. permanent, deadlines, cancellation, and idempotency; retries are not automatically safe recovery.

**Exception translation:** map only at abstraction boundaries, preserving `cause` and declared checked/unchecked contracts.

A catch-all `catch (Exception e) { return null; }` in a monolithic aspect breaks all of these contracts at once.

## 16. `finally`, exceptions, and return contracts

Observational advice should by default **preserve target return values and `Throwable`s**. Example timing:

```java
// Around-advice pseudocode, not standard Java SE API.
long start = System.nanoTime();
try {
    return proceed();
} finally {
    recordDuration(System.nanoTime() - start);
}
```

If `recordDuration` throws, callers may see a metric error instead of the target exception. `TimingAspect`'s policy must handle that cleanly.

Because `AuditAspect` might require durable persistence before allowing completion, differing failure policies are **a compelling reason to separate concerns**.

### After-throwing differs from around

After-throwing advice observes `Throwable`s without necessarily being permitted to convert failures into return values. Around advice controls `proceed`, returns, and throws where supported by the engine. Pick the advice kind matching responsibility rather than expecting an observational hook to arbitrarily alter outcomes.

### Checked exceptions must uphold contracts

Proxy/interface methods have declared checked exceptions. If a handler throws an undeclared checked `Throwable`, Java Dynamic Proxy wraps it in `UndeclaredThrowableException`. A timing-only aspect must not wrap exceptions unexpectedly and break caller expectations.

## 17. Async boundaries must be distinguished by responsibility

A method returning `CompletableFuture<T>` may return an incomplete future. If `TimingAspect` stops at method return, it measures **submission latency**, not **operation completion latency**.

```text
t0: method starts
t1: returns future
t2: future completes

submissionDuration = t1 - t0
completionDuration = t2 - t0
```

A timing concern wanting end-to-end duration may need stage/callback instrumentation and per-operation context.

`AuditAspect` may need events when an operation truly commits rather than when a future object is allocated. `TracingAspect` needs context propagation across executors. `AuthorizationAspect` may need checks at the side-effect boundary if permissions can change.

**Different concerns define “operation completion” differently.** Never lump them into one after-returning advice calling everything success.

## 18. How are pointcuts and behaviors reused?

Several reuse patterns:

1. **Named pointcut composition:** combine predicates to define scope.
2. **Abstract aspect / abstract pointcut:** define shared advice, letting concrete aspects specialize pointcuts where supported.
3. **Selector strategy:** inject policies/selectors into interceptors.
4. **Recorder abstraction:** advice calls an interface whose implementations vary independently.
5. **Shared immutable config:** multiple invocations read one validated snapshot.

### Reuse by responsibility, not by syntax

Two aspects sharing a couple of `System.nanoTime()` lines need not inherit a `GodAspect`. They can share a `Clock` abstraction or small utility. When policies and scopes differ, keeping aspects separate is usually clearer.

Conversely, when two concrete audit scopes share identical behavior and failure policy, an abstract pointcut is a sensible extension point to avoid duplicating advice — though it still does not solve weaving scope, ordering, or checked return contracts by itself.

## 19. Configuration and runtime changes

`TimingAspect` can accept an immutable policy:

```java
// Illustrative Java 17+ data holder.
record TimingPolicy(String revision, boolean enabled) { }
```

If multiple config fields require hot reloading, an `AtomicReference<TimingPolicy>` or `volatile` snapshot reference can publish a complete immutable object atomically. Each invocation can grab one snapshot and keep it throughout to avoid mixing versions across before/after.

`AuditAspect` has its own schema/retention policy; `RetryAspect` has its own budget/backoff policy. **Never use one unowned global mutable map** updated by all aspects together.

### Freshness differs from consistency

Snapshot-at-entry gives strong consistency within an invocation, whereas authorization or token revocation may require fresh permission checks right at the security boundary. Never turn a convenient config rule into an unconditional security rule.

## 20. Performance and the risk of overly broad aspects

A `GodAspect` matching every method adds overhead:

- Per-call dynamic pointcut evaluation.
- Argument binding and context allocation.
- Metric/log events on hot methods.
- Unintended retries and exception wrapping.
- Recursive interception, log storms, and stack growth.
- Sink contention and memory retention.

Separating aspects enables precise scopes, though **advice layering may grow** when multiple aspects match one join point.

Never optimize by skipping mandatory security or audit checks; consider sampling only for permitted observability. Measure performance under realistic workloads, verifying target execution counts, advice activations, and event volume.

### Logging helpers intercepting themselves

If a pointcut matches the audit sink too, `AuditAspect → AuditRecorder.record` re-triggers the audit aspect, causing recursion. Use **explicit scopes/exclusions** or properly contracted guards. A naive global guard must never disable authorization on nested business operations.

## 21. Testing individual aspects and composition separately

### 21.1. Unit-testing pointcuts

- In-scope methods are selected.
- Out-of-scope methods are excluded.
- Overloads, nulls, type erasure, and annotation metadata behave properly.
- Dynamic argument-value selection is never wrongly cached by method name.
- Raw vs. proxy routes are distinguished.

### 21.2. Unit-testing advice

- Callers receive exact return values.
- Original `Throwable` is preserved when the concern only observes.
- Per-invocation state never leaks across concurrent/nested calls.
- Recorder failures obey policy.
- Sensitive inputs never leak into logs.
- Cleanup executes on both return and throw.

### 21.3. Integration-testing composition

- Precedence across two aspects is accurate.
- Target success is observed in exact order.
- One `Throwable` does not turn into multiple fake business failures.
- Auditing is not skipped by caching or authorization when mandatory.
- Retry counts and transaction boundaries are correct.
- Async completion is distinguished from method return.
- All mandatory target executions are actually instrumented.

### 21.4. Caller-side contract tests

Do not verify only that advice logged; verify **target execution counts, outputs, and caller-observed side effects**, including exception paths, self-invocation, worker callbacks, and class-loader boundaries.

## 22. Responsibility testing matrix

| Scenario | `AuditAspect` | `TimingAspect` | Expected outcome |
| --- | --- | --- | --- |
| Transfer succeeds | One success event | One call metric | Exact receipt |
| Balance succeeds | No mutation audit | One call metric | Exact balance |
| Transfer fails | One failure event | One failure metric | Original exception |
| Metric sink fails | Does not alter audit policy | Follows metrics failure policy | Does not mask target errors unexpectedly |
| Audit sink fails | Follows audit contract | Does not own audit failure | May fail-closed |
| Two concurrent calls | Isolated per-call events | Safe shared counters | No cross-talk |
| Nested execution | No shared current ID | Local start per invocation | Accurate scope unwind |
| Raw target bypass | Proxy may miss audit | Proxy may miss timing | Missing coverage detected |
| Outer cache hit | Risk of missing event | Depends on order | Contract tested |
| Authorization deny | Audited or not per order | Depends on order | No permission bypass |
| Retry three attempts | Attempt vs. operation defined | Duration unit defined | Exact target attempts |
| Pending Future | Audit outcome needs completion logic | Submission vs. completion differ | No premature success |
| Config reload | Uses right policy version | Consistent snapshot | No mixed versions |
| New method overload | Re-verify scope | Re-verify selection | No missed coverage |
| Sensitive references | Redacted / secrets omitted | Safe labels | No data leakage |

## 23. Process for refactoring an overloaded aspect

A controlled approach:

**Step 1 — Inventory:** list current advices, pointcuts, fields, dependencies, return/throw transformations, and side effects.

**Step 2 — Group by policy owner:** audit, timing, auth, retry, transactions, caching, error mapping.

**Step 3 — Write contracts per concern:** scope, failure policy, data ownership, timing/async semantics.

**Step 4 — Extract helpers:** recorder/clock/policy interfaces; remove shared mutable request state.

**Step 5 — Move per-call state to locals/invocation context:** eliminate singleton `currentId`, `start`, `attempt` fields.

**Step 6 — Separate advice and pointcuts:** each aspect selects only operations serving its concern.

**Step 7 — Design explicit precedence:** authorization, audit, retry, cache, timing, transaction, and mapping are never ordered arbitrarily.

**Step 8 — Run regression tests:** compare target call counts, outcomes, event counts, exception identities, and effect ordering.

**Step 9 — Check real coverage:** weaving vs. proxy, self-invocation, overloads, async, classloaders.

**Step 10 — Measure overhead and failure behavior:** check memory/log volume, audit durability, and metrics accuracy.

**Structural refactoring succeeds only when business semantics and concern contracts remain intact.**

## 24. Easily recognizable anti-patterns

1. **“An aspect should have only one advice.”** SRP is about responsibility.
2. **“Merging all cross-cutting code improves reuse.”** Mixing distinct policies creates coupling.
3. **“More aspects are always better.”** Excessively fragmented aspects complicate ordering.
4. **“Renaming `GodAspect` to `CommonAspect` fixes it.”** Does not change ownership.
5. **“Extracting private methods satisfies SRP.”** Policies still share one owner.
6. **“Same join point means same concern.”** Multiple aspects can match one method.
7. **“Loggers replace audits.”** Durability and audit semantics differ from logging.
8. **“Metric recording never fails.”** Sinks can throw too.
9. **“Audit recorder failures can always be ignored.”** Depends on compliance.
10. **“Retries can wrap any operation without idempotency.”** Can duplicate side effects.
11. **“Timing outside vs. inside retry are equivalent.”** Total vs. per-attempt duration differ.
12. **“Authorization inside cache still protects cache hits.”** Outer cache can skip `proceed`.
13. **“Matching method names alone suffices for pointcuts.”** Overloads, types, and bindings can differ.
14. **“A small aspect cannot have security bugs.”** Incomplete scope allows bypasses.
15. **“A shared `startNanos` field works with `volatile`.”** Wrong for per-invocation correlation.
16. **“`ThreadLocal` follows futures automatically.”** Async propagation must be explicit.
17. **“Two separate aspects have zero runtime coupling.”** Precedence and nested `proceed` couple them at runtime.
18. **“Returning a future means the task finished.”** Completion is a separate boundary.
19. **“Aspects suit orchestrating all business workflows.”** Keep domain workflows explicit where appropriate.
20. **“Logging-only aspects need no outcome tests.”** Logging failures can mask exceptions.
21. **“Annotating a method guarantees proxies see it.”** Metadata lookup and weaving scope require tests.
22. **“A helper with `currentRequest` is safe once aspects are split.”** Shared mutable helpers stay risky.
23. **“No logs means advice didn't run.”** Sampling or sink failures also affect output.
24. **“Failure event count equals business failure count.”** One `Throwable` can be observed by multiple layers.
25. **“Editing pointcuts doesn't affect behavior.”** Scope dictates where policies execute.
26. **“Java Dynamic Proxy matches every execution weaver.”** Coverage differs.
27. **“Unit-testing a helper proves advice works.”** Needs integration through actual interception.
28. **“Large aspects are always wrong.”** Cohesion and ownership are the criteria.
29. **“Small aspects are always right.”** One short method can mix two independent policies.
30. **“Security only needs partial instrumentation.”** Verify full boundaries per contract.

## 25. Pre-design checklist before adding an aspect

### Responsibility

- Is there a clear single-sentence concern description?
- Is there one primary policy owner?
- What is its independent reason to change?
- Do all behaviors in the aspect share the same failure contract?

### Pointcut and coverage

- Are call vs. execution join points chosen accurately?
- Are overloads, inheritance, self-invocation, and async workers missed?
- Could it accidentally match the aspect's own helpers or recorders?
- Are both proxy paths and bypass paths checked if required by contract?

### Advice and outcomes

- Is the return value preserved on success?
- Is the original `Throwable`/cause preserved on failure where needed?
- With retries, caching, or authorization, is the `proceed` call count exact?
- Is there an explicit policy when recorders/metrics/helpers fail?

### State and lifecycle

- Is per-invocation state kept local or in proper context?
- Do shared configs use immutable snapshots?
- Are shared counters/caches thread-safe with proper lifecycles?
- Is context across executors captured, restored, and removed?

### Composition

- Has ordering with other aspects been decided?
- How are denied or cached attempts audited?
- Does timing measure total operations or individual attempts?
- Are transactions and retries ordered correctly?

### Verification

- Are there unit tests for selectors and advice?
- Are there integration tests on real runtime interception?
- Are there caller and side-effect contract tests?
- Are concurrency, reentrancy, error paths, and async completion tested?

## 26. Practice exercises

1. Compile and run `AspectResponsibilityDemo.java`, verifying stdout.
2. Why does `balance()` run only `TimingAspect`?
3. Swap the order of the two proxies and predict the event sequence for `transfer`.
4. Add `refund`; when should it be audited alongside `transfer`?
5. Overload `transfer` and verify why matching by method name alone is often insufficient.
6. Call the raw target directly instead of the wrapper; observe which advice skips.
7. Turn `started` into a shared field and run nested/concurrent calls; explain correlation corruption.
8. Add a fake `AuditRecorder` and test both recorder success and recorder failure.
9. Propose a policy when audit must fail-closed while timing metrics stay best-effort.
10. Add an `AuthorizationAspect` rejecting transfers; place it inside vs. outside `AuditAspect` and inspect denied events.
11. Add a `RetryAspect` retrying only transient errors; compare durations with Timing inside vs. outside Retry.
12. Add cache advice that can skip `proceed`; analyze audit coverage on cache hits.
13. Write a contract test ensuring `LedgerImpl` return values and exceptions are unaltered by both aspects.
14. Write a test verifying one `Throwable` is observed by both audit and timing while the caller still sees one business failure.
15. Split a `GodAspect` into separate concerns, listing each class's reason to change.
16. Design a pointcut that avoids matching its own `AuditRecorder`.
17. Identify which fields can be recorded in audit events without leaking raw references.
18. Write an integration test for method overloads and callback workers to catch missed scopes.
19. For a method returning a pending `CompletableFuture`, how do return-time timing and completion-time timing differ?
20. Propose a shared `Clock` helper usable by multiple concerns without holding request state.
21. Create an immutable `TimingPolicy` with a revision; reload mid-call and identify which version applies.
22. Design a regression matrix for changing precedence across authorization, audit, timing, and transactions.
23. Create an aspect with multiple advices yet one policy owner; explain why it satisfies SRP.
24. Create an aspect with one advice mixing caching and auth; explain why it violates SRP.
25. Build an aspect review checklist covering: **what, where, state owner, failure policy, precedence, verification**.

**Self-check:** Why can an aspect have multiple advices yet one responsibility? How does auditing differ from logging? Why must separated aspects still manage precedence? Does timestamp state belong to invocations or singletons? Why can one failure be logged twice while remaining a single business failure? Does a small aspect with the wrong pointcut satisfy SRP? When should business logic remain explicit rather than moved into aspects?

## Conclusion

**Encapsulating aspects around a single clear responsibility** turns AOP into a genuine modularization tool rather than merely relocating duplicated code. A sound aspect aligns **goal, pointcut, advice behavior, data ownership, and failure policy**; it may hold multiple advices if they serve one contract.

Separating audit, timing, authorization, retry, and independent concerns reduces coupling, increases cohesion, and simplifies testing, yet **never removes the obligation to verify advice ordering, interception boundaries, exception handling, and async semantics**. The target is not more or fewer aspects, but ensuring every concern **can be understood, changed, tested, and operated independently**, while interacting predictably when applied together at a join point.
