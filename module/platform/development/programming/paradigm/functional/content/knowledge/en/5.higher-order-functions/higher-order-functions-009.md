# Distinguishing Callbacks from Asynchrony and Purity

A `filter` function takes a lambda; a UI button takes an event handler; a `CompletableFuture` takes a function in `thenApply`. All three share something in common: **a function is passed to another component so that component can call it back**. However, they **do not necessarily run asynchronously**, and a callback is **not automatically a pure function**.

In **Functional Programming**, a higher-order function is one of the primary tools for separating an algorithm from the supplied behavior: a function can **accept functions as input data** or **return a function**. A callback is one specific use of that idea. To design properly, we must separate three distinct questions:

1. **Is a function passed for another party to invoke?** — The question about callbacks / higher-order functions.
2. **When does the invocation happen, on which thread, and must the caller wait?** — The question about synchrony, asynchrony, deferral, and execution scheduling.
3. **Does the function depend on hidden state or produce side effects?** — The question about purity and expression substitutability.

This lesson belongs to the **Higher-Order Functions** chapter of the **FUNCTIONAL_PROGRAMMING** module. The goal is to accurately identify callbacks, understand side effects and function composition, and evaluate trade-offs regarding ordering, exceptions, immutable data, concurrency, and performance. The examples use **Java 8** with lambdas, `Predicate`, `Function`, `Consumer`, `Runnable`, `Executor`, and `CompletableFuture`. A complete standalone runnable program is presented in Section 9.

> **Scope:** "Callback" in this lesson means **a function/behavior registered or passed so the receiver decides when and how to invoke it**. It carries no built-in guarantee of "running on another thread" or "having no side effects." Do not infer from an API's name; read that API's **callback contract**.

## Learning Objectives

After this lesson, you will be able to:

1. Explain what a callback is and why it is a common case of a **higher-order function**.
2. Distinguish between a **synchronous callback**, a **deferred callback**, an **asynchronous callback**, and a **repeatedly invoked callback**.
3. Show why a lambda/callback **is not synonymous** with a pure function or a thread-safe function.
4. Correctly read the roles of `Function`, `Predicate`, `Consumer`, `Supplier`, and `Runnable` in Java 8.
5. Explain the differences between `CompletableFuture.thenApply`, `thenApplyAsync`, `thenCompose`, and `join`.
6. Avoid assuming a callback is invoked only once, always on a separate thread, or always after the registration call returns.
7. Handle state capture, reentrancy, exceptions, completion, cancellation, and races according to contract.
8. Separate pure computation callbacks from I/O callbacks in a **functional core / imperative shell** architecture.
9. Write deterministic tests without relying on `Thread.sleep` or wall-clock time to prove callback correctness.
10. Evaluate callback-accepting API designs by **lifecycle, ownership, threading, errors, and invocation count**.

## 1. Three Independent Axes: Callback, Execution Timing, and Purity

Consider three properties:

| Axis | Question | Example |
|---|---|---|
| **Callback** | Is behavior passed/registered for another component to invoke? | `list.forEach(action)`, `future.thenApply(f)` |
| **Scheduling** | When and where is the behavior invoked? | Immediately inside `filter`; after I/O completes; on an executor |
| **Purity** | Does the result depend only on inputs with no observable effects? | `x -> x * 2` vs. `x -> logAndSave(x)` |

These three properties **do not imply one another**. A callback can perfectly well be:

- **Synchronous and pure**: `numbers.stream().map(x -> x * 2)` when a terminal operation consumes the Stream sequentially.
- **Synchronous and effectful**: `items.forEach(System.out::println)`.
- **Asynchronous and pure**: `CompletableFuture.supplyAsync(() -> square(5), executor)`, where `square` computes solely from its input.
- **Asynchronous and effectful**: a callback on an executor writing data to a database.

**Note:** the `Stream.map` example is a callback **invoked when the pipeline is consumed**, not necessarily at the moment we write `map(...)`. "Synchronous" here refers to sequential traversal inside the terminal operation, not claiming that an intermediate operation executes immediately upon declaration.

### 1.1. Diagram of the Three Questions

```text
   IS A FUNCTION PASSED TO ANOTHER PARTY?
              |
         Yes: callback
              |
              v
       WHO CALLS IT, WHEN?
         /             \
  During the          Later / via scheduler
  current call        (deferred or async)
         \             /
          \           /
           v         v
    DOES THE CALLBACK READ/MUTATE
          EXTERNAL STATE?
          /          \
        No           Yes
      Pure (*)     Effectful

(*) Provided inputs are immutable,
    there are no hidden dependencies, and the
    computation has no observable side effects.
```

There is no branch saying "because there is a callback, it must be async" or "because a callback is a lambda, it must be pure."

### 1.2. Why Independence Matters for Refactoring

If you replace a synchronous loop with a `parallelStream` callback, you may have changed:

- Execution order and threads.
- How many times a piece of logic is evaluated or how work is split.
- The likelihood of races if the callback touches shared state.

Yet the **callback shape** `x -> transform(x)` does not resolve those changes on its own. If you replace an effectful callback with a pure callback, you can improve determinism **without switching to asynchrony**.

## 2. What Is a Callback in a Higher-Order Function API?

A **higher-order function** can accept functions or return functions. In Java 8, a callback is commonly represented by a **functional interface** — an interface with a single abstract method under Java's rules.

```java
static int apply(
        java.util.function.IntUnaryOperator operation,
        int input
) {
    return operation.applyAsInt(input);
}

int result = apply(x -> x + 3, 5);
// result = 8.
```

Here:

1. `x -> x + 3` is an **invocable behavior**.
2. `apply` is a **higher-order function** because it accepts an `IntUnaryOperator`.
3. Inside `apply`, `operation.applyAsInt(input)` **invokes the callback**.
4. The invocation happens **immediately on the synchronous call stack** of `apply`.
5. This callback is **pure** because it uses only `x` to produce the result, without reading or mutating external state.

### 2.1. A Callback Is Not Tied to Lambda Syntax

A callback can be supplied via:

```java
// Lambda.
apply(x -> x + 3, 5);

// Method reference to a static method.
apply(Math::abs, -5);

// An instance of a functional interface.
java.util.function.IntUnaryOperator increment =
        new java.util.function.IntUnaryOperator() {
            @Override
            public int applyAsInt(int x) {
                return x + 1;
            }
        };
apply(increment, 5);
```

All of these are **passing behavior**. Function-passing syntax and scheduling policy are two independent concerns.

### 2.2. Not Every Higher-Order Function Registers a Later Callback

A function can **return a function**:

```java
static java.util.function.IntUnaryOperator add(int amount) {
    return x -> x + amount;
}

java.util.function.IntUnaryOperator addFive = add(5);
System.out.println(addFive.applyAsInt(7)); // 12.
```

This is a **higher-order function** because its result is a function. `add(5)` does not have to invoke any callback, perform I/O, or spawn a thread. The returned behavior can be used by the caller later.

### 2.3. Three Common Relationship Shapes

| Shape | Interpretation | Example |
|---|---|---|
| `A -> B` | Regular function, transforms a value | `square(3)` |
| `(A -> B, A) -> B` | Accepts a function and invokes it | `apply(f, a)` |
| `A -> (B -> C)` | Accepts an input and returns a function | `add(amount)` |

This shape says nothing yet about **timing**, **threads**, **I/O**, or **purity**. The execution contract determines those properties.

## 3. Callbacks Can Run Synchronously

A synchronous API invokes the callback **before the API call returns**:

```java
static void twice(
        int value,
        java.util.function.IntConsumer action
) {
    action.accept(value);
    action.accept(value);
}

twice(7, System.out::println);
// Prints 7 twice before twice returns
// if System.out behaves normally and no exception occurs.
```

`twice` accepts a callback and calls it **twice on the thread executing `twice`** in the current example. There is no scheduler, new thread, or event loop.

### 3.1. The `List.forEach` Example

```java
java.util.List<Integer> numbers =
        java.util.Arrays.asList(1, 2, 3);

numbers.forEach(n -> System.out.println(n * 2));
```

In standard sequential use of `List.forEach`, the callback executes during the `forEach` call. It is still a callback even though it is not asynchronous. Printing to the console is a **side effect**, not a pure mapping.

### 3.2. A Callback Can Return a Value

```java
static int transform(
        int value,
        java.util.function.IntUnaryOperator operation
) {
    return operation.applyAsInt(value);
}

int doubled = transform(10, x -> x * 2);
// 20.
```

Not every callback uses `void`. In functional style, callbacks that **return values** are generally easier to compose when each step uses only its input and returns an output.

### 3.3. Callbacks vs. Traditional Loops

```java
for (Integer number : numbers) {
    System.out.println(number);
}

numbers.forEach(System.out::println);
```

Both forms can produce the same output in `List` order in a single-threaded context, but the second form **delegates single-element handling behavior** to the `forEach` API. Switching from a loop to a callback **does not automatically turn it into async**.

### 3.4. A Synchronous Callback Can Throw Directly to the Caller

```java
try {
    numbers.forEach(n -> {
        if (n == 2) {
            throw new IllegalArgumentException("bad number");
        }
    });
} catch (IllegalArgumentException expected) {
    System.out.println("Caught during synchronous traversal");
}
```

When a callback is invoked directly inside `forEach` and throws an exception, the exception can propagate **directly out of the `forEach` call**. With an asynchronous callback, an exception may go into a **failed future** or another error-reporting channel; this difference must be designed intentionally.

## 4. Deferred, Lazy, and Asynchronous Are Not Synonymous

A callback can be **stored to be called later**, yet "later" is not enough to prove a task is running concurrently.

### 4.1. Caller-Triggered Deferred Callbacks

```java
java.util.function.Supplier<Integer> lazyCalculation =
        () -> 20 + 22;

// Only creates/stores the callback; calculation not yet requested.
int answer = lazyCalculation.get();
// answer = 42, runs immediately during the get() call.
```

The `Supplier` in this example is **deferred behavior**. It does not spawn a thread. Only when `get()` is called does the computation occur.

### 4.2. Stream Intermediate Operations Are Lazy

```java
java.util.stream.Stream<Integer> pipeline =
        java.util.Arrays.asList(1, 2, 3).stream()
                .map(x -> x * 2);

// The map callback has not necessarily run yet.
java.util.List<Integer> result =
        pipeline.collect(java.util.stream.Collectors.toList());
// [2, 4, 6].
```

`map` registers logic for the pipeline, and the terminal operation consumes it. With a sequential Stream, the callback may still run on **the caller thread of the terminal operation**. **Lazy** does not mean **async**.

A Stream is normally **consumed only once**; after the terminal operation it must not be treated as a reusable collection.

### 4.3. Event Callbacks

```java
// Pseudocode for an event-listener API:
button.onClick(() -> showDialog());
```

Here the callback is **registered** when `onClick` is called, and normally runs only when a click event occurs. Whether the listener runs on a UI thread, event loop, or worker thread depends on the framework. An event callback does not automatically have permission to run on an arbitrary thread; UI toolkits often enforce **thread affinity**.

### 4.4. Asynchrony by API Contract

```java
java.util.concurrent.CompletableFuture<Integer> future =
        java.util.concurrent.CompletableFuture.supplyAsync(
                () -> 20 + 22,
                executor
        );
```

`executor` is a suitable `Executor` supplied by the application. `supplyAsync` **queues the work for execution on the executor** and returns a `CompletableFuture` representing the eventual result. The callback `() -> 20 + 22` is pure; **the scheduling** is what introduces asynchrony.

When calling:

```java
int answer = future.join();
```

`join()` may **block the calling thread** until the result is ready. A future-returning API is asynchronous in how it starts work, yet **the caller can still synchronize explicitly** by waiting.

### 4.5. "Running Later" Does Not Mean "Running Concurrently"

A single-threaded event loop can:

```text
Register callback A
Do other work on the same thread
When the event arrives: invoke A on that thread
```

Two callbacks do not necessarily run concurrently. Conversely, a thread pool can execute multiple callbacks at the same time. Knowing an API is **asynchronous** (not waiting for the result inline) is not enough to conclude **parallelism**, and **parallelism** is not the same thing as an API accepting callbacks.

## 5. Callbacks Can Be Pure or Effectful

### 5.1. Pure Callbacks

```java
java.util.function.IntUnaryOperator square = x -> x * x;

int a = square.applyAsInt(3); // 9.
int b = square.applyAsInt(3); // 9.
```

Given the same `int x`, this callback returns the same result and mutates no external state. It can be used in function compositions such as `andThen`, `map`, or `reduce` when the remaining laws hold.

### 5.2. Read-Only Yet Impure Callbacks

```java
final java.util.concurrent.atomic.AtomicInteger rate =
        new java.util.concurrent.atomic.AtomicInteger(10);

java.util.function.IntUnaryOperator quote =
        price -> price + rate.get();

int first = quote.applyAsInt(100); // 110.
rate.set(20);
int second = quote.applyAsInt(100); // 120.
```

`quote` does not modify `rate`, yet it **reads external mutable state**. For the same argument `100`, the result changes when `rate` is updated. Capturing a `final rate` variable does not make the state inside `AtomicInteger` immutable.

