# Mutability, Ordering, and Contracts of Collected Results

In the Java Stream API, two pipelines can process **the same dataset** and emit identical elements, yet **the contracts of their results** differ: does the list allow `add`? Do elements keep source order? Does the Map return keys in a fixed order? Will the result still change if input data is mutated? And are the behaviors just observed in one JDK release actually guaranteed by the API?

This lesson belongs to the **Collector** chapter in the **`FUNCTIONAL_PROGRAMMING`** module. We use functional programming thinking to separate **data computation** from **mutation permissions**, while understanding why immutability, pure functions, and composition are valuable when designing reports, APIs, or parallel pipelines. The goal is not memorizing collector names, but **choosing collectors according to the contract you intend to publish**.

After this lesson, you can:

- Distinguish **collection structural mutability**, **independent snapshots**, **element immutability**, and **multi-threaded safety**.
- Compare `Stream.toList()`, `Collectors.toList()`, `toCollection`, `toSet`, and unmodifiable collectors.
- Determine when encounter order is preserved and when `Map`/`Set` iteration order **is not guaranteed**.
- Design `Map<K, List<V>>` results with explicitly stated **ordering, uniqueness, and mutability**.
- Handle duplicate keys, `null` values, parallel collectors, and mutable state without relying on accidental behavior.
- Build a Java 17 report with transparent output contracts, along with tests verifying those commitments.

## 1. Three Independent Questions About Collected Results

Suppose a list of names is processed through a Stream:

```java
List<String> names = List.of("Lan", "An", "Minh");

List<String> result = names.stream()
        .filter(name -> name.length() >= 3)
        .toList();
```

To understand the result, ask three separate questions:

1. **Can the collection be modified?** For example, is `result.add("Bình")` valid?
2. **How is element order defined?** Does `Lan` precede `Minh` by encounter order or purely by chance?
3. **What does the API contract say?** If the JDK currently returns a specific list class, does that let you rely on its class name, serializability, or object identity?

A fourth dimension often appears when data holds mutable objects: **can the elements inside be modified?** A list disallowing `add` can still hold a `StringBuilder` mutated from elsewhere.

| Concept | Question to answer | Example |
| --- | --- | --- |
| **Container mutability** | May elements be added/removed/replaced? | `List.add`, `List.set` |
| **Encounter order** | What is the logical order of elements in the Stream? | `List.of("A","B")` has A then B |
| **Iteration order** | In what order does `Map`/`Set` iterate? | `TreeMap` by key comparator |
| **Snapshot/aliasing** | If the source changes, does the result change too? | `unmodifiableList(source)` is a view |
| **Deep immutability** | Can element objects be mutated via other references? | `List<StringBuilder>` |
| **Thread-safety** | Can multiple threads access/mutate safely? | `ArrayList` is not self-synchronizing |

**These axes do not substitute for one another.** A `TreeMap` has sorted keys yet remains mutable by default. An unmodifiable list can still hold mutable element objects. A `ConcurrentHashMap` supports concurrent access yet lacks alphabetical key iteration order.

## 2. `Stream.toList()` vs. `Collectors.toList()`: Same Name, Different Contracts

Two common forms:

```java
import java.util.List;
import java.util.stream.Collectors;

List<String> source = List.of("  Java  ", "  FP  ");

List<String> a = source.stream()
        .map(String::strip)
        .toList();

List<String> b = source.stream()
        .map(String::strip)
        .collect(Collectors.toList());

System.out.println(a); // [Java, FP]
System.out.println(b); // [Java, FP]
```

Both produce `List<String>` with elements in this source's encounter order. Yet **their contracts must not be equated**:

| Feature | `Stream.toList()` (Java 16+) | `Collectors.toList()` |
| --- | --- | --- |
| Usage | **Terminal method** on `Stream` | **Collector** passed to `collect` |
| Element order | Follows encounter order, **if Stream is ordered** | Collects in encounter order for ordered Streams |
| Modifiable result? | **No**; mutator operations throw `UnsupportedOperationException` | **No guarantee** on mutability |
| Specific list class | Not promised | Not promised |
| Serializability/thread-safety | Not promised | Not promised |
| Deep-copies mutable elements? | No | No |
| Guarantees a fresh list / stable identity? | Do not rely on identity | Do not rely on identity or implementation class |

**Experimenting with contracted behavior:**

```java
List<Integer> fixed = List.of(1, 2, 3).stream().toList();

// Throws UnsupportedOperationException per contract:
// fixed.add(4);
```

With `Collectors.toList()`, some JDK versions return a mutable `ArrayList`, yet **the API documentation does not promise that**. Therefore, the following is bad design if "mutable" is a requirement:

