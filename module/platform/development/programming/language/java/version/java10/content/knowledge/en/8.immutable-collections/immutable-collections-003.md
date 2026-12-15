# `List.copyOf`, `Set.copyOf`, and `Map.copyOf` — Creating Unmodifiable Collection Copies (Java 10+)

When an application finishes building a list, set, or map and wants to provide the data for **reading without allowing the recipient to add, remove, or replace elements**, Java has three very useful copy methods: `List.copyOf(...)`, `Set.copyOf(...)`, and `Map.copyOf(...)`. All three were added in **Java 10** and remain standard APIs used in modern Java.

These methods create an **unmodifiable copy** of the collection/map contents at the time of the call. When the source is a modifiable collection, subsequent additions, removals, or mapping changes on the source do not alter the structural contents of the copy. However, this is a **shallow copy**: element objects, keys, and values are not deep-copied.

## 1. The Three Methods and Input Data Types

~~~java
import java.util.List;
import java.util.Set;
import java.util.Map;

// The statements below are examples placed inside a method:
var names = List.copyOf(List.of("An", "Bình"));   // List<String>
var codes = Set.copyOf(List.of("A", "B", "A"));    // Set<String>
var prices = Map.copyOf(Map.of("book", 50));       // Map<String, Integer>
~~~

**API signatures**, in abbreviated form:

~~~java
static <E> List<E> copyOf(Collection<? extends E> coll);
static <E> Set<E> copyOf(Collection<? extends E> coll);
static <K, V> Map<K, V> copyOf(Map<? extends K, ? extends V> map);
~~~

The three signatures above only illustrate the API's types and parameters; they are **not three custom methods to copy into a class**. Note:

- `List.copyOf` accepts a **`Collection`**: it can copy a `List`, `Set`, and other compatible collections; the result is a `List`.
- `Set.copyOf` also accepts a **`Collection`**: it can accept a `List`, including lists containing duplicate values; the result is a `Set`.
- `Map.copyOf` accepts a **`Map`**, not a `Collection` or an arbitrary list of pairs; the result is a `Map`.
- Generic type parameters are preserved based on the data and type-inference context. When using `var` on the left, e.g., `var result = List.copyOf(listOfStrings);`, `result` has static type `List<String>` if the source has type `Collection<String>`.

**Simply having `copyOf` in the name does not guarantee that a new object is always created.** The API may reuse an existing instance if the source is suitable and already unmodifiable. Do not rely on reference equality or a specific implementation class.

## 2. `List.copyOf`: Preserving Iteration Order and Duplicate Elements

`List.copyOf(Collection<? extends E>)` returns an unmodifiable list containing the elements of the source collection in **the source's iteration order at the time of copying**.

~~~java
var source = new java.util.ArrayList<>(
        java.util.List.of("An", "Bình", "An"));

var snapshot = java.util.List.copyOf(source);

System.out.println(snapshot); // [An, Bình, An]

source.add("Chi");
System.out.println(snapshot); // Still [An, Bình, An]
~~~

*The statements above are an illustrative snippet inside a Java method.* `List.copyOf` keeps both occurrences of `"An"` and preserves the order of the `ArrayList`. After `source.add("Chi")`, `snapshot` still has the original three elements.

Calls that mutate the resulting list are rejected:

~~~java
// Suppose snapshot is a List returned by List.copyOf.
// snapshot.add("Dũng");      // Compiles but throws UnsupportedOperationException
// snapshot.remove(0);        // Same
// snapshot.set(0, "Mới");    // Same
~~~

This is a **runtime error** if called, not a compile-time error: the `List` type still declares `add`, `remove`, and `set`; the concrete object returned does not support modification.

Note when the input is not a list: `List.copyOf(someSet)` records **the iterator order of `someSet`** at the time of the call. If `someSet` does not guarantee an order, the result cannot be assumed to be in insertion order or alphabetical order either. If a specific order is desired, sort the data before creating the snapshot.

## 3. `Set.copyOf`: Eliminating Duplicates with No Guaranteed Iteration Order

`Set.copyOf(Collection<? extends E>)` creates an unmodifiable set. Because a `Set` contains only elements that are distinct under equality, duplicate values from a source `List` are collapsed:

~~~java
var input = java.util.List.of("A", "B", "A");
var unique = java.util.Set.copyOf(input);

System.out.println(unique.size());    // 2
System.out.println(unique.contains("A")); // true
System.out.println(unique.contains("B")); // true
~~~

`Set.copyOf` **does not throw an error simply because the source collection has duplicate elements**. According to the API documentation, if multiple objects are considered equal, an arbitrary one among them may be kept; do not rely on which reference is chosen.

This differs from `Set.of("A", "B", "A")`: the direct factory method `Set.of` throws **`IllegalArgumentException`** when arguments are duplicates. For `Set.copyOf`, collapsing duplicate values is defined behavior.

`Set.copyOf` does not guarantee iteration order. Therefore, **do not write tests comparing `unique.toString()` to a fixed order** and do not assume the result preserves the order of a `LinkedHashSet`. If ordering is needed for display, you can convert to a list and sort:

~~~java
var sorted = new java.util.ArrayList<>(unique);
sorted.sort(java.util.Comparator.naturalOrder());
System.out.println(sorted); // [A, B]
~~~

`sorted` itself is a modifiable `ArrayList`. If a sorted yet unmodifiable result is needed, create `var readOnlySorted = java.util.List.copyOf(sorted);`. Choosing `List` here expresses the requirement to preserve order rather than trying to force `Set.copyOf` to promise something it does not guarantee.

## 4. `Map.copyOf`: Capturing Key–Value Pairs

`Map.copyOf(Map<? extends K, ? extends V>)` creates an unmodifiable map with the mappings present at the time of the call. Subsequent changes to key/value mappings in the source do not update the result:

~~~java
var source = new java.util.LinkedHashMap<String, Integer>();
source.put("A", 1);
source.put("B", 2);

var snapshot = java.util.Map.copyOf(source);

source.put("A", 9);
source.put("C", 3);

System.out.println(snapshot.get("A")); // 1
System.out.println(snapshot.size());    // 2
~~~

Operations that modify `snapshot` such as `put`, `remove`, `clear`, and `replace` are unsupported and typically throw `UnsupportedOperationException` if called. You can look up keys, iterate `entrySet()`, `keySet()`, `values()`, and use `Map` read methods.

A `Map` already cannot have two duplicate keys under the `Map` contract, so there is no "merging duplicate keys" step from a valid input `Map`. In contrast, **`Map.of(...)`/`Map.ofEntries(...)`** throw `IllegalArgumentException` if duplicate keys are supplied at creation time.

**`Map.copyOf` does not preserve any ordering guarantee of an input `LinkedHashMap` or `TreeMap`.** The iteration order of the returned map is unspecified. Compare using `get(key)`, `size()`, `equals(...)`, or key/value pairs instead of checking `toString()` against a fixed order.

## 5. How Does a Snapshot Differ from an Unmodifiable View?

Both `copyOf` and the `Collections.unmodifiableList/Set/Map` functions provide read access through an interface that disallows direct modification, but their relationship to the source differs.

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

// Placed inside a method:
var source = new ArrayList<>(List.of("A", "B"));

var view = Collections.unmodifiableList(source);
var snapshot = List.copyOf(source);

source.add("C");

System.out.println(view);     // [A, B, C]
System.out.println(snapshot); // [A, B]
~~~

- **`Collections.unmodifiableList(source)`** creates an unmodifiable *view* over `source`. Anyone holding a reference to `source` can still modify the source, and `view` reflects those changes.
- **`List.copyOf(source)`** creates a structural copy when the source is modifiable, so the copy does not follow subsequent element additions, removals, or replacements.

Similarly, `Collections.unmodifiableSet` and `Collections.unmodifiableMap` are views that cannot be modified directly, whereas `Set.copyOf` and `Map.copyOf` are designed for unmodifiable copies.

Both API families **remain useful and applicable today**. Choose `copyOf` when publishing a snapshot at a specific point in time; choose a view when you want readers to observe changing source data without being able to modify it through that view.

## 6. Structural Unmodifiability Does Not Mean Deep Immutability

`List.copyOf`, `Set.copyOf`, and `Map.copyOf` **do not deep-clone individual objects**. For modifiable reference-type values, the source and the copy can hold the same references.

