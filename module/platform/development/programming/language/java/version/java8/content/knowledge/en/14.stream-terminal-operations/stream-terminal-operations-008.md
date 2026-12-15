# reduce and collect in Data Aggregation (Java Stream)

## 1. Problem and Role in the Stream Pipeline

In real-world applications, data frequently needs to be **aggregated**: summing revenue, finding a maximum value, counting orders by status, grouping transactions by customer, or building a `Map` from a list. Java Stream provides two core terminal operations:

- **`reduce`**: combines elements using an operation to produce **a single result value** such as a sum, product, maximum, or a new immutable object.
- **`collect`**: gathers elements into an **aggregated structure or result**, typically using a mutable container such as `List`, `Set`, `Map`, or a `Collector` computing statistics.

Consider the pipeline `source → filter → map → reduce/collect`: `filter` and `map` are intermediate stages, while `reduce`/`collect` trigger traversal and terminate the pipeline. After a terminal operation, do not reuse the same `Stream` object; create a fresh stream from the source if you need to compute another result.

**Quick choice:** need a single value and an operation that does not mutate the accumulator object → consider `reduce`; need grouping, collecting into a collection, counting by key, or combining multiple metrics → use `collect` and `Collectors`. For simple sums/counts, prefer specialized operations such as `mapToInt(...).sum()`, `count()`, `min()`, and `max()` when they express the intent more clearly.

## 2. `reduce`: Value-Based Reduction

The reduction operation must be **associative**: `f(f(a,b),c)` must have the same semantic result as `f(a,f(b,c))`. This matters because Streams may split data into chunks during parallel execution; the splitting and combining order need not match sequential traversal.

### 2.1. Without an Identity Value: `Optional<T> reduce(BinaryOperator<T>)`

~~~java
Optional<Integer> highest = Stream.of(4, 9, 2).reduce(Integer::max);
int result = highest.orElse(0); // 9

Optional<Integer> absent = Stream.<Integer>empty().reduce(Integer::max);
// absent == Optional.empty()
~~~

The return type is `Optional<T>` because the stream may be empty. Never call `get()` without knowing a value is present; use `orElse`, `orElseGet`, or `ifPresent` as required by business rules. On an empty stream, this overload returns `Optional.empty()`.

### 2.2. With an Identity Value: `T reduce(T identity, BinaryOperator<T>)`

~~~java
int sum = Stream.of(4, 9, 2).reduce(0, Integer::sum); // 15
int product = Stream.of(4, 9, 2).reduce(1, (a, b) -> a * b); // 72
int emptySum = Stream.<Integer>empty().reduce(0, Integer::sum); // 0
~~~

`identity` must be the **identity element** of the combining operation: `0` for addition, `1` for multiplication. The result for an empty stream is `identity` itself. Do not pick an arbitrary value—initializing a sum with `10`, for example, can yield wrong results, especially on parallel streams where multiple branches can apply the identity value.

Note: integer addition/subtraction carries overflow risk; subtraction and division lack the associativity required for general `reduce`. With floating-point numbers, evaluation order can also slightly alter results due to rounding.

### 2.3. Changing the Result Type: `<U> U reduce(U identity, BiFunction<U,T,U> accumulator, BinaryOperator<U> combiner)`

- `identity`: the identity value of result type `U`.
- `accumulator`: combines an intermediate result of type `U` with a source element of type `T`.
- `combiner`: merges two intermediate results of type `U` when the pipeline is partitioned. It must be compatible with `identity` and `accumulator`.

~~~java
int totalCharacters = Stream.of("Java", "API")
    .reduce(0, (length, word) -> length + word.length(), Integer::sum);
// totalCharacters = 7
~~~

Here the input elements are `String` while the result is `Integer`. However, for this task, the approach below is usually shorter and easier to optimize:

~~~java
int totalCharacters = Stream.of("Java", "API")
    .mapToInt(String::length)
    .sum(); // 7