```java
List<Integer> unspecified = List.of(1, 2, 3)
        .stream()
        .collect(Collectors.toList());

// Do not rely on this always being mutable:
// unspecified.add(4);
```

When a mutable result is needed, **state it directly in the collector**.

## 3. Wanting a Mutable List: `toCollection`

`Collectors.toCollection(Supplier<C>)` lets you request a specific collection type:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Collectors;

ArrayList<String> editable = List.of("Lan", "An")
        .stream()
        .collect(Collectors.toCollection(ArrayList::new));

editable.add("Minh");

System.out.println(editable); // [Lan, An, Minh]
```

Here both result type and intent are crystal clear:

- `ArrayList::new` instructs the collector to create an `ArrayList` accumulation container.
- Elements are added in the encounter order of an ordered `List` source.
- The result is `ArrayList`, supporting structural mutations provided by `ArrayList`.

Another example when wanting a collection preserving insertion order while deduplicating:

```java
import java.util.LinkedHashSet;
import java.util.Set;

Set<String> uniqueInEncounterOrder = List.of("B", "A", "B", "C")
        .stream()
        .collect(Collectors.toCollection(LinkedHashSet::new));

System.out.println(uniqueInEncounterOrder); // [B, A, C]
```

`LinkedHashSet` iterates in insertion order. With an encounter-ordered source, this collection keeps **first-appearance** order of each value, so the second `B` is not inserted again.

**Note:** A mutable collection is not the default goal for every report. If output is read-only, exposing a mutable `ArrayList` to every caller increases the risk of unintended mutations.

## 4. Wanting an Unmodifiable List: Choices and Limits

Two popular tools:

```java
import java.util.List;
import java.util.stream.Collectors;

List<String> a = List.of(" A ", " B ").stream()
        .map(String::strip)
        .toList();

List<String> b = List.of(" A ", " B ").stream()
        .map(String::strip)
        .collect(Collectors.toUnmodifiableList());
```

Both produce lists disallowing structural modification. Yet they differ in **`null` handling** and usage context:

- `Stream.toList()` may contain `null` elements per its contract.
- `Collectors.toUnmodifiableList()` **rejects `null`** and throws `NullPointerException` during collection.
- `toUnmodifiableList()` is a collector, so it can serve as a **downstream collector** inside `groupingBy`, `mapping`, or `filtering`.

```java
import java.util.stream.Stream;

List<String> withNull = Stream.<String>of("A", null).toList();
System.out.println(withNull); // [A, null]

// Throws NullPointerException:
// Stream.<String>of("A", null)
//       .collect(Collectors.toUnmodifiableList());
```

When creating a snapshot from an existing list, `List.copyOf(source)` also returns an unmodifiable list and **rejects null**. It represents a data copy at **element-reference** level, without deep-copying mutable objects.

### 4.1. An Unmodifiable List Does Not Mean Deep Immutability

```java
import java.util.List;

StringBuilder mutableName = new StringBuilder("Lan");

List<StringBuilder> fixedContainer =
        List.of(mutableName).stream().toList();

mutableName.append(" Anh");

System.out.println(fixedContainer.get(0)); // Lan Anh
```

You cannot call `fixedContainer.add(...)`, yet you can still mutate `StringBuilder` via the shared reference.

If you truly want a name snapshot, convert to immutable `String` when collecting:

```java
List<String> snapshots = List.of(mutableName).stream()
        .map(StringBuilder::toString)
        .toList();

mutableName.append("!");

System.out.println(snapshots); // [Lan Anh]
```

**Container mutability**, **element immutability**, and **independent snapshots** are three aspects that must be designed together when an API publishes value-oriented data.

## 5. Unmodifiable View vs. Snapshot

A frequent source of bugs is believing `Collections.unmodifiableList` always creates a copy.

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

List<String> source = new ArrayList<>(List.of("A"));

List<String> view = Collections.unmodifiableList(source);
List<String> snapshot = List.copyOf(source);

source.add("B");

System.out.println(view);     // [A, B]
System.out.println(snapshot); // [A]
```

- `view` only forbids modification **through the view reference**. If someone still holds `source`, mutations through the source show up in the view.
- `snapshot` captures the contents at call time in terms of referenced elements. Subsequent **structural** changes to the source do not affect the snapshot.

If you need an **ordered**, unmodifiable list while controlling the collection class during copying:

```java
List<String> safe = Collections.unmodifiableList(
        new ArrayList<>(source)
);
```

With immutable `String`s and without exposing the newly allocated `ArrayList`, the result is a practical snapshot. With `List<MutableItem>`, mutable elements still require attention.

**Do not equate immutability with thread-safety.** An unmodifiable view can still reflect source data being mutated by multiple threads. Even when a collection snapshot is detached, shared mutable elements can still be mutated concurrently.

