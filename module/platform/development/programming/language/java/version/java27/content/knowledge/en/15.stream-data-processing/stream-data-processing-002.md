# Map, filter, flatMap, and mapMulti

In Java 27, the **Stream API** lets you describe a data-transformation pipeline as a sequence of operations: selecting elements to keep, transforming each value, flattening nested structures, and aggregating results. The four operations **`map`, `filter`, `flatMap`, and `mapMulti`** serve distinct roles yet frequently appear together in a pipeline.

The key question when choosing an operation is: **how many output elements does each input element produce?**

| Operation | Meaning | Elements produced per input | Functional interface accepted |
|---|---|---|---|
| `map` | Transforms one element into another value | Exactly 1 (can be `null` if the mapper returns `null`) | `Function<T, R>` |
| `filter` | Keeps only elements matching a condition | 0 or 1 | `Predicate<T>` |
| `flatMap` | Converts an element into a Stream and concatenates the sub-streams | 0, 1, or many | `Function<T, Stream<R>>` |
| `mapMulti` | Actively emits 0, 1, or many values through a consumer | 0, 1, or many | `BiConsumer<T, Consumer<R>>` conceptually |

For `mapMulti`, the actual generic signature on `Stream` uses wildcards, but the idea is easy to remember: **receive an element and an output `Consumer`; however many times you call `accept`, that many values are emitted**.

`mapMulti` was introduced in Java 16; the other operations have long been stable components of the Stream API. This lesson uses only stable APIs that remain applicable to Java 27, with no preview features required.

## 1. Foundations: Data Source, Intermediate Operations, Terminal Operations

Short example:

```java
import java.util.List;

List<String> names = List.of(" An ", "", "Bình", "   ", "Chi");

List<String> cleaned = names.stream()
        .map(String::strip)
        .filter(name -> !name.isEmpty())
        .toList();

System.out.println(cleaned); // [An, Bình, Chi]
```

The pipeline has three parts:

1. **Source:** `names.stream()` creates a Stream with elements from the list.
2. **Intermediate operations:** `map` and `filter` describe transformations. They are usually **lazy**: declaring a pipeline does not mean the entire source has already been traversed.
3. **Terminal operation:** `toList()` triggers Stream consumption and collects the result.

Diagram:

```mermaid
flowchart LR
    A["List<String>"] --> B["stream()"]
    B --> C["map(String::strip)"]
    C --> D["filter(not empty)"]
    D --> E["toList()"]
    E --> F["Result List<String>"]
```

A Stream is **not** a collection that stores new data at every step. It represents a computation over a source; execution usually proceeds sequentially element-by-element and fuses steps when the terminal operation demands results. Do not assume each intermediate operation immediately creates an intermediate list.

### Note on the `toList()` Result

`Stream.toList()` returns a list that **cannot be modified through `List` mutation operations**. If you need a mutable list, make an explicit copy:

```java
var editable = new java.util.ArrayList<>(cleaned);
editable.add("Dũng");
```

By contrast, `Collectors.toList()` makes no specific guarantees about the implementation type, mutability, or thread-safety of the result. Choose an API based on the desired contract, not on accidental details of a specific JDK version.

## 2. Running Example: Processing Orders

We will use a small data model valid in Java 27: an order has a payment status and a list of line items. A line item has a product SKU and a quantity.

The code below is a **self-contained, compilable, runnable** example. Save it to `StreamTransformDemo.java`:

```java
import java.util.List;
import java.util.Objects;

public class StreamTransformDemo {
    record Line(String sku, int units) {
        Line {
            Objects.requireNonNull(sku, "sku");
            if (sku.isBlank()) {
                throw new IllegalArgumentException("sku must not be blank");
            }
            if (units <= 0) {
                throw new IllegalArgumentException("units must be positive");
            }
        }
    }

    record Order(String id, boolean paid, List<Line> lines) {
        Order {
            Objects.requireNonNull(id, "id");
            Objects.requireNonNull(lines, "lines");
            lines = List.copyOf(lines);
        }
    }

    public static void main(String[] args) {
        List<Order> orders = List.of(
                new Order("A1", true, List.of(
                        new Line("book", 2),
                        new Line("sticker", 2),
                        new Line("pen", 1))),
                new Order("A2", false, List.of(
                        new Line("eraser", 5))),
                new Order("A3", true, List.of(
                        new Line("notebook", 3)))
        );

        List<String> paidIds = orders.stream()
                .filter(Order::paid)
                .map(Order::id)
                .toList();

        List<String> paidSkus = orders.stream()
                .filter(Order::paid)
                .flatMap(order -> order.lines().stream())
                .map(Line::sku)
                .toList();

        List<String> bulkSkus = orders.stream()
                .filter(Order::paid)
                .<String>mapMulti((order, out) -> {
                    for (Line line : order.lines()) {
                        if (line.units() >= 2) {
                            out.accept(line.sku());
                        }
                    }
                })
                .toList();

        int totalUnits = orders.stream()
                .filter(Order::paid)
                .flatMap(order -> order.lines().stream())
                .mapToInt(Line::units)
                .sum();

        System.out.println("paidIds = " + paidIds);
        System.out.println("paidSkus = " + paidSkus);
        System.out.println("bulkSkus = " + bulkSkus);
        System.out.println("totalUnits = " + totalUnits);
    }
}
```

