# orElse and orElseGet: Fallback Evaluation Timing in Java Optional

## 1. Lesson Objectives

`Optional<T>` represents a value that **may be present or absent**, clarifying the case where no result is found without passing an ambiguous `null`. When converting an `Optional<T>` into a value of type `T`, two familiar approaches are:

- **`orElse(T other)`:** accepts a **ready replacement value**.
- **`orElseGet(Supplier<? extends T> supplier)`:** accepts a **value-providing function**, invoking it only when the `Optional` is empty.

The decisive difference is **when the replacement value is computed**. With `orElse(computeDefault())`, Java invokes `computeDefault()` *before* calling `orElse`, even when the Optional already holds a value. With `orElseGet(() -> computeDefault())`, the lambda body runs only when the Optional has no value.

After this lesson, you will be able to explain and accurately predict the outcome of both methods, choose the right option when the fallback is expensive, has side effects, or may throw exceptions, understand `null` cases, and use these APIs safely in business code. `orElse` and `orElseGet` have been available since Java 8 and **remain current APIs** in modern JDKs. The complete runnable programs below prefer Java 17+; newer APIs are explicitly annotated with their version.

## 2. Declarations and Behavior Table

The two methods in `java.util.Optional<T>` have the signatures:

```java
T orElse(T other);
T orElseGet(Supplier<? extends T> supplier);
```

*These are signatures for API reading, not a standalone Java program.*

Both return `T`, **not** `Optional<T>`. The result is not automatically wrapped in a new Optional.

| Case | `orElse(value)` | `orElseGet(supplier)` |
| --- | --- | --- |
| Optional **has** a value | Returns the contained value | Returns the contained value |
| Optional **is empty** | Returns the argument `value` | Calls `supplier.get()` and returns its result |
| Fallback evaluation timing | The argument expression is evaluated before the `orElse` call | The supplier body runs only when empty |
| Argument shape | Value of type `T` | `Supplier<? extends T>` |
| Can it return `null`? | Yes, if `other == null` and Optional is empty | Yes, if the supplier returns `null` and Optional is empty |
| I/O or expensive computation | May run needlessly when Optional already has a value | Does not run if Optional already has a value |

**Important phrasing note:** It is not `orElse` itself that executes the fallback; **Java evaluates method call arguments** before entering the body of `orElse`. Therefore, a fallback variable already computed beforehand incurs the work regardless of which method you call.

`Supplier<T>` is a functional interface with the method `T get()`. A lambda `() -> loadDefault()` and a method reference `MyService::loadDefault` are two ways to pass **deferred work** to `orElseGet`.

## 3. Proven by Logs: `orElse` Evaluates Eagerly, `orElseGet` Evaluates Lazily

Save the file `EagerLazyDemo.java`:

```java
import java.util.Optional;

public class EagerLazyDemo {
    private static String createDefault(String label) {
        System.out.println("compute " + label);
        return "generated-" + label;
    }

    public static void main(String[] args) {
        Optional<String> present = Optional.of("saved");

        String eager = present.orElse(createDefault("eager"));
        System.out.println("orElse present = " + eager);

        String lazy = present.orElseGet(
                () -> createDefault("lazy"));
        System.out.println("orElseGet present = " + lazy);

        Optional<String> empty = Optional.empty();

        String emptyEager = empty.orElse(
                createDefault("empty-eager"));
        System.out.println("orElse empty = " + emptyEager);

        String emptyLazy = empty.orElseGet(
                () -> createDefault("empty-lazy"));
        System.out.println("orElseGet empty = " + emptyLazy);
    }
}
```

Compile and run:

```bash
javac EagerLazyDemo.java
java EagerLazyDemo
```

Exact stdout:

```text
compute eager
orElse present = saved
orElseGet present = saved
compute empty-eager
orElse empty = generated-empty-eager
compute empty-lazy
orElseGet empty = generated-empty-lazy
```

**Explanation in execution order:**

1. `present.orElse(createDefault("eager"))`: the JVM executes `createDefault` first, printing `compute eager`; then `orElse` receives the already-computed default string but returns `saved` because a value is present. The fallback was computed **unnecessarily**.
2. `present.orElseGet(() -> createDefault("lazy"))`: Java prepares a `Supplier`; the lambda body **does not run** because the Optional holds `saved`.
3. `empty.orElse(createDefault("empty-eager"))`: still evaluates the argument first; this time the fallback result is actually used.
4. `empty.orElseGet(() -> createDefault("empty-lazy"))`: only after finding the Optional is empty does `orElseGet` invoke `Supplier.get()` to produce the fallback.

