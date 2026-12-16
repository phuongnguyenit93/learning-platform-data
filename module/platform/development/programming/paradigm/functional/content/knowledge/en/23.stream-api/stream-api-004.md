# map, filter, and Separating Transformation Behavior from Source Data

When writing Java programs, we frequently have to **select elements to process** and then **transform them into another data shape**: filtering paid orders to export a report, choosing active products to convert into display models, or gathering valid transactions to compute a total. The conventional imperative style puts iteration, conditions, and transformations into a single loop. That is not wrong, but when multiple places need similar rules, source data, filtering conditions, and transformation behavior easily become entangled.

Java's **Stream API** provides another way to express this:

```text
Data source
    |
    v
filter: keep elements matching a condition
    |
    v
map: transform each element into a new value
    |
    v
terminal operation: build a list, compute a sum, search, ...
```

The key point is not merely writing fewer lines. `filter` accepts a **selection rule** as a `Predicate<T>`; `map` accepts a **transformation rule** as a `Function<T,R>`. We can define, test, compose, and reuse those two rules **independently of where elements are stored or how they are supplied**.

In the **FUNCTIONAL_PROGRAMMING** module, this lesson belongs to the **Stream API** chapter and clarifies three related ideas: **higher-order functions** for passing behavior, **pure functions** for reasoning easily about data transformations, and **limiting side effects** so source data is not corrupted. However, using `map` or `filter` **does not automatically make callbacks pure**, does not imply parallel execution, and does not replace validation or business correctness.

Examples use **Java 17**; certain methods like `Stream.toList()` require Java 16 or later. Code snippets are marked as standalone examples; when integrating into a project, organize them into appropriate files, packages, and methods.

## Learning Objectives

After this lesson, you can:

1. Read and write `stream().filter(...).map(...).toList()` pipelines; distinguish the types and roles of each step.
2. Understand that `filter` keeps or drops elements whereas `map` transforms values/types; distinguish them from `forEach`, `peek`, and `flatMap`.
3. Separate source data from `Predicate`/`Function` and from I/O operations, building rules reusable across datasets.
4. Explain **intermediate operations**, **terminal operations**, **lazy evaluation**, and early termination.
5. Decide whether to place `filter` before or after `map` based on data types and business semantics, not just appearance.
6. Distinguish **the source not being modified** from **everything being deeply immutable**, and recognize callbacks with external effects.
7. Understand *non-interfering* and *stateless* requirements and the limitations of running Streams in parallel.
8. Appropriately handle `null` values, invalid inputs, exceptions in mappers, arithmetic overflow, empty results, and aggregations.
9. Test filtering, transformations, and complete pipelines separately while recognizing trade-offs in performance, clarity, and maintainability.

## 1. Two Core Operations: `filter` Selects, `map` Transforms

### 1.1. `filter`: Keeping Elements Matching a Condition

Conceptually, `filter` has the type:

\[
\mathrm{filter}: \mathrm{Stream}(T)\times (T\to \mathrm{boolean})
\to \mathrm{Stream}(T).
\]

The condition function takes an element `T` and returns `true` to keep it or `false` to drop it. Because elements are **not converted into a different type**, the result of `filter` remains `Stream<T>`.

```java
import java.util.List;

class FilterExample {
    public static void main(String[] args) {
        List<Integer> numbers = List.of(1, 2, 3, 4, 5, 6);

        List<Integer> even = numbers.stream()
            .filter(number -> number % 2 == 0)
            .toList();

        System.out.println(even);    // [2, 4, 6]
        System.out.println(numbers); // [1, 2, 3, 4, 5, 6]
    }
}
```

`filter` does not alter the value `2` into a new value; it simply lets `2` pass through the pipeline. If the source data holds references to mutable objects, **those references are preserved**, not deep-copied.

### 1.2. `map`: Converting Each Element Into a Result

Conceptually:

\[
\mathrm{map}: \mathrm{Stream}(T)\times (T\to R)
\to \mathrm{Stream}(R).
\]

`map` takes a `Function<? super T, ? extends R>`. The output `R` **can differ** from the input `T`.

```java
import java.util.List;

class MapExample {
    public static void main(String[] args) {
        List<String> names = List.of("An", "Bình", "Chi");

        List<Integer> lengths = names.stream()
            .map(String::length)
            .toList();

        System.out.println(lengths); // [2, 4, 3]
        System.out.println(names);   // [An, Bình, Chi]
    }
}
```

The input is `Stream<String>`, after `map(String::length)` it becomes `Stream<Integer>`, and finally `toList()` creates `List<Integer>`.

If `map` returns the same type, it is still `map`:

```java
List<String> normalized = names.stream()
    .map(String::strip)
    .toList();
```

`map` does not mean “must change the type”; it means **apply a function to each processed element and emit the result into a new stream**.

### 1.3. Quick Comparison

| Criterion | `filter` | `map` |
| --- | --- | --- |
| Accepted function | `Predicate<T>` | `Function<T,R>` |
| Return value | `boolean` | Value `R` |
| Resulting stream type | `Stream<T>` | `Stream<R>` |
| Job | Select/discard elements | Transform values |
| Element count for finite stream | May be fewer | One result per element actually passing through `map` |
| Example | Keep only people aged 18+ | Convert `Person` to `PersonView` |

The statement about element count in the `map` row describes the transformation **when elements are evaluated**. Because Streams are usually lazy and terminals can stop early or optimize away traversal, do not assume the mapper is always invoked as many times as the source has elements.

## 2. Source Data, Behavior, and Results Are Three Distinct Roles

A Stream pipeline can be viewed through three responsibilities:

1. **Source:** the initial collection of elements, e.g., `List`, array, `Files.lines`, or a library-provided source.
2. **Behavior:** `Predicate` and `Function` rules, such as “paid order” or “create summary”.
3. **Result:** list, aggregated value, optional value, or effect requested by the terminal operation.

```text
              Predicate<Order>           Function<Order, OrderView>
                     |                              |
                     v                              v
List<Order> --> stream() --> filter(...) --> map(...) --> toList()
     ^                                                  |
     |                                                  v
Source data                                     List<OrderView>
```

There is no need to place SQL, HTTP, or file writes inside `Predicate`/`Function`. An outer layer can **load data first**, pass the already-loaded data into a pure pipeline, and then **write the result afterward**:

```text
Repository.loadOrders()     <-- I/O
         |
         v
      List<Order>
         |
         v
OrderRules.selectAndMap()   <-- transformation on available data
         |
         v
    List<OrderView>
         |
         v
Repository.saveReport()     <-- I/O
```

This is a small-scale application of **functional core / imperative shell**: keep decisions and conversions in the core while the orchestration layer handles side effects. Applying Streams does not require an entire architectural framework; what matters is **clear boundaries between data and effects**.

## 3. Runnable Example: Selecting Orders and Building Report Rows

Suppose the source data has already been validated at the ingestion boundary: non-negative unit price, positive quantity, non-empty code and buyer name. We want to build a report from **paid, non-cancelled orders**; only those orders should have their total computed and be converted into display form.

### 3.1. Source Data and Result Data

```java
record Order(
    String id,
    String buyer,
    long unitPriceCents,
    int quantity,
    boolean paid,
    boolean cancelled
) {}

record OrderView(
    String id,
    String buyer,
    long totalCents
) {}
```