Compile and run with JDK 27:

```bash
javac --release 27 StreamTransformDemo.java
java StreamTransformDemo
```

Output:

```text
paidIds = [A1, A3]
paidSkus = [book, sticker, pen, notebook]
bulkSkus = [book, sticker, notebook]
totalUnits = 8
```

The four queries express four intents:

- `filter(Order::paid)`: keeps only paid orders.
- `map(Order::id)`: extracts **one order ID** from **one order**.
- `flatMap(order -> order.lines().stream())`: extracts **multiple line items** from **one order**.
- `mapMulti(...)`: emits **product SKUs whose quantity meets a threshold** from **one order** without creating a sub-stream per order.

Both records validate invariants in their constructors so the example does not need constant defensive checks against `null` or negative quantities. `List.copyOf(lines)` protects the list structure from direct modification after creating an `Order`; however, this copy is a **shallow copy** with respect to referenced elements.

## 3. `map`: One Input Value to One Output Value

Basic signature:

```java
<R> Stream<R> map(Function<? super T, ? extends R> mapper)
```

`map` accepts a transformation function and applies it to each element consumed from upstream. If the input has `n` elements and the pipeline runs to completion, `map` produces `n` corresponding results (one result per input); it **does not filter out elements itself**.

Example:

```java
List<String> ids = orders.stream()
        .map(Order::id)
        .toList();
```

Pipeline data types:

```text
Stream<Order>
    -- map(Order::id) -->
Stream<String>
    -- toList() -->
List<String>
```

`map` can change element types:

```java
record Product(String sku, int price) { }

List<Product> products = List.of(
        new Product("book", 70_000),
        new Product("pen", 5_000)
);

List<Integer> prices = products.stream()
        .map(Product::price)
        .toList(); // [70000, 5000]
```

If the output is numeric and you next need to sum it, `mapToInt` can reduce boxing compared to `map` producing `Integer`:

```java
int totalPrice = products.stream()
        .mapToInt(Product::price)
        .sum(); // 75000
```

`map` can also convert a string into a normalized form:

```java
List<String> normalized = List.of("  Java  ", " STREAM ")
        .stream()
        .map(String::strip)
        .map(String::toLowerCase)
        .toList(); // [java, stream]
```

If case-normalization rules require locale-independent results, use the overload taking `Locale.ROOT` when needed. That is a business decision, not an automatic property of `map`.

### `map` Is Not `flatMap`

If, from an order, the mapper returns **the entire list of line items**, you will get a Stream containing **lists**:

```java
Stream<List<Line>> nested = orders.stream()
        .map(Order::lines);
```

`Stream<List<Line>>` is **different from** `Stream<Line>`. If you need each line item to become an individual element of the pipeline, `flatMap` or `mapMulti` is more appropriate.

## 4. `filter`: Keeping Elements That Satisfy a Condition

Signature:

```java
Stream<T> filter(Predicate<? super T> predicate)
```

`filter` does not change the element type. For each inspected element, if the predicate returns `true`, the element continues downstream; otherwise, it is dropped from the pipeline.

```java
List<Order> paidOrders = orders.stream()
        .filter(Order::paid)
        .toList();
```

Multiple conditions can be combined:

```java
List<Line> largeLines = orders.stream()
        .flatMap(order -> order.lines().stream())
        .filter(line -> line.units() >= 2)
        .toList();
```

The following two styles are logically equivalent when predicates have no side effects:

```java
.filter(order -> order.paid() && !order.lines().isEmpty())

// Or:
.filter(Order::paid)
.filter(order -> !order.lines().isEmpty())
```

Splitting into separate `filter` calls can be easier to read when business rules have distinct names; combining them can be suitable when the condition is short and represents a single concept.

### Order of `filter` and `map`

Filtering early can avoid producing unnecessary transformation results:

```java
orders.stream()
        .filter(Order::paid)
        .map(Order::id)
        .toList();
```

Swapping these two operations does not always preserve meaning:

- If filtering by a property of the **order**, `filter` before `map`-ping to the order ID.
- If filtering by the **normalized result**, you usually must `map` first and then `filter`.
- If the mapper/predicate has side effects or can throw exceptions, changing the order can change behavior. Avoid side effects in intermediate operations.

