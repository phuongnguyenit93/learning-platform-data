# Parameterizing Policy Instead of Duplicating Advice in AOP

## 1. The problem: one mechanism, multiple policy variants

In **Aspect-Oriented Programming (AOP)**, an **aspect** modularizes a cross-cutting concern using a **pointcut** (a rule selecting join points) and **advice** (additional behavior at the selected point). Common concerns such as logging, permission checks, performance monitoring, retries, auditing, rate limiting, or input validation often require small variations per operation group.

For example, the same call-recording mechanism:

- For create operations: log start, success, and failure.
- For delete operations: enforce audit logging, while hiding sensitive payloads.
- For read operations: track only a small percentage or log nothing.
- For internal computation operations: log only critical errors.
- For operations carrying sensitive data: log only the operation name and permitted error code, never printing secrets.

The naive approach is copying the entire advice:

~~~text
Aspect_AuditCreate:
    before create -> log
    after create -> log success
    on error -> log failure

Aspect_AuditDelete:
    before delete -> log
    after delete -> log success
    on error -> log failure

Aspect_AuditUpdate:
    before update -> log
    after update -> log success
    on error -> log failure
~~~

Three nearly identical blocks easily lead to:

1. **Uneven changes:** fixing exception handling in Create while forgetting Delete.
2. **Hidden divergence:** one copy omits a shared redaction rule.
3. **Duplicated tests:** testing the same logic in multiple places.
4. **Hard-to-manage precedence:** multiple aspects intercepting one join point can emit duplicate logs.
5. **Increased coupling:** advice implementation details and business policies become mixed together.
6. **Security risks:** one copied advice may log sensitive data non-compliantly.

The architectural solution is **policy parameterization**: keep a reusable interception mechanism, while expressing points of variation via **Policy/Strategy/Configuration** with an explicit contract.

~~~text
               Join point / operation
                        |
                        v
                Reusable advice engine
                    /         \
                   /           \
       Policy for CREATE     Policy for DELETE
        audit + redact       audit + fail-closed
                   \           /
                    \         /
                 Same around skeleton
~~~

**Core idea:** Do not turn every difference into a new advice. When variants differ only in **operation selection rules, logged fields, thresholds, decisions, or formatting**, move them into configuration/policies. When they differ in **control-flow contracts or semantics**, consider separate mechanisms/advice instead of stuffing everything into a pile of flags.

This article presents general basic and advanced AOP; the Java 17 examples illustrate around-advice composition without requiring any specific application framework or weaver.

## 2. Distinguishing mechanism from policy

**Mechanism:** the repeatable operation responsible for the interception lifecycle.

For example:

- Receive information about the selected join point.
- Call proceed the exact number of times required by the contract.
- Measure elapsed time or capture results/errors.
- Guarantee cleanup in finally.
- Consult a policy object to decide how to handle events.
- Preserve exception propagation and result types.
- Provide well-ordered before/after hooks.

**Policy:** decisions that vary across contexts:

- Which operations are observed?
- Which success/failure events must be recorded?
- Should messages, errors, or payloads be redacted?
- Which latency threshold triggers reporting?
- Can this error be retried, and how many times?
- Who is allowed to proceed with execution?
- Fail-open or fail-closed when a dependency fails?
- When must audit records be durable?

A guiding principle:

~~~text
Mechanism knows HOW to run safely.
Policy decides WHEN and UNDER WHICH RULES to run.
~~~

However, the boundary is not absolute: mechanisms may need hooks supporting multiple policies, and policies should not drive actions that break fundamental invariants.

### 2.1. Template Method / Strategy thinking

An **around advice** can provide the template:

~~~text
if policy.selects(joinPoint):
    policy.before(context)

try:
    result = proceed()
    policy.afterSuccess(context, result)
    return result
catch error:
    policy.afterFailure(context, error)
    rethrow original error
finally:
    policy.cleanup(context)
~~~

This is **pseudocode**, not standalone Java, and requires careful design of policy exception handling. It illustrates where behavior is fixed and where it varies.

**Strategy:** pass a decision policy object or function instead of rewriting the whole skeleton.

**Template:** unify the try/catch/finally/proceed lifecycle, preserving shared invariants.

**Configuration:** simple data such as operation sets, log levels, thresholds, and error lists can use immutable value objects.

### 2.2. When should you avoid parameterizing?

If one advice enforces **mandatory authorization** while another performs **best-effort telemetry**, they have different exception and lifecycle contracts. Combining them into a class with 20 boolean flags makes policies unreadable and creates invalid configuration states.

Do not trade three readable snippets for a “super advice” full of branches lacking shared invariants. **True reuse** reduces semantic duplication, not just line count.

## 3. First parameterization axis: join-point selection scope

There are at least two tiers:

1. **Pointcut selection:** the AOP engine selects candidate join points to advise, based on method/type/call/execution/annotation/runtime conditions where supported.
2. **Policy selection:** once inside the mechanism, policy decides whether and at what level to process a specific operation.

Example:

~~~text
Static candidate pointcut:
  public operations in a service boundary

Runtime policy:
  create -> AUDIT
  delete -> AUDIT
  read   -> NO-OP
~~~

A runtime operation filter does not **completely replace a pointcut**; it evaluates conditions only within the candidate region already intercepted.

### 3.1. Why narrow the static candidate set?

If the weaver intercepts millions of tiny helper calls only for the policy to return “do nothing”, checking overhead can still be substantial. Keep pointcuts narrow whenever static information expresses the requirement, then use policies for conditions that remain dynamic.

### 3.2. Dynamic pointcuts also have a role

