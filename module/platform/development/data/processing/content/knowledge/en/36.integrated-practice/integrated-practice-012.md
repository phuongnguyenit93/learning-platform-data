# Finalizing the Contract, Tests, Measurements, and Operations Runbook

## 1. Destination of the Integrated Practice

A **DATA_PROCESSING** pipeline is truly complete only when engineering and operations can answer four questions: **which data is accepted, which results are right, what performance is enough, and what to do when things break?** Finishing Java code with Collections or the Stream API to filter, join, and aggregate solves only the computation piece.

This exercise turns a data-processing program into a production-ready deliverable. Step by step, we finalize:

1. **Data contract:** schema, semantics, units, keys, grain, time boundaries, error policies, and versioning.
2. **Testing:** hand-calculated oracle, per-transform tests, integration tests, anomaly cases, and rerun correctness.
3. **Measurements:** throughput, latency, memory footprint, queue state, key skew, resource limits, and before/after optimization comparisons.
4. **Operations runbook:** deployment, observability, alert response, retries, replays, backfills, recovery, and post-incident reconciliation.

The **Integrated Practice** chapter focuses on tying normalization, filtering, transformation, joins, and grouping/aggregation to end-to-end guarantees. Examples use **Java 17, Collections, and the Stream API**, then detail what changes when scaling to batch, streaming, and distributed execution.

### Deliverables

| Item | Reviewable artifact | Acceptance sign |
|---|---|---|
| Contract | Schema table, transform rules, versioning, and error policy | Zero guesswork on column meanings or null handling |
| Logic | Java pipeline with explicit inputs, outputs, and aggregation | Identical data yields identical results per contract |
| Oracle | Small fixture and hand-calculated expected table | Reproducible manually without running code |
| Tests | Test suite and assertions across layers | Filtering, joins, grouping, arithmetic, and errors covered |
| Measurements | Workload profiles, SLOs, metrics, and benchmark report | Bottlenecks and backlogs clearly surfaced |
| Operations | Runbook, tracing IDs, replay/rollback policy | Incidents resolved without duplicating outputs |

**Boundary:** the example presents an implementable design without claiming production benchmark validation. Throughput/latency thresholds are **illustrative targets** that must be replaced with real workload measurements in practice.

## 2. End-to-End Scenario: Paid Revenue Report

The `daily-paid-revenue` job computes **PAID order** revenue across three dimensions:

\[
(\text{business\_date},\ \text{region},\ \text{category})
\]

Data sources:

- **`orders`:** one row per order, with `order_id`, region, status, and event timestamp.
- **`order_lines`:** one row per product line, with `line_id`, order foreign key, SKU, quantity, price, and line discount.
- **`products`:** lookup catalog mapping normalized SKUs to `BOOK` or `TECH`.

Processing flow:

```mermaid
flowchart LR
    O["orders"] --> J["Join by order_id"]
    L["order_lines"] --> V["Validate and normalize SKU"]
    V --> J
    P["products"] --> C["Join catalog by SKU"]
    J --> C
    C --> F["Keep PAID orders only"]
    F --> G["Group by date, region, category"]
    G --> A["Sum, count, distinct"]
    A --> S["Report + reconciliation + run metadata"]
```

**Distinguish grain carefully:** an order is one entity; an order line is another; output is **one group per date × region × category**. Post-join line counts do not equal order counts. One order can span multiple categories, so summing `distinct_order_count` across groups can exceed the global unique order count.

### 2.1. Input Contract

| Table/field | Logical type | Required | Definition and constraints |
|---|---|---|---|
| `orders.order_id` | String | Yes | Unique ID in source dataset |
| `orders.region` | Enum `HCM/HN` | Yes | Order region |
| `orders.status` | Enum `PAID/CANCELLED/PENDING` | Yes | Only `PAID` enters the report |
| `orders.event_time` | Instant | Yes | Business timestamp with explicit offset/UTC |
| `order_lines.line_id` | String | Yes | Unique line ID, used to detect retries |
| `order_lines.order_id` | String | Yes | Foreign key to `orders.order_id` |
| `order_lines.sku` | String | Yes | Normalized via `trim` and `Locale.ROOT` uppercase |
| `order_lines.quantity` | Integer | Yes | Greater than 0 |
| `order_lines.unit_price_vnd` | Long | Yes | Whole VND per unit, non-negative |
| `order_lines.discount_vnd` | Long | Yes | **Line-level** discount, from 0 to gross |
| `products.sku` | String | Yes | Unique normalized SKU |
| `products.category` | Enum | Yes | `BOOK` or `TECH` |

Referential constraints: every order line must match **exactly one** order and a valid catalog SKU. Lines referencing cancelled orders must still pass schema checks; after validation, filtering drops them from totals. In production, bad records may either fail the batch or route to per-record quarantine; here, **any contract violation fails the batch**.

### 2.2. Transformation and Output Contract

| Rule | Result / guarantee |
|---|---|
| SKU normalization | `" book-a " → "BOOK-A"` |
| Join | `order_lines.order_id` to orders; normalized SKU to `products` |
| Filter | Exclude lines from orders with status other than `PAID` |
| Business date | `LocalDate` in `Asia/Ho_Chi_Minh` from `event_time` |
| Line gross | `quantity × unit_price_vnd` |
| Line net | `gross_vnd − discount_vnd` |
| Group key | `(business_date, region, category)` |
| `line_count` | Count of PAID lines after filtering |
| `units` | Total quantity |
| `gross_vnd` | Total gross revenue |
| `discount_vnd` | Total line discounts |
| `net_vnd` | `gross_vnd − discount_vnd` |
| `distinct_orders` | Distinct `order_id` count **within that group** |