`filter` is not a general type-checking/casting construct. For instance, filtering with `instanceof String` and then casting in `map` is sometimes valid, but prefer strongly typed APIs and Java pattern matching when the model needs variant classification.

## 5. `flatMap`: Mapping to a Stream and Flattening One Level

Signature for `Stream<T>`:

```java
<R> Stream<R> flatMap(
        Function<? super T, ? extends Stream<? extends R>> mapper)
```

`flatMap`'s mapper returns **a sub-stream** for each upstream element. `flatMap` concatenates the contents of the sub-streams into one result pipeline. The number of elements produced from one input can be **0, 1, or many**.

Example extracting all product SKUs from orders:

```java
List<String> allSkus = orders.stream()
        .flatMap(order -> order.lines().stream())
        .map(Line::sku)
        .toList();
```

Visual comparison:

```text
Order A1 -> [book, sticker, pen]
Order A2 -> [eraser]
Order A3 -> [notebook]

map(Order::lines):
    Stream<List<Line>>
    [[book, sticker, pen], [eraser], [notebook]]

flatMap(order -> order.lines().stream()):
    Stream<Line>
    [book, sticker, pen, eraser, notebook]
```

`flatMap` **flattens one level where applied**, not automatically and recursively across all nested layers. For `List<List<List<String>>>`, two `flatMap` operations may be needed to produce a `Stream<String>`.

### One Input Producing No Elements

`flatMap` can return `Stream.empty()`:

```java
List<String> selected = orders.stream()
        .flatMap(order -> order.paid()
                ? Stream.of(order.id())
                : Stream.<String>empty())
        .toList();
```

This snippet is valid, but when merely selecting or excluding an order and then taking its ID, `filter` + `map` is usually clearer:

```java
List<String> selected = orders.stream()
        .filter(Order::paid)
        .map(Order::id)
        .toList();
```

Use `flatMap` when each element **genuinely contains or produces a collection of results**: component lists, event lines, decomposed elements, and so on.

### Combining with `Optional.stream()`

A mapper may return `Optional<T>` when a value may or may not exist. Since Java 9, `Optional.stream()` lets you feed a present value into a Stream and skip empty cases:

```java
import java.util.List;
import java.util.Optional;

public class OptionalParsingDemo {
    public static void main(String[] args) {
        List<Integer> numbers = List.of("10", "-4", "x", "25")
                .stream()
                .map(OptionalParsingDemo::parseNonNegative)
                .flatMap(Optional::stream)
                .toList();

        System.out.println(numbers); // [10, 25]
    }

    static Optional<Integer> parseNonNegative(String value) {
        try {
            int number = Integer.parseInt(value);
            return number >= 0 ? Optional.of(number) : Optional.empty();
        } catch (NumberFormatException ignored) {
            return Optional.empty();
        }
    }
}
```

This example is independent of `StreamTransformDemo`; save it to `OptionalParsingDemo.java` if you want to compile it separately. Each `Optional.empty()` becomes an empty Stream, while each `Optional.of(number)` produces one element in the result.

**Note:** `Optional.empty()` represents absence of a value. If invalid data is an **error that needs to be reported**, do not silently turn every error into an empty Optional; choose explicit error reporting per your contract.

### Sub-Stream Lifecycle

Under the `flatMap` contract, Streams returned by the mapper are **closed after their contents have been placed into the pipeline**. You should not retain or reuse those sub-streams elsewhere. For sources holding I/O resources, properly closing the outer Stream (for instance with `try`-with-resources) remains the caller's critical responsibility; creating a Stream does not mean resources are automatically closed in all cases.

## 6. `mapMulti`: Emitting Multiple Values Directly from One Element

`mapMulti` is an intermediate operation that can emit **zero, one, or many values** from each input element, similar to `flatMap` in output cardinality. The difference lies in how the mapper is written:

```java
<R> Stream<R> mapMulti(
        BiConsumer<? super T, ? super Consumer<R>> mapper)
```

On each mapper invocation, the first parameter is the input value; the second parameter is a `Consumer<R>` for emitting output values. Calling `out.accept(value)` once emits one value. Not calling `accept` emits no value; calling it multiple times produces multiple values.

Example emitting only product SKUs with quantity at least 2:

```java
List<String> bulkSkus = orders.stream()
        .filter(Order::paid)
        .<String>mapMulti((order, out) -> {
            for (Line line : order.lines()) {
                if (line.units() >= 2) {
                    out.accept(line.sku());
                }
            }
        })
        .toList();
```

For an order with three lines, the mapper might call `accept` twice; another order with no qualifying lines might emit nothing at all.

### Direct Comparison with `flatMap`

The following two pipelines produce the same result on the valid data in Section 2.

**Using `flatMap`:**

```java
List<String> result = orders.stream()
        .filter(Order::paid)
        .flatMap(order -> order.lines().stream()
                .filter(line -> line.units() >= 2)
                .map(Line::sku))
        .toList();
```

