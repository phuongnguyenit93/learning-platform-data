# Documenting Aspect Contracts for Consumers in AOP

## 1. Why Does an Aspect Need a Consumer-Facing Contract?

In **Aspect-Oriented Programming (AOP)**, an **aspect** encapsulates cross-cutting logic such as auditing, authorization, timing, invariant checks, retries, logging, or exception translation. **Pointcuts** select **join points** within the AOP mechanism's scope; **advice** executes behavior at the selected points.

When a library exposes `publish(String,String)`, callers typically read its signature, Javadoc, and exception types to learn what to expect. Once AOP participates, however, **the behavior callers observe is no longer determined solely by the method body**:

- A before advice may reject inputs before the method body runs.
- An around advice may skip forwarding, modify arguments, return a fallback, or perform retries.
- An after-returning advice may run checks, write audits, or accidentally throw after the target method succeeded.
- An after-throwing advice may record, translate, or propagate errors.
- Multiple aspects may participate together, creating critical ordering effects.
- A call going directly to the target can bypass proxy-based advice.

Therefore, consumers need the **contract of the composed behavior** (*composed contract*), not just the contract of the original business code. "Documenting the contract" means stating publicly and verifiably: **when the aspect applies, what callers must satisfy, what the aspect guarantees, what it may alter, and what limitations remain**.

This lesson guides writing aspect contract documentation for **general AOP, from foundational to advanced**; it assumes no specific framework, compiler, proxy manager, or DSL.

## 2. Distinguishing Business Contracts, Aspect Contracts, and Final Contracts

A system can be viewed in three layers:

```text
Caller
  |
  v
Public API + configured aspects
  |
  v
Business operation
```

**Business contract (target contract)** describes what inputs `publish` needs, when it persists data, and what it returns.

**Aspect contract** describes the injected logic: point-selection policy, checks, logging, error-translation permissions, ordering, overhead, and context requirements.

**Composed/public contract** describes what the caller **actually sees** once aspects are applied. When layers transform inputs, outputs, or exceptions, this contract can differ from the target contract.

Example:

```text
Target.publish(id, body):
    On success, returns receipt:id.

ValidationAspect:
    Rejects blank id before calling target.

AuditAspect:
    Logs events on success or failure paths.

Public publish contract:
    If id is blank, throws IllegalArgumentException,
    does not invoke target.
    If valid, applies audit within the declared scope.
    Success result is receipt:id.
```

The snippet above is a contract description, not syntax of any specific pointcut language.

### 2.1. A Contract Is Not Just an Advice Name

A line like "uses before advice for validation" is **insufficient** for consumers. It does not answer which methods are covered, which error is thrown, whether the target runs, or how behavior differs between proxied environments and direct calls.

### 2.2. Aspect Documentation Has Two Audiences

- **Callers / API consumers:** want to know valid inputs, outputs, errors, side effects, latency, and consistency.
- **Configurers / operators:** want to know weaving scope, precedence, configuration, bypass paths, debugging techniques, and consequences of disabling the aspect.

Both sets of information should connect, yet can live in separate sections so consumers are not forced to learn every implementation detail.

## 3. Minimum Elements of an Aspect Contract

A useful specification should answer:

| Category | Questions to Document |
| --- | --- |
| Identity | What is the aspect's name, version, and maintaining owner? |
| Purpose | Which behavior does it protect, observe, or transform? |
| Scope | Which join point kinds, classes/methods, packages, or metadata are selected? |
| Boundary | Compile/load-time weaving, proxy interception, or another form? |
| Preconditions | What data or context must callers supply before calling? |
| Success guarantees | On normal return, what results and states are promised? |
| Error-path guarantees | Which error types can appear, and how are they preserved/translated? |
| Side effects | Does advice log, emit audits, update caches, retry, or make network calls? |
| Ordering | Precedence relative to other aspects; outer vs. inner layer? |
| Continuation | Can around skip `proceed`, invoke multiple times, or alter args/results? |
| Invariants | Which system properties must hold across specific boundaries? |
| Limitations | Which calls can bypass (`final`/`private`/`static`, internal calls, async)? |
| Observability | Logs/events/metrics/traces emitted; sensitive data rules? |
| Operations | Enable/disable behavior, overhead, fallbacks when dependencies fail, rollout? |
| Versioning | Do policy changes affect published contracts? |
| Verification | Which positive/negative/exception tests prove the commitments? |

Consumer-facing documentation does not need every bytecode detail. However, limitations that can **change what consumers observe** must be documented explicitly.

## 4. Documenting Applicability Scope in Verifiable Language

A sentence like "the aspect automatically applies to services" is too vague. Define:

- **Join-point kind:** method call, method execution, constructor, field access, or engine-supported types.
- **Selection:** signature, declared type, modifiers, annotations, patterns, or metadata.
- **Inclusion:** specific classes/modules or operation sets.
- **Exclusion:** classes, methods, or cases excluded from application.
- **Runtime guards:** parameters, target types, control flow, identity/context.
- **Coverage boundary:** which code was woven, or which instances must pass through a proxy.

**Tool-neutral** specification example:

```text
Aspect: DocumentAudit
Scope:
  - method execution of Publication.publish(String,String)
  - only when invocation executes through the registered interception point
  - excluded: Publication.publishedCount()
Runtime condition:
  - applies to every publish invocation crossing the boundary
Non-coverage:
  - callers invoking the raw target directly bypass audit proxying
```

