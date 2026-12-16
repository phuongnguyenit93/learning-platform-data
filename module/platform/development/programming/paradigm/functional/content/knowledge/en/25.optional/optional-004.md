# orElse, orElseGet, and Differences in Evaluation Timing

Suppose a Java application keeps a user's display name in memory. If the name is absent, the application must fetch a default name from configuration. The following two expressions look very similar:

~~~java
String name = cachedName.orElse(loadDefaultName());

String name = cachedName.orElseGet(
    () -> loadDefaultName()
);
~~~

Both return the **available value** when `cachedName` holds an element, and both return the **fallback value** when `cachedName` is empty. Yet they differ in one crucial respect: **`orElse` directly takes a value, so Java evaluates the argument expression before calling the method; `orElseGet` takes a `Supplier`, so it invokes `supplier.get()` only when the `Optional` is empty.**

If `loadDefaultName()` merely returns a constant, the outcomes usually match. If that method reads configuration, queries data, writes logs, reads the clock, allocates expensive objects, or throws exceptions, **evaluation timing** can significantly alter behavior, cost, and testability.

This lesson belongs to the **Optional** chapter of the **FUNCTIONAL_PROGRAMMING** module. The topic connects directly to **lazy evaluation**, **higher-order functions**, **pure functions**, **missing-value handling**, and **side-effect boundaries** in Java software design. This lesson does not stop at the rule "`orElseGet` is faster": we distinguish **argument evaluation time**, **Supplier invocation time**, **external state read time**, error handling, and trade-offs when crafting clear APIs.

The examples use Java 17; `orElse` and `orElseGet` have existed since Java 8. `Optional.or` and `ifPresentOrElse` appeared in Java 9; zero-argument `orElseThrow()` was added in Java 10. Each code block illustrates one point; when combining blocks into one file, place classes and imports in valid scopes.

## 1. Learning Objectives

After this lesson, you will be able to:

- Describe `Optional<T>` as a representation of **presence or absence of a single value** without using `null` as an implicit signal everywhere.
- Distinguish accurately between **argument evaluation** in `orElse` and **conditional Supplier invocation** in `orElseGet`.
- Predict **return values, fallback call counts, logs, and exceptions** across both present and empty branches.
- Distinguish **creating a Supplier** from **executing `get()`**, including method references bound to a receiver.
- Choose `orElse` for simple fallback values and `orElseGet` for fallback computations that should be deferred.
- Explain why `Optional` does not automatically guarantee purity, immutability of inner data, or concurrency safety.
- Connect with `or`, `orElseThrow`, `map`, `flatMap`, `filter`, and the `OptionalInt`/`OptionalLong`/`OptionalDouble` variants.
- Design tests for **value equivalence** and **observable behavior** without conflating the two.

## 2. Optional Represents a Potentially Absent Value

In Java, `Optional<T>` is a **container holding at most one non-`null` value**. It has two logical cases:

\[
\operatorname{Optional<T>}
\simeq
\operatorname{Present}(T)
\;\mid\;
\operatorname{Empty}
\]

~~~java
import java.util.Optional;

class OptionalBasics {
    static void demo() {
        Optional<String> present = Optional.of("An");
        Optional<String> missing = Optional.empty();
        Optional<String> fromNullable = Optional.ofNullable(null);

        System.out.println(present.isPresent());      // true
        System.out.println(missing.isEmpty());         // true
        System.out.println(fromNullable.isEmpty());    // true
    }
}
~~~

`Optional.of(value)` requires `value` to be non-`null`; passing `null` throws `NullPointerException`. `Optional.ofNullable(value)` returns empty when `value == null`. `Optional.empty()` represents explicit absence.

This mindset simplifies code like:

~~~java
String nickname = lookupNickname(userId);

if (nickname != null) {
    return nickname;
}
return "Anonymous";
~~~

into a typed contract:

~~~java
Optional<String> nickname = lookupNickname(userId);
return nickname.orElse("Anonymous");
~~~

Here `lookupNickname` is an illustrative function returning `Optional<String>`; the example focuses on **missing-value handling semantics**. `Optional` does not eliminate the need for input validation, does not replace detailed error types, and does not automatically make data-query code pure.

### Present vs Absent Is Not Success vs Error

`Optional.empty()` states **there is no result**. It does not tell you whether the cause was "not found", "forbidden", "timeout", or "corrupted data". If the system needs to distinguish those cases, a `Result<T,E>` type or a named hierarchy is usually more appropriate than `Optional<T>`.

## 3. Method Signatures Reveal the Difference

The two methods have the conceptual signatures:

~~~java
public T orElse(T other);

public T orElseGet(
    java.util.function.Supplier<? extends T> supplier
);
~~~

The difference lies in the **argument type**:

| Method | What the caller supplies | When to use |
| --- | --- | --- |
| `orElse(T other)` | **An already-computed fallback value** | Constants, precomputed variables, cheap ready-made fallback objects |
| `orElseGet(Supplier<? extends T>)` | **A function that produces the fallback value** | Reading config, calling services, expensive computations, or deferred work |

We can view them as two functions:

\[
\operatorname{orElse} :
\operatorname{Optional<T>}\times T\rightarrow T
\]

\[
\operatorname{orElseGet} :
\operatorname{Optional<T>}\times(()\rightarrow T)\rightarrow T
\]

`Supplier<T>` is a **functional interface** in `java.util.function` with a zero-argument method `T get()`.

~~~java
import java.util.function.Supplier;

Supplier<String> defaultName = () -> "Anonymous";
System.out.println(defaultName.get()); // Anonymous
~~~

Creating the variable `defaultName` only instantiates/obtains an object implementing `Supplier`; the expression `"Anonymous"` in the lambda body is evaluated when `get()` is invoked. For a literal, the difference is negligible, but for computations with effects, when `get()` runs is critical.

## 4. Java Language Rule: Arguments Are Evaluated Before the Call

Consider the expression:

~~~java
Optional.of("stored").orElse(expensiveFallback());
~~~

Java evaluates parts of the invocation according to language rules:

1. Evaluate the receiver expression to obtain `Optional.of("stored")`.
2. Evaluate the **argument expression** `expensiveFallback()`.
3. Call `orElse(...)` with **the already-computed argument value**.
4. `orElse` picks the value inside Optional if present; otherwise, it returns the fallback argument.

Therefore, **`expensiveFallback()` is still called** even though Optional already holds `"stored"`. `orElse` cannot make an already-evaluated argument expression "unevaluated" again.

With:

~~~java
Optional.of("stored")
    .orElseGet(() -> expensiveFallback());
~~~

Java evaluates the receiver and the **Supplier-creation expression** `() -> expensiveFallback()`. However, **the lambda body does not execute when creating the Supplier**. `Optional.orElseGet` receives the Supplier, sees `"stored"` is present, and immediately returns it **without calling `get()`**.

Comparison diagram:

~~~text
orElse(expensiveFallback())

Create/read Optional
       │
       ▼
Run expensiveFallback()  ← ALWAYS evaluated as an argument
       │
       ▼
Call orElse(fallback value)
       │
       ├── Optional present ──► return existing value
       └── Optional empty ────► return precomputed fallback

orElseGet(() -> expensiveFallback())

Create/read Optional
       │
       ▼
Create Supplier
       │
       ▼