**Using `mapMulti`:**

```java
List<String> result = orders.stream()
        .filter(Order::paid)
        .<String>mapMulti((order, out) -> {
            for (Line line : order.lines()) {
                if (line.units() >= 2) {
                    out.accept(line.sku());
                }
            }
        })
        .toList();
```

`flatMap` expresses "one element becomes a sub-stream," and then applies further Stream operations on each sub-stream. `mapMulti` expresses "one element actively emits some values through a consumer," without needing to construct a sub-stream in application code.

`mapMulti` is often helpful when each element yields **very few or zero** results, or when emitting results involves multiple conditional branches. This is not an absolute performance guarantee: default `mapMulti` execution in some implementations may use an intermediate buffer. Benchmark on real workloads if performance is the primary motivation.

### Keyword Groups Example: Varying Output Counts

```java
List<List<String>> groups = List.of(
        List.of("java", "stream"),
        List.of(),
        List.of("map", "filter", "flatMap")
);

List<String> words = groups.stream()
        .<String>mapMulti((group, out) -> {
            for (String word : group) {
                out.accept(word);
            }
        })
        .toList();

System.out.println(words);
// [java, stream, map, filter, flatMap]
```

An empty group emits 0 elements, the first group emits 2, and the third emits 3. However, when the goal is **simply flattening nested lists**, `groups.stream().flatMap(List::stream)` is shorter and usually easier to read.

### Do Not Retain the Consumer for Later Use

The consumer passed into `mapMulti`'s mapper **must only be used while the mapper invocation is active**. Do not store `out` in a field or collection to call `accept` from a later task, and do not pass it into an asynchronous callback. `mapMulti` is not a publish/subscribe mechanism or an event emitter with a lifecycle independent of the Stream.

## 7. Type Inference and Pattern Matching with `mapMulti`

The `R` type of `mapMulti` may not be inferred by the compiler as desired when the lambda lacks explicit types. **Type witness** syntax helps specify the result type:

```java
List<String> ids = orders.stream()
        .<String>mapMulti((order, out) -> {
            if (order.paid()) {
                out.accept(order.id());
            }
        })
        .toList();
```

`.<String>mapMulti` explicitly specifies the output Stream as `Stream<String>`. Without this hint in some expression chains, the compiler may infer an overly broad type like `Object`, causing errors when assigning to `List<String>` or calling `String`-specific methods.

An alternative is declaring explicit types on the lambda parameters:

```java
List<String> ids = orders.stream()
        .mapMulti((Order order, java.util.function.Consumer<String> out) -> {
            if (order.paid()) {
                out.accept(order.id());
            }
        })
        .toList();
```

You do not need both techniques when the compiler already infers properly; choose the clearer approach consistent with your project conventions.

### Type Filtering and Emitting Checked Values

`mapMulti` pairs nicely with pattern matching for `instanceof`:

```java
List<Object> values = List.of("Java", 42, "  ", "Stream", 3.14);

List<String> words = values.stream()
        .<String>mapMulti((value, out) -> {
            if (value instanceof String word && !word.isBlank()) {
                out.accept(word);
            }
        })
        .toList();

System.out.println(words); // [Java, Stream]
```

This snippet extracts precisely non-blank strings from a mixed source without manual casting. In real applications, a strongly typed data model should still be preferred over storing arbitrary mixed types in `List<Object>`.

## 8. Primitive Streams: `mapToInt`, `flatMapToInt`, and `mapMultiToInt`

When computing sums, averages, or numeric statistics, Stream provides primitive variants: `IntStream`, `LongStream`, and `DoubleStream`. They reduce boxing/unboxing compared to passing every number through wrappers like `Integer`.

| Goal | API | Result |
|---|---|---|
| One input `T` to exact one `int` | `mapToInt(ToIntFunction<T>)` | `IntStream` |
| One `T` to a sub-stream of 0..n `int` | `flatMapToInt(...)` | `IntStream` |
| One `T` emits 0..n `int` via `IntConsumer` | `mapMultiToInt(...)` | `IntStream` |
| Sum values | `IntStream.sum()` | `int` |
| Get summary statistics | `IntStream.summaryStatistics()` | `IntSummaryStatistics` |

From the order example, you can use `flatMap` and `mapToInt`:

```java
int totalUnits = orders.stream()
        .filter(Order::paid)
        .flatMap(order -> order.lines().stream())
        .mapToInt(Line::units)
        .sum();
```

Or emit integers directly with `mapMultiToInt`:

```java
int totalUnits = orders.stream()
        .filter(Order::paid)
        .mapMultiToInt((order, out) -> {
            for (Line line : order.lines()) {
                out.accept(line.units());
            }
        })
        .sum();
```

