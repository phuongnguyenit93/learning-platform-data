# Preserving Return Types and Return Value Semantics

## 1. Why Is "Returning the Right Type" Not Enough?

In **Aspect-Oriented Programming (AOP)**, advice intercepts **join points** selected by a pointcut. Especially with **around advice**, the mechanism may allow the advice to receive the result of `proceed()`, return that result to the caller, replace it, or skip invoking the continuation and decide the return value itself.

This is a powerful capability, yet also a source of subtle bugs: a method can **return a value of the right type at the language level** while **violating the business contract**. For instance, a method returning `int` to represent a count:

- Returning `0` might mean *no matching records*.
- Returning `-1` might be a valid status code under a legacy contract.
- Returning `7` might be the actual element count.
- Throwing an exception might mean *unable to compute the result*, which is completely different from returning `0`.

If an advice encounters an error and arbitrarily returns `0`, the `int` type remains valid, yet the caller may think the computation succeeded and the true result is zero records. A call that **masks a failure with a syntactically valid value** can be more dangerous than throwing an explicit error.

This lesson clarifies two separate questions:

1. **Type correctness:** does the value returned by the advice conform to the method's declared return type, runtime casts/unboxing, generic contract, and abstraction?
2. **Semantic correctness:** does that value preserve the intended meaning of success, absence, failure, identity, side effects, and lifecycle promised to the caller?

**Core principle:** A purely observational advice should **preserve the target's result and error**, unless a transformation policy has been explicitly defined and tested. An advice that intentionally modifies the result must uphold both **the type contract and the semantic contract**, not merely satisfy the compiler.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish **declared return type**, runtime type, generic type, returned data, and business meaning.
2. Analyze around advice, after-returning, short-circuiting, caching, fallback, and retry over return values.
3. Understand edge cases involving **primitives, boxed types, `void`, `null`, `Optional<T>`, collections, generics, and covariant returns**.
4. Distinguish **returning an asynchronous handle** from **task completion**, preserving `CompletionStage` and callback semantics.
5. Recognize bugs caused by **unboxing null**, **runtime casts**, **generic erasure**, **swallowing exceptions**, **changing identity**, and **losing error policies**.
6. Understand the limits and behavior of **JDK dynamic proxies/reflection**, without confusing them with every AOP engine.
7. Design **transparency** rules for observational advice and **explicit transformation** rules for result-modifying advice.
8. Run a deterministic Java 17 example demonstrating primitives, `Optional`, `void`, futures, and type errors.
9. Build a test matrix verifying result/error preservation across happy paths, failures, cache hits, async execution, and concurrency.

This lesson covers AOP in general and does not rely on any specific product's syntax. How a particular engine checks types or permits `proceed`/return transformations may vary.

## 2. What Layers Comprise a Real Return Contract?

A method can be described across multiple layers:

| Contract Layer | Question | Example |
| --- | --- | --- |
| **Declared type** | What type does the method signature advertise? | `int count()`, `Optional<Item> find()`. |
| **Runtime representation** | What object does the caller/proxy receive; is there casting/unboxing? | `int` may be represented as `Integer` when passing through reflection. |
| **Nullability** | Is `null` valid? | `String` may be nullable by contract; `Optional<T>` normally should not be `null`. |
| **Generic shape** | Do inner elements/values have valid types? | `List<String>` should not contain an `Integer`. |
| **Domain meaning** | What does each value mean? | `0` = no results, not a failed request. |
| **Identity/mutability** | Must it be the same object/reference, or preserve state? | Stream, entity, iterator, mutable DTO. |
| **Side effects** | How many times does the target run, and what does it do? | Cache advice may skip the target; retry may re-run it. |
| **Error contract** | Are errors synchronous exceptions or encoded in the result? | Throw, `Result.failure`, exceptional future. |
| **Temporal contract** | When is the result "ready"? | Future returns before the task completes. |
| **Ownership/lifecycle** | Who closes, cancels, or releases it? | Stream, cursor, publisher, resource handle. |

An advice that preserves only the **declared type** does not necessarily preserve the remaining layers.

### 2.1. Example: Same `boolean` Type, Different Meanings

A method `boolean transfer(...)` might specify:
- `true`: transfer succeeded;
- `false`: request was processed but lacked eligibility;
- exception: system cannot confirm whether the operation committed.

If an advice catches all errors and returns `false`, it equates **an intentional rejection** with **the system being unable to confirm the outcome**. The compiler cannot detect this semantic discrepancy.

### 2.2. Example: Same `List<Item>` Type, Different Count and Ordering

An advice returning `Collections.emptyList()` in place of a populated list: right reference type, wrong contents. An advice sorting the list: elements may match, yet a "preserve insertion order" contract is broken. Returning the **same reference** instead of a copy or vice versa can affect the caller when the collection is mutable.

### 2.3. Not Every Transformation Is Wrong

A **mapping/normalization advice** may be designed to:
- Redact sensitive data per policy;
- Convert a result into a canonical form;
- Return data from a cache;
- Apply an explicit fallback rule;
- Wrap the result into another abstraction if the method signature allows it.

In such cases, **modifying the result is the intended behavior**—it must be published, ordered, and tested, not mislabeled as an "observation-only advice".

## 3. How Before, After, and Around Differ in Return Handling

### 3.1. Before Advice

Before advice runs prior to the rest of the chain. In a simple model, it **does not directly receive the completed target's result**, because the result does not yet exist. It can prepare context, check preconditions, or throw an error, depending on tool capabilities.

If a before advice throws an error prior to `proceed`, the target may not have run. That alters the **execution contract**, even without directly altering a return value's type.

### 3.2. After-Returning Advice

After-returning observes normal completion. It can be used to log types, record metrics, or classify successes. However, some AOP APIs only **grant read/observation access**, not allowing result replacement simply by reassigning a received parameter. Other engines may support explicit transformation.

**Do not assume:** "reassigning the `result` variable inside after-returning guarantees the caller receives the new value." To replace a result, use the exact abstraction guaranteed by the engine to affect the caller, and test it in practice.

### 3.3. After-Throwing Advice

If the target throws a synchronous exception, after-throwing can observe the exception escaping the join point. However, if an inner around advice catches the error and returns a fallback, outer layers see a **normal return** and do not automatically see the original error.

When a method returns a future, an exception reported **inside the future upon later completion** also does not automatically become a synchronous exception thrown by the method invocation.

### 3.4. Around Advice

An around advice can express logic such as:

~~~text
around:
    before()
    try:
        original = proceed()
        observeResult(original)
        return original
    catch failure:
        observeError(failure)
        throw sameFailure
    finally:
        cleanup()
~~~

This is **pseudocode**, not universal syntax. It illustrates a **transparent observer**: the result is returned intact, the error is rethrown, and cleanup does not intentionally alter the outcome.

If `return original` is replaced with `return newValue`, you must answer:
- Is `newValue` valid for the declared return type?
- Is `null` valid for the caller?
- Do immutability/ordering/identity change?
- Does it lose errors or create false success?
- If the target returns a stream/future, are lifecycle and cancellation preserved?
- Has the caller been informed of the transformation as part of the contract?

### 3.5. `proceed()` Does Not Automatically Preserve Semantics

Some around advices **may skip calling `proceed`** (cache hit, rate limit, fallback) or call it multiple times (retry, if the engine permits). Another advice might mutate arguments before proceeding. Thus, even when the final value has the right type, **the target's execution count and side effects** can still change.

A retry advice must not assume every method is idempotent. Two invocations can create two transactions or two notifications even if both ultimately return the same success `String`.

## 4. Primitive and Boxed Types: Right Value, Right Representation

Java has primitive types such as `boolean`, `byte`, `short`, `int`, `long`, `float`, `double`, `char`. Reflection/proxies typically pass primitive values via **wrapper objects** such as `Integer` or `Boolean` at the `Object` level.

For the method:

~~~java
interface Counter {
    int getCount();
}
~~~

An `InvocationHandler` of a **JDK dynamic proxy** can return `Integer.valueOf(5)` to represent `int 5`. The generated proxy performs the appropriate cast/unboxing when returning to the caller. However:

- Returning `null` for an `int` method causes unboxing to fail with `NullPointerException`.
- Returning `String "5"` for an `int` method is not auto-parsed into a number; it can throw `ClassCastException`.
- Returning an **incompatible wrapper** such as `Long` for an `int` method is likewise not treated as a valid primitive conversion at the JDK proxy boundary.
- Returning `Integer.valueOf(0)` is **type-valid**, yet whether `0` has the right meaning is still governed by the domain contract.

These points are stated specifically within the scope of **JDK dynamic proxies**. A bytecode weaver might check types at compile time or reject a transformation via a different mechanism; do not assume every engine throws the exact same exception at the exact same place.

### 4.1. Beware of Numeric Types

`int` and `long` have different value ranges. If an advice converts `long` to `int`, data can overflow/narrow. If an advice uses `double` instead of `BigDecimal`, precision loss can break financial logic. Matching compile-time signatures does not automatically guarantee precision, rounding, or unit semantics.

### 4.2. `boolean` Does Not Mean "Never Throws"

Returning `false` instead of an exception can conflate a valid outcome with a system failure. If an API defines a sentinel like `-1`, do not invent a new sentinel from a primitive default simply because the advice does not know what to return.

### 4.3. Preserve `0`, `false`, and `-1` During Pure Observation

A metrics advice may need to distinguish:
- Target returns `0`: normal, actual result is 0;
- Target returns `-1`: normal if the domain defines that sentinel;
- Target throws an error: no normal return value.

Do not automatically attach the label "error" to every non-positive number unless the method contract explicitly specifies it.

## 5. `void`: Returning No Business Value Still Carries a Contract

A `void notifyUser(...)` method **provides no return value to the caller**. Yet it can have side effects: persisting data, emitting events, sending emails, or mutating state.

In JDK reflection, `Method.invoke` returns `null` when a `void` method completes normally. In a JDK dynamic proxy, `InvocationHandler` has signature `Object invoke(...)`; returning `null` for `void` is the natural convention.

**Do not infer:** that `null` at the reflection layer means the target "returned null data". With `void`, the caller receives no business value to inspect.

### 5.1. `void` Still Has Success/Failure

If `void save()` throws `IOException`, an observing around advice must rethrow the proper error per contract. If the advice swallows the error and returns normally, the caller may assume the side effect succeeded even though it never completed.

### 5.2. Do Not Confuse "No Result" with "No Side Effect"

A cache advice cannot simply skip a `void` method and return immediately just because there is no return value to cache. The target may be performing crucial side effects; skipping is a behavioral change, not a safe default optimization.

## 6. Reference Types and `null`: Type-Compatible Yet Contract-Violating

For reference types such as `String`, `Customer`, `List<Item>`, `Optional<Item>`, or `CompletionStage<T>`, `null` is a reference value that can pass runtime casts without immediately throwing `ClassCastException`.

This **does not prove `null` is valid under the API**.

For example, an API:

~~~java
Optional<String> find(String id);
~~~

might publish:

> "Always returns a non-null `Optional`; `Optional.empty()` means not found."

If an advice returns `null` on a cache miss, the call **can still cross the type boundary** because `Optional` is a reference type. However, the caller subsequently invoking `result.isPresent()` will hit `NullPointerException` or be forced to write defensive code contrary to the contract. `null` and `Optional.empty()` are not equivalent.

### 6.1. `Optional.empty()` Is Not an Error

`Optional.empty()` typically represents **a successful absence of a value** under the API; an exception represents **an inability to perform the lookup**, which may be a distinct state. An advice should not turn every exception into empty merely because the method returns `Optional`.

For instance, looking up an account:
- `Optional.empty()`: account does not exist.
- Exception from storage: unable to determine whether it exists.
- `Optional.of(account)`: valid account found.

Masking a storage failure with empty can lead to wrong decisions such as "create a new account because it does not exist yet".

### 6.2. Nullable Contracts Must Be Documented

A method `String title()` might permit `null` when untitled, or promise non-null. An advice transforming data must know this; nullability annotations (if present) are only part of the contract and must be actively honored by tooling and QA.

### 6.3. `null` Can Be Valid Data in an Abstraction

Do not adopt an extreme rule of "never return null". In legacy APIs, `null` may be a published sentinel. A transparent observer advice must **preserve valid `null` returns**; replacing it with an empty string or default object also alters semantics.

## 7. Generics, Type Erasure, and Element Types

Java generics generally undergo **type erasure** at runtime. The method:

~~~java
List<String> names();
~~~

can have an around advice or reflective interceptor return a `List<Integer>` at the raw `Object` level without element-wise cast checks at the boundary. Only later when the caller reads an element assuming `String` does the failure occur.

~~~java
// Non-standalone illustration.
@SuppressWarnings({"rawtypes", "unchecked"})
List<String> incorrect = (List) List.of(123);
String first = incorrect.get(0); // may throw ClassCastException on read
~~~

