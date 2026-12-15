# Relationship Between `copyOf`, Collectors, and Read-Only Data Design (Java 10+)

## 1. The Problem to Solve

Suppose a class receives a configuration list and then returns that list elsewhere. If both sides hold references to the same mutable `ArrayList`, external callers can add or remove elements and change state outside the class's control. Java provides two closely related sets of operations with similar goals but different **starting points**:

- **Already have a `Collection` or `Map`:** use `List.copyOf(source)`, `Set.copyOf(source)`, or `Map.copyOf(source)` to obtain a **structurally unmodifiable** collection isolated from subsequent structural changes to the source.
- **Producing results from a Stream:** use `Collectors.toUnmodifiableList()`, `Collectors.toUnmodifiableSet()`, or `Collectors.toUnmodifiableMap(...)` to **collect and freeze an unmodifiable result** at the end of the pipeline.

The `copyOf` methods and `toUnmodifiable...` collectors were added in **Java 10** and continue to be useful in modern Java. `List.of`/`Set.of`/`Map.of` have existed since Java 9 for collections with known elements; `Stream.toList()` has existed since Java 16 as a shorter option when an unmodifiable list is needed from a Stream. Choose the API based on the input data and output contract, not just the method name.

## 2. Distinguishing “Read-Only”, “Unmodifiable”, and “Immutable”

**Unmodifiable collection** means elements cannot be added, removed, or replaced through that collection object itself; mutating operations throw `UnsupportedOperationException`. This **does not automatically** guarantee that all referenced data inside is immutable.

**Unmodifiable view** is a read-only wrapper around another collection. For example, `Collections.unmodifiableList(source)` blocks `view.add(...)`, yet if someone calls `source.add(...)`, the change typically **appears immediately in the view** because both share the same backing data.

**Unmodifiable snapshot** from `List.copyOf(source)` preserves the contents at copy time: adding/removing elements on `source` afterwards does not alter the `copyOf` result. However, this is only a **shallow copy**: the elements inside are still the same references. If an element is a `StringBuilder` or a bean with setters, mutating that element's state remains visible through both collections.

**Immutability of the entire model** requires that both the container and the objects it exposes are immutable or defensively copied appropriately. A variable declared `final List<T>` only prevents reassigning the variable; it does not make the list or its elements immutable.

## 3. `copyOf`: Freezing an Independent View Away From Source Structural Changes

The three Java 10 methods:

```java
List<E> result = List.copyOf(collection);
Set<E> unique = Set.copyOf(collection);
Map<K, V> lookup = Map.copyOf(map);
```

Important rules:

1. The result forbids structural modifications; `add`/`remove`/`put` on the result are invalid.
2. Both the source and any elements/keys/values cannot be `null`. `copyOf(null)` or a source containing `null` results in `NullPointerException`.
3. `List.copyOf` preserves the iteration order of the source collection **at the time of copying** and allows duplicate elements; if the source is a `Set` with no guaranteed iteration order, the list does not invent a deterministic order either.
4. `Set.copyOf` retains only unique elements according to `equals`; if the source contains duplicates, an arbitrary representative is kept, **without throwing an error for duplicates**. Iteration order of the returned `Set` is not guaranteed.
5. `Map.copyOf` preserves key–value mappings at creation time; it does not promise to preserve the iteration order of a source `LinkedHashMap` or `TreeMap`.
6. If the input is already a suitable unmodifiable collection, the implementation **may reuse the same instance** rather than allocating a copy. Do not use `==`, `System.identityHashCode`, or synchronization locks to reason about the result; compare contents and rely on the API contract.

For example, `List.copyOf(mutableList)` fits receiving data at constructor boundaries, "replace the whole list" setters, configuration snapshots, or creating return values that callers must not mutate. It protects **collection structure**, not mutable objects held inside.

## 4. Collectors: Creating Read-Only Results Directly in a Pipeline