Fixture currency is whole VND, so we use `long` with `Math.addExact/multiplyExact/subtractExact` to catch overflow. If fractional money, multiple currencies, or taxes/fees exist, extend the contract (currency, exchange rate + effective time, rounding, allocation rules) before reusing the logic.

**Business date differs from UTC date.** `2026-11-28T16:30:00Z` is 23:30 on Nov 28 in Ho Chi Minh City; `2026-11-28T17:10:00Z` is 00:10 on Nov 29. Grouping by UTC date misassigns the second order.

### 2.3. Edge Cases Explicit in the Contract

- **Null/blank:** missing ID, SKU, status, timestamp, region, or category is rejected; never guessed.
- **Arithmetic:** quantity ≤ 0, negative price, negative discount, or discount exceeding gross is rejected.
- **Uniqueness:** duplicate `order_id`, duplicate normalized SKU, or duplicate `line_id` fails this batch.
- **No qualifying lines:** output is an empty group map; zero-filling missing dates requires a separate calendar-generation step.
- **Mutating data:** this example processes a snapshot; intraday updates/cancellations post-payment require an upsert/retraction contract.
- **Lookup miss:** SKUs absent from the catalog never default to an arbitrary category.
- **Group order:** `Map` iteration order is not promised; keys and values alone form the contract.

## 3. Practice Dataset and Hand-Calculated Answers

To write code-independent tests, calculate expected results from all three tables first.

### 3.1. Orders and Catalog

| Order | Region | Status | `event_time` (UTC) | Business date (+07:00) |
|---|---|---|---|---|
| O1 | HCM | PAID | `2026-11-28T16:30:00Z` | 2026-11-28 |
| O2 | HCM | PAID | `2026-11-28T17:10:00Z` | 2026-11-29 |
| O3 | HN | CANCELLED | `2026-11-28T10:00:00Z` | 2026-11-28 |
| O4 | HN | PAID | `2026-11-28T08:00:00Z` | 2026-11-28 |
| O5 | HN | PAID | `2026-11-29T01:00:00Z` | 2026-11-29 |

| Normalized SKU | Category |
|---|---|
| BOOK-A | BOOK |
| BOOK-B | BOOK |
| TECH-X | TECH |

### 3.2. Order Lines and Pre-Filter Calculations

| Line | Order | Source SKU | Qty | Unit price VND | Discount VND | Gross VND | Net VND |
|---|---|---|---:|---:|---:|---:|---:|
| L1 | O1 | BOOK-A | 2 | 10.000 | 0 | 20.000 | 20.000 |
| L2 | O1 | TECH-X | 1 | 30.000 | 5.000 | 30.000 | 25.000 |
| L3 | O2 | `" book-a "` | 1 | 10.000 | 1.000 | 10.000 | 9.000 |
| L4 | O2 | TECH-X | 2 | 30.000 | 0 | 60.000 | 60.000 |
| L5 | O3 | BOOK-A | 4 | 10.000 | 0 | 40.000 | **40.000 (excluded)** |
| L6 | O4 | BOOK-B | 3 | 8.000 | 2.000 | 24.000 | 22.000 |
| L7 | O5 | TECH-X | 1 | 30.000 | 0 | 30.000 | 30.000 |
| L8 | O5 | BOOK-B | 1 | 8.000 | 0 | 8.000 | 8.000 |
| L9 | O2 | TECH-X | 1 | 30.000 | 3.000 | 30.000 | 27.000 |
| L10 | O4 | BOOK-B | 1 | 8.000 | 0 | 8.000 | 8.000 |

Only `L5` is excluded because order `O3` is cancelled. There are **10 input lines, 9 PAID lines, and 4 distinct PAID orders**. L3's SKU requires normalization before joining.

### 3.3. Expected Table by Group Key

| Date | Region | Category | Lines | Units | Gross VND | Discount VND | Net VND | Distinct orders in group |
|---|---|---|---:|---:|---:|---:|---:|---:|
| 28/11 | HCM | BOOK | 1 | 2 | 20.000 | 0 | **20.000** | 1 |
| 28/11 | HCM | TECH | 1 | 1 | 30.000 | 5.000 | **25.000** | 1 |
| 28/11 | HN | BOOK | 2 | 4 | 32.000 | 2.000 | **30.000** | 1 |
| 29/11 | HCM | BOOK | 1 | 1 | 10.000 | 1.000 | **9.000** | 1 |
| 29/11 | HCM | TECH | 2 | 3 | 90.000 | 3.000 | **87.000** | 1 |
| 29/11 | HN | TECH | 1 | 1 | 30.000 | 0 | **30.000** | 1 |
| 29/11 | HN | BOOK | 1 | 1 | 8.000 | 0 | **8.000** | 1 |
| **Total** | | | **9** | **13** | **220.000** | **11.000** | **209.000** | **4 global** |

Verification:

- 28/11: `20.000 + 25.000 + 30.000 = 75.000 VND`.
- 29/11: `9.000 + 87.000 + 30.000 + 8.000 = 134.000 VND`.
- Total: `75.000 + 134.000 = 209.000 VND`.
- Arithmetic reconciliation: `220.000 − 11.000 = 209.000 VND`.

Total distinct orders **does not equal** the sum of per-group distinct counts: `1+1+1+1+1+1+1=7` whereas overall there are only 4 orders (O1, O2, O4, O5). One sales order can generate lines in multiple categories; distinct counts cannot be summed across groups with overlapping IDs.

