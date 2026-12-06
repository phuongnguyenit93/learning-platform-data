# Weighted Average and Valid Denominators

> **Grouping and Aggregation · DATA_PROCESSING** — In a pipeline of normalization, filtering, transformation, joining, and aggregation, a **weighted average** is correct only when **both numerator and denominator are derived from the same set of valid observations**. If weights of invalid, filtered, or unmatched-join records are still added to the denominator, the result will be wrong even if the formula looks right. This lesson implements the calculation using Java Collections and the Stream API, explains empty data, zero weights, rounding, grouping, partial result merging, and extends to batch, streaming, and distributed processing.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish an **arithmetic mean** from a **weighted average**, knowing when weights represent quantities, durations, exposure, or confidence levels.
2. Explicitly define the **valid record set**, **numerator**, and **denominator**; never mix data from different sets or measurement units.
3. Specify explicit behavior for missing values, negative/zero weights, invalid data, duplicate records, missing or multiplied join results, and groups with a zero denominator.
4. Write a Java 17 pipeline using `BigDecimal`, `List`, `Map`, `Collectors.toMap`, and accumulator merging suitable for grouping.
5. Prove why **you cannot average group averages** without knowing each group's weight.
6. Compute results across batch, streaming, and distributed processing using `(weightedSum, weightSum)` state; handle time windows, updates, replays, backpressure, and verification.

## 2. The Right Formula and the Role of the Denominator

For each observation \(i\), let \(x_i\) be the value to average and \(w_i\) be its weight. Let \(V\) be the set of observations passing all business validity rules:

\[
\overline{x}_{w}
= \frac{\sum_{i\in V}w_ix_i}{\sum_{i\in V}w_i}
= \frac{S_{wx}}{S_w},
\qquad S_w>0.
\]

Where:

- **Numerator** \(S_{wx}\): sum of *value times weight*, computed only over observations in `V`.
- **Denominator** \(S_w\): sum of *corresponding weights*, also computed only over observations in **that exact set `V`**.
- **Validity condition**: \(S_w>0\) under this lesson's non-negative weight contract. When the denominator is 0, **no valid average exists**; never silently return 0.
- **Weight** is not row count: depending on the problem, weight can be product quantity, request count, student count, usage duration, or measurement sample count.

If every observation has weight `1`, the formula reduces to the arithmetic mean:

\[
\overline{x}=\frac{\sum x_i}{n}.
\]

However, when weights differ, row `count` and `sum(weight)` are not the same quantity.

### 2.1. Example: Average Unit Price Weighted by Units Sold

| Line item | Unit price \(x_i\) (VND/unit) | Quantity \(w_i\) (units) | Line total \(x_iw_i\) (VND) |
|---|---:|---:|---:|
| L01 | 10000 | 2 | 20000 |
| L02 | 20000 | 1 | 20000 |
| **Total** | | **3** | **40000** |

The simple arithmetic mean of the two **unit prices** is `(10000 + 20000) / 2 = 15000` VND/unit. However, the customer bought **3 units**, so the average unit price **per unit actually sold** is:

\[
\frac{10000\times 2+20000\times 1}{2+1}
=\frac{40000}{3}
\approx 13333.33 \text{ VND/unit}.
\]

There is no single “correct” answer for every question: `15000` is right when asking for the **average unit price across two lines**, whereas `13333.33` is right when asking for the **average unit price across all units sold**. Define the **unit of analysis** before choosing the denominator.

### 2.2. Why Is a “Valid Denominator” More Than Just Non-Zero?

A division can succeed without error yet be business-wrong. For example, if a line item's unit price is malformed yet its quantity still gets added to `SUM(quantity)`, the denominator grows without a matching monetary amount in the numerator. The average price is **artificially pulled down**.

A denominator is valid only when it simultaneously satisfies:

1. **Same input scope** as the numerator: same period, same group, same version, same business status.
2. **Same validity policy**: observations with invalid or unverifiable `x` must not contribute `w` to the denominator.
3. **No uncontracted duplication or omission**: deduplication and joins have clear reconciliation policies.
4. **Weight in the right unit**: e.g., product quantity rather than order line count.
5. **Positive total weight**: if zero, the result is undefined; if negative weights carry special meaning, use a dedicated model and rules rather than mechanically applying this example's formula.

## 3. Defining the Valid Data Policy Before Dividing

In the problem of computing **quantity-weighted average unit price for `PAID` lines**, each record has:

| Attribute | Meaning | Illustrative policy |
|---|---|---|
| `lineId` | Sales line identifier | Required; checked for duplicates within source scope |
| `customerId` | Region lookup key | Required; normalized with `strip()` and `Locale.ROOT` |
| `status` | Line status | Only `PAID` lines participate in the average |
| `unitPriceText` | Source unit price | Parsed to `BigDecimal`; positive; up to two decimal places |
| `quantity` | Quantity weight | In this example, a **non-negative** integer |
| `region` | Value retrieved from customer table | Must join to **one** region to enter regional reporting |

**Business decisions for this example:**

- **Missing, malformed, or non-positive price:** the record is rejected; **exclude both `price×quantity` and `quantity`**.
- **Negative weight:** rejected. This sold-unit-price model does not use negative quantities to represent refunds; return transactions require a dedicated accounting entry model and aggregation rules.
- **Zero weight:** valid record reflecting source data, **contributing 0** to both numerator and denominator. A group whose weights are all 0 receives **no valid average** status, not 0.
- **`CANCELLED` status:** data-valid but outside the target population; must be excluded before computing both numerator and denominator.
- **Missing customer reference:** in this regional report, the line is quarantined or placed in an `unmatched` list and contributes to neither numerator nor denominator of regional groups.
- **Duplicate business lines:** must be resolved prior to aggregation; if the same line is redelivered twice without deduplication, both numerator and denominator are multiplied, and even if **the average happens to look unchanged**, total quantity/revenue and group proportions are wrong.
- **Group with zero records:** may have no key in the grouping output. **Group with valid records whose total weight is 0:** may appear in the output with denominator 0; these two cases are not necessarily identical.

**Do not replace a `null` unit price with `0`** just to make division work: doing so alters the numerator and can keep an unpriced weight in the denominator. If UI requirements demand displaying 0 when no data exists, clearly distinguish a **placeholder value** from an actual statistical result.

## 4. Flow Design and Invariants

Reference processing order:

```mermaid
flowchart LR
    A["Raw sales line"] --> B["Normalize and validate<br/>unitPrice, quantity, ID"]
    B -->|Invalid| E["Quarantine + error code"]
    B -->|Valid| C["Deduplicate by business key"]
    C --> D["Filter PAID status"]
    D --> J["Join region<br/>verify n:1"]
    J -->|Unmatched| U["Unmatched + reconciliation"]
    J -->|Matched| G["groupBy(region)"]
    G --> S["Sum Σ(price×qty)<br/>and Σ(qty)"]
    S --> Q{"Σ(qty) > 0?"}
    Q -->|Yes| R["Divide and round<br/>only at final step"]
    Q -->|No| N["No valid average"]
```

Key point: **create the `(numerator, denominator)` pair from the same observation**, then combine pairs. Do not write two pipelines with different filter predicates:

```java
// Anti-pattern: numerator filters PAID while denominator sums all rows!
BigDecimal numerator = rows.stream()
    .filter(row -> row.status().equals("PAID"))
    .map(row -> row.price().multiply(BigDecimal.valueOf(row.qty())))
    .reduce(BigDecimal.ZERO, BigDecimal::add);

long denominator = rows.stream()
    .mapToLong(Row::qty)
    .sum();
```

In the snippet above, `CANCELLED` records, malformed-price records, or unmatched joins (if the two branches diverge) can unevenly affect the denominator. The right policy is to **share a single eligible record stream** and an accumulator holding both numerator and denominator.

Equations to preserve:

\[
\text{inputCount}
= \text{invalidCount}+\text{validCount}
\]

\[
\text{paidCount}
= \text{unmatchedCount}+\text{joinedCount}
\quad \text{(when join is n:1 and branches are mutually exclusive)}
\]

\[
\sum_g S_{wx,g} = S_{wx,\mathrm{global}},
\qquad
\sum_g S_{w,g} = S_{w,\mathrm{global}},
\]

where groups \(g\) partition the exact set of included records. If a join is one-to-many or one record feeds multiple groups, these equations must change per contract.

## 5. Java 17 Example: Weighted Average Unit Price by Region

The example uses a deliberately small dataset demonstrating **invalid price, missing price, negative quantity, zero quantity, cancelled orders, and unmatched join lines**. `lineId` is already unique in this sample; production systems must add duplicate checks by a key suited to the order and event source.

### 5.1. Source Data

