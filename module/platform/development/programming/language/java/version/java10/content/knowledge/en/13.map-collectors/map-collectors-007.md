# `null` Rules for Keys, Values, and Functions Passed to `Collectors.toUnmodifiableMap` (Java 10+)

## 1. Objective: Distinguishing Three Kinds of `null`

Since **Java 10**, `java.util.stream.Collectors.toUnmodifiableMap(...)` creates a `Collector` that collects elements of a `Stream<T>` into an **unmodifiable `Map<K,V>`**. This method has two overloads:

- `toUnmodifiableMap(keyMapper, valueMapper)`: disallows duplicate keys.
- `toUnmodifiableMap(keyMapper, valueMapper, mergeFunction)`: lets you specify how to combine values when keys collide.

**The most important rule:** neither overload **allows the final result to contain a `null` key or a `null` value**. Furthermore, the functions passed as arguments themselves must also be non-`null`. These two kinds of conditions are checked at different times.

Four situations must be distinguished:

| Situation | Behavior |
| --- | --- |
| The `keyMapper` argument is `null` | Throws `NullPointerException` when **creating the Collector** |
| The `valueMapper` argument is `null` | Throws `NullPointerException` when **creating the Collector** |
| The `mergeFunction` argument is `null` in the three-argument overload | Throws `NullPointerException` when **creating the Collector** |
| A valid `keyMapper` or `valueMapper` **returns `null`** for an element | Throws `NullPointerException` during **collection**; no resulting Map is created successfully |
| A valid `mergeFunction` **returns `null`** when resolving a duplicate key | Under `Map.merge` semantics, **removes the mapping for that key** rather than storing a `null` value |

The last row is a subtle nuance that is easy to confuse: **"the merge function is `null`"** and **"the merge function returns `null`"** are two completely different events.

These are API rules that still apply in modern Java, not quirks of a specific JDK release. Do not infer that every Map-producing Collector shares the exact same null rules.

## 2. The Two Signatures and the Role of Each Function

The API has the general signatures, written in abbreviated form:

~~~java
static <T, K, U> Collector<T, ?, Map<K, U>> toUnmodifiableMap(
        Function<? super T, ? extends K> keyMapper,
        Function<? super T, ? extends U> valueMapper);

static <T, K, U> Collector<T, ?, Map<K, U>> toUnmodifiableMap(
        Function<? super T, ? extends K> keyMapper,
        Function<? super T, ? extends U> valueMapper,
        BinaryOperator<U> mergeFunction);
~~~

These are **reference signatures from the library**, not two methods to define in your own class.

`T` is the stream element type; `K` is the key type; `U` is the value type. The functions:

1. **`keyMapper`:** takes an element `T` and computes key `K`.
2. **`valueMapper`:** takes the same element `T` and computes value `U`.
3. **`mergeFunction`:** provided only in the three-argument overload, used to resolve multiple values for the same key according to the combining semantics described by `Map.merge`.

Valid example with two non-null mappers and no duplicate keys:

~~~java
import java.util.Map;
import java.util.stream.Collectors;
import java.util.stream.Stream;

// Statements placed inside a method:
Map<String, Integer> prices = Stream.of("A:2", "B:4")
        .collect(Collectors.toUnmodifiableMap(
                s -> s.substring(0, 1),
                s -> Integer.parseInt(s.substring(2))));

System.out.println(prices.get("A")); // 2
System.out.println(prices.get("B")); // 4
~~~

The result is unmodifiable: `prices.put("C", 5)` compiles under the `Map` interface, but throws `UnsupportedOperationException` at runtime.

## 3. `keyMapper` Is `null` — Fails Immediately When Constructing the Collector

A **`keyMapper` function** is an argument of type `Function`. It must not be a `null` reference:

~~~java
// Intentionally erroneous snippet (do not put in a succeeding program):
var collector = Collectors.<String, String, Integer>
        toUnmodifiableMap(null, String::length);