Some policies require actor, args, target state, or dynamic control flow. Pointcuts or guards may then depend on runtime values. However, runtime checks have costs and can interact with asynchronous boundaries. Never treat a simple operation-name string filter as proof of complete **authorization** across all call paths.

### 3.3. Do not bind policies to ambiguous method names

Operation names can be overloaded, renamed, or reused. String-based mappings require clear contracts, validation, and tests. For critical APIs, use governed **operation identities**, type-safe metadata, or explicit mappings rather than relying on `Method.toString` and arbitrary naming schemes.

## 4. Second axis: deciding actions at lifecycle points

A reusable logging mechanism can separate:

| Stage | Shared mechanism | Policy decision |
|---|---|---|
| Entry | Receive event context | Log attempt? |
| Before proceed | Prepare trace / check | Which fields to log; sample? |
| Normal return | Receive result | Log success? Can result be inspected? |
| Exception | Receive error | Log failure? How to redact? |
| Finally | Restore context | Emit metrics? How to clean up resources? |
| Commit outcome | Separate boundary if transactional | Emit committed event? |
| Async completion | Callback/completion boundary | How is task success defined? |

The mechanism must preserve the order of **mandatory** steps, while policy decides what may vary.

### 4.1. “Do not log failure” differs from “swallow failure”

If a policy disables failure logging, **exceptions must still propagate** per the target/advice contract. A logging policy must not turn a business failure into an OK return unless the aspect is explicitly responsible for exception translation.

### 4.2. What does “log success” mean?

After-returning of a business method does not necessarily mean a transaction committed. If a **committed** event is required, observe the appropriate transaction boundary or use durable outbox/audit recording semantics; do not rename a policy field to pretend commit status is known.

## 5. Representing policy with immutable values

A sound policy is typically **immutable**, validated, and clearly named. Example:

~~~java
record Policy(
    String name,
    Set<String> operations,
    boolean logSuccess,
    boolean logFailure,
    boolean redactFailure
) {
    Policy {
        Objects.requireNonNull(name);
        Objects.requireNonNull(operations);
        if (name.isBlank()) {
            throw new IllegalArgumentException("blank-policy-name");
        }
        operations = Set.copyOf(operations);
    }
}
~~~

This is an illustrative Java snippet (imports are provided in the full program later). The compact constructor guards name/operations and copies `operations` into a set that cannot be mutated via external references.

**Key insight:** a Java record does not automatically guarantee deep immutability if a component holds a mutable object. With `Set.copyOf`, the collection component is locked down to an immutable set of Strings. If a policy holds a mutable collaborator, manage that collaborator's lifecycle and thread safety separately.

### 5.1. Policy IDs

Policy names/identifiers support auditing and diagnostics. An ID such as `AUDIT` or `TRACE` should have a governed meaning, never using unvalidated user input to select a privileged policy.

### 5.2. Validity constraints

Certain combinations must be rejected upon policy construction:

- A permission policy must not default to “allow all” when a policy is missing.
- Mandatory audit must not be accidentally disabled by a general logging flag.
- Mandatory redaction must not be arbitrarily disabled for sensitive data.
- Timeouts/retry counts must lie within valid ranges.
- Operation identifiers must not be null or contain garbage characters.
- Policy versions must have clear semantics for in-flight requests.

**Validation at the boundary** surfaces configuration errors early rather than only under live traffic.

## 6. When flags start exploding: move to more expressive types

A record with three booleans may fit a demo, yet 12 booleans produce a maze of confusing combinations.

For example:

~~~text
Policy(
  true, false, true, false, true, true, false, ...
)
~~~

Nobody can easily audit whether a given combination is permitted.

Replace them with meaningful choices:

~~~java
enum OutcomeMode {
    SUCCESS_ONLY, FAILURE_ONLY, BOTH, NONE
}

enum FailureDetailMode {
    REDACTED, ERROR_CLASS_ONLY
}
~~~

This is illustrative code, not a complete program. When multiple policy shapes are needed, use sealed hierarchies, strategy interfaces, or concern-specific value objects.

### 6.1. Separating policy data from policy behavior

A 200ms threshold, an operation list, or a `logLevel` enum is typically configuration data.

A policy deciding “should error X be retried with idempotency key Y?” can be a function/Strategy because it evaluates the exception, attempt count, and context.

Do not cram complex decisions into boolean flags solely to have a single config object.

## 7. Runnable Java 17: one around engine, two policies

The program below is **plain Java 17**, simulating reusable around advice via a method taking:

- An operation identifier.
- An immutable `Policy`.
- A continuation represented by `Callable`.
- Policy-driven printing for success/failure/exit.

Two concrete policies:

- **AUDIT:** selects `create` and `delete`, logs success/failure, redacts error details.
- **TRACE:** selects only `create`, logs success, does not log failure.

When both wrappers apply to `create`, output reveals **nested precedence**. When an operation is unselected by a policy, the mechanism calls the continuation **exactly once** without emitting events. When the continuation throws, policy decides whether to log, yet the exception is still rethrown.

**Important:** This is an around-chain simulation for learning policy parameterization, **not an implementation of a pointcut engine, transactions, security audit sinks, or compiler weaving**.

Create file **ParameterizedAdviceDemo.java**:

~~~java
import java.util.Objects;
import java.util.Set;
import java.util.concurrent.Callable;

public class ParameterizedAdviceDemo {
    record Policy(String name,
                  Set<String> operations,
                  boolean logSuccess,
                  boolean logFailure,
                  boolean redactFailure) {
        Policy {
            Objects.requireNonNull(name);
            Objects.requireNonNull(operations);
            if (name.isBlank()) {
                throw new IllegalArgumentException("blank-policy-name");
            }
            operations = Set.copyOf(operations);
        }
    }