`mapMultiToInt` returns `IntStream`; similarly there are `mapMultiToLong` and `mapMultiToDouble`. There is no need to create `Stream<Integer>` before summing.

**Overflow note:** `IntStream.sum()` returns `int`. For potentially very large counts, you can switch to `long` using `mapToLong`, though `long` also has limits. When overflow detection is mandatory, choose checked addition or a suitable numeric type. This example counts **product units**, not monetary amounts; monetary systems should not use `double` when exact decimal precision is needed.

## 9. Lazy Evaluation, Short-Circuiting, and Single-Use Streams

`map`, `filter`, `flatMap`, and `mapMulti` are all **intermediate operations**: composing the pipeline itself does not traverse the entire source.

```java
List<String> source = List.of("java", "stream");

var pipeline = source.stream()
        .map(String::toUpperCase)
        .filter(word -> word.length() > 4);

// No terminal operation yet.
List<String> result = pipeline.toList();
System.out.println(result); // [STREAM]
```

Short-circuiting terminal or pipeline operations like `anyMatch`, `findFirst`, or `limit` may consume only part of the source:

```java
boolean hasLargeLine = orders.stream()
        .filter(Order::paid)
        .flatMap(order -> order.lines().stream())
        .anyMatch(line -> line.units() >= 3);
```

`anyMatch` can stop once a matching line is found; it does not necessarily process the entire list of orders.

### Do Not Rely on Transformation Side Effects

Streams are allowed to perform optimizations that do not change the observable result under the contract. A pipeline using only `map` followed by `count()` on a known-size source may be optimized so the mapper is never invoked:

```java
long count = List.of("a", "b", "c").stream()
        .map(s -> {
            // Never rely on this line always executing!
            System.out.println("mapping " + s);
            return s.toUpperCase();
        })
        .count();

System.out.println(count); // 3
```

Because `map` does not change element count, in this case counting may not need to execute the transformation. Never place database writes, email sending, state updates, or security checks that **must happen** inside `map`/`filter`/`flatMap`.

### Do Not Reuse a Consumed Stream

```java
var stream = orders.stream();

long count = stream.count();
// stream.map(Order::id).toList(); // Wrong: stream already consumed.
```

To run another query, create a new Stream from a re-traversable source:

```java
long count = orders.stream().count();
List<String> ids = orders.stream().map(Order::id).toList();
```

Streams backed by I/O resources may not be arbitrarily recreatable; consider lifecycle and source re-readability.

## 10. Encounter Order, Stateful Operations, and Non-Interference

With an ordered `List` source and sequential stream, operations such as `map`, `filter`, `flatMap`, and `mapMulti` preserve encounter order in accordance with the Stream contract. Values emitted by `mapMulti`'s mapper for a single element appear in the corresponding `accept` call order.

However, operations such as `sorted`, `distinct`, or `limit` alter ordering, count, or consumption behavior. `sorted` and `distinct` are **stateful** intermediate operations and may need to retain intermediate data.

```java
List<String> sortedSkus = orders.stream()
        .filter(Order::paid)
        .flatMap(order -> order.lines().stream())
        .map(Line::sku)
        .distinct()
        .sorted()
        .toList();
```

Here `distinct` deduplicates using `equals`, and `sorted` orders by `String`'s natural ordering. When returning results to users or other services, agree on whether to preserve encounter order or re-sort.

### Do Not Modify the Source While Executing a Stream

Functions passed to a Stream generally must be **non-interfering** (do not modify the underlying stream source) and **stateless** (do not depend on mutable state shared across elements).

Example to avoid:

```java
List<String> names = new java.util.ArrayList<>(
        List.of("An", "Bình", "Chi")
);

// Incorrect:
// names.stream().map(name -> {
//     names.add(name + "!"); // modifies the source being traversed
//     return name;
// }).toList();
```

Modifying the structure of the source collection from a mapper can cause errors or unreliable results. Create a separate result collection, or use an explicit loop if state updates are required.

When aggregating, prefer `sum`, `reduce`, or an appropriate `collect` instead of mutating a shared counter/mutable list inside lambdas—especially if planning to use parallel streams.

## 11. `null`, Empty Data, and Mapper Errors

How each operator handles `null` is a common source of confusion.

| Case | Key Behavior |
|---|---|
| `map` returns `null` | `null` can continue as a Stream element if downstream operations accept it |
| `filter` encounters a `null` element | The predicate must handle null itself if the source can contain null |
| `flatMap` mapper returns a **null Stream** | Treated as an empty Stream under the `Stream.flatMap` contract |
| `flatMap` sub-stream contains `null` elements | Null elements are not automatically removed |
| `mapMulti` emits `out.accept(null)` | Can pass null downstream; avoid if the domain forbids null |
| `Stream.toList()` | Result list is unmodifiable; do not assume it checks and removes null |
| `List.copyOf(...)` and `List.of(...)` | Reject null elements; not equivalent to `Stream.toList()` |

