# Working with Return Values and Non-Returning Methods

## 1. What Kind of Data Is a Return Value in Advice?

In **Aspect-Oriented Programming (AOP)**, a **pointcut** selects interceptable *join points*; an **advice** runs additional behavior at those points. When a join point is a method call or method execution, advice may need to know the **value returned by the method to the caller**—for example, to record metrics, audit status, measure outcomes, verify contracts, or apply intentional transformations.

The focus of this lesson is to clearly distinguish:

1. **Methods returning a value:** `String`, `int`, a DTO, `Optional<T>`, `CompletableFuture<T>`, etc.
2. **Methods declared `void`:** completing **without a return value**.
3. **Methods returning a `null` reference:** *having* a reference return-type contract, where the concrete value happens to be `null`.
4. **Methods throwing an exception:** ending via exceptional completion; there is no normal return result at that boundary.
5. **Methods returning an asynchronous handle:** the method returned normally, yet the final data may **not be ready yet**.

These situations have different meanings. If you lump `void`, `null`, empty results, and thrown exceptions together as "no data", advice can record wrong metrics, fail casts, throw `NullPointerException`, or alter business interfaces.

**Correct mindset:** choose the **advice timing** and **join point data contract** first; only then decide how to read, check, log, or transform the result.

## 2. Relationship Between Return Type, Return Value, and Completion

A Java method has a **declared return type** and a **runtime return value**:

~~~java
String name() {
    return "Alice";
}

String missing() {
    return null;
}

void clear() {
    // completes normally without returning a value
}

int size() {
    return 3;
}
~~~

The declarations above are illustrative only; they are not a standalone program with `main`.

| Method | Declared Type | Normal Outcome | Meaning in Advice |
| --- | --- | --- | --- |
| `name()` | `String` | `"Alice"` | A `String` reference exists to observe |
| `missing()` | `String` | `null` | Still a **normal return** |
| `clear()` | `void` | No value | Normal completion event may occur without a business result |
| `size()` | `int` | `3` | Primitive result; an `Object`-based adapter may box it |
| `load()` throws `IOException` | Depends on signature | No normal return for this call | Exceptional completion branch |

A method `boolean save()` returning `false` still **completes normally**; `false` indicating business failure does not turn it into an exception. Similarly, `Result.failure(...)` returned normally can still trigger after-returning advice.

**Normal completion differs from business success.** When collecting metrics, use clear names like `normal_return_count` rather than assuming `successful_order_count` for every run of after-returning advice.

## 3. Which Advice Can Observe the Result?

Not every advice has the same data at the same time.

| Advice Kind | Knows Return Value of Current Call? | Key Notes |
| --- | --- | --- |
| **Before** | Not yet | Can rely only on signature, target, and arguments/context provided prior to execution |
| **After returning** | Possibly, if engine supports binding | Runs only when join point completes normally; must handle `void`, `null`, and engine-specific binding |
| **After throwing** | No normal return for this call | Observes exception exiting the join point; not a return value |
| **After/finally** | Depends on API; result not guaranteed | Runs on scope exit for both normal and exceptional paths under the corresponding model |
| **Around** | Can receive result from `proceed` | Can forward, preserve, replace, skip target, or handle errors depending on contract |

Conceptual diagram:

~~~text
Caller
  |
  v
[Before]
  |
[Target/Join point]
  |
  +---- normal return: result --------> [After returning] ---> caller
  |
  +---- exceptional exit: error ------> [After throwing] ----> caller
                        \
                         [After/finally] on scope exit path
~~~

This diagram illustrates **trigger conditions**, not a universal ordering specification for all AOP tools. An `around` mechanism or multiple ordered advice can create several layers of observation; the result each layer sees depends on the **enclosed boundary**.

Verify whether the AOP engine supports binding return values for the advice kind and join point in use. Do not copy result-parameter syntax from one tool to another, or assume `before` advice already knows future outcomes.

## 4. The `void` Case: Returning No Data Does Not Mean Not Completing

In Java, `void` expresses that a method **produces no return value**:

~~~java
void publish(String message) {
    System.out.println(message);
    return;
}
~~~

