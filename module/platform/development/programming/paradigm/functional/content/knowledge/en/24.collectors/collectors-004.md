# Collecting into a List, Set, or Caller-Chosen Container

A Java Stream pipeline can transform and filter data very concisely:

```java
orders.stream()
    .filter(order -> order.isPaid())
    .map(order -> order.getId());
```

Yet the expression above only **describes a Stream**. If the application needs to store results for later use, pass them to another layer, or display them in a UI, we usually need to **collect** elements into a **concrete container**: a list, set, queue, or an application-chosen structure.

In Java, three common ways are:

```java
stream.collect(Collectors.toList());
stream.collect(Collectors.toSet());
stream.collect(Collectors.toCollection(ArrayList::new));
```

They **cannot be swapped arbitrarily**. `List` retains duplicates and supports positional access; `Set` represents a collection of unique values; and `toCollection` lets you request a specific `Collection` implementation along with its rules. Notably, **`Collectors.toList()` does not promise to return an `ArrayList` or a mutable list**, and **`Collectors.toSet()` does not promise to preserve encounter order**.

This lesson belongs to the **Collector** chapter of the **FUNCTIONAL_PROGRAMMING** module. It connects the Collector mechanism to functional thinking: separating the data transformation pipeline from where effects run, using higher-order functions and method references, understanding the role of accumulation state, immutability, lazy evaluation, and trade-offs around memory, determinism, and parallel execution.

**Version:** the main material uses Java 8+. APIs introduced in newer versions are explicitly noted: `Collectors.toUnmodifiableList`, `toUnmodifiableSet`, and `List.copyOf` are from Java 10; `Stream.toList()` is from Java 16. Short illustrative snippets may rely on imports specified at the start of the snippet or in an earlier section.

## Learning Objectives

After this lesson, learners can:

1. Explain that `collect` is a **terminal operation** and a Collector specifies how elements accumulate into a result.
2. Use `Collectors.toList()` and `Collectors.toSet()` without assuming guarantees absent from the API.
3. Use `Collectors.toCollection(Supplier<C>)` to select `ArrayList`, `LinkedList`, `HashSet`, `LinkedHashSet`, `TreeSet`, `ArrayDeque`, and any valid `Collection` implementation.
4. Distinguish **encounter order**, **iteration order**, **sorted order**, **duplicate retention**, and **result mutability**.
5. Understand `equals`/`hashCode` for hash-based sets and `Comparator` for `TreeSet`.
6. Distinguish collecting into a collection from mutating an external collection via `forEach`.
7. Describe the three components `supplier`, `accumulator`, `combiner` and key requirements for parallel collection.
8. Choose how to create unmodifiable results, understanding differences between an **unmodifiable view**, a **copy**, and **deep immutability**.
9. Evaluate costs and properly test the contract of the output collection.

## 1. Collection Is a Result; Stream Is a Processing Description

`Stream<T>` is not a data collection designed for long-term storage. A Stream represents **a chain of operations over a source** and is normally consumed only once.

```java
import java.util.Arrays;
import java.util.List;
import java.util.stream.Collectors;
import java.util.stream.Stream;

class FirstCollect {
    static void demo() {
        Stream<String> pipeline = Arrays.asList(
            " an ", "Binh", "  ", "Chi"
        ).stream()
         .map(String::trim)
         .filter(name -> !name.isEmpty());

        List<String> names =
            pipeline.collect(Collectors.toList());

        System.out.println(names); // [an, Binh, Chi]
    }
}
```

In this example:

- `map(String::trim)` and `filter(...)` are **intermediate** operations.
- `collect(...)` is a **terminal** operation, requesting the Stream to produce a result.
- `names` is a `List<String>` that can be iterated, indexed, or passed onward.
- Once `pipeline` has been consumed by `collect`, you must not run another terminal operation on that same Stream.

Diagram:

```mermaid
flowchart LR
    A["Data source"] --> B["map / filter"]
    B --> C["Intermediate Stream"]
    C --> D["collect(Collector)"]
    D --> E["Result Collection"]
```

**Lazy does not mean zero allocation.** A pipeline usually does not execute `map` and `filter` when first created; when `collect` runs, the Collector still needs a container to accumulate results. If the result has `n` elements, storing those elements generally requires memory proportional to `n`.

## 2. `Collectors.toList()`: Preserving Order and Duplicates When Source Is Ordered

The method:

```java
Collectors.toList()
```

returns a Collector that accumulates elements into a `List<T>`.

```java
import java.util.Arrays;
import java.util.List;
import java.util.stream.Collectors;

class ToListExample {
    static void demo() {
        List<String> source =
            Arrays.asList("B", "A", "B", "C");

        List<String> result = source.stream()
            .collect(Collectors.toList());

        System.out.println(result); // [B, A, B, C]
    }
}
```

With a `List` source that has **encounter order**, the result preserves encounter order. **Duplicates remain** because `List` does not enforce uniqueness.

### The Actual Contract of `toList`

According to the `Collectors.toList()` API, **there are no guarantees** about:

- Specific implementation type: `ArrayList`, `LinkedList`, or another class.
- Mutability of the returned list.
- Serializability.
- Thread safety.

This is crucial even if on a particular JDK you observe:

```java
List<String> result = source.stream()
    .collect(Collectors.toList());

// Do not rely on assumptions not guaranteed by the API:
// result instanceof ArrayList
// result.add("D") always succeeds.
```

In simple code, **the variable type should be `List<String>`**, without casting to `ArrayList<String>` just because that is what one JDK version happens to return.

If you **must** have a mutable `ArrayList`, use `toCollection(ArrayList::new)` as shown in the next section.

## 3. `Collectors.toSet()`: Deduplicating, Without Promising Order

`Collectors.toSet()` accumulates elements into a `Set<T>`:

```java
import java.util.Arrays;
import java.util.Set;
import java.util.stream.Collectors;

class ToSetExample {
    static void demo() {
        Set<String> result =
            Arrays.asList("B", "A", "B", "C")
                .stream()
                .collect(Collectors.toSet());

        System.out.println(result.size());    // 3
        System.out.println(result.contains("A")); // true
    }
}
```

A set retains **each distinct value** according to the equality relation of the set implementation. For ordinary hash-based sets, this relation relies on `equals` together with the `hashCode` contract.

**Do not conclude** that `toSet()` returns `[B, A, C]`, that it preserves insertion order, or that it is a `HashSet`. The API does not guarantee the concrete implementation, iteration order, thread safety, serializability, or mutability of the set.

### Semantic Differences Between List and Set

| What to preserve | `List<T>` | `Set<T>` |
| --- | --- | --- |
| Retain duplicates | **Yes** | **No**, per the set's equality relation |
| Access `get(index)` | Yes | Not present on `Set` |
| Encounter order from an ordered stream | Can be preserved via `toList` | `toSet` **does not guarantee** iteration order |
| Membership check `contains` | Yes | Yes |
| Specific collection class | `toList` does not guarantee | `toSet` does not guarantee |
| Mutability | `toList` does not guarantee | `toSet` does not guarantee |

