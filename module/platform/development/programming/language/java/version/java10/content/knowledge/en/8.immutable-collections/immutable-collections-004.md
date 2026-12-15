# Distinguishing `copyOf` from `of` Methods for Read-Only Collections in Java

## Lesson Objectives

Java provides factory methods to create **unmodifiable** collections. `List.of`, `Set.of`, `Map.of`, and `Map.ofEntries` have been supported since Java 9; `List.copyOf`, `Set.copyOf`, and `Map.copyOf` have been supported since Java 10. All remain active APIs in modern Java.

After this lesson, you will know how to:

- Choose `of` when creating a collection from direct values, and `copyOf` when you already have a source `Collection`/`Map`.
- Understand how a `copyOf` snapshot differs from a source-tracking view like `Collections.unmodifiableList`.
- Compare handling of duplicate elements, duplicate keys, `null`, iteration order, and parameter limits.
- Explain why an unmodifiable collection can still contain **modifiable objects**, and why `copyOf` is not a deep copy.
- Write and verify a Java 17+ program with deterministic output.

## 1. Common Ground: Unmodifiable Results

~~~java
var names = List.of("An", "Binh");
var roles = Set.of("USER", "ADMIN");
var scores = Map.of("An", 9, "Binh", 8);
~~~

The results above do not support operations that alter structure or mappings. Calls such as `names.add("Chi")`, `roles.remove("USER")`, or `scores.put("Chi", 10)` throw `UnsupportedOperationException`.

The `copyOf` group also returns unmodifiable collections. The main difference lies in how the data is supplied:

- **`of(...)`** directly accepts the values that form the new collection.
- **`copyOf(source)`** accepts an **existing** collection/map and creates a result containing the corresponding elements/mappings at the time of the call. Subsequent structural changes to the source are not reflected in the result.

Do not call these collections deeply immutable: elements inside can still be mutable objects.

## 2. Comparison Table of `of` and `copyOf`

| Criterion | `List/Set/Map.of` | `List/Set/Map.copyOf` |
| --- | --- | --- |
| Data source | Elements or key/value pairs passed directly | An existing `Collection` (List/Set) or `Map` |
| Return type | `List<E>`, `Set<E>`, `Map<K,V>` | `List<E>`, `Set<E>`, `Map<K,V>` |
| Modifiability of result | Unmodifiable | Unmodifiable |
| Subsequent structural changes to source | No source collection is passed directly | Not reflected |
| `null` element/key/value | Rejected | Rejected, including a `null` source |
| Duplicate elements in List | Allowed | Allowed |
| Duplicate elements in Set | `Set.of` throws `IllegalArgumentException` | `Set.copyOf` deduplicates, does not throw solely for duplicates |
| Duplicate keys in Map | `Map.of`/`Map.ofEntries` throw `IllegalArgumentException` | Source is a `Map`, so it inherently has no duplicate keys |
| Ordering | List follows argument order; Set/Map do not guarantee iteration order | List follows source iteration order; Set/Map do not guarantee iteration order |

For maps with **more than ten fixed pairs**, use `Map.ofEntries(Map.entry(...), ...)`. `Map.of` has overloads for up to ten pairs. Meanwhile, `List.of` and `Set.of` have varargs forms supporting many elements.

## 3. `List.of` and `List.copyOf`

### 3.1. Creating a List Directly with `of`

~~~java
var languages = List.of("Java", "Kotlin", "Go");
System.out.println(languages); // [Java, Kotlin, Go]

var repeated = List.of("A", "A", "B");
System.out.println(repeated.size()); // 3
~~~

`List.of` preserves the exact argument order and **allows duplicate elements**. It does not accept `null`:

~~~java
// List.of("A", null); // Throws NullPointerException at runtime
~~~

Use `List.of` for a fixed list of values already known at the creation site.

### 3.2. Copying from an Existing Collection with `copyOf`

~~~java
var source = new ArrayList<>(List.of("A", "B"));
var snapshot = List.copyOf(source);

