# Java 10 — Building Lookup Tables from Streams with Explicit Conflict Policies

## 1. Lesson Objectives

A **lookup table** of type `Map<K, V>` allows fast data retrieval by key: product code → product, employee ID → profile, location code → configuration details. When converting a `Stream<T>` into a `Map<K, V>`, what matters is not only choosing `keyMapper` and `valueMapper`. We must also decide **what happens if two elements produce the same key**.

Java 8 provides `Collectors.toMap(...)` and `Collectors.groupingBy(...)`. Java 10 adds `Collectors.toUnmodifiableMap(...)`, well-suited when the result is a lookup table published under a contract **forbidding modification of key–value pairs**. These APIs remain standard tools in modern Java.

After this lesson, you will be able to:

1. Recognize what constitutes a key collision under `equals` and why input data can produce duplicate keys after a normalization step.
2. Explicitly apply policies to **fail on error, keep first, keep last, sum, choose by priority**, or **retain all values**.
3. Compare `toMap` (Java 8), `toUnmodifiableMap` (Java 10), and `groupingBy` when building lookup tables.
4. Properly handle `null`, key uniqueness, iteration order, result immutability, and concurrent data.
5. Write runnable Java 17+ programs, predict exact stdout, and write tests verifying conflict policies.
6. Avoid ambiguous "keep last" policies when streams are unordered or run in parallel.

**Focus:** this lesson teaches designing **explicit conflict contracts**, not just picking the shortest overload. Examples use `record` for conciseness and safety in Java 17+; `record` is a Java 16 feature, while the `toUnmodifiableMap` collector is the part introduced in Java 10.

## 2. Right Mindset: One Value per Key

`Map<K, V>` does not store two distinct mappings sharing the same key under the key's equality relation. Given two rows:

```text
sku="A-1", name="alpha",     quantity=2
sku="A-1", name="alpha-new", quantity=5
```

the mapping `sku -> item` has a **conflict**. Both objects cannot be stored as two independent values under the same `"A-1"` key in `Map<String, Item>`.

The duplicate check rule is the key's `equals` relation. With common hash-map implementations, `hashCode` must also be consistent with `equals`. Two strings `"a-1"` and `"A-1"` are unequal under `String.equals`, yet if the application normalizes keys with `toUpperCase(Locale.ROOT)` before collecting, both can become **the same key** `"A-1"`.

**Contracts to choose before writing a collector:**
- Must the key be **strictly unique**?
- If duplicated, is that a **data error**, or two valid records to combine?
- If keeping one record, **which one wins**, based on source order or business priority?
- If all records are needed, should the value type be `List<V>` instead of `V`?
- Is the table allowed to be updated after construction?
- Is a fixed display order required, or only key-based lookup?

No single default conflict policy fits all datasets.

## 3. Three Important API Families

### 3.1. `Collectors.toMap` — Java 8

Common overloads:

```java
Collectors.toMap(keyMapper, valueMapper)
Collectors.toMap(keyMapper, valueMapper, mergeFunction)
Collectors.toMap(keyMapper, valueMapper, mergeFunction, mapFactory)
```

These are **usage signatures**, not complete calls when arguments are omitted.

- **Two arguments:** if two elements produce duplicate keys under `equals`, `collect` throws `IllegalStateException`.
- **Three arguments:** on duplicate keys, uses `mergeFunction` to combine the two values.
- **Four arguments:** as above, adding `mapFactory` to pick the resulting map implementation, e.g., `LinkedHashMap::new`.

**Do not rely on `toMap` returning a mutable `HashMap`.** The Javadoc does not guarantee implementation type, mutability, serializability, or thread-safety for overloads without a factory. If a specific mutable map type is required, specify a factory; if an unmodifiable map is required, use `toUnmodifiableMap` or freeze the result properly.

### 3.2. `Collectors.toUnmodifiableMap` — Java 10

Two overloads:

```java
Collectors.toUnmodifiableMap(keyMapper, valueMapper)
Collectors.toUnmodifiableMap(keyMapper, valueMapper, mergeFunction)
```

