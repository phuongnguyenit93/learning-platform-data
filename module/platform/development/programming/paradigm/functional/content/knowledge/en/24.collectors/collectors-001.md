# Collector Describes How to Accumulate and Finalize Results

When using the **Java Stream API**, `map` and `filter` help express transformations on each element. But once we have a sequence of values, we often need to **turn the entire sequence into a single result**: a list, a set, a map grouped by category, a statistics summary, a formatted report string, or a domain object.

`Collector` is an abstraction that describes **how to create an accumulator, fold each element into the accumulator, combine partial results, and finalize the final result**. As a result, a pipeline can describe *what to collect into* without writing loops, global variables, or parallel result-merging logic by hand.

~~~java
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

record Sale(String category, long amountCents) {}

List<Sale> sales = List.of(
    new Sale("book", 10_000L),
    new Sale("tool", 25_000L),
    new Sale("book", 15_000L)
);

Map<String, Long> totals = sales.stream()
    .collect(Collectors.groupingBy(
        Sale::category,
        Collectors.summingLong(Sale::amountCents)
    ));

System.out.println(totals); // {book=25000, tool=25000}, key order is not guaranteed.
~~~

The snippet specifies two intentions: **group by `category`** and **sum `amountCents` within each group**. We do not have to manage a `Map` manually, initialize empty groups, update each group, or decide how to merge two intermediate result maps.

This lesson belongs to the **Collector** chapter of the **FUNCTIONAL_PROGRAMMING** module. It connects to **pure functions, immutable data, higher-order functions, and composition**, while explaining an important trade-off: **a Collector can use mutable state inside a controlled boundary to perform an aggregation with a clear external interface**.

The examples target **Java 17**. `Collectors.mapping` and many core collectors have existed since Java 8; `filtering` and `flatMapping` appeared in Java 9; `teeing` appeared in Java 12. Code blocks illustrate individual ideas; when integrating them into a project, place `import` statements and declarations in valid Java scope.

## 1. Learning Objectives and Mental Model

After this lesson, you should be able to:

- Distinguish **`Stream<T>`**, the **terminal operation `collect`**, and **`Collector<T, A, R>`**.
- Interpret the four roles `supplier`, `accumulator`, `combiner`, and `finisher`.
- Understand why a Collector can **accumulate using mutable state** while still supporting a functional design style.
- Use `toList`, `toCollection`, `toSet`, `toMap`, `groupingBy`, `partitioningBy`, and downstream collectors for the right purpose.
- Build a **custom Collector** whose internal accumulation type differs from the returned result type.
- Explain associativity, identity element, and the three characteristics `IDENTITY_FINISH`, `UNORDERED`, `CONCURRENT`.
- Recognize pitfalls involving duplicate keys, null, ordering, mutation, parallelism, and numeric precision.
- Write tests for results, associativity laws, and state-mutation boundaries.

We can read a call according to the structure:

~~~text
                         Stream<Sale>
                              │
                              ▼
                collect(Collector<Sale, A, R>)
                              │
             ┌────────────────┼────────────────┐
             ▼                ▼                ▼
         supplier         accumulator       combiner
       create new A     put Sale into A   merge A with A
             └────────────────┼────────────────┘
                              ▼
                          finisher
                            A → R
                              │
                              ▼
                    Final result of type R
~~~

The symbols `A` and `R` are worth noting: **the type used during accumulation can differ from the type the application receives**.

## 2. Stream.collect and Collector Are Not the Same Concept

`Stream<T>` represents a pipeline of elements of type `T` consumed by a terminal operation. `collect(...)` requests that the pipeline be traversed and accumulated. `Collector` provides **the strategy for performing the accumulation**.

~~~java
import java.util.List;
import java.util.stream.Collectors;

class FirstCollection {
    static List<String> uppercase(List<String> names) {
        return names.stream()                     // Stream<String>
            .filter(name -> !name.isBlank())      // Stream<String>
            .map(String::toUpperCase)             // Stream<String>
            .collect(Collectors.toList());       // List<String>
    }
}
~~~

The three steps `stream`/`filter`/`map` still express **data flowing through the pipeline**. `collect` is the **consumption point** and returns a result, in this example `List<String>`.

A view corresponding to functional languages:

\[
\operatorname{collect} :
\operatorname{Stream<T>} \times
\operatorname{Collector<T,A,R>}
\rightarrow R
\]

Unlike `map`, `collect` **does not return another Stream**. After executing a terminal operation, the old Stream object must not be reused.

~~~java
var source = List.of(1, 2, 3).stream();
List<Integer> result = source.collect(Collectors.toList());

// Do not reuse source:
// source.count(); // May throw IllegalStateException.
~~~

When you need to reprocess, create a new Stream from a re-traversable source. For single-use event sources, you must design how results are consumed and stored explicitly.

## 3. The Meaning of Collector<T, A, R>

The standard interface in `java.util.stream` is:

~~~java
public interface Collector<T, A, R> {
    java.util.function.Supplier<A> supplier();

    java.util.function.BiConsumer<A, T> accumulator();

    java.util.function.BinaryOperator<A> combiner();

    java.util.function.Function<A, R> finisher();

    java.util.Set<Characteristics> characteristics();
}
~~~

This is a **simplified semantic shape**, not a verbatim copy of the entire library source code. The type parameters have these roles:

| Parameter | Question answered | Example |
| --- | --- | --- |
| `T` | What element type does the Stream provide? | `Sale` |
| `A` | During traversal, what type holds the partial result? | `ArrayList<Sale>`, `Map<...>`, or a builder |
| `R` | Upon completion, what type is returned to the caller? | `List<Sale>`, `Map<...>`, or `InvoiceSummary` |

For example, a Collector building a list can use a **mutable `ArrayList<T>`** while accumulating, whereas a reporting Collector can use a mutable counter object `A` and return an **immutable record `R`**.

**Do not assume `A = R` by default.** Treating these two types as identical makes us overlook the role of `finisher` and creates difficulty when building collectors that require normalization, averaging, or producing an unmodifiable snapshot.

## 4. Supplier: Creating a Fresh Accumulator

`supplier()` returns a `Supplier<A>`, which is called to provide **a fresh accumulator**:

~~~java
import java.util.ArrayList;
import java.util.function.Supplier;

Supplier<ArrayList<String>> fresh = ArrayList::new;

ArrayList<String> first = fresh.get();
ArrayList<String> second = fresh.get();

first.add("A");

System.out.println(first);  // [A]
System.out.println(second); // []
~~~

Each call in the example produces a different list. This is an important part of the Collector contract: **do not unintentionally return a shared accumulator**.

Pattern to avoid:

~~~java
import java.util.ArrayList;
import java.util.function.Supplier;

ArrayList<String> shared = new ArrayList<>();

// Wrong idea for a standard collector:
Supplier<ArrayList<String>> unsafe = () -> shared;
~~~

If multiple execution branches call `supplier` and all receive `shared`, partial data can mix together and cause race conditions. A standard Collector must behave properly when an implementation splits the pipeline into multiple parts.

**Supplier is only responsible for creating accumulation state**, not querying a database, sending notifications, or mutating out-of-scope domain data. Cases where a Collector needs external resources require a dedicated resource-lifecycle design, which cannot be inferred from a standard `supplier`.

## 5. Accumulator: Folding an Element into the State Under Construction

`accumulator()` returns a `BiConsumer<A, T>`: it takes **the current accumulator** and **one element**. It may update `A` internally:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.function.BiConsumer;