### 5.3. Side-Effecting Callbacks

```java
final java.util.concurrent.atomic.AtomicInteger calls =
        new java.util.concurrent.atomic.AtomicInteger();

java.util.function.IntUnaryOperator measured =
        x -> {
            calls.incrementAndGet();
            return x * 2;
        };
```

`measured` may return the same **numeric value** for the same `x`, but it increments a counter every time. Therefore, **a call cannot be arbitrarily replaced by its return value** without changing observable behavior.

### 5.4. Running Asynchronously Does Not Make a Callback Purer

```java
// If saveToDatabase performs I/O, the callback is still effectful.
CompletableFuture.runAsync(
        () -> saveToDatabase(record),
        executor
);
```

`record`, `saveToDatabase`, and `executor` are illustrative components. Moving an I/O action onto an executor **changes where/when it runs**, not whether I/O happens. Moreover, the save operation can fail even if scheduling succeeded.

### 5.5. Immutability and Purity Are Distinct Concerns

A callback can receive immutable arguments and still call a clock or logger. Conversely, an algorithm can use **non-leaking local mutation** to construct a result while remaining pure with respect to its inputs when there are no external observable effects. What matters are **dependency paths and state ownership**, not the syntactic absence of `=`.

## 6. Referential Transparency: A Test for Callbacks

**Referential transparency** allows an expression to be replaced by its value without changing observable behavior.

```java
int result = square.applyAsInt(4)
        + square.applyAsInt(4);
```

With pure `square`, within Java's `int` domain we can replace each call with `16` without changing behavior.

With the call-counting callback:

```java
int result = measured.applyAsInt(4)
        + measured.applyAsInt(4);
```

The numeric result is still `16 + 16`, but removing the two calls prevents `calls` from incrementing twice. The expression **cannot be substituted while preserving full behavior**.

### 6.1. A Set of Questions to Check Purity

For a callback passed into an API:

- Does it read `Instant.now()`, randomness, global variables, files, databases, or live config?
- Does it mutate input objects, captured variables, counters, or shared collections?
- Does it write logs, send emails, update caches, or issue HTTP requests?
- If the same input is used **twice**, does the callback return the same result without leaving external traces?
- Are captured objects **immutable values** or just `final` references to mutable objects?
- Might the API **invoke the callback again**, skip invoking it, or change its order under parallel execution?

To assert purity, you must inspect **both the callback and every helper it calls**. A one-line lambda can hide an effectful repository call inside.

### 6.2. Purity and Thread Safety Are Distinct Properties

A pure callback over immutable inputs is usually easier to run in parallel because there is no shared mutable state to coordinate. Yet overall program safety still depends on:

- Whether the data source is mutated concurrently.
- Whether libraries/helpers read hidden mutable caches.
- Whether collectors/accumulators are properly owned per worker.
- Whether results are published and consumed safely.

Conversely, `AtomicInteger.incrementAndGet()` is atomic/thread-safe at the counter level, yet a callback invoking it **still has a side effect** and is not pure.

## 7. Common Functional Interfaces and Callback Contracts

Java 8 provides several built-in functional interfaces:

| Type | Method | Typical Purpose | Automatically Guarantees Pure/Async? |
|---|---|---|---|
| `Function<T,R>` | `apply(T) → R` | Data transformation | No |
| `Predicate<T>` | `test(T) → boolean` | Condition check | No |
| `Consumer<T>` | `accept(T) → void` | Perform action / consume | No |
| `Supplier<T>` | `get() → T` | Supply value when called | No |
| `Runnable` | `run() → void` | Work taking/returning no value | No |
| `BiFunction<A,B,R>` | `apply(A,B) → R` | Combine two inputs | No |
| `UnaryOperator<T>` | `apply(T) → T` | Type-preserving transformation | No |
| `BinaryOperator<T>` | `apply(T,T) → T` | Combine two values | No |
| `IntUnaryOperator` | `applyAsInt(int) → int` | Primitive int transform without boxing | No |

### 7.1. Type Meaning Differs from Temporal Meaning

A `Supplier<Order>` might:

- Construct a new `Order` immediately in `get`.
- Read an `Order` from a database in `get`.
- Return a previously captured `Order`.
- Throw an exception in `get`.

Looking only at the `get()` signature **does not tell you** whether it performs I/O, reads cache, or touches external state; nor is it a **Future**.

### 7.2. `Consumer` Often Has Side Effects, But There Is No Enforced Law

Because `Consumer.accept` returns no result, it is often used for logging, persistence, event callbacks, or UI updates. However, the interface **does not enforce purity**. A `Consumer` that ignores its input and does nothing is pure in behavior; a `Function` that returns a value while updating a DB is still effectful.

Do not use interface names as an absolute classification system for side effects.

### 7.3. `Predicate.and` and `Function.andThen` Are Composition, Not Thread Creation

```java
java.util.function.Predicate<Integer> positive =
        x -> x > 0;
java.util.function.Predicate<Integer> even =
        x -> x % 2 == 0;

java.util.function.Predicate<Integer> selected =
        positive.and(even);

java.util.function.Function<Integer, Integer> doubled =
        x -> x * 2;
java.util.function.Function<Integer, String> labeled =
        doubled.andThen(x -> "v=" + x);

System.out.println(selected.test(4)); // true.
System.out.println(labeled.apply(4)); // "v=8".
```

These compositions still run **when the client calls `test`/`apply`**, without creating an executor. `Predicate.and` **short-circuits**: it does not invoke the second predicate if the first returns false. If the second predicate has side effects, how many times the side effect occurs depends on input values — another reason to keep predicates pure when filtering.

### 7.4. A Callback May Be Invoked 0, 1, or Many Times

```java
// Optional.map calls mapper if Optional holds a value.
java.util.Optional<Integer> value =
        java.util.Optional.of(3);
java.util.Optional<Integer> transformed =
        value.map(x -> x * 2);

// If empty, mapper does not run.
java.util.Optional<Integer> none =
        java.util.Optional.<Integer>empty()
                .map(x -> x * 2);
```

`Optional.map` invokes the mapper when a value is present; `Stream.map` can process multiple elements; a retry policy may re-invoke a callback; an event listener may be triggered indefinitely many times. **Invocation count is part of the API contract**, not a property of the lambda itself.

## 8. Business Scenario: Filtering and Quoting Orders

Suppose a service receives an immutable list of `Order`s and an immutable `PricingRule`. Requirements:

- Process only orders with `quantity >= rule.minimumQuantity`.
- Each eligible order has `subtotal = quantity × unitPriceCents`.
- Discount is calculated from `discountBasisPoints` (ten-thousandths), rounded down to cents.
- `payable = subtotal - discount`, non-negative.
- Output preserves **source order sequence**.
- Pricing evaluation logic **does not read databases, current time, global variables, or write logs**.

We can separate three responsibilities:

```text
INPUT                       PURE CORE                      OUTPUT
List<Order> --filter(eligible)--> Order --map(toQuote)--> List<Quote>
            PricingRule                PricingRule

                        ^
                        |
               ORCHESTRATION / SHELL
                load order/rule
                run sync or
                submit to executor async
                send result or audit
```

### 8.1. Callbacks Express Only Transformations

```java
java.util.function.Predicate<Order> eligible =
        order -> order.quantity() >= rule.minimumQuantity();

java.util.function.Function<Order, Quote> toQuote =
        order -> calculateQuote(order, rule);
```

`Order`, `PricingRule`, and `Quote` are value objects defined in the sample program in Section 9. Both callbacks **capture a fixed immutable `rule`**, so each invocation processes an `Order` under the same policy.

### 8.2. Synchronous Option

```java
List<Quote> quotes = orders.stream()
        .filter(eligible)
        .map(toQuote)
        .collect(java.util.stream.Collectors.toList());
```

This snippet executes the pipeline **when `collect` consumes** on a sequential Stream. It returns no future and spawns no threads.

### 8.3. Asynchronous Option

```java
CompletableFuture<List<Quote>> future =
        CompletableFuture.supplyAsync(
                () -> calculateQuotes(ordersSnapshot, rule),
                executor
        );
```

`ordersSnapshot` is a stable input list captured before scheduling; `calculateQuotes` is a pure function. **The same computation** can be orchestrated synchronously or via an executor. `calculateQuotes` itself needs no knowledge of which option the caller chose.

### 8.4. Audit Is a Separate Responsibility

If an event "quotes generated" must be recorded, the shell can do:

```java
future.thenAccept(quotes -> auditPort.record(quotes));
```

`auditPort` is an illustrative I/O port. The callback in `thenAccept` has a **side effect**, unlike the `toQuote` callback. Completion, errors, and audit write count must be handled explicitly; **do not claim `thenAccept` guarantees exactly-once recording**.

When prices or permissions change between calculation and commit, pure quote computation **does not replace** the write step's transaction/version check.

## 9. Standalone Java 8 Program: Callbacks Do Not Determine Scheduling or Purity

Put all of the following code into **`CallbackPurityAsyncDemo.java`**. The program requires no external libraries and does not rely on `Thread.sleep`. Its checks demonstrate:

1. `applyTwice` invokes a callback synchronously twice.
2. A pure lambda and a counter-updating lambda can share the same `IntUnaryOperator` type.
3. A listener is registered beforehand but only invoked during `fire`; in this example, `fire` invokes listeners **synchronously**.
4. `CompletableFuture.thenApply` can be attached before the future completes; the callback does not run until a value exists.
5. `supplyAsync` submits a pure computation to an executor; `join` retrieves the result and may block the caller.
6. `thenApply` and `thenApplyAsync` both use callbacks yet **differ in scheduling contracts**.
7. An exception in a stage becomes a **failed future**; `handle` turns it into fallback data per policy.
8. A data snapshot protects an async operation against the caller mutating the `List` structure **after** scheduling.