`Stream.collect(...)` gathers filtered/transformed elements into a collection. Java 10 provides:

```java
List<String> names = people.stream()
    .map(Person::name)
    .collect(Collectors.toUnmodifiableList());

Set<String> codes = people.stream()
    .map(Person::code)
    .collect(Collectors.toUnmodifiableSet());

Map<String, Person> byId = people.stream()
    .collect(Collectors.toUnmodifiableMap(Person::id, Function.identity()));
```

The snippet illustrates the idea using a hypothetical `Person` type; replace it with your application's actual class. The main point is that **the pipeline produces an already unmodifiable final result** without needing an extra `List.copyOf(...)` call at the end.

- `toUnmodifiableList()` preserves the Stream's encounter order when one exists and keeps duplicate values; it rejects `null` elements.
- `toUnmodifiableSet()` eliminates duplicate values; an arbitrary representative is kept and iteration order of the resulting set is not guaranteed. `null` elements are rejected.
- `toUnmodifiableMap(keyMapper, valueMapper)` creates a read-only map. If elements produce **duplicate keys** per `equals`, it throws `IllegalStateException`; `null` keys and values are rejected.
- When duplicate keys are a valid business case, use the three-argument overload `toUnmodifiableMap(keyMapper, valueMapper, mergeFunction)` and define a clear merge rule. The merge function should also work properly when the Stream runs in parallel; for example, summing counts is a suitable merge operation.

Word-frequency example requiring duplicate-key handling:

```java
Map<String, Long> counts = Stream.of("java", "go", "java")
    .collect(Collectors.toUnmodifiableMap(
        Function.identity(),
        word -> 1L,
        Long::sum
    ));
// counts.get("java") == 2L
```

If `Long::sum` is omitted, the repeated `"java"` produces two equal keys and the pipeline fails. By contrast, `List.copyOf(existingList)` has **no** duplicate-key resolution step because it does not build a Map from a Stream.

## 5. Comparing Common Approaches

| Need | Approach | Key points to remember |
| --- | --- | --- |
| Declare a few fixed values | `List.of("a", "b")` | Unmodifiable, rejects `null`; since Java 9. |
| Receive an existing collection and freeze data | `List.copyOf(source)` | Structural snapshot, shallow copy; since Java 10. |
| Transform/filter a Stream into a list | `stream.collect(Collectors.toUnmodifiableList())` | Unmodifiable result, rejects `null`; since Java 10. |
| Stream to list on Java 16+ | `stream.toList()` | Unmodifiable, preserves encounter order if present; **not completely identical** to the Java 10 collector regarding `null` constraints. |
| Expose a collection currently updated by its owner | `Collections.unmodifiableList(source)` | View only: changes to `source` can still show through; does not create a snapshot. |
| Need to keep `null` in a read-only snapshot | `Collections.unmodifiableList(new ArrayList<>(source))` | Copy first, wrap in view second; differs from `List.copyOf` in `null` policy. |
| Need to continue editing the list | `new ArrayList<>(source)` | Creates a mutable copy; do not use `copyOf` if the contract requires updates. |

`Collectors.toList()`, `Collectors.toSet()`, and `Collectors.toMap()` **do not guarantee** mutability or unmodifiability in their specification. Do not design APIs based on current implementation behavior. If you want a specific mutable destination, ask for it explicitly: `Collectors.toCollection(ArrayList::new)` or `Collectors.toCollection(LinkedHashSet::new)`. If you want an unmodifiable destination, pick an API that guarantees it.

**Note on `Stream.toList()`:** it was added in Java 16; do not use it if a project still compiles with `--release 10`. This method does not share the same `null`-rejection policy as `Collectors.toUnmodifiableList()`, so do not replace the two APIs mechanically in data flows that may contain `null`. Both return unmodifiable lists, yet you should not assume identical implementation types, object identity, or mutability behavior across all collectors.

## 6. Complete Runnable Example on Java 17+

