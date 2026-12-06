# Filtering, Grouping, and Aggregating Results with a Loop and Then with Streams

## 1. Practice Objectives

In the **DATA_PROCESSING** module, a data processing pipeline typically progresses through normalization, filtering, transformation, grouping, joining, and aggregation. In Java, these steps can be implemented with **loops over Collections** or the **Stream API**. Both approaches can produce the same business result, while differing in expression, state management, and step-by-step observability.

This practice exercise in the **Integrated Practice** chapter requires building a small yet meaningful pipeline:

1. Read sales line items.
2. Validate types and data constraints.
3. Filter lines belonging to paid orders (`PAID`).
4. Compute gross amount, discount, and net revenue for each line.
5. **Group by region and product category**.
6. Aggregate line count, product units, gross revenue, discount, and net revenue for each group.
7. Implement it **first using `for` and `Map.merge`**, and **second using `stream().filter(...).collect(...)`**.
8. Compare both results against an independent hand-calculated answer.

Learners will also distinguish `count(line)` from `countDistinct(order_id)`, handle empty and invalid data, and understand when this approach must be adapted for batch, streaming, or distributed execution.

**Expected result:** both versions return the exact same `Map<GroupKey, Summary>`. Comparing all keys and measures catches bugs that checking only a single grand total misses.

## 2. Defining Business Rules Before Writing Code

Assume the sales system stores **each record as one product line within an order**. Each line has `line_id`, `order_id`, region, product category, order status, quantity, unit price, and a **line-level** discount.

| Component | Rule |
|---|---|
| Input grain | One product line in an order; `line_id` is unique within the fixture |
| Selection condition | Include only lines with `status == PAID` |
| Monetary unit | Whole VND stored as `long`; no currency conversion |
| `grossVnd` | `quantity × unitPriceVnd` |
| `netVnd` | `grossVnd − lineDiscountVnd` |
| Group key | Pair `(region, category)` |
| `lineCount` | Number of valid lines in the group |
| `units` | Total product quantity in the group |
| `grossVnd`, `discountVnd`, `netVnd` | Sum of the respective values across all valid lines in the group |
| Invalid data | Reject with a specific message; do not silently include in reports |
| Missing-group data | Do not emit zero-total groups when there are no valid lines, unless reporting rules specify otherwise |

Under these rules, **order status is assumed to be accurately attached to each line**. A real system often joins an orders table with an order-lines table before filtering by status; when doing so, verify keys and cardinality so line items are not duplicated.

The dataset uses a fixed line-level discount, **with no taxes, shipping fees, or refunds**. If the business uses order-level discounts, the discount allocation formula and grain must be defined separately before aggregating by category.

### Why Choose `long`?

The dataset uses whole VND with small values, so `long` provides exact addition without `double` rounding errors. We use `Math.multiplyExact`, `Math.addExact`, and `Math.subtractExact` to detect overflow rather than returning wrapped results. If exchange rates, fractional currency, or complex rounding rules are involved, use `BigDecimal` with precision and rounding mode defined by the business contract.

## 3. Small Dataset and Hand-Calculated Answers

### 3.1. Input Data

Assume two regions `HCM` (Ho Chi Minh City) and `HN` (Hanoi), and two categories `BOOK` and `TECH`. The following table has **9 lines**, of which 7 belong to `PAID` orders:

| Line | Order | Region | Category | Status | Quantity | Unit price (VND) | Line discount (VND) |
|---|---|---|---|---|---:|---:|---:|
| L1 | O1 | HCM | BOOK | PAID | 2 | 10.000 | 0 |
| L2 | O1 | HCM | TECH | PAID | 1 | 30.000 | 5.000 |
| L3 | O2 | HCM | BOOK | PAID | 3 | 10.000 | 3.000 |
| L4 | O3 | HN | BOOK | PAID | 1 | 10.000 | 0 |
| L5 | O3 | HN | TECH | PAID | 2 | 30.000 | 10.000 |
| L6 | O4 | HN | BOOK | CANCELLED | 5 | 10.000 | 0 |
| L7 | O5 | HCM | TECH | PAID | 1 | 30.000 | 0 |
| L8 | O6 | HN | BOOK | PAID | 2 | 10.000 | 2.000 |
| L9 | O7 | HCM | BOOK | PENDING | 1 | 20.000 | 0 |

