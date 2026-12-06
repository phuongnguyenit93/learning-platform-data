# Rules for Including or Excluding Interval Boundary Points

In **DATA_PROCESSING** pipelines, filtering, classification, joining, and aggregation operations repeatedly have to answer a deceptively simple question: does a value lie **inside** or **outside** an interval? That might be an order occurring on a given day, a monetary amount falling in a discount tier, a measurement belonging to a 5-minute window, or a price version still effective at transaction time.

Without an explicit rule for **whether boundary points are included in an interval**, the same record can get counted in **two groups**, omitted from **both groups**, joined to two reference rows by mistake, or marked "late" inconsistently. Bugs typically strike right at exact start or end values, so they rarely surface when testing only with random samples.

This lesson in the **Numbers and Time** chapter establishes a consistent contract for numeric and temporal intervals, demonstrates implementations using **Java Collections and the Stream API**, compares against SQL, and applies it to batch, streaming, event-time windows, distributed joins, resource bounds, error handling, and result verification.

## 1. Four Basic Interval Types

Given two bounds `a` and `b`, assuming `a < b`:

| Notation | Name | Condition for Value `x` to Be Accepted | Includes `a`? | Includes `b`? |
|---|---|---|---|---|
| `[a,b]` | Closed interval | `a <= x && x <= b` | Yes | Yes |
| `[a,b)` | Left-closed, right-open | `a <= x && x < b` | Yes | No |
| `(a,b]` | Left-open, right-closed | `a < x && x <= b` | No | Yes |
| `(a,b)` | Open interval | `a < x && x < b` | No | No |

Example with `a=10`, `b=20`:

| Test Value | `[10,20]` | `[10,20)` | `(10,20]` | `(10,20)` |
|---:|---|---|---|---|
| 9 | No | No | No | No |
| **10** | Yes | **Yes** | No | No |
| 15 | Yes | Yes | Yes | Yes |
| **20** | **Yes** | No | **Yes** | No |
| 21 | No | No | No | No |

One wrong `<`/`<=` comparison can alter results for every record sitting right on a boundary. With money, dates/times, and window indices, "hitting the boundary" is not a rare edge case: rounded prices frequently land on tier cutoffs, while scheduled batches and events frequently land right on the top of the hour.

### "Boundaries" Are Part of the Business Contract

There is no rule saying every interval must be `[a,b)`. Choose according to data semantics:

- Score range "**80 or higher** and **at most 100**" is `[80,100]`.
- Tier range "from 0 to **below 50**" is `[0,50)`.
- "Occurred on Nov 29 in Vietnam time" is typically modeled as `[start of Nov 29, start of Nov 30)`.
- A price version effective from `validFrom` up to before `validTo` is usually `[validFrom,validTo)`.
- "Greater than alert threshold 100" is `(100,+∞)`, not `[100,+∞)`.

Every system reading or computing the same data must apply the **same convention**, even when one layer represents bounds in Java `Instant`, another in SQL `TIMESTAMP`, and another in a streaming engine.

## 2. Why Half-Open Intervals `[start,end)` Usually Fit Partitioning Best

For **adjacent** intervals:

~~~text
[0, 10)  [10, 20)  [20, 30)
   |        |         |
   0------10---------20---------30
~~~

A value equal to `10` belongs **only to the second interval**; a value equal to `20` belongs **only to the third interval**. There is no overlap and no gap at the boundary.

Compare three options:

| Partitioning | At Boundary 10 | Issue |
|---|---|---|
| `[0,10]` and `[10,20]` | Belongs to **two** intervals | Double counting / duplicate writes |
| `[0,10)` and `(10,20]` | Belongs to **neither** interval | Silent data loss |
| `[0,10)` and `[10,20)` | Belongs only to the second interval | Adjacent non-overlapping partition |

Useful properties of half-open intervals:

1. Adjacent intervals concatenate cleanly: `[a,b) ∪ [b,c) = [a,c)` when `a<=b<=c`.
2. Eliminates inventing an "end-of-day instant" tied to clock precision.
3. For integer indices, the size of `[start,end)` is `end-start` when subtraction does not overflow and each integer represents one element.
4. Matches range conventions across Java APIs: `String.substring(begin,end)`, `List.subList(from,to)`, and `IntStream.range(start,end)`.
5. Cleanly splits a snapshot into non-overlapping batches or time windows.

**Choosing half-open is a helpful design convention**, not a license to override business rules. If a contract explicitly mandates closed bounds, enforce them and handle potential overlaps across adjacent tiers.

## 3. Special Cases: Equal Bounds, Inverted Intervals, and Infinity

The rules above assume `start < end`. When equal bounds occur in practice, define them explicitly:

| Interval Type | When `start == end == 10` |
|---|---|
| `[10,10]` | Contains **exactly one value**: 10 |
| `[10,10)` | **Empty** |
| `(10,10]` | **Empty** |
| `(10,10)` | **Empty** |

When `start > end`, such as `[20,10)`, it is usually **invalid input**. Never silently swap the bounds when reversal could signal bad data, timezone bugs, versioning bugs, or calculation errors.

Distinguish:

- **Valid empty interval:** `[t,t)` has zero length and contains no instants.
- **Invalid interval:** `start > end` or mismatched data types/units.
- **Single-point interval:** `[t,t]`, meaningful only when both ends are closed.
- **Unbounded open interval:** `(-∞,b)`, `[a,+∞)`. Infinity is mathematical notation; Java has no true "infinite" `Instant` supporting arbitrary arithmetic. Use `Optional` or optional-bound types with an explicit contract.

