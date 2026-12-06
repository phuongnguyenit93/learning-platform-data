# Currencies and Measurement Units in Aggregation

A DATA_PROCESSING pipeline may receive orders from multiple countries and warehouse systems. Source A records revenue in USD while Source B records in VND; Warehouse 1 records mass in grams (`g`) while Warehouse 2 records in kilograms (`kg`). If a program looks only at the `BigDecimal` or `long` data types and calls `sum()`, numbers may be **syntactically** summable yet **semantically** wrong. For example, `12.50 USD + 250,000 VND` is not a valid monetary total without an exchange rate and conversion rule; `750 g + 1.25 kg` must be converted to a single unit before adding.

This lesson belongs to the **Numbers and Time** chapter of the **DATA_PROCESSING** module. Its goal is to preserve **units and dimensionality of data** across normalization, filtering, transformation, grouping, joining, and aggregation using Java Collections and the Stream API—while identifying risks around arithmetic precision, exchange rate effective times, time windows, state, batch, streaming, distributed execution, and result verification.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **numeric value**, **measurement unit**, **dimension**, **currency**, and **unit of the aggregated result**.
2. Determine when quantities can be summed directly, when unit conversion is required, and when groups must be kept separate.
3. Use `BigDecimal`, `Currency`, `RoundingMode`, and unit-carrying data types to reduce arithmetic errors.
4. Design conversions for mass, volume, or energy using approved rules without losing source unit provenance.
5. Aggregate revenue per currency, or convert to a reporting currency using exchange rates **with effective timestamps and versions**.
6. Distinguish sums, averages, ratios, unit prices, and measurements that cannot be summed directly.
7. Build verification checks for batch, streaming, and distributed processing, including rounding errors, late data, and retries.

## 2. Numbers Alone Cannot Determine Meaning

Consider these values:

| Source Data | Storage Type Looking Only at Syntax | Missing Semantic Metadata |
|---|---|---|
| `12.50` | `BigDecimal` | 12.50 **USD**, **EUR**, or another unit? |
| `250000` | `long` | 250,000 **VND**, **minor units**, or a count? |
| `750` | `int` | 750 **g**, **kg**, **mL**, or **product units**? |
| `1.25` | `BigDecimal` | 1.25 **kg** or **liters**? |
| `0.05` | `double` | A 5% rate, 0.05 USD/unit, or 0.05 kg? |
| `2026-11-29T10:00:00Z` | `String` | A point in time, not a duration that can be added to money |

A sound aggregation is not merely the expression:

```text
SUM(value)
```

but a complete contract:

```text
SUM(values of the same dimension and canonical unit)
  over defined groups and time scope
  with explicit policies for missing data, rounding, overflow, and versioning.
```

In real applications, **unit metadata must travel with numeric figures**. Never infer units from a column named `amount`, from a server deployed in Vietnam, or from comma/dot formatting conventions.

### 2.1. Dimension and Unit Are Not the Same

A **dimension** describes the kind of quantity: mass, length, time, energy, money, or event count. A **unit** expresses a value within that dimension: `g` and `kg` both measure mass; `Wh` and `kWh` both measure energy.

| Quantity | Directly Convertible Units | Can Be Summed After Conversion? |
|---|---|---|
| Mass | g ↔ kg | Yes, if business meaning matches |
| Length | cm ↔ m | Yes |
| Energy | Wh ↔ kWh | Yes |
| Volume | mL ↔ L | Yes |
| Money | USD ↔ VND | **Only after** applying an approved exchange rate and conversion contract |
| Mass and volume | kg ↔ L | Cannot convert generally without density/substance |
| Item count and mass | item ↔ kg | Cannot convert generally without per-product weight specs |
| Absolute temperature | °C ↔ K | Scales can convert, yet **temperatures do not sum** as an extensive quantity |

Some conversions require an **offset** rather than just a multiplier, such as `°C ↔ K` for absolute temperatures. When summing or averaging temperatures, follow the specific measurement contract; never blindly copy mass conversion rules.

## 3. When Is `SUM` Meaningful?

Minimum requirements for summing values:

1. Quantities share the **same dimension**.
2. They have been converted to the **same canonical unit**, or already share one unit.
3. Records are eligible under the **same business rules**, e.g., paid orders only.
4. No record duplication from one-to-many joins or retries; if refund entries exist, sign rules are defined.
5. Same group scope and time window matching the question being answered.

Example:

```text
750 g + 1.25 kg
= 0.750 kg + 1.25 kg
= 2.000 kg
```