~~~java
var item = new StringBuilder("old");

var source = new java.util.ArrayList<>(
        java.util.List.of(item));
var snapshot = java.util.List.copyOf(source);

item.append("!");
System.out.println(snapshot.get(0)); // old!
~~~

`snapshot.add(...)` is rejected, but `item.append("!")` modifies the **object** that `snapshot` references, so the read result changes. This does not contradict the copy being unmodifiable: **the list's element structure was not changed**, only the internal state of the element changed.

For `Map.copyOf`, values (*value*) can be modifiable objects. A value of type `List<String>` can still be modified if its concrete API allows it. Mutable keys are even more dangerous: if fields participating in `equals/hashCode` are modified after being used as a map key, lookup operations may no longer work reliably.

When *truly deeply immutable* data is needed for communication between components, design elements/values to be immutable as well (e.g., `String`, records with immutable components) or proactively copy inner objects according to your data model. Using `copyOf` **does not automatically guarantee thread safety** when elements/values are still mutated across multiple threads.

## 7. Rules for `null`, Duplicates, and Order

| Method | Valid source | Allows `null`? | Duplicates | Order |
| --- | --- | --- | --- | --- |
| `List.copyOf(coll)` | `Collection<? extends E>` | No; a `null` element causes `NullPointerException` | Keeps duplicate elements | Preserves the source's iteration order at copy time |
| `Set.copyOf(coll)` | `Collection<? extends E>` | No; a `null` element causes `NullPointerException` | Collapses equal elements, picking an arbitrary representative | Not guaranteed |
| `Map.copyOf(map)` | `Map<? extends K, ? extends V>` | No; a `null` key or value causes `NullPointerException` | Source `Map` has only one mapping per key | Not guaranteed |

**All three methods reject a `null` source**: calling them with a `null` source throws `NullPointerException`.

Intentional error examples — **do not place into a complete runnable program**:

~~~java
// List.copyOf(java.util.Arrays.asList("A", null));
// => NullPointerException due to null element

// Set.copyOf(java.util.Arrays.asList("A", null));
// => NullPointerException due to null element

// var mapWithNull = new java.util.HashMap<String, Integer>();
// mapWithNull.put("A", null);
// Map.copyOf(mapWithNull);
// => NullPointerException due to null value

// java.util.Set.of("A", "A");
// => IllegalArgumentException due to duplicate argument

// java.util.Map.of("A", 1, "A", 2);
// => IllegalArgumentException due to duplicate key
~~~

**Do not confuse the exceptions:** `UnsupportedOperationException` occurs when trying to modify **the created copy**; `NullPointerException` occurs when the source or a source value violates the `null` rule; and `IllegalArgumentException` for duplicates is a rule specific to `Set.of` and `Map.of`, **not** `Set.copyOf`.

## 8. Complete Program and Verifiable `stdout`

Save the following code to **`CopyOfDemo.java`** (a Java 10+-compatible program that works well on JDK 17+):

~~~java
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;

public class CopyOfDemo {
    public static void main(String[] args) {
        var sourceList = new ArrayList<>(List.of("A", "B", "A"));
        var list = List.copyOf(sourceList);

        sourceList.add("C");
        System.out.println("list=" + list);
        System.out.println("sourceList=" + sourceList);

        // Set.copyOf accepts duplicates; the result keeps only 2 values.
        var set = Set.copyOf(List.of("A", "B", "A"));
        System.out.println("setSize=" + set.size());
        System.out.println("setHasA=" + set.contains("A"));
        System.out.println("setHasB=" + set.contains("B"));

        var sourceMap = new LinkedHashMap<String, Integer>();
        sourceMap.put("A", 1);
        sourceMap.put("B", 2);
        var map = Map.copyOf(sourceMap);

        sourceMap.put("A", 9);
        sourceMap.put("C", 3);
        System.out.println("mapA=" + map.get("A"));
        System.out.println("mapSize=" + map.size());

        try {
            list.add("Z");
        } catch (UnsupportedOperationException ex) {
            System.out.println("listAdd=blocked");
        }

        try {
            set.remove("A");
        } catch (UnsupportedOperationException ex) {
            System.out.println("setRemove=blocked");
        }

        try {
            map.put("D", 4);
        } catch (UnsupportedOperationException ex) {
            System.out.println("mapPut=blocked");
        }

        var item = new StringBuilder("old");
        var objects = new ArrayList<>(List.of(item));
        var shallow = List.copyOf(objects);

        item.append("!");
        System.out.println("shallow=" + shallow.get(0));
    }
}
~~~