**Do not convert a closed interval into a half-open one by arbitrarily adding "the smallest unit."** For example, `[a,b]` equals `[a,b+1)` only over **discrete integers** with step 1, provided `b+1` does not overflow. For `BigDecimal` or `Instant` whose resolution depends on storage, no universal epsilon exists.

### Extreme Bounds

If `end=Long.MAX_VALUE`, computing `end+1` overflows `long`. If a DB stores microseconds while the app stores nanoseconds, "adding one microsecond" can drop records with nanosecond timestamps. The solution is to **preserve `<` or `<=` operators directly per contract**, rather than hacking around them by shifting bounds.

## 4. Numeric Intervals: Integers, BigDecimal, and Floating Point

### Integers and Indices

For an index range from 0 up to before 5:

~~~java
import java.util.stream.IntStream;

int count = (int) IntStream.range(0, 5).count(); // 5
int sum = IntStream.range(0, 5).sum();           // 0+1+2+3+4 = 10

// rangeClosed includes 5:
int countClosed = (int) IntStream.rangeClosed(0, 5).count(); // 6
~~~

`IntStream.range(start,end)` has an open right bound; `IntStream.rangeClosed(start,end)` has a closed right bound. Confusing them causes off-by-one errors when counting records or paging data.

Do not assume from array indexing that every timestamp or monetary amount has a discrete step of 1. In index loops, `for (int i=start; i<end; i++)` aligns with `subList(start,end)`, provided `0<=start<=end<=size` is validated.

### Decimals and `BigDecimal`

For money, rates, or decimal thresholds needing controlled precision, prefer `BigDecimal`:

~~~java
import java.math.BigDecimal;

BigDecimal threshold = new BigDecimal("100.00");
BigDecimal actual = new BigDecimal("100.0");

System.out.println(actual.compareTo(threshold) == 0); // true
System.out.println(actual.equals(threshold));         // false
~~~

`BigDecimal.compareTo` compares **numeric value**, whereas `equals` checks `scale` as well. When testing whether a value sits inside or on a boundary, `compareTo` usually expresses numeric interval semantics more accurately than `equals`:

~~~java
boolean atLeast100 = actual.compareTo(threshold) >= 0;
boolean under100   = actual.compareTo(threshold) < 0;
~~~

Watch out for deduplication and grouping keys, though: `HashSet<BigDecimal>` relies on `equals/hashCode`, so `100.0` and `100.00` can become two separate keys. If business rules treat them as identical, normalize scale per policy or pick an appropriate structure/equivalence rule; never mix interval comparison rules with key identity rules casually.

Avoid creating monetary values via `new BigDecimal(0.1)` when decimal exactness is required; use decimal strings or a well-defined conversion pipeline. Once source data is misparsed or rounded before comparing, boundary checks fail even if `<` is coded right.

### `double`, NaN, and Infinity

IEEE 754 defines special values. If data is `Double.NaN`, both `x >= start` and `x < end` evaluate to `false`. `+Infinity`/`-Infinity` can yield surprises if business rules disallow infinite values.

~~~java
double measurement = Double.NaN;
double start = 0.0;
double end = 100.0;

boolean inRange = Double.isFinite(measurement)
        && measurement >= start
        && measurement < end; // false
~~~

When filtering measurements, define explicit policies for `NaN`, infinity, missing data, and sensor precision. **Never add an arbitrary epsilon** such as `x <= end + 1e-9` because epsilon depends on unit and magnitude; adjacent intervals can begin overlapping, especially when scales vary widely.

## 5. Java 17: Modeling a Numeric Interval with an Explicit Contract

This standalone example can be saved in `DecimalIntervalsDemo.java` and run with Java 17. It models half-open intervals `[start,end)`, where `start=end` is a valid empty interval and `start>end` is rejected.

~~~java
import java.math.BigDecimal;
import java.util.List;
import java.util.Objects;
import java.util.Optional;

public final class DecimalIntervalsDemo {

    record DecimalRange(BigDecimal start, BigDecimal end) {
        DecimalRange {
            Objects.requireNonNull(start, "start");
            Objects.requireNonNull(end, "end");
            if (start.compareTo(end) > 0) {
                throw new IllegalArgumentException(
                        "start must be <= end");
            }
        }

        boolean isEmpty() {
            return start.compareTo(end) == 0;
        }

        boolean contains(BigDecimal value) {
            Objects.requireNonNull(value, "value");
            return start.compareTo(value) <= 0
                    && value.compareTo(end) < 0;
        }

        boolean overlaps(DecimalRange other) {
            Objects.requireNonNull(other, "other");
            if (isEmpty() || other.isEmpty()) {
                return false;
            }
            return start.compareTo(other.end) < 0
                    && other.start.compareTo(end) < 0;
        }

        Optional<DecimalRange> intersection(DecimalRange other) {
            if (!overlaps(other)) {
                return Optional.empty();
            }
            BigDecimal left = start.max(other.start);
            BigDecimal right = end.min(other.end);
            return Optional.of(new DecimalRange(left, right));
        }
    }