- Both create a map that **disallows adding, removing, or replacing mappings**.
- The **two-argument** overload throws `IllegalStateException` on duplicate keys.
- The **three-argument** overload uses `mergeFunction` to resolve values on collision.
- Both **reject null keys and null values**, throwing `NullPointerException` if a mapper returns null.
- The resulting map **does not guarantee iteration order**; do not use `toString()` as an ordering contract.
- Unmodifiable does not mean **deep immutable**: mutable key/value objects can still have properties modified through another reference.

This is the Java 10 tie-in: teams can publish a read-only lookup table directly at the terminal collector, instead of collecting a map and relying on a convention not guaranteed by the API.

### 3.3. `Collectors.groupingBy` — Java 8

When **one key validly has multiple values**, the problem is not "pick a winner" but **keep the group**:

```java
Collectors.groupingBy(classifier)
Collectors.groupingBy(classifier, downstreamCollector)
Collectors.groupingBy(classifier, mapFactory, downstreamCollector)
```

For example, the result is `Map<String, List<Item>>`; items sharing a normalized SKU are placed together in a list. `groupingBy` does not automatically return an unmodifiable map or unmodifiable lists; if a read-only lookup is needed, choose an appropriate downstream collector and explicitly freeze the outer map.

**Selection criteria:**
- One key **must have one** value → `toMap`/`toUnmodifiableMap` with conflict handling.
- One key **may have multiple** valid values → `groupingBy`.
- Need per-key count/sum → can use a merge collector or `groupingBy(..., summingInt(...))`, picking whichever reads clearest for the business rule.

## 4. Conflict Policy Table

| Policy | Common Merge Function | When Appropriate | Risks to Remember |
|---|---|---|---|
| **Fail on duplicate** | Omit `mergeFunction` in 2-arg overload | Key must be strictly unique | Bad data makes `collect` throw `IllegalStateException` |
| **Keep first seen** | `(existing, incoming) -> existing` | Source has **deterministic order** and earliest wins | Do not use when order is undefined |
| **Keep last seen** | `(existing, incoming) -> incoming` | Ordered data where later entry may overwrite | Does not mean "chronologically latest" unless sorted |
| **Sum numbers** | `Integer::sum` | Total quantity/value per key | Check numeric overflow, type width, rounding rules |
| **Select highest priority** | `BinaryOperator.maxBy(comparator)` | Clear timestamp, version, or priority | Comparator needs complete tie-breaking rules |
| **Keep all records** | Do not use a single `V`; use `groupingBy` for `List<V>` | Duplicate keys are valid | Must design mutability of elements and sublists |
| **Merge lists** | Merge list values into a new list | Want `Map<K, List<V>>` with custom structure | Need clear ordering and avoid mutating shared lists in merge |

**Important note:** `mergeFunction` in these overloads takes **two `V` values**, not the key `K`. It is not `(key, old, new) -> ...`. If an error message must state the exact colliding key, pre-check duplicates, store the key inside the value, or group by key to validate; do not imagine `mergeFunction` takes a third key parameter.

## 5. Normalizing Keys Before Checking Conflicts

Example of product SKUs with extra whitespace and case insensitivity:

```java
static String canonicalSku(String raw) {
    return raw.strip().toUpperCase(Locale.ROOT);
}
```

This is an illustrative method inside a class, requiring `import java.util.Locale`. `String.strip()` was added in **Java 11**, and `Locale.ROOT` specifies a language-neutral locale for string normalization. If code must target **Java 10**, replace `strip()` with whitespace handling appropriate to that API; do not misattribute `strip()` as a Java 10 feature.

From:

```text
" A-1 " -> "A-1"
"b-2"   -> "B-2"
"a-1"   -> "A-1"
```

the first and last values collide **only after normalization**. Collecting with `toMap(Item::sku, ...)` without normalization easily misses logical duplicates.

**Good conventions for lookup tables:**

1. Define the key type and domain equality rules.
2. Normalize keys **once**, consistently during map construction and lookup.
3. Validate that keys are non-empty, non-null, and match allowed formats if required by business rules.
4. Pick the duplicate policy based on **the normalized key**.
5. Do not call `toLowerCase()`/`toUpperCase()` without considering locale and Unicode nuances for important identifiers. Real canonicalization rules must be domain-defined, not ad-hoc string tweaks.

If the key is a custom object, ensure `equals/hashCode` are stable; mutating a key field after inserting into a hash-map can break lookups.