If the data domain specifies "no nulls," validate at the boundary or filter explicitly before calling methods such as `String::strip`:

```java
import java.util.ArrayList;
import java.util.Objects;

List<String> raw = new ArrayList<>();
raw.add(" Java ");
raw.add(null);
raw.add(" Stream ");

List<String> normalized = raw.stream()
        .filter(Objects::nonNull)
        .map(String::strip)
        .filter(s -> !s.isEmpty())
        .toList();

System.out.println(normalized); // [Java, Stream]
```

`List.of` is not suitable for building `raw` in this example because it forbids null elements. Immutable sources and newer APIs should prefer preventing null upfront rather than passing ambiguous values deep into a pipeline.

### Do Not Return `null` from `flatMap` as an Application Convention

The `flatMap` contract allows the mapper to return a null Stream and treats it as an empty Stream, but the clearer style is `Stream.empty()`:

```java
Stream<String> words = Stream.of("A B", "", "C")
        .flatMap(s -> s.isBlank()
                ? Stream.<String>empty()
                : java.util.Arrays.stream(s.split(" ")));
```

When each element produces only 0 or 1 value, `filter` + `map` is usually simpler. When data is invalid, use an exception or an explicit result type rather than "swallowing" errors with an empty Stream if the caller needs to know the operation failed.

## 12. I/O Sources: Lazy Processing Still Requires Closing Resources

Streams over a `List` or array typically hold no external resources. Conversely, certain streams from files, sockets, or data services **must be closed**.

Example splitting words in a file:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Arrays;
import java.util.List;
import java.util.Locale;

public class FileWords {
    public static List<String> readWords(Path path) throws IOException {
        try (var lines = Files.lines(path)) {
            return lines
                    .flatMap(line -> Arrays.stream(line.split("\\s+")))
                    .map(word -> word.toLowerCase(Locale.ROOT))
                    .filter(word -> !word.isBlank())
                    .toList();
        }
    }
}
```

`Files.lines(path)` creates a Stream that lazily reads the file contents. The `try`-with-resources block guarantees closing the Stream, whether the terminal operation finishes normally or throws an exception. Materializing the result via `toList()` inside the `try` block avoids returning a pipeline still attached to a closed file.

If the data is too large to fit entirely in memory, do not default to `toList()`. Design a suitable reduction/aggregation algorithm or process in chunks.

**Distinction:** `flatMap` closes sub-streams returned by the mapper after use; that does **not** replace the responsibility to close a resource-backed **source** Stream, nor does it guarantee all I/O sources are properly managed solely by calling a terminal operation.

## 13. `flatMap` vs. `mapMulti`: Choose by Data Shape, Not Trends

Both operators express **0..n** transformations, but differ in convenience:

| Criterion | `flatMap` | `mapMulti` |
|---|---|---|
| What does the mapper return? | A `Stream<R>` | Calls `Consumer<R>.accept` zero or more times |
| Flattening `List<List<T>>` | Very concise: `flatMap(List::stream)` | Requires lambda/loop |
| One input emits 0 or a few outputs across multiple conditions | Possible, often needs sub-streams | Very direct with `if` + `accept` |
| Conditional extraction from nested structures | Uses nested pipelines | Can use loops, patterns, and guards |
| Primitive specializations | `flatMapToInt`, `flatMapToLong`, `flatMapToDouble` | `mapMultiToInt`, `mapMultiToLong`, `mapMultiToDouble` |
| Generic types | Usually inferred well from sub-stream | Sometimes needs type witness `.<R>mapMulti` |
| Performance | Depends on mapper, source, and pipeline | Can avoid allocating many sub-streams in app code; benchmark needed |
| Clarity | Strong when data naturally forms Streams/sub-collections | Strong when deciding imperatively when to emit values |

### When Is `map` + `filter` Good Enough?

Do not write `flatMap` or `mapMulti` just to discard a single element:

```java
List<String> paidIds = orders.stream()
        .filter(Order::paid)
        .map(Order::id)
        .toList();
```

This clearly communicates: check one condition, then transform one object into one result.

### When Is `flatMap` the Natural Choice?

```java
List<String> allSkus = orders.stream()
        .flatMap(order -> order.lines().stream())
        .map(Line::sku)
        .toList();
```

Each order contains a collection of lines; flattening is direct and readable.

### When Is `mapMulti` Worth Considering?

```java
List<String> importantSkus = orders.stream()
        .<String>mapMulti((order, out) -> {
            if (!order.paid()) {
                return;
            }
            for (Line line : order.lines()) {
                if (line.units() >= 2) {
                    out.accept(line.sku());
                }
            }
        })
        .toList();