Intentionally, **O1 and O3 have two lines each** so learners do not confuse line count with order count; **L6 and L9** verify the filtering step. Lines sharing a category but differing in region and discount help distinguish grouping, pricing, and filtering bugs.

### 3.2. Line-by-Line Hand Calculation

Compute `gross = quantity × unitPrice` and `net = gross − discount` for each line:

| Line | Gross (VND) | Discount (VND) | Net (VND) | Handling |
|---|---:|---:|---:|---|
| L1 | 20.000 | 0 | **20.000** | Keep |
| L2 | 30.000 | 5.000 | **25.000** | Keep |
| L3 | 30.000 | 3.000 | **27.000** | Keep |
| L4 | 10.000 | 0 | **10.000** | Keep |
| L5 | 60.000 | 10.000 | **50.000** | Keep |
| L6 | 50.000 | 0 | 50.000 | Drop: `CANCELLED` |
| L7 | 30.000 | 0 | **30.000** | Keep |
| L8 | 20.000 | 2.000 | **18.000** | Keep |
| L9 | 20.000 | 0 | 20.000 | Drop: `PENDING` |

Looking at line L3: `gross = 3 × 10.000 = 30.000` and `net = 30.000 − 3.000 = 27.000 VND`. L6 and L9 must not appear in any result group, even though their arithmetic values are valid.

### 3.3. Aggregation by Region and Category

| Group key | Valid lines | Lines | Units | Gross (VND) | Discount (VND) | Net (VND) |
|---|---|---:|---:|---:|---:|---:|
| HCM / BOOK | L1, L3 | 2 | 5 | 50.000 | 3.000 | **47.000** |
| HCM / TECH | L2, L7 | 2 | 2 | 60.000 | 5.000 | **55.000** |
| HN / BOOK | L4, L8 | 2 | 3 | 30.000 | 2.000 | **28.000** |
| HN / TECH | L5 | 1 | 2 | 60.000 | 10.000 | **50.000** |
| **Total** | **7 lines** | **7** | **12** | **200.000** | **20.000** | **180.000** |

From the table:

- Total HCM revenue: `47.000 + 55.000 = 102.000 VND`.
- Total HN revenue: `28.000 + 50.000 = 78.000 VND`.
- Sum of all groups: `102.000 + 78.000 = 180.000 VND`.
- Total net revenue also equals `200.000 − 20.000 = 180.000 VND`.
- There are **7 PAID lines**, but only **5 distinct PAID orders**: O1, O2, O3, O5, O6.

This is the **oracle**: expected values calculated upfront and independently of both implementations. Never generate expected values by running the loop version and treating it as the sole oracle for the Stream version, because if the loop has a bug, both could fail the same way.

## 4. Approach 1: `for` Loop and `Map.merge`

Basic approach:

1. Create an empty `Map<GroupKey, Summary>`.
2. Iterate through each line in order.
3. If the status is not `PAID`, `continue`.
4. Build the group key from `region` and `category`.
5. Compute the summary for the current line alone.
6. Add that summary to an existing group or insert a new group.
7. Return the resulting map.

Pseudocode:

```text
result = empty map
for each line in input:
    if line.status != PAID:
        continue
    key = (line.region, line.category)
    current = (1, line.quantity, gross(line), discount(line), net(line))
    result[key] = sum(result.getOrDefault(key, ZERO), current)
return result
```

This style makes it easy to set per-line breakpoints, print variable states, spot misplaced groups, and control error branches explicitly.

**Loop invariant:** after scanning `k` input lines, each `result[key]` must equal the sum of `PAID` lines with that key among the **`k` lines scanned so far**. This provides the basis for reasoning about the loop's correctness.

`Map.merge(key, value, Summary::plus)` means: if the key is absent, store `value`; if present, combine the old `Summary` with `value`. With an immutable `Summary`, each merge produces a new total object that is easy to read and verify.

## 5. Approach 2: Stream API with `filter` and `groupingBy`

The same rules can be expressed as a declarative pipeline:

```java
return lines.stream()
    .filter(line -> line.status() == Status.PAID)
    .collect(Collectors.groupingBy(
        line -> new GroupKey(line.region(), line.category()),
        Collectors.reducing(
            Summary.ZERO,
            Summary::from,
            Summary::plus)));
```

