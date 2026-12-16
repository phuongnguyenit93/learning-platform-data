# Consumer, BiConsumer, and Side Effects Without Return Values

## 1. Why Do We Need a Functional Interface That Only Performs an Action?

In Functional Programming, we typically write functions that take data and **return new results**. For example, `String → String` normalizes a name or `Order → Invoice` calculates an invoice. Yet a Java application must also **do something** with those results: print reports, send notifications, save data, write logs, or update a UI.

Java provides two functional interfaces specifically for expressing an action that accepts data and **returns no value**:

- `Consumer<T>` accepts **one** argument of type `T`.
- `BiConsumer<T, U>` accepts **two** arguments of types `T` and `U`.

They reside in the `java.util.function` package, available since Java 8, and are commonly used with lambdas, method references, and APIs such as `Iterable.forEach`, `Map.forEach`, `Optional.ifPresent`, or `CompletableFuture.thenAccept`.

Example:

```java
import java.util.function.Consumer;

Consumer<String> display = message ->
    System.out.println("Message: " + message);

display.accept("Hello");
// Prints: Message: Hello
```

This lambda expression **has a `void` result**, even though internally it invokes a side-effecting method. It does not produce a new `String` value to pass forward through `map`.

Within the **FUNCTIONAL_PROGRAMMING** module, this lesson places `Consumer` and `BiConsumer` alongside pure functions, immutability, higher-order functions, composition, and reasoning about side effects. The goal is not to avoid every `Consumer`, but to **use them in the right places where actions belong**, while keeping the data-transformation core independently testable.

### Learning Objectives

After this lesson, you will be able to:

1. Describe the signatures and behavior of `Consumer.accept`, `BiConsumer.accept`, and `andThen`.
2. Distinguish `Consumer` from `Function`, `Predicate`, `Supplier`, and `BiFunction` based on **argument count and return type**.
3. Know when a `void` callback makes sense and when to return **immutable values** instead of mutating state.
4. Predict execution order when chaining Consumers, as well as what happens when a step throws an exception.
5. Use related Java APIs properly, especially `forEach`, `ifPresent`, and `CompletableFuture`.
6. Identify risks from capturing mutable state, parallel Streams, I/O failures, and retries.
7. Design a **functional core / imperative shell** with clear, testable effect interfaces.

## 2. Exact Signatures of Both Functional Interfaces

### 2.1. `Consumer<T>`

Core concept of the interface:

```java
@FunctionalInterface
public interface Consumer<T> {
    void accept(T value);

    default Consumer<T> andThen(
        Consumer<? super T> after
    ) {
        // Description: run this.accept(value), then
        // run after.accept(value) if the previous step succeeds.
        throw new UnsupportedOperationException("illustration");
    }
}
```

This is an **illustration of signature and intent**, not the actual JDK implementation source code. The real `Consumer` has exactly one abstract method to implement: `void accept(T t)`; `andThen` is a default method, so it does not break functional interface status.

Notation:

```text
Consumer<T>
    accept : T → void

One input value
    ──────> Action / effect
    ──────> No result value to pass downstream
```

We can write the lambda in two forms:

```java
Consumer<String> log1 = message ->
    System.out.println(message);

Consumer<String> log2 = message -> {
    System.out.println("BEGIN");
    System.out.println(message);
    System.out.println("END");
};
```

For `Consumer`, an expression lambda like `message -> System.out.println(message)` is valid because `println` is a statement expression returning `void`. For multi-statement bodies, use a `{ ... }` block.

### 2.2. `BiConsumer<T, U>`

`BiConsumer` accepts **two** input values:

```java
import java.util.function.BiConsumer;

BiConsumer<String, Integer> printQuantity =
    (product, quantity) ->
        System.out.println(product + ": " + quantity);

printQuantity.accept("Book", 3);
// Prints: Book: 3
```

Signature:

```text
BiConsumer<T, U>
    accept : (T, U) → void
```

`BiConsumer` also has a default `andThen` method, where the subsequent callback must accept **the same two arguments** with compatible types.

### 2.3. "Two Arguments" Does Not Mean "Two Return Values"

```java
BiConsumer<String, Long> printPayment =
    (accountId, amountVnd) ->
        System.out.println(accountId + " paid " + amountVnd);
```

`String` and `Long` are **two input types**, not two output types. Every call to `accept` returns `void`. If you want to compute and return a pair of new values, use `BiFunction<T,U,R>` or a function returning a record with two fields.

## 3. Comparison Table of Familiar Functional Interfaces

| Interface | Abstract method | Function shape | Purpose |
| --- | --- | --- | --- |
| `Supplier<T>` | `T get()` | `() → T` | Supply a value |
| `Consumer<T>` | `void accept(T)` | `T → void` | Perform an action with one value |
| `BiConsumer<T,U>` | `void accept(T,U)` | `(T,U) → void` | Perform an action with two values |
| `Function<T,R>` | `R apply(T)` | `T → R` | Transform one value |
| `BiFunction<T,U,R>` | `R apply(T,U)` | `(T,U) → R` | Transform from two values |
| `Predicate<T>` | `boolean test(T)` | `T → boolean` | Check a condition |
| `UnaryOperator<T>` | `T apply(T)` | `T → T` | Transform within the same type |
| `Runnable` | `void run()` | `() → void` | Run an action taking no arguments |

Comparing them on an order-list problem:

```java
import java.util.function.*;

record Order(String id, long amountVnd, boolean paid) {}

Function<Order, String> selectId = Order::id;

Predicate<Order> isPaid = Order::paid;

Consumer<Order> printOrder = order ->
    System.out.println(order.id());

BiFunction<Long, Long, Long> addAmounts =
    Long::sum;

BiConsumer<String, Long> printAmount =
    (id, amount) -> System.out.println(id + ": " + amount);
```

`selectId.apply(order)` produces a `String`; `isPaid.test(order)` produces a `boolean`; `printOrder.accept(order)` only performs an action.

**You cannot use `Consumer` where a `Function` is needed.** For instance, `Stream.map` requires a result-returning transformation, so a callback that merely prints to the screen is not a function `Order → String`.

## 4. `void` and Side Effects: Related, Not Identical

### 4.1. `void` Means Returning No Result

In Java, `void` indicates the call has no result value to assign or pass onward:

```java
Consumer<String> print = System.out::println;

print.accept("Hello");

// Invalid:
// String text = print.accept("Hello");
```

However, a `void` signature **does not guarantee** that the callback produces a side effect.

```java
Consumer<String> noOp = ignored -> {
    // Do nothing.
};

noOp.accept("Hello");
```

A `Consumer` can do nothing at all. Therefore, say: `Consumer` **is typically used to describe an effectful action**, not "every Consumer definitely has side effects."

### 4.2. A Side Effect Is Anything Observable Outside the Function's Return Value

Examples:

```java
Consumer<String> print = message ->
    System.out.println(message);        // I/O

Consumer<java.util.List<String>> clearList =
    list -> list.clear();                // Mutates input object
```

Both change state or create an observation outside a returned value. Other examples: writing files, sending HTTP requests, updating a GUI, writing to a database, mutating a shared counter.

In FP, a pure function typically exhibits:

- Deterministic result based on input values.
- No reading of hidden state that changes over time.
- No mutation of data owned by others.
- No I/O or externally observable effects.

**Do not equate "using a lambda" with "a pure function."** A lambda is merely syntax expressing a behavior that satisfies a functional interface.