source.add("C");

System.out.println(source);   // [A, B, C]
System.out.println(snapshot); // [A, B]
~~~

`List.copyOf(Collection<? extends E>)` returns an unmodifiable `List<E>` containing elements in **the source's iteration order at the time of the call**. If the source is a `Set` without a guaranteed iteration order, the List copy does not guarantee a specific order either.

This is a suitable way to create a list snapshot before handing results to other code.

### 3.3. Distinguishing a Snapshot from an Unmodifiable View

~~~java
var source = new ArrayList<>(List.of("A", "B"));
var snapshot = List.copyOf(source);
var view = Collections.unmodifiableList(source);

source.add("C");

System.out.println(snapshot); // [A, B]
System.out.println(view);     // [A, B, C]
~~~

Both `snapshot` and `view` reject modification operations through themselves. However, `Collections.unmodifiableList(source)` creates a **view** referencing the source: if other code modifies `source`, the view still sees the new data. `List.copyOf` returns a snapshot, which does not reflect those structural changes.

`Collections.unmodifiableList` remains a valid and useful API when you genuinely need an unmodifiable view that always observes the source. Choose based on requirements; do not treat either API as obsolete.

## 4. `Set.of` and `Set.copyOf`: Differences on Duplicate Elements

~~~java
var colors = Set.of("red", "blue");
// Set.of("red", "red"); // Throws IllegalArgumentException
~~~

`Set.of` checks for duplicate elements at creation time. If two arguments are considered equal under `equals`, the factory throws `IllegalArgumentException`; this helps catch duplicate configuration entries.

`Set.copyOf`, on the other hand, accepts a **`Collection`**, including a `List` with duplicate elements:

~~~java
var input = List.of("red", "red", "blue");
var colors = Set.copyOf(input);
System.out.println(colors.size()); // 2
~~~

It keeps one representative for each unique value without throwing an error because the source had duplicates. When distinct objects return `true` for `equals`, Java **does not guarantee keeping the first or last reference**; an arbitrary representative may be kept.

Neither `Set.of` nor `Set.copyOf` **guarantees iteration order**. If ordered display is needed, sort explicitly instead of relying on the print order of a Set.

## 5. `Map.of`, `Map.ofEntries`, and `Map.copyOf`

### 5.1. Creating a Map Directly

~~~java
var config = Map.of("read", 10, "write", 5);

var prices = Map.ofEntries(
    Map.entry("book", 100),
    Map.entry("pen", 20),
    Map.entry("notebook", 50)
);
~~~

`Map.of` is a concise choice for a small number of pairs. `Map.ofEntries` fits larger lists of pairs; you can pass many `Map.entry(k, v)` arguments into the same call.

Both reject `null` keys/values and throw `IllegalArgumentException` if you declare duplicate keys:

~~~java
// Map.of("A", 1, "A", 2); // Throws IllegalArgumentException
~~~

The iteration order of mapping pairs in both factories is not guaranteed.

### 5.2. Copying an Existing Map

~~~java
var source = new LinkedHashMap<String, Integer>();
source.put("An", 9);

var snapshot = Map.copyOf(source);
source.put("Binh", 8);

System.out.println(snapshot.size());    // 1
System.out.println(snapshot.get("An")); // 9
~~~

`Map.copyOf` accepts a `Map<? extends K, ? extends V>` and returns an unmodifiable result with the mappings at call time. Subsequent additions, removals, or value reassignments in the source map do not update the snapshot's mappings.

A valid `Map` already guarantees unique keys, so the input to `Map.copyOf` cannot contain two entries with the same key under the Map contract. Conversely, when listing pairs directly via `Map.of`/`Map.ofEntries`, Java must check for duplicate keys.

`Map.copyOf` also **does not promise to preserve the iteration order** of a source `LinkedHashMap`. If the source contains a `null` key or value, it throws `NullPointerException`.

## 6. Standalone Java 17+ Program

