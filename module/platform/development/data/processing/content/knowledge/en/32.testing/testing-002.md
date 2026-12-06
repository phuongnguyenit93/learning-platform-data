# Testing Empty Sets, Nulls, Boundary Values, and Invalid Records

## Learning Objectives

After this lesson, learners can:

- Identify fragile points in a pipeline when receiving **empty datasets**, **`null` values**, **threshold-adjacent values**, or **contract-violating records**.
- Design test cases for each stage: reading, normalization, filtering, transformation, deduplication, joining, grouping, aggregation, and publishing.
- Distinguish empty input from invalid input; distinguish validly filtered records from error records that must be reported.
- Write deterministic tests for Java Collections and the Stream API, including standalone Java 17 examples.
- Verify invariants on counts, total values, uniqueness, and lineage in batch, streaming, and distributed processing.

## 1. Why Must These Four Data Groups Be Tested?

In the **DATA_PROCESSING** module, pipelines typically read data from a source, normalize, filter, transform, join, group, and publish results. The happy path with “clean” data is usually easier to implement than real-world cases:

1. A batch contains zero records.
2. An input list or a field inside a record has a `null` value.
3. A value lies right at the allowed boundary or just outside it.
4. A record has a malformed format, invalid business semantics, duplicate keys, or conflicts with reference data.

These cases can cause a pipeline to throw exceptions, silently drop data, miscalculate sums, produce confusing empty results, or write duplicates during reprocessing. Therefore, testing must verify **specified behavior at data boundaries**, rather than merely checking that the program “does not crash.”

Consider an order flow:

```text
Source data
    |
    v
Read/decode -- structural errors? null record?
    |
    v
Normalize ---- empty string? invalid amount? bad timestamp?
    |
    v
Filter ------- zero records remaining?
    |
    v
Deduplicate -- duplicate id? conflict on same version?
    |
    v
Join --------- missing reference key? unexpected 1-n join?
    |
    v
Group -------- no groups? null group key?
    |
    v
Aggregate ---- no sum? zero sum? overflow?
    |
    v
Publish ------ empty batch? duplicate write after retry? target schema?
```

**Core principle:** for every special input, you must know the expected output, the filter/rejection reason, reconciliation metrics, and rerun behavior.

## 2. Write the Contract Before Writing Test Cases

There is no single “correct” behavior for every system. For instance, `process(null)` may be rejected immediately as an invalid API call, whereas `process(emptyList())` may be a valid batch returning an empty result. Similarly, a record containing `null` may be quarantined rather than failing the entire batch.

An illustrative contract for an order aggregation pipeline:

| Input or Scenario | Agreed Behavior | Signals to Verify |
| --- | --- | --- |
| Input list is `null` | Reject the call with `IllegalArgumentException`. | No partial pipeline execution and no publishing. |
| Input list is empty | Return a valid empty report. | `accepted=0`, `rejected=0`, empty aggregation map. |
| A list element is `null` | Quarantine that element. | Error code `NULL_RECORD` and source position recorded. |
| Required identifier field missing or blank | Reject the record. | Dedicated error code for missing identifier. |
| Amount within valid range | Accept if properly formatted. | `BigDecimal` preserves exact decimal digits. |
| Amount outside valid range | Reject the record. | Domain-range error code. |
| Timestamp not in an accepted format | Reject the record. | Time error code; do not infer server timezone. |
| Join cannot find reference record | Handle according to published policy. | Do not silently assign an arbitrary reference. |
| Zero records remain after filtering | Do not create phantom groups. | Aggregation produces no fake customers. |
| Re-running an already published batch | Follow sink idempotency policy. | Totals do not increase from duplicate writes. |

The outcomes above are **design choices for the example**, not mandatory rules for every application. When writing tests, pin down your system's choices in test case names and assertions.

### Distinguishing Three Easily Confused Concepts

- **Empty:** the result set contains 0 elements. This can be the right result of a filter or a window with no events.
- **Null (no value represented):** the Java object/reference does not exist. `null` at the list, element, and field levels can carry different meanings.
- **Invalid:** data may exist and even parse syntactically, yet violate a rule. For example, `amount = -1.00` is syntactically a valid number but violates a positive-amount contract.

Do not collapse all three into a default value like `0`, `""`, or an empty list if doing so loses information.

## 3. Testing Empty Sets Per Operator

### 3.1. Stream Properties on Empty Input

With the Java Stream API, each operator has its own rules. Tests must verify those rules before inferring business meaning.

| Expression with `Stream.empty()` | Java Result | What to Note When Testing |
| --- | --- | --- |
| `.count()` | `0` | Record count is 0; does not mean records were lost. |
| `.toList()` | Empty list | `Stream.toList()` output does not support mutation. |
| `.anyMatch(p)` | `false` | No element satisfies `p`. |
| `.allMatch(p)` | `true` | Vacuously true for “all elements”; **does not prove the set has data**. |
| `.noneMatch(p)` | `true` | No element violates `p`. |
| `.findFirst()` / `.findAny()` | `Optional.empty()` | Calling `.get()` without checking throws `NoSuchElementException`. |
| `.min(c)` / `.max(c)` | `Optional.empty()` | No minimum/maximum element exists. |
| `.reduce(identity, op)` | `identity` | Distinguish neutral identity result from “no observations.” |
| `.reduce(op)` | `Optional.empty()` | No identity was provided. |
| `.mapToInt(...).average()` | `OptionalDouble.empty()` | The average of an empty set is not automatically 0. |
| `.collect(groupingBy(key))` | Empty `Map` | No phantom groups are generated. |

Example:

```java
import java.math.BigDecimal;
import java.util.List;
import java.util.Optional;
import java.util.stream.Stream;

List<BigDecimal> amounts = List.of();
BigDecimal sum = amounts.stream()
        .reduce(BigDecimal.ZERO, BigDecimal::add); // 0

Optional<BigDecimal> max = amounts.stream()
        .max(BigDecimal::compareTo);              // empty

boolean allPositive = amounts.stream()
        .allMatch(x -> x.signum() > 0);            // true

boolean anyPositive = amounts.stream()
        .anyMatch(x -> x.signum() > 0);            // false
```

**Common mistake:** using `allMatch` as proof that “at least one valid record existed.” On an empty set, the expression still returns `true`. If the business requires data to be present, check `count > 0` or `!isEmpty()` as well.

### 3.2. Different Empty Scenarios in a Pipeline

Separate test cases are needed for each source of an empty outcome:

1. **Empty source:** zero records read in the processing interval; may be normal or a source failure depending on SLA.
2. **All filtered out:** source has data, but every record is excluded by business rules. Verify `read > 0`, `filtered = read`, and `accepted = 0`.
3. **All quarantined:** all records violate the contract. Do not simply report “no data”; preserve counts along with error codes.
4. **Join yields no matches:** input has data, but inner join returns 0 rows. Check keys, time ranges, and reference tables.
5. **A group/window has no events:** decide whether to **emit no aggregate row** or **emit a zero value**; these two choices carry different meanings.
6. **Sink receives an empty batch:** per contract, may record metadata “empty batch processed” without creating business records.

Do not write one `empty input -> empty output` test and assume all six cases are covered.

### 3.3. Aggregation Identity vs. Absence of Data

Mathematically, the sum of an empty set is typically defined as the identity element `0`. However, in business reporting, **zero revenue** and **no data yet to report** may need to be displayed differently.

Example:

```java
var numbers = List.<Integer>of();

int sum = numbers.stream().mapToInt(Integer::intValue).sum(); // 0
var average = numbers.stream().mapToInt(Integer::intValue)
        .average();                                           // OptionalDouble.empty()
```

If a chart must distinguish “no events received” from “transactions received whose sum is 0,” store both `count` and `sum`, or represent an aggregate result as `Optional`. Do not infer `count == 0` from `sum == 0`.

## 4. Testing `null` at the Right Data Layer

### 4.1. A `null` List Differs from a `null` Element

The following three cases are distinct:

```java
List<String> a = null;                    // Entire collection does not exist
List<String> b = List.of();               // Valid, empty collection
List<String> c = new java.util.ArrayList<>();
c.add(null);                              // Collection containing one null element
```

Factories such as `List.of(...)`, `Set.of(...)`, and `Map.of(...)` **reject `null` elements, keys, and values**. Therefore, `List.of((String) null)` throws `NullPointerException` right when constructing the fixture; that failure occurs before the function under test is even called.

To test a `null` element, use `ArrayList` and `add(null)`, or a collection permitted to hold `null`. Keep the error only if testing that API's rejection behavior is intentional.

### 4.2. `null` in Required vs. Optional Fields

For example, `customerId = null` must be handled according to the contract. For an optional field like `couponCode`, `null` may mean no promo code was used. Do not apply a blanket “all null fields are invalid” rule to every data model.

| Field | Nullable? | Example Behavior |
| --- | --- | --- |
| `eventId` | No | Reject, code `MISSING_ID`. |
| `customerId` | No | Reject, code `MISSING_CUSTOMER`. |
| `amountText` | No | Reject, code `INVALID_AMOUNT_FORMAT`. |
| `occurredAtText` | No | Reject, code `INVALID_TIMESTAMP`. |
| `couponCode` (if any) | Yes | No promotion applied. |

Test `null`, empty string `""`, whitespace-only string `"  "`, the literal string `"null"`, and a missing JSON field separately. They do not necessarily share the same semantics. A rule using `trim()` only removes whitespace as defined by Java; if Unicode whitespace is supported, the contract must state so explicitly.

### 4.3. Java APIs That Easily Cause Surprises

- `Stream.ofNullable(x)` in Java 9+ creates a 0- or 1-element stream depending on `x`; useful for intentionally skipping an optional value, but **should not be used to silently drop invalid records**.
- `Optional.of(null)` throws `NullPointerException`, whereas `Optional.ofNullable(null)` returns `Optional.empty()`.
- `Collectors.groupingBy(classifier)` in Java Collections normally rejects `null` grouping keys; if data might miss keys, validate before grouping.
- `Collectors.toMap` with duplicate keys throws `IllegalStateException` if no merge function is given; the chosen merge policy must reflect the contract.
- `List.copyOf` and `Map.copyOf` forbid `null` elements or values; a defensive copy can expose bad data very late in a pipeline.

Tests should pinpoint **which validation boundary is responsible for catching the error**, rather than waiting for a collector to throw a hard-to-trace exception.

## 5. Testing Boundary Values for Numbers and Money

Suppose the illustrative contract specifies `amount` as a decimal string without thousands separators and at most two digits after the decimal point, with:

\[
0 < amount \le 1{,}000{,}000.00
\]

The smallest representable valid value in this contract is `0.01`; the largest is `1000000.00`.

### 5.1. Boundary Testing Table