If the business logic needs a duplicate-free list that **still preserves input order**, one option is:

```java
List<String> orderedUnique = source.stream()
    .distinct()
    .collect(Collectors.toList());
```

On an ordered stream, `distinct()` is stable, keeping the first encountered element in each equal group. However, this option produces a **List**, not a **Set**, and `distinct` also carries stateful overhead.

If you need an actual set preserving insertion order, use `LinkedHashSet` via `toCollection`.

## 4. `toCollection(supplier)`: Choosing the Target Structure

The conceptual signature of the API is:

```java
static <T, C extends Collection<T>>
Collector<T, ?, C> toCollection(Supplier<C> collectionFactory)
```

The JDK declaration uses equivalent generics and returns **the exact type `C`**.

`collectionFactory` is a **Supplier** creating an empty container. The Collector uses the collections supplied by it to accumulate data.

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.stream.Collectors;

class ExplicitArrayList {
    static void demo() {
        ArrayList<String> result =
            Arrays.asList("B", "A", "B", "C")
                .stream()
                .collect(
                    Collectors.toCollection(ArrayList::new)
                );

        result.add("D");
        System.out.println(result); // [B, A, B, C, D]
    }
}
```

Unlike `Collectors.toList()`, here **we explicitly specify `ArrayList`**. We can request a `LinkedList`, `LinkedHashSet`, `TreeSet`, `ArrayDeque`, or a custom class implementing `Collection<T>` that satisfies the required contract.

### Conceptual Formula

\[
collect_{C} : Stream<T> \times Supplier<C<T>> \to C<T>
\]

The notation above illustrates **the idea** of picking a collection `C<T>` via a factory; it is **not valid Java generic syntax** that can be written with an arbitrary parameterized type variable `C<T>`. In Java, `C extends Collection<T>` is a **complete collection type**, not a higher-kinded type.

### Essential Requirement for the Supplier

The supplier should create **a new, empty container** each time it is invoked:

```java
Collectors.toCollection(ArrayList::new)
```

Do not supply the same shared object:

```java
ArrayList<String> shared = new ArrayList<>();

// DESIGN BUG: supplier always returns the same mutable list.
// Collector may request multiple accumulators when running in parallel.
// Collectors.toCollection(() -> shared)
```

Using a shared container can mix data across `collect` invocations, create race conditions, or violate the Collector contract.

## 5. `ArrayList`, `LinkedList`: Same List Type, Different Trade-Offs

You can specify `ArrayList`:

```java
ArrayList<Integer> numbers = stream
    .collect(Collectors.toCollection(ArrayList::new));
```

or `LinkedList`:

```java
LinkedList<Integer> numbers = stream
    .collect(Collectors.toCollection(LinkedList::new));
```

The statements above assume `stream` is an unconsumed `Stream<Integer>` with the relevant classes imported from `java.util` and `Collectors`.

With ordered streams, both generally preserve encounter order and duplicates under the collection contract.

| Structure | Typical storage | Good fit | Watch out for |
| --- | --- | --- | --- |
| `ArrayList` | Dynamic array | Sequential traversal, fast `get(i)` | Insertions/removals at front or middle can shift elements |
| `LinkedList` | Doubly-linked list | Adding/removing at head/tail | Many node objects, poor memory locality; `get(i)` lacks efficient random access |
| `List` (interface) | Unspecified | Contract does not lock implementation | Cannot infer mutability/performance without knowing implementation |

**Do not pick `LinkedList` just because "adding elements is fast".** For workloads that collect and then iterate or index, `ArrayList` is usually a sensible default. Choose based on how the result is used after collection and benchmark if needed.

### A Single `collect` Does Not Guarantee Immutable Element Objects

```java
List<MutableUser> copied = source.stream()
    .collect(Collectors.toCollection(ArrayList::new));
```

If `MutableUser` is a class with mutable state, the new list holds only **references** to the elements. It does not deep-copy each user. If an immutable snapshot is needed, design immutable data types or explicitly copy elements.

## 6. `HashSet` and `LinkedHashSet`: Choosing a Set Ordering Policy

`HashSet` is commonly used when you only need a **set of unique values** and do not care about iteration order:

```java
import java.util.Arrays;
import java.util.HashSet;
import java.util.stream.Collectors;

class ExplicitHashSet {
    static void demo() {
        HashSet<String> names =
            Arrays.asList("B", "A", "B", "C")
                .stream()
                .collect(Collectors.toCollection(HashSet::new));

        System.out.println(names.size()); // 3
    }
}
```

**No iteration order is guaranteed** with `HashSet`.

If encounter order is a business requirement — for example, logging unique IDs in order of appearance — use `LinkedHashSet`:

```java
import java.util.Arrays;
import java.util.LinkedHashSet;
import java.util.stream.Collectors;

class OrderedSet {
    static void demo() {
        LinkedHashSet<String> names =
            Arrays.asList("B", "A", "B", "C")
                .stream()
                .collect(
                    Collectors.toCollection(LinkedHashSet::new)
                );

        System.out.println(names);
        // [B, A, C] with a List source having encounter order.
    }
}
```

From an ordered `List` source, inserting into `LinkedHashSet` in encounter order lets the result iterate in **first-insertion** order.

### `LinkedHashSet` Is Not a List

`LinkedHashSet` preserves insertion order yet remains a `Set`:

- No `get(0)`.
- Does not store multiple copies of equal keys.
- Re-inserting an element already present per `equals` normally leaves its initial position unchanged.
- `contains` queries use hash-set semantics; insertion order is an added property.

If you need an order-preserving, deduplicated **List**, `distinct().collect(toList())` can be clearer. If you need a **Set** supporting both membership checks and insertion order, `toCollection(LinkedHashSet::new)` fits well.

## 7. `TreeSet`: Ordered Result, but "Duplicate" Is Defined by Comparator

`TreeSet<T>` is an ordered set. It maintains elements according to **natural ordering** or a supplied `Comparator`.

```java
import java.util.Arrays;
import java.util.TreeSet;
import java.util.stream.Collectors;

class SortedSet {
    static void demo() {
        TreeSet<Integer> values =
            Arrays.asList(4, 2, 4, 1, 3)
                .stream()
                .collect(Collectors.toCollection(TreeSet::new));

        System.out.println(values); // [1, 2, 3, 4]
    }
}
```

`TreeSet` is not just a `HashSet` printed in order. It uses a **comparison rule** to maintain a sorted tree and determine whether an element is already present.

### A Comparator Can Change Both Order and Uniqueness

```java
import java.util.Arrays;
import java.util.TreeSet;
import java.util.stream.Collectors;