### 4.3. `Consumer` Belongs at the Boundary of a Pure-Function System

Instead of mixing logging into computation, a well-designed layer can:

1. Compute values using `Function` or pure methods.
2. Validate results against business rules.
3. Call `Consumer` to perform actions **once the result is valid**.

```text
Input
  │
  ▼
Pure functions: compute / transform / validate
  │
  ▼
Value-based output
  │
  ▼
Consumer: print / write / send / update state
```

This is the intuition behind **functional core, imperative shell**: the core works with values, while the outer shell orchestrates side effects.

## 5. `accept` Does Not Return a Value for Chaining Like `map`

Consider a list of strings:

```java
import java.util.List;
import java.util.function.Consumer;
import java.util.function.Function;

List<String> names = List.of("an", "binh", "chi");

Function<String, String> upper = String::toUpperCase;

Consumer<String> print = System.out::println;

List<String> transformed = names.stream()
    .map(upper)
    .toList();

transformed.forEach(print);
```

Two distinct stages:

- `map(upper)` returns a new `Stream<String>` representing transformed values.
- `forEach(print)` performs the action and returns `void`.

If you try:

```java
// Invalid: forEach returns void, cannot continue with map.
// names.stream().forEach(print).map(upper);
```

This is not a "lack of power" in the API; it reminds us that **after performing a terminal effect**, there is no new Stream value left to continue transforming.

### 5.1. To Transform, Return a Value

```java
Function<String, String> normalize =
    input -> input.trim().toLowerCase();

List<String> normalized = names.stream()
    .map(normalize)
    .toList();
```

### 5.2. To Perform an Action, Use `Consumer`

```java
Consumer<String> displayNormalized =
    input -> System.out.println(input.trim().toLowerCase());

names.forEach(displayNormalized);
```

The second snippet prints values yet **does not produce a normalized list**. If a later step needs normalized data, the first approach expresses intent more clearly and is easier to test.

## 6. `Consumer.andThen`: Sequencing Two Actions in Order

`Consumer<T>` has the default method:

```java
Consumer<T> andThen(Consumer<? super T> after)
```

It creates a new `Consumer` that, when `accept(value)` is called, executes:

1. The initial Consumer with `value`.
2. The `after` Consumer with **the same `value`**.

Example:

```java
import java.util.function.Consumer;

Consumer<String> audit = message ->
    System.out.println("AUDIT: " + message);

Consumer<String> notify = message ->
    System.out.println("NOTIFY: " + message);

Consumer<String> both = audit.andThen(notify);

both.accept("order-created");

// AUDIT: order-created
// NOTIFY: order-created
```

Key point to understand accurately: `andThen` **does not pass the result of the first Consumer to the second Consumer**, because the first Consumer returns nothing. It passes **the same original argument** to both.

### 6.1. Distinguishing `Consumer.andThen` from `Function.andThen`

```java
import java.util.function.Function;

Function<String, String> trim = String::trim;
Function<String, Integer> length = String::length;

Function<String, Integer> trimThenLength =
    trim.andThen(length);

System.out.println(trimThenLength.apply("  AB  ")); // 2
```

With `Function`, the output of the first step becomes the input of the next step:

```text
Function:
    T ── f ──> R ── g ──> V
```

With `Consumer`:

```text
Consumer:
              ┌── first.accept(T)  ──> void
    T ────────┤
              └── after.accept(T)  ──> void
                 (runs after first)
```

Both `andThen` methods share the meaning "run after," yet have **different data flow shapes**.

### 6.2. If the First Consumer Throws an Exception

By contract, if the first Consumer **throws an exception**, the second Consumer **does not execute**.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Consumer;

List<String> events = new ArrayList<>();

Consumer<String> first = value -> {
    events.add("first");
    throw new IllegalStateException("failed");
};

Consumer<String> second =
    value -> events.add("second");

Consumer<String> chained = first.andThen(second);

try {
    chained.accept("x");
} catch (IllegalStateException exception) {
    System.out.println(exception.getMessage()); // failed
}

System.out.println(events); // [first]
```

Note: the side effect `events.add("first")` **already occurred** before the exception was thrown. `andThen` is not a transaction and performs no rollback.

### 6.3. `andThen(null)` Is Invalid

`andThen` requires a non-null subsequent Consumer; passing `null` throws `NullPointerException` when composing. If you want "no second action," use a no-op Consumer:

```java
Consumer<String> noOp = ignored -> {};

Consumer<String> combined = audit.andThen(noOp);
```

### 6.4. Does Chaining Actions Make Them Atomic?

No. `audit.andThen(notify)` only specifies **execution order**. If `audit` succeeds and `notify` fails, the system may have recorded the audit without sending the notification.

For critical workflows like payments, event publishing, and persistence, use dedicated mechanisms such as **outbox, transactions, idempotency, retries**, or compensating actions. Never infer transactional safety from `andThen` alone.

## 7. `BiConsumer.andThen`: Two Actions Sharing One Pair of Arguments

`BiConsumer<T,U>` has a similar default `andThen` method:

```java
import java.util.function.BiConsumer;

BiConsumer<String, Integer> logQuantity =
    (sku, quantity) ->
        System.out.println("LOG " + sku + "=" + quantity);

BiConsumer<String, Integer> displayQuantity =
    (sku, quantity) ->
        System.out.println("DISPLAY " + sku + ": " + quantity);

BiConsumer<String, Integer> both =
    logQuantity.andThen(displayQuantity);

both.accept("BOOK", 2);

// LOG BOOK=2
// DISPLAY BOOK: 2
```

Both receive the **same** `sku` and `quantity`. If the first callback throws an exception, the second does not run. If the second callback is `null`, composition fails.

### 7.1. Do Not Confuse `BiConsumer` with `BiFunction`

`BiFunction<T,U,R>` combines two inputs into **a single result**:

```java
import java.util.function.BiFunction;

BiFunction<Long, Integer, Long> lineTotal =
    (unitPriceVnd, quantity) ->
        Math.multiplyExact(unitPriceVnd, quantity.longValue());

long total = lineTotal.apply(120_000L, 2);
// 240000
```

Meanwhile:

```java
BiConsumer<Long, Integer> printLineTotal =
    (unitPriceVnd, quantity) ->
        System.out.println(
            Math.multiplyExact(unitPriceVnd, quantity.longValue())
        );

printLineTotal.accept(120_000L, 2);
// Prints 240000, does not return a long.
```

If downstream business logic needs `total`, `BiFunction` or a pure `calculateLineTotal` method is usually more appropriate.

## 8. `Iterable.forEach`: Running a Consumer Across Elements

`Iterable<T>` has the default method `forEach(Consumer<? super T> action)`. On a List:

```java
import java.util.List;

List<String> items = List.of("book", "pen", "notebook");

items.forEach(item ->
    System.out.println("Item: " + item)
);
```

An equivalent method reference, if the goal is only printing:

```java
items.forEach(System.out::println);
```

For an ordered `List`, `Iterable.forEach` by default executes elements in the iterator's iteration order unless an implementation overrides it with a different contract. Here, `List.of` has a well-defined encounter order.

### 8.1. Does `forEach` Modify the List?

`forEach` itself only invokes the callback. However, **the callback can mutate other objects**, including the list being iterated:

```java
import java.util.ArrayList;
import java.util.List;

List<String> values =
    new ArrayList<>(List.of("a", "b", "c"));

