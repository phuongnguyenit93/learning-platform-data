# Supplier for Providing Values or Deferring Computations

In Java, sometimes we need **a value** right away, while in other cases we need **a way to produce a value when it is actually required**. For example: reading a configuration file only if no preloaded configuration exists; computing a fallback only if the primary value is absent; creating a fresh object per request; or generating elements one by one in a data stream.

The `Supplier<T>` functional interface expresses this idea through a zero-argument call: `get(): T`. We can pass a lambda or method reference into an API to **supply a value-producing behavior** rather than passing an already-computed value directly. However, `Supplier` **does not guarantee a pure function, does not automatically cache results, and does not run asynchronously on its own**. Those properties depend on the function provided and the mechanism consuming it.

This lesson belongs to the **Java Functional Interfaces** chapter of the **FUNCTIONAL_PROGRAMMING** module. It connects lambdas, higher-order functions, composition, immutability, lazy evaluation, and side-effect boundaries. The goal is to use `Supplier` properly when deferring computation or supplying values on demand, while knowing when `Function`, `Callable`, `Optional`, `CompletableFuture`, or a clearer effect model is needed.

## 1. What Is `Supplier`?

`java.util.function.Supplier<T>` is a **functional interface** with a single abstract method:

~~~java
@FunctionalInterface
public interface Supplier<T> {
    T get();
}
~~~

This is the shape of the standard interface: `get()` **takes no arguments** and returns a value of type `T`. When using it, import the standard interface directly:

~~~java
import java.util.function.Supplier;

Supplier<String> greeting = () -> "Hello";
Supplier<Integer> answer = () -> 42;

System.out.println(greeting.get()); // "Hello"
System.out.println(answer.get());   // 42
~~~

Conceptually, we can view `Supplier<T>` as the function:

\[
\operatorname{Supplier}(T) \simeq \mathrm{Unit}\rightarrow T.
\]

`Unit` denotes an input carrying no new information. The computation may still **read external state** or perform I/O, because the `() -> T` signature does not by itself state what the result depends on.

| Characteristic | Meaning |
| --- | --- |
| Generic type | `Supplier<T>` |
| Single abstract method (SAM) | `T get()` |
| Parameter count | `0` |
| Return type | `T` |
| How to pass | Lambda `() -> expression`, method reference `Type::factory` |
| Invocation call | `supplier.get()` |
| Checked exceptions in SAM signature | None declared |
| Automatically caches result after first call | No |
| Automatically guarantees purity | No |

The fundamental difference between `T` and `Supplier<T>`: `T` is **a value**, whereas `Supplier<T>` is **an invocation that can be performed to obtain a value**.

## 2. Creating a `Supplier` with Lambdas and Method References

Lambdas work well when there is an expression to evaluate:

~~~java
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.function.Supplier;

Supplier<String> fixed = () -> "READY";
Supplier<Instant> now = () -> Instant.now();
Supplier<List<String>> newList = () -> new ArrayList<>();

System.out.println(fixed.get());      // "READY"
System.out.println(newList.get());    // A new ArrayList.
~~~

You can use a **method reference** when a method or constructor matches the SAM:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Supplier;

Supplier<List<String>> listFactory = ArrayList::new;
Supplier<Long> nanoTime = System::nanoTime;
~~~

`ArrayList::new` supplies a new list each time `get()` is called. `System::nanoTime` returns a value depending on when it is called. Both match `Supplier` type-wise even though their **semantics differ greatly**.

### How Java Knows the Lambda's Type

Java uses **target typing**: the target type `Supplier<String>` tells the compiler the lambda must take zero arguments and return `String`. For example:

~~~java
Supplier<String> word = () -> "hello";

// TYPE MISMATCH: Supplier takes no arguments.
// Supplier<String> invalid = x -> x.toString();
~~~

Because `Supplier` is a functional interface, we can also pass a lambda directly into a method parameter:

~~~java
static <T> T obtain(Supplier<T> source) {
    return source.get();
}

String value = obtain(() -> "Supplied value");
~~~

`obtain` is a **higher-order function** because it accepts a behavior in the form of `Supplier<T>`; `obtain` itself decides when to call that behavior.

## 3. Precomputed Values vs Deferred Computations

Consider an expensive computation:

~~~java
static String expensiveReport() {
    System.out.println("Computing report...");
    return "Complete report";
}
~~~

If called immediately and stored:

~~~java
String eager = expensiveReport();
// "Computing report..." is printed immediately.
~~~

The expression was already evaluated at variable assignment. Replaced with a lambda:

~~~java
Supplier<String> deferred = () -> expensiveReport();

