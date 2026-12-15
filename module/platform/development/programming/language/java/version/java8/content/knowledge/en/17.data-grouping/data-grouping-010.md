# Testing keys, nulls, and duplicate data when grouping Java Streams

`Collectors.groupingBy(...)` remains a supported data-grouping tool in current Java. In real-world applications, three defect categories easily slip past naive tests: **wrong grouping keys**, **unhandled nulls**, and **duplicate data**. This lesson focuses on **designing test cases and verifying outcomes** of a grouping pipeline, rather than merely writing a `groupingBy` call that works on clean data.

After this lesson, you can:

1. Distinguish source elements, keys produced by the classifier, and each group's element list.
2. Test how keys are normalized, cases where two records belong together, and cases where two seemingly similar keys are actually distinct.
3. Explicitly define policies for **null elements** and **null keys**, then test both error paths and valid handling paths.
4. Distinguish **duplicate group keys**, **duplicate business IDs**, and **duplicate entire records**; choose to keep, merge, deduplicate, or reject duplicates per requirements.
5. Write checks that do not rely on `HashMap` ordering or implementation details unguaranteed by the API.

## 1. Understanding the grouping contract accurately

Basic example:

~~~java
Map<String, List<Order>> byCategory = orders.stream()
        .collect(Collectors.groupingBy(order -> order.category));
~~~

This is an **illustrative code snippet**, assuming `Order`, `orders`, and imports are declared. The function `order -> order.category` is called the **classifier**. It maps an `Order` to a `String` key; elements with equal keys are placed in the same list. `groupingBy(classifier)` is semantically equivalent to `groupingBy(classifier, toList())`.

Three things to separate when testing:

- **Element value:** an `Order` object. This object may contain null fields, or the object itself may be null in the source.
- **Grouping key:** the output of the classifier, e.g., `"north"`. This is the `Map` key, and in current `groupingBy`, a classifier returning `null` causes `NullPointerException`.
- **Downstream result:** with `toList()`, the list of records in the group; with `counting()`, the element count in the group; with `summingInt(...)`, the sum of a field.

Default `groupingBy` creates a `Map` but **does not guarantee a concrete Map type, key iteration order, mutability, or thread safety**. Therefore a proper test should assert **key sets, counts, contents, and aggregations**, rather than hardcoding a `Map.toString()` string from an arbitrary `HashMap`.

When deterministic key order is needed for display or examples, use the overload taking `mapFactory`:

~~~java
Map<String, List<Order>> groups = orders.stream()
        .collect(Collectors.groupingBy(
                order -> order.category,
                TreeMap::new,
                Collectors.toList()
        ));
~~~

This is also an illustrative snippet depending on `Order` and `orders`. `TreeMap::new` sorts keys in the natural order of `String`. Choosing an ordered `Map` **does not fix bad keys or duplicate data**.

## 2. Minimum test matrix

| Case | Input data | What to verify |
|---|---|---|
| Empty source | Zero elements | `groupingBy` result is an empty `Map` |
| Single group | Two orders in same region | `Map` has one key; group contains both orders |
| Multiple groups | `north` and `south` | Each element lands in the right group |
| Letter case differences | `North`, `NORTH`, `north` | Merged or kept separate per normalization policy |
| Whitespace | `" North "` and `"north"` | Trim/normalize rule applied consistently |
| Null in key | `category == null` | Handled before classifier returns null, or exception explicitly verified |
| Null element | List containing a null `Order` | Filtered, rejected, or handled intentionally before accessing fields |
| Duplicate group keys | Multiple orders in same category | `groupingBy(..., toList())` keeps multiple elements in the same group |
| Duplicate business ID | Two orders with the same `id` | Verify policy: keep as-is, merge, or flag duplicate |
| Entire record duplicate | Identical data appears twice | Test detects duplicates accurately per business fields |
| Blank key after normalization | `"   "` | Assigned to missing group or explicitly rejected |
| Null in statistics | Record missing quantity/price | Does not silently mis-sum or throw unexplained errors |

