# Advice Unexpectedly Changes Outcomes or Swallows Errors

## 1. Problem: business outcomes are altered when passing through an aspect

In Aspect-Oriented Programming (AOP), **advice** is behavior that runs at or around a **join point** selected by a **pointcut**. Advice commonly handles logging, timing, authorization checks, auditing, retries, or error normalization. Those concerns can strongly influence a business call even when the target method's own code has not changed.

A hard-to-spot pitfall is advice **accidentally changing the return value** or **catching an error and returning a fake success**. For example:

- The target method returns confirmation code `CONFIRMED:A-1`, yet around advice always returns `OK`.
- The target method throws `IllegalArgumentException` due to missing input, yet advice catches it and returns `OK`; the caller thinks the operation succeeded.
- Advice returns `null` while the caller expects a primitive type or a mandatory non-null value.
- Advice converts an exception into a generic one and drops the cause, leaving outer layers unable to distinguish validation errors, transient failures, and fatal errors.
- Advice throws an error during logging or cleanup, masking the target's original exception.

**Lesson goal:** pinpoint exactly where the contract is altered, understand how advice controls continuation, reproduce the bug in Java 17+, design intentional error-handling policies, and write tests guarding return values, exceptions, side effects, and invocation counts.

**Scope:** fundamental and advanced AOP principles applicable across many proxy or weaving models. Examples use a JDK dynamic proxy to make the control path clearly visible; do not equate it with all AOP tools.

## 2. The observable contract of a call

When judging whether an advice is right or wrong, do not just ask "does the program run?" First define the **join point's contract** from the caller's perspective:

1. **Input preconditions:** types, accepted values, permission checks, and initial state.
2. **Return value:** type and semantics of the result, nullability, object identity, and required data.
3. **Exceptions:** declared error types, message/cause to preserve, when the caller must observe the error.
4. **Side effects:** writing data, sending notifications, consuming queues, once-only vs. repeatable execution.
5. **Control flow:** how many times does the target method run; may advice skip or re-invoke the target?
6. **Non-functional properties:** tracing, timing, audit, and consistency requirements under concurrent calls.

A **business-transparent** advice must preserve everything its policy is not permitted to change: success values, exceptions, execution count, and side effects. Typical logging advice should observe and forward the result or error. Conversely, an aspect that *intentionally* retries, caches, authorizes, falls back, or translates exceptions may alter behavior; however, that change must be stated as a contract, never occur implicitly.

| Target outcome | Advice designed only to log | Symptom of buggy advice |
| --- | --- | --- |
| Returns object `X` | Record event then return exact `X` | Returns a different value, loses metadata, or changes identity |
| Returns valid `null` | Preserve `null` | Replaces `null` with a dummy object or throws an unspecified error |
| Throws exception `E` | Log error then rethrow `E` | Swallows `E` and returns `OK` |
| Throws `E` with cause | Preserve `E`/cause, or wrap per policy | Creates a new error without attaching cause |
| Produces exactly one side effect | Does not trigger target again on its own | Calls `proceed` twice, causing duplicate writes |

Some AOP systems have after-returning or around advice with varying degrees of control over outcomes. Actual capabilities depend on the tool. **Do not assume all advice kinds share the same authority to alter returns or exceptions**; when outcomes must change, verify the semantics of the advice kind and engine in use.

## 3. Why is around advice the easiest to break contracts with?

With around advice, continuing execution is commonly represented by an action such as `proceed`/continuation. Conceptual model:

~~~text
caller
  |
  v
around advice
  |-- code before proceed
  |-- proceed() --------> inner advice / target
  |                         |
  |                         +--> value or Throwable
  |-- code after proceed / catch / finally
  |
  +--> return or throw ------------> caller
~~~

Crucial point: **the value leaving the advice is what the advice returns**, not automatically what the target returned. Target exceptions will not reach the caller if the advice catches them and completes normally. There are four fundamental control choices:

- **Do not call `proceed`:** target does not execute; may be valid for authorization denial or cache hit.
- **Call `proceed` once:** typically fits logging/timing; still capable of altering returns or exceptions.
- **Call `proceed` multiple times:** re-executes the rest of the chain; can fit retry, at the risk of duplicate side effects.
- **Call `proceed` then produce a different value/exception:** can be completely intentional (fallback/translation), yet breaks transparency if not part of the contract.

