# collect() and Separating Accumulation from the Stream Pipeline (Java 8)

In the **Basic Collectors** group, the goal of this lesson is to clearly understand that **a Stream describes how elements are processed**, whereas **`collect(...)` decides how the results are accumulated**. Separating these two responsibilities makes code easier to read, avoids side effects inside `map`/`filter`, makes it easy to change the result type, and is safer when processing in parallel. The APIs presented here have been available since Java 8 and **are still used on current JDKs**.

## 1. A Pipeline Has Two Parts of Responsibility

Consider the general pattern:

```java
// Illustrates structure: source, transform, and collector provided by the application.
Result result = source.stream()    // Create a Stream from the source
    .filter(predicate)             // Select elements
    .map(mapper)                   // Transform elements
    .collect(collector);           // Accumulate and produce the final result
```

The snippet above is **only a schematic**, not a standalone Java program: `Result`, `source`, `predicate`, `mapper`, and `collector` are placeholder names.

| Component | Role | What to Remember |
| --- | --- | --- |
| **Source** | `List`, `Set`, array, another data source… | A Stream traverses the source; the Stream itself is not a collection storing all results |
| **Intermediate operations** | `filter`, `map`, `flatMap`, `distinct`, `sorted`… | Return a new Stream; usually *lazy*, executing only when requested by a terminal operation |
| **Terminal `collect`** | Consumes the Stream and creates a `List`, `Set`, `Map`, string, or statistics… | Marks the end of the pipeline; the already-consumed Stream cannot be used again |
| **Collector** | Defines how elements are accumulated into a result | The `java.util.stream.Collectors` library provides ready-made recipes |

An easy way to visualize this:

```text
Data source
    │
    ├── filter: keep elements matching a condition
    ├── map:    transform each element
    ├── ...     subsequent processing steps
    │
    └── collect(Collector)  ← accumulation point
          │
          ├── List / Set
          ├── Map / grouping and counting
          └── String / other aggregated results
```

**Separating responsibilities** does not necessarily mean splitting into multiple methods or multiple statements. The main idea is to avoid stuffing updates to an external container into the middle of `filter`/`map`. The pipeline produces result elements; the collector takes responsibility for gathering them into a structured result.

Example of a good choice:

```java
// Illustrative snippet inside a method where a names variable already exists.
List<String> cleaned = names.stream()
    .filter(Objects::nonNull)
    .map(String::trim)
    .filter(s -> !s.isEmpty())
    .collect(Collectors.toList());
```

Here, `filter` and `map` **do not modify** the `cleaned` list; the list is only created at the terminal `collect`. Before a terminal operation is called, intermediate steps usually have not traversed any elements yet. A normal `collect` operation traverses the elements emitted by the pipeline and produces the corresponding result.

## 2. Distinguishing collect, Collector, and Collectors

These three names are very easy to confuse, yet they are distinct:

- **`Stream.collect(...)`** is the **terminal operation** that executes the accumulation process.
- **`Collector<T, A, R>`** describes how to collect elements of type `T`, using an accumulation state of type `A` to produce a result of type `R`. The two types `A` and `R` may be the same or different.
- **`Collectors`** is a utility class with factory methods such as `toList()`, `toSet()`, `joining()`, `toMap()`, `groupingBy()`, and `counting()` to build `Collector` objects.

Common syntax:

```java
// Example in a context where List<String> names already exists.
List<String> result = names.stream()
    .collect(Collectors.toList());
```

**Notice the two pairs of parentheses:** `Collectors.toList()` creates the collector; `collect(...)` uses that collector to accumulate the elements.

Java 8 has **two important overloads**:

```java
// (1) A Collector defining the accumulation rules:
<R, A> R collect(Collector<? super T, A, R> collector)

// (2) Three separate functions for a mutable accumulation result:
<R> R collect(
    Supplier<R> supplier,
    BiConsumer<R, ? super T> accumulator,
    BiConsumer<R, R> combiner
)
```