// Avoid:
// values.forEach(value -> values.add(value.toUpperCase()));
```

If the callback structurally modifies an `ArrayList` during iteration, it can trigger `ConcurrentModificationException` or violate iterator assumptions. This is not a valid way to "iterate and append elements simultaneously."

Instead, produce a new result:

```java
List<String> upper = values.stream()
    .map(String::toUpperCase)
    .toList();

// values is still [a, b, c].
// upper contains [A, B, C].
```

If the requirement is to **intentionally mutate the list**, use the appropriate API, such as `List.replaceAll(UnaryOperator<E>)`, which explicitly contracts in-place modification. Do not hide input mutation inside a generically named `Consumer`.

## 9. `Map.forEach`: The Classic Use Case for `BiConsumer`

`Map<K,V>` provides `forEach(BiConsumer<? super K, ? super V> action)`, because each entry in a Map is viewed as a **key–value** pair.

```java
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.function.BiConsumer;

Map<String, Integer> inventory = new LinkedHashMap<>();
inventory.put("BOOK", 3);
inventory.put("PEN", 5);

BiConsumer<String, Integer> display =
    (sku, quantity) ->
        System.out.println(sku + ": " + quantity);

inventory.forEach(display);

// BOOK: 3
// PEN: 5
```

Using `LinkedHashMap` in this example provides **insertion-order iteration** in its default configuration. Replacing it with `HashMap` gives no such iteration-order guarantee. Do not rely on a single run that happens to appear ordered to claim all Maps preserve insertion order.

### 9.1. The Two Arguments Are `key` and `value`

```java
inventory.forEach((key, value) -> {
    System.out.println("Key = " + key);
    System.out.println("Value = " + value);
});
```

If you want to **transform Map values** rather than merely perform a side effect, Java provides `Map.replaceAll(BiFunction<? super K, ? super V, ? extends V>)`; that method requires **a new value**, so it does not take a `BiConsumer`.

```java
Map<String, Integer> mutableInventory = new LinkedHashMap<>();
mutableInventory.put("BOOK", 3);

mutableInventory.replaceAll((sku, quantity) -> quantity + 1);
// BOOK -> 4
```

`replaceAll` is a **Map-mutating** operation, to be called intentionally on a structure allowed to be updated. `forEach` does not interpret a `void` callback as a value replacement.

### 9.2. Mutating a Map During `forEach` Is a Separate Concern

Do not add/remove entries of an ordinary `HashMap` or `LinkedHashMap` inside its own `forEach` callback if the collection's contract forbids it. To build a new result from a Map, iterate the source and insert into **another** Map owned by the function:

```java
Map<String, Integer> source = Map.of(
    "BOOK", 3,
    "PEN", 5
);

Map<String, Integer> doubled = new LinkedHashMap<>();

source.forEach((sku, quantity) ->
    doubled.put(sku, quantity * 2)
);
```

This example uses **local** mutation in `doubled` without modifying `source`, though the callback still has a local side effect. If an unmodifiable result without exposing the accumulator is desired, return a snapshot:

```java
Map<String, Integer> snapshot = Map.copyOf(doubled);
```

`Map.copyOf` creates an unmodifiable Map that forbids `null` keys/values; it **does not guarantee preserving `LinkedHashMap` iteration order**. Since `String` and `Integer` in the example are immutable, the snapshot has no deep-mutability issue.

## 10. `Optional.ifPresent` and `ifPresentOrElse`

`Optional<T>` represents a value that may be present or absent. It has APIs tied directly to `Consumer`.

### 10.1. `ifPresent(Consumer<? super T>)`

```java
import java.util.Optional;

Optional<String> email =
    Optional.of("user@example.com");

email.ifPresent(value ->
    System.out.println("Send to " + value)
);
```

The Consumer is called only when the Optional holds a value. On `Optional.empty()`, the callback does not run:

```java
Optional.<String>empty()
    .ifPresent(System.out::println);
// Prints nothing.
```

### 10.2. Distinguishing `ifPresent` from `map`

```java
Optional<String> raw =
    Optional.of("  HELLO  ");

Optional<String> normalized =
    raw.map(text -> text.trim().toLowerCase());

// normalized = Optional["hello"].
```

`Optional.map(Function)` produces a **new Optional** representing the transformed result. `ifPresent(Consumer)` merely runs an action and returns `void`.

```java
raw.ifPresent(System.out::println);
// Prints "  HELLO  "; does not produce a normalized Optional.
```

If you need to continue a pure pipeline, use `map`, `filter`, or `flatMap` depending on the result type. If you need a **final action**, `ifPresent` is a clear choice.

### 10.3. `ifPresentOrElse`

Since Java 9, `Optional.ifPresentOrElse` accepts a `Consumer` for the present branch and a `Runnable` for the empty branch:

```java
Optional<String> maybeEmail = Optional.empty();

maybeEmail.ifPresentOrElse(
    value -> System.out.println("Email: " + value),
    () -> System.out.println("No email")
);

// No email
```

Both branches perform actions and return no new result. If business logic needs a **default value**, look at `orElse`, `orElseGet`, or return a `Result` with error details; do not use `ifPresentOrElse` just to mutate an external variable and extract the result indirectly.

## 11. Stream: `forEach` Is a Terminal Operation

A Stream pipeline typically describes transformations first, executing only when a terminal operation runs. `Stream.forEach(Consumer<? super T>)` is a terminal operation: it triggers processing and returns `void`.

```java
import java.util.List;

List<String> items = List.of("book", "pen");

items.stream()
    .map(String::toUpperCase)
    .forEach(System.out::println);

// BOOK
// PEN
```

### 11.1. Ordering in Sequential and Parallel Streams

In a sequential stream over a List, simple examples often show element order. However, `Stream.forEach` **does not promise to preserve the pipeline's encounter order in all cases**, especially in parallel streams.

```java
import java.util.stream.IntStream;

IntStream.range(0, 10)
    .parallel()
    .forEach(System.out::println);

// May print numbers out of 0, 1, ..., 9 order.
```

If the action must follow the **encounter order** of an ordered stream, you can use `forEachOrdered`:

```java
IntStream.range(0, 10)
    .parallel()
    .forEachOrdered(System.out::println);

// Prints 0 through 9 in order for this ordered source.
```

`forEachOrdered` preserves encounter order when a defined order exists, yet it **does not guarantee all callbacks run on a single specific thread**, does not automatically make shared objects thread-safe, and may limit some parallelism benefits.

### 11.2. Streams Are Not Ideal for Triggering Mandatory Effects

Intermediate operations such as `map`, `filter`, and `peek` can be evaluated lazily or optimized away depending on the terminal operation. Placing side effects inside intermediate callbacks can lead to misunderstandings about when and how many times they execute.

```java
List<String> names = List.of("a", "b", "c");

long count = names.stream()
    .peek(System.out::println)
    .count();
```

Do not rely on `peek` always printing all three elements: a Stream can deduce its size without traversing every element in certain pipelines. `peek` is better suited for observation/debugging, not as a mandatory step for saving data or charging fees.

### 11.3. Non-Interference and Statelessness

Callbacks in Streams, especially when running in parallel, should avoid:

- **Interfering with the traversed source** (mutating the input collection inside a callback).
- **Depending on shared mutable state** across elements.
- **Assuming callback invocation order** when the API makes no guarantee.
- **Using exceptions as an undocumented control-flow protocol**.

If you only need to transform a list, prefer:

```java
List<String> upper = names.stream()
    .map(String::toUpperCase)
    .toList();