| Line | Customer | Status | Source price (VND/unit) | Quantity | Handling |
|---|---|---|---:|---:|---|
| L01 | C01 (North) | PAID | 10000 | 2 | Include |
| L02 | C01 (North) | PAID | 20000 | 1 | Include |
| L03 | C02 (South) | PAID | 30000 | 3 | Include |
| L04 | C02 (South) | PAID | 12000 | 2 | Include |
| L05 | C01 (North) | PAID | 50000 | 0 | Valid, contributes 0 |
| L06 | C01 (North) | PAID | abc | 4 | Bad price, exclude numerator and denominator |
| L07 | C01 (North) | CANCELLED | 9000 | 1 | Business filter |
| L08 | C99 (no region) | PAID | 10000 | 1 | Unmatched join |
| L09 | C03 (Central) | PAID | 7000 | 0 | Central group has denominator 0 |
| L10 | C02 (South) | PAID | null | 3 | Missing price, exclude numerator and denominator |
| L11 | C02 (South) | PAID | 8000 | -2 | Negative weight, exclude numerator and denominator |

Reference snapshot: `C01 → Bắc` (North), `C02 → Nam` (South), `C03 → Trung` (Central). In this lesson, customer `C99` is not assigned a default region. A line with `quantity=0` must still have a **valid unit price and ID** per contract; a different policy may choose to filter zero-quantity lines earlier, provided it is documented explicitly.

### 5.2. Standalone Java 17 Program

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.*;
import java.util.stream.Collectors;

public class WeightedAverageDemo {
    record RawLine(String lineId, String customerId, String status,
                   String unitPriceText, long quantity) {}

    record CleanLine(String lineId, String customerId, String status,
                     BigDecimal unitPrice, long quantity) {}

    record JoinedLine(String region, BigDecimal unitPrice, long quantity) {}

    sealed interface Validation permits Accepted, Rejected {}
    record Accepted(CleanLine line) implements Validation {}
    record Rejected(String lineId, String reason) implements Validation {}

    // Store both numerator and denominator, not just the rounded average.
    record Stats(long rowCount, long contributingRows,
                 BigDecimal weightedSum, BigDecimal weightSum) {
        static Stats zero() {
            return new Stats(0L, 0L, BigDecimal.ZERO, BigDecimal.ZERO);
        }

        static Stats from(JoinedLine line) {
            BigDecimal weight = BigDecimal.valueOf(line.quantity());
            return new Stats(
                1L,
                line.quantity() > 0 ? 1L : 0L,
                line.unitPrice().multiply(weight),
                weight
            );
        }

        static Stats merge(Stats a, Stats b) {
            return new Stats(
                Math.addExact(a.rowCount(), b.rowCount()),
                Math.addExact(a.contributingRows(), b.contributingRows()),
                a.weightedSum().add(b.weightedSum()),
                a.weightSum().add(b.weightSum())
            );
        }

        Optional<BigDecimal> average(int scale) {
            if (weightSum.signum() <= 0) return Optional.empty();
            return Optional.of(weightedSum.divide(
                weightSum, scale, RoundingMode.HALF_UP));
        }
    }

    static String normalize(String value) {
        return value == null
            ? null : value.strip().toUpperCase(Locale.ROOT);
    }

    static Validation validate(RawLine raw) {
        if (raw == null) return new Rejected("?", "NULL_LINE");

        String id = normalize(raw.lineId());
        String customerId = normalize(raw.customerId());
        String status = normalize(raw.status());

        if (id == null || id.isBlank())
            return new Rejected("?", "MISSING_LINE_ID");
        if (customerId == null || customerId.isBlank())
            return new Rejected(id, "MISSING_CUSTOMER_ID");
        if (!"PAID".equals(status) && !"CANCELLED".equals(status))
            return new Rejected(id, "INVALID_STATUS");
        if (raw.quantity() < 0)
            return new Rejected(id, "INVALID_WEIGHT");
        if (raw.unitPriceText() == null
                || raw.unitPriceText().isBlank())
            return new Rejected(id, "MISSING_PRICE");

        String priceText = raw.unitPriceText().strip();
        if (!priceText.matches("[0-9]+([.][0-9]{1,2})?"))
            return new Rejected(id, "INVALID_PRICE");

        BigDecimal price = new BigDecimal(priceText);
        if (price.signum() <= 0)
            return new Rejected(id, "INVALID_PRICE");

        return new Accepted(new CleanLine(
            id, customerId, status, price, raw.quantity()));
    }