The two signatures above are **API excerpts for study**, not statements that can be placed directly inside a `main` body. The first form should usually be used when a standard collector is available. The second form lets you explicitly specify how to create the container, add an element, and merge partial containers.

## 3. Runnable Example: Keep the Pipeline, Change How Results Are Collected

Task: read a list of names, drop null elements, trim leading/trailing whitespace, and remove empty strings. From the exact same **transformation rules**, output three kinds of results:

1. A list preserving duplicate elements.
2. A deduplicated set, in encounter order.
3. A single comma-joined string of names.

File **`CollectorFlowDemo.java`** (Java 8 and above):

```java
import java.util.*;
import java.util.stream.*;

public class CollectorFlowDemo {
    // Each call creates ONE new Stream from the source.
    static Stream<String> normalized(List<String> source) {
        return source.stream()
            .filter(Objects::nonNull)
            .map(String::trim)
            .filter(s -> !s.isEmpty());
    }

    public static void main(String[] args) {
        List<String> raw =
            Arrays.asList(" Lan ", "An", null, " Lan ", " ", "Minh");

        List<String> all = normalized(raw)
            .collect(Collectors.toList());

        Set<String> unique = normalized(raw)
            .collect(Collectors.toCollection(LinkedHashSet::new));

        String joined = normalized(raw)
            .collect(Collectors.joining(", "));

        System.out.println("list=" + all);
        System.out.println("unique=" + unique);
        System.out.println("joined=" + joined);
    }
}
```

Run:

```bash
javac -encoding UTF-8 CollectorFlowDemo.java
java CollectorFlowDemo
```

Output:

```text
list=[Lan, An, Lan, Minh]
unique=[Lan, An, Minh]
joined=Lan, An, Lan, Minh
```

**Analyzing each role accurately:**

- `normalized(...)` defines the **transformation rules** and returns `Stream<String>`; it has not created a result list yet.
- `Collectors.toList()` retains duplicate elements and preserves encounter order if the source has an encounter order such as `List` in this example.
- `Collectors.toCollection(LinkedHashSet::new)` explicitly requests the desired set type. `LinkedHashSet` preserves insertion order; this is useful when the output needs both deduplication and ordering.
- `Collectors.joining(", ")` joins the normalized strings; the input-processing steps do not need to know that the final result is a string.
- **Do not reuse a `Stream` object after `collect`**. The code calls `normalized(raw)` three times to create three independent streams from the same `raw` list.

You should not replace those three calls with:

```java
// WRONG example: the same Stream was already consumed by the first collect.
Stream<String> s = normalized(raw);
List<String> list = s.collect(Collectors.toList());
long count = s.count(); // IllegalStateException
```

The fix is to create a new Stream from the source, or collect one result and then process that result if appropriate. The source `List` itself can still be reused; the single-use restriction applies to the **Stream object**, not the list.

**Regarding `Collectors.toList()`:** the API contract does not guarantee a specific `List` implementation, mutability, thread safety, or serializability of the returned list. If you specifically need a mutable `ArrayList`, use `Collectors.toCollection(ArrayList::new)`. On JDK 16+ there is also `Stream.toList()` returning an unmodifiable result; that method **does not belong to Java 8**, so it is not used in the Java 8 examples here.

## 4. Choosing a Collector Based on the Desired Result

| Desired Result | Java 8 Collector | Notes |
| --- | --- | --- |
| List of elements | `Collectors.toList()` | Makes no guarantee about specific list type or mutability |
| A collection type of your choice | `Collectors.toCollection(ArrayList::new)` | Lets you specify an explicit factory; `LinkedHashSet::new` can also be used |
| Set of unique elements | `Collectors.toSet()` | Makes no guarantee about iteration order or `Set` implementation |
| String from `CharSequence` | `Collectors.joining(", ")` | Overloads allow choosing delimiter, prefix, and suffix |
| Map from key to value | `Collectors.toMap(keyFn, valueFn)` | Duplicate keys cause an error without a conflict-resolution function |
| Map handling duplicate keys | `Collectors.toMap(keyFn, valueFn, mergeFn)` | Merge must have a clear business rule |
| Group elements by key | `Collectors.groupingBy(classifier)` | Returns a map of groups; no guarantee on Map type/order unless specified |
| Group then compute statistics | `Collectors.groupingBy(classifier, Collectors.counting())` | Downstream collector processes each group |
| Split by true/false condition | `Collectors.partitioningBy(predicate)` | Two Boolean key groups; differs from grouping across multiple keys |
| Count or aggregate numbers | `Collectors.counting()`, `Collectors.summingInt(mapper)` | Returns an aggregated result; can be used as a downstream collector |