Create `ReadOnlyCollectionsDemo.java`:

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Map;
import java.util.function.Function;
import java.util.stream.Collectors;
import java.util.stream.Stream;

public class ReadOnlyCollectionsDemo {
    public static void main(String[] args) {
        List<String> source = new ArrayList<>(List.of("java", "spring"));
        List<String> snapshot = List.copyOf(source);
        List<String> view = Collections.unmodifiableList(source);

        source.add("gradle");
        System.out.println("source: " + source);
        System.out.println("snapshot: " + snapshot);
        System.out.println("view: " + view);

        List<String> uppercase = source.stream()
                .map(String::toUpperCase)
                .collect(Collectors.toUnmodifiableList());
        System.out.println("uppercase: " + uppercase);

        List<String> fromStream = source.stream()
                .map(String::toUpperCase)
                .toList();
        System.out.println("Stream.toList: " + fromStream);

        Map<String, Long> frequencies = Stream.of("a", "bb", "a")
                .collect(Collectors.toUnmodifiableMap(
                        Function.identity(),
                        item -> 1L,
                        Long::sum));
        System.out.println("count(a): " + frequencies.get("a"));

        StringBuilder builder = new StringBuilder("initial");
        List<StringBuilder> shallow = List.copyOf(List.of(builder));
        builder.append("-changed");
        System.out.println("element after mutation: " + shallow.get(0));

        try {
            snapshot.add("blocked");
        } catch (UnsupportedOperationException ex) {
            System.out.println("snapshot is unmodifiable");
        }
    }
}
```

Compile and run (two separate commands):

```bash
javac ReadOnlyCollectionsDemo.java
java ReadOnlyCollectionsDemo
```

Exact output:

```text
source: [java, spring, gradle]
snapshot: [java, spring]
view: [java, spring, gradle]
uppercase: [JAVA, SPRING, GRADLE]
Stream.toList: [JAVA, SPRING, GRADLE]
count(a): 2
element after mutation: initial-changed
snapshot is unmodifiable
```

Explanation: `source.add("gradle")` shows up in `view` because the view shares the backing data, whereas `snapshot` still keeps the initial two elements. Both the collector and `Stream.toList()` freeze a list of the three current elements. `StringBuilder` can still be mutated even inside `List.copyOf`, demonstrating that the snapshot is only a shallow copy. The merge function `Long::sum` ensures `"a"` appearing twice does not cause a duplicate-key error.

If you attempt `uppercase.add("X")`, `fromStream.add("X")`, or `frequencies.put("x", 1L)`, the corresponding mutation is rejected with `UnsupportedOperationException`. Never attempt to mutate a collection just to probe its implementation class in application code; rely on the API contract.

## 7. Designing Classes with Read-Only APIs and Defensive Data Handling

Example of a DTO/class holding a list of topics: **copy on input, then directly return the reference to the unmodifiable snapshot**. The following uses Java 10+ APIs without requiring records:

```java
import java.util.Collection;
import java.util.List;

public final class CourseCatalog {
    private final List<String> topics;

    public CourseCatalog(Collection<String> topics) {
        this.topics = List.copyOf(topics);
    }

    public List<String> topics() {
        return topics;
    }
}
```

When callers mutate the collection passed into the constructor, `CourseCatalog` is not structurally altered. When callers receive `topics()`, they cannot `add`/`remove` elements through that list either. Because `String` is immutable, this example also avoids element state mutation risks. If `String` were replaced with `List<MutableUser>`, `List.copyOf` alone **would not be enough**: you would still need to make `MutableUser` an immutable value or convert each element into an appropriate defensive copy.

For nested data, defend **at each layer that must remain immutable**. For instance, in Java 17+, a record with a `List<String>` component can do:

```java
import java.util.List;
import java.util.Objects;