Save the following code to **CopyOfVsOfDemo.java**:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;

public class CopyOfVsOfDemo {
    static final class Box {
        int value;

        Box(int value) {
            this.value = value;
        }
    }

    public static void main(String[] args) {
        var direct = List.of("An", "Binh");

        var source = new ArrayList<>(List.of("An", "Binh"));
        var snapshot = List.copyOf(source);
        var view = Collections.unmodifiableList(source);
        source.add("Chi");

        System.out.println("List.of: " + direct);
        System.out.println("List.copyOf: " + snapshot);
        System.out.println("List view: " + view);
        System.out.println("List.of duplicates: " + List.of("A", "A").size());

        var fromDuplicates = Set.copyOf(List.of("A", "A", "B"));
        System.out.println("Set.copyOf size: " + fromDuplicates.size());

        try {
            Set.of("A", "A");
        } catch (IllegalArgumentException e) {
            System.out.println("Set.of duplicate: IllegalArgumentException");
        }

        var mapSource = new LinkedHashMap<String, Integer>();
        mapSource.put("a", 1);
        var mapCopy = Map.copyOf(mapSource);
        mapSource.put("b", 2);

        System.out.println("Map.copyOf a: " + mapCopy.get("a"));
        System.out.println("Map.copyOf size: " + mapCopy.size());
        System.out.println("Map.of size: " + Map.of("x", 10).size());

        try {
            Map.of("x", 1, "x", 2);
        } catch (IllegalArgumentException e) {
            System.out.println("Map.of duplicate key: IllegalArgumentException");
        }

        try {
            List.copyOf(Arrays.asList("ok", null));
        } catch (NullPointerException e) {
            System.out.println("List.copyOf null: NullPointerException");
        }

        var box = new Box(1);
        var boxes = List.copyOf(List.of(box));
        box.value = 99;
        System.out.println("Mutable element: " + boxes.get(0).value);
    }
}
~~~

Compile and run with JDK 17 or newer from the directory containing the file:

~~~bash
javac CopyOfVsOfDemo.java
java CopyOfVsOfDemo
~~~

Exact output:

~~~text
List.of: [An, Binh]
List.copyOf: [An, Binh]
List view: [An, Binh, Chi]
List.of duplicates: 2
Set.copyOf size: 2
Set.of duplicate: IllegalArgumentException
Map.copyOf a: 1
Map.copyOf size: 1
Map.of size: 1
Map.of duplicate key: IllegalArgumentException
List.copyOf null: NullPointerException
Mutable element: 99
~~~

The example only prints `size()` and queries `get(key)` for Set/Map, so **it does not depend on an unguaranteed iteration order**. The `catch` blocks print the error type, avoiding dependence on implementation-generated message text.

Things to observe:

1. `List.of` creates a list directly from two strings.
2. `List.copyOf` still holds `[An, Binh]` even though `"Chi"` was added to the source; the view sees all three elements.
3. `List.of` keeps duplicates, `Set.copyOf` deduplicates, and `Set.of` throws an error.
4. `Map.copyOf` keeps a snapshot of one mapping after an entry was added to the source map.
5. `List.copyOf` does not accept `null` elements.
6. State changes to the `Box` object are still observable through the `boxes` collection.

## 7. A Snapshot Is Not a Deep Copy

`copyOf` creates a snapshot of **the collection's elements/mappings**; it does not automatically create a deep copy of each referenced object. Elements can change state after copying.

~~~java
// Illustrative code snippet placed inside a method:
var builder = new StringBuilder("old");
var input = new ArrayList<StringBuilder>();
input.add(builder);

var result = List.copyOf(input);
builder.append("-new");

System.out.println(result.get(0)); // old-new
~~~

Although `result.add(...)` is unsupported, the referenced `StringBuilder` is still mutable, and external code can still mutate it. The same applies to objects used as values in `Map.copyOf`. Mutable keys can also cause lookup bugs if properties participating in `equals`/`hashCode` are mutated.