## 6. Complete Java 17+ Example: Fail, Keep First, Keep Last, Sum

File: **`LookupPolicyDemo.java`**

```java
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Set;
import java.util.function.Function;
import java.util.stream.Collectors;

public class LookupPolicyDemo {

    // record since Java 16; this example targets Java 17+.
    record Item(String sku, String name, int quantity) {}

    static String canonical(Item item) {
        return item.sku().strip().toUpperCase(Locale.ROOT);
    }

    public static void main(String[] args) {
        var items = List.of(
            new Item(" A-1 ", "alpha", 2),
            new Item("b-2", "beta", 3),
            new Item("a-1", "alpha-new", 5),
            new Item("C-3", "gamma", 4)
        );

        // 1. Strict uniqueness policy: disallow duplicate keys.
        try {
            items.stream().collect(Collectors.toUnmodifiableMap(
                LookupPolicyDemo::canonical, Function.identity()));
            System.out.println("duplicateRejected=false");
        } catch (IllegalStateException ex) {
            System.out.println("duplicateRejected=true");
        }

        // 2. Keep first occurrence in an ordered List source.
        var first = items.stream().collect(Collectors.toUnmodifiableMap(
            LookupPolicyDemo::canonical,
            Function.identity(),
            (oldValue, newValue) -> oldValue));

        // 3. Keep last occurrence in an ordered List source.
        var last = items.stream().collect(Collectors.toUnmodifiableMap(
            LookupPolicyDemo::canonical,
            Function.identity(),
            (oldValue, newValue) -> newValue));

        // 4. Total quantity per SKU; value type in Map is Integer.
        var totals = items.stream().collect(Collectors.toUnmodifiableMap(
            LookupPolicyDemo::canonical,
            Item::quantity,
            Integer::sum));

        // 5. When key insertion order must be preserved, specify a factory explicitly.
        var ordered = items.stream().collect(Collectors.toMap(
            LookupPolicyDemo::canonical,
            Function.identity(),
            (oldValue, newValue) -> oldValue,
            LinkedHashMap::new));

        System.out.println("keys=" + first.size());
        System.out.println("firstA=" + first.get("A-1").name());
        System.out.println("lastA=" + last.get("A-1").name());
        System.out.println("totalA=" + totals.get("A-1"));
        System.out.println("orderedKeys="
                + new ArrayList<>(ordered.keySet()));

        // Java 10 Map disallows modifying mappings.
        try {
            first.put("X", new Item("X", "x", 1));
        } catch (UnsupportedOperationException ex) {
            System.out.println("unmodifiable=true");
        }
    }
}
```

Compile and run with JDK 17+:

```bash
javac --release 17 LookupPolicyDemo.java
java LookupPolicyDemo
```

**Exact stdout**:

```text
duplicateRejected=true
keys=3
firstA=alpha
lastA=alpha-new
totalA=7
orderedKeys=[A-1, B-2, C-3]
unmodifiable=true
```

### 6.1. Reading each result

- Key `A-1` appears twice after `canonical`. The two-argument overload has no merge policy and throws `IllegalStateException`.
- `first.get("A-1")` returns `alpha` due to the keep-old policy while reading sequentially in `List` order.
- `last.get("A-1")` returns `alpha-new` due to the keep-new policy on duplicate keys in sequential order.
- `totals.get("A-1")` is `2 + 5 = 7`. Two records with the same SKU are summed rather than picking one object.
- `first.size() == 3`, matching the three normalized keys `A-1`, `B-2`, `C-3`. The code avoids printing the map directly so it does not rely on unmodifiable map iterator order.
- `ordered` is built with the four-argument `toMap(..., LinkedHashMap::new)`. The `List` source is processed sequentially and `LinkedHashMap` iterates in first-insertion order, so the key order is `[A-1, B-2, C-3]`.
- `first.put(...)` is blocked because `toUnmodifiableMap` provides an unmodifiable map.

**Note:** `ordered` is a mutable `LinkedHashMap`; if passed to callers who should not modify it, define an appropriate contract. `Map.copyOf(ordered)` creates an unmodifiable map, yet **does not guarantee preserving iteration order**. If display order is required, use a sorted list or a read-only wrapper over a `LinkedHashMap` whose backing map is not leaked.

### 6.2. Why isn't "later" necessarily "newest"?