Choose based on the **result contract**, not `toList()` simply because it is common. If the caller needs a map, do not collect a list and manually loop to populate a map. If you only need the element count, `stream.count()` is clearer than collecting the entire list and calling `size()`.

## 5. Runnable Example: groupingBy and toMap Handling Duplicate Keys

File **`CollectorVariantsDemo.java`** illustrates two different results from the same source:

- Count words by **length**, sorting the length keys.
- Count occurrences of **each word**, preserving first-seen order.

```java
import java.util.*;
import java.util.function.*;
import java.util.stream.*;

public class CollectorVariantsDemo {
    public static void main(String[] args) {
        List<String> words =
            Arrays.asList("an", "ba", "lam", "minh", "mai", "bao", "an");

        Map<Integer, Long> byLength = words.stream()
            .collect(Collectors.groupingBy(
                String::length,
                TreeMap::new,
                Collectors.counting()
            ));

        Map<String, Long> frequency = words.stream()
            .collect(Collectors.toMap(
                Function.identity(),
                w -> 1L,
                Long::sum,
                LinkedHashMap::new
            ));

        System.out.println("byLength=" + byLength);
        System.out.println("frequency=" + frequency);
    }
}
```

```bash
javac -encoding UTF-8 CollectorVariantsDemo.java
java CollectorVariantsDemo
```

```text
byLength={2=3, 3=3, 4=1}
frequency={an=2, ba=1, lam=1, minh=1, mai=1, bao=1}
```

Analysis:

- `groupingBy(String::length, TreeMap::new, counting())` creates groups by length and uses a **downstream collector** to count; the resulting `TreeMap` has ascending numeric keys.
- `toMap(Function.identity(), w -> 1L, Long::sum, LinkedHashMap::new)` uses the string itself as the key, assigns an initial value of 1, sums when keys collide, and preserves key insertion order thanks to `LinkedHashMap`.
- `Long::sum` is the conflict-resolution rule for values sharing the same key. If you omit this rule and use the `toMap(keyFn, valueFn)` overload, the repeated `"an"` element will cause the operation to throw `IllegalStateException`.
- If key order is not needed, there is no need to allocate a `TreeMap` or `LinkedHashMap`; if order **is** needed, explicitly specify the Map type and your assumptions about source ordering.

Nested collectors like `groupingBy(..., counting())` are still **one terminal collect**; afterward there is no need to run another outer loop to count each group. Data from outside the system should be normalized/validated before the grouping step; some classifiers do not accept null keys.

## 6. Inside an Accumulation Operation: supplier, accumulator, combiner, finisher

A `Collector` describes turning multiple elements into a result through the following roles:

| Role | Purpose | Example When Collecting into a List |
| --- | --- | --- |
| **Supplier** | Creates a new initial result container / accumulation state | `ArrayList::new` |
| **Accumulator** | Adds **one** input element into the container | `List::add` |
| **Combiner** | Merges **two partial result containers** into one | `List::addAll` |
| **Finisher** | Converts the accumulation state into the return type if needed | May be identity, meaning it returns the container directly |

With built-in collectors, you usually do not need to call these functions yourself. The Stream framework manages the accumulation process, including splitting and merging results during parallel execution. You should not assume `combiner` is always called in a sequential stream, nor rely on accumulator call order to perform external side effects.

A conceptual illustration:

```text
Source:                 [a, b, c, d]

supplier:               create an empty collection
accumulator(a):          add a to the collection
accumulator(b):          add b to the collection
...                      executed according to the Stream strategy
combiner (if needed):   merge partial results
finisher (if needed):   convert temporary state to the result type

collect returns:         collection or aggregated result
```