### 3.1. Three bugs differing by only a few lines

Abbreviated examples using continuation notation; these are **illustrative snippets**, not standalone programs:

~~~java
// Wrong: discards real result and replaces with a constant.
Object rewrite(Proceed next) throws Throwable {
    next.call();
    return "OK";
}

// Wrong: hides validation error with a fake success result.
Object swallow(Proceed next) throws Throwable {
    try {
        return next.call();
    } catch (IllegalArgumentException failure) {
        return "OK";
    }
}

// Right for observational policy: preserves result/error.
Object transparent(Proceed next) throws Throwable {
    try {
        Object result = next.call();
        logSuccess();
        return result;
    } catch (Throwable failure) {
        logFailure(failure);
        throw failure;
    }
}
~~~

In the last snippet, `logSuccess`/`logFailure` are **assumed helper functions** with no definitions shown. Even though result handling is headed in the right direction, real code must still account for failures in the logging system itself, otherwise a logging failure could replace the business error. The complete program in Section 5 uses `System.out` for illustration and includes run commands.

### 3.2. `return` inside `finally` can overwrite both `return` and `throw`

Java allows `return` inside `finally`, yet this is usually a severe trap:

~~~java
Object dangerous(Proceed next) throws Throwable {
    try {
        return next.call();
    } finally {
        return "OK"; // Overwrites either a return value or a propagating exception.
    }
}
~~~

This snippet illustrates using the `Proceed` interface from Section 5. Regardless of what `next.call()` returns or throws, a `finally` block with `return` forces the method to complete with `"OK"` (barring abnormal events like JVM termination). A similar case is **throwing a new exception inside `finally`**, masking the in-flight result or error.

Trying to write an advice that "always returns a good result" often produces **false success**: the business operation actually failed, yet the caller no longer has information to roll back, report the error, or retry properly.

## 4. Scenarios of erroneously altering return values

### 4.1. Discarding the result of `proceed`

The most obvious mistake is calling `proceed` so the target runs, then ignoring its return value and returning a default value. When the caller uses `String`, the bug can be hard to notice because both `"OK"` and `"CONFIRMED:A-1"` are type-valid. When the caller uses `Boolean` or a status code, the wrong return value can alter business decisions.

**Symptom:** logs inside the target show the right return value, yet the caller receives different data; a debugger stopped at the target shows a different value than the final one.

**How to find:** log or assert the value right before target `return`, after each advice's `proceed`, and right at the caller; do not inspect only one end of the call path.

### 4.2. Uncontracted casting and `null`

Advice may return an object incompatible with the method's return type. With proxies or generated code, the caller can hit `ClassCastException` when the result is cast, or `NullPointerException` when unboxing `null` to a primitive type. **The stack trace location** may point to the proxy/caller class, while the root cause is the advice returning an unsuitable value.

Non-standalone illustrative snippet:

~~~java
// Suppose the real join point declares returning int.
Object wrongResult(Proceed next) {
    return null; // Risk of null unboxing or violating non-null contract.
}
~~~

Do not "fix" this by wrapping every return into a `String`. Preserve the target method's type and semantics. If the public API type actually changes, that is an API-level contract change, not a secret advice policy.

### 4.3. Mutating or replacing the returned object

Advice may clone, wrap, cache, or mutate the returned object. Callers may rely on identity, immutability, version fields, or metadata stripped by swapping objects. Even if `toString()` yields identical text, identity checks or resource lifecycles may already differ.

**Diagnostic question:** is the advice merely observing the result or tasked with transforming data? Without a transformation requirement, avoid mutation and return the exact object from `proceed`.

### 4.4. Return values of asynchronous calls

A method returning `CompletionStage`, `Future`, or a deferred-result object has two distinct moments: **returning the handle** and **completing the inner computation**. Around advice wrapping only the moment the handle is returned may not yet know final success or failure.

If advice catches around `proceed` while the failure happens later when the future completes, that `catch` will not catch the error. Likewise, turning a `CompletionStage` into a directly returned `String` breaks types and semantics. Transforming async errors must follow the abstraction's contract and preserve cancellation, completion, propagation, and execution context.