`(oldValue, newValue) -> newValue` only means **the value processed later during merging wins**. It does not compare `timestamp`, `version`, or record reliability.

If the source stream is a `HashSet` without encounter order, or an upstream stage called `unordered()`, do not treat "last" as the newest record. Even if the source is ordered, verify that this order has business meaning.

If you need **latest by time**, define a comparator on `updatedAt`, add an appropriate tie-breaker, and use comparator selection (such as `BinaryOperator.maxBy(comparator)`) rather than implicitly relying on last position.

## 7. When Clearer Conflict Resolution Is Needed: Selecting by Comparator

A domain-driven policy reduces dependence on encounter order:

```java
var byPriority = items.stream().collect(
    Collectors.toUnmodifiableMap(
        LookupPolicyDemo::canonical,
        Function.identity(),
        java.util.function.BinaryOperator.maxBy(
            java.util.Comparator
                .comparingInt(LookupPolicyDemo.Item::quantity)
                .thenComparing(LookupPolicyDemo.Item::name)
        )
    )
);
```

This is a **code fragment placed inside `LookupPolicyDemo.main`**, using the `Item` record and `items` declared in Section 6. The comparator prefers higher `quantity`, then uses `name` to break ties. On the example above, SKU `A-1` picks `alpha-new` because quantity 5 exceeds 2.

If two records still compare equal across all criteria while differing in important fields, add a tie-breaker or raise an error. A good comparator should **cover every criterion that decides the winner**; do not rely on merge order when the intent is priority-based selection.

For parallel streams, an **associative**, side-effect-free merge such as numeric addition or maximum under a well-defined total order is easier to reason about than "keep last" based on an unspecified traversal schedule. Also check associativity, numeric overflow, and comparator stability.

### 7.1. When duplicates are errors: fail early with helpful diagnostics

When keys are guaranteed unique, the most readable form is typically:

```java
var byCode = items.stream().collect(
    Collectors.toUnmodifiableMap(
        LookupPolicyDemo::canonical,
        Function.identity()
    )
);
```

It throws `IllegalStateException` if duplicate keys appear. The compiler accepts the call; the exception occurs **when the terminal operation executes**. Do not catch it and arbitrarily keep one record if duplicates represent bad input.

Sometimes a custom exception clearly stating "duplicate product code" is needed. You can write a throwing merge function:

```java
(oldValue, newValue) -> {
    throw new IllegalArgumentException(
        "Duplicate items: " + oldValue + " / " + newValue);
}
```

This is a **lambda fragment used as `mergeFunction`**, not a standalone program. It has access to **the two values**, **not** a key parameter. To print the exact key, extract it from the value if present or run a separate pre-validation step; do not rely on the exact text of the JDK's default exception message.

## 8. Nulls: Must Be Decided Before `collect`

`Collectors.toUnmodifiableMap` (Java 10) **rejects null keys and null values**. In real-world data:
- Keys can be null due to missing identifiers.
- Values can be null if a mapper returns null when source data is absent.
- If a normalizer like `raw.strip()` is called on null, `NullPointerException` happens **right inside `keyMapper`**, before the collector finishes.

Do not use `Map.of("key", null)` to test this case because `Map.of` rejects null before collection. Use a source record/object with a null field if testing the collector.

**Null-handling conventions:**
1. Validate and log missing data before collecting if missing fields are business errors.
2. If business rules allow dropping invalid records, filter with an explicit condition and appropriate counters/warnings; never drop silently.
3. If you need to represent "no data," consider a meaningful value type (e.g., a sealed result or domain state) rather than creating a Map with contract-less nulls.
4. Do not rely on `Collectors.toMap` under the current implementation accepting or rejecting nulls on certain paths. The `toUnmodifiableMap` contract is the explicit **non-null** guarantee.

## 9. Multiple Valid Values for the Same Key: Use `groupingBy`

If an SKU appears multiple times and the application needs to **keep all occurrences** for lookup, do not write `(old, next) -> old` or `-> next` and lose data.

Build `Map<String, List<Item>>`:

```java
var grouped = items.stream().collect(
    Collectors.groupingBy(
        LookupPolicyDemo::canonical,
        Collectors.toUnmodifiableList()
    )
);
var readOnlyGrouped = Map.copyOf(grouped);
```