This is an illustrative snippet, not a complete program. `return;` in a `void` method merely terminates the method; it returns neither an object nor `null` under the source contract.

However, `publish(...)` can:

- **Complete normally**, so an advice observing normal completion can run if the engine supports that join point.
- **Throw an exception**, causing an advice observing exceptional exits to run instead.
- **Be missed by pointcut/proxy/weaving**, so no advice runs even though the method executes.
- **Perform side effects** (database writes, logging, sending messages), even without a result object.

Therefore, `void` does not mean "no business outcome worth observing". You can still record operation name, duration, completion status, call count, and exceptions if any.

### 4.1. When Technology Requires Binding a Return Value

Some mechanisms only allow binding a return value into an advice parameter if the type or join point is compatible. For `void` methods, there may be nothing to bind, even though the normal completion event exists. **Do not assume** the engine automatically provides a `Void` object or `null` for every return binding.

If a policy only needs to know that a `void` method completed normally, choose an advice kind/configuration that **does not require a non-existent result object**. If a Reflection-based adapter supplies `null` for a `void` method, that is an adapter convention, not a business return value.

### 4.2. `void` and `Void` Are Different

- `void` is a return-type keyword indicating **no value**.
- `Void` is a **reference type** (`java.lang.Void`). A method declared with `Void` has a reference return contract, which in normal Java code is typically `null`.

Example:

~~~java
Void task() {
    doWork();
    return null;
}
~~~

This illustrative snippet omits `doWork()`. You should not use `Void` solely to force every `void` method into a result interface; each choice carries distinct API semantics. For example, `Callable<Void>` can represent a generic typed task with a `null` result, which differs from a method directly declared `void`.

### 4.3. `void` Differs from `Optional.empty()`

`Optional.empty()` is a **valid `Optional` object** representing the absence of an inner value—neither `null` nor `void`. Advice can observe an existing `Optional<T>` result and check `isPresent()` as needed. Do not treat `Optional.empty()` as exceptional completion.

## 5. `null` Values: Can Be a Normal Return

A very common bug in after-returning advice is:

~~~java
void observe(Object result) {
    System.out.println(result.toString());
}
~~~

This is an illustrative snippet. If `result` is `null`, the advice itself throws `NullPointerException`, even though the target may have completed normally. This causes two distortions:

1. The caller may see a new error that did not originate from business logic.
2. Operators may miscount a successful target call as a failure caused by the advice.

A safer approach for simple observation:

~~~java
String label = result == null ? "<null>" : result.getClass().getSimpleName();
~~~

Remember: **`String.valueOf(result)` calls `toString()` when `result` is non-null**, so risks of high cost, leaking sensitive data, or errors from `toString()` still exist. If you do not need the entire result content, log only the **type**, **status**, **bounded size**, or permitted fields.

If the API contract forbids `null` yet the target still returns `null`, that is a contract issue worth testing. Auditing advice should not silently "fix" it to another value unless a transformation policy is explicitly defined.

## 6. Primitives, Boxing/Unboxing, and Exact Types

Methods returning primitives:

~~~java
int count() { return 7; }
boolean enabled() { return false; }
long bytes() { return 1024L; }
~~~

When a Java Reflection adapter returns a result through `Object`, primitives are typically **boxed**:

- `int` → `Integer`
- `boolean` → `Boolean`
- `long` → `Long`

Meanwhile, **the declared return type remains primitive**, obtainable via `Method.getReturnType()`: `int.class`, `boolean.class`, `long.class`. Boxing at the adapter layer **does not change** the method signature.

Do not assume an `Integer` result always comes from a method declaring `Integer`; it can come from a method declaring `int`. Conversely, if an `around` adapter returns `null` for a primitive method, the proxy or return mechanism may throw an unboxing error instead of returning a valid result.

Contractually invalid example:

~~~text
target: int balance()
around: return null
caller: expects an int => risk of NullPointerException/unboxing failure
~~~

Therefore, an advice that transforms results must verify the **join point's return type**, type compatibility, and value validity. For a `void` method, do not return an arbitrary object believing the caller can use it as a return value.

## 7. Distinguishing Observation from Return-Value Transformation

This is a key design boundary.

