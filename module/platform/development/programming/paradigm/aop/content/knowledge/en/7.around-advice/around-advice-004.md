# Modifying Parameters or Results When Permitted by the Tool in Around Advice

## 1. Nature of modifying data at an interception point

In **Aspect-Oriented Programming (AOP)**, an **around advice** can be placed around a **join point** selected by a pointcut. In models capable of orchestrating execution continuation, around advice receives the authority to decide **whether to continue into the original behavior**, **which data to continue with**, and **which value to return to the caller**. This differs from before advice, which typically runs before the join point without directly owning the continuation mechanism or final return value.

Some AOP languages support calling an operation like **proceed** with new arguments. Some interceptor mechanisms allow modifying the argument list before invoking the target or replacing the return value after the call. However, **there is no universal guarantee that every AOP tool permits modifying parameters, swapping results, or skipping the target**: permissions depend on join point kind, weaving/interception, continuation API, and the tool's type contract.

Conceptual model:

~~~text
Caller passes argument A
        │
        ▼
Pointcut selects join point
        │
        ▼
Around advice receives initial context
        │
        ├─ Inspect A, decide to proceed or stop
        │
        ├─ If proceeding: construct valid argument A'
        │       │
        │       ▼
        │    proceed(A') / invoke(target, A')
        │       │
        │       ▼
        │    Target executes and returns R
        │       │
        └─ May change R into valid R'
                │
                ▼
         Caller receives R'
~~~

There are three **distinct** decisions to learn:

1. **Changing arguments going into the target:** the caller passes A, and the target may receive A' if the mechanism permits.
2. **Changing the result returned to the caller:** the target returns R, and the caller may receive R' if the advice substitutes a valid result.
3. **Skipping or repeating the target:** the advice may skip proceeding, or proceed multiple times in some models; this is not identical to merely altering arguments/results.

Modifying parameters or results **changes the observable behavior of the program**; it is no longer pure logging. Therefore, explicit design requirements and contract tests are required.

## 2. Distinguishing four commonly confused modification types

| Modification type | Example | Guaranteed target receives the change? |
|---|---|---|
| **Reassigning a local variable inside advice** | Changing variable `amount` from 10 to 20 inside advice scope | No; local reassignment does not automatically modify the original call's parameter |
| **Mutating state of a shared mutable object** | Adding an element to a `List` bound from an argument | Target may see changes on the same object, but that is a side effect, not necessarily argument replacement |
| **Replacing the argument upon proceeding** | Calling the proceed mechanism with a new `amount` | Yes, if the tool allows it and the new data is bound in the exact position/signature |
| **Replacing the return value after target runs** | Target returns 50, advice returns 52 | Caller can receive 52 if the tool permits, return type matches, and no outer advice alters it further |

Java example of references:

~~~java
static void inspect(java.util.List<String> values) {
    values.add("marker"); // Mutates the object both caller and target may see.
    values = new java.util.ArrayList<>(); // Changes only the local reference.
}
~~~

This is an illustrative snippet, not a standalone Java program. Java passes **the value of a reference** to parameters. If advice merely reassigns a local parameter, the target does not automatically receive the new reference; to replace an argument at the continuation boundary, you must use the facility provided by the AOP model.

A serious mistake is calling object mutation "safe parameter replacement" and forgetting that the caller still holds a reference to the original object. That can cause long-lived side effects outside the join point.

## 3. How does around advice differ from before, after, and after returning?

| Advice kind | When does it run? | Can it orchestrate target invocation itself? | Can it directly alter the target's return in the usual sense? |
|---|---|---|---|
| **Before** | Before the join point | Normally has no proceed | No; can throw or mutate shared data |
| **After returning** | After normal completion | Does not directly orchestrate target invocation | Normally for observing the result; cannot directly replace return like around |
| **After throwing** | When join point ends with matching exception | Does not directly orchestrate | Usually for observing/logging errors |
| **After/finally** | Upon exiting join point per engine rules | Does not directly orchestrate | No guarantee of altering the result |
| **Around** | Wraps the continuation of the join point | Can decide when/how many times to proceed if engine supports | Can return a different result if API and type contract allow |