This snippet merely illustrates erasure and unchecked conversion—it is **not a recommendation** to use raw types. Having generics in a signature does not guarantee that a runtime proxy returns properly typed contents if an advice intentionally uses unsafe casts.

### 7.1. Generic Containers Have Multiple Layers to Preserve

For `Map<String,List<Order>>`, the contract includes:
- Keys are actually `String`.
- Values contain `List<Order>`.
- Rules on null keys/values if allowed.
- Iteration order if promised by the API.
- Mutability/immutability.
- Serializability.
- Invariants of `Order`.

This cannot be fully proven with a single `instanceof Map`.

### 7.2. Context-Dependent Type Parameters

A generic method like `<T> T decode(byte[], Class<T>)` must maintain the relationship between the `Class<T>` argument and the `T` result. If an advice returns an object of the wrong type from a cache because its key used only the bytes and ignored the requested type, the error may surface later at the caller.

### 7.3. Covariant Return Types

Java allows overriding a method with a **valid subtype return type**. For example, an interface declares `Number read()`, and the implementation returns `Integer`. An advice may observe the result as `Number`, yet if a concrete call requires the `Integer`-returning API, it must not replace it with a `Double` simply because both are `Number`.

When writing interceptors or reflection matchers, pay attention to the observed method signature, bridge methods, and actual return type; engine type matching depends on the join point kind and the declaration it sees.

## 8. Identity, Equality, Mutability, and Ownership

Even when two values share the same type and `equals()`, the caller may still require stronger guarantees.

### 8.1. Identity Can Be Part of the Contract

For instance, `getBuffer()` returns a **shared buffer managed by its owner**. An advice creating a new buffer with identical contents instead of returning the original reference can break code relying on identity or shared mutation.

Conversely, an API may require a **defensive copy** so callers cannot mutate internal state. An advice returning the original reference breaks isolation.

**Question to verify:** was the caller promised the same instance, an independent copy, an immutable view, or merely an equivalent value?

### 8.2. Empty Collections Can Still Differ

`List.of()` and `new ArrayList<>()` are both empty `List`s, yet their mutability differs. If the caller is allowed to add elements, replacing a mutable list with an immutable list can trigger `UnsupportedOperationException` after the method returns.

### 8.3. Do Not Secretly Mutate Target Objects in an "Observer"

If an advice logs a result and simultaneously calls `result.clear()` or mutates a DTO, even though the advice ends with `return result`, the result's meaning has changed. "Returning the right reference" is **not enough** to prove transparency if the advice mutates that object's state.

### 8.4. Resource Ownership

A result such as an `InputStream`, cursor, iterator, or file handle may need to be closed by the caller. An advice must not close it in `finally` right after the target returns while the caller still needs to read it; nor should it retain the result/reference indefinitely in a logger or cache. Lifetime and ownership are part of the return contract.

## 9. Proxies and Reflection: Where Type Errors Actually Happen

With a **JDK dynamic proxy**, an `InvocationHandler` typically receives:
- The proxy object.
- A `Method` representing the invocation.
- An argument array.
- A result of type `Object` that the handler must return.

Many interface methods have primitive return types. The generated proxy checks/casts/unboxes the `Object` result to the declared return type when returning to the caller.

Conceptual model:

~~~text
caller calls proxy.number()
    |
    v
InvocationHandler.invoke()
    |
    v
reflection calls target.number()
    |
    +--> target returns int 7
             |
             v
          Method.invoke returns Integer(7)
             |
             v
          handler returns Integer(7)
             |
             v
          proxy unboxes to int 7
             |
             v
          caller sees 7
~~~

### 9.1. Reflective Invocation Wraps Exceptions

When `Method.invoke(target,args)` causes the target to throw an exception, reflection typically throws `InvocationTargetException`, holding the original exception via `getCause()` or `getTargetException()`. A faithful observational handler usually **unwraps the reflection wrapper** and propagates the original error per the interface/proxy contract.

If the handler throws a checked exception **not declared** in the interface method's `throws` clause, the JDK proxy can wrap it in `UndeclaredThrowableException`. This is part of the **exception contract**; the example below uses unchecked exceptions to avoid cluttering checked throws.

### 9.2. Handler Type Mismatches May Be Detected After the Handler Returns

If a handler returns `"7"` for `int number()`, the handler itself may finish normally, yet the generated proxy hits an incompatible cast. In the Java example, the caller catches `ClassCastException`.

If the handler returns `null`, the generated proxy fails unboxing to the primitive; the caller catches `NullPointerException`.

If the handler returns `null` for `Optional<String>`, the runtime cast may succeed because `null` is a JVM-valid reference, yet **null violates the semantic contract** where the API expects an `Optional` object.

### 9.3. Do Not Equate JDK Proxies with Every AOP Mechanism

A source/bytecode weaver may use a typed advice API, perform compile-time or load-time checks, insert casts, or generate different bridges. If a tool forbids a given return type, the error may surface earlier. The general principle remains **preserving the types and contracts promised to the caller**, while the exact check forms and error types depend on the actual engine.

## 10. Runnable Java 17: Preserving and Violating Contracts at the Proxy Boundary

The following program uses an interface with four return types:

- `int number(String)`: primitive; `0` is a valid success value.
- `Optional<String> find(String)`: always returns a non-null `Optional`; empty represents not found.
- `CompletionStage<String> loadAsync(String)`: returns a handle; the outcome may arrive after the method returns.
- `void emit(String)`: no business result, yet the target has a side effect.

The `transparent` handler invokes the target properly, logs value/type, registers async observation while **returning the original stage**, and unwraps `InvocationTargetException` to preserve synchronous errors. At the end, the program uses three intentionally buggy proxies to demonstrate `null` for a primitive, wrong wrapper type, and `null` for `Optional`.

Create the file **`AdviceReturnContractDemo.java`**:

~~~java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Proxy;
import java.util.Optional;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.CompletionStage;

public class AdviceReturnContractDemo {
    interface Service {
        int number(String key);
        Optional<String> find(String key);
        CompletionStage<String> loadAsync(String key);
        void emit(String event);
    }

    static final class RealService implements Service {
        private CompletableFuture<String> pending;

        @Override
        public int number(String key) {
            System.out.println("TARGET number " + key);
            if ("BAD".equals(key)) {
                throw new IllegalArgumentException("illegal key");
            }
            return "ZERO".equals(key) ? 0 : 7;
        }