Mechanisms weaving directly into method bodies may cover objects created with `new`, whereas proxy delegation sees only calls through the proxy. **Never turn one implementation's limitation into a universal rule for all AOP.**

### 4.1. "Selected Methods" Differs from "Invocations Actually Intercepted"

A class whose signature matches a pointcut does not prove the advice runs. The class might be outside weaving scope, the instance constructed outside the proxy mechanism, a runtime condition false, or a higher-precedence advice might block `proceed`.

Contracts must state both **matching rules** and **guaranteed execution paths**.

### 4.2. Internal Calls and Self-Invocation

In an **interface proxy delegating to a separate target**, `target.outer()` calling `this.inner()` typically skips the proxy, even if `inner()` itself matches the pointcut. Subclass proxies or bytecode weaving may behave differently.

When documentation claims "applies to every invocation", verify self-invocation and alternative paths; otherwise, narrow the promise.

## 5. Documenting Aspect Preconditions

A **precondition** defines what the caller must satisfy to receive the success guarantee. Example:

```text
publish(id, content)
Precondition:
  id != null
  id.isBlank() == false
  content != null
  content.isBlank() == false
```

If an aspect checks preconditions, documentation must clarify:

1. Does checking happen **before or after** data normalization?
2. What error/violation type is thrown when violated?
3. Is the target invoked when rejected?
4. Are rejected requests audited?
5. Can sensitive information leak into error messages or logs?
6. May the caller fix inputs and retry?
7. Are conditions enforced consistently across every entry point?

### 5.1. Do Not Quietly Tighten the Public Contract

Suppose the public API previously accepted ids with whitespace and trimmed them automatically, and a new aspect rejects any string containing whitespace. Previously valid consumers can break.

Overly strong preconditions can violate behavioral substitutability (*behavioral substitutability*) and represent an **API contract change**, even when method signatures remain unchanged.

### 5.2. Validation Differs from Authorization

Well-formatted input **does not mean** the caller has permission to perform the operation. Authorization depends on actor, resource, and policies that can change over time.

If an aspect checks authorization, the contract must state the trust boundary, what happens when permissions cannot be verified, and whether calling the raw target bypasses the check. For core security invariants, never rely solely on a proxy with bypass paths.

## 6. Documenting Postconditions: Guaranteed Results and State

A **postcondition** can relate outputs to inputs and pre-call state:

```text
normal_post(id, oldCount, result, newCount):
  result == "receipt:" + id
  newCount == oldCount + 1
```

If an aspect only logs, an appropriate contract is normally **never modifying** return values or domain state. If an aspect performs result transformation, the contract must publish how it transforms.

### 6.1. Internal Results and External Results Can Differ

```text
Target returns internalOrderId
  -> RedactionAdvice returns maskedId
  -> Caller sees maskedId
```

The target postcondition references `internalOrderId`; the public postcondition references `maskedId`. Aspect documentation must state data-masking policies and visibility limits rather than simply stating "returns the same result as target".

### 6.2. Side Effects Already Executed Before Returning

If an after advice throws an exception after the target wrote data, the caller may receive an error even though state already changed. The contract must state **whether exceptions guarantee undoing changes**. There is no automatic rollback simply because advice detected a postcondition failure.

### 6.3. State Cannot Always Be Guaranteed Across Concurrent Environments

If a postcondition reads `newCount` after another thread mutated the same object, comparing `oldCount + 1` can yield false positives. To publish consistency guarantees, describe the appropriate **atomicity, isolation, or observation boundary**.

## 7. Invariants: Publish Proper Boundaries Instead of Checking Every Line

An **invariant** is a property that must hold at valid lifecycle points:

```text
publishedCount >= 0
activeResources <= configuredLimit
closed == true  =>  no further successful writes
```

The specification should clarify:

- Does the invariant apply per object, per request, or system-wide?
- Must it hold at public method entry/exit, post-commit, or post-completion?
- Are temporary intermediate states permitted inside implementations?
- If a check detects a failure, is the object isolated or marked unusable?
- Under concurrency, are snapshots consistent/atomic?
- Upon exception, which invariants must still hold?

A method may temporarily modify multiple fields and restore consistency before returning. Weaving class-invariant checks onto every private helper can generate false failures if the invariant is promised only at public boundaries.

## 8. Documenting Contracts Under Exceptions

A complete contract **does not cover only the success path**. Specify:

| Error Group | Possible Source | Commitment to Publish |
| --- | --- | --- |
| Precondition violation | Checker rejects input | Does target run; what error is thrown? |
| Authorization failure | Pre-target policy | Are prohibited side effects prevented; how is it audited? |
| Business exception | Target throws | Does aspect preserve, translate, or mask it? |
| Postcondition violation | Post-target checker detects mismatch | Did state change; how should caller handle? |
| Audit/metrics failure | Auxiliary advice throws | Fail-open or fail-closed? |
| Cleanup failure | `finally`/resource cleanup advice throws | Could it mask the root error? |
| Async exceptional completion | Task fails after method returns | Who observes it, on which stage? |

### 8.1. Preserve Errors or Translate Them?

Three common choices:

- **Rethrow:** propagate the original exception intact when permitted by contract.
- **Translate:** construct a new domain/public error, keeping the original error in `cause` as appropriate.
- **Fallback:** convert the error into a normal value described by the contract.

Illustrative Java snippet (not a standalone program):

```java
throw new IllegalStateException("operation unavailable", original);
```

If translation drops `cause`, diagnostics become harder. If fallback returns fake success for an incomplete operation, consumers can form false beliefs about system state.

### 8.2. Distinguish Basic and Strong Exception Guarantees

- **Basic guarantee:** after an error, state remains valid per relevant invariants, though it may have changed.
- **Strong guarantee:** if an operation fails, state within the committed scope remains as before.
- **No-throw guarantee:** a specific operation/phase is designed never to let exceptions escape per contract.

These guarantees **do not appear automatically from AOP**. The library, transaction manager, or operation itself must genuinely implement the promised behavior.

### 8.3. When May Callers Retry?

If an exception comes from `AuditAdvice.afterReturning` after the target already persisted data, retrying the entire operation can create duplicate records. Contracts should distinguish **retryable errors** from **contract violations/bugs** or "indeterminate states".

Write APIs should document idempotency keys, ways to check completed outcomes, or deduplication mechanisms if retries are a supported scenario.

## 9. Documenting Ordering When Multiple Aspects Apply

When two aspects apply at the same join point, outcomes can depend on ordering:

```text
Validation(
    Authorization(
        Transaction(
            Business
        )
    )
)
```

With the nesting above:

- Validation gets to reject before Authorization runs.
- Authorization can reject before the transaction starts.
- Transaction establishes a boundary around Business execution.
- Exit handling unwinds inside-out along the outcome path and corresponding `finally` scopes.

However, **no single ordering applies across all AOP tools**. Every engine has its own precedence rules and behavior. Consumer contracts should publish orderings that **affect correctness**; technical docs should show the execution configuration and tests confirming them.

### 9.1. Precedence Means Authority Over Continuation

An outer around advice can skip `proceed`, preventing inner advice and business logic from running. Thus "aspects A, B, C are configured" does not guarantee all of them execute on every invocation.

### 9.2. Inner Advice Errors Become Outer Advice Errors

A target may return normally, and then an inner after advice throws an exception. An outer advice on the error path sees an error from the **inner advice**, not from the target.

Public contracts must accurately describe error paths seen by callers and avoid labeling every thrown exception "business failed".

## 10. Explicitly Document Around Advice Authority

In some AOP models, around advice can:

- **Skip calling continuation** and reject the request.
- **Call once** to proceed normally.
- **Call multiple times** to retry, if the DSL/engine allows.
- Modify arguments passed downward.
- Modify results returned upward.
- Catch, translate, swallow, or throw exceptions.
- Perform auxiliary work before/after/during continuation.

These capabilities must be documented in terms of **behavior consumers rely on**, for example:

```text
Aspect: CachedLookup
If cache has a valid entry:
  target is not called
  a cached result satisfying the published staleness limit is returned
Else:
  target is called once
Errors:
  cache failure is treated as miss, unless configured fail-closed
```

This is an illustrative contract, not a default promise of any AOP caching mechanism.

Without knowing whether an aspect may re-invoke an operation, consumers cannot reason about side-effect counts.

## 11. Documenting Aspect Side Effects

An aspect may look "auxiliary" yet still produce significant side effects:

- Emitting audit events.
- Writing logs containing sensitive data.
- Making network or storage calls.
- Incrementing counters.
- Writing or invalidating caches.
- Establishing/releasing transaction contexts.
- Switching security principals.
- Setting or clearing thread/request contexts.
- Performing retries or compensation.
- Acquiring locks and altering scheduling timing.

For each side effect, document:

1. In which phase does it happen?
2. Is it synchronous or asynchronous?
3. Are **at-most-once**, **at-least-once**, or exactly-once guarantees provided within any scope?
4. If it fails, does the caller receive an error?
5. Can it repeat under retries or reentrancy?
6. What data is retained, for how long, and who has access?
7. Can it alter results or exceptions observed by the caller?

**Do not promise exactly-once** without matching design proof. For instance, a log line proves only that the handler ran, not that an event was durably stored once on a remote system.

## 12. Describing Observability Without Overpromising

An observability contract might state:

```text
At proxy entry:
  emit audit.attempt with operation ID

After normal return:
  emit audit.success

After thrown exception:
  emit audit.failure with error class

On audit sink failure:
  preserve the primary operation outcome when policy is best-effort
```

Yet clarify:

- Does "emit" mean enqueued in a buffer or durably persisted?
- Can logs be sampled?
- Where are rejections from before advice logged?
- If a consumer calls the raw target, do events appear?
- Is an async operation logged as "success" on method return or upon Future completion?
- With nested advices, is there one event or multiple events per attempt?

### 12.1. Correlation and Invocation Identity

A method may run thousands of times. Logging just the method name cannot correlate events. Use **trace IDs**, **invocation/span IDs**, and **build/config IDs** when appropriate.

Never store trace IDs in a shared mutable field across threads. For callbacks/async work, tie context to the task and clean it up per lifecycle.

### 12.2. Protecting Sensitive Data

Do not serialize all `args`/results by default to "record the contract". Aspects frequently sit at sensitive boundaries prior to masking or encryption.