BiConsumer<List<String>, String> append = List::add;

List<String> buffer = new ArrayList<>();
append.accept(buffer, "Java");
append.accept(buffer, "Collector");

System.out.println(buffer); // [Java, Collector]
~~~

This is an example of **controlled mutation**: we update a local list instead of allocating a new list after every element.

### Why Does Internal Mutation Not Contradict Functional Programming?

We distinguish:

1. **External interface:** from a sequence of elements, `collect` returns a meaningful result.
2. **Implementation detail:** a Collector may use a mutable buffer while constructing the result.
3. **Safety boundary:** do not expose the accumulator prematurely, do not share state unintentionally, and do not mutate the source during traversal.

Functional Programming does not require that **every assignment** be forbidden. What matters is that **the location and observable effects** of mutation must be clear. Pipeline callbacks such as `map` and `filter` should be **stateless, non-interfering**; a collector is designed to take responsibility for controlled accumulation.

## 6. Combiner: Merging Results from Two Data Partitions

`combiner()` returns a `BinaryOperator<A>`, which can merge **two partial accumulators** into one:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.function.BinaryOperator;

BinaryOperator<List<String>> merge = (left, right) -> {
    left.addAll(right);
    return left;
};

List<String> a = new ArrayList<>(List.of("A", "B"));
List<String> b = new ArrayList<>(List.of("C"));

List<String> combined = merge.apply(a, b);

System.out.println(combined); // [A, B, C]
~~~

Here the combiner **mutates the left accumulator and returns it**. That is allowed by the Collector strategy. However, the program should not continue treating accumulators already handed over to merging as independent results that can be freely modified or read after combination.

### Combiner Is Not Only for Parallel Streams

Parallel streams are the most obvious reason a combiner is needed, but **the Collector contract always requires a valid merge function**, even when a particular sequential execution path does not need to call it.

Do not write a combiner that merely returns `left` and discards `right` thinking "my product only runs sequentially". Later switching to `parallelStream()` or a library using the collector differently can silently drop data.

## 7. Finisher: From Accumulation State to Final Result

`finisher()` has type `Function<A, R>`. It expresses the **completion step**, which does not necessarily mean just "return the buffer as-is":

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Function;

Function<ArrayList<String>, List<String>> finish =
    buffer -> List.copyOf(buffer);

ArrayList<String> working = new ArrayList<>();
working.add("An");
working.add("Bình");

List<String> result = finish.apply(working);

System.out.println(result); // [An, Bình]

// result.add("Khác"); // Throws UnsupportedOperationException.
~~~

In this example, `A` is `ArrayList<String>` used for building the data. `R` is `List<String>` exposing to the caller **a result that does not permit modification through the List API**.

In other collectors, the finisher can:

- Compute an average from `sum` and `count`.
- Convert an accumulated map into a report record.
- Sort or flatten an intermediate result according to a stated policy.
- Create an immutable snapshot from a builder.
- Compute derived fields only after all elements have been accumulated.

**Not every Collector needs a transforming finisher.** When `A` is also `R`, the result can be returned directly; when the contract permits, the collector has the `IDENTITY_FINISH` characteristic.

Finisher is also not the right place to silently send emails or write to a database: logic with mandatory side effects must be coordinated at the system boundary, independent of how the Stream partitions and executes the pipeline.

## 8. Four Roles Combining into One Operation

Imagine a sequence `[2, 3, 5, 7]`. We want to compute `count` and `sum`:

~~~text
                   [2, 3, 5, 7]
                     /       \
                    /         \
                  [2,3]       [5,7]
                    │           │
                supplier     supplier
                    │           │
                accumulator accumulator
                    │           │
                (2, 5)       (2, 12)
                    └──── combiner ────┘
                              │
                           (4, 17)
                              │
                           finisher
                              │
                  CountAndSum(count=4, sum=17)
~~~

In sequential execution, the runtime may need only a single accumulator. When partitioning data, it may use multiple accumulators and then combine them. **The business result must be equivalent within the Collector's laws**, not accidentally dependent on how data was split.

We do not yet need to know whether the Collector is implemented using an array, map, or record to understand **the final contract**: a sequence is aggregated into a single value.

## 9. Fundamental Laws: Identity, Associativity, and Equivalence

A valid Collector must satisfy **constraints on observable results**, especially **identity** and **associativity**.

### 9.1. Identity — Merging with an Empty Accumulator

Suppose `a` has accumulated some elements, and `e = supplier.get()` is a fresh accumulator with no elements. Combining `a` with `e` must yield **a result equivalent in content** to `a`:

\[
\operatorname{combine}(a,e) \simeq a
\]

The symbol `≃` means equivalent under **the Collector's result contract**, not necessarily the same Java object identity.

For example: `["A","B"] + []` still represents the list `["A","B"]`.

### 9.2. Associativity — How the Sequence Is Split Does Not Corrupt the Result

For data partitions `X`, `Y`, and `Z`, the two groupings:

\[
(X \oplus Y)\oplus Z
\qquad\text{and}\qquad
X\oplus(Y\oplus Z)
\]

must produce equivalent results. This is why **list concatenation** and **addition over an appropriate numeric domain** are generally good foundations for a collector.

~~~java
import java.util.List;
import java.util.stream.Stream;

List<String> words = List.of("A", "B", "C", "D");

List<String> collected = words.stream()
    .collect(java.util.stream.Collectors.toList());

System.out.println(collected); // [A, B, C, D]
~~~

Do not write a Collector whose result is "take whichever element arrived last according to thread scheduling", and expect all partitionings to be consistent, if the contract does not allow that ordering.

### 9.3. Finisher Results Must Be Included

The laws apply to the **final result**. Two accumulators with different identities or different internal layouts can be considered equivalent if the finisher produces the same result according to the contract.

For example, a collector reporting only sum and count **is not required to preserve element order**, whereas a collector producing a `List` on an ordered stream must preserve encounter order if that is part of its contract.

**Numeric note:** `double` addition is not strictly associative due to rounding error. With `long`, a sum can overflow. With `Math.addExact`, overflow throws an error and where the error occurs can depend on grouping. Do not claim a merge operation is "mathematically exact" when the product's data domain has different arithmetic requirements.

## 10. toList, toSet, and toCollection: Choosing the Result Container

The simplest collectors in `java.util.stream.Collectors`:

~~~java
import java.util.ArrayList;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Set;
import java.util.stream.Collectors;

List<String> source = List.of("B", "A", "B", "C");

List<String> list = source.stream()
    .collect(Collectors.toList());

Set<String> unique = source.stream()
    .collect(Collectors.toSet());

ArrayList<String> mutableList = source.stream()
    .collect(Collectors.toCollection(ArrayList::new));

LinkedHashSet<String> orderedSet = source.stream()
    .collect(Collectors.toCollection(LinkedHashSet::new));
~~~

| Collector | What is guaranteed | What should not be assumed |
| --- | --- | --- |
| `toList()` | Returns a `List` containing the elements | No guarantee on List type, mutability, thread safety, or serializability |
| `toSet()` | Collects into a `Set` | No guarantee on Set type or iteration order |
| `toCollection(factory)` | Uses the collection type provided by the factory | Does not automatically guarantee thread safety or immutability |

To get **specifically a mutable `ArrayList`**, use `toCollection(ArrayList::new)`. To preserve insertion order in a `Set`, use `LinkedHashSet` (with an appropriate source/collection). If you simply need a standard result list, `toList()` is clear enough.