## 5. Java 17+ MRE: contrasting buggy advice and contract-preserving advice

This is a standalone program requiring no libraries outside the JDK. It separates the `CheckoutImpl` target, advice contract, proxy wrapper, and observer function to show **the real value, the altered value, and the swallowed exception**.

**Save the code verbatim in `AdviceOutcomeDemo.java`:**

~~~java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Proxy;

public class AdviceOutcomeDemo {
    interface Checkout { String confirm(String id); }

    static final class CheckoutImpl implements Checkout {
        @Override public String confirm(String id) {
            if (id.isBlank()) throw new IllegalArgumentException("missing id");
            return "CONFIRMED:" + id;
        }
    }
    @FunctionalInterface interface Proceed { Object call() throws Throwable; }
    @FunctionalInterface interface Advice { Object around(Proceed next) throws Throwable; }
    static Checkout wrap(Checkout target, Advice advice) {
        return (Checkout) Proxy.newProxyInstance(
            Checkout.class.getClassLoader(), new Class<?>[] {Checkout.class},
            (proxy, method, args) -> advice.around(() -> {
                try { return method.invoke(target, args); }
                catch (InvocationTargetException wrapper) { throw wrapper.getCause(); }
            }));
    }
    static void observe(String label, Checkout service, String id) {
        try { System.out.println(label + " -> " + service.confirm(id)); }
        catch (IllegalArgumentException failure) {
            System.out.println(label + " -> ERROR:" + failure.getMessage());
        }
    }
    public static void main(String[] args) {
        Advice rewrite = next -> { next.call(); return "OK"; };
        Advice swallow = next -> {
            try { return next.call(); }
            catch (IllegalArgumentException failure) { return "OK"; }
        };
        Advice transparent = next -> {
            try {
                Object value = next.call();
                System.out.println("AUDIT success");
                return value;
            } catch (Throwable failure) {
                System.out.println("AUDIT error=" +
                        failure.getClass().getSimpleName());
                throw failure;
            }
        };
        observe("plain-valid", new CheckoutImpl(), "A-1");
        observe("rewrite-valid", wrap(new CheckoutImpl(), rewrite), "A-1");
        observe("plain-invalid", new CheckoutImpl(), "");
        observe("swallow-invalid", wrap(new CheckoutImpl(), swallow), "");
        observe("safe-valid", wrap(new CheckoutImpl(), transparent), "A-1");
        observe("safe-invalid", wrap(new CheckoutImpl(), transparent), "");
    }
}
~~~

Commands to run on JDK 17 or later, inside the directory containing the file:

~~~bash
javac AdviceOutcomeDemo.java
java AdviceOutcomeDemo
~~~

**Stdout verified by compiling/running on JDK 21:**

~~~text
plain-valid -> CONFIRMED:A-1
rewrite-valid -> OK
plain-invalid -> ERROR:missing id
swallow-invalid -> OK
AUDIT success
safe-valid -> CONFIRMED:A-1
AUDIT error=IllegalArgumentException
safe-invalid -> ERROR:missing id
~~~

**Explanation of each observation:**

- For **plain-valid**, the target returns the proper data: `CONFIRMED:A-1`.
- For **rewrite-valid**, the target still executes normally, yet the advice calls `next.call()`, discards the result, and returns `OK`. The caller never learns the original confirmation outcome.
- For **plain-invalid**, an empty `id` triggers `IllegalArgumentException("missing id")`; the caller receives the proper error.
- For **swallow-invalid**, the advice catches `IllegalArgumentException` and returns `OK`. From the caller's standpoint, failure has turned into false success.
- For **safe-valid**, the advice records the audit and returns the target's exact `value`.
- For **safe-invalid**, the advice logs the error type and rethrows the exact `Throwable`; the caller still sees the `missing id` message.

The **wrap** helper creates a JDK dynamic proxy for the `Checkout` interface, using reflection to invoke the target. `Method.invoke` wraps errors thrown by the target in `InvocationTargetException`, so the interceptor must unwrap `wrapper.getCause()` for the advice to see the original exception. This is specific to the reflection call path in this example, not a universal exception-wrapping rule for all AOP engines.

