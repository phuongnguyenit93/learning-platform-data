# How Merge Results Affect `Map` Contents When Using Collectors

*Topic: Java 10 — Map Collectors. This lesson focuses on `Collectors.toMap`, `Collectors.toUnmodifiableMap`, `mergeFunction`, and `Map.merge` rules that still apply in Java 17+ and modern Java releases. Examples use Java 17 so you can compile, run, and verify the results.*

## 1. Practical Problem: Multiple Input Elements Sharing One Key

A `Map<K,V>` stores only **one mapping per key**. Yet when converting a dataset into a Map using Streams, multiple records can produce the same key.

Suppose a system has five sales lines:

~~~text
SKU       Quantity
A         2
B         3
A         5
B         1
C         4
~~~

If the key is the SKU, the two `A` lines collide on the same key; so do the two `B` lines. What should the result be?

- **Sum quantities:** `A=7, B=4, C=4`.
- **Keep the first line:** `A=2, B=3, C=4`.
- **Keep the last line:** `A=5, B=1, C=4`.
- **Take the maximum quantity:** `A=5, B=3, C=4`.
- **Remove the key on conflict:** the key is deleted when the merge function returns `null`; a later occurrence can create a new mapping.
- **Keep all lines:** use `groupingBy` to produce `Map<K,List<V>>`, rather than forcing multiple values into a single `V`.

**This is how merge results affect Map contents:** a `mergeFunction` not only determines **the final value**, it can also cause a **key to disappear**, be re-added, or make the result depend on combination order.

## 2. Two Forms of `Collectors.toMap` and the Role of `mergeFunction`

### 2.1. Without specifying a merge function

~~~java
var sales = List.of(
    new Sale("A", 2),
    new Sale("A", 5)
);

// Throws IllegalStateException during collect because key A collides:
var result = sales.stream()
    .collect(Collectors.toMap(Sale::sku, Sale::quantity));
~~~

This is an illustrative snippet inside a class with `record Sale(String sku, int quantity)`, `List`, and `Collectors`; the complete file is in Section 7. The two-argument form:

~~~java
Collectors.toMap(keyMapper, valueMapper)
~~~

fits when **each element produces a unique key**. When two elements produce equal keys according to `equals`, the collector throws `IllegalStateException`. **Even if both values are equal**, a key collision is still treated as an error. Do not expect the collector to automatically keep the first or last record.

### 2.2. With a merge function

~~~java
var totals = sales.stream()
    .collect(Collectors.toMap(
        Sale::sku,
        Sale::quantity,
        Integer::sum
    ));
~~~

The three-argument form:

~~~java
Collectors.toMap(keyMapper, valueMapper, mergeFunction)
~~~

has three roles:

1. `keyMapper` determines the key `K` of the input element (e.g., `Sale::sku`).
2. `valueMapper` determines the value `V` (e.g., `Sale::quantity` returning `int`, boxed to `Integer`).
3. `mergeFunction` takes **two values sharing the same key** to compute **the value to store in place**.

With `Integer::sum`, `A=2` and `A=5` merge into `A=7`. From there, if another `A=4` line arrives, the next merge can compute `7+4=11`.

The four-argument form lets you choose the Map implementation:

~~~java
var totals = sales.stream()
    .collect(Collectors.toMap(
        Sale::sku,
        Sale::quantity,
        Integer::sum,
        LinkedHashMap::new
    ));
~~~

`LinkedHashMap::new` builds a Map whose iteration order follows `LinkedHashMap`'s rules. It does not change the duplicate-key policy: values are still decided by `Integer::sum`.

### 2.3. Type of the merge function

General form:

~~~java
BinaryOperator<V> mergeFunction
~~~

It receives two values of the same type `V` and returns a `V` value, or **can return `null`** if you want the mapping removed under `Map.merge`. For example:

~~~java
(oldValue, newValue) -> oldValue + newValue
(oldValue, newValue) -> oldValue
(oldValue, newValue) -> newValue
(oldValue, newValue) -> Math.max(oldValue, newValue)
~~~

**Do not confuse:** the merge function receives **the old value and the new value**, not the two source `Sale` objects, unless `valueMapper` returns those objects directly. Nor does it receive the key `K`. If handling must depend directly on the key, design the data/value or another processing step to include key info.

## 3. Mechanism: `Map.merge` Governs Which Value Remains

The Javadoc of `Collectors.toMap(keyMapper,valueMapper,mergeFunction)` states that the merge function is used as in `Map.merge(key, value, remappingFunction)`. Understanding this API helps predict the outcome.