class CaseInsensitiveSet {
    static void demo() {
        TreeSet<String> words =
            Arrays.asList("Java", "java", "JAVA", "Kotlin")
                .stream()
                .collect(Collectors.toCollection(
                    () -> new TreeSet<>(
                        String.CASE_INSENSITIVE_ORDER
                    )
                ));

        System.out.println(words.size()); // 2
        // One representative for Java/java/JAVA and "Kotlin".
    }
}
```

`String.CASE_INSENSITIVE_ORDER.compare("Java","java") == 0`, so `TreeSet` treats them as **the same value under the comparator**, even though `"Java".equals("java")` is `false`.

This **differs from `Stream.distinct()`**, which uses `Object.equals`.

| Deduplication method | Equivalence relation | Result for `"Java"` and `"java"` |
| --- | --- | --- |
| `stream.distinct()` | `equals` | Keeps both |
| `toCollection(HashSet::new)` | `equals`/`hashCode` | Keeps both |
| `toCollection(LinkedHashSet::new)` | `equals`/`hashCode` | Keeps both |
| `toCollection(() -> new TreeSet<>(CASE_INSENSITIVE_ORDER))` | `compare == 0` | Only one representative |

**Risk:** If a comparator is inconsistent with `equals`, `TreeSet` can exhibit element-membership semantics different from the `equals`-based `Set` contract. Choose comparators deliberately and understand which elements will be dropped.

### When Multiple Elements Share the Same Sort Key

If `Comparator<Product>` compares only prices and two products have the same price, `TreeSet` can treat them as **one element** despite differing SKUs. To retain both products, add a secondary key:

```java
Comparator<Product> byPriceThenSku =
    Comparator.comparingLong(Product::priceCents)
        .thenComparing(Product::sku);
```

Here `Product`, `priceCents()`, and `sku()` are hypothetical domain types/methods. The comparator needs a consistent ordering contract and valid input data.

## 8. Passing a Comparator via a Factory Lambda: What Does `toCollection` Call?

`Collectors.toCollection` accepts **a collection-creating function**, not an existing collection:

```java
Comparator<String> order =
    String.CASE_INSENSITIVE_ORDER;

TreeSet<String> result = source.stream()
    .collect(Collectors.toCollection(
        () -> new TreeSet<>(order)
    ));
```

Here:

1. The lambda `() -> new TreeSet<>(order)` is a `Supplier<TreeSet<String>>`.
2. The supplier may be called by the collector to create accumulation containers.
3. `order` is captured as comparison configuration.
4. Elements are added into the created `TreeSet` instances.
5. The result is a `TreeSet<String>` ordered by the comparator.

Note: `source` in the example is a `Collection<String>` or suitable source already declared at the call site.

### Incorrect Supplier Choices

```java
TreeSet<String> shared = new TreeSet<>();

// Do not use: every container request receives the same shared instance.
// Collectors.toCollection(() -> shared)

// Do not use: returns a container that cannot accept new elements.
// Collectors.toCollection(() -> Collections.emptyList())
```

A proper supplier must **create a new, empty, and add-capable collection**. With `TreeSet`, make sure the comparator **does not change arbitrarily** during collection. If a comparator reads a mutable variable, it can break the tree's ordering invariant.

### When Does `TreeSet` Accept `null`?

`TreeSet` with natural ordering **does not accept null by default**. If `null` must appear first or last, supply a comparator handling it explicitly:

```java
Comparator<String> nullsLast =
    Comparator.nullsLast(Comparator.naturalOrder());

TreeSet<String> values = stream.collect(
    Collectors.toCollection(
        () -> new TreeSet<>(nullsLast)
    )
);
```

The example assumes `stream` is a `Stream<String>` that may contain `null`. Choosing whether to keep `null` as a set value or strip `null` beforehand is a **business decision**, not a compiler choice.

## 9. `ArrayDeque`: Choosing a Container Used Like a Queue

`ArrayDeque<T>` implements `Deque<T>` and `Collection<T>`, so it can be used with `toCollection`:

```java
import java.util.ArrayDeque;
import java.util.Arrays;
import java.util.stream.Collectors;

class QueueResult {
    static void demo() {
        ArrayDeque<String> queue =
            Arrays.asList("first", "second", "third")
                .stream()
                .collect(
                    Collectors.toCollection(ArrayDeque::new)
                );

        System.out.println(queue.pollFirst()); // first
        System.out.println(queue.pollFirst()); // second
    }
}
```

This container is useful when the result will be **polled from the front or back** rather than indexed like a List.

**Important differences:**

- `ArrayDeque` **disallows `null` elements**.
- It allows duplicate elements; it is **not a set**.
- It is not a thread-safe collection for multiple threads to arbitrarily call `add`/`poll` concurrently.
- Having an ordered source with encounter order makes collection suit a queue in input order; if the source is unordered, do not assume output order.

### `PriorityQueue` Differs from `TreeSet`

`PriorityQueue<T>` is also a `Collection<T>` and can be a collection target:

```java
import java.util.Arrays;
import java.util.PriorityQueue;
import java.util.stream.Collectors;

class PriorityCollector {
    static void demo() {
        PriorityQueue<Integer> queue =
            Arrays.asList(5, 1, 3, 1)
                .stream()
                .collect(Collectors.toCollection(
                    PriorityQueue::new
                ));

        System.out.println(queue.poll()); // 1
        System.out.println(queue.poll()); // 1
    }
}
```

Unlike `TreeSet`:

- `PriorityQueue` **allows duplicate elements**.
- Calling `poll()` returns the highest-priority element per the comparator (smallest number by default).
- **Iterating directly over `PriorityQueue` is not guaranteed to yield sorted order.** To traverse in sorted order, drain via `poll` on a copy or use another structure.
- It also rejects `null`.

**Choose the container based on how it is used after collection.** If you want an ordered set without duplicates, choose `TreeSet`. If you want a priority queue that can contain multiple elements with equal priority, choose `PriorityQueue`.

## 10. Collector Selection Table for Common Needs

| Goal | Java 8+ usage | Result and key guarantees |
| --- | --- | --- |
| Collect into a list | `collect(toList())` | `List<T>`; no implementation/mutability promise |
| Collect into a set | `collect(toSet())` | `Set<T>`; no specific type/order promise |
| Need a mutable `ArrayList` | `collect(toCollection(ArrayList::new))` | `ArrayList<T>` |
| Need a `LinkedList` | `collect(toCollection(LinkedList::new))` | `LinkedList<T>` |
| Keep encounter order, no duplicates | `collect(toCollection(LinkedHashSet::new))` | `LinkedHashSet<T>` on an ordered stream |
| Set in natural order | `collect(toCollection(TreeSet::new))` | `TreeSet<T>` with natural order |
| Set with custom order | `collect(toCollection(() -> new TreeSet<>(cmp)))` | `TreeSet<T>` per `cmp` |
| Double-ended queue | `collect(toCollection(ArrayDeque::new))` | `ArrayDeque<T>` |
| Priority queue | `collect(toCollection(PriorityQueue::new))` | `PriorityQueue<T>`; `poll` by priority, iteration unsorted |
| Unmodifiable result list Java 10+ | `collect(toUnmodifiableList())` | Unmodifiable list, rejects `null` |
| Unmodifiable result list Java 16+ | `stream.toList()` | Unmodifiable list; differs from `Collectors.toList()` |

Read the table as **contract-based selection rules**, not a promise that all implementations have identical performance. For a real problem, start with **the right result type** and optimize once you have measurements.

## 11. `List` vs. `Set`: How Does It Change Business Results?

Suppose system events are order IDs:

```java
List<String> events =
    Arrays.asList("O-1", "O-2", "O-1", "O-3");