This code fragment belongs in `LookupPolicyDemo.main`, with `Map` and `Collectors` imported. `groupingBy` collects items sharing a key into a list. `Collectors.toUnmodifiableList()` (Java 10) makes inner lists unmodifiable; `Map.copyOf(...)` (Java 10) makes the outer map unmodifiable and unaffected by later structural edits to `grouped`. Records themselves are not deep-copied.

**Trap:** calling `Collectors.groupingBy(..., Collectors.toUnmodifiableList())` alone **is not enough to make the outer map unmodifiable**. Likewise, wrapping only the outer map while inner lists remain mutable lets callers mutate each list's contents. Ensure the desired read-only level at **both layers**.

**Ordering:** if the stream has an encounter order, inner lists can preserve record order per the downstream List collector; however, **do not rely on the iteration order of the Map's keys** with the default collector. If stable key order is needed, consider a map factory or a separate ordered output representation.

### 9.1. Grouping vs. merging

- `groupingBy(Item::sku)`: retains all items, enabling history inspection or multiple valid records per key.
- `toUnmodifiableMap(Item::sku, Item::quantity, Integer::sum)`: compresses to **total quantity** per key, discarding individual records.
- `toUnmodifiableMap(Item::sku, Function.identity(), (a,b)->a)`: keeps one record and **drops the rest**.

Before choosing, ask whether the requirement is **unique lookup**, **numeric aggregation**, or **multi-record lookup**. Choosing the wrong data structure causes business bugs even when Java compiles cleanly.

## 10. Complete Java 17+ Program: Nulls and Grouping

File: **`LookupEdgeCasesDemo.java`**

```java
import java.util.List;
import java.util.Map;
import java.util.function.Supplier;
import java.util.stream.Collectors;
import java.util.stream.Stream;

public class LookupEdgeCasesDemo {

    record Row(String key, Integer quantity) {}

    static String run(Supplier<?> task) {
        try {
            task.get();
            return "accepted";
        } catch (NullPointerException ex) {
            return "rejected";
        }
    }

    public static void main(String[] args) {
        System.out.println("nullKey=" + run(() ->
                Stream.of(new Row(null, 1))
                    .collect(Collectors.toUnmodifiableMap(
                        Row::key, Row::quantity))));

        System.out.println("nullValue=" + run(() ->
                Stream.of(new Row("a", null))
                    .collect(Collectors.toUnmodifiableMap(
                        Row::key, Row::quantity))));

        var events = List.of(
            new Row("a", 1),
            new Row("a", 2),
            new Row("b", 3)
        );

        var grouped = events.stream().collect(
            Collectors.groupingBy(
                Row::key,
                Collectors.mapping(
                    Row::quantity,
                    Collectors.toUnmodifiableList()
                )
            )
        );

        var frozen = Map.copyOf(grouped);
        System.out.println("groupA=" + frozen.get("a"));
        System.out.println("groupB=" + frozen.get("b"));
        System.out.println("groupSize=" + frozen.size());

        // Map.merge specifies that if the merge function returns null,
        // the corresponding mapping is removed: avoid unless intentional.
        var removed = Stream.of(
            new Row("a", 1),
            new Row("a", 2)
        ).collect(Collectors.toUnmodifiableMap(
            Row::key, Row::quantity, (left, right) -> null));

        System.out.println("nullMergeRemoved=" + removed.isEmpty());
    }
}
```

```bash
javac --release 17 LookupEdgeCasesDemo.java
java LookupEdgeCasesDemo
```

**Exact stdout**:

```text
nullKey=rejected
nullValue=rejected
groupA=[1, 2]
groupB=[3]
groupSize=2
nullMergeRemoved=true
```

Explanation:

1. `Row.key` or `Row.quantity` is null; the Java 10 collector rejects both per contract.
2. `groupingBy` retains **both quantities for key `a`**, placed into list `[1, 2]`; `b` has `[3]`. The outer Map is frozen with `Map.copyOf`.
3. `mergeFunction` returning null is an easily overlooked trap. Because the collector invokes merging with `Map.merge` semantics, a null merge return **removes the mapping** for that key; the result can become an empty map. This **differs from** key/`valueMapper` returning null (which is rejected).
4. Do not use `(left,right) -> null` as a way to "discard" records without an explicit business rule. It is usually better to filter inputs beforehand or define a meaningful result type.

