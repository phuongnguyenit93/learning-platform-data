# Comparator.thenComparing and Multi-Criteria Sorting in Java

## 1. The problem: when one criterion is not enough

In applications, sorting by a single field often falls short of requirements: employees need to be sorted by **department ascending**, within the same department by **rating descending**, then **salary descending**, **hire date ascending**, and **name**; if still tied, an ID is needed so the result is predictable.

`Comparator<T>` defines how to compare two objects of type `T` without requiring `T` to implement `Comparable<T>`. Since Java 8, `Comparator.comparing(...)` and `thenComparing(...)` let you compose conditions in **left-to-right priority order**. These APIs remain in use in modern Java.

Idea:

```text
Compare a and b:
  1. Prioritize criterion 1.
  2. Only when criterion 1 is equal, examine criterion 2.
  3. Only when the first two criteria are both equal, examine criterion 3.
  ...
  n. If all criteria are equal, Comparator returns 0.
```

With the criteria `team ASC`, `rating DESC`, `salary DESC`, `joined ASC`:

- Team A always precedes Team B, regardless of rating or salary.
- Within Team A, rating 9 precedes rating 8, even if the person with rating 8 has a higher salary.
- Two people in the same team with the same rating are then compared by salary.
- Only when team/rating/salary all match are hire date, name, and ID examined.

**This is lexicographic ordering.** `thenComparing` does not average criteria, sum scores, or let a later criterion override an earlier one.

This article uses **Java 17+** for complete example programs (`record`, `Stream.toList()`). `Comparator.thenComparing` itself and the `comparingInt/comparingLong/comparingDouble` overloads have existed since Java 8 and remain current APIs.

## 2. Comparator contract and return values

`Comparator<T>` is a functional interface with the core method:

```java
int compare(T first, T second);
```

The return value is interpreted by **sign**:

| Result | Meaning |
| --- | --- |
| Negative | `first` comes **before** `second` |
| `0` | The two objects are **equal under this comparator** |
| Positive | `first` comes **after** `second` |

Returning exactly `-1`, `0`, or `1` is not required; only the sign of the integer carries meaning. `compare(a,b)==0` does not necessarily imply `a.equals(b)` is true—this is a crucial distinction, especially for `TreeSet` and `TreeMap`.

### 2.1. Three properties to uphold

A valid comparator must define a consistent ordering:

1. **Sign antisymmetry:** the sign of `compare(a,b)` is the opposite of the sign of `compare(b,a)`.
2. **Transitivity:** if `a > b` and `b > c` under the comparator, then `a > c`; likewise for less-than.
3. **Consistency when a pair compares equal to 0:** if `compare(a,b)==0`, then comparing `a` and `b` against any `c` must yield the same sign.

`thenComparing` composes comparators into a valid ordering **if the component comparators follow the rules**. It cannot fix an initial comparator that has ordering cycles, depends on global variables, or is random.

### 2.2. Do not compare integers with subtraction

**Error-prone:**

```java
Comparator<Employee> byAge = (a, b) -> a.age() - b.age();
```

This is an illustrative *anti-pattern*; `Employee` must be defined beforehand. If the `int` values are far apart, subtraction can **overflow** and flip the result's sign, violating the comparator contract.

**Prefer:**

```java
Comparator<Employee> byAge = Comparator.comparingInt(Employee::age);
```

Or `Integer.compare(a.age(), b.age())`. For `long`, use `Long.compare(...)` or `comparingLong(...)`. Do not cast a `long` difference to `int`.

## 3. `comparing` creates the primary criterion

Commonly used factories:

| API | Extracted key data | Notes |
| --- | --- | --- |
| `Comparator.comparing(keyExtractor)` | Object type `U` implementing `Comparable` | E.g., `String`, `LocalDate` |
| `Comparator.comparing(keyExtractor, keyComparator)` | Object `U` with a custom Comparator | E.g., case-insensitive names, nullable keys |
| `Comparator.comparingInt(toIntFunction)` | Primitive `int` | Avoids boxing when comparing int fields |
| `Comparator.comparingLong(toLongFunction)` | Primitive `long` | Avoids boxing when comparing long fields |
| `Comparator.comparingDouble(toDoubleFunction)` | Primitive `double` | Uses `Double.compare` semantics |

Example inside a class with `record Employee(int id, String name, int age, long salary) {}`:

```java
Comparator<Employee> byName = Comparator.comparing(Employee::name);
Comparator<Employee> byAge = Comparator.comparingInt(Employee::age);
Comparator<Employee> bySalary = Comparator.comparingLong(Employee::salary);
```

These are **illustrative snippets**, requiring `Employee` to be defined and `import java.util.Comparator`. By default, these comparators sort ascending according to the key's natural order.

When the key is `String`, natural order is based on `String.compareTo`, not automatically Vietnamese linguistic sorting rules. If locale-sensitive sorting is required, choose a locale-aware comparator (such as an appropriate `Collator`) and explicitly specify the policy for case, diacritics, and locale data versions.