The matrix above is a starting point, **not a single universal policy for all systems**. For instance, event streams may legitimately repeat an ID to represent multiple occurrences, whereas a standard orders table may require unique IDs. Define business rules first before asserting expected outputs.

## 3. Testing grouping keys: comparison, normalization, and collisions

### 3.1. Two strings with different characters are two distinct keys

If the classifier returns `category` directly without normalization, `"North"`, `"north"`, and `" North "` are three distinct `String` keys under `String.equals`. `Map` does not automatically know they mean the same region.

When business rules treat them as the same group, design **a single key-generation function**:

~~~java
static String categoryKey(Order order) {
    if (order.category == null) {
        return "<unknown>";
    }
    String key = order.category.trim().toLowerCase(Locale.ROOT);
    return key.isEmpty() ? "<unknown>" : key;
}
~~~

This is an illustrative method requiring an `Order` class with a `category` field and importing `java.util.Locale`. It implements this policy: null or whitespace-only strings go to `"<unknown>"`; lowercase/uppercase variants merge after `trim` and `toLowerCase(Locale.ROOT)`.

**What to test:**

- `" North "` and `"NORTH"` both produce key `"north"`.
- `"South"` produces key `"south"`, **and does not merge into `"north"`**.
- Null and whitespace-only strings normalize to `"<unknown>"`, without producing a null key.
- If real data could literally equal `"<unknown>"`, it will collide with the missing group. In production systems, use a **dedicated enum/key type**, or a reserved marker disallowed from user input.

`trim()` only handles whitespace per that method's definition; it is not a full Unicode normalizer. `String.strip()` (since Java 11) handles Unicode whitespace better in many cases and remains a current API. Choose rules fitting your data types and test diacritics/Unicode characters if supported. For identifiers where letter case is significant, **do not lowercase automatically**; the rule above is only an example for case-insensitive region names.

### 3.2. Group keys are not identical to order IDs

Orders `A-01` and `A-02` can share region `north` and must belong to **the same group**, despite differing IDs. Conversely, two rows with the same ID `A-02` might be a double-entered record; `groupingBy(categoryKey)` still puts **both rows into the list**, because the default collector does not deduplicate.

Write separate assertions for:

- Number of **group keys**: `grouped.keySet().size()`.
- Number of **records in a group**: `grouped.get("north").size()`.
- Number of **distinct IDs**: `stream.map(order -> order.id).distinct().count()`.
- Occurrence count of a specific ID: filter `order.id.equals(id)` and count.

Checking only `Map.size()` misses dropped or duplicated records within a group.

## 4. Testing nulls: source elements vs. classifier keys

### 4.1. Null in the field used as key

The snippet below intentionally produces a null key:

~~~java
Stream.of(new Order("X-01", null, 1))
        .collect(Collectors.groupingBy(order -> order.category));
~~~

This is a **counterexample running in a program with `Order` and proper imports**. On current JDKs, `Collectors.groupingBy` rejects a null classifier result and throws `NullPointerException`. That remains true even though `HashMap` can hold null keys: **a Map implementation's capability does not override the Collector's contract**.

Three valid policies exist depending on the application, and each must be tested:

1. **Reject records missing a key:** validate and throw a clear data error before grouping.
2. **Drop records missing a key:** `filter(order -> order.category != null)`, only if business rules permit dropping rows.
3. **Assign a dedicated missing group:** classifier returns a non-null key such as `"<unknown>"` or an enum `UNKNOWN`.

Do not default to the second policy, because dropping data can distort counts, revenue, and statistics.

### 4.2. Null as the Stream element itself

~~~java
Stream.<Order>of((Order) null)
        .collect(Collectors.groupingBy(order -> order.category));
~~~

This throws `NullPointerException` **as soon as the lambda accesses `order.category`**. It differs from an existing object whose `category == null`. To intentionally skip null elements:

~~~java
stream.filter(Objects::nonNull)
        .collect(Collectors.groupingBy(GroupingTests::categoryKey));