// expensiveReport is not executed when creating the lambda.
String report = deferred.get();
// Only when get() is called does it print "Computing report...".
~~~

Timing diagram:

~~~text
Passing a value:
  expensiveReport() ----> String ----> consumer
  [computed eagerly]

Passing a Supplier:
  () -> expensiveReport() ----> Supplier<String>
                                   |
                                   | get()
                                   v
                            expensiveReport()
                            [computed on demand]
~~~

This style of deferral is often called a **thunk**: a computation wrapped in a zero-argument function.

**Note on pre-evaluating outside the lambda:** only the lambda body is deferred. If a value is computed beforehand and then captured in a closure, the cost has already occurred:

~~~java
String precomputed = expensiveReport(); // Runs immediately.
Supplier<String> snapshot = () -> precomputed;

// snapshot.get() merely returns the already-computed value.
// expensiveReport will NOT automatically re-run on get().
~~~

Therefore, when genuine deferral is desired, place the computation to be deferred **inside the lambda body**.

### `Supplier` Does Not Decide on Its Own When It Is Invoked

Creating a lambda does not execute its body, yet **the API receiving the `Supplier`** has the authority to call `get()` immediately, call it multiple times, call it later, or never call it. Do not assume every API with a `Supplier<T>` parameter is lazy in the same sense.

## 4. Business Example: Calculate Shipping Fee Only If Cart Has Items

Suppose the system should look up a shipping fee only when a cart contains items. Passing an **already-computed fee value** incurs the cost even when the cart is empty:

~~~java
static int totalEager(int items, int shippingFee) {
    if (items == 0) return 0;
    return Math.addExact(
            Math.multiplyExact(items, 10_000),
            shippingFee
    );
}

// lookupShippingFee() runs before totalEager is called.
// int total = totalEager(0, lookupShippingFee());
~~~

We can pass a `Supplier<Integer>` so the method itself decides whether the fee needs to be computed:

~~~java
import java.util.function.Supplier;

static int totalLazy(
        int items,
        Supplier<Integer> shippingFee
) {
    if (items < 0) {
        throw new IllegalArgumentException("items must be non-negative");
    }

    if (items == 0) return 0;

    int price = Math.multiplyExact(items, 10_000);
    return Math.addExact(price, shippingFee.get());
}
~~~

Illustrative usage:

~~~java
Supplier<Integer> fee = () -> {
    System.out.println("Looking up fee schedule");
    return 25_000;
};

System.out.println(totalLazy(0, fee)); // 0; does not look up fee.
System.out.println(totalLazy(2, fee)); // 45000; looks up fee once.
~~~

The benefit here does not come from any special capability of `Integer`, but from **moving the decision of when to compute the fee into `totalLazy`**.

In real systems, money and overflow limits require appropriate models such as integer minor currency units, `long`, or `BigDecimal`; the example uses `int` and `Math.*Exact` to highlight preconditions and detect overflow. Network-fetched fees can also fail and require a dedicated error-handling policy.

## 5. `Optional.orElse` and `Optional.orElseGet`: Evaluation Difference

One of the most practical uses of `Supplier` is computing a fallback value for `Optional<T>`.

~~~java
import java.util.Optional;

static String buildFallbackName() {
    System.out.println("Building default name...");
    return "Guest";
}

Optional<String> present = Optional.of("Lan");
~~~

With `orElse`, the argument passed in is **evaluated by Java before the method is invoked**, regardless of whether `Optional` holds a value:

~~~java
String first = present.orElse(buildFallbackName());

// Prints "Building default name..." even though first is still "Lan".
~~~

With `orElseGet`, we pass **behavior that can be invoked later**:

~~~java
String second = present.orElseGet(() -> buildFallbackName());

// Prints nothing; second is "Lan".
~~~

When `Optional` is empty:

~~~java
Optional<String> missing = Optional.empty();

String third = missing.orElseGet(() -> buildFallbackName());
// Only now does buildFallbackName() run.
// third is "Guest".
~~~

| API | Argument | When `Optional` has a value | When empty |
| --- | --- | --- | --- |
| `orElse(T fallback)` | Value `T` | Returns primary value; argument expression was already evaluated | Returns fallback |
| `orElseGet(Supplier<? extends T>)` | Function producing `T` | Does not call `get()` | Calls `get()` to obtain fallback |

**Why does this matter?** If the fallback is a database call, config read, UUID generation, or expensive computation, `orElse` can cause unnecessary cost or side effects. On the other hand, if the fallback is a cheap constant, `orElse("Guest")` is clearer.

A common mistake:

~~~java
// Expensive computation runs upfront, even when present has a value.
// String name = present.orElse(expensiveLookup());