Reading left to right:

- `stream()` creates a stream of elements from the list; it **does not create asynchronous execution**.
- `filter(...)` allows only lines belonging to `PAID` orders to proceed.
- `groupingBy(classifier, downstream)` computes the `(region, category)` key for each line.
- `reducing(identity, mapper, op)` converts each line into a `Summary` and combines it with other summaries in the same group.
- `collect(...)` is the terminal operation that triggers stream traversal and produces the result map.

Stream grouping still requires internal state to store groups; the Stream API does not eliminate the memory cost of the `Map`. Calling `stream()` also **does not automatically make code faster** than a loop; measure with a representative workload and verify results.

### Comparing Equivalent Steps

| Intent | Loop | Stream API |
|---|---|---|
| Iterate records | `for (SaleLine line : lines)` | `lines.stream()` |
| Filter | `if (...) continue;` | `filter(...)` |
| Create group key | `new GroupKey(region, category)` | `classifier` function of `groupingBy` |
| Transform line | `Summary.from(line)` | `mapper` function inside `reducing` |
| Accumulate | `Map.merge(..., Summary::plus)` | `Collectors.reducing(..., Summary::plus)` |
| Return result | Populated `Map` | `Map` returned by `collect(...)` |

Both must use the **exact same definitions** of `GroupKey` and `Summary`. Changing a formula or predicate between the two implementations invalidates the comparison.

## 6. Complete Java 17 Code: Two Implementations and Verification

The following self-contained program can be placed in `LoopVsStreamPractice.java` and run with Java 17. It includes input data, validation, both aggregation functions, the expected map, and verification checks. Everything is in one block so learners can easily copy and experiment with it.

