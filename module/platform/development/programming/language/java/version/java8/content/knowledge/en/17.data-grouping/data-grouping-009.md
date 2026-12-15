# Distinguishing absent groups from zero-sum groups when grouping with Java Stream

When using `Collectors.groupingBy` with a summing collector such as `Collectors.summingInt`, two **distinct** questions must be answered separately:

1. **Does the group exist in the grouping result?** That is, does the `Map` contain that group's key?
2. **If the group exists, what is its sum?** A sum of `0` can be a valid computed result.

For example, a department with two transactions `+50` and `-50` has a sum of `0`, yet that department **appeared in the data**. A department with no transactions typically **has no key** in the `Map` produced by `groupingBy`. Displaying both cases as `"0"` can misrepresent operational status, revenue, balances, or data controls.

This lesson uses still-current Java APIs: `Stream`, `Collectors.groupingBy`, `summingInt`, `summarizingInt`, `Map.containsKey`, `getOrDefault`, and, on Java 9+, `Collectors.filtering`. Full examples compile on **Java 17+**; the core collectors have existed since Java 8, while the `record` syntax in examples requires Java 16+.

## 1. Core idea: key presence and sum value are two separate facts

A grouping result typically has the type:

```java
Map<String, Integer> sumByGroup
```

Where:

- **Key** (`String`) identifies the group, e.g., department code `"A"`.
- **Value** (`Integer`) is the sum of numbers in the group, e.g., `0`, `25`, `-10`.
- `Map.containsKey(key)` answers **whether the key exists**.
- `Map.get(key)` returns the value if a mapping exists; it typically returns `null` when the key is missing. For general `Map`s, a `null` value can also be stored intentionally, so `get(key) == null` **is not a general key-existence check**.
- `Map.getOrDefault(key, 0)` retrieves the sum, or supplies `0` if the key is missing. This is convenient for **display**, yet the result `0` alone no longer tells you whether the group existed.

Table for reading results of `groupingBy(..., summingInt(...))`:

| Data state | `containsKey("X")` | `get("X")` | `getOrDefault("X", 0)` | Interpretation |
| --- | --- | --- | --- | --- |
| No elements of group X after group creation | `false` | `null` | `0` | **No group X** in result |
| X has two values `+50` and `-50` | `true` | `0` | `0` | **Group X present, net sum is 0** |
| X has one element with value `0` | `true` | `0` | `0` | **Group X present, actual value is 0** |
| X has value `25` | `true` | `25` | `25` | Group X present with non-zero sum |

Thus **`getOrDefault("X", 0) == 0` does not prove X existed**. To distinguish them, also check `containsKey("X")` or model presence explicitly.

### Which pipeline step determines "no group"?

With standard usage:

```java
source.stream().collect(Collectors.groupingBy(
        Item::group,
        Collectors.summingInt(Item::amount)))
```

`groupingBy` creates keys for **groups that actually have elements reaching the collector**. If the input Stream to `groupingBy` is empty, the result is an empty `Map`. A group absent from the input data **is not automatically added just because we expect it in a report**.

However, where `filter` is placed can change whether a group is present (Section 4), and `partitioningBy` has a different contract (Section 5). Therefore always clarify **which dataset counts as the source** when saying "no group."

## 2. Java 17+ example: checking the key before interpreting zero

Create the file `GroupSumBasics.java`:

```java
import java.util.Arrays;
import java.util.IntSummaryStatistics;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.stream.Collectors;
import java.util.stream.Stream;

public class GroupSumBasics {
    record Movement(String group, int delta) {}

    public static void main(String[] args) {
        List<Movement> movements = Arrays.asList(
                new Movement("A", 50),
                new Movement("A", -50),
                new Movement("B", 0),
                new Movement("C", 25));

        Map<String, Integer> totals = movements.stream()
                .collect(Collectors.groupingBy(
                        Movement::group,
                        TreeMap::new,
                        Collectors.summingInt(Movement::delta)));

        System.out.println("totals = " + totals);

        for (String key : Arrays.asList("A", "B", "C", "D")) {
            System.out.println(key + ": present=" + totals.containsKey(key)
                    + ", sum=" + totals.get(key));
        }

        System.out.println("A default = " + totals.getOrDefault("A", 0));
        System.out.println("D default = " + totals.getOrDefault("D", 0));

        Map<String, IntSummaryStatistics> stats = movements.stream()
                .collect(Collectors.groupingBy(
                        Movement::group,
                        TreeMap::new,
                        Collectors.summarizingInt(Movement::delta)));

        System.out.println("A count=" + stats.get("A").getCount()
                + ", sum=" + stats.get("A").getSum());
        System.out.println("B count=" + stats.get("B").getCount()
                + ", sum=" + stats.get("B").getSum());

        Map<String, Integer> empty = Stream.<Movement>empty()
                .collect(Collectors.groupingBy(
                        Movement::group,
                        TreeMap::new,
                        Collectors.summingInt(Movement::delta)));
        System.out.println("empty grouping = " + empty);
    }
}
```

Run with JDK 17 or higher:

```bash
javac -encoding UTF-8 GroupSumBasics.java
java GroupSumBasics
```

Output:

```text
totals = {A=0, B=0, C=25}
A: present=true, sum=0
B: present=true, sum=0
C: present=true, sum=25
D: present=false, sum=null
A default = 0
D default = 0
A count=2, sum=0
B count=1, sum=0
empty grouping = {}
```

Reading each result:

- `A` has **two** records summing to `0` due to offsetting `+50` and `-50`.
- `B` has **one** record whose own value is `0`.
- `C` has **one** record and sum `25`.
- `D` **has no key** in `totals`, so `get("D")` is `null`.
- Both `getOrDefault(..., 0)` calls print `0` for `A` and `D`: this illustrates the risk of **losing presence information** when displaying only the sum.
- `summarizingInt` reveals `count` as well. Both `A` and `B` sum to `0`, yet their record counts differ.
- An empty source with `groupingBy` returns `{}`, without inventing groups with sum `0`.

`TreeMap::new` is used for deterministic key order when printing; default `groupingBy` promises no specific `Map` type or iteration order. `record` is concise data syntax since Java 16; if compiling strictly on Java 8, replace `record` with a normal Java class with getters, while the `groupingBy`/`summingInt`/`summarizingInt` logic still applies.

## 3. Checking presence properly: `containsKey`, `get`, and `getOrDefault`

Consider an aggregated `Map`:

```java
Map<String, Integer> totals = Map.of("A", 0, "B", 15);
```

This snippet uses `Map.of` (Java 9+). The following reads have different meanings:

```java
boolean aExists = totals.containsKey("A"); // true
boolean cExists = totals.containsKey("C"); // false

Integer aTotal = totals.get("A"); // 0
Integer cTotal = totals.get("C"); // null

int displayedA = totals.getOrDefault("A", 0); // 0
int displayedC = totals.getOrDefault("C", 0); // 0
```

In reports requiring a distinction, order your checks as:

```java
String message;
if (!totals.containsKey(group)) {
    message = "NO_GROUP";
} else if (totals.get(group) == 0) {
    message = "PRESENT_SUM_ZERO";
} else {
    message = "PRESENT_SUM_NONZERO";
}
```

The snippets above are **illustrations inside a method**: `group` must be declared and `java.util.Map` imported. `Map.of` does not run on Java 8; use `HashMap` or `TreeMap` if Java 8 compatibility is needed.

**Why not just check `get(key) != null`?** Because a general `Map` can store a `key -> null` mapping. Under the `Map` contract, `containsKey` checks mapping existence even when the value is `null`. With the `summingInt` collectors in this lesson, group sums produced are non-null numbers, yet good `Map`-access code should not silently assume one collector's invariants apply to all `Map`s.

**Does `getOrDefault` modify the Map?** No; it merely returns the default when the key is missing. By contrast, `putIfAbsent(key, 0)` or `computeIfAbsent(key, ...)` can insert a new mapping. Once artificial keys are added, `containsKey` no longer accurately reflects whether the group existed in the source data. Keep presence information separate if a step fills in all expected groups.

## 4. `filter` before vs. inside `groupingBy`: the most common point of confusion