Whereas:

```text
12.50 USD + 250,000 VND = ?   (direct addition is forbidden)
12.50 USD + 7.25 USD = 19.75 USD
```

A `SUM` over an `amount` column is accurate only if every value genuinely has the same currency or was converted under the same contract. In SQL or Java, syntactic validity **does not prove** a monetary sum makes sense.

## 4. Monetary Contracts: Amount, Currency, and Minor Units

Two common monetary representations exist:

| Representation | Example | Advantages | Risks to Control |
|---|---|---|---|
| `BigDecimal` in major units | `12.50` with `USD` | Suits exact decimals, easy to interpret | Must define scale/rounding and currency |
| Integer in minor units | `1250` cents for `12.50 USD` | Fast integer addition, no binary `double` error | Conversion factor varies by currency; `long` can overflow |

**There is no rule that "every currency multiplies by 100."** USD typically uses two decimal places in minor units, whereas VND in common standard usage has scale 0; other currencies have different scales. Minor-unit currency metadata does not necessarily match cash settlement or corporate rounding policies either. Always store **currency code**, **contracted storage scale/unit**, and **rule version** if rules change.

### 4.1. Why Avoid `double` for Money?

`double` stores numbers in binary floating point, so many decimal values such as 0.1 cannot be represented with absolute exactness. For example:

```java
double floating = 0.1 + 0.2;
System.out.println(floating); // May print 0.30000000000000004.

BigDecimal exact = new BigDecimal("0.1")
        .add(new BigDecimal("0.2"));
System.out.println(exact.toPlainString()); // 0.3
```

For money, prefer `BigDecimal` constructed from **validated decimal strings**, `BigDecimal.valueOf(long)`, or a dedicated money type. Avoid `new BigDecimal(0.1)` because it carries the binary approximation of the `double` literal.

### 4.2. Scale, Precision, and Comparisons

`new BigDecimal("12.50")` has scale 2, while `new BigDecimal("12.500")` has scale 3. The two objects are **numerically equal** yet differ under `equals()`. When comparing numeric values, use `compareTo()`:

```java
BigDecimal a = new BigDecimal("12.50");
BigDecimal b = new BigDecimal("12.500");

System.out.println(a.equals(b));              // false
System.out.println(a.compareTo(b) == 0);       // true
```

Do not use `stripTrailingZeros()` unconditionally for all currencies if contracts or serialization require preserving fixed scale. In `HashMap`, `BigDecimal`'s `equals/hashCode` also considers scale; therefore, using `BigDecimal` as a group key requires an explicit canonicalization policy.

### 4.3. Rounding Must Be Defined at the Right Boundary

`setScale(2, RoundingMode.HALF_EVEN)` is **one policy choice** (round half to even), not a universal rule for all financial situations.

```java
BigDecimal amount = new BigDecimal("12.345");

BigDecimal rounded =
        amount.setScale(2, RoundingMode.HALF_EVEN);
System.out.println(rounded); // 12.34
```

In a payment system, the contract might mandate rounding each invoice line, each tax item, or only the final total. Both approaches can give different numbers:

```text
Exact values: 0.005 + 0.005 = 0.010

HALF_UP per line to 2 decimals: 0.01 + 0.01 = 0.02
HALF_UP after summing:          0.010 -> 0.01
```

Therefore, **changing the rounding point does not necessarily preserve the result**. Specify where rounding occurs in the contract, preserve raw values needed for reconciliation, and never let individual workers pick different policies.

`BigDecimal` does not automatically cap digits like a database `DECIMAL(p,s)` column. When writing to sinks, validate precision, scale, and range limits. With integer cents stored in `long`, use `Math.addExact()` or equivalent overflow control.

## 5. Measurement Unit Contracts and Canonical Conversion

For mass, choose `kg` as the canonical unit:

```text
1 kg = 1,000 g
massKg = massGrams / 1,000
```

For energy, choose `kWh`:

```text
1 kWh = 1,000 Wh
750 Wh + 1.25 kWh = 0.750 kWh + 1.25 kWh = 2.000 kWh
```

These conversion factors are **exact by unit definition**. Conversely, converting `kg` to `L` requires knowing the material and appropriate density, which may depend on temperature or pressure; never hardcode `1 kg = 1 L` across all products.

### 5.1. Store Both Source Unit and Canonical Unit

A normalized record can contain:

| Field | Example | Purpose |
|---|---|---|
| `rawQuantity` | `"750"` | Reconcile against source data |
| `rawUnit` | `"g"` | Trace original unit |
| `canonicalQuantity` | `0.750` | Converted quantity |
| `canonicalUnit` | `"kg"` | Reporting unit |
| `conversionRuleVersion` | `"mass-v1"` | Reproduce results if rules change |

Across multiple systems, validate **unit codes** and quantity types; `t` may mean metric tons in one contract, yet an out-of-context short string should never be guessed. When a source sends quantities in `piece`, convert to kilograms only when an authoritative per-product weight spec and handling rule exist.

### 5.2. Money and Quantity Create Compound Unit Prices

Example:

```text
19.75 USD / 2.000 kg = 9.875 USD/kg
```

The quantity `USD/kg` **is not USD**. You cannot add `9.875 USD/kg` to `19.75 USD`. If two groups have different unit prices, the combined unit price must be computed from **total money / total quantity** (or an equivalent weighted-average formula), not the simple average of group unit prices.

Boundary conditions must also be specified: total quantity in the denominator can be 0 due to offsetting returns or negative entries; division requires a zero-denominator policy. When mixing multiple product types, total mass has physical meaning, whereas **price/kg across unrelated product categories** may not be a useful business metric; consider the reporting intent.

## 6. Java 17 Example: Aggregating Multi-Currency Revenue and Multi-Unit Mass

The following example uses these input rows:

| `eventId` | `currency` | `amount` | `quantity` | `unit` |
|---|---|---:|---:|---|
| E-01 | USD | 12.50 | 750 | g |
| E-02 | USD | 7.25 | 1.25 | kg |
| E-03 | VND | 250000 | 500 | g |

Illustrative contract:

- Each row already has validated ID and currency; each row contributes **once**.
- Amounts are non-negative, expressed in the **major unit** of the currency; only precision matching `Currency` scale metadata is accepted (no implicit rounding).
- Mass is positive, in `GRAM` or `KILOGRAM`; canonical output mass is `kg`.
- Revenue is aggregated **per currency**; USD and VND are never summed directly.
- Price/kg is an illustrative metric only, rounded to **2 decimals** for display; real policies may differ.

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Currency;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

public class MoneyAndUnitAggregation {
    enum MassUnit { GRAM, KILOGRAM }

    record Sale(
            String eventId,
            Currency currency,
            BigDecimal amount,
            BigDecimal quantity,
            MassUnit unit
    ) {}

    record Summary(
            Currency currency,
            BigDecimal totalMoney,
            BigDecimal totalKilograms,
            long eventCount
    ) {
        Summary plus(Summary other) {
            if (!currency.equals(other.currency())) {
                throw new IllegalArgumentException(
                        "Cannot add two different currencies");
            }
            return new Summary(
                    currency,
                    totalMoney.add(other.totalMoney()),
                    totalKilograms.add(other.totalKilograms()),
                    Math.addExact(eventCount, other.eventCount())
            );
        }

        BigDecimal pricePerKilogram() {
            if (totalKilograms.signum() <= 0) {
                throw new IllegalStateException(
                        "Insufficient mass to compute unit price");
            }
            return totalMoney.divide(
                    totalKilograms, 2, RoundingMode.HALF_EVEN);
        }
    }

    // Example validating money using Currency metadata.
    // Real cash/accounting systems may enforce stricter rules.
    static BigDecimal normalizeMoney(
            BigDecimal amount, Currency currency
    ) {
        if (amount == null || currency == null || amount.signum() < 0) {
            throw new IllegalArgumentException("Invalid money");
        }
        int digits = currency.getDefaultFractionDigits();
        if (digits < 0) {
            throw new IllegalArgumentException(
                    "Currency has no fixed fraction digits");
        }
        // Allow only valid scale; no silent rounding.
        return amount.setScale(digits, RoundingMode.UNNECESSARY);
    }

    static BigDecimal toKilograms(
            BigDecimal quantity, MassUnit unit
    ) {
        if (quantity == null || unit == null
                || quantity.signum() <= 0) {
            throw new IllegalArgumentException(
                    "Mass must be positive and have a unit");
        }
        return switch (unit) {
            case GRAM -> quantity.movePointLeft(3);
            case KILOGRAM -> quantity;
        };
    }

