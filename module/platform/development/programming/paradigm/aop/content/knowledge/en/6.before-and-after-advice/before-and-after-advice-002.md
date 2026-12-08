# Advice After Normal Completion and Handling Return Values

## 1. Purpose and placement of after-returning advice

In Aspect-Oriented Programming (**AOP**), **advice** is additional behavior applied at a *join point* (a point where interception can occur) selected by a pointcut. **After-returning advice** is the kind of advice that runs **when the observed operation completes normally**, meaning it does not exit the observed scope via an exception. This is the appropriate moment to inspect the return value, record successful outcomes, collect statistics, update metrics, and add technical behavior without mixing it into business logic.

For example, the method `Catalog.lookup("A7")` returns `"item:A7"`. When its join point is selected, an after-returning advice can record the result type and response latency. The author of `lookup()` only needs to care about looking up items, without copying logging code into every similar method.

**Key definition:**

> After-returning advice is triggered after the join point completes **normally**; if result binding is supported, the advice can observe the return value according to the capabilities of the AOP mechanism.

The word "success" in some descriptions only refers to **control-flow success at the join point** (normal completion); it does not automatically confirm that the business goal was achieved. A method returning `false`, `null`, a `NOT_FOUND` status code, or `Result.failure(...)` is still a **normal return** if it does not throw an exception. Therefore, if you want to measure "business success," the advice must interpret the result contract or use an appropriate domain signal.

Conversely, when the target throws an exception out of the join point and no inner layer handles it and returns normally, **after-returning advice attached at that boundary does not run**. That situation belongs to `after-throwing`, `after/finally`, or an `around` advice with an error branch, depending on the mechanism.

## 2. Distinguishing after-returning from easily confused advice types

| Advice type | Trigger timing / condition | Normal result available? | Common purpose |
| --- | --- | --- | --- |
| **Before** | Before transferring control into the selected point | Not yet | Log start, validate context |
| **After returning** | Only after the selected point completes normally | Observable if provided by the mechanism | Success audit, inspect/count return values |
| **After throwing** | When the selected point ends with an exception | No normal return value for that invocation | Failure audit, classify exceptions |
| **After / finally** | When the enclosed scope is exited, whether normally or with an error | Result is not always present | Cleanup, overall duration measurement |
| **Around** | Surrounds execution, with authority to forward | Can receive and handle results/exceptions | Caching, timing, intentional retry |

Suppose a selected join point executes along the following path:

~~~text
Caller
  |
  v
[Before] ---> [Target method]
                   |
           +-------+--------+
           |                |
      normal return      throws error
           |                |
           v                v
    [After returning]  [After throwing]
           |                |
           +-------+--------+
                   v
              [After/finally]
                   |
                   v
       Caller receives result or error
~~~

The diagram **only illustrates conceptual branches**, not a universal ordering specification for all tools. When multiple aspects apply together, the ordering and nesting of advice must follow that technology's precedence/weaving contract. Most importantly, the **after returning** and **after throwing** branches are distinguished by how the join point ends.

If a method has an internal `try/catch`, it can throw an error and then **catch it itself** and return a fallback value. From outside the method execution boundary, the final outcome is still normal completion. Therefore, after-returning can run even though an internal exception occurred. Designers must decide whether they want to observe the **final outcome** or **every exception ever raised**; those are not the same requirement.

## 3. Return values: declared type, runtime type, and binding

### 3.1. Declared return type differs from actual runtime object

A method `Object find()` can return a `String`, another object, or `null`. Its declared signature is `Object`, while the runtime object type depends on each invocation. If a pointcut selects based on the declared return type, matching results may differ from having the advice check the actual returned object's type.

Example:

~~~java
Object result = target.find(); // declared Object
if (result instanceof String s) {
    System.out.println("String with length " + s.length());
}
~~~

This is an **illustrative** snippet, not a standalone runnable program since `target` is not defined. Message: inside advice, only cast the result after verifying the contract or actual runtime type. Do not assume every method named `find` returns a `String`.

### 3.2. A `null` value can still be a normal return

`String lookup("missing")` returning `null` does not throw an exception if `null` is part of the return contract. After-returning can still run. If the advice code executes `result.toString()` without checking, **the advice itself** may throw a `NullPointerException` and cause the caller to fail even though the target completed normally.

Use safe observation such as `String.valueOf(result)` when only a display label is needed, while still considering sensitive data and `toString()` cost. An object with a heavy or error-prone `toString()` is not suitable for indiscriminate logging.