    public static void main(String[] args) {
        DecimalRange low = new DecimalRange(
                new BigDecimal("0"), new BigDecimal("100"));
        DecimalRange high = new DecimalRange(
                new BigDecimal("100"), new BigDecimal("500"));
        DecimalRange empty = new DecimalRange(
                new BigDecimal("10"), new BigDecimal("10"));

        for (String text : List.of("0", "99.99", "100.00", "500")) {
            BigDecimal value = new BigDecimal(text);
            System.out.printf(
                    "%s -> low=%s, high=%s%n",
                    text, low.contains(value), high.contains(value));
        }

        System.out.println(low.overlaps(high)); // false
        System.out.println(low.contains(new BigDecimal("100"))); // false
        System.out.println(high.contains(new BigDecimal("100"))); // true
        System.out.println(empty.isEmpty()); // true
        System.out.println(empty.overlaps(low)); // false
    }
}
~~~

Expected output:

~~~text
0 -> low=true, high=false
99.99 -> low=true, high=false
100.00 -> low=false, high=true
500 -> low=false, high=false
false
false
true
true
false
~~~

To represent `[500,+∞)`, design an interval type with an optional right bound or use a predicate `value >= 500`. Never use `Double.POSITIVE_INFINITY` as a `BigDecimal` bound since `BigDecimal` does not support infinity.

### Defining Overlap with Boundary Points

Two intervals `[0,100)` and `[100,500)` **touch** at 100 yet **do not overlap**, because no value lies in both. The overlap condition for two **non-empty** half-open intervals is:

~~~text
a.start < b.end AND b.start < a.end
~~~

This formula requires that **both intervals are non-empty**. If one interval has `start=end`, checking only the two inequalities can falsely report an overlap in certain bound arrangements. That is why `overlaps` in the code checks `isEmpty()` first.

The intersection of two overlapping intervals is:

~~~text
[max(a.start, b.start), min(a.end, b.end))
~~~

For example, `[10,25)∩[20,30)=[20,25)`. If they merely touch at 25, like `[10,25)` and `[25,30)`, the intersection is empty.

## 6. Time: Instant, LocalDate, and the Meaning of "End of Day"

A common bug is writing "events on 2026-11-29" as:

~~~text
occurredAt >= 2026-11-29 00:00:00
AND occurredAt <= 2026-11-29 23:59:59
~~~

That condition **misses** events at `23:59:59.500` or any sub-second fraction. Changing it to `23:59:59.999` still misses microsecond/nanosecond timestamps or suffers precision mismatches between Java and the DB.

The contract should express a business day as a half-open interval:

~~~text
[startOfDay(2026-11-29, zone),
 startOfDay(2026-11-30, zone))
~~~

Every event not before the start of Nov 29 and **strictly before** the start of Nov 30 belongs to Nov 29, regardless of timestamp resolution.

### Distinguishing Temporal Types

| Java Type | Representation | When Appropriate |
|---|---|---|
| `Instant` | Absolute point on the UTC timeline | Event logs, temporal join predicates, range comparisons |
| `LocalDate` | Calendar date with no time or timezone | Report date labels, business dates |
| `ZonedDateTime` | Date-time with timezone/zone rules | Determining local start of day, schedules, DST |
| `LocalDateTime` | Local date-time carrying no offset/zone | Calendar value before attaching zone; never treat directly as instant |
| `Duration` | Exact time span on the instant timeline | "5 minutes after event" |
| `Period` | Calendar days/months/years | "Next month", "next calendar day" |

A `LocalDateTime` of `2026-11-29T00:00` **does not** uniquely identify an instant without a timezone. When workers run in different timezones, never rely on the JVM default timezone to decide business-day bounds.

### Local Days Need Not Be Exactly 24 Hours Long

When a timezone observes DST, a day can be 23 or 25 hours long. Always construct day intervals from **today's start of day** and **tomorrow's start of day in that timezone**, never assuming `start.plus(Duration.ofHours(24))`.

In `Asia/Ho_Chi_Minh`, which currently has no DST, both give the same result on ordinary days; however, multi-country architectures should follow local calendar rules consistently.

## 7. Java 17: Checking Time Intervals and Business Days

Standalone example in `TimeBoundaryDemo.java`. It separates an instant interval `[start,end)` from a calendar day in a specific timezone:

~~~java
import java.time.Duration;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.util.Objects;

public final class TimeBoundaryDemo {

    record TimeRange(Instant start, Instant end) {
        TimeRange {
            Objects.requireNonNull(start, "start");
            Objects.requireNonNull(end, "end");
            if (start.isAfter(end)) {
                throw new IllegalArgumentException("start after end");
            }
        }

        boolean isEmpty() {
            return start.equals(end);
        }

        boolean contains(Instant point) {
            Objects.requireNonNull(point, "point");
            return !point.isBefore(start) && point.isBefore(end);
        }

        boolean overlaps(TimeRange other) {
            if (isEmpty() || other.isEmpty()) {
                return false;
            }
            return start.isBefore(other.end)
                    && other.start.isBefore(end);
        }
    }

    static TimeRange calendarDay(LocalDate date, ZoneId zone) {
        Objects.requireNonNull(date, "date");
        Objects.requireNonNull(zone, "zone");

        Instant start = date.atStartOfDay(zone).toInstant();
        Instant end = date.plusDays(1).atStartOfDay(zone).toInstant();

        return new TimeRange(start, end);
    }

