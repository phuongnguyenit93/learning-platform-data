# Return Type Limits and Compatibility of Around Advice

In Aspect-Oriented Programming (**AOP**), **around advice** can place behavior before and after a **join point**; in supporting mechanisms, it can also decide whether to continue to the target operation (*proceed*), transform the result, or handle exceptions. Nevertheless, **the ability to return a value from advice does not equate to the right to return any arbitrary data type to the caller**.

If a method declares returning `String`, `int`, `void`, a generic type, or an asynchronous handle, the result the advice chain ultimately delivers to the caller must satisfy **the type and semantic contract of that join point**. A wrong-typed value can trigger `ClassCastException`, unboxing errors, failures surfacing late in the caller, or wrong business outcomes even when code compiles.

**Core principle:** Around advice has the ability to *control the outcome* when the tool allows, yet the new outcome must remain compatible with the execution signature, language type rules, and API contract. Distinguish **the value type in advice code**, **the target's declared return type**, **what actually reaches the caller**, and **limits of the AOP mechanism in use**.

> This lesson covers general foundational and advanced AOP, independent of any single framework. Terms like `around`, `proceed`, `return value`, `join point`, and `weaving` describe concepts; advice declaration syntax, binding rules, result-replacement rights, and type-checking timing must be verified against the concrete implementation tool.

## 1. Three layers to distinguish when discussing "return type"

Consider a Java method:

```java
// An illustrative declaration:
String format(String input);
```

There are three distinct layers:

1. **Declared return type of the target method:** `String`, representing the API callers use.
2. **Type declared by around advice or received by the dispatch mechanism:** possibly `Object` in a generic interceptor API, or a specific type or other abstraction.
3. **Actual type and value delivered to the caller:** e.g., a `String` object, `null`, or a wrong-typed object that fails runtime conversion to `String`.

If an interceptor has signature `Object intercept(...)`, the fact that `return 42;` compiles **does not turn `42` into a valid `String`** for `format`. Typically, the runtime/proxy casts the returned result before handing it to the caller. In other weaving mechanisms, errors may be caught earlier or later, yet **the target method's result contract never vanishes**.

### Outcome is one of two cases

For a synchronous operation, picture:

```text
Outcome<T> =
    Return(T value)
    OR
    Throw(Throwable error)
```

This is conceptual notation, **not standalone Java syntax**. Around advice can pass an outcome unchanged or transform it if supported:

```text
Return(original) -> Return(transformed)
Throw(error)     -> Throw(mappedError)
Throw(error)     -> Return(fallback)
Return(value)    -> Throw(policyViolation)
```

Each transformation is a decision with different consequences. For instance, turning a business error into a type-compatible fallback is still not automatically valid in business terms.

## 2. When does around advice have authority to alter the result?

An around advice model typically works conceptually as:

```text
around(joinPoint):
    before()
    result = proceed()          // invoke next advice / target in chain
    after(result)
    return transform(result)
```

An around advice may **skip calling `proceed`**, returning a cached value or fallback; it may proceed multiple times for retries when the engine permits. However, many tools impose constraints:

- Only supporting around on certain join point kinds, such as method call or execution.
- Some engines allow passing new arguments to `proceed`; others only allow continuing with old arguments.
- Advice may be required to declare the same return type as the target, or use a broad type checked at runtime.
- Some environments only provide before/after callbacks without authority to return replacement results.
- Authority to alter outcomes can be restricted by `void` methods, primitives, checked exceptions, or proxy mechanics.

**Do not treat code inside a class named "Aspect" as full-featured around advice.** Inspect the interception mechanism's API and test what the caller actually receives.

### Observing a result does not mean replacing it

After-returning advice is usually suited for **reading** a successful value. Passing it a variable named `result` does not prove `result = replacement` alters what the caller receives. If the caller must see a new reference or different result, an API with outcome-replacement authority—typically around or an equivalent hook—is required.

Conversely, mutating *state* inside a returned mutable object may let callers see changed data while the returned reference remains identical. **Object mutation** and **result replacement** are two separate actions carrying distinct risks.

## 3. Return-type compatibility matrix

| Target declaration | Around can return | Common pitfalls |
| --- | --- | --- |
| `String` | Actual `String` object or `null` if contract permits | Returning `Integer` just because advice API declares `Object` |
| `Object` | Any business-valid reference object; `null` if permitted | Thinking every type is semantically valid |
| `Number` | An object of a `Number` subtype (e.g., `Integer`) | Returning `String` or an unassignable type |
| `int` | Primitive-compatible value, usually `Integer` in Java proxies | Returning `null`, `String`, or an incompatible wrapper |
| `boolean` | `Boolean` suitable for unboxing in Java proxies | Returning string `"true"` instead of boolean |
| `void` | In Java dynamic proxies, handler return values are ignored; `null` is explicit | Thinking you can send a success value to callers through a `void` method |
| `List<String>` | Object obeying `List<String>` contract | Using `List<Integer>` because both pass raw `List` |
| `Optional<T>` | Valid `Optional` whose content matches `T` | Returning `null` or inserting wrong element types |
| `CompletableFuture<T>` | Valid future/stage per declared return type | Returning `T` directly instead of the future object |
| `T` in generic method | Result conforming to inferred/bounded type at caller | Looking only at type erasure and returning wrong concrete type |

