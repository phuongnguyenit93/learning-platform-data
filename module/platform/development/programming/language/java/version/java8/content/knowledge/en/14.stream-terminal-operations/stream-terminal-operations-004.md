# count(), min(), and max() in the Stream API (Java 8+)

`count()`, `min()`, and `max()` are three **terminal operations** of Java Stream. They produce results from elements after the pipeline has applied stages such as `filter`, `map`, `distinct`, or `limit`. Once a terminal operation completes, that stream has been consumed; to compute another result from the same data source, a new stream must be created.

This lesson focuses on **counting elements**, **finding the minimum/maximum element by criteria**, handling empty sources, and choosing the right approach when all three statistics are needed. All of these are APIs still supported and used in modern Java.

## 1. Quick Distinction Among the Three Operations

| Operation | For `Stream<T>` | Meaning |
| --- | --- | --- |
| `count()` | Returns `long` | Number of elements reaching the terminal operation after intermediate stages |
| `min(comparator)` | Returns `Optional<T>` | Minimum element according to the supplied `Comparator` |
| `max(comparator)` | Returns `Optional<T>` | Maximum element according to the supplied `Comparator` |

For primitive numeric streams, `IntStream`, `LongStream`, and `DoubleStream` all have `count()` returning `long`; `min()` and `max()` **require no comparator** and return `OptionalInt`, `OptionalLong`, and `OptionalDouble`, respectively.

Point to remember: on `Stream<T>`, **there is no** zero-argument `stream.min()` or `stream.max()`; you must provide comparison criteria. On `IntStream`, `intStream.min()`/`max()` is valid.

## 2. `count()`: Counting Pipeline Results

`count()` counts the elements remaining after intermediate operations are applied. It returns `long`, even when the count is small.

```java
List<Integer> numbers = Arrays.asList(5, 2, 9, 2, 7);

long all = numbers.stream().count();                    // 5
long atLeastFive = numbers.stream().filter(n -> n >= 5).count(); // 3
long unique = numbers.stream().distinct().count();      // 4
long firstTwo = numbers.stream().limit(2).count();       // 2
```

*The lines above are illustrative snippets; a standalone runnable program is in section 7.*

- `filter(predicate).count()` is the way to count elements **matching a condition**; `count()` itself does not take a predicate.
- `distinct()` makes the count reflect distinct values by `equals`/`hashCode`; it does not automatically count "unique records" by a business key unless the equality criteria are defined properly.
- `flatMap(...)` can increase or decrease the element count; `limit(n)` can truncate the number of elements reaching `count()`.
- `count()` counts elements, not the sum of their values. To sum numbers, use aggregation operations such as `sum()` on a primitive stream.

If you only need the element count of an in-memory `Collection` with **no transformations**, `collection.size()` is usually more direct and expressive than creating a stream just to call `count()`. When counting after filtering or pipeline composition, `filter(...).count()` is appropriate.

### Optimization and Side Effects

In modern Java versions, `count()` can compute the element count directly from a known-sized source **without traversing each element**. Consequently, you must not expect `peek(...)`, a `map(...)` with side effects, or intermediate callbacks to run merely because `count()` follows. The following example **is not guaranteed** to print each string:

```java
long size = Arrays.asList("A", "B", "C").stream()
    .peek(System.out::println) // May not run
    .count();
```

Use streams to transform and aggregate data, keeping lambdas **stateless** and **non-interfering**; never attach mandatory business behavior to side effects in intermediate operations.

## 3. `min(comparator)` and `max(comparator)`: Comparing by Order

These two operations select an **element**, not merely a numeric value. For object streams, the smaller/larger criterion is defined by a `Comparator`.

```java
List<Integer> numbers = Arrays.asList(5, 2, 9, 2, 7);

Optional<Integer> smallest = numbers.stream()
    .min(Comparator.naturalOrder());  // Optional containing 2

Optional<Integer> largest = numbers.stream()
    .max(Comparator.naturalOrder());  // Optional containing 9
```

- `Comparator.naturalOrder()` uses the natural order of comparable elements, such as `Integer`, `Long`, or `String`. For strings, this is lexicographical string comparison, **not** numeric order of digits inside strings.
- `Comparator.comparingInt(Product::getPrice)` compares `Product` objects using the `int` property `price`. For `long`/`double`, use `comparingLong`/`comparingDouble` accordingly.
- `Comparator.reverseOrder()` **reverses** the order, so `min(reverseOrder())` selects the largest value under natural order. Determine the comparator first before interpreting "smallest/largest".
- When multiple elements share the same comparison key, do not rely on `min`/`max` picking a specific element from the tied group. Add a tie-breaker with `thenComparing(...)` if element selection must be deterministic and repeatable.

Business example: pick the cheapest and most expensive product, breaking ties by name:

```java
Comparator<Product> byPriceThenName =
    Comparator.comparingInt(Product::getPrice)
              .thenComparing(Product::getName);

Optional<Product> cheapest = products.stream().min(byPriceThenName);
Optional<Product> mostExpensive = products.stream().max(byPriceThenName);
```

This snippet uses the `Product` type defined in the full program below. If the requirement is only the lowest price rather than the cheapest **product**, `mapToInt(Product::getPrice).min()` expresses the intent more clearly.

### Comparator and Anomalous Data

A comparator should be consistent, hold no mutable state between comparisons, and define an order suitable for the data. If the source may contain `null`, define a handling rule before calling `min`/`max`: for example, filtering with `filter(Objects::nonNull)`. `Optional` cannot represent a `null` result; by API contract, `Stream.min/max` may throw `NullPointerException` if the selected element is `null`. Do not use string comparison results for numeric data stored as text when numeric value comparison is intended.

## 4. Empty Sources: Why `Optional` Matters So Much

`count()` on an empty stream returns **0**. However, there is no element to consider the smallest or largest, so `min()`/`max()` returns `Optional.empty()` or an empty primitive optional.

```java
long count = Stream.<Integer>empty().count(); // 0

Optional<Integer> min = Stream.<Integer>empty()
    .min(Comparator.naturalOrder());          // Optional.empty()

int safeMin = min.orElse(-1);                  // -1 is simply a default value we chose
boolean hasMin = min.isPresent();              // false
```

Choose one of the approaches according to your needs:
- `ifPresent(...)` or `isPresent()` when a result is optional.
- `orElse(defaultValue)` when **there is a sensible business default**.
- `orElseThrow(...)` when missing data is an error that must be reported.

Do not call `get()` or `getAsInt()` without being certain a value exists: on an empty optional, that throws `NoSuchElementException`. Never assume the min/max of an empty source is `0`; that is an application decision, not the semantics of the API.

## 5. Using Primitive Streams When Comparing Numeric Values

For numeric values, `IntStream`, `LongStream`, and `DoubleStream` allow computing min/max directly, avoiding boxing into `Integer`/`Long`/`Double` when you do not need to retain the full object.

| Stream type | `count()` | `min()` and `max()` |
| --- | --- | --- |
| `IntStream` | `long` | `OptionalInt` |
| `LongStream` | `long` | `OptionalLong` |
| `DoubleStream` | `long` | `OptionalDouble` |

```java
OptionalInt minInt = IntStream.of(8, 3, 12).min();  // OptionalInt[3]
OptionalInt maxInt = IntStream.of(8, 3, 12).max();  // OptionalInt[12]

OptionalInt minPrice = products.stream()
    .mapToInt(Product::getPrice)
    .min();
```

Each line creates a separate stream. When using `DoubleStream`, note that `NaN` or infinity values can affect ordering and results; sanitize or constrain input numbers before using them for business reporting.

## 6. Needing `count`, `min`, and `max` Together: Avoid Reusing the Same Stream

This is a common mistake:

```java
Stream<Integer> stream = numbers.stream();
long count = stream.count();
// stream.min(Comparator.naturalOrder()); // Wrong: stream has already been consumed
```

A stream can only be used once for a terminal operation. If the data lives in a re-readable `List`, call `numbers.stream()` **fresh** for each operation. Each call is then independent and may traverse the source in an additional pass.

If you need the **count, minimum, and maximum of a numeric property** all at once, use `summaryStatistics()` on a primitive stream or `Collectors.summarizingInt/Long/Double(...)` on an object stream to aggregate in a single pass:

```java
IntSummaryStatistics stats = products.stream()
    .collect(Collectors.summarizingInt(Product::getPrice));

if (stats.getCount() > 0) {
    long count = stats.getCount();
    int minPrice = stats.getMin();
    int maxPrice = stats.getMax();
}
```

`IntSummaryStatistics` also provides sum and average. However, **you must check `getCount() > 0`** before interpreting min/max: on an empty source, `getMin()` is `Integer.MAX_VALUE` and `getMax()` is `Integer.MIN_VALUE` (sentinel values), not real min/max results of the data. Primitive statistics produce the extreme **property values**; if you need to retain the corresponding **objects**, use `min(comparator)`/`max(comparator)` or design an appropriate collector.

## 7. Complete, Runnable Java Program

Create the file `StreamCountMinMaxDemo.java` with the following content. The program uses Stream APIs available since Java 8 and runs on modern JDKs (including Java 17+).