Call orElseGet(supplier)
       │
       ├── Optional present ──► return existing value
       └── Optional empty ────► call supplier.get()
                                      │
                                      ▼
                               run expensiveFallback()
~~~

**Terminology note:** calling `orElse` "eager" refers to **the fallback argument of the call**; calling `orElseGet` "lazy" refers to **invoking the Supplier that produces the fallback value**. It does not mean **everything** inside an `orElseGet` expression is deferred.

## 5. Observing Directly with a Standalone Java Program

To see the exact order, let's build a fallback that records a trace:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Optional;

public class OptionalTimingDemo {
    static String fallback(List<String> trace) {
        trace.add("fallback called");
        return "DEFAULT";
    }

    public static void main(String[] args) {
        List<String> eagerTrace = new ArrayList<>();

        String eagerResult = Optional.of("CACHED")
            .orElse(fallback(eagerTrace));

        System.out.println(eagerResult); // CACHED
        System.out.println(eagerTrace);  // [fallback called]

        List<String> lazyTrace = new ArrayList<>();

        String lazyResult = Optional.of("CACHED")
            .orElseGet(() -> fallback(lazyTrace));

        System.out.println(lazyResult); // CACHED
        System.out.println(lazyTrace);  // []
    }
}
~~~

**Both results equal `"CACHED"`**, yet the traces differ. With `orElse`, the fallback ran even though its result was discarded. With `orElseGet`, the fallback did not run because the Optional was present.

This is a counterexample to the claim "the two ways are always equivalent." They may be **equivalent in return value** while **differing in observable behavior**.

### Empty Optional Case

~~~java
import java.util.Optional;
import java.util.concurrent.atomic.AtomicInteger;

class EmptyBehavior {
    static void demo() {
        AtomicInteger eagerCalls = new AtomicInteger();
        AtomicInteger lazyCalls = new AtomicInteger();

        String eager = Optional.<String>empty().orElse(
            nextFallback(eagerCalls)
        );

        String lazy = Optional.<String>empty().orElseGet(
            () -> nextFallback(lazyCalls)
        );

        System.out.println(eager);            // DEFAULT
        System.out.println(lazy);             // DEFAULT
        System.out.println(eagerCalls.get()); // 1
        System.out.println(lazyCalls.get());  // 1
    }

    static String nextFallback(AtomicInteger calls) {
        calls.incrementAndGet();
        return "DEFAULT";
    }
}
~~~

When the Optional is empty, **both require the fallback**, so for a single call in this example, the fallback runs once. The real difference shows up in the **present Optional** branch, or in situations where constructing the Supplier itself causes effects.

### Baseline Behavior Table

| Case | `orElse(fallback())` | `orElseGet(() -> fallback())` |
| --- | --- | --- |
| Optional is present | Returns existing value; **fallback still runs** | Returns existing value; **fallback does not run** |
| Optional is empty | Runs fallback and returns its result | Calls `Supplier.get()` and returns its result |
| Fallback has high CPU/I/O cost | Pays the cost even when unnecessary | Pays the cost only on missing-value branch |
| Fallback logs / mutates state | Effect occurs even when value exists | Effect does not occur when value exists |
| Fallback throws an exception | Can throw even when Optional is present | Can only throw from fallback if Optional is empty |

## 6. `orElse` Does Not "Run the Fallback After Checking"

A common misconception is thinking Java implements `orElse` along the lines of:

~~~java
// WRONG pseudocode for external argument evaluation timing:
if (optional.isPresent()) {
    return optional.get();
}
return expensiveFallback();
~~~

That describes the desired intent of **computing the fallback only when missing**, but the call expression `optional.orElse(expensiveFallback())` is **not** executed by Java according to that diagram.

An accurate equivalent for evaluation order is:

~~~java
Optional<String> optional = Optional.of("READY");

String alreadyEvaluated = expensiveFallback();
String result = optional.orElse(alreadyEvaluated);
~~~

**Before** entering the body of `orElse`, `alreadyEvaluated` already has a value. Inside `orElse`, deciding to "ignore the `other` parameter" cannot undo the work already done to compute the fallback value.

Conversely, `orElseGet` accurately expresses the contract "if absent, execute an action to produce a value":

~~~java
String result = optional.orElseGet(
    () -> expensiveFallback()
);
~~~

Conceptually, we turned **a value** into **a zero-arity computation** (`Supplier<T>`), letting the consumer decide **whether to execute it or not**.

## 7. When the Fallback Is Expensive: Efficiency Follows From Right Timing

Example of loading a default avatar from a data store:

~~~java
import java.util.Optional;

interface AvatarRepository {
    byte[] loadDefaultAvatar();
}

record Profile(String userId, byte[] avatar) {}

class AvatarService {
    private final AvatarRepository repository;

    AvatarService(AvatarRepository repository) {
        this.repository = repository;
    }

    byte[] resolveAvatar(Optional<byte[]> cachedAvatar) {
        return cachedAvatar.orElseGet(
            repository::loadDefaultAvatar
        );
    }
}
~~~

When `cachedAvatar` is present, the data store is never queried. With:

~~~java
return cachedAvatar.orElse(repository.loadDefaultAvatar());
~~~

the repository method runs **before** `orElse` decides to take the cached avatar. If that method accesses files or the network, it becomes completely unnecessary I/O.

However, avoid concluding "`orElseGet` is always faster than `orElse`":

- If the fallback is `"UNKNOWN"` or an already-computed variable, `orElse` is clearer and has no work worth deferring.
- Lambdas/Suppliers also carry representation and invocation overhead, though the JVM may optimize it.
- If the Optional is empty, both forms execute the same fallback computation.
- Performance also depends on JIT compilation, allocation, caching, I/O, and overall pipeline structure.

**Choose by semantics first**, then measure on paths that are genuinely time-consuming.

## 8. `orElseGet` Defers Calling `get()`, Not Necessarily Creating the Supplier

This is the most subtle point when learning lazy evaluation in Java. Consider:

~~~java
import java.util.Optional;
import java.util.function.Supplier;

class SupplierCreation {
    static Supplier<String> buildSupplier() {
        System.out.println("building supplier");
        return () -> {
            System.out.println("supplier get");
            return "DEFAULT";
        };
    }

    static void demo() {
        String name = Optional.of("READY")
            .orElseGet(buildSupplier());

        System.out.println(name); // READY
    }
}
~~~

Printed output:

~~~text
building supplier
READY
~~~

**`buildSupplier()` is called immediately** to produce the `Supplier` argument for `orElseGet`. Because the Optional is present, `supplier.get()` is never invoked; `"supplier get"` does not appear.

If the goal is to defer creating the Supplier as well, wrap the **Supplier-creating method** inside an outer lambda:

~~~java
String name = Optional.of("READY")
    .orElseGet(() -> buildSupplier().get());

// Prints only READY; buildSupplier() has not run.
~~~

Comparing all three forms:

| Expression | Part evaluated immediately | Part run only when Optional is empty |
| --- | --- | --- |
| `orElse(fallback())` | `fallback()` | None |
| `orElseGet(buildSupplier())` | `buildSupplier()` | `Supplier.get()` |
| `orElseGet(() -> buildSupplier().get())` | Lambda creation | `buildSupplier()` and `get()` |

**General rule:** Java always evaluates argument expressions before the call; `orElseGet` only governs **when `get()` is called on the Supplier object it received**.

## 9. Method References with a Receiver: An Eager-Evaluation Trap

Method references can make code shorter:

~~~java
String value = optional.orElseGet(service::loadDefault);
~~~

If `service` is already an existing object, the expression is concise and fits the intent. But when **the receiver is a method-call expression**, a difference appears:

~~~java
import java.util.Optional;

class BoundReferenceTiming {
    static final class Source {
        String fallback() {
            System.out.println("fallback()");
            return "DEFAULT";
        }
    }

    static Source makeSource() {
        System.out.println("makeSource()");
        return new Source();
    }

    static void demo() {
        String first = Optional.of("READY")
            .orElseGet(makeSource()::fallback);

        System.out.println(first);

        String second = Optional.of("READY")
            .orElseGet(() -> makeSource().fallback());

        System.out.println(second);
    }
}
~~~

Trace:

~~~text
makeSource()
READY
READY
~~~

In `makeSource()::fallback`, **the receiver expression `makeSource()` is evaluated when creating the method reference**. Only the `fallback()` call on that already-created receiver is deferred.

In `() -> makeSource().fallback()`, both `makeSource()` and `fallback()` sit inside the lambda body, so **they run only if `get()` is invoked**.

This is a rule of **bound method references** in Java, not an Optional-specific quirk. If the receiver-producing expression has side effects, replacing a lambda with a method reference can change **when** execution happens.

### Not Every Method Reference Has This Issue

~~~java
import java.util.UUID;

String id = Optional.<String>empty()
    .orElseGet(() -> UUID.randomUUID().toString());
~~~

With a static method or an already-available receiver, an appropriate method reference can be readable and safe. Identify **what is evaluated to create the argument** versus **what resides inside `get()`**, rather than applying a blanket rule "method references are always eager".

## 10. Capture and State Read Timing: Two Fallback Styles Can Diverge

A lambda can hold a reference to an object with mutable state. When the Supplier runs later, it can **read the latest state at the moment `get()` is called**:

~~~java
import java.util.Optional;
import java.util.function.Supplier;

class Settings {
    private String fallback = "FIRST";

    void setFallback(String value) {
        this.fallback = value;
    }

    String fallback() {
        return fallback;
    }
}

class CaptureTiming {
    static void demo() {
        Settings settings = new Settings();

        Supplier<String> deferred = settings::fallback;

        String snapshot = settings.fallback();
        Supplier<String> fixed = () -> snapshot;

        settings.setFallback("SECOND");

        System.out.println(
            Optional.<String>empty().orElseGet(deferred)
        ); // SECOND

        System.out.println(
            Optional.<String>empty().orElseGet(fixed)
        ); // FIRST
    }
}
~~~

`deferred` reads `settings`'s field **when `get()` is invoked**, after the setting changed. `fixed` returns the local variable `snapshot` captured at an earlier point.

This relates to the **effectively final** rule:

- The local reference `settings` is not reassigned; the lambda/method reference can capture it.
- **The referenced object itself** remains mutable.
- The local variable `snapshot` is effectively final, holding a previously retrieved string value.

Lazy evaluation **does not automatically create a snapshot** and does not guarantee all values are read consistently within a transaction. If business rules require "configuration at the moment the request starts", pass an explicit snapshot or config version. If they require "configuration at the moment of use", deferring the read may be the right policy.

## 11. Fallbacks That Throw Exceptions: The Difference Is Not Only Performance

A fallback can sometimes fail:

~~~java
import java.util.Optional;

class FallbackExceptions {
    static String failToLoad() {
        throw new IllegalStateException("fallback unavailable");
    }

    static void demo() {
        // Throws immediately on argument evaluation, even though Optional is present:
        // String eager = Optional.of("READY")
        //     .orElse(failToLoad());

        String lazy = Optional.of("READY")
            .orElseGet(FallbackExceptions::failToLoad);

        System.out.println(lazy); // READY
    }
}
~~~

In `orElse(failToLoad())`, the failure happens **before entering `orElse`**. With `orElseGet(FallbackExceptions::failToLoad)`, because the Optional has a value, the method reference **is never invoked**, and no fallback error occurs.

When the Optional is empty, the failure still occurs:

~~~java
import java.util.Optional;

try {
    Optional.<String>empty()
        .orElseGet(FallbackExceptions::failToLoad);
} catch (IllegalStateException ex) {
    System.out.println(ex.getMessage()); // fallback unavailable
}
~~~

`orElseGet` **does not catch exceptions automatically**, does not convert exceptions into `Optional.empty()`, and does not retry. It simply **selects when to request a fallback value**.

### Not Every Error Should Be Hidden Behind a Default

If a nickname is missing, showing `"Anonymous"` may be fine. But if a payment step lacks a destination account, substituting a default account could be a **critical bug**. When a value is required, `orElseThrow` or a typed error result is much clearer.

## 12. Null Cases: Optional Does Not Make Every Fallback Valid

An `Optional<T>` never holds `null` as a present value, yet **the fallback value** in `orElse` or `orElseGet` can be `null`:

~~~java
import java.util.Optional;

class NullableFallback {
    static void demo() {
        String a = Optional.<String>empty().orElse(null);

        String b = Optional.<String>empty()
            .orElseGet(() -> null);

        System.out.println(a == null); // true
        System.out.println(b == null); // true
    }
}
~~~

This is valid according to the method signatures, **which does not mean it is good design**. If a system uses Optional to stop nulls from spreading, ending a pipeline with `orElse(null)` can undermine the contract's benefit.

### Passing a Null Supplier Is Not a Good Idea

~~~java
import java.util.Optional;

// Do not try to pass null as a Supplier:
// String value = Optional.<String>empty().orElseGet(null);
// An empty Optional will try to call get() and throw NullPointerException.
~~~

Some execution paths with a present Optional might not touch a null Supplier argument, yet **you must never rely on that** to treat a null Supplier as valid. Provide a real Supplier or choose the appropriate method.

### Distinguish Null in Input from Null in Fallback

~~~java
Optional<String> input = Optional.ofNullable(
    readNullableName()
);

String resolved = input.orElse("UNKNOWN");
~~~

`Optional.ofNullable` turns a **null input** into the empty case. `orElse("UNKNOWN")` returns a non-null default. The two steps serve distinct purposes: **modeling missingness** and **choosing a fallback policy**.

## 13. When to Use `orElse` Instead of `orElseGet`?

`orElse` remains very useful when the fallback is **a simple, already-available value**:

~~~java
import java.util.Optional;

String role = Optional.<String>empty()
    .orElse("GUEST");

int maxItems = Optional.<Integer>empty()
    .orElse(20);

String defaultLabel = "Untitled";
String label = Optional.of("Lesson")
    .orElse(defaultLabel);
~~~

There is no need to wrap every literal in a lambda:

~~~java
// Valid, but longer with no meaningful benefit:
String role = Optional.<String>empty()
    .orElseGet(() -> "GUEST");
~~~

For a fallback **already computed** by a step that had to run anyway, `orElse(fallbackValue)` is also clear:

~~~java
String fallbackValue = configuration.defaultLabel();

String selected = requestedLabel.orElse(fallbackValue);
~~~

The condition is that the author **deliberately accepts** `configuration.defaultLabel()` running before choosing from Optional. If you only want to query configuration when the label is missing, write:

~~~java
String selected = requestedLabel.orElseGet(
    configuration::defaultLabel
);
~~~

**Selection rule:** fallback is **already data** → `orElse`; fallback is a **computation only needed when data is missing** → `orElseGet`.