`Order` is system data; `OrderView` is report data. They serve different purposes despite both holding `id` and `buyer`. Because the components here are primitives and `String`, this record has no mutable component objects requiring deep copying. However, **`record` does not validate domain values automatically**; the example intentionally assumes validated input. In real systems, place invariants in constructors or appropriate decoders/factories.

### 3.2. Named Selection and Transformation Rules

```java
final class OrderRules {
    private OrderRules() {}

    static boolean eligible(Order order) {
        return order.paid() && !order.cancelled();
    }

    static OrderView toView(Order order) {
        long total = Math.multiplyExact(
            order.unitPriceCents(),
            (long) order.quantity()
        );

        return new OrderView(
            order.id(),
            order.buyer().strip(),
            total
        );
    }
}
```

`eligible` is a **pure** check: it only reads `order` components without mutating them. `toView` returns a **new** record and does not mutate `order`. `Math.multiplyExact` is used to **detect `long` overflow** instead of silently producing an incorrect amount; it throws `ArithmeticException` if the total cannot be represented.

### 3.3. Pipeline Combining Both Behaviors

```java
import java.util.List;

class ReportExample {
    static List<OrderView> buildReport(List<Order> orders) {
        return orders.stream()
            .filter(OrderRules::eligible)
            .map(OrderRules::toView)
            .toList();
    }

    public static void main(String[] args) {
        List<Order> orders = List.of(
            new Order("O-1", " An ", 3500L, 2, true, false),
            new Order("O-2", "Bình", 2000L, 1, true, true),
            new Order("O-3", "Chi", 500L, 10, false, false),
            new Order("O-4", "Dung", 4000L, 1, true, false)
        );

        List<OrderView> report = buildReport(orders);
        report.forEach(System.out::println);

        // OrderView[id=O-1, buyer=An, totalCents=7000]
        // OrderView[id=O-4, buyer=Dung, totalCents=4000]
        System.out.println(orders.size()); // 4: source elements were not removed.
    }
}
```

To run the full example, put the two `record`s, `OrderRules`, and `ReportExample` in an appropriate package/Java file; in Java 17, non-`public` top-level classes can share a file matching the `public` class filename rule.

Points of note:

- The source has **4 orders**, while the report has **2 rows** because `filter` drops cancelled/unpaid orders.
- `map` receives only orders that pass `filter`, so `totalCents` does not need to be computed for the two filtered-out orders in this pipeline.
- `toView` creates a new `OrderView` without overwriting or mutating `Order`.
- If the data source changes to a `Set<Order>`, file, or database, the **pure rules** remain reusable once valid `Order` instances exist.
- With malformed inputs, such as negative `unitPriceCents`, do not treat `map` output as validated; validation is a separate responsibility to enforce.

## 4. Behavior Can Be Passed as Data: `Predicate` and `Function`

A major benefit of `map` and `filter` is that they **accept functions as parameters**. We do not need to hard-code every condition inside a giant loop.

```java
import java.util.List;
import java.util.function.Function;
import java.util.function.Predicate;

final class Pipeline {
    private Pipeline() {}

    static <A, B> List<B> selectAndMap(
        List<A> source,
        Predicate<? super A> condition,
        Function<? super A, ? extends B> transform
    ) {
        return source.stream()
            .filter(condition)
            .map(transform)
            .toList();
    }
}
```

Now any **arbitrary rule** can be used with a source:

```java
List<String> names = List.of("An", "", "Bình", "  ", "Chi");

List<Integer> lengths = Pipeline.selectAndMap(
    names,
    text -> !text.isBlank(),
    String::length
);

System.out.println(lengths); // [2, 4, 3]
```

This illustrates a **higher-order function**: `selectAndMap` accepts two functions to decide traversal behavior. Source data stays in `source`, rather than becoming a container for rules. `Predicate` and `Function` are Java *functional interfaces*, passable via lambdas or method references.

However, there is no need to build a generic `Pipeline` wrapper for every Stream snippet. If it merely wraps `source.stream().filter(...).map(...).toList()` without adding domain meaning, using Stream directly can be **easier to read**. Only introduce abstractions when they capture shared rules, domain names, or genuinely needed behavior control.

### 4.1. Storing Rules for Reuse

```java
import java.util.function.Function;
import java.util.function.Predicate;

Predicate<Order> isPaid = Order::paid;
Predicate<Order> notCancelled = order -> !order.cancelled();
Predicate<Order> billable = isPaid.and(notCancelled);

Function<Order, OrderView> toView = OrderRules::toView;

List<OrderView> report = orders.stream()
    .filter(billable)
    .map(toView)
    .toList();
```

`Predicate.and` evaluates using **short-circuiting**: if the first predicate returns `false`, the second does not need to be called. `Predicate.or` and `negate` support other condition combinations. With pure predicates, this expresses policies cleanly; with effectful predicates, callback order and invocation count can become an issue.

### 4.2. Composing Transformations Independently of Data

```java
import java.util.function.Function;
import java.util.Locale;

Function<String, String> trim = String::strip;
Function<String, String> upper =
    text -> text.toUpperCase(Locale.ROOT);

Function<String, String> normalize = trim.andThen(upper);

System.out.println(normalize.apply("  java ")); // JAVA
```

`trim.andThen(upper)` means **trim first, uppercase second**. We can apply `normalize` to a single value, a list, or another pipeline:

```java
List<String> normalizedNames = names.stream()
    .map(normalize)
    .toList();
```

Function composition laws make behavior reuse easier when functions are **pure**. Do not assume different normalization functions can be freely reordered; for example, normalizing whitespace before vs. after checking string length can alter business rules.

## 5. Not Modifying the Source Does Not Mean Everything Is Deeply Immutable

`stream()` creates a stream of elements from a source; `filter` and `map` construct **processing stages**. By themselves, they **do not call `remove` or `set` on the source list**.

```java
import java.util.ArrayList;
import java.util.List;

List<String> source = new ArrayList<>(
    List.of("  An ", " Bình ", " Chi  ")
);

List<String> result = source.stream()
    .map(String::strip)
    .filter(text -> text.length() >= 3)
    .toList();

System.out.println(result); // [Bình, Chi]
System.out.println(source); // [  An ,  Bình ,  Chi  ]
```

`map(String::strip)` **returns transformed strings** without mutating the `String`s in `source`. Because `String` is immutable, this is a very intuitive example of separating transformation from original data.

However, with **mutable objects**, a callback can still mutate the source objects themselves:

```java
import java.util.ArrayList;
import java.util.List;

class MutableItem {
    String label;

    MutableItem(String label) {
        this.label = label;
    }
}

List<MutableItem> source = new ArrayList<>(
    List.of(new MutableItem(" original "))
);

List<MutableItem> sameObjects = source.stream()
    .map(item -> {
        item.label = item.label.strip(); // Side effect!
        return item;
    })
    .toList();
```

No elements were added to or removed from the source list, yet **the objects inside the source were mutated**. `sameObjects.get(0)` and `source.get(0)` point to the same `MutableItem`. Thus, you cannot say “using `map` always keeps source data immutable”.

### 5.1. How to Produce New Result Objects

```java
record Item(String label) {}
record ItemView(String normalizedLabel) {}

List<Item> source = List.of(new Item(" original "));

List<ItemView> views = source.stream()
    .map(item -> new ItemView(item.label().strip()))
    .toList();
```

`ItemView` is new data without needing to mutate `Item`. This approach makes **input–output reasoning easier**, especially when comparing results, caching, or running concurrently.