In production code, avoid `run(Supplier<?>)` and catch errors at data boundaries with clear messages; the helper only highlights the rules in this example.

## 11. Key Order, "First/Last", and Determinism

### 11.1. A Map is a lookup structure, not inherently an ordered list

`toUnmodifiableMap` makes no guarantee about mapping iteration order. Therefore:

```java
System.out.println(myMap);
```

should not be used as a stable serialized output format when byte-for-byte comparisons, digital signatures, or fixed display order are required.

If ordering is needed, you can:
- Use `Collectors.toMap(..., LinkedHashMap::new)` in a sequential stream with encounter order to preserve key insertion order; do not expose the backing mutable map if read-only access is desired.
- Sort keys on output: `map.keySet().stream().sorted()...`.
- Use `TreeMap` if comparator-based key order matches business logic; note that the comparator affects key uniqueness.
- On Java 21+, `SequencedMap` and corresponding ordered APIs exist on supporting collections, though those are **Java 21** additions, not Java 10 features.

### 11.2. Avoid defining "last wins" on sources lacking encounter order

`(existing, incoming) -> incoming` is easy to read in a **sequential stream of an ordered List**. On an unordered stream, or when a pipeline processes asynchronously, "last" may have no stable business meaning.

If you need the "latest record," rely on `Instant updatedAt` or a business version with a deterministic comparator tie-breaker. If you need the "highest-priority record," compare priority. **Do not use arbitrary processing position to make business decisions.**

### 11.3. Parallel streams and merge functions

`Collectors.toMap` and `toUnmodifiableMap` are not concurrent collectors. When running in parallel, the framework can combine intermediate maps; thus a merge function needs good properties:
- No side effects on inputs or shared state.
- Deterministic behavior.
- **Associativity** matching how partial results are combined: `sum`, or `min/max` with a solid tie-breaker, is usually easier to reason about than order-dependent concatenation.
- If addition can overflow, use numeric types or operations that detect or handle overflow per business rules, such as `Math.addExact` when appropriate.

**Do not automatically switch to `toConcurrentMap` just for speed** if records rely on an order-dependent "first/last" policy. `toConcurrentMap` is a concurrent/unordered collector with different guarantees; conflict semantics and determinism must be re-evaluated.

## 12. Collisions Caused by Mutable Key Objects

A map key can be a custom object. For hash-based maps, if a key object mutates fields participating in `equals()` or `hashCode()` after `collect`, lookups can fail or return unexpected results.

**Convention:** use immutable keys, such as canonicalized `String`, `UUID`, enums, or a suitable immutable value object. If using a `record` as a key, remember that a record **does not automatically make referenced component objects deeply immutable**; avoid holding mutable state involved in equality.

Likewise, an unmodifiable map **does not** freeze value objects. A `Map<String, MutableCustomer>` still allows the inner customer to be mutated through its reference. If an immutable data snapshot is required, snapshot values separately per domain design.

## 13. How to Test Lookup Tables Against the Contract

### 13.1. Testing the no-duplicates policy

Use inputs sharing a canonical key and verify `IllegalStateException` when calling `collect` without a `mergeFunction`. Do not assert **the exact exception message text**, since message wording can vary across JDKs.

### 13.2. Testing keep-first/keep-last with a deterministic ordered source

Given the list:

```text
A-1: alpha(2)
B-2: beta(3)
A-1: alpha-new(5)
```

- Assert `first.get("A-1").name().equals("alpha")`.
- Assert `last.get("A-1").name().equals("alpha-new")`.
- Assert `first.size() == 2`.
- State explicitly that the test uses a **sequential List source**, rather than switching to a `HashSet` while keeping the same expectations.

### 13.3. Testing summation and priority selection

- Assert `totals.get("A-1") == 7` for quantities 2 and 5.
- When using a comparator, verify the winning record by **comparator value**, not by comparing map iterator order.
- Add cases with equal scores/timestamps to test tie-breaking so results do not depend on combination order.

### 13.4. Testing unmodifiability and nulls

Example code fragment inside a method, assuming `result` is an unmodifiable map and `value` has the matching type:

```java
boolean blocked = false;
try {
    result.put("new-key", value);
} catch (UnsupportedOperationException expected) {
    blocked = true;
}
if (!blocked) {
    throw new AssertionError("Map unexpectedly mutable");
}
```

This is illustrative code, not a standalone runnable file without surrounding declarations. For nulls, test `NullPointerException` on the Java 10 collector rather than relying on how another implementation handles nulls.

### 13.5. Do not compare `Map.toString` directly in assertions

Instead of:

```java
// Do not use as a test asserting order:
assert text.equals("{A-1=..., B-2=...}");
```

check:
- `map.size()`;
- `map.containsKey(key)`;
- `map.get(key)`;
- `map.equals(expectedMap)` if only key–value pairs matter.

Map iteration order is not guaranteed unless the API promises it.

## 14. Design and Code Review Checklist

- [ ] Are keys defined cleanly per domain, with consistent canonicalization?
- [ ] Can duplicate keys appear after normalization or joining multiple sources?
- [ ] If duplicates are errors, is the two-mapper overload used and the error explicitly tested?
- [ ] If duplicates are valid, does `mergeFunction` express an explicit **policy** (first/last/sum/max), rather than being added just to "silence the exception"?
- [ ] For first/last policies, is the source sequential with genuinely defined ordering?
- [ ] If selecting the latest record, are timestamp/version and tie-breakers accounted for?
- [ ] If all records are needed, is `groupingBy` with `List<V>` used instead of accidentally dropping records?
- [ ] If an unmodifiable map is needed, is `toUnmodifiableMap` used or the result frozen after collecting?
- [ ] If using `groupingBy`, has mutability of both the **outer map** and **inner lists** been addressed?
- [ ] Are null keys or values possible, and is missing data handled per business rules?
- [ ] If display order is required, is there an explicit contract instead of relying on `HashMap`/`toUnmodifiableMap`?
- [ ] Are keys immutable with respect to `equals/hashCode`, and are mutable values safe from unintended sharing?
- [ ] If run in parallel, is `mergeFunction` side-effect-free, associative, and deterministic?
- [ ] Do tests cover collisions, empty input, duplicates, nulls, tie-breaks, and unmodifiability?

**Well-grounded review comment:** "Uppercasing the SKU here will turn A-1 and a-1 into the same key. Two-argument `toMap` will throw if this happens; suggest deciding whether that is an invalid duplicate or needs quantity summing, and expressing the policy via the explicit overload/output type."

**Poor review comment:** "Add `(a,b)->b` to every `toMap` to stop duplicate errors." That can silently drop data and mask business bugs.

## 15. Common Pitfalls

| Mistake | Fix |
|---|---|
| Assuming every item has a distinct code before normalization | Normalize keys first, test duplicates after normalization |
| Using `toMap(key,value)` on data that can collide without defining a policy | Decide whether duplicates are errors or valid; pick merge or grouping |
| Using `(a,b)->b` to "get the newest record" | Compare real timestamp/version with a tie-breaker |
| Expecting `mergeFunction` to receive the key | Merge function only receives two **values**; get the key from the value or pre-process |
| Summing numbers in merge while ignoring overflow | Pick an appropriate numeric type and overflow check |
| Using `toMap` and assuming it always returns a mutable `HashMap` | If a specific map is needed, use the factory overload; if read-only, use `toUnmodifiableMap` |
| Using `toUnmodifiableMap` with nulls | Handle null keys/values before collecting per contract |
| Thinking an unmodifiable map makes every value immutable | Mutable values can still be mutated |
| Thinking `groupingBy(..., toUnmodifiableList())` makes the whole map unmodifiable | Freeze the outer map separately when needed |
| Using `Map.copyOf(LinkedHashMap)` and expecting iteration order preserved | Unmodifiable result maps make no order guarantee |
| Returning null from a merge function without realizing it removes the mapping | Review `Map.merge` semantics; avoid null if the key must remain |
| Asserting `Map.toString()` strings as a contract | Test membership/values instead of unguaranteed order |
| Using mutable keys whose `hashCode` changes with state | Use immutable keys and control hashing/equality |
| Using a concurrent collector while keeping a policy dependent on "last record" | Re-examine encounter order, side effects, and associativity |

## 16. Self-Check with Answers

