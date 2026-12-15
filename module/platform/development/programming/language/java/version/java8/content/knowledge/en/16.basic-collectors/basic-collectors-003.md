# `Collectors.toCollection()` and Choosing Storage Structures (Java 8+)

`Collectors.toCollection(...)` is a **collector** used with `Stream.collect(...)` to gather elements into **a `Collection` type that you explicitly choose**. It is a terminal operation: it consumes the stream, creates the resulting collection, and allows you to use that structure's operations after collection.

This lesson focuses on the practical question: when a stream's result needs to preserve duplicates, deduplicate, preserve encounter order, sort, or behave like a queue, should you choose `ArrayList`, `HashSet`, `LinkedHashSet`, `TreeSet`, `ArrayDeque`, or `EnumSet`? All classes and APIs presented are still supported in modern Java. All main examples use APIs available since Java 8; options introduced in newer Java versions are explicitly noted with their version.

## 1. Why Do We Need `toCollection`?

A stream is not a place for long-term data storage: it describes a processing pipeline and is **consumed exactly once** when a terminal operation like `collect` is called. To use the results in your program, you can gather the processed elements into a collection.

For example, with the same input data:

```java
List<String> words = Arrays.asList("beta", "alpha", "beta", "gamma", "alpha");

ArrayList<String> all = words.stream()
    .collect(Collectors.toCollection(ArrayList::new));

LinkedHashSet<String> uniqueInOrder = words.stream()
    .collect(Collectors.toCollection(LinkedHashSet::new));

TreeSet<String> sortedUnique = words.stream()
    .collect(Collectors.toCollection(TreeSet::new));
```

The three structures produce three different results:

- `ArrayList` → `[beta, alpha, beta, gamma, alpha]`: **keeps every element**, including duplicates, in the encounter order of an ordered stream.
- `LinkedHashSet` → `[beta, alpha, gamma]`: **removes duplicates**, preserving first-seen order.
- `TreeSet` → `[alpha, beta, gamma]`: **removes duplicates and sorts** according to the natural ordering of `String`.

**Key takeaway:** `toCollection` does not decide deduplication rules, iteration order, or how results are accessed; those rules come from **the storage structure** you supply to the collector.

## 2. Mechanism: Providing a Collection Factory

API form:

```java
// Abbreviated signature to explain generic types:
static <T, C extends Collection<T>>
Collector<T, ?, C> toCollection(Supplier<C> collectionFactory)
```

- `T`: the stream element type.
- `C`: the result collection type, which must be a subtype of `Collection<T>`.
- `Supplier<C>`: a function that **creates a new, empty collection** to hold the elements.
- `collect(...)` uses the collector to accept elements, accumulate them into the collection, and merge partial results if needed.

The most common style is a **constructor reference**:

```java
ArrayList<Integer> values = Stream.of(3, 1, 3)
    .collect(Collectors.toCollection(ArrayList::new));
```

Equivalent to passing a lambda that creates a new object:

```java
ArrayList<Integer> values = Stream.of(3, 1, 3)
    .collect(Collectors.toCollection(() -> new ArrayList<>()));
```

These are **two independent examples** (do not declare both `values` variables in the same scope).

If there is a reason to set an initial capacity for `ArrayList`, the factory can also accept configuration:

```java
ArrayList<String> result = words.stream()
    .collect(Collectors.toCollection(() -> new ArrayList<>(64)));
```

The number `64` is the **initial capacity**, not the element count or a maximum limit; the `ArrayList` starts empty and can still grow. Only use this optimization when justified by data scale; by default, `ArrayList::new` is usually sufficient.

**Do not share a pre-created collection as the factory:**

```java
ArrayList<String> shared = new ArrayList<>();

// Violates the factory contract: the same instance could be reused.
 // words.parallelStream().collect(Collectors.toCollection(() -> shared));
```

The collector may invoke the factory **multiple times**, especially in a parallel stream. Each call must produce a **new, empty, independent instance**. Nor does the chosen result structure **automatically become thread-safe** just because the pipeline runs in parallel.

## 3. Storage Structure Selection Table by Requirement