        @Override
        public Optional<String> find(String key) {
            System.out.println("TARGET find " + key);
            if ("MISSING".equals(key)) {
                return Optional.empty();
            }
            return Optional.of("DATA:" + key);
        }

        @Override
        public CompletionStage<String> loadAsync(String key) {
            System.out.println("TARGET loadAsync " + key);
            pending = new CompletableFuture<>();
            return pending;
        }

        @Override
        public void emit(String event) {
            System.out.println("TARGET emit " + event);
        }

        CompletableFuture<String> pending() {
            return pending;
        }

        void completeSuccess(String value) {
            CompletableFuture<String> stage = pending;
            pending = null;
            stage.complete(value);
        }

        void completeFailure() {
            CompletableFuture<String> stage = pending;
            pending = null;
            stage.completeExceptionally(
                    new IllegalStateException("remote failed"));
        }
    }

    static Service transparent(Service target) {
        return (Service) Proxy.newProxyInstance(
                Service.class.getClassLoader(),
                new Class<?>[] { Service.class },
                (proxy, method, arguments) -> {
                    System.out.println("ADVICE enter " + method.getName());
                    try {
                        Object value = method.invoke(target, arguments);

                        if (value instanceof CompletionStage<?> stage) {
                            stage.whenComplete((result, failure) -> {
                                if (failure == null) {
                                    System.out.println(
                                            "ADVICE async success " + result);
                                } else {
                                    System.out.println(
                                            "ADVICE async failure "
                                            + failure.getClass().getSimpleName());
                                }
                            });
                        }

                        String type = method.getReturnType() == void.class
                                ? "void"
                                : value == null
                                    ? "null"
                                    : value.getClass().getSimpleName();
                        System.out.println("ADVICE return "
                                + method.getName() + " type=" + type);
                        return value;
                    } catch (InvocationTargetException wrapped) {
                        Throwable cause = wrapped.getCause();
                        System.out.println("ADVICE throw "
                                + method.getName() + " "
                                + cause.getClass().getSimpleName());
                        throw cause;
                    }
                }
        );
    }

    static Service alwaysReturn(Object result) {
        return (Service) Proxy.newProxyInstance(
                Service.class.getClassLoader(),
                new Class<?>[] { Service.class },
                (proxy, method, args) -> result
        );
    }

    public static void main(String[] args) {
        RealService target = new RealService();
        Service service = transparent(target);

        System.out.println("CALLER number=" + service.number("ZERO"));
        System.out.println("CALLER missing=" + service.find("MISSING"));
        System.out.println("CALLER found=" + service.find("YES"));

        service.emit("EVT");

        CompletionStage<String> task = service.loadAsync("JOB");
        System.out.println("CALLER original stage="
                + (task == target.pending()));
        target.completeSuccess("READY");
        System.out.println("CALLER async result="
                + task.toCompletableFuture().join());

        CompletionStage<String> failed = service.loadAsync("ASYNC_BAD");
        target.completeFailure();
        try {
            failed.toCompletableFuture().join();
        } catch (CompletionException error) {
            System.out.println("CALLER async failure cause="
                    + error.getCause().getClass().getSimpleName());
        }

        try {
            service.number("BAD");
        } catch (IllegalArgumentException error) {
            System.out.println("CALLER sync failure=" + error.getMessage());
        }

        try {
            alwaysReturn(null).number("ZERO");
        } catch (NullPointerException error) {
            System.out.println("BAD primitive=null -> NullPointerException");
        }

        try {
            alwaysReturn("not-an-integer").number("ZERO");
        } catch (ClassCastException error) {
            System.out.println("BAD wrong type -> ClassCastException");
        }

        System.out.println("BAD Optional returned null="
                + (alwaysReturn(null).find("MISSING") == null));
    }
}
~~~

Compile and run with **JDK 17 or later**:

~~~bash
javac AdviceReturnContractDemo.java
java AdviceReturnContractDemo
~~~

**Expected stdout:**

~~~text
ADVICE enter number
TARGET number ZERO
ADVICE return number type=Integer
CALLER number=0
ADVICE enter find
TARGET find MISSING
ADVICE return find type=Optional
CALLER missing=Optional.empty
ADVICE enter find
TARGET find YES
ADVICE return find type=Optional
CALLER found=Optional[DATA:YES]
ADVICE enter emit
TARGET emit EVT
ADVICE return emit type=void
ADVICE enter loadAsync
TARGET loadAsync JOB
ADVICE return loadAsync type=CompletableFuture
CALLER original stage=true
ADVICE async success READY
CALLER async result=READY
ADVICE enter loadAsync
TARGET loadAsync ASYNC_BAD
ADVICE return loadAsync type=CompletableFuture
ADVICE async failure IllegalStateException
CALLER async failure cause=IllegalStateException
ADVICE enter number
TARGET number BAD
ADVICE throw number IllegalArgumentException
CALLER sync failure=illegal key
BAD primitive=null -> NullPointerException
BAD wrong type -> ClassCastException
BAD Optional returned null=true
~~~

### 10.1. The `int number("ZERO")` Path

The target returns **`int 0`**. Because `Method.invoke` represents primitives via wrappers at the `Object` level, the handler logs `Integer` and returns that exact object. The proxy unboxes it to `int 0`; the caller prints `CALLER number=0`.

**What was preserved:** 0 was not treated as "no result" or an error. The advice did not coerce it to `null` or replace `0` with another number.

### 10.2. The `Optional.empty()` Path

The target returns an `Optional.empty()` object; the handler observes runtime type `Optional` and returns it intact. The caller receives the exact abstraction representing absence.

For `find("YES")`, the result is `Optional[DATA:YES]`. **Both results are normal returns**, not one success and one failure. Interpreting absence vs. failure belongs to the method contract.

### 10.3. The `void emit("EVT")` Path

The target prints `TARGET emit EVT`, meaning it executed the illustrative side effect. Reflection returns `null` for `void` methods, yet the handler prints `type=void` based on the **declared return type**, avoiding mislabeling it as "target returned null as a business value".

### 10.4. The Successful `CompletionStage` Path

`loadAsync` creates a still-pending `CompletableFuture`. The handler registers `whenComplete` **strictly for observation** and returns the original `value`. The caller checks identity `task == target.pending()` and prints `true`. When `target.completeSuccess("READY")` runs, the callback logs `ADVICE async success READY`, and then the caller `join()`s to read the result.

In this sequential demo, the callback does not use an `Async` suffix and completion is triggered on `main`, producing the stdout order shown above. Do not assume every `whenComplete` callback in a multithreaded application always runs on the caller thread or always orders before logs on other threads.

