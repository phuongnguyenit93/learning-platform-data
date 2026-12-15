# Modification Restrictions Across Map Views When Using the Java 10 Collector

## Objectives

In Java 10, `Collectors.toUnmodifiableMap(...)` collects data from a Stream into an **unmodifiable `Map`**. This rule applies not only to `put()`, `remove()`, or `clear()` on the main Map: the *views* obtained via `keySet()`, `values()`, `entrySet()`, and the returned `Map.Entry` objects also cannot be used to alter mappings.

This knowledge still applies in modern Java. The examples use Java 17 or later and the standard library.

After this lesson, you will be able to:

- Recognize `Collectors.toUnmodifiableMap` and the kind of Map it returns.
- Distinguish the three views `keySet(): Set<K>`, `values(): Collection<V>`, and `entrySet(): Set<Map.Entry<K,V>>`.
- Explain why `remove()`, `Iterator.remove()`, and `Map.Entry.setValue()` cannot bypass unmodifiability.
- Distinguish views of a Map collector from views of a mutable `HashMap`, `Collections.unmodifiableMap`, and a `Map.copyOf` snapshot.
- Recognize the limits of immutability: mutable element objects or nested values can still change state.
- Handle duplicate-key and `null` errors when building a Map with the collector, verified with runnable code.

## 1. Creating an Unmodifiable Map with the Java 10 Collector

Use `Collectors.toUnmodifiableMap` as follows:

~~~java
import java.util.Map;
import java.util.stream.Collectors;
import java.util.stream.Stream;

// Illustrative code snippet inside a method:
Map<String, Integer> scores = Stream.of("An:9", "Binh:8")
        .collect(Collectors.toUnmodifiableMap(
                row -> row.split(":")[0],
                row -> Integer.parseInt(row.split(":")[1])
        ));
~~~

In the example, `scores` contains mappings `"An" -> 9`, `"Binh" -> 8`. Calling `collect(...)` is a Stream terminal operation; the collector builds the resulting Map. The returned Map disallows methods that modify mappings.

Two key overloads of the collector:

~~~java
// Two mapping functions, keys must be unique:
toUnmodifiableMap(keyMapper, valueMapper)

// Adds a merge function when two elements produce the same key:
toUnmodifiableMap(keyMapper, valueMapper, mergeFunction)
~~~

The corresponding generic signatures, abbreviated for readability:

~~~java
static <T, K, U> Collector<T, ?, Map<K, U>>
toUnmodifiableMap(Function<? super T, ? extends K> keyMapper,
                  Function<? super T, ? extends U> valueMapper);

static <T, K, U> Collector<T, ?, Map<K, U>>
toUnmodifiableMap(Function<? super T, ? extends K> keyMapper,
                  Function<? super T, ? extends U> valueMapper,
                  BinaryOperator<U> mergeFunction);
~~~

`T` is the Stream element type, `K` is the key type, and `U` is the Map value type. The result is an unmodifiable `Map<K, U>`. Do not infer a concrete implementation like `HashMap` or an iteration order from this method name.

**Lesson focus:** once the collector returns a Map, view accessor methods do not make that Map mutable.

## 2. Three Views: `keySet`, `values`, `entrySet`

Given `Map<K,V> map`:

| Method | Return Type | Visible Contents | Can It Modify the Collector Map's Mappings? |
| --- | --- | --- | --- |
| `map.keySet()` | `Set<K>` | Set of unique keys | **No** |
| `map.values()` | `Collection<V>` | Values, **may contain duplicates** | **No** |
| `map.entrySet()` | `Set<Map.Entry<K,V>>` | Set of key–value pairs | **No** |

Example:

~~~java
var scores = Stream.of(
        Map.entry("An", 9),
        Map.entry("Binh", 9),
        Map.entry("Chi", 7)
).collect(Collectors.toUnmodifiableMap(
        Map.Entry::getKey,
        Map.Entry::getValue
));

var keys = scores.keySet();     // Set<String>
var values = scores.values();   // Collection<Integer>
var entries = scores.entrySet();// Set<Map.Entry<String, Integer>>

System.out.println(keys.size());   // 3
System.out.println(values.size()); // 3
System.out.println(entries.size());// 3
~~~

Even though `An` and `Binh` share the same score `9`, `values()` still has three elements. **`values()` is not a `Set<V>`** and does not deduplicate values.