| Primary Requirement | Factory for `toCollection` | Data and Ordering Rules |
| --- | --- | --- |
| List, duplicates allowed, indexed access | `ArrayList::new` | Preserves duplicates and encounter order; fast `get(index)` access |
| Deduplicate, deterministic iteration order not needed | `HashSet::new` | Deduplicates via `equals/hashCode`; no iteration order guarantee |
| Deduplicate while preserving first-seen order | `LinkedHashSet::new` | Deduplicates via `equals/hashCode` and preserves insertion order |
| Unique and sorted set | `TreeSet::new` or lambda passing `Comparator` | Sorts and determines duplicates by comparison |
| Need queue/deque/stack after collecting | `ArrayDeque::new` | Preserves insertion order, allows duplicates, forbids `null` |
| Set of values belonging to an `enum` type | `() -> EnumSet.noneOf(Status.class)` | Specialized set for enums; iterates in enum declaration order |

Just remember one rule: **choose the structure based on the operations you will perform after `collect`**, not by the collector's name. For lists with random access, `ArrayList` is usually sensible; for queues/stacks, `ArrayDeque` is usually better suited than `LinkedList`. `LinkedList` is still a supported API, but `get(index)` traverses nodes and is rarely the default choice for those two use cases.

### Common Performance Trade-offs

- `ArrayList`: indexed access is typically `O(1)`; appending at the end is typically `O(1)` amortized; inserting/removing in the middle is typically `O(n)` due to shifting elements.
- `HashSet` and `LinkedHashSet`: `add`/`contains` are typically `O(1)` on average given good hash distribution. `LinkedHashSet` uses extra memory to maintain insertion order.
- `TreeSet`: `add`/`contains`/`remove` are typically `O(log n)` plus comparison cost; in return, data always stays ordered by the comparator.
- `ArrayDeque`: suited for operations at both ends; does not support indexed access like `List`.

These are typical characteristics, not strict runtime promises for every dataset or hardware setup. `collect` always incurs the cost of storing retained elements; if you only need a count, sum, or min/max, you can use an aggregating terminal operation instead of building a large collection.

## 4. When You Need a `List`: Controlling Type and Mutability

`Collectors.toList()` (since Java 8) creates a `List` but **makes no promise** about the concrete implementation class, mutability, serializability, or thread safety of the result. Therefore, do not cast it:

```java
List<String> data = words.stream().collect(Collectors.toList());

// Must not assume:
// ArrayList<String> unsafe = (ArrayList<String>) words.stream()
//     .collect(Collectors.toList());
```

If downstream code needs **a mutable `ArrayList`**, state it explicitly from the start:

```java
ArrayList<String> editable = words.stream()
    .map(String::trim)
    .collect(Collectors.toCollection(ArrayList::new));

editable.add("delta");
editable.remove("beta");
```

These `ArrayList` examples allow duplicates; calling `remove("beta")` removes only **the first occurrence**.

**If an unmodifiable result is needed**, modern Java offers other choices:

| API | Since | Key Contract |
| --- | --- | --- |
| `Collectors.toCollection(ArrayList::new)` | Java 8 | Specifies `ArrayList`, mutable |
| `Collectors.toList()` | Java 8 | Result is `List`, no guarantee on implementation or mutability |
| `Collectors.toUnmodifiableList()` | Java 10 | Unmodifiable `List`; **rejects `null` elements** |
| `Stream.toList()` | Java 16 | Unmodifiable `List`; no promise on concrete implementation class |

Example (use only when running Java 16+):

```java
List<String> view = words.stream().map(String::toUpperCase).toList();
// view.add("NEW"); // Throws UnsupportedOperationException
```

For Java 8, when you want a specific, mutable list type, `toCollection(ArrayList::new)` is a clear choice. An **unmodifiable** list also does not automatically make the **objects inside it** immutable.

## 5. When You Need a `Set`: Duplicates and Iteration Order

### `HashSet`: Deduplicating When Order Is Not Needed

```java
HashSet<String> unique = words.stream()
    .collect(Collectors.toCollection(HashSet::new));
```