~~~

This is an illustrative template requiring `stream`, `GroupingTests`, and appropriate imports. If null elements are a critical error, replace filtering with data validation and error reporting rather than silently losing records.

**Two separate tests** for null field and null element tell you whether an exception came from the collector contract or from the classifier itself. Do not assert exact exception message strings, as messages can vary across JDKs; assert exception type and triggering condition.

### 4.3. Nulls in downstream values

Even when keys are non-null, other fields in elements can be null. For example, `Collectors.summingInt(order -> order.quantity)` can fail if `quantity` is a nullable `Integer` that gets unboxed. Validate inputs, choose how missing values are handled (error, skip, or justified default), and write tests confirming sums are accurate. Do not assume `groupingBy` automatically handles all nulls inside objects.

## 5. Testing duplicate data

### 5.1. Duplicate group keys are normal behavior

~~~java
Map<String, Long> counts = orders.stream()
        .collect(Collectors.groupingBy(
                Order::category,
                Collectors.counting()
        ));
~~~

This snippet reuses `Order` and `orders` from the hypothetical example, where `Order::category` must exist as a method returning a non-null key. `counting()` counts **input elements in the group**, not unique IDs. Two records sharing a key increment the count by two.

If the source has two orders in the same region, creating two elements in the list is right. **Duplicate group keys are not a bug** unless business rules require each group to have only one value.

### 5.2. Duplicate IDs when collecting into a single-valued Map

`Collectors.toMap(keyMapper, valueMapper)` differs from `groupingBy`: each key must map to **a single value**. If two elements have `String` keys equal by `equals`, the two-argument overload of `toMap` throws `IllegalStateException`.

~~~java
orders.stream()
        .collect(Collectors.toMap(order -> order.id, Function.identity()));
~~~

The snippet above tests that **an exception is thrown on duplicate IDs**, not a safe way to build a `Map` when data may contain duplicates. You can use the three-parameter overload if the domain allows a clear merge policy:

~~~java
Map<String, Integer> unitsById = orders.stream()
        .collect(Collectors.toMap(
                order -> order.id,
                order -> order.units,
                Integer::sum
        ));
~~~

With two rows having ID `A-02` and `units=3` each, the result for that key is `6`. **Only merge by addition if both rows represent valid separate transactions.** If it is the same record submitted twice due to a retry, summing to `6` corrupts business totals; deduplicate by event ID/idempotency key, or detect and reject duplicate rows per policy.

### 5.3. `distinct()` does not know business IDs

`Stream.distinct()` uses `Object.equals(...)` to determine element equality, without knowing about an `id` field. If `Order` does not override `equals/hashCode`, two objects with the same ID may still be treated as distinct:

~~~java
long differentIds = orders.stream()
        .map(order -> order.id)
        .distinct()
        .count();
~~~

This snippet counts distinct IDs because it calls `distinct()` on `String`, which compares by content. However, **after deduplicating IDs, which object to keep** is a separate decision: if you need the "latest record per ID," define the timestamp, winner/loser policy, and testable collision handling.

`Collectors.toSet()` also uses elements' `equals/hashCode` to detect duplicates. Converting `List<Order>` to `Set<Order>` does not automatically deduplicate objects sharing an ID if the class's equality does not reflect ID; moreover, a `Set` discards occurrence counts.

## 6. Complete, runnable test program

Create the file **`GroupingEdgeCasesTest.java`**. The program requires no external test library beyond the JDK: it uses custom `check(...)` throwing `AssertionError` on failure and `expectThrows(...)` to verify exceptions. Runs on JDK 17+ (APIs used exist since Java 8).

~~~java
import java.util.Arrays;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.TreeMap;
import java.util.TreeSet;
import java.util.function.Function;
import java.util.stream.Collectors;
import java.util.stream.Stream;

public class GroupingEdgeCasesTest {
    static final class Entry {
        final String id;
        final String category;
        final int units;