**Scope of proof:** the example has one advice per proxy, one sequential call, no persistent side effects, and deterministic error generation. It proves how around advice controls returns/exceptions via continuation. It does not prove pointcuts, ordering of multiple aspects, weaving, multi-threaded retries, or real access control.

## 6. Swallowing errors: why is it more dangerous than a wrong log?

"Swallowing an error" occurs when an exception or failure state that ought to reach the caller is **intercepted by advice and terminated normally**. Catching an exception to log it is not wrong by itself; the bug lies in the next decision when the advice is expected to be transparent.

Trace the flow below:

~~~text
caller
  |
  v
Advice.around
  |
  +---- proceed() --> Target
                      |
                      +---- throws IllegalArgumentException
  |
  +---- catch IllegalArgumentException
          |
          +---- return "OK" --> caller sees success
~~~

Consequences can include:

- **Broken business protocol:** the caller marks an operation as succeeded even though the target updated nothing.
- **Lost error-handling decisions:** outer layers cannot return proper error codes, alert users, or retry per rules.
- **Misleading monitoring:** false success rates rise and error rates drop even though real errors keep occurring.
- **Wrong transaction/side-effect control:** outer code continues down a success branch that may trigger actions that must not happen.
- **Hard investigation:** target logs show an error, while caller responses/returns report success.

There are cases of **intentionally** turning an error into a fallback value, such as a cache miss or handling a specific error in the contract. Those require specifying clearly **which error types may be caught**, what the fallback value means, whether it counts as success, and whether a separate metric must be recorded. Never equate a designed fallback with accidentally swallowing errors.

### 6.1. Overly broad `catch`

Advice shaped like "catch `Throwable` and return `null`" often hides many unrecoverable errors. Catching `Exception` can also sweep up programming bugs outside expected business errors. Even catching the exact type can still be wrong if it is an error the caller is required to observe.

**Principle:** handle only when an explicit recovery contract exists; otherwise **rethrow**. Do not turn every exception into an `OK` status just to avoid displaying stack traces.

### 6.2. Catching the right error, throwing the wrong one

The snippet below is **illustrative code** using the `Proceed` type from Section 5:

~~~java
Object loseCause(Proceed next) throws Throwable {
    try {
        return next.call();
    } catch (IllegalArgumentException original) {
        throw new IllegalStateException("failed"); // Loses cause link.
    }
}
~~~

If an error type must be translated under a clear contract, preserve the cause:

~~~java
Object translate(Proceed next) throws Throwable {
    try {
        return next.call();
    } catch (IllegalArgumentException original) {
        throw new IllegalStateException("invalid request", original);
    }
}
~~~

In the second variant, the caller receives `IllegalStateException` instead of `IllegalArgumentException`: **this is still a behavior change**, valid only if the API or error-translation policy permits it. Keeping the cause helps tracing, yet does not by itself turn that translation into "transparent" behavior.

### 6.3. Failing to notice secondary errors from cleanup/logging

If the target throws error `E1` and then the advice's `finally` branch throws error `E2`, `E2` can become the propagated error and mask `E1`. Consequently, resource-cleanup or audit-logging code needs its own policy for secondary failures.

In code managing multiple errors directly, secondary errors can be attached via `Throwable.addSuppressed` when appropriate and while keeping the primary error. However, do not arbitrarily call `addSuppressed` on library `Throwable` instances or shared objects; understand ownership rules and avoid creating cause cycles. Java's `try-with-resources` mechanism also follows suppressed-exception rules to preserve the primary failure when closing resources fails.

### 6.4. Checked, unchecked exceptions, and proxies

A JDK dynamic proxy can wrap an **undeclared checked exception not listed in the interface signature** inside `UndeclaredThrowableException` if the `InvocationHandler` lets that exception escape. This is a proxy-contract wrapper, not automatically proof that advice "swallowed" an error. Inspect both the wrapper's cause and the method signature. For methods throwing unchecked exceptions as in Section 5's program, the original error can reach the caller directly.

## 7. Analyzing `return`, `throw`, `proceed`, and `finally` precisely

An effective diagnostic technique is instrumenting each advice at four observation points:

- **ENTER:** advice has just started.
- **PROCEED-RESULT:** `next.proceed()` returned normally with value `R`.
- **PROCEED-THROW:** `next.proceed()` threw exception `E`.
- **ADVICE-OUTCOME:** which value did the advice call finally `return` or which exception did it `throw`?

Checklist table:

| `proceed` outcome | Advice outcome | Interpretation |
| --- | --- | --- |
| `return R` | `return` exact `R` | Return-transparent in this test case |
| `return R` | `return S` different from `R` | Return altered; must prove policy permits it |
| `return R` | `throw E` | Advice created a new error or logging/cleanup error masked result |
| `throw E` | `throw` exact `E` | Error propagation preserved |
| `throw E` | `throw F` with `E` as cause | Traceable error translation; must match contract |
| `throw E` | `return R` | Exception handled/fallback; must prove intentional |
| Did not call `proceed` | `return`/`throw` | Short-circuited before target; valid only if policy permits |
| Called `proceed` multiple times | `return`/`throw` | Retry/replay; check idempotency and side effects |

**Distinguish reference from equality:** for immutable values like `String`, content comparison may suffice; for object results, transparency policies typically require returning **the exact reference** produced by the target. When identity cannot be preserved because policy requires wrapping/copying, document the new object type and mandatory properties to retain.

**Be careful with `finally`:** `finally` executes on both `return` and `throw`. Placing `return`/`throw` inside `finally` readily alters an outcome already on its way out. Use `finally` for cleanup that does not alter outcomes, while handling cleanup errors per an explicit policy.

## 8. Multi-aspect interactions: bugs caused by order, not individual advice

A call may pass through a chain **TRACE → RETRY → VALIDATE → TARGET**. Seemingly independent concerns yield outcomes that depend on ordering:

~~~text
Case A: RETRY outside TRANSLATE
RETRY
  TRANSLATE
    TARGET -> IllegalArgumentException
  TRANSLATE -> IllegalStateException
RETRY checks for IllegalArgumentException: mismatch, no retry

Case B: TRANSLATE outside RETRY
TRANSLATE
  RETRY
    TARGET -> IllegalArgumentException
    RETRY can catch the original error to consider retrying
  RETRY returns success or final error
TRANSLATE handles only the final outcome
~~~

This is an illustrative model. Which exception types can and should be retried must be defined by business rules; **do not** automatically treat `IllegalArgumentException` as a transient error. If retry repeats a non-idempotent operation, it can write twice even though the final advice returns success.

When multiple aspects use `catch`/`return`, you must know:
- Which advice is outer and which is inner?
- Is an exception wrapped/translated before reaching the interceptor deciding on retry?
- Was a first-attempt failure already handled or must it reach the caller?
- Is logging advice counting **per attempt** or **per logical request**?
- Can any advice intercept its own call via a pointcut, causing reentrancy?

**Do not infer precedence from class names or file order.** Join point sets, precedence, and advice weaving are determined by the specific AOP engine. Verify with configuration and actual observed traces; if swapping two aspects' order makes a bug vanish, record that as interaction evidence rather than concluding each aspect is individually correct.

## 9. How to reproduce the bug and isolate the offending advice

### Step 1 — Write down the contract before changing code

Write a quantitative statement: for input `X`, the target must return `R`; for input `Y`, the target must throw `E`; side effect `S` executes `N` times. Place the PASS/FAIL criterion at the **caller**, because the caller observes the final outcome.

Example from Section 5:
- `id="A-1"` must return `"CONFIRMED:A-1"`.
- `id=""` must throw `IllegalArgumentException` with message `"missing id"`.
- Audit advice must not turn either outcome into `"OK"`.

### Step 2 — Narrow down to an MRE

Keep one target, one method, one advice, and one deterministic call. Remove network, database, queues, schedules, and wall-clock time if unrelated. Record stack trace, exception type, and target/`proceed` counts. Once one advice is isolated, add the second advice to find interaction bugs.

### Step 3 — Compare five paths

1. Target directly with valid input.
2. Target with advice with valid input.
3. Target directly with invalid input.
4. Target with advice with invalid input.
5. Same conditions after fixing the advice.

This matrix isolates **advice-induced deviations** instead of confusing them with pre-existing target bugs. With multiple aspects, add cases for A only, B only, A outside B, and B outside A.