### 10.5. The Failing `CompletionStage` Path

`loadAsync("ASYNC_BAD")` **returns normally** with a `CompletableFuture`. The exception occurs when `completeExceptionally` is called. The handler callback records the failure, while the caller catches `CompletionException` upon `join()`.

This is **not** a synchronous throw by `loadAsync`. The around advice only catches `InvocationTargetException` from `Method.invoke`; it does not automatically turn a completion failure into an error thrown before return.

### 10.6. The Synchronous Error Path of `number("BAD")`

The target throws `IllegalArgumentException`. Reflection wraps the error in `InvocationTargetException`. The handler extracts `getCause()`, logs `ADVICE throw number IllegalArgumentException`, and rethrows the cause. The caller sees `IllegalArgumentException` with message `illegal key`.

This is **exception contract preservation**, which is also part of the return/outcome contract. If the handler arbitrarily returned `0`, the caller would lose the ability to distinguish this error from a valid `number("ZERO")`.

### 10.7. Three Intentionally Broken Advices

**Broken primitive null:** the handler intentionally returns `null` for `int`; proxy unboxing hits `NullPointerException`.

**Broken primitive wrapper type:** the handler returns `String` for `int`; the generated proxy cast fails with `ClassCastException`.

**Broken `Optional` semantics:** the handler returns `null` for `Optional<String>`. There is no immediate cast error at the boundary because it is a reference type, so the program proves `BAD Optional returned null=true`. This is still a **contract violation** if the API promises to always return a non-null `Optional`.

**Scope note:** the bad proxies in the demo do not call the target, so beyond type errors, they also alter side-effect semantics. They are constructed separately purely to illustrate return contract violations.

### 10.8. Limitations of the Runnable Code

- `RealService.pending` holds only **one pending future at a time** in this sequential demo. Do not use that structure as a concurrent production job registry.
- The callbacks only log and lack an error-handling policy for instrumentation itself.
- The handler does not specifically handle `equals`, `hashCode`, `toString`, or default interface methods; only the four declared methods are exercised.
- There is no bytecode weaving, pointcut DSL, cache/retry implementation, or dynamic class loading verification.
- The code uses `Optional<String>`, `CompletableFuture`, and reflection per standard Java 17 APIs, without assuming any AOP engine shares the same advice ordering or specific behavior.
- The example's purpose is to distinguish **runtime type safety** from **semantic safety**, not to demonstrate GC or thread-safe state.

## 11. Short-Circuiting, Cache Hits, and Return Policies

An around advice may **skip calling `proceed`** on a cache hit:

~~~text
around:
    key = makeKey(arguments)
    if cache.contains(key):
        return cache.get(key)
    value = proceed()
    cache.put(key, value)
    return value
~~~

This is pseudocode. Even if the cache returns an object of the right type, you must check:

1. Does the cache key include sufficient arguments, type information, tenant, and security scope?
2. Is the value stale?
3. If the original target legitimately returns `null`, does the cache distinguish "no entry" from "entry containing null"?
4. If the target returns a mutable object, can the caller mutate the cached instance?
5. If the target has side effects, is skipping the target permitted?
6. If the result is an invocation-scoped stream/future/iterator, is caching the original handle safe?
7. Does the cache distinguish success values from exceptions or failure states?
8. If an authorization advice sits inside the cache and the cache short-circuits, does that create a policy bypass path?

### 11.1. Do Not Cache Errors as Success Values Without Policy

An API distinguishes `Optional.empty()` from a storage error exception; if a caching advice stores empty upon catching an exception, subsequent calls will see "does not exist" even though storage was merely unreachable. If negative caching is desired, define explicitly which states may be cached, along with TTL and invalidation.

### 11.2. Do Not Arbitrarily Cache Resource Handles

An `InputStream` may already have been read/closed by a caller; returning the same stream instance from cache to a subsequent caller normally breaks its lifecycle. Likewise, a failed future does not magically become a fresh task just because a caller invokes the method again; caching a future may intentionally share a computation, but it must be designed behavior.

### 11.3. Identity and Key Equality

If an API promises singleton-like identity for an entity, a cache can intentionally return the same instance. If an API promises an isolated copy for each caller, returning the same mutable instance is wrong even if initial contents are identical.

## 12. Fallbacks and Converting Errors into Values

A fallback advice can replace an exception with a result. That is a **contract change** and must be justified.

Three levels illustrated:

~~~text
(1) Target returns 0
    -> successful outcome value 0

(2) Target throws IllegalArgumentException
    -> synchronous exceptional outcome

(3) Target returns CompletionStage that later fails
    -> normal method return of handle;
       exceptional completion later
~~~

If a fallback collapses (2) or (3) into `0`, the caller loses the distinction unless the API **explicitly defines** a fail-closed/default result and records the error via another channel.

### 12.1. Classify Failures Before Falling Back

A reasonable fallback may apply specifically to:
- Transient errors from a dependency with a published fallback result.
- Stale cache permitted within a bounded window.
- Cases where a value is missing and the API explicitly treats that as valid absence.

It should not randomly catch all `Throwable`s and return a default. Programming bugs, invariant corruption, authentication failures, or commit ambiguities carry distinct semantics.

### 12.2. Preserve `cause` When Rethrowing

If an advice merely logs an exception and rethrows, prefer preserving **type, cause, and stack information** per the contract. If policy requires translating the exception, document the mapping and preserve `cause` when appropriate. Avoid turning an actionable domain error into a meaningless generic unchecked error.

### 12.3. Checked Exceptions Through Proxies

An interface method declaring `throws IOException` does not mean a handler can throw **any checked exception** and have the caller receive that exact type directly. With a JDK dynamic proxy, a checked exception not declared/compatible with the method signature may be wrapped in `UndeclaredThrowableException`. Test in practice if advice transforms checked errors.

## 13. Retries: Eventually Returning the Right Value Can Still Break Side Effects

Suppose a retry advice invokes `proceed()` three times for the same logical operation and finally returns `"OK"`. The `String` type is valid and the final value looks right, yet it may have:
- Sent three notifications.
- Inserted three records.
- Created multiple transactions.
- Executed a remote action that committed before the response timed out.

Therefore, **the return contract includes the relationship between the result and permitted effects**. Only retry when idempotency, attempt boundaries, overall timeout, backoff, retryable error types, and whether background work is truly cancelled have been established.

### 13.1. Advice Call Counts Vary with Ordering

With the chain:

~~~text
Retry(
    MetricsAttempt(
        Target
    )
)
~~~

