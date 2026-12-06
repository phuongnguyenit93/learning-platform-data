# Keeping Calculation Rules Stable for Result Reconciliation

> **Chapter:** Numbers and Time  
> **Module:** `DATA_PROCESSING` — Designing pipelines for normalization, filtering, transformation, grouping, joining, and aggregation with Java Collections and the Stream API; distinguishing batch, streaming, and distributed processing; managing state, time windows, backpressure, errors, and result verification.

## 1. Learning Objectives

After this lesson, learners can:

1. Define what **stable calculation results** and **reconcilability** mean across runs, partitions, and pipeline versions.
2. Declare data contracts for numbers: units, numeric types, precision, scale, rounding rules, eligible records, and missing values.
3. Distinguish calendar dates, absolute instants, offsets, and timezones; define event time, business date, and time window rules explicitly.
4. Use Java `BigDecimal` and `java.time` to compute stable sums, counts, averages, and daily groupings, and merge results across partitions.
5. Identify root causes of discrepancies: binary floating point, premature rounding, duplicates, default timezones, late events, inconsistent reference snapshots, or changing processing order.
6. Design input–output reconciliation checks, partition-independent test suites, and recovery workflows across retries and checkpoints.

## 2. "Stability" Is an Output Contract, Not Just Code That Runs Without Errors

Suppose a job aggregates revenue by customer and date. Today it processes one CSV file; tomorrow it reruns on the same snapshot, or splits the file into four partitions in parallel. Given equivalent inputs, consumers expect identical revenue sums, transaction counts, and date keys.

**Stability must define exactly what must remain identical:**

- **Business values:** sums, counts, averages, and selected records.
- **Keys and scope:** identical customer, currency, business date, time window, and allowed statuses.
- **Precision:** rounding rules, precision, scale, measurement units, and calculation order.
- **Completeness:** no dropped, duplicated, or misgrouped records.
- **Reproducibility:** identical data, rule versions, and reference data yield identical results.
- **Observability:** outputs carry metadata and reconciliation metrics to investigate discrepancies, not just a `"SUCCESS"` line.

In some systems, outputs are **sets** or **keyed tables**, so physical output row order is not a business concern. Even so, comparing files or computing stable checksums still requires a **canonical serialization order**. When row order carries business meaning (e.g., rankings), include it in the contract.

```mermaid
flowchart LR
    S[(Versioned source)] --> P["Parse / Validate"]
    P --> N["Normalize numbers and time"]
    N --> D["Deduplicate by key if needed"]
    D --> F["Business filter"]
    F --> G["Group & aggregate"]
    G --> X["Finalize / rounding"]
    X --> C["Canonical output + reconciliation"]
    C --> O[(Sink)]
    P -->|Malformed records| Q[(Quarantine)]
    C --> M[(Metrics and audit)]
```

Moving a single stage can alter numbers. For instance, filtering before validating all records hides part of the error report; rounding before summing instead of after summing changes totals; shifting timezone before determining dates moves transactions across groups.

## 3. Calculation Contract Table to Lock Before Implementation

Example revenue report for payments with status `PAID`:

| Property | Illustrative Contract |
|---|---|
| Amount unit | `USD` only; never directly sum other currencies |
| Raw format | ASCII decimal string such as `"100.10"`, **exact two digits after decimal point** |
| Java type | `BigDecimal`; avoid `double` for exact monetary sums |
| Bounds | Non-negative; up to 12 integer digits and two decimal digits; reject violations |
| Eligible items | Valid, unique `paymentId` transactions with status `PAID` |
| Business date | Event `Instant` converted to `Asia/Ho_Chi_Minh`, then extract `LocalDate` |
| Group key | `(businessDay, customerId)`; add currency if multi-currency |
| Summation | Exact `BigDecimal` addition; never round before each addition |
| Count | `long` with `Math.addExact`, or wider counter type if required |
| Average | `sum / count`, divide only **after merging**; scale 2, `HALF_UP` per illustrative contract |
| Output order | `businessDay ASC` then `customerId ASC` |
| Error records | Separated with error codes; never silently convert invalid values to 0 |
| Replay/snapshot | Store schema, rule, timezone, source, and checkpoint versions used |

This is this **lesson's** contract, not a universal default for every project. Other products may mandate `HALF_EVEN` for financial rules, whole-unit VND amounts, or UTC reporting dates.

**An often-overlooked point:** format (`"100.10"`), numeric value (`100.10`), and business meaning (100.10 USD from an actual payment) are three distinct layers. Successful parsing still does not guarantee a transaction was counted exactly once.

## 4. Decimals: Precision, Scale, and Value Domain Bounds

### `double` Is Unsuitable for Reconciling Money to the Cent

`double` represents numbers in binary floating point. Many decimal numbers like `0.1` and `0.2` cannot be represented with absolute precision. Thus:

```java
System.out.println(0.1 + 0.2 == 0.3); // false
System.out.println(0.1 + 0.2);        // 0.30000000000000004
```