// Runs only when present is empty:
// String name = present.orElseGet(() -> expensiveLookup());
~~~

Despite similar names, the two methods have **different argument-evaluation semantics**.

### `orElseThrow` and Error-Creating Suppliers

Another API is `Optional.orElseThrow`, which takes a `Supplier` to create an exception **if and only if the value is absent**:

~~~java
import java.util.NoSuchElementException;

String name = present.orElseThrow(
        () -> new NoSuchElementException("Name missing")
);
~~~

If `present` has a value, the exception-creating supplier is not called. If empty, a new exception is created and thrown. Here `Supplier` does not "supply normal data," but supplies an **exception object** only at the moment needed.

## 6. `Objects.requireNonNullElseGet`: Deferring When a Value Is Null

Java also provides `Objects.requireNonNullElseGet(value, supplier)` (Java 9 and above):

~~~java
import java.util.Objects;

String configured = "ACTIVE";

String status = Objects.requireNonNullElseGet(
        configured,
        () -> "DEFAULT"
);

System.out.println(status); // "ACTIVE"
~~~

If `configured` is non-null, the supplier does not need to run. If `configured == null`, the supplier is invoked to provide the fallback value.

Unlike some APIs that accept a `null` fallback, **`Objects.requireNonNullElseGet` requires the final result to be non-null**: if the supplier returns `null`, the method can throw `NullPointerException`. If the supplier reference itself is null and the fallback branch needs it, an error also occurs.

Do not use `Objects.requireNonNullElseGet` to hide a business error that must be reported. It makes sense when the system genuinely has a **non-null default value**.

## 7. `Supplier` in `Stream.generate`: On-Demand Data Sources

`Stream.generate(supplier)` creates a **potentially unbounded** stream whose elements are obtained from `supplier.get()` as the pipeline requests them.

~~~java
import java.util.List;
import java.util.stream.Stream;

List<String> labels = Stream
        .generate(() -> "OK")
        .limit(4)
        .toList();

System.out.println(labels); // [OK, OK, OK, OK]
~~~

This pattern suits a source that needs no input per value generation. Keep these details in mind:

- `Stream.generate` is an **element-generating stream source**, not an automatic cache.
- Without `limit` or an appropriate finite short-circuiting termination, a pipeline consuming the whole stream may **fail to terminate**.
- Streams use **lazy evaluation**; elements are typically generated when a terminal operation demands them.
- The supplier can return the same value, create a new object, or perform side effects depending on its body.
- With parallel streams, do not assume a stateful supplier will be called sequentially or in a predictable order.

Example creating a new object each time:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Stream;

List<List<String>> batches = Stream.<List<String>>generate(ArrayList::new)
        .limit(3)
        .toList();

System.out.println(batches.size()); // 3
System.out.println(batches.get(0) == batches.get(1)); // false
~~~

Each `get()` of `ArrayList::new` returns a fresh `ArrayList`. Do not replace it with a single pre-created `ArrayList` if each element needs its own state.

### Be Careful with Side-Effecting Sources

~~~java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.stream.Stream;

AtomicInteger counter = new AtomicInteger();

var ids = Stream
        .generate(counter::incrementAndGet)
        .limit(3)
        .toList();

// For this sequential stream, the result is typically [1, 2, 3].
~~~

Here the `Supplier` has a side effect: mutating `AtomicInteger`. We no longer have a pure data source. In parallel pipelines or pipelines using short-circuiting operations, do not write business logic that depends on how many times the supplier is invoked or the exact ordering of side effects beyond what the API guarantees.

If you need a sequence where each element depends on the previous one (`n -> n + 1`), `Stream.iterate` expresses the intent more naturally than `Stream.generate` with an external counter.

## 8. `Supplier` as a Factory: Providing Fresh Objects on Demand

Beyond lazy computation, `Supplier` is also used as a **zero-argument factory**. For instance, a system needs a fresh buffer for each task:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Supplier;

static <T> List<T> collectTwo(
        T first,
        T second,
        Supplier<List<T>> factory
) {
    List<T> result = factory.get();
    result.add(first);
    result.add(second);
    return result;
}

List<String> names = collectTwo(
        "Lan",
        "Minh",
        ArrayList::new
);
~~~

`collectTwo` does not need to know the concrete list class. `factory` provides a writable instance per call, while the method decides how to populate it.

**Contract requirement:** the factory must return a non-null, mutable list dedicated to that invocation. If the factory returns the same shared list, the method can leak state across calls:

~~~java
List<String> shared = new ArrayList<>();

Supplier<List<String>> unsafeFactory = () -> shared;

// Every collectTwo(..., unsafeFactory) adds to
// the same list, no longer isolating results.
~~~

