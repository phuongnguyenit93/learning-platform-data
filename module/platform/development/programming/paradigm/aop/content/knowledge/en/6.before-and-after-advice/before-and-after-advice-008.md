# Data Modification Limits by Advice Kind and Tool in AOP

In **Aspect-Oriented Programming (AOP)**, *advice* is additional behavior applied at **join points** selected by a *pointcut*. Learners typically know advice kinds such as "before", "after returning", "after throwing", "after completion", and "around". Yet a more important question is:

**Which data of a method call can an advice read, modify, or replace, and does doing so actually change the behavior observed by the caller?**

The answer depends on the **advice kind**, **when it runs**, **context access capabilities**, **the AOP tool's contract**, and **how weaving/interception is implemented**. You cannot assume every before/after advice can replace parameters, return a new result, or swallow exceptions; nor can you claim every AOP system provides an around advice with identical full interception power.

> **Scope:** This article presents general foundational and advanced AOP concepts. Names such as before, after-returning, after-throwing, after/finally, and around are conceptual; concrete declaration syntax, binding rules, and data-mutation permissions vary across tools.

## 1. Locating advice in the AOP model

A **join point** is a point during execution where the AOP mechanism can insert behavior, such as a method call or method execution. A **pointcut** selects those points by kind, name, signature, context, or supported conditions. **Advice** is the processing executed at those selected points. An **aspect** typically packages pointcuts and advice serving a cross-cutting concern, such as logging, tracing, auditing, performance observation, or access policies.

For an ordinary synchronous call, conceptual flow:

```text
Caller
  |
  |  before advice
  v
Target.method(arguments)
  |
  +---- returns result -------> after-returning advice
  |
  +---- throws exception -----> after-throwing advice
  |
  +---- ends on both branches -> after/finally advice
  |
Caller receives result or exception
```

**Around advice** can cover this entire region, depending on the mechanism:

```text
around: before proceed
   |
   +---- forward to target/advice chain (proceed)
   |           |
   |           +---- return or throw
   |
around: can observe, alter result/exception, or decide not to proceed
   |
Caller
```

The diagrams aim to depict conceptual control rights, **not a promise** that every AOP engine shares the exact same advice types, ordering, or pointcut language.

### Key distinction: observation vs. replacement

Suppose a target function accepts `String name` and returns `String greeting`. An advice might:

1. **Observe** the `name` argument without altering it.
2. **Mutate a mutable object** referenced through an argument, changing state visible to the target.
3. **Replace the actual argument passed to the target** (for example, turning `" a "` into `"a"`) if the advice and forwarding API support it.
4. **Observe** the return value.
5. **Replace the value received by the caller** if the advice position is authorized to return a substitute result.
6. **Observe, forward, convert, or swallow an exception**, if the advice contract permits.

These behaviors are **not equivalent**. In particular, modifying a local variable inside advice does not automatically alter the caller's local variable or the parameter slot passed by value in Java.

## 2. Comparison table of intervention rights by advice kind

| Advice kind | When does it run? | What it does well | What **must not be assumed** |
| --- | --- | --- | --- |
| **Before** | Before entering target processing | Validate, log inputs, initialize context | Returning a value replacing the method result; replacing call arguments by default |
| **After-returning** | When the operation ends **normally** | Log results, success metrics, read return value | Replacing the caller's return value merely by reassigning an advice parameter |
| **After-throwing** | When the operation ends with an **exception** | Error audit, tracing, cleanup per contract | Turning an exception into a normal result or swallowing errors in every DSL |
| **After/finally** | After the operation on both normal and abnormal branches, per engine semantics | Cleanup, closing scopes, completion metrics | Always receiving full return/throw context or proactively altering the outcome |
| **Around** | Surrounds the supported forwarding step | Control `proceed`, transform arguments/returns, recovery, retry | Being able to intercept every join point kind, every method, or modify arbitrarily regardless of type contracts |

The word **"typically"** matters: the table describes common models, not a guarantee of universal capability. Some systems support only before/after-style interceptors; some let around inject into bytecode; some allow data binding without altering outcomes; some provide a `proceed` API with specific constraints.

### Quick design rule

**If you only need observation:** prefer the least-privileged advice, such as before or the appropriate after advice. **If you need to change how the target is invoked or what result the caller sees:** consider around or an equivalent mechanism explicitly supported by the tool. **If the operation is a mandatory business invariant or security rule:** protect it further at a trustworthy boundary; never depend solely on an interception path that can be bypassed.

## 3. Before advice: what can it do before the method runs?

A **before advice** runs prior to the selected work. It is a fitting place to:

- Log the operation name, correlation ID, and parameters with sensitive data redacted.
- Capture a timing mark or establish an observation scope.
- Check preconditions permitted at the boundary.
- Reject the operation with an exception if that is a permitted contract.
- Initialize resources or context requiring corresponding cleanup.

Example, **pseudocode**:

```text
before save(document):
    log("begin", document.id)
    ensureValid(document)
```

This is not standard Java or pointcut syntax. If `ensureValid` throws an error before the target starts, the target may not run. However, this authority to **block** does not turn before advice into a mechanism for arbitrarily **returning a new result**.