`HashSet` uses `equals` and `hashCode` to detect duplicate elements. Iteration order **is not promised**. Do not depend on the order observed in a single run or JDK version.

`Collectors.toSet()` also creates a `Set`, without guaranteeing implementation, mutability, or iteration order. When choosing `HashSet` is a concrete program requirement, `toCollection(HashSet::new)` states the exact intended contract.

### `LinkedHashSet`: Deduplicating While Preserving First-Seen Order

```java
LinkedHashSet<String> firstSeen = words.stream()
    .collect(Collectors.toCollection(LinkedHashSet::new));

System.out.println(firstSeen); // [beta, alpha, gamma]
```

`LinkedHashSet` preserves insertion order. When `"beta"` appears a second time, the set **does not add a new element**, and the existing position of `"beta"` **is not moved to the end** by the duplicate insertion. This is a common choice when you want a unique collection with an easily explainable order.

Note: this rule relies on the **encounter order** of the input stream. `List.stream()` normally has order; a `HashSet.stream()` source does not have a reliable encounter order to preserve the original "appearance order" from a source.

### `TreeSet`: Sorted Set

```java
TreeSet<String> alphabetical = words.stream()
    .collect(Collectors.toCollection(TreeSet::new));

System.out.println(alphabetical); // [alpha, beta, gamma]
```

`TreeSet` uses natural ordering when created with `TreeSet::new`. Elements must be mutually comparable. If you want a custom order, pass a comparator through the factory:

```java
TreeSet<String> byLengthThenName = words.stream()
    .collect(Collectors.toCollection(
        () -> new TreeSet<>(
            Comparator.comparingInt(String::length)
                      .thenComparing(Comparator.naturalOrder())
        )
    ));

System.out.println(byLengthThenName); // [beta, alpha, gamma]
```

The comparator compares length first, then name when lengths are equal. Adding a tie-breaker is important: in `TreeSet`, two elements with `compare(a,b) == 0` are considered **duplicates in the tree's ordering** and only one is kept, even if `equals` says they differ. For `TreeSet` to fully obey `Set` semantics, the comparator should be **consistent with equals** for the data domain. For instance, comparing only `String::length` would treat `"cat"` and `"dog"` as one element and drop a value even though the two strings differ.

Do not use `TreeSet` just to preserve input order: it **re-sorts** the result. If you only want to preserve encounter order after deduplication, `LinkedHashSet` fits the purpose better.

## 6. When You Need a Queue/Deque or an Enum Set

### `ArrayDeque`: Queue, Deque, and Stack

`ArrayDeque` implements `Deque` and can serve as the result of `toCollection` because `Deque` is a `Collection`. It is well suited when the result needs operations at both ends:

```java
ArrayDeque<String> queue = words.stream()
    .collect(Collectors.toCollection(ArrayDeque::new));

String first = queue.peekFirst(); // "beta", does not remove
String removed = queue.removeFirst(); // "beta", removes
queue.addLast("delta");
```

Insertion order is preserved for queue/deque operations, and duplicate elements are accepted. **`ArrayDeque` does not accept `null`**; if the input may contain `null`, clean it explicitly before collecting:

```java
ArrayDeque<String> nonNull = words.stream()
    .filter(Objects::nonNull)
    .collect(Collectors.toCollection(ArrayDeque::new));
```

If you need a queue whose retrieval follows **priority** rather than insertion order, `PriorityQueue` can be used with `toCollection(PriorityQueue::new)`; however, **iterating with an iterator/`toString` is not guaranteed to be sorted**. Only head-removal methods such as `poll()` reflect priority order.

### `EnumSet`: Set of Choices Belonging to an Enum

Example of an application storing distinct stages that have been seen:

```java
enum Stage { NEW, ACTIVE, DONE }

List<Stage> stages = Arrays.asList(Stage.DONE, Stage.NEW, Stage.DONE);

EnumSet<Stage> uniqueStages = stages.stream()
    .collect(Collectors.toCollection(() -> EnumSet.noneOf(Stage.class)));

System.out.println(uniqueStages); // [NEW, DONE]
```