`MetricsAttempt` may run **per attempt**. With:

~~~text
MetricsLogical(
    Retry(
        Target
    )
)
~~~

`MetricsLogical` may run **once per logical operation**, if the engine allows Retry to invoke the continuation multiple times. Internal errors handled by Retry may never escape to `MetricsLogical`; do not mistake a final success for zero attempt failures.

### 13.2. Retrying Futures Differs from Retrying Synchronous Throws

If a method returns a future before the task fails, a `catch` around `proceed()` will not catch completion failures. To retry logical async work, compose on future completion and intentionally create a **new attempt**, rather than merely calling `join()` again on the same failed future.

## 14. `CompletionStage`: A Handle Type Does Not Tell the Whole Outcome

A method:

~~~java
CompletionStage<Receipt> submitAsync(Order order);
~~~

declares a return type of `CompletionStage<Receipt>`. The contract typically separates two phases:

1. **Invocation outcome:** did the method return a stage or throw immediately?
2. **Task outcome:** did the stage complete normally with a `Receipt`, exceptionally, with cancellation, or by timing out?

An around handler returning **the exact stage object** can still be a transparent observer at the method boundary. To observe task outcome, it needs an appropriate completion hook.

### 14.1. Original Stage and Dependent Stage Are Not Always Equivalent

In Java:

~~~java
// Illustrative code: assumes stage and observe(...) are defined.
CompletionStage<Receipt> original = stage;
original.whenComplete((value, failure) -> observe(value, failure));
return original;
~~~

In this example, the observer registers a callback and **returns the original stage**. `whenComplete` itself **creates a dependent stage**; the illustrative code discards that dependent stage.

If changed to:

~~~java
// Illustrative code: returns a dependent stage.
return stage.whenComplete((value, failure) -> observe(value, failure));
~~~

the caller receives the **dependent stage**, not the original. If `observe` throws an error, the dependent stage's outcome can change under `whenComplete` semantics. This is not merely a type question just because both are `CompletionStage<Receipt>`; **identity and completion semantics can differ**.

### 14.2. `handle` Can Turn Failure into Success

~~~java
// Illustrative code.
return stage.handle((value, failure) -> {
    if (failure != null) {
        return fallbackReceipt;
    }
    return value;
});
~~~

This is an intentional transformation. If the business allows fallback, publish the meaning of `fallbackReceipt`; otherwise, it hides failures. Additionally, generic type inference must ensure the result type and all code paths conform to the `Receipt` contract.

### 14.3. Do Not Block to "Turn Async into Sync" Without Permission

An advice calling `stage.toCompletableFuture().join()` merely to extract the result and return the value can:
- Block threads that must not be blocked.
- Break caller latency and scheduling expectations.
- Turn future failures into synchronous `CompletionException`s.
- Mismatch the declared return type if the method still declares `CompletionStage<T>`.
- Cause deadlocks in event-loop models or exhausted thread pools.

If an API promises an async handle, a purely observational advice should not convert it into a synchronous wait.

### 14.4. Cancellation and Timeouts

Replacing the original future with a dependent stage can alter **cancellation propagation** depending on the abstraction. Cancelling a handle does not automatically guarantee worker I/O has stopped. If callers are permitted to cancel, time out, or compare handle identity, a replacement must be designed for the full contract rather than just the generic type.

## 15. Streams, Iterators, Publishers: Return Types Are Also Usage Protocols

A method `Stream<Row> streamRows()` does not necessarily compute all data before returning. An `Iterator<T>` provides elements only as the caller invokes `next()`. A publisher may be lazy, executing only when subscribed to with demand.

### 15.1. Do Not Consume a Result Just to Log It

An advice wanting to log "all returned rows" that executes a terminal operation on a `Stream` can **consume the stream**, preventing the caller from traversing it. It may also hold resources or alter side effects. Similarly, calling `Iterator.next()` to check if data exists can drop the first element.

### 15.2. Converting a Stream to a List Changes Semantics

If an advice calls `toList()` and creates a new stream:
- Lazy becomes eager.
- Memory consumption changes.
- Timing and exceptions occur at different points.
- Resource close semantics may differ.
- Ordering and parallel behavior may differ.

Only do this if it is a transformation permitted by the API and tested.

### 15.3. Publishers Do Not Have a Single Return Value

A publisher can emit multiple values, `onComplete`/`onError`, or cancellation. An around advice wrapping only the publisher-creation method does not necessarily wrap the entire subscription lifecycle. Preserving the contract requires accounting for subscription counts, backpressure, ordering, terminal signals, and resource cleanup.

## 16. Multi-Aspect Ordering and Result Semantics

Two around advices can interact:

~~~text
Normalize(
    Cache(
        Target
    )
)
~~~

Or:

~~~text
Cache(
    Normalize(
        Target
    )
)
~~~

If `Normalize` transforms the result, `Cache`'s position determines whether it stores the **raw value** or the **normalized value**. If the cache key depends on transformed arguments or principal identity, further constraints apply.

### 16.1. Authorization Before Short-Circuiting

If an outer cache advice returns immediately without entering an inner authorization advice, the permission policy can be skipped. Do not conclude that one ordering guarantees security if callers have a path to bypass the proxy/target; a trusted boundary and tests are required.

### 16.2. Exception Mapping and Logging

If an inner advice turns exception `E` into a fallback value, outer advices receive a **normal return**. An outer after-throwing advice will not automatically see `E`. If the system needs attempt-failure metrics, collect them at a point where the original error is still observable.

### 16.3. Keeping Logical Outcomes Consistent

When multiple advices transform results, establish explicit ordering, units of success/failure, and policies on who may modify:
- Result normalization.
- Caching.
- Retry/fallback.
- Security masking.
- Auditing.
- Metrics/tracing.

A transformation pipeline where every advice thinks it is an "observer" easily produces unpredictable semantics.

## 17. Designing Contracts for Purely Observational Advice

A **transparent observer** can be evaluated against the following invariants:

1. **Return identity:** if the target returns object `R`, the advice returns the exact `R` unless the API permits an equivalent wrapper.
2. **Primitive values:** preserve `0`, `false`, negative values, and all valid sentinels.
3. **Nullability:** preserve `null` if valid; do not inject `null` into an API promising non-null.
4. **Reference contents:** do not mutate results/arguments beyond observational goals.
5. **Exceptional behavior:** do not swallow, map, or mask original errors unless permitted.
6. **Execution count:** invoke continuation exactly once if the observer has no skip/retry responsibility.
7. **Temporal behavior:** do not unintentionally convert lazy futures/streams into synchronous/eager execution.
8. **Ownership:** do not close result resources before the caller finishes using them.
9. **Thread/context:** do not retain request context indefinitely; clean up scopes properly on throw/return.
10. **Instrumentation failures:** explicit policy when logger/metric sinks fail; do not accidentally alter business outcomes.
11. **Security/privacy:** do not log sensitive data merely to record types/values.
12. **Concurrency:** do not store `lastResult` or `startTime` in shared mutable fields causing races.
13. **Performance:** do not deep-copy/serialize entire object graphs just to record a single metric.
14. **Engine contract:** verify which advice kinds are permitted to replace results and which methods/join points they actually intercept.

### 17.1. An Observer Is Not Strictly "Side-Effect-Free"

Logging and metrics are observational side effects. "Transparent" here means **not intentionally altering business outcomes or business side effects under the published contract**. You must still handle risks of blocking log I/O, privacy, instrumentation exceptions, and resource usage.

### 17.2. When Results Must Change, Publish the Transformation Explicitly

A result-transforming advice should have its own contract:
- Conditions under which modification occurs.
- Mapping from original -> transformed.
- Handling of `null`, absence, and exceptions.
- Identity/mutability/ordering.
- Async/cancellation/stream lifecycle.
- Failure path when the transformation itself fails.
- Tests proving callers receive the right semantics.

## 18. Testing: Do Not Assert Only Return Types

### 18.1. Basic Test Matrix

| Category | Target | Expected from Observer | Bug to Catch |
| --- | --- | --- | --- |
| Primitive zero | `int 0` | Caller receives `0`. | Replaced with null or another default. |
| Primitive false | `boolean false` | Caller receives `false`. | Treated false as error and threw. |
| Primitive negative | Domain-valid `int -1` | Caller receives `-1`. | Normalized to 0. |
| Primitive wrong wrapper | `int` but handler returns `String` | Test verifies proxy reports type error. | Believing `"7"` auto-casts to int. |
| Nullable reference | Allowed `null` | Preserves null. | Replaced with empty string against contract. |
| Non-null Optional | `Optional.empty()` | Preserves Optional object, not null. | Returned null causing later failure. |
| Generic collection | `List<String>` | Preserves element types, order, and mutability. | Raw list containing Integer. |
| Identity-sensitive | Returns shared object | Preserves same instance if API promises. | Created copy breaking identity. |
| Defensive-copy API | Returns copy | Still does not expose internal mutable reference. | Advice returned original state. |
| Void | Side effect then normal return | Does not invent result or skip side effect. | Swallowed error or skipped target. |
| Sync exception | Target throws type E | Caller sees E per contract. | Arbitrary swallow/mapping. |
| Async pending | Returns pending stage | Caller receives right handle, does not report task success. | Blocked on join or declared early success. |
| Async exceptional | Stage fails after return | Callback observes error; caller sees failure. | Turned failure into fake success. |
| Async identity | Original stage promised | Preserves original in observer. | Returned dependent stage against contract. |
| Short-circuit cache | Valid cached value exists | Skips target per policy, value right. | Wrong cache key/identity/permissions. |
| Retry | Multiple attempts | Final result and side effects per policy. | Repeated non-idempotent effects. |
| Stream/publisher | Lazy resource | Preserves order/lifecycle/terminal signals. | Advice consumed before caller. |

### 18.2. Testing Both Call Paths with the Same Input

When comparing a proxy/decorator and the raw target, tests should compare:
- Result of `target.method(args)`.
- Result of `proxy.method(args)`.
- Exception/cause if the target throws.
- How many times target side effects occurred.
- If the contract requires identity, check `==`; if it requires value equivalence, check `equals` and semantic constraints.

For cache/retry policies intentionally differing from the raw target, encode **expected transformations** per branch instead of expecting everything to match.

### 18.3. Happy-Path Tests Are Not Enough

An advice may pass with `7` yet fail with `0`, `null`, an empty collection, an exception, or an exceptional future. Test **boundary values** and negative cases.

### 18.4. Property-Based / Metamorphic Tests

If an observer must be transparent, verify across diverse inputs:
- When the target returns normally, the proxy returns the same value/reference per policy.
- When the target throws, the proxy propagates the same exception type/cause.
- The target is invoked exactly once.
- The advice mutates neither arguments nor result.
- Nullable/generic contracts hold.

If targets are nondeterministic (time, randomness, network), use controlled test doubles rather than comparing two real calls that may differ in side effects.

### 18.5. Concurrency and Async Tests

Use uncompleted `CompletableFuture` instances and manually `complete`/`completeExceptionally` to test method-return vs. task-completion precisely. For threads, use synchronization primitives instead of `Thread.sleep` guesses. Ensure completion callbacks do not retain raw requests/args longer than needed and do not mix results between invocation A and B.

## 19. Common Mistakes When Handling Results in Advice

**"Simply returning the same Java type is safe."** False. It can break nullability, sentinels, identity, side effects, and error semantics.

**"A primitive `int` can be replaced with `null` when there is no data."** False for JVM primitive returns through proxies; unboxing `null` throws NPE.

**"Returning `String` `"7"` for an `int` method makes Java auto-convert it."** False in JDK dynamic proxies; throws `ClassCastException`.

**"`Optional.empty()` and `null` are the same."** False. `Optional` is an abstraction with a non-null contract depending on the API; `null` breaks callers.

**"When an `Optional`-returning method hits an exception, just return empty for simplicity."** Not if the exception means the result is unknown due to storage failure.

**"`void` means there is nothing to preserve."** False. Side effects and the exception contract still exist.

**"A `List<String>` always gets every element type-checked at runtime when the proxy returns."** False; type erasure can defer the error until an element is read.

**"Results being `equals()` means swapping the reference is harmless."** False if identity, mutability, or ownership matters.

**"An advice returning the exact result reference cannot change the data."** False if the advice mutated the object before returning it.

**"Calling `join()` on a future inside around advice is always safe."** No; it can block, deadlock, or shift failure timing.

**"The original stage and the stage from `whenComplete` always have the same contract."** Not by default; callback errors and identity may differ.

**"After-returning allows changing the return value by assigning a local variable."** Not every engine has those semantics.

**"Catching all errors and returning `0` preserves types."** It may satisfy the type while turning errors into false success.

**"A cache hit can skip all inner advices harmlessly."** Mechanically it may skip them; for security/semantics, ensure policies are not bypassed.