### 5.2. `Stream.toList()` Does Not Mutate the Source, Yet Has Its Own Contract

`Stream.toList()` (Java 16+) returns a list **unmodifiable through the list API**:

```java
List<String> result = List.of("a", "b").stream()
    .map(String::toUpperCase)
    .toList();

// result.add("C"); // UnsupportedOperationException at runtime.
```

The returned list is **not guaranteed** to have the same implementation or identity as an `ArrayList`; do not depend on a specific class. And an “unmodifiable list” **does not mean** mutable element objects inside automatically become immutable. A `List<MutableItem>` result can still hold changing `MutableItem` instances.

If a modifiable list is needed for subsequent steps, create it intentionally:

```java
List<String> editable = new ArrayList<>(
    source.stream().map(String::strip).toList()
);
```

`Collectors.toList()` is a different API: its contract **does not guarantee** type, mutability, thread-safety, or serializability of the resulting list. Do not swap `toList()` for `collect(Collectors.toList())` based on assuming the current implementation in one JDK returns `ArrayList`.

## 6. Streams Are Built Lazily: `map` and `filter` May Not Run Immediately

`map` and `filter` are **intermediate operations**. They describe processing, but typically **do not immediately traverse the entire source when called**. Execution happens when a **terminal operation** requests a result.

```java
import java.util.List;
import java.util.stream.Stream;

class LazyPipeline {
    public static void main(String[] args) {
        Stream<Integer> pipeline = List.of(1, 2, 3).stream()
            .map(number -> {
                System.out.println("mapping " + number);
                return number * 10;
            });

        System.out.println("Pipeline created");
        List<Integer> result = pipeline.toList();

        // Pipeline created
        // mapping 1
        // mapping 2
        // mapping 3
        System.out.println(result); // [10, 20, 30]
    }
}
```

`System.out.println` inside the mapper is only used to **illustrate evaluation timing**, not as a pipeline pattern to refactor arbitrarily. Business logging should live in the orchestration layer, since Stream may optimize or short-circuit depending on the terminal operation.

### 6.1. The Terminal Operation Decides the Goal

| Terminal operation | Goal | Typical result type |
| --- | --- | --- |
| `toList()` | Collect remaining elements into a list | `List<T>` |
| `count()` | Count elements | `long` |
| `findFirst()` | Find the first element by encounter order if present | `Optional<T>` |
| `findAny()` | Find an arbitrary element | `Optional<T>` |
| `anyMatch(predicate)` | Does any element match? | `boolean` |
| `allMatch(predicate)` | Do all elements match? | `boolean` |
| `reduce(...)` | Combine elements into a result | Depends on overload |
| `forEach(action)` | Perform an action on each element | `void` |

When only counting paid orders:

```java
long paidCount = orders.stream()
    .filter(Order::paid)
    .count();
```

We do not need to allocate an intermediate `List<Order>` just to call `size()`, unless the application also needs that list. However, do not deduce that every `count` pipeline always invokes mappers: implementations can skip intermediate stages that do not affect element count, if Stream semantics permit. **Side effects in `map` are not guaranteed to execute**.

### 6.2. Lazy Evaluation Can Short-Circuit

```java
import java.util.List;
import java.util.Optional;

Optional<Integer> firstEven = List.of(1, 3, 4, 6, 8)
    .stream()
    .filter(number -> number % 2 == 0)
    .findFirst();

System.out.println(firstEven); // Optional[4]
```

`findFirst` does not need to process every element once it has determined the result in an ordered sequential stream. Similarly, `anyMatch` can stop right after finding a matching element. **Do not rely on a mapper to send emails or write audits for all elements** in a pipeline that can short-circuit.

### 6.3. A Stream Is Single-Pass Processing, Not a Reusable List

```java
import java.util.List;
import java.util.stream.Stream;

Stream<String> stream = List.of("A", "B").stream();
System.out.println(stream.count()); // 2

// stream.toList(); // IllegalStateException: stream has already been operated upon.
```

A Stream should be consumed **once** with a terminal operation; do not attempt to access a completed/closed pipeline again. To compute another result, create a new Stream from the source:

```java
List<String> source = List.of("A", "B");

long count = source.stream().count();
List<String> values = source.stream().toList();
```

If the source cannot be re-read or involves I/O, consider an intentional **buffering/caching** strategy rather than blindly constructing multiple Streams over a single-use source.

## 7. Order of `filter` and `map` Affects Types, Meaning, and Cost

Many developers memorize the slogan “always filter before map for speed”. That **can be true when the predicate only needs source data**, yet it is not a universal rule.

### 7.1. Filter on Original Data Before Transforming

```java
List<OrderView> report = orders.stream()
    .filter(OrderRules::eligible)
    .map(OrderRules::toView)
    .toList();
```

In this pipeline, `eligible` takes an `Order`, while `toView` may calculate totals or allocate new objects. Filtering first avoids **transforming discarded orders**. With pure conditions, this order is natural for both semantics and cost.

### 7.2. Sometimes You Must Normalize Before Filtering

Suppose we want to **drop empty names after trimming whitespace**:

```java
import java.util.List;

List<String> raw = List.of(" An ", "  ", "Bình");

List<String> validNames = raw.stream()
    .map(String::strip)
    .filter(text -> !text.isEmpty())
    .toList();

System.out.println(validNames); // [An, Bình]
```

If we merely wrote `filter(text -> !text.isEmpty())` **before** `map(String::strip)`, the string `"  "` has non-zero length and would pass the filter, then become an empty string in the result. To filter first and still be correct, the predicate must apply the **same normalization rule**:

```java
List<String> validNames = raw.stream()
    .filter(text -> !text.isBlank())
    .map(String::strip)
    .toList();
```

Both versions yield the same result on the sample data, but do not assume `String.isBlank` and arbitrary normalization rules are always interchangeable across policies. With Unicode data, formatting rules, or complex domains, explicitly clarify the intended behavior.

### 7.3. Pipeline Order Can Change the Predicate Type

```java
List<OrderView> report = orders.stream()
    .map(OrderRules::toView)
    .filter(view -> view.totalCents() >= 10_000L)
    .toList();
```

Here `filter` **needs `totalCents` on `OrderView`**. To filter before `map`, we would have to define another predicate on `Order` computing the total under the exact same rule while preserving the overflow contract. That is not merely swapping two method calls.

**Rule for reading pipelines:** at each stage, ask “what is the current data type, what data has already been computed, and does the condition depend on values before or after transformation?”. Especially when `map` changes types, a `filter` before and after it may **not share the same predicate**.

### 7.4. Optimizations Must Preserve Semantics

When `filter` and `map` are pure, we can often push conditions earlier or fuse mappers provided we preserve **both the result set and order**, without changing application-observable failure behavior.

If a mapper has side effects, such as logging or incrementing a counter, changing `map(f).filter(p)` to `filter(...).map(f)` can change **how many times the effect occurs**. This is an important reason to keep Stream callbacks **stateless and non-interfering**.

## 8. Stateless and Non-Interfering: Key Requirements for Stream Callbacks

The Java Stream documentation highlights two properties for behavioral callbacks:

- **Non-interfering:** does not modify the Stream's **source** while the pipeline is executing, except for special sources explicitly designed to support concurrent modification under their own contract.
- **Stateless:** the callback's output does not depend on **mutable state that may change during pipeline execution**.

These two properties relate closely to pure-function thinking, though they are not identical to all theoretical definitions of purity.