This table guides evaluation; **it does not guarantee every AOP engine allows all substitutions in the middle column**. A Java-type-valid value must still obey non-null contracts, business invariants, access permissions, and promised API side effects.

## 4. Reference returns: subtypes, null, and actual types

A method declared returning `CharSequence` may return `String` or `StringBuilder` since both implement `CharSequence`. A method declared returning `String` cannot return `StringBuilder` directly because `StringBuilder` is not a subtype of `String`.

Example:

```java
// Illustrative declarations, not a standalone program.
CharSequence text();
String fixedText();
```

Assuming around allows replacing the return object:

- For `text()`, `return new StringBuilder("ok")` can be type-compatible.
- For `fixedText()`, that same object is incompatible with `String`.
- Returning `null` is assignable at the JVM level for reference returns, yet if the contract forbids `null`, callers may fail when using it.

**Nullability** is part of a broader contract than the basic type system in many Java APIs. Around a method annotated or specified as "non-null," never return `null` to mean "not found" unless the contract explicitly allows it.

### 4.1. Why does `Object` in advice easily mislead?

A Java SE interceptor commonly has an API like:

```java
Object invoke(Object proxy, java.lang.reflect.Method method, Object[] args)
        throws Throwable;
```

That is the return type of **the handler**, not of every intercepted method. For a `String`-returning method, the generated proxy must cast the object returned by the handler to `String`. An `Integer` object triggers `ClassCastException` when the proxy performs that cast, **even though the handler finished without raising an error itself**.

### 4.2. Compile-time vs runtime types

Java enforces compile-time type checks, yet an interceptor API using `Object` defers checking until runtime. Consequently:

- Advice code **compiling** is not proof of valid results.
- `(String) result` only casts; it does not convert an unrelated object into a `String`.
- `String.valueOf(object)` creates a string representation; that is an **intentional transformation**, different from casting. The new string must also fit target semantics.

## 5. Primitive returns: boxing, unboxing, and null errors

In Java, primitive-returning methods cannot return a `null` reference directly. Still, a proxy handler works with `Object`, so it must return an appropriate wrapper for the proxy to **unbox**.

Contract examples:

```java
int count();
boolean isEnabled();
long duration();
```

In the Java dynamic proxy model, the matching compatible values are `Integer`, `Boolean`, and `Long`, respectively. **Do not expect `Integer` to be automatically treated as `Long` by the proxy** merely because both are numbers. Unboxing the exact wrapper is a runtime step executed by generated proxy code, and any other type can cause `ClassCastException`.

If a handler returns `null` for an `int`-returning method, the proxy tries to unbox a null reference and throws `NullPointerException`. If a handler returns `"17"`, there is no automatic string-to-number conversion just because the method declares `int`.

### 5.1. Around modifying a primitive result

An around advice can read a boxed `int` and compute on it:

```java
// Logic pseudocode of an interceptor knowing target returns int.
int original = (Integer) proceed();
int adjusted = original + 1;
return Integer.valueOf(adjusted);
```

This is a **non-standalone** snippet assuming `proceed()` returns `Object` holding an `Integer`. The returned result must be boxed into the matching wrapper so the system unboxes back to `int`.

Other risks remain: integer overflow, out-of-range values, upper/lower bounds, or business constraints broken by arbitrary advice arithmetic.

### 5.2. Primitives differ from wrapper references

`Integer getCount()` is a **reference return**, so type-wise it can return `null`. `int getCount()` is a **primitive return**, unable to return `null` as a normal completion value. If an application uses `null` to signal "no data," changing return type from `Integer` to `int` deeply affects around fallback options.

## 6. `void` return: logic can run, no value for the caller

A `void publish(String message)` method can produce side effects, yet callers receive no result value from the method. Around advice can still log, block, throw exceptions, or control whether the target runs if permitted; however, **it cannot turn a `void` API into a `String`-returning API merely by executing `return "done"` inside an interceptor**.

With **Java dynamic proxies** under the `InvocationHandler` contract, the object returned by the handler for a `void` method is **ignored**. Thus the clear convention is `return null` upon finishing interception.

In a **statically declared advice system**, returning an object for a `void` join point may be forbidden or require specific syntax. Never take "proxy ignores returned object" as a universal rule across all AOP languages.