    public static void main(String[] args) {
        List<RawLine> input = List.of(
            new RawLine("L01", "C01", "PAID", "10000", 2),
            new RawLine("L02", "C01", "PAID", "20000", 1),
            new RawLine("L03", "C02", "PAID", "30000", 3),
            new RawLine("L04", "C02", "PAID", "12000", 2),
            new RawLine("L05", "C01", "PAID", "50000", 0),
            new RawLine("L06", "C01", "PAID", "abc", 4),
            new RawLine("L07", "C01", "CANCELLED", "9000", 1),
            new RawLine("L08", "C99", "PAID", "10000", 1),
            new RawLine("L09", "C03", "PAID", "7000", 0),
            new RawLine("L10", "C02", "PAID", null, 3),
            new RawLine("L11", "C02", "PAID", "8000", -2)
        );

        Map<String, String> regionByCustomer = Map.of(
            "C01", "Bắc", "C02", "Nam", "C03", "Trung"
        );

        List<Validation> validation = input.stream()
            .map(WeightedAverageDemo::validate)
            .toList();

        List<Rejected> rejected = validation.stream()
            .filter(v -> v instanceof Rejected)
            .map(v -> (Rejected) v)
            .toList();

        List<CleanLine> valid = validation.stream()
            .filter(v -> v instanceof Accepted)
            .map(v -> ((Accepted) v).line())
            .toList();

        List<CleanLine> paid = valid.stream()
            .filter(line -> line.status().equals("PAID"))
            .toList();

        List<String> unmatched = paid.stream()
            .filter(line ->
                !regionByCustomer.containsKey(line.customerId()))
            .map(CleanLine::lineId)
            .toList();

        List<JoinedLine> joined = paid.stream()
            .flatMap(line -> Optional.ofNullable(
                    regionByCustomer.get(line.customerId()))
                .map(region -> new JoinedLine(
                    region, line.unitPrice(), line.quantity()))
                .stream())
            .toList();

        // Each JoinedLine produces a (numerator, denominator) pair from the same scope.
        // Merge pairs by addition; DO NOT DIVIDE while grouping.
        Map<String, Stats> byRegion = joined.stream().collect(
            Collectors.toMap(
                JoinedLine::region,
                Stats::from,
                Stats::merge,
                TreeMap::new
            )
        );

        Stats global = byRegion.values().stream()
            .reduce(Stats.zero(), Stats::merge);

        long zeroWeightRows = joined.stream()
            .filter(line -> line.quantity() == 0)
            .count();

        System.out.printf(
            "input=%d valid=%d invalid=%d paid=%d " +
            "businessFiltered=%d joined=%d unmatched=%d " +
            "zeroWeight=%d groups=%d%n",
            input.size(), valid.size(), rejected.size(), paid.size(),
            valid.size() - paid.size(), joined.size(),
            unmatched.size(), zeroWeightRows, byRegion.size()
        );

        byRegion.forEach((region, stats) ->
            System.out.printf(
                "REGION %s | rows=%d | effective=%d | " +
                "weightedSum=%s | weightSum=%s | average=%s%n",
                region,
                stats.rowCount(), stats.contributingRows(),
                stats.weightedSum().toPlainString(),
                stats.weightSum().toPlainString(),
                stats.average(2)
                    .map(BigDecimal::toPlainString)
                    .orElse("N/A")
            )
        );

        System.out.printf(
            "GLOBAL | rows=%d | effective=%d | " +
            "weightedSum=%s | weightSum=%s | average=%s%n",
            global.rowCount(), global.contributingRows(),
            global.weightedSum().toPlainString(),
            global.weightSum().toPlainString(),
            global.average(2)
                .map(BigDecimal::toPlainString)
                .orElse("N/A")
        );

        rejected.forEach(e -> System.out.printf(
            "REJECT %s %s%n", e.lineId(), e.reason()));
        unmatched.forEach(id ->
            System.out.println("UNMATCHED " + id));
    }
}
```

### 5.3. Expected Output

```text
input=11 valid=8 invalid=3 paid=7 businessFiltered=1 joined=6 unmatched=1 zeroWeight=2 groups=3
REGION Bắc | rows=3 | effective=2 | weightedSum=40000 | weightSum=3 | average=13333.33
REGION Nam | rows=2 | effective=2 | weightedSum=114000 | weightSum=5 | average=22800.00
REGION Trung | rows=1 | effective=0 | weightedSum=0 | weightSum=0 | average=N/A
GLOBAL | rows=6 | effective=4 | weightedSum=154000 | weightSum=8 | average=19250.00
REJECT L06 INVALID_PRICE
REJECT L10 MISSING_PRICE
REJECT L11 INVALID_WEIGHT
UNMATCHED L08
```

Explanation:

- `L01 + L02` in North (`Bắc`): \(S_{wx}=10000\times2+20000\times1=40000\), \(S_w=2+1=3\). Average is approximately **13333.33 VND/unit**.
- `L03 + L04` in South (`Nam`): \(S_{wx}=30000\times3+12000\times2=114000\), \(S_w=3+2=5\). Average **22800.00 VND/unit**.
- `L05` is valid with `quantity=0`, so neither North's numerator nor denominator changes. `L09` causes Central (`Trung`) to appear, but its denominator is 0: `average=N/A`.
- `L06` has a bad price, `L10` is missing price, `L11` has negative weight: **excluded from both sides**.
- `L07` has status `CANCELLED`: schema-valid but excluded from the `PAID` report.
- `L08` has valid price and quantity, but `C99` does not resolve to a region: adds neither value nor weight to any regional group.

**The global average** is not the arithmetic mean of the regional averages; it is computed from the merged totals pair: \(154000/8=19250.00\) VND/unit. The Central group has denominator 0 and does not affect the global result.

### 5.4. Record Count and Denominator Reconciliation

```text
input_count = invalid_count + valid_count
            = 3 + 8 = 11