### Short Decision Table

| Need | Usually reasonable choice | Why |
| --- | --- | --- |
| If missing, use literal `"N/A"` | `orElse("N/A")` | Value already exists, clear |
| If missing, use precomputed variable | `orElse(fallbackValue)` | No Supplier needed |
| If missing, load record | `orElseGet(() -> repository.load())` | I/O only when actually needed |
| If missing, generate UUID | `orElseGet(() -> UUID.randomUUID().toString())` | Avoid generating unused IDs |
| If missing, run CPU-heavy price calculation | `orElseGet(this::computePrice)` | Avoid wasted computation |
| If missing is a contract error | `orElseThrow(...)` | Do not silently pick a default |
| If needing an Optional from a second source | `or(...)` | Keep Optional context for composition |

## 14. `map`, `filter`, and `flatMap`: Optional Is Not a Fully Deferred Pipeline

`Optional` offers functional-style transformations:

- `map(Function<T,R>)` transforms a value if present, then wraps the result in Optional.
- `filter(Predicate<T>)` keeps the present value only when the condition holds.
- `flatMap(Function<T,Optional<R>>)` transforms a value into another Optional without creating two nested Optional layers.

~~~java
import java.util.Optional;

record User(String id, String nickname) {}

class OptionalTransformations {
    static String normalizeNickname(User user) {
        return Optional.ofNullable(user)
            .map(User::nickname)
            .map(String::trim)
            .filter(name -> !name.isBlank())
            .orElse("Anonymous");
    }
}
~~~

If `user` is `null`, the result is `"Anonymous"`. If `nickname` is `null`, `map(User::nickname)` returns `Optional.empty()`. If nickname is empty or whitespace-only, `filter` drops the value and selects the fallback.

### `map` Calls the Mapper Immediately When Optional Is Present

Do not mistake an `Optional.map(...).orElseGet(...)` chain for a fully lazy **Stream pipeline**. `Optional.map` is a normal method call: it **invokes the mapper right when `map` executes**, if the Optional holds a value.

~~~java
import java.util.Optional;

class MapTiming {
    static String uppercaseWithLog(String value) {
        System.out.println("map invoked");
        return value.toUpperCase();
    }

    static void demo() {
        Optional<String> transformed =
            Optional.of("java")
                .map(MapTiming::uppercaseWithLog);

        System.out.println("after map");

        String selected = transformed.orElseGet(() -> {
            System.out.println("fallback invoked");
            return "UNKNOWN";
        });

        System.out.println(selected);
    }
}
~~~

Trace:

~~~text
map invoked
after map
JAVA
~~~

`orElseGet` defers only **the fallback**. It **does not defer `uppercaseWithLog`, which already ran earlier inside `map`**. When Optional is empty, the mapper does not run, yet the accurate mental model is **conditional immediate execution at the `map` call**, not "wait until a terminal operation".

### `flatMap` Prevents Nested Optionals

~~~java
import java.util.Optional;

record Address(String city) {}
record Customer(String id, Optional<Address> address) {}

class CustomerCity {
    static Optional<String> cityOf(Customer customer) {
        return Optional.ofNullable(customer)
            .flatMap(Customer::address)
            .map(Address::city);
    }
}
~~~

`Customer::address` returns `Optional<Address>`. Using `map` would produce `Optional<Optional<Address>>`; `flatMap` maintains just one Optional layer.

When ending the pipeline with `orElseGet`, the fallback runs only if the **final result is empty**, whether that emptiness came from the initial input, a mapper returning `null`, or a filter rejecting the value.

### A Boundary Between Pure Computation and I/O

If mappers are pure string normalizations, this style is easy to reason about. If a mapper writes to a database or mutates external state, using Optional does not make that behavior pure. For data that must be persisted, separate **transformation** from the **I/O orchestration step**.

## 15. `Optional.or`: When the Fallback Source Also Returns Optional

Sometimes the fallback source **may also fail to find a value**. For instance:

- The cache may not hold the setting.
- The primary data store might not have it either.
- System configuration might provide a final value.

If the fallback returns `Optional<T>`, `orElseGet` does not fit directly because it must return **`T`**, not `Optional<T>`. Java 9 provides:

~~~java
public Optional<T> or(
    java.util.function.Supplier<
        ? extends Optional<? extends T>
    > supplier
);
~~~

`Optional.or` has lazy semantics for **invoking the Supplier**:

~~~java
import java.util.Optional;

class MultipleSources {
    static Optional<String> readCache(String key) {
        return Optional.empty();
    }

    static Optional<String> readDatabase(String key) {
        System.out.println("database queried");
        return Optional.of("stored");
    }

    static Optional<String> readBackup(String key) {
        System.out.println("backup queried");
        return Optional.empty();
    }

    static String resolve(String key) {
        return readCache(key)
            .or(() -> readDatabase(key))
            .or(() -> readBackup(key))
            .orElse("UNKNOWN");
    }

    static void demo() {
        System.out.println(resolve("u-1")); // stored
        // Logs only "database queried".
    }
}
~~~

Once `readDatabase` returns a present Optional, `readBackup` **is not called**. This chain expresses **source priority**:

\[
\operatorname{cache}\quad
\text{or}\quad
\operatorname{database}\quad
\text{or}\quad
\operatorname{backup}\quad
\text{or}\quad
\text{default}
\]

### `or` Differs from `orElseGet` in Return Value

| Expression | Result type | When to use? |
| --- | --- | --- |
| `optional.orElse(value)` | `T` | Already have a fallback of type `T` |
| `optional.orElseGet(() -> value)` | `T` | Want to defer creating `T` |
| `optional.or(() -> anotherOptional)` | `Optional<T>` | Want to continue a lookup chain that may fail to find a value |

`or` lets us **postpone committing to a default value** at each step. We can keep the missing state so later steps can keep searching or the caller can make the final decision.

### The Supplier of `or` Must Return an Optional, Not Null

~~~java
import java.util.Optional;

// If Optional is empty, this fails because the supplier returns null:
// Optional.<String>empty().or(() -> null);

Optional<String> correct = Optional.<String>empty()
    .or(Optional::empty);
~~~

`or` requires the Supplier's result to be a **non-null Optional**. Unlike `orElseGet(() -> null)`, it does not accept a null Optional reference as a valid outcome. Design fallback sources to return `Optional.empty()` rather than null when nothing is found.

## 16. `orElseThrow`: When Absence Must Not Proceed

Not every place should supply a fallback value. Some operations **require a value**:

~~~java
import java.util.Optional;

class RequiredValue {
    static String requireToken(Optional<String> token) {
        return token.orElseThrow(
            () -> new IllegalStateException(
                "missing authorization token"
            )
        );
    }
}
~~~

`orElseThrow(exceptionSupplier)` creates the exception from the Supplier only when the Optional is empty. If the token exists, no fallback exception is constructed. This follows the same **branch-deferred work** pattern as `orElseGet`, except the work constructs an exception.

~~~java
import java.util.Optional;

class ExceptionTiming {
    static IllegalStateException newError() {
        System.out.println("exception constructed");
        return new IllegalStateException("missing");
    }

    static void demo() {
        String ok = Optional.of("token")
            .orElseThrow(ExceptionTiming::newError);

        System.out.println(ok); // token
        // Does not print "exception constructed".
    }
}
~~~