On a mutable Map, the rule is straightforward:

- **Key does not yet map to a non-null value:** insert the new value (must be non-null) **without calling** the merge function.
- **Key already maps to a non-null value:** call the function with `oldValue` and `newValue`.
- **Function returns a non-null value:** replace the old mapping with that value.
- **Function returns `null`:** **remove the mapping for the key**; do not store `key -> null`.
- **Another element with the same key arrives after removal:** it can be added back as a new key.

Simulation:

~~~java
Map<String, Integer> map = new HashMap<>();

map.merge("A", 2, Integer::sum); // A absent: A -> 2
map.merge("A", 5, Integer::sum); // A present: A -> 7
map.merge("A", 1, (oldValue, newValue) -> null);
// Removes key A; map.containsKey("A") == false
~~~

This snippet calls the `Map.merge` API directly. `Collectors.toMap` uses the same principle to resolve duplicate keys. It does **not** behave like a `put(key, null)` expression.

### Before/after merge state table

| Map Before | New Record | Merge Function Result | Map After |
| --- | --- | --- | --- |
| `{}` | `A -> 2` | Function not called | `{A=2}` |
| `{A=2}` | `A -> 5` | `2 + 5 = 7` | `{A=7}` |
| `{A=7}` | `A -> 1` | `null` | `{}` |
| `{}` | `A -> 4` | Function not called | `{A=4}` |
| `{A=4}` | `B -> 3` | Function not called | `{A=4,B=3}` |

**Note:** the examples in the table use sequential reasoning to explain behavior. In a parallel pipeline, the collector can create multiple intermediate Maps and merge them; the merge function may be called while combining those Maps. Do not rely on the call count or temporal ordering of merge callbacks to drive side-effecting business logic.

## 4. Merge Policies and Resulting Contents

Suppose:

~~~java
var sales = List.of(
    new Sale("A", 2),
    new Sale("B", 3),
    new Sale("A", 5),
    new Sale("B", 1),
    new Sale("C", 4)
);
~~~

### 4.1. Summing quantities

~~~java
var totals = sales.stream().collect(
    Collectors.toMap(Sale::sku, Sale::quantity, Integer::sum));
~~~

Resulting mappings:

~~~text
A -> 7
B -> 4
C -> 4
~~~

Makes sense for total quantity, total count, or total score when values are additive. For integers in business cases with `int` overflow risk, consider `long` or `Math.addExact`/an appropriate numeric type; do not treat `Integer::sum` as automatic overflow detection.

### 4.2. Keeping the first value

~~~java
var first = sales.stream().collect(
    Collectors.toMap(
        Sale::sku, Sale::quantity,
        (oldValue, newValue) -> oldValue));
~~~

Result in the ordered sequential stream of the example:

~~~text
A -> 2
B -> 3
C -> 4
~~~

This approach fits **only when** business rules require the first value in a well-defined order. Source ordering must be established: for example, data sorted by timestamp or priority sequence. If the source is a `HashSet`, it has no reliable encounter order to interpret "first."

### 4.3. Keeping the last value

~~~java
var last = sales.stream().collect(
    Collectors.toMap(
        Sale::sku, Sale::quantity,
        (oldValue, newValue) -> newValue));
~~~

Result following input List order:

~~~text
A -> 5
B -> 1
C -> 4
~~~

This is a common "later record overwrites earlier record" policy. However, "later" must be established in the data: if the list is not ordered chronologically, using this just because it is named `last` can cause logic bugs.

For data with multiple updates, it is usually better to pick the value with the **highest timestamp/sequence** via an explicit comparator, rather than relying on the arrival order of records in the stream.

### 4.4. Choosing the maximum value

~~~java
var max = sales.stream().collect(
    Collectors.toMap(Sale::sku, Sale::quantity, Integer::max));
~~~

Result:

~~~text
A -> 5
B -> 3
C -> 4
~~~

`Integer::max` fits when picking the highest amount. For multi-field objects, use a clear criterion comparator (and tie-breaker if needed) to select a deterministic outcome.

### 4.5. Concatenating strings

With string data:

~~~java
var contacts = List.of(
    Map.entry("Lan", "111"),
    Map.entry("Lan", "222"),
    Map.entry("Mai", "333")
);

var phones = contacts.stream().collect(
    Collectors.toMap(
        Map.Entry::getKey,
        Map.Entry::getValue,
        (a, b) -> a + ", " + b
    ));