### Step 4 — Place logs at boundaries

Do not log only in `catch`. Record:
- The value and object type the target actually returns, or the exception it throws.
- The outcome immediately after each `proceed`.
- The final outcome of each advice.
- The outcome observed by the caller.
- Counts of `proceed` and target invocations; logical request/attempt identifiers if retrying.

When testing concurrency, use correlation IDs and controlled synchronization. Do not stitch stack traces from different threads into one synchronous call stack.

### Step 5 — Inspect the actual application mechanism

If using proxies, verify the caller holds the proxy rather than a direct target reference. If using compile-time or load-time weaving, inspect transformed bytecode, weaver version, classloader, and exact join points. A JDK proxy MRE can prove a bug in around logic, yet is insufficient to prove a weaving configuration selected the right methods.

### Step 6 — Change one variable and re-run cases

Modify a single `return` or `catch` branch, then re-run the entire matrix. Avoid editing pointcuts, changing precedence, and altering logic all at once, leaving yourself unsure which factor solved the problem.

## 10. Writing tests to guard the contract

**Do not assert only "no exception thrown."** That is a dangerous assertion for swallowed-error cases: even the buggy advice in our example would pass it.

| Test case | Input | Expected |
| --- | --- | --- |
| Success transparency | Valid data | Returns exact content and type; reference preserved if contract requires |
| Failure transparency | Invalid data | Caller receives error of exact class/cause per contract |
| Advice logging failure | Failing log sink | Outcome follows logging policy; never silently alters business error |
| Null return | Target returns valid `null` | Advice does not replace `null` without policy |
| Primitive return | Target returns `int`/`boolean` | No null-unboxing, type mismatch, or value alteration |
| Multiple `proceed` | Retry advice with fake target | Exact attempt count, side effects repeat only when permitted |
| Nested advice | A wrapping B or B wrapping A | Return/throw, log count, and event order are correct |
| Concurrent calls | Two requests with distinct contexts | No mixing of result/exception/correlation across requests |

### 10.1. Unit testing with fake continuations

Advice can be tested in isolation without an engine:

~~~java
// Illustrative test snippet placed in scope with Advice, Proceed types.
Advice transparent = next -> next.call();
Object marker = new Object();
Object result = transparent.around(() -> marker);
if (result != marker) {
    throw new AssertionError("result identity changed");
}
~~~

This snippet lacks `main`/standalone class declarations; its purpose is to explain the test condition. Another test uses a continuation pre-configured to throw exception `E`, asserting that the advice rethrows **the exact `E`** when policy requires identity preservation.

In real systems, not every advice must preserve `Throwable` identity; an intentional exception-translating advice is tested against the contract for **the new error type and cause**.

### 10.2. Testing swallowed errors without heavy mocks

Use a target throwing `IllegalArgumentException("missing id")`, invoke through advice, and assert that the caller **must receive the exception**. The test fails if the advice returns `"OK"`. For methods with side effects, use a counter/in-memory store to confirm that swallowing an error does not trick the caller into marking success and writing unintended data.

### 10.3. Testing failures of the advice itself

An under-tested case: the advice's log sink, formatter, or metadata extractor throws an error while the target has already succeeded or thrown exception `E`. Build a fake sink throwing a fixed exception; determine whether the aspect's policy is:

- **Fail closed:** failure of a control mechanism must fail the call.
- **Controlled fail open:** an optional observation tool may report via an alternate channel without altering the business outcome.
- **Propagate error:** if error policy requires the caller to know about advice failure.

Do not apply one blanket policy to all aspect types. For access control and mandatory auditing, "just return OK" usually causes severe harm.

## 11. When is altering returns or exceptions valid?

Not every transformation by advice is a bug. AOP allows expressing cross-cutting policies, provided the policy is **specific, scoped, and tested**.

### Authorization

Advice may **skip calling `proceed`** when permissions are invalid. A valid outcome is typically denial or throwing a clear error per contract. Returning a string `"OK"` when unauthorized is clearly wrong.

### Cache

Advice may return a cached result without running the target. This is valid when caching is permitted by the data contract, cache keys are right, out-of-scope data is not leaked, and invalidation is handled properly. A cache hit must not mask errors from operations that are required to execute every time.