### Collectors.toList Differs from Stream.toList

~~~java
import java.util.List;
import java.util.stream.Collectors;

List<Integer> viaCollector = List.of(1, 2, 3).stream()
    .collect(Collectors.toList());

List<Integer> viaStream = List.of(1, 2, 3).stream()
    .toList();
~~~

`Stream.toList()` since Java 16 returns a list that **does not allow modification via List mutation operations**. By contrast, **`Collectors.toList()` makes no API guarantee about mutability**, even though an implementation often returns an `ArrayList`. Do not write code that only works when it happens to be mutable.

`Collectors.toUnmodifiableList()` (Java 10) explicitly expresses a list that disallows modification and **rejects null elements**. When you want to lock down the result immediately after collection, there is also `collectingAndThen` in a later section.

## 11. toMap: Unique Keys, Duplicate Keys, and Merge Rules

A map has two dimensions: **computing the key** and **computing the value** from each element.

~~~java
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

record Product(String sku, String title) {}

List<Product> products = List.of(
    new Product("B-1", "Sách Java"),
    new Product("C-2", "Khóa học FP")
);

Map<String, String> bySku = products.stream()
    .collect(Collectors.toMap(
        Product::sku,
        Product::title
    ));

System.out.println(bySku.get("B-1")); // Sách Java
~~~

The two parameters `keyMapper` and `valueMapper` are element-transforming functions. With the two-argument overload, if **two elements produce the same key**, the collector throws `IllegalStateException` instead of guessing how to resolve it.

### Duplicate Keys Must Have an Explicit Policy

~~~java
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

record StockEvent(String sku, int quantityDelta) {}

List<StockEvent> updates = List.of(
    new StockEvent("A", 2),
    new StockEvent("B", 3),
    new StockEvent("A", 5)
);

Map<String, Integer> deltaBySku = updates.stream()
    .collect(Collectors.toMap(
        StockEvent::sku,
        StockEvent::quantityDelta,
        Integer::sum
    ));

System.out.println(deltaBySku.get("A")); // 7
~~~

The third function `mergeFunction` defines how to merge **values of duplicate keys**. In this example, summing two inventory deltas is the right domain decision. But a map "SKU → product name" with two conflicting names might need to **return an error**, rather than always using "keep first" or "keep last".

### Preserving Key Order When Needed

~~~java
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.stream.Collectors;

Map<String, Integer> ordered = updates.stream()
    .collect(Collectors.toMap(
        StockEvent::sku,
        StockEvent::quantityDelta,
        Integer::sum,
        LinkedHashMap::new
    ));
~~~

The four-argument overload accepts a `mapFactory` to choose the Map implementation. With `LinkedHashMap`, iteration order follows **the insertion order of the constructed result**, so preserving encounter order and how combining works still matters if using a parallel pipeline.

**Do not pass null into `toMap` arbitrarily.** The mapper/merge contract must be checked; many implementations and overloads of map collectors reject null mapper results. If "no value" is a valid state, model it using `Optional`/a sum type, or filter/separate missing cases before collecting.

## 12. groupingBy: From Individual Elements to Multiple Groups

`groupingBy(classifier)` groups elements by keys produced by the classifier function:

~~~java
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

record Student(String name, String cohort) {}

List<Student> students = List.of(
    new Student("An", "K1"),
    new Student("Bình", "K2"),
    new Student("Chi", "K1")
);

Map<String, List<Student>> byCohort = students.stream()
    .collect(Collectors.groupingBy(Student::cohort));

System.out.println(byCohort.get("K1").size()); // 2
~~~

Here:

- **Classifier** `Student::cohort` computes the group key from each element.
- **Default group collector** collects elements into a list.
- **Final result** is a map from key to list.

Do not assume the order of **keys** in the map or the returned Map implementation. If a specific key order is required, use the overload taking a map factory or sort the result as required.

### groupingBy with a Downstream Collector

We do not necessarily want to store `List<Student>` in each group. We can compute the **count**:

~~~java
Map<String, Long> countByCohort = students.stream()
    .collect(Collectors.groupingBy(
        Student::cohort,
        Collectors.counting()
    ));

System.out.println(countByCohort.get("K1")); // 2
~~~

`Collectors.counting()` is a **downstream collector**: instead of turning the entire Stream into one result, it is applied to aggregate **within each group**.

Example computing totals by category:

~~~java
import java.util.stream.Collectors;

Map<String, Long> totalsByCategory = sales.stream()
    .collect(Collectors.groupingBy(
        Sale::category,
        Collectors.summingLong(Sale::amountCents)
    ));
~~~

`groupingBy` decides **which group an element belongs to**, while `summingLong` decides **how to accumulate within that group**. This is a clear example of **composing abstractions**, rather than manually writing nested loops for every report.

## 13. partitioningBy: A Two-Branch Grouping Case

`partitioningBy(predicate)` splits elements according to **exactly two boolean possibilities**:

~~~java
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

List<Integer> numbers = List.of(1, 2, 3, 4, 5, 6);

Map<Boolean, List<Integer>> parts = numbers.stream()
    .collect(Collectors.partitioningBy(n -> n % 2 == 0));

System.out.println(parts.get(true));  // [2, 4, 6]
System.out.println(parts.get(false)); // [1, 3, 5]
~~~

`true` is the group satisfying the condition, `false` is the group not satisfying it. By the `partitioningBy` contract, the resulting map contains **both boolean keys**, even when one branch has no elements.

~~~java
Map<Boolean, Long> counts = numbers.stream()
    .collect(Collectors.partitioningBy(
        n -> n > 100,
        Collectors.counting()
    ));

System.out.println(counts.get(true));  // 0
System.out.println(counts.get(false)); // 6
~~~

`partitioningBy` is the natural choice when data splits into **two fixed classes**. If there are multiple categories using `String` or an enum, `groupingBy` expresses the intent more appropriately.

## 14. Statistical Collectors: counting, summing, averaging, and summarizing

When you only need a single aggregate metric, `Collectors` provides several factory methods:

~~~java
import java.util.LongSummaryStatistics;
import java.util.Map;
import java.util.stream.Collectors;

long count = sales.stream()
    .collect(Collectors.counting());

long sum = sales.stream()
    .collect(Collectors.summingLong(Sale::amountCents));

double average = sales.stream()
    .collect(Collectors.averagingLong(Sale::amountCents));

LongSummaryStatistics statistics = sales.stream()
    .collect(Collectors.summarizingLong(Sale::amountCents));

System.out.println(count); // 3
System.out.println(sum);   // 50000
System.out.println(average); // around 16666.6667
System.out.println(statistics.getMax()); // 25000
~~~

Corresponding families also include `summingInt`, `summingDouble`, `averagingInt`, `averagingDouble`, `summarizingInt`, and `summarizingDouble`.

### Rules for Empty Sources

~~~java
import java.util.stream.Collectors;
import java.util.stream.Stream;

long zeroCount = Stream.<Sale>empty()
    .collect(Collectors.counting()); // 0

long zeroSum = Stream.<Sale>empty()
    .collect(Collectors.summingLong(Sale::amountCents)); // 0

double emptyAverage = Stream.<Sale>empty()
    .collect(Collectors.averagingLong(Sale::amountCents)); // 0.0
~~~