~~~

The Map has key `"Lan"` and value `"111, 222"` in the ordered sequential stream of the example. String concatenation is **not commutative**; reordering the data can change the result. If the goal is to store a **list of multiple contact numbers** rather than an awkward-to-parse string, consider `groupingBy` with downstream `mapping`.

### 4.6. Dropping a mapping when merge returns `null`

~~~java
var removed = List.of(
    new Sale("A", 1),
    new Sale("A", 2)
).stream().collect(Collectors.toMap(
    Sale::sku, Sale::quantity,
    (oldValue, newValue) -> null
));

// removed.containsKey("A") == false
~~~

After `A=1`, the second row `A=2` collides and the function returns `null`: key `A` is **removed**. Now consider:

~~~java
var reinserted = List.of(
    new Sale("A", 1),
    new Sale("A", 2),
    new Sale("B", 3),
    new Sale("A", 4)
).stream().collect(Collectors.toMap(
    Sale::sku, Sale::quantity,
    (oldValue, newValue) -> null
));

// Final Map contains A=4 and B=3.
~~~

Explanation: `A=1` is added; `A=2` removes `A`; `B=3` is added; `A=4` is added back because at that point `A` is no longer in the map. Therefore, **a function returning null does not mean "ban this key forever."**

A "delete on every collision" policy easily leads to surprises, especially with repeated occurrences, parallel runs, or combining multiple intermediate Maps. If business rules truly want "exclude all keys that ever had duplicates," **count or group values first**, and then filter out groups with count greater than one. That is a different policy from `(a,b) -> null`.

## 5. Duplicate Data and Conflict Policies

Many developers assume a collector without `mergeFunction` only fails when **values** differ. In reality, collisions are determined by **keys**:

~~~java
var events = List.of("A", "A");

// Still fails because both produce the same key "A", even though values are also "A":
var map = events.stream().collect(
    Collectors.toMap(s -> s, s -> s));
~~~

This is an illustrative snippet **intentionally causing `IllegalStateException`**, not to be run straight through without catching the exception.

When identical duplicates are acceptable, you can choose:

~~~java
var map = events.stream().collect(
    Collectors.toMap(
        s -> s,
        s -> s,
        (existing, incoming) -> existing));
~~~

However, a rule to "accept identical duplicates yet **reject duplicates with differing contents**" should be expressed explicitly:

~~~java
var map = records.stream().collect(
    Collectors.toMap(
        Record::key,
        Record::value,
        (left, right) -> {
            if (!Objects.equals(left, right)) {
                throw new IllegalArgumentException("Conflicting values for one key");
            }
            return left;
        }
    ));
~~~

This is **contextual pseudocode**: it assumes a data class `Record` with `key()` and `value()`, `Objects` imported, and appropriate detailed error handling. The key message is not to ignore data conflicts merely because the collector technically allows picking one arbitrary value.

**Keys are considered duplicates by `K` equality**, typically involving `equals` and `hashCode` in hash maps, not because display strings look visually similar. Consider normalizing keys (`strip`/case normalization per business rules) **before** feeding them into the collector, if required.

## 6. `null` in `valueMapper` Differs from `null` from `mergeFunction`

Two cases must be strictly separated:

| Where does `null` come from? | Consequence to understand |
| --- | --- |
| `valueMapper` produces `null` and passes it as the value to `Map.merge` | Invalid: `Map.merge` requires the new value to be **non-null**; `Collectors.toMap` with merge can throw `NullPointerException` |
| `mergeFunction` returns `null` during a key conflict | **Removes the mapping** of the key, does not store a null value |
| `keyMapper` produces `null` | Do not rely on it being accepted; depends on map implementation and collector API; define an explicit null-key policy |
| `Collectors.toUnmodifiableMap` with null key/value | **Rejects** null keys/values by the collector's contract |
| `Map.merge(key, null, function)` directly | Throws `NullPointerException` because the new value must be non-null |

Error example when a mapper produces a null value:

~~~java
// Pseudocode illustrating runtime error with a value mapper:
var result = Stream.of("A").collect(Collectors.toMap(
    key -> key,
    key -> (Integer) null,
    Integer::sum
));
// NullPointerException, does not create a Map containing A -> null.
~~~

When null is a valid business value, `toMap` with `Map.merge` is not a mechanism for storing nulls at will. You must pick a policy: exclude records, reject them, model missing state (`Optional` or a dedicated result type), or use an appropriate map workflow with explicit null control.