**After-returning** is typically used to **observe** normal completion results. In many AOP models, an advice function itself having a `return` statement does not mean it replaces the target's result. Changing the result seen by the caller usually requires **around advice** or a specialized return-transformation mechanism supported by the engine.

Two different contracts:

~~~text
observe(result):
    metrics.record(resultMetadata)
    // Caller receives original result

transform(proceed):
    original = proceed()
    changed = normalize(original)
    return changed
    // Caller may receive changed
~~~

These are **pseudocode**, not a pointcut language shared across all AOP engines.

Example of clear policies:

- **Observation:** when `fetch("none")` returns `null`, log `result_is_null=true` and the caller still receives `null`.
- **Transformation:** `around` intentionally turns `null` into `"fallback"` before the caller receives it, because the API defines a default fallback policy.

Only the second option is allowed to change the result. Even when transformation is valid, the advice must still ensure:

1. The new result's type is compatible with the Java declared type/contract.
2. The new value does not mislead the caller about business state.
3. The target is not executed extra times unintentionally.
4. Exceptions are not "swallowed" and turned into success values unless a published recovery policy specifies it.
5. Meaningful metadata, correlation, or domain structure is not lost.
6. Inner and outer advice layers may see **different results**.

**Mutating a mutable object is a form of modification:** an advice taking a `List` or DTO and altering its fields affects callers sharing the same reference, even if the advice method itself returns no new reference. Advice documented as "observation-only" should avoid such mutations.

## 8. Standalone Java 17+ Example: Values, `void`, `null`, and Transformation

This program uses **JDK dynamic proxy** and Java Reflection to simulate data received by advice at a call boundary:

- `observe(...)` performs behavior equivalent to **after returning**, running only when the forwarded target **returns normally**.
- It distinguishes `void` by **declared type**, `null` by **runtime value**, `int` via Reflection boxing, and a pending `CompletableFuture`.
- `withFallback(...)` is a **separate around wrapper** that intentionally converts a `null` result specifically from `fetch` into `"fallback"`. The difference between **reading** and **replacing** a result will appear in the output.
- `crash()` throws an exception: the observer **does not print `AFTER crash`** because there is no normal return at that boundary.
- Each proxy call is forwarded once; Reflection's `InvocationTargetException` is unwrapped so business error types are preserved.

Create file `AdviceReturnDataDemo.java`:

~~~java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.util.concurrent.CompletableFuture;

public final class AdviceReturnDataDemo {
    interface Operations {
        String fetch(String key);
        int sum(int left, int right);
        void reset();
        CompletableFuture<String> defer();
        String crash();
    }

    static final class Core implements Operations {
        public String fetch(String key) {
            System.out.println("BUSINESS fetch " + key);
            return "none".equals(key) ? null : "item:" + key;
        }

        public int sum(int left, int right) {
            return left + right;
        }

        public void reset() {
            System.out.println("BUSINESS reset");
        }

        public CompletableFuture<String> defer() {
            System.out.println("BUSINESS defer");
            return new CompletableFuture<>();
        }

        public String crash() {
            System.out.println("BUSINESS crash");
            throw new IllegalStateException("unavailable");
        }
    }

    static Object invoke(Operations target, Method method, Object[] args)
            throws Throwable {
        try {
            return method.invoke(target, args);
        } catch (InvocationTargetException wrapped) {
            throw wrapped.getCause();
        }
    }

    static Operations observe(Operations target) {
        return (Operations) Proxy.newProxyInstance(
                Operations.class.getClassLoader(),
                new Class<?>[]{Operations.class},
                (proxy, method, args) -> {
                    Object value = invoke(target, method, args);
                    String display;
                    if (method.getReturnType() == void.class) {
                        display = "<void>";
                    } else if (value == null) {
                        display = "<null>";
                    } else if (value instanceof CompletableFuture<?> future) {
                        display = "Future(done=" + future.isDone() + ")";
                    } else {
                        display = String.valueOf(value);
                    }
                    System.out.println("AFTER " + method.getName()
                            + " declared=" + method.getReturnType().getSimpleName()
                            + " value=" + display);
                    return value;
                });
    }