```

**Counting events**:

```java
List<String> allEvents = events.stream()
    .collect(Collectors.toList());

int eventCount = allEvents.size(); // 4
```

**Counting distinct order IDs**:

```java
Set<String> uniqueOrderIds = events.stream()
    .collect(Collectors.toSet());

int uniqueCount = uniqueOrderIds.size(); // 3
```

The two results are not interchangeable: one order can appear in multiple events. Collecting into a set **loses frequency and repeat-position information**.

If you need the **frequency** of each ID, use a different aggregation, such as:

```java
import java.util.Map;
import java.util.function.Function;
import java.util.stream.Collectors;

Map<String, Long> counts = events.stream()
    .collect(Collectors.groupingBy(
        Function.identity(),
        Collectors.counting()
    ));

// O-1 -> 2; O-2 -> 1; O-3 -> 1.
```

This shows that **choosing the right result model** matters more than picking the shortest collector.

**Do not use a Set when duplicate records are essential facts** such as retry counts, purchase counts, activity logs, or audit order.

## 12. Encounter Order, Iteration Order, and Sorted Order

Three distinct concepts:

- **Encounter order:** the order of elements defined by the Stream source and intermediate operations.
- **Iteration order:** the order observed when **iterating over the result collection**.
- **Sorted order:** the order determined by natural ordering or a comparator.

Example:

```java
List<String> source =
    Arrays.asList("C", "A", "B", "A");
```

Results:

```java
List<String> list = source.stream()
    .collect(Collectors.toList());
// [C, A, B, A]

LinkedHashSet<String> insertionOrdered =
    source.stream()
        .collect(Collectors.toCollection(LinkedHashSet::new));
// [C, A, B]

TreeSet<String> sortedSet =
    source.stream()
        .collect(Collectors.toCollection(TreeSet::new));
// [A, B, C]
```

**Important:** when collecting from a source like `HashSet.stream()` which lacks a guaranteed encounter order, `LinkedHashSet` preserves **the order elements are received from the source**, yet that order may not be deterministic like an input `List`.

### `unordered()` Is Not a "Random Shuffle" Command

```java
source.stream()
    .unordered()
    .collect(Collectors.toCollection(LinkedHashSet::new));
```

`unordered()` **removes the encounter-order constraint** in the pipeline; it does not ask to randomly shuffle data. Once that constraint is dropped, do not assume the `LinkedHashSet` result will always reflect `source`'s order.

**Practice:** if deterministic ordering is a business requirement, use an ordered source and **do not drop encounter order**; if ordering by key is needed, use an explicit comparator.

## 13. `equals`, `hashCode`, and Immutability When Collecting into a Set

For `HashSet`, `LinkedHashSet`, and hash-based sets, uniqueness normally uses `equals` and `hashCode`. When defining custom domain objects, implement the contract properly.

```java
import java.util.Objects;

final class UserKey {
    private final String id;

    UserKey(String id) {
        this.id = id;
    }

    @Override
    public boolean equals(Object value) {
        if (this == value) return true;
        if (!(value instanceof UserKey)) return false;
        UserKey other = (UserKey) value;
        return Objects.equals(id, other.id);
    }

    @Override
    public int hashCode() {
        return Objects.hash(id);
    }
}
```

Suppose `UserKey` never changes after creation. When collecting:

```java
Set<UserKey> unique = users.stream()
    .map(User::key)
    .collect(Collectors.toCollection(LinkedHashSet::new));
```

`users` and `User` are hypothetical data/types in the system. The result holds one unique key per `id` according to `UserKey.equals`.

### Why Are Mutable Fields Dangerous?

Suppose `hashCode` is computed from `id`, yet `id` has a setter. If you insert the object into a `HashSet` and then change `id`, its hash code also changes; the set may **no longer find** the object on normal lookups, or exhibit confusing behavior.

**Principle:** use immutable keys for sets/maps; if you must edit an attribute affecting equality, normally **remove and re-insert** per an appropriate data policy rather than mutating a key already in the set.

### Do Not Confuse Value Equality with Reference Identity

Two objects with different references can still be equal:

```java
UserKey a = new UserKey("U-1");
UserKey b = new UserKey("U-1");

System.out.println(a == b);      // false
System.out.println(a.equals(b)); // true
```

In an `equals`-based set, these two values are treated as duplicates. If using a class that does not override `equals` properly, results can differ even when readers see identical fields.

## 14. `toCollection` Does Not Make a Collection "Immutable" Just Because the Pipeline Looks Pure

`collect` is a **stateful accumulation**, often using a mutable collection as an **internal buffer**. That **does not contradict** functional style if mutation is **isolated**, no external shared data is exposed, and source transformations are pure.

```java
List<Integer> source = Arrays.asList(1, 2, 3);

ArrayList<Integer> result = source.stream()
    .map(n -> n * 2)
    .collect(Collectors.toCollection(ArrayList::new));

result.add(8); // Valid: we intentionally chose a mutable ArrayList.
```

Creating a new collection does not mean `source` was mutated:

```java
System.out.println(source); // [1, 2, 3]
```

However, distinguish **three levels of immutability**:

1. Do not directly mutate the source collection while the stream runs.
2. Whether the result collection allows structural modification (`add`, `remove`).
3. **Elements inside** the result collection may be mutable objects shared with the source.

A structurally unmodifiable list **does not automatically make deep copies** or turn every element object into an immutable one.

### Do Not Use a Supplier Returning an Add-Unsupported Collection

```java
// WRONG for a non-empty stream:
// Collectors.toCollection(Collections::emptyList)
```

`Collections.emptyList()` returns an unmodifiable empty list. The Collector needs to add elements to the container; it can throw `UnsupportedOperationException`.

If you need an unmodifiable final result, **accumulate into an appropriate container** and then choose a finishing step or an API that produces an unmodifiable collection.

## 15. `Collectors.toList()`, `Stream.toList()`, and Unmodifiable Variants

The most easily confused name is `toList`. At least three APIs must be distinguished by **version and guarantees**.

### Java 8+: `Collectors.toList()`

```java
List<String> result = stream.collect(
    Collectors.toList()
);
```

- Available since Java 8.
- Returns `List<T>`.
- No guarantee on implementation/mutability/serializability/thread-safety.
- Not guaranteed to always be an `ArrayList`.

### Java 10+: `Collectors.toUnmodifiableList()`

```java
List<String> result = stream.collect(
    Collectors.toUnmodifiableList()
);
```

- Returns a list that **disallows structural modification**.
- **Does not accept `null` elements**; collecting can throw `NullPointerException`.
- Immutability here applies **to the collection**, without making mutable elements immutable.

### Java 16+: `Stream.toList()`

```java
List<String> result = stream.toList();
```

- A method directly on `Stream`, not `Collectors.toList()`.
- Returns an **unmodifiable** List.
- Does not guarantee a specific implementation class.
- For object streams, it **can contain `null` elements**, unlike `Collectors.toUnmodifiableList()`.

Example of the null difference on Java 16+:

```java
import java.util.stream.Stream;