Here `0.0` is the convention of `averagingLong` for an empty stream; it **does not by itself express "no observations"** like an `OptionalDouble`. If the domain needs to distinguish "average equals 0" from "no data", keep `count` as well or represent absence explicitly.

### Overflow and Precision Do Not Disappear Automatically

`summingLong` can overflow when the sum exceeds the `long` range; `averagingDouble` suffers from floating-point error; `summarizingLong` produces a stateful statistics object. If monetary calculations need to fail on overflow, choose another arithmetic strategy, such as a collector checked with `Math.addExact`, `BigDecimal`, or a money type with an explicit domain policy.

Switching from `reduce` to `Collectors.summingLong` does not turn the algorithm into infinite-precision integer addition.

## 15. Downstream mapping, filtering, and flatMapping

A downstream collector can **transform data within each group**.

### mapping: Transforming Values in Each Group

~~~java
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

Map<String, List<String>> namesByCohort = students.stream()
    .collect(Collectors.groupingBy(
        Student::cohort,
        Collectors.mapping(
            Student::name,
            Collectors.toList()
        )
    ));

System.out.println(namesByCohort.get("K1")); // [An, Chi]
~~~

`groupingBy` takes **Student** to classify, while `mapping` passes **String name** to each group's collector.

### filtering: Different from Filtering Before groupingBy

Suppose we want to find **students with names of at least 4 characters in each cohort K1/K2**, including groups where zero people meet the condition:

~~~java
Map<String, List<Student>> longNamesByCohort = students.stream()
    .collect(Collectors.groupingBy(
        Student::cohort,
        Collectors.filtering(
            student -> student.name().length() >= 4,
            Collectors.toList()
        )
    ));
~~~

`filtering` in **downstream** preserves groups already created from elements passing through the classifier, even when that group retains no elements after filtering. If you call `stream().filter(...)` **before** `groupingBy`, a group with no valid elements may **not appear**.

### flatMapping: One Element Produces Multiple Values in a Group

~~~java
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.stream.Collectors;

record Article(String section, List<String> tags) {}

List<Article> articles = List.of(
    new Article("Java", List.of("stream", "lambda")),
    new Article("Java", List.of("lambda", "collector")),
    new Article("FP", List.of("pure", "fold"))
);

Map<String, Set<String>> tagsBySection = articles.stream()
    .collect(Collectors.groupingBy(
        Article::section,
        Collectors.flatMapping(
            article -> article.tags().stream(),
            Collectors.toSet()
        )
    ));

System.out.println(tagsBySection.get("Java").contains("collector"));
// true
~~~

`flatMapping` takes a Stream from each element, feeds that stream's elements into the downstream collector, and manages closing the stream according to the collector contract. Here `toSet` removes duplicate tags in each group.

The three tools `mapping`, `filtering`, and `flatMapping` illustrate **composition**: instead of manually managing multi-level mutable group structures, we describe the aggregation using typed building blocks.

## 16. joining: Finalizing into a String

`joining` is used when elements are already `CharSequence` and the desired result is a string:

~~~java
import java.util.List;
import java.util.stream.Collectors;

List<String> names = List.of("An", "Bình", "Chi");

String csv = names.stream()
    .collect(Collectors.joining(", "));

String display = names.stream()
    .collect(Collectors.joining(", ", "[", "]"));

System.out.println(csv);     // An, Bình, Chi
System.out.println(display); // [An, Bình, Chi]
~~~

The `delimiter`, `prefix`, and `suffix` parameters affect **the final result**. Internally, the collector can accumulate via a string builder instead of creating a new string after each element.

~~~java
String none = List.<String>of().stream()
    .collect(Collectors.joining(", ", "[", "]"));

System.out.println(none); // []
~~~

**Do not confuse `joining` with full CSV generation**: real CSV has escaping rules for commas, quotes, and newlines. `joining(",")` only concatenates strings; if the data contains delimiters, an appropriate escaping function is needed before the joining step, or use a formatting library with the right contract.

## 17. collectingAndThen: Finalizing the Result with an Additional Step

`collectingAndThen(downstream, finisher)` takes a collector and adds **one finalization step**.

~~~java
import java.util.List;
import java.util.stream.Collectors;

List<String> immutableNames = names.stream()
    .collect(Collectors.collectingAndThen(
        Collectors.toList(),
        List::copyOf
    ));

System.out.println(immutableNames); // [An, Bình, Chi]

// immutableNames.add("D"); // UnsupportedOperationException.
~~~

The two steps mean:

1. `toList()` collects elements into an intermediate result.
2. `List.copyOf` produces a final result that disallows modification through the List API.

There is no need to split the code into two terminal operations. `collectingAndThen` turns "aggregate then finalize" into **one composed Collector**.

### The Finisher Does Not Have to Produce a Collection

~~~java
record Report(long count, long totalLength) {}

Report report = names.stream()
    .collect(Collectors.collectingAndThen(
        Collectors.summarizingInt(String::length),
        stats -> new Report(
            stats.getCount(),
            stats.getSum()
        )
    ));

System.out.println(report.count());       // 3
System.out.println(report.totalLength()); // 9
~~~

`summarizingInt` produces intermediate statistics `IntSummaryStatistics`; the finisher reads the count and total length **from the very elements consumed** to construct the `Report` record. There is no need to read `names.size()` from an external source, because if the pipeline has `filter` or another source, the original list's size may no longer match the collected result. If you need two independent or differently typed aggregations, `teeing` in the next section is another option.

## 18. teeing: Coordinating Two Independent Collectors in One Pass

`Collectors.teeing` (Java 12) lets **the same source element** flow to **two downstream collectors**, then combines the two results into one:

~~~java
import java.util.List;
import java.util.stream.Collectors;

record SalesSummary(long count, long totalCents) {}

SalesSummary summary = sales.stream()
    .collect(Collectors.teeing(
        Collectors.counting(),
        Collectors.summingLong(Sale::amountCents),
        SalesSummary::new
    ));

System.out.println(summary.count());      // 3
System.out.println(summary.totalCents()); // 50000
~~~

Conceptual signature:

\[
\begin{aligned}
\operatorname{teeing}:&
\ \operatorname{Collector<T,?,R_1>}\\
&\times\operatorname{Collector<T,?,R_2>}\\
&\times (R_1,R_2\rightarrow R)
\ \rightarrow\operatorname{Collector<T,?,R>}
\end{aligned}
\]

For example, we do not have to traverse `sales.stream()` twice to compute count and sum. The runtime uses a composed Collector with two internal accumulators, then applies the final merge function.

`teeing` fits when two results are **independent over the same elements** and have a well-defined combining step. It does not mean two operations with side effects are allowed to run in arbitrary parallel or reordered ways just for speed.

### Named Intermediate Results Can Be Created

~~~java
record LengthReport(long words, double averageLength) {}

LengthReport lengthReport = names.stream()
    .collect(Collectors.teeing(
        Collectors.counting(),
        Collectors.averagingInt(String::length),
        LengthReport::new
    ));
~~~

`LengthReport` is a **product type** holding two related quantities; this avoids a `Pair<Long, Double>` where it is unclear what `first` and `second` mean.

## 19. Writing a Custom Collector: Accumulate Mutably, Return an Immutable Record

Once you understand the components, you can write your own Collector when the standard library does not provide the exact result needed.

Example requirement: from a Stream of strings, compute **word count**, **total length**, and **average length**. The final result must have a **named type** and must not expose a mutable accumulator.