This does not mean `double` is always wrong: it suits measurements, statistics, and scientific computations with defined tolerances. Yet for monetary amounts with **exact** reconciliation contracts, use `BigDecimal` parsed from verified decimal strings or integers in minor units.

```java
import java.math.BigDecimal;

BigDecimal a = new BigDecimal("0.10");
BigDecimal b = new BigDecimal("0.20");
BigDecimal sum = a.add(b);
System.out.println(sum.toPlainString()); // 0.30

// Avoid new BigDecimal(0.1):
// it records the nearby binary value, not exact decimal 0.1.
```

### `precision`, `scale`, and `equals`

`BigDecimal("1234.50")` has **precision = 6** and **scale = 2**. Two values `1.0` and `1.00` are numerically equal (`compareTo == 0`), yet `equals` returns `false` because their scales differ.

```java
BigDecimal x = new BigDecimal("1.0");
BigDecimal y = new BigDecimal("1.00");
System.out.println(x.compareTo(y) == 0); // true
System.out.println(x.equals(y));         // false
```

When using `BigDecimal` as keys in `HashMap` or calling `distinct()`, decide whether scale belongs to key identity. For money with a fixed unit and scale, **normalize scale upfront** before `equals`-based matching. In summary reports, specify both **numeric values** and **output formatting**.

### Validating Inputs Before Computing

For a source contract accepting `0.00`, `12.30`, `1234.50`, an explicit regex could be:

```java
private static final Pattern MONEY =
    Pattern.compile("(?:0|[1-9][0-9]{0,11})\\.[0-9]{2}");

static BigDecimal parseMoney(String text) {
    if (text == null || !MONEY.matcher(text).matches()) {
        throw new IllegalArgumentException("INVALID_MONEY_FORMAT");
    }
    return new BigDecimal(text);
}
```

This snippet requires `import java.util.regex.Pattern;` and `import java.math.BigDecimal;`. The contract rejects `"1,000.00"`, `"1.2"`, `"001.00"`, `"-0.01"`, and `null` instead of guessing how to fix them. When business rules include negative refunds, expand the numeric rule **intentionally** rather than turning refunds into 0.

For storage columns of type `DECIMAL(p,s)`, verify values fit within schema limits. Java's `BigDecimal` supports huge precision, yet databases and wire schemas impose narrower bounds.

## 5. Rounding at the Right Moment to Prevent Silent Drift

Two pipelines can use the exact same `RoundingMode` yet produce **different** totals if they round at different stages.

Suppose a contract permits **three decimal digits** in source values while the final report outputs two decimal digits using `HALF_UP`:

| Step | Approach A: Round Each Row First | Approach B: Sum Exact Then Round |
|---|---|---|
| Row 1 | `0.005 → 0.01` | `0.005` |
| Row 2 | `0.005 → 0.01` | `0.005` |
| Report Total | **`0.02`** | **`0.01`** |

These two totals reflect **two distinct business rules**. You cannot casually move the rounding point just to simplify code or shrink intermediate state.

```java
import java.math.RoundingMode;

BigDecimal p = new BigDecimal("0.005");
BigDecimal q = new BigDecimal("0.005");

BigDecimal roundEach = p.setScale(2, RoundingMode.HALF_UP)
    .add(q.setScale(2, RoundingMode.HALF_UP));
BigDecimal roundFinal = p.add(q)
    .setScale(2, RoundingMode.HALF_UP);

System.out.println(roundEach);  // 0.02
System.out.println(roundFinal); // 0.01
```

**In this lesson's full Java example**, inputs allow **exactly two decimal places**, so cases like `0.005` do not occur. The table above shows what happens **under a different contract permitting higher input precision**; do not mix the two contracts.

Document these decisions explicitly:

- Round **per transaction**, per group sum, or only on the final average?
- What is the target scale? Prices, taxes, rates, or percentages may differ.
- Which mode (`HALF_UP`, `HALF_EVEN`, `DOWN`, etc.) is approved?
- Do negative amounts/refunds follow the same rounding rule?
- Is rounding permitted during parsing, or does `RoundingMode.UNNECESSARY` reject excess precision?

Name stages clearly (`parse → compute → finalize/round → serialize`) to prevent accidental double rounding.

## 6. Associativity and Ordering When Summing Numbers

Partial aggregation is independent of how data is partitioned only when the merge operator **preserves semantics**. With exact decimals:

\[
(a+b)+c=a+(b+c)
\]

and:

\[
a+b=b+a.
\]

However, in binary floating-point arithmetic, associativity **does not hold strictly** due to rounding at each addition:

```java
double a = 1e16;
double b = -1e16;
double c = 1.0;

System.out.println((a + b) + c); // 1.0
System.out.println(a + (b + c)); // 0.0
```

If an engine changes partition or worker merge order, `double` outputs can vary in trailing digits. Two families of solutions exist:

1. **Exact results required:** use appropriate representations such as `BigDecimal`, integer minor units, overflow-checked addition, and fixed rounding policies.
2. **Measurement error tolerated:** define absolute/relative tolerances, numerically stable summation (e.g., compensated summation), and valid comparison rules. Tolerance applies only when business rules **permit approximation**; never use it to mask real revenue discrepancies.