A group may **have source data**, yet have zero elements passing the summing condition—for example, zero approved transactions.

There are two ways to place the filter, producing different `Map` results:

**Filtering before grouping:**

```java
items.stream()
        .filter(Item::approved)
        .collect(Collectors.groupingBy(
                Item::group, Collectors.summingInt(Item::amount)));
```

Groups where **every element is filtered out** disappear before reaching `groupingBy`, because the collector never sees any element for that group.

**Filtering inside each group's collector** (Java 9+):

```java
items.stream()
        .collect(Collectors.groupingBy(
                Item::group,
                Collectors.filtering(
                        Item::approved,
                        Collectors.summingInt(Item::amount))));
```

`groupingBy` still sees every `Item` and creates the group keys; `filtering` lets only approved items pass to addition. For a group with source data but **no approved items**, the summing collector produces `0` for that group.

> Distinguish: "no group," "group has approved elements summing to 0," and "source group existed but no elements passed the filter" are **three different business states**. If all three must be distinguished, also record the count of elements passing the filter.

`Collectors.filtering` was added in **Java 9**; it remains a current API, yet is **not** in Java 8. To achieve the same behavior on Java 8, group source data into `Map<K, List<T>>` first and then filter/sum within each group, preserving the original key set.

### Java 17+ example: two filter positions and four states

Create the file `GroupAfterFilterDemo.java`:

```java
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.stream.Collectors;

public class GroupAfterFilterDemo {
    record Entry(String team, int amount, boolean approved) {}

    static String classify(
            String key,
            Map<String, Integer> sums,
            Map<String, Long> counts) {
        if (!sums.containsKey(key)) {
            return "NO_GROUP";
        }
        if (counts.get(key) == 0L) {
            return "GROUP_NO_MATCH";
        }
        return sums.get(key) == 0
                ? "MATCHED_SUM_ZERO"
                : "MATCHED_SUM_NONZERO";
    }

    public static void main(String[] args) {
        List<Entry> lines = List.of(
                new Entry("A", 10, false),
                new Entry("A", -10, false),
                new Entry("B", 7, true),
                new Entry("C", 0, true),
                new Entry("D", 3, false));

        Map<String, Integer> before = lines.stream()
                .filter(Entry::approved)
                .collect(Collectors.groupingBy(
                        Entry::team,
                        TreeMap::new,
                        Collectors.summingInt(Entry::amount)));

        Map<String, Integer> downstream = lines.stream()
                .collect(Collectors.groupingBy(
                        Entry::team,
                        TreeMap::new,
                        Collectors.filtering(
                                Entry::approved,
                                Collectors.summingInt(Entry::amount))));

        Map<String, Long> counts = lines.stream()
                .collect(Collectors.groupingBy(
                        Entry::team,
                        TreeMap::new,
                        Collectors.filtering(
                                Entry::approved,
                                Collectors.counting())));

        System.out.println("before = " + before);
        System.out.println("downstream = " + downstream);
        System.out.println("approved count = " + counts);

        for (String key : List.of("A", "B", "C", "D", "Z")) {
            System.out.println(key + " => " + classify(key, downstream, counts));
        }
    }
}
```

```bash
javac -encoding UTF-8 GroupAfterFilterDemo.java
java GroupAfterFilterDemo
```

```text
before = {B=7, C=0}
downstream = {A=0, B=7, C=0, D=0}
approved count = {A=0, B=1, C=1, D=0}
A => GROUP_NO_MATCH
B => MATCHED_SUM_NONZERO
C => MATCHED_SUM_ZERO
D => GROUP_NO_MATCH
Z => NO_GROUP
```

**Analysis:**

| Code | Source records? | `approved` records | Approved sum | Status |
| --- | ---: | ---: | ---: | --- |
| A | 2 | 0 | 0 | Group exists, no records passed filter |
| B | 1 | 1 | 7 | Group with non-zero sum |
| C | 1 | 1 | 0 | Group with sum 0 from filtered records |
| D | 1 | 0 | 0 | Group exists, no records passed filter |
| Z | 0 | 0 | No mapping | No group |