With a parallel stream and a collector **not declared CONCURRENT**, the framework may create separate containers for parts of the stream and then combine them. This is fundamentally different from every worker arbitrarily writing to **the same external `ArrayList`**.

### Java 8 Example: Three-Argument collect

File **`ThreeArgCollectDemo.java`**:

```java
import java.util.*;

public class ThreeArgCollectDemo {
    public static void main(String[] args) {
        List<String> source = Arrays.asList("red", "blue", "green");

        ArrayList<String> result = source.stream()
            .map(s -> s.toUpperCase(Locale.ROOT))
            .collect(
                ArrayList::new,  // supplier: create a new list
                ArrayList::add,  // accumulator: add one element
                ArrayList::addAll // combiner: merge two lists
            );

        System.out.println(result);
    }
}
```

```bash
javac -encoding UTF-8 ThreeArgCollectDemo.java
java ThreeArgCollectDemo
```

```text
[RED, BLUE, GREEN]
```

The following two ways of writing are equivalent with respect to **the goal of collecting into an ArrayList** in this example:

```java
// Given an unconsumed Stream<String> stream:
ArrayList<String> a = stream.collect(
    ArrayList::new, ArrayList::add, ArrayList::addAll);

// In a separate call, create a new stream from the same source:
ArrayList<String> b = source.stream()
    .collect(Collectors.toCollection(ArrayList::new));
```

This is an illustrative example, not standalone runnable code without declaring `stream` and `source`. In applications, **prefer a standard collector** when it already expresses the exact behavior; use the three-argument overload when you want explicit control over custom accumulation.

### Two Principles for a Correct Combiner

1. **Accumulating and merging parts must be consistent**: collecting the entire dataset must be semantically equivalent to collecting parts and merging them. Avoid combiners that drop elements, duplicate data, or alter the computation.
2. **Do not share containers outside the pipeline**: the supplier must provide a fresh container whenever called; the accumulator modifies the container handed to it, rather than secretly mutating a singleton or global variable.

When writing a custom `Collector.of(...)` or a parallel collector, you must also guarantee the constraints on **identity, associativity, and characteristics** according to the `Collector` contract. The characteristics `CONCURRENT`, `UNORDERED`, and `IDENTITY_FINISH` may only be declared if genuinely true; mislabeling them can change behavior during parallel execution. In this Basic Collectors lesson, using built-in factory methods is the first choice.

## 7. How Does Accumulating with collect Differ from reduce?

Both `reduce` and `collect` are terminal operations, but their usage models differ:

| Criterion | `reduce` | `collect` |
| --- | --- | --- |
| Idea | Combines values via a *reduction* operation | State-managed accumulation, typically a *mutable reduction* |
| Common examples | Sum, product, min/max, immutable combinations | List, Set, Map, grouping, string joining, multi-field statistics |
| State | The reduction function should not mutate shared accumulation objects | The collector is allowed to mutate **its own container** provided by the supplier |
| Parallelism | The combining operation must satisfy appropriate associativity contracts | Accumulator/combiner must follow the Collector contract |
| When to choose | Only a clean combining operation is needed, without a mutable container | Need to accumulate into a data structure or use a built-in collector |

Illustrative example inside a method with `List<Integer> amounts`:

```java
int totalWithReduce = amounts.stream()
    .reduce(0, Integer::sum);

int totalWithPrimitiveStream = amounts.stream()
    .mapToInt(Integer::intValue)
    .sum();

List<Integer> copy = amounts.stream()
    .collect(Collectors.toList());
```

The first two lines compute a sum; the last line **stores the elements**. If you only need the sum of `int` values, `mapToInt(...).sum()` is usually more direct than creating a temporary list just to loop and sum afterward.

**Do not** use `reduce` with the same mutated `StringBuilder`/`ArrayList` as the identity in a parallel reduction: a mutable identity can violate the assumptions of `reduce`. Use `collect`/a collector suited for mutable results.