valid_count = business_filtered_count + paid_count
            = 1 + 7 = 8

paid_count = unmatched_count + joined_count
           = 1 + 6 = 7

joined_count = zero_weight_row_count + contributing_row_count
             = 2 + 4 = 6

SUM(group.rowCount) = 3 + 2 + 1 = 6 = joined_count
SUM(group.weightSum) = 3 + 5 + 0 = 8
SUM(group.weightedSum) = 40000 + 114000 + 0 = 154000

global_weighted_average = 154000 / 8 = 19250.00
```

If `SUM(quantity)` were taken over **all source rows** or over unmatched rows, the denominator would no longer match `SUM(unitPrice*quantity)` of the valid lines. When reconciling values, log row counts and amounts for excluded branches rather than forcing the ratio to look “clean”.

### 5.5. Limitations of the Example

- `lineId` is assumed unique within the batch. In production data, the line item key may be `(orderId,lineId)` or `(source,eventId)`; do not deduplicate by `customerId` or unit price.
- Region is joined from an immutable `Map` where each customer key has one region. An n:1 join preserves row count for matched records; a one-to-many join multiplies both numerator and denominator and can distort per-group averages.
- The example **accepts zero-quantity rows**, but rejects negative quantities. For refund or inventory reports, negative weights must be modeled explicitly with clear denominator conditions.
- `Stats` maintains exact decimal precision within `BigDecimal`; `divide` runs only at presentation with `scale=2` and `HALF_UP`. Final rounding rules are part of the business contract.
- `RawLine` records are loaded into memory for illustration; for large datasets or event streams, read incrementally or use an appropriate state backend.

## 6. Do Not Take the Simple Average of Group Averages

Suppose a system splits data into two groups:

| Group | Weighted average | Total weight |
|---|---:|---:|
| Bắc (North) | 13333.333… | 3 |
| Nam (South) | 22800.00 | 5 |

Taking the simple mean:

\[
\frac{13333.333\ldots+22800}{2}
\approx18066.67,
\]

yields a **wrong** result compared to the average price of all units sold, `19250.00`.

The right merge:

\[
\overline{x}_{\mathrm{global}}
=\frac{\overline{x}_{\mathrm{Bắc}}\cdot3
+\overline{x}_{\mathrm{Nam}}\cdot5}{3+5}
=\frac{40000+114000}{8}
=19250.
\]

**Best practice is never to merge using already-rounded averages.** Pass the **undivided pair** `(weightedSum, weightSum)` across stages, sum each component, and divide **once** at the end. Storing only `average`—especially a rounded one—generally prevents reconstructing the exact global mean.

### Associativity Enables Distributed Processing

Each valid record produces a pair:

\[
a_i=(w_ix_i,\;w_i).
\]

Define the combine operation:

\[
(a,b)\oplus(c,d)=(a+c,\;b+d).
\]

`(0,0)` is the identity element; addition is **associative** in exact arithmetic. Thus you can compute per chunk or per partition and then merge the pairs. This underpins `Stats::merge` in Java and two-stage aggregation designs.

With floating-point types, addition order can cause differences in trailing digits due to rounding error; `BigDecimal` adds exactly, though you must still bound domains and watch memory/CPU overhead. For `long` counters, use `Math.addExact` to catch overflow rather than wrapping silently.

**Do not compute `round(average_partial)` and feed it back as a numerator for remaining data.** Dividing and rounding per partition introduces error and makes merging order-dependent.

## 7. Weighted Average of Rates and Ratios

Another application is aggregating a service's **success rate** across groups of varying sizes.

| Group | Successes | Total requests | Success rate |
|---|---:|---:|---:|
| A | 9 | 10 | 90% |
| B | 50 | 100 | 50% |

The unweighted mean of the two rates is `70%`, whereas the success rate **across all requests** is:

\[
\frac{9+50}{10+100}=\frac{59}{110}\approx 53.64\%.
\]

This can be viewed as a weighted average of group rates weighted by **request count**:

\[
\frac{0.9\times 10+0.5\times100}{10+100}
=\frac{59}{110}.
\]

Key requirements:

- The numerator `successCount` must belong to **the exact same `requestCount` set**, without mixing definitions of “success” across groups.
- A group with `requestCount=0` **has an undefined rate**; it also contributes nothing to the global rate.
- If requests are rejected for bad data, document whether they **belong to the denominator** based on SLA/metric definitions.
- Some metrics cannot be combined by simple count weighting: **percentiles/medians**, complex ratios, rounded ratings, or non-representative samples require specialized data or algorithms.
- If groups have different customer distributions, the global rate can reflect mix-shift effects; distinguish an **overall aggregate rate** from a **controlled comparison across baseline factors**.

**Rule of thumb:** when a ratio is `numerator_i/denominator_i`, **merge the original numerators and denominators** first before dividing. Merge ratios directly only when you fully understand their meaning and weights.

## 8. SQL: Computing Consistently with Java

Given a `validated_sales` table with properly typed rows and a `customer_regions` table with **one row per `customer_id`**, equivalent logic can be written conceptually in SQL:

```sql
WITH eligible AS (
    SELECT
        c.region,
        s.unit_price,
        s.quantity
    FROM validated_sales AS s
    JOIN customer_regions AS c
      ON c.customer_id = s.customer_id
    WHERE s.status = 'PAID'
      AND s.unit_price > 0
      AND s.quantity >= 0
)
SELECT
    region,
    COUNT(*) AS joined_rows,
    SUM(CASE WHEN quantity > 0 THEN 1 ELSE 0 END) AS contributing_rows,
    SUM(unit_price * quantity) AS weighted_sum,
    SUM(quantity) AS weight_sum,
    SUM(unit_price * quantity)
        / NULLIF(SUM(quantity), 0) AS weighted_average