### 6.1. `void` can still fail

`void` has no useful return value, yet the method can still **throw**. Around can observe or alter error flow if supported. Logging "done" after proceed does not prove publishing succeeded if the target threw an exception or merely queued work asynchronously.

### 6.2. Distinguishing no result from "success"

A `void` method might only enqueue a message, update temporary state, or trigger background work. Returning does not automatically mean the downstream task succeeded; advice must understand the contract and external status channels.

## 7. Runnable Java 17+ example: valid types, invalid types, and caller visibility

This example uses **`java.lang.reflect.Proxy`** in Java SE. One proxy demonstrates around advice validly transforming `String` and `int` results while honoring `void` semantics. A second proxy intentionally returns incompatible values to observe failures at the caller boundary.

This is a **runtime interception** example, not a full pointcut DSL, and does not claim all AOP tools share identical result-replacement capabilities. Only calls passing through the proxy are affected.

Save everything into **`AroundReturnCompatibilityDemo.java`** (UTF-8):

```java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;

public class AroundReturnCompatibilityDemo {
    public interface Operations {
        String label(String name);
        int doubleValue(int value);
        void notifyEvent(String event);
    }

    public static final class Target implements Operations {
        @Override
        public String label(String name) {
            System.out.println("target label " + name);
            return "hello " + name;
        }

        @Override
        public int doubleValue(int value) {
            System.out.println("target double " + value);
            return value * 2;
        }

        @Override
        public void notifyEvent(String event) {
            System.out.println("target notify " + event);
        }
    }

    static Object proceed(Method method, Object target, Object[] args)
            throws Throwable {
        try {
            return method.invoke(target, args);
        } catch (InvocationTargetException wrapped) {
            throw wrapped.getCause();
        }
    }

    static Operations compatibleAround(Operations target) {
        return (Operations) Proxy.newProxyInstance(
                Operations.class.getClassLoader(),
                new Class<?>[] { Operations.class },
                (proxy, method, args) -> {
                    String name = method.getName();
                    System.out.println("around enter " + name);

                    try {
                        Object original = proceed(method, target, args);

                        if (method.getReturnType() == void.class) {
                            System.out.println("around leave void");
                            return null;
                        }

                        if (name.equals("label")) {
                            String mapped = "[" + (String) original + "]";
                            System.out.println("around leave label");
                            return mapped;
                        }

                        if (name.equals("doubleValue")) {
                            Integer mapped = ((Integer) original) + 1;
                            System.out.println("around leave doubleValue");
                            return mapped;
                        }

                        return original;
                    } finally {
                        System.out.println("around finally " + name);
                    }
                });
    }

    // Proxy intentionally returns values violating the return contract.
    // Does not call target: solely to observe type-checking mechanics.
    static Operations incompatibleAround() {
        return (Operations) Proxy.newProxyInstance(
                Operations.class.getClassLoader(),
                new Class<?>[] { Operations.class },
                (proxy, method, args) -> {
                    return switch (method.getName()) {
                        case "label" -> Integer.valueOf(42);
                        case "doubleValue" ->
                                ((Integer) args[0]) == 0
                                        ? null : "wrong type";
                        case "notifyEvent" -> {
                            System.out.println("bad around void");
                            yield "ignored";
                        }
                        default -> throw new AssertionError("unexpected");
                    };
                });
    }

    public static void main(String[] args) {
        Operations service = compatibleAround(new Target());

        System.out.println("caller " + service.label("Ana"));
        System.out.println("caller " + service.doubleValue(4));
        service.notifyEvent("ready");

        Operations bad = incompatibleAround();

        try {
            bad.label("Q");
        } catch (ClassCastException error) {
            System.out.println("bad label: ClassCastException");
        }

        try {
            bad.doubleValue(1);
        } catch (ClassCastException error) {
            System.out.println("bad int type: ClassCastException");
        }

        try {
            bad.doubleValue(0);
        } catch (NullPointerException error) {
            System.out.println("bad int null: NullPointerException");
        }

        bad.notifyEvent("Q");
        System.out.println("caller after bad void");
    }
}
```

Compile and run with JDK 17 or higher:

```bash
javac -encoding UTF-8 AroundReturnCompatibilityDemo.java
java AroundReturnCompatibilityDemo
```

**Exact expected standard output:**

```text
around enter label
target label Ana
around leave label
around finally label
caller [hello Ana]
around enter doubleValue
target double 4
around leave doubleValue
around finally doubleValue
caller 9
around enter notifyEvent
target notify ready
around leave void
around finally notifyEvent
bad label: ClassCastException
bad int type: ClassCastException
bad int null: NullPointerException
bad around void
caller after bad void
```

### 7.1. Why is `label` valid?