`EnumSet.noneOf(Stage.class)` returns **an empty set for the specific enum type**; do not use a constructor reference `EnumSet::new` because `EnumSet` cannot be instantiated directly that way. `EnumSet` deduplicates and iterates in the **declaration order of the enum constants**, not the stream's encounter order; it does not accept `null`. This type is usually compact and efficient when the value domain is a fixed enum type.

## 7. Using `toCollection` as a Downstream Collector

`toCollection` is not only used directly with `Stream.collect`. It can also be passed as a secondary collector to `groupingBy` to **choose the storage structure of each group**.

```java
List<String> tags = Arrays.asList(
    "blue", "amber", "blue", "black", "apple");

Map<Character, LinkedHashSet<String>> byFirstLetter = tags.stream()
    .collect(Collectors.groupingBy(
        word -> word.charAt(0),
        LinkedHashMap::new,
        Collectors.toCollection(LinkedHashSet::new)
    ));

System.out.println(byFirstLetter);
// {b=[blue, black], a=[amber, apple]}
```

Here there are **two independent decisions**:

1. `LinkedHashMap::new` determines the iteration order of the **groups**: `b` comes before `a` because `"blue"` is encountered first.
2. `LinkedHashSet::new` determines how **elements within each group** are stored: deduplicating while preserving encounter order within the group.

If you specify downstream `toSet()` and do not choose a `Map` type, the program lacks the same ordering guarantees when printing results. This example can compile standalone if placed in an appropriate method with the `import` statements from the program in section 8.

## 8. Complete Program to Run and Compare

Create file **`JavaToCollectionDemo.java`**. The program uses only APIs available since Java 8, so it still runs on JDK 17, 21, 26, and newer compatible versions.

```java
import java.util.*;
import java.util.stream.*;

public class JavaToCollectionDemo {
    enum Stage { NEW, ACTIVE, DONE }

    public static void main(String[] args) {
        List<String> words = Arrays.asList(
                "beta", "alpha", "beta", "gamma", "alpha");

        ArrayList<String> all = words.stream()
                .collect(Collectors.toCollection(ArrayList::new));

        LinkedHashSet<String> firstSeen = words.stream()
                .collect(Collectors.toCollection(LinkedHashSet::new));

        TreeSet<String> sorted = words.stream()
                .collect(Collectors.toCollection(TreeSet::new));

        ArrayDeque<String> queue = words.stream()
                .collect(Collectors.toCollection(ArrayDeque::new));

        System.out.println("ArrayList: " + all);
        System.out.println("LinkedHashSet: " + firstSeen);
        System.out.println("TreeSet: " + sorted);
        System.out.println("Queue peek: " + queue.peekFirst());

        queue.removeFirst();
        System.out.println("Queue after remove: " + queue);

        List<Stage> stages = Arrays.asList(
                Stage.DONE, Stage.NEW, Stage.DONE);
        EnumSet<Stage> uniqueStages = stages.stream()
                .collect(Collectors.toCollection(
                        () -> EnumSet.noneOf(Stage.class)));
        System.out.println("EnumSet: " + uniqueStages);

        TreeSet<String> byLengthThenName = words.stream()
                .collect(Collectors.toCollection(
                        () -> new TreeSet<>(
                                Comparator.comparingInt(String::length)
                                          .thenComparing(Comparator.naturalOrder()))));
        System.out.println("Length + name: " + byLengthThenName);

        all.add("delta");
        System.out.println("Mutable list size: " + all.size());
    }
}
```

Compile and run:

```bash
javac -encoding UTF-8 JavaToCollectionDemo.java
java JavaToCollectionDemo
```

Expected output:

```text
ArrayList: [beta, alpha, beta, gamma, alpha]
LinkedHashSet: [beta, alpha, gamma]
TreeSet: [alpha, beta, gamma]
Queue peek: beta
Queue after remove: [alpha, beta, gamma, alpha]
EnumSet: [NEW, DONE]
Length + name: [beta, alpha, gamma]
Mutable list size: 6
```