    static String around(String operation, Policy policy,
                         Callable<String> proceed) throws Exception {
        if (!policy.operations().contains(operation)) {
            return proceed.call();
        }

        System.out.println("enter:" + policy.name() + ":" + operation);
        try {
            String result = proceed.call();
            if (policy.logSuccess()) {
                System.out.println("success:" + policy.name() + ":" + operation);
            }
            return result;
        } catch (Exception error) {
            if (policy.logFailure()) {
                String detail = policy.redactFailure()
                    ? "redacted" : error.getClass().getSimpleName();
                System.out.println("failure:" + policy.name() + ":" + detail);
            }
            throw error;
        } finally {
            System.out.println("exit:" + policy.name() + ":" + operation);
        }
    }

    @FunctionalInterface
    interface Scenario {
        String run() throws Exception;
    }

    static void test(String label, Scenario scenario) {
        System.out.println("=== " + label + " ===");
        try {
            System.out.println("result:" + scenario.run());
        } catch (Exception e) {
            System.out.println("caught:" + e.getClass().getSimpleName());
        }
    }

    public static void main(String[] args) {
        Policy audit = new Policy("AUDIT",
                Set.of("create", "delete"), true, true, true);
        Policy trace = new Policy("TRACE",
                Set.of("create"), true, false, false);

        test("create", () ->
                around("create", audit, () ->
                    around("create", trace, () -> "CREATED")));
        test("delete", () ->
                around("delete", audit, () ->
                    around("delete", trace, () -> "DELETED")));
        test("read", () ->
                around("read", audit, () ->
                    around("read", trace, () -> "READ")));
        test("error", () ->
                around("create", audit, () ->
                    around("create", trace, () -> {
                        throw new IllegalStateException("secret-disk-path");
                    })));
    }
}
~~~

Compile and run with JDK 17:

~~~bash
javac --release 17 ParameterizedAdviceDemo.java
java ParameterizedAdviceDemo
~~~

**Verified compiled/executed stdout:**

~~~text
=== create ===
enter:AUDIT:create
enter:TRACE:create
success:TRACE:create
exit:TRACE:create
success:AUDIT:create
exit:AUDIT:create
result:CREATED
=== delete ===
enter:AUDIT:delete
success:AUDIT:delete
exit:AUDIT:delete
result:DELETED
=== read ===
result:READ
=== error ===
enter:AUDIT:create
enter:TRACE:create
exit:TRACE:create
failure:AUDIT:redacted
exit:AUDIT:create
caught:IllegalStateException
~~~

### 7.1. One mechanism configured differently

There are no separate versions of the `around` method. Both AUDIT and TRACE use the **same skeleton**, while operation sets and flags vary behavior.

- Create: both policies are active.
- Delete: only AUDIT is active.
- Read: both policies skip logging yet proceed.
- Error: TRACE does not log failure; AUDIT logs redacted detail.

This demonstrates the clearest benefit of **policy parameterization**: catch/rethrow and cleanup logic are fixed in a single mechanism.

### 7.2. Sensitive error message is not printed

The business exception carries message `"secret-disk-path"`. AUDIT redacts it, printing only `failure:AUDIT:redacted`. `test()` prints only the exception class, not its message.

**However, this is minimal redaction on a single log line.** There is no guarantee the rest of the system avoids logging secrets in other loggers, stack-trace collectors, or diagnostic handlers. Real redaction requires auditing schema fields, access control, retention, exceptions, and structured logging.

### 7.3. TRACE skips failure logging, yet still throws

The `catch` block in `around` always rethrows the error after consulting logging policy. Thus the outer caller prints `caught:IllegalStateException`. Configuring `logFailure=false` **does not alter the business outcome**.

### 7.4. Finally runs from inside out

When `create` succeeds, TRACE's exit runs before AUDIT's exit. On error, TRACE's `finally` still runs and then AUDIT sees the exception. This illustrates precedence of **two nested wrappers**.

### 7.5. Why does the example use `Callable`?

`Callable<String>` models a continuation that may throw `Exception`, enabling a Java demo without a weaving tool. In real AOP, `proceed` has its own contract for return types, arguments, exception propagation, and invocation count.

### 7.6. Why is the demo not production-ready?

- `System.out` is not a durable audit sink.
- A string set of operations is not a type-safe pointcut.
- Lacks request context, data classification, or a policy registry.
- `catch(Exception)` does not catch all `Throwable`/`Error` types.
- No transaction commit semantics.
- Policy selection does not address authentication/authorization.
- Lacks runtime refresh, metrics, async propagation, or sampling.
- Does not handle logger failures altering the original exception in real logging tools.

The program proves **mechanism reusability**, not the correctness of a complete audit/security product.

## 8. Separating mechanism from concern-specific semantics

Both logging advice and retry advice can use around advice, yet **you should not add a `retryCount` parameter to a logging engine to silently retry targets**.

For example, retry has the contract:

~~~text
around retry:
    for attempt in 1..maxAttempts:
        try:
            return proceed()
        catch retriableError:
            decide delay/backoff
    throw lastError
~~~

By contrast, logging has the contract:

~~~text
around logging:
    record attempt
    try:
        result = proceed()
        record completion
        return result
    catch error:
        record failure
        rethrow
~~~

Merging them into one flag-heavy advice easily turns one request into multiple executions or masks exceptions contrary to policy.

A better option is **a generic around template for instrumentation** paired with **concern-specific Strategy policies**, while Retry/Transaction/Security keep clear boundaries.

## 9. Designing policy interfaces instead of copying advice

When decision logic involves more than a few values:

~~~java
interface EventPolicy {
    boolean selects(OperationContext context);
    Event toSuccessEvent(OperationContext context, Object result);
    Event toFailureEvent(OperationContext context, Throwable error);
}
~~~