~~~

### 2.4. When Is `reduce` Truly Appropriate?

- Summing immutable values, such as `BigDecimal`: `amounts.reduce(BigDecimal.ZERO, BigDecimal::add)`.
- Picking the best value via an associative combiner, e.g., `reduce(BigDecimal::max)`.
- Defining a custom immutable reduction when specialized APIs are insufficient.

**Do not use `reduce` to mutate an accumulating `ArrayList`, `HashMap`, or `StringBuilder`.** `reduce` requires a stateless combining operation; using a mutable container can easily corrupt results in parallel execution. For mutable containers, use `collect`.

## 3. `collect`: Container-Based Aggregation

### 3.1. Two Ways to Call It

**Common form — `collect(Collector)`:**

~~~java
List<String> names = Stream.of("Java", "Stream")
    .collect(Collectors.toList());

Map<Integer, List<String>> byLength = Stream.of("Java", "API", "Stream")
    .collect(Collectors.groupingBy(String::length));
~~~

`Collectors` provides standard collectors; `groupingBy` classifies elements by key and applies a downstream collector to each group.

**Three-argument form — `collect(supplier, accumulator, combiner)`:**

~~~java
List<String> names = Stream.of("Java", "Stream")
    .collect(ArrayList::new, ArrayList::add, ArrayList::addAll);
// names = [Java, Stream]
~~~

`supplier` creates a new container; `accumulator` adds an element to the container; `combiner` merges two containers. Unlike `reduce`, *mutating the internal container* is the exact design purpose of `collect`. On a parallel stream, the library can create independent temporary containers and then combine them. Never share a single external `ArrayList` across multiple threads.

### 3.2. Understanding the Anatomy of a `Collector`

A general collector has five conceptual components: **supplier** creates the accumulator state, **accumulator** incorporates an element, **combiner** merges states, **finisher** transforms the accumulated state into the final result, and **characteristics** describe its properties (such as ordering or concurrency). Using `Collectors.groupingBy`, `counting`, or `reducing` leverages predefined collectors instead of reimplementing this entire mechanism manually.

## 4. Widely Used Aggregation Recipes

| Need | Expression / Collector | What to remember |
| --- | --- | --- |
| Sum integer values | `mapToInt(f).sum()`, `Collectors.summingInt(f)` | `summingInt` is convenient as a downstream collector of `groupingBy`. |
| Count elements | `count()` or `Collectors.counting()` | `counting` is very useful for counting per group. |
| Average / statistics | `averagingInt(f)`, `summarizingInt(f)` | `IntSummaryStatistics` holds count, sum, min, max, average; use `long` or `BigDecimal` if the data domain requires it. |
| Build a list | `Collectors.toList()` | Makes no guarantee on the concrete implementation type or mutability of the returned list. |
| Need a mutable `ArrayList` | `Collectors.toCollection(ArrayList::new)` | Container/type requirement is stated explicitly. |
| Deduplicate | `Collectors.toSet()` | No iteration order guarantee; if order is needed, use `toCollection(LinkedHashSet::new)`. |
| Join strings | `Collectors.joining(", ")` | Usually clearer and more efficient than repeated string concatenation with `reduce`. |
| Group by property | `groupingBy(classifier)` | Returns `Map<K,List<T>>`; does not guarantee key order by default. |
| Split by true/false condition | `partitioningBy(predicate)` | Always contains both `true` and `false` keys, even if one side is empty. |
| Convert to key/value map | `toMap(keyMapper, valueMapper, mergeFunction)` | Duplicate keys can occur; must specify how to merge. |

### 4.1. Grouping with Downstream Collectors

The snippets below assume `List<OrderLine> lines`; each `OrderLine` has `category()` and `quantity()` as in the complete program in section 5.

~~~java
Map<String, Long> numberOfLinesByCategory = lines.stream()
    .collect(Collectors.groupingBy(
        OrderLine::category,
        Collectors.counting()
    ));