Publish an allowlist of loggable fields, masking/redaction rules, retention, and access restrictions. Logs can contain identifiers or credentials, so diagnostic data also needs a security contract.

## 13. Performance and Resources Are Part of the Operational Contract

An aspect can add:

- A dispatcher/proxy hop.
- Reflection or context-binding logic.
- Dynamic condition evaluation.
- Allocations for objects, exceptions, or trace contexts.
- Network round trips for authorization or auditing.
- Locks or transaction overhead.
- Retries increasing target invocation counts.
- Async callbacks or queues.

Not all overhead reduces to "nanoseconds per proxy call". Operational contracts can publish:

- Timeout limits and behavior upon timeout.
- Backpressure/rate-limiting policies.
- Behavior when audit sinks are unavailable.
- Maximum retry attempts.
- Whether threads may block.
- Key metric types and request vs. attempt distinctions.
- Target SLOs if backed by real measurements on a concrete committed system.

**Do not invent latency thresholds or exactly-once guarantees without measuring/designing them.** In educational documentation, specify which fields must be defined; numerical targets must come from the operated system.

## 14. Documentation Should Not Depend on Unstable Implementation Details

To make documentation usable for consumers, describe **observable behavior** first:

```text
If id is invalid:
  publish throws IllegalArgumentException
  target is not invoked through the managed boundary
```

Only then describe the **implementation mechanism**:

```text
An interface proxy validates input before delegating to the target.
```

Separating the two layers lets you replace proxies with bytecode weaving or facades without rewriting every API description, as long as real behavior stays compatible.

Even so, mechanism details affecting **guarantee coverage** (such as self-invocation bypasses) must be documented publicly, not hidden as "internal details".

## 15. Example Contract Document for a Publication-Control Aspect

A standalone contract document can be structured as:

### 15.1. Identity and Scope

```text
Aspect ID: publication-contract
Applies to: Publication.publish(String,String)
Boundary: caller -> managed Publication proxy -> target
Excluded: Publication.publishedCount()
Non-covered: calls made directly to raw target
```

### 15.2. Preconditions

```text
id and body must be non-null, nonblank.
On failure:
  IllegalArgumentException
  target.publish is not invoked.
```

### 15.3. Postconditions

```text
For normal completion:
  result == "receipt:" + id
  publishedCount increases by exactly one
```

### 15.4. On Failure

```text
If target throws:
  original exception is propagated through this proxy boundary.
  No strong rollback guarantee is asserted by this aspect.
  Postcondition for normal completion is not applied.
```

### 15.5. Side Effects and Bypass Paths

```text
The aspect prints demonstration events at entry, success,
failure and exit.
This is an educational example, not a durable audit log.
Caller using target directly does not run these checks.
```

**Note:** the text above describes only the Java example immediately below. For production systems, replace every field with real policies, versions, failure modes, and actual coverage—never copy sample commitments verbatim as guarantees.

## 16. Runnable Java 17 Example: Contract Enforced at a Proxy

This example uses a **JDK dynamic proxy**. It is not a full AOP engine: it does not parse a pointcut DSL or transform target bytecode. Yet it clearly demonstrates a **consumer-facing contract at the proxy boundary**, return/exception handling, and a verifiable bypass path.

Create the file `AspectConsumerContractDemo.java`:

```java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;

public class AspectConsumerContractDemo {

    interface Publication {
        String publish(String id, String body);
        int publishedCount();
    }

    static final class Repository implements Publication {
        private int count;

        @Override
        public String publish(String id, String body) {
            System.out.println("business:publish:" + id + ":" + body);
            if ("FAIL".equals(body)) {
                throw new IllegalStateException("repository unavailable");
            }
            count++;
            return "receipt:" + id;
        }

        @Override
        public int publishedCount() {
            return count;
        }
    }

    static Publication withContract(Repository target) {
        return (Publication) Proxy.newProxyInstance(
                Publication.class.getClassLoader(),
                new Class<?>[] { Publication.class },
                (Object proxy, Method method, Object[] args) -> {
                    if (!method.getName().equals("publish")) {
                        return method.invoke(target, args);
                    }

                    System.out.println("contract:enter:publish");
                    try {
                        String id = (String) args[0];
                        String body = (String) args[1];
                        if (id == null || id.isBlank()) {
                            throw new IllegalArgumentException("id required");
                        }
                        if (body == null || body.isBlank()) {
                            throw new IllegalArgumentException("body required");
                        }

                        int old = target.publishedCount();
                        String result;
                        try {
                            result = (String) method.invoke(target, args);
                        } catch (InvocationTargetException wrapped) {
                            Throwable original = wrapped.getCause();
                            System.out.println("contract:failure:"
                                    + original.getClass().getSimpleName());
                            if (target.publishedCount() < 0) {
                                throw new IllegalStateException(
                                        "invariant violated", original);
                            }
                            throw original;
                        }

                        if (!result.equals("receipt:" + id)
                                || target.publishedCount() != old + 1) {
                            throw new IllegalStateException(
                                    "postcondition violated");
                        }

                        System.out.println("contract:success:" + result);
                        return result;
                    } finally {
                        System.out.println("contract:exit:publish");
                    }
                }
        );
    }

    static void tryPublish(String label, Publication p,
                           String id, String body) {
        System.out.println("case:" + label);
        try {
            System.out.println("caller:" + p.publish(id, body));
        } catch (RuntimeException error) {
            System.out.println("caller:error:"
                    + error.getClass().getSimpleName()
                    + ":" + error.getMessage());
        }
    }

    public static void main(String[] args) {
        Repository target = new Repository();
        Publication managed = withContract(target);

        tryPublish("ok", managed, "D1", "hello");
        tryPublish("invalid", managed, " ", "hello");
        tryPublish("failure", managed, "D2", "FAIL");
        tryPublish("bypass", target, "D3", "direct");

        System.out.println("caller:count:" + managed.publishedCount());
        System.out.println("caller:same-reference:" + (managed == target));
    }
}
```