With `int`/`long` integers, ordinary addition can overflow silently without throwing. When fail-fast overflow detection is needed, use `Math.addExact` and switch to wider types if real volumes exceed bounds.

## 7. Calendar Dates, Absolute Instants, Timezones, and Offsets

Java provides temporal types with distinct meanings:

| Type | Meaning | Appropriate For |
|---|---|---|
| `Instant` | Absolute instant on the UTC timeline | Event timestamps, instant-based checkpoints, chronological ordering |
| `LocalDate` | Calendar date with no timezone | Business date keys after choosing a zone |
| `LocalDateTime` | Local date and time with no zone/offset | UI inputs or local wall times needing explicit rules |
| `OffsetDateTime` | Date-time with offset `+07:00`/`Z` | Parsing source timestamps carrying offsets |
| `ZonedDateTime` | Date-time in a zone with timezone rules | Converting date/time via `ZoneId`, handling DST where present |
| `ZoneId` | Timezone identity and conversion rules | `Asia/Ho_Chi_Minh`, `Europe/Berlin` |

A string `"2026-11-29T00:05:00"` does not identify a unique instant because it lacks offset and zone. Interpreting it as UTC vs. `Asia/Ho_Chi_Minh` yields **two different `Instant`s**. Never fall back to the host machine's default timezone to guess.

### Example Crossing a Day Boundary in Vietnam

```java
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;

ZoneId businessZone = ZoneId.of("Asia/Ho_Chi_Minh");
Instant eventTime = Instant.parse("2026-11-28T17:05:00Z");
LocalDate utcDay = eventTime.atZone(ZoneId.of("UTC")).toLocalDate();
LocalDate vnDay = eventTime.atZone(businessZone).toLocalDate();

System.out.println(utcDay); // 2026-11-28
System.out.println(vnDay);  // 2026-11-29
```

The transaction **did not change instant**; only the *mapping from instant to calendar date* changed. If a Vietnam daily report runs on a worker using `UTC`, near-midnight transactions land on the wrong date.

**Offsets do not fully replace timezones:** `+07:00` is merely an offset at a moment in time; `Asia/Ho_Chi_Minh` identifies a region with historical rules. In DST zones, a `LocalDateTime` can be ambiguous (repeated hour) or nonexistent (skipped hour). When sources omit offsets, resolution rules for ambiguous times must be explicitly confirmed rather than left to defaults.

## 8. Explicit Time Parsing — Never Patch Errors with Current Time

When sources provide ISO-8601 timestamps with `Z` or offsets, parse to `Instant` or `OffsetDateTime` per contract. When sources provide local dates like `dd/MM/uuuu`, use `DateTimeFormatter` with `ResolverStyle.STRICT` to reject nonexistent dates:

```java
import java.time.format.DateTimeFormatter;
import java.time.format.ResolverStyle;
import java.time.format.DateTimeParseException;
import java.util.Locale;

DateTimeFormatter dateFormat = DateTimeFormatter.ofPattern(
    "dd/MM/uuuu", Locale.forLanguageTag("vi-VN")
).withResolverStyle(ResolverStyle.STRICT);

LocalDate valid = LocalDate.parse("29/02/2024", dateFormat);
// LocalDate.parse("29/02/2025", dateFormat)
// throws DateTimeParseException because that date does not exist.
```

To guarantee reproducibility, decide:

- Are offset-less strings rejected or assigned a published `ZoneId`?
- Does the source use epoch seconds (`Instant.ofEpochSecond`) or milliseconds (`ofEpochMilli`)?
- What are the allowed year bounds, nanosecond precision, or truncation rules?
- Do unparseable events go to quarantine, trigger retries, or halt the job?
- Could timezone/tzdb updates alter historical calendar dates? For multi-year reconciliation, store rule-version metadata and/or the resolved business date computed at run time.

Never substitute `LocalDate.now()` or `Instant.now()` for a malformed timestamp in reconcilable metrics: re-reading the same record on another day would move it into a different group.

## 9. Time Windows and Late-Arriving Events

In batch, scope is typically bounded; once reading finishes, the period's report is computed. In streaming, data arrives continuously, requiring **time windows**:

- **Tumbling window:** fixed non-overlapping windows, e.g., every 5 minutes.
- **Sliding window:** an event can belong to multiple windows, e.g., 1-hour windows sliding every 5 minutes.
- **Session window:** groups events separated by inactivity gaps with dedicated rules.

To define boundaries accurately, use **half-open** intervals `[start, end)`: includes `start`, excludes `end`. Across consecutive windows, a boundary event belongs to exactly one window:

```text
[10:00, 10:05) → contains 10:00 and 10:04:59.999...
[10:05, 10:10) → contains 10:05, excludes 10:10
```

**Event time** is when the event actually occurred; **processing time** is when a worker handles it. Which window an event at 10:03 arriving at 10:08 enters depends on the contract. Under event-time reporting, it still belongs to `[10:00, 10:05)`; the system must decide whether to accept late events.