    public static void main(String[] args) {
        ZoneId vietnam = ZoneId.of("Asia/Ho_Chi_Minh");
        LocalDate date = LocalDate.of(2026, 11, 29);
        TimeRange day = calendarDay(date, vietnam);

        System.out.println(day.start());
        // 2026-11-28T17:00:00Z
        System.out.println(day.end());
        // 2026-11-29T17:00:00Z

        System.out.println(day.contains(day.start())); // true
        System.out.println(day.contains(day.end()));   // false
        System.out.println(
                day.contains(day.end().minusNanos(1))); // true

        TimeRange nextDay =
                calendarDay(date.plusDays(1), vietnam);
        System.out.println(day.overlaps(nextDay)); // false
        System.out.println(day.end().equals(nextDay.start())); // true

        ZoneId newYork = ZoneId.of("America/New_York");
        TimeRange dstStart = calendarDay(
                LocalDate.of(2026, 3, 8), newYork);
        TimeRange dstEnd = calendarDay(
                LocalDate.of(2026, 11, 1), newYork);

        System.out.println(Duration.between(
                dstStart.start(), dstStart.end()).toHours()); // 23
        System.out.println(Duration.between(
                dstEnd.start(), dstEnd.end()).toHours());     // 25
    }
}
~~~

Start of day in Vietnam on Nov 29, 2026 corresponds to `17:00Z` on Nov 28; end of day is `17:00Z` on Nov 29. An event exactly equal to the next day's start **does not belong** to the previous day, preventing duplicates when merging daily reports.

The March 8 and November 1, 2026 New York examples illustrate DST transitions under standard time zone data. In system tests, run against the deployed tzdb version; DST legislation can change with regional policy updates.

### Do Not Infer Interval Length from "Label Count"

The interval `[10:00,11:00)` has a duration of **1 hour**, even though infinitely many sub-second timestamps exist continuously inside it. "Minutes in the interval" must be defined by subdivision rules, e.g., 60 one-minute windows. The number of event records inside an interval depends on actual data and cannot be inferred from `Duration.between`.

## 8. Streaming Time Windows: Boundaries Are Grouping Rules

A pipeline aggregating events in **5-minute tumbling windows** typically uses:

~~~text
[10:00,10:05)
[10:05,10:10)
[10:10,10:15)
~~~

Sample events:

| Event ID | Event time | Window |
|---|---|---|
| E1 | 10:00:00.000 | `[10:00,10:05)` |
| E2 | 10:04:59.999 | `[10:00,10:05)` |
| **E3** | **10:05:00.000** | **`[10:05,10:10)`** |
| E4 | 10:09:59.999 | `[10:05,10:10)` |
| **E5** | **10:10:00.000** | **`[10:10,10:15)`** |

If one worker uses `<= end` while another uses `< end`, E3 can be double-counted or dropped depending on routing. Align boundaries in the **window assigner**, rather than patching totals at the end.

### Computing Windows from Epoch

For fixed duration `sizeMillis > 0` anchored to UTC epoch:

~~~text
windowStart = floorDiv(eventEpochMillis, sizeMillis) * sizeMillis
windowEnd   = windowStart + sizeMillis
window      = [windowStart, windowEnd)
~~~

In Java:

~~~java
long sizeMillis = Duration.ofMinutes(5).toMillis();
long epochMillis = eventTime.toEpochMilli();

long startMillis = Math.floorDiv(epochMillis, sizeMillis)
        * sizeMillis;
long endMillis = Math.addExact(startMillis, sizeMillis);

Instant windowStart = Instant.ofEpochMilli(startMillis);
Instant windowEnd = Instant.ofEpochMilli(endMillis);
~~~

This is an **illustrative snippet** assuming `eventTime` exists and falls within epoch millisecond bounds. Guard representation domain and overflow when processing extreme timestamps.

Use `Math.floorDiv` instead of `/` integer division for **pre-epoch** timestamps: Java integer division truncates toward 0, misassigning negative windows. For instance, `-1 / 300000 == 0` under integer division, whereas an event at `-1 ms` must belong to `[-300000,0)`.

When windows follow **calendar days/months** rather than fixed durations, use `ZoneId`, `LocalDate`/`ZonedDateTime`, and business calendars instead of dividing epoch millis by 86,400,000 ms for DST days.

### Sliding and Session Windows

- **Sliding window**: an event intentionally belongs to **multiple windows**. For example, a 10-minute window sliding every 5 minutes overlaps. Do not apply the "each event enters exactly one window" invariant to sliding windows.
- **Session window**: sessions form around *inactivity gaps* and can **merge** when a late event fills the middle. Boundary and merge rules follow the framework/contract rather than tumbling rules.
- **Tumbling window**: when consecutive windows do not overlap and cover the timestamp domain, every valid event time maps to **exactly one** window.

A single off-by-one `=` at a boundary can inflate one window while shrinking the adjacent one, leaving **the daily grand total unchanged**—so tests that only reconcile daily totals will miss the bug.

## 9. Window Boundaries Differ from Watermarks and "Lateness"

Distinguish three concepts:

1. **Membership**: does event time `t` lie inside `[start,end)`?
2. **Watermark**: how far does the engine estimate event time has progressed, based on policy and sources?
3. **Allowed lateness/retention**: after a window produces output, how long can late events still amend/republish it?

