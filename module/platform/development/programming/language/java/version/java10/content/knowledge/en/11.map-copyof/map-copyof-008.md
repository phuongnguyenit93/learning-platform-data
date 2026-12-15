# Read-Only Nature of `keySet()`, `values()`, and `entrySet()` on `Map.copyOf`

## Objectives

In Java 10 and later, `Map.copyOf(source)` returns an **unmodifiable Map**. This does not only block `put`, `remove`, or `clear` on the Map itself: the three sets/collections obtained from the result via `keySet()`, `values()`, and `entrySet()` are also **unmodifiable**. In particular, `Map.Entry` objects obtained from `entrySet()` do not allow replacing values with `setValue()`.

After this lesson, you will:

- Know the return type and meaning of each view: `Set<K>`, `Collection<V>`, and `Set<Map.Entry<K,V>>`.
- Distinguish **allowed read operations** from **rejected modification operations**.
- Understand why you cannot modify `Map.copyOf` via a workaround through `Iterator` or `Map.Entry.setValue`.
- Distinguish views of `Map.copyOf` from views on a modifiable `HashMap`, as well as source-backed `Collections.unmodifiableMap`.
- Understand how a mapping snapshot differs from a deep copy of key or value objects.
- Run a Java 17+ program with deterministic results that do not depend on the Map's iteration order.

> These are standard APIs still in effect in modern Java. `Map.copyOf` was introduced in Java 10; the examples use JDK 17 or later.

## 1. Starting from the Result Map of `copyOf`

~~~java
Map<String, Integer> source = new HashMap<>();
source.put("An", 9);
source.put("Binh", 8);

Map<String, Integer> snapshot = Map.copyOf(source);
~~~

`snapshot` is a `Map<String, Integer>` containing the mappings at the time of the call and **does not support operations that modify Map contents**. For example:

~~~java
// The following operations will throw UnsupportedOperationException:
// snapshot.put("Chi", 10);
// snapshot.remove("An");
// snapshot.clear();
~~~

Besides calling methods directly on the Map, Java also lets you read data via:

~~~java
Set<String> keys = snapshot.keySet();
Collection<Integer> scores = snapshot.values();
Set<Map.Entry<String, Integer>> entries = snapshot.entrySet();
~~~

All three are **views of the result Map**. They are not separate mutable collections that can be used to "bypass" the restrictions of `Map.copyOf`.

Terminology note:

- **Unmodifiable Map:** a Map that does not support operations changing its mapping set through its API.
- **View:** an object representing the keys, values, or entries of a Map. A view is linked to **the Map that owns it**.
- **Snapshot from `copyOf`:** the mapping contents of the result Map do not reflect structural edits or mapping replacements on the source Map after copy time.
- **Not a deep copy:** objects used as keys or values can still change state if they themselves are mutable.

## 2. What types do the three views return?

| Method | Return type when Map is `Map<K,V>` | Represented content |
| --- | --- | --- |
| `keySet()` | `Set<K>` | The Map's **unique keys** |
| `values()` | `Collection<V>` | All **values** of the mappings; duplicates possible |
| `entrySet()` | `Set<Map.Entry<K,V>>` | Key/value pairs (entries) |

Example with a source having two keys with the same value:

~~~java
var source = new HashMap<String, Integer>();
source.put("An", 9);
source.put("Binh", 9);
source.put("Chi", 7);

var snapshot = Map.copyOf(source);

System.out.println(snapshot.keySet().size()); // 3
System.out.println(snapshot.values().size()); // 3
System.out.println(snapshot.entrySet().size()); // 3
~~~

`values()` is a **`Collection<V>`**, not a `Set<V>`. The two entries `"An" -> 9` and `"Binh" -> 9` each contribute a `9` element to the values view; duplicate values do not automatically disappear.

The views still support appropriate **read** operations such as:

- `size()`, `isEmpty()`, `contains(...)` with valid arguments.
- Iterating with enhanced `for`, `Iterator`, or `stream()`.
- Accessing `entry.getKey()`, `entry.getValue()` from each `Map.Entry`.
- Aggregations such as `count()`, `filter(...)` on a stream; they do not modify the underlying collection.

However, **the iteration order of `Map.copyOf` is not guaranteed**. Do not write tests or logic depending on the order of `keySet()`, `values()`, `entrySet()`, or `toString()` on the result Map.

## 3. Which operations are prohibited?

### 3.1. `keySet()` disallows removing keys