Target returns `"hello Ana"` of type `String`. Around wraps it into `"[hello Ana]"`, still a `String`, so the proxy can deliver it to the caller. Whether this transformation is valid in business terms depends on the API contract, yet it is **type-valid** in the example.

### 7.2. Why is `doubleValue` valid?

Target returns primitive `int` value `8`. Reflection via `Method.invoke` hands the result to the interceptor as an `Integer` object. Around transforms it to `Integer.valueOf(9)` via addition and auto-boxing. The proxy unboxes `Integer` back to `int` for the caller. This is a **matching wrapper type** transformation, not an automatic conversion of any `Number` into the requested primitive.

### 7.3. Why is `void` valid?

Target `notifyEvent` prints the event and finishes; `Method.invoke` returns `null` for `void` methods. Around prints its log line and returns `null`. No value goes to the caller. What matters is that control returns normally unless an exception is thrown.

### 7.4. Why did the bad proxy hit `ClassCastException`?

For `label`, the handler deliberately returns `Integer(42)` while the method declares `String`. The proxy must cast the result to `String`, raising `ClassCastException` at runtime. For `doubleValue(1)`, the handler returns `"wrong type"` when the return contract is primitive `int`; the proxy expects `Integer` to unbox and hits a type-compatibility failure.

### 7.5. Why does `null` fail on primitives?

For `doubleValue(0)`, the handler returns `null` for `int`. The proxy tries to unbox an `Integer`, yet the reference is null, causing `NullPointerException`. This is a **return-type** issue, not because Java forbids storing null inside a handler's `Object` variable.

### 7.6. Why is the return from bad `void` ignored?

`incompatibleAround` returns `"ignored"` when the method is declared `void`. With **Java dynamic proxies**, a handler's returned object for a `void` method is discarded; the caller merely sees completion. That **does not mean the target ran**: in the bad proxy, the target was never invoked. The intentional example highlights return-contract boundaries, not proper application code.

### 7.7. Why must the example include both caller and target?

Reading handler code alone is insufficient. You must verify **whether the target ran**, **what value the target produced**, **what around returned**, **what the caller received**, or **which exception the caller hit**. A matcher/handler can run cleanly yet pass a wrong-typed result toward the caller; failure surfaces only at the return boundary.

## 8. Around may skip proceeding: when must a substitute result be produced?

If around does not call `proceed`, it may return a cached value, fallback, or synthesized result **if contract and mechanism permit**. Yet it must uphold:

- **Type:** exact or assignable subtype matching declaration.
- **Nullability:** never violate non-null/primitive rules.
- **Business contract:** caller must not receive a false success when mandatory business work did not run.
- **Side effects:** does skipping target omit required persistence, audits, transactions, or event publishing?
- **Ordering:** advice sitting inside around may **not execute** when skipped.
- **Exceptions:** callers may still expect certain error types; fallbacks must be clearly specified.

For example, `int availableSeats()` might use a validated cache to return an appropriate `Integer` in a proxy. Yet `void chargeMoney()` cannot "report payment collected" merely by around skipping the target and returning a string; the caller does not even have a return channel to receive that string.

### "Right type" does not mean "right data"

Returning `0` for every error in `availableSeats()` can mislead the system into thinking zero seats remain rather than realizing the data service failed. Returning `true` on an authorization check without actually checking opens a security hole. **Business-meaningful fallbacks** must be designed as part of the API contract, never added casually in an aspect.

## 9. Around proceeding multiple times: one signature, multiple results

Some AOP mechanisms allow around to call `proceed` multiple times for retries. Each pass can yield a different return value or exception. Around must decide the final outcome for the caller.

```text
Caller invokes send() once
  around:
    proceed #1 -> timeout
    proceed #2 -> Return("ok")
    return "ok"
```

This notation is conceptual. Type compatibility of `"ok"` is just one aspect; if pass #1 **already sent successfully yet the response was lost**, retrying may send duplicates. Operations with side effects such as payments, messaging, or data writes need idempotency keys or deduplication mechanisms.

Even for `void` methods, retries can duplicate side effects although the caller receives no return value. For primitive returns, retry outcomes can still fail at unboxing. Never retry solely because the around API lets you re-call proceed.

## 10. Checked exceptions, unchecked exceptions, and return contracts

A method may declare:

```java
// Example declaration.
String load(String key) throws java.io.IOException;
```

Execution can **return `String`** or **throw `IOException`** or other errors per Java rules. Around advice wrapping the call may need to forward exceptions.

Key points:

- Having a `String` return type **does not prevent** a method from throwing exceptions.
- `return fallbackString` in around can shift outcome from throw to return if the API allows.
- If advice itself throws a checked exception **outside the interface method's contract**, some proxy mechanisms wrap it in an unexpected unchecked exception type rather than passing it straight to the caller.
- Reflection `Method.invoke` wraps target errors in `InvocationTargetException`; interceptors must unwrap if preserving the original throwable.
- If advice has `finally` and cleanup throws a new error, cleanup can mask prior returns/throws depending on handling.