"Can" does not mean "should." An around advice meant solely for timing should normally **return the original result and propagate the original exception**, even though technically it has the capability to alter them.

Conversely, an around advice implementing **caching**, **blocking**, **retry**, **clamping values**, **data type conversion**, or **fallback** may have valid reasons to replace arguments or returns. The rationale must be reflected in contracts and tests, not hidden behind a generic name like "advice."

## 4. Continuation authority is a prerequisite for transforming data

`proceed` or an equivalent continuation transfers control into the remainder of the advice chain, potentially through multiple advice before the target. Therefore, separate **ability to read arguments**, **authority to replace arguments on proceed**, **authority to replace the result**, and **authority to orchestrate call count**.

| Decision around continuation | What must be checked |
|---|---|
| **Proceed once** | Target/inner advice receive exact args; results and errors are forwarded or transformed under contract |
| **Do not proceed** | If returning a fallback, it must be a valid result; mandatory target side effects must not be omitted |
| **Proceed multiple times** | Does the tool support it and is the operation safe to repeat? Retry must account for idempotency and effect count |
| **Replace args/result** | Do the API and join point kind allow it? Do types, order, nullability, and business meaning remain valid? |

Specifically, **reassigning a local variable does not automatically replace the argument the target receives**. These boundaries come before diving into data replacement in the sections below—not a promise that every AOP tool provides a uniform `proceed(newArgs)` call.

## 5. Modifying input arguments: what steps are involved?

Consider a method:

~~~java
int charge(int units);
~~~

This is an illustrative declaration. A technical policy might require **capping `units` at a maximum of 5** before proceeding.

Sequence:

1. Receive the value passed by the caller, e.g., `units = 9`.
2. Validate data type, range, validity/unit semantics.
3. Compute the new value, e.g., `min(9, 5) = 5`.
4. Proceed to call the target **with 5**, if the engine permits replacing arguments.
5. Target executes on value 5, not 9.
6. Advice can observe or subsequently transform the result.

Key point: step 4 **must actually pass 5 along the continuation path**. Simply printing "normalized = 5" or reassigning a local variable does not guarantee the target receives 5.

### 5.1. Correct count and correct position

With the signature:

~~~java
String build(String name, int count, boolean urgent);
~~~

If the mechanism uses an argument array, element 0 must correspond to `name`, element 1 to `count`, and element 2 to `urgent`. Misplacing positions corrupts meaning or fails type checks.

When overloads exist, **method name alone is insufficient** to distinguish signatures. Two overloads may need completely different normalization rules.

### 5.2. Primitives, wrappers, and type conversions

Java distinguishes primitives such as `int`, `long`, `boolean` from reference types such as `Integer`, `Long`, `Boolean`. When an engine uses reflection, primitives may be represented as wrappers inside an `Object` array, yet the final passed value must still be compatible with the method signature.

Do not assume:

- You can pass `null` for primitive `int`.
- You can pass `String` instead of `int` and Java will auto-parse it.
- You can narrow `long` to `int` without data loss.
- Every conversion valid in Java source is implicitly performed by an interceptor the same way as the compiler.

If conversion is needed, convert with checks, define overflow policies, and re-validate against the method contract.

### 5.3. Reference types and immutable objects

If the caller passes a `String`, you cannot mutate the contents inside that `String`; for the target to see a different `String`, you must swap the reference used at the continuation call. For a mutable `List`, there are two choices with different meanings:

~~~text
Option A: mutate the old list and proceed with that same list
Option B: create a normalized copy and proceed with the new list
~~~

Option A modifies data the caller might still hold; Option B can isolate certain side effects if copied to the right depth and type. Shallow copying only copies the container, not every child object.

### 5.4. Null and validation

`Null` may be a valid value per API or a sign of bad input. An around advice silently replacing `null` with a default can mask bugs or turn a parameter meaning "absent" into fabricated data.

Normalize `null` only when **the API contract** requires or permits it; clearly distinguish "caller did not provide" from "caller provided a default value."