This is an **independent test oracle**. Even if two pipeline implementations share a bug, the hand-calculated table catches it.

## 4. Java 17 Implementation: Normalization, Join, Filter, and Aggregation

The program uses `record` types for immutable rows and totals. Normalization, reference checks, and arithmetic sit in `preparePaidFacts`; two independent aggregations (loop and Stream API) consume those validated facts.

Save as `IntegratedDeliveryPractice.java` to practice locally. The example proves behavior and expected data; it does not include live benchmarks or database deployment.

```java
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.stream.Collectors;

public class IntegratedDeliveryPractice {
    private static final ZoneId BUSINESS_ZONE =
            ZoneId.of("Asia/Ho_Chi_Minh");

    enum Region { HCM, HN }
    enum Status { PAID, CANCELLED, PENDING }
    enum Category { BOOK, TECH }

    record Order(String id, Region region, Status status, Instant eventTime) {}
    record OrderLine(
            String id, String orderId, String sku,
            int quantity, long unitPriceVnd, long discountVnd) {}
    record Product(String sku, Category category) {}

    record GroupKey(LocalDate day, Region region, Category category) {}

    record Fact(
            String lineId, String orderId,
            GroupKey key, long quantity,
            long grossVnd, long discountVnd, long netVnd) {}

    record Summary(
            long lineCount, long units, long grossVnd,
            long discountVnd, long netVnd, Set<String> orderIds) {

        static final Summary ZERO =
                new Summary(0, 0, 0, 0, 0, Set.of());

        static Summary one(Fact fact) {
            return new Summary(
                    1, fact.quantity(), fact.grossVnd(),
                    fact.discountVnd(), fact.netVnd(),
                    Set.of(fact.orderId()));
        }

        Summary plus(Summary other) {
            Set<String> union = new HashSet<>(orderIds);
            union.addAll(other.orderIds());
            return new Summary(
                    Math.addExact(lineCount, other.lineCount),
                    Math.addExact(units, other.units),
                    Math.addExact(grossVnd, other.grossVnd),
                    Math.addExact(discountVnd, other.discountVnd),
                    Math.addExact(netVnd, other.netVnd),
                    Set.copyOf(union));
        }

        int distinctOrders() { return orderIds.size(); }
    }

    static String skuKey(String value) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Missing SKU");
        }
        return value.trim().toUpperCase(Locale.ROOT);
    }

    static void require(boolean ok, String message) {
        if (!ok) throw new IllegalArgumentException(message);
    }

    static List<Fact> preparePaidFacts(
            List<Order> orders, List<OrderLine> lines,
            List<Product> products) {

        Objects.requireNonNull(orders, "orders");
        Objects.requireNonNull(lines, "lines");
        Objects.requireNonNull(products, "products");

        Map<String, Order> orderById = new HashMap<>();
        for (Order order : orders) {
            Objects.requireNonNull(order, "order");
            require(order.id() != null && !order.id().isBlank(),
                    "Missing order ID");
            require(order.region() != null && order.status() != null
                            && order.eventTime() != null,
                    "Missing order attributes: " + order.id());
            require(orderById.putIfAbsent(order.id(), order) == null,
                    "Duplicate order ID: " + order.id());
        }

        Map<String, Category> categoryBySku = new HashMap<>();
        for (Product product : products) {
            Objects.requireNonNull(product, "product");
            String sku = skuKey(product.sku());
            require(product.category() != null,
                    "Missing product category: " + sku);
            require(categoryBySku.putIfAbsent(sku, product.category()) == null,
                    "Duplicate catalog SKU: " + sku);
        }

        Set<String> seenLineIds = new HashSet<>();
        List<Fact> paidFacts = new ArrayList<>();

        for (OrderLine line : lines) {
            Objects.requireNonNull(line, "line");
            require(line.id() != null && !line.id().isBlank(),
                    "Missing line ID");
            require(seenLineIds.add(line.id()),
                    "Duplicate line ID: " + line.id());
            require(line.orderId() != null && !line.orderId().isBlank(),
                    "Missing order reference: " + line.id());
            Order order = orderById.get(line.orderId());
            require(order != null, "Unknown order: " + line.orderId());

            String sku = skuKey(line.sku());
            Category category = categoryBySku.get(sku);
            require(category != null, "Unknown product: " + sku);
            require(line.quantity() > 0 && line.unitPriceVnd() >= 0
                            && line.discountVnd() >= 0,
                    "Invalid quantity/price/discount: " + line.id());

            long gross = Math.multiplyExact(
                    (long) line.quantity(), line.unitPriceVnd());
            require(line.discountVnd() <= gross,
                    "Discount exceeds gross: " + line.id());
            long net = Math.subtractExact(gross, line.discountVnd());

            // Validate every record, including records that will be filtered.
            if (order.status() != Status.PAID) continue;

            LocalDate day = LocalDate.ofInstant(
                    order.eventTime(), BUSINESS_ZONE);
            GroupKey key = new GroupKey(day, order.region(), category);
            paidFacts.add(new Fact(
                    line.id(), order.id(), key, line.quantity(),
                    gross, line.discountVnd(), net));
        }
        return List.copyOf(paidFacts);
    }

    static Map<GroupKey, Summary> withLoop(List<Fact> facts) {
        Map<GroupKey, Summary> result = new HashMap<>();
        for (Fact fact : facts) {
            result.merge(
                    fact.key(), Summary.one(fact), Summary::plus);
        }
        return result;
    }

    static Map<GroupKey, Summary> withStream(List<Fact> facts) {
        return facts.stream().collect(Collectors.groupingBy(
                Fact::key,
                Collectors.reducing(
                        Summary.ZERO, Summary::one, Summary::plus)));
    }

    static void assertEquals(Object expected, Object actual, String what) {
        if (!Objects.equals(expected, actual)) {
            throw new AssertionError(what + ": expected="
                    + expected + ", actual=" + actual);
        }
    }

    static List<Order> orders() {
        return List.of(
                new Order("O1", Region.HCM, Status.PAID,
                        Instant.parse("2026-11-28T16:30:00Z")),
                new Order("O2", Region.HCM, Status.PAID,
                        Instant.parse("2026-11-28T17:10:00Z")),
                new Order("O3", Region.HN, Status.CANCELLED,
                        Instant.parse("2026-11-28T10:00:00Z")),
                new Order("O4", Region.HN, Status.PAID,
                        Instant.parse("2026-11-28T08:00:00Z")),
                new Order("O5", Region.HN, Status.PAID,
                        Instant.parse("2026-11-29T01:00:00Z")));
    }

    static List<Product> products() {
        return List.of(
                new Product("BOOK-A", Category.BOOK),
                new Product("BOOK-B", Category.BOOK),
                new Product("TECH-X", Category.TECH));
    }

    static List<OrderLine> lines() {
        return List.of(
                new OrderLine("L1", "O1", "BOOK-A", 2, 10_000, 0),
                new OrderLine("L2", "O1", "TECH-X", 1, 30_000, 5_000),
                new OrderLine("L3", "O2", " book-a ", 1, 10_000, 1_000),
                new OrderLine("L4", "O2", "TECH-X", 2, 30_000, 0),
                new OrderLine("L5", "O3", "BOOK-A", 4, 10_000, 0),
                new OrderLine("L6", "O4", "BOOK-B", 3, 8_000, 2_000),
                new OrderLine("L7", "O5", "TECH-X", 1, 30_000, 0),
                new OrderLine("L8", "O5", "BOOK-B", 1, 8_000, 0),
                new OrderLine("L9", "O2", "TECH-X", 1, 30_000, 3_000),
                new OrderLine("L10", "O4", "BOOK-B", 1, 8_000, 0));
    }

    public static void main(String[] args) {
        List<Fact> facts =
                preparePaidFacts(orders(), lines(), products());

        LocalDate d28 = LocalDate.parse("2026-11-28");
        LocalDate d29 = LocalDate.parse("2026-11-29");
        Map<GroupKey, Summary> expected = Map.of(
                new GroupKey(d28, Region.HCM, Category.BOOK),
                new Summary(1, 2, 20_000, 0, 20_000, Set.of("O1")),
                new GroupKey(d28, Region.HCM, Category.TECH),
                new Summary(1, 1, 30_000, 5_000, 25_000, Set.of("O1")),
                new GroupKey(d28, Region.HN, Category.BOOK),
                new Summary(2, 4, 32_000, 2_000, 30_000, Set.of("O4")),
                new GroupKey(d29, Region.HCM, Category.BOOK),
                new Summary(1, 1, 10_000, 1_000, 9_000, Set.of("O2")),
                new GroupKey(d29, Region.HCM, Category.TECH),
                new Summary(2, 3, 90_000, 3_000, 87_000, Set.of("O2")),
                new GroupKey(d29, Region.HN, Category.TECH),
                new Summary(1, 1, 30_000, 0, 30_000, Set.of("O5")),
                new GroupKey(d29, Region.HN, Category.BOOK),
                new Summary(1, 1, 8_000, 0, 8_000, Set.of("O5")));

        Map<GroupKey, Summary> loop = withLoop(facts);
        Map<GroupKey, Summary> stream = withStream(facts);

        // Oracle entered independently from hand-calculated table.
        assertEquals(9, facts.size(), "paid line count");
        assertEquals(expected, loop, "loop aggregation");
        assertEquals(expected, stream, "stream aggregation");
        assertEquals(loop, stream, "implementations agree");

        Summary all = loop.values().stream()
                .reduce(Summary.ZERO, Summary::plus);
        assertEquals(
                new Summary(9, 13, 220_000, 11_000, 209_000,
                        Set.of("O1", "O2", "O4", "O5")),
                all, "grand total + distinct orders");

        // Independent of fact ordering.
        List<Fact> reversed = new ArrayList<>(facts);
        Collections.reverse(reversed);
        assertEquals(loop, withLoop(reversed), "order invariance");
        assertEquals(stream, withStream(reversed), "stream invariance");

        assertEquals(Map.of(), withLoop(List.of()), "empty loop");
        assertEquals(Map.of(), withStream(List.of()), "empty stream");

        System.out.println("PASS: contract and hand-calculated oracle");
        System.out.println("paid_lines=9, groups=7, orders=4, net_vnd=209000");
    }
}
```