// Throws NullPointerException right at the toUnmodifiableMap call.
~~~

Crucially, **the error occurs before iterating the stream**. No input element is needed, and `collect` does not need to be invoked to detect the invalid function argument.

A realistic case:

~~~java
java.util.function.Function<String, String> keyMapper = null;

var empty = java.util.stream.Stream.<String>empty();

// empty.collect(Collectors.toUnmodifiableMap(
//         keyMapper, String::length));
// Still fails: Collectors.toUnmodifiableMap receives a null keyMapper.
~~~

**An empty stream does not bypass checking the mapper arguments themselves.** If passing a dynamically configured function, verify that it was created properly before passing it to `Collectors.toUnmodifiableMap`.

## 4. `valueMapper` Is `null` — Also Fails When Constructing the Collector

Similarly:

~~~java
// Intentionally erroneous snippet:
var collector = Collectors.<String, String, Integer>
        toUnmodifiableMap(
                java.util.function.Function.identity(),
                null);
// Throws NullPointerException: the valueMapper reference is null.
~~~

Here, `null` is the **function object** passed in; it is not a value computed by the function.

If a developer only wants to transform values with a simple expression, pass a valid lambda:

~~~java
var collector = Collectors.toUnmodifiableMap(
        (String s) -> s,
        (String s) -> s.length());
~~~

In the second snippet, both mappers are valid function objects. Whether they return null or not depends on the data when `collect` executes.

## 5. `mergeFunction` Is `null` in the Three-Argument Overload

The third overload requires a non-null `mergeFunction` argument even when the input **has no duplicate keys**:

~~~java
// Intentionally erroneous snippet:
var collector = Collectors.<String, String, Integer>
        toUnmodifiableMap(
                java.util.function.Function.identity(),
                String::length,
                null);
// Throws NullPointerException immediately when creating the Collector.
~~~

You cannot pass `null` to mean "I don't need duplicate handling." If the source is guaranteed to have unique keys, choose the **two-argument overload**. If the source can have duplicates, pass a valid `BinaryOperator<U>` with an explicit handling policy.

~~~java
var collector = Collectors.toUnmodifiableMap(
        (String s) -> s.substring(0, 1),
        (String s) -> Integer.parseInt(s.substring(2)),
        Integer::sum); // mergeFunction is a valid method reference
~~~

**Note:** `mergeFunction` not being allowed to be null is different from the question **can the return value of the merge function be null**. Those are two separate issues; Section 8 explains null return values from the merge function.

## 6. Valid `keyMapper` That **Returns `null`** — Fails During `collect`

Suppose the mapper is a valid lambda, yet returns null for certain data:

~~~java
var result = java.util.stream.Stream.of("A", "B")
        .collect(java.util.stream.Collectors.toUnmodifiableMap(
                s -> s.equals("B") ? null : s, // B -> null key
                String::length));
// Throws NullPointerException during collect.
~~~

There is no `Map` result containing a `null -> 1` mapping. `toUnmodifiableMap` does not accept null keys.

Why distinguish the timing?

- `Collectors.toUnmodifiableMap(keyMapper, valueMapper)` receives **two non-null function objects**, so creating the collector succeeds.
- When the stream is processed, `keyMapper.apply("B")` produces a **null key value**.
- The collector contract forbids null keys and throws `NullPointerException`; it does not produce an unmodifiable map containing null.

Do not rely on whether the exception happens in the accumulator or finisher, as implementation details can vary. What the API guarantees is that **a result with a null key is not accepted**.

### Do not confuse with mutable `Map`s

Some implementations such as `HashMap` can hold a null key. However, the collector under discussion **is not defined as "create a HashMap and keep all of its capabilities."** The target of `toUnmodifiableMap` is an unmodifiable map **with no null keys/values**. Do not extrapolate `HashMap` rules onto this collector API.