These views remain usable for **reading**, such as `size()`, `contains()`, `stream()`, enhanced `for` iteration, and reading `Map.Entry.getKey()` and `getValue()`. However, they do not support altering the mapping set.

## 3. Mutation Paths That Are Blocked

### 3.1. Direct Map mutation

~~~java
var result = Stream.of("A", "B")
        .collect(Collectors.toUnmodifiableMap(
                String::toLowerCase,
                String::length
        ));

// result.put("c", 1); // UnsupportedOperationException
// result.remove("a"); // UnsupportedOperationException
// result.clear();     // UnsupportedOperationException
~~~

With an unmodifiable Map, `put`, `remove`, `replace`, and content-modifying operations are not valid paths.

### 3.2. Mutation through `keySet()`

~~~java
// result.keySet().remove("a");
// UnsupportedOperationException: cannot remove a key to delete a mapping.
~~~

`keySet()` represents the Map's keys, not an independently modifiable Set. With an unmodifiable collector Map, removing keys is forbidden.

### 3.3. Mutation through `values()`

~~~java
// result.values().remove(1);
// UnsupportedOperationException: cannot remove a mapping via a value.
~~~

`values()` allows reading duplicate values, yet does not permit removing entries via `remove` or modifying contents.

### 3.4. Mutation through `entrySet()`

~~~java
// result.entrySet().remove(Map.entry("a", 1));
// UnsupportedOperationException.
~~~

`entrySet()` allows reading and iterating key/value pairs. It is not a mutable collection capable of removing entries from the resulting Map.

### 3.5. Modifying a value via `Map.Entry.setValue()`

Even when simply reading an entry and calling a method on that entry, the Map still cannot be altered:

~~~java
var entry = result.entrySet().stream()
        .filter(e -> e.getKey().equals("a"))
        .findFirst()
        .orElseThrow();

// entry.setValue(10); // UnsupportedOperationException
~~~

`Map.Entry` declares `setValue(V)` on the interface, yet that does not mean every entry object supports it. Entries belonging to a Map created by `toUnmodifiableMap` disallow modification; only `getKey()` and `getValue()` are valid read operations.

### 3.6. Mutation through an Iterator or default methods

~~~java
var iterator = result.keySet().iterator();
iterator.next();
// iterator.remove(); // UnsupportedOperationException
~~~

Iterators from `keySet`, `values`, and `entrySet` cannot be used to remove mappings. Likewise, `removeIf`, `clear`, `replaceAll`, `compute`, or `merge` cannot alter an unmodifiable collector Map.

**Precision note:** for calls that would cause no change (such as removing a nonexistent key), whether an exception is thrown can depend on the specific method's contract; do not test unmodifiability using a *no-op* operation. All error checks in the program below target existing elements and actual mutating operations.

## 4. Complete Java 17+ Program

Save the following code to **UnmodifiableMapViewDemo.java**:

~~~java
import java.util.ArrayList;
import java.util.Collection;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.stream.Collectors;
import java.util.stream.Stream;

public class UnmodifiableMapViewDemo {
    record Score(String user, Integer points) {}

    private static void check(String label, Runnable action) {
        try {
            action.run();
            System.out.println(label + ": allowed");
        } catch (UnsupportedOperationException error) {
            System.out.println(label + ": UnsupportedOperationException");
        }
    }