    static Operations withFallback(Operations target) {
        return (Operations) Proxy.newProxyInstance(
                Operations.class.getClassLoader(),
                new Class<?>[]{Operations.class},
                (proxy, method, args) -> {
                    Object result = invoke(target, method, args);
                    if (method.getName().equals("fetch") && result == null) {
                        System.out.println("AROUND fallback applied");
                        return "fallback";
                    }
                    return result;
                });
    }

    public static void main(String[] args) {
        Operations raw = observe(new Core());
        Operations transformed = withFallback(raw);

        System.out.println("CALLER " + raw.fetch("A"));
        System.out.println("CALLER " + raw.fetch("none"));
        System.out.println("CALLER " + transformed.fetch("none"));
        System.out.println("CALLER " + raw.sum(2, 3));
        raw.reset();
        System.out.println("CALLER reset done");

        CompletableFuture<String> pending = raw.defer();
        System.out.println("CALLER future.done=" + pending.isDone());
        pending.complete("async-done");
        System.out.println("CALLER future.value=" + pending.join());

        try {
            raw.crash();
        } catch (IllegalStateException error) {
            System.out.println("CALLER caught "
                    + error.getClass().getSimpleName() + ":" + error.getMessage());
        }
    }
}
~~~

Compile and run on JDK 17 or higher:

~~~bash
javac --release 17 -encoding UTF-8 AdviceReturnDataDemo.java
java AdviceReturnDataDemo
~~~

Exact output verified by actual execution:

~~~text
BUSINESS fetch A
AFTER fetch declared=String value=item:A
CALLER item:A
BUSINESS fetch none
AFTER fetch declared=String value=<null>
CALLER null
BUSINESS fetch none
AFTER fetch declared=String value=<null>
AROUND fallback applied
CALLER fallback
AFTER sum declared=int value=5
CALLER 5
BUSINESS reset
AFTER reset declared=void value=<void>
CALLER reset done
BUSINESS defer
AFTER defer declared=CompletableFuture value=Future(done=false)
CALLER future.done=false
CALLER future.value=async-done
BUSINESS crash
CALLER caught IllegalStateException:unavailable
~~~

### 8.1. Why Does `fetch("none")` Have Two Different Caller Results?

Through `raw`: the target returns `null`, the observer prints `<null>`, and the caller also receives `null`. **That is observation-only advice**.

Through `transformed`: the `withFallback` wrapper calls `raw` first; `raw` still observes `null` and prints `AFTER ... <null>`. Then the outer wrapper sees the `null` result, replaces it with `"fallback"`, and returns that to the caller. Thus **the inner observer and outer caller see two different results**. This is intentional `around` behavior, not an after-returning observer mutating the result on its own.

Wrapper order determines which layer sees the original or transformed value. Reversing wrapper order can change the data visible to each advice.

### 8.2. Why Does `reset()` Log `<void>` Instead of `<null>`?

`Method.invoke()` for a `void` method returns `null` in the Reflection adapter. Checking only `value == null` would merge `reset()` with `fetch("none")`; therefore, the observer checks `method.getReturnType() == void.class` **first**. This is a distinction by **declared type**, not a special `Void` value returned from the target.

### 8.3. Why Does `sum(2,3)` Print `int` While `value` Is `Object`?

The interface declares `int sum(int,int)`. Java Reflection delivers the result via `Object` (the primitive is boxed), so the observer can print `5`. Yet `Method.getReturnType()` remains `int.class`, so it displays `declared=int`.

### 8.4. Why Is There No `AFTER crash`?

`crash()` throws `IllegalStateException`. The `invoke(...)` helper unwraps `InvocationTargetException` and rethrows the cause, preventing the observer call from reaching the `AFTER` print line. The caller catches the exact original error. If the target caught the error internally and **returned a normal fallback result**, the observer would run just like any other normal return.

### 8.5. Scope and Limitations of the Model

This is a **JDK proxy model for learning advice data**, not a general-purpose weaver. It intercepts calls **only through `raw` or `transformed`**; calling `new Core().fetch(...)` directly does not run the observer. The program deliberately uses the interface method to obtain return types and reflect the exact call. A real AOP engine may differ in join point kinds, representative methods, binding, advice ordering, and ability to intercept private/final/self-invocation calls.