### 8.1. Pure Predicate Without Modifying the Source

```java
import java.util.List;

List<Integer> source = List.of(1, 2, 3, 4, 5);
int threshold = 3;

List<Integer> high = source.stream()
    .filter(number -> number > threshold)
    .toList();
```

`threshold` is an `effectively final` local variable, validly captured by the lambda. The predicate does not modify the source and always yields the same output for the same input once configuration is fixed.

### 8.2. Wrong Intent: Mutating the Source Being Traversed

```java
import java.util.ArrayList;
import java.util.List;

List<String> names = new ArrayList<>(List.of("An", "Bình"));

// Anti-pattern: mutating source while the Stream is traversing it.
// names.stream().filter(name -> {
//     names.add("Chi");
//     return true;
// }).toList();
```

Interfering with the source can cause `ConcurrentModificationException`, unintended nondeterministic results, or contract violations; you cannot expect Stream to “manage” arbitrary mutations. The safer approach is **creating a new result list**, then updating the source in a separate step if business logic genuinely requires it.

### 8.3. Anti-Pattern: Predicate Reading a Mutable Counter

```java
import java.util.concurrent.atomic.AtomicInteger;

AtomicInteger sequence = new AtomicInteger();

List<Integer> selected = List.of(10, 20, 30, 40).stream()
    .filter(value -> sequence.incrementAndGet() % 2 == 0)
    .toList();
```

This **compiles** because the reference variable `sequence` is *effectively final*. Yet the predicate is stateful and selection depends on **evaluation order and count**. Changing the terminal operation, limiting elements, switching to parallel mode, or adding another stage can alter behavior in unintended ways.

`AtomicInteger` provides atomic increments for an object; it **does not turn a predicate into a pure or stateless function**. To select elements by **position**, model indices explicitly from the source or use a loop/algorithm suited to the task rather than relying on predicate side effects.

### 8.4. Distinguishing Data Capture from Mutable-State Capture

```java
int minimum = 3;
List<Integer> a = numbers.stream()
    .filter(value -> value >= minimum)
    .toList(); // Captures fixed configuration.
```

Compared with:

```java
import java.util.concurrent.atomic.AtomicInteger;

AtomicInteger minimum = new AtomicInteger(3);
List<Integer> b = numbers.stream()
    .filter(value -> value >= minimum.get())
    .toList(); // Reads captured mutable state.
```

In the second approach, the reference `minimum` is still *effectively final*, yet the inner value can change during traversal. The program needs an explicit timing and synchronization contract if dynamic configuration changes are truly required; if you want stable results, **snapshot configuration before constructing the pipeline**.

## 9. `map` Is Not `forEach`; `peek` Is Not a Business Mechanism

### 9.1. `map` Produces a New Stream of Values

```java
List<String> names = List.of("An", "Bình");

List<Integer> lengths = names.stream()
    .map(String::length)
    .toList();
```

This is a **value-returning** computation that requires no external writes.

### 9.2. `forEach` Is Typically an Effect Boundary

```java
names.stream()
    .forEach(System.out::println);
```

`forEach` is a terminal operation whose purpose is executing a `Consumer` on elements. When used to log, send notifications, or update resources, place it in the **orchestration layer** with explicit error/ordering policies. If the source is ordered and encounter order is needed, `forEachOrdered` offers the right contract in parallel stream scenarios, albeit with potential performance and overlap trade-offs.

Do not misuse it:

```java
List<String> result = new ArrayList<>();

names.stream().forEach(name -> result.add(name.strip()));
```

For the pure task “create a normalized list”, it is far clearer to write:

```java
List<String> result = names.stream()
    .map(String::strip)
    .toList();
```

In the first `forEach` snippet, `result` is an external mutable accumulator outside the callback; if switched to `parallelStream()` with an unsynchronized `ArrayList`, concurrent writes can also introduce a race condition.

### 9.3. `peek` Is Mainly for Debugging Observation

```java
List<String> result = names.stream()
    .peek(name -> System.out.println("before: " + name))
    .map(String::strip)
    .toList();
```

`peek` is an intermediate operation; it is useful for inspecting elements passing through a stage **when and if that stage executes**. Never use `peek` as a mechanism to send audits/emails or drive business correctness: due to laziness, short-circuiting, and Stream optimizations, the `peek` action may **not run for every source element**.

**Practical boundary:** build output data with `map`/`filter`, then perform intentional I/O on the determined dataset with an explicit error-handling contract.

## 10. Invalid Data, `null`, and Exceptions Must Be Handled at the Right Boundary

### 10.1. `filter` Does Not Turn Invalid Data Into Valid Data

```java
List<String> raw = java.util.Arrays.asList("10", "bad", "20");

// Cannot assume every element is numeric:
// raw.stream().map(Integer::parseInt).toList();
// NumberFormatException when encountering "bad".
```

One approach, if the business contract truly intends to **skip unparseable values**, is using a dedicated check or a structured result type. However, “skipping” **is not the default decision**: if every input line needs error reporting, turning invalid data into absence loses information.

For JSON, CSV, or HTTP inputs, the sensible step is usually **decode and validate** before entering the Stream core:

```text
Raw input --> decode/validate --> List<ValidRow>
                                      |
                                      v
                             filter + map + collect
```

Do not write a `map` that catches every `RuntimeException` and returns `null`: that mixes missing data, invalid schemas, programming bugs, and infrastructure failures.

### 10.2. Handling `null` Must Follow a Contract

```java
import java.util.Arrays;
import java.util.List;
import java.util.Objects;

List<String> possiblyNull = Arrays.asList("An", null, "Bình");

List<Integer> lengths = possiblyNull.stream()
    .filter(Objects::nonNull)
    .map(String::length)
    .toList();

System.out.println(lengths); // [2, 4]
```

`filter(Objects::nonNull)` is right **only if `null` means “no element, safe to skip”**. If `null` indicates a missing required input field, the pipeline must report/return an error instead of silently dropping it.

One detail: `Stream.toList()` can contain `null` elements if upstream emits `null`, whereas `List.copyOf` rejects `null`. Even so, callbacks like `String::length` throw `NullPointerException` when given `null`, so data contracts should be clear before mapping.

### 10.3. Mapper Errors Are Not Automatically Handled by Stream

```java
List<Integer> parsed = List.of("12", "abc", "30").stream()
    .map(Integer::parseInt)
    .toList(); // NumberFormatException: "abc".
```

`Stream.map` does not automatically provide a `Result<E,R>` error channel. If business logic needs to collect input errors, represent **validation outcomes** as data:

```java
sealed interface ParseResult
    permits ParseResult.Valid, ParseResult.Invalid {

    record Valid(int value) implements ParseResult {}
    record Invalid(String input) implements ParseResult {}
}

class NumberParser {
    static ParseResult parse(String raw) {
        if (raw == null) {
            return new ParseResult.Invalid(null);
        }

        try {
            return new ParseResult.Valid(Integer.parseInt(raw));
        } catch (NumberFormatException error) {
            return new ParseResult.Invalid(raw);
        }
    }
}
```

`NumberParser.parse` is a pure input-based transformation: it performs no I/O and models parse failures as `Invalid`. Catching the JDK parse exception stays inside the function body; the outer boundary sees only **typed values**.

```java
List<ParseResult> outcomes = List.of("12", "abc", "30")
    .stream()
    .map(NumberParser::parse)
    .toList();

long errors = outcomes.stream()
    .filter(item -> item instanceof ParseResult.Invalid)
    .count();

System.out.println(errors); // 1
```