Although `Supplier<List<String>>` is type-correct, it **does not guarantee creating a new object**. That is a **behavioral** requirement that must be documented, tested, or guaranteed by another API.

### `Supplier` in Dependency Injection

A factory can be passed into a class that needs to create objects on demand:

~~~java
import java.util.Objects;
import java.util.function.Supplier;

interface Session {
    String id();
}

final class SessionService {
    private final Supplier<Session> sessionFactory;

    SessionService(Supplier<Session> sessionFactory) {
        this.sessionFactory = Objects.requireNonNull(sessionFactory);
    }

    String openSession() {
        Session session = sessionFactory.get();
        return session.id();
    }
}
~~~

`SessionService` receives a capability to supply a `Session` instead of hardcoding instantiation itself. This is **functional dependency injection** at a small scale.

In practice, if `Session` holds a network connection or closeable resource, `Supplier<Session>` alone does not state who is responsible for releasing the resource. A lifecycle contract or an acquire/use/release abstraction is needed.

## 9. `Supplier` Does Not Mean a Pure Function

Purity is judged by behavior, not by interface name. The following two suppliers have the same type yet different semantics:

~~~java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Supplier;

Supplier<Integer> pureValue = () -> 7;

AtomicInteger counter = new AtomicInteger();
Supplier<Integer> impureCounter = counter::incrementAndGet;

System.out.println(pureValue.get());    // 7
System.out.println(pureValue.get());    // 7

System.out.println(impureCounter.get()); // 1
System.out.println(impureCounter.get()); // 2
~~~

`pureValue` is stable and causes no observable side effects; `impureCounter` mutates shared state. Nothing in `Supplier<Integer>` lets the compiler distinguish the two cases.

Another supplier returning the current time:

~~~java
import java.time.Instant;
import java.util.function.Supplier;

Supplier<Instant> currentTime = Instant::now;
~~~

It might not mutate any application-managed object, yet its result **depends on the system clock**, so it is not a pure computation in the sense of "same inputs always produce the same value."

### Local Mutation Is Not Always an Outwardly Leaking Side Effect

~~~java
Supplier<List<Integer>> squares = () -> {
    List<Integer> result = new java.util.ArrayList<>();
    for (int n = 1; n <= 3; n++) {
        result.add(n * n);
    }
    return List.copyOf(result);
};
~~~

This supplier uses a mutable list **only within the call**, then returns an unmodifiable snapshot. Without hidden dependencies or shared mutation, the result can be treated as value-pure.

Conversely, a supplier returning a direct reference to a shared mutable object can create issues even if `get()` itself does not mutate the object. Callers can still mutate state observed by other calls.

## 10. Calling `get()` Multiple Times: Deferral Differs from Memoization

This is a common confusion: **lazy** does not automatically mean **memoized**.

~~~java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Supplier;

AtomicInteger calls = new AtomicInteger();

Supplier<Integer> expensive = () -> {
    int count = calls.incrementAndGet();
    System.out.println("Computation #" + count);
    return 100;
};

int first = expensive.get();  // Computation #1.
int second = expensive.get(); // Computation #2.
~~~

Every call to `get()` re-evaluates the function body unless **the supplier itself or a wrapper implements an explicit caching policy**.

Concepts to separate:

| Model | When is it computed? | Recomputed on multiple calls? |
| --- | --- | --- |
| Precomputed value | Before passing | No; already a value |
| Regular `Supplier<T>` | When `get()` is called | Potentially yes, typically on every call |
| Memoized Supplier | On first successful `get()` | Typically no once stored |
| Cache with TTL / invalidation | Per cache policy | Can recompute upon expiration |
| Started `CompletableFuture<T>` | At stage creation/scheduling | Awaiting again does not typically restart the underlying task |

**Memoization** is an additional policy. It fits computations whose results can be reused, but can be wrong for time-varying data or factories that must return a fresh object each time.

## 11. Implementing a Memoized `Supplier` Intentionally

If you need compute-once and reuse-result behavior, you can write a simple wrapper. The Java example below uses `synchronized` to prevent two threads from both running initialization concurrently:

~~~java
import java.util.Objects;
import java.util.function.Supplier;

final class MemoizedSupplier<T> implements Supplier<T> {
    private final Supplier<? extends T> source;
    private boolean initialized = false;
    private T cached;

    MemoizedSupplier(Supplier<? extends T> source) {
        this.source = Objects.requireNonNull(source);
    }

    @Override
    public synchronized T get() {
        if (!initialized) {
            T computed = source.get();
            cached = computed;
            initialized = true;
        }
        return cached;
    }
}
~~~

Usage:

~~~java
import java.util.concurrent.atomic.AtomicInteger;

