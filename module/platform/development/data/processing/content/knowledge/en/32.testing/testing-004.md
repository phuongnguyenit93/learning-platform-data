# Testing Aggregations with Small Hand-Calculated Datasets

## 1. Why Do We Need a Small Dataset with an Independent Answer?

In the **DATA_PROCESSING** module, a pipeline may read data, normalize, filter, transform, join, group, and aggregate using Java Collections, the Stream API, or batch/streaming systems. The final output often shrinks to just a few numbers such as total revenue, order count, or error rate. A join that duplicates rows or a filter placed at the wrong step can still return *plausible-looking* numbers while the totals are wrong.

**Testing aggregations with small hand-calculated datasets** is a way to verify the entire path from input to aggregation using a record set small enough for a human to calculate by hand, yet rich enough to expose real bugs. “Aggregation” in this lesson covers `sum`, `count`, `count distinct`, `average`, `groupingBy`, and group/window computations.

A good test suite has two separate parts:

1. **Test oracle:** manual calculations and business rules locked down *before* running the code.
2. **Actual program output:** pipeline output compared against the oracle with explicit assertions covering group keys, group counts, totals, and edge cases.

Never generate “expected” values by running the very code under test: if both share the same flawed assumption, the test will still pass.

### Learning Objectives

After this lesson, learners can:

- Design small fixtures covering filtering, joining, grouping, sums, count distinct, and ratios.
- Build hand-calculated result tables at both the record and group levels.
- Write Java tests for Collections/Stream API pipelines and distinguish arithmetic bugs from semantic bugs.
- Extend the oracle to batch, streaming, late data, duplicates, and distributed aggregation.
- Recognize the limits of small datasets and add complementary checks.

## 2. Lock Down the Business Contract Before Calculating

Consider an e-commerce system reporting **paid order** revenue by **business day**. There are two data sources:

- `orders`: each row is an order, unique key `order_id`, containing `customer_id`, `business_day`, and `status`.
- `order_lines`: each row is a product line, unique key `line_id`; one order can have multiple lines.

Assume `business_day` has already been consistently resolved under the system's designated timezone. All monetary values in this example are **integer VND**, with no tax or shipping fees; unit price is the price of **one item**, and discounts are recorded directly on the **order line**. There are no refunds, returns, or partial cancellations.

| Metric | Exact Definition |
|---|---|
| Valid order | Take only `orders.status = PAID` |
| Line gross revenue | `quantity × unit_price_vnd` |
| Line discount | `line_discount_vnd` |
| Line net revenue | `gross_vnd − line_discount_vnd` |
| Total quantity | Sum `quantity` across lines belonging to `PAID` orders |
| Total net revenue | Sum `net_vnd` across lines belonging to `PAID` orders |
| Order count | Count **distinct** `order_id` among `PAID` orders |
| Group by day | Use the order's `business_day` |
| Group by SKU | Use the line's `sku` |
| Discount rate | `SUM(line_discount_vnd) / SUM(gross_vnd)`, if denominator > 0 |

**Grain** must be stated explicitly: one row in `orders` is **one order**, one row in `order_lines` is **one line**, and a row after joining `orders × order_lines` is **one line enriched with order information**. After joining, `count(*)` counts *order lines*, not *orders*.

Defining data grain before writing tests catches the most frequent aggregation bug: summing or counting at the wrong entity level.

## 3. A Small Fixture Rich Enough to Expose Bugs

### 3.1. Orders Table

| `order_id` | `customer_id` | `business_day` | `status` |
|---|---|---|---|
| O1 | C1 | 2026-05-01 | PAID |
| O2 | C1 | 2026-05-01 | PAID |
| O3 | C2 | 2026-05-01 | CANCELLED |
| O4 | C2 | 2026-05-02 | PAID |

### 3.2. Order Lines Table

| `line_id` | `order_id` | `sku` | `quantity` | `unit_price_vnd` | `line_discount_vnd` |
|---|---|---|---:|---:|---:|
| L1 | O1 | P | 2 | 10.000 | 0 |
| L2 | O1 | Q | 1 | 5.000 | 1.000 |
| L3 | O2 | P | 1 | 10.000 | 0 |
| L4 | O3 | Q | 4 | 5.000 | 0 |
| L5 | O4 | Q | 3 | 5.000 | 3.000 |

This dataset has only 4 orders, 5 lines, 2 days, and 2 SKUs, yet intentionally includes:

- **One order with multiple lines (O1)** to catch post-join `count(*)` errors and duplicated order-level metrics.
- **Two orders on the same day (O1, O2)** to test grouping.
- **A cancelled order that has lines (O3)** to verify the filter condition.
- **Two SKUs** to test grouping keys rather than checking only one grand total.
- **Line-level discounts (L2, L5)** to test subtraction and ratio calculations.
- **Two different days** to catch wrong group keys, day boundaries, or ordering bugs.

Choose values that are easy to compute mentally yet capable of exposing bugs. Datasets with “all 1s” or “one line per order” often fail to distinguish between right and wrong implementations.

## 4. Hand-Calculate Every Row: Creating the Source of Truth

Compute `gross = quantity × unit_price` and `net = gross − discount` **before writing code**:

| Line | Order Status | Gross Calculation | Discount | Net | Included in Totals? |
|---|---|---|---:|---:|---|
| L1 | PAID | `2 × 10.000 = 20.000` | 0 | 20.000 | Yes |
| L2 | PAID | `1 × 5.000 = 5.000` | 1.000 | 4.000 | Yes |
| L3 | PAID | `1 × 10.000 = 10.000` | 0 | 10.000 | Yes |
| L4 | CANCELLED | `4 × 5.000 = 20.000` | 0 | 20.000 | **No** |
| L5 | PAID | `3 × 5.000 = 15.000` | 3.000 | 12.000 | Yes |

Hence, only lines `L1, L2, L3, L5` enter aggregation.

### 4.1. Hand-Calculated Results by Day

| Business Day | Distinct PAID Orders | PAID Lines | Quantity | Gross VND | Discount VND | Net VND |
|---|---:|---:|---:|---:|---:|---:|
| 2026-05-01 | 2 | 3 | 4 | 35.000 | 1.000 | **34.000** |
| 2026-05-02 | 1 | 1 | 3 | 15.000 | 3.000 | **12.000** |
| **Overall** | **3** | **4** | **7** | **50.000** | **4.000** | **46.000** |

Checking Day 1 in detail:

- Valid orders: `O1` and `O2`, i.e., **2 orders**, even though there are **3 lines**.
- Quantity: `2 + 1 + 1 = 4`.
- Gross: `20.000 + 5.000 + 10.000 = 35.000`.
- Discount: `0 + 1.000 + 0 = 1.000`.
- Net: `35.000 − 1.000 = 34.000`.

Day 2 has only `O4`: `3 × 5.000 − 3.000 = 12.000 VND`.

### 4.2. Hand-Calculated Results by SKU

| SKU | Valid Lines | Quantity | Gross VND | Discount VND | Net VND |
|---|---|---:|---:|---:|---:|
| P | L1, L3 | 3 | 30.000 | 0 | **30.000** |
| Q | L2, L5 | 4 | 20.000 | 4.000 | **16.000** |
| **Overall** | 4 lines | **7** | **50.000** | **4.000** | **46.000** |

Grouping by day and by SKU produce different breakdown tables, yet their grand totals must **reconcile equally**. If either side misses `L5` or includes `L4`, reconciliation fails.

### 4.3. Counts, Averages, and Ratios Need the Right Denominator

- `count(order_lines) = 4` for PAID orders, whereas `count(distinct order_id) = 3`.
- **Overall Average Order Value (AOV)**: `46.000 / 3 ≈ 15.333,33 VND/order`.
- **AOV on May 01**: `34.000 / 2 = 17.000 VND/order`.
- **AOV on May 02**: `12.000 / 1 = 12.000 VND/order`.
- **Overall discount rate**: `4.000 / 50.000 = 0,08 = 8%`.

Do not average the two daily AOVs: `(17.000 + 12.000) / 2 = 14.500`, which differs from the overall AOV `15.333,33` because each day has a different order count. Likewise, do not average Day 1's discount rate (`1.000 / 35.000 ≈ 2,86%`) and Day 2's (`3.000 / 15.000 = 20%`) to derive the overall rate; divide total numerator by total denominator.

**Primary oracle:** the numbers **34.000, 12.000, 46.000, 30.000, 16.000, 3 orders, 4 lines, 7 items, 8%** were all computed independently of the code.

## 5. Building a Java 17 Pipeline to Verify Against the Oracle

The snippet below is self-contained, using Java Collections/Stream API, `record`, and explicit assertions. It requires no JUnit to run, though in a real project each `require(...)` can be replaced with JUnit 5's `assertEquals(...)` or `assertThrows(...)`.