### Zero-Argument Form in Java 10+

~~~java
import java.util.Optional;

String value = Optional.of("READY").orElseThrow();

// Optional.<String>empty().orElseThrow()
// throws NoSuchElementException.
~~~

The zero-argument method asserts "a value must be present", though an exception with clear domain context is usually easier to diagnose than a generic `NoSuchElementException`.

### Expected Error as Data or Exception?

`Optional.empty()` fits "acceptable not found". `orElseThrow` fits when **the caller cannot proceed** without data and the contract uses exceptions. For expected business errors that must be displayed or aggregated, a `Result<T,E>` type can represent causes more clearly instead of using exceptions as primary control flow.

Do not use `orElseThrow` only to catch all errors at every layer and swap in a meaningless default; doing so blurs the line between **missing data** and **infrastructure failure**.

## 17. `ifPresentOrElse`: Two Action Branches, Not Value Creation

Java 9 provides:

~~~java
void ifPresentOrElse(
    java.util.function.Consumer<? super T> action,
    Runnable emptyAction
);
~~~

It takes two callbacks for **actions**:

~~~java
import java.util.Optional;

class NotifyResult {
    static void report(Optional<String> result) {
        result.ifPresentOrElse(
            value -> System.out.println("Found: " + value),
            () -> System.out.println("Not found")
        );
    }
}
~~~

Only one of the two actions executes depending on the Optional's state. However, `ifPresentOrElse` returns `void`; it **does not return a fallback value to continue computing**.

| API | When present | When empty | Result type |
| --- | --- | --- | --- |
| `orElse` | Returns present value | Returns pre-evaluated fallback | `T` |
| `orElseGet` | Returns present value | Invokes Supplier for fallback | `T` |
| `orElseThrow` | Returns present value | Constructs/throws exception | `T` or exception |
| `ifPresentOrElse` | Runs Consumer | Runs Runnable | `void` |

`ifPresentOrElse` is suited where **two distinct actions** must be executed. If the goal is transforming a value into another value, a `map` and `orElseGet` chain usually preserves a pure-function model that is easier to test.

## 18. `OptionalInt`, `OptionalLong`, and `OptionalDouble` Also Have Lazy Fallbacks

When the result is a primitive, Java provides specializations without generic wrappers:

~~~java
import java.util.OptionalInt;
import java.util.OptionalLong;
import java.util.OptionalDouble;

class PrimitiveOptionals {
    static void demo() {
        int limit = OptionalInt.of(10).orElse(20);

        long now = OptionalLong.empty().orElseGet(
            () -> System.nanoTime()
        );

        double ratio = OptionalDouble.empty().orElseGet(
            () -> Math.sqrt(9.0)
        );

        System.out.println(limit); // 10
        System.out.println(ratio); // 3.0
        // "now" depends on execution time.
    }
}
~~~

`OptionalInt.orElse(int)` takes an already-evaluated `int`. `OptionalInt.orElseGet(IntSupplier)` takes a callback with signature `int getAsInt()`, called only when the OptionalInt is empty. Likewise, there are `LongSupplier` and `DoubleSupplier`.

~~~java
import java.util.OptionalInt;
import java.util.concurrent.atomic.AtomicInteger;

AtomicInteger calls = new AtomicInteger();

int present = OptionalInt.of(7).orElseGet(() -> {
    calls.incrementAndGet();
    return 99;
});

System.out.println(present);   // 7
System.out.println(calls.get()); // 0
~~~

**The eager/lazy distinction still applies**; only the fallback input/output types are primitives. These variants lack the full set of methods on `Optional<T>`; for example, `OptionalInt` in Java 17 has no standard `map(IntUnaryOperator)`.

### Do Not Use `OptionalInt` to Represent Every Error

`OptionalInt.empty()` only states "no integer". If reading the number failed due to formatting, timeout, or range violation, an explicit error result type may be better.

## 19. Higher-Order Functions: Passing a Fallback Strategy as a Supplier

When designing a class with multiple ways to construct defaults, we can **parameterize the fallback computation** to separate policy from selection logic:

~~~java
import java.util.Objects;
import java.util.Optional;
import java.util.function.Supplier;

final class Fallbacks {
    private Fallbacks() {}

    static <T> T resolve(
        Optional<T> value,
        Supplier<? extends T> fallback
    ) {
        Objects.requireNonNull(value, "value");
        Objects.requireNonNull(fallback, "fallback");
        return value.orElseGet(fallback);
    }
}
~~~

Usage example:

~~~java
import java.util.Optional;

String resolved = Fallbacks.resolve(
    Optional.empty(),
    () -> "GENERATED"
);

System.out.println(resolved); // GENERATED
~~~

Here `fallback` is a **function value**. `resolve` does not know whether the callback computes from config, the clock, or a constant; it simply maintains the contract "**call the callback when a value is missing**".

### Do Not Accidentally Turn It into an Eager API

If written as:

~~~java
static <T> T resolveEager(Optional<T> value, T fallbackValue) {
    return value.orElse(fallbackValue);
}
~~~

the caller:

~~~java
String result = resolveEager(
    Optional.of("CACHED"),
    loadDefault()
);
~~~

still has to **run `loadDefault()` to build the argument** before entering `resolveEager`. Naming the helper `resolveEager` does not alter evaluation semantics.

A lazy fallback API should accept **`Supplier<? extends T>`**, and if specific errors must be captured at the boundary, define a dedicated callback or result type instead of hiding failures.

## 20. No Memoization: A Supplier Can Run Multiple Times

`orElseGet` only decides **whether to invoke the Supplier in the current call**. It does not remember the value returned by the Supplier for future calls.

~~~java
import java.util.Optional;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Supplier;

class RepeatCalls {
    static void demo() {
        AtomicInteger count = new AtomicInteger();

        Supplier<String> fallback = () ->
            "created-" + count.incrementAndGet();

        Optional<String> missing = Optional.empty();

        System.out.println(missing.orElseGet(fallback)); // created-1
        System.out.println(missing.orElseGet(fallback)); // created-2
        System.out.println(count.get());                // 2
    }
}
~~~

**An empty Optional does not become a present Optional** just because `orElseGet` was called on it. The Optional remains empty, and subsequent calls can compute a fresh fallback.

If the requirement is "compute at most once and reuse", that is a **memoization or cache problem with an explicit lifecycle**:

- What key is the value cached under?
- Does the cache live for one call, one request, one session, or system-wide?
- Is invalidation needed when source data changes?
- If multiple threads request concurrently, is duplicate creation allowed or must it synchronize?
- If the fallback fails, is the failure cached and when is it retried?

Do not treat Java's `Supplier` as a memoizing `Lazy<T>`. A Java `Supplier` is solely a **contract for calling a zero-argument function**, with no built-in memoization.

### Snapshotting When You Truly Want to Capture a Value

~~~java
String computedOnce = loadDefault();
Supplier<String> fixed = () -> computedOnce;
~~~

`fixed.get()` returns the captured value, yet **`loadDefault()` already ran immediately** when creating `computedOnce`. That choice can be right if an early snapshot is needed for consistency, though it is **not** a way to avoid work when the Optional already holds a value.

## 21. Concurrency and Retries: Lazy Does Not Mean Run-Once System-Wide

Suppose two concurrent requests both observe an empty cache:

~~~text
Request A                        Request B
   │                                │
Cache miss                        Cache miss
   │                                │