```java
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.stream.Collectors;

public class LoopVsStreamPractice {
    enum Status { PAID, CANCELLED, PENDING }
    enum Region { HCM, HN }
    enum Category { BOOK, TECH }

    record SaleLine(
            String lineId,
            String orderId,
            Region region,
            Category category,
            Status status,
            int quantity,
            long unitPriceVnd,
            long lineDiscountVnd) {

        void validate() {
            if (lineId == null || lineId.isBlank()
                    || orderId == null || orderId.isBlank()) {
                throw new IllegalArgumentException("Missing line/order ID");
            }
            Objects.requireNonNull(region, "region");
            Objects.requireNonNull(category, "category");
            Objects.requireNonNull(status, "status");
            if (quantity <= 0 || unitPriceVnd < 0 || lineDiscountVnd < 0) {
                throw new IllegalArgumentException(
                        "Invalid quantity, price or discount: " + lineId);
            }
            long gross = Math.multiplyExact((long) quantity, unitPriceVnd);
            if (lineDiscountVnd > gross) {
                throw new IllegalArgumentException(
                        "Discount exceeds gross: " + lineId);
            }
        }
    }

    record GroupKey(Region region, Category category) {}

    record Summary(
            long lineCount,
            long units,
            long grossVnd,
            long discountVnd,
            long netVnd) {

        static final Summary ZERO = new Summary(0, 0, 0, 0, 0);

        static Summary from(SaleLine line) {
            long gross = Math.multiplyExact(
                    (long) line.quantity(), line.unitPriceVnd());
            long net = Math.subtractExact(
                    gross, line.lineDiscountVnd());
            return new Summary(
                    1, line.quantity(), gross,
                    line.lineDiscountVnd(), net);
        }

        Summary plus(Summary other) {
            return new Summary(
                    Math.addExact(lineCount, other.lineCount),
                    Math.addExact(units, other.units),
                    Math.addExact(grossVnd, other.grossVnd),
                    Math.addExact(discountVnd, other.discountVnd),
                    Math.addExact(netVnd, other.netVnd));
        }
    }

    static void validateInput(List<SaleLine> lines) {
        Objects.requireNonNull(lines, "lines");
        Set<String> seenLineIds = new HashSet<>();
        for (SaleLine line : lines) {
            Objects.requireNonNull(line, "line");
            line.validate();
            if (!seenLineIds.add(line.lineId())) {
                throw new IllegalArgumentException(
                        "Duplicate line ID: " + line.lineId());
            }
        }
    }

    // Version 1: loop, updating the result map step by step.
    static Map<GroupKey, Summary> aggregateWithLoop(
            List<SaleLine> lines) {
        validateInput(lines);

        Map<GroupKey, Summary> result = new HashMap<>();
        for (SaleLine line : lines) {
            if (line.status() != Status.PAID) {
                continue;
            }

            GroupKey key = new GroupKey(line.region(), line.category());
            Summary lineSummary = Summary.from(line);
            result.merge(key, lineSummary, Summary::plus);
        }
        return result;
    }

    // Version 2: Stream API with the same filter and reduction.
    static Map<GroupKey, Summary> aggregateWithStream(
            List<SaleLine> lines) {
        validateInput(lines);

        return lines.stream()
                .filter(line -> line.status() == Status.PAID)
                .collect(Collectors.groupingBy(
                        line -> new GroupKey(line.region(), line.category()),
                        Collectors.reducing(
                                Summary.ZERO,
                                Summary::from,
                                Summary::plus)));
    }

    static List<SaleLine> fixture() {
        return List.of(
                new SaleLine("L1", "O1", Region.HCM, Category.BOOK,
                        Status.PAID, 2, 10_000, 0),
                new SaleLine("L2", "O1", Region.HCM, Category.TECH,
                        Status.PAID, 1, 30_000, 5_000),
                new SaleLine("L3", "O2", Region.HCM, Category.BOOK,
                        Status.PAID, 3, 10_000, 3_000),
                new SaleLine("L4", "O3", Region.HN, Category.BOOK,
                        Status.PAID, 1, 10_000, 0),
                new SaleLine("L5", "O3", Region.HN, Category.TECH,
                        Status.PAID, 2, 30_000, 10_000),
                new SaleLine("L6", "O4", Region.HN, Category.BOOK,
                        Status.CANCELLED, 5, 10_000, 0),
                new SaleLine("L7", "O5", Region.HCM, Category.TECH,
                        Status.PAID, 1, 30_000, 0),
                new SaleLine("L8", "O6", Region.HN, Category.BOOK,
                        Status.PAID, 2, 10_000, 2_000),
                new SaleLine("L9", "O7", Region.HCM, Category.BOOK,
                        Status.PENDING, 1, 20_000, 0));
    }

    static void check(boolean condition, String detail) {
        if (!condition) {
            throw new AssertionError(detail);
        }
    }

    public static void main(String[] args) {
        List<SaleLine> lines = fixture();

        Map<GroupKey, Summary> expected = Map.of(
                new GroupKey(Region.HCM, Category.BOOK),
                new Summary(2, 5, 50_000, 3_000, 47_000),

                new GroupKey(Region.HCM, Category.TECH),
                new Summary(2, 2, 60_000, 5_000, 55_000),

                new GroupKey(Region.HN, Category.BOOK),
                new Summary(2, 3, 30_000, 2_000, 28_000),

                new GroupKey(Region.HN, Category.TECH),
                new Summary(1, 2, 60_000, 10_000, 50_000));

        Map<GroupKey, Summary> loop = aggregateWithLoop(lines);
        Map<GroupKey, Summary> stream = aggregateWithStream(lines);

        // 1) Verify each version against the independent oracle.
        check(loop.equals(expected),
                "Loop result mismatch; actual=" + loop);
        check(stream.equals(expected),
                "Stream result mismatch; actual=" + stream);

        // 2) Both implementations must produce the same Map.
        check(loop.equals(stream), "Loop and Stream disagree");

        // 3) Verify grand total across all groups.
        Summary all = loop.values().stream()
                .reduce(Summary.ZERO, Summary::plus);
        check(all.equals(new Summary(
                        7, 12, 200_000, 20_000, 180_000)),
                "Wrong grand total: " + all);

        // 4) Count DISTINCT order_id at order grain, not line grain.
        long paidOrders = lines.stream()
                .filter(line -> line.status() == Status.PAID)
                .map(SaleLine::orderId)
                .distinct()
                .count();
        check(paidOrders == 5, "Expected 5 paid orders");

        // 5) Empty input returns an empty Map.
        check(aggregateWithLoop(List.of()).isEmpty(),
                "Loop empty-input behavior mismatch");
        check(aggregateWithStream(List.of()).isEmpty(),
                "Stream empty-input behavior mismatch");

        // 6) Input containing only CANCELLED creates no groups.
        List<SaleLine> excluded = List.of(
                new SaleLine("LX", "OX", Region.HN, Category.TECH,
                        Status.CANCELLED, 1, 10_000, 0));
        check(aggregateWithLoop(excluded).isEmpty(),
                "Loop must exclude cancelled");
        check(aggregateWithStream(excluded).isEmpty(),
                "Stream must exclude cancelled");

        System.out.println("PASS: loop and stream match hand-calculated oracle");
        System.out.println("Groups: " + loop);
        System.out.println("Grand total: " + all);
        System.out.println("Distinct paid orders: " + paidOrders);
    }
}
```