## 6. `toSet`: Deduplicating Does Not Mean Ordered

`Collectors.toSet()` is used when the output is a **set of unique elements**, without needing to keep duplicates.

```java
import java.util.Set;
import java.util.stream.Collectors;

Set<String> tags = List.of("java", "fp", "java", "stream")
        .stream()
        .collect(Collectors.toSet());

System.out.println(tags.size()); // 3
```

Never rely on `java, fp, stream` order when iterating `tags`. `toSet()` **does not guarantee** concrete Set class, mutability, thread-safety, or iteration order.

With `toUnmodifiableSet()`:

```java
Set<String> fixedTags = List.of("java", "fp", "java")
        .stream()
        .collect(Collectors.toUnmodifiableSet());

// Disallows adding or removing elements.
System.out.println(fixedTags.contains("fp")); // true
```

This collector rejects `null` elements, yet still **promises no iteration order**. Moreover, an unmodifiable `Set` output does not make mutable objects inside it immutable.

If **insertion order** is needed, use `toCollection(LinkedHashSet::new)`. If **comparison order** is needed, use `toCollection(TreeSet::new)` with an appropriate type or comparator; these two needs differ.

```java
import java.util.LinkedHashSet;
import java.util.TreeSet;

Set<String> firstSeenOrder = List.of("C", "A", "B", "A")
        .stream()
        .collect(Collectors.toCollection(LinkedHashSet::new));
// Iteration: C, A, B

Set<String> alphabetical = List.of("C", "A", "B", "A")
        .stream()
        .collect(Collectors.toCollection(TreeSet::new));
// Iteration: A, B, C
```

**Caution:** `TreeSet` uses a comparator or natural ordering to decide whether two elements are considered duplicates. If the comparator considers two values equal even when `equals` differs, one value may not be added to the set. Ensure comparison rules match business semantics.

## 7. Encounter Order, Iteration Order, and Parallel Processing Order

A source like `List` has **encounter order**. Yet a parallel pipeline may run the `map` callback on element 4 before element 1.

```java
List<Integer> source = List.of(4, 1, 3, 2);

List<Integer> result = source.parallelStream()
        .map(n -> n * 10)
        .toList();

System.out.println(result); // [40, 10, 30, 20]
```

`Stream.toList()` preserves encounter order if the Stream is ordered, **not the completion order of `map`**. Do not insert logging or variable updates into `map` and use log order to infer result order.

For map/set forms, we must distinguish:

```text
Source List encounter order:
    A → B → C

Parallel callback execution order:
    might be C, A, B

Result List order from toList:
    A → B → C

Default Map key order:
    not guaranteed unless specified by the collector
```

Note closely related but distinct tools:

| Tool | Ordering contract |
| --- | --- |
| `sorted(comparator)` | Establishes encounter order per sort criterion |
| `unordered()` | Removes encounter-order requirement; **not a shuffle** |
| `toList()` | Result follows encounter order if present |
| `toSet()` | No guarantee on iteration order |
| Default `toMap(...)` | No guarantee on Map class or key order |
| `forEach(...)` on parallel Stream | No guarantee on action order |
| `forEachOrdered(...)` | Executes action in encounter order if present |

If the goal is simply producing a result list, **never use an external `ArrayList` with `parallelStream().forEach(list::add)`**. That introduces both race conditions and lost order. Using terminal `toList()` or an appropriate collector expresses intent cleanly.

## 8. `toMap`: Duplicate-Key Contract Matters More Than Map Class

A `Map` cannot contain two entries with keys equal under `equals`. Thus when turning a Stream into a Map, you must decide **how to handle duplicate keys**.

Suppose:

```java
record Product(String sku, String category, long priceVnd) {}

List<Product> products = List.of(
        new Product("P1", "BOOK", 100_000),
        new Product("P2", "TECH", 300_000),
        new Product("P3", "BOOK", 150_000)
);
```

When using `sku` as key and SKUs are unique:

```java
Map<String, Product> bySku = products.stream()
        .collect(Collectors.toMap(
                Product::sku,
                product -> product
        ));
```

The contract of `toMap(keyMapper, valueMapper)` promises neither Map class, mutability, thread-safety, nor iteration order. **If the mapper yields two equal keys, the collector throws `IllegalStateException`**.

At that point, key collision cannot be treated as an implementation detail. A **business policy** is needed.

### 8.1. Choosing an Element on Key Collision

When using `category` as key, BOOK appears twice. We can choose the product with **the higher price**, using a clear tie-breaker:

```java
import java.util.Comparator;
import java.util.function.BinaryOperator;

Comparator<Product> byPriceThenSku =
        Comparator.comparingLong(Product::priceVnd)
                  .thenComparing(Product::sku);

BinaryOperator<Product> chooseHigher =
        BinaryOperator.maxBy(byPriceThenSku);

Map<String, Product> highestPricedByCategory =
        products.stream().collect(Collectors.toMap(
                Product::category,
                product -> product,
                chooseHigher
        ));

System.out.println(
        highestPricedByCategory.get("BOOK").sku()
); // P3
```

Here the **merge function** `chooseHigher` states a concrete rule, rather than "keep an arbitrary element". A merge function should have suitable properties when collection is split/merged, especially in a parallel stream. Picking the maximum price under a consistent comparator is far easier to reason about than a callback relying on an external counter.

If the intent is keeping **the first-arriving element** of an encounter-ordered Stream, `(existing, incoming) -> existing` can be used when ordering guarantees are well understood. Still, that choice is **unsuitable when the source is unordered** or when business logic needs an order-independent rule. For critical data, favor explicit selection criteria such as timestamps or priorities.

### 8.2. Choosing Map Type and Key Order

The four-argument overload of `toMap` accepts a `mapFactory`:

```java
import java.util.LinkedHashMap;
import java.util.Map;

Map<String, Product> inInsertionOrder =
        products.stream().collect(Collectors.toMap(
                Product::sku,
                product -> product,
                (oldValue, newValue) -> oldValue,
                LinkedHashMap::new
        ));

System.out.println(inInsertionOrder.keySet());
// [P1, P2, P3] in the ordered sequential pipeline example
```

`LinkedHashMap` keeps key insertion order. For alphabetical key iteration, `TreeMap::new` can be used. Understand also that **key ordering says nothing about Map mutability**: those containers remain mutable by default.

**Distinction:** `toMap` is not `groupingBy`. If one key has multiple elements and the goal is retaining **all**, use `groupingBy` with a list or downstream collector; never accidentally drop data using a keep-first/keep-last merge function.

## 9. `toUnmodifiableMap` and Null Policy

`Collectors.toUnmodifiableMap` produces an **unmodifiable** `Map`:

```java
Map<String, Long> pricesBySku = products.stream()
        .collect(Collectors.toUnmodifiableMap(
                Product::sku,
                Product::priceVnd
        ));

System.out.println(pricesBySku.get("P1")); // 100000
```

Points to remember:

- The two-argument overload throws `IllegalStateException` on **duplicate keys**.
- The collector rejects **null keys or null values**.
- Makes no guarantee of key iteration order following source encounter order.
- Mutable values, if used instead of `Long`, can still change internal state.
- An unmodifiable Map does not mean every object it references is deeply immutable.

If duplicate keys need a merge policy, an overload accepting a merge function exists. When a **specific key order** is required, `toUnmodifiableMap` provides no `mapFactory`; build an ordered Map with `toMap(..., mapFactory)` and then **copy and wrap safely** at the boundary being published.

### 9.1. Null Across Collection APIs

Different tools have different null policies:

| Tool | Relevant `null` policy |
| --- | --- |
| `Stream.toList()` | Can contain null elements |
| `Collectors.toUnmodifiableList()` | Rejects null elements |
| `List.copyOf(source)` | Rejects null elements |
| `Collectors.toUnmodifiableSet()` | Rejects null elements |
| `Collectors.toUnmodifiableMap(...)` | Rejects null keys or values |
| `Map.copyOf(source)` | Rejects null keys or values |
| `Collectors.groupingBy(classifier, ...)` | Classifier returning null is rejected |

Do not build a data contract relying on another collector "happening to permit null". When null carries business meaning, clarify how **missing data** is represented before collection, e.g., using a dedicated key type or intentionally filtering elements.

## 10. `groupingBy`: Key Order and Value Properties Are Two Separate Contracts

`Collectors.groupingBy` typically builds `Map<K, List<T>>`:

```java
Map<String, List<Product>> byCategory = products.stream()
        .collect(Collectors.groupingBy(Product::category));
```

Here:

- Keys are categories, determined by `Product::category`.
- Default values are lists of products in each group.
- Specific Map class, mutability, and thread-safety **are not guaranteed**.
- Key iteration order **is not guaranteed** by the default overload.
- Default downstream semantically corresponds to `Collectors.toList()`, **making no mutability promise** on lists.

Therefore, an API returning `Map<String, List<Product>>` does not imply "keys are sorted", "values are mutable", or "all data is immutable".

### 10.1. Choosing Key Order via mapFactory

```java
import java.util.TreeMap;

Map<String, List<Product>> sortedCategories =
        products.stream()
                .collect(Collectors.groupingBy(
                        Product::category,
                        TreeMap::new,
                        Collectors.toList()
                ));

System.out.println(sortedCategories.keySet());
// [BOOK, TECH]
```