## 8. Why Should You Not Accumulate via forEach or peek into an External Variable?

Problematic example:

```java
// Anti-pattern example, DO NOT run to build results.
List<String> output = new ArrayList<>();
source.parallelStream()
    .map(String::trim)
    .forEach(output::add); // Concurrent writes to a non-thread-safe ArrayList.
```

The issue is that threads can modify `output` simultaneously without synchronization; this can lose data, scramble order, and produce unstable results. Even when running sequentially, stuffing results through `forEach` scatters the collection logic, fails to express intent directly, and is harder to change.

Appropriate pattern:

```java
// source is a List<String> containing no nulls in this example.
List<String> output = source.parallelStream()
    .map(String::trim)
    .collect(Collectors.toList());
```

Standard collectors are designed to coordinate with the Stream accumulation mechanism. **This does not mean `ArrayList` magically becomes thread-safe**: the framework manages accumulation state in accordance with the collector's contract.

Similarly, do not rely on `peek(output::add)` as a mandatory way to build results. `peek` is an intermediate operation and may not run if there is no terminal operation; in particular, optimizations and short-circuiting terminal operations can cause not every element to pass through the action as you expect. `peek` should only assist with observation/debugging in appropriate scopes, not serve as the source of truth for results.

**Pragmatic principle:** `filter`/`map` should express side-effect-free transformations; `collect` is responsible for gathering results. If you need to log, emit events, or persist to a database, place those tasks outside pure transformations or manage side effects deliberately with a clear contract.

## 9. Ordering, Duplicates, Nulls, and Result Stability

Choosing a collector affects the meaning of the result. Before collecting, decide:

**Should order be preserved?** Sources like `List` have an encounter order; `Collectors.toList()` on an ordered stream preserves encounter order. However, `Collectors.toSet()` makes no guarantee about iteration order of the set. If you must deduplicate while preserving order, choose `Collectors.toCollection(LinkedHashSet::new)` as in the first example.

**Are duplicate elements allowed?** `toList()` keeps duplicates; `toSet()` deduplicates based on `equals` and `hashCode`; `toMap()` needs a policy for duplicate keys. Deduplication can sometimes lose business information (for example, two entries with the same name are still two distinct records).

**Can nulls be present?** `Stream` does not drop nulls by default. Before passing data to a collector, clarify what `null` means and filter/transform according to the contract. Different collectors do not handle `null` the same way; in particular, `toMap`/`groupingBy` may reject certain null keys or values. Avoid implicitly treating `null` as a valid value.

**Is the source too large?** Collecting into a `List`/`Map` creates an in-memory result. If the dataset is too large, do not choose collect-to-list only to read everything and discard most elements: consider filtering early, limiting volume, batching, or other resource-controlled consumption streams. Do not create an infinite stream and then call `collect(toList())` without a limit.

**Does the result need to be modified?** Do not infer mutability from `Collectors.toList()`. When the contract requires a specific collection, use `toCollection(factory)`; when you want to protect data from mutation, decide on immutability at the appropriate API boundary.

## 10. Process for Designing a Collector for a Real-World Problem

Suppose a system receives a list of product name strings from an API. Responsibilities should be organized as follows:

1. **Define the source and contract:** can the input contain nulls; does input order matter; are duplicates allowed.
2. **Write independent transformations:** filter invalid data, normalize values, map to domain types. Avoid mutating external collections inside `map`.
3. **Choose the output shape:** if displaying a list, use `toList`; if uniqueness is needed, use `toCollection(LinkedHashSet::new)`; if reporting counts, use `groupingBy(..., counting())`.
4. **Choose a conflict-resolution mechanism:** especially for `toMap`, do not leave duplicate keys unhandled if data may contain duplicates. If order is required, choose the appropriate Map type.
5. **Call one terminal operation per Stream:** verify the element count, order, null/empty-string cases, and result validity.
6. **Use parallel only with good reason:** data size, transformation cost, and performance requirements must prove a benefit; every helper/collector must obey the parallel execution contract.