### Reference Run Commands

If you save the class in `LoopVsStreamPractice.java` in an environment with JDK 17 or higher:

```bash
javac LoopVsStreamPractice.java
java LoopVsStreamPractice
```

Key verification output:

```text
PASS: loop and stream match hand-calculated oracle
Grand total: Summary[lineCount=7, units=12, grossVnd=200000,
                      discountVnd=20000, netVnd=180000]
Distinct paid orders: 5
```

The `Groups` line and the order of key pairs may vary because `HashMap` / the map created by `groupingBy` **does not guarantee iteration order**. When testing, compare with `Map.equals(...)` rather than comparing `toString()` strings or relying on console print order. The illustrative output lines above are not logs from an actual run of the lesson.

## 7. Detailed Explanation of Choices in the Code

### 7.1. Why Use a `record` for the Group Key?

`GroupKey(Region region, Category category)` is a `record`. Java automatically generates `equals` and `hashCode` based on both components, making it suitable as a `Map` key.

Do not arbitrarily concatenate strings such as `region + "_" + category` when components may contain the delimiter or if you later expand grouping by date. A strongly typed key lets the compiler and reviewers catch accidental field swaps.

### 7.2. Why Is `Summary` Immutable?

`Summary` is also a `record`; `plus` returns a new summary. This ensures:

- Both implementations share the exact same addition operation, reducing the risk of logic divergence.
- No shared total object can be mutated unintentionally.
- The reduction has an identity element `ZERO` with all fields set to 0.
- Associativity of integer addition (without overflow) is easy to verify.

In high-throughput performance-critical applications, creating many `Summary` objects may incur more allocation than a mutable accumulator inside a loop. When optimizing, test results and benchmark; never trade correctness semantics just to reduce object allocations.

### 7.3. Why Does Validation Run Before Filtering?

Data must satisfy the contract for ID, region, category, quantity, and discount. A `CANCELLED` record with an invalid monetary field is still source data that must be caught under data-quality policies: if validation runs only after filtering, errors in excluded records go undetected.

This exercise specifies **rejecting the entire batch if any record is invalid**. A production pipeline may choose another approach (quarantining individual records while still computing the valid portion), but it must be explicitly specified and implemented identically in both versions. Calling `validateInput` before aggregation lets the grouping step focus purely on validated logic.

### 7.4. Why Not Count Orders Using `lineCount`?

Because one order can contain multiple lines:

- O1 has L1 and L2; O3 has L4 and L5.
- Total `lineCount` is 7, yet there are only 5 distinct `order_id` values.
- If you later group by `category`, the same O1 can appear in both BOOK and TECH. Summing per-group `countDistinct(order_id)` can exceed the overall order count.

Define the **grain of each metric** before computing it. `lineCount` is at line grain; `paidOrders` is at order grain.

### 7.5. Why Is Comparing Both Outputs Against Each Other Insufficient?

If the same bug is copied into both implementations, `loop.equals(stream)` still returns true. Each implementation must be compared against the **hand-calculated oracle**. Asserting all of `grossVnd`, `discountVnd`, `units`, `lineCount`, and `netVnd` also catches cases where compensating addition/subtraction bugs leave `net` matching expected.

## 8. Common Mistakes and How to Catch Them Yourself