To keep the exercise easy to verify, VND amounts use `long` because the fixture contains integers only. If business allows fractional currency or currency conversion, a separate contract for `BigDecimal`, scale, and rounding is required.

```java
import java.time.LocalDate;
import java.util.List;
import java.util.Map;
import java.util.function.Function;
import java.util.stream.Collectors;

public class HandCalculatedAggregationTest {
    enum Status { PAID, CANCELLED }

    record Order(
            String orderId, String customerId,
            LocalDate businessDay, Status status) {}

    record OrderLine(
            String lineId, String orderId, String sku,
            int quantity, long unitPriceVnd, long lineDiscountVnd) {}

    record PaidLine(
            String orderId, LocalDate day, String sku,
            long quantity, long gross, long discount, long net) {

        Totals totals() {
            return new Totals(quantity, gross, discount, net);
        }
    }

    record Totals(long quantity, long gross, long discount, long net) {
        static final Totals ZERO = new Totals(0, 0, 0, 0);

        Totals plus(Totals other) {
            return new Totals(
                    Math.addExact(quantity, other.quantity),
                    Math.addExact(gross, other.gross),
                    Math.addExact(discount, other.discount),
                    Math.addExact(net, other.net));
        }
    }

    static void require(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    static Map<LocalDate, Totals> totalsByDay(List<PaidLine> lines) {
        return lines.stream().collect(Collectors.groupingBy(
                PaidLine::day,
                Collectors.reducing(
                        Totals.ZERO, PaidLine::totals, Totals::plus)));
    }

    static Map<String, Totals> totalsBySku(List<PaidLine> lines) {
        return lines.stream().collect(Collectors.groupingBy(
                PaidLine::sku,
                Collectors.reducing(
                        Totals.ZERO, PaidLine::totals, Totals::plus)));
    }

    public static void main(String[] args) {
        LocalDate d1 = LocalDate.of(2026, 5, 1);
        LocalDate d2 = LocalDate.of(2026, 5, 2);

        List<Order> orders = List.of(
                new Order("O1", "C1", d1, Status.PAID),
                new Order("O2", "C1", d1, Status.PAID),
                new Order("O3", "C2", d1, Status.CANCELLED),
                new Order("O4", "C2", d2, Status.PAID));

        List<OrderLine> inputLines = List.of(
                new OrderLine("L1", "O1", "P", 2, 10_000, 0),
                new OrderLine("L2", "O1", "Q", 1, 5_000, 1_000),
                new OrderLine("L3", "O2", "P", 1, 10_000, 0),
                new OrderLine("L4", "O3", "Q", 4, 5_000, 0),
                new OrderLine("L5", "O4", "Q", 3, 5_000, 3_000));

        // 1) Join on order_id. toMap rejects duplicate order_ids.
        Map<String, Order> ordersById = orders.stream()
                .collect(Collectors.toMap(
                        Order::orderId, Function.identity()));

        // 2) Validate references and value ranges before filtering.
        for (OrderLine line : inputLines) {
            require(ordersById.containsKey(line.orderId()),
                    "Orphan order line: " + line.lineId());
            require(line.quantity() > 0 && line.unitPriceVnd() >= 0,
                    "Invalid quantity/price: " + line.lineId());
            long gross = Math.multiplyExact(
                    (long) line.quantity(), line.unitPriceVnd());
            require(line.lineDiscountVnd() >= 0
                            && line.lineDiscountVnd() <= gross,
                    "Invalid discount: " + line.lineId());
        }

        // 3) Keep only PAID orders, join, and create lines with explicit measures.
        List<PaidLine> paidLines = inputLines.stream()
                .filter(line ->
                        ordersById.get(line.orderId()).status() == Status.PAID)
                .map(line -> {
                    Order order = ordersById.get(line.orderId());
                    long gross = Math.multiplyExact(
                            (long) line.quantity(), line.unitPriceVnd());
                    long net = Math.subtractExact(
                            gross, line.lineDiscountVnd());
                    return new PaidLine(
                            line.orderId(), order.businessDay(), line.sku(),
                            line.quantity(), gross, line.lineDiscountVnd(), net);
                })
                .toList();

        // 4) Totals by day and by SKU computed independently.
        Map<LocalDate, Totals> byDay = totalsByDay(paidLines);
        Map<String, Totals> bySku = totalsBySku(paidLines);

        // 5) Count PAID orders at the order grain, not the joined-line grain.
        Map<LocalDate, Long> paidOrderCounts = orders.stream()
                .filter(order -> order.status() == Status.PAID)
                .collect(Collectors.groupingBy(
                        Order::businessDay, Collectors.counting()));

        // 6) Expected values entered explicitly from the hand-calculated table.
        Map<LocalDate, Totals> expectedByDay = Map.of(
                d1, new Totals(4, 35_000, 1_000, 34_000),
                d2, new Totals(3, 15_000, 3_000, 12_000));

        Map<String, Totals> expectedBySku = Map.of(
                "P", new Totals(3, 30_000, 0, 30_000),
                "Q", new Totals(4, 20_000, 4_000, 16_000));

        require(byDay.equals(expectedByDay),
                "Day totals: expected " + expectedByDay + ", got " + byDay);
        require(bySku.equals(expectedBySku),
                "SKU totals: expected " + expectedBySku + ", got " + bySku);
        require(paidOrderCounts.equals(Map.of(d1, 2L, d2, 1L)),
                "Distinct paid orders per day mismatch");
        require(paidLines.size() == 4,
                "Expected exactly four lines from PAID orders");

        Totals allDays = byDay.values().stream()
                .reduce(Totals.ZERO, Totals::plus);
        Totals allSkus = bySku.values().stream()
                .reduce(Totals.ZERO, Totals::plus);

        Totals expectedAll = new Totals(7, 50_000, 4_000, 46_000);
        require(allDays.equals(expectedAll), "Grand total mismatch");
        require(allSkus.equals(expectedAll), "Reconciliation mismatch");

        // 8% overall discount rate: verify via integers, avoiding double.
        require(Math.multiplyExact(allDays.discount(), 100)
                        == Math.multiplyExact(allDays.gross(), 8),
                "Discount rate is not 8%");

        System.out.println("PASS: manual aggregate oracle matches pipeline");
    }
}
```