In `withFallback`, the check matches only the name `fetch` because the demo interface has no overloads. In real code, match the full signature or marker explicitly so another overload does not unintentionally have its result replaced.

## 9. Working with Methods That Have No Result Object

When a `void` method is selected, advice can still perform many tasks **without needing a return value**:

| Goal | Suitable Data | Is a Return Value Needed? |
| --- | --- | --- |
| Count normal completions of `void send()` | Operation name, normal completion status | No |
| Measure duration of `void update()` | Start and end timestamps | No |
| Audit `void delete()` | Operation contract, log-permitted ID, outcome | No |
| Track errors of `void publish()` | Escaping exception, error kind | No |
| Check permissions before `void reset()` | Principal/role/arguments per contract | No |
| Apply cleanup after `void flush()` | Call resources/context | No |

**Do not fabricate dummy results** just for logging. Adding `return null;` to `void` code is invalid Java syntax. If a generic adapter uses `Object` to represent results for all methods, `null` representation at the adapter layer must be managed consciously and never treated as a business result object.

A pseudocode example:

~~~text
afterNormalCompletion(joinPoint):
    if declaredReturnType == void:
        metrics.count("completed_void_operation")
    else:
        metrics.observeType(returnedValue)
~~~

This is a **way of thinking**, not a built-in API of every AOP tool.

## 10. Null Data, Empty Data, and Results Expressing Business Failure

Consider these cases:

| Return Value | Java Method Status | Does It Equal Business Success? |
| --- | --- | --- |
| `null` | Normal return if no exception | Insufficient information |
| `Optional.empty()` | Normal return with empty container | Depends on contract |
| Empty list `List.of()` | Normal return with object | Depends on contract |
| `false` | Normal return primitive/boxed | Depends on contract |
| `Result.failure("denied")` | Normal return of a `Result` object | May indicate business rejection |
| `void` completes | Normal completion, no value | Depends on operation meaning |
| Throws `IllegalArgumentException` | Exceptional completion at boundary | No normal result |
| Incomplete `Future` | Normal return of a handle | Unknown whether final task succeeds |

Do not label every after-returning event `SUCCESS`. Names such as `NORMAL_RETURN` or `METHOD_COMPLETED` are more accurate if the advice knows only the completion path.

If policy requires "business success", express how it is computed per contract: a `success` flag in `Result`, HTTP status code, persistence state, `Future` completion, or domain event. A generic advice shared across many APIs does not inherently know the meaning of every value type.

## 11. Exceptions: There Is No Normal Return Value

When a method throws an exception out of a join point, you cannot read a normal result for that call in after-returning. Example:

~~~java
String load() {
    throw new IllegalStateException("unavailable");
}
~~~

This is an illustrative snippet with no `main`. An `after throwing` advice or an `around` that catches and rethrows can observe the exceptional exit if supported by the engine. To preserve contracts, do not turn an error into `null` merely to continue normal flow.

Cases to distinguish:

- **Target throws internally but catches and returns a fallback:** the join point observed at the outer method boundary can be a **normal return**.
- **Target throws out of the method:** there is no normal result; after-returning at that boundary **does not run**.
- **After-returning advice itself throws:** the target already returned normally, yet the caller may receive an exception from the advice. Error origins differ.
- **Around intentionally swallows/transforms the error:** this is a flow-control policy, no longer a pure observer.
- **`finally` inside the target throws after computing a return value:** the final outcome can be exceptional completion rather than the anticipated normal return.

When using Reflection, `Method.invoke` can wrap target-thrown errors in `InvocationTargetException`. Failing to unwrap `getCause()` properly can cause callers through the proxy to receive an unexpected error type. However, do not catch every exception from Reflection and treat all of them as business errors: access errors, API-signature mismatches, or errors in the advice itself carry distinct meanings.

## 12. Ordering of Multiple Advice Determines Which Result Is Seen

Suppose the chain is:

~~~text
Caller
  |
[Outer around normalizer]
  |
[Inner after-returning observer]
  |
[Target] -> null
  |
Inner observer sees null
  |