Map `before` excludes `A` and `D` because filtering runs **before** `groupingBy`. Map `downstream` retains them with `0` because keys are created from source data. `counts` shows **how many elements actually contributed to the sum**, distinguishing groups with zero valid items from groups with valid items summing to `0`.

`counts.get(key) == 0L` runs only after `sums.containsKey(key)` has been checked. Here both `Map`s are collected from **the same source data and keys**, so any key in `sums` also exists in `counts`. If data comes from different sources or undergoes non-uniform transformations, check `counts.containsKey(key)` as well before reading `counts.get(key)`.

## 5. Semantic exception: `partitioningBy` intentionally creates both Boolean keys

`Collectors.partitioningBy(predicate, downstream)` differs from standard `groupingBy` in its key set: its result **always has mappings for `true` and `false`**, even when one side has no elements or the whole source is empty.

Hence, with `partitioningBy`, `containsKey(true)` or `containsKey(false)` **does not prove elements existed**. To tell whether a branch had data, use downstream `counting` or `summarizingInt` and read `count`.

Create the file `PartitionDemo.java`:

```java
import java.util.Map;
import java.util.stream.Collectors;
import java.util.stream.Stream;

public class PartitionDemo {
    record Event(boolean active, int delta) {}

    public static void main(String[] args) {
        Map<Boolean, Integer> partitions = Stream.<Event>empty()
                .collect(Collectors.partitioningBy(
                        Event::active,
                        Collectors.summingInt(Event::delta)));

        System.out.println("partition true present = "
                + partitions.containsKey(true));
        System.out.println("partition false present = "
                + partitions.containsKey(false));
        System.out.println("partition true sum = " + partitions.get(true));
        System.out.println("partition false sum = " + partitions.get(false));
    }
}
```

```bash
javac -encoding UTF-8 PartitionDemo.java
java PartitionDemo
```

```text
partition true present = true
partition false present = true
partition true sum = 0
partition false sum = 0
```

The source is empty yet both keys are present. `0` here is the downstream's result when a branch has zero elements, **not proof of actual transactions**. The "always both keys" contract belongs to `partitioningBy`, not default `groupingBy`.

## 6. If sum is 0 and you need to know "activity occurred," include `count`

A sum of 0 has at least two interpretations:

- **One or more records exist**, all with value 0 or positive/negative values canceling out.
- **No records contributed to the sum** after filtering, so the sum used the neutral `0`.

Use `Collectors.summarizingInt` to obtain both `count` and `sum` from **the same set of input elements** when there is no complex filter:

```java
Map<String, IntSummaryStatistics> statistics = movements.stream()
        .collect(Collectors.groupingBy(
                Movement::group,
                Collectors.summarizingInt(Movement::delta)));
```

This snippet is illustrative in the scope of `movements` and `Movement` from Section 2. When filtering per group, use `Collectors.filtering(predicate, Collectors.summarizingInt(...))` on Java 9+ to keep original keys and count/sum only qualifying items. If you need both **total source records** and **filtered records**, collect an additional `counting` on source data or design an accumulator holding both counters.

Notes on numeric types:

- `Collectors.counting()` returns `Long`; `IntSummaryStatistics.getCount()` returns `long`.
- `Collectors.summingInt` returns `Integer`, `summingLong` returns `Long`; on very large datasets, watch out for integer overflow. A `0` caused by overflow **is not equivalent** to a true mathematical sum of zero.
- `IntSummaryStatistics.getSum()` returns `long` for the sum of `int`s; do not narrow back to `int` when quantities are large.
- For money or decimals requiring accuracy, prefer `BigDecimal` and explicit rounding/currency-unit rules rather than summing arbitrary `double` values.

## 7. Monetary sum of `BigDecimal.ZERO` and the meaning of `equals`

In monetary domains, a group may have amounts `1.10` and `-1.10`, giving a sum of `0.00`. There is no standard `summingBigDecimal` collector in `Collectors`; you can use `Collectors.reducing` with identity `BigDecimal.ZERO` and `BigDecimal::add`.

Create the file `GroupMoneyDemo.java`:

```java
import java.math.BigDecimal;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.stream.Collectors;

public class GroupMoneyDemo {
    record Posting(String team, BigDecimal amount) {}

    public static void main(String[] args) {
        List<Posting> transactions = List.of(
                new Posting("Ops", new BigDecimal("1.10")),
                new Posting("Ops", new BigDecimal("-1.10")),
                new Posting("HR", new BigDecimal("0.00")));

        Map<String, BigDecimal> sums = transactions.stream()
                .collect(Collectors.groupingBy(
                        Posting::team,
                        TreeMap::new,
                        Collectors.reducing(
                                BigDecimal.ZERO,
                                Posting::amount,
                                BigDecimal::add)));

        System.out.println("Ops sum = " + sums.get("Ops").toPlainString());
        System.out.println("Ops equals ZERO = "
                + sums.get("Ops").equals(BigDecimal.ZERO));
        System.out.println("Ops compareTo ZERO = "
                + (sums.get("Ops").compareTo(BigDecimal.ZERO) == 0));
        System.out.println("Engineering present = "
                + sums.containsKey("Engineering"));
    }
}
```

```bash
javac -encoding UTF-8 GroupMoneyDemo.java
java GroupMoneyDemo
```

```text
Ops sum = 0.00
Ops equals ZERO = false
Ops compareTo ZERO = true
Engineering present = false
```

Explanation: `BigDecimal.equals` compares both numeric value and **scale**, so `new BigDecimal("0.00").equals(BigDecimal.ZERO)` is `false`. When only numeric equality to zero matters, use `value.compareTo(BigDecimal.ZERO) == 0`. However, **check `containsKey` first**: do not call `compareTo` on `null` when a group is absent. Input data with `null` amounts must also be handled according to business policy before summing.

Do not use `0.00` as a substitute for "no group": an amount of zero is a meaningful value, whereas an absent group is a distinct presence state.

## 8. When a report must display groups that have no data yet

Many dashboards must always display all departments, provinces, or transaction types even when zero records occurred. The expected group set may come from a separate catalog, differing from the groups observed in actual data.

If `0` must be displayed for groups with no activity, preserve the actual presence state:

```java
List<String> expectedGroups = List.of("A", "B", "C", "D");

for (String key : expectedGroups) {
    boolean presentInData = totals.containsKey(key);
    int displayTotal = totals.getOrDefault(key, 0);
    String status = presentInData ? "PRESENT" : "NO_DATA";
    System.out.println(key + ": " + displayTotal + " (" + status + ")");
}
```

This snippet is **illustrative code** inside a method that already has `totals` as in Section 2; `List.of` requires Java 9+. Do not call `putIfAbsent("D", 0)` on the original `Map` before checking, because `D` would then look like a group genuinely produced by the Stream.

If your architecture calls for a DTO per report row, store them separately:

```java
record GroupRow(String key, boolean observed, long itemCount, long sum) {}
```

`record` syntax requires Java 16+ and here only illustrates a data model. The three fields `observed`, `itemCount`, and `sum` express things better than a single `sum`. When distinguishing "no data yet" from "had transactions with net balance 0," this is the data that must be stored or computed before formatting output.

### Which structure should you choose?

| Need | Suggested approach |
| --- | --- |
| Only compute sums for groups with records | `groupingBy(..., summingInt(...))` |
| Check whether a group exists | `containsKey(key)` before reading sum |
| Show 0 on UI when group is missing while still knowing it is missing | `containsKey` + `getOrDefault(key, 0)`, keeping both facts |
| Know how many records actually contributed to the sum | `summarizingInt` or paired `counting` |
| Keep original group even if all records are filtered out | `groupingBy(..., filtering(...))` on Java 9+ |
| Know whether original group had zero matching records | Also collect `counting` on the filtered elements |
| Display a full fixed catalog | Combine expected group catalog with `Map`, storing a presence flag |
| Sum monetary amounts accurately | `BigDecimal` + `reducing`; check zero with `compareTo` |

## 9. Common mistakes