| Input | Expected | Why Test It |
| --- | --- | --- |
| `"0.01"` | Accept | Smallest positive value with two decimal places. |
| `"0.00"` | Reject, out of range | Valid syntax, but does not satisfy `> 0`. |
| `"-0.01"` | Reject, out of range | Negative boundary just below 0. |
| `"1000000.00"` | Accept | Exactly at the inclusive upper bound. |
| `"1000000.01"` | Reject, out of range | Exceeds upper bound by one smallest unit. |
| `"999999.99"` | Accept | Immediately below the upper bound. |
| `"1.23"` | Accept | Two decimal places. |
| `"1.234"` | Reject, invalid format | Three decimal places exceed specification. |
| `"1e3"` | Reject, invalid format | Scientific notation is outside this contract's grammar. |
| `"1,23"` | Reject, invalid format | Commas are not accepted in the example grammar. |
| `"0001.00"` | Reject, invalid format | Example contract disallows leading zeros. |
| `"NaN"`, `""`, `null` | Reject | Not a decimal number according to the grammar. |
| `" 1.20 "` | Accept as `1.20` | Because the example specifies leading/trailing `trim()`. |

In another contract, commas, leading zeros, or scientific notation might be valid. Tests are an implementation of the **chosen rule**, not a universal definition of all numeric representations.

### 5.2. Why Use `BigDecimal` and `compareTo`?

Money should not be computed using `double` when exact decimal results are required. Use:

```java
BigDecimal value = new BigDecimal("0.10");
BigDecimal total = value.add(new BigDecimal("0.20"));

boolean equalByValue = total.compareTo(new BigDecimal("0.30")) == 0;
```

`BigDecimal.equals` also compares *scale*. For instance, `new BigDecimal("1.0").equals(new BigDecimal("1.00"))` is `false`, while `compareTo(...) == 0` is `true`. If tests care about monetary value, use `compareTo`; if tests also care about decimal representation (scale), check scale separately.

To test integer boundaries, include `Integer.MAX_VALUE`, `Long.MAX_VALUE`, and sums exceeding the limit. For integers, use explicit overflow rules—such as `Math.addExact` throwing `ArithmeticException` instead of returning a wrapped-around value. Even with `BigDecimal`, bound input length and business range to prevent unexpected huge-number processing.

## 6. Testing Time and Window Boundaries

When grouping by time, many bugs occur right at window start/end points. Suppose a window is **half-open**:

\[
[start, end)
\]

An event belongs to the window if `!eventTime.isBefore(start) && eventTime.isBefore(end)`.

```java
import java.time.Instant;

Instant start = Instant.parse("2026-01-01T10:00:00Z");
Instant end   = Instant.parse("2026-01-01T11:00:00Z");

boolean atStart = !start.isBefore(start) && start.isBefore(end); // true
boolean atEnd   = !end.isBefore(start) && end.isBefore(end);     // false
```

Test at least: one time unit before `start`, exactly at `start`, right after `start`, right before `end`, exactly at `end`, and right after `end`. Pick the proper resolution (`Instant` can hold nanoseconds); do not implicitly treat one second as the smallest unit if data carries milliseconds or nanoseconds.

### Timezone, Event Time, and Processing Time

- `2026-01-01T10:00:00Z` and `2026-01-01T17:00:00+07:00` represent the exact same `Instant`. Tests must reflect the chosen interpretation.
- A timestamp without an offset, like `2026-01-01T10:00:00`, is insufficient to infer a global point in time without a timezone.
- `eventTime` is when the event occurred; `processingTime` is when the system processes it. They can differ, especially when events arrive late.
- In streaming, watermarks and lateness policies determine whether a boundary-adjacent event is accepted, updates the window, or goes to a late branch.
- With local calendars, you may need to test Daylight Saving Time (DST) transitions, nonexistent hours, or repeated hours. Never rely on the machine's default timezone when tests need reproducibility.

If a test uses “current time,” inject `Clock.fixed(...)` or pass a fixed timestamp. A test depending directly on `Instant.now()` might pass today and fail on another day.

## 7. Testing Invalid Records at Different Levels

An invalid record is not merely an unparseable string.

| Level | Example | Appropriate Verification and Action |
| --- | --- | --- |
| Syntax | Truncated JSON, wrong CSV column count. | Parser reports error with source/record ID; avoid silent drops. |
| Schema | Missing required field, wrong field type. | Validator reports field and schema version. |
| Semantics | Negative amount, status outside allowed set. | Reject with business error code. |
| Identity | Missing `eventId`, malformed ID format. | Reject; preserve source metadata. |
| Duplicate | Two events sharing the same processing key. | Distinguish exact duplicate from update version. |
| Conflict | Same key/same version but different payload. | Quarantine or block publication per policy; do not pick arbitrarily. |
| Relational | Unmatched join or one reference key with multiple rows. | Check cardinality and unmatched policy. |
| Temporal | Event too late, ambiguous timezone in timestamp. | Route according to window and lateness contract. |
| Operational | Timeout when looking up reference table. | Distinguish transient retryable errors from permanent data errors. |

Tests must verify not just that *an error occurred*, but that **the error was identified accurately**—for example, `INVALID_AMOUNT_FORMAT` differs from `AMOUNT_OUT_OF_RANGE`. In larger systems, include `sourceId`, `sourceOffset` or line number, and `contractVersion` to reproduce bad records.

### Filtered Records Differ from Invalid Records

If a pipeline keeps orders with `status = PAID`, then an order with `status = CANCELLED` and a valid schema is a **business-filtered** record, not an error record. Conversely, `status = "???"` is an invalid status if the contract allows only `PAID` or `CANCELLED`.

A useful classification:

```text
input
  +-- invalid contract --------> rejected / quarantine
  |
  +-- valid but excluded ------> filtered
  |
  +-- valid and included ------> accepted / downstream
```

When each record follows exactly one branch, the invariant is:

\[
N_{input} = N_{rejected} + N_{filtered} + N_{accepted}
\]