`Collectors.toUnmodifiableMap` from Java 10 also enforces an **unmodifiable result** and rejects null keys/values. **Do not infer** that because the merger can return null, the final map will contain an entry with a null value. Under merge semantics, null only removes the entry.

## 7. Complete Tested Java 17+ Program

This program creates several Maps from the same sales list and **prints Maps via `TreeMap`** so key order in stdout is deterministic. It also compares direct `Map.merge`, demonstrates null merge deletion and key re-insertion, catches duplicate-key failure without a merger, builds an unmodifiable map, and tests parallel execution.

~~~java
// File: MapCollectorMergeDemo.java
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.stream.Collectors;

public class MapCollectorMergeDemo {
    record Sale(String sku, int quantity) { }

    public static void main(String[] args) {
        var sales = List.of(
                new Sale("A", 2), new Sale("B", 3),
                new Sale("A", 5), new Sale("B", 1),
                new Sale("C", 4));

        var totals = sales.stream()
                .collect(Collectors.toMap(Sale::sku, Sale::quantity, Integer::sum));
        var first = sales.stream()
                .collect(Collectors.toMap(Sale::sku, Sale::quantity,
                        (oldValue, newValue) -> oldValue));
        var last = sales.stream()
                .collect(Collectors.toMap(Sale::sku, Sale::quantity,
                        (oldValue, newValue) -> newValue));
        var max = sales.stream()
                .collect(Collectors.toMap(Sale::sku, Sale::quantity, Integer::max));
        var ordered = sales.stream()
                .collect(Collectors.toMap(Sale::sku, Sale::quantity,
                        Integer::sum, LinkedHashMap::new));

        System.out.println("sum = " + new TreeMap<>(totals));
        System.out.println("first = " + new TreeMap<>(first));
        System.out.println("last = " + new TreeMap<>(last));
        System.out.println("max = " + new TreeMap<>(max));
        System.out.println("linked order = " + ordered);

        var removed = List.of(new Sale("A", 1), new Sale("A", 2))
                .stream()
                .collect(Collectors.toMap(Sale::sku, Sale::quantity,
                        (oldValue, newValue) -> null));
        System.out.println("null merge removes A = " + !removed.containsKey("A"));

        var reinserted = List.of(new Sale("A", 1), new Sale("A", 2),
                        new Sale("B", 3), new Sale("A", 4))
                .stream()
                .collect(Collectors.toMap(Sale::sku, Sale::quantity,
                        (oldValue, newValue) -> null));
        System.out.println("after new A arrives = " + new TreeMap<>(reinserted));

        try {
            sales.stream().collect(Collectors.toMap(Sale::sku, Sale::quantity));
            System.out.println("duplicate without merge = accepted");
        } catch (IllegalStateException expected) {
            System.out.println("duplicate without merge = rejected");
        }

        var unmodifiable = sales.stream().collect(
                Collectors.toUnmodifiableMap(Sale::sku, Sale::quantity, Integer::sum));
        try {
            unmodifiable.put("A", 99);
            System.out.println("unmodifiable mutation = accepted");
        } catch (UnsupportedOperationException expected) {
            System.out.println("unmodifiable mutation = blocked");
        }

        var parallelTotals = sales.parallelStream().collect(
                Collectors.toMap(Sale::sku, Sale::quantity, Integer::sum));
        System.out.println("parallel sum matches = " + totals.equals(parallelTotals));

        var groups = sales.stream().collect(
                Collectors.groupingBy(Sale::sku,
                        Collectors.mapping(Sale::quantity, Collectors.toList())));
        System.out.println("grouped = " + new TreeMap<>(groups));

        Map<String, Integer> manual = new LinkedHashMap<>();
        manual.merge("A", 2, Integer::sum);
        manual.merge("A", 5, Integer::sum);
        System.out.println("Map.merge A = " + manual.get("A"));
        manual.merge("A", 1, (oldValue, newValue) -> null);
        System.out.println("Map.merge removed A = " + !manual.containsKey("A"));
    }
}
~~~

Save the exact file `MapCollectorMergeDemo.java` and run with JDK 17 or later:

~~~bash
javac --release 17 MapCollectorMergeDemo.java
java MapCollectorMergeDemo
~~~

Verified stdout:

~~~text
sum = {A=7, B=4, C=4}
first = {A=2, B=3, C=4}
last = {A=5, B=1, C=4}
max = {A=5, B=3, C=4}
linked order = {A=7, B=4, C=4}
null merge removes A = true
after new A arrives = {A=4, B=3}
duplicate without merge = rejected
unmodifiable mutation = blocked
parallel sum matches = true
grouped = {A=[2, 5], B=[3, 1], C=[4]}
Map.merge A = 7
Map.merge removed A = true
~~~

**Output explanation:**

1. `totals` sums quantities per SKU; `first` keeps the first record in the ordered source; `last` keeps the last record; `max` chooses the largest value. Four policies yield **different Maps on the same data**.
2. `ordered` uses `LinkedHashMap` to preserve key iteration order by insertion order in a sequential pipeline: `A`, `B`, `C`. The `mapFactory` parameter does not alter addition.
3. `(oldValue,newValue)->null` deletes `A` after the first two lines. When another `A` line arrives afterward, the key can be added back.
4. The `toMap` form without `mergeFunction` **rejects duplicate keys** with `IllegalStateException`; the program catches it rather than terminating.
5. `Collectors.toUnmodifiableMap` returns an unmodifiable map; attempting `put` throws `UnsupportedOperationException`.
6. `parallelTotals` equals `totals` for `Integer::sum` and this dataset. This reflects an addition-compatible merge function, not a guarantee for functions with side effects or order dependence.
7. `grouped` uses `groupingBy` to retain **the two separate values** for SKU A in a `List<Integer>` instead of collapsing to one number; the two methods represent different data shapes.
8. Direct `Map.merge` produces `A=7` and then deletes `A` when the remapping function returns null, illustrating the source of the collector's rule.

## 8. Merging in Parallel Streams: Conditions for Stable Map Contents

`Collectors.toMap` with a merge function is **not a concurrent collector**. In a parallel pipeline, the runtime can:

1. Split elements into multiple groups for processing.
2. Build intermediate Maps in separate tasks.
3. Use the *combiner* step to merge intermediate Maps, invoking the merge function on colliding keys.

Therefore, the merger must not assume it is "always called left-to-right record-by-record in a for-loop" when run in parallel.

### 8.1. Associativity is a foundational requirement

For values `a,b,c`, an **associative** operation satisfies:

~~~text
merge(merge(a, b), c) == merge(a, merge(b, c))
~~~

Without associativity, how chunks are split can change the result. Common good choices for suitable data:

- `Integer::sum` for integer sums under an appropriate numeric policy.
- `Integer::max` or `Integer::min` for choosing largest/smallest.
- A merge that constructs a new structure preserving order if the collector contract requires it, carefully checking cost.

**Non-associative** example:

~~~java
(oldValue, newValue) -> oldValue - newValue
~~~

Because `(10-3)-2 = 5` yet `10-(3-2) = 9`. With parallel streams, do not use this subtraction as a merger if you expect the same result regardless of partitioning.

### 8.2. Commutativity and ordering

A commutative operation satisfies `merge(a,b)==merge(b,a)`. It is distinct from associativity. `Integer::sum` is both associative and commutative in Java integer semantics, so sum totals do not depend on value order (though `int` can still overflow).

In contrast:

~~~java
(oldValue, newValue) -> oldValue  // Keep left value
(oldValue, newValue) -> newValue  // Keep right value
~~~

these two are **associative** but **not commutative**. With an ordered stream and a non-concurrent collector respecting encounter order, they follow source order; however, with an **unordered stream**, `toConcurrentMap`, or an unordered source, you should not attach business meaning like "first/last record" to them.

If you need to select the chronologically latest record **regardless of processing order**, write a merger comparing timestamp/sequence with an appropriate tie-breaker. "Processed later" is not necessarily "latest in business time."

### 8.3. Avoid side effects and mutating the Map inside the merger

~~~java
// Do not use a shared counter to decide the outcome:
(oldValue, newValue) -> {
    globalCounter++;
    return globalCounter % 2 == 0 ? oldValue : newValue;
}
~~~

This pseudocode illustrates **a flawed design**, not standalone code. A merge function should be close to a *pure* function: for the same two inputs, return the same output, do not mutate external state, do not write directly into the Map being collected, perform no I/O, and do not depend on wall-clock time or scheduler order.

Especially with `double` floating-point data, summing can vary slightly due to **floating-point precision and grouping order**: floating-point addition is not strictly associative. For financial data requiring unit precision, consider `BigDecimal` and explicit rounding rules rather than expecting `double` results to be invariant across execution strategies.