This way, invalid input details are preserved for error reporting rather than erased. If you want to build a `List<Integer>` **if and only if every value is valid**, you need an aggregation/traversal with a fail-fast or error-accumulating policy; `filter` dropping bad elements **does not automatically satisfy** that requirement.

## 11. Preserving Order, Early Termination, and Choosing Terminal Operations

A source can have an **encounter order**, such as a `List`. Standard `map` and `filter` preserve the relative order of surviving elements when consumed by an order-preserving terminal operation. Yet that does not mean **every callback always runs sequentially in that order**, especially when execution strategy changes.

### 11.1. Results of an Ordered Source

```java
import java.util.List;

List<String> source = List.of("A", "B", "C", "D");

List<String> chosen = source.stream()
    .filter(value -> !value.equals("B"))
    .map(value -> value + "!")
    .toList();

System.out.println(chosen); // [A!, C!, D!]
```

A `List` source is ordered. `filter` removes `B` without reordering `A`, `C`, `D`; `map` generates the corresponding values. If the source **lacks encounter order**, such as a `HashSet`, do not assume a fixed order in the `toList()` result.

### 11.2. `findFirst` and `findAny` Carry Different Guarantees

```java
import java.util.List;
import java.util.Optional;

List<Integer> numbers = List.of(5, 8, 12, 14, 17);

Optional<Integer> first = numbers.stream()
    .filter(number -> number % 2 == 0)
    .findFirst();

System.out.println(first); // Optional[8]
```

`findFirst` cares about the **first element in encounter order**, if present. `findAny` only asks for **any** matching element; under parallel streams, the choice can vary. If business rules require the “oldest order” or “first candidate by priority”, specify source ordering clearly and use a selection operation with the matching contract.

### 11.3. `limit` and `anyMatch` Can Reduce Work

```java
import java.util.List;

List<Integer> firstThreeSquares = List.of(1, 2, 3, 4, 5)
    .stream()
    .map(number -> number * number)
    .limit(3)
    .toList();

System.out.println(firstThreeSquares); // [1, 4, 9]

boolean hasNegative = List.of(1, 2, -4, 8).stream()
    .anyMatch(value -> value < 0);

System.out.println(hasNegative); // true
```

In an ordered sequential pipeline, `limit(3)` needs no more elements after the first three results; `anyMatch` can finish upon finding `-4`. However, in more complex pipelines—especially with `sorted`, `distinct`, parallel execution, or unordered sources—the number of intermediate calls and execution strategy can differ.

**Design implication:** use Streams to **express values to compute**, not callback invocation counts as a basis for billing, auditing, or sending notifications. When an effect must reliably run for every target, separate it into a step with a clear contract after determining the result set.

## 12. `mapToInt`, `mapToLong`, and Summing After Filtering

In many use cases, we want to convert source data into **numeric metrics** and then aggregate: counts, monetary totals, total quantities, or statistics.

```java
import java.util.List;

List<String> names = List.of("An", "Bình", "Chi");

int totalCharacters = names.stream()
    .filter(name -> name.length() >= 3)
    .mapToInt(String::length)
    .sum();

System.out.println(totalCharacters); // 7: Bình (4) + Chi (3).
```

`mapToInt` converts from `Stream<T>` to `IntStream`, avoiding `Integer` boxing/unboxing in `int` computations. Java also provides `mapToLong` and `mapToDouble` for `long` and `double`.

### 12.1. Choosing Aggregations Matching the Numeric Domain

```java
long totalCents = report.stream()
    .mapToLong(OrderView::totalCents)
    .reduce(0L, Math::addExact);
```

This snippet uses `Math.addExact` to detect `long` overflow. We are assuming `totalCents` values are **non-negative and valid**, so addition can be grouped flexibly without intermediate sums overflowing while the final sum fits. If both huge positive and negative numbers exist, overflow-checked addition can depend on grouping order; in that case design appropriate arithmetic and summation order, possibly using `BigInteger` or `BigDecimal`.

Do not assume `LongStream.sum()` automatically reports every overflow. If monetary contracts require overflow detection, choose corresponding operations and data types.

### 12.2. Counting Differs from Collecting a List

```java
long count = orders.stream()
    .filter(OrderRules::eligible)
    .count();

List<Order> selected = orders.stream()
    .filter(OrderRules::eligible)
    .toList();
```

Both can yield the same **count of selected elements** when the source and predicate are pure, yet their purposes differ. If only the count is needed, do not allocate an intermediate list. If the results must be traversed multiple times afterward, building the list makes sense.

### 12.3. `reduce` Should Use an Operator Satisfying the Required Laws

```java
int total = List.of(2, 3, 5).stream()
    .reduce(0, Integer::sum);
```

For integer addition within non-overflow bounds, `0` is the identity element and addition is associative. This gives reduction clear meaning. Never use a combining function that depends on external state or violates the grouping laws required by the runtime, especially when considering parallel execution.

Unsuitable example if expecting an order-independent aggregation:

```java
// Subtraction is not associative as required for parallel reduce:
int value = List.of(10, 3, 2).stream()
    .reduce(0, (a, b) -> a - b);
```

With `reduce`, requirements on the **identity**, associativity, and compatibility between accumulator and combiner (when present) matter more than whether a lambda fits `BinaryOperator`. Do not infer from a reduction happening to return the expected value on a small list that it can run safely in parallel.

## 13. `map` vs. `flatMap`: Transforming Elements or Expanding Nested Structures?

`map` transforms **each processed element** into a single value `R`. If the mapper returns a list, the result is a stream **of lists**:

```java
import java.util.List;

List<List<String>> groups = List.of(
    List.of("An", "Bình"),
    List.of("Chi")
);

List<List<String>> copied = groups.stream()
    .map(group -> group)
    .toList();

System.out.println(copied);
// [[An, Bình], [Chi]]
```

If the goal is turning multiple groups into **a single stream of elements**, use `flatMap`:

```java
List<String> flattened = groups.stream()
    .flatMap(List::stream)
    .toList();

System.out.println(flattened); // [An, Bình, Chi]
```

Difference:

```text
map:
  Stream<List<T>> -> Stream<List<T>>
  Each group remains one element of the stream.

flatMap:
  Stream<List<T>> -> Stream<T>
  Each group opens a substream; substreams are flattened into one stream.
```

`flatMap` is useful when one source element can yield **0, 1, or many** results. For instance, an order with multiple line items:

```java
import java.util.List;

record Cart(String id, List<String> skuList) {}

List<Cart> carts = List.of(
    new Cart("C-1", List.of("P1", "P2")),
    new Cart("C-2", List.of()),
    new Cart("C-3", List.of("P3"))
);

List<String> skus = carts.stream()
    .flatMap(cart -> cart.skuList().stream())
    .filter(sku -> sku.startsWith("P"))
    .toList();

System.out.println(skus); // [P1, P2, P3]
```

Here `filter` still only **selects**, while `flatMap` opens the nested lists. Do not use `flatMap` instead of `map` when the transformation truly produces **one** output per input; match the operation to the data model.

### `mapMulti` Is Another Option in Java 16+

`Stream.mapMulti` lets a mapper push **0 or more results** into a consumer without allocating a separate substream per input:

```java
import java.util.List;

List<Integer> values = List.of("1", "skip", "2").stream()
    .<Integer>mapMulti((text, downstream) -> {
        try {
            downstream.accept(Integer.parseInt(text));
        } catch (NumberFormatException ignored) {
            // Example assumes business policy permits skipping bad strings.
        }
    })
    .toList();

System.out.println(values); // [1, 2]
```

This is merely an **API illustration**, not a recommendation to swallow parse errors. When input errors need reporting, retain `Invalid` details as in Section 10. `mapMulti` is helpful when emitting multiple results while wanting to avoid some substream allocations; still prioritize clarity before optimizing.

## 14. `parallelStream` Does Not Make Callbacks Thread-Safe

When data is sufficiently large and processing properties fit, Java can evaluate a Stream in parallel:

```java
List<OrderView> report = orders.parallelStream()
    .filter(OrderRules::eligible)
    .map(OrderRules::toView)
    .toList();
```

With an ordered source like `List` and terminal `toList`, **result order** per encounter order is preserved, while **callback execution order and threads** can differ from a sequential pipeline. Essential conditions are that callbacks do not interfere with the source, do not rely on shared state changing with execution schedules, and obey Stream contracts.

### 14.1. Do Not Collect Results via a Shared `ArrayList`

```java
import java.util.ArrayList;
import java.util.List;

List<String> source = List.of("A", "B", "C");
List<String> shared = new ArrayList<>();

// Wrong intent, risk of race condition when run in parallel:
// source.parallelStream().forEach(shared::add);
```

`ArrayList` does not safely support concurrent unsynchronized `add` calls. If the goal is producing a list, use collection operations:

```java
List<String> result = source.parallelStream()
    .map(String::toLowerCase)
    .toList();
```

The runtime/Stream coordinates result collection per contract instead of callbacks writing to a shared list.

### 14.2. Purity and Performance Are Two Separate Questions

A pure mapper can do very lightweight CPU work, such as `String::length` on ten strings. In that case, parallel coordination overhead can **exceed the benefit**.

| Condition | Impact on parallelization decision |
| --- | --- |
| Large dataset, significant CPU per map call | May help; benchmark |
| Small dataset, very fast mapper | Parallel overhead can slow it down |
| Callback reads/writes shared mutable objects | Risk of races, visibility issues, and instability |
| Pipeline has `limit`, `findFirst`, and ordering constraints | Can limit parallel speedup |
| Long blocking I/O inside callbacks | Parallel Stream provides no load limits, backpressure, or proper resource policies |
| Source lacks encounter order | May have no fixed result order to preserve |

**Never use `parallelStream` merely because “functional programming means parallel”.** Data independence helps enable optimization, yet actual speed depends on implementation, dataset size, source, callback cost, and execution environment.

### 14.3. Effect Order Differs from Result Order

```java
List<Integer> values = List.of(1, 2, 3, 4);

values.parallelStream()
    .map(value -> {
        System.out.println("mapping " + value);
        return value * 10;
    })
    .toList();
```

The resulting list may be `[10, 20, 30, 40]` in encounter order, while logs can appear in a **different order**. Do not treat mapper log output order as a synchronization or audit contract.

## 15. I/O-Backed Data Sources: Creating and Closing Streams Properly

Not every Stream source is an in-memory `List`. For instance, `Files.lines` creates a Stream reading a file on demand, holding an **I/O resource that must be closed**.

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.stream.Stream;

class FileNames {
    static List<String> nonBlankNames(Path file) throws IOException {
        try (Stream<String> lines = Files.lines(file, StandardCharsets.UTF_8)) {
            return lines
                .map(String::strip)
                .filter(text -> !text.isEmpty())
                .toList();
        }
    }
}
```

`try-with-resources` ensures the file source is closed once the terminal operation finishes or exits via an error per Java's mechanism. An I/O error when opening the file can be `IOException`; errors during lazy traversal can surface as an appropriate runtime exception such as `UncheckedIOException`. Never catch all exceptions and return an empty list, because “unreadable file” differs from “empty file”.

### 15.1. Separating Pure Transformations from File Sources

If the program wants to test normalization rules without real files:

```java
import java.util.List;

final class NameRules {
    private NameRules() {}

    static List<String> normalizeNonBlank(List<String> source) {
        return source.stream()
            .map(String::strip)
            .filter(text -> !text.isEmpty())
            .toList();
    }
}
```

Now there are two design options:

1. Read all lines from the file into a list and call `NameRules.normalizeNonBlank`. Easy to isolate I/O and test, though memory usage scales with file size.
2. Pass separate functions like `String::strip` and `String::isEmpty` directly into the file-reading Stream for lazy processing. Saves memory on large files, though the I/O layer must still manage lifetime and errors.

The two approaches do not conflict. **Separating behavior** does not force loading the entire source into RAM; you can separate **the callback functions** from Stream creation and closing.

### 15.2. Pay Attention to Source Ownership

A method receiving a `Stream<T>` created elsewhere must establish **who is responsible for closing the Stream**, especially when it holds a file/socket/database cursor. For purely in-memory `List.stream()` sources, there is no external resource to close, yet reuse is still restricted to one pass.

When designing public APIs, accepting `List<T>`, `Iterable<T>`, `Supplier<Stream<T>>`, or `Stream<T>` is a **meaningful choice about lifecycle and read multiplicity**. Do not hide the possibility that a Stream has already been consumed or closed inside a mapper function.

## 16. Designing a Use Case: Load Data, Transform, Publish Result

Let us return to the order report example. A data interface for the orchestration layer might be:

```java
import java.io.IOException;
import java.util.List;

interface OrderRepository {
    List<Order> loadOrders() throws IOException;
}

interface ReportPublisher {
    void publish(List<OrderView> rows) throws IOException;
}
```

The **decision and transformation** part is:

```java
import java.util.List;

final class OrderReport {
    private OrderReport() {}

    static List<OrderView> selectAndMap(List<Order> orders) {
        return orders.stream()
            .filter(OrderRules::eligible)
            .map(OrderRules::toView)
            .toList();
    }
}
```

The orchestration layer puts I/O at both ends:

```java
import java.io.IOException;
import java.util.List;

final class ReportService {
    private ReportService() {}

    static void generate(
        OrderRepository repository,
        ReportPublisher publisher
    ) throws IOException {
        List<Order> orders = repository.loadOrders();
        List<OrderView> rows = OrderReport.selectAndMap(orders);
        publisher.publish(rows);
    }
}
```

Model:

```text
OrderRepository.loadOrders()
          |
          v
     List<Order>
          |
          v
OrderReport.selectAndMap()
   |      |
   |      +-- map(OrderRules::toView)
   +--------- filter(OrderRules::eligible)
          |
          v
     List<OrderView>
          |
          v