    public static void main(String[] args) {
        var sourceRows = List.of(
                new Score("an", 9),
                new Score("binh", 9),
                new Score("chi", 7)
        );

        Map<String, Integer> result = sourceRows.stream()
                .collect(Collectors.toUnmodifiableMap(
                        Score::user, Score::points
                ));

        Set<String> keys = result.keySet();
        Collection<Integer> values = result.values();
        Set<Map.Entry<String, Integer>> entries = result.entrySet();

        var entryAn = entries.stream()
                .filter(e -> e.getKey().equals("an"))
                .findFirst()
                .orElseThrow();

        System.out.println("size: " + result.size());
        System.out.println("has an: " + keys.contains("an"));
        System.out.println(
                "score 9 count: "
                        + values.stream().filter(v -> v == 9).count()
        );
        System.out.println("an points: " + entryAn.getValue());

        check("keySet.remove", () -> keys.remove("an"));
        check("values.remove", () -> values.remove(9));
        check(
                "entrySet.remove",
                () -> entries.remove(Map.entry("chi", 7))
        );
        check("entry.setValue", () -> entryAn.setValue(10));
        check("iterator.remove", () -> {
            var iterator = entries.iterator();
            iterator.next();
            iterator.remove();
        });

        var duplicate = List.of(
                new Score("an", 9), new Score("an", 10)
        );

        try {
            duplicate.stream().collect(
                    Collectors.toUnmodifiableMap(
                            Score::user, Score::points
                    )
            );
        } catch (IllegalStateException error) {
            System.out.println("duplicate key: IllegalStateException");
        }

        var merged = duplicate.stream().collect(
                Collectors.toUnmodifiableMap(
                        Score::user, Score::points, Integer::sum
                )
        );
        System.out.println("merged an: " + merged.get("an"));

        try {
            Stream.of(new Score(null, 1)).collect(
                    Collectors.toUnmodifiableMap(
                            Score::user, Score::points
                    )
            );
        } catch (NullPointerException error) {
            System.out.println("null key: NullPointerException");
        }

        try {
            Stream.of(new Score("empty", null)).collect(
                    Collectors.toUnmodifiableMap(
                            Score::user, Score::points
                    )
            );
        } catch (NullPointerException error) {
            System.out.println("null value: NullPointerException");
        }

        var mutable = new LinkedHashMap<String, Integer>();
        mutable.put("old", 1);

        var liveView = Collections.unmodifiableMap(mutable);
        var snapshot = Map.copyOf(mutable);
        mutable.put("new", 2);

        System.out.println(
                "live view new: " + liveView.keySet().contains("new")
        );
        System.out.println(
                "copy new: " + snapshot.keySet().contains("new")
        );

        var bag = new ArrayList<>(List.of("A"));
        var nested = Stream.of(bag).collect(
                Collectors.toUnmodifiableMap(x -> "items", x -> x)
        );
        bag.add("B");
        System.out.println(
                "mutable value size: " + nested.get("items").size()
        );
    }
}
~~~

Compile and run:

~~~bash
javac UnmodifiableMapViewDemo.java
java UnmodifiableMapViewDemo
~~~

Expected output:

~~~text
size: 3
has an: true
score 9 count: 2
an points: 9
keySet.remove: UnsupportedOperationException
values.remove: UnsupportedOperationException
entrySet.remove: UnsupportedOperationException
entry.setValue: UnsupportedOperationException
iterator.remove: UnsupportedOperationException
duplicate key: IllegalStateException
merged an: 19
null key: NullPointerException
null value: NullPointerException
live view new: true
copy new: false
mutable value size: 2
~~~

**How to read the output:**

1. The Map has three keys `an`, `binh`, `chi`; two values equal to `9` coexist in the `values()` view.
2. Every attempted mutation on existing elements throws `UnsupportedOperationException`. There is no way to modify the Map via `entrySet`, `setValue`, or `Iterator.remove`.
3. Two rows sharing key `"an"` on the overload without a merge function throw `IllegalStateException`. With `Integer::sum`, `9` and `10` merge into `19`.
4. Cases where mappers produce a `null` key or value both throw `NullPointerException`.
5. `Collections.unmodifiableMap(mutable)` is a live view over the source Map, whereas `Map.copyOf(mutable)` produces a result unaffected by adding a new key to the source.
6. In `nested`, the outer Map is unmodifiable yet the value is a mutable `ArrayList<String>`; when `bag` gets a new element, the contents observed through the value grow to size 2.

The program **does not depend on Map iteration order**: it uses `size`, `contains`, filtering entries by key, or looking up values by explicit key, avoiding assertions on `Map.toString()` strings.

## 5. Differences from Views of a Mutable Map

The methods `keySet`, `values`, and `entrySet` exist on every `Map`, yet not every Map is unmodifiable. Consider a mutable `HashMap`:

~~~java
var source = new java.util.HashMap<String, Integer>();
source.put("an", 9);
source.put("binh", 8);

var keys = source.keySet();
keys.remove("an");

System.out.println(source.containsKey("an")); // false
~~~

`keys` is a **view backed by the source Map**. Removing a key through the view deletes the source mapping. Similarly, `values().remove(value)` and `entrySet().remove(entry)` are supported for matching elements under `HashMap`'s contract.

`HashMap.entrySet()` also supplies `Map.Entry` instances whose `setValue` updates the mapping, whereas entries from a `toUnmodifiableMap` Map lack this capability.