### 3.1. Why can't before usually replace the return value?

At the time before runs, the target has not produced any result yet. A before function taking `String input` or `Method method` does not automatically carry the contract "whatever value I `return` replaces the target's result." Many before APIs have a `void` return type or ignore the advice's return value.

To skip the target and return a substitute value to the caller, you need a **flow-control point** such as around or an interception hook with an explicit return contract. A before advice throwing an exception can prevent the target from running, yet that is an **abnormal termination**, not "returning an arbitrary success result."

### 3.2. Mutating argument objects: possible, yet a different behavior

Suppose the target receives a `MutableRequest`. Before advice receives a reference to the same object and calls `request.setStatus(...)`. When the target later reads that object, it **can see the new state**. This is **mutation on a shared object**, not proof that before advice can **swap the argument instance** from A to B.

In Java, parameters are always **passed by value**: for objects, the copied value is the **reference**. Having the advice assign `request = new MutableRequest(...)` to its own local variable does not cause the caller or target to automatically receive the new reference.

Even when mutation takes effect, it can be dangerous: altering objects before validation, causing races across threads, breaking invariants, or making logs diverge from original data. Keep before advice observational unless mutation is an explicit, tested contract.

## 4. After-returning: observing the result is not replacing the result

An **after-returning advice** runs after the target method **completes normally**, before control continues per the AOP mechanism.

Example:

```text
result = target.fetch(id)
afterReturning(result):
    metric("fetch.success")
    logMetadata(result)
```

This point is suitable for recording success metrics, logging non-sensitive result metadata, or updating independent observations. However, if the advice merely receives a copy of the result reference and assigns:

```java
// Illustrative code inside advice, not a standalone program.
String value = "original";
value = "replacement";
```

assigning to `value` **does not change** the result the caller receives outside. Replacing the return value requires an advice API with a **return-value replacement contract**; do not infer it from having a `returnValue` parameter in the advice.

### 4.1. Mutable return values are an easy source of confusion

If the target returns a mutable `List` and after-returning advice receives the **same reference** and calls `list.clear()`, the caller receives the same object yet finds its data altered. That is **state mutation**, not replacing the returned reference.

Separate three possibilities:

- **Read-only:** merely inspect the list.
- **In-place mutation:** modify elements of the same list; caller can observe the changes.
- **Replacement:** return a completely different list object to the caller; requires an outcome-altering contract.

An AOP tool may permit the first, may not forbid the second in Java terms if the object is mutable, yet may not support the third from after-returning.

### 4.2. Behavior when target throws an error

If the target ends with an exception, **after-returning** in the strict sense of "normal returning" **is not the place to observe that failure**. Use after-throwing or `finally`-style cleanup as appropriate. Do not merge the two event types since they represent two different outcomes.

## 5. After-throwing: knowing the error, yet how far can it alter errors?

**After-throwing advice** attaches to the case where the operation ends abnormally. It fits:

- Recording error type, error code, and safe context.
- Counting failure metrics or tagging traces with failure status.
- Auditing rejected/unsuccessful cases.
- Performing cleanup per contract if no other `finally` boundary exists.

Conceptual example:

```text
try:
    target.process()
catch error:
    afterThrowing(error)
    throw error
```

The usual goal is **forwarding the original error**. Some systems permit advice to throw a new exception, changing the outcome; yet many after-throwing APIs **do not** permit "returning a normal value" in place of the exception. Check the tool's contract.

### 5.1. Do not equate replacing an exception with recovery

There are three separate behaviors:

1. **Observe + rethrow:** log and keep the exact original type/error.
2. **Map exception:** convert `IllegalArgumentException` into another error type if allowed; changes the exception contract seen by the caller.
3. **Recover:** prevent the error from escaping and return a success/fallback result; typically requires a surrounding mechanism capable of controlling flow.

An after-throwing advice might throw a new error, yet that does not prove it can **recover and return a normal value** like around. Distinguish "replacing a throwable" from "converting an outcome from throw to return."

### 5.2. Exceptions from the advice itself

Advice is code and can fail. If a logger or audit sink throws an error, the new exception can mask the business exception depending on how the engine handles it. Design must explicitly decide *whether logging failure may fail the call?*, *which error should remain primary?*, and *whether to use suppressed exceptions or secondary error reporting?*.

Never write advice that catches `Throwable` and swallows everything just to "keep the system error-free." That hides critical errors. When preserving exceptions is required, forward the exact error object per contract.

## 6. After/finally: cleanup for both branches

An **after/finally advice** in the standard model runs when exiting the join point on both **return** and **throw** branches. It is valuable for:

- Closing tracing/timing scopes.
- Restoring prior context.
- Releasing resources owned by the advice.
- Recording completion duration metrics regardless of outcome.

Logical form:

```java
// Illustrative code showing how Java try/finally works.
long start = System.nanoTime();
try {
    work();
} finally {
    long elapsed = System.nanoTime() - start;
    recordDuration(elapsed);
}
```

This snippet is not a standalone runnable Java file. It illustrates that **`finally` runs both when `work` returns and when `work` throws**. However, not every "after" in every DSL has `finally` semantics; API names may distinguish after-returning, after-throwing, and after-finally in their own ways.