Conclusion: **The return values** may be identical, but **the cost and side effects** of the two approaches can differ dramatically.

## 4. Why Is This a Java Rule, Not Just an Optional "Optimization"?

Consider the illustrative snippet:

```java
String fallback = queryRemoteService();
String value = optional.orElse(fallback);
```

*This is a snippet: `optional` and `queryRemoteService` must be defined in a real program.*

These two lines always call `queryRemoteService()` when execution reaches the first line, **regardless of whether Optional has a value**. Changing `orElse(fallback)` to `orElseGet(() -> fallback)` on the second line **cannot undo work already performed**.

To truly defer computation, move the work itself inside the supplier body:

```java
String value = optional.orElseGet(
        () -> queryRemoteService());
```

If no arguments need to be passed, use a method reference:

```java
String value = optional.orElseGet(
        MyService::queryRemoteService);
```

*Both snippets are illustrative syntax patterns; `MyService.queryRemoteService` must be a zero-argument static method returning a compatible type. For an instance method, `service::queryRemoteService` can be used.*

**Distinguish three things:**

- `queryRemoteService()` — **invokes immediately**, returning `T` to pass to `orElse`.
- `() -> queryRemoteService()` — **creates a Supplier**, while invoking the method inside the lambda body waits until `get()` executes.
- `queryRemoteService` — merely a method name, neither a valid `T` value nor a `Supplier<T>` for either API; proper lambda/method reference syntax is required.

Another detail: expressions that construct or capture objects **outside** the lambda body are still evaluated eagerly. For example:

```java
RemoteClient client = new RemoteClient(expensiveConfiguration());
String value = optional.orElseGet(client::loadDefault);
```

The pattern above still constructs `client` and calls `expensiveConfiguration()` upfront, even though `loadDefault()` runs only when the Optional is empty. To defer *all* fallback work, place the expensive part inside the supplier, considering client lifecycle management per your architecture.

## 5. When to Choose `orElse` vs. `orElseGet`?

**Prefer `orElse(...)`** when the default value already exists or is very cheap to create with no side effects:

```java
String label = optional.orElse("Unknown");
int retries = retryOptional.orElse(3);
String name = nameOptional.orElse(DEFAULT_NAME);
```

*These lines are snippets; Optional variables/constants must have compatible types. For primitive types, use `OptionalInt` which has `orElse(int)`.*

**Prefer `orElseGet(...)`** when the default value must be produced by expensive work or work with side effects:

```java
String profile = profileOptional.orElseGet(
        () -> loadFromDatabase(userId));

String rendered = responseOptional.orElseGet(
        () -> renderLargeTemplate());

String token = tokenOptional.orElseGet(
        tokenService::refreshToken);
```

*These are illustrative snippets; the functions, objects, and variables must be defined in the application.*

Examples of expensive work: database queries, HTTP calls, file reads, building large objects, generating random data, updating counters, logging, emitting events. In these scenarios, `orElse(expensiveOperation())` can cause **unnecessary load**, **unwanted side effects**, or **exceptions even when a value is already present**.

There is no need to replace every `orElse("literal")` with `orElseGet(() -> "literal")`. A lambda provides no meaningful benefit when the fallback is already a constant; use the clearer, more readable API.

## 6. Real-World Scenario: Cache With Fallback to an External System

Suppose an application stores display names in a cache. On a cache hit, there is no need to call the fallback data source. Save `CacheFallbackDemo.java`:

```java
import java.util.Map;
import java.util.Optional;

public class CacheFallbackDemo {
    private static final Map<String, String> CACHE =
            Map.of("42", "An");

    private static String loadRemote(String id) {
        System.out.println("remote lookup: " + id);
        return "Guest-" + id;
    }

    private static String displayName(String id) {
        return Optional.ofNullable(CACHE.get(id))
                .orElseGet(() -> loadRemote(id));
    }

    public static void main(String[] args) {
        System.out.println("user42 = " + displayName("42"));
        System.out.println("user99 = " + displayName("99"));
    }
}
```

```bash
javac CacheFallbackDemo.java
java CacheFallbackDemo
```

