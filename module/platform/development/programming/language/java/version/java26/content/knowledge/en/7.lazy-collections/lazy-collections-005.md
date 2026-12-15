# Distinguishing lazy element creation from Stream pipelines

Lazy collections and Streams can both defer work until data is requested, yet they solve two different problems. A lazy collection holds a fixed-structure collection and computes each element, value, or membership state on first access; successful results are stored for reuse. A Stream defers iterating the source and executing transformation steps until a terminal operation runs; the pipeline is not a storage location or cache for transformed results.

In Java 26, `List.ofLazy` and `Map.ofLazy` were introduced as preview APIs. Java 27 continues Lazy Constants in preview and adds `Set.ofLazy`. The Stream API has been an official API since Java 8. These two approaches can be combined: a Stream can read from a lazy collection, so traversal and transformations are deferred while the collection's elements are still cached after their first computation.

## Learning objectives

After this lesson, you will be able to:

- Distinguish lazy initialization of collection elements from the laziness of a Stream pipeline.
- Explain when the computing function runs and whether results are retained.
- Choose `List.ofLazy`, `Map.ofLazy`, `Set.ofLazy`, or Stream based on data shape and computation lifecycle.
- Combine lazy collections with Streams without confusing element caching with pipeline result caching.
- Recognize operations that can trigger multiple computations, short-circuit limitations, and error-handling behavior.
- Enable preview on the right JDK for lazy collections and avoid exposing preview APIs in production contracts.

## 1. Two different meanings of "lazy"

**A lazy collection** defers creating the content of a position or key. For example, `List.ofLazy(100, factory)` creates a list of size 100 up front, without needing to create 100 objects yet. When `get(17)` is called, the factory computes the element at index 17. That result is retained; calling `get(17)` again returns the already-created value.

**A Stream pipeline** defers executing operations such as `filter`, `map`, and `flatMap`. When intermediate operations are called, the program only describes the pipeline. Reading source elements and running processing steps begin when a terminal operation such as `toList`, `count`, `reduce`, `findFirst`, or `forEach` is invoked. A Stream does not automatically store mapped results for reuse in a subsequent run.

| Criterion | Lazy collection | Stream pipeline |
|---|---|---|
| Role | Provides a collection whose structure is fixed and whose contents are computed on demand | Describes a data traversal and transformation process |
| When computed | When the corresponding position, key, or membership is accessed | When the pipeline is triggered by a terminal operation and needs elements |
| Result storage | Caches successful results per index/key/candidate | Does not cache pipeline transformation results |
| Reuse | Can re-access the same computed element | A pipeline can be consumed only once; running again requires creating a new Stream |
| Size | Set of indexes, keys, or candidates fixed at creation | Can be finite or infinite |
| Short-circuit | Only accessed elements need computation; iteration operations may access many elements | `findFirst`, `anyMatch`, `limit`, and similar operations can terminate the pipeline early |
| API status in lesson | `ofLazy` remains preview in Java 27 | Stream is an official API |

Do not pick one over the other merely because both are lazy. Determine whether you need to store element results for reuse or describe a one-pass data processing operation.

## 2. Lazy List: computing per index and retaining results

`List.ofLazy(int size, IntFunction<? extends E> computingFunction)` creates an unmodifiable list with a fixed size. The computing function accepts the index and is invoked only when the element at that index is accessed for the first time.

```java
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;

record Rule(int id, boolean enabled) {}

public class LazyListDemo {
    private static final AtomicInteger CREATED = new AtomicInteger();

    private static final List<Rule> RULES = List.ofLazy(4, index -> {
        CREATED.incrementAndGet();
        return new Rule(index, index % 2 == 0);
    });

    public static void main(String[] args) {
        System.out.println("Created: " + CREATED.get()); // 0

        Rule third = RULES.get(2);
        System.out.println(third);                       // Rule[id=2, enabled=true]
        System.out.println("Created: " + CREATED.get()); // 1

        Rule sameThird = RULES.get(2);
        System.out.println(third == sameThird);          // true
        System.out.println("Created: " + CREATED.get()); // 1

        RULES.get(0);
        System.out.println("Created: " + CREATED.get()); // 2
    }
}
```