```

If you genuinely need to send values to an external system, separate the **data preparation** phase from the **I/O execution** phase.

## 12. Why Consumers with Shared State Are Dangerous in Parallel Streams

Look at a broken way to count elements:

```java
import java.util.stream.IntStream;

final int[] counter = {0};

IntStream.range(0, 100_000)
    .parallel()
    .forEach(value -> counter[0]++);

System.out.println(counter[0]);
// Not guaranteed to be 100000.
```

`counter` is an effectively final reference, yet `counter[0]` is mutable. The `++` operation consists of read, increment, and write; multiple threads can interleave and cause **lost updates**.

### 12.1. What `final` Does Not Guarantee

`final` on a reference variable **does not**:

- Freeze data inside the object.
- Make `counter[0]++` atomic.
- Automatically apply thread synchronization.
- Protect all invariants of a shared object.

Using an `AtomicInteger` can solve atomic increments for **a single counter**, yet the callback remains side-effecting, and multi-field business steps still need their own synchronization rules.

### 12.2. Counting/Summing with Terminal Operations

```java
long count = IntStream.range(0, 100_000)
    .parallel()
    .count();

long sum = IntStream.rangeClosed(1, 100)
    .parallel()
    .asLongStream()
    .sum();

System.out.println(count); // 100000
System.out.println(sum);   // 5050
```

When a terminal operation expresses the aggregation directly, we do not need to mutate a counter outside the pipeline.

### 12.3. A Thread-Safe Consumer Can Still Be Wrong in Business Logic

```java
import java.util.concurrent.atomic.AtomicInteger;

AtomicInteger processedCount = new AtomicInteger();

IntStream.range(0, 100)
    .parallel()
    .forEach(value -> processedCount.incrementAndGet());
```

The counter updates atomically, yet the program still performs effects on shared state. If the callback is used for payments, sending emails, or audit logging, thread safety of a counter does not make those effects **idempotent** or **transactional**. Choose abstractions according to the nature of the task, not merely whether the code finishes running.

## 13. A Classic Example: Losing Purity Because of `forEach`

Suppose we want to build a list of product labels:

```java
import java.util.ArrayList;
import java.util.List;

List<String> products = List.of("book", "pen");
List<String> labels = new ArrayList<>();

products.forEach(product ->
    labels.add(product.toUpperCase())
);
```

The code can work on a single thread, yet the callback mutates the accumulator `labels` outside the lambda. This is local mutation if the enclosing method owns `labels` completely and does not leak references while running; **it is not automatically wrong**.

Still, in this case, declaring the transformation with `map` is simpler and communicates intent better:

```java
List<String> labels = products.stream()
    .map(String::toUpperCase)
    .toList();
```

Comparison:

| Style | Meaning | Trade-off |
| --- | --- | --- |
| `forEach(labels::add)` | Calls Consumer to mutate result List | Accumulator sits outside callback; ownership must be managed |
| `map(...).toList()` | Maps values then collects results | Less mutable state exposed in the pipeline |

If a problem has complex early-exit logic or uses a mutable builder for performance, an **explicit local loop** can still be a good choice. Do not force `Consumer` to act as a value transformation merely to "write with lambdas."

## 14. `CompletableFuture.thenAccept`: Action After an Async Result

`CompletableFuture<T>` lets you express a step depending on a future result. When the callback needs to **return a new value**, use `thenApply(Function)`. When the callback only **performs an action**, use `thenAccept(Consumer)`.

```java
import java.util.concurrent.CompletableFuture;

CompletableFuture<String> source =
    CompletableFuture.completedFuture("order-123");

CompletableFuture<Integer> length =
    source.thenApply(String::length);

CompletableFuture<Void> printed =
    source.thenAccept(value ->
        System.out.println("Received: " + value)
    );

System.out.println(length.join()); // 9
printed.join(); // Wait for print action to finish or receive exception.
```

`thenAccept` returns `CompletableFuture<Void>`. `Void` here represents **no meaningful data result**; it still represents the **completion or failure** of the action stage.

### 14.1. `thenApply` and `thenAccept` Serve Two Contracts

```text
thenApply:
    CompletableFuture<T>
          │ Function<T,R>
          ▼
    CompletableFuture<R>

thenAccept:
    CompletableFuture<T>
          │ Consumer<T>
          ▼
    CompletableFuture<Void>
```

If you want to keep working with a transformed value, `thenApply` is the right choice. If you need to store or emit output via an effectful action, `thenAccept` expresses that at the boundary.

### 14.2. Does Not Mean the Callback Always Runs on Another Thread

The `thenAccept` variant **without the `Async` suffix** does not promise to spawn a new thread. The callback may run on the thread that completed the previous stage or the thread registering the continuation, depending on `CompletableFuture`'s state and semantics.

`thenAcceptAsync` requests asynchronous execution on the default or provided executor, yet **does not automatically make the callback thread-safe**.

```java
import java.util.concurrent.Executor;

void schedulePrint(
    CompletableFuture<String> source,
    Executor executor
) {
    source.thenAcceptAsync(
        System.out::println,
        executor
    );
}
```

The snippet above only shows the signature; real systems must retain or handle the returned `CompletableFuture<Void>` to observe failures.

### 14.3. If the Previous Stage Fails

If `source` completes **exceptionally**, the `thenAccept` callback **does not run**; the dependent stage also completes exceptionally. If the Consumer itself throws an exception, the dependent `CompletableFuture<Void>` can also complete exceptionally.

```java
CompletableFuture<String> failed = new CompletableFuture<>();
failed.completeExceptionally(
    new IllegalStateException("load failed")
);

CompletableFuture<Void> action =
    failed.thenAccept(System.out::println);

// Consumer prints nothing; action completes exceptionally.
```

Calling `join()` on a failed stage can yield a `CompletionException` wrapping the cause. You must design exception handling, timeouts, and retries rather than assuming `void` means "cannot fail."

## 15. `thenAcceptBoth` and `whenComplete`: Two Cases Taking Two Arguments

`BiConsumer` has a clear role in async APIs dealing with **two values** or **result–error** pairs.

### 15.1. `thenAcceptBoth`

`CompletableFuture.thenAcceptBoth` coordinates two successful stages and passes both results into a `BiConsumer`.

```java
CompletableFuture<String> orderId =
    CompletableFuture.completedFuture("O-001");

CompletableFuture<Long> totalVnd =
    CompletableFuture.completedFuture(240_000L);

CompletableFuture<Void> recorded =
    orderId.thenAcceptBoth(
        totalVnd,
        (id, amount) ->
            System.out.println(id + " => " + amount)
    );

recorded.join();
// O-001 => 240000
```

The two parameters of `BiConsumer` have **two distinct types**, inferred from the two futures. The action runs only when both stages succeed; if either stage completes exceptionally, the dependent stage lacks two successful values to supply to the callback.

### 15.2. `whenComplete`: Observing Result or Error

`CompletableFuture.whenComplete` accepts a `BiConsumer<? super T, ? super Throwable>`.

```java
CompletableFuture<String> task =
    CompletableFuture.completedFuture("OK");

CompletableFuture<String> observed =
    task.whenComplete((value, error) -> {
        if (error == null) {
            System.out.println("Success: " + value);
        } else {
            System.out.println("Failed: " + error.getMessage());
        }
    });