```text
user42 = An
remote lookup: 99
user99 = Guest-99
```

Explanation:

- `CACHE.get("42")` returns `"An"` → `Optional.ofNullable` creates a present Optional → `loadRemote("42")` is not called.
- `CACHE.get("99")` returns `null` → Optional is empty → `orElseGet` invokes the lambda just in time → prints the fallback lookup log and returns `Guest-99`.
- Had you written `orElse(loadRemote(id))`, `loadRemote("42")` would also have executed, even though its result `Guest-42` would then be discarded.

**Do not treat this cache example as a complete cache design.** `orElseGet` does not automatically store the fallback result back into the cache, does not handle retries/timeouts/circuit breaking, and does not guarantee that only one thread queries the fallback source for the same key. Those belong to the cache/service mechanism itself.

`Map.of` requires Java 9+; `Optional.ofNullable` and `orElseGet` themselves work on Java 8.

## 7. Cost Is Not the Only Issue: Side Effects and Exceptions

Consider a fallback method that can throw an exception. Save `ExceptionFallbackDemo.java`:

```java
import java.util.Optional;

public class ExceptionFallbackDemo {
    private static String riskyFallback() {
        System.out.println("fallback attempted");
        throw new IllegalStateException("remote unavailable");
    }

    public static void main(String[] args) {
        Optional<String> present = Optional.of("ready");

        try {
            System.out.println("eager = " +
                    present.orElse(riskyFallback()));
        } catch (IllegalStateException e) {
            System.out.println("orElse failed = " + e.getMessage());
        }

        String safe = present.orElseGet(
                ExceptionFallbackDemo::riskyFallback);
        System.out.println("orElseGet present = " + safe);

        try {
            Optional.<String>empty().orElseGet(
                    ExceptionFallbackDemo::riskyFallback);
        } catch (IllegalStateException e) {
            System.out.println("orElseGet empty failed = " +
                    e.getMessage());
        }
    }
}
```

```bash
javac ExceptionFallbackDemo.java
java ExceptionFallbackDemo
```

```text
fallback attempted
orElse failed = remote unavailable
orElseGet present = ready
fallback attempted
orElseGet empty failed = remote unavailable
```

Meaning:

- `present.orElse(riskyFallback())` **does not** return `ready`, because the fallback method threw an exception before the `orElse` call even started.
- `present.orElseGet(ExceptionFallbackDemo::riskyFallback)` returns `ready` without invoking the risky method.
- When the Optional is empty, the supplier is invoked; if it throws an exception, that exception propagates to the caller. `orElseGet` has no built-in error catching or retry mechanism.

For database writes, sending emails, emitting events, or updating metrics, `orElse`'s eager evaluation can trigger unintended actions. Choosing `orElseGet` does not eliminate side effects when the fallback is actually needed; it only avoids performing them **when a value is already present**.

## 8. The Supplier Does Not Cache Automatically: Each Empty Call Can Recompute

`orElseGet` provides **per-call lazy evaluation**, not memoization. Calling `orElseGet(factory)` multiple times on the same `Optional.empty()` can invoke the supplier **every time**, returning different values if the factory is stateful.

Save `SupplierReuseDemo.java`:

```java
import java.util.Optional;
import java.util.function.Supplier;

public class SupplierReuseDemo {
    private static int calls = 0;

    private static String create() {
        calls++;
        System.out.println("creating: " + calls);
        return "new-" + calls;
    }

    public static void main(String[] args) {
        Optional<String> present = Optional.of("hit");
        Optional<String> empty = Optional.empty();
        Supplier<String> factory = SupplierReuseDemo::create;

        System.out.println("present = " +
                present.orElseGet(factory));
        System.out.println("calls = " + calls);

        System.out.println("first = " +
                empty.orElseGet(factory));
        System.out.println("second = " +
                empty.orElseGet(factory));

        System.out.println("eager = " +
                present.orElse(factory.get()));
        System.out.println("calls = " + calls);
    }
}
```

```bash
javac SupplierReuseDemo.java
java SupplierReuseDemo
```

```text
present = hit
calls = 0
creating: 1
first = new-1
creating: 2
second = new-2
creating: 3
eager = hit
calls = 3
```

Two calls to `empty.orElseGet(factory)` create `new-1` and `new-2`. At `present.orElse(factory.get())`, `factory.get()` still runs, creating `new-3`, and then `orElse` discards the result and returns `hit`.