Map<String, Integer> unitsByCategory = lines.stream()
    .collect(Collectors.groupingBy(
        OrderLine::category,
        Collectors.summingInt(OrderLine::quantity)
    ));

Map<String, IntSummaryStatistics> statsByCategory = lines.stream()
    .collect(Collectors.groupingBy(
        OrderLine::category,
        Collectors.summarizingInt(OrderLine::quantity)
    ));
~~~

The strength here: the *classification* (`groupingBy`) and the *per-group aggregation* (`counting`, `summingInt`, `summarizingInt`) are separated and easy to change independently. You can also use `mapping` downstream to extract only the needed field.

### 4.2. Duplicate Keys When Collecting into a `Map`

If two transactions share the same product code, calling `toMap(OrderLine::product, OrderLine::quantity)` **does not automatically sum quantities**: it throws `IllegalStateException` upon encountering a duplicate key. You must specify a merge rule:

~~~java
Map<String, Integer> quantityByProduct = lines.stream()
    .collect(Collectors.toMap(
        OrderLine::product,
        OrderLine::quantity,
        Integer::sum
    ));
~~~

`Integer::sum` adds quantities for duplicate-key entries. If keys should be sorted, pass `TreeMap::new` as the fourth argument; if insertion order is needed, consider `LinkedHashMap::new` along with appropriate encounter order conditions. Do not infer display order from a default `HashMap`.

### 4.3. Mutable Lists vs. Unmodifiable Lists on Modern JDKs

`Collectors.toList()` has existed since Java 8, yet **does not guarantee** the returned list is mutable. If you genuinely need to mutate it after collecting, use `Collectors.toCollection(ArrayList::new)`. On JDK 16+, `stream.toList()` returns an **unmodifiable** list, unlike assuming `Collectors.toList()` always yields an `ArrayList`; choose the API based on requirements rather than accidental behavior of a particular JDK version.

## 5. Complete Example: Aggregating Sales Data

Suppose we have four sales order lines and need total units, total revenue, largest line amount, revenue/count by category, units by product, and the number of lines exceeding a threshold. The program below uses **Java 8-compatible syntax and Stream APIs**, while compiling and running cleanly on JDK 17+.

Save the content to **StreamAggregationDemo.java**:

```java
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.TreeMap;
import java.util.stream.Collectors;

public class StreamAggregationDemo {
    static final class OrderLine {
        private final String category;
        private final String product;
        private final int quantity;
        private final BigDecimal unitPrice;

        OrderLine(String category, String product, int quantity, String unitPrice) {
            this.category = category;
            this.product = product;
            this.quantity = quantity;
            this.unitPrice = new BigDecimal(unitPrice);
        }

        String category() { return category; }
        String product() { return product; }
        int quantity() { return quantity; }

        BigDecimal amount() {
            return unitPrice.multiply(BigDecimal.valueOf(quantity));
        }
    }

    public static void main(String[] args) {
        List<OrderLine> lines = Arrays.asList(
            new OrderLine("Book", "Java", 2, "150.00"),
            new OrderLine("Book", "SQL", 1, "100.00"),
            new OrderLine("Course", "Stream", 3, "80.00"),
            new OrderLine("Book", "Java", 1, "150.00")
        );

        int totalUnits = lines.stream()
            .mapToInt(OrderLine::quantity)
            .sum();

        BigDecimal totalRevenue = lines.stream()
            .map(OrderLine::amount)
            .reduce(BigDecimal.ZERO, BigDecimal::add);

        Optional<BigDecimal> largestLine = lines.stream()
            .map(OrderLine::amount)
            .reduce(BigDecimal::max);

        Map<String, BigDecimal> revenueByCategory = lines.stream()
            .collect(Collectors.groupingBy(
                OrderLine::category,
                TreeMap::new,
                Collectors.reducing(
                    BigDecimal.ZERO, OrderLine::amount, BigDecimal::add
                )
            ));

        Map<String, Long> lineCountByCategory = lines.stream()
            .collect(Collectors.groupingBy(
                OrderLine::category,
                TreeMap::new,
                Collectors.counting()
            ));

        Map<String, Integer> unitsByProduct = lines.stream()
            .collect(Collectors.toMap(
                OrderLine::product,
                OrderLine::quantity,
                Integer::sum,
                TreeMap::new
            ));

        List<String> distinctProducts = lines.stream()
            .map(OrderLine::product)
            .distinct()
            .collect(Collectors.toCollection(ArrayList::new));

        Map<Boolean, Long> linesOver200 = lines.stream()
            .collect(Collectors.partitioningBy(
                line -> line.amount().compareTo(new BigDecimal("200.00")) > 0,
                Collectors.counting()
            ));

        System.out.println("Tong so luong: " + totalUnits);
        System.out.println("Tong doanh thu: " + totalRevenue);
        System.out.println("Gia tri dong lon nhat: " + largestLine.orElse(BigDecimal.ZERO));
        System.out.println("Doanh thu theo nhom: " + revenueByCategory);
        System.out.println("So dong theo nhom: " + lineCountByCategory);
        System.out.println("So luong theo san pham: " + unitsByProduct);
        System.out.println("Danh sach san pham: " + distinctProducts);
        System.out.println("So dong > 200: " + linesOver200.get(true));
        System.out.println("So dong <= 200: " + linesOver200.get(false));
    }
}
```