```

Here each order can emit zero, one, or many SKUs per business rules. `mapMulti` keeps all emission decisions in one mapper without creating sub-streams.

If the logic grows long with multiple nesting levels, extract a well-named helper method or use a regular loop. The Stream API is a tool for expressiveness, not a reason to turn every algorithm into a complex lambda.

## 14. Do Not Mistake Stream as an Automatic Solution for Parallelism

`stream()` creates a sequential pipeline by default. `parallelStream()` or `parallel()` enables parallel processing per the Stream contract, but does not mean the program is always faster.

```java
List<String> ids = orders.parallelStream()
        .filter(Order::paid)
        .map(Order::id)
        .toList();
```

With an ordered `List` source, `toList()` on an ordered stream preserves encounter order in the result. However, task count, lambda execution order across threads, timing, and scheduling overhead must **not** be relied upon for business logic.

Considerations:

- `map`, `filter`, `flatMap`, and `mapMulti` require non-interfering mappers that, in most cases, hold no state across elements.
- A shared `ArrayList` or `HashMap` updated from multiple lambdas can cause race conditions.
- `forEach` on a parallel stream does not guarantee execution order; `forEachOrdered` preserves encounter order for action processing per contract, but does not make arbitrary side effects thread-safe.
- Stateful operations like `distinct` or `sorted` may require synchronization or buffering, changing performance.
- Small datasets or lightweight mappers often do not offset parallelism overhead.
- Blocking I/O, connection limits, and business ordering require dedicated design rather than mechanically adding `parallel()`.

Prefer easily verifiable sequential pipelines first. When suspecting parallelism is needed, use a representative benchmark and check resource constraints, side effects, and ordered results.

## 15. Testing by Cardinality, Edge Data, and Side Effects

A Stream test should verify both **element count and ordering**, not merely that a desired element is present.

| Input | Operator | Expected Result |
|---|---|---|
| `["a", "b"]` | `map(String::toUpperCase)` | `["A", "B"]` (2 → 2) |
| `[1, 2, 3, 4]` | `filter(n -> n % 2 == 0)` | `[2, 4]` (4 → 2) |
| `[[], ["x", "y"], ["z"]]` | `flatMap(List::stream)` | `["x", "y", "z"]` (3 groups → 3 values) |
| `[[], ["x", "y"], ["z"]]` | `mapMulti` emitting each element | `["x", "y", "z"]` |
| Unpaid order | `filter(Order::paid)` | Excluded from pipeline |
| Paid order with 0 lines | `flatMap(Order::lines)` or `mapMulti` | Emits no lines |
| Line with `units == 1` | `mapMulti` with threshold ≥ 2 | Emits no SKU |
| Line with `units == 2` | `mapMulti` with threshold ≥ 2 | Emits exactly 1 SKU |
| Empty source | All four operations + `toList()` | Empty list |
| Source containing null | `map(String::strip)` | Needs prior null handling, otherwise NPE possible |

**Simple way to write a check:** reuse the records in `StreamTransformDemo`; you can add a test method or use your project's standard testing framework:

```java
static void verifySkuMapping(List<Order> orders) {
    List<String> skus = orders.stream()
            .filter(Order::paid)
            .<String>mapMulti((order, out) -> {
                for (Line line : order.lines()) {
                    if (line.units() >= 2) {
                        out.accept(line.sku());
                    }
                }
            })
            .toList();

    if (!skus.equals(List.of("book", "sticker", "notebook"))) {
        throw new AssertionError("Wrong mapMulti result: " + skus);
    }
}
```

The expected values above apply to the specific sample dataset in Section 2. In unit tests, pass explicit inputs so each test is independent. If unintended side effects are possible, also verify that the pipeline does not mutate the source list or domain objects.

## 16. Common Mistakes and Fixes

### 16.1. Using `map` While Expecting a Flattened Stream

```java
// Stream<Stream<Line>>: not flattened.
var nested = orders.stream()
        .map(order -> order.lines().stream());

// Stream<Line>: flattened.
var flat = orders.stream()
        .flatMap(order -> order.lines().stream());