When you need to **cache a fallback once**, use a dedicated storage mechanism such as a keyed cache, an appropriate singleton, or compute once and save it after first use. Do not pick `orElseGet` thinking it guarantees "each user is loaded only once".

The demo uses a `static` variable solely to observe **sequential** behavior. In multithreaded applications, updating shared counters requires proper synchronization/atomic primitives; `orElseGet` does not make a supplier thread-safe on its own.

## 9. `null`, `Optional.empty()`, and Fallback Policy

`Optional.of(value)` requires `value` to be non-`null`. If an input value may be `null`, use `Optional.ofNullable(value)`:

```java
Optional<String> a = Optional.of("ok");
Optional<String> b = Optional.ofNullable(null); // empty
Optional<String> c = Optional.empty();
```

*These lines are snippets with `import java.util.Optional;`. `Optional.of(null)` throws `NullPointerException`.*

An important detail: even though Optional **never holds a present null value**, both fallback methods can still **return null** when the Optional is empty:

- `Optional.<String>empty().orElse(null)` → `null`.
- `Optional.<String>empty().orElseGet(() -> null)` → `null`.

Returning `null` is sometimes necessary to interoperate with a legacy API, but in new code a clearer policy is usually preferable: a meaningful default, handling the absent branch, or keeping `Optional`. Do not misunderstand `orElseGet` as a "null preventer".

Save `NullFallbackDemo.java`:

```java
import java.util.Optional;

public class NullFallbackDemo {
    public static void main(String[] args) {
        Optional<String> absent = Optional.ofNullable(null);
        Optional<String> present = Optional.of("ready");

        String fromElse = absent.orElse(null);
        String fromGet = absent.orElseGet(() -> null);

        System.out.println("absent = " + absent.isEmpty());
        System.out.println("orElseNull = " + (fromElse == null));
        System.out.println("orElseGetNull = " + (fromGet == null));
        System.out.println("present = " +
                present.orElseGet(() -> null));

        try {
            Optional.<String>empty().orElseGet(null);
        } catch (NullPointerException e) {
            System.out.println("null supplier rejected");
        }
    }
}
```

```bash
javac NullFallbackDemo.java
java NullFallbackDemo
```

```text
absent = true
orElseNull = true
orElseGetNull = true
present = ready
null supplier rejected
```

`Optional.isEmpty()` has been available since **Java 11**, so the program uses Java 17+. Regarding `orElseGet(null)`, the Javadoc specifies `NullPointerException` **when the Optional has no value** and the supplier is `null`; if the Optional has a value, the supplier need not be called. Still, **never intentionally pass a null supplier** to exploit that detail — that is unreadable and error-prone API usage. In normal code, always pass a valid supplier.

## 10. `map`, `filter`, Then `orElseGet`: Fallback Only After the Full Pipeline

Transformations on an Optional are applied only when the Optional has a value. `map(mapper)` can turn a `null` mapper result into an empty Optional; `filter(predicate)` can drop a value failing the condition. `orElseGet` then resolves the fallback **after the final result**.

Save `OptionalPipelineDemo.java`:

```java
import java.util.Optional;

public class OptionalPipelineDemo {
    record Account(String id, String nickname) {}

    private static Optional<Account> findAccount(String id) {
        return switch (id) {
            case "A" -> Optional.of(new Account("A", "An"));
            case "B" -> Optional.of(new Account("B", " "));
            default -> Optional.empty();
        };
    }

    private static String fallbackName(String id) {
        System.out.println("directory lookup: " + id);
        return "unknown-" + id;
    }

    private static String label(String id) {
        return findAccount(id)
                .map(Account::nickname)
                .filter(name -> !name.isBlank())
                .orElseGet(() -> fallbackName(id));
    }

    public static void main(String[] args) {
        System.out.println("A = " + label("A"));
        System.out.println("B = " + label("B"));
        System.out.println("C = " + label("C"));
    }
}
```

```bash
javac OptionalPipelineDemo.java
java OptionalPipelineDemo
```

```text
A = An
directory lookup: B
B = unknown-B
directory lookup: C
C = unknown-C
```

Here:

- `A` has an account and a valid nickname: the fallback does not run.
- `B` has an account, but its nickname is whitespace-only; `filter` removes it, turning the result into an empty Optional: the fallback runs.
- `C` has no account from the start: the fallback runs.