### Retry

Advice may call `proceed` multiple times under explicit retry conditions. Must verify idempotency, attempt limits, backoff, and final exception. Do not arbitrarily retry every exception; never conflate "retried" with "succeeded."

### Fallback

Advice may return a fallback value when an error **explicitly listed as recoverable** occurs. The fallback value must be semantically valid, the caller must know degraded status if needed, and metrics must be recorded. A fake-success fallback for write or payment operations is dangerous.

### Exception translation

Advice may translate low-level errors into more meaningful API errors, with complete cause and accurate mapping. For instance, resource-access errors can become service errors; yet translating all errors indiscriminately to `IllegalStateException` destroys purposeful handling.

### Result normalization

Advice may normalize output if **the join point's contract has declared it**, such as text normalization. However, mutating objects with special identity or semantics can break invariants. Never alter return values when the original job is merely tracing/timing.

**General standard:** callers and business owners have accepted the change; join point scope is bounded; changes to return values, exceptions, and side effects are tested.

## 12. Advanced edge cases easily overlooked

### 12.1. Wrong `return` position after multiple `proceed` calls

An advice may call `proceed` twice, getting `R1` then `R2`, yet return `R1` or return a constant. When the target is non-idempotent, side effects can occur twice while the caller sees only one result. Record each attempt separately and specify which outcome is final per retry policy.

### 12.2. Error handling in final advice loses the cause

Proxy layers, reflection, and woven code can reshape stack traces. If advice creates a new `Throwable` without preserving the cause, investigation becomes harder. Read the full trace including `cause` and `suppressed`; distinguish **where the error originated** from **where the error was translated**. A frame in an adapter/proxy alone does not prove the adapter caused the business error.

### 12.3. Catching `Throwable` may include unrecoverable errors

`catch Throwable` is broader than `catch Exception`. In observational advice, catching and **rethrowing** can help record traces; yet doing too much inside `catch`, running logging that can throw, or returning a generic fallback is dangerous. Do not try to recover from every `Error`. Design a failure policy per scenario type.

### 12.4. Errors inside asynchronous calls

With async APIs, a "successful return" may only be returning an incomplete future. An advice logging "success" right after `proceed` may only prove the future was created. Distinguish errors thrown **synchronously before returning the future** from errors **completing the future in a failed state**. Attaching completion handlers must preserve completion/cancellation and avoid leaking context.

### 12.5. Mutable shared state across requests

If advice stores `lastResult` or `lastError` in a shared field, two threads can overwrite each other's data. The caller then receives the wrong outcome even though every individual target is right. Keep state per invocation, never share mutable results across requests without an explicit concurrency design; test concurrently with different inputs to catch it.

### 12.6. Overly broad pointcut makes advice hit the wrong methods

A fallback advice intended only for read-only queries whose pointcut also matches write operations can swallow write errors. Always test both **join points that must match** and **join points that must not match**. Supported join point sets vary by engine; verify in practice rather than guessing from method names.

## 13. Pre-deployment advice code review workflow

When reviewing an aspect with around advice, trace each branch:

1. **Input/selection:** which pointcuts trigger the advice? Are any unsuitable methods selected?
2. **Enter:** does the advice run pre-checks and throw errors per policy?
3. **Continuation:** is `proceed` called 0, 1, or multiple times; are there bounding conditions and reentrancy guards?
4. **Success:** after `proceed`, is the exact value, type, nullability, identity, or approved transformation contract returned?
5. **Failure:** which exceptions are caught? Are they rethrown, wrapped preserving cause, or fallen back under exact conditions?
6. **Finally/cleanup:** can cleanup code `return`/`throw` and mask the outcome? How are secondary errors handled?
7. **Composition:** is the advice outer or inner relative to other aspects? Can exceptions be translated before reaching retry/audit?
8. **Runtime:** are proxies/weaving applied to the right calls? Have internal calls, async, and classloaders been considered?
9. **Evidence:** do caller-side tests, real outputs/exceptions, side effects, invocation counts, and event logs prove the contract?

