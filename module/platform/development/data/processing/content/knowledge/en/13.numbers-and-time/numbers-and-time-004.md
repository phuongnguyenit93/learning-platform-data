# Rounding Rules and When to Apply Them

Suppose a system charges a **2.5%** fee on each payment transaction. Three transactions of **101 VND** each have an exact fee before rounding of **2.525 VND**. If each transaction is rounded to whole VND using `HALF_UP`, each fee becomes **3 VND** and the total recorded fee is **9 VND**. If the unrounded fees are summed first and the group total is rounded once, we get **7.575 → 8 VND**. Both calculations use the exact same rate and the same rounding mode, yet they **apply rounding at different points**, producing a **1 VND discrepancy**.

Therefore, the question in a data pipeline is not just **"how do we round?"**, but also **"which quantity is rounded, to what precision, at which step, and which result has legal/business authority?"**. Choosing the wrong point can cause normalization, transformation, joining, grouping, and aggregation to skew revenue, fees, taxes, exchange rates, or statistics even when the program throws no errors.

This lesson belongs to the **Numbers and Time** chapter of the **DATA_PROCESSING** module. We will use Java 17, Java Collections, and the Stream API to design rounding rules and batch reconciliation; then examine streaming, distributed processing, time windows, state, backpressure, failures, and correctness under replay.

## 1. Rounding Is a Business Decision, Not Mere Formatting

**Rounding** maps a higher-precision value into an allowed precision domain according to a rule for choosing the retained digits. For example:

```text
Exact value:       2.525 VND
Output unit:       1 VND
Rule:              HALF_UP
Value after round: 3 VND
```

Conversely, rendering `2.525` as `"2,53"` in a UI is **only formatting** as long as calculations continue using `2.525`. Once the display string is written back into data or used as input to a subsequent addition, "display-only" becomes **a genuine loss of precision**.

| Concept | Example | Meaning |
| --- | --- | --- |
| **Internal exact value** | `2.525` | Used for calculations per defined formula and precision |
| **Measurement unit** | `VND`, `USD`, seconds, milliseconds | Identifies the **quantity** before applying precision rules |
| **Scale** | Two digits after decimal point: `12.34` | Number of fractional digits in `BigDecimal` |
| **Precision** | `123.45` has 5 significant digits | Total significant digits in `BigDecimal` |
| **Rounding mode** | `HALF_UP`, `HALF_EVEN`, `DOWN` | Rule for choosing between the two sides of a threshold |
| **Rounding point** | After each fee line or after group total | **When** rounding is applied in the pipeline |
| **Posted/settled value** | Fee on invoice: 3 VND | May act as a binding input for downstream steps |

**No single rounding method is right for every domain.** Taxes, payments, banking, accounting, settlement reconciliation, analytics metrics, and display UIs may all mandate different rules. Rules must be defined in the contract and aligned with the business, never inferred from field names or library defaults.

### 1.1. Rounding, Truncating, and Flooring Are Not the Same

In Java:

- `RoundingMode.DOWN` moves **toward 0**, not "toward negative infinity."
- `RoundingMode.FLOOR` moves **toward negative infinity**.
- `RoundingMode.CEILING` moves **toward positive infinity**.
- `RoundingMode.UP` moves **away from 0**.

This distinction is especially critical for **negative values** such as refunds or balance adjustments. For instance, `-2.9` rounded to an integer yields `-2` with `DOWN`, but `-3` with `FLOOR`.

### 1.2. Rounding Point Must Accompany Units

`amountVnd=1500` is an amount in VND; `rate=0.025` is a 2.5% rate; `feeExact=37.500 VND` is the resulting monetary fee after multiplication. Rounding `rate` to two decimal places before multiplying (`0.025 → 0.03`) **differs from** rounding `feeExact` to whole VND after multiplying.

The contract must specify:

1. Units and value domain of **inputs**;
2. **Intermediate** formulas and retained precision;
3. Unit/scale of **business-binding outputs**;
4. Rounding mode;
5. Rounding point (line, group, invoice, day, posting time, or display time);
6. Allocation rules for rounding differences and how reconciliation works.

## 2. Rounding Modes of `RoundingMode`

Java provides `java.math.RoundingMode`. The table below illustrates **rounding to integers**:

| Mode | Meaning | `+2.5` | `-2.5` | `+2.9` | `-2.9` |
| --- | --- | ---: | ---: | ---: | ---: |
| `UP` | Always away from 0 when discarding nonzero fraction | 3 | -3 | 3 | -3 |
| `DOWN` | Always toward 0 | 2 | -2 | 2 | -2 |
| `CEILING` | Toward positive infinity | 3 | -2 | 3 | -2 |
| `FLOOR` | Toward negative infinity | 2 | -3 | 2 | -3 |
| `HALF_UP` | Nearest; on exact tie, away from 0 | 3 | -3 | 3 | -3 |
| `HALF_DOWN` | Nearest; on exact tie, toward 0 | 2 | -2 | 3 | -3 |
| `HALF_EVEN` | Nearest; on exact tie, pick even retained digit | 2 | -2 | 3 | -3 |
| `UNNECESSARY` | Forbid rounding if any discarded digit is nonzero | Error | Error | Error | Error |

`HALF_EVEN` is also known as *banker's rounding*, though the name **does not imply every bank is required to use it**. For example, `2.5 → 2` and `3.5 → 4` with `HALF_EVEN`, because on an exact half it chooses the nearest even integer. `HALF_UP` gives `2.5 → 3` and `3.5 → 4`.