For example, E3 has event time `10:05:00` and arrives at `10:08`. It **still belongs** to `[10:05,10:10)` because membership uses event time, not processing time. If E3 arrives late relative to the watermark/closed window, the system may update, route to side output, or drop per policy—never reassign E3 to another window simply because it arrived late.

### Do Not Confuse "End Exclusive" with "When Output Fires"

For `[10:00,10:05)`, event time `10:05` **is excluded from the window**. That does not mean an engine always fires output precisely when wall-clock time hits 10:05. Triggers and completion depend on watermarks, source state, allowed lateness, and framework semantics.

Some frameworks represent a window's maximum millisecond timestamp as `end - 1 ms`; another engine may use the `end` bound directly or a different timer tick precision. **Do not copy trigger formulas blindly across engines**; verify `[start,end)` membership and framework timer rules independently.

### State TTL and Late Data

If a window can still receive late events, state must be retained long enough to update results. Setting TTL equal to the 5-minute window length is rarely sufficient, because broker/network lag, out-of-order arrivals, and recovery times can easily exceed it.

Design explicitly:

- When is a result **provisional**?
- When is it **final**?
- Do records past the cutoff go to a side output or reconciliation log?
- Does the sink apply updates via **upsert/retraction** or append-only?
- Are IDs/versions retained so retries do not double-count?
- How can an idle partition hold back the global watermark?

Watermarks are conditional progress estimates, never absolute proof that no earlier events remain in flight.

## 10. SQL: `BETWEEN` Is Inclusive on Both Ends; Filter Time Carefully

In standard SQL, `BETWEEN a AND b` **includes both bounds** (equivalent to `x >= a AND x <= b` for non-null values):

~~~sql
-- Both bounds closed:
SELECT *
FROM orders
WHERE amount BETWEEN 100 AND 500;

-- Right bound open:
SELECT *
FROM orders
WHERE amount >= 100
  AND amount < 500;
~~~

The two queries differ at exact value **500**. If two tiers are `[0,100]` and `[100,500]`, an order with `amount=100` matches both. For tier partitioning, use half-open intervals or an explicit precedence policy.

### SQL for Business Days

Suppose `occurred_at` stores normalized instants (UTC or typed timestamp with clear semantics). To query events on Nov 29, 2026 in Vietnam time, the instant bounds are `2026-11-28T17:00:00Z` and `2026-11-29T17:00:00Z`:

~~~sql
SELECT *
FROM events
WHERE occurred_at >= :day_start_in_utc
  AND occurred_at <  :next_day_start_in_utc;
~~~

Bind parameters using the proper DB/driver **timestamp type** and exact instant; avoid passing strings with ambiguous timezones. The same rule handles 23-hour and 25-hour DST days when bounds come from `LocalDate.atStartOfDay(zone)`.

**Avoid:**

~~~sql
-- Easily misses sub-second timestamps under high-precision storage:
WHERE occurred_at BETWEEN '2026-11-29 00:00:00'
                      AND '2026-11-29 23:59:59'
~~~

Besides right-boundary loss, that snippet omits timezone context and can query the wrong date if the DB/session uses another timezone.

### Null Predicates and Query Optimization

`WHERE x >= a AND x < b` excludes rows with `x IS NULL`, because comparing against `NULL` yields UNKNOWN in SQL. If missing data must be audited, count/route them explicitly instead of assuming they lie outside the business range.

Wrapping columns in functions such as `DATE(occurred_at) = ...` can prevent the database from leveraging standard indexes compared to **range predicates on raw columns**, depending on engine and functional indexes. For large tables, favor index-friendly range predicates and verify with execution plans.

## 11. Interval Joins: Boundary Operators Determine Cardinality

Time intervals appear in **temporal joins**, such as picking the product price effective when an order occurred. History table:

| SKU | validFrom | validTo | unitPrice |
|---|---|---|---:|
| PEN | 10:00 | 11:00 | 100 |
| PEN | 11:00 | 12:00 | 120 |

With `[validFrom,validTo)` intervals:

- Order at `10:59:59.999` gets price 100.
- Order at **11:00:00** gets price **120**.
- No order at exact 11:00 joins to **both** price versions.

~~~sql
SELECT o.order_id, p.unit_price
FROM orders AS o
JOIN price_versions AS p
  ON p.sku = o.sku
 AND p.valid_from <= o.occurred_at
 AND o.occurred_at < p.valid_to;
~~~

If the latest price version uses `valid_to IS NULL` to mean "unbounded," handle that branch explicitly in the predicate. If two versions overlap, one order can match multiple prices; prevent overlaps via data constraints or audited conflict resolution.

### Checking Two Intervals for Overlap

For two **non-empty half-open** intervals `A=[aStart,aEnd)` and `B=[bStart,bEnd)`:

~~~text
A overlaps B
    iff aStart < bEnd AND bStart < aEnd
~~~

Examples:

| A | B | Overlap? |
|---|---|---|
| `[10,20)` | `[15,25)` | Yes: `[15,20)` |
| `[10,20)` | `[20,30)` | **No**, merely touching |
| `[10,20)` | `[5,10)` | No |
| `[10,20)` | `[10,20)` | Yes |
| `[10,10)` | `[5,15)` | No — A is empty |

If both ends are **closed**, `[10,20]` and `[20,30]` overlap at point 20. Therefore, the overlap check must also change with boundary semantics; never apply the half-open formula mechanically.