## 6. Modifying the return value: which constraints must be preserved?

Suppose the target returns 50, yet advice adds a surcharge of 2 and returns 52. This is technically valid if:

- Both target and advice return values matching the declared return type.
- The surcharge policy is authorized to apply at that exact point.
- No double-charging occurs when other aspects or wrappers exist.
- If the target throws, you do not accidentally return 52 as if the target succeeded.
- If the target is called multiple times, results and side effects remain consistent.

Pseudocode:

~~~text
around selectedMethod:
    raw = proceed()
    adjusted = raw + surcharge
    return adjusted
~~~

Not every AOP language accepts the exact expression syntax above. The idea is that **advice captures the result from the continuation path and actively chooses the return value**.

### 6.1. Return type must be compatible

| Original method type | Type-compatible modification | Common risks |
|---|---|---|
| **int / long / double** | Return a compatible value of the same type per engine | Overflow, precision loss, currency unit mismatch |
| **String** | Return another `String` | Semantic shift, encoding issues, sensitive contents |
| **Object/interface** | Return an object implementing the required interface | `ClassCastException` or unexpected behavior change |
| **Optional<T>** | Return an appropriate `Optional` | Confusing empty with error/failure |
| **void** | No business return value | Cannot replace with a number or object as in value-returning methods |
| **Future/CompletionStage** | Return a compatible asynchronous result | Advice only alters the wrapper, not necessarily the payload when future completes |

For primitive-returning methods, an interceptor returning `null` or an incompatible object can cause runtime failures. For generics, type erasure and bridge methods can place type checks across different layers; verify against the real engine.

### 6.2. Returning a replacement result without calling the target

If a method has a **cache hit**, advice can return previously stored data per policy. Yet it must return data with the right freshness, key, permissions, and type.

If the target was supposed to increment a business counter, record a transaction, or maintain invariants, skipping the target solely for a cache hit can break the system. Caching around **pure reads or explicitly reusable reads** typically yields easier-to-prove contracts.

### 6.3. Returning a fallback after an exception

An around advice can catch an error from proceed and return a fallback value, if supported by the tool:

~~~text
around:
    try:
        return proceed()
    catch TemporaryFailure:
        return approvedFallback
~~~

This is a decision altering the **exception contract**. If the caller needs to know the operation failed in order to roll back or alert, swallowing the error and returning a default breaks behavior.

Fallbacks must restrict which exception types are handled, acceptability of stale/default data, and how failures are recorded. Never catch every `Throwable` and return a value "to keep the system stable."

## 7. Runnable Java 17 example: transforming arguments, replacing results, skipping the target

To observe control clearly without installing a separate AOP language, the following example uses a **JDK dynamic proxy**. The invocation handler serves to **simulate an around interceptor**: receiving parameters, deciding whether to call the target, modifying parameters before invoking, and altering the value after the target returns.

This is **not a bytecode weaver** and **not a complete pointcut language**. It is a standalone Java example for verifying behavior.

Create the file **AroundTransformationDemo.java**:

~~~java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Proxy;

public class AroundTransformationDemo {
    interface Checkout {
        int charge(int units);
    }

    static final class Core implements Checkout {
        int calls;

        @Override
        public int charge(int units) {
            calls++;
            System.out.println("core: units=" + units);
            return units * 10;
        }
    }

    static Checkout intercepted(Checkout target) {
        return (Checkout) Proxy.newProxyInstance(
                Checkout.class.getClassLoader(),
                new Class<?>[]{Checkout.class},
                (proxy, method, args) -> {
                    int original = (int) args[0];
                    System.out.println("around: original=" + original);

                    if (original < 0) {
                        throw new IllegalArgumentException(
                                "units must be nonnegative");
                    }
                    if (original == 0) {
                        System.out.println("around: skipped");
                        return 0;
                    }

                    int rewritten = Math.min(original, 5);
                    System.out.println("around: proceeding=" + rewritten);
                    try {
                        int raw = (int) method.invoke(
                                target, new Object[]{rewritten});
                        System.out.println("around: raw=" + raw);
                        return raw + 2;
                    } catch (InvocationTargetException e) {
                        throw e.getCause();
                    }
                });
    }