This is illustrative code; `OperationContext` and `Event` must be defined.

Reusable advice simply calls the policy at the appropriate stage. Concrete policies may be:

- `SecurityAuditPolicy`.
- `PerformanceEventPolicy`.
- `BusinessOperationTracePolicy`.

However, **not every `EventPolicy` implementation provides the same durability guarantees**. The mechanism must specify the event sink, failure policy, thread safety, and versioning.

### 9.1. Should each policy be a separate class?

If differences are purely data, creating configured immutable instances usually suffices. If differences are algorithmic (e.g., percentile-based thresholds or multi-rule exception classifiers), separate classes/Strategies can be clearer.

Distinguish **behavior reuse** from **data-shape reuse** to avoid both code duplication and giant switch statements.

### 9.2. Function parameters

Java can pass `Predicate`, `Function`, `BiPredicate`, or custom functional interfaces to configure policies. When policies must be audited, versioned, or serialized, named classes/records are easier to track than anonymous lambdas.

Do not serialize arbitrary lambdas just to persist policies; a declarative policy schema is easier to govern and validate.

## 10. Distinguishing reusable pointcuts from reusable advice

Some AOP languages provide **named pointcuts**, **abstract pointcuts**, or **abstract aspects** to separate where matching occurs from what behavior applies.

Architecturally:

~~~text
Abstract mechanism:
    around(selectedOperations):
        common intercept logic

Concrete binding A:
    selectedOperations = calls for billing
    policy = billingAudit

Concrete binding B:
    selectedOperations = calls for inventory
    policy = inventoryAudit
~~~

This is pseudocode illustrating design, not valid syntax across all AOP languages.

### 10.1. Named pointcuts

A named pointcut avoids repeating a long expression across multiple advices. However, duplicated pointcuts and duplicated advice bodies are **two distinct problems**:

- Named pointcuts reduce repetition of join-point selection rules.
- Shared advice mechanisms/policy Strategies reduce repetition of return/error/cleanup handling.

### 10.2. Abstract aspects or templates

An abstract aspect can define the skeleton while concrete aspects choose pointcuts or policies within language limits. Details such as method overriding, generics, and context binding vary across engines.

Do not assume every AOP language overrides pointcuts like Java method overriding; verify tool semantics before real use.

### 10.3. One aspect or multiple aspect instances?

A reusable mechanism does not necessarily have only one aspect instance. If the engine instantiates aspects per-target or per-flow, each instance can hold its own policy/config. Conversely, a shared aspect instance can safely use the same immutable `Policy` across threads.

**Immutable policy objects** prevent configuration races, though they do not guarantee the target or sink is thread-safe.

## 11. Context should be an explicit input

Policies sometimes need:

- Operation ID.
- Authenticated actor/tenant.
- Method metadata.
- Target identity.
- Result category.
- Exception class.
- Correlation/request ID.
- Attempt number.
- Elapsed time.
- Policy version.

Package them into a context object with a clear contract:

~~~java
record OperationContext(
    String operation,
    String correlationId,
    String actorId,
    int attempt
) {}
~~~

This is an illustrative snippet, not an actor authentication implementation. Include only data needed by policies; do not turn context into a global mutable bag.

### 11.1. Trusted vs. untrusted information

A client-sent request parameter like `"role=admin"` is not automatically an authenticated actor role. Security policies require context from trusted sources, resource-level authorization checks, and enforcement prior to unauthorized side effects.

Parameterizing security via a caller-controlled `"allowed"` boolean **hands authorization decisions to an untrusted party**.

### 11.2. Capturing an immutable snapshot

If a policy needs consistent actor, tenant, and policy version throughout an operation, capture an immutable snapshot at the appropriate boundary. Reading mutable global fields at multiple stages can yield inconsistent decisions within the same invocation.

## 12. Policy lookup: static, per-operation, or per-invocation?

Several ways exist to resolve policies:

| Approach | Characteristics | Risks |
|---|---|---|
| Inject fixed immutable `Policy` | Easy to test, no per-call lookup | Hard to change at runtime if needed |
| Immutable map `operation → Policy` | Key-based selection, clear configuration | Wrong key mapping or missing policy |
| Versioned registry | Supports policy reload | Which version do in-flight invocations use? |
| Context-based policy function | Flexible by actor/operation | Needs threat modeling and purity |
| Annotation/metadata mapping | Easy attachment to types/methods | Reflection, caching, and class loader management |
| Remote policy service | Centralized rule updates | Network, timeouts, failure semantics |

Each call must specify **when the policy is resolved**, whether it can change between before and after, and what exceptions arise from policy lookup.

### 12.1. Missing policy: fail-open or fail-closed?

- Best-effort logging missing config may fall back to a conservative default per operational policy.
- Mandatory authorization or audit missing config may require **fail-closed**.
- A failing registry must never silently turn “no policy” into “allow” for sensitive operations.

Default policy is a **business/security decision**, not merely technical.

### 12.2. Policy version for tracing

Record policy ID/version when auditing requires it. When investigating two requests handled differently, knowing which rule versions each invocation used often matters more than knowing just the method name.

## 13. Dynamic reload and consistency within an invocation

If an application wants to change policies without restarting, a registry can hold a **volatile reference to an immutable `PolicySet`**:

~~~text
PolicySet version 5
    |
reload creates a NEW immutable PolicySet version 6
    |
publish new reference atomically
~~~

Around advice can capture the snapshot on entry and use it across before/success/failure/finally.

If each hook re-reads the latest registry, an invocation could see:

~~~text
before under version 5
after under version 6
~~~

This can produce mismatched event schemas or inconsistent exception policies.