### 19.1. Defining the Result and Accumulator

~~~java
import java.util.Objects;
import java.util.stream.Collector;

public final class WordSummaryCollectors {
    private WordSummaryCollectors() {}

    public record WordSummary(
        long count,
        long totalLength,
        double averageLength
    ) {}

    private static final class Acc {
        private long count;
        private long totalLength;

        void add(String word) {
            Objects.requireNonNull(word, "word");
            count = Math.addExact(count, 1L);
            totalLength = Math.addExact(
                totalLength,
                (long) word.length()
            );
        }

        Acc merge(Acc right) {
            count = Math.addExact(count, right.count);
            totalLength = Math.addExact(
                totalLength,
                right.totalLength
            );
            return this;
        }

        WordSummary finish() {
            double average = count == 0L
                ? 0.0
                : (double) totalLength / count;

            return new WordSummary(
                count,
                totalLength,
                average
            );
        }
    }

    public static Collector<String, ?, WordSummary> toWordSummary() {
        return Collector.of(
            Acc::new,
            Acc::add,
            Acc::merge,
            Acc::finish
        );
    }
}
~~~

In the example:

| Component | Implementation | Type/Meaning |
| --- | --- | --- |
| `supplier` | `Acc::new` | Creates an empty `Acc` |
| `accumulator` | `Acc::add` | Adds a `String` to `Acc` |
| `combiner` | `Acc::merge` | Merges two `Acc` instances |
| `finisher` | `Acc::finish` | Creates `WordSummary` |

The return signature `Collector<String, ?, WordSummary>` intentionally hides the `Acc` type: callers **do not need to and should not interfere with the intermediate state**.

### 19.2. Using the Custom Collector

~~~java
import java.util.List;

List<String> words = List.of("Java", "FP", "Stream");

WordSummaryCollectors.WordSummary stats = words.stream()
    .collect(WordSummaryCollectors.toWordSummary());

System.out.println(stats.count());         // 3
System.out.println(stats.totalLength());   // 12
System.out.println(stats.averageLength()); // 4.0
~~~

`count = 3`, `totalLength = 4 + 2 + 6 = 12`, and `averageLength = 12 / 3 = 4.0`.

For an empty list:

~~~java
WordSummaryCollectors.WordSummary empty =
    List.<String>of().stream()
        .collect(WordSummaryCollectors.toWordSummary());

System.out.println(empty.count());         // 0
System.out.println(empty.totalLength());   // 0
System.out.println(empty.averageLength()); // 0.0
~~~

Here `0.0` is a **representation decision**: with no words, the average is not truly defined. A stricter design could return `OptionalDouble` or a `NoData/HasData` type if the caller needs to distinguish them.

**Language detail note:** `String.length()` counts **UTF-16 code units**, not exact user-perceived characters or Unicode code points. If the report means "visible character count", define and implement the appropriate counting method.

### 19.3. Why Adding Both Fields in merge Is Semantically Correct

Given two groups:

~~~text
Left group:  ["Java", "FP"] → (count=2, length=6)
Right group: ["Stream"]     → (count=1, length=6)
                        merge
                          ▼
                       (3, 12)
~~~

The two fields `count` and `totalLength` can be added component-wise. When computing an average, we **do not simply take the average of two group averages** if group sizes differ. The finisher runs only once we have total `count` and `totalLength`, so it computes the **properly weighted average by element count**.

For instance, two groups with averages 2.0 (one word) and 10.0 (nine words): the overall average is not 6.0. You must accumulate **total length and count**, and only then divide.

## 20. Do Not Use a Broken Combiner: The Average-of-Averages Example

An incorrect collector might store each group by an `average` value and merge by taking the arithmetic mean:

~~~java
record WrongPartial(long count, double average) {}

static WrongPartial wrongMerge(
    WrongPartial left,
    WrongPartial right
) {
    return new WrongPartial(
        left.count() + right.count(),
        (left.average() + right.average()) / 2.0
    );
}
~~~

This is **wrong when groups have different element counts**, and it also skews the result when changing grouping:

~~~java
WrongPartial a = new WrongPartial(1, 2.0);
WrongPartial b = new WrongPartial(1, 4.0);
WrongPartial c = new WrongPartial(1, 10.0);

WrongPartial leftGrouped =
    wrongMerge(wrongMerge(a, b), c);

WrongPartial rightGrouped =
    wrongMerge(a, wrongMerge(b, c));

System.out.println(leftGrouped.average());  // 6.5
System.out.println(rightGrouped.average()); // 4.5
~~~

For the three elements `2,4,10`, the true average is `16/3`, around `5.333...`. The two wrong merges produce two different results, violating **associativity**.

### The Right Way: Keep Enough Statistics to Merge

~~~java
record Partial(long count, long sum) {}

static Partial merge(Partial left, Partial right) {
    return new Partial(
        Math.addExact(left.count(), right.count()),
        Math.addExact(left.sum(), right.sum())
    );
}

static double average(Partial partial) {
    return partial.count() == 0L
        ? 0.0
        : (double) partial.sum() / partial.count();
}
~~~

Within a **numeric domain that does not cause overflow**, summing count and sum and dividing at the end lets the result remain consistent across data splits.

**Principle:** if the final result does not contain enough information to merge properly, put that information in the **accumulator type `A`** and convert to the public result `R` only in the finisher.

## 21. Characteristics: Characteristics Are Promises About Accumulation

Besides the four main functions, a Collector reports its **characteristics** via `characteristics()`:

~~~java
import java.util.Set;
import java.util.stream.Collector;

Set<Collector.Characteristics> properties =
    WordSummaryCollectors.toWordSummary().characteristics();

System.out.println(properties);
// The custom collector above declares no special characteristics.
~~~

The three common characteristics:

| Characteristic | Meaning | Caution |
| --- | --- | --- |
| `IDENTITY_FINISH` | Finisher is the identity function; the accumulated type can be returned directly | **Do not declare** if A differs from R or the finisher actually transforms data |
| `UNORDERED` | Result is not constrained by encounter order | Inappropriate for order-preserving collectors such as ordered report lists |
| `CONCURRENT` | Accumulator can accept multiple concurrent calls on the same container | Declare only when the accumulator/container truly supports it |

### IDENTITY_FINISH Does Not Mean "Immutable Result"

If a Collector uses `ArrayList<T>` as its accumulator and returns that exact object directly, the finisher can be identity. Yet the list is still **mutable**.

Conversely, the custom collector in section 19:

~~~text
Acc (mutable) --finish--> WordSummary (record)
~~~

does not have `IDENTITY_FINISH`. If misdeclared, the runtime may skip the finalization step and return the wrong type or contract-violating behavior.

### UNORDERED Does Not Mean Randomly Shuffling Order

`UNORDERED` only states that **encounter order is not part of the result contract**. For example, `Set` typically cares which elements are present, not iteration order. It does not mean a collector may arbitrarily drop elements or return inconsistent results.

### CONCURRENT Requires a Genuine Concurrent Implementation

You cannot simply add `CONCURRENT` to a collector sharing an `ArrayList` or an unsynchronized `long` counter and expect it to become safe. This characteristic is **a promise from the Collector author** to the Stream implementation.

Ordinarily, a non-concurrent Collector can still be used on a **parallel stream**: the framework creates multiple local accumulators and calls the combiner to merge them. **Parallel-safe collection is not the same as concurrent accumulation on the same A**.

## 22. Parallel Streams and How Characteristics Are Used