### 3.3. Does a `void` method complete normally?

Yes. `void ping()` running to the end or executing `return;` without throwing an error is a **normal completion**. After-returning can be triggered at that join point if the AOP mechanism supports the corresponding join point/return type. However, there is **no business return value** to bind like a `String` object.

In Java Reflection, `Method.invoke()` returns `null` when the target is declared `void`. Thus, checking `result == null` in a reflection wrapper is **insufficient** to distinguish between "returned a `null` reference" and "a `void` target". You must inspect `method.getReturnType() == void.class` or the contract provided by the AOP engine.

### 3.4. Primitives, boxing, and generics

Methods returning `int`, `boolean`, or `long` also complete normally. If an advice API provides all results via the `Object` type, primitive values may be **boxed** into `Integer`, `Boolean`, or `Long`. This is an adapter/engine detail and does not mean the target's signature changed to a wrapper type.

Generic types such as `List<String>` may undergo **type erasure** at runtime. Do not infer that merely inspecting `Object result` proves every element is a `String`. Check how the technology binds results and verifies actual data structures.

## 4. Observing the return value vs. replacing the return value

This is the most important distinction of the topic.

**After-returning advice typically aims to observe normal completion.** Many AOP models separate this advice type from the authority to **replace the return value**: it is called after the target has computed the result, and does not use the `return` value of the advice function itself as the new value for the caller. However, each engine's API may offer special capabilities; read the specific contract rather than asserting a single syntactic limitation across all tools.

Separate three cases:

1. **Non-intrusive observation:** the advice reads the value to compute metrics, check data types, or write an audit log, and the caller still receives the original result.
2. **Mutating a shared mutable object:** if the advice obtains a reference to a mutable `List`, `Map`, or DTO and modifies its internals, the caller can observe the change **even if the advice did not replace the returned reference**. This is a side effect that can break contracts and cause race conditions; avoid doing this if the policy is strictly logging.
3. **Truly replacing the result:** turning `null` into a default object, caching results, enriching data before the caller receives it, or applying a fallback is **changing semantics**. This situation typically requires an `around` advice or an engine-supported transformation mechanism, with thorough testing for types, exceptions, and how many times the target executes.

Illustrative pseudocode (not a standalone runnable API):

~~~text
afterReturning(joinPoint, returnedValue):
    metrics.observe(returnedValue)   # observe only

around(joinPoint, proceed):
    original = proceed()
    return transform(original)       # can replace result for caller
~~~

Do not choose `around` merely to print a return value. Authority over `proceed` brings the ability to call the target **0, 1, or multiple times** and easily introduces bugs if forwarding is forgotten, side effects are duplicated, or exceptions are swallowed.

### 4.1. Advice return value vs. target return value

If an engine requires the advice function to have a return type of `void`, `Object`, or another type, the return type of the **advice function** should not be confused with the return type of the **target join point**. What after-returning does is determined by the advice application contract; simply writing `return newValue;` inside the advice function does not guarantee the caller receives `newValue`.

### 4.2. An "error" result can still be a normal return

Example:

~~~java
record SaveResult(boolean success, String message) {}

SaveResult save(boolean accepted) {
    if (!accepted) return new SaveResult(false, "rejected");
    return new SaveResult(true, "saved");
}
~~~

This example only illustrates result semantics, not a standalone program with `main`. Both branches **are normal returns**. After-returning runs on both if the pointcut matches; you cannot count every advice execution as "number of successful transactions." Business statistics must inspect `success()` or use an appropriate domain event.

## 5. Runnable Java 17+ example: after-returning across result types

To illustrate without requiring a dedicated AOP engine, we build a **JDK dynamic proxy** acting as an adapter at the call boundary. The program includes methods returning `String`, `null`, `int`, `void`, `CompletableFuture`, and throwing an exception.

- `ResultObserver.afterReturning(...)` represents **behavior after normal completion**.
- In `observe()`, only when `method.invoke()` **returns normally** is the observer invoked.
- If the target throws an exception, reflection's `InvocationTargetException` is unwrapped to preserve the original cause; `afterReturning` does not run for that invocation.
- The display helper checks `void`, `null`, and `Future` to produce deterministic stdout independent of object identity/hash codes.
- The example is **not a full AOP engine**: it only intercepts calls through the interface proxy and does not automatically add join points inside the target body.