### Explaining Common Pitfalls

- `Map<orderId, Order>` models a many-to-one lookup from lines to orders. If `order_id` is duplicated, `Collectors.toMap` fails by default, catching uniqueness violations.
- Validate line references before filtering; if an `order_id` does not exist, you must not silently drop the line and treat the sum as right.
- Only lines from `PAID` orders enter `paidLines`, yet `L4` remains in the fixture to confirm the filter actually works.
- `totalsByDay` and `totalsBySku` sum a `Totals` record containing quantity, gross, discount, and net. This allows asserting **intermediate components**, avoiding cases where two bugs cancel each other out in net.
- Count orders directly from `orders` so four order lines are not mistaken for four orders. If you must run `countDistinct` on the joined set, count distinct `order_id`, not `count(*)`.
- `Math.addExact` and `Math.multiplyExact` fail on `long` overflow rather than silently wrapping to incorrect negative or positive numbers.
- Comparing `Map`s via `equals` verifies **both the group key set and values**, independent of hash map iteration order. An assertion checking only the `46.000` grand total would miss revenue accidentally shifting from one day to another.

**Fixture scope note:** all three `PAID` orders have at least one line. In real systems, a `PAID` order with zero lines must also be tested and handled per business contract; with an inner join, line-less orders could disappear from join-based counts.

## 6. Designing Tests So Bugs Cannot “Hide” in the Grand Total

### 6.1. Place Assertions at Multiple Levels

A useful test checks from small to large:

| Level | Assertion | Bug Caught |
|---|---|---|
| Transformed line | L2: `gross=5.000`, `discount=1.000`, `net=4.000` | Wrong discount formula |
| Filter condition | L4 of O3 does not appear | Cancelled orders not excluded |
| Post-join row count | Exactly 4 valid lines | Missing rows or duplicated rows |
| Entity count | Total 3 PAID orders vs. 4 PAID lines | Wrong counting grain |
| Grouped by day | `{05-01: 34.000, 05-02: 12.000}` | Wrong group key or timestamp |
| Grouped by SKU | `{P: 30.000, Q: 16.000}` | Wrong SKU mapping or filter |
| Grand total | `46.000` | Dropped or overcounted total |
| Cross-grouping check | `SUM(byDay)=SUM(bySku)` | Inconsistency between two branches |

For example, a bug that mistakenly includes `L4` while dropping another row with `net=20.000` could leave the grand total unchanged. Checking per-group values, row counts, and intermediates catches such offsetting errors.

### 6.2. Hit Exact Boundary Points

Add small targeted fixtures alongside the main fixture, each testing one hypothesis:

| Scenario | Test Input | Expected |
|---|---|---|
| No PAID orders | One `CANCELLED` order with one line | Empty sum or 0 per contract |
| Day with no data | No transactions on `2026-05-03` | No auto-generated group, or 0-group per contract |
| Single-line group | One PAID order, one line | Sum equals the line value |
| Zero discount | `gross=10.000, discount=0` | `net=10.000` |
| Discount equals gross | `gross=10.000, discount=10.000` | `net=0` |
| Discount exceeds gross | `gross=10.000, discount=11.000` | Reject data |
| Missing join key | `order_id=OX` absent from `orders` | Error/quarantine; do not drop silently |
| Duplicate order key | Two `orders` with `order_id=O1` | Uniqueness violation detected |
| Duplicate line ID | Two events/lines with the same `line_id` | Handled per idempotency policy |
| Negative numbers, overflow | Negative quantity or product exceeding `long` | Must not return wrapped-around sums |
| Division by zero | `SUM(gross)=0` | Null/undefined ratio per contract, not Infinity/NaN |
| Business day shift | Event near midnight across timezone change | Assigned to the specified day |

Tests for “no data” must specify the exact expected outcome: `Map.empty` and a group summing to `0` do not necessarily carry the same meaning. Similarly, “ratio undefined due to zero denominator” is not the same as a `0%` rate.

## 7. Testing Joins During Aggregation

This is where many simple arithmetic tests fall short.

Suppose an `order_promotions` table stores **an order-level discount**, and O1 has `order_discount_vnd=2.000`. If you join `orders` with `order_lines` and sum `order_discount_vnd` across every joined row, O1 appears twice and the order-level discount gets counted as `4.000`.

**How to prevent this:**

1. State explicitly that `order_discount_vnd` belongs to the **order** grain, while `line_discount_vnd` belongs to the **line** grain.
2. Compute order-level metrics before or after joining at the right grain; never sum an order-level attribute across multiplied line rows.
3. Write a test with an order having two lines like O1, because if every order has only one line, this bug stays hidden.
4. When joining catalog or user attribute tables, verify the lookup side is unique by key and **effective date** if using historical data (SCD Type 2 or point-in-time lookup).
5. Reconcile pre- and post-join row counts against expected cardinality: unexpected many-to-many joins usually cause totals to jump abnormally.

A test should record row counts at each stage: `orders=4`, `order_lines=5`, `paid orders=3`, `paid joined lines=4`. These numbers act as “indicator lights” for joins and filters.

## 8. Property Tests and Metamorphic Testing

Hand-calculated tables serve as concrete oracles. You can also check **general properties** without hand-calculating hundreds of datasets:

### 8.1. Aggregation Invariants

- **Permutation invariance:** shuffling input row order while keeping the same record set must produce the same group keys and sums for order-independent `sum/count`.
- **Slice reconciliation:** total net by day = total net by SKU = overall total net when they filter the same line set.
- **Partitioned summation:** splitting valid lines into two disjoint subsets, computing separate totals, and adding the results must equal processing the whole set (for non-overflowing integer addition).
- **Irrelevant data exclusion:** adding a `CANCELLED` order must not alter `PAID` revenue totals.
- **Group key isolation:** adding a `PAID` line on May 02 must affect only the May 02 group and overall totals.
- **Repeatability:** identical input, contract, and code version must yield equivalent output on reruns.

An example checking permutation invariance in Java:

```java
// Assume paidLines is List<PaidLine> from the previous example.
// List.copyOf(...) preserves the dataset while changing iteration order.
List<PaidLine> reversed = new java.util.ArrayList<>(paidLines);
java.util.Collections.reverse(reversed);

require(
    totalsByDay(reversed).equals(totalsByDay(paidLines)),
    "Aggregation depends on input order"
);
```

Note: **floating-point sums** can differ in rounding when summation order changes; thus, “exact equality” invariants must be adjusted to numeric types and allowed tolerances. Using `long` (with overflow checks) or appropriate `BigDecimal` simplifies verification.

### 8.2. No Duplication on Event Replay

In streaming, the same event can be redelivered during retries or replays. If business logic requires **each `line_id` to be counted only once**, a test should replay L2:

- Initially L2 contributes `net=4.000`.
- Replaying the same `line_id=L2` must not add another `4.000` to the total.
- If an event amends L2's value, the outcome depends on the contract: update via delta/retraction, or retain the new version and retire the old one.

This requires real state/deduplication or a keyed idempotent sink with clear policies; a pure `sum()` over a list containing two copies of L2 is **accurate for the input multiset** yet **wrong for counting unique events**.