### 4.1. Rationale Behind Code Choices

- `preparePaidFacts` establishes the **validate → normalize → join → filter → derive** boundary. Both loop and Stream share the same facts to focus on grouping checks; the oracle still verifies the entire pipeline because expected figures were derived independently.
- `LocalDate.ofInstant(..., BUSINESS_ZONE)` avoids extracting the wrong UTC date; the business date is computed before grouping.
- `Summary.orderIds` uses a set to demonstrate exact `count distinct`; when merging groups, set union handles orders with multiple lines in the same group (like O2).
- `Summary::plus` performs overflow-checked arithmetic; immutability reduces accidental mutation bugs.
- `Map.equals` checks all keys and values without relying on `HashMap` iteration order.
- `Set.copyOf` and `List.copyOf` protect intermediate collections from unintentional mutation.
- Invalid data fails immediately, even on orders that would be filtered. Moving to per-record error quarantine requires updating the contract, outputs, and tests accordingly.

**Example limitations:** storing `orderIds` per group teaches exact distinct counting clearly, yet consumes memory at large scale. In production, pre-aggregate distincts at order grain before joining, use TTL-bounded state/sets, or adopt approximate sketches when business-approved; never swap an exact metric for an approximation silently.

**Arithmetic note:** `Math.addExact` and `Math.multiplyExact` throw on integer overflow; for `long` reductions, never use `Collectors.summingLong` if the contract requires overflow detection because that collector does not check overflow.