### 6.1. Why shouldn't outcome be changed inside `finally`?

An ordinary `finally` block is for cleanup, not for returning a different result or masking errors. In Java, a `return` or a new exception from `finally` can override the prior completion flow. In AOP, if cleanup advice throws an error, the caller's outcome can similarly change depending on the mechanism in use.

Therefore:

- Never intentionally `return` a business result from cleanup.
- Ensure cleanup is safe and has a secondary-error handling policy.
- For context scopes, save the old value and **restore it in `finally`** even when the target throws.
- Test not only the success branch, but also failures and cases where cleanup itself throws.

**An after/finally advice does not inherently have permission to access or alter the return value**, even though it knows an invocation finished.

## 7. Around advice: the strongest flow-control point when supported

**Around advice** can run **before and after** the selected operation. With a `proceed` API or equivalent, around decides when/how many times to forward, how to pass arguments to the next step, and whether to process results/exceptions afterward.

```text
around(arguments):
    prepared = normalize(arguments)
    try:
        result = proceed(prepared)
        return transform(result)
    catch knownError:
        return fallback
```

This is **pseudocode**, not universal syntax. Some engines support `proceed(newArguments)`; others provide only `proceed()`, or restrict the number/types of arguments that can change. Some engines limit around to method execution/proxy invocation; others support more join point kinds.

### 7.1. Common capabilities

When fully supported by the engine, around can:

- **Observe** or **modify arguments** before forwarding.
- **Skip forwarding**, thereby bypassing the target and returning a default value.
- **Forward exactly once** and transform the result before returning to the caller.
- **Forward multiple times**, e.g., conditional retry.
- **Catch exceptions** and preserve, convert, or recover from them.
- **Measure duration** of the entire inner advice/target chain it wraps.

Each capability must satisfy the **type contract** and **semantic contract**. If a method returns `int`, an around advice returning `String` can cause runtime unboxing/casting errors. If a method returns `void`, an arbitrary return value is usually meaningless to the caller.

### 7.2. "Can" does not mean "should"

Overly powerful around advice can obscure business behavior: skipping required operations, executing payments twice, swallowing transaction errors, or mutating results out of contract. Use this level of intervention only when the concern genuinely requires flow changes and has protective tests.

**A before + an after** is often easier to read than a complex around when the need is merely pre/post logging. Do not pick around just to put all logic into a single catch-all advice.

## 8. Runnable Java 17+ example: observational before/after, around changing argument and outcome

The following example chains two **dynamic proxies** to simulate two groups of responsibilities:

1. **Observing proxy** prints "before", "after-returning", "after-throwing", and "after-finally" without **altering** the argument, return value, or exception.
2. **Outer proxy** simulates **around advice**, trimming the argument before forwarding, wrapping the normal result, and recovering from a recognized exception type.

The example runs with **Java 17+** without needing an AOP library. It illustrates proxy interception contracts and is **not a full pointcut DSL**. Do not infer that every AOP framework grants the exact same permissions as these two proxies.

Save the entire code to `AdviceDataLimitsDemo.java` in UTF-8:

```java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.util.Locale;

public class AdviceDataLimitsDemo {
    public interface Operation {
        String process(String value);
    }

    public static final class OperationImpl implements Operation {
        @Override
        public String process(String value) {
            System.out.println("target " + value);
            if ("fail".equals(value)) {
                throw new IllegalArgumentException("blocked");
            }
            return value.toUpperCase(Locale.ROOT);
        }
    }

    // Invoke target via reflection while forwarding original error.
    static Object invoke(Method method, Object target, Object[] args)
            throws Throwable {
        try {
            return method.invoke(target, args);
        } catch (InvocationTargetException wrapped) {
            throw wrapped.getCause();
        }
    }

    // Simulates before, after-returning, after-throwing, after/finally.
    static Operation withObservation(Operation target) {
        return (Operation) Proxy.newProxyInstance(
                Operation.class.getClassLoader(),
                new Class<?>[] { Operation.class },
                (proxy, method, args) -> {
                    System.out.println("before " + args[0]);
                    try {
                        Object result = invoke(method, target, args);
                        System.out.println("after-return " + result);
                        return result; // Preserves original result.
                    } catch (Throwable error) {
                        System.out.println(
                                "after-throw "
                                + error.getClass().getSimpleName()
                                + ":" + error.getMessage());
                        throw error; // Preserves original exception.
                    } finally {
                        System.out.println("after-finally");
                    }
                });
    }

    // Simulates around: changes argument, changes result, can recover.
    static Operation withAround(Operation next) {
        return (Operation) Proxy.newProxyInstance(
                Operation.class.getClassLoader(),
                new Class<?>[] { Operation.class },
                (proxy, method, args) -> {
                    String prepared = ((String) args[0]).trim();
                    System.out.println("around-enter " + prepared);
                    try {
                        String result = (String) invoke(
                                method, next, new Object[] { prepared });
                        System.out.println("around-map " + result);
                        return "<<" + result + ">>";
                    } catch (IllegalArgumentException error) {
                        System.out.println(
                                "around-recover " + error.getMessage());
                        return "RECOVERED";
                    } finally {
                        System.out.println("around-exit");
                    }
                });
    }

    public static void main(String[] args) {
        Operation target = new OperationImpl();
        Operation observed = withObservation(target);
        Operation service = withAround(observed);

        System.out.println("caller " + service.process(" ok "));
        System.out.println("caller " + service.process(" fail "));

        // Bypass both proxies:
        System.out.println("caller-direct " + target.process("plain"));
    }
}
```