Outer normalizer turns null -> fallback
  |
Caller sees fallback
~~~

If you change the ordering or pick a different join point, the observer may see `fallback` instead of `null`. Thus "the return value received by advice" must be tied to **boundary and timing**.

Complex cases:

- An `around` may return a cached result without calling the target; an outer wrapper's after-returning may see a normal return even though the target did not run.
- Another `around` may call `proceed` twice for retries, producing multiple inner observations corresponding to attempts; an outer observer may see only the final result.
- An advice throwing an exception after the target completes normally causes outer layers to observe an error even though inner layers observed a normal return.
- Result-transforming advice can cause a method declared to return a primitive to fail conversion if the output is incompatible.

Document precedence/ordering explicitly per the AOP engine in use and test the **actual value received by the caller**, rather than checking only logs inside a single isolated advice.

## 13. Asynchronous Code: Returning a Future Is Not Returning the Final Data

In Java, the method:

~~~java
CompletableFuture<String> fetchAsync() {
    return new CompletableFuture<>();
}
~~~

has **normally returned a `CompletableFuture` object**. After-returning at the method boundary can receive that handle even when `future.isDone() == false`.

However, "returning a `Future`" differs from "the task completed with a `String`":

1. **Return stage:** the caller receives `CompletableFuture<String>`; advice attached to method normal return runs here.
2. **Completion stage:** the `Future` may complete with a value, complete exceptionally, or be cancelled at a later time.
3. **Consumption stage:** the caller calls `join()`, registers a callback, or uses another stage to read the result; exceptions here do not necessarily exit the earlier method call that created the `Future`.

If the requirement is to log the **final value of the task**, you must observe the `Future`'s completion via a mechanism such as `whenComplete` or an appropriate instrumentation layer:

~~~java
CompletableFuture<String> pending = startAsync();
pending.whenComplete((value, error) -> {
    if (error == null) {
        recordCompletionValue(value);
    } else {
        recordCompletionError(error);
    }
});
~~~

The snippet above is a **non-standalone illustration** because `startAsync` and the two `record...` functions are application services. `whenComplete` returns a new stage; errors inside the callback can affect dependent stages. Do not assume the callback runs on the caller's thread; inspect context, cancellation, propagation, and observer error policies.

Do not call `join()` immediately inside an after-returning advice just to obtain the final data unless it is part of the contract: doing so can **block the thread**, alter latency, and change error ordering.

## 14. Advanced Return Types: Generics, Erasure, Covariant Returns, and Bridges

### 14.1. Generic Return Types

For `List<String> names()`, the source Java signature has type argument `String`, yet runtime generic information is subject to **type erasure**. `Method.getReturnType()` normally returns the raw type `List.class`, while `Method.getGenericReturnType()` can supply parameterized type metadata if retained.

Generic advice should not cast every element to `String` merely because a generic declaration appears in documentation; follow type/metadata contracts and verify at appropriate boundaries.

### 14.2. Covariant Returns

Java allows a subclass to override a method with a narrower return type:

~~~java
class Base {
    Number value() { return 1; }
}
class Specialized extends Base {
    @Override
    Integer value() { return 2; }
}
~~~

The two signatures viewed on `Base` and `Specialized` have **different declared return types**. An engine selecting a call join point on the interface/base versus an execution join point in the implementation may resolve different return-type metadata. Do not blindly apply the `Method.getReturnType()` result of one `Method` to every call site of the same operation.

### 14.3. Bridge/Synthetic Methods

The compiler can generate bridge methods to maintain polymorphism with generics or covariant returns. A bytecode-level AOP engine may see methods not written directly in source code. When logging results or counting completions, check the tool's filtering policy for bridge/synthetic methods to avoid duplicate observations or wrong signatures.

### 14.4. Return Type of Target Differs from Return Type of Advice

The return type of the **target** is not the return type of the **advice function**. An advice function required by the engine's API to return `Object` or `void` does not alter the `int`, `String`, or `void` contract of the observed method. Distinguish the AOP engine's API boundary from the application's public API boundary.

## 15. Performance, Security, and Side-Effect Considerations