**Question 1.** With `List.of("a","a")` and `Collectors.toUnmodifiableMap(Function.identity(), String::length)`, is the result a one-element map or an error?

**Answer:** `IllegalStateException` because there is a duplicate key and the two-argument overload has no `mergeFunction`.

**Question 2.** What does `(oldValue, newValue) -> oldValue` mean?

**Answer:** Keeps the existing value when encountering the same key. To express "first record," an ordered source and appropriate processing are required.

**Question 3.** Does `(oldValue, newValue) -> newValue` guarantee selecting the record with the highest timestamp?

**Answer:** No. It selects by merge order, not by timestamp; to get the newest, you need a comparator/logic on timestamp.

**Question 4.** If two records with quantities 2 and 5 share the same key, what does `Integer::sum` produce?

**Answer:** 7, provided the value mapper produces those `Integer`s and addition does not overflow.

**Question 5.** Does `toUnmodifiableMap` allow null keys or null values?

**Answer:** No. A mapper returning null causes the collector to throw `NullPointerException`.

**Question 6.** To look up all related events for a key, choose `Map<String, Event>` or `Map<String, List<Event>>`?

**Answer:** `Map<String, List<Event>>`, typically with `groupingBy`, instead of discarding events via a winner-picking merge.

**Question 7.** Does `groupingBy(..., toUnmodifiableList())` already make the outer map read-only?

**Answer:** Not yet. It only makes inner lists unmodifiable; `Map.copyOf` can be used to freeze the outer map when inputs are valid.

**Question 8.** Why can't `Map.copyOf(LinkedHashMap)` be used to guarantee key order?

**Answer:** Unmodifiable maps returned by `Map.copyOf` do not promise to preserve source iteration order.

**Question 9.** If `mergeFunction` returns null in a collector following `Map.merge` rules, what can happen?

**Answer:** The corresponding duplicate-key mapping can be removed. Do not use null to "prefer a record" unless business logic intends to delete the mapping.

**Question 10.** Why must keys be immutable with respect to `equals/hashCode`?

**Answer:** If fields used to compute hash/equality change while the key is inside a hash-map, key lookups can return wrong results or fail to find the entry.

**Question 11.** When running a parallel stream, can you assume a merge function with side effects on a shared list is safe?

**Answer:** No. A side-effect-free, deterministic combine policy compatible with parallel execution is required.

**Question 12.** If code needs a mutable map preserving key insertion order, which overload should be used?

**Answer:** `Collectors.toMap(keyMapper, valueMapper, mergeFunction, LinkedHashMap::new)`, with an appropriate encounter-order stream and explicit conflict handling.

## 17. Official Sources

- [Oracle Java SE 21 — `Collectors.toMap` and `toUnmodifiableMap`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/stream/Collectors.html): two/three/four-argument overloads, `IllegalStateException` on duplicate keys, `mergeFunction`, nulls, and `Since: 10` for `toUnmodifiableMap`.
- [Oracle Java SE 21 — `Collectors.groupingBy`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/stream/Collectors.html#groupingBy(java.util.function.Function,java.util.stream.Collector)): multiple values per key, downstream collectors.
- [Oracle Java SE 21 — `Map.merge`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Map.html#merge(K,V,java.util.function.BiFunction)): value combination rule and removing the mapping when the merge result is null.
- [Oracle Java SE 21 — `Map.copyOf`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Map.html#copyOf(java.util.Map)): creating an unmodifiable map from an existing map.
- [Oracle Java SE 21 — `LinkedHashMap`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/LinkedHashMap.html): key iteration order by configured insertion-order or access-order.
- [Oracle Java SE 21 — `Stream`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/stream/Stream.html): encounter order and pipeline/`collect` rules.
- [OpenJDK JEP 395 — Records](https://openjdk.org/jeps/395): records are stable syntax since Java 16 used in the Java 17+ examples, not a Java 10 feature.

**Remember:** A lookup table built from a Stream is only sound when **keys are canonically defined**, **the duplicate policy is explicit**, and **the result type matches requirements**. `toUnmodifiableMap` (Java 10) fits read-only maps, throws on duplicates without a merge function, and rejects nulls. Pick fail-fast, first, last, aggregate, comparator, or grouping based on business logic; never let an arbitrary merge silently hide lost data.
