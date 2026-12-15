# The toUnmodifiableMap Variant with a Merge Function in Java

## 1. Problem and Core Concepts

When transforming a `Stream<T>` into a `Map<K,U>`, multiple source elements can produce **the same key**. Java needs a rule to decide which value will be stored for that key. In Java 10's **Map Collectors** group, `Collectors.toUnmodifiableMap` has two variants:

~~~java
// Illustrative API signatures, not standalone method declarations:
Collectors.toUnmodifiableMap(keyMapper, valueMapper);
Collectors.toUnmodifiableMap(keyMapper, valueMapper, mergeFunction);
~~~

Core differences:

- **Two arguments**: when two elements produce duplicate keys according to `equals`, the `collect` operation throws `IllegalStateException`. Use only when keys are guaranteed unique, or when you intentionally want to detect duplicate data.
- **Three arguments**: on duplicate keys, Java uses `mergeFunction` to combine the corresponding values into a single value for that key. The result is an **unmodifiable Map**.
- Both have existed since **Java 10**, remain supported on modern JDKs, **disallow null keys/values**, and do not guarantee the iteration order of the resulting Map.

A straightforward example: sales rows with the same product SKU should have their **quantities summed**, rather than throwing an error or silently overwriting.

~~~java
// Illustrative snippet inside a method, Java 17+.
record Sale(String sku, int quantity) {}

var sales = List.of(
        new Sale("A", 2),
        new Sale("B", 4),
        new Sale("A", 3)
);

var totals = sales.stream().collect(
        Collectors.toUnmodifiableMap(
                Sale::sku,         // Produces String key.
                Sale::quantity,    // Produces Integer value via boxing.
                Integer::sum       // On duplicate key: sum the two values.
        )
);

System.out.println(totals.get("A")); // 5
System.out.println(totals.get("B")); // 4
~~~

`record Sale` is an illustrative type declaration that can be placed inside a method in Java 17+ or at class level. To run it standalone, see the complete program in Section 9.

For SKU `"A"`, the two elements have values `2` and `3`. `Integer::sum` computes `2 + 3 = 5`. The final Map contains one entry for key `"A"`, instead of two duplicate entries (since a Map does not allow duplicate keys).

**Do not confuse:** `mergeFunction` resolves **duplicate output keys after mapping**, not necessarily equal input elements. Two completely different `Sale` objects can still yield the same key `"A"`.

## 2. Generic Signature and Role of Each Parameter

Full signature of the three-argument variant:

~~~java
// Signature description in java.util.stream.Collectors Javadoc:
public static <T, K, U> Collector<T, ?, Map<K, U>> toUnmodifiableMap(
        Function<? super T, ? extends K> keyMapper,
        Function<? super T, ? extends U> valueMapper,
        BinaryOperator<U> mergeFunction
)
~~~

Type reading table:

| Component | Role | Example with Sales Data |
| --- | --- | --- |
| `T` | Type of each element passing through the Stream | `Sale` |
| `K` | Key type in the Map | `String` |
| `U` | Value type in the Map | `Integer` |
| `keyMapper` | Function turning `T` into key `K` | `Sale::sku` |
| `valueMapper` | Function turning `T` into value `U` | `Sale::quantity` (boxes `int` to `Integer`) |
| `mergeFunction` | `BinaryOperator<U>`, combines two `U` values sharing the same key | `Integer::sum` |
| `Collector<T, ?, Map<K,U>>` | Resulting collector | Unmodifiable `Map<String,Integer>` |

A `BinaryOperator<U>` takes **two values of the same type `U`** and returns one `U` value. By its signature, it does not receive the key directly. If the merge rule needs to know the key, consider carrying the needed info inside the value, normalizing data before collecting, or using an appropriate aggregation algorithm rather than assuming `mergeFunction` receives the key.

~~~java
// Two equivalent forms when U is Integer:
Integer::sum
(left, right) -> left + right
~~~

`Integer::sum` makes the intent clear and fits quantity summation. In business calculations that might overflow, `Integer::sum` uses standard `int` addition; if overflow detection is needed, consider `Math::addExact` (accepting that it may throw `ArithmeticException`) or choose a wider numeric type.

### When is merge called?

When the values of **two elements map to the same key according to `equals`**, the collector invokes the merge function under `Map.merge` mechanics. A key appearing only once does not need merging. A key appearing multiple times may be merged multiple times until a final value is obtained.