## 9. Applying to Batch, Streaming, and Distributed Processing

The same oracle table can test multiple execution modes; the difference lies in how data arrives and when results are considered complete.

| Mode | How to Test with Small Fixture | Things to Watch |
| --- | --- | --- |
| Batch | Feed 4 orders + 5 lines in one run; compare by-day and by-SKU tables | Avoid duplicate joins, wrong filters, input-order-dependent sorts |
| Micro-batch | Split into `L1,L2` and `L3,L4,L5` across two batches; merge at right grain | Do not count the same `order_id` twice during merge |
| Streaming | Emit each event with known event time; observe windowed outputs | Watermarks, late data, replays, state lifecycle |
| Distributed | Partition lines across two workers and merge subtotals | Merge function must be associative, avoid double counting, tolerate reordering |
| Pipeline with backpressure | Emit faster than processing rate briefly | Must not drop or fabricate events under the respective delivery guarantees |

### 9.1. Testing Small Time Windows

If grouping by *event day*, include a fixture with explicit timezone timestamps. For example, in timezone `Asia/Ho_Chi_Minh`:

| Event time (UTC) | Local Date UTC+7 |
|---|---|
| `2026-04-30T16:59:59Z` | 2026-04-30 |
| `2026-04-30T17:00:00Z` | **2026-05-01** |
| `2026-05-01T16:59:59Z` | 2026-05-01 |
| `2026-05-01T17:00:00Z` | **2026-05-02** |

Two events one second apart across a day boundary must land in different day groups. For `[start, end)` windows, test events exactly at `start`, just before `end`, and exactly at `end` to guard boundary-inclusion rules.

With late-arriving data, do not demand “one final result” before the window closes according to watermark/allowed lateness policies. Tests should emit a sequence of events and specify which outputs are interim updates, retractions/corrections, or final results.

### 9.2. Testing Partitioned Merges

Valid data can be partitioned by line:

- Worker A gets `L1 + L5`: net `20.000 + 12.000 = 32.000`.
- Worker B gets `L2 + L3`: net `4.000 + 10.000 = 14.000`.
- Merge the two subtotals: `32.000 + 14.000 = 46.000`.

To check **distinct order counts**, never mechanically sum local `countDistinct` values: O1 has L1 on Worker A and L2 on Worker B. If each worker sees 2 distinct orders, summing them gives 4 instead of the right answer 3. Partition by `order_id`, merge ID sets, or use an appropriate distinct-counting algorithm/solution (explicitly deciding exact vs. approximate).

Summing amounts is an aggregation **mergeable across groups** when data is non-duplicated and arithmetic is safe; AOV is a **derived metric**: merge revenue sums and order counts at the right grain first, then divide—never average local AOVs.

## 10. Checklist for a Truly Trustworthy Test

- [ ] Metric contracts state units, allowed statuses, formulas, grain, and group keys clearly.
- [ ] Fixture is small enough to calculate by hand; covers normal and bug-prone cases (one-to-many, cancellations, discounts, two groups).
- [ ] Expected results are built **independently** with explicit formulas per line and per group.
- [ ] Assert all group keys and all metrics, not just a single grand total.
- [ ] Verify `count`, `count distinct`, and post-join/post-filter line sets.
- [ ] Reconcile across aggregation axes (day, SKU, overall) on the same dataset.
- [ ] Separate tests exist for empty input, missing keys, duplicate keys, division by zero, out-of-range values, and overflow.
- [ ] When time is involved, test timezone and window boundaries; in streaming, test late/replay/duplicate events.
- [ ] When distributed, test subtotal merges and grain before distinct counts.
- [ ] Failed tests report **which group, expected value, and actual value** for fast root-cause isolation.

**Self-practice exercise:** modify the fixture by adding an order `O5`, `PAID` on `2026-05-02`, with two lines: `2 × 7.000` with `1.000` discount and `1 × 3.000` with no discount. Hand-calculate `byDay`, overall totals, distinct order count, and AOV, then update the **expected values** in the test before running it. Reference answers: O5 net `16.000`; May 02 net `28.000`; overall net `62.000`; PAID orders `4`; AOV `15.500 VND/order`. Overall gross `67.000`, discount `5.000`.

**Takeaway:** reliability in aggregation testing comes from **clear metric definitions, purposeful fixtures, independent hand calculations, and grain-accurate assertions**. Once small datasets isolate filtering, joining, and aggregation, you have a solid foundation to test larger pipelines with state, windows, load, faults, and distributed correctness.
