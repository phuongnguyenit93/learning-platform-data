# Collectors.minBy, maxBy, and Optional Results in Java Stream

`Collectors.minBy(...)` and `Collectors.maxBy(...)` are two **Collectors** available since Java 8 and still part of the current Java API. They select **one minimum or maximum element according to a comparison rule supplied by the developer**, then wrap the result in an `Optional<T>`. This lesson belongs to the **Basic Collectors** group: the goal is to understand how to use both Collectors, the role of `Comparator`, how empty Streams are handled, and why the result must be `Optional`.

Typical examples: finding the cheapest product in a list, the most expensive product in each group, or the highest score in each partition branch. `minBy` and `maxBy` use **an explicit comparison criterion**; they do not automatically know what "smaller/larger" means in business terms without a `Comparator`.

## 1. API and Execution Flow

Important signatures:

~~~java
// In java.util.stream.Collectors:
public static <T> Collector<T, ?, Optional<T>> minBy(
        Comparator<? super T> comparator);

public static <T> Collector<T, ?, Optional<T>> maxBy(
        Comparator<? super T> comparator);
~~~

These are **illustrative signatures taken from the API**, not a standalone Java program. Usage:

~~~java
Optional<T> smallest = stream.collect(Collectors.minBy(comparator));
Optional<T> largest  = stream.collect(Collectors.maxBy(comparator));
~~~

The snippet above is a **general template**: replace `T`, `stream`, and `comparator` with concrete values in your program.

Explaining the parts:

1. `Comparator<? super T>` defines comparison ordering. When `compare(a, b) < 0`, `a` comes **before** `b` under the comparator.
2. `minBy(comparator)` picks the **smallest element under that ordering**. `maxBy(comparator)` picks the **largest element**.
3. `collect(...)` is a **terminal operation**: it consumes the Stream to aggregate the result. A consumed Stream cannot be reused for another collect.
4. Both return `Optional<T>`. The `Optional` either holds the selected element or is empty if there were no input elements.
5. Selecting an extreme is a form of **reduction**; per the API contract, `Collectors.minBy(cmp)` is equivalent in reduction semantics to `Collectors.reducing(BinaryOperator.minBy(cmp))`, and likewise for `maxBy`.

For example, with prices `[10, 30, 250, 600]` compared in ascending order: `minBy` yields `10`, `maxBy` yields `600`. On an empty Stream, **there is no extreme element**, so the result is `Optional.empty()`, never `null`, `0`, or an arbitrary default.

## 2. Distinguishing Collectors from Stream.min/max

Java Stream also has two direct terminal operations:

~~~java
Optional<T> smallest = stream.min(comparator);
Optional<T> largest  = stream.max(comparator);
~~~

| Call | Return Type | When to Use |
|---|---|---|
| `stream.min(cmp)` | `Optional<T>` | Only need the minimum of a single Stream |
| `stream.max(cmp)` | `Optional<T>` | Only need the maximum of a single Stream |
| `stream.collect(Collectors.minBy(cmp))` | `Optional<T>` | Need min as a Collector, especially when composing with other Collectors |
| `stream.collect(Collectors.maxBy(cmp))` | `Optional<T>` | Need max as a downstream Collector in grouping/partitioning |

When you only need the extreme of **the entire Stream**, `stream.min(cmp)` or `stream.max(cmp)` is usually more concise. The strength of `Collectors.minBy/maxBy` shines when used as a **downstream collector** of `groupingBy(...)`, `partitioningBy(...)`, or other Collector compositions.

Both approaches rely on a `Comparator`, return `Optional` when the stream may be empty, and avoid sorting the entire list before picking an extreme. However, if two elements are **equal under the Comparator**, do not rely on which exact object the API chooses, especially under parallel execution. Add a secondary criterion when reproducible selection is needed.

## 3. Comparator Defines "Smallest" and "Largest"

Common Comparators:

~~~java
Comparator<Integer> ascendingNumbers = Integer::compare;
Comparator<String> alphabetical = Comparator.naturalOrder();
Comparator<String> byLength = Comparator.comparingInt(String::length);
~~~

These are valid declarations when placed in a method importing `java.util.Comparator`. Meaning:

- `ascendingNumbers`: the numerically smaller number is selected by `minBy`.
- `alphabetical`: strings are compared by the natural ordering of `String`, not by length.
- `byLength`: the shortest string is min, the longest string is max. Two strings of equal length are considered equal under this comparator.

For business objects, express the comparison field clearly:

~~~java
Comparator<Product> byPrice = Comparator.comparingInt(p -> p.price);
~~~

This is an **illustrative code snippet** assuming a `Product` type and `price` field are declared. In the complete program below, we use an `Item` class and add a name tie-breaker:

~~~java
Comparator<Item> byPriceThenName = Comparator
        .comparingInt((Item item) -> item.price)
        .thenComparing(item -> item.name);
~~~

When two products have the same price, `thenComparing` compares by name next. If you want **descending** price order, you could use `byPriceThenName.reversed()`; however, `minBy` would then pick the **highest** price under the reversed criterion. To avoid confusing readers, it is usually better to keep Comparators ascending and pick `minBy` or `maxBy` as required.

**Warning about null:** `Optional` cannot hold a `null` value. Even though `Comparator.nullsFirst/nullsLast` can compare nulls, if the chosen element is null, the reduction may throw `NullPointerException`. For extreme-value selection, the clean approach is to remove or handle nulls **before** collecting, such as `filter(Objects::nonNull)`, then apply a suitable Comparator.

## 4. Complete Runnable Example: min, max, Empty, and Downstream

Create file `MinMaxCollectorDemo.java`. The example uses Java 8 APIs and compiles and runs on JDK 17+; `TreeMap` is used solely for stable group print order:

~~~java
import java.util.Arrays;
import java.util.Comparator;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.TreeMap;
import java.util.stream.Collectors;
import java.util.stream.Stream;

public class MinMaxCollectorDemo {
    static final class Item {
        final String name;
        final String category;
        final int price;

        Item(String name, String category, int price) {
            this.name = name;
            this.category = category;
            this.price = price;
        }

        String label() {
            return name + "(" + price + ")";
        }
    }