### 8.4. `toConcurrentMap` has a different contract

`Collectors.toConcurrentMap` produces a `ConcurrentMap` result and is designed for concurrent collection; it fits when encounter order does not need to be preserved. However, using a concurrent collection **does not automatically make an order-dependent merger deterministic**.

When logic requires "a later row in the file" to overwrite "an earlier row," consider sequential processing over an ordered source, or choosing records by timestamp/sequence inside each value so results do not depend on execution order. Do not replace `toMap` with `toConcurrentMap` just for speed while ignoring merger semantics.

## 9. `mergeFunction` Decides the Value, `mapFactory` Decides the Structure

Keep these two roles separate:

- `mergeFunction`: on duplicate keys, **what is the new value** (or remove the mapping if null)?
- `mapFactory`: **which Map type** stores and iterates the result?

For example, if keys must print in insertion order from an ordered source list:

~~~java
var ordered = sales.stream()
    .collect(Collectors.toMap(
        Sale::sku, Sale::quantity,
        Integer::sum,
        LinkedHashMap::new
    ));
~~~

In a sequential pipeline, `LinkedHashMap` preserves insertion order `A`, `B`, `C`. However, **do not** rely on the iteration order of the default Map returned by `Collectors.toMap`: the API does not guarantee its implementation.

When **sorted key order** is needed, you can use:

~~~java
var sortedByKey = sales.stream()
    .collect(Collectors.toMap(
        Sale::sku, Sale::quantity,
        Integer::sum,
        TreeMap::new
    ));
~~~

`TreeMap` sorts by the natural ordering of `String` in this example. If keys lack a suitable natural ordering, a compatible comparator is needed; using `TreeMap` also imposes its own requirements on key comparability.

**Ordering does not replace the merge policy.** The result may print in order `A,B,C`, while the sum `A=7` or last value `A=5` is still determined by the merger.

## 10. To Keep All Values for Each Key, Use `groupingBy`

Not every problem should reduce multiple records to a single value. If you need to keep all records sharing a code:

~~~java
var bySku = sales.stream().collect(
    Collectors.groupingBy(
        Sale::sku,
        Collectors.mapping(Sale::quantity, Collectors.toList())
    )
);
~~~

Logical result type:

~~~java
Map<String, List<Integer>>
~~~

With the sample data:

~~~text
A -> [2, 5]
B -> [3, 1]
C -> [4]
~~~

`groupingBy` fits when you want **all values** in each group for analysis, anomaly checks, or computing multiple statistics later. Conversely, `toMap(..., Integer::sum)` is the clear choice when only totals are needed.

Sometimes developers attempt to build `Map<K,List<V>>` using `toMap`:

~~~java
var grouped = sales.stream().collect(
    Collectors.toMap(
        Sale::sku,
        sale -> List.of(sale.quantity()),
        (left, right) -> Stream.concat(left.stream(), right.stream()).toList()
    )
);
~~~

Conceptually, that code can collect lists by key. However, concatenating and allocating a new list on **every collision** can be costly for large groups. When you simply want to group all records by key, `groupingBy(..., mapping(..., toList()))` usually expresses the intent more clearly and avoids writing a complex custom merger.

Do not mutate shared `List` or map objects from multiple places inside a merger without controlling aliasing, thread safety, and the Collector contract.

## 11. `toUnmodifiableMap` and `Map.copyOf` After Merging

### 11.1. When an unmodifiable Map is needed from a Collector

Java 10 provides:

~~~java
var readOnly = sales.stream().collect(
    Collectors.toUnmodifiableMap(
        Sale::sku,
        Sale::quantity,
        Integer::sum
    )
);
~~~

`readOnly` is an unmodifiable `Map<String,Integer>`: `put`, `remove`, and view mutations are unsupported. This collector still uses a merger to resolve duplicate keys, while enforcing **no null keys/values** in the resulting mappings.

`Collectors.toUnmodifiableMap(keyMapper,valueMapper)` **without a merger** throws `IllegalStateException` on duplicate keys, just like the two-argument `toMap`.

If you need to accumulate mutable data first and publish later:

~~~java
var totals = sales.stream().collect(
    Collectors.toMap(Sale::sku, Sale::quantity, Integer::sum));
var published = Map.copyOf(totals);
~~~

`Map.copyOf` creates an unmodifiable map that does not reflect subsequent structural/value changes in `totals`. It rejects null keys/values. If `totals` is already suitably unmodifiable, the API may reuse the source; do not rely on `==` or expect every `copyOf` call to allocate a new object.