Compile and run in the directory containing the file:

```bash
javac -encoding UTF-8 StreamAggregationDemo.java
java StreamAggregationDemo
```

Output:

```text
Tong so luong: 7
Tong doanh thu: 790.00
Gia tri dong lon nhat: 300.00
Doanh thu theo nhom: {Book=550.00, Course=240.00}
So dong theo nhom: {Book=3, Course=1}
So luong theo san pham: {Java=3, SQL=1, Stream=3}
Danh sach san pham: [Java, SQL, Stream]
So dong > 200: 2
So dong <= 200: 2
```

**Explanation of key points:**

1. `mapToInt(...).sum()` computes total quantity via a primitive stream, which is better suited than `reduce(0, Integer::sum)` for simple cases.
2. `map(OrderLine::amount).reduce(BigDecimal.ZERO, BigDecimal::add)` sums monetary amounts with exact decimal arithmetic from string prices, avoiding binary floating-point inaccuracies of `double` in financial calculations.
3. `reduce(BigDecimal::max)` returns `Optional<BigDecimal>`; the empty-list case is explicitly handled with `orElse`.
4. `groupingBy(..., TreeMap::new, reducing(...))` both groups by category and sums each category's revenue; `TreeMap` ensures sorted key order in the example output.
5. `toMap(..., Integer::sum, TreeMap::new)` handles duplicate products properly by summing quantities; `partitioningBy` creates both branches based on the threshold.

The program creates **a fresh stream from `lines` for each aggregation**. That is valid; conversely, holding onto a `Stream` variable and calling two consecutive terminal operations on it will throw `IllegalStateException`.

## 6. Correctness, Parallel Execution, and Common Pitfalls

### 6.1. Associativity, Identity, and External State

For `reduce`, the combining operation must be associative; `identity` must be an identity element; lambdas must not depend on or mutate external state. In the three-argument overload, `combiner` must also merge partial results compatibly with how `accumulator` processes elements. For instance, integer addition works; sequential subtraction cannot arbitrarily be turned into parallel reduction because grouping changes the answer.

**Conceptually wrong:** using `reduce` to add elements directly into the same `ArrayList` and returning that same list. This turns a reduction into shared-state mutation and can duplicate or lose data when run in parallel.

**Correct:**

```java
List<Integer> values = Stream.of(1, 2, 3)
    .collect(Collectors.toCollection(ArrayList::new));
```