Compile and run:

```bash
javac -encoding UTF-8 AdviceDataLimitsDemo.java
java AdviceDataLimitsDemo
```

**Standard output:**

```text
around-enter ok
before ok
target ok
after-return OK
after-finally
around-map OK
around-exit
caller <<OK>>
around-enter fail
before fail
target fail
after-throw IllegalArgumentException:blocked
after-finally
around-recover blocked
around-exit
caller RECOVERED
target plain
caller-direct PLAIN
```

### 8.1. Success path

`service.process(" ok ")` passes through the **outer proxy**, where the string is trimmed to `"ok"`. This is **replacing the argument passed to the next step** by creating `new Object[]{prepared}`, not "modifying a local variable in before."

The observing proxy receives `"ok"` and prints `before ok`. The target receives exact `"ok"`, prints `target ok`, and returns `"OK"`. The observing proxy prints `after-return OK`, returns `"OK"` **unchanged**, and prints `after-finally`.

The outer proxy receives `"OK"` and builds the new result `"<<OK>>"`. Thus the caller receives `"<<OK>>"`, not `"OK"` directly. **This is replacement of the return outcome** at the around boundary.

### 8.2. Failure path

`service.process(" fail ")` is trimmed to `"fail"`. The target prints `target fail` and throws `IllegalArgumentException("blocked")`. The `invoke` helper unwraps `InvocationTargetException` to preserve the original error.

The observing proxy prints `after-throw IllegalArgumentException:blocked`, forwards the same error, and still prints `after-finally`. It **does not return a success value**.

The outer proxy catches `IllegalArgumentException` and decides **not to propagate the error to the caller**, substituting `"RECOVERED"`. This is recovery from an error to a return outcome. Even so, the target still ran and failed; "caller sees success" **does not turn a failed operation into business success**.

### 8.3. Direct call path

`target.process("plain")` passes through neither proxy, so only `target plain` prints. Even though method conditions would match the interceptor logic, **the actual execution path is not woven/intercepted**, so advice does not run. Data-modification capabilities exist only when the execution path traverses the AOP mechanism.

### 8.4. Intentional limitations of the demo

- No pointcut DSL or general weaving system; handlers apply to an interface proxy.
- Does not illustrate advice for private/static methods, field access, constructors, or self-invocation.
- Casting `(String) args[0]` in around assumes non-null input; production code needs explicit contracts or validation.
- Returning `"RECOVERED"` is purely illustrative, **not a default safe policy**.
- No automatic transaction, retry, or context propagation support.
- Does not claim a real engine allows declaring independent before/after advice with the exact capabilities of this proxy demonstration.

## 9. Changing arguments: replacing reference vs. mutating state

This is the largest source of confusion when learners see advice receive an argument array.

### 9.1. Java passes by value

For primitives, Java copies the numeric/boolean value. For objects, Java copies **the value of the reference**. Therefore:

```java
// Illustrative functions, can be placed inside a class.
static void changeLocalReference(String name) {
    name = "new";
}

static void mutateList(java.util.List<String> items) {
    items.add("extra");
}
```

After `changeLocalReference(x)`, the caller's variable `x` still holds the old reference. After `mutateList(list)`, however, the list held by the caller can contain the new element because **the same object was modified**.

If advice holds a reference to an object passed to the target, it can mutate it via the object's API, even if the advice itself lacks permission to **swap the argument slot** at the forwarding point. If an around API lets you supply `newArguments` to `proceed`, that is a different right: **replacing the value passed to the next step**.

### 9.2. Do not infer modifying `Object[]` changes the call

An interceptor might receive `Object[] args`. Doing `args[0] = replacement` can affect forwarding in **one concrete implementation** if it uses that same array to invoke the target. Yet you cannot assume every advice API shares the same array, avoids copying, or allows mutating inputs. Some tools pass copies or expose read-only views. Use the tool's official API to replace arguments if available.

### 9.3. Type, count, and overload constraints

A method declared `calculate(int)` cannot accept an arbitrary `String` just because around wants it to. If a method takes two parameters, the forwarded argument array must match in **count, order, and types**. With overloading, the method already resolved before around intervenes may not automatically switch to a different overload after an argument changes.

Java overload example:

```java
// Two methods in an illustrative class:
void save(String name) { }
void save(Object value) { }
```

Calling `save((Object) "hi")` selects the `save(Object)` overload based on compile-time expression type. If around replaces the runtime value with a `String`, that **does not automatically force the JVM to re-select** the `save(String)` overload. It still forwards through the selected method descriptor unless the AOP mechanism intentionally performs a different invocation.

## 10. Changing results: preserving the method contract

When around has authority to return a substitute result, the substitute value must be compatible with the API's return type and semantics.