    static Map<Currency, Summary> aggregate(List<Sale> sales) {
        Map<Currency, Summary> totals = new HashMap<>();
        for (Sale sale : sales) {
            if (sale == null || sale.eventId() == null
                    || sale.eventId().isBlank()) {
                throw new IllegalArgumentException(
                        "Missing event identifier");
            }
            Currency currency = sale.currency();
            BigDecimal amount = normalizeMoney(
                    sale.amount(), currency);
            BigDecimal massKg = toKilograms(
                    sale.quantity(), sale.unit());
            Summary contribution = new Summary(
                    currency, amount, massKg, 1L);
            totals.merge(currency, contribution, Summary::plus);
        }
        return Map.copyOf(totals);
    }

    static void printSummary(Summary total) {
        System.out.println(
                total.currency().getCurrencyCode()
                + " | money=" + total.totalMoney().toPlainString()
                + " | massKg=" + total.totalKilograms().toPlainString()
                + " | events=" + total.eventCount()
                + " | pricePerKg="
                + total.pricePerKilogram().toPlainString());
    }

    public static void main(String[] args) {
        Currency usd = Currency.getInstance("USD");
        Currency vnd = Currency.getInstance("VND");

        List<Sale> sales = List.of(
                new Sale("E-01", usd, new BigDecimal("12.50"),
                        new BigDecimal("750"), MassUnit.GRAM),
                new Sale("E-02", usd, new BigDecimal("7.25"),
                        new BigDecimal("1.25"), MassUnit.KILOGRAM),
                new Sale("E-03", vnd, new BigDecimal("250000"),
                        new BigDecimal("500"), MassUnit.GRAM)
        );

        Map<Currency, Summary> result = aggregate(sales);
        printSummary(result.get(usd));
        printSummary(result.get(vnd));

        // Physical mass can be summed across currency groups
        // once every quantity has been converted to kg.
        BigDecimal totalMass = result.values().stream()
                .map(Summary::totalKilograms)
                .reduce(BigDecimal.ZERO, BigDecimal::add);
        System.out.println(
                "totalMassKg=" + totalMass.toPlainString());
    }
}
```

Expected output on the sample data:

```text
USD | money=19.75 | massKg=2.000 | events=2 | pricePerKg=9.88
VND | money=250000 | massKg=0.500 | events=1 | pricePerKg=500000.00
totalMassKg=2.500
```

**Explanation:**

1. The two USD rows sum to `12.50 + 7.25 = 19.75 USD`.
2. The single VND row remains separate at `250000 VND`; no "grand total amount" is constructed across two currencies.
3. `750 g = 0.750 kg`, `500 g = 0.500 kg`; all three rows yield total mass `2.500 kg`.
4. The USD group has `2.000 kg` and `19.75 USD`, so the mass-weighted average price is `9.875 USD/kg`, displayed as `9.88 USD/kg` under `HALF_EVEN`.
5. The VND group has `250000 / 0.500 = 500000 VND/kg`.
6. `Summary.plus()` checks currency equality; thus, accidentally sharing an accumulator across USD and VND raises an error instead of summing mismatched currencies.

This example does not yet implement I/O, retries, or deduplication. In a real pipeline, preserve event identities, normalize inputs, define error states, and establish appropriate commit/checkpoint boundaries.

### 6.1. Why Use Unit-Bearing Data Types?

A bare `amount` field does not tell you the currency. A bare `quantity` field does not tell you grams vs. kilograms. `Sale(currency, amount, quantity, unit)` forces data to carry the context needed to convert units and aggregate. In larger systems, you can define `Money(amount, currency)` and `Quantity(value, unit)` types with invariant-enforcing constructors, though small programs do not need heavy unit libraries.

In the example, `BigDecimal` preserves input decimal precision. `movePointLeft(3)` converts grams to kilograms by an exact factor of 1000 without touching `double`. `Map.copyOf()` freezes the result map; `record` and `BigDecimal` here hold no shared mutable state.

## 7. Stream API Aggregation and Composite Keys

When a pipeline spans multiple regions and currencies, a report key might be:

```java
record GroupKey(String region, Currency currency) {}
```

Strictly avoid:

```java
// Incorrect when orders include both USD and VND:
BigDecimal unsafe = sales.stream()
        .map(Sale::amount)
        .reduce(BigDecimal.ZERO, BigDecimal::add);
```

Syntactically, `unsafe` returns a `BigDecimal` without throwing. Yet the result **has no valid currency**, so it cannot serve as revenue.

Instead, group by currency and sum only amounts of the same currency:

```java
Map<Currency, BigDecimal> totals =
        sales.stream().collect(
                java.util.stream.Collectors.groupingBy(
                        Sale::currency,
                        java.util.stream.Collectors.reducing(
                                BigDecimal.ZERO,
                                sale -> normalizeMoney(
                                        sale.amount(), sale.currency()),
                                BigDecimal::add
                        )
                )
        );