Return values can be very large objects, unmaterialized collections, lazy streams, objects whose `toString()` performs I/O, or sensitive data. Capturing an entire object graph for logging can cost more than the business call itself.

Practical guidelines:

- Record **meaningful metadata** (operation name, outcome kind, permissible element count, status) rather than the entire payload.
- Do not call `toString()` on arbitrary objects if the goal is merely to know whether a result exists.
- Do not consume an entire `Stream` or iterator just to log its size: that operation can exhaust data the caller needs.
- Do not mutate `List`, `Map`, or mutable DTOs when the advice is described as an observer.
- Distinguish log/metric sink errors from target exceptions; define a clear fail-open/fail-closed policy and do not swallow errors arbitrarily.
- Avoid logging passwords, access tokens, customer data, or exception contents that may contain private data.
- For asynchronous results, do not block inside after-returning to "wait for real data."
- Ensure observers are thread-safe if shared across requests; avoid storing single-invocation results in singleton mutable fields.
- Limit cardinality when placing return/result states into metric labels; do not use arbitrary business values as labels.
- If a result is a lazy or resource-bound object, observe only properties that can be read safely without triggering consumption or closing resources.

## 16. Limitations Based on the AOP Tool's Interception Mechanism

A pointcut expression matching `void reset()` in theory does not guarantee advice actually runs: that also depends on the engine, join point kind, and execution boundary.

| Context | What to Verify |
| --- | --- |
| Interface-based proxy | Does the call pass through the proxy? Does the interface declare that method? |
| Proxy needing method override | Are `private`/`final` methods or other modifiers restricted? |
| Bytecode weaving | Are the class and join point kind actually within the configured weaving scope? |
| Method call vs. method execution | Is return type/metadata interpreted at the caller or implementation? |
| Self-invocation | Does `this.method()` bypass the proxy? |
| `void` method | Does the engine allow after-returning without binding a return object? |
| Generics/bridge | Does the tool treat bridge/synthetic methods as separate join points? |
| Method returning `Future` | Does the tool observe method return or task completion? |
| Error in advice | Which exception does the caller see, and is there a policy to ignore observer errors? |

Not every technology shares the same syntax, result-binding scope, or advice kinds. To be sure, consult the join point model of the engine in use and write integration tests along **real call paths**, not just unit tests of the advice function.

## 17. Workflow for Designing Result-Handling Advice

1. **State the purpose clearly:** only count normal returns, log status, or actively transform results?
2. **Choose join point/pointcut:** call/execution, specific method, overloads/annotations, and actual interception path.
3. **Choose the least-powerful advice kind:** after-returning to observe normal results; around only if controlling or altering results is truly required.
4. **Classify return types:** `void`, primitive, nullable reference, container, generic, `Future`.
5. **Verify binding:** does the engine supply results for that join point kind? What happens for `void`?
6. **Define null policy:** record valid `null`, warn on contract violation, or normalize under an explicit transformation policy.
7. **Protect caller contracts:** values, types, exceptions, target execution count, and resources must be preserved if only observing.
8. **Restrict accessed data:** pick only approved fields/metadata; avoid serializing entire objects.
9. **Account for async/lazy:** do not equate `Future` return with task success; do not consume `Stream` for logs.
10. **Integration testing:** test the same method via proxy/weaving, direct path, error branch, and multiple wrappers in different orders.

A test matrix for `AdviceReturnDataDemo`:

| Case | Completion Type | Observer Expectation | Caller Expectation |
| --- | --- | --- | --- |
| `fetch("A")` | Normal, `String` | `item:A` | `item:A` |
| `fetch("none")` via `raw` | Normal, `null` | `<null>` | `null` |
| `fetch("none")` via `transformed` | Normal inner + outer transform | Inner observer sees `<null>` | Caller sees `fallback` |
| `sum(2,3)` | Normal, primitive `int` | `declared=int, value=5` | `5` |
| `reset()` | Normal, `void` | `declared=void, value=<void>` | No return value |
| `defer()` | Normal return pending `Future` | `Future(done=false)` | Receives `Future`, completes later |
| `crash()` | Exceptional exit | No `AFTER crash` | Receives original `IllegalStateException` |
| Direct target call bypassing proxy | Depends on target | No proxy observer | Per target contract |