For example, with source `A:2, A:3, A:4`, `Integer::sum` produces total `9`. Do not assume merge is invoked in one fixed execution order on a **parallel stream**; choose a merge operation compatible with splitting and combining data.

## 3. Comparing the Two- and Three-Argument Variants

### Two arguments: duplicate keys are an error

~~~java
// Illustrative snippet inside a method.
var items = List.of("A:2", "A:3");

var result = items.stream().collect(
        Collectors.toUnmodifiableMap(
                s -> s.substring(0, 1),
                s -> Integer.parseInt(s.substring(2))
        )
);
// At collect time: IllegalStateException due to duplicate key "A".
~~~

This snippet **intentionally throws a runtime error** and is not a standalone program to run as-is. With only two mappers, Java is not allowed to guess whether to keep `2` or `3`. The error helps catch data that was supposed to be unique.

### Three arguments: handling duplicate keys by policy

~~~java
var items = List.of("A:2", "A:3");

var result = items.stream().collect(
        Collectors.toUnmodifiableMap(
                s -> s.substring(0, 1),
                s -> Integer.parseInt(s.substring(2)),
                Integer::sum
        )
);

System.out.println(result.get("A")); // 5
~~~

The collector merges `2` and `3` into `5`. Using a merge function is a **business decision**: sum, max value, priority state, data aggregation, etc., must be determined before writing code.

| Criterion | Two Arguments | Three Arguments |
| --- | --- | --- |
| `keyMapper` and `valueMapper` parameters | Yes | Yes |
| Duplicate keys | `IllegalStateException` | Calls `mergeFunction` |
| Result | Unmodifiable Map | Unmodifiable Map |
| Null keys/values allowed | No | No |
| Map iteration order | Not guaranteed | Not guaranteed |
| Must define merge policy | No; duplicates are an error | **Yes**, via `BinaryOperator<U>` |
| Common purpose | Lookup table with guaranteed unique keys | Aggregation by keys that may repeat |

**Do not use the three-argument overload with `(left, right) -> right` just to suppress errors** if duplicate keys indicate an anomaly. Choosing "keep last" discards data, so it requires a clear business requirement and tests confirming that policy.

## 4. Common Merge Policies

### 4.1. Summing quantities

~~~java
var quantities = List.of(2, 3, 4);
var totals = quantities.stream().collect(
        Collectors.toUnmodifiableMap(
                number -> "A",
                number -> number,
                Integer::sum
        )
);

System.out.println(totals.get("A")); // 9
~~~