Compile and run with JDK 17 or later:

```bash
javac AspectConsumerContractDemo.java
java AspectConsumerContractDemo
```

**Expected output:**

```text
case:ok
contract:enter:publish
business:publish:D1:hello
contract:success:receipt:D1
contract:exit:publish
caller:receipt:D1
case:invalid
contract:enter:publish
contract:exit:publish
caller:error:IllegalArgumentException:id required
case:failure
contract:enter:publish
business:publish:D2:FAIL
contract:failure:IllegalStateException
contract:exit:publish
caller:error:IllegalStateException:repository unavailable
case:bypass
business:publish:D3:direct
caller:receipt:D3
caller:count:2
caller:same-reference:false
```

### 16.1. Success Case

`managed.publish("D1","hello")` goes through the handler:

1. Prints `enter` event.
2. Checks preconditions.
3. Saves `oldCount`.
4. Delegates to target; target increments counter and returns receipt.
5. Verifies postcondition `receipt:D1` and count increased by exactly one.
6. Prints `success`, runs `finally`, and returns value to caller.

### 16.2. Invalid Input Case

`id = " "` makes `isBlank() == true`; the handler throws `IllegalArgumentException("id required")` **before calling the target**. Because the `try/finally` block was entered, `contract:exit` still appears.

The contract states accurately that **the target is not invoked when preconditions are invalid**. This can be verified via counters or absence of business events, not merely asserting the exception type.

### 16.3. Target Failure Case

`body = "FAIL"` causes the target to throw `IllegalStateException`. Reflection wraps the error in `InvocationTargetException`; the handler retrieves `getCause()` and rethrows the original exception. It does not run the normal postcondition.

The exceptional check in the example verifies only that count is non-negative; it **does not assert a strong rollback guarantee** for all failure cases. If the target could mutate state before throwing, documentation must state that or provide an actual undo mechanism.

### 16.4. Bypass Case

`tryPublish("bypass", target, ...)` calls **the target directly**. This path **emits zero `contract:*` lines**, even though the target shares the same interface and method. This is a limitation of interface proxy delegation in the example.

When a contract is considered a mandatory guard, the application must prevent consumers from obtaining the raw target or enforce protection at an unbypassable boundary.

### 16.5. What the Example Does Not Prove

- Does not implement a pointcut parser, join point shadows, or a weaving compiler.
- Does not intercept internal calls, constructors, static fields/methods, or bytecode.
- Does not guarantee thread-safety for the counter under multithreading.
- Does not provide transactions, rollback, durable auditing, or exactly-once semantics.
- Does not replace a dedicated production API contract.
- Does not claim another AOP tool will share the same advice ordering.

The example's purpose is to make the **contract concrete, observable, and testable**, not to simulate every AOP capability.

## 17. Integrating Contracts into API Documentation

Consumers rarely open weaving configuration files before every call. Appropriate documentation can include:

1. **API documentation:** alongside public method/operation descriptions.
2. **Aspect contract document:** one page per aspect identity/policy.
3. **Configuration reference:** scope, precedence, switches/options.
4. **Release notes:** every behavioral change from previous versions.
5. **Architecture decision record:** why the interception boundary was chosen, limitations, and alternatives.
6. **Test suite:** key commitments verified automatically.

With Javadoc, essential consumer information can live directly on the interface:

```java
/**
 * Publishes a document.
 *
 * <p>In API configurations with the contract interceptor enabled:
 * id and body must be non-blank; invalid inputs are rejected
 * before invoking the target.
 *
 * <p>On normal completion, returns "receipt:" + id.
 * On failure, see the published exceptional guarantee
 * for the operation; do not assume rollback.
 */
String publish(String id, String body);
```

This is an **illustrative Javadoc fragment**, not a standalone class. Documentation must distinguish **always-on API contracts** from contracts **applying only when the interceptor is configured**, avoiding misleading consumers using raw implementations.

### 17.1. Version the Contract, Not Just the Code

Changing pointcut configuration or advice ordering can alter behavior without changing public method signatures. Therefore, release notes should list:

- Which methods newly entered interception scope?
- Which methods were excluded from the policy?
- Did preconditions strengthen or weaken?
- Did return values or exception taxonomies change?
- Did retry/timeout/audit guarantees change?
- Did behavior change from best-effort to fail-closed or vice versa?
- Did bypass paths or object construction requirements change?

A configuration-only change **can still be a breaking change** for consumers.

## 18. Reusable Markdown Template for Aspect Contracts

The template below uses placeholders **to be filled with real system details**; it is not runnable configuration:

```markdown
# Aspect Contract: <Policy Name>

## Identity
- Contract version:
- Owner:
- Purpose:

## Applicability
- Join point kinds:
- Included operations:
- Excluded operations:
- Weaving/proxy boundary:
- Dynamic guards:
- Known bypass paths:

## Caller obligations
- Input preconditions:
- Required context:
- Concurrency/identity assumptions:

## Normal guarantees
- Return value:
- State postcondition:
- Invariants:
- Side effects:

## Exceptional guarantees
- Expected exception classes:
- Wrapping/translation:
- Basic or strong guarantee:
- Retry/idempotency guidance:
- Cleanup/audit failure policy:

## Interaction
- Ordering/precedence:
- Short-circuit/fallback behavior:
- Maximum invocation count:
- Async completion boundary:

## Operations
- Enable/disable behavior:
- Timeout/failure mode:
- Logs/metrics/tracing:
- Sensitive data handling:

## Compatibility and verification
- Breaking changes:
- Consumer migration:
- Positive and negative tests:
- Evidence of interception coverage:
```

**Note:** `<Policy Name>` in the template is a placeholder **for people applying the template**, not part of the runnable Java example. For production artifacts, replace every field with real values and commitments before publishing. Never let a blank field be interpreted as a default guarantee.

### 18.1. Contract Templates Are Part of the Review Process

Both the business API owner and the aspect owner should review the contract together. The aspect provider knows the implementation; the API owner knows the semantic contract consumers depend on. Neither side writing alone fully controls changes along the final call path.

## 19. Phrasing Rights and Obligations Unambiguously

Compare:

**Vague:**

> The aspect will handle exceptions appropriately.

**Verifiable:**

> When `publish` via the managed proxy throws `IllegalStateException` from the target, the interceptor records a failure event and propagates the same exception type; no fallback is returned.

**Vague:**

> The aspect runs for all services.

**Verifiable:**

> Only invocations of `Publication.publish(String,String)` going through the `Publication` proxy issued by the factory receive contract checks in this version.

**Vague:**

> The aspect does not affect business logic.

**Verifiable:**

> The aspect only logs events and measures duration; with a best-effort sink, metric delivery errors must not alter the target's return/exception and must not cause the target to execute additional times.

The more concrete a statement is, the easier it becomes to turn into a test. When no guarantee exists, state **"not guaranteed"** rather than writing a vague phrase that creates a false sense of safety.

## 20. Distinguishing Caller Errors, Implementation Errors, and Aspect Errors

In Design by Contract:

- A **precondition** violation can indicate the caller supplied invalid data/context.
- A **normal postcondition** violation despite valid preconditions can indicate a bug in the implementation or a result-transforming advice.
- An **invariant** violation can relate to lifecycle, concurrency, or state-management bugs.
- An **advice** error can come from an audit sink, logger, timeout, cache, or exception translation.

If everything turns into a single `RuntimeException("AOP failed")`, consumers struggle to decide whether to retry.

Publish a stable error taxonomy at the API level, preserve `cause` for diagnostics where appropriate, and prevent auxiliary errors from unintentionally masking primary errors.

### 20.1. Checked and Unchecked Exceptions in Java

With a JDK dynamic proxy, a checked exception thrown by `InvocationHandler` that is **incompatible with the interface method's `throws` clause** can be wrapped by the runtime in `UndeclaredThrowableException`. Therefore, the contract must align with the public API signature rather than assuming every target error will always emerge unwrapped.

The example program above primarily uses unchecked exceptions, avoiding out-of-signature checked exceptions. When building real APIs, verify error forwarding against the exact interface and engine.

## 21. Ordering and Compatibility When Aspects Are Added or Removed

A new aspect can turn an old API into a behaviorally different API even though the target did not change.

Example:

```text
Before change:
  Caller -> Target

After change:
  Caller -> Retry -> Audit -> Target
```

Potential changes:

- The target may be invoked multiple times due to retry.
- Audit may log one event per attempt instead of one per request.
- Callers may observe higher latency.
- An exception may be converted into a fallback.
- Log ordering may change.
- Side effects may repeat if the operation is non-idempotent.

The contract document should state the **maximum number of operation executions** if execution count matters. When uncertain, do not promise "called exactly once".

### 21.1. Checking Backward Compatibility

A change can be a breaking change when:

- Tightening preconditions.
- Weakening postcondition guarantees.
- Excluding a call path from interception.
- Switching from fail-open to fail-closed or vice versa.
- Changing audit/durable logging rules relied upon by consumers or operations.
- Adding retries to operations with non-idempotent side effects.
- Changing public exception types.
- Changing when an async task is deemed successful.
- Requiring consumers to use a proxy factory instead of direct construction.

Evaluate compatibility by **external behavior**, not merely compile-time APIs.

## 22. Contracts for Asynchronous Operations

A method may return `CompletableFuture<Receipt>`. The contract must separate:

1. **Method-return contract:** returns a valid Future and schedules work properly.
2. **Completion contract:** if the Future completes normally, `Receipt` meets postconditions; if exceptionally, errors and state satisfy exceptional guarantees.
3. **Cancellation/timeout contract:** does cancelling prevent unstarted side effects, or merely stop waiting?
4. **Context contract:** how are trace/actor/transaction contexts propagated and cleaned up?