### 11.2. Do not rely on iteration order of unmodifiable Map factories

Even if the input is ordered, the results of `toUnmodifiableMap`/`Map.copyOf` do not guarantee a fixed key iteration order. When deterministic formatting is needed, use `new TreeMap<>(map)` or an explicitly ordered display structure. If insertion order must be preserved publicly, choosing the Map structure and wrapping approach must be deliberate; do not expect that guarantee from `Map.copyOf`.

### 11.3. Shallow immutability and value objects

An "Unmodifiable Map" prevents changing entries or key-value mappings through the Map, yet if a value is a mutable `List` or mutable object, the internal state of that object can still be modified. To publish consistent data, create immutable values or appropriate snapshots **before** copying the map.

## 12. When a Merge Function Throws an Exception or Returns an Invalid Value

There are valid policies for conflicts:

~~~java
(oldValue, newValue) -> {
    if (!Objects.equals(oldValue, newValue)) {
        throw new IllegalArgumentException("Conflicting values");
    }
    return oldValue;
}
~~~

Inside a collector, if the merger throws an unchecked exception, `collect` fails and no successful Map is returned. Do not assume a partially completed Map is usable when `collect` fails. If the application must report all conflicts instead of stopping at the first one, use a systematic validation or grouping step.

When a merge function returns **a mutable object**, do not mutate state in ways that violate business invariants, and do not use the result in immutable caches without copying the value. A merger should have a clear contract regarding which object it returns, whether it owns that value, and whether references to it exist elsewhere.

If a merger returns `null` due to an unexpected computation issue (e.g., a lookup helper returning null), the Map may silently **lose the key** instead of storing a null value. This is a dangerous bug. When null **does not mean deleting the key**, you can guard it:

~~~java
(oldValue, newValue) -> Objects.requireNonNull(
        chooseValue(oldValue, newValue), "merged value"
)
~~~

This is pseudocode assuming `chooseValue` is defined in the class. It turns an unexpected null into an explicit failure instead of letting the merger accidentally delete the key.

If you want to exclude all keys that had any conflict from the final result, **do not** use `(a,b)->null` because the key can reappear if a record with that key arrives a third time. Use `groupingBy` to count first, then select keys with count equal to one.

## 13. Exercises and Answers

### Exercise 1. Form without a merger

~~~java
var input = List.of("A", "B", "A");
var result = input.stream().collect(
    Collectors.toMap(s -> s, String::length)
);
~~~

**Question:** What is the result?

**Answer:** `IllegalStateException` when processing the duplicate key `A`. Both values being `1` does not eliminate the conflict.

### Exercise 2. Summing

~~~java
var result = List.of(2, 5, 3).stream().collect(
    Collectors.toMap(n -> "A", n -> n, Integer::sum)
);
~~~

**Answer:** A Map with one entry `A=10`.

### Exercise 3. Keep first vs. keep last

~~~java
var input = List.of(
    Map.entry("A", "old"),
    Map.entry("A", "new")
);
~~~

Using `toMap(Map.Entry::getKey,Map.Entry::getValue,(x,y)->x)` yields `A=old`; using `(x,y)->y` yields `A=new` in the ordered sequential stream of the example.

### Exercise 4. Merge function returning null

~~~java
var result = List.of(1, 2).stream().collect(
    Collectors.toMap(x -> "A", x -> x, (a, b) -> null)
);
~~~

**Answer:** The resulting Map does not contain key `A`. `null` from merge **removes the mapping**, leaving no `A=null` entry.

### Exercise 5. Third occurrence case

~~~java
var result = List.of(1, 2, 3).stream().collect(
    Collectors.toMap(x -> "A", x -> x, (a, b) -> null)
);
~~~

**Answer:** In a sequential pipeline, the second record removes `A`, and the third adds it back, so the final Map has `A=3`. That is why this function should not be used to "ban all duplicated keys."

### Exercise 6. Choosing a structure that keeps all records

The input has three `Sale`s with SKU `A` and quantities `2, 5, 3`. To get `Map<String,List<Integer>>` containing `A=[2,5,3]`, what should you use?

**Answer:** `Collectors.groupingBy(Sale::sku, Collectors.mapping(Sale::quantity,Collectors.toList()))` on an ordered stream is clearer than writing a custom list-concatenating merger.

### Exercise 7. Parallel stream

Why is `(x,y)->x-y` unsuitable when you want stable results across different merge trees?