In a pull request or design doc, the change description should give a **before–after** case: "Previously, when target threw `IllegalArgumentException('missing id')`, caller received `'OK'`. After the fix, caller receives the exact `IllegalArgumentException` and no false success occurs." Describing from the caller's observation helps reviewers verify the exact objective.

## 14. Common mistakes when trying to fix the bug

| Wrong fix | Why it falls short | How to verify/fix |
| --- | --- | --- |
| Delete `catch` to stop swallowing errors | May drop needed logging, cleanup, or real recovery policy | Rethrow errors that must propagate; keep well-defined recovery branches |
| Always return the value of `proceed` | Breaks intentional authorization/cache/fallback policies | Compare against the specific aspect type's contract |
| Catch then `throw new RuntimeException(e.getMessage())` | Loses cause and type | Preserve cause or rethrow exact `E` when contract requires |
| `return` inside `finally` to guarantee output | Overwrites propagating errors and returns | Use `finally` for cleanup; avoid `return`/`throw` outside policy |
| Swap aspect order and call it fixed | May merely hide symptoms while failing at other join points | Test the precedence matrix and identify root cause |
| Assert only `status=200` or "no error" | Swallowed errors count as success | Assert exact value, exception, and side effects |
| Unit-test advice directly only | Misses misconfigured pointcuts/proxies/weaving | Add integration tests through real call paths |
| Catch all `Throwable` and return fallback | Hides unrecoverable errors | Restrict error types, context, and fallback contract |
| Log plenty without request IDs | Hard to correlate target, advice, and caller concurrently | Correlate via logical-call ID and attempt ID |
| Check return value while ignoring repeated calls | Target may execute twice even if final return is right | Count `proceed`, target, and actual side effects |

## 15. Practice exercises

**Exercise 1 — Catching return rewriting.** In Section 5's program, change `rewrite` to return the result of `next.call()` and re-run. Expect `rewrite-valid` to return `CONFIRMED:A-1`. Explain why the program previously compiled yet was semantically wrong.

**Exercise 2 — Catching swallowed errors.** Change `swallow` to catch and rethrow `failure`. Expect `swallow-invalid` to display `ERROR:missing id`. Write a caller-side assertion so that a "return OK" bug fails the test.

**Exercise 3 — Testing `finally`.** Write an advice whose `finally` contains `return "OK"` wrapping a throwing target. Observe the outcome; then remove the `return` in `finally` and rethrow the error. Explain the reason according to Java's control-flow rules.

**Exercise 4 — Experimenting with multiple aspects.** Add an advice translating `IllegalArgumentException` to `IllegalStateException` with cause; pair it with an advice catching `IllegalArgumentException` specifically. Swap their order, print the event trace, and explain why the same target can yield different outcomes. Do not use that exception as a default production retry example.

**Exercise 5 — Intentional fallback.** Propose a read-only API allowed to return a cached result when the data source temporarily fails. Specify which errors trigger fallback, data staleness limits, how degraded status is signaled, and test that unlisted errors still propagate.

## 16. Checklist for locking down outcome/error-safe advice

- [ ] The join point's contract is described by inputs, returns, exceptions, side effects, and safe repeatability.
- [ ] Determined whether advice is transparent or authorized to transform outcomes/errors per policy.
- [ ] On successful calls, returns the exact value/type/nullability/identity required.
- [ ] On errors, rethrows or translates per contract; preserves cause and suppressed where appropriate.
- [ ] No uncontracted `return` or `throw` inside `finally`/cleanup masking the original outcome.
- [ ] `proceed` count is controlled; retries are bounded and account for idempotency.
- [ ] Pointcuts and precedence are right; no wrong join points selected or self-reentrancy.
- [ ] Advice handles failures of its own logging/audit/fallback per the designed failure policy.
- [ ] Tests cover success, failure, null/special types, multiple advices, and concurrency where relevant.
- [ ] Verified through real AOP call paths; logs/traces can reconcile target outcomes with caller observations.

**Conclusion:** advice is part of the public execution path even though it sits outside business code. The common pitfall is not having a `catch` or `return`, but **failing to preserve the observable contract**: changing values the caller relies on or turning failures into unpermitted successes. Walking every `proceed`/`return`/`throw` branch, comparing target against caller, and locking down behavior with regression tests is the sure way to detect and fix this bug.