Do not deduce that "because `Map.Entry` has `setValue`, every entry is mutable." Check **the source providing the entry** and the Map's concrete contract.

| Obtained Object | Can Modify Mappings via View? | Reflects Source Map Being Mutated? |
| --- | --- | --- |
| `source.keySet()` from mutable `HashMap` | Yes | Yes |
| `source.entrySet()` from mutable `HashMap` | Yes | Yes |
| `Collectors.toUnmodifiableMap(...)` then `keySet()` | No | No mutable source Map backs `result`; created mappings are unmodifiable |
| `Collections.unmodifiableMap(source).keySet()` | No | Yes, through the mutable source |
| `Map.copyOf(source).keySet()` | No | Does not reflect mapping changes after copying |

## 6. Comparison with `Collections.unmodifiableMap` and `Map.copyOf`

### 6.1. `Collections.unmodifiableMap`: unmodifiable view

~~~java
var source = new java.util.LinkedHashMap<String, Integer>();
source.put("A", 1);

var view = java.util.Collections.unmodifiableMap(source);
source.put("B", 2);

System.out.println(view.keySet().contains("B")); // true
~~~

You cannot call `view.keySet().remove("A")`, yet `view` still reflects `source.put("B",2)`. It is an **unmodifiable view**, not an independent copy.

### 6.2. `Map.copyOf`: unmodifiable snapshot from a source

~~~java
var source = new java.util.LinkedHashMap<String, Integer>();
source.put("A", 1);

var snapshot = Map.copyOf(source);
source.put("B", 2);

System.out.println(snapshot.keySet().contains("B")); // false
~~~

`Map.copyOf`, also from Java 10, creates an unmodifiable Map holding the mappings at copy time. Views of the copy do not reflect later mapping changes in the source.

### 6.3. `Collectors.toUnmodifiableMap`: building a Map from a Stream

~~~java
var map = Stream.of("A", "B")
        .collect(Collectors.toUnmodifiableMap(
                x -> x, String::length
        ));
~~~

Here there is no need to create a mutable Map first and then wrap or copy it. The collector collects directly from Stream data. The result shares similar unmodifiability properties with respect to **view mutability**, though the creation path differs.

**Choice:** if data is already a `Stream<T>`, `toUnmodifiableMap` is the right tool; if you already have a `Map<K,V>` needing a snapshot, `Map.copyOf` directly expresses the intent; if you intentionally want a read-only view reflecting a mutable Map, `Collections.unmodifiableMap` remains a supported and useful API.

## 7. Duplicate Keys and `null`: Handled During `collect`

The collector's restrictions apply **before** you ever receive a Map to call `keySet` / `values` / `entrySet`.

### 7.1. Duplicate keys in the two-argument overload

~~~java
record Score(String user, int points) {}

var source = List.of(
        new Score("an", 9),
        new Score("an", 10)
);

// Throws IllegalStateException because key "an" repeats:
// source.stream().collect(Collectors.toUnmodifiableMap(
//         Score::user, Score::points
// ));
~~~

If duplicate keys are data errors, the two-argument overload detects them; if a valid merge rule applies, use the overload with `mergeFunction`:

~~~java
var merged = source.stream().collect(
        Collectors.toUnmodifiableMap(
                Score::user,
                Score::points,
                Integer::sum
        )
);

System.out.println(merged.get("an")); // 19
~~~

The result after merging is still an **unmodifiable Map**. The merge function must match business logic; do not default to "keep last value" without a clear reason, especially in pipelines that may run in parallel.

### 7.2. `null` keys and values

`Collectors.toUnmodifiableMap` forbids both **`null` keys** and **`null` values**. If `keyMapper` or `valueMapper` produces `null`, collection throws `NullPointerException` instead of returning a partial Map.

~~~java
// Intentionally demonstrates runtime error:
record Pair(String key, Integer value) {}

var source = List.of(
        new Pair("A", 1),
        new Pair("B", null)
);

// source.stream().collect(Collectors.toUnmodifiableMap(
//         Pair::key, Pair::value
// )); // NullPointerException due to a null value
~~~

To ensure output meets the contract, **validate or filter inputs before collecting** when business rules allow. Avoid turning `null` into fake data just to dodge an exception, as that can corrupt original semantics.