With a non-concurrent Collector, a parallel stream can be split:

~~~text
           Source Stream
             /       \
            /         \
       branch A     branch B
          │             │
      supplier A     supplier B
          │             │
      accumulate     accumulate
          │             │
          └── combiner ─┘
                  │
               finisher
                  │
                result
~~~

Local accumulators do not have to be updated concurrently **on the same object**. This lets collectors with local mutable state work properly in many parallel scenarios if the combiner obeys the required laws.

### When Can an Accumulator Be Shared?

For a collector with `CONCURRENT`, the Stream implementation can accumulate concurrently into the **same** container if **the collector has `UNORDERED` or the stream has no encounter order**. If an encounter order must be preserved and the collector does not declare unordered, the runtime must honor that semantics and may not use concurrent reduction on the same container.

An example:

~~~java
import java.util.List;
import java.util.concurrent.ConcurrentMap;
import java.util.stream.Collectors;

ConcurrentMap<String, Long> counts = students.parallelStream()
    .collect(Collectors.groupingByConcurrent(
        Student::cohort,
        Collectors.counting()
    ));
~~~

`groupingByConcurrent` produces a `ConcurrentMap` result and is a **concurrent, unordered** collector. It does not guarantee preserving encounter order of group lists/values the way `groupingBy` on an ordered stream can.

Do not replace `groupingBy` with `groupingByConcurrent` just because you see the word "parallel". Ask first:

- Does element order within each group matter?
- Does the result require a specific Map implementation or synchronization characteristic?
- Will key distribution cause many threads to contend on the same group?
- Have you measured on real data?

### Parallel Is Not Always Faster

With a few hundred elements or a very lightweight transformation, the overhead of splitting work, creating/merging accumulators, and synchronization can outweigh the benefit. For collectors with an expensive finisher or lots of data converging on one key, parallel speedup is also not guaranteed.

**Choose the right algorithm and laws first; benchmark afterward.**

## 23. Reduce vs. Collect: Immutability in Folding, Mutation in Accumulation

`reduce` and `collect` are both **terminal operations** for combining data, yet they usually express different styles of computation.

### Reduce over Immutable Values

~~~java
import java.util.List;

long total = sales.stream()
    .map(Sale::amountCents)
    .reduce(0L, Long::sum);

System.out.println(total); // 50000
~~~

`reduce` describes combining **values** with an operator. With immutable values and a valid associative operator, this is a concise model for sums, products, or many other folds.

### Collect with a Controlled Mutable Accumulator

~~~java
import java.util.List;
import java.util.stream.Collectors;

List<Long> amounts = sales.stream()
    .map(Sale::amountCents)
    .collect(Collectors.toList());
~~~

When building a large collection, using `reduce` to repeatedly copy into a new list can cause unnecessary data copying.

### Do Not Use reduce by Mutating a Shared Identity

Example **not to use**:

~~~java
import java.util.ArrayList;
import java.util.List;

// Bad design: mutable identity shared across branches.
List<String> result = names.parallelStream().reduce(
    new ArrayList<>(),
    (list, name) -> {
        list.add(name);
        return list;
    },
    (left, right) -> {
        left.addAll(right);
        return left;
    }
);
~~~

Here the `new ArrayList<>()` object is used as **the identity of reduce**. The accumulation step **mutates the identity itself**, breaking the expectation of a merge without observable mutation in reduce, especially when run in parallel.

Proper approach:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Collectors;

List<String> collected = names.parallelStream()
    .collect(Collectors.toCollection(ArrayList::new));
~~~

Collector explicitly describes **creating a fresh accumulator per partition**, **adding elements**, and **combining**. This is an important design distinction: `reduce` is for value combination, `collect` is for **contracted mutable reduction**.

### Stream.collect Also Has a Three-Argument Overload

Besides `collect(Collector)`, `Stream<T>` also has:

~~~java
<R> R collect(
    java.util.function.Supplier<R> supplier,
    java.util.function.BiConsumer<R, ? super T> accumulator,
    java.util.function.BiConsumer<R, R> combiner
);
~~~

Example:

~~~java
import java.util.ArrayList;
import java.util.List;

ArrayList<String> output = names.stream().collect(
    ArrayList::new,
    ArrayList::add,
    ArrayList::addAll
);
~~~

This overload creates and merges a mutable result using three functions, **without a separate finisher** as in `Collector<T,A,R>`. When you need a result type distinct from the accumulator or want to reuse an aggregation strategy across APIs, a named `Collector` is usually more flexible.

For `IntStream`, `LongStream`, and `DoubleStream`, the primitive `collect` API uses a three-function overload corresponding to `ObjIntConsumer`/`ObjLongConsumer`/`ObjDoubleConsumer` and `BiConsumer`, rather than accepting a generic `Collector` directly like `Stream<T>`.

## 24. Safe Accumulation: Avoiding State Leaks, Nulls, and Mutated Sources

A Collector can return the right answer on a few test elements yet still be unstable when:

- **Supplier returns global state**, causing separate `collect` calls to interfere with each other.
- **Accumulator mutates the source itself**, violating the Stream's non-interference requirement.
- **Combiner drops the right branch**, losing data when execution splits into partitions.
- **Finisher returns an unintended mutable reference**, while the API promises immutability.
- **Merge function relies on timing or thread order**, failing to guarantee results.
- **Null appears at an unsupported point**, causing failures only once real data arrives.
- **Result is mutated after being used as a Map key**, changing its hash/equality.

### Example of Out-of-Scope Mutation

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Collectors;

List<Integer> shared = new ArrayList<>();

// Do not use a callback like this in a parallel pipeline:
List<Integer> doubled = List.of(1, 2, 3, 4)
    .stream()
    .map(n -> {
        shared.add(n); // Side effect outside the map result.
        return n * 2;
    })
    .collect(Collectors.toList());
~~~

Even when the sequential snippet prints easy-to-follow output, it creates **a second state channel** in `shared`. If `shared` is truly a desired output, express the collection at a Collector boundary instead of writing mutation as an implicit consequence of `map`.

### A Null Element Does Not Automatically Become a Typed Error

`Collectors.toList()` may contain null values under the permissive contract of a `List`, whereas `List.copyOf` and `Collectors.toUnmodifiableList()` disallow null. `groupingBy` does not accept **a null grouping key**. `toMap` requires an explicit policy for null in mapper/merge.

Distinguish:

1. **Potentially missing data:** represent using `Optional` or a domain type with a missing variant when appropriate.
2. **Invalid data:** return a typed error or validate before collecting.
3. **Technical failure:** a callback throws an exception or an I/O source fails.

A Collector does not automatically catch or turn every exception into a `Result`. When a downstream can throw, the terminal operation can fail and any side effects that already occurred externally **are not automatically rolled back**.

## 25. Domain API Design: Collector Returns a Report Rather Than a Buffer

A good API usually returns a **named type**, rather than exposing accumulation details.

~~~java
record CheckoutTotals(
    long lineCount,
    long totalCents
) {}

static CheckoutTotals calculateTotals(
    List<Sale> sales
) {
    return sales.stream().collect(
        java.util.stream.Collectors.teeing(
            java.util.stream.Collectors.counting(),
            java.util.stream.Collectors.summingLong(
                Sale::amountCents
            ),
            CheckoutTotals::new
        )
    );
}
~~~

Callers only need to know `CheckoutTotals`. They do not care how many accumulators, threads, or mutable maps the runtime used to build the result.