## 7. Valid `valueMapper` That **Returns `null`** — Also Fails During `collect`

~~~java
var result = java.util.stream.Stream.of("A", "B")
        .collect(java.util.stream.Collectors.toUnmodifiableMap(
                java.util.function.Function.identity(),
                s -> s.equals("B") ? null : s.length()));
// Throws NullPointerException because valueMapper("B") is null.
~~~

This case is independent of whether keys collide. The example above has distinct keys `"A"` and `"B"`; it still fails because the value for `"B"` is null.

Points to remember:

- **A `null` value is not a "valid empty slot"** in a map created by `toUnmodifiableMap`.
- **Do not expect the collector to automatically drop records with null values.**
- Do not expect the merge function to handle null values: `valueMapper` is required to return a valid non-null value before resolving duplicate keys.

A common real-world bug is writing `record -> record.getOptionalField()` when the getter can return null. If data can be incomplete, pick a policy to **reject with an error, drop the record, or substitute a value** before calling the collector, rather than producing a null value and hoping it gets handled automatically.

## 8. Duplicate Keys, the Merge Function, and a Very Special `null` Case

### Without a merge function: duplicate keys cause `IllegalStateException`

~~~java
var result = java.util.stream.Stream.of("A:2", "A:3")
        .collect(java.util.stream.Collectors.toUnmodifiableMap(
                s -> s.substring(0, 1),
                s -> Integer.parseInt(s.substring(2))));
// Throws IllegalStateException because two elements share key "A".
~~~

This is a **duplicate-key error**, not an NPE. Two-argument `toUnmodifiableMap(keyMapper, valueMapper)` requires resulting keys to be unique under `equals`.

### With a merge function: resolves duplicates by policy

~~~java
var merged = java.util.stream.Stream.of("A:2", "A:3", "B:4")
        .collect(java.util.stream.Collectors.toUnmodifiableMap(
                s -> s.substring(0, 1),
                s -> Integer.parseInt(s.substring(2)),
                Integer::sum));

System.out.println(merged.get("A")); // 5
System.out.println(merged.get("B")); // 4
~~~

`Integer::sum` is a valid non-null function; when encountering `2` and `3` for key `A`, the collector merges them into `5`. The resulting map remains unmodifiable.

### `mergeFunction` **returning `null`**: removes the mapping, does not store null

According to the API, the merge function is used with the semantics of `Map.merge`. In `Map.merge`, if the combining function returns `null`, **the mapping for the corresponding key is removed**. Thus:

~~~java
var removed = java.util.stream.Stream.of("A:2", "A:3")
        .collect(java.util.stream.Collectors.toUnmodifiableMap(
                s -> s.substring(0, 1),
                s -> Integer.parseInt(s.substring(2)),
                (oldValue, newValue) -> null));

System.out.println(removed.size()); // 0
~~~

**Example tested on JDK 24.** When the second element shares key `"A"`, `mergeFunction` **is called and returns null**, causing the `"A"` mapping to be removed from the result. There is no `A -> null` mapping, so it does not violate the "resulting map contains no nulls" rule.

Distinguish the three cases:

| Case | Behavior |
| --- | --- |
| Argument `mergeFunction = null` | `NullPointerException` when creating the collector |
| `valueMapper` returns `null` | `NullPointerException` during collection |
| Valid `mergeFunction` returns `null` on duplicate key | Removes the corresponding mapping per `Map.merge` |

**Warning:** using `null` from a merge function to delete a key is `Map.merge` semantics, **not a way to automatically filter out records with missing data**. If a key appears again after being removed, the mapping can be added back. If the problem requires "dropping all incomplete records," filtering with `Stream.filter` is usually much clearer.

Do not state that all functions returning null are rejected, as doing so misstates this special case of `mergeFunction`.

## 9. `null` Input Elements in `Stream`: Different from Null Keys/Values