On a mutable Map like `HashMap`, `keySet().remove(key)` can remove the corresponding mapping. With `Map.copyOf`:

~~~java
var snapshot = Map.copyOf(Map.of("An", 9));

// snapshot.keySet().remove("An");
// Throws UnsupportedOperationException.
~~~

`keySet()` can still read key names with `contains` or iterate, but cannot modify the Map indirectly.

### 3.2. `values()` disallows removing values

~~~java
var snapshot = Map.copyOf(Map.of("An", 9));

// snapshot.values().remove(9);
// Throws UnsupportedOperationException.
~~~

Multiple keys sharing the same value does not change this rule. `values()` lets you **read duplicate values as well**, but does not let you remove a value to delete a mapping.

### 3.3. `entrySet()` disallows removing entries

~~~java
var snapshot = Map.copyOf(Map.of("An", 9));

// snapshot.entrySet().remove(Map.entry("An", 9));
// Throws UnsupportedOperationException.
~~~

The entry set can be used to iterate and analyze data, but does not allow removing entries via `remove` or similar modification operations.

### 3.4. `Map.Entry.setValue()` is also blocked

`Map.Entry<K,V>` has a `setValue(V)` method, yet **not every entry allows calling it successfully**. Entries supplied by `entrySet()` of a Map created by `Map.copyOf` are **unmodifiable**:

~~~java
var snapshot = Map.copyOf(Map.of("An", 9));
var entry = snapshot.entrySet().iterator().next();

System.out.println(entry.getKey());   // An
System.out.println(entry.getValue()); // 9
// entry.setValue(10);                // UnsupportedOperationException
~~~

This is a key point: blocking modification on the Map itself while allowing `entry.setValue` to work would still let Map contents be altered. Hence `Map.copyOf` must block this path as well.

### 3.5. `Iterator.remove()` is not an escape hatch either

~~~java
var snapshot = Map.copyOf(Map.of("An", 9));
var iterator = snapshot.keySet().iterator();

iterator.next();
// iterator.remove(); // UnsupportedOperationException
~~~

Similarly, iterators over `values()` or `entrySet()` do not allow removing elements from the result Map. For bulk modification methods such as `clear()` or `removeIf(...)`, do not rely on modifying the views: views of `Map.copyOf` are unmodifiable. An operation that does not actually change anything may have method-specific handling details, so do not use "trying to remove a nonexistent element" as an immutability test.

## 4. Complete Java 17+ Program

Save to **MapCopyOfViewsDemo.java**:

~~~java
import java.util.Collection;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Set;

public class MapCopyOfViewsDemo {
    private static void rejected(String label, Runnable change) {
        try {
            change.run();
            System.out.println(label + ": allowed");
        } catch (UnsupportedOperationException ex) {
            System.out.println(label + ": UnsupportedOperationException");
        }
    }

    public static void main(String[] args) {
        var source = new LinkedHashMap<String, Integer>();
        source.put("An", 9);
        source.put("Binh", 9);
        source.put("Chi", 7);

        Map<String, Integer> snapshot = Map.copyOf(source);
        Set<String> keys = snapshot.keySet();
        Collection<Integer> values = snapshot.values();
        Set<Map.Entry<String, Integer>> entries = snapshot.entrySet();

        System.out.println("keys size: " + keys.size());
        System.out.println("keys has An: " + keys.contains("An"));
        System.out.println("values size: " + values.size());
        System.out.println(
                "values with 9: "
                        + values.stream().filter(n -> n == 9).count()
        );

        var entryAn = entries.stream()
                .filter(e -> "An".equals(e.getKey()))
                .findFirst()
                .orElseThrow();
        System.out.println("entry An: " + entryAn.getValue());

        rejected("keySet.remove", () -> keys.remove("An"));
        rejected("values.remove", () -> values.remove(9));
        rejected(
                "entrySet.remove",
                () -> entries.remove(Map.entry("Chi", 7))
        );
        rejected("entry.setValue", () -> entryAn.setValue(5));
        rejected("iterator.remove", () -> {
            var it = keys.iterator();
            it.next();
            it.remove();
        });

        // After copying, modify the source Map.
        source.put("An", 10);
        source.remove("Chi");
        source.put("Duong", 8);

        System.out.println("source size: " + source.size());
        System.out.println("source An: " + source.get("An"));
        System.out.println("snapshot size: " + snapshot.size());
        System.out.println("snapshot An: " + snapshot.get("An"));
        System.out.println("snapshot has Chi: " + keys.contains("Chi"));
        System.out.println("snapshot has Duong: " + keys.contains("Duong"));
        System.out.println("source has Duong: " + source.keySet().contains("Duong"));

        // The keySet() view of the mutable source Map allows removing mappings.
        source.keySet().remove("Binh");
        System.out.println("source has Binh: " + source.containsKey("Binh"));
        System.out.println("snapshot has Binh: " + snapshot.containsKey("Binh"));

        // Read-only views do not protect mutable object state inside.
        var builder = new StringBuilder("raw");
        var mutableSource = new HashMap<String, StringBuilder>();
        mutableSource.put("note", builder);
        var mutableSnapshot = Map.copyOf(mutableSource);
        builder.append("-changed");
        System.out.println("mutable value: " + mutableSnapshot.get("note"));
    }
}
~~~