    public static void main(String[] args) {
        Core core = new Core();
        Checkout checkout = intercepted(core);

        System.out.println("request=3");
        System.out.println("result=" + checkout.charge(3));

        System.out.println("request=9");
        System.out.println("result=" + checkout.charge(9));

        System.out.println("request=0");
        System.out.println("result=" + checkout.charge(0));

        System.out.println("request=-1");
        try {
            checkout.charge(-1);
        } catch (IllegalArgumentException e) {
            System.out.println("caught=" + e.getMessage());
        }

        System.out.println("core calls=" + core.calls);
    }
}
~~~

Compile and run:

~~~bash
javac --release 17 AroundTransformationDemo.java
java AroundTransformationDemo
~~~

Exact stdout:

~~~text
request=3
around: original=3
around: proceeding=3
core: units=3
around: raw=30
result=32
request=9
around: original=9
around: proceeding=5
core: units=5
around: raw=50
result=52
request=0
around: original=0
around: skipped
result=0
request=-1
around: original=-1
caught=units must be nonnegative
core calls=2
~~~

**Case-by-case explanation:**

- **charge(3):** advice receives 3, forwards 3 to `Core`; `Core` computes 30; interceptor adds 2; caller receives 32.
- **charge(9):** advice receives 9, caps argument to 5, target sees only 5; `Core` computes 50; interceptor returns 52. This demonstrates **modifying both input and output** on the same pass.
- **charge(0):** advice does not call `method.invoke`; target never runs on this pass, and interceptor returns 0.
- **charge(-1):** advice throws `IllegalArgumentException` before calling target. Exception reaches caller with no normal business result.
- **core calls=2:** only `charge(3)` and `charge(9)` enter `Core`, clearly demonstrating how skip/throw affect target run counts.

If the caller holds a direct reference to **core** and calls **core.charge(9)**, that call goes straight into `Core` and returns 90 because it bypasses the interceptor. Hence, proxy technology applies policies only on paths wrapped by the proxy; never generalize this as "every `charge` call across the entire application is automatically transformed."

In a real billing example, capping quantities and adding surcharges **are solely assumptions to explain the mechanism**. Do not treat these as valid billing policies for real applications; business transformations must be specified by the API owner.

### 7.1. Why must InvocationTargetException be unwrapped?

When Java reflection invokes a target via `Method.invoke`, an error thrown by the target may be wrapped in `InvocationTargetException`. The handler uses **`getCause()`** to pass the more accurate original error to the caller.

Without unwrapping, the caller may see a different exception type than the business contract. Additionally, a dynamic proxy may use `UndeclaredThrowableException` to wrap checked exceptions invalid per interface. This is a risk to watch when designing around interceptors with reflection.

### 7.2. Why can one example demonstrate multiple choices around the target?

The handler does not merely run a before command. It **decides the before portion, the continuation, and the after portion**:

~~~text
Before: receive and inspect original
Decision: throw / skip / proceed with rewritten
Target: runs or does not run
After: read raw and return adjusted
~~~

Those capabilities distinguish around advice from pure before/after.

## 8. General pointcut example with argument-replacing proceed

Below is tool-independent **AOP pseudocode**:

~~~text
aspect QuantityPolicy
    pointcut selected =
        execution of Checkout.charge(int)

    around selected(originalUnits):
        if originalUnits < 0:
            throw InvalidUnits

        if originalUnits == 0:
            return 0

        safeUnits = min(originalUnits, 5)

        raw = proceedWith(safeUnits)
        return raw + 2
end
~~~

When translating to a concrete AOP language, adapt to the tool's exact syntax and semantics. For instance, some systems bind parameters via **args(...)** and let you pass new corresponding values via **proceed**; some APIs provide an equivalent **proceed(newArguments)** method.