```

When using `groupingBy`, `null` keys are unsupported by this collector; validate first. Each group must hold the same unit or already be converted to one canonical unit; in systems with multiple `unit` values for the same dimension, **convert units in the mapper** or include `unit` in the key.

**You cannot rank multi-currency money by comparing raw `amount` numbers directly.** To rank regional revenue on a single scale, choose a reporting currency and FX contract, or rank **within each currency**.

## 8. Currency Conversion for Reporting: Rates Have Direction and Effective Time

If a report requires total revenue in VND while some transactions are in USD, establish a **conversion rule**, not an arbitrary multiplier:

| Component | Mandatory Question |
|---|---|
| Source/target currency | Converting `USD → VND` or the reverse? |
| Rate direction and unit | `1 USD = r VND` or `1 VND = r USD`? |
| Rate type | Reference, transaction, accounting, buy/sell, or contracted rate? |
| Timing | Transaction date, posting date, period-end, or processing time? |
| Validity and version | Which rate is effective for the event, and which snapshot/version? |
| Rounding | Round per transaction, per tax line, or at the final total? |
| Missing rate | Halt, quarantine, or await backfill; never assume rate 1 |

### 8.1. Illustrative Example with an Assumed Rate

**Suppose**, strictly to demonstrate the method, the report applies a fixed rate `1 USD = 25,000 VND` to both USD transactions:

```text
USD revenue: 19.75 USD
Assumed rate: 25,000 VND / USD

19.75 USD × 25,000 VND/USD = 493,750 VND
Existing VND revenue:        250,000 VND
Converted total:             743,750 VND
```

This is **not a verified market rate**, nor guidance on selecting accounting rates. It simply demonstrates unit-safe multiplication `USD × VND/USD = VND` and that the output carries the target currency code.

Java:

```java
BigDecimal usdAmount = new BigDecimal("19.75");
BigDecimal vndPerUsd = new BigDecimal("25000");
BigDecimal convertedVnd = usdAmount.multiply(vndPerUsd)
        .setScale(0, RoundingMode.HALF_EVEN);
BigDecimal totalVnd = convertedVnd.add(
        new BigDecimal("250000"));

System.out.println(totalVnd); // 743750
```

In real systems, an event on day 1 and an event on day 2 may have **two different exchange rates**. When the contract requires conversion at event time, never sum all USD across multiple days and apply today's rate:

```text
Correct per event-time contract:
  totalVND = SUM( round(amount_i × rate(eventTime_i), policy) )

Valid only in the special case of identical rate and policy:
  totalVND = round(SUM(amount_i) × rate, policy)
```

The two expressions can also differ due to **rounding boundaries**, even when the rate stays constant. Rate units must be stored accurately: `VND/USD` cannot be swapped with `USD/VND` without inverting and accounting for precision.

### 8.2. Joining Exchange Rate Tables by Effective Time

A reference FX table may look like:

| `fromCurrency` | `toCurrency` | `validFrom` | `validTo` | `rate` | `rateVersion` |
|---|---|---|---|---:|---|
| USD | VND | 2026-11-01 | 2026-12-01 | *approved value* | FX-v1 |

Join on:

```text
event.currency = rate.fromCurrency
AND reportCurrency = rate.toCurrency
AND rate.validFrom <= event.eventTime
AND event.eventTime < rate.validTo
```

Use half-open validity intervals so consecutive periods never overlap, while explicitly defining timezone, timestamp precision, and how unbounded `validTo` is represented. If an event matches **multiple rates**, the join can duplicate money; if it matches none, the record must receive a missing-rate status rather than being silently dropped from reports.

Retain `rateVersion`, rate source, source/target currency codes, effective timestamp, and rounding policy so batch outputs are reproducible on reruns.

## 9. Averages, Unit Prices, Ratios, and Multi-Level Aggregation

Not every metric merges by summing displayed numbers.

| Metric | Directly Summable Across Groups in Same Scope? | Minimum Mergeable State |
|---|---|---|
| `SUM(amount)` same currency | Yes | Total money per currency |
| `SUM(mass)` same unit kg | Yes | Total mass in kg |
| `COUNT(*)` | Yes if groups are non-overlapping under same rules | Record count |
| `AVG(amount)` | Do not sum or simply average group AVGs | `sumAmount` + `count` |
| Unit price `currency/kg` | Do not sum group unit prices | `sumMoney` + `sumKg` per currency |
| Success rate | Do not sum or take unweighted average | `successCount` + `totalCount` |
| `COUNT(DISTINCT customerId)` | Do not sum directly if a customer spans groups | ID set, dedup, or mergeable distinct structure |
| Tax % or exchange rate | Do not sum %/rates and call it a total | Weighting basis and metric formula |

**Weighted unit price example:** if group A sells `1 kg` at `10 USD/kg` and group B sells `3 kg` at `20 USD/kg`:

```text
Total money    = 1×10 + 3×20 = 70 USD
Total quantity = 1 + 3 = 4 kg
Combined price = 70 / 4 = 17.5 USD/kg