Java 17 example:

```java
import java.math.BigDecimal;
import java.math.RoundingMode;

BigDecimal x = new BigDecimal("2.5");
System.out.println(x.setScale(0, RoundingMode.HALF_UP));   // 3
System.out.println(x.setScale(0, RoundingMode.HALF_EVEN)); // 2
System.out.println(new BigDecimal("3.5")
    .setScale(0, RoundingMode.HALF_EVEN));                  // 4
System.out.println(new BigDecimal("-2.9")
    .setScale(0, RoundingMode.DOWN));                       // -2
System.out.println(new BigDecimal("-2.9")
    .setScale(0, RoundingMode.FLOOR));                      // -3
```

"Exact half" is relative **to the unit of the retained digit**, not merely `.5`. Rounding to **two decimal places**:

```text
Value    Mode        Result
1.005    HALF_UP     1.01
1.005    HALF_EVEN   1.00
1.015    HALF_EVEN   1.02
-1.005   HALF_UP    -1.01
-1.005   HALF_EVEN  -1.00  (numeric value equals -1)
```

Mode selection is part of the contract; avoid calls without an explicit mode when division has no finite decimal representation.

## 3. Numbers in Java: `double`, `long`, and `BigDecimal`

### 3.1. `double` Does Not Exactly Represent Most Decimals

Binary floating-point numbers like `double` typically cannot represent `0.1` or `0.2` exactly:

```java
System.out.println(0.1 + 0.2); // 0.30000000000000004
```

This is a property of floating-point representation, **not a Java bug**. `double` works well for many scientific statistics, measurements, and error-tolerant computations, but should not be used by default for money requiring exact per-unit reconciliation.

For decimal data from sources, prefer:

```java
BigDecimal a = new BigDecimal("0.1");
BigDecimal b = new BigDecimal("0.2");
BigDecimal exact = a.add(b);
System.out.println(exact); // 0.3
```

**Do not use `new BigDecimal(0.1)` to represent exact decimal 0.1:** the `double` constructor captures the approximated binary value. `BigDecimal.valueOf(0.1)` usually produces the expected decimal representation via `Double.toString`, yet it is still best to **parse the original string per contract** so no prior information is lost.

### 3.2. Integers in the Minor Unit

If the system accepts only whole VND, `long amountVnd` can be simple and exact **within non-overflow bounds**. If managing USD with two decimal digits, integer cents can be used. However:

- Multiplying by fee rates, taxes, or exchange rates can produce **sub-unit fractions**.
- `long` is bounded; large sums or products can overflow. Java provides `Math.addExact` and `Math.multiplyExact` to detect overflow.
- When large intermediate decimals or exact rates are needed, use `BigDecimal` with scale/rounding policies.

**Do not mix units**: 100 cents and 100 USD cannot be summed directly just because both are integers. Keep `currency` and `unit` in models, group keys, or schemas.

### 3.3. `scale` Differs from `precision`

```java
BigDecimal n = new BigDecimal("123.4500");
System.out.println(n.scale());     // 4: four digits after decimal point
System.out.println(n.precision()); // 7: seven significant digits
```

`setScale(2, mode)` sets **the number of decimal places**. `MathContext(4, mode)` sets **at most four significant digits** for operations using that context, not "keep four digits after the decimal point." They solve different requirements.

```java
import java.math.MathContext;
import java.math.RoundingMode;

BigDecimal x = new BigDecimal("123.456");
System.out.println(x.setScale(2, RoundingMode.HALF_UP)); // 123.46
System.out.println(x.round(
    new MathContext(4, RoundingMode.HALF_UP)));            // 123.5
```

`BigDecimal.equals` checks scale as well: `new BigDecimal("1.0").equals(new BigDecimal("1.00"))` is `false`, whereas `compareTo(...) == 0` is `true`. When comparing monetary values across equivalent scales, consider `compareTo`; when comparing **data representations** or enforcing fixed-scale schemas, `equals` may be required.

## 4. When in the Pipeline Should Rounding Happen?

Consider a pipeline with payment sources, a fee rate table, joins, and daily reports:

```mermaid
flowchart LR
    A["Raw amount, rate, eventTime"] --> B["Parse + validate, do not guess numbers"]
    B --> C["Normalize units, timestamp"]
    C --> D["Join rates and business rules"]
    D --> E["Compute exact value"]
    E --> F{"At which level does contract finalize?"}
    F -->|"Per line"| G["Round line; store settled fee"]
    F -->|"Per group"| H["Keep precision; group/sum; round group"]
    G --> I["Reconcile + write output"]
    H --> I
    I --> J["Separate display formatting"]
```

| Processing Stage | Should You Round? | Example / Decision |
| --- | --- | --- |
| **Reading source data** | Not arbitrarily | `"2.525"` must not silently become `"3"` before validation |
| **Parsing and type normalization** | Only per source schema/contract | Whole VND unit: `"12.5"` may be rejected rather than coerced |
| **Unit conversion** | Usually keep intermediate exactness | `kg → g`, `USD → VND`: retain exchange rate and version |
| **Multiplying by rate** | Keep precision per formula | `101 × 0.025 = 2.525 VND` |
| **Posting fee on each transaction/invoice** | Yes, if business finalizes per line | Each fee is whole VND, `2.525 → 3` |
| **Grouping and aggregation** | Depends on previously finalized quantity | Sum posted fees or sum raw fees then finalize group |
| **Computing averages** | Usually after summing `sum/count` | Do not average already-rounded averages |
| **Writing reports/exports** | Per agreed output standard | Store both exact and rounded values if reconciliation needs both |
| **Display** | Per UI formatting; do not write back as calculation source | `1,234.567` may display as `1,234.57` while calculations use exact |