AtomicInteger calls = new AtomicInteger();

Supplier<String> raw = () -> {
    calls.incrementAndGet();
    return "Configuration";
};

Supplier<String> cached = new MemoizedSupplier<>(raw);

System.out.println(cached.get()); // "Configuration"
System.out.println(cached.get()); // "Configuration"
System.out.println(calls.get());  // 1
~~~

Characteristics and limitations of this illustrative implementation:

- After one successful `get()`, the result is stored. `cached` may be `null` because the `initialized` flag separates "computed" state from the value.
- If `source.get()` throws an exception, `initialized` is not set to `true`; a subsequent call may **retry the computation**. This is a do-not-cache-failures policy.
- `synchronized` ensures calls through this wrapper do not execute initialization concurrently, at the cost of locking. Note that a supplier that blocks for a long time or recursively calls back into the wrapper can cause design/deadlock issues.
- Caching the result **does not make the cached object immutable**. If it is an `ArrayList` or mutable structure, subsequent calls receive the same reference.
- Memoization has no refresh, TTL, I/O cancellation, or resource-release mechanism; do not use it to cache data that must refresh automatically without a concrete policy.

Do not apply this wrapper to a factory whose contract is "create a fresh object each time," as it breaks the factory's semantics.

## 12. `Supplier` and Concurrency: Invocation Timing Remains a Runtime Decision

When a `Supplier` is shared across threads, the `get()` API does not guarantee thread safety on its own. A pure supplier over immutable data is usually easier to share; a supplier updating mutable state needs appropriate synchronization.

~~~java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Supplier;

AtomicInteger nextId = new AtomicInteger();
Supplier<Integer> ids = nextId::incrementAndGet;
~~~

`AtomicInteger` guarantees that the increment itself is atomic; however, that does not make the surrounding application linearizable or ensure other side effects execute exactly once.

In systems with retries or re-invoked callbacks, a supplier that generates codes, sends emails, writes to a database, or charges payments **must not rely on an assumption that "`get` is called only once"** unless the caller explicitly commits to that guarantee.

### `ThreadLocal.withInitial` as an Example of a Per-Thread Factory

~~~java
import java.util.concurrent.atomic.AtomicInteger;

AtomicInteger factoryCalls = new AtomicInteger();

ThreadLocal<StringBuilder> local =
        ThreadLocal.withInitial(() -> {
            factoryCalls.incrementAndGet();
            return new StringBuilder();
        });
~~~

`Supplier` is used to create an initial value **for each thread when needed**. That differs from a `Supplier` returning a single application-wide value. Because thread-pool environments can retain `ThreadLocal` values for a long time, production code also needs a `remove()` strategy and lifecycle management; the example only illustrates how the library decides when to invoke the factory.

## 13. Checked Exceptions: Limitations of `Supplier.get()`

`Supplier<T>.get()` **does not declare any checked exceptions**. Thus, a lambda directly calling an API that throws `IOException` generally fails to compile when the target is `Supplier<String>`.

~~~java
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.function.Supplier;

Path path = Path.of("settings.txt");

// DOES NOT COMPILE:
// Supplier<String> text = () -> Files.readString(path);
~~~

One option is to catch and wrap the error:

~~~java
import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.function.Supplier;