List<String> values = Stream.of("A", null, "B")
    .toList();

// values has three elements; values.get(1) == null.
```

Whereas:

```java
// Throws NullPointerException during collect:
// Stream.of("A", null, "B")
//     .collect(Collectors.toUnmodifiableList());
```

**Do not use `Stream.toList()` if the project must run on Java 8.** On Java 8, to own a list and expose an unmodifiable interface, combine `toCollection(ArrayList::new)` with `Collections.unmodifiableList(...)` following the rules examined in the next section.

## 16. Unmodifiable View vs. Copy: Two Different Things

Java provides a wrapper disallowing structural modification through the wrapper:

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

List<String> mutable = new ArrayList<>();
mutable.add("A");

List<String> readOnlyView =
    Collections.unmodifiableList(mutable);

mutable.add("B");

System.out.println(readOnlyView); // [A, B]
```

`readOnlyView` **disallows modification through the view itself**, yet it reflects changes to the underlying collection. It is **not an independent snapshot**.

If you need a copy structurally detached from the source, you can do:

```java
List<String> snapshot = Collections.unmodifiableList(
    new ArrayList<>(mutable)
);

mutable.add("C");

System.out.println(snapshot); // [A, B]
```

Here `snapshot` holds a copy of **the list structure**, though mutable element objects may still be shared.

### Java 10+: `List.copyOf`

```java
List<String> copied = List.copyOf(mutable);
```

- Produces an unmodifiable list with the contents of the source collection at the time of the call.
- Rejects `null` elements.
- May **reuse** the input object if it is already an eligible unmodifiable collection; do not rely on identity.
- Does not deep-copy elements.

### If You Need an Unmodifiable `Set`

Since Java 10:

```java
Set<String> values = stream.collect(
    Collectors.toUnmodifiableSet()
);
```

This Collector rejects `null` and **does not guarantee which representative is kept** when elements are equal under `equals` yet differ in reference/non-equality details. Do not rely on iteration order or mutability.

**Choose the API based on the output contract:** merely preventing caller mutation, needing an independent snapshot, picking the first representative, or needing deep immutability. These are distinct goals.

## 17. How `collect` Comprises Supplier, Accumulator, Combiner

Beneath familiar Collectors lies the **accumulation** model. With `Stream.collect(Supplier<R>, BiConsumer<R,T>, BiConsumer<R,R>)`, you can define data collection yourself.

```java
import java.util.ArrayList;
import java.util.Arrays;

class ThreeArguments {
    static void demo() {
        ArrayList<String> values =
            Arrays.asList("A", "B", "C").stream()
                .collect(
                    ArrayList::new, // supplier
                    ArrayList::add, // accumulator
                    ArrayList::addAll // combiner
                );

        System.out.println(values); // [A, B, C]
    }
}
```

Three components:

1. **Supplier:** creates an empty accumulation result.
2. **Accumulator:** adds an element `T` into the accumulation result `R`.
3. **Combiner:** merges **two accumulation results** built from different data partitions.

Model:

```mermaid
flowchart TD
    A["Source Stream<T>"] --> B{"Can split into parts for processing?"}
    B --> C["Accumulator R1"]
    B --> D["Accumulator R2"]
    C --> E["Combiner: merge R1 + R2"]
    D --> E
    E --> F["Result R"]
```

For sequential streams, the implementation may need only one accumulator. For parallel streams, the collector can create multiple **independent** accumulators and then combine them.

### Why Must the Combiner Not Be Omitted?

Wrong:

```java
// WRONG for parallel reduction:
// stream.parallel().collect(
//     ArrayList::new,
//     ArrayList::add,
//     (left, right) -> {}
// );
```

When multiple accumulators exist, a combiner ignoring `right` loses data. A valid combiner for lists merges data from right into left:

```java
(left, right) -> left.addAll(right)
```

This is a `BiConsumer`; `addAll` returns `boolean` yet that result is discarded in a `void`-returning callback context; the lambda expression is valid under Java expression rules.

### Do Not Mutate an External Collection When Running in Parallel

Avoid:

```java
List<String> shared = new ArrayList<>();

// Unsafe when executing in parallel:
// source.parallelStream().forEach(shared::add);
```

`ArrayList` is unsynchronized and callbacks can execute concurrently. Use `collect` so the framework manages accumulation results properly instead of letting multiple threads write to an external list.

## 18. Where Do `Collectors.toCollection` and `Collector.of` Differ?

When the target result **is a `Collection<T>`** accumulated element-by-element via `add`, `toCollection` is usually the simplest option:

```java
LinkedHashSet<String> result = source.stream()
    .collect(Collectors.toCollection(LinkedHashSet::new));
```

Yet not every result is a Collection. Sometimes you want to collect into a **statistics object** or **custom aggregate object**.

A custom collector via `Collector.of`:

```java
import java.util.ArrayList;
import java.util.stream.Collector;

class CustomCollector {
    static <T> Collector<T, ?, ArrayList<T>> arrayListCollector() {
        return Collector.of(
            ArrayList::new,
            ArrayList::add,
            (left, right) -> {
                left.addAll(right);
                return left;
            }
        );
    }
}
```

Differences from three-argument `Stream.collect`:

- `Collector.of(...)` produces a **`Collector` value** that can be passed around, reused, and composed with other collectors.
- The combiner in `Collector.of` is a **`BinaryOperator<A>`**, returning **the merged result**.
- In three-argument `collect(supplier, accumulator, combiner)`, the combiner is a **`BiConsumer<R,R>`**, returning `void`.
- When a **finisher** step is needed to convert the internal accumulator into a different result type, `Collector.of` provides the appropriate overload.

**Do not blindly attach `Collector.Characteristics.CONCURRENT`** to a collector using a non-thread-safe `ArrayList` or `HashSet` just for speed. `CONCURRENT` means the collector supports multiple threads accumulating concurrently into **the same container** under a specific contract; parallel processing with separate containers is a different matter.

## 19. Parallel Collection: Why Must the Supplier Be Independent?