    public static void main(String[] args) {
        List<Item> items = Arrays.asList(
                new Item("Pen", "office", 10),
                new Item("Notebook", "office", 30),
                new Item("Mouse", "device", 250),
                new Item("Keyboard", "device", 600)
        );

        Comparator<Item> byPriceThenName = Comparator
                .comparingInt((Item item) -> item.price)
                .thenComparing(item -> item.name);

        Optional<Item> min = items.stream()
                .collect(Collectors.minBy(byPriceThenName));

        Optional<Item> max = items.stream()
                .collect(Collectors.maxBy(byPriceThenName));

        System.out.println("Minimum: "
                + min.map(Item::label).orElse("none"));
        System.out.println("Maximum: "
                + max.map(Item::label).orElse("none"));

        Optional<Item> empty = Stream.<Item>empty()
                .collect(Collectors.minBy(byPriceThenName));
        System.out.println("Empty: " + empty);

        Map<String, Optional<Item>> maxByCategory = items.stream()
                .collect(Collectors.groupingBy(
                        item -> item.category,
                        TreeMap::new,
                        Collectors.maxBy(byPriceThenName)
                ));

        maxByCategory.forEach((category, result) ->
                System.out.println(category + ": "
                        + result.map(Item::label).orElse("none")));

        Map<Boolean, Optional<Integer>> byEven =
                Arrays.asList(3, 5, 9).stream()
                        .collect(Collectors.partitioningBy(
                                n -> n % 2 == 0,
                                Collectors.maxBy(Integer::compareTo)
                        ));

        System.out.println("Even: " + byEven.get(true));
        System.out.println("Odd: " + byEven.get(false));
    }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 MinMaxCollectorDemo.java
java MinMaxCollectorDemo
~~~

Stdout:

~~~text
Minimum: Pen(10)
Maximum: Keyboard(600)
Empty: Optional.empty
device: Keyboard(600)
office: Notebook(30)
Even: Optional.empty
Odd: Optional[9]
~~~

**Part-by-part explanation:**

- `min` selects `Pen` at price `10`, while `max` selects `Keyboard` at price `600`; `Optional.map(Item::label)` transforms the inner element into a display string, and `orElse("none")` provides a fallback if empty.
- An empty Stream returns `Optional.empty`. Do not fabricate a dummy product with price 0 to represent a missing result.
- `groupingBy` categorizes by `category`, then `Collectors.maxBy` selects the most expensive item **within each group**. The map value type is `Optional<Item>`, not `Item`; `TreeMap` prints `device` before `office` in ascending key order.
- `partitioningBy` splits into even/odd. The input `3, 5, 9` contains no even numbers, yet the partition map **still has both keys** `true` and `false`. The `true` branch receives `Optional.empty` from downstream `maxBy`; the `false` branch receives `Optional[9]`.

If switched to a parallel Stream, reduction expressions still require a valid Comparator that does not mutate external state. The print order in this example comes from iterating `TreeMap` at the end; **do not** infer execution step order inside a parallel pipeline.

## 5. Why Is the Result an Optional?

`Optional<T>` expresses that an extreme element may **either exist or be absent**. It forces caller code to address empty-data cases instead of silently receiving `null` or a fake sentinel value.

| Input Data | Result of `minBy(Integer::compareTo)` | Result of `maxBy(Integer::compareTo)` |
|---|---|---|
| `[]` | `Optional.empty` | `Optional.empty` |
| `[7]` | `Optional[7]` | `Optional[7]` |
| `[4, 7, 2]` | `Optional[2]` | `Optional[7]` |

Emptiness can happen because the source list is empty, or because earlier `filter` steps dropped all elements. `Optional.empty()` does not mean the minimum value is 0, nor should it automatically mean corrupt data: it simply says **there were no elements to choose from**.

Safe handling approaches:

~~~java
Optional<Integer> minimum = java.util.stream.Stream.of(4, 7, 2)
        .collect(java.util.stream.Collectors.minBy(Integer::compareTo));

minimum.ifPresent(value -> System.out.println("Min = " + value));

int valueOrFallback = minimum.orElse(-1);

int valueOrThrow = minimum.orElseThrow(
        () -> new IllegalStateException("No elements"));
~~~

This snippet runs **when placed inside `main`** with `import java.util.Optional`. `ifPresent` executes only when a value exists; `orElse(-1)` returns a fallback if empty; `orElseThrow(...)` intentionally throws if data is required to exist. The value `-1` is purely an application convention, unrelated to the Comparator or Collector identity.

Other options:

- `optional.map(f)` transforms the value **inside** if present, still returning an `Optional`.
- `optional.orElse(defaultValue)` uses a default value. The `defaultValue` expression is evaluated before the method call, even when the `Optional` already holds a value.
- `optional.orElseGet(supplier)` invokes the supplier to build the default only when the Optional is empty; suitable when creating the fallback is expensive.
- `optional.isPresent()` or `optional.ifPresent(consumer)` for conditional handling; `Optional.isEmpty()` has existed since Java 11 and remains supported in modern JDKs.
- Avoid `optional.get()` unless presence has already been proven: an empty Optional throws `NoSuchElementException`. Do not compare `optional == Optional.empty()` to test presence; use the Optional API.

Do not store `Optional` in collections as a substitute for real data when you actually need a guaranteed element; decide the application policy clearly: skip empty groups, display "no data", use a valid fallback, or report an error.

## 6. Downstream Collector: Grouping and Partitioning

### 6.1. `groupingBy(..., minBy/maxBy)`

Common pattern:

~~~java
Map<String, Optional<Item>> cheapestByCategory = items.stream()
        .collect(Collectors.groupingBy(
                item -> item.category,
                Collectors.minBy(byPriceThenName)
        ));
~~~

This is a **reused snippet** referencing `Item`, `items`, `byPriceThenName`, and imports from section 4; not a standalone program. Each key is a group; the value is `Optional<Item>` holding the cheapest item per the Comparator in that group.

An important detail: when using `groupingBy` directly on an empty Stream, the result is normally an **empty map**, with no key holding `Optional.empty`. `groupingBy` creates keys from grouped elements; it does not invent categories absent from the input. For groups that do have elements, downstream `minBy` receives non-empty data; nevertheless, the return type remains `Optional<Item>` per the Collector API.

If the application needs to display **every predefined category**, even those with no products, you must merge the canonical categories with the result map using a separate rule. Do not assume `groupingBy` supplies entries for empty categories.

### 6.2. `partitioningBy(..., minBy/maxBy)`

`partitioningBy(predicate, downstream)` splits elements into two boolean partitions. Unlike `groupingBy`, the result contains both `true` and `false` even when one branch has zero elements; the empty branch is represented by downstream `minBy` or `maxBy` as `Optional.empty`.

~~~java
Map<Boolean, Optional<Integer>> smallestByParity =
        java.util.Arrays.asList(3, 5, 9).stream()
                .collect(Collectors.partitioningBy(
                        n -> n % 2 == 0,
                        Collectors.minBy(Integer::compareTo)
                ));
~~~

This snippet sits inside `main` and requires importing `java.util.Map` and `java.util.stream.Collectors`. `smallestByParity.get(true)` returns `Optional.empty` because there are no even numbers; `smallestByParity.get(false)` is `Optional[3]`. This is a practical case showing **an empty Optional can appear in a downstream branch even when the overall source is non-empty**.

### 6.3. When You Only Need One Extreme

When grouping/partitioning is not needed, write:

~~~java
Optional<Item> cheapest = items.stream().min(byPriceThenName);
Optional<Item> priciest = items.stream().max(byPriceThenName);
~~~

Both lines reuse variables from section 4. The results have the same extreme semantics as `Collectors.minBy/maxBy`, expressed more concisely. When there are multiple comparison criteria, create well-named Comparators rather than nesting hard-to-read reversals.

## 7. Correctness and Performance Principles

**Valid Comparator:** must behave consistently, obey the comparison contract, produce no side effects, and not depend on state changing during collection. `Comparator.comparingInt(...)`, `thenComparing(...)`, `naturalOrder()`, and `reversed()` are current APIs for expressing these rules.

**Ties (equal extremes):** if `cmp.compare(a, b) == 0`, both are valid under that criterion. Do not rely on "the first element definitely wins" as a Collector contract. When consistent selection is required, add a stable tie-breaker such as name or immutable ID via `thenComparing(...)`.

**Avoid sorting everything:** to find one min/max, a single pass of direct comparisons suffices, taking linear time in element count (roughly `O(n)` comparisons); calling `sorted(...).findFirst()` forces unnecessary sorting at typically higher cost. Choose `min/max` or `minBy/maxBy` when you only want one extreme.

**Parallelism:** finding extremes can merge branch results. Keep the Comparator stateless and non-interfering with the source for reliable results; parallel Streams are not automatically faster on small data. Never log, write external data, or mutate objects being compared inside a Comparator.

**Null:** avoid letting the selected element be null. `Optional` cannot contain null; with a Stream containing nulls and a null-tolerant Comparator, reduction can still hit `NullPointerException` if the chosen element is null. Sanitize data before comparing instead of hoping Optional turns null into empty.

**Avoid unnecessary boxing:** if the input is an `IntStream`, call `min()`/`max()` directly to get `OptionalInt`, rather than boxing into `Stream<Integer>` just to use a Collector. Choose according to data type and downstream needs.

## 8. Common Mistakes

1. **Confusing `minBy`/`maxBy` with sorting.** They select **one** extreme value according to the Comparator; they do not produce a sorted list.
2. **Assigning the result to `T` instead of `Optional<T>`.** `Collectors.maxBy(...)` returns a Collector; only after `collect(...)` do you get `Optional<T>`, and emptiness must still be handled.
3. **Calling `Optional.get()` unconditionally.** If `filter` leaves no elements or a partition branch is empty, code throws `NoSuchElementException`. Use `map`, `ifPresent`, `orElse`/`orElseGet`, or `orElseThrow` intentionally.
4. **Reversing a Comparator and forgetting what min/max mean.** `minBy(comparator.reversed())` picks the largest value under the original comparator. Name Comparators by business meaning.
5. **Not handling ties.** For two products with the same price, a price-only Comparator treats them as equal; add `thenComparing` on name/ID when stable selection is required.
6. **Forgetting `Optional.empty` in downstream collectors.** With `partitioningBy`, one branch may be empty; the map still has the key, with an empty Optional value.
7. **Using `groupingBy` and expecting keys for empty groups.** `groupingBy` does not invent all expected groups; add missing keys from application categories when needed.
8. **Comparator mutating state or depending on mutable fields.** Changing fields used in comparison during reduction makes results unpredictable. Compare on stable information.
9. **Forcing a Collector for a simple case.** Finding direct min/max over an entire Stream is usually cleaner with `stream.min/max`; `Collectors.minBy/maxBy` shines when nested inside other Collectors.

## 9. Short Exercises and Answers

**Exercise 1.** With `Stream.of(5, 8, 2)` and `Integer::compareTo`, what do `minBy` and `maxBy` return? What if replaced by an empty Stream?

**Exercise 2.** A Stream has three products all priced at 100 with different names. Why is `Collectors.minBy(Comparator.comparingInt(p -> p.price))` insufficient to determine which specific product is picked? What must be done for deterministic results?

**Exercise 3.** Why does `Collectors.groupingBy(category, Collectors.maxBy(cmp))` return `Map<K, Optional<V>>`, and why can `Collectors.partitioningBy(predicate, Collectors.maxBy(cmp))` contain `Optional.empty` even if the initial list is non-empty?

**Exercise 4.** When you only need the smallest element of an integer Stream, should you prefer `stream.min(cmp)` or `stream.collect(Collectors.minBy(cmp))`? When is the Collector option better?

**Suggested answers:**

1. `Optional[2]` and `Optional[8]`; on an empty Stream, both return `Optional.empty`.
2. Because the price-only Comparator evaluates them as equal and gives no tie-breaking criterion; add `thenComparing` on a stable field such as name or ID.
3. `groupingBy` generates keys from seen elements; `partitioningBy` always has both boolean keys and one branch may receive zero elements. Downstream `maxBy` returns `Optional.empty` for that branch.
4. `stream.min(cmp)` is shorter and clearer for a single Stream; `Collectors.minBy(cmp)` is suited to passing as a downstream Collector for grouping/partitioning.

## Key Takeaway

`Collectors.minBy` and `Collectors.maxBy` remain current APIs for selecting an extreme element **according to a Comparator**, yielding `Optional<T>`. **An empty Stream returns Optional.empty**, with no default "0" or null value. Handle the Optional per business rules; add a tie-breaker when stable selection is needed; use `stream.min/max` for direct extremes, and use the Collectors when composing with `groupingBy` or `partitioningBy`.

### Currently Applicable Official References

- [Oracle Java SE 26 — Collectors.minBy, maxBy, groupingBy, and partitioningBy](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Collectors.html)
- [Oracle Java SE 26 — Stream.min and Stream.max](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Stream.html)
- [Oracle Java SE 26 — Optional](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Optional.html)
- [Oracle Java SE 26 — Comparator](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Comparator.html)