System.out.println(observed.join()); // OK
```

`whenComplete` is useful for observation actions such as logging, metrics, or appropriate cleanup. Unlike `handle(BiFunction<T,Throwable,U>)`, `whenComplete` **does not use the callback's return value to replace the stage result**; the dependent stage normally retains the source stage's result/exception, subject to rules regarding errors thrown by the action itself.

### 15.3. Understanding `null` Cases

When `whenComplete` is invoked:

- If the source succeeded, the `error` argument is `null`.
- If the source failed, the `value` argument is normally `null`.
- If `T` is allowed to be `null`, `value == null` is **not enough** to detect failure; you must check `error`.

```java
CompletableFuture<String> nullable =
    CompletableFuture.completedFuture(null);

nullable.whenComplete((value, error) -> {
    if (error == null) {
        System.out.println("Completed normally");
    }
}).join();
```

Similarly, if the action inside `whenComplete` itself throws an exception, the dependent stage may fail; if the source had already failed, the source's exception typically takes precedence per contract. Therefore, do not place risky operations or business recovery logic inside `whenComplete` without understanding the error-handling order.

### 15.4. When You Need to Recover with a Value

Use `handle` or appropriate recovery methods:

```java
CompletableFuture<Integer> parsed =
    CompletableFuture.<String>failedFuture(
        new IllegalArgumentException("missing")
    ).handle((value, error) ->
        error == null ? value.length() : 0
    );

System.out.println(parsed.join()); // 0
```

`handle` takes a `BiFunction` because it **returns a new value**. `whenComplete` takes a `BiConsumer` because it serves **observation/action** rather than returning a replacement value.

## 16. Method References and the `Consumer` Type

A method reference can satisfy `Consumer<T>` when the target call takes one argument and fits a position that **does not use the return value**.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Consumer;

Consumer<String> print = System.out::println;

List<String> output = new ArrayList<>();

Consumer<String> append = output::add;

append.accept("A");
append.accept("B");

System.out.println(output); // [A, B]
```

`List.add(E)` returns `boolean`, yet when used as the target of a `void`-returning functional interface, the return value **is discarded**. That is why `output::add` works as a `Consumer` even though `add` is not `void`.

**Consequence:** A `Consumer` signature prevents callers from seeing the `true/false` signal from the underlying method. If the return value carries important business information, do not choose `Consumer` just to discard it.

### 16.1. Method References Do Not Make an Action Pure

`output::add` still mutates the list. `System.out::println` still performs I/O. A method reference is simply **concise syntax** for the corresponding lambda.

### 16.2. When Can a Method Reference Mislead?

If the goal is transformation:

```java
List<String> upper = List.of("a", "b").stream()
    .map(String::toUpperCase)
    .toList();
```

Using `String::toUpperCase` as a `Function<String,String>` is right because it returns a new string. Using `forEach(String::toUpperCase)` merely calls the method and **discards the return value**, creating no uppercase list and leaving the original `String` unchanged.

```java
List<String> source = List.of("a", "b");

// Does not create an uppercase list:
source.forEach(String::toUpperCase);

// Correct for transformation goal:
List<String> transformed =
    source.stream().map(String::toUpperCase).toList();
```

Because `String` is immutable, calling `toUpperCase` while discarding the result yields no useful change.

## 17. `Consumer` with Checked Exceptions: Signature Declares No `throws`

`Consumer.accept` declares no checked exceptions. Consequently, a lambda used as a `Consumer` cannot throw an unhandled checked exception such as `IOException`.

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.function.Consumer;

// Does not compile without handling checked exception:
// Consumer<Path> printLines = path ->
//     Files.readAllLines(path).forEach(System.out::println);
```

`Files.readAllLines` declares `throws IOException`, so the error must be caught, wrapped according to contract, or handled through another abstraction.

One illustrative handling approach:

```java
Consumer<Path> printLines = path -> {
    try {
        Files.readAllLines(path)
            .forEach(System.out::println);
    } catch (IOException exception) {
        throw new java.io.UncheckedIOException(exception);
    }
};
```

This converts the checked exception into an unchecked exception. It **does not turn the error into a typed result**, and callers must know `UncheckedIOException` can occur.

### 17.1. When Failure Is an Expected Business Outcome

Instead of using `Consumer` as the core API, consider a function returning `Result<T,E>` or a dedicated result type:

```java
record DeliveryResult(
    boolean success,
    String errorCode
) {}

@FunctionalInterface
interface Sender {
    DeliveryResult send(String message);
}
```

This is only an illustrative type sketch; in real applications, use a sum type with distinct success/failure branches to avoid contradictory states such as `success = true` with a non-null `errorCode`.

**Principle:** If the caller must **make decisions based on the outcome of the action**, an API returning only `void` may be too impoverished. Do not force every fallible operation into `Consumer`.

## 18. Designing `Consumer` as Dependency Injection for Effects

A major benefit of `Consumer<T>` is allowing you to pass **the action to perform** into a method, separating computation from I/O.

Suppose an application generates a payment receipt from validated data.

### 18.1. Pure Computation Part

```java
record Purchase(
    String id,
    long unitPriceVnd,
    int quantity
) {}

record Receipt(
    String purchaseId,
    long totalVnd
) {}

static Receipt calculateReceipt(Purchase purchase) {
    if (purchase.id() == null || purchase.id().isBlank()) {
        throw new IllegalArgumentException("Missing purchase id");
    }

    if (purchase.unitPriceVnd() < 0 || purchase.quantity() <= 0) {
        throw new IllegalArgumentException("Invalid purchase values");
    }

    long total = Math.multiplyExact(
        purchase.unitPriceVnd(),
        purchase.quantity()
    );

    return new Receipt(purchase.id(), total);
}
```

`calculateReceipt` does not read a database, write files, or mutate shared state. For valid inputs without `long` overflow, it produces a deterministic result. Under this contract, input errors are expressed via exceptions; if validation errors are a frequent business branch, `Result<Receipt,ValidationError>` may be clearer.

### 18.2. Orchestration Layer Accepting a `Consumer`

```java
import java.util.Objects;
import java.util.function.Consumer;

static void processPurchase(
    Purchase purchase,
    Consumer<? super Receipt> sink
) {
    Objects.requireNonNull(sink, "sink");

    Receipt receipt = calculateReceipt(purchase);
    sink.accept(receipt);
}
```

Behavior:

1. Validates and calculates the receipt using a pure function.
2. **Only when calculation succeeds**, calls the `sink` action.
3. `sink` decides how to handle the effect: print, write to file, send to an API, or record in tests.

Usage:

```java
Purchase purchase = new Purchase("O-001", 120_000L, 2);

processPurchase(
    purchase,
    receipt -> System.out.println(
        receipt.purchaseId() + ": " + receipt.totalVnd()
    )
);

// O-001: 240000
```

This is a concrete way to structure **functional core, imperative shell**. `processPurchase` itself **is not pure** because it invokes `sink.accept`. Yet the calculation logic can be tested and reused without an I/O environment.

### 18.3. The Caller Decides the Effect Policy

Recording a receipt into a list during tests:

```java
import java.util.ArrayList;
import java.util.List;

List<Receipt> saved = new ArrayList<>();

processPurchase(
    new Purchase("O-002", 50_000L, 3),
    saved::add
);