The `Map.of`, `Map.ofEntries`, and `Map.copyOf` factories also forbid `null`, though you should not equate them with the collector: they accept **different arguments or an existing Map**.

## 8. Iteration Order and Value Multiplicity

**No iteration order is guaranteed** for a Map collected with `Collectors.toUnmodifiableMap`. Even if the source Stream is ordered, that does not mean the resulting Map iterates entries in the same order. Avoid testing `result.toString()` as though keys always print in input order.

When ordered display is needed, take the entries, sort them, and create a list for presentation:

~~~java
var result = Stream.of("B", "A")
        .collect(Collectors.toUnmodifiableMap(
                x -> x, String::length
        ));

var sorted = result.entrySet().stream()
        .sorted(Map.Entry.comparingByKey())
        .toList();

System.out.println(sorted.get(0).getKey()); // A
~~~

`Stream.toList()` has existed since Java 16 and returns an unmodifiable List. This is merely a **sorted display List**, not a change to the original Map.

Conversely, **duplicate values still appear multiple times in `values()`** if multiple distinct keys point to them. `values()` is a `Collection<V>`, not a Set. If you need to count entries having a value, use `values().stream().filter(...).count()` without mutating the Map.

## 9. "Read-Only" Does Not Mean Deeply Immutable

Suppose the value is a mutable list:

~~~java
var items = new java.util.ArrayList<>(List.of("A"));
var result = Stream.of(items).collect(
        Collectors.toUnmodifiableMap(x -> "items", x -> x)
);

items.add("B");

System.out.println(result.get("items").size()); // 2
~~~

`result.put(...)` itself and mutations via views are blocked, yet `result.get("items")` still references **the same mutable `ArrayList`**. If values are fetched via `result.values()`, code can still invoke methods on a value object to alter **the inner object**, as long as it does not alter the Map's mapping set.

Therefore:

- An unmodifiable Map protects **the mapping structure**, without deep-cloning keys/values.
- If a value is a mutable object, state changes outside the Map remain visible.
- If a key is mutable and `equals`/`hashCode` depend on mutable state, mutating the key can break lookups.
- When truly immutable values are needed, use immutable value objects or perform intentional copies of objects before collecting.

Especially with nested collectors, inspect **each layer**. For example, `groupingBy(..., toUnmodifiableMap(...))` can create unmodifiable inner Maps/Lists while the outer grouping Map follows `groupingBy`'s contract. One unmodifiable layer does not automatically make enclosing containers or inner objects immutable.

## 10. Workflow for Choosing an Approach in Applications

| Requirement | Approach to Consider | Reason |
| --- | --- | --- |
| Have a Stream, want an unmodifiable Map | `collect(Collectors.toUnmodifiableMap(k, v))` | Creates the Map directly from Stream |
| Have duplicate keys with a clear merge rule | `toUnmodifiableMap(k, v, merge)` | Resolves duplicates per business logic |
| Have an existing mutable Map, want a snapshot | `Map.copyOf(source)` | Mapping copy unaffected by later source edits |
| Need an unmodifiable view seeing source changes | `Collections.unmodifiableMap(source)` | Backed view over source |
| Need a Map supporting add/remove/update after collecting | `collect(Collectors.toMap(k,v,merge, LinkedHashMap::new))` | Explicitly specifies mutable Map type |
| Need to edit a Map already created unmodifiable | `new HashMap<>(result)` then update | Do not try mutating through views |
| Need key order for display | `entrySet().stream().sorted(...).toList()` | Does not depend on collector Map iteration order |
| Need immutability of inner values | Immutable value objects or copy each value | Unmodifiable Map is not a deep copy |

"Create a new copy to update" example:

~~~java
var collected = Stream.of("A", "B")
        .collect(Collectors.toUnmodifiableMap(
                x -> x, String::length
        ));

var editable = new java.util.HashMap<>(collected);
editable.put("C", 1);

var updated = Map.copyOf(editable);
~~~

`collected` retains its original two mappings; `updated` contains three mappings. No operation modifies the views of `collected` directly.

`Collectors.toMap` is also a valid current API, yet overloads without a specified Map type **do not guarantee** mutability or concrete implementation of the result. When a mutable `LinkedHashMap` is definitely needed, supply an explicit `mapFactory` as shown in the table.

## 11. Common Pitfalls

**Pitfall 1 — Thinking `entrySet()` bypasses unmodifiability:** entries of a collector Map do not support `setValue()`. Do not use them to update the Map.