For large sources, you might consider:

```java
List<Integer> result = source.parallelStream()
    .map(n -> n * 2)
    .collect(Collectors.toCollection(ArrayList::new));
```

Here `source` is a `Collection<Integer>` with suitable elements not mutated during traversal.

**Crucial point:** `ArrayList` is not a thread-safe collection, yet a **non-concurrent** collector can still be used in parallel reduction. The framework can accumulate into **separate lists** on each data partition and then merge them with the combiner. There is no rule that "every container used in a parallel collector must be thread-safe".

Conversely:

```java
ArrayList<Integer> shared = new ArrayList<>();

// Violates the independent supplier requirement:
// source.parallelStream().collect(
//     Collectors.toCollection(() -> shared)
// );
```

This can cause concurrent writes to the same list, mixing results across branches or across separate invocations.

### Is It Always Faster Than Sequential?

No. Parallelism has overhead:

- Splitting the source and creating multiple accumulators.
- Coordinating and merging partial results.
- Collection allocations, intermediate memory, and GC pressure.
- Preserving encounter order if the result requires it.
- Resource contention risks when mappers or accumulators have effects.

With a few hundred elements, sequential streams are usually easier to understand and can be faster. With large volumes and independent CPU-heavy work, parallel can pay off; measure on real workloads.

**Being usable on a parallel stream does not mean the collector has the `CONCURRENT` characteristic.** Those are two different questions.

## 20. Associativity and the Laws of Collection

For a collector to behave consistently between sequential and parallel runs, accumulation and combination must satisfy proper equivalence conditions.

Imagine a list of elements split into three parts:

```text
X = [a, b]
Y = [c]
Z = [d, e]
```

We expect merging in both ways:

```text
combine(combine(X, Y), Z)
combine(X, combine(Y, Z))
```

to yield **equivalent results under the collector's semantics**. That is why the merge function must be properly **associative**.

For Lists, order-preserving concatenation is associative:

\[
(X \mathbin{+\!\!+} Y)\mathbin{+\!\!+} Z
=
X\mathbin{+\!\!+}(Y\mathbin{+\!\!+}Z)
\]

where `++` denotes list concatenation, not a Java operator.

Arbitrary arithmetic subtraction is not a valid combiner for many aggregations:

```java
// For counters, this combination is typically wrong:
// (left, right) -> left - right
```

For example `(10 - 3) - 2 = 5`, while `10 - (3 - 2) = 9`. Results can vary depending on how partitions are grouped, breaking reproducibility between sequential and parallel runs.

### Not Just Associativity

A Collector also requires:

- Supplier creates an appropriate **neutral/empty object**.
- Accumulator and combiner are **compatible** in how they interpret data.
- Final result reflects source elements **without loss or duplication** beyond intentional policy.
- If there is a `finisher`, it converts accumulation state into the final result per contract.
- When used with ordered streams, non-`UNORDERED` collectors must respect the corresponding order semantics.

These laws are a practical part of **FP composition and reasoning**, even though accumulation typically uses **controlled** mutation inside the Collector.

## 21. Edge Cases: `null`, Empty Sources, Mutable Data

### 21.1. Empty Source

```java
import java.util.Collections;
import java.util.ArrayList;
import java.util.LinkedHashSet;
import java.util.stream.Collectors;

ArrayList<String> list = Collections.<String>emptyList()
    .stream()
    .collect(Collectors.toCollection(ArrayList::new));

LinkedHashSet<String> set = Collections.<String>emptyList()
    .stream()
    .collect(Collectors.toCollection(LinkedHashSet::new));

// list.isEmpty() == true
// set.isEmpty() == true
```

The supplier must still create **a valid accumulated result**, even when there are zero elements to add.

### 21.2. `null` Has No Single Universal Policy

Different collections have different rules:

- `ArrayList` accepts `null`.
- `HashSet` and `LinkedHashSet` accept a single `null` under their implementation contracts.
- `ArrayDeque`, `PriorityQueue` reject `null`.
- `TreeSet` with natural ordering lacks default null handling suitable in the example.
- `Collectors.toUnmodifiableList`/`toUnmodifiableSet` **reject null**.
- `Stream.toList()` (Java 16+) can retain `null`.

Example:

```java
List<String> source = Arrays.asList("A", null, "B");

ArrayList<String> withNull = source.stream()
    .collect(Collectors.toCollection(ArrayList::new));

// withNull: [A, null, B].
```

Whereas:

```java
// Throws NullPointerException when trying to add null:
// source.stream()
//     .collect(Collectors.toCollection(ArrayDeque::new));
```

**Choose an explicit policy:** drop null via `filter(Objects::nonNull)`, convert null to an absence type (`Optional`), or reject invalid input. Do not implicitly let the target collection decide business rules on your behalf without explanation.

### 21.3. Mutable Data and Non-Interference

With Streams, the source must not undergo **unexpected structural modification** while the pipeline executes. Callbacks like `map`, `filter`, and `sorted` comparators must avoid mutating the source collection or related shared state.

`ConcurrentModificationException` or unpredictable behavior can occur if a source collection is modified during stream traversal; yet the exception is not guaranteed as a safety net in every case. Separate mutation time from processing time or take a snapshot when consistency is required.

## 22. Memory, Time Costs, and Container Selection

Suppose after `map`/`filter`, `n` elements enter the Collector, of which `u` elements are distinct under the container's duplicate relation.

| Collection | Typical insertion cost | Memory holding elements | Properties |
| --- | --- | --- | --- |
| `ArrayList` | Amortized `O(1)` per `add` | `O(n)` | Keeps duplicates, ordered traversal |
| `LinkedList` | `O(1)` when appending at tail | `O(n)` with node overhead | Keeps duplicates, poor random-index access |
| `HashSet` | Expected `O(1)` per `add` | `O(u)` | Deduplicates by hash/equality, unordered |
| `LinkedHashSet` | Expected `O(1)` per `add` | `O(u)` + order links | Deduplicates and keeps insertion order |
| `TreeSet` | `O(log u)` per `add` | `O(u)` | Sorted and deduplicated by comparator |
| `ArrayDeque` | Typically amortized `O(1)` at ends | `O(n)` | Double-ended queue, allows duplicates |
| `PriorityQueue` | Typically `O(log n)` per insertion | `O(n)` | Polls by priority, iteration unsorted |

These are **typical orders of magnitude**, not hard guarantees across all data, OSes, or JDK versions. Costs also depend on hash codes, comparators, element sizes, parallel sources, and JIT optimizations.

### Filtering Earlier to Reduce Collection Volume

```java
ArrayList<Order> paid = orders.stream()
    .filter(Order::isPaid)
    .collect(Collectors.toCollection(ArrayList::new));
```

Here `Order` and `isPaid` are hypothetical business types/methods. If the filter is pure and the contract permits, filtering beforehand sends fewer elements into the container, reducing memory for the result.