If the pipeline has no `filtered` branch yet, the equation simplifies to `input = rejected + accepted`. When fan-out or a 1–n join occurs, do not apply this equation directly to the output row count of that stage.

## 8. Java 17 Example: Testing All Four Error Groups in One Pipeline

This example applies the contract:

- A `null` list is an API caller bug and is rejected before processing.
- An empty list returns a valid empty report.
- `null` elements and missing required fields go to `rejected`.
- `amountText` after `trim()` must match the grammar `-?(0|[1-9][0-9]*)(\.[0-9]{1,2})?` and lie in `(0, 1000000.00]`.
- `occurredAtText` must be parseable by `Instant.parse`, meaning it includes enough offset information to resolve to an `Instant`.
- Each input produces **exactly one** accepted or rejected outcome. Accepted data is summed by customer using the Java Stream API.

Save the following as `BoundaryTestingDemo.java`. The demonstration uses only standard Java 17 and requires no JUnit or external libraries.

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.time.format.DateTimeParseException;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.regex.Pattern;
import java.util.stream.Collectors;

public class BoundaryTestingDemo {
    private static final BigDecimal MAX = new BigDecimal("1000000.00");
    private static final Pattern AMOUNT_PATTERN = Pattern.compile(
            "-?(?:0|[1-9][0-9]*)(?:\\.[0-9]{1,2})?"
    );

    record RawOrder(
            String id,
            String customerId,
            String amountText,
            String occurredAtText
    ) {}

    record Order(
            String id,
            String customerId,
            BigDecimal amount,
            Instant occurredAt
    ) {}

    enum IssueCode {
        NULL_RECORD,
        MISSING_ID,
        MISSING_CUSTOMER,
        INVALID_AMOUNT_FORMAT,
        AMOUNT_OUT_OF_RANGE,
        INVALID_TIMESTAMP
    }

    record Rejected(int inputIndex, String rawId, List<IssueCode> reasons) {
        Rejected {
            reasons = List.copyOf(reasons);
            if (reasons.isEmpty()) {
                throw new IllegalArgumentException("rejection needs a reason");
            }
        }
    }

    record Report(
            List<Order> accepted,
            List<Rejected> rejected,
            Map<String, BigDecimal> totals
    ) {
        Report {
            accepted = List.copyOf(accepted);
            rejected = List.copyOf(rejected);
            totals = Collections.unmodifiableMap(new TreeMap<>(totals));
        }
    }

    private static String clean(String text) {
        return text == null ? "" : text.trim();
    }

    static Report process(List<RawOrder> source) {
        if (source == null) {
            throw new IllegalArgumentException("source list must not be null");
        }

        List<Order> accepted = new ArrayList<>();
        List<Rejected> rejected = new ArrayList<>();

        for (int index = 0; index < source.size(); index++) {
            RawOrder raw = source.get(index);
            if (raw == null) {
                rejected.add(new Rejected(
                        index, null, List.of(IssueCode.NULL_RECORD)
                ));
                continue;
            }

            List<IssueCode> reasons = new ArrayList<>();
            String id = clean(raw.id());
            String customer = clean(raw.customerId());

            if (id.isEmpty()) {
                reasons.add(IssueCode.MISSING_ID);
            }
            if (customer.isEmpty()) {
                reasons.add(IssueCode.MISSING_CUSTOMER);
            }

            String amountText = clean(raw.amountText());
            BigDecimal amount = null;

            if (!AMOUNT_PATTERN.matcher(amountText).matches()) {
                reasons.add(IssueCode.INVALID_AMOUNT_FORMAT);
            } else {
                amount = new BigDecimal(amountText);
                if (amount.signum() <= 0 || amount.compareTo(MAX) > 0) {
                    reasons.add(IssueCode.AMOUNT_OUT_OF_RANGE);
                }
            }

            Instant occurredAt = null;
            try {
                occurredAt = Instant.parse(clean(raw.occurredAtText()));
            } catch (DateTimeParseException exception) {
                reasons.add(IssueCode.INVALID_TIMESTAMP);
            }

            if (reasons.isEmpty()) {
                accepted.add(new Order(id, customer, amount, occurredAt));
            } else {
                rejected.add(new Rejected(index, raw.id(), reasons));
            }
        }

        Map<String, BigDecimal> totals = accepted.stream()
                .collect(Collectors.groupingBy(
                        Order::customerId,
                        TreeMap::new,
                        Collectors.mapping(
                                Order::amount,
                                Collectors.reducing(
                                        BigDecimal.ZERO, BigDecimal::add
                                )
                        )
                ));

        return new Report(accepted, rejected, totals);
    }

    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    private static boolean hasReason(
            Report report, int inputIndex, IssueCode code
    ) {
        return report.rejected().stream().anyMatch(r ->
                r.inputIndex() == inputIndex && r.reasons().contains(code)
        );
    }