## 5. Formalizing the Contract as a Versioned Specification

A concise specification to review alongside code (illustrative YAML, not a mandatory config format):

```yaml
contract_id: daily-paid-revenue
contract_version: 1.0.0
pipeline_version: example-v1
input:
  orders:
    key: order_id
    required: [order_id, region, status, event_time]
  order_lines:
    key: line_id
    required: [line_id, order_id, sku, quantity, unit_price_vnd, discount_vnd]
  products:
    key: sku_normalized
normalization:
  sku: trim_and_uppercase_locale_root
  timezone_for_business_date: Asia/Ho_Chi_Minh
filter:
  order_status: PAID
group_key: [business_date, region, category]
measures:
  line_count: count_line_ids_after_filter
  units: sum_quantity
  gross_vnd: sum_quantity_times_unit_price_vnd
  discount_vnd: sum_line_discount_vnd
  net_vnd: gross_vnd_minus_discount_vnd
  distinct_orders: exact_distinct_order_id_per_group
error_policy: fail_batch_on_any_contract_violation
empty_input: no_output_groups
output_write_policy: replace_run_result_atomically
```

### 5.1. Managing Contract Changes

| Change | Impact | Action required |
|---|---|---|
| Adding optional column that leaves metrics unchanged | Usually backward-compatible | Update schema, test reader |
| Changing business-date time zone | Can shift date buckets and historical totals | Bump semantic version, test day boundaries, controlled backfill |
| Changing `discount_vnd` from line-level to order-level | Changes grain and summation rules | Design new metric / bump contract version |
| Changing VND to thousands of VND | Changes measurement units | Rename/update schema, test scaling and rounding |
| Allowing `CANCELLED` with refunds | Changes filter and net formula | Add new rules, fixtures, and oracle |
| Switching catalog lookup to effective-time versions | Join varies by event time | Persist snapshot/catalog version, test temporal join |

Record `contract_version` and `pipeline_version` alongside outputs or run metadata so differences between runs for the same day are explainable. Never silently change the meaning of an existing column.

## 6. Pre-Handover Testing Strategy

A strong strategy combines **value correctness**, **semantic correctness**, **error behavior**, and **rerun stability**.

### 6.1. Test Matrix

| Test layer | Case | Expected outcome |
|---|---|---|
| Normalize | `" book-a "` | Joins `BOOK-A` |
| Join | `L3.order_id=O2`, SKU `BOOK-A` | Classified HCM/BOOK, date 29/11 |
| Filter | `O3.status=CANCELLED` | L5 excluded; 9 paid lines total |
| Aggregate | L4 and L9 in HCM/TECH on 29/11 | `net=87.000`, `lineCount=2`, `distinctOrders=1` |
| Group date | O1 at 16:30Z, O2 at 17:10Z | Land on **two distinct business dates** |
| Oracle | Full fixture | 7 groups, gross 220.000, discount 11.000, net 209.000 |
| Global distinct | O1, O2, O4, O5 | 4 orders, not summing 7 across groups |
| Empty input | `lines=[]` | Empty result map |
| Missing join key | Line referencing `OX` | Contract error; never silently dropped |
| Missing SKU | SKU absent from catalog | Contract error; never auto-created |
| Duplicate | Two lines sharing `line_id` | Error in current batch |
| Invalid numeric | Quantity 0, discount > gross, negative | Contract error |
| Overflow | Quantity × price exceeds `long` | Catches overflow |
| Invariance | Reverse fact list order | Result map unchanged |
| Partition | Split facts into two disjoint sets | Merging subtotals via `Summary.plus` yields identical map |
| Replay | Redeliver same event in streaming pipeline | Handled per dedup/idempotency policy |
| Sink failure | Failure mid-write | Never publishes partial report |

Replay and sink-failure cases are **system-level scenarios needing additional tests**; in-memory `List`/`Map` code does not provide real checkpoints or transactions.

### 6.2. Property-Based Testing and Reconciliation

Alongside exact oracles, enforce invariants:

\[
\sum_{\text{groups}} \text{net} =
\sum_{\text{groups}} \text{gross} -
\sum_{\text{groups}} \text{discount}
\]

\[
\text{input line count} =
\text{accepted line count} + \text{filtered line count} + \text{rejected line count}
\]

The second equation holds when **every line is classified exactly once** without duplication or silent drops between stages. Under the fail-fast example, outputs publish only if validation succeeds; in the passing run, `10=9+1+0`.

Other critical properties:

- Adding a valid `CANCELLED` order leaves all `PAID` totals unchanged.
- Permuting fact order leaves grouped results unchanged when addition is valid and non-overflowing.
- Splitting inputs into disjoint sets, grouping separately, and merging via an associative operator yields the exact same result.
- Never estimate global distinct orders via `sum(distinctOrdersPerGroup)`.
- Whenever changing time zones, add day-boundary tests and **explicitly approve** shifted date buckets under the contract.

### 6.3. Stage-by-Stage Checkpoints

Do not assert only final totals. For the fixture, verify each stage:

| Boundary | Metrics to verify | Expected |
|---|---|---|
| Input | Orders / lines / products count | `5 / 10 / 3` |
| Validate | Invalid lines and duplicate IDs | `0 / 0` |
| Normalize + join | Lines with complete references | `10` |
| Filter PAID | Retained / excluded lines | `9 / 1` |
| Aggregate | Group count | `7` |
| Output | Gross / discount / net | `220.000 / 11.000 / 209.000` |
| Global distinct | Unique `order_id`s | `4` |

When a test fails, these checkpoints pinpoint the stage: wrong post-join counts indicate reference/cardinality bugs; wrong group count with right grand net points to group keys or dates; wrong net with right gross points to discounts.

## 7. Targeted and Consistently Defined Performance Measurements

### 7.1. Choosing Representative Workloads

Small fixtures prove **correctness**, not performance. Build larger workloads reflecting production profiles:

| Scenario | Illustrative size | Distribution / traits | Purpose |
|---|---|---|---|
| S0 - correctness | 10 lines | Hand-calculable | Regression and oracle |
| S1 - baseline | 100,000 lines | Many SKUs, balanced regions | Baseline throughput |
| S2 - representative | 1,000,000 lines | Realistic SKU and region skew | Measure hashing/state/joins |
| S3 - high cardinality | 1,000,000 lines | Many group keys or windows | Measure state memory |
| S4 - wide rows | 1,000,000 lines | Large payloads, wide p99 | Measure byte throughput and GC |
| S5 - replay + late | Per source profile | Duplicate IDs, late events | Verify correctness under load |
| S6 - slow sink | Throttled sink capacity | Backpressure, lag, recovery latency | Measure end-to-end stability |

**Distribution note:** with only two regions, two categories, and a few days, group key cardinality stays tiny even at millions of orders. To stress state memory, test realistic customer/SKU keys or many windows. Never confuse input row count with group key count.

When generating datasets, save `seed`, schema, generator version, invalid/duplicate rates, byte sizes, and hot-key distributions for reproducible comparisons.

### 7.2. Defining Measurements Clearly

| Metric | Definition | Why it matters |
|---|---|---|
| `input_rows/s` | Source rows read per second | Measures real load, including filtered rows |
| `accepted_rows/s` | Valid PAID lines/second | Measures actual aggregation work |
| `join_output_rows/s` | Post-join rows/second | Catches unexpected join fan-out |
| `output_groups` | Emitted groups | Tracks cardinality |
| `run_wall_time` | Elapsed time from job start to active output | Compares against batch deadlines |
| `end_to_end_latency` | From defined ingest/event timestamp to output commit | Evaluates streaming SLOs |
| `queue_lag` | Backlog awaiting processing | Catches bottlenecks and backpressure |
| `heap_used/GC_pause` | Heap usage, GC frequency and duration | Exposes materialization/state cost |
| `sink_commit_rate` | Outputs committed/second | Measures true destination capacity |
| `error/retry/duplicate_rate` | Errors, retries, duplicates with clear denominators | Evaluates reliability |

Measure p50/p95/p99 end-to-end latency rather than averages alone. In batch jobs without per-event response requirements, deadlines and total resource consumption usually matter more than single-item latency.

### 7.3. Reference Thresholds for Designing Experiments

For instance, suppose a system specifies:

- 1M-line batch completes within **120 seconds** on standard sizing.
- Streaming sustains **5,000 events/s** with p99 end-to-end **≤ 2 seconds**.
- After a **10,000 events/s burst for 30 seconds**, backlog drains to normal within **90 seconds**.
- Every successful run has zero count/sum drift and zero dropped events.

These targets are **training assumptions** and must be validated against real business requirements and measurements. Log CPU, memory, workers, partitions, heap, DB/sink sizing, average bytes, key skew, and cache state alongside every measurement.

**Back-of-the-envelope backlog check:** if a source emits 5,000/s while downstream handles 4,000/s, backlog grows at 1,000/s—about 60,000 events after 60 seconds. A larger queue only delays filling up; it adds zero capacity. To sustain load, boost downstream capacity, throttle upstream, or accept durable backlog retention per SLO.

### 7.4. Simple Java Timing and Its Limits

Inside one JVM, elapsed time can be sampled with `System.nanoTime()`:

```java
long startedNanos = System.nanoTime();
Map<GroupKey, Summary> result = withStream(facts);
long elapsedNanos = System.nanoTime() - startedNanos;

System.out.println("elapsed_ms=" + elapsedNanos / 1_000_000.0);
System.out.println("groups=" + result.size());
```

**Never treat one quick timing print as a formal benchmark.** JVM warm-up, JIT compilation, and GC cause wide variance; the snippet measures only in-memory aggregation on prepared facts, excluding reading, joining, sink writes, networking, or checkpoints. When comparing loops against Streams, keep the dataset, iteration count, and JVM flags identical, and assert map equality. For reliable microbenchmarks use a harness like JMH; end-to-end load tests must include source and sink layers.

## 8. Designing Logs, Metrics, Traces, and Lineage Before Operations

### 8.1. Execution Identifiers

A clean convention:

- `job_id`: stable job name such as `daily-paid-revenue`.
- `run_id`: fresh ID for **each execution**.
- `logical_date` or `window_id`: business data scope, preserved across backfills.
- `stage_id`: `read`, `validate`, `normalize`, `join`, `filter`, `aggregate`, `write`.
- `partition_id` and `partition_epoch`: stage work slice when distributed.
- `attempt`: retry counter for a task or run.
- `contract_version`, `pipeline_version`, `source_snapshot_id`: sufficient provenance to explain outputs.