### Pushing Work to the Data Source When Appropriate

If data resides in a DB, a query with `WHERE`, `ORDER BY`, `DISTINCT`, `LIMIT` can avoid transferring all records into the application. However, **SQL semantics** for null, collation, and deduplication may differ from Java `equals`/`Comparator`; verify equivalence before optimizing.

**Do not "optimize" simply by changing `List` to `Set`:** changing collections can drop duplicates and alter ordering, which is a functional change rather than purely a performance change.

## 23. End-to-End Example: Choosing Where to Store Event Results

Suppose an application has event IDs arriving over time:

```java
import java.util.Arrays;
import java.util.List;

List<String> eventIds =
    Arrays.asList("E-3", "E-1", "E-3", "E-2");
```

We need three kinds of output for three different needs.

### A. Record Every Event in Order

```java
ArrayList<String> auditEvents = eventIds.stream()
    .collect(Collectors.toCollection(ArrayList::new));

// [E-3, E-1, E-3, E-2]
```

Use a List because **occurrence counts and order** both matter.

### B. Display Unique Event IDs in Order of First Appearance

```java
LinkedHashSet<String> firstSeenIds = eventIds.stream()
    .collect(Collectors.toCollection(LinkedHashSet::new));

// [E-3, E-1, E-2]
```

Use `LinkedHashSet` to **deduplicate** while preserving first-seen order.

### C. Export Unique Event IDs in Alphabetical Order

```java
TreeSet<String> sortedIds = eventIds.stream()
    .collect(Collectors.toCollection(TreeSet::new));

// [E-1, E-2, E-3]
```

Use `TreeSet` to get a **unique set** in **sorted order**.

### Diagram Representation

```mermaid
flowchart TD
    A["Input [E-3,E-1,E-3,E-2]"] --> B["toCollection(ArrayList::new)"]
    A --> C["toCollection(LinkedHashSet::new)"]
    A --> D["toCollection(TreeSet::new)"]
    B --> E["[E-3,E-1,E-3,E-2]"]
    C --> F["[E-3,E-1,E-2]"]
    D --> G["[E-1,E-2,E-3]"]
```

**Design lesson:** choosing a container is part of **modeling the business output**. Before picking a Collector, answer whether the system needs **all events**, **unique IDs in recorded order**, or **an ordered ID catalog for lookup**.

If you used `Collectors.toSet()` for both B and C, you would have lost the ordering guarantees both use cases require.

## 24. How to Test a Collector Without Relying on Accidental Implementation Details

A good test checks **the actual contract** rather than passing accidentally on one JDK.

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.LinkedHashSet;
import java.util.Set;
import java.util.TreeSet;
import java.util.stream.Collectors;

class CollectorTests {
    static void demo() {
        java.util.List<String> source =
            Arrays.asList("B", "A", "B", "C");

        ArrayList<String> list = source.stream()
            .collect(Collectors.toCollection(ArrayList::new));

        if (!list.equals(Arrays.asList("B", "A", "B", "C"))) {
            throw new AssertionError("List preserves duplicates");
        }

        LinkedHashSet<String> ordered = source.stream()
            .collect(Collectors.toCollection(LinkedHashSet::new));

        if (!new ArrayList<>(ordered)
                .equals(Arrays.asList("B", "A", "C"))) {
            throw new AssertionError("Insertion order lost");
        }

        TreeSet<String> sorted = source.stream()
            .collect(Collectors.toCollection(TreeSet::new));

        if (!new ArrayList<>(sorted)
                .equals(Arrays.asList("A", "B", "C"))) {
            throw new AssertionError("Sorted order incorrect");
        }

        Set<String> unspecifiedSet = source.stream()
            .collect(Collectors.toSet());

        if (!unspecifiedSet.equals(
                new java.util.HashSet<>(Arrays.asList("A", "B", "C"))
            )) {
            throw new AssertionError("Unexpected set members");
        }
    }
}
```

Crucially, for `Collectors.toSet()`, tests use **`Set.equals` and membership**, **not** comparing iteration order against a fixed array.

### Testing an Empty Source

```java
ArrayList<String> empty = java.util.stream.Stream
    .<String>empty()
    .collect(Collectors.toCollection(ArrayList::new));

if (!empty.isEmpty()) {
    throw new AssertionError("Expected an empty collection");
}
```

### Testing a Comparator Inconsistent with `equals`

```java
TreeSet<String> caseInsensitive = Arrays.asList(
    "Java", "java", "Kotlin"
).stream().collect(Collectors.toCollection(
    () -> new TreeSet<>(String.CASE_INSENSITIVE_ORDER)
));

if (caseInsensitive.size() != 2) {
    throw new AssertionError("Comparator uniqueness incorrect");
}
```

Distinguish **example-based testing** from **general proof**: a small dataset does not guarantee your comparator is transitive, or that a custom Collector merges properly across every parallel partitioning. For custom collectors, add property-based tests, parallel tests, and contract checks.

## 25. Common Misconceptions

| Claim | What to understand correctly |
| --- | --- |
| "`Collectors.toList()` always returns an `ArrayList`." | There is no guarantee on concrete implementation. |
| "`Collectors.toList()` always returns a mutable list." | There is no guarantee on mutability. |
| "`Collectors.toSet()` keeps first-element order." | No guarantee on iteration order or implementation. |
| "Sets are always sorted." | `HashSet` makes no order promise; `TreeSet` sorts by comparator/natural order. |
| "`LinkedHashSet` keeps duplicate elements too." | No; it is a set, keeping one representative per equal group. |
| "`TreeSet` uses `hashCode` to deduplicate." | No. It uses a comparator/natural ordering (`compare == 0`). |
| "`distinct` and `TreeSet` share the same duplicate rule." | Not necessarily: `distinct` uses `equals`, `TreeSet` uses a comparator. |
| "`toCollection` takes an existing collection." | It takes a supplier **that creates a new, empty collection**. |
| "A `shared` variable can be returned from the supplier to save allocations." | Violates independent supplier requirement; fails on parallel/reuse. |
| "Using `ArrayList` in a parallel collector is wrong." | Not by default; non-concurrent collectors can use separate accumulators. |
| "`CONCURRENT` just turns on parallel mode." | No. It requires concurrent accumulation into the same accumulator. |
| "`ArrayDeque` can hold null like `ArrayList`." | No; `ArrayDeque` rejects null. |
| "Iterating `PriorityQueue` always outputs priority order." | No; `poll()` yields elements by priority. |
| "An unmodifiable list is deeply immutable." | No. Element objects may still be mutable. |
| "`Collections.unmodifiableList` always captures a snapshot." | No; it is a view reflecting changes to the backing list. |
| "`Stream.toList()` has existed since Java 8." | No. Introduced in Java 16. |
| "`Collectors.toUnmodifiableList()` accepts null." | No. It rejects null. |
| "Adding via `forEach` to a shared list is a simple parallel collect." | Unsafe when multiple threads write to a mutable list. |
| "Switching List to Set is just a speed optimization." | It can drop duplicates and change business semantics. |

## 26. Self-Check Exercises and Solutions

### Exercise 1. List or Set?

Source `["A","B","A"]`. Must retain **all occurrences** to count events.

**Answer:** Use `collect(Collectors.toList())` or `toCollection(ArrayList::new)` if a concrete `ArrayList` is needed. The result retains three elements.

### Exercise 2. Why Not Cast `toList` to `ArrayList`?

```java
ArrayList<String> result =
    (ArrayList<String>) source.stream()
        .collect(Collectors.toList());