If you must write a custom collector, the supplier must create a fresh container, the accumulator must update the provided container, and the combiner must accurately merge two containers; never use a static/global list variable to gather results.

### 6.2. `parallelStream()` Is Not Automatically Faster

- Map aggregation with `groupingBy` on parallel streams incurs the cost of merging `Map` instances; for small datasets, sequential execution is simpler and often faster.
- `groupingByConcurrent` helps in suitable scenarios using a concurrent map when element order does not need to be preserved; it is not a blanket replacement for `groupingBy`.
- Inputs, lambdas, and collectors must satisfy **non-interference** (do not modify the data source while the pipeline runs) and are normally **stateless**. Never have lambdas concurrently write to an external list or counter.
- If deterministic output order is required, choose an ordered source, a collector/data structure with matching ordering guarantees, and avoid depending on task execution order in parallel.

Switch to parallel processing only with compelling data and benchmark measurements; verify correctness both before and after.

### 6.3. Precision, Empty Data, Duplicate Keys, and `null`

- **Currency:** use `BigDecimal` constructed from strings or reliable decimal values, and specify business rounding rules if division occurs; never treat `double` as an exact monetary type.
- **Empty sets:** `reduce(accumulator)` returns `Optional.empty()`; `reduce(identity, accumulator)` returns `identity`; `count()` returns `0`. With grouping, the result can be an empty map. Design defaults based on business semantics.
- **Duplicate keys:** two-argument `Collectors.toMap` throws an error on duplicate keys; supply a merge function like `Integer::sum` or another policy defined by business rules.
- **Result collections:** do not assume `Collectors.toList()` is always mutable, has a special order outside its contract, or is always an `ArrayList`; use `toCollection` when a specific type is required.
- **`null` values:** decide on a policy to filter, replace, or reject `null` before aggregating; do not assume every collector or `reduce` accepts `null`.
- **Rounding / overflow:** `summingInt` can overflow `int`; `double` addition can differ due to operation order. For very large numbers, consider `long` and appropriate overflow checks.
- **Memory cost:** `collect(toList())` stores all output elements; if you only need a sum or count, use direct statistical operations to avoid building an intermediate list.

## 7. Decision Table and Self-Check

| Scenario | Clear choice |
| --- | --- |
| Sum an integer field across the entire stream | `mapToInt(f).sum()` (or `mapToLong` if appropriate) |
| Sum `BigDecimal` values | `map(f).reduce(BigDecimal.ZERO, BigDecimal::add)` |
| Get maximum value that may be absent | `max(comparator)` or `reduce(BinaryOperator)`, handle `Optional` |
| Produce a `List`, `Set`, or `Map` | `collect` with the corresponding collector |
| Count/sum per group | `groupingBy(key, counting/summingInt/reducing)` |
| Two groups by a boolean condition | `partitioningBy(predicate, downstream)` |
| Build a map with duplicate keys | `toMap(key, value, mergeFunction)` |

Self-check:

1. On an empty stream, how do `reduce(Integer::sum)` and `reduce(0, Integer::sum)` differ? **Answer:** the first returns `Optional.empty()`, while the second returns `0`.
2. A product list contains two items sharing code `"A"` with quantities `2` and `3`. How does `toMap(code, quantity)` behave? **Answer:** duplicate key error; adding merge function `Integer::sum` produces `A → 5`.
3. Why is `reduce(0, (a,b) -> a-b)` unsuitable for parallel aggregation? **Answer:** subtraction is not associative; splitting into groups and combining them can yield different results.

## 8. Official API Documentation

- [`Stream` — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Stream.html): specifications for `reduce`, `collect`, associativity, terminal operations, and `Stream.toList()`.
- [`Collectors` — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Collectors.html): `toMap`, `groupingBy`, `partitioningBy`, `reducing`, and statistical collectors.
- [`java.util.stream` — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/package-summary.html): rules for non-interference, reduction, concurrency, and ordering.