This ordering comes from **`TreeMap`**, not from `groupingBy`'s default.

If first-seen order on a sequential source is needed, `LinkedHashMap::new` can fit; if alphabetical, `TreeMap::new` usually expresses the rule more explicitly.

### 10.2. Downstream Determines Each Group's Value

You do not have to store `List<Product>`:

```java
Map<String, Long> counts = products.stream()
        .collect(Collectors.groupingBy(
                Product::category,
                TreeMap::new,
                Collectors.counting()
        ));
```

You can combine a classifier with a downstream to produce counts, total amounts, ID lists, or per-group reports. When the API requires unmodifiable values, use downstream `toUnmodifiableList` or `collectingAndThen(..., List::copyOf)` **if elements are non-null**.

Even so, group keys and values must be evaluated separately. **Unmodifiable values do not automatically make the outer Map immutable.**

## 11. How to Build a Grouped Map That Is Both Ordered and Unmodifiable

Suppose a report requires:

1. **Category keys in alphabetical order**.
2. **Product SKUs within each group in lexicographical order**.
3. **Callers cannot mutate the Map or the SKU lists**.
4. SKUs are immutable `String`s.

We can express the requirements at both levels:

```java
import java.util.Collections;
import java.util.Comparator;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.stream.Collectors;

Map<String, List<String>> mutableOuter = products.stream()
        .collect(Collectors.groupingBy(
                Product::category,
                TreeMap::new,
                Collectors.collectingAndThen(
                        Collectors.mapping(
                                Product::sku,
                                Collectors.toList()
                        ),
                        ids -> ids.stream()
                                  .sorted()
                                  .toList()
                )
        ));

Map<String, List<String>> published =
        Collections.unmodifiableMap(new TreeMap<>(mutableOuter));
```

Why must both layers be addressed?

- `TreeMap::new` on the outer collector creates keys in `String` natural order.
- Downstream `mapping` extracts SKUs, and finisher `sorted().toList()` builds a sorted **unmodifiable** list.
- `new TreeMap<>(mutableOuter)` creates a private Map copy; `Collections.unmodifiableMap` blocks modifying the Map via the published reference.
- `String` values are immutable; lists are unmodifiable, so returning this Map safely publishes a snapshot of the sample data.

**Why not just call `Map.copyOf(mutableOuter)`?** It creates an unmodifiable Map, yet **does not guarantee iteration order** matching `TreeMap`. When key order is part of the report contract, keeping a `TreeMap` and wrapping a copy is clearer.

**Why not just call `Collections.unmodifiableMap(mutableOuter)`?** That view prevents mutations through itself, yet if `mutableOuter` were retained elsewhere and modified after publishing, the view would reflect those changes. Copying at the boundary clarifies ownership.

## 12. Complete Java 17 Example: Publishing Reports with Explicit Contracts

The program below uses the same product data and produces both a **mutable working list for further edits** and a **read-only report** for external callers.

Report requirements:

- Category keys ascending alphabetically.
- Each category holds ascending `sku` codes.
- `put`, `remove`, or `add` on published structures are rejected.
- Built from value records holding `String` and `long`, with no mutable fields.

Save as `CollectorResultContractsDemo.java` and run on Java 17+:

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.stream.Collectors;

public class CollectorResultContractsDemo {

    record Product(String sku, String category, long priceVnd) {}

    static Map<String, List<String>> publicCatalog(
            List<Product> source
    ) {
        Map<String, List<String>> groups = source.stream()
                .collect(Collectors.groupingBy(
                        Product::category,
                        TreeMap::new,
                        Collectors.collectingAndThen(
                                Collectors.mapping(
                                        Product::sku,
                                        Collectors.toList()
                                ),
                                ids -> ids.stream()
                                          .sorted()
                                          .toList()
                        )
                ));

        // Copy the ordered Map, then publish only an unmodifiable view.
        return Collections.unmodifiableMap(new TreeMap<>(groups));
    }