1. **Checking only `sum == 0`.** A `0` result could be a present group, a group with zero matching items, or a fallback for an absent group. Separate presence flag, count, and sum.
2. **Using `getOrDefault(key, 0)` to conclude a group exists.** This method intentionally supplies a default when a key is absent; it gives no presence state. Use `containsKey`.
3. **Forgetting `filter` placement.** `stream.filter` can wipe out groups before `groupingBy`; downstream `Collectors.filtering` (Java 9+) can retain keys and return sum 0.
4. **Treating `partitioningBy` like ordinary two-group `groupingBy`.** `partitioningBy` always creates both Boolean keys, even on an empty Stream. To know "were there real elements," check `count`.
5. **Conflating "no records" with "net sum 0."** A group with offsetting credits and debits sums to 0 yet still had activity; include `count` or appropriate business metrics.
6. **Pre-populating all keys with `0` before measuring existence.** Once `put`/`putIfAbsent` inserts expected keys, "appeared in source data" is obscured. Keep the original `Map` untouched or store a separate source flag.
7. **Assuming every `Map.get(key) == null` means missing key.** Some `Map`s allow `null` values. Check `containsKey` when mapping existence matters.
8. **Ignoring null/overflow/units.** Summing can fail when a mapper unboxes `null`, overflows `int`/`long`, or mixes units. A `0` is meaningful only when data and arithmetic are valid.
9. **Reading group results from an already-consumed Stream.** `collect` is a terminal operation; to build a sum `Map` and a count `Map` from the same `Collection`, call `list.stream()` fresh each time instead of reusing one `Stream` object.
10. **Fetching an absent group and unboxing to `int`.** `int total = totals.get("missing")` throws `NullPointerException` when unboxing `null`. Distinguish missing keys with `containsKey` or handle defaults intentionally.

## 10. Check-your-understanding exercises

**Question 1.** Given `[("A", 5), ("A", -5)]`, does `groupingBy` with `summingInt` contain key `"A"`? What is the sum?  
**Answer:** Key `"A"` is present, sum `0`. Both elements were placed into the group.

**Question 2.** The sum `Map` lacks key `"B"`. `getOrDefault("B", 0)` returns `0`. Can we conclude B had source data?  
**Answer:** No. `0` is the default when the key is missing; `containsKey("B")` is required.

**Question 3.** A Stream has 3 records in group X, all removed by `filter` before `groupingBy`. Is group X in the sum `Map`?  
**Answer:** No, if zero X records reach `groupingBy`.

**Question 4.** Still with 3 X records, downstream `Collectors.filtering` is used inside `groupingBy`, and none pass the filter. What is X's sum and what else should be checked?  
**Answer:** Group X still has a mapping, typically with sum `0` under `summingInt`. Collect `counting` on filtered elements too to confirm `count=0`; `Collectors.filtering` is available since Java 9.

**Question 5.** Which Boolean keys does `partitioningBy` on an empty Stream contain?  
**Answer:** Both `true` and `false`; element existence cannot be inferred from `containsKey` alone.

**Question 6.** A group's monetary sum is `BigDecimal("0.00")`: why might `equals(BigDecimal.ZERO)` be wrong?  
**Answer:** `equals` checks scale as well; use `compareTo(BigDecimal.ZERO) == 0` for numeric comparison, after verifying the group actually exists.

## 11. Summary

**The key set and sum values must be read separately.** With standard `groupingBy`, an absent key indicates no group was formed from data reaching the collector. A present key with sum `0` indicates a group was created whose computed sum is 0; that group may have offsetting values or zero items passing a downstream filter.

A correct report needing this distinction should capture at least `groupPresent` and `sum`; if transaction count or filter results matter, capture `itemCount` as well. Returning a bare `0` cannot distinguish these three states.

### Official Java API documentation

- [Collectors — `groupingBy`, `summingInt`, `summarizingInt`, `counting`, `filtering`, and `partitioningBy`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Collectors.html): contracts and differences among collectors.
- [Map — `containsKey`, `get`, `getOrDefault`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Map.html): mapping existence and default handling.
- [IntSummaryStatistics](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/IntSummaryStatistics.html): `getCount` and `getSum`.
- [BigDecimal](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/math/BigDecimal.html): comparing `equals` and `compareTo`.