**Two different contracts:**

**Contract A — per-transaction fee collection.** Each fee must be whole VND at posting time. Once settled:

```text
feePosted_i = round(amount_i * rate_i)
dailyPostedFee = sum(feePosted_i)
```

This is correct when each **collected fee** is the binding source of record. Never replace the posted total with `round(sum(amount_i * rate_i))` if they differ.

**Contract B — fee calculated once on the group total.** No individual fees are collected; the system determines the fee on the aggregate base:

```text
groupExactFee = sum(amount_i * rate_i)
groupFee = round(groupExactFee)
```

This is correct when the fee is settled at the **group/period level**, not per transaction.

With the same data and same `HALF_UP`, the two metrics **do not have to match**. A difference is not always an "algorithm bug"; it can reflect two distinct contracts. The real mistake is **not stating which contract is in use**, or changing the rounding point without changing the metric version.

## 5. Example of Discrepancy from Early Rounding

Suppose three valid, independent events each have amount `101 VND` and a `2.5%` fee.

| Event | Base Amount | Unrounded Fee | Line-Rounded Fee `HALF_UP` |
| --- | ---: | ---: | ---: |
| E1 | 101 | 2.525 | 3 |
| E2 | 101 | 2.525 | 3 |
| E3 | 101 | 2.525 | 3 |
| **Total** | **303** | **7.575** | **9** |

If rounding **after group sum**:

```text
round(2.525 + 2.525 + 2.525) = round(7.575) = 8 VND
```

If rounding **per row before summing**:

```text
round(2.525) + round(2.525) + round(2.525)
= 3 + 3 + 3 = 9 VND
```

The discrepancy can be expressed as:

\[
\sum_{i=1}^n Q(x_i) \ne Q\left(\sum_{i=1}^n x_i\right)
\]

where `Q` is the rounding operator. `≠` means **not guaranteed to be equal**, not that they always differ. Rounding **does not distribute over addition**.

### 5.1. Double Rounding

Even with **a single value**, rounding through multiple scales can differ from rounding directly:

```text
Original value: 2.45

Directly to integer HALF_UP:
    2.45 -> 2

To one decimal place then to integer HALF_UP:
    2.45 -> 2.5 -> 3
```

Therefore, if the required output is whole VND, **do not round to one decimal place at an intermediate step** unless the contract explicitly mandates that step. With `BigDecimal`, values support exact arithmetic within their finite decimal scope, though division may force choosing a precision level.

### 5.2. Sum of Rounded Groups Can Differ from Rounding the Global Sum

Suppose two groups have exact fee values of `0.6` and `0.6` VND, rounded per group using `HALF_UP`:

```text
sum(round(groupFee)) = round(0.6) + round(0.6) = 1 + 1 = 2
round(sum(groupFee)) = round(0.6 + 0.6) = round(1.2) = 1
```

If a dashboard needs the total to equal **the sum of posted items**, it must sum the settled values. If a dashboard displays a single system-wide fee settled once, it must compute the fee at the system-wide level. Both cannot be expected to match without a **residual allocation** mechanism.

## 6. Java 17: Comparing Per-Transaction Rounding and Per-Group Rounding

Complete example illustrating:

1. Validating and normalizing `eventId`, `customerId`, `status`, `amountVnd`, and `eventTime`.
2. Deduplicating identical events from a source. Same `eventId` with different normalized payload is quarantined.
3. Joining with snapshot `customerId → segment`, computing calendar date in `Asia/Ho_Chi_Minh`.
4. Accepting only `PAID` status; `CANCELLED` is valid data excluded from the metric.
5. Computing **exact** fee `amountVnd × 0.025`, sum of **line-rounded** fees, and **group-rounded** fee after grouping.
6. Reconciling received deliveries, group counts, base amounts, exact fees, and the delta between the two contracts.

In this example, **input VND is an integer**, while **intermediate fees can have fractional VND**. This distinguishes valid source data from multiplication results that must be rounded before posting to an integer settlement unit.

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.Instant;
import java.time.LocalDate;
import java.time.OffsetDateTime;
import java.time.ZoneId;
import java.time.format.DateTimeParseException;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.TreeMap;
import java.util.stream.Collector;
import java.util.stream.Collectors;

public class RoundingPointDemo {
    record RawEvent(String sourceRef, String eventId, String customerId,
                    String status, String amountVnd, String eventTime) {}

    record Event(String eventId, String customerId, String status,
                 BigDecimal amountVnd, Instant eventTime,
                 LocalDate businessDay, String segment) {}

    record GroupKey(LocalDate day, String segment)
            implements Comparable<GroupKey> {
        @Override
        public int compareTo(GroupKey other) {
            int d = day.compareTo(other.day);
            return d != 0 ? d : segment.compareTo(other.segment);
        }
    }

    record Audit(String sourceRef, String decision, String reason) {}

    static final class DataProblem extends RuntimeException {
        DataProblem(String code) { super(code); }
    }

    // Illustrative policy: 2.5% rate, settled fee rounded to whole VND.
    static final BigDecimal FEE_RATE = new BigDecimal("0.025");
    static final RoundingMode MODE = RoundingMode.HALF_UP;
    static final ZoneId REPORT_ZONE = ZoneId.of("Asia/Ho_Chi_Minh");