| Target return contract | What to consider when replacing |
| --- | --- |
| `String` | Can return another string if contract allows; is `null` valid? |
| `int` | Runtime may require a matching numeric wrapper and unbox; returning null or wrong type fails |
| `boolean` | Altered result can invert business decisions |
| `void` | No useful result for caller to consume; behavior depends on interception API |
| `Optional<T>` | Must preserve `Optional` invariants and inner value type |
| `CompletableFuture<T>` | Replacing the future object itself differs from transforming the value inside the future upon completion |
| Mutable object | Can swap reference or mutate state; the two behaviors have different consequences |

**Type validity is only the bare minimum.** Returning a well-typed `String` can still be wrong in business terms—for instance, returning `"paid"` when the transaction never executed.

### 10.1. Covariant returns and generic types

An overriding method may declare a narrower return type than the superclass per Java rules. Reflection or an interceptor working with specific method metadata must obey the exact return contract, not rely only on method name.

With generics, type erasure can cause runtime to see only a raw type. Casting to a `List<String>` may succeed at the raw `List` level without proving every element is a `String`. An around advice substituting a list with wrong element types can trigger errors **later in the caller**. Generic contracts must be tested behaviorally, not merely via `instanceof List`.

### 10.2. Null and default values

If a method is non-null by contract, having around return `null` can cause errors at the caller even though the Java signature permits null references. With primitive returns, proxies can fail when unboxing `null`. For fallbacks, choose a semantically valid value rather than returning arbitrarily just to avoid throwing an exception.

## 11. Changing exceptions and advice transparency

At the flow-control level, a call's outcome can be modeled as:

```text
Outcome<T> =
    Return(T value)
    OR
    Throw(Throwable error)
```

This is a **conceptual model**, not a standard Java type declaration. An ideal observational advice leaves the outcome intact. An around advice can transform the outcome if permitted by the tool:

```text
Return(x)  -> Return(transform(x))
Throw(e)   -> Throw(map(e))
Throw(e)   -> Return(fallback)
Return(x)  -> Throw(policyError)
```

These four transitions are four distinct decisions. Each transition needs a contract, tests, and a clear rationale.

### 11.1. Do not swallow errors unconditionally

An advice `catch (Exception) { return defaultValue; }` can make the caller believe an operation succeeded even though the target threw due to invalid data, storage failure, or a broken invariant. For operations with side effects, fallbacks can leave system state inconsistent.

If recovery is genuinely needed, classify **recoverable** errors, keep the original error in telemetry, and clearly distinguish states like "served stale cache" from "fresh execution succeeded."

### 11.2. Checked exceptions and proxy APIs

In Java, reflection-based interceptors often encounter `InvocationTargetException` wrapping the target error; unwrap it if you want to preserve the original `Throwable`. With interface-based proxies, a checked exception not properly declared in the interface contract can be wrapped at runtime in a proxy-specific exception. Thus you cannot assume "throwing any `Throwable`" always preserves the exception type seen by the caller across all tools.

### 11.3. Which after advice is affected by recovery?

A target throwing an error can trigger an inner after-throwing advice. If an outer around **recovers** and returns a value, an advice attached **outside that around** can observe a **success** outcome. There is no contradiction: they observe **different boundaries** in the advice chain. Ordering and nesting depth determine which outcome each advice sees.

## 12. Advice ordering can change observed data

Suppose three aspects match the same method:

- **ValidationAspect:** checks inputs.
- **TransformAspect:** normalizes inputs.
- **AuditAspect:** logs the operation.

If Validation sits **outside** Transform, it validates the input prior to normalization. If Transform sits outside Validation, it can transform the argument before entering Validation. The two orders establish different policies.

```text
Order A:
  Validate(raw)
    -> Transform(raw -> normalized)
      -> Target(normalized)

Order B:
  Transform(raw -> normalized)
    -> Validate(normalized)
      -> Target(normalized)
```

Both diagrams depict conceptual nesting only; actual capability depends on the around API and tool precedence.

**Pointcuts** determine *where* advice applies. **Precedence/ordering** determines *which layer sits outside vs. inside* when multiple advices match together. Do not confuse changing order with "changing the pointcut." Unspecified ordering can cause logs to receive different data from business processing, or cause errors to be observed as successes.

### 12.1. Exceptions and `finally` when multiple layers nest

Consider around a target:

```text
OuterAround.before
  InnerObservation.before
    Target
  InnerObservation.after-return-or-throw
  InnerObservation.finally
OuterAround.after-or-recover
OuterAround.finally
```

If the target throws, inner may log "failed," while outer recovers and returns a fallback. If auditing must record *the result the caller sees*, auditing must sit at a boundary reflecting the final outcome, not necessarily right next to the target. If auditing must record *whether the target actually failed*, it must observe the appropriate inner boundary.

## 13. Retry: proceeding multiple times is a major mutation

An around advice may retry by calling `proceed` multiple times, **if the tool permits**. However, that causes the target method to potentially execute **multiple times for a single caller invocation**.

```text
Caller invokes transfer() once
  AroundRetry:
    proceed #1 -> target writes data then throws timeout
    proceed #2 -> target writes the same data again
```