| Mistake | How the result breaks | Check to include |
|---|---|---|
| Forgetting to filter `status` | L6/L9 are added into totals | Valid line count must equal 7 |
| Writing `status != CANCELLED` | `PENDING` L9 still gets counted | Compare HCM/BOOK against 47.000 |
| Using `quantity + unitPrice` instead of multiplication | Wrong gross | Per-line and per-group assertions |
| Forgetting to subtract discount | Net rises from 180.000 to 200.000 | Check gross, discount, and net |
| Grouping only by `category` | Merges HCM and HN | Verify all 4 group keys |
| Using `orderId` as key | Splits groups per order | Compare key set against oracle |
| Using `count(*)` as order count | Reports 7 orders instead of 5 | Verify `distinct(orderId)` |
| Ignoring duplicate line IDs | Replay can double-count | Validation and dedup/idempotency policy |
| Mutating a shared total across groups | One group's total leaks into another | Immutable `Summary`, test all 4 groups |
| Using `double` for money | Rounding drift in large aggregations | Use integer currency / `BigDecimal` per contract |
| Printing a Map and asserting string order | Test depends on HashMap order | Use `Map.equals` or sort before displaying |
| Using `parallelStream` to mutate a regular `HashMap` | Race conditions and unstable results | Proper collector or explicit partitioning/synchronization |

When debugging, inspect **the lines passing the filter**, **the generated keys**, and **each group's line count** before looking at monetary totals. Looking only at a single grand total makes it hard to tell whether the bug is in the filter, classifier, or reducer.

## 9. Extending the Exercise Step by Step

### 9.1. Exercise A: Add Regional Totals

From either implementation's `Map<GroupKey, Summary>`, compute total `netVnd` by region regardless of category:

- HCM must equal `47.000 + 55.000 = 102.000`.
- HN must equal `28.000 + 50.000 = 78.000`.
- Sum across both regions must equal `180.000`.

One way to write this with a loop:

```java
Map<Region, Long> netByRegion = new HashMap<>();
for (Map.Entry<GroupKey, Summary> entry : loop.entrySet()) {
    netByRegion.merge(
            entry.getKey().region(),
            entry.getValue().netVnd(),
            Math::addExact);
}
```

And the Stream version from the grouped result:

```java
Map<Region, Long> netByRegionStream = stream.entrySet().stream()
        .collect(Collectors.groupingBy(
                entry -> entry.getKey().region(),
                Collectors.summingLong(
                        entry -> entry.getValue().netVnd())));
```

Both should return the same map `{HCM=102000, HN=78000}`. `Collectors.summingLong` uses regular `long` addition and **does not automatically detect overflow**; if the business requires overflow safety, use a reducer with `Math.addExact` or a numeric type matching the contract.

### 9.2. Exercise B: Add a Line-Value Threshold

New requirement: count only `PAID` lines with `netVnd >= 20.000`.

From the hand-calculated table, the new valid lines are `L1` (20.000), `L2` (25.000), `L3` (27.000), `L5` (50.000), and `L7` (30.000). `L4` (10.000) and `L8` (18.000) are excluded by the threshold; L6/L9 were already invalid by status.

Result:

| Group | Lines | Net VND |
|---|---:|---:|
| HCM / BOOK | 2 | 47.000 |
| HCM / TECH | 2 | 55.000 |
| HN / TECH | 1 | 50.000 |
| **Total** | **5** | **152.000** |

**Note:** The `HN / BOOK` group disappears because no line meets the threshold. If a report requires emitting empty groups with 0 VND, populate those groups in an extra step from a canonical group list. Do not expect `groupingBy` to generate keys for groups with no input.

### 9.3. Exercise C: Handling Duplicate and Invalid Inputs

Try adding a second `L2` record with the same `lineId` and calling both aggregation functions. Under the example's contract, `validateInput` detects the duplicate ID and throws `IllegalArgumentException`, rather than silently adding another 25.000 VND.

For streaming systems with retries, distinguish:

- **Redelivery of the same event:** must be counted only once if the contract requires deduplication.
- **A new update for the same entity:** may require upsert/retraction by version.
- **Two valid lines with different IDs and the same values:** both must be counted; never deduplicate by monetary amount.

The `HashSet` in this example checks duplicates **within a single batch**. Deduplicating across batches or restarts requires durable state, ID scoping, and an appropriate state expiration policy.

### 9.4. Exercise D: Changing the Group Key