When retrying a partition, preserve logical identifiers and increment `attempt`; when running a backfill, create a new `run_id` and link it to the prior run. **Never use `run_id` as a business idempotency key** if the same event can appear across multiple runs.

### 8.2. Structured Pipeline Logs

A run summary log might look like:

```json
{
  "event": "pipeline_run_completed",
  "job_id": "daily-paid-revenue",
  "run_id": "example-run-001",
  "contract_version": "1.0.0",
  "pipeline_version": "example-v1",
  "source_snapshot_id": "snapshot-demo-001",
  "status": "SUCCEEDED",
  "input_orders": 5,
  "input_lines": 10,
  "input_products": 3,
  "accepted_lines": 9,
  "filtered_lines": 1,
  "invalid_lines": 0,
  "output_groups": 7,
  "gross_vnd": 220000,
  "discount_vnd": 11000,
  "net_vnd": 209000,
  "distinct_orders": 4
}
```

This is an **illustrative log structure populated with the fixture's expected figures**, not output from a live system.

Each stage should log `stage_id`, in/out counts, duration, status, and `error_code` on failure. In streaming/distributed setups, add partition, attempt, checkpoint, watermark, and sink commit details. Error logs should cite source IDs and reasons rather than printing raw payloads with sensitive fields.

### 8.3. Sensible Metric Labeling

Aggregate metrics might include `pipeline_records_total{job,stage,result}`, `pipeline_run_duration_seconds{job,status}`, `pipeline_lag_seconds{job,source}`, and `pipeline_sink_errors_total{job,error_class}`.

Never place `event_id` or random `run_id` values on every metric label: time-series cardinality will explode. High-cardinality IDs belong in logs, traces, or run metadata stores; dashboards and alerts use bounded labels.

Traces inspect sampled executions to expose queuing and dependency wait times. Because traces are sampled, they never replace record-count reconciliation. For groupings or joins, lineage relies on snapshot/range manifests and transform rules rather than linking one `event_id` to a million-row sum.

## 9. Operations Runbook: Prepare, Execute, Verify, and Hand Over

### 9.1. Pre-Run Checks

1. Confirm `contract_version`, `pipeline_version`, and `products` catalog version.
2. Lock data scope: `business_date` or `window_start/end` and time zone.
3. Select a reproducible source snapshot/offset and record `source_snapshot_id`.
4. Verify resources: CPU, heap, workers, partitions, disk, network, sink capacity, and retention.
5. Ensure outputs follow **staging → validate → atomic publish** or an equivalent transactional/upsert protocol.
6. Generate a new `run_id` and record `QUEUED/RUNNING` run metadata.
7. Run sanity fixtures verifying contract outputs and schema compatibility.
8. Confirm dashboards/alerts and log/trace access permissions are active.

### 9.2. During Execution

- Watch `input_count`, `accepted_count`, `invalid_count`, `output_count`, monetary totals, and group counts.
- Monitor throughput, p95/p99 latency or batch deadlines, heap/GC, queue lag, errors, and retries.
- If join fan-out exceeds expectations, inspect catalog for duplicate SKUs or key violations.
- If quality violations trigger `fail_batch`, block publication and log reproducible error details.
- If downstream slows down, engage bounded queues/backpressure and hold backlog safely rather than buffering infinitely.
- Mark the run `SUCCEEDED` only after outputs are **committed and reconciled**; finishing in-memory computation does not equal successful publication.

### 9.3. Post-Run Verification

Minimum reconciliation table:

| Check | Fixture expected | If mismatched |
|---|---:|---|
| Input orders | 5 | Wrong snapshot/source |
| Input lines | 10 | Missing/duplicate input |
| Accepted lines | 9 | Filter or status bug |
| Filtered lines | 1 | Status or exclusion logic bug |
| Output groups | 7 | Group key, date, or catalog bug |
| Gross VND | 220.000 | Quantity, price, or join bug |
| Discount VND | 11.000 | Discount or duplication bug |
| Net VND | 209.000 | Subtraction or summation bug |
| Distinct orders | 4 | Counting at wrong grain |

For live runs, substitute reconciled oracle/snapshot values for fixture figures. Publish only when checks pass contract acceptance gates. Record `SUCCEEDED` or `FAILED` alongside run metadata, error counts, and input versions.

## 10. Common Incident Troubleshooting Runbook

| Symptom | Check in order | Remediation | Verify after fix |
|---|---|---|---|
| Missing `order_id` | Line ID, order snapshot, join timing | Fail/quarantine per contract; fix source / sync snapshot | Zero orphans in published dataset |
| New SKU absent from catalog | Normalized SKU, catalog version | Update catalog cleanly, backfill | Post-join row counts and categories match |
| Abnormally large net total | Pre/post-join line counts, duplicate `line_id`, fan-out | Fix cardinality or ID dedup | Gross/discount/net and per-group totals match |
| Wrong date bucket | `event_time`, time zone, window bounds | Fix date rule, bump version, backfill | Day-boundary fixture passes |
| Rising p99 / lag | Input rate, queues, hot workers, sink commits | Throttle upstream, scale downstream | Lag drains without data loss or duplication |
| Worker retry loop | Error code, attempt, checkpoint, source ID | Bounded backoff; separate data vs. transient errors | Retries create zero duplicates |
| Partial sink write | Transaction/staging, commit marker, run ID | Block half-written run; roll back or idempotent retry | Only one output snapshot is active |
| Bloated state/windows | Key cardinality, late events, TTL, watermarks | Tune config per approved semantics | State stabilizes and outputs stay accurate |
| Lost partition | Partition/epoch, input offsets, checkpoints | Restore state and run controlled replay | Reconcile event IDs and final totals |