    static String required(String text, String code) {
        if (text == null || text.isBlank()) throw new DataProblem(code);
        return text.trim();
    }

    static Event normalize(RawEvent raw, Map<String, String> segments) {
        String id = required(raw.eventId(), "MISSING_EVENT_ID");
        String customer = required(raw.customerId(), "MISSING_CUSTOMER");
        String status = required(raw.status(), "MISSING_STATUS")
                .toUpperCase(Locale.ROOT);
        if (!status.equals("PAID") && !status.equals("CANCELLED")) {
            throw new DataProblem("INVALID_STATUS");
        }

        String amountText = required(raw.amountVnd(), "MISSING_AMOUNT");
        if (!amountText.matches("[0-9]+")) {
            throw new DataProblem("INVALID_AMOUNT");
        }
        BigDecimal amount = new BigDecimal(amountText);

        Instant when;
        try {
            when = OffsetDateTime.parse(
                required(raw.eventTime(), "MISSING_TIMESTAMP")
            ).toInstant();
        } catch (DateTimeParseException ex) {
            throw new DataProblem("INVALID_TIMESTAMP");
        }

        String segment = segments.get(customer);
        if (segment == null) {
            throw new DataProblem("UNKNOWN_CUSTOMER");
        }
        return new Event(id, customer, status, amount, when,
                when.atZone(REPORT_ZONE).toLocalDate(), segment);
    }

    static BigDecimal exactFee(Event event) {
        // BigDecimal multiplication without forcing rounding before summing.
        return event.amountVnd().multiply(FEE_RATE);
    }

    static BigDecimal feeRoundedPerLine(Event event) {
        return exactFee(event).setScale(0, MODE);
    }

    static final class FeeStats {
        long count;
        BigDecimal baseAmount = BigDecimal.ZERO;
        BigDecimal exactTotalFee = BigDecimal.ZERO;
        BigDecimal roundedLineTotal = BigDecimal.ZERO;

        void add(Event event) {
            count++;
            baseAmount = baseAmount.add(event.amountVnd());
            exactTotalFee = exactTotalFee.add(exactFee(event));
            roundedLineTotal = roundedLineTotal.add(
                feeRoundedPerLine(event));
        }

        FeeStats merge(FeeStats other) {
            count += other.count;
            baseAmount = baseAmount.add(other.baseAmount);
            exactTotalFee = exactTotalFee.add(other.exactTotalFee);
            roundedLineTotal = roundedLineTotal.add(other.roundedLineTotal);
            return this;
        }

        BigDecimal roundedAfterGroup() {
            return exactTotalFee.setScale(0, MODE);
        }

        BigDecimal difference() {
            return roundedLineTotal.subtract(roundedAfterGroup());
        }
    }