When true immutability is needed at the business layer, use **immutable value objects**, or explicitly copy element state before wrapping in a collection.

## 8. `copyOf` May Reuse an Already Unmodifiable Instance

The name `copyOf` does not guarantee allocating a new object on every call:

~~~java
var original = List.of("A", "B");
var copied = List.copyOf(original);
~~~

If the source is already a suitable unmodifiable collection, the implementation may return the same instance. **Do not use `original == copied` as a check for whether copying worked properly**; compare contents with `equals` when needed. Factory results are *value-based*: do not write logic that depends on their object identity or use them as synchronization locks.

The important guarantee is that the structural content is protected against changes in the source, not that a new instance is allocated.

## 9. Checking `null` Properly

Both groups forbid `null` elements; `Map` forbids `null` keys or values:

~~~java
// All of the lines below throw NullPointerException at runtime:
// List.of("A", null);
// Set.of("A", null);
// Map.of("A", null);
~~~

A source `ArrayList` can contain `null`, but calling `List.copyOf(source)` throws `NullPointerException`. Likewise, `Set.copyOf` with a collection containing `null`, or `Map.copyOf` with a map having a `null` key/value, is invalid. Passing a `null` source directly is also invalid.

If the input has missing data, handle it according to business rules before creating the result: filter invalid elements when allowed, use a type representing missing data, or report an error explicitly. Do not silently replace `null` with a dummy value just to make the factory run.

## 10. Iteration Order and Duplicate Elements

| Factory | Iteration order | Duplicate elements/keys |
| --- | --- | --- |
| `List.of` | Argument order | Allowed |
| `List.copyOf` | Source iteration order at call time | Allowed |
| `Set.of` | Not guaranteed | Throws `IllegalArgumentException` |
| `Set.copyOf` | Not guaranteed | Keeps only one arbitrary representative |
| `Map.of`/`Map.ofEntries` | Not guaranteed | Duplicate key causes `IllegalArgumentException` |
| `Map.copyOf` | Not guaranteed | Source Map has unique keys by contract |

For code using the result of `Set.of` or `Map.copyOf`, avoid tests like `toString().equals("{A=1, B=2}")`, because the order can vary across runs. When computation depends on ordering, establish the order via business rules and test it explicitly.

## 11. Using Generics and `var` When Creating Read-Only Collections

All of these factories are generic. When the source makes its type clear, `var` preserves the appropriate type:

~~~java
var names = List.of("An", "Binh");      // List<String>
var copy = List.copyOf(names);         // List<String>
var uniqueNames = Set.copyOf(names);   // Set<String>
~~~

However, empty factories have no data from which to infer the element type when using `var`:

~~~java
var unknown = List.of();               // List<Object>
var known = List.<String>of();         // List<String>
List<String> alsoKnown = List.of();    // List<String> via target type
~~~

You can use a **type witness** such as `List.<String>of()`, `Set.<String>of()`, or `Map.<String, Integer>of()` when you want to keep `var` and specify the generic type explicitly.

With `copyOf`, the inferred type comes from the source collection/map. Keep the generic declaration of the source accurate and consider writing an explicit variable type when it communicates the API contract better.

## 12. When to Choose Which API?

| Need | Suggested choice | Why |
| --- | --- | --- |
| Ordered list of literals | `List.of(...)` | Concise and preserves argument order |
| A small set of constants needing duplicate detection | `Set.of(...)` | Reports an error if duplicates are declared |
| A small map with fixed pairs | `Map.of(...)` | Pass key/value pairs directly |
| Map with more than 10 fixed pairs | `Map.ofEntries(...)` | Supports a large number of entries |
| Receiving a mutable `List` and needing a snapshot | `List.copyOf(list)` | Independent of source structural changes |
| Receiving a collection with duplicates, wanting only unique values | `Set.copyOf(collection)` | Deduplicates, no guaranteed order |
| Receiving a mutable map and needing a snapshot | `Map.copyOf(map)` | Preserves mappings at call time |
| Wanting a read-only view that always sees source changes | `Collections.unmodifiableList(list)` | Deliberately tracks the original collection |
| Wanting a modifiable collection | `new ArrayList<>(list)`, `new HashMap<>(map)` | These constructors create modifiable collections |