Compile and run:

~~~bash
javac MapCopyOfViewsDemo.java
java MapCopyOfViewsDemo
~~~

Standard output:

~~~text
keys size: 3
keys has An: true
values size: 3
values with 9: 2
entry An: 9
keySet.remove: UnsupportedOperationException
values.remove: UnsupportedOperationException
entrySet.remove: UnsupportedOperationException
entry.setValue: UnsupportedOperationException
iterator.remove: UnsupportedOperationException
source size: 3
source An: 10
snapshot size: 3
snapshot An: 9
snapshot has Chi: true
snapshot has Duong: false
source has Duong: true
source has Binh: false
snapshot has Binh: true
mutable value: raw-changed
~~~

**Why doesn't the output depend on iteration order?** The program only checks counts, membership, and looks up the entry by **key `"An"`**, without calling `iterator().next()` to pick an arbitrary entry and print its key/value (except in the `remove` test, where the retrieved element is not printed). Value `9` appears twice because two different keys point to the same integer value.

The `rejected` method catches `UnsupportedOperationException` for each operation. If an unexpected change succeeded, the program would print `allowed` to expose the expectation failure; when run against a Map created by `copyOf`, all five operations in the example are rejected.

## 5. How do views of `Map.copyOf` differ from views of `HashMap`?

The `keySet`, `values`, and `entrySet` methods exist on the `Map` interface, yet **that does not mean every Map returns read-only views**. Modifiability depends on the specific Map being used.

### Views of a mutable `HashMap` or `LinkedHashMap`

~~~java
var source = new HashMap<String, Integer>();
source.put("An", 9);
source.put("Binh", 8);

var keys = source.keySet();
keys.remove("An");

System.out.println(source.containsKey("An")); // false
~~~

`keys` is a live view on `source` itself. `keys.remove("An")` deletes the mapping in the original Map. Likewise, `values()` and `entrySet()` views from common mutable Maps typically support removing elements/entries per the implementation's contract.

With `HashMap`, `entrySet()` provides entries backed by the Map, so `entry.setValue(newValue)` can also replace mappings in the source. Do not apply that conclusion to `Map.copyOf` because its entries are unmodifiable.

### Views of a `Map.copyOf` result

~~~java
var source = new HashMap<String, Integer>();
source.put("An", 9);

var snapshot = Map.copyOf(source);
var keys = snapshot.keySet();

// keys.remove("An"); // UnsupportedOperationException

source.put("Binh", 8);
System.out.println(keys.contains("Binh")); // false
~~~

`keys` is a view on the **snapshot**, not a view on `source`. Because the result Map does not change mappings with edits to `source`, its view also does not see the `"Binh"` mapping added to the source after copy time.

## 6. Comparison with `Collections.unmodifiableMap`

`Collections.unmodifiableMap(source)` is another current API, yet it usually creates an **unmodifiable view backed by the source**. If another reference mutates the source, the view still sees the changes:

~~~java
var source = new HashMap<String, Integer>();
source.put("An", 9);

var readOnlyView = java.util.Collections.unmodifiableMap(source);
var snapshot = Map.copyOf(source);

source.put("Binh", 8);

System.out.println(readOnlyView.keySet().contains("Binh")); // true
System.out.println(snapshot.keySet().contains("Binh"));     // false
~~~

Both `readOnlyView.keySet()` and `snapshot.keySet()` disallow edits through the view itself. **The difference is that the first view observes the mutable source Map, while the second view observes the Map returned by `copyOf`.**