Try grouping by `(region, category, businessDate)` if the source includes a business date. For events near day boundaries, specify the time zone and whether grouping uses **event time** or **processing time**. Changing the group key can sharply increase cardinality; check memory and group counts before running on large datasets.

## 10. From a Small Example to Batch, Streaming, and Distributed Processing

This practice runs over an in-memory `List` in a single JVM. When moving to real workloads, the semantics of **filter → group → aggregate** remain the same, while resource, time, and state management change.

### 10.1. Batch

A batch job may read millions of lines. Holding the entire dataset in a `List` and calling `groupingBy` keeps both the list and the result map in memory. With high group cardinality or wide rows, heap and GC easily become bottlenecks.

- Read via chunks/iterators and update partial totals while keeping addition and the key set correct.
- If data exceeds memory, use external aggregation, a database/engine supporting spill, or partitioning.
- When merging results across chunks, sum only `Summary` objects sharing the same key without reprocessing duplicate lines.
- Retain `input_count`, `valid_count`, `invalid_count`, `group_count`, total revenue, and transform version for reconciliation.

### 10.2. Streaming

Streaming receives events one by one instead of having a complete `List` upfront. Each valid event updates its group's state:

```text
New event
  -> validate
  -> filter status=PAID
  -> key=(region,category)
  -> update Summary for key in state store
  -> emit updated result / output per policy
```

However, if a record can be updated or cancelled after being counted as `PAID`, you cannot simply keep adding `Summary.from(event)`. You must know event semantics: append-only, changelog, upsert, or retraction. For hourly/daily windows, maintain `windowId`/event time, watermarks, and late-event policies. When a sink rewrites results after a retry, idempotency is required to prevent double-counting.

### 10.3. Distributed Processing

In distributed execution, workers can compute partial summaries for each `GroupKey` and then merge via `Summary::plus`. Field-wise integer addition is associative when overflow does not occur, so subtotals from **non-overlapping** partitions can be merged safely.

However:

- If a `GroupKey` appears very frequently (hot key), a single worker or shuffle partition may bottleneck. Consider local pre-aggregation or salting with a final merge where appropriate.
- If the metric is `average`, merge `(sum, count)` before dividing—never average local averages.
- If `countDistinct(order_id)` is needed, do not sum distinct counts from partitions that might share IDs; use ID sets, an exact mergeable structure, or a distinct algorithm with declared accuracy.
- `parallelStream()` does not guarantee speedup: fork/join and combiner overhead can outweigh gains on small fixtures; never perform side effects on an unsynchronized `HashMap` from multiple threads.

### 10.4. Backpressure and Failures

Suppose upstream transforms 30,000 lines/s while the downstream sink accepts only 10,000 updates/s. Even if `filter`/`groupBy` are very fast, downstream queues will grow unbounded without bounded queues/backpressure or appropriate batching/accumulation.

When testing at large scale, measure `input_rate`, `output_rate`, queue/lag, p95/p99 latency, heap/GC, state group count, and errors simultaneously. Performance matters only when results still match the contract and reconciliation figures.

## 11. Practice Completion Criteria

Verify your work against this checklist:

- [ ] Accurately describe data grain, filter predicate, and monetary unit.
- [ ] Hand-calculate every line and all 4 groups, reconciling the 180.000 VND total.
- [ ] Loop function filters `PAID` and accumulates with `Map.merge` by `GroupKey`.
- [ ] Stream function uses the same `filter`, `groupingBy`, and `reducing`.
- [ ] Both functions match **on every key and every metric**, not just the grand total.
- [ ] Correctly count 7 PAID lines, 12 units, and 5 distinct PAID orders.
- [ ] Test empty input and all-excluded inputs without emitting phantom groups.
- [ ] Validation catches missing IDs, negative numbers, discount exceeding gross, and duplicate `lineId`.
- [ ] Recognize that `Map` element iteration order is not part of the result contract.
- [ ] Explain what must be added when moving to batch, streaming, or distributed execution.

**Remember:** writing aggregations with a `for` loop or the Stream API both start from **a single business definition**. A loop makes accumulation state explicit; Streams make chained transformations clear. Both are trustworthy only when inputs are validated, group keys and grain are right, arithmetic is safe, and outputs are reconciled against an independent oracle.