    public static void main(String[] args) {
        Map<String, String> segments = Map.of(
            "C1", "VIP", "C2", "NEW"
        );
        List<RawEvent> received = List.of(
            new RawEvent("orders#1", "E1", "C1", "PAID", "101",
                    "2026-11-28T17:05:00Z"),
            new RawEvent("orders#2", "E2", "C1", " paid ", "101",
                    "2026-11-29T00:10:00+07:00"),
            new RawEvent("orders#3", "E3", "C1", "PAID", "101",
                    "2026-11-29T00:15:00+07:00"),
            new RawEvent("orders#4", "E4", "C2", "PAID", "199",
                    "2026-11-28T16:30:00Z"),
            new RawEvent("orders#5", "E5", "C1", "CANCELLED", "500",
                    "2026-11-29T00:30:00+07:00"),
            new RawEvent("orders#6", "E2", "C1", "PAID", "101",
                    "2026-11-28T17:10:00Z"), // duplicate
            new RawEvent("orders#7", "E6", "C2", "PAID", "12.5",
                    "2026-11-29T00:40:00+07:00"), // invalid input
            new RawEvent("orders#8", "E7", "C9", "PAID", "30",
                    "2026-11-29T00:45:00+07:00"), // missing reference
            new RawEvent("orders#9", "E4", "C2", "PAID", "299",
                    "2026-11-28T16:30:00Z") // same ID, different amount
        );

        Map<String, Event> uniqueById = new LinkedHashMap<>();
        List<Audit> audit = new ArrayList<>();
        for (RawEvent raw : received) {
            Event event;
            try {
                event = normalize(raw, segments);
            } catch (DataProblem ex) {
                audit.add(new Audit(raw.sourceRef(),
                        "REJECTED", ex.getMessage()));
                continue;
            }

            Event old = uniqueById.putIfAbsent(event.eventId(), event);
            if (old == null) {
                audit.add(new Audit(raw.sourceRef(),
                        "ACCEPTED", "VALID_UNIQUE"));
            } else if (old.equals(event)) {
                audit.add(new Audit(raw.sourceRef(),
                        "DUPLICATE", "SAME_EVENT"));
            } else {
                audit.add(new Audit(raw.sourceRef(),
                        "REJECTED", "CONFLICTING_EVENT_ID"));
            }
        }

        List<Event> included = uniqueById.values().stream()
            .filter(e -> e.status().equals("PAID"))
            .toList();
        long excluded = uniqueById.size() - included.size();

        Map<GroupKey, FeeStats> feesByGroup = included.stream()
            .collect(Collectors.groupingBy(
                e -> new GroupKey(e.businessDay(), e.segment()),
                TreeMap::new,
                Collector.of(FeeStats::new, FeeStats::add, FeeStats::merge)
            ));

        long accepted = audit.stream()
            .filter(a -> a.decision().equals("ACCEPTED")).count();
        long duplicate = audit.stream()
            .filter(a -> a.decision().equals("DUPLICATE")).count();
        long rejected = audit.stream()
            .filter(a -> a.decision().equals("REJECTED")).count();

        BigDecimal sourceBase = included.stream()
            .map(Event::amountVnd)
            .reduce(BigDecimal.ZERO, BigDecimal::add);
        BigDecimal sourceExactFee = included.stream()
            .map(RoundingPointDemo::exactFee)
            .reduce(BigDecimal.ZERO, BigDecimal::add);
        BigDecimal sourceRoundedLines = included.stream()
            .map(RoundingPointDemo::feeRoundedPerLine)
            .reduce(BigDecimal.ZERO, BigDecimal::add);

        long groupedCount = feesByGroup.values().stream()
            .mapToLong(s -> s.count).sum();
        BigDecimal groupedBase = feesByGroup.values().stream()
            .map(s -> s.baseAmount)
            .reduce(BigDecimal.ZERO, BigDecimal::add);
        BigDecimal groupedExactFee = feesByGroup.values().stream()
            .map(s -> s.exactTotalFee)
            .reduce(BigDecimal.ZERO, BigDecimal::add);
        BigDecimal groupedRoundedLines = feesByGroup.values().stream()
            .map(s -> s.roundedLineTotal)
            .reduce(BigDecimal.ZERO, BigDecimal::add);
        BigDecimal roundedAfterGroups = feesByGroup.values().stream()
            .map(FeeStats::roundedAfterGroup)
            .reduce(BigDecimal.ZERO, BigDecimal::add);

        if (received.size() != audit.size()
                || received.size() != accepted + duplicate + rejected
                || accepted != uniqueById.size()
                || accepted != included.size() + excluded
                || groupedCount != included.size()
                || groupedBase.compareTo(sourceBase) != 0
                || groupedExactFee.compareTo(sourceExactFee) != 0
                || groupedRoundedLines.compareTo(sourceRoundedLines) != 0) {
            throw new IllegalStateException("RECONCILIATION_FAILED");
        }

        feesByGroup.forEach((key, stat) -> System.out.printf(
            "%s | %s | count=%d base=%s feeExact=%s "
            + "feeAtLine=%s feeAtGroup=%s delta=%s%n",
            key.day(), key.segment(), stat.count,
            stat.baseAmount.toPlainString(),
            stat.exactTotalFee.toPlainString(),
            stat.roundedLineTotal.toPlainString(),
            stat.roundedAfterGroup().toPlainString(),
            stat.difference().toPlainString()
        ));
        System.out.printf(
            "received=%d accepted=%d duplicate=%d rejected=%d "
            + "included=%d excluded=%d base=%s "
            + "feeExact=%s lineTotal=%s groupRoundedTotal=%s%n",
            received.size(), accepted, duplicate, rejected,
            included.size(), excluded,
            groupedBase.toPlainString(),
            groupedExactFee.toPlainString(),
            groupedRoundedLines.toPlainString(),
            roundedAfterGroups.toPlainString()
        );
    }
}
```

**Expected output:**

```text
2026-11-28 | NEW | count=1 base=199 feeExact=4.975 feeAtLine=5 feeAtGroup=5 delta=0
2026-11-29 | VIP | count=3 base=303 feeExact=7.575 feeAtLine=9 feeAtGroup=8 delta=1
received=9 accepted=5 duplicate=1 rejected=3 included=4 excluded=1 base=502 feeExact=12.550 lineTotal=14 groupRoundedTotal=13
```

**Explanation:**

- `E1`, `E2`, `E3` belong to group `2026-11-29/VIP`: same exact fee `2.525`. Summing line-rounded fees gives **9 VND**; summing exact and rounding at group gives **8 VND**.
- `E4` belongs to `2026-11-28/NEW`: base amount 199 VND, exact fee `4.975`, both line and group rounding give 5 VND.
- `E5` is valid but `CANCELLED`, so it is excluded from fee metrics. `E2` is resent in UTC matching the earlier instant, so it is a `DUPLICATE` and does not increase money.
- `E6` is rejected because input amount has decimals violating the whole-VND schema; `E7` has no customer in the snapshot; the second delivery of `E4` conflicts in ID and amount, so it is rejected.
- There are **9 received deliveries = 5 unique events + 1 duplicate delivery + 3 rejections**. Among the 5 valid events, **4 PAID + 1 CANCELLED**. Total PAID base amount is **502 VND**, exact fee **12.550 VND**, line-rounded fee total **14 VND**, and sum of group-rounded fees **13 VND**.

**Key point:** The program **does not claim 14 is wrong and 13 is right**. If the system posted fees of 3, 3, 3, 5 VND per transaction, then 14 VND is the sum of posted charges. If the contract calculates fees once per `GroupKey`, 13 VND is the group result. Consumers must select the right metric, accompanied by `roundingPolicyVersion` and settlement point.

### 6.1. Why Use a Custom `Collector`?

`FeeStats` retains **three pieces of information**: base amount, exact fee, and total line-rounded fee. `add` updates one event, while `merge` combines partial results. From `exactTotalFee`, we can round at the group level at any time.

If you kept only `roundedLineTotal`, **you could not accurately recover `exactTotalFee`** to recompute the group rounding policy. If you kept only `exactTotalFee`, **you could not compute the exact sum of line-settled fees** without each rounded fee or equivalent state. Hence, state must be designed around the **output data contract**, not merely one numeric type and one addition operator.

In the example, `Collector` uses a mutable object per group. It can merge partial results, but you should never place real ledger-posting side effects directly inside `add` or `merge`: retries, parallelism, and mid-run failures can repeat side effects.

## 7. Rounding During Division, Multiplication, Allocation, and Averaging

### 7.1. Division May Not Terminate in Base 10

```java
BigDecimal one = BigDecimal.ONE;
BigDecimal three = new BigDecimal("3");