An after-returning advice on method execution usually observes only **returning the Future**, which does not prove the task finished. Telling consumers "post-success verified" when the checker runs only upon Future creation is misleading.

### 22.1. Do Not Promise Callback Ordering Without Constraints

Two async callbacks registered in order A then B will not necessarily run in order A then B across all schedulers/APIs. If the contract requires ordering, use proper sequencing mechanisms and test on the target environment.

## 23. Contracts Under Concurrency, Recursion, and Reentrancy

An interceptor can be invoked concurrently by multiple threads. If it stores `currentRequestId` in a shared mutable field without scope management, events from two invocations can be tagged with the wrong request.

Document:

- Are the handler/advice thread-safe?
- Which state is singleton vs. per-invocation?
- Are locks used; what are lock orders and deadlock risks?
- Can an operation call itself recursively?
- Can an advice trigger itself because a logger/cache/client also matches the pointcut?
- Can an invocation be re-executed by retry?
- Are snapshots/invariants guaranteed atomic or best-effort monitoring?

Publish a "thread-safe" contract only when the implementation is designed and tested for it. AOP weaving or dynamic proxies **do not automatically make a target thread-safe**.

### 23.1. Avoiding Interception Loops

```text
AuditAdvice
   -> auditLogger.log()
       -> same pointcut
           -> AuditAdvice ...
```

If the logger is also intercepted, recursion or inflated advice counts can occur. Technical documentation must describe exclusions and reentrancy policies; consumers need to know about any observable observability/performance shifts.

## 24. Contracts for Enabling, Disabling, and Reconfiguring

An aspect is sometimes toggled via profiles, feature flags, or module deployments. Contract docs must avoid claiming behavior is "always active" if it can be turned off at runtime.

Distinguish:

- **Non-disableable public invariants:** e.g., mandatory data bounds.
- **Configurable policies:** logging/metrics/tracing or enhanced checks.
- **Fail-open/fail-closed:** outcome when the aspect's dependency is unavailable.
- **Hot reload:** do config changes apply to in-flight invocations or only new ones?
- **Rollout/rollback:** how do you tell which policy version a request traversed?
- **Consistency:** can the same request across instances hit differing configs?

If a business guarantee is enforced solely by an advice that can be disabled, consumers **must not be promised** an unconditional guarantee.

### 24.1. Configuration Auditability

Include version/build/config IDs to link runtime events with the active contract document. A run may execute an older artifact or load a class before weaving activated; never infer production behavior solely from current source files.

## 25. Putting Contracts into Automated Tests

Criteria table:

| Scenario | What Consumers Must Observe |
| --- | --- |
| Valid input, managed method | Appropriate advice runs; target runs the contracted number of times |
| Input violates precondition | Published error; target does not run if policy promises so |
| Normal return | Result and state satisfy public postconditions |
| Target throws error | Error preserved/translated per contract |
| Post-target advice throws | Not mislabeled as business error; side effects accounted for |
| Around returns fallback | Fallback value has its own contract, no fake success |
| Around skips `proceed` | Target/inner advice do not run as documented |
| Retry | Attempt counts, retryable errors, and idempotency hold |
| Does not match pointcut | No out-of-scope advice runs |
| Direct target call | Identified as bypass if proxy-based |
| Self-invocation | Matches actual proxy/weaving coverage |
| Concurrent invocations | Contexts, state, and correlation never mix |
| Future completion | Method return not confused with task completion |
| Audit sink fails | Fail-open/fail-closed honors commitment |
| Policy disabled | Behavior matches disabled-mode contract |
| Aspect upgrade | Checks for breaking changes in scope/exceptions/results |

### 25.1. Verify Contracts with Events, Not Only Return Values

When a target returns the same result on both direct and proxy calls, asserting only the return value misses whether the aspect failed to run. Use an event collector/counter in tests to confirm:

- How many times did `before` run?
- On which branch did `afterReturning`/`afterThrowing` run?
- Did the target execute or not?
- Were pre/post snapshots taken for the right invocation?
- Did advice run for an out-of-scope method?

### 25.2. Test at the Real Boundary Environment

A unit test instantiating the target with `new` differs from an integration test receiving a managed proxy. When a contract requires interception, test setup must mirror **the real allocation/reference path and configuration**, plus include negative tests for bypasses.

## 26. Common Documentation Mistakes

**"The aspect runs before every method."** Too broad; omits join point limits, scope, guards, and bypasses.

**"Audit ran means the event is persisted forever."** Uncertain if only placed in a queue or buffer.

**"On error, the operation did not execute."** Can be false if failure occurred after side effects or when commit state is ambiguous.

**"All aspects are transparent."** False under short-circuiting, retries, result translation, security rejections, or exception masking.

**"The result always matches the target."** False if advice modifies results or returns fallbacks.

**"Signature didn't change, so the contract didn't change."** False if pointcuts, precedence, or configuration changed.

**"The proxy protects the whole class."** False if callers access the raw target or self-invocation skips the interceptor.

**"After-returning means the async task succeeded."** It may only mean the method returned a Future.

**"Logging errors never affect business logic."** True only if the implementation and failure policy genuinely guarantee it.

**"`ContractViolation` always means the caller was wrong."** Postcondition or invariant violations can be implementation or advice bugs.