**"Retry only affects wait time."** False; it can repeat side effects and change invocation counts.

**"A `Stream` is just a lazy `List`, fine to peek at for logging."** No; doing so can consume the stream and break its lifecycle.

**"One passing integration test proves AOP is compatible with all callers."** No; direct-target bypasses, self-invocation, overloads, generic bridges, and classloader/pointcut scopes remain.

## 20. Applied Exercises and Answers

### Exercise 1 — The Value `0`

`countActive()` returns `0` when no items are active. An around advice returns `null` to represent "no data". Is that valid?

**Answer:** No. The method returns primitive `int`; in a JDK proxy this can cause NPE during unboxing. More importantly, `0` is a **valid value** that must be preserved.

### Exercise 2 — Masking Errors with `false`

`boolean isAuthorized()` throws an exception because the permission service is unavailable. An advice catches it and returns `false`. What changed?

**Answer:** Returning `false` may represent an authoritative denial, whereas the exception meant authorization could not be verified. That is an intentional policy mapping, not a transparent observer.

### Exercise 3 — `Optional` and Data Loss

An `Optional<Account>` is queried from a DB; the DB fails, yet the advice returns `Optional.empty()`. What mistake can the caller make?

**Answer:** The caller assumes the account does not exist and proceeds to create a new account or take other wrong action. Absence must be distinguished from inability to query.

### Exercise 4 — Raw List

An advice returns `List<Integer>` through an interface declaring `List<String>` via a raw cast. Why might the caller only fail when reading an element?

**Answer:** Java generics erasure; casting the container does not enforce element-level type checks.

### Exercise 5 — Identity

A method promises to return the exact same token object across calls; an advice clones the object each time. Is the type right, and what happens to the contract?

**Answer:** The type may be right, yet the identity promise is broken. Preserve the same reference when required by the API.

### Exercise 6 — Skipped `void` Method

A cache advice sees a `void` return type and decides not to call `proceed`. What is the risk?

**Answer:** The method's side effects may be skipped completely; a `void` return type does not make side effects optional.

### Exercise 7 — Two Futures

A handler registers `whenComplete` and returns the **dependent stage** instead of the original stage, and the callback occasionally throws. Why might the caller observe a different outcome?

**Answer:** The dependent stage can complete exceptionally due to the callback; despite identical generic return types, stage identity and completion semantics differ.

### Exercise 8 — Synchronous vs. Asynchronous Failure

An async method returns a future normally, and the future fails 1 second later. Does an after-throwing advice on the method invocation automatically observe that failure?

**Answer:** No. The method invocation already returned the handle normally; completion must be observed to see task errors.

### Exercise 9 — "Successful" Retry

A retry advice writes data twice because the first attempt timed out on response after committing. The caller eventually receives OK. Did the type/result preserve the entire contract?

**Answer:** Not necessarily; duplicate side effects may have occurred. Idempotency/transaction guarantees are needed.

### Exercise 10 — Stream Logging

An advice receives `Stream<Order>`, calls `count()` to log, and returns the original stream. The caller then invokes a terminal operation. What is the risk?

**Answer:** The stream has already been consumed and normally cannot undergo a second terminal operation. The advice must observe without consuming the pipeline, or use a properly designed abstraction.

### Exercise 11 — Fallback Checked Exception

An interface method declares `throws IOException`, and a handler throws a different undeclared checked exception. Is the caller guaranteed to see the new type directly?

**Answer:** Not with a JDK dynamic proxy; `UndeclaredThrowableException` may appear. Checked error mapping must conform to the method signature/proxy contract.

### Exercise 12 — Mutation Despite Same Reference

An around advice receives `List<String>`, calls `clear()`, and returns that same list. Is it a transparent observer because it executed `return original`?

**Answer:** No. The result's state was altered; same identity does not mean same semantic value.

## 21. Checklist Before Implementing Result-Handling Advice

1. **Signature:** What is the method's declared return type—primitive, reference, void, generic, future, or stream?
2. **Type validation:** Where does the engine/proxy perform runtime casts or unboxing?
3. **Nullability:** Is `null` allowed, and do `Optional`/`Result` carry specific meanings?
4. **Domain meaning:** How are `0`, `false`, empty, sentinels, and absence defined?
5. **Failure:** Are exceptions distinct from return values, and must causes be preserved?
6. **Identity:** Does the caller expect the same instance, a snapshot, a defensive copy, or only value equivalence?
7. **Mutability:** Does the advice mutate arguments/results or change collection ordering?
8. **Execution count:** Does the advice skip or retry, changing side effects?
9. **Cache:** Are keys complete with security scope/tenant, TTL, and ownership?
10. **Async:** Are method-return handles distinguished from task completion?
11. **Future stage:** Does the caller receive the original or a dependent stage; what about cancellation and callback errors?
12. **Lazy results:** Could streams/publishers/iterators be consumed before the caller uses them?
13. **Resources:** Who owns the handle, and when is it closed/disposed?
14. **Exception mapping:** Are checked types or causes accidentally altered?
15. **Ordering:** Do other advices transform results/failures before or after this advice?
16. **Interception:** Can callers bypass the proxy, or is the join point outside weaving scope?
17. **Privacy:** Are raw results containing sensitive data being logged?
18. **Thread safety:** Are results/context stored in shared aspect fields?
19. **Performance:** Is deep copying, serialization, or blocking I/O occurring purely for observation?
20. **QA:** Are zero/false/null/empty, error, generic, identity, cache hit, async, and stream cases tested?
21. **Production evidence:** Are there integration tests with the actual engine/JDK/classloader and deployed artifact?

## Conclusion

In AOP, **preserving return types** is the minimum bar for callers to keep invoking methods according to their signatures, whereas **preserving return value semantics** is the full requirement of the contract. An advice can be wrong even while returning the exact right generic container, class, or primitive wrapper: it can still mask exceptions, turn `Optional.empty()` into `null`, break identity/mutability, drop side effects, consume a stream, or replace an original future with a dependent stage of differing lifecycle.

For **purely observational advice**, prioritize **returning the original result intact, preserving errors, avoiding data mutation, and keeping the target's execution count unchanged**. For **advices permitted to transform** such as caches, fallbacks, retries, or normalization, publish policies covering types, nullability, errors, identity, side effects, resource ownership, and completion. Verify potential failure points—primitive unboxing, generic erasure, checked exceptions, async completion—with real tests rather than trusting a passing compiler. Good AOP design does not merely let a method "return something"; it upholds **what the caller is entitled to trust** upon receiving that result.