Each index has its own initialization state. Reading index 2 does not force the list to create indexes 0, 1, or 3. Once index 2 is created successfully, subsequent reads reuse the same object. `CREATED` is merely a demonstration counter to observe the factory; do not put counters or similar side effects into real element-computing logic.

Key characteristics to remember:

- The list size is known at creation time; `size()` does not require creating elements.
- The list does not allow adding, removing, or replacing elements; it is unmodifiable.
- `null` elements are disallowed.
- In Java 27, the computing function is invoked at most once per index, even under concurrent multi-threaded access. Threads contending on an index currently being computed wait for the result.
- In Java 27, if the factory throws an unchecked exception or returns `null`, the index transitions to an error state; subsequent accesses do not re-invoke the factory to retry.
- `subList()` and `reversed()` remain lazy views.

Operations that read contents—such as iterating the list, `contains`, `equals`, `hashCode`, or `toString`—can trigger initialization of one or more indexes. Consequently, logging the whole list or passing it into comparisons can incur costs that were not previously needed.

## 3. Lazy Map: fixed keys, values computed on demand

`Map.ofLazy(Set<? extends K> keys, Function<? super K, ? extends V> computingFunction)` accepts a fixed set of valid keys up front. A key's value is computed only on first access, such as via `get(key)`. In Java 27, the computing function is invoked at most once per key.

```java
import java.util.Map;
import java.util.Set;
import java.util.regex.Pattern;

public class LazyMapDemo {
    private static final Map<String, Pattern> VALIDATORS = Map.ofLazy(
            Set.of("EMAIL", "ORDER_ID", "INVOICE_ID"),
            key -> switch (key) {
                case "EMAIL" -> Pattern.compile(
                        "^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\\.[A-Za-z]{2,}$");
                case "ORDER_ID" -> Pattern.compile("ORD-[0-9]{6}");
                case "INVOICE_ID" -> Pattern.compile("INV-[0-9]{6}");
                default -> throw new IllegalArgumentException("Unknown key: " + key);
            });

    public static boolean validate(String type, String value) {
        Pattern validator = VALIDATORS.get(type);
        return validator != null && validator.matcher(value).matches();
    }
}
```

Creating the map defines only three keys; the `Pattern` instances are not compiled until the corresponding value is retrieved. The first `get("EMAIL")` compiles the email pattern; subsequent calls reuse the existing pattern. `get("UNKNOWN")` returns `null` per the Map contract because the key is not in the declared set; the computing function is not invoked for that key.

`keySet()` needs only the known keys, whereas values in `values()` and `entrySet()` remain lazily computed when accessed. Iterating the entire `entrySet`, calling `values`, or invoking `equals`, `hashCode`, or `toString` can trigger initialization of many or all values. The Map does not allow structural modifications or `null` keys/values.

The input key set is used as the key domain at map creation time. If the original key set is modified afterward, the lazy map does not automatically update. The key set must have an equivalence rule consistent with `equals`; do not use a `Set` with a conflicting comparator or equality semantics.

## 4. Lazy Set: computing membership status per candidate

`Set.ofLazy(Set<? extends E> elementCandidates, Predicate<? super E> computingFunction)` works differently from a list and map. It takes a finite set of candidates, then determines which candidates actually belong to the set by invoking the predicate when membership is queried for the first time.

```java
import java.util.EnumSet;
import java.util.Set;

enum Feature {
    AUDIT_LOG,
    BETA_REPORT,
    FAST_EXPORT
}

public class LazySetDemo {
    private static final Set<Feature> ENABLED = Set.ofLazy(
            EnumSet.allOf(Feature.class),
            LazySetDemo::isEnabled);

    private static boolean isEnabled(Feature feature) {
        // Illustrative example; applications can read loaded configuration.
        return switch (feature) {
            case AUDIT_LOG -> true;
            case BETA_REPORT -> false;
            case FAST_EXPORT -> true;
        };
    }

    public static void main(String[] args) {
        System.out.println(ENABLED.contains(Feature.AUDIT_LOG));  // true
        System.out.println(ENABLED.contains(Feature.BETA_REPORT)); // false
    }
}
```