```mermaid
flowchart TD
    A[(Event stream)] --> V["Parse timestamp + validate status"]
    V --> W["Assign window by eventTime"]
    W --> S["Update (sum, count) per key/window"]
    S --> K{"Ready to emit result?"}
    K -->|Yes| O[(Upsert snapshot / changelog)]
    K -->|No| B["Retain state"]
    V -->|Bad format| Q[(Quarantine)]
    L["Watermark + lateness policy"] --> K
```

Watermarks track event-time progress per engine semantics; they do not make subsequent arrivals impossible. Define a concrete late-event policy: drop with counters, update emitted windows, route to a reconciliation sink, or wait longer before finalizing.

For reproducibility, document **which timezone defines windows**, trigger and update conditions, lateness thresholds, state TTL, and sink versioning keys.

## 10. Partial Aggregation: Retain Sufficient State to Merge

A keyed aggregation stage should maintain **`Stats(sum, count)` state** rather than storing only a rounded average:

\[
(\mathrm{sum}_1,\mathrm{count}_1)\oplus
(\mathrm{sum}_2,\mathrm{count}_2)
=
(\mathrm{sum}_1+\mathrm{sum}_2,\mathrm{count}_1+\mathrm{count}_2).
\]

The identity element `(0,0)` leaves results unchanged. With exact decimals and non-overflowing counts, merging is associative and commutative, independent of partitioning.

**Never average local averages.** Suppose partition A has one value 100 and partition B has three values `20, 30, 40`. Partition A's average is 100, partition B's is 30; taking `(100+30)/2 = 65` is wrong. The overall average is:

\[
\frac{100+20+30+40}{4}=47.5.
\]

To compute accurately, keep `sum` and `count` per partition and add both before dividing. Rounding local averages before merging loses information that cannot be recovered from the averages alone.

**Arithmetic accuracy does not solve duplicate records.** With `SUM`, merging the same partial twice doubles the numbers. On replay, track event, batch, or partial identities; `BigDecimal` guarantees exact addition over **provided inputs**, not that the input set itself is duplicate-free.

## 11. Complete Java 17 Example: Direct vs. Two-Partition Computation Must Match

The example below places transactions across two partitions around **17:00 UTC**, which is 00:00 the next day in `Asia/Ho_Chi_Minh` on those dates. We compute **USD sum, count, and average by Vietnam local date and customerId**.

### Sample Data

| Event | customerId | Status | Amount USD | eventTime UTC | Vietnam Date | Included in Report? |
|---|---|---|---:|---|---|---|
| `e-01` | `c-01` | PAID | 100.10 | `2026-11-28T16:55:00Z` | Nov 28 | Yes |
| `e-02` | `c-01` | PAID | 0.20 | `2026-11-28T17:05:00Z` | Nov 29 | Yes |
| `e-03` | `c-02` | PAID | 50.00 | `2026-11-28T18:00:00Z` | Nov 29 | Yes |
| `e-04` | `c-01` | PAID | 0.30 | `2026-11-28T17:10:00Z` | Nov 29 | Yes |
| `e-05` | `c-01` | PENDING | 999.99 | `2026-11-28T19:00:00Z` | Nov 29 | No |
| `e-06` | `c-02` | PAID | 70.10 | `2026-11-29T16:59:00Z` | Nov 29 | Yes |

Example contract: every record is **validated before status filtering**, `eventId` is unique across both partitions, all amounts are USD, and key `(day, customerId)` is derived from `Instant` in a fixed zone. On bad input, the example throws to halt; production code may route errors to quarantine per policy.

Save as `StableNumbersAndTimeExample.java` and run on Java 17:

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.time.format.DateTimeParseException;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.regex.Pattern;
import java.util.stream.Stream;

public class StableNumbersAndTimeExample {
    enum Status { PAID, PENDING, FAILED }

    record RawEvent(
        String eventId,
        String customerId,
        String status,
        String amountText,
        String eventTimeText
    ) {}

    record Event(
        String eventId,
        String customerId,
        Status status,
        BigDecimal amountUsd,
        Instant eventTime
    ) {}

    record Key(LocalDate day, String customerId)
            implements Comparable<Key> {
        @Override
        public int compareTo(Key other) {
            int dateOrder = day.compareTo(other.day());
            return dateOrder != 0
                ? dateOrder
                : customerId.compareTo(other.customerId());
        }
    }

    record Stats(BigDecimal sum, long count) {
        static Stats merge(Stats a, Stats b) {
            return new Stats(
                a.sum().add(b.sum()),
                Math.addExact(a.count(), b.count())
            );
        }

        BigDecimal average() {
            if (count == 0) {
                throw new IllegalStateException("EMPTY_AVERAGE");
            }
            return sum.divide(
                BigDecimal.valueOf(count),
                2,
                RoundingMode.HALF_UP
            );
        }
    }

    private static final ZoneId BUSINESS_ZONE =
        ZoneId.of("Asia/Ho_Chi_Minh");