## 4. `thenComparing`: tie-breaker when prior criteria are equal

Important overloads on `Comparator<T>`:

```java
Comparator<T> thenComparing(Comparator<? super T> other);

<U extends Comparable<? super U>>
Comparator<T> thenComparing(Function<? super T, ? extends U> keyExtractor);

<U>
Comparator<T> thenComparing(
    Function<? super T, ? extends U> keyExtractor,
    Comparator<? super U> keyComparator);

Comparator<T> thenComparingInt(ToIntFunction<? super T> keyExtractor);
Comparator<T> thenComparingLong(ToLongFunction<? super T> keyExtractor);
Comparator<T> thenComparingDouble(ToDoubleFunction<? super T> keyExtractor);
```

These are **abbreviated signatures for reading the API**, not standalone top-level Java declarations.

These overloads support both existing comparators and key extractors:

```java
Comparator<Employee> order = Comparator.comparing(Employee::name)
        .thenComparingInt(Employee::age)
        .thenComparingLong(Employee::salary);
```

`age` is compared only if `name` is equal; `salary` is compared only if both `name` and `age` are equal. All criteria in this snippet are ascending.

### 4.1. Simple two-criteria example

Given the records:

| Name | Age | ID |
| --- | ---: | ---: |
| An | 30 | 1 |
| Binh | 24 | 2 |
| An | 22 | 3 |

With `comparing(name).thenComparingInt(age)`, the order is:

```text
An, 22, id 3
An, 30, id 1
Binh, 24, id 2
```

**Why isn't Binh, 24 first?** The primary criterion is name. Age is examined only when names tie; it does not take precedence over name.

### 4.2. Lazy evaluation principle across criteria

In a comparator chain, a later criterion only needs to be evaluated if preceding criteria compared equal to `0`. That is lexicographic priority logic. However, do not rely on a specific number of extractor invocations to perform side effects: sorting may compare the same pair multiple times, comparison order depends on the algorithm, and the data being sorted must not be mutated.

**Conceptually flawed:**

```java
Comparator<Employee> order = Comparator.comparingInt(e -> {
    auditLog("compare " + e.id()); // side effect inside key extraction
    return e.age();
});
```

This is an anti-pattern assuming `Employee` and `auditLog` exist. Extractors should be pure and consistent. To measure or log a business event, do so before or after sorting, not inside the comparison function.

## 5. Multiple ascending/descending criteria: placing `reversed()` correctly

This is the easiest place to make mistakes when learning `thenComparing`.

Suppose we need:

1. `team` ascending (A before B).
2. `rating` descending (9 before 8).
3. `salary` descending (7000 before 5000).
4. `joined` ascending (older date first).
5. `name` ascending.
6. `id` ascending to distinguish records if all prior fields match.

**Right:** reverse the **individual comparator of the criterion that should descend**, then add it to the chain:

```java
Comparator<Staff> ratingDesc =
        Comparator.comparingInt(Staff::rating).reversed();
Comparator<Staff> salaryDesc =
        Comparator.comparingLong(Staff::salary).reversed();

Comparator<Staff> order = Comparator.comparing(Staff::team)
        .thenComparing(ratingDesc)
        .thenComparing(salaryDesc)
        .thenComparing(Staff::joined)
        .thenComparing(Staff::name)
        .thenComparingInt(Staff::id);
```

This snippet relies on `record Staff(...)` declared in the complete program in Section 10. You can alternatively write `.thenComparing(Comparator.comparingInt(...).reversed())`, though declaring descending comparators separately makes priority order easier to read and avoids type-inference issues in some contexts.

### 5.1. Trap: reversing the entire chain

**Wrong for the requirement** if you only meant to reverse rating:

```java
Comparator<Staff> wrong = Comparator.comparing(Staff::team)
        .thenComparingInt(Staff::rating)
        .reversed();
```

The trailing `.reversed()` reverses **both team and rating**, putting Team B before Team A. It does not reverse only the final criterion.

You can visualize it as:

```text
A ascending, rating ascending:
    Comparator.comparing(team).thenComparingInt(rating)

A ascending, rating descending:
    Comparator.comparing(team)
        .thenComparing(Comparator.comparingInt(rating).reversed())

A descending, rating descending:
    Comparator.comparing(team).thenComparingInt(rating).reversed()
```

These lines are **illustrative notation**, not standalone Java code.

### 5.2. Descending order via `reverseOrder` or `reversed`

For object keys implementing `Comparable`, you can pass a key comparator:

```java
Comparator<Staff> byTeamDescending =
        Comparator.comparing(Staff::team, Comparator.reverseOrder());
```

For primitive fields, `Comparator.comparingInt(Staff::rating).reversed()` or `comparingLong(...).reversed()` is usually clear and avoids boxing. Do not use `(a,b) -> b.rating() - a.rating()`: subtraction can overflow `int`.

## 6. Sorting names: case-insensitive and accurate tie-breaking