Compile and run from the terminal in the directory containing the file:

~~~bash
javac CopyOfDemo.java
java CopyOfDemo
~~~

Standard output:

~~~text
list=[A, B, A]
sourceList=[A, B, A, C]
setSize=2
setHasA=true
setHasB=true
mapA=1
mapSize=2
listAdd=blocked
setRemove=blocked
mapPut=blocked
shallow=old!
~~~

Why does `stdout` not print the entire `Set` or `Map` directly? Their iteration order is **not guaranteed**, so the program checks `size()`, `contains(...)`, and `get(...)` to keep the output deterministic across runs.

Step-by-step explanation:

1. `List.copyOf` keeps a copy of the three elements at the time of the call; adding `"C"` to the source does not change the snapshot.
2. `Set.copyOf` collapses both occurrences of `"A"`, so the size is 2.
3. `Map.copyOf` keeps `"A" -> 1` and only the two initial keys, even though the source changed `"A" -> 9` and added `"C"`.
4. All three mutating operations on the copies raise `UnsupportedOperationException` and are caught in their respective `catch` blocks.
5. `StringBuilder` is shared between the source and the snapshot, so editing the element's content is still visible through `List.copyOf`.

## 9. When to Use Them in Applications?

### Defensive Copying When Receiving or Returning Collections

A class can receive a list from outside and keep a snapshot so callers cannot directly mutate internal data structures through the old list:

~~~java
import java.util.List;

public final class CourseCatalog {
    private final List<String> courses;

    public CourseCatalog(List<String> courses) {
        this.courses = List.copyOf(courses);
    }

    public List<String> courses() {
        return courses;
    }
}
~~~

This is **a complete class without a `main` method**; to use it, instantiate `new CourseCatalog(...)` in a program. `List.copyOf(courses)` also rejects a `null` input or `null` elements, helping the class maintain a clear data contract.

For a list of `String` (an immutable type), the snapshot above nicely satisfies the requirement to disallow structural and element-content changes. For a list of modifiable objects, deep copying still needs to be considered if that is the class's contract.

Similarly:

~~~java
// Example inside a method or constructor:
var allowedRoles = Set.copyOf(rolesFromConfig);
var limits = Map.copyOf(limitsFromConfig);
~~~

Assuming `rolesFromConfig` is a `Collection<String>` and `limitsFromConfig` is a `Map<String, Integer>`, neither result follows structural edits to the source after the snapshot is created.

### Building Data First, Finalizing Afterward

~~~java
var buffer = new java.util.ArrayList<String>();
buffer.add("Module A");
buffer.add("Module B");

var published = java.util.List.copyOf(buffer);
// Do not call published.add("Module C");
~~~

This is a common pattern in data processing: the construction phase uses a modifiable collection; at publication time, an unmodifiable collection is created. If data needs to be added later, create a new modifiable collection, update it, and then create a new snapshot; do not directly mutate the old snapshot.

### When Is `copyOf` Not Needed?

When the values are already known directly in code, you can create an unmodifiable collection using:

~~~java
var roles = java.util.Set.of("USER", "ADMIN");
var days = java.util.List.of("Mon", "Tue");
var prices = java.util.Map.of("A", 10, "B", 20);
~~~

`List.of`, `Set.of`, and `Map.of` were added in Java 9 and are still used. They accept values directly; `copyOf` is especially suited when **you already have a source collection/map** and want a structural snapshot of it.

Do not call `copyOf` repeatedly on every access or iteration when unnecessary. For a mutable source, creating a new copy typically incurs a cost proportional to the number of elements or mappings to copy. Choose the snapshot timing deliberately.

## 10. Practical Limitations to Remember