FROM eligible
GROUP BY region;
```

In this expression:

- `NULLIF(SUM(quantity), 0)` returns `NULL` when the denominator is 0, preventing division by zero; `NULL` in SQL denotes no valid average exists. Do not wrap with `COALESCE(...,0)` to fake a 0 average if the contract distinguishes no-data cases.
- `validated_sales` must **already** have type checks, deduplication, and error policies applied; `unit_price > 0` does not replace full input validation.
- Depending on the SQL dialect, `CAST` numerator/denominator to an appropriate `DECIMAL` type to prevent **integer division**, precision loss, or overflow. Round only at presentation per the chosen rule.
- An inner join can silently drop unmatched reference rows; run a separate reconciliation query or `LEFT JOIN` to track lost rows and weights.
- If the reference table has duplicate `customer_id` keys, the join multiplies rows and inflates both numerator and denominator; verify cardinality rather than assuming `AVG` fixes it.

SQL `AVG(unit_price)` computes an average **by count of non-`NULL` price rows**, not weighted by `quantity`. SQL `AVG(unit_price*quantity)` is **also not** a weighted average when rows have varying weights, because it divides by row count.

## 9. Batch: Bounded Data, Published After Reconciliation

In **batch**, tasks typically report daily, regional, or channel averages from a finite set of files or SQL tables. The design should specify:

1. **Source snapshot** and reporting period: if late data arrives, what is the rerun policy?
2. **Contract version**: have price parsing, currency units, negative/zero weight handling, or missing data rules changed?
3. **Deduplication key**: `(orderId,lineId)` or `(source,eventId)`; can a redelivered line be counted twice?
4. **Reference table snapshot**: which region does a customer belong to at the evaluation time; can the join multiply rows?
5. **Intermediate output**: store `weightedSum` and `weightSum` per group, not only a rounded ratio.
6. **Verification**: reconcile input → valid → paid → joined → grouped, plus numerator and denominator totals.
7. **Sink writes**: use a unique key such as `(snapshotId, businessDate, region)` and controlled `UPSERT`/overwrite for safe reruns.

When data exceeds RAM, you do not need to load all records into a `List` as in the demo. Read in chunks, normalize, update local `Stats`, and merge accumulators. Memory generally scales with **active groups**, not row count, though overly granular keys can still blow up group count and require external aggregation or a suitable engine.

### Why Row Counts Alone Are Insufficient for Reconciliation?

Two sets with the same `rowCount=3` but weights `[1,1,1]` and `[100,1,1]` have denominators `3` and `102`. Therefore, track **all four**:

- `rowCount`: rows entering processing.
- `contributingRows`: rows with positive weight.
- `weightSum`: total valid weight.
- `weightedSum`: total valid weighted value.

Only with all four numbers and the source contract can shifts in the average be clearly explained.

## 10. Streaming: Valid Denominators Within Time Windows

In event systems, data arrives continuously and outputs may update repeatedly. When computing a weighted average over **5-minute windows**:

```text
Key = (region, windowStart)
State = (weightedSum, weightSum, rowCount, contributingRows)