Suppose the data contains `"Lan"` and `"lan"`:

- `String.CASE_INSENSITIVE_ORDER.compare("Lan","lan") == 0`.
- `"Lan".equals("lan") == false`.
- Case-insensitive comparison can serve as **one criterion**, but it does not guarantee distinguishing the two original strings.

You can chain levels:

```java
Comparator<Staff> byName = Comparator
        .comparing(Staff::name, String.CASE_INSENSITIVE_ORDER)
        .thenComparing(Staff::name)
        .thenComparingInt(Staff::id);
```

Meaning:

1. Compare `name` case-insensitively.
2. If step 1 ties, compare `name` using `String`'s natural order to distinguish letter case.
3. If the strings are completely identical, compare `id`.

In Section 10's program, these criteria are placed **after** team/rating/salary/joined; they take effect only when the preceding fields tie.

**Language warning:** `String.CASE_INSENSITIVE_ORDER` does not provide localized dictionary collation for every language. For Vietnamese or languages with diacritics and specific rules, consider `java.text.Collator` with an appropriate `Locale` and test with real data. Do not strip diacritics or lowercase manually and assume it covers all matching requirements.

## 7. `nullsFirst`/`nullsLast`: distinguishing null objects from null keys

When using `comparing(Employee::name)`, if `name` is null, the natural comparator typically throws `NullPointerException`. There are two different levels to handle.

### 7.1. A key inside the object may be null

For example `Row(group, rank)`, where `rank` is a nullable `Integer`. Requirements:

- Group ascending.
- Within the same group, rank ascending.
- **Null rank comes last**.
- If ranks are equal, ID ascending.

```java
Comparator<Row> nullableRank = Comparator.comparing(Row::group)
        .thenComparing(Row::rank,
                Comparator.nullsLast(Comparator.naturalOrder()))
        .thenComparingInt(Row::id);
```

This is an excerpt from the complete program. `thenComparing(Row::rank, keyComparator)` chooses a specialized comparator for the **rank value**. `Comparator.nullsLast(...)` does not mean `Row` itself can be null: it applies only to the **`rank` key**.

The same approach works for a nullable `LocalDate` field:

```java
Comparator<Staff> byMaybeJoined = Comparator.comparing(
        Staff::joined,
        Comparator.nullsLast(Comparator.naturalOrder()));
```

This is an illustrative snippet in the context of `Staff` having `LocalDate joined`.

### 7.2. Elements in the list themselves may be null

If the entire `Row` object can be null, wrap the comparator for the whole record:

```java
Comparator<Row> safeRows = Comparator.nullsLast(nullableRank);
```

When a `null` record appears, `safeRows` puts it at the end without calling the extractor on null. When both **object and field** are nullable, both layers must be handled: one `nullsLast` for the field and one `nullsLast` for the overall comparator.

### 7.3. The `reversed()` trap with null

If you write:

```java
Comparator<Integer> c =
        Comparator.nullsLast(Comparator.naturalOrder()).reversed();
```

You reverse the **entire ordering**, so **null moves to the front**. If you want numbers descending while keeping nulls at the end, reverse the **inner** comparator:

```java
Comparator<Integer> descendingNullLast =
        Comparator.nullsLast(Comparator.reverseOrder());
```

That is, **`nullsLast(naturalOrder()).reversed()` differs from `nullsLast(reverseOrder())`**. Explicitly test null when combining ascending/descending orders.

**Recommendation:** do not use a sentinel value like `Integer.MAX_VALUE` to replace null unless the data contract allows it; a sentinel can collide with valid values or distort the ordering.

## 8. Multi-criteria comparators and sort stability

A **stable sort** means that if `compare(a,b)==0`, the original relative order of `a` and `b` is preserved.

- `List.sort(comparator)` in Java is guaranteed to be stable.
- `Stream.sorted(comparator)` is guaranteed to be stable **if the Stream has an encounter order**.
- For an **unordered** Stream, `sorted` does not guarantee stability among elements for which the comparator returns 0.
- `parallelStream().sorted(comparator)` on a source with encounter order (such as `List`) still guarantees stability; this does not mean `parallel().forEach(...)` actions are invoked in order.

Example with three records sharing the same group and score:

```java
record Entry(int seq, String category, int score) {}

List<Entry> input = List.of(
        new Entry(9, "Q", 7),
        new Entry(3, "Q", 7),
        new Entry(1, "Q", 7)
);

Comparator<Entry> byCategoryThenScore =
        Comparator.comparing(Entry::category)
                .thenComparingInt(Entry::score);

List<Integer> stableIds = input.stream()
        .sorted(byCategoryThenScore)
        .map(Entry::seq)
        .toList(); // [9, 3, 1]
```

This is a standalone Java 17+ snippet inside a method once the required classes are imported. The comparator **does not examine seq**, so the three entries are treated as tied and the stable sort preserves the source order.