Create file `AfterReturningDemo.java`:

~~~java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.util.concurrent.CompletableFuture;

public final class AfterReturningDemo {
    interface Catalog {
        String lookup(String key);
        int twice(int number);
        void ping();
        CompletableFuture<String> async(String key);
        String fail();
    }

    static final class CatalogCore implements Catalog {
        @Override
        public String lookup(String key) {
            System.out.println("BUSINESS lookup " + key);
            return "none".equals(key) ? null : "item:" + key;
        }

        @Override
        public int twice(int number) {
            return number * 2;
        }

        @Override
        public void ping() {
            System.out.println("BUSINESS ping");
        }

        @Override
        public CompletableFuture<String> async(String key) {
            System.out.println("BUSINESS async");
            return new CompletableFuture<>();
        }

        @Override
        public String fail() {
            System.out.println("BUSINESS fail");
            throw new IllegalStateException("storage unavailable");
        }
    }

    static final class ResultObserver {
        void afterReturning(Method method, Object result) {
            String display;
            if (method.getReturnType() == void.class) {
                display = "<void>";
            } else if (result instanceof CompletableFuture<?> future) {
                display = "Future(done=" + future.isDone() + ")";
            } else {
                display = String.valueOf(result);
            }
            System.out.println("AFTER_RETURNING "
                    + method.getName() + " -> " + display);
        }
    }

    static Catalog observe(Catalog target, ResultObserver observer) {
        return (Catalog) Proxy.newProxyInstance(
                Catalog.class.getClassLoader(),
                new Class<?>[]{Catalog.class},
                (proxy, method, args) -> {
                    Object result;
                    try {
                        result = method.invoke(target, args);
                    } catch (InvocationTargetException wrapped) {
                        Throwable original = wrapped.getCause();
                        System.out.println("EXCEPTION "
                                + method.getName() + " -> "
                                + original.getClass().getSimpleName());
                        throw original;
                    }
                    observer.afterReturning(method, result);
                    return result;
                });
    }

    public static void main(String[] args) {
        Catalog catalog = observe(new CatalogCore(), new ResultObserver());
        System.out.println("CALLER " + catalog.lookup("A7"));
        System.out.println("CALLER " + catalog.lookup("none"));
        System.out.println("CALLER " + catalog.twice(3));
        catalog.ping();
        System.out.println("CALLER ping done");

        CompletableFuture<String> pending = catalog.async("A7");
        System.out.println("CALLER future.done=" + pending.isDone());
        pending.complete("async:A7");
        System.out.println("CALLER async.result=" + pending.join());

        try {
            catalog.fail();
        } catch (IllegalStateException original) {
            System.out.println("CALLER caught " + original.getMessage());
        }
    }
}
~~~

Compile and run on JDK 17 or higher:

~~~bash
javac --release 17 -encoding UTF-8 AfterReturningDemo.java
java AfterReturningDemo
~~~

Exact output (verified using the Java compiler with `--release 17`):

~~~text
BUSINESS lookup A7
AFTER_RETURNING lookup -> item:A7
CALLER item:A7
BUSINESS lookup none
AFTER_RETURNING lookup -> null
CALLER null
AFTER_RETURNING twice -> 6
CALLER 6
BUSINESS ping
AFTER_RETURNING ping -> <void>
CALLER ping done
BUSINESS async
AFTER_RETURNING async -> Future(done=false)
CALLER future.done=false
CALLER async.result=async:A7
BUSINESS fail
EXCEPTION fail -> IllegalStateException
CALLER caught storage unavailable
~~~

### 5.1. Branch-by-branch analysis

**`lookup("A7")`:** the target computes `"item:A7"` and returns normally. The observer receives and prints that exact value, and the caller also receives `"item:A7"`. This demonstrates an advice model that **observes without replacing** the result.

**`lookup("none")`:** the target returns `null` normally. The observer prints `null` and the caller still receives `null`. No error occurs merely because the result is `null`.

**`twice(3)`:** the target returns `int 6`; reflection represents it as an `Object` via boxing. The observer prints `6`, yet the interface signature remains `int twice(int)`, unchanged.

**`ping()`:** the target has return type `void`. `Method.invoke()` supplies `null` to the adapter, but the observer checks `void.class` and prints `<void>` instead of mistaking it for a `null` reference return.