```java
import java.math.BigInteger;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.Objects;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Consumer;
import java.util.function.Function;
import java.util.function.IntUnaryOperator;
import java.util.function.Predicate;
import java.util.stream.Collectors;

public final class CallbackPurityAsyncDemo {
    private CallbackPurityAsyncDemo() {}

    static final class Order {
        private final String id;
        private final int quantity;
        private final long unitPriceCents;

        Order(String id, int quantity, long unitPriceCents) {
            this.id = Objects.requireNonNull(id, "id");
            if (id.trim().isEmpty()
                    || quantity <= 0
                    || unitPriceCents < 0L) {
                throw new IllegalArgumentException(
                        "Invalid order"
                );
            }
            this.quantity = quantity;
            this.unitPriceCents = unitPriceCents;
        }

        String id() { return id; }
        int quantity() { return quantity; }
        long unitPriceCents() { return unitPriceCents; }
    }

    static final class PricingRule {
        private final int minimumQuantity;
        private final int discountBasisPoints;

        PricingRule(int minimumQuantity, int discountBasisPoints) {
            if (minimumQuantity <= 0
                    || discountBasisPoints < 0
                    || discountBasisPoints > 10_000) {
                throw new IllegalArgumentException(
                        "Invalid pricing rule"
                );
            }
            this.minimumQuantity = minimumQuantity;
            this.discountBasisPoints = discountBasisPoints;
        }

        int minimumQuantity() { return minimumQuantity; }
        int discountBasisPoints() {
            return discountBasisPoints;
        }
    }

    static final class Quote {
        private final String orderId;
        private final long subtotalCents;
        private final long discountCents;
        private final long payableCents;

        Quote(String orderId, long subtotalCents, long discountCents) {
            this.orderId = Objects.requireNonNull(
                    orderId, "orderId"
            );
            if (subtotalCents < 0L
                    || discountCents < 0L
                    || discountCents > subtotalCents) {
                throw new IllegalArgumentException(
                        "Invalid quote"
                );
            }
            this.subtotalCents = subtotalCents;
            this.discountCents = discountCents;
            this.payableCents = Math.subtractExact(
                    subtotalCents, discountCents
            );
        }

        String orderId() { return orderId; }
        long subtotalCents() { return subtotalCents; }
        long discountCents() { return discountCents; }
        long payableCents() { return payableCents; }

        @Override
        public boolean equals(Object other) {
            if (this == other) return true;
            if (!(other instanceof Quote)) return false;
            Quote that = (Quote) other;
            return orderId.equals(that.orderId)
                    && subtotalCents == that.subtotalCents
                    && discountCents == that.discountCents
                    && payableCents == that.payableCents;
        }

        @Override
        public int hashCode() {
            return Objects.hash(
                    orderId, subtotalCents,
                    discountCents, payableCents
            );
        }

        @Override
        public String toString() {
            return orderId + ":discount=" + discountCents
                    + ",due=" + payableCents;
        }
    }

    // SYNCHRONOUS higher-order function; invokes callback exactly twice.
    static int applyTwice(
            IntUnaryOperator operation, int value
    ) {
        Objects.requireNonNull(operation, "operation");
        return operation.applyAsInt(
                operation.applyAsInt(value)
        );
    }

    // Pure core: computes solely from passed value objects.
    static boolean eligible(Order order, PricingRule rule) {
        return order.quantity() >= rule.minimumQuantity();
    }

    static Quote calculateQuote(Order order, PricingRule rule) {
        Objects.requireNonNull(order, "order");
        Objects.requireNonNull(rule, "rule");

        long subtotal = Math.multiplyExact(
                order.unitPriceCents(), (long) order.quantity()
        );

        // Avoid overflow in subtotal * discountBasisPoints.
        BigInteger rawDiscount = BigInteger.valueOf(subtotal)
                .multiply(BigInteger.valueOf(
                        rule.discountBasisPoints()
                ))
                .divide(BigInteger.valueOf(10_000L));

        long discount = rawDiscount.longValueExact();
        return new Quote(order.id(), subtotal, discount);
    }

    static List<Quote> calculateQuotes(
            List<Order> orders, PricingRule rule
    ) {
        Objects.requireNonNull(orders, "orders");
        Objects.requireNonNull(rule, "rule");

        Predicate<Order> predicate =
                order -> eligible(order, rule);
        Function<Order, Quote> mapper =
                order -> calculateQuote(order, rule);

        List<Quote> result = orders.stream()
                .filter(predicate)
                .map(mapper)
                .collect(Collectors.toList());
        return Collections.unmodifiableList(
                new ArrayList<>(result)
        );
    }

    // Scheduling belongs to the orchestration layer.
    static CompletableFuture<List<Quote>> calculateAsync(
            List<Order> source,
            PricingRule rule,
            ExecutorService executor
    ) {
        Objects.requireNonNull(source, "source");
        Objects.requireNonNull(rule, "rule");
        Objects.requireNonNull(executor, "executor");

        // Copy at the boundary so later caller structural mutations
        // do not alter the submitted work list.
        // The source must remain stable while copying.
        final List<Order> snapshot =
                Collections.unmodifiableList(
                        new ArrayList<>(source)
                );
        return CompletableFuture.supplyAsync(
                () -> calculateQuotes(snapshot, rule),
                executor
        );
    }

    static final class EventSource {
        private final List<Consumer<String>> listeners =
                new ArrayList<>();

        // SINGLE-THREADED example: no thread-safety guarantees.
        void subscribe(Consumer<String> callback) {
            listeners.add(Objects.requireNonNull(callback));
        }

        void fire(String event) {
            for (Consumer<String> callback : listeners) {
                callback.accept(event);
            }
        }
    }

    static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        IntUnaryOperator pureDouble = x -> x * 2;
        check(applyTwice(pureDouble, 3) == 12,
                "Synchronous pure callback");

        AtomicInteger effects = new AtomicInteger();
        IntUnaryOperator effectfulDouble = x -> {
            effects.incrementAndGet();
            return x * 2;
        };
        check(applyTwice(effectfulDouble, 3) == 12,
                "Same numeric result");
        check(effects.get() == 2,
                "Effectful callback was invoked twice");

        EventSource events = new EventSource();
        List<String> received = new ArrayList<>();
        events.subscribe(received::add);
        check(received.isEmpty(),
                "Registering must not call listener");
        events.fire("ready");
        check(received.equals(Arrays.asList("ready")),
                "fire() invokes listener synchronously");
        events.fire("done");
        check(received.equals(Arrays.asList("ready", "done")),
                "Listener may be called more than once");

        CompletableFuture<Integer> pending =
                new CompletableFuture<>();
        AtomicInteger deferredCalls = new AtomicInteger();
        CompletableFuture<Integer> transformed =
                pending.thenApply(value -> {
                    deferredCalls.incrementAndGet();
                    return value * 2;
                });
        check(deferredCalls.get() == 0,
                "No input: callback has not run");
        check(!transformed.isDone(),
                "Dependent stage is still incomplete");
        pending.complete(7);
        check(transformed.join() == 14,
                "Deferred callback result");
        check(deferredCalls.get() == 1,
                "Callback invoked once on completion");

        PricingRule rule = new PricingRule(2, 1_000);
        List<Order> source = new ArrayList<>(Arrays.asList(
                new Order("O-1", 2, 1_000L),
                new Order("O-2", 1, 1_000L),
                new Order("O-3", 3, 2_000L)
        ));

        List<Quote> sync = calculateQuotes(source, rule);
        check(sync.size() == 2, "Filtering");
        check(sync.get(0).orderId().equals("O-1"),
                "First quote order");
        check(sync.get(0).discountCents() == 200L,
                "First discount");
        check(sync.get(1).orderId().equals("O-3"),
                "Second quote order");
        check(sync.get(1).discountCents() == 600L,
                "Second discount");

        ExecutorService executor =
                Executors.newSingleThreadExecutor();
        try {
            CompletableFuture<List<Quote>> future =
                    calculateAsync(source, rule, executor);

            // Mutate source List AFTER submitting work.
            // Single-threaded caller example only; snapshot
            // was created before supplyAsync.
            source.clear();

            List<Quote> async = future.join();
            check(sync.equals(async),
                    "Same pure core under async scheduling");

            CompletableFuture<Integer> count =
                    future.thenApply(List::size);
            check(count.join() == 2,
                    "thenApply transforms future value");

            CompletableFuture<Integer> asyncCount =
                    future.thenApplyAsync(List::size, executor);
            check(asyncCount.join() == 2,
                    "thenApplyAsync also transforms value");

            // thenCompose flattens two Future stages instead of
            // returning CompletableFuture<CompletableFuture<Integer>>.
            CompletableFuture<Integer> composed =
                    CompletableFuture.completedFuture(5)
                            .thenCompose(n ->
                                    CompletableFuture.supplyAsync(
                                            () -> n * 3, executor
                                    ));
            check(composed.join() == 15,
                    "Flatten a future-returning callback");

            CompletableFuture<Integer> failed =
                    CompletableFuture.supplyAsync(() -> {
                        throw new IllegalStateException(
                                "Synthetic failure");
                    }, executor);
            CompletableFuture<Integer> recovered =
                    failed.handle((value, error) ->
                            error == null ? value : -1);
            check(recovered.join() == -1,
                    "handle sees exceptional completion");
        } finally {
            executor.shutdown();
        }

        System.out.println(
                "PASS: callback, purity, deferred, async");
    }
}
```

### 9.1. Compiling and Running

```bash
javac -encoding UTF-8 CallbackPurityAsyncDemo.java
java CallbackPurityAsyncDemo
```

If all checks pass, the program prints:

```text
PASS: callback, purity, deferred, async
```

### 9.2. What the Program Does **Not** Claim

- It does **not** benchmark the execution speed of sync vs. async.
- It does **not** assert which thread `thenApply` runs on; when the prior stage is already complete, the callback may execute on the thread attaching the stage or the thread completing the future, per `CompletableFuture`'s contract.
- It does **not** use `Thread.sleep` to demonstrate concurrent execution or assume a callback arrives after a fixed delay.
- `EventSource` is intentionally **for single-threaded illustration only**; `subscribe` and `fire` must not be called concurrently without synchronization.
- `calculateAsync` captures a **list structure snapshot** before scheduling; it does not provide an atomic snapshot if the source is mutated concurrently **while copying**.
- `Order` and `PricingRule` in the example are immutable, so sharing them with workers does not alter business values.
- Recovering an exception with `-1` is purely an illustrative policy; real systems should use meaningful result/error types rather than masking failures arbitrarily.

### 9.3. Same Logic, Two Execution Modes

`calculateQuotes` is a computation:

\[
\operatorname{calculateQuotes}:
(\mathrm{List<Order>},\mathrm{PricingRule})
\rightarrow\mathrm{List<Quote>}.
\]

The `calculateAsync` method is an **orchestration adapter**:

\[
\operatorname{calculateAsync}:
(\mathrm{List<Order>},\mathrm{PricingRule},\mathrm{Executor})
\rightarrow\mathrm{Future<List<Quote>>}.
\]

We should not call `calculateAsync` a pure function in every sense, because scheduling/executor submission itself is a stateful orchestration action. However, **the computation running inside** can be pure and reused across both modes.

### 9.4. A Callback Returning the Same Number Can Still Have Side Effects

`pureDouble` and `effectfulDouble` both return `x * 2`. Only `effectfulDouble` updates `effects`. If an optimizer or API changes how many times the callback is invoked, the **final value** may match while the **counter increment count** differs. That is why `map` or `peek` must not be used as a mandatory audit mechanism.

### 9.5. An Available Value vs. a Future of a Value

`List<Quote>` is a list that has already been computed. `CompletableFuture<List<Quote>>` is **an object representing a computation that may be pending, running, or completed**, not a List wrapped "just to have a different type." The caller must choose how to continue via stages, handle failures, or wait for the result per contract.

## 10. `CompletableFuture`: Separating Transformation Callbacks from Scheduling Policy

`CompletableFuture` lets you build **chains of dependent work**. Stage-attaching methods share similar names yet have contracts that **differ in when and where execution occurs**.

### 10.1. `thenApply`: Transforms the Result, Does Not Guarantee a New Thread

```java
CompletableFuture<Integer> price =
        CompletableFuture.completedFuture(100);

CompletableFuture<Integer> discounted =
        price.thenApply(x -> x - 10);
```

The function `x -> x - 10` is the callback. When `price` completes normally, it transforms the value into the `discounted` stage. Under `CompletableFuture`'s policy, an action **without the `Async` suffix** may be executed by the thread completing the prior stage or another thread calling a completion-related method. **No separate thread is promised**.

In particular, when `price` is **already completed**, calling `thenApply` can execute the callback immediately while attaching the stage. Therefore, never assume "registering a callback always returns before the callback runs."

### 10.2. `thenApplyAsync`: Chooses an Async Dispatch Path

```java
CompletableFuture<Integer> discounted =
        price.thenApplyAsync(x -> x - 10, executor);
```

Here `executor` determines where the action runs. Using `thenApplyAsync` with an executor **queues work via that executor**, rather than promising a brand-new OS thread for every call. If the executor is a single-thread executor, actions pass through the same worker under its policy.

Without passing an executor:

```java
price.thenApplyAsync(x -> x - 10);
```

the stage uses `CompletableFuture`'s default async execution facility (typically involving the common pool per Java documentation and runtime conditions). For server applications, we usually want to **specify the executor explicitly** to control resources and avoid mixing blocking/I/O workloads onto an inappropriate compute pool.

### 10.3. `thenCompose`: A Callback Returning a Future

Suppose an operation returns:

```java
CompletableFuture<Customer> loadCustomer(String id);
CompletableFuture<Quote> makeQuote(Customer customer);
```

`Customer` and `Quote` are illustrative types in this API example. The question is: once loading the customer finishes, how do we proceed to make the quote?

```java
CompletableFuture<Quote> quote =
        loadCustomer(id).thenCompose(
                customer -> makeQuote(customer)
        );
```

If we used `thenApply`:

```java
CompletableFuture<CompletableFuture<Quote>> nested =
        loadCustomer(id).thenApply(
                customer -> makeQuote(customer)
        );
```