System.out.println(saved.size());           // 1
System.out.println(saved.get(0).totalVnd()); // 150000
```

In tests, `saved::add` is a fake sink. Its statefulness is **intentional and confined to the test scope**.

### 18.4. Important Limitation: `void` Does Not Carry Persistence Results

If `sink` sends a record over the network, `Consumer.accept` only lets the caller know "the call returned normally" or "an exception was thrown"; it cannot carry a typed result for **saved ID, error code, or retry count**.

When feedback is needed:

```java
@FunctionalInterface
interface ReceiptRepository {
    String save(Receipt receipt);
}
```

A domain interface returning an ID may fit better than `Consumer<Receipt>`. When typed errors exist, use a `Result` type or an explicit exception policy. **Do not force an operation that returns results into a `Consumer` and then rely on external variables to read the result.**

## 19. `BiConsumer` Passes Context Alongside the Value

In many actions, the primary value alone is not enough; the callback needs extra context such as **ID, key, line number**, or event type.

```java
import java.util.function.BiConsumer;

BiConsumer<String, Receipt> recordReceipt =
    (requestId, receipt) ->
        System.out.println(
            "request=" + requestId
            + ", amount=" + receipt.totalVnd()
        );

Receipt receipt = new Receipt("O-100", 250_000L);

recordReceipt.accept("REQ-777", receipt);
```

`BiConsumer<String, Receipt>` clearly represents two inputs. Still, if both values always belong to **one business unit**, bundling them into a record can be easier to read and prevents swapping parameter order:

```java
record ReceiptEvent(
    String requestId,
    Receipt receipt
) {}

Consumer<ReceiptEvent> recordEvent = event ->
    System.out.println(
        event.requestId() + ": " + event.receipt().totalVnd()
    );
```

Both designs are valid:

- **BiConsumer** fits when an API naturally passes two separate values (such as `Map.forEach`).
- **Consumer with a record** fits when the pair forms a unified message/event that may be stored, passed around, or extended with more fields later.

Do not use `BiConsumer` merely to avoid creating a named record; choose the type that helps **callers understand the meaning** of the arguments.

## 20. Chaining Side Effects and Business Order Issues

An action may require multiple steps:

```java
Consumer<Receipt> audit = receipt ->
    System.out.println("AUDIT " + receipt.purchaseId());

Consumer<Receipt> notifyCustomer = receipt ->
    System.out.println("NOTIFY " + receipt.purchaseId());

Consumer<Receipt> afterPayment =
    audit.andThen(notifyCustomer);
```

### 20.1. Order Is Part of the Contract

`audit.andThen(notifyCustomer)` **differs from** `notifyCustomer.andThen(audit)` when effects are observable. For example, a customer could receive a notification before the audit is written, complicating failure tracing.

Composition laws of **pure functions** do not permit swapping the order of effectful actions. `Consumer` chaining has a well-defined order, yet **does not guarantee transactionality**.

### 20.2. What Happens When the Second Action Fails?

Suppose the audit step succeeds and the notification step fails. `afterPayment.accept(receipt)` throws the exception from the second step, yet the audit side effect has already occurred. Retrying the entire chain could record the audit twice.

Therefore, when reliability is needed:

- Use stable IDs / idempotency keys.
- Distinguish retryable failures from permanent failures.
- Persist progress state or use an outbox/queue per system design.
- Define partial-failure handling and compensation when needed.
- Avoid using `Consumer.andThen` as the sole mechanism for transactional workflows.

### 20.3. You Cannot "Recover Data" from an Already-Executed Consumer

A `Consumer` returns no value. If the next step must compute using **the execution outcome of the action**, a `void` signature is insufficient. Design a dedicated result type, such as `DeliveryOutcome`, `Result`, or `CompletableFuture<Result<...>>` if asynchronous.

## 21. `Consumer` and Laziness: Invocation Timing Matters

A `Consumer` is an object representing an action; **creating a `Consumer` does not execute the action**.

```java
Consumer<String> print = value ->
    System.out.println("Value: " + value);

// Nothing printed yet.
print.accept("A");
// Now it prints.
```

This distinguishes **registering a callback** from **executing a callback**. With Streams, CompletableFuture, event listeners, or GUIs, invocation time can be far removed from creation time.

### 21.1. Capturing Mutable State

```java
import java.util.ArrayList;
import java.util.List;

final List<String> messages = new ArrayList<>();

Consumer<String> append = messages::add;

append.accept("A");
System.out.println(messages); // [A]

append.accept("B");
System.out.println(messages); // [A, B]
```

The variable `messages` is an effectively final reference, yet the referenced object remains mutable.

### 21.2. Reading Live State vs Snapshot Differs

```java
import java.util.function.IntConsumer;

final int[] factor = {2};

IntConsumer live =
    value -> System.out.println(value * factor[0]);

final int snapshotFactor = factor[0];

IntConsumer fixed =
    value -> System.out.println(value * snapshotFactor);

factor[0] = 3;

live.accept(10);  // 30
fixed.accept(10); // 20
```

If the action should use data at **scheduling** time, a snapshot is appropriate. If it should use the latest data at **execution** time, design live state carefully with appropriate synchronization if multithreaded.

**Lambda syntax does not explicitly state when data is captured**: for primitives it captures the value; for mutable references, the callback may read the object's updated state when executed.

## 22. A `Consumer` Can Keep Objects Alive Longer Than Expected

A `Consumer` stored in an event bus, executor, GUI listener, or collection retains references to objects it uses.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Consumer;

List<byte[]> largeCache = new ArrayList<>();
largeCache.add(new byte[1_000_000]);

Consumer<String> listener = event ->
    System.out.println(event + ", cacheSize=" + largeCache.size());
```

If the system retains `listener` long-term, `largeCache` can also be kept alive because the callback reads it. Consider the lifetimes of callbacks and captured data.

If you only need **the size at registration time**:

```java
final int snapshotSize = largeCache.size();

Consumer<String> listenerWithSnapshot = event ->
    System.out.println(event + ", cacheSize=" + snapshotSize);
```

This version does not retain a reference to the large list via `listenerWithSnapshot`, though it **changes the meaning** from the latest size to the size at registration time. Choose based on the business contract.

When an API requires unregistering using the exact listener reference, store the registered `Consumer` instance so you can unregister accurately rather than creating an "identical-looking" lambda and assuming reference identity.

## 23. Primitive Specializations: `IntConsumer`, `LongConsumer`, and `ObjIntConsumer`

`Consumer<Integer>` uses the wrapper type `Integer`. For large amounts of primitive data, Java provides specialized functional interfaces to avoid unnecessary wrapper conversions.

```java
import java.util.function.IntConsumer;
import java.util.function.LongConsumer;
import java.util.function.DoubleConsumer;

IntConsumer printInt = System.out::println;
LongConsumer printLong = System.out::println;
DoubleConsumer printDouble = System.out::println;

printInt.accept(10);
printLong.accept(100L);
printDouble.accept(1.5);
```

`BiConsumer` also has specialized two-argument forms: `ObjIntConsumer<T>`, `ObjLongConsumer<T>`, and `ObjDoubleConsumer<T>`.

```java
import java.util.function.ObjIntConsumer;

ObjIntConsumer<String> printStock =
    (sku, quantity) ->
        System.out.println(sku + ": " + quantity);

printStock.accept("BOOK", 2);
```