orElseGet(fetchFromStore)        orElseGet(fetchFromStore)
   │                                │
fetchFromStore()                 fetchFromStore()
   │                                │
   └────────── two data store reads ─────────────┘
~~~

`orElseGet` **provides no locking, transactions, caching, exactly-once guarantee, or idempotency**. It merely defers calling the fallback until needed **within each individual call**.

A simple example without threads yet:

~~~java
import java.util.Optional;
import java.util.concurrent.atomic.AtomicInteger;

AtomicInteger calls = new AtomicInteger();

for (int attempt = 0; attempt < 3; attempt++) {
    Optional.<String>empty().orElseGet(() -> {
        calls.incrementAndGet();
        return "value";
    });
}

System.out.println(calls.get()); // 3
~~~

If the fallback **sends a notification, creates an order, or executes a payment**, multiple requests or retries can repeat that action. To guarantee exact execution counts, use appropriate **idempotency keys, transactions, or orchestration mechanisms**.

### When the Fallback Is Pure Computation

If the Supplier is pure and reads no mutable data, calling it twice may only incur **repeated computation cost**, without duplicate business side effects. This is one reason to separate:

~~~text
Read/write external system → obtain data/snapshot
                                │
                                ▼
                        pure transformation
                                │
                                ▼
                         new result value
                                │
                                ▼
                       save/orchestrate I/O
~~~

Using `Optional` in the pure computation core remains helpful, though it does not replace storage-layer guarantees.

## 22. Cache and Database Case: Designing a Clear Fallback Policy

Consider a user-lookup API:

~~~java
import java.util.Optional;

record UserView(String id, String displayName) {}

interface UserCache {
    Optional<UserView> find(String id);
}

interface UserRepository {
    Optional<UserView> find(String id);
}

final class UserLookupService {
    private final UserCache cache;
    private final UserRepository repository;

    UserLookupService(
        UserCache cache,
        UserRepository repository
    ) {
        this.cache = cache;
        this.repository = repository;
    }

    Optional<UserView> find(String id) {
        return cache.find(id)
            .or(() -> repository.find(id));
    }
}
~~~

The contract of `find` is **check the cache first**, and if absent, **check the repository**, while still potentially returning an empty Optional. The repository is not called when the cache has a value because `or` defers the Supplier.

If the caller wants a default user:

~~~java
UserView selected = service.find("u-1")
    .orElseGet(() -> new UserView(
        "anonymous",
        "Guest"
    ));
~~~

If the caller wants an error when the user is absent:

~~~java
UserView required = service.find("u-1")
    .orElseThrow(() ->
        new IllegalArgumentException("user not found")
    );
~~~

**Do not mix the three policies**—"read cache", "read repository", and "pick default or error"—into one giant callback if they need different testing, metrics, or error handling. Giving each step a clear contract makes code easier to understand.

### A Cache Miss Does Not Mean the Database Call Is Failure-Free

In practice, `repository.find(id)` can suffer network errors or timeouts. That differs from returning `Optional.empty()`. If the system must distinguish **not found** from **data store unreachable**, the repository method should declare an appropriate error mode, such as a typed exception or `Result<Optional<UserView>, StorageError>`.

Moreover, the example does not yet **write newly fetched data back into the cache**. If the business needs true cache-aside, add the cache-update step and decide its timing, TTL, concurrency, and retry rules. Add such effects intentionally; do not assume `orElseGet` or `or` caches results on its own.

## 23. Automated Testing: Verifying Both Value and Call Count

A test that only compares the returned `String` can miss evaluation-timing bugs. Verify **both the result and how many times the fallback ran**.

Here is a standalone program that compiles and runs on Java 17:

~~~java
import java.util.Optional;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Supplier;

public final class OptionalFallbackChecks {
    private OptionalFallbackChecks() {}

    private static void assertEquals(
        Object expected,
        Object actual
    ) {
        if (!java.util.Objects.equals(expected, actual)) {
            throw new AssertionError(
                "expected=" + expected + ", actual=" + actual
            );
        }
    }

    static String compute(AtomicInteger calls) {
        calls.incrementAndGet();
        return "DEFAULT";
    }

    static void testPresentWithOrElse() {
        AtomicInteger calls = new AtomicInteger();

        String result = Optional.of("READY")
            .orElse(compute(calls));

        assertEquals("READY", result);
        assertEquals(1, calls.get());
    }

    static void testPresentWithOrElseGet() {
        AtomicInteger calls = new AtomicInteger();

        String result = Optional.of("READY")
            .orElseGet(() -> compute(calls));

        assertEquals("READY", result);
        assertEquals(0, calls.get());
    }

    static void testEmptyWithOrElse() {
        AtomicInteger calls = new AtomicInteger();

        String result = Optional.<String>empty()
            .orElse(compute(calls));

        assertEquals("DEFAULT", result);
        assertEquals(1, calls.get());
    }

    static void testEmptyWithOrElseGet() {
        AtomicInteger calls = new AtomicInteger();
        Supplier<String> fallback = () -> compute(calls);

        String result = Optional.<String>empty()
            .orElseGet(fallback);

        assertEquals("DEFAULT", result);
        assertEquals(1, calls.get());
    }

    static void testNoMemoization() {
        AtomicInteger calls = new AtomicInteger();
        Optional<String> empty = Optional.empty();

        empty.orElseGet(() -> compute(calls));
        empty.orElseGet(() -> compute(calls));

        assertEquals(2, calls.get());
    }

    static void testThrowingSupplier() {
        String present = Optional.of("READY")
            .orElseGet(() -> {
                throw new AssertionError(
                    "fallback must not run"
                );
            });

        assertEquals("READY", present);

        boolean failed = false;
        try {
            Optional.<String>empty().orElseGet(() -> {
                throw new IllegalStateException("missing");
            });
        } catch (IllegalStateException expected) {
            failed = true;
        }
        assertEquals(true, failed);
    }

    public static void main(String[] args) {
        testPresentWithOrElse();
        testPresentWithOrElseGet();
        testEmptyWithOrElse();
        testEmptyWithOrElseGet();
        testNoMemoization();
        testThrowingSupplier();

        System.out.println("All checks passed");
    }
}
~~~

Expected output:

~~~text
All checks passed
~~~

We intentionally use `AtomicInteger` as a counter to **observe invocations** in tests. It does not imply business-core callbacks should mutate a shared counter. In real codebases, you can use a test double or fake repository recording query counts.

### Why Is This Kind of Test Important?

These two lines:

~~~java
String x = Optional.of("READY").orElse(expensive());
String y = Optional.of("READY").orElseGet(() -> expensive());
~~~

can both return `"READY"`. If a test checks only the resulting string, it fails to catch that the first snippet **calls `expensive()` unnecessarily**. When the fallback makes network calls or writes logs, that is a clear behavioral difference.

### No Need to Rely on Multi-Thread Log Ordering

To verify fallback semantics, a **sequential, deterministic** test is sufficient to reveal the difference. Concurrency tests should verify appropriate invariants and correctness, not force exact ordering between callbacks that have no ordering contract.

## 24. Testing When the Supplier Is Created

An advanced test should separate three steps:

1. **Creating the Supplier**.
2. **Calling `get()` on the Supplier**.
3. **Computing the fallback result**.

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Optional;
import java.util.function.Supplier;