```

**Answer:** `toList` does not guarantee implementation; casting can fail at runtime or depend on the JDK. Use `toCollection(ArrayList::new)` to request it explicitly.

### Exercise 3. Deduplicate While Preserving Insertion Order

Source `["B","A","B","C"]`. Need a set iterating as `["B","A","C"]`.

**Answer:**

```java
LinkedHashSet<String> result = source.stream()
    .collect(Collectors.toCollection(LinkedHashSet::new));
```

Condition: the source has encounter order, such as a `List`.

### Exercise 4. Choosing Natural Ordering

Given an integer stream `[8,3,8,1]`. Want a unique set sorted ascending.

**Answer:**

```java
TreeSet<Integer> result = source.stream()
    .collect(Collectors.toCollection(TreeSet::new));

// [1, 3, 8]
```

### Exercise 5. Case-Insensitive Comparison

`"Java"` and `"java"` should count as one unique key. Is `Collectors.toSet()` sufficient?

**Answer:** No, because `String.equals` is case-sensitive. You can use `toCollection(() -> new TreeSet<>(String.CASE_INSENSITIVE_ORDER))` if a sorted set matches the policy. If all records with original data must be preserved, define how to select the representative.

### Exercise 6. Does `ArrayDeque` Allow Null?

```java
Stream.of("A", null, "B")
    .collect(Collectors.toCollection(ArrayDeque::new));
```

**Answer:** No; adding `null` to `ArrayDeque` throws `NullPointerException`. Filter, transform, or reject null beforehand per the business contract.

### Exercise 7. Where Is the Bug in This Supplier?

```java
ArrayList<String> target = new ArrayList<>();

Collector<String, ?, ArrayList<String>> collector =
    Collectors.toCollection(() -> target);
```

**Answer:** The supplier always returns the same `target` instead of a fresh, empty collection; this can mix data and fail in parallel reduction or when reusing the collector. Use `ArrayList::new`.

### Exercise 8. Which `toList` Is Unmodifiable?

Choose an unmodifiable list collection method on Java 16+, and explain how it differs on Java 8.

**Answer:**

```java
List<String> result = source.stream().toList();
```

`Stream.toList()` was added in Java 16 and disallows modification. Java 8 lacks this method; a copy wrapped in `Collections.unmodifiableList` can be used when needed.

### Exercise 9. Bug in Combiner

Given:

```java
stream.parallel().collect(
    ArrayList::new,
    ArrayList::add,
    (left, right) -> {}
);
```

**Answer:** `right` is ignored, so data from parallel branches can be lost. The combiner must merge both results, e.g., `(left,right) -> left.addAll(right)`.

### Exercise 10. `PriorityQueue` vs. `TreeSet`

Given `[3,1,3,2]`, must retrieve **1,2,3,3** sequentially via `poll`. Which container should be chosen?

**Answer:** `PriorityQueue`, because it allows duplicates and `poll()` returns elements in priority order. `TreeSet` only holds `[1,2,3]`; wrong if both occurrences of `3` must remain. Do not rely on `PriorityQueue`'s iterator order.

### Exercise 11. View vs. Snapshot

```java
List<String> source = new ArrayList<>();
source.add("A");

List<String> view =
    Collections.unmodifiableList(source);

source.add("B");
```

**Answer:** `view` now observes `[A,B]`. To take a snapshot detached from the source structure, use `Collections.unmodifiableList(new ArrayList<>(source))` at snapshot time.

### Exercise 12. Choosing APIs for a Specific Feature

An application needs three results from a stream of order IDs: (a) all occurrences, (b) each ID once in first-appearance order, (c) unique IDs sorted ascending.

**Answer:** (a) List via `toList` or `toCollection(ArrayList::new)`; (b) `LinkedHashSet` via `toCollection`; (c) `TreeSet` via `toCollection`. The three needs have **different output semantics** and should not all be forced into `toSet`.

## 27. Collector Selection Checklist

1. **Need to keep duplicates?** If yes, prefer `List` or queue; if no, define the `Set`'s duplicate relation.
2. **Which ordering matters?** Encounter order, insertion order, comparator order, or order-agnostic?
3. **Must the result type be concrete?** Is `List`/`Set` interface enough or must it be `ArrayList`, `LinkedHashSet`, `TreeSet`?
4. **Must the result be mutable?** Choose `toCollection` with a concrete mutable type or the version-appropriate unmodifiable API.
5. **Can data contain `null`?** Does the target container and collector accept null, or should it be handled beforehand?
6. **Where is key duplication defined?** `equals`/`hashCode` or `Comparator`? Is it consistent with business rules?
7. **Can elements be mutated?** Collecting into a new collection does not guarantee deep immutability.
8. **How does the supplier create containers?** Does it create a **new, empty, independent** container on each call?
9. **Running in parallel?** Do accumulator and combiner satisfy the contract? Is there shared state or side effects?
10. **Is the target a standard collection?** If not, use `Collector.of` or three-argument `collect`.
11. **Is memory cost acceptable?** Retaining `n` elements requires memory; can you filter or limit data first?
12. **Must the result be serialized or passed over an API?** `toList`/`toSet` do not promise serializability; pick appropriate types and codecs.
13. **Relying on unguaranteed order?** Especially with `toSet`, `HashSet`, and unordered streams.
14. **What Java version?** `Stream.toList` is Java 16+, `toUnmodifiable...` is Java 10+, core APIs are Java 8+.
15. **What are tests asserting?** Verify contract properties like order, uniqueness, and mutability per API; do not assert accidental implementation details.

**Conclusion:** `Collectors.toList()` and `Collectors.toSet()` are two quick ways to bring a Stream into **interface-typed results**, yet they deliberately **do not guarantee many implementation details**. When business requirements call for a concrete structure — a mutable `ArrayList`, an encounter-ordered `LinkedHashSet`, a comparator-ordered `TreeSet`, or an `ArrayDeque` queue — `Collectors.toCollection(supplier)` expresses that intent cleanly. In the functional programming model, Collector lets us **isolate accumulation state** inside an explicit boundary, while correctness, ordering, mutability, and performance still depend on **the container's contract and how partial results are combined**. Choose the collection based on the data you need to preserve, not merely because one method has a shorter name.