Wrong if computing (10 + 20) / 2 = 15 USD/kg
```

If group A is in USD/kg and group B is in VND/kg, computing an average unit price requires **aligning currencies first**, not merely summing masses. Likewise, never add `5%` and `7%` to get `12%` as a combined rate.

### 9.1. Refunds and Negative Numbers

The Java example in section 6 deliberately accepts only non-negative money and positive mass. In real sales operations, **refunds, discounts, and ledger adjustments** can be negative. Model them explicitly:

- Refund events carry a business type code, monetary amount, and currency.
- Specify whether mass signs flip under the same business rule.
- Clarify whether net revenue is `grossSales - refunds` or another accounting formula.
- Unit price over **net quantity** can become undefined if net quantity is 0 or negative.

Do not blindly apply the simple demo's "must be positive" check to every posting; conversely, do not allow negative values unconditionally where a source is only allowed to report positive outbound shipment weights.

## 10. SQL: Keeping Units in the Aggregation Key

When sources store money in major units with `currency_code`:

```sql
-- Aggregate revenue separately by currency.
SELECT
    currency_code,
    COUNT(*) AS event_count,
    SUM(amount_decimal) AS total_amount
FROM sales_event
WHERE status = 'PAID'
GROUP BY currency_code
ORDER BY currency_code;
```

The `total_amount` result has the **unit corresponding to each `currency_code`**, not "global revenue." When adding windows or regions, include `window_start` and `region` alongside `currency_code` in the group key; never drop currency at a subtotal level and collapse all amounts into one figure.

For mass units:

```sql
-- Illustrative example; use DECIMAL with sufficient precision/scale for your DB.
SELECT
    SUM(
        CASE
            WHEN mass_unit = 'kg' THEN mass_value
            WHEN mass_unit = 'g' THEN
                mass_value / CAST(1000 AS DECIMAL(20, 3))
            ELSE NULL
        END
    ) AS total_mass_kg
FROM sales_event
WHERE status = 'PAID';
```

**Note:** `SUM` ignores `NULL` in most SQL engines. Consequently, unrecognized units falling into `ELSE NULL` can make the output **under-report mass while looking completely valid**. Before publishing totals, check the count of unrecognized `mass_unit` rows and apply rejection/quarantine policies. Division and `CAST` precision/rounding semantics vary by DBMS; verify on the target database.

When a single `quantity_value` column holds different dimensions, group by **dimension** or split columns rather than using one `CASE` expression to collapse mass and volume into a unitless "total quantity."

## 11. Batch, Streaming, and Distributed Systems: Units Must Stay Consistent

### 11.1. Batch

In bounded batches, recommended steps:

1. Read raw values, currency, unit, timestamp, and record identifier.
2. Validate required fields, parse numbers consistently, and route/reject bad records per policy.
3. Normalize measurement units to canonical units; never convert currencies without an FX contract.
4. If a reporting currency is required, lock an **FX snapshot** and apply rates at the proper effective time.
5. Deduplicate and verify reference-join cardinality to avoid double-counting.
6. Group by business key, currency/canonical unit, and window if applicable; aggregate with mergeable accumulators.
7. Reconcile against inputs, record conversion versions, and publish results.

If only per-currency totals are needed, there is no need to load all records into an in-memory `List`: read in batches and update `Map<Currency, Summary>`, so memory grows primarily with group count and required state. Even when money sums per group, ID lists for dedup or distinct sets can grow substantially and need separate bounds.

### 11.2. Streaming and Time Windows

In unbounded streams, define aggregation bounds such as `[10:00, 10:05)` windows by **event time**, rather than trying to compute an endless sum.

A state key might look like:

```text
(windowStart, region, currencyCode, canonicalUnit) -> Sum/Count
```

If FX conversion uses the rate at event time, a single window may contain events matching **multiple `rateVersion` values**. Correctness may require converting each event before aggregating, storing applied versions, or partitioning by version for reconciliation. When late events arrive, the pipeline must apply the rate effective for **event time** (if required by contract), not silently use the latest processing-time rate.

Watermarks and allowed lateness dictate when a window can finalize/purge state per policy. Accepted late events can change total money or mass and require sink updates/upserts/retractions. Unit normalization alone does not ensure exactly-once semantics: if events are replayed after failures, dedup/checkpointing and idempotent sinks are still required.

### 11.3. Distributed Systems and Partial Aggregation

`SUM` for the same currency and canonical unit can be computed locally and merged:

```text
Worker A: USD = 12.50; mass = 0.750 kg
Worker B: USD =  7.25; mass = 1.250 kg
Merge:    USD = 19.75; mass = 2.000 kg
```

```mermaid
flowchart LR
    A[Source files / events] --> B[Parse numbers + validate currency/unit]
    B --> C[Normalize units, FX per contract]
    C --> D[Filter + dedup + cardinality-safe join]
    D --> E[Partition by group key with currency/unit]
    E --> F[Partial SUM/COUNT on worker]
    F --> G[Merge by matching key and version]
    G --> H[Compute ratios/unit prices from total money and mass]
    H --> I[Sink + reconcile]