Do not call `List.copyOf` automatically when you only need `List.of` from known values. Also do not call `List.of(source)` to create a snapshot of **the elements** of a `Collection`: if `source` is a `List` and you pass it as a single argument, the result is a `List` containing that `List` itself as **one element**. Use `List.copyOf(source)` when the goal is to copy the elements of the source collection.

## 13. Common Mistakes

**Mistake A — Confusing `Set.copyOf` and `Set.of` on duplicates:** `Set.copyOf(List.of("x","x"))` has one element; `Set.of("x","x")` throws `IllegalArgumentException`. If duplicates are a data error, detect them explicitly before copying.

**Mistake B — Confusing snapshot with view:** `Collections.unmodifiableList(source)` reflects changes in `source`, whereas `List.copyOf(source)` does not reflect structural changes to `source` after the call.

**Mistake C — Thinking `final` is enough to make a collection unmodifiable:**

~~~java
final List<String> list = new ArrayList<>();
list.add("A"); // Valid: final only prevents reassigning the list variable.
~~~

`final` controls reassigning the reference variable, whereas `List.copyOf` controls modifiability of **the resulting collection**.

**Mistake D — Thinking `copyOf` deep-clones:** objects inside can be mutable; a snapshot does not automatically freeze each object's state.

**Mistake E — Relying on Set or Map order:** these factories do not guarantee iteration order; check `size`, `contains`, `get`, or sort when order is needed.

**Mistake F — Thinking `null` can be kept:** both `of` and `copyOf` reject `null` elements/keys/values.

**Mistake G — Thinking `copyOf` always creates a different object:** an already unmodifiable source may be reused; do not rely on `==`.

## 14. Self-Check

Predict the results before checking the answers:

~~~java
var source = new ArrayList<>(List.of("A", "B", "A"));
var list = List.copyOf(source);
var set = Set.copyOf(source);

source.add("C");

// What will list.size() be?
// What will set.size() be?
// Is list.contains("C") true or false?
// Does Set.of("A", "A") return a Set or throw an error?
// Can you be sure Set.copyOf iterates in the order "A", "B"?
~~~

**Answers:** `list.size()` is 3 because List keeps duplicates; `set.size()` is 2 because Set eliminates duplicate values; `list.contains("C")` is `false` since the source change happened after `copyOf`; `Set.of("A", "A")` throws `IllegalArgumentException`; and there is no guarantee that Set iterates in `A`, `B` order.

## 15. Takeaways and Official Documentation

- **`of`**: creates an unmodifiable collection directly from passed-in values.
- **`copyOf`**: creates an unmodifiable result from an existing collection/map; subsequent structural changes to the source do not propagate to the result.
- **List** preserves order and allows duplicates. **Set** eliminates duplicates, while `Set.of` errors on duplicate declarations. **Map** has unique keys, and `Map.of`/`ofEntries` error if duplicate keys are declared.
- Both groups reject `null`, do not create deep copies, and may reuse unmodifiable objects when appropriate.
- Iteration order of `Set.of`, `Set.copyOf`, `Map.of`, `Map.ofEntries`, and `Map.copyOf` is not guaranteed.

Java SE 17 documentation (APIs still supported on current JDKs):

- [`List`: `of` and `copyOf`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/List.html)
- [`Set`: `of` and `copyOf`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Set.html)
- [`Map`: `of`, `ofEntries`, `copyOf`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Map.html)
- [`Collection`: Unmodifiable Collections](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Collection.html)

**Conclusion:** Choose `of` when individual values are known upfront and choose `copyOf` when you want a read-only collection from an existing source. When designing APIs, explicitly consider duplicates, `null`, iteration order, snapshot vs. view, and the mutability of contained elements.