**`async("A7")`:** the target creates and immediately returns an **incomplete** `CompletableFuture`. Because the method returned normally, after-returning runs and observes `Future(done=false)`; the caller completes the Future afterward. This is proof that **method return** differs from **asynchronous completion**.

**`fail()`:** the target throws `IllegalStateException`. The adapter prints a separate `EXCEPTION` event (purely to illustrate the error path), and the caller catches the original cause; **there is no `AFTER_RETURNING fail` line**. The adapter's `EXCEPTION` branch is not an instance of after-returning advice.

### 5.2. Exact scope of the example

The proxy only observes calls **going through the `catalog` object** via the `Catalog` interface. Calling `new CatalogCore().lookup("A7")` directly will not invoke `ResultObserver`. Do not infer from this example that private methods, constructors, field access, self-invocation, or direct calls create join points. Another weaving mechanism may offer different coverage, which should be verified against documentation and actual tests.

In the example, every method declared on `Catalog` passes through the observer if it returns normally; we have not added a pointcut condition to filter specific methods. In an application, you can combine signature or annotation selectors to narrow the scope and avoid logging unnecessary details.

## 6. When is a result considered complete?

### 6.1. A method returning normally from `try/catch`

~~~java
String load() {
    try {
        return readPrimary();
    } catch (IllegalStateException error) {
        return "fallback";
    }
}
~~~

This is **illustrative Java pseudocode**, not standalone because `readPrimary()` is undefined. If the error is caught by the handler and `load()` returns `"fallback"`, after-returning at the `load()` boundary can run and see `"fallback"`. Even though an internal error occurred, the execution of `load()` ultimately **did not throw an exception outward**.

If the handler also throws, or a subsequent `finally` throws, the final outcome can be exceptional completion and after-returning will not run at that boundary.

### 6.2. Early returns

A method with multiple `return` branches still ends normally whenever it does not throw. After-returning operates on the **join point completion event**, regardless of whether the target passed through one or many `return` statements in source code. If the advice needs to know which logic branch was taken, inspecting only the return value may not suffice; a clearer business signal is needed.

### 6.3. `void` and constructors

A `void` method can complete normally, whereas a **constructor** is a different join point kind in models that support it. Do not automatically apply "method after returning" rules to constructors, field access, or exception handlers if the tool does not define how they apply. The fact that a constructor completes normally does not mean a pointcut selecting method execution automatically selects the constructor.

## 7. Errors originating in after-returning advice itself

One major risk is: **the target succeeded, yet the after-returning advice itself throws an exception**.

For example, the advisor executes `result.toString()` when `result == null`, or calls an audit service that is disconnected. The target completed normally, yet if the error from the advice propagates to the caller, the caller may see **the entire call fail**. In this case:

- "Target succeeded" and "caller received a successful result" are two different statements.
- The advice's error-handling policy must be specified, rather than arbitrarily swallowing all errors or letting secondary errors override important ones.
- Observation failures (metrics, logging) may be reported through a separate channel if requirements allow, but handling must be consistent and safe.
- If the advice intentionally validates and rejects a result, that is behavior affecting the caller contract; treat it as a design decision, not just a log statement.

In the Java example, `observer.afterReturning(...)` is placed **after** the `try/catch` dedicated to `method.invoke(...)`. Consequently, an error thrown by the observer is not mislabeled as an `EXCEPTION` of the target. Separating error sources is essential when designing reliable advice.

### 7.1. Avoid logging sensitive data

Return values may contain access tokens, hashed passwords, user identifiers, payment details, or personal payloads. Advice should not serialize the entire object graph into logs merely because it is readily available from the join point. Choose necessary fields, mask data, enforce length limits, and use appropriate sampling and retention policies.

### 7.2. Avoid unintended call loops

If the advice logs via an API that is itself selected by the same audit pointcut, logging can trigger the advice again and lead to **uncontrolled recursion**. Pointcuts should exclude internal logging/metrics mechanisms or use a reentrancy guard with a clear contract.

## 8. Asynchrony: after-returning vs. after-completion

In asynchronous systems, a method can return a `CompletableFuture<T>`, promise, stream, or handle to work that will occur later. There are at least two distinct points in time:

1. **Method return:** the method returns the handle object normally. After-returning for the method execution/call can run immediately.
2. **Task completion:** the asynchronous work completes with success or failure. This can happen later, on another thread, or never if the task hangs.