we get a **nested future inside a future**. `thenCompose` flattens one level. This is a practical connection to `flatMap`/**Monad** in FP: the callback produces **a value within an asynchronous context**, and composition preserves that context.

**Important:** `thenCompose` **does not conjure an asynchronous operation out of thin air**. That `makeQuote` returns a Future typically means it uses its own completion/scheduling mechanism; `thenCompose` orchestrates that result. The `thenComposeAsync` variant has different scheduling rules for the **composition step** than `thenCompose`.

### 10.4. `thenAccept`, `thenRun`, and `whenComplete`

| Method | What Does Callback Receive? | What Does Stage Receive from Callback? | Use Case |
|---|---|---|---|
| `thenApply(f)` | Value `T` | New value `R` | Pure transformation |
| `thenCompose(f)` | `T` | Merged `CompletionStage<R>` | Chaining two async operations |
| `thenAccept(action)` | Value `T` | `Void` | Consuming / terminating a branch |
| `thenRun(action)` | Receives no result `T` | `Void` | Running an action on normal completion |
| `whenComplete(action)` | Value **or** error | Preserves primary result, though action can affect exceptional completion | Observation / cleanup |
| `handle(fn)` | Value **and** throwable (either may be null depending on state) | New value `R` | Mapping both success and error |
| `exceptionally(fn)` | Error | Replacement value `T` | Fallback on error |

Do not use `Consumer`/`whenComplete`-style callbacks as a mechanism guaranteeing **exactly-once** I/O. They are continuations attached to a future, not a transactional outbox.

### 10.5. `join()` Makes the Caller Wait

```java
CompletableFuture<Quote> future = makeQuoteAsync(order);
Quote quote = future.join();
```

`join()` may block the calling thread until the future completes. It does not "make the callback synchronous from the start"; it creates a **synchronization point** in the caller's control flow.

On failure, `join` can throw `CompletionException` wrapping the underlying cause, whereas `get()` uses checked exceptions `ExecutionException`/`InterruptedException` per `Future`'s contract. That difference must be handled in the shell API.

### 10.6. Do Not Block on the Only Executor Needed to Complete

A deadlock pattern:

```java
// COUNTEREXAMPLE: single-thread executor.
executor.execute(() -> {
    CompletableFuture<Integer> nested =
            CompletableFuture.supplyAsync(
                    () -> 42, executor);
    int result = nested.join(); // May wait forever.
});
```

The sole worker is executing the outer callback and **waiting** for a new task queued onto that very same executor. The queued task has no free worker to run it. Never carelessly call `join`/`get` inside a callback occupying the resource needed to complete the future it is waiting on.

**Design solution:** compose futures with `thenCompose` and return the future to an outer layer instead of blocking; or use an independent executor architecture / deadlock-avoidance policy if blocking is genuinely required.

## 11. Callbacks and Control: Who Calls, When, and How Many Times?

When you write a function and call it directly, the caller controls **when it is called**. When you pass a callback into an API, you transfer part of that control to **the receiver**.

This is a form of *inversion of control*:

```text
Direct call:
  main -> calculate(x) -> return

Passing a callback:
  main -> register(callback) -> return
                    |
                    v
           API/framework decides
           when to call callback
```

Yet not every callback is **stored**. `apply(f,x)` can call it immediately and return. The name *inversion of control* describes **the receiver deciding how to use the function**, which does not prove delayed execution always happens.

### 11.1. A Callback Contract Checklist

When designing or reviewing a callback-accepting API, answer these questions:

1. Does the callback run **during the registration call**, when the caller consumes, or after an event?
2. How many times does it run: **exactly once, at most once, unbounded, or once per event**?
3. **Which thread** does it run on, or who provides the executor?
4. Can multiple invocations of the same callback **run concurrently**?
5. Is **callback ordering** guaranteed?
6. If the callback **throws an exception**, where is the error delivered?
7. Can it be **unregistered/cancelled**? Does cancellation stop a callback that has already started?
8. How long does the receiver retain the callback; is there a **memory leak risk**?
9. Can it be **re-invoked on retry**? Is the side-effecting action idempotent?
10. Does the callback receive **immutable/snapshot data** or a mutable reference that may change?
11. May the registration API be called back **from inside the callback itself** (*reentrancy*)?
12. Might the caller already be closed/destroyed before the callback is invoked?

If an API omits critical guarantees, do not "guess" based solely on experience with a different framework.

### 11.2. A Callback Running **Before Registration Returns** Is Valid

```java
static void onValueReady(
        int value, java.util.function.IntConsumer callback
) {
    callback.accept(value); // called immediately.
}
```

Some APIs invoke a callback immediately if data is **already available**, but defer it if data is not ready yet. If a caller initializes a variable only **after registering** and the callback accesses that variable, a race or reentrancy bug occurs. The design must handle both paths.

### 11.3. A Callback Called from Another Callback

```java
static int mapped(
        int input,
        java.util.function.IntUnaryOperator first,
        java.util.function.IntUnaryOperator second
) {
    return second.applyAsInt(first.applyAsInt(input));
}
```

This is **synchronous** composition. Any error or side effect in `first` occurs before `second` is called. If `first` throws an exception, `second` does not run. Do not move callbacks that perform I/O into parallel execution and treat that as an equivalent refactor.

### 11.4. Do Not Treat a `void callback` as Confirmation of Success

```java
interface SaveCallback {
    void completed();
}
```

This design cannot represent **failure**. If an I/O operation can fail, use:

```java
interface SaveCallback {
    void completed(SaveResult result);
}
```

where `SaveResult` can hold a typed success or failure, or use `CompletionStage<SaveResult>`. If separate `onSuccess` and `onError` callbacks are used, you must specify **mutual exclusion and invocation counts**, avoiding cases where both run or neither runs even though the operation finished.

## 12. Capture and Closures: Captured Values or Shared State?

A lambda can read variables outside its parameter list. Java requires captured local variables to be **final or effectively final**. Even so, the referenced object itself can still be mutable.

### 12.1. Capturing Immutable Variables

```java
final int offset = 7;
java.util.function.IntUnaryOperator addOffset =
        x -> x + offset;
```

With a fixed `int offset`, the same `x` yields the same output with no external state required. The callback can be treated as a pure computation in `x` with a fixed captured parameter.

### 12.2. Capturing Mutable Objects

```java
final int[] offset = { 7 };
java.util.function.IntUnaryOperator addOffset =
        x -> x + offset[0];

System.out.println(addOffset.applyAsInt(10)); // 17.
offset[0] = 9;
System.out.println(addOffset.applyAsInt(10)); // 19.
```

The `offset` variable is a final reference; **the array element can still change**. In practice, the single-element array trick used as a "mutable box" so a lambda can mutate a counter is a sign to reconsider ownership and purity.

### 12.3. Snapshotting a Value Before Creating the Callback

```java
int captured = offset[0];
java.util.function.IntUnaryOperator stable =
        x -> x + captured;

offset[0] = 100;
System.out.println(stable.applyAsInt(10)); // 19.
```

`captured` equals 9 when the callback is created, so the result stays 19. This is a **primitive value snapshot**. If capturing a `List` or mutable object, use an appropriate defensive copy or immutable value; copying only the reference does not create a deep snapshot.

### 12.4. Callbacks Outliving Their Business Scope

A listener stored in an event source can **hold references to objects captured by the lambda**, preventing the garbage collector from reclaiming those objects. For example:

```java
// Pseudocode: globalBus retains listeners long-term.
globalBus.subscribe(event -> this.handle(event));
```

The lambda captures `this`, so if `globalBus` outlives the current screen or component, a memory leak can occur. You need an `unsubscribe` contract, lifecycle management, or weak references if appropriate for the framework and use case.

**You cannot conclude that every lambda capturing `this` leaks**: it depends on where the callback is stored, unsubscription support, and the lifetimes of the involved objects.

## 13. Concurrent Callbacks and Shared Mutable State Risks

A callback can be right sequentially yet wrong when an API invokes it concurrently:

```java
java.util.List<Integer> output =
        new java.util.ArrayList<>();

numbers.parallelStream()
        .forEach(number -> output.add(number));
```

`ArrayList` is not safe for concurrent `add` calls from multiple workers; the result can drop elements, throw errors, or end up in an unintended order. Replacing a sequential loop with `parallelStream().forEach(...)` is not a semantically harmless refactor.

### 13.1. Use Collectors for Their Intended Purpose

```java
java.util.List<Integer> doubled = numbers.parallelStream()
        .map(x -> x * 2)
        .collect(java.util.stream.Collectors.toList());
```

For an input source with **encounter order** like a `List` and a pure `map`, the Stream collector takes responsibility for constructing and combining result structures per contract. This differs from multiple threads calling `add` directly on the same external `List`.

Do not assume `Collectors.toList()` always returns an immutable `List` or a specific `List` implementation; the API makes no such guarantee.

### 13.2. `AtomicInteger` Is Safe at the Operation Level, Not Pure

```java
java.util.concurrent.atomic.AtomicInteger counter =
        new java.util.concurrent.atomic.AtomicInteger();

numbers.parallelStream().forEach(
        n -> counter.incrementAndGet());
```

`incrementAndGet` is atomic on the counter. However, the callback **writes shared state**, so it is not pure; which increment corresponds to which element is not deterministic in encounter order. If you need to **count elements**, `numbers.parallelStream().count()` states the intent clearly and can be optimized by the API.

### 13.3. Side Effects in `Stream.peek` Are Not a Business Mechanism

```java
numbers.stream()
        .peek(n -> auditPort.record(n))
        .count();
```

Here `auditPort` is an illustrative I/O port. Under valid Stream optimizations (especially when the element count can be derived directly from the source), intermediate callbacks like `peek` **may not be called at all** even though the terminal operation returns the right result. Short-circuiting and parallel execution also alter invocation counts and ordering in other pipelines.

Therefore, **do not use `peek` to guarantee auditing, notifications, or database writes for every element**. Separate pure computation from I/O steps that have explicit contracts.

### 13.4. Visibility and Data Snapshots at Boundaries

A callback running on another thread does not automatically ensure that reading multiple mutable fields sees **the same logical version**. An `AtomicReference<ImmutableConfig>` can publish a complete snapshot atomically. Still, if the callback calls `currentConfig.get()` multiple times, consecutive calls may observe different versions.

Reading the snapshot **once** in the shell and capturing an immutable value object ensures the callback processes a single consistent input, provided snapshot creation and publication follow the Java Memory Model and I/O boundaries.

## 14. Exceptions and Failures: Synchronous and Asynchronous Paths Differ

A callback can throw errors whether it is pure or effectful. What matters is **where the error goes**.

### 14.1. Synchronous Callbacks Can Throw Directly to the Caller

```java
static int execute(
        int value,
        java.util.function.IntUnaryOperator callback
) {
    return callback.applyAsInt(value);
}

try {
    execute(-1, x -> {
        if (x < 0) {
            throw new IllegalArgumentException("negative");
        }
        return x * 2;
    });
} catch (IllegalArgumentException expected) {
    // Caught at the execute call site.
}
```

This snippet uses an **input-deterministic** error. Checking and throwing an exception involves no hidden I/O by itself; a system can still choose to return a `Result` instead of throwing to simplify composition.

### 14.2. Callback Failures in a Future Cause the Stage to Fail

```java
CompletableFuture<Integer> future =
        CompletableFuture.completedFuture(-1)
                .thenApply(x -> {
                    if (x < 0) {
                        throw new IllegalArgumentException(
                                "negative");
                    }
                    return x * 2;
                });
```

`future` completes **exceptionally**. When calling `join()`, the caller may receive a `CompletionException` wrapping the actual cause. Putting a `try/catch` around **stage registration** is not a general way to catch failures occurring **after the registration method has returned**.

### 14.3. Handling Failures as Data

```java
CompletableFuture<Integer> result =
        future.handle((value, error) -> {
            if (error != null) {
                return -1; // Illustrative fallback policy.
            }
            return value;
        });
```

In a real system, returning `-1` may collide ambiguously with valid values. A better design is:

```text
Result<Quote, QuoteError> =
    Success(Quote)
  | Failure(QuoteError)
```

This is the **Result** model; standard Java 8 **does not include a generic `Result<T,E>`**. Applications can define one or choose a library with a suitable contract. Crucially, **do not mask a timeout as "not found" or "zero price."**

### 14.4. `whenComplete` to Observe, `handle` to Transform Both Success and Failure

```java
CompletableFuture<Integer> observed =
        future.whenComplete((value, error) -> {
            // Example: telemetry or cleanup; effectful.
        });

CompletableFuture<String> classified =
        future.handle((value, error) ->
                error == null ? "OK" : "FAILED");
```

`whenComplete` normally preserves the previous stage's result/exception if the action throws nothing, whereas `handle` produces a **new result** from both success and failure paths. Do not assume that attaching a no-op `whenComplete` means the error has been handled.

### 14.5. Exceptions Inside Error-Handling Callbacks

If a `handle` or `whenComplete` callback itself throws an exception, the downstream stage may also complete exceptionally per the API's rules. When designing an error handler, ask **whether it is allowed to throw new errors** and whether the caller knows how to observe them.

### 14.6. A Callback May Be Skipped Because the Prior Stage Failed

```java
CompletableFuture<Integer> failed =
        new CompletableFuture<>();

CompletableFuture<Integer> mapped =
        failed.thenApply(x -> x * 2);

failed.completeExceptionally(
        new IllegalStateException("load failed"));
```

`mapped` does not invoke the mapper `x -> x * 2` because there is no successful value; the dependent stage fails instead. Consequently, never use a pure `thenApply` mapper for "cleanup that must run on both success and failure."

## 15. Retries: A Callback Can Be Invoked Multiple Times

A system may re-run a callback on transient failures:

```java
static <T> T retryOnce(
        java.util.function.Supplier<T> task
) {
    try {
        return task.get();
    } catch (RuntimeException first) {
        return task.get(); // May invoke a second time.
    }
}
```

This is only a **minimal synchronous illustration** to highlight invocation counts, not a production retry policy: it performs no error classification, time bounds, jitter/backoff, or interrupt handling.

### 15.1. Pure Callbacks Are Usually Easier to Retry

If `task` merely computes `square(7)` from immutable values, invoking it twice yields the same result and mutates no external state. Retrying may cost extra CPU, yet it will not trigger duplicate money transfers.

### 15.2. I/O Callbacks Can Cause Effects Before Throwing

```java
retryOnce(() -> {
    remotePayment.charge(paymentRequest);
    return receipt;
});
```

`remotePayment`, `paymentRequest`, and `receipt` are illustrative components. If the first attempt **already charged the account** but the response timed out, the callback may throw and the second attempt **charges again**. This is an **at-least-once invocation** issue requiring idempotency/transaction/reconciliation protocols from the receiving system.

**No callback or Future API creates an exactly-once business effect by itself** merely because the call is wrapped in a lambda.

### 15.3. Defining Retry Boundaries

A sound design must specify:

- Which errors are retryable and which are not?
- Are attempt counts and total duration bounded?
- If the client cancels, do retries stop?
- Is the same request ID / idempotency key reused, or is a new one generated?
- Does the callback retain state from the previous attempt?
- Is there a need to detect **server succeeded while client saw failure**?

Whenever a callback is passed to a `retry` mechanism, treat it as **able to run multiple times** unless the contract guarantees otherwise.

### 15.4. Memoization and Retry Are Different

**Memoization** seeks to reuse results for identical inputs. **Retry** actively re-executes an operation after failure. For pure callbacks, both are straightforward to reason about; for callbacks reading live state or performing I/O, the two mechanisms can produce differing results or duplicate side effects.

## 16. Cancellation and Timeouts: Cancelling a Future Does Not Undo Side Effects

A `CompletableFuture` represents completion state for a computation, yet **cancelling a future** and **halting the underlying task** are not the same concept.

### 16.1. `cancel` Does Not Guarantee the Worker Stops Running

```java
CompletableFuture<Integer> future =
        CompletableFuture.supplyAsync(
                () -> longRunningCalculation(),
                executor
        );

boolean cancelled = future.cancel(true);
```

`longRunningCalculation` is an illustrative computation. `CompletableFuture.cancel` has its own semantics: the `mayInterruptIfRunning` argument **is not used to interrupt execution**, because `CompletableFuture`'s implementation does not track running worker threads via interruption the way `FutureTask` can. A worker may keep running; side effects that already happened **are not automatically rolled back**.

If you need to cancel an active task, you must design **cooperative cancellation**, resource closing, interrupt handling, or dedicated cancellation APIs appropriate to the executor and I/O driver.

### 16.2. A Deadline Does Not Make an Already-Sent Operation Disappear

Suppose the shell has a policy "wait at most 2 seconds for the user":

```text
0s: send payment request
2s: client times out waiting and displays timeout
3s: server returns committed result
```

A caller-side timeout **does not prove the server has not executed the transaction**. You need idempotency keys, transaction status tracking, and lookup/reconciliation mechanisms. Do not assign the meaning "failed, safe to retry blindly" just because a future timed out.

### 16.3. Java 8 and Timeout Utilities

`CompletableFuture.orTimeout` and `completeOnTimeout` were added in **Java 9**, **not Java 8**. In Java 8, you can use `get(timeout, unit)` to bound **how long the calling thread waits**, or arrange timeouts using a separate scheduler. However, `get(timeout)` throwing `TimeoutException` to the caller **does not cancel** the computation itself.

```java
try {
    Quote quote = future.get(
            2, java.util.concurrent.TimeUnit.SECONDS
    );
} catch (java.util.concurrent.TimeoutException timeout) {
    // Timed out waiting; do not infer work has stopped.
}
```

This is a shortened snippet: `Future.get` also throws `InterruptedException` and `ExecutionException`, so production code must catch or declare them. If a thread is interrupted, typically you must preserve interrupt status and perform proper cleanup.

### 16.4. Listener Lifecycle

A registered event callback can keep receiving events until:

- The receiver supports unregistration and we call unsubscribe.
- The object or event source is reclaimed.
- The framework closes the subscription or scope.

If the API provides a subscription handle:

```java
Subscription subscription =
        eventSource.subscribe(this::handleEvent);

// When the owner is no longer alive:
subscription.close();
```

`Subscription` and `eventSource` are illustrative interfaces. The contract must state whether `close` also discards callbacks **already queued but not yet executed**; you cannot deduce that from the name `close`.

## 17. Registration Callbacks, Callback Invocation, and Reentrancy

**Reentrancy** occurs when an operation is in progress and gets called again before the original call finishes. Synchronous callbacks can trigger this situation:

```java
// COUNTEREXAMPLE for API structure:
statefulService.update(value, updated -> {
    statefulService.update(updated, again -> {
        // May re-enter the same service while it is still updating.
    });
});
```

If `update` holds a lock or an "updating" state, a callback calling back into `update` can cause deadlocks, unbounded recursion, or observation of temporary broken invariants. Never assume a callback **always executes after the service has exited the registration call**.

### 17.1. Do Not Invoke Callbacks While an Object Is Half-Updated Unless Allowed by Contract

```java
// COUNTEREXAMPLE:
this.current = partialState;
callback.accept(partialState); // Callback may re-enter the service.
this.current = completedState;
```

If the callback re-enters and reads `this.current`, it observes `partialState`. A safer design is to **construct the complete immutable state first**, publish it under an appropriate protocol, and then invoke the callback at an invariant-consistent point — or explicitly specify interim states.

### 17.2. Avoid Holding Locks Across External Callbacks Whenever Possible

If you invoke a **caller-supplied function** while holding a lock, the callback might block, re-enter, or acquire locks in a different order, leading to deadlocks or uncontrolled latency. A commonly considered pattern is:

```text
lock
  update invariants
  capture immutable event/snapshot
unlock

invoke callback(event)
```

However, moving the callback outside the lock **can reorder events** across multiple threads. If the domain requires a total ordering, add a queue, sequence numbers, or an ordered publication protocol. No single trick of "always call after unlock" guarantees every property.

### 17.3. A Callback Might Unregister Itself

A listener may want to unsubscribe while handling an event:

```java
// Pseudocode:
Subscription s = eventBus.subscribe(event -> {
    if (event.isFinal()) {
        // Allowed to unsubscribe inside the callback?
    }
});
```

If the listener list is mutated during iteration, `ConcurrentModificationException` or skipped callbacks can occur depending on implementation. An event-source API must define its **dispatch-time listener-mutation policy** and thread-safety guarantees. The `EventSource` example intentionally does not support concurrent mutation or unsubscription.

## 18. Ordering and Invocation Count Are Part of the Contract

A streaming or event-callback API does not necessarily equate **execution order** with **result order**.

### 18.1. Encounter Order vs. Execution Order

With an ordered `List` source:

```java
List<Integer> doubled = numbers.parallelStream()
        .map(x -> x * 2)
        .collect(Collectors.toList());
```

The elements in `doubled` preserve **encounter order** under the contract of an ordered Stream and matching collector, yet the callback `x -> x * 2` may run on different workers out of sequence.

Do not use `Thread.currentThread().getName()` or `println` inside `map` as evidence of business ordering. Logs can interleave even when the final result is ordered.

### 18.2. `forEach` vs. `forEachOrdered`

```java
numbers.parallelStream()
        .forEach(System.out::println); // Does not promise encounter order.

numbers.parallelStream()
        .forEachOrdered(System.out::println); // Follows encounter order.
```

`forEachOrdered` enforces encounter order when the source is ordered; that constraint can **reduce parallel speedup**. Both still have console-printing side effects; neither should serve as exactly-once business logic in the presence of errors or retries.

### 18.3. Short-Circuiting May Skip Calling the Callback

```java
boolean any = numbers.stream()
        .anyMatch(x -> x > 5);
```

`anyMatch` can stop as soon as a matching element is found. Never attach a side effect meant to "process every element" to a predicate because the API **does not promise full traversal of the source**. With a parallel Stream, additional elements may be evaluated before cancellation propagates; the API does not guarantee the evaluated subset matches sequential traversal.

### 18.4. Multiple Invocations Stem from Retries or Events, Not Functional Interfaces

`Consumer<Event>` does not dictate how many times `accept` runs. Click events can fire repeatedly, retries can re-invoke, or a service may reject registration. Choosing the right parameter type is only the **first step**; the API must document **lifecycle, completion, and invocation counts**.

## 19. Asynchronous, Parallel, and Non-Blocking

These three concepts are often conflated:

**Asynchronous:** the client initiates or registers work and can continue with other steps; the result is delivered via callback, future, event, or another completion mechanism.

**Parallel:** multiple pieces of work can **execute simultaneously across multiple processing resources**. A multi-worker executor or parallel stream enables parallelism, though overhead and ordering constraints still matter.

**Non-blocking:** an operation does not make the calling thread wait **at that moment**, or uses I/O that does not occupy a thread while waiting, depending on the API definition. A function returning a Future quickly might still perform **blocking I/O on a worker thread**.

### 19.1. A Future Does Not Prove Underlying I/O Is Non-Blocking

```java
CompletableFuture<Report> future =
        CompletableFuture.supplyAsync(
                () -> blockingRepository.loadReport(),
                ioExecutor
        );
```

`blockingRepository` and `ioExecutor` are illustrative components. The caller is typically not blocked once scheduling succeeds, yet an `ioExecutor` worker thread can be tied up waiting on the database. **Offloading blocking I/O to a thread pool does not turn a blocking I/O driver into non-blocking I/O**.

### 19.2. CPU-Bound and I/O-Bound Work Need Different Policies

- **CPU-bound:** pure computation consuming CPU; worker counts typically relate to CPU core counts and workload characteristics.
- **I/O-bound:** workers wait on network or disk; pool sizing, connections, deadlines, queues, and backpressure must be managed.
- **UI/event loop:** heavy computation or blocking I/O generally should not run on dedicated event-handling threads.

No single shared executor suits all workloads; a thread pool can saturate if thousands of blocking callbacks are submitted without bounds.

### 19.3. Callbacks Do Not Automatically Provide Backpressure

An event source might emit 100,000 events/second while a listener can consume 5,000 events/second. If every event immediately schedules a callback, the queue can grow without bound.

```text
Producer: 100,000 events/s
        |
        v
Queue (grows continuously if unbounded)
        |
        v
Consumer: 5,000 events/s
```

You need an explicit policy — **bounded queues, rejection, batching, dropping/coalescing, demand signaling, or backpressure** — matching requirements. Using callbacks or `CompletableFuture` **does not solve rate control on its own**.

### 19.4. Asynchronous Overhead Is Not Always Beneficial

For a trivial calculation like `x -> x + 1`, scheduling each element onto an executor can cost far more than running it inline. For tiny operations, creating thousands of `CompletableFuture` instances can raise allocation, queue contention, and context switching.

**Choose async when you genuinely need orchestration, responsiveness, or meaningful concurrency**, not just because it looks "more modern" than synchronous callbacks.

## 20. Separating Functional Core and Imperative Shell with Callbacks

A clear, easy-to-reason-about architecture has two parts:

```text
       IMPERATIVE SHELL
    read config, DB, clock
              |
              v
      immutable snapshots
              |
              v
        FUNCTIONAL CORE
     pure eligibility/quote
              |
              v
       Result / Decision
              |
              v
       IMPERATIVE SHELL
   save, send, audit, retry
```

Callbacks still appear on both sides, but **their contracts differ**.

### 20.1. Pure Core Callbacks

```java
static <T, R> java.util.List<R> mapList(
        java.util.List<T> source,
        java.util.function.Function<? super T, ? extends R> mapper
) {
    java.util.List<R> result = new java.util.ArrayList<>();
    for (T item : source) {
        result.add(mapper.apply(item));
    }
    return java.util.Collections.unmodifiableList(result);
}
```

The higher-order function `mapList` **can behave as a pure computation** if:

- `source` and its elements remain stable during traversal.
- `mapper` is pure.
- No mutable accumulator is exposed before completion.
- The returned result does not let callers mutate shared elements back into input data; if output elements are mutable and shared, ownership must also be checked.

Because `Function` **does not encode purity**, the Java signature above cannot enforce the second condition at compile time. One practical approach is to **document the callback contract clearly** and verify it through code review and tests.

### 20.2. Shell Callbacks

```java
// Illustrative API with asynchronous result.
paymentGateway.submitPayment(
        request,
        result -> paymentLog.record(result)
);
```

`paymentGateway` and `paymentLog` are I/O ports. This callback has side effects; error handling, retry/idempotency, and execution thread context must be defined. If recording an important audit entry fails, the program needs an actual guarantee mechanism (such as an appropriate transaction or outbox), not merely a hope that the callback will always run.

### 20.3. Pure Callbacks Can Be Reused in Both Modes

```java
java.util.function.Function<Order, Quote> compute =
        order -> calculateQuote(order, rule);

Quote immediate = compute.apply(order);

CompletableFuture<Quote> later =
        CompletableFuture.supplyAsync(
                () -> compute.apply(order),
                executor
        );
```

`Order`, `Quote`, `rule`, and `calculateQuote` come from the Section 9 problem. **The exact same computation is reused**, while scheduling is decided by the caller.

### 20.4. An Injected Dependency Is Not Automatically a Pure Value

```java
static boolean eligible(
        Order order,
        java.util.function.Supplier<PricingRule> currentRule
) {
    return order.quantity()
            >= currentRule.get().minimumQuantity();
}
```

If `currentRule.get()` reads live configuration, the computation still has a hidden input via **mutable content read at invocation time**. Passing a `Supplier` may help with **testing via fakes**, yet it does not turn the logic pure.

A clearer option:

```java
PricingRule snapshot = ruleProvider.currentSnapshot();
boolean accepted = eligible(order, snapshot);
```

Here `eligible(Order, PricingRule)` is the existing pure core, while `currentSnapshot()` is the effectful read in the shell.

### 20.5. Functional Interfaces Describe Shapes, Not an Effect System

Other languages or libraries distinguish `IO<A>`, `Task<A>`, `Future<A>`, or effect types to declare operations interacting with the environment. Java's `Function<T,R>` and `Supplier<T>` **only specify invocation shapes**, not "no I/O." Do not place expectations on the type system that it was not designed to enforce.

## 21. Deterministic Callback Testing Without `Thread.sleep`

Tests for asynchronous behavior easily become flaky if they rely on "wait 100 ms and hope the callback ran." Prefer **deterministic coordination points**:

### 21.1. Testing Synchronous Callbacks with an Event List

```java
java.util.List<String> events = new java.util.ArrayList<>();

events.add("before");
twice(5, x -> events.add("value=" + x));
events.add("after");

java.util.List<String> expected =
        java.util.Arrays.asList(
                "before", "value=5", "value=5", "after"
        );

if (!events.equals(expected)) {
    throw new AssertionError("Unexpected callback order");
}
```

`twice` is the synchronous function defined in Section 3. No thread or sleep is needed: the result verifies **the synchronous and invoke-twice contract**.

### 21.2. Testing Deferred Completion with an Incomplete `CompletableFuture`

```java
CompletableFuture<Integer> pending =
        new CompletableFuture<>();
java.util.concurrent.atomic.AtomicInteger calls =
        new java.util.concurrent.atomic.AtomicInteger();

CompletableFuture<Integer> mapped =
        pending.thenApply(x -> {
            calls.incrementAndGet();
            return x + 1;
        });

if (calls.get() != 0 || mapped.isDone()) {
    throw new AssertionError("Callback ran too early");
}

pending.complete(9);
if (mapped.join() != 10 || calls.get() != 1) {
    throw new AssertionError("Completion wrong");
}
```

This test actively **controls when `pending` completes**, rather than depending on machine timing. It does not prove a new thread was created; that distinction is precisely what matters.

### 21.3. Testing Callbacks Scheduled on a Supplied Executor

For contracts requiring **scheduling via an executor**, unit tests can supply a **manual executor**:

```java
final class ManualExecutor implements java.util.concurrent.Executor {
    private final java.util.List<Runnable> queued =
            new java.util.ArrayList<>();

    @Override
    public void execute(Runnable task) {
        queued.add(task); // Store only; do not run immediately.
    }

    int queuedTasks() {
        return queued.size();
    }

    void runAll() {
        java.util.List<Runnable> batch =
                new java.util.ArrayList<>(queued);
        queued.clear();
        for (Runnable task : batch) {
            task.run();
        }
    }
}

ManualExecutor executor = new ManualExecutor();
CompletableFuture<Integer> future =
        CompletableFuture.supplyAsync(() -> 42, executor);

if (future.isDone() || executor.queuedTasks() != 1) {
    throw new AssertionError("Scheduling contract");
}
executor.runAll();
if (future.join() != 42) {
    throw new AssertionError("Task result");
}
```

This is a **single-threaded unit-test pattern** verifying that a task is queued and executes when the test explicitly calls `runAll`. It is not a thread-safe or production executor. If a pipeline creates **new async stages after running a batch**, a single `runAll` call may not drain subsequent queues; the test must drive the deterministic number of steps or use a test executor built for that progression.

### 21.4. Testing Real Multithreading with Synchronization Primitives

When testing a specific race or ordering, use `CountDownLatch` or `CyclicBarrier` to coordinate:

```java
java.util.concurrent.CountDownLatch entered =
        new java.util.concurrent.CountDownLatch(1);
java.util.concurrent.CountDownLatch release =
        new java.util.concurrent.CountDownLatch(1);

Runnable worker = () -> {
    entered.countDown();
    try {
        release.await();
    } catch (InterruptedException interrupted) {
        Thread.currentThread().interrupt();
        return;
    }
    // Continue processing after the test releases the latch.
};
```

This is a structural outline without creating threads or an executor yet. Real tests must **bound wait timeouts**, ensure `release.countDown()` runs in cleanup, and shut down the executor to avoid hanging tests. Never treat one successful race test run as proof that all execution schedules are safe.

### 21.5. Testing Exceptions Along the Failure Path

A failing `thenApply` stage can be checked via `handle`:

```java
CompletableFuture<String> result =
        CompletableFuture.<Integer>completedFuture(-1)
                .thenApply(x -> {
                    if (x < 0) throw new IllegalArgumentException();
                    return x;
                })
                .handle((value, error) ->
                        error == null ? "ok" : "failed");

if (!"failed".equals(result.join())) {
    throw new AssertionError("Exception propagation");
}
```

Here the stage before `handle` has type `Integer`, while the handled output is `String`. The test does not depend on scheduler timing when using an already-completed future and a handler following `CompletionStage` semantics.

### 21.6. Testing Purity Independently of Scheduling

Given identical immutable `Order` and `PricingRule`:

```java
Quote a = calculateQuote(order, rule);
Quote b = calculateQuote(order, rule);

if (!a.equals(b)) {
    throw new AssertionError("Pure core is not repeatable");
}
```

That test proves one case of **value behavior**, not that the whole program lacks hidden I/O. Combine dependency inspection with boundary cases, property-based tests, and integration tests.

### 21.7. Async Tests Must Know Exactly What They Are Verifying

| What You Want to Test | Appropriate Technique | What Not to Infer |
|---|---|---|
| Sync callback runs twice | Record events and compare order | Every callback API is sync |
| Deferred callback has not run yet | Incomplete `CompletableFuture` | A thread was created |
| API schedules via executor | ManualExecutor / spy executor | Production workers behave identically to test |
| Stage completes properly | Future completion and `join` in test | All callbacks run on the same thread |
| Errors propagate properly | `handle` or inspect exceptional completion | Real I/O never fails |
| Specific race condition | Latch/barrier with timeout | Full concurrency correctness is proven |
| Pure core | Same input → same output, verify inputs unchanged | Callback is called once by every caller |

## 22. Adapting Traditional Callback APIs to `CompletableFuture`

An older Java library might use the shape:

```java
interface LegacyCallback<T> {
    void onSuccess(T value);
    void onError(Throwable error);
}

interface LegacyApi<T> {
    void start(LegacyCallback<T> callback);
}
```

Clients want to compose operations with other futures instead of nesting callbacks. An adapter can be built in the shell:

```java
static <T> CompletableFuture<T> toFuture(
        LegacyApi<T> api
) {
    Objects.requireNonNull(api, "api");
    CompletableFuture<T> future = new CompletableFuture<>();

    try {
        api.start(new LegacyCallback<T>() {
            @Override
            public void onSuccess(T value) {
                future.complete(value);
            }

            @Override
            public void onError(Throwable error) {
                future.completeExceptionally(
                        Objects.requireNonNull(
                                error, "error")
                );
            }
        });
    } catch (RuntimeException registrationError) {
        future.completeExceptionally(registrationError);
    }

    return future;
}
```

This illustrative snippet can live alongside the interfaces above with `CompletableFuture` and `Objects` imported. It adapts **a callback protocol** into **a single-completion future**.

### 22.1. The Callback Might Run Inside `start`

`api.start(callback)` might invoke `onSuccess` immediately if data is cached. By the time `toFuture` returns, `future` is already complete. When network access is required, it may complete later.

The adapter **must not assume** the future is incomplete when returned, nor that the callback always runs on another thread.

### 22.2. What If the Library Invokes the Callback Twice?

`CompletableFuture.complete` returns a boolean: `true` if this call transitioned the future to completed, `false` if it was already completed earlier. The adapter above ignores that boolean; thus the future captures **the first completion**, yet **it does not fix a contract-violating legacy library**.

If duplicate callback invocation is a serious bug, you can:

- Check the boolean return value to detect, emit telemetry, and report errors out-of-band after completion.
- Fix the adapter/source to enforce a single completion.
- Choose an explicit lifecycle and unsubscribe API if it is actually a **multi-event stream**, rather than forcing every event into one future.

Do not use a `CompletableFuture<T>` to model an **unbounded stream of events** and expect all events to be preserved; a future delivers **one completion result**.

### 22.3. What If a Callback Reports `onSuccess(null)`?

`CompletableFuture.complete(null)` is valid; the future completes normally with a `null` value. If the domain forbids `null`, the adapter should validate and convert it into a meaningful error. Do not assume `onSuccess(null)` means `Optional.empty()` unless the legacy API defines that contract.

### 22.4. What If Registration Throws After the Callback Already Succeeded?

A poorly designed legacy API might call `onSuccess` and then throw a `RuntimeException` before `start` returns. The adapter has already completed the future with success; `completeExceptionally` afterward returns `false`. You must **define an explicit policy** when protocol violations occur — you cannot "un-complete" an already completed `CompletableFuture`.

This illustrates that **the issue is not lambda syntax**, but the **event and state contract** of the source API.

### 22.5. Cancellation Needs Its Own Adapter

If the caller invokes `future.cancel(...)`, `LegacyApi` may still be running and invoke the callback later. To genuinely propagate cancellation to the source, the legacy API must expose a **cancellation mechanism** (subscription handle, request handle, cancel token), and the adapter must wire both sides together properly.

### 22.6. From Callback Hell to Data Composition

With two dependent operations:

```java
CompletableFuture<Customer> customerFuture =
        toFuture(customerApi);

CompletableFuture<Quote> quoteFuture =
        customerFuture.thenCompose(
                customer -> loadQuoteAsync(customer)
        );
```

`customerApi`, `Customer`, `Quote`, and `loadQuoteAsync` are illustrative components. `thenCompose` keeps the structure of **a single future of a result**, rather than nesting `onSuccess` callbacks inside one another. Still, if `loadQuoteAsync` performs I/O, the whole chain remains **effectful**; it is simply orchestrated more cleanly.

## 23. Choosing an API Design: Callback, Future, or Returning a Value?

Do not choose solely because "this framework uses callbacks." First identify the **nature of the result**:

| Need | Often Suitable Shape | What Must Be Clarified |
|---|---|---|
| Compute result immediately from immutable inputs | `R compute(T input)` | Purity, errors, complexity |
| Pass processing rule for multiple elements | `List<R> map(List<T>, Function<T,R>)` | Invocation count, source stability, order |
| Run deferred work on an executor | `CompletionStage<R> computeAsync(T)` | Executor, errors, cancellation |
| Receive one async result | One-shot callback or `CompletableFuture<R>` | Success/error, exactly-one completion |
| Receive many events over time | Listener / subscription / stream | Unsubscribe, backpressure, ordering, lifecycle |
| Complete an I/O command | `CompletionStage<CommitResult>` | Transaction, idempotency, retry |
| Call sequential failable task | `Result<R,Error>` or exception | Error semantics; do not treat I/O as pure |
| Compute lazily on caller demand | `Supplier<R>` | When `get` runs, cached vs. recomputed per call |

### 23.1. A Good API Clarifies Temporal Responsibilities

Compare:

```java
void loadCustomer(String id, Consumer<Customer> callback);
```

with:

```java
CompletionStage<Customer> loadCustomerAsync(String id);
```

The first API lacks an **error channel** if it only has a `Consumer`; the callback might run or never run, and scheduling cannot be inferred. The second API represents completion, failure, and composition more clearly in its type, yet still requires **documentation on executor, deadlines, cancellation, and thread affinity**.

### 23.2. A Future Is Not Always the Best API

If the computation is merely `x * 2`, a function returning `int` directly is simpler and more efficient than `CompletableFuture<Integer>`. A Future makes sense when the caller must **not block inline**, when the result arrives later, or when composing with other async work.

### 23.3. One-Shot Callbacks Differ from Multi-Event Streams

```text
fetchOnce(id):
    one completion: Success(value) or Failure(error)

subscribeChanges(id):
    event 1, event 2, ..., event N, ...
    optionally a separate complete/error signal
```

A `CompletableFuture` fits the first scenario better than the second. A multi-event source needs a **subscription protocol** or appropriate reactive stream specifying invocation counts, backpressure, unsubscription, and terminal errors.

### 23.4. Asynchronous Results Do Not Guarantee Commit Order

Two futures can complete in a different order than their requests were sent. If the domain requires "update A then update B," you must **chain dependencies** or use a suitable transaction/protocol, rather than launching both Futures and merely waiting for both to finish.

### 23.5. I/O Callbacks Must Not Bleed into `equals`, `hashCode`, or Pure Predicates

Methods like `equals` and `hashCode` must remain stable for use in collections; having them perform I/O callbacks or fetch live data can break `HashMap` key lookup while introducing blocking or failures in unexpected places. Similarly, a `filter` predicate should operate on stable snapshots rather than querying a repository per element unless the contract explicitly calls for it.

## 24. Common Misconceptions

| False Claim | Accurate Explanation |
|---|---|
| "Using a lambda means it is async" | Lambdas represent functions; `apply`/`forEach` can call them synchronously |
| "Callbacks always run after registration returns" | APIs may invoke callbacks immediately when a result is already ready |
| "Callbacks always run on another thread" | It can be the same thread; `thenApply` promises no dedicated worker |
| "Async is always parallel" | A single-threaded event loop can be asynchronous |
| "Returning a Future means non-blocking I/O" | A worker thread may still block inside the I/O driver |
| "`Future.join` does not block" | `join` can block the caller until completion |
| "A lambda callback is pure" | A callback can read live config or update a DB |
| "`final` parameters captured by a lambda are immutable" | A `final` reference can still point to a mutable object |
| "`AtomicInteger` makes a callback pure" | Atomic operations are thread-safe, yet still produce side effects |
| "Using `thenApplyAsync` guarantees faster execution" | Scheduling has overhead and the executor may be busy |
| "`thenCompose` creates a new thread by itself" | It flattens Future-returning stages; scheduling depends on the stage and Async variants |
| "Callbacks run exactly once" | Retries, events, Streams, or contracts can yield 0 or n calls |
| "`peek` is always invoked for every element" | Optimizations or short-circuiting can skip the callback |
| "Cancellation rolls back HTTP or database work" | Cancelling completion does not undo already-executed effects |
| "Timeout means the server did not commit" | The server may complete after the client times out |
| "Retrying a money-charging callback is safe" | Idempotency, transactions, or reconciliation are required |
| "Switching to `parallelStream` is an equivalent refactor" | Execution order and side effects may differ |
| "An unmodifiable `List` is a complete snapshot" | It may view a mutable source; ownership/copying is needed |
| "Calling external callbacks under a lock is always safe" | Risks reentrancy, deadlocks, and latency |
| "A completed Future proves I/O was persisted" | Depends on whether the adapter awaits commit/ack and its error contract |

### 24.1. A Quick Classification Example

```java
// A
numbers.forEach(x -> System.out.println(x));

// B
numbers.stream().map(x -> x * x)
        .collect(Collectors.toList());

// C
CompletableFuture.supplyAsync(
        () -> calculateQuote(order, rule), executor);

// D
CompletableFuture.runAsync(
        () -> remoteGateway.send(event), executor);
```

| Example | Callback? | Scheduling | Pure Callback? |
|---|---|---|---|
| A | Yes, `Consumer` | Synchronous in sequential `forEach` | No, prints to console |
| B | Yes, `Function` | Lazy, then runs during `collect` on sequential Stream | Yes, with `int` and pure `x*x` |
| C | Yes, `Supplier` | Asynchronous via executor | Yes, if Order/Rule are immutable and core does no I/O |
| D | Yes, `Runnable` | Asynchronous via executor | No, calls gateway |

Do not use this table to declare that every `Stream.map` is pure or every `CompletableFuture.supplyAsync` runs on a different thread without checking the executor contract. Each example is classified by its **specific behavior**.

### 24.2. Confusing "Void Functions" with Callbacks

A directly invoked `void save()` method is not necessarily a callback; a callback is distinguished by **behavior passed or registered for another party to decide when to invoke**. Conversely, a value-returning `Function<T,R>` passed to a higher-order function is still a callback.

### 24.3. Confusing Lambda Creation Time with State Read Time

```java
final java.util.Map<String, Integer> config =
        new java.util.HashMap<>();
config.put("rate", 10);

java.util.function.IntUnaryOperator f =
        x -> x + config.get("rate");

config.put("rate", 20);
System.out.println(f.applyAsInt(5)); // 25.
```

Creating a lambda **does not deep-snapshot the Map's contents**. The callback reads the Map at execution time. Under multithreading, a mutable `HashMap` needs synchronization or prior snapshotting; this snippet illustrates **single-threaded behavior only**.

## 25. Practice Exercise: Refactoring an API Mixing Callbacks with External State

To test this mindset, consider a legacy API:

```java
interface LegacyOrderService {
    void calculate(
            String orderId,
            java.util.function.Consumer<Quote> onResult
    );
}
```

An illustrative implementation:

```java
// Pseudocode describing the legacy system:
void calculate(String orderId, Consumer<Quote> onResult) {
    Order order = repository.load(orderId);
    PricingRule rule = config.currentRule();
    Quote quote = calculateQuote(order, rule);
    audit.record(orderId);
    onResult.accept(quote);
}
```

This API has a **callback**, yet:

- It does not state whether the callback **runs synchronously or asynchronously**.
- There is no error channel when `repository.load` fails.
- `config.currentRule()` is a mutable data source absent from `calculateQuote`'s explicit inputs if fetched implicitly.
- `audit.record` is separate I/O that can fail.
- It does not state whether the callback runs once or multiple times.
- If the callback throws an exception, who catches it? Has `audit` already recorded?
- If run asynchronously, are `Order`/`PricingRule` captured immutably?

### 25.1. Stage A — Classify Along the Three Axes

Before modifying anything, answer:

1. **Callback:** Is `onResult` a callback? Yes: passed to the service to be invoked.
2. **Scheduling:** Can we conclude async? **No**; the example implementation calls the callback directly after calculating, while the interface publishes no scheduling contract.
3. **Purity:** Is `onResult` pure? **Impossible to know** without the consumer's implementation. Is `calculate` pure? No: it reads repository/config and writes audit logs.

**Checkpoint:** Do not confuse "a function taking a callback" with "a function reading a DB is pure just because it returns `void`."

### 25.2. Stage B — Extract the Pure Core

```java
static Quote calculateQuote(
        Order order, PricingRule rule
);
```

Contract:

- `Order` and `PricingRule` are immutable snapshots.
- Identical input value pairs produce identical `Quote`s.
- No reading clocks, repositories, or mutable globals.
- No mutating inputs, emitting events, or logging.
- Overflow and rounding policies are defined.

**Checkpoint:** This function can be tested with in-memory inputs without threads or databases.

### 25.3. Stage C — Give I/O Boundaries Typed Errors

At the design level:

```text
loadOrder(orderId): CompletionStage<Result<Order,LoadError>>
loadRules(): CompletionStage<Result<PricingRule,ConfigError>>

calculateQuote(order, rule): Quote

publishQuote(quote): CompletionStage<PublishResult>
```

These are conceptual signatures: `Result` is not part of the Java 8 standard library, so the application must define one or select an appropriate library. Not every read must be async; if the real repository is blocking, a dedicated synchronous API can be used and orchestrated explicitly.

**Checkpoint:** Distinguish **order not found**, **invalid config**, **DB timeout**, and **business-rejected Quote**. Never collapse all cases into `null`.

### 25.4. Stage D — Choose a Scheduling Contract

If the domain requires async, one possible shape is:

```java
CompletionStage<QuoteResult> calculateAsync(String orderId);
```

`QuoteResult` is a tagged result type. Document clearly:

- Executor/thread context for downstream callbacks.
- How timeouts, cancellation, and lifecycle are managed.
- Where the rule snapshot is selected.
- Whether auditing is mandatory before completion or best-effort.
- If a step fails, which stage reflects that failure?

If the operation is small, purely computational, and already has all inputs, a **synchronous** API `Quote calculateQuote(Order, Rule)` is simpler to understand.

### 25.5. Stage E — Avoid Invoking Handlers Against Half-Built State

A caller's callback might **call back into the service**. Therefore, before publishing a result:

- Build the complete `Quote` value object.
- Avoid holding shared locks across external callbacks unless an explicit contract governs it.
- Do not assume the callback will never throw exceptions.
- Do not mutate data referenced by the callback.
- When event ordering must be guaranteed, define sequence numbers or a queue contract.

**Checkpoint:** A one-shot callback API should specify "completed exactly once" at the **callback protocol level**; that is still **not an exactly-once database effect guarantee**.

### 25.6. Stage F — Write Tests Without `sleep`

Test suggestions:

1. Call `calculateQuote` twice with identical value inputs and compare `Quote` by value.
2. Test a synchronous callback appending to a `List`; assert the events appear before the call returns.
3. For an incomplete `Future`, assert the downstream stage has no result yet.
4. Explicitly `complete` the `Future` to assert the callback runs once.
5. Use a manual executor to verify scheduling.
6. Inject a fake repository returning errors to verify failure paths.
7. Use fake config snapshots version 1/2 to confirm each decision uses the intended version.
8. For I/O-sending callbacks, test error handling and idempotency via adapter/integration tests; do not use a single unit test as proof of exactly-once delivery.

### 25.7. Practice Exercise Evaluation Rubric

| Criterion | Suggested Weight | Sign of Mastery |
|---|---:|---|
| Accurate 3-axis classification | 20% | Does not conflate callback, async, and pure |
| Pure core and value inputs | 20% | Reads no hidden state; inputs immutable |
| Async scheduling contract | 15% | States executor/threads and completion |
| Errors / cancel / retry | 15% | Classifies failures; does not promise I/O undo |
| Callback lifecycle | 10% | Invocation count, unsubscribe/reentrancy clear |
| Testing | 15% | Manually driven futures, boundary and error tests |
| Readability / performance | 5% | Clear API; does not async-wrap tiny computations |

A strong solution **does not need many lambdas**. It needs to make clear to API consumers **which party owns decisions about timing, results, data, and side effects**.

## 26. Review Checklist for a Callback-Accepting API

Before introducing a callback or `Future` into a business API, verify:

1. **Why a callback?** Is it for configurable behavior, lazy evaluation, event handling, or async execution?
2. **Behavior shape:** Should it be `Function`, `Predicate`, `Consumer`, `Supplier`, `Runnable`, or a domain-named interface?
3. **Pure vs. effectful:** Is the callback required to avoid I/O/side effects, or allowed to act as a command?
4. **Inputs:** Are immutable value objects/snapshots passed, or mutable references?
5. **Timing:** Invoked immediately, upon consumption, on event arrival, or upon Future completion?
6. **Count:** 0/1/n, retries, duplicate notifications, short-circuiting?
7. **Threads:** Same-thread, UI thread, dedicated executor, or unspecified?
8. **Parallelism/reentrancy:** Can two callbacks run concurrently or call back into the API?
9. **Ordering:** Is there an encounter-order or total-ordering guarantee?
10. **Errors:** What may the callback throw, how can the future fail, and who observes errors?
11. **Cleanup:** Is there unsubscription, cancellation, closing, and leak prevention?
12. **Timeouts:** Caller-wait timeout vs. actually stopping underlying I/O?
13. **Retries/idempotency:** Side effects may occur before failure; what prevents duplicates?
14. **Backpressure:** Can producers outpace consumers; are queues bounded?
15. **Blocking:** Is blocking code running on an unsuitable executor/thread?
16. **Testability:** Can callbacks be driven deterministically via futures, manual executors, or fake clocks without `sleep`?
17. **Equivalence:** Does a refactor alter callback order, count, or side effects?
18. **Performance:** Does per-item scheduling justify its overhead compared to sequential processing?

### 26.1. A Concise Code-Review Question

> Given the same input data, can this callback return a different result or trigger a different effect? If so, is that driven by **data sources**, **invocation timing**, **thread/execution schedule**, or **side effects**? What contract does the API use to express those factors?

A question like this exposes real bugs instead of debating "whether lambdas or callback-style is more modern."

### 26.2. Decisions to Document in API Documentation

```text
API: fetchQuoteAsync(orderId)

Result:
  CompletionStage<QuoteResult>

Threading:
  I/O on dedicated pool; continuations depend on caller's choice
  of thenApply/thenApplyAsync and executor

Lifecycle:
  One completion result per invocation

Failures:
  NotFound / BusinessRejected / InfrastructureError
  have dedicated channels and do not turn timeouts into NotFound

Cancellation:
  Cancelling the future may not cancel already-sent I/O

Idempotency:
  Commit step uses a request key enforced by storage

Pure core:
  calculateQuote(OrderSnapshot, PricingRuleSnapshot)
```

This is an **illustrative documentation format**, not a mandatory Java standard. Its value lies in making assumptions previously hidden inside callbacks explicit and checkable.

## 27. Self-Check Exercises

The questions below test **both conceptual meaning and reasoning from code**. When answering, do not merely label something "async" or "pure"; state **why**, along with any assumptions about the source or inputs if needed.

**Question 1.** What is a callback? Must a callback run on a different thread?

**Question 2.** How does a higher-order function differ from an ordinary function? Is a function that **returns a function** without invoking any callback still a higher-order function?

**Question 3.** Classify `apply(x -> x * 2, 4)` when `apply` invokes `operation.applyAsInt` immediately and returns. Is this callback, async, or pure?

**Question 4.** What kind of callback does `numbers.forEach(System.out::println)` use? Is it pure, and is it asynchronous by default?

**Question 5.** Does `Supplier<Integer> s = () -> 42` spawn a thread when declared? When does the computation happen?

**Question 6.** With `Stream.map(x -> x * 2)` having no terminal operation yet, has the callback necessarily executed? Why is lazy evaluation not synonymous with async?

**Question 7.** A callback `x -> x + rate.get()` reads `AtomicInteger rate`. Why is it impure even though it only reads and `rate` is declared `final`?

**Question 8.** A callback returns `x * 2` while also incrementing `AtomicInteger calls`. Why is comparing return values alone insufficient to conclude referential transparency?

**Question 9.** Must a `Consumer<T>` always have side effects? Must a `Function<T,R>` always be pure?

**Question 10.** Does `Predicate.and` create threads? Is the second predicate always invoked?

**Question 11.** Does `Optional.empty().map(f)` invoke `f`? What does this show about callback invocation counts?

**Question 12.** In `CompletableFuture.supplyAsync(supplier, executor)`, what supplies the async aspect? Is `supplier` pure by default?

**Question 13.** An async operation returns a Future; the caller immediately calls `join()`. Can the caller block? Are async and non-blocking synonymous?

**Question 14.** Compare `thenApply(f)` and `thenApplyAsync(f, executor)` in terms of callbacks and scheduling contracts. Can you assert `thenApply` always runs on a different thread?

**Question 15.** In `CompletableFuture.completedFuture(5).thenApply(x -> x + 1)`, can the callback run immediately when `thenApply` is called?

**Question 16.** A callback `loadQuote(customer)` returns `CompletableFuture<Quote>`. If used with `thenApply` on a customer future, what is the result type? What does `thenCompose` change?

**Question 17.** How does `thenAccept` differ from `thenApply`? Should `thenAccept` be used to record financial transactions without an idempotency protocol?

**Question 18.** Does `whenComplete` automatically convert every exceptional completion into a success? What can `handle` do differently?

**Question 19.** A synchronous callback throws `IllegalArgumentException`, and a callback inside `thenApply` throws the same exception. Through what paths does the caller typically observe each failure?

**Question 20.** If the prior stage has failed, is a `thenApply(x -> x * 2)` mapper invoked? If cleanup must run on both success and failure, what kind of callback should you consider?

**Question 21.** In Java, a lambda captures `final int[] holder = {7}` and reads `holder[0]`. After `holder[0]` changes to 9, does the callback see the old or new value? How do you capture a stable value?

**Question 22.** Why can a listener capturing `this` and registered on an application-lifetime event bus cause a memory leak?

**Question 23.** A callback is invoked from inside its own registration call (*synchronous reentrancy*). What risks arise if the service holds a lock or has incomplete invariants?

**Question 24.** Is `parallelStream().forEach(output::add)` safe with an external `ArrayList`? If you want to build a result `List`, what should you do?

**Question 25.** `AtomicInteger.incrementAndGet()` is thread-safe at the operation level. Does that make a callback calling it pure?

**Question 26.** What is the difference between **encounter order** and **execution order**? Which order can `parallelStream().map(f).collect(toList())` over an ordered source preserve?

**Question 27.** Why should you avoid using `peek(auditPort::record)` to guarantee auditing for all elements? Give at least two reasons.

**Question 28.** A retry wrapper can call a `Supplier` twice. If the callback issues a charge command and the first attempt committed on the server before timing out, what can happen? What mechanism is required?

**Question 29.** Does `CompletableFuture.cancel(true)` guarantee the executing thread is interrupted or a database operation is rolled back?

**Question 30.** In Java 8, what does `future.get(2, SECONDS)` do? Does it stop the computation upon timeout? Which Java version introduced `orTimeout`/`completeOnTimeout`?

**Question 31.** An event source emits 100,000 events/second while the consumer handles 5,000 events/second. Can callbacks or Futures alone prevent the queue from growing unboundedly?

**Question 32.** Why can a thread pool used for blocking I/O still tie up workers waiting on the network even though the API returns a Future very quickly?

**Question 33.** A callback-style API sometimes calls `onSuccess` immediately and sometimes later. When adapting it to `CompletableFuture`, can callers assume the future is always incomplete upon return?

**Question 34.** If a legacy API invokes `onSuccess` twice, how does `CompletableFuture.complete` behave? Does that automatically fix the source API's contract?

**Question 35.** What problem does an API accepting only `Consumer<Quote> onResult` have when the operation can time out or find no data?

**Question 36.** One API fetches **a single quote**, while another subscribes to **many price updates**. Which shapes should each use and why?

**Question 37.** Distinguish the purity of `calculateQuote(Order, Rule)` from the asynchrony of `calculateAsync(Order, Rule, Executor)`. Can the same logic serve both modes?

**Question 38.** A unit test uses `Thread.sleep(200)` and then asserts a callback ran. Why is it prone to flakiness? Propose two more reliable testing approaches.

**Question 39.** A callback returns the right result yet invokes HTTP inside a value object's `equals`. What failures can this cause in `HashMap` or `HashSet`?

**Question 40.** List at least six items that belong in the contract documentation of an asynchronously executed callback API.

<details>
<summary>Answers and Explanations</summary>

1. A callback is a function/behavior **passed or registered for the receiving component to decide when to invoke**. It can run on the same thread, immediately inside the current call, or be scheduled later; a different thread is not required.
2. A higher-order function takes a function as an argument **or returns a function**. `add(amount) -> (x -> x + amount)` is a higher-order function even though it does not invoke a callback when creating the function.
3. `x -> x * 2` is a pure callback, invoked **synchronously** by `apply`; there is no asynchrony unless `apply` schedules it. The callback-accepting function is a higher-order function.
4. `System.out::println` is a `Consumer`; printing to the console is a **side effect**. Standard sequential `List.forEach` invokes the callback during the current call and is not asynchronous by default.
5. No. Creating a `Supplier` only creates/stores behavior; `get()` triggers computation when invoked. No thread is automatically spawned by lambda syntax.
6. No. `map` is a lazy intermediate operation; a terminal operation like `collect` consumes the pipeline. Callbacks can run synchronously when the terminal operation runs, so lazy differs from async.
7. `rate.get()` reads external mutable state; the same `x` can produce different outputs when `rate` changes. `final` fixes the reference, not the mutability inside `AtomicInteger`.
8. Because two calls increment the counter twice, differing from replacing calls with a constant value; **observable behavior** changed despite identical numeric outputs.
9. Neither is required. `Consumer` is commonly used for side effects yet can be a no-op; `Function` is commonly used for transformations yet can call databases or log. Functional interfaces **do not encode purity**.
10. `Predicate.and` composes logic without scheduling. By short-circuiting, the second predicate **is not invoked** when the first returns false.
11. No. On an empty `Optional`, the mapper has no value to process; the callback is invoked 0 times. Invocation count is governed by **API semantics**, not by the lambda.
12. `supplyAsync` and the `Executor` determine asynchronous submission. `Supplier` is a callback that may be pure or effectful depending on its body.
13. Yes. `join` blocks the caller if the result is not ready yet. Asynchrony describes how results are coordinated, whereas non-blocking describes specific wait/I/O properties; they are not synonymous.
14. Both take value-transforming callbacks. `thenApply` **promises no new thread**; `thenApplyAsync` uses async execution with the specified executor. An executor controls execution policy and does not guarantee a dedicated OS thread per callback.
15. Yes. When the prior stage is already complete, `thenApply` can execute immediately during attachment and return an already-completed future. Never assume callbacks are always deferred.
16. `thenApply` on a `Customer` future with a future-returning function produces `CompletableFuture<CompletableFuture<Quote>>`. `thenCompose` flattens it into `CompletableFuture<Quote>`.
17. `thenApply` returns a new value for downstream stages; `thenAccept` consumes the value and returns a `Void` stage. Neither provides exactly-once effects; financial writes require transactions and idempotency.
18. No. `whenComplete` mainly observes success/error without mapping to a new value/type; `handle` can transform both outcomes into a new result or fallback.
19. Synchronous: exceptions typically propagate directly out of the API call running the callback. Async stage: the future completes exceptionally, and the caller observes errors via `handle`/`exceptionally`/`join` or `get` and their wrapper exceptions.
20. A `thenApply` mapper does not run when the prior stage fails. Use `whenComplete`/`handle` or a cleanup mechanism with a proper contract; remember cleanup actions themselves can fail and need error handling.
21. The lambda reads `holder[0]` at invocation time, so it sees **9** after the update. To freeze it, assign `final int captured = holder[0]` and capture `captured`; for mutable objects, take an appropriate deep snapshot.
22. The listener references the lambda, which captures `this`. If the event bus outlives the owner, it keeps the owner alive in memory. Explicit unsubscription, lifecycle management, or framework-appropriate weak/scoped handling is needed.
23. The callback may re-enter the service while invariants are incomplete, observing half-updated state, causing recursion, or deadlocking on lock ordering. Establish clear state/lock boundaries and reentrancy contracts.
24. No. `ArrayList` is not thread-safe for concurrent `add`, and parallel `forEach` does not promise encounter order. Use a stateless `map` and `collect(Collectors.toList())` with proper ordering, or thread-safe/owned collectors.
25. No. `incrementAndGet` mutates an external counter, which is a side effect. Atomic/thread-safe does not mean pure.
26. Encounter order is the logical order of elements in the source/result; execution order is when callbacks run on workers. With an ordered Stream and suitable `List` collector, output preserves encounter order even as callbacks execute interleaved.
27. `peek` can be skipped by optimizations or short-circuiting, and callbacks can execute in unintended order in parallel pipelines. Furthermore, if I/O fails or retries, `peek` provides no exactly-once guarantee. Auditing belongs in the shell with its own contract.
28. The account may be **charged twice** when the callback re-runs. You need an idempotency key enforced by storage/gateway, error-aware retry policies, status checks, and reconciliation after timeouts.
29. No. `CompletableFuture.cancel` does not use `mayInterruptIfRunning` to interrupt the executing task, and it does not roll back already-executed side effects. Explicit cancellation and transaction protocols are required.
30. `get(2, SECONDS)` bounds **how long the caller waits** and can throw `TimeoutException`; it does not halt the computation. `orTimeout`/`completeOnTimeout` were added in **Java 9**.
31. No. Callbacks and Futures do not create backpressure automatically. You need bounded queues, demand signaling, batching, dropping/coalescing, or another policy to prevent unbounded memory growth.
32. `supplyAsync` may simply move a **blocking repository call** onto a pool. Workers remain occupied waiting on the driver/network; returning a Future quickly to the caller does not prove non-blocking I/O.
33. No. The callback may complete the future immediately inside `start`. The adapter and callers must accept both already-completed and later-completed futures.
34. `complete` returns `true` on the first completion and `false` once the future already has a result; the future keeps the first result. That does not make a multi-completion source compliant; violations should be detected and resolved if critical.
35. `Consumer<Quote>` models only receiving a `Quote`, lacking representations for errors/not-found/timeouts and leaving invocation count unstated. Prefer a callback with `Result`, a dedicated error channel, or `CompletionStage<QuoteResult>` with a clear contract.
36. A single result fits `CompletionStage<Result>` or a one-shot callback. Multiple events over time call for listeners/subscriptions or streams with explicit lifecycle, ordering, backpressure, and terminal completion/error channels.
37. `calculateQuote` only transforms input snapshots into a `Quote`, so it can be pure. `calculateAsync` orchestrates scheduling via an Executor and Future, introducing orchestration effects; **the same pure core** works in both modes.
38. Sleep depends on CPU speed, OS scheduler, and CI load; tests can falsely time out or pass by coincidence. Use manually completed `CompletableFuture`s, a manual executor, or latches/barriers with timeouts and cleanup.
39. Equality may block on I/O, fail/time out, change across comparisons, break `hashCode` consistency, and make Map/Set lookups unpredictable. Value equality should rely only on stable immutable data already present.
40. At least six of: invocation timing, invocation count, thread/executor context, ordering guarantees, reentrancy/concurrency rules, error propagation, cancellation behavior, timeouts, data ownership/snapshots, retries/idempotency, unsubscription/lifecycle, and backpressure.

</details>

## 28. Takeaways

- A **callback** is behavior passed or registered for a receiver to invoke; it **does not inherently mean asynchronous**.
- **Scheduling** is an independent choice: a callback may run immediately, lazily, on an event, on an event loop, or via an executor. **Async does not automatically mean parallel or non-blocking I/O**.
- **Purity** is a separate choice/contract: a callback may be pure, or it may read mutable state, log, call APIs, and mutate the external world.
- **Functional interfaces describe only call shapes**; `Function`, `Consumer`, `Supplier`, and `Runnable` encode neither purity nor thread safety.
- **`thenApply` does not promise a dedicated thread**; `thenApplyAsync` defines executor-based scheduling; `thenCompose` flattens a future-returning callback. `join` can block the calling thread.
- **Invocation counts and timing depend on the API**: callbacks may run 0, 1, or many times, synchronously reentrantly, short-circuited, or retried. Never use Stream callbacks for exactly-once auditing.
- **Capturing a `final` reference does not freeze a mutable object.** Pass immutable snapshots/value objects into the pure core, keep I/O in the shell, and protect ownership across async boundaries.
- **Exceptions, cancellation, timeouts, and retries require explicit contracts**. A failed future is not a directly thrown exception; cancelling a Future does not stop I/O; retrying can repeat already-executed side effects.
- **Test with explicit completions, latches, or manual executors**, not `Thread.sleep` and guesses about scheduler timing.
- **Choose API shapes by the nature of the work**: return values for immediate computation, Futures for a single async result, subscriptions for streams of events, and transactions/idempotency for critical business side effects.

The core mindset of this lesson is **asking the right question for each axis**: "Is behavior being passed?", "Who calls it, when, and where?", and "Does it depend on external state or cause side effects?". When those three questions are kept separate, callbacks become a clean tool for **composing higher-order functions**, while real-world concerns around asynchrony, resources, errors, and consistency are handled at the right boundaries.