`record` and `switch expression` are standard features in Java 17; `String.isBlank()` has existed since Java 11. `Optional.map`, `filter`, and `orElseGet` are Java 8 APIs and remain in active use.

**Distinguish where the fallback is placed:** placing `orElseGet` after `filter` treats "value failed condition" as a missing-data case; if business rules require distinguishing "account does not exist" from "invalid nickname", do not collapse both into the same fallback—use a dedicated result model or exception.

## 11. `OptionalInt`, `OptionalLong`, and `OptionalDouble` Also Have Both Fallbacks

Besides `Optional<T>`, Java provides three specialized types to avoid boxing:

| Type | Eager fallback | Lazy fallback |
| --- | --- | --- |
| `OptionalInt` | `int orElse(int other)` | `int orElseGet(IntSupplier supplier)` |
| `OptionalLong` | `long orElse(long other)` | `long orElseGet(LongSupplier supplier)` |
| `OptionalDouble` | `double orElse(double other)` | `double orElseGet(DoubleSupplier supplier)` |

All three are current APIs. The evaluation-timing rule is **identical**: the value passed to `orElse(...)` is evaluated before the call; the supplier body of `orElseGet(...)` runs only when there is no value.

Save `PrimitiveFallbackDemo.java`:

```java
import java.util.OptionalDouble;
import java.util.OptionalInt;
import java.util.OptionalLong;

public class PrimitiveFallbackDemo {
    public static void main(String[] args) {
        int present = OptionalInt.of(7).orElseGet(() -> {
            System.out.println("int fallback not expected");
            return 99;
        });
        System.out.println("presentInt = " + present);

        int missing = OptionalInt.empty().orElseGet(() -> {
            System.out.println("compute int");
            return 99;
        });
        System.out.println("missingInt = " + missing);

        long missingLong = OptionalLong.empty()
                .orElseGet(() -> 100L);
        double presentDouble = OptionalDouble.of(1.25)
                .orElse(0.0);

        System.out.println("missingLong = " + missingLong);
        System.out.println("presentDouble = " + presentDouble);
    }
}
```

```bash
javac PrimitiveFallbackDemo.java
java PrimitiveFallbackDemo
```

```text
presentInt = 7
compute int
missingInt = 99
missingLong = 100
presentDouble = 1.25
```

`OptionalInt` commonly comes from `IntStream.findFirst()`, `min()`, `max()`; `OptionalDouble` can be the result of `DoubleStream.average()`. There is no need to box to `Optional<Integer>`/`Optional<Double>` just to retrieve a fallback. Choose the specialized supplier (`IntSupplier`/`LongSupplier`/`DoubleSupplier`) when working with primitive types.

## 12. Comparison With `or`, `orElseThrow`, and `ifPresentOrElse`

All of these remain present in modern JDKs, but they **return different results or perform different actions**:

| API | When to use | Result |
| --- | --- | --- |
| `orElse(T other)` | Cheap fallback already available, no side effects | `T` |
| `orElseGet(Supplier<T>)` | Need to compute `T` when absent | `T` |
| `or(Supplier<Optional<T>>)` | Want to try a second Optional source while **still keeping Optional** | `Optional<T>` |
| `orElseThrow()` | Missing value is an error case; throws `NoSuchElementException` | `T` or exception |
| `orElseThrow(Supplier<? extends X>)` | Create custom exception when missing | `T` or exception `X` |
| `ifPresentOrElse(Consumer<T>, Runnable)` | Need to execute actions for both branches, no return value needed | `void` |

Versions: `orElse`, `orElseGet`, and `orElseThrow(exceptionSupplier)` are from Java 8; `or`/`ifPresentOrElse` from Java 9; zero-argument `orElseThrow()` from Java 10. `Optional.get()` still exists, but the Javadoc recommends `orElseThrow()` as a clearer way to express that absence is an error.

Note: `or(...)` and `orElseGet(...)` are both **lazy**, yet `or`'s supplier must return a non-null `Optional`, whereas `orElseGet`'s supplier returns **a value of type `T`**.

Save `OptionalOrDemo.java`:

```java
import java.util.Optional;

public class OptionalOrDemo {
    private static Optional<String> remoteLookup() {
        System.out.println("load remote");
        return Optional.of("remote");
    }

    public static void main(String[] args) {
        Optional<String> present = Optional.of("cache");

        Optional<String> kept = present.or(
                OptionalOrDemo::remoteLookup);
        System.out.println("present = " + kept);

        Optional<String> fetched = Optional.<String>empty().or(
                OptionalOrDemo::remoteLookup);
        System.out.println("empty = " + fetched);

        String finalValue = Optional.<String>empty()
                .or(Optional::empty)
                .orElse("n/a");
        System.out.println("notFound = " + finalValue);
    }
}
```

```bash
javac OptionalOrDemo.java
java OptionalOrDemo
```

```text
present = Optional[cache]
load remote
empty = Optional[remote]
notFound = n/a
```

In `present.or(remoteLookup)`, the supplier does not run because `cache` is present. In `empty.or(remoteLookup)`, the supplier runs and produces another Optional. Only afterward does `orElse("n/a")` convert the Optional to a final string. Using `orElseGet(OptionalOrDemo::remoteLookup)` would fail type-checking: `remoteLookup` returns `Optional<String>`, not `String`.

### Should You Throw an Exception Inside a Fallback Supplier?

Syntactically, a lambda inside `orElseGet` can throw a runtime exception, but when business logic treats an empty Optional as an error, `orElseThrow(() -> new NotFoundException(...))` expresses the intent much more clearly. The exception is **constructed lazily** by the supplier—meaning no exception allocation cost occurs when a value is present. This differs from `orElse(createExceptionOrValue())` and makes code reviews easier to follow.

## 13. Common Code Review Mistakes

### 13.1. Using `orElse(expensive())` Even When Optional Has a Value

```java
// Wrong intent if you only want to query when absent.
String name = repository.findName(id)
        .orElse(remoteService.fetchName(id));
```

*Illustrative snippet; requires `repository` and `service` to be defined.*

`remoteService.fetchName(id)` runs during argument evaluation before `orElse` even sees the Optional, so it executes even when `findName(id)` already returned a present Optional.

Fix:

```java
String name = repository.findName(id)
        .orElseGet(() -> remoteService.fetchName(id));
```

### 13.2. Thinking Wrapping a Precomputed Variable in a Lambda Makes It Lazy

```java
String precomputed = remoteService.fetchName(id);
String name = result.orElseGet(() -> precomputed);
```

This still queries eagerly on the first line. The `Supplier` only defers **returning an already-computed variable**; it cannot defer an expression that has already executed.

### 13.3. Passing the Wrong Argument Shape

```java
// orElseGet requires a Supplier, not a direct value:
// result.orElseGet("Unknown");

// orElse requires a value T, not a Supplier<T>:
// result.orElse(() -> "Unknown");
```

The wrong lines are **commented out** only to illustrate compile errors. Correct forms:

```java
result.orElse("Unknown");
result.orElseGet(() -> "Unknown");
```

If `result` is `Optional<String>`, both expressions above return `String`; for an already-available constant, `orElse("Unknown")` is normally chosen.

### 13.4. Assuming `orElseGet` Caches Data Automatically

The supplier can run every time the Optional is empty and you call `orElseGet`. If the fallback is an expensive call, consider a cache or saving the result once obtained. Never write tests relying on the assumption that the supplier runs only once across all `orElseGet` calls.

### 13.5. Assuming `orElseGet` Prevents Exceptions or `null`

If the supplier throws an exception, that exception propagates; if the supplier returns null, the result can be null. If the supplier is null and the Optional is empty, `orElseGet(null)` throws `NullPointerException`. `Optional.empty()` models absence inside the container, without forcing every unwrapped value to be non-null.

### 13.6. Using Side Effects to Decide Branching

`orElseGet` is designed for lazily computable fallbacks, which does not mean you should place uncontrolled database updates inside the lambda. For any side effects, consider transaction, idempotency, retry, and concurrency rules at the service layer.

### 13.7. Turning Optional Into Null Too Early

`optional.orElse(null)` may be valid when integrating with a legacy API, yet it forfeits the benefits of modeling "data present/absent". If subsequent steps still work with Optional, prefer `map`/`flatMap`/`filter`, or `or(...)` when a fallback source returns an Optional.

### 13.8. Comparing Speed Based on an Uncontrolled Benchmark