    // Exact two fractional digits, up to 12 integer digits, non-negative.
    private static final Pattern AMOUNT_FORMAT =
        Pattern.compile("(?:0|[1-9][0-9]{0,11})\\.[0-9]{2}");

    static Event parse(RawEvent raw) {
        if (raw == null
                || raw.eventId() == null
                || !raw.eventId().matches("e-[0-9]{2}")
                || raw.customerId() == null
                || !raw.customerId().matches("c-[0-9]{2}")) {
            throw new IllegalArgumentException("INVALID_ID");
        }

        Status status;
        try {
            status = Status.valueOf(raw.status());
        } catch (IllegalArgumentException | NullPointerException ex) {
            throw new IllegalArgumentException("INVALID_STATUS", ex);
        }

        if (raw.amountText() == null
                || !AMOUNT_FORMAT.matcher(raw.amountText()).matches()) {
            throw new IllegalArgumentException("INVALID_AMOUNT");
        }
        BigDecimal amount = new BigDecimal(raw.amountText());

        Instant eventTime;
        if (raw.eventTimeText() == null
                || !raw.eventTimeText().endsWith("Z")) {
            throw new IllegalArgumentException("TIME_MUST_HAVE_UTC_Z");
        }
        try {
            eventTime = Instant.parse(raw.eventTimeText());
        } catch (DateTimeParseException ex) {
            throw new IllegalArgumentException("INVALID_EVENT_TIME", ex);
        }

        return new Event(
            raw.eventId(), raw.customerId(), status, amount, eventTime
        );
    }

    static Map<Key, Stats> partial(List<RawEvent> source) {
        Map<Key, Stats> result = new HashMap<>();
        for (RawEvent raw : source) {
            Event event = parse(raw); // Every row must be validated.
            if (event.status() != Status.PAID) {
                continue; // Excluded from PAID revenue.
            }
            LocalDate day = event.eventTime()
                .atZone(BUSINESS_ZONE)
                .toLocalDate();
            Key key = new Key(day, event.customerId());
            result.merge(
                key,
                new Stats(event.amountUsd(), 1),
                Stats::merge
            );
        }
        return result;
    }

    static Map<Key, Stats> merge(
            Map<Key, Stats> left, Map<Key, Stats> right) {
        Map<Key, Stats> result = new HashMap<>(left);
        right.forEach((key, value) ->
            result.merge(key, value, Stats::merge));
        return result;
    }

    static String canonical(Map<Key, Stats> result) {
        StringBuilder out = new StringBuilder();
        new TreeMap<>(result).forEach((key, stats) ->
            out.append(key.day())
                .append("|")
                .append(key.customerId())
                .append("|")
                .append(stats.sum().toPlainString())
                .append("|")
                .append(stats.count())
                .append("|")
                .append(stats.average().toPlainString())
                .append("\n")
        );
        return out.toString();
    }