// one.divide(three) throws ArithmeticException
// because 1/3 has no exact finite decimal representation.
BigDecimal third = one.divide(
    three, 6, RoundingMode.HALF_EVEN
); // 0.333333
```

Six decimal places here is a **computational assumption**, not automatically appropriate for every problem. If division produces an **intermediate ratio**, rounding to 6 digits and multiplying by large revenue can introduce substantial error. Intermediate precision must be determined by analyzing the contract and tolerable error.

If policy is "round final output to whole currency," avoid rounding intermediate ratios arbitrarily before computing, especially when rational arithmetic/minor units or high-precision `BigDecimal` can be used.

### 7.2. Averages Must Be Computed from Sum and Count

Suppose group A has `count=2, sum=100 VND` and group B has `count=8, sum=800 VND`. The overall average is:

```text
correctAvg = (100 + 800) / (2 + 8) = 90 VND
wrongAvg   = (round(100/2) + round(800/8)) / 2 = 75 VND
```

Retain `(sum, count)` during parallel or distributed processing, then divide and round `average` **once at the metric emission boundary**. When denominator is 0, the average is undefined; do not substitute `0` unless business rules explicitly state so.

### 7.3. Money Allocation Must Preserve the Settled Total

A settled total of **100 VND** must be split equally among three parties. Exact division gives `33.333... VND` each, which cannot be posted as thirds if the ledger accepts only whole VND. If each share is rounded `HALF_UP` independently, each gets 33 VND, totaling **99 VND** and **losing 1 VND**.

One contract-compliant allocation method is **integer division first, distributing remainder in a deterministic order**:

```text
total = 100 VND, people = 3
base  = 100 / 3 = 33 VND
remainder = 100 % 3 = 1 VND

allocation = [34, 33, 33] VND
sum(allocation) = 100 VND
```

With unequal weights, the *largest remainder* method can be used: compute exact shares, take integer parts per policy, then distribute remaining units by **largest fractional remainder** with a reproducible tie-breaker. Specify how negative values, weights, ties, and currency units are handled.

**Never use this allocation algorithm to alter independently settled invoices or fees** if business regulations mandate otherwise. Allocation is a dedicated part of the contract, not a trick to force arbitrary roundings to "match."

## 8. Time Data Also Has "Precision and Application Point"

Timezones and time rounding are related but **not the same operation**. `2026-11-28T17:05:00Z` and `2026-11-29T00:05:00+07:00` are the **same `Instant`**; converting an offset to UTC neither rounds nor shifts the instant.

However, when normalizing timestamp precision, distinguish:

| Operation | Meaning | Risk |
| --- | --- | --- |
| Parse timestamp with offset | Determines `Instant` | Missing offset/zone makes instant ambiguous |
| `truncatedTo(SECONDS)` | Drops sub-second fraction | Collapses distinct instants into the same second |
| Round to nearest second | Moves to previous/next second per rule | Can push across window or day boundaries |
| Compute `businessDay` via `ZoneId` | Picks business calendar date | Taking date from UTC instead of specified zone misgroups |
| Compute `windowStart` via floor | Determines window with half-open bounds | Nearest-rounding can shift event into next window |

Example: 5-minute window `[10:00, 10:05)` by **event time**. An event at `10:04:59.800` belongs to this window. If you first **round the timestamp to the nearest second**, it becomes `10:05:00` and gets placed into `[10:05,10:10)` — misgrouping it over just 200 milliseconds.

Instead of rounding timestamps first, derive window keys directly from the original `Instant`:

```java
import java.time.Instant;

static Instant fiveMinuteWindowStart(Instant when) {
    long seconds = when.getEpochSecond();
    long widthSeconds = 5L * 60;
    long windowStart = Math.floorDiv(seconds, widthSeconds)
        * widthSeconds;
    return Instant.ofEpochSecond(windowStart);
}
```

This snippet uses `floorDiv` to handle timestamps prior to the 1970 epoch as well; it does not round to the nearest window. Windows take the form **`[start, end)`**, including `start` and excluding `end`. For **local calendar day** windows, use `LocalDate` and the business `ZoneId`: days in DST zones are not always 24 real hours long.

If inputs are epoch milliseconds or nanoseconds, state the unit/precision clearly; **truncating precision** before windowing requires explicit policy and testing near boundaries.

## 9. Rounding in Batch, Streaming, and Distributed Processing

### 9.1. Batch: Locking Dataset Scope and Formula Version

Bounded batches compute over a locked input snapshot. Each report should record:

- `inputSnapshot` or file/offset range;
- `schemaVersion`, currency unit, `rateVersion`, `roundingPolicyVersion`;
- `roundingMode`, `scale` or quantization step, rounding level (line/group/global);
- `referenceSnapshot` if fee rates or segments come from reference tables;
- `businessZone` and date/window selection rules;
- `outputVersion`, publication status, and reconciliation results.

If a rate changes from `0.025` to `0.030`, or from `HALF_UP` to `HALF_EVEN`, **do not silently overwrite historical results**: establish recomputation rules, new versions, delta comparisons, and business approval.

A rerun must distinguish **settled historical figures** from **what-if analytics under new policy**, especially when individual cash flows were posted transactions.

### 9.2. Distributed: Round After Merging When Contract Rounds by Group

Suppose two workers compute the same `GroupKey` and each worker has an exact fee of `1.6 VND`. If each worker rounds `HALF_UP` before sending partial results:

```text
round(1.6) + round(1.6) = 2 + 2 = 4 VND
```

Yet if the contract rounds **once at the global group level**:

```text
round(1.6 + 1.6) = round(3.2) = 3 VND
```

Therefore, in distributed processing:

1. Normalize units and identifiers under the same contract.
2. Workers retain **`BigDecimal exactSum`** or sufficient mergeable state instead of sending worker-rounded numbers.
3. Shuffle/merge by group key to get the **global sum**.
4. Round **once at the designated point** and write versioned output.

If the contract settles fees **per transaction**, workers sum the posted `lineRoundedFee` amounts of each recorded transaction; never switch to group rounding just to "reduce rounding error."

```mermaid
flowchart LR
    S["Valid, deduplicated events"] --> A["Worker A: exact partial sum"]
    S --> B["Worker B: exact partial sum"]
    A --> C["Merge by GroupKey"]
    B --> C
    C --> D["Round at group level"]
    D --> E["Write output + reconcile"]