Merely mutating the contents of a metadata-provided `args` array does not guarantee the target receives the new array. Some metadata is **read-only**; some request contexts are not method arguments. Verify with examples and tests on your tool version.

## 9. Prerequisites for modifying arguments properly

### 9.1. Choosing the right join point

If selecting a method-call join point, argument replacement attaches to **a call site**. If selecting a method-execution join point, it attaches to **the executed body** per supported mechanism. This distinction matters when:

- A method is invoked by multiple callers.
- An interface has multiple implementations.
- A subclass overrides the method.
- Internal calls or private methods do not pass through a proxy.
- A method has multiple overloads.

Never write a pattern by method name and assume it covers all implementations and all callers.

### 9.2. Matching signature after replacement

If the method is **`charge(int)`** and proceed receives an unconvertible argument type, continuation may fail before the target runs. Test both valid and mismatched-type paths.

With varargs, array parameters, primitive boxing, and generics, understand the interception API's representation. A reflection API may represent varargs as an array in the final position; do not arbitrarily spread it into separate arguments.

### 9.3. Business contracts must not be altered arbitrarily

A method receiving **requestedUnits = 9** yet executing with **5** can easily mislead the caller if it assumes all 9 were processed. Decide whether the API must:

- Return the quantity **actually processed**.
- Explicitly report that the input was capped.
- Reject rather than silently altering input.
- Audit both original and effective values.
- Ensure downstream does not bill 9 for an operation that processed only 5.

For business policy changes, consider placing normalization/validation in the API or an explicit component when transparency matters. AOP fits when a rule is genuinely a cross-cutting concern and automatic application offers clear benefits.

### 9.4. Do not break object invariants

Replacing a reference argument with an object of a compile-time-valid subtype might still violate invariants expected by the target—for example, requiring objects built by a validating factory. AOP does not eliminate these constraints.

## 10. Result contract: what does the caller see?

Visualize three values:

~~~text
Caller provides input A
     │
     ▼
Advice transforms to A'
     │
     ▼