        Entry(String id, String category, int units) {
            this.id = id;
            this.category = category;
            this.units = units;
        }
    }

    static String categoryKey(Entry entry) {
        if (entry.category == null) {
            return "<unknown>";
        }
        String key = entry.category.trim()
                .toLowerCase(Locale.ROOT);
        return key.isEmpty() ? "<unknown>" : key;
    }

    static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    static void expectThrows(
            Class<? extends RuntimeException> expected,
            Runnable action) {
        try {
            action.run();
        } catch (RuntimeException actual) {
            if (expected.isInstance(actual)) {
                return;
            }
            throw new AssertionError(
                    "Wrong exception: " + actual, actual);
        }
        throw new AssertionError(
                "Expected: " + expected.getSimpleName());
    }

    public static void main(String[] args) {
        List<Entry> rows = Arrays.asList(
                new Entry("A-01", " North ", 2),
                new Entry("A-02", "north", 3),
                new Entry("B-01", null, 1),
                new Entry("C-01", "   ", 5),
                new Entry("A-02", "NORTH", 3),
                new Entry("D-01", "South", 2),
                null
        );

        // 1. Existing object, but classifier returns null key.
        expectThrows(NullPointerException.class, () ->
                Stream.of(new Entry("bad", null, 1))
                        .collect(Collectors.groupingBy(
                                e -> e.category)));

        // 2. The source element itself is null.
        expectThrows(NullPointerException.class, () ->
                Stream.<Entry>of((Entry) null)
                        .collect(Collectors.groupingBy(
                                e -> e.category)));

        // 3. Policy: filter null elements, group missing fields.
        Map<String, List<Entry>> groups = rows.stream()
                .filter(Objects::nonNull)
                .collect(Collectors.groupingBy(
                        GroupingEdgeCasesTest::categoryKey,
                        TreeMap::new,
                        Collectors.toList()
                ));

        check(groups.keySet().equals(new TreeSet<>(
                Arrays.asList("<unknown>", "north", "south"))),
                "Unexpected group keys");

        check(groups.get("north").size() == 3,
                "North must contain three rows");
        check(groups.get("<unknown>").size() == 2,
                "Missing categories must be grouped");
        check(groups.get("south").size() == 1,
                "South must contain one row");

        // 4. Repeated ID remains preserved in the group's List.
        check(groups.get("north").stream()
                        .filter(e -> e.id.equals("A-02"))
                        .count() == 2,
                "Repeated ID must remain in group");

        // 5. Count distinct IDs by String.equals().
        long distinctIds = rows.stream()
                .filter(Objects::nonNull)
                .map(e -> e.id)
                .distinct()
                .count();

        check(distinctIds == 5, "Expected five unique IDs");

        // 6. Two-arg toMap must report duplicate ID keys.
        expectThrows(IllegalStateException.class, () ->
                rows.stream()
                        .filter(Objects::nonNull)
                        .collect(Collectors.toMap(
                                e -> e.id,
                                Function.identity()
                        )));

        // 7. Sum only when business policy permits.
        Map<String, Integer> unitsById = rows.stream()
                .filter(Objects::nonNull)
                .collect(Collectors.toMap(
                        e -> e.id,
                        e -> e.units,
                        Integer::sum
                ));
        check(unitsById.get("A-02") == 6,
                "Duplicate ID should sum to six");

        System.out.println("Groups: " + groups.keySet());
        System.out.println("North count: "
                + groups.get("north").size());
        System.out.println("Unknown count: "
                + groups.get("<unknown>").size());
        System.out.println("Distinct IDs: " + distinctIds);
        System.out.println("A-02 units: " + unitsById.get("A-02"));
        System.out.println("PASS: key, null and duplicate checks");
    }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 GroupingEdgeCasesTest.java
java GroupingEdgeCasesTest
~~~

Stdout:

~~~text
Groups: [<unknown>, north, south]
North count: 3
Unknown count: 2
Distinct IDs: 5
A-02 units: 6
PASS: key, null and duplicate checks
~~~

If any `check` fails or `expectThrows` does not catch the right exception type, the program throws `AssertionError` and **does not print the final PASS line**. `check` is written explicitly rather than using Java's `assert` keyword to avoid depending on the JVM `-ea` flag, since Java disables `assert` by default. In a real test suite, convert each case into an independent JUnit Jupiter `@Test` using `assertEquals` and `assertThrows` to pinpoint failing cases easily.

**What the program verified:**

- A null field causing a null classifier key and a null element are both caught as two independent errors.
- Input data has seven positions, one of which is null. After `filter(Objects::nonNull)`, **six records** remain.
- `" North "`, `"north"`, `"NORTH"` belong to group `north` with **three records**; `null` and whitespace-only string go to `<unknown>` with **two records**; `south` has one.
- Both occurrences of ID `A-02` are retained in the group's list; `distinct()` on IDs distinguishes **five values**.
- `toMap` without a merge function rejects duplicate IDs. The version with `Integer::sum` gives **6** for ID `A-02` per the illustrative policy.

`TreeMap` is used to fix key order when printing `groups.keySet()`. The primary pass/fail assertions check **key sets and counts**, not the unguaranteed iteration order of a default `Map`.

## 7. Designing tests with lasting value

### 7.1. Assert invariants instead of display strings

For `groupingBy(classifier, toList())` on a source whose nulls were handled per policy, useful invariants include:

- **Total elements across all groups** equals the number of elements actually entering the collector. If one null is intentionally filtered out, the output count must drop by **exactly one**, no more.
- Every element in a group must map via the classifier to **that group's exact key** (after normalization).
- No null key appears. If empty keys are invalid, an empty `""` key must never slip in.
- Records sharing a grouping key must merge, while records with different keys must stay separate.
- If ID deduplication is required, post-processing record count must equal the number of **distinct IDs by business rules**; if deduplication is forbidden, record count must be preserved.

You can check total record count with:

~~~java
long totalGroupedRows = groups.values().stream()
        .mapToLong(List::size)
        .sum();
~~~

This snippet assumes `groups` already exists as in the program above; the value must be `6`. This single check catches many dropped-record bugs from filters or improper conversion to a single-valued `Map`.

### 7.2. Do not use HashMap order as a test criterion

Do not write tests comparing a hardcoded `HashMap.toString()` string or calling `map.entrySet().iterator().next()` to guess the first group. `groupingBy` does not guarantee the returned `Map` is a `HashMap` or maintains any order. Use:

- `assertEquals(expectedKeySet, actual.keySet())`.
- `assertEquals(expectedCount, actual.get(key).size())`.
- Compare elements by ID or compare `Set`s when list order does not matter.
- Use `TreeMap`/`LinkedHashMap` only when the problem genuinely requires ordering; test **the contract of the Map you chose**.

### 7.3. Parallel data scenarios

`groupingBy` also works in parallel Streams, though it is not a concurrent Collector. The combiner may merge per-branch `Map`s, so performance depends on group count and data splitting. `groupingByConcurrent` is a concurrent and **unordered** Collector; do not use it when logic depends on each group's encounter order. What matters in tests is that **the key set and group data** remain accurate, not incidental callback or `Map` order.

Given the same ordered input, you can compare the resulting `Map`s of sequential and parallel streams after converting each group into an **ID count table**. This preserves duplicate record information rather than losing multiplicity via `Set`:

~~~java
Map<String, Long> idCounts(List<Entry> input) {
    return input.stream().collect(Collectors.groupingBy(
            e -> e.id,
            Collectors.counting()
    ));
}
~~~

This is a **method template** using the `Entry` class from Section 6. If called on inputs that may contain nulls, filter nulls first per policy. Comparing counts by ID remains valid even when two results have different list orders.

### 7.4. Do not fabricate group identities when data is empty

If the post-filter source is completely empty, `Collectors.groupingBy` returns an **empty Map**, without automatically creating `"<unknown>"`. The `"<unknown>"` group in the example appeared because **two real records** produced that key from the classifier. These are two different scenarios and deserve separate test cases. If all canonical groups must be displayed even with zero data, populate those groups explicitly after collection.

## 8. Common pitfalls and how to catch them

**Pitfall 1 — Checking only the number of keys.** The `Map` has both `north` and `south`, yet an order is missing; a `keySet` test still passes. Assert per-group sizes and total element count.

**Pitfall 2 — Assuming null keys are accepted because HashMap allows them.** `Collectors.groupingBy` rejects null classifier outputs. Write a test expecting `NullPointerException` on bad input or testing the normalization policy returning a substitute key.

**Pitfall 3 — Using one shared test case for null object and null field.** Both errors have different root causes. Test them separately to know whether to fix the source filter or the classifier logic.

**Pitfall 4 — Filtering nulls unintentionally.** `filter(Objects::nonNull)` keeps the program running but can omit business results. Test input row count, dropped row count, and malformed-data reporting.

**Pitfall 5 — Assuming duplicate IDs disappear automatically.** `groupingBy(..., toList())` keeps all records sharing a key; `distinct()` relies on elements' `equals/hashCode`. To deduplicate by ID, define an explicit rule.

**Pitfall 6 — Using two-argument `toMap` when IDs can collide.** It throws `IllegalStateException`; test collision cases and decide whether to reject, merge, or use `groupingBy` into a `List`.

**Pitfall 7 — Merging duplicate records by summing quantities without verifying semantics.** If they are two valid events, summing is right; if the same event was delivered twice, summing is wrong. Test replay data and idempotency per system requirements.

**Pitfall 8 — Over-merging due to aggressive normalization.** Lowercasing, stripping accents, trimming whitespace, or character folding can collapse **two distinct business keys into one**. Keep tests for keys that must never collide; normalize only per approved rules.

**Pitfall 9 — Relying on HashMap or `toSet()` ordering.** Ordering is unguaranteed. Compare sets, counts, or use collections with explicit ordering contracts.

## 9. Self-practice exercises

1. Add `new Entry("E-01", "NORTH", 1)`. Predict the element count of group `north`, total records, and distinct ID count after filtering nulls.
2. Add `new Entry("Z-01", "<unknown>", 1)`. Why might this row accidentally merge with records missing a category? Design a key type that avoids collisions.
3. Change the null-handling rule from "assign to missing group" to "reject record." Which test cases must change, and which case should throw a dedicated exception with a clear message?
4. Suppose the two rows with ID `A-02` represent a single re-sent event. Why is `Integer::sum` no longer valid? Define an idempotency key and which record is retained.
5. Add a check verifying that on the same valid data, the number of records retained per group in sequential and parallel streams is identical, even if `Map` iteration order differs.

**Suggested answers:** (1) `north=4`, total grouped records `7`, distinct IDs `6`. (2) String sentinels can collide with real categories; use an enum/custom key type or forbid that sentinel in user data. (3) Tests must verify records missing a category are rejected rather than appearing under `<unknown>`; null elements must still be tested separately. (4) Deduplicate by event ID and anti-replay rules before summing. (5) Use per-ID count maps or per-group sizes, not print order comparisons.

## Takeaway

When grouping data with Streams, reliable tests must verify **key values**, **null policies**, **counts and contents of each group**, and **the business meaning of duplicate records**. `Collectors.groupingBy` keeps elements with equal keys in the same group; it does not automatically deduplicate and rejects null keys returned by the classifier on current JDKs. `Collectors.toMap` has different collision rules than `groupingBy`. Write tests grounded in business invariants and API contracts for accurate results on the Java version in use.

### Official Java documentation (current API)

- [Oracle Java SE 26 — Collectors.groupingBy, counting, toList, toMap](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Collectors.html)
- [Oracle Java SE 26 — Stream.distinct and ordering](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Stream.html)
- [Oracle Java SE 26 — java.util.stream package summary](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/package-summary.html)
- [Oracle Java SE 26 — Objects.nonNull](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Objects.html)