When a valid event arrives:
  weightedSum += unitPrice × quantity
  weightSum   += quantity
  rowCount    += 1
  contributingRows += (quantity > 0 ? 1 : 0)

When emitting output:
  if weightSum > 0:
      average = weightedSum / weightSum
  else:
      average = N/A
```

The processor must distinguish:

- **Event time**: when the sale actually occurred; determines the window when required by contract.
- **Processing time**: when the consumer processes it; never silently substitute for event time.
- **Watermarks and late events**: a window may already be published before receiving a late record from an earlier time; policy must state whether the ratio is updated.
- **State**: must store **both numerator and denominator** per key/window. Storing only a rounded average prevents accurately incorporating a new event.
- **Duplicates and replays**: a transaction may replay after a crash; use an idempotency key or deduplication state so numerator/denominator are not incremented again.
- **Refunds/quantity edits**: when modifying an already-contributed event, you need the **old price and weight** to subtract the prior contribution and add the new one, or emit ledger-style compensating entries.
- **Zero denominator after correction**: result must become “undefined”, never retaining the stale old average.
- **TTL and retention**: if state is evicted too early, late or replayed events may be mishandled; configure retention to match SLAs and source retention.

For example, a region has `weightedSum=40000` and `weightSum=3`. Upon receiving another valid line `price=30000, quantity=2` in the same window, the new result is:

\[
\frac{40000+30000\times2}{3+2}
=\frac{100000}{5}=20000.
\]

Do not average `13333.33` (old average) and `30000` by dividing by 2; that averages two **reports**, not **5 product units**.

### Checkpointing and Output Writes

For consistent reporting across restarts, coordinate state, read progress, and sinks according to engine guarantees. Some environments provide checkpoints/changelogs and internal exactly-once; this does not automatically ensure external HTTP APIs receive each call only once. When writing updates by `(region, windowStart)`, use `UPSERT` and result versioning so multiple reports are not conflated across update cycles.

**Backpressure** arises when event arrival rate exceeds validation, join, state update, or sink write capacity. Monitor consumer lag, watermark lag, state size, open groups/windows, and checkpoint frequency; never silently drop rows to keep ratios looking “clean”.

## 11. Distributed Processing: Merge Sum Pairs, Not Averages

When data is partitioned across nodes, each node can compute:

```text
Partition A → (weightedSumA, weightSumA)
Partition B → (weightedSumB, weightSumB)
Partition C → (weightedSumC, weightSumC)

Reducer → (
    weightedSumA + weightedSumB + weightedSumC,
    weightSumA + weightSumB + weightSumC
)