    public static void main(String[] args) {
        // 1. Empty set must be valid.
        Report empty = process(List.of());
        check(empty.accepted().isEmpty(), "empty accepted");
        check(empty.rejected().isEmpty(), "empty rejected");
        check(empty.totals().isEmpty(), "empty totals");

        // 2. Null list must be rejected immediately.
        boolean nullInputRejected = false;
        try {
            process(null);
        } catch (IllegalArgumentException expected) {
            nullInputRejected = true;
        }
        check(nullInputRejected, "null source must fail fast");

        // 3. Boundary dataset: 2 valid and 6 rejected.
        List<RawOrder> rows = new ArrayList<>();
        rows.add(new RawOrder("o-1", " C-01 ", "0.01",
                "2026-01-01T00:00:00Z"));
        rows.add(new RawOrder("o-2", "C-01", "1000000.00",
                "2026-01-01T00:01:00Z"));
        rows.add(new RawOrder("o-3", "C-02", "0.00",
                "2026-01-01T00:02:00Z"));
        rows.add(new RawOrder("o-4", "C-02", "abc",
                "2026-01-01T00:03:00Z"));
        rows.add(null); // Do not use List.of(null): factory throws an error.
        rows.add(new RawOrder("o-6", null, "12.00",
                "2026-01-01T00:05:00Z"));
        rows.add(new RawOrder("o-7", "C-03", "1.234",
                "2026-01-01T00:06:00Z"));
        rows.add(new RawOrder("o-8", "C-03", "1.00",
                "bad-timestamp"));

        Report report = process(rows);

        check(report.accepted().size() == 2, "accepted count");
        check(report.rejected().size() == 6, "rejected count");
        check(report.accepted().size() + report.rejected().size()
                == rows.size(), "conservation count");

        check(hasReason(report, 2, IssueCode.AMOUNT_OUT_OF_RANGE),
                "zero amount rejected");
        check(hasReason(report, 3, IssueCode.INVALID_AMOUNT_FORMAT),
                "malformed amount rejected");
        check(hasReason(report, 4, IssueCode.NULL_RECORD),
                "null row rejected");
        check(hasReason(report, 5, IssueCode.MISSING_CUSTOMER),
                "missing customer rejected");
        check(hasReason(report, 6, IssueCode.INVALID_AMOUNT_FORMAT),
                "scale violation rejected");
        check(hasReason(report, 7, IssueCode.INVALID_TIMESTAMP),
                "bad timestamp rejected");

        check(report.totals().size() == 1, "single group");
        check(report.totals().get("C-01")
                .compareTo(new BigDecimal("1000000.01")) == 0,
                "exact decimal sum");

        System.out.printf(
                "empty -> accepted=%d, rejected=%d, totals=%s%n",
                empty.accepted().size(),
                empty.rejected().size(),
                empty.totals()
        );
        System.out.printf(
                "mixed -> accepted=%d, rejected=%d, totals=%s%n",
                report.accepted().size(),
                report.rejected().size(),
                report.totals()
        );
        System.out.println("checks -> PASS");
    }
}
```

Expected output:

```text
empty -> accepted=0, rejected=0, totals={}
mixed -> accepted=2, rejected=6, totals={C-01=1000000.01}
checks -> PASS
```

**What the example proves:** `null` is handled layer by layer; the two boundary amount marks are accepted; six invalid items are preserved as rejections with index and error codes; `BigDecimal` addition retains exact `1000000.01`; empty set results produce no phantom groups.

**Intentional limits of the example:** `process` does not deduplicate `id`, join with a customer catalog, perform watermark handling, or publish to a sink. Each of those properties requires additional contracts and test cases. The `1000000.00` upper bound applies **per order**, so the sum of multiple orders is allowed to exceed this limit.

## 9. Turning Example Sets into Automated Tests

An effective test suite should combine:

- **Table-driven unit tests**: each input row checks one rule and returns an exact error code.
- **Integration tests**: run through parser, validator, join, storage, and error outputs; verify metadata is not lost.
- **Property-based tests**: generate many controlled inputs to verify invariants, avoiding covering only a few familiar examples.
- **Metamorphic tests**: transform inputs in ways whose impact on output is predictable, such as permuting order in a commutative sum.
- **Fault/replay tests**: simulate timeouts, replays, late records, and re-writes after commit.

### 9.1. Sample Test Case Matrix

| ID | Category | Input / Change | Key Assertion |
| --- | --- | --- | --- |
| T01 | Empty set | `[]` | Empty result, both counts equal 0. |
| T02 | Source null | `process(null)` | Throws `IllegalArgumentException`. |
| T03 | Null element | `[null]` in `ArrayList` | 1 rejected, `NULL_RECORD`, index 0. |
| T04 | Null field | `id = null` | `MISSING_ID`. |
| T05 | Empty field | `id = ""` | `MISSING_ID`. |
| T06 | Whitespace only | `id = "   "` | `MISSING_ID` after `trim()`. |
| T07 | Missing relational field | `customerId = null` | `MISSING_CUSTOMER`. |
| T08 | Smallest valid value | `amount = "0.01"` | Accepted. |
| T09 | Exactly at rejected lower bound | `amount = "0.00"` | `AMOUNT_OUT_OF_RANGE`. |
| T10 | Negative adjacent to threshold | `amount = "-0.01"` | `AMOUNT_OUT_OF_RANGE`. |
| T11 | Immediately below upper bound | `amount = "999999.99"` | Accepted. |
| T12 | Exactly at upper bound | `amount = "1000000.00"` | Accepted. |
| T13 | Exceeds upper bound | `amount = "1000000.01"` | `AMOUNT_OUT_OF_RANGE`. |
| T14 | Wrong decimal digit count | `amount = "1.234"` | `INVALID_AMOUNT_FORMAT`. |
| T15 | Non-numeric string | `amount = "abc"` | `INVALID_AMOUNT_FORMAT`. |
| T16 | Other numeric format | `amount = "1e3"` or `"1,23"` | Rejected under published grammar. |
| T17 | Null amount | `amountText = null` | `INVALID_AMOUNT_FORMAT`. |
| T18 | Malformed timestamp | `"bad-timestamp"` | `INVALID_TIMESTAMP`. |
| T19 | Timestamp missing offset | `"2026-01-01T10:00:00"` | `INVALID_TIMESTAMP`. |
| T20 | Equivalent timestamps | `10:00Z` and `17:00+07:00` same day | Two `Instant` values are equal. |
| T21 | Window start boundary | `eventTime == start` | Belongs to window `[start,end)`. |
| T22 | Window end boundary | `eventTime == end` | Does not belong to window `[start,end)`. |
| T23 | All records invalid | All fall into rejected | `accepted=0`, rejected equals source size. |
| T24 | All filtered out | All valid, but excluded by predicate | `filtered=input`, no result groups. |
| T25 | Duplicate key | Two records with same event ID | Dedup policy enforced at stateful step. |
| T26 | Wrong join cardinality | One reference code has two rows | Does not silently double amounts. |
| T27 | Retry | Resend committed record | No duplicate write if sink promises idempotency. |
| T28 | Sufficiently large dataset | Input exceeds chunk size or memory limit | No data loss at chunk boundaries and no resource exhaustion. |

Tests T25–T28 belong to extended stages and **are not present in the illustrative `process` method**. They must be implemented when the pipeline adds deduplication, joins, sinks, and backpressure/load control.

### 9.2. Do Not Confuse “Caught an Exception” with “Test Passed”

A test case must verify **the right exception type, right origin, and right timing**. For instance:

```java
// Not a good test: the error may occur while constructing the fixture.
List<String> invalid = List.of((String) null);