In out-of-order temporal joins, getting the interval predicate right is not enough: the engine must also wait for late partner records and retain state long enough. Watermark/TTL and checkpoint policies cannot be derived solely from `<` or `<=`.

## 12. Batch: Cutoffs and Pagination Must Align on Boundary Rules

Suppose a pipeline runs twice a day:

~~~text
Batch 1: [00:00,12:00)
Batch 2: [12:00,24:00)
~~~

An event at exact 12:00 belongs **only to Batch 2**. Concatenating both runs spans `[00:00,24:00)` with no gaps or overlaps.

If Batch 1 used `<=12:00` and Batch 2 used `>=12:00`, that boundary event would be written twice. If Batch 2 used `>12:00`, the boundary event would be dropped.

### Cutoff by Event Time or Ingestion Time?

Choose explicitly:

- **Event-time cutoff:** captures events occurring in `[start,end)`, even if arriving after `end`. Completeness requires late-data wait/reconciliation policies.
- **Ingestion-time cutoff:** captures events received by the system in `[start,end)`. Does not guarantee completeness for all events occurring in the period.
- **Source-position snapshot/cursor:** when exact read reproducibility is required, store offsets/sequence numbers or snapshot IDs alongside time bounds.

When using timestamps as keyset pagination cursors, **timestamp alone is insufficient** if multiple records share the same timestamp:

~~~text
(occurredAt, eventId) > (lastOccurredAt, lastEventId)
~~~

That expresses lexicographic ordering on the key pair in databases supporting tuple comparisons. Where unsupported, write the equivalent `occurredAt > lastTime OR (occurredAt = lastTime AND eventId > lastId)`. This is a **per-record progress cursor**, distinct from `[start,end)` time partitioning; never write `occurredAt > lastTime` alone, or co-occurring records will be skipped.

### Knowing When a Batch Is Complete

A batch can write final outputs only once **the full snapshot range is read and outputs commit**. An empty read does not prove all event-time data in that interval has reached the source; rely on source contracts and snapshot closure markers.

## 13. Distributed Systems: Boundaries Are Part of the Partitioning Contract

An input set can be range-partitioned as:

~~~text
Worker A: keys in [0, 100)
Worker B: keys in [100, 200)
Worker C: keys in [200, 300)
~~~

When every worker applies half-open bounds, `100` goes solely to B and `200` goes solely to C. With **range partitioning**, store the interval schema and boundary-version metadata.

Common distributed boundary bugs:

| Bug | Consequence |
|---|---|
| One worker uses `<=end`, neighbor uses `>=start` | Duplicate records at boundary |
| One worker uses `<start` instead of `<=start` | Lost records right on boundary |
| Workers use different default timezones | Misaligned day/window bounds |
| Worker A stores microseconds, B stores milliseconds | Timestamp rounding shifts event across intervals |
| Different window sizes or epoch anchors | Same event gets different `windowId` |
| Integer division truncating toward 0 on negative epochs | Wrong windows for pre-epoch events |
| Changing partition bounds on retry without versioning | Reprocessing or missed ranges |
| "Fixing" post-crash duplicates via boundary tweaks | Masks only part of the bug; idempotency and checkpoints are still needed |

### Boundaries, Partitions, and Output Counts

For **non-overlapping tumbling windows/partitions** spanning the covered domain:

~~~text
sum(records_in_each_partition) = total_valid_records
~~~

This invariant holds only when every valid record is assigned to **exactly one** partition and no unpolicied duplicates/replays exist. For **sliding windows**, an event intentionally enters multiple windows, so summed per-window counts can exceed unique event counts.

### Global Totals Alone Are Not Enough

A boundary bug can move one event from the prior window to the next: daily revenue remains accurate, yet **minute-level reports are wrong**. Therefore, test **window ID, event ID, count, and per-interval aggregates**, not just global sums.

## 14. Filtering and Aggregation: Tiers Must Not Overlap Accidentally

Suppose orders are bucketed by value:

| Tier | Recommended Interval |
|---|---|
| Small | `[0,100)` |
| Medium | `[100,500)` |
| Large | `[500,+∞)` |

An order with `amount=100` belongs only to Medium; `amount=500` belongs only to Large.

With the Java Stream API:

~~~java
import java.math.BigDecimal;
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

record Sale(String id, BigDecimal amount) {}

static String tier(BigDecimal value) {
    if (value == null) {
        return "UNKNOWN";
    }
    if (value.signum() < 0) {
        return "INVALID";
    }
    if (value.compareTo(new BigDecimal("100")) < 0) {
        return "SMALL";
    }
    if (value.compareTo(new BigDecimal("500")) < 0) {
        return "MEDIUM";
    }
    return "LARGE";
}
~~~

This is an **illustrative method to place inside a Java class**, not a standalone runnable file. After normalizing/validating inputs, you can compute:

~~~java
Map<String, Long> counts = sales.stream()
        .collect(Collectors.groupingBy(
                sale -> tier(sale.amount()),
                Collectors.counting()));
~~~

If business rules prohibit null or negative amounts, route `UNKNOWN/INVALID` to quarantine or halt processing; those labels illustrate **never losing track of bad data**.

### Testing Tiers with a Minimal Value Set

~~~text
Input: [0, 99.99, 100.00, 499.99, 500.00]
SMALL:   2
MEDIUM:  2
LARGE:   1
~~~