average → totalWeightedSum / totalWeightSum
```

Conditions for correctness:

1. **Partition records into disjoint sets** or apply proper deduplication. If an event is counted by two workers, it is added twice.
2. **Identical validation/filter contracts** across all nodes: no worker accepts negative weights while another rejects them.
3. **Identical group keys and time semantics**: `(region, windowStart)` must use the same timezone, window size, and event-time source.
4. **Identical units and precision**: never combine VND with USD, or tax-inclusive with tax-exclusive prices; round only at the end.
5. **Controlled join cardinality**: a row must not be unexpectedly multiplied during shuffles or joins.
6. **Coordinated state, retries, and sinks**: merging partial results multiple times on retry inflates numerator and denominator without IDs/commit protocols.
7. **Load regulation and skew**: a massive region can create a hot key; use partial aggregation across partitions and merge with `Stats::merge`.

Java's `parallelStream()` parallelizes within a single JVM; it does not provide checkpoints, durable distributed state, or cluster-wide deduplication. Still, an accumulator with a sound associative combine like `Stats::merge` makes the business logic straightforward to port to a distributed engine.

## 12. Common Pitfalls

| Pitfall | Consequence | Alternative rule |
|---|---|---|
| Using `AVG(price)` instead of `SUM(price*qty)/SUM(qty)` | Treats every line as equally weighted | Define unit of average and weight |
| Numerator filters bad rows while denominator keeps all | Weighted average is skewed | Use the exact same set `V` for both |
| Setting missing price to 0 while keeping quantity | Zero numerator, higher denominator; artificially low average | Quarantine missing data or use justified business rule |
| Dividing by row count instead of total weight | Wrong whenever quantity differs from 1 | Aggregate `SUM(quantity)` |
| Dividing when denominator is 0 | Error or meaningless number | Return `Optional.empty`/`NULL`/N/A |
| Averaging group averages by summing and dividing by group count | Wrong when groups have different weights | Merge `weightedSum` and `weightSum` |
| Rounding each line or partition too early | Accumulated rounding drift | Keep exact numerator/denominator, divide once at end |
| Silently accepting negative weights | Denominator can go negative or cancel out; broken semantics | Explicitly define refund/adjustment model |
| Failing to deduplicate events | Inflates numerator/denominator and distorts regional weights | Deduplicate by key and declared scope |
| Joining with reference table containing duplicate keys | Multiplies rows and weights | Enforce uniqueness and check cardinality |
| Storing only `average` in streaming state | Cannot update or replay accurately | Store `(weightedSum, weightSum)` and metadata |
| Using `double` for monetary sums | Binary floating-point error | Use `BigDecimal` with explicit scale/rounding rules |
| Treating `quantity=0` as missing quantity | Confuses valid records with errors | Separate contracts for 0, null, and negative |
| Publishing incomplete reports without flagging | Consumers assume sample represents the full population | Reconcile source, excluded counts, and result quality |

## 13. Pre-Publication Checklist for a Weighted Average Metric

- **Definition:** what is the metric averaging, in what unit, and what does the weight represent?
- **Valid set:** are rules in place for bad/missing data, out-of-scope records, duplicates, and unmatched joins?
- **Weight:** is 0 valid? Are negative weights rejected or represented as adjustment entries? Can total weight be 0?
- **Numerator and denominator:** do both share identical filters, joins, windows, and versions? Can they reconcile back to source?
- **Currency and units:** are price, quantity, and currency consistent across all groups and sources?
- **Precision:** do multiplication and addition use sufficiently precise types; are division and rounding policies published?
- **Grouping:** does the group key capture time, region, product, and measurement unit? Do groups partition the input set?
- **Join:** are unmatched records and reference n:1 cardinality verified?
- **Distributed:** are total pairs merged rather than rounded averages; are retries and duplicate keys handled?
- **Streaming:** are state, watermarks/late events, changelogs/updates, TTL, backpressure, checkpoints, and idempotency handled?
- **Verification:** are there reconciliation equations for row counts, numerator sum, denominator sum, zero denominator, independent small test sets, and data versions?

## 14. Practice Exercises

1. A store sells two items: price `10000` quantity `2`, and price `20000` quantity `1`. Compute the average unit price **per line** and **per unit sold**. Why do they differ?
2. Add a `PAID` line with `quantity=5` and `unitPriceText="abc"` to the example. Should the corresponding region's denominator increase by 5? Why or why not?
3. Given three groups with `(weightedSum, weightSum)` pairs `(120,3)`, `(80,2)`, and `(0,0)`. Compute the global average and state whether the third group has a valid average.
4. Write `Optional<BigDecimal> average(Stats stats)` using scale 3 and `HALF_EVEN`. What changes when the denominator is 0?
5. In a dataset with `quantity=-2` due to returns, can you use the exact same “average price of goods sold” formula without changing the contract? Propose an alternative model.
6. Given two partitions: A has `weightedSum=40000`, `weightSum=3`; B has `weightedSum=114000`, `weightSum=5`. Prove why merging the two pairs is more accurate than averaging the two averages.
7. A join on `customerId` emits two rows for the same sales line. Can the weighted average become skewed? Give an example with different customers having different weights.
8. Write the equivalent SQL using `SUM(price*quantity)/NULLIF(SUM(quantity),0)` after validation and joining, noting when casting to `DECIMAL` is required.
9. A late event belongs to an already-published window. What state and metadata must be retained to recompute numerator/denominator if updates are allowed?
10. A `PAID` record is replayed after a crash. Even if the group's average happens not to change, which metrics are still wrong? Design a deduplication and reconciliation check.

**Remember:** A weighted average is the **sum of weighted values divided by the sum of valid weights**, never the arithmetic mean of sub-averages. Ensure **numerator and denominator come from the exact same contract-compliant record set**, handle zero/negative weights, missing data, duplicates, join errors, and zero denominators explicitly. In `DATA_PROCESSING`, carry `(weightedSum, weightSum)` per group for accurate merging and verification across Java Collections/Stream API, batch, streaming, and distributed systems; divide and round only upon publication under clear rules.