**Should you add an ID criterion?** If you need a **predictable total order regardless of source order**, add `thenComparingInt(Entry::seq)`. If you want to preserve the original order of items sharing the same key, **do not** add that tie-breaker, and instead use an ordered source and a stable sort.

### 8.1. Stability does not mean "no duplicates"

A comparator returning 0 only states that two objects are equal **under the chosen criteria**. It does not delete duplicate records. `sorted` performs no deduplication. When deduplication is needed, separate rules apply and `compare==0` must not be conflated with `equals`.

### 8.2. Why does the initial order matter?

A `List` source usually has a well-defined encounter order. A `HashSet` source or a stream on which `unordered()` was called may have no such guarantee. If using a comparator without a final tie-breaker when consistent results across sources and runs are needed, adding a final tie-breaking key like a stable ID may be more appropriate than relying on stable sort.

Do not treat `Stream.toList()` as an operation that "restores source order": it merely collects elements in the pipeline's encounter order after `sorted` finishes.

## 9. `Stream.sorted` and `List.sort` using the same Comparator

Both approaches accept a valid comparator, yet they affect the source differently.

### 9.1. Without mutating the original list

```java
List<Staff> sorted = staff.stream()
        .sorted(order)
        .toList();
```

This snippet assumes `staff` and `order` exist. `Stream.sorted` is an **intermediate operation**; sorting actually executes when a terminal operation like `toList()` runs. In Java 17+, `Stream.toList()` returns an **unmodifiable** result list; the source `staff` is not sorted directly.

If you need a mutable list, create `new ArrayList<>(staff.stream().sorted(order).toList())` or sort a copy as shown below.

### 9.2. Sorting a modifiable list

```java
List<Staff> mutableCopy = new ArrayList<>(staff);
mutableCopy.sort(order);
```

`List.sort` mutates the **order of `mutableCopy` itself**. Do not call `sort` on `List.of(...)` or lists returned by `Stream.toList()` if the list does not support updates; such calls may throw `UnsupportedOperationException`.

When sorting objects in place in a collection, verify mutability. In multithreaded applications, never update a list being read/modified by another thread without proper synchronization.

### 9.3. Null elements in the source

For a list containing null objects, you must pass a comparator wrapped with `Comparator.nullsFirst(...)`/`nullsLast(...)` if you want to sort without error. `Stream.sorted` does not automatically skip null elements.

### 9.4. Performance with multiple criteria

A multi-criteria comparator can usually be used directly for small/medium data. For large sources:

- Sorting typically invokes extractors **multiple times**, not strictly once per element.
- If key extraction is expensive (parsing dates, API calls, complex Unicode normalization), consider **precomputing sort keys** and comparing the prepared data.
- `comparingInt/Long/Double` generally avoid boxing when comparing primitive values.
- Object sorting generally falls in the **O(n log n)** comparison complexity class in typical cases, though actual wall time depends on comparator cost, data characteristics, memory, algorithm, and JVM.
- `parallelStream().sorted` has partitioning/merging overhead; it is not faster by default on small lists.
- Benchmark with realistic workloads if performance is a requirement; avoid "optimizing" by dropping business tie-breakers.

## 10. Runnable Java 17+ program: multi-criteria, null, stability, parallel

The complete program below tests a comparator with six primary criteria plus a final ID criterion, checks misplaced `reversed()`, handles two levels of null, demonstrates stable sorting, and shows the effect of a comparator inconsistent with `equals`.

Create file **`MultiCriteriaComparatorDemo.java`**:

```java
import java.util.*;
import java.time.*;
import java.util.stream.*;

public class MultiCriteriaComparatorDemo {
    record Staff(int id, String team, String name, int rating,
                 long salary, LocalDate joined) {}

    record Row(int id, String group, Integer rank) {}

    record Entry(int seq, String category, int score) {}

    static void check(boolean ok, String what) {
        if (!ok) {
            throw new AssertionError(what);
        }
    }

    static List<Integer> ids(List<Staff> list) {
        return list.stream().map(Staff::id).toList();
    }

    public static void main(String[] args) {
        List<Staff> staff = List.of(
            new Staff(104, "A", "Minh", 8, 7000,
                      LocalDate.parse("2021-02-02")),
            new Staff(107, "A", "lan", 9, 5000,
                      LocalDate.parse("2023-01-10")),
            new Staff(103, "B", "Binh", 10, 6200,
                      LocalDate.parse("2022-06-01")),
            new Staff(101, "A", "Lan", 9, 5000,
                      LocalDate.parse("2023-01-10")),
            new Staff(102, "A", "An", 9, 5000,
                      LocalDate.parse("2024-04-01")),
            new Staff(105, "A", "Binh", 9, 6500,
                      LocalDate.parse("2023-03-05")),
            new Staff(106, "B", "An", 10, 6200,
                      LocalDate.parse("2022-01-01")),
            new Staff(108, "A", "Lan", 9, 5000,
                      LocalDate.parse("2023-01-10"))
        );

        Comparator<Staff> ratingDesc =
                Comparator.comparingInt(Staff::rating).reversed();
        Comparator<Staff> salaryDesc =
                Comparator.comparingLong(Staff::salary).reversed();

        Comparator<Staff> order = Comparator.comparing(Staff::team)
                .thenComparing(ratingDesc)
                .thenComparing(salaryDesc)
                .thenComparing(Staff::joined)
                .thenComparing(Staff::name, String.CASE_INSENSITIVE_ORDER)
                .thenComparing(Staff::name)
                .thenComparingInt(Staff::id);

        List<Integer> expected =
                List.of(105, 101, 108, 107, 102, 104, 106, 103);

        List<Integer> ordered = staff.stream()
                .sorted(order).map(Staff::id).toList();
        check(ordered.equals(expected), "full ordering");
        System.out.println("sortedIds=" + ordered);

        List<Integer> parallel = staff.parallelStream()
                .sorted(order).map(Staff::id).toList();
        check(parallel.equals(expected), "parallel ordered source");
        System.out.println("parallelEqual=" + ordered.equals(parallel));

        List<Staff> mutable = new ArrayList<>(staff);
        mutable.sort(order);
        check(ids(mutable).equals(expected), "mutable list sort");
        System.out.println("mutableListSame=" +
                ids(mutable).equals(expected));

        // Trailing .reversed() reverses ALL criteria in the chain.
        Comparator<Staff> wholeReverse =
                Comparator.comparing(Staff::team)
                    .thenComparingInt(Staff::rating).reversed();
        System.out.println("wholeReverseTeams=" + staff.stream()
                .sorted(wholeReverse).map(Staff::team)
                .distinct().toList());

        // Null in an Integer field (rank) requires an explicit policy.
        Comparator<Row> nullableRank = Comparator.comparing(Row::group)
                .thenComparing(Row::rank,
                        Comparator.nullsLast(Comparator.naturalOrder()))
                .thenComparingInt(Row::id);

        List<Row> rows = List.of(
                new Row(3, "Y", null),
                new Row(1, "X", 2),
                new Row(2, "X", null),
                new Row(4, "X", 1),
                new Row(5, "X", 2));
        List<Integer> rowIds = rows.stream().sorted(nullableRank)
                .map(Row::id).toList();
        check(rowIds.equals(List.of(4, 1, 5, 2, 3)), "null ranks");
        System.out.println("nullRankIds=" + rowIds);

        // Null for the ENTIRE Row element requires an outer nullsLast wrapper.
        List<Row> withNull = Arrays.asList(
                new Row(2, "X", null),
                null,
                new Row(1, "X", 2));
        List<String> safeRows = withNull.stream()
                .sorted(Comparator.nullsLast(nullableRank))
                .map(x -> x == null ? "null" : "" + x.id())
                .toList();
        check(safeRows.equals(List.of("1", "2", "null")),
                "null records");
        System.out.println("nullObjectIds=" + safeRows);

        // Stable sort: 3 entries sharing all comparator keys.
        List<Entry> input = List.of(
                new Entry(9, "Q", 7),
                new Entry(3, "Q", 7),
                new Entry(1, "Q", 7));
        Comparator<Entry> byCategoryThenScore =
                Comparator.comparing(Entry::category)
                        .thenComparingInt(Entry::score);
        List<Integer> stableIds = input.stream()
                .sorted(byCategoryThenScore)
                .map(Entry::seq).toList();
        check(stableIds.equals(List.of(9, 3, 1)),
                "stable ordered stream");
        System.out.println("stableTieIds=" + stableIds);

        // TreeSet uses compare==0 to identify duplicates under the ordering.
        TreeSet<String> insensitive =
                new TreeSet<>(String.CASE_INSENSITIVE_ORDER);
        insensitive.add("Lan");
        insensitive.add("lan");
        System.out.println("treeSetCaseInsensitiveSize=" +
                insensitive.size());

        System.out.println("ALL CHECKS PASSED");
    }
}
```

Run with JDK 17 or later:

```bash
javac MultiCriteriaComparatorDemo.java
java MultiCriteriaComparatorDemo
```

**Expected stdout:**

```text
sortedIds=[105, 101, 108, 107, 102, 104, 106, 103]
parallelEqual=true
mutableListSame=true
wholeReverseTeams=[B, A]
nullRankIds=[4, 1, 5, 2, 3]
nullObjectIds=[1, 2, null]
stableTieIds=[9, 3, 1]
treeSetCaseInsensitiveSize=1
ALL CHECKS PASSED
```

### 10.1. Explanation of output ordering