### 13.1. Atomic references do not replace compound correctness

Using `volatile`/`AtomicReference` to publish immutable snapshots provides visibility, yet if version updates must align with resource state, transactions, or distributed propagation, an appropriate consistency protocol is needed. Do not equate “uses volatile” with cross-process version consistency.

### 13.2. Never mutate a `PolicySet` while in use

If a shared `HashMap` of policies is mutated directly while invocations read it, data races or inconsistent views occur. Use immutable copies + atomic swaps, or a concurrent map with clear update semantics, rather than mutating shared objects in place.

## 14. Policy composition: multiple active rules

An operation may need auditing, tracing, and performance metrics. Two options exist:

1. Multiple separate aspects, each with its own policy.
2. One instrumentation mechanism combining multiple event policies in controlled sequence.

Example:

~~~text
AuditPolicy + TracePolicy + PerformancePolicy
              |
              v
        CompositePolicy
              |
              v
         Around engine
~~~

For safe composition, decide:

- Order of policy invocation.
- Can each policy throw?
- If policy A denies, is policy B called?
- Are duplicate records emitted?
- Does a telemetry policy error fail business execution?
- Is there per-policy resource state needing cleanup?
- May policies be reordered for performance optimization?

### 14.1. Do not mix decision policies with observation-only policies

An authorization policy can **refuse to proceed**. A logging policy ideally **only observes** and does not alter business results unless an audit-failure contract explicitly mandates it.

When a `CompositePolicy` contains both, explicitly run decision stages before side effects and instrumentation stages afterward. Never hand `proceed` control to an untrusted plugin policy.

### 14.2. Precedence of multiple around advices

~~~text
Audit(Trace(Business))
~~~

On success: `Audit.before → Trace.before → Business → Trace.after → Audit.after`.

On failure: inner finally/exception handlers run before outer ones. Changing order can determine whether audit sees a transaction commit exception or whether latency includes logging overhead. **Parameterization does not eliminate the need for explicit precedence.**

## 15. Passing results and exceptions safely to policies

A logging policy usually does not need the full result object. If `toSuccessEvent` receives the raw result and calls `toString` unconditionally, it may:

- Expose sensitive data.
- Incur heavy serialization cost.
- Trigger lazy-loading or side effects.
- Encounter an exception inside `toString`.
- Cause recursion if the logger is also matched by an aspect.

Rather than passing raw results to every policy, produce a **whitelisted result summary** aligned with domain and data classification.

### 15.1. Exception policy

A failure policy may choose to:

- Log exception class without message.
- Log a fixed error code.
- Redact stack-trace paths/secrets.
- Group errors for metrics.
- Retry a specified set of errors.
- Translate exceptions at a published boundary.

**Do not assume every error should log a raw stack trace.** A clear policy ensures every operation applies consistent redaction rules.

### 15.2. Preserving the original error when a policy fails

If a logging policy throws while the target already threw, it can mask the original exception. Best-effort logging failures may preserve the original error and record secondary diagnostics per contract; mandatory audit may require fail-closed behavior.

With `try/finally`, cleanup can throw and replace the original error if unmanaged. With `AutoCloseable`, Java try-with-resources supplies suppressed exceptions when a close failure coincides with a body failure.

No single exception policy fits every concern: define separate ones for logging, security, transactions, retries, and auditing.

## 16. Retry policy: an example requiring distinct semantics

A retry policy may include:

- Maximum attempts.
- Backoff strategy.
- Predicate selecting retriable exceptions.
- Deadline/cancellation.
- Idempotency/side-effect rules.
- Attempt ID/correlation.
- Per-attempt transactions.

The retry mechanism consults the policy for **continue or stop conditions**. It can call `proceed` **multiple times** if the AOP engine allows and the contract permits.

### 16.1. Do not reuse advice code via copy/paste

If three operations retry on the same error condition differing only in `maxAttempts`, use one retry mechanism and three policies. Fixes to overflow, backoff, or cancellation then update one implementation.

### 16.2. Policies cannot conjure idempotency out of thin air

A charge operation that has already sent an external request does not become safe to retry merely because `RetryPolicy.maxAttempts = 3`. An idempotency key and verification of prior attempt outcomes are required.

### 16.3. Transaction scope and retry order

~~~text
Retry(Transaction(Business))
~~~

This can start a fresh transaction per attempt if the transaction aspect opens a scope on each `proceed`.

~~~text
Transaction(Retry(Business))
~~~

This can retry repeatedly inside a transaction marked rollback-only or hold locks for a long time. Choose precedence matching invariants. Good policy parameterization clarifies **where retry wraps transactions**.

## 17. Performance policies and measurement thresholds

A timer advice can share the same skeleton while varying policy on:

- Which operations are measured.
- Slow-call threshold (ms).
- Success/failure event schema.
- Sampling rate.
- Tagging/correlation.
- Resolution and clock source.

### 17.1. Measuring the right boundary

To measure Business elapsed time, capture timestamps immediately before and after `proceed`. To measure **full transaction completion**, the timer must wrap the transaction wrapper as well. Do not tweak thresholds to compensate for wrong boundary semantics.

### 17.2. Clock

For elapsed duration in Java, prefer a monotonic time source such as `System.nanoTime` instead of subtracting wall-clock timestamps. Policy defines thresholds; the mechanism picks the clock and measures consistently.

### 17.3. Sampling and cost

If a sampling policy selects only 1% of requests, it reduces expensive event serialization cost, though runtime interceptor/check overhead remains. Mandatory metrics or audits must not be sampled away in violation of policy.

Sampling should be deterministic per request/trace ID or use proper probabilistic randomness without unintended bias; avoid unsafe shared mutable `Random` instances.