```java
import java.util.*;
import java.util.stream.*;

public class StreamCountMinMaxDemo {
    static final class Product {
        private final String name;
        private final int price;

        Product(String name, int price) {
            this.name = name;
            this.price = price;
        }

        String getName() {
            return name;
        }

        int getPrice() {
            return price;
        }
    }

    public static void main(String[] args) {
        List<Integer> numbers = Arrays.asList(5, 2, 9, 2, 7);

        long countAtLeastFive = numbers.stream()
                .filter(n -> n >= 5)
                .count();
        int min = numbers.stream()
                .min(Comparator.naturalOrder())
                .orElseThrow(() -> new IllegalStateException("empty"));
        int max = numbers.stream()
                .max(Comparator.naturalOrder())
                .orElseThrow(() -> new IllegalStateException("empty"));

        System.out.println("count >= 5: " + countAtLeastFive);
        System.out.println("min: " + min);
        System.out.println("max: " + max);

        List<Product> products = Arrays.asList(
                new Product("Mouse", 200),
                new Product("Keyboard", 500),
                new Product("Monitor", 3000));

        Comparator<Product> byPriceThenName =
                Comparator.comparingInt(Product::getPrice)
                          .thenComparing(Product::getName);

        Optional<Product> cheapest = products.stream().min(byPriceThenName);
        Optional<Product> mostExpensive = products.stream().max(byPriceThenName);

        System.out.println("cheapest: " +
                cheapest.map(Product::getName).orElse("(empty)"));
        System.out.println("most expensive: " +
                mostExpensive.map(Product::getName).orElse("(empty)"));

        OptionalInt primitiveMin = IntStream.of(8, 3, 12).min();
        System.out.println("primitive min: " + primitiveMin.orElse(-1));

        IntSummaryStatistics stats = products.stream()
                .collect(Collectors.summarizingInt(Product::getPrice));
        System.out.println("stats count/min/max: " +
                stats.getCount() + "/" + stats.getMin() + "/" + stats.getMax());

        System.out.println("empty stream count: " + Stream.empty().count());
        System.out.println("empty stream min present: " +
                Stream.<Integer>empty()
                      .min(Comparator.naturalOrder())
                      .isPresent());
    }
}
```

Compile and run:

```bash
javac -encoding UTF-8 StreamCountMinMaxDemo.java
java StreamCountMinMaxDemo
```

Standard output:

```text
count >= 5: 3
min: 2
max: 9
cheapest: Mouse
most expensive: Monitor
primitive min: 3
stats count/min/max: 3/200/3000
empty stream count: 0
empty stream min present: false
```

Explanation: the list `[5, 2, 9, 2, 7]` has three elements greater than or equal to 5 and extrema 2/9. `Product` is compared by price then by name; the product priced at 200 is cheapest, and 3000 is most expensive. `IntSummaryStatistics` computes 3 records, minimum price 200, and maximum price 3000 in one collection pass. The empty source case gives count 0 and no minimum.

## 8. Common Mistakes and How to Choose the API

| Situation | How to handle |
| --- | --- |
| Count elements matching a condition | `stream.filter(condition).count()` |
| Count distinct values | `stream.distinct().count()` (by `equals`/`hashCode`) |
| Need the object with smallest/largest property | `stream.min(Comparator.comparingInt(...))` / `max(...)` |
| Only need extreme `int` value | `stream.mapToInt(...).min()` / `max()` |
| Source may be empty | Handle `Optional`; do not call `get()` unchecked |
| Need count/min/max of a numeric property in one pass | `summaryStatistics()` or `Collectors.summarizingInt(...)`; check count before reading extrema |
| Calling two terminal operations on the same stream | Create a new stream from the source or aggregate into one combined result |
| Using `min` with a reversed comparator | Result is the extreme under the **reversed order**, which may differ from intent |
| Need clear order when prices tie | Add `thenComparing(...)` to define a tie-breaker |
| Putting state updates in `peek`/`map` and expecting `count()` to trigger them | Drop reliance on side effects; pipeline may optimize away callback execution |

Regarding complexity, finding min/max on a normal finite stream requires traversing the eligible elements (typically `O(n)`); `count()` may also require traversal, though it is allowed to optimize when source size is known. Each terminal operation by itself does not require holding all elements in memory; actual cost also depends on intermediate operations like `sorted` or `distinct`. On an unbounded source, an unconstrained `count/min/max` can run forever; use a finite source or bound the pipeline when needed.

**Self-check:** Given `List<Integer> values = Arrays.asList(8, 2, 2, 7);`, `values.stream().distinct().count()` yields **3**, `min(Comparator.naturalOrder())` is **2**, and `max(...)` is **8**; each operation must receive a fresh stream.

### Current Reference Documentation

- [`Stream` — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Stream.html): contracts of `count`, `min`, `max`, and pipeline optimization capabilities.
- [`IntStream` — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/IntStream.html): terminal operations on primitive `int`.
- [`IntSummaryStatistics` — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/IntSummaryStatistics.html): count/min/max and values on empty sources.