**Turning an exception into a type-compatible return is not automatically business-valid.** Recovery requires classifying recoverable errors and preserving observability/tracing details.

## 11. Generic returns: type erasure does not erase the caller's contract

Java generics use *type erasure*. At runtime, `List<String>` is typically seen as raw `List`, while element type `String` is enforced via compiler-inserted casts at usage sites.

Suppose an API declares:

```java
// Illustrative, not a standalone program.
java.util.List<String> names();
```

An around returning `List<Integer>` can **pass a raw `List` check**. Yet the caller still expects `String` elements:

```java
// Illustrative code:
String first = names().get(0);
```

If the first element is actually `Integer`, a cast failure can occur **in the caller when reading the element**, not necessarily when the proxy returns the list. This is **heap pollution / generic contract violation**, not valid behavior.

### 11.1. Generic methods and type variable `T`

With:

```java
// Illustrative generic signature:
<T> T identity(T input);
```

After erasure, the method may have an `Object`-based descriptor (with suitable upper bound). Around returning an arbitrary object may cross the raw `Object` boundary, yet a caller using the result at a concrete `T` hits `ClassCastException`.

Conceptually, the caller expects `String` when passing `String`. Around returning `Integer` breaks the contract even though runtime handler metadata only sees a broad return type. Therefore, **preserve the type relationship between input and output**, not just raw return types.

### 11.2. Generic bounds and wildcards

`List<? extends Number>`, `List<Number>`, and `List<Integer>` have distinct compile-time assignability rules. An interceptor seeing only raw `List` may fail to enforce those constraints. Test caller usages and method contracts rather than treating erasure as permission to return mismatched element types.

### 11.3. Bridge methods and synthetic methods

When generic/covariant overrides compile, the compiler may emit **bridge methods** to preserve overriding after erasure. A bytecode-level AOP mechanism may encounter bridge methods alongside developer-written methods. Applying advice carelessly can cause duplicate interception or unexpected mismatches.

`Method.isBridge()` and `Method.isSynthetic()` are useful reflection tools for analysis. **Do not assume** all AOP engines merge or exclude bridge methods under identical rules.

## 12. Covariant returns and interfaces/implementations

Java lets an overriding method return a **subtype** of the parent class/interface return type when language rules allow. For example:

```java
// Illustrative declarations, placeable in appropriate classes.
class Animal { }
class Dog extends Animal { }

class AnimalFactory {
    Animal create() { return new Animal(); }
}

class DogFactory extends AnimalFactory {
    @Override
    Dog create() { return new Dog(); }
}
```

`DogFactory.create()` declares `Dog`, narrower than the parent's `Animal`. An interceptor viewing the method from the parent perspective may observe different metadata than direct interception on the implementation. If advice swaps the result for an `Animal` that is not a `Dog`, it might satisfy the **parent** contract yet break the **`Dog`-returning override** contract.

That is why designing around polymorphic methods requires knowing:

- Is the join point **call** or **execution**?
- Does return metadata reflect the interface/base method or the implementation method?
- Which method signature does the proxy use when generating forwarding methods?
- Did the compiler generate any bridge methods?
- Which compile-time type does the caller see, and does the implementation impose a narrower bound?

**Never pick a fallback matching only the broadest supertype** when an actual call path requires a narrower type.

## 13. `Optional<T>` and result wrapper types

An API may use:

```java
// Illustrative signature:
java.util.Optional<String> find(String key);
```

An around returning `null` passes raw Java reference checks yet breaks design contracts because callers expect **an `Optional` object**, never null. If "not found" is valid, return `Optional.empty()`; if found, return `Optional.of(...)` or equivalent.

Even when returning a raw `Optional` object, the inner value must match `String`. Stuffing an `Optional<Integer>` into an `Optional<String>` contract via unchecked casts is a latent violation that fails when callers unpack elements.

Similarly, wrappers like `Result<T>`, `Either<L,R>`, or custom response objects carry their own **success/failure semantics**. Around must preserve the wrapper's contract, not merely get past runtime casts.

## 14. Asynchronous code: method return vs task completion

A method may declare:

```java
// Illustrative signature:
java.util.concurrent.CompletableFuture<String> fetchAsync(String key);
```

Here **the immediate return value** is `CompletableFuture<String>`, **not `String`**. Returning `"data"` directly from around instead of a future is a type error. If the engine supports it, around can:

- Return the target's future unchanged.
- Return a substitute already-completed future per contract.
- Return a future built via a mapping stage, e.g., transforming the `String` once the task completes.
- Create a failed/cancelled future under a clear policy while preserving API semantics.