- **105 first:** team A, rating 9, salary 6500 — higher than team/rating peers with salary 5000.
- **101, 108, 107:** all team A, rating 9, salary 5000, date 2023-01-10. `"Lan"` comes before `"lan"` via the natural-order tie-breaker after the case-insensitive step; the two `"Lan"` records are ordered by ID 101 before 108.
- **102:** also team A/rating 9/salary 5000, but joined on 2024-04-01, after those with the same salary who joined on 2023-01-10.
- **104:** rating 8, so it falls below all rating 9 members in team A, despite salary 7000.
- **106, 103:** belong to team B, always after team A. Both have rating 10 and salary 6200; 106's `joined` date is earlier than 103's.
- `parallelEqual=true` and `mutableListSame=true`: the same comparator yields identical results on an ordered List source with unchanging data.
- `wholeReverseTeams=[B,A]`: proves that `reversed()` placed **at the end of the entire chain** reverses team as well.
- `nullRankIds=[4,1,5,2,3]`: group X before Y; within X, rank 1 before rank 2, null rank at the end of the group; ID 1 before 5 when tied at rank 2.
- `nullObjectIds=[1,2,null]`: null rank after rank 2, while the null record itself is placed at the very end.
- `stableTieIds=[9,3,1]`: the comparator ignores `seq`, so the stable sort preserves the original order of tied elements.
- `treeSetCaseInsensitiveSize=1`: `TreeSet` uses the comparator to determine ordering equivalence; `"Lan"` and `"lan"` are unequal under `String.equals` yet compare equal to 0 under the chosen comparator.

## 11. How Comparator affects `TreeSet` and `TreeMap` differently from sorting

A comparator is not only for sorting a List. When passed to `TreeSet` or `TreeMap`, it governs **ordering and element/key equivalence**.

With `List.sort` or `Stream.sorted`:

- Two objects for which the comparator returns 0 **both remain** in the result; stable sorting preserves relative order if the source is ordered.
- There is no automatic duplicate removal merely because `compare==0`.

With `TreeSet` or `TreeMap`:

- If `compare(a,b)==0`, the structure treats them as the same position/key under the ordering; adding the second record may not create a new element/key.
- If the comparator is inconsistent with `equals`, behavior from the perspective of the `Set`/`Map` contract can be surprising. Explicitly define "duplicate" requirements when using sorted collections.

For example, `new TreeSet<>(String.CASE_INSENSITIVE_ORDER)` retains only one element after adding `"Lan"` and `"lan"`, even though `String.equals` is case-sensitive. In a list sorted with `sorted(String.CASE_INSENSITIVE_ORDER)`, **both strings remain**.

**Choosing an appropriate tie-breaker:** If both keys must be preserved in a TreeSet/TreeMap, select a comparator that distinguishes them—for instance, appending natural-order after case-insensitive. For complex objects, add a stable ID if that matches business rules, rather than adding ID merely to "work around" map/set equivalence contracts.

## 12. Using `thenComparingDouble` and floating-point cases

`thenComparingDouble` avoids boxing `double`:

```java
record Measurement(String sensor, double value, long timestamp) {}

Comparator<Measurement> measurementOrder =
        Comparator.comparing(Measurement::sensor)
                .thenComparingDouble(Measurement::value)
                .thenComparingLong(Measurement::timestamp);
```

This is a standalone Java 17+ illustrative snippet inside a method. The criteria are sensor ascending, value ascending, timestamp ascending.

For `double`, the comparator uses `Double.compare` semantics:

- `NaN` has a defined comparison position; it does not automatically equal "missing data".
- `-0.0` and `+0.0` are distinguished by `Double.compare` even though the `==` operator treats them as equal.
- `Infinity` values require an explicit policy if the application disallows infinite values.
- Do not use `double` for money when exact decimal precision is mandatory; use `BigDecimal` and a corresponding comparator when that is the real data type.

With `BigDecimal`, `BigDecimal.compareTo` compares numerical value and treats `1.0` as equal to `1.00`, whereas `BigDecimal.equals` also checks scale. Do not overlook this inconsistency when using it as a key in `TreeMap`/`TreeSet`.

## 13. Deep dive: when should you add a final tie-breaker?

There are three common design approaches:

### A. Preserve input order when keys tie

Include only genuinely needed business criteria. Suitable for UI screens sorting by groups where items with the same value keep their display order. This requires a source with encounter order and a stable sort.

### B. Consistent results independent of source order

Add a **unique and stable tie-breaker** such as ID:

```java
Comparator<Staff> deterministic = Comparator.comparing(Staff::team)
        .thenComparingInt(Staff::id);
```

Illustrative snippet: team ascending, then ID ascending. With distinct IDs, results distinguish records even if the source has no stable order.

### C. Some criteria are secondary presentation keys

For example, sorting by score descending and then display name, where the name may be edited. If the comparator is used in a `TreeSet`/`TreeMap`, mutating a secondary key while the element is in the structure is dangerous: the internal tree order can become invalid, causing lookups to fail. Use stable keys, or follow a safe remove–update–add workflow.

**Principle:** A "final tie-breaker" is not always mandatory. It should match where the comparator is used: a one-off sort for display, or long-lived ordering/identification in an ordered collection.

## 14. Practical mistakes and fixes