class SupplierCreationChecks {
    static Supplier<String> factory(List<String> trace) {
        trace.add("factory");
        return () -> {
            trace.add("get");
            return "DEFAULT";
        };
    }

    static void demo() {
        List<String> trace1 = new ArrayList<>();

        String first = Optional.of("READY")
            .orElseGet(factory(trace1));

        System.out.println(first);  // READY
        System.out.println(trace1); // [factory]

        List<String> trace2 = new ArrayList<>();

        String second = Optional.of("READY")
            .orElseGet(() -> factory(trace2).get());

        System.out.println(second); // READY
        System.out.println(trace2); // []

        List<String> trace3 = new ArrayList<>();

        String third = Optional.<String>empty()
            .orElseGet(() -> factory(trace3).get());

        System.out.println(third);  // DEFAULT
        System.out.println(trace3); // [factory, get]
    }
}
~~~

The three traces show precisely:

- `orElseGet(factory(trace1))` **runs the factory upfront**, deferring only `get()`.
- `orElseGet(() -> factory(trace2).get())` **defers both the factory and `get()`**.
- When the Optional is empty, the lambda body executes and constructs the Supplier before calling `get()`.

This also catches bugs caused by refactoring `() -> makeService().getValue()` into `makeService()::getValue`: **the method-reference receiver is evaluated earlier**, even though the fallback value is still requested only when absent.

## 25. Value Equations and Refactoring Limits

In a **side-effect-free** model, fallback values satisfy simple equations.

For `x != null` and a precomputed fallback value `d`:

\[
\operatorname{Optional.of}(x).\operatorname{orElse}(d) = x
\]

\[
\operatorname{Optional.of}(x).\operatorname{orElseGet}(()\rightarrow d) = x
\]

And for an empty Optional:

\[
\operatorname{Optional.empty}().\operatorname{orElse}(d) = d
\]

\[
\operatorname{Optional.empty}().\operatorname{orElseGet}(()\rightarrow d) = d
\]

However, these equations compare only **the final value**. They do not say the two programs share the same **effect trace, I/O timing, allocations, or exceptions**.

### Value Equivalence Is Not Observational Equivalence

~~~java
import java.util.Optional;

static String fallbackWithLog() {
    System.out.println("fallback log");
    return "DEFAULT";
}

String a = Optional.of("PRESENT")
    .orElse(fallbackWithLog());

String b = Optional.of("PRESENT")
    .orElseGet(() -> fallbackWithLog());
~~~

Both `a` and `b` equal `"PRESENT"`, yet the first program emits a log line and the second does not. If the fallback throws an exception, even **whether the expression completes** can differ.

When both functions are pure and exception-free, calling the fallback early may differ only in **execution cost**. But if the computation reads the clock, randomness, or mutable state, even without writing external data, read timing can alter the returned value on the missing branch.

### Do Not Freely Reorder Processing Steps

Example:

~~~java
import java.util.Optional;

String a = Optional.of("  ")
    .map(String::trim)
    .filter(text -> !text.isEmpty())
    .orElseGet(() -> "UNKNOWN");

String b = Optional.of("  ")
    .orElseGet(() -> "UNKNOWN")
    .trim();

System.out.println(a); // UNKNOWN
System.out.println(b); // empty string
~~~

In `a`, trimming and filtering **can turn a present Optional into an empty Optional**; the fallback is therefore chosen. In `b`, the initial Optional is present, so the fallback is skipped and only trimming happens afterward.

**Rule:** `map/filter` before the fallback point can change **the condition under which the Supplier runs**. Do not move `orElseGet` across transformations just to make code "shorter" without proving identical semantics.

## 26. Measuring Performance Responsibly

Choosing `orElseGet` makes semantic sense when the fallback is expensive, yet any specific performance claim requires measurement.

Questions before benchmarking:

- Is the Optional **usually present** or **usually empty** in real data?
- Does the fallback merely create a short string, or perform I/O or heavy computation?
- Does the Supplier allocate a new object, or does the JVM optimize/cache it?
- Could the JIT eliminate the fallback because its result is unused on the present branch?
- Are you measuring fallback cost, lambda cost, or whole-service cost?
- Under concurrent load, is the bottleneck in Java or in the data store?

### Why Hand-Rolled Microbenchmarks Can Mislead

~~~java
long start = System.nanoTime();

for (int i = 0; i < 1_000_000; i++) {
    Optional.of("READY").orElse(buildString());
}

long elapsed = System.nanoTime() - start;
~~~

This is **not a reliable benchmark**: the JIT may optimize away unconsumed results; the loop may not be warmed up; timings are noisy due to GC and system load. A pure fallback expression may even be optimized more aggressively than the source model suggests, even though **Java-level argument evaluation semantics remain eager**.

For meaningful microbenchmarks, use JMH or an appropriate tool with **warmup, forks, representative data, proper result consumption, and variance reporting**.

### A Useful Experiment Matrix

| Scenario | Comparison | What to observe |
| --- | --- | --- |
| Present Optional, pure/cheap fallback | `orElse` vs `orElseGet` | Baseline cost, JIT |
| Present Optional, CPU-heavy fallback | Both approaches | Discarded work still evaluated at language level; JIT optimizations |
| Empty Optional, CPU-heavy fallback | Both approaches | Both build fallback, different overhead |
| Present Optional, I/O fallback | Both approaches | I/O count and end-to-end latency |
| Empty Optional, I/O fallback | Both approaches | Latency and error policy |
| Concurrent cache misses | Fallback and cache design | Duplicate reads, contention, idempotency |

**Do not run real I/O against external resources inside a simple microbenchmark if side effects are uncontrolled.** Use test doubles to measure **call counts**, and end-to-end tests in a safe environment to measure network and infrastructure effects.

## 27. Common Misconceptions

| Statement or pattern | Issue | Accurate understanding |
| --- | --- | --- |
| "`orElse` computes fallback only when Optional is empty." | Wrong about argument evaluation order | Fallback expression evaluates before the call |
| "`orElseGet` defers everything." | Supplier can be built by an effectful expression | It defers **`Supplier.get()`**, not argument expression evaluation |
| "Method references are always equivalent to lambdas." | Receiver expressions can be evaluated early | `makeSource()::get` differs from `() -> makeSource().get()` in timing |
| "`orElseGet` is always faster." | Constant fallbacks are cheap; JIT can optimize | Choose by semantics; measure when performance matters |
| "Using a Supplier makes code pure." | Supplier can read/mutate state, do I/O, or throw | Purity depends on **behavior**, not callback type |
| "An empty Optional caches its fallback." | No memoization | Each `orElseGet` on an empty Optional can invoke the Supplier again |
| "`orElseGet` always returns a non-null value." | Supplier can return null | Validate fallback contracts |
| "`Optional.empty()` covers all error types." | Carries no cause information | Use Result/Either or appropriate exceptions |
| "`orElseThrow` creates the exception immediately." | With a Supplier, exception is created only when absent | Present path does not invoke the exception supplier |
| "`Optional.map` is deferred until `orElseGet`." | `map` runs the mapper immediately if Optional is present | Only `orElseGet`'s fallback is lazy |
| "`orElseGet` prevents duplicate updates on retry." | Provides no transaction/cache | Design idempotency and orchestration separately |
| "Using `orElse(null)` is always harmless." | Can leak null back into downstream APIs | Keep Optional or pick a meaningful default |
| "Use `orElseGet` to return a backup Optional." | Signature returns `T` | Use `Optional.or` when fallback also returns Optional |
| "`ifPresentOrElse` is a value-returning `orElse`." | It returns `void` | Use for two actions, not value extraction |