```

With `BigDecimal` and additions **without intermediate rounding**, merging partials in any order preserves the exact decimal sum within representation limits and contract bounds. Using `double` or rounding partials differently makes results depend on merge order and partition boundaries.

All workers must run identical unit rules, FX reference data, and error policies. If one worker emits `g` while another emits `kg` under the same state key, merging produces wrong results that `Math.addExact` cannot catch. When FX rules change mid-stream, control versions and plan state migration/backfill.

When one currency or region dominates traffic, that group becomes a **hot key**. You can add a partial-sharding stage before merging `SUM/COUNT`, provided currency and unit stay intact in the key; never "salt" keys in a way that mixes different units.

## 12. Verification Through Invariants and Unit Reconciliation

### 12.1. Row-Count Invariants

When every record passes through validation to a single terminal status:

```text
inputCount = validCount + invalidCount
```

Records failing currency, unit, amount parsing, missing FX, or invalid timestamps must be classified **per policy** so they are neither included in sums nor vanished from metrics. If a record has multiple errors, classification invariants must assign one primary status or define counting rules to avoid double-counting.

### 12.2. Value Invariants

For valid records in the same currency:

```text
SUM(amount of valid USD)
  = SUM(partialAmountUSD across all partitions)
  = totalAmountUSD in report
```

For converted mass:

```text
SUM(toKg(quantity_i, unit_i)) = totalMassKg
```

For **line-level** FX conversions, reconcile:

```text
SUM(convertAndRound(event_i, approvedRate_i))
  = reportedAmountInTargetCurrency