**"An exception means state rolled back."** No; rollback requires an actual mechanism and guarantee scope.

**"We have docs, so we don't need tests."** No; contracts are promises, while tests and operations are proof of fulfillment.

## 27. Self-Study Questions

### 27.1. Pointcut Matches Yet Advice Does Not Run

`Publication.publish` has a matching signature, yet the caller runs `new Repository()` and calls it directly. What documentation is missing?

**Answer:** Interception boundaries and bypass paths. If the policy applies only via proxy, publish that callers must use the managed proxy/factory to receive guarantees.

### 27.2. Audit Fails After Business Success

The target wrote data, and an after audit advice throws an error. The caller receives an exception. Can you publish "no data is written when an exception occurs"?

**Answer:** No, unless a true strong guarantee covers that case. Describe side effects that may already have occurred and strategies for checking state/retrying.

### 27.3. Tightening Preconditions

An API previously accepted ids with whitespace; after adding a checker, only trimmed strings are allowed. Is this a backward-compatible change?

**Answer:** Not necessarily; it can be a breaking behavioral change because previously valid callers get rejected.

### 27.4. Retries and Invocation Counts

An around advice retries up to three times. Can the contract state "target is invoked exactly once"?

**Answer:** No. Document the maximum attempt count and retry conditions, especially when the target has side effects.

### 27.5. Exception Translation

The target throws `IOException` while the aspect exposes `DomainUnavailable`. What do consumers need to know?

**Answer:** The public exception type, whether data/cause is preserved, post-failure state, and retry/cancellation rules.

### 27.6. Future Completion

A method returns `CompletableFuture`; after-returning advice logs "success". Is the operation guaranteed to have completed successfully?

**Answer:** No. Separate completion contracts and monitoring of the actual stage/task are required.

### 27.7. Invariants Across Multiple Aspects

An inner aspect mutates state and an outer aspect modifies the result. A checker placed inside the method body checks only the initial state. Is that enough to prove the public contract?

**Answer:** No. Verify the composed contract at the proper boundary and add dedicated checks for preserved side effects/invariants.

### 27.8. Disabling Checkers

A configuration allows disabling the contract aspect in production. May documentation claim "every call is always validated by the aspect"?

**Answer:** No. State the enable/disable conditions or enforce mandatory validation at an un-disableable boundary.

### 27.9. Concurrent State

Two threads modify a counter while the checker reads `old` and `new`. Does a failed comparison alone prove a business bug?

**Answer:** Not yet. The contract must clarify consistency/atomicity of snapshots and mutations.

### 27.10. Transparency

A metrics-only aspect occasionally throws its own exception when the sink is unavailable. Does it still satisfy "does not affect business outcomes"?

**Answer:** No, if the auxiliary exception escapes to callers instead of being handled per a published best-effort policy.

## 28. Checklist for Publishing Consumer Contracts

- [ ] Aspect name, version, owner, and purpose are stated.
- [ ] Join point kinds, inclusions/exclusions, and runtime guards are explicit.
- [ ] Weaving/proxy boundaries and bypass paths are stated.
- [ ] Target, aspect, and composed/public API contracts are distinguished.
- [ ] Preconditions are written in terms of caller-observable inputs and context.
- [ ] Rejection behavior, error types, and whether the target runs are specified.
- [ ] Verifiable normal postconditions are written.
- [ ] Separate exceptional guarantees are written without assuming default rollback.
- [ ] Invariants and when they must hold are stated.
- [ ] Whether the aspect modifies args, results, or errors is explicit.
- [ ] Whether around advice short-circuits, retries, or falls back is explicit.
- [ ] Precedence among dependent aspects is documented.
- [ ] Side-effect types and their failure semantics are documented.
- [ ] "Sent" vs. "durably persisted" is distinguished for audits/logs.
- [ ] Sensitive-data protection policies exist for traces and logs.
- [ ] Method return is distinguished from asynchronous completion.
- [ ] Actual concurrency/reentrancy guarantees are stated.
- [ ] Enable/disable settings, fail-open/fail-closed behavior, and operational limits are documented.
- [ ] Positive, negative, bypass, error, retry, and multi-aspect tests exist.
- [ ] Release notes exist for every behavioral change affecting consumers.
- [ ] No unmeasured performance figures are promised.
- [ ] `throws` signatures and exception wrapping are verified with Java proxies.
- [ ] Evidence comes from real call paths, not just static pointcut matching.
- [ ] Documentation alone is not relied upon to enforce mandatory security policies.
- [ ] Consumers can identify the exact contract version active in their environment.

## 29. Conclusion

**Documenting aspect contracts for consumers** means publishing the behavior of the **entire composed execution path**, including what callers must satisfy, what the system guarantees, what changes advice introduces, and where interception boundaries stop.

Good documentation does not stop at "this aspect is for logging" or "the pointcut selects publish". It answers in testable terms: **when it runs, who gets called, which results/exceptions appear, which side effects occur, whether retries or bypasses are possible, and whether policies still hold when multiple aspects compose**.

Whenever an aspect can alter arguments, block operations, return fallbacks, or change results or errors, it is **part of the API contract** and must be reviewed, versioned, and tested alongside business code. Accurate contracts help consumers use the system safely, help operators trace failures, and let AOP evolve without unexpected breaking changes.