## 18. Common Mistakes

1. **Equating `void` with `null`:** Reflection adapters may represent both via `null`, yet their contracts differ completely.
2. **Assuming `before` advice can already read the return value:** the result does not exist yet.
3. **Assuming after-returning means business success every time:** `false` or `Result.failure` can still be returned normally.
4. **Using `result.toString()` unconditionally:** fails on `null` and can expose data.
5. **Returning `null` from `around` for a primitive:** breaks the `int`/`boolean` return contract.
6. **Treating `Void` as equal to `void`:** a reference type differs completely from the no-return keyword.
7. **Changing results silently without documenting:** callers receive unexpected values even though the advice is named just for logging.
8. **Mutating mutable objects and thinking it is only observation:** callers can see the altered object.
9. **Treating `Optional.empty()` as having no normal return:** it is a valid object/container.
10. **Treating an incomplete `Future` as task success:** only the handle was returned normally.
11. **Calling `join()` inside after-returning:** can block and alter async semantics.
12. **Not unwrapping `InvocationTargetException` when using reflection:** callers see the wrong error source.
13. **Not checking overloads, bridges, and join point kinds:** picks the wrong method or observes duplicates.
14. **Assuming proxies see self-invocation or private methods:** real boundaries must be tested.
15. **Logging every result:** costs, data leaks, consuming lazy `Stream`s, and unintended side effects.
16. **Letting metrics errors mask target exceptions:** causes callers to receive wrong errors and skews counts.
17. **Ignoring the order of `around` wrappers:** observers may see original data different from what callers see.
18. **Only unit-testing the observer without AOP integration tests:** does not prove advice runs at the right points.

## 19. Self-Check Questions

**Question 1.** A method declared `String fetch()` returns `null`. Can after-returning advice run?  
**Answer:** Yes, because the target completed normally; the advice must handle `null` safely.

**Question 2.** Method `void reset()` returns no object. Can we measure duration or count normal completions?  
**Answer:** Yes, if the engine supports the corresponding join point and advice; there is no need to bind a non-existent result object.

**Question 3.** Are `Void task()` and `void task()` completely identical?  
**Answer:** No. `Void` is a reference type that can return `null`; `void` returns no value.

**Question 4.** Why should an observer using `Method.invoke()` check `getReturnType()` before interpreting `null`?  
**Answer:** Because `Method.invoke` returns `null` both when the method is `void` and when a reference-returning method actually returns `null`.

**Question 5.** If `around` replaces `null` with `fallback`, do an inner after-returning observer and the outer caller see the same result?  
**Answer:** Not necessarily; the inner observer may see `null` while the outer caller sees `fallback`.

**Question 6.** When a method declares `int` and the adapter receives an `Integer`, does the method's return type change to `Integer`?  
**Answer:** No; that is boxing inside the adapter; the declared type remains `int`.

**Question 7.** A method returns a pending `CompletableFuture`. After after-returning runs, has the task completed?  
**Answer:** Not necessarily. The method returned the handle, whereas task completion is a separate event.

**Question 8.** Why shouldn't after-returning results be used to automatically conclude every operation is a business success?  
**Answer:** It confirms only normal completion of the boundary; `null`, `false`, `Optional.empty()`, and `Result.failure` have distinct domain meanings.

**Question 9.** Should observation-only advice log entire results?  
**Answer:** Not by default; log only approved metadata/data to avoid cost, leaks, mutating objects, or consuming lazy data.

## 20. Summary

**Return data in advice must be understood across declared type, runtime value, and how the join point completes.** A `void` method has no result object yet can still complete normally; a reference-type method can return `null`; a primitive method can be boxed in an adapter; a `Future` returned normally does not mean task completion.

Use **after-returning** when observing normal results according to the engine's binding capabilities, **after-throwing** when observing exceptions, and **around** only when a contract genuinely requires controlling or altering results. For purely observational advice, preserve return values, exceptions, input data, and target execution counts. Finally, test `void`/`null`/primitive/reference/async/exception paths and real proxy/weaving boundaries to ensure the data advice sees is accurate, safe, and free of unintended side effects.