### 14.1. Transforming the future object vs transforming the inner value

```java
// Illustrative Java-style logic, not a standalone program.
java.util.concurrent.CompletableFuture<String> original = fetchAsync("K");
java.util.concurrent.CompletableFuture<String> mapped =
        original.thenApply(value -> value.toUpperCase(java.util.Locale.ROOT));
```

Here `mapped` stays a `CompletableFuture<String>` matching the declared return, while the string transformation executes upon successful stage completion. That **differs** from transforming a value at the instant `fetchAsync` returns.

To track failed outcomes as well, handle `CompletionException`, wrapped exceptions, cancellation, and callback semantics. An after-returning advice on `fetchAsync` only knows the method **returned a future**, not automatically whether the future work succeeded or failed.

### 14.2. Thread/context propagation

Future completion callbacks may run on another thread. If advice relies on thread-bound context (such as a trace ID), proper context propagation across callback boundaries is needed. **A valid return type** does not prove context is intact or sensitive data is handled safely.

## 15. Multiple-advice chain: which boundary determines result type?

When multiple around advice match, they usually nest by precedence:

```text
OuterAround
    |
    InnerAround
        |
        Target
        |
    InnerAround returns valueA
    |
OuterAround returns valueB
    |
Caller sees valueB
```

An inner advice may return a **type-valid** result; an outer advice may turn it into a wrong-typed object before it reaches the caller. Conversely, inner may throw and outer catch to return a fallback.

Mandatory design questions:

1. Which aspect is **outermost**?
2. Which advice sees **original arguments** and which sees transformed arguments?
3. Which advice sees **the target result** and which sees wrapped results?
4. If inner fails and outer recovers, does an **outer** after-returning advice view the outcome as success?
5. Does the final data type at the **caller boundary** satisfy the method contract?

Do not QA each advice only in isolation. Integration-test **composition** because final compatibility depends on the full chain.

### "Multiple proceeds" and types

If inner around returns `Integer` for an `int` method, outer around it can receive that object and transform it. Yet if inner returns an invalid `String`, depending on architecture, the error may surface when coerced to the method type or at an outer proxy/handler layer. **Where the error is caught depends on how the engine composes advice**, not always at the buggy `return` line.

## 16. Type compatibility does not replace semantic compatibility

An around returning the right Java type can still break contracts. Examples:

| Target API | Java-type-valid replacement | Why it can still be wrong |
| --- | --- | --- |
| `boolean isAuthorized()` | `true` | Bypasses real permission checks |
| `int inventoryCount()` | `0` | Confuses service failure with "out of stock" |
| `String paymentStatus()` | `"PAID"` | Reports paid when transaction did not finish |
| `Optional<User> findUser()` | `Optional.empty()` | Masks backend error as "not found" |
| `List<Item> fetchItems()` | Empty list | Masks timeout error as valid data |
| `CompletableFuture<Result> runAsync()` | Default completed future | Real task never ran or side effects missing |

That is why **fallbacks, caches, retries, and exception mappings** need explicit business policies, bounded scope, and regression tests. Never use around to "prettify results" without consulting the API contract owner.

### Non-null and invariants

Some APIs hold invariants not fully captured by Java types: non-empty strings, sorted collections, formatted IDs, consistent transaction states. Around must not break invariants merely because the JVM accepts the object type.

## 17. Limits of weaving/interception techniques

An advice does not possess identical capabilities across every tool. Distinguish:

| Mechanism | Typical strengths | Limits to verify |
| --- | --- | --- |
| **Interface-based runtime proxy** | Handler receives `Method` and args; easy to intercept calls through proxy | Direct target calls or internal self-calls may bypass; return contract still checked by proxy |
| **Subclass-style proxy** | Can wrap overridable/interceptable methods | `final`, `private`, `static`, and non-proxied call paths may limit coverage |
| **Compile-time weaving** | Inserts advice into code during compilation | Affects only built/woven artifacts; return replacement rights depend on AOP language |
| **Post-compile weaving** | Transforms already-compiled bytecode | Bytecode compatibility and ensuring woven artifacts are used |
| **Load-time weaving** | Transforms classes during class loading | Classloaders, agents, load order, and woven class sets affect coverage |
| **Pipeline/hook interceptors** | Clear API at a pre-designed boundary | May only support reading or altering specific data components |

In Java, `private` or `static` methods still have return types, yet **interface-based proxies** do not automatically intercept such calls like interface instance methods. Constructors have special return semantics; never infer from `return Object` in an interceptor that you can arbitrarily swap objects constructed by constructors.

### Bypassing proxy paths

`Target` can be called directly; a method can call `this.helper()` inside `target`. With only an outer proxy interceptor, those paths may not run advice even if signature matchers match. **Return transformation affects only calls that genuinely pass through where advice is applied.**