static Supplier<String> deferredRead(Path path) {
    return () -> {
        try {
            return Files.readString(path);
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
    };
}
~~~

`deferredRead(path)` **creates a description for reading content** without reading the file yet. `get()` actually performs the read; on failure, `UncheckedIOException` carries the `IOException` cause.

This **does not eliminate the error**; it only changes the propagation channel. If the application needs to handle errors as data, you can use `Supplier<Result<T,E>>` with an appropriate `Result` type, or define `ThrowingSupplier<T,E extends Exception>` with signature `get() throws E`:

~~~java
@FunctionalInterface
interface ThrowingSupplier<T, E extends Exception> {
    T get() throws E;
}
~~~

Example:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

ThrowingSupplier<String, IOException> text =
        () -> Files.readString(Path.of("settings.txt"));
~~~

A custom `ThrowingSupplier` interface cannot directly substitute for `Supplier` in standard APIs like `Optional.orElseGet` or `CompletableFuture.supplyAsync`; an adapter or error-handling decision at the boundary is needed.

**Do not** catch every `Exception` and return `null` just to "make Supplier work": that lumps together empty files, missing files, permission errors, and infrastructure failures into a single state that loses information.

## 14. `Supplier` Does Not Run Asynchronously on Its Own

Another misconception: deferring evaluation **does not mean running on another thread**.

~~~java
import java.util.function.Supplier;

Supplier<String> compute = () -> expensiveReport();

// get() invokes compute directly on the calling thread.
// String value = compute.get();
~~~

To schedule asynchronously, `CompletableFuture`'s API can take a `Supplier`:

~~~java
import java.util.concurrent.CompletableFuture;

CompletableFuture<String> future =
        CompletableFuture.supplyAsync(() -> expensiveReport());

// supplyAsync schedules the work when invoked.
// join() waits for the result (or throws completion failure).
String result = future.join();
~~~

The meaning of the two lines below differs:

~~~java
Supplier<String> delayed = () -> expensiveReport();
CompletableFuture<String> started =
        CompletableFuture.supplyAsync(delayed);
~~~

`delayed` on its own is just a function. When passed to `supplyAsync`, `CompletableFuture`'s machinery schedules execution of the supplier immediately rather than waiting until `started.join()` is called.

For I/O tasks, using an appropriate executor, timeouts, cancellation, avoiding thread starvation, and resource management are additional decisions. `CompletableFuture` does not turn a side-effecting supplier into a pure one, nor does it guarantee that every underlying task can be safely cancelled.

## 15. Composing `Supplier` with `map` and Higher-Order Functions

`Supplier<T>` only has `get()`, yet we can write **combinators** to compose behavior. For example, a `mapSupplier` operation:

~~~java
import java.util.function.Function;
import java.util.function.Supplier;

static <A, B> Supplier<B> mapSupplier(
        Supplier<A> source,
        Function<? super A, ? extends B> transform
) {
    return () -> transform.apply(source.get());
}
~~~

Usage:

~~~java
Supplier<Integer> rawCount = () -> 7;
Supplier<String> label = mapSupplier(
        rawCount,
        n -> "Quantity: " + n
);

System.out.println(label.get()); // "Quantity: 7"
~~~

`mapSupplier` returns a new supplier: **it does not call `source.get()` when building the chain**. When `label.get()` is invoked, it fetches the value and applies `transform`.

You can compose a step where the second step produces **another `Supplier`**:

~~~java
import java.util.function.Function;
import java.util.function.Supplier;

static <A, B> Supplier<B> flatMapSupplier(
        Supplier<A> first,
        Function<? super A, ? extends Supplier<B>> next
) {
    return () -> next.apply(first.get()).get();
}
~~~

Example:

~~~java
Supplier<Integer> selectRegion = () -> 2;

Supplier<String> regionName = flatMapSupplier(
        selectRegion,
        region -> () -> region == 2 ? "South" : "Other region"
);

System.out.println(regionName.get()); // "South"
~~~

This reflects the same intuition as `map` and `flatMap`: a regular transformation or a step **depending on the previous value**. However, the signatures alone only allow composition; to claim a lawful Monad, you must also define `pure` and an equivalence relation, then account for side effects and evaluation counts when transforming expressions.

### Combining Two Independent Sources

~~~java
import java.util.function.BiFunction;
import java.util.function.Supplier;

static <A, B, C> Supplier<C> lift2Supplier(
        Supplier<A> left,
        Supplier<B> right,
        BiFunction<A, B, C> combine
) {
    return () -> combine.apply(left.get(), right.get());
}

Supplier<Integer> base = () -> 100;
Supplier<Integer> fee = () -> 20;

Supplier<Integer> total = lift2Supplier(base, fee, Integer::sum);
System.out.println(total.get()); // 120
~~~

Both sources are **determined upfront**, and `combine` does not need to pick the second source based on the first source's result. Even so, the `lift2Supplier` implementation above evaluates `left.get()` **before** `right.get()` per Java's expression evaluation order and **does not run in parallel**. If sources perform I/O, side-effect order must be considered.

## 16. Choosing the Right Interface: `Supplier`, `Function`, `Consumer`, `Callable`, or `Runnable`?

All these functional interfaces help pass behavior, yet their contracts differ:

| Interface | Abstract method | When to use |
| --- | --- | --- |
| `Supplier<T>` | `T get()` | Supplying `T` without parameters |
| `Function<A,B>` | `B apply(A)` | Transforming one input into one output |
| `Predicate<A>` | `boolean test(A)` | Checking a condition on an input |
| `Consumer<A>` | `void accept(A)` | Consuming an input, returning no value |
| `Runnable` | `void run()` | Zero-argument work, returning no value |
| `Callable<T>` | `T call() throws Exception` | Zero-argument work returning `T` and allowing checked exceptions |
| Custom `ThrowingSupplier<T,E>` | `T get() throws E` | Supplying `T` with a specific checked error contract |

Choices depend on **the behavior the API needs**:

- If the function needs input data to compute, `Function<A,B>` is clearer than wrapping inputs inside a `Supplier<B>` everywhere.
- If you only need an action with no result, use `Runnable` rather than `Supplier<Void>` returning `null` by convention.
- If you need to return a result and declare checked exceptions, `Callable<T>` or `ThrowingSupplier` fits better than `Supplier<T>`.
- If the computation is asynchronous, pick an **orchestration model** like `CompletableFuture` rather than assuming `Supplier` alone makes it async.

There is no need to invent new abstractions for every API; standard interfaces suffice in many cases.

## 17. Designing Side-Effect Boundaries with `Supplier`

Consider a business task building a greeting from configuration. A hard-to-test style might mix reading a file with string processing:

~~~java
// Not recommended sketch:
// String greet() throws IOException {
//     return "Hello " + Files.readString(Path.of("name.txt"));
// }
~~~

We can separate the pure transformation from the data source:

~~~java
import java.util.function.Supplier;

static String greetingFor(String name) {
    return "Hello " + name.trim();
}

static String greetFrom(Supplier<String> nameSource) {
    return greetingFor(nameSource.get());
}
~~~

When testing the business logic, pass a pure supplier:

~~~java
String testGreeting = greetFrom(() -> " Lan ");
System.out.println(testGreeting); // "Hello Lan"
~~~

In production, the I/O layer can build a supplier that reads configuration per the system's error policy:

~~~java
// Supplier<String> fromConfig = deferredRead(Path.of("name.txt"));
// String greeting = greetFrom(fromConfig);
~~~

The strength is that **`greetingFor` knows nothing about I/O**, while `greetFrom` is an orchestration layer where `get()` is called. That eases testing and makes effect boundaries transparent.

Still, `greetFrom` **is not a pure function merely because its parameter is a `Supplier`**; if `nameSource` reads the network or clock, calling it still has side effects or non-determinism. For a truly pure core, pass the already-read value into `greetingFor` and keep `get()` at the boundary.

## 18. Testing `Supplier`: Counting Calls, Verifying Deferral, and Error Policies

When writing an API accepting a `Supplier`, more important questions than "does the lambda run?" are **when and how many times** it is invoked.

Example verifying that `Optional.orElseGet` does not compute the fallback when a value is present:

~~~java
import java.util.Optional;
import java.util.concurrent.atomic.AtomicInteger;

AtomicInteger attempts = new AtomicInteger();

Supplier<String> fallback = () -> {
    attempts.incrementAndGet();
    return "Default";
};

String a = Optional.of("Present").orElseGet(fallback);
System.out.println(a);              // "Present"
System.out.println(attempts.get()); // 0

String b = Optional.<String>empty().orElseGet(fallback);
System.out.println(b);              // "Default"
System.out.println(attempts.get()); // 1
~~~

When testing a class taking a factory, use a fake supplier producing identifiable objects or counting creation calls. When using a memoizer, test that the first call initializes, the second returns the same content, and an error on the first call is retried or cached per contract. When a supplier performs I/O, also test failures, timeouts, or cancellation at the orchestration layer.

A test matrix can be laid out:

| Case | Outcome to verify |
| --- | --- |
| Creating `Supplier` without calling `get()` | Lambda body has not run yet |
| Calling `get()` twice on regular `Supplier` | Can compute twice |
| Present `Optional` calling `orElseGet` | Does not invoke fallback |
| Empty `Optional` calling `orElseGet` | Invokes fallback |
| Factory used for two requests | Creates two distinct objects if required by contract |
| Memoized `Supplier` succeeds once | Subsequent calls reuse stored result |
| `Supplier` can throw an error | Error propagates or converts to data per policy |
| `Supplier` shared across threads | Safe mechanism present if touching mutable state |

Every test of ordering and call count must be grounded in **the contract of the API consuming the `Supplier`**. With parallel stream pipelines, do not make overly strong assumptions about action ordering when the interface does not promise it.

## 19. Common Misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| "`Supplier` is an already-computed value." | `Supplier` is a **behavior that supplies** a value when `get()` is called. |
| "Creating a `Supplier` always runs the computation inside." | With lambdas, the body is deferred until `get()`; however, expressions pre-evaluated outside the lambda have already run. |
| "`Supplier` caches its result automatically." | No; memoization is a separate policy. |
| "`Supplier` is always pure because it has no parameters." | It can still read the clock, perform I/O, or mutate shared state. |
| "`Supplier` always returns the same object." | It can create a fresh one each time, return a shared object, or vary its result. |
| "`Supplier` is a way to run multithreaded." | No; it is just the `get()` interface; an executor or Future decides scheduling. |
| "`orElse` and `orElseGet` only differ in syntax." | They differ in **when the fallback is evaluated**. |
| "`Stream.generate` is a pre-built infinite list." | It is a source capable of generating elements on demand; unbounded consumption may never terminate. |
| "`List.copyOf` or `Supplier` makes data deeply immutable." | Immutability also depends on elements and shared references. |
| "Not declaring `throws` means `Supplier` cannot fail." | Unchecked exceptions can still occur; checked exceptions require handling or a custom interface. |
| "A `Supplier` factory is always thread-safe." | Safety depends on implementation, shared state, and caller contract. |
| "Memoizing a factory is always a good optimization." | Wrong if callers require a new object each time. |

## 20. Practice Exercises

**Exercise 1 — Identifying types.** An API needs to fetch the current configuration value without taking parameters. Write a `Supplier<String>` and call `get()`. If the API needs the config key name as input, which interface should you switch to?

**Exercise 2 — Eager or lazy?** Given `Optional.of("Lan")`, predict how many times `expensiveReport()` is invoked with `orElse(expensiveReport())` versus `orElseGet(() -> expensiveReport())`. Explain the role of Java's argument evaluation rules.

**Exercise 3 — Deferral is not caching.** Write a `Supplier<Integer>` that increments an `AtomicInteger` on each `get()`. After three calls, what is the final value? What pattern can you use if you want to compute once and reuse?

**Exercise 4 — Factory.** Use `Supplier<List<String>> factory = ArrayList::new` to create two independent lists. Try replacing it with `() -> sharedList`. Why does the signature still compile even though the "new object each time" contract is violated?

**Exercise 5 — `Stream.generate`.** Write a Stream producing five `"X"` strings from a `Supplier`. If you omit `limit(5)` and call `toList()`, what can happen? Why should you not assume a shared mutable counter works safely in `parallelStream`?

**Exercise 6 — Checked exceptions.** Write a `Supplier<String>` reading `config.txt`. Why can't `IOException` escape directly from the lambda body? Give two options: wrapping as `UncheckedIOException` or using `ThrowingSupplier<String, IOException>`.

**Exercise 7 — Asynchronous execution.** Compare `Supplier<String> job = () -> expensiveReport()` with `CompletableFuture.supplyAsync(job)`. When is the work initiated? What role does `join()` play?

**Exercise 8 — Memoization trade-offs.** For a `Supplier` reading an exchange rate that can change every minute, what goes wrong if the result is cached indefinitely? Propose an appropriate TTL or refresh policy.

**Exercise 9 — Composition.** Write `mapSupplier` converting a `Supplier<Integer>` into a `Supplier<String>` using a formatting function. Does the source function run when creating the new supplier or when calling `get()` on the new supplier?

**Exercise 10 — Effect boundaries.** Split a "read config then build greeting" function into (a) a pure function `greetingFor(String)` and (b) a layer taking `Supplier<String>` to fetch content. Which layer can contain I/O? Does using `Supplier` automatically make the orchestration layer pure?

**Exercise 11 — Concurrency and resources.** A `Supplier` returns a new database connection on each `get()`, yet the consumer never closes connections. What bug can occur? What contract must be added beyond the `Supplier<Connection>` type?

**Check answers:** Exercise 1: `Supplier<String>` with no parameters, `Function<String,String>` when a key name is needed. Exercise 2: `orElse` evaluates fallback immediately; `orElseGet` does not call it when present. Exercise 3: counter advances to `3`; a memoizer needs a clear cache policy. Exercise 4: the method reference creates a fresh list; the `sharedList` supplier returns the same reference. Exercise 5: `Stream.generate(() -> "X").limit(5).toList()`; without a limit it may fail to terminate/consume unbounded resources. Exercise 6: SAM `get()` declares no checked exceptions. Exercise 7: `supplyAsync` schedules on invocation; `join()` waits and retrieves the result. Exercise 8: needs TTL/invalidation or on-demand reads. Exercise 9: source runs when `get()` is called on the new supplier. Exercise 10: I/O belongs in the orchestration layer, and `Supplier` does not guarantee purity. Exercise 11: resource leak; needs an acquire/use/release lifecycle or appropriate `try-with-resources`.

---

**Key takeaways:** `Supplier<T>` is a **zero-argument functional interface returning `T`**, useful for supplying values, encapsulating factories, or deferring computations until callers invoke `get()`. `Optional.orElseGet` and `Stream.generate` illustrate common usages. However, **deferral does not mean memoization, purity, or asynchronous execution**: execution count, side effects, errors, shared state, and resource management all depend on the supplier's contract and the consuming API. Use `Supplier` when **letting the receiver decide when to obtain the value** genuinely improves your design, while keeping business logic pure and I/O boundaries clear.