When thresholds change later, version the policy. If batch A uses `100` and batch B uses `120`, a record at `110` gets categorized differently even though both use valid half-open intervals.

## 15. Missing Data, Nulls, and Unknown Conditions

A `null` value **belongs to no interval** under standard Java comparisons—because nothing can be compared when no value exists. Yet never treat all nulls as `false` and silently discard them:

| Data | Status | Appropriate Behavior per Contract |
|---|---|---|
| `amount=100` | Valid boundary | Assigned to exactly one tier |
| `amount=null` | Unknown value | Quarantine/UNKNOWN, do not coerce to 0 |
| Missing `amount` key in JSON | Potential schema error | Validate against schema version |
| `amount="abc"` | Wrong type | Reject/quarantine |
| `amount=-10` | Numeric yet outside allowed range | Business validation error or dedicated bucket |
| `occurredAt=null` | Missing business timestamp | Never default to current window |
| Timestamp lacking timezone | Ambiguous instant | Parse per contract; never use host clock zone |
| Interval `start > end` | Invalid condition | Halt/quarantine instead of swapping bounds |

In SQL, comparing against `NULL` yields UNKNOWN; `WHERE` filters keep only TRUE rows. To audit bad records, track counters `records_seen`, `records_valid`, `records_outside_range`, `records_missing_value`, and `records_rejected`.

Never substitute `0` for null amounts or `Instant.now()` for missing timestamps unless explicitly permitted by the business contract. Fabricated fallback values may pass interval syntax checks yet remain **factually wrong**.

## 16. Boundary Conditions and Arithmetic Precision Errors

Source values are not always exact integers or decimals. For instance, a system may measure time or distance using floating-point numbers.

### Comparing Computed Values Against Thresholds

~~~java
double calculated = 0.1 + 0.2;
System.out.println(calculated == 0.3); // false
~~~

Binary representations of decimal numbers are not always exact. When a threshold is 0.3 and the rule includes the boundary, comparisons on `double` require a **precision policy**: use `BigDecimal`, quantize to a declared unit, or specify a domain-meaningful tolerance.

**Do not** blindly apply a fixed epsilon to every interval. If range A ends at 100 with tolerance +0.01 and range B starts at 100 with tolerance -0.01, the overlap causes the same data to fall into both tiers.

### Rounding Must Happen in a Defined Order

Suppose `amount=99.995` and the medium tier starts at 100:

- If **comparing raw values**, `amount` belongs to Small.
- If **rounding to 2 decimal places via `HALF_UP`** before comparing, `amount` becomes `100.00` and belongs to Medium.

Both results are consistent under **two different contracts**. Pipelines must specify where quantization occurs, which rounding mode applies, and preserve raw values for auditing. Never round once in Java and again in SQL using mismatched rules.

## 17. Performance, State, and Backpressure in Range Partitioning

Wrong boundary conditions break correctness; **how** predicates are applied affects resource usage.

| Scenario | Risk | Design Approach |
|---|---|---|
| Filtering large tables by date | Full scans if columns are wrapped in functions | Precomputed bounds, range predicates, index/partition pruning |
| Many open streaming windows simultaneously | State grows under large lateness | Appropriate TTL and watermarks; monitor state size |
| Uneven traffic across windows | Hot partitions, overloaded workers | Controlled partitioning/aggregation |
| Replaying data at batch boundaries | Inflated double counts | Idempotent snapshots/cursors |
| Bad/null values piling into an "UNKNOWN bucket" | Error-branch overload or hot key | Bounded quarantine, metrics, and backpressure |
| Partition bounds changing | Partial data reprocessed or dropped | Versioned partition schemes and checkpoints |
| Range filters applied too late | Unnecessary join/shuffle data volume | Filter early when business semantics stay intact |

In batch, push filters to sources to reduce read volume; in continuous streaming, monitor **watermark lag, queue depth, state bytes, and output commit latency**. Never "optimize" by shrinking window TTLs or flipping `<=` to `<` if it violates the contract.

## 18. Mandatory Boundary Test Suite

Testing **just before, right on, and just after** boundaries is fundamental verification. For `[100,500)`:

| Test Value | Result |
|---:|---|
| 99.99 | Excluded |
| **100.00** | **Included** |
| 100.01 | Included |
| 499.99 | Included |
| **500.00** | **Excluded** |
| 500.01 | Excluded |
| null | Do not compare; route to missing-value branch |

### Numeric and Temporal Test Matrix