If the operation is not idempotent, the data written in attempt #1 might not have been acknowledged to the caller, and attempt #2 creates duplicate side effects. Retries must have:

- A list of genuinely retryable errors.
- Limits on attempt count and total duration.
- An idempotency key or appropriate deduplication contract.
- Consistent timeouts/deadlines/cancellation.
- Backoff policy and final outcome handling.
- Tests for "partial success before throwing."

**An around advice does not make retries safe automatically.** When the concern is strictly observation, never call the target multiple times just to "retry" after an error.

## 14. Data-modification authority also depends on join point kind

Suppose there are two join point kinds:

- **Method call:** the call expression on the caller side.
- **Method execution:** when the target starts executing.

A mechanism weaving at the **call site** may have authority to intervene on the caller side. A mechanism weaving at **execution entry** may only see metadata/data after method dispatch and argument evaluation. Modifying data at these two sites can carry different meanings.

For example, when an argument is an expression with side effects:

```java
// Illustration:
service.process(buildInput());
```

If `buildInput()` already ran and produced data before execution advice started, having advice replace the argument reference **does not "undo" `buildInput()`'s side effects**. Similarly, advice around method execution cannot necessarily intercept errors raised while the caller evaluates arguments before entering the target.

**Never assume AOP can rewind execution time:** advice can choose new data for the next step, yet cannot automatically undo effects that already happened in the caller.

## 15. Tool limits: proxies, interception, and weaving

Even a well-designed advice is useless if actual call paths do not pass through where the tool applies advice.

| Mechanism | Typical interception point | Limits to watch |
| --- | --- | --- |
| **Interface-based proxy** | Calls going through proxy object | Does not automatically intercept direct target, private/static methods, or target self-invocation |
| **Subclass-based proxy** | Overrides/intercepts interceptable methods in subclass | `final`/`private`/`static` and non-proxy calls can create limits |
| **Compile-time weaving** | Bytecode/code woven with advice at compile time | Must build the right code; join point capabilities depend on engine |
| **Post-compile weaving** | Transforms already-compiled bytecode | Must use woven artifacts and compatible bytecode |
| **Load-time weaving** | Combines when classes are loaded | Class loaders, configuration, load order, and instrumentation scope affect coverage |
| **Pipeline interceptor** | Hook points provided by a platform | May allow only certain data/behavior types and not general join points |

A "before callback" API does not become around advice just by being put inside a class named Aspect. Conversely, an interceptor accepting a handler wrapping calls can simulate some around behaviors without dedicated AOP syntax.

### 15.1. Self-invocation

```java
class OrderService {
    void submit() {
        validate();  // internal call via this
    }

    void validate() { }
}
```

In a proxy sitting outside the target, `this.validate()` inside the target can bypass the proxy. Even if the pointcut selects `validate()`, the advice does not necessarily run without an appropriate interception path.

With direct bytecode-level weaving, internal methods can be recognized at other join points, depending on the tool. Thus "self-invocation is always skipped" is overly broad; more accurately, **proxy-based interception has path limits**, whereas bytecode weaving offers different capabilities.

### 15.2. Static, private, final, constructor, and native

Not every mechanism has authority to intercept these sites. Some can select method execution and insert advice into bytecode, yet still face language/runtime limits. Constructors, initialization, field access, or exception handlers may be distinct join point kinds if supported by the tool. **Do not apply the same table of argument/return modification rights to every interception point kind** without checking the actual API.

## 16. Binding arguments and return values: distinguishing readable data from writable data

An AOP tool can pass variables to advice, such as arguments, target object, method metadata, return value, or `Throwable`. Questions to ask:

1. Is this data a **copy, an object reference, or an immutable view**?
2. May the advice only **read** it or also modify it?
3. If modified, does that change affect the **object** or the **argument/return slot**?
4. To replace a slot, must you call a special API such as `proceed(arguments)` or merely assign a variable?
5. Is the advice permitted to **skip the next call**?
6. If it fails, which `Throwable` reaches the caller?
7. When multiple advices apply together, which advice sees data before vs. after transformation?

A variable named `result` does not automatically become a "handle for the caller's return value." An API allowing result binding may be strictly for **observation**. Likewise, seeing an `arguments` array does not prove permission to overwrite the exact slots the target will use.

### 16.1. A flawed mental model of references

```java
// Local illustration; not a complete advice.
static void observer(String input) {
    input = input.trim();  // Changes only local variable input.
}
```

If the caller had `String raw = " x "` and called `observer(raw)`, variable `raw` still references `" x "`. For the target to receive `"x"`, the mechanism controlling the next call step must actually supply the new reference at the invoke/proceed boundary.

## 17. Async returns: method after-returning does not necessarily see the final result

A method can return `CompletableFuture<String>` immediately after scheduling work. **Method after-returning** may see the **future object**, not the `String` computed later.

```java
// Illustrative return style, not a complete program.
java.util.concurrent.CompletableFuture<String> result =
        java.util.concurrent.CompletableFuture.supplyAsync(
                () -> "finished");
```

Distinct things:

- **Method return:** a `CompletableFuture<String>`.
- **Future completion:** succeeds with `"finished"`, fails with an exception, or is cancelled.
- **After-returning advice:** observes the future when the method returns, per join point semantics.
- **Completion callback:** can observe the final outcome when the future completes, yet is a separate mechanism/handling point.

If around advice replaces the **future object** with another future, it can change the result interface the caller receives. If it wants to transform the value inside the future, it may need to compose a new stage with `thenApply`/`handle`/`exceptionally` per API contract. That differs from reassigning a `result` variable inside after-returning.

Never assume callbacks run on the same thread as advice; consider context propagation, errors, cancellation, and deadlines.

## 18. State, concurrency, and mutable data

Even advice intended solely for "observation" can cause side effects if it touches mutable data.

### 18.1. Mutating shared parameters

If advice calls setters on a request object used concurrently, the target may observe intermediate values or races. If normalization is needed, consider creating an **immutable copy** and passing it forward via an argument-replacing API; this avoids mutating shared objects directly, while still obeying data contracts and lifetimes.

### 18.2. Mutating return values

Modifying a collection returned by the target can cause errors while the caller iterates on another thread or when the target retains that same collection. To attach observation metadata, do not inject sensitive fields into returned objects merely to simplify logging.

### 18.3. Aspect state

If an aspect/interceptor instance is shared across threads, mutable fields like `currentArgument` or `lastResult` can be overwritten across threads. Per-invocation local variables are generally safer. For thread-bound context, propagate and restore properly across executors/async calls; never assume `ThreadLocal` follows tasks automatically.

### 18.4. Time-of-check/time-of-use

A before advice checks `request.amount`, yet the value is modified by another thread before the target uses it, leading to **TOCTOU**. AOP does not create atomicity automatically. Critical business rules must execute under reliable data/transaction/snapshot mechanisms.

## 19. Security and business invariants: advice is not magic

A **validation aspect** can be useful for applying general input rules. Yet if a direct target call bypasses advice or an internal task bypasses the proxy, a **security invariant** placed solely in an aspect can slip through.

Distinguish:

- **Auxiliary policies:** logs, tracing, metrics, observational auditing.
- **Mandatory protective policies:** access permissions, state invariants, data authorization, transaction verification.
- **Flow-control policies:** retries, fallbacks, caching, circuit breaking.

Flow-control policies can live in AOP, yet must satisfy semantic contracts. Mandatory protective rules must be enforced at boundaries traversed by all relevant execution paths, not only at an easily bypassed proxy.

### Do not log sensitive data while "observing"

Before advice having read access to arguments does not mean it should log the entire object. Data may include passwords, tokens, addresses, health info, or secrets. Select safe fields, mask/redact sensitive data, and limit high-cardinality metric labels.

## 20. Decision process for choosing advice type

When a new requirement arrives, ask in order:

1. **Need only to run logic before the target?** If yes, check before advice. Does it need to block with errors?
2. **Need only to observe successful results?** Check after-returning. Do you also need to know about failures?
3. **Need only to observe failures?** Check after-throwing. Do you want to forward the original error untouched?
4. **Need cleanup regardless of outcome?** Check after/finally or a scope with `try/finally`.
5. **Need to replace arguments passed to target, skip target, replace return, or recover from errors?** Check around or an interception API **confirmed to have that control authority**.
6. **Do multiple aspects apply together?** Determine precedence before picking observation/transformation placement.
7. **Are there async or mutable objects?** Distinguish method return from work completion; analyze ownership/concurrency.
8. **Are there paths bypassing the AOP mechanism?** Check direct calls, self-invocation, reflection, threads/tasks, and proxy coverage.
9. **Is altering the outcome safe for business logic?** Verify contracts, idempotency, types, errors, and logging.
10. **What does the actual AOP tool support?** Read tool specs on join point kinds, binding, `proceed`, precedence, checked exceptions, and return types.

### Quick selection matrix

| Goal | Usually reasonable choice |
| --- | --- |
| Record start | Before |
| Count normal completions | After-returning |
| Record original error | After-throwing |
| Close trace scope on all branches | After/finally |
| Normalize **forwarded** argument | Around or hook with argument replacement |
| Wrap returned result | Around or hook with return replacement |
| Convert exception to fallback | Around or mechanism supporting recovery |
| Retry | Around with appropriate `proceed` contract and idempotency |
| Enforce mandatory permission logic | Trustworthy boundary; AOP is only an extra layer unless coverage is guaranteed |
| Measure future completion | Completion callback/stage observation, not only method after-returning |

## 21. Testing behavior: do not check only whether advice ran

To know whether an advice type truly has permission to alter data, test from both the **caller's perspective** and the **target's perspective**.