Explanation: `ArrayList` keeps all five elements and has `"delta"` added so its size is 6; `LinkedHashSet` keeps first-seen values in input order; `TreeSet` deduplicates and sorts by name; `ArrayDeque` removes `"beta"` from the front and leaves four elements; `EnumSet` iterates in declaration order `NEW, ACTIVE, DONE`; the last set's comparator sorts by length first, then alphabetically.

Each call to `words.stream()` creates **a new stream**. You cannot invoke two terminal operations consecutively on the same already-consumed stream instance.

## 9. Common Mistakes

| Mistake | Consequence and Fix |
| --- | --- |
| Assuming `Collectors.toList()` always returns a mutable `ArrayList` | Not guaranteed by the API; when `ArrayList` is needed, use `toCollection(ArrayList::new)` |
| Using `toSet()`/`HashSet` and relying on display order | No ordering contract; use `LinkedHashSet` to preserve encounter order |
| Choosing `TreeSet` just to remove duplicates | Can change order and drop elements treated as equal by comparator; consider `LinkedHashSet` |
| Putting `null` into `ArrayDeque` or `EnumSet` | Throws `NullPointerException`; clean input data beforehand |
| Putting `null` into `TreeSet` with natural ordering | Usually throws `NullPointerException`; filter `null` or design comparator intentionally |
| Using a supplier that returns the same shared collection | Violates factory contract; must create a **new, empty** instance on every call |
| Wanting encounter order from an inherently unordered source | Cannot guarantee "original order"; ensure an ordered source or sort first |
| Assuming the result collection is thread-safe because `parallelStream()` was used | The pipeline safely merges partial results per collector rules, but the returned collection keeps its own thread-safety semantics |
| Using `toCollection(ArrayList::new)` when only a count is needed | Wastes memory storing elements; use `count()` when only the count is needed |
| Using `PriorityQueue` and expecting `toString()` to be sorted | Heap traversal order is not guaranteed; poll sequentially with `poll()` when priority order is needed |

For parallel streams, standard collectors such as `toCollection` provide the mechanisms to create, accumulate, and combine results; you do not need to create a shared collection manually across worker threads. However, parallel execution has coordination overhead and is not always faster. Once returned, ordinary `ArrayList`, `LinkedHashSet`, `TreeSet`, and `ArrayDeque` instances are **not safe for concurrent modification by multiple threads** without appropriate synchronization.

## 10. Self-Practice and Choosing the Right Structure

Given the source:

```java
List<String> events = Arrays.asList(
    "login", "view", "login", "pay", "view");
```

- Want to store full history including repeated events: choose `toCollection(ArrayList::new)` → `[login, view, login, pay, view]`.
- Want a list of unique event names while keeping first-seen order: choose `toCollection(LinkedHashSet::new)` → `[login, view, pay]`.
- Want unique event names in alphabetical order: choose `toCollection(TreeSet::new)` → `[login, pay, view]`.
- Want to process sequentially in FIFO order: choose `toCollection(ArrayDeque::new)` and use `pollFirst()`; the first element retrieved is `"login"`.
- If the pipeline only needs **the 3 distinct event types**, pick a set collector and call `size()` when you actually need to retain the set; if you only need the count of distinct values, `events.stream().distinct().count()` is more direct.

**Selection rule:** first determine whether duplicates are allowed, whether the order to maintain is encounter order or sorted order, whether post-collection operations are indexed/lookup/queue-head, and whether the result must be mutable. Then choose the right factory for `toCollection`.

### Actively Maintained API References

- [`Collectors.toCollection` — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Collectors.html): factory creating a new collection, encounter-order rules, and `toList` contract.
- [`Stream.toList` — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Stream.html): unmodifiable `List` result (Java 16+).
- [`LinkedHashSet` — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/LinkedHashSet.html): insertion order and duplicate element rules.
- [`TreeSet` — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/TreeSet.html): comparison ordering, uniqueness per comparator.
- [`ArrayDeque` — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/ArrayDeque.html): deque structure and `null` rules.
- [`EnumSet` — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/EnumSet.html): specialized set for enums.