| Mistake | Symptom | Fix |
| --- | --- | --- |
| Putting `.reversed()` at the end of the whole chain when only one column should descend | Reverses preceding criteria too | Separate the sub-comparator and reverse it individually |
| Comparing `int` via `a.score()-b.score()` | Overflow, wrong sign, contract violation | `comparingInt`/`Integer.compare` |
| Comparing `long` by casting difference to `int` | Bit loss, wrong order | `comparingLong`/`Long.compare` |
| Forgetting null in `name`/`rank` key | `NullPointerException` when sorting | `thenComparing(extractor, nullsFirst/Last(...))` |
| Wrapping null only for a field while the list contains null objects | NPE when calling extractor on null object | Wrap the outer comparator with `nullsLast` |
| `nullsLast(naturalOrder()).reversed()` | Null unexpectedly jumps to the front | `nullsLast(reverseOrder())` |
| Rating-only comparator passed to TreeSet | Records with equal rating treated as the same element | Choose a comparator consistent with the set's identity |
| Treating `String.CASE_INSENSITIVE_ORDER` as Vietnamese locale order | Unexpected ordering | Choose a `Collator` with an appropriate Locale |
| Mutating compared fields inside TreeMap/TreeSet | Tree ordering invariant breaks | Use stable keys |
| Mutating objects inside a key extractor | Unpredictable sort or contract error | Pure extractor functions, stable data |
| Calling `List.of(...).sort(...)` | `UnsupportedOperationException` | Create `new ArrayList<>(...)` |
| Assuming `HashSet.stream().sorted` is always stable for tied elements | Tie order is not guaranteed | Add a tie-breaker or use an ordered source |
| Expecting `parallel().forEach` to print in sorted order | Output appears out of order | Collect via `toList()` or use `forEachOrdered` if order is needed |

## 15. Testing multi-criteria comparators

Do not test only that a list appears sorted. A reliable test suite should include:

1. **For each criterion, a data pair differing only in that criterion.** Verify team decides before rating, rating before salary, and so on down to ID.
2. **Multiple keys tying together.** Later criteria must take effect only when earlier criteria are equal.
3. **Boundary values:** `Integer.MIN_VALUE`, `Integer.MAX_VALUE`, `Long.MIN_VALUE`, `Long.MAX_VALUE` to catch subtraction overflow.
4. **Null in both keys and objects** if the domain permits null, verifying `nullsFirst`/`nullsLast`.
5. **Names differing in case/diacritics** if the application has locale text requirements.
6. **Ordered source with multiple tied elements:** verify stability or add an ID to make order deterministic.
7. **Sources without encounter order:** avoid asserting tie order unless a distinguishing key was added.
8. **Identical results between List.sort and Stream.sorted** on an immutable/unchanged source with the same comparator.
9. **Parallel results** on an ordered source if parallel streams are used, without asserting `forEach` call order.
10. **Property-based contract checks** on triples (`a,b,c`): antisymmetry, transitivity, consistency of compare-zero.

A simple test oracle:

```java
List<Integer> expected = List.of(105, 101, 108, 107, 102, 104, 106, 103);
List<Integer> actual = staff.stream().sorted(order)
        .map(Staff::id).toList();
if (!actual.equals(expected)) {
    throw new AssertionError("Unexpected order: " + actual);
}
```

This snippet uses `staff` and `order` from Section 10's program. **Expected is derived from business rules before running the program**, rather than taking one buggy sort's output as the reference for a second check.

### 15.1. Testing comparator laws without depending on specific negative/positive numbers

`compare(a,b)` may return any negative or positive integer, so check the sign:

```java
int result = comparator.compare(a, b);
boolean before = result < 0;
```

This snippet assumes `comparator`, `a`, and `b` are in scope. Do not assert `result == -1`, as that is not part of the general contract.

## 16. When should you avoid an overly long `thenComparing` chain?

A long comparator chain is a good tool when readers clearly understand field priorities. However, not every sorting problem is a lexicographic order:

- **Weighted ranking:** compute `weightedScore` cleanly according to domain rules and compare by that score. `thenComparing` is not weighted addition.
- **Complex business rules for priority:** for example, urgent status always comes first regardless of several other fields. Extract a stable `priorityRank`/`statusRank` and use it as the first criterion.
- **Depending on external data during comparison:** such as making HTTP calls to fetch ranks, which is inconsistent and slow; take a snapshot or precompute sort keys before sorting.
- **Sophisticated locale needs:** normalize text/Collator per verified policy instead of chaining multiple `String.toLowerCase()` calls without understanding Unicode handling.
- **Top-N selection on huge sources:** sorting the entire dataset can be expensive; consider a candidate-selection algorithm or priority queue if only the top N items are needed. A comparator still defines the order, without necessarily sorting everything.

Prefer making **criterion priority and ascending/descending direction** explicit via a table or comparator variable names. If shared across multiple APIs, construct the comparator once and reuse it whenever logic must stay consistent, rather than duplicating expressions in each call site.

## 17. Practice exercises and answers