| Test Case | Data | Expected Outcome |
|---|---|---|
| Closed interval | `[10,20]` with x=10 and x=20 | Both included |
| Half-open | `[10,20)` with x=10 and x=20 | Only x=10 included |
| Left-open | `(10,20]` with x=10 and x=20 | Only x=20 included |
| Equal bounds | `[10,10)` | Empty |
| Single-point interval | `[10,10]` | Contains only 10 |
| Inverted bounds | `start=20,end=10` | Rejected or explicit error status |
| Maximum value | `Long.MAX_VALUE` | No overflow via `end+1` |
| BigDecimal scale | `100.0` and `100.00` | Same boundary position under `compareTo` |
| NaN/Infinity | `Double.NaN`, `Infinity` | Handled per validation policy |
| DST | Local offset transition day | Adjacent days remain continuous; never assume 24h |
| End-of-day | Event `23:59:59.999999` | Included in day, not dropped by precision |
| Exact start of next day | `nextDayStart` | Excluded from previous day |
| Window boundary | Event time exact `10:05` | Assigned to window starting 10:05 |
| Pre-epoch | Epoch timestamp `-1ms` | Placed in negative window via `floorDiv` |
| Touching intervals | `[0,10)` and `[10,20)` | Do not overlap |
| Overlapping intervals | `[0,10)` and `[9,20)` | Intersect as `[9,10)` |
| Empty intersecting another | `[10,10)` and `[5,15)` | Do not overlap |
| 3-worker partitioning | Bounds 100 and 200 | Each record assigned to exactly one worker |
| Sliding window | Event inside two valid windows | Counted in both **intentionally** |
| SQL BETWEEN | x=500 with `BETWEEN 100 AND 500` | Included — differs from `x<500` |
| Co-occurring pagination timestamps | Multiple IDs with same timestamp | None skipped due to secondary cursor key |
| Late data | Event time behind watermark | Membership right, late handling follows policy |
| Sink failure on final batch | Right at period boundary | Retry neither double-counts nor drops data |

### Checking Non-Overlapping Coverage

For adjacent half-open windows `[a,b)`, `[b,c)`, `[c,d)` covering `[a,d)`:

~~~text
Each valid value maps to exactly 1 window.
Total records across domain = sum of records across windows.
~~~

This assumes no duplicates/replays and no rejected/late-dropped events. If error branches exist, include them in reconciliation; for sliding windows, adjust the invariant to match multi-window membership.

A property-based test suite can generate random bounds `a<=b<=c` and assert `[a,b)` never overlaps `[b,c)` while their union equals `[a,c)`. For timestamps, include nanosecond resolution or the finest resolution of the source/DB.

## 19. Common Implementation Bugs

1. **Confusing `<` with `<=` at boundaries.** Causes duplicate or dropped records.
2. **Using `BETWEEN` for half-open intervals.** SQL `BETWEEN` includes both bounds.
3. **Defining "end of day" as 23:59:59.** Drops sub-second events.
4. **Adding an arbitrary "time epsilon" to the right bound.** Breaks when DB precision differs.
5. **Rewriting `[a,b]` as `[a,b+1)` at numeric limits.** Risks overflow.
6. **Leaving `start=end` undefined.** Risks miscounting zero-length windows.
7. **Not checking `start>end`.** Inverted intervals from bad data go undetected.
8. **Using UTC midnight as local day start.** Misassigns business dates.
9. **Adding 24 hours to get "next day start" in DST zones.** Fails on clock-change days.
10. **Using `/` integer division on negative epochs.** Assigns pre-1970 events to wrong windows.
11. **Using `BigDecimal.equals` for numeric boundary checks.** Differing scales give wrong answers.
12. **Ignoring `NaN`, null, and bad types.** Records vanish silently.
13. **Moving late events into processing-time windows.** Corrupts event-time aggregates.
14. **Mistaking exclusive end for window trigger time.** Triggers depend on watermarks and framework rules.
15. **Joining validity versions with closed bounds on both ends.** Events at price-change boundaries get duplicated.
16. **Paginating solely by `> lastTime`.** Drops co-occurring rows with identical timestamps.
17. **Changing boundary rules between workers and reruns.** Breaks reproducibility.
18. **Checking only global totals while ignoring per-window metrics.** Cross-boundary shifts go hidden.

## 20. Numeric and Time Interval Design Checklist

- [ ] Interval types `[a,b]`, `[a,b)`, `(a,b]`, or `(a,b)` are defined **per business contract**.
- [ ] Rules for equal bounds, inverted bounds, empty intervals, and unbounded ends are defined.
- [ ] For numbers, data types, precision, scale/rounding, overflow, and `NaN`/infinity policies are chosen.
- [ ] For time, `Instant`, calendar date, timezone, event time, ingestion time, and processing time are distinguished.
- [ ] Day intervals use `[startOfDay,startOfNextDay)` in the business zone, never `"23:59:59"`.
- [ ] Window assigners, temporal joins, batch cutoffs, pagination, and SQL queries use matching boundary operators.
- [ ] Events at exact start, exact end, just before/after end, and multiple events with identical timestamps are tested.
- [ ] Null/missing/malformed values have explicit rules without defaulting to 0 or current time.
- [ ] Batch pipelines track snapshot scopes, cutoffs, source progress, and idempotent sink writes.
- [ ] Streaming pipelines decouple event-time membership from triggers, watermarks, lateness, TTL, and retractions/upserts.
- [ ] Distributed pipelines align partition bounds and timezone/precision rules, with policy versioning on changes.
- [ ] Zero boundary duplicates/losses are verified alongside reconciliation for errors, late events, and replays.
- [ ] Metrics exist for boundary anomalies, missing timestamps, window lag, state size, and commit failures.

**Key Takeaways:** Boundary points are part of the **data contract**, not merely a `<` or `<=` character in code. Half-open intervals `[start,end)` are a practical default for non-overlapping partitions and windows, yet work only when enforced uniformly across the entire pipeline. In DATA_PROCESSING, combine boundary rules with numeric types, timestamp precision, timezones, source state, watermarks, checkpoints, and boundary tests so batch, streaming, and distributed results stay **lossless, duplicate-free, and reproducible**.