A `Stream<T>` can contain a **`null` element** if the stream source allows it. `toUnmodifiableMap` does not say "forbid every null input element" independently of the mappers; what it requires is that **mapped keys and mapped values are non-null**.

If the mappers safely handle a null element and produce non-null keys and values, collection can succeed:

~~~java
var result = java.util.stream.Stream.<String>of("A", null)
        .collect(java.util.stream.Collectors.toUnmodifiableMap(
                s -> s == null ? "MISSING" : s,
                s -> s == null ? 0 : s.length()));

System.out.println(result.get("MISSING")); // 0
~~~

This example has been tested and run. The `null` source object is transformed by the mappers into **key `"MISSING"` and value `0`**, both valid. If `String::length` were used instead on a null element, calling `length` itself would throw NPE; that is a failure **inside the mapper**, not proof of a new rule that every stream null is blocked immediately upon entry to the collector.

In business data, **do not blindly encode all nulls into the same `"MISSING"` key** if multiple missing records represent distinct items: they can cause **duplicate key** collisions. Define the policy clearly before mapping null to a sentinel.

A clearer option when null means "no record":

~~~java
var result = java.util.stream.Stream.<String>of("A", null, "B")
        .filter(java.util.Objects::nonNull)
        .collect(java.util.stream.Collectors.toUnmodifiableMap(
                java.util.function.Function.identity(),
                String::length));
~~~

Here `null` is filtered out **before running the mappers**. Only do this when the business contract genuinely permits dropping null records.

## 10. Complete Program and Verifiable `stdout`

Save as **`UnmodifiableMapNullRulesDemo.java`**:

~~~java
import java.util.Map;
import java.util.function.Function;
import java.util.stream.Collectors;
import java.util.stream.Stream;

public class UnmodifiableMapNullRulesDemo {

    private static void expectNpe(String label, Runnable action) {
        try {
            action.run();
            System.out.println(label + "=unexpected");
        } catch (NullPointerException ex) {
            System.out.println(label + "=NPE");
        }
    }

    private static void expectIse(String label, Runnable action) {
        try {
            action.run();
            System.out.println(label + "=unexpected");
        } catch (IllegalStateException ex) {
            System.out.println(label + "=ISE");
        }
    }

    public static void main(String[] args) {
        var ok = Stream.of("A:2", "B:4")
                .collect(Collectors.toUnmodifiableMap(
                        s -> s.substring(0, 1),
                        s -> Integer.parseInt(s.substring(2))));

        System.out.println("okSize=" + ok.size());
        System.out.println("okA=" + ok.get("A"));

        // Two valid mappers that generate a null key or value.
        expectNpe("nullKey", () -> Stream.of("A", "B")
                .collect(Collectors.toUnmodifiableMap(
                        s -> s.equals("B") ? null : s,
                        String::length)));

        expectNpe("nullValue", () -> Stream.of("A", "B")
                .collect(Collectors.toUnmodifiableMap(
                        Function.identity(),
                        s -> s.equals("B") ? null : s.length())));

        // The function arguments themselves are null: fails when creating the collector.
        expectNpe("nullKeyMapper", () ->
                Collectors.<String, String, Integer>toUnmodifiableMap(
                        null, String::length));

        expectNpe("nullValueMapper", () ->
                Collectors.<String, String, Integer>toUnmodifiableMap(
                        Function.identity(), null));

        expectNpe("nullMergeFunction", () ->
                Collectors.<String, String, Integer>toUnmodifiableMap(
                        Function.identity(), String::length, null));

        // Duplicate keys without a merge function.
        expectIse("duplicateKey", () -> Stream.of("A:2", "A:3")
                .collect(Collectors.toUnmodifiableMap(
                        s -> s.substring(0, 1),
                        s -> Integer.parseInt(s.substring(2)))));

        // With a valid merge function.
        Map<String, Integer> merged =
                Stream.of("A:2", "A:3", "B:4")
                        .collect(Collectors.toUnmodifiableMap(
                                s -> s.substring(0, 1),
                                s -> Integer.parseInt(s.substring(2)),
                                Integer::sum));

        System.out.println("mergedA=" + merged.get("A"));
        System.out.println("mergedB=" + merged.get("B"));

        // Merge function result is null -> removes mapping A.
        var removed = Stream.of("A:2", "A:3")
                .collect(Collectors.toUnmodifiableMap(
                        s -> s.substring(0, 1),
                        s -> Integer.parseInt(s.substring(2)),
                        (x, y) -> null));

        System.out.println("nullMergeResultSize=" + removed.size());

        // Null stream element safely handled by mappers.
        var handledNullElement = Stream.<String>of("A", null)
                .collect(Collectors.toUnmodifiableMap(
                        s -> s == null ? "MISSING" : s,
                        s -> s == null ? 0 : s.length()));

        System.out.println("nullElementHandled="
                + handledNullElement.get("MISSING"));

        try {
            ok.put("C", 5);
        } catch (UnsupportedOperationException ex) {
            System.out.println("put=blocked");
        }
    }
}
~~~