**Pitfall 2 — Thinking `values()` is a Set:** multiple keys can share the same value; `values()` has type `Collection<V>`, so element counting preserves multiplicities.

**Pitfall 3 — Thinking every `Map.keySet()` is read-only:** views from a mutable `HashMap` permit matching removals; always check the backing Map.

**Pitfall 4 — Thinking `Collections.unmodifiableMap(source)` is a snapshot:** it is a view; if the source Map changes through another reference, the view sees it.

**Pitfall 5 — Thinking `toUnmodifiableMap` accepts duplicate keys:** the two-mapper overload throws `IllegalStateException`. Only use a merge function when a clear merge policy exists.

**Pitfall 6 — Thinking `null` is skipped automatically:** the collector forbids `null` keys and values; data must be validated.

**Pitfall 7 — Relying on Map iteration order:** collector Maps make no order guarantee; sort separately.

**Pitfall 8 — Confusing Map unmodifiability with freezing value objects:** mutable inner objects can still change. Additional design is needed for deep immutability.

**Pitfall 9 — Treating `Collectors.toMap` as a promise of a mutable `HashMap`:** when an explicit implementation is needed, use the `toMap` overload with `mapFactory` rather than relying on observation of one JDK.

## 12. Self-Check Exercises

Assuming `java.util.*` and `java.util.stream.*` are imported, predict the answers:

~~~java
var map = Stream.of("A:5", "B:5", "C:8")
        .collect(Collectors.toUnmodifiableMap(
                s -> s.substring(0, 1),
                s -> Integer.parseInt(s.substring(2))
        ));

var keys = map.keySet();
var values = map.values();
var entries = map.entrySet();

// 1. What is keys.size()?
// 2. How many elements equal to 5 are in values?
// 3. Does keys.remove("A") modify the map?
// 4. Does values.remove(5) modify the map?
// 5. Is entrySet().iterator().next().setValue(0) allowed?
// 6. Can you reliably predict the iteration order of keys?
~~~

**Answers:**

1. `keys.size() == 3`, because there are three distinct keys.
2. Two elements equal to `5`, because `A` and `B` have the same value.
3. No. `keys.remove("A")` throws `UnsupportedOperationException`.
4. No. `values.remove(5)` throws `UnsupportedOperationException`.
5. No. Map entries are unmodifiable; `setValue(0)` throws `UnsupportedOperationException`.
6. No. `toUnmodifiableMap` does not guarantee iteration order.

**Follow-up question:** If the value is an `ArrayList<String>`, can you call `map.get(key).add(...)`? The answer depends on whether the **value** `List` is mutable. An unmodifiable Map **does not automatically prevent** mutating the state of a value object.

## 13. Key Takeaways and Official Documentation

- Java 10 introduced **`Collectors.toUnmodifiableMap`**, used to build an unmodifiable Map from a Stream.
- `keySet()`, `values()`, and `entrySet()` of the result are **read-only** and disallow modifying mappings.
- `Map.Entry.setValue()`, `Iterator.remove()`, `keySet.remove()`, `values.remove()`, and `entrySet.remove()` cannot update the resulting Map.
- `values()` can contain multiple occurrences of a value because multiple keys can point to the same value.
- The collector forbids `null` keys/values; the two-mapper overload throws on duplicate keys, while the three-argument overload merges according to a specified policy.
- An unmodifiable Map is not a deep copy; mutable keys/values still require control.
- Distinguish a Map produced by the collector, a Map snapshot via `Map.copyOf`, and a live view via `Collections.unmodifiableMap`.

Official documentation (Java 17+, APIs remain supported):

- [Java SE 17 — `Collectors.toUnmodifiableMap` and `Collectors.toMap`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/stream/Collectors.html)
- [Java SE 17 — `Map.keySet`, `Map.values`, `Map.entrySet`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Map.html)
- [Java SE 17 — `Map.Entry` and `setValue`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Map.Entry.html)
- [Java SE 17 — `Collections.unmodifiableMap`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Collections.html#unmodifiableMap(java.util.Map))

**Conclusion:** When a Stream is collected with `Collectors.toUnmodifiableMap`, all mutation paths through the Map and through its `keySet`, `values`, and `entrySet` views are blocked. Pick the collector matching the right contract and clearly separate unmodifiability of the **Map** from mutability of **objects** referenced by the Map.
