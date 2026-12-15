# Reduce, Collect, and Choosing Aggregation Operations

In Java 27, the **Stream API** lets you build declarative data-processing pipelines: filtering, transforming, grouping, and aggregating. When reducing multiple elements into a single result, two common toolsets are `reduce(...)` and `collect(...)`. Both are **terminal operations**, but their accumulation mechanisms and design purposes differ:

- **`reduce`** combines values into a single result using an associative operation, such as summing, multiplying, or totaling `BigDecimal` amounts.
- **`collect`** uses a structured accumulator—typically a mutable container during processing—to build lists, sets, maps, summary statistics, or grouped results.
- **Specialized terminal operations** such as `count()`, `sum()`, `min()`, `max()`, and `average()` directly express common aggregations.

The goal of this lesson is to select the right aggregation for the data, handle empty streams properly, avoid bugs with `parallelStream()`, and leverage Java 27's built-in `Collector`s instead of writing unnecessary loops or shared mutable state.

## 1. Where reduce and collect Fit in a Stream Pipeline

A pipeline typically has three parts:

```text
Data source -> Intermediate operations -> Terminal operation
List/array       filter/map/sorted          reduce/collect/sum/count
```

Example:

```java
import java.util.List;

var prices = List.of(10, 20, 30, 40);

int sum = prices.stream()
    .filter(price -> price >= 20)
    .mapToInt(Integer::intValue)
    .sum();

System.out.println(sum); // 90
```

`filter` creates a **lazy** intermediate step; data is only processed when `sum()` begins running. After a terminal operation, the same `Stream` object cannot be reused for further calculations:

```java
var stream = prices.stream();

long count = stream.count();
// stream.reduce(0, Integer::sum); // Cannot reuse a consumed stream

int total = prices.stream().mapToInt(Integer::intValue).sum();
```

To compute multiple separate results, create a new stream from the data source (or use `Collectors.teeing` when two aggregations can be combined in a single collection pass).

## 2. reduce: Combining Elements into a Single Value

`Stream<T>` provides three primary `reduce` overloads:

| Overload | Result | When Suitable |
|---|---|---|
| `reduce(BinaryOperator<T>)` | `Optional<T>` | Do not want to pick an arbitrary identity; need to handle empty streams |
| `reduce(T identity, BinaryOperator<T>)` | `T` | Elements and result share the same type, with a valid identity |
| `reduce(U identity, BiFunction<U,T,U>, BinaryOperator<U>)` | `U` | Accumulating into a result type different from the element type |

In the abbreviated signatures in the table, Java permits wildcards like `? super T`; consult the Javadoc when you need the full generic signatures.

### 2.1. reduce with Identity

```java
var numbers = List.of(2, 3, 5);

int total = numbers.stream()
    .reduce(0, Integer::sum);

int product = numbers.stream()
    .reduce(1, (a, b) -> a * b);

System.out.println(total);   // 10
System.out.println(product); // 30
```

`0` is the identity for addition, and `1` is the identity for multiplication:

```text
0 + x == x
1 * x == x
```

On an empty stream, this overload returns the identity:

```java
int total = java.util.stream.Stream.<Integer>empty()
    .reduce(0, Integer::sum);

System.out.println(total); // 0
```

Not every default value is meaningful in business terms. For instance, using `0` as the "highest score" can be wrong if data allows negative scores. When there is no natural identity, choose the overload returning `Optional`.

### 2.2. reduce Without Identity: Optional

```java
var scores = List.of(72, 95, 84);

var best = scores.stream().reduce(Integer::max);

best.ifPresent(score ->
    System.out.println("Highest score: " + score)
);
```

The result is `Optional<Integer>` because the stream may contain no elements:

```java
var none = java.util.stream.Stream.<Integer>empty()
    .reduce(Integer::max);

System.out.println(none.isEmpty()); // true
```

Handle the empty case explicitly with `orElse`, `orElseThrow`, `ifPresent`, or appropriate business logic; do not call `get()` unconditionally.

For extrema problems, `stream.max(comparator)` or `stream.min(comparator)` usually expresses intent better than a custom `reduce` with `Math.max`:

```java
var longest = List.of("A", "Java", "Streams").stream()
    .max(java.util.Comparator.comparingInt(String::length));

System.out.println(longest.orElse("")); // Streams
```

### 2.3. Three-Argument reduce: Result Type Differs from Source Type