ReportPublisher.publish()
```

Key distinctions:

- `OrderReport.selectAndMap` receives **available data** and returns a **result list**; it knows nothing about databases, APIs, or target files.
- `ReportService.generate` knows the **sequence of effects**, so it is responsible for classifying and handling real-world errors per application requirements.
- Both callbacks `eligible` and `toView` can be tested independently without fake databases or SMTP servers.
- If `publish` fails, do not infer “no orders exist” or “report succeeded”; propagate/return the error per contract.
- If `toView` encounters overflow, the arithmetic exception must be classified appropriately rather than silently dropping an order from `rows`.

**Precondition:** `loadOrders` must return a non-`null` list with `Order` instances satisfying the data contract relied upon by `OrderRules`. In a real application, the repository/decoder boundary must enforce that or return typed errors for invalid data. Do not treat the pipeline as the final validation layer merely because it uses pure functions.

### 16.1. What If Streaming Data Directly Is Needed?

For systems reading millions of records, a **cursor/streaming** design may be preferred to avoid holding the entire `List<Order>` in memory. In that case, model:

- Who owns the transaction, database connection, and closing the cursor?
- Do callbacks execute while the transaction remains open?
- Will a mid-stream error leave a partially written report?
- Are *batch* processing and **idempotency** needed when writing?
- Is output order guaranteed, or is explicit sorting required?

Separating `Predicate<Order>` and `Function<Order,OrderView>` rules still brings value, while **effect and resource management** must be designed explicitly—they do not appear automatically from using the Stream API.

## 17. Testing Filter Conditions, Mappers, and Pipelines Independently

### 17.1. Testing a Pure `Predicate`

```java
class OrderRulesChecks {
    static void check(boolean condition, String message) {
        if (!condition) throw new AssertionError(message);
    }

    static void testEligibility() {
        Order valid = new Order(
            "O-1", "An", 100L, 2, true, false
        );
        Order cancelled = new Order(
            "O-2", "Bình", 100L, 2, true, true
        );
        Order unpaid = new Order(
            "O-3", "Chi", 100L, 2, false, false
        );

        check(OrderRules.eligible(valid), "Paid active order must pass");
        check(!OrderRules.eligible(cancelled), "Cancelled order must fail");
        check(!OrderRules.eligible(unpaid), "Unpaid order must fail");
    }
}
```

These checks do not need Streams; they only test **the rule**. This separates bugs in the predicate from bugs in traversal.

### 17.2. Testing a Mapper by Input–Output

```java
Order input = new Order(
    "O-7", " An ", 1250L, 3, true, false
);

OrderView output = OrderRules.toView(input);

if (!output.equals(new OrderView("O-7", "An", 3750L))) {
    throw new AssertionError("Unexpected mapping result");
}

if (!input.buyer().equals(" An ")) {
    throw new AssertionError("Mapper changed source");
}
```

Input and output are records with primitive/`String` components, so value-based `equals` checks are meaningful. The mapper does not mutate `input`; if objects hold mutable structures, tests should also verify corresponding shared references.

### 17.3. Testing the Complete Pipeline and Unchanged Source

```java
import java.util.List;

List<Order> input = List.of(
    new Order("O-1", " An ", 100L, 2, true, false),
    new Order("O-2", "Bình", 50L, 5, false, false),
    new Order("O-3", "Chi", 20L, 1, true, false)
);

List<Order> before = List.copyOf(input);
List<OrderView> result = OrderReport.selectAndMap(input);

List<OrderView> expected = List.of(
    new OrderView("O-1", "An", 200L),
    new OrderView("O-3", "Chi", 20L)
);

if (!result.equals(expected)) {
    throw new AssertionError("Wrong report rows");
}
if (!input.equals(before)) {
    throw new AssertionError("Source changed");
}
```

This is an **input–output** check for the core. If switching the `List.of` source to a mutable list, also check that its contents are unchanged afterward. With a source holding mutable elements, a shallow list comparison may **fail to detect** internal mutations if `before` and `input` point to the same mutated objects; deep snapshots or immutable data designs are needed for meaningful tests.

### 17.4. Key Test Matrix

| Scenario | Outcome to guarantee |
| --- | --- |
| Empty source | `toList()` returns an empty list without fabricating dummy data |
| All orders cancelled/unpaid | Empty result; mapper not invoked for discarded elements in the illustrative sequential pipeline |
| Valid eligible orders | Emits `OrderView` with accurate total, stripped buyer name, and ID |
| Invalid schema or `null` input | Rejected/normalized at boundary; never silently produces a wrong report |
| Unit price or quantity causes multiplication overflow | `Math.multiplyExact` signals overflow; outer layer applies error policy |
| Mapper with side effects | Tests must not check only the final list while ignoring external state |
| Double-consumed Stream | Do not reuse a stream after terminal; create a new stream when source contract allows |
| Result from `toList()` | List rejects mutating methods |
| Ordered source | Verify result order per terminal contract |
| I/O source fails mid-read | Does not falsely return a successful report; guarantees resource closure |

In real projects, use JUnit or an appropriate framework to organize unit and integration tests. Do not test performance with a naive “runs faster on my machine” assertion; for Stream optimization, use proper benchmarks and representative workloads.

## 18. Common Misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| “`filter` changes element values.” | `filter` only keeps/drops; element type stays the same. |
| “`map` must change type `T` to a different type.” | `R` can equal `T`, as long as the mapper returns a value. |
| “`map` is always called once per source element.” | Laziness, early stopping, and terminal optimizations can alter call counts. |
| “Calling `map` makes source data immutable.” | Callbacks can still mutate referenced objects or external state. |
| “`Stream.toList()` creates a mutable `ArrayList`.” | Java 16+ returns an unmodifiable list with no specific implementation guarantee. |
| “An unmodifiable list makes elements deeply immutable.” | If elements are mutable, element state can still change. |
| “`filter` before `map` is always right and fastest.” | Check whether the predicate relies on original or transformed data. |
| “`forEach` and `map` are equivalent ways to write the same thing.” | `map` creates a new data stream; `forEach` is a terminal operation for executing actions. |
| “`peek` guarantees the action runs for every element.” | Streams can skip actions during optimization or early termination. |
| “`AtomicInteger` makes a predicate stateless.” | Counter atomicity does not remove state dependence and side effects. |
| “Parallel Streams are automatically faster than sequential.” | Overhead, data size, source, and independence determine actual performance. |
| “With `parallelStream`, callbacks run in source order.” | Result order may be preserved, yet callback timing/order is not guaranteed to match. |
| “`mapToLong(...).sum()` is always safe for money totals.” | Integer limits, overflow, and currency units must be considered. |
| “`Optional.empty` or `filter` dropping bad elements is always good error handling.” | Only appropriate if the contract permits skipping; never hide business errors. |
| “No Stream source ever needs closing.” | Files/cursors/sockets can hold resources needing lifecycle management. |
| “You can call `toList()` and then `count()` on one Stream.” | A Stream should only be consumed once; create a new Stream when needed. |
| “Using Streams achieves pure functions automatically.” | Purity depends on callbacks, data, and I/O boundaries, not syntax. |

## 19. Practice Exercises

### Exercise 1 — Select and Transform

Given:

```java
List<Integer> numbers = List.of(1, 2, 3, 4, 5, 6);
```

Create a list of **squares of the even numbers** and predict the result.

**Answer:**

```java
List<Integer> result = numbers.stream()
    .filter(number -> number % 2 == 0)
    .map(number -> number * number)
    .toList();

// [4, 16, 36]
```

`filter` retains `2, 4, 6`, then `map` squares each number. The source list is unchanged. With large inputs, consider `int` overflow if squaring exceeds the range.

### Exercise 2 — Reading Types After Each Stage

```java
List<String> words = List.of("Java", "FP", "Stream");

var result = words.stream()
    .filter(text -> text.length() >= 4)
    .map(String::length)
    .toList();
```

Identify the types of the source Stream, after `filter`, after `map`, of `result`, and the value of `result`.

**Answer:** `Stream<String>` → `Stream<String>` → `Stream<Integer>` → `List<Integer>`; value is `[4, 6]`.

### Exercise 3 — Does Reordering Change the Result?

```java
List<String> values = List.of(" A ", "   ", "BC");
```

Compare:

```java
List<String> a = values.stream()
    .filter(text -> !text.isEmpty())
    .map(String::strip)
    .toList();