// Proper fixture for testing a function handling null elements.
List<String> withNullRow = new java.util.ArrayList<>();
withNullRow.add(null);
```

With JUnit 5, `assertThrows(IllegalArgumentException.class, () -> process(null))` is appropriate for checking the API contract. For invalid records expected to be quarantined, tests should inspect `rejected` and error codes—**not** use `assertThrows` if the feature is designed to handle errors at the record level.

For standalone tests, `main` with `check(...)` above detects deviations via `AssertionError` as soon as an invariant is broken. This technique does not replace a JUnit suite when a project needs multiple test suites, reporting, and CI integration.

## 10. Invariants: Testing Correctness Across the Entire Dataset

Some bugs do not show up when inspecting records individually. Write tests checking relationships across aggregate numbers.

### 10.1. Count Reconciliation

If each record takes exactly one branch—`accepted` or `rejected`—we have:

\[
|input| = |accepted| + |rejected|
\]

If the pipeline also has a `filtered` branch, the formula becomes:

\[
|input| = |accepted| + |filtered| + |rejected|
\]

Both assume every source record is classified exactly **once** and that counts share the same scope/batch run. Do not compare the number of **processing attempts** after retries against the count of **logical records** and conclude data was duplicated.

### 10.2. Sum Reconciliation

When all records share the same currency unit, each record contributes exactly once, and groups partition the accepted set:

\[
\sum_{o \in accepted} o.amount
=
\sum_{g \in groups} total(g)
\]

Use `BigDecimal.compareTo` instead of string comparison to verify monetary values. With mixed currencies, group by currency or convert using controlled rules and exchange rates; never add USD directly to VND.

### 10.3. Metamorphic Testing

It is not always possible to know the full answer ahead of time for a large dataset. You can test transformations that do not alter the essential properties of the output:

- **Permutation:** if grouping and summing by key accurately, permuting input order does not change any group's sum.
- **Batch splitting:** if aggregation has an identity element and associates properly, summing the whole equals merging partition sums.
- **Adding a valid record:** increments `accepted` by one; the group sum increases by the new record's `amount`, assuming no deduplication or other exclusion rules apply.
- **Adding an invalid record:** increments `rejected` by one; sums from valid records stay unchanged.
- **Filtering by a pure predicate:** adding a record failing the filter condition does not change the accepted set.

Note: reversing order **does not** preserve results for algorithms that intentionally pick the “first record,” `findFirst`, order-dependent window operations, non-commutative merges, or rules keeping the latest event based on arrival order. Tests must follow the specific operation's guarantees.

### 10.4. Verifying Preservation of Error Information

Beyond counts, verify each rejected record includes:

- A stable error code distinguishing syntax errors from business-rule violations.
- Source ID, line number, or partition/offset to locate the data if available.
- Contract version and processing step version in systems with schema evolution.
- Error payloads handled under security policies, avoiding writing sensitive data to logs by default.
- A reprocessing mechanism so corrected data is neither lost nor accidentally published multiple times.

Verifying data *lineage* helps explain why a metric changed after fixing data or upgrading a contract.

## 11. Edge Cases Specific to Filtering, Deduplication, Joining, and Grouping

### 11.1. Filtering and Routing

For `filter`, test three cases: all records kept, all excluded, and some kept. If the condition depends on nullable fields, validate at the boundary before `filter`, or explicitly define how the predicate handles `null`. Avoid dropping bad records via `.filter(x -> x != null)` without metrics/lineage.

### 11.2. Deduplication and Keyed Updates

The definition of “duplicate” must specify the comparison key and scope:

- Same `eventId` and identical payload: may be an exact replay.
- Same `eventId` with a newer version: may be a valid update.
- Same key and same version but different contents: may be a conflict; cannot automatically pick “last wins” without a rule.
- Same key outside the state retention window: information may no longer exist to detect duplicates.

Edge cases should include multiple records with the same key, blank keys, differing casing, post-normalization keys, identical timestamps, identical versions, and out-of-order arrivals. Separately test the impact of retries, state TTL, and checkpoints.

### 11.3. Joins

Test both left/right tables empty, unmatched keys, `null` keys, duplicate reference keys, and 1–1/1–n/n–n relationships. An **inner join** between a left set with one record and a right table with two duplicate-key rows produces two rows; if business expects 1–1, that is a bug that must be caught.

Check not only row counts before/after joining, but also **post-join totals**, because counts can inflate while individual rows look valid on their own. A `left join` needs clear rules for missing reference fields; `null` can mark “not found,” but downstream must distinguish it from corrupt reference data.

### 11.4. Grouping and Aggregation

Necessary cases: empty group, single element, multiple elements with the same key, multiple keys, all records rejected, `null` group key, zero sum, sum exceeding numeric type limits, single currency, and mixed currencies.

If using `Collectors.toMap`, test merging on duplicate keys. If using `groupingBy`, handle `null` keys beforehand. When running `parallelStream()`, check that addition/merge operators are properly associative and accumulators do not illegally share mutable state; with `BigDecimal` money and exact addition, partition splitting can be verified via reconciliation.

## 12. Extending Tests to Batch, Streaming, and Distributed Processing

| Model | Special Cases Required | Expected Evidence |
| --- | --- | --- |
| Batch | Empty file; header-only file; rows missing columns; truncated batch; batch with 100% bad records; chunk split right at boundary. | Exact read/excluded/quarantined counts; consistent checkpoint and output. |
| Streaming | Late events; event right at `windowEnd`; no events in a window; duplicate delivery; advancing watermark; paused source. | Clear late-event policy; accurate window state; no extra/missing results outside contract. |
| Distributed | Empty partition; rebalance; retries and replays; duplicate keys across partitions; merging partial aggregates; failure after partial write. | Merged sum equals reference sum; accurate idempotency and checkpoint/commit. |
| Parallel processing | Empty data; error in one task; cancellation; timeout; race condition; exceeding queue capacity. | No infinite hangs; errors not lost; no unsafe mutable state; expected record counts written. |

### 12.1. Do Not Mix Time Semantics

Streaming tests should separate:

- **Event time**: timestamp inside the payload, determining the event window.
- **Processing time**: time when the worker receives and processes the record.
- **Ingestion time**: time when the source record enters the system, if applicable.
- **Watermark**: logical marker estimating event-time progress per framework/policy.
- **Lateness allowance**: grace period accepted after window closure if supported by the framework.

Across different frameworks, watermarks and result re-emissions can vary. Tests must specify the engine, windowing policy, timer trigger mechanism, and expected emissions/updates; do not assume one universal policy for every system.

### 12.2. A Record Processed Multiple Times Yet Published Only Once

Retries can increase `attempts` without increasing `committed`. Track separately:

\[
attempts \ge unique\_processed \ge committed
\]

The second inequality holds only if `unique_processed` is defined to include every logical record on which a processing decision was made, `committed` counts successfully written logical records, and no mechanism creates extra output records; with fan-out or aggregation, do not apply this inequality directly. Tests must state the **counting unit** and **commit scope**.

A useful failure scenario: a batch is processed, the sink commits successfully, yet the worker loses acknowledgment and retries. Expected results depend on idempotency keys, transactions, and checkpoints; do not merely verify that re-running the handler “throws no error.”

## 13. Designing Reliable Fixtures and Oracles

A good **fixture** is small yet isolates the root cause. For instance, to test `amount = "1.234"`, all other fields should be valid; if the timestamp is also invalid at the same time, tests must explicitly assert **both** errors if the validator collects all violations.

A **test oracle** is the basis for determining the correct result. For data pipelines, an oracle can be:

1. An input/output table calculated manually for a small dataset.
2. A simple sequential loop reference implementation compared against Stream/parallel versions.
3. Invariants on counts, summation, lineage, and unique keys.
4. A fixed contract version verified by both producer and consumer.

Do not generate “expected results” using the exact same algorithm and code path as the function under test; otherwise, bugs may appear on both sides and tests will still report PASS.

### 13.1. Testing at Inputs and Outputs

At each stage, maintain a specification table:

| Component | What to Know |
| --- | --- |
| Input precondition | Data types, nullability, schema/version, source, and ordering. |
| Expected behavior | Accepted, filtered, rejected, retry, or fail-fast. |
| Output postcondition | Normalized types, keys, values, timestamps, counts. |
| Error evidence | Error code, reason, offset, contract version. |
| Reconciliation | Counts and sums before/after, comparison scope. |
| State/replay | Deduplication keys, checkpoints, state retention limits. |

This design catches errors right at the boundary where they arise, rather than noticing only when the final aggregate is wrong.

### 13.2. Tests Need Determinism

- Use fixed timestamps, explicit timezones, and fixed seeds for randomly generated data.
- Sort using a comparator with tie-breakers when results require deterministic ordering.
- Do not rely on `HashMap` iteration order when comparing output strings.
- Use `BigDecimal.compareTo` if only numerical value matters; verify scale separately when the contract requires it.
- Verify error/quarantine cases as well, rather than asserting only successful rows.
- For parallel/distributed runs, verify contents by key and invariants; verify ordering only when the API guarantees ordering.

## 14. Runtime Observability and Quality Alerts

Pre-deployment tests should go hand in hand with operational metrics to detect data anomalies not yet seen in fixtures.

| Metric / Signal | Used to Detect | What to Avoid |
| --- | --- | --- |
| `input_records_total` | Unexpectedly empty batches or traffic drops. | Treating every empty batch as an error. |
| `accepted_records_total` | Missing valid output. | Failing to subtract filtered/rejected records. |
| `filtered_records_total` | Filter predicate changed behavior. | Lumping filtered with invalid. |
| `rejected_records_total` | Spike in invalid records. | Ignoring rejection reasons. |
| `contract_violation_total{code,stage,version}` | Sudden spike in one violation type. | Putting `eventId` as a metric label causing high cardinality. |
| `duplicate_records_total` | Replay or missing dedup. | Treating every update as a meaningless duplicate. |
| `late_events_total` | Late arrivals or skewed watermarks. | Failing to define lateness relative to event time. |
| `publish_retries_total` / `committed_outputs_total` | Retries and duplicate write risks. | Using attempts in place of committed results. |

An error-rate alert requires a clear denominator. For example:

\[
rejectionRate = \frac{rejected}{accepted + filtered + rejected}
\]

This formula applies only when every record goes to exactly one branch and the denominator is non-zero. **For an empty batch, the error rate is undefined**; do not automatically assign 0% and conclude data quality is good.

For bad data, logs should support traceability while avoiding leaking sensitive information; log source identifiers and error codes instead of dumping full payloads by default.

## 15. Common Test Design Mistakes

1. **Testing the happy path with 10 records while skipping empty input.** Consequence: `findFirst().get()` or `average().getAsDouble()` can throw when there is no data.
2. **Using `List.of(null)` to test a null record.** Consequence: the fixture crashes before the code under test even runs.
3. **Replacing `null` with `0` or `""` without a contract.** Consequence: totals look valid while bad data is masked.
4. **Asserting only that an exception was thrown.** Consequence: a completely unrelated bug still makes the test PASS.
5. **Testing only the midpoint of a valid range.** Consequence: fails to distinguish `<` from `<=`, or off-by-one-unit errors at boundaries.
6. **Comparing `BigDecimal` using `equals` when only value matters.** Consequence: `1.0` is treated as different from `1.00` even though business considers them equal amounts.
7. **Counting output rows after a join as if joins were always 1–1.** Consequence: misses sum-doubling bugs.
8. **Letting malformed data pass into `filter` and vanish.** Consequence: no error trace or quality ratio.
9. **Using `Instant.now()` in expected results.** Consequence: tests depend on execution time and become hard to reproduce.
10. **Testing only one partition or one record order.** Consequence: misses merge, dedup, and race-condition bugs.
11. **Treating retry counts as unique record counts.** Consequence: skewed metrics and dashboards during incidents.
12. **Testing outputs with the exact same algorithm as the implementation.** Consequence: calculation bugs get copied into the oracle.

## 16. Practice Exercises

### Exercise 1: Matrix of `null` and Empty

Starting from `BoundaryTestingDemo`, add dedicated tests for: an empty list, a list with one null element, `id=null`, `id=""`, `id="   "`, `amountText=null`, and `occurredAtText=null`. For each case, state whether it is accepted/rejected and its error code. Explain why an empty list is valid while a `null` list is rejected under the chosen contract.

### Exercise 2: Right at the Threshold

Add tests for `0.00`, `0.01`, `999999.99`, `1000000.00`, `1000000.01`, `1.234`, `1e3`, `1,23`. Verify outcomes against the table in Section 5. Then change the contract to `amount >= 0` and list the exact tests that must be updated along with the new business meaning.

### Exercise 3: Empty After Filtering

Add a `status` field with valid values `PAID` or `CANCELLED`. Aggregate only `PAID`. Write a test where all records are `CANCELLED` and none are invalid. Results must prove `filtered == input`, `rejected == 0`, `accepted == 0`; do not misclassify `CANCELLED` as a data error.

### Exercise 4: Join with Wrong Cardinality

Create a list of normalized orders and a customer catalog by ID. Design a reference dataset containing two rows with the same `customerId` and demonstrate how a naive join doubles the monetary total. Add a unique-key check before joining and assert that the pipeline blocks the wrong result.

### Exercise 5: Window Boundaries and Replay

Use the window `[10:00Z,11:00Z)` and events at `09:59:59.999Z`, `10:00:00Z`, `10:59:59.999Z`, `11:00:00Z`. Verify the window membership rules. Then replay a valid event and verify the deduplication/idempotency policy of a mock sink.

### Exercise 6: Property-Based Testing

Randomly generate many lists containing valid records, null records, null fields, and invalid amounts (using a fixed seed). Verify `input.size() == accepted.size() + rejected.size()` and that no rejected record enters the sum. Add list permutation and verify the revenue map does not change if there are no order-dependent rules.

## 17. Checklist Before Concluding Pipeline Testing

- [ ] Document the contract for `null` at the collection, element, and field levels.
- [ ] Include tests for empty input, empty output after filtering, all-invalid input, and unmatched joins.
- [ ] Include tests immediately below, right at, and immediately above each numeric, time, and size threshold.
- [ ] Distinguish syntax errors, schema errors, business errors, missing references, and operational errors.
- [ ] Every invalid record receives an explicit reject/quarantine decision rather than being silently filtered out.
- [ ] Aggregations and counts reconcile under the same scope and units.
- [ ] Include tests for duplicates, conflicts, retries, replays, and checkpoint recovery when those stages exist.
- [ ] Include tests for late data, window start/end points, and timezones when time logic exists.
- [ ] Tests do not depend on `HashMap` ordering, real clocks, machine timezones, or unseeded randomness.
- [ ] Fixtures and oracles are independent and explainable; error codes and lineage are inspectable.
- [ ] When parallel/distributed execution is added, include tests for multiple partitions, merges, and resource limits.
- [ ] Quality metrics distinguish accepted, filtered, rejected, attempts, and committed.

## Conclusion

Testing **empty sets, `null`s, boundary values, and invalid records** is part of the data contract at every stage boundary. With Java Collections and the Stream API, you must understand empty-set behavior and how APIs handle `null`; with numbers, timestamps, and joins, you must verify exact limits and invariants. When scaling to batch, streaming, or distributed execution, you also need to verify state, watermarks, retries, checkpoints, and output publishing. A good test suite preserves **valid results**, **rejection reasons**, and **reconcilability**, so a data processing pipeline can explain its behavior even in the hardest cases.