Suppose the source holds `String` values, while the result is the total length as `long`:

```java
var words = List.of("Java", "Stream", "API");

long totalLength = words.stream().reduce(
    0L,
    (sum, word) -> sum + word.length(),
    Long::sum
);

System.out.println(totalLength); // 13
```

The three arguments are, in order:

1. **Identity**: `0L`, the initial value and neutral element when combining partial results.
2. **Accumulator**: `(sum, word) -> sum + word.length()`, folds one source element into an accumulated result.
3. **Combiner**: `Long::sum`, merges two partial results, especially critical in parallel execution.

For this specific problem, the specialized form is usually clearer and avoids boxing `Long` in general-purpose `reduce`:

```java
long totalLength = words.stream()
    .mapToLong(String::length)
    .sum();
```

Use the three-argument overload when you need a cross-type reduction structure and no specialized terminal operation is clearer.

## 3. Contract for reduce to Produce Correct Results

For reduction to be split into subproblems and recombined, the accumulation functions must obey key rules.

### 3.1. The Combining Operation Must Be Associative

For an operator `op`, associativity means:

```text
(a op b) op c == a op (b op c)
```

Integer addition (within Java's arithmetic model for the same numeric type) and string concatenation are associative examples. Subtraction is not associative:

```text
(10 - 4) - 2 = 4
10 - (4 - 2) = 8
```

Example to avoid:

```java
// Unsuitable for parallel reduce:
// Result depends on how elements are grouped.
var result = List.of(10, 4, 2).parallelStream()
    .reduce(0, (a, b) -> a - b);
```

Do not rely on an observed output of the snippet above; different grouping splits can change the value. If business logic requires sequential subtraction in exact order, express it via an explicitly ordered operation rather than assuming `parallel reduce` follows a fixed grouping.

### 3.2. Identity Must Be Truly Neutral

With the two-argument overload, `identity` must be a neutral value for the accumulator:

```java
int correct = List.of(1, 2, 3).stream()
    .reduce(0, Integer::sum); // 6
```

If you use `100` as the identity for addition, each parallel segment may start with `100`, which is not equivalent to ordinary addition. An invalid identity can produce execution-dependent results.

In the three-argument overload, the combiner must also be associative and compatible with the accumulator. Specifically, combining an accumulated value with a partial result starting from the identity must produce the same result as accumulating that element directly.

### 3.3. Accumulation Functions Must Be Stateless and Non-Interfering

Do not modify the stream source or mutate an external variable shared across multiple tasks:

```java
// DO NOT: shared mutable state risks data races.
int[] total = {0};

List.of(1, 2, 3, 4).parallelStream()
    .forEach(n -> total[0] += n);
```

The right way is to keep aggregation in the terminal operation:

```java
int total = List.of(1, 2, 3, 4).parallelStream()
    .mapToInt(Integer::intValue)
    .sum();
```

Lambdas passed to `reduce` should compute result values solely from their parameters without updating external state. This lowers risk when switching between sequential and parallel execution.

### 3.4. Floating-Point Numbers and Associativity

Distinguish mathematical associativity from IEEE 754 floating-point addition: due to rounding, `double` can yield different results when summation order or grouping changes.

```java
var numbers = List.of(1e16, 1.0, -1e16);

double sum = numbers.stream()
    .mapToDouble(Double::doubleValue)
    .sum();
```

Results can be affected by rounding error and floating-point summation strategies; do not use a `double` sum to represent currency requiring decimal precision. For monetary amounts, use `BigDecimal` and your domain's scale/rounding rules.

## 4. collect: Accumulating into a Result Structure

`collect` is a *mutable reduction* operation: it accumulates elements into a **container** (such as `ArrayList`, `HashMap`, `StringBuilder`) and then returns the result. There are two forms:

```java
<R> R collect(
    Supplier<R> supplier,
    BiConsumer<R, ? super T> accumulator,
    BiConsumer<R, R> combiner
);

<R, A> R collect(Collector<? super T, A, R> collector);
```

In these signature examples, `T` is the element type of `Stream<T>`; these are abbreviated signatures for explanation, not standalone method declarations to paste into a class.

### 4.1. Three-Argument collect

```java
import java.util.ArrayList;
import java.util.List;

List<String> names = List.of("Lan", "An", "Binh").stream()
    .collect(
        ArrayList::new,
        ArrayList::add,
        ArrayList::addAll
    );

System.out.println(names); // [Lan, An, Binh]
```

Meaning:

- `supplier` creates an empty container.
- `accumulator` adds each element into a container.
- `combiner` merges contents from two intermediate containers.

When running in parallel, the Stream may create multiple isolated containers and combine them afterward. Therefore, `ArrayList` can still serve as the container in a parallel `collect` if the functions obey the contract; this does **not** mean a single global `ArrayList` can be updated concurrently by multiple threads without synchronization.

In most applications, prefer predefined collectors:

```java
var names = List.of("Lan", "An", "Binh").stream()
    .collect(java.util.stream.Collectors.toCollection(ArrayList::new));
```

### 4.2. Why Not Use reduce to Build a List?

Here is an example of the **wrong approach**, especially dangerous with parallel streams:

```java
// Avoid: accumulator directly mutates reduce's identity/container.
var wrong = java.util.stream.Stream.of("A", "B", "C").reduce(
    new ArrayList<String>(),
    (list, value) -> {
        list.add(value);
        return list;
    },
    (left, right) -> {
        left.addAll(right);
        return left;
    }
);
```

In the `reduce` overload, the identity serves as the neutral value for each accumulation, not an independent container created by a `supplier`. Mutating `ArrayList` inside the accumulator violates identity, associativity, and statelessness assumptions, leaving results unguaranteed.

The right way:

```java
var correct = java.util.stream.Stream.of("A", "B", "C")
    .collect(java.util.stream.Collectors.toCollection(ArrayList::new));
```

Simple rule: **computing a new scalar/immutable value** suggests `reduce`; **building or updating a result structure** suggests `collect`.

## 5. Choosing List, Set, and Unmodifiable Results

Common ways to gather elements look similar but have different return contracts:

| Expression | Result | Mutability and Ordering |
|---|---|---|
| `stream.toList()` | `List<T>` | Unmodifiable; preserves encounter order if the stream is ordered |
| `stream.collect(Collectors.toList())` | `List<T>` | No guarantee on implementation type or mutability |
| `stream.collect(Collectors.toUnmodifiableList())` | `List<T>` | Unmodifiable; rejects `null` elements |
| `stream.collect(Collectors.toCollection(ArrayList::new))` | `ArrayList<T>` | Mutable; preserves element order for ordered sources |
| `stream.collect(Collectors.toSet())` | `Set<T>` | No guarantee on implementation type, order, or mutability |

Example:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Collectors;

var source = List.of("A", "B", "A");

var ordered = source.stream().toList();
var distinct = source.stream().collect(Collectors.toSet());
var mutable = source.stream()
    .collect(Collectors.toCollection(ArrayList::new));

System.out.println(ordered);       // [A, B, A]
System.out.println(distinct.size()); // 2
mutable.add("C");                  // Valid
// ordered.add("C");               // UnsupportedOperationException
```

If business logic needs an unmodifiable list, `Stream.toList()` usually expresses intent most clearly. If a specific implementation or mutability is required, choose `toCollection` with the appropriate supplier.

Do not infer that `Collectors.toList()` always returns a mutable `ArrayList`; the Javadoc makes no such promise. When using `Collectors.toSet()`, do not assume iteration matches input order.

## 6. toMap: Collecting by Key and Handling Duplicate Keys

`Collectors.toMap` fits when each element maps to a key–value pair:

```java
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

record Product(String code, String name) {}

var products = List.of(
    new Product("P-1", "Pen"),
    new Product("P-2", "Notebook")
);

Map<String, Product> byCode = products.stream()
    .collect(Collectors.toMap(Product::code, product -> product));

System.out.println(byCode.get("P-1").name()); // Pen
```

### 6.1. Duplicate Keys Are Not Resolved Automatically

The two-argument `toMap(keyMapper, valueMapper)` throws `IllegalStateException` if two elements produce the same key under the key's `equals` rule.

```java
var names = List.of("an", "AN");

// Same key after lowercasing, so the two-argument collector fails.
// names.stream().collect(Collectors.toMap(
//     name -> name.toLowerCase(java.util.Locale.ROOT),
//     name -> name
// ));
```

When duplicate keys are a valid scenario, supply a **merge function**:

```java
Map<String, String> merged = names.stream().collect(
    Collectors.toMap(
        name -> name.toLowerCase(java.util.Locale.ROOT),
        name -> name,
        (first, second) -> first
    )
);
```

`(first, second) -> first` retains the first value during merging. If you want merge results independent of combination order, prefer an associative merge operation that does not depend on "which element arrived first" unless encounter order is a guaranteed part of your pipeline.

The four-argument form provides a `mapFactory`:

```java
var countsByName = List.of("B", "A", "B").stream()
    .collect(Collectors.toMap(
        java.util.function.Function.identity(),
        ignored -> 1,
        Integer::sum,
        java.util.TreeMap::new
    ));

System.out.println(countsByName); // {A=1, B=2}
```

Use `TreeMap::new` when you want keys ordered by natural comparison; use `LinkedHashMap::new` when you want a map reflecting the encounter order of the source and operations. Default `toMap` makes no guarantee on the `Map` implementation returned, even though JDK implementations typically use `HashMap`.

Note: avoid designing mappers that produce `null` keys or values if the corresponding collector does not support them; normalize and validate input data explicitly.

## 7. groupingBy: Grouping and Aggregating Per Group

`groupingBy(classifier)` creates a map from grouping key to list of elements:

```java
import java.util.List;
import java.util.stream.Collectors;

record Event(String category, int quantity) {}

var events = List.of(
    new Event("BOOK", 2),
    new Event("PEN", 3),
    new Event("BOOK", 1)
);

var byCategory = events.stream()
    .collect(Collectors.groupingBy(Event::category));

System.out.println(byCategory.get("BOOK").size()); // 2
```

However, if you only want statistics rather than retaining every element, use a **downstream collector**:

```java
var countByCategory = events.stream().collect(
    Collectors.groupingBy(
        Event::category,
        Collectors.counting()
    )
);

var quantityByCategory = events.stream().collect(
    Collectors.groupingBy(
        Event::category,
        Collectors.summingInt(Event::quantity)
    )
);

System.out.println(countByCategory.get("BOOK"));    // 2 (Long)
System.out.println(quantityByCategory.get("BOOK")); // 3 (Integer)
```

`groupingBy` with a downstream collector performs various aggregations without creating an intermediate `Map<K,List<V>>` and iterating again.

### 7.1. Combining mapping with groupingBy

```java
var quantitiesAsStrings = events.stream().collect(
    Collectors.groupingBy(
        Event::category,
        Collectors.mapping(
            event -> Integer.toString(event.quantity()),
            Collectors.joining(", ")
        )
    )
);

System.out.println(quantitiesAsStrings.get("BOOK")); // 2, 1
```

`mapping` transforms elements **inside each group** before passing data to the downstream collector. It is convenient when you want to group by one attribute of the original element while collecting another attribute.

### 7.2. Reusing reduce as a Downstream Collector

`Collectors.reducing` lets you place a value reduction inside `groupingBy`:

```java
import java.math.BigDecimal;

record Item(String category, BigDecimal amount) {}

var items = List.of(
    new Item("BOOK", new BigDecimal("12.50")),
    new Item("PEN", new BigDecimal("4.00")),
    new Item("BOOK", new BigDecimal("7.50"))
);

var amountByCategory = items.stream().collect(
    Collectors.groupingBy(
        Item::category,
        Collectors.reducing(
            BigDecimal.ZERO,
            Item::amount,
            BigDecimal::add
        )
    )
);

System.out.println(amountByCategory.get("BOOK")); // 20.00
```

The `reducing(identity, mapper, op)` overload receives an `Item`, converts it to `BigDecimal`, and combines via addition. This is an important example of combining **reduction** and **collectors**: `Collectors.reducing` was specifically designed to be useful as a downstream collector of `groupingBy` or `partitioningBy`.

Default `groupingBy` does not guarantee map type, mutability, thread safety, or key iteration order. If you want deterministic key order in the output, use the overload with a `mapFactory` such as `TreeMap::new`.

## 8. partitioningBy, filtering, and Empty-Group Differences

When splitting data solely by a true/false condition, use `Collectors.partitioningBy`:

```java
var numbers = List.of(1, 2, 3, 4, 5);

var partitions = numbers.stream().collect(
    Collectors.partitioningBy(n -> n % 2 == 0)
);

System.out.println(partitions.get(true));  // [2, 4]
System.out.println(partitions.get(false)); // [1, 3, 5]
```

The result is `Map<Boolean,List<T>>`, containing both `true` and `false` keys even when one side is empty. With a `counting()` downstream, you can count matching and non-matching elements:

```java
var counts = numbers.stream().collect(
    Collectors.partitioningBy(n -> n % 2 == 0, Collectors.counting())
);
// true -> 2L; false -> 3L
```

### Filtering Before Grouping vs. Downstream filtering

```java
record User(String team, boolean active) {}

var users = List.of(
    new User("backend", false),
    new User("frontend", true)
);

var filteredFirst = users.stream()
    .filter(User::active)
    .collect(Collectors.groupingBy(User::team, Collectors.counting()));

var retainedGroups = users.stream()
    .collect(Collectors.groupingBy(
        User::team,
        Collectors.filtering(User::active, Collectors.counting())
    ));
```

- `filteredFirst` **does not contain** the key `backend`, because elements of that group were removed before grouping.
- `retainedGroups` contains the key `backend` with value `0L`, because groups are established first and then elements passed to the downstream collector are filtered.

Choose based on your business question: do you care only about groups with valid data, or do you need to report groups with a statistical count of 0 as well?

## 9. Specialized Aggregations

Not every computation needs `reduce` or a custom `Collector`. Built-in APIs are typically shorter, clearer, and specifically optimized.

| Goal | Usually Suitable API | Return Type |
|---|---|---|
| Count elements in a stream | `stream.count()` | `long` |
| Sum primitive int | `mapToInt(...).sum()` | `int` |
| Sum primitive long | `mapToLong(...).sum()` | `long` |
| Sum primitive double | `mapToDouble(...).sum()` | `double` |
| Average primitive numbers | `mapToInt(...).average()` | `OptionalDouble` |
| Min/max element | `stream.min/max(comparator)` | `Optional<T>` |
| Summary statistics for int | `Collectors.summarizingInt(mapper)` | `IntSummaryStatistics` |
| Summary statistics for long | `Collectors.summarizingLong(mapper)` | `LongSummaryStatistics` |
| Join strings | `Collectors.joining(delimiter)` | `String` |
| Count within each group | `groupingBy(..., counting())` | `Map<K,Long>` |

Example gathering count, min, max, sum, and average into a single object:

```java
var statistics = List.of(5, 10, 15, 20).stream()
    .collect(java.util.stream.Collectors.summarizingInt(
        Integer::intValue
    ));

System.out.println(statistics.getCount());   // 4
System.out.println(statistics.getSum());     // 50
System.out.println(statistics.getMin());     // 5
System.out.println(statistics.getMax());     // 20
System.out.println(statistics.getAverage()); // 12.5
```

On an empty stream, `average()` on a primitive stream returns `OptionalDouble.empty()`, while `count()` returns 0. `min()`/`max()` without elements return an empty Optional. Choose behavior matching your business contract—do not replace an empty `Optional` with `0` if `0` carries a different meaning.

Watch out for overflow when summing many integers: `IntStream.sum()` returns `int`; if the sum might exceed `int` bounds, consider `mapToLong(...).sum()`, `Math.addExact`, or `BigInteger` as required. For currency, `BigDecimal` is generally more appropriate than `double` due to decimal precision.

## 10. teeing: Computing Two Results in a Single collect

`Collectors.teeing(downstream1, downstream2, merger)` feeds **two collectors** over the same input stream and then merges the two results into a single final result. This API has been stable since Java 12 and remains supported in Java 27.

```java
import java.math.BigDecimal;
import java.util.List;
import java.util.stream.Collectors;

record Payment(BigDecimal amount) {}
record PaymentSummary(long count, BigDecimal total) {}

var payments = List.of(
    new Payment(new BigDecimal("10.50")),
    new Payment(new BigDecimal("19.50"))
);

var summary = payments.stream().collect(
    Collectors.teeing(
        Collectors.counting(),
        Collectors.reducing(
            BigDecimal.ZERO,
            Payment::amount,
            BigDecimal::add
        ),
        PaymentSummary::new
    )
);

System.out.println(summary.count()); // 2
System.out.println(summary.total()); // 30.00
```

The first collector counts elements; the second sums amounts; `PaymentSummary::new` combines both results into one record.

`teeing` is convenient when you need **two** summary metrics in one pipeline. It does not magically make accumulations zero-cost or always faster than two passes over a small collection. For reports with many metrics, consider `summarizingInt`, specialized summary collectors, or an accumulator object designed for the contract.

## 11. Complete Example: Revenue Report by Category

Create `SalesReductionDemo.java` and compile with JDK 27. This program illustrates three distinct aggregations: `reduce` for total revenue, `groupingBy` with downstream `reducing` for revenue by category, and `teeing` to build an overview summary.

```java
import java.math.BigDecimal;
import java.util.List;
import java.util.Objects;
import java.util.TreeMap;
import java.util.stream.Collectors;

public class SalesReductionDemo {

    record Sale(String orderId, String category, long units,
                BigDecimal unitPrice) {
        Sale {
            Objects.requireNonNull(orderId, "orderId");
            Objects.requireNonNull(category, "category");
            Objects.requireNonNull(unitPrice, "unitPrice");
            if (orderId.isBlank() || category.isBlank()
                    || units <= 0 || unitPrice.signum() < 0) {
                throw new IllegalArgumentException("Invalid sales data");
            }
        }

        BigDecimal revenue() {
            return unitPrice.multiply(BigDecimal.valueOf(units));
        }
    }

    record Overview(long count, BigDecimal totalRevenue) {}

    public static void main(String[] args) {
        var sales = List.of(
            new Sale("O-101", "BOOK", 2, new BigDecimal("12.50")),
            new Sale("O-102", "PEN", 3, new BigDecimal("3.20")),
            new Sale("O-103", "BOOK", 1, new BigDecimal("8.00")),
            new Sale("O-104", "PEN", 2, new BigDecimal("1.50"))
        );

        // (1) Reduce produces a single total value.
        BigDecimal totalRevenue = sales.stream()
            .map(Sale::revenue)
            .reduce(BigDecimal.ZERO, BigDecimal::add);

        // (2) GroupingBy with downstream reducing produces totals per group.
        var revenueByCategory = sales.stream().collect(
            Collectors.groupingBy(
                Sale::category,
                TreeMap::new,
                Collectors.reducing(
                    BigDecimal.ZERO,
                    Sale::revenue,
                    BigDecimal::add
                )
            )
        );

        // (3) Each group sums units using summingLong.
        var unitsByCategory = sales.stream().collect(
            Collectors.groupingBy(
                Sale::category,
                TreeMap::new,
                Collectors.summingLong(Sale::units)
            )
        );

        // (4) Two output metrics in a single collect pass.
        var overview = sales.stream().collect(
            Collectors.teeing(
                Collectors.counting(),
                Collectors.reducing(
                    BigDecimal.ZERO,
                    Sale::revenue,
                    BigDecimal::add
                ),
                Overview::new
            )
        );

        // (5) Join order IDs in an explicit order.
        String orderIds = sales.stream()
            .map(Sale::orderId)
            .distinct()
            .sorted()
            .collect(Collectors.joining(", "));

        System.out.println("Total revenue: " + totalRevenue);
        System.out.println("Revenue by category: " + revenueByCategory);
        System.out.println("Units by category: " + unitsByCategory);
        System.out.println("Record count: " + overview.count());
        System.out.println("Total in overview: " + overview.totalRevenue());
        System.out.println("Order IDs: " + orderIds);
    }
}
```

Run:

```shell
javac SalesReductionDemo.java
java SalesReductionDemo
```

Output:

```text
Total revenue: 45.60
Revenue by category: {BOOK=33.00, PEN=12.60}
Units by category: {BOOK=3, PEN=5}
Record count: 4
Total in overview: 45.60
Order IDs: O-101, O-102, O-103, O-104
```

In this example, `TreeMap::new` provides natural key ordering for the category results, making map display deterministic by key. In real reporting, do not rely on `Map.toString()` as a data-exchange format; map results to DTO/JSON or an output format with an explicit contract.

`BigDecimal` is used to calculate revenue, while `summingLong` only sums integer unit counts. For currency, applications still need currency-unit, scale, and rounding policies consistent with domain requirements.

## 12. Parallel Collection: When Is It Appropriate?

A contract-compliant `reduce` with proper identity, accumulator, and combiner can execute in parallel. However, **being parallelizable does not mean parallel streams should be used for every dataset**.

```java
var numbers = java.util.stream.LongStream.rangeClosed(1, 1_000_000);

long total = numbers.parallel().sum();
```

Here, `LongStream.sum()` is a specialized aggregation. When using `collect`, the library may allocate multiple intermediate containers, accumulate independently, and merge results. A non-thread-safe collector like `Collectors.toList()` can still work properly with a parallel stream because intermediate containers are managed under the Stream contract—that does not mean individual containers are shared for concurrent updates across tasks.

### groupingByConcurrent Can Help When Order Is Not Needed

```java
var values = List.of("java", "kotlin", "java", "scala");

var counts = values.parallelStream().collect(
    Collectors.groupingByConcurrent(
        java.util.function.Function.identity(),
        Collectors.counting()
    )
);
```

`groupingByConcurrent` enables a concurrent grouping strategy and is a collector that does not guarantee encounter order of elements within each group. It can be helpful when order is unnecessary, data is large, and grouping cost is sufficiently high; do not assume it is faster than `groupingBy` in all scenarios.

Before using parallel execution, check:

- The combining operation is associative and the identity is valid.
- Lambdas are stateless and non-interfering.
- No shared `ArrayList`, `HashMap`, or unsynchronized mutable counter is mutated as a side effect.
- Is encounter order required? `groupingByConcurrent` and `UNORDERED` collectors may be unsuitable.
- Are the data source and collector appropriate for task-splitting and merging overhead?
- Does the calculation depend on order-sensitive floating-point precision, or involve side effects or I/O?

For small workloads or mostly I/O-bound operations, sequential streams are usually simpler. Optimize based only on real measurements in your application environment.

## 13. Common Mistakes

| Mistake | Problem | Fix |
|---|---|---|
| Using `reduce` to mutate an `ArrayList` identity | Violates reduction contract, especially in parallel | Use `collect(toCollection(...))` |
| Choosing a non-neutral identity | Wrong result or dependent on grouping splits | Verify the identity of the operation |
| Using subtraction in parallel reduce | Not associative | Use an ordered approach or change the computation model |
| Using `double` for money | Floating-point precision errors | Use `BigDecimal` with rounding policies |
| Using `toMap` when keys may duplicate without a merge function | `IllegalStateException` | Supply a merge function or use `groupingBy` |
| Using `groupingBy` to collect lists when only counts are needed | Stores unnecessary intermediate containers | Use downstream `counting()` |
| Assuming `Collectors.toList()` is always mutable | No API guarantee | Use `toCollection(ArrayList::new)` |
| Thinking `Stream.toList()` is mutable | `UnsupportedOperationException` | Create a mutable collection when needed |
| Using `Collectors.toSet()` and relying on element order | Set has no encounter-order guarantee | Choose `toCollection(LinkedHashSet::new)` if needed |
| Using `forEach` to accumulate into a shared variable | Data race and order dependence | Use `count`, `sum`, `reduce`, or `collect` |
| Reusing one Stream for multiple terminal operations | Stream is already consumed | Obtain a new stream from the source |
| Grouping by a nullable attribute without validation | Risk of errors or meaningless groups | Normalize and validate data before collecting |

Another issue is **redundant computation**: calling `groupingBy` and then mapping/reducing each list separately can waste containers and traversal passes compared to `groupingBy(classifier, downstream)`. Prefer declaring the desired result directly.

## 14. Checklist for Choosing an Aggregation

When facing a data-processing requirement, decide using the following questions:

1. **Need only a count, sum, min, max, or average?** Prefer a specialized terminal operation; use primitive streams when suitable.
2. **Need a single value via an associative operation with an identity?** Use `reduce(identity, operator)`.
3. **Need a single value, but the stream can be empty with no valid identity?** Use `reduce(operator)`, `min()`, or `max()` returning `Optional`.
4. **Need to change element type into result type while aggregating?** Consider `mapToInt/mapToLong + sum`, and use three-argument `reduce` only when truly needed.
5. **Need a List, Set, Map, or mutable container?** Choose `collect` and an appropriate collector.
6. **Need one value per group?** Use `groupingBy(classifier, downstream)` instead of building an intermediate map of lists.
7. **Need exactly two groups (true/false)?** Use `partitioningBy`.
8. **Need two different results from the same source?** Consider `teeing` if they can be combined in a single collect pass.
9. **Need parallel processing?** Check associativity, statelessness, ordering, data source, and benchmark performance.
10. **Are there ordering or mutability constraints on the result?** Choose a collector/factory whose contract satisfies the requirement rather than relying on implicit implementation details.

Most importantly: **do not choose `reduce` or `collect` just because the syntax looks shorter**. Choose based on **the nature of the result**, **the mathematical contract**, and **data edge cases**.

## 15. Practice Exercises

### Exercise 1 — Total Quantity

Given a `List<Integer>` containing `[2, 5, 3, 4]`, compute the sum using `reduce`, then rewrite it using a primitive stream. Explain which approach is easier to read when only summing integers.

### Exercise 2 — Finding the Maximum Value

Given a possibly empty list of scores, find the highest score using `reduce(BinaryOperator)` returning `Optional<Integer>`. Do not use a sentinel number like `-1` to assume the highest score of empty data.

### Exercise 3 — Counting by Group

Given a list of statuses `["NEW", "PAID", "NEW", "FAILED", "PAID", "NEW"]`, use `groupingBy` and `counting` to produce a `Map<String,Long>`.

### Exercise 4 — Joining Strings

Given a list of codes `["B-02", "A-01", "C-03"]`, produce `"A-01, B-02, C-03"` using `sorted()` and `Collectors.joining(", ")`. Why is `reduce("", String::concat)` less clear for this requirement?

### Exercise 5 — Duplicate Keys

Given `List<String>` containing `["a", "A", "b"]`, build a map from uppercase string to occurrence count using `toMap` with a merge function and `TreeMap::new`. Predict the output.

### Exercise 6 — Group with Count 0

Given a list of staff grouped by team where one team has only inactive staff, compare the results of `filter` before `groupingBy` versus downstream `Collectors.filtering`. Determine how to produce a report that still includes the team with an active count of 0.

### Suggested Solutions

```java
import java.util.List;
import java.util.Locale;
import java.util.TreeMap;
import java.util.stream.Collectors;

var numbers = List.of(2, 5, 3, 4);

int viaReduce = numbers.stream().reduce(0, Integer::sum);
int viaPrimitive = numbers.stream().mapToInt(Integer::intValue).sum();
// viaReduce == viaPrimitive == 14

var maximum = numbers.stream().reduce(Integer::max);
// Optional<Integer> containing 5

var states = List.of("NEW", "PAID", "NEW", "FAILED", "PAID", "NEW");
var stateCounts = states.stream().collect(
    Collectors.groupingBy(
        java.util.function.Function.identity(),
        Collectors.counting()
    )
);
// NEW=3, PAID=2, FAILED=1 (map order not guaranteed)

var ids = List.of("B-02", "A-01", "C-03");
var joined = ids.stream().sorted().collect(Collectors.joining(", "));
// "A-01, B-02, C-03"

var labels = List.of("a", "A", "b");
var countsByUppercase = labels.stream().collect(
    Collectors.toMap(
        value -> value.toUpperCase(Locale.ROOT),
        ignored -> 1,
        Integer::sum,
        TreeMap::new
    )
);
// {A=2, B=1}
```

**Hint for Exercise 6:** Place `Collectors.filtering(Employee::active, Collectors.counting())` as the downstream collector of `groupingBy(Employee::team, ...)` if you want a team with all inactive employees to still appear with value 0.

## 16. Summary

`reduce` and `collect` both produce the final result of a Stream, yet carry distinct responsibilities:

- `reduce` is the natural choice for folding **values** with an associative operator and an appropriate identity.
- `collect` fits **structural** accumulation, including collections, maps, grouped results, and complex statistics.
- `groupingBy(..., downstream)`, `partitioningBy`, `toMap`, and `teeing` model many aggregation requirements without external mutable state.
- `sum`, `count`, `average`, `min`, `max`, and primitive streams are often the clearest tools for basic statistics.
- When running in parallel, associativity, identity, non-interference, and ordering characteristics govern correctness; measure performance rather than assuming parallel is always fast.

## References

- [Java SE 27 API — Stream](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Stream.html): `reduce`, `collect`, `toList`, `count` overloads and stream pipeline requirements.
- [Java SE 27 API — Collectors](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Collectors.html): `toMap`, `groupingBy`, `reducing`, `counting`, `teeing`, `mapping`, `filtering`, `partitioningBy`.
- [Java SE 27 API — java.util.stream package](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/package-summary.html): reduction, mutable reduction, associativity, parallel processing, and non-interference.
- [Java SE 27 API — Collector](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Collector.html): `CONCURRENT`, `UNORDERED`, `IDENTITY_FINISH` characteristics and accumulation contracts.
- [Java SE 27 API — IntStream](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/IntStream.html): `sum`, `average`, `summaryStatistics`, and primitive reductions.
- [Java SE 27 API — BigDecimal](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/math/BigDecimal.html): addition, multiplication, and exact decimal representation for business requirements.