Never claim `orElseGet` is always faster than `orElse`. When the fallback is merely a constant, `orElse` is simpler and usually more appropriate. For expensive fallbacks, actual efficiency depends on the presence hit rate, fallback cost, and runtime environment. If performance matters, use disciplined measurement (such as JMH) on a representative workload rather than guessing from syntax alone.

## 14. Mini Lab: Predicting Logs and Results

**Exercise 1.** You have `Optional.of("cached")` and a method `generate()` that logs and returns `"fresh"`. Between `orElse(generate())` and `orElseGet(() -> generate())`, which one logs even when the Optional already holds a value? Explain method-call order in Java.

**Exercise 2.** On `Optional.<String>empty()`, you call `orElseGet(factory)` twice where `factory` counts invocations. Is it guaranteed to run only once? Why?

**Exercise 3.** A cache contains key `"p1"`, not `"p2"`. Query the fallback source only for `"p2"`. Write code using `Optional.ofNullable(...)` and `orElseGet(...)`. Compare with using `orElse(...)`.

**Exercise 4.** Why does `Optional.<String>empty().orElse(null)` not throw an exception, yet using its result without a null check can fail downstream? When does `orElseThrow(...)` express business logic better?

Runnable solution, save `OptionalExercise.java`:

```java
import java.util.Map;
import java.util.Optional;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Supplier;

public class OptionalExercise {
    public static void main(String[] args) {
        Map<String, String> cache = Map.of("p1", "paid");
        AtomicInteger calls = new AtomicInteger();

        Supplier<String> fallback = () -> {
            int n = calls.incrementAndGet();
            System.out.println("fallback call " + n);
            return "default-" + n;
        };

        String first = Optional.ofNullable(cache.get("p1"))
                .orElseGet(fallback);
        String second = Optional.ofNullable(cache.get("p2"))
                .orElseGet(fallback);
        String constant = Optional.of("ok").orElse("n/a");

        System.out.println("first = " + first);
        System.out.println("second = " + second);
        System.out.println("constant = " + constant);
        System.out.println("calls = " + calls.get());
    }
}
```

```bash
javac OptionalExercise.java
java OptionalExercise
```

```text
fallback call 1
first = paid
second = default-1
constant = ok
calls = 1
```

Solution notes — Exercise 1: `orElse(generate())` logs because Java must evaluate the argument before entering the method; `orElseGet(() -> generate())` does not log when the Optional already has a value. Exercise 2: no, each `orElseGet` call on an empty Optional invokes the supplier that time; `Optional` does not memoize. Exercise 3: the solution demonstrates querying the fallback exactly once for the missing key. Exercise 4: `orElse(null)` allows a null fallback representation, giving no protection to downstream consumers; if "missing data" must be treated as an error, use `orElseThrow(...)`.

## 15. Short Checklist Before Committing

1. Do I want an **already-available** default value or one **computed only when needed**?
2. If using `orElse(expensive())`, is redundant work happening even when Optional has a value?
3. If using `orElseGet`, is the expensive work genuinely **inside the supplier body**, rather than executed before creating the supplier?
4. Does the fallback perform I/O, mutate state, write logs, throw exceptions, or return null?
5. Can the data source return null? Did I use `ofNullable` where appropriate?
6. Do I need to **keep the Optional** to combine with another source via `or`, or **unwrap to T**?
7. If an empty Optional is a business error, should I use `orElseThrow` rather than a default value?
8. If the fallback is invoked multiple times, do I need caching, atomicity, or idempotency?
9. Does the code need to run on Java 8 or Java 17+? Did I distinguish `orElseGet` (Java 8) from `or` (Java 9) and `isEmpty` (Java 11)?

## 16. Official API Documentation Still Valid

- Oracle Java SE 26, `Optional<T>`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Optional.html
- Oracle Java SE 26, `Supplier<T>`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/function/Supplier.html
- Oracle Java SE 26, `OptionalInt`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/OptionalInt.html
- Oracle Java SE 26, `OptionalLong`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/OptionalLong.html
- Oracle Java SE 26, `OptionalDouble`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/OptionalDouble.html

**Key takeaway:** `orElse(value)` takes an **already-evaluated value**, whereas `orElseGet(supplier)` takes **a way to produce a value** and invokes the supplier only when the Optional is empty. When the fallback is a constant or cheap value, `orElse` is usually clearer; when the fallback involves computation, I/O, or side effects, `orElseGet` avoids unnecessary work and makes code intent explicit.