A sign of good design is that you can **keep the `filter`/`map` chain intact and swap `collect(Collectors.toList())` for `collect(Collectors.joining(", "))`** when output requirements change and element types are compatible.

## 11. Common Mistakes and How to Fix Them

| Mistake | Symptom / Consequence | How to Handle |
| --- | --- | --- |
| Confusing `map` with `collect` | Using `map` to mutate an external list | Keep mappers pure; let the collector build the result |
| Forgetting a terminal operation | Pipeline does not execute as expected | Add an appropriate terminal operation when you actually need the result |
| Reusing a Stream | `IllegalStateException` | Create a new Stream from the source or from the collected result |
| Calling `forEach(list::add)` with `parallelStream` | Data race, unstable results | Use `collect` and an appropriate collector |
| Using `toSet()` while expecting order | Order changes depending on implementation | Use `toCollection(LinkedHashSet::new)` when needed |
| Using `toMap(key, value)` with duplicate keys | `IllegalStateException` | Provide a merge function or verify uniqueness beforehand |
| Assuming `toList()` always returns a mutable ArrayList | Depends on implementation | Use `toCollection(ArrayList::new)` if an ArrayList is required |
| Using `reduce` to mutate a shared container | Violates contract, easily breaks in parallel | Use mutable reduction via `collect` |
| Creating an intermediate list then grouping in a loop | Wastes memory, mixes responsibilities in one code block | Prefer `collect(groupingBy(...))` when appropriate |
| Using a collector when only `count()`/`sum()` is needed | Creates unnecessary intermediate results | Use a simple terminal operation or primitive stream |

## 12. Self-Check Knowledge Quiz

**Question 1.** Does `map` create a result `List` immediately when called?  
**Answer:** No. `map` is an intermediate operation returning a Stream; element traversal is normally triggered by a terminal operation such as `collect`.

**Question 2.** Using the same name-normalization pipeline, how can you produce both a list keeping duplicates and a joined string of names?  
**Answer:** Create **two new Streams** from the same source, using `collect(Collectors.toList())` and `collect(Collectors.joining(", "))` respectively.

**Question 3.** When is `Collectors.toCollection(LinkedHashSet::new)` more appropriate than `Collectors.toSet()`?  
**Answer:** When you need both deduplication **and** preservation of insertion/encounter order in the result for an ordered source.

**Question 4.** What do the three parameters of `collect(supplier, accumulator, combiner)` do?  
**Answer:** Create a new container, add an element to a container, and merge partial containers.

**Question 5.** Given the words `["an", "ba", "an"]`, why does `Collectors.toMap(Function.identity(), s -> 1)` throw an error?  
**Answer:** The key `"an"` is duplicated; the two-argument overload has no merge function. A conflict policy such as `Integer::sum` is required if you want to count.

**Question 6.** Why is `parallelStream().forEach(externalArrayList::add)` not a safe way to collect results?  
**Answer:** Multiple threads write concurrently to the same unprotected `ArrayList`; use `collect` so the framework manages the accumulation state.

## Standard References (Currently Applicable APIs)

- [Java SE 8 — Stream](https://docs.oracle.com/javase/8/docs/api/java/util/stream/Stream.html): terminal operations `collect`, `reduce`, `count`, and intermediate operations.
- [Java SE 8 — Collector](https://docs.oracle.com/javase/8/docs/api/java/util/stream/Collector.html): contracts for supplier, accumulator, combiner, finisher, and characteristics.
- [Java SE 8 — Collectors](https://docs.oracle.com/javase/8/docs/api/java/util/stream/Collectors.html): `toList`, `toCollection`, `joining`, `toMap`, `groupingBy`, `counting`.
- [Java SE 8 — java.util.stream package](https://docs.oracle.com/javase/8/docs/api/java/util/stream/package-summary.html): pipeline rules, laziness, and side effects.

**Key takeaway:** the pipeline defines **how elements are selected and transformed**; `collect` defines **what result they are accumulated into**. Moving accumulation responsibility to the terminal operation makes code clearer, reduces shared state, and makes it easier to choose an output matching the contract.