This merge operation is **associative and commutative** for `int` addition (under Java's `int` overflow rules), so the result does not depend on regrouping or reordering calculations on `int` values. However, do not use inputs that can exceed the range if business rules forbid overflow.

### 4.2. Taking the maximum value

~~~java
var scores = List.of(8, 6, 9, 7);
var highest = scores.stream().collect(
        Collectors.toUnmodifiableMap(
                number -> "team",
                number -> number,
                Integer::max
        )
);

System.out.println(highest.get("team")); // 9
~~~

`Integer::max` combines values of type `Integer` and is both associative and commutative, making it suitable when selecting the highest score for a key.

### 4.3. Joining information into a single value

~~~java
var tags = List.of("red", "blue", "green");

var joined = tags.stream().collect(
        Collectors.toUnmodifiableMap(
                s -> "colors",
                s -> s,
                (left, right) -> left + "|" + right
        )
);

System.out.println(joined.get("colors")); // red|blue|green
~~~

The example uses an **ordered sequential stream** from a `List`, with an associative string concatenation; sharing one key yields the joined color string. String concatenation is not commutative. If applied to sources without an encounter order or using a collector that does not preserve order, do not treat the left/right positions as "earlier record in time."

A safer approach when **order has business meaning** is to keep the data as a `List` following encounter order or sort by a clear rule before joining, and only publish the map once the data is finalized.

### 4.4. Keeping the preferred record by attribute

~~~java
// Illustrated inside a method, records supported in Java 17+.
record Offer(String sku, int priority, String text) {}

var offers = List.of(
        new Offer("P", 2, "basic"),
        new Offer("P", 5, "premium")
);

var selected = offers.stream().collect(
        Collectors.toUnmodifiableMap(
                Offer::sku,
                offer -> offer,
                (a, b) -> a.priority() >= b.priority() ? a : b
        )
);

System.out.println(selected.get("P").text()); // premium
~~~

Selecting the value with higher `priority` makes sense when values in the same group compare consistently. If multiple elements can share the same priority and a stable tie-breaker is required, specify a deterministic tie-breaking rule (such as timestamp/ID); an ambiguous one-sided choice can make the outcome depend on how data is combined.

## 5. Associativity of `mergeFunction` and Parallel Streams

A collector can be used in a parallel pipeline, where data is split into multiple chunks and later combined. For accurate results, the merge function should be:

1. **Associative:** `merge(merge(a,b),c)` is equivalent to `merge(a,merge(b,c))` in terms of expected output.
2. **Free of uncontrolled side effects:** does not mutate shared variables, write to structures outside the collector, or depend on invocation count or call order.
3. **Closed over the value type:** always returns a valid `U` value conforming to the Map contract.
4. **Commutative if business logic is unordered:** `merge(a,b)` equals `merge(b,a)`, ensuring results do not depend on observed order. Commutativity is not strictly required for every ordered reduction, but it is valuable for determinism on unordered sources.

~~~java
// VALID for both ordered sequential and parallel streams:
var values = List.of(2, 3, 4, 5);

var parallelResult = values.parallelStream().collect(
        Collectors.toUnmodifiableMap(
                v -> "sum",
                v -> v,
                Integer::sum
        )
);

System.out.println(parallelResult.get("sum")); // 14
~~~

In contrast, using **subtraction**:

~~~java
// Example written to highlight the risk, without asserting specific stdout.
var potentiallyUnstable = List.of(20, 5, 2).parallelStream().collect(
        Collectors.toUnmodifiableMap(
                v -> "result",
                v -> v,
                (a, b) -> a - b
        )
);
~~~

Subtraction is not associative: `(20 - 5) - 2 = 13`, whereas `20 - (5 - 2) = 17`. If the aggregation rule depends on how the collector groups elements, the outcome can be unexpected. Avoid non-associative merge functions, especially with parallel streams. Never take one sequential run that happened to give the expected answer as proof that the code is safe in parallel.

### Distinguishing from a concurrent collector

`Collectors.toUnmodifiableMap` is not advertised as a concurrent collector. It produces an **unmodifiable Map on output**, which is **not synonymous** with a concurrent Map during collection.

If the problem requires concurrent accumulation, there are other collectors such as `toConcurrentMap`, though they have different contracts and do not automatically produce an unmodifiable Map. Distinguish concurrency during collection from unmodifiability of the result, as well as mutability of value objects' internal state.

## 6. Duplicate Keys by `equals`, Not Same Instance

Two stream elements can be distinct while `keyMapper` returns keys that are **equal according to `equals`**. Example:

~~~java
var names = List.of("Java", "java", "JDK");

var byFirstCharacter = names.stream().collect(
        Collectors.toUnmodifiableMap(
                word -> word.substring(0, 1).toLowerCase(),
                word -> 1,
                Integer::sum
        )
);

System.out.println(byFirstCharacter.get("j")); // 3
~~~

The strings are not identical, yet the mapper normalizes the first letter to `"j"` for all of them; the collector merges them into a single key with sum `3`.

In practice, key normalization (casing, whitespace, identifiers, etc.) must be decided explicitly. If normalization collapses two semantically different keys into one, the merge combines data according to the rule you wrote. Inspect `equals`/`hashCode` of the key type carefully; using mutable keys whose fields affect equality is a general Map hazard.

**There are no duplicate entries for the same key** in the result. A Map is not a multi-map. If you need to keep **all values for a key**, use `groupingBy` with an appropriate `List` and explicitly convert to an unmodifiable structure, instead of using merge to pick one value and lose the others.

## 7. Nulls and Errors to Handle

### 7.1. Mapper returns null

Both the two- and three-argument variants of `toUnmodifiableMap` **reject null keys and null values**. If `keyMapper` or `valueMapper` returns null, `collect` throws `NullPointerException`.

~~~java
// Snippet demonstrating a runtime error:
var lines = List.of("A", "B");

var invalid = lines.stream().collect(
        Collectors.toUnmodifiableMap(
                s -> s.equals("B") ? null : s,
                s -> s.length(),
                Integer::sum
        )
);
// NullPointerException: keyMapper returned null for element "B".
~~~

Do not assume that because some Map implementation permits nulls, the unmodifiable map collector will accept them too. **The collector API contract** is the source of truth.

### 7.2. Null functional arguments

Passing `null` in place of `keyMapper`, `valueMapper`, or `mergeFunction` is also rejected. Callbacks must be valid non-null functions. If a source element itself is null, your mapper may also throw `NullPointerException` when dereferencing it; that is a separate case to account for in the pipeline.

### 7.3. Merge function returning null: not a rule for storing null values

The Javadoc relates `mergeFunction` to the behavior of `Map.merge`. In implementations following that rule, a merge result of `null` can **remove the entry for that key**, rather than storing a null value. Do not treat `null` as a valid value stored in an unmodifiable Map, and **do not** return null to resolve duplicates unless business logic intentionally removes the mapping. Preferably write merge functions that always return a meaningful **non-null** value and test thoroughly on your project's target JDK.

### 7.4. Mapper/merge throwing an exception

If a mapper invokes validation logic on bad data or a merge function explicitly `throw`s, `collect` fails and returns no Map. Do not catch and silently ignore failures; if data cannot be merged, it is better to let the error surface clearly or route invalid records to a separate error/inspection stream.

### 7.5. Common Error Table

| Symptom | Cause | Fix |
| --- | --- | --- |
| `IllegalStateException` with 2 mappers | Two elements produce the same key | Use the 3-arg variant if duplicates are valid; or validate data |
| `NullPointerException` during `collect` | Null key/value from mapper or null callback argument | Handle/validate nulls before collecting |
| Different results in parallel | Non-associative merge or reliance on order/external state | Use an associative merge, avoid side effects |
| Lost records after merging | Choosing `(a,b)->a` or `(a,b)->b` discards other values | Define policy; use grouping when all records are needed |
| Cannot `put` into returned Map | Result is unmodifiable | Collect into a mutable Map when edits are needed, or create a mutable copy |
| `map.toString()` output order changes | Iteration order is not guaranteed | Assert by key; sort explicitly for display |
| Calling `toUnmodifiableMap` with a 4-arg map factory | API has no 4-argument overload with a supplier | Use `toMap(..., supplier)` and snapshot/wrap as needed |
| Expecting Map copy to deep-freeze value objects | Only the container is unmodifiable; value objects may be mutable | Use immutable values / defensive copies |

## 8. Unmodifiability, Iteration Order, and Related Overloads

### 8.1. Result cannot be modified

~~~java
var counts = List.of("A", "B", "A").stream().collect(
        Collectors.toUnmodifiableMap(s -> s, s -> 1, Integer::sum)
);

// If executed, the line below throws UnsupportedOperationException:
// counts.put("C", 1);
~~~

`toUnmodifiableMap` guarantees that the output Map cannot be modified through its mutator API, rather than merely "returning a Map" in a generic sense. This helps publish finalized lookup tables safely.

However, value objects can still be mutable. If `U` is an `ArrayList`, the referenced object itself can still be mutated wherever accessible, even though new keys cannot be `put` into the Map. If deep immutability is required, use immutable value objects or copy nested data appropriately before publishing.

### 8.2. Map iteration order is not guaranteed

The result of `toUnmodifiableMap` is an unmodifiable Map that **does not guarantee preserving the insertion order of the Stream source**. Do not write unit tests asserting strings like `{A=1, B=2}` in an assumed key order.

Check by key instead:

~~~java
System.out.println(counts.get("A")); // 2
System.out.println(counts.size());   // 2
~~~

Or if lexicographical display order is needed:

~~~java
System.out.println(new java.util.TreeMap<>(counts)); // {A=2, B=1}
~~~

`TreeMap` uses natural/comparator key ordering, making display output deterministic. Do not confuse creating a `TreeMap` copy for display with the original Map maintaining order on its own.

### 8.3. Distinguishing `toMap` with merge from `toUnmodifiableMap` with merge

~~~java
// Mutability of the Map from toMap is not guaranteed:
var raw = stream.collect(
        Collectors.toMap(keyMapper, valueMapper, mergeFunction)
);

// Guarantees the resulting Map is unmodifiable:
var fixed = stream.collect(
        Collectors.toUnmodifiableMap(keyMapper, valueMapper, mergeFunction)
);
~~~

Both snippets are **illustrative code**, assuming `stream` and the three callbacks are validly declared. `Collectors.toMap` does not guarantee the implementation or mutability of the returned Map, so do not treat it as an unmodifiable or mutable contract. When a mutable Map is definitely needed, use the `toMap(..., mapFactory)` overload with a suitable supplier such as `HashMap::new` or `LinkedHashMap::new`.

### 8.4. If you need an unmodifiable Map preserving insertion order

`toUnmodifiableMap` **has no** overload taking a `mapFactory`. You can use `Collectors.toMap` with `LinkedHashMap::new` to control the backing Map, then create a **LinkedHashMap copy** and wrap it in an unmodifiable view:

~~~java
// Illustrative inside a method, non-null inputs.
var orderedMutable = sales.stream().collect(
        Collectors.toMap(
                Sale::sku,
                Sale::quantity,
                Integer::sum,
                java.util.LinkedHashMap::new
        )
);

var orderedSnapshot = java.util.Collections.unmodifiableMap(
        new java.util.LinkedHashMap<>(orderedMutable)
);
~~~

When the source is an ordered sequential stream, `LinkedHashMap` records the order of first key insertion. Wrapping a **fresh copy** ensures later structural mutations to `orderedMutable` are not reflected in the snapshot; the wrapper itself is a view over the new private backing copy (no aliasing leak). Do not replace this with `Map.copyOf(orderedMutable)` if iteration order is required, because `Map.copyOf` does not guarantee preserving insertion order.

### 8.5. Comparison with `groupingBy`

If all values for a key are needed, store a **list** instead of merging into a single value:

~~~java
// Illustrative inside a method, Sale records already defined.
var grouped = sales.stream().collect(
        Collectors.groupingBy(Sale::sku)
);
~~~

`groupingBy` by default produces a `Map<String,List<Sale>>` of groups and does not guarantee an unmodifiable map; group lists may need to be frozen separately to avoid exposing mutable references. When the goal is only to store **totals**, `toUnmodifiableMap(Sale::sku, Sale::quantity, Integer::sum)` is more concise and makes the merge policy explicit.

## 9. Complete Java 17+ Program

The following program uses sales data with duplicate keys, runs two merge policies (`sum` and `max`), compares parallel stream execution, catches the error on the two-mapper overload, verifies unmodifiability, and tests null handling. Output lines have a deterministic order independent of Map iteration order.

Save the file with exact name **`UnmodifiableMapMergeDemo.java`**:

~~~java
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.stream.Collectors;

public class UnmodifiableMapMergeDemo {
    record Sale(String sku, int quantity) {}

    public static void main(String[] args) {
        var sales = List.of(
                new Sale("P1", 2),
                new Sale("P2", 4),
                new Sale("P1", 3),
                new Sale("P2", 1),
                new Sale("P3", 5)
        );

        Map<String, Integer> totals = sales.stream().collect(
                Collectors.toUnmodifiableMap(
                        Sale::sku,
                        Sale::quantity,
                        Integer::sum
                )
        );

        System.out.println("totals=" + new TreeMap<>(totals));
        System.out.println("p1Total=" + totals.get("P1"));
        System.out.println("totalKeys=" + totals.size());

        var maximums = sales.stream().collect(
                Collectors.toUnmodifiableMap(
                        Sale::sku,
                        Sale::quantity,
                        Integer::max
                )
        );

        System.out.println("maximums=" + new TreeMap<>(maximums));

        var parallelTotals = sales.parallelStream().collect(
                Collectors.toUnmodifiableMap(
                        Sale::sku,
                        Sale::quantity,
                        Integer::sum
                )
        );

        System.out.println("parallelMatches=" + totals.equals(parallelTotals));

        try {
            sales.stream().collect(
                    Collectors.toUnmodifiableMap(
                            Sale::sku,
                            Sale::quantity
                    )
            );
        } catch (IllegalStateException expected) {
            System.out.println("duplicateWithoutMergeRejected=true");
        }

        try {
            totals.put("P4", 10);
        } catch (UnsupportedOperationException expected) {
            System.out.println("immutableResult=true");
        }

        try {
            sales.stream().collect(
                    Collectors.toUnmodifiableMap(
                            sale -> sale.sku().equals("P2") ? null : sale.sku(),
                            Sale::quantity,
                            Integer::sum
                    )
            );
        } catch (NullPointerException expected) {
            System.out.println("nullKeyRejected=true");
        }

        try {
            sales.stream().collect(
                    Collectors.toUnmodifiableMap(
                            Sale::sku,
                            sale -> sale.sku().equals("P1") ? null : sale.quantity(),
                            Integer::sum
                    )
            );
        } catch (NullPointerException expected) {
            System.out.println("nullValueRejected=true");
        }
    }
}
~~~

Compile and run with JDK 17 or later supporting `--release 17`:

~~~bash
javac --release 17 UnmodifiableMapMergeDemo.java
java UnmodifiableMapMergeDemo
~~~

**Exact stdout:**

~~~text
totals={P1=5, P2=5, P3=5}
p1Total=5
totalKeys=3
maximums={P1=3, P2=4, P3=5}
parallelMatches=true
duplicateWithoutMergeRejected=true
immutableResult=true
nullKeyRejected=true
nullValueRejected=true
~~~

### Output Explanation

1. `Sale::sku` produces keys `P1`, `P2`, `P3`. `P1` appears twice with quantities `2` and `3`, so `Integer::sum` gives `5`. `P2` has `4` and `1`, also giving `5`. `P3` has only one row and keeps `5`. `new TreeMap<>(totals)` sorts the keys for deterministic printing.
2. `totals.get("P1")` yields `5`, and `size()` yields `3` because the result has one entry per distinct key.
3. `Integer::max` chooses the largest value per key: `P1=3`, `P2=4`, `P3=5`.
4. `parallelStream()` sums integers with an associative/commutative function and produces an equal Map; `Map.equals` does not depend on iteration order, so it prints `parallelMatches=true`.
5. Omitting `mergeFunction` in the two-mapper variant causes `P1`/`P2` collisions and `collect` throws `IllegalStateException`.
6. Calling `totals.put(...)` throws `UnsupportedOperationException`; the collector's result is an unmodifiable Map.
7. `keyMapper` intentionally returns `null` for `P2`; `valueMapper` intentionally returns `null` for `P1` in two separate checks. Both throw `NullPointerException`, and no valid Map is returned.

The code does not directly print a Map whose iteration order is unguaranteed. Exception cases are wrapped individually in `try/catch`, so the program runs to completion and stdout can be verified on Java 17+.

## 10. Design and Performance Notes

### Do not confuse unmodifiability with deep thread-safety

After `collect` finishes, the Map's structure cannot be altered via the resulting Map's API. However:

- If a value is a mutable object, other code can still mutate that object's state.
- If a key is a mutable object and fields affecting `equals/hashCode` are mutated, `get` lookups may no longer behave as expected.
- Creating an unmodifiable Map does not mean all objects inside are thread-safe.

Prefer immutable keys and values when using a Map as a multi-threaded lookup table or publishing stable state.

### Do not rely on arbitrary merge order

`BinaryOperator` should express a deterministic combine operation, especially when running parallel or unordered streams. For data where chronological order matters, establish order explicitly and select values by data attributes (timestamp, priority, ID) rather than relying on an unguaranteed callback execution order.

### Avoid unnecessary allocations/copies when performance matters

`toUnmodifiableMap` is a regular collector and is not declared concurrent. In parallel streams, temporary maps may need to be merged; this carries overhead. Do not conclude `parallelStream()` is faster than `stream()` from syntax alone. Measure performance with realistic dataset sizes and workloads before deciding.

### No fourth overload taking a Supplier

`Collectors.toUnmodifiableMap` only has two overloads taking **2** and **3** arguments. If you want to control a specific Map type, use `Collectors.toMap` with a `mapFactory` or build a Map yourself, then wrap an appropriate copy to prevent modification. Even though the output Map is unmodifiable, `Map.copyOf` also does not guarantee preserving the insertion order or comparator of the source Map.

### When should a merge function be used and when not?

- **Duplicates are data errors:** use two mappers to get `IllegalStateException`, or validate key uniqueness beforehand.
- **Duplicates are valid and need a sum:** three mappers with `Integer::sum`, `Long::sum`, or an overflow-checked numeric type/function.
- **Duplicates are valid and need max/min:** use selection by comparator with clear tie-breaking rules.
- **All values are needed without losing occurrences:** use `groupingBy`/`groupingByConcurrent` per design, or aggregate into lists properly and freeze at the end.
- **Stable key order is needed:** choose `LinkedHashMap`/`TreeMap` with a snapshot wrapper rather than relying on an unmodifiable Map factory's order.

## 11. Testing Checklist

- [ ] Have the keys produced by `keyMapper` and equality rules under `equals` been clearly defined?
- [ ] For valid duplicate keys, does the merge function reflect the exact business requirement?
- [ ] Is the merge function associative? If the stream is unordered, is commutativity needed?
- [ ] Do mappers and the merge function avoid side effects, especially in parallel streams?
- [ ] Are null keys/values handled before collecting?
- [ ] Is the non-merging overload tested to throw `IllegalStateException` on duplicate keys?
- [ ] Is the resulting map tested to reject `put`/`remove`?
- [ ] Do unit tests compare via `Map.equals` or `get(key)` rather than `toString()` order?
- [ ] If output must be ordered, is it sorted or backed by an explicitly ordered Map?
- [ ] If keys/values are mutable, are defensive copies or immutable models used as appropriate?
- [ ] If using parallel streams, have results been tested against sequential runs with large datasets and heavy key collisions?
- [ ] Has the code been compiled with `--release` matching the Java target?

## 12. Self-Assessment Questions

**Question 1.** What happens in `Stream.of("A","A").collect(Collectors.toUnmodifiableMap(s -> s, s -> 1))`?

**Answer:** Throws `IllegalStateException` because two elements produce the same key `"A"` and there is no merge function.

**Question 2.** If `Integer::sum` is added as the third argument, what is `get("A")`?

**Answer:** `2`. The two values of `1` are summed into one value for key `A`.

**Question 3.** What does `mergeFunction` receive? Does it receive the key directly?

**Answer:** It is a `BinaryOperator<U>` taking **two values of type `U`** and returning one `U` value; the signature has no key parameter.

**Question 4.** Why is `Integer::max` better suited for parallel streams than `(a,b)->a-b`?

**Answer:** `max` is associative; subtraction is not associative and can produce different results when grouping changes.

**Question 5.** Can you call `put` on the map returned by `toUnmodifiableMap`?

**Answer:** No. Mutators are rejected, typically with `UnsupportedOperationException`.

**Question 6.** What happens if `keyMapper` or `valueMapper` returns `null`?

**Answer:** `collect` throws `NullPointerException`; the resulting Map forbids null keys and null values.

**Question 7.** Can you call `Collectors.toUnmodifiableMap(key, value, merge, LinkedHashMap::new)`?

**Answer:** There is no fourth overload. Use `Collectors.toMap` with a map factory and wrap an appropriate snapshot if you need an unmodifiable Map iterating in order.

**Question 8.** Why does the example use `new TreeMap<>(totals)` when printing?

**Answer:** Because an unmodifiable Map does not guarantee iteration order; `TreeMap` sorts by key, keeping stdout deterministic.

**Question 9.** If you want to store all values for a key instead of merging into a single value, what should you use?

**Answer:** Consider `Collectors.groupingBy` producing `Map<K,List<T>>` and then protect/copy the lists and map upon publishing. Do not use a merger that picks one value and drops occurrences.

## 13. Current Authoritative References

- [Oracle Java SE 26 — Collectors](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Collectors.html): current documentation for both `toUnmodifiableMap` overloads, duplicate key handling, null rules, Java 10 introduction, and relation to `Map.merge`.
- [Oracle Java SE 17 — Collectors](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/stream/Collectors.html): same contract on Java 17, useful for verifying projects with `--release 17`.
- [Oracle Java SE 17 — Map.merge](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Map.html#merge(K,V,java.util.function.BiFunction)): key/value merge semantics, including the case where the remapping function returns null.
- [Oracle Java SE 17 — BinaryOperator](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/function/BinaryOperator.html): functional interface taking two values of the same type.
- [Oracle Java SE 17 — Collectors.toMap](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/stream/Collectors.html#toMap(java.util.function.Function,java.util.function.Function,java.util.function.BinaryOperator,java.util.function.Supplier)): overload with `mapFactory` when implementation control is needed.
- [Oracle Java SE 17 — Map.copyOf](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Map.html#copyOf(java.util.Map)): creates an unmodifiable map from an existing Map; not a tool for auto-merging duplicates.
- [Dev.java — Collectors](https://dev.java/learn/api/streams/collectors/): learning guide on collectors and collecting streams into collections according to contract.

**Remember:** `Collectors.toUnmodifiableMap(keyMapper, valueMapper, mergeFunction)` is the tool for **merging the values of elements that produce duplicate keys** into a single entry inside an **unmodifiable Map**. The merge function must reflect the exact business rule, and should be associative and side-effect-free for stable execution. If duplicate keys are errors, use the two-argument overload; if all values must be preserved, choose a grouping model instead of losing data via an unsuitable merge.