**No guarantee of creating a new object every time.** When the source is already a suitable unmodifiable set/map/list, the implementation may reuse the instance. This is an optimization permitted by the API; do not check `original == copy` to guess whether a snapshot is "proper" or not. For unmodifiable collections provided by factories, the objects are considered *value-based*: prefer `equals` and avoid relying on identity or synchronizing on the instance.

**No guaranteed order for `Set.copyOf`/`Map.copyOf`.** If business logic requires iterating in a fixed order, explicitly design ordered data, such as a list of key–value pairs or an appropriate sorted structure. Do not rely on the output observed on a specific JDK.

**Cannot contain `null`.** If source data may contain `null`, decide on the business rule: drop elements, replace with valid values, or reject the data with an appropriate message before copying. Do not use `copyOf` to silently skip `null` because the API will throw an exception.

**Does not turn nested collections into deeply immutable structures.** If the source is `List<List<String>>`, `List.copyOf(source)` only locks the outer list structure; the inner lists can still be modifiable. You can snapshot level by level when that is required by the data:

~~~java
var mutableRows = new java.util.ArrayList<java.util.List<String>>();
mutableRows.add(new java.util.ArrayList<>(java.util.List.of("A")));

var nested = mutableRows.stream()
        .map(java.util.List::copyOf)
        .toList(); // Java 16+: outer List is unmodifiable

// The inner lists are also unmodifiable Lists via List.copyOf.
~~~

The nested example requires Java 16+ because it uses `Stream.toList()`; the main examples in this lesson do not need this API. Copying level by level only protects up to the point where the innermost elements are also immutable; if elements are mutable objects, they must be handled separately.

**Do not treat "read-only" as automatically thread-safe.** The copy's structure cannot be modified through its API, but mutable elements can still be edited elsewhere. You need to design inner objects and data publication appropriately when multiple threads exist.

## 11. Self-Check

Consider these independent snippets (assuming `import java.util.*;`):

~~~java
// A: Taking a snapshot
var src = new ArrayList<>(List.of(1, 2));
var snap = List.copyOf(src);
src.set(0, 99);

// B: Creating a Set from duplicate data
var unique = Set.copyOf(List.of("X", "X", "Y"));

// C: Map with null data
var m = new HashMap<String, Integer>();
m.put("X", null);
// var bad = Map.copyOf(m);

// D: Mutable element
var item = new StringBuilder("A");
var items = List.copyOf(List.of(item));
item.append("B");
~~~

**Questions:**

1. What is `snap.get(0)` after A?
2. What is `unique.size()` after B? Is the print order guaranteed?
3. If `Map.copyOf(m)` in C is uncommented, what happens?
4. What is `items.get(0).toString()` after D? Can `items.add(...)` be called?

**Answers:**

1. `1`; the snapshot is unaffected by replacing an element in the source.
2. `2`; duplicate `"X"` is collapsed, and the iteration order of the resulting `Set` is not guaranteed.
3. Throws `NullPointerException` because the source map contains a `null` value.
4. `"AB"` because it references the same `StringBuilder`; calling `items.add(...)` is rejected with `UnsupportedOperationException`.

## 12. Summary and References

- **`List.copyOf`**: from `Collection` to an unmodifiable `List`; **preserves iteration order and duplicate elements**.
- **`Set.copyOf`**: from `Collection` to an unmodifiable `Set`; **collapses duplicate values, no guaranteed order**.
- **`Map.copyOf`**: from `Map` to an unmodifiable `Map`; **captures mappings at call time, no guaranteed order**.
- **All three reject a `null` source and `null` contents**; they create a structural snapshot from a mutable source, but only shallow-copy elements/keys/values.
- **`copyOf` differs from `Collections.unmodifiable...`**: a snapshot does not follow structural edits to the source, whereas an unmodifiable view reflects the wrapped source.
- **Do not rely on identity**: results may reuse an existing instance when appropriate.

Official references:

- [Java SE 26 — List.copyOf](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/List.html#copyOf(java.util.Collection))
- [Java SE 26 — Set.copyOf](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Set.html#copyOf(java.util.Collection))
- [Java SE 26 — Map.copyOf](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Map.html#copyOf(java.util.Map))
- [Oracle — Creating Unmodifiable Lists, Sets, and Maps](https://docs.oracle.com/en/java/javase/25/core/creating-immutable-lists-sets-and-maps.html)