### 10.1. Handling Test Failures Revealing Wrong Outputs

1. Halt publication of the suspect run; preserve data and metadata for investigation.
2. Record `run_id`, versions, source snapshot, and the stage where metrics diverge.
3. Compare counts/sums stage by stage to isolate the faulty boundary.
4. Construct a minimal reproducible input fixture and add a regression test.
5. Fix the transform or contract, bumping version if semantics changed.
6. Trigger a new backfill/repair run linked to the failed run.
7. Reconcile all keys and totals; only then promote the repaired output.

Never hand-edit output numbers to force a report to balance while ignoring the source; that destroys reproducibility and hides deeper bugs.

### 10.2. Retry, Replay, Rollback, and Idempotency

Distinguish clearly:

- **Task retry:** re-executing after a transient failure inside the same run/logic; `attempt` increments.
- **Event replay:** source redelivers the same event; `event_id`/business key must remain stable for dedup.
- **Backfill:** a new run reprocessing historical ranges, potentially with updated snapshots or versions.
- **Rollback:** stopping use of a bad output and reverting to a previously verified one; never assume every external side effect reverses trivially.

**Key outputs by semantics.** If a report projects one current row per `(business_date, region, category)`, that triple plus publication/version rules is the business key. An audit-history table may include `run_id` to retain every execution. Putting `run_id` into the active projection's key causes backfills to leave duplicate rows with the same business meaning.

Achieving exactly-once at a desired boundary combines checkpoint/offset commits, durable state, sink transactions, or idempotent upserts. **Having IDs enables observability and deduplication, but does not magically guarantee exactly-once.**

## 11. Migrating the Same Contract to Batch, Streaming, and Distributed Execution

### 11.1. Batch

- Lock input snapshots and catalogs before computing; backfills get new `run_id`s.
- Read in chunks when inputs exceed memory; merge `Summary` by exact keys.
- Use staging so partial runs are never exposed.
- Reconcile final counts, group keys, and sums; if totals diverge, check join fan-out and input versions.

### 11.2. Streaming

- Partition by `event_time` under watermark and allowed-lateness policies; business dates require a consistent time zone.
- Maintain state by group key and window; specify state eviction and late-update handling.
- If order status changes from `PENDING` to `PAID`, or `PAID` to `CANCELLED`, use changelogs/upserts/retractions—never blindly add every event.
- Monitor backlog, processing latency, checkpoints, and recovery times. Provisional window results cannot be compared directly against closed windows.
- On event replays, enforce idempotency by event/source ID across defined state/sink boundaries.

### 11.3. Distributed

- Partition by appropriate grouping keys; under skew, use local pre-aggregation or two-stage aggregation.
- Workers produce partial `Summary` values; merge subtotals via addition for **non-overlapping** data and **ID-set union** for distinct counts.
- Never sum scalar `distinctOrders` across partitions if the same order can span partitions.
- Retain `partition_epoch` and `task_attempt` to debug resharding/retries.
- Measure throughput, hot keys, spill, heap/GC, and queues **per worker**, not solely cluster-wide averages.
- Scaling up one stage must not overwhelm downstream; always check output rates, queues, and end-to-end latency.

## 12. Practical Handover Exercise

An operations team receives a new requirement: add **weekly revenue** and allow **post-payment order cancellations**.

Propose the changes needed before implementation:

1. **Contract:** add `week_start` with time zone and week-boundary rules; define how cancellations are represented and linked to previously recorded lines.
2. **Logic:** on cancellation, emit valid updates/retractions; prevent double-counting revenue when replaying the same status transition.
3. **Oracle:** add an order straddling a week boundary and an order cancelled after `PAID`, then hand-calculate before/after figures.
4. **Tests:** add tests for time zones, retries/replays, status transitions, multi-partition merges, and sink rollbacks.
5. **Measurements:** measure state size by open weeks, late events, lag, and p99 during retractions.
6. **Operations:** bump contract version; backfill prior weeks into staging, reconcile, and publish under controlled promotion.

**Acceptance criteria:** daily/weekly reports have clear definitions, all cancellations and replays yield consistent results, backfills maintain full lineage, and prior published snapshots remain restorable.

## 13. End-of-Integrated-Practice Completion Checklist

- [ ] Contract covers schema, keys, grain, units, time zones, nulls, and error policies.
- [ ] Code/contract versions and source/snapshot IDs support full reproducibility.
- [ ] Small fixture, independent hand calculations, and per-group expected tables exist.
- [ ] Tests cover joins, filters, normalization, grouping, arithmetic, distincts, and empty inputs.
- [ ] Tests cover missing references, duplicates, invalid records, overflow, retries, and scoped replays.
- [ ] Measurements define metrics, representative workloads, and SLO targets.
- [ ] Stage, partition, attempt, latency, queues, throughput, errors, and commits are observable.
- [ ] Runbook covers detection, isolation, remediation, backfill, reconciliation, and rollback.
- [ ] Publication/commit and idempotency mechanisms work properly without misusing `run_id`.
- [ ] Owners and sign-off criteria are assigned prior to production operation.

**Remember:** finishing a data pipeline means delivering **the contract, correctness proof, performance measurements, and failure-handling operations**. Accurate Java Collections/Stream API aggregation alone falls short if business dates are ambiguous, joins multiply rows, sinks commit halfway, or replays double-count. Only when all four pillars align can a DATA_PROCESSING pipeline be verified, scaled, and recovered reliably.