public record Lesson(String title, List<String> tags) {
    public Lesson {
        Objects.requireNonNull(title, "title");
        tags = List.copyOf(tags);
    }
}
```

In this example, `title` and the `tags` elements are immutable `String` values; the constructor protects the `tags` list. If a record contains an array or a mutable object, the `record` keyword itself does **not** perform a deep copy. This is a Java 17+ example; it is not syntax available in Java 10.

A useful strategy is: **compose/mutate using mutable collections internally → normalize/filter data → freeze via `copyOf` or a collector → publish the read-only reference**. If the contents need to change over time, manage the mutable copy internally and publish new snapshots; never mutate a published snapshot directly.

## 8. Common Mistakes and How to Decide

1. **Confusing views with snapshots:** `Collections.unmodifiableList(source)` does not prevent `source` from changing; if isolation is needed, `List.copyOf(source)` expresses intent much more clearly.
2. **Confusing unmodifiable with deeply immutable:** mutable element objects can still be altered; consider immutable value objects, mapping to immutable DTOs, and defensive copying at boundaries.
3. **Ignoring `null`:** `List/Set/Map.copyOf` and `toUnmodifiable...` collectors reject corresponding `null` values. Decide your data policy early: filter out, replace with explicit values, or choose an intentional representation. Do not rely on exceptions as a data-cleaning mechanism.
4. **Hitting duplicate keys when collecting a Map:** `toUnmodifiableMap(k, v)` throws `IllegalStateException`; if duplicates are meaningful, supply a `mergeFunction` matching business rules, or handle duplicates beforehand.
5. **Relying on Set/Map order:** do not depend on the display order of `Set.copyOf`, `Map.copyOf`, or `toUnmodifiableSet/Map`. If order is an API contract, use a `List` or design a representation that explicitly preserves order.
6. **Assuming a new object is always created:** `copyOf` may reuse an unmodifiable instance; do not use object identity to test snapshot behavior.
7. **Repeatedly copying inside loops:** each new snapshot can cost proportional to the number of elements. Accumulate/modify in a local mutable collection, then freeze once at the publishing boundary; measure performance if volumes are large.
8. **Using `Stream.toList()` in Java 10:** this method appeared after Java 10. When compiling for Java 10, use `collect(Collectors.toUnmodifiableList())`.

Quick decision guide: **source is already a collection → `copyOf`; source is a Stream → `toUnmodifiable...`; fixed values → `of`; want a view reflecting source changes → `Collections.unmodifiable...`; need ongoing edits → mutable collection.** Then separately evaluate `null` policy, duplicates, ordering, and **element** immutability.

## 9. Comprehension Self-Check

- You have a `List<User>` where each `User` has setters. Does `List.copyOf(users)` guarantee the class's API is completely immutable? **Not yet**: the list cannot be structurally modified, but `User` state can still be mutated.
- From a Stream containing two objects with the same id, you need a read-only `Map<Id, Count>`. What should you use? **`Collectors.toUnmodifiableMap(idMapper, countMapper, mergeFunction)`**, after deciding how to merge counts.
- You want callers to be unable to modify the result and also unable to see future structural changes to the input list. Choose `Collections.unmodifiableList(source)` or `List.copyOf(source)`? **`List.copyOf(source)`**.
- Should `Set.copyOf(List.of("x", "x"))` throw an error for duplicate elements? **No**, the resulting set simply contains one `"x"`; `Set.of("x", "x")`, on the other hand, throws `IllegalArgumentException`.

## Official API Documentation Still Applicable

- [Oracle Java: Creating Unmodifiable Lists, Sets, and Maps](https://docs.oracle.com/en/java/javase/21/core/creating-immutable-lists-sets-and-maps.html)
- [`List.copyOf`, unmodifiable list contract](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/List.html#copyOf(java.util.Collection))
- [`Collectors` and `toUnmodifiable...` methods](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/stream/Collectors.html)
- [`Stream.toList()`, available since Java 16](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/stream/Stream.html#toList())