List<String> b = values.stream()
    .map(String::strip)
    .filter(text -> !text.isEmpty())
    .toList();
```

**Answer:** `a` contains `["A", "", "BC"]` whereas `b` contains `["A", "BC"]`. The condition before `map` runs on the unstripped string, so the three-space string is not empty yet.

### Exercise 4 — Detecting Side Effects in a Mapper

```java
List<MutableItem> items = new ArrayList<>();
List<MutableItem> mapped = items.stream()
    .map(item -> {
        item.label = item.label.strip();
        return item;
    })
    .toList();
```

**Question:** why doesn't `mapped` guarantee that source data remains unchanged?

**Answer:** the callback directly mutates the `MutableItem` objects in the source and returns the same references. `map` does not clone items. You could construct a new `record ItemView` per item instead of updating `item.label`.

### Exercise 5 — Designing an Independently Testable Rule

An order has `paid`, `cancelled`, and `quantity`. Write a predicate named `eligible` taking only `Order` and returning `boolean` when paid, not cancelled, and quantity is positive.

**Suggested answer:**

```java
static boolean eligible(Order order) {
    return order.paid()
        && !order.cancelled()
        && order.quantity() > 0;
}
```

Test this function directly before using `orders.stream().filter(OrderRules::eligible)`. If `Order` already guarantees `quantity > 0` in its constructor, the last check may be redundant, but verify that invariant truly exists.

### Exercise 6 — Lazy Evaluation and Short-Circuiting

```java
List<Integer> values = List.of(1, 2, 3, 4, 5);

boolean found = values.stream()
    .map(value -> value * 2)
    .anyMatch(value -> value >= 6);
```

**Answer:** `found = true`. In this sequential pipeline example, `anyMatch` can stop upon seeing `6`, so remaining elements do not need to be mapped. Therefore, never use the mapper to guarantee a side effect happens five times.

### Exercise 7 — Empty Results vs. Data Errors

An API source returns a list of orders. Distinguish two cases: the API succeeds returning `[]`, and the API fails with a network error. Should both return `List.of()` so the `filter/map` pipeline runs smoothly?

**Answer:** no. `[]` after a successful load means there are no orders; a network failure means **the real list could not be determined**. The I/O layer must report an error or return a typed outcome, never masking failure with an empty source.

### Exercise 8 — `map` or `flatMap`?

Given `List<List<String>> groups`, wanting one `String` list holding each element from all groups, should you use:

```java
groups.stream().map(List::stream).toList();
```

or:

```java
groups.stream().flatMap(List::stream).toList();
```

**Answer:** `flatMap`. `map(List::stream)` yields `List<Stream<String>>`, while `flatMap(List::stream)` yields `List<String>`.

### Exercise 9 — Parallel Sources and Accumulators

```java
List<String> result = new ArrayList<>();
names.parallelStream().forEach(result::add);
```

**Question:** what is concerning here? What is a simpler way to build a new list?

**Answer:** `ArrayList` is a shared mutable object; concurrent writes can cause races or corrupted results. If simply transforming data, use `names.parallelStream().map(...).toList()` or `names.stream().map(...).toList()`; choose parallel only with justification and performance verification.

### Exercise 10 — Summation with Overflow Checking

Given `List<OrderView> report` with non-negative `totalCents`. Write a total calculation that signals an error if `long` overflows.

**Suggested answer:**

```java
long total = report.stream()
    .mapToLong(OrderView::totalCents)
    .reduce(0L, Math::addExact);
```

Let the outer layer classify `ArithmeticException` into an appropriate calculation error rather than silently defaulting to `0` or dropping the overflowing row. If values can grow huge, consider a more precise numeric type.

### Exercise 11 — File Resource Handling

You use `Files.lines(path)` to filter non-empty lines. Why must you use `try-with-resources` even though `filter` and `map` are intermediate operations?

**Answer:** a file-backed Stream holds a resource that must be closed. The terminal operation reads data on demand; once done or on error, the resource must be closed via `try-with-resources`. Using functional transformations does not manage file lifetimes on the caller's behalf.

### Exercise 12 — Refactoring a Loop

Original code:

```java
List<String> output = new ArrayList<>();
for (String name : names) {
    if (name != null && !name.isBlank()) {
        output.add(name.strip().toUpperCase(java.util.Locale.ROOT));
    }
}
```

Convert this to a Stream while keeping the exact filtering condition.

**Answer:**

```java
List<String> output = names.stream()
    .filter(java.util.Objects::nonNull)
    .filter(name -> !name.isBlank())
    .map(String::strip)
    .map(name -> name.toUpperCase(java.util.Locale.ROOT))
    .toList();
```

**Note:** the two versions have the same meaning only when the contract truly permits skipping `null` and blank names. Another difference is that the list from `toList()` is unmodifiable, whereas the original `ArrayList` is mutable; if callers require mutation, consider the output contract.

## 20. Checklist When Using `map` and `filter` in Java

1. **Identify input type:** what `T` is each element, has it been decoded/validated, and can it be `null`?
2. **Identify selection condition:** does `Predicate<T>` depend on original data or normalized values?
3. **Identify output type:** what `R` does `Function<T,R>` produce; should it be named with a clear record/view?
4. **Extract meaningful rules to named functions:** do the predicate/mapper carry business meaning needing tests and reuse?
5. **Check pipeline order:** does `filter` before/after `map` match data types and rule domains?
6. **Ensure callbacks do not interfere with the source:** avoid adding/removing elements in the collection being streamed.
7. **Examine captured mutable state:** `effectively final` only governs local variable bindings, not predicate statelessness.
8. **Never use `map`/`peek` for mandatory effects:** callbacks can be elided due to lazy evaluation, short-circuiting, or optimizations.
9. **Choose the right terminal operation:** `toList` to collect data, `count` to count, `findFirst` for first match, `reduce` for lawful aggregation.
10. **Do not reuse a consumed Stream:** create a fresh stream from the source if re-reading is permitted.
11. **Check result order vs. execution schedule:** encounter order does not mean callback invocation order, especially with parallel streams.
12. **Do not treat `parallelStream` as a default optimization:** measure performance, check overhead, and watch shared state.
13. **Define an error policy:** mappers can throw exceptions; never silently turn bad data into an empty source/`null`.
14. **Check arithmetic:** when summing money or large counts, handle overflow, precision, and units.
15. **Protect result immutability:** `Stream.toList()` returns an unmodifiable list, yet does not make mutable elements deeply immutable.
16. **Manage I/O sources:** if a Stream owns resources like files/cursors, close them and handle mid-stream errors.
17. **Separate core and shell:** read data in the I/O layer, select/transform with effect-free functions where possible, and emit results at boundaries.
18. **Test independently:** predicates, mappers, and pipelines with empty inputs, boundaries, bad data, ordering, and source non-mutation.

**Conclusion:** `filter` expresses **which elements are selected**, `map` expresses **what each element transforms into**, and Stream coordinates traversal when a terminal operation requests a result. Separating `Predicate` and `Function` from source data lets us **reuse, compose, and test rules as values**. Yet functional programming benefits materialize only when callbacks avoid interfering with sources or relying on hard-to-track mutable state, and when errors, I/O, ordering, resources, and concurrency are placed at the right software design boundaries.