Bytecode weaving may support internal join points depending on the engine; never declare that "self-invocation can never be advised" in general AOP.

## 18. Method call vs method execution: returns on both sides

In AOP models supporting both **method call join points** and **method execution join points**, around advice can sit at two different boundaries.

- **Call-side:** sits at the call expression where the caller requests method execution.
- **Execution-side:** sits at the boundary where the target method body actually runs.

Both can observe results/exceptions when supported, yet context and weaving scope differ. A call site through an interface may involve compile-time type `Base`, whereas actual execution may belong to an override returning a narrower type.

If an operation fails while evaluating caller arguments before the target starts, execution advice on the target has not run yet. Call-side advice may follow different observation rules depending on implementation timing. **You cannot assume every advice kind sees the exact same return/throw outcome on every call path.**

## 19. Reflection, bytecode, and error-detection timing

A reflection-based proxy can receive results as `Object`, yet when the generated method returns to the caller, bytecode must convert to the declared return type. With generic methods, bridge methods or caller-side casts can cause errors **after the interceptor already returned cleanly**.

Useful inspection points when debugging:

- **`Method.getReturnType()`:** erased return type as `Class<?>`.
- **`Method.getGenericReturnType()`:** `Type` metadata potentially holding generic info (not runtime element types).
- **`Method.getDeclaringClass()`:** class/interface actually declaring the `Method`.
- **`Method.isBridge()`/`isSynthetic()`:** identifies compiler-generated methods.
- **`InvocationTargetException.getCause()`:** extracts target errors wrapped by reflection.
- **Stack trace/caller tests:** pinpoints where cast/unbox errors actually occur.

**Do not fix bugs by catching `ClassCastException` and returning an arbitrary object.** Trace who altered the return, which method contract was violated, and whether generic/covariant chains impose narrower type requirements.

## 20. Designing type-compatible around advice

A practical workflow:

1. **Identify join point:** which method, call or execution, available metadata.
2. **Identify declared return:** reference, primitive, `void`, generic wrapper, or asynchronous result?
3. **Identify desired behavior:** observe, map result, fallback, cache, retry, or block?
4. **Pick only necessary authority:** if observing only, use advice/handlers that do not alter outcomes.
5. **If replacing result:** verify assignability, nullability, primitive wrappers, and generic/semantic contracts.
6. **If target throws:** decide whether to preserve, map, or recover; never hide already-committed side effects.
7. **If skipping proceed:** ensure callers still get a valid outcome even though the target did not run.
8. **If multiple aspects:** specify precedence and test the combined chain.
9. **If async:** distinguish the returned future object from the completion value.
10. **If multiple call paths:** inspect proxy/weaving coverage, self-invocation, reflection, and out-of-boundary work.
11. **Test at real callers:** verify types/results/exceptions at usage sites, not just handler return values.
12. **Measure and monitor:** avoid expensive transformations, sensitive logs, or unpredictable results.

### What can runtime type checks accomplish?

A general interceptor can run defensive checks before returning an object:

```java
// Illustrative Java snippet, not a standalone program.
static boolean compatibleReference(Class<?> returnType, Object result) {
    return !returnType.isPrimitive()
            && (result == null || returnType.isInstance(result));
}
```

This checks only **reference returns at the raw `Class` level**. It does not handle primitives/`void`, check generic element contents, or enforce business contracts. Thus it is only a small piece of validation, **not proof that every outcome is safe**.

## 21. Comprehensive testing for return compatibility

| Case | Expectation to verify |
| --- | --- |
| `String` -> another `String` | Caller receives exact mapped string |
| `String` -> `Integer` | Return boundary reports type error |
| `String` -> `null` | Does it violate non-null contract? |
| `int` -> `Integer` | Proxy unboxes cleanly |
| `int` -> `String` | Runtime rejects wrong wrapper |
| `int` -> `null` | Unboxing fails on null |
| `boolean` -> `Boolean` | Returns primitive accurately |
| `void` -> handler returns object | Verify how engine handles handler return |
| `List<String>` -> `List<Integer>` | Test caller reading elements too |
| `Optional<T>` -> `null` | Does it violate wrapper contract? |
| `CompletableFuture<T>` -> `T` | Does it return wrong object kind? |
| `CompletableFuture<T>` -> mapped future | Completion, error, and cancellation behave properly? |
| Covariant override | Does replacement fit the narrowest type callers need? |
| Around skips proceed | Are mandatory side effects omitted? |
| Around retries | Does target run multiple times or duplicate data? |
| Target throws | Preserves original `Throwable` or recovers per contract? |
| Two nested around | What final type does the caller receive? |
| Direct target call | Bypassed transformation when skipping proxy? |
| Async/concurrency | Context lost or mutable results mixed across tasks? |