```

If downstream needs `Line` rather than `Stream<Line>`, choose `flatMap`.

### 16.2. Skipping `filter` and Writing Everything with `flatMap`

`flatMap` can filter via `Stream.empty()`, but for selecting/excluding individual inputs, `filter` expresses intent better. Follow with `map` if the output is one-to-one.

### 16.3. Calling `mapMulti` Without Clear Output Type

If the compiler infers `Object` or reports a type mismatch on `toList()`, try a type witness `.<String>mapMulti(...)` or explicitly declare `Consumer<String>`.

### 16.4. Using a Stream Twice

After a terminal operation, a Stream cannot be reused. Create a new pipeline from a re-traversable source; do not store a Stream in an object and call `toList()` multiple times.

### 16.5. Believing Intermediate Lambdas Always Execute

Laziness, short-circuiting, and optimizations can prevent mappers from running on some or all elements depending on the terminal operation. Do not put mandatory side effects in `map`/`filter`.

### 16.6. Not Checking for `null`

`map` does not remove nulls itself; `flatMap` and `mapMulti` also do not guarantee **elements** sent downstream are non-null. Define a null contract and use validation or `filter(Objects::nonNull)` as appropriate.

### 16.7. Using Stream to Mutate the Source Collection

Do not modify the source `List`/`Set` inside a mapper. Produce a new result with a terminal operation or use a controlled loop.

### 16.8. Using `mapMulti` as an Asynchronous API

The output consumer is valid only during the mapper invocation. Do not store it or invoke it after the lambda finishes.

### 16.9. Concluding `mapMulti` Is Always Faster Than `flatMap`

Syntactic differences do not guarantee performance differences across every workload; JVM benchmarks require warm-up, representative data, and noise control. Code readability is equally important.

### 16.10. Overusing `parallel()`

Do not use a parallel stream simply because data has many elements without checking per-element cost, ordering, memory, synchronization, and side effects.

## 17. Operation Selection Checklist

You can use the following decision flowchart:

```mermaid
flowchart TD
    A["For one input element"] --> B{"Keep or discard only?"}
    B -- "Yes" --> C["filter"]
    B -- "No" --> D{"Always produce exact 1 result?"}
    D -- "Yes" --> E["map / mapToInt"]
    D -- "No, 0..n" --> F{"Existing sub-Stream/collection?"}
    F -- "Yes" --> G["flatMap / flatMapToInt"]
    F -- "No or conditional emission" --> H["Consider mapMulti / mapMultiToInt"]
```

When reviewing code:

- [ ] Do the mapper/predicate produce the expected output cardinality?
- [ ] Is the output type after each operation clearly inferred?
- [ ] Are null, empty data, and non-matching cases handled per contract?
- [ ] Do you need to preserve encounter order or re-sort?
- [ ] Are primitive Streams used if large numeric reductions are needed?
- [ ] Can the mapper throw errors or contain mandatory side effects?
- [ ] Is the source Stream consumed exactly once and closed if holding resources?
- [ ] Do `flatMap` and `mapMulti` make the code clearer than an ordinary loop?

## 18. Practice Exercises

**Exercise 1 — `map` and `filter`.** Create a list of usernames with leading/trailing whitespace, filter out blank names, normalize names with `String::strip`, and convert to lowercase. Explain why the order of transformation and filtering needs to swap in certain cases.

**Exercise 2 — `flatMap`.** From a `List<List<String>>` of topic groups, build a `List<String>` containing all keywords. Then add `distinct` and `sorted`; explain how the result changes.

**Exercise 3 — `mapMulti`.** Given a list of `Order` objects with line items, emit only SKUs with `units >= 3`. Ensure unpaid orders and orders with no line items produce no output.

**Exercise 4 — Primitive Stream.** Compute the total `units` of paid lines in two ways: `flatMap` + `mapToInt`, and `mapMultiToInt`. Verify that both results match.

**Exercise 5 — Pattern Matching.** Given a `List<Object>` containing `String`, `Integer`, and `null` (built with `ArrayList` since `List.of` forbids null), use `mapMulti` and `instanceof` to emit only non-blank strings. Explain how null is handled.

**Exercise 6 — Lazy Evaluation.** Write a pipeline containing a `map` with logging and a terminal `findFirst` or `count`. Observe log ordering/count, then explain why logging inside a mapper is not a reliable side-effect mechanism.

**Exercise 7 — Reading a File.** Use `Files.lines` to split words in a file, remove empty strings, and convert to lowercase. Use `try`-with-resources and do not leak a resource-bound Stream outside.

## 19. Official References

- [Java SE 27 — `Stream<T>`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Stream.html): `map`, `filter`, `flatMap`, `mapMulti`, terminal operations, and Stream rules.
- [Java SE 27 — `IntStream`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/IntStream.html): primitive streams, `sum`, and reductions.
- [Java SE 27 — `Optional<T>`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Optional.html): `stream()` to turn a present optional into one element or an empty optional into an empty Stream.
- [Java SE 27 — `Collectors`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Collectors.html): strategies for collecting/aggregating results.
- [Java SE 27 — `Files`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/Files.html): file-backed Stream sources and resource management requirements.
- [Java SE 27 — `Collection`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Collection.html): collection source contracts for Streams.

**Conclusion:** `map` transforms **1 → 1**, `filter` selects **1 → 0 or 1**, and `flatMap` and `mapMulti` handle **1 → 0..n**. Use `flatMap` when each input naturally maps to a sub-stream; consider `mapMulti` when conditionally emitting results without constructing sub-streams in application code. In Java 27, pipeline quality also depends on output types, empty-input behavior, `null` handling, laziness, side effects, resource management, and logic readability.