Bugs often stem from reading **only the final value** without checking **execution order**. When facing confusing differences, trace three things: **is Optional present**, **what does the argument expression do**, and **on which branch is the Supplier body invoked**.

## 28. Practice Exercises

Predict outputs **before running**. When prompts ask about logs or call counts, do not write only the return value. Examples use Java 17 and illustrative function names; when building a test program, define matching functions or test doubles.

### Exercise 1 — Equal Results, Different Traces

Given:

~~~java
static String build() {
    System.out.println("building");
    return "DEFAULT";
}

String a = Optional.of("READY").orElse(build());
String b = Optional.of("READY").orElseGet(() -> build());
~~~

Predict both values and the number of `"building"` lines. Explain what happens if `Optional.of("READY")` is replaced by `Optional.<String>empty()`.

### Exercise 2 — When Is the Argument Evaluated?

Rewrite `orElse(expensive())` using intermediate variables to clarify evaluation order. Then write the `orElseGet(() -> expensive())` version. Describe precisely when `expensive()` is called in present vs empty branches.

### Exercise 3 — Creating vs Invoking a Supplier

Given `buildSupplier()` printing `"factory"` and the returned Supplier printing `"get"`, compare:

~~~java
Optional.of("READY").orElseGet(buildSupplier());
Optional.of("READY").orElseGet(() -> buildSupplier().get());
Optional.<String>empty().orElseGet(buildSupplier());
~~~

Write the **exact order of printed lines**. Identify the case where a Supplier is created but never called.

### Exercise 4 — Bound Method Reference

Given `newSource()` logging and returning a `Source` object with a `load()` method, predict:

~~~java
optional.orElseGet(newSource()::load);
optional.orElseGet(() -> newSource().load());
~~~

for both present and empty Optionals. Identify when `newSource()` and `load()` execute in each case.

### Exercise 5 — Capturing vs Reading Configuration

Design a `Settings` class with a mutable `defaultName` field. Create two Suppliers:

1. A Supplier reading `settings.defaultName()` when `get()` is called.
2. A Supplier returning a local variable `snapshot` captured before configuration changes.

Update configuration and invoke both Suppliers. Explain which expresses "read latest configuration" and which expresses "use fixed configuration for the request".

### Exercise 6 — Failing Fallback

Write `loadDefault()` throwing `IllegalStateException`. Test `orElse(loadDefault())` and `orElseGet(() -> loadDefault())` on a present Optional. Explain why one fails despite the same present value.

### Exercise 7 — Choosing the Right API for Missing-Value Policy

For four requirements, pick `orElse`, `orElseGet`, `orElseThrow`, or `or`:

- When nickname is missing, display `"Anonymous"`.
- When configuration is missing, call the repository to fetch a value.
- When a required auth token is missing, report an error.
- When the cache lacks a record, try a repository that also returns Optional.

Explain the **return type** and **fallback execution timing**.

### Exercise 8 — `map/filter` and Fallback Boundary

Given `Optional.of("  ")`, write `map(String::trim).filter(...).orElseGet(...)` and compare it with `orElseGet(...).trim()`. Predict the results and explain why **moving `orElseGet`** can alter the condition for choosing the default.

### Exercise 9 — Primitive Optional

Create `OptionalInt.of(42)` and `OptionalInt.empty()`. Use `orElse(0)` and `orElseGet(IntSupplier)` with a counter. Verify the fallback runs only when the number is missing. Explain the advantage of `OptionalInt` over `Optional<Integer>` in primitive-processing APIs.

### Exercise 10 — No Memoization

Create a Supplier incrementing a counter and returning `"generated-" + counter`. Call `orElseGet` three times on **the same empty Optional**. Predict the three outputs, then propose a properly scoped caching/memoization mechanism if business rules require computing once.

### Exercise 11 — Fallback Lookup and Testing

Design a service with two sources: cache and repository. When cache has a value, test that the repository is **not called**. When cache is empty, test that the repository is called once in **a single service call**. Handle the case where the repository also finds nothing via an empty Optional, and distinguish it from connection errors.

### Exercise 12 — Retries and Side Effects

Suppose a fallback sends a notification when the Optional is empty. Two requests check a cache concurrently and both see empty. Explain why `orElseGet` **does not prevent sending two notifications**. Propose an appropriate I/O boundary, lock/transaction, or idempotency key. If you replace the fallback with a pure function creating a payload, which part of the issue is solved and which still requires orchestration?

## 29. Checklist for Handling Missing Values with Optional

Before choosing `orElse` or `orElseGet`, ask yourself:

1. **What can the Optional hold?** Only valid values, or unmodeled error states too?
2. **Is the fallback a value or a computation?** If just a literal or existing variable, `orElse` usually suffices.
3. **Does the fallback cost CPU, I/O, or allocations?** If only needed when missing, prefer a Supplier.
4. **Does the fallback have side effects?** Logging, notifications, UUID generation, reading the clock, or updating data change the execution trace.
5. **Is the Supplier-creating expression expensive?** `orElseGet(factory())` still invokes `factory()` before branching.
6. **Is a method reference receiver computed dynamically?** `makeSource()::get` evaluates `makeSource()` when creating the reference.
7. **When does the lambda read data?** Do you need a snapshot or the latest config? Is mutable data properly synchronized?
8. **Can the fallback throw exceptions or return null?** Define explicit policies instead of assuming Optional handles all errors.
9. **Does the fallback also return Optional?** If so, use `or` or `flatMap` as appropriate, not forced conversion to `T`.
10. **Is the value required to exist?** Use `orElseThrow` or an error type when defaults are disallowed.
11. **Can the Supplier run multiple times or concurrently?** `orElseGet` neither memoizes nor synchronizes.
12. **Have both present and empty branches been tested?** Check output, call counts, exceptions, and external state.
13. **Are you confusing Optional with Stream?** `Optional.map` runs immediately if present; it does not wait for a terminal operation.
14. **Does performance actually matter here?** Measure cache hit/miss rates and end-to-end cost before micro-optimizing.

## Takeaways

**`orElse(value)` accepts an already-computed value, so Java evaluates the fallback expression placed in the argument before calling the method, even when the Optional already holds a value.** **`orElseGet(supplier)` accepts a zero-arity function and invokes `Supplier.get()` only when the Optional is empty.** Consequently, the two forms may produce **the same return value while differing in performance, logs, I/O, exceptions, and observed state timing**.

Distinguish **creating a Supplier** from **executing a Supplier**: `orElseGet(makeSupplier())` still invokes `makeSupplier()` immediately, whereas `orElseGet(() -> makeSupplier().get())` defers creation as well. Bound method references like `makeSource()::load` also evaluate the receiver when creating the reference; the lambda `() -> makeSource().load()` defers that step.

In **Functional Programming**, `Optional` clearly represents missing values, while `Supplier` turns **a computation** into **a value executable on demand**. However, neither guarantees purity, memoization, transactions, or concurrency safety on its own. Choose `orElse` for **ready-made fallbacks**, `orElseGet` for **computations needed only when missing**, `or` when the backup source also returns Optional, and `orElseThrow` when absence is an error; and keep clear side-effect boundaries so Java code stays easy to reason about, test, and maintain.