    public static void main(String[] args) {
        List<Product> products = List.of(
                new Product("P3", "BOOK", 150_000),
                new Product("P1", "TECH", 300_000),
                new Product("P2", "BOOK", 100_000)
        );

        ArrayList<String> workingIds = products.stream()
                .map(Product::sku)
                .collect(Collectors.toCollection(ArrayList::new));

        workingIds.add("DRAFT"); // Valid: mutable working list.

        Map<String, List<String>> catalog =
                publicCatalog(products);

        System.out.println(workingIds);
        // [P3, P1, P2, DRAFT]

        System.out.println(catalog);
        // {BOOK=[P2, P3], TECH=[P1]}

        // The following operations are all rejected:
        // catalog.put("FOOD", List.of("P4"));
        // catalog.get("BOOK").add("P5");
    }
}
```

### 12.1. How Is the Published Contract Enforced?

| Requirement | Decision in code | Scope of guarantee |
| --- | --- | --- |
| Alphabetical keys | `TreeMap` | Key iteration follows `String` natural ordering |
| Alphabetical SKUs | `sorted().toList()` | Ordered and unmodifiable list |
| Unmodifiable Map | `Collections.unmodifiableMap(new TreeMap<>(groups))` | No edits via published reference; backing Map not exposed |
| No shared mutable elements | `Product` is a record holding only `String` and `long` | This data model has no mutable components |
| Mutable working list | `toCollection(ArrayList::new)` | Supports `add`/`remove` per `ArrayList` API |

In a real API, you could return `SortedMap<String, List<String>>` to make the "ordered keys" contract explicit in the signature. `Collections.unmodifiableSortedMap(new TreeMap<>(groups))` fits well there. Choose return types based on caller needs rather than exposing every capability of the internal structure.

**Example limitations:** The default record constructor does not validate `null`, duplicate SKUs, negative prices, or category–product relationships. Those invariants must be validated at data-entry boundaries in real applications. `sorted()` on `null` elements can throw, and `toList()` does not validate product codes.

## 13. What Do `Collector.Characteristics` Mean?

A `Collector` describes how to create accumulators, accept elements, merge partial results, and finalize output. Some collectors also declare characteristics such as:

| Characteristic | Primary meaning | What **cannot** be inferred |
| --- | --- | --- |
| `CONCURRENT` | Accumulator may be called concurrently on the same result container per collector conditions | Does not mean all element objects are automatically thread-safe |
| `UNORDERED` | Collection is not obligated to preserve encounter order | Does not mean data was randomly shuffled |
| `IDENTITY_FINISH` | Finisher step can be treated as identity by contract | Does not mean result is immutable or thread-safe |

These flags are **contracts about how collection proceeds**, not a check for whether the result permits `add`.

Example:

```java
var collector = Collectors.toList();
System.out.println(collector.characteristics());
```

Characteristics help explain execution strategies, yet **do not** infer "`IDENTITY_FINISH` means List is mutable" or "`CONCURRENT` means every List inside the Map is thread-safe for the application".

### 13.1. `groupingByConcurrent` Differs from `groupingBy`

`groupingByConcurrent` is designed for concurrent grouping and is normally an **unordered** collector:

```java
import java.util.concurrent.ConcurrentMap;

ConcurrentMap<String, Long> concurrentCounts =
        products.parallelStream()
                .collect(Collectors.groupingByConcurrent(
                        Product::category,
                        Collectors.counting()
                ));
```

It promises no key iteration order and is unsuitable if results must preserve encounter order of elements inside group lists. Even though it returns a `ConcurrentMap`, you still must design post-collection update policies and account for mutability of **each value**.

**Do not confuse "collector safely manages accumulation" with "mutable variable outside pipeline is safe".** The following fails in parallel:

```java
List<String> result = new ArrayList<>();

// Unsafe; multiple callbacks mutate ArrayList concurrently.
// products.parallelStream()
//         .forEach(product -> result.add(product.sku()));
```

The right way to **collect a list** is letting the terminal operation/collector manage the result:

```java
List<String> safe = products.parallelStream()
        .map(Product::sku)
        .toList();
```

`safe` follows the source list's encounter order and disallows modification. Which threads ran the mapper is **not** part of the result list's contract.

## 14. Avoiding Callback Side Effects and Understanding Snapshot Limits

Functional style favors **pure** classifiers, mappers, predicates, and merge functions: they read inputs and return outputs without mutating the source, relying on shared counters, or performing I/O for correctness.

Example to avoid:

```java
int[] seen = {0};

Map<String, Long> result = products.parallelStream()
        .collect(Collectors.groupingBy(
                product -> {
                    seen[0]++; // Race condition: shared state.
                    return product.category();
                },
                Collectors.counting()
        ));
```

`groupingBy` does not make classifier side effects safe. Execution order and invocation counts of callbacks must never serve as business data.

Right solution when wanting counts by existing category:

```java
Map<String, Long> result = products.parallelStream()
        .collect(Collectors.groupingBy(
                Product::category,
                Collectors.counting()
        ));