**Exercise 1.** Sort `Ticket(priority:int, createdAt:LocalDate, id:long)` by priority **descending**, createdAt **ascending**, id **ascending**. Write the comparator.

```java
Comparator<Ticket> priorityDesc =
        Comparator.comparingInt(Ticket::priority).reversed();
Comparator<Ticket> order = priorityDesc
        .thenComparing(Ticket::createdAt)
        .thenComparingLong(Ticket::id);
```

This illustrative snippet assumes `Ticket` is defined. Do not write `...thenComparingLong(...).reversed()` if you only want to reverse priority, because that reverses the entire chain.

**Exercise 2.** Given `Comparator.comparing(User::city).thenComparingInt(User::age)` and a list with a user in city B aged 20 and a user in city A aged 40, who comes first?

**Answer:** The user in city A, because city is the primary criterion; age is only examined within the same city.

**Exercise 3.** Given two people with the same name and age, does sorting by name/age (without ID) drop one record?

**Answer:** No. `List.sort` / `Stream.sorted` do not remove records. A stable sort preserves their relative order on an ordered source.

**Exercise 4.** Where does `Comparator.nullsLast(Comparator.naturalOrder()).reversed()` place null?

**Answer:** At the **front**, because `reversed` reverses the whole comparator. To sort numbers descending while keeping null last, use `nullsLast(reverseOrder())`.

**Exercise 5.** With a `TreeSet` using `String.CASE_INSENSITIVE_ORDER`, adding `"Lan"` and `"lan"` yields what size?

**Answer:** 1, because the comparator returns 0 for them. If both must be kept as distinct keys, the comparator needs a case tie-breaker or a revised data model.

**Exercise 6.** When `Stream.sorted(comparator)` reads from a `HashSet`, can you rely on input order to distinguish elements with `compare==0`?

**Answer:** No; `HashSet` has no guaranteed encounter order. Add a final tie-breaking key if a completely deterministic order is required.

**Exercise 7.** If `Comparator.compare(a,b)` returns -50 instead of -1, is that wrong?

**Answer:** No. Only the negative sign carries meaning; the absolute value is unspecified.

**Exercise 8.** Should you use `thenComparingInt(Item::quantity)` or `thenComparing(Item::quantity)` when quantity is `int`?

**Answer:** Both can sort by quantity, but `thenComparingInt` takes a primitive extractor, avoids intermediate boxing, and expresses intent clearly.

**Exercise 9.** When a mutable record sits in a TreeMap and you modify the field used by the comparator, should you continue trusting lookups based on the old order?

**Answer:** No. Design the key to stay immutable while stored, or properly remove and re-insert it.

**Exercise 10.** Why shouldn't a multi-criteria comparator consider a "secondary" score before knowing whether the primary criterion tied?

**Answer:** Because `thenComparing` expresses priority order; a non-zero primary comparison already decides the order. Later criteria must not override that decision.

## 18. Practical application checklist

- [ ] Clearly documented priority order: criterion 1, 2, 3... and ascending/descending direction of each.
- [ ] Used `Comparator.comparing` for Comparable keys, or `comparingInt/Long/Double` for primitive fields.
- [ ] Used `thenComparing` for secondary criteria **only when prior criteria tie**.
- [ ] Reversed the sub-comparator individually when a single criterion must descend; avoided trailing `reversed()` unless reversing everything.
- [ ] Avoided comparing `int/long` via overflow-prone subtraction.
- [ ] If null keys or null objects can occur, configured `nullsFirst/nullsLast` at the proper level.
- [ ] If using `String.CASE_INSENSITIVE_ORDER`, understood it does not replace all locale collation needs.
- [ ] If total order is needed, added a stable tie-breaker like ID; if stable ties are needed, avoided adding unwanted extra fields.
- [ ] Understood `List.sort` mutates a mutable list in place while `Stream.sorted` does not modify the source list.
- [ ] Avoided stateful comparators or extractors with side effects.
- [ ] If using `TreeSet/TreeMap`, considered the relationship between `compare==0` and `equals`.
- [ ] Tested every tie-break level, null, boundary values, stable order, and independent expected output before production use.

## Official references (current APIs)

- [Oracle Java SE 25 — Comparator<T>: comparing, thenComparing, thenComparingInt/Long/Double, nullsFirst/nullsLast, reversed](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Comparator.html)
- [Oracle Java SE 25 — Stream.sorted: stability guarantee for ordered streams](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Stream.html)
- [Oracle Java SE 25 — List.sort and stable sorting contract](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/List.html)
- [Oracle Java SE 25 — TreeSet, comparator relationship with equals](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/TreeSet.html)
- [Oracle Java SE 25 — TreeMap and keys compared by Comparator](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/TreeMap.html)

**Takeaway:** `thenComparing` solves **multi-criteria priority ordering**. Subsequent criteria take effect only when all preceding criteria compare equal to 0; clearly configure ascending/descending directions, nulls, and tie-breaking rules before optimizing.