| Creation method | Modify via `keySet/values/entrySet`? | After modifying source Map via another reference? |
| --- | --- | --- |
| `source.keySet()` from mutable `HashMap` | Can remove mappings | View sees source changes |
| `Collections.unmodifiableMap(source).keySet()` | Disallows modification | View can see source changes |
| `Map.copyOf(source).keySet()` | Disallows modification | Does not reflect later source mapping changes |

`Collections.unmodifiableMap` is not an obsolete API. Choose it when **you need a view that always reflects the source**, and choose `Map.copyOf` when **you need a result Map independent of later source mapping edits**.

## 7. Reading Safely Through Each View

### 7.1. Iterating keys

~~~java
Map<String, Integer> scores = Map.copyOf(Map.of("An", 9, "Binh", 8));

for (var name : scores.keySet()) {
    System.out.println(name);
}
~~~

`name` has static type `String`. The loop is valid, but **the print order of `An` and `Binh` is not guaranteed**; do not predict stdout by order when an example has more than one key.

### 7.2. Aggregating values

~~~java
Map<String, Integer> scores = Map.copyOf(Map.of("An", 9, "Binh", 9));
int total = scores.values().stream().mapToInt(Integer::intValue).sum();

System.out.println(total); // 18
~~~

`values()` contains both `9` values, so the total is 18. This is a **read/compute** operation; it does not alter the Map. Do not replace `values()` with `Set.copyOf(scores.values())` if business logic requires preserving each value's occurrence count: converting to a Set removes duplicate values.

### 7.3. Analyzing key/value pairs

~~~java
Map<String, Integer> scores = Map.copyOf(Map.of("An", 9, "Binh", 8));

var scoreOfAn = scores.entrySet().stream()
        .filter(e -> "An".equals(e.getKey()))
        .map(Map.Entry::getValue)
        .findFirst()
        .orElseThrow();

System.out.println(scoreOfAn); // 9
~~~

`entrySet()` enables `getKey()` and `getValue()`. It fits when you need to inspect **both key and value** in a single pass. Although `Map.Entry` has a `setValue` method, entries from a `copyOf` Map do not support modification.

If you only need the value for one specific key, calling `scores.get("An")` directly is usually clearer and more efficient than scanning all entries.

## 8. "Read-Only" Does Not Mean the Objects Inside Are Immutable

An unmodifiable Map prevents changing **mapping pairs** via the Map API or views. However, if a value is a mutable object, a reference to it still allows changing **that object's state**:

~~~java
var builder = new StringBuilder("raw");
var source = new HashMap<String, StringBuilder>();
source.put("note", builder);

var snapshot = Map.copyOf(source);

builder.append("-changed");
System.out.println(snapshot.get("note")); // raw-changed
~~~

`snapshot.values()` also sees that same `StringBuilder` object after its contents change. That is **not** adding/removing/replacing a mapping in the Map; the Map still has key `"note"` and still points to the same object.

If mutable keys have fields affecting `equals`/`hashCode`, editing those fields after copying can break lookup correctness. Prefer immutable keys and use immutable value objects when the system requires genuinely stable data.

`Map.copyOf` is not a deep clone. Nor should you rely on `==` to test whether the copy allocated a new instance; for a suitably unmodifiable source, `copyOf` may reuse the instance.

## 9. Other Limitations of `Map.copyOf` Still Apply

Besides read-only semantics, `Map.copyOf` has rules to keep in mind:

- Does not accept a **`null` source Map**.
- Does not accept **`null` keys** or **`null` values** in any entry of the source; such cases throw `NullPointerException`.
- Does not commit to **iteration order** of entries, even when the source is a `LinkedHashMap`.
- The result Map does not deep-copy elements; references to key/value objects can still carry mutable state.
- `Map.copyOf` may reuse a suitable unmodifiable Map; therefore, do not build logic relying on **object identity**.

Because neither keys nor values can be `null`, code can safely rely on **values actually present in `snapshot.values()` being non-`null`**. Still, `snapshot.get(key)` can return `null` when the **key is absent**; do not equate the Map prohibiting null values with every `get` call returning a non-null result.

## 10. Common Mistakes in Code Reviews