```

A Collector may use a mutable accumulator **internally** for efficiency and then return a result. Having an internal mutable accumulator does not make caller code deeply immutable, yet it isolates state mutation away from business callbacks.

### 14.1. A Snapshot Does Not Solve All Concurrency Issues Automatically

If `source` is an `ArrayList` being mutated by another thread **while the stream traverses it**, collection has no guarantee of capturing an atomic snapshot. It may observe inconsistent data or throw exceptions depending on the source.

When a report must reflect a specific logical point in time, capture a **consistent snapshot** at the source boundary (locks, transactions, versioning, or immutable data) before running the aggregation.

Similarly, `List.copyOf` or `Map.copyOf` does not turn internal mutable element objects into deeply immutable ones. When business modeling requires immutability, convert mutable objects into safe value types before publishing results.

## 15. Contracts When Using Reductions and Numeric Aggregations

Some collectors return a scalar value rather than a collection, such as `counting`, `summingLong`, `averagingDouble`, or `summarizingLong`. Contracts still matter here:

- **What is the output type?** `counting` returns `Long`; `summingLong` returns `Long`; `averagingDouble` returns `Double`.
- **Precision and overflow:** `long` sums can overflow; `double` averages incur floating-point error.
- **Parallel determinism:** does the merge operation need associativity, or does it read external state?
- **Empty inputs:** counting and summing have identities, whereas min/max selections return `Optional`.

Example report summing by category:

```java
Map<String, Long> totalValue = products.stream()
        .collect(Collectors.groupingBy(
                Product::category,
                TreeMap::new,
                Collectors.summingLong(Product::priceVnd)
        ));
```

`TreeMap` establishes key order, while `summingLong` defines values as `Long` sums. That **does not** automatically validate that `priceVnd` is non-negative or that totals never overflow. A real financial reporting API must have a proper money model and error policy rather than treating `Collector` as a business validator.

## 16. Choosing Collectors via a Decision Table

| Output need | Choice to consider | Reason |
| --- | --- | --- |
| Encounter-ordered list, unmodifiable | `Stream.toList()` | Clear contract for simple cases |
| Mutable list, specifically `ArrayList` | `toCollection(ArrayList::new)` | Explicitly specifies container class |
| Unmodifiable downstream list, no nulls | `toUnmodifiableList()` | Fits inside `groupingBy`/`mapping` |
| Deduplicated Set, order-agnostic | `toSet()` or `toUnmodifiableSet()` per mutability | No iteration-order promise |
| Set preserving first-seen order | `toCollection(LinkedHashSet::new)` | Insertion-ordered structure |
| Set by sort criterion | `toCollection(TreeSet::new)` | Comparator/natural-order structure |
| Unique-key Map, order-agnostic | `toMap(key, value)` | Duplicate keys rejected |
| Map with duplicate keys needing policy | `toMap(key, value, merge)` | Merge states rule explicitly |
| Map with deterministic iteration order | `toMap(..., mapFactory)` | Choose `TreeMap` or `LinkedHashMap` |
| Unmodifiable Map, non-null keys/values | `toUnmodifiableMap(...)` | Explicit unmodifiable contract |
| Group by key, list values | `groupingBy(classifier)` | No default key-order promise |
| Group by key, count values | `groupingBy(classifier, counting())` | Avoids retaining per-group lists |
| Ordered grouped report with unmodifiable values | `groupingBy(..., TreeMap::new, downstream)` then publish safe snapshot | Governs both outer map and values |
| Concurrent grouping, no encounter order needed | `groupingByConcurrent(...)` | Favors concurrent conditions, accepts unordered |

There is no single "best" collector for every scenario. **Business contracts** must drive API selection, not post-hoc assumptions after seeing the code run.

## 17. Common Misconceptions

**"`Collectors.toList()` always returns a mutable `ArrayList`."** Not an API promise. For an `ArrayList`, use `toCollection(ArrayList::new)`.

**"`Stream.toList()` and `Collectors.toUnmodifiableList()` are completely identical."** No: both disallow modification, yet `Stream.toList()` permits null elements while `toUnmodifiableList()` rejects null.

**"An unmodifiable collection means all data is deeply immutable."** No: mutable elements can still change via other references.

**"`Collections.unmodifiableList(source)` creates a snapshot."** No: it is a view; the underlying source can still change. For a snapshot, copy or use an appropriate immutable structure.

**"`Collectors.toSet()` always returns a `HashSet`."** No promise on implementation class or order.

**"`TreeMap` automatically sorts the value lists too."** No: `TreeMap` only orders keys; values need their own policy.

**"`Map.copyOf(treeMap)` preserves `TreeMap`'s key iteration order."** No. `Map.copyOf` promises no specific iteration order.

**"`groupingBy` always returns a `HashMap` and mutable lists."** The contract promises neither map class nor container/value mutability, so never turn observed behavior into an API rule.

**"`toMap` automatically picks one value on duplicate keys."** The two-argument overload throws `IllegalStateException` on key collision; to pick one, provide a merge policy.

**"Using a parallel stream gives permission to update an external `ArrayList`."** No. Let the collector manage accumulators; callbacks must not freely share mutable state.

**"`IDENTITY_FINISH` means the output is immutable."** Unrelated: it is a finisher characteristic, not mutability permission.

**"`groupingByConcurrent` preserves encounter order."** No. This collector is unordered; use only when order does not need protection.

**"An unmodifiable result is always thread-safe."** Not necessarily: mutable elements, views over mutable sources, or other shared state can still fail. Immutability and thread safety must be verified separately.

## 18. Practice Exercises

### Exercise 1 — Different Contracts

For the same ordered `Stream<String>`, compare the results of:

```java
List<String> a = values.stream().toList();