| Test case | Question to answer |
| --- | --- |
| Before reads argument | Does target receive the original argument untouched? |
| Before reassigns local variable | Does caller/target reference change? |
| Before mutates mutable object | Do target and caller see the mutation, and is that permitted? |
| After-returning observes | Is the value received by caller preserved? |
| After-returning tries returning another value | Does the tool ignore, support, or report an error? |
| After-throwing logs error | Does caller receive original `Throwable` or a modified one? |
| After/finally cleanup | Does it run reliably on both success and throw? |
| Around changes arguments | Does target receive new value or still old value? |
| Around changes result | Does caller receive the exact new type/value? |
| Around recovers | Target failed, yet does caller receive a contract-compliant fallback? |
| Around skips `proceed` | Did target truly not run, and what side effects remain? |
| Around proceeds twice | How many times did target run, and are there duplicate side effects? |
| Multiple aspects | Do entry/exit order and observed data match precedence? |
| Direct target call | Does it bypass interceptor/proxy? |
| Async target | Does advice see the future or completion result? |
| Exception from advice | Which primary/secondary error reaches caller? |
| Concurrent runs | Does advice mix arguments/results across requests? |

A regression test should compare **the input the target actually received**, **the output/exception the caller actually observed**, and **how many times the target ran**. Merely confirming an "advice activated" log does not prove data was altered.

### Layered testing approach

- **Unit tests:** advice logic in isolation, distinguishing observers from transformers.
- **Integration tests:** real proxy/weaving paths, advice ordering, and bypass paths.
- **Contract tests:** return values, checked/unchecked exceptions, idempotency, nulls, generic types, and async completion.
- **Concurrency tests:** mutable arguments, `ThreadLocal`/context, and cleanup on exception/cancellation.

Different AOP tools can yield different results for the same pseudocode, so test **on the actual deployed mechanism**.

## 22. Common misconceptions

1. **"Before advice can return to skip the target."** Not by default; usually requires around or a hook defined to replace results.
2. **"Assigning a variable inside advice edits the caller's argument."** Java passes by value; reassigning a local reference does not alter external variables.
3. **"After-returning changes the value by reassigning `result`."** True only if the tool provides a return-replacement API, not merely because a `result` variable exists.
4. **"After-throwing can always recover from errors."** Observation, mapping, and recovery are distinct permissions.
5. **"After advice is always like `finally`."** Distinguish after-returning, after-throwing, and after/finally per contract.
6. **"Around always runs the target once."** It can call it zero, one, or multiple times if supported by the API.
7. **"Changing an argument at runtime re-selects the Java overload."** Overloads are normally resolved earlier by static types.
8. **"Having the right return type is safe enough."** There are still business invariants, nullability, idempotency, and generic contracts.
9. **"An observational aspect cannot alter behavior."** Logging can throw errors, increase latency, or mutate objects if poorly written.
10. **"Having a pointcut means every call is intercepted."** Actual proxy/weaving scope may miss direct calls or self-invocation.
11. **"Around retry is harmless if the target timed out."** The target may already have caused side effects before timing out.
12. **"Every advice seeing an exception sees the same outcome."** An outer around may recover an error that an inner advice just observed.
13. **"A returned Future means the work is done."** Method return and asynchronous completion are two different moments.
14. **"Every AOP tool shares identical binding and `proceed`."** Verify specific capabilities for each advice type and join point.

## 23. Practice exercises

1. Run `AdviceDataLimitsDemo.java` and explain why `before` sees `"ok"` rather than `" ok "`.
2. Remove `trim()` from around. Determine how stdout and the result of `process(" fail ")` change; why does the string with spaces no longer equal `"fail"`?
3. Change the result wrapper from `"<<...>>"` to `"[...]"`. Point out which line proves the **caller** received the altered result rather than the target returning it itself.
4. Change `before` to a Java function that only assigns local variable `String value = "changed"`, without changing the argument array used for invoke. Does the target receive `"changed"`? Explain.
5. Make the target return a mutable `List<String>`. Compare advice adding an element to the same list versus around returning a different list.
6. Make around attempt to return `null` from a method returning `int` in a proxy mechanism. What kind of error and at which boundary must be checked?
7. Write a test verifying `IllegalArgumentException("blocked")` is forwarded intact by before/after observers when there is no around recovery.
8. Write a test swapping the order of observer and transformer, then analyze which advice sees raw data and which sees normalized data.
9. Design retry for a state-persisting operation: state attempt limits, idempotency key, deadline, and possibility of side effects before failure.
10. Add a method returning `CompletableFuture<String>` and explain why after-returning does not automatically see the final `String` value.
11. Create a target containing `this.internalMethod()`, comparing calls through a proxy with internal calls. What proves interception limits?
12. Build a decision table for "observation", "object mutation", "replace argument", "replace return", and "recover exception"; pick the minimum advice kind and required tool capabilities.

**Self-check:** Why does mutating an object differ from replacing an argument slot? Can after-returning replace a return value by default? In what ways can around change outcomes? If an outer around recovers an error, does an inner after-throwing still record that the target failed? How do you prove a transformation affected the caller rather than only a local variable in advice?

## Conclusion

**Data-modification permissions depend not merely on code being called "advice," but on execution timing, advice kind, bound data, and the API controlling the next step.** Before and after advices generally fit **observation, validation, or cleanup**; they do not by default swap argument slots, replace return values, or turn throws into returns. Around typically has broader authority to **control calls and outcomes**, yet only within concrete limits of the engine, join points, type contracts, and weaving paths. Sound design must distinguish **reading**, **object mutation**, **replacing forwarded inputs**, **replacing results**, and **altering exception flows**, and verify against real caller/target outcomes rather than logs alone.