The `async()` example above returned a pending `CompletableFuture`: after-returning saw that *handle*, without having `T` available inside. If the Future completes with an exception later, the method that created the Future still had a **normal return**. Do not rely solely on the after-returning count of a Future-returning method as the count of successful tasks.

If you want to observe the final outcome, attach a completion callback to the handle with clear policies for normal completion, exceptional completion, and cancellation. This is **additional asynchronous observation**, not synonymous with `after returning` advice on the original method. If the callback transforms the returned Future, it may alter semantics and requires testing.

Illustrative callback example (not standalone):

~~~java
CompletableFuture<String> future = startAsyncJob();
future.whenComplete((value, error) -> {
    if (error == null) {
        recordTaskSuccess(value);
    } else {
        recordTaskFailure(error);
    }
});
~~~

`startAsyncJob`, `recordTaskSuccess`, and `recordTaskFailure` are hypothetical components. `whenComplete` registers behavior observing the final outcome; exceptions produced by the callback follow API-specific rules affecting the returned stage and must be reviewed. Do not assume `whenComplete` runs on the same thread or context as the original caller.

## 9. Multiple advice ordering affects the observed result

Suppose `A` and `B` both observe the return of a method, with `B` inside an `around` of `A`. The actual sequence depends on the composition mechanism—for example:

~~~text
Around A enter
  Around B enter
    Target -> original result
  Around B exit
Around A exit
Caller receives final result
~~~

If layer B is a **transformer around** turning `original` into `modified` before returning to A, then an after-returning observer **inside** B may see `original`, whereas an observer **outside** B may see `modified`. This is why "the return value seen by advice" is always tied to a **specific join point and wrapper layer**, not always the final result the caller receives.

Clarify the following before combining:

- Which advice runs before/after; ordering is governed by precedence, configuration, or weaving, **never assumed from source file order**.
- Does one layer's after-returning observe the result before or after transformations in another layer?
- Can an `around` layer skip calling `proceed`? If it returns a cached result normally, outer advice may observe a normal return even though the target did not run.
- If a layer throws an exception after the target returns, outer advice may observe **exceptional completion**, while inner observers already saw normal completion.

For systems requiring accurate auditing, define **"the result after which layer"** is being measured and test multiple matching advices together.

## 10. Designing a contract for observing return values

A well-designed after-returning advice should explicitly specify:

| Decision | Question to answer |
| --- | --- |
| Pointcut scope | Which methods are selected? Are internal logging/metrics excluded? |
| Result types | Inspect declared type, runtime type, or both? Are `void`, `null`, primitives, generics handled? |
| Success semantics | Count normal returns or business success inside `Result`? |
| Observed data | Count only, log status codes, sizes, or safe hashes? |
| Advice errors | Are logging/metrics failures reported separately or do they fail the call? |
| Mutable impact | Could it accidentally mutate the object graph used by the caller? |
| Ordering | Before/after which transformers does the advice run? |
| Async | Is the outcome measured at method return or final task completion? |
| Interception capability | How are call/execution join points, proxies, weaving, and self-invocation supported? |
| Resources | Are sampling, cost limits, and thread-safe counters in place? |

An example of semantically accurate measurement: instead of incrementing `businessSuccess++` in every after-returning of `save()`, record `normalReturns++` first; if `save()` returns a `SaveResult` with a `success` flag, a separate measurement reads that flag for domain statistics. The two metrics will differ when business logic rejects a request without throwing an error.

## 11. Testing after-returning

Use the following table as a contract test checklist:

| Case | Target outcome | After-returning at that boundary? | Additional verification |
| --- | --- | --- | --- |
| Returns `"item:A7"` | Normal | Yes if pointcut matches | Advice and caller see exact value |
| Returns `null` | Normal | Yes | No `NullPointerException` from observer |
| Returns `int 6` | Normal | Yes | Boxing in adapter does not alter API signature |
| `void` method | Normal | Yes if join point/engine supports it | Distinguish `void` from returning a `null` reference |
| Target throws `IllegalStateException` | Exception | No | Caller receives exact original exception |
| Target catches error internally, returns fallback | Normal at outer boundary | Yes | Distinguish normal return from recovered business error |
| Returns `Result.failure(...)` | Normal | Yes | Do not add to business success automatically |
| Returns pending Future | Normal at method | Yes | Do not treat pending Future as completed task |
| Future fails after method returns | Normal at method; failed in task | Yes at method; task event via separate mechanism | Observe completion properly |
| Advice itself throws | Target may have succeeded | Target normal completion already occurred | Clear error policy and caller contract |
| Direct call bypassing proxy | Per target | Proxy advice does not run | Distinguish matching from interception |
| Two advices in different order | Per layer | Per point/layer | Check values at each layer and caller |