List<String> b = values.stream()
        .collect(Collectors.toList());

ArrayList<String> c = values.stream()
        .collect(Collectors.toCollection(ArrayList::new));

List<String> d = values.stream()
        .collect(Collectors.toUnmodifiableList());
```

Identify **whether each is modifiable**, **whether it preserves encounter order**, and **whether it accepts null** (when promised by the API). Explain why you cannot assert `b` is always modifiable by observing a single run.

### Exercise 2 — Ordered Sets

Source is `List.of("B", "A", "B", "C")`. Write three collections: (1) Set without order requirement, (2) Set in first-appearance order, (3) Set in ascending alphabetical order. Explain how `toSet`, `toCollection(LinkedHashSet::new)`, and `toCollection(TreeSet::new)` differ.

### Exercise 3 — Map with Duplicate Keys

Given two products in category BOOK with different prices. Why does `toMap(Product::category, product -> product)` throw? Write a merge function selecting the higher-priced product; if prices tie, pick the greater `sku` in natural ordering. What is the purpose of the tie-breaking criterion when running in parallel?

### Exercise 4 — Grouped Report with Two Levels of Order

Design a `Map<String, List<String>>` holding product SKUs per category, with both keys and each list sorted ascending alphabetically, and disallowing modification. Can you rely on `Map.copyOf` to preserve `TreeMap` order? Explain how to make the published contract explicit.

### Exercise 5 — Unmodifiable List with Mutable Elements

```java
StringBuilder item = new StringBuilder("A");
List<StringBuilder> result = List.of(item).stream().toList();

item.append("B");
System.out.println(result.get(0));
```

Predict the output, explain **aliasing**, and replace `StringBuilder` elements with `String` snapshots.

**Hint:** printed output is `AB`; for a value snapshot, use `map(StringBuilder::toString).toList()` when collecting.

### Exercise 6 — Distinguishing Ordering and Concurrency Safety

A team proposes replacing:

```java
List<String> output = products.parallelStream()
        .map(Product::sku)
        .toList();
```

with:

```java
List<String> output = new ArrayList<>();
products.parallelStream().forEach(p -> output.add(p.sku()));
```

State **two independent design bugs** regarding state and ordering. When does `forEachOrdered` fit better than `forEach`, and why is `toList` still preferable for building result data?

### Exercise 7 — Explicit API Contract

A financial reporting API by category requires:

- Keys displayed alphabetically.
- Monetary totals in VND, never exceeding representation bounds.
- Callers cannot modify the report Map.
- Data must reflect the exact state at report cutoff time.

Identify the responsibilities of the collector, `mapFactory`, monetary model, and snapshot boundary. Explain why calling `Collectors.groupingBy(...)` alone is not enough.

### Self-Check Question

**Is a `Map<String, List<String>>` created with `groupingBy` modifiable? Does it preserve source key order?**

**You cannot conclude either from the `Map<String, List<String>>` type and default overload.** `groupingBy`'s contract promises neither Map implementation, mutability, nor key iteration order; the default downstream also promises no list mutability. If the system needs a specific property, choose it explicitly and publish it clearly.

## 19. Summary

**Collecting data is not merely picking an output shape** like `List`, `Set`, or `Map`. It also means choosing contracts for **mutability**, **ordering**, **duplicates**, **nulls**, **reference ownership**, and parallel execution behavior.

Start from actual requirements:

1. If read-only results are needed, prefer APIs with an **unmodifiable guarantee** and check element immutability.
2. If a mutable structure is needed, choose `toCollection` or an explicit container type rather than relying on defaults.
3. If order matters, clarify whether it is **element order** or **key order**, then use `sorted`, `TreeMap`, or `LinkedHashMap` for the right purpose.
4. If duplicate keys or missing data can occur, express **handling policies** in the API instead of leaving them to chance.
5. If running in parallel, favor pure callbacks and let the collector manage accumulation state.

When result contracts are expressed clearly, collection operations become composable, easy-to-reason parts of a functional program, instead of silent sources of bugs from mutability, ordering, or aliasing.