Compile and run with **JDK 17+**. All APIs and syntax in the program have existed since **Java 10**:

~~~bash
javac UnmodifiableMapNullRulesDemo.java
java UnmodifiableMapNullRulesDemo
~~~

**`stdout`:**

~~~text
okSize=2
okA=2
nullKey=NPE
nullValue=NPE
nullKeyMapper=NPE
nullValueMapper=NPE
nullMergeFunction=NPE
duplicateKey=ISE
mergedA=5
mergedB=4
nullMergeResultSize=0
nullElementHandled=0
put=blocked
~~~

How to read the output:

1. `okSize=2`, `okA=2`: both mappers produce valid keys and values.
2. `nullKey=NPE` and `nullValue=NPE`: mappers returning null during collection are rejected.
3. The three lines `null...Mapper=NPE` / `nullMergeFunction=NPE`: **the function arguments are null**, so the corresponding collectors cannot be created.
4. `duplicateKey=ISE`: the two-argument overload does not accept duplicate keys according to `equals`.
5. `mergedA=5`, `mergedB=4`: the three-argument overload resolves duplicate keys using `Integer::sum`.
6. `nullMergeResultSize=0`: the merge function returned null, so the mapping was removed per `Map.merge`.
7. `nullElementHandled=0`: a null stream element was mapped by mappers into a valid key and value.
8. `put=blocked`: the returned Map is unmodifiable; calling `put` throws `UnsupportedOperationException`.

The test does not print the entire map directly, because maps created by `toUnmodifiableMap` **do not guarantee iteration order**. The assertions above use `get`/`size`, so they remain deterministic.

## 11. Designing Null Handling in Applications

### A. Fail clearly when the source is missing required fields

When every record must have a key and value, you can check upfront or right inside the mappers:

~~~java
record UserRole(String userId, String role) {}

// Illustrative snippet inside a method:
var result = users.stream()
        .collect(Collectors.toUnmodifiableMap(
                user -> java.util.Objects.requireNonNull(
                        user.userId(), "userId must not be null"),
                user -> java.util.Objects.requireNonNull(
                        user.role(), "role must not be null")));
~~~

Here `UserRole` is an example record type; `users` is assumed to be `Collection<UserRole>` or a type supporting `stream()`. **Records are a standard feature since Java 16**, so this snippet requires **JDK 17+**; the `toUnmodifiableMap` API itself has existed since Java 10.

To keep Java 10 compilation compatibility, use an ordinary class with corresponding getters. What matters is not the record syntax, but that **mappers must produce non-null keys/values**. `Objects.requireNonNull` provides a clear message when data violates the contract.

### B. Drop records with missing keys or values — only when permitted

Suppose data may be incomplete and business rules allow dropping incomplete records altogether:

~~~java
// Inside a method, users is a Stream<User> or list of Users.
// User has methods userId() and role() returning String.

var result = users.stream()
        .filter(u -> u != null
                && u.userId() != null
                && u.role() != null)
        .collect(Collectors.toUnmodifiableMap(
                u -> u.userId(),
                u -> u.role()));
~~~

**Warning:** this is **illustrative code requiring a corresponding `User` class**, not a standalone program. Filtering can drop records; only use this when "skipping incomplete records" is a genuine business requirement. After filtering, **you must still handle potential duplicate keys** (either via unique data or the three-argument overload).

When data can be mutated from another thread, the filtering step and collection step do not automatically guarantee a consistent snapshot; proper concurrent access design is required.

### C. Replace `null` with a meaningful value

~~~java
var result = java.util.stream.Stream.<String>of("A", null)
        .collect(java.util.stream.Collectors.toUnmodifiableMap(
                s -> s == null ? "<MISSING>" : s,
                s -> s == null ? 0 : s.length()));
~~~

This is technically valid, but **the key `"<MISSING>"` could collide** with a real value or another missing record. Design an unambiguous sentinel key, or use a dedicated key type representing missing data.

Do not automatically turn null into an empty string if an empty string is also a valid domain value.

## 12. Comparing with `toMap` and `Map.copyOf` to Avoid Misapplying Rules

**`Collectors.toUnmodifiableMap`** was added in Java 10, returns an unmodifiable map, and requires non-null keys and values.

**`Collectors.toMap`** creates maps through overloads with their own contracts; overloads without a `mapFactory` do not guarantee a specific map implementation type. Do not rely on the current JDK happening to use an implementation supporting null keys to conclude every `toMap` accepts nulls. When a specific null policy is required, read the API contract you are actually using and pick/design the target map appropriately.

**`Map.copyOf(existingMap)`** is also from Java 10 and returns an unmodifiable result without nulls, but it takes **an existing map** rather than a stream and two mappers. If the source map contains a null key or null value, `Map.copyOf` throws `NullPointerException`. It does not replace mapper and duplicate handling in `toUnmodifiableMap`.

Example:

~~~java
var built = java.util.stream.Stream.of("A", "B")
        .collect(java.util.stream.Collectors.toUnmodifiableMap(
                java.util.function.Function.identity(),
                String::length));

// built: Map<String, Integer>, unmodifiable, non-null.
System.out.println(built.get("A")); // 1
~~~

If you need a **modifiable** map, intentionally construct a `HashMap` or suitable map type, and handle nullable keys/values per that type's contract. Do not call `put` on the result of `toUnmodifiableMap` expecting it to be mutable.

## 13. Common Errors When Debugging

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| NPE directly at `Collectors.toUnmodifiableMap(...)` | `keyMapper`, `valueMapper`, or `mergeFunction` was passed as **null** | Check function references before building the collector |
| NPE when stream reaches a record | A valid mapper returned a `null` key or value, or the mapper itself dereferenced a null input | Inspect data and each mapper's output; add clear error messages |
| `IllegalStateException` | Two elements produced **duplicate keys** while using the two-argument overload | Verify key uniqueness or use the overload with a merge policy |
| No NPE seen when merge returns null | Under `Map.merge`, a null result can **remove the mapping** | Distinguish from `valueMapper` returning null; review business policy |
| `UnsupportedOperationException` after collection | Trying to mutate an unmodifiable map via `put`/`remove`/... | Create a new mutable map if updates are needed, or build the map before publishing |
| Different results due to printing the map | Map has no iteration order guarantee | Check `get`, `size`, `containsKey` instead of `toString()` order |

During diagnosis, separate the steps: **creating the collector → mapping each element to key/value → resolving duplicate keys → finalizing the unmodifiable map**. Each stage has its own characteristic set of failures.