## 18. Authorization policies: the danger of mis-parameterization

Reusable policies make authorization rules easier to audit, yet also allow **one mistake to apply widely**.

Principles:

- Policy decisions must rely on authenticated identity, operation, and resource.
- Untrusted callers must never choose a privileged policy ID.
- Missing policies fail-closed when required.
- Denial occurs before unauthorized side effects.
- Resource-level authorization may need checks inside a transaction to avoid TOCTOU.
- Denial logs must not leak tokens, passwords, or PII.
- Authorization policies may throw or return deny decisions, and outer advice must not arbitrarily swallow denials.

### 18.1. Policy reuse does not replace scope coverage

A pointcut matching only proxy calls can be bypassed by direct target references or self-invocations depending on the mechanism. Even a flawless authorization policy leaves unintercepted operations unprotected.

Reviews must therefore inspect **the covered join-point set**, not only the policy object's contents.

### 18.2. Per-tenant security policies

If each tenant has different rules, map tenant ID → immutable policy with verified and authorized tenant context. Never store `currentTenant` in a mutable singleton field updated per thread, risking context mixing across requests.

## 19. Thread safety and state ownership

Reusable advice can be invoked concurrently by multiple threads. Immutable policies are easy to share, yet the mechanism can still hold state:

~~~text
Shared around engine
    Policy immutable     -> safe to share as value
    Mutable event buffer -> needs synchronization or thread-safe sink
    Current request ID   -> must not be shared mutable field
    Retry attempt index  -> per invocation local variable
~~~

If advice stores `currentPolicy` in a mutable field swapped per invocation:

~~~text
Thread A sets currentPolicy = AUDIT
Thread B sets currentPolicy = TRACE
Thread A proceeds expecting AUDIT, sees TRACE
~~~

This is context mixing. Pass `Policy` references via local variables or per-invocation contexts instead.

### 19.1. Per-target aspects can also be concurrent

An aspect instance bound per target does not belong to a single thread by default. One target can serve multiple concurrent requests. Introduced mutable fields, caches, or counters require thread safety as needed.

### 19.2. ThreadLocal does not replace a policy registry

`ThreadLocal` can hold request context for helpers on the same thread, yet is rarely ideal for storing all policies. It requires cleanup in `finally` and does not follow async work automatically. An immutable/versioned registry with per-request snapshots is usually clearer.

### 19.3. Async propagation

If advice wraps a method returning `CompletableFuture` before task completion, wrapper after-returning sees only future creation. Policies measuring task completion must attach to the completion boundary, propagate valid context, and clean up state when the task finishes; never treat scheduling success as business success.

## 20. Choosing static configuration vs. runtime-loaded policies

| Criterion | Compile/configure-time policy | Runtime-loaded policy |
|---|---|---|
| Changing rules | Usually needs reconfigure/build/deploy | Can reload |
| Type safety | More checks caught early | Needs schema validation |
| Runtime complexity | Typically lower | Lookup, versioning, consistency |
| Auditability | Easily tied to artifact version | Needs policy ID/version logs |
| Risk | Bad rule ships via deploy | Mid-flight bad reload, stale nodes |
| Testing | Fixed fixtures | Needs old/new/in-flight cases |

More dynamic is not always better. When a policy encodes a critical, rarely changing invariant, explicit immutable deploy-time config can be safer and clearer than per-call remote policy resolution.

### 20.1. Unintended runtime policy changes

If a registry uses a mutable `Map` updated concurrently by multiple threads, missing happens-before edges or inconsistent views can occur. Use snapshot publication or proper synchronization.

### 20.2. Never load arbitrary code from untrusted sources

If policies take the form of expressions, scripts, or plugins, enforce sandboxing/security reviews, validation, resource limits, and auditability. Because advice mechanisms can block or allow business operations, policy code becomes an attack surface.

## 21. Designing to avoid policy explosion

Over-parameterizing a system can yield:

~~~text
Policy A -> 12 flags
Policy B -> 12 flags
Policy C -> 12 flags
... any combination can be constructed
~~~

When flags interact, combinations explode and become untestable. Solutions:

1. Group configurations by concern: logging, retry, security, metrics.
2. Use enums/named modes for mutually exclusive choices.
3. Reject invalid combinations in constructors/factories.
4. Use sealed policies when variants require distinct structures.
5. Separate aspects with different **control-flow contracts**.
6. Define reviewed immutable defaults instead of relying on obscure optional fields.
7. Write unit tests per policy mode and integration tests for composition.

**Reuse does not mean everything must share one interface.** An overly generic interface like `Policy.execute(Object[])` is hard to type-check, document, and test.

## 22. Before and after refactoring comparison

### 22.1. Before: duplicated advice

~~~text
CreateAdvice:
    log start
    try proceed, log success, catch log error, rethrow
    finally cleanup

DeleteAdvice:
    log start
    try proceed, log success, catch log error, rethrow
    finally cleanup

UpdateAdvice:
    log start
    try proceed, log success, catch log error, rethrow
    finally cleanup
~~~

Fixing cleanup or redaction requires editing three places.

### 22.2. After: shared mechanism and policy mapping

~~~text
LoggingMechanism:
    captures invocation
    calls proceed once
    handles success/error/finally consistently

PolicyRegistry:
    create -> AUDIT_CREATE
    delete -> AUDIT_DELETE
    update -> AUDIT_UPDATE
~~~

Policies differ in operation scope, event types, redaction, and severity; all share one tested execution skeleton.

### 22.3. How are the benefits verified?

- Fewer copies of try/catch/finally.
- One fix to exception propagation applies across all variants.
- Policy logic unit-tested independently of AOP weaving.
- Integration tests verify pointcut bindings and advice precedence.
- Reviewing security rules is simpler because redaction policy is defined consistently.
- Adding a new operation requires only a validated policy entry when semantics match.