| Interface | Parameter types | Method |
| --- | --- | --- |
| `Consumer<Integer>` | `Integer` | `accept(Integer)` |
| `IntConsumer` | `int` | `accept(int)` |
| `LongConsumer` | `long` | `accept(long)` |
| `DoubleConsumer` | `double` | `accept(double)` |
| `BiConsumer<T,Integer>` | `T, Integer` | `accept(T,Integer)` |
| `ObjIntConsumer<T>` | `T, int` | `accept(T,int)` |

When optimizing loops processing large volumes of data, consider primitive specializations to reduce boxing/unboxing. However, do not bloat APIs with excessive variants purely for speculative optimization; measure real costs in the target environment.

## 24. Testing `Consumer`: Verifying Effects Instead of Just Return Values

Because `Consumer.accept` returns `void`, you cannot simply compare a return value as with pure functions. You must verify **observable behavior**:

- Was the Consumer called?
- Were the right arguments passed?
- How many times was it called?
- Was the order correct?
- On error, was the subsequent step skipped?
- When the callback throws an exception, how does the orchestration layer respond?
- Do retries cause duplicate effects?

### 24.1. Fake Consumer with a Recording List

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Consumer;

List<String> calls = new ArrayList<>();

Consumer<String> fake = calls::add;

fake.accept("first");
fake.accept("second");

// Verify expectation in test:
// calls.equals(List.of("first", "second")) == true
```

In a test, mutating `calls` is intentional to observe side effects. Do not carry this pattern into a shared accumulator inside a parallel Stream without synchronization.

### 24.2. Testing `andThen` Ordering

```java
List<String> calls = new ArrayList<>();

Consumer<String> first = value ->
    calls.add("first:" + value);

Consumer<String> second = value ->
    calls.add("second:" + value);

first.andThen(second).accept("X");

// calls = ["first:X", "second:X"]
```

This test guards the ordering contract of **two actions receiving the same argument**.

### 24.3. Testing When the First Action Fails

```java
List<String> calls = new ArrayList<>();

Consumer<String> failing = value -> {
    calls.add("failing");
    throw new IllegalStateException("problem");
};

Consumer<String> afterward = value ->
    calls.add("afterward");

try {
    failing.andThen(afterward).accept("X");
} catch (IllegalStateException expected) {
    // Expected failure case in test.
}

// calls only contains ["failing"].
```

The key condition is not only **that an exception occurred**, but also that the subsequent action **did not run**. If the first callback already performed an effect before failing, the test should also account for that occurred effect.

### 24.4. Testing the Functional Core Without a Real Consumer

In the receipt example, test `calculateReceipt` via inputs and outputs without databases, logs, or mocks. Only in tests of `processPurchase` do you substitute `sink` with a fake `Consumer` to verify **the effect invocation**.

This separation reduces tests needing external resource setup and distinguishes calculation bugs from orchestration bugs.

## 25. Common Design Mistakes

### Mistake 1 — Using `Consumer` to Compute and Return Data

`Consumer` returns no result, so do not mutate external variables just to "extract a result from a lambda." If you need a value, choose `Function`, `BiFunction`, `map`, `reduce`, or a pure method.

### Mistake 2 — Thinking Every `Consumer` Is Pure Because It Uses a Lambda

`message -> System.out.println(message)` still performs I/O. `list::add` still mutates a List. Syntax does not erase side effects.

### Mistake 3 — Thinking `final` Protects an Object's State

`final List<String> x` only prevents reassigning `x`; `x.add(...)` can still modify the list if the implementation allows it.

### Mistake 4 — Chaining Consumers with `andThen` and Treating It as a Transaction

`andThen` only expresses ordering. When the later action fails, effects of the earlier action are not rolled back automatically.

### Mistake 5 — Using `Map.forEach` Assuming Every Map Preserves Insertion Order

`HashMap` makes no iteration-order guarantee like `LinkedHashMap`. If output order is a business requirement, choose an appropriate collection and contract.

### Mistake 6 — Using a Consumer with a Shared Accumulator in Parallel Streams

`ArrayList.add` or `counter[0]++` is not thread-safe under concurrent calls. Prefer `collect`, `reduce`, `count`, and standard operations.

### Mistake 7 — Placing Mandatory Effects Inside `peek`

A Stream can optimize away element traversal when the terminal operation does not need it. `peek` is not a reliable mechanism for sending emails, writing to DBs, or mutating important state.

### Mistake 8 — Ignoring Errors Because `accept` Returns `void`

`void` does not mean infallible. Callbacks can throw exceptions; in `CompletableFuture`, errors can complete stages exceptionally. Define an explicit error-handling policy.

### Mistake 9 — Using `BiConsumer` Just to Avoid Creating a Named Record

If two values represent a unified business message, a record expresses intent clearly, allows adding fields later, and reduces the risk of swapping argument order.

### Mistake 10 — Relying on a Callback Executing Exactly Once

Retry mechanisms, listeners, or async orchestrators may re-invoke actions per policy. Never assume a `Consumer` handling payments or DB writes is called once across the entire system lifecycle without guarantees. **Idempotency** must be designed at the business layer.

## 26. Putting It Together: Order Intake and Controlled Effect Dispatch

Let us build a flow with these stages:

```text
Parsed Purchase
       │
       ▼
calculateReceipt(Purchase) ───────> Receipt
     (pure core)
       │
       ▼
Additional business condition checks
       │
       ▼
Consumer<Receipt> save
       │
       ▼
Consumer<Receipt> notify
       │
       ▼
Return orchestration status / emit error
```

A simple version can be written:

```java
static void process(
    Purchase purchase,
    Consumer<Receipt> save,
    Consumer<Receipt> notify
) {
    Receipt receipt = calculateReceipt(purchase);
    save.andThen(notify).accept(receipt);
}
```

At this lesson's level, the code illustrates **passing actions as parameters** and sequencing them. Yet if `save` or `notify` interacts with real systems, analyze:

1. If `save` fails before saving finishes, `notify` is not called.
2. If `save` finishes saving but `notify` fails, we have a **saved-but-not-notified** state.
3. Retrying all of `process` can repeat `save`.
4. `Consumer<Receipt>` does not return the saved record ID or a typed error code.
5. For high reliability, separate the **repository contract** and **event-publishing contract** with explicit results/transactions/idempotency.

### 26.1. A More Robust Design Direction

Instead of using `Consumer` for every business operation, use interfaces that **return results** where needed:

```java
interface ReceiptStore {
    String save(Receipt receipt);
}

interface ReceiptNotifier {
    void notifySaved(String receiptId);
}
```

The orchestration layer must handle failure states per system policy. It can combine a transaction/outbox or retryable event-publishing mechanism; that cannot be expressed with `Consumer.andThen` alone.

**Design lesson:** `Consumer` is useful at simple action boundaries, but do not **force every effect that produces a result** into an interface that returns nothing.

## 27. Practice Exercises

### Exercise 1 — Predicting Interface Types

For each requirement, pick `Consumer`, `BiConsumer`, `Function`, `BiFunction`, or `Predicate`:

1. Receive a name and print it to the console.
2. Receive a product code and quantity, print one line.
3. Receive an `Order` and return the `String` order ID.
4. Receive unit price and quantity and return the total price.
5. Receive an `Order` and check if it is paid.

**Target answers:** `Consumer`, `BiConsumer`, `Function`, `BiFunction`, `Predicate`, respectively.

### Exercise 2 — Writing a `Consumer` and a `BiConsumer`

Write:

```java
Consumer<String> printUppercase = ...;
BiConsumer<String, Integer> printStock = ...;
```

Requirements: `printUppercase.accept("java")` prints `JAVA`; `printStock.accept("PEN", 4)` prints `PEN: 4`. Do not mutate input arguments.

### Exercise 3 — Checking `andThen`

Given `first` recording `"first:" + x` and `second` recording `"second:" + x` into a test list. Call `first.andThen(second).accept("A")`. Predict the content and order. Then modify `first` to throw an exception; determine whether `second` is called.

### Exercise 4 — Why Doesn't `forEach` Return a New List?

Compare:

```java
List<String> source = List.of("a", "b");