| Mistake or misconception | Reality | How to fix |
| --- | --- | --- |
| `copy.keySet().remove(k)` to delete a key | Views of a `copyOf` Map are unmodifiable | If a mutable Map is needed, use `new HashMap<>(copy)` |
| `copy.values().remove(v)` to delete an entry | `values()` view is unmodifiable | Modify the mutable source Map before taking a snapshot |
| `copy.entrySet().remove(e)` to delete an entry | Entry set is unmodifiable | Create a mutable copy and then modify |
| `copy.entrySet().iterator().next().setValue(v)` | Entries are also unmodifiable | Use `mutable.put(key, value)` on a mutable Map |
| `iterator.remove()` via a view | Iterator provides no modification path | Only iterate/read views |
| Treating `values()` as a Set | Multiple keys can share the same value | Keep `Collection<V>` type and respect duplicate occurrences |
| Assuming `keySet()` of every Map is read-only | Views on `HashMap` can usually delete mappings | Check the implementation and Map contract |
| Assuming every unmodifiable view is a snapshot | `Collections.unmodifiableMap(source)` can see source edits | Distinguish views from `Map.copyOf` |
| Relying on `entrySet()` iteration order | `Map.copyOf` does not guarantee order | Sort explicitly if order is needed |
| Assuming `copyOf` freezes value objects | Mutable values can still change state | Use immutable keys/values or intentional deep copies |

When you need to modify a Map from `copyOf`, the common pattern is to create a **new mutable copy**, update it, and create another unmodifiable Map:

~~~java
Map<String, Integer> original = Map.copyOf(Map.of("An", 9));

var editable = new HashMap<>(original);
editable.put("Binh", 8);

Map<String, Integer> updated = Map.copyOf(editable);
~~~

`original` remains unchanged in its mappings; `updated` contains both `An` and `Binh`. This is a clearer approach than trying to mutate `original`'s `keySet`, `values`, or `entrySet`.

## 11. Self-Check Questions

Given the following snippet (assuming imports from `java.util`):

~~~java
var source = new HashMap<String, Integer>();
source.put("A", 1);
source.put("B", 1);

var copy = Map.copyOf(source);
var keys = copy.keySet();
var values = copy.values();
var entries = copy.entrySet();

source.put("C", 3);

// A. Is keys.contains("C") true or false?
// B. What is values.size() and the count of value 1?
// C. Does keys.remove("A") delete the entry in copy?
// D. Is entries.iterator().next().setValue(5) valid?
// E. What can source.keySet().remove("A") do?
~~~

**Answers:**

1. **A = `false`**. `keys` is a view of `copy`, whereas `"C"` was only added to the source after creating the copy.
2. **B = 2 elements, with value 1 appearing twice.** `values()` is a Collection and does not deduplicate values.
3. **C = no**. Calling `keys.remove("A")` throws `UnsupportedOperationException`; `copy` still contains `"A"`.
4. **D = no**. Entries obtained from a `copyOf` Map view disallow value replacement; `setValue(5)` throws `UnsupportedOperationException`.
5. **E = deletes the `"A"` mapping from `source`** if the source is a mutable `HashMap`; `copy` still retains the `"A" -> 1` mapping.

Follow-up question: if the two values were the same mutable object instead of integers, would mutating that object's contents be observable through `copy.values()`? **Yes**, because value objects are not deep-copied.

## 12. Summary and References

All three methods provide **read-only** views over the Map returned by `Map.copyOf`:

- **`keySet(): Set<K>`** — reads the set of unique keys; cannot modify the Map through the view.
- **`values(): Collection<V>`** — reads all values, including duplicates; cannot remove mappings through the view.
- **`entrySet(): Set<Map.Entry<K,V>>`** — reads pairs; cannot remove entries or call `setValue` to modify the Map.

The views are attached to the **unmodifiable Map returned by `copyOf`**, not to the mutable source Map. Modifying source mappings after copying does not alter the result Map. However, references to mutable elements still need careful management: "unmodifiable" does not equate to "deeply immutable".

Standard references, applicable to Java 17+:

- [Java SE 17 — `Map`, `copyOf`, `keySet`, `values`, `entrySet` methods](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Map.html)
- [Java SE 17 — `Map.Entry` and `setValue`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Map.Entry.html)
- [Java SE 17 — `HashMap` and backed views](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/HashMap.html)
- [Java SE 17 — `Collections.unmodifiableMap`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Collections.html#unmodifiableMap(java.util.Map))

**Conclusion:** With `Map.copyOf`, not only is the main Map read-only; its `keySet()`, `values()`, `entrySet()` views and the `Map.Entry` instances they supply also disallow changing mappings. Choose `copyOf` to establish an unmodifiable data boundary, and choose a mutable Map when business requirements call for updates.