### 22.4. When refactoring can fail

If `CreateAdvice` previously caught exceptions and returned a fallback while `DeleteAdvice` had to rethrow, merging them into one always-rethrowing `LoggingMechanism` alters the business contract. Either separate concerns or model exception translation policy explicitly, then verify caller contracts.

Never claim refactor equivalence solely by comparing line counts.

## 23. Two-tier test design

### 23.1. Mechanism unit tests

Using a fake continuation that counts invocations:

- Policy does not select operation: proceeds once, emits no events.
- Selected success: proceeds once, exact before/success/finally order.
- Selected failure: exception is preserved/rethrown.
- Failure logging disabled: exception still propagates.
- Redaction enabled: no sensitive error messages emitted.
- Logging sink throws: exception policy executes as designed.
- Around short-circuits only when concern permits and contract defines it.
- Finally still executes when proceed throws.
- Immutable policy cannot be altered by mutating the caller's original collection.

### 23.2. Policy unit tests

- Operation allowlists/denylists.
- Success/failure logging modes.
- Redaction by data classification.
- Thresholds/sampling.
- Missing policy defaults.
- Policy versioning and validation.
- Security deny/allow based on trusted context.
- Retry classifier and max attempts.
- Invalid combinations rejected at construction.

### 23.3. AOP binding integration tests

- Pointcuts actually match intended methods/operations.
- Advice is not misapplied to out-of-scope helpers.
- Precedence across Audit/Trace/Transaction matches semantics.
- Direct target/self-invocation does not bypass security unexpectedly.
- Generic/overloaded methods have accurate pointcuts.
- Nested calls do not emit duplicate logs outside policy.
- Target/advice exceptions are observed at the right boundary.
- Async completion/context propagation works properly.

### 23.4. Policy reload regression tests

- Which policy snapshot do in-flight requests use?
- How long are old versions retained/cleaned up?
- Are invalid new policies rejected without disrupting the active policy?
- Do multiple nodes log the exact active version?
- Do config updates avoid data races or state leaks?

## 24. Practical scenario matrix

| Scenario | Policy | Expected behavior |
|---|---|---|
| Create succeeds | AUDIT, TRACE | Both policies active per precedence |
| Delete succeeds | AUDIT | AUDIT events only |
| Read unselected | AUDIT/TRACE both skip | Proceeds, no logs emitted |
| Create throws | AUDIT redacts failure | Error still rethrown |
| Failure logging disabled | TRACE | Does not log failure, does not swallow error |
| Policy config missing | Security fail-closed | Does not silently allow operation |
| Request contains secrets | Mandatory redaction | No raw tokens/payloads logged |
| Policy immutable | `Set.copyOf` | Caller cannot mutate selection set |
| Policy version changes | Snapshot | Single invocation uses consistent version |
| Retry attempt | `RetryPolicy` | Respects limit, explicit idempotency |
| Async task | CompletionPolicy | Does not log task success at schedule time |
| Logging sink down | Explicit failure mode | Does not accidentally mask original error |
| Multiple aspects | Configured precedence | Accurate log/transaction semantics |
| Method overload | Pointcut method identity | Does not confuse overloads |
| Direct target call | Tested coverage | Does not bypass required enforcement |
| Shared mutable collaborator | Thread safety | No races/context mixing |
| Exact rate limit | Atomic reservation | No check-then-increment race |
| Committed audit event | Transaction-outcome policy | Never declares success before commit |
| New operation | Validated registry entry | No need to copy advice skeleton |

## 25. Common mistakes

**Mistake 1 — Copying entire advice just to change a threshold.** Common fixes drift out of sync.

**Mistake 2 — Using named pointcuts while still copy-pasting advice bodies.** Fails to eliminate mechanism duplication.

**Mistake 3 — Using a giant aspect with dozens of booleans.** Creates untestable combinations.

**Mistake 4 — Allowing a logging-only policy to call `proceed` arbitrarily.** Breaks control-flow contracts.

**Mistake 5 — Thinking `logFailure=false` means swallowing exceptions.** No; logging selection and business error propagation are independent.

**Mistake 6 — Treating method-return success logging as transaction commit.** Not unless the boundary includes commit.

**Mistake 7 — Assuming an immutable `Policy` makes the whole system thread-safe.** Targets, sinks, and collaborators may still be mutable.

**Mistake 8 — Storing `currentPolicy` in a mutable field on shared advice.** Mixes policies across threads.

**Mistake 9 — Each hook reading a different policy version.** In-flight invocations become inconsistent.

**Mistake 10 — Letting user input select privileged authorization policies.** Creates privilege escalation.

**Mistake 11 — Allowing all when a policy is missing.** Unsafe for fail-closed security requirements.

**Mistake 12 — Logging raw results or exception messages under a convenience flag.** Risks data leakage.

**Mistake 13 — Sharing a retry mechanism without considering idempotency.** Can duplicate side effects.

**Mistake 14 — Attaching runtime guards to every helper.** Adds needless candidate-checking overhead.

**Mistake 15 — Relying on runtime filters instead of pointcut coverage.** Unintercepted methods never reach the policy.

**Mistake 16 — Merging mandatory audit and best-effort telemetry under one failure mode.** Two concerns with different contracts.

**Mistake 17 — Loading configuration without validation.** Errors surface only at runtime after deploy.

**Mistake 18 — Reusing advice without controlling precedence.** Order can misreport outcomes.

**Mistake 19 — Renaming an operation while forgetting the policy registry.** Coverage silently vanishes.

**Mistake 20 — Unit-testing only policy objects without testing actual weaving/proxy boundaries.** Real invocations might not be protected at all.

## 26. Process for designing reusable advice

1. **List duplicated advices** and pinpoint differing lines.
2. **Identify shared invariants**: `proceed` count, exception propagation, resource cleanup, event semantics.
3. **Extract differences into policy fields or Strategy methods**.
4. **Choose meaningful representations**: named enums, records, interfaces rather than tangled flags.
5. **Validate policies at creation** and document defaults/missing-policy behavior.
6. **Narrow candidate pointcut sets** using static criteria where possible.
7. **Define runtime policy lookup** by operation and trusted context.
8. **Capture immutable policy/context snapshots** per invocation when needed.
9. **Keep the mechanism stateless** or protect shared mutable collaborators.
10. **Design explicit exception policies** for business, policy, and logger failures.
11. **Inspect control-flow-altering concerns** like retry/security separately.
12. **Configure precedence** with transactions, logging, security, and other aspects.
13. **Write unit tests** for the mechanism and each policy independently.
14. **Write integration tests** for pointcuts, weaving, proxies, self-invocation, and async.
15. **Measure runtime overhead** after proving correctness.
16. **Record an architectural decision** so future maintainers know why parameterization was used and its boundaries.

## 27. Self-check questions and answers

**Q1.** Three advices differ only in method lists and log levels. What should you choose?

**A:** Consider one reusable advice mechanism with three policy configs, after verifying they share lifecycle and exception semantics.

**Q2.** Does a named pointcut solve three advices copying the same `try/catch`?

**A:** Not completely; it reuses pointcut selection, whereas the advice body requires mechanism abstraction.

**Q3.** Does `logFailure=false` mean target exceptions are swallowed?

**A:** No. Logging policy is independent of exception propagation.

**Q4.** Why use `Set.copyOf` for the operations set?

**A:** So the policy cannot be mutated via a caller-held collection reference; part of immutable policy design.

**Q5.** Is a Java `record` deeply immutable by default?

**A:** No, inner object references can still point to mutable objects.

**Q6.** What should you do if a policy has 20 booleans?

**A:** Consider enums/named modes, Strategies, or separating concerns; validate invalid combinations.

**Q7.** Is it safe for a policy registry to return `"allow"` when config is missing?

**A:** Not for mandatory authorization; missing policies require an explicit fail-closed contract when needed.

**Q8.** Why capture policy version at invocation entry?

**A:** So before/after/failure within one operation do not accidentally use different rules after a reload.

**Q9.** What is the risk if a logging policy throws when business code already threw?

**A:** It can mask the original error or alter transaction behavior; sink failures must be handled per contract.

**Q10.** Can Logging and Retry share the exact same mechanism?

**A:** They can share utilities, yet retry can call `proceed` multiple times while logging usually observes one continuation; do not merge differing control flows recklessly.

**Q11.** Why is storing policy lookup in a shared mutable field `currentPolicy` dangerous?

**A:** Threads can overwrite each other and apply another request's policy.

**Q12.** Does dynamic policy selection replace pointcuts?

**A:** Not completely; it operates only on join points where the mechanism is actually applied.

**Q13.** If you only need to measure elapsed time across operations, should you copy advice per method?

**A:** Usually no; one around mechanism with threshold/operation policies is appropriate.

**Q14.** Does logging success after method return prove DB commit?

**A:** No if transaction completion lies outside the observed boundary.

**Q15.** How do you verify a policy refactor preserves prior behavior?

**A:** Characterization tests before/after, unit tests for mechanism/policies, and integration tests for pointcuts, precedence, and exception paths.

**Q16.** Does reusing a mechanism force all policies to share the same failure mode?

**A:** No. Failure mode is a configurable/separable contract, especially between telemetry and audit/security.

## 28. Summary diagram

~~~text
     Multiple advices with nearly identical logic?
                    |
                    v
         Differ by POLICY or SEMANTICS?
               /                \
           POLICY              SEMANTICS
              |                   |
              v                   v
      Shared around engine      Separate mechanisms
              |                / security / retry
              v
      Validated immutable
         Policy objects
        /       |       \
       v        v        v
   Selection  Events  Redaction
       \        |       /
        +-------+------+
                |
                v
      One consistent lifecycle
   before -> proceed -> success/failure
                |
                v
       finally cleanup / rethrow
                |
                v
       Tests + versioning + metrics
       pointcuts / context / async
~~~

**Conclusion:** Policy parameterization in AOP separates a **reusable interception workflow** from **decisions varying by operation or context**. It reduces duplication and standardizes redaction, exception handling, and lifecycle management. Still, distinguish join-point selection from runtime policy selection, preserve `proceed` and exception semantics, use immutable policy snapshots, protect shared state, account for precedence/async/transactions, and avoid stuffing concerns with conflicting control-flow contracts into one super-advice. Good design is **understandable, testable, and contract-compliant**, not simply fewer lines of code.

## References

- [AspectJ Programming Guide](https://eclipse.dev/aspectj/doc/latest/progguide/progguide.html): pointcuts, advice, around, abstract pointcuts, and aspect abstraction in an AOP language.
- [Java SE 17 — Records](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Record.html): foundation for record values.
- [Java SE 17 — Set](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Set.html): unmodifiable sets and `Set.copyOf`.
- [Java SE 17 — Callable](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/Callable.html): illustrative continuation abstraction.
- [Java Language Specification SE 17 — Exceptions](https://docs.oracle.com/javase/specs/jls/se17/html/jls-11.html): exception propagation and contracts.
- [Java Language Specification SE 17 — Threads and Locks](https://docs.oracle.com/javase/specs/jls/se17/html/jls-17.html): memory model, synchronization, and safe publication.