**Answer:** Subtraction is **non-associative**: `(10-3)-2` differs from `10-(3-2)`. A parallel stream's combiner can group differently. Pick an associative operation matching the data model, or adjust processing to preserve business order.

### Exercise 8. MapFactory

~~~java
var result = sales.stream().collect(
    Collectors.toMap(Sale::sku, Sale::quantity,
                     Integer::sum, LinkedHashMap::new));
~~~

**Answer:** `LinkedHashMap::new` selects the Map structure and insertion-order iteration; `Integer::sum` still determines values when SKU collides. Do not confuse `mapFactory` with `mergeFunction`.

### Exercise 9. Cannot modify a published Map

~~~java
var published = sales.stream().collect(
    Collectors.toUnmodifiableMap(
        Sale::sku, Sale::quantity, Integer::sum));
published.put("A", 999);
~~~

**Answer:** `put` throws `UnsupportedOperationException` because Maps from `toUnmodifiableMap` are unmodifiable.

### Exercise 10. Distinguishing null

Why can `(oldVal,newVal)->null` be valid in a merger, while `valueMapper` returning null throws an error?

**Answer:** `Map.merge` uses null **as the remapping result** to remove a mapping. By contrast, the new `value` argument passed into `Map.merge` **must be non-null**. Null at these two positions has different semantics.

## 14. Checklist for Choosing the Right Merge Policy

- **Are keys truly unique?** If duplicates are data errors, use two-argument `toMap` to reject them or perform explicit validation.
- **If duplicates occur, which value wins?** Sum, max, first, last, latest by timestamp, or keep all?
- **Can the merge function return null?** If so, do you truly intend to **remove the mapping**? Have you tested a third occurrence?
- **Can input values be null?** Define validation rules before collecting; do not confuse a null `valueMapper` result with a null merge result.
- **On what ordering does keeping first/last rely?** Does the source have an encounter order and a clear time/sequence policy?
- **Will it run in parallel?** Is the merger associative, stable, side-effect-free, and order-compatible?
- **Is `toConcurrentMap` used?** Can the result still be interpreted under valid business ordering?
- **Does the Map need to preserve iteration order?** Select `LinkedHashMap` or `TreeMap` in `mapFactory`; do not rely on the default Map.
- **Keep one value or full history?** If multiple values per key are needed, consider `groupingBy`.
- **Is an unmodifiable result required?** `toUnmodifiableMap` or `Map.copyOf` fits, though neither guarantees deep immutability of values.
- **Correctness on edge cases:** Empty data, single unique key, 2/3/n duplicate occurrences, null values, merger returning null, policy conflicts, parallel data.
- **Have stdout or per-key values been tested?** Do not assert arbitrary `HashMap` print order; use `get`/`equals` or sort by key when deterministic output is needed.

## 15. Current Official Documentation

- [Java SE API — `Collectors.toMap`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Collectors.html#toMap(java.util.function.Function,java.util.function.Function,java.util.function.BinaryOperator)): merger form, key collisions, parallel stream combiner, and Map result limitations.
- [Java SE API — `Collectors.toUnmodifiableMap`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Collectors.html): unmodifiable Map collector from Java 10, duplicate-key handling, and null constraints.
- [Java SE API — `Map.merge`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Map.html#merge(K,V,java.util.function.BiFunction)): defines insertion, value replacement, and key removal when the merger returns null.
- [Java SE API — `Collectors.groupingBy`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Collectors.html): keeping multiple values per key and downstream `mapping`.
- [Java SE API — `LinkedHashMap`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/LinkedHashMap.html): map iterating in insertion order or access order per configuration, suitable when explicit ordering is needed.
- [Java SE API — `TreeMap`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/TreeMap.html): map sorted by key.
- [Java SE API — `Stream`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Stream.html): reduction, encounter order, and parallel processing.
- [JLS `14.4 — Local Variable Declarations`](https://docs.oracle.com/javase/specs/jls/se25/html/jls-14.html#jls-14.4): `var` infers the static type of a local variable from its initializer expression.

**Remember:** In `Collectors.toMap`, **duplicate keys require an explicit merge policy**, and the return value of `mergeFunction` determines the final value or **completely removes the mapping if null is returned**. After removal, the key can still be added back by a subsequent record. Choose a merger aligned with business logic, verify associativity for parallel execution, select an explicit Map implementation when order is required, and use `groupingBy` when the true goal is retaining all values per key.