When `contains(AUDIT_LOG)` is called, the predicate runs and the `true` result is stored. For `BETA_REPORT`, the predicate runs and the `false` result is also stored. A candidate that has already been evaluated does not need to run the predicate again. A candidate absent from the input set is never in the lazy set and does not trigger the predicate.

This Set is unmodifiable. The candidate set is fixed at creation time; modifying the source set afterward does not alter the lazy set. Operations that require knowing all actual members—such as iterating the set, determining its size, or comparing sets—may need to evaluate many or all candidates. `equals`, `hashCode`, and `toString` can also trigger membership evaluation.

Do not confuse `Set.ofLazy` with a general-purpose predicate over an unbounded value domain. For example, if the input candidates are the enums in `EnumSet.allOf(Feature.class)`, the predicate is only queried for those enum constants; any object outside the candidate domain is never added to the set.

## 5. Stream pipeline: deferring processing, not caching results

A Stream is not a collection. It does not store a list of computed results; it passes elements from a source through a sequence of processing steps. Intermediate operations such as `filter`, `map`, `flatMap`, `distinct`, and `sorted` create a new pipeline without starting data traversal yet. Only a terminal operation triggers processing.

```java
import java.util.List;

record Product(String name, int price, boolean available) {}

static List<String> availableProductNames(List<Product> products) {
    return products.stream()
            .filter(Product::available)
            .map(Product::name)
            .toList();
}
```

When calling `products.stream().filter(...).map(...)`, no element has necessarily been traversed yet. `toList()` triggers the pipeline, filters available products, maps them to names, and creates the result list. This result list stores the produced names; it is the output collection of the terminal operation, not the Stream pipeline caching itself.

A Stream can be consumed only once:

```java
var pipeline = products.stream()
        .filter(Product::available)
        .map(Product::name);

var first = pipeline.findFirst();

// Cannot call pipeline.toList() again: the stream has already been consumed.
```

To run the processing again, create a new Stream from the source:

```java
var firstRun = products.stream()
        .filter(Product::available)
        .map(Product::name)
        .toList();

var secondRun = products.stream()
        .filter(Product::available)
        .map(Product::name)
        .toList();
```

The second run traverses the source and executes the filter and map operations again. If the source is a regular collection, existing elements are still read; if the mapping function creates objects or performs an expensive calculation, that computation runs again too. The Stream does not retain mapped results from the first run.

## 6. Combining lazy collections with Streams

Both mechanisms can operate in the same processing flow. The lazy collection decides when source elements are created and retained; the Stream decides when elements are traversed and which transformations are applied.

```java
import java.util.List;

record Rule(int id, boolean enabled) {
    String normalizedName() {
        return "RULE-" + id;
    }
}

static final List<Rule> RULES = List.ofLazy(
        5,
        index -> loadRule(index));

static List<String> enabledRuleNames() {
    return RULES.stream()
            .filter(Rule::enabled)
            .map(Rule::normalizedName)
            .toList();
}

static Rule loadRule(int index) {
    // Replace with loading configuration or building rules from fixed data.
    return new Rule(index, index % 2 == 0);
}
```

On the first call to `enabledRuleNames()`, the Stream begins traversing `RULES`. As the iterator requests each index, the lazy list calls `loadRule(index)`. Each created rule is retained at its corresponding index. If `enabledRuleNames()` is called again, the new Stream filters and maps again; `loadRule` does not need to re-run for already-initialized indexes, while `normalizedName()` is still called again in the new pipeline.

Short-circuiting also affects how many lazy elements get created:

```java
var firstEnabled = RULES.stream()
        .filter(Rule::enabled)
        .findFirst();
```

`findFirst()` stops once it finds the first matching rule. The lazy list only needs to create the indexes traversed up to that point. Later indexes may still remain uninitialized. If a subsequent pipeline needs to traverse the entire list, those remaining indexes will be created then.

You can picture the two layers as follows:

```text
List.ofLazy / Map.ofLazy / Set.ofLazy
        │
        │ element, key, or membership access
        ▼
Value or status computed and cached per slot
        │
        │ Stream source reads elements when terminal operation needs them
        ▼
filter → map → flatMap → reduce / findFirst / toList
        │
        ▼
Terminal operation result
```