source.forEach(String::toUpperCase);

List<String> upper = source.stream()
    .map(String::toUpperCase)
    .toList();
```

Explain why the first call does not turn `source` into `["A","B"]` and does not return a list. State the role of `Function` in `map`.

### Exercise 5 — What Are the Two Parameters of `Map.forEach`?

Create a `LinkedHashMap<String,Integer>` with two products. Print each pair using a `BiConsumer`, then create a copy Map with doubled values. Do not mutate the source Map and explain why `replaceAll` has a different contract from `forEach`.

### Exercise 6 — `Optional.ifPresentOrElse`

Given `Optional<String> maybeEmail`. Write two callbacks: if present, print the recipient; if empty, print `"No email"`. Explain why the second callback uses `Runnable` instead of `Consumer`.

### Exercise 7 — Parallel Stream and Mutable Counter

Analyze:

```java
final int[] count = {0};

IntStream.range(0, 1000)
    .parallel()
    .forEach(i -> count[0]++);
```

Why is `count[0]` not guaranteed to be 1000? Rewrite using a terminal operation without mutating a shared variable.

### Exercise 8 — Comparing `thenApply` and `thenAccept`

From `CompletableFuture.completedFuture("ABC")`, write:

- `thenApply` to produce `CompletableFuture<Integer>` of the string length.
- `thenAccept` to produce `CompletableFuture<Void>` performing a print action.
- How to observe an exception if the Consumer throws an error.

### Exercise 9 — How Does `whenComplete` Differ from `handle`?

Create one successful `CompletableFuture` and one failed future. Write a `whenComplete((value, error) -> ...)` callback to log. Then use `handle` to recover from the error with a default value. State clearly why `whenComplete` does not replace a failed value like `handle`.

### Exercise 10 — Separating Calculation and Sending Results

Using `Purchase`, `Receipt`, and `calculateReceipt`, write `processPurchase` taking `Consumer<Receipt>` and test it with a `saved` list. Ensure that when `calculateReceipt` throws before creating a `Receipt`, the Consumer **is not invoked**.

### Exercise 11 — Choosing `Consumer` vs a Domain Interface

An operation saving a receipt must return the saved ID and can fail due to stale data version. Should it accept `Consumer<Receipt>`? Propose a signature and result type carrying enough information for callers to handle, rather than hiding the ID in an external mutable variable.

### Exercise 12 — Analyzing Retries and Idempotency

Two Consumers `save` and `notify` are chained with `andThen`. `save` succeeds, `notify` fails, and an outer layer retries the whole chain. List effects that may repeat and design an appropriate idempotency key or outbox to avoid unwanted duplicate saves/notifications.

### Exercise 13 — State Capture and Execution Timing

A `Consumer<Order>` callback reads a fee rate from a mutable config object. The object may change after registering the callback. Propose two approaches: using **the fee rate at request creation time** and using **the latest fee rate at processing time**. Identify corresponding synchronization and testing strategies.

### Exercise 14 — Method Reference Discarding Return Value

Explain why `Consumer<String> add = list::add` is valid even though `List.add` returns `boolean`. When is discarding that return value a business mistake?

## 28. Self-Assessment Questions

1. Which package is `Consumer<T>` in, and what is its abstract method?
2. How does `BiConsumer<T,U>` differ from `Consumer<T>` in argument count and meaning?
3. Why can `accept` return `void` yet still throw exceptions?
4. Must a `Consumer` always cause a side effect?
5. Why does `Stream.map` require `Function` rather than `Consumer` to transform data?
6. **Which value** does `Consumer.andThen` pass to the second Consumer?
7. If the first Consumer throws an exception, does the second Consumer run?
8. Does `Consumer.andThen` guarantee a transaction or rollback?
9. How does `BiConsumer.andThen` differ from `BiFunction.andThen`?
10. Which interface does `Iterable.forEach` use?
11. Which arguments does `Map.forEach` pass to `BiConsumer`?
12. When should you use `LinkedHashMap` instead of `HashMap` to control iteration order?
13. How does `Optional.ifPresent` differ from `Optional.map`?
14. Which interface does `Optional.ifPresentOrElse` use for the empty branch?
15. Is `Stream.forEach` a terminal operation?
16. What does `forEachOrdered` guarantee on a stream with an encounter order?
17. Why can a Consumer mutating a shared `ArrayList` be unsafe in a parallel Stream?
18. Does `AtomicInteger` automatically make a callback pure?
19. When is `count` or `sum` better than a Consumer mutating an accumulator?
20. What result type does `CompletableFuture.thenAccept` return?
21. If the source of `thenAccept` completes exceptionally, does the Consumer run?
22. How do `thenApply` and `thenAccept` differ in returned data?
23. For what two purposes do `thenAcceptBoth` and `whenComplete` use `BiConsumer`?
24. Can `whenComplete` recover with a new value on its own?
25. Why doesn't method reference `String::toUpperCase` in `forEach` mutate the original strings?
26. Why doesn't `Consumer<Path>` allow throwing checked `IOException` directly?
27. Why doesn't `final` on a captured List variable make the List immutable?
28. If a Consumer is registered long-term, how can it affect object lifetimes?
29. When is a `Consumer` taking an event record more readable than a `BiConsumer` taking two parameters?
30. How do you test a `Consumer` when it has no return value?

## 29. Summary: `Consumer` Is an Action Boundary, Not a Value Transformation

Signatures to remember:

```text
Consumer<T>:
    void accept(T value)

BiConsumer<T,U>:
    void accept(T first, U second)

Function<T,R>:
    R apply(T value)

BiFunction<T,U,R>:
    R apply(T first, U second)
```

`Consumer` and `BiConsumer` allow **passing actions as function values**, decoupling effect handling from orchestration. They appear naturally in `forEach`, `Map`, `Optional`, `CompletableFuture`, and many Java callback APIs.

However, **returning no value** does not mean "safe," "pure," or "infallible." A Consumer can mutate state, perform I/O, throw exceptions, retain mutable references, or execute multiple times per system policy. `andThen` only orders actions; it does not create an atomic transaction. In parallel Streams, callbacks mutating shared data can cause races; in async systems, failures and retries must be modeled explicitly.

When designing software with Functional Programming, prefer **`Function` and result data types** for computations, validations, and transformations; use **`Consumer`/`BiConsumer` at effect boundaries** when the contract genuinely is "receive data and perform an action." If the caller needs to know a persistence result, error code, or newly created ID, **return that information via a properly typed interface** rather than hiding it inside side effects.

**Final takeaway:** Choose functional interfaces by their **input–output contract**, not merely by lambda syntax. `Consumer`/`BiConsumer` are effective tools when actions are placed at the right boundary with clear ordering, error handling, and ownership — while the transformation core remains easy to reason about and test.