    public static void main(String[] args) {
        List<RawEvent> a = List.of(
            new RawEvent("e-01", "c-01", "PAID",
                "100.10", "2026-11-28T16:55:00Z"),
            new RawEvent("e-02", "c-01", "PAID",
                "0.20", "2026-11-28T17:05:00Z"),
            new RawEvent("e-03", "c-02", "PAID",
                "50.00", "2026-11-28T18:00:00Z")
        );

        List<RawEvent> b = List.of(
            new RawEvent("e-04", "c-01", "PAID",
                "0.30", "2026-11-28T17:10:00Z"),
            new RawEvent("e-05", "c-01", "PENDING",
                "999.99", "2026-11-28T19:00:00Z"),
            new RawEvent("e-06", "c-02", "PAID",
                "70.10", "2026-11-29T16:59:00Z")
        );

        Map<Key, Stats> fromPartitions = merge(
            partial(a), partial(b)
        );
        Map<Key, Stats> fromWholeSource = partial(
            Stream.concat(a.stream(), b.stream()).toList()
        );

        String actual = canonical(fromPartitions);
        String expected = String.join("\n",
            "2026-11-28|c-01|100.10|1|100.10",
            "2026-11-29|c-01|0.50|2|0.25",
            "2026-11-29|c-02|120.10|2|60.05"
        ) + "\n";

        if (!actual.equals(canonical(fromWholeSource))
                || !actual.equals(expected)) {
            throw new AssertionError("RECONCILIATION_MISMATCH");
        }

        System.out.print(actual);
        System.out.println("Reconciled: true");
    }
}
```

Expected output:

```text
2026-11-28|c-01|100.10|1|100.10
2026-11-29|c-01|0.50|2|0.25
2026-11-29|c-02|120.10|2|60.05
Reconciled: true
```

### What Makes This Example Reconcilable

1. `BigDecimal` is constructed from strings verified to have **exactly two decimal digits**, independent of host locale.
2. `Instant` and `ZoneId.of("Asia/Ho_Chi_Minh")` are explicit; Nov 29 receives the Nov 28 17:05 UTC transaction accurately.
3. `Status` is parsed before filtering `PAID`. If a `PENDING` row has bad amount/time, the code flags the error instead of skipping validation.
4. `Stats(sum,count)` is merged by `(LocalDate, customerId)`; `AVG` and rounding happen **at the end**.
5. `Math.addExact` prevents silent `long` count overflow.
6. `TreeMap` gives deterministic row order; `toPlainString()` produces standard decimal strings without scientific notation.
7. Partial-merge results are checked against both **direct computation** and **three independent expected lines**. Comparing only two implementations of the same shared bug would miss a common flawed rule.

**Deliberate limitations:** the demo assumes six unique `eventId`s. It does not implement dedup, checkpoints, per-record error routing, or slowly changing customer profiles; real pipelines add those stages per contract. Never treat `Reconciled: true` on a small sample as proof that all production partitions or sources are correct.

## 12. Reconciling Metrics Across Every Pipeline Boundary

To verify thoroughly, compare more than the final `SUM`; reconcile **contributing record sets** and **group keys**.

A meaningful metric chain:

| Boundary | Metric or Reconciliation Check |
|---|---|
| Source read | `recordsRead`, `bytesRead`, snapshot/file/offset identity |
| Validation | `recordsRead = recordsAccepted + recordsRejected` |
| Dedup (if applicable) | `recordsAccepted = recordsUnique + recordsDuplicate`, within same scope |
| Status filter | `recordsUnique = recordsPaid + recordsNotPaid` when classification is exhaustive |
| Group/sum | Sum of `count` across groups equals `recordsPaid` when each payment belongs to one group |
| Date/key | Record count and sum for each `(businessDay, customerId)` |
| Sink | Successfully written rows/changelogs, version, and checkpoint commit |

In the section 11 example (no errors/dedup): `recordsRead=6`, `recordsPaid=5`, `recordsNotPaid=1`. Sum of `count` across the three groups is `1+2+2=5`. Total USD across all groups is `100.10 + 0.50 + 120.10 = 220.70`; **excluding** `PENDING=999.99`.

If a one-to-many join expands one payment into multiple rows, the "one input record yields one output record" check no longer applies. Count by **business entity unit** (payment ID) and adapt reconciliation equations to the join cardinality.

### Per-Key Reconciliation Matters More Than Global Totals

Two groups can have offsetting errors (+100 in one, -100 in another) while the global total still looks right. Therefore, compare `sum`, `count`, `currency`, `businessDay`, and `customerId` **for every group**, in addition to the overall sum.

### Canonical Output and Checksums

To compare two output files, standardize:

1. Key order: `businessDay ASC, customerId ASC`.
2. Dates: ISO `yyyy-MM-dd`.
3. Numbers: exact scale, decimal dot, no thousands separators; `BigDecimal.toPlainString()`.
4. Encoding and newlines: e.g., UTF-8 with `\n`.
5. Schema/rule version and optional columns: fully fixed, never relying on `HashMap` iteration order.

Only then compute a checksum (e.g., SHA-256) over **canonical bytes** to detect byte-level differences. A hash is a convenient integrity check, not a substitute for per-key comparison to diagnose discrepancies or proof of business correctness.

## 13. Why Two Runs on the Same Data Can Produce Different Results

| Root Cause | Typical Discrepancy | Prevention |
|---|---|---|
| Using `double` for money sums | Trailing-digit drift, depends on addition grouping | `BigDecimal`/minor units, controlled rounding |
| Rounding partials instead of after merge | Total or average shifts with partition count | Keep full-precision state, finalize once |
| Parsing with default locale | `1.234,50` interpreted differently | Lock format and locale |
| Using default timezone | Near-midnight records shift days | Explicit `ZoneId` and event time |
| Substituting `now()` on bad records | Replaying on another day changes keys | Reject or handle errors explicitly |
| Duplicates/retries | Totals and counts doubled | Event IDs, partial IDs, idempotency/checkpoints |
| Joining mutable reference data | Customers changed region/tier | Snapshots, as-of joins, versions |
| Mishandling correction events | Historical sum diverges from current snapshot | Retraction/update state model |
| Comparing `BigDecimal.equals` across scales | False mismatch alerts | Normalize scale or use `compareTo` per contract |
| Undefined output row order | Checksums differ on identical row sets | Canonical sort, encoding, and newlines |
| Unsafe parallel collector/state | Lost updates or race conditions | Associative reduction and thread-safe state |
| Reading different snapshots | Different transaction sets or versions | Record source snapshot/watermark/offset range |

When investigating discrepancies, inspect **inputs, record counts, keys, time mappings, grouping, addition, rounding, and serialization** in that exact order before touching final numbers.

## 14. Batch, Streaming, and Distributed: Same Contract, Different State Management

| Criterion | Bounded Batch | Streaming | Distributed |
|---|---|---|---|
| Input scope | Fixed file/period/snapshot | Continuous offsets, event-time windows | Multiple partitions and workers |
| Computation | Finishes then finalizes | Emits provisional and updated results | Partial aggregation and merge |
| State | Keyed maps, spillable | Keyed/window state, watermarks, TTL | Per-partition state, checkpoints, rescaling |
| Reconciliation | Compare prior/next periods and raw source | Versioned snapshots or watermarked changelogs | Compare global output against sample oracle + per-partition checks |
| Failures/replays | Rerun file/partition | Can redeliver same events | Task retries can resend partials |
| Main risks | Changing inputs or rules | Late data, updates/retractions, append duplicates | Double-counting, merge order, skew, host env drift |

### Batch

Record snapshot IDs and data bounds explicitly. Rerunning the same file after an external lookup table changed no longer evaluates the same logical inputs. Store reference versions or use as-of joins.

### Streaming

Distinguish **final window snapshots** from **intermediate emissions**. For example, Nov 29 revenue might emit 120 at 10:00 and 150 at 10:05 when a late event is accepted. An append-only sink whose consumers sum all emitted rows will double-count. Design upserts by `(customerId, day, version)`, changelogs/retractions, or explicit snapshot replacement sinks.

### Distributed

Every worker must share identical parse/normalize contracts, timezones, and logic versions. Partial merging is accurate only when data partitions **do not overlap** or double-counting is prevented. Changing worker counts can alter `double` addition order; with `BigDecimal` and exact counts, numeric outcomes stay far more stable.

**Backpressure:** accurate math does not mean the system keeps up with load. Bound chunk sizes, queues, window state, and sink write rates; monitor lag, watermarks, GC, retries, and error volumes. Never trade away correctness by silently dropping late events or truncating state without a data policy.

## 15. Idempotency, Checkpoints, and Adjustments

Intermediate addition is generally **not idempotent**:

\[
S+P+P\neq S+P
\]

whenever `P` is a non-zero contribution. If a worker writes a partial and times out before checkpointing, a retry may resend `P`; if the sink blindly adds every delta, the total inflates.

Strategies to consider:

- Identify every event/partial with a deterministic key (e.g., `eventId` or `(jobId,partitionId,batchId)`) to detect replays.
- A checkpoint must consistently capture **source progress, accumulated state, and sink writes**. Leverage framework transactional/atomic commits where supported.
- For summary tables representing **current state**, use keyed, version-controlled upserts; avoid unkeyed delta additions without idempotency keys.
- For corrections, determine old and new values; use retractions or recompute from the source of truth rather than adding the new version on top.
- Keep `eventTime`, `processedAt`, and `calculatedAt` separate: reprocessing time must never overwrite business date.

Suppose payment `p-01` was `100.10` and is amended to `90.10`. If state holds the old contribution and transaction count stays unchanged, the adjustment must be:

\[
\mathrm{sum}_{new}=\mathrm{sum}_{old}-100.10+90.10
\]

not adding `90.10`. If the record changes date or customer, subtract from the **old group key** and add to the **new group key**; updating only one group is wrong. For `MIN/MAX` or percentiles, retracting a value may require retaining more history than minimal summary state.

## 16. Systematic Verification: Oracles, Properties, and Edge Cases

Do not test only one dataset. Use three verification layers:

1. **Hand-verified oracle examples:** small datasets computed manually as in section 11, checking sums, counts, and business dates.
2. **Differential processing paths:** compare single-pass direct calculation against partial+merge; vary partition splits, merge order, and batch sizes.
3. **Fault and anomaly injection:** duplicates, late events, timezone shifts, schema evolution, bad formats, updates, retries, and changing reference tables.

| Test Case | Expected Outcome |
|---|---|
| Empty source | No fabricated groups; no division by 0 |
| `0.10 + 0.20` | `BigDecimal` returns exact `0.30` |
| Differing scales `1.0` and `1.00` | Compared per normalization policy, no false mismatch |
| `0.005` needing scale 2 | Round-each vs. round-final difference verified per contract |
| Very large values | Fit schema bounds; count overflow detected |
| `2026-11-28T16:59:59Z` | Vietnam date Nov 28 |
| `2026-11-28T17:00:00Z` | Vietnam date Nov 29 |
| Feb 29 in non-leap year | Rejected |
| Filter `PENDING` | Excluded from revenue; still validated if contract requires |
| Same `paymentId` appears twice | Not double-counted if contract requires uniqueness |
| Splitting across 1, 2, or many partitions | Identical sum/count/avg per key |
| Partial resent after retry | Not double-counted at merge/sink |
| Late event into older window | Handled per lateness policy: updated or separately reconciled |
| Reference data changes region/tier | Uses published snapshot or as-of join |
| Different `HashMap` iteration orders | Canonical output identical via key sorting |
| Workers with different default locale/timezone | Parsing and grouping unaffected under explicit contracts |

### Property-Based and Metamorphic Testing

Given a valid record set `R`, verify:

```text
direct(R) == merge(partial(R1), partial(R2), ..., partial(Rp))
```

across many **non-overlapping** splits `R = R1 ⊎ R2 ⊎ ... ⊎ Rp`. When merge is commutative, permuting partials preserves the output. An empty partial acts as the identity element. If permuting valid events does not change business semantics, per-key final totals stay identical.

Note exceptions explicitly: **first-wins**, untied top-K, per-step rounding, arrival-order windows, or side-effecting collectors can depend on order. Never claim order invariance without proving it.

### Do Not Compare Strings Before Normalizing Numbers

`BigDecimal("1.0")` and `BigDecimal("1.00")` have equal numeric value yet different strings and scales. Before comparing files, normalize to the same output rules. If floating-point tolerances apply, compare within agreed thresholds rather than `==` across all metrics; likewise never choose a huge arbitrary tolerance that hides business drift.

## 17. Rule Version Governance and Calculation Lineage

To reproduce figures months later, every report run should capture full metadata:

| Metadata | Purpose |
|---|---|
| `sourceSnapshotId`, file hash, offset range | Pinpoints exact input dataset |
| `schemaVersion` | Documents field parsing and validation rules |
| `calculationRuleVersion` | Documents formulas, filters, rounding, and bounds |
| `businessZoneId` and timezone rules version if needed | Documents date/window resolution |
| `referenceDataVersion` | Locks snapshot or as-of join reference data |
| `currency`, `precision`, `scale`, `roundingMode` | Clarifies arithmetic conventions |
| `jobId`, `partitionId`, `checkpointId` | Traces retries, partial merges, and recovery |
| `generatedAt` | Records report generation time; **never used as business date** |
| `recordsRead`, `accepted`, `rejected`, `duplicates` | Count reconciliation |
| Output checksum and canonical schema | Integrity checks across exports |

**When rules change**, never silently edit code and overwrite old reports: save a new version, decide whether to backfill, and state whether historical figures remain under old rules or are recomputed from raw sources. When inputs, reference snapshots, or timezone rules differ, two reports for the same period name may not be directly comparable.

## 18. Discrepancy Investigation Workflow

When two pipelines produce different numbers, investigate in this order:

1. **Confirm scope:** same period, timezone, source snapshot, schema, and reference version?
2. **Reconcile counts:** do `recordsRead`, `rejected`, `duplicates`, and `PAID` counts match?
3. **Reconcile keys:** same `(day, customerId, currency)` key set and per-key counts?
4. **Reconcile arithmetic:** same parsing, units, precision/scale, and rounding point?
5. **Inspect time:** same event time, offset, zone, half-open bounds, watermark, and late-event rules?
6. **Inspect joins/dedup:** duplicated rows, dropped rows, stale overwrites, or snapshot mismatches?
7. **Inspect merge/retry:** partials applied twice, or checkpointed state out of sync with sink?
8. **Compare canonical output:** sort keys, normalize numbers/strings/encoding, and diff key by key rather than looking only at grand totals.

Document the **root cause**, affected records, rule version, and remediation plan; never "manually plug" final numbers to hide parse or replay bugs. A green pipeline status alone does not prove numbers are accurate.

## 19. Practice Exercises

**Exercise 1 — Distinguishing rounding rules.** Given three values `0.005`, `0.005`, and `0.015`, compute the sum using `HALF_UP` to two decimal places **per value before adding** versus **summing exact values first and rounding once**. Explain why one cannot replace the other once contracted.

**Exercise 2 — Vietnam dates vs. UTC.** For timestamps `2026-11-28T16:59:59Z`, `2026-11-28T17:00:00Z`, and `2026-11-28T17:05:00Z`, determine business dates in `Asia/Ho_Chi_Minh`. Design boundary tests and explain what breaks if a worker uses the host's default timezone.

**Exercise 3 — Java 17 and verification.** Extend `StableNumbersAndTimeExample` to generate 1,000 valid transactions, split across 1, 2, 5, and 20 partitions. Compare `Key`, `Stats.sum`, `Stats.count`, and `average()`, confirming identical canonical output.

**Exercise 4 — Dedup and retries.** A `paymentId` appears in two partitions; one worker sends a partial successfully and retries after a checkpoint failure. Identify two distinct double-counting risks, propose event and partial ID keys, and name metrics that catch mismatches.

**Exercise 5 — Amendments and time windows.** A 120 USD payment at 23:55 on Nov 28 Vietnam time is amended to 100 USD after the report published. Design the retraction, `count/sum` update, and sink version. If the event date changes to Nov 29, which groups must adjust?

**Exercise 6 — Tracing batch vs. streaming gaps.** End-of-day batch reports 220.70 USD while live streaming reports 150.60 USD. Build an investigation plan covering source coverage, watermarks, late events, duplicates, filters, and sink state. Do not assume a bug solely from the total gap, as streaming may not yet have completed the full time range.

**Exercise 7 — Canonical output design.** Define a single-line schema `businessDay|customerId|currency|sum|count|avg`, key sort order, scale, encoding, newlines, and rule version metadata. Write a test verifying two `HashMap`s with different insertion orders emit identical canonical bytes.

### Key Takeaways

**Reconcilable outputs start with stable calculation rules, not with comparing two grand totals at the end.** Lock numeric types, units, precision/scale, rounding points, timezones, group keys, scopes, and data versions; maintain `(sum,count)` state sufficient for merging. Verify contributing records, counts, groups, error records, and replay state so identical valid inputs yield identical results across batch, streaming, and distributed processing.