A lazy collection's cache is not a pipeline cache. If you need to store transformed results for reuse, collect them into a collection or cache them explicitly after evaluating memory and lifecycle requirements.

## 7. Short-circuiting is not the same as caching

A Stream can avoid processing unnecessary elements. `findFirst`, `findAny`, `anyMatch`, `allMatch`, `noneMatch`, `limit`, and `takeWhile` can stop early depending on results and source characteristics. This optimizes the amount of work within a single traversal.

Example:

```java
boolean hasExpensiveProduct = products.stream()
        .filter(Product::available)
        .anyMatch(product -> product.price() > 1_000_000);
```

If the first matching product is found, `anyMatch` can finish without traversing the entire source. If a new Stream runs on the same source, the pipeline executes again; the Stream does not remember which products were inspected in the previous run.

With a lazy list, elements created during the first traversal remain in the list and are reused in subsequent runs. Unaccessed elements remain uncreated. That is the key distinction between Stream short-circuiting and per-index memoization in a lazy collection.

## 8. Do not use side effects in Streams to measure computation counts

Do not rely on side effects in `map`, `filter`, or `peek` to conclude how many times a pipeline ran. Stream implementations are allowed to optimize and elide certain stages if doing so does not change the result of the terminal operation. For instance, counting elements on a sized source may skip running a mapper solely to determine element count.

If you want to observe lazy element creation, measure inside the lazy collection's computing function in an isolated test example. To measure pipeline cost, use an appropriate benchmark or instrumentation; do not turn data-processing lambdas into places that update shared state. With parallel streams, behavioral parameters must be non-interfering with the source and generally stateless; sharing mutable state can cause race conditions or contention.

## 9. Comparing usage by problem type

| Need | Consider | Reason |
|---|---|---|
| List with fixed index count, each object expensive to create and potentially re-accessed | `List.ofLazy` | Creates by index and caches successful results |
| Known key set, each value computed when read | `Map.ofLazy` | Keys available up front, value computed at most once per key |
| Finite candidate set, membership status evaluated when queried | `Set.ofLazy` | Caches both `true` and `false` membership results |
| Filtering, transforming, aggregating, or finding the first element | Stream | Pipeline describes processing and can short-circuit |
| Infinite or continuously generated data source | Stream | Streams can represent infinite sources; lazy collections have fixed finite index/key/candidate domains |
| Reusing transformed results many times | Collect Stream results into a collection or separate cache | Stream pipelines do not store map/filter results |
| Data depending on external state that changes across queries | Stream or cache mechanism with refresh | Lazy collections keep computed results and do not auto-refresh |

Do not choose a lazy collection merely because the factory name contains `Lazy`. If all elements will be accessed immediately anyway, the overhead of tracking lazy state may bring no benefit. Likewise, do not create a Stream just to replace a collection needing random access and repeated reuse.

## 10. Errors and limitations of lazy collections in Java 27

`List.ofLazy`, `Map.ofLazy`, and `Set.ofLazy` can all put a position/key/candidate into an error state when the computing function fails:

- If the computing function throws an unchecked exception, the first access receives `NoSuchElementException` with the original exception as its cause.
- Subsequent accesses to the same index/key/candidate continue to receive `NoSuchElementException`; the computing function is not invoked again.
- If the function returns `null` in a lazy list or lazy map, the API does not store `null`; access fails with `NullPointerException` as the cause.
- A lazy collection is not a cache with retries, expiration, eviction, or refresh.

Other limitations:

- The collection is unmodifiable, while objects stored inside may be mutable.
- List and map do not allow `null` elements/values; set does not accept `null` candidates.
- A lazy collection retains the computing function at least while uncomputed elements remain; watch out for references captured by the lambda.
- Lazy collections in this preview API do not support serialization.
- Operations such as `toString`, `hashCode`, `equals`, and iterating the collection can trigger computation of elements or values not yet needed on the main path.
- For `Set.ofLazy`, the input candidate set must have equality semantics consistent with `equals`.

Streams also have their own limitations: pipelines are one-shot, do not store elements, and some stateful stages like `sorted` or `distinct` may need to buffer or process most of the source before producing results. Thus, Streams are not automatically low-memory in every pipeline.