### Three verification levels

- **Advice unit test:** do a given initial value and outcome transform as intended?
- **Weaving/interception integration test:** do calls traverse the right boundary, cast/unbox, precedence, and final return cleanly?
- **Caller contract test:** does the caller consume results under the real declared type, read generic elements, receive proper exceptions, and see consistent business state?

In particular, unit tests calling `Object transform(Object)` directly can **fail to catch** `ClassCastException` occurring only in proxy-generated methods or caller generic casts.

## 22. Common misconceptions

1. **"Advice declares `Object` return so it can return anything."** The target/caller return contract still holds.
2. **"You can turn `String` into `Integer` by casting."** Casting checks types; it does not convert data contents.
3. **"Returning `null` for a primitive equals 0."** No; unboxing `null` crashes.
4. **"`Long` can substitute for `Integer` on an `int` method."** Required wrappers may be incompatible.
5. **"`void` methods can send a value to callers from a handler."** `void` callers have no return channel; some handlers ignore returned objects.
6. **"After-returning can always edit caller-received values."** Many APIs allow observation only.
7. **"Right Java type means right business logic."** Returned fallbacks must still satisfy invariants and side effects.
8. **"Generic `List<String>` is fully checked at the proxy."** Type erasure can delay failures until the caller reads elements.
9. **"When `Optional` has no data, return `null`."** Contracts normally demand `Optional.empty()`.
10. **"A `Future` is the final `String` result."** Future object and completion value are two distinct types/timings.
11. **"Overrides return subtypes, so a parent-typed fallback always works."** Covariant returns may demand narrower types.
12. **"One type-valid around guarantees the entire chain is type-valid."** Outermost advice can still turn outcomes into wrong types.
13. **"A valid return proves the target ran."** Around might skip proceed; return does not prove side effects.
14. **"Proxy matches method, so all calls to that method go through advice."** Direct calls/self-invocation can bypass.
15. **"Runtime fails right on the wrong `return` line."** Failures can occur during proxy cast/unbox or caller generic cast.
16. **"Retry is valid just because the last attempt returned the right type."** Earlier attempts may already have produced duplicate side effects.

## 23. Hands-on exercises

1. Run `AroundReturnCompatibilityDemo.java`, comparing the order of `around enter`, `target`, `around leave`, `around finally`, and `caller` lines.
2. Modify `label`'s around to return `StringBuilder` instead of `String`. Run and explain the type error at the proxy.
3. Modify `doubleValue`'s around to return `Long.valueOf(9)`. Why is a valid `Number` object not enough for `int`?
4. Change `doubleValue`'s handler to return `Integer.valueOf(-1)`. Is it Java-type-compatible, and does it fit the "double" contract?
5. Have `label` return `null`. Compare Java type checks with a caller's "label must be non-null" assumption.
6. Add method `boolean enabled()` and let the interceptor return `Boolean.TRUE`, `"true"`, and `null`. Predict the results.
7. Change `notifyEvent` so the handler deliberately returns `Integer(1)`. Explain why Java dynamic proxies ignore this value even though the target might not have run.
8. Define `List<String> words()`. Try returning a list containing `Integer` via an unchecked cast in a test example; identify when the error occurs in the caller.
9. Define `Optional<String> find()`. Compare `Optional.empty()` with `null` as two fallbacks.
10. Have `fetchAsync` return `CompletableFuture<String>`; create a mapped stage with `thenApply`, then test both success and exceptional completion.
11. Create a covariant return hierarchy `Animal`/`Dog`; inspect `Method.getReturnType()` on interface/base calls versus implementation calls.
12. Nest two around advice: inner maps `String` to `String`, outer tries mapping to `Integer`. Where in the caller does the error occur?
13. Try skipping `proceed` on an operation with side effects. Write a test proving the target never ran.
14. Write a decision table covering `void`, primitives, nullable references, generics, and futures, describing valid outcomes and invalid cases.
15. Write a contract test using a **real caller**, covering normal return, failure, `null`, generic cast, and direct target call bypassing proxy.

**Self-check:** Why doesn't a handler returning `Object` erase the target method's return type? How do primitives differ from wrappers when advice returns `null`? How does generic erasure postpone type errors? Can the outermost around alter the outcome an inner advice just returned? Does a type-valid return prove business work completed?

## Conclusion

**Around advice may be allowed to transform results, yet never beyond the join point's type and semantic contract.** You must preserve assignability for references, wrappers/unboxing for primitives, `void` semantics, generic contracts, covariant returns, wrapper types, and asynchronous completion. Also account for `null`, exceptions, whether `proceed` is invoked, target execution count, and multi-advice precedence. True testing tests **the exact value or error callers observe** through the active AOP mechanism, not merely whether an advice function compiles.