Target computes R = f(A')
     │
     ▼
Advice transforms to R' = g(R)
     │
     ▼
Caller receives R'
~~~

Without further changes, the caller observes the new composite function **g(f(transform(A)))**, differing from **f(A)** of original code. This transformation is testable.

Several situations need clarification:

1. **`void` methods:** advice can run before/after and block the target in supporting models, but cannot return an `int` "success value" in place of a `void` method under normal contracts.
2. **Primitive results:** must match the primitive type, avoiding `null` and wrong boxing.
3. **Reference results:** must guarantee objects conform to caller-expected types and API invariants.
4. **Generic results:** compiler/bytecode may use erasure; fake results may fail when the caller casts or reads elements.
5. **Exceptions:** if the target throws, there is no normal R to transform; fallback requires actively catching matching error types.
6. **Async results:** if the method returns `CompletionStage`, the value at the current boundary is a stage; the business result may arrive only when the stage completes. Decide whether to transform the wrapper or the async payload.

### 10.1. Asynchronous code: transforming results at the right moment

Consider an API returning `CompletionStage<Integer>`. Around advice calls target and receives the stage. Adding 2 directly to the stage makes no sense; to transform the payload, an asynchronous mapping like **`thenApply`** or an interception-API facility may be needed.

This changes other considerations: async exceptions propagate through the stage, cancellation can affect the pipeline, and request context may not automatically cross threads.

If the goal is purely logging, before/after when the method returns a stage logs "task created," not "task completed."

## 11. When multiple around advice wrap the same join point

Suppose there are two aspects:

- **Normalize:** changes A to A'.
- **Fee:** adds 2 to the target's result.

If the nesting order is:

~~~text
Fee(Normalize(Core))
~~~

then `Fee` receives the result after `Normalize` performed the continuation call. If the order is reversed and multiple advice alter arguments/returns, results may differ depending on implementation.

Concrete mathematical example:

~~~text
Core(x) = x * 10
Normalize(x) = min(x, 5)
DoubleResult(r) = r * 2
AddTwo(r) = r + 2

AddTwo(DoubleResult(Core(5))) = 102
DoubleResult(AddTwo(Core(5))) = 104
~~~

Ordering can change business values, so **precedence** must be defined whenever multiple aspects select the same join point. Never infer order from filenames, class loading order, or listing position unless the tool formally specifies it.

If an outer around skips proceed, inner around advice and the target may not run. If an outer around calls proceed twice, inner around advice may run twice. Thus invocation counts in a single advice can differ from API caller counts.

## 12. Exceptions and correctness when changing results

An around advice has three error sources:

1. **Errors raised by the advice itself**, e.g., validating negative input and throwing.
2. **Errors raised by target/proceed**, such as timeouts, data errors, or business exceptions.
3. **Errors while transforming output**, e.g., overflow, invalid cast, or failed post-processing persistence.

When any of the three occurs, clarify the contract:

- Which errors pass unchanged to the caller?
- Which errors are intentionally translated into another error?
- Are fallbacks allowed?
- Must "attempted," "completed," or "failed" events be recorded?
- On retry, can already-committed side effects repeat?

### 12.1. Do not swallow errors broadly

Dangerous pseudocode:

~~~text
try:
    return proceed()
catch any error:
    return defaultValue
~~~

If an error stems from invariant violations or programming bugs, returning a default turns a severe failure into seemingly valid data. Handle only errors permitted by policy; retain error metadata when needed without accidentally erasing failure traces.

### 12.2. Checked exceptions and reflection

When using reflection/proxy APIs, exceptions from the target may be wrapped. If handled improperly, the caller may receive an exception mismatching the declared method signature. An around advice with a valid return type but invalid exception can still break the API contract.

### 12.3. Transactions and atomicity

Modifying parameters or returns can impact consistency once the target writes to storage. If advice changes R after the target commits, the caller might assume a different value was persisted than what actually was. When a transaction boundary wraps an operation, clarify whether advice executes **before, inside, or after** the transaction boundary via wrapping order—do not rely on advice naming appearances.

## 13. Reasonable use cases and cases requiring caution

| Need | How around can be used | Risks to manage |
|---|---|---|
| **Technical input normalization** | Change A to A' at a shared boundary | Does caller know effective value; unintended mutation |
| **Caching in read APIs** | Return cache hit without calling target | Freshness, authorization, invalidation, side effects |
| **Defined fallback** | Catch a specific error type and return R' | Masking severe errors or reporting false success |
| **Bounded retry** | Proceed multiple times on transient errors | Idempotency, duplicate side effects, timeouts |
| **Changing output representation** | Convert a value object to a requested format | Data types, precision, invariants, compatibility |
| **Redaction at data export boundaries** | Strip sensitive content from output | Sufficient coverage, not losing necessary fields |
| **Returning mock results in tests** | Skip target on a test path | Does the test represent production behavior |
| **Fee calculation/domain rules** | Technically can alter input/output | Hidden dependencies, double charging, wrong state; usually belongs in explicit domain contracts |

Apply around when **orchestration authority is genuinely needed**. If you merely want to log start time, before suffices semantically; if you merely want to record errors after the target throws, after-throwing is usually clearer in models supporting it.

## 14. Weaving mechanism dictates data-modification limits

### 14.1. Compile-time or load-time weaving

A weaver can modify bytecode at method call/execution or other join point kinds it supports. Data modification must obey the AOP language's API and binding/proceed rules.

In some cases, an internal call on the same object is still woven if the weaver instruments execution directly; that does not automatically hold across all mechanisms.

### 14.2. Runtime proxy/interception

A proxy applies only when the caller actually invokes through the proxy. If code calls the raw target, the interceptor does not run on that path.

A JDK dynamic proxy relies on interfaces, and its handler receives arguments in reflective invocation representation. Hence it can build new arguments for `method.invoke`, but must not be assumed to intercept static/private/field-access/constructor operations application-wide.

### 14.3. Join point kind and relation to proceed

Method-call, method-execution, constructor, and field-access join points have different continuation contracts. For instance, writing a new field value does not share the same return/argument contract as calling an `int`-returning method. If a tool does not support modifying values on a particular join point kind, never use another kind's syntax expecting it to work.

## 15. Common mistakes

**Mistake 1 — Only reassigning a local variable and thinking the target gets the new parameter.** You must use the proceed/invoke mechanism accepting transformed data, or recognize that only a mutable object underwent side-effect mutation.

**Mistake 2 — Replacing input without checking signature.** `Null` for primitive, wrong argument order, wrong overload, or incompatible type can trigger runtime exceptions.

**Mistake 3 — Returning a result incompatible with the return type.** Returning `String` for an `int` method or `null` for `int` breaks the contract.

**Mistake 4 — Applying surcharges twice due to overlapping advice.** When a policy runs at multiple boundaries, callers may receive unexpected totals; pick one concern owner and verify invocation count.

**Mistake 5 — Skipping a target that has mandatory side effects.** Caching/short-circuiting is safe only when the contract permits.

**Mistake 6 — Retrying non-idempotent operations.** One caller call can run the target multiple times; deduplication, bounded counts, and retryable-error classification are required.

**Mistake 7 — Swallowing every exception and returning a fallback.** Distorts failure semantics and hinders diagnostics.

**Mistake 8 — Mistaking a `Future`-returning method for completed business work.** The value at the return boundary may represent still-running work.

**Mistake 9 — Failing to check direct calls bypassing the proxy.** A pointcut or interceptor working at one boundary does not prove all other call paths are covered.

**Mistake 10 — Overusing around for every concern.** Orchestration power increases reading/testing difficulty; simpler before or after may fit better.

**Mistake 11 — Relying on undefined aspect order.** When two advice both alter returns, the outcome can depend on wrapping order; define precedence and test it.

**Mistake 12 — Transforming sensitive data without control.** Logging original input can expose secrets; transformations/redactions require clear policies, coverage, and auditing.

## 16. Safe design workflow for a data-modifying around advice

**Step 1 — Write the original contract.** Which inputs does the method accept, what outputs does it return, which exceptions are permitted, and are there side effects?

**Step 2 — Define the transformation.** For example: input capped at 5; output plus 2; explain what the modified data means.

**Step 3 — Identify the join point kind.** Method call or execution? Which object executes? Which callers and implementations fall under the policy scope?

**Step 4 — Verify engine capabilities.** Can arguments be bound? Can proceed be invoked with new values? Where are return types and exceptions checked?

**Step 5 — Define continuation count.** Default to exactly once if only transforming. If skipping/retrying, specify clear conditions.

**Step 6 — Ensure type compatibility.** Primitives, references, generics, varargs, `null`, overloads, and return types must be tested.

**Step 7 — Handle errors specifically.** Distinguish advice errors, target errors, and output transformation errors.

**Step 8 — Check multi-aspect ordering.** Use valid precedence if results depend on wrapper order.

**Step 9 — Check concurrency and data.** Does advice hold shared state? Does it mutate caller-held input objects? Does it log secrets?

**Step 10 — Verify real paths.** Test via the actual proxy/weaving, both matching and non-matching pointcuts, bypass paths, and self-invocation if applicable.

## 17. Recommended test matrix

| Scenario | What to prove |
|---|---|
| Normal input | Target receives exact argument; caller receives exact result |
| Input needing normalization | Target actually receives new value, not merely logged as new |
| Rejected input | Target is not called, exception propagates properly |
| Skip policy | Target causes no side effects, return is valid |
| Target throws | Advice does not accidentally turn error into success |
| Output transformation | Returned value has valid type, no double transformation |
| Primitive/null/generic | No unexpected boxing/casting errors |
| Concurrent calls | No cross-request data leaks, counters accurate |
| Nested around advice | Order clear and composite transformation accurate |
| Retry | Target count, idempotency, and retry limits accurate |
| Caller holds raw target | Know exactly when interceptor is bypassed |
| Internal calls | Verify proxy limits or bytecode weaving coverage |
| Asynchronous return | Payload transformed at right moment and errors preserved |
| Non-matching pointcut | No out-of-scope transformation |

A single assertion checking only `result` is insufficient. For example, `result = 52` could come from target receiving 5 and fee +2, or from an entirely different calculation path. Record **the argument the target actually received**, **target execution count**, **target return value**, **caller received value**, and **exceptions**.

## 18. Practice exercises

**Exercise 1.** Caller passes 9. Advice creates a local variable `effective = 5` but calls `proceed` without passing the new value in a model requiring `proceed(args)`. Does the target receive 9 or 5?

**Answer:** Target can still receive 9. For the target to receive 5, you must pass 5 properly into the continuation path.

**Exercise 2.** Target returns 50, around advice adds 2. An outer around doubles the result. Why could the outcome be 104 instead of 102?

**Answer:** Different wrapping orders: `(50 + 2) × 2 = 104`, whereas `(50 × 2) + 2 = 102`.

**Exercise 3.** Advice skips calling proceed and returns a cached value. Is behavior guaranteed equivalent to the target?

**Answer:** No. If the target has side effects, access checks, or underlying data changed, short-circuiting can break the contract.

**Exercise 4.** Advice catches every exception and returns 0. What is dangerous?

**Answer:** The caller does not know the real operation failed; programming bugs or severe failures can be disguised as valid results.

**Exercise 5.** A method returns `CompletionStage<Integer>`. Around advice wants to add 2 to the real return value. Can it just cast the stage to `int` and add 2?

**Answer:** No. You must transform the stage's result via an appropriate async mechanism while preserving exceptions and cancellation.

**Exercise 6.** An aspect is implemented with a JDK dynamic proxy. Caller invokes the target directly. Does the proxy's pointcut change parameters on that path?

**Answer:** No. Direct calls do not pass through the proxy interceptor.

**Exercise 7.** A before advice mutates a `List` and an around advice replaces the argument with a new `List`. Do both actions have the same effect on the caller?

**Answer:** Not necessarily. Mutating the old `List` can affect the object the caller holds; replacing the reference in `proceed` uses a different `List` and leaves the old one unchanged.

**Exercise 8.** An around advice calls `proceed` twice for retry. A metric counts 2 target calls while caller calls is 1. Is that necessarily a bug?

**Answer:** No; that can be the expected result of retry, though safe only if policy permits and the operation controls side effects/duplication.

## 19. Mechanism summary diagram

~~~text
                    POINTCUT MATCH?
                  ┌─────────┴─────────┐
                 No                   Yes
                  │                   │
                  ▼                   ▼
             Run original       AROUND ADVICE
                               receives orig args A
                                      │
                    ┌─────────────────┼─────────────────┐
                    ▼                 ▼                 ▼
                  Throw              Skip          Transform A→A'
                    │                 │                 │
                    ▼                 ▼                 ▼
                  Error           Return R'        Proceed(A')
                                                        │
                                                        ▼
                                                 Target returns R
                                                        │
                                                        ▼
                                                  Transform R→R'
                                                        │
                                                        ▼
                                                    Return R'
~~~

**Core principle:** the ability to transform data belongs to the **around interception contract**, not merely to the fact that a variable named argument or result exists. To transform data properly, you must know **where the pointcut matches, whether the engine supports proceed with new data, how many times the target runs, whether type and business contracts remain valid, and what result the caller actually sees**. When there is no requirement to change behavior, preserve original data and errors unchanged.

## Reference materials

- [AspectJ Programming Guide](https://eclipse.dev/aspectj/doc/latest/progguide/progguide.html): join point, advice, around, and proceed semantics in a woven AOP language.
- [Java Language Specification, Java SE 17 — Expressions](https://docs.oracle.com/javase/specs/jls/se17/html/jls-15.html): argument passing, method invocation, expression evaluation, and result types.
- [Java SE 17 — java.lang.reflect.Method](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/reflect/Method.html): reflection API used to invoke targets in the Java examples.
- [Java SE 17 — java.lang.reflect.InvocationHandler](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/reflect/InvocationHandler.html): call interception mechanism using JDK dynamic proxies.