## 11. Preview status and JDK configuration

The lazy collection factories in this lesson are preview APIs:

| API | First JDK | JEP | Status in Java 27 |
|---|---:|---|---|
| `List.ofLazy(int, IntFunction)` | 26 | JEP 526 — Lazy Constants, 2nd preview | Preview |
| `Map.ofLazy(Set, Function)` | 26 | JEP 526 — Lazy Constants, 2nd preview | Preview |
| `Set.ofLazy(Set, Predicate)` | 27 | JEP 531 — Lazy Constants, 3rd preview | Preview |

The Stream API is an official API; `--enable-preview` is not required to use `stream()`, `filter`, `map`, `findFirst`, or `toList`. Only the lazy collection factories above require enabling preview.

With JDK 26, examples using `List.ofLazy` and `Map.ofLazy` require the Java 26 compiler and runtime:

```bash
javac --release 26 --enable-preview -Xlint:preview LazyCollectionDemo.java
java --enable-preview LazyCollectionDemo
```

With JDK 27, examples adding `Set.ofLazy` require the Java 27 compiler and runtime:

```bash
javac --release 27 --enable-preview -Xlint:preview LazyCollectionDemo.java
java --enable-preview LazyCollectionDemo
```

You cannot use JDK 27 to enable JDK 26 preview features merely by setting `--release 26`; `--enable-preview` only enables preview features of the JDK version running the compiler. Preview features may change or be removed in future releases. Do not rely on these factories in production APIs needing stable Java SE compatibility until they become final.

The error-state rules described earlier reflect Java 27 preview behavior. In the Java 26 preview, if the computing function throws an exception, the exception is propagated to the caller and no value is recorded; a subsequent access can retry the computation. When comparing behavior between the two JDKs, check the exact API documentation of the release you are running.

## 12. Hands-on exercise

A service has 5 order-validation rule sets. Creating each rule set is expensive, yet in any single request only some rule sets are needed. The service then filters enabled rules and extracts their normalized names.

**Requirements:**

1. Create a `List<Rule>` using `List.ofLazy(5, ...)`, creating one rule per index.
2. Call `get(3)` twice and explain why the factory runs only once for index 3.
3. Create a Stream from the list, filter enabled rules, map to names, and collect with `toList()`.
4. Call the result-producing method twice; distinguish the number of Rule creations from the number of times the filter/map pipeline executes.
5. Use `findFirst()` to locate the first matching rule and identify which indexes may remain uninitialized.
6. Create a `Map.ofLazy` for a rule-type key set and a `Set.ofLazy` for a feature candidate set; compare computing values with computing membership.
7. Test a computing function that throws an unchecked exception and explain why subsequent accesses do not auto-retry.
8. Compile with JDK 27 using `--enable-preview`; identify which Stream parts do not require the preview flag.

**Expected outcomes:**

- Each index of the lazy list creates a Rule only once after successful access.
- Each call to the result-producing method uses a new Stream pipeline; filter/map operations execute again when the terminal operation needs them.
- `findFirst()` can stop before reaching later indexes.
- Lazy map caches values by key; lazy set caches membership state by candidate.
- Learners can state that lazy collections store element results, whereas Streams defer traversal and transformation operations.
- Learners can distinguish the Lazy Constants preview APIs from the official Stream API.

## References

- [JEP 526: Lazy Constants (Second Preview)](https://openjdk.org/jeps/526): added `List.ofLazy` and `Map.ofLazy` in Java 26.
- [JEP 531: Lazy Constants (Third Preview)](https://openjdk.org/jeps/531): continued preview in Java 27 and added `Set.ofLazy`.
- [List — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/List.html): `List.ofLazy` contract, per-index caching, error handling, and lazy views.
- [Map — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Map.html): `Map.ofLazy` contract, fixed keys, and values computed on access.
- [Set — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Set.html): `Set.ofLazy` contract and membership state caching.
- [Package java.util.stream — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/package-summary.html): sources, intermediate/terminal operations, laziness, short-circuiting, and one-shot Stream consumption.
- [Stream — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Stream.html): contracts of operations on Stream pipelines.