Do not only unit test an `afterReturning(...)` method with mocked results. That tests observer logic but **does not prove** the engine selected the right pointcut, ran the right advice type, and preserved the return value for the caller. Integration tests crossing the real instrumented boundary are essential.

### Useful assertions

- Call `lookup("A7")` via proxy: observer runs **once**, receives `"item:A7"`, and caller still receives `"item:A7"`.
- Call `lookup("none")`: observer still runs and handles `null` safely.
- Call `fail()`: observer does **not** run; caller receives the original `IllegalStateException`.
- Call `async("A7")`: observer sees the Future on return; completing the Future does not automatically trigger **another after-returning of the same method**.
- Call `CatalogCore` directly: no events from the proxy's observer.
- Reorder wrappers/transformers: record what the observer sees at each layer and compare against the caller's final result.

## 12. Common misconceptions

1. **"After returning always means business success."** False: returning `false`, `null`, or `Result.failure` is still normal completion.
2. **"After returning also runs when an exception is thrown."** False at the selected boundary; that is the exceptional completion branch.
3. **"Returning `null` means there is no return."** False; `null` is a reference-type value and differs from `void`.
4. **"A `void` method cannot complete normally."** False; it has normal completion even without a result object.
5. **"Whatever the advice `return`s is what the caller receives."** There is no general rule like that; consult the engine's after-returning contract. Transforming results is typically the job of `around` or a dedicated API.
6. **"Mutating a mutable DTO in advice does not affect the caller."** False; the same reference may continue to be used.
7. **"A returned Future means the task is done."** False; distinguish returning a handle from completion.
8. **"If the target succeeds, the caller definitely succeeds."** Subsequent advice can still fail or transform the result.
9. **"Two advices will always observe the same value."** Wrapper/transformer ordering can cause different layers to see different results.
10. **"Adding after-returning intercepts every method."** Interception depends on pointcuts, call/execution, proxies/weaving, and actual call paths.
11. **"Logging the entire return value is safe and cheap."** Data may be sensitive, objects may be large, and `toString()` may be expensive or have side effects.
12. **"Once the target returns normally, advice cannot throw."** False; errors from the advice itself can still impact the caller.

## 13. Self-check questions

**Question 1.** A method returns `Result(success=false)` without throwing an exception. Does after-returning run?  
**Answer:** It can run if the pointcut matches and the engine supports it; that is a normal return even though business logic reported failure.

**Question 2.** What is the difference between `void` and a `null` result when observed via Java Reflection?  
**Answer:** Both can cause `Method.invoke()` to return `null`, yet `void` has no business return value whereas `null` is the value of a method with a reference return type; inspect the return type to tell them apart.

**Question 3.** To change result `"A"` into `"B"` before the caller receives it, should you default to using after-returning?  
**Answer:** No. Many after-returning models are designed for observation; replacing results usually requires `around` or a transformation mechanism supported and tested in the tool.

**Question 4.** A method returns a pending `CompletableFuture` and the task later fails. Can after-returning run after the method returns?  
**Answer:** Yes, because the method itself returned the Future normally; knowing about the task failure requires observing completion separately.

**Question 5.** If `lookup()` succeeds but the logging advice throws an exception, is the caller guaranteed to receive `lookup()`'s result?  
**Answer:** No. It depends on whether the advice's error is handled or propagated; error policies must be specified and tested.

**Question 6.** Why shouldn't you rely solely on a `result` variable to count "business successes"?  
**Answer:** The result could be `null`, a failure status inside a response object, or a still-pending async handle; defining business success requires a clearer contract than normal completion.

## 14. Summary

**After-returning advice** triggers after a selected join point **completes normally** and is typically used to **observe return values** without tangling with business logic. Using this advice properly requires distinguishing **normal return from business success**, **`void` from `null`**, **declared types from runtime values**, **observing from replacing results**, **method return from async task completion**, and **target errors from advice errors**. When multiple aspects participate, define boundaries and ordering so you know precisely which value is observed. Test caller outcomes, exception branches, and weaving/proxy scope to ensure the cross-cutting policy behaves as intended.