However, you must ensure **domain correctness**:

- Can amounts be negative? If not, validate beforehand or directly inside the `Sale` type.
- Can `long` addition overflow? If so, an exact arithmetic strategy is required.
- Are there cancelled or adjustment records that must be accounted for differently?
- What snapshot does the "total" belong to if external data is changing?
- Does the API need to distinguish no orders from a zero total?

Using a Collector **does not replace data type design, business invariants, or system consistency**.

### Purity of the Aggregation Step Depends on Source and Callbacks

If `sales` is an immutable list of values and the key/value extractors do not read the environment, the aggregated result can be reasoned about from the input. If callbacks call `Date.now()`, read a database, mutate a shared list, or if the source is concurrently mutated, the same syntactic `collect` call may no longer have the same observable meaning.

## 26. Testing a Collector by Results and by Laws

For custom collectors, you must test more than "a three-element list gives the expected result".

### 26.1. Basic and Empty Cases

~~~java
import java.util.List;

var collector = WordSummaryCollectors.toWordSummary();

var summary = List.of("A", "BB", "CCC").stream()
    .collect(collector);

if (summary.count() != 3L ||
    summary.totalLength() != 6L ||
    summary.averageLength() != 2.0) {
    throw new AssertionError("wrong summary");
}

var empty = List.<String>of().stream()
    .collect(WordSummaryCollectors.toWordSummary());

if (empty.count() != 0L || empty.totalLength() != 0L) {
    throw new AssertionError("wrong empty case");
}
~~~

### 26.2. Comparing Sequential and Parallel Within a Valid Domain

~~~java
import java.util.List;

List<String> input = List.of(
    "Java", "Stream", "Lambda", "Collector", "FP"
);

var sequential = input.stream()
    .collect(WordSummaryCollectors.toWordSummary());

var parallel = input.parallelStream()
    .collect(WordSummaryCollectors.toWordSummary());

if (!sequential.equals(parallel)) {
    throw new AssertionError("parallel mismatch");
}
~~~

The example counts integer lengths and divides at the end, so small data within the numeric domain yields identical results. For **floating-point quantities** summing `double` values, different groupings can lead to rounding differences; in that case tests may need to define a **tolerance threshold** instead of strict equality.

### 26.3. Testing Combiner Associativity

If implementing a combiner yourself, you can create local accumulators corresponding to three data segments and merge them in two ways:

~~~text
leftGrouped  = combine(combine(A, B), C)
rightGrouped = combine(A, combine(B, C))
~~~

Because the combiner may **mutate A and B**, do not reuse **the same trio of mutable objects** for both trials without creating fresh copies. Create new accumulators and add the same data to each group before each trial.

With the custom collector in section 19, `Acc` is private, so external tests should prefer **comparing collection results from the same source split into source lists in different ways**, or add appropriate package-private tests if direct testing of implementation details is truly needed.

### 26.4. Checking Other Invariants

- **Duplicate key errors:** `toMap` without a merge function must error on duplicate keys.
- **No lost elements:** list collectors must retain all elements per contract.
- **No source mutation:** the same source list remains unchanged after the terminal operation.
- **Immutable result when promised:** collectors finalized with `List.copyOf` disallow modification.
- **Groups with no valid data:** `partitioningBy` still has both keys; downstream `filtering` can leave empty groups.
- **Ordering:** do not assert map/set ordering if the API does not guarantee it.
- **Null:** test precisely at boundaries where collectors may reject null values/keys.
- **No state carried across `collect` calls:** running the collector multiple times on independent sources does not mix data.

Property-based testing can generate many sequences and partitionings to search for counterexamples to the laws. However, sample-based testing does not replace the Collector contract under parallel execution or large data.

## 27. Performance: Do Not Build Complex Collectors When Simpler Operations Exist

`collect` is very flexible, yet it carries costs:

- Creating new accumulators via `supplier`.
- Traversing elements and invoking the `accumulator` callback.
- Combining accumulators when the pipeline is split.
- Running `finisher` if needed.
- Possibly allocating result Maps/Lists/Sets/records.

For simple primitive sums, `IntStream.sum()` or `LongStream.sum()` can express the goal more directly than boxing and using `Collectors.summingLong`.

~~~java
long total = sales.stream()
    .mapToLong(Sale::amountCents)
    .sum();
~~~

The difference is not only speed: the pipeline above selects **one primitive quantity and sums it**, whereas `groupingBy(..., summingLong(...))` expresses a requirement for **multiple groups**. Choose the API by **result shape** before optimizing.

### Accounting for Full-Pipeline Cost

`Collectors.toList()` can fit when all elements must be retained. But if you only need **a sum**, collecting millions of objects into a list only to sum them afterward is wasted work.

~~~java
// Can create unnecessarily large intermediate data:
List<Long> amounts = sales.stream()
    .map(Sale::amountCents)
    .collect(java.util.stream.Collectors.toList());

long totalFromList = amounts.stream()
    .mapToLong(Long::longValue)
    .sum();

// If only the sum is needed:
long directTotal = sales.stream()
    .mapToLong(Sale::amountCents)
    .sum();
~~~

Collector operations can increase memory usage, yet they can also reduce manual boilerplate, take advantage of a single pass, and avoid inefficient data copying. There is no blanket rule that "Collectors are always fast" or "Collectors are always slow".

When optimization is needed, **measure the real workload**: source size, key distribution, group count, memory allocation, GC, parallelism degree, result ordering, and finisher cost. For microbenchmarks, use JMH or an equivalent tool to avoid JIT and warmup distortion.

## 28. Common Mistakes

| Symptom | Why is it dangerous? | Fix |
| --- | --- | --- |
| Thinking `Collector<T,A,R>` has only two types | Overlooks accumulators distinct from final results | Clearly distinguish T, A, and R |
| Supplier returns a shared `ArrayList` | Data from different branches/runs mixes together | Provide a fresh container on every call |
| Combiner drops the right branch | Data loss whenever merging occurs | Use a law-abiding merge operation |
| Combiner averages two averages | Not associative; wrong on unequal groups | Keep sum and count until the finisher |
| Marking `IDENTITY_FINISH` when A differs from R | Runtime may skip a required finisher | Do not declare if A → R conversion is needed |
| Marking `CONCURRENT` on an unprotected `ArrayList` | Race condition if the same container is accumulated concurrently | Declare only with a valid concurrent design |
| Using `toMap` when keys may duplicate, without merge | `IllegalStateException` | Define an explicit duplicate-key policy |
| Assuming `toSet` or `groupingBy` has a fixed Map order | Code depends on implementation details | Choose a factory/sort per requirements |
| Assuming `Collectors.toList()` is always mutable | Not guaranteed by the API | Choose `toCollection` or `toUnmodifiableList` |
| Putting mandatory I/O in mapper/accumulator/finisher | Hard to control errors, invocation counts, retries | Separate the side-effect orchestration layer |
| Using `reduce` to mutate a mutable identity | Breaks fold laws; can fail in parallel | Use `collect` for mutable accumulation |
| Treating empty average = 0.0 as an observation of 0 | Confuses missing data with zero data | Keep count or Optional |
| Ignoring overflow/rounding | Statistical results can be wrong | Choose numeric types and error policies |
| Using `parallel()` assuming it is always faster | High split/combine overhead or contention | Measure based on source and key distribution |