```

With `double`, different addition orders across workers can change trailing digits; near rounding thresholds, tiny errors can still flip the rounded result. Use `BigDecimal`/integers in appropriate units and avoid partial rounding to improve reproducibility. All workers must share identical scale, precision, mode, and rate version.

### 9.3. Streaming: State and Updating Rounded Results

In continuous streams, group/window totals update incrementally. If fees are rounded at the **5-minute window** level, maintain state as **exact fee per window key**, add eligible events, and round only when emitting result snapshots. When a late event arrives, the exact value changes; **recompute the rounded result** and upsert by `windowKey`.

Example:

```text
Window [10:00, 10:05), prior exactFee = 7.575, rounded = 8
Late event arrives:         added exactFee = 2.525
Window exactFee after = 10.100, rounded = 10
```

This **replaces the result 8 with 10**, rather than arbitrarily "adding the rounded increment." If a consumer sums both the old snapshot 8 and new snapshot 10, numbers are doubled. Sinks need keys and update versions; consumers must know whether emissions are **current state** or **change deltas**.

If a source sends a correction/revision or cancellation, **retract the exact prior contribution** and add the new value. Under per-line settled rounding contracts, amending a transaction may require an adjustment entry instead of overwriting history; you cannot simply apply analytics-style summation if ledger policy forbids it.

**Watermarks** signal event-time progress, not an absolute guarantee that no older data remains. Allowed lateness, state retention, `PRELIMINARY/FINAL` publication timing, and recomputation policies must be explicit. If an event arrives after state cleanup, controlled batch backfill or quarantine routing is needed.

### 9.4. Checkpointing, Backpressure, and Infrastructure Failures

If a worker updates a fee total and crashes before committing offsets, the same `eventId` may be replayed; coordinate stable identifiers, state/checkpoints, and idempotent/transactional sinks so events are not added twice. Numeric parse errors and invalid rates should be quarantined with reason codes; reference-store or sink connection errors are infrastructure failures that require retries/halting rather than blaming individual transactions.

Incoming data arriving faster than processing capacity builds backlog. Use **backpressure**, bounded buffers, state-store spilling, and worker scaling; **never sacrifice precision or drop financial events for throughput** without explicit contract approval.

## 10. Reconciliation, Audit Trail, and Arithmetic Invariants

A pipeline can use `BigDecimal` with the right type yet still produce wrong metrics if records are dropped, joins duplicate rows, or rounding happens at the wrong step. Verify:

| Invariant | How to Verify |
| --- | --- |
| **Received deliveries** | `received = acceptedUnique + duplicateDeliveries + rejected` when branches are mutually exclusive |
| **Business filtering** | `acceptedUnique = includedByRule + excludedByRule` |
| **No join duplication** | Each metric event matches expected multiplicity per contract |
| **Base amount conservation** | `sum(group.base) = sum(included.amount)` |
| **Exact fee** | `sum(group.exactFee) = sum(included.amount × rate)` when rate/version is consistent |
| **Line-settled fee** | `sum(group.lineRoundedFee) = sum(round(each line fee))` |
| **Group-settled fee** | `groupRoundedFee[g] = round(groupExactFee[g])` |
| **Explainable delta** | `roundingDelta[g] = lineRoundedFee[g] - groupRoundedFee[g]` |
| **No uncontracted double rounding** | Check scale/precision sequence and calculation version |
| **Post-retry invariance** | Same event ID does not change contribution count after replay |

**Do not assert a false invariant like** `sum(round(group exact)) = round(sum(all group exact))` when the contract has no allocation/adjustment step. Those two expressions can legitimately differ.

For money, `BigDecimal.compareTo(...) == 0` compares values across potentially different scales; checking **canonical scale** is separate (e.g., settled whole VND must have scale 0 per contract). For rates/fees, store `sourceRef`, `formulaVersion`, `rateVersion`, `roundingMode`, rounding level, allowed exact/posted values, and `outputVersion` to trace discrepancies.

### Useful Operational Metrics

| Metric | Meaning |
| --- | --- |
| `rounding_delta_by_group` | Difference between the two rounding methods for monitoring or contract allocation |
| `rounding_boundary_count` | Calculations near rounding midpoints that may be precision-sensitive |
| `invalid_amount_count` | Records with invalid unit/scale/amount |
| `rate_version_mismatch_count` | Events applying fee rates inconsistent with rule version |
| `duplicate_count` | Redeliveries prevented from inflating fee totals on retry |
| `late_event_count` | Late events altering previously emitted groups/windows |
| `checkpoint_lag`, `backlog` | Tracks lag and incomplete state to avoid premature `FINAL` publication |

## 11. Common Mistakes

| Mistake | Consequence | Solution |
| --- | --- | --- |
| Parsing money as `double` then rounding via binary floating point | Drift near 0.5-unit midpoints | Parse `BigDecimal` from strings with explicit mode |
| Using `new BigDecimal(0.1)` | Imports binary error into decimal model | `new BigDecimal("0.1")` or parse directly from source |
| Rounding rates before multiplying | Loses rate precision; error scales with large amounts | Retain rate at approved precision |
| Rounding each worker partial when contract rounds by group | Distributed sum depends on partition/worker count | Merge exact values then round at group |
| Rounding each line when fee is settled once per invoice | Total fee diverges from invoice contract | Settle at invoice level or allocate per rules |
| Rounding group sum when fees were collected per transaction | Fails to match posted ledger | Sum per-line settled posted amounts |
| Treating `MathContext` as digits after decimal point | Output scale differs from expectation | Distinguish significant digits from decimal places |
| Averaging already-rounded averages | Overall average loses proper weighting | Merge `sum/count`, divide/round at end |
| Switching `HALF_UP` to `HALF_EVEN` without versioning | Historical reports change untraceably | Version policy and recompute in a controlled manner |
| Rounding timestamps before creating windows | Boundary events fall into wrong window | Derive window keys from original event time using floor/bounds |
| Adding streaming updates as new transactions | Double-counts emitted totals | Upsert by result key or emit explicit deltas |
| Turning missing amounts into 0 | Hides data errors | Quarantine with reason; never fabricate values |

## 12. Practice Exercises

**Exercise 1 — Modes and negative signs.** Round `2.5`, `3.5`, `-2.5`, `-2.9` to integers using `HALF_UP`, `HALF_EVEN`, `DOWN`, and `FLOOR`. Explain the difference between toward-zero and toward-negative-infinity.

**Exercise 2 — Choosing rounding level.** Three transactions of 101 VND incur a 2.5% fee, using `HALF_UP` to whole VND. Compute each transaction's fee, the line-settled total fee, and the fee if settled once on the sum of all three transactions. Which is correct for an invoice itemizing three separate charges?

**Exercise 3 — Avoiding double rounding.** For `2.45`, apply `HALF_UP` directly to an integer and compare against `HALF_UP` to one decimal place first and then to an integer. How do you prevent this drift in a multi-stage pipeline?

**Exercise 4 — Averaging across two workers.** Worker A has `count=2, sum=100`, worker B has `count=8, sum=800`. Compute the exact overall average before rounding, then explain why you must not average `avgA` and `avgB`.

**Exercise 5 — Allocation.** A settled total fee of 100 VND is divided equally among three groups. Provide an integer-VND allocation summing to exactly 100, and state a deterministic tie-breaking rule when multiple groups have equal remainders.

**Exercise 6 — Time windows.** An event occurs at `10:04:59.800` in a 5-minute window `[10:00,10:05)`. If timestamps are rounded to the nearest second before grouping, which window could the event be shifted into? How should window keys be determined properly?

**Exercise 7 — Streaming and fee amendments.** A window has exact fee `7.575` VND and published fee `8` VND under `HALF_UP`. A late event adds exact fee `2.525`. Compute the new fee, specify the value to upsert, and explain why old and new snapshots must not be summed.

**Self-check hints:** Ex 1 `HALF_UP(2.5)=3`, `HALF_EVEN(2.5)=2`, `HALF_EVEN(3.5)=4`, `DOWN(-2.9)=-2`, `FLOOR(-2.9)=-3`. Ex 2 line-based total **9 VND**, group-settled **8 VND**; line-based is authoritative if each charge was collected/posted individually. Ex 3 direct gives **2**, via one decimal place gives **3**. Ex 4 `900/10=90`, not 75. Ex 5 could be `[34,33,33]` with stable tie-breaking. Ex 6 rounding up shifts it to `[10:05,10:10)`, whereas true window is `[10:00,10:05)`. Ex 7 new exact `10.100`, new upserted fee **10 VND**, replacing 8 VND.

### Key Takeaways

- **Rounding mode, scale, precision, units, and settlement point** are **independent** parts of a contract; saying only "round to two decimals" is never enough.
- **Line-level rounding** and **group-sum rounding** can differ. Choose based on the business meaning of the settled figure, not whichever number looks nicer.
- Keep **exact intermediate values** when the contract rounds at the group level; keep **per-transaction rounded charges** when those are the posted ledger amounts. Never discard information needed for reconciliation.
- Java `BigDecimal` and `RoundingMode` enable controlled decimal arithmetic; `MathContext.precision` is not synonymous with `scale`. `double` requires error evaluation if used in monetary contexts.
- For **time**, derive date/window keys from `Instant` and `ZoneId` per rules; never round timestamps arbitrarily before grouping.
- Across batch, streaming, and distributed systems, coordinate **rule versions, state, watermarks, checkpoints, idempotency, backpressure, and reconciliation invariants** so rounding differences remain explainable and never become uncontrolled cumulative error.