```

Never compare values converted into a reporting currency against raw multi-currency totals without accounting for exchange rates and rounding levels.

### 12.3. Required Test Scenarios

| Data or Scenario | Expected Result |
|---|---|
| `750 g + 1.25 kg` | `2.000 kg` after normalization |
| `750 Wh + 1.25 kWh` | `2.000 kWh` |
| `1 kg + 1 L` | Reject direct addition without domain density rule |
| `12.50 USD + 7.25 USD` | `19.75 USD` |
| `12.50 USD + 250000 VND` | Keep two groups or convert via approved FX |
| `0.1 + 0.2` in money representation | Exact decimal used, not `double` |
| `12.50` and `12.500` as `BigDecimal` | `compareTo == 0`; `equals` may differ |
| Amount exceeding DB column or `long` cents | Error detected, no silent wrap/truncate |
| Empty or unrecognized unit symbol | Data error raised, not silently treated as kg |
| No FX rate for `eventTime` | Never default to rate 1 or 0 |
| Two FX validity intervals match one event | Overlapping mapping caught, prevents double revenue |
| FX rate updated while batch runs | Uses locked snapshot, reproducible |
| Negative refund entry | Handled by dedicated rule, not demo's non-negative assumption |
| Work split across multiple workers | Partials merge by matching currency, unit, version |
| Event retry/replay | Contribution not added twice under dedup/idempotency |
| Late event in published window | Late-data policy applied and total updated if permitted |

### 12.4. Operational Metrics

Track record counts by currency and unit, parse/scale error counts, unit errors, transactions missing FX, overlapping FX intervals, rounding counts, rounding reconciliation deltas, FX lookup latency, state size per group/window, partition skew, consumer lag, and replay counts.

Never put `eventId` into metric labels due to high cardinality. For financial audit trails, write logs/traces to access-controlled storage.

## 13. Common Mistakes

1. **Summing every `amount` into one total** while ignoring `currencyCode`.
2. **Multiplying every currency by 100** and assuming all minor units are identical.
3. **Using `double` for money or exchange rates**, assuming tiny errors won't affect totals.
4. **Rounding differently at every stage**, causing outputs to change when batches/partitions shift.
5. **Adding `750 g` and `1.25 kg` without converting units**, or adding mass to volume.
6. **Applying today's exchange rate to historical transactions** without checking event time and reporting policy.
7. **Forgetting FX rate directionality**, confusing `VND/USD` with `USD/VND`.
8. **Summing unit prices or ratios** instead of merging numerators and denominators properly.
9. **Letting `null` into SQL `SUM` as an effective zero**, masking unit errors.
10. **Failing to store raw units and conversion versions**, making rerun differences unexplainable.
11. **Converting FX after grouping across days with different rates**, losing effective-time context.
12. **Merging partial aggregates of different currencies or units**, simply because both are `BigDecimal`.
13. **Reconciling only total money while ignoring row counts**, missing duplicates from joins or re-reads.
14. **Computing unit prices when denominator is 0**, causing division errors or meaningless outputs.

## 14. Practice Exercises

**Exercise 1 — Mass normalization.** A batch has `1200 g`, `0.8 kg`, and `250 g`. Compute the total in kilograms; explain why `1200 + 0.8 + 250` is invalid without unit conversion.

**Exercise 2 — Currencies.** A report has `15.20 USD`, `4.80 USD`, and `300000 VND`. Present the correct output when **no exchange rate is available**, and describe what metadata is needed if the report must be emitted in VND.

**Exercise 3 — Weighted unit price.** Two groups sell a product by kg: group A sells `2 kg` at `4 USD/kg`, group B sells `3 kg` at `8 USD/kg`. Compute the combined unit price, compare with the unweighted average, and explain why they differ.

**Exercise 4 — Rounding.** Given two rows `0.005 USD` and `0.005 USD`, compute the result using `HALF_UP` rounded per row to 2 decimals versus summing exact values first and rounding the total. What rounding-boundary lesson applies in distributed processing?

**Exercise 5 — Currency minor units.** Suppose a system stores all money as `long minorUnits`. Why can't you infer the monetary value of `1250` without currency and scale? Design a `record` to prevent confusion.

**Exercise 6 — SQL.** Write a query aggregating revenue by `(region, currency_code)` and mass in kg, while separately counting records with unrecognized units. Why is `SUM(CASE ... ELSE NULL END)` alone insufficient for data quality?

**Exercise 7 — Time-varying FX.** A USD invoice on day 1 uses reference rate A, and a USD invoice on day 2 uses rate B. If reporting VND revenue by occurrence date, describe the FX join step, rounding point, and metadata required for replay.

**Exercise 8 — Streaming.** In a 5-minute window, USD, VND, g, and kg events arrive out of order. Design the state key and update logic for per-currency totals and mass in kg; describe how to handle late events and retried deliveries.

**Exercise 9 — Verification.** A job receives 10,000 events: 9,800 valid, 120 missing currency, 50 bad unit, and 30 parse errors (mutually exclusive error classes). Write the row-count invariant and describe how to reconcile per-currency money totals against partial aggregates.

## 15. Key Takeaways

**No number is "self-explanatory" in data aggregation.** In DATA_PROCESSING, pair numbers with **dimension, unit, currency, timestamp, and conversion rule version**. Directly sum only quantities sharing the exact same unit; convert `g ↔ kg` or `Wh ↔ kWh` via verified factors, and convert `USD ↔ VND` only via exchange rates matching time and rounding contracts.

In Java, `BigDecimal` gives exact decimal representation, yet **does not replace** currency/unit checks, overflow prevention, rounding-point selection, or error handling. Across batch, streaming, and distributed pipelines, normalize before `groupBy`, preserve money per currency or convert with reproducible versions, retain numerators/denominators for unit prices and ratios, and reconcile **row counts, per-unit sums, and post-retry results**. A `SUM` is right only when both the arithmetic **and its units** are right.