Most of these mistakes come from **seeing only lambda and collector syntax**, while forgetting **data contracts and aggregation laws**. A good Collector does not need complex abstractions; it needs readers to understand **who owns the intermediate object, how it is merged, and how the result may be used**.

## 29. Practice Exercises

The exercises use Java 17. Predict the output and explain **types `T`, `A`, `R`** before running the code. For stateful accumulation examples, allow mutable state **only inside the collector**, without using a global list to collect results.

### Exercise 1 — Assigning the Four Component Roles

Propose how to implement a Collector producing `List<String>` from `Stream<String>`. Identify:

- What does `supplier` create?
- What does `accumulator` update?
- How does `combiner` merge?
- Does `finisher` need to transform data?

Explain what happens if `supplier` always returns **the same shared list**.

### Exercise 2 — Choosing a Collector by Result

Given the list of names `["An","Bình","An","Chi"]`, produce:

1. A list preserving duplicates.
2. A set of unique names, order unspecified.
3. A set of unique names, preserving insertion order.
4. A string of the form `"An | Bình | An | Chi"`.

Choose among `toList`, `toSet`, `toCollection`, `joining` so the contracts match; explain the guarantees regarding ordering and mutability.

### Exercise 3 — Handling Duplicate Keys in toMap

Given entries `StockEvent("A",2)`, `StockEvent("A",-1)`, and `StockEvent("B",5)`. Try two-argument `toMap` and predict the failure. Then use `Integer::sum` as the merge function. If the requirement is **each SKU appears at most once**, explain why you should not silently sum and instead should report duplicate keys as errors.

### Exercise 4 — groupingBy with Downstream

Given `Student(name, cohort)`, write three reports:

1. `cohort → List<Student>`.
2. `cohort → Long` counting students.
3. `cohort → List<String>` keeping only names.

Explain how `classifier` and `downstream collector` differ in role.

### Exercise 5 — In-Group filtering vs. Pre-Group Filtering

Given two keys `K1`, `K2`, where only students in `K1` satisfy the condition of name length > 5 characters. Compare:

~~~java
students.stream()
    .filter(student -> student.name().length() > 5)
    .collect(Collectors.groupingBy(Student::cohort));
~~~

and

~~~java
students.stream()
    .collect(Collectors.groupingBy(
        Student::cohort,
        Collectors.filtering(
            student -> student.name().length() > 5,
            Collectors.toList()
        )
    ));
~~~

Answer when group `K2` is omitted completely and when it appears with an empty list.

### Exercise 6 — Computing Sum, Count, and Average

Use `teeing` to create a record `Summary(long count, long totalCents)` from `List<Sale>`. Add a method to compute the average; clearly decide the meaning of `count == 0` and how to avoid division by zero. Discuss `summingLong` overflow.

### Exercise 7 — Creating a Custom Collector for Integers

Write `Collector<Integer, ?, RangeSummary>`, where `RangeSummary` has `count`, `min`, `max`. Design the accumulator for an **empty** source; do not pick fabricated min/max values that could be confused with valid data. You may use `OptionalInt` in the result or a dedicated `Empty/NonEmpty` variant.

### Exercise 8 — Associativity Law

Given three data groups of different sizes. Explain why a "average of two averages" combiner is wrong. Design an `(sum,count)` accumulator and verify the result when merging as `(A+B)+C` and `A+(B+C)`.

### Exercise 9 — Checking Parallel Execution and Characteristics

Use the lesson's custom `WordSummaryCollectors`. Compare results from `stream()` and `parallelStream()` on the same list. Explain why **`CONCURRENT` should not be marked** for `Acc` using unsynchronized mutable `long` fields, even though the collector still works properly in a parallel pipeline thanks to its combiner.

### Exercise 10 — Finalizing an Immutable Result

Create a collector using `collectingAndThen(toList(), List::copyOf)`. Verify that mutating the returned list is rejected. Then try placing `null` in the source and predict the difference compared to using just `Collectors.toList()`.

### Exercise 11 — Reduce or Collect?

Explain why `reduce` is the natural choice for immutable addition, whereas `collect` fits building a local mutable list. Write a broken `reduce` version that mutates its identity, then fix it with `toCollection(ArrayList::new)`. State the associativity condition for `parallelStream()`.

### Exercise 12 — Designing a Production Report

A system has a list of transactions with `orderId`, `category`, `amountCents`, and `status`. Design a report **by category**, counting successful transactions and summing the amount of successful transactions. Distinguish:

- Input data validation.
- Pre-filtering vs. downstream `filtering`.
- `groupingBy` and `teeing` vs. a custom collector.
- Named result record type.
- Rules when there are no successful transactions.
- Overflow, group ordering, and consistency when the source is concurrently updated.

There is no need to cram every collector into one pipeline; choose **the simplest structure that still expresses the right contract**.

## 30. Collector Design Checklist

When aggregating a Stream into a value, ask yourself in order:

1. **What is the final result?** A list, set, Map, statistics, or domain record?
2. **Can a standard collector be used?** Prefer `toMap`, `groupingBy`, `partitioningBy`, `mapping`, `teeing` before writing your own.
3. **What is the source element type `T`?** What types do callbacks read and return?
4. **What information does accumulator `A` need to hold?** Is it sufficient for the combiner to merge properly?
5. **Does `supplier` create fresh state every time?** Could it accidentally share a global variable?
6. **Does `accumulator` mutate only its own state?** Does it touch the source or external state?
7. **Does `combiner` satisfy identity and associativity?** Does splitting the source in various ways yield equivalent results?
8. **Does `finisher` have a clear contract?** Does it return a record, immutable snapshot, or derived metrics?
9. **Are `characteristics` declared accurately?** Especially `IDENTITY_FINISH` and `CONCURRENT`.
10. **Does the result depend on encounter order?** If so, order must not be dropped arbitrarily.
11. **Can keys be duplicated or null?** Merge rules and missing-data handling must be defined.
12. **Are there numeric domain constraints?** Overflow, rounding error, empty averages, and valid ranges.
13. **Is `parallel` truly needed?** Evaluate size, group count, merge cost, and contention.
14. **Have you tested multiple cases?** Empty, single element, duplicate keys, null, multiple groups, and sequential/parallel.
15. **Where do side effects live?** Database writes, network calls, mandatory logging, and retries should be coordinated outside the aggregation computation where appropriate.

## Key Takeaways

**`Collector<T,A,R>` describes a structured aggregation**, not merely "putting every element into a list". `supplier` creates accumulation state, `accumulator` folds elements into that state, `combiner` merges partial results, and `finisher` turns the accumulator into the final result. Therefore, **`A` can differ from `R`**: collection can use a mutable buffer while the API returns an immutable record or collection.

Built-in collectors like `toList`, `toMap`, `groupingBy`, `partitioningBy`, `mapping`, `collectingAndThen`, and `teeing` demonstrate **composition**: from individual elements, we describe multi-level results without writing all the loops manually. When writing a custom Collector, the **identity/associativity** laws, ordering semantics, and concurrency characteristics matter far more than code brevity.

In **Functional Programming**, allowing **local, controlled** mutation inside a Collector does not mean callbacks may freely mutate shared state or trigger mandatory side effects. Separate data aggregation from I/O, make empty cases, duplicate keys, and overflow explicit, verify results across different data splits, and optimize for parallelism only with evidence. A good Collector turns **the decision of "how to accumulate" into an explicit contract**, making programs easier to reason about, test, and maintain.