**Do not treat the NPE message text as a contract:** the exception type and error conditions are specified by the API, but exact message wording or stack frame locations can vary across JDKs.

## 14. Self-Check Exercises

### Question 1 — Does an empty stream source exempt a null mapper?

~~~java
// Intentionally erroneous snippet:
var collector = Collectors.<String, String, Integer>
        toUnmodifiableMap(null, String::length);
~~~

**Answer:** No. `keyMapper` is `null`, so NPE occurs immediately when building the collector, even if intended for an empty stream.

### Question 2 — What happens when a mapper returns null?

~~~java
var result = java.util.stream.Stream.of("A", "B")
        .collect(java.util.stream.Collectors.toUnmodifiableMap(
                s -> s.equals("B") ? null : s,
                String::length));
~~~

**Answer:** NPE during `collect` because the key mapped from `"B"` is null. Replace with a valid key, filter records beforehand, or explicitly reject records missing keys.

### Question 3 — Duplicate keys without a merge function?

~~~java
var result = java.util.stream.Stream.of("A:2", "A:3")
        .collect(java.util.stream.Collectors.toUnmodifiableMap(
                s -> s.substring(0, 1),
                s -> Integer.parseInt(s.substring(2))));
~~~

**Answer:** `IllegalStateException` because the two `"A"` keys are equal. This is not a null error.

### Question 4 — Does a merge function returning null store a null value?

~~~java
var result = java.util.stream.Stream.of("A:2", "A:3")
        .collect(java.util.stream.Collectors.toUnmodifiableMap(
                s -> s.substring(0, 1),
                s -> Integer.parseInt(s.substring(2)),
                (first, second) -> null));

System.out.println(result.size());
~~~

**Answer:** Prints `0` in this example. Under `Map.merge` semantics, the `"A"` mapping is removed; `"A" -> null` is not stored.

### Question 5 — Is a stream containing a null element always rejected?

~~~java
var result = java.util.stream.Stream.<String>of(null)
        .collect(java.util.stream.Collectors.toUnmodifiableMap(
                s -> "MISSING", s -> 0));

System.out.println(result.get("MISSING"));
~~~

**Answer:** Prints `0`; both mappers produce non-null outputs. Only if a mapper dereferences the null reference or returns a null key/value can an NPE occur in this case.

## 15. Key Takeaways

- `Collectors.toUnmodifiableMap` (**Java 10+**) creates an **unmodifiable map with no `null` keys or values**.
- **`keyMapper` and `valueMapper` must be non-`null`**. For the three-argument overload, **`mergeFunction` must also be non-`null`**; violating this causes an NPE when creating the collector.
- **Returning null from `keyMapper` or `valueMapper`** causes an NPE during collection.
- **Duplicate keys** in the two-argument overload cause **`IllegalStateException`**; the three-argument overload resolves them via a merge policy.
- **A valid `mergeFunction` returning null** does not store a null value: under `Map.merge`, the corresponding mapping is removed.
- **A `null` stream element is not immediately equivalent to a null key/value**; mappers can transform it into valid outputs if business rules permit.
- To handle missing data, **validate, filter, or convert intentionally** before collecting; do not rely on the collector silently dropping nulls.

### Official References

- [Java SE 26 — `Collectors.toUnmodifiableMap(Function, Function)`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Collectors.html#toUnmodifiableMap(java.util.function.Function,java.util.function.Function)): forbids null keys/values, forbids null mapper arguments, duplicates cause `IllegalStateException`.
- [Java SE 26 — `Collectors.toUnmodifiableMap(Function, Function, BinaryOperator)`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Collectors.html#toUnmodifiableMap(java.util.function.Function,java.util.function.Function,java.util.function.BinaryOperator)): non-null `mergeFunction`, resolves duplicates per `Map.merge`.
- [Java SE 26 — `Map.merge`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Map.html#merge(K,V,java.util.function.BiFunction)): when the remapping function returns null, removes